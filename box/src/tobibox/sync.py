"""Medien-Sync: rsync vom QNAP auf die Box (Design „Netz, Sync, Strom“, AP 3.4; CUJ 9 und 12).

Aufbau wie ``outbox.py`` und ``sounds.py``: eine async-Klasse ``Sync``, die nichts importiert, was
Netz, Strom oder MPD besitzt. Netz-Klasse, Laderstand und Akku bekommt sie als Eingabe
(``setze_netz``, ``setze_lader``, ``setze_akku``), die spielende Datei und das Neueinlesen von MPD über
zwei Haken. Die Ereignisse gehen über den Haken ``ausgabe``. Verdrahtet wird sie erst in AP 3.7.

Ablauf eines Syncs:

1. Regel: ``home`` immer; ``hotspot`` nur am Lader oder bei Akku über 50 %; ``offline`` nie. Sonst
   ``SyncAbgebrochen("regel")`` (ohne ``SyncGestartet``). Im Hotspot gibt es kein Datenlimit (Entscheidung C).
2. ``SyncGestartet``. Quelle prüfen (``--list-only``): fehlt sie, ``quelle_fehlt``; ist sie leer, ``quelle_leer``.
3. Trockenlauf (``--dry-run --itemize-changes --stats``): Zeilen ``*deleting`` zählen. Mehr als 20 % der
   vorhandenen Dateien: ``zu_viele_loeschungen``. Reicht der freie Platz (übertragene Größe plus Reserve) nicht:
   ``kein_platz``.
4. Echter Lauf mit ``--delete``, ``--partial-dir`` und ``--temp-dir`` (absolut, außerhalb des Medienordners, gleiches
   Dateisystem). rsync schreibt eine Datei sonst zuerst als ``.name.XXXXXX`` in den Zielordner; ``--temp-dir`` verhindert das.
   Halbe Dateien liegen nur außerhalb, MPD sieht sie nie; jede Datei wird erst fertig an ihren Platz umbenannt (atomar).
   **Kein ``--delay-updates``** (AP 3.7, Fund aus CUJ 9): Mit einem absoluten ``--partial-dir`` hält rsync die zurückgestellten
   Dateien flach unter ihrem Dateinamen. Zwei Serien mit je einer ``serie.json`` stoßen dort zusammen, der Sync bricht mit
   ``rsync_fehler`` ab. Ein relatives ``--partial-dir`` (in jedem Ordner) wäre dafür sicher, läge aber im Medienordner, wo MPD
   es sehen könnte. Ohne ``--delay-updates`` ist je Datei höchstens eine halbe Datei unterwegs, und zwar außerhalb.
   Die gerade spielende Datei (MPD ``currentsong``) ist per ``--exclude`` ausgenommen; das schützt sie auch
   vor ``--delete``. Ihre Änderung wartet auf den nächsten Abgleich.
5. MPD neu einlesen lassen (nicht beim Start), dann ``SyncFertig``.

**Auswahl je Box (01.12., ``docs/designs/auswahl-je-box.md``).** Hat die Box eine Auswahl gespeichert (``AuswahlSpeicher``), läuft statt des
Spiegelns ``_durchfuehren_auswahl``: Quelle ohne Auswahlregeln listen (``--list-only -r``, echte Größen), Plan (Kapazität nur aus wirklich
Löschbarem, Vorrang, Überspringen in ``immer``/``tobie``, ab ``haekchen`` streng), zwei Schutzgrenzen (25 % je Lauf und je 24 Stunden, rsync-Schutz
in Dateien) mit Warten auf Bestätigung, Trockenlauf, Platzprüfung, Vorab-Löschen, Holen mit **einer** Filterdatei ``var/auswahl.filter``
(``--include-from``, keine eigenen ``--exclude`` mehr), Aufräumen über Umbenennen in ``.loeschen-<n>``. Ohne je gesehene Auswahl bleibt das
bisherige Spiegeln (P7). Eine ungültige Auswahl ohne gespeicherten Stand bricht mit ``auswahl_ungueltig`` ab (P8).

Lautheit (Entscheidung J, 09.11.): Testmedien und Hörspiele tragen ReplayGain-Tags. Der Sync überträgt die
Dateien unverändert. Es gibt keine Neuberechnung auf der Box, denn ``rsgain`` läuft auf dem NAS. Darum
verändert der Sync nie Tags und verlangt keine Prüfsummen-Umgehung wie ``--checksum``.

Das Passwort steht nie in der Befehlszeile: ``--password-file`` (Pfad) oder die Umgebungsvariable
``RSYNC_PASSWORD`` nur für den Kindprozess. Das Protokoll enthält keine Passwörter.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import os
import re
import shutil
import signal
import subprocess
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import events as ev
from .auswahl import (
    LOESCHEN_PRAEFIX,
    TEILDATEI_ALTER_S,
    AuswahlSpeicher,
    Einheit,
    Plan,
    baue_filter,
    medien_bytes,
    parse_list_only,
    platz_toleranz,
    rechne_plan,
    scanne_lokal,
    schreibe_filter,
    stand_aus_plan,
    ueber_grenze,
    MIN_MEDIEN_BYTES,
)
from .config import SyncKonfig
from .eventlog import logge
from .syncregel import HOTSPOT_AKKU_MIN_PROZENT, sync_erlaubt

#: Im Hotspot ist der Sync erlaubt, wenn der Akku über dieser Grenze liegt (oder ein Lader dran ist). Eine Quelle: ``syncregel``.
AKKU_GRENZE_HOTSPOT = HOTSPOT_AKKU_MIN_PROZENT
#: Mehr als dieser Anteil an Löschungen (in Prozent der vorhandenen Dateien) bricht den Sync ab.
MAX_LOESCHEN_PROZENT = 20
IO_TIMEOUT_S = 60  # rsync ``--timeout``: so lange darf keine Daten fließen
VERBINDUNG_TIMEOUT_S = 15  # rsync ``--contimeout``
EINLESEN_BEENDEN_WARTEN_S = 5.0  # ``_nach_abbruch`` bei ``akku_tiefstand`` und ``dienst_beendet``: so lange auf das Ende von ``einlesen`` warten
ABBRUCH_WARTEN_S = 10.0  # nach SIGTERM so lange warten, dann SIGKILL
FORTSCHRITT_ABSTAND_S = 1.0
MPD_EINLESEN_MAX_S = 300.0
#: Zeitgrenze für jede MPD-Auskunft im Sync (``currentsong``, ``playlistinfo``; Runde 4, CB-9). Läuft sie ab, gilt „keine Auskunft“: nichts löschen.
MPD_AUSKUNFT_TIMEOUT_S = 10.0
#: Schrittweite beim Warten auf die zurückgehaltene Auswahl (CB-8): so oft wird auf Abbruch und Eintreffen geprüft.
AUSWAHL_WARTEN_SCHRITT_S = 0.5

#: Dinge, die der QNAP selbst anlegt und die nie auf die Box gehören.
def _ohne_gross_klein(name: str) -> str:
    """rsync kennt kein ``--ignore-case`` für Muster: Buchstaben als ``[Aa]`` schreiben."""
    return "".join(f"[{c.upper()}{c.lower()}]" if c.isalpha() else c for c in name)


#: Systemdateien und -ordner (11.11.): AppleDouble ``._*``, ``.DS_Store``, ``@eaDir``/``@Recycle``/``@…`` (QNAP/Synology),
#: ``.@__thumb``, ``.@__qini``, ``#recycle``, Windows ``Thumbs.db``, ``desktop.ini``, ``$RECYCLE.BIN``. Ohne Rücksicht auf
#: Groß-/Kleinschreibung, an jeder Tiefe. ``--exclude`` schützt sie auch vor ``--delete``: Liegt so etwas lokal, bleibt es.
AUSSCHLUESSE = (
    "@*",
    "._*",
    ".@__*",
    *(_ohne_gross_klein(n) for n in ("#recycle", "$RECYCLE.BIN", ".DS_Store", "Thumbs.db", "desktop.ini")),
    # Cover-Bilder (12.11., data-model.md "Sync"): die Box hat kein Display, sie braucht keine. Auch hier schützt
    # ``--exclude`` vor ``--delete``: ein schon auf der Box liegendes Cover bleibt (kein ``--delete-excluded``).
    *(_ohne_gross_klein(n) for n in ("cover*.jpg", "cover*.png", "folder.jpg")),
)

#: Ordner der HA-Medienverwaltung, die nie auf die Box gehören (Entscheidung M6, 09.11.): Upload-Zwischenablage, Papierkorb
#: und Eingang. Am Anfang der **Quelle** verankert (11.11.): rsync verankert ein ``/`` am Anfang an dem Ordner, der als Quelle
#: angegeben ist (URL mit Schrägstrich am Ende). Mit ``[sync] pfad`` ist das ``…/{modul}/{pfad}/``, nicht das Modul. ``--exclude`` schützt sie auch vor ``--delete``: Was die Box davon hätte, bleibt.
NIE_AUF_DIE_BOX = ("/_upload", "/_papierkorb", "/eingang")

#: rsync-Rückgabewerte, die auf ein weggefallenes Netz hindeuten (Socket, Datenstrom, Timeout, Verbindungs-Timeout).
_NETZ_CODES = {10, 12, 30, 35}
_VANISHED = 24  # Quelldatei verschwand während des Laufs: kein Fehler

_ITEM = re.compile(r"^([<>ch.*])([fdLDS])[^ ]{9} ")
_LOESCHEN = re.compile(r"^\*deleting\s+(.*)$")
# B10: nur echte ``--info=progress2``-Zeilen: Bytes, Prozent, Rate (``12,345  5%  1.2MB/s  0:00:01``); Itemize-Zeilen beginnen mit einem Buchstaben
_PROZENT = re.compile(r"^\s*(\d[\d.,]*)B?\s+(\d{1,3})%\s+\S*B/s")
_GROESSE = re.compile(r"Total transferred file size:\s*([\d.,]+)")

Ausgabe = Callable[[ev.Ereignis], "Awaitable[None] | None"]
AktuelleDatei = Callable[[], Awaitable["str | None"]]
Einlesen = Callable[[], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class SyncFortschritt(ev.Ereignis):
    """Zwischenstand eines laufenden Syncs (Lücke im Vertrag: ``core-interface.md`` kennt kein solches Ereignis).

    ``prozent`` ist der Gesamtfortschritt laut rsync (0 bis 100), ``dateien`` die bisher übertragenen Dateien.
    """

    prozent: int
    dateien: int


def regel_erlaubt(klasse: str | None, am_lader: bool | None, akku: int | None) -> bool:
    """Netz-Regel: ``home`` immer; ``hotspot`` am Lader oder bei Akku über 50 %; sonst nie. Die Regel steht in ``syncregel``."""
    return sync_erlaubt(klasse, am_lader, akku)[0]


def zu_viele_loeschungen(geloescht: int, vorhanden: int) -> bool:
    """Mehr als 20 % der vorhandenen Dateien (genau 20 % ist noch erlaubt; ganzzahlig gerechnet)."""
    return geloescht * 100 > vorhanden * MAX_LOESCHEN_PROZENT


#: Optionen, mit denen rsync auf der Quelle etwas löschen oder verändern würde (das gemeinsame Konto am QNAP darf schreiben).
_SCHREIBENDE_OPTIONEN = ("--remove-source-files", "--remove-sent-files", "--del-source", "--delete-source")


def pruefe_nur_lesend(cmd: Sequence[str]) -> None:
    """Die Box benutzt rsync nur zum Abholen (11.11.): Quelle ist immer der Server, Ziel immer ein lokaler Pfad.

    Das Konto am QNAP darf schreiben; dieser Schutz sorgt dafür, dass die Box es nie tut. ``--delete`` wirkt nur
    auf das Ziel, also lokal. Verstöße sind Programmfehler (``ValueError``), nie Laufzeitfehler des Netzes."""
    args = list(cmd)
    for a in args:
        if a.split("=", 1)[0] in _SCHREIBENDE_OPTIONEN:
            raise ValueError(f"rsync darf nie auf dem Server schreiben oder löschen: {a}")
    orte = [a for a in args if a.startswith("rsync://")]
    if len(orte) != 1:
        raise ValueError("rsync braucht genau eine Server-Quelle")
    i = args.index(orte[0])
    if i != len(args) - 1 and i != len(args) - 2:
        raise ValueError("die Server-Adresse muss die Quelle sein (vor dem Ziel)")
    ziel = args[i + 1 :]
    if not ziel and "--list-only" not in args:
        raise ValueError("der Server steht am Ende: das wäre ein Ziel (nur ``--list-only`` hat kein lokales Ziel)")
    if len(ziel) > 1:
        raise ValueError("höchstens ein Ziel nach der Quelle")
    if ziel and (ziel[0].startswith("rsync://") or ":" in ziel[0].split("/", 1)[0] or not ziel[0].startswith("/")):
        raise ValueError(f"das Ziel muss ein lokaler absoluter Pfad sein: {ziel[0]}")


class RsyncUngeeignet(Exception):
    """Das gefundene rsync ist zu alt oder Apples openrsync (Protokoll 29): der Sync liefe nicht."""


_PROTOKOLL = re.compile(r"protocol version\s+(\d+)")


def pruefe_rsync_ausgabe(ausgabe: str, rsync: str = "rsync") -> None:
    """Prüft die Ausgabe von ``rsync --version``: openrsync oder Protokoll unter 30 (rsync vor 3.0) lehnt der Dienst ab."""
    text = ausgabe.lower()
    m = _PROTOKOLL.search(ausgabe)
    protokoll = int(m.group(1)) if m else None
    if "openrsync" in text or protokoll is None or protokoll < 30:
        raise RsyncUngeeignet(
            f"rsync zu alt bzw. openrsync (Apples rsync, Protokoll 29): '{rsync}' taugt nicht für den Sync. "
            "Bitte `brew install rsync` und in [sync] rsync = \"/opt/homebrew/bin/rsync\" eintragen."
        )


def pruefe_rsync(rsync: str = "rsync") -> None:
    """Beim Start: ``rsync --version`` fragen und prüfen. Fehlt das Programm, ist das ebenfalls ein klarer Fehler."""
    try:
        r = subprocess.run([rsync, "--version"], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RsyncUngeeignet(f"rsync nicht ausführbar ('{rsync}': {e}). Auf dem Mac: `brew install rsync` und [sync] rsync setzen.") from e
    pruefe_rsync_ausgabe(r.stdout + r.stderr, rsync)


def _maskiere(pfad: str) -> str:
    """Muster für ``--exclude``: Platzhalter im Dateinamen ausschalten."""
    return re.sub(r"([*?\[\\])", r"\\\1", pfad)


def _entferne_pfad(pfad: Path) -> None:
    try:
        if pfad.is_dir() and not pfad.is_symlink():
            shutil.rmtree(pfad, ignore_errors=True)
        else:
            pfad.unlink()
    except OSError:
        pass


def _summe_lokal(lokal: dict[str, dict[str, int]], pfade: Sequence[str]) -> int:
    """Bytes der lokalen Dateien, die rsync löschen würde (``Ordner/relativer/Pfad``)."""
    n = 0
    for p in pfade:
        o, _, rest = p.partition("/")
        n += lokal.get(o, {}).get(rest, 0)
    return n


class _Abbruch(Exception):
    def __init__(self, grund: str, detail: str | None = None) -> None:
        super().__init__(grund)
        self.grund = grund
        self.detail = detail


class _NeueRevision(Exception):
    """Während des Laufs kam eine neue Auswahl-Revision: nichts mehr löschen, der Lauf endet normal, danach wird neu gerechnet (CB-3, G2-14)."""


class Sync:
    """Ein Sync auf einmal. ``start`` läuft im Hintergrund, ``abbrechen`` beendet ihn, Ergebnisse als Ereignisse."""

    def __init__(
        self,
        konfig: SyncKonfig,
        medien: str | Path,
        *,
        ausgabe: Ausgabe,
        aktuelle_datei: AktuelleDatei | None = None,
        einlesen: Einlesen | None = None,
        partial_dir: str | Path | None = None,
        rsync: str = "rsync",
        zusatz: Sequence[str] = (),
        freier_platz: Callable[[Path], int] | None = None,
        mono: Callable[[], float] = time.monotonic,
        umgebung: dict[str, str] | None = None,
        auswahl: AuswahlSpeicher | None = None,
        playlist_dateien: Callable[[], Awaitable[Sequence[str]]] | None = None,
        zeit: Callable[[], tuple[float, bool]] | None = None,
        platz: Callable[[Path], tuple[int, int]] | None = None,
        auswahl_warten_s: float = 0.0,
    ) -> None:
        self.konfig = konfig
        self.medien = Path(medien).absolute()
        part = partial_dir or konfig.partial_dir or self.medien.parent / ".rsync-partial"
        self.partial_dir = Path(part).absolute()
        #: rsync schreibt eine Datei zuerst als ``.name.XXXXXX`` neben das Ziel. Damit auch das nie im
        #: Medienordner liegt, zeigt ``--temp-dir`` neben den Partial-Ordner (gleiches Dateisystem).
        self.temp_dir = self.partial_dir.parent / ".rsync-tmp"
        if self.partial_dir == self.medien or self.medien in self.partial_dir.parents:
            raise ValueError("partial_dir muss außerhalb des Medienordners liegen")
        if self.temp_dir == self.medien or self.medien in self.temp_dir.parents:
            raise ValueError("der Ordner für rsync-Zwischendateien muss außerhalb des Medienordners liegen")
        self._ausgabe = ausgabe
        self._aktuelle_datei = aktuelle_datei
        self._einlesen = einlesen
        self._rsync = rsync
        self._zusatz = tuple(zusatz)  # nur für Tests (z. B. ``--bwlimit``)
        self._freier_platz_gegeben = freier_platz
        self._freier_platz = freier_platz or (lambda p: shutil.disk_usage(p).free)
        self._auswahl = auswahl  # ``None``: nie eine Auswahl (Tests, Box ohne Auswahl): immer Spiegeln
        self._playlist = playlist_dateien  # ``playlistinfo`` (Warteschlange): Pfade relativ zum Medienordner
        self._zeit = zeit or (lambda: (time.time(), True))  # (Wanduhr, ``zeit_ok``)
        self._platz_hook = platz  # (frei, gesamt) in Bytes
        #: CB-8 (Runde 4): Mit ``[mqtt]`` wartet der erste Sync nach dem Start höchstens so lange auf die zurückgehaltene Auswahl; 0 = nie warten
        self._auswahl_warten_s = auswahl_warten_s
        self._auswahl_gewartet = False
        self._geloescht = 0  # gelöscht im laufenden Lauf (rsync und Aufräumen); auch nach einem Abbruch gemeldet
        self._bytes_geplant = 0  # B10: geplante Bytes des nächsten ``_rsync_holen`` (Auswahl-Modus); 0 = rsync-Prozent
        self._holen_naechste: int | None = None  # B9: Revision des nächsten ``_rsync_holen`` (Auswahl-Modus); ``None`` = Alle-Modus
        self._holen_revision: int | None = None  # B9: Revision, für die der Lauf gerade im Auswahl-Modus holt (rsync läuft); sonst ``None``
        self._mono = mono
        self._umgebung = umgebung  # None: ``os.environ`` beim Start
        self._netz: str | None = None
        self._am_lader: bool | None = None  # unbekannt, bis ``setze_lader`` es sagt
        self._akku: int | None = None
        self._aufgabe: asyncio.Task | None = None
        self._prozess: asyncio.subprocess.Process | None = None
        self._abbruch_grund: str | None = None
        self._zuletzt = mono()
        self.letzter_start: float | None = None

    # --- Eingaben ---------------------------------------------------------------------------------

    def setze_netz(self, klasse: str) -> None:
        """``home``, ``hotspot`` oder ``offline``. Fällt das Netz während des Syncs weg, bricht er ab.

        Kommt die Box neu in ein Netz, in dem ein Sync erlaubt ist (CUJ 12: heim oder in den Hotspot), gilt das Intervall des
        Takts nicht mehr: Der nächste ``takt`` startet sofort einen Sync, auch nach einem Abbruch durch den Netzverlust."""
        war_erlaubt = self.erlaubt()
        self._netz = klasse
        if klasse == "offline" and self.laeuft:
            self._abbrechen_anfordern("netz_weg")
        if not war_erlaubt and self.erlaubt():
            self.letzter_start = None

    def setze_lader(self, am_lader: bool) -> None:
        """Lader dran oder weg. Ein neu angeschlossener Lader macht im Hotspot einen Sync möglich (wie bei ``setze_netz``)."""
        war_erlaubt = self.erlaubt()
        self._am_lader = am_lader
        if not war_erlaubt and self.erlaubt():
            self.letzter_start = None

    def setze_akku(self, prozent: int) -> None:
        self._akku = prozent

    @property
    def netz_bekannt(self) -> bool:
        """Hat ``setze_netz`` schon einmal eine Netz-Klasse gebracht? (Sonst wäre ``regel`` nur ein Mangel an Wissen, B7.)"""
        return self._netz is not None

    @property
    def laeuft(self) -> bool:
        """Für ``idle`` (keine Abschaltung) und das Update (Sperre): solange ein Sync läuft, ``True``."""
        return self._aufgabe is not None and not self._aufgabe.done()

    @property
    def holen_revision(self) -> int | None:
        """B9: Steckt der Lauf gerade im Holen des Auswahl-Modus (``_rsync_holen``), ist es die Revision, für die er holt; sonst ``None``."""
        return self._holen_revision if self.laeuft else None

    def holen_abbrechen(self, grund: str) -> bool:
        """B9: Bricht nur ein laufendes Holen des Auswahl-Modus ab (nicht die Listen-, Plan- oder Aufräumphase). ``False``, wenn keines läuft.
        Die Prüfung und die Anforderung geschehen ohne ``await`` dazwischen, so kann der Abbruch nie ein Löschen treffen."""
        if self.holen_revision is None:
            return False
        self._abbrechen_anfordern(grund)
        return True

    def erlaubt(self) -> bool:
        return regel_erlaubt(self._netz, self._am_lader, self._akku)

    # --- Steuerung --------------------------------------------------------------------------------

    async def start(self, grund: str = "ha") -> bool:
        """Sync anfordern (``SyncStarten``). ``False``, wenn schon einer läuft (dann kein Ereignis).

        Verbietet die Regel den Sync, kommt ``SyncAbgebrochen("regel")`` und die Antwort ist ``False``.
        """
        if self.laeuft:
            logge("sync", "INFO", "start", "laeuft_schon", daten={"grund": grund})
            return False
        if not self.erlaubt():
            logge("sync", "INFO", "start", "regel", daten={"netz": self._netz, "lader": self._am_lader, "akku": self._akku})
            await self._sende(ev.SyncAbgebrochen("regel"))
            return False
        self._abbruch_grund = None
        self.letzter_start = self._mono()
        self._aufgabe = asyncio.get_running_loop().create_task(self._lauf(grund), name="tobibox-sync")
        return True

    async def takt(self, intervall_s: float | None = None) -> bool:
        """Zeitgesteuerter Start: läuft nur, wenn das Intervall um ist und die Regel es erlaubt (sonst still)."""
        if self.laeuft or not self.erlaubt():
            return False
        abstand = self.konfig.intervall_s if intervall_s is None else intervall_s
        if self.letzter_start is not None and self._mono() - self.letzter_start < abstand:
            return False
        return await self.start("takt")

    async def abbrechen(self, grund: str = "akku_tiefstand") -> None:
        """Laufenden Sync beenden (``SyncAbbrechen``) und warten, bis rsync weg ist. Ohne Sync: nichts."""
        if not self.laeuft:
            return
        self._abbrechen_anfordern(grund)
        await self.warte_ende()

    async def warte_ende(self) -> None:
        if self._aufgabe is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await asyncio.shield(self._aufgabe)

    async def beenden(self) -> None:
        """Beim Beenden des Dienstes: Sync abbrechen und aufräumen (kein Ereignis nötig, aber es kommt eines)."""
        await self.abbrechen("dienst_beendet")

    def _abbrechen_anfordern(self, grund: str) -> None:
        if self._abbruch_grund is None:
            self._abbruch_grund = grund
        p = self._prozess
        if p is not None and p.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                p.send_signal(signal.SIGTERM)

    # --- Ablauf -----------------------------------------------------------------------------------

    async def _sende(self, e: ev.Ereignis) -> None:
        try:
            r = self._ausgabe(e)
            if inspect.isawaitable(r):
                await r
        except Exception as fehler:  # ein kaputter Empfänger darf den Sync nicht kippen
            logge("sync", "ERROR", "ausgabe", "fehler", daten={"detail": repr(fehler)})

    async def _lauf(self, grund: str) -> None:
        self._geloescht = 0
        await self._sende(ev.SyncGestartet())
        logge("sync", "INFO", "sync", "gestartet", daten={"grund": grund})
        try:
            neu, geloescht, weggelassen = await self._durchfuehren()
        except _Abbruch as a:
            g = self._abbruch_grund or a.grund
            logge("sync", "WARNING", "sync", "abgebrochen", daten={"grund": g, "detail": a.detail})
            await self._nach_abbruch(g)
            await self._sende(ev.SyncAbgebrochen(g, self._geloescht))
        except asyncio.CancelledError:
            await self._sende(ev.SyncAbgebrochen(self._abbruch_grund or "abgebrochen", self._geloescht))
            raise
        except Exception as fehler:
            logge("sync", "ERROR", "sync", "fehler", daten={"detail": repr(fehler)})
            await self._nach_abbruch("rsync_fehler")
            await self._sende(ev.SyncAbgebrochen("rsync_fehler", self._geloescht))
        else:
            logge("sync", "INFO", "sync", "fertig", daten={"neu": neu, "geloescht": geloescht, "weggelassen": weggelassen})
            await self._sende(ev.SyncFertig(neu, geloescht, weggelassen))
        finally:
            self._prozess = None
            self._zuletzt = self._mono()

    async def _nach_abbruch(self, grund: str) -> None:
        """Nach einem Abbruch, der schon etwas gelöscht hat: MPD neu einlesen lassen (G2-7) und das Löschprotokoll sichern.

        Bei ``akku_tiefstand`` und ``dienst_beendet`` wartet die Box höchstens kurz (``update`` geht sofort an MPD hinaus)."""
        if self._auswahl is not None and self._geloescht > 0:
            try:
                await asyncio.to_thread(self._auswahl.speichern)
            except Exception as fehler:  # noqa: BLE001
                logge("sync", "WARNING", "auswahl", "speichern_fehler", daten={"detail": repr(fehler)})
        if self._geloescht > 0 and self._einlesen is not None:
            try:
                if grund in ("akku_tiefstand", "dienst_beendet"):
                    aufgabe = asyncio.ensure_future(self._einlesen())
                    fertig, _ = await asyncio.wait({aufgabe}, timeout=EINLESEN_BEENDEN_WARTEN_S)
                    if not fertig:
                        aufgabe.cancel()
                        with contextlib.suppress(asyncio.CancelledError, Exception):
                            await aufgabe
                        # B12: Das Warten selbst lief ab (nur dieser Fall): bei großer Bibliothek normal, ``update`` ist bei MPD angekommen. Bei Dienstende kein Fehler.
                        logge("sync", "INFO" if grund == "dienst_beendet" else "WARNING", "mpd_einlesen", "zeit_um",
                              daten={"grund": grund, "warten_s": EINLESEN_BEENDEN_WARTEN_S})
                    else:
                        aufgabe.result()  # ein Fehler aus ``einlesen`` selbst (auch ein ``TimeoutError``) bleibt eine Warnung
                else:
                    await self._einlesen()
            except (Exception, asyncio.TimeoutError) as fehler:  # noqa: BLE001
                logge("sync", "WARNING", "mpd_einlesen", "fehler", daten={"detail": repr(fehler), "grund": grund})

    def _pruefe_abbruch(self) -> None:
        if self._abbruch_grund is not None:
            raise _Abbruch(self._abbruch_grund)

    def _pruefe_abbruch_aufraeumen(self) -> None:
        """Zwischen den Ordnern des Aufräumens: ``akku_tiefstand`` und ``dienst_beendet`` zählen, ``netz_weg`` nicht (5.3 Schritt 4)."""
        if self._abbruch_grund not in (None, "netz_weg"):
            raise _Abbruch(self._abbruch_grund)

    async def _warte_auf_auswahl(self, sp: AuswahlSpeicher) -> None:
        """CB-8: Ohne gespeicherte Auswahl wartet der erste Sync nach dem Start (nur mit ``[mqtt]``) höchstens ``auswahl_warten_s`` auf die
        zurückgehaltene Nachricht, bevor „nie gesehen“ gilt (P7: dann wird gespiegelt). Das Warten bricht bei jedem Abbruch sofort ab."""
        if self._auswahl_gewartet:
            return
        if self._auswahl_warten_s > 0 and sp.auswahl is None and not sp.ungueltig_ohne_stand:
            schleife = asyncio.get_running_loop()
            ende = schleife.time() + self._auswahl_warten_s
            logge("sync", "INFO", "auswahl", "warte_auf_thema", daten={"hoechstens_s": self._auswahl_warten_s})
            while sp.auswahl is None and not sp.ungueltig_ohne_stand:
                self._pruefe_abbruch()
                rest = ende - schleife.time()
                if rest <= 0:
                    logge("sync", "WARNING", "auswahl", "thema_nicht_gekommen", daten={"nach_s": self._auswahl_warten_s})
                    break
                await asyncio.sleep(min(AUSWAHL_WARTEN_SCHRITT_S, rest))
        self._auswahl_gewartet = True

    async def _durchfuehren(self) -> tuple[int, int, int]:
        sp = self._auswahl
        if sp is not None:
            await self._warte_auf_auswahl(sp)
            if sp.auswahl is not None:
                return await self._durchfuehren_auswahl(sp)
            if sp.ungueltig_ohne_stand:
                raise _Abbruch("auswahl_ungueltig", "ungültige Auswahl und kein gespeicherter Stand: nichts holen, nichts löschen")
        neu, geloescht = await self._durchfuehren_spiegel()
        return neu, geloescht, 0

    async def _durchfuehren_spiegel(self) -> tuple[int, int]:
        # Dateizugriffe in einem Thread: Ereignisschleife, Takt und Ring stehen sonst bei vielen Dateien (B10)
        await asyncio.to_thread(self._bereite_vor)

        # 1. Quelle prüfen
        code, aus, fehl = await self._rsync_lauf(self._basis(["--list-only", "-r"]), lies=True)
        self._pruefe_abbruch()
        if code != 0:
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        if not any(zeile.startswith("-") for zeile in aus):
            raise _Abbruch("quelle_leer")

        # 2. Trockenlauf: Löschungen und Größe
        ausnahmen, auskunft1 = await self._spielende_auskunft()
        code, aus, fehl = await self._rsync_lauf(
            self._basis(["-i", "--stats", "--delete", "--dry-run"], ausnahmen), lies=True
        )
        self._pruefe_abbruch()
        if code not in (0, _VANISHED):
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        geplant_loeschen = 0
        for zeile in aus:
            m = _LOESCHEN.match(zeile)
            if m and not m.group(1).rstrip().endswith("/"):
                geplant_loeschen += 1
        vorhanden = await asyncio.to_thread(self._zaehle_dateien)
        if zu_viele_loeschungen(geplant_loeschen, vorhanden):
            raise _Abbruch("zu_viele_loeschungen", f"{geplant_loeschen} von {vorhanden}")
        bytes_noetig = 0
        for zeile in aus:
            m = _GROESSE.search(zeile)
            if m:
                bytes_noetig = int(re.sub(r"[.,]", "", m.group(1)))
        if self._freier_platz(self.medien) < bytes_noetig + self.konfig.reserve_mb * 1024 * 1024:
            raise _Abbruch("kein_platz", f"{bytes_noetig} Bytes nötig")

        # 3. Echter Lauf. Die spielende Datei kann sich seit dem Trockenlauf geändert haben: neu fragen.
        jetzt_ausnahmen, auskunft2 = await self._spielende_auskunft()
        ausnahmen = sorted(set(ausnahmen) | set(jetzt_ausnahmen))
        # CB-1: Ohne Auskunft von MPD weiß die Box nicht, was spielt: dann ohne ``--delete`` holen (eine spielende Datei, die auf der Quelle fehlt, bleibt)
        # B8: ``--no-inc-recursive``: rsync liest erst die ganze Liste, sonst rechnet es die Prozentzahl mit jedem neuen Ordner neu und sie springt zurück
        optionen = ["-i", "--info=progress2", "--no-inc-recursive"]
        if auskunft1 and auskunft2:
            optionen.append("--delete")
        else:
            logge("sync", "WARNING", "sync", "holen_ohne_delete", daten={"grund": "mpd_ohne_auskunft"})
        optionen += [f"--partial-dir={self.partial_dir}", f"--temp-dir={self.temp_dir}"]
        neu = await self._rsync_holen(self._basis(optionen, ausnahmen))

        # 4. MPD neu einlesen lassen (erst jetzt, nicht beim Start)
        if self._einlesen is not None:
            try:
                await self._einlesen()
            except Exception as fehler:  # Sync war erfolgreich; MPD liest beim nächsten Mal ein
                logge("sync", "WARNING", "mpd_einlesen", "fehler", daten={"detail": repr(fehler)})
        return neu, self._geloescht

    async def _rsync_holen(self, cmd: list[str]) -> int:
        """Der echte rsync-Lauf: zählt übertragene Dateien (Rückgabe) und gelöschte (``self._geloescht``), meldet den Fortschritt.
        B10: Mit ``self._bytes_geplant`` (Auswahl-Modus: Bytes des Trockenlaufs) rechnet die Box den Fortschritt selbst (übertragene Bytes / geplante Bytes),
        weil rsync die Prozente auf die ganze Filterliste bezieht, auch auf Dateien, die schon da sind. Ohne (0) gilt die Zahl von rsync.
        B9: Mit ``self._holen_naechste`` (Revision, Auswahl-Modus; wie ``_bytes_geplant``) gilt der Lauf während des rsync als „im Holen“ (``holen_revision``); dort darf ``holen_abbrechen`` ihn beenden."""
        neu = 0
        bytes_geplant, self._bytes_geplant = self._bytes_geplant, 0  # gilt nur für diesen Lauf
        letzte_meldung = self._mono() - FORTSCHRITT_ABSTAND_S
        letzte_prozent = -1

        async def zeile(z: str) -> None:
            nonlocal neu, letzte_meldung, letzte_prozent
            if _LOESCHEN.match(z):
                if not z.rstrip().endswith("/"):
                    self._geloescht += 1
                return
            m = _ITEM.match(z)
            if m and m.group(1) == ">" and m.group(2) == "f":
                neu += 1
                return
            p = _PROZENT.search(z)
            if p:
                if bytes_geplant > 0:
                    prozent = min(100, int(re.sub(r"[.,]", "", p.group(1))) * 100 // bytes_geplant)
                else:
                    prozent = min(100, int(p.group(2)))
                jetzt = self._mono()
                # B8: nur steigende Werte melden (Absicherung, falls die Zahl dennoch zurückspringt)
                if prozent > letzte_prozent and jetzt - letzte_meldung >= FORTSCHRITT_ABSTAND_S:
                    letzte_prozent, letzte_meldung = prozent, jetzt
                    await self._sende(SyncFortschritt(prozent, neu))

        revision, self._holen_naechste = self._holen_naechste, None
        self._holen_revision = revision
        try:
            code, _, fehl = await self._rsync_lauf(cmd, je_zeile=zeile)
        finally:
            self._holen_revision = None
        self._pruefe_abbruch()
        if code not in (0, _VANISHED):
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        return neu

    # --- Auswahl-Modus (5.2 bis 5.4) ---------------------------------------------------------------

    def _platz(self) -> tuple[int, int]:
        """(frei, gesamt) in Bytes: ``f_bavail × f_frsize`` (GB-8), nicht ``shutil.disk_usage(...).free``."""
        if self._platz_hook is not None:
            frei, gesamt = self._platz_hook(self.medien)
        else:
            st = os.statvfs(self.medien)
            frei, gesamt = st.f_bavail * st.f_frsize, st.f_blocks * st.f_frsize
        if self._freier_platz_gegeben is not None:
            frei = self._freier_platz_gegeben(self.medien)
        return frei, gesamt

    async def _mpd_pfade_mit_grund(self) -> list[tuple[str, str]] | None:
        """Pfade der spielenden Datei (Grund ``spielt``) und der Warteschlange (``warteschlange``), relativ zum Medienordner. ``None``, wenn es keine
        MPD-Haken gibt. Ein Fehler wird nicht verschluckt: Wer löscht, muss es wissen (fail closed).
        Jede Auskunft hat eine Zeitgrenze (``MPD_AUSKUNFT_TIMEOUT_S``): Ein Hänger ist ein Fehler, also keine Auskunft."""
        if self._aktuelle_datei is None and self._playlist is None:
            return None
        pfade: list[tuple[str, str]] = []
        if self._aktuelle_datei is not None:
            d = await asyncio.wait_for(self._aktuelle_datei(), MPD_AUSKUNFT_TIMEOUT_S)
            if d:
                pfade.append((str(d).lstrip("/"), "spielt"))
        if self._playlist is not None:
            pfade += [(str(p).lstrip("/"), "warteschlange") for p in await asyncio.wait_for(self._playlist(), MPD_AUSKUNFT_TIMEOUT_S)]
        return pfade

    async def _mpd_pfade(self) -> list[str] | None:
        """Wie ``_mpd_pfade_mit_grund``, nur die Pfade."""
        p = await self._mpd_pfade_mit_grund()
        return None if p is None else [x for x, _g in p]

    async def _fest_ordner(self) -> tuple[dict[str, str], bool]:
        """Ordner der spielenden Serie und der Warteschlange (Ordner -> Grund ``spielt`` oder ``warteschlange``, ``spielt`` gewinnt) und ob MPD Auskunft
        gab. Ohne Auskunft löscht der Lauf nichts."""
        try:
            pfade = await self._mpd_pfade_mit_grund()
        except Exception as fehler:  # noqa: BLE001
            logge("sync", "WARNING", "currentsong", "fehler", daten={"detail": repr(fehler)})
            return {}, False
        if pfade is None:
            return {}, True
        fest: dict[str, str] = {}
        for p, grund in pfade:
            if "/" in p and fest.get(p.split("/", 1)[0]) != "spielt":
                fest[p.split("/", 1)[0]] = grund
        return fest, True

    def _raeume_vorarbeit(self) -> None:
        """Schritt 0: liegen gebliebene ``.loeschen-*`` und ``.rsync-tmp`` entfernen."""
        try:
            namen = os.listdir(self.medien)
        except OSError:
            namen = []
        for n in namen:
            if n.startswith(LOESCHEN_PRAEFIX):
                _entferne_pfad(self.medien / n)
        try:
            for n in os.listdir(self.temp_dir):
                _entferne_pfad(self.temp_dir / n)
        except OSError:
            pass

    def _raeume_teildateien(self, namen: set[str], wall: float, zeit_ok: bool) -> None:
        """Schritt 0: Teildateien in ``.rsync-partial`` (flach, nach Dateiname), deren Name zu keiner genommenen Datei passt; älter als
        3 Tage nur bei ``zeit_ok`` (G2-12, G2-13)."""
        try:
            kandidaten = list(self.partial_dir.iterdir())
        except OSError:
            return
        for p in kandidaten:
            try:
                if not p.is_file():
                    continue
                zu_alt = zeit_ok and wall - p.stat().st_mtime > TEILDATEI_ALTER_S
                if p.name not in namen or zu_alt:
                    p.unlink()
            except OSError:
                continue

    def _pruefe_grenzen(self, sp: AuswahlSpeicher, plan: Plan, lokal: dict[str, dict[str, int]], wall: float, zeit_ok: bool):
        """Auswahl-Löschgrenze (5.4): mehr als 25 % der Medien-Bytes je Lauf oder je 24 Stunden (nur bei ``zeit_ok``). ``None``: erlaubt,
        sonst ``(wartet, namen)``. Die Bestätigung gilt als Obergrenze (Namensmenge und ``bytes`` + 2 %)."""
        a = sp.auswahl
        loesch = plan.loesch_bytes
        nenner = medien_bytes(lokal)
        if not plan.loeschliste or loesch == 0 or nenner < MIN_MEDIEN_BYTES:
            return None
        ueber = ueber_grenze(loesch, nenner)
        if not ueber and zeit_ok:
            ueber = ueber_grenze(sp.geloescht_letzte_24h(wall) + loesch, nenner)
        if not ueber:
            return None
        namen = [u.name for u in plan.loeschliste]
        best = sp.bestaetigt_fuer(a.revision, "auswahl")
        if best is not None and set(namen) <= set(best.get("ordner", [])) and loesch <= best["bytes_max"]:
            return None
        return {"revision": a.revision, "bytes": loesch, "anzahl": len(namen), "grund": "auswahl"}, namen

    async def _schreibe_filter(self, sp: AuswahlSpeicher, plan: Plan) -> bool:
        """``var/auswahl.filter`` neu schreiben (vor **jedem** rsync, 5.3 Schritt 3): alle Regeln in fester Reihenfolge.

        Gibt zurück, ob MPD Auskunft über die spielende Datei gab (CB-1): Ohne Auskunft fehlt die Ausnahme im Filter, und der rsync-Lauf darf nicht löschen."""
        ausnahmen, auskunft = await self._spielende_auskunft()
        text = baue_filter(AUSSCHLUESSE, NIE_AUF_DIE_BOX, ausnahmen, plan.umfang)
        await asyncio.to_thread(schreibe_filter, sp.filter_pfad, text)
        return auskunft

    async def _trockenlauf(self, sp: AuswahlSpeicher, plan: Plan, *, loeschen: bool) -> tuple[list[str], int]:
        """``(Pfade der Dateien, die rsync löschen würde, Bytes der Übertragung)``; derselbe Filter wie der echte Lauf."""
        await self._schreibe_filter(sp, plan)
        opt = ["-i", "--stats", "--dry-run"] + (["--delete"] if loeschen else [])
        code, aus, fehl = await self._rsync_lauf(self.befehl(opt, filter_datei=sp.filter_pfad), lies=True)
        self._pruefe_abbruch()
        if code not in (0, _VANISHED):
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        loeschen_pfade: list[str] = []
        bytes_noetig = 0
        for zeile in aus:
            m = _LOESCHEN.match(zeile)
            if m:
                if not m.group(1).rstrip().endswith("/"):
                    loeschen_pfade.append(m.group(1).rstrip("\n"))
                continue
            g = _GROESSE.search(zeile)
            if g:
                bytes_noetig = int(re.sub(r"[.,]", "", g.group(1)))
        return loeschen_pfade, bytes_noetig

    @staticmethod
    def _dateien_im_umfang(plan: Plan, lokal: dict[str, dict[str, int]]) -> int:
        """Dateien in den eingeschlossenen Ordnern (Nenner des rsync-Schutzes, GB-18)."""
        n = 0
        for o, z in plan.umfang.items():
            dat = lokal.get(o, {})
            if z.ganz:
                n += len(dat)
            else:
                n += sum(1 for r in dat if r == "serie.json" or any(r == f or r.startswith(f + "/") for f in z.folgen))
        return n

    @staticmethod
    def _revision_gilt(sp: AuswahlSpeicher, revision: int) -> bool:
        return sp.auswahl is not None and sp.auswahl.revision == revision

    async def _loesche_einheit(self, sp: AuswahlSpeicher, u: Einheit, revision: int) -> bool:
        """Ein Ordner oder eine Folge: erst in ``.loeschen-<n>`` umbenennen, dann entfernen (GB-15). Direkt davor fragt die Box MPD
        (``currentsong`` und ``playlistinfo``): Liegt etwas darin, bleibt es bis zum nächsten Sync. Gibt es keine Auskunft, bleibt es auch.

        CB-3: Vor jedem Ordner (und noch einmal nach der Auskunft von MPD, direkt vor dem Löschen) gilt die Revision des Plans: Ist eine neuere da,
        löscht der Lauf nichts mehr (``_NeueRevision``). CB-10: Nach jedem gelöschten Ordner steht das Löschprotokoll in ``var/auswahl.json``."""
        self._pruefe_abbruch_aufraeumen()
        if not self._revision_gilt(sp, revision):
            raise _NeueRevision
        try:
            pfade = await self._mpd_pfade()
        except Exception as fehler:  # noqa: BLE001 - ohne Auskunft von MPD wird nicht gelöscht (fail closed)
            logge("sync", "WARNING", "aufraeumen", "mpd_ohne_auskunft", daten={"ordner": ascii(u.name), "detail": repr(fehler)})
            return False
        if pfade is not None and any(p == u.name or p.startswith(u.name + "/") for p in pfade):
            logge("sync", "INFO", "aufraeumen", "geschuetzt", daten={"ordner": ascii(u.name)})
            return False
        if not self._revision_gilt(sp, revision):
            raise _NeueRevision
        ok = await asyncio.to_thread(self._entferne, u)
        if ok:
            self._geloescht += 1
            wall, zeit_ok = self._zeit()
            if zeit_ok:
                # AW3-Annahme: Auch bestätigte Löschungen stehen im 24-Stunden-Protokoll (sie zählen für den nächsten Lauf mit).
                sp.protokolliere_loeschen(u.bytes, wall)
                try:  # CB-10: sofort sichern, damit ein harter Ausfall (Strom) die schon gelöschten Bytes nicht vergisst
                    await asyncio.to_thread(sp.speichern)
                except Exception as fehler:  # noqa: BLE001
                    logge("sync", "WARNING", "auswahl", "speichern_fehler", daten={"detail": repr(fehler)})
            logge("sync", "INFO", "aufraeumen", "geloescht", daten={"ordner": ascii(u.name), "bytes": u.bytes, "art": u.art})
        return ok

    def _entferne(self, u: Einheit) -> bool:
        pfad = self.medien / u.ordner if u.folge is None else self.medien / u.ordner / u.folge
        if not os.path.lexists(pfad):
            return False
        i = 0
        while True:
            ziel = self.medien / f"{LOESCHEN_PRAEFIX}{i}"
            if not os.path.lexists(ziel):
                break
            i += 1
        try:
            os.rename(pfad, ziel)
        except OSError as fehler:
            logge("sync", "WARNING", "aufraeumen", "umbenennen_fehler", daten={"ordner": ascii(u.name), "detail": repr(fehler)})
            return False
        _entferne_pfad(ziel)
        return True

    async def _durchfuehren_auswahl(self, sp: AuswahlSpeicher) -> tuple[int, int, int]:
        a = sp.auswahl
        assert a is not None
        reserve = self.konfig.reserve_mb * 1024 * 1024
        wall, zeit_ok = self._zeit()
        await asyncio.to_thread(self._bereite_vor)
        await asyncio.to_thread(self._raeume_vorarbeit)

        # 1. Quelle prüfen: echte Größen je Datei, ohne Auswahlregeln (G2-9)
        # AW3-Annahme: ``-8`` (Umlaute und andere Zeichen ohne ``\#ooo``-Escape), damit der Pi ohne UTF-8-Locale dieselben Namen sieht wie die lokale
        # Platte; der Parser entschlüsselt ``\#ooo`` trotzdem (Steuerzeichen).
        code, aus, fehl = await self._rsync_lauf(self._basis(["--list-only", "-r", "-8"]), lies=True)
        self._pruefe_abbruch()
        if code != 0:
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        quelle = parse_list_only(aus)
        if not quelle.dateien:
            raise _Abbruch("quelle_leer")

        # 2. Plan (5.2)
        fest_gruende, mpd_ok = await self._fest_ordner()
        fest = set(fest_gruende)
        lokal = await asyncio.to_thread(scanne_lokal, self.medien)
        frei, _gesamt = self._platz()
        plan = rechne_plan(a, quelle, lokal, frei, reserve, fest)
        # B6 (02.12.): Ein abgewählter Ordner, den MPD gerade braucht, bleibt stehen; die Zeile sagt warum (eine je Ordner und Lauf)
        if not a.gekuerzt:
            in_auswahl = {e.ordner for e in a.eintraege} | set(a.geschuetzt) | plan.geschuetzt_ordner
            for o in sorted(fest_gruende):
                if o in lokal and o not in in_auswahl:
                    logge("sync", "INFO", "aufraeumen", "behalten", daten={"ordner": ascii(o), "grund": fest_gruende[o]})
        if not mpd_ok:
            # AW3-Annahme: Ohne Auskunft von MPD (``currentsong``/``playlistinfo`` scheitert) löscht der Lauf nichts (fail closed); geholt wird weiter
            plan.loeschliste = []
        sp.merke_stand(stand_aus_plan(plan, a))
        await asyncio.to_thread(self._raeume_teildateien, plan.dateinamen, wall, zeit_ok)
        if plan.immer_passt_nicht:
            raise _Abbruch("kein_platz", "schon die Überraschungs-Serie passt nicht")

        # 3. Auswahl-Löschgrenze (5.4)
        gesehen = sp.bestaetigt_fuer(a.revision, "auswahl")  # CB-7: genau die Bestätigung, die ``_pruefe_grenzen`` sieht
        warten = self._pruefe_grenzen(sp, plan, lokal, wall, zeit_ok)
        if warten is not None:
            return await self._lauf_wartet(sp, a, plan, quelle, lokal, fest, reserve, warten[0], warten[1], gesehen)

        # 4. Trockenlauf mit denselben Filtern wie der echte Lauf; rsync-Schutz (Dateien, GB-18)
        # CB-1: Ohne Auskunft von MPD löscht der Holen-Lauf nicht (Schritt 7); darum zählt der Trockenlauf auch nichts, was der rsync-Schutz bemängeln könnte.
        geplant, bytes_noetig = await self._trockenlauf(sp, plan, loeschen=mpd_ok)
        vorhanden = self._dateien_im_umfang(plan, lokal)
        if zu_viele_loeschungen(len(geplant), vorhanden):
            bytes_l = await asyncio.to_thread(_summe_lokal, lokal, geplant)
            best = sp.bestaetigt_fuer(a.revision, "rsync")
            if best is None or bytes_l > best["bytes_max"]:
                # AW3-Annahme: Bei Grund ``rsync`` ist ``wartet.anzahl`` die Zahl der Dateien, die rsync löschen würde, und ``wartet.bytes`` ihre Größe
                # (aus der lokalen Platte; ``--itemize-changes`` nennt keine Größen). Die Bestätigung gilt als Obergrenze der Bytes (+ 2 %), nicht der Namen.
                w = {"revision": a.revision, "bytes": bytes_l, "anzahl": len(geplant), "grund": "rsync"}
                return await self._lauf_wartet(sp, a, plan, quelle, lokal, fest, reserve, w, [], best)
            logge("sync", "INFO", "rsync_schutz", "bestaetigt", daten={"dateien": len(geplant), "bytes": bytes_l})

        # 5. Platzprüfung vor dem Löschen (neu, Toleranz): kein Löschen bei Abbruch
        frei, _gesamt = self._platz()
        geplantes_loeschen = plan.loesch_bytes
        grenze = frei + geplantes_loeschen - reserve
        if bytes_noetig > grenze + platz_toleranz(bytes_noetig):
            raise _Abbruch("kein_platz", f"{bytes_noetig} Bytes nötig, frei {frei}, geplantes Löschen {geplantes_loeschen}")
        if bytes_noetig > grenze:
            logge("sync", "INFO", "platz", "knapp_in_toleranz", daten={"noetig": bytes_noetig, "frei": frei, "loeschen": geplantes_loeschen})

        # 6. Vorab-Löschen, nur wenn nötig (F5): Abgewähltes zuerst, dann Weggelassenes
        # AW3-Annahme: Die strenge Prüfung nach dem Vorab-Löschen gilt nur, wenn etwas zu holen ist (``bytes_noetig > 0``); sonst würde eine volle Karte das
        # Aufräumen verhindern, das sie leeren soll.
        erledigt: set[str] = set()
        neu = 0
        veraltet = False  # CB-3: eine neuere Revision ist da; der Plan gilt nicht mehr
        try:
            if bytes_noetig and frei < bytes_noetig + reserve:
                for u in plan.loeschliste:
                    if frei >= bytes_noetig + reserve:
                        break
                    if await self._loesche_einheit(sp, u, a.revision):
                        erledigt.add(u.name)
                    frei, _gesamt = self._platz()
                frei, _gesamt = self._platz()
                if frei < bytes_noetig + reserve:  # streng, ohne Toleranz: lieber kein Holen als ein vollgelaufenes rsync
                    raise _Abbruch("kein_platz", f"nach dem Vorab-Löschen: frei {frei}, nötig {bytes_noetig}")
            if not self._revision_gilt(sp, a.revision):
                raise _NeueRevision

            # 7. Holen: die Filterdatei neu (die spielende Datei kann sich geändert haben)
            filter_auskunft = await self._schreibe_filter(sp, plan)
            optionen = ["-i", "--info=progress2", "--no-inc-recursive"]  # B8
            if mpd_ok and filter_auskunft:
                optionen.append("--delete")
            else:  # CB-1: ohne Auskunft von MPD fehlt dem Filter die Ausnahme für die spielende Datei: nicht löschen
                logge("sync", "WARNING", "sync", "holen_ohne_delete", daten={"grund": "mpd_ohne_auskunft"})
            optionen += [f"--partial-dir={self.partial_dir}", f"--temp-dir={self.temp_dir}"]
            self._bytes_geplant = bytes_noetig  # B10
            self._holen_naechste = a.revision  # B9
            neu = await self._rsync_holen(self.befehl(optionen, filter_datei=sp.filter_pfad))

            # 8. Aufräumen: der Rest des Abgewählten
            for u in plan.loeschliste:
                if u.art == "a" and u.name not in erledigt:
                    await self._loesche_einheit(sp, u, a.revision)
        except _NeueRevision:
            veraltet = True
            logge("sync", "INFO", "auswahl", "neue_revision_im_lauf", daten={"revision": a.revision})

        # 9. Neu einlesen, Stand schreiben (bei einer neueren Revision: Stand und Sperre gehören ihr, ``app`` rechnet danach neu)
        if self._einlesen is not None and (not veraltet or self._geloescht or neu):
            try:
                await self._einlesen()
            except Exception as fehler:  # noqa: BLE001
                logge("sync", "WARNING", "mpd_einlesen", "fehler", daten={"detail": repr(fehler)})
        if not veraltet:
            await asyncio.to_thread(sp.setze_fertig, a.revision, stand_aus_plan(plan, a))
        return neu, self._geloescht, plan.weggelassen_anzahl

    async def _lauf_wartet(
        self, sp: AuswahlSpeicher, a, plan: Plan, quelle, lokal, fest: set[str], reserve: int, wartet: dict, namen: list[str],
        gesehen: dict | None,
    ) -> tuple[int, int, int]:
        """Warten auf die Bestätigung (O5 neu, 5.4): nichts löschen, aber die Ziele der Stufen ``immer`` und ``tobie`` holen, die **ohne Löschen**
        passen (Kapazität nur ``frei``). ``wartet`` steht im Speicher, **bevor** ``SyncFertig`` hinausgeht (der Statussammler liest es dort)."""
        # CB-7: ``gesehen`` ist die Bestätigung, die die Prüfung dieses Laufs vorfand. Kam inzwischen eine andere an, wird sie nicht überschrieben:
        # Der Lauf wartet nicht, ``app`` startet danach den bestätigten Lauf (``_nachlauf``).
        if not await asyncio.to_thread(sp.setze_wartet, a.revision, wartet, namen, stand_aus_plan(plan, a), gesehen):
            logge("sync", "INFO", "auswahl", "bestaetigung_inzwischen_da", daten={"revision": a.revision, "grund": wartet["grund"]})
            return 0, self._geloescht, plan.weggelassen_anzahl
        logge("sync", "WARNING", "auswahl", "wartet_auf_bestaetigung", daten={k: wartet[k] for k in ("revision", "bytes", "anzahl", "grund")})
        frei, _gesamt = self._platz()
        teil = rechne_plan(a, quelle, lokal, frei, reserve, fest, nur_ohne_loeschen=True)
        neu = 0
        if teil.genommen:
            _, bytes_noetig = await self._trockenlauf(sp, teil, loeschen=False)
            frei, _gesamt = self._platz()
            if bytes_noetig and frei < bytes_noetig + reserve:
                logge("sync", "INFO", "auswahl", "wartet_nichts_geholt", daten={"noetig": bytes_noetig, "frei": frei})
            else:
                await self._schreibe_filter(sp, teil)
                # AW3-Annahme: Der Lauf beim Warten hat **kein** ``--delete`` (die Box „löscht nichts“, O5): Auch Überzähliges in den geholten Ordnern bleibt liegen.
                optionen = ["-i", "--info=progress2", "--no-inc-recursive", f"--partial-dir={self.partial_dir}", f"--temp-dir={self.temp_dir}"]
                self._bytes_geplant = bytes_noetig  # B10
                self._holen_naechste = a.revision  # B9
                neu = await self._rsync_holen(self.befehl(optionen, filter_datei=sp.filter_pfad))
        if self._einlesen is not None and neu:
            try:
                await self._einlesen()
            except Exception as fehler:  # noqa: BLE001
                logge("sync", "WARNING", "mpd_einlesen", "fehler", daten={"detail": repr(fehler)})
        return neu, self._geloescht, plan.weggelassen_anzahl

    # --- Hilfen -----------------------------------------------------------------------------------

    def _bereite_vor(self) -> None:
        self.medien.mkdir(parents=True, exist_ok=True)
        self._bereite_partial_vor()

    def _bereite_partial_vor(self) -> None:
        for ordner in (self.partial_dir, self.temp_dir):
            ordner.mkdir(parents=True, exist_ok=True)
            if ordner.stat().st_dev != self.medien.stat().st_dev:
                raise _Abbruch("partial_dir_falsch", f"{ordner} liegt auf einem anderen Dateisystem als der Medienordner")

    def _zaehle_dateien(self) -> int:
        return sum(len(dateien) for _, _, dateien in os.walk(self.medien))

    async def _spielende_auskunft(self) -> tuple[list[str], bool]:
        """``(Ausnahmen für die spielende Datei, MPD hat Auskunft gegeben)``. Ohne MPD-Haken gilt das als Auskunft (es spielt nichts).
        Ein Fehler oder Hänger (``MPD_AUSKUNFT_TIMEOUT_S``) ist keine Auskunft: der Aufrufer darf dann nicht löschen (CB-1, CB-9)."""
        if self._aktuelle_datei is None:
            return [], True
        try:
            datei = await asyncio.wait_for(self._aktuelle_datei(), MPD_AUSKUNFT_TIMEOUT_S)
        except Exception as fehler:
            logge("sync", "WARNING", "currentsong", "fehler", daten={"detail": repr(fehler)})
            return [], False
        if not datei:
            return [], True
        rel = str(datei).lstrip("/")
        return ["/" + _maskiere(rel)], True

    async def _spielende_ausnahmen(self) -> list[str]:
        return (await self._spielende_auskunft())[0]

    def _url(self) -> str:
        k = self.konfig
        wer = f"{k.benutzer}@" if k.benutzer else ""
        unter = f"{k.pfad}/" if k.pfad else ""  # ohne ``pfad`` wie bisher: das Modul selbst ist die Quelle
        return f"rsync://{wer}{k.host}:{k.port}/{k.modul}/{unter}"

    def _basis(self, optionen: Sequence[str], ausnahmen: Sequence[str] = ()) -> list[str]:
        return self.befehl(optionen, ausnahmen)

    def befehl(self, optionen: Sequence[str], ausnahmen: Sequence[str] = (), filter_datei: str | Path | None = None) -> list[str]:
        """Die vollständige Befehlszeile (auch für Tests). Enthält nie ein Passwort.

        ``filter_datei`` (Auswahl-Modus): **alle** Regeln stehen in dieser Datei (``--include-from``); es kommen keine eigenen ``--exclude`` dazu,
        sonst stünden die Includes vor den Ausschlüssen, und rsync nimmt die erste passende Regel."""
        k = self.konfig
        kopf: list[str] = []
        if shutil.which("nice"):
            kopf += ["nice", "-n", "19"]
        if shutil.which("ionice"):  # am Mac gibt es kein ionice
            kopf += ["ionice", "-c", "3"]
        cmd = kopf + [
            self._rsync,
            "-rt",
            "--chmod=D755,F644",
            "--no-motd",
            f"--timeout={IO_TIMEOUT_S}",
            f"--contimeout={VERBINDUNG_TIMEOUT_S}",
        ]
        if k.passwort_datei is not None:
            cmd.append(f"--password-file={k.passwort_datei}")
        cmd += list(optionen)
        if filter_datei is not None:
            cmd.append(f"--include-from={filter_datei}")
        else:
            for a in AUSSCHLUESSE + NIE_AUF_DIE_BOX:
                cmd.append(f"--exclude={a}")
            for a in ausnahmen:
                cmd.append(f"--exclude={a}")
        cmd += list(self._zusatz)
        if "--list-only" in optionen:
            cmd.append(self._url())
        else:
            cmd += [self._url(), str(self.medien) + "/"]
        pruefe_nur_lesend(cmd)
        return cmd

    def _grund_aus_code(self, code: int, fehl: str) -> str:
        if self._abbruch_grund is not None:
            return self._abbruch_grund
        if code in _NETZ_CODES:
            return "netz_weg"
        if "auth failed" in fehl or "password file" in fehl:
            return "anmeldung"
        if code == 5 or (code == 23 and "change_dir" in fehl):
            return "quelle_fehlt"  # unbekanntes Modul, Pfad des Moduls fehlt, ``[sync] pfad`` gibt es im Modul nicht, ...
        return "rsync_fehler"

    async def _rsync_lauf(
        self,
        cmd: list[str],
        *,
        lies: bool = False,
        je_zeile: Callable[[str], Awaitable[None]] | None = None,
    ) -> tuple[int, list[str], str]:
        env = dict(os.environ if self._umgebung is None else self._umgebung)
        env.pop("RSYNC_PASSWORD", None)
        k = self.konfig
        if k.passwort_umgebung:
            wert = env.get(k.passwort_umgebung)
            if not wert:
                raise _Abbruch("anmeldung", f"Umgebungsvariable {k.passwort_umgebung} fehlt")
            env["RSYNC_PASSWORD"] = wert
        if k.passwort_datei is not None and not Path(k.passwort_datei).is_file():
            raise _Abbruch("anmeldung", "passwort_datei fehlt")
        self._pruefe_abbruch()
        try:
            p = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                stdin=asyncio.subprocess.DEVNULL,
                env=env,
            )
        except FileNotFoundError as e:
            raise _Abbruch("rsync_fehler", f"rsync nicht gefunden: {e}") from e
        self._prozess = p
        zeilen: list[str] = []
        fehl_task = asyncio.get_running_loop().create_task(self._lies_alles(p.stderr))
        try:
            await self._lies_zeilen(p.stdout, zeilen if lies else None, je_zeile)
            code = await p.wait()
        except asyncio.CancelledError:
            await self._beende_prozess(p)
            raise
        finally:
            if p.returncode is None:
                await self._beende_prozess(p)
        fehl = (await fehl_task).decode("utf-8", "replace")
        self._prozess = None
        return code, zeilen, fehl

    @staticmethod
    async def _lies_alles(strom: asyncio.StreamReader | None) -> bytes:
        return await strom.read() if strom is not None else b""

    @staticmethod
    async def _lies_zeilen(
        strom: asyncio.StreamReader | None,
        sammeln: list[str] | None,
        je_zeile: Callable[[str], Awaitable[None]] | None,
    ) -> None:
        """Zeilen bei ``\\n`` und ``\\r`` trennen (``--info=progress2`` überschreibt die Zeile mit ``\\r``)."""
        if strom is None:
            return
        rest = ""
        while True:
            block = await strom.read(65536)
            if not block:
                break
            teile = re.split(r"[\r\n]", rest + block.decode("utf-8", "replace"))
            rest = teile.pop()
            for z in teile:
                if not z:
                    continue
                if sammeln is not None:
                    sammeln.append(z)
                if je_zeile is not None:
                    await je_zeile(z)
        if rest:
            if sammeln is not None:
                sammeln.append(rest)
            if je_zeile is not None:
                await je_zeile(rest)

    @staticmethod
    async def _beende_prozess(p: asyncio.subprocess.Process) -> None:
        if p.returncode is not None:
            return
        with contextlib.suppress(ProcessLookupError):
            p.send_signal(signal.SIGTERM)
        try:
            await asyncio.wait_for(p.wait(), ABBRUCH_WARTEN_S)
        except asyncio.TimeoutError:
            with contextlib.suppress(ProcessLookupError):
                p.kill()
            await p.wait()


# --- MPD-Haken ---------------------------------------------------------------------------------------


class MpdHaken:
    """Die zwei MPD-Haken für ``Sync``: spielende Datei und Neueinlesen. Je Aufruf eine kurze Verbindung,
    so stört der Sync die Verbindung des Players nicht. ``fabrik`` liefert einen ``mpd.asyncio.MPDClient``
    (oder Ersatz im Test)."""

    def __init__(self, host: str, port: int, *, fabrik: Callable[[], Any] | None = None, schlafen=asyncio.sleep) -> None:
        self.host = host
        self.port = port
        self._fabrik = fabrik
        self._schlafen = schlafen

    def _neu(self) -> Any:
        if self._fabrik is not None:
            return self._fabrik()
        from mpd.asyncio import MPDClient  # spät: nur der echte Dienst braucht python-mpd2

        return MPDClient()

    async def aktuelle_datei(self) -> str | None:
        """Pfad der gerade geladenen Datei relativ zum Medienordner (``currentsong``), sonst ``None``."""
        c = self._neu()
        await c.connect(self.host, self.port)
        try:
            song = await c.currentsong()
            return song.get("file") if song else None
        finally:
            with contextlib.suppress(Exception):
                c.disconnect()

    async def playlist_dateien(self) -> list[str]:
        """Pfade aller Einträge der Warteschlange (``playlistinfo``), relativ zum Medienordner."""
        c = self._neu()
        await c.connect(self.host, self.port)
        try:
            return [e["file"] for e in await c.playlistinfo() if isinstance(e, dict) and e.get("file")]
        finally:
            with contextlib.suppress(Exception):
                c.disconnect()

    async def einlesen(self) -> None:
        """``update`` und warten, bis MPD fertig ist (höchstens ``MPD_EINLESEN_MAX_S``)."""
        c = self._neu()
        await c.connect(self.host, self.port)
        try:
            await c.update()
            ende = time.monotonic() + MPD_EINLESEN_MAX_S
            while time.monotonic() < ende:
                if "updating_db" not in await c.status():
                    return
                await self._schlafen(0.5)
        finally:
            with contextlib.suppress(Exception):
                c.disconnect()
