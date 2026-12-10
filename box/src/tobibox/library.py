"""Serien aus dem Medienordner (``data-model.md``, Abschnitt 5).

Liest ``medien/<ordner>/serie.json`` (nur lesen) und bildet ``events.Serie``.
Die Liste ``folgen`` ist maßgeblich; Dateien außerhalb der Liste werden nicht
gespielt, Namen ohne Datei oder Ordner werden übersprungen. Ein Ordner ohne
(gültige) ``serie.json`` wird mit dem Ordnernamen als ID gespielt, in
natürlicher Sortierung.

Eine **Folge** ist eine Audiodatei im Serien-Ordner oder ein Unterordner mit
mindestens einem Track (Entscheidung F, 05.11.). Die Tracks eines Folgen-Ordners
sind die Audiodateien direkt darin (ohne Dotfiles, gleiche Endungsliste), in
natürlicher Sortierung. ``Serie.tracks`` nennt je Folge die Track-Pfade relativ
zum Serien-Ordner: ``(name,)`` bei einer Datei, ``("Ordner/01.wav", …)`` bei
einem Folgen-Ordner.

**Teilfolgen (W1, 04.12.; ``data-model.md``, ``var/teilfolgen.json``):** Eine Ordner-Folge, von der erst ein Teil der Tracks da ist, steht mit ihrer
Soll-Liste in dieser Datei (nur lesen). Für sie ist ``Serie.tracks[folge]`` die Soll-Liste aller Tracks, ``Serie.fehlende_tracks[folge]`` nennt die
Tracks, die noch fehlen (gleiche Pfade wie in ``tracks``, also ``Ordner/01.mp3``). Eine Teilfolge ohne einen einzigen Track zählt als fehlende Folge.
Ohne Eintrag (und ohne Pfad) gilt alles wie vorher. ``Serie.soll`` ist die Reihenfolge laut ``serie.json`` ohne gewollt Weggelassene.

**Folge aus Stücken („Schneller Start“, 07.12.; ``schneller-start.md`` 5.3, ``data-model.md`` 5):** Eine Folge, die laut Auswahl (``kopien``) eine Box-Kopie ``.box/<folge>/`` hat, ist eine Folge aus
den Stücken der Kopie, wenn die Kopie **vollständig** ist **oder** das Original lokal fehlt (dann ist sie eine Teilfolge wie oben). Die Soll-Liste liest die Bibliothek **immer aus ``stuecke.json``**
(Pfade ``.box/<folge>/<datei>``), nie aus ``var/teilfolgen.json``. ``Serie.kopie_art`` hat dann einen Eintrag für die Folge, ``Serie.dauern`` ist die ``dauer_s`` der Stücke. ``Serie.start_s`` liefert die Bibliothek
für **jede** Folge mit lokaler gültiger ``stuecke.json`` (auch ohne Eintrag in ``kopie_art``, P48). Sonst gilt das Original.
"""

from __future__ import annotations

import contextvars
import json
import re
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import audiodauer
from .dauerspeicher import DauerLauf, DauerSpeicher
from . import events as ev
from . import kopie as kp
from .eventlog import logge as _logge

#: Endungen, die ein Ordner ohne ``serie.json`` als Folgen zählt (``data-model.md``, Abschnitt 5; Namen mit ``.`` am Anfang zählen nicht)
AUDIO_ENDUNGEN = frozenset({".mp3", ".m4a", ".m4b", ".aac", ".flac", ".ogg", ".opus", ".wav"})

BEKANNTE_VERSIONEN = frozenset({1})

#: Name der Zustandsdatei mit den Soll-Tracks der Teilfolgen (``var/``, neben ``dauern.json``); ``sync`` schreibt sie, die Bibliothek liest sie nur
TEILFOLGEN_DATEI = "teilfolgen.json"
TEILFOLGEN_VERSIONEN = frozenset({1})

#: Wahr, solange ``lade_bibliothek(leise=True)`` läuft: keine Protokollzeilen (nur im eigenen Kontext, keine Handler-Änderung).
_LEISE: contextvars.ContextVar[bool] = contextvars.ContextVar("tobibox_bibliothek_leise", default=False)


def logge(*args: Any, **kwargs: Any) -> None:
    if not _LEISE.get():
        _logge(*args, **kwargs)

# --------------------------------------------------------------------------
# Natürliche Sortierung (data-model.md, Abschnitt 5)
# --------------------------------------------------------------------------


natuerlicher_schluessel = kp.natuerlicher_schluessel  # steht in ``kopie`` (dort braucht ``parse_stuecke`` ihn für die Sortierung von ``quelle.tracks``); hier der alte Name


def sortiere_natuerlich(namen: list[str]) -> list[str]:
    return sorted(namen, key=natuerlicher_schluessel)


# --------------------------------------------------------------------------
# Gültigkeit
# --------------------------------------------------------------------------

#: Ordner mit diesen Anfängen sind keine Serien und keine Folgen (versteckt, Systemordner ``@eaDir``, ``#recycle``, ``$RECYCLE.BIN``)
_UNSICHTBAR = (".", "@", "#", "$")


def serien_id_gueltig(sid: object) -> bool:
    """1 bis 64 Zeichen, ohne ``/``, ohne Steuerzeichen."""
    return (
        isinstance(sid, str)
        and 1 <= len(sid) <= 64
        and "/" not in sid
        and not any(ord(c) < 32 or ord(c) == 127 for c in sid)
    )


def dateiname_gueltig(name: object) -> bool:
    return (
        isinstance(name, str)
        and name not in ("", ".", "..")
        and "/" not in name
        and "\\" not in name
        and "\x00" not in name
        and len(name.encode("utf-8", "surrogateescape")) <= 255
    )


def ist_audio(name: str) -> bool:
    """Zählt der Dateiname als Track? Nicht versteckt (kein ``.`` am Anfang), Endung aus ``AUDIO_ENDUNGEN``, gültiger Name."""
    return not name.startswith(".") and Path(name).suffix.lower() in AUDIO_ENDUNGEN and dateiname_gueltig(name)


def audio_tracks(namen: Iterable[str]) -> list[str]:
    """Die eine Regel für Tracks (R2-13): Audio-Erkennung, Ausschlüsse und natürliche Sortierung.

    Die Bibliothek benutzt sie für die Dateien eines Folgen-Ordners; ``sync`` benutzt dieselbe Funktion für die Soll-Liste der Teilfolgen
    (``--list-only`` des Ziel-Ordners und des Hauptteils), damit beide Seiten gleich zählen und sortieren."""
    return sortiere_natuerlich([n for n in namen if ist_audio(n)])


def folgen_ordner_name_gueltig(name: str) -> bool:
    """Kann ein Unterordner eine Folge sein (Ausschlüsse wie ``_ist_ordner_kandidat``, dazu gültiger Name)? Auch für die Liste von ``sync``."""
    return not name.startswith(_UNSICHTBAR) and dateiname_gueltig(name)


@dataclass(frozen=True, slots=True)
class SerieJson:
    id: str
    name: str
    typ: str
    folgen: tuple[str, ...]
    angelegt_am: str


class SerieJsonUngueltig(ValueError):
    pass


def parse_serie_json(roh: object) -> SerieJson:
    if not isinstance(roh, dict):
        raise SerieJsonUngueltig("kein Objekt")
    v = roh.get("schema_version")
    if isinstance(v, bool) or not isinstance(v, int) or v not in BEKANNTE_VERSIONEN:
        raise SerieJsonUngueltig(f"schema_version {v!r}")
    sid, name, typ, folgen, am = (roh.get(k) for k in ("id", "name", "typ", "folgen", "angelegt_am"))
    if not serien_id_gueltig(sid):
        raise SerieJsonUngueltig("id")
    if not isinstance(name, str) or not 1 <= len(name) <= 100:
        raise SerieJsonUngueltig("name")
    if typ not in ("normal", "ueberraschung"):
        raise SerieJsonUngueltig("typ")
    if not isinstance(folgen, list) or not all(dateiname_gueltig(f) for f in folgen):
        raise SerieJsonUngueltig("folgen")
    if not isinstance(am, str) or not am:
        raise SerieJsonUngueltig("angelegt_am")
    return SerieJson(sid, name, typ, tuple(folgen), am)


# --------------------------------------------------------------------------
# Bibliothek laden
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Bibliothek:
    serien: tuple[ev.Serie, ...]

    def ereignis(self) -> ev.BibliothekGeladen:
        return ev.BibliothekGeladen(self.serien)

    def serie(self, serie_id: str) -> ev.Serie | None:
        for s in self.serien:
            if s.id == serie_id:
                return s
        return None


def _ist_ordner_kandidat(p: Path) -> bool:
    """Ordner, die Serie oder Folge sein können: nicht versteckt, kein Systemordner (``@eaDir``, ``#recycle``,
    ``$RECYCLE.BIN``; 11.11., Vertrag W Abschnitt 12 reserviert nur ``_…`` und ``eingang``, die der Sync fernhält)."""
    n = p.name
    return p.is_dir() and not n.startswith(_UNSICHTBAR)


_ist_audio = ist_audio  # alter Name im Modul


def _vorhandene_dateien(ordner: Path) -> set[str]:
    try:
        return {p.name for p in ordner.iterdir() if p.is_file()}
    except OSError:
        return set()


def _folgen_ordner(ordner: Path) -> dict[str, tuple[str, ...]]:
    """Unterordner (ohne Punkt, @, # oder $ am Anfang) -> ihre Tracks als Pfade ``Ordner/Datei``.

    Ordner ohne Track stehen mit leerem Tupel drin (der Aufrufer protokolliert
    sie als ``folge_leer`` und zählt sie nicht)."""
    aus: dict[str, tuple[str, ...]] = {}
    try:
        kandidaten = [p for p in ordner.iterdir() if _ist_ordner_kandidat(p)]
    except OSError:
        return aus
    for sub in kandidaten:
        if not dateiname_gueltig(sub.name):
            continue
        try:
            namen = audio_tracks(q.name for q in sub.iterdir() if q.is_file())
        except OSError:
            namen = []
        aus[sub.name] = tuple(f"{sub.name}/{n}" for n in namen)
    return aus


def lies_teilfolgen(pfad: str | Path | None) -> dict[str, tuple[str, ...]]:
    """``var/teilfolgen.json`` lesen (nur lesen): Schlüssel ``<Serien-Ordner>/<Folge>`` -> Soll-Tracks (nur Namen, in der Reihenfolge der Datei).

    ``None``: kein Pfad, nichts wird gelesen (Aufrufer ohne Zustandsverzeichnis). Fehlt die Datei (Normalfall, keine Teilfolgen), gilt sie als leer (DEBUG). Ist sie unlesbar, kaputt oder hat sie eine unbekannte
    ``schema_version``, gilt sie auch als leer und es gibt eine WARNING (``data-model.md``); die Datei wird nicht angefasst, die nächste Quellen-Liste
    von ``sync`` schreibt sie neu. Ein Eintrag ohne Track fällt weg."""
    if pfad is None:
        return {}
    pfad = Path(pfad)
    try:
        raw = pfad.read_bytes()
    except FileNotFoundError:
        logge("library", "DEBUG", "teilfolgen_fehlt", "leer", daten={"datei": pfad.name})
        return {}
    except OSError as e:
        logge("library", "WARNING", "teilfolgen_unlesbar", "leer", daten={"datei": pfad.name, "detail": str(e)})
        return {}
    try:
        roh = json.loads(raw.decode("utf-8"))
        if not isinstance(roh, dict):
            raise ValueError("kein Objekt")
        v = roh.get("schema_version")
        if isinstance(v, bool) or not isinstance(v, int) or v not in TEILFOLGEN_VERSIONEN:
            raise ValueError(f"schema_version {v!r}")
        folgen = roh.get("folgen")
        if not isinstance(folgen, dict):
            raise ValueError("folgen")
        aus: dict[str, tuple[str, ...]] = {}
        for schluessel, namen in folgen.items():
            if not (isinstance(schluessel, str) and "/" in schluessel and isinstance(namen, list)
                    and all(dateiname_gueltig(n) for n in namen)):
                logge("library", "WARNING", "teilfolgen_eintrag", "uebersprungen", daten={"datei": pfad.name, "schluessel": str(schluessel)})
                continue  # ein ungültiger Eintrag fällt einzeln weg, die übrigen gelten
            if namen:
                aus[schluessel] = tuple(namen)
        return aus
    except (ValueError, UnicodeDecodeError) as e:
        logge("library", "WARNING", "teilfolgen_kaputt", "leer", daten={"datei": pfad.name, "grund": str(e)})
        return {}


class LadenAbgebrochen(Exception):
    """``lade_bibliothek`` wurde über ``abbruch`` beendet (Beenden des Dienstes); es wurde nichts geschrieben."""


def _pruefe_abbruch(abbruch: threading.Event | None) -> None:
    if abbruch is not None and abbruch.is_set():
        raise LadenAbgebrochen()


def _dauern(
    ordner: Path, tracks: dict[str, tuple[str, ...]], rel: str = "", lauf: DauerLauf | None = None, abbruch: threading.Event | None = None,
    fehlende: Mapping[str, frozenset[str]] | None = None,
) -> dict[str, tuple[float | None, ...]]:
    """Dauer je Track aus den Kopfdaten der Dateien (Entscheidung I, 09.11.); unbekannt ist ``None``.

    Mit ``lauf`` (``var/dauern.json``, B14) wird eine Datei mit gleicher Größe und Änderungszeit nicht geöffnet; ``rel`` ist der Serien-Ordner relativ zum Medienordner.
    ``abbruch`` wird je Track geprüft. ``fehlende`` (Teilfolgen): Tracks, die noch nicht da sind, werden nicht geöffnet; ihre Dauer ist ``None``
    (die Liste bleibt parallel zu ``tracks``)."""
    aus: dict[str, tuple[float | None, ...]] = {}
    for f, ts in tracks.items():
        dauern: list[float | None] = []
        weg = fehlende.get(f, frozenset()) if fehlende else frozenset()
        for t in ts:
            _pruefe_abbruch(abbruch)
            if t in weg:
                dauern.append(None)
            elif lauf is None:
                dauern.append(audiodauer.dauer_s(ordner / t))
            else:
                dauern.append(lauf.dauer(ordner / t, f"{rel}/{t}" if rel else t))
        aus[f] = tuple(dauern)
    return aus


def _box_namen(ordner: Path) -> frozenset[str]:
    """Namen der Kopien in ``<ordner>/.box/`` (leer, wenn es den Ordner nicht gibt)."""
    try:
        return frozenset(p.name for p in (ordner / kp.KOPIE_ORDNER).iterdir() if p.is_dir())
    except OSError:
        return frozenset()


def _kopie_dateien(ordner: Path, folge: str) -> dict[str, int]:
    """Dateien von ``.box/<folge>/`` (Pfad relativ zum Serien-Ordner -> Bytes)."""
    aus: dict[str, int] = {}
    try:
        for p in (ordner / kp.KOPIE_ORDNER / folge).iterdir():
            try:
                if p.is_file():
                    aus[kp.kopie_pfad(folge, p.name)] = p.stat().st_size
            except OSError:
                continue
    except OSError:
        pass
    return aus


def _lies_serie_json(pfad: Path, ordner_name: str) -> SerieJson | None:
    try:
        raw = pfad.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as e:
        logge("library", "ERROR", "serie_json_unlesbar", "fehler", daten={"ordner": ordner_name, "detail": str(e)})
        return None
    try:
        return parse_serie_json(json.loads(raw.decode("utf-8")))
    except (ValueError, UnicodeDecodeError) as e:
        logge("library", "ERROR", "serie_json_ungueltig", "fehler", daten={"ordner": ordner_name, "grund": str(e)})
        return None


def _serie_aus_ordner(
    ordner: Path, medien: Path, folgen_ziele: Mapping[str, frozenset[str]] | None = None,
    lauf: DauerLauf | None = None, abbruch: threading.Event | None = None,
    teilfolgen: Mapping[str, tuple[str, ...]] | None = None,
    kopien: frozenset[str] | None = None,
) -> tuple[ev.Serie, str] | None:
    """(Serie, angelegt_am) oder ``None``, wenn der Ordner nicht gespielt wird.

    ``folgen_ziele``: Serien-ID -> Folgen, die die Auswahl je Box für diese Serie holt (nur Serien, die **nur** über Folgen-Ziele in der Auswahl stehen).
    ``teilfolgen``: der Inhalt von ``var/teilfolgen.json`` (``lies_teilfolgen``), Schlüssel ``<Serien-Ordner>/<Folge>``.
    ``kopien``: die Folgen dieses Ordners, die laut gespeicherter Auswahl eine Box-Kopie haben (``AuswahlSpeicher.kopien_je_ordner``); ``None``: keine (Original)."""
    dateien = _vorhandene_dateien(ordner)
    ordner_tracks = _folgen_ordner(ordner)
    sj = _lies_serie_json(ordner / "serie.json", ordner.name)
    rel = ordner.relative_to(medien).as_posix()
    # Soll-Listen der Teilfolgen dieses Serien-Ordners: Folge -> Pfade ``Folge/Track`` (wie in ``tracks``)
    soll_tracks: dict[str, tuple[str, ...]] = {}
    for schluessel, namen in (teilfolgen or {}).items():
        kopf, _, folge = schluessel.rpartition("/")
        if kopf == rel and folge:
            soll_tracks[folge] = tuple(f"{folge}/{n}" for n in namen)

    def folge_tracks(f: str) -> tuple[tuple[str, ...], frozenset[str]] | None:
        """(Tracks, fehlende Tracks) einer Ordner-Folge oder ``None``, wenn nichts von ihr da ist (leere Teilfolge zählt als fehlend)."""
        da = ordner_tracks.get(f, ())
        if f in soll_tracks:
            vorhanden = set(da)
            if not any(t in vorhanden for t in soll_tracks[f]):
                return None
            return soll_tracks[f], frozenset(t for t in soll_tracks[f] if t not in vorhanden)
        return (da, frozenset()) if da else None

    fehlende_tracks: dict[str, frozenset[str]] = {}
    if sj is None:
        if not serien_id_gueltig(ordner.name):
            logge("library", "ERROR", "ordner_name_ungueltig", "uebersprungen", daten={"ordner": ordner.name})
            return None
        audio = [n for n in dateien if _ist_audio(n)]
        mit_tracks = [n for n in ordner_tracks if folge_tracks(n) is not None]
        for n, tr in ordner_tracks.items():
            if not tr and n not in soll_tracks:  # eine leere Teilfolge ist erwartet (der Sync holt sie gerade): keine WARNING
                logge("library", "WARNING", "folge_leer", "uebersprungen", daten={"serie": ordner.name, "folge": n})
        folgen = tuple(sortiere_natuerlich(audio + mit_tracks))
        tracks = {}
        for f in folgen:
            ft = folge_tracks(f) if f in ordner_tracks else None
            tracks[f] = ft[0] if ft is not None else (f,)
            if ft is not None and ft[1]:
                fehlende_tracks[f] = ft[1]
        return ev.Serie(
            ordner.name, ordner.name, "normal", rel, folgen, tracks, _dauern(ordner, tracks, rel, lauf, abbruch, fehlende_tracks),
            (), fehlende_tracks,
        ), ""
    gesehen: set[str] = set()
    fehlend: list[str] = []
    folgen_l: list[str] = []
    tracks: dict[str, tuple[str, ...]] = {}
    kopie_art: dict[str, str] = {}
    start_s: dict[str, tuple[float, ...]] = {}
    kapitel_nr: dict[str, tuple[int, ...]] = {}
    kopie_dauern: dict[str, tuple[float | None, ...]] = {}
    quell_tracks: dict[str, tuple[str, ...]] = {}
    quell_track: dict[str, tuple[int, ...]] = {}
    quell_start_s: dict[str, tuple[float, ...]] = {}
    original_tracks: dict[str, tuple[str, ...]] = {}
    box_namen = _box_namen(ordner)
    for f in sj.folgen:
        if f in gesehen:
            continue
        gesehen.add(f)
        st = kp.lies_stuecke(ordner / kp.KOPIE_ORDNER / f / kp.STUECKE_NAME) if f in box_namen else None
        if st is not None and ((st.kopie_art == "tracks" and f in dateien) or (st.kopie_art != "tracks" and f in ordner_tracks)):
            st = None  # ``tracks`` gehört zu einer Ordner-Folge, die übrigen Arten zu einer Einzeldatei
        if st is not None:
            start_s[f] = st.start_s  # P48: für jede Folge mit lokaler gültiger ``stuecke.json``, auch wenn das Original gilt
            quell_track[f] = st.quell_track  # Start mit Polster 6.3: für den Übertrag, den Rückweg beim Speichern und die Knöpfe
            quell_start_s[f] = st.quell_start_s
            if st.kopie_art == "tracks":
                quell_tracks[f] = st.quell_tracks
            if f in (kopien or ()):
                kdat = _kopie_dateien(ordner, f)
                fehl = frozenset(kp.fehlende_stuecke(f, st, kdat))
                # 6.3 (GB-10): Das Original einer Ordner-Folge ist lokal, wenn mindestens ein Track da ist (ein leerer Rumpf zählt nicht). Die Kopie gilt, wenn sie
                # vollständig ist **oder** das Original nicht lokal ist (dann ist sie eine Teilfolge); sonst gilt das Original.
                original_lokal = f in dateien or bool(ordner_tracks.get(f))
                if not fehl or not original_lokal:
                    if len(fehl) >= len(st.stuecke):
                        fehlend.append(f)  # kein einziges Stück da: wie eine fehlende Folge
                        continue
                    folgen_l.append(f)
                    tracks[f] = kp.stuecke_tracks(f, st)
                    if fehl:
                        fehlende_tracks[f] = fehl
                    kopie_art[f] = st.kopie_art
                    kopie_dauern[f] = st.dauern
                    if st.kopie_art in ("kapitel", "tracks"):
                        kapitel_nr[f] = st.kapitel_nr
                    ft = folge_tracks(f) if st.kopie_art == "tracks" and ordner_tracks.get(f) else None
                    if ft is not None:  # die Soll-Liste des Originals (bei einem halben Original aus ``teilfolgen.json``), so wie sie als ``tracks`` gälte
                        original_tracks[f] = tuple(t.rsplit("/", 1)[-1] for t in ft[0])
                    continue
        if f in dateien:
            folgen_l.append(f)
            tracks[f] = (f,)
        elif f in ordner_tracks and folge_tracks(f) is not None:
            folgen_l.append(f)
            tracks[f], fehl = folge_tracks(f)  # type: ignore[misc]
            if fehl:
                fehlende_tracks[f] = fehl
        elif f in ordner_tracks and f not in soll_tracks:
            logge("library", "WARNING", "folge_leer", "uebersprungen", daten={"serie": sj.id, "folge": f})
        else:
            fehlend.append(f)  # auch eine leere Teilfolge: der Sync holt sie gerade
    # Auswahl je Box (5.6, GB-19): Ein Folgen-Ziel-Ordner hat absichtlich nur einen Teil der Folgen. Fehlt eine Folge, die das Ziel nennt, bleibt es eine
    # WARNING; die übrigen (gewollt weggelassenen) Folgen ergeben höchstens eine INFO-Zeile je Serie (B4, 02.12.). Viele fehlende Folgen: eine Zeile, nicht je Folge eine.
    ziel = folgen_ziele.get(sj.id) if folgen_ziele else None
    weggelassen: list[str] = []
    if ziel is not None:
        weggelassen = [f for f in fehlend if f not in ziel]
        fehlend = [f for f in fehlend if f in ziel]
        if weggelassen:
            logge("library", "INFO", "folge_weggelassen", "uebersprungen", daten={"serie": sj.id, "anzahl": len(weggelassen)})
    if len(fehlend) == 1:
        logge("library", "WARNING", "folge_fehlt", "uebersprungen", daten={"serie": sj.id, "datei": fehlend[0]})
    elif fehlend:
        logge("library", "WARNING", "folge_fehlt", "uebersprungen",
              daten={"serie": sj.id, "anzahl": len(fehlend), "beispiele": " | ".join(fehlend[:3])})
    soll = tuple(f for f in dict.fromkeys(sj.folgen) if f not in set(weggelassen))  # Reihenfolge laut ``serie.json``, ohne gewollt Weggelassene (B4)
    dauern = _dauern(ordner, {f: t for f, t in tracks.items() if f not in kopie_art}, rel, lauf, abbruch, fehlende_tracks)  # Stücke: ``dauer_s`` aus ``stuecke.json`` (P52)
    dauern.update(kopie_dauern)
    return ev.Serie(
        # Ohne Überraschung (04.12., P7): ``typ = "ueberraschung"`` (alte Serie bis zum Löschen, Ü3) wird wie ``normal`` gelesen
        sj.id, sj.name, "normal" if sj.typ == "ueberraschung" else sj.typ, rel, tuple(folgen_l), tracks, dauern,
        soll, fehlende_tracks, kopie_art, start_s, kapitel_nr, quell_tracks, quell_track, quell_start_s, original_tracks,  # type: ignore[arg-type]
    ), sj.angelegt_am  # type: ignore[arg-type]


_JUENGSTE = datetime.max.replace(tzinfo=timezone.utc)


def _anlegezeit(text: str) -> datetime:
    """``angelegt_am`` als Zeitpunkt; ungültig oder fehlend zählt als jüngster (verliert bei doppelter ID)."""
    try:
        dt = datetime.fromisoformat(text.strip())
    except (ValueError, AttributeError):
        return _JUENGSTE
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def lade_bibliothek(
    medien: str | Path, *, leise: bool = False, folgen_ziele: Mapping[str, frozenset[str]] | None = None,
    dauern: DauerSpeicher | None = None, abbruch: threading.Event | None = None, teilfolgen: str | Path | None = None,
    kopien: Mapping[str, frozenset[str]] | None = None,
) -> Bibliothek:
    """Alle Serien im Medienordner. Fehler einzelner Ordner stoppen die anderen nicht.

    ``leise``: keine Protokollzeilen (für ``tobibox status`` und die Prüfroutine, die nur lesen).
    ``folgen_ziele``: ``AuswahlSpeicher.folgen_ziele()``; fehlende Folgen außerhalb der Ziele sind gewollt weggelassen (B4).
    ``dauern``: Zwischenspeicher ``var/dauern.json`` (B14); ohne Angabe wird jede Datei geöffnet. Geschrieben wird am Ende, nur bei Änderung und nie nach einem Abbruch.
    ``abbruch``: wird je Ordner und Track geprüft; ist es gesetzt, endet das Laden mit ``LadenAbgebrochen`` (nichts wird geschrieben).
    ``teilfolgen``: Pfad von ``var/teilfolgen.json`` (W1, nur lesen); ``None``: Ordner-Folgen gelten wie vorher als das, was im Ordner liegt.
    ``kopien``: ``AuswahlSpeicher.kopien_je_ordner()`` (Schneller Start): Serien-Ordner -> Folgen mit Box-Kopie; ``None``: keine (es gilt das Original).
    """
    if leise:
        marke = _LEISE.set(True)
        try:
            return lade_bibliothek(medien, folgen_ziele=folgen_ziele, dauern=dauern, abbruch=abbruch, teilfolgen=teilfolgen, kopien=kopien)
        finally:
            _LEISE.reset(marke)
    medien = Path(medien)
    if not medien.is_dir():
        logge("library", "ERROR", "medienordner_fehlt", "fehler", daten={"pfad": str(medien)})
        return Bibliothek(())
    lauf = dauern.beginne(logge, abbruch) if dauern is not None else None
    tf = lies_teilfolgen(teilfolgen)
    kandidaten: list[tuple[ev.Serie, str]] = []
    for ordner in sorted((p for p in medien.iterdir() if _ist_ordner_kandidat(p)),
                         key=lambda p: natuerlicher_schluessel(p.name)):
        _pruefe_abbruch(abbruch)
        try:
            e = _serie_aus_ordner(ordner, medien, folgen_ziele, lauf, abbruch, tf, (kopien or {}).get(ordner.name))
        except LadenAbgebrochen:
            raise
        except Exception as ex:  # ein kaputter Ordner stoppt die anderen nicht
            if lauf is not None:
                lauf.uebernimm(ordner.relative_to(medien).as_posix())  # sein Stand im Zwischenspeicher bleibt
            logge("library", "ERROR", "ordner_fehler", "uebersprungen",
                  daten={"ordner": ascii(ordner.name), "detail": f"{type(ex).__name__}: {ex}"})
            continue
        if e is not None:
            kandidaten.append(e)

    # Doppelte IDs: die ältere Kopie behält die ID, die jüngere wird nicht gespielt
    # (die neue ID vergibt die HA-Integration; Box schreibt nie serie.json).
    kandidaten.sort(key=lambda k: (_anlegezeit(k[1]), natuerlicher_schluessel(k[0].ordner)))
    serien: list[ev.Serie] = []
    ids: set[str] = set()
    for s, _am in kandidaten:
        if s.id in ids:
            logge("library", "ERROR", "serie_id_doppelt", "uebersprungen", daten={"serie": s.id, "ordner": s.ordner})
            continue
        ids.add(s.id)
        serien.append(s)
    serien.sort(key=lambda s: natuerlicher_schluessel(s.ordner))

    _pruefe_abbruch(abbruch)
    if lauf is not None:
        lauf.beende()  # nur bei Änderung (neu, geändert, weggefallen); ein Fehler beim Schreiben ist nie tödlich
    return Bibliothek(tuple(serien))


def lade_teil(
    medien: str | Path, ordner: str, bisher: Bibliothek, *, folgen_ziele: Mapping[str, frozenset[str]] | None = None,
    dauern: DauerSpeicher | None = None, abbruch: threading.Event | None = None, teilfolgen: str | Path | None = None,
    kopien: Mapping[str, frozenset[str]] | None = None,
) -> Bibliothek | None:
    """Teilladen (W1-3, ``spielen-waehrend-sync.md`` 6.2): nur den Ordner ``ordner`` neu lesen und in ``bisher`` tauschen.

    Gibt die ganze Bibliothek zurück. ``None``: Das geht nicht sicher (die Serien-ID kommt schon in einem anderen Ordner vor): dann gilt das volle Laden.
    ``var/dauern.json`` wird nie geschrieben; die Dauern gehen in den Speicher im Prozess (``DauerSpeicher``)."""
    medien = Path(medien)
    pfad = medien / ordner
    rest = [s for s in bisher.serien if s.ordner != ordner]
    lauf = dauern.beginne(logge, abbruch, teil=ordner) if dauern is not None else None
    neu: ev.Serie | None = None
    if _ist_ordner_kandidat(pfad):
        _pruefe_abbruch(abbruch)
        try:
            e = _serie_aus_ordner(pfad, medien, folgen_ziele, lauf, abbruch, lies_teilfolgen(teilfolgen), (kopien or {}).get(ordner))
        except LadenAbgebrochen:
            raise
        except Exception as ex:  # wie ``lade_bibliothek``: ein kaputter Ordner geht verloren, die übrigen nicht
            if lauf is not None:
                lauf.uebernimm(ordner)
            logge("library", "ERROR", "ordner_fehler", "uebersprungen",
                  daten={"ordner": ascii(ordner), "detail": f"{type(ex).__name__}: {ex}"})
            e = None
        if e is not None:
            neu = e[0]
    if neu is not None and any(s.id == neu.id for s in rest):
        return None
    _pruefe_abbruch(abbruch)
    if lauf is not None:
        lauf.beende()
    serien = rest + ([neu] if neu is not None else [])
    serien.sort(key=lambda s: natuerlicher_schluessel(s.ordner))
    return Bibliothek(tuple(serien))


def kopie_stand(medien: str | Path, serie: ev.Serie, folge: str) -> dict[str, bool | int | None]:
    """CR-6 (nur Protokoll): Stand der Folge auf der Platte, **unabhängig davon, welche Fassung gilt**: ob das Original lokal da ist (Datei, oder Ordner mit mindestens einem Track),
    wie viele Stücke der Kopie gültig bzw. fehlend sind (``None``: keine gültige ``stuecke.json``). Blockierend (``to_thread``); wirft nie."""
    try:
        ordner = Path(medien) / serie.ordner
        pfad = ordner / folge
        if pfad.is_file():
            original_lokal = True
        elif pfad.is_dir():
            original_lokal = bool(audio_tracks(q.name for q in pfad.iterdir() if q.is_file()))
        else:
            original_lokal = False
        st = kp.lies_stuecke(ordner / kp.KOPIE_ORDNER / folge / kp.STUECKE_NAME)
        if st is None:
            return {"original_lokal": original_lokal, "kopie_stuecke_gueltig": None, "kopie_stuecke_fehlend": None}
        fehl = len(kp.fehlende_stuecke(folge, st, _kopie_dateien(ordner, folge)))
        return {"original_lokal": original_lokal, "kopie_stuecke_gueltig": len(st.stuecke) - fehl, "kopie_stuecke_fehlend": fehl}
    except Exception:  # noqa: BLE001 - nur Diagnose
        return {"original_lokal": False, "kopie_stuecke_gueltig": None, "kopie_stuecke_fehlend": None}


def abspielpfad(medien: str | Path, serie: ev.Serie, datei: str) -> Path | None:
    """Pfad der Folge (Datei oder Folgen-Ordner), nur wenn sie in ``serie.folgen`` steht (sonst ``None``)."""
    if datei not in serie.folgen or not dateiname_gueltig(datei):
        return None
    return Path(medien) / serie.ordner / datei
