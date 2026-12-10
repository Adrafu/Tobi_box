"""Statussammler der Stufe 2 (``core-interface.md``, Abschnitt 12; ``mqtt-v1.md``, 3.3).

Kein Teilautomat und kein Teil des Kerns: Er hält nur die zuletzt gesehenen Werte. ``app`` füttert ihn als
Beobachter mit Kopien der Ereignisse und der ausgegebenen Befehle. In Stufe 2 gibt es keinen Broker; der
Status geht an ``tobibox status`` (über ``sim.sock``) und an die Status-Admin-Karte (Prüfpunkt Leser,
Netz). Stufe 3a zieht diese Klasse in das Modul ``ha`` und veröffentlicht den Status per MQTT.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from . import __commit__, __version__
from . import events as ev
from .events import Jetzt
from .outbox import zeitstempel
from .protocol import PROTO_UNTERSTUETZT
from .stromwert import StromQuellen
from .sync import SyncFortschritt

SYNC_PROZENT_SCHRITT = 5  # B7: neuer Status wegen ``sync.prozent`` erst nach mindestens 5 Prozentpunkten ...
SYNC_PROZENT_ABSTAND_S = 30.0  # ... und mindestens 30 s seit der letzten gemeldeten Zahl (beides muss gelten)
LESER_FEHLER_FENSTER_S = 10.0  # 12.2: ein ``LeserFehler`` mit schwere ``fehler`` zählt so lange
_GETRENNT = ("getrennt", "kein_herzschlag", "hello_timeout")


class Statussammler:
    def __init__(self, *, leser_simulation: bool = False) -> None:
        self.leser_simulation = leser_simulation  # 12.2: Ereignisse des Lesers kommen aus ``sim``
        self.hallo: ev.LeserHallo | None = None
        self.ausfall: str | None = None  # Grund des letzten ``LeserAlarm`` seit dem letzten gültigen ``LeserHallo``
        self.fehler_mono: float | None = None  # Zeitpunkt des letzten ``LeserFehler`` mit schwere ``fehler``
        self.netz = "offline"
        self.ha_verbunden = False
        self.akku: int | None = None
        self.strom_quellen = StromQuellen()  # Strom am Eingang: ``pisugar-server`` und Leser, bei Widerspruch der Leser (Ein/Aus, 10.11.)
        self.zustand: ev.ZustandMelden | None = None
        self.konfig: ev.Konfig | None = None
        self.letzter_fehler: dict[str, Any] | None = None
        # 12.1: ``sync`` aus ``SyncGestartet`` / ``SyncFertig`` / ``SyncAbgebrochen``, ``update`` aus ``UpdateGestartet`` / ``SelbsttestErgebnis``
        self.sync: dict[str, Any] = {"zustand": "idle", "letzter_ende": None, "ergebnis": None, "grund": None, "neu": 0}
        self.update: dict[str, Any] = {"zustand": "ok", "version": __version__, "grund": None}
        #: Zwischenstand eines laufenden Syncs (``SyncFortschritt`` aus ``sync``), **ungedrosselt**, nur für ``tobibox status`` und die
        #: Simulations-Oberfläche. Ins Status-JSON geht davon nur ``sync.prozent`` (gedrosselt, ``_sync_prozent``; ``mqtt-v1.md`` 3.3, seit 02.12., B7).
        #: ``None``, wenn kein Sync läuft.
        self.sync_fortschritt: dict[str, int] | None = None
        #: B7 (02.12.): gedrosselter Wert für ``status.sync.prozent`` (``mqtt-v1.md`` 3.3) und der Zeitpunkt (``mono``), zu dem er gesetzt wurde
        self._sync_prozent: tuple[int, float] | None = None
        self.jetzt: Jetzt | None = None
        #: Zusatzfelder des Status-JSON von ``ha`` (Stufe B: ``box_faehig``, ``gehoert_wartet``, ``gehoert_verworfen``, ``mqtt-v1.md`` 3.3);
        #: ``None``: keine (Box ohne ``[mqtt]``, Tests)
        self.zusatz: Callable[[], dict[str, Any]] | None = None
        #: Auswahl je Box (01.12.): wartet die Box gerade auf die Bestätigung des Löschens? Dann endet ein Lauf mit ``sync.ergebnis="wartet_bestaetigung"``.
        #: ``sync`` setzt ``wartet`` im Speicher, **bevor** es ``SyncFertig`` ausgibt.
        self.auswahl_wartet: Callable[[], bool] | None = None

    @property
    def lader(self) -> bool | None:
        """Strom am Eingang der Box, aus jeder Quelle (Ein/Aus, 10.11.); ``None`` bis eine Quelle einen Wert geliefert hat."""
        return self.strom_quellen.wert

    # -- füttern ---------------------------------------------------------------------

    def beobachte(self, e: ev.Ereignis, jetzt: Jetzt) -> None:
        self.jetzt = jetzt
        if isinstance(e, ev.LeserHallo):
            self.hallo, self.ausfall = e, None
        elif isinstance(e, ev.LeserAlarm):
            self.ausfall = e.grund
            self.hallo = None  # Firmware unbekannt (``null``), bis ein neues ``LeserHallo`` kommt (12.1)
        elif isinstance(e, ev.LeserFehler) and e.schwere == "fehler":
            self.fehler_mono = jetzt.mono
        elif isinstance(e, ev.NetzKlasse):
            self.netz = e.klasse
        elif isinstance(e, ev.HaVerbindung):
            self.ha_verbunden = e.ok
        elif isinstance(e, ev.AkkuStand):
            self.akku = e.prozent
        elif isinstance(e, ev.LaderGeaendert):
            self.strom_quellen = self.strom_quellen.mit(e)
        elif isinstance(e, ev.KonfigGeladen):
            self.konfig = e.konfig
        elif isinstance(e, ev.SyncGestartet):
            self.sync = {**self.sync, "zustand": "laeuft"}
            self.sync_fortschritt = None
            self._sync_prozent = None
        elif isinstance(e, SyncFortschritt):
            self.sync_fortschritt = {"prozent": e.prozent, "dateien": e.dateien}
            alt = self._sync_prozent
            # Die erste Zahl geht gleich hinaus; danach erst, wenn Schritt und Abstand beide erreicht sind (der spätere Zeitpunkt zählt)
            if alt is None or (abs(e.prozent - alt[0]) >= SYNC_PROZENT_SCHRITT and jetzt.mono - alt[1] >= SYNC_PROZENT_ABSTAND_S):
                self._sync_prozent = (e.prozent, jetzt.mono)
        elif isinstance(e, ev.SyncFertig):
            self.sync_fortschritt = None
            self._sync_prozent = None
            wartet = self.auswahl_wartet is not None and self.auswahl_wartet()
            self.sync = {
                "zustand": "idle", "letzter_ende": zeitstempel(jetzt.wall), "ergebnis": "wartet_bestaetigung" if wartet else "ok",
                "grund": None, "neu": e.neu,
            }
        elif isinstance(e, ev.SyncAbgebrochen):
            self.sync_fortschritt = None
            self._sync_prozent = None
            if e.grund == "ziel":
                # W1-3: Abbruch für ein anderes Ziel; ``app`` startet gleich neu. HA sieht keinen Fehler: der Stand bleibt „läuft“ (ohne ``prozent``)
                # bis zum ``SyncGestartet`` des Neustarts (oder bis zum schließenden Ende, wenn keiner folgt).
                return
            # ``herunterfahren``: der Sync endet wegen des Herunterfahrens (kein Fehler; schlägt es fehl, bleibt HA ruhig), ``regel``: die Regel hat den Sync nicht zugelassen, ``nicht_eingerichtet``: kein ``[sync]``; beides ist kein Fehler (12.1)
            zustand = "idle" if e.grund in ("regel", "nicht_eingerichtet", "nichts_zu_holen", "herunterfahren", "update") else "fehler"
            if e.grund == "nichts_zu_holen":
                # AW3-Annahme: ``app`` unterdrückt ein ``ziel_fehlt`` (5.5) und beantwortet es so; das ist kein Ergebnis eines Laufs, die letzten Werte bleiben
                self.sync = {**self.sync, "zustand": zustand}
                return
            self.sync = {**self.sync, "zustand": zustand, "letzter_ende": zeitstempel(jetzt.wall), "ergebnis": "abgebrochen", "grund": e.grund}
        elif isinstance(e, ev.UpdateZustand):
            # ``update.json`` (core-interface.md 12.1): ``version`` ist die laufende Version, ``ziel`` und ``rueckfall`` sind optional (mqtt-v1.md 3.3),
            # ``grund`` steht nur bei ``failed``. ``UpdateGestartet`` und ``SelbsttestErgebnis`` ändern den Status nicht: der Zustand kommt allein aus der Datei.
            u: dict[str, Any] = {"zustand": e.zustand, "version": e.version, "grund": e.grund if e.zustand == "failed" else None}
            if e.ziel is not None:
                u["ziel"] = e.ziel
            if e.zustand == "failed":
                u["rueckfall"] = e.rueckfall
            self.update = u

    def befehl(self, b: ev.Befehl, jetzt: Jetzt) -> None:
        """Die vom Kern ausgegebenen Befehle: ``ZustandMelden`` und ``Protokoll`` mit Ebene ERROR."""
        if isinstance(b, ev.ZustandMelden):
            self.zustand = b
        elif isinstance(b, ev.Protokoll) and b.ebene == "ERROR":
            self.letzter_fehler = {"zeit": zeitstempel(jetzt.wall), "text": f"{b.ereignis} {b.ergebnis}".strip()}

    # -- Abbildung --------------------------------------------------------------------

    def leser(self, mono: float) -> str:
        """Prüfpunkt Leser nach 12.2 (erste zutreffende Zeile)."""
        if self.leser_simulation:
            return "simulation"
        # ``proto_unbekannt`` ist nur als Zeile „fehler“ sinnvoll; es steht vor „noch kein Hallo“
        if self.ausfall == "proto_unbekannt":
            return "fehler"
        if self.hallo is None or self.ausfall in _GETRENNT:
            return "getrennt"
        if self.fehler_mono is not None and mono - self.fehler_mono <= LESER_FEHLER_FENSTER_S:
            return "fehler"
        return "ok"

    def _sync_json(self) -> dict[str, Any]:
        d = dict(self.sync)
        if d["zustand"] == "laeuft" and self._sync_prozent is not None:
            d["prozent"] = self._sync_prozent[0]  # B7: nur bei laufendem Sync, gedrosselt (siehe ``beobachte``)
        return d

    def als_dict(self, jetzt: Jetzt, serien: Sequence[ev.Serie], frei_mb: int | None) -> dict[str, Any]:
        """Status-JSON nach ``mqtt-v1.md`` 3.3 (``sync`` und ``update`` folgen den Ereignissen von ``sync`` und ``update``; ohne sie: kein Sync, kein Update)."""
        z = self.zustand
        serie = None
        if z is not None and z.serie_id is not None:
            name = next((s.name for s in serien if s.id == z.serie_id), z.serie_id)
            serie = {"id": z.serie_id, "name": name}
        folge = {"name": z.folge, "track": z.track or 0} if z is not None and z.folge is not None else None
        zustand = "leer" if z is None else ("herunterfahren" if z.strom == "herunterfahren" else z.sitzung)
        k = self.konfig
        d = {
            "v": 1,
            "ts": zeitstempel(jetzt.wall),
            "zustand": zustand,
            "lernmodus": bool(z.lernmodus) if z is not None else False,
            "serie": serie,
            "folge": folge,
            "akku_prozent": self.akku,
            "lader": self.lader,
            "netz": self.netz,
            "sync": self._sync_json(),
            "speicher_frei_mb": frei_mb,
            "version": __version__,
            "commit": __commit__,
            "firmware": self.hallo.fw if self.hallo is not None else None,
            "protokoll": max(PROTO_UNTERSTUETZT),
            "leser": self.leser(jetzt.mono),
            "letzter_fehler": self.letzter_fehler,
            "zeitquelle": jetzt.zeit_quelle,
            "zeit_ok": jetzt.zeit_ok,
            "konfig": {"revision": k.revision, "liste_id": k.liste_id} if k is not None else {"revision": 0, "liste_id": ""},
            "update": dict(self.update),
        }
        if z is not None:
            d["figur_liegt"] = bool(z.figur_liegt)  # Lücke ohne Netz (L3, E7): liegt ein Tobie? (Leser unterbrochen gilt als liegend; unbekannte und gesperrte Karte: wahr)
        if z is not None:
            d["folge_fertig"] = bool(z.folge_fertig)  # Folge fertig (N3-B2): fertig gespielt, abgehoben, kein Tobie (nur bei ``pausiert``)
        if z is not None and z.still is not None:
            # Ohne Überraschung (04.12.): optionales Feld ``still``; ``serie_id`` und ``folge`` nur bei ``fehlt`` (``folge`` ``None`` bei einem Ziel ``serie``)
            d["still"] = {"grund": z.still, **({"serie_id": z.still_serie, "folge": z.still_folge} if z.still == "fehlt" and z.still_serie is not None else {})}
        if self.zusatz is not None:
            d.update(self.zusatz())
        return d

