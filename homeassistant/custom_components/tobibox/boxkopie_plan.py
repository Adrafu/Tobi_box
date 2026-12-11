"""Box-Kopie: die reinen Teile (Schneller Start, S2; ``docs/designs/schneller-start.md`` 3.1, 4.2, 9; ``data-model.md`` 5).

Alles hier rechnet nur: keine Dateien, kein Hub, keine Uhr. Das macht den Schnittplan (Kapitel, Pausen, Copy-Zweig), die Argumentliste für ``ffmpeg``, das Auswerten
der Ausgabe von ``silencedetect`` und der Selbstprüfung sowie ``stuecke.json`` (bauen und prüfen) einzeln testbar. Der Dienst mit Schlange, Executor und Store steht in
``boxkopie.py``.
"""

from __future__ import annotations

import math
import os
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from . import const as _c
from .namen import natuerlicher_schluessel

# Die Werte stehen mit ihren Namen in diesem Modul, damit Tests sie (``monkeypatch``) senken können.
BOXKOPIE_ERSTES_STUECK_S = _c.BOXKOPIE_ERSTES_STUECK_S
BOXKOPIE_STUECK_S = _c.BOXKOPIE_STUECK_S
BOXKOPIE_FENSTER_ERSTES_S = _c.BOXKOPIE_FENSTER_ERSTES_S
BOXKOPIE_FENSTER_S = _c.BOXKOPIE_FENSTER_S
BOXKOPIE_FENSTER_WEIT_S = _c.BOXKOPIE_FENSTER_WEIT_S
BOXKOPIE_FENSTER_COPY_S = _c.BOXKOPIE_FENSTER_COPY_S
BOXKOPIE_LETZTES_MIN_S = _c.BOXKOPIE_LETZTES_MIN_S
BOXKOPIE_ABSTAND_MIN_S = _c.BOXKOPIE_ABSTAND_MIN_S
BOXKOPIE_KAPITEL_MIN_S = _c.BOXKOPIE_KAPITEL_MIN_S
BOXKOPIE_ERSTES_KAPITEL_MAX_S = _c.BOXKOPIE_ERSTES_KAPITEL_MAX_S
BOXKOPIE_KAPITEL_TEILEN_S = _c.BOXKOPIE_KAPITEL_TEILEN_S

KOPIE_ART_KAPITEL = "kapitel"
KOPIE_ART_ABSCHNITTE = "abschnitte"
KOPIE_ART_TRACKS = "tracks"  # Ordner-Folge (Start mit Polster 6.2)
KOPIE_ARTEN = _c.KOPIE_ARTEN  # die Liste steht in ``const`` (GH-5)
START_TOLERANZ_S = 0.5  # ``data-model.md`` 5 (P49)
TRACK_TOLERANZ_S = 2.0  # ``data-model.md`` 5: die Stücke eines Quell-Tracks ergeben seine Dauer ± 2 s (wie ``kopie.TRACK_TOLERANZ_S`` auf der Box)

# Gründe für ``hello.grenzen.boxkopie_grund`` (P51)
GRUND_KEIN_FFPROBE = "kein_ffprobe"
GRUND_KEIN_SEGMENT = "kein_segment"
GRUND_KEIN_SILENCEDETECT = "kein_silencedetect"
GRUND_NUR_SCHNEIDEN = "nur_schneiden"


# --------------------------------------------------------------------------
# Selbstprüfung von ffmpeg (E7)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Faehigkeiten:
    """Was das ``ffmpeg`` und ``ffprobe`` von HA können (E7). ``verfuegbar`` = Fähigkeit ``boxkopie`` (P51)."""

    programm: str | None = None
    ffprobe: str | None = None
    #: ``libmp3lame`` mit der Option ``reservoir``: neu kodieren; sonst nur schneiden (Copy-Zweig)
    kodieren: bool = False
    segment: bool = False
    silencedetect: bool = False

    @property
    def verfuegbar(self) -> bool:
        return self.programm is not None and self.ffprobe is not None and self.segment and self.silencedetect

    @property
    def grund(self) -> str | None:
        """``null`` = voll möglich; ``kein_ffprobe``, ``kein_segment``, ``kein_silencedetect`` = Fähigkeit fehlt; ``nur_schneiden`` = Fähigkeit da, aber ohne Kodieren."""
        if self.ffprobe is None:
            return GRUND_KEIN_FFPROBE
        if self.programm is None or not self.segment:
            return GRUND_KEIN_SEGMENT
        if not self.silencedetect:
            return GRUND_KEIN_SILENCEDETECT
        return None if self.kodieren else GRUND_NUR_SCHNEIDEN

    def protokoll(self) -> str:
        return (
            f"ffmpeg={self.programm or 'fehlt'} ffprobe={self.ffprobe or 'fehlt'} libmp3lame+reservoir={'ja' if self.kodieren else 'nein'} "
            f"segment={'ja' if self.segment else 'nein'} silencedetect={'ja' if self.silencedetect else 'nein'} "
            f"-> Box-Kopien {'möglich' if self.verfuegbar else 'nicht möglich'}{'' if self.grund is None else f' ({self.grund})'}"
        )


def _namen_aus_liste(text: str) -> set[str]:
    """Die Namen aus der Ausgabe von ``-encoders``, ``-filters`` oder ``-muxers``: Zeilen ``<Flags> <Name>[,<Name>] <Beschreibung>``."""
    namen: set[str] = set()
    for zeile in text.splitlines():
        teile = zeile.split()
        if len(teile) >= 2 and re.fullmatch(r"[A-Z.]+", teile[0]) and not teile[1].startswith("="):
            namen.update(n for n in teile[1].split(",") if n)
    return namen


def lese_faehigkeiten(
    programm: str | None, ffprobe: str | None, encoders: str, filters: str, muxers: str, lame_hilfe: str
) -> Faehigkeiten:
    """Wertet die Ausgaben der Selbstprüfung aus (E7). Leere Ausgaben gelten als „kann es nicht“."""
    if programm is None:
        return Faehigkeiten(None, ffprobe)
    lame = "libmp3lame" in _namen_aus_liste(encoders) and re.search(r"(?m)^\s*-reservoir\b", lame_hilfe) is not None
    return Faehigkeiten(
        programm=programm,
        ffprobe=ffprobe,
        kodieren=lame,
        segment="segment" in _namen_aus_liste(muxers),
        silencedetect="silencedetect" in _namen_aus_liste(filters),
    )


# --------------------------------------------------------------------------
# Pausen (silencedetect)
# --------------------------------------------------------------------------

_RE_STILLE_START = re.compile(r"silence_start:\s*(-?\d+(?:\.\d+)?)")
_RE_STILLE_ENDE = re.compile(r"silence_end:\s*(-?\d+(?:\.\d+)?)")


@dataclass(frozen=True)
class Pause:
    start: float
    ende: float

    @property
    def mitte(self) -> float:
        return (self.start + self.ende) / 2

    @property
    def laenge(self) -> float:
        return self.ende - self.start


def baue_pausen_befehl(programm: str, quelle: str | os.PathLike[str], db: int | float, min_s: float) -> list[str]:
    """Der ``silencedetect``-Lauf: ``-v info`` (die Pausen stehen auf stderr), kein Bild, nirgends hin ausgeben."""
    return [
        programm,
        "-nostdin",
        "-nostats",
        "-v",
        "info",
        "-protocol_whitelist",
        "file",
        "-f",
        "mp3",
        "-i",
        f"file:{os.path.abspath(os.fspath(quelle))}",
        "-map",
        "0:a:0",
        "-vn",
        "-af",
        f"silencedetect=noise={db}dB:d={min_s}",
        "-f",
        "null",
        "-",
    ]


def lese_pausen(stderr: str, dauer_s: float) -> list[Pause]:
    """Die Pausen aus stderr von ``silencedetect`` (eigene Auswertung, HA8.7). Eine Pause ohne Ende reicht bis ``dauer_s``."""
    pausen: list[Pause] = []
    offen: float | None = None
    for zeile in stderr.splitlines():
        if "silencedetect" not in zeile:
            continue
        a = _RE_STILLE_START.search(zeile)
        if a:
            offen = max(0.0, float(a.group(1)))
            continue
        e = _RE_STILLE_ENDE.search(zeile)
        if e and offen is not None:
            ende = min(float(e.group(1)), dauer_s)
            if ende > offen:
                pausen.append(Pause(offen, ende))
            offen = None
    if offen is not None and dauer_s > offen:
        pausen.append(Pause(offen, dauer_s))
    return pausen


# --------------------------------------------------------------------------
# Schnittplan (4.2)
# --------------------------------------------------------------------------


def finde_schnitt(marke: float, pausen: Sequence[Pause], fenster: float, *, copy: bool = False) -> float | None:
    """Die Mitte der Pause, die **am nächsten** an der Marke liegt (Fenster ±``fenster``); sonst im Fenster ±120 s die längste Pause. Ohne Pause: ``None``.

    Im Copy-Zweig (``copy``, P27) gilt zusätzlich ein Suchfenster von ±300 s (die nächste Pause); ``None``, wenn auch dort keine liegt: dann lässt der Aufrufer
    die Marke aus (kein harter Schnitt). Beim Neu-Kodieren schneidet der Aufrufer bei ``None`` hart an der Marke."""
    nahe = [p for p in pausen if abs(p.mitte - marke) <= fenster]
    if nahe:
        return min(nahe, key=lambda p: (abs(p.mitte - marke), p.mitte)).mitte
    weit = [p for p in pausen if abs(p.mitte - marke) <= BOXKOPIE_FENSTER_WEIT_S]
    if weit:
        return max(weit, key=lambda p: (p.laenge, -abs(p.mitte - marke))).mitte
    if copy:
        sehr_weit = [p for p in pausen if abs(p.mitte - marke) <= BOXKOPIE_FENSTER_COPY_S]
        if sehr_weit:
            return min(sehr_weit, key=lambda p: (abs(p.mitte - marke), p.mitte)).mitte
    return None


@dataclass
class Schnitte:
    zeiten: list[float] = field(default_factory=list)
    #: wie viele davon harte Schnitte an der Marke sind (ohne Pause; nur beim Neu-Kodieren)
    hart: int = 0


def teile_bereich(start: float, ende: float, pausen: Sequence[Pause], kodieren: bool, *, erster: bool, nur_erste_marke: bool = False) -> Schnitte:
    """Schnitte **innerhalb** von ``(start, ende)``. Marken: im ersten Bereich der Datei bei 2 min, dann alle 5 min (7, 12, 17 …); sonst ab ``start`` alle 5 min.
    ``nur_erste_marke``: nur die Marke bei 2 min (erstes Kapitel über 3 min, P26). Ein Schnitt hält ``BOXKOPIE_ABSTAND_MIN_S`` Abstand zu den Rändern und zum vorigen
    Schnitt; ein letztes Stück unter ``BOXKOPIE_LETZTES_MIN_S`` fällt weg (der letzte Schnitt entfällt)."""
    schnitte: list[tuple[float, bool]] = []  # (Zeit, hart)
    k = 0
    letzter = start
    while True:
        if erster:
            marke = start + BOXKOPIE_ERSTES_STUECK_S + BOXKOPIE_STUECK_S * k
        else:
            marke = start + BOXKOPIE_STUECK_S * (k + 1)
        fenster = BOXKOPIE_FENSTER_ERSTES_S if (erster and k == 0) else BOXKOPIE_FENSTER_S
        k += 1
        if marke > ende - BOXKOPIE_LETZTES_MIN_S:
            break
        schnitt = finde_schnitt(marke, pausen, fenster, copy=not kodieren)
        hart = False
        if schnitt is None:
            if not kodieren:
                if nur_erste_marke:
                    break
                continue  # Copy-Zweig: die Marke auslassen, kein harter Schnitt (P27)
            schnitt, hart = marke, True
        if schnitt < letzter + BOXKOPIE_ABSTAND_MIN_S or schnitt > ende - BOXKOPIE_ABSTAND_MIN_S:
            if nur_erste_marke:
                break
            continue
        schnitte.append((round(schnitt, 3), hart))
        letzter = schnitt
        if nur_erste_marke:
            break
    if schnitte and ende - schnitte[-1][0] < BOXKOPIE_LETZTES_MIN_S:
        schnitte.pop()  # ein letztes Stück unter 60 s wird an das vorige gehängt
    return Schnitte([z for z, _ in schnitte], sum(1 for _, h in schnitte if h))


@dataclass
class PlanStueck:
    start: float
    ende: float
    titel: str | None = None
    kapitel: int | None = None


@dataclass
class Plan:
    kopie_art: str
    stuecke: list[PlanStueck]
    hart: int = 0

    @property
    def schnitt_zeiten(self) -> list[float]:
        return [s.start for s in self.stuecke[1:]]


def bereinige_kapitel_liste(roh: Sequence[tuple[float, str]], dauer_s: float) -> list[tuple[float, str]]:
    """Eingebettete Kapitel (``Probe.kapitel``): Start auf Tausendstel, ``0 <= start < dauer``, streng aufsteigend."""
    aus: list[tuple[float, str]] = []
    letzter = -1.0
    for start, titel in roh:
        start = round(float(start), 3)
        if start < 0 or start >= dauer_s or start <= letzter:
            continue
        aus.append((start, titel))
        letzter = start
    return aus


def braucht_pausen(kapitel: Sequence[tuple[float, str]] | None, dauer_s: float) -> bool:
    """Braucht der Plan die Pausen (ein ``silencedetect``-Lauf)? Bei Abschnitten immer, bei Kapiteln nur, wenn das erste Stück über 3 min oder eins über 10 min wäre."""
    if not kapitel or len(kapitel) < 2:
        return True
    stuecke = _kapitel_stuecke(kapitel, dauer_s)
    return any(
        (i == 0 and s.ende - s.start > BOXKOPIE_ERSTES_KAPITEL_MAX_S) or s.ende - s.start > BOXKOPIE_KAPITEL_TEILEN_S for i, s in enumerate(stuecke)
    )


def _kapitel_stuecke(kapitel: Sequence[tuple[float, str]], dauer_s: float) -> list[PlanStueck]:
    """Kapitel zu Stücken: erstes Stück beginnt bei 0; ein Kapitel unter ``BOXKOPIE_KAPITEL_MIN_S`` geht ins folgende (Titel und Nummer des **ersten**), ein
    **letztes** unter dieser Länge ins vorige (P26)."""
    liste = bereinige_kapitel_liste(kapitel, dauer_s)
    if len(liste) < 2:
        return []
    starts = [0.0] + [s for s, _ in liste[1:]]
    ends = starts[1:] + [dauer_s]
    n = len(liste)
    stuecke: list[PlanStueck] = []
    i = 0
    while i < n:
        j = i
        while j < n - 1 and ends[j] - starts[j] < BOXKOPIE_KAPITEL_MIN_S:
            j += 1  # kurz: geht ins folgende
        stuecke.append(PlanStueck(starts[i], ends[j], liste[i][1] or None, i + 1))
        i = j + 1
    if len(stuecke) >= 2 and stuecke[-1].ende - stuecke[-1].start < BOXKOPIE_KAPITEL_MIN_S:
        letztes = stuecke.pop()
        stuecke[-1].ende = letztes.ende  # ein letztes Kapitel unter 20 s geht ins vorige
    return stuecke


def braucht_pausen_track(dauer_s: float, erster_der_folge: bool) -> bool:
    """Braucht der Plan für einen Track einer Ordner-Folge die Pausen (``silencedetect``)? Nur, wenn überhaupt eine Marke vor dem letzten Stück liegt: ein Track unter 3 min
    (beim ersten der Folge) bzw. unter 6 min (sonst) wird ein Stück."""
    marke = BOXKOPIE_ERSTES_STUECK_S if erster_der_folge else BOXKOPIE_STUECK_S
    return dauer_s - BOXKOPIE_LETZTES_MIN_S > marke


def plane_track(dauer_s: float, pausen: Sequence[Pause], kodieren: bool, erster_der_folge: bool) -> Plan:
    """Der Plan der Stücke **eines Tracks** einer Ordner-Folge (``kopie_art = tracks``, Start mit Polster 6.2): ID3-Kapitel werden nicht benutzt. Ein Track unter 3 min wird
    ein Stück; sonst Schnitte an Pausen. Nur das **erste Stück der ganzen Folge** hat etwa 2 min (Marke bei 2 min, ``erster_der_folge``), alle weiteren etwa 5 min."""
    schnitte = teile_bereich(0.0, dauer_s, pausen, kodieren, erster=erster_der_folge)
    grenzen = [0.0, *schnitte.zeiten, dauer_s]
    return Plan(KOPIE_ART_TRACKS, [PlanStueck(a, b) for a, b in zip(grenzen, grenzen[1:], strict=False)], schnitte.hart)


def plane_schnitte(dauer_s: float, kapitel: Sequence[tuple[float, str]] | None, pausen: Sequence[Pause], kodieren: bool) -> Plan:
    """Der Plan der Stücke (4.2). Mit mindestens zwei Kapiteln ``kopie_art = kapitel``, sonst ``abschnitte``. ``pausen`` darf leer sein, wo der Plan sie nicht braucht
    (``braucht_pausen``). Für eine Ordner-Folge: ``plane_track``."""
    stuecke = _kapitel_stuecke(kapitel, dauer_s) if kapitel and len(kapitel) >= 2 else []
    if len(stuecke) < 2:
        # Abschnitte: Marken bei 2 min, dann alle 5 min
        schnitte = teile_bereich(0.0, dauer_s, pausen, kodieren, erster=True)
        grenzen = [0.0, *schnitte.zeiten, dauer_s]
        return Plan(KOPIE_ART_ABSCHNITTE, [PlanStueck(a, b) for a, b in zip(grenzen, grenzen[1:], strict=False)], schnitte.hart)
    fertig: list[PlanStueck] = []
    hart = 0
    for i, s in enumerate(stuecke):
        laenge = s.ende - s.start
        teile = Schnitte()
        if i == 0 and laenge > BOXKOPIE_ERSTES_KAPITEL_MAX_S:
            teile = teile_bereich(s.start, s.ende, pausen, kodieren, erster=True, nur_erste_marke=laenge <= BOXKOPIE_KAPITEL_TEILEN_S)
        elif i > 0 and laenge > BOXKOPIE_KAPITEL_TEILEN_S:
            teile = teile_bereich(s.start, s.ende, pausen, kodieren, erster=False)
        hart += teile.hart
        grenzen = [s.start, *teile.zeiten, s.ende]
        for a, b in zip(grenzen, grenzen[1:], strict=False):
            fertig.append(PlanStueck(a, b, s.titel, s.kapitel))
    return Plan(KOPIE_ART_KAPITEL, fertig, hart)


# --------------------------------------------------------------------------
# ffmpeg-Befehl (E3)
# --------------------------------------------------------------------------


def dateiname(nr: int, breit: bool) -> str:
    """``001.mp3`` (drei Stellen); hat die Kopie mindestens 1000 Stücke, heißen alle vierstellig."""
    return f"{nr:04d}.mp3" if breit else f"{nr:03d}.mp3"


def kbit_fuer(kanaele: int | None, kodieren_moeglich: bool, kbit: int, mono_kbit: int) -> int | None:
    """Die Bitrate der Stücke (``None``: nur schneiden). Seit B-212 (Entscheidung Tobias 11.12.) wird **immer neu kodiert** (``kbit``, Mono ``mono_kbit``, HA8.6, ``-reservoir 0``),
    auch bei niedriger Bitrate: Ein Schnitt mit ``-c copy`` behält das Bit-Reservoir des Originals, der Decoder gibt am Anfang jedes Stücks ab Stück 2 rund 40 ms Stille aus
    (das leise Stocken). Nur ohne ``libmp3lame`` (``kodieren_moeglich`` falsch) bleibt der Rückfall „nur schneiden“."""
    if not kodieren_moeglich:
        return None
    return mono_kbit if kanaele == 1 else kbit


def ist_alter_schnitt(doc: Mapping[str, Any], kodieren_moeglich: bool, kbit: int, mono_kbit: int) -> bool:
    """B-212: ``True`` für eine Kopie, die vor der Entscheidung nur geschnitten wurde (``kbit`` ist ``null``), solange HA jetzt neu kodieren kann: sie wird neu gebaut.
    Bei ``tracks`` ist ``kbit`` auch ``null``, wenn Mono- und Stereo-Tracks gemischt neu kodiert wurden; dann liegen alle Stücke bei ``mono_kbit`` oder ``kbit``
    (je 5 % Spielraum) und die Kopie bleibt. Der Vertrag lässt ``kbit`` ``null`` weiter zu, es ändert sich nichts am Format."""
    if not kodieren_moeglich or doc.get("kbit") is not None:
        return False
    if doc.get("kopie_art") != KOPIE_ART_TRACKS:
        return True
    stuecke = doc.get("stuecke") or []
    for st in stuecke:
        try:
            kb = st["bytes"] * 8 / st["dauer_s"] / 1000
        except (KeyError, TypeError, ZeroDivisionError):
            return True
        if not any(abs(kb - soll) <= 0.05 * soll for soll in (kbit, mono_kbit)):
            return True
    return not stuecke


def ist_cbr(kopfart: str | None, geschaetzt_s: float, exakt_s: float | None, toleranz: float) -> bool:
    """P55: CBR, wenn der Kopf der ersten Rahmens ``Info`` (CBR) sagt; ``Xing`` heißt VBR. Ohne Kopf entscheidet die Dauer: weicht die dekodierte Dauer höchstens um
    ``toleranz`` (Anteil) von der ``ffprobe``-Schätzung ab, ist es CBR (bei VBR ohne Kopf schätzt ``ffprobe`` aus den ersten Rahmen und liegt weit daneben)."""
    if kopfart == "cbr":
        return True
    if kopfart == "vbr":
        return False
    if exakt_s is None or not exakt_s > 0:
        return False
    return abs(exakt_s - geschaetzt_s) <= toleranz * exakt_s


def baue_ffmpeg_befehl(
    programm: str,
    quelle: str | os.PathLike[str],
    ziel_ordner: str | os.PathLike[str],
    schnitt_zeiten: Sequence[float],
    kbit: int | None,
    tags: Mapping[str, str],
    *,
    breit: bool = False,
    start_nr: int = 1,
) -> list[str]:
    """Kodieren (oder nur Schneiden) und Teilen in **einem** Lauf (E3): der Muxer ``segment`` schreibt die Stücke ``001.mp3`` … in ``ziel_ordner``.

    * ``-map 0:a:0 -vn -map_metadata -1 -fflags +bitexact``: ein Audiostrom, kein Bild, keine Tags (HA8.1), auch nicht ``encoder=Lavf…``; die ReplayGain-Tags kommen
      **ausdrücklich** je Stück (``tags``, HA1).
    * Kodieren: ``libmp3lame -b:a <kbit>k -reservoir 0`` (jeder Rahmen steht für sich, auch ein harter Schnitt klingt sauber, BX17). Kanäle und Abtastrate bleiben.
      Nur Schneiden (``kbit`` ist ``None``): ``-c copy``.
    * ``-segment_format_options write_xing=0``: kein Xing-Kopf je Stück (der Vorlauf würde an der Grenze Audio abschneiden, HA8.3; gemessen auch im Copy-Zweig rund
      13 ms je Grenze). Die Dauer der Stücke ist deshalb nur beim Kodieren (CBR) aus ``ffprobe`` genau; im Copy-Zweig misst ``boxkopie.messe_dekodiert`` (CH-2); ``-segment_start_number``: die
      Stücke beginnen bei ``001.mp3`` (``start_nr``; bei einer Ordner-Folge zählt es über alle Tracks weiter); ``-reset_timestamps 1``.
    Nie über eine Shell."""
    befehl = [
        programm,
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-f",
        "mp3",
        "-i",
        f"file:{os.path.abspath(os.fspath(quelle))}",
        "-map",
        "0:a:0",
        "-vn",
        "-map_metadata",
        "-1",
    ]
    for schluessel, wert in tags.items():
        befehl += ["-metadata", f"{schluessel}={wert}"]
    befehl += ["-fflags", "+bitexact"]  # kein ``encoder=Lavf…``: keine Tags außer ReplayGain (4.2 Schritt 3, P13)
    if kbit is None:
        befehl += ["-c:a", "copy"]
    else:
        befehl += ["-c:a", "libmp3lame", "-b:a", f"{kbit}k", "-reservoir", "0"]
    befehl += ["-f", "segment"]
    if schnitt_zeiten:
        befehl += ["-segment_times", ",".join(f"{z:.3f}" for z in schnitt_zeiten)]
    else:
        befehl += ["-segment_time", "1000000"]
    befehl += [
        "-segment_start_number",
        str(start_nr),
        "-segment_format",
        "mp3",
        "-segment_format_options",
        "write_xing=0",
        "-reset_timestamps",
        "1",
        f"file:{os.path.join(os.path.abspath(os.fspath(ziel_ordner)), '%04d.mp3' if breit else '%03d.mp3')}",
    ]
    return befehl


# --------------------------------------------------------------------------
# stuecke.json (3.1; ``data-model.md`` 5, Gültigkeit P49)
# --------------------------------------------------------------------------


def baue_stuecke(
    *,
    kopie_art: str,
    quelle: Mapping[str, Any],
    kbit: int | None,
    messungen: Sequence[Mapping[str, Any]],
    plan: Plan | None = None,
) -> dict[str, Any]:
    """Das Dokument ``stuecke.json``. ``messungen``: je Stück ``{"datei", "dauer_s", "bytes"}`` (gemessen); ``start_s`` ist die Summe der **gemessenen** Dauern davor,
    nicht die geplante Schnittstelle (BX14.8). ``plan`` liefert bei ``kapitel`` Titel und Nummer.

    Bei ``tracks`` (Ordner-Folge, Start mit Polster 6.2) trägt ``quelle`` zusätzlich ``tracks`` (je Track ``datei``, ``bytes``, ``mtime_ns``, ``dauer_s``, natürlich sortiert) und
    jede Messung ``quell_track`` (Index in ``quelle.tracks``); ``quell_start_s`` ist die Summe der gemessenen Dauern davor **im selben Quell-Track**. ``kbit`` ist ``None``,
    wenn die Tracks verschieden behandelt wurden (der Aufrufer entscheidet)."""
    breit = len(messungen) >= 1000
    stuecke: list[dict[str, Any]] = []
    start = 0.0
    je_track: dict[int, float] = {}
    for i, m in enumerate(messungen, 1):
        st: dict[str, Any] = {
            "datei": dateiname(i, breit),
            "start_s": round(start, 3),
            "dauer_s": round(float(m["dauer_s"]), 3),
            "bytes": int(m["bytes"]),
            "titel": None,
        }
        if kopie_art == KOPIE_ART_KAPITEL and plan is not None:
            st["titel"] = plan.stuecke[i - 1].titel
            st["kapitel"] = plan.stuecke[i - 1].kapitel
        if kopie_art == KOPIE_ART_TRACKS:
            qt = int(m["quell_track"])
            st["quell_track"] = qt
            st["quell_start_s"] = round(je_track.get(qt, 0.0), 3)
            je_track[qt] = je_track.get(qt, 0.0) + float(m["dauer_s"])
        stuecke.append(st)
        start += float(m["dauer_s"])
    q: dict[str, Any] = {"bytes": int(quelle["bytes"]), "mtime_ns": int(quelle["mtime_ns"]), "dauer_s": round(float(quelle["dauer_s"]), 3)}
    if kopie_art == KOPIE_ART_TRACKS:
        q["tracks"] = [
            {"datei": str(t["datei"]), "bytes": int(t["bytes"]), "mtime_ns": int(t["mtime_ns"]), "dauer_s": round(float(t["dauer_s"]), 3)} for t in quelle["tracks"]
        ]
    return {"v": 1, "kopie_art": kopie_art, "quelle": q, "kbit": kbit, "stuecke": stuecke}


def _zahl(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)  # NaN und unendlich lehnt auch die Box ab (``kopie.parse_stuecke``)


def _ganz(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _pruefe_quelle_tracks(q: Any) -> tuple[list[Mapping[str, Any]], list[str]]:
    """``quelle.tracks`` bei ``kopie_art = tracks``: nicht leer, je Track ``datei`` (nicht leer), ``bytes`` und ``mtime_ns`` (ganz), ``dauer_s`` (Zahl, nicht negativ),
    natürlich sortiert (wie ``kopie.parse_stuecke`` auf der Box). Gibt die gültigen Tracks (oder ``[]``) und die Fehler zurück."""
    roh = q.get("tracks") if isinstance(q, dict) else None
    if not isinstance(roh, list) or not roh:
        return [], ["quelle.tracks"]
    for t in roh:
        if not (
            isinstance(t, dict)
            and isinstance(t.get("datei"), str)
            and t["datei"]
            and _ganz(t.get("bytes"))
            and _ganz(t.get("mtime_ns"))
            and _zahl(t.get("dauer_s"))
            and t["dauer_s"] >= 0
        ):
            return [], ["quelle.tracks"]
    schl = [natuerlicher_schluessel(t["datei"]) for t in roh]
    if any(a > b for a, b in zip(schl, schl[1:], strict=False)):
        return [], ["quelle.tracks: nicht natürlich sortiert"]
    return roh, []


def pruefe_stuecke(doc: Any) -> list[str]:
    """Gültigkeit von ``stuecke.json`` nach ``data-model.md`` 5 (P49; Box und HA prüfen gleich: ``kopie.parse_stuecke``). Gibt die Fehler zurück (leer = gültig).

    Bei ``kopie_art = tracks`` (Start mit Polster 6.2) zusätzlich: ``quelle.tracks``; je Stück ``quell_track`` und ``quell_start_s`` (Pflicht); das erste Stück liegt in Track 0
    bei 0; im selben Quell-Track schließt ``quell_start_s`` lückenlos an (± ``START_TOLERANZ_S``); sonst genau der nächste Track bei 0 (``quell_track`` fällt nie und lässt
    keinen Track aus); das letzte Stück liegt im letzten Track; die Summe der Dauern der Stücke eines Tracks weicht höchstens ``TRACK_TOLERANZ_S`` von seiner ``dauer_s`` ab."""
    f: list[str] = []
    if not isinstance(doc, dict):
        return ["kein Objekt"]
    if doc.get("v") != 1 or isinstance(doc.get("v"), bool):
        f.append("v")
    art = doc.get("kopie_art")
    if art not in KOPIE_ARTEN:
        f.append("kopie_art")
    q = doc.get("quelle")
    if not (isinstance(q, dict) and _ganz(q.get("bytes")) and _ganz(q.get("mtime_ns")) and _zahl(q.get("dauer_s"))):
        f.append("quelle")
    qtracks: list[Mapping[str, Any]] = []
    if art == KOPIE_ART_TRACKS:
        qtracks, fehler_tracks = _pruefe_quelle_tracks(q)
        f += fehler_tracks
    kb = doc.get("kbit")
    if not (kb is None or (_ganz(kb) and kb > 0)):
        f.append("kbit")
    st = doc.get("stuecke")
    if not isinstance(st, list) or not st:
        return [*f, "stuecke"]
    letzte_nr = 0
    breite = 4 if len(st) >= 1000 else 3
    summe_track = [0.0] * len(qtracks)
    for i, s in enumerate(st, 1):
        if not isinstance(s, dict):
            f.append(f"stueck {i}: kein Objekt")
            continue
        if s.get("datei") != f"{i:0{breite}d}.mp3":
            f.append(f"stueck {i}: datei")
        if not _zahl(s.get("dauer_s")) or s["dauer_s"] <= 0:
            f.append(f"stueck {i}: dauer_s")
        if not _ganz(s.get("bytes")) or s["bytes"] <= 0:
            f.append(f"stueck {i}: bytes")
        sst = s.get("start_s")
        if not _zahl(sst):
            f.append(f"stueck {i}: start_s")
        elif i == 1:
            if sst != 0:
                f.append("stueck 1: start_s muss 0 sein")
        else:
            vor = st[i - 2]
            if isinstance(vor, dict) and _zahl(vor.get("start_s")) and _zahl(vor.get("dauer_s")) and abs(sst - (vor["start_s"] + vor["dauer_s"])) > START_TOLERANZ_S:
                f.append(f"stueck {i}: start_s")
        if "titel" not in s or not (s["titel"] is None or isinstance(s["titel"], str)):
            f.append(f"stueck {i}: titel")
        if art == KOPIE_ART_KAPITEL:
            nr = s.get("kapitel")
            if not _ganz(nr) or nr < 1 or nr < letzte_nr:
                f.append(f"stueck {i}: kapitel")
            else:
                letzte_nr = nr
        elif "kapitel" in s:
            f.append(f"stueck {i}: kapitel nur bei kopie_art kapitel")
        if art == KOPIE_ART_TRACKS and qtracks:
            qt, qs = s.get("quell_track"), s.get("quell_start_s")
            if not _ganz(qt) or not _zahl(qs) or not 0 <= qt < len(qtracks):
                f.append(f"stueck {i}: quell_track")
                continue
            vor = st[i - 2] if i > 1 else None
            if vor is None:
                if qt != 0 or qs != 0:
                    f.append("stueck 1: quell_track und quell_start_s müssen 0 sein")
            elif isinstance(vor, dict) and _ganz(vor.get("quell_track")) and _zahl(vor.get("quell_start_s")) and _zahl(vor.get("dauer_s")):
                if qt == vor["quell_track"]:
                    if abs(qs - (vor["quell_start_s"] + vor["dauer_s"])) > START_TOLERANZ_S:
                        f.append(f"stueck {i}: quell_start_s")
                elif qt != vor["quell_track"] + 1 or qs != 0:  # fällt nie, lässt keinen Track aus, beginnt bei 0
                    f.append(f"stueck {i}: quell_track")
            if _zahl(s.get("dauer_s")):
                summe_track[qt] += s["dauer_s"]
    if art == KOPIE_ART_TRACKS and qtracks and not f:
        letztes = st[-1]
        if letztes["quell_track"] != len(qtracks) - 1:
            f.append("quell_track: nicht jeder Quell-Track hat ein Stück")
        for k, t in enumerate(qtracks):
            if abs(summe_track[k] - t["dauer_s"]) > TRACK_TOLERANZ_S:
                f.append(f"quell_track {k}: Summe der Stücke weicht von dauer_s ab")
    return f


def plausibel(messungen: Sequence[Mapping[str, Any]], quelle_dauer_s: float, kbit: int | None, summe_toleranz_s: float, groesse_toleranz: float) -> str | None:
    """Plausibilität nach dem Messen (HA9.4): die Summe der Dauern weicht höchstens ``summe_toleranz_s`` von der Dauer des Originals ab; beim Neu-Kodieren passt
    die Größe jedes Stücks zur Bitrate (±``groesse_toleranz``; das letzte Stück ist kurz, aber es hält sich an dieselbe Rate). ``None``, wenn alles passt, sonst ``unplausibel``."""
    if not messungen or any(not _zahl(m.get("dauer_s")) or m["dauer_s"] <= 0 or not _ganz(m.get("bytes")) or m["bytes"] <= 0 for m in messungen):
        return "unplausibel"
    if abs(sum(float(m["dauer_s"]) for m in messungen) - quelle_dauer_s) > summe_toleranz_s:
        return "unplausibel"
    if kbit is not None:
        for m in messungen:
            soll = float(m["dauer_s"]) * kbit * 125
            if abs(m["bytes"] - soll) > soll * groesse_toleranz + 2048:
                return "unplausibel"
    return None


def gesamtbytes(doc: Mapping[str, Any]) -> int:
    return sum(int(s["bytes"]) for s in doc.get("stuecke", ()))


def kopie_groesse_fuer_auswahl(stuecke: int, bytes_: int, je_stueck: int) -> int:
    """``bytes`` einer Folge mit Kopie in der Auswahl: die Stücke plus ``je_stueck`` je Stück plus ``stuecke.json`` (ein Block, HA6.6)."""
    return bytes_ + (stuecke + 1) * je_stueck


# --------------------------------------------------------------------------
# Bündeln in der Auswahl (5.1, P9, P29)
# --------------------------------------------------------------------------


@dataclass
class Buendelung:
    #: Serien-ID -> Folge -> Bytes: was in ``kopien`` gehört
    kopien: dict[str, dict[str, int]]
    #: Neu aufzunehmende Folgen wurden zurückgehalten (der Aufrufer plant einen neuen Versuch)
    zurueckgehalten: bool = False
    #: Es kamen Folgen aus dem Bestandslauf hinzu (die 15-min-Uhr beginnt neu)
    bestand_durchgelassen: bool = False


def kopien_buendeln(
    alt: Mapping[str, Collection[str]],
    neu: Mapping[str, Mapping[str, int]],
    *,
    alt_serien: Collection[str],
    gebraucht: Mapping[str, Collection[str]],
    jetzt: datetime,
    letzte: datetime | None,
    fenster_s: float,
    aufnehmen: bool,
    darf: Callable[[str, str], bool] | None = None,
) -> Buendelung:
    """Nur das **Hinzufügen** zu ``kopien`` wird gebündelt (P9, P29); das **Entfernen** nie (was in ``neu`` fehlt, fehlt im Ergebnis sofort).

    ``alt``: je Serie die Folgen in ``kopien`` der zuletzt veröffentlichten Auswahl. ``neu``: je Serie die Folgen mit gültiger Kopie samt Bytes (Store). ``alt_serien``:
    Serien, die in der zuletzt veröffentlichten Auswahl stehen: Für eine Serie, die **neu in die Auswahl** kommt, geht ohnehin eine neue Revision hinaus; ihre Kopien
    werden mitgenommen. ``gebraucht``: je Serie die Folgen, die ein Tobie braucht (sofort). ``aufnehmen``: die Voraussetzungen fürs Neu-Anlegen (P21: ffmpeg kann es und mindestens
    eine Box meldet ``boxkopie``); ohne sie wird nichts Neues aufgenommen, Bestehendes bleibt.
    ``darf(serie, folge)``: zusätzliche Voraussetzung **je neu aufzunehmender Folge** (Ordner-Folgen: mindestens eine Box meldet ``boxkopie_tracks``, Start mit Polster 6.6);
    eine Folge, die nicht darf, wird still ausgelassen (die Auswahl rechnet neu, sobald die Box die Fähigkeit meldet). Auf Bestehendes (``alt``) wirkt es nie (P21)."""
    aus: dict[str, dict[str, int]] = {}
    zurueck = False
    bestand = False
    frei = letzte is None or (jetzt - letzte).total_seconds() >= fenster_s
    for sid, folgen in neu.items():
        behalten = {f: b for f, b in folgen.items() if f in alt.get(sid, ())}
        hinzu = {f: b for f, b in folgen.items() if f not in behalten and (darf is None or darf(sid, f))}
        if hinzu:
            if sid not in alt_serien:
                if aufnehmen:
                    behalten.update(hinzu)
                else:
                    zurueck = True
            elif not aufnehmen:
                zurueck = True
            else:
                gebr = gebraucht.get(sid, ())
                for f, b in hinzu.items():
                    if f in gebr:
                        behalten[f] = b
                    elif frei:
                        behalten[f] = b
                        bestand = True
                    else:
                        zurueck = True
        if behalten:
            aus[sid] = behalten
    return Buendelung(aus, zurueck, bestand)
