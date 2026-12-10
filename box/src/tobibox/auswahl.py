"""Auswahl je Box: Prüfen, Plan, Filter und der Speicher ``var/auswahl.json``
(``docs/designs/auswahl-je-box.md`` Rev. 3, Abschnitte 5.1 bis 5.6; ``mqtt-v1.md`` 3.9; ``data-model.md`` 1.6).

Das Modul ist rein bis auf ``scanne_lokal`` (liest den Medienordner) und ``AuswahlSpeicher`` (schreibt ``var/auswahl.json``).
Es importiert weder ``ha`` noch ``sync`` noch ``status``: Alle drei benutzen es.

Bausteine:

* ``parse_auswahl``: Prüfregeln 5.1 (ungültige Einträge einzeln, 1-%-und-mindestens-3-Regel, ``../``, ``eingang``).
* ``parse_list_only``: robuster Parser für ``rsync --list-only -r`` (Tausendertrenner, Leerzeichen, ``\\#ooo``-Escapes).
* ``rechne_plan``: Größen, Platz, genommen / übersprungen / weggelassen, Löschliste (5.2).
* ``baue_filter``: die Filterdatei in der festen Reihenfolge von 5.3 (Maskierung, Leerzeichen am Ende); ``kopie_regeln``: die Zeilen der Box-Kopien („Schneller Start“, 5.2).
* ``AuswahlSpeicher``: ``var/auswahl.json`` (Auswahl, Stand, Bestätigung, Löschprotokoll, Sperre) und ``var/auswahl.filter``.
"""

from __future__ import annotations

import copy
import math
import os
import re
import threading
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import kopie as kp
from .eventlog import logge
from .library import AUDIO_ENDUNGEN
from .store import Ungueltig, lade_zustandsdatei, schreibe_atomar

NAME = "auswahl.json"
FILTER_NAME = "auswahl.filter"
MAX_AUSWAHL = 256 * 1024  # eigene Obergrenze der Nachricht (mqtt-v1.md 1 und 3.9), getrennt von ``MAX_KONFIG``
NACHRICHT_VERSION = 1
GRUENDE = ("tobie", "haekchen", "alter", "neu")
#: Ohne Überraschung (04.12., P7): HA sendet den Grund ``immer`` nicht mehr; eine ältere Liste kann ihn noch haben, die Box liest ihn wie ``tobie``
GRUND_ALT_IMMER = "immer"
#: Stufen, in denen ein Eintrag, der nicht passt, übersprungen wird (O1); ab ``haekchen`` gilt streng (F3)
UEBERSPRINGEN = ("tobie",)
MB = 1024 * 1024

GRENZE_PROZENT = 25  # Auswahl-Löschgrenze (R2): je Lauf und je 24 Stunden
MIN_MEDIEN_BYTES = 1_000_000_000  # unter 1 GB Medien-Bytes gibt es keine Löschgrenze (G2-10)
BESTAETIGUNG_AUFSCHLAG_PROZENT = 2  # Obergrenze der Bestätigung: bytes + 2 %
TOLERANZ_PROZENT = 2  # Platzprüfung vor dem Löschen (5.3 Schritt 2)
TOLERANZ_MIN_BYTES = 200 * MB
PROTOKOLL_FENSTER_S = 24 * 3600
TEILDATEI_ALTER_S = 3 * 24 * 3600  # Teildateien in ``.rsync-partial`` älter als 3 Tage (nur bei ``zeit_ok``)
WEGGELASSEN_BEISPIELE = 20
LOESCHEN_PRAEFIX = ".loeschen-"

_ANFANG_UNGUELTIG = (".", "@", "#", "$", "_")


# --------------------------------------------------------------------------
# Namen
# --------------------------------------------------------------------------


def _hat_steuerzeichen(name: str) -> bool:
    return any(ord(c) < 32 or ord(c) == 127 for c in name)


def _bytes_len(name: str) -> int:
    return len(name.encode("utf-8", "surrogateescape"))


def ordner_gueltig(name: object) -> bool:
    """5.1: nichtleer, höchstens 255 Bytes, kein ``/`` und ``\\``, nicht ``.`` oder ``..``, kein Steuerzeichen, kein ``.``, ``@``, ``#``,
    ``$`` oder ``_`` am Anfang, nicht ``eingang`` (ohne Rücksicht auf Groß/Klein)."""
    return (
        isinstance(name, str)
        and name not in ("", ".", "..")
        and _bytes_len(name) <= 255
        and "/" not in name
        and "\\" not in name
        and not _hat_steuerzeichen(name)
        and not name.startswith(_ANFANG_UNGUELTIG)
        and name.casefold() != "eingang"
    )


def folge_gueltig(name: object) -> bool:
    """Dateiname ohne ``/`` und ``\\``.

    # AW3-Annahme: Steuerzeichen (auch ``\\n``, das eine Filterzeile zerreißen würde) und ``.``/``..`` machen den Eintrag ungültig."""
    return (
        isinstance(name, str)
        and name not in ("", ".", "..")
        and _bytes_len(name) <= 255
        and "/" not in name
        and "\\" not in name
        and not _hat_steuerzeichen(name)
    )


def lokaler_kandidat(name: str) -> bool:
    """Ein lokaler Ordner, den die Box überhaupt als Serie behandelt und löschen darf (``löschbar``, 2, G2-3).

    # AW3-Annahme: Zusätzlich zu ``.``, ``@``, ``#``, ``$`` bleiben ``_…`` und ``eingang`` unberührt (der Sync holt sie nie, ``NIE_AUF_DIE_BOX``)."""
    return not name.startswith(_ANFANG_UNGUELTIG) and name.casefold() != "eingang"


# --------------------------------------------------------------------------
# Auswahl lesen und prüfen (5.1)
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Eintrag:
    position: int  # Index im Array ``eintraege`` der Nachricht (``weggelassen_ab`` und ``uebersprungen`` zählen so)
    serie: str
    ordner: str
    grund: str
    bytes: int
    folgen: tuple[str, ...] | None = None
    #: Schneller Start (``mqtt-v1.md`` 3.9): Folgen dieses Eintrags mit fertiger Box-Kopie; ``None``: keine (``[]`` gilt wie fehlend, P53)
    kopien: tuple[str, ...] | None = None

    @property
    def rang(self) -> int:
        return GRUENDE.index(self.grund)


@dataclass(frozen=True, slots=True)
class Auswahl:
    revision: int
    liste_id: str
    auswahl_id: str
    gekuerzt: bool
    eintraege: tuple[Eintrag, ...]
    #: lokale Ordnernamen übersprungener ungültiger Einträge: sie schützen ihren lokalen Ordner (G2-4 b)
    geschuetzt: frozenset[str] = frozenset()
    ungueltige: int = 0
    roh: Mapping[str, Any] = field(default_factory=dict, compare=False, repr=False)


@dataclass(frozen=True, slots=True)
class ParseErgebnis:
    gueltig: bool
    auswahl: Auswahl | None
    grund: str = ""


def _ganz(x: object) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def parse_auswahl(roh: object) -> ParseErgebnis:
    """Die Nachricht von ``tobibox/auswahl`` prüfen (nicht in ``validiere_konfig``, GB-6).

    Ungültig (die Nachricht wird verworfen): kein Objekt, Kopf kaputt, kein gültiger Eintrag, oder mehr als 1 % ungültige Einträge
    **und** mindestens 3. Einzelne ungültige Einträge werden übersprungen und gezählt; ihr ``ordner`` schützt den lokalen Ordner."""
    if not isinstance(roh, dict):
        return ParseErgebnis(False, None, "kein_objekt")
    revision, liste_id, aid = roh.get("revision"), roh.get("liste_id"), roh.get("auswahl_id")
    if not _ganz(revision) or revision < 0:
        return ParseErgebnis(False, None, "revision_ungueltig")
    if not isinstance(liste_id, str) or not liste_id:
        return ParseErgebnis(False, None, "liste_id_ungueltig")
    if not isinstance(aid, str) or not aid:
        return ParseErgebnis(False, None, "auswahl_id_ungueltig")
    gekuerzt = roh.get("gekuerzt", False)
    if not isinstance(gekuerzt, bool):
        return ParseErgebnis(False, None, "gekuerzt_ungueltig")
    liste = roh.get("eintraege")
    if not isinstance(liste, list):
        return ParseErgebnis(False, None, "eintraege_ungueltig")
    gut: list[Eintrag] = []
    geschuetzt: set[str] = set()
    schlecht = 0
    for i, e in enumerate(liste):
        eintrag = _parse_eintrag(i, e)
        if eintrag is not None:
            gut.append(eintrag)
            continue
        schlecht += 1
        if isinstance(e, dict):
            o = e.get("ordner")
            if isinstance(o, str) and o not in ("", ".", "..") and "/" not in o and "\\" not in o and not _hat_steuerzeichen(o):
                geschuetzt.add(o)
    if not gut:
        return ParseErgebnis(False, None, "kein_gueltiger_eintrag")
    if schlecht >= 3 and schlecht * 100 > len(liste):
        return ParseErgebnis(False, None, "zu_viele_ungueltige")
    return ParseErgebnis(True, Auswahl(revision, liste_id, aid, gekuerzt, tuple(gut), frozenset(geschuetzt), schlecht, roh))


def _parse_eintrag(i: int, e: object) -> Eintrag | None:
    if not isinstance(e, dict):
        return None
    serie, ordner, grund, b, folgen = e.get("serie"), e.get("ordner"), e.get("grund"), e.get("bytes", 0), e.get("folgen")
    kopien = e.get("kopien")
    if not isinstance(serie, str) or not 1 <= len(serie) <= 64 or "/" in serie or _hat_steuerzeichen(serie):
        return None
    if grund == GRUND_ALT_IMMER:
        grund = "tobie"
    if not ordner_gueltig(ordner) or grund not in GRUENDE or not _ganz(b) or b < 0:
        return None
    if folgen is not None:
        if not isinstance(folgen, list) or not folgen or not all(folge_gueltig(f) for f in folgen):
            return None
        folgen = tuple(dict.fromkeys(folgen))  # doppelte Namen zählen einmal
    if kopien is not None:
        # Schneller Start: Prüfregel wie ``folgen`` (Dateinamen, keine Muster); bei einem Folgen-Ziel eine Teilmenge von ``folgen``, sonst ist der Eintrag ungültig.
        # ``[]`` gilt wie ein fehlendes Feld (P53)
        if not isinstance(kopien, list) or not all(folge_gueltig(f) for f in kopien):
            return None
        kopien = tuple(dict.fromkeys(kopien)) or None
        if kopien is not None and folgen is not None and not set(kopien) <= set(folgen):
            return None
    return Eintrag(i, serie, ordner, grund, b, folgen, kopien)


def auswahl_aus_roh(roh: object) -> Auswahl | None:
    """Nur für das Laden aus ``var/auswahl.json``: die gespeicherte Nachricht noch einmal prüfen (gültig oder ``None``)."""
    r = parse_auswahl(roh)
    return r.auswahl if r.gueltig else None


@dataclass(frozen=True, slots=True)
class Zusammen:
    """Zusammenfassung je ``ordner`` (GB-11): „ganz“ gewinnt, sonst die Vereinigung der Folgen."""

    ganz: bool
    folgen: frozenset[str]
    #: Schneller Start (5.2): Vereinigung der ``kopien`` aller Einträge mit diesem ``ordner``, auch bei „ganz“
    kopien: frozenset[str] = frozenset()


def fasse_zusammen(eintraege: Iterable[Eintrag]) -> dict[str, Zusammen]:
    aus: dict[str, Zusammen] = {}
    for e in eintraege:
        alt = aus.get(e.ordner)
        kop = (alt.kopien if alt else frozenset()) | frozenset(e.kopien or ())
        if e.folgen is None:
            aus[e.ordner] = Zusammen(True, alt.folgen if alt else frozenset(), kop)
        else:
            aus[e.ordner] = Zusammen(alt.ganz if alt else False, (alt.folgen if alt else frozenset()) | frozenset(e.folgen), kop)
    return aus


# --------------------------------------------------------------------------
# Quelle: ``rsync --list-only -r`` (5.2 Punkt 1, G2-14)
# --------------------------------------------------------------------------

_LISTE = re.compile(r"^([-dlcbps])[-rwxsStT]{9}\s+([\d.,\u00a0\u202f' ]+?)\s+(\d{4}/\d\d/\d\d)\s+(\d\d:\d\d:\d\d) (.*)$", re.S)
_ESCAPE = re.compile(rb"\\#([0-7]{3})")


def entschluessele_name(name: str) -> str:
    """rsync schreibt nicht druckbare Bytes als ``\\#ooo`` (oktal)."""
    roh = name.encode("utf-8", "surrogateescape")
    roh = _ESCAPE.sub(lambda m: bytes([int(m.group(1), 8) & 0xFF]), roh)
    return roh.decode("utf-8", "surrogateescape")


@dataclass(frozen=True, slots=True)
class QuellInfo:
    """Dateien (relativer Pfad -> Bytes) und Ordner der Quelle."""

    dateien: Mapping[str, int]
    ordner: frozenset[str]

    def ordner_dateien(self, ordner: str) -> dict[str, int] | None:
        """Dateien eines Serien-Ordners (Pfade relativ zu ihm), ``None`` wenn der Ordner fehlt."""
        if ordner not in self.ordner:
            return None
        pre = ordner + "/"
        return {p[len(pre):]: b for p, b in self.dateien.items() if p.startswith(pre)}


def parse_list_only(zeilen: Iterable[str]) -> QuellInfo:
    """Zeilen von ``rsync --list-only -r`` -> ``QuellInfo``. Verbindungen (``l``) und Sonderdateien zählen nicht; Zeilen, die nicht passen
    (Meldungen, Leerzeilen), werden übersprungen. Die Größe kann Tausendertrenner (Komma, Punkt, Leerzeichen) haben."""
    dateien: dict[str, int] = {}
    ordner: set[str] = set()
    for z in zeilen:
        m = _LISTE.match(z)
        if m is None:
            continue
        art, groesse, name = m.group(1), re.sub(r"\D", "", m.group(2)), entschluessele_name(m.group(5))
        if name in (".", "") or not groesse:
            continue
        if art == "-":
            dateien[name] = int(groesse)
        elif art == "d":
            ordner.add(name)
    # Ordner der ersten Ebene, auch wenn ihre Zeile fehlt (nur Dateien darin)
    for p in dateien:
        if "/" in p:
            ordner.add(p.split("/", 1)[0])
    return QuellInfo(dateien, frozenset(o for o in ordner if "/" not in o))


# --------------------------------------------------------------------------
# Lokaler Stand
# --------------------------------------------------------------------------


def scanne_lokal(medien: Path) -> dict[str, dict[str, int]]:
    """Lokale Ordner der ersten Ebene (nur Kandidaten, ohne Dot, ``@``, ``#``, ``$``, ``_``, ``eingang``) -> Dateien (relativer Pfad -> Bytes).

    Verbindungen werden nicht verfolgt. Blockierend (``os.walk``): in einem Thread aufrufen."""
    aus: dict[str, dict[str, int]] = {}
    try:
        namen = sorted(os.listdir(medien))
    except OSError:
        return aus
    for n in namen:
        pfad = medien / n
        if not lokaler_kandidat(n) or pfad.is_symlink() or not pfad.is_dir():
            continue
        dateien: dict[str, int] = {}
        for wurzel, _, fs in os.walk(pfad, followlinks=False):
            for f in fs:
                p = Path(wurzel) / f
                try:
                    if p.is_symlink():
                        continue
                    dateien[p.relative_to(pfad).as_posix()] = p.stat().st_size
                except OSError:
                    continue
        aus[n] = dateien
    return aus


def lokale_bytes(dateien: Mapping[str, int]) -> int:
    return sum(dateien.values())


def _audio_endung(name: str) -> bool:
    return not name.startswith(".") and Path(name).suffix.lower() in AUDIO_ENDUNGEN


def einheiten_im_ordner(dateien: Mapping[str, int]) -> dict[str, int]:
    """Folgen eines lokalen Serien-Ordners (Regel ``library.py``): Audiodatei auf der ersten Ebene oder Unterordner mit Audio -> Bytes.

    ``serie.json``, Cover und unbekannte Dateien sind keine Einheit (sie bleiben)."""
    dateien_audio: dict[str, int] = {}
    ordner_bytes: dict[str, int] = {}
    mit_audio: set[str] = set()
    for p, b in dateien.items():
        if "/" not in p:
            if _audio_endung(p):
                dateien_audio[p] = b
            continue
        erste, rest = p.split("/", 1)
        if erste.startswith((".", "@", "#", "$")):
            continue
        ordner_bytes[erste] = ordner_bytes.get(erste, 0) + b
        if "/" not in rest and _audio_endung(rest):
            mit_audio.add(erste)
    return {**dateien_audio, **{o: b for o, b in ordner_bytes.items() if o in mit_audio}}


# --------------------------------------------------------------------------
# Plan (5.2)
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Einheit:
    """Eine löschbare Einheit der Löschliste: ein ganzer Ordner oder eine Folge in einem Folgen-Ziel-Ordner.

    Schneller Start (5.4, je **Folge**, nicht je Ordner, P20): ``r`` = ersetztes Original (``folge`` ist der Name der Folge), ``k`` = Kopie ohne Eintrag
    (``folge`` ist ``.box/<folge>``, damit ``name`` = ``ordner/.box/<folge>`` zum MPD-Pfad passt)."""

    ordner: str
    folge: str | None
    bytes: int
    art: str  # ``a`` = Abgewähltes (immer gelöscht), ``b`` = Weggelassenes (nur so viel wie nötig), ``r`` = ersetztes Original, ``k`` = Kopie ohne Eintrag
    position: int  # Vorrang der Einträge, zu denen es gehört; größer = niedriger. Abgewähltes: ``2**31``

    @property
    def name(self) -> str:
        return self.ordner if self.folge is None else f"{self.ordner}/{self.folge}"


@dataclass(slots=True)
class Plan:
    genommen: list[Eintrag] = field(default_factory=list)
    uebersprungen: list[int] = field(default_factory=list)  # Positionen
    weggelassen_ab: int | None = None
    weggelassen: list[Eintrag] = field(default_factory=list)  # übersprungene und streng weggelassene
    nicht_gefunden: list[Eintrag] = field(default_factory=list)
    fehlt_bytes: int = 0
    bedarf_bytes: int = 0
    loeschliste: list[Einheit] = field(default_factory=list)  # Reihenfolge der Ausführung: erst a, dann r und k, dann b (nur so viel wie nötig)
    #: Dateien (``(ordner, relpfad)``) der genommenen Einträge, die es auf der Quelle gibt
    dateien: dict[tuple[str, str], int] = field(default_factory=dict)
    #: ``ordner`` -> (ganz, Folgen) der genommenen Einträge (für Filter und Aufräumen)
    umfang: dict[str, Zusammen] = field(default_factory=dict)
    #: Ordner, deren lokale Kopie nicht gelöscht wird, weil die Quelle sie nicht liefert (``nicht_gefunden``)
    geschuetzt_ordner: set[str] = field(default_factory=set)
    geschuetzt_folgen: set[tuple[str, str]] = field(default_factory=set)
    #: Schneller Start (5.2, P29): ``ordner`` -> Folgen der genommenen Einträge, für die der Filter die Kopie holt (in ``kopien`` **und** ``stuecke.json`` in der Quelle)
    kopie_aktiv: dict[str, frozenset[str]] = field(default_factory=dict)
    #: Schneller Start (5.4, P21): Schlüssel ``ordner/folge`` der Kopien ohne Eintrag in ``kopien``, deren 24 Stunden laufen (für ``stand.ohne_kopie_seit``)
    kopie_wartet: set[str] = field(default_factory=set)

    @property
    def weggelassen_anzahl(self) -> int:
        return len(self.weggelassen)

    @property
    def fehlt_mb(self) -> int:
        return math.ceil(self.fehlt_bytes / MB)

    @property
    def loesch_bytes(self) -> int:
        """Alles, was gelöscht wird (für den **Platz**, auch ersetzte Originale, P28)."""
        return sum(e.bytes for e in self.loeschliste)

    @property
    def loesch_bytes_grenze(self) -> int:
        """Die Summe für die 25-%-Grenze je Lauf und je 24 Stunden: **ohne** die ersetzten Originale (``r``, der Inhalt bleibt als Kopie erhalten, R1, P28)."""
        return sum(e.bytes for e in self.loeschliste if e.art != "r")

    @property
    def dateinamen(self) -> set[str]:
        return {p.rsplit("/", 1)[-1] for (_o, p) in self.dateien}


def _passt_zu_folge(rel: str, folge: str) -> bool:
    return rel == folge or rel.startswith(folge + "/")


def _kopie_datei(rel: str) -> bool:
    return rel == kp.KOPIE_ORDNER or rel.startswith(kp.KOPIE_ORDNER + "/")


def aktive_folgen(e: Eintrag, q: Mapping[str, int]) -> frozenset[str]:
    """Folgen des Eintrags mit Box-Kopie, für die der Filter die Kopie holt: in ``kopien`` und ``stuecke.json`` in der Quellenliste (P29)."""
    return frozenset(f for f in (e.kopien or ()) if kp.stuecke_pfad(f) in q)


def _schluessel_eintrag(e: Eintrag, q: Mapping[str, int], aktiv_ordner: frozenset[str] | None = None) -> tuple[dict[str, int], list[str]]:
    """Dateien (relativ zum Ordner -> Bytes) die der Eintrag aus der Quelle braucht, und die Folgen, die auf der Quelle fehlen.

    Schneller Start (5.3, P5): Je Folge mit Kopie (``aktive_folgen``) zählen **nur die Stücke** (``.box/<folge>/…``), nie das Original und nie fremde Kopien.
    Sonst ist ``.box/`` nie Teil dessen, was die Box holt (der Filter sperrt es)."""
    # CB-6: Was der Filter tut, entscheidet die Vereinigung der Einträge des Ordners (``fasse_zusammen``), nicht der einzelne Eintrag
    aktiv = aktive_folgen(e, q) | (aktiv_ordner or frozenset())
    if e.folgen is None:
        aus = {r: b for r, b in q.items() if not _kopie_datei(r) and not any(_passt_zu_folge(r, f) for f in aktiv)}
        for f in aktiv:
            pre = kp.kopie_pfad(f) + "/"
            aus.update({r: b for r, b in q.items() if r.startswith(pre)})
        return aus, []
    aus = {}
    if "serie.json" in q:
        aus["serie.json"] = q["serie.json"]
    fehlend: list[str] = []
    for f in e.folgen:
        if f in aktiv:
            pre = kp.kopie_pfad(f) + "/"
            aus.update({r: b for r, b in q.items() if r.startswith(pre)})
            continue
        treffer = {r: b for r, b in q.items() if _passt_zu_folge(r, f)}
        if not treffer:
            fehlend.append(f)
        aus.update(treffer)
    return aus, fehlend


KOPIE_OHNE_EINTRAG_S = 24 * 3600  # 5.4, P21: „Kopie ohne Eintrag“ wird erst gelöscht, wenn die Folge so lange nicht in ``kopien`` stand


def _original_bytes(dat: Mapping[str, int], folge: str) -> int:
    return sum(b for r, b in dat.items() if _passt_zu_folge(r, folge))


def rechne_plan(
    auswahl: Auswahl,
    quelle: QuellInfo,
    lokal: Mapping[str, Mapping[str, int]],
    frei: int,
    reserve: int,
    fest: Iterable[str] = (),
    *,
    nur_ohne_loeschen: bool = False,
    kopien_lokal: Mapping[str, Mapping[str, kp.Stuecke]] | None = None,
    ohne_seit: Mapping[str, float] | None = None,
    wall: float | None = None,
    _kopie_positionen: frozenset[int] | None = None,
    _tiefe: int = 0,
) -> Plan:
    """Der Plan nach 5.2.

    ``frei``: freier Platz (``f_bavail × f_frsize``). ``fest``: Ordner der spielenden Serie und der Warteschlange: sie sind nicht löschbar und
    fallen aus Kapazität und Summe heraus (G2-11), ihr Platz steckt schon nicht in ``frei``.
    ``nur_ohne_loeschen`` (O5 neu, beim Warten auf Bestätigung): nur die Stufe ``tobie``, Kapazität ist nur ``frei``,
    keine Löschliste.

    Schneller Start (``schneller-start.md`` 5.3, 5.4): ``kopien_lokal`` sind die lokal gelesenen, gültigen ``stuecke.json`` (``kopie.lies_kopien_lokal``);
    ohne sie (alte Aufrufer, Tests) gibt es keine „vollständigen“ Kopien und keine Löscharten ``r`` und ``k``, außer ``k`` für abgewählte Folgen.
    ``ohne_seit``: ``ordner/folge`` -> Wanduhr, seit der die Folge nicht mehr in ``kopien`` steht (``stand.ohne_kopie_seit``); ``wall``: jetzt, **nur bei
    sicherer Uhr** (``None``: die 24 Stunden laufen nicht ab, P53)."""
    fest = set(fest)
    kopien_gegeben = kopien_lokal is not None
    kopien_lokal = kopien_lokal or {}
    plan = Plan()
    # 1. Quelle je Eintrag
    q_je_ordner: dict[str, dict[str, int] | None] = {}
    for e in auswahl.eintraege:
        if e.ordner not in q_je_ordner:
            q_je_ordner[e.ordner] = quelle.ordner_dateien(e.ordner)
    # Start mit Polster (CP-2, GH-4): Eine ``stuecke.json``, die lokal liegt, mit der Quelle gleich groß ist und trotzdem nicht gültig gelesen wurde (unbekannte ``kopie_art`` oder kaputt),
    # macht die Folge nicht zur aktiven Kopie: Der Filter sperrt dann das Original nicht, und es wird geholt. Nur mit ``kopien_lokal`` vom Aufrufer.
    if kopien_gegeben:
        for o, q in q_je_ordner.items():
            if q is None:
                continue
            dat = lokal.get(o, {})
            schlecht = {
                k for k, b in q.items()
                if k.startswith(kp.KOPIE_ORDNER + "/") and k.count("/") == 2 and k.endswith("/" + kp.STUECKE_NAME) and dat.get(k) == b and k.split("/")[1] not in kopien_lokal.get(o, {})
            }
            if schlecht:
                q_je_ordner[o] = {k: b for k, b in q.items() if k not in schlecht}
    # 2. nicht gefunden (GB-9): der Eintrag kommt nicht in den Filter, zählt nicht und schützt seine lokale Kopie
    # AW3-Annahme: ``nicht_gefunden`` zählt weder zu ``weggelassen_anzahl`` noch zu ``fehlt_mb`` (eigener Zähler ``nicht_gefunden_anzahl``). Fehlt nur ein Teil eines
    # Folgen-Ziels, zählt der Eintrag dort mit und wird für den Rest trotzdem geholt.
    brauchbar: list[tuple[Eintrag, dict[str, int]]] = []
    akt_ordner: dict[str, frozenset[str]] = {}  # CB-6: ``ordner`` -> aktive Kopien aller Einträge des Ordners
    for e in auswahl.eintraege:
        qa = q_je_ordner[e.ordner]
        if qa is not None and e.kopien and (_kopie_positionen is None or e.position in _kopie_positionen):
            akt_ordner[e.ordner] = akt_ordner.get(e.ordner, frozenset()) | aktive_folgen(e, qa)
    for e in auswahl.eintraege:
        q = q_je_ordner[e.ordner]
        if q is None:
            plan.nicht_gefunden.append(e)
            plan.geschuetzt_ordner.add(e.ordner)
            continue
        dateien, fehlend = _schluessel_eintrag(e, q, akt_ordner.get(e.ordner))
        if fehlend:
            if e.folgen is not None:
                for f in fehlend:
                    plan.geschuetzt_folgen.add((e.ordner, f))
            if not dateien or (e.folgen is not None and all(f in fehlend for f in e.folgen)):
                plan.nicht_gefunden.append(e)
                plan.geschuetzt_ordner.add(e.ordner)  # kein Teil gefunden: die lokale Kopie bleibt ganz liegen
                continue
            plan.nicht_gefunden.append(e)  # ein Teil fehlt: der Rest wird behandelt wie jeder Eintrag
        brauchbar.append((e, dateien))

    def kopie_fertig(o: str, f: str, q: Mapping[str, int]) -> bool:
        """Die lokale Kopie ist vollständig **und** gleich der Kopie auf der Quelle (``stuecke.json`` und alle Stücke gleich groß, P50)."""
        st = kopien_lokal.get(o, {}).get(f)
        dat = lokal.get(o, {})
        if st is None or not kp.kopie_vollstaendig(f, st, dat):
            return False
        return all(q.get(p) == dat.get(p) for p in (kp.stuecke_pfad(f), *kp.stuecke_tracks(f, st)))

    # 3. Kapazität: frei + lokale Größe alles Löschbaren
    unloeschbar_ordner = set(fest) | plan.geschuetzt_ordner | set(auswahl.geschuetzt)

    def lokal_bytes_ordner(o: str) -> int:
        return lokale_bytes(lokal.get(o, {}))

    loeschbar_lokal = 0
    for o, dat in lokal.items():
        if o in unloeschbar_ordner:
            continue
        loeschbar_lokal += lokale_bytes(dat)
        for (po, pf) in plan.geschuetzt_folgen:
            if po == o:
                loeschbar_lokal -= sum(b for r, b in dat.items() if _passt_zu_folge(r, pf))
    kapazitaet = frei + loeschbar_lokal

    # 4. Reihenfolge durchgehen
    gezaehlt: set[tuple[str, str]] = set()
    gezaehlt_weg: set[tuple[str, str]] = set()
    summe = 0  # Summe des ``soll`` der genommenen Einträge
    bedarf_summe = 0
    streng_aus = False
    for e, dateien in brauchbar:
        if nur_ohne_loeschen and e.grund not in UEBERSPRINGEN:
            continue  # beim Warten nur ``tobie``
        schl = {(e.ordner, r): b for r, b in dateien.items()}
        lokal_ordner = lokal.get(e.ordner, {})
        # Spitzenbedarf beim Umstieg (5.3, B12): Das Original einer Folge, deren Kopie noch nicht vollständig ist, bleibt liegen und gibt keinen Platz frei;
        # die Kopie muss zusätzlich passen. Es zählt wie die übrigen Dateien des Eintrags (bleibt aber schon lokal, also ohne Bedarf).
        q_e = q_je_ordner[e.ordner] or {}
        for f in aktive_folgen(e, q_e) | akt_ordner.get(e.ordner, frozenset()):
            if (e.folgen is not None and f not in e.folgen) or not any(_passt_zu_folge(r, f) for r in q_e):
                continue
            if not kopie_fertig(e.ordner, f, q_e):
                schl.update({(e.ordner, r): b for r, b in lokal_ordner.items() if _passt_zu_folge(r, f)})
        neu_schl = {k: b for k, b in schl.items() if k not in gezaehlt}
        ist_fest = e.ordner in fest
        soll = 0 if ist_fest else sum(neu_schl.values())
        lokal_e = 0 if ist_fest else sum(lokal_ordner[r] for (_o, r) in neu_schl if r in lokal_ordner)
        bedarf = max(0, soll - lokal_e)
        if streng_aus:
            fits = False
        elif nur_ohne_loeschen:
            fits = bedarf_summe + bedarf + reserve <= frei
        else:
            fits = summe + soll + reserve <= kapazitaet
        if fits:
            plan.genommen.append(e)
            summe += soll
            bedarf_summe += bedarf
            gezaehlt |= set(schl)
            for k, b in schl.items():
                if k[1] in dateien:  # das gehaltene Original gehört nicht zu dem, was die Box holt
                    plan.dateien[k] = b
            continue
        # passt nicht
        plan.weggelassen.append(e)
        neu_weg = {k: b for k, b in schl.items() if k not in gezaehlt and k not in gezaehlt_weg}
        plan.fehlt_bytes += sum(neu_weg.values())
        gezaehlt_weg |= set(neu_weg)
        if e.grund in UEBERSPRINGEN:
            plan.uebersprungen.append(e.position)
        else:
            streng_aus = True
            if plan.weggelassen_ab is None:
                plan.weggelassen_ab = e.position
    plan.bedarf_bytes = bedarf_summe
    plan.umfang = fasse_zusammen(plan.genommen)
    # CB-6: Der Filter kennt nur die genommenen Einträge; zählt der Plan das Original wegen eines weggelassenen Eintrags mit ``kopien`` nicht mit, rechnet er noch einmal
    if _tiefe < 3:
        benutzt = frozenset(e.position for e in auswahl.eintraege if e.kopien and q_je_ordner.get(e.ordner) is not None) if _kopie_positionen is None else _kopie_positionen
        genommen = frozenset(e.position for e in plan.genommen if e.kopien)
        if genommen != benutzt:
            return rechne_plan(
                auswahl, quelle, lokal, frei, reserve, fest, nur_ohne_loeschen=nur_ohne_loeschen, kopien_lokal=kopien_lokal, ohne_seit=ohne_seit, wall=wall,
                _kopie_positionen=genommen, _tiefe=_tiefe + 1,
            )
    for e in plan.genommen:
        akt = aktive_folgen(e, q_je_ordner[e.ordner] or {})
        if akt:
            plan.kopie_aktiv[e.ordner] = plan.kopie_aktiv.get(e.ordner, frozenset()) | akt
    if nur_ohne_loeschen:
        return plan

    # 5. Löschliste (nur löschbare Ordner)
    in_auswahl: dict[str, int] = {}
    for e in auswahl.eintraege:
        in_auswahl[e.ordner] = min(in_auswahl.get(e.ordner, e.position), e.position)
    weg_position: dict[str, int] = {}  # Ordner -> Vorrang des (höchsten) weggelassenen Eintrags
    for e in plan.weggelassen:
        weg_position[e.ordner] = min(weg_position.get(e.ordner, e.position), e.position)
    spaet = 2**31
    a_liste: list[Einheit] = []
    b_liste: list[Einheit] = []
    for o, dat in lokal.items():
        if o in unloeschbar_ordner:
            continue
        zu = plan.umfang.get(o)
        if zu is not None:
            if zu.ganz:
                continue
            for folge, b in einheiten_im_ordner(dat).items():
                if folge in zu.folgen or (o, folge) in plan.geschuetzt_folgen:
                    continue
                gross = sum(bb for r, bb in dat.items() if _passt_zu_folge(r, folge))
                if o in weg_position:
                    # gemischter Fall (P5): Die ganze Serie steht noch in der Auswahl, wurde aber weggelassen: ihre Folgen sind Weggelassenes, nicht Abgewähltes
                    b_liste.append(Einheit(o, folge, gross, "b", weg_position[o]))
                elif auswahl.gekuerzt:
                    # gemischter Fall und ``gekuerzt`` (CB-2): Der Eintrag „ganze Serie“ kann am Listenende abgeschnitten worden sein. Die übrigen Folgen
                    # sind dann Weggelassenes (nur bei Platzbedarf, zuletzt), nicht Abgewähltes.
                    b_liste.append(Einheit(o, folge, gross, "b", spaet))
                else:
                    a_liste.append(Einheit(o, folge, gross, "a", spaet))
            continue
        gesamt = lokal_bytes_ordner(o)
        if o in in_auswahl:
            b_liste.append(Einheit(o, None, gesamt, "b", in_auswahl[o]))
        elif auswahl.gekuerzt:
            b_liste.append(Einheit(o, None, gesamt, "b", spaet))  # gekürzt: Weggelassenes, nicht Abgewähltes (G2-5)
        else:
            a_liste.append(Einheit(o, None, gesamt, "a", spaet))
    a_liste.sort(key=lambda u: (-u.bytes, u.name))
    b_liste.sort(key=lambda u: (-u.position, -u.bytes, u.name))  # niedrigster Vorrang zuerst, größte zuerst
    r_liste, k_liste = _kopie_einheiten(plan, auswahl, lokal, q_je_ordner, kopie_fertig, ohne_seit or {}, wall, spaet)
    # nur so viel Weggelassenes, wie der Bedarf verlangt (5.2 Punkt 5 b); ersetzte Originale und Kopien ohne Eintrag geben Platz frei, ohne Inhalt zu verlieren
    fehlt = bedarf_summe + reserve - frei - sum(u.bytes for u in a_liste) - sum(u.bytes for u in r_liste) - sum(u.bytes for u in k_liste)
    gewaehlt: list[Einheit] = []
    for u in b_liste:
        if fehlt <= 0:
            break
        gewaehlt.append(u)
        fehlt -= u.bytes
    plan.loeschliste = a_liste + r_liste + k_liste + gewaehlt
    return plan


def _original_vollstaendig(dat: Mapping[str, int], q: Mapping[str, int], folge: str) -> bool:
    """Das lokale Original der Folge liegt ganz da (CB-8): jede Datei der Quelle ist lokal gleich groß; fehlt die Folge auf der Quelle, genügt ein lokales Original."""
    lok = {r: b for r, b in dat.items() if _passt_zu_folge(r, folge)}
    if not lok:
        return False
    qf = {r: b for r, b in q.items() if _passt_zu_folge(r, folge)}
    return all(lok.get(r) == b for r, b in qf.items())


def _kopie_einheiten(
    plan: Plan, auswahl: Auswahl, lokal: Mapping[str, Mapping[str, int]], q_je_ordner: Mapping[str, Mapping[str, int] | None], kopie_fertig,
    ohne_seit: Mapping[str, float], wall: float | None, spaet: int,
) -> tuple[list[Einheit], list[Einheit]]:
    """Die Löscharten je **Folge** (5.4, P20, P38): ``r`` (ersetztes Original) und ``k`` (Kopie ohne Eintrag). Weder ``fest`` noch ``unloeschbar_ordner`` schützen sie
    (sonst bliebe das Original im Ordner des aufliegenden Tobies für immer liegen); es schützt nur der MPD-Pfadvergleich in ``Sync._loesche_einheit``.
    Nur Ordner der genommenen Einträge (die Quelle liefert sie, ihr Ordner bleibt).

    ``k`` **sofort** nur, wenn die Folge in keinem Eintrag der Auswahl mehr steht (P21) und die Auswahl nicht ``gekuerzt`` ist (CB-1: sonst kann sie nur abgeschnitten sein);
    sonst nach 24 Stunden, und nur bei vollständigem lokalem Original (CB-8)."""
    r_liste: list[Einheit] = []
    k_liste: list[Einheit] = []
    for o, zu in plan.umfang.items():
        dat = lokal.get(o)
        q = q_je_ordner.get(o)
        if not dat or q is None:
            continue
        # r: das Original einer Folge mit Kopie, sobald die Kopie lokal vollständig ist; eine Original-Datei oder (Start mit Polster 6.6, GB-11, hebt CB-9 auf) der Ordner einer Ordner-Folge
        for f in sorted(plan.kopie_aktiv.get(o, ())):
            if (o, f) in plan.geschuetzt_folgen or not kopie_fertig(o, f, q):
                continue
            if not any(_passt_zu_folge(r, f) for r in dat):
                continue  # kein lokales Original
            gross = _original_bytes(dat, f)
            if gross > 0:
                r_liste.append(Einheit(o, f, gross, "r", spaet))
        # k: ``.box/<folge>/`` einer Folge, die nicht (mehr) in ``kopien`` steht
        kopie_folgen = sorted({r.split("/")[1] for r in dat if r.startswith(kp.KOPIE_ORDNER + "/") and r.count("/") >= 2})
        for f in kopie_folgen:
            if f in zu.kopien or (o, f) in plan.geschuetzt_folgen:
                continue
            gross = sum(b for r, b in dat.items() if r.startswith(kp.kopie_pfad(f) + "/"))
            schluessel = f"{o}/{f}"
            in_auswahl = any(e.ordner == o and (e.folgen is None or f in e.folgen) for e in auswahl.eintraege)
            if not in_auswahl:
                if not auswahl.gekuerzt:
                    k_liste.append(Einheit(o, kp.kopie_pfad(f), gross, "k", spaet))
                continue
            if _original_vollstaendig(dat, q, f):  # das Original liegt lokal ganz da: die Kopie wartet 24 Stunden
                plan.kopie_wartet.add(schluessel)
                seit = ohne_seit.get(schluessel)
                if wall is not None and seit is not None and wall - seit >= KOPIE_OHNE_EINTRAG_S:
                    k_liste.append(Einheit(o, kp.kopie_pfad(f), gross, "k", spaet))
    r_liste.sort(key=lambda u: (-u.bytes, u.name))
    k_liste.sort(key=lambda u: (-u.bytes, u.name))
    return r_liste, k_liste


# --------------------------------------------------------------------------
# Löschgrenzen (5.4)
# --------------------------------------------------------------------------


def medien_bytes(lokal: Mapping[str, Mapping[str, int]]) -> int:
    return sum(lokale_bytes(d) for d in lokal.values())


def ueber_grenze(loesch: int, nenner: int) -> bool:
    return loesch * 100 > nenner * GRENZE_PROZENT


def obergrenze_bestaetigung(bytes_: int) -> int:
    """``bytes`` + 2 % (aufgerundet)."""
    return bytes_ + -(-bytes_ * BESTAETIGUNG_AUFSCHLAG_PROZENT // 100)


def platz_toleranz(bytes_noetig: int) -> int:
    return max(bytes_noetig * TOLERANZ_PROZENT // 100, TOLERANZ_MIN_BYTES)


# --------------------------------------------------------------------------
# Filter (5.3 Schritt 3)
# --------------------------------------------------------------------------


def maskiere(name: str, ende: bool = True) -> str:
    """Name für eine Filterzeile: ``*``, ``?``, ``[`` und ``\\`` ausschalten (Probe: ``a[1]*`` ohne Maskieren wird nicht übertragen).

    ``ende``: Der Name steht am Ende der Zeile; Leerraum am Ende steht dann als ``[ ]`` (rsync könnte ihn abschneiden)."""
    m = re.sub(r"([*?\[\\])", r"\\\1", name)
    if ende and m and m[-1] in " \t":
        m = m[:-1] + f"[{m[-1]}]"
    return m


def kopie_regeln(ordner: str, aktiv: Iterable[str]) -> list[str]:
    """Filterzeilen eines Serien-Ordners für die Box-Kopien (``schneller-start.md`` 5.2): **eine** gemeinsame Hilfe für den Hauptteil (``baue_filter``) und die Ziel-Phase (P3).

    ``aktiv``: die Folgen mit Kopie, deren ``stuecke.json`` in der Quellenliste des Laufs steht (``aktive_folgen``, P29); für jede andere gilt das Original wie ohne ``kopien``.
    Die Zeilen stehen **nach** den festen Ausschlüssen und **vor** den Includes der Serie; die letzte sperrt ``.box/`` für alles, was nicht aktiv ist
    (fremde, halbe und ``@``-Kopien nie holen) und steht **immer** da, auch ohne ``aktiv``::

        - /<ordner>/<folge>              je aktive Folge: das Original nicht holen
        + /<ordner>/.box/                (nur mit aktiven Folgen)
        + /<ordner>/.box/<folge>/***     je aktive Folge
        - /<ordner>/.box/***
    """
    m = maskiere(ordner)
    folgen = sorted(set(aktiv))
    zeilen = [f"- /{m}/{maskiere(f)}" for f in folgen]
    if folgen:
        zeilen.append(f"+ /{m}/{kp.KOPIE_ORDNER}/")
        zeilen += [f"+ /{m}/{kp.KOPIE_ORDNER}/{maskiere(f, ende=False)}/***" for f in folgen]
    zeilen.append(f"- /{m}/{kp.KOPIE_ORDNER}/***")
    return zeilen


def baue_filter(
    ausschluesse: Sequence[str],
    nie: Sequence[str],
    spielende: Sequence[str],
    umfang: Mapping[str, Zusammen],
    kopie_aktiv: Mapping[str, Iterable[str]] | None = None,
) -> str:
    """Alle Regeln in fester Reihenfolge (GB-1, G2-9): (1) spielende Datei, (2) ``AUSSCHLUESSE``, (3) ``NIE_AUF_DIE_BOX``,
    (4) Includes der Auswahl, (5) ``- *`` als letzte Regel. Jede Zeile trägt ``+ `` oder ``- ``, damit nie ein ``#`` oder ``;`` am Anfang steht.

    ``spielende``: bereits maskierte Pfade mit ``/`` am Anfang (wie bisher die ``--exclude``-Argumente).

    ``kopie_aktiv`` („Schneller Start“, 5.2): ``ordner`` -> Folgen mit Kopie (``Plan.kopie_aktiv``). Ist es angegeben (auch leer), steht je Ordner ``kopie_regeln`` vor den
    Includes der Serie (nach ``+ /<ordner>/``, dort bleibt ``+ /<ordner>/`` für alles unverändert); ohne Angabe (``None``) gibt es keine Kopie-Zeilen (der Filter von früher)."""
    zeilen: list[str] = [f"- {s}" for s in spielende]
    zeilen += [f"- {a}" for a in ausschluesse]
    zeilen += [f"- {n}" for n in nie]
    for o in sorted(umfang):
        z = umfang[o]
        m = maskiere(o)
        if kopie_aktiv is not None:
            zeilen += kopie_regeln(o, kopie_aktiv.get(o, ()))
        zeilen.append(f"+ /{m}/")
        if z.ganz:
            zeilen.append(f"+ /{m}/***")
        else:
            zeilen.append(f"+ /{m}/serie.json")
            for f in sorted(z.folgen):
                mf = maskiere(f)
                zeilen.append(f"+ /{m}/{mf}")
                zeilen.append(f"+ /{m}/{maskiere(f, ende=False)}/***")
    zeilen.append("- *")
    return "\n".join(zeilen) + "\n"


def schreibe_filter(pfad: Path, text: str) -> None:
    """``var/auswahl.filter``: atomar, Rechte 600."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_name(pfad.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(text.encode("utf-8", "surrogateescape"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, pfad)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


# --------------------------------------------------------------------------
# Vergleich Auswahl gegen Bibliothek (5.5)
# --------------------------------------------------------------------------


def weicht_ab(
    auswahl: Auswahl, lokal: Mapping[str, Mapping[str, int]], ignoriert: Iterable[str] = (), kopien_lokal: Mapping[str, Mapping[str, kp.Stuecke]] | None = None,
) -> bool:
    """Ändert sich der Plan gegenüber der lokalen Bibliothek? Ein ausgewählter Eintrag fehlt, oder ein nicht ausgewählter ist noch da.

    ``ignoriert``: Serien-IDs, die der letzte Lauf bewusst weggelassen hat oder auf der Quelle nicht fand (5.5): sie zählen nicht.
    Bei ``gekuerzt`` ist ein lokaler Ordner außerhalb der Liste Weggelassenes, nicht Abgewähltes.

    Schneller Start (5.3, BX7): Eine Folge in ``kopien`` mit **vollständiger** lokaler Kopie (``kopien_lokal``) zählt als vorhanden, auch wenn ihr Original
    (als ersetztes Original) gelöscht ist; sonst meldete die Box nach dem Löschen dauernd „weicht ab“."""
    ignoriert = set(ignoriert)
    kopien_lokal = kopien_lokal or {}
    umfang = fasse_zusammen(e for e in auswahl.eintraege if e.serie not in ignoriert)
    alle_ordner = {e.ordner for e in auswahl.eintraege}
    for o, z in umfang.items():
        dat = lokal.get(o)
        if dat is None:
            return True
        for f in z.kopien:  # CB-3: eine Folge in ``kopien`` ohne vollständige lokale Kopie (auch wenn das Original da ist) ist eine Abweichung
            st = kopien_lokal.get(o, {}).get(f)
            if st is None or not kp.kopie_vollstaendig(f, st, dat):
                return True
        if not z.ganz:
            if "serie.json" not in dat:
                return True
            for f in z.folgen:
                if not any(_passt_zu_folge(r, f) for r in dat):
                    st = kopien_lokal.get(o, {}).get(f)
                    if f in z.kopien and st is not None and kp.kopie_vollstaendig(f, st, dat):
                        continue
                    return True
    if auswahl.gekuerzt:
        return False
    for o, dat in lokal.items():
        if o in auswahl.geschuetzt:
            continue
        if o not in alle_ordner:
            return True
        z = umfang.get(o)
        if z is not None and not z.ganz:
            for f in einheiten_im_ordner(dat):
                if f not in z.folgen:
                    return True
    return False


# --------------------------------------------------------------------------
# Speicher ``var/auswahl.json`` (data-model.md 1.6)
# --------------------------------------------------------------------------


def _leerer_stand() -> dict[str, Any]:
    return {
        "genommen": 0, "weggelassen_anzahl": 0, "weggelassen_ab": None, "uebersprungen": [], "weggelassen_beispiele": [],
        "nicht_gefunden_anzahl": 0, "fehlt_mb": 0, "wartet": None, "abgelehnt": None, "ignoriert": [],
    }


def _jetzt_iso(wall: float) -> str:
    return datetime.fromtimestamp(wall, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _iso_wall(text: object) -> float | None:
    if not isinstance(text, str):
        return None
    try:
        t = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t if t.tzinfo is not None else t.replace(tzinfo=timezone.utc)).timestamp()


@dataclass(slots=True)
class _Datei:
    auswahl: Auswahl | None
    stand: dict[str, Any]
    bestaetigung: dict[str, Any] | None
    loeschprotokoll: list[dict[str, Any]]
    sperre: int | None
    bestaetigung_rsync: dict[str, Any] | None = None


def _pruefe_datei(roh: dict[str, Any]) -> _Datei:
    a_roh = roh.get("auswahl")
    a = None
    if a_roh is not None:
        a = auswahl_aus_roh(a_roh)
        if a is None:
            raise Ungueltig("auswahl_ungueltig", "gespeicherte Auswahl nicht lesbar")
    stand = _leerer_stand()
    s = roh.get("stand")
    if isinstance(s, dict):
        for k, v in s.items():
            stand[k] = v
    # Schneller Start (5.4, P39): ``stand.ohne_kopie_seit`` = ``{"<ordner>/<folge>": "<ISO-Zeit>"}``; Fehlerhaftes fällt weg (die Frist beginnt dann neu)
    seit = stand.get("ohne_kopie_seit")
    if seit is not None:
        stand["ohne_kopie_seit"] = (
            {k: v for k, v in seit.items() if isinstance(k, str) and _iso_wall(v) is not None} if isinstance(seit, dict) else {}
        )
    def best_ok(b: object) -> dict[str, Any] | None:
        return b if isinstance(b, dict) and _ganz(b.get("revision")) and _ganz(b.get("bytes_max")) else None

    best = best_ok(roh.get("bestaetigung"))
    best_rsync = best_ok(roh.get("bestaetigung_rsync"))
    prot = [
        {"zeit": p["zeit"], "bytes": p["bytes"]}
        for p in roh.get("loeschprotokoll", []) if isinstance(p, dict) and isinstance(p.get("zeit"), str) and _ganz(p.get("bytes"))
    ]
    sp = roh.get("sperre")
    sperre = sp.get("revision") if isinstance(sp, dict) and _ganz(sp.get("revision")) else None
    return _Datei(a, stand, best, prot, sperre, best_rsync)


_NICHT_ANGEGEBEN: Any = object()  # ``setze_wartet`` ohne ``gesehen``: keine Prüfung der Bestätigung (ältere Aufrufer)


class AuswahlSpeicher:
    """Die Auswahl, der Stand ihrer Umsetzung, die gespeicherte Bestätigung, das Löschprotokoll und die Sperre je Revision.

    Drei Zustände für ``sync`` (P7, P8): **nie gesehen** (``auswahl is None`` und nicht ``ungueltig_ohne_stand``: die Box spiegelt wie bisher),
    **gespeichert** (``auswahl`` da: ihr Stand gilt, auch wenn das Thema fehlt oder leer ist) und **ungültig ohne Stand**
    (``ungueltig_ohne_stand``: die Box holt nichts und löscht nichts).

    Geschrieben wird nur bei Annahme einer Auswahl, am Ende eines Syncs, beim Wechsel in ``wartet`` und bei der Bestätigung (1.7).
    ``abgelehnt`` und „die letzte Nachricht war ungültig“ stehen nur im Arbeitsspeicher, bis ein anderer Anlass schreibt.
    Alle Zugriffe laufen über eine Sperre: ``ha`` (Schleife) und ``sync`` (Thread) benutzen den Speicher."""

    def __init__(self, verzeichnis: str | Path) -> None:
        self.verzeichnis = Path(verzeichnis)
        self.pfad = self.verzeichnis / NAME
        self.filter_pfad = self.verzeichnis / FILTER_NAME
        self.auswahl: Auswahl | None = None
        self.stand: dict[str, Any] = _leerer_stand()
        self.bestaetigung: dict[str, Any] | None = None  # Grund ``auswahl`` (data-model.md 1.6)
        #: # AW3-Annahme: Ein Plan, der die Auswahl-Grenze **und** den rsync-Schutz berührt, braucht zwei Bestätigungen; jede behält die andere.
        #: Die zweite steht als eigenes Feld ``bestaetigung_rsync`` in der Datei.
        self.bestaetigung_rsync: dict[str, Any] | None = None
        self.loeschprotokoll: list[dict[str, Any]] = []
        self.sperre: int | None = None
        self.ungueltig_ohne_stand = False
        self.quelle = "neu"
        self.schreibungen = 0
        self._lock = threading.RLock()
        self._schreib_lock = threading.Lock()

    # -- Laden und Schreiben ------------------------------------------------------

    def laden(self) -> str:
        """Beim Start (auch ohne Netz). Gibt die Quelle zurück (``datei``, ``neu``, ``bak``, ``standard``)."""
        d, self.quelle = lade_zustandsdatei(self.pfad, _pruefe_datei, lambda: _Datei(None, _leerer_stand(), None, [], None))
        with self._lock:
            self.auswahl, self.stand = d.auswahl, d.stand
            self.bestaetigung, self.loeschprotokoll, self.sperre = d.bestaetigung, d.loeschprotokoll, d.sperre
            self.bestaetigung_rsync = d.bestaetigung_rsync
            self.stand["abgelehnt"] = None  # abgelehnt gilt nur für die laufende Verbindung (nicht geschrieben)
        if self.auswahl is not None:
            logge("auswahl", "INFO", "geladen", self.quelle, daten={"revision": self.auswahl.revision, "eintraege": len(self.auswahl.eintraege)})
        return self.quelle

    def _als_json(self) -> dict[str, Any]:
        with self._lock:
            stand = copy.deepcopy(self.stand)
            stand["abgelehnt"] = None  # nur im Speicher
            return {
                "schema_version": 1,
                "auswahl": copy.deepcopy(dict(self.auswahl.roh)) if self.auswahl is not None else None,
                "stand": stand,
                "bestaetigung": copy.deepcopy(self.bestaetigung),
                "bestaetigung_rsync": copy.deepcopy(self.bestaetigung_rsync),
                "loeschprotokoll": copy.deepcopy(self.loeschprotokoll),
                "sperre": {"revision": self.sperre} if self.sperre is not None else None,
            }

    def speichern(self) -> None:
        """Atomar schreiben (Rechte 600). Blockierend; ein Thread oder eine Schleife, die kurz wartet, ruft es auf."""
        with self._schreib_lock:
            daten = self._als_json()
            schreibe_atomar(self.pfad, daten)
            try:
                os.chmod(self.pfad, 0o600)
            except OSError:
                pass
            self.schreibungen += 1

    # -- Zustände -------------------------------------------------------------------

    @property
    def hat_auswahl(self) -> bool:
        return self.auswahl is not None

    def folgen_ziele(self) -> dict[str, frozenset[str]]:
        """Serien-ID -> Folgen, die die Auswahl für diese Serie holt; nur Serien, die **ausschließlich** über Folgen-Ziele in der Auswahl stehen.
        Für die Bibliothek (B4): Eine Folge außerhalb davon fehlt gewollt, kein Fehler."""
        with self._lock:
            a = self.auswahl
            if a is None:
                return {}
            ganz = {e.serie for e in a.eintraege if e.folgen is None}
            je: dict[str, set[str]] = {}
            for e in a.eintraege:
                if e.folgen is not None and e.serie not in ganz:
                    je.setdefault(e.serie, set()).update(e.folgen)
            return {k: frozenset(v) for k, v in je.items()}

    def kopien_je_ordner(self) -> dict[str, frozenset[str]]:
        """Schneller Start: ``ordner`` -> Folgen mit Box-Kopie laut gespeicherter Auswahl (Vereinigung der Einträge). Für die Bibliothek (5.3); ohne Auswahl leer."""
        with self._lock:
            a = self.auswahl
            if a is None:
                return {}
            return {o: z.kopien for o, z in fasse_zusammen(a.eintraege).items() if z.kopien}

    def ohne_kopie_seit(self) -> dict[str, float]:
        """``ordner/folge`` -> Wanduhr (Unix-Sekunden), seit der die Folge nicht mehr in ``kopien`` steht (``stand.ohne_kopie_seit``, 5.4, P39)."""
        with self._lock:
            seit = self.stand.get("ohne_kopie_seit") or {}
            return {k: t for k, v in seit.items() if (t := _iso_wall(v)) is not None}

    def fuehre_ohne_kopie_nach(self, wartet: Iterable[str], wall: float, zeit_ok: bool) -> bool:
        """Den Zeitpunkt „nicht in ``kopien`` seit“ nachführen: neue Folgen in ``wartet`` bekommen ``wall`` (**nur** bei ``zeit_ok``, P53), Folgen, die nicht mehr
        warten (wieder in ``kopien`` oder die Kopie ist weg), fallen weg. Gibt zurück, ob sich etwas geändert hat (der Aufrufer schreibt dann ``speichern``)."""
        wartet = set(wartet)
        with self._lock:
            alt = dict(self.stand.get("ohne_kopie_seit") or {})
            neu = {k: v for k, v in alt.items() if k in wartet}
            if zeit_ok:
                for k in wartet:
                    neu.setdefault(k, _jetzt_iso(wall))
            if neu == alt:
                return False
            if neu:
                self.stand["ohne_kopie_seit"] = neu
            else:
                self.stand.pop("ohne_kopie_seit", None)
            return True

    def wartet_aktiv(self) -> bool:
        with self._lock:
            return self.stand.get("wartet") is not None

    # -- Annehmen (``ha``) -----------------------------------------------------------

    def annehmen(self, a: Auswahl) -> None:
        """Eine neue, gültige Auswahl übernehmen und schreiben. Ändert sich die Auswahl, verfällt das Warten und die Bestätigung
        (5.4); die Sperre je Revision wird zurückgesetzt (G2-14)."""
        with self._lock:
            geaendert = self.auswahl is None or self.auswahl.revision != a.revision
            self.auswahl = a
            self.ungueltig_ohne_stand = False
            self.stand["abgelehnt"] = None
            if geaendert:
                self.stand["wartet"] = None
                self.stand.pop("wartet_ordner", None)
                self.bestaetigung = None
                self.bestaetigung_rsync = None
                self.sperre = None
        self.speichern()

    def markiere_ungueltig(self) -> None:
        """Eine ungültige Nachricht kam: ohne gespeicherten Stand holt die Box nichts (P8). Mit Stand ändert sich nichts."""
        with self._lock:
            if self.auswahl is None:
                self.ungueltig_ohne_stand = True

    def setze_abgelehnt(self, revision: int, grund: str) -> None:
        with self._lock:
            self.stand["abgelehnt"] = {"revision": revision, "grund": grund}

    # -- Bestätigung (``app``) ---------------------------------------------------------

    def wartet(self) -> dict[str, Any] | None:
        with self._lock:
            w = self.stand.get("wartet")
            return dict(w) if w else None

    def bestaetige(self, revision: int, bytes_: int, anzahl: int) -> str | None:
        """Prüft den Befehl ``loeschen_bestaetigen`` gegen den **wartenden** Plan (5.4). Gibt ``None`` zurück, wenn er angenommen wurde,
        sonst den Fehlercode ``nichts_wartet`` oder ``stand_veraltet``. Angenommen: gespeichert als Obergrenze (``bytes`` + 2 % und Namensmenge);
        das Warten endet (``wartet`` = ``null``), die Sperre fällt weg.

        # AW3-Annahme: Mit der Bestätigung steht ``status.auswahl.wartet`` auf ``null`` (ein zweiter Befehl ergibt ``nichts_wartet``,
        idempotent nach 3.7); der Lauf holt die Bestätigung beim nächsten Sync ab."""
        with self._lock:
            w = self.stand.get("wartet")
            if not w:
                return "nichts_wartet"
            if w["revision"] != revision or w["bytes"] != bytes_ or w["anzahl"] != anzahl:
                return "stand_veraltet"
            grund = w.get("grund", "auswahl")
            best = {
                "revision": revision,
                "bytes_max": obergrenze_bestaetigung(bytes_),
                "ordner": list(self.stand.get("wartet_ordner", [])),
                "grund": grund,
                "anzahl": anzahl,
            }
            if grund == "rsync":
                self.bestaetigung_rsync = best
            else:
                self.bestaetigung = best
            self.stand["wartet"] = None
            self.stand.pop("wartet_ordner", None)
            self.sperre = None
        self.speichern()
        return None

    # -- Sync ----------------------------------------------------------------------------

    def merke_stand(self, stand: Mapping[str, Any]) -> None:
        """Den Stand des laufenden Plans im Arbeitsspeicher halten (geschrieben wird am Ende, beim Warten oder nach einem Abbruch mit Löschen)."""
        with self._lock:
            self.stand.update(stand)

    def setze_wartet(
        self, revision: int, wartet: Mapping[str, Any], namen: Sequence[str], stand: Mapping[str, Any], gesehen: Any = _NICHT_ANGEGEBEN
    ) -> bool:
        """Der Lauf zur Revision ``revision`` wartet auf die Bestätigung. Kam inzwischen eine neuere Revision (Konkurrenz, G2-14), gilt das
        Warten nicht mehr: ``annehmen`` hat es verworfen und die Box rechnet neu.

        ``gesehen`` (CB-7): die Bestätigung (oder ``None``), die der Lauf bei seiner Prüfung vorfand. Liegt jetzt eine andere (sie kam während des Laufs),
        wird nichts verändert und ``False`` zurückgegeben: Die neue Bestätigung geht nicht verloren, der Lauf wartet nicht. Sonst ``True``."""
        with self._lock:
            if self.auswahl is None or self.auswahl.revision != revision:
                return True
            if gesehen is not _NICHT_ANGEGEBEN:
                aktuell = self.bestaetigung_rsync if wartet.get("grund") == "rsync" else self.bestaetigung
                aktuell = dict(aktuell) if aktuell is not None and aktuell.get("revision") == revision else None
                if aktuell != gesehen:
                    return False
            gleich = (
                self.stand.get("wartet") == dict(wartet) and self.stand.get("wartet_ordner") == list(namen)
                and all(self.stand.get(k) == v for k, v in stand.items()) and self.sperre == revision
            )
            self.stand.update(stand)
            self.stand["wartet"] = dict(wartet)
            self.stand["wartet_ordner"] = list(namen)
            if wartet.get("grund") == "rsync":
                self.bestaetigung_rsync = None  # nur die Bestätigung, die nicht gereicht hat; die andere Grenze bleibt bestätigt
            else:
                self.bestaetigung = None
            self.sperre = revision  # im Zustand wartet gilt die Sperre für die ganze Revision
        if not gleich:  # ein Wiederholungslauf im selben Zustand schreibt nicht noch einmal (Schreibbudget, 1.7)
            self.speichern()
        return True

    def setze_fertig(self, revision: int, stand: Mapping[str, Any]) -> None:
        """Ende eines Syncs ohne Warten: Stand, Sperre je Revision, Bestätigung erledigt. Nur für die Revision, die noch gilt."""
        with self._lock:
            if self.auswahl is None or self.auswahl.revision != revision:
                return
            self.stand.update(stand)
            self.stand["wartet"] = None
            self.stand.pop("wartet_ordner", None)
            self.bestaetigung = None
            self.bestaetigung_rsync = None
            self.sperre = revision
        self.speichern()

    def protokolliere_loeschen(self, bytes_: int, wall: float) -> None:
        with self._lock:
            self.loeschprotokoll.append({"zeit": _jetzt_iso(wall), "bytes": int(bytes_)})
            self._beschneide_protokoll(wall)

    def _beschneide_protokoll(self, wall: float) -> None:
        self.loeschprotokoll = [p for p in self.loeschprotokoll if (t := _iso_wall(p["zeit"])) is not None and wall - t <= PROTOKOLL_FENSTER_S]

    def geloescht_letzte_24h(self, wall: float) -> int:
        with self._lock:
            return sum(p["bytes"] for p in self.loeschprotokoll if (t := _iso_wall(p["zeit"])) is not None and 0 <= wall - t <= PROTOKOLL_FENSTER_S)

    def bestaetigt_fuer(self, revision: int, grund: str) -> dict[str, Any] | None:
        with self._lock:
            b = self.bestaetigung_rsync if grund == "rsync" else self.bestaetigung
            if b is not None and b.get("revision") == revision:
                return dict(b)
            return None

    # -- Status ----------------------------------------------------------------------------

    def status(self) -> dict[str, Any] | None:
        """``status.auswahl`` (``mqtt-v1.md`` 3.3). ``None`` nur, wenn nie eine Auswahl umgesetzt wurde und nichts abgelehnt wurde.

        # AW3-Annahme: Vor dem ersten Lauf nach der Annahme stehen die Zahlen auf 0; wurde eine Auswahl abgelehnt, bevor je eine umgesetzt wurde,
        ist das Objekt da (``revision`` 0, ``auswahl_id`` leer), damit ``abgelehnt`` sichtbar bleibt."""
        with self._lock:
            s = self.stand
            a = self.auswahl
            if a is None and s.get("abgelehnt") is None:
                return None
            return {
                # umgesetzt: die Revision des letzten Plans; vor dem ersten Lauf die angenommene (die Zahlen stehen dann auf 0)
                "revision": s["revision"] if "revision" in s else (a.revision if a is not None else 0),
                "auswahl_id": s["auswahl_id"] if "auswahl_id" in s else (a.auswahl_id if a is not None else ""),
                "genommen": s["genommen"],
                "weggelassen_anzahl": s["weggelassen_anzahl"],
                "weggelassen_ab": s["weggelassen_ab"],
                "uebersprungen": list(s["uebersprungen"]),
                "weggelassen_beispiele": list(s["weggelassen_beispiele"]),
                "nicht_gefunden_anzahl": s["nicht_gefunden_anzahl"],
                "fehlt_mb": s["fehlt_mb"],
                "wartet": dict(s["wartet"]) if s.get("wartet") else None,
                "abgelehnt": dict(s["abgelehnt"]) if s.get("abgelehnt") else None,
            }


def stand_aus_plan(plan: Plan, auswahl: Auswahl | None = None) -> dict[str, Any]:
    """Die Felder von ``stand`` (und ``status.auswahl``) aus einem Plan.

    ``revision`` und ``auswahl_id`` gehören zum Plan (nicht zur zuletzt angenommenen Nachricht): ``status.auswahl.revision`` ist die Revision, die die
    Box **umgesetzt** hat, und HA liest ``weggelassen_ab`` und ``uebersprungen`` als Positionen in der Liste genau dieser Revision.
    # AW3-Annahme: Beide stehen zusätzlich in ``stand`` der Datei (data-model.md nennt sie dort nicht).

    ``ignoriert`` (nicht im Status): Serien-IDs, die der Lauf weggelassen hat oder nicht fand; ``app`` vergleicht ohne sie (5.5)."""
    kopf: dict[str, Any] = {"revision": auswahl.revision, "auswahl_id": auswahl.auswahl_id} if auswahl is not None else {}
    return {
        **kopf,
        "genommen": len(plan.genommen),
        "weggelassen_anzahl": plan.weggelassen_anzahl,
        "weggelassen_ab": plan.weggelassen_ab,
        "uebersprungen": sorted(plan.uebersprungen),
        "weggelassen_beispiele": [e.serie for e in plan.weggelassen[:WEGGELASSEN_BEISPIELE]],
        "nicht_gefunden_anzahl": len(plan.nicht_gefunden),
        "fehlt_mb": plan.fehlt_mb,
        "ignoriert": sorted({e.serie for e in plan.weggelassen} | {e.serie for e in plan.nicht_gefunden}),
    }
