"""Medienverwaltung auf der NAS-Freigabe (Vertrag W, 3.2, 3.3, Abschnitt 12; ``data-model.md`` Abschnitte 5 und 9).

Die Integration ist der **einzige Schreiber** von ``serie.json`` (D1, D2). Dieses Modul

* liest und schreibt ``serie.json`` (atomar, mit ``folgen_info``, ``pruefen`` und unbekannten Feldern),
* prüft die Freigabe (neue Ordner und Dateien, fehlende Folgen, doppelte IDs, Kopierschutz nach D5),
* legt Serien an und ändert sie (umbenennen, ordnen, löschen, verschieben, zusammenführen),
* verwaltet den Papierkorb mit ``meta.json`` (Löschen, Wiederherstellen, Leeren).

Alle Dateizugriffe laufen über ``hass.async_add_executor_job``. Sperren: eine je Serie (Schlüssel = Serien-ID),
Reihenfolge beim Nehmen mehrerer Sperren nach Serien-ID aufsteigend (Vertrag W, Abschnitt 1).
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import logging
import os
import shutil
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

from . import dateien, ffprobe
from .bibliothek import Bibliothek
from .cover import cover_zustand, uebernimm_cover
from .kapitel import bereinige_kapitel
from .const import (
    ART_QUELLEN,
    ART_VORGABE,
    ARTEN,
    ENDUNGEN,
    FOLGE_ANZEIGE_MAX,
    ORDNER_EINGANG,
    ORDNER_PAPIERKORB,
    PAPIERKORB_TAGE,
    ORDNER_UPLOAD,
    PART_MAX_ALTER_S,
    RE_ID12,
    SERIE_JSON,
    SERIE_NAME_MAX,
)
from .fehler import TobiboxFehler
from .namen import (
    NamenErschoepft,
    anzeigename,
    anzeigename_streng,
    dateiname_bereinigen,
    eindeutiger_name,
    sortiere_natuerlich,
    vergleichsschluessel,
)
from .schutz import Nutzer
from .util import fingerabdruck, jetzt, jetzt_iso, neue_id12, parse_iso

if TYPE_CHECKING:
    from .hub import Hub

_LOGGER = logging.getLogger(__name__)

SERIE_SCHEMA = 1
FOLGE_INFO_FELDER = ("anzeige", "nummer", "datum", "pruefen", "pruefen_gruende")


# --------------------------------------------------------------------------
# Reservierte Namen
# --------------------------------------------------------------------------


def name_pruefen(text: Any, max_zeichen: int) -> str:
    """Anzeigename prüfen (Regel 8): Steuerzeichen entfernt, Leerraum gekürzt; leer oder zu lang: ``name_ungueltig``."""
    name = anzeigename_streng(text, max_zeichen)
    if name is None:
        raise TobiboxFehler("name_ungueltig")
    return name


def ist_reserviert(ordnername: str) -> bool:
    """Ordner mit ``_`` am Anfang und der Name ``eingang`` sind keine Serien (Vertrag W, Abschnitt 12)."""
    return ordnername.startswith("_") or ordnername.lower() == ORDNER_EINGANG


def ist_systemordner(ordnername: str) -> bool:
    return ordnername in (ORDNER_PAPIERKORB, ORDNER_UPLOAD)


def gueltige_serien_id(x: Any) -> bool:
    return isinstance(x, str) and 1 <= len(x) <= 64 and "/" not in x and not any(ord(c) < 32 or ord(c) == 127 for c in x)


# --------------------------------------------------------------------------
# serie.json
# --------------------------------------------------------------------------


#: Werte von ``typ`` in ``serie.json``, die HA liest: HA schreibt nur ``normal``; ein Altwert wird wie ``normal`` behandelt, bis die Serie gelöscht ist (P7, Ohne Überraschung)
TYPEN_GELESEN = ("normal", "ueberraschung")


def ist_normal_typ(typ: Any) -> bool:
    """``True`` für ``normal`` und den Altwert (P7): alle Prüfungen „nur normale Serien“ lesen sie über diese Funktion."""
    return typ in TYPEN_GELESEN


#: Felder von ``folgen_info``, die von Menschen gesetzt werden und den ``stand`` einer Serie bestimmen
STAND_FELDER = ("anzeige", "nummer", "datum", "pruefen")


@dataclass
class Serie:
    """Inhalt einer ``serie.json`` (``data-model.md`` Abschnitt 5)."""

    id: str
    name: str
    typ: str
    angelegt_am: str
    folgen: list[str] = field(default_factory=list)
    pruefen: bool = False
    pruefen_gruende: list[str] = field(default_factory=list)
    folgen_info: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Art des Eintrags (``ARTEN``) oder ``None``, wenn die Datei sie nicht nennt (dann gilt ``hoerspiel``, ``data-model.md`` 5)
    art: str | None = None
    #: woher ``art`` kommt (``ART_QUELLEN``); ``manuell`` wird nie überschrieben
    art_quelle: str | None = None
    #: Einzeltitel: genau eine Folge, steht für sich (Vertrag W, 14.2)
    einzeln: bool = False
    #: Alter von Hand (0 bis 18) oder ``None``; nur von Menschen gesetzt (Befehl 66, Zusammenführen), die Box ignoriert es, nicht im ``stand``
    alter_hand: int | None = None
    #: Häkchen „Auf die Boxen“ (Auswahl je Box, ``data-model.md`` 5): nur von Menschen gesetzt (Befehl 67), die Box ignoriert es; ``auf_boxen_am`` = wann
    auf_boxen: bool = False
    auf_boxen_am: str | None = None
    #: unbekannte Felder der Datei, die beim Schreiben erhalten bleiben (data-model.md, 1.4)
    extra: dict[str, Any] = field(default_factory=dict)
    ordner: str = ""

    @property
    def wie_normal(self) -> bool:
        """Die Serie gilt als normal (auch mit dem Altwert in ``typ``, P7)."""
        return ist_normal_typ(self.typ)

    def bereinige(self) -> None:
        """Doppelte Namen in ``folgen`` zählen einmal; ``folgen_info`` nur für vorhandene Namen."""
        gesehen: set[str] = set()
        self.folgen = [n for n in self.folgen if not (n in gesehen or gesehen.add(n))]
        self.folgen_info = {n: i for n, i in self.folgen_info.items() if n in gesehen}

    def to_json(self) -> dict[str, Any]:
        self.bereinige()
        aus: dict[str, Any] = {
            "schema_version": SERIE_SCHEMA,
            "id": self.id,
            "name": self.name,
            "typ": "normal",  # HA schreibt nur ``normal``; ein Altwert wird beim nächsten Schreiben ersetzt (``data-model.md``, ``serie.json``)
            "folgen": list(self.folgen),
            "angelegt_am": self.angelegt_am,
        }
        if self.pruefen:
            aus["pruefen"] = True
            aus["pruefen_gruende"] = list(self.pruefen_gruende)
        if self.art:
            aus["art"] = self.art
            aus["art_quelle"] = self.art_quelle or "manuell"
        if self.einzeln:
            aus["einzeln"] = True
        if gueltiges_alter(self.alter_hand):
            aus["alter_hand"] = self.alter_hand
        if self.auf_boxen:
            aus["auf_boxen"] = True
            if parse_iso(self.auf_boxen_am) is not None:
                aus["auf_boxen_am"] = self.auf_boxen_am
        if self.folgen_info:
            aus["folgen_info"] = {n: self.folgen_info[n] for n in self.folgen if n in self.folgen_info}
        aus.update(self.extra)
        return aus

    @property
    def stand(self) -> str:
        """Fingerabdruck von ``name``, ``folgen`` und den **von Menschen gesetzten** Feldern von ``folgen_info`` (16 Zeichen).

        Das sind ``anzeige``, ``nummer``, ``datum`` und ``pruefen`` (Vertrag W, Serie-Kurzform, seit 12.11.). Werte aus
        Hintergrundläufen (Dauer, Kapitel, Art, Cover und alles, was später dazukommt) ändern ihn nie."""
        self.bereinige()
        menschlich: dict[str, dict[str, Any]] = {}
        for name in self.folgen:
            info = {k: v for k, v in self.folgen_info.get(name, {}).items() if k in STAND_FELDER}
            if info:
                menschlich[name] = info
        daten: dict[str, Any] = {"name": self.name, "folgen": self.folgen, "folgen_info": menschlich}
        # AW2-Annahme: ``auf_boxen`` geht nur dann in den Fingerabdruck, wenn es ``true`` ist (der Vertrag nennt das Feld ohne Einzelheit); so bleibt jeder ``stand`` ohne Häkchen wie vorher
        if self.auf_boxen:  # seit 01.12. (Auswahl je Box): das Häkchen gehört zum ``stand``; ohne Häkchen bleibt der alte Fingerabdruck
            daten["auf_boxen"] = True
        return fingerabdruck(daten)

    def info(self, name: str) -> dict[str, Any]:
        return self.folgen_info.get(name, {})

    def anzeige(self, name: str) -> str:
        return self.info(name).get("anzeige") or anzeige_aus_name(name)

    def setze_info(self, name: str, **felder: Any) -> None:
        info = dict(self.folgen_info.get(name, {}))
        for k, v in felder.items():
            if v is None or v is False or v == []:
                info.pop(k, None)
                if k == "pruefen":
                    info.pop("pruefen_gruende", None)
            else:
                info[k] = v
        if info:
            self.folgen_info[name] = info
        else:
            self.folgen_info.pop(name, None)

    def loesche_pruefen(self, name: str) -> None:
        self.setze_info(name, pruefen=None)


def gueltiges_alter(wert: Any) -> bool:
    """Ein Alter gilt, wenn es ein ``int`` von 0 bis 18 ist (kein ``bool``; Altersfilter, Design 2. und 3.1)."""
    return isinstance(wert, int) and not isinstance(wert, bool) and 0 <= wert <= 18


def eintrags_alter(alter_hand: Any, shop_werte: Iterable[Any]) -> int | None:
    """Eintrags-Alter (Design 2.): ``alter_hand``, wenn gültig; sonst der kleinste gültige Shop-Wert; sonst ``None``.

    ``shop_werte``: ``alter_ab`` der Folgen des Eintrags (ungültige Werte zählen nicht)."""
    if gueltiges_alter(alter_hand):
        return alter_hand
    gueltig = [w for w in shop_werte if gueltiges_alter(w)]
    return min(gueltig) if gueltig else None


def anzeige_aus_name(name: str) -> str:
    """Anzeigename ohne Endung (Vertrag W, 3.2, Folge-Objekt)."""
    stamm, _, endung = name.rpartition(".")
    return stamm if stamm and endung.lower() in ENDUNGEN else name


def _bereinige_info(roh: Any) -> dict[str, Any]:
    if not isinstance(roh, dict):
        return {}
    info = dict(roh)
    if "anzeige" in info and not (isinstance(info["anzeige"], str) and 1 <= len(info["anzeige"]) <= FOLGE_ANZEIGE_MAX):
        info.pop("anzeige")
    if "nummer" in info and not (isinstance(info["nummer"], int) and not isinstance(info["nummer"], bool) and info["nummer"] >= 0):
        info.pop("nummer")
    if "datum" in info and not isinstance(info["datum"], str):
        info.pop("datum")
    if "eingang_am" in info and parse_iso(info["eingang_am"]) is None:  # ungültig = fehlt (``data-model.md`` 5, Auswahl je Box)
        info.pop("eingang_am")
    if "pruefen" in info and not isinstance(info["pruefen"], bool):
        info.pop("pruefen")
    if "pruefen_gruende" in info and not (
        isinstance(info["pruefen_gruende"], list) and all(isinstance(g, str) for g in info["pruefen_gruende"])
    ):
        info.pop("pruefen_gruende")
    return info


def serie_aus_json(roh: Any, ordner: str) -> Serie | None:
    """Prüft eine gelesene ``serie.json``. ``None``, wenn sie ungültig ist (die Box behandelt sie dann wie fehlend)."""
    if not isinstance(roh, dict) or roh.get("schema_version") != SERIE_SCHEMA:
        return None
    sid, name, typ, folgen, am = roh.get("id"), roh.get("name"), roh.get("typ"), roh.get("folgen"), roh.get("angelegt_am")
    if not gueltige_serien_id(sid) or not isinstance(name, str) or not 1 <= len(name) <= SERIE_NAME_MAX:
        return None
    if not ist_normal_typ(typ) or not isinstance(folgen, list) or parse_iso(am) is None:
        return None
    if not all(isinstance(n, str) and n and "/" not in n and "\\" not in n and n not in (".", "..") for n in folgen):
        return None
    bekannt = {
        "schema_version", "id", "name", "typ", "folgen", "angelegt_am", "pruefen", "pruefen_gruende", "folgen_info",
        "art", "art_quelle", "einzeln", "alter_hand", "auf_boxen", "auf_boxen_am",
    }
    art = roh.get("art") if roh.get("art") in ARTEN else None
    # Eine Art ohne (gültige) Quelle hat ein Mensch von Hand eingetragen: sie gilt als ``manuell`` und wird nie überschrieben
    art_quelle = (roh.get("art_quelle") if roh.get("art_quelle") in ART_QUELLEN else "manuell") if art else None
    s = Serie(
        id=sid,
        name=name,
        typ=typ,
        angelegt_am=am,
        folgen=list(folgen),
        pruefen=roh.get("pruefen") is True,
        pruefen_gruende=[g for g in roh.get("pruefen_gruende", []) if isinstance(g, str)]
        if isinstance(roh.get("pruefen_gruende"), list)
        else [],
        folgen_info={n: _bereinige_info(i) for n, i in (roh.get("folgen_info") or {}).items() if isinstance(n, str)}
        if isinstance(roh.get("folgen_info"), dict)
        else {},
        art=art,
        art_quelle=art_quelle,
        einzeln=roh.get("einzeln") is True,
        alter_hand=roh.get("alter_hand") if gueltiges_alter(roh.get("alter_hand")) else None,
        auf_boxen=roh.get("auf_boxen") is True,  # ungültig (kein bool) = fehlt, wie ``alter_hand``
        auf_boxen_am=roh.get("auf_boxen_am") if roh.get("auf_boxen") is True and parse_iso(roh.get("auf_boxen_am")) is not None else None,
        extra={k: v for k, v in roh.items() if k not in bekannt},
        ordner=ordner,
    )
    s.bereinige()
    return s


def lese_serie(ordner_pfad: Path) -> tuple[Serie | None, bool]:
    """``(Serie, vorhanden)``: ``vorhanden`` ist ``True``, wenn die Datei da ist (auch ungültig)."""
    datei = ordner_pfad / SERIE_JSON
    if not datei.exists():
        return None, False
    try:
        roh = dateien.lese_json(datei)
    except (OSError, ValueError):
        return None, True
    return serie_aus_json(roh, ordner_pfad.name), True


def schreibe_serie(ordner_pfad: Path, serie: Serie) -> None:
    dateien.schreibe_json_atomar(ordner_pfad / SERIE_JSON, serie.to_json())


# --------------------------------------------------------------------------
# Folgen auf der Platte
# --------------------------------------------------------------------------


class FolgenStat(NamedTuple):
    """Was ``stat_folge`` über eine Folge auf der Platte weiß. Die ersten vier Felder bauen das Folge-Objekt; der Rest bleibt **intern** (``SerieInfo.platte``, nie im
    WebSocket-Folgenobjekt): Er sagt der Box-Kopie, ob die Folge Kandidat ist und ob das Original sich geändert hat (Start mit Polster 6.1)."""

    art: str
    tracks: int
    groesse: int
    vorhanden: bool
    #: größter Track in Bytes (bei einer Einzeldatei ihre Größe)
    max_track_bytes: int = 0
    #: alle Audio-Tracks haben die Endung mp3 (bei einer Folge ohne Track: ``False``)
    nur_mp3: bool = False
    #: ``(name, bytes, mtime_ns)`` je Track in natürlicher Sortierung (wie ``quelle.tracks`` in ``stuecke.json``); bei einer Einzeldatei ein Eintrag
    signatur: tuple[tuple[str, int, int], ...] = ()


def stat_folge(ordner_pfad: Path, name: str) -> FolgenStat:
    """``FolgenStat`` (``art``, ``tracks``, ``groesse``, ``vorhanden`` und intern ``max_track_bytes``, ``nur_mp3``, ``signatur``) einer Folge. Ein Durchlauf: jeder Track
    wird **einmal** mit ``stat`` gelesen, auch für die Box-Kopie."""
    pfad = ordner_pfad / name
    try:
        if pfad.is_dir():
            tracks = sortiere_natuerlich(dateien.tracks_in_ordner(pfad))
            signatur: list[tuple[str, int, int]] = []
            for t in tracks:
                with contextlib.suppress(OSError):
                    st = (pfad / t).stat()
                    signatur.append((t, st.st_size, st.st_mtime_ns))
            groesse = sum(g for _n, g, _m in signatur)
            return FolgenStat(
                "ordner",
                max(len(tracks), 1),
                groesse,
                bool(tracks),
                max((g for _n, g, _m in signatur), default=0),
                bool(signatur) and len(signatur) == len(tracks) and all(ffprobe.endung_von(n) == "mp3" for n, _g, _m in signatur),
                tuple(signatur),
            )
        st = pfad.stat()
        return FolgenStat("datei", 1, st.st_size, True, st.st_size, ffprobe.endung_von(name) == "mp3", ((name, st.st_size, st.st_mtime_ns),))
    except OSError:
        return FolgenStat("datei", 1, 0, False)


def liste_auf_platte(ordner_pfad: Path) -> list[str]:
    """Audiodateien und Unterordner mit mindestens einem Track (kein Dotfile), natürlich sortiert."""
    namen: list[str] = []
    try:
        eintraege = list(os.scandir(ordner_pfad))
    except OSError:
        return []
    for e in eintraege:
        if e.name.startswith(".") or e.name == SERIE_JSON:
            continue
        try:
            if e.is_file() and dateien.ist_audio(e.name):
                namen.append(e.name)
            elif e.is_dir() and dateien.tracks_in_ordner(Path(e.path)):
                namen.append(e.name)
        except OSError:
            continue
    return sortiere_natuerlich(namen)


def pruefung_signatur(pfad: Path) -> tuple:
    try:
        if pfad.is_dir():
            return tuple(sorted((t, (pfad / t).stat().st_mtime_ns, (pfad / t).stat().st_size) for t in dateien.tracks_in_ordner(pfad)))
        st = pfad.stat()
        return ((pfad.name, st.st_mtime_ns, st.st_size),)
    except OSError:
        return ()


def scanne_serien(
    auftraege: list[tuple[Path, list[str], set[str]]],
) -> list[dict[str, tuple[FolgenStat, tuple | None]]]:
    """Alle Dateizugriffe für den Aufbau der Folgen-Objekte, gebündelt für mehrere Serien (Executor).

    ``auftraege``: je Serie ``(Ordner-Pfad, Folgen, Namen, deren Prüfsignatur gebraucht wird)``. Ergebnis je Serie:
    Folge -> ``(stat_folge, signatur | None)``. Rechnet nur; verändert keinen Zustand."""
    ergebnis = []
    for ordner_pfad, namen, mit_sig in auftraege:
        je_serie: dict[str, tuple[FolgenStat, tuple | None]] = {}
        for n in namen:
            statistik = stat_folge(ordner_pfad, n)
            je_serie[n] = (statistik, pruefung_signatur(ordner_pfad / n) if statistik.vorhanden and n in mit_sig else None)
        ergebnis.append(je_serie)
    return ergebnis


def pruefe_folge_pfad(pfad: Path) -> tuple[str, str | None]:
    """D5 für eine Datei oder einen Folgen-Ordner: ``("ok" | "warnung" | "nicht_moeglich", Code)``."""
    dateien_liste = [pfad] if pfad.is_file() else [pfad / t for t in dateien.tracks_in_ordner(pfad)]
    schlimmster: tuple[str, str | None] = ("ok", None)
    for d in dateien_liste:
        p = ffprobe.pruefe_datei(d)
        if p.ergebnis == "nicht_moeglich":
            return "nicht_moeglich", "pruefung_nicht_moeglich"
        if p.ergebnis in ("warnung", "ungueltig") and schlimmster[0] == "ok":
            schlimmster = ("warnung", p.hinweis if p.ergebnis == "warnung" else ffprobe.NICHT_LESBAR)
    return schlimmster


# --------------------------------------------------------------------------
# Papierkorb (data-model.md, Abschnitt 9)
# --------------------------------------------------------------------------

#: Arbeitsname eines Eintrags, der gerade zurückgeholt wird (``_papierkorb/.zurueck-<id>/``). ``RE_ID12`` passt
#: nicht darauf: ``lese_papierkorb`` und ``_raeume_papierkorb_reste`` überspringen ihn.
ARBEIT_PRAEFIX = ".zurueck-"


def papierkorb_anlegen(
    papierkorb: Path,
    quelle: Path,
    *,
    typ: str,
    grund: str,
    serie_id: str | None,
    serie_name: str | None,
    serie_ordner: str | None,
    folge_info: dict[str, Any] | None = None,
    serie_json: dict[str, Any] | None = None,
    pruefsummen: list[str] | None = None,
    geloescht_von: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verschiebt ``quelle`` in einen neuen Papierkorb-Eintrag ``_papierkorb/<id>/`` und gibt den Eintrag zurück.

    Aufbau: ``meta.json`` zuerst (atomar), dann ``inhalt/<name>`` (Umbenennen auf derselben Freigabe).
    Scheitert das Verschieben, wird alles zurückgebaut.
    """
    papierkorb.mkdir(parents=True, exist_ok=True)
    while True:
        eid = neue_id12()
        eintrag_pfad = papierkorb / eid
        try:
            eintrag_pfad.mkdir()
            break
        except FileExistsError:
            continue
    ist_ordner = quelle.is_dir()
    if ist_ordner:
        groesse = dateien.ordner_groesse(quelle)[1]
        anzahl = max(dateien.zaehle_audio(quelle), 1)  # "Anzahl Dateien (Tracks)": Audiodateien
        if typ == "serie":  # eine Serie im Papierkorb nimmt ihre Box-Kopien mit: ``.box`` zählt mit (``data-model.md`` 9, Schneller Start)
            box_dateien, box_bytes = dateien.box_groesse(quelle)
            if box_dateien or box_bytes:
                groesse += box_bytes
                anzahl = max(dateien.zaehle_audio(quelle), 0) + box_dateien or 1
    else:
        anzahl, groesse = 1, quelle.stat().st_size
    meta: dict[str, Any] = {
        "schema_version": 1,
        "id": eid,
        "typ": typ,
        "grund": grund,
        "geloescht_am": jetzt_iso(),
        "serie_id": serie_id,
        "serie_name": serie_name,
        "serie_ordner": serie_ordner,
        "name": quelle.name,
        "art": "ordner" if ist_ordner else "datei",
        "dateien": anzahl,
        "groesse_bytes": groesse,
        "folge_info": folge_info,
        "serie_json": serie_json,
    }
    if pruefsummen:
        meta["index_pruefsummen"] = pruefsummen
    if geloescht_von:
        meta["geloescht_von"] = geloescht_von
    try:
        dateien.schreibe_json_atomar(eintrag_pfad / "meta.json", meta)
        (eintrag_pfad / "inhalt").mkdir()
        os.rename(quelle, eintrag_pfad / "inhalt" / quelle.name)
    except BaseException:
        shutil.rmtree(eintrag_pfad, ignore_errors=True)
        raise
    return meta


def lese_papierkorb(papierkorb: Path) -> list[dict[str, Any]]:
    """Alle vollständigen Einträge (``meta.json`` und ``inhalt/``), neueste zuerst."""
    aus: list[dict[str, Any]] = []
    try:
        eintraege = list(os.scandir(papierkorb))
    except OSError:
        return aus
    for e in eintraege:
        if not e.is_dir() or not RE_ID12.match(e.name):
            continue
        pfad = Path(e.path)
        try:
            meta = dateien.lese_json(pfad / "meta.json")
        except (OSError, ValueError):
            _LOGGER.warning("papierkorb_unvollstaendig: %s (meta.json fehlt oder ist ungültig)", e.name)
            continue
        if not (pfad / "inhalt").is_dir() or not isinstance(meta, dict) or meta.get("id") != e.name:
            _LOGGER.warning("papierkorb_unvollstaendig: %s", e.name)
            continue
        meta["_ns"] = e.stat().st_mtime_ns  # nur zum Sortieren innerhalb derselben Sekunde
        aus.append(meta)
    aus.sort(key=lambda m: (parse_iso(m.get("geloescht_am")) or jetzt(), m["_ns"], m.get("id", "")), reverse=True)
    for m in aus:
        m.pop("_ns", None)
    return aus


def raeume_arbeitsnamen(papierkorb: Path, laufend: set[str] | frozenset[str] = frozenset()) -> int:
    """Führt liegen gebliebene Arbeitsnamen (``.zurueck-<id>``) sauber zurück. Gibt die Zahl der Reste zurück.

    Beim Zurückholen wird ein Eintrag erst auf den Arbeitsnamen umbenannt (ein Schritt, damit ``lese_papierkorb``
    nie einen halben Eintrag sieht), dann wird der Inhalt zurückgelegt und der Rest gelöscht. Bricht HA dazwischen ab
    (Absturz, Stromausfall), bleibt Folgendes übrig, und diese Funktion räumt es beim nächsten Start
    (``Medien.pruefen``) und beim nächsten Listen auf:

    * ``inhalt/`` enthält noch etwas: Das Zurücklegen hat nicht stattgefunden. Der Eintrag bekommt seinen Namen ``<id>``
      zurück und ist wieder ganz im Papierkorb (nichts geht verloren).
    * ``inhalt/`` ist leer oder fehlt: Der Inhalt liegt schon an seinem Platz (Serie, Medienordner, Eingang). Übrig
      sind nur ``meta.json`` und leere Ordner; sie werden gelöscht. Eine Folge, deren Eintrag in ``serie.json`` noch
      fehlte, nimmt die nächste Prüfung als neue Datei auf.

    ``laufend`` nennt Arbeitsnamen, die gerade bearbeitet werden; sie bleiben unberührt."""
    try:
        eintraege = list(os.scandir(papierkorb))
    except OSError:
        return 0
    anzahl = 0
    for e in eintraege:
        if not e.is_dir() or not e.name.startswith(ARBEIT_PRAEFIX) or e.name in laufend:
            continue
        eid = e.name[len(ARBEIT_PRAEFIX) :]
        if not RE_ID12.match(eid):
            continue
        pfad = Path(e.path)
        anzahl += 1
        try:
            inhalt = pfad / "inhalt"
            hat_inhalt = inhalt.is_dir() and any(inhalt.iterdir())
            if hat_inhalt and (pfad / "meta.json").exists() and not (papierkorb / eid).exists():
                os.rename(pfad, papierkorb / eid)
                _LOGGER.warning("papierkorb: Eintrag %s nach abgebrochenem Zurückholen wieder eingeordnet", eid)
            elif not hat_inhalt:
                shutil.rmtree(pfad, ignore_errors=True)
                _LOGGER.info("papierkorb: Rest von %s nach Zurückholen aufgeräumt", eid)
        except OSError as err:
            _LOGGER.warning("papierkorb: Arbeitsname %s nicht aufgeräumt: %s", e.name, err)
    return anzahl


def eintrag_fuer_seite(meta: dict[str, Any]) -> dict[str, Any]:
    """Papierkorb-Eintrag in der Form des Vertrags W (3.3)."""
    typ = meta.get("typ")
    if typ == "folge":
        info = meta.get("folge_info") or {}
        anzeige = info.get("anzeige") or anzeige_aus_name(meta.get("name", ""))
    elif typ == "serie":
        anzeige = meta.get("serie_name") or meta.get("name", "")
    else:
        anzeige = meta.get("name", "")
    return {
        "id": meta["id"],
        "typ": typ,
        "serie_id": meta.get("serie_id"),
        "serie_name": meta.get("serie_name"),
        "folge": meta.get("name") if typ == "folge" else None,
        "anzeige": anzeige,
        "art": meta.get("art", "datei"),
        "tracks": meta.get("dateien", 1),
        "groesse_bytes": meta.get("groesse_bytes", 0),
        "grund": meta.get("grund", "manuell"),
        "geloescht_am": meta.get("geloescht_am"),
        "geloescht_von": meta.get("geloescht_von") if isinstance(meta.get("geloescht_von"), dict) else None,
    }


# --------------------------------------------------------------------------
# Reihenfolge einfügen (Vertrag W, 11.6)
# --------------------------------------------------------------------------


def einfuege_index(folgen: list[str], infos: dict[str, dict[str, Any]], nummer: int | None) -> int:
    """Wo eine neue Folge mit ``nummer`` in die vorhandene Reihenfolge kommt, ohne diese zu ändern."""
    if nummer is None:
        return len(folgen)
    mit_nummer = [(i, infos.get(n, {}).get("nummer")) for i, n in enumerate(folgen)]
    mit_nummer = [(i, z) for i, z in mit_nummer if isinstance(z, int)]
    for i, z in mit_nummer:
        if z > nummer:
            return i
    kleiner = [i for i, z in mit_nummer if z <= nummer]
    return kleiner[-1] + 1 if kleiner else len(folgen)


# --------------------------------------------------------------------------
# Zwischenspeicher
# --------------------------------------------------------------------------


@dataclass
class SerieInfo:
    """Eine Serie im Zwischenspeicher der letzten Prüfung."""

    serie: Serie
    ordner: str
    folgen_objekte: list[dict[str, Any]] = field(default_factory=list)
    hinweise: list[dict[str, Any]] = field(default_factory=list)
    #: Fingerabdruck der angezeigten Cover-Datei und ihre Quelle (``eigen`` oder ``auto``); ``None``: kein Cover (Vertrag W, 14.2)
    cover_stand: str | None = None
    cover_quelle: str | None = None
    #: je Folge, was ``stat_folge`` gefunden hat (intern: die Box-Kopie liest daraus Kandidat und Signatur, Start mit Polster 6.1); nie im WebSocket-Folgenobjekt
    platte: dict[str, FolgenStat] = field(default_factory=dict)


@dataclass
class PruefErgebnis:
    neue_serien: int = 0
    neue_folgen: int = 0
    entfernte_folgen: int = 0
    hinweise: int = 0
    geaenderte: set[str] = field(default_factory=set)


class Medien:
    """Medienverwaltung (``media.py``)."""

    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.pfade = hub.pfade
        self.serien: dict[str, SerieInfo] = {}
        self.reservierte_hinweise: list[dict[str, Any]] = []
        #: Hinweise, die nur das Einsortieren kennt (``serie_name_doppelt``): Serien-ID -> (Name der Serie, Hinweis). Im Arbeitsspeicher;
        #: der Hinweis gilt, solange die Serie diesen Namen trägt (ein Umbenennen blendet ihn aus)
        self.zusatz_hinweise: dict[str, tuple[str, dict[str, Any]]] = {}
        self.geprueft_am: str | None = None
        #: Ordner, die die letzte Prüfung nicht lesen konnte (``OSError``): die Auswahl hält deren Einträge und zählt die Prüfung nicht (Design 4.3 Punkt 3)
        self.unlesbare_ordner: set[str] = set()
        self.pruefung_laeuft = False
        self._pruefung_task: asyncio.Task | None = None
        self._sperren: dict[str, asyncio.Lock] = {}
        #: Arbeitsnamen von Einträgen, die gerade zurückgeholt werden (Namen nur ``.zurueck-<id>``); die Aufräumfunktion lässt sie in Ruhe
        self._zurueck_laufend: set[str] = set()
        #: Suchindex über Einträge und Folgen (``bibliothek.py``)
        self.bibliothek = Bibliothek(self)
        #: (ordner, name) -> {"sig": …, "ergebnis": …, "hinweis": …}
        self._pruefergebnisse: dict[tuple[str, str], dict[str, Any]] = {}

    # --- Hilfen ---------------------------------------------------------------

    def _executor(self, func, *args):
        return self.hub.hass.async_add_executor_job(func, *args)

    def sperre(self, serie_id: str) -> asyncio.Lock:
        return self._sperren.setdefault(serie_id, asyncio.Lock())

    @contextlib.asynccontextmanager
    async def sperren(self, *serien_ids: str):
        """Nimmt die Sperren der Serien in aufsteigender Serien-ID (Vertrag W, Abschnitt 1)."""
        locks = [self.sperre(i) for i in sorted(set(serien_ids))]
        for lock in locks:
            await lock.acquire()
        try:
            yield
        finally:
            for lock in reversed(locks):
                lock.release()

    def pfad_serie(self, ordner: str) -> Path:
        return self.pfade.medien / ordner

    async def _medien_erreichbar(self) -> None:
        ok = await self._executor(self.pfade.medien.is_dir)
        if not ok:
            raise TobiboxFehler("medien_nicht_erreichbar")

    def _fehler_schreiben(self, err: BaseException) -> TobiboxFehler:
        _LOGGER.error("Schreiben auf die Freigabe fehlgeschlagen: %s", err)
        return TobiboxFehler("medien_schreibfehler")

    def tobies_der_serie(self, serie_id: str) -> list[dict[str, Any]]:
        """Tobies, deren Ziel auf die Serie oder eine ihrer Folgen zeigt."""
        return self.hub.tobies(lambda z: z.get("serie") == serie_id and z["typ"] in ("serie", "folge"))

    def tobies_mit_wirkung(self, serie: Any) -> list[dict[str, Any]]:
        """Tobies für die Rückfrage: Ziel ist die Serie selbst oder eine **vorhandene** Folge.

        Ein Tobie auf eine schon gelöschte Folge spielt ohnehin nichts und braucht keine Bestätigung
        (sonst fragt die Seite endlos, weil sie ihn nicht sieht). ``tobies_der_serie`` zählt ihn weiter mit.
        """
        vorhanden = set(serie.folgen)
        return self.hub.tobies(
            lambda z: z.get("serie") == serie.id and (z["typ"] == "serie" or (z["typ"] == "folge" and z.get("folge") in vorhanden))
        )

    def tobies_der_folge(self, serie_id: str, folge: str) -> list[dict[str, Any]]:
        return self.hub.tobies(lambda z: z["typ"] == "folge" and z.get("serie") == serie_id and z.get("folge") == folge)

    def tobies_der_ganzen_serie(self, serie_id: str) -> list[dict[str, Any]]:
        return self.hub.tobies(lambda z: z["typ"] == "serie" and z.get("serie") == serie_id)

    # --- Serie-Kurzform und Folge-Objekt -------------------------------------------

    def kurzform(
        self,
        info: SerieInfo,
        tobie_zaehler: dict[str, int] | None = None,
        nutzer_id: str | None = None,
        *,
        online_vorschlaege: bool = False,
        alter_je_serie: dict[str, int | None] | None = None,
    ) -> dict[str, Any]:
        """Serie-Kurzform (Vertrag W, Abschnitt 3 und 14.2). Listen reichen ``tobie_zaehler`` durch (einmal gezählt).

        ``dauer_s``: Summe der bekannten Folgendauern (``null``, solange keine bekannt ist). ``hoerstelle``: nur wenn der **Anfragende**
        (``nutzer_id`` aus der Verbindung) angefangen hat, nur seine eigene (14.2).

        Online-Suche (14.2): ``online`` steht immer da (für alle, ``None`` ohne Änderung der letzten 30 Tage); ``online_vorschlaege`` (Zahl) nur mit
        ``online_vorschlaege=True``, das die Aufrufer für Administratoren in ``serien/list``, ``serie/get`` und Nr. 51 setzen."""
        s = info.serie
        anzahl_pruefen = sum(1 for n in s.folgen if s.info(n).get("pruefen"))
        anzahl_tobies = len(self.tobies_der_serie(s.id)) if tobie_zaehler is None else tobie_zaehler.get(s.id, 0)
        aus = {
            "id": s.id,
            "name": s.name,
            "typ": s.typ,
            "ordner": info.ordner,
            "anzahl_folgen": len(s.folgen),
            "anzahl_tobies": anzahl_tobies,
            "angelegt_am": s.angelegt_am,
            "stand": s.stand,
            "pruefen": bool(s.pruefen),
            "anzahl_pruefen": anzahl_pruefen,
            "hinweise": self._hinweise_der_serie(info),
            "art": s.art or ART_VORGABE,
            "art_quelle": s.art_quelle if s.art else "geraten",
            "einzeln": bool(s.einzeln),
            "cover_stand": info.cover_stand,
            "cover_quelle": info.cover_quelle,
            "dauer_s": self.hub.medieninfo.serie_dauer(s.id, s.folgen),
            "kapitel_anzahl": self.hub.medieninfo.kapitel_anzahl(s.id, s.folgen),  # A3b3: Summe der Kapitel aller Folgen; 0 = keine Liste
        }
        hoerstelle = self.hub.hoerstellen.kurz(nutzer_id, s.id)
        if hoerstelle is not None:
            aus["hoerstelle"] = hoerstelle
        aus["favorit"] = self.hub.favoriten.gesetzt(s.id)  # nur der Stern der Serie als Ganzes (Vertrag W, 14.2; Fähigkeit ``favoriten``)
        if self.hub.gehoert.verfuegbar:
            aus["zuletzt_gehoert_am"] = self.hub.gehoert.zuletzt_gehoert_am(s.id)  # Fähigkeit ``gehoert``; aus dem Zwischenspeicher
        aus["online"] = self.hub.online.kurz_online(s.id)  # Fähigkeit ``online_suche`` nicht nötig (Ausgabefeld, für alle)
        if online_vorschlaege:
            aus["online_vorschlaege"] = self.hub.online.vorschlaege_zahl(s.id)
        # Altersfilter (14.2): ``alter_ab`` = Eintrags-Alter, dieselbe Quelle wie der Filter; ``alter_hand`` nur, wenn von Hand gesetzt
        alter = alter_je_serie.get(s.id) if alter_je_serie is not None else self._eintrags_alter(s)
        if alter is not None:
            aus["alter_ab"] = alter
        if s.alter_hand is not None:
            aus["alter_hand"] = s.alter_hand
        # Auswahl je Box (14.2, Ausgabefelder ohne Fähigkeit): das Häkchen und, wenn der Eintrag in der Auswahl steht, Grund und Umfang
        aus["auf_boxen"] = bool(s.auf_boxen)
        grund = self.hub.auswahl.grund_von(s.id)
        if grund is not None:
            g, umfang = grund
            # B3 (02.12.): Nennen die Folgen-Ziele alle Folgen der Serie (typisch ein Einzeltitel), ist es nicht „nur Folge“, sondern ``ganz``
            if umfang == "folge" and s.folgen and set(s.folgen) <= self.hub.auswahl.folgen_im_ziel(s.id):
                umfang = "ganz"
            aus["auswahl_grund"], aus["auswahl_umfang"] = g, umfang
        return aus

    def _eintrags_alter(self, s: Serie) -> int | None:
        """Eintrags-Alter einer Serie aus ``alter_hand`` und den Shop-Werten im Store (nur Folgen aus ``serie.folgen``)."""
        folgen = self.hub.online.store.lies(s.id).get("folgen")
        if not isinstance(folgen, dict):  # kaputter Store-Eintrag: keine Folge hat ein Shop-Alter
            folgen = {}
        return eintrags_alter(s.alter_hand, (f.get("alter_ab") if isinstance(f := folgen.get(n), dict) else None for n in s.folgen))

    def eintrags_alter_je_serie(self) -> dict[str, int | None]:
        """Ein Wörterbuch ``serie_id -> Eintrags-Alter`` für **eine** Anfrage (nie gespeichert; Design 4.2)."""
        return {sid: self._eintrags_alter(i.serie) for sid, i in self.serien.items()}

    def _folge_objekt(
        self, s: Serie, ordner: str, name: str, platte: tuple[FolgenStat, tuple | None]
    ) -> dict[str, Any]:
        """Baut das Folge-Objekt in der Event-Loop; ``platte`` kommt aus ``scanne_serien`` (Executor). Die internen Felder von ``FolgenStat`` gehören nicht ins Objekt."""
        (art, tracks, groesse, vorhanden, *_intern), signatur = platte
        info = s.info(name)
        cache = self._pruefergebnisse.get((ordner, name))
        if not vorhanden:
            pruefung, hinweis = "nicht_geprueft", "datei_fehlt"
        elif cache and cache["sig"] == signatur:
            pruefung = cache["ergebnis"]
            hinweis = cache["hinweis"]
        else:
            pruefung, hinweis = "nicht_geprueft", None
        if pruefung == "ok":
            hinweis = None
        return {
            "name": name,
            "anzeige": info.get("anzeige") or anzeige_aus_name(name),
            "nummer": info.get("nummer"),
            "datum": info.get("datum"),
            "art": art,
            "tracks": tracks,
            "groesse_bytes": groesse,
            "pruefung": pruefung,
            "hinweis": hinweis,
            "pruefen": bool(info.get("pruefen")),
            "pruefen_gruende": list(info.get("pruefen_gruende", [])) if info.get("pruefen") else [],
            "tobies": self.tobies_der_folge(s.id, name),
        }

    async def _baue_infos(self, auftraege: list[tuple[Serie, str, list[dict[str, Any]]]]) -> list[SerieInfo]:
        """``SerieInfo`` für mehrere Serien mit **einem** Executor-Aufruf für alle Plattenzugriffe.

        Der Executor liest nur die Platte; Zwischenspeicher und Tobies liest die Event-Loop danach."""
        scan_auftraege = [
            (self.pfad_serie(o), list(s.folgen), {n for n in s.folgen if (o, n) in self._pruefergebnisse})
            for s, o, _ in auftraege
        ]

        def lies_platte() -> tuple[Any, list[tuple[str | None, str | None]]]:
            return scanne_serien(scan_auftraege), [cover_zustand(a[0]) for a in scan_auftraege]

        scan, covers = await self._executor(lies_platte)
        infos = []
        for (s, o, hinweise), platte_je_serie, (cover_stand, cover_quelle) in zip(auftraege, scan, covers, strict=True):
            info = SerieInfo(serie=s, ordner=o, hinweise=list(hinweise), cover_stand=cover_stand, cover_quelle=cover_quelle)
            info.folgen_objekte = [self._folge_objekt(s, o, n, platte_je_serie[n]) for n in s.folgen]
            info.platte = {n: platte_je_serie[n][0] for n in s.folgen}
            infos.append(info)
        return infos

    def _hinweis(self, code: str, folge: str | None = None, **mehr: Any) -> dict[str, Any]:
        return {"code": code, "folge": folge, "text": self.hub.t(f"hinweis_{code}", folge=folge or "", datei=folge or "", **mehr)}

    def merke_hinweis(self, serie: Serie, code: str, **mehr: Any) -> None:
        """Hält einen Hinweis fest, der zur Serie in ihrem jetzigen Namen gehört (``serie_name_doppelt``, Vertrag W, 14.4)."""
        self.zusatz_hinweise[serie.id] = (serie.name, self._hinweis(code, None, **mehr))

    def _hinweise_der_serie(self, info: SerieInfo) -> list[dict[str, Any]]:
        hinweise = list(info.hinweise)
        zusatz = self.zusatz_hinweise.get(info.serie.id)
        if zusatz is not None and zusatz[0] == info.serie.name and all(h["code"] != zusatz[1]["code"] for h in hinweise):
            hinweise.append(dict(zusatz[1]))
        return hinweise

    # --- Prüfung der Freigabe (Vertrag W, Nr. 9) ---------------------------------------

    def pruefung_starten(self) -> tuple[bool, bool]:
        """``(gestartet, laeuft_bereits)``: Die Prüfung läuft im Hintergrund."""
        if self.pruefung_laeuft:
            return False, True
        self.pruefung_laeuft = True
        self._pruefung_task = self.hub.hass.async_create_background_task(self._pruefung_hintergrund(), "tobibox_pruefung")
        return True, False

    async def _pruefung_hintergrund(self) -> None:
        try:
            await self.pruefen()
        except TobiboxFehler as err:
            _LOGGER.warning("Prüfung der Freigabe nicht möglich: %s", err.code)
        except Exception:
            _LOGGER.exception("Prüfung der Freigabe fehlgeschlagen")
        finally:
            self.pruefung_laeuft = False

    async def pruefen(self) -> PruefErgebnis:
        """Prüft die Freigabe: neue Ordner und Dateien, fehlende Folgen, doppelte IDs, Format und Kopierschutz (D5)."""
        self.pruefung_laeuft = True
        ergebnis = PruefErgebnis()
        try:
            await self._medien_erreichbar()
            ordner, reserviert = await self._executor(self._liste_ordner)
            await self._executor(self._raeume_part_dateien)
            await self._executor(raeume_arbeitsnamen, self.pfade.papierkorb, self._zurueck_laufend)
            stand_beginn = dict(self.serien)
            alt = {sid: i.serie.stand for sid, i in stand_beginn.items()}
            gesehen: dict[str, tuple[Serie, list[dict[str, Any]]]] = {}
            ids_gesehen: dict[str, list[tuple[str, Serie]]] = {}
            unlesbar: set[str] = set()
            for name in ordner:
                try:
                    schnell_id = await self._executor(self._schnelle_id, name)
                    async with self.sperren(schnell_id):
                        bekannt = {n: c for (o, n), c in self._pruefergebnisse.items() if o == name}  # Schnappschuss für den Executor
                        info = await self._executor(self._pruefe_ordner, name, bekannt)
                except OSError as err:
                    _LOGGER.warning("Ordner %s nicht lesbar: %s", name, err)
                    unlesbar.add(name)
                    continue
                if info is None:
                    continue
                s, hinweise, delta, neue_ergebnisse = info
                self._pruefergebnisse.update({(name, n): c for n, c in neue_ergebnisse.items()})
                ergebnis.neue_serien += delta["neue_serie"]
                ergebnis.neue_folgen += delta["neue_folgen"]
                ergebnis.entfernte_folgen += delta["entfernte_folgen"]
                ids_gesehen.setdefault(s.id, []).append((name, s))
                gesehen[name] = (s, hinweise)
            self.unlesbare_ordner = unlesbar
            # Doppelte IDs: die jüngere Kopie bekommt eine neue ID (data-model.md, Abschnitt 5)
            for sid, kopien in ids_gesehen.items():
                if len(kopien) < 2:
                    continue
                kopien.sort(key=lambda k: (parse_iso(k[1].angelegt_am) or jetzt(), k[0]))
                for name, s in kopien[1:]:
                    async with self.sperren(sid):
                        s.id = neue_id12()
                        await self._executor(schreibe_serie, self.pfad_serie(name), s)
                    gesehen[name] = (s, [*gesehen[name][1], self._hinweis("doppelte_id_korrigiert")])
                    ergebnis.hinweise += 1
            # Ein Executor-Aufruf für die Plattenzugriffe aller Serien (nach Ordnername, vorläufig)
            infos = await self._baue_infos([(s, name, hinweise) for name, (s, hinweise) in gesehen.items()])
            neu: dict[str, SerieInfo] = dict(zip(gesehen, infos, strict=True))
            ersatz = {i.serie.id: i for i in neu.values()}
            # Serien, die während der Prüfung angelegt wurden (Ordnerliste war schon gelesen), nicht verlieren;
            # eine währenddessen gelöschte Serie (Ordner weg) kommt nicht zurück
            for sid, info in self.serien.items():
                if sid not in stand_beginn and sid not in ersatz and self.pfad_serie(info.ordner).is_dir():
                    ersatz[sid] = info
            self.serien = ersatz
            self.reservierte_hinweise = [
                self._hinweis("reservierter_ordner", folge=r) for r in reserviert if not ist_systemordner(r)
            ]
            ergebnis.hinweise += sum(len(i.hinweise) for i in self.serien.values()) + len(self.reservierte_hinweise)
            self.geprueft_am = jetzt_iso()
            ergebnis.geaenderte = {sid for sid, i in self.serien.items() if alt.get(sid) != i.serie.stand} | (
                set(alt) - set(self.serien)
            )
            if ergebnis.geaenderte:
                self.hub.emit("medien", "serien_geaendert", {"serie_ids": sorted(ergebnis.geaenderte)})
            self.hub.emit(
                "medien",
                "pruefung_fertig",
                {
                    "geprueft_am": self.geprueft_am,
                    "neue_serien": ergebnis.neue_serien,
                    "neue_folgen": ergebnis.neue_folgen,
                    "entfernte_folgen": ergebnis.entfernte_folgen,
                    "hinweise": ergebnis.hinweise,
                },
            )
            self.hub.boxkopie.nach_pruefung()  # „Original veraltet“ (Schneller Start 4.4, P44): ``quelle`` aus dem Store gegen ``stat`` des Originals
            return ergebnis
        finally:
            self.pruefung_laeuft = False

    def _liste_ordner(self) -> tuple[list[str], list[str]]:
        ordner: list[str] = []
        reserviert: list[str] = []
        for e in sorted(os.scandir(self.pfade.medien), key=lambda e: e.name):
            if e.name.startswith(".") or not e.is_dir():
                continue
            (reserviert if ist_reserviert(e.name) else ordner).append(e.name)
        return ordner, reserviert

    def _raeume_part_dateien(self) -> None:
        """Reste ``*.part`` älter als 24 h in ``_upload/`` löschen (Vertrag W, 5.2)."""
        upload = self.pfade.upload
        if not upload.is_dir():
            return
        jetzt_s = jetzt().timestamp()
        for e in os.scandir(upload):
            if e.name.endswith(".part"):
                with contextlib.suppress(OSError):
                    if jetzt_s - e.stat().st_mtime > PART_MAX_ALTER_S:
                        os.unlink(e.path)

    def _schnelle_id(self, ordner: str) -> str:
        """Die ID, die ``_pruefe_ordner`` für diesen Ordner verwenden wird (für die Sperre)."""
        pfad = self.pfad_serie(ordner)
        datei = pfad / SERIE_JSON
        try:
            roh = dateien.lese_json(datei)
            if isinstance(roh, dict) and gueltige_serien_id(roh.get("id")):
                return roh["id"]
        except (OSError, ValueError):
            pass
        return ordner if gueltige_serien_id(ordner) else f"ordner:{ordner}"

    def _pruefe_ordner(
        self, ordner: str, bekannt: dict[str, dict[str, Any]]
    ) -> tuple[Serie, list[dict[str, Any]], dict[str, int], dict[str, dict[str, Any]]] | None:
        """Prüft einen Serien-Ordner und schreibt ``serie.json`` bei Bedarf (läuft im Executor, unter der Sperre).

        ``bekannt``: Schnappschuss der Prüfergebnisse dieses Ordners (Folge -> Eintrag). Neue Ergebnisse kommen als
        letztes Element zurück; die Event-Loop übernimmt sie (der Executor verändert den Zwischenspeicher nicht)."""
        pfad = self.pfad_serie(ordner)
        hinweise: list[dict[str, Any]] = []
        delta = {"neue_serie": 0, "neue_folgen": 0, "entfernte_folgen": 0}
        serie, vorhanden = lese_serie(pfad)
        geaendert = False
        if serie is None:
            if vorhanden:
                hinweise.append(self._hinweis("serie_json_ungueltig_repariert"))
            else:
                delta["neue_serie"] = 1
            roh_id = None
            roh_name = None
            roh_typ = "normal"
            if vorhanden:
                try:
                    roh = dateien.lese_json(pfad / SERIE_JSON)
                    if isinstance(roh, dict):
                        roh_id = roh.get("id") if gueltige_serien_id(roh.get("id")) else None
                        if isinstance(roh.get("name"), str) and 1 <= len(roh["name"]) <= SERIE_NAME_MAX:
                            roh_name = roh["name"]
                        roh_typ = roh.get("typ") if ist_normal_typ(roh.get("typ")) else "normal"
                except (OSError, ValueError):
                    pass
            # Ordner ohne serie.json: ID = Ordnername (Zeiger und Zuordnungen bleiben, data-model.md, Abschnitt 5)
            sid = roh_id or (ordner if gueltige_serien_id(ordner) else neue_id12())
            serie = Serie(
                id=sid,
                name=(roh_name or anzeigename(ordner, SERIE_NAME_MAX) or ordner[:SERIE_NAME_MAX]),
                typ=roh_typ,
                angelegt_am=jetzt_iso(),
                ordner=ordner,
            )
            geaendert = True
        alt_folgen = list(serie.folgen)
        auf_platte = liste_auf_platte(pfad)
        platte_set = set(auf_platte)
        fehlend = [n for n in serie.folgen if n not in platte_set]
        for n in fehlend:
            hinweise.append(self._hinweis("datei_fehlt", n))
        delta["entfernte_folgen"] = len(fehlend)
        serie.folgen = [n for n in serie.folgen if n in platte_set]
        neue = [n for n in auf_platte if n not in set(serie.folgen)]
        delta["neue_folgen"] = len(neue)
        serie.folgen.extend(neue)  # neue Dateien und Folgen-Ordner hinten (Entscheidung F)
        if neue:
            # Auswahl je Box (Design 4.4, Setzstelle b): ein Mensch hat die Datei eben gebracht; bestehende Folgen bekommen kein ``eingang_am``
            eingang_jetzt = jetzt_iso()
            for n in neue:
                serie.setze_info(n, eingang_am=eingang_jetzt)
        serie.bereinige()
        if serie.folgen != alt_folgen:
            geaendert = True
        if geaendert:
            schreibe_serie(pfad, serie)
        serie.ordner = ordner
        neue_ergebnisse: dict[str, dict[str, Any]] = {}
        # Format- und Kopierschutz-Prüfung (D5): neue Dateien immer, bekannte nur, wenn sie sich geändert haben
        for n in serie.folgen:
            sig = pruefung_signatur(pfad / n)
            cache = bekannt.get(n)
            if cache and cache["sig"] == sig:
                continue
            if n in neue or cache is not None:
                ergebnis, code = pruefe_folge_pfad(pfad / n)
                bekannt[n] = neue_ergebnisse[n] = {"sig": sig, "ergebnis": ergebnis, "hinweis": code}
        for n in serie.folgen:
            c = bekannt.get(n)
            if c and c["ergebnis"] in ("warnung", "nicht_moeglich") and c["hinweis"]:
                hinweise.append(self._hinweis(c["hinweis"], n))
        return serie, hinweise, delta, neue_ergebnisse

    # --- Lesen ----------------------------------------------------------------------

    async def _stelle_geprueft_sicher(self) -> None:
        if self.geprueft_am is None:
            await self._medien_erreichbar()
            try:
                async with asyncio.timeout(8):
                    await self.pruefen()
            except TimeoutError as err:
                raise TobiboxFehler("medien_nicht_erreichbar") from err

    async def serien_liste(
        self,
        *,
        art: str | None = None,
        text: str | None = None,
        auch_folgen: bool = False,
        filter_: list[str] | None = None,
        sortierung: str = "name",
        limit: int | None = None,
        offset: int = 0,
        nutzer_id: str | None = None,
        ist_admin: bool = False,
        alter: int | str | None = None,
    ) -> dict[str, Any]:
        """``serien/list`` (Vertrag W, Nr. 3 und 14.2). Ohne Eingaben wie bis 11.11.: alle Einträge nach Name.

        ``nutzer_id``: der Anfragende (aus der Verbindung): für ``hoerstelle`` und die Sortierung ``angehoert``. ``ist_admin``: nur Administratoren
        bekommen ``online_vorschlaege`` und dürfen nach ``online_vorschlag`` filtern (sonst ``unauthorized``)."""
        if "online_vorschlag" in (filter_ or ()) and not ist_admin:
            raise TobiboxFehler("unauthorized")
        await self._stelle_geprueft_sicher()
        zs = await self.hub.gehoert.zwischenspeicher()  # Zwischenspeicher für ``zuletzt_gehoert_am`` und die Sortierungen (``None`` ohne Datenbank)
        alter_je_serie = self.eintrags_alter_je_serie()  # nach allen ``await``: Filter und ``alter_ab`` der Kurzform lesen denselben Stand
        infos, gesamt, weitere, zaehler = self.bibliothek.serien(
            art=art, text=text, auch_folgen=auch_folgen, filter_=filter_, sortierung=sortierung, limit=limit, offset=offset,
            hoerzeiten=self.hub.hoerstellen.zeiten(nutzer_id) if sortierung == "angehoert" else None,
            favoriten=self.hub.favoriten.schluessel(),
            zuletzt_gehoert=zs.zuletzt if zs is not None else None,
            meist_gehoert=zs.meist if zs is not None else None,
            online_vorschlag=(
                {sid for sid in self.serien if self.hub.online.vorschlaege_zahl(sid)} if "online_vorschlag" in (filter_ or ()) else None
            ),
            alter=alter,
            alter_je_serie=alter_je_serie,
            auf_boxen=self.hub.auswahl.serien_in_auswahl() if "auf_boxen" in (filter_ or ()) else None,
            weggelassen=self.hub.auswahl.weggelassen_serien() if "weggelassen" in (filter_ or ()) else None,
        )
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return {
            "serien": [self.kurzform(i, zaehler, nutzer_id, online_vorschlaege=ist_admin, alter_je_serie=alter_je_serie) for i in infos],
            "gesamt": gesamt,
            "weitere": weitere,
            "geprueft_am": self.geprueft_am,
            "pruefung_laeuft": self.pruefung_laeuft,
            "hinweise": list(self.reservierte_hinweise),
        }

    async def folgen_liste(
        self,
        *,
        art: str | None = None,
        text: str | None = None,
        filter_: list[str] | None = None,
        sortierung: str = "titel",
        limit: int = 60,
        offset: int = 0,
    ) -> dict[str, Any]:
        """``folgen/list`` (Vertrag W, Nr. 37): Folgen und Einzeltitel aller Einträge."""
        await self._stelle_geprueft_sicher()
        zeilen, gesamt, weitere = self.bibliothek.folgen(
            art=art, text=text, filter_=filter_, sortierung=sortierung, limit=limit, offset=offset, favoriten=self.hub.favoriten.schluessel()
        )
        return {"folgen": zeilen, "gesamt": gesamt, "weitere": weitere}

    async def serie_art_setzen(self, serie_id: str, art: str) -> dict[str, Any]:
        """``serie/art_setzen`` (Vertrag W, Nr. 38): setzt ``art`` von Hand und löscht den Grund ``art_geraten``."""
        if art not in ARTEN:
            raise TobiboxFehler("invalid_format")
        async with self.sperren(serie_id):
            serie, pfad = await self._frisch(serie_id)
            gruende = [g for g in serie.pruefen_gruende if g != "art_geraten"]
            geaendert = (serie.art, serie.art_quelle) != (art, "manuell") or gruende != serie.pruefen_gruende
            if geaendert:
                serie.art, serie.art_quelle = art, "manuell"
                self.hub.online.von_hand_gesetzt(serie_id, "art")  # Design 6.1: ein neuer Wert von Hand ersetzt die Marke „zurückgenommen“
                if "art_geraten" in serie.pruefen_gruende:
                    serie.pruefen_gruende = gruende
                    if not gruende:  # der Grund war der einzige: nichts mehr zu prüfen
                        serie.pruefen = False
                try:
                    await self._executor(schreibe_serie, pfad, serie)
                except OSError as err:
                    raise self._fehler_schreiben(err) from err
            info = await self._aktualisiere_cache(serie, pfad.name)
        if geaendert:
            self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return self.kurzform(info)

    async def serie_alter_setzen(self, serie_id: str, alter_hand: int | None) -> dict[str, Any]:
        """``serie/alter_setzen`` (Vertrag W, Nr. 66): setzt ``alter_hand`` (0 bis 18) oder löscht es (``None``)."""
        if alter_hand is not None and not gueltiges_alter(alter_hand):
            raise TobiboxFehler("invalid_format")
        async with self.sperren(serie_id):
            serie, pfad = await self._frisch(serie_id)
            geaendert = serie.alter_hand != alter_hand
            if geaendert:
                serie.alter_hand = alter_hand
                try:
                    await self._executor(schreibe_serie, pfad, serie)
                except OSError as err:
                    raise self._fehler_schreiben(err) from err
            info = await self._aktualisiere_cache(serie, pfad.name)
        if geaendert:
            self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})
            await self.hub.auswahl.neu_berechnen_sicher()  # ``alter_hand`` ändert die Altersregel der Auswahl (Design 4.3): sofort
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return self.kurzform(info)

    async def serie_auf_boxen_setzen(self, serie_id: str, auf_boxen: bool, nutzer: Nutzer | None = None) -> dict[str, Any]:
        """``serie/auf_boxen_setzen`` (Vertrag W, Nr. 67): setzt oder nimmt das Häkchen „Auf die Boxen“ (``auf_boxen``, ``auf_boxen_am``).

        Der Befehl ändert die **Auswahl**, nicht die Konfiguration (keine neue Revision der Liste). Mengenschutz für Nicht-Administratoren wie bei
        den Änderungen der Liste (derselbe Zähler, 2.4); idempotent: ein gesetztes Häkchen behält sein ``auf_boxen_am``."""
        if not isinstance(auf_boxen, bool):
            raise TobiboxFehler("invalid_format")
        # AW2-Annahme: der Mengenschutz bucht nur echte Änderungen (``liste_gebucht`` nach dem Schreiben), ein wiederholter gleicher Aufruf zählt nicht;
        # gesperrt wird schon vor dem Schreiben, wenn die Grenze erreicht ist
        await self._stelle_geprueft_sicher()
        self.finde(serie_id)  # nur für den Fehler ``serie_nicht_gefunden``
        self.hub.schutz.liste_pruefen(nutzer)
        async with self.sperren(serie_id):
            serie, pfad = await self._frisch(serie_id)
            geaendert = serie.auf_boxen != auf_boxen
            if geaendert:
                serie.auf_boxen = auf_boxen
                serie.auf_boxen_am = jetzt_iso() if auf_boxen else None
                try:
                    await self._executor(schreibe_serie, pfad, serie)
                except OSError as err:
                    raise self._fehler_schreiben(err) from err
            info = await self._aktualisiere_cache(serie, pfad.name)
        if geaendert:
            self.hub.schutz.liste_gebucht(nutzer)
            self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})
        await self.hub.auswahl.neu_berechnen_sicher()  # sofort: die Antwort trägt ``auswahl_grund`` des neuen Stands
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return self.kurzform(info)

    def finde(self, serie_id: str) -> SerieInfo:
        info = self.serien.get(serie_id)
        if info is None:
            raise TobiboxFehler("serie_nicht_gefunden")
        return info

    async def _frisch(self, serie_id: str) -> tuple[Serie, Path]:
        """Liest ``serie.json`` frisch von der Freigabe (der Ordner kommt aus dem Zwischenspeicher)."""
        await self._stelle_geprueft_sicher()
        await self._medien_erreichbar()
        info = self.finde(serie_id)
        pfad = self.pfad_serie(info.ordner)
        try:
            serie, vorhanden = await self._executor(lese_serie, pfad)
        except OSError as err:
            raise TobiboxFehler("medien_nicht_erreichbar") from err
        if serie is None:
            if not vorhanden and not await self._executor(pfad.is_dir):
                self.serien.pop(serie_id, None)
                raise TobiboxFehler("serie_nicht_gefunden")
            raise TobiboxFehler("medien_schreibfehler")
        if serie.id != serie_id:
            raise TobiboxFehler("serie_nicht_gefunden")
        serie.ordner = info.ordner
        return serie, pfad

    async def _aktualisiere_cache(self, serie: Serie, ordner: str, hinweise: list[dict[str, Any]] | None = None) -> SerieInfo:
        alt = self.serien.get(serie.id)
        (info,) = await self._baue_infos([(serie, ordner, hinweise if hinweise is not None else (alt.hinweise if alt else []))])
        self.serien[serie.id] = info
        return info

    async def serie_holen(self, serie_id: str, nutzer_id: str | None = None, ist_admin: bool = False) -> dict[str, Any]:
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        serie, pfad = await self._frisch(serie_id)
        info = await self._aktualisiere_cache(serie, pfad.name)
        aus = self.kurzform(info, nutzer_id=nutzer_id, online_vorschlaege=ist_admin)
        # ``dauer_s``, ``spuren_s`` und ``kapitel`` fehlen, solange unbekannt; ``hoerkopie`` fehlt, solange die Codecs unbekannt sind; ``hoerstelle`` nur,
        # wenn der Anfragende angefangen hat (Vertrag W, 14.2). Alles kommt zur Antwortzeit dazu (nicht in den Zwischenspeicher: der Hintergrundlauf
        # füllt die Werte nach, die Hörstelle ist je Benutzer, die Hörkopie wechselt ihren Zustand).
        medieninfo = self.hub.medieninfo
        hoerstellen = self.hub.hoerstellen.je_folge(nutzer_id, serie_id)
        folgen = []
        for objekt in info.folgen_objekte:
            f = dict(objekt)
            name = f["name"]
            dauer = medieninfo.dauer_s(serie_id, name)
            if dauer is not None:
                f["dauer_s"] = dauer
            spuren = medieninfo.spuren_s(serie_id, name)
            if spuren is not None:
                f["spuren_s"] = spuren
            kapitel = medieninfo.kapitel(serie_id, name)
            if kapitel is not None:
                f["kapitel"] = bereinige_kapitel(kapitel)  # Rohtitel im Store, bereinigt beim Ausgeben (AM22)
            kopie = self.hub.hoerkopie.folge_zustand(serie_id, name)
            if kopie is not None:
                f["hoerkopie"] = kopie
            boxkopie = self.hub.boxkopie.folge_zustand(serie_id, name)  # Schneller Start: ``fehlt``, solange nichts geprüft ist (Vertrag W, 14.2)
            if boxkopie is not None:
                f["boxkopie"] = boxkopie
            if name in hoerstellen:
                f["hoerstelle"] = hoerstellen[name]
            f["favorit"] = self.hub.favoriten.gesetzt(serie_id, name)  # Stern an dieser Folge (Fähigkeit ``favoriten``)
            f.update(self.hub.online.folge_online(serie_id, name))  # ``beschreibung``, ``beschreibung_gekuerzt``, ``alter_ab``, ``beschreibung_quelle``
            folgen.append(f)
        aus["folgen"] = folgen
        aus["zuordnungen"] = self.tobies_der_ganzen_serie(serie_id)
        if ist_admin:
            aus["online_vorschlaege_liste"] = self.hub.online.vorschlaege_liste(serie_id)  # nur Administratoren (Vertrag W, 3.2)
        return aus

    def _pruefe_stand(self, serie: Serie, stand: str | None) -> None:
        if stand is not None and stand != serie.stand:
            raise TobiboxFehler("stand_veraltet")

    # --- Schreiben: Serien --------------------------------------------------------------

    async def serie_anlegen(self, name: Any, typ: str = "normal") -> dict[str, Any]:
        if typ != "normal":  # gültig ist nur ``normal`` (Ohne Überraschung, 04.12.)
            raise TobiboxFehler("invalid_format")
        anzeige = name_pruefen(name, SERIE_NAME_MAX)
        await self._medien_erreichbar()
        await self._stelle_geprueft_sicher()
        roh_ordner, _ = dateiname_bereinigen(anzeige, mit_endung=False, fuer_serienordner=True)
        if not roh_ordner:
            raise TobiboxFehler("name_ungueltig")
        sid = neue_id12()
        async with self.sperren(sid):
            try:
                ordner = await self._executor(self._lege_ordner_an, roh_ordner)
                serie = Serie(id=sid, name=anzeige, typ=typ, angelegt_am=jetzt_iso(), ordner=ordner)
                await self._executor(schreibe_serie, self.pfad_serie(ordner), serie)
            except (OSError, NamenErschoepft) as err:
                raise self._fehler_schreiben(err) from err
            info = await self._aktualisiere_cache(serie, ordner, [])
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": [sid]})
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return self.kurzform(info)

    def _lege_ordner_an(self, wunsch: str) -> str:
        """Legt den Ordner an (``mkdir`` ist atomar); bei Namensgleichheit ` (2)`, ` (3)` … (Abschnitt 12)."""
        while True:
            belegt = {vergleichsschluessel(e.name) for e in os.scandir(self.pfade.medien)} | {ORDNER_EINGANG}
            name = eindeutiger_name(wunsch, belegt, mit_endung=False)
            try:
                (self.pfade.medien / name).mkdir()
                return name
            except FileExistsError:
                continue

    async def serie_umbenennen(self, serie_id: str, name: Any) -> dict[str, Any]:
        anzeige = name_pruefen(name, SERIE_NAME_MAX)
        async with self.sperren(serie_id):
            serie, pfad = await self._frisch(serie_id)
            if serie.name != anzeige or serie.pruefen:
                self.hub.online.von_hand_gesetzt(serie_id, "serie_name")
                serie.name = anzeige
                serie.pruefen = False
                serie.pruefen_gruende = []
                try:
                    await self._executor(schreibe_serie, pfad, serie)
                except OSError as err:
                    raise self._fehler_schreiben(err) from err
            info = await self._aktualisiere_cache(serie, pfad.name)
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return self.kurzform(info)

    async def folgen_ordnen(self, serie_id: str, folgen: list[str], stand: str | None) -> dict[str, Any]:
        async with self.sperren(serie_id):
            serie, pfad = await self._frisch(serie_id)
            self._pruefe_stand(serie, stand)
            if len(set(folgen)) != len(folgen) or set(folgen) != set(serie.folgen):
                raise TobiboxFehler("reihenfolge_ungueltig")
            if folgen != serie.folgen:
                serie.folgen = list(folgen)
                try:
                    await self._executor(schreibe_serie, pfad, serie)
                except OSError as err:
                    raise self._fehler_schreiben(err) from err
            info = await self._aktualisiere_cache(serie, pfad.name)
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return self.kurzform(info)

    async def folge_umbenennen(self, serie_id: str, folge: str, name: Any, stand: str | None) -> dict[str, Any]:
        anzeige = name_pruefen(name, FOLGE_ANZEIGE_MAX)
        async with self.sperren(serie_id):
            serie, pfad = await self._frisch(serie_id)
            self._pruefe_stand(serie, stand)
            if folge not in serie.folgen:
                raise TobiboxFehler("folge_nicht_gefunden")
            if serie.info(folge).get("anzeige") != anzeige or serie.info(folge).get("pruefen"):
                serie.setze_info(folge, anzeige=anzeige)
                serie.loesche_pruefen(folge)
                self.hub.online.von_hand_gesetzt(serie_id, "folge_titel", folge)
                try:
                    await self._executor(schreibe_serie, pfad, serie)
                except OSError as err:
                    raise self._fehler_schreiben(err) from err
            info = await self._aktualisiere_cache(serie, pfad.name)
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})
        objekt = next(o for o in info.folgen_objekte if o["name"] == folge)
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return {"serie": self.kurzform(info), "folge": objekt}

    async def bestaetigen(self, serie_id: str, folgen: list[str] | None) -> dict[str, Any]:
        async with self.sperren(serie_id):
            serie, pfad = await self._frisch(serie_id)
            geaendert = False
            if folgen is not None:
                for n in folgen:
                    if n not in serie.folgen:
                        raise TobiboxFehler("folge_nicht_gefunden")
                ziel = list(folgen)
            else:
                ziel = list(serie.folgen)
                if serie.pruefen:
                    serie.pruefen = False
                    serie.pruefen_gruende = []
                    geaendert = True
            for n in ziel:
                if serie.info(n).get("pruefen"):
                    serie.loesche_pruefen(n)
                    geaendert = True
            if geaendert:
                try:
                    await self._executor(schreibe_serie, pfad, serie)
                except OSError as err:
                    raise self._fehler_schreiben(err) from err
            info = await self._aktualisiere_cache(serie, pfad.name)
        self.hub.online.bestaetigt(serie_id, folgen)  # Design 6.2: bestätigt = von Hand, die Schnappschüsse fallen weg
        self.hub.eingang.pruefen_zuruecksetzen(serie_id, folgen)  # auch im Protokoll des Eingangs (Vertrag W, Nr. 28, Rest aus A-1c)
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return self.kurzform(info)

    # --- Löschen (Papierkorb) -----------------------------------------------------------------

    def _index_pruefsummen(self, praefix: str) -> list[str]:
        return self.hub.eingang.index_entferne_praefix(praefix)

    async def folge_loeschen(
        self, serie_id: str, folge: str, tobies_bestaetigt: bool, stand: str | None, nutzer: Nutzer | None = None
    ) -> dict[str, Any]:
        self.hub.schutz.papierkorb_pruefen(nutzer)
        async with self.sperren(serie_id):
            serie, pfad = await self._frisch(serie_id)
            self._pruefe_stand(serie, stand)
            if folge not in serie.folgen:
                raise TobiboxFehler("folge_nicht_gefunden")
            tobies = self.tobies_der_folge(serie_id, folge)
            if tobies and not tobies_bestaetigt:
                raise TobiboxFehler("tobies_betroffen")
            quelle = pfad / folge
            if not await self._executor(os.path.lexists, quelle):
                raise TobiboxFehler("folge_nicht_gefunden")
            summen = self._index_pruefsummen(f"{pfad.name}/{folge}")
            try:
                meta = await self._executor(
                    lambda: papierkorb_anlegen(
                        self.pfade.papierkorb,
                        quelle,
                        typ="folge",
                        grund="manuell",
                        serie_id=serie.id,
                        serie_name=serie.name,
                        serie_ordner=pfad.name,
                        folge_info=copy.deepcopy(serie.folgen_info.get(folge)),
                        pruefsummen=summen,
                        geloescht_von=nutzer.geloescht_von if nutzer else None,
                    )
                )
            except OSError as err:
                self.hub.eingang.index_wiederherstellen(summen, f"{pfad.name}/{folge}")
                raise self._fehler_schreiben(err) from err
            serie.folgen = [n for n in serie.folgen if n != folge]
            serie.folgen_info.pop(folge, None)
            self.hub.auswahl.sicher_entfernt(serie_id, folge)  # Löschen durch HA selbst (Design 4.3)
            self._pruefergebnisse.pop((pfad.name, folge), None)
            self.hub.boxkopie.folge_weg(serie_id, folge, pfad.name)  # zuerst aus ``kopien``, ``.box/<folge>/`` 10 s nach dem Veröffentlichen löschen (E8, P29)
            self.hub.medieninfo.loesche_folge(serie_id, folge)  # Dauer der gelöschten Folge (eine neue Datei gleichen Namens wird neu gemessen)
            self.hub.online.loesche_folge(serie_id, folge)  # Store ``tobibox.online`` (Design 7.3)
            try:
                await self._executor(schreibe_serie, pfad, serie)
            except OSError as err:
                raise self._fehler_schreiben(err) from err
            await self._aktualisiere_cache(serie, pfad.name)
        eintrag = eintrag_fuer_seite(meta)
        self.hub.schutz.papierkorb_gebucht(nutzer, eintrag, tobies)
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})
        self.hub.emit("medien", "papierkorb_geaendert", {})
        return {"eintrag": eintrag, "betroffene_tobies": tobies}

    async def serie_loeschen(
        self, serie_id: str, tobies_bestaetigt: bool, stand: str | None, nutzer: Nutzer | None = None
    ) -> dict[str, Any]:
        self.hub.schutz.papierkorb_pruefen(nutzer)
        async with self.sperren(serie_id):
            serie, pfad = await self._frisch(serie_id)
            self._pruefe_stand(serie, stand)
            tobies = self.tobies_der_serie(serie_id)
            if self.tobies_mit_wirkung(serie) and not tobies_bestaetigt:
                raise TobiboxFehler("tobies_betroffen")
            summen = self._index_pruefsummen(f"{pfad.name}/")
            try:
                meta = await self._executor(
                    lambda: papierkorb_anlegen(
                        self.pfade.papierkorb,
                        pfad,
                        typ="serie",
                        grund="manuell",
                        serie_id=serie.id,
                        serie_name=serie.name,
                        serie_ordner=pfad.name,
                        serie_json=serie.to_json(),
                        pruefsummen=summen,
                        geloescht_von=nutzer.geloescht_von if nutzer else None,
                    )
                )
            except OSError as err:
                self.hub.eingang.index_wiederherstellen(summen, f"{pfad.name}/")
                raise self._fehler_schreiben(err) from err
            self.serien.pop(serie_id, None)
            self.hub.auswahl.sicher_entfernt(serie_id)  # Löschen durch HA selbst: aus der Auswahl sofort, ohne zwei Prüfungen (Design 4.3)
            self.hub.boxkopie.serie_weg(serie_id)  # Schlange und Store; ``.box/`` wandert mit der Serie in den Papierkorb (data-model 9)
            self.hub.medieninfo.loesche_serie_folgen(serie_id)
            self.hub.online.loesche_serie(serie_id)
            for k in [k for k in self._pruefergebnisse if k[0] == pfad.name]:
                self._pruefergebnisse.pop(k, None)
        eintrag = eintrag_fuer_seite(meta)
        self.hub.schutz.papierkorb_gebucht(nutzer, eintrag, tobies)
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie_id]})
        self.hub.emit("medien", "papierkorb_geaendert", {})
        return {
            "eintrag": eintrag,
            "betroffene_tobies": tobies,
        }

    # --- Verschieben und Zusammenführen (Entscheidung M) ---------------------------------------

    def _brauche_konfig_bereit(self, tobies: list[dict[str, Any]]) -> None:
        if tobies and self.hub.store.zustand != "ok":
            raise TobiboxFehler("konfig_nicht_bereit")

    async def folge_verschieben(
        self, serie_id: str, folge: str, ziel_serie_id: str, tobies_bestaetigt: bool, stand: str | None, nutzer: Nutzer | None = None
    ) -> dict[str, Any]:
        if ziel_serie_id == serie_id:
            raise TobiboxFehler("ziel_ungueltig")
        await self._stelle_geprueft_sicher()
        self.finde(serie_id)
        self.finde(ziel_serie_id)  # nur für den Fehler ``serie_nicht_gefunden``
        async with self.hub.auswahl.angehalten(), self.hub.eingang.sperre, self.sperren(serie_id, ziel_serie_id):  # die Auswahl rechnet erst, wenn alles umgezogen ist
            quelle_serie, quelle_pfad = await self._frisch(serie_id)
            ziel_serie, ziel_pfad = await self._frisch(ziel_serie_id)
            self._pruefe_stand(quelle_serie, stand)
            if folge not in quelle_serie.folgen:
                raise TobiboxFehler("folge_nicht_gefunden")
            tobies = self.tobies_der_folge(serie_id, folge)
            if tobies and not tobies_bestaetigt:
                raise TobiboxFehler("tobies_betroffen")
            self._brauche_konfig_bereit(tobies)
            quelle = quelle_pfad / folge
            if not await self._executor(os.path.lexists, quelle):
                raise TobiboxFehler("folge_nicht_gefunden")
            try:
                neuer_name = await self._executor(self._verschiebe_folge, quelle_pfad, ziel_pfad, quelle_serie, ziel_serie, folge)
            except (OSError, NamenErschoepft) as err:
                raise self._fehler_schreiben(err) from err
            # Die Datei ist bewegt: Hördaten und Sterne ziehen sofort mit (Vertrag W, 15.2), auch wenn ``serie.json`` danach nicht zu schreiben ist
            await self.hub.gehoert.schreibe_um({(serie_id, folge): (ziel_serie_id, neuer_name)})
            self.hub.favoriten.schreibe_um({(serie_id, folge): (ziel_serie_id, neuer_name)})
            self.hub.eingang.index_entferne_praefix(f"{quelle_pfad.name}/{folge}")
            info_alt = copy.deepcopy(quelle_serie.folgen_info.get(folge, {}))
            info_alt.pop("pruefen", None)
            info_alt.pop("pruefen_gruende", None)
            # Ziel zuerst schreiben, dann die Quelle (Vertrag W, Nr. 26: bricht es ab, findet die nächste Prüfung die Folge)
            pos = einfuege_index(ziel_serie.folgen, ziel_serie.folgen_info, info_alt.get("nummer"))
            ziel_serie.folgen.insert(pos, neuer_name)
            if info_alt:
                ziel_serie.folgen_info[neuer_name] = info_alt
            quelle_serie.folgen = [n for n in quelle_serie.folgen if n != folge]
            quelle_serie.folgen_info.pop(folge, None)
            self.hub.auswahl.sicher_entfernt(serie_id, folge)  # Verschieben: sicherer Grund (Design 4.3)
            try:
                await self._executor(schreibe_serie, ziel_pfad, ziel_serie)
                await self._executor(schreibe_serie, quelle_pfad, quelle_serie)
            except OSError as err:
                raise self._fehler_schreiben(err) from err
            for sp in ((quelle_pfad.name, folge), (ziel_pfad.name, neuer_name)):
                self._pruefergebnisse.pop(sp, None)
            self.hub.boxkopie.folge_weg(serie_id, folge, quelle_pfad.name)  # eine Kopie wird nie mitbewegt (E8): sie fällt in der Quelle weg, im Ziel entsteht eine neue
            self.hub.medieninfo.uebertrage_folge(serie_id, folge, ziel_serie_id, neuer_name)  # die Dauer wandert mit
            self.hub.online.folge_umbenannt(serie_id, folge, ziel_serie_id, neuer_name)
            konfig = None
            veroeffentlicht = None
            if tobies:
                uids = {t["uid"] for t in tobies}

                def schreibe_um(k: dict[str, Any]) -> None:
                    for uid in uids:
                        z = k["zuordnungen"].get(uid, {}).get("ziel")
                        if z and z["typ"] == "folge" and z.get("serie") == serie_id and z.get("folge") == folge:
                            z["serie"] = ziel_serie_id
                            z["folge"] = neuer_name

                erg = await self.hub.aendere_konfig(schreibe_um)
                konfig, veroeffentlicht = erg["konfig"], erg["veroeffentlicht"]
            qinfo = await self._aktualisiere_cache(quelle_serie, quelle_pfad.name)
            zinfo = await self._aktualisiere_cache(ziel_serie, ziel_pfad.name)
        self.hub.boxkopie.anstossen(ziel_serie_id, [neuer_name])  # die Platte gilt (P44), sonst wird im Ziel gebaut
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": sorted({serie_id, ziel_serie_id})})
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return {
            "quelle": self.kurzform(qinfo),
            "ziel": self.kurzform(zinfo),
            "folge": neuer_name,
            "betroffene_tobies": tobies,
            "konfig": konfig,
            "veroeffentlicht": veroeffentlicht,
        }

    def _verschiebe_folge(self, quelle_pfad: Path, ziel_pfad: Path, quelle_serie: Serie, ziel_serie: Serie, folge: str) -> str:
        """Verschiebt eine Folge in den Zielordner und gibt ihren (eventuell mit Suffix versehenen) Namen zurück."""
        ist_ordner = (quelle_pfad / folge).is_dir()
        belegt = {vergleichsschluessel(e.name) for e in os.scandir(ziel_pfad)} | {
            vergleichsschluessel(n) for n in ziel_serie.folgen
        }
        name = eindeutiger_name(folge, belegt, mit_endung=not ist_ordner)
        dateien.verschiebe_ohne_ueberschreiben(quelle_pfad / folge, ziel_pfad / name)
        return name

    async def serien_zusammenfuehren(
        self,
        quelle_id: str,
        ziel_id: str,
        tobies_bestaetigt: bool,
        stand_quelle: str | None,
        stand_ziel: str | None,
        nutzer: Nutzer | None = None,
    ) -> dict[str, Any]:
        if quelle_id == ziel_id:
            raise TobiboxFehler("ziel_ungueltig")
        await self._stelle_geprueft_sicher()
        qinfo0 = self.finde(quelle_id)
        zinfo0 = self.finde(ziel_id)
        if not qinfo0.serie.wie_normal or not zinfo0.serie.wie_normal:
            raise TobiboxFehler("ziel_ungueltig")
        async with self.hub.auswahl.angehalten(), self.hub.eingang.sperre, self.sperren(quelle_id, ziel_id):  # die Auswahl rechnet erst, wenn alles umgezogen ist
            quelle, quelle_pfad = await self._frisch(quelle_id)
            ziel, ziel_pfad = await self._frisch(ziel_id)
            self._pruefe_stand(quelle, stand_quelle)
            self._pruefe_stand(ziel, stand_ziel)
            tobies = self.tobies_der_serie(quelle_id)
            if self.tobies_mit_wirkung(quelle) and not tobies_bestaetigt:
                raise TobiboxFehler("tobies_betroffen")
            self._brauche_konfig_bereit(tobies)
            umbenannt: list[dict[str, str]] = []
            neue_namen: dict[str, str] = {}
            verschoben = 0
            fehler: BaseException | None = None
            if ziel.alter_hand is None and quelle.alter_hand is not None:
                ziel.alter_hand = quelle.alter_hand  # Alter von Hand: das Ziel übernimmt das der Quelle, hat es eins, bleibt seins (Design 3.3)
            if quelle.auf_boxen or ziel.auf_boxen:
                # Auswahl je Box (Design 4.6): hat Quelle oder Ziel ein Häkchen, hat es das Ziel, mit dem älteren ``auf_boxen_am``
                zeiten = [t for t in ((quelle.auf_boxen_am if quelle.auf_boxen else None), (ziel.auf_boxen_am if ziel.auf_boxen else None)) if parse_iso(t)]
                ziel.auf_boxen = True
                ziel.auf_boxen_am = min(zeiten, key=lambda t: parse_iso(t)) if zeiten else None
            for folge in list(quelle.folgen):
                try:
                    if not await self._executor(os.path.lexists, quelle_pfad / folge):
                        continue
                    neuer = await self._executor(self._verschiebe_folge, quelle_pfad, ziel_pfad, quelle, ziel, folge)
                except (OSError, NamenErschoepft) as err:
                    fehler = err
                    break
                info = copy.deepcopy(quelle.folgen_info.get(folge, {}))
                pos = einfuege_index(ziel.folgen, ziel.folgen_info, info.get("nummer"))
                ziel.folgen.insert(pos, neuer)
                if info:
                    ziel.folgen_info[neuer] = info
                self.hub.eingang.index_entferne_praefix(f"{quelle_pfad.name}/{folge}")
                self.hub.boxkopie.folge_weg(quelle_id, folge, quelle_pfad.name)  # eine Kopie wird nie mitbewegt (E8)
                self.hub.medieninfo.uebertrage_folge(quelle_id, folge, ziel_id, neuer)  # die Dauer wandert mit
                self.hub.online.folge_umbenannt(quelle_id, folge, ziel_id, neuer)
                neue_namen[folge] = neuer
                quelle.folgen = [n for n in quelle.folgen if n != folge]
                quelle.folgen_info.pop(folge, None)
                verschoben += 1
                if neuer != folge:
                    umbenannt.append({"von": folge, "nach": neuer})
            # Die Dateien sind bewegt: Hördaten und Sterne der Folgen ziehen sofort mit, auch wenn ``serie.json`` danach nicht zu schreiben ist
            umschreiben = {(quelle_id, alt): (ziel_id, neu) for alt, neu in neue_namen.items()}
            await self.hub.gehoert.schreibe_um(umschreiben)
            self.hub.favoriten.schreibe_um(umschreiben)
            try:
                await self._executor(schreibe_serie, ziel_pfad, ziel)
                await self._executor(schreibe_serie, quelle_pfad, quelle)
            except OSError as err:
                raise self._fehler_schreiben(err) from err
            if fehler is not None:
                await self._aktualisiere_cache(ziel, ziel_pfad.name)
                await self._aktualisiere_cache(quelle, quelle_pfad.name)
                self.hub.emit("medien", "serien_geaendert", {"serie_ids": sorted({quelle_id, ziel_id})})
                raise self._fehler_schreiben(fehler) from fehler
            cover_kopiert = False
            try:  # hat das Ziel kein Cover, bekommt es eine Kopie von dem der Quelle (die Quelle behält ihres im Papierkorb; G11)
                cover_kopiert = await self._executor(uebernimm_cover, quelle_pfad, ziel_pfad)
            except OSError as err:
                _LOGGER.warning("Cover beim Zusammenführen nicht übernommen: %s", err)
            await self.hub.boxkopie.serie_box_entfernen(quelle_pfad, quelle_id)  # die Quelle geht gleich in den Papierkorb: ihre Box-Kopien vorher bereinigen (data-model 5a)
            try:
                meta = await self._executor(
                    lambda: papierkorb_anlegen(
                        self.pfade.papierkorb,
                        quelle_pfad,
                        typ="serie",
                        grund="zusammengefuehrt",
                        serie_id=quelle.id,
                        serie_name=quelle.name,
                        serie_ordner=quelle_pfad.name,
                        serie_json=quelle.to_json(),
                        pruefsummen=self.hub.eingang.index_entferne_praefix(f"{quelle_pfad.name}/"),
                        geloescht_von=nutzer.geloescht_von if nutzer else None,
                    )
                )
            except OSError as err:
                raise self._fehler_schreiben(err) from err
            self.serien.pop(quelle_id, None)
            self.hub.auswahl.sicher_entfernt(quelle_id)  # Zusammenführen: sicherer Grund (Design 4.3)
            self.hub.medieninfo.loesche_serie_folgen(quelle_id)
            self.hub.online.serie_zusammengefuehrt(quelle_id, ziel_id, cover_kopiert)  # ``hand``/``zurueckgenommen`` des Covers ziehen mit, der Rest der Quelle fällt weg
            self.hub.favoriten.schreibe_um({}, (quelle_id, ziel_id))  # der Stern an der Serie selbst: erst, wenn die Quelle im Papierkorb liegt
            for k in [k for k in self._pruefergebnisse if k[0] == quelle_pfad.name]:
                self._pruefergebnisse.pop(k, None)
            konfig = None
            veroeffentlicht = None
            if tobies:
                uids = {t["uid"] for t in tobies}

                def schreibe_um(k: dict[str, Any]) -> None:
                    for uid in uids:
                        z = k["zuordnungen"].get(uid, {}).get("ziel")
                        if z and z.get("serie") == quelle_id and z["typ"] in ("serie", "folge"):
                            z["serie"] = ziel_id
                            if z["typ"] == "folge":
                                z["folge"] = neue_namen.get(z["folge"], z["folge"])

                erg = await self.hub.aendere_konfig(schreibe_um)
                konfig, veroeffentlicht = erg["konfig"], erg["veroeffentlicht"]
            zinfo = await self._aktualisiere_cache(ziel, ziel_pfad.name)
            self.hub.cover.nach_zusammenfuehren(quelle_id, ziel_id, cover_kopiert)
        eintrag = eintrag_fuer_seite(meta)
        self.hub.schutz.papierkorb_gebucht(nutzer, eintrag, tobies)
        self.hub.boxkopie.anstossen(ziel_id, list(neue_namen.values()))  # die zusammengeführten Folgen: Platte gilt, sonst bauen
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": sorted({quelle_id, ziel_id})})
        self.hub.emit("medien", "papierkorb_geaendert", {})
        await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
        return {
            "ziel": self.kurzform(zinfo),
            "verschoben": verschoben,
            "umbenannt": umbenannt,
            "betroffene_tobies": tobies,
            "eintrag": eintrag,
            "konfig": konfig,
            "veroeffentlicht": veroeffentlicht,
        }

    # --- Papierkorb (Vertrag W, 3.3) ---------------------------------------------------------------

    async def papierkorb_liste(self, limit: int, offset: int) -> dict[str, Any]:
        await self._medien_erreichbar()
        await self._executor(raeume_arbeitsnamen, self.pfade.papierkorb, self._zurueck_laufend)
        alle = await self._executor(lese_papierkorb, self.pfade.papierkorb)
        return {
            "eintraege": [eintrag_fuer_seite(m) for m in alle[offset : offset + limit]],
            "gesamt": len(alle),
            "gesamt_bytes": sum(int(m.get("groesse_bytes", 0)) for m in alle),
        }

    async def _meta(self, eintrag_id: str) -> dict[str, Any]:
        if not RE_ID12.match(eintrag_id):
            raise TobiboxFehler("eintrag_nicht_gefunden")
        alle = await self._executor(lese_papierkorb, self.pfade.papierkorb)
        for m in alle:
            if m["id"] == eintrag_id:
                return m
        raise TobiboxFehler("eintrag_nicht_gefunden")

    async def _raeume_eintrag_weg(self, eintrag_pfad: Path) -> Path:
        """Benennt den Eintrag in einem Schritt in seinen Arbeitsnamen um und gibt dessen Pfad zurück.

        Danach sieht ``lese_papierkorb`` den Eintrag nicht mehr, auch nicht halb. Das Umbenennen innerhalb desselben
        Ordners ist atomar: Der Eintrag ist entweder ganz unter ``<id>`` oder ganz unter ``.zurueck-<id>``."""
        arbeit = eintrag_pfad.with_name(ARBEIT_PRAEFIX + eintrag_pfad.name)
        self._zurueck_laufend.add(arbeit.name)
        try:
            await self._executor(os.rename, eintrag_pfad, arbeit)
        except FileNotFoundError as err:  # ein gleichzeitiger Aufruf war schneller
            self._zurueck_laufend.discard(arbeit.name)
            raise TobiboxFehler("eintrag_nicht_gefunden") from err
        except OSError as err:
            self._zurueck_laufend.discard(arbeit.name)
            raise self._fehler_schreiben(err) from err
        return arbeit

    async def _fertig_zurueckgeholt(self, arbeit: Path) -> None:
        self._zurueck_laufend.discard(arbeit.name)

    async def _eintrag_zurueckstellen(self, arbeit: Path, eintrag_pfad: Path) -> None:
        """Rückweg bei einem Fehler vor dem Löschen: Der Eintrag bekommt seinen Namen zurück (bleibt ganz im Papierkorb).

        Gelingt auch das nicht, bleibt der Arbeitsname liegen; ``raeume_arbeitsnamen`` ordnet ihn später ein."""
        try:
            await self._executor(os.rename, arbeit, eintrag_pfad)
        except OSError as err:
            _LOGGER.error("papierkorb: %s nicht zurückbenannt: %s", arbeit.name, err)
        finally:
            self._zurueck_laufend.discard(arbeit.name)

    async def papierkorb_wiederherstellen(self, eintrag_id: str, serie_id: str | None) -> dict[str, Any]:
        """Stellt einen Eintrag wieder her (Vertrag W, Nr. 11).

        Reihenfolge, damit ein gleichzeitiges ``papierkorb/list`` nie einen halben Eintrag sieht (AC6): Erst alle
        Prüfungen, die ablehnen können, dann ``_papierkorb/<id>/`` -> ``_papierkorb/.zurueck-<id>/`` (ein atomarer
        Schritt), dann Inhalt zurücklegen, zuletzt den Arbeitsordner löschen. Scheitert etwas vor dem Löschen, wird der
        Arbeitsname zurückbenannt (und eine schon verschobene Folge zurückgelegt): nichts geht verloren. Bricht HA
        mitten drin ab, bleibt höchstens ein Arbeitsordner liegen, den ``raeume_arbeitsnamen`` aufräumt (siehe dort)."""
        await self._medien_erreichbar()
        meta = await self._meta(eintrag_id)
        typ = meta.get("typ")
        eintrag_pfad = self.pfade.papierkorb / eintrag_id
        if typ == "eingang":
            async with self.hub.eingang.sperre:
                arbeit = await self._raeume_eintrag_weg(eintrag_pfad)
                inhalt = arbeit / "inhalt" / str(meta.get("name"))
                try:
                    await self._executor(self._stelle_in_eingang_wieder_her, inhalt, arbeit)
                except (OSError, NamenErschoepft) as err:
                    await self._eintrag_zurueckstellen(arbeit, eintrag_pfad)
                    raise self._fehler_schreiben(err) from err
                await self._fertig_zurueckgeholt(arbeit)
            self.hub.emit("eingang", "geaendert", {})
            self.hub.emit("medien", "papierkorb_geaendert", {})
            return {"serie": None, "folge": None}
        if typ == "folge":
            ziel_id = serie_id or meta.get("serie_id")
            await self._stelle_geprueft_sicher()
            if not ziel_id or ziel_id not in self.serien:
                raise TobiboxFehler("serie_nicht_gefunden")
            async with self.sperren(ziel_id):
                serie, pfad = await self._frisch(ziel_id)
                name = str(meta.get("name"))
                belegt = {vergleichsschluessel(e.name) for e in await self._executor(lambda: list(os.scandir(pfad)))}
                belegt |= {vergleichsschluessel(n) for n in serie.folgen}
                if vergleichsschluessel(name) in belegt:
                    raise TobiboxFehler("datei_existiert")
                arbeit = await self._raeume_eintrag_weg(eintrag_pfad)
                inhalt = arbeit / "inhalt" / name
                try:
                    await self._executor(dateien.verschiebe_ohne_ueberschreiben, inhalt, pfad / name)
                except dateien.ZielExistiert as err:
                    await self._eintrag_zurueckstellen(arbeit, eintrag_pfad)
                    raise TobiboxFehler("datei_existiert") from err
                except OSError as err:
                    await self._eintrag_zurueckstellen(arbeit, eintrag_pfad)
                    raise self._fehler_schreiben(err) from err
                serie.folgen.append(name)  # hinten, die alte Position wird nicht gemerkt
                if isinstance(meta.get("folge_info"), dict):
                    serie.folgen_info[name] = _bereinige_info(meta["folge_info"])
                try:
                    await self._executor(schreibe_serie, pfad, serie)
                except OSError as err:
                    # serie.json nicht geschrieben: Folge zurück in den Eintrag, Eintrag zurück in den Papierkorb
                    serie.folgen.remove(name)
                    serie.folgen_info.pop(name, None)
                    try:
                        await self._executor(dateien.verschiebe_ohne_ueberschreiben, pfad / name, inhalt)
                    except OSError as err2:
                        _LOGGER.error("papierkorb: %s nicht zurückgelegt: %s", name, err2)
                    await self._eintrag_zurueckstellen(arbeit, eintrag_pfad)
                    raise self._fehler_schreiben(err) from err
                await self._executor(shutil.rmtree, arbeit, True)  # Reste (meta.json) räumt sonst raeume_arbeitsnamen auf
                await self._fertig_zurueckgeholt(arbeit)
                self.hub.eingang.index_wiederherstellen(meta.get("index_pruefsummen") or [], f"{pfad.name}/{name}")
                info = await self._aktualisiere_cache(serie, pfad.name)
            self.hub.dauer.anstossen([ziel_id])  # die Dauer der zurückgeholten Folge fehlt (Hintergrund)
            self.hub.boxkopie.anstossen(ziel_id, [name])  # nur das Original kam zurück: die Platte gilt (P44), sonst Bau anstoßen
            self.hub.emit("medien", "serien_geaendert", {"serie_ids": [ziel_id]})
            self.hub.emit("medien", "papierkorb_geaendert", {})
            await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
            return {"serie": self.kurzform(info), "folge": name}
        if typ == "serie":
            sid = meta.get("serie_id")
            await self._stelle_geprueft_sicher()
            if sid in self.serien:
                raise TobiboxFehler("serie_existiert")
            wunsch = str(meta.get("serie_ordner") or meta.get("name"))
            async with self.sperren(str(sid)):
                arbeit = await self._raeume_eintrag_weg(eintrag_pfad)
                inhalt = arbeit / "inhalt" / str(meta.get("name"))
                try:
                    ordner = await self._executor(self._stelle_serie_wieder_her, inhalt, wunsch)
                except (OSError, NamenErschoepft) as err:
                    await self._eintrag_zurueckstellen(arbeit, eintrag_pfad)
                    raise self._fehler_schreiben(err) from err
                pfad = self.pfad_serie(ordner)
                serie, _ = await self._executor(lese_serie, pfad)
                if serie is None:
                    # Ordner liegt schon im Medienordner; die nächste Prüfung nimmt ihn auf, der Arbeitsrest wird gelöscht
                    await self._fertig_zurueckgeholt(arbeit)
                    raise TobiboxFehler("medien_schreibfehler")
                serie.ordner = ordner
                await self._executor(shutil.rmtree, arbeit, True)
                await self._fertig_zurueckgeholt(arbeit)
                self.hub.eingang.index_wiederherstellen(meta.get("index_pruefsummen") or [], f"{ordner}/")
                info = await self._aktualisiere_cache(serie, ordner, [])
            self.hub.dauer.anstossen([serie.id])  # die Dauern der zurückgeholten Serie fehlen (Hintergrund)
            self.hub.boxkopie.anstossen(serie.id)  # ``.box/`` kam mit der Serie zurück: die Platte gilt (P44, „wiedergefunden“)
            self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie.id]})
            self.hub.emit("medien", "papierkorb_geaendert", {})
            await self.hub.gehoert.zwischenspeicher()  # für ``zuletzt_gehoert_am`` in der Kurzform
            return {"serie": self.kurzform(info), "folge": None}
        raise TobiboxFehler("eintrag_nicht_gefunden")

    async def papierkorb_letzte_stunde_zurueck(self) -> dict[str, Any]:
        """Holt alles zurück, was in der letzten Stunde in den Papierkorb kam (Vertrag W, Nr. 46).

        Neueste zuerst: Wurde erst eine Folge und dann ihre Serie gelöscht, kommt die Serie vor der Folge zurück.
        Was sich nicht zurückholen lässt, steht mit seinem Code in ``uebersprungen``; der Rest wird trotzdem geholt."""
        await self._medien_erreichbar()
        alle = await self._executor(lese_papierkorb, self.pfade.papierkorb)
        grenze = jetzt() - timedelta(hours=1)
        wiederhergestellt = 0
        uebersprungen: list[dict[str, str]] = []
        for meta in alle:  # neueste zuerst
            am = parse_iso(meta.get("geloescht_am"))
            if am is None or am < grenze:
                continue
            try:
                await self.papierkorb_wiederherstellen(meta["id"], None)
            except TobiboxFehler as err:
                if err.code in ("medien_nicht_erreichbar", "medien_schreibfehler"):
                    raise
                uebersprungen.append({"eintrag_id": meta["id"], "code": err.code})
            else:
                wiederhergestellt += 1
        return {"wiederhergestellt": wiederhergestellt, "uebersprungen": uebersprungen}

    def _stelle_in_eingang_wieder_her(self, inhalt: Path, eintrag_pfad: Path) -> None:
        self.pfade.eingang.mkdir(parents=True, exist_ok=True)
        belegt = {vergleichsschluessel(e.name) for e in os.scandir(self.pfade.eingang)}
        name = eindeutiger_name(inhalt.name, belegt, mit_endung=not inhalt.is_dir())
        dateien.verschiebe_ohne_ueberschreiben(inhalt, self.pfade.eingang / name)
        shutil.rmtree(eintrag_pfad, ignore_errors=True)

    def _stelle_serie_wieder_her(self, inhalt: Path, wunsch: str) -> str:
        belegt = {vergleichsschluessel(e.name) for e in os.scandir(self.pfade.medien)} | {ORDNER_EINGANG}
        name = eindeutiger_name(wunsch, belegt, mit_endung=False)
        dateien.verschiebe_ohne_ueberschreiben(inhalt, self.pfade.medien / name)
        return name

    async def papierkorb_leeren(self, eintrag_ids: list[str] | None) -> dict[str, Any]:
        await self._medien_erreichbar()
        alle = await self._executor(lese_papierkorb, self.pfade.papierkorb)
        if eintrag_ids is not None:
            auswahl = [m for m in alle if m["id"] in set(eintrag_ids)]
        else:
            auswahl = alle
        geloescht = 0
        frei = 0
        try:
            for m in auswahl:
                frei += int(m.get("groesse_bytes", 0))
                await self._executor(shutil.rmtree, self.pfade.papierkorb / m["id"])
                geloescht += 1
            if eintrag_ids is None:  # auch unvollständige Reste mitnehmen
                await self._executor(self._raeume_papierkorb_reste)
        except OSError as err:
            _LOGGER.error("Papierkorb leeren fehlgeschlagen: %s", err)
            raise TobiboxFehler("medien_schreibfehler", geloescht=geloescht) from err
        finally:
            if geloescht:
                self.hub.emit("medien", "papierkorb_geaendert", {})
        return {"geloescht": geloescht, "freigegeben_bytes": frei}

    async def papierkorb_aufbewahrung(self) -> dict[str, int]:
        """Tageslauf (Vertrag W, Nr. 12 „Automatik“, BB1): löscht Einträge endgültig, deren ``geloescht_am`` mehr als
        ``PAPIERKORB_TAGE`` Tage zurückliegt. Gelöscht wird wie bei ``papierkorb_leeren`` (``shutil.rmtree`` im Executor;
        ``index_pruefsummen`` stehen in der ``meta.json`` des Eintrags und gehen mit ihm).

        Einträge ohne lesbares ``geloescht_am`` und unvollständige (``lese_papierkorb`` liefert sie nicht) bleiben.
        Ist die Freigabe nicht erreichbar, wirft ``_medien_erreichbar`` ``medien_nicht_erreichbar``: der Lauf fällt aus.
        Das Ereignis ``papierkorb_geaendert`` kommt nur, wenn etwas gelöscht wurde. Gibt ``geloescht`` und ``freigegeben_bytes`` zurück."""
        await self._medien_erreichbar()
        grenze = jetzt() - timedelta(days=PAPIERKORB_TAGE)
        alle = await self._executor(lese_papierkorb, self.pfade.papierkorb)
        geloescht = 0
        frei = 0
        try:
            for m in alle:
                am = parse_iso(m.get("geloescht_am"))
                if am is None or am >= grenze:
                    continue
                try:
                    await self._executor(shutil.rmtree, self.pfade.papierkorb / m["id"])
                except FileNotFoundError:
                    continue  # gerade zurückgeholt oder geleert: nichts mehr zu tun
                geloescht += 1
                try:
                    frei += int(m.get("groesse_bytes", 0))
                except (TypeError, ValueError):
                    pass
        except OSError as err:
            _LOGGER.error("Papierkorb: automatisches Löschen abgebrochen: %s", err)
        finally:
            if geloescht:
                _LOGGER.info(
                    "Papierkorb: %d Einträge nach mehr als %d Tagen endgültig gelöscht (%d Bytes)", geloescht, PAPIERKORB_TAGE, frei
                )
                self.hub.emit("medien", "papierkorb_geaendert", {})
        return {"geloescht": geloescht, "freigegeben_bytes": frei}

    def _raeume_papierkorb_reste(self) -> None:
        for e in os.scandir(self.pfade.papierkorb):
            if e.is_dir() and RE_ID12.match(e.name):
                pfad = Path(e.path)
                if not (pfad / "meta.json").exists() or not (pfad / "inhalt").is_dir():
                    shutil.rmtree(pfad, ignore_errors=True)

