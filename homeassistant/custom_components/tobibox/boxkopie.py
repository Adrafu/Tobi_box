"""Box-Kopien für lange Einzeldateien und Ordner-Folgen (Schneller Start, S2, und Start mit Polster, P2; ``docs/designs/schneller-start.md`` 3 bis 5.1 und 8,
``docs/designs/start-polster.md`` 6; Vertrag W, 14.1, 14.2, 14.8, 14.10 und Befehl 45).

Eine Folge, deren Audio-Tracks alle mp3 sind und von denen mindestens einer ab ``BOXKOPIE_AB_BYTES`` groß ist (eine Einzeldatei oder eine **Ordner-Folge**), bekommt eine
**Box-Kopie**: neu kodiert (128 kbit/s) und in Stücke geteilt, im Serien-Ordner unter ``.box/<Name der Folge>/`` mit der Beschreibung ``stuecke.json``. Bei einer
Ordner-Folge (``kopie_art = tracks``) sind die Stücke über **alle** Tracks der Folge nummeriert. Die Box holt und spielt die Stücke statt des Originals und fängt nach dem
ersten Stück an. HA selbst (Bibliothek, Reinhören, Hörstellen, Kapitelanzeige, „Gehört“) arbeitet weiter mit dem **Original**.

* **Schlange** ``boxkopie``: eigene Warteschlange, **ohne** gemeinsame Sperre mit den Hörkopien (E2, P14), eine Datei zugleich, ``nice`` und Speichergrenze wie dort.
* **Voraussetzungen** (4.1) gelten nur fürs **Neu-Anlegen**: ffmpeg kann es (E7) und mindestens eine Box meldet ``boxkopie`` (R6), für Ordner-Folgen mindestens eine
  ``boxkopie_tracks`` (6.6). Ohne beides tut dieses Modul nichts (HA verhält sich wie vor dem Schneller Start). Aus ``kopien`` fällt eine Folge nur aus fachlichem Grund,
  nie, weil eine Voraussetzung kurz fehlt (P21).
* **Bauen** im HA-Temp-Verzeichnis (4.2), erst die fertige Kopie geht unter der Serien-Sperre auf das NAS (``.box/<folge>@<kennung>/`` und Umbenennen).
* **Platte gilt** (HA14): ``stuecke.json`` ist die Wahrheit, der Store ``tobibox.medieninfo`` (Feld ``boxkopie``) ein Zwischenspeicher („wiedergefunden“).
* **Nie mitbewegt** (E8): Löschen, Verschieben, Zusammenführen, „Anders einsortieren“ und ein ersetztes Original nehmen die Folge zuerst aus ``kopien`` (Auswahl) und
  löschen ``.box/<folge>/`` erst ``BOXKOPIE_LOESCH_FRIST_S`` nach dem Veröffentlichen (P29).

Die reinen Teile (Schnittplan, ffmpeg-Befehl, ``stuecke.json``, Bündeln) stehen in ``boxkopie_plan.py``.
"""

from __future__ import annotations

import asyncio
import contextlib
import errno
import logging
import os
import re
import secrets
import shutil
import signal
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

from . import boxkopie_plan as plan_modul
from . import dateien, ffprobe
from .boxkopie_plan import (
    Faehigkeiten,
    baue_ffmpeg_befehl,
    baue_pausen_befehl,
    baue_stuecke,
    braucht_pausen,
    braucht_pausen_track,
    ist_alter_schnitt,
    kbit_fuer,
    lese_faehigkeiten,
    lese_pausen,
    plane_schnitte,
    plane_track,
    plausibel,
    pruefe_stuecke,
)
from .const import (
    AUSWAHL_TRACK_BYTES,
    BOXKOPIE_AB_BYTES,
    BOXKOPIE_BESCHREIBUNG,
    BOXKOPIE_BESTAND_VERZOEGERUNG_S,
    BOXKOPIE_BESTAND_WARTEN_S,
    BOX_FAEHIG_BOXKOPIE,
    BOX_FAEHIG_BOXKOPIE_TRACKS,
    BOXKOPIE_CBR_TOLERANZ,
    BOXKOPIE_GROESSE_TOLERANZ,
    BOXKOPIE_KBIT,
    BOXKOPIE_KODIEREN_FAKTOR,
    BOXKOPIE_KONTINGENT_BYTES,
    BOXKOPIE_LOESCH_FRIST_S,
    BOXKOPIE_LOESCH_SPAETESTENS_S,
    BOXKOPIE_MESSEN_ZEITGRENZE_S,
    BOXKOPIE_MONO_KBIT,
    BOXKOPIE_ORDNER,
    BOXKOPIE_PAUSE_DB,
    BOXKOPIE_PAUSE_MIN_S,
    BOXKOPIE_PAUSEN_FAKTOR,
    BOXKOPIE_PRUEFUNG_ZEITGRENZE_S,
    BOXKOPIE_SUMME_TOLERANZ_S,
    BOXKOPIE_RUHE_S,
    BOXKOPIE_VERALTET_PAUSE_S,
    BOXKOPIE_WIEDERHOLEN_S,
    BOXKOPIE_ZEIT_SOCKEL_S,
    DAUER_DECKEL_S,
    HOERKOPIE_NICE,
    HOERKOPIE_SPEICHER_BYTES,
    MEDIENINFO_ZEITGRENZE_S,
)
from .namen import sortiere_natuerlich
from .util import jetzt, jetzt_iso, parse_iso

if TYPE_CHECKING:
    from .hub import Hub
    from .media import FolgenStat

_LOGGER = logging.getLogger(__name__)

# Gründe (``boxkopie.grund`` des Folge-Objekts; die Seite kennt sie in ``texte.js``)
ZEITGRENZE = "zeitgrenze"
UNPLAUSIBEL = "unplausibel"
ZU_LANG = "zu_lang"
KODIEREN_FEHLGESCHLAGEN = "kodieren_fehlgeschlagen"
KEIN_SPEICHER = "kein_speicher"
KONTINGENT = "kontingent"
FFMPEG_FEHLT = "ffmpeg_fehlt"
OHNE_LAUTHEIT = "ohne_lautheit"
NAME_ZU_LANG = "name_zu_lang"
ORIGINAL_AENDERT_SICH = "original_aendert_sich"
VBR_OHNE_LAME = "vbr_ohne_lame"
KEIN_MP3 = "kein_mp3"  # Endung ``.mp3``, aber der Inhalt ist es nicht (z. B. mp2, AAC): endgültig für diese Fassung der Datei (S3-B2)
#: Gründe, die nur von der Fassung des Originals abhängen (``BoxkopieDienst._ist_endgueltig``)
FESTE_GRUENDE = (KEIN_MP3, ZU_LANG, VBR_OHNE_LAME, KODIEREN_FEHLGESCHLAGEN)
#: Zeichen, die ``lege_ab`` an den Namen der Folge hängt (``@alt`` plus acht Hexzeichen); mit dem Namen muss alles in ``NAME_MAX`` Bytes passen (CH-10)
NAME_ZUSATZ_BYTES = 12
NAME_MAX_BYTES = 255
#: so oft hintereinander darf das Original sich während des Baus ändern, bevor die Folge aufgibt (CH-10, P18: danach Wiederholung nach ``BOXKOPIE_WIEDERHOLEN_S``)
VERALTET_MAX = 3

#: Ergebnis: die Freigabe ist weg (die Schlange pausiert, nichts wird als Fehler gemerkt)
WEG = "weg"
#: Ergebnis von ``lege_ab``: Original oder Serie sind weg, die Kopie wird verworfen (nichts gemerkt)
VERWORFEN = "verworfen"
#: Ergebnis von ``lege_ab``: das Original hat sich während des Baus geändert
VERALTET = "veraltet"

#: Ausloeser (``BoxAuftrag.ausloeser``)
GEBRAUCHT = "gebraucht"
NEU = "neu"
BESTAND = "bestand"
VERALTET_AUSLOESER = "veraltet"

#: Prozess-Zeitgrenze gilt nur den ffmpeg-Läufen; der Rest ist ein einzelner Aufruf von ``ffprobe``


# --------------------------------------------------------------------------
# Selbstprüfung (E7)
# --------------------------------------------------------------------------


def ffprobe_neben(programm: str | None) -> str | None:
    """``ffprobe`` neben dem ``ffmpeg`` von HA suchen (P44), sonst im ``PATH``; ``None``, wenn es keines gibt. Blockiert: im Executor aufrufen."""
    if programm:
        name = "ffprobe.exe" if programm.lower().endswith(".exe") else "ffprobe"
        kandidat = Path(programm).resolve().with_name(name)
        if kandidat.is_file() and os.access(kandidat, os.X_OK):
            return str(kandidat)
        kandidat = Path(programm).with_name(name)
        if kandidat.is_file() and os.access(kandidat, os.X_OK):
            return str(kandidat)
    return ffprobe.ffprobe_pfad()


def _ausgabe(args: list[str]) -> str:
    try:
        lauf = subprocess.run(  # noqa: S603
            args, stdin=subprocess.DEVNULL, capture_output=True, timeout=BOXKOPIE_PRUEFUNG_ZEITGRENZE_S, check=False
        )
    except (OSError, subprocess.SubprocessError) as err:
        _LOGGER.warning("%s lässt sich nicht abfragen: %s", args[0], err)
        return ""
    return (lauf.stdout + lauf.stderr).decode("utf-8", "replace")


def pruefe_ffmpeg(programm: str | None, ffprobe_programm: str | None) -> Faehigkeiten:
    """Die Selbstprüfung beim Start (E7): ``-encoders``, ``-filters``, ``-muxers`` und ``-h encoder=libmp3lame`` (Option ``reservoir``), je mit kurzer Zeitgrenze, ohne
    Shell und ohne Eingabe. Blockiert: im Executor aufrufen. Das Ergebnis schreibt der Aufrufer ins Protokoll."""
    if programm is None:
        return Faehigkeiten(None, ffprobe_programm)
    kopf = [programm, "-hide_banner"]
    return lese_faehigkeiten(
        programm,
        ffprobe_programm,
        _ausgabe([*kopf, "-encoders"]),
        _ausgabe([*kopf, "-filters"]),
        _ausgabe([*kopf, "-muxers"]),
        _ausgabe([*kopf, "-h", "encoder=libmp3lame"]),
    )


# --------------------------------------------------------------------------
# Aufträge und Ergebnisse
# --------------------------------------------------------------------------


@dataclass
class BoxAuftrag:
    """Eine Folge in der Schlange. ``tracks``: Pfad und Größe je Track des Originals in natürlicher Sortierung (eine Einzeldatei ist ein Eintrag; Start mit Polster 6.2, GH-6).
    ``ordner``: eine Ordner-Folge (``kopie_art = tracks``); ``quelle`` ist dann der Ordner, ``groesse`` die Summe aller Tracks. Der Bau liest die Tracks **neu** von der Platte
    (die Ordner-Folge kann inzwischen gewachsen sein); die Liste hier dient der Schlange (Größe) und den Tests."""

    serie_id: str
    folge: str
    quelle: Path
    groesse: int
    ausloeser: str = BESTAND
    vorn: bool = False
    laeuft: bool = False
    tracks: list[tuple[Path, int]] = field(default_factory=list)
    ordner: bool = False

    def __post_init__(self) -> None:
        if not self.tracks and not self.ordner:
            self.tracks = [(self.quelle, self.groesse)]

    @property
    def schluessel(self) -> tuple[str, str]:
        return (self.serie_id, self.folge)


@dataclass
class BauErgebnis:
    """Ausgang von ``baue_kopie``: ``fertig``, ``fehler`` oder ``WEG`` (``wartet_auf_lautheit`` gibt es seit P57 nicht mehr; alte Store-Einträge bleiben lesbar)."""

    zustand: str
    grund: str | None = None
    quelle: dict[str, Any] | None = None
    arbeit: Path | None = None
    doc: dict[str, Any] | None = None
    ohne_lautheit: bool = False
    #: ``kodieren_fehlgeschlagen`` hängt an der Fassung des Originals (``ffprobe`` oder Dekodieren scheitert), nicht an einem Aussetzer von ffmpeg oder NAS: nur dann merkt der Store
    #: die Fassung, und der Fehler wird erst bei geänderter Fassung wiederholt (CP2-1)
    fest: bool = False


def _statistik(pfad: Path) -> tuple[int, int] | None:
    try:
        st = pfad.stat()
    except OSError:
        return None
    return st.st_size, st.st_mtime_ns


class Fassung(NamedTuple):
    """Die Fassung des Originals einer Folge, wie sie auf der Platte liegt: Einzeldatei (``art = datei``, ein Eintrag in ``signatur``) oder Ordner-Folge (``art = ordner``,
    ``signatur`` = ``(name, bytes, mtime_ns)`` je Track in natürlicher Sortierung, ``bytes`` die Summe, ``mtime_ns`` die größte; Start mit Polster 6.2, GH-2)."""

    art: str
    bytes: int
    mtime_ns: int
    signatur: tuple[tuple[str, int, int], ...]


def lese_fassung(pfad: Path) -> Fassung | None:
    """Die Fassung einer Folge von der Platte; ``None``, wenn sie fehlt, unlesbar oder (Ordner) ohne Track ist. Synchron (Executor)."""
    try:
        if pfad.is_dir():
            tracks = sortiere_natuerlich(dateien.tracks_in_ordner(pfad))
            signatur = []
            for t in tracks:
                st = (pfad / t).stat()
                signatur.append((t, st.st_size, st.st_mtime_ns))
            if not signatur:
                return None
            return Fassung("ordner", sum(g for _n, g, _m in signatur), max(m for _n, _g, m in signatur), tuple(signatur))
        st = pfad.stat()
    except OSError:
        return None
    return Fassung("datei", st.st_size, st.st_mtime_ns, ((pfad.name, st.st_size, st.st_mtime_ns),))


def fassung_aus_stat(stat: FolgenStat | None) -> Fassung | None:
    """Dieselbe Fassung aus dem, was ``stat_folge`` beim letzten Durchlauf fand (nur Speicher, kein Plattenzugriff)."""
    if stat is None or not stat.vorhanden or not stat.signatur or len(stat.signatur) != stat.tracks:
        return None  # ein Track war beim ``stat`` nicht lesbar: keine Auskunft (wie bei einer Einzeldatei), nie ein falsches „veraltet“
    return Fassung(stat.art, stat.groesse, max(m for _n, _g, m in stat.signatur), stat.signatur)


def fassung_passt(fassung: Fassung | None, quelle: Any) -> bool:
    """Passt die Fassung des Originals zur ``quelle`` (aus ``stuecke.json`` oder dem Store)? Einzeldatei: ``bytes`` und ``mtime_ns``. Ordner-Folge: dazu die Liste der Tracks
    (Name, Größe, Änderungszeit); eine ``quelle`` ohne ``tracks`` passt nie zu einer Ordner-Folge (und umgekehrt)."""
    if fassung is None or not isinstance(quelle, dict):
        return False
    tracks = quelle.get("tracks")
    if (fassung.art == "ordner") != isinstance(tracks, list):
        return False
    if (fassung.bytes, fassung.mtime_ns) != (quelle.get("bytes"), quelle.get("mtime_ns")):
        return False
    if tracks is None:
        return True
    try:
        return tuple((t["datei"], t["bytes"], t["mtime_ns"]) for t in tracks) == fassung.signatur
    except (KeyError, TypeError):
        return False


def _kind_grenzen() -> None:  # pragma: no cover - läuft im Kindprozess
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (HOERKOPIE_SPEICHER_BYTES, HOERKOPIE_SPEICHER_BYTES))
    except (ImportError, ValueError, OSError):
        pass
    with contextlib.suppress(OSError, AttributeError):
        os.nice(HOERKOPIE_NICE)


def _beende(proc: subprocess.Popen[bytes]) -> None:
    """Beendet den Prozess und seine Gruppe (eine Hülle um ``ffmpeg`` ließe sonst den Kanal offen)."""
    if os.name == "posix":
        with contextlib.suppress(OSError, ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
    with contextlib.suppress(OSError, ProcessLookupError):
        proc.kill()


def _laufe(args: list[str], halter: dict[str, Any], zeit_s: float) -> tuple[int | None, bytes]:
    """Startet einen Prozess (Liste von Argumenten, keine Shell, ``RLIMIT_AS``, ``nice``) mit **eigener** Zeitgrenze (4.2 Schritt 7). Rückgabe ``(Rückgabewert,
    stderr)``; ``None`` als Rückgabewert bei Zeitüberschreitung (der Prozess ist dann beendet). Wirft ``OSError``, wenn er sich nicht starten lässt.
    ``halter['prozess']`` hält den laufenden Prozess, damit ``abbrechen()`` ihn beenden kann."""
    proc = subprocess.Popen(  # noqa: S603
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        preexec_fn=_kind_grenzen if os.name == "posix" else None,  # noqa: PLW1509
        start_new_session=os.name == "posix",
    )
    halter["prozess"] = proc
    try:
        _aus, fehler = proc.communicate(timeout=zeit_s)
    except subprocess.TimeoutExpired:
        _beende(proc)
        proc.communicate()
        _LOGGER.warning("%s: Zeitgrenze überschritten (%s s)", args[0], int(zeit_s))
        return None, b""
    finally:
        halter["prozess"] = None
    if proc.returncode:
        _LOGGER.warning("%s (Box-Kopie) endet mit %s: %s", args[0], proc.returncode, (fehler or b"")[-300:].decode("utf-8", "replace").strip())
    return proc.returncode, fehler or b""


_ZEIT_MUSTER = re.compile(rb"time=(\d+):(\d+):(\d+(?:\.\d+)?)")


def messe_dekodiert(programm: str, pfad: str | os.PathLike[str], halter: dict[str, Any], zeit_s: float) -> float | None:
    """Exakte Dauer einer mp3-Datei durch vollständiges Dekodieren (``-f null``); die Zeit aus der letzten Fortschrittszeile (Hundertstel). Blockiert (Executor).
    Nötig im Copy-Zweig: Stücke ohne Xing-Kopf haben bei VBR nur eine Schätzung aus Größe und Bitrate (CH-2). ``None``, wenn es nicht gelingt."""
    rc, fehler = _laufe(
        [programm, "-nostdin", "-v", "error", "-stats", "-protocol_whitelist", "file", "-f", "mp3", "-i", f"file:{os.path.abspath(os.fspath(pfad))}", "-vn", "-f", "null", "-"],
        halter,
        zeit_s,
    )
    if rc != 0:
        return None
    treffer = _ZEIT_MUSTER.findall(fehler)
    if not treffer:
        return None
    h, m, sek = treffer[-1]
    return int(h) * 3600 + int(m) * 60 + float(sek)


def lese_kopfart(pfad: str | os.PathLike[str]) -> str | None:
    """Der Kopf des ersten mp3-Rahmens (P55): ``"vbr"`` (``Xing``), ``"cbr"`` (``Info``) oder ``None`` (keiner). Überspringt ein ID3v2-Tag. Synchron (Executor); ``None`` bei
    jedem Lesefehler."""
    try:
        with open(pfad, "rb") as f:
            kopf = f.read(10)
            if kopf[:3] == b"ID3" and len(kopf) == 10:
                groesse = ((kopf[6] & 0x7F) << 21) | ((kopf[7] & 0x7F) << 14) | ((kopf[8] & 0x7F) << 7) | (kopf[9] & 0x7F)
                f.seek(10 + groesse + (10 if kopf[5] & 0x10 else 0))
            else:
                f.seek(0)
            rahmen = f.read(2048)
    except OSError:
        return None
    if b"Xing" in rahmen[:200]:
        return "vbr"
    if b"Info" in rahmen[:200]:
        return "cbr"
    return None


def _zeitgrenze(dauer_s: float, faktor: float) -> float:
    """Je Prozess eine eigene Zeitgrenze aus der Dauer der Folge (4.2 Schritt 7): ``faktor`` mal Dauer, mindestens ``BOXKOPIE_ZEIT_SOCKEL_S``."""
    return max(float(BOXKOPIE_ZEIT_SOCKEL_S), dauer_s * faktor)


def _stop(halter: dict[str, Any]) -> BauErgebnis | None:
    """Soll der laufende Bau aufhören? ``abgebrochen``: die Integration endet (``WEG``). ``verwerfen``: die Folge (oder ihre Serie) ist inzwischen weg oder ersetzt
    (``folge_weg``, ``serie_weg``; ``VERWORFEN``, nichts wird gemerkt, CP2-2). Aufrufer räumen ihr Arbeitsverzeichnis selbst auf."""
    if halter.get("abgebrochen"):
        return BauErgebnis(WEG)
    if halter.get("verwerfen") is not None and halter.get("verwerfen") == halter.get("bau"):
        return BauErgebnis(VERWORFEN)
    return None


def _ergebnis_aus_oserror(err: OSError, medien: Path) -> BauErgebnis:
    if err.errno in (errno.ENOSPC, errno.EDQUOT):
        return BauErgebnis("fehler", KEIN_SPEICHER)
    return BauErgebnis(WEG) if not medien.is_dir() else BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN)


@dataclass
class _Track:
    """Ein Track des Originals im Bau: Ergebnis der Untersuchung (Durchgang 1), des Plans (Durchgang 2) und des Kodierens (Durchgang 3)."""

    pfad: Path
    groesse: int
    mtime_ns: int
    eintrag: dict[str, Any]  # das Wörterbuch in ``quelle`` (Einzeldatei: ``quelle`` selbst, Ordner: ``quelle["tracks"][i]``), bekommt ``dauer_s``
    dauer: float = 0.0
    tags: dict[str, str] = field(default_factory=dict)
    gain: bool = False
    kbit: int | None = None
    geschaetzt: int = 0
    probe: ffprobe.Probe | None = None
    kopfart: str | None = None
    plan: plan_modul.Plan | None = None
    erste_nr: int = 1  # Nummer des ersten Stücks dieses Tracks in der ganzen Folge


def _lies_tracks(auftrag: BoxAuftrag) -> list[tuple[Path, int, int]] | None:
    """Pfad, Größe und Änderungszeit je Track **frisch von der Platte** (Einzeldatei: ein Eintrag; Ordner-Folge: natürlich sortiert, sie kann seit dem Einreihen
    gewachsen sein). ``None``, wenn nichts Lesbares da ist. Aktualisiert ``auftrag.tracks`` und ``auftrag.groesse`` bei einer Ordner-Folge."""
    if not auftrag.ordner:
        stat = _statistik(auftrag.quelle)
        if stat is None:
            return None
        return [(auftrag.quelle, stat[0], stat[1])]
    liste: list[tuple[Path, int, int]] = []
    try:
        for t in sortiere_natuerlich(dateien.tracks_in_ordner(auftrag.quelle)):
            st = (auftrag.quelle / t).stat()
            liste.append((auftrag.quelle / t, st.st_size, st.st_mtime_ns))
    except OSError:
        return None
    if not liste:
        return None
    auftrag.tracks = [(p, g) for p, g, _m in liste]
    auftrag.groesse = sum(g for _p, g, _m in liste)
    return liste


def _untersuche_track(t: _Track, faehig: Faehigkeiten, medien: Path, halter: dict[str, Any], quelle: dict[str, Any]) -> BauErgebnis | None:
    """Durchgang 1a für **einen** Track (Schritt 1 von 4.2), nur die billigen Prüfungen: ``ffprobe``, mp3?, Dauer, ReplayGain-Tags des Originals, Kopf der ersten Rahmens.
    Das teure Dekodieren (``_messe_track``) folgt erst, wenn alle Tracks diese Prüfung bestanden haben (CP2-1). ``None`` = weiter; sonst der Fehler (oder ``WEG``) für die
    ganze Folge: ein Track ohne Stücke gäbe der Box eine Lücke."""
    stop = _stop(halter)
    if stop is not None:
        return stop
    probe = ffprobe.probe_datei(t.pfad, "mp3", zeitlimit=MEDIENINFO_ZEITGRENZE_S, programm=faehig.ffprobe)
    if probe.status != ffprobe.OK or not probe.hat_audio or probe.dauer_s is None or not probe.dauer_s > 0:
        return BauErgebnis(WEG) if not medien.is_dir() else BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle, fest=True)
    dauer = float(probe.dauer_s)
    t.eintrag["dauer_s"] = round(dauer, 3)
    if (probe.codec or "").lower() != "mp3":
        return BauErgebnis("fehler", KEIN_MP3, quelle)
    if dauer > DAUER_DECKEL_S:
        return BauErgebnis("fehler", ZU_LANG, quelle)
    # Lautheit (4.3, P57): Tags des Originals kommen in jedes Stück (je Track aus dem jeweiligen Track); ohne Tags wird sofort ohne gebaut (die Box spielt Originale ohne Tags
    # mit dem gleichen Vorverstärker)
    gain = probe.tags.get("replaygain_track_gain")
    peak = probe.tags.get("replaygain_track_peak")
    if gain:
        t.tags["REPLAYGAIN_TRACK_GAIN"] = gain
        if peak:
            t.tags["REPLAYGAIN_TRACK_PEAK"] = peak
    t.gain = bool(gain)
    t.kopfart = lese_kopfart(t.pfad)
    if t.kopfart == "vbr" and not faehig.kodieren:
        return BauErgebnis("fehler", VBR_OHNE_LAME, quelle)  # ohne ``libmp3lame`` bekommt ein VBR-Original keine Kopie: MPD kennt die Dauer der Stücke nicht
    t.dauer = dauer
    t.probe = probe
    return None


def _messe_track(t: _Track, faehig: Faehigkeiten, medien: Path, halter: dict[str, Any], quelle: dict[str, Any]) -> BauErgebnis | None:
    """Durchgang 1b für **einen** Track: CBR oder VBR (P55), Bitrate. Nur CBR wird nur geschnitten. Ohne Xing-/Info-Kopf schätzt ``ffprobe`` die Dauer aus den ersten Rahmen:
    dann misst das Dekodieren die wahre Dauer, und eine Abweichung über ``BOXKOPIE_CBR_TOLERANZ`` heißt VBR. Die gemessene Dauer gilt dann auch für den Schnittplan."""
    stop = _stop(halter)
    if stop is not None:
        return stop
    assert t.probe is not None
    dauer = t.dauer
    exakt = None
    if t.kopfart is None:
        exakt = messe_dekodiert(faehig.programm, t.pfad, halter, _zeitgrenze(dauer, BOXKOPIE_PAUSEN_FAKTOR))  # type: ignore[arg-type]
        stop = _stop(halter)
        if stop is not None or not medien.is_dir():
            return stop or BauErgebnis(WEG)
        if exakt is None or not exakt > 0:
            return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle, fest=True)
    cbr = plan_modul.ist_cbr(t.kopfart, dauer, exakt, BOXKOPIE_CBR_TOLERANZ)
    if exakt is not None:
        dauer = exakt
        t.eintrag["dauer_s"] = round(dauer, 3)
    if not cbr and not faehig.kodieren:
        return BauErgebnis("fehler", VBR_OHNE_LAME, quelle)
    t.kbit = kbit_fuer(t.probe.kanaele, faehig.kodieren, BOXKOPIE_KBIT, BOXKOPIE_MONO_KBIT)
    t.geschaetzt = int(dauer * t.kbit * 125) if t.kbit is not None else t.groesse
    t.dauer = dauer
    return None


def _plane_track(
    t: _Track, faehig: Faehigkeiten, medien: Path, halter: dict[str, Any], quelle: dict[str, Any], *, ordner: bool, erster_der_folge: bool
) -> BauErgebnis | None:
    """Durchgang 2 für **einen** Track (Schritt 2 von 4.2): Schnittstellen finden, Plan. Einzeldatei: Kapitel oder Abschnitte; Ordner-Folge: ``plane_track`` (je Track, ohne ID3-Kapitel,
    das erste Stück der **ganzen Folge** etwa 2 min, alle weiteren etwa 5 min)."""
    assert t.probe is not None and faehig.programm is not None
    dauer = t.dauer
    kodieren = t.kbit is not None
    if ordner:
        kapitel: list[tuple[float, str]] = []
        braucht = braucht_pausen_track(dauer, erster_der_folge)
    else:
        kapitel = plan_modul.bereinige_kapitel_liste(t.probe.kapitel, dauer) if len(t.probe.kapitel) >= 2 else []
        braucht = braucht_pausen(kapitel if len(kapitel) >= 2 else None, dauer)
    pausen = []
    if braucht:
        rc, fehler = _laufe(baue_pausen_befehl(faehig.programm, t.pfad, BOXKOPIE_PAUSE_DB, BOXKOPIE_PAUSE_MIN_S), halter, _zeitgrenze(dauer, BOXKOPIE_PAUSEN_FAKTOR))
        stop = _stop(halter)
        if stop is not None or not medien.is_dir():
            return stop or BauErgebnis(WEG)
        if rc is None:
            return BauErgebnis("fehler", ZEITGRENZE, quelle)
        if rc != 0:
            return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle)
        pausen = lese_pausen(fehler.decode("utf-8", "replace"), dauer)
    if ordner:
        t.plan = plane_track(dauer, pausen, kodieren, erster_der_folge)
    else:
        t.plan = plane_schnitte(dauer, kapitel if len(kapitel) >= 2 else None, pausen, kodieren)
    return None


def _quelle_dict(liste: list[tuple[Path, int, int]], ordner: bool) -> dict[str, Any]:
    """``quelle`` im Bau (bis die Dauern dazukommen): Einzeldatei ``bytes`` und ``mtime_ns``; Ordner-Folge Summe, größte Änderungszeit und ``tracks`` mit Namen, Größe, Zeit."""
    if not ordner:
        _p, groesse, mtime = liste[0]
        return {"bytes": groesse, "mtime_ns": mtime}
    return {
        "bytes": sum(g for _p, g, _m in liste),
        "mtime_ns": max(m for _p, _g, m in liste),
        "tracks": [{"datei": p.name, "bytes": g, "mtime_ns": m} for p, g, m in liste],
    }


def baue_kopie(
    auftrag: BoxAuftrag,
    faehig: Faehigkeiten,
    medien: Path,
    tmp_wurzel: Path,
    halter: dict[str, Any],
) -> BauErgebnis:
    """Synchron (Executor): Schritte 1 bis 5 von 4.2. Prüfen, Schnittstellen finden, ``ffmpeg``-Lauf mit ``segment``, Messen mit ``ffprobe``, Plausibilität, ``stuecke.json``
    bauen. Gebaut wird in ``tmp_wurzel`` (HA-Temp), nicht auf dem NAS; ``arbeit`` ist der Ordner mit den Stücken. ``WEG``, wenn die Freigabe nicht erreichbar ist.

    Eine Ordner-Folge (``auftrag.ordner``, ``kopie_art = tracks``, Start mit Polster 6.2) läuft als Schleife über ihre Tracks (``_untersuche_track``, ``_plane_track``, dann je
    Track ein ``ffmpeg``-Lauf) in **drei Durchgängen**, damit die Zahl der Stücke und damit die Breite der Namen (vierstellig ab 1000 Stücken) feststehen, bevor das erste
    Stück entsteht. Ein Track, der fehlschlägt, lässt die ganze Folge scheitern (die Box lehnt eine Kopie mit Lücke ab). Bitrate, Schnitte und ReplayGain gelten je Track,
    Zeitgrenzen je ``ffmpeg``-Lauf, die Platzprüfung über die Summe. Für eine Einzeldatei ist es ein Track."""
    arbeit: Path | None = None
    quelle_dict: dict[str, Any] | None = None
    halter["bau"] = auftrag.schluessel  # ``folge_weg`` und ``serie_weg`` setzen ``verwerfen`` auf diesen Schlüssel: der Bau hört auf (``_stop``, CP2-2)
    try:
        if not medien.is_dir():
            return BauErgebnis(WEG)
        if len(auftrag.folge.encode("utf-8")) + NAME_ZUSATZ_BYTES > NAME_MAX_BYTES:
            return BauErgebnis("fehler", NAME_ZU_LANG, {"bytes": auftrag.groesse, "mtime_ns": 0})  # ``<folge>@alt<kennung>`` passt nicht in einen Dateinamen (CH-10)
        liste = _lies_tracks(auftrag)
        if liste is None:
            return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, {"bytes": 0, "mtime_ns": 0})
        quelle_dict = _quelle_dict(liste, auftrag.ordner)
        if faehig.programm is None or faehig.ffprobe is None:
            return BauErgebnis("fehler", FFMPEG_FEHLT, quelle_dict)
        if auftrag.ordner and any(ffprobe.endung_von(p.name) != "mp3" for p, _g, _m in liste):
            return BauErgebnis("fehler", KEIN_MP3, quelle_dict)  # ein Track, der kein mp3 ist: keine Kopie für diese Fassung der Folge
        tracks = [_Track(p, g, m, quelle_dict["tracks"][i] if auftrag.ordner else quelle_dict) for i, (p, g, m) in enumerate(liste)]
        # Durchgang 1a (Schritt 1): zuerst die billigen Prüfungen **aller** Tracks (``ffprobe``, Codec, Kopf), dann erst 1b das teure Dekodieren (CP2-1)
        for t in tracks:
            erg = _untersuche_track(t, faehig, medien, halter, quelle_dict)
            if erg is not None:
                return erg
        if auftrag.ordner and sum(t.dauer for t in tracks) > DAUER_DECKEL_S:
            quelle_dict["dauer_s"] = round(sum(t.dauer for t in tracks), 3)
            return BauErgebnis("fehler", ZU_LANG, quelle_dict)
        for t in tracks:
            erg = _messe_track(t, faehig, medien, halter, quelle_dict)
            if erg is not None:
                return erg
        if auftrag.ordner:
            quelle_dict["dauer_s"] = round(sum(t.dauer for t in tracks), 3)
            if sum(t.dauer for t in tracks) > DAUER_DECKEL_S:
                return BauErgebnis("fehler", ZU_LANG, quelle_dict)
        geschaetzt = sum(t.geschaetzt for t in tracks)
        try:
            tmp_wurzel.mkdir(parents=True, exist_ok=True)
            if dateien.freier_platz(tmp_wurzel) < geschaetzt * 1.2 or dateien.freier_platz(auftrag.quelle.parent) < geschaetzt * 1.2:
                return BauErgebnis("fehler", KEIN_SPEICHER, quelle_dict)
        except OSError as err:
            return _ergebnis_aus_oserror(err, medien)
        # Durchgang 2 (Schritt 2): Schnittstellen und Plan je Track
        for i, t in enumerate(tracks):
            stop = _stop(halter)
            if stop is not None:
                return stop
            erg = _plane_track(t, faehig, medien, halter, quelle_dict, ordner=auftrag.ordner, erster_der_folge=i == 0)
            if erg is not None:
                return erg
        anzahl = 0
        for t in tracks:
            assert t.plan is not None
            t.erste_nr = anzahl + 1
            anzahl += len(t.plan.stuecke)
        breit = anzahl >= 1000
        # Durchgang 3 (Schritt 3 und 4): je Track kodieren und schneiden in einem Lauf, dann messen. Die Stücke tragen von Anfang an ihre Nummer in der ganzen Folge.
        arbeit = tmp_wurzel / f"{auftrag.serie_id}-{secrets.token_hex(4)}"
        arbeit.mkdir(parents=True)
        messungen: list[dict[str, Any]] = []
        vorhanden: set[str] = set()
        for ti, t in enumerate(tracks):
            assert t.plan is not None
            stop = _stop(halter)
            if stop is not None:
                shutil.rmtree(arbeit, ignore_errors=True)
                return stop
            befehl = baue_ffmpeg_befehl(faehig.programm, t.pfad, arbeit, t.plan.schnitt_zeiten, t.kbit, t.tags, breit=breit, start_nr=t.erste_nr)
            rc, _fehler = _laufe(befehl, halter, _zeitgrenze(t.dauer, BOXKOPIE_KODIEREN_FAKTOR))
            stop = _stop(halter)
            if stop is not None or not medien.is_dir():
                shutil.rmtree(arbeit, ignore_errors=True)
                return stop or BauErgebnis(WEG)
            if rc is None:
                shutil.rmtree(arbeit, ignore_errors=True)
                return BauErgebnis("fehler", ZEITGRENZE, quelle_dict)
            jetzt_da = {p.name for p in arbeit.iterdir() if p.is_file() and p.suffix == ".mp3"}
            neu = jetzt_da - vorhanden
            if rc != 0 or not neu:
                shutil.rmtree(arbeit, ignore_errors=True)
                return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle_dict)
            erwartet = {plan_modul.dateiname(nr, breit) for nr in range(t.erste_nr, t.erste_nr + len(t.plan.stuecke))}
            if neu != erwartet:
                _LOGGER.warning("Box-Kopie: %s Stücke statt der geplanten %s (%s, Track %s)", len(neu), len(erwartet), auftrag.folge, ti)
                shutil.rmtree(arbeit, ignore_errors=True)
                return BauErgebnis("fehler", UNPLAUSIBEL, quelle_dict)
            vorhanden = jetzt_da
            # Schritt 4: messen mit ffprobe; Plausibilität (HA9.4; bei Ordner-Folgen je Track gegen seine Dauer)
            je_track: list[dict[str, Any]] = []
            for name in sorted(erwartet):
                stop = _stop(halter)  # auch die Messschleife (hunderte Stücke) hört auf (CP2-9)
                if stop is not None:
                    shutil.rmtree(arbeit, ignore_errors=True)
                    return stop
                groesse_stueck = (arbeit / name).stat().st_size
                if t.kbit is not None:
                    p = ffprobe.probe_datei(arbeit / name, "mp3", zeitlimit=BOXKOPIE_MESSEN_ZEITGRENZE_S, programm=faehig.ffprobe)
                    stueck_dauer = p.dauer_s if p.status == ffprobe.OK else None
                else:  # Copy-Zweig: exakt durch Dekodieren (CH-2)
                    stueck_dauer = messe_dekodiert(faehig.programm, arbeit / name, halter, _zeitgrenze(t.dauer, BOXKOPIE_PAUSEN_FAKTOR))
                    stop = _stop(halter)
                    if stop is not None or not medien.is_dir():
                        shutil.rmtree(arbeit, ignore_errors=True)
                        return stop or BauErgebnis(WEG)
                if stueck_dauer is None or not stueck_dauer > 0:
                    shutil.rmtree(arbeit, ignore_errors=True)
                    return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle_dict)
                je_track.append({"datei": name, "dauer_s": float(stueck_dauer), "bytes": groesse_stueck, "quell_track": ti})
            if plausibel(je_track, t.dauer, t.kbit, BOXKOPIE_SUMME_TOLERANZ_S, BOXKOPIE_GROESSE_TOLERANZ) is not None:
                shutil.rmtree(arbeit, ignore_errors=True)
                return BauErgebnis("fehler", UNPLAUSIBEL, quelle_dict)
            messungen += je_track
        # ``kbit`` der Kopie: die gemeinsame Bitrate, wenn alle Tracks neu kodiert wurden (Einzeldatei: ihre); sonst ``null`` (nur geschnitten oder gemischt, GH-7)
        kbits = {t.kbit for t in tracks}
        kbit = next(iter(kbits)) if len(kbits) == 1 else None
        plan_doc: plan_modul.Plan | None = None
        if auftrag.ordner:
            kopie_art = plan_modul.KOPIE_ART_TRACKS
        else:
            plan_doc = tracks[0].plan
            assert plan_doc is not None
            kopie_art = plan_doc.kopie_art
        doc = baue_stuecke(kopie_art=kopie_art, quelle=quelle_dict, kbit=kbit, messungen=messungen, plan=plan_doc)
        probleme = pruefe_stuecke(doc)
        if probleme:
            _LOGGER.warning("Box-Kopie %s: stuecke.json ungültig (%s)", auftrag.folge, "; ".join(probleme[:5]))
            shutil.rmtree(arbeit, ignore_errors=True)
            return BauErgebnis("fehler", UNPLAUSIBEL, quelle_dict)
        return BauErgebnis("fertig", None, quelle_dict, arbeit, doc, ohne_lautheit=not all(t.gain for t in tracks))
    except OSError as err:
        if arbeit is not None:
            shutil.rmtree(arbeit, ignore_errors=True)
        erg = _ergebnis_aus_oserror(err, medien)
        erg.quelle = quelle_dict or {"bytes": 0, "mtime_ns": 0}
        return erg


def kopiere_vor(
    serie_pfad: Path,
    folge: str,
    arbeit: Path,
    doc: dict[str, Any],
    zwischen: str | None = None,
    stop: Callable[[], str | None] | None = None,
) -> Path | str:
    """Synchron (Executor, **ohne Serien-Sperre**; CP2-10, 4.2 Schritt 6 Teil 1): prüft Serien-Ordner und Original, legt ``.box/`` an (ohne ``parents``: ein fehlender
    Serien-Ordner wird kein Geister-Ordner), kopiert die Stücke nach ``.box/<folge>@<kennung>/`` und schreibt ``stuecke.json`` als **letzte** Datei. Der Ordner ist der
    Zwischenordner (``<folge>@…``: die Box liest ihn nie, das Aufräumen lässt ihn nur während des Ablegens in Ruhe). Rückgabe: dieser Pfad, sonst ``VERWORFEN`` (Serie oder
    Original weg) oder ``VERALTET`` (das Original hat sich geändert; bei einer Ordner-Folge zählt jeder geänderte, neue oder fehlende Track). ``zwischen``: der Name des
    Zwischenordners (``<folge>@<hex>``), den der Aufrufer schon vor dem Anlegen vor dem Aufräumen schützt (CR10-1). ``stop``: gibt vor jedem Stück ein Ergebnis zurück
    (``WEG``, ``VERWORFEN``), dann hört das Kopieren auf (CR10-2, CR10-3); ein ``OSError`` bei gesetztem Stopp (Serien-Ordner inzwischen verschoben) zählt als Stopp.
    Wirft ``OSError``; der Zwischenordner wird in jedem Fall vorher gelöscht."""
    if not serie_pfad.is_dir():
        return VERWORFEN
    fassung = lese_fassung(serie_pfad / folge)
    if fassung is None:
        return VERWORFEN
    if not fassung_passt(fassung, doc["quelle"]):  # Einzeldatei: Größe und Zeit; Ordner-Folge: die Liste der Tracks (Name, Größe, Zeit), GH-2
        return VERALTET
    box = serie_pfad / BOXKOPIE_ORDNER
    box.mkdir(exist_ok=True)  # nur ``.box`` selbst, nie ``parents=True``
    neu = box / (zwischen or f"{folge}@{secrets.token_hex(4)}")
    neu.mkdir()
    try:
        for s in doc["stuecke"]:
            if stop is not None and (grund := stop()):
                shutil.rmtree(neu, ignore_errors=True)
                return grund
            ziel = neu / s["datei"]
            shutil.copyfile(arbeit / s["datei"], ziel)
            if ziel.stat().st_size != s["bytes"]:
                raise OSError(errno.EIO, "Stück nicht vollständig kopiert", str(ziel))
        if stop is not None and (grund := stop()):
            shutil.rmtree(neu, ignore_errors=True)
            return grund
        dateien.schreibe_json_atomar(neu / BOXKOPIE_BESCHREIBUNG, doc)  # als letzte Datei
    except BaseException as err:
        shutil.rmtree(neu, ignore_errors=True)
        if isinstance(err, OSError) and stop is not None and (grund := stop()):
            return grund
        raise
    return neu


def veroeffentliche(serie_pfad: Path, folge: str, neu: Path, doc: dict[str, Any]) -> str | None:
    """Synchron (Executor, **unter der Serien-Sperre**; CP2-10, 4.2 Schritt 6 Teil 2): prüft Serien-Ordner und Original noch einmal und benennt den Zwischenordner um. Lag
    dort schon eine Kopie, wird sie vorher zur Seite gelegt und danach gelöscht. ``None`` = abgelegt, sonst ``VERWORFEN`` oder ``VERALTET`` (wie ``kopiere_vor``; der
    Zwischenordner bleibt dann liegen, der Aufrufer löscht ihn). Wirft ``OSError``."""
    if not serie_pfad.is_dir():
        return VERWORFEN
    fassung = lese_fassung(serie_pfad / folge)
    if fassung is None:
        return VERWORFEN
    if not fassung_passt(fassung, doc["quelle"]):
        return VERALTET
    box = serie_pfad / BOXKOPIE_ORDNER
    ziel_ordner = box / folge
    alt: Path | None = None
    if os.path.lexists(ziel_ordner):
        alt = box / f"{folge}@alt{secrets.token_hex(4)}"
        os.rename(ziel_ordner, alt)
    try:
        os.rename(neu, ziel_ordner)
    except OSError:
        if alt is not None:
            with contextlib.suppress(OSError):
                os.rename(alt, ziel_ordner)  # der alte Stand kommt zurück (CR10-4)
        raise
    if alt is not None:
        shutil.rmtree(alt, ignore_errors=True)
    return None


def lege_ab(serie_pfad: Path, folge: str, arbeit: Path, doc: dict[str, Any]) -> str | None:
    """Beide Teile hintereinander (ohne Sperre-Aufteilung; für die Tests): ``kopiere_vor``, dann ``veroeffentliche``. ``None`` = abgelegt, sonst ``VERWORFEN``
    oder ``VERALTET``. Wirft ``OSError``."""
    neu = kopiere_vor(serie_pfad, folge, arbeit, doc)
    if isinstance(neu, str):
        return neu
    try:
        return veroeffentliche(serie_pfad, folge, neu, doc)
    finally:
        shutil.rmtree(neu, ignore_errors=True)  # nach dem Umbenennen gibt es ihn nicht mehr


def lese_kopie(serie_pfad: Path, folge: str) -> dict[str, Any] | None:
    """``stuecke.json`` der Kopie, wenn sie gültig ist **und** alle Stücke da sind (Größe wie dort); sonst ``None``. Synchron (Executor). Die Stücke prüft **ein** ``scandir``
    je Kopie statt ein ``stat`` je Stück (GH-10: eine Ordner-Kopie hat Hunderte)."""
    pfad = serie_pfad / BOXKOPIE_ORDNER / folge
    try:
        doc = dateien.lese_json(pfad / BOXKOPIE_BESCHREIBUNG)
    except (OSError, ValueError):
        return None
    if pruefe_stuecke(doc):
        return None
    try:
        with os.scandir(pfad) as it:
            groessen = {e.name: e.stat().st_size for e in it if e.is_file()}
    except OSError:
        return None
    for s in doc["stuecke"]:
        if groessen.get(s["datei"]) != s["bytes"]:
            return None
    return doc


def lese_befund(serie_pfad: Path, folgen: list[str]) -> dict[str, tuple[Fassung | None, dict[str, Any] | None]]:
    """Je Folge ``(Fassung des Originals oder None, gültige stuecke.json oder None)``. Synchron (Executor). Wirft ``OSError`` bei unlesbarem Ordner."""
    if not serie_pfad.is_dir():
        raise OSError(errno.ENOENT, "Serien-Ordner fehlt", str(serie_pfad))
    return {f: (lese_fassung(serie_pfad / f), lese_kopie(serie_pfad, f)) for f in folgen}


def loesche_kopie(pfad: Path) -> int:
    """Löscht ``.box/<folge>/`` (Ordner) und gibt die Bytes zurück; ``0``, wenn es ihn nicht gibt. Synchron (Executor). ``pfad`` ist **immer** unter einem ``.box``."""
    if pfad.parent.name != BOXKOPIE_ORDNER or not os.path.lexists(pfad):
        return 0
    return dateien.loesche_baum(pfad)


def raeume_serie_auf(serie_pfad: Path, folgen: set[str], geschuetzt: Callable[[str], bool] | None = None) -> int:
    """Waisen (``.box/<name>/`` ohne Folge gleichen Namens in ``serie.folgen``) und Reste (``<folge>@<8 Hex>``, ``<folge>@alt<8 Hex>``) löschen. Synchron (Executor);
    nur nach gelungener Prüfung der Freigabe. Ein Eintrag, dessen Name genau eine bestehende Folge ist, bleibt **immer**, auch mit ``@`` im Namen (CH-1); Reste sind nie
    Folgennamen. ``geschuetzt(name)``: Zwischenordner im Entstehen (``_lege_ab`` trägt den Namen **vor** dem Anlegen ein; sie werden erst beim Löschen geprüft, CR10-1). Ob ``stuecke.json`` gültig ist, prüft hier niemand: eine kaputte Kopie einer bestehenden Folge behandelt ``_pruefe_serie`` (``erzwingen``)."""
    box = serie_pfad / BOXKOPIE_ORDNER
    try:
        eintraege = list(os.scandir(box))
    except OSError:
        return 0
    n = 0
    for e in eintraege:
        if e.name not in folgen and not (geschuetzt is not None and geschuetzt(e.name)):  # Reste ``<folge>@…`` sind keine Folgennamen, eine Folge ``A@B.mp3`` bleibt (CH-1)
            with contextlib.suppress(OSError):
                if e.is_dir(follow_symlinks=False):
                    shutil.rmtree(e.path)
                else:
                    os.unlink(e.path)
                n += 1
    return n


def loesche_box_ordner(serie_pfad: Path) -> int:
    """Der ganze ``.box/``-Ordner einer Serie (Zusammenführen: vor dem Papierkorb bereinigen, 4.4). Synchron (Executor)."""
    box = serie_pfad / BOXKOPIE_ORDNER
    if box.parent != serie_pfad or not os.path.lexists(box):
        return 0
    return dateien.loesche_baum(box)


def _store_quelle(doc: dict[str, Any]) -> dict[str, Any]:
    """``quelle`` im Store (``data-model.md`` 5a: wie in ``stuecke.json``): ``bytes``, ``mtime_ns``, ``dauer_s``, bei einer Ordner-Folge dazu ``tracks`` (die Signatur fürs Veralten)."""
    q = doc["quelle"]
    aus: dict[str, Any] = {k: q[k] for k in ("bytes", "mtime_ns", "dauer_s")}
    if doc["kopie_art"] == plan_modul.KOPIE_ART_TRACKS:
        aus["tracks"] = [dict(t) for t in q["tracks"]]
    return aus


@dataclass
class _Loeschung:
    """Ein Löschauftrag für ``.box/<folge>/`` (P29): wartet, bis die Auswahl ohne die Folge veröffentlicht ist, dann ``BOXKOPIE_LOESCH_FRIST_S``."""

    serie_id: str
    folge: str
    ordner: str  # Name des Serien-Ordners (die Serie kann inzwischen weg sein)
    neu_bauen: bool = False
    seit: float = field(default_factory=time.monotonic)
    abbruch: Callable[[], None] | None = None
    gestartet: bool = False


# --------------------------------------------------------------------------
# Der Dienst
# --------------------------------------------------------------------------


class BoxkopieDienst:
    """Die Schlange der Box-Kopien und ihr Zustand (``hub.boxkopie``)."""

    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        #: Selbstprüfung (E7); gesetzt in ``async_start``
        self.faehig: Faehigkeiten = Faehigkeiten()
        self._schlange: list[BoxAuftrag] = []
        self._laeuft: BoxAuftrag | None = None
        #: in diesem Start schon versucht (``(Serie, Folge)``): ein Fehler wird beim Start einmal, danach alle 6 h neu versucht
        self._versucht: set[tuple[str, str]] = set()
        self._task: asyncio.Task | None = None
        self._pausiert = False
        self._halter: dict[str, Any] = {"prozess": None}
        self._gestoppt = False
        self._box_bereit = False
        #: mindestens eine Box meldet ``boxkopie_tracks`` (Ordner-Folgen, Start mit Polster 6.6); nur um den Wechsel zu erkennen
        self._tracks_bereit = False
        self._bestand_abbruch: Callable[[], None] | None = None
        self._bestand_task: asyncio.Task | None = None
        #: Der Bestandslauf ist in diesem Start mindestens einmal vollständig gelaufen (Auslöser 1 verlässt sich darauf: dann ist „wiedergefunden“ erledigt)
        self.bestand_gelaufen = False
        #: der Bestandslauf wurde unterbrochen (NAS weg) und läuft mit ``fortsetzen`` weiter
        self._bestand_offen = False
        self._wiederholen_abbruch: Callable[[], None] | None = None
        self._loeschungen: list[_Loeschung] = []
        self._hintergrund: set[asyncio.Task] = set()
        #: wann ``lege_ab`` zuletzt eine Kopie abgelegt hat (``time.monotonic``): ein älterer Löschauftrag trifft dann nicht mehr die alte Kopie und tut nichts (CH-5)
        self._abgelegt: dict[tuple[str, str], float] = {}
        self._zwischen: set[tuple[str, str]] = set()  # (Serie, Name) der Zwischenordner im Entstehen (CP2-10, CR10-1): das Aufräumen löscht sie nie
        #: wie oft hintereinander das Original während des Baus ersetzt wurde (CH-10)
        self._veraltet: dict[tuple[str, str], int] = {}
        #: das Aufräumen der Waisen ist in diesem Start gelaufen oder geplant (CH-8)
        self._aufgeraeumt = False
        #: Ordner-Folgen: zuletzt gesehene Signatur und wann sie zuerst gesehen wurde (``time.monotonic``); ein Upload gilt erst nach ``BOXKOPIE_RUHE_S`` als beendet (CP2-3)
        self._gesehen: dict[tuple[str, str], tuple[tuple[tuple[str, int, int], ...], float]] = {}
        #: Ordner-Folgen, deren Änderung noch nicht ruhig war: die nächste Prüfung der Freigabe sieht erneut nach (CP2-3)
        self._entprellt: set[tuple[str, str]] = set()

    # --- Start und Ende -----------------------------------------------------------------------------------

    async def async_start(self) -> None:
        """Selbstprüfung von ``ffmpeg`` (E7): ``ffmpeg`` ist das von ``hub.hoerkopie`` (eine Stelle für die Suche), ``ffprobe`` liegt daneben, sonst im ``PATH``."""
        hass = self.hub.hass
        programm = self.hub.hoerkopie.programm
        ffprobe_programm = await hass.async_add_executor_job(ffprobe_neben, programm)
        self.faehig = await hass.async_add_executor_job(pruefe_ffmpeg, programm, ffprobe_programm)
        if self.faehig.verfuegbar and self.faehig.grund is None:
            _LOGGER.info("Box-Kopien: %s", self.faehig.protokoll())
        else:
            _LOGGER.warning("Box-Kopien: %s", self.faehig.protokoll())

    @property
    def verfuegbar(self) -> bool:
        """Fähigkeit ``boxkopie`` (Vertrag W, 14.1): ``ffprobe``, der Muxer ``segment`` und ``silencedetect`` sind da; ohne ``libmp3lame`` wird nur geschnitten (P51)."""
        return self.faehig.verfuegbar

    @property
    def grund(self) -> str | None:
        """``hello.grenzen.boxkopie_grund`` (P51)."""
        return self.faehig.grund

    @property
    def darf_neu_anlegen(self) -> bool:
        """Die Voraussetzungen fürs Neu-Anlegen (4.1, P21, R6): ``ffmpeg`` kann es **und** mindestens eine Box meldet ``boxkopie`` (Sperre je Box)."""
        return self.verfuegbar and bool(self.hub.mqtt.boxen_mit(BOX_FAEHIG_BOXKOPIE))

    @property
    def darf_tracks(self) -> bool:
        """Ordner-Folgen neu anlegen (Start mit Polster 6.6, GH-4): wie ``darf_neu_anlegen`` und mindestens eine Box meldet ``boxkopie_tracks``. Gilt wie P21 nur fürs
        **Neu-Anlegen** (Kandidat, Bau, Aufnahme in ``kopien``), nie fürs Entfernen."""
        return self.darf_neu_anlegen and bool(self.hub.mqtt.boxen_mit(BOX_FAEHIG_BOXKOPIE_TRACKS))

    def darf_aufnehmen(self, serie_id: str, folge: str) -> bool:
        """Darf die Folge **neu** in ``kopien`` aufgenommen werden (``kopien_buendeln``, ``darf``)? Eine Ordner-Kopie (``kopie_art = tracks`` im Store) nur mit ``boxkopie_tracks``."""
        k = self.hub.medieninfo.boxkopie(serie_id, folge)
        return self.darf_tracks if k is not None and k.get("kopie_art") == plan_modul.KOPIE_ART_TRACKS else self.darf_neu_anlegen
    @property
    def tmp_wurzel(self) -> Path:
        return Path(self.hub.hass.config.path("tobibox", "boxkopie_tmp"))

    def beim_start(self) -> None:
        """Einmal nach dem Start und der ersten Prüfung: den Bestandslauf mit Verzögerung planen (Auslöser 3). Aufräumen und „wiedergefunden“ macht der Lauf selbst."""
        self._plane_bestand(BOXKOPIE_BESTAND_VERZOEGERUNG_S)
        self._plane_aufraeumen()

    def _plane_aufraeumen(self) -> None:
        """Waisen und Reste auf dem NAS räumt jeder Start einmal auf, **unabhängig** von Fähigkeit und Boxen (Entfernen ist nie gesperrt, P21; ``data-model.md`` 5a). Nur
        nach gelungener Prüfung der Freigabe (``geprueft_am``), sonst beim nächsten ``fortsetzen``."""
        if self._gestoppt or self._aufgeraeumt or self.hub.medien.geprueft_am is None:
            return
        self._aufgeraeumt = True
        self._hintergrundaufgabe(self._raeume_auf_sicher(), "tobibox_boxkopie_aufraeumen")

    async def _raeume_auf_sicher(self) -> None:
        try:
            await self._raeume_auf()
        except asyncio.CancelledError:
            raise
        except OSError as err:
            _LOGGER.info("Box-Kopien nicht aufgeräumt: %s", err)
            self._aufgeraeumt = False
        except Exception:
            _LOGGER.exception("Aufräumen der Box-Kopien fehlgeschlagen")

    def abbrechen(self) -> None:
        """Beim Beenden der Integration: Schlange leeren, laufenden Prozess beenden, Zeitgeber und Aufgaben abbrechen."""
        self._gestoppt = True
        self._schlange.clear()
        self._halter["abgebrochen"] = True
        proc = self._halter.get("prozess")
        if proc is not None:
            _beende(proc)
        for t in (self._task, self._bestand_task, *self._hintergrund):
            if t is not None and not t.done():
                t.cancel()
        for abbruch in (self._bestand_abbruch, self._wiederholen_abbruch, *(l.abbruch for l in self._loeschungen)):
            if abbruch is not None:
                with contextlib.suppress(Exception):
                    abbruch()
        self._bestand_abbruch = self._wiederholen_abbruch = None
        self._loeschungen.clear()

    async def warte_auf_ende(self) -> None:
        """Für Tests: wartet, bis Bestandslauf und Schlange ruhen (oder pausiert sind)."""
        while True:
            laufend = [t for t in (self._bestand_task, self._task, *self._hintergrund) if t is not None and not t.done()]
            if not laufend:
                return
            await asyncio.gather(*(asyncio.shield(t) for t in laufend), return_exceptions=True)

    def fortsetzen(self) -> None:
        """Die Freigabe ist wieder da (nach einer gelungenen Prüfung, alle 10 min): eine pausierte Schlange und ein unterbrochener Bestandslauf laufen weiter;
        Löschaufträge, die nie „frei“ wurden, laufen nach ``BOXKOPIE_LOESCH_SPAETESTENS_S`` trotzdem (Rückfall)."""
        self._plane_aufraeumen()
        if self._pausiert:
            self._pausiert = False
            self._starte()
        if self._bestand_offen:
            self._plane_bestand(0)
        self._pruefe_loeschungen(spaet=True)

    def _hintergrundaufgabe(self, coro: Any, name: str) -> asyncio.Task:
        t = self.hub.hass.async_create_background_task(coro, name)
        self._hintergrund.add(t)
        t.add_done_callback(self._hintergrund.discard)
        return t

    # --- Boxen -----------------------------------------------------------------------------------------------

    def status_gesehen(self) -> None:
        """Ein ``status`` einer Box ist da (``mqtt.py``): meldet jetzt mindestens eine Box ``boxkopie`` (und war es vorher nicht), kann der Bestandslauf beginnen und
        die Auswahl rechnet neu (R6)."""
        bereit = self.darf_neu_anlegen
        tracks = self.darf_tracks
        if bereit and not self._box_bereit:
            self._box_bereit = True
            self._plane_bestand(BOXKOPIE_BESTAND_VERZOEGERUNG_S if not self.bestand_gelaufen else 0)
            self.hub.auswahl.anfordern()
        elif not bereit:
            self._box_bereit = False
        if tracks and not self._tracks_bereit:
            self._tracks_bereit = True  # eine Box kann jetzt Ordner-Folgen: der Bestandslauf holt sie nach (er kennt sie vorher nicht als Kandidaten), die Auswahl rechnet neu
            if self._box_bereit:
                self._plane_bestand(BOXKOPIE_BESTAND_VERZOEGERUNG_S if not self.bestand_gelaufen else 0)
            self.hub.auswahl.anfordern()
        elif not tracks:
            self._tracks_bereit = False

    # --- Zustand (nur Arbeitsspeicher und Store, nie die Platte: läuft in der Event-Loop) ------------------

    def in_schlange(self, serie_id: str, folge: str) -> bool:
        return any(a.schluessel == (serie_id, folge) for a in self._alle())

    def _alle(self) -> list[BoxAuftrag]:
        return ([self._laeuft] if self._laeuft is not None else []) + self._schlange

    def schlange_zaehler(self) -> dict[str, int]:
        """``hello.grenzen.boxkopie_schlange``: ``{"dateien", "bytes"}`` (Aufträge einschließlich des laufenden, Summe der Größen ihrer Quellen, bei einer Ordner-Folge aller ihrer Tracks;
        ohne Höchstwerte, P40). Ein Auftrag ist eine Folge."""
        alle = self._alle()
        return {"dateien": len(alle), "bytes": sum(a.groesse for a in alle)}

    def folge_zustand(self, serie_id: str, folge: str) -> dict[str, Any] | None:
        """``boxkopie`` des Folge-Objekts (Vertrag W, 14.2): ``{"zustand": wartet|wartet_auf_lautheit|fertig|fehler, "kopie_art"?, "stuecke"?, "bytes"?, "grund"?}``.
        ``None`` bei Folgen ohne Kopie und solange nichts geprüft ist. Nur Store und Schlange (läuft in der Event-Loop)."""
        if self.in_schlange(serie_id, folge):
            return {"zustand": "wartet"}
        k = self.hub.medieninfo.boxkopie(serie_id, folge)
        if k is None:
            return None
        aus: dict[str, Any] = {"zustand": k["zustand"]}
        if k["zustand"] == "fertig":
            aus.update({"kopie_art": k["kopie_art"], "stuecke": k["stuecke"], "bytes": k["bytes"]})
        if k.get("grund"):
            aus["grund"] = k["grund"]
        return aus

    def kopien_von(self, serie_id: str) -> dict[str, int]:
        """Die Folgen dieser Serie mit fertiger Kopie und ihre ``bytes`` für die Auswahl: die Stücke plus 4096 je Stück plus ``stuecke.json`` (HA6.6). Nur Store."""
        aus: dict[str, int] = {}
        for sid, folge in self.hub.medieninfo.boxkopie_folgen(serie_id):
            k = self.hub.medieninfo.boxkopie(sid, folge)
            if k is not None and k["zustand"] == "fertig":
                aus[folge] = plan_modul.kopie_groesse_fuer_auswahl(k["stuecke"], k["bytes"], AUSWAHL_TRACK_BYTES)
        return aus

    def gebrauchte_folgen(self) -> dict[str, set[str]]:
        """Je Serie die Folgen, die ein Tobie braucht (Auslöser 1 und „sofort“ beim Bündeln): ganze Serien und einzelne Folgen aus den Zuordnungen."""
        konfig = self.hub.store.konfig
        aus: dict[str, set[str]] = {}
        for z in ((konfig or {}).get("zuordnungen") or {}).values():
            ziel = z.get("ziel") or {}
            sid = ziel.get("serie")
            info = self.hub.medien.serien.get(sid) if isinstance(sid, str) else None
            if info is None:
                continue
            if ziel.get("typ") == "serie":
                aus.setdefault(sid, set()).update(info.serie.folgen)
            elif ziel.get("typ") == "folge" and isinstance(ziel.get("folge"), str):
                aus.setdefault(sid, set()).add(ziel["folge"])
        return aus

    # --- Kandidaten ---------------------------------------------------------------------------------------------

    def _ist_kandidat(self, serie_id: str, folge: str) -> BoxAuftrag | None:
        """Eine Einzeldatei oder Ordner-Folge, deren Audio-Tracks **alle** mp3 sind und von denen mindestens einer ab ``BOXKOPIE_AB_BYTES`` groß ist (4.2 Schritt 1, Start mit
        Polster 6.1). Eine Ordner-Folge nur, wenn mindestens eine Box ``boxkopie_tracks`` meldet (``darf_tracks``; nur fürs Neu-Anlegen, nie fürs Entfernen). Die Dauer muss **nicht**
        bekannt sein (der Bau misst selbst). Nur Speicher und Store: die Daten kommen aus dem letzten ``stat_folge`` (``SerieInfo.platte``)."""
        info = self.hub.medien.serien.get(serie_id)
        if info is None or folge not in info.serie.folgen:
            return None
        objekt = next((o for o in info.folgen_objekte if o.get("name") == folge), None)
        if objekt is None:
            return None
        pfad = self.hub.medien.pfad_serie(info.ordner)
        if objekt.get("art") == "datei":
            if ffprobe.endung_von(folge) != "mp3":
                return None
            groesse = int(objekt.get("groesse_bytes") or 0)
            # Das Design nennt hier „Dauer bekannt (Medieninfo)“. Nach Wiederherstellen, Verschieben und Zusammenführen fehlt die Dauer aber, bis der Hintergrundlauf sie nachgeholt
            # hat: ein Anstoß fände dann nichts. Der Bau misst die Dauer ohnehin selbst (``ffprobe``, 4.2 Schritt 1) und verwirft, was sich nicht messen lässt.
            if groesse < BOXKOPIE_AB_BYTES:
                return None
            return BoxAuftrag(serie_id, folge, pfad / folge, groesse)
        stat = info.platte.get(folge)
        if objekt.get("art") != "ordner" or stat is None or not stat.vorhanden or not self.darf_tracks:
            return None
        if not stat.nur_mp3 or stat.max_track_bytes < BOXKOPIE_AB_BYTES:  # ein Track kein mp3 oder alle Tracks klein: keine Kopie (Start mit Polster 6.1)
            return None
        return BoxAuftrag(serie_id, folge, pfad / folge, stat.groesse, tracks=[(pfad / folge / n, g) for n, g, _m in stat.signatur], ordner=True)

    # --- Auslöser ----------------------------------------------------------------------------------------------

    def auswahl_geaendert(self) -> None:
        """Auslöser 1 „gebraucht“ (4.1): Nach jeder Rechnung der Auswahl kommen die Folgen, die ein Tobie braucht und noch keine Kopie haben, **vorn** in die Schlange.
        Erst nach dem ersten vollständigen Bestandslauf (dann ist „wiedergefunden“ erledigt; vorher ist der Bestandslauf zuständig, ``tobie`` zuerst)."""
        if self._gestoppt or not self.bestand_gelaufen or not self.darf_neu_anlegen:
            return
        for sid, folgen in self.gebrauchte_folgen().items():
            for f in sorted(folgen):
                self._einreihen_wenn_noetig(sid, f, GEBRAUCHT, vorn=True)

    def neu_einsortiert(self, serie_id: str, folgen: list[str]) -> None:
        """Auslöser 2 „neu einsortiert“ (4.1): im Hintergrund, ein Fehler hält das Einsortieren nie auf. Ohne Fähigkeit oder ohne Box nichts."""
        if self._gestoppt or not folgen or not self.darf_neu_anlegen:
            return
        self._hintergrundaufgabe(self._pruefe_serie_sicher(serie_id, folgen, NEU), "tobibox_boxkopie_neu")

    def anstossen(self, serie_id: str, folgen: list[str] | None = None) -> None:
        """Papierkorb-Wiederherstellen und Verschieben (4.4): die **Platte gilt** („wiedergefunden“, wenn ``stuecke.json`` zur ``quelle`` passt), sonst wird gebaut."""
        if self._gestoppt or not self.darf_neu_anlegen:
            return
        self._hintergrundaufgabe(self._pruefe_serie_sicher(serie_id, folgen, NEU), "tobibox_boxkopie_anstossen")

    def nach_pruefung(self) -> None:
        """Auslöser 4 „veraltet“ (4.4, P44): Nach jeder Prüfung der Freigabe (alle 10 min, beim Start, ``medien/pruefen``) steht ``quelle`` aus dem Store gegen ``stat``
        des Originals. Läuft nur, wenn es Kopien gibt (sonst tut es nichts)."""
        if self._gestoppt or (not self.hub.medieninfo.boxkopie_folgen() and not self._entprellt):
            return
        self._hintergrundaufgabe(self._nach_pruefung(), "tobibox_boxkopie_pruefung")

    async def _nach_pruefung(self) -> None:
        hub = self.hub
        try:
            je_serie: dict[str, list[str]] = {}
            for sid, folge in hub.medieninfo.boxkopie_folgen():
                k = hub.medieninfo.boxkopie(sid, folge)
                if k is not None and k["zustand"] == "fertig":
                    je_serie.setdefault(sid, []).append(folge)
            for sid, folgen in je_serie.items():
                info = hub.medien.serien.get(sid)
                if info is None:
                    continue
                pfad = hub.medien.pfad_serie(info.ordner)
                # Ordner-Folgen: im Speicher gegen die Signatur aus ``stat_folge`` (kein Plattenzugriff, GH-2); Einzeldateien wie bisher mit ``stat``
                im_speicher = {f for f in folgen if (hub.medieninfo.boxkopie(sid, f) or {}).get("kopie_art") == plan_modul.KOPIE_ART_TRACKS}
                stats = await hub.hass.async_add_executor_job(
                    lambda p=pfad, fl=[f for f in folgen if f not in im_speicher]: {f: lese_fassung(p / f) for f in fl}
                )
                stats.update({f: fassung_aus_stat(info.platte.get(f)) for f in im_speicher})
                for f in folgen:
                    k = hub.medieninfo.boxkopie(sid, f)
                    if k is None or k["zustand"] != "fertig" or stats[f] is None:
                        continue  # Original nicht da: das Löschen der Folge selbst räumt auf; hier nichts
                    if not fassung_passt(stats[f], k["quelle"]):
                        if not self._ruhig((sid, f), stats[f]):
                            _LOGGER.debug("Box-Kopie %s/%s: das Original ändert sich noch, die Kopie bleibt bis zur nächsten Prüfung", sid, f)
                            self._entprellt.add((sid, f))
                            continue
                        _LOGGER.info("Box-Kopie %s/%s: das Original hat sich geändert, die Kopie wird neu gebaut", sid, f)
                        self._entprellt.discard((sid, f))
                        self.folge_weg(sid, f, info.ordner, neu_bauen=True)
            await self._pruefe_nochmal()
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("Prüfung der Box-Kopien fehlgeschlagen")

    async def _pruefe_nochmal(self) -> None:
        """Nach der Prüfung der Freigabe: Folgen mit Fehler, deren Original sich geändert hat (CP2-4), deren Pause nach ``original_aendert_sich`` oder 6 h um ist, und Ordner-Folgen,
        deren Änderung vorhin noch nicht ruhig war (CP2-3), prüft ``_pruefe_serie`` noch einmal. Ein Fehler ohne Versuch in diesem Start überlässt es dem Bestandslauf."""
        hub = self.hub
        offen: dict[str, list[str]] = {}
        for schluessel in sorted(self._entprellt):
            offen.setdefault(schluessel[0], []).append(schluessel[1])
        self._entprellt.clear()
        if self.darf_neu_anlegen:
            for sid, folge in hub.medieninfo.boxkopie_folgen():
                k = hub.medieninfo.boxkopie(sid, folge)
                info = hub.medien.serien.get(sid)
                if k is None or k["zustand"] != "fehler" or info is None or folge not in info.serie.folgen or (sid, folge) not in self._versucht:
                    continue
                if not self._fehler_gesperrt((sid, folge), k, fassung_aus_stat(info.platte.get(folge))) and folge not in offen.get(sid, ()):
                    offen.setdefault(sid, []).append(folge)
        for sid, folgen in offen.items():
            await self._pruefe_serie_sicher(sid, folgen, VERALTET_AUSLOESER)

    # --- Bestandslauf (Auslöser 3) ------------------------------------------------------------------------------

    def _plane_bestand(self, verzoegerung_s: float) -> None:
        if self._gestoppt or self._bestand_abbruch is not None or (self._bestand_task is not None and not self._bestand_task.done()):
            return
        self._bestand_abbruch = self.hub.plane(verzoegerung_s, self._bestand_timer)

    def _bestand_pausiert(self) -> None:
        """Der Bestandslauf pausiert (Eingang oder Prüfung läuft) oder kann gerade nicht: er plant sich **aus dem eigenen Task** neu. ``_plane_bestand`` täte das nicht
        (sein Schutz sieht den noch laufenden Task, B-241). ``_bestand_offen`` bleibt als Rückfall: ``fortsetzen`` (alle 10 min) stößt ihn sonst wieder an."""
        self._bestand_offen = True
        if not self._gestoppt and self._bestand_abbruch is None:
            self._bestand_abbruch = self.hub.plane(BOXKOPIE_BESTAND_WARTEN_S, self._bestand_timer)

    async def _bestand_timer(self, _jetzt: Any) -> None:
        self._bestand_abbruch = None
        if self._gestoppt or (self._bestand_task is not None and not self._bestand_task.done()):
            return
        self._bestand_task = self.hub.hass.async_create_background_task(self.bestandslauf(), "tobibox_boxkopie_bestand")

    async def bestandslauf(self) -> None:
        """Ein Hintergrundlauf über alle langen Einzeldateien ohne gültige Kopie (Auslöser 3). Reihenfolge: Folgen, die ein Tobie braucht, dann Serien in der Auswahl,
        dann der Rest. Er **pausiert**, solange der Eingang sortiert oder ``medien/pruefen`` läuft (HA9.6). Ohne Fähigkeit oder ohne Box tut er nichts."""
        hub = self.hub
        if self._gestoppt:
            return
        if not self.darf_neu_anlegen:
            self._bestand_offen = True  # ``status_gesehen`` stößt ihn beim Übergang an; ``fortsetzen`` ist der Rückfall (ein leerer Lauf alle 10 min kostet nichts)
            return
        if hub.eingang.laeuft or hub.medien.pruefung_laeuft:
            _LOGGER.info("Bestandslauf pausiert (Eingang/Prüfung)")
            self._bestand_pausiert()
            return
        if hub.medien.geprueft_am is None:
            self._bestand_offen = True  # die Freigabe war beim Start nicht erreichbar: ``fortsetzen`` nach der nächsten gelungenen Prüfung
            return
        self._bestand_offen = False
        tracks_vorher = self.darf_tracks
        _LOGGER.info("Bestandslauf beginnt")
        try:
            self._aufgeraeumt = True
            await self._raeume_auf()
            gebraucht = self.gebrauchte_folgen()
            in_auswahl = hub.auswahl.serien_in_auswahl()
            reihe = sorted(hub.medien.serien, key=lambda sid: (0 if sid in gebraucht else 1 if sid in in_auswahl else 2, sid))
            for sid in reihe:
                if self._gestoppt:
                    return
                if not self.darf_neu_anlegen:
                    self._bestand_offen = True  # wie am Anfang: Anstoß über ``status_gesehen`` oder ``fortsetzen``
                    return
                if hub.eingang.laeuft or hub.medien.pruefung_laeuft:
                    _LOGGER.info("Bestandslauf pausiert (Eingang/Prüfung)")
                    self._bestand_pausiert()  # beginnt später von vorn (wiedergefundene Kopien sind dann schnell erledigt)
                    return
                info = hub.medien.serien.get(sid)
                if info is None:
                    continue
                folgen = sorted(info.serie.folgen, key=lambda f: (0 if f in gebraucht.get(sid, ()) else 1))
                try:
                    await self._pruefe_serie(sid, folgen, BESTAND, gebraucht=gebraucht.get(sid, set()))
                except OSError as err:
                    # eine nicht lesbare Serie hält die übrigen nicht auf (CH-4); ``fortsetzen`` holt sie nach der nächsten gelungenen Prüfung nach
                    _LOGGER.info("Box-Kopien für %s nicht geprüft: %s", sid, err)
                    self._bestand_offen = True
            self.bestand_gelaufen = True
            _LOGGER.info("Bestandslauf fertig (%d Serien)", len(reihe))
            hub.auswahl.anfordern()
            if self.darf_tracks and not tracks_vorher and self._bestand_abbruch is None and not self._gestoppt:
                # eine Box hat ``boxkopie_tracks`` erst während des Laufs gemeldet: die Serien, die der Lauf schon hinter sich hatte, kennen ihre Ordner-Folgen noch nicht als Kandidaten
                # (``status_gesehen`` konnte keinen zweiten Lauf planen, solange dieser lief): ein zweiter Lauf holt sie sofort nach (CP2-5)
                self._bestand_abbruch = hub.plane(0, self._bestand_timer)
        except asyncio.CancelledError:
            raise
        except OSError as err:
            _LOGGER.info("Bestandslauf der Box-Kopien unterbrochen: %s", err)
            self._bestand_offen = True
        except Exception:
            _LOGGER.exception("Bestandslauf der Box-Kopien fehlgeschlagen")

    async def _pruefe_serie_sicher(self, serie_id: str, folgen: list[str] | None, ausloeser: str) -> None:
        try:
            await self._pruefe_serie(serie_id, folgen, ausloeser)
        except asyncio.CancelledError:
            raise
        except OSError as err:
            _LOGGER.info("Box-Kopien für %s nicht geprüft: %s", serie_id, err)
        except Exception:
            _LOGGER.exception("Box-Kopien für %s nicht geprüft", serie_id)

    async def _pruefe_serie(self, serie_id: str, folgen: list[str] | None, ausloeser: str, gebraucht: set[str] | None = None) -> None:
        """Für die langen Einzeldateien dieser Serie: Platte lesen („wiedergefunden“), Kopien ohne passendes Original aus ``kopien`` nehmen, sonst in die Schlange.
        Wirft ``OSError``, wenn der Serien-Ordner nicht lesbar ist (NAS weg)."""
        hub = self.hub
        info = hub.medien.serien.get(serie_id)
        if info is None:
            return
        kandidaten = [(f, a) for f in (folgen if folgen is not None else info.serie.folgen) if (a := self._ist_kandidat(serie_id, f)) is not None]
        if not kandidaten:
            return
        gebraucht = gebraucht if gebraucht is not None else self.gebrauchte_folgen().get(serie_id, set())
        pfad = hub.medien.pfad_serie(info.ordner)
        befund = await hub.hass.async_add_executor_job(lese_befund, pfad, [f for f, _ in kandidaten])
        geaendert = False
        for f, auftrag in kandidaten:
            fassung, doc = befund[f]
            if fassung is None:
                continue  # das Original ist weg: die Prüfung der Freigabe räumt die Folge auf
            store = hub.medieninfo.boxkopie(serie_id, f)
            passt = doc is not None and fassung_passt(fassung, doc["quelle"])
            if passt and ist_alter_schnitt(doc, self.faehig.kodieren, BOXKOPIE_KBIT, BOXKOPIE_MONO_KBIT):
                passt = False  # B-212: nur geschnittene Kopie (``kbit`` null), HA kann jetzt kodieren: neu bauen über den Bestandslauf (``folge_weg``, Schlange)
                _LOGGER.info("Box-Kopie %s/%s: nur geschnitten (B-212), wird neu kodiert", serie_id, f)
            if passt:
                self._entprellt.discard((serie_id, f))
                if store is None or store["zustand"] != "fertig" or not fassung_passt(fassung, store["quelle"]) or store.get("kopie_art") != doc["kopie_art"]:
                    self._merke_fertig(serie_id, f, doc, store)
                    geaendert = True
                continue
            if not self._ruhig((serie_id, f), fassung):
                self._entprellt.add((serie_id, f))  # die Ordner-Folge wächst noch (Upload): nichts löschen, nichts bauen; die nächste Prüfung der Freigabe sieht wieder nach (CP2-3)
                continue
            self._entprellt.discard((serie_id, f))
            if (store is not None and store["zustand"] == "fertig") or doc is not None:
                # die Kopie ist veraltet, kaputt oder fehlt: zuerst aus ``kopien`` nehmen, dann löschen, dann neu bauen (4.4)
                self.folge_weg(serie_id, f, info.ordner, neu_bauen=True, erzwingen=True)
                continue
            if self._fehler_gesperrt((serie_id, f), store, fassung):
                continue  # fester Fehler: erst wieder bei geänderter Fassung oder „neu erzeugen“ (S3-B2, CP2-1); sonst beim Start einmal, danach alle 6 h (15 min nach ``original_aendert_sich``)
            if self._einreihen(auftrag, vorn=f in gebraucht, ausloeser=GEBRAUCHT if f in gebraucht else ausloeser):
                geaendert = True
        if geaendert:
            hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})

    @staticmethod
    def _ist_endgueltig(store: dict[str, Any] | None, fassung: Fassung | None = None) -> bool:
        """Ein Fehler, der nur an der Fassung des Originals hängt (``FESTE_GRUENDE``: ``kein_mp3``, ``zu_lang``, ``vbr_ohne_lame``, ``kodieren_fehlgeschlagen`` aus der Untersuchung
        der Tracks), gilt für die Fassung, an der er festgestellt wurde (``bytes``, ``mtime_ns``, bei einer Ordner-Folge die Liste der Tracks): kein Neuversuch nach 6 h oder beim
        Start, erst bei einer anderen Fassung oder mit „neu erzeugen“ (S3-B2, CP2-1). ``name_zu_lang`` hängt am Namen der Folge, der sich nie ändert (eine Umbenennung ist eine neue
        Folge). Ohne ``fassung`` (nur Speicher) genügt der Grund. Ein Eintrag ohne Fassung im Store (``mtime_ns`` 0: ein Aussetzer von ffmpeg oder NAS) ist nie endgültig."""
        if store is None or store["zustand"] != "fehler":
            return False
        grund = store.get("grund")
        if grund == NAME_ZU_LANG:
            return True
        if grund not in FESTE_GRUENDE:
            return False
        quelle = store.get("quelle") or {}
        if grund == KODIEREN_FEHLGESCHLAGEN and not quelle.get("mtime_ns"):
            return False
        return fassung is None or fassung_passt(fassung, quelle)

    @staticmethod
    def _fassung_geaendert(store: dict[str, Any], fassung: Fassung | None) -> bool:
        """Hat der Fehler eine Fassung im Store (``mtime_ns`` nicht 0), und das Original sieht inzwischen anders aus? Dann lohnt ein neuer Versuch sofort (CP2-4)."""
        quelle = store.get("quelle") or {}
        return fassung is not None and bool(quelle.get("mtime_ns")) and not fassung_passt(fassung, quelle)

    def _fehler_gesperrt(self, schluessel: tuple[str, str], store: dict[str, Any] | None, fassung: Fassung | None) -> bool:
        """``True``: für diese Folge gibt es jetzt keinen neuen Versuch. Das gilt für einen festen Fehler (``_ist_endgueltig``; ``vbr_ohne_lame`` nur, solange ``ffmpeg`` kein
        ``libmp3lame`` kann) und für einen Fehler, der in diesem Start schon versucht wurde und nicht fällig ist (6 h, nach ``original_aendert_sich`` 15 min). Eine geänderte
        Fassung hebt die zweite Sperre auf (die erste gilt nur für die Fassung ohnehin)."""
        if store is None or store["zustand"] != "fehler":
            return False
        if self._ist_endgueltig(store, fassung) and not (store.get("grund") == VBR_OHNE_LAME and self.faehig.kodieren):
            return True
        if self._fassung_geaendert(store, fassung):
            return False
        return schluessel in self._versucht and not self._wiederholung_faellig(store)

    @staticmethod
    def _wiederholung_faellig(store: dict[str, Any]) -> bool:
        z = parse_iso(store.get("zeit"))
        pause = BOXKOPIE_VERALTET_PAUSE_S if store.get("grund") == ORIGINAL_AENDERT_SICH else BOXKOPIE_WIEDERHOLEN_S
        return z is None or (jetzt() - z).total_seconds() >= pause

    def _ruhig(self, schluessel: tuple[str, str], fassung: Fassung | None) -> bool:
        """Entprellen (CP2-3): eine Ordner-Folge, in die noch kopiert wird, hat bei jeder Prüfung eine andere Signatur. Ihre Änderung zählt erst, wenn die größte Änderungszeit
        ``BOXKOPIE_RUHE_S`` zurückliegt oder dieselbe Signatur schon so lange zuvor gesehen wurde (zwei gleiche Prüfungen). Einzeldateien und unbekannte Fassungen: immer ruhig."""
        if fassung is None or fassung.art != "ordner":
            return True
        jetzt_m = time.monotonic()
        alt = self._gesehen.get(schluessel)
        if alt is None or alt[0] != fassung.signatur:
            self._gesehen[schluessel] = alt = (fassung.signatur, jetzt_m)
        return time.time() - fassung.mtime_ns / 1e9 >= BOXKOPIE_RUHE_S or jetzt_m - alt[1] >= BOXKOPIE_RUHE_S

    def _merke_fertig(self, serie_id: str, folge: str, doc: dict[str, Any], vorher: dict[str, Any] | None) -> None:
        """„Wiedergefunden“ (3.1): ein gültiges ``stuecke.json`` mit passender ``quelle`` wird in den Store übernommen; ``grund`` bleibt, wenn der Store ihn kannte."""
        self.hub.medieninfo.setze_boxkopie(
            serie_id,
            folge,
            "fertig",
            _store_quelle(doc),
            kopie_art=doc["kopie_art"],
            stuecke=len(doc["stuecke"]),
            bytes_=plan_modul.gesamtbytes(doc),
            grund=(vorher or {}).get("grund") if vorher and vorher["zustand"] == "fertig" else None,
        )

    async def _raeume_auf(self) -> None:
        """Waisen und ``@…``-Reste löschen und das HA-Temp leeren (4.4): nur nach gelungener Prüfung der Freigabe (``geprueft_am``), nie bei fehlendem NAS."""
        hub = self.hub
        if hub.medien.geprueft_am is None:
            return
        if self._laeuft is None:
            await hub.hass.async_add_executor_job(lambda: shutil.rmtree(self.tmp_wurzel, ignore_errors=True))
        for sid, info in list(hub.medien.serien.items()):
            async with hub.medien.sperren(sid):  # ``_lege_ab`` trägt den Namen des Zwischenordners vor dem Anlegen in ``_zwischen`` ein, ``raeume_serie_auf`` prüft ihn erst beim Löschen
                n = await hub.hass.async_add_executor_job(
                    raeume_serie_auf, hub.medien.pfad_serie(info.ordner), set(info.serie.folgen), lambda name, sid=sid: (sid, name) in self._zwischen
                )
            if n:
                _LOGGER.info("Box-Kopien aufgeräumt (%s): %s Reste", info.ordner, n)

    # --- Schlange ---------------------------------------------------------------------------------------------------

    def _einreihen_wenn_noetig(self, serie_id: str, folge: str, ausloeser: str, *, vorn: bool) -> None:
        """Nur Speicher und Store: Eine Folge ohne Zustand (oder mit Fehler, der fällig ist) kommt in die Schlange; eine schon wartende wird auf Wunsch nach vorn gezogen."""
        auftrag = self._ist_kandidat(serie_id, folge)
        if auftrag is None:
            return
        store = self.hub.medieninfo.boxkopie(serie_id, folge)
        if store is not None and store["zustand"] == "fertig":  # ein alter Eintrag ``wartet_auf_lautheit`` zählt als Kandidat (P57)
            return
        info = self.hub.medien.serien.get(serie_id)
        fassung = fassung_aus_stat(info.platte.get(folge)) if info is not None else None
        if self._fehler_gesperrt((serie_id, folge), store, fassung):
            return
        if not self._ruhig((serie_id, folge), fassung):
            self._entprellt.add((serie_id, folge))  # die Ordner-Folge wächst noch: die nächste Prüfung der Freigabe sieht wieder nach (CP2-3)
            return
        if self._einreihen(auftrag, vorn=vorn, ausloeser=ausloeser):
            self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})

    def _einreihen(self, auftrag: BoxAuftrag, *, vorn: bool, ausloeser: str | None = None) -> bool:
        """``True``, wenn der Auftrag neu in die Schlange kam. Ein Auftrag, der schon wartet, wird höchstens nach vorn gezogen. **Keine** gemeinsame Sperre mit den Hörkopien (P14)."""
        if ausloeser:
            auftrag.ausloeser = ausloeser
        auftrag.vorn = vorn
        if self._laeuft is not None and self._laeuft.schluessel == auftrag.schluessel and self._halter.get("verwerfen") != auftrag.schluessel:
            return False  # (ein laufender Bau, der gerade verworfen wird, hält einen neuen Auftrag nicht auf)
        vorhanden = next((a for a in self._schlange if a.schluessel == auftrag.schluessel), None)
        if vorhanden is not None:
            if vorn and not vorhanden.vorn:
                self._schlange.remove(vorhanden)
                vorhanden.vorn = True
                self._schlange.insert(sum(1 for a in self._schlange if a.vorn), vorhanden)
            return False
        if vorn:
            self._schlange.insert(sum(1 for a in self._schlange if a.vorn), auftrag)  # hinter die schon vorgezogenen, vor alles andere
        else:
            self._schlange.append(auftrag)
        self._pausiert = False
        self._starte()
        return True

    def _aus_schlange(self, serie_id: str, folge: str) -> None:
        self._schlange[:] = [a for a in self._schlange if a.schluessel != (serie_id, folge)]

    def _starte(self) -> None:
        if self._schlange and not self._pausiert and not self._gestoppt and (self._task is None or self._task.done()):
            self._halter["abgebrochen"] = False
            self._task = self.hub.hass.async_create_background_task(self._arbeite(), "tobibox_boxkopie")

    async def _arbeite(self) -> None:
        """Eine Datei zugleich."""
        hub = self.hub
        while self._schlange and not self._pausiert and not self._gestoppt:
            if not self.darf_neu_anlegen:
                self._schlange.clear()  # Voraussetzung weg: nichts Neues bauen; der Bestandslauf reiht später wieder ein (P21: Bestehendes bleibt)
                return
            auftrag = self._schlange.pop(0)
            if auftrag.ordner and not self.darf_tracks:
                continue  # keine Box meldet mehr ``boxkopie_tracks``: Ordner-Folgen werden nicht neu angelegt (Start mit Polster 6.6); der Bestandslauf reiht später wieder ein
            auftrag.laeuft = True
            self._halter["verwerfen"] = None
            self._laeuft = auftrag
            erg: BauErgebnis
            try:
                if hub.medieninfo.boxkopie_bytes_summe() >= BOXKOPIE_KONTINGENT_BYTES:
                    erg = BauErgebnis("fehler", KONTINGENT, {"bytes": auftrag.groesse, "mtime_ns": 0})
                else:
                    erg = await hub.hass.async_add_executor_job(
                        baue_kopie,
                        auftrag,
                        self.faehig,
                        hub.pfade.medien,
                        self.tmp_wurzel,
                        self._halter,
                    )
                if erg.zustand == "fertig":
                    erg = await self._lege_ab(auftrag, erg)
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.exception("Box-Kopie für %s/%s nicht gebaut", auftrag.serie_id, auftrag.folge)
                erg = BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, {"bytes": auftrag.groesse, "mtime_ns": 0})
            finally:
                self._laeuft = None
                auftrag.laeuft = False
            if erg.zustand == WEG:
                if self._halter.get("abgebrochen"):
                    return
                _LOGGER.info("Box-Kopien pausiert: die Freigabe ist nicht erreichbar")
                self._schlange.insert(0, auftrag)  # bleibt vorn; ``fortsetzen()`` nimmt sie wieder auf
                self._pausiert = True
                return
            self._versucht.add(auftrag.schluessel)
            self._merke_ergebnis(auftrag, erg)

    async def _lege_ab(self, auftrag: BoxAuftrag, erg: BauErgebnis) -> BauErgebnis:
        """Ablegen (4.2 Schritt 6, HA4): das Kopieren aufs NAS **ohne** Serien-Sperre in einen Zwischenordner, unter der Sperre nur das Prüfen und Umbenennen (CP2-10);
        danach das Temp-Verzeichnis löschen. Ist die Folge inzwischen weg, wird verworfen; hat sich das Original geändert, ist es ``VERALTET``."""
        hub = self.hub
        assert erg.arbeit is not None and erg.doc is not None
        sid = auftrag.serie_id
        neu: Path | None = None
        name = f"{auftrag.folge}@{secrets.token_hex(4)}"
        self._zwischen.add((sid, name))  # vor dem Anlegen: ``_raeume_auf`` lässt den Zwischenordner in Ruhe
        halter = self._halter

        def stopp() -> str | None:
            gestoppt = _stop(halter)
            return gestoppt.zustand if gestoppt else None

        try:
            info = hub.medien.serien.get(sid)
            if info is None or auftrag.folge not in info.serie.folgen:
                return BauErgebnis(VERWORFEN)
            serie_pfad = hub.medien.pfad_serie(info.ordner)
            neu = serie_pfad / BOXKOPIE_ORDNER / name
            try:
                vor = await hub.hass.async_add_executor_job(kopiere_vor, serie_pfad, auftrag.folge, erg.arbeit, erg.doc, name, stopp)
            except OSError as err:
                if not await hub.hass.async_add_executor_job(serie_pfad.is_dir):
                    return BauErgebnis(VERWORFEN)  # der Serien-Ordner ist während des Kopierens weg (gelöscht, zusammengeführt)
                return await self._ablege_fehler(err, erg)
            if isinstance(vor, str):
                return BauErgebnis(vor)
            async with hub.medien.sperren(sid):
                info = hub.medien.serien.get(sid)
                if info is None or auftrag.folge not in info.serie.folgen:
                    return BauErgebnis(VERWORFEN)
                try:
                    ausgang = await hub.hass.async_add_executor_job(veroeffentliche, hub.medien.pfad_serie(info.ordner), auftrag.folge, neu, erg.doc)
                    if ausgang is None:
                        self._abgelegt[auftrag.schluessel] = time.monotonic()  # noch unter der Sperre: ein älterer Löschauftrag sieht es (``_loesche``, CH-5)
                except OSError as err:
                    return await self._ablege_fehler(err, erg)
            return erg if ausgang is None else BauErgebnis(ausgang)  # ``VERALTET`` oder ``VERWORFEN``
        finally:
            self._zwischen.discard((sid, name))
            weg = [erg.arbeit] + ([neu] if neu is not None else [])
            await hub.hass.async_add_executor_job(lambda: [shutil.rmtree(p, ignore_errors=True) for p in weg])

    async def _ablege_fehler(self, err: OSError, erg: BauErgebnis) -> BauErgebnis:
        if err.errno in (errno.ENOSPC, errno.EDQUOT):
            return BauErgebnis("fehler", KEIN_SPEICHER, erg.quelle)
        ok = await self.hub.hass.async_add_executor_job(self.hub.pfade.medien.is_dir)
        return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, erg.quelle) if ok else BauErgebnis(WEG)

    def _merke_ergebnis(self, auftrag: BoxAuftrag, erg: BauErgebnis) -> None:
        hub = self.hub
        sid, folge = auftrag.schluessel
        info = hub.medien.serien.get(sid)
        if info is None or folge not in info.serie.folgen or erg.zustand == VERWORFEN:
            return  # die Folge ist inzwischen weg: nichts merken (das Aufräumen entfernt Reste)
        if erg.zustand == VERALTET:
            n = self._veraltet.get(auftrag.schluessel, 0) + 1
            self._veraltet[auftrag.schluessel] = n
            if n < VERALTET_MAX:
                self._einreihen(auftrag, vorn=auftrag.vorn, ausloeser=VERALTET_AUSLOESER)  # das Original wurde während des Baus ersetzt: noch einmal
                return
            # es ändert sich dauernd (Upload, Tagging): Rückzug, neuer Versuch erst nach ``BOXKOPIE_WIEDERHOLEN_S`` (P18, CH-10)
            self._veraltet.pop(auftrag.schluessel, None)
            _LOGGER.warning("Box-Kopie für %s/%s: das Original ändert sich laufend, neuer Versuch später", sid, folge)
            hub.medieninfo.setze_boxkopie(sid, folge, "fehler", {"bytes": auftrag.groesse, "mtime_ns": 0}, grund=ORIGINAL_AENDERT_SICH)
            self._plane_wiederholen()
            hub.emit("medien", "serien_geaendert", {"serie_ids": [sid]})
            return
        self._veraltet.pop(auftrag.schluessel, None)
        quelle = erg.quelle or {"bytes": auftrag.groesse, "mtime_ns": 0}
        if erg.zustand == "fertig":
            assert erg.doc is not None
            hub.medieninfo.setze_boxkopie(
                sid,
                folge,
                "fertig",
                _store_quelle(erg.doc),
                kopie_art=erg.doc["kopie_art"],
                stuecke=len(erg.doc["stuecke"]),
                bytes_=plan_modul.gesamtbytes(erg.doc),
                grund=OHNE_LAUTHEIT if erg.ohne_lautheit else None,
            )
        else:
            _LOGGER.warning("Box-Kopie für %s/%s fehlgeschlagen: %s", sid, folge, erg.grund)
            if erg.grund == KODIEREN_FEHLGESCHLAGEN and not erg.fest:
                quelle = {"bytes": quelle.get("bytes", 0), "mtime_ns": 0}  # ein Aussetzer, keine Eigenschaft des Originals: ohne Fassung im Store, also wie bisher nach 6 h wieder (CP2-1)
            hub.medieninfo.setze_boxkopie(sid, folge, "fehler", quelle, grund=erg.grund or KODIEREN_FEHLGESCHLAGEN)
            if erg.grund not in (KEIN_MP3, NAME_ZU_LANG):
                self._plane_wiederholen()
        hub.emit("medien", "serien_geaendert", {"serie_ids": [sid]})

    def _plane_wiederholen(self) -> None:
        """Nach einem Fehler: neuer Versuch nach 6 h (ein Bestandslauf, der nur fällige Fehler wieder einreiht)."""
        if self._gestoppt or self._wiederholen_abbruch is not None:
            return

        async def erneut(_jetzt: Any) -> None:
            self._wiederholen_abbruch = None
            self._plane_bestand(0)

        self._wiederholen_abbruch = self.hub.plane(BOXKOPIE_WIEDERHOLEN_S, erneut)

    # --- Änderungen in HA (4.4, E8, P15, P29) ---------------------------------------------------------------------

    def folge_weg(self, serie_id: str, folge: str, serien_ordner: str, *, neu_bauen: bool = False, erzwingen: bool = False) -> None:
        """Die Kopie einer Folge gilt nicht mehr (Löschen, Verschieben, „Anders einsortieren“, Original ersetzt). **Synchron und nur Store**, weil die Aufrufer die
        Serien-Sperre schon halten: Der Store-Eintrag fällt weg, damit die Auswahl die Folge **sofort** aus ``kopien`` nimmt (nie gebündelt, nie von einer
        Voraussetzung abhängig). ``.box/<folge>/`` löscht ein eigener Lauf erst ``BOXKOPIE_LOESCH_FRIST_S`` **nachdem** die Auswahl ohne die Folge veröffentlicht ist.
        ``neu_bauen``: danach wird die Kopie neu gebaut (Original veraltet). Ohne Store-Eintrag, Auftrag und Eintrag in ``kopien`` ist nichts zu tun (HA wie vor dem
        Schneller Start), außer mit ``erzwingen`` (eine ungültige Kopie liegt auf der Platte)."""
        if not (erzwingen or self.hat_kopie(serie_id, folge)):
            return
        self._verwirf_laufenden(serie_id, folge)
        self.hub.medieninfo.loesche_boxkopie(serie_id, folge)
        self._aus_schlange(serie_id, folge)
        auftrag_neu = next((l for l in self._loeschungen if (l.serie_id, l.folge) == (serie_id, folge)), None)
        if auftrag_neu is not None:
            auftrag_neu.neu_bauen = auftrag_neu.neu_bauen or neu_bauen
            return
        self._loeschungen.append(_Loeschung(serie_id, folge, serien_ordner, neu_bauen))
        self.hub.auswahl.anfordern()  # die Auswahl rechnet (5 s gebündelt wie jede Änderung der Bibliothek); ``nach_puback`` löst die Frist aus
        self._pruefe_loeschungen()

    def _verwirf_laufenden(self, serie_id: str, folge: str | None = None) -> None:
        """Baut ``_arbeite`` gerade diese Folge (``folge = None``: eine Folge dieser Serie), hört der Bau auf: Marke in ``halter``, die ``baue_kopie`` vor jedem Schritt prüft (``_stop``),
        und der laufende Prozess wird beendet. Das Ergebnis ist ``VERWORFEN``, nichts wird gemerkt (CP2-2)."""
        lauf = self._laeuft
        if lauf is None or lauf.serie_id != serie_id or (folge is not None and lauf.folge != folge):
            return
        self._halter["verwerfen"] = lauf.schluessel
        proc = self._halter.get("prozess")
        if proc is not None:
            _beende(proc)

    def hat_kopie(self, serie_id: str, folge: str) -> bool:
        """Gibt es für diese Folge etwas, das ``folge_weg`` aufräumen müsste (Store, Auftrag, Eintrag in ``kopien``, Löschauftrag)? Nur Speicher und Store (CH-9)."""
        return (
            self.hub.medieninfo.boxkopie(serie_id, folge) is not None
            or self.in_schlange(serie_id, folge)
            or self._in_kopien_veroeffentlicht(serie_id, folge)
            or any((l.serie_id, l.folge) == (serie_id, folge) for l in self._loeschungen)
        )

    def _in_kopien_veroeffentlicht(self, serie_id: str, folge: str) -> bool:
        v = self.hub.auswahl.veroeffentlicht
        return v is not None and any(e["serie"] == serie_id and folge in (e.get("kopien") or ()) for e in v["eintraege"])

    def nach_puback(self) -> None:
        """Die Auswahl ist mit PUBACK bestätigt (``Auswahl._nachsenden``): Löschaufträge, deren Folge nicht mehr in ``kopien`` steht, starten ihre Frist (P29)."""
        self._pruefe_loeschungen()

    def _pruefe_loeschungen(self, spaet: bool = False) -> None:
        if self._gestoppt:
            return
        for job in list(self._loeschungen):
            if job.gestartet:
                continue
            frei = not self.hub.auswahl.ausstehend and not self._in_kopien_veroeffentlicht(job.serie_id, job.folge)
            if spaet and not frei and time.monotonic() - job.seit >= BOXKOPIE_LOESCH_SPAETESTENS_S:
                frei = True  # Rückfall: die Auswahl wird nicht mehr veröffentlicht (z. B. gesperrt); die Box fällt ohne ``stuecke.json`` aufs Original zurück
            if not frei:
                continue
            job.gestartet = True

            async def lauf(_jetzt: Any, j: _Loeschung = job) -> None:
                await self._loesche(j)

            job.abbruch = self.hub.plane(BOXKOPIE_LOESCH_FRIST_S, lauf)

    async def _loesche(self, job: _Loeschung) -> None:
        hub = self.hub
        with contextlib.suppress(ValueError):
            self._loeschungen.remove(job)
        try:
            async with hub.medien.sperren(job.serie_id):
                k = hub.medieninfo.boxkopie(job.serie_id, job.folge)
                if k is not None and k["zustand"] == "fertig":
                    return  # inzwischen ist eine neue Kopie fertig (Folge zurückgeholt): sie bleibt
                if self._abgelegt.get((job.serie_id, job.folge), 0.0) > job.seit:
                    return  # seit dem Auftrag wurde eine neue Kopie abgelegt (der Store kennt sie noch nicht): nicht die alte, also nicht löschen (CH-5)
                pfad = hub.pfade.medien / job.ordner / BOXKOPIE_ORDNER / job.folge
                await hub.hass.async_add_executor_job(loesche_kopie, pfad)
        except asyncio.CancelledError:
            raise
        except OSError as err:
            _LOGGER.warning("Box-Kopie %s nicht gelöscht: %s (das Aufräumen beim nächsten Start holt es nach)", job.folge, err)
        if job.neu_bauen and not self._gestoppt and self.darf_neu_anlegen:
            await self._pruefe_serie_sicher(job.serie_id, [job.folge], VERALTET_AUSLOESER)

    def serie_weg(self, serie_id: str) -> None:
        """Die Serie geht in den Papierkorb (samt ``.box/``, ``data-model.md`` 9): Aufträge und Store-Einträge entfallen. Synchron, nur Speicher und Store."""
        self._schlange[:] = [a for a in self._schlange if a.serie_id != serie_id]
        self._verwirf_laufenden(serie_id)
        for sid, folge in self.hub.medieninfo.boxkopie_folgen(serie_id):
            self.hub.medieninfo.loesche_boxkopie(sid, folge)

    async def serie_box_entfernen(self, serie_pfad: Path, serie_id: str) -> None:
        """Zusammenführen (4.4): die Quell-Serie wird **vor dem Papierkorb** von ``.box/`` bereinigt (sonst wandert sie in den Papierkorb und zählt dort mit). Der
        Aufrufer hält die Serien-Sperre. Die Auswahl nimmt die Serie ohnehin ganz heraus (``sicher_entfernt``); ohne ``stuecke.json`` holt die Box das Original."""
        for sid, folge in self.hub.medieninfo.boxkopie_folgen(serie_id):
            self.hub.medieninfo.loesche_boxkopie(sid, folge)
        self._schlange[:] = [a for a in self._schlange if a.serie_id != serie_id]
        self._verwirf_laufenden(serie_id)
        try:
            await self.hub.hass.async_add_executor_job(loesche_box_ordner, serie_pfad)
        except OSError as err:
            _LOGGER.warning("Box-Kopien von %s nicht gelöscht: %s", serie_pfad.name, err)

    # --- Befehl 45 (Variante für Box-Kopien, 4.5) -------------------------------------------------------------------

    async def neu_erzeugen(self, serie_id: str | None) -> int:
        """Befehl 45 mit ``kopie = "box"``: Zustand ``fehler`` oder ``wartet_auf_lautheit`` (mit ``serie_id``: die Folgen dieser Serie, sonst alle mit Zustand ``fehler``):
        HA nimmt die Folge aus ``kopien``, löscht ``.box/<folge>/`` und die Marke und baut neu. Gibt die Zahl der Folgen zurück."""
        hub = self.hub
        if not self.verfuegbar:
            return 0
        if serie_id is not None:
            hub.medien.finde(serie_id)
        eingereiht = 0
        for sid, folge in hub.medieninfo.boxkopie_folgen(serie_id):
            k = hub.medieninfo.boxkopie(sid, folge)
            info = hub.medien.serien.get(sid)
            if k is None or info is None or folge not in info.serie.folgen:
                continue
            if k["zustand"] == "fehler" or (serie_id is not None and k["zustand"] == "wartet_auf_lautheit"):
                self._versucht.discard((sid, folge))
                self.folge_weg(sid, folge, info.ordner, neu_bauen=True)
                eingereiht += 1
        return eingereiht
