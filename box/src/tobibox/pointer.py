"""Reine Zeigerregeln (``core-interface.md``, Abschnitt 6.3, und ``data-model.md``, 3).

Keine Ein-/Ausgabe, keine Uhr. ``session`` benutzt diese Funktionen. Ein Zeiger
ist (Folge, Track, Position im Track) (Entscheidung F, 05.11.). Es gibt den
**Serien-Zeiger** (``art="serie"``, ein Zeiger je Serie) und den
**Folgen-Zeiger** (``art="folge"``, ein Zeiger je Serie und Folge).

Die Bibliothek liefert ``Serie.folgen`` nur mit vorhandenen Folgen. Hat die Serie eine Soll-Liste (``Serie.soll``, aus ``serie.json``, W1),
**rechnen alle Zeigerfunktionen in ihr** (``Zeiger.index`` zählt in ``soll``, 04.12.); ohne ``soll`` wie bisher in ``folgen``. „Fehlende Folge ->
nächste vorhandene“ ist dann: die erste vorhandene Folge ab dem Platz der fehlenden (in ``soll``). Ob eine fehlende Folge oder ein fehlender Track
als Lücke gilt, auf die gewartet wird (S4), entscheidet der Aufrufer über ``geholt`` (die Serie wird gerade geholt).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Literal

from . import kopie as kp
from .events import Serie, Zeiger

RUECKSPRUNG_S = 3.0
ZURUECK_NEU_S = 3.0
SPEICHERN_PERIODISCH_S = 30.0
#: Ist ein Zeiger unverändert, wird sein Zeitstempel erst nach dieser Zeit neu geschrieben (Entscheidung N, 09.11.)
STEMPEL_ERNEUERN_S = 3600.0
TAG_S = 86400.0

_EPS = 1e-9

Art = Literal["serie", "folge"]
Schluessel = tuple[str, str, str]


def schluessel(art: Art, serie_id: str, datei: str) -> Schluessel:
    """Schlüssel eines Zeigers im Zustand: Serien-Zeiger je Serie, Folgen-Zeiger je (Serie, Folge)."""
    return (art, serie_id, datei if art == "folge" else "")


def schluessel_von(z: Zeiger) -> Schluessel:
    return schluessel(z.art, z.serie_id, z.datei)


@dataclass(frozen=True, slots=True)
class Ort:
    """Wo ein Ziel beim Auflegen weiterspielt."""

    datei: str
    index: int
    track: int
    position_s: float
    folge_fehlte: bool = False
    track_fehlte: bool = False
    #: ``datei`` ist (noch) nicht da; nur, wenn die Serie geholt wird und die nächste Folge in ``soll`` fehlt (S4)
    noch_nicht_da: bool = False


@dataclass(frozen=True, slots=True)
class Naechste:
    """Ergebnis von ``naechste``: die Folge nach einer Folge; ``fehlt`` heißt „noch nicht da, es wird gewartet“."""

    datei: str
    index: int
    fehlt: bool = False


def folgen_von(serie: Serie) -> tuple[str, ...]:
    """Die Folgen, in denen gezählt wird (``Zeiger.index``): ``Serie.soll``, ohne ``serie.json`` die vorhandenen ``folgen``."""
    return serie.soll or serie.folgen


def track_fehlt(serie: Serie, datei: str, track: int) -> bool:
    """Steht der Track ``track`` der Folge in ``Serie.fehlende_tracks``? (Ein Track außerhalb der Liste fehlt hier nicht.)"""
    tracks = tracks_von(serie, datei)
    return 0 <= track < len(tracks) and tracks[track] in serie.fehlende_tracks.get(datei, frozenset())


def erste_vorhandene(serie: Serie, ab_index: int) -> tuple[str, int]:
    """Die erste vorhandene Folge ab dem Platz ``ab_index`` (einschließlich, zyklisch) in ``folgen_von``. ``serie.folgen`` darf nicht leer sein."""
    liste = folgen_von(serie)
    da = set(serie.folgen)
    n = len(liste)
    for k in range(n):
        j = (ab_index + k) % n
        if liste[j] in da:
            return liste[j], j
    return liste[ab_index % n], ab_index % n


def abrunden(x: float) -> float:
    """Auf 1 Nachkommastelle abrunden (nie weiter vorn als die Wirklichkeit)."""
    if not math.isfinite(x):
        return 0.0
    return math.floor(x * 10 + _EPS) / 10 if x > 0 else 0.0


def ruecksprung(position_s: float) -> float:
    """Position nach dem Rücksprung von ``RUECKSPRUNG_S``; nie unter 0."""
    return max(0.0, position_s - RUECKSPRUNG_S)


def tracks_von(serie: Serie, datei: str) -> tuple[str, ...]:
    """Track-Pfade (relativ zum Serien-Ordner) der Folge; eine Datei ist ein Track."""
    return serie.tracks.get(datei) or (datei,)


def index_am_zeiger(serie: Serie, zeiger: Zeiger | None) -> int:
    """Index der Folge, auf die der Zeiger zeigt (Fallback: Hinweis ``index``, sonst 0)."""
    liste = folgen_von(serie)
    n = len(liste)
    if zeiger is None or n == 0:
        return 0
    if zeiger.datei in liste:
        return liste.index(zeiger.datei)
    return zeiger.index if zeiger.index is not None and 0 <= zeiger.index < n else 0


def lesezeichen(serie: Serie, art: Art, folge: str | None, zeiger: Zeiger | None) -> tuple[str | None, int]:
    """Wo der Tobie weiterspielen würde: (Folge, Track) am Zeiger, **ohne** Rücksprung, Ablauf und Restregel. Die Folge kann fehlen.

    ``art="folge"``: die Folge des Ziels. ``art="serie"``: die Folge des Zeigers, ohne Zeiger die erste in ``soll``; steht die Folge des Zeigers nicht
    in ``soll``, die am Platz ``Zeiger.index``. Ein Track hinter der Liste gilt als Track 0 (wie ``ort_am_zeiger``). ``(None, 0)`` bei leerer Serie."""
    liste = folgen_von(serie)
    if art == "folge":
        datei = folge
        track = zeiger.track if zeiger is not None and zeiger.datei == folge else 0
    else:
        if not liste:
            return None, 0
        if zeiger is None:
            return liste[0], 0
        if zeiger.datei in liste:
            datei, track = zeiger.datei, zeiger.track
        else:
            datei, track = liste[index_am_zeiger(serie, zeiger)], 0
    if datei is not None and track >= len(tracks_von(serie, datei)):
        track = 0
    return datei, track


def _quell(serie: Serie, datei: str) -> tuple[Sequence[int], Sequence[float]]:
    """``quell_track`` und ``quell_start_s`` je Stück der Folge; fehlen sie (Einzeldatei, ältere Bibliothek), gilt ``quell_track = 0`` und ``quell_start_s = start_s`` (``data-model.md`` 5)."""
    qt = serie.quell_track.get(datei)
    qs = serie.quell_start_s.get(datei)
    if qt and qs:
        return qt, qs
    ss = serie.start_s.get(datei) or ()
    return (0,) * len(ss), ss


def uebertrag_grenze(serie: Serie, datei: str, track: int) -> str | None:
    """Start mit Polster 6.4 (Grenzen beim Laden): Lässt sich ein gespeicherter Zeiger auf Track ``track`` (im Original) nicht in die Kopie (``kopie_art = tracks``) übertragen?

    ``track_ausserhalb``: ``track`` >= Anzahl der ``quell_tracks``. ``name_weicht_ab``: Das Original ist lokal (``original_tracks``) und sein Name an dieser Stelle weicht von
    ``quell_tracks[track]`` ab. Sonst (auch bei jeder anderen Fassung) ``None``."""
    if serie.kopie_art.get(datei) != "tracks":
        return None
    namen = serie.quell_tracks.get(datei, ())
    if track < 0 or track >= len(namen):
        return "track_ausserhalb"
    orig = serie.original_tracks.get(datei, ())
    if track < len(orig) and orig[track] != namen[track]:
        return "name_weicht_ab"  # hinter der (halben) Liste des Originals lässt sich der Name nicht prüfen: kein Befund
    return None


def uebertrage_zeiger(serie: Serie, zeiger: Zeiger) -> Zeiger:
    """Übertrag (``schneller-start.md`` 5.6, P36; ``start-polster.md`` 6.4, T3): rechnet den **gespeicherten** Zeiger (Position im Original, ohne Rücksprung) in die Fassung der Folge um.

    Gespeichert wird immer im Original (Track und Position im Original). Hat die Folge einen Eintrag in ``kopie_art`` (Stücke): Stück k und Position darin.
    ``tracks``: k = das letzte Stück mit ``quell_track`` = Track und ``quell_start_s`` <= Position; ein Track außerhalb von ``quell_tracks`` oder ein abweichender Name des lokalen
    Originals (``uebertrag_grenze``) lässt die Folge von vorn beginnen. Einzeldatei (``kapitel``, ``abschnitte``): wie bisher (Track 0 und Position ab ``start_s`` von Stück 2;
    ein alter Zeiger in Stück-Koordinaten bleibt, P48).
    Hat sie keinen Eintrag (Original) und zeigt ein alter Zeiger auf Stück k > 0 bei einem einzelnen Track: Position = ``start_s[k]`` + Position im Stück (nur Lesen alter Zeiger); ohne ``start_s`` von vorn.
    Sonst unverändert. Zähler und Zeitstempel bleiben."""
    datei = zeiger.datei
    art = serie.kopie_art.get(datei)
    start_s = serie.start_s.get(datei) or ()
    if art == "tracks":
        if uebertrag_grenze(serie, datei, zeiger.track) is not None:
            return replace(zeiger, track=0, position_s=0.0)
        qt, qs = _quell(serie, datei)
        r = kp.stueck_im_original(qt, qs, zeiger.track, zeiger.position_s)
        return replace(zeiger, track=r[0], position_s=r[1]) if r is not None else replace(zeiger, track=0, position_s=0.0)
    if art is not None:
        if start_s and zeiger.track == 0 and len(start_s) >= 2 and zeiger.position_s >= start_s[1]:
            k, pos = kp.stueck_am_zeiger(start_s, 0, zeiger.position_s)
            return replace(zeiger, track=k, position_s=pos)
        return zeiger
    if zeiger.track > 0 and datei in serie.folgen and len(tracks_von(serie, datei)) == 1 and not serie.quell_tracks.get(datei):
        if zeiger.track < len(start_s):
            return replace(zeiger, track=0, position_s=start_s[zeiger.track] + zeiger.position_s)
        return replace(zeiger, track=0, position_s=0.0)
    return zeiger


def in_fassung(serie: Serie, datei: str, track: int, position_s: float) -> tuple[int, float]:
    """(Track, Position) im Original -> (Track, Position) in der Fassung der Folge (``uebertrage_zeiger``, ohne Rücksprung)."""
    z = uebertrage_zeiger(serie, Zeiger("serie", serie.id, datei, None, track, position_s, 0))
    return z.track, z.position_s


def im_original(serie: Serie, datei: str, track: int, position_s: float) -> tuple[int, float]:
    """Rückweg beim Speichern (``start-polster.md`` 6.4, T3): (Track, Position) in der Fassung der Folge -> (Track, Position) im Original.

    Spielt das Original (kein Eintrag in ``kopie_art``), ist es dasselbe. Stück k, Position q wird zu (``quell_track[k]``, ``quell_start_s[k]`` + q); liegt k außerhalb der
    Stücke, beginnt die Folge von vorn (Track 0, Position 0)."""
    if serie.kopie_art.get(datei) is None:
        return track, position_s
    qt, qs = _quell(serie, datei)
    r = kp.original_im_stueck(qt, qs, track, position_s)
    return r if r is not None else (0, 0.0)


def polster_s(serie: Serie, folge: str, track: int, position_s: float) -> float:
    """Das Polster (``start-polster.md`` 5.1): Spielzeit ab dem Start-Ort (``track``, ``position_s`` im Track, schon mit Rücksprung) bis vor den ersten fehlenden Track **derselben Folge**.

    Rest des Start-Tracks ``max(0, dauer - position_s)``, dann die Dauern der folgenden Tracks. Die Grenze ist ``Serie.fehlende_tracks`` (nicht ``None``):
    ein vorhandener Track ohne Dauer (``None``) zählt 0 und die Summe läuft weiter. Fehlt ab dem Start-Track bis zum Ende der Folge nichts, ist es die Summe
    bis zum Ende (ob das Polster dann erfüllt ist, sagt ``polster_erfuellt``). Bei einer Box-Kopie zählen die Stücke (ihre ``dauern``, genau). Unbekannte Folge: 0."""
    tracks = tracks_von(serie, folge)
    if not 0 <= track < len(tracks):
        return 0.0
    dauern = serie.dauern.get(folge, ())
    fehlt = serie.fehlende_tracks.get(folge, frozenset())
    summe = 0.0
    for i in range(track, len(tracks)):
        if tracks[i] in fehlt:
            break
        d = dauern[i] if i < len(dauern) else None
        if d is None:
            continue  # vorhanden, Dauer unbekannt: zählt 0
        summe += max(0.0, d - position_s) if i == track else d
    return summe


def stueck_stand(serie: Serie, folge: str) -> dict[str, str | int | bool | None]:
    """P4-B5a/b (nur Protokoll, ändert nichts): Stück-Stand der Folge für die Journal-Zeilen ``polster_wartet`` und ``teil_geladen``.

    ``fassung``: ``kopie`` (Eintrag in ``kopie_art``) oder ``original``; ``stuecke_gueltig`` und ``stuecke_fehlend`` zählen die Tracks bzw. Stücke der geltenden Fassung,
    ``erstes_fehlend`` ist das erste fehlende (nur der Dateiname, ``None`` ohne). ``original_lokal``: beim Original wahr; bei einer Kopie der Art ``tracks`` ob ein lokales Original
    gezählt wurde; bei einer Kopie einer Einzeldatei (``kapitel``, ``abschnitte``) zeigt die Serie das nicht: ``None`` (unbekannt, CR-6; ``app`` ergänzt es im Journal von der Platte,
    ebenso die Stück-Zahl der Kopie, wenn das Original gilt). ``kopie_da``: es gibt eine lokale gültige ``stuecke.json`` (auch wenn das Original gewann, Kandidat K-1)."""
    tracks = tracks_von(serie, folge)
    fehlt = serie.fehlende_tracks.get(folge, frozenset())
    erstes = next((t for t in tracks if t in fehlt), None)
    kopie = serie.kopie_art.get(folge) is not None
    return {
        "fassung": "kopie" if kopie else "original",
        "stuecke_gueltig": sum(1 for t in tracks if t not in fehlt),
        "stuecke_fehlend": sum(1 for t in tracks if t in fehlt),
        "erstes_fehlend": erstes.rsplit("/", 1)[-1] if erstes is not None else None,
        "original_lokal": (bool(serie.original_tracks.get(folge)) if serie.kopie_art.get(folge) == "tracks" else None) if kopie else True,
        "kopie_da": folge in serie.start_s,
    }


def polster_erfuellt(serie: Serie, folge: str, track: int, position_s: float, grenze_s: float) -> bool:
    """Ist das Polster erfüllt? ``polster_s`` ab ``grenze_s`` **oder** ab dem Start-Track fehlt bis zum Ende der Folge nichts (``start-polster.md`` 3, 5.1)."""
    tracks = tracks_von(serie, folge)
    fehlt = serie.fehlende_tracks.get(folge, frozenset())
    if not any(t in fehlt for t in tracks[max(track, 0):]):
        return True
    return polster_s(serie, folge, track, position_s) >= grenze_s - _EPS


def _track_und_position(serie: Serie, datei: str, zeiger: Zeiger) -> tuple[int, float, bool]:
    """(Track, Position mit Rücksprung, Track fehlte). Fehlender Track: Track 0, Position 0."""
    if zeiger.track >= len(tracks_von(serie, datei)):
        return 0, 0.0, True
    return zeiger.track, ruecksprung(zeiger.position_s), False


def ort_am_zeiger(serie: Serie, zeiger: Zeiger | None) -> Ort | None:
    """Start-Ort für ein Ziel ``serie`` (Serien-Zeiger); ``None`` bei leerer Serie."""
    liste = folgen_von(serie)
    if not serie.folgen:
        return None
    if zeiger is None:
        if liste[0] in serie.folgen:
            return Ort(liste[0], 0, 0, 0.0)
        datei, j = erste_vorhandene(serie, 0)  # die erste Folge in ``soll`` fehlt: die erste vorhandene
        return Ort(datei, j, 0, 0.0, True)
    if zeiger.datei in serie.folgen:
        track, pos, fehlte = _track_und_position(serie, zeiger.datei, zeiger)
        i = liste.index(zeiger.datei)
        if not fehlte and track_fehlt(serie, zeiger.datei, track):
            # der Track am Lesezeichen fehlt (noch): die erste vorhandene Folge nach ihm (``zeiger_folge_fehlt`` wie bei einer fehlenden Folge)
            datei, j = erste_vorhandene(serie, i + 1)
            return Ort(datei, j, 0, 0.0, True)
        return Ort(zeiger.datei, i, track, pos, False, fehlte)
    # fehlende Folge: die erste vorhandene ab dem Platz der fehlenden (``Zeiger.index`` zählt in ``soll``)
    i = index_am_zeiger(serie, zeiger)
    datei, j = erste_vorhandene(serie, i)
    return Ort(datei, j, 0, 0.0, True)


def ort_der_folge(serie: Serie, folge: str, zeiger: Zeiger | None) -> Ort | None:
    """Start-Ort für ein Ziel ``folge`` (Folgen-Zeiger); ``None``, wenn die Folge fehlt."""
    if folge not in serie.folgen:
        return None
    index = folgen_von(serie).index(folge)
    if zeiger is None:
        return Ort(folge, index, 0, 0.0)
    track, pos, fehlte = _track_und_position(serie, folge, zeiger)
    return Ort(folge, index, track, pos, False, fehlte)


def aktueller_index(serie: Serie, datei: str | None, index_hinweis: int) -> int:
    """Platz von ``datei`` in der Serie; fehlt sie, der Hinweis (begrenzt)."""
    liste = folgen_von(serie)
    n = len(liste)
    if datei is not None and datei in liste:
        return liste.index(datei)
    return max(0, min(index_hinweis, n - 1))


def springe(serie: Serie, von_index: int, delta: int) -> tuple[str, int]:
    """Folge ``delta`` Plätze weiter, zyklisch (nach der letzten Folge 1), in ``folgen_von``. Reine Rechnung: Die Folge kann fehlen
    (für den Weg über Lücken siehe ``naechste``)."""
    liste = folgen_von(serie)
    ziel = (von_index + delta) % len(liste)
    return liste[ziel], ziel


def naechste(serie: Serie, datei: str, index_hinweis: int = 0, geholt: bool = False) -> Naechste:
    """Die **eine** Funktion „nächste Folge“ (04.12., W1) über ``soll`` für Folgenende, Restregel, Lesezeichen-Ablauf, Vor und ``_player_fehler``.

    Fehlt die nächste Folge in ``soll`` und wird die Serie geholt (``geholt``): sie selbst, mit ``fehlt=True`` (S4: es wird gewartet, der Zeiger geht
    nie zurück auf Folge 1). Sonst die erste vorhandene Folge danach (wie bisher); nach der letzten Folge Folge 1. ``serie.folgen`` darf nicht leer sein."""
    liste = folgen_von(serie)
    n = len(liste)
    i = aktueller_index(serie, datei, index_hinweis)
    start = (i + 1) % n
    if geholt and liste[start] not in serie.folgen:
        return Naechste(liste[start], start, True)
    name, j = erste_vorhandene(serie, start)
    return Naechste(name, j, False)


def naechste_folge(serie: Serie, datei: str, index_hinweis: int = 0) -> tuple[str, int]:
    """Nach einem Folgenende: nächste vorhandene Folge, nach der letzten Folge 1 (ohne Warten; siehe ``naechste``)."""
    n = naechste(serie, datei, index_hinweis, False)
    return n.datei, n.index


@dataclass(frozen=True, slots=True)
class Sprung:
    """Ziel von Vor / Zurück: Folge, Track (Position ist immer 0) und Speichergrund. ``fehlt``: Track oder Folge ist noch nicht da (S4)."""

    datei: str
    index: int
    track: int
    grund: Literal["trackwechsel", "folgenende"]
    fehlt: bool = False


def weiter(serie: Serie, art: Art, datei: str, index: int, track: int, geholt: bool = False) -> Sprung | None:
    """``Weiter``: nächster Track; beim letzten Track Ziel ``serie`` -> nächste Folge,
    Ziel ``folge`` -> ``None`` (nur Hinweiston).

    Fehlt der nächste Track oder die nächste Folge: wird die Serie geholt (``geholt``), zeigt der Sprung darauf mit ``fehlt=True`` (S4); sonst
    der nächste vorhandene Track, sonst die nächste vorhandene Folge (wie bisher)."""
    tracks = tracks_von(serie, datei)
    kart = serie.kopie_art.get(datei)
    nxt_t = track + 1
    if kart in ("kapitel", "tracks"):
        nxt_t = _naechstes_kapitel(serie, datei, track)  # 6: „vor“ springt über alle Teile des Kapitels (bei ``tracks`` über alle Stücke des Quell-Tracks, ``kapitel_nr = quell_track + 1``)
    if kart == "abschnitte" and not abschnitte_sichtbar(serie, art):
        nxt_t = len(tracks)  # Abschnitte sind unsichtbar: „vor“ ist die nächste Folge
    if nxt_t < len(tracks):
        if not track_fehlt(serie, datei, nxt_t):
            return Sprung(datei, index, nxt_t, "trackwechsel")
        if geholt:
            return Sprung(datei, index, nxt_t, "trackwechsel", True)
        for t in range(nxt_t + 1, len(tracks)):
            if not track_fehlt(serie, datei, t):
                return Sprung(datei, index, t, "trackwechsel")
    if art == "folge" or not serie.folgen:
        return None
    nxt = naechste(serie, datei, index, geholt)
    return Sprung(nxt.datei, nxt.index, 0, "folgenende", nxt.fehlt)


def abschnitte_sichtbar(serie: Serie, art: Art) -> bool:
    """Lage „Abschnitte sichtbar“ (``schneller-start.md`` 6, BX16): die Serie hat nur eine Folge (wie ``folgen_von``) oder der Tobie zeigt auf genau eine Folge."""
    return art == "folge" or len(folgen_von(serie)) == 1


def _kapitel_nummern(serie: Serie, datei: str) -> tuple[int, ...]:
    return serie.kapitel_nr.get(datei) or ()


def _kapitel_anfang(nummern: Sequence[int], track: int) -> int:
    """Der erste Track des Kapitels von ``track`` (aufeinanderfolgende Stücke mit gleicher Nummer gelten als ein Kapitel, P26)."""
    t = min(track, len(nummern) - 1) if nummern else track
    while t > 0 and nummern and nummern[t - 1] == nummern[t]:
        t -= 1
    return max(0, t)


def _naechstes_kapitel(serie: Serie, datei: str, track: int) -> int:
    """Der erste Track des nächsten Kapitels; im letzten Kapitel hinter dem Ende (``len(tracks)``, dann gilt „wie heute“ beim letzten Track)."""
    nummern = _kapitel_nummern(serie, datei)
    n = len(tracks_von(serie, datei))
    if not nummern or track >= len(nummern):
        return track + 1
    t = track + 1
    while t < len(nummern) and nummern[t] == nummern[track]:
        t += 1
    return t if t < n else n


def zurueck(
    datei: str,
    index: int,
    track: int,
    position_s: float,
    *,
    serie: Serie | None = None,
    art: Art = "serie",
    abschnitt_auto: bool = False,
) -> Sprung:
    """``Zurueck``: in den ersten ``ZURUECK_NEU_S`` s und mit vorigem Track -> voriger Track,
    sonst derselbe Track von vorn (auch im ersten Track).

    Folge aus Stücken (``serie.kopie_art``, 6): ``kapitel`` rechnet je Kapitel (Position ab Kapitelanfang über alle Teile); ``abschnitte`` sichtbar: nach einem
    automatischen Wechsel (``abschnitt_auto``) gilt der Abschnitt von vorn, sonst wie oben; ``abschnitte`` unsichtbar: die ganze Folge von vorn."""
    kart = serie.kopie_art.get(datei) if serie is not None else None
    if serie is not None and kart in ("kapitel", "tracks"):  # ``tracks``: ein Quell-Track ist ein Kapitel (Start mit Polster 6.5)
        nummern = _kapitel_nummern(serie, datei)
        anfang = _kapitel_anfang(nummern, track)
        dauern = serie.dauern.get(datei, ())
        pos = position_s + sum(d or 0.0 for d in dauern[anfang:track])
        if pos < ZURUECK_NEU_S - _EPS and anfang > 0:
            return Sprung(datei, index, _kapitel_anfang(nummern, anfang - 1), "trackwechsel")
        return Sprung(datei, index, anfang, "trackwechsel")
    if serie is not None and kart == "abschnitte":
        if not abschnitte_sichtbar(serie, art):
            return Sprung(datei, index, 0, "trackwechsel")
        if abschnitt_auto:
            return Sprung(datei, index, track, "trackwechsel")
    if position_s < ZURUECK_NEU_S - _EPS and track > 0:
        return Sprung(datei, index, track - 1, "trackwechsel")
    return Sprung(datei, index, track, "trackwechsel")


def unveraendert(
    alt: Zeiger | None, art: Art, datei: str, index: int | None, track: int, position_s: float
) -> bool:
    """Gleiche Art, Folge, Index, Track und abgerundete Position."""
    return (
        alt is not None
        and alt.art == art
        and alt.datei == datei
        and alt.index == index
        and alt.track == track
        and alt.position_s == abrunden(position_s)
    )


def stempel_faellig(alt: Zeiger | None, wall: float | None) -> bool:
    """Ein unveränderter Zeiger wird trotzdem geschrieben, wenn sein Zeitstempel fehlt oder veraltet ist
    (Entscheidung N, 09.11.). Bei unsicherer Uhr (``wall=None``) nie."""
    if alt is None or wall is None:
        return False
    return alt.benutzt_wall is None or wall - alt.benutzt_wall >= STEMPEL_ERNEUERN_S


def neuer_zeiger(
    alt: Zeiger | None,
    art: Art,
    serie_id: str,
    datei: str,
    index: int | None,
    track: int,
    position_s: float,
    wall: float | None = None,
) -> Zeiger:
    """Zeiger mit abgerundeter Position und um 1 erhöhtem Zähler.

    ``wall``: Wanduhr der Benutzung (nur bei sicherer Uhr). Ohne ``wall`` bleibt der alte Zeitstempel."""
    stempel = wall if wall is not None else (alt.benutzt_wall if alt else None)
    return Zeiger(art, serie_id, datei, index, track, abrunden(position_s), (alt.zaehler if alt else 0) + 1, stempel)


def lesezeichen_alter_s(zeiger: Zeiger | None, wall: float, zeit_ok: bool) -> float | None:
    """Alter des Lesezeichens in Sekunden; ``None`` bei unsicherer Uhr, ohne Zeiger oder ohne Zeitstempel."""
    if not zeit_ok or zeiger is None or zeiger.benutzt_wall is None:
        return None
    return wall - zeiger.benutzt_wall


def lesezeichen_abgelaufen(alter_s: float | None, tage: int) -> bool:
    """Länger als ``tage`` Tage nicht benutzt (genau an der Grenze: noch nicht); ``tage=0``: nie."""
    return alter_s is not None and tage > 0 and alter_s > tage * TAG_S


def periodisch_faellig(letzte_speicherung: float, jetzt_mono: float) -> bool:
    return jetzt_mono - letzte_speicherung >= SPEICHERN_PERIODISCH_S - _EPS
