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
Löschbarem, Vorrang, Überspringen in ``tobie``, ab ``haekchen`` streng), zwei Schutzgrenzen (25 % je Lauf und je 24 Stunden, rsync-Schutz
in Dateien) mit Warten auf Bestätigung, Trockenlauf, Platzprüfung, Vorab-Löschen, Holen mit **einer** Filterdatei ``var/auswahl.filter``
(``--include-from``, keine eigenen ``--exclude`` mehr), Aufräumen über Umbenennen in ``.loeschen-<n>``. Ohne je gesehene Auswahl bleibt das
bisherige Spiegeln (P7). Eine ungültige Auswahl ohne gespeicherten Stand bricht mit ``auswahl_ungueltig`` ab (P8).

Lautheit (Entscheidung J, 09.11.): Testmedien und Hörspiele tragen ReplayGain-Tags. Der Sync überträgt die
Dateien unverändert. Es gibt keine Neuberechnung auf der Box, denn ``rsgain`` läuft auf dem NAS. Darum
verändert der Sync nie Tags und verlangt keine Prüfsummen-Umgehung wie ``--checksum``.

**Ziel-Phase (W1, 04.12., ``docs/designs/spielen-waehrend-sync.md`` 5):** Startet ``app`` einen Lauf mit einem ``Ziel`` (``start(grund, ziel)``), holt ``_ziel_phase``
zuerst nur dieses Hörspiel, bevor Schritt 1 beginnt: Z0 (``--list-only`` des Ziel-Ordners, schreibt ``var/teilfolgen.json``), Z1 (``serie.json``), dann in Schritten
Start-Track und die zwei folgenden, Rest der Start-Folge, die nächsten drei Folgen laut ``serie.json``, Rest. Jeder Schritt hat eine eigene Filterdatei
``var/ziel.filter``, kein ``--delete``, kein ``--delay-updates``, und meldet fertige Dateien alle 2 s über ``bei_datei_da``. ``app`` erfährt Phase und Ende der
Ziel-Phase über die Rückrufe ``bei_phase`` und ``bei_ziel_ende`` (kein Ereignis: sie gehen nicht in den Kern). Abgebrochen werden darf für ein Ziel nur,
solange noch nichts gelöscht wird (``ziel_abbrechen``). Die Ziel-Phase meldet kein ``SyncFortschritt`` (kein ``prozent``).

Das Passwort steht nie in der Befehlszeile: ``--password-file`` (Pfad) oder die Umgebungsvariable
``RSYNC_PASSWORD`` nur für den Kindprozess. Das Protokoll enthält keine Passwörter.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import time
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import events as ev
from . import kopie as kp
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
    kopie_regeln,
    stand_aus_plan,
    ueber_grenze,
    MIN_MEDIEN_BYTES,
)
from .auswahl import _LISTE as _LISTE_ZEILE
from .auswahl import entschluessele_name, fasse_zusammen, maskiere
from .config import SyncKonfig
from .eventlog import logge
from .library import (
    TEILFOLGEN_DATEI,
    SerieJson,
    audio_tracks,
    folgen_ordner_name_gueltig,
    ist_audio,
    lies_teilfolgen,
    parse_serie_json,
    sortiere_natuerlich,
)
from .syncregel import HOTSPOT_AKKU_MIN_PROZENT, ZIEL_AKKU_VORGABE_PROZENT, sync_erlaubt

#: Im Hotspot ist der Sync erlaubt, wenn der Akku über dieser Grenze liegt (oder ein Lader dran ist). Eine Quelle: ``syncregel``.
AKKU_GRENZE_HOTSPOT = HOTSPOT_AKKU_MIN_PROZENT
#: Mehr als dieser Anteil an Löschungen (in Prozent der vorhandenen Dateien) bricht den Sync ab.
MAX_LOESCHEN_PROZENT = 20
IO_TIMEOUT_S = 60  # rsync ``--timeout``: so lange darf keine Daten fließen
VERBINDUNG_TIMEOUT_S = 15  # rsync ``--contimeout``
EINLESEN_BEENDEN_WARTEN_S = 5.0  # ``_nach_abbruch`` bei ``akku_tiefstand``, ``herunterfahren`` und ``dienst_beendet``: so lange auf das Ende von ``einlesen`` warten
ABBRUCH_WARTEN_S = 10.0  # nach SIGTERM so lange warten, dann SIGKILL
FORTSCHRITT_ABSTAND_S = 1.0
MPD_EINLESEN_MAX_S = 300.0
#: Zeitgrenze für jede MPD-Auskunft im Sync (``currentsong``, ``playlistinfo``; Runde 4, CB-9). Läuft sie ab, gilt „keine Auskunft“: nichts löschen.
MPD_AUSKUNFT_TIMEOUT_S = 10.0
#: Schrittweite beim Warten auf die zurückgehaltene Auswahl (CB-8): so oft wird auf Abbruch und Eintreffen geprüft.
AUSWAHL_WARTEN_SCHRITT_S = 0.5

#: Ziel-Phase (W1, 5.3): so oft prüft Sync während eines Ziel-Schritts per ``stat``, welche Soll-Dateien jetzt im Medienordner liegen („Datei da“)
ZIEL_PRUEFEN_S = 2.0
#: Ziel-Phase (5.2): der Start-Track und so viele Tracks danach je ein eigener Schritt (R2-6)
ZIEL_TRACKS_EINZELN = 3
#: Ziel-Phase (5.2): so viele fehlende Folgen nach der Start-Folge je ein eigener Schritt
ZIEL_FOLGEN_EINZELN = 3
ZIEL_FILTER_NAME = "ziel.filter"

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
#: S3-B6: Die Trockenläufe hängen jeder Zeile die neue Größe an (``--out-format``, Tab, dann ``%l``); so rechnet die Box den Zuwachs je Datei.
TROCKEN_FORMAT = "--out-format=%i %n\t%l"
_GROESSE_ENDE = re.compile(r"\t(\d+)\s*$")


def lies_trockenlauf(aus: Sequence[str]) -> tuple[list[str], list[tuple[str, int]], int]:
    """Ausgabe eines Trockenlaufs (``-i``, ``TROCKEN_FORMAT``, ``--stats``) -> ``(Zeilen ohne Größe, [(Pfad, neue Größe)] der übertragenen
    regulären Dateien, Bruttosumme laut ``--stats``)``. Ordner, Links, Löschzeilen und reine Attributänderungen (``.f..t...``) zählen nicht;
    der Pfad ist alles zwischen Itemize-Feld und letztem Tab (Leerzeichen im Namen sind erlaubt)."""
    zeilen: list[str] = []
    dateien: list[tuple[str, int]] = []
    brutto = 0
    for z in aus:
        g = _GROESSE.search(z)
        if g:
            brutto = int(re.sub(r"[.,]", "", g.group(1)))
        e = _GROESSE_ENDE.search(z)
        if e is None:
            zeilen.append(z)
            continue
        ohne = z[: e.start()]
        zeilen.append(ohne)
        m = _ITEM.match(ohne)
        if m and m.group(1) == ">" and m.group(2) == "f":
            dateien.append((ohne[m.end():], int(e.group(1))))
    return zeilen, dateien, brutto


def rechne_netto(medien: Path, dateien: Sequence[tuple[str, int]]) -> int:
    """S3-B6: Platz, den die Übertragung wirklich braucht. Neue Dateien voll; eine Datei, die lokal schon liegt, ersetzt rsync (Temp-Kopie, dann
    Umbenennen): sie braucht ihren Zuwachs (neu minus alt, nie unter 0). Dazu einmal die größte solche Datei, die vorübergehend neben dem Original liegt
    (rsync überträgt nacheinander). Blockierend: in einem Thread aufrufen."""
    netto = 0
    groesste = 0
    for rel, neu in dateien:
        try:
            st = os.stat(medien / rel)
        except OSError:
            netto += neu
            continue
        if not stat.S_ISREG(st.st_mode):
            netto += neu
            continue
        netto += max(neu - st.st_size, 0)
        groesste = max(groesste, neu)
    return netto + groesste

Ausgabe = Callable[[ev.Ereignis], "Awaitable[None] | None"]
#: ``(phase, ziel)``: ``"ziel"`` (Beginn der Ziel-Phase), ``"haupt"`` (Beginn des Hauptteils), ``"aus"`` (der Lauf ist zu Ende, nach dem letzten Ereignis)
PhasenHaken = Callable[[str, "ev.Ziel | None"], "Awaitable[None] | None"]
#: ``(ziel, pfade)``: neue Audiodateien (Pfade relativ zum Medienordner, in Reihenfolge der Schritte), die jetzt fertig im Medienordner liegen
DateiDaHaken = Callable[["ev.Ziel", "tuple[str, ...]"], "Awaitable[None] | None"]
#: ``(ziel, grund)``: genau einmal beim Verlassen der Ziel-Phase; ``grund`` ist ``None`` bei „fertig“ (Gründe: Design 5.5)
ZielEndeHaken = Callable[["ev.Ziel", "str | None"], "Awaitable[None] | None"]
AktuelleDatei = Callable[[], Awaitable["str | None"]]
Einlesen = Callable[[], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class SyncFortschritt(ev.Ereignis):
    """Zwischenstand eines laufenden Syncs (Lücke im Vertrag: ``core-interface.md`` kennt kein solches Ereignis).

    ``prozent`` ist der Gesamtfortschritt laut rsync (0 bis 100), ``dateien`` die bisher übertragenen Dateien.
    """

    prozent: int
    dateien: int


def regel_erlaubt(
    klasse: str | None, am_lader: bool | None, akku: int | None, *, nur_ziel: bool = False,
    warnung_prozent: int = ZIEL_AKKU_VORGABE_PROZENT,
) -> bool:
    """Netz-Regel: ``home`` immer; ``hotspot`` am Lader oder bei Akku über 50 %; sonst nie. Die Regel steht in ``syncregel``.
    ``nur_ziel``: die Ziel-Regel (Hotspot: Lader oder Akku über ``warnung_prozent``)."""
    return sync_erlaubt(klasse, am_lader, akku, nur_ziel=nur_ziel, warnung_prozent=warnung_prozent)[0]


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


def raeume_loeschreste(medien: Path) -> int:
    """Entfernt liegen gebliebene ``.loeschen-*`` im Medienordner (A-5: Dienststart und Schritt 0 des Syncs). Gibt die Zahl der Reste zurück."""
    try:
        namen = [n for n in os.listdir(medien) if n.startswith(LOESCHEN_PRAEFIX)]
    except OSError:
        return 0
    for n in namen:
        _entferne_pfad(medien / n)
    return len(namen)


def _summe_lokal(lokal: dict[str, dict[str, int]], pfade: Sequence[str]) -> int:
    """Bytes der lokalen Dateien, die rsync löschen würde (``Ordner/relativer/Pfad``)."""
    n = 0
    for p in pfade:
        o, _, rest = p.partition("/")
        n += lokal.get(o, {}).get(rest, 0)
    return n


def _pat(name: str, ende: bool = False) -> str:
    """Name in einer Filterzeile (``maskiere``); ``ende``: der Name steht am Ende der Zeile."""
    return maskiere(name, ende=ende)


def zerlege_folgen(dateien: Mapping[str, int]) -> tuple[dict[str, int], dict[str, list[tuple[str, int]]]]:
    """Dateien eines Serien-Ordners (Pfade relativ zu ihm, Bytes) -> ``(Datei-Folgen, Ordner-Folgen)``.

    Datei-Folge: Audiodatei direkt im Ordner. Ordner-Folge: Unterordner mit Audiodateien; Tracks in natürlicher Sortierung (``library.audio_tracks``,
    dieselbe Regel wie die Bibliothek, R2-13). Tiefer verschachtelte Dateien zählen wie in der Bibliothek nicht."""
    datei_folgen: dict[str, int] = {}
    sammel: dict[str, dict[str, int]] = {}
    for rel, b in dateien.items():
        teile = rel.split("/")
        if len(teile) == 1:
            if ist_audio(rel):
                datei_folgen[rel] = b
        elif len(teile) == 2:
            folge, name = teile
            if folgen_ordner_name_gueltig(folge) and ist_audio(name):
                sammel.setdefault(folge, {})[name] = b
    return datei_folgen, {f: [(n, d[n]) for n in audio_tracks(d)] for f, d in sammel.items()}


@dataclass(slots=True)
class _Schritt:
    """Ein Ziel-Schritt (``spielen-waehrend-sync.md`` 5.2): ein rsync-Aufruf mit eigener Filterdatei."""

    name: str
    includes: list[str]
    #: Soll-Dateien des Schritts: ``(Pfad relativ zum Medienordner, Bytes laut Quelle)``; für Platz, Überspringen und „Datei da“
    dateien: list[tuple[str, int]]
    #: läuft auch, wenn alles da zu sein scheint (der letzte Schritt holt auch, was die Soll-Dateien nicht kennen)
    immer: bool = False
    #: Filterzeilen vor den Includes (die Kopie-Zeilen von ``kopie_regeln``); nur Schritte, die ganze Ordner holen
    vor: list[str] = field(default_factory=list)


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
        zustand: str | Path | None = None,
        warnung_prozent: int = ZIEL_AKKU_VORGABE_PROZENT,
        bei_phase: PhasenHaken | None = None,
        bei_datei_da: DateiDaHaken | None = None,
        bei_ziel_ende: ZielEndeHaken | None = None,
        bei_mpd_offen: Callable[[tuple[str, ...]], Any] | None = None,
        bibliothek_laden: Callable[[], Any] | None = None,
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
        self._bibliothek_laden = bibliothek_laden  # CB-4: ``app`` lädt die Bibliothek, bevor ein ersetztes Original verschwindet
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
        #: Zustandsverzeichnis (``var/``): ``ziel.filter`` und ``teilfolgen.json``. Vorgabe: das Verzeichnis der Auswahl (``app`` gibt beiden ``[pfade] zustand``)
        self._zustand = Path(zustand) if zustand is not None else (auswahl.verzeichnis if auswahl is not None else self.medien.parent / "var")
        self._ziel_filter_pfad = self._zustand / ZIEL_FILTER_NAME
        self._teilfolgen_pfad = self._zustand / TEILFOLGEN_DATEI
        self._warnung_prozent = warnung_prozent  # ``[strom] warnung_prozent``: Grenze der Ziel-Regel im Hotspot
        #: Rückrufe an ``app`` (W1-3); jeder darf eine Funktion oder eine Coroutine sein, Fehler darin kippen den Sync nie. Auch nachträglich setzbar.
        self.bei_phase = bei_phase
        self.bei_datei_da = bei_datei_da
        #: Ordner (erste Ebene im Medienordner), in die der Lauf Dateien geholt hat, ohne dass MPD sie danach **ganz** eingelesen hat. Der Lauf meldet sie vor seinem
        #: letzten Ereignis (``bei_mpd_offen``); ``app`` liest sie in MPD ein, **bevor** eine Bibliothek sie zeigt (``BibliothekGeladen`` zeigt nie Dateien, die MPD nicht kennt).
        self.bei_mpd_offen = bei_mpd_offen
        self._geholt_ordner: set[str] = set()
        self.bei_ziel_ende = bei_ziel_ende
        #: F4: ``app`` setzt hier „das Herunterfahren ist beschlossen“; solange es ``True`` liefert, startet kein Lauf (``start``, ``takt``).
        self.start_gesperrt: Callable[[], bool] | None = None
        self._phase = "aus"  # ``aus`` | ``ziel`` | ``haupt``
        self._phase_gemeldet = "aus"
        self._lauf_ziel: ev.Ziel | None = None  # das Ziel des laufenden Laufs (``start(grund, ziel)``)
        self._ziel_abbruch_ok = False  # „Abbruch für ein Ziel erlaubt“: eine zusammenhängende Spanne, siehe ``ziel_abbruch_erlaubt``
        self._ziel_ende_offen = False  # die Ziel-Phase hat ihr ``ende`` noch nicht gemeldet
        self._ziel_neu = 0  # in der Ziel-Phase übertragene Dateien
        self._kopien_lokal: dict[str, dict[str, kp.Stuecke]] = {}  # Schneller Start: lokal gelesene ``stuecke.json`` des laufenden Plans (``ordner -> folge``)
        self._ziel_gemeldet: set[str] = set()  # Pfade (relativ zum Medienordner), für die ``bei_datei_da`` schon kam oder die schon vor der Ziel-Phase da waren
        self._feste_ziele: tuple[str, ...] = ()  # Ordner, die beim Vorab-Löschen und Aufräumen fest sind (liegender Tobie, offenes Ziel)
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
        war_ziel_erlaubt = self.erlaubt(nur_ziel=True)
        self._netz = klasse
        if klasse == "offline" and self.laeuft:
            self._abbrechen_anfordern("netz_weg")
        if (not war_erlaubt and self.erlaubt()) or (not war_ziel_erlaubt and self.erlaubt(nur_ziel=True)):
            # Lücke ohne Netz 5: auch die Ziel-Regel öffnet den Takt (Hotspot ohne Lader bei Akku zwischen Warnschwelle und 50 %); ein offenes Ziel startet sofort
            self.letzter_start = None

    def setze_lader(self, am_lader: bool) -> None:
        """Lader dran oder weg. Ein neu angeschlossener Lader macht im Hotspot einen Sync möglich (wie bei ``setze_netz``)."""
        war_erlaubt = self.erlaubt()
        self._am_lader = am_lader
        if not war_erlaubt and self.erlaubt():
            self.letzter_start = None

    def setze_akku(self, prozent: int) -> None:
        self._akku = prozent

    def setze_warnung_prozent(self, prozent: int) -> None:
        """``[strom] warnung_prozent``: Im Hotspot ohne Lader reicht für die Ziel-Regel ein Akku **über** diesem Wert."""
        self._warnung_prozent = prozent

    def setze_feste_ziele(self, ziele: Iterable["ev.Ziel | None"]) -> None:
        """Die Ziele, die beim Vorab-Löschen und Aufräumen als **fest** gelten (5.4): der liegende Tobie und das offene Ziel (``app`` ruft es bei jeder
        Änderung auf). Das Ziel des laufenden Laufs ist immer fest. Gelöscht wird dann nur, was nicht mehr fest ist."""
        self._feste_ziele = tuple(sorted({z.ordner for z in ziele if z is not None and z.ordner}))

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

    @property
    def phase(self) -> str:
        """``"ziel"`` (Ziel-Phase eines Laufs mit Ziel, auch gleich nach ``start``), ``"haupt"`` (der Lauf ohne Ziel-Phase oder nach ihr) oder ``"aus"`` (kein Lauf)."""
        return self._phase if self.laeuft else "aus"

    @property
    def ziel(self) -> ev.Ziel | None:
        """Das Ziel des laufenden Laufs (``start(grund, ziel)``), sonst ``None``."""
        return self._lauf_ziel if self.laeuft else None

    @property
    def ziel_abbruch_erlaubt(self) -> bool:
        """Darf ``ziel_abbrechen`` jetzt wirken? Ja von ``start`` an bis kurz vor dem Vorab-Löschen (Quelle listen, Plan, Trockenlauf, Ziel-Phase) und noch einmal
        nur während des Holens des Hauptteils. Nie beim Vorab-Löschen, Aufräumen und Einlesen (``False``: ``app`` merkt das Ziel vor, ``vorgemerkt``)."""
        return self.laeuft and self._ziel_abbruch_ok

    def ziel_abbrechen(self) -> bool:
        """„Bitte für ein anderes Ziel abbrechen“ (Grund ``ziel``; ``app`` startet danach neu, wenn der Abbruchgrund noch ``ziel`` ist und die Ziel-Regel gilt).

        Die Prüfung und die Anforderung geschehen ohne ``await`` dazwischen (wie ``holen_abbrechen``). ``True``: der Lauf endet jetzt mit ``SyncAbgebrochen("ziel")``
        (auch wenn ein früherer Aufruf ihn schon angefordert hat). ``False``: nicht erlaubt (Löschen, Aufräumen, Einlesen oder kein Lauf) oder ein **anderer** Grund
        war zuerst da (erster Grund gewinnt)."""
        if not self.ziel_abbruch_erlaubt:
            return False
        self._abbrechen_anfordern("ziel")
        return self._abbruch_grund == "ziel"

    def holen_abbrechen(self, grund: str) -> bool:
        """B9: Bricht nur ein laufendes Holen des Auswahl-Modus ab (nicht die Listen-, Plan- oder Aufräumphase). ``False``, wenn keines läuft.
        Die Prüfung und die Anforderung geschehen ohne ``await`` dazwischen, so kann der Abbruch nie ein Löschen treffen."""
        if self.holen_revision is None:
            return False
        self._abbrechen_anfordern(grund)
        return True

    def erlaubt(self, nur_ziel: bool = False) -> bool:
        """Die normale Regel (Hauptteil) oder mit ``nur_ziel=True`` die Ziel-Regel (Ziel-Phase, ``syncregel``)."""
        return regel_erlaubt(self._netz, self._am_lader, self._akku, nur_ziel=nur_ziel, warnung_prozent=self._warnung_prozent)

    # --- Steuerung --------------------------------------------------------------------------------

    async def start(self, grund: str = "ha", ziel: ev.Ziel | None = None) -> bool:
        """Sync anfordern (``SyncStarten``). ``False``, wenn schon einer läuft (dann kein Ereignis).

        Verbietet die Regel den Sync, kommt ``SyncAbgebrochen("regel")`` und die Antwort ist ``False``.

        Mit ``ziel`` (W1) beginnt der Lauf mit der Ziel-Phase. Die Regel gilt je Teil (5.1): hier die Ziel-Regel (``nur_ziel``); der Hauptteil prüft die normale Regel
        selbst, wenn er dran ist. Ist sie dann nicht erfüllt, endet der Lauf nach der Ziel-Phase mit ``SyncFertig`` (Zeile im Protokoll). Läuft nur die Ziel-Phase
        (``grund == "ziel_fehlt"`` und der Hauptteil wäre ohne Ziel nicht dran), endet der Lauf ebenfalls nach ihr."""
        if self.laeuft:
            logge("sync", "INFO", "start", "laeuft_schon", daten={"grund": grund})
            return False
        if self._start_gesperrt():
            logge("sync", "INFO", "start", "herunterfahren", daten={"grund": grund})
            await self._sende(ev.SyncAbgebrochen("regel"))  # wie eine verneinende Regel: die Aufrufer (``app``, ``ZielVermittlung``) kennen diesen Weg
            return False
        if not self.erlaubt(nur_ziel=ziel is not None):
            logge("sync", "INFO", "start", "regel", daten={"netz": self._netz, "lader": self._am_lader, "akku": self._akku})
            await self._sende(ev.SyncAbgebrochen("regel"))
            return False
        self._abbruch_grund = None
        self.letzter_start = self._mono()
        # alles, was ``app`` gleich nach ``await start`` liest, steht schon: Ziel, Phase, Abbruchmarke (ohne ``await`` bis zum Task)
        self._lauf_ziel = ziel
        self._phase = "ziel" if ziel is not None else "haupt"
        self._phase_gemeldet = "aus"
        self._ziel_abbruch_ok = True
        self._ziel_ende_offen = ziel is not None  # auch wenn schon die Vorarbeit wirft, kommt ``bei_ziel_ende``
        self._aufgabe = asyncio.get_running_loop().create_task(self._lauf(grund, ziel), name="tobibox-sync")
        return True

    async def takt(self, intervall_s: float | None = None, ziel: ev.Ziel | None = None) -> bool:
        """Zeitgesteuerter Start: läuft nur, wenn das Intervall um ist und die Regel es erlaubt (sonst still).
        ``ziel``: das offene Ziel von ``app`` (der Lauf beginnt dann mit der Ziel-Phase, und die Ziel-Regel öffnet den Takt)."""
        if self.laeuft or self._start_gesperrt() or not self.erlaubt(nur_ziel=ziel is not None):
            return False
        abstand = self.konfig.intervall_s if intervall_s is None else intervall_s
        if self.letzter_start is not None and self._mono() - self.letzter_start < abstand:
            return False
        return await self.start("takt", ziel)

    def _start_gesperrt(self) -> bool:
        """Ist das Herunterfahren beschlossen (Befund F4)? Fehler im Rückruf sperren nicht."""
        haken = self.start_gesperrt
        if haken is None:
            return False
        try:
            return bool(haken())
        except Exception:  # noqa: BLE001
            return False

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
        # Der erste Grund gewinnt; nur ``ziel`` (ein Wunsch, kein Notfall) weicht jedem anderen Grund (Akku-Tiefstand, Dienstende, Netz weg): ``app`` startet nur
        # nach ``SyncAbgebrochen("ziel")`` neu und soll nach einem Notfall nie neu starten.
        if self._abbruch_grund is None or (self._abbruch_grund == "ziel" and grund != "ziel"):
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

    async def _rufe(self, haken: Callable[..., Any] | None, *args: Any) -> None:
        """Einen Rückruf an ``app`` aufrufen (Funktion oder Coroutine); ein Fehler darin kippt den Sync nicht."""
        if haken is None:
            return
        try:
            r = haken(*args)
            if inspect.isawaitable(r):
                await r
        except Exception as fehler:  # noqa: BLE001
            logge("sync", "ERROR", "haken", "fehler", daten={"detail": repr(fehler)})

    async def _melde_phase(self) -> None:
        """``bei_phase`` bei jedem Wechsel von ``_phase`` (einmal je Wert)."""
        if self._phase != self._phase_gemeldet:
            self._phase_gemeldet = self._phase
            await self._rufe(self.bei_phase, self._phase, self._lauf_ziel)

    async def _melde_ziel_ende(self, grund: str | None) -> None:
        """Das ``ende`` der Ziel-Phase: genau einmal je Ziel-Phase, aus jedem Weg heraus (fertig, weiches Ende, Abbruch, Fehler)."""
        ziel = self._lauf_ziel
        if not self._ziel_ende_offen or ziel is None:
            return
        self._ziel_ende_offen = False
        logge("sync", "INFO", "ziel", "ende", daten={"serie": ziel.serie_id, "folge": ziel.folge if ziel.folge else None, "grund": grund, "neu": self._ziel_neu})
        await self._rufe(self.bei_ziel_ende, ziel, grund)

    async def _melde_mpd_offen(self) -> None:
        """Vor dem letzten Ereignis des Laufs: die Ordner, die MPD nach dem Holen noch nicht ganz eingelesen hat (nach einem Abbruch mit Geholtem, nach einem Lauf nur mit
        Ziel-Phase). Der Rückruf kommt **vor** ``SyncFertig`` / ``SyncAbgebrochen``, damit ``app`` die Ordner kennt, wenn es die Bibliothek neu lädt."""
        if self._geholt_ordner:
            await self._rufe(self.bei_mpd_offen, tuple(sorted(self._geholt_ordner)))

    def _merke_geholt(self, zeile: str, m: re.Match[str]) -> None:
        """Eine übertragene Datei (``>f``) aus der rsync-Zeile: ihr Ordner auf der ersten Ebene gilt als „MPD kennt ihn noch nicht ganz“ (``""``: Datei im Medienordner selbst)."""
        name = entschluessele_name(zeile[m.end():].rstrip("\r\n"))
        self._geholt_ordner.add(name.split("/", 1)[0] if "/" in name else "")

    async def _einlesen_gelaufen(self) -> None:
        """MPD ganz neu einlesen lassen (``einlesen``); gelingt es, kennt MPD alles Geholte (die Ordner sind nicht mehr offen)."""
        assert self._einlesen is not None
        await self._einlesen()
        self._geholt_ordner.clear()

    async def _lauf_ende_pflege(self, grund: str | None) -> None:
        """Vor dem letzten Ereignis des Laufs (fertig oder abgebrochen): das ``ende`` der Ziel-Phase melden, falls noch offen, und ``teilfolgen.json`` pflegen
        (Einträge vollständiger Folgen und verschwundener Serien fallen weg, auch nach einem Abbruch)."""
        await self._melde_ziel_ende(grund or "abgebrochen")
        await self._melde_mpd_offen()
        try:
            await asyncio.to_thread(self._teilfolgen_pflegen, None)
        except Exception as fehler:  # noqa: BLE001
            logge("sync", "WARNING", "teilfolgen", "pflege_fehler", daten={"detail": repr(fehler)})

    async def _lauf(self, grund: str, ziel: ev.Ziel | None = None) -> None:
        self._geloescht = 0
        self._ziel_neu = 0
        self._geholt_ordner = set()
        await self._sende(ev.SyncGestartet())
        logge("sync", "INFO", "sync", "gestartet", daten={"grund": grund, "ziel": ziel is not None})
        try:
            try:
                neu, geloescht, weggelassen = await self._durchfuehren(grund, ziel)
            finally:
                self._ziel_abbruch_ok = False  # ab hier gibt es keinen Abbruch für ein Ziel mehr (``_nach_abbruch`` liest ein)
        except _Abbruch as a:
            g = self._abbruch_grund or a.grund
            logge("sync", "INFO" if g == "ziel" else "WARNING", "sync", "abgebrochen", daten={"grund": g, "detail": a.detail})
            await self._nach_abbruch(g)
            await self._lauf_ende_pflege(g)
            await self._sende(ev.SyncAbgebrochen(g, self._geloescht))
        except asyncio.CancelledError:
            await self._melde_ziel_ende(self._abbruch_grund or "abgebrochen")
            await self._melde_mpd_offen()
            await self._sende(ev.SyncAbgebrochen(self._abbruch_grund or "abgebrochen", self._geloescht))
            raise
        except Exception as fehler:
            logge("sync", "ERROR", "sync", "fehler", daten={"detail": repr(fehler)})
            await self._nach_abbruch("rsync_fehler")
            await self._lauf_ende_pflege("rsync_fehler")
            await self._sende(ev.SyncAbgebrochen("rsync_fehler", self._geloescht))
        else:
            logge("sync", "INFO", "sync", "fertig", daten={"neu": neu, "geloescht": geloescht, "weggelassen": weggelassen})
            await self._lauf_ende_pflege(None)
            await self._sende(ev.SyncFertig(neu, geloescht, weggelassen))
        finally:
            self._prozess = None
            self._zuletzt = self._mono()
            self._ziel_abbruch_ok = False
            self._phase = "aus"
            if self._phase_gemeldet != "aus":
                self._phase_gemeldet = "aus"
                with contextlib.suppress(Exception):
                    await self._rufe(self.bei_phase, "aus", self._lauf_ziel)
            self._lauf_ziel = None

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
                if grund in ("akku_tiefstand", "dienst_beendet", "herunterfahren"):
                    aufgabe = asyncio.ensure_future(self._einlesen_gelaufen())
                    fertig, _ = await asyncio.wait({aufgabe}, timeout=EINLESEN_BEENDEN_WARTEN_S)
                    if not fertig:
                        aufgabe.cancel()
                        with contextlib.suppress(asyncio.CancelledError, Exception):
                            await aufgabe
                        # B12: Das Warten selbst lief ab (nur dieser Fall): bei großer Bibliothek normal, ``update`` ist bei MPD angekommen. Bei Dienstende kein Fehler.
                        logge("sync", "INFO" if grund in ("dienst_beendet", "herunterfahren") else "WARNING", "mpd_einlesen", "zeit_um",
                              daten={"grund": grund, "warten_s": EINLESEN_BEENDEN_WARTEN_S})
                    else:
                        aufgabe.result()  # ein Fehler aus ``einlesen`` selbst (auch ein ``TimeoutError``) bleibt eine Warnung
                else:
                    await self._einlesen_gelaufen()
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

    def _haupt_ohnehin_dran(self) -> bool:
        """Wäre der Hauptteil auch ohne Ziel jetzt dran (G7)? Revision nicht fertig, nicht im Zustand ``wartet`` und die normale Regel erfüllt.
        Ohne Auswahl (Spiegeln, P7) gilt: dran, wenn die Regel es erlaubt."""
        if not self.erlaubt():
            return False
        sp = self._auswahl
        a = sp.auswahl if sp is not None else None
        if sp is None or a is None:
            return True
        return sp.sperre != a.revision and not sp.wartet_aktiv()

    def _schliesse_ziel_abbruch(self) -> None:
        """Ab hier gibt es keinen Abbruch für ein Ziel mehr. Das Schließen und die Prüfung eines schon angeforderten Abbruchs geschehen ohne ``await`` dazwischen:
        Was ``ziel_abbrechen`` angefordert hat, endet jetzt, und was danach kommt (Löschen, Aufräumen, Einlesen), trifft nie ein ``ziel``."""
        self._ziel_abbruch_ok = False
        self._pruefe_abbruch()

    async def _durchfuehren(self, grund: str = "ha", ziel: ev.Ziel | None = None) -> tuple[int, int, int]:
        neu_ziel = 0
        if ziel is not None:
            sp0 = self._auswahl
            await asyncio.to_thread(self._bereite_vor)
            if sp0 is not None and sp0.auswahl is not None:
                await asyncio.to_thread(self._raeume_vorarbeit)  # Schritt 0 (5.3), die Ziel-Phase folgt danach und vor Schritt 1
            neu_ziel = await self._ziel_phase(ziel)
            if grund == "ziel_fehlt" and not self._haupt_ohnehin_dran():
                logge("sync", "INFO", "ziel", "nur_ziel_phase", daten={"neu": neu_ziel})
                self._schliesse_ziel_abbruch()
                return neu_ziel, 0, 0
            if not self.erlaubt():
                logge("sync", "INFO", "ziel", "haupt_wartet_auf_regel", daten={"netz": self._netz, "lader": self._am_lader, "akku": self._akku, "neu": neu_ziel})
                self._schliesse_ziel_abbruch()
                return neu_ziel, 0, 0
        self._phase = "haupt"
        await self._melde_phase()
        sp = self._auswahl
        if sp is not None:
            await self._warte_auf_auswahl(sp)
            if sp.auswahl is not None:
                neu, geloescht, weggelassen = await self._durchfuehren_auswahl(sp)
                return neu + neu_ziel, geloescht, weggelassen
            if sp.ungueltig_ohne_stand:
                raise _Abbruch("auswahl_ungueltig", "ungültige Auswahl und kein gespeicherter Stand: nichts holen, nichts löschen")
        neu, geloescht = await self._durchfuehren_spiegel()
        return neu + neu_ziel, geloescht, 0

    async def _durchfuehren_spiegel(self) -> tuple[int, int]:
        # Dateizugriffe in einem Thread: Ereignisschleife, Takt und Ring stehen sonst bei vielen Dateien (B10)
        await asyncio.to_thread(self._bereite_vor)

        # 1. Quelle prüfen
        code, aus, fehl = await self._rsync_lauf(self._basis(["--list-only", "-r"], [kp.KOPIE_ORDNER]), lies=True)
        self._pruefe_abbruch()
        if code != 0:
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        if not any(zeile.startswith("-") for zeile in aus):
            raise _Abbruch("quelle_leer")

        # 2. Trockenlauf: Löschungen und Größe
        ausnahmen, auskunft1 = await self._spielende_auskunft()
        code, aus, fehl = await self._rsync_lauf(
            self._basis(["-i", "-8", TROCKEN_FORMAT, "--stats", "--delete", "--dry-run"], [kp.KOPIE_ORDNER, *ausnahmen]), lies=True
        )
        self._pruefe_abbruch()
        if code not in (0, _VANISHED):
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        aus, dateien_neu, brutto = lies_trockenlauf(aus)
        geplant_loeschen = 0
        for zeile in aus:
            m = _LOESCHEN.match(zeile)
            if m and not m.group(1).rstrip().endswith("/"):
                geplant_loeschen += 1
        vorhanden = await asyncio.to_thread(self._zaehle_dateien)
        if zu_viele_loeschungen(geplant_loeschen, vorhanden):
            raise _Abbruch("zu_viele_loeschungen", f"{geplant_loeschen} von {vorhanden}")
        bytes_noetig = await self._netto_noetig(dateien_neu, brutto)
        if self._freier_platz(self.medien) < bytes_noetig + self.konfig.reserve_mb * 1024 * 1024:
            raise _Abbruch("kein_platz", f"{bytes_noetig} Bytes nötig (brutto {brutto})")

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
        neu = await self._rsync_holen(self._basis(optionen, [kp.KOPIE_ORDNER, *ausnahmen]))  # P35: der Spiegelmodus kennt keine Box-Kopien

        # 4. MPD neu einlesen lassen (erst jetzt, nicht beim Start)
        if self._einlesen is not None:
            try:
                await self._einlesen_gelaufen()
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
                self._merke_geholt(z, m)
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
        self._ziel_abbruch_ok = True  # das Holen des Hauptteils ist wieder abbrechbar (W1); der Abbruch läuft nie in ein Löschen hinein
        try:
            code, _, fehl = await self._rsync_lauf(cmd, je_zeile=zeile)
        finally:
            self._holen_revision = None
            self._ziel_abbruch_ok = False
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

    def _feste_ziel_ordner(self) -> set[str]:
        """Ordner, die wegen eines Ziels fest sind (5.4): der liegende Tobie und das offene Ziel (``setze_feste_ziele``) und das Ziel des laufenden Laufs."""
        fest = set(self._feste_ziele)
        z = self._lauf_ziel
        if z is not None and z.ordner:
            fest.add(z.ordner)
        return fest

    async def _fest_ordner(self) -> tuple[dict[str, str], bool]:
        """Ordner der spielenden Serie und der Warteschlange (Ordner -> Grund ``spielt`` oder ``warteschlange``, ``spielt`` gewinnt) und ob MPD Auskunft
        gab. Ohne Auskunft löscht der Lauf nichts. Dazu die festen Ziele (Grund ``ziel``, 5.4): sie bleiben beim Vorab-Löschen und Aufräumen stehen."""
        fest: dict[str, str] = {}
        ok = True
        try:
            pfade = await self._mpd_pfade_mit_grund()
        except Exception as fehler:  # noqa: BLE001
            logge("sync", "WARNING", "currentsong", "fehler", daten={"detail": repr(fehler)})
            pfade, ok = None, False
        for p, grund in pfade or ():
            if "/" in p and fest.get(p.split("/", 1)[0]) != "spielt":
                fest[p.split("/", 1)[0]] = grund
        for o in self._feste_ziel_ordner():
            fest.setdefault(o, "ziel")
        return fest, ok

    def _raeume_vorarbeit(self) -> None:
        """Schritt 0: liegen gebliebene ``.loeschen-*`` und ``.rsync-tmp`` entfernen."""
        raeume_loeschreste(self.medien)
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
        loesch = plan.loesch_bytes_grenze  # Schneller Start (P28): ohne die ersetzten Originale (``r``), der Inhalt bleibt als Kopie erhalten
        nenner = medien_bytes(lokal)
        if not plan.loeschliste or loesch == 0 or nenner < MIN_MEDIEN_BYTES:
            return None
        ueber = ueber_grenze(loesch, nenner)
        if not ueber and zeit_ok:
            ueber = ueber_grenze(sp.geloescht_letzte_24h(wall) + loesch, nenner)
        if not ueber:
            return None
        namen = [u.name for u in plan.loeschliste if u.art != "r"]
        best = sp.bestaetigt_fuer(a.revision, "auswahl")
        if best is not None and set(namen) <= set(best.get("ordner", [])) and loesch <= best["bytes_max"]:
            return None
        return {"revision": a.revision, "bytes": loesch, "anzahl": len(namen), "grund": "auswahl"}, namen

    async def _schreibe_filter(self, sp: AuswahlSpeicher, plan: Plan) -> bool:
        """``var/auswahl.filter`` neu schreiben (vor **jedem** rsync, 5.3 Schritt 3): alle Regeln in fester Reihenfolge.

        Gibt zurück, ob MPD Auskunft über die spielende Datei gab (CB-1): Ohne Auskunft fehlt die Ausnahme im Filter, und der rsync-Lauf darf nicht löschen."""
        ausnahmen, auskunft = await self._spielende_auskunft()
        text = baue_filter(AUSSCHLUESSE, NIE_AUF_DIE_BOX, ausnahmen, plan.umfang, plan.kopie_aktiv)
        await asyncio.to_thread(schreibe_filter, sp.filter_pfad, text)
        return auskunft

    async def _netto_noetig(self, dateien: Sequence[tuple[str, int]], brutto: int) -> int:
        """S3-B6: ``rechne_netto``; fehlt die Dateiliste (Ausgabe ohne Größen), gilt vorsichtig die Bruttosumme."""
        if not dateien:
            return brutto
        return await asyncio.to_thread(rechne_netto, self.medien, dateien)

    async def _trockenlauf(self, sp: AuswahlSpeicher, plan: Plan, *, loeschen: bool) -> tuple[list[str], int, int]:
        """``(Pfade der Dateien, die rsync löschen würde, Bytes, die die Übertragung braucht (netto, S3-B6), Bruttosumme der Dateien)``;
        derselbe Filter wie der echte Lauf."""
        await self._schreibe_filter(sp, plan)
        opt = ["-i", "-8", TROCKEN_FORMAT, "--stats", "--dry-run"] + (["--delete"] if loeschen else [])
        code, aus, fehl = await self._rsync_lauf(self.befehl(opt, filter_datei=sp.filter_pfad), lies=True)
        self._pruefe_abbruch()
        if code not in (0, _VANISHED):
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        aus, dateien, brutto = lies_trockenlauf(aus)
        loeschen_pfade: list[str] = []
        for zeile in aus:
            m = _LOESCHEN.match(zeile)
            if m and not m.group(1).rstrip().endswith("/"):
                loeschen_pfade.append(m.group(1).rstrip("\n"))
        return loeschen_pfade, await self._netto_noetig(dateien, brutto), brutto

    @staticmethod
    def _dateien_im_umfang(plan: Plan, lokal: dict[str, dict[str, int]]) -> int:
        """Dateien in den eingeschlossenen Ordnern (Nenner des rsync-Schutzes, GB-18)."""
        n = 0
        for o, z in plan.umfang.items():
            dat = lokal.get(o, {})
            if z.ganz:
                n += len(dat)
            else:
                n += sum(1 for r in dat if r == "serie.json" or any(r == f or r.startswith(f + "/") for f in z.folgen)
                         or any(r.startswith(kp.kopie_pfad(f) + "/") for f in z.kopien))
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
        # Schneller Start (5.4, P20): ``r`` und ``k`` gelten je Folge; die festen Ziele schützen sie **nicht** (sonst bliebe das Original im Ordner des aufliegenden
        # Tobies für immer liegen). Es schützt nur der Vergleich mit den Pfaden von MPD unten.
        if u.art not in ("r", "k") and u.ordner in self._feste_ziel_ordner():  # W1 (5.4): das Ziel eines liegenden Tobies und das offene Ziel bleiben stehen (jedes Mal neu gelesen)
            logge("sync", "INFO", "aufraeumen", "geschuetzt", daten={"ordner": u.name, "grund": "ziel"})
            return False
        try:
            pfade = await self._mpd_pfade()
        except Exception as fehler:  # noqa: BLE001 - ohne Auskunft von MPD wird nicht gelöscht (fail closed)
            logge("sync", "WARNING", "aufraeumen", "mpd_ohne_auskunft", daten={"ordner": ascii(u.name), "detail": repr(fehler)})
            return False
        if pfade is not None and any(p == u.name or p.startswith(u.name + "/") for p in pfade):
            logge("sync", "INFO", "aufraeumen", "geschuetzt", daten={"ordner": u.name})
            return False
        if not self._revision_gilt(sp, revision):
            raise _NeueRevision
        ok = await asyncio.to_thread(self._entferne, u)
        if ok and u.art == "r" and u.folge is not None:
            await asyncio.to_thread(self._teilfolge_weg, u.ordner, u.folge)  # Start mit Polster 6.3: der Eintrag in ``var/teilfolgen.json`` fällt mit dem Original weg
        if ok:
            self._geloescht += 1
            wall, zeit_ok = self._zeit()
            if zeit_ok and u.art != "r":  # ``r`` kommt nicht ins 24-Stunden-Protokoll (P28): der Inhalt bleibt als Kopie erhalten
                # AW3-Annahme: Auch bestätigte Löschungen stehen im 24-Stunden-Protokoll (sie zählen für den nächsten Lauf mit).
                sp.protokolliere_loeschen(u.bytes, wall)
                try:  # CB-10: sofort sichern, damit ein harter Ausfall (Strom) die schon gelöschten Bytes nicht vergisst
                    await asyncio.to_thread(sp.speichern)
                except Exception as fehler:  # noqa: BLE001
                    logge("sync", "WARNING", "auswahl", "speichern_fehler", daten={"detail": repr(fehler)})
            logge("sync", "INFO", "aufraeumen", "geloescht", daten={"ordner": u.name, "bytes": u.bytes, "art": u.art})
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
        if u.art == "k":  # Schneller Start: ein leerer ``.box/`` bleibt nicht liegen
            with contextlib.suppress(OSError):
                (self.medien / u.ordner / kp.KOPIE_ORDNER).rmdir()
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
        self._kopien_lokal = await asyncio.to_thread(kp.lies_kopien_lokal, self.medien, lokal)  # Schneller Start: „vollständig“ prüft die lokale ``stuecke.json`` (P38)
        frei, _gesamt = self._platz()
        plan = rechne_plan(
            a, quelle, lokal, frei, reserve, fest,
            kopien_lokal=self._kopien_lokal, ohne_seit=sp.ohne_kopie_seit(), wall=wall if zeit_ok else None,
        )
        if sp.fuehre_ohne_kopie_nach(plan.kopie_wartet, wall, zeit_ok):  # 5.4 (P21, P39): seit wann steht die Folge nicht mehr in ``kopien``?
            await asyncio.to_thread(sp.speichern)
        # B6 (02.12.): Ein abgewählter Ordner, den MPD gerade braucht, bleibt stehen; die Zeile sagt warum (eine je Ordner und Lauf)
        if not a.gekuerzt:
            in_auswahl = {e.ordner for e in a.eintraege} | set(a.geschuetzt) | plan.geschuetzt_ordner
            for o in sorted(fest_gruende):
                if o in lokal and o not in in_auswahl:
                    logge("sync", "INFO", "aufraeumen", "behalten", daten={"ordner": o, "grund": fest_gruende[o]})
        if not mpd_ok:
            # AW3-Annahme: Ohne Auskunft von MPD (``currentsong``/``playlistinfo`` scheitert) löscht der Lauf nichts (fail closed); geholt wird weiter
            plan.loeschliste = []
        sp.merke_stand(stand_aus_plan(plan, a))
        await asyncio.to_thread(self._teilfolgen_hauptteil, plan, quelle, lokal)  # W1 (5.3, R2-4): Soll-Tracks der Ordner-Folgen im Plan mit fehlenden Tracks
        await asyncio.to_thread(self._raeume_teildateien, plan.dateinamen, wall, zeit_ok)

        # 3. Auswahl-Löschgrenze (5.4)
        gesehen = sp.bestaetigt_fuer(a.revision, "auswahl")  # CB-7: genau die Bestätigung, die ``_pruefe_grenzen`` sieht
        warten = self._pruefe_grenzen(sp, plan, lokal, wall, zeit_ok)
        if warten is not None:
            return await self._lauf_wartet(sp, a, plan, quelle, lokal, fest, reserve, warten[0], warten[1], gesehen)

        # 4. Trockenlauf mit denselben Filtern wie der echte Lauf; rsync-Schutz (Dateien, GB-18)
        # CB-1: Ohne Auskunft von MPD löscht der Holen-Lauf nicht (Schritt 7); darum zählt der Trockenlauf auch nichts, was der rsync-Schutz bemängeln könnte.
        geplant, bytes_noetig, brutto = await self._trockenlauf(sp, plan, loeschen=mpd_ok)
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
            raise _Abbruch("kein_platz", f"{bytes_noetig} Bytes nötig (brutto {brutto}), frei {frei}, geplantes Löschen {geplantes_loeschen}")
        if bytes_noetig > grenze:
            logge("sync", "INFO", "platz", "knapp_in_toleranz", daten={"noetig": bytes_noetig, "brutto": brutto, "frei": frei, "loeschen": geplantes_loeschen})

        # 6. Vorab-Löschen, nur wenn nötig (F5): Abgewähltes zuerst, dann Weggelassenes
        # AW3-Annahme: Die strenge Prüfung nach dem Vorab-Löschen gilt nur, wenn etwas zu holen ist (``bytes_noetig > 0``); sonst würde eine volle Karte das
        # Aufräumen verhindern, das sie leeren soll.
        self._schliesse_ziel_abbruch()  # ab hier (Vorab-Löschen, Aufräumen) kein Abbruch für ein Ziel; das Holen öffnet es selbst wieder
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
                if u.art in ("a", "r", "k") and u.name not in erledigt:  # ``r`` und ``k`` am Ende wie ``a`` (5.4)
                    await self._loesche_einheit(sp, u, a.revision)
        except _NeueRevision:
            veraltet = True
            logge("sync", "INFO", "auswahl", "neue_revision_im_lauf", daten={"revision": a.revision})

        # 9. Neu einlesen, Stand schreiben (bei einer neueren Revision: Stand und Sperre gehören ihr, ``app`` rechnet danach neu)
        if self._einlesen is not None and (not veraltet or self._geloescht or neu):
            try:
                await self._einlesen_gelaufen()
            except Exception as fehler:  # noqa: BLE001
                logge("sync", "WARNING", "mpd_einlesen", "fehler", daten={"detail": repr(fehler)})
        if not veraltet and plan.kopie_aktiv:
            # CB-4: Kopien, die dieser Lauf erst fertig geholt hat, ersetzen jetzt ihr Original (5.4 ``r``): erst wenn die Bibliothek die Kopie als Fassung kennt
            try:
                await self._ersetze_originale(sp, a, quelle, fest, reserve, erledigt)
            except _NeueRevision:
                veraltet = True
                logge("sync", "INFO", "auswahl", "neue_revision_im_lauf", daten={"revision": a.revision})
        if not veraltet:
            await asyncio.to_thread(sp.setze_fertig, a.revision, stand_aus_plan(plan, a))
        return neu, self._geloescht, plan.weggelassen_anzahl

    async def _ersetze_originale(self, sp: AuswahlSpeicher, a, quelle, fest: set[str], reserve: int, erledigt: set[str]) -> None:
        """Der ``r``-Durchgang nach dem Holen (5.4, CB-4): neu lesen und rechnen (nur ``r``, vollständige und mit der Quelle gleiche Kopien), vorher die Bibliothek neu laden
        lassen (``bibliothek_laden``), damit eine Sitzung, die jetzt auflegt, schon die Kopie spielt und nicht das Original, das gleich verschwindet."""
        lokal2 = await asyncio.to_thread(scanne_lokal, self.medien)
        self._kopien_lokal = await asyncio.to_thread(kp.lies_kopien_lokal, self.medien, lokal2)
        frei2, _g = self._platz()
        nach = rechne_plan(a, quelle, lokal2, frei2, reserve, fest, kopien_lokal=self._kopien_lokal)
        rs = [u for u in nach.loeschliste if u.art == "r" and u.name not in erledigt]
        if not rs:
            return
        if self._bibliothek_laden is not None:
            try:
                if await self._bibliothek_laden() is False:
                    logge("sync", "INFO", "auswahl", "r_naechster_lauf", daten={"grund": "bibliothek_laedt"})
                    return  # die Bibliothek wird gerade von anderer Stelle geladen: ``r`` kommt im nächsten Lauf
            except Exception as fehler:  # noqa: BLE001
                logge("sync", "WARNING", "bibliothek", "laden_vor_r_fehler", daten={"detail": repr(fehler)})
        vorher = self._geloescht
        for u in rs:
            if self._revision_gilt(sp, a.revision):
                await self._loesche_einheit(sp, u, a.revision)
        if self._geloescht != vorher and self._einlesen is not None:
            try:
                await self._einlesen_gelaufen()
            except Exception as fehler:  # noqa: BLE001
                logge("sync", "WARNING", "mpd_einlesen", "fehler", daten={"detail": repr(fehler)})

    async def _lauf_wartet(
        self, sp: AuswahlSpeicher, a, plan: Plan, quelle, lokal, fest: set[str], reserve: int, wartet: dict, namen: list[str],
        gesehen: dict | None,
    ) -> tuple[int, int, int]:
        """Warten auf die Bestätigung (O5 neu, 5.4): nichts löschen, aber die Ziele der Stufe ``tobie`` holen, die **ohne Löschen**
        passen (Kapazität nur ``frei``). ``wartet`` steht im Speicher, **bevor** ``SyncFertig`` hinausgeht (der Statussammler liest es dort)."""
        # CB-7: ``gesehen`` ist die Bestätigung, die die Prüfung dieses Laufs vorfand. Kam inzwischen eine andere an, wird sie nicht überschrieben:
        # Der Lauf wartet nicht, ``app`` startet danach den bestätigten Lauf (``_nachlauf``).
        if not await asyncio.to_thread(sp.setze_wartet, a.revision, wartet, namen, stand_aus_plan(plan, a), gesehen):
            logge("sync", "INFO", "auswahl", "bestaetigung_inzwischen_da", daten={"revision": a.revision, "grund": wartet["grund"]})
            return 0, self._geloescht, plan.weggelassen_anzahl
        logge("sync", "WARNING", "auswahl", "wartet_auf_bestaetigung", daten={k: wartet[k] for k in ("revision", "bytes", "anzahl", "grund")})
        frei, _gesamt = self._platz()
        teil = rechne_plan(a, quelle, lokal, frei, reserve, fest, nur_ohne_loeschen=True, kopien_lokal=self._kopien_lokal)
        neu = 0
        if teil.genommen:
            _, bytes_noetig, brutto = await self._trockenlauf(sp, teil, loeschen=False)
            frei, _gesamt = self._platz()
            if bytes_noetig and frei < bytes_noetig + reserve:
                logge("sync", "INFO", "auswahl", "wartet_nichts_geholt", daten={"noetig": bytes_noetig, "brutto": brutto, "frei": frei})
            else:
                await self._schreibe_filter(sp, teil)
                # AW3-Annahme: Der Lauf beim Warten hat **kein** ``--delete`` (die Box „löscht nichts“, O5): Auch Überzähliges in den geholten Ordnern bleibt liegen.
                optionen = ["-i", "--info=progress2", "--no-inc-recursive", f"--partial-dir={self.partial_dir}", f"--temp-dir={self.temp_dir}"]
                self._bytes_geplant = bytes_noetig  # B10
                self._holen_naechste = a.revision  # B9
                neu = await self._rsync_holen(self.befehl(optionen, filter_datei=sp.filter_pfad))
        self._schliesse_ziel_abbruch()  # das Einlesen wird nie unterbrochen
        if self._einlesen is not None and neu:
            try:
                await self._einlesen_gelaufen()
            except Exception as fehler:  # noqa: BLE001
                logge("sync", "WARNING", "mpd_einlesen", "fehler", daten={"detail": repr(fehler)})
        return neu, self._geloescht, plan.weggelassen_anzahl

    # --- Ziel-Phase (W1, ``spielen-waehrend-sync.md`` 5.1 bis 5.5) ------------------------------------

    async def _ziel_phase(self, ziel: ev.Ziel) -> int:
        """Die Ziel-Phase vor Schritt 1. Gibt die Zahl der übertragenen Dateien zurück und meldet ihr ``ende`` (``bei_ziel_ende``) **genau einmal**:
        hier bei fertig und bei den weichen Enden (``nicht_auf_nas``, ``kein_platz``, ``nicht_in_auswahl``), bei einem Abbruch oder Fehler in ``_lauf_ende_pflege``."""
        sp = self._auswahl
        self._ziel_neu = 0
        self._ziel_gemeldet = set()
        self._ziel_ende_offen = True
        if not ziel.ordner or sp is None or sp.auswahl is None:
            # Ohne Ordner oder ohne Auswahl gibt es keine Ziel-Phase (das Spiegeln holt ohnehin alles): der Lauf bleibt wie heute, ``app`` erfährt es.
            logge("sync", "INFO", "ziel", "keine_ziel_phase", daten={"ordner": bool(ziel.ordner), "auswahl": bool(sp is not None and sp.auswahl is not None)})
            self._phase = "haupt"
            await self._melde_ziel_ende("nicht_in_auswahl")
            return 0
        self._phase = "ziel"
        await self._melde_phase()
        logge("sync", "INFO", "ziel", "start", daten={"serie": ziel.serie_id, "folge": ziel.folge if ziel.folge else None,
                                                     "lesezeichen_folge": ziel.lesezeichen_folge if ziel.lesezeichen_folge else None,
                                                     "lesezeichen_track": ziel.lesezeichen_track})
        grund = await self._ziel_ablauf(ziel, sp.auswahl)
        self._pruefe_abbruch()  # ein ``ziel`` oder anderer Abbruch, der bis hierher kam, gilt noch für diese Ziel-Phase
        self._phase = "haupt"  # keine Ziel-Phase mehr (``bei_phase("haupt")`` kommt erst, wenn der Hauptteil wirklich beginnt)
        await self._melde_ziel_ende(grund)
        return self._ziel_neu

    async def _schreibe_ziel_filter(self, includes: Sequence[str], ausnahmen: Sequence[str] = (), vor: Sequence[str] = ()) -> None:
        """``var/ziel.filter`` (Rechte 600, atomar): Regeln (1) bis (3) wie ``auswahl.filter``, dann nur die Includes des Schritts, dann ``- *`` (5.2)."""
        zeilen = [f"- {x}" for x in (*ausnahmen, *AUSSCHLUESSE, *NIE_AUF_DIE_BOX)] + list(vor) + list(includes) + ["- *"]
        await asyncio.to_thread(schreibe_filter, self._ziel_filter_pfad, "\n".join(zeilen) + "\n")

    async def _ziel_ablauf(self, ziel: ev.Ziel, a) -> str | None:  # noqa: C901 - ein Ablauf, Schritt für Schritt wie im Design
        """Z0, Z1, dann die Schritte. ``None``: fertig; sonst der Grund eines weichen Endes. Harte Fehler (Netz, Anmeldung, rsync) sind ``_Abbruch``."""
        o = ziel.ordner
        assert o
        z = fasse_zusammen(e for e in a.eintraege if e.ordner == o).get(o)
        if z is None or (ziel.folge is not None and not (z.ganz or ziel.folge in z.folgen)):
            return "nicht_in_auswahl"  # Umfang der Auswahl: ein Folgen-Eintrag holt nie die ganze Serie

        def folge_ok(f: str) -> bool:
            return (ziel.folge is None or f == ziel.folge) and (z.ganz or f in z.folgen)

        reserve = self.konfig.reserve_mb * 1024 * 1024
        po = _pat(o)
        oi = [f"+ /{po}/"]

        # Schneller Start (5.5): Folgen mit Kopie holen ihren Start ohne Z0 (Aufruf 1 und 2); ``aktiv``: die Folgen mit gültiger lokaler ``stuecke.json`` (P23, P37)
        aktiv: dict[str, kp.Stuecke] = {}
        kopien_f = sorted(f for f in z.kopien if folge_ok(f))
        if kopien_f:
            r, aktiv = await self._ziel_kopie_start(ziel, o, kopien_f, folge_ok, reserve)
            if r is not None:
                return r
        # alter Ablauf: nie ``.box/``; das Original einer aktiven Folge nur über ihre Kopie (gemeinsame Regeln, P3). Z0 listet keine Kopie-Dateien.
        kopie_z = kopie_regeln(o, aktiv)
        kopie_z0 = [x for x in kopie_z if x.startswith("- ")]

        # Z0: Liste des Ziel-Ordners (Namen und Größen). Regel (1), die spielende Datei, gehört nicht in die Liste (sonst fehlte sie in der Soll-Liste).
        await self._schreibe_ziel_filter(oi + [f"+ /{po}/***"], vor=kopie_z0)
        code, aus, fehl = await self._rsync_lauf(self.befehl(["--list-only", "-r", "-8"], filter_datei=self._ziel_filter_pfad), lies=True)
        self._pruefe_abbruch()
        if code != 0:
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        qd = parse_list_only(aus).ordner_dateien(o)
        if not qd:
            return "nicht_auf_nas"
        datei_folgen, ordner_folgen = zerlege_folgen(qd)
        quelle_folgen = set(datei_folgen) | set(ordner_folgen) | set(aktiv)  # das Original einer aktiven Folge steht nicht in der Liste
        lokal = await asyncio.to_thread(self._scanne_ordner, o)
        self._ziel_gemeldet.update(f"{o}/{r}" for r in qd if r in lokal)  # was schon da war, kennt die Bibliothek
        self._ziel_gemeldet.update(  # CB-5: nur Stücke in der Größe aus ``stuecke.json`` (eine alte Fassung gleichen Namens zählt nicht)
            f"{o}/{kp.kopie_pfad(f, x.datei)}" for f, st in aktiv.items() for x in st.stuecke if lokal.get(kp.kopie_pfad(f, x.datei)) == x.bytes
        )

        def dateien_von(f: str) -> list[tuple[str, int]]:
            if f in aktiv:
                return [(f"{o}/{kp.kopie_pfad(f, x.datei)}", x.bytes) for x in aktiv[f].stuecke]
            if f in datei_folgen:
                return [(f"{o}/{f}", datei_folgen[f])]
            return [(f"{o}/{f}/{n}", b) for n, b in ordner_folgen.get(f, [])]

        def inc_folge(f: str) -> list[str]:
            if f in aktiv:
                return [f"+ /{po}/{kp.KOPIE_ORDNER}/", f"+ /{po}/{kp.KOPIE_ORDNER}/{_pat(f)}/***"]
            if f in datei_folgen:
                return [f"+ /{po}/{_pat(f, True)}"]
            return [f"+ /{po}/{_pat(f)}/", f"+ /{po}/{_pat(f)}/***"]

        # Z1: ``serie.json`` holen, wenn sie fehlt oder auf der Quelle anders ist (Größe und Zeit); daraus die Reihenfolge ``soll``
        if "serie.json" in qd:
            zeit = None
            for zeile in aus:
                m = _LISTE_ZEILE.match(zeile)
                if m and entschluessele_name(m.group(5)) == f"{o}/serie.json":
                    zeit = f"{m.group(3)} {m.group(4)}"
                    break
            # immer holen lassen: rsync entscheidet (Größe und Zeit); eine gleich große, aber geänderte Datei gilt sonst als aktuell
            r = await self._ziel_schritt(ziel, _Schritt("serie.json", oi + [f"+ /{po}/serie.json"], [(f"{o}/serie.json", qd["serie.json"])], immer=True), reserve)
            if r is not None:
                return r
        sj = await asyncio.to_thread(self._lies_serie_json_lokal, o)
        if sj is not None:
            soll = list(dict.fromkeys(sj.folgen))
        else:  # ohne ``serie.json`` gilt wie in der Bibliothek die natürliche Sortierung
            soll = sortiere_natuerlich(list(quelle_folgen))
        soll = [f for f in soll if f in quelle_folgen and folge_ok(f)]

        # Soll-Tracks der Folgen des Ziels, von denen noch etwas fehlt (nach Z0 und vor dem ersten Track)
        ziel_folgen = {ziel.folge} if ziel.folge is not None else set(soll)
        neu_tf = {
            f"{o}/{f}": [n for n, _ in tracks]
            for f, tracks in ordner_folgen.items()
            if f in ziel_folgen and any(f"{f}/{n}" not in lokal for n, _ in tracks)
        }
        def ersetze(d: dict[str, list[str]]) -> Iterable[str]:
            for k in [k for k in d if k.startswith(o + "/") and folge_ok(k.rpartition("/")[2])]:
                del d[k]  # jede Liste ersetzt die Einträge ihrer Folgen ganz
            d.update(neu_tf)
            return neu_tf

        await asyncio.to_thread(self._teilfolgen_pflegen, ersetze)
        self._pruefe_abbruch()

        # Start-Folge (5.2)
        if ziel.folge is not None:
            start = ziel.folge if ziel.folge in quelle_folgen else None
        else:
            lf = ziel.lesezeichen_folge
            start = lf if lf in soll else (soll[0] if soll else None)  # Lesezeichen-Folge nicht in der Liste: erste Folge (K3: die Rückfall-Serie spielt die Sitzung)
        if start is None:
            return "nicht_auf_nas"
        if ziel.folge is not None:
            s = ziel.lesezeichen_track if ziel.lesezeichen_folge in (None, ziel.folge) else 0
        else:
            s = ziel.lesezeichen_track if start == ziel.lesezeichen_folge else 0

        schritte: list[_Schritt] = []
        if start in aktiv:
            pass  # der Start einer Kopie-Folge ist schon geholt (``_ziel_kopie_start``)
        elif start in datei_folgen:
            schritte.append(_Schritt(f"folge {start}", oi + inc_folge(start), dateien_von(start)))
        else:
            tracks = ordner_folgen[start]
            if not 0 <= s < len(tracks):
                s = 0
            pf = f"+ /{po}/{_pat(start)}/"
            for i in range(s, min(s + ZIEL_TRACKS_EINZELN, len(tracks))):
                n, b = tracks[i]
                schritte.append(_Schritt(f"track {start}/{n}", oi + [pf, f"+ /{po}/{_pat(start)}/{_pat(n, True)}"], [(f"{o}/{start}/{n}", b)]))
            rest = tracks[s + ZIEL_TRACKS_EINZELN:]
            if rest:
                schritte.append(_Schritt(
                    f"rest {start}", oi + [pf] + [f"+ /{po}/{_pat(start)}/{_pat(n, True)}" for n, _ in rest], [(f"{o}/{start}/{n}", b) for n, b in rest]))
        if ziel.folge is None:
            gewaehlt = 0
            for f in soll[soll.index(start) + 1:]:
                if gewaehlt >= ZIEL_FOLGEN_EINZELN:
                    break
                d = dateien_von(f)
                if not (await asyncio.to_thread(self._pruefe_dateien, d))[1]:  # nur fehlende Folgen
                    schritte.append(_Schritt(f"folge {f}", oi + inc_folge(f), d))
                    gewaehlt += 1
        # der ganze Rest des Ziels: übrige Folgen und Tracks vor dem Lesezeichen (läuft immer: er holt auch, was die Soll-Dateien nicht kennen)
        if ziel.folge is not None:
            inc = oi + [f"+ /{po}/serie.json"] + inc_folge(start)
            dat = dateien_von(start)
        elif z.ganz:
            inc = oi + [f"+ /{po}/***"]
            dat = [d for f in soll for d in dateien_von(f)]
        else:
            inc = oi + [f"+ /{po}/serie.json"] + [x for f in soll for x in inc_folge(f)]
            dat = [d for f in soll for d in dateien_von(f)]
        schritte.append(_Schritt("rest", inc, dat, immer=True, vor=kopie_z))

        for sch in schritte:
            self._pruefe_abbruch()
            r = await self._ziel_schritt(ziel, sch, reserve)
            if r is not None:
                return r
        return None

    def _lies_aktive_kopien(self, ordner: str, folgen: Sequence[str]) -> dict[str, kp.Stuecke]:
        """Die Folgen mit gültiger lokaler ``stuecke.json`` (Ziel-Phase: „aktiv“ ist, was nach Aufruf 1 lokal vorliegt). Blockierend."""
        aus: dict[str, kp.Stuecke] = {}
        for f in folgen:
            st = kp.lies_stuecke(self.medien / ordner / kp.stuecke_pfad(f))
            if st is not None:
                aus[f] = st
        return aus

    async def _ziel_kopie_start(
        self, ziel: ev.Ziel, o: str, kopien_f: Sequence[str], folge_ok: Callable[[str], bool], reserve: int,
    ) -> tuple[str | None, dict[str, kp.Stuecke]]:
        """Der Start einer Folge mit Box-Kopie ohne Z0 (``schneller-start.md`` 5.5, P22, P23, P37).

        Fall A (Folgen-Tobie ohne Lesezeichen): **ein** Aufruf holt ``serie.json``, ``stuecke.json`` und Stück 1. Fall B: Aufruf 1 holt ``serie.json`` und die ``stuecke.json``
        aller ``kopien``-Folgen; Aufruf 2 holt Stück k und k+1 (k aus der gespeicherten Position im Original, 5.6; bei einer Ordner-Kopie aus ``quell_track`` und ``quell_start_s``, Start mit Polster 6.4). Danach die nächsten Stücke einzeln, dann der Rest der Start-Folge.
        Rückgabe ``(Grund eines weichen Endes oder None, aktive Kopien)``. Liegt danach keine gültige ``stuecke.json`` der Start-Folge vor (P37), kehrt sie ohne Start
        zurück: der alte Ablauf holt dann das Original."""
        po = _pat(o)
        oi = [f"+ /{po}/"]
        box = f"+ /{po}/{kp.KOPIE_ORDNER}/"
        fall_a = ziel.folge is not None and (ziel.lesezeichen_folge not in (None, ziel.folge) or ziel.lesezeichen_position_s is None)
        inc = oi + [f"+ /{po}/serie.json", box]
        for f in kopien_f:
            pf = f"+ /{po}/{kp.KOPIE_ORDNER}/{_pat(f)}/"
            inc += [pf, f"{pf}{kp.STUECKE_NAME}"]
            if fall_a and f == ziel.folge:
                inc += [f"{pf}{_pat(n, True)}" for n in kp.ERSTES_STUECK_NAMEN]
        r = await self._ziel_schritt(ziel, _Schritt("kopie aufruf 1", inc, [], immer=True), reserve)
        if r is not None:
            return r, {}
        aktiv = await asyncio.to_thread(self._lies_aktive_kopien, o, kopien_f)
        # Start-Folge wie im alten Ablauf: die Folge des Tobies, sonst die Lesezeichen-Folge, sonst die erste der Reihenfolge
        if ziel.folge is not None:
            start = ziel.folge
        else:
            sj = await asyncio.to_thread(self._lies_serie_json_lokal, o)
            if sj is None:
                return None, aktiv
            soll = [f for f in dict.fromkeys(sj.folgen) if folge_ok(f)]
            lf = ziel.lesezeichen_folge
            start = lf if lf in soll else (soll[0] if soll else None)
        if start is None or start not in aktiv:
            return None, aktiv  # P37: Rückfall auf das Original im alten Ablauf
        st = aktiv[start]
        k = 0
        if not fall_a and start == ziel.lesezeichen_folge and ziel.lesezeichen_position_s is not None:
            k, _pos = st.start_stueck(ziel.lesezeichen_track, ziel.lesezeichen_position_s)  # ``Ziel`` trägt Original-Koordinaten (T3); bei ``tracks`` rechnet es über ``quell_track`` und ``quell_start_s``

        def stueck(i: int) -> tuple[str, int]:
            return f"{o}/{kp.kopie_pfad(start, st.stuecke[i].datei)}", st.stuecke[i].bytes

        def inc_stuecke(idx: Sequence[int]) -> list[str]:
            pf = f"+ /{po}/{kp.KOPIE_ORDNER}/{_pat(start)}/"
            return oi + [box, pf] + [f"{pf}{_pat(st.stuecke[i].datei, True)}" for i in idx]

        n = len(st.stuecke)
        if fall_a:
            # Stück 1 liegt nach Aufruf 1 da (``stuecke.json`` ist jetzt gültig): sofort melden, der Start wartet nicht auf einen zweiten Aufruf
            await self._ziel_dateien_pruefen(ziel, [stueck(0)])
            gruppen = [[]]
            fertig = 1
        else:
            gruppen = [[i for i in (k, k + 1) if i < n]]
            fertig = k + 2
        schritte = [_Schritt(f"stuecke {start}/{g[0]}", inc_stuecke(g), [stueck(i) for i in g]) for g in gruppen if g]
        for i in range(fertig, min(max(fertig, k + ZIEL_TRACKS_EINZELN), n)):
            schritte.append(_Schritt(f"stueck {start}/{i}", inc_stuecke([i]), [stueck(i)]))
        rest = list(range(max(fertig, k + ZIEL_TRACKS_EINZELN), n))  # die Stücke vor k holt der letzte Schritt des alten Ablaufs
        if rest:
            schritte.append(_Schritt(f"rest {start}", inc_stuecke(rest), [stueck(i) for i in rest]))
        for sch in schritte:
            self._pruefe_abbruch()
            r = await self._ziel_schritt(ziel, sch, reserve)
            if r is not None:
                return r, aktiv
        return None, aktiv

    async def _ziel_schritt(self, ziel: ev.Ziel, sch: _Schritt, reserve: int) -> str | None:
        """Ein Ziel-Schritt: Platz prüfen, Filter schreiben, rsync ohne ``--delete``, dabei alle 2 s „Datei da“ melden. ``None`` oder ``"kein_platz"``."""
        fehlt, alle_gleich = await asyncio.to_thread(self._pruefe_dateien, sch.dateien)
        if alle_gleich and not sch.immer:
            return None
        frei, _gesamt = self._platz()
        if fehlt and frei < fehlt + reserve:
            logge("sync", "INFO", "ziel", "kein_platz", daten={"schritt": sch.name, "noetig": fehlt, "frei": frei})
            return "kein_platz"
        ausnahmen, _auskunft = await self._spielende_auskunft()  # Regel (1): die spielende Datei wird nie ersetzt (ohne Auskunft gilt nur: nichts wird gelöscht)
        await self._schreibe_ziel_filter(sch.includes, ausnahmen, sch.vor)
        optionen = ["-i", f"--partial-dir={self.partial_dir}", f"--temp-dir={self.temp_dir}"]  # kein ``--delete``, kein ``--delay-updates``
        cmd = self.befehl(optionen, filter_datei=self._ziel_filter_pfad)
        beobachter = asyncio.get_running_loop().create_task(self._ziel_beobachter(ziel, sch.dateien), name="tobibox-sync-ziel-beobachter")
        try:
            self._ziel_neu += await self._ziel_rsync(cmd)
        finally:
            beobachter.cancel()
            # nur auf das Ende des Beobachters warten; ein Abbruch der eigenen Aufgabe wird weitergereicht
            await asyncio.wait({beobachter})
            with contextlib.suppress(Exception):
                await self._ziel_dateien_pruefen(ziel, sch.dateien)  # was in den letzten Sekunden fertig wurde, auch nach einem Abbruch
        try:
            await asyncio.to_thread(self._teilfolgen_pflegen, None)  # Ende des Schritts: vollständige Folgen und verschwundene Serien fallen weg
        except Exception as fehler:  # noqa: BLE001
            logge("sync", "WARNING", "teilfolgen", "pflege_fehler", daten={"detail": repr(fehler)})
        return None

    async def _ziel_rsync(self, cmd: list[str]) -> int:
        """Der rsync-Lauf eines Ziel-Schritts: zählt übertragene Dateien. Kein ``SyncFortschritt`` (die Ziel-Phase hat kein ``prozent``) und keine Revision (B9 trifft sie nicht)."""
        neu = 0

        async def zeile(z: str) -> None:
            nonlocal neu
            m = _ITEM.match(z)
            if m and m.group(1) == ">" and m.group(2) == "f":
                neu += 1
                self._merke_geholt(z, m)

        code, _, fehl = await self._rsync_lauf(cmd, je_zeile=zeile)
        self._pruefe_abbruch()
        if code not in (0, _VANISHED):
            raise _Abbruch(self._grund_aus_code(code, fehl), fehl[-300:])
        return neu

    async def _ziel_beobachter(self, ziel: ev.Ziel, dateien: Sequence[tuple[str, int]]) -> None:
        while True:
            await asyncio.sleep(ZIEL_PRUEFEN_S)
            await self._ziel_dateien_pruefen(ziel, dateien)

    async def _ziel_dateien_pruefen(self, ziel: ev.Ziel, dateien: Sequence[tuple[str, int]]) -> None:
        """„Datei da“: welche Audio-Soll-Dateien des Schritts liegen jetzt im Medienordner (``stat``)? Neue gehen an ``bei_datei_da``.
        Eine Datei am Zielort ist immer ganz (rsync legt sie erst fertig dorthin)."""
        offen = [rel for rel, _b in dateien if rel not in self._ziel_gemeldet and ist_audio(rel.rsplit("/", 1)[-1])]
        if not offen:
            return
        def liegt(rel: str) -> bool:
            if not os.path.isfile(self.medien / rel):
                return False
            teile = rel.split("/")
            if len(teile) == 4 and teile[1] == kp.KOPIE_ORDNER:  # P23: ein Stück gilt erst, wenn ``stuecke.json`` lokal gültig ist (rsync sendet ``001.mp3`` vor ihr)
                return kp.lies_stuecke(self.medien / teile[0] / kp.stuecke_pfad(teile[2])) is not None
            return True

        da = await asyncio.to_thread(lambda: [rel for rel in offen if liegt(rel)])
        if da:
            await self._rufe(self.bei_datei_da, ziel, tuple(da))
            self._ziel_gemeldet.update(da)  # erst nach dem Rückruf: bei einem Abbruch mittendrin gelten die Tracks nicht als gemeldet

    def _pruefe_dateien(self, dateien: Sequence[tuple[str, int]]) -> tuple[int, bool]:
        """``(Bytes, die der Schritt braucht, alle Dateien da und gleich groß)``. Blockierend: in einem Thread aufrufen.
        S3-B6: Fehlende Dateien zählen voll, eine vorhandene mit anderer Größe nur mit ihrem Zuwachs (rsync ersetzt sie über eine Temp-Kopie);
        dazu einmal die größte ersetzte Datei (Temp-Kopie neben dem Original)."""
        fehlt = 0
        gleich = True
        groesste = 0
        for rel, b in dateien:
            try:
                groesse = os.stat(self.medien / rel).st_size
            except OSError:
                fehlt += b
                gleich = False
                continue
            if groesse != b:
                gleich = False
                fehlt += max(b - groesse, 0)
                groesste = max(groesste, b)
        return fehlt + groesste, gleich

    def _scanne_ordner(self, ordner: str) -> dict[str, int]:
        """Dateien eines Serien-Ordners (relativer Pfad -> Bytes), ohne Verbindungen. Blockierend."""
        pfad = self.medien / ordner
        aus: dict[str, int] = {}
        if pfad.is_symlink() or not pfad.is_dir():
            return aus
        for wurzel, _, fs in os.walk(pfad, followlinks=False):
            for f in fs:
                p = Path(wurzel) / f
                try:
                    if not p.is_symlink():
                        aus[p.relative_to(pfad).as_posix()] = p.stat().st_size
                except OSError:
                    continue
        return aus

    def _lies_serie_json_lokal(self, ordner: str) -> SerieJson | None:
        try:
            return parse_serie_json(json.loads((self.medien / ordner / "serie.json").read_bytes().decode("utf-8")))
        except (OSError, ValueError):
            return None

    # --- ``var/teilfolgen.json`` (5.3) ------------------------------------------------------------

    def _teilfolgen_pflegen(self, aendere: Callable[[dict[str, list[str]]], Iterable[str] | None] | None) -> None:
        """Die Datei lesen, ``aendere`` anwenden (jede Liste **ersetzt** die Einträge ihrer Folgen ganz), Einträge vollständiger Folgen und verschwundener
        Serien entfernen und nur bei einer Änderung schreiben (atomar nach 1.2, ohne ``.bak``). Blockierend: in einem Thread aufrufen.

        ``aendere`` gibt die Schlüssel zurück, die es gerade gesetzt hat: Deren Serie darf noch nicht auf der Box liegen (die Liste kommt vor dem ersten Schritt),
        sie fallen erst bei der nächsten Pflege weg, wenn die Serie dann fehlt."""
        pfad = self._teilfolgen_pfad
        if aendere is None and not pfad.exists():
            return
        alt = {k: list(v) for k, v in lies_teilfolgen(pfad).items()}
        d = {k: list(v) for k, v in alt.items()}
        frisch = set(aendere(d) or ()) if aendere is not None else set()
        for k in list(d):
            ordner, _, folge = k.rpartition("/")
            if not ordner or not folge or (k not in frisch and not (self.medien / ordner).is_dir()):
                del d[k]  # die Serie ist nicht mehr auf der Box
            elif all((self.medien / ordner / folge / t).is_file() for t in d[k]):
                del d[k]  # alle Tracks sind da
        if d == alt:
            return
        zeilen = ",\n".join(f"    {json.dumps(k, ensure_ascii=False)}: {json.dumps(d[k], ensure_ascii=False)}" for k in sorted(d))
        daten = ('{\n  "schema_version": 1,\n  "folgen": {\n%s\n  }\n}\n' % zeilen if zeilen else '{\n  "schema_version": 1,\n  "folgen": {}\n}\n').encode("utf-8")
        pfad.parent.mkdir(parents=True, exist_ok=True)
        tmp = pfad.with_name(pfad.name + ".tmp")
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
            with os.fdopen(fd, "wb") as f:
                f.write(daten)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, pfad)
        finally:
            with contextlib.suppress(OSError):
                tmp.unlink()

    def _teilfolge_weg(self, ordner: str, folge: str) -> None:
        """Der Eintrag ``<ordner>/<folge>`` fällt aus ``var/teilfolgen.json`` (das Original wurde als ersetztes Original gelöscht). Ein Fehler ist nie tödlich. Blockierend."""
        schluessel = f"{ordner}/{folge}"

        def aendere(d: dict[str, list[str]]) -> Iterable[str]:
            d.pop(schluessel, None)
            return ()

        try:
            self._teilfolgen_pflegen(aendere)
        except Exception as fehler:  # noqa: BLE001
            logge("sync", "WARNING", "teilfolgen", "pflege_fehler", daten={"detail": repr(fehler)})

    def _teilfolgen_hauptteil(self, plan: Plan, quelle, lokal: dict[str, dict[str, int]]) -> None:
        """Nach der Quellen-Liste des Hauptteils (R2-4): für alle Ordner-Folgen im Plan mit fehlenden Tracks die Soll-Liste schreiben. Blockierend."""
        neu: dict[str, list[str]] = {}
        schluessel: set[str] = set()
        praefixe: list[str] = []
        for o, z in plan.umfang.items():
            qd = quelle.ordner_dateien(o)
            if qd is None:
                continue
            lok = lokal.get(o, {})
            _, ordner_folgen = zerlege_folgen(qd)
            if z.ganz:
                praefixe.append(o + "/")
            else:
                schluessel.update(f"{o}/{f}" for f in z.folgen)
            aktiv = plan.kopie_aktiv.get(o, frozenset())
            for f, tracks in ordner_folgen.items():
                if not z.ganz and f not in z.folgen:
                    continue
                if f in aktiv and not any(f"{f}/{n}" in lok for n, _b in tracks):
                    continue  # Start mit Polster 6.3: ``var/teilfolgen.json`` gilt nur für die Original-Fassung; ohne ein lokales Stück des Originals hat die Folge keine Soll-Liste. Ein halbes Original behält sie, bis ``r`` es löscht
                if any(f"{f}/{n}" not in lok for n, _b in tracks):
                    neu[f"{o}/{f}"] = [n for n, _b in tracks]

        def aendere(d: dict[str, list[str]]) -> Iterable[str]:
            for k in [k for k in d if k in schluessel or any(k.startswith(p) for p in praefixe)]:
                del d[k]
            d.update(neu)
            return neu

        self._teilfolgen_pflegen(aendere)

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
        if self._abbruch_grund is not None:  # die Anforderung kam, während rsync startete: ``_abbrechen_anfordern`` fand noch keinen Prozess
            with contextlib.suppress(ProcessLookupError):
                p.send_signal(signal.SIGTERM)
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
