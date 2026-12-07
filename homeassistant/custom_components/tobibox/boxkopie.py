"""Box-Kopien für lange Einzeldateien (Schneller Start, S2; ``docs/designs/schneller-start.md`` 3 bis 5.1 und 8; Vertrag W, 14.1, 14.2, 14.8, 14.10 und Befehl 45).

Eine Folge aus genau einer langen mp3-Datei (ab ``BOXKOPIE_AB_BYTES``) bekommt eine **Box-Kopie**: neu kodiert (128 kbit/s) und in Stücke geteilt, im Serien-Ordner
unter ``.box/<Name der Folge>/`` mit der Beschreibung ``stuecke.json``. Die Box holt und spielt die Stücke statt des Originals und fängt nach dem ersten Stück an.
HA selbst (Bibliothek, Reinhören, Hörstellen, Kapitelanzeige, „Gehört“) arbeitet weiter mit dem **Original**.

* **Schlange** ``boxkopie``: eigene Warteschlange, **ohne** gemeinsame Sperre mit den Hörkopien (E2, P14), eine Datei zugleich, ``nice`` und Speichergrenze wie dort.
* **Voraussetzungen** (4.1) gelten nur fürs **Neu-Anlegen**: ffmpeg kann es (E7) und mindestens eine Box meldet ``boxkopie`` (R6). Ohne beides tut dieses Modul nichts
  (HA verhält sich wie vor dem Schneller Start). Aus ``kopien`` fällt eine Folge nur aus fachlichem Grund, nie, weil eine Voraussetzung kurz fehlt (P21).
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
from typing import TYPE_CHECKING, Any

from . import boxkopie_plan as plan_modul
from . import dateien, ffprobe
from .boxkopie_plan import (
    Faehigkeiten,
    baue_ffmpeg_befehl,
    baue_pausen_befehl,
    baue_stuecke,
    braucht_pausen,
    kbit_fuer,
    lese_faehigkeiten,
    lese_pausen,
    plane_schnitte,
    plausibel,
    pruefe_stuecke,
)
from .const import (
    AUSWAHL_TRACK_BYTES,
    BOXKOPIE_AB_BYTES,
    BOXKOPIE_BESCHREIBUNG,
    BOXKOPIE_BESTAND_VERZOEGERUNG_S,
    BOXKOPIE_BESTAND_WARTEN_S,
    BOXKOPIE_CBR_TOLERANZ,
    BOXKOPIE_GROESSE_TOLERANZ,
    BOXKOPIE_KBIT,
    BOXKOPIE_KODIEREN_FAKTOR,
    BOXKOPIE_KONTINGENT_BYTES,
    BOXKOPIE_LAUTHEIT_MAX_S,
    BOXKOPIE_LAUTHEIT_WARTE_S,
    BOXKOPIE_LOESCH_FRIST_S,
    BOXKOPIE_LOESCH_SPAETESTENS_S,
    BOXKOPIE_MESSEN_ZEITGRENZE_S,
    BOXKOPIE_MONO_KBIT,
    BOXKOPIE_NUR_SCHNEIDEN_KBIT,
    BOXKOPIE_ORDNER,
    BOXKOPIE_PAUSE_DB,
    BOXKOPIE_PAUSE_MIN_S,
    BOXKOPIE_PAUSEN_FAKTOR,
    BOXKOPIE_PRUEFUNG_ZEITGRENZE_S,
    BOXKOPIE_SUMME_TOLERANZ_S,
    BOXKOPIE_WIEDERHOLEN_S,
    BOXKOPIE_ZEIT_SOCKEL_S,
    DAUER_DECKEL_S,
    HOERKOPIE_NICE,
    HOERKOPIE_SPEICHER_BYTES,
    MEDIENINFO_ZEITGRENZE_S,
)
from .util import jetzt, jetzt_iso, parse_iso

if TYPE_CHECKING:
    from .hub import Hub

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
    """Eine Folge in der Schlange."""

    serie_id: str
    folge: str
    quelle: Path
    groesse: int
    ausloeser: str = BESTAND
    vorn: bool = False
    laeuft: bool = False

    @property
    def schluessel(self) -> tuple[str, str]:
        return (self.serie_id, self.folge)


@dataclass
class BauErgebnis:
    """Ausgang von ``baue_kopie``: ``fertig``, ``fehler``, ``wartet_auf_lautheit`` oder ``WEG``."""

    zustand: str
    grund: str | None = None
    quelle: dict[str, Any] | None = None
    arbeit: Path | None = None
    doc: dict[str, Any] | None = None
    ohne_lautheit: bool = False


def _statistik(pfad: Path) -> tuple[int, int] | None:
    try:
        st = pfad.stat()
    except OSError:
        return None
    return st.st_size, st.st_mtime_ns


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


def _ergebnis_aus_oserror(err: OSError, medien: Path) -> BauErgebnis:
    if err.errno in (errno.ENOSPC, errno.EDQUOT):
        return BauErgebnis("fehler", KEIN_SPEICHER)
    return BauErgebnis(WEG) if not medien.is_dir() else BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN)


def baue_kopie(
    auftrag: BoxAuftrag,
    faehig: Faehigkeiten,
    medien: Path,
    tmp_wurzel: Path,
    halter: dict[str, Any],
    ohne_lautheit_ok: bool,
) -> BauErgebnis:
    """Synchron (Executor): Schritte 1 bis 5 von 4.2. Prüfen, Schnittstellen finden, **ein** ``ffmpeg``-Lauf mit ``segment``, Messen mit ``ffprobe``,
    Plausibilität, ``stuecke.json`` bauen. Gebaut wird in ``tmp_wurzel`` (HA-Temp), nicht auf dem NAS; ``arbeit`` ist der Ordner mit den Stücken.
    ``WEG``, wenn die Freigabe nicht erreichbar ist."""
    arbeit: Path | None = None
    quelle_dict: dict[str, Any] | None = None
    try:
        if not medien.is_dir():
            return BauErgebnis(WEG)
        if len(auftrag.folge.encode("utf-8")) + NAME_ZUSATZ_BYTES > NAME_MAX_BYTES:
            return BauErgebnis("fehler", NAME_ZU_LANG, {"bytes": auftrag.groesse, "mtime_ns": 0})  # ``<folge>@alt<kennung>`` passt nicht in einen Dateinamen (CH-10)
        stat = _statistik(auftrag.quelle)
        if stat is None:
            return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, {"bytes": 0, "mtime_ns": 0})
        groesse, mtime_ns = stat
        quelle_dict = {"bytes": groesse, "mtime_ns": mtime_ns}
        if faehig.programm is None or faehig.ffprobe is None:
            return BauErgebnis("fehler", FFMPEG_FEHLT, quelle_dict)
        probe = ffprobe.probe_datei(auftrag.quelle, "mp3", zeitlimit=MEDIENINFO_ZEITGRENZE_S, programm=faehig.ffprobe)
        if probe.status != ffprobe.OK or not probe.hat_audio or probe.dauer_s is None or not probe.dauer_s > 0:
            return BauErgebnis(WEG) if not medien.is_dir() else BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle_dict)
        dauer = float(probe.dauer_s)
        quelle_dict["dauer_s"] = round(dauer, 3)
        if (probe.codec or "").lower() != "mp3":
            return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle_dict)
        if dauer > DAUER_DECKEL_S:
            return BauErgebnis("fehler", ZU_LANG, quelle_dict)
        # Lautheit (4.3): ohne ReplayGain-Tags des Originals wird gewartet; nach 24 h ohne gebaut
        tags: dict[str, str] = {}
        gain = probe.tags.get("replaygain_track_gain")
        peak = probe.tags.get("replaygain_track_peak")
        if gain:
            tags["REPLAYGAIN_TRACK_GAIN"] = gain
            if peak:
                tags["REPLAYGAIN_TRACK_PEAK"] = peak
        elif not ohne_lautheit_ok:
            return BauErgebnis("wartet_auf_lautheit", None, quelle_dict)
        # CBR oder VBR (P55): nur CBR wird nur geschnitten. Ohne Xing-/Info-Kopf schätzt ``ffprobe`` die Dauer aus den ersten Rahmen: dann misst das Dekodieren die
        # wahre Dauer, und eine Abweichung über ``BOXKOPIE_CBR_TOLERANZ`` heißt VBR. Die gemessene Dauer gilt dann auch für den Schnittplan.
        kopfart = lese_kopfart(auftrag.quelle)
        exakt = None
        if kopfart is None:
            exakt = messe_dekodiert(faehig.programm, auftrag.quelle, halter, _zeitgrenze(dauer, BOXKOPIE_PAUSEN_FAKTOR))
            if halter.get("abgebrochen") or not medien.is_dir():
                return BauErgebnis(WEG)
            if exakt is None or not exakt > 0:
                return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle_dict)
        cbr = plan_modul.ist_cbr(kopfart, dauer, exakt, BOXKOPIE_CBR_TOLERANZ)
        if exakt is not None:
            dauer = exakt
            quelle_dict["dauer_s"] = round(dauer, 3)
        if not cbr and not faehig.kodieren:
            return BauErgebnis("fehler", VBR_OHNE_LAME, quelle_dict)  # ohne ``libmp3lame`` bekommt ein VBR-Original keine Kopie: MPD kennt die Dauer der Stücke nicht
        kbit = kbit_fuer(probe.kanaele, probe.bit_rate, faehig.kodieren, BOXKOPIE_NUR_SCHNEIDEN_KBIT, BOXKOPIE_KBIT, BOXKOPIE_MONO_KBIT, cbr)
        kodieren = kbit is not None
        geschaetzt = int(dauer * kbit * 125) if kbit is not None else groesse
        try:
            tmp_wurzel.mkdir(parents=True, exist_ok=True)
            if dateien.freier_platz(tmp_wurzel) < geschaetzt * 1.2 or dateien.freier_platz(auftrag.quelle.parent) < geschaetzt * 1.2:
                return BauErgebnis("fehler", KEIN_SPEICHER, quelle_dict)
        except OSError as err:
            return _ergebnis_aus_oserror(err, medien)
        # Schnittstellen (Schritt 2): ein ``silencedetect``-Lauf, wo der Plan Pausen braucht
        kapitel = plan_modul.bereinige_kapitel_liste(probe.kapitel, dauer) if len(probe.kapitel) >= 2 else []
        pausen = []
        if braucht_pausen(kapitel if len(kapitel) >= 2 else None, dauer):
            rc, fehler = _laufe(
                baue_pausen_befehl(faehig.programm, auftrag.quelle, BOXKOPIE_PAUSE_DB, BOXKOPIE_PAUSE_MIN_S), halter, _zeitgrenze(dauer, BOXKOPIE_PAUSEN_FAKTOR)
            )
            if halter.get("abgebrochen") or not medien.is_dir():
                return BauErgebnis(WEG)
            if rc is None:
                return BauErgebnis("fehler", ZEITGRENZE, quelle_dict)
            if rc != 0:
                return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle_dict)
            pausen = lese_pausen(fehler.decode("utf-8", "replace"), dauer)
        plan = plane_schnitte(dauer, kapitel if len(kapitel) >= 2 else None, pausen, kodieren)
        # Schritt 3: kodieren und schneiden in einem Lauf
        arbeit = tmp_wurzel / f"{auftrag.serie_id}-{secrets.token_hex(4)}"
        arbeit.mkdir(parents=True)
        breit = len(plan.stuecke) >= 1000
        befehl = baue_ffmpeg_befehl(faehig.programm, auftrag.quelle, arbeit, plan.schnitt_zeiten, kbit, tags, breit=breit)
        rc, _fehler = _laufe(befehl, halter, _zeitgrenze(dauer, BOXKOPIE_KODIEREN_FAKTOR))
        if halter.get("abgebrochen") or not medien.is_dir():
            shutil.rmtree(arbeit, ignore_errors=True)
            return BauErgebnis(WEG)
        if rc is None:
            shutil.rmtree(arbeit, ignore_errors=True)
            return BauErgebnis("fehler", ZEITGRENZE, quelle_dict)
        dateinamen = sorted(p.name for p in arbeit.iterdir() if p.is_file() and p.suffix == ".mp3")
        if rc != 0 or not dateinamen:
            shutil.rmtree(arbeit, ignore_errors=True)
            return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle_dict)
        if len(dateinamen) >= 1000 and not breit:
            for i, name in enumerate(dateinamen, 1):  # alle vierstellig (ab 1000 Stücken)
                os.rename(arbeit / name, arbeit / plan_modul.dateiname(i, True))
            dateinamen = [plan_modul.dateiname(i, True) for i in range(1, len(dateinamen) + 1)]
        if len(dateinamen) != len(plan.stuecke):
            _LOGGER.warning("Box-Kopie: %s Stücke statt der geplanten %s (%s)", len(dateinamen), len(plan.stuecke), auftrag.folge)
            shutil.rmtree(arbeit, ignore_errors=True)
            return BauErgebnis("fehler", UNPLAUSIBEL, quelle_dict)
        # Schritt 4: messen mit ffprobe; Plausibilität (HA9.4)
        messungen = []
        for name in dateinamen:
            groesse_stueck = (arbeit / name).stat().st_size
            if kodieren:
                p = ffprobe.probe_datei(arbeit / name, "mp3", zeitlimit=BOXKOPIE_MESSEN_ZEITGRENZE_S, programm=faehig.ffprobe)
                stueck_dauer = p.dauer_s if p.status == ffprobe.OK else None
            else:  # Copy-Zweig: exakt durch Dekodieren (CH-2)
                stueck_dauer = messe_dekodiert(faehig.programm, arbeit / name, halter, _zeitgrenze(dauer, BOXKOPIE_PAUSEN_FAKTOR))
                if halter.get("abgebrochen") or not medien.is_dir():
                    shutil.rmtree(arbeit, ignore_errors=True)
                    return BauErgebnis(WEG)
            if stueck_dauer is None or not stueck_dauer > 0:
                shutil.rmtree(arbeit, ignore_errors=True)
                return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, quelle_dict)
            messungen.append({"datei": name, "dauer_s": float(stueck_dauer), "bytes": groesse_stueck})
        if plausibel(messungen, dauer, kbit, BOXKOPIE_SUMME_TOLERANZ_S, BOXKOPIE_GROESSE_TOLERANZ) is not None:
            shutil.rmtree(arbeit, ignore_errors=True)
            return BauErgebnis("fehler", UNPLAUSIBEL, quelle_dict)
        doc = baue_stuecke(kopie_art=plan.kopie_art, quelle=quelle_dict, kbit=kbit, messungen=messungen, plan=plan)
        probleme = pruefe_stuecke(doc)
        if probleme:
            _LOGGER.warning("Box-Kopie %s: stuecke.json ungültig (%s)", auftrag.folge, "; ".join(probleme[:5]))
            shutil.rmtree(arbeit, ignore_errors=True)
            return BauErgebnis("fehler", UNPLAUSIBEL, quelle_dict)
        return BauErgebnis("fertig", None, quelle_dict, arbeit, doc, ohne_lautheit=not gain)
    except OSError as err:
        if arbeit is not None:
            shutil.rmtree(arbeit, ignore_errors=True)
        erg = _ergebnis_aus_oserror(err, medien)
        erg.quelle = quelle_dict or {"bytes": 0, "mtime_ns": 0}
        return erg


def lege_ab(serie_pfad: Path, folge: str, arbeit: Path, doc: dict[str, Any]) -> str | None:
    """Synchron (Executor, **unter der Serien-Sperre**; 4.2 Schritt 6): prüft, dass Serien-Ordner und Original noch da sind und ``quelle`` stimmt, legt ``.box/`` an (ohne
    ``parents``: ein fehlender Serien-Ordner wird kein Geister-Ordner), kopiert die Stücke nach ``.box/<folge>@<kennung>/``, schreibt ``stuecke.json`` als **letzte** Datei
    und benennt um. Lag dort schon eine Kopie, wird sie vorher zur Seite gelegt und danach gelöscht. ``None`` = abgelegt, sonst ``VERWORFEN`` (Serie oder Original weg)
    oder ``VERALTET`` (das Original hat sich geändert). Wirft ``OSError``."""
    if not serie_pfad.is_dir():
        return VERWORFEN
    stat = _statistik(serie_pfad / folge)
    if stat is None:
        return VERWORFEN
    q = doc["quelle"]
    if stat != (q["bytes"], q["mtime_ns"]):
        return VERALTET
    box = serie_pfad / BOXKOPIE_ORDNER
    box.mkdir(exist_ok=True)  # nur ``.box`` selbst, nie ``parents=True``
    kenn = secrets.token_hex(4)
    neu = box / f"{folge}@{kenn}"
    neu.mkdir()
    try:
        for s in doc["stuecke"]:
            ziel = neu / s["datei"]
            shutil.copyfile(arbeit / s["datei"], ziel)
            if ziel.stat().st_size != s["bytes"]:
                raise OSError(errno.EIO, "Stück nicht vollständig kopiert", str(ziel))
        dateien.schreibe_json_atomar(neu / BOXKOPIE_BESCHREIBUNG, doc)  # als letzte Datei
        ziel_ordner = box / folge
        alt: Path | None = None
        if os.path.lexists(ziel_ordner):
            alt = box / f"{folge}@alt{kenn}"
            os.rename(ziel_ordner, alt)
        os.rename(neu, ziel_ordner)
    except BaseException:
        shutil.rmtree(neu, ignore_errors=True)
        raise
    if alt is not None:
        shutil.rmtree(alt, ignore_errors=True)
    return None


def lese_kopie(serie_pfad: Path, folge: str) -> dict[str, Any] | None:
    """``stuecke.json`` der Kopie, wenn sie gültig ist **und** alle Stücke da sind (Größe wie dort); sonst ``None``. Synchron (Executor)."""
    pfad = serie_pfad / BOXKOPIE_ORDNER / folge
    try:
        doc = dateien.lese_json(pfad / BOXKOPIE_BESCHREIBUNG)
    except (OSError, ValueError):
        return None
    if pruefe_stuecke(doc):
        return None
    for s in doc["stuecke"]:
        st = _statistik(pfad / s["datei"])
        if st is None or st[0] != s["bytes"]:
            return None
    return doc


def lese_befund(serie_pfad: Path, folgen: list[str]) -> dict[str, tuple[tuple[int, int] | None, dict[str, Any] | None]]:
    """Je Folge ``((Größe, mtime_ns) des Originals oder None, gültige stuecke.json oder None)``. Synchron (Executor). Wirft ``OSError`` bei unlesbarem Ordner."""
    if not serie_pfad.is_dir():
        raise OSError(errno.ENOENT, "Serien-Ordner fehlt", str(serie_pfad))
    return {f: (_statistik(serie_pfad / f), lese_kopie(serie_pfad, f)) for f in folgen}


def loesche_kopie(pfad: Path) -> int:
    """Löscht ``.box/<folge>/`` (Ordner) und gibt die Bytes zurück; ``0``, wenn es ihn nicht gibt. Synchron (Executor). ``pfad`` ist **immer** unter einem ``.box``."""
    if pfad.parent.name != BOXKOPIE_ORDNER or not os.path.lexists(pfad):
        return 0
    return dateien.loesche_baum(pfad)


def raeume_serie_auf(serie_pfad: Path, folgen: set[str]) -> int:
    """Waisen (``.box/<name>/`` ohne Folge gleichen Namens in ``serie.folgen``) und Reste (``<folge>@<8 Hex>``, ``<folge>@alt<8 Hex>``) löschen. Synchron (Executor);
    nur nach gelungener Prüfung der Freigabe. Ein Eintrag, dessen Name genau eine bestehende Folge ist, bleibt **immer**, auch mit ``@`` im Namen (CH-1); Reste sind nie
    Folgennamen. Ob ``stuecke.json`` gültig ist, prüft hier niemand: eine kaputte Kopie einer bestehenden Folge behandelt ``_pruefe_serie`` (``erzwingen``)."""
    box = serie_pfad / BOXKOPIE_ORDNER
    try:
        eintraege = list(os.scandir(box))
    except OSError:
        return 0
    n = 0
    for e in eintraege:
        if e.name not in folgen:  # Reste ``<folge>@…`` sind keine Folgennamen, eine Folge ``A@B.mp3`` bleibt (CH-1)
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
        self._bestand_abbruch: Callable[[], None] | None = None
        self._bestand_task: asyncio.Task | None = None
        #: Der Bestandslauf ist in diesem Start mindestens einmal vollständig gelaufen (Auslöser 1 verlässt sich darauf: dann ist „wiedergefunden“ erledigt)
        self.bestand_gelaufen = False
        #: der Bestandslauf wurde unterbrochen (NAS weg) und läuft mit ``fortsetzen`` weiter
        self._bestand_offen = False
        self._lautheit_abbruch: Callable[[], None] | None = None
        self._wiederholen_abbruch: Callable[[], None] | None = None
        self._loeschungen: list[_Loeschung] = []
        self._hintergrund: set[asyncio.Task] = set()
        #: wann ``lege_ab`` zuletzt eine Kopie abgelegt hat (``time.monotonic``): ein älterer Löschauftrag trifft dann nicht mehr die alte Kopie und tut nichts (CH-5)
        self._abgelegt: dict[tuple[str, str], float] = {}
        #: wie oft hintereinander das Original während des Baus ersetzt wurde (CH-10)
        self._veraltet: dict[tuple[str, str], int] = {}
        #: das Aufräumen der Waisen ist in diesem Start gelaufen oder geplant (CH-8)
        self._aufgeraeumt = False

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
        return self.verfuegbar and bool(self.hub.mqtt.boxen_mit("boxkopie"))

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
        for abbruch in (self._bestand_abbruch, self._lautheit_abbruch, self._wiederholen_abbruch, *(l.abbruch for l in self._loeschungen)):
            if abbruch is not None:
                with contextlib.suppress(Exception):
                    abbruch()
        self._bestand_abbruch = self._lautheit_abbruch = self._wiederholen_abbruch = None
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
        if bereit and not self._box_bereit:
            self._box_bereit = True
            self._plane_bestand(BOXKOPIE_BESTAND_VERZOEGERUNG_S if not self.bestand_gelaufen else 0)
            self.hub.auswahl.anfordern()
        elif not bereit:
            self._box_bereit = False

    # --- Zustand (nur Arbeitsspeicher und Store, nie die Platte: läuft in der Event-Loop) ------------------

    def in_schlange(self, serie_id: str, folge: str) -> bool:
        return any(a.schluessel == (serie_id, folge) for a in self._alle())

    def _alle(self) -> list[BoxAuftrag]:
        return ([self._laeuft] if self._laeuft is not None else []) + self._schlange

    def schlange_zaehler(self) -> dict[str, int]:
        """``hello.grenzen.boxkopie_schlange``: ``{"dateien", "bytes"}`` (Aufträge einschließlich des laufenden, Summe der Größen ihrer Quellen; ohne Höchstwerte, P40)."""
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
        """Eine lange Einzeldatei (4.2 Schritt 1): genau eine mp3-Datei ab ``BOXKOPIE_AB_BYTES``. Die Dauer muss **nicht** bekannt sein (der Bau misst selbst). Nur Speicher und Store."""
        info = self.hub.medien.serien.get(serie_id)
        if info is None or folge not in info.serie.folgen:
            return None
        objekt = next((o for o in info.folgen_objekte if o.get("name") == folge), None)
        if objekt is None or objekt.get("art") != "datei" or ffprobe.endung_von(folge) != "mp3":
            return None
        groesse = int(objekt.get("groesse_bytes") or 0)
        # Das Design nennt hier „Dauer bekannt (Medieninfo)“. Nach Wiederherstellen, Verschieben und Zusammenführen fehlt die Dauer aber, bis der Hintergrundlauf sie nachgeholt
        # hat: ein Anstoß fände dann nichts. Der Bau misst die Dauer ohnehin selbst (``ffprobe``, 4.2 Schritt 1) und verwirft, was sich nicht messen lässt.
        if groesse < BOXKOPIE_AB_BYTES:
            return None
        return BoxAuftrag(serie_id, folge, self.hub.medien.pfad_serie(info.ordner) / folge, groesse)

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
        if self._gestoppt or not self.hub.medieninfo.boxkopie_folgen():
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
                stats = await hub.hass.async_add_executor_job(lambda p=pfad, fl=folgen: {f: _statistik(p / f) for f in fl})
                for f in folgen:
                    k = hub.medieninfo.boxkopie(sid, f)
                    if k is None or k["zustand"] != "fertig" or stats[f] is None:
                        continue  # Original nicht da: das Löschen der Folge selbst räumt auf; hier nichts
                    if stats[f] != (k["quelle"]["bytes"], k["quelle"]["mtime_ns"]):
                        _LOGGER.info("Box-Kopie %s/%s: das Original hat sich geändert, die Kopie wird neu gebaut", sid, f)
                        self.folge_weg(sid, f, info.ordner, neu_bauen=True)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("Prüfung der Box-Kopien fehlgeschlagen")

    # --- Bestandslauf (Auslöser 3) ------------------------------------------------------------------------------

    def _plane_bestand(self, verzoegerung_s: float) -> None:
        if self._gestoppt or self._bestand_abbruch is not None or (self._bestand_task is not None and not self._bestand_task.done()):
            return
        self._bestand_abbruch = self.hub.plane(verzoegerung_s, self._bestand_timer)

    async def _bestand_timer(self, _jetzt: Any) -> None:
        self._bestand_abbruch = None
        if self._gestoppt or (self._bestand_task is not None and not self._bestand_task.done()):
            return
        self._bestand_task = self.hub.hass.async_create_background_task(self.bestandslauf(), "tobibox_boxkopie_bestand")

    async def bestandslauf(self) -> None:
        """Ein Hintergrundlauf über alle langen Einzeldateien ohne gültige Kopie (Auslöser 3). Reihenfolge: Folgen, die ein Tobie braucht, dann Serien in der Auswahl,
        dann der Rest. Er **pausiert**, solange der Eingang sortiert oder ``medien/pruefen`` läuft (HA9.6). Ohne Fähigkeit oder ohne Box tut er nichts."""
        hub = self.hub
        if self._gestoppt or not self.darf_neu_anlegen:
            return
        if hub.eingang.laeuft or hub.medien.pruefung_laeuft:
            self._plane_bestand(BOXKOPIE_BESTAND_WARTEN_S)
            return
        if hub.medien.geprueft_am is None:
            self._bestand_offen = True  # die Freigabe war beim Start nicht erreichbar: ``fortsetzen`` nach der nächsten gelungenen Prüfung
            return
        self._bestand_offen = False
        try:
            self._aufgeraeumt = True
            await self._raeume_auf()
            gebraucht = self.gebrauchte_folgen()
            in_auswahl = hub.auswahl.serien_in_auswahl()
            reihe = sorted(hub.medien.serien, key=lambda sid: (0 if sid in gebraucht else 1 if sid in in_auswahl else 2, sid))
            for sid in reihe:
                if self._gestoppt or not self.darf_neu_anlegen:
                    return
                if hub.eingang.laeuft or hub.medien.pruefung_laeuft:
                    self._bestand_offen = False
                    self._plane_bestand(BOXKOPIE_BESTAND_WARTEN_S)  # pausiert, beginnt später von vorn (wiedergefundene Kopien sind dann schnell erledigt)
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
            hub.auswahl.anfordern()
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
            stat, doc = befund[f]
            if stat is None:
                continue  # das Original ist weg: die Prüfung der Freigabe räumt die Folge auf
            store = hub.medieninfo.boxkopie(serie_id, f)
            passt = doc is not None and (doc["quelle"]["bytes"], doc["quelle"]["mtime_ns"]) == stat
            if passt:
                if store is None or store["zustand"] != "fertig" or store["quelle"] != {k: doc["quelle"][k] for k in ("bytes", "mtime_ns")} | {
                    **({"dauer_s": store["quelle"]["dauer_s"]} if "dauer_s" in store["quelle"] else {})
                }:
                    self._merke_fertig(serie_id, f, doc, store)
                    geaendert = True
                continue
            if (store is not None and store["zustand"] == "fertig") or doc is not None:
                # die Kopie ist veraltet, kaputt oder fehlt: zuerst aus ``kopien`` nehmen, dann löschen, dann neu bauen (4.4)
                self.folge_weg(serie_id, f, info.ordner, neu_bauen=True, erzwingen=True)
                continue
            if store is not None and store["zustand"] == "fehler" and (serie_id, f) in self._versucht and not self._wiederholung_faellig(store):
                continue  # ein Fehler wird beim Start einmal, danach alle 6 h neu versucht
            if self._einreihen(auftrag, vorn=f in gebraucht, ausloeser=GEBRAUCHT if f in gebraucht else ausloeser):
                geaendert = True
        if geaendert:
            hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})

    @staticmethod
    def _wiederholung_faellig(store: dict[str, Any]) -> bool:
        z = parse_iso(store.get("zeit"))
        return z is None or (jetzt() - z).total_seconds() >= BOXKOPIE_WIEDERHOLEN_S

    def _merke_fertig(self, serie_id: str, folge: str, doc: dict[str, Any], vorher: dict[str, Any] | None) -> None:
        """„Wiedergefunden“ (3.1): ein gültiges ``stuecke.json`` mit passender ``quelle`` wird in den Store übernommen; ``grund`` bleibt, wenn der Store ihn kannte."""
        self.hub.medieninfo.setze_boxkopie(
            serie_id,
            folge,
            "fertig",
            {"bytes": doc["quelle"]["bytes"], "mtime_ns": doc["quelle"]["mtime_ns"], "dauer_s": doc["quelle"]["dauer_s"]},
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
            async with hub.medien.sperren(sid):  # ``lege_ab`` hält dieselbe Sperre: ein ``@``-Ordner im Entstehen wird nie gelöscht
                n = await hub.hass.async_add_executor_job(raeume_serie_auf, hub.medien.pfad_serie(info.ordner), set(info.serie.folgen))
            if n:
                _LOGGER.info("Box-Kopien aufgeräumt (%s): %s Reste", info.ordner, n)

    # --- Schlange ---------------------------------------------------------------------------------------------------

    def _einreihen_wenn_noetig(self, serie_id: str, folge: str, ausloeser: str, *, vorn: bool) -> None:
        """Nur Speicher und Store: Eine Folge ohne Zustand (oder mit Fehler, der fällig ist) kommt in die Schlange; eine schon wartende wird auf Wunsch nach vorn gezogen."""
        auftrag = self._ist_kandidat(serie_id, folge)
        if auftrag is None:
            return
        store = self.hub.medieninfo.boxkopie(serie_id, folge)
        if store is not None and store["zustand"] in ("fertig", "wartet_auf_lautheit"):
            return
        if store is not None and store["zustand"] == "fehler" and (serie_id, folge) in self._versucht and not self._wiederholung_faellig(store):
            return
        if self._einreihen(auftrag, vorn=vorn, ausloeser=ausloeser):
            self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})

    def _einreihen(self, auftrag: BoxAuftrag, *, vorn: bool, ausloeser: str | None = None) -> bool:
        """``True``, wenn der Auftrag neu in die Schlange kam. Ein Auftrag, der schon wartet, wird höchstens nach vorn gezogen. **Keine** gemeinsame Sperre mit den Hörkopien (P14)."""
        if ausloeser:
            auftrag.ausloeser = ausloeser
        auftrag.vorn = vorn
        if self._laeuft is not None and self._laeuft.schluessel == auftrag.schluessel:
            return False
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

    def _ohne_lautheit_erlaubt(self, serie_id: str, folge: str) -> bool:
        k = self.hub.medieninfo.boxkopie(serie_id, folge)
        if k is None or k["zustand"] != "wartet_auf_lautheit":
            return False
        z = parse_iso(k.get("zeit"))
        return z is not None and (jetzt() - z).total_seconds() >= BOXKOPIE_LAUTHEIT_MAX_S

    async def _arbeite(self) -> None:
        """Eine Datei zugleich."""
        hub = self.hub
        while self._schlange and not self._pausiert and not self._gestoppt:
            if not self.darf_neu_anlegen:
                self._schlange.clear()  # Voraussetzung weg: nichts Neues bauen; der Bestandslauf reiht später wieder ein (P21: Bestehendes bleibt)
                return
            auftrag = self._schlange.pop(0)
            auftrag.laeuft = True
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
                        self._ohne_lautheit_erlaubt(*auftrag.schluessel),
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
        """Ablegen unter der Serien-Sperre (4.2 Schritt 6, HA4); danach das Temp-Verzeichnis löschen. Ist die Folge inzwischen weg, wird verworfen."""
        hub = self.hub
        assert erg.arbeit is not None and erg.doc is not None
        try:
            async with hub.medien.sperren(auftrag.serie_id):
                info = hub.medien.serien.get(auftrag.serie_id)
                if info is None or auftrag.folge not in info.serie.folgen:
                    return BauErgebnis(VERWORFEN)
                try:
                    ausgang = await hub.hass.async_add_executor_job(lege_ab, hub.medien.pfad_serie(info.ordner), auftrag.folge, erg.arbeit, erg.doc)
                    if ausgang is None:
                        self._abgelegt[auftrag.schluessel] = time.monotonic()  # noch unter der Sperre: ein älterer Löschauftrag sieht es (``_loesche``, CH-5)
                except OSError as err:
                    if err.errno in (errno.ENOSPC, errno.EDQUOT):
                        return BauErgebnis("fehler", KEIN_SPEICHER, erg.quelle)
                    ok = await hub.hass.async_add_executor_job(hub.pfade.medien.is_dir)
                    return BauErgebnis("fehler", KODIEREN_FEHLGESCHLAGEN, erg.quelle) if ok else BauErgebnis(WEG)
            if ausgang == VERALTET:
                return BauErgebnis(VERALTET)
            if ausgang is not None:
                return BauErgebnis(VERWORFEN)
            return erg
        finally:
            await hub.hass.async_add_executor_job(lambda: shutil.rmtree(erg.arbeit, ignore_errors=True))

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
                {k: erg.doc["quelle"][k] for k in ("bytes", "mtime_ns", "dauer_s")},
                kopie_art=erg.doc["kopie_art"],
                stuecke=len(erg.doc["stuecke"]),
                bytes_=plan_modul.gesamtbytes(erg.doc),
                grund=OHNE_LAUTHEIT if erg.ohne_lautheit else None,
            )
        elif erg.zustand == "wartet_auf_lautheit":
            hub.medieninfo.setze_boxkopie(sid, folge, "wartet_auf_lautheit", quelle)
            self._plane_lautheit()
        else:
            _LOGGER.warning("Box-Kopie für %s/%s fehlgeschlagen: %s", sid, folge, erg.grund)
            hub.medieninfo.setze_boxkopie(sid, folge, "fehler", quelle, grund=erg.grund or KODIEREN_FEHLGESCHLAGEN)
            self._plane_wiederholen()
        hub.emit("medien", "serien_geaendert", {"serie_ids": [sid]})

    def _plane_lautheit(self) -> None:
        """Neuer Versuch nach 20 min für alle, die auf die Lautstärke-Messung warten (4.3)."""
        if self._gestoppt or self._lautheit_abbruch is not None:
            return

        async def erneut(_jetzt: Any) -> None:
            self._lautheit_abbruch = None
            for sid, folge in self.hub.medieninfo.boxkopie_folgen():
                k = self.hub.medieninfo.boxkopie(sid, folge)
                if k is not None and k["zustand"] == "wartet_auf_lautheit":
                    auftrag = self._ist_kandidat(sid, folge)
                    if auftrag is not None:
                        self._einreihen(auftrag, vorn=False, ausloeser=BESTAND)

        self._lautheit_abbruch = self.hub.plane(BOXKOPIE_LAUTHEIT_WARTE_S, erneut)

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
        self.hub.medieninfo.loesche_boxkopie(serie_id, folge)
        self._aus_schlange(serie_id, folge)
        auftrag_neu = next((l for l in self._loeschungen if (l.serie_id, l.folge) == (serie_id, folge)), None)
        if auftrag_neu is not None:
            auftrag_neu.neu_bauen = auftrag_neu.neu_bauen or neu_bauen
            return
        self._loeschungen.append(_Loeschung(serie_id, folge, serien_ordner, neu_bauen))
        self.hub.auswahl.anfordern()  # die Auswahl rechnet (5 s gebündelt wie jede Änderung der Bibliothek); ``nach_puback`` löst die Frist aus
        self._pruefe_loeschungen()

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
        for sid, folge in self.hub.medieninfo.boxkopie_folgen(serie_id):
            self.hub.medieninfo.loesche_boxkopie(sid, folge)

    async def serie_box_entfernen(self, serie_pfad: Path, serie_id: str) -> None:
        """Zusammenführen (4.4): die Quell-Serie wird **vor dem Papierkorb** von ``.box/`` bereinigt (sonst wandert sie in den Papierkorb und zählt dort mit). Der
        Aufrufer hält die Serien-Sperre. Die Auswahl nimmt die Serie ohnehin ganz heraus (``sicher_entfernt``); ohne ``stuecke.json`` holt die Box das Original."""
        for sid, folge in self.hub.medieninfo.boxkopie_folgen(serie_id):
            self.hub.medieninfo.loesche_boxkopie(sid, folge)
        self._schlange[:] = [a for a in self._schlange if a.serie_id != serie_id]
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
