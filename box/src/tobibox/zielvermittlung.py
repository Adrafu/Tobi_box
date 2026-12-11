"""Vermittlung zwischen Sitzung, ``idle`` und ``Sync`` für das Ziel eines aufgelegten Tobies (W1-3).

Design ``docs/designs/spielen-waehrend-sync.md`` 5.1, 5.5, 6.1 und 6.3; Vertrag ``core-interface.md`` (``ZielHolen``, ``Ziel``, ``SyncStarten.ziel``).

``ZielVermittlung`` führt je Lauf Ziel und Phase und beantwortet jede Anfrage (``SyncStarten("ziel_fehlt", ziel)``) mit ``ZielHolen``:

* ``laeuft``: die Ziel-Phase läuft (aus ``bei_phase("ziel")`` und als Antwort, solange sie für dieses Ziel läuft);
* ``vorgemerkt``: ein Abbruch für das Ziel ist unterwegs (3 s Entprellen, SIGTERM an rsync) oder gerade nicht erlaubt (Löschen, Aufräumen, Einlesen);
* ``ende``: **genau eins** je Ziel-Phase aus ``bei_ziel_ende`` (``ziel`` wird dabei ``ersetzt``) und für jede Anfrage, die gar keinen Lauf bekommt.

Das **offene Ziel** (6.3) bleibt, bis es ganz da ist, ersetzt wird oder nicht mehr gilt; jeder Lauf bekommt es mit (``ziel_fuer_lauf``).
Nach jedem ``SyncAbgebrochen("ziel")`` folgt immer ein ``SyncGestartet`` oder ein anderes Ende, das ``idle`` sieht (``_neustart``): sonst bliebe
``idle`` bei „Sync läuft“ und die Box führe nie herunter. Der Kern kennt nichts davon; es gehen nur Ereignisse in seine Warteschlange.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import replace

from . import events as ev
from .auswahl import Auswahl, AuswahlSpeicher, Eintrag
from .eventlog import logge

#: Ein **anderes** Ziel bricht eine laufende Ziel-Phase erst nach so langer Ruhe ab (5.1, Entprellen).
ENTPRELLEN_S = 3.0
#: Steht ein angefragtes Ziel (noch) nicht in der gültigen Auswahl, wartet die Box so lange auf eine **neuere** Auswahl (HA schickt bei einem neu
#: zugeordneten Tobie erst die Konfiguration und gleich danach die Auswahl mit der Serie). Dann ``ende("nicht_in_auswahl")`` wie bisher.
ZIEL_AUSWAHL_WARTEN_S = 10.0
#: Gründe eines Laufs, der gar nicht lief (Antworten von ``app``/``sync`` auf eine Anfrage): kein Ende eines Laufs
_KEIN_LAUF_ENDE = ("regel", "nicht_eingerichtet", "nichts_zu_holen")
#: ``ende``-Gründe, bei denen das Ziel nicht mehr gilt (6.3)
_NICHT_MEHR = ("nicht_in_auswahl", "weggelassen", "nicht_auf_nas")


def ziel_eintrag(a: Auswahl, serie: str, folge: str | None) -> Eintrag | None:
    """Der Eintrag der gültigen Auswahl für das Ziel (Serien-ID oder Ordner; bei einem Folgen-Ziel muss die Folge dazugehören)."""
    for e in a.eintraege:
        if serie not in (e.serie, e.ordner):
            continue
        if e.folgen is None or folge is None or folge in e.folgen:
            return e
    return None


class ZielVermittlung:
    def __init__(
        self,
        sync,  # type: ignore[no-untyped-def]  # ``Sync`` (oder ein Ersatz im Test)
        auswahl: AuswahlSpeicher,
        melde: Callable[[ev.Ereignis], None],
        spawn: Callable[[Awaitable[None], str], asyncio.Task],
        herunterfahren: Callable[[], bool],
        vor_ende: Callable[[], Awaitable[None]],
        nach_lauf: Callable[[], None],
    ) -> None:
        self.sync = sync
        self.auswahl = auswahl
        self._melde = melde
        self._spawn = spawn
        self._herunterfahren = herunterfahren
        self._vor_ende = vor_ende  # wartet auf das Teilladen der Bibliothek (Reihenfolge: ``ende`` erst nach dem letzten ``BibliothekGeladen``)
        self._nach_lauf = nach_lauf
        self.offen: ev.Ziel | None = None  # das offene Ziel (6.3); wird nicht gespeichert
        self._merk_wartet: ev.Ziel | None = None  # von ``idle`` abgelehntes Ziel, das noch nicht in der Auswahl steht: wird beim Eintreffen der Auswahl zum vorgemerkten Ziel (S3-B9)
        self._merk: ev.Ziel | None = None  # offenes Ziel, das nur aus einer Ablehnung von ``idle`` stammt (``merke``); Abheben oder ein anderer Tobie löscht es
        self.ruht = False  # nach ``kein_platz`` bis ein Hauptteil gelaufen ist
        self.lauf_ziel: ev.Ziel | None = None  # Ziel der laufenden Ziel-Phase (aus ``bei_phase``)
        self.phase = "aus"
        self.wunsch: ev.Ziel | None = None  # ein anderes Ziel wartet auf das Entprellen oder auf das Ende des Laufs
        self.abbruch_angefordert = False  # ``ziel_abbrechen`` hat gewirkt: ``SyncAbgebrochen("ziel")`` folgt
        self.unbeantwortet: ev.Ziel | None = None  # Lauf gestartet, noch weder ``laeuft`` noch ``ende`` gesendet
        self.ausstehend: ev.Ziel | None = None  # ``laeuft`` gesendet, ``ende`` noch nicht
        self._letztes_ende: tuple[ev.Ziel, str | None] | None = None
        self._vorbei: tuple[ev.Ziel, str | None] | None = None  # Ziel-Phase dieses Laufs vorbei (gesetzt am Anfang von ``bei_ziel_ende``)
        self._vorbei_beantwortet = False
        self.wartend: ev.Ziel | None = None  # Ziel, das auf eine neuere Auswahl wartet (``ZIEL_AUSWAHL_WARTEN_S``); noch kein offenes Ziel
        self._warte_revision: int | None = None  # Revision der Auswahl, in der das Ziel fehlte
        self._warte_task: asyncio.Task | None = None
        self._anfrage_nr = 0  # zählt die Anfragen: ``_neustart`` setzt ``offen`` nur, wenn seither keine neuere kam
        self._entprell: asyncio.Task | None = None
        self._neustart_task: asyncio.Task | None = None

    # ------------------------------------------------------------------
    # Antworten
    # ------------------------------------------------------------------

    def _ende(self, ziel: ev.Ziel, grund: str | None) -> None:
        if self.unbeantwortet == ziel:
            self.unbeantwortet = None
        if self.ausstehend == ziel:
            self.ausstehend = None
        self._letztes_ende = (ziel, grund)
        logge("app", "INFO", "ziel", "ende", daten={"serie": ziel.serie_id, "grund": grund})
        self._melde(ev.ZielHolen(ziel.serie_id, ziel.folge, "ende", grund))

    def _laeuft(self, ziel: ev.Ziel) -> None:
        if self.unbeantwortet == ziel:
            self.unbeantwortet = None
        self.ausstehend = ziel
        self._melde(ev.ZielHolen(ziel.serie_id, ziel.folge, "laeuft", None))

    def _vorgemerkt(self, ziel: ev.Ziel) -> None:
        self._melde(ev.ZielHolen(ziel.serie_id, ziel.folge, "vorgemerkt", None))

    # ------------------------------------------------------------------
    # Gültigkeit und offenes Ziel
    # ------------------------------------------------------------------

    def gueltig(self, ziel: ev.Ziel) -> tuple[ev.Ziel | None, str | None]:
        """``(Ziel mit Ordner, None)`` oder ``(None, Grund)``: ``keine_auswahl``, ``nicht_in_auswahl``, ``weggelassen``."""
        sp = self.auswahl
        a = sp.auswahl
        if a is None:
            return None, "keine_auswahl"
        e = ziel_eintrag(a, ziel.serie_id, ziel.folge)
        if e is None:
            return None, "nicht_in_auswahl"
        if sp.sperre == a.revision and ziel.serie_id in set(sp.stand.get("ignoriert", ())):
            return None, "weggelassen"
        return replace(ziel, ordner=e.ordner), None

    def ziel_fuer_lauf(self) -> ev.Ziel | None:
        """Das offene Ziel für den nächsten Lauf (Takt, Netz wieder da, Auswahl neu, B9, HA); ``None``, wenn keines gilt oder es ruht."""
        o = self.offen
        if o is None:
            return None
        z, _grund = self.gueltig(o)
        if z is None:
            self.offen = None  # nicht mehr in der gültigen Auswahl (oder weggelassen)
            return None
        self.offen = z
        return None if self.ruht else z

    def merke(self, ziel: ev.Ziel, grund: str) -> None:
        """``idle`` hat die Anfrage für ``ziel`` selbst abgelehnt (``offline``, ``regel``, ``zu_frueh``) und der Sitzung ``ende(grund)`` gegeben; die Anfrage
        erreicht ``anfrage`` nie. Das Ziel wird trotzdem zum offenen Ziel (6.3): Der nächste erlaubte Lauf (Netz zurück, Takt, Regel erfüllt) beginnt mit seiner
        Ziel-Phase. Es gilt nur, solange der Tobie liegt (``tobie_weg``). Es geht kein zweites ``ende`` an die Sitzung."""
        z, grund = self.gueltig(ziel)
        if z is None:
            if grund in ("keine_auswahl", "nicht_in_auswahl"):
                # S3-B9: Kurz nach dem Start fehlt die Auswahl oft noch (sie kommt über MQTT): das Ziel bleibt vorgemerkt, bis die nächste Auswahl es enthält
                self._merk_wartet = ziel
                logge("app", "INFO", "ziel", "vorgemerkt_wartet_auf_auswahl", daten={"serie": ziel.serie_id, "grund": grund})
            return  # sonst weggelassen: nichts zu holen
        self._merk_wartet = None
        if self.offen == z:
            return  # läuft schon als offenes Ziel (oder ruht: ``kein_platz`` bleibt)
        self.offen = z
        self.ruht = False
        self._merk = z
        logge("app", "INFO", "ziel", "offen_vorgemerkt", daten={"serie": z.serie_id, "grund": grund})

    def tobie_weg(self) -> None:
        """Der Tobie wurde abgehoben oder ein anderer aufgelegt: ein nur vorgemerktes offenes Ziel (``merke``) gilt nicht mehr. Ein offenes Ziel aus einer
        angenommenen Anfrage bleibt (6.3, P3)."""
        self._merk_wartet = None
        m, self._merk = self._merk, None
        if m is not None and self.offen == m:
            self.offen = None
            logge("app", "INFO", "ziel", "offen_vorgemerkt_weg", daten={"serie": m.serie_id})

    def feste_ziele(self) -> list[ev.Ziel]:
        """Das offene Ziel (auch ruhend) für den Schutz beim Vorab-Löschen und Aufräumen (5.4)."""
        o = self.offen
        if o is None:
            return []
        z, _grund = self.gueltig(o)
        return [z] if z is not None else []

    # ------------------------------------------------------------------
    # Anfrage (``SyncStarten("ziel_fehlt", ziel)``)
    # ------------------------------------------------------------------

    async def anfrage(self, b: ev.SyncStarten) -> None:
        try:
            await self._anfrage(b)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - jede Anfrage endet, ``idle`` darf nicht hängen
            logge("app", "ERROR", "ziel", "anfrage_fehler", daten={"detail": repr(e)})
            if b.ziel is not None:
                self._ende(b.ziel, "beschaeftigt")
            if not self.sync.laeuft:
                self._melde(ev.SyncAbgebrochen("nichts_zu_holen"))
                self._nach_lauf()

    async def _anfrage(self, b: ev.SyncStarten) -> None:
        sy = self.sync
        angefragt = b.ziel
        assert angefragt is not None
        self._anfrage_nr += 1
        self._merk_wartet = None  # eine Anfrage, die ``app`` erreicht, löst ein nur vorgemerktes Warten ab
        ziel, grund = self.gueltig(angefragt)
        if ziel is None:
            if self.offen == angefragt:
                self.offen = None
            if grund == "keine_auswahl":
                # P7: ohne gespeicherte Auswahl wird gespiegelt, es gibt keine Ziel-Phase: wie bisher ein Lauf, das Ziel bekommt gleich ``ende``
                self._ende(angefragt, "nicht_in_auswahl")
                if not sy.laeuft:
                    await sy.start(b.grund)
                return
            if grund == "nicht_in_auswahl":
                self._warte_auf_auswahl(angefragt)
                return
            self._warte_beenden()  # eine neue Anfrage löst ein wartendes Ziel ab (``ersetzt``)
            self._ende(angefragt, grund)
            return
        if self.wartend == ziel:
            self.wartend = None  # das Ziel gilt jetzt: kein Warten mehr, die Anfrage läuft ganz normal
            self._warte_abbrechen_task()
        self._warte_beenden(ausser=ziel)
        if self.ruht and self.offen == ziel:
            if self._vorbei is not None and self._vorbei[0] == ziel:
                self._vorbei_beantwortet = True  # das Ende des Fensters (``kein_platz``) ist damit schon gesendet
            self._ende(ziel, "kein_platz")  # ruht, bis ein Hauptteil gelaufen ist (6.3): kein Abbruch eines Hauptteils für nichts
            return
        if self.offen != ziel:
            self.ruht = False
        self.offen = ziel
        self._merk = None  # eine angenommene Anfrage: das Ziel bleibt auch nach dem Abheben (6.3, P3)
        for _ in range(2):
            if sy.laeuft:
                self._bei_laufendem_lauf(ziel)
                return
            if await sy.start(b.grund, ziel):
                self.unbeantwortet = ziel  # ``laeuft`` kommt mit ``bei_phase("ziel")``, ``ende`` mit ``bei_ziel_ende``
                return
            if not sy.laeuft:
                self._ende(ziel, "regel")  # ``Sync.start`` hat die Regel verneint und selbst ``SyncAbgebrochen("regel")`` gesendet
                return
            # ein Lauf hat inzwischen begonnen: der Weg „Lauf aktiv“
        self._ende(ziel, "beschaeftigt")

    # ------------------------------------------------------------------
    # Warten auf eine neuere Auswahl (Ziel noch nicht in der Auswahl)
    # ------------------------------------------------------------------

    def _warte_auf_auswahl(self, ziel: ev.Ziel) -> None:
        """Das Ziel steht nicht in der gültigen Auswahl: höchstens ``ZIEL_AUSWAHL_WARTEN_S`` auf eine neuere warten. Der Kern bekommt
        ``vorgemerkt`` (er bleibt im Warten auf Daten, still); genau ein ``ende`` je Ziel folgt aus ``auswahl_neu``, Ablauf, Abheben oder einem anderen Ziel."""
        if self.wartend is not None and self.wartend != ziel:
            self._warte_beenden()  # das ältere Ziel bekommt ``ersetzt``
        self._warte_abbrechen_task()
        a = self.auswahl.auswahl
        self._warte_revision = a.revision if a is not None else None
        self.wartend = ziel
        logge("app", "INFO", "ziel", "wartet_auf_auswahl", daten={"serie": ziel.serie_id, "frist_s": ZIEL_AUSWAHL_WARTEN_S})
        self._warte_task = self._spawn(self._warte_ablauf(ziel), "tobibox-ziel-auswahl-warten")
        self._vorgemerkt(ziel)

    def _warte_abbrechen_task(self) -> None:
        t, self._warte_task = self._warte_task, None
        if t is not None and not t.done() and t is not asyncio.current_task():
            t.cancel()

    def _warte_beenden(self, ausser: ev.Ziel | None = None, grund: str = "ersetzt") -> None:
        """Das Warten endet (anderes Ziel, Abheben): genau ein ``ende`` für das wartende Ziel (nicht, wenn es dasselbe ist wie ``ausser``)."""
        w = self.wartend
        if w is None or (ausser is not None and w == ausser):
            return
        self.wartend = None
        self._warte_abbrechen_task()
        self._ende(w, grund)

    async def _warte_ablauf(self, ziel: ev.Ziel) -> None:
        try:
            await asyncio.sleep(ZIEL_AUSWAHL_WARTEN_S)
            if self.wartend != ziel:
                return
            self.wartend = None
            self._warte_task = None
            z, grund = self.gueltig(ziel)  # zur Sicherheit noch einmal: kam die Auswahl ohne ``auswahl_neu``?
            if z is not None:
                await self._anfrage(ev.SyncStarten("ziel_fehlt", ziel))
            else:
                self._ende(ziel, grund if grund != "keine_auswahl" else "nicht_in_auswahl")
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - jede Anfrage endet
            logge("app", "ERROR", "ziel", "warten_fehler", daten={"detail": repr(e)})
            if self.wartend == ziel:
                self.wartend = None
            self._ende(ziel, "beschaeftigt")

    def auswahl_neu(self) -> None:
        """Eine neue Auswahl ist angenommen (``app._auswahl_neu``). Enthält sie das wartende Ziel, gilt es: die Ziel-Phase beginnt jetzt
        (``anfrage`` setzt das offene Ziel; läuft ein Lauf, gilt die W1-Regel). Enthält sie es nicht, endet es sofort."""
        mw = self._merk_wartet
        if mw is not None and self.gueltig(mw)[0] is not None:
            self.merke(mw, "auswahl_neu")  # S3-B9: die vorgemerkte Anfrage gilt jetzt (setzt ``_merk_wartet`` zurück)
        w = self.wartend
        if w is None:
            return
        a = self.auswahl.auswahl
        if a is None or a.revision == self._warte_revision:
            return  # keine neuere Auswahl als die, in der das Ziel fehlte
        self.wartend = None
        self._warte_abbrechen_task()
        z, grund = self.gueltig(w)
        if z is None:
            self._ende(w, grund)
            return
        self._spawn(self.anfrage(ev.SyncStarten("ziel_fehlt", w)), "tobibox-ziel-auswahl-neu")

    def abgehoben(self) -> None:
        """Der Tobie wurde abgehoben: das Warten endet (genau ein ``ende``)."""
        self._warte_beenden(grund="abgehoben")

    def _bei_laufendem_lauf(self, ziel: ev.Ziel) -> None:
        """Ein Lauf ist aktiv (kein ``await``: Prüfung und Anforderung des Abbruchs gehören zusammen)."""
        sy = self.sync
        if self._vorbei is not None and self._vorbei[0] == ziel:
            # die Ziel-Phase dieses Laufs ist vorbei, ``bei_ziel_ende`` wartet noch auf das letzte Laden: der eigene Lauf bleibt, die Antwort kommt gleich
            if self._vorbei[1] is None:
                self._laeuft(ziel)  # das Ziel ist da; ``ende`` folgt nach dem letzten ``BibliothekGeladen``
            else:
                self._ende(ziel, self._vorbei[1])
                self._vorbei_beantwortet = True
            return
        if self.abbruch_angefordert:
            self._setze_wunsch(ziel)  # der Abbruch läuft schon; neu gestartet wird mit dem letzten Wunsch
            if self.ausstehend == ziel:
                self._laeuft(ziel)  # B-220: A→B→A, A ist das Ziel der laufenden Anfrage: kein ``vorgemerkt``, die alte Ziel-Phase wird weitergeführt
            else:
                self._vorgemerkt(ziel)
            return
        if sy.phase == "ziel":
            if sy.ziel == ziel:  # dasselbe Ziel bricht nie ab
                self._wunsch_verwerfen()
                if self.lauf_ziel == ziel:
                    self._laeuft(ziel)
                else:
                    self.unbeantwortet = ziel  # ``bei_phase("ziel")`` kommt gleich
                return
            self._setze_wunsch(ziel)
            self._entprellen()
            self._vorgemerkt(ziel)  # die Antwort kommt innerhalb von 5 s, die Ziel-Phase erst nach Entprellen und Abbruch
            return
        if sy.ziel == ziel and self._letztes_ende is not None and self._letztes_ende[0] == ziel:
            # die Ziel-Phase dieses Ziels war in diesem Lauf schon dran: ein Hauptteil wird nicht dafür abgebrochen
            self._ende(ziel, self._letztes_ende[1] or "beschaeftigt")
            return
        ok = sy.ziel_abbrechen()
        self._setze_wunsch(ziel)
        if ok:
            self.abbruch_angefordert = True
        self._vorgemerkt(ziel)  # ``False``: Löschen, Aufräumen oder Einlesen; die Ziel-Phase kommt im nächsten Lauf, gleich danach

    def _setze_wunsch(self, ziel: ev.Ziel) -> None:
        if self.wunsch is not None and self.wunsch != ziel:
            self._ende(self.wunsch, "ersetzt")  # nie gestartet: das ältere Ziel hat sein Ende
        self.wunsch = ziel

    def _wunsch_verwerfen(self) -> None:
        if self._entprell is not None and not self._entprell.done():
            self._entprell.cancel()
        self._entprell = None
        w, self.wunsch = self.wunsch, None
        if w is not None:
            self._ende(w, "ersetzt")

    def _entprellen(self) -> None:
        if self._entprell is not None and not self._entprell.done():
            self._entprell.cancel()
        self._entprell = self._spawn(self._entprell_lauf(), "tobibox-ziel-entprellen")

    async def _entprell_lauf(self) -> None:
        try:
            await asyncio.sleep(ENTPRELLEN_S)
            sy = self.sync
            w = self.wunsch
            if w is None or not sy.laeuft or self.abbruch_angefordert or self._herunterfahren():
                return
            if sy.phase == "ziel" and sy.ziel == w:
                return
            if sy.ziel_abbrechen():
                self.abbruch_angefordert = True
            # sonst: ein Abbruch ist gerade nicht erlaubt; ``lauf_ende`` startet mit dem Wunsch neu
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            logge("app", "ERROR", "ziel", "entprellen_fehler", daten={"detail": repr(e)})

    # ------------------------------------------------------------------
    # Rückrufe von ``Sync``
    # ------------------------------------------------------------------

    def bei_phase(self, phase: str, ziel: ev.Ziel | None) -> None:
        self.phase = phase
        if phase == "ziel" and ziel is not None:
            self._vorbei = None
            self.lauf_ziel = ziel
            if self.wunsch == ziel:  # ein Lauf (Takt) trägt das gewünschte Ziel schon: kein Wunsch, kein Neustart mehr
                self.wunsch = None
                if self._entprell is not None and not self._entprell.done():
                    self._entprell.cancel()
            self._laeuft(ziel)
        elif phase == "haupt":
            self.ruht = False  # ein Hauptteil läuft: er kann Platz schaffen (R2-15)
        elif phase == "aus":
            self.lauf_ziel = None
            self._vorbei = None

    async def bei_ziel_ende(self, ziel: ev.Ziel, grund: str | None) -> None:
        if grund == "ziel":
            grund = "ersetzt"  # für das **alte** Ziel
        self.lauf_ziel = None
        self._vorbei = (ziel, grund)  # vor dem Warten: eine neue Anfrage für dasselbe Ziel bricht den eigenen Lauf nicht ab
        self._vorbei_beantwortet = False
        if grund is None or grund in _NICHT_MEHR:
            if self.offen == ziel:
                self.offen = None
        elif grund == "kein_platz":
            if self.offen == ziel:
                self.ruht = True
        # ``ende`` erst nach dem letzten ``BibliothekGeladen`` der Ziel-Phase (gleiche Warteschlange)
        try:
            with contextlib.suppress(Exception):
                await self._vor_ende()
            if not self._vorbei_beantwortet and not (grund == "ersetzt" and self.wunsch == ziel):
                # B-220: kehrt das Ziel zurück, während sein Abbruch läuft (A→B→A), bleibt die alte Anfrage offen: der Neustart führt sie weiter, kein ``ende``
                self._ende(ziel, grund)
        finally:
            self._vorbei = None
            self._vorbei_beantwortet = False

    def lauf_ende(self, e: ev.Ereignis) -> bool:
        """``SyncFertig`` oder ``SyncAbgebrochen`` (aus ``app._melde_an_sync``). ``True``: ein Neustart für ein anderes Ziel ist angestoßen
        (``app`` ruft dann ``_nach_lauf`` nicht selbst auf)."""
        abgebrochen = isinstance(e, ev.SyncAbgebrochen)
        grund = e.grund if isinstance(e, ev.SyncAbgebrochen) else None
        if abgebrochen and grund in _KEIN_LAUF_ENDE:
            return False
        sy = self.sync
        fuer_ziel = abgebrochen and grund == "ziel"
        if sy.laeuft and not fuer_ziel:
            return False  # schon ein neuer Lauf: sein Stand gehört nicht zu diesem Ende
        try:
            for z in (self.unbeantwortet, self.ausstehend):  # Sicherheitsnetz: jede Anfrage endet genau einmal
                if z is not None and not (fuer_ziel and z == self.wunsch):  # B-220: das zurückgekehrte Ziel läuft mit dem Neustart weiter
                    self._ende(z, ("ersetzt" if grund == "ziel" else grund) or None)
            self.abbruch_angefordert = False
            self.lauf_ziel = None
        finally:
            if fuer_ziel:
                # Pflicht: auf ``SyncAbgebrochen("ziel")`` folgt immer ein ``SyncGestartet`` oder ein anderes Ende (``_neustart``), auch bei einer Ausnahme im Sicherheitsnetz
                self._neustart_task = self._spawn(self._neustart(), "tobibox-ziel-neustart")
        w = self.wunsch
        if fuer_ziel:
            return True
        if w is None:
            return False
        if abgebrochen:
            # Netz weg, Akku, Dienstende, Fehler: kein Neustart (erster Grund gewinnt); das Ziel bleibt offen für den nächsten Lauf
            self.wunsch = None
            if self._entprell is not None and not self._entprell.done():
                self._entprell.cancel()
            self._ende(w, grund)
            return False
        self._neustart_task = self._spawn(self._neustart(), "tobibox-ziel-neustart")
        return True

    async def _neustart(self) -> None:
        """Nach ``SyncAbgebrochen("ziel")`` (oder dem Ende eines Laufs mit vorgemerktem Ziel): sofort neu mit dem Wunsch.
        **Pflicht:** jeder Weg, der nicht startet, gibt ``idle`` ein Ende (``SyncAbgebrochen``), sonst bliebe ``idle`` bei „Sync läuft“."""
        sy = self.sync
        gesichert = False  # ``SyncGestartet`` oder ein Ende ist unterwegs
        try:
            nr = self._anfrage_nr
            await sy.warte_ende()  # ``SyncAbgebrochen`` kommt, bevor die Aufgabe des Laufs fertig ist
            w, self.wunsch = self.wunsch, None
            self.abbruch_angefordert = False
            if self._entprell is not None and not self._entprell.done():
                self._entprell.cancel()
            if w is None or self._herunterfahren():
                if w is not None:
                    self._ende(w, "beschaeftigt")
                return
            ziel, grund = self.gueltig(w)
            if ziel is None:
                self._ende(w, "nicht_in_auswahl" if grund == "keine_auswahl" else grund)
                return
            if self._anfrage_nr == nr:
                self.offen = ziel  # nur, wenn seit dem Wunsch kein neueres Ziel angefragt wurde
                self._merk = None
            if not sy.laeuft and await sy.start("ziel_fehlt", ziel):
                self.unbeantwortet = ziel
                gesichert = True
                return
            if sy.laeuft:  # ein anderer Lauf (Takt) ist dazwischengekommen: dessen ``SyncGestartet`` hält ``idle`` richtig
                gesichert = True
                self._bei_laufendem_lauf(ziel)
                return
            self._ende(ziel, "regel")  # ``Sync.start`` hat ``SyncAbgebrochen("regel")`` selbst gesendet
            gesichert = True
            self._nach_lauf()
        except asyncio.CancelledError:
            gesichert = True
            raise
        except Exception as e:  # noqa: BLE001
            logge("app", "ERROR", "ziel", "neustart_fehler", daten={"detail": repr(e)})
        finally:
            if not gesichert:
                self._melde(ev.SyncAbgebrochen("nichts_zu_holen"))  # ein Ende für ``idle``; kein Ergebnis im Status
                self._nach_lauf()
