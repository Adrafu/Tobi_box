"""Auswahl je Box: HA-Teil (``docs/designs/auswahl-je-box.md``, Rev. 3; Verträge ``mqtt-v1.md`` 3.9 und 5.4, ``data-model.md`` 1.6).

HA berechnet, welche Einträge auf die Boxen sollen, und veröffentlicht die geordnete Liste auf ``tobibox/auswahl`` (retained). Die Boxen
rechnen den Platz und setzen sie um. Dieses Modul hat zwei Teile:

* **Reine Funktionen** (``berechne``, ``baue_nachricht``, ``bytes_halten``, ``auswahl_id_von``): ohne Hub, ohne Uhr (die Zeit ist ein Parameter),
  ohne Dateien. Sie sind die Grundlage der Tests (Design 8, „HA, rein“).
* **``Auswahl``** (``hub.auswahl``): hält ``auswahl.json`` (Altersgrenze, letzte Revision, zuletzt veröffentlichte Auswahl, Stichtag ``neu_ab``,
  Zähler „fehlt in Prüfung“), rechnet nach den Auslösern von 4.3, schützt vor unvollständigen Prüfungen, veröffentlicht und liest den Stand der Boxen.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import logging
import os
import secrets
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import dateien
from .boxkopie_plan import kopien_buendeln
from .const import (
    AUSWAHL_ALTER_MAX,
    AUSWAHL_BUENDEL_S,
    AUSWAHL_BYTES_TOLERANZ_PROZENT,
    AUSWAHL_DATEI,
    AUSWAHL_FEHLT_PRUEFUNGEN,
    AUSWAHL_HISTORIE_MAX,
    AUSWAHL_KOPIEN_BUENDEL_S,
    AUSWAHL_MAX_BYTES,
    AUSWAHL_NEU_TAGE,
    AUSWAHL_SCHEMA,
    AUSWAHL_SERIE_JSON_BYTES,
    AUSWAHL_START_WARTE_S,
    AUSWAHL_TRACK_BYTES,
    GRUENDE,
    THEMA_AUSWAHL_VERSION,
)
from .fehler import TobiboxFehler
from .util import iso, jetzt as jetzt_utc, parse_iso

if TYPE_CHECKING:
    from .hub import Hub

_LOGGER = logging.getLogger(__name__)

#: Reihenfolge der Stufen = Vorrang (Design 4.1)
RANG = {g: i for i, g in enumerate(GRUENDE)}

Schluessel = tuple[str, str]

#: Grund einer vor dem Umbau veröffentlichten Auswahl (Stufe ``immer``, Ohne Überraschung 04.12.): HA liest ihn beim Laden von ``auswahl.json`` weiter, damit der
#: gespeicherte Stand nicht verworfen wird; er zählt wie ``tobie`` und wird nie mehr gesendet (die nächste Veröffentlichung hat ihn nicht)
ALTER_GRUND = "immer"


# --------------------------------------------------------------------------
# Reine Funktionen
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class SerieDaten:
    """Was die Berechnung von einer Serie braucht (aus ``serie.json`` und dem Zwischenspeicher der Prüfung)."""

    id: str
    ordner: str
    typ: str
    angelegt_am: str
    folgen: tuple[str, ...]
    #: Folge -> geschätzte Bytes (Design 4.2: Größe der vorhandenen Folge, bei Folgen-Ordnern 4 KiB je Track zusätzlich)
    folge_bytes: Mapping[str, int] = field(default_factory=dict)
    auf_boxen: bool = False
    auf_boxen_am: str | None = None
    #: Eintrags-Alter (``eintrags_alter``) oder ``None``
    alter: int | None = None
    #: ``eingang_am`` der Folgen (nur gültige ISO-Zeiten)
    eingaenge: tuple[str, ...] = ()
    #: Folge -> Bytes der **fertigen Box-Kopie** (Stücke plus 4096 je Stück plus ``stuecke.json``, Schneller Start 5.1); leer = keine Kopien (dann bleibt alles wie vor S2)
    kopien: Mapping[str, int] = field(default_factory=dict)


@dataclass
class Berechnung:
    """Ergebnis von ``berechne``: die geordneten Einträge, die Ziele, die in der Bibliothek fehlen, und ob Namen wegfielen."""

    eintraege: list[dict[str, Any]]
    #: Schlüssel von Tobie-Zielen, deren Serie oder Folge in der Bibliothek fehlt (für das vorsichtige Entfernen, 4.3)
    fehlend: set[Schluessel]
    #: Namen, die die Box nicht annimmt oder JSON nicht trägt, wurden weggelassen. Seit Runde 4 (CH-3) setzt das **nicht** ``gekuerzt``: nur eine WARNING
    namen_weggelassen: bool = False
    #: die weggelassenen Namen mit Serien-ID (für die WARNING im Protokoll, Design 4.5: „meldet es“)
    weggelassene_namen: list[str] = field(default_factory=list)
    #: einzelne Folgen von Folgen-Zielen, die in der Bibliothek fehlen (Serie da, Folge nicht): auch sie werden erst nach zwei Prüfungen entfernt (CH-5)
    fehlende_folgen: set[tuple[str, str]] = field(default_factory=set)


def schluessel(e: Mapping[str, Any]) -> Schluessel:
    """Ein Eintrag der Auswahl ist eindeutig durch Serie und Art: ganze Serie oder Folgen-Liste (gemischter Fall, Design 4.1)."""
    return (e["serie"], "folgen" if "folgen" in e else "ganz")


def _kodierbar(name: str) -> bool:
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def ordner_gueltig(name: Any) -> bool:
    """Die Prüfregel der Box für ``ordner`` (``mqtt-v1.md`` 3.9): HA schickt nichts, was die Box verwerfen würde."""
    if not isinstance(name, str) or not name or not _kodierbar(name):
        return False
    if len(name.encode("utf-8")) > 255 or "/" in name or "\\" in name or name in (".", ".."):
        return False
    if any(ord(c) < 32 or ord(c) == 127 for c in name):
        return False
    return name[0] not in ".@#$_" and name.lower() != "eingang"


def folge_gueltig(name: Any) -> bool:
    """``folgen`` sind Dateinamen ohne ``/`` und ``\\``."""
    return isinstance(name, str) and bool(name) and _kodierbar(name) and "/" not in name and "\\" not in name and name not in (".", "..")


def _zeit_schluessel(text: Any) -> tuple[int, float]:
    """Aufsteigend nach Zeit; ungültig oder fehlend zuletzt."""
    z = parse_iso(text)
    return (0, z.timestamp()) if z else (1, 0.0)


def berechne(
    serien: Mapping[str, SerieDaten],
    zuordnungen: Mapping[str, Mapping[str, Any]],
    *,
    alter_grenze: int | None,
    neu_ab: datetime | None,
    jetzt: datetime,
) -> Berechnung:
    """Die Auswahl nach den Regeln von Design 4.1 (Vorrang ``tobie`` > ``haekchen`` > ``alter`` > ``neu``).

    ``serien``: alle Einträge der Bibliothek (Serien-ID -> Daten). ``zuordnungen``: ``config.json``, Abschnitt ``zuordnungen``.
    ``alter_grenze``: 0 bis 18 oder ``None`` (aus). ``neu_ab``: Stichtag (Design 4.4); ``None`` = nichts gilt als neu. ``jetzt``: die Uhr (Parameter für die Tests)."""
    weggelassen = False
    namen: list[str] = []
    fehlend: set[Schluessel] = set()
    fehlende_folgen: set[tuple[str, str]] = set()

    def eintrag(sd: SerieDaten, grund: str, folgen: list[str] | None = None) -> dict[str, Any] | None:
        nonlocal weggelassen
        # AW2-Annahme: HA schickt keinen Namen, den die Box verwerfen würde (Prüfregel ``mqtt-v1.md`` 3.9; nicht nur ungültiges UTF-8), lässt ihn weg,
        # meldet es im Protokoll und setzt ``gekuerzt: true``. Sonst zählte die Box zu viele ungültige Einträge (mehr als 1 %, mindestens 3) und verwürfe die ganze Nachricht.
        if not ordner_gueltig(sd.ordner):
            weggelassen = True
            namen.append(f"{sd.id}: {ascii(sd.ordner)}")
            return None
        def groesse(n: str) -> int:
            return sd.kopien[n] if n in sd.kopien else sd.folge_bytes.get(n, 0)  # eine Folge mit Kopie rechnet mit den Stücken statt mit dem Original (5.1)

        if folgen is None:
            summe = AUSWAHL_SERIE_JSON_BYTES + sum(groesse(n) for n in sd.folgen)
            e: dict[str, Any] = {"serie": sd.id, "ordner": sd.ordner, "grund": grund, "bytes": summe}
            mit_kopie = [n for n in sd.folgen if n in sd.kopien and folge_gueltig(n)]
            if mit_kopie:
                e["kopien"] = mit_kopie  # das Feld nur, wenn es Kopien gibt (alte ``auswahl_id`` bleiben gleich)
            return e
        gueltig = [n for n in folgen if folge_gueltig(n)]
        if len(gueltig) != len(folgen):
            weggelassen = True
            namen.extend(f"{sd.id}/{ascii(n)}" for n in folgen if not folge_gueltig(n))
        if not gueltig:
            return None
        summe = AUSWAHL_SERIE_JSON_BYTES + sum(groesse(n) for n in gueltig)
        e = {"serie": sd.id, "ordner": sd.ordner, "grund": grund, "bytes": summe, "folgen": gueltig}
        mit_kopie = [n for n in gueltig if n in sd.kopien]  # Teilmenge von ``folgen`` (Prüfregel der Box)
        if mit_kopie:
            e["kopien"] = mit_kopie
        return e

    liste: list[dict[str, Any]] = []
    ganz_vergeben: set[str] = set()

    def aufnehmen(e: dict[str, Any] | None, serie_id: str, ganz: bool = True) -> None:
        if e is not None:
            liste.append(e)
        if ganz:
            ganz_vergeben.add(serie_id)

    # 1. tobie: jüngste Zuordnung zuerst (R4); ohne ``angelegt_am`` zuletzt, dann nach Kennung
    def zuordnung_schluessel(paar: tuple[str, Mapping[str, Any]]) -> tuple[int, float, str]:
        z = parse_iso(paar[1].get("angelegt_am"))
        return (0, -z.timestamp(), paar[0]) if z else (1, 0.0, paar[0])

    ganz_pos: dict[str, int] = {}
    folgen_pos: dict[str, int] = {}
    folgen_menge: dict[str, set[str]] = {}
    for pos, (_uid, z) in enumerate(sorted(zuordnungen.items(), key=zuordnung_schluessel)):
        ziel = z.get("ziel") or {}
        typ, sid = ziel.get("typ"), ziel.get("serie")
        if typ not in ("serie", "folge") or not isinstance(sid, str):
            continue  # Aktionen haben keine Serie
        sd = serien.get(sid)
        if typ == "serie":
            if sd is None:
                fehlend.add((sid, "ganz"))
            else:
                ganz_pos.setdefault(sid, pos)
        else:
            folge = ziel.get("folge")
            if sd is None or folge not in sd.folgen:
                fehlend.add((sid, "folgen"))
                if sd is not None and isinstance(folge, str):
                    fehlende_folgen.add((sid, folge))
            else:
                folgen_pos.setdefault(sid, pos)
                folgen_menge.setdefault(sid, set()).add(folge)
    fehlend -= {(sid, "folgen") for sid in ganz_pos}  # die ganze Serie deckt die Folge ab
    fehlende_folgen = {(sid, f) for sid, f in fehlende_folgen if sid not in ganz_pos}
    tobie_reihe = sorted(
        [(pos, sid, True) for sid, pos in ganz_pos.items()] + [(pos, sid, False) for sid, pos in folgen_pos.items() if sid not in ganz_pos]
    )
    for _pos, sid, ganz in tobie_reihe:
        sd = serien[sid]
        if ganz:
            aufnehmen(eintrag(sd, "tobie"), sid)
        else:
            aufnehmen(eintrag(sd, "tobie", [n for n in sd.folgen if n in folgen_menge[sid]]), sid, ganz=False)
    ganz_vergeben |= set(ganz_pos)

    # 2. haekchen: ältere Häkchen zuerst (O2)
    haken = [s for s in serien.values() if s.auf_boxen and s.id not in ganz_vergeben]
    # AW2-Annahme: ein Häkchen ohne gültiges ``auf_boxen_am`` (von Hand in ``serie.json`` gesetzt) steht am Ende der Stufe
    haken.sort(key=lambda s: (_zeit_schluessel(s.auf_boxen_am), s.id))
    for sd in haken:
        aufnehmen(eintrag(sd, "haekchen"), sd.id)

    # 3. alter: Eintrags-Alter <= Grenze; ohne Eintrags-Alter passt der Eintrag nicht (S6); ältere Serien zuerst (O2)
    if alter_grenze is not None:
        alte = [s for s in serien.values() if s.alter is not None and s.alter <= alter_grenze and s.id not in ganz_vergeben]
        alte.sort(key=lambda s: (_zeit_schluessel(s.angelegt_am), s.id))
        for sd in alte:
            aufnehmen(eintrag(sd, "alter"), sd.id)

    # 4. neu: in den letzten 30 Tagen eingegangen und nicht vor dem Stichtag; neueste zuerst.
    # AW2-Annahme: maßgeblich ist der jüngste passende Zeitpunkt aus ``angelegt_am`` und den ``eingang_am`` der Folgen; „jünger als 30 Tage“ heißt: später als ``jetzt`` minus 30 Tage
    if neu_ab is not None:
        grenze = jetzt - timedelta(days=AUSWAHL_NEU_TAGE)
        eingang: dict[str, datetime] = {}
        for s in serien.values():
            if s.id in ganz_vergeben:
                continue
            zeiten = [t for t in (parse_iso(x) for x in (s.angelegt_am, *s.eingaenge)) if t is not None and t > grenze and t >= neu_ab]
            if zeiten:
                eingang[s.id] = max(zeiten)
        for sid in sorted(eingang, key=lambda i: (-eingang[i].timestamp(), i)):
            aufnehmen(eintrag(serien[sid], "neu"), sid)

    return Berechnung(liste, fehlend, weggelassen, namen, fehlende_folgen)


def auswahl_id_von(eintraege: list[Mapping[str, Any]]) -> str:
    """Hash über Reihenfolge, Serien, Gründe, Ordner und Folgen, ohne ``bytes`` (``mqtt-v1.md`` 3.9)."""
    # ``kopien`` zählt nur mit, wenn das Feld da ist: Einträge ohne Kopien hashen wie vor dem Schneller Start (alte ``auswahl_id`` bleiben gleich)
    roh = [[e["serie"], e["ordner"], e["grund"], e.get("folgen"), *([e["kopien"]] if "kopien" in e else [])] for e in eintraege]
    text = json.dumps(roh, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def bytes_halten(alt: list[Mapping[str, Any]], neu: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """1-%-Regel (Design 4.3): ``bytes`` zählt nur, wenn es sich um mehr als 1 % gegenüber dem zuletzt veröffentlichten Wert ändert;
    sonst behält der Eintrag den alten Wert.

    AW2-Annahme: die Regel gilt je Eintrag (verglichen mit demselben Eintrag der zuletzt veröffentlichten Auswahl), nicht für die Summe."""
    alt_bytes = {schluessel(e): e["bytes"] for e in alt}
    aus: list[dict[str, Any]] = []
    for e in neu:
        b = alt_bytes.get(schluessel(e))
        if isinstance(b, int) and abs(e["bytes"] - b) * 100 <= b * AUSWAHL_BYTES_TOLERANZ_PROZENT:
            e = {**e, "bytes": b}
        aus.append(e)
    return aus


def _json(objekt: Any) -> str:
    return json.dumps(objekt, ensure_ascii=False, separators=(",", ":"))


@dataclass
class Nachricht:
    """Die Nachricht für ``tobibox/auswahl``, wie sie veröffentlicht wird."""

    payload: str
    eintraege: list[dict[str, Any]]
    gekuerzt: bool
    auswahl_id: str
    revision: int
    liste_id: str

    @property
    def bytes_gesamt(self) -> int:
        return sum(e["bytes"] for e in self.eintraege)


def baue_nachricht(
    eintraege: list[dict[str, Any]],
    *,
    revision: int,
    liste_id: str,
    gekuerzt_vorab: bool = False,
    max_bytes: int = AUSWAHL_MAX_BYTES,
) -> Nachricht:
    """Kompaktes JSON (UTF-8, ohne ``ensure_ascii``). Gemessen werden die tatsächlich veröffentlichten Bytes; ist die Nachricht größer als
    ``max_bytes`` (256 KiB), kürzt HA **am Ende der Reihenfolge** (niedrigster Vorrang) und setzt ``gekuerzt: true`` (Design 4.5).
    ``gekuerzt_vorab``: es fielen schon Namen weg (ungültiges UTF-8 und Namen, die die Box nicht annimmt)."""
    kopf = {"v": THEMA_AUSWAHL_VERSION, "revision": revision, "liste_id": liste_id, "auswahl_id": "0" * 16, "gekuerzt": False, "eintraege": []}
    summe = len(_json(kopf).encode("utf-8"))  # mit ``false`` gemessen (die längere Form): damit passt es auch mit ``true``
    n = 0
    for e in eintraege:
        zusatz = len(_json(e).encode("utf-8")) + (1 if n else 0)
        if summe + zusatz > max_bytes:
            break
        summe += zusatz
        n += 1
    enthalten = [dict(e) for e in eintraege[:n]]
    gekuerzt = gekuerzt_vorab or n < len(eintraege)
    aid = auswahl_id_von(enthalten)
    payload = _json({**kopf, "auswahl_id": aid, "gekuerzt": gekuerzt, "eintraege": enthalten})
    return Nachricht(payload, enthalten, gekuerzt, aid, revision, liste_id)


def naechste_revision(jetzt: datetime, letzte: int) -> int:
    """``max(jetzt_s, letzte + 1)`` (Design 4.5, G2-1)."""
    return max(int(jetzt.timestamp()), letzte + 1)


def ist_ganz(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def box_stand(status: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """``status.auswahl`` einer Box für ``boxen/list`` (``ha-websocket-v1.md`` 3.7): nur die vereinbarten Felder, geprüft. ``None``: die Box meldet keinen."""
    a = (status or {}).get("auswahl")
    if not isinstance(a, Mapping):
        return None
    aus: dict[str, Any] = {}
    for feld in ("revision", "genommen", "weggelassen_anzahl", "nicht_gefunden_anzahl", "fehlt_mb"):
        aus[feld] = a[feld] if ist_ganz(a.get(feld)) else None
    aus["auswahl_id"] = a["auswahl_id"] if isinstance(a.get("auswahl_id"), str) else None
    aus["weggelassen_ab"] = a["weggelassen_ab"] if ist_ganz(a.get("weggelassen_ab")) else None
    ueber = a.get("uebersprungen")
    aus["uebersprungen"] = [i for i in ueber if ist_ganz(i) and i >= 0] if isinstance(ueber, list) else []
    w = a.get("wartet")
    aus["wartet"] = (
        {"revision": w["revision"], "bytes": w["bytes"], "anzahl": w["anzahl"], "grund": w.get("grund") if w.get("grund") in ("auswahl", "rsync") else None}
        if isinstance(w, Mapping) and all(ist_ganz(w.get(f)) for f in ("revision", "bytes", "anzahl"))
        else None
    )
    ab = a.get("abgelehnt")
    aus["abgelehnt"] = (
        {"revision": ab["revision"] if ist_ganz(ab.get("revision")) else None, "grund": ab.get("grund") if isinstance(ab.get("grund"), str) else None}
        if isinstance(ab, Mapping)
        else None
    )
    return aus


# --------------------------------------------------------------------------
# Der Dienst im Hub
# --------------------------------------------------------------------------


def _eintrag_ok(e: Any) -> bool:
    return (
        isinstance(e, dict)
        and isinstance(e.get("serie"), str)
        and isinstance(e.get("ordner"), str)
        and (e.get("grund") in RANG or e.get("grund") == ALTER_GRUND)
        and ist_ganz(e.get("bytes"))
        and ("folgen" not in e or (isinstance(e["folgen"], list) and all(isinstance(n, str) for n in e["folgen"])))
        and (
            "kopien" not in e
            or (isinstance(e["kopien"], list) and all(isinstance(n, str) for n in e["kopien"]) and ("folgen" not in e or set(e["kopien"]) <= set(e["folgen"])))
        )
    )


class Auswahl:
    """``hub.auswahl``: Zustand, Auslöser, Schutzregeln und Veröffentlichung der Auswahl (Design 4.3 bis 4.6)."""

    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        #: Altersgrenze 0 bis 18 oder ``None`` (aus; F6)
        self.alter: int | None = None
        #: letzte vergebene Revision (Untergrenze für ``max(jetzt_s, letzte + 1)``)
        self.revision = 0
        #: Stichtag für „neu“ (ISO), einmal bei der ersten Berechnung gesetzt und danach nie geändert (O3)
        self.neu_ab: str | None = None
        #: zuletzt berechnete und veröffentlichte Auswahl: ``{"revision", "liste_id", "auswahl_id", "gekuerzt", "eintraege"}``
        self.veroeffentlicht: dict[str, Any] | None = None
        # AW2-Annahme: ``ausstehend`` ist neu (nicht im Design): die Veröffentlichung wurde noch nicht mit PUBACK bestätigt; sie wird beim nächsten Rechnen
        # und beim Wiederverbinden des Brokers nachgeholt, mit derselben Revision.
        self.ausstehend = False
        #: „fehlt in Prüfung n“ je Eintrag (4.3), Schlüssel ``<serie>|<ganz|folgen>``
        self.fehlt: dict[str, int] = {}
        self._sperre = asyncio.Lock()
        self._abbruch: Callable[[], None] | None = None
        self._pruefung_offen = False
        #: nach ``async_stop`` plant niemand mehr einen Zeitgeber (eine Prüfung im Hintergrund kann danach noch enden)
        self._gestoppt = False
        #: > 0: ein Vorgang (Verschieben, Zusammenführen) ändert Konfiguration und Bibliothek in mehreren Schritten; solange wird nicht gerechnet
        self._pause = 0
        #: Serien und Folgen, die HA selbst entfernt hat (sichere Gründe, 4.3 Punkt 2): wirken beim nächsten Rechnen sofort
        self._sicher_serien: set[str] = set()
        self._sicher_folgen: set[tuple[str, str]] = set()
        #: Die letzte Rechnung ergab keine Einträge (OH3): nichts wird veröffentlicht, die Seite zeigt „Keine Einträge in der Auswahl“ statt des alten Stands
        self._leer = False
        self._grund: dict[str, tuple[str, str]] = {}
        self._folgen_ziel: dict[str, set[str]] = {}  # B3: je Serie die Folgen aller Folgen-Ziele der Auswahl (``folgen_im_ziel``)
        #: Revision -> Serien-IDs in der Reihenfolge der Auswahl (für „weggelassen“ aus dem Stand der Box)
        self._historie: OrderedDict[int, list[str]] = OrderedDict()
        #: CH-1 (Runde 4): ``auswahl.json`` und ``.bak`` fehlten oder waren unbrauchbar beim Laden
        self._verloren = False
        #: CH-1: höchste Revision, die HA auf ``tobibox/auswahl`` (zurückgehaltene Nachricht) oder im Status einer Box gesehen hat (nur > 0)
        self._vorgeschichte: int | None = None
        self._beleg = asyncio.Event()
        #: CH-1: Datei verloren, obwohl schon einmal veröffentlicht wurde: HA rechnet und veröffentlicht nicht, bis ein Administrator ``auswahl_alter`` setzt
        self.gesperrt = False
        #: CH-9: Schreiben der Datei und Veröffentlichen sind je eine eigene Sperre, damit die Rechnung nicht auf PUBACK wartet
        self._datei_sperre = asyncio.Lock()
        self._sende_sperre = asyncio.Lock()
        #: CH-3: zuletzt gemeldete Namen, die die Box ablehnen würde (WARNING nur bei Änderung)
        self._gemeldete_namen: tuple[str, ...] = ()
        #: Zeit der letzten Revision, in die Folgen aus dem Bestandslauf neu in ``kopien`` kamen (nur Arbeitsspeicher; 15-min-Bündelung, Schneller Start 5.1)
        self._kopien_letzte: datetime | None = None
        self._kopien_abbruch: Callable[[], None] | None = None

    # --- Datei ``auswahl.json`` ---------------------------------------------------------------------

    @property
    def pfad(self) -> Path:
        return Path(self.hub.hass.config.path("tobibox", AUSWAHL_DATEI))

    @property
    def bak_pfad(self) -> Path:
        return self.pfad.with_name(self.pfad.name + ".bak")

    async def async_laden(self) -> None:
        """Liest ``auswahl.json``; ist sie unlesbar oder ungültig, die ``.bak`` (CH-1). Fehlen beide, gilt der Zustand „verloren“: ob schon einmal
        veröffentlicht wurde, entscheidet sich später (``_darf_rechnen``)."""
        pfad, bak = self.pfad, self.bak_pfad

        def lies() -> tuple[Any, str | None, list[str]]:
            probleme: list[str] = []
            for p in (pfad, bak):
                try:
                    roh = dateien.lese_json(p)
                except FileNotFoundError:
                    continue
                except (OSError, ValueError) as err:
                    probleme.append(f"{p.name}: {err}")
                    continue
                if isinstance(roh, dict) and roh.get("schema_version") == AUSWAHL_SCHEMA:
                    return roh, p.name, probleme
                probleme.append(f"{p.name}: unbekanntes Schema")
            return None, None, probleme

        roh, quelle, probleme = await self.hub.hass.async_add_executor_job(lies)
        if probleme:
            _LOGGER.error("auswahl.json nicht lesbar (%s)%s", "; ".join(probleme), f", gelesen aus {quelle}" if quelle else "")
        if roh is None:
            self._verloren = True
            return
        self._uebernehme(roh)

    def _uebernehme(self, roh: Any) -> None:
        if not isinstance(roh, dict) or roh.get("schema_version") != AUSWAHL_SCHEMA:
            return
        a = roh.get("auswahl_alter")
        self.alter = a if ist_ganz(a) and 0 <= a <= AUSWAHL_ALTER_MAX else None
        self.revision = roh["revision"] if ist_ganz(roh.get("revision")) and roh["revision"] >= 0 else 0
        self.neu_ab = roh["neu_ab"] if parse_iso(roh.get("neu_ab")) is not None else None
        self.ausstehend = roh.get("ausstehend") is True
        v = roh.get("veroeffentlicht")
        if (
            isinstance(v, dict)
            and ist_ganz(v.get("revision"))
            and isinstance(v.get("liste_id"), str)
            and isinstance(v.get("auswahl_id"), str)
            and isinstance(v.get("eintraege"), list)
            and all(_eintrag_ok(e) for e in v["eintraege"])
        ):
            self.veroeffentlicht = {
                "revision": v["revision"],
                "liste_id": v["liste_id"],
                "auswahl_id": v["auswahl_id"],
                "gekuerzt": v.get("gekuerzt") is True,
                "eintraege": v["eintraege"],
            }
            self.revision = max(self.revision, v["revision"])
            self._index_neu()
        f = roh.get("fehlt")
        self.fehlt = {k: n for k, n in f.items() if isinstance(k, str) and ist_ganz(n) and n > 0} if isinstance(f, dict) else {}

    def _daten(self) -> dict[str, Any]:
        return {
            "schema_version": AUSWAHL_SCHEMA,
            "auswahl_alter": self.alter,
            "revision": self.revision,
            "liste_id": self.veroeffentlicht["liste_id"] if self.veroeffentlicht else None,
            "neu_ab": self.neu_ab,
            "ausstehend": self.ausstehend,
            "veroeffentlicht": self.veroeffentlicht,
            "fehlt": self.fehlt,
        }

    async def speichern(self) -> None:
        """Atomar (``data-model.md`` 1.2), vorher die letzte gute Fassung als ``.bak`` (CH-1). Ein Fehler hier hält nichts auf: die Revision kommt ohnehin aus der Uhr."""
        async with self._datei_sperre:  # zwei Schreiber überholen sich nicht; der Stand wird erst nach dem Warten gelesen
            daten = self._daten()
            pfad, bak = self.pfad, self.bak_pfad

            def schreibe() -> None:
                pfad.parent.mkdir(parents=True, exist_ok=True)
                try:
                    roh = pfad.read_bytes()
                    vorher = json.loads(roh.decode("utf-8"))
                except (OSError, ValueError):
                    vorher = None
                if isinstance(vorher, dict) and vorher.get("schema_version") == AUSWAHL_SCHEMA:  # eine beschädigte Datei ersetzt die gute ``.bak`` nicht
                    tmp = bak.with_name(f"{bak.name}.{secrets.token_hex(4)}.tmp")  # ohne ``fsync``: die ``.bak`` ist nur die Ersatzkopie der fsync-geschriebenen Datei
                    try:
                        tmp.write_bytes(roh)
                        os.replace(tmp, bak)
                    except OSError:
                        with contextlib.suppress(OSError):
                            tmp.unlink()
                        raise
                dateien.schreibe_json_atomar(pfad, daten)

            try:
                await self.hub.hass.async_add_executor_job(schreibe)
            except OSError as err:
                _LOGGER.warning("auswahl.json nicht geschrieben: %s", err)

    async def async_stop(self) -> None:
        self._gestoppt = True
        if self._abbruch is not None:
            self._abbruch()
            self._abbruch = None
        if self._kopien_abbruch is not None:
            self._kopien_abbruch()
            self._kopien_abbruch = None

    # --- Auslöser (4.3) -----------------------------------------------------------------------------------

    def anfordern(self, *, pruefung: bool = False) -> None:
        """Eine Änderung der Bibliothek: höchstens ein Lauf etwa alle ``AUSWAHL_BUENDEL_S`` Sekunden. ``pruefung``: es war eine ganze Prüfung."""
        if self._gestoppt:
            return
        if pruefung:
            self._pruefung_offen = True
        if self._abbruch is None:
            self._abbruch = self.hub.plane(AUSWAHL_BUENDEL_S, self._geplanter_lauf)

    async def _geplanter_lauf(self, _jetzt: Any) -> None:
        self._abbruch = None
        pruefung, self._pruefung_offen = self._pruefung_offen, False
        await self.neu_berechnen_sicher(pruefung=pruefung)

    async def timer_taeglich(self, _jetzt: Any) -> None:
        """Einmal täglich: damit „neu“ nach 30 Tagen ausläuft."""
        await self.neu_berechnen_sicher()

    def sicher_entfernt(self, serie_id: str, folge: str | None = None) -> None:
        """HA hat eine Serie (oder Folge) selbst entfernt (Papierkorb, Zusammenführen, Verschieben, Löschen): kein Warten auf zwei Prüfungen."""
        if folge is None:
            self._sicher_serien.add(serie_id)
        else:
            self._sicher_folgen.add((serie_id, folge))

    # --- Rechnen ---------------------------------------------------------------------------------------------------

    def bereit(self) -> bool:
        """Keine Berechnung ohne gültige Prüfung und ohne Zustand ``ok`` des Speichers (4.3, P9)."""
        s = self.hub.store
        return s.zustand == "ok" and s.konfig is not None and self.hub.medien.geprueft_am is not None and not self.gesperrt

    # --- Verlust von ``auswahl.json`` (CH-1) ------------------------------------------------------------------------

    def vorgeschichte_melden(self, revision: int) -> None:
        """HA hat gesehen, dass schon einmal eine Auswahl veröffentlicht wurde (zurückgehaltene Nachricht auf ``tobibox/auswahl`` oder ``status.auswahl.revision`` > 0)."""
        if not ist_ganz(revision) or revision <= 0:
            return
        self._vorgeschichte = max(self._vorgeschichte or 0, revision)
        self._beleg.set()
        if self._verloren and not self.gesperrt:
            self.gesperrt = True
            _LOGGER.error(
                "auswahl.json und .bak fehlen, obwohl schon eine Auswahl veröffentlicht wurde (Revision %s): HA rechnet und veröffentlicht keine Auswahl, bis ein "
                "Administrator die Altersgrenze (einstellungen/set auswahl_alter) neu setzt; die Boxen behalten ihren Stand",
                self._vorgeschichte,
            )
            self.geaendert_melden()  # die Oberfläche zeigt „gesperrt“ sofort

    async def _darf_rechnen(self) -> bool:
        """``False`` im Zustand „gesperrt“. Ohne Datei klärt HA zuerst, ob schon einmal veröffentlicht wurde (kurz warten auf die zurückgehaltene Nachricht);
        ohne Verbindung zum Broker lässt sich das nicht klären: dann wird nicht gerechnet."""
        if self.gesperrt:
            return False
        if not self._verloren:
            return True
        if self._vorgeschichte is None:
            if not self.hub.mqtt.ist_verbunden():
                return False
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._beleg.wait(), AUSWAHL_START_WARTE_S)
        if self.gesperrt:
            return False
        self._verloren = False  # nichts gesehen: Erstinstallation, wie bisher
        return True

    def _serien_daten(self) -> dict[str, SerieDaten]:
        medien = self.hub.medien
        alter = medien.eintrags_alter_je_serie()
        aus: dict[str, SerieDaten] = {}
        for sid, info in medien.serien.items():
            s = info.serie
            fb: dict[str, int] = {}
            for o in info.folgen_objekte:
                groesse = int(o.get("groesse_bytes") or 0)
                fb[o["name"]] = groesse + (int(o.get("tracks") or 0) * AUSWAHL_TRACK_BYTES if o.get("art") == "ordner" and groesse > 0 else 0)
            eingaenge = tuple(
                t for n in s.folgen if isinstance(t := (s.folgen_info.get(n) or {}).get("eingang_am"), str) and parse_iso(t) is not None
            )
            aus[sid] = SerieDaten(
                id=sid,
                ordner=info.ordner,
                typ=s.typ,  # ``berechne`` liest ``typ`` nicht mehr (Ohne Überraschung); das Feld bleibt der Vollständigkeit halber
                angelegt_am=s.angelegt_am,
                folgen=tuple(s.folgen),
                folge_bytes=fb,
                auf_boxen=bool(s.auf_boxen),
                auf_boxen_am=s.auf_boxen_am,
                alter=alter.get(sid),
                eingaenge=eingaenge,
                kopien=self.hub.boxkopie.kopien_von(sid),
            )
        return aus

    def _buendeln(self, serien: dict[str, SerieDaten], jetzt: datetime) -> dict[str, SerieDaten]:
        """Nur das **Hinzufügen** zu ``kopien`` wird gebündelt (höchstens alle 15 min eine Revision; P9, P29); das Entfernen wirkt sofort, ohne Voraussetzung (P21)
        (Eingabefilter vor ``berechne``: ``bytes`` und ``kopien`` bleiben so zueinander stimmig)."""
        if not any(sd.kopien for sd in serien.values()):
            return serien
        alt = (self.veroeffentlicht or {}).get("eintraege", [])
        alt_kopien: dict[str, set[str]] = {}
        for e in alt:
            alt_kopien.setdefault(e["serie"], set()).update(e.get("kopien") or ())
        b = kopien_buendeln(
            alt_kopien,
            {sid: dict(sd.kopien) for sid, sd in serien.items() if sd.kopien},
            alt_serien={e["serie"] for e in alt},
            gebraucht=self.hub.boxkopie.gebrauchte_folgen(),
            jetzt=jetzt,
            letzte=self._kopien_letzte,
            fenster_s=AUSWAHL_KOPIEN_BUENDEL_S,
            aufnehmen=self.hub.boxkopie.darf_neu_anlegen,
            darf=self.hub.boxkopie.darf_aufnehmen,  # Ordner-Folgen nur mit einer Box, die ``boxkopie_tracks`` meldet (Start mit Polster 6.6)
        )
        if b.bestand_durchgelassen:
            self._kopien_letzte = jetzt
        if b.zurueckgehalten and self._kopien_abbruch is None and not self._gestoppt:
            warte = AUSWAHL_KOPIEN_BUENDEL_S if self._kopien_letzte is None else max(1.0, AUSWAHL_KOPIEN_BUENDEL_S - (jetzt - self._kopien_letzte).total_seconds())
            self._kopien_abbruch = self.hub.plane(warte, self._kopien_timer)
        return {sid: replace(sd, kopien=b.kopien.get(sid, {})) if sd.kopien else sd for sid, sd in serien.items()}

    async def _kopien_timer(self, _jetzt: Any) -> None:
        self._kopien_abbruch = None
        await self.neu_berechnen_sicher()

    async def neu_berechnen(self, *, pruefung: bool = False, jetzt: datetime | None = None) -> bool:
        """``hub.auswahl_neu_berechnen()``: rechnet, veröffentlicht bei echter Änderung. ``True``, wenn eine neue Revision entstand."""
        async with self._sperre:
            geaendert = await self._rechne(pruefung, jetzt or jetzt_utc())
        if geaendert:
            self.geaendert_melden()  # die Seite braucht die neue Revision nicht erst nach dem PUBACK
        await self._nachsenden()  # CH-9: ohne die Sperre der Rechnung; die Reihenfolge der Veröffentlichungen sichert ``_sende_sperre``
        self.hub.boxkopie.auswahl_geaendert()  # Auslöser 1 „gebraucht“ (Schneller Start 4.1): die Folgen, die ein Tobie braucht, kommen vorn in die Schlange
        return geaendert

    @contextlib.asynccontextmanager
    async def angehalten(self):
        """Solange der Block läuft, wird nicht gerechnet; am Ende rechnet HA einmal (``Medien.folge_verschieben`` und ``serien_zusammenfuehren`` ändern Konfiguration
        und Bibliothek in mehreren Schritten: so geht nie eine Auswahl mit halb umgezogenem Ziel hinaus)."""
        self._pause += 1
        try:
            yield
        finally:
            self._pause -= 1
            if self._pause == 0:
                await self.neu_berechnen_sicher()

    async def neu_berechnen_sicher(self, *, pruefung: bool = False) -> bool:
        """Wie ``neu_berechnen``; ein Fehler hier darf nie die Änderung stören, die ihn auslöst (Konfiguration, Bibliothek)."""
        try:
            return await self.neu_berechnen(pruefung=pruefung)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("Berechnung der Auswahl fehlgeschlagen")
            return False

    def _halten(self, alt: list[dict[str, Any]], b: Berechnung, serien: Mapping[str, SerieDaten], pruefung: bool) -> tuple[list[dict[str, Any]], bool]:
        """Vorsichtiges Entfernen (4.3 Punkt 2 und 3): Einträge, die in der Bibliothek fehlen, bleiben, bis sie in **zwei Prüfungen in Folge** fehlen.
        Das gilt auch für einzelne Folgen eines Folgen-Ziels (CH-5). Sichere Gründe wirken sofort; Regeln, die nicht mehr zutreffen, auch. Gibt die Liste mit den
        gehaltenen Einträgen und ``True`` zurück, wenn sich die Zähler änderten.

        AW2-Annahme, seit Runde 4 (CH-7) je Eintrag: Eine Prüfung zählt nicht für „fehlt in zwei Prüfungen“, wenn der Ordner des Eintrags unlesbar war (``unlesbare_ordner``);
        die Einträge fehlender Serien bleiben. Hinzufügen und das Entfernen wegen einer nicht mehr zutreffenden Regel wirken auch dann. Gehaltene Einträge
        stehen am Ende ihrer Stufe, mit altem Grund und alten Bytes."""
        neue = {schluessel(e): e for e in b.eintraege}
        unlesbar = self.hub.medien.unlesbare_ordner
        gehalten: list[dict[str, Any]] = []
        ersatz: dict[Schluessel, dict[str, Any]] = {}
        fehlt_neu: dict[str, int] = {}
        for p in alt:
            k = schluessel(p)
            sid = p["serie"]
            zaehlt = pruefung and p["ordner"] not in unlesbar
            if k in neue:
                if "folgen" in p:
                    # CH-5: einzelne Folgen eines Folgen-Ziels, die in der Bibliothek fehlen, bleiben bis zur zweiten Prüfung
                    n_eintrag = neue[k]
                    gehalten_folgen: set[str] = set()
                    for f in p["folgen"]:
                        if f in n_eintrag["folgen"] or (sid, f) not in b.fehlende_folgen or (sid, f) in self._sicher_folgen:
                            continue
                        name = f"{sid}|folge|{f}"
                        n = self.fehlt.get(name, 0) + (1 if zaehlt else 0)
                        if n >= AUSWAHL_FEHLT_PRUEFUNGEN:
                            continue
                        if n:
                            fehlt_neu[name] = n
                        gehalten_folgen.add(f)
                    if gehalten_folgen:
                        gesamt = set(n_eintrag["folgen"]) | gehalten_folgen
                        reihe = [f for f in p["folgen"] if f in gesamt] + [f for f in n_eintrag["folgen"] if f not in p["folgen"]]
                        ersatz[k] = {**n_eintrag, "folgen": reihe, "bytes": max(n_eintrag["bytes"], p["bytes"])}
                continue
            if sid in self._sicher_serien or (k[1] == "folgen" and p.get("folgen") and all((sid, f) in self._sicher_folgen for f in p["folgen"])):
                continue
            if sid in serien and k not in b.fehlend:
                continue  # die Regel trifft nicht mehr zu: sofort weg
            name = f"{k[0]}|{k[1]}"
            n = self.fehlt.get(name, 0) + (1 if zaehlt else 0)
            if n >= AUSWAHL_FEHLT_PRUEFUNGEN:
                continue
            if n:
                fehlt_neu[name] = n
            gehalten.append(p)
        dirty = fehlt_neu != self.fehlt
        self.fehlt = fehlt_neu
        gehalten = [self._kopien_kuerzen(e, serien) for e in gehalten]
        gemischt: list[dict[str, Any]] = []
        for g in GRUENDE:
            # CH1: ein gehaltener Altstand-Eintrag mit dem alten Grund ``immer`` zählt wie ``tobie`` (P7), bleibt aber unverändert
            gemischt += [ersatz.get(schluessel(e), e) for e in b.eintraege if e["grund"] == g] + [
                e for e in gehalten if (("tobie" if e["grund"] == ALTER_GRUND else e["grund"]) == g)
            ]
        return gemischt, dirty

    @staticmethod
    def _kopien_kuerzen(e: dict[str, Any], serien: Mapping[str, SerieDaten]) -> dict[str, Any]:
        """Ein gehaltener alter Eintrag behält nur die ``kopien``, die der Store noch kennt (sonst bliebe eine gelöschte Kopie in der Auswahl). Ist die Serie selbst nicht
        in der Bibliothek (Ordner kurz unlesbar), bleibt der Eintrag unverändert (P21)."""
        sd = serien.get(e["serie"])
        if sd is None or "kopien" not in e:
            return e
        rest = [n for n in e["kopien"] if n in sd.kopien]
        if rest == e["kopien"]:
            return e
        neu = {k: v for k, v in e.items() if k != "kopien"}
        if rest:
            neu["kopien"] = rest
        return neu

    def _stichtag(self, jetzt: datetime) -> datetime | None:
        """``neu_ab``, nie später als ``jetzt`` (CH-6: eine zu weit vorn stehende Uhr bei der ersten Berechnung darf „neu“ nicht auf Dauer leeren)."""
        t = parse_iso(self.neu_ab)
        return None if t is None else min(t, jetzt)

    async def _rechne(self, pruefung: bool, jetzt: datetime) -> bool:
        """Rechnet und speichert; veröffentlicht wird danach (``_nachsenden``), ohne die Sperre. ``True``, wenn eine neue Revision entstand."""
        if self._pause or not self.bereit() or not await self._darf_rechnen():
            return False
        store = self.hub.store
        konfig = store.konfig
        assert konfig is not None
        liste_id = konfig["liste_id"]
        dirty = False
        if self.neu_ab is None:
            self.neu_ab = iso(jetzt)  # Stichtag: die erste Berechnung (O3)
            dirty = True
        serien = self._buendeln(self._serien_daten(), jetzt)
        b = berechne(serien, konfig["zuordnungen"], alter_grenze=self.alter, neu_ab=self._stichtag(jetzt), jetzt=jetzt)
        # CH-3: Namen, die die Box ablehnen würde, fehlen in der Auswahl; ``gekuerzt`` bleibt davon unberührt (die Box löscht solche Ordner ohnehin nie). Nur eine WARNING mit der Serien-ID.
        namen = tuple(b.weggelassene_namen)
        if namen != self._gemeldete_namen:
            self._gemeldete_namen = namen
            if namen:
                _LOGGER.warning("Auswahl: Namen, die die Box nicht annimmt, sind nicht in der Auswahl (bitte umbenennen): %s", ", ".join(namen[:20]))
        alt = self.veroeffentlicht["eintraege"] if self.veroeffentlicht else []
        eintraege, zaehler_dirty = self._halten(alt, b, serien, pruefung)
        dirty = dirty or zaehler_dirty
        self._sicher_serien.clear()
        self._sicher_folgen.clear()
        if not eintraege:
            # AW2-Annahme: eine leere Auswahl wird nie veröffentlicht (die Box hielte sie für ungültig, 5.1); der alte Stand bleibt bei den Boxen.
            # OH3: Die Seite zeigt statt des alten Stands „Keine Einträge in der Auswahl“ (``zusammenfassung`` meldet 0, ``grund_von`` nichts).
            if self.veroeffentlicht is not None:  # ohne alten Stand zeigt ``zusammenfassung`` ohnehin 0
                self._leer_setzen(True)
            if dirty:
                await self.speichern()
            return False
        self._leer_setzen(False)
        eintraege = bytes_halten(alt, eintraege)
        kandidat = naechste_revision(jetzt, self.revision)
        nachricht = baue_nachricht(eintraege, revision=kandidat, liste_id=liste_id)
        v = self.veroeffentlicht
        if v is not None and v["liste_id"] == liste_id and v["eintraege"] == nachricht.eintraege and v["gekuerzt"] == nachricht.gekuerzt:
            if dirty:
                await self.speichern()
            return False  # eine noch nicht bestätigte Veröffentlichung holt ``_nachsenden`` nach
        self.revision = kandidat
        self.veroeffentlicht = {
            "revision": kandidat,
            "liste_id": liste_id,
            "auswahl_id": nachricht.auswahl_id,
            "gekuerzt": nachricht.gekuerzt,
            "eintraege": nachricht.eintraege,
        }
        self.ausstehend = True
        self._index_neu()
        await self.speichern()
        return True

    async def _nachsenden(self) -> None:
        await self._nachsenden_innen()
        self.hub.boxkopie.nach_puback()  # Löschaufträge der Box-Kopien prüfen: die Folge steht nicht mehr in ``kopien`` einer bestätigten Auswahl (P29)

    async def _nachsenden_innen(self) -> None:
        """Veröffentlicht den jetzigen Stand, wenn er noch nicht mit PUBACK bestätigt ist (CH-9: nicht unter der Sperre der Rechnung). Wer später kommt, findet
        ``ausstehend`` schon erledigt; ändert sich der Stand während des Wartens, bleibt ``ausstehend`` und der nächste Aufruf sendet die neue Revision."""
        async with self._sende_sperre:
            v = self.veroeffentlicht
            if not self.ausstehend or self.gesperrt or v is None:
                return
            payload = self._nachricht_aus_stand()
            if payload is None or not await self.hub.mqtt.veroeffentliche_auswahl(payload):
                return
            jetzt_v = self.veroeffentlicht
            if jetzt_v is not None and jetzt_v["revision"] == v["revision"]:
                self.ausstehend = False
                await self.speichern()

    def _nachricht_aus_stand(self) -> str | None:
        v = self.veroeffentlicht
        if v is None:
            return None
        return baue_nachricht(v["eintraege"], revision=v["revision"], liste_id=v["liste_id"], gekuerzt_vorab=v["gekuerzt"]).payload

    async def nachholen(self) -> None:
        """Der Broker ist wieder da (``Hub.nachholen``): eine nicht bestätigte Veröffentlichung nachholen; passt die Listen-ID nicht mehr, neu rechnen."""
        async with self._sperre:
            if not self.bereit():
                return
            v = self.veroeffentlicht
            passt = v is not None and v["liste_id"] == self.hub.store.konfig["liste_id"] and self.ausstehend  # type: ignore[index]
        if passt:
            await self._nachsenden()
            return
        await self.neu_berechnen_sicher()

    def _leer_setzen(self, leer: bool) -> None:
        if leer == self._leer:
            return
        self._leer = leer
        self._index_neu()
        self.geaendert_melden()

    def _index_neu(self) -> None:
        grund: dict[str, tuple[str, str]] = {}
        folgen_ziel: dict[str, set[str]] = {}
        ids: list[str] = []
        for e in ([] if self._leer else (self.veroeffentlicht or {}).get("eintraege", [])):
            ids.append(e["serie"])
            if "folgen" in e:
                folgen_ziel.setdefault(e["serie"], set()).update(e["folgen"])
            umfang = "folge" if "folgen" in e else "ganz"
            g = "tobie" if e["grund"] == ALTER_GRUND else e["grund"]  # die Seite kennt den alten Grund nicht mehr
            if e["serie"] not in grund:
                grund[e["serie"]] = (g, umfang)
            elif umfang == "ganz":
                grund[e["serie"]] = (grund[e["serie"]][0], "ganz")
        self._grund = grund
        self._folgen_ziel = folgen_ziel
        if self.veroeffentlicht and not self._leer:
            self._historie[self.veroeffentlicht["revision"]] = ids
            self._historie.move_to_end(self.veroeffentlicht["revision"])
            while len(self._historie) > AUSWAHL_HISTORIE_MAX:
                self._historie.popitem(last=False)

    # --- Ausgaben ---------------------------------------------------------------------------------------------------------

    def grund_von(self, serie_id: str) -> tuple[str, str] | None:
        """``(auswahl_grund, auswahl_umfang)`` der Serie-Kurzform (14.2); ``None``, wenn die Serie nicht in der Auswahl steht."""
        return self._grund.get(serie_id)

    def folgen_im_ziel(self, serie_id: str) -> set[str]:
        """Die Folgen, die die Folgen-Ziele der Auswahl für diese Serie nennen (leer ohne Folgen-Ziel)."""
        return self._folgen_ziel.get(serie_id, set())

    def serien_in_auswahl(self) -> set[str]:
        return set(self._grund)

    def zusammenfassung(self) -> dict[str, Any]:
        """Thema ``auswahl`` (4.12) und ``einstellungen/get``: die zuletzt veröffentlichte Auswahl.

        AW2-Annahme: Gab es noch keine, sind alle Zahlen 0 und ``gekuerzt`` ist ``false`` (der Vertrag nennt für ``auswahl`` ein Objekt, nie ``null``)."""
        v = self.veroeffentlicht
        zeigen = v if v and not self._leer else None  # leere Rechnung (OH3): Anzahl und Bytes 0, nicht der alte Stand
        return {
            "revision": v["revision"] if v else 0,
            "anzahl": len(zeigen["eintraege"]) if zeigen else 0,
            "bytes": sum(e["bytes"] for e in zeigen["eintraege"]) if zeigen else 0,
            "gekuerzt": bool(zeigen["gekuerzt"]) if zeigen else False,  # leere Rechnung: nichts ist gekürzt
            "gesperrt": self.gesperrt,  # CH-1: gelesen am Zustand, den ``vorgeschichte_melden`` setzt und ``setze_alter`` aufhebt
        }

    def einstellungen_felder(self) -> dict[str, Any]:
        return {"auswahl_alter": self.alter, "auswahl": self.zusammenfassung()}

    def snapshot(self) -> dict[str, Any]:
        return {**self.zusammenfassung(), "auswahl_alter": self.alter}

    def geaendert_melden(self) -> None:
        if self._gestoppt:  # eine Rechnung, die erst nach dem Entladen der Integration endet, plant keinen Zeitgeber mehr
            return
        self.hub.emit_gebuendelt(("auswahl",), "auswahl", "geaendert", self.snapshot)

    def box_stand(self, status: Mapping[str, Any] | None) -> dict[str, Any] | None:
        return box_stand(status)

    def weggelassen_serien(self) -> set[str]:
        """Einträge, die auf mindestens einer Box weggelassen sind (Vereinigung, GH-16): aus ``weggelassen_ab`` und ``uebersprungen`` des Stands der Box,
        gelesen an der Auswahl mit der Revision der Box.

        AW2-Annahme: Kennt HA die Revision der Box nicht mehr (HA hält die letzten ``AUSWAHL_HISTORIE_MAX`` Stände), zählt diese Box für den Filter nicht."""
        aus: set[str] = set()
        for z in self.hub.mqtt.boxen.values():
            a = box_stand(z.status)
            if a is None or a["revision"] is None:
                continue
            ids = self._historie.get(a["revision"])
            if ids is None:
                continue
            pos = set(a["uebersprungen"])
            if a["weggelassen_ab"] is not None:
                pos |= set(range(a["weggelassen_ab"], len(ids)))
            aus |= {ids[i] for i in pos if 0 <= i < len(ids)}
        return aus

    # --- Altersgrenze (4.6) ----------------------------------------------------------------------------------------------------

    async def vorschau_alter(self, wert: int | None) -> dict[str, int]:
        """``entfaellt`` bei ``nur_pruefen`` (3.11): wie viele Einträge (und Bytes nach der Schätzung von HA) mit dem neuen Wert aus der Auswahl wegfielen.

        AW2-Annahme: verglichen wird die frisch gerechnete Auswahl mit dem jetzigen Wert gegen die mit dem neuen Wert (nicht gegen die veröffentlichte); Einträge, die HA nur
        als „fehlt noch in der Prüfung“ hält, zählen nicht. Kann HA nicht rechnen: ``konfig_nicht_bereit`` (CH-2)."""
        if not self.bereit() or not await self._darf_rechnen():
            raise TobiboxFehler("konfig_nicht_bereit")  # CH-2: keine Nullen, wenn HA gar nicht rechnen kann (Start, Speicher nicht ``ok``, gesperrt)
        konfig = self.hub.store.konfig
        assert konfig is not None
        jetzt = jetzt_utc()
        serien = self._serien_daten()
        neu_ab = self._stichtag(jetzt) or jetzt
        jetzt_stand = berechne(serien, konfig["zuordnungen"], alter_grenze=self.alter, neu_ab=neu_ab, jetzt=jetzt)
        mit_wert = berechne(serien, konfig["zuordnungen"], alter_grenze=wert, neu_ab=neu_ab, jetzt=jetzt)
        bleibt = {schluessel(e) for e in mit_wert.eintraege}
        weg = [e for e in jetzt_stand.eintraege if schluessel(e) not in bleibt]
        return {"anzahl": len(weg), "bytes": sum(e["bytes"] for e in weg)}

    async def setze_alter(self, wert: int | None) -> bool:
        """Speichert ``auswahl_alter`` in ``auswahl.json``, rechnet neu und veröffentlicht bei echter Änderung. ``True``, wenn sich der Wert änderte
        oder die Sperre aufgehoben wurde.

        CH-1: Das ist der einzige Weg aus dem Zustand „gesperrt“: ``neu_ab`` beginnt neu (jetzt minus 30 Tage), die Revision bleibt über dem, was die Boxen kennen."""
        async with self._sperre:
            jetzt = jetzt_utc()
            entsperrt = self.gesperrt
            if entsperrt:
                self.gesperrt = False
                self._verloren = False
                self.neu_ab = iso(jetzt - timedelta(days=AUSWAHL_NEU_TAGE))
                self.revision = max(self.revision, self._vorgeschichte or 0)
                _LOGGER.warning("Auswahl entsperrt: Altersgrenze neu gesetzt, neu_ab = %s", self.neu_ab)
            geaendert = wert != self.alter or entsperrt
            if geaendert:
                self.alter = wert
                await self.speichern()
            try:
                neu = await self._rechne(False, jetzt)
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.exception("Berechnung der Auswahl fehlgeschlagen")
                neu = False
        if geaendert or neu:
            self.geaendert_melden()
        await self._nachsenden()
        return geaendert


__all__ = [
    "Auswahl",
    "Berechnung",
    "Nachricht",
    "SerieDaten",
    "auswahl_id_von",
    "baue_nachricht",
    "berechne",
    "box_stand",
    "bytes_halten",
    "folge_gueltig",
    "naechste_revision",
    "ordner_gueltig",
    "schluessel",
]
