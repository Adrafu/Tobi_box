"""Eingang: Einsortieren nach Metadaten (Entscheidung M; Vertrag W, Abschnitt 11 und 5.9).

Tobias legt Ordner oder Dateien in ``tobibox/eingang/``. Ein Durchlauf liest die Tags mit ``ffprobe``
(gehärtet, ``ffprobe.py``), gruppiert zu Alben (Album = Folge), bestimmt die Serie, die Reihenfolge und die
Namen, prüft auf Kopierschutz und Doppelte (SHA-256) und sortiert in ``medien/`` ein. Die Box-Seite bleibt
unverändert: Ergebnis sind Serien-Ordner mit ``serie.json`` und Dateien oder Folgen-Ordnern.

Reihenfolge der Schritte je Gruppe (11.11): berechnen, Serie anlegen, Dateien verschieben, ``serie.json``
schreiben, Index und Protokoll. Gesperrt wird in der Reihenfolge Eingang, dann Serie.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import logging
import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback
from homeassistant.helpers.storage import Store

from . import dateien, ffprobe, neu_einsortieren
from .bibliothek import ArtDatei, art_vorschlag
from .const import (
    DATEINAMEN_MAX,
    EINGANG_NACHPLAN_S,
    EINGANG_PROTOKOLL_MAX,
    EINGANG_RUHE_S,
    EINGANG_STILLE_S,
    EINGANG_TIEFE_MAX,
    GRUPPE_RUHE_MAX_S,
    INDEX_MAX,
    SERIE_NAME_MAX,
    UPLOAD_SAMMELZEIT_S,
)
from .fehler import TobiboxFehler
from .media import (
    Serie,
    einfuege_index,
    eintrag_fuer_seite,
    papierkorb_anlegen,
    schreibe_serie,
)
from .namen import (
    NamenErschoepft,
    album_ohne_cd_zusatz,
    dateiname_bereinigen,
    datum_aus_tag,
    eindeutiger_name,
    ist_platzhalter,
    natuerlicher_schluessel,
    norm,
    nummer_aus_tag,
    nummer_aus_text,
    sortiere_natuerlich,
    trenne_endung,
    vergleichsschluessel,
    zahl_vor_slash,
)
from .util import iso, jetzt, jetzt_iso, neue_id12, parse_iso

if TYPE_CHECKING:
    from .hub import Hub

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = "tobibox_eingang"
UEBERSPRUNGENE_EINTRAEGE = frozenset({"@recycle", "@eadir", "#recycle", "$recycle.bin", "lost+found", "@recently-snapshot"})

KENNZ_SCHWACH_SERIE = ("serie_aus_interpret", "serie_aus_ordner")
#: Kennzeichen, die nur gelten, wenn die Serie aus den Tags oder dem Ordner geraten wurde (nicht bei ausdrücklicher Wahl)
KENNZ_SERIE_GERATEN = KENNZ_SCHWACH_SERIE + ("serie_widerspruch", "serie_mehrdeutig")


# --------------------------------------------------------------------------
# Datenklassen
# --------------------------------------------------------------------------


@dataclass
class Datei:
    """Eine Audiodatei im Eingang."""

    rel: str  # Pfad im Eintrag (bei losen Dateien der Dateiname)
    pfad: Path
    eintrag: str
    groesse: int
    mtime: float
    endung: str
    # Ergebnis der Analyse
    pruefung: ffprobe.Pruefung | None = None
    sha: str | None = None
    felder: dict[str, Any] = field(default_factory=dict)
    block: str | None = None  # kopierschutz, nicht_lesbar, probedekodierung_fehlgeschlagen
    doppelt: bool = False
    zielname: str = ""

    @property
    def name(self) -> str:
        return self.pfad.name

    @property
    def rel_eingang(self) -> str:
        return f"{self.eintrag}/{self.rel}" if self.rel != self.eintrag else self.eintrag


@dataclass
class ScanEintrag:
    name: str
    art: str  # datei oder ordner
    dateien: list[Datei]
    ignoriert: int
    groesse: int
    neueste_mtime: float
    anzahl_alle: int


@dataclass
class EintragZustand:
    """Was der letzte Durchlauf über einen Eintrag im Eingang weiß."""

    id: str
    name: str
    art: str
    zuerst_gesehen: str
    dateien: int = 0
    ignoriert: int = 0
    groesse_bytes: int = 0
    geaendert_am: str = ""
    status: str = "wartet"
    hinweise: list[dict[str, Any]] = field(default_factory=list)
    ergebnis: list[dict[str, Any]] = field(default_factory=list)
    fertig_am: str | None = None
    #: (Zeit, Anzahl, Größe) der letzten Scans für die Ruhezeit
    scans: list[tuple[float, int, int]] = field(default_factory=list)
    signatur: tuple = ()
    #: ``signatur`` zum Zeitpunkt, als der Eintrag zuletzt blockiert liegen blieb
    sig_bei_block: tuple | None = None
    #: Upload-Wunsch ``{"ziel", "art"}`` (Vertrag W, 14.4) oder ``None``
    wunsch: dict[str, Any] | None = None
    #: der Durchlauf hat eine Upload-Gruppe einsortiert, in der Dateien fehlten (Status bleibt ``teilweise``)
    gruppe_unvollstaendig: bool = False
    #: woher der Eintrag kam: ``upload`` oder ``nas`` (Vertrag W, 3.9 und 14.4); fest, die Integration weiß es
    quelle: str = "nas"
    #: Namen der Audiodateien (Pfad im Eintrag), höchstens ``DATEINAMEN_MAX``; ``dateien_weitere`` zählt die übrigen (Vertrag W, 3.9, Rest aus A-1c)
    dateinamen: list[str] = field(default_factory=list)
    dateien_weitere: int = 0

    def zu_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "art": self.art,
            "dateien": self.dateien,
            "ignoriert": self.ignoriert,
            "groesse_bytes": self.groesse_bytes,
            "zuerst_gesehen": self.zuerst_gesehen,
            "geaendert_am": self.geaendert_am,
            "status": self.status,
            "hinweise": list(self.hinweise),
            "ergebnis": list(self.ergebnis),
            "fertig_am": self.fertig_am,
            "wunsch": dict(self.wunsch) if self.wunsch else None,
            "quelle": self.quelle,
            "dateinamen": list(self.dateinamen),
            **({"dateien_weitere": self.dateien_weitere} if self.dateien_weitere else {}),
            "pruefen": any(bool(r.get("pruefen")) for r in self.ergebnis),
        }


def eintrag_id(name: str) -> str:
    """Anfang der SHA-256 des Namens (stabil über Durchläufe), 12 Zeichen."""
    return hashlib.sha256(name.encode("utf-8", "surrogateescape")).hexdigest()[:12]


@dataclass
class Gruppe:
    """Eine Gruppe wird eine Folge (Vertrag W, 11.3)."""

    schluessel: tuple
    eintrag: str
    eintrag_art: str
    dateien: list[Datei]
    eingangsindex: int = 0
    #: Name des Teils (Unterordner der ersten Ebene im Ordner-Eintrag, 11.3); ``None``: der Eintrag selbst
    teil: str | None = None
    kennz: list[str] = field(default_factory=list)
    # berechnet
    anzeige: str = ""
    nummer: int | None = None
    datum: str | None = None
    serie_name: str = ""
    serie_schwach: bool = False
    vorgabe_serie_id: str | None = None
    folge_name: str = ""
    ist_ordner: bool = False
    erste_pfad_schluessel: tuple = ()
    sortier: tuple = ()
    zielnamen: dict[str, str] = field(default_factory=dict)
    #: Upload-Wunsch (Vertrag W, 14.4) dieser Gruppe: ``{"ziel", "art", "name", "gruppe_anzahl"}`` oder ``None``
    wunsch: dict[str, Any] | None = None
    #: gemeinsamer Schlüssel der Dateien eines Wunsches (``gruppe`` des Uploads, sonst der Pfad der Datei)
    wunsch_schluessel: str | None = None

    def merke(self, code: str) -> None:
        if code not in self.kennz:
            self.kennz.append(code)


# --------------------------------------------------------------------------
# Scan (synchron)
# --------------------------------------------------------------------------


def scan_eingang(eingang: Path) -> list[ScanEintrag]:
    """Liest die oberste Ebene von ``eingang/`` und die Audiodateien darin (bis 5 Ebenen tief)."""
    aus: list[ScanEintrag] = []
    eintraege = sorted(os.scandir(eingang), key=lambda e: natuerlicher_schluessel(e.name))
    for e in eintraege:
        if e.name.startswith(".") or e.name.lower() in UEBERSPRUNGENE_EINTRAEGE:
            continue
        pfad = Path(e.path)
        try:
            if e.is_dir():
                aus.append(_scan_ordner(pfad))
            elif e.is_file():
                st = e.stat()
                if dateien.ist_audio(e.name):
                    d = Datei(e.name, pfad, e.name, st.st_size, st.st_mtime, e.name.rpartition(".")[2].lower())
                    aus.append(ScanEintrag(e.name, "datei", [d], 0, st.st_size, st.st_mtime, 1))
                else:
                    aus.append(ScanEintrag(e.name, "datei", [], 1, 0, st.st_mtime, 1))
        except OSError as err:
            _LOGGER.warning("Eintrag %s im Eingang nicht lesbar: %s", e.name, err)
    return aus


def _scan_ordner(pfad: Path) -> ScanEintrag:
    audio: list[Datei] = []
    ignoriert = 0
    alle = 0
    neueste = pfad.stat().st_mtime
    for wurzel, ordner, namen in os.walk(pfad):
        tiefe = len(Path(wurzel).relative_to(pfad).parts)
        ordner[:] = [o for o in sorted(ordner, key=natuerlicher_schluessel) if not o.startswith(".")]
        if tiefe >= EINGANG_TIEFE_MAX:
            ordner[:] = []
        for n in sorted(namen, key=natuerlicher_schluessel):
            voll = Path(wurzel) / n
            try:
                st = voll.stat()
            except OSError:
                continue
            alle += 1
            neueste = max(neueste, st.st_mtime)
            if dateien.ist_audio(n):
                rel = voll.relative_to(pfad).as_posix()
                audio.append(Datei(rel, voll, pfad.name, st.st_size, st.st_mtime, n.rpartition(".")[2].lower()))
            else:
                ignoriert += 1
    audio.sort(key=lambda d: natuerlicher_schluessel(d.rel))
    return ScanEintrag(pfad.name, "ordner", audio, ignoriert, sum(d.groesse for d in audio), neueste, alle)


def analysiere_datei(d: Datei) -> None:
    """Prüft eine Datei nach D5 (``ffprobe`` gehärtet), liest die Tags und bildet die Prüfsumme."""
    p = ffprobe.pruefe_datei(d.pfad, d.endung)
    d.pruefung = p
    if p.probe.tags:  # auch bei Kopierschutz kennt ``ffprobe`` die Tags: die Datei gehört zu ihrem Album
        d.felder = tags_zu_feldern(p.probe.tags)
    if p.ergebnis == "nicht_moeglich":
        d.block = ffprobe.FFPROBE_FEHLT
    elif p.ergebnis == "ungueltig":
        d.block = ffprobe.NICHT_LESBAR
    elif p.ergebnis == "warnung":
        d.block = p.hinweis
    else:
        d.sha = ffprobe.pruefsumme(d.pfad)


def art_dateien(gruppen: list[Gruppe]) -> list[ArtDatei]:
    """Was der Art-Vorschlag (``bibliothek.art_vorschlag``) von den Dateien einer neuen Serie braucht."""
    aus: list[ArtDatei] = []
    for g in gruppen:
        for d in g.dateien:
            aus.append(
                ArtDatei(
                    endung=d.endung,
                    genre=d.felder.get("genre", ""),
                    dauer_s=d.pruefung.probe.dauer_s if d.pruefung else None,
                    album=d.felder.get("album", ""),
                    album_interpret=d.felder.get("album_interpret", ""),
                )
            )
    return aus


def tags_zu_feldern(tags: dict[str, str]) -> dict[str, Any]:
    """Normierte Felder aus den Roh-Tags (Vertrag W, 11.2)."""
    album_roh = ffprobe.tag(tags, "album")
    album, cd = album_ohne_cd_zusatz(album_roh) if album_roh else ("", None)
    interpret = ffprobe.tag(tags, "interpret")
    album_interpret = ffprobe.tag(tags, "album_interpret")
    track_roh = ffprobe.tag(tags, "track")
    disc_roh = ffprobe.tag(tags, "disc")
    nummer_roh = ffprobe.tag(tags, "nummer_tag")
    datum_roh = ffprobe.tag(tags, "datum")
    return {
        "album": album,
        "cd": cd,
        "album_interpret": "" if ist_platzhalter(album_interpret) else album_interpret,
        "interpret": "" if ist_platzhalter(interpret) else interpret,
        "serien_tag": ffprobe.tag(tags, "serien_tag"),
        "nummer_tag": nummer_aus_tag(nummer_roh) if nummer_roh else None,
        "titel": ffprobe.tag(tags, "titel"),
        "track": zahl_vor_slash(track_roh) if track_roh else None,
        "disc": zahl_vor_slash(disc_roh) if disc_roh else None,
        "datum": datum_aus_tag(datum_roh) if datum_roh else None,
        "genre": ffprobe.tag(tags, "genre"),
    }


# --------------------------------------------------------------------------
# Berechnen (rein)
# --------------------------------------------------------------------------


def mehrheit(werte: list[Any], schluessel=norm) -> tuple[Any | None, int]:
    """Mehrheit nach ``norm``; bei Gleichstand der Wert der ersten Datei. ``(Wert, Anzahl verschiedener Werte)``."""
    zaehler: dict[Any, int] = {}
    erster: dict[Any, Any] = {}
    for w in werte:
        if w in (None, ""):
            continue
        k = schluessel(w) if isinstance(w, str) else w
        zaehler[k] = zaehler.get(k, 0) + 1
        erster.setdefault(k, w)
    if not zaehler:
        return None, 0
    beste = max(zaehler, key=lambda k: (zaehler[k], -list(erster).index(k)))
    return erster[beste], len(zaehler)


_CD_ORDNER = re.compile(r"^(cd|disc|disk)[\s._-]*\d+$", re.IGNORECASE)


def ist_cd_ordner(name: str) -> bool:
    """Ein Ordnername, der nur eine CD- oder Disc-Angabe ist (``CD1``, ``CD 2``, ``Disc 1``, ``Disk 2``), 11.3."""
    return bool(_CD_ORDNER.match(name.strip()))


def teil_von(rel: str) -> str | None:
    """Teil einer Datei im Ordner-Eintrag (11.3): ihr Unterordner der ersten Ebene, außer ein CD-/Disc-Ordner;
    ``None`` für Dateien direkt im Eintrag (auch in ``CD1/`` direkt im Eintrag)."""
    teile = rel.split("/")
    if len(teile) < 2 or ist_cd_ordner(teile[0]):
        return None
    return teile[0]


def bilde_gruppen(
    eintraege: list[ScanEintrag], indizes: dict[str, int], wuensche: dict[str, tuple[dict[str, Any], str]] | None = None
) -> list[Gruppe]:
    """Gruppiert die Dateien der bereiten Einträge (Vertrag W, 11.3): Album = Folge.

    Dateien mit Upload-Wunsch (``wuensche``: Pfad im Eingang -> ``(Wunsch, Schlüssel)``, 14.4) gruppiert der Wunsch **vor den
    Tags**: ``neu`` mit ``hoerbuch`` macht aus allen Dateien des Wunsches **eine** Gruppe, alles andere je Datei eine."""
    gruppen: dict[tuple, Gruppe] = {}
    reihenfolge: list[tuple] = []

    def dazu(schluessel: tuple, e: ScanEintrag, d: Datei, teil: str | None = None) -> None:
        if schluessel not in gruppen:
            gruppen[schluessel] = Gruppe(schluessel, e.name, e.art, [], eingangsindex=indizes.get(e.name, 0), teil=teil)
            reihenfolge.append(schluessel)
        gruppen[schluessel].dateien.append(d)

    for e in eintraege:
        for d in e.dateien:
            wunsch = wuensche.get(d.rel_eingang) if wuensche else None
            if wunsch is not None:
                w, schluessel_w = wunsch
                gemeinsam = w["ziel"] == "neu" and w["art"] == "hoerbuch"
                schluessel = ("wunsch", schluessel_w if gemeinsam else d.rel_eingang)
                dazu(schluessel, e, d)
                gruppen[schluessel].wunsch = w
                gruppen[schluessel].wunsch_schluessel = schluessel_w
                continue
            album = d.felder.get("album", "")
            if e.art == "ordner":
                teil = teil_von(d.rel)
                dazu(("ordner", e.name, teil, norm(album) if album else None), e, d, teil)
            elif album:
                dazu(("lose", norm(album)), e, d)
            else:
                dazu(("datei", e.name), e, d)
    return [gruppen[k] for k in reihenfolge]


def berechne_gruppe(g: Gruppe, vorgaben: dict[str, str | None]) -> None:
    """Berechnet Folge, Nummer, Datum, Serie, Track-Reihenfolge und Namen einer Gruppe (11.4 bis 11.8)."""
    dateien_ = g.dateien
    felder = [d.felder for d in dateien_]
    hat_album = any(f.get("album") for f in felder)
    # --- Track-Reihenfolge (11.7) ---
    mit_track = [d for d in dateien_ if d.felder.get("track") is not None]
    hat_track = bool(mit_track)

    def disc_von(d: Datei) -> int:
        f = d.felder
        return f.get("disc") or f.get("cd") or 1

    def schluessel(d: Datei) -> tuple:
        pfad_s = natuerlicher_schluessel(d.rel)
        if hat_track:
            t = d.felder.get("track")
            return (0 if t is not None else 1, disc_von(d), t if t is not None else 0, pfad_s)
        return (0, 0, 0, pfad_s)

    dateien_.sort(key=schluessel)
    if hat_track:
        if len(mit_track) != len(dateien_):
            g.merke("track_teils_leer")
        paare = [(disc_von(d), d.felder["track"]) for d in dateien_ if d.felder.get("track") is not None]
        if len(set(paare)) != len(paare):
            g.merke("track_doppelt")
    # --- Album, Anzeige ---
    album_namen = [f["album"] for f in felder if f.get("album")]
    album = album_namen[0] if album_namen else ""
    g.ist_ordner = len(dateien_) > 1
    einzel = dateien_[0]
    w = g.wunsch
    # Wunsch (14.4): ``neu`` mit ``hoerbuch`` ist die eine Folge mit dem Namen des Wunsches; sonst ist jede Datei eine Folge,
    # benannt nach ihrem Titel (das Album nennen alle Dateien gleich), sonst nach dem Dateinamen.
    wunsch_je_datei = w is not None and not (w["ziel"] == "neu" and w["art"] == "hoerbuch")
    if w is not None:
        if wunsch_je_datei:
            titel_w = einzel.felder.get("titel", "")
            g.anzeige = (w["name"] if w["ziel"] == "einzeln" and w.get("name") else "") or titel_w or trenne_endung(einzel.name)[0]
        else:
            g.anzeige = w["name"]
    elif album:
        g.anzeige = album
    else:
        g.merke("tags_fehlen")
        titel = einzel.felder.get("titel", "") if not g.ist_ordner else ""
        if titel:
            g.anzeige = titel
        elif g.ist_ordner and g.eintrag_art == "ordner":
            g.anzeige = g.teil or g.eintrag
        else:
            g.anzeige = trenne_endung(einzel.name)[0] if not g.ist_ordner else (g.teil or g.eintrag)
    # --- Nummer (11.4, 11.8) ---
    nummer, vielfalt = mehrheit([f.get("nummer_tag") for f in felder], schluessel=lambda x: x)
    if vielfalt > 1:
        g.merke("nummer_widerspruch")
    if w is not None:
        if w["ziel"] == "neu" and w["art"] == "hoerbuch":
            nummer = None  # eine Folge in einer neuen Serie
        elif nummer is None:
            titel = einzel.felder.get("titel", "")  # das Album nennen alle Dateien gleich: keine Nummer daraus
            nummer = nummer_aus_text(titel) if titel else None
    else:
        if nummer is None and album:
            nummer = nummer_aus_text(album_namen[0])
        if nummer is None and not g.ist_ordner:
            titel = einzel.felder.get("titel", "")
            nummer = nummer_aus_text(titel) if titel else None
    g.nummer = nummer
    daten = [f["datum"] for f in felder if f.get("datum")]
    g.datum = min(daten) if daten else None
    # --- Serie (11.5, 11.8) ---
    vorgabe = next((vorgaben.get(d.rel_eingang) for d in dateien_ if vorgaben.get(d.rel_eingang)), None)
    g.vorgabe_serie_id = vorgabe
    serien_wert, n_serien = mehrheit([f.get("serien_tag") for f in felder])
    ai_wert, n_ai = mehrheit([f.get("album_interpret") for f in felder])
    if w is not None and w["ziel"] in ("neu", "einzeln"):
        g.vorgabe_serie_id = None
        g.serie_name = (w["name"] if w["ziel"] == "neu" else g.anzeige)[:100]
    elif serien_wert:
        g.serie_name = serien_wert[:100]
        if n_serien > 1:
            g.merke("serie_widerspruch")
    elif ai_wert:
        g.serie_name = ai_wert[:100]
        if n_ai > 1:
            g.merke("serie_widerspruch")
    else:
        interpreten = [f.get("interpret", "") for f in felder]
        if all(interpreten) and len({norm(i) for i in interpreten}) == 1:
            g.serie_name = interpreten[0][:100]
            g.merke("serie_aus_interpret")
            g.serie_schwach = True
        elif g.eintrag_art == "ordner":
            g.serie_name = (g.teil or g.eintrag)[:100]
            g.merke("serie_aus_ordner")
            g.serie_schwach = True
        else:
            g.serie_name = "Einzelfolgen"
            g.merke("serie_aus_ordner")
            g.serie_schwach = True
    g.erste_pfad_schluessel = natuerlicher_schluessel(dateien_[0].rel)
    zweiter = g.datum or "9999-99-99"
    if wunsch_je_datei:  # Lieder und Folgen eines Wunsches: nach (CD, Track), wenn die Dateien es sagen
        track = einzel.felder.get("track")
        zweiter = f"{disc_von(einzel):04d}-{track:06d}" if track is not None else "9999-999999"
    g.sortier = (
        (0, g.nummer) if g.nummer is not None else (1, 0),
        zweiter,
        g.eingangsindex,
        g.erste_pfad_schluessel,
    )


def vergebe_namen(g: Gruppe) -> None:
    """Namen im Folgen-Ordner und Name der Folge (11.7, Abschnitt 12)."""
    if not g.ist_ordner:
        d = g.dateien[0]
        name, gekuerzt = dateiname_bereinigen(d.name, mit_endung=True)
        if not name:
            name, gekuerzt = "Unbenannt" + (f".{d.endung}" if d.endung else ""), True
        if gekuerzt:
            g.merke("name_geaendert")
        g.folge_name = name
        g.zielnamen = {d.rel: name}
        return
    ordner, gekuerzt = dateiname_bereinigen(g.anzeige, mit_endung=False)
    if not ordner:
        ordner, gekuerzt = "Unbenannt", True
    if gekuerzt:
        g.merke("name_geaendert")
    g.folge_name = ordner
    bereinigt: list[str] = []
    for d in g.dateien:
        n, k = dateiname_bereinigen(d.name, mit_endung=True)
        if not n:
            n, k = f"Unbenannt.{d.endung}", True
        if k:
            g.merke("name_geaendert")
        bereinigt.append(n)
    eindeutig = len({vergleichsschluessel(n) for n in bereinigt}) == len(bereinigt)
    natuerlich_ok = bereinigt == sortiere_natuerlich(bereinigt)
    if eindeutig and natuerlich_ok:
        namen = bereinigt
    else:
        breite = max(3, len(str(len(bereinigt))))
        namen = [f"{i:0{breite}d} {n}" for i, n in enumerate(bereinigt, start=1)]
    g.zielnamen = {d.rel: n for d, n in zip(g.dateien, namen, strict=True)}


# --------------------------------------------------------------------------
# Der Eingang
# --------------------------------------------------------------------------


class Eingang:
    """Zustand und Durchläufe des Eingangs (``eingang.py``)."""

    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.pfade = hub.pfade
        self._store: Store[dict[str, Any]] = Store(hub.hass, 1, STORAGE_KEY)
        self.sperre = asyncio.Lock()
        self.eintraege: dict[str, EintragZustand] = {}
        self.geprueft_am: str | None = None
        self.laeuft = False
        self._task: asyncio.Task | None = None
        self.protokoll: list[dict[str, Any]] = []
        #: Prüfsumme -> {"p": Pfad unter ``medien/``, "s": Größe}
        self.index: dict[str, dict[str, Any]] = {}
        #: Pfad im Eingang -> {"serie_id", "gruppe"} (Vorgaben aus dem Upload)
        self.vorgaben: dict[str, dict[str, Any]] = {}
        self.upload_eintraege: set[str] = set()
        #: Namen der Einträge, die ein Upload erzeugt hat (``quelle="upload"``); anders als ``upload_eintraege`` bleibt das
        #: über blockierte Durchläufe und Neustarts erhalten (persistent)
        self.upload_quelle: set[str] = set()
        self._benachrichtigt: set[str] = set()
        #: Name des Eintrags -> was das Einsortieren in dieser Runde getan hat (für „Anders einsortieren“, ``neu_einsortieren.py``)
        self._rueckweg: dict[str, dict[str, Any]] = {}
        self._nachholen: set[str] | None = None
        self._nachplan_abbruch = None
        self._upload_abbruch = None
        self._sofort_naechster = False
        #: Eingangs-Ordner einer Upload-Gruppe -> Zahl der Uploads, die noch Bytes schicken (``http.py``)
        self.gruppen_aktiv: dict[str, int] = {}

    # --- Speicher -----------------------------------------------------------------

    async def async_laden(self) -> None:
        daten = await self._store.async_load()
        if isinstance(daten, dict):
            self.protokoll = list(daten.get("protokoll") or [])
            self.index = dict(daten.get("index") or {})
            self.vorgaben = dict(daten.get("vorgaben") or {})
            self.upload_quelle = {n for n in (daten.get("uploads") or []) if isinstance(n, str)}

    def _daten(self) -> dict[str, Any]:
        return {"protokoll": self.protokoll, "index": self.index, "vorgaben": self.vorgaben, "uploads": sorted(self.upload_quelle)}

    def speichern(self) -> None:
        self._store.async_delay_save(self._daten, 3.0)

    async def speichern_sofort(self) -> None:
        await self._store.async_save(self._daten())

    # --- Index (Prüfsumme -> Pfad unter medien/) ----------------------------------------

    def index_aufnehmen(self, sha: str, pfad_rel: str, groesse: int) -> None:
        self.index.pop(sha, None)
        self.index[sha] = {"p": pfad_rel, "s": groesse}
        while len(self.index) > INDEX_MAX:
            self.index.pop(next(iter(self.index)))
        self.speichern()

    def index_entferne_praefix(self, praefix: str) -> list[str]:
        """Entfernt Einträge, deren Datei unter ``praefix`` liegt; gibt ihre Prüfsummen zurück (für ``meta.json``)."""
        if praefix.endswith("/"):
            passt = lambda p: p.startswith(praefix)  # noqa: E731
        else:
            passt = lambda p: p == praefix or p.startswith(praefix + "/")  # noqa: E731
        weg = [sha for sha, e in self.index.items() if passt(e["p"])]
        for sha in weg:
            self.index.pop(sha, None)
        if weg:
            self.speichern()
        return weg

    def index_wiederherstellen(self, summen: list[str], praefix: str) -> None:
        """Nimmt die Prüfsummen einer wiederhergestellten Folge wieder in den Index auf (Vertrag W, 11.10)."""
        if not summen:
            return
        self.hub.hass.async_create_background_task(self._index_neu(set(summen), praefix), "tobibox_index")

    async def _index_neu(self, summen: set[str], praefix: str) -> None:
        wurzel = self.pfade.medien / praefix.rstrip("/")

        def lauf() -> list[tuple[str, str, int]]:
            treffer: list[tuple[str, str, int]] = []
            dateien_liste = [wurzel] if wurzel.is_file() else (
                [p for p in wurzel.rglob("*") if p.is_file() and dateien.ist_audio(p.name) and not any(t.startswith(".") for t in p.relative_to(wurzel).parts)]
                if wurzel.exists()
                else []
            )
            for p in dateien_liste:
                try:
                    sha = ffprobe.pruefsumme(p)
                except OSError:
                    continue
                if sha in summen:
                    treffer.append((sha, p.relative_to(self.pfade.medien).as_posix(), p.stat().st_size))
            return treffer

        for sha, rel, groesse in await self.hub.hass.async_add_executor_job(lauf):
            self.index_aufnehmen(sha, rel, groesse)

    def _index_treffer_alle(self, kandidaten: dict[str, tuple[str, int]]) -> set[str]:
        """Welche Prüfsummen kennt der Index, deren Datei noch in ``medien/`` liegt (gleiche Größe)?

        Läuft im Executor und rechnet nur: ``kandidaten`` ist ein Schnappschuss ``sha -> (Pfad, Größe)`` aus dem Index."""
        treffer: set[str] = set()
        for sha, (rel, groesse) in kandidaten.items():
            try:
                if (self.pfade.medien / rel).stat().st_size == groesse:
                    treffer.add(sha)
            except OSError:
                pass
        return treffer

    # --- „bitte prüfen“ zurücksetzen (Befehl 28, Rest aus A-1c) -----------------------------------------

    def pruefen_zuruecksetzen(self, serie_id: str, folgen: list[str] | None) -> bool:
        """``einsortierung/bestaetigen`` nimmt auch im Protokoll (und bei Einträgen mit Teilergebnis) das Kennzeichen weg: bei **allen** Elementen von ``ergebnis``
        der Serie, mit ``folgen`` nur bei denen mit passendem ``folge``. Gibt ``True`` zurück, wenn sich etwas geändert hat (dann Ereignis ``geaendert``)."""
        geaendert = False

        def setze(ergebnis: list[dict[str, Any]]) -> bool:
            hier = False
            for r in ergebnis:
                if r.get("serie_id") == serie_id and (folgen is None or r.get("folge") in folgen) and (r.get("pruefen") or r.get("pruefen_gruende")):
                    r["pruefen"], r["pruefen_gruende"] = False, []
                    hier = True
            return hier

        for p in self.protokoll:
            if setze(p.get("ergebnis") or []):
                p["pruefen"] = any(bool(r.get("pruefen")) for r in p["ergebnis"])
                geaendert = True
        # B3-OFFEN: Der Vertrag nennt nur das Protokoll; Einträge mit Teilergebnis (``teilweise``) lesen ``eingang/list`` aus demselben ``ergebnis`` und werden mit zurückgesetzt
        for z in self.eintraege.values():
            geaendert = setze(z.ergebnis) or geaendert
        if geaendert:
            self.speichern()
            self.hub.emit("eingang", "geaendert", {})
        return geaendert

    def pruefen_wiederherstellen(self, serie_id: str, folgen: dict[str, list[str]]) -> bool:
        """Gegenstück zu ``pruefen_zuruecksetzen`` für die Rücknahme einer Online-Änderung (Design 6.4): das Protokoll bekommt ``pruefen`` und
        die Gründe der Folgen zurück (``folgen``: Name der Folge -> Gründe)."""
        geaendert = False

        def setze(ergebnis: list[dict[str, Any]]) -> bool:
            hier = False
            for r in ergebnis:
                gruende = folgen.get(r.get("folge")) if r.get("serie_id") == serie_id else None
                if gruende and not r.get("pruefen"):
                    r["pruefen"], r["pruefen_gruende"] = True, list(gruende)
                    hier = True
            return hier

        for p in self.protokoll:
            if setze(p.get("ergebnis") or []):
                p["pruefen"] = any(bool(r.get("pruefen")) for r in p["ergebnis"])
                geaendert = True
        for z in self.eintraege.values():
            geaendert = setze(z.ergebnis) or geaendert
        if geaendert:
            self.speichern()
            self.hub.emit("eingang", "geaendert", {})
        return geaendert

    # --- Liste ------------------------------------------------------------------------

    async def liste(self, filter_: str, limit: int, offset: int) -> dict[str, Any]:
        await self._stelle_gescannt_sicher()
        offen = [e for e in self.eintraege.values() if e.status != "erledigt"]
        for e in offen:
            e.wunsch = self._wunsch_von_eintrag(e.name)
            e.quelle = "upload" if e.name in self.upload_quelle else "nas"
        offen.sort(key=lambda e: (parse_iso(e.zuerst_gesehen) or jetzt(), natuerlicher_schluessel(e.name)), reverse=True)
        erledigt = [self._protokoll_zeile(p) for p in reversed(self.protokoll)]
        if filter_ == "offen":
            alle = [e.zu_json() for e in offen]
        elif filter_ == "erledigt":
            alle = erledigt
        else:
            alle = [e.zu_json() for e in offen] + erledigt
        return {
            "eintraege": alle[offset : offset + limit],
            "gesamt": len(alle),
            "sortierung_laeuft": self.laeuft,
            "geprueft_am": self.geprueft_am,
        }

    @staticmethod
    def _protokoll_zeile(p: dict[str, Any]) -> dict[str, Any]:
        """Eine Zeile aus dem Protokoll; ältere Zeilen ohne ``quelle`` und ``pruefen`` (vor dem 12.11.) bekommen sie ergänzt.
        ``rueckweg`` (was „Anders einsortieren“ braucht) ist intern und geht nie hinaus."""
        zeile = {k: v for k, v in p.items() if k != "rueckweg"}
        zeile.setdefault("quelle", "nas")
        zeile.setdefault("dateinamen", [])  # Zeilen aus der Zeit vor B3 kennen die Namen nicht
        zeile.setdefault("pruefen", any(bool(r.get("pruefen")) for r in zeile.get("ergebnis") or []))
        return zeile

    async def _stelle_gescannt_sicher(self) -> None:
        if self.geprueft_am is not None:
            return
        try:
            scan = await self.hub.hass.async_add_executor_job(scan_eingang, self.pfade.eingang)
        except OSError as err:
            raise TobiboxFehler("medien_nicht_erreichbar") from err
        self._zustaende_aktualisieren(scan)
        self.geprueft_am = jetzt_iso()

    def zaehler_snapshot(self) -> dict[str, Any]:
        offen = [e for e in self.eintraege.values() if e.status != "erledigt"]
        return {
            "offen": len(offen),
            "blockiert": sum(1 for e in offen if e.status in ("blockiert", "teilweise")),
            "sortierung_laeuft": self.laeuft,
            "geprueft_am": self.geprueft_am,
        }

    # --- Zustände und Ruhezeit (Vertrag W, 11.1) --------------------------------------------------

    def _zustaende_aktualisieren(self, scan: list[ScanEintrag], sofort: bool = False) -> None:
        jetzt_s = jetzt().timestamp()
        vorhanden = {e.name for e in scan}
        for name in list(self.eintraege):
            if name not in vorhanden:
                z = self.eintraege.pop(name)
                self.vorgaben = {k: v for k, v in self.vorgaben.items() if not k.startswith(z.name + "/") and k != z.name}
                self.upload_eintraege.discard(name)
                self.upload_quelle.discard(name)
                self._benachrichtigt.discard(name)
        for e in scan:
            z = self.eintraege.get(e.name)
            if z is None:
                z = EintragZustand(eintrag_id(e.name), e.name, e.art, jetzt_iso())
                self.eintraege[e.name] = z
            z.art = e.art
            z.dateien = len(e.dateien)
            namen = sorted((d.rel for d in e.dateien), key=natuerlicher_schluessel)
            z.dateinamen, z.dateien_weitere = namen[:DATEINAMEN_MAX], max(len(namen) - DATEINAMEN_MAX, 0)
            z.ignoriert = e.ignoriert
            z.groesse_bytes = e.groesse
            z.geaendert_am = iso(datetime.fromtimestamp(e.neueste_mtime, tz=UTC))
            z.scans.append((jetzt_s, len(e.dateien), e.groesse))
            del z.scans[:-20]
            z.signatur = (len(e.dateien), e.groesse, e.neueste_mtime)
            z.wunsch = self._wunsch_von_eintrag(e.name)
            z.quelle = "upload" if e.name in self.upload_quelle else "nas"
            if z.status == "laeuft" or z.status in ("blockiert", "teilweise"):
                continue
            z.status = "bereit" if (self._ist_bereit(e) or sofort) else "wartet"

    def _ist_bereit(self, e: ScanEintrag) -> bool:
        """Ruhezeit (Vertrag W, 11.1): neueste Änderung mindestens 120 s her **und** Anzahl und Größe beim Scan davor gleich."""
        if self._gruppe_wartet(e.name):  # Upload-Gruppe mit ``gruppe_anzahl``: erst wenn alle da sind (Vertrag W, 14.4)
            return False
        if e.name in self.upload_eintraege:
            return True
        z = self.eintraege[e.name]
        jetzt_s = jetzt().timestamp()
        if jetzt_s - e.neueste_mtime < EINGANG_RUHE_S:
            return False
        vorher = [s for s in z.scans[:-1] if jetzt_s - s[0] >= EINGANG_STILLE_S]
        return bool(vorher) and (vorher[-1][1], vorher[-1][2]) == (len(e.dateien), e.groesse)

    # --- Upload-Gruppen mit ``gruppe_anzahl`` (Vertrag W, 14.4) ----------------------------------------------------

    def _wunsch_eintraege(self, top: str) -> list[dict[str, Any]]:
        """Die Vorgaben mit Wunsch unter dem Eintrag ``top`` (Ordner ``Upload …`` oder lose Datei)."""
        return [
            v
            for rel, v in self.vorgaben.items()
            if isinstance(v, dict) and v.get("wunsch") and (rel == top or rel.startswith(top + "/"))
        ]

    def _wunsch_von_eintrag(self, top: str) -> dict[str, Any] | None:
        """``{"ziel", "art"}`` des Wunsches, mit dem die Dateien dieses Eintrags hochgeladen wurden (``eingang/list``)."""
        for v in self._wunsch_eintraege(top):
            w = v["wunsch"]
            aus = {"ziel": w.get("ziel"), "art": w.get("art")}
            if w.get("gruppe_anzahl"):  # nur bei einer Gruppe (Vertrag W, 3.9, Rest aus A-1c)
                aus["gruppe_anzahl"] = int(w["gruppe_anzahl"])
            return aus
        return None

    def gruppe_belegt(self, top: str) -> bool:
        """Liegt im Eintrag schon eine Datei mit Wunsch? (Eine zweite Datei ohne ``gruppe_anzahl`` ist ungültig.)"""
        return bool(self._wunsch_eintraege(top))

    def upload_beginnt(self, top: str) -> None:
        self.gruppen_aktiv[top] = self.gruppen_aktiv.get(top, 0) + 1

    def upload_endet(self, top: str) -> None:
        n = self.gruppen_aktiv.get(top, 0) - 1
        if n > 0:
            self.gruppen_aktiv[top] = n
        else:
            self.gruppen_aktiv.pop(top, None)

    def _gruppe_stand(self, top: str) -> tuple[int, int, float]:
        """``(erwartete Dateien, angekommene Dateien, Zeit der letzten angekommenen als Zeitstempel)``; erwartet 0 = keine Zusage."""
        liste = self._wunsch_eintraege(top)
        erwartet = max((int(v["wunsch"].get("gruppe_anzahl") or 0) for v in liste), default=0)
        letzte = max(((parse_iso(v.get("am")) or datetime.fromtimestamp(0, tz=UTC)).timestamp() for v in liste), default=0.0)
        return erwartet, len(liste), letzte

    def _gruppe_wartet(self, top: str) -> bool:
        """Wartet der Eintrag noch auf Dateien seiner Upload-Gruppe?

        Ja, solange weniger als ``gruppe_anzahl`` Dateien da sind **und** die letzte vor weniger als ``GRUPPE_RUHE_MAX_S`` (30 Minuten)
        ankam; ebenso, solange noch ein Upload dieser Gruppe Bytes schickt (eine 2-GiB-Datei kann länger als 30 Minuten dauern)."""
        erwartet, angekommen, letzte = self._gruppe_stand(top)
        if not erwartet:
            return False
        if self.gruppen_aktiv.get(top):
            return True
        if angekommen >= erwartet:
            return False
        return jetzt().timestamp() - letzte < GRUPPE_RUHE_MAX_S

    def _wuensche_je_datei(self) -> dict[str, tuple[dict[str, Any], str]]:
        """Pfad im Eingang -> ``(Wunsch, Schlüssel)`` für alle Dateien mit einem Wunsch außer ``auto`` (das ist das bisherige Einsortieren)."""
        aus: dict[str, tuple[dict[str, Any], str]] = {}
        for rel, v in self.vorgaben.items():
            w = v.get("wunsch") if isinstance(v, dict) else None
            if w and w.get("ziel") != "auto":
                aus[rel] = (w, v.get("gruppe") or rel)
        return aus

    def _bereite(self, scan: list[ScanEintrag], ids: set[str] | None, sofort: bool) -> list[ScanEintrag]:
        aus = []
        for e in scan:
            z = self.eintraege[e.name]
            if ids is not None and z.id not in ids:
                continue
            if sofort:
                aus.append(e)
            elif z.status in ("blockiert", "teilweise"):
                # liegt geblieben: nur wieder anfassen, wenn sich etwas geändert hat oder Tobias es verlangt
                if ids is not None or z.signatur != z.sig_bei_block:
                    aus.append(e)
            elif self._ist_bereit(e):
                aus.append(e)
        return aus

    # --- Durchlauf starten --------------------------------------------------------------------------

    async def starte_durchlauf(self, eintrag_ids: list[str] | None = None, sofort: bool = False) -> dict[str, Any]:
        """Stößt einen Durchlauf an (Vertrag W, Nr. 30). Er läuft im Hintergrund und meldet sich als Ereignis."""
        if self.laeuft:
            if eintrag_ids:
                self._nachholen = (self._nachholen or set()) | set(eintrag_ids)
            if sofort:
                self._sofort_naechster = True
            return {"gestartet": False, "laeuft_bereits": True, "eintraege": 0}
        self.laeuft = True
        try:
            try:
                scan = await self.hub.hass.async_add_executor_job(scan_eingang, self.pfade.eingang)
            except OSError as err:
                raise TobiboxFehler("medien_nicht_erreichbar") from err
            ids = set(eintrag_ids) if eintrag_ids is not None else None
            self._zustaende_aktualisieren(scan, sofort=sofort)
            if ids is not None:
                bekannt = {z.id for z in self.eintraege.values()}
                if not ids <= bekannt:
                    raise TobiboxFehler("eintrag_nicht_gefunden")
            bereit = self._bereite(scan, ids, sofort)
            self.geprueft_am = jetzt_iso()
        except BaseException:
            self.laeuft = False
            raise
        self._task = self.hub.hass.async_create_background_task(self._durchlauf(scan, bereit), "tobibox_eingang")
        self.hub.emit("eingang", "geaendert", {})
        return {"gestartet": True, "laeuft_bereits": False, "eintraege": len(bereit)}

    async def durchlauf_und_warten(self, eintrag_ids: list[str] | None = None, sofort: bool = False) -> dict[str, Any]:
        """Wie ``starte_durchlauf``, wartet aber auf das Ende (Tests, Timer)."""
        erg = await self.starte_durchlauf(eintrag_ids, sofort)
        if erg["gestartet"] and self._task is not None:
            await self._task
        return erg

    @callback
    def plane_nach_upload(self) -> None:
        """20 s nach dem letzten Upload-Abschluss startet ein Durchlauf (Vertrag W, 5.9)."""
        if self._upload_abbruch is not None:
            self._upload_abbruch()

        async def los(_now: Any) -> None:
            self._upload_abbruch = None
            with contextlib.suppress(TobiboxFehler):
                await self.starte_durchlauf()

        self._upload_abbruch = self.hub.plane(UPLOAD_SAMMELZEIT_S, los)

    def _plane_nachlauf(self) -> None:
        if self._nachplan_abbruch is not None:
            self._nachplan_abbruch()
            self._nachplan_abbruch = None
        if not any(z.status == "wartet" for z in self.eintraege.values()):
            return

        async def los(_now: Any) -> None:
            self._nachplan_abbruch = None
            with contextlib.suppress(TobiboxFehler):
                await self.starte_durchlauf()

        self._nachplan_abbruch = self.hub.plane(EINGANG_NACHPLAN_S, los)

    def abbrechen(self) -> None:
        for fn in (self._nachplan_abbruch, self._upload_abbruch):
            if fn is not None:
                fn()
        self._nachplan_abbruch = self._upload_abbruch = None

    # --- Der Durchlauf -------------------------------------------------------------------------------

    async def _durchlauf(self, scan: list[ScanEintrag], bereit: list[ScanEintrag]) -> None:
        zaehler = {"eintraege": len(bereit), "folgen": 0, "serien_neu": 0, "pruefen": 0, "doppelt": 0, "blockiert": 0}
        try:
            async with self.sperre:
                await self._verarbeite(scan, bereit, zaehler)
        except Exception:
            _LOGGER.exception("Durchlauf des Eingangs fehlgeschlagen")
        finally:
            self.laeuft = False
            self.geprueft_am = jetzt_iso()
            for z in self.eintraege.values():
                if z.status == "laeuft":
                    z.status = "bereit"
            self.hub.emit("eingang", "durchlauf_fertig", {"geprueft_am": self.geprueft_am, "zaehler": zaehler})
            self.hub.emit("eingang", "geaendert", {})
            await self.speichern_sofort()
            nachholen, self._nachholen = self._nachholen, None
            sofort, self._sofort_naechster = self._sofort_naechster, False
            if nachholen or sofort:
                with contextlib.suppress(TobiboxFehler):
                    await self.starte_durchlauf(list(nachholen) if nachholen else None, sofort)
            else:
                self._plane_nachlauf()

    async def _verarbeite(self, scan: list[ScanEintrag], bereit: list[ScanEintrag], zaehler: dict[str, int]) -> None:
        hass = self.hub.hass
        if not bereit:
            return
        for e in bereit:
            self.eintraege[e.name].status = "laeuft"
            self.eintraege[e.name].hinweise = []
        self.hub.emit("eingang", "geaendert", {})
        # Ohne ffprobe gibt es keine Tags: der ganze Durchlauf bleibt liegen (11.10)
        if await hass.async_add_executor_job(ffprobe.ffprobe_pfad) is None:
            for e in bereit:
                z = self.eintraege[e.name]
                z.status = "blockiert"
                z.hinweise = [self._hinweis("ffprobe_fehlt", None)]
                zaehler["blockiert"] += 1
            return
        # --- Analysieren (Prüfung, Tags, Prüfsumme) ---
        sem = asyncio.Semaphore(4)

        async def analysiere(d: Datei) -> None:
            async with sem:
                await hass.async_add_executor_job(analysiere_datei, d)

        alle_dateien = [d for e in bereit for d in e.dateien]
        await asyncio.gather(*(analysiere(d) for d in alle_dateien))
        # --- Gruppieren und berechnen ---
        indizes = self._eingangsindizes(scan)
        gruppen = bilde_gruppen(bereit, indizes, self._wuensche_je_datei())
        # Eine blockierte Datei (Kopierschutz, defekt) hält ihre ganze Gruppe zurück (Vertrag W, 11.10). Bei Kopierschutz
        # kennt ``ffprobe`` die Tags, die Datei gehört also zu ihrem Album; eine unlesbare Datei landet in der Gruppe „ohne Album“.
        blockierte: list[Gruppe] = [g for g in gruppen if any(d.block for d in g.dateien)]
        gute = [g for g in gruppen if g not in blockierte]
        vorgaben = {k: v.get("serie_id") for k, v in self.vorgaben.items()}
        # Hinweise zu blockierten Dateien (Eintrag, Datei)
        hinweise_je_eintrag: dict[str, list[dict[str, Any]]] = {e.name: [] for e in bereit}
        # Upload-Gruppe, in der Dateien fehlen (30 Minuten Ruhe oder „sofort“): einsortiert wird, was da ist, „bitte ansehen“
        for e in bereit:
            erwartet, angekommen, _letzte = self._gruppe_stand(e.name)
            z = self.eintraege[e.name]
            z.gruppe_unvollstaendig = bool(erwartet) and angekommen < erwartet
            if z.gruppe_unvollstaendig:
                hinweise_je_eintrag[e.name].append(self._hinweis("gruppe_unvollstaendig", None, angekommen=angekommen, erwartet=erwartet))
                for g in gruppen:
                    if g.eintrag == e.name and g.wunsch:
                        g.merke("gruppe_unvollstaendig")
        for g in blockierte:
            for d in g.dateien:
                if d.block:
                    hinweise_je_eintrag[g.eintrag].append(self._hinweis(d.block, d.rel))
                    zaehler["blockiert"] += 1
        # --- Doppelte (Prüfsumme): vor dem Berechnen, damit eine Gruppe mit einer Datei übrig eine Datei-Folge wird ---
        kandidaten = {d.sha: (self.index[d.sha]["p"], self.index[d.sha]["s"]) for g in gute for d in g.dateien if d.sha and d.sha in self.index}
        im_index = await hass.async_add_executor_job(self._index_treffer_alle, kandidaten) if kandidaten else set()
        gesehen: dict[str, Datei] = {}
        doppelte_je_eintrag: dict[str, list[Datei]] = {e.name: [] for e in bereit}
        for g in sorted(gute, key=lambda g: (g.eingangsindex, natuerlicher_schluessel(g.dateien[0].rel))):
            rest = []
            for d in g.dateien:
                if d.sha and (d.sha in im_index or d.sha in gesehen):
                    d.doppelt = True
                    doppelte_je_eintrag[g.eintrag].append(d)
                else:
                    if d.sha:
                        gesehen[d.sha] = d
                    rest.append(d)
            if len(rest) != len(g.dateien) and rest:
                g.merke("teilweise_doppelt")
            g.dateien = rest
        gute = [g for g in gute if g.dateien]
        for g in gute:
            berechne_gruppe(g, vorgaben)
            vergebe_namen(g)
        # --- Serien bestimmen und einsortieren ---
        await self.hub.medien._stelle_geprueft_sicher()
        ergebnisse: dict[str, list[dict[str, Any]]] = {e.name: [] for e in bereit}
        verschoben_je_eintrag: dict[str, int] = {e.name: 0 for e in bereit}
        await self._sortiere_ein(gute, ergebnisse, verschoben_je_eintrag, hinweise_je_eintrag, zaehler)
        # --- Doppelte in den Papierkorb ---
        for name, liste in doppelte_je_eintrag.items():
            for d in liste:
                try:
                    await hass.async_add_executor_job(self._doppeltes_wegraeumen, d)
                except OSError as err:
                    _LOGGER.error("Doppeltes %s nicht in den Papierkorb gelegt: %s", d.pfad, err)
                    hinweise_je_eintrag[name].append(self._hinweis("verschieben_fehlgeschlagen", d.rel))
                    continue
                zaehler["doppelt"] += 1
                hinweise_je_eintrag[name].append(self._hinweis("doppelt", d.rel))
        # --- Abschluss je Eintrag: Reste, Status, Protokoll, Ereignisse ---
        for e in bereit:
            await self._schliesse_eintrag(e, ergebnisse[e.name], hinweise_je_eintrag[e.name], zaehler)
        self.hub.emit("medien", "papierkorb_geaendert", {})

    def _eingangsindizes(self, scan: list[ScanEintrag]) -> dict[str, int]:
        zustand = [self.eintraege[e.name] for e in scan if e.name in self.eintraege]
        zustand.sort(key=lambda z: (parse_iso(z.zuerst_gesehen) or jetzt(), natuerlicher_schluessel(z.name)))
        return {z.name: i for i, z in enumerate(zustand)}

    def _hinweis(self, code: str, datei: str | None, **mehr: Any) -> dict[str, Any]:
        return {"code": code, "datei": datei, "text": self.hub.t(f"hinweis_{code}", datei=datei or "", folge=datei or "", **mehr)}

    # --- Einsortieren ------------------------------------------------------------------------------------

    async def _sortiere_ein(
        self,
        gruppen: list[Gruppe],
        ergebnisse: dict[str, list[dict[str, Any]]],
        verschoben: dict[str, int],
        hinweise: dict[str, list[dict[str, Any]]],
        zaehler: dict[str, int],
    ) -> None:
        medien = self.hub.medien
        # Serienschlüssel (11.5): norm(name) von Anzeigename oder Ordnername einer vorhandenen normalen Serie
        vorhandene: dict[str, list[Any]] = {}
        for info in medien.serien.values():
            if not info.serie.wie_normal or info.serie.einzeln:  # in einen Einzeltitel kommt nichts Neues (Vertrag W, 14.2)
                continue
            for k in {norm(info.serie.name), norm(info.ordner)}:
                vorhandene.setdefault(k, []).append(info)
        je_serie: dict[str, dict[str, Any]] = {}
        for g in sorted(gruppen, key=lambda g: g.sortier):
            ziel_id: str | None = None
            neue_serie_key: str | None = None
            w = g.wunsch
            if w is not None and w["ziel"] in ("neu", "einzeln"):
                # der Wunsch gilt vor den Tags: eine neue Serie, die **nie** mit einer vorhandenen zusammengeführt wird
                einzeln = w["ziel"] == "einzeln"
                eintrag = je_serie.setdefault(
                    f"neu:{'e' if einzeln else 'w'}:{g.wunsch_schluessel}",
                    {"id": None, "neu": True, "name": g.serie_name, "gruppen": [], "schwach": [], "wunsch": w, "einzeln": einzeln},
                )
                eintrag["gruppen"].append(g)
                continue
            if g.vorgabe_serie_id:
                if g.vorgabe_serie_id in medien.serien and not medien.serien[g.vorgabe_serie_id].serie.einzeln:
                    ziel_id = g.vorgabe_serie_id
                    # Die Serie ist ausdrücklich gewählt (11.5 Nr. 1, V-7): „Serie geraten“ gilt dafür nicht
                    g.kennz = [c for c in g.kennz if c not in KENNZ_SERIE_GERATEN]
                    g.serie_schwach = False
                else:
                    g.merke("vorgabe_serie_fehlt")
                    hinweise[g.eintrag].append(self._hinweis("vorgabe_serie_fehlt", g.dateien[0].rel))
                    g.vorgabe_serie_id = None
            if ziel_id is None:
                schluessel = norm(g.serie_name)
                treffer = vorhandene.get(schluessel, [])
                if treffer:
                    treffer = sorted({id(t): t for t in treffer}.values(), key=lambda i: (parse_iso(i.serie.angelegt_am) or jetzt(), i.ordner))
                    ziel_id = treffer[0].serie.id
                    if len(treffer) > 1:
                        g.merke("serie_mehrdeutig")
                else:
                    neue_serie_key = schluessel
            if ziel_id is not None:
                eintrag = je_serie.setdefault(ziel_id, {"id": ziel_id, "neu": False, "gruppen": []})
            else:
                key = f"neu:{neue_serie_key}"
                eintrag = je_serie.setdefault(key, {"id": None, "neu": True, "name": g.serie_name, "gruppen": [], "schwach": []})
            eintrag["gruppen"].append(g)
            if eintrag["neu"] and g.serie_schwach:
                for c in g.kennz:
                    if c in KENNZ_SCHWACH_SERIE and c not in eintrag["schwach"]:
                        eintrag["schwach"].append(c)
        # Serien abarbeiten: eine Sperre nach der anderen, Eingang ist schon gesperrt (Reihenfolge Eingang, Serie)
        for key in sorted(je_serie, key=lambda k: (k.startswith("neu:"), k)):
            eintrag = je_serie[key]
            try:
                await self._serie_abarbeiten(eintrag, ergebnisse, verschoben, hinweise, zaehler)
            except TobiboxFehler as err:
                _LOGGER.warning("Einsortieren in eine Serie fehlgeschlagen: %s", err.code)
                for g in eintrag["gruppen"]:
                    hinweise[g.eintrag].append(self._hinweis("verschieben_fehlgeschlagen", g.dateien[0].rel))

    async def _serie_abarbeiten(
        self,
        eintrag: dict[str, Any],
        ergebnisse: dict[str, list[dict[str, Any]]],
        verschoben: dict[str, int],
        hinweise: dict[str, list[dict[str, Any]]],
        zaehler: dict[str, int],
    ) -> None:
        hass = self.hub.hass
        medien = self.hub.medien
        gruppen: list[Gruppe] = sorted(eintrag["gruppen"], key=lambda g: g.sortier)
        neu = eintrag["neu"]
        wunsch = eintrag.get("wunsch")
        doppelter_name = False
        if neu:
            name = eintrag["name"]
            ordner_wunsch, _ = dateiname_bereinigen(name, mit_endung=False, fuer_serienordner=True)
            if not ordner_wunsch:
                ordner_wunsch = "Unbenannt"
            sid = neue_id12()
            sperre_id = sid
        else:
            sperre_id = eintrag["id"]
        async with medien.sperren(sperre_id):
            try:
                if neu:
                    if wunsch and wunsch["ziel"] == "neu":
                        # ``neu`` führt nie zusammen: gibt es den Namen, heißt die Serie „… (2)“ (Vertrag W, 14.4)
                        belegt = {vergleichsschluessel(i.serie.name) for i in medien.serien.values()}
                        eindeutig = eindeutiger_name(name, belegt, mit_endung=False)
                        if len(eindeutig) > SERIE_NAME_MAX:
                            eindeutig = eindeutiger_name(name[: SERIE_NAME_MAX - 6], belegt, mit_endung=False)
                        if eindeutig != name:
                            name = eindeutig
                            doppelter_name = True
                            hinweise[gruppen[0].eintrag].append(self._hinweis("serie_name_doppelt", None, name=name))
                    ordner = await hass.async_add_executor_job(medien._lege_ordner_an, ordner_wunsch)
                    serie = Serie(id=sid, name=name[:100], typ="normal", angelegt_am=jetzt_iso(), ordner=ordner)
                    if wunsch:
                        # Art und Einzeltitel kommen aus dem Wunsch, nicht aus den Tags (14.2, 14.4)
                        serie.art, serie.art_quelle = wunsch["art"], "manuell"
                        serie.einzeln = bool(eintrag.get("einzeln"))
                        gruende = []
                    else:
                        # Art aus den Tags vorschlagen (Vertrag W, 14.2); nur für neue Einträge, ein vorhandenes ``art`` bleibt
                        serie.art, serie.art_quelle = art_vorschlag(art_dateien(gruppen))
                        gruende = list(eintrag["schwach"])
                        if serie.art_quelle == "geraten":
                            gruende.append("art_geraten")
                    if gruende:
                        serie.pruefen = True
                        serie.pruefen_gruende = gruende
                    pfad = medien.pfad_serie(ordner)
                    await hass.async_add_executor_job(schreibe_serie, pfad, serie)
                else:
                    serie, pfad = await medien._frisch(eintrag["id"])
                    ordner = pfad.name
            except (OSError, NamenErschoepft) as err:
                raise medien._fehler_schreiben(err) from err
            neue_folgen: list[tuple[Gruppe, str]] = []
            for g in gruppen:
                try:
                    endname, index_neu = await hass.async_add_executor_job(self._verschiebe_gruppe, g, pfad, serie)
                    for sha, rel, groesse in index_neu:
                        self.index_aufnehmen(sha, rel, groesse)
                except _GleicherInhalt as gleich:
                    try:
                        await hass.async_add_executor_job(self._doppeltes_wegraeumen, gleich.datei)
                    except OSError:
                        hinweise[g.eintrag].append(self._hinweis("verschieben_fehlgeschlagen", gleich.datei.rel))
                    else:
                        zaehler["doppelt"] += 1
                        hinweise[g.eintrag].append(self._hinweis("doppelt", gleich.datei.rel))
                    continue
                except (OSError, NamenErschoepft, dateien.ZielExistiert) as err:
                    _LOGGER.error("Gruppe %s nicht verschoben: %s", g.anzeige, err)
                    hinweise[g.eintrag].append(self._hinweis("verschieben_fehlgeschlagen", g.dateien[0].rel))
                    continue
                neue_folgen.append((g, endname))
            # Reihenfolge und folgen_info (11.6): neue Serie in Sortierreihenfolge, vorhandene einzeln einfügen
            zahlen_vorher = [serie.info(n).get("nummer") for n in serie.folgen]
            for g, endname in neue_folgen:
                if any(vergleichsschluessel(serie.anzeige(n)) == vergleichsschluessel(g.anzeige) for n in serie.folgen):
                    g.merke("folge_gleicher_name")
            nummern = [z for z in zahlen_vorher if isinstance(z, int)] + [g.nummer for g, _ in neue_folgen if g.nummer is not None]
            for g, _ in neue_folgen:
                if g.nummer is not None and nummern.count(g.nummer) > 1:
                    g.merke("nummer_doppelt")
            for g, endname in neue_folgen:
                info: dict[str, Any] = {"anzeige": g.anzeige[:200], "eingang_am": jetzt_iso()}  # Auswahl je Box (Design 4.4, Setzstelle a)
                if g.nummer is not None:
                    info["nummer"] = g.nummer
                if g.datum:
                    info["datum"] = g.datum
                if g.kennz:
                    info["pruefen"] = True
                    info["pruefen_gruende"] = list(g.kennz)
                pos = len(serie.folgen) if neu else einfuege_index(serie.folgen, serie.folgen_info, g.nummer)
                serie.folgen.insert(pos, endname)
                serie.folgen_info[endname] = info
            try:
                await hass.async_add_executor_job(schreibe_serie, pfad, serie)
            except OSError as err:
                raise medien._fehler_schreiben(err) from err
            if neue_folgen:
                await self._cover_uebernehmen(serie, pfad, neue_folgen)
            serie.ordner = ordner
            await medien._aktualisiere_cache(serie, ordner)
            self._dauer_merken(serie.id, neue_folgen)
            self._online_merken(serie, bool(neu), neue_folgen)
            await neu_einsortieren.rueckweg_merken(self, serie, pfad, bool(neu), neue_folgen, self._rueckweg)
            if doppelter_name:
                medien.merke_hinweis(serie, "serie_name_doppelt", name=serie.name)
            for g, endname in neue_folgen:
                tracks = len(g.dateien)
                zaehler["folgen"] += 1
                if g.kennz:
                    zaehler["pruefen"] += 1
                verschoben[g.eintrag] += tracks
                ergebnisse[g.eintrag].append(
                    {
                        "serie_id": serie.id,
                        "serie_name": serie.name,
                        "serie_neu": bool(neu),
                        "folge": endname,
                        "anzeige": g.anzeige[:200],
                        "tracks": tracks,
                        "pruefen": bool(g.kennz),
                        "pruefen_gruende": list(g.kennz),
                    }
                )
            if neu and neue_folgen:
                zaehler["serien_neu"] += 1
        self.hub.emit("medien", "serien_geaendert", {"serie_ids": [serie.id]})

    def _online_merken(self, serie: Serie, neu: bool, neue_folgen: list[tuple[Gruppe, str]]) -> None:
        """Design 5.1 Schritt 1 und 2: Schnappschuss der gesetzten Felder in den Store, Eintrag in die Schlange der Online-Suche. Legt nur
        in die Schlange und kehrt sofort zurück (der Aufrufer hält die Sperre der Serie); ein Fehler hält das Einsortieren nie auf."""
        try:
            self.hub.online.neu_einsortiert(
                serie.id,
                neu,
                {endname: {"anzeige": serie.info(endname).get("anzeige"), "nummer": serie.info(endname).get("nummer")} for _g, endname in neue_folgen},
                serie.art if neu and serie.art_quelle != "manuell" else None,  # Wunschname beim Hochladen: kein Schnappschuss für die Art (6.2)
            )
        except Exception:
            _LOGGER.exception("Online-Suche beim Einsortieren nicht angestoßen")

    def _dauer_merken(self, serie_id: str, neue_folgen: list[tuple[Gruppe, str]]) -> None:
        """Dauer, Spuren, Kapitel und Codecs der neuen Folgen aus den Proben, die ohnehin gelaufen sind (Vertrag W, 14.7: „beim Einsortieren gespeichert“);
        was fehlt, holt der Hintergrundlauf nach. Ein Fehler hier hält das Einsortieren nie auf."""
        try:
            for g, endname in neue_folgen:
                proben = [(g.zielnamen.get(d.rel, d.rel), d.pruefung.probe if d.pruefung else None) for d in g.dateien]
                self.hub.dauer.merke_aus_proben(serie_id, endname, proben)
            self.hub.dauer.anstossen([serie_id])
            self.hub.hoerkopie.neu_einsortiert(serie_id, [endname for _, endname in neue_folgen])  # Hörkopien für Neues sofort, im Hintergrund (14.8 a)
            self.hub.boxkopie.neu_einsortiert(serie_id, [endname for _, endname in neue_folgen])  # Box-Kopien für lange Einzeldateien, im Hintergrund (Auslöser 2)
        except Exception:
            _LOGGER.exception("Dauer beim Einsortieren nicht gemerkt")

    async def _cover_uebernehmen(self, serie: Serie, pfad: Path, neue_folgen: list[tuple[Gruppe, str]]) -> None:
        """Cover zum Einsortieren (Vertrag W, 14.3): ein mitgeliefertes Bild im Eingangs-Eintrag wird **kopiert**; die Datei dort folgt
        danach der Regel aus 11.10 (Papierkorb). Ein Fehler hier darf das Einsortieren nie aufhalten."""
        wurzel = self.pfade.eingang
        ordner: dict[Path, None] = {}
        for g, _ in neue_folgen:
            for d in g.dateien:
                p = d.pfad.parent
                while p != wurzel and p.is_relative_to(wurzel):  # nie der Eingang selbst: dort liegen die Dateien anderer Einträge
                    ordner[p] = None
                    p = p.parent
        try:
            await self.hub.cover.beim_einsortieren(serie, pfad, list(ordner))
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("Cover beim Einsortieren von %s nicht übernommen", serie.name)

    def _verschiebe_gruppe(self, g: Gruppe, serie_pfad: Path, serie: Serie) -> tuple[str, list[tuple[str, str, int]]]:
        """Verschiebt die Dateien einer Gruppe in den Serien-Ordner (11.11, Schritt 3).

        Läuft im Executor und fasst deshalb den Index nicht an. Gibt ``(Folgen-Name, Index-Einträge)`` zurück,
        die der Aufrufer in der Ereignisschleife aufnimmt."""
        ordner = serie_pfad.name
        if not g.ist_ordner:
            d = g.dateien[0]
            for _ in range(5):
                belegt = {vergleichsschluessel(e.name) for e in os.scandir(serie_pfad)} | {
                    vergleichsschluessel(n) for n in serie.folgen
                }
                name = eindeutiger_name(g.zielnamen[d.rel], belegt, mit_endung=True)
                # gleicher Name, gleicher Inhalt im Ziel: ein Doppeltes (Vertrag W, 11.10 (c))
                gleichnamig = next((e for e in os.scandir(serie_pfad) if vergleichsschluessel(e.name) == vergleichsschluessel(g.zielnamen[d.rel])), None)
                if gleichnamig and gleichnamig.is_file() and d.sha and gleichnamig.stat().st_size == d.groesse:
                    if ffprobe.pruefsumme(gleichnamig.path) == d.sha:
                        d.doppelt = True
                        raise _GleicherInhalt(d)
                try:
                    dateien.verschiebe_ohne_ueberschreiben(d.pfad, serie_pfad / name)
                except dateien.ZielExistiert:
                    continue
                return name, ([(d.sha, f"{ordner}/{name}", d.groesse)] if d.sha else [])
            raise dateien.ZielExistiert(g.zielnamen[d.rel])
        # Folgen-Ordner: zuerst vollständig unter _upload/<zufall>/ aufbauen, dann als Ganzes umbenennen
        staging = self.pfade.upload / dateien.zufall_hex(8)
        staging.mkdir(parents=True)
        verschoben: list[tuple[Path, Path]] = []
        try:
            for d in g.dateien:
                ziel = staging / g.zielnamen[d.rel]
                dateien.verschiebe_ohne_ueberschreiben(d.pfad, ziel)
                verschoben.append((d.pfad, ziel))
            for _ in range(5):
                belegt = {vergleichsschluessel(e.name) for e in os.scandir(serie_pfad)} | {
                    vergleichsschluessel(n) for n in serie.folgen
                }
                name = eindeutiger_name(g.folge_name, belegt, mit_endung=False)
                try:
                    dateien.verschiebe_ohne_ueberschreiben(staging, serie_pfad / name)
                    break
                except dateien.ZielExistiert:
                    continue
            else:
                raise dateien.ZielExistiert(g.folge_name)
        except BaseException:
            for quelle, ziel in reversed(verschoben):
                with contextlib.suppress(OSError):
                    os.rename(ziel, quelle)
            shutil.rmtree(staging, ignore_errors=True)
            raise
        return name, [(d.sha, f"{ordner}/{name}/{g.zielnamen[d.rel]}", d.groesse) for d in g.dateien if d.sha]

    def _doppeltes_wegraeumen(self, d: Datei) -> None:
        papierkorb_anlegen(
            self.pfade.papierkorb,
            d.pfad,
            typ="eingang",
            grund="doppelt",
            serie_id=None,
            serie_name=None,
            serie_ordner=None,
        )

    # --- Eintrag abschließen ----------------------------------------------------------------------------------

    async def _schliesse_eintrag(
        self, e: ScanEintrag, ergebnis: list[dict[str, Any]], hinweise: list[dict[str, Any]], zaehler: dict[str, int]
    ) -> None:
        hass = self.hub.hass
        z = self.eintraege[e.name]
        rueckweg = self._rueckweg.pop(e.name, None)
        if z.ergebnis:  # ein früherer Lauf hat schon einsortiert: der Rückweg kennt nur den letzten, also gilt er nicht
            rueckweg = None
        z.ergebnis = ergebnis
        z.hinweise = hinweise
        z.wunsch = self._wunsch_von_eintrag(e.name)
        z.quelle = "upload" if e.name in self.upload_quelle else "nas"
        pfad = self.pfade.eingang / e.name
        rest = await hass.async_add_executor_job(self._audio_uebrig, pfad)
        if not e.dateien:
            z.hinweise = [self._hinweis("keine_audiodateien", None)]
            z.status = "blockiert"
            zaehler["blockiert"] += 1
        elif rest:
            z.status = "teilweise" if ergebnis else "blockiert"
        elif z.gruppe_unvollstaendig:
            # alles Vorhandene ist einsortiert, aber der Upload-Gruppe fehlten Dateien: der Eintrag bleibt als „teilweise“ stehen,
            # damit eine Nachlieferung (und der Hinweis) nicht untergeht (Vertrag W, 14.4)
            z.status = "teilweise"
        else:
            z.status = "erledigt"
        if z.status == "erledigt":
            await hass.async_add_executor_job(self._raeume_rest, e)
            z.fertig_am = jetzt_iso()
            zeile = z.zu_json()
            if rueckweg:
                zeile["rueckweg"] = rueckweg
            self.protokoll.append(zeile)
            del self.protokoll[:-EINGANG_PROTOKOLL_MAX]
            self.eintraege.pop(e.name, None)
            self._benachrichtigt.discard(e.name)
            self.upload_eintraege.discard(e.name)
            self.upload_quelle.discard(e.name)
            self.vorgaben = {k: v for k, v in self.vorgaben.items() if not k.startswith(e.name + "/") and k != e.name}
        elif ergebnis:
            z.fertig_am = jetzt_iso()
        if z.status in ("blockiert", "teilweise"):
            self.upload_eintraege.discard(e.name)
            z.sig_bei_block = z.signatur
            await self._benachrichtige_blockiert(z)
        if ergebnis or z.status == "erledigt":
            self.hub.emit(
                "eingang",
                "neu_einsortiert",
                {
                    "eintrag_id": z.id,
                    "eintrag_name": z.name,
                    "ergebnis": ergebnis,
                    "hinweise": hinweise,
                    "zaehler": {
                        "folgen": len(ergebnis),
                        "serien_neu": sum(1 for r in ergebnis if r["serie_neu"]),
                        "pruefen": sum(1 for r in ergebnis if r["pruefen"]),
                        "doppelt": sum(1 for h in hinweise if h["code"] == "doppelt"),
                        "blockiert": sum(1 for h in hinweise if h["code"] in ("kopierschutz", "nicht_lesbar", "probedekodierung_fehlgeschlagen")),
                    },
                },
            )
        self.speichern()

    async def _benachrichtige_blockiert(self, z: EintragZustand) -> None:
        if z.name in self._benachrichtigt:
            return
        self._benachrichtigt.add(z.name)
        gruende = ", ".join(sorted({h["code"] for h in z.hinweise})) or "?"
        self.hub.benachrichtige(
            f"tobibox_eingang_{z.id}",
            "benachrichtigung_eingang_blockiert_titel",
            "benachrichtigung_eingang_blockiert",
            name=z.name,
            gruende=gruende,
        )

    @staticmethod
    def _audio_uebrig(pfad: Path) -> bool:
        if pfad.is_file():
            return dateien.ist_audio(pfad.name)
        if not pfad.exists():
            return False
        for _wurzel, ordner, namen in os.walk(pfad):
            ordner[:] = [o for o in ordner if not o.startswith(".")]
            if any(dateien.ist_audio(n) for n in namen):
                return True
        return False

    def _raeume_rest(self, e: ScanEintrag) -> None:
        """Nichts blockiert und nichts mehr zu sortieren: Reste in den Papierkorb, leere Ordner löschen (11.10)."""
        pfad = self.pfade.eingang / e.name
        if not pfad.exists():
            return
        if pfad.is_file():
            if dateien.ist_audio(pfad.name):  # pragma: no cover - kann nach dem Verschieben nicht vorkommen
                return
            papierkorb_anlegen(self.pfade.papierkorb, pfad, typ="eingang", grund="eingang_rest", serie_id=None, serie_name=None, serie_ordner=None)
            return
        # leere Unterordner löschen (von unten nach oben)
        for wurzel, _ordner, _namen in os.walk(pfad, topdown=False):
            with contextlib.suppress(OSError):
                if wurzel != str(pfad):
                    os.rmdir(wurzel)
        wichtig = [p for p in pfad.rglob("*") if p.is_file() and not p.name.startswith(".")]
        if not wichtig:
            shutil.rmtree(pfad, ignore_errors=True)  # nur Dotfiles (``._*``) oder leer: kein Papierkorb-Eintrag
            return
        papierkorb_anlegen(self.pfade.papierkorb, pfad, typ="eingang", grund="eingang_rest", serie_id=None, serie_name=None, serie_ordner=None)

    # --- Eintrag entfernen (Erweiterung v1.1, 09.11.) ---------------------------------------------------------------

    async def entferne_eintrag(self, eintrag_id: str) -> dict[str, Any]:
        """``tobibox/eingang/entfernen``: legt einen Eintrag der obersten Ebene in den Papierkorb (``typ="eingang"``, ``grund="manuell"``).

        Gedacht für Blockiertes und Defektes (Kopierschutz, nicht lesbar), das Tobias nicht von Hand löschen will.
        Während ein Durchlauf läuft, geht es nicht (``sortierung_laeuft``): Der Durchlauf hält Dateien des Eintrags offen."""
        await self._stelle_gescannt_sicher()
        if self.laeuft:
            raise TobiboxFehler("sortierung_laeuft")
        async with self.sperre:
            z = next((x for x in self.eintraege.values() if x.id == eintrag_id), None)
            if z is None:
                raise TobiboxFehler("eintrag_nicht_gefunden")
            pfad = self.pfade.eingang / z.name
            try:
                eintrag = await self.hub.hass.async_add_executor_job(self._in_den_papierkorb, pfad)
            except FileNotFoundError:
                self._eintrag_vergessen(z)
                self.hub.emit("eingang", "geaendert", {})
                raise TobiboxFehler("eintrag_nicht_gefunden") from None
            except OSError as err:
                _LOGGER.error("Eintrag %s nicht in den Papierkorb gelegt: %s", pfad, err)
                raise TobiboxFehler("medien_schreibfehler") from err
            self._eintrag_vergessen(z)
            self.speichern()
        self.hub.emit("eingang", "geaendert", {})
        self.hub.emit("medien", "papierkorb_geaendert", {})
        return {"eintrag": eintrag_fuer_seite(eintrag)}

    def _in_den_papierkorb(self, pfad: Path) -> dict[str, Any]:
        if not pfad.exists():
            raise FileNotFoundError(str(pfad))
        return papierkorb_anlegen(
            self.pfade.papierkorb, pfad, typ="eingang", grund="manuell", serie_id=None, serie_name=None, serie_ordner=None
        )

    def _eintrag_vergessen(self, z: EintragZustand) -> None:
        self.eintraege.pop(z.name, None)
        self.vorgaben = {k: v for k, v in self.vorgaben.items() if not k.startswith(z.name + "/") and k != z.name}
        self.upload_eintraege.discard(z.name)
        self.upload_quelle.discard(z.name)
        self._benachrichtigt.discard(z.name)
        self.hub.benachrichtigung_entfernen(f"tobibox_eingang_{z.id}")

    # --- „Anders einsortieren“ (Befehl 43) ------------------------------------------------------------------------

    async def neu_einsortieren(
        self, eintrag_id: str, ziel: str, art: str | None, name: str | None, serie_id: str | None, nutzer: Any = None
    ) -> dict[str, Any]:
        """``tobibox/einsortierung/neu``: siehe ``neu_einsortieren.py`` (Ablauf, Prüfungen, was bei einem Abbruch bleibt)."""
        return await neu_einsortieren.neu_einsortieren(self.hub, eintrag_id, ziel, art, name, serie_id, nutzer)

    # --- Upload (http.py) ----------------------------------------------------------------------------------------

    def registriere_upload(self, rel: str, serie_id: str | None, gruppe: str | None, wunsch: dict[str, Any] | None = None) -> None:
        """Hält Vorgaben eines hochgeladenen Eintrags fest und plant das Einsortieren.

        Ein Wunsch (Vertrag W, 14.4) steht mit der Ankunftszeit ``am`` in den persistenten Vorgaben der Datei; ohne Wunsch
        bleibt der Eintrag genau ``{"serie_id", "gruppe"}``."""
        top = rel.split("/", 1)[0]
        self.upload_eintraege.add(top)
        self.upload_quelle.add(top)
        if top in self.eintraege:
            self.eintraege[top].quelle = "upload"
        if serie_id or gruppe or wunsch:
            vorgabe: dict[str, Any] = {"serie_id": serie_id, "gruppe": gruppe}
            if wunsch:
                vorgabe["wunsch"] = dict(wunsch)
                vorgabe["am"] = jetzt_iso()
            self.vorgaben[rel] = vorgabe
        self.speichern()
        self.plane_nach_upload()
        self.hub.emit("eingang", "geaendert", {})


class _GleicherInhalt(Exception):
    """Interner Abbruch: gleichnamige Datei mit gleichem Inhalt im Ziel (ein Doppeltes)."""

    def __init__(self, datei: Datei) -> None:
        super().__init__(datei.name)
        self.datei = datei
