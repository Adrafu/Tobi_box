"""Box-Kopien („Schneller Start“, ``docs/designs/schneller-start.md`` 3, 3.1, 5.2, 5.3, 5.6; ``data-model.md`` 5).

Eine lange Einzeldatei kann auf der NAS als Box-Kopie ``<serie>/.box/<folge>/`` liegen: Stücke ``001.mp3`` … und die Beschreibung ``stuecke.json``.
Dieses Modul ist rein (keine Ereignisse, kein Netz): Es liest und prüft ``stuecke.json`` (Regeln P49, dieselben wie ``box/tools/testkopie.py``),
prüft „vollständig“ und rechnet die Zeiger zwischen Original und Stücken um. Die Filterzeilen (``kopie_regeln``) stehen in ``auswahl`` (dort ist ``maskiere``).

Es importiert nichts aus den anderen Modulen der Box (``library``, ``auswahl`` und ``sync`` benutzen es).
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: reservierter Ordner im Serien-Ordner (``data-model.md`` 5)
KOPIE_ORDNER = ".box"
STUECKE_NAME = "stuecke.json"
#: Arten von Kopien (``data-model.md`` 5); ``tracks`` ist die Box-Kopie einer Ordner-Folge (Start mit Polster 6.2). Eine unbekannte Art macht die Kopie ungültig (GH-4).
KOPIE_ARTEN = ("kapitel", "abschnitte", "tracks")
#: Plausibilität je Quell-Track: Summe der Stück-Dauern gegen ``quelle.tracks[i].dauer_s`` (``data-model.md`` 5, Start mit Polster 6.2)
TRACK_TOLERANZ_S = 2.0
#: ``start_s[i+1] = start_s[i] + dauer_s[i]`` mit dieser Toleranz (P49)
START_TOLERANZ_S = 0.5
#: Obergrenze für das Lesen einer ``stuecke.json`` (Schutz vor Müll; 89 Folgen mit je etwa 20 Stücken sind weit darunter)
MAX_STUECKE_BYTES = 2 * 1024 * 1024
#: Namen des ersten Stücks, die die Ziel-Phase blind anfragt (Fall A, 5.5): ab 1000 Stücken heißen alle vierstellig
ERSTES_STUECK_NAMEN = ("001.mp3", "0001.mp3")


@dataclass(frozen=True, slots=True)
class Stueck:
    datei: str
    start_s: float
    dauer_s: float
    bytes: int
    titel: str | None = None
    kapitel: int | None = None
    #: Start mit Polster 6.2: Index in ``quelle.tracks`` und Position im Quell-Track. Fehlen sie (Einzeldatei): ``quell_track`` 0, ``quell_start_s`` = ``start_s``.
    quell_track: int = 0
    quell_start_s: float | None = None


@dataclass(frozen=True, slots=True)
class Stuecke:
    """Eine geprüfte ``stuecke.json``."""

    kopie_art: str
    quelle: Mapping[str, Any]
    kbit: int | None
    stuecke: tuple[Stueck, ...]

    @property
    def dateien(self) -> tuple[str, ...]:
        return tuple(s.datei for s in self.stuecke)

    @property
    def start_s(self) -> tuple[float, ...]:
        return tuple(s.start_s for s in self.stuecke)

    @property
    def dauern(self) -> tuple[float, ...]:
        return tuple(s.dauer_s for s in self.stuecke)

    @property
    def kapitel_nr(self) -> tuple[int, ...]:
        if self.kopie_art == "tracks":  # Start mit Polster 6.5: die Knöpfe laufen über die Kapitel-Logik, ein Quell-Track ist ein Kapitel
            return tuple(s.quell_track + 1 for s in self.stuecke)
        return tuple(s.kapitel if s.kapitel is not None else 0 for s in self.stuecke)

    @property
    def quell_track(self) -> tuple[int, ...]:
        """Quell-Track je Stück (bei einer Einzeldatei 0)."""
        return tuple(s.quell_track for s in self.stuecke)

    @property
    def quell_start_s(self) -> tuple[float, ...]:
        """Position im Quell-Track je Stück (bei einer Einzeldatei ``start_s``)."""
        return tuple(s.quell_start_s if s.quell_start_s is not None else s.start_s for s in self.stuecke)

    @property
    def quell_tracks(self) -> tuple[str, ...]:
        """Namen der Tracks des Originals in natürlicher Sortierung (``quelle.tracks``); leer außer bei ``kopie_art = tracks``."""
        return tuple(t["datei"] for t in self.quelle.get("tracks", ())) if self.kopie_art == "tracks" else ()

    def start_stueck(self, track: int, position_s: float | None) -> tuple[int, float]:
        """Das Stück, in dem ein **gespeicherter** Zeiger (Track und Position im Original, T3) liegt, und die Position darin (ohne Rücksprung).

        Bei ``tracks``: Quell-Track ``track``; ein Track außerhalb von ``quelle.tracks`` gilt als „von vorn“ (Stück 0, Position 0). Sonst wie ``stueck_am_zeiger``."""
        if self.kopie_art == "tracks":
            r = stueck_im_original(self.quell_track, self.quell_start_s, track, position_s or 0.0)
            return r if r is not None else (0, 0.0)
        return stueck_am_zeiger(self.start_s, track, position_s)

    @property
    def gesamt_s(self) -> float:
        return self.stuecke[-1].start_s + self.stuecke[-1].dauer_s if self.stuecke else 0.0


def _zahl(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _ganz(x: object) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


_ZIFFERN = re.compile(r"([0-9]+)")


def natuerlicher_schluessel(name: str) -> tuple:
    """Sortierschlüssel nach der Regel des Datenmodells.

    Abschnitte: Ziffernblöcke (ASCII ``0``-``9``) sind kleiner als Textblöcke;
    Ziffernblöcke zählen als Zahl, Textblöcke ohne Groß-/Kleinschreibung
    (``casefold``) nach Codepunkten; kürzere Abschnittsfolge zuerst; bei
    Gleichstand entscheidet der rohe UTF-8-Byte-String (ungültige Bytes im
    Dateinamen bleiben über ``surrogateescape`` erhalten).
    """
    abschnitte: list[tuple[int, Any]] = []
    for teil in _ZIFFERN.split(name):
        if teil == "":
            continue
        if teil[0] in "0123456789" and teil.isascii():
            abschnitte.append((0, int(teil)))
        else:
            abschnitte.append((1, teil.casefold()))
    return (tuple(abschnitte), name.encode("utf-8", "surrogateescape"))


def _natuerlich_sortiert(namen: Sequence[str]) -> bool:
    """Stehen die Namen in der natürlichen Sortierung (``natuerlicher_schluessel``)?"""
    schl = [natuerlicher_schluessel(n) for n in namen]
    return all(a <= b for a, b in zip(schl, schl[1:]))


def parse_stuecke(roh: object) -> Stuecke | None:
    """Prüft eine ``stuecke.json`` nach ``data-model.md`` 5 (P49). ``None``: ungültig (die Kopie gilt dann als nicht vorhanden, es gilt das Original).

    Unbekannte Felder werden ignoriert."""
    if not isinstance(roh, dict) or roh.get("v") != 1:
        return None
    art = roh.get("kopie_art")
    if art not in KOPIE_ARTEN:
        return None
    q = roh.get("quelle")
    if not (isinstance(q, dict) and _ganz(q.get("bytes")) and _ganz(q.get("mtime_ns")) and _zahl(q.get("dauer_s"))):
        return None
    qtracks: list[dict[str, Any]] = []
    if art == "tracks":
        qt_roh = q.get("tracks")
        if not isinstance(qt_roh, list) or not qt_roh:
            return None
        for t in qt_roh:
            if not (isinstance(t, dict) and isinstance(t.get("datei"), str) and t["datei"] and _ganz(t.get("bytes")) and _ganz(t.get("mtime_ns"))
                    and _zahl(t.get("dauer_s")) and t["dauer_s"] >= 0):
                return None
            qtracks.append(t)
        if not _natuerlich_sortiert([t["datei"] for t in qtracks]):
            return None
    kb = roh.get("kbit")
    if not (kb is None or (_ganz(kb) and kb > 0)):
        return None
    st = roh.get("stuecke")
    if not isinstance(st, list) or not st:
        return None
    breite = 4 if len(st) >= 1000 else 3
    aus: list[Stueck] = []
    letzte_nr = 0
    for i, s in enumerate(st, 1):
        if not isinstance(s, dict) or s.get("datei") != f"{i:0{breite}d}.mp3":
            return None
        d, b, start = s.get("dauer_s"), s.get("bytes"), s.get("start_s")
        if not _zahl(d) or d <= 0 or not _ganz(b) or b <= 0 or not _zahl(start):
            return None
        if i == 1:
            if start != 0:
                return None
        else:
            vor = aus[-1]
            if abs(start - (vor.start_s + vor.dauer_s)) > START_TOLERANZ_S:
                return None
        if "titel" not in s or not (s["titel"] is None or isinstance(s["titel"], str)):
            return None
        nr: int | None = None
        if art == "kapitel":
            nr = s.get("kapitel")
            if not _ganz(nr) or nr < 1 or nr < letzte_nr:
                return None
            letzte_nr = nr
        elif "kapitel" in s:
            return None
        qtr, qst = 0, None
        if art == "tracks":
            qtr, qst = s.get("quell_track"), s.get("quell_start_s")
            if not _ganz(qtr) or not _zahl(qst) or not 0 <= qtr < len(qtracks):
                return None
            if i == 1:
                if qtr != 0 or qst != 0:
                    return None
            else:
                vor = aus[-1]
                if qtr == vor.quell_track:
                    if abs(qst - (vor.quell_start_s + vor.dauer_s)) > START_TOLERANZ_S:
                        return None
                elif qtr != vor.quell_track + 1 or qst != 0:  # steigt nie rückwärts, lässt keinen Track aus, beginnt bei 0
                    return None
            qst = float(qst)
        aus.append(Stueck(s["datei"], float(start), float(d), b, s["titel"], nr, qtr, qst))
    if art == "tracks":
        if aus[-1].quell_track != len(qtracks) - 1:
            return None  # jeder Quell-Track hat mindestens ein Stück
        summe = [0.0] * len(qtracks)
        for x in aus:
            summe[x.quell_track] += x.dauer_s
        if any(abs(summe[i] - qtracks[i]["dauer_s"]) > TRACK_TOLERANZ_S for i in range(len(qtracks))):
            return None
    return Stuecke(art, dict(q), kb, tuple(aus))


def lies_stuecke(pfad: str | Path) -> Stuecke | None:
    """``stuecke.json`` lesen und prüfen (``None``: fehlt, unlesbar oder ungültig). Blockierend (kleine Datei)."""
    try:
        p = Path(pfad)
        if p.stat().st_size > MAX_STUECKE_BYTES:
            return None
        return parse_stuecke(json.loads(p.read_bytes().decode("utf-8")))
    except (OSError, ValueError):
        return None


def kopie_pfad(folge: str, datei: str | None = None) -> str:
    """Pfad relativ zum Serien-Ordner: ``.box/<folge>`` bzw. ``.box/<folge>/<datei>``."""
    return f"{KOPIE_ORDNER}/{folge}" if datei is None else f"{KOPIE_ORDNER}/{folge}/{datei}"


def stuecke_pfad(folge: str) -> str:
    return kopie_pfad(folge, STUECKE_NAME)


def stuecke_tracks(folge: str, st: Stuecke) -> tuple[str, ...]:
    """Die Track-Pfade (relativ zum Serien-Ordner) einer Folge aus Stücken, in Spielreihenfolge."""
    return tuple(kopie_pfad(folge, s.datei) for s in st.stuecke)


def fehlende_stuecke(folge: str, st: Stuecke, dateien: Mapping[str, int]) -> tuple[str, ...]:
    """Pfade der Stücke, die lokal fehlen oder eine andere Größe haben als in ``stuecke.json`` (``dateien``: Pfad relativ zum Serien-Ordner -> Bytes)."""
    return tuple(p for p, s in zip(stuecke_tracks(folge, st), st.stuecke) if dateien.get(p) != s.bytes)


def kopie_vollstaendig(folge: str, st: Stuecke, dateien: Mapping[str, int]) -> bool:
    """„Vollständig“ (``schneller-start.md`` 2): ``stuecke.json`` gültig (hier schon geprüft) und alle Stücke daraus lokal mit der Größe aus ``stuecke.json``."""
    return not fehlende_stuecke(folge, st, dateien)


def lies_kopien_lokal(medien: str | Path, lokal: Mapping[str, Mapping[str, int]]) -> dict[str, dict[str, Stuecke]]:
    """Alle lokalen, gültigen ``stuecke.json`` (``scanne_lokal`` hat die Dateiliste, hier werden nur die kleinen JSON-Dateien gelesen).

    Gibt ``ordner -> folge -> Stuecke`` zurück. Blockierend: in einem Thread aufrufen."""
    aus: dict[str, dict[str, Stuecke]] = {}
    medien = Path(medien)
    for o, dat in lokal.items():
        for rel in dat:
            teile = rel.split("/")
            if len(teile) == 3 and teile[0] == KOPIE_ORDNER and teile[2] == STUECKE_NAME:
                st = lies_stuecke(medien / o / rel)
                if st is not None:
                    aus.setdefault(o, {})[teile[1]] = st
    return aus


# --------------------------------------------------------------------------
# Filter (5.2): eine gemeinsame Hilfe für Hauptteil und Ziel-Phase
# --------------------------------------------------------------------------


def aktive_kopien(ordner: str, kopien: Iterable[str], quelle_dateien: Mapping[str, int] | Collection[str]) -> frozenset[str]:
    """Die Folgen aus ``kopien``, deren ``stuecke.json`` in der Quellenliste des Laufs steht (P29): nur für sie gelten die Kopie-Zeilen; für jede andere gilt das Original.

    ``quelle_dateien``: Pfade relativ zum Medienordner (``QuellInfo.dateien``)."""
    return frozenset(f for f in kopien if f"{ordner}/{stuecke_pfad(f)}" in quelle_dateien)


# --------------------------------------------------------------------------
# Zeiger: Übertrag und Rückweg (5.6)
# --------------------------------------------------------------------------


def stueck_am_zeiger(start_s: Sequence[float], track: int, position_s: float | None) -> tuple[int, float]:
    """Das Stück, in dem ein Zeiger liegt, und die Position darin (**ohne** Rücksprung, P36).

    Gehört der Zeiger zum Original (Track 0 und Position ab ``start_s`` von Stück 2), ist Stück k = das letzte mit ``start_s`` <= Position und die
    Position im Stück = Position - ``start_s[k]``. Sonst liegt er schon in Stück-Koordinaten (Track und Position bleiben, der Track wird begrenzt).
    Hinter dem Gesamtende gilt das letzte Stück. ``position_s`` ``None`` (kein Lesezeichen): Position 0."""
    n = len(start_s)
    if n == 0:
        return 0, float(position_s or 0.0)
    pos = float(position_s) if position_s is not None else 0.0
    if track == 0 and n >= 2 and pos >= start_s[1]:
        k = 0
        for i, s in enumerate(start_s):
            if s <= pos:
                k = i
        return k, pos - start_s[k]
    return max(0, min(track, n - 1)), pos


def stueck_im_original(quell_track: Sequence[int], quell_start_s: Sequence[float], track: int, position_s: float) -> tuple[int, float] | None:
    """Start mit Polster 6.4 (T3), Übertrag: das Stück, in dem der Zeiger (Track ``track`` und Position im Original) liegt, und die Position darin.

    Stück k ist das letzte mit ``quell_track`` = ``track`` und ``quell_start_s`` <= Position. Hinter dem Ende des Quell-Tracks gilt sein letztes Stück. ``None``: kein Stück gehört
    zu diesem Track (Track außerhalb der Liste)."""
    ks = [i for i, t in enumerate(quell_track) if t == track]
    if not ks:
        return None
    pos = max(0.0, float(position_s))
    k = ks[0]
    for i in ks:
        if quell_start_s[i] <= pos:
            k = i
    return k, max(0.0, pos - quell_start_s[k])


def original_im_stueck(quell_track: Sequence[int], quell_start_s: Sequence[float], stueck: int, position_s: float) -> tuple[int, float] | None:
    """Start mit Polster 6.4 (T3), Rückweg beim Speichern: Stück k, Position q -> (Track, Position im Original) = (``quell_track[k]``, ``quell_start_s[k]`` + q); ``None`` außerhalb der Liste."""
    if 0 <= stueck < len(quell_track) and stueck < len(quell_start_s):
        return quell_track[stueck], float(quell_start_s[stueck]) + position_s
    return None


def original_position(start_s: Sequence[float], track: int, position_s: float) -> float | None:
    """Rückweg (P48): Position im Original = ``start_s[track]`` + Position im Stück; ``None``, wenn der Track außerhalb von ``start_s`` liegt."""
    if 0 <= track < len(start_s):
        return float(start_s[track]) + position_s
    return None
