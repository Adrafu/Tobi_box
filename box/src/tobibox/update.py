"""Box-Update, Seite des Dienstes (``docs/designs/box-update.md`` 5.2, 5.7; ``core-interface.md`` Punkt 17; ``data-model.md`` Abschnitt 7).

Der Dienst (Benutzer ``tobibox``) **löst nur aus und liest**: Er legt ``anfrage.json`` an, startet ``tobibox-update.service`` (``sudo``) und liest
``/var/lib/tobibox-update/update.json``. Gebaut wird in ``update.sh``, geprüft und zurückgelegt vom Wächter (beides Systemteile unter ``deploy/pi/``,
nicht hier). Der Dienst schreibt ``update.json`` **nie**.

* ``lese_update_json``: streng, ohne Symlink, höchstens 4 KB; eine kaputte Datei gilt als nicht vorhanden (Zustand ``ok``).
* ``schreibe_atomar``: neue Datei im selben Ordner, ``fsync``, umbenennen. Der Ordner ``/var/lib/tobibox/update`` ist ``root:tobibox 0730``: der Dienst darf anlegen
  und umbenennen, **nicht listen**; das ``fsync`` des Ordners ist deshalb nur ein Versuch (ein ``open`` ohne Leserecht scheitert, das ist kein Fehler).
* ``UpdateDienst``: Auslöser, Beobachter von ``update.json`` (alle ``LESEN_ALLE_S``, Ereignisse ``UpdateZustand`` und ``UpdateGestartet``) und Melder des Ergebnisses
  an HA (genau einmal je ``ergebnis_id``, Merkdatei ``gemeldet``). Alle Wege, Kommandos und Messungen kommen über den Konstruktor; die Tests brauchen weder ``sudo``
  noch ``/opt`` noch ``/var/lib``.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import shutil
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from . import events as ev
from .eventlog import logge
from .stand import ist_commit, ist_version, lese_bytes, version_tupel

#: ``update.json`` (root-eigen, alle lesen) und der Ordner, in dem der Dienst Dateien anlegt (``data-model.md`` 7)
UPDATE_ORDNER = Path("/var/lib/tobibox-update")
UPDATE_JSON = "update.json"
ANFRAGE_ORDNER_NAME = "update"  # ``<zustand>/update/``: ``anfrage.json``, ``pruefung.json``, ``gemeldet``
ANFRAGE = "anfrage.json"
PRUEFUNG = "pruefung.json"
GEMELDET = "gemeldet"
OPT_ORDNER = Path("/opt/tobibox")  # das Dateisystem, auf dem die Stände entstehen (Platzprüfung)

UPDATE_JSON_MAX = 4096
SCHEMA_UPDATE = 2
SCHEMA_ANFRAGE = 1
SCHEMA_PRUEFUNG = 1
LESEN_ALLE_S = 5.0  # höchstens alle 5 s (core-interface.md 12.1)
GEMELDET_MAX = 128
ZUSTAENDE = ("ok", "laeuft", "testing", "zurueck", "failed")

#: **Genau diese** Kommandozeile (sudoers-Zeile ohne Platzhalter, Design 5.2). Nie mit Argumenten aus dem Befehl bauen.
START_KOMMANDO = ("sudo", "/usr/bin/systemctl", "start", "--no-block", "tobibox-update.service")
START_FRIST_S = 15.0

#: Platzbedarf eines Standes (Klon, ``pip``, venv, Töne) in MB. VORLÄUFIG, wie in ``deploy/pi/bin/update.sh`` (300): erst die Messung F-U1 an Box 1 legt ihn fest.
STAND_BEDARF_MB = 300
PLATZ_RESERVE_MB = 100

TEXT_PLATZ = "Die Box hat zu wenig freien Platz für das Update."
TEXT_DOWNGRADE = "Diese Version ist nicht neuer als die laufende."
TEXT_FEHLGESCHLAGEN = "Diese Version ist schon einmal fehlgeschlagen."
TEXT_UNGUELTIG = "Version oder Commit des Befehls sind ungültig."
TEXT_LAEUFT = "Es läuft schon ein Update."
TEXT_START = "Das Update konnte nicht gestartet werden."
TEXT_WACHTER = "Der Update-Wächter antwortet nicht; die Sperren des Updates sind aufgehoben."

#: CU1-1: Der Dienst hat eine eigene Notbremse. Bleibt dieselbe Stufe (Zustand und Prüfung/Ziel) so lange stehen, ist der Wächter ausgefallen (seine Fristen
#: sind 6 min in ``testing`` und 9 min in ``laeuft``): die Sperren fallen, der Dienst meldet ``fehler`` (``update``, ``wachter_ausgefallen``). Die Uhr ist die
#: Monotonuhr des Dienstes; ein Neustart des Dienstes beginnt neu zu zählen (harmlos).
NOTBREMSE_TESTING_S = 15 * 60.0
NOTBREMSE_LAEUFT_S = 20 * 60.0
#: CU1-4: so lange nach dem Auslösen gilt „läuft schon“, bis ``update.json`` etwas anderes sagt
IM_GANGE_S = 30.0


@dataclass(frozen=True, slots=True)
class UpdateJson:
    """Der gelesene Inhalt von ``update.json`` (nur, was der Dienst braucht; Unbekanntes wird ignoriert)."""

    zustand: str
    version: str
    commit: str | None
    ziel: str | None
    ziel_commit: str | None
    pruef_id: str | None
    rueckfall: bool
    grund: str | None
    grund_code: str | None
    ergebnis_id: str | None
    fehlgeschlagen: tuple[str, ...]


def _text_oder_none(wert: object, max_len: int) -> str | None | bool:
    """``None`` bleibt ``None``, ein Text bis ``max_len`` Zeichen bleibt Text, alles andere ist ``False`` (ungültig)."""
    if wert is None:
        return None
    if isinstance(wert, str) and len(wert) <= max_len:
        return wert
    return False


def parse_update_json(roh: bytes) -> UpdateJson | None:
    """Streng nach ``data-model.md`` 7.1; ``None`` bei jeder Abweichung (die Datei gilt dann als nicht vorhanden)."""
    try:
        d = json.loads(roh.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(d, dict) or d.get("schema_version") != SCHEMA_UPDATE or isinstance(d.get("schema_version"), bool):
        return None  # eine ältere Fassung (``schema_version`` 1) wird nicht mehr gelesen
    zustand, version = d.get("zustand"), d.get("version")
    if zustand not in ZUSTAENDE or not ist_version(version):
        return None
    commit, ziel, ziel_commit = d.get("commit"), d.get("ziel"), d.get("ziel_commit")
    if (commit is not None and not ist_commit(commit)) or (ziel is not None and not ist_version(ziel)) or (ziel_commit is not None and not ist_commit(ziel_commit)):
        return None
    pruef_id, grund, grund_code, ergebnis_id = (_text_oder_none(d.get(k), n) for k, n in (("pruef_id", 64), ("grund", 300), ("grund_code", 40), ("ergebnis_id", 64)))
    if False in (pruef_id, grund, grund_code, ergebnis_id):
        return None
    rueckfall = d.get("rueckfall", False)
    liste = d.get("fehlgeschlagen", [])
    if not isinstance(rueckfall, bool) or not isinstance(liste, list) or len(liste) > 20 or not all(ist_version(v) for v in liste):
        return None
    return UpdateJson(
        zustand, version, commit, ziel, ziel_commit, pruef_id, rueckfall, grund, grund_code, ergebnis_id, tuple(liste),  # type: ignore[arg-type]
    )


def lese_update_json(ordner: Path | str = UPDATE_ORDNER) -> UpdateJson | None:
    roh = lese_bytes(Path(ordner) / UPDATE_JSON, UPDATE_JSON_MAX)
    return parse_update_json(roh) if roh is not None else None


def lese_update_datei(ordner: Path | str = UPDATE_ORDNER) -> tuple[UpdateJson | None, bool, str]:
    """``(Inhalt, Datei vorhanden, Kennung der Rohdaten)``. ``Inhalt`` ist ``None``, wenn die Datei fehlt **oder nicht lesbar** ist; ``vorhanden`` unterscheidet
    beides (CU1-7)."""
    pfad = Path(ordner) / UPDATE_JSON
    roh = lese_bytes(pfad, UPDATE_JSON_MAX)
    vorhanden = roh is not None or os.path.lexists(pfad)
    kennung = hashlib.sha1(roh).hexdigest() if roh is not None else "-"  # noqa: S324 - nur zum Wiedererkennen
    return (parse_update_json(roh) if roh is not None else None), vorhanden, kennung


def loesche_pruefung(ordner: Path | str) -> None:
    """Eine alte ``pruefung.json`` vor einem neuen Lauf entfernen (CU1-6); der Ordner erlaubt Löschen ohne Auflisten."""
    with contextlib.suppress(OSError):
        os.unlink(Path(ordner) / PRUEFUNG)


def schreibe_atomar(ordner: Path | str, name: str, daten: bytes) -> None:
    """Neue Datei im selben Ordner (``O_EXCL``, kein Symlink), ``fsync``, umbenennen, ``fsync`` des Ordners (nur wenn er sich öffnen lässt).

    Der Ordner der Anfragen ist für den Dienst ``0730`` (anlegen, umbenennen, nicht listen): Das Öffnen des Ordners zum ``fsync`` scheitert dort mit
    ``EACCES``; das ist erwartet und kein Fehler."""
    ordner = Path(ordner)
    tmp = ordner / f".{name}.{uuid.uuid4().hex[:12]}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0), 0o640)
    try:
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(daten)
                f.flush()
                os.fsync(f.fileno())
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise
        os.replace(tmp, ordner / name)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
    with contextlib.suppress(OSError):
        dfd = os.open(ordner, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)


def _json_bytes(d: dict) -> bytes:
    return (json.dumps(d, ensure_ascii=False, separators=(", ", ": ")) + "\n").encode("utf-8")


def schreibe_anfrage(ordner: Path | str, *, version: str, commit: str, befehl_id: str, boot_id: str | None, uptime_s: float) -> None:
    """``anfrage.json`` (``data-model.md`` 7.2). ``boot_id`` und ``uptime_s`` stammen vom **System** (``/proc``), nicht vom Dienst: ``update.sh`` vergleicht sie damit."""
    schreibe_atomar(ordner, ANFRAGE, _json_bytes({
        "schema_version": SCHEMA_ANFRAGE, "version": version, "commit": commit, "befehl_id": befehl_id,
        "boot_id": boot_id or "", "uptime_s": round(uptime_s, 1),
    }))


def schreibe_pruefung(ordner: Path | str, *, pruef_id: str, bestanden: bool, grund: str | None, hart: dict, weich: dict, version: str) -> None:
    """``pruefung.json`` (``data-model.md`` 7.3)."""
    schreibe_atomar(ordner, PRUEFUNG, _json_bytes({
        "schema_version": SCHEMA_PRUEFUNG, "pruef_id": pruef_id, "bestanden": bestanden, "grund": grund,
        "hart": hart, "weich": weich, "version": version,
    }))


def system_uptime_s() -> float:
    """Uptime des **Systems** (``/proc/uptime``), nicht des Dienstes. Ohne ``/proc`` (Mac) die monotone Uhr; dort wird nichts gesendet."""
    try:
        return float(Path("/proc/uptime").read_text(encoding="ascii").split()[0])
    except (OSError, ValueError, IndexError):
        return time.monotonic()


def frei_mb(pfad: Path | str = OPT_ORDNER) -> int | None:
    """Freier Platz des Dateisystems, auf dem die Stände liegen (nicht der Medienordner); ``None``, wenn es ihn nicht gibt (Mac)."""
    try:
        return shutil.disk_usage(pfad).free // (1024 * 1024)
    except OSError:
        return None


#: Rückgabe von ``Starter``: Rückgabecode des Kommandos (``0``: gestartet)
Starter = Callable[[tuple[str, ...]], Awaitable[int]]


async def starte_kommando(argv: tuple[str, ...]) -> int:
    """Das einzige ``sudo``: genau ``START_KOMMANDO``. Läuft mit Frist; ein hängendes Kommando wird beendet und heißt Fehler."""
    proc = await asyncio.create_subprocess_exec(*argv, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    try:
        return await asyncio.wait_for(proc.wait(), START_FRIST_S)
    except asyncio.TimeoutError:
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        with contextlib.suppress(Exception):
            await proc.wait()
        return -1


class UpdateDienst:
    """Auslösen, Beobachten und Melden. Eine Instanz je ``App``."""

    def __init__(
        self,
        *,
        laufende_version: str,
        anfrage_ordner: Path | str,
        update_ordner: Path | str = UPDATE_ORDNER,
        opt_ordner: Path | str = OPT_ORDNER,
        ausgabe: Callable[[ev.Ereignis], None],
        melde_fehler: Callable[[str, str, str], bool] | None = None,
        boot_id: Callable[[], str | None] = lambda: None,
        uptime: Callable[[], float] = system_uptime_s,
        frei: Callable[[Path], int | None] = frei_mb,
        starter: Starter = starte_kommando,
        simuliert: bool = True,
        mono: Callable[[], float] = time.monotonic,
    ) -> None:
        self.laufende_version = laufende_version
        self.anfrage_ordner = Path(anfrage_ordner)
        self.update_ordner = Path(update_ordner)
        self.opt_ordner = Path(opt_ordner)
        self._ausgabe = ausgabe
        self._melde_fehler = melde_fehler
        self._boot_id = boot_id
        self._uptime = uptime
        self._frei = frei
        self._starter = starter
        self.simuliert = simuliert
        self._mono = mono
        self.aktuell: UpdateJson | None = None  # zuletzt gelesen (``None``: keine gültige Datei, Zustand ``ok``)
        self._gesehen: tuple | None = None
        self.notbremse = False  # CU1-1: die Sperren sind abgelaufen (Wächter ausgefallen)
        self._stufe: tuple | None = None
        self._stufe_seit = 0.0
        self._notbremse_gemeldet = False
        self._im_gange: tuple[float, str | None] | None = None  # CU1-4: (Ende des Fensters, ``ergebnis_id`` beim Auslösen)
        self.verworfene_lesungen = 0  # CU1-7: wie oft eine vorhandene, aber nicht lesbare Datei gesehen wurde (je Änderung der Datei einmal)
        self._verworfen_kennung: str | None = None
        self._marke_offen: str | None = None  # ``ergebnis_id``, deren Marke ``gemeldet`` noch geschrieben werden muss
        self._gemeldet: str | None = self._lese_gemeldet()

    # -- Zustand lesen ---------------------------------------------------------------------------------------

    @property
    def zustand(self) -> str:
        """Der Zustand, nach dem sich der Kern richtet. Nach der Notbremse (CU1-1) ist es ``ok``, auch wenn die Datei noch ``laeuft``/``testing`` sagt."""
        if self.notbremse:
            return "ok"
        return self.aktuell.zustand if self.aktuell is not None else "ok"

    @property
    def zustand_datei(self) -> str:
        return self.aktuell.zustand if self.aktuell is not None else "ok"

    @property
    def sperrt_sync(self) -> bool:
        """``laeuft`` und ``testing``: kein neuer Sync (Punkt 17). Nicht mehr nach der Notbremse."""
        return self.zustand in ("laeuft", "testing")

    def _lese_datei(self) -> UpdateJson | None:
        """Die Datei lesen. Eine vorhandene, aber nicht lesbare Datei (CU1-7): ein WARNING je Änderung, und stand der letzte gültige Zustand auf
        ``laeuft``/``testing``, bleibt er bis zur nächsten gültigen Datei (konservativ: die Sperren fallen nicht stumm)."""
        u, vorhanden, kennung = lese_update_datei(self.update_ordner)
        if u is not None or not vorhanden:
            self._verworfen_kennung = None
            return u
        if kennung != self._verworfen_kennung:
            self._verworfen_kennung = kennung
            self.verworfene_lesungen += 1
            logge("update", "WARNING", "lesen", "update_json_nicht_lesbar", daten={"behalten": self.zustand_datei})
        if self.aktuell is not None and self.aktuell.zustand in ("laeuft", "testing"):
            return self.aktuell
        return None

    def _notbremse_pruefen(self, u: UpdateJson | None) -> None:
        if u is None or u.zustand not in ("laeuft", "testing"):
            self._stufe, self.notbremse, self._notbremse_gemeldet = None, False, False
            return
        stufe = (u.zustand, u.pruef_id, u.ziel, u.ziel_commit)
        jetzt = self._mono()
        if stufe != self._stufe:
            self._stufe, self._stufe_seit, self.notbremse, self._notbremse_gemeldet = stufe, jetzt, False, False
            return
        grenze = NOTBREMSE_LAEUFT_S if u.zustand == "laeuft" else NOTBREMSE_TESTING_S
        if not self.notbremse and jetzt - self._stufe_seit > grenze:
            self.notbremse = True
            logge("update", "ERROR", "notbremse", "waechter_ausgefallen", daten={"zustand": u.zustand, "ziel": u.ziel, "seit_s": round(jetzt - self._stufe_seit)})

    @property
    def version(self) -> str:
        """Die laufende Version: aus ``update.json``, sonst aus ``VERSION`` (``tobibox.__version__``)."""
        return self.aktuell.version if self.aktuell is not None else self.laufende_version

    def lese(self) -> list[ev.Ereignis]:
        """``update.json`` neu lesen. Gibt die Ereignisse für eine **Änderung** zurück (leer, wenn alles gleich ist): ``UpdateZustand`` und beim Eintritt in
        ``laeuft`` zusätzlich ``UpdateGestartet``."""
        u = self._lese_datei()
        self.aktuell = u
        self._notbremse_pruefen(u)
        schluessel = (
            (self.zustand, u.version, u.ziel, u.rueckfall, u.grund, u.fehlgeschlagen) if u is not None else ("ok", self.laufende_version, None, False, None, ())
        )
        if schluessel == self._gesehen:
            return []
        vorher, self._gesehen = self._gesehen, schluessel
        zustand, version, ziel, rueckfall, grund, fehlgeschlagen = schluessel
        e: list[ev.Ereignis] = [ev.UpdateZustand(zustand, version, ziel, rueckfall, grund, fehlgeschlagen)]  # type: ignore[arg-type]
        if zustand == "laeuft" and (vorher is None or vorher[0] != "laeuft") and ziel is not None:
            e.append(ev.UpdateGestartet(ziel, (u.ziel_commit or "") if u is not None else ""))
        logge("update", "INFO", "zustand", zustand, daten={"version": version, "ziel": ziel, "rueckfall": rueckfall, "grund": grund})
        return e

    def anfangszustand(self) -> list[ev.Ereignis]:
        """Beim Dienststart, **vor** ``Bereit``: der Kern kennt ``testing`` schon, wenn der erste Tobie aufgelegt wird."""
        return self.lese()

    async def lauf(self) -> None:
        """Alle ``LESEN_ALLE_S`` lesen, Änderungen in den Kern geben, das Ergebnis melden."""
        while True:
            await asyncio.sleep(LESEN_ALLE_S)
            self.takt(sofort=False)
            if self._marke_offen is not None:  # CU1-9: ``fsync`` auf der SD-Karte nicht im Ereignisthread
                await asyncio.to_thread(self._schreibe_marke)

    def takt(self, sofort: bool = True) -> None:
        try:
            for e in self.lese():
                self._ausgabe(e)
            self.melde_ergebnis(sofort=sofort)
            self.melde_notbremse()
        except Exception as ex:  # noqa: BLE001 - ein Lesefehler darf die Box nie anhalten
            logge("update", "ERROR", "lesen", "fehler", daten={"detail": repr(ex)[:200]})

    # -- Ergebnis an HA, genau einmal je ergebnis_id ------------------------------------------------------------

    def _lese_gemeldet(self) -> str | None:
        roh = lese_bytes(self.anfrage_ordner / GEMELDET, GEMELDET_MAX)
        if roh is None:
            return None
        try:
            text = roh.decode("utf-8").strip()
        except UnicodeDecodeError:
            return None
        return text or None

    def _schreibe_marke(self) -> None:
        ergebnis_id, self._marke_offen = self._marke_offen, None
        if ergebnis_id is None:
            return
        try:
            schreibe_atomar(self.anfrage_ordner, GEMELDET, (ergebnis_id + "\n").encode("utf-8"))
        except OSError as ex:  # die Meldung ist raus; ohne Marke käme sie nach einem Neustart noch einmal
            logge("update", "WARNING", "gemeldet_marke", "fehler", daten={"detail": repr(ex)[:200]})

    def melde_ergebnis(self, sofort: bool = True) -> bool:
        """Steht ``update.json`` auf ``failed`` mit einer ``ergebnis_id``, die noch nicht gemeldet ist: einmal ``fehler`` an HA, danach die Merkdatei ``gemeldet``.

        Die Marke wird **erst nach einem erfolgreichen Senden** geschrieben: Ohne MQTT-Verbindung (zum Beispiel gleich nach einem Rückfall-Neustart) liefert der
        Melder ``False``, und der nächste Takt versucht es noch einmal. ``True``: es wurde gemeldet."""
        u = self.aktuell
        if u is None or u.zustand != "failed" or not u.ergebnis_id or u.ergebnis_id == self._gemeldet:
            return False
        code = "rueckfall" if u.rueckfall else "update_fehlgeschlagen"
        text = u.grund or ("Zurück auf den vorigen Stand." if u.rueckfall else "Das Update ist fehlgeschlagen.")
        if self._melde_fehler is not None and not self._melde_fehler("update", code, text):
            return False
        self._gemeldet = u.ergebnis_id
        logge("update", "INFO", "ergebnis_gemeldet", code, daten={"ergebnis_id": u.ergebnis_id, "ziel": u.ziel})
        self._marke_offen = u.ergebnis_id
        if sofort:
            self._schreibe_marke()
        return True

    def melde_notbremse(self) -> bool:
        """Nach der Notbremse einmal ``fehler`` an HA (``False`` ohne Verbindung: der nächste Takt versucht es noch einmal)."""
        if not self.notbremse or self._notbremse_gemeldet:
            return False
        if self._melde_fehler is not None and not self._melde_fehler("update", "wachter_ausgefallen", TEXT_WACHTER):
            return False
        self._notbremse_gemeldet = True
        return True

    # -- Auslösen (UpdateStarten) --------------------------------------------------------------------------------

    def bedingung(self, version: str, commit: str) -> str | None:
        """Die Bedingungen, die erst der Ausführer prüft (Punkt 17), **in dieser Reihenfolge** nach den fünf von ``idle``: Platz, kein Downgrade, nicht schon
        fehlgeschlagen, Form. Text für ``befehl_abgelehnt``/``detail``; ``None``: alles erfüllt. (Ist ``update.json`` schon ``laeuft`` oder ``testing``, gilt
        „Es läuft schon ein Update.“, falls ``idle`` den Zustand noch nicht kannte.)"""
        if self.zustand_datei in ("laeuft", "testing") or self._im_gange_offen():
            return TEXT_LAEUFT
        if not (ist_version(version) and ist_commit(commit)):
            return TEXT_UNGUELTIG
        frei = self._frei(self.opt_ordner)
        if frei is not None and frei < STAND_BEDARF_MB + PLATZ_RESERVE_MB:
            return TEXT_PLATZ
        if version_tupel(version) <= version_tupel(self.version):
            return TEXT_DOWNGRADE
        if self.aktuell is not None and version in self.aktuell.fehlgeschlagen:
            return TEXT_FEHLGESCHLAGEN
        return None

    def _im_gange_offen(self) -> bool:
        """CU1-4: zwischen dem Auslösen und dem ersten Schreiben von ``update.json`` durch ``update.sh`` gilt „läuft schon“ (höchstens ``IM_GANGE_S``). Ende, sobald
        die Datei ``laeuft``/``testing`` sagt oder ein **neues** ``failed`` (andere ``ergebnis_id``) zeigt, zum Beispiel eine schnelle Ablehnung."""
        if self._im_gange is None:
            return False
        bis, ergebnis_id = self._im_gange
        u = self.aktuell
        if self._mono() >= bis or (u is not None and (u.zustand in ("laeuft", "testing") or (u.zustand == "failed" and u.ergebnis_id != ergebnis_id))):
            self._im_gange = None
            return False
        return True

    async def ausloesen(self, b: ev.UpdateStarten) -> str | None:
        """``UpdateStarten`` ausführen. Gibt ``None`` zurück (gestartet oder simuliert) oder den ``detail``-Text einer Ablehnung (``befehl_abgelehnt``)
        beziehungsweise ``TEXT_START`` (das Kommando scheiterte; der Aufrufer meldet es als ``fehler``)."""
        self.lese_still()
        grund = self.bedingung(b.version, b.commit)
        if grund is not None:
            logge("update", "WARNING", "ausloesen", "abgelehnt", daten={"befehl_id": b.befehl_id, "detail": grund})
            return grund
        if self.simuliert:
            # Mac und Simulation: nur ins Journal, kein ``sudo`` und keine Datei (der Ordner der Anfragen gehört dort niemandem)
            logge("update", "INFO", "ausloesen", "simuliert", daten={
                "befehl_id": b.befehl_id, "version": b.version, "commit": b.commit, "kommando": " ".join(START_KOMMANDO),
            })
            return None
        boot_id = self._boot_id()
        if not boot_id:  # CU1-11: ohne Boot-ID verwirft ``update.sh`` die Anfrage still; dann gar nicht erst auslösen
            logge("update", "ERROR", "ausloesen", "ohne_boot_id", daten={"befehl_id": b.befehl_id})
            return TEXT_START
        self._im_gange = (self._mono() + IM_GANGE_S, self.aktuell.ergebnis_id if self.aktuell is not None else None)
        try:
            await asyncio.to_thread(
                schreibe_anfrage, self.anfrage_ordner, version=b.version, commit=b.commit, befehl_id=b.befehl_id,
                boot_id=boot_id, uptime_s=self._uptime(),
            )
        except OSError as ex:
            self._im_gange = None
            logge("update", "ERROR", "ausloesen", "anfrage_fehler", daten={"befehl_id": b.befehl_id, "detail": repr(ex)[:200]})
            return TEXT_START
        code = await self._starter(START_KOMMANDO)
        if code != 0:
            self._im_gange = None
            logge("update", "ERROR", "ausloesen", "start_fehler", daten={"befehl_id": b.befehl_id, "code": code})
            with contextlib.suppress(OSError):
                os.unlink(self.anfrage_ordner / ANFRAGE)  # sonst läge sie bis zum nächsten Versuch herum (``update.sh`` verwirft sie nach 300 s ohnehin)
            return TEXT_START
        logge("update", "INFO", "ausloesen", "gestartet", daten={"befehl_id": b.befehl_id, "version": b.version, "commit": b.commit})
        return None

    def lese_still(self) -> None:
        """Den Zustand frisch lesen, ohne Ereignisse zu geben (der nächste Takt gibt sie): damit prüft ``bedingung`` mit dem Stand von jetzt."""
        self.aktuell = self._lese_datei()
