"""Box-Kopien („Schneller Start“, ``docs/designs/schneller-start.md`` 3, 3.1, 5.2, 5.3, 5.6; ``data-model.md`` 5).

Eine lange Einzeldatei kann auf der NAS als Box-Kopie ``<serie>/.box/<folge>/`` liegen: Stücke ``001.mp3`` … und die Beschreibung ``stuecke.json``.
Dieses Modul ist rein (keine Ereignisse, kein Netz): Es liest und prüft ``stuecke.json`` (Regeln P49, dieselben wie ``box/tools/testkopie.py``),
prüft „vollständig“ und rechnet die Zeiger zwischen Original und Stücken um. Die Filterzeilen (``kopie_regeln``) stehen in ``auswahl`` (dort ist ``maskiere``).

Es importiert nichts aus den anderen Modulen der Box (``library``, ``auswahl`` und ``sync`` benutzen es).
"""

from __future__ import annotations

import json
import math
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: reservierter Ordner im Serien-Ordner (``data-model.md`` 5)
KOPIE_ORDNER = ".box"
STUECKE_NAME = "stuecke.json"
KOPIE_ARTEN = ("kapitel", "abschnitte")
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
        return tuple(s.kapitel if s.kapitel is not None else 0 for s in self.stuecke)

    @property
    def gesamt_s(self) -> float:
        return self.stuecke[-1].start_s + self.stuecke[-1].dauer_s if self.stuecke else 0.0


def _zahl(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _ganz(x: object) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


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
        aus.append(Stueck(s["datei"], float(start), float(d), b, s["titel"], nr))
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


def original_position(start_s: Sequence[float], track: int, position_s: float) -> float | None:
    """Rückweg (P48): Position im Original = ``start_s[track]`` + Position im Stück; ``None``, wenn der Track außerhalb von ``start_s`` liegt."""
    if 0 <= track < len(start_s):
        return float(start_s[track]) + position_s
    return None
