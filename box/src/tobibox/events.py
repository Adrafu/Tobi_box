"""Ereignisse, Befehle und Hilfstypen des Kerns.

Einziger Eigentümer dieser Typen (``docs/protocol/core-interface.md``).
Alle Werte sind unveränderlich; Feldnamen sind ASCII. Dieses Modul macht keine
Ein-/Ausgabe. ``Jetzt`` steht hier (und wird von ``clock`` wieder angeboten),
damit der Kern keine Uhr-Module importieren muss.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

ZeitQuelle = Literal["system", "rtc", "ntp", "unbekannt"]


@dataclass(frozen=True, slots=True)
class Jetzt:
    """Zeit als Parameter (Abschnitt 2)."""

    mono: float
    wall: float
    zeit_quelle: ZeitQuelle = "system"
    zeit_ok: bool = True


# --------------------------------------------------------------------------
# Hilfstypen (Abschnitt 3.8)
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Serie:
    """Eine Serie mit ihren Folgen (Datei oder Ordner) und deren Tracks.

    ``tracks`` bildet den Namen einer Folge auf die Pfade ihrer Tracks relativ zum
    Serien-Ordner ab; eine Folge aus einer Datei hat genau einen Track, nämlich
    ihren eigenen Namen. Fehlt ein Eintrag, ergänzt ``__post_init__`` ihn so
    (Entscheidung F, 05.11.).
    """

    id: str
    name: str
    typ: Literal["normal", "ueberraschung"]
    ordner: str
    folgen: tuple[str, ...]
    tracks: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    #: Dauer je Track in Sekunden, parallel zu ``tracks`` (Entscheidung I, 09.11.); ``None``: unbekannt.
    #: Fehlt der Eintrag einer Folge, ist ihre Dauer unbekannt.
    dauern: Mapping[str, tuple[float | None, ...]] = field(default_factory=dict)
    #: Folgen laut ``serie.json`` in maßgeblicher Reihenfolge, ohne die gewollt Weggelassenen (B4); leer ohne ``serie.json``
    #: (04.12., W1). ``folgen`` sind die vorhandenen, ``fehlend`` (abgeleitet) die in ``soll``, die noch nicht da sind.
    soll: tuple[str, ...] = ()
    #: Teilfolgen (W1, ``var/teilfolgen.json``): Name der Folge -> Tracks, die noch nicht da sind (gleiche Pfade wie in ``tracks``).
    #: Eine Folge ohne Eintrag ist vollständig. Bei einer Teilfolge ist ``tracks[folge]`` die **Soll-Liste** aller Tracks.
    fehlende_tracks: Mapping[str, frozenset[str]] = field(default_factory=dict)
    #: Schneller Start (``schneller-start.md`` 5.3, 6; ``core-interface.md`` 3.8, P46, P48): je Folge die Art der Box-Kopie. **Allein dieser Eintrag sagt, welche Fassung gilt:**
    #: Hat die Folge einen Eintrag, ist ``tracks[folge]`` die Liste der Stücke (Pfade ``.box/<folge>/<datei>``); ohne Eintrag spielt sie als Original (oder Ordner).
    kopie_art: Mapping[str, Literal["kapitel", "abschnitte", "tracks"]] = field(default_factory=dict)
    #: ``start_s`` je Stück (parallel zu den Stücken aus ``stuecke.json``) für **jede** Folge mit lokaler gültiger ``stuecke.json``, auch wenn gerade das Original spielt
    start_s: Mapping[str, tuple[float, ...]] = field(default_factory=dict)
    #: Kapitelnummer je Stück, nur bei ``kopie_art[folge] == "kapitel"``
    kapitel_nr: Mapping[str, tuple[int, ...]] = field(default_factory=dict)
    #: Start mit Polster (``start-polster.md`` 6.3, ``core-interface.md`` 3.8): Namen der Tracks des Originals (``quelle.tracks``), der Index ist ``quell_track``; nur bei ``kopie_art = tracks``
    #: (für jede Folge mit lokaler gültiger ``stuecke.json`` dieser Art, auch wenn das Original gilt)
    quell_tracks: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    #: je Stück der Quell-Track (Index in ``quell_tracks``) und die Position darin, parallel zu den Stücken; wie ``start_s`` für **jede** Folge mit lokaler gültiger ``stuecke.json``
    #: (bei einer Einzeldatei 0 und ``start_s``). Fehlen die Einträge, gilt ``quell_track = 0`` und ``quell_start_s = start_s``.
    quell_track: Mapping[str, tuple[int, ...]] = field(default_factory=dict)
    quell_start_s: Mapping[str, tuple[float, ...]] = field(default_factory=dict)
    #: Dateinamen der Tracks des **lokalen Originals** einer Ordner-Folge, die als Kopie (``kopie_art = tracks``) gilt; leer, wenn das Original lokal fehlt oder die Kopie nicht gilt.
    #: Offener Punkt P3: zusätzliches Feld, nicht im Vertrag 3.8; die Prüfung „Name weicht ab“ (6.4, Grenzen) braucht es.
    original_tracks: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def fehlend(self) -> tuple[str, ...]:
        """Folgen in ``soll``, die noch nicht da sind (Reihenfolge von ``soll``)."""
        da = set(self.folgen)
        return tuple(f for f in self.soll if f not in da)

    def __post_init__(self) -> None:
        fehlend = [f for f in self.folgen if f not in self.tracks]
        if fehlend:
            voll = dict(self.tracks)
            for f in fehlend:
                voll[f] = (f,)
            object.__setattr__(self, "tracks", voll)


@dataclass(frozen=True, slots=True)
class Ziel:
    """Was geholt wird (04.12., W1): Serie (Serien-Tobie, ``folge`` ``None``) oder Folge (Folgen-Tobie) mit Lesezeichen.

    Die Sitzung füllt Serie, Folge und Lesezeichen (``lesezeichen_track`` ist der **wirksame** Start: Der Lesezeichen-Ablauf, Entscheidung N,
    ist schon angewandt); ``app`` ergänzt ``ordner`` aus der gültigen Auswahl. **Gleichheit** nur über ``serie_id`` und ``folge``
    (das Lesezeichen und ``ordner`` zählen nicht)."""

    serie_id: str
    ordner: str | None = field(default=None, compare=False)
    folge: str | None = None
    lesezeichen_folge: str | None = field(default=None, compare=False)
    lesezeichen_track: int = field(default=0, compare=False)
    #: Schneller Start (P36, P47): die **gespeicherte** Position im Original (ohne Rücksprung); ``None``: kein Lesezeichen (oder abgelaufen). Die Ziel-Phase rechnet daraus
    #: nach ``stuecke.json`` das Stück k und holt k und k+1.
    lesezeichen_position_s: float | None = field(default=None, compare=False)


@dataclass(frozen=True, slots=True)
class Zeiger:
    """Resume-Zustand: Serien-Zeiger (``art="serie"``) oder Folgen-Zeiger (``art="folge"``)."""

    art: Literal["serie", "folge"]
    serie_id: str
    datei: str  # Name der Folge
    index: int | None  # Nummer der Folge in ``Serie.folgen``; ``None`` bei ``art="folge"``
    track: int
    position_s: float  # Sekunden im Track, ohne Rücksprung
    zaehler: int
    #: Wanduhr (Unix-Sekunden) der letzten Benutzung (Entscheidung N, 09.11.); ``None``: unbekannt, der Zeiger läuft nie ab
    benutzt_wall: float | None = None


@dataclass(frozen=True, slots=True)
class Zuordnung:
    typ: Literal["serie", "folge", "aktion"]
    serie_id: str | None = None
    folge: str | None = None  # Name der Folge bei ``typ="folge"``
    aktion: Literal["status", "gute_nacht"] | None = None
    #: Tobie-Name für die HA-Seite (optionales Feld ``name`` in ``config.json``, Entscheidung M7). Die Box spielt nichts
    #: danach; er zählt nicht zum Vergleich: Ein anderer Name ist keine andere Zuordnung (kein Wechsel der Wiedergabe).
    name: str | None = field(default=None, compare=False)


@dataclass(frozen=True, slots=True)
class Fenster:
    id: str
    tage: tuple[int, ...]
    von: str
    bis: str
    wirkung: Literal["leiser", "stumm"]
    grenze: int | None = None


@dataclass(frozen=True, slots=True)
class LeiseZeiten:
    zeitzone: str
    fenster: tuple[Fenster, ...]


@dataclass(frozen=True, slots=True)
class GuteNacht:
    timer_min: int
    ausblenden_s: int


@dataclass(frozen=True, slots=True)
class Konfig:
    revision: int
    liste_id: str
    zuordnungen: Mapping[str, Zuordnung]
    leise_zeiten: LeiseZeiten
    gute_nacht: GuteNacht
    #: Lesezeichen laufen nach so vielen Tagen ohne Benutzung ab; 0 = nie (Entscheidung N, 09.11.)
    lesezeichen_tage: int = 14


@dataclass(frozen=True, slots=True)
class Eintrag:
    uid: str
    art: Literal["unbekannt", "gelernt"]
    zuerst: str
    zuletzt: str
    anzahl: int
    zeit_ok: bool
    befehl_id: str | None = None


# --------------------------------------------------------------------------
# Basisklassen
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Ereignis:
    """Basis aller äußeren Ereignisse."""


@dataclass(frozen=True, slots=True)
class InternesEreignis:
    """Basis der Ereignisse zwischen Teilautomaten (verlassen den Kern nie)."""


@dataclass(frozen=True, slots=True)
class Befehl:
    """Basis aller Befehle."""


# --------------------------------------------------------------------------
# 3.1 Leser
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LeserHallo(Ereignis):
    proto: int
    fw: str
    build: str
    pn5180: str
    #: Fähigkeiten der Firmware, unverändert aus dem optionalen Feld ``caps`` (Liste durch Komma); ``""`` bei Firmware 1.x
    #: (Ein/Aus, 10.11.).
    caps: str = ""


@dataclass(frozen=True, slots=True)
class Aufgelegt(Ereignis):
    uid: str
    typ: Literal["ntag", "iso15693"]
    tonie: bool
    seq: int
    vorgang: str


@dataclass(frozen=True, slots=True)
class Gesperrt(Ereignis):
    seq: int
    vorgang: str


@dataclass(frozen=True, slots=True)
class Abgehoben(Ereignis):
    seq: int
    vorgang: str | None


@dataclass(frozen=True, slots=True)
class LeserHerzschlag(Ereignis):
    present: bool
    up_s: int
    polls: int
    hits: int
    rejected: int
    errors: int
    cycle_ms: int


@dataclass(frozen=True, slots=True)
class LeserAlarm(Ereignis):
    grund: Literal["kein_herzschlag", "getrennt", "hello_timeout", "proto_unbekannt"]


@dataclass(frozen=True, slots=True)
class LeserFehler(Ereignis):
    code: str
    detail: str
    schwere: Literal["fehler", "warnung", "hinweis"]


# --------------------------------------------------------------------------
# 3.2 Player
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TrackWechsel(Ereignis):
    """MPD spielt innerhalb der Folge mit dem nächsten Track weiter (keine Pause)."""

    serie_id: str
    datei: str
    track: int
    gen: int | None = field(default=None, compare=False)  # Generation des letzten ``Abspielen`` (``None``: nicht geprüft)


@dataclass(frozen=True, slots=True)
class FolgeZuEnde(Ereignis):
    """MPD hat den letzten Track der Folge zu Ende gespielt und gestoppt."""

    serie_id: str
    datei: str
    gen: int | None = field(default=None, compare=False)  # Generation des letzten ``Abspielen``
    #: 04.12., W1: Das letzte ``Abspielen`` hatte ``gekuerzt=True`` (Liste vor einer Lücke abgeschnitten): Das ist das Ende des vorhandenen
    #: Stücks, **nicht** das Ende der Folge (``core-interface.md`` 9, Punkt 16).
    teil: bool = False


@dataclass(frozen=True, slots=True)
class PlayerPosition(Ereignis):
    serie_id: str
    datei: str
    track: int
    position_s: float
    spielt: bool
    gen: int | None = field(default=None, compare=False)  # Generation des letzten ``Abspielen``


@dataclass(frozen=True, slots=True)
class PlayerFehler(Ereignis):
    serie_id: str | None
    datei: str | None
    art: Literal["datei_fehlt", "datei_unlesbar", "mpd_fehler"]
    detail: str


@dataclass(frozen=True, slots=True)
class PlayerVerbindung(Ereignis):
    ok: bool


# --------------------------------------------------------------------------
# 3.3 Start und Daten
# --------------------------------------------------------------------------


#: Platzhalter für „ein gesperrter Tobie lag“ (er hat keine Kennung); keine gültige Kennung eines Tobies
NEUSTART_GESPERRT = "gesperrt"


@dataclass(frozen=True, slots=True)
class GeraeteEinstellungen(Ereignis):
    lautstaerke_max: int
    lautstaerke_start: int
    lautstaerke_kopfhoerer: int
    #: Kennung des Tobies, der beim Dienst-Neustart (ohne Ausschalten) auflag, sonst ``None``
    #: (Entscheidung G, 06.11.): Er startet nicht von selbst. Lag ein gesperrter Tobie (keine Kennung),
    #: steht hier ``NEUSTART_GESPERRT``.
    neustart_uid: str | None = None


@dataclass(frozen=True, slots=True)
class KonfigGeladen(Ereignis):
    konfig: Konfig


@dataclass(frozen=True, slots=True)
class BibliothekGeladen(Ereignis):
    serien: tuple[Serie, ...]
    #: (Tobias 10.12., CR-3) ``app`` setzt es beim Verarbeiten: ein Sync läuft noch, es können weitere Stücke kommen. Im stillen Warten startet die Sitzung dann erst mit Polster.
    sync_laeuft: bool = False


@dataclass(frozen=True, slots=True)
class ResumeGeladen(Ereignis):
    zeiger: tuple[Zeiger, ...]


@dataclass(frozen=True, slots=True)
class Bereit(Ereignis):
    #: Der Frühdienst hat den Start-Ton schon entschieden (gespielt oder bewusst unterlassen); ``session`` spielt dann keinen
    #: ``start`` (Ein/Aus, 10.11.).
    fruehton: bool = False
    #: HW8 (11.11.): ``app`` erwartet gleich eine erste Strom-Messung (``[strom]`` mit echtem Treiber, nicht ``sim``). Dann wartet ``session`` mit einem beim Start liegenden
    #: Tobie höchstens ``STROM_START_WARTEN_S`` ab ``Bereit`` auf die erste Messung; ohne Erwartung gilt „unbekannt“ sofort als „ohne Strom“.
    strom_warten: bool = False


# --------------------------------------------------------------------------
# 3.4 Home Assistant
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class HaLernmodus(Ereignis):
    befehl_id: str
    gueltig_bis: float


@dataclass(frozen=True, slots=True)
class HaLernmodusAbbruch(Ereignis):
    befehl_id: str
    gueltig_bis: float


@dataclass(frozen=True, slots=True)
class HaSyncAnstossen(Ereignis):
    befehl_id: str
    gueltig_bis: float


@dataclass(frozen=True, slots=True)
class HaUpdateAnstossen(Ereignis):
    befehl_id: str
    version: str
    gueltig_bis: float
    #: Git-Commit der Marke (``mqtt-v1.md`` 3.7, 10.12.); ``ha`` hat Form und Pflicht geprüft
    commit: str = ""


@dataclass(frozen=True, slots=True)
class AuswahlNeu(Ereignis):
    """``ha`` hat eine neue, gültige Auswahl von ``tobibox/auswahl`` angenommen (``core-interface.md`` 3.4, 01.12.). Geht an ``app``,
    nicht an den Kern. ``auswahl`` ist die geprüfte ``auswahl.Auswahl``."""

    revision: int
    liste_id: str
    auswahl: Any


@dataclass(frozen=True, slots=True)
class LoeschenBestaetigen(Ereignis):
    """Der Box-Befehl ``loeschen_bestaetigen`` ist bei ``ha`` eingetroffen (``mqtt-v1.md`` 3.7, 01.12.). Geht an ``app``, nicht an den Kern.

    # AW3-Annahme: ``befehl_id`` und ``gueltig_bis`` kommen zu den drei Feldern des Vertrags dazu (mit Standardwerten), damit ``app``
    Ablaufzeit und ``zeit_ok`` wie bei den anderen Befehlen prüfen kann (der Befehl läuft nicht durch ``idle``)."""

    revision: int
    bytes: int
    anzahl: int
    befehl_id: str = ""
    gueltig_bis: float = float("inf")


@dataclass(frozen=True, slots=True)
class HaVerbindung(Ereignis):
    ok: bool


@dataclass(frozen=True, slots=True)
class Bestaetigt(Ereignis):
    id: str
    grund: str
    zuletzt: str
    art: Literal["unbekannt", "gelernt"]


# --------------------------------------------------------------------------
# 3.5 Bedienung und Kopfhörer
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Hauptknopf(Ereignis):
    art: Literal["kurz", "lang"]


@dataclass(frozen=True, slots=True)
class Weiter(Ereignis):
    pass


@dataclass(frozen=True, slots=True)
class Zurueck(Ereignis):
    pass


@dataclass(frozen=True, slots=True)
class LautstaerkeDrehen(Ereignis):
    delta: int


@dataclass(frozen=True, slots=True)
class Kopfhoerer(Ereignis):
    steckt: bool


@dataclass(frozen=True, slots=True)
class KopfhoererLesbar(Ereignis):
    """Der Schaltkontakt der Buchse ist nicht (mehr) lesbar (``lesbar=False``) oder wieder lesbar (Entscheidung P, 09.11.).

    Solange er nicht lesbar ist, gilt die Kopfhörer-Grenze (Gehörschutz). ``lesbar=False`` kommt auch beim Start, wenn die
    erste Messung scheitert."""

    lesbar: bool


# --------------------------------------------------------------------------
# 3.6 Strom, Netz, Sync, Update
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LaderGeaendert(Ereignis):
    am_lader: bool
    #: Wer den Wert meldet (Ein/Aus, 10.11.): ``pisugar-server`` (``power``) oder der Leser (Zeile ``LADER``).
    quelle: Literal["pisugar", "leser"] = "pisugar"


@dataclass(frozen=True, slots=True)
class AkkuStand(Ereignis):
    prozent: int


@dataclass(frozen=True, slots=True)
class AkkuTiefstand(Ereignis):
    """Akku kritisch leer, Box nicht am Lader. ``notregel=True`` (Ladeschutz, 02.12.): kritisch leer trotz Strom am Eingang bei aktiver
    Notregel; ``idle`` wertet es dann auch am Strom aus (``core-interface.md`` 9 Punkt 15)."""

    notregel: bool = False


@dataclass(frozen=True, slots=True)
class AkkuWarnung(Ereignis):
    """Der Akku ist ohne Strom am Eingang auf ``warnung_prozent`` gefallen (Entscheidung Z, zweite Stufe, 11.11.): einmal, dann erst wieder
    nach Hysterese. ``idle`` gibt den Ton ``akku_warnung`` und die Akku-Anzeige aus; das Hörspiel läuft weiter.

    ``notregel=True`` (Ladeschutz, 02.12.): bei aktiver Notregel auch am Strom; ``idle`` wertet es dann trotz Lader aus."""

    notregel: bool = False


@dataclass(frozen=True, slots=True)
class HerunterfahrenFehlgeschlagen(Ereignis):
    """Der Befehl ``Herunterfahren`` hat nicht gewirkt (09.11., Befund B1).

    ``simuliert=False``: ``systemctl poweroff`` bzw. PiSugar hat einen Fehler gemeldet (``detail``); ``idle`` verlässt
    ``herunterfahren``, zählt neu und meldet den Fehler an HA. ``simuliert=True``: Mac, das Herunterfahren wurde nur
    protokolliert; ``idle`` kehrt nach ``SIMULATION_RUECKKEHR_S`` in den normalen Zustand zurück (kein Fehler, kein Hinweis)."""

    detail: str = ""
    simuliert: bool = False


@dataclass(frozen=True, slots=True)
class NetzKlasse(Ereignis):
    klasse: Literal["home", "hotspot", "offline"]


@dataclass(frozen=True, slots=True)
class SyncGestartet(Ereignis):
    pass


@dataclass(frozen=True, slots=True)
class SyncFertig(Ereignis):
    neu: int
    geloescht: int  # 01.12.: rsync **und** Aufräumen (Auswahl je Box)
    weggelassen: int = 0  # 01.12.: Einträge, die wegen des Vorrangs nicht passten (übersprungen und streng weggelassen)


@dataclass(frozen=True, slots=True)
class SyncAbgebrochen(Ereignis):
    grund: str
    geloescht: int = 0  # 01.12.: was der Lauf bis zum Abbruch gelöscht hat (``app`` liest dann die Bibliothek neu)


@dataclass(frozen=True, slots=True)
class ZielHolen(Ereignis):
    """Was mit dem Holen **dieses** Ziels geschieht (04.12., W1; ``core-interface.md`` 3.6): Antwort auf eine Anfrage mit Ziel (``SyncBedarf``,
    ``SyncStarten``). Von ``app`` oder intern von ``idle`` (Ablehnung). ``folge`` ist ``None`` bei einem Serien-Ziel.

    ``laeuft``: die Ziel-Phase des Syncs hat begonnen. ``vorgemerkt``: Ein Lauf ist in einer Phase ohne Abbruch, die Ziel-Phase folgt gleich.
    ``ende``: genau eins beim Verlassen der Ziel-Phase, ``grund`` ist ``None`` bei „fertig“, sonst der Grund."""

    serie_id: str
    folge: str | None
    stand: Literal["laeuft", "vorgemerkt", "ende"]
    grund: str | None = None


@dataclass(frozen=True, slots=True)
class UpdateGestartet(Ereignis):
    """``update.json`` zeigt ``laeuft`` (Box-Update, ``core-interface.md`` Punkt 17): Zielversion und -commit."""

    version: str
    commit: str = ""


@dataclass(frozen=True, slots=True)
class UpdateZustand(Ereignis):
    """Der Zustand aus ``update.json`` (Box-Update, 10.12.), von ``update`` gelesen: beim Start (vor ``Bereit``) und bei jedem Wechsel.

    **Nicht im Vertrag** (Abweichung, ``core-interface.md`` Punkt 17 nennt nur ``UpdateGestartet`` und ``SelbsttestErgebnis``): Ein Dienst, der in ``testing`` neu
    startet, sah nie ein ``UpdateGestartet``, ``laeuft`` -> ``failed`` hat keine Prüfung, und ``testing`` dauert über das Prüfergebnis hinaus. Erst dieses Ereignis
    sagt dem Kern, wann ``laeuft``/``testing`` anfangen und enden. ``version`` ist die laufende Version, ``ziel`` die Zielversion, ``fehlgeschlagen`` die
    gemerkten fehlgeschlagenen Versionen."""

    zustand: Literal["ok", "laeuft", "testing", "zurueck", "failed"]
    version: str
    ziel: str | None = None
    rueckfall: bool = False
    grund: str | None = None
    fehlgeschlagen: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SelbsttestErgebnis(Ereignis):
    bestanden: bool
    grund: str | None = None


# --------------------------------------------------------------------------
# 3.7 Zeit
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Takt(Ereignis):
    pass


@dataclass(frozen=True, slots=True)
class TonFolgeEnde(Ereignis):
    """Die Tonspur ist leer: der letzte Ton einer Folge ist zu Ende, ein pausiertes Hörspiel läuft wieder (``app``, Entscheidung L).
    ``idle`` wartet darauf nach ``akku_leer``, bevor es ausblendet (Entscheidung Z, 11.11.)."""


@dataclass(frozen=True, slots=True)
class ZeitquelleGeaendert(Ereignis):
    quelle: ZeitQuelle
    vertrauenswuerdig: bool


# --------------------------------------------------------------------------
# 3.9 Interne Ereignisse
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SitzungGeaendert(InternesEreignis):
    zustand: str
    figur_liegt: bool
    spielt: bool
    serie_id: str | None
    #: 04.12., W1: Die Sitzung wartet auf Medien (Holen läuft); für ``idle`` ist das „belegt“.
    wartet_medien: bool = False
    #: Start mit Polster (``start-polster.md`` 4.2): stille Frist am Ende (Lücke unter 5 s): kein Ring ``laedt``, aber für ``idle`` belegt.
    leise_luecke: bool = False
    #: Lücke ohne Netz (``docs/designs/luecke-ohne-netz.md`` 4.2, T1): stilles Warten am Ende ohne Holen. ``luecke_still_seit``: ``mono`` seines Beginns; ``idle`` zählt es höchstens 30 min als belegt.
    luecke_still: bool = False
    luecke_still_seit: float | None = None


@dataclass(frozen=True, slots=True)
class SyncBedarf(InternesEreignis):
    """``session`` -> ``idle`` (12.11.): Eine Zuordnung zeigt auf eine Serie oder Folge, die in der lokalen Bibliothek fehlt.
    ``idle`` entscheidet nach den Regeln des Syncs, ob daraus ein ``SyncStarten`` wird."""

    grund: Literal["konfig_neu", "ziel_fehlt"]
    #: Nur bei ``ziel_fehlt`` (Runde 4, CB-4; 04.12., W1: jetzt ``Ziel``, bisher ``(serie_id, folge)``): das Ziel, das fehlt. ``app`` entscheidet damit
    #: nach 5.5, ob ein Lauf etwas holen kann. Zählt nicht zum Vergleich (wie ``Zuordnung.name``): bestehende Aufrufer und Tests bleiben gültig.
    #: ``idle`` nimmt auch das alte Paar ``(serie_id, folge)`` an.
    ziel: Ziel | None = field(default=None, compare=False)


@dataclass(frozen=True, slots=True)
class AktionAusgeloest(InternesEreignis):
    aktion: Literal["status", "gute_nacht"]
    vorgang: str


@dataclass(frozen=True, slots=True)
class LernenGeaendert(InternesEreignis):
    aktiv: bool


@dataclass(frozen=True, slots=True)
class StummBeginnt(InternesEreignis):
    pass


@dataclass(frozen=True, slots=True)
class StummEndet(InternesEreignis):
    pass


@dataclass(frozen=True, slots=True)
class GrenzeGesetzt(InternesEreignis):
    name: str
    prozent: int | None


@dataclass(frozen=True, slots=True)
class LautstaerkeGeaendert(InternesEreignis):
    wirksam: int


@dataclass(frozen=True, slots=True)
class GuteNachtEnde(InternesEreignis):
    pass


@dataclass(frozen=True, slots=True)
class AusschaltenAusblenden(InternesEreignis):
    """Hauptknopf lang bei laufendem Hörspiel (Entscheidung Y, 11.11.): ``idle`` bittet die Sitzung, ``dauer_s`` lang auszublenden.
    Danach folgt ``HerunterfahrenAngefordert``."""

    dauer_s: float


@dataclass(frozen=True, slots=True)
class HerunterfahrenAngefordert(InternesEreignis):
    grund: Literal["leerlauf", "hauptknopf", "akku_tiefstand"]


@dataclass(frozen=True, slots=True)
class DienstEndet(InternesEreignis):
    """Der Dienst wird beendet (SIGTERM). Pausieren und Zeiger sichern, **kein** ``Herunterfahren``."""


# --------------------------------------------------------------------------
# 4. Befehle
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LautstaerkeSetzen(Befehl):
    prozent: int
    grenze: int


@dataclass(frozen=True, slots=True)
class AusgangWaehlen(Befehl):
    ausgang: Literal["lautsprecher", "kopfhoerer"]


@dataclass(frozen=True, slots=True)
class Abspielen(Befehl):
    serie_id: str
    ordner: str
    datei: str  # Name der Folge
    tracks: tuple[str, ...]  # Pfade der Tracks relativ zu ``ordner``, in Reihenfolge
    track: int
    position_s: float  # im Track, mit Rücksprung
    vorgang: str | None = None
    #: Wiedergabe-Generation, von der Sitzung bei jedem ``Abspielen`` um 1 erhöht; der Player
    #: trägt sie in ``PlayerPosition``, ``TrackWechsel`` und ``FolgeZuEnde`` ein. Gehört nicht
    #: zum Vergleich (Tests prüfen sie gezielt).
    gen: int = field(default=0, compare=False)
    #: 04.12., W1: Die Liste ist vor einer Lücke abgeschnitten (Teilfolge, solange geholt wird); der Player setzt dann ``FolgeZuEnde.teil``.
    gekuerzt: bool = False


@dataclass(frozen=True, slots=True)
class Pausieren(Befehl):
    grund: Literal[
        "abgehoben",
        "folgenende",
        "knopf",
        "stumm",
        "gute_nacht",
        "leser_unbekannt",
        "fehler",
        "herunterfahren",
    ]


@dataclass(frozen=True, slots=True)
class ZeigerSpeichern(Befehl):
    art: Literal["serie", "folge"]
    serie_id: str
    datei: str
    index: int | None
    track: int
    position_s: float
    grund: Literal[
        "pause", "folgenende", "trackwechsel", "zurueck", "figurwechsel", "periodisch", "herunterfahren"
    ]
    #: Wanduhr (Unix-Sekunden) der Benutzung; ``None``, wenn die Uhr unsicher ist (Entscheidung N, 09.11.).
    #: Zählt beim Vergleich zweier Befehle nicht mit (Tests vergleichen den Zeiger, nicht die Uhrzeit).
    wall: float | None = field(default=None, compare=False)


@dataclass(frozen=True, slots=True)
class TonSpielen(Befehl):
    ton: Literal[
        "start",
        "unbekannt",
        "fehler",
        "hinweis",
        "lernen_beginn",
        "lernen_ende",
        "akku_leer",
        "akku_warnung",
        "lader",
        "gute_nacht",
        "pruef_ok",
        "pruef_fehler",
        "holen",
        "gesperrt",
        "fehlt",
        "luecke",  # Lücke ohne Netz (F1): „Hier geht es gleich weiter.“
    ]


@dataclass(frozen=True, slots=True)
class StatusPruefen(Befehl):
    vorgang: str | None = None


@dataclass(frozen=True, slots=True)
class Melden(Befehl):
    art: Literal["unbekannt", "gelernt"]
    uid: str
    befehl_id: str | None = None


@dataclass(frozen=True, slots=True)
class EreignisSenden(Befehl):
    art: Literal["fehler", "befehl_abgelehnt"]
    daten: Mapping[str, str | int | bool | None] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ZustandMelden(Befehl):
    sitzung: str
    strom: Literal["aktiv", "leerlauf", "herunterfahren"]
    serie_id: str | None
    lernmodus: bool
    ruhe: Literal["normal", "leiser", "stumm"]
    gute_nacht: Literal["aus", "laeuft", "ausblenden"]
    figur_liegt: bool
    folge: str | None = None  # Name der aktuellen Folge (Statusfeld ``folge``, optional)
    track: int | None = None
    #: 04.12., W1: Die Sitzung wartet auf Medien und das Holen läuft (der Ring zeigt ``laedt``); ``session`` berechnet es wie ``kennzeichen``
    wartet_medien: bool = False
    #: Start mit Polster (``start-polster.md`` 4.2): stille Frist beim Warten am Ende (Zustand ``beendet``): der Ring zeigt weiter „spielt“ (T1), nicht die Pause-Anzeige
    leise_luecke: bool = False
    #: Ohne Überraschung (04.12.): der Grund des Stillseins (``still_grund`` der Sitzung); ``None`` außerhalb des Stillseins, gesetzt genau im Stillsein. Für den
    #: Ring ``still`` und das Statusfeld ``still``. ``sitzung`` bekommt keinen neuen Wert.
    #: Lücke ohne Netz (09.12.): ``luecke`` = stilles Warten (Tobie liegt, ein Teil der Folge fehlt, die Box wartet ohne Holen); ohne ``serie_id``/``folge``.
    still: Literal["ohne_zuordnung", "gesperrt", "fehlt", "luecke"] | None = None
    #: nur bei ``still="fehlt"``: das fehlende Ziel (``Ziel.serie_id``, ``Ziel.folge``; ``folge`` ist bei einem Ziel ``serie`` ``None``), für die Statuszeile in HA
    still_serie: str | None = None
    still_folge: str | None = None
    #: Folge fertig (10.12., N3-B2): die Folge ist fertig gespielt, die Box ist abgehoben (``pausiert``, kein Tobie). Nur dann wahr; Statusfeld ``folge_fertig``.
    folge_fertig: bool = False


@dataclass(frozen=True, slots=True)
class LeserPing(Befehl):
    pass


@dataclass(frozen=True, slots=True)
class SyncStarten(Befehl):
    #: ``konfig_neu`` und ``ziel_fehlt`` (12.11.): die Konfiguration oder ein aufgelegter Tobie zeigt auf Medien, die lokal fehlen
    #: ``auswahl_neu`` und ``loeschen_bestaetigt`` (01.12., Auswahl je Box): ``app`` gibt sie selbst aus
    grund: Literal["ha", "start_lader", "konfig_neu", "ziel_fehlt", "auswahl_neu", "loeschen_bestaetigt"]
    #: 04.12., W1: nur bei ``ziel_fehlt``: das Ziel, das gerade fehlt; der Lauf beginnt dann mit der Ziel-Phase. Zählt nicht zum Vergleich (wie ``SyncBedarf.ziel``):
    #: bestehende Tests, die ``SyncStarten("ziel_fehlt")`` erwarten, bleiben gültig; wer das Ziel prüft, liest ``.ziel``.
    ziel: Ziel | None = field(default=None, compare=False)


@dataclass(frozen=True, slots=True)
class SyncAbbrechen(Befehl):
    grund: Literal["akku_tiefstand", "herunterfahren"]


@dataclass(frozen=True, slots=True)
class UpdateStarten(Befehl):
    befehl_id: str
    version: str
    commit: str = ""


@dataclass(frozen=True, slots=True)
class AkkuAnzeigen(Befehl):
    """Der Ring zeigt den Ladestand ``dauer_s`` lang (Ein/Aus, 10.11.): Freigabe der Andock- und Abzieh-Anzeige durch ``idle``.

    ``idle`` gibt ihn aus, wenn die Sperre ``LADER_SPERRE_S`` frei ist; ``led`` setzt ihn um (``nachfuehrung.stufe_4``). Der Kern
    befiehlt den Ring damit nicht: Er gibt nur die Erlaubnis aus der einen Stelle, die Sperre und erste Messung kennt. ``app`` führt
    den Befehl nicht aus (kein Ausführer außer ``led``)."""

    grund: Literal["andocken", "abziehen", "akku_warnung"]
    dauer_s: float


@dataclass(frozen=True, slots=True)
class Herunterfahren(Befehl):
    grund: Literal["leerlauf", "hauptknopf", "akku_tiefstand"]


@dataclass(frozen=True, slots=True)
class Protokoll(Befehl):
    baustein: str
    ebene: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    ereignis: str
    ergebnis: str
    vorgang: str | None = None
    daten: Mapping[str, str | int | float | bool | None] = field(default_factory=dict)
