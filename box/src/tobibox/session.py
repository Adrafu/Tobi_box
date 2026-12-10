"""Teilautomat Wiedergabe-Sitzung (``core-interface.md``, 5.2, 6.3, 9).

Reine Funktionen: kein Zugriff auf Dateien, Netz, Uhr oder Zufall. Der
Zustand ist unveränderlich; ``step`` gibt einen neuen Zustand und die Befehle
(und internen Ereignisse) zurück.

Die Zeigerregeln (nächste Folge, Track, Rücksprung, fehlende Folge) stehen in
``pointer.py`` (Abschnitt 6.3 des Vertrags). Ein Tobie zeigt auf eine Serie
(``ziel="serie"``, Serien-Zeiger) oder auf eine einzelne Folge (``ziel="folge"``,
Folgen-Zeiger) (Entscheidung F, 05.11.).

Lernmodus wartet still (Entscheidung H, 07.11.): Ein im Lernmodus aufgelegter Tobie (mit Kennung) startet
nichts. Die Sitzung bleibt ``pausiert`` mit dem Feld ``lern_wartet_bis`` (``mono``) und wartet auf die
Zuordnung (``KonfigGeladen``), auf ``Bestaetigt`` „abgelehnt“ oder auf ``LERN_ANTWORT_FRIST_S``; danach
verhält sie sich wie bei einem normalen Auflegen. Hauptknopf, ``Weiter`` und ``Zurueck`` bewirken nichts.

Start durch Strom (HW8, 11.11.): Startet die Box mit Strom am Eingang (Schritt 1: „jeder Start mit Strom gilt als Start am Lader“, S1),
bleibt ein beim Start liegender Tobie still und ``pausiert`` wie nach einem Dienst-Neustart (Hauptknopf kurz oder neu auflegen startet).
Ein „beim Start liegender“ Tobie ist der erste, der höchstens ``START_TOBIE_FENSTER_S`` nach ``Bereit`` gemeldet wird. ``session`` führt die
Strom-Quellen selbst mit (``stromwert``, ``LaderGeaendert``). Ist der Strom beim Auflegen noch unbekannt, wartet der Tobie bis zur ersten
Messung, höchstens bis ``STROM_START_WARTEN_S`` nach ``Bereit`` (Feld ``strom_wartet_bis``); danach gilt „ohne Strom“ und er spielt.

Spielen während des Syncs (W1, 04.12.; ``docs/designs/spielen-waehrend-sync.md`` 7, ``core-interface.md`` 9 Punkt 16): Fehlt das Ziel eines aufgelegten Tobies
(Serie, Folge, Lesezeichen-Folge oder Lesezeichen-Track), wartet die Sitzung auf das Holen (``medien_ziel`` gesetzt, Zustand ``pausiert`` oder, beim
Warten auf einen Track oder eine Folge mitten im Hören, ``beendet``). Sie fragt mit ``SyncBedarf("ziel_fehlt", ziel)`` und wartet zuerst still
(Antwortfrist), bis ``ZielHolen(laeuft)`` kommt (dann Ton ``holen``, Ring ``laedt``, Frist ab dem ersten ``laeuft``). Kommt das Ziel (``BibliothekGeladen``),
spielt sie ab dem Lesezeichen; geht Holen nicht oder endet es, ohne dass etwas spielbar ist, beginnt das **Stillsein** (siehe unten). Fehlt beim Weiterspielen
der nächste Track oder die nächste Folge, wartet sie am Ende (W1-S4, ``beendet``; endet nie im Stillsein). Unter „stumm“ startet die Sitzung nie von selbst.

Start mit Polster (09.12.; ``docs/designs/start-polster.md`` 4 und 5): Eine Lücke, die von selbst am Ende entsteht (``FolgeZuEnde(teil)``, nächste Folge fehlt), bleibt ``STILLE_S`` still
(``stille_bis``, ``leise_luecke``: kein Ton, Ring „spielt“); danach ist sie laut (Ton ``holen``, Ring „lädt“) und die Box spielt erst weiter, wenn ``POLSTER_S`` Spielzeit ohne Lücke da sind.
Ebenso startet ein aufgelegter Tobie, dessen Folge geholt wird, erst mit Polster (``_start_nach_warten(polster=True)`` nur aus ``_bibliothek``, ``_polster_fehlt`` beim Auflegen). Alle Ausgänge
des Wartens (Antwortfrist, Frist, Netz, ``ZielHolen(ende)``), Hauptknopf, „stumm“, Lernmodus, ``kein_selbststart`` und der Neustart spielen ohne Polster.

Ohne Überraschung (04.12.; ``docs/designs/ohne-ueberraschung.md`` 5, ``core-interface.md`` 9 Punkt 16, Zeilen „OÜ-A1“ bis „OÜ-S18“): Es gibt keine Überraschungs-Serie
und keinen Rückfall mehr. Hat ein aufgelegter Tobie nichts Spielbares (keine Zuordnung, nicht lesbar, Hörspiel fehlt und wird nicht geholt), sagt die Box es an und ist
**still** (``still_grund``, kein eigener Modus: ``pausiert``, unter „stumm“ ``gehalten``; Ring blau pulsierend). Kommt die Zuordnung oder das Hörspiel, während der
Tobie liegt, startet es von selbst, **wenn** ``selbststart_erlaubt`` (nicht „stumm“, nicht Lernmodus, nicht ``kein_selbststart``). ``wartet_daten``: Konfiguration oder
Bibliothek sind beim Auflegen noch nicht da; entschieden wird, sobald sie da sind (D1 bis D4).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal

from . import events as ev
from . import pointer
from .events import Jetzt
from .stromwert import StromQuellen
from .volume import GRENZE_AUSBLENDEN, GRENZE_KOPFHOERER, rampe

LESER_FRIST_S = 3.0
#: Wartezeit auf die Antwort von HA, wenn im Lernmodus ein Tobie aufgelegt wird (Entscheidung H, 07.11.); läuft auf ``mono``
LERN_ANTWORT_FRIST_S = 10.0
#: HW8 (11.11.): So lange nach ``Bereit`` wartet ein beim Start liegender Tobie auf die erste Strom-Messung (``mono``); danach gilt „ohne Strom“.
#: Begründung: ``power`` und ``reader`` starten erst nach ``Bereit``; ``pisugar-server`` antwortet im Normalfall in unter 1 s. Länger als 2 s soll
#: ein Tobie, den Tobias bewusst auflegt, nicht stumm bleiben (CUJ 23: „Tobie spielt in höchstens 3 s“). Ohne Messung (Strom unbekannt, ``idle``:
#: ``STROM_UNBEKANNT_S`` = 60 s) startet er also nach 2 s wie bisher: der sichere Rückfall ist „spielen“.
STROM_START_WARTEN_S = 2.0
#: HW8: Ein Tobie, der innerhalb dieser Zeit nach ``Bereit`` zum ersten Mal gemeldet wird, gilt als „beim Start liegend“ (der Leser meldet ihn
#: gleich nach dem Start). Später aufgelegte Tobies spielen auch am Sockel sofort (CUJ 23).
START_TOBIE_FENSTER_S = 5.0
MPD_FRIST_S = 5.0
RUECKSPRUNG_S = pointer.RUECKSPRUNG_S
SPEICHERN_PERIODISCH_S = pointer.SPEICHERN_PERIODISCH_S
STUMM_AUSBLENDEN_S = 3.0
#: Ausblenden vor dem Herunterfahren per Hauptknopf lang (Entscheidung Y, 11.11.); dieselbe Grenze ``ausblenden`` wie bei „stumm“
AUSSCHALT_AUSBLENDEN_S = 2.0
#: Fehlt beim Fortsetzen bis zum Ende der ganzen Folge weniger als das, gilt die Folge als fertig gehört (Entscheidung I, 09.11.)
REST_FERTIG_S = 15.0
#: Folgen unter dieser Gesamtdauer sind von der Restregel ausgenommen (Entscheidung I, 09.11.)
REST_REGEL_MIN_FOLGE_S = 60.0
#: So weit darf ``position_s`` über der Trackdauer liegen, damit die Restregel noch gilt (falsche Dauer, B9)
REST_TOLERANZ_S = 2.0
#: Vorgabe für ``Konfig.lesezeichen_tage`` (Entscheidung N, 09.11.)
LESEZEICHEN_TAGE = 14
#: W1 (04.12.): So lange wartet die Sitzung still auf die Antwort auf ``SyncBedarf`` (``ZielHolen``): kein Ton, kein Ring (Design 4, Schritt 3)
MEDIEN_ANTWORT_FRIST_S = 5.0
#: W1: ``ZielHolen(vorgemerkt)``: die Antwortfrist wird auf so viel ab dem Auflegen verlängert (ein Lauf ist in einer Phase ohne Abbruch)
MEDIEN_VORGEMERKT_FRIST_S = 30.0
#: K3 (P2): Serie da, nur Lesezeichen-Folge oder -Track fehlt: so lange ab ``k3_seit`` wartet die Sitzung, dann die nächste vorhandene Folge (OÜ-W6).
#: Für das Warten am Ende (W1-S4) auch die Frist der Restregel (R2-5).
MEDIEN_WARTEN_S = 120.0
#: Ohne Überraschung (OÜ-D3, OÜ-D4): so lange nach dem Auflegen wartet die Sitzung still auf Konfiguration und Bibliothek, dann gilt das Ziel als fehlend
DATEN_WARTEN_S = 15.0
#: P3: Die Ansage im Stillsein (Hauptknopf) kommt höchstens so oft; die erste Ansage zählt mit
STILL_ANSAGE_ABSTAND_S = 10.0
#: W1: Der Ton ``holen`` beim Beginn des Wartens und beim Hauptknopf kommt höchstens so oft (Tobias, 04.12.)
HOLEN_TON_ABSTAND_S = 10.0
#: W1: Sicherheitsnetz im Warten: So lange ohne Fortschritt (am Ende: ohne neue Datei des Ziels; am Anfang: seit ``max(holen_seit, letzte_datei)``), dann endet das Warten
MEDIEN_NETZ_S = 600.0
#: Start mit Polster (``docs/designs/start-polster.md`` 4): So lange bleibt eine Lücke am Ende (Track oder Folge fehlt nach dem Ende von selbst) still: kein Ton, Ring „spielt“
STILLE_S = 5.0
#: Start mit Polster (5): Spielzeit ohne Lücke, die da sein muss, bevor die Box startet (am Anfang) oder nach einer lauten Lücke weiterspielt
POLSTER_S = 45.0
#: Lücke ohne Netz (``docs/designs/luecke-ohne-netz.md`` 5): Das Teilladen ohne Drosselung und die Wiederholung gelten im stillen Warten; ``idle`` zählt es höchstens so lange als belegt (T1)
LUECKE_WACH_S = 1800.0
#: Lücke ohne Netz 4.3: Gründe von ``ZielHolen(ende)``, nach denen der fehlende Teil nie kommt (das Warten am Ende endet wie ein Folgenende)
GRUENDE_KOMMT_NIE = frozenset({"nicht_auf_nas", "nicht_in_auswahl", "weggelassen", "keine_auswahl", "nicht_eingerichtet"})
_EPS = 1e-9

Modus = Literal["leer", "spielt", "pausiert", "beendet", "gehalten", "unbekannt"]


@dataclass(frozen=True, slots=True)
class Figur:
    """Die liegende Figur (auch Aktionskarten)."""

    vorgang: str
    uid: str | None  # None bei „gesperrt“
    art: Literal["serie", "unbekannt", "gesperrt", "aktion"]


@dataclass(frozen=True, slots=True)
class Zustand:
    modus: str = "leer"
    figur: Figur | None = None
    # Ziel, das für die Figur zuletzt gestartet wurde
    ziel: Literal["serie", "folge"] | None = None
    serie_id: str | None = None
    datei: str | None = None  # Name der aktuellen Folge
    index: int = 0
    track: int = 0
    position_s: float = 0.0  # im Track
    #: Schneller Start (6, P25): der letzte Wechsel zu diesem Abschnitt war automatisch (``TrackWechsel``, ``FolgeZuEnde`` mit Teil, Warten am Ende, Lücke); „zurück“ spielt ihn dann von vorn
    abschnitt_auto: bool = False
    #: Die zuletzt geladene Bibliothek, **ohne** gehaltene Fassungen (``_fassung_halten``): ``_start`` übernimmt daraus die neue Fassung der Serie (P8, CB-2)
    serien_neu: tuple[ev.Serie, ...] = ()
    # eben beendete Folge (Serie, Name), nur im Zustand ``beendet`` (für Zurück)
    ende: tuple[str, str] | None = None
    #: Folge fertig (N3-B2, ``docs/egm/folge-fertig/``): Die Folge ist natürlich zu Ende gegangen (``_folge_zu_ende``, ``_warten_ende_am_ende``). Lebt wie ``ende``:
    #: ``_ruhe`` setzt es zurück, das Auflegen (``_figur_gemeldet``) auch; ``_abgehoben`` fasst es nicht an. Gemeldet wird es nur mit Modus ``pausiert`` und ohne Tobie (``folge_fertig``).
    folge_fertig: bool = False
    konfig: ev.Konfig | None = None
    serien: tuple[ev.Serie, ...] = ()
    bibliothek_da: bool = False  # ``BibliothekGeladen`` war schon da (vorher sähe jedes Ziel „fehlend“ aus), 12.11.
    zeiger: Mapping[pointer.Schluessel, ev.Zeiger] = field(default_factory=dict)
    wirksam: int = 0
    kopfhoerer_grenze: int = 0  # bis zu den Einstellungen: nichts hörbar (Punkt 9.15)
    kopfhoerer_steckt: bool = False
    kopfhoerer_unlesbar: bool = False  # Kontakt der Buchse nicht lesbar: Kopfhörer-Grenze gilt (Entscheidung P, 09.11.)
    stumm: bool = False
    lernt: bool = False
    unbekannt_seit: float | None = None
    mpd_verloren: bool = False
    mpd_bis: float | None = None
    # (start_mono, von) beim sanften Ausblenden wegen „stumm“
    ausblenden: tuple[float, int] | None = None
    #: das Ausblenden ist das vor dem Herunterfahren (Entscheidung Y): ``AUSSCHALT_AUSBLENDEN_S`` lang, bleibt danach bei 0 stehen
    #: und endet erst mit ``HerunterfahrenAngefordert`` (Pause, Zeiger)
    ausschalten: bool = False
    letzte_speicherung: float = 0.0
    hb_abweichungen: int = 0
    nach_hallo: bool = False
    gen: int = 0  # Wiedergabe-Generation: wächst mit jedem ``Abspielen``
    # Tobie, der beim Dienst-Neustart auflag: startet nicht von selbst (Entscheidung G, 06.11.)
    neustart_uid: str | None = None
    # HW8 (11.11.): Start durch Strom. ``start_offen``: der Start-Tobie (erster Tobie nach ``Bereit``) ist noch nicht behandelt;
    # ``start_mono``: ``mono`` von ``Bereit``; ``strom``: Strom-Quellen (wie ``idle`` und ``led``); ``strom_warten``: aus ``Bereit``;
    # ``strom_wartet_bis``: der Start-Tobie liegt und wartet auf die erste Messung (``mono``), es spielt nichts.
    start_offen: bool = False
    start_mono: float = 0.0
    strom: StromQuellen = StromQuellen()
    strom_warten: bool = False
    strom_wartet_bis: float | None = None
    # Lernmodus wartet still (Entscheidung H, 07.11.): Ende der Wartefrist auf ``mono``; ``None``: wir warten nicht.
    # Der Tobie liegt (``figur``), der Zustand ist ``pausiert``, es spielt nichts.
    lern_wartet_bis: float | None = None
    # Ziel, das der wartende Tobie beim Beginn des Wartens hatte; ``None``: unbekannter Tobie (Entscheidung H, 07.11.).
    lern_ziel: ev.Zuordnung | None = None
    # --- Spielen während des Syncs (W1, 04.12.; ``core-interface.md`` 9 Punkt 16) ---
    # ``medien_ziel``: gesetzt = die Sitzung wartet auf Medien. ``medien_seit``: ``mono`` des Auflegens (für die verlängerte Antwortfrist).
    # ``medien_wartet_bis``: Ende der Antwortfrist bzw. der Frist (``mono``); ``None``: Warten ohne Frist (S4, am Ende des Vorhandenen).
    medien_ziel: ev.Ziel | None = None
    medien_seit: float | None = None
    medien_wartet_bis: float | None = None
    # ``holen``: das Ziel, das gerade geholt wird, mit ``mono`` des ersten ``laeuft`` (höchstens eins); nur ``ZielHolen(ende)`` löscht es
    holen: tuple[ev.Ziel, float] | None = None
    holen_ton_zuletzt: float | None = None  # ``mono`` des letzten Tons ``holen`` (höchstens alle ``HOLEN_TON_ABSTAND_S``)
    letzte_datei: float | None = None  # ``mono`` der letzten neuen Datei des Ziels (``BibliothekGeladen``); Sicherheitsnetz ``MEDIEN_NETZ_S``
    # --- Ohne Überraschung (04.12.; Design 5.1) ---
    still_grund: Literal["ohne_zuordnung", "gesperrt", "fehlt"] | None = None  # Grund des Stillseins; ``None``: nicht still
    still_ziel: ev.Ziel | None = None  # das fehlende Ziel bei ``fehlt``
    still_angesagt: bool = False  # Ton ``fehlt``/``unbekannt``/``gesperrt`` schon gespielt (P9); gilt, solange derselbe Tobie liegt
    still_ton_zuletzt: float | None = None  # ``mono`` der letzten Ansage (10-s-Sperre des Hauptknopfs, P3)
    aus_still: bool = False  # dieses Warten kam aus dem Stillsein und der Ton ``holen`` kam noch nicht: er kommt beim Beginn des Holens, sonst beim Start (R2-8, Ü3-B10)
    kein_selbststart: bool = False  # Tobie vom Dienst-Neustart oder Start durch Strom (P10); der Hauptknopf löscht es (OÜ-S12)
    wartet_daten: float | None = None  # ``mono`` des Auflegens: Konfiguration oder Bibliothek fehlen noch (OÜ-A3, OÜ-A6)
    daten_protokolliert: bool = False  # OÜ-D3 (``wartet_daten abgelaufen``) nur einmal ins Protokoll
    medien_art: Literal["serie_fehlt", "folge_fehlt", "nur_lesezeichen", "polster"] | None = None  # Art des fehlenden Ziels im Warten am Anfang; ``polster``: alles da bis auf das Polster (5.2)
    k3_seit: float | None = None  # ``mono``: ab hier zählen die 2 Minuten (nur ``nur_lesezeichen``)
    holen_seit: float | None = None  # ``mono``, ab dem das Warten das Holen sieht (``ZielHolen(laeuft)``): Bezug des Netzes (``max(holen_seit, letzte_datei)``)
    # --- Start mit Polster (``docs/designs/start-polster.md`` 4) ---
    stille_bis: float | None = None  # ``mono``: Ende der stillen Frist im Warten am Ende (``leise_luecke``); ``None``: keine
    polster_log: int | None = None  # zuletzt protokolliertes Polster in ganzen Sekunden (``polster_wartet``, nur bei Änderung)
    leise_luecke: bool = False  # stille Frist läuft: kein Ton, Ring „spielt“, ``wartet_medien`` falsch, für ``idle`` belegt
    # --- Lücke ohne Netz (``docs/designs/luecke-ohne-netz.md`` 4.2) ---
    luecke_still: bool = False  # stilles Warten: Warten am Ende (``beendet``, ``medien_ziel``) ohne Holen; Ring ``still``, Status ``still.grund = luecke``
    luecke_still_seit: float | None = None  # ``mono`` des Beginns des stillen Wartens dieser Lücke (T1: ``idle`` hält die Box höchstens ``LUECKE_WACH_S`` wach); neu je stillem Warten (``laeuft`` löscht es)
    luecke_angesagt: bool = False  # Ton ``luecke`` schon gespielt (einmal je Lücke, E5); zurück bei Abheben, neuem Track, geschlossener Lücke
    # --- Box-Update (``docs/designs/box-update.md`` 5.7; ``core-interface.md`` Punkt 17) ---
    update_testing: bool = False  # ``update.json`` steht auf ``testing``: keine Wiedergabe (``step`` verwirft jedes ``Abspielen``)
    update_wartet: bool = False  # ein Start wurde in ``testing`` zurückgehalten: nach dem Ende von ``testing`` startet der Tobie von selbst
    update_hinweis: str | None = None  # ``vorgang`` des Tobies, der in ``testing`` schon den Ton ``hinweis`` bekam (einmal je Tobie)


def neuer_zustand() -> Zustand:
    return Zustand()


def kennzeichen(zustand: Zustand) -> str:
    return zustand.modus


def figur_liegt(zustand: Zustand) -> bool:
    return zustand.figur is not None


def folge_fertig(zustand: Zustand) -> bool:
    """``ZustandMelden.folge_fertig``: die Folge ist fertig gespielt, die Sitzung steht nach dem Abheben in ``pausiert`` und es liegt kein Tobie (Vertrag ``core-interface.md`` 4)."""
    return zustand.folge_fertig and zustand.modus == "pausiert" and zustand.figur is None


def _antwortfrist(z: Zustand) -> bool:
    """Wartet die Sitzung noch still (Antwortfrist, das Holen läuft für dieses Ziel noch nicht)? Dann kein Ton und kein Ring (K5).

    (Früher ``_still``; umbenannt, damit es nicht mit dem Stillsein verwechselt wird, Design 5.1.)"""
    return z.medien_ziel is not None and (z.holen is None or z.holen[0] != z.medien_ziel)


def wartet_medien(zustand: Zustand) -> bool:
    """Die Sitzung wartet auf Medien **und** das Holen läuft (``ZustandMelden.wartet_medien``, ``SitzungGeaendert.wartet_medien``): Ring ``laedt``, für ``idle`` belegt.
    Nicht in der stillen Frist am Ende (``leise_luecke``, Start mit Polster 4.1): dort kein Ring ``laedt``."""
    return zustand.medien_ziel is not None and not _antwortfrist(zustand) and not zustand.leise_luecke


def wartet_auf_ziel(zustand: Zustand) -> bool:
    """Die Sitzung wartet auf Medien, die Ziel-Phase holt sie (Warten am Anfang oder am Ende) oder die stille Frist läuft: ``app`` lädt dann neue Dateien ohne Drosselung (Start mit Polster 4.3)."""
    return wartet_medien(zustand) or zustand.leise_luecke or zustand.luecke_still


def selbststart_erlaubt(z: Zustand) -> bool:
    """P8: Ein Start oder Eintritt ins Warten ohne Auflegen und ohne Tastendruck ist erlaubt: nicht „stumm“, nicht Lernmodus, nicht ``kein_selbststart``.
    „leiser“ und Gute Nacht sperren nicht (Ü6, Ü7)."""
    return not z.stumm and not z.lernt and not z.kein_selbststart


def still_info(z: Zustand) -> tuple[str | None, str | None, str | None]:
    """``(still, still_serie, still_folge)`` für ``ZustandMelden``: Serie und Folge nur bei ``fehlt`` (R2-13); im stillen Warten (Lücke ohne Netz) ``luecke``."""
    if z.luecke_still:
        return "luecke", None, None  # GH-3: nur der Grund, der Serienname kommt aus ``serie``
    if z.still_grund is None:
        return None, None, None
    if z.still_grund == "fehlt" and z.still_ziel is not None:
        return z.still_grund, z.still_ziel.serie_id, z.still_ziel.folge
    return z.still_grund, None, None


def _holt(z: Zustand, serie_id: str | None, art: str | None = None, folge: str | None = None) -> bool:
    """Wird für diesen Tobie gerade geholt (``ZielHolen(laeuft)`` ohne ``ende``)?

    Wahr nur, wenn ``holen`` ein Serien-Ziel dieser Serie ist (``folge`` ``None``) oder genau die Folge des Tobies. Ein Folgen-Ziel ``(Serie, f3)``
    zählt für einen Serien-Tobie nicht. ``art``/``folge`` sind die des Tobies; ohne Angabe die des laufenden Ziels (``z.ziel``, ``z.datei``)."""
    if serie_id is None or z.holen is None or z.holen[0].serie_id != serie_id:
        return False
    if art is None:
        art, folge = z.ziel, z.datei
    h = z.holen[0].folge
    return h is None or (art == "folge" and h == folge)


def _ohne_warten(z: Zustand) -> Zustand:
    """Das Warten auf Medien endet (Auflegen, Abheben, Start eines Ziels); ``holen`` bleibt: geholt wird weiter."""
    return replace(z, **_MEDIEN_AUS)


#: Felder, die das Warten auf Medien beenden (für ``replace`` und ``_ruhe``); ``holen`` und ``holen_ton_zuletzt`` bleiben
_MEDIEN_AUS: dict[str, object] = {
    "medien_ziel": None, "medien_seit": None, "medien_wartet_bis": None, "medien_art": None, "k3_seit": None, "holen_seit": None, "aus_still": False,
    "stille_bis": None, "leise_luecke": False, "polster_log": None, "luecke_still": False, "luecke_still_seit": None,
}
#: Felder des Stillseins und des Wartens auf Daten, die bei Übergang in Warten oder Spielen, beim Abheben und beim anderen Tobie fallen (Design 5.1)
#: (``luecke_angesagt`` gehört dazu: ein neuer Track oder ein Tobie schließt die Lücke. ``luecke_still`` selbst steht in ``_MEDIEN_AUS``: die drei Wörterbücher werden zusammen mit ``**`` übergeben und
#: dürfen sich nicht überschneiden; wo ``_STILL_AUS`` oder ``_TOBIE_AUS`` gilt, gilt auch ``_MEDIEN_AUS`` oder endet das Warten über ``_auflegen``.)
_STILL_AUS: dict[str, object] = {"still_grund": None, "still_ziel": None, "wartet_daten": None, "daten_protokolliert": False, "luecke_angesagt": False}
#: Felder, die an dem liegenden Tobie hängen: Abheben und ein anderer Tobie löschen sie, ein „wie Auflegen“ desselben Tobies nicht
_TOBIE_AUS: dict[str, object] = {"still_angesagt": False, "still_ton_zuletzt": None, "kein_selbststart": False}


def _tracks_da(serien: tuple[ev.Serie, ...], serie_id: str | None) -> int:
    """Anzahl der Tracks der Serie, die wirklich da sind (ohne die fehlenden Tracks von Teilfolgen)."""
    for s in serien:
        if s.id == serie_id:
            return sum(len(pointer.tracks_von(s, f)) - len(s.fehlende_tracks.get(f, ())) for f in s.folgen)
    return 0


def _lesezeichen_abgelaufen(z: Zustand, zeiger: ev.Zeiger | None, jetzt: Jetzt) -> bool:
    """Wie in ``_lesezeichen`` (Entscheidung N): ist der Zeiger länger als ``lesezeichen_tage`` nicht benutzt?"""
    tage = z.konfig.lesezeichen_tage if z.konfig is not None else LESEZEICHEN_TAGE
    return pointer.lesezeichen_abgelaufen(pointer.lesezeichen_alter_s(zeiger, jetzt.wall, jetzt.zeit_ok), tage)


def _ziel_fehlt_art(z: Zustand, zuo: ev.Zuordnung | None, jetzt: Jetzt, *, ohne_bibliothek: bool = False) -> tuple[ev.Ziel, str] | None:
    """Fehlt das Ziel der Zuordnung? (Nur bei geladener Bibliothek; Aktionen und unbekannte Tobies nie.)

    ``ohne_bibliothek`` (OÜ-D4): Die Bibliothek ist nach ``DATEN_WARTEN_S`` noch nicht da; das Ziel gilt als fehlend (Serie bzw. Folge fehlt).

    Gibt ``(Ziel, Art)`` zurück, das Ziel mit dem **wirksamen** Lesezeichen (Ablauf nach Entscheidung N schon angewandt). Art:
    ``serie_fehlt`` (Serie fehlt oder hat laut ``serie.json`` keine einzige Folge, R2-7), ``folge_fehlt`` (Folgen-Ziel fehlt) oder
    ``lesezeichen`` (Serie da; die Lesezeichen-Folge steht in ``fehlend`` oder der Lesezeichen-Track in ``fehlende_tracks``).
    Ohne ``Serie.soll`` und ohne Teilfolgen kann nur Serie oder Folgen-Ziel fehlen (wie vor W1)."""
    if (not z.bibliothek_da and not ohne_bibliothek) or zuo is None or zuo.typ not in ("serie", "folge") or zuo.serie_id is None:
        return None
    folge = zuo.folge if zuo.typ == "folge" else None
    serie = _serie(z, zuo.serie_id) if z.bibliothek_da else None
    art = "folge" if zuo.typ == "folge" else "serie"

    def _mit_lesezeichen(ordner: str | None, ziel_folge: str | None, art_: str) -> ev.Ziel:
        """Das Ziel mit dem Lesezeichen des Zeigers (auch wenn die Serie fehlt), damit der Sync dort anfängt und der Zeiger nicht überschrieben wird."""
        zg = z.zeiger.get(pointer.schluessel(art_, zuo.serie_id, ziel_folge or ""))  # type: ignore[arg-type]
        if zg is None or not zg.datei or (art_ == "folge" and zg.datei != ziel_folge):
            return ev.Ziel(zuo.serie_id, ordner, ziel_folge)  # type: ignore[arg-type]
        abgelaufen = _lesezeichen_abgelaufen(z, zg, jetzt)
        # Schneller Start (P36, P47): die **gespeicherte** Position im Original; ``None`` bei abgelaufenem Lesezeichen. Hier rechnet der Kern nicht um (die Folge ist nicht lokal).
        return ev.Ziel(zuo.serie_id, ordner, ziel_folge, zg.datei, 0 if abgelaufen else zg.track, None if abgelaufen else zg.position_s)  # type: ignore[arg-type]

    if serie is None or (not serie.folgen and serie.soll):
        return _mit_lesezeichen(serie.ordner if serie is not None else None, folge, art), "serie_fehlt"
    if zuo.typ == "folge" and (zuo.folge is None or zuo.folge not in serie.folgen):
        return _mit_lesezeichen(serie.ordner, folge, art), "folge_fehlt"
    zeiger = z.zeiger.get(pointer.schluessel(art, serie.id, folge or ""))  # type: ignore[arg-type]
    datei, track = pointer.lesezeichen(serie, art, folge, _fassung(serie, zeiger))  # type: ignore[arg-type]  # lokal umgerechnet (für ``track_fehlt``)
    if datei is None:
        return None
    abgelaufen = zeiger is not None and zeiger.datei == datei and _lesezeichen_abgelaufen(z, zeiger, jetzt)
    if abgelaufen:
        track = 0  # abgelaufen: die Folge beginnt von vorn
    if datei not in serie.folgen or pointer.track_fehlt(serie, datei, track):
        position = zeiger.position_s if (zeiger is not None and zeiger.datei == datei and not abgelaufen) else None
        if position is not None and zeiger is not None and datei in serie.folgen and serie.kopie_art.get(datei) is not None:
            track = zeiger.track  # ``Ziel`` trägt Original-Koordinaten (T3); die Ziel-Phase rechnet Stück k aus ``stuecke.json``
        return ev.Ziel(serie.id, serie.ordner, folge, datei, track, position), "lesezeichen"
    return None


def _figur_ziel(z: Zustand, konfig: ev.Konfig) -> tuple[ev.Zuordnung, ev.Serie, str | None] | None:
    """Das Ziel der liegenden Figur nach ``konfig``, wenn Serie (und bei einem Folgen-Ziel die Folge) da sind: ``(Zuordnung, Serie, Folge)``.

    Gemeinsam für ``_konfig_figur`` und den Rückfall (S3, ``fakten.md`` 4.4). ``None``: keine Figur, Aktion, unbekannt, Serie oder Folge fehlt."""
    f = z.figur
    if f is None or f.uid is None or f.art == "aktion":
        return None
    zuo = konfig.zuordnungen.get(f.uid)
    if zuo is None or zuo.typ not in ("serie", "folge"):
        return None
    serie = _serie(z, zuo.serie_id)
    if serie is None:
        return None
    folge: str | None = None
    if zuo.typ == "folge":
        if zuo.folge is None or zuo.folge not in serie.folgen:
            return None
        folge = zuo.folge
    return zuo, serie, folge


def _zeiger_luecke(z: Zustand, serie: ev.Serie, art: str, folge: str | None, jetzt: Jetzt) -> tuple[str, int, int, float | None, int] | None:
    """Lücke ohne Netz 4.4: Liegt der gespeicherte Zeiger (mit Lesezeichen-Ablauf) auf einem fehlenden Teil: ``(Folge, Track, Index in soll, gespeicherte Position, Track im Original)``, sonst ``None``
    (die Position ist ``None`` bei einem abgelaufenen Lesezeichen oder ohne Zeiger; sie und der fünfte Wert stehen im **Original**, der Track an zweiter Stelle in der Fassung der Folge, T3).
    Ohne Zeiger zählt die erste Folge in ``soll``. Ein Folgen-Tobie hat nur Track-Lücken (fehlt die Folge selbst, gilt ``folge_fehlt``)."""
    zeiger = z.zeiger.get(pointer.schluessel(art, serie.id, folge or ""))  # type: ignore[arg-type]
    datei, track = pointer.lesezeichen(serie, art, folge, _fassung(serie, zeiger))  # type: ignore[arg-type]
    if datei is None:
        return None
    position: float | None = zeiger.position_s if (zeiger is not None and zeiger.datei == datei) else None
    track_o = zeiger.track if (zeiger is not None and zeiger.datei == datei) else track
    if zeiger is not None and zeiger.datei == datei and _lesezeichen_abgelaufen(z, zeiger, jetzt):
        track, position, track_o = 0, None, 0
    if datei in serie.folgen and not pointer.track_fehlt(serie, datei, track):
        return None
    liste = pointer.folgen_von(serie)
    return datei, track, liste.index(datei) if datei in liste else 0, position, track_o


# --------------------------------------------------------------------------
# Hilfen
# --------------------------------------------------------------------------

Ausgabe = list  # Liste aus Befehlen und internen Ereignissen


def _prot(
    ebene: Literal["DEBUG", "INFO", "WARNING", "ERROR"],
    ereignis: str,
    ergebnis: str,
    vorgang: str | None = None,
    **daten: str | int | float | bool | None,
) -> ev.Protokoll:
    return ev.Protokoll("session", ebene, ereignis, ergebnis, vorgang, daten)


def _serie(z: Zustand, serie_id: str | None) -> ev.Serie | None:
    for s in z.serien:
        if s.id == serie_id:
            return s
    return None


def _ort(z: Zustand, serie: ev.Serie, art: str, folge: str | None) -> pointer.Ort | None:
    """Start-Ort des Ziels am gespeicherten Zeiger (``None``: leere Serie bzw. Folge fehlt). Der Zeiger gilt in der Fassung der Folge (Übertrag und Rückweg, 5.6)."""
    if art == "folge" and folge is not None:
        return pointer.ort_der_folge(serie, folge, _fassung(serie, z.zeiger.get(pointer.schluessel("folge", serie.id, folge))))
    return pointer.ort_am_zeiger(serie, _fassung(serie, z.zeiger.get(pointer.schluessel("serie", serie.id, ""))))


def _fassung(serie: ev.Serie, zeiger: ev.Zeiger | None) -> ev.Zeiger | None:
    """Der Zeiger in der Fassung seiner Folge (``pointer.uebertrage_zeiger``); ``None`` bleibt ``None``."""
    if zeiger is None or zeiger.datei not in serie.folgen:
        return zeiger
    return pointer.uebertrage_zeiger(serie, zeiger)


def _ziel_in_fassung(serie: ev.Serie, datei: str, track_o: int, position_o: float | None) -> tuple[int, float | None]:
    """Ein Lesezeichen im **Original** (``Ziel`` trägt immer Original-Koordinaten, T3) als (Track, Position) in der Fassung der Folge; ohne Kopie unverändert."""
    if serie.kopie_art.get(datei) is None:
        return track_o, position_o
    t, p = pointer.in_fassung(serie, datei, track_o, position_o or 0.0)
    return t, (p if position_o is not None else None)


def _uebertragen(z: Zustand, serie: ev.Serie, art: str, folge: str | None, vorgang: str | None = None) -> tuple[Zustand, Ausgabe]:
    """Der Übertrag (5.6, P36; Start mit Polster 6.4, T3): der gespeicherte Zeiger (immer im Original) in der Fassung der Folge, **vor** ``_lesezeichen`` und ``_rest_regel``.

    Gibt einen Zustand zurück, in dem **nur für diese beiden Aufrufer** der Zeiger umgerechnet steht (beide lesen ihn direkt aus dem Zustand); ``z.zeiger`` des echten Zustands
    bleibt immer im Original (sonst wäre das erneute Umrechnen bei ``tracks`` nicht eindeutig). Zähler und Zeitstempel bleiben. Dazu die Protokollzeile, wenn der Zeiger nicht
    übertragbar ist (Track außerhalb der Kopie oder anderer Name des lokalen Originals: die Folge beginnt von vorn)."""
    key = pointer.schluessel("folge" if (art == "folge" and folge is not None) else "serie", serie.id, folge if (art == "folge" and folge is not None) else "")
    alt = z.zeiger.get(key)
    if alt is None:
        return z, []
    out: Ausgabe = []
    grund = pointer.uebertrag_grenze(serie, alt.datei, alt.track) if alt.datei in serie.folgen else None
    if grund is not None:
        out.append(_prot("INFO", "zeiger_uebertrag", "von_vorn", vorgang, serie=serie.id, folge=alt.datei, track=alt.track, grund=grund))
    neu = _fassung(serie, alt)
    if neu == alt:
        return z, out
    zeiger = dict(z.zeiger)
    zeiger[key] = neu  # type: ignore[assignment]
    return replace(z, zeiger=zeiger), out


def _folge_dauer(serie: ev.Serie, datei: str) -> tuple[float, ...] | None:
    """Dauer je Track der Folge; ``None``, wenn die Dauer eines Tracks unbekannt ist."""
    d = serie.dauern.get(datei)
    if d is None or len(d) != len(pointer.tracks_von(serie, datei)) or any(x is None for x in d):
        return None
    return tuple(d)  # type: ignore[arg-type]


def _rest_regel(
    z: Zustand, serie: ev.Serie, art: str, ort: pointer.Ort, vorgang: str | None
) -> tuple[pointer.Ort, Ausgabe]:
    """Ein kleiner Rest gilt als fertig gehört (Entscheidung I, 09.11.).

    Gemessen am gespeicherten Zeiger (vor dem Rücksprung) bis zum Ende der ganzen Folge (alle Tracks).
    Unter ``REST_FERTIG_S``: Folgen-Tobie beginnt die Folge von vorn, Serie spielt die nächste Folge von vorn
    (wie bei ``folgenende``, nach der letzten Folge Folge 1). Folgen unter ``REST_REGEL_MIN_FOLGE_S`` und
    Folgen mit unbekannter Dauer sind ausgenommen, ebenso ein Zeiger, dessen Position mehr als
    ``REST_TOLERANZ_S`` hinter dem Ende seines Tracks liegt (die Dauer stimmt dann nicht).
    """
    if ort.folge_fehlte or ort.track_fehlte:
        return ort, []
    if serie.fehlende_tracks.get(ort.datei):
        return ort, []  # Teilfolge: die Dauer ist unbekannt, keine Restregel (W1, Design 7.3)
    key = pointer.schluessel("folge" if art == "folge" else "serie", serie.id, ort.datei)
    zeiger = z.zeiger.get(key)
    if zeiger is None or zeiger.datei != ort.datei:
        return ort, []
    uid = z.figur.uid if z.figur else None
    dauern = _folge_dauer(serie, ort.datei)
    if dauern is None:
        return ort, [_prot("INFO", "rest_regel", "dauer_unbekannt", vorgang, uid=uid, art=art, serie=serie.id, folge=ort.datei)]
    gesamt = sum(dauern)
    if gesamt < REST_REGEL_MIN_FOLGE_S - _EPS:
        return ort, []
    if zeiger.track >= len(dauern) or zeiger.position_s > dauern[zeiger.track] + REST_TOLERANZ_S:
        # Die Position liegt hinter dem Ende ihres Tracks: die Dauer stimmt nicht (zum Beispiel falsch geschätzt
        # bei MP3 mit variabler Bitrate ohne Kopf). Wie „Dauer unbekannt“ behandeln, nichts überspringen.
        return ort, [_prot("INFO", "rest_regel", "dauer_unbekannt", vorgang, uid=uid, art=art, serie=serie.id, folge=ort.datei,
                           grund="position_hinter_dauer")]
    rest = gesamt - (sum(dauern[: zeiger.track]) + zeiger.position_s)
    if rest >= REST_FERTIG_S - _EPS:
        return ort, []
    if art == "folge":
        neu = pointer.Ort(ort.datei, ort.index, 0, 0.0)
        ergebnis = "von_vorn"
    else:
        n = pointer.naechste(serie, ort.datei, ort.index, True)  # fehlt sie (in ``soll``): ``noch_nicht_da``, mit Holen R2-5, ohne Holen Lücke ohne Netz 4.1 (Restregel)
        neu = pointer.Ort(n.datei, n.index, 0, 0.0, noch_nicht_da=n.fehlt)
        ergebnis = "naechste_folge"
    zeile = _prot(
        "INFO", "rest_regel", ergebnis, vorgang, uid=uid, art=art, serie=serie.id, folge=ort.datei,
        rest_s=round(max(rest, 0.0), 1), naechste=neu.datei,
    )
    return neu, [zeile]


def _lesezeichen(
    z: Zustand, serie: ev.Serie, art: str, ort: pointer.Ort, vorgang: str | None, jetzt: Jetzt
) -> tuple[pointer.Ort, bool, Ausgabe]:
    """Lesezeichen mit Ablauf (Entscheidung N, 09.11.). Gibt ``(Ort, abgelaufen, Protokoll)`` zurück.

    Wurde der Zeiger länger als ``Konfig.lesezeichen_tage`` (Vorgabe 14, 0 = nie) nicht benutzt, beginnt dieselbe
    Folge von vorn (Track 0, Position 0); bei einer Serie bleibt es die Folge, es geht nicht auf Folge 1 zurück.
    Gilt nur bei sicherer Uhr (``jetzt.zeit_ok``) und nur für einen Zeiger mit Zeitstempel. Gemessen ab der letzten
    Benutzung; die Wanduhr kommt aus ``jetzt``. Der Ablauf geht der Restregel voran.
    """
    if ort.folge_fehlte or ort.track_fehlte:
        return ort, False, []
    key = pointer.schluessel("folge" if art == "folge" else "serie", serie.id, ort.datei)
    zeiger = z.zeiger.get(key)
    if zeiger is None or zeiger.datei != ort.datei:
        return ort, False, []
    tage = z.konfig.lesezeichen_tage if z.konfig is not None else LESEZEICHEN_TAGE
    alter_s = pointer.lesezeichen_alter_s(zeiger, jetzt.wall, jetzt.zeit_ok)
    if not pointer.lesezeichen_abgelaufen(alter_s, tage):
        return ort, False, []
    assert alter_s is not None
    if zeiger.track == 0 and zeiger.position_s <= 0:
        return ort, True, []  # liegt schon vorn: nichts zu ändern, die Restregel entfällt trotzdem
    neu = pointer.Ort(ort.datei, ort.index, 0, 0.0)
    uid = z.figur.uid if z.figur else None
    zeile = _prot(
        "INFO", "lesezeichen_abgelaufen", "von_vorn", vorgang, uid=uid, art=art, serie=serie.id, folge=ort.datei,
        alter_tage=round(alter_s / pointer.TAG_S, 1), tage=tage,
    )
    return neu, True, [zeile]


def _abspielen_ort(
    z: Zustand, serie: ev.Serie, datei: str, track: int, position_s: float, vorgang: str | None, gen: int, art: str | None = None
) -> tuple[ev.Abspielen, int, float]:
    """``Abspielen`` mit Start-Track und Position, wie sie wirklich gelten: ``(Befehl, Track, Position)``.

    Teilfolge (W1, Design 7.3): Ist der Start-Track noch nicht da, beginnt es beim ersten vorhandenen danach (Position 0). Die Liste ist **immer vor dem ersten
    fehlenden Track ab dem Start-Track abgeschnitten** (``gekuerzt``, Lücke ohne Netz E2, mit oder ohne Holen): MPD spielt nie über eine Lücke, jede Lücke endet als
    ``FolgeZuEnde(teil=True)`` und die Sitzung entscheidet (warten oder, bei „kommt nie“, weiter)."""
    tracks = pointer.tracks_von(serie, datei)
    fehlt = serie.fehlende_tracks.get(datei, frozenset())
    gekuerzt = False
    if fehlt:
        t = track
        while t < len(tracks) and tracks[t] in fehlt:
            t += 1
        if t >= len(tracks):
            t = next((i for i, pfad in enumerate(tracks) if pfad not in fehlt), 0)
        if t != track:
            track, position_s = t, 0.0
        k = next((i for i in range(track + 1, len(tracks)) if tracks[i] in fehlt), None)
        if k is not None:
            tracks, gekuerzt = tracks[:k], True
    return ev.Abspielen(serie.id, serie.ordner, datei, tracks, track, position_s, vorgang, gen, gekuerzt), track, position_s


def _abspielen(
    z: Zustand, serie: ev.Serie, datei: str, track: int, position_s: float, vorgang: str | None, gen: int
) -> ev.Abspielen:
    return _abspielen_ort(z, serie, datei, track, position_s, vorgang, gen)[0]


def _veraltet(z: Zustand, e: ev.TrackWechsel | ev.FolgeZuEnde | ev.PlayerPosition) -> bool:
    """Ereignis einer früheren Wiedergabe (``gen`` weicht ab): ignorieren."""
    return e.gen is not None and e.gen != z.gen


def _speichern(z: Zustand, grund: str, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """``ZeigerSpeichern`` für das aktuelle Ziel, nur wenn der Zeiger sich ändert."""
    if z.serie_id is None or z.datei is None or z.ziel is None:
        return z, []
    art = z.ziel
    index = z.index if art == "serie" else None
    key = pointer.schluessel(art, z.serie_id, z.datei)
    alt = z.zeiger.get(key)
    wall = jetzt.wall if jetzt.zeit_ok else None  # Zeitstempel des Lesezeichens nur bei sicherer Uhr (Entscheidung N)
    # T3 (Start mit Polster 6.4): gespeichert wird immer im Original. Spielt die Kopie (die Sitzung hält ihre Fassung, ``_fassung_halten``), rechnet der Rückweg Stück k und
    # Position q in Track und Position im Original um.
    serie = _serie(z, z.serie_id)
    track, position_s = pointer.im_original(serie, z.datei, z.track, z.position_s) if serie is not None else (z.track, z.position_s)
    if pointer.unveraendert(alt, art, z.datei, index, track, position_s) and not pointer.stempel_faellig(alt, wall):
        return z, []
    neu = pointer.neuer_zeiger(alt, art, z.serie_id, z.datei, index, track, position_s, wall)
    zeiger = dict(z.zeiger)
    zeiger[key] = neu
    cmd = ev.ZeigerSpeichern(art, z.serie_id, z.datei, index, track, neu.position_s, grund, wall)  # type: ignore[arg-type]
    return replace(z, zeiger=zeiger, letzte_speicherung=jetzt.mono), [cmd]


def _grenze_weg(z: Zustand) -> Ausgabe:
    return [ev.GrenzeGesetzt(GRENZE_AUSBLENDEN, None)] if z.ausblenden is not None else []


def _ruhe(z: Zustand, **felder: object) -> Zustand:
    """Zustand für „es läuft nichts mehr“: Fristen und Ausblenden verwerfen."""
    felder.setdefault("ende", None)
    felder.setdefault("folge_fertig", False)
    return replace(z, unbekannt_seit=None, mpd_verloren=False, mpd_bis=None, ausblenden=None, ausschalten=False, **felder)


@dataclass(frozen=True, slots=True)
class _StartOrt:
    """Ergebnis von ``_start_ort``: der Zustand nach Übertrag und neuer Fassung, die Serie, der endgültige Ort (``None``: leere Serie), die Folge vor der Restregel und das Protokoll."""

    z: Zustand
    serie: ev.Serie
    ort: pointer.Ort | None
    vor_datei: str | None
    protokoll: Ausgabe


def _start_ort(z: Zustand, serie: ev.Serie, vorgang: str | None, jetzt: Jetzt, art: str = "serie", folge: str | None = None) -> _StartOrt:
    """Der **endgültige** Start-Ort eines Ziels: neue Fassung (CB-2), Übertrag, Lesezeichen mit Ablauf, Restregel (``start-polster.md`` 5.2, GB-7). Rein: keine Befehle;
    die Protokollzeilen von Ablauf und Restregel stehen im Ergebnis und gehören nur dem echten Start (``_start``). ``_abspielen_ort`` (Start-Track rückt auf den ersten
    vorhandenen) gehört nicht dazu: ``_start`` und ``_polster_ok`` rufen es danach selbst."""
    frisch = next((s for s in z.serien_neu if s.id == serie.id), None)
    if frisch is not None and frisch != serie:  # CB-2: ab dem nächsten Abspielen gilt die neue Fassung
        serie = frisch
        z = replace(z, serien=tuple(frisch if s.id == frisch.id else s for s in z.serien))
    zt, out = _uebertragen(z, serie, art, folge, vorgang)  # ``zt``: nur für Lesezeichen und Restregel; ``z.zeiger`` bleibt im Original (T3); ``_ort`` rechnet selbst um
    ort = _ort(z, serie, art, folge)
    if ort is None:
        return _StartOrt(z, serie, None, None, [])
    ort, abgelaufen, ablauf = _lesezeichen(zt, serie, art, ort, vorgang, jetzt)
    out += ablauf
    vor_datei = ort.datei
    if not abgelaufen:  # abgelaufen: die Folge beginnt von vorn, die Restregel ist nicht nötig (Entscheidung N)
        ort, regel = _rest_regel(zt, serie, art, ort, vorgang)
        out += regel
    return _StartOrt(z, serie, ort, vor_datei, out)


def _start(
    z: Zustand,
    serie: ev.Serie,
    vorgang: str | None,
    jetzt: Jetzt,
    art: str = "serie",
    folge: str | None = None,
    auto: bool = False,
    luecke_warten: bool = True,
) -> tuple[Zustand, Ausgabe]:
    """Ziel am Zeiger starten (Zeiger laden, Rücksprung, ``Abspielen``).

    Wiedereintritt (Lücke ohne Netz 4.4): Liegt der Zeiger auf einem fehlenden Teil (Track oder Folge), startet nichts, sondern die Sitzung wartet am Ende am Zeiger
    (``_warten_am_ende``; ohne Holen mit Anfrage, stiller Frist und stillem Warten). ``luecke_warten=False`` nur für „kommt nie“ (K3-Skip: nächste vorhandene Folge).

    ``art="serie"``: Serien-Zeiger der Serie; ``art="folge"``: Folgen-Zeiger der Folge ``folge``.
    ``auto``: Der Start ist ein automatischer Wechsel (Wiedereinstieg nach dem Warten am Ende, S4): ``abschnitt_auto`` wird gesetzt, sonst gelöscht (6, P25).
    """
    so = _start_ort(z, serie, vorgang, jetzt, art, folge)
    z, serie, ort, vor_datei = so.z, so.serie, so.ort, so.vor_datei
    if ort is not None and luecke_warten:
        luecke = _zeiger_luecke(z, serie, art, folge, jetzt)
        if luecke is not None:
            holt = _holt(z, serie.id, art, folge)
            # T3: track und position_s des Wartens in der Fassung der Folge, das Lesezeichen im Ziel im Original (``ziel_ort``)
            t_f, p_f = _ziel_in_fassung(serie, luecke[0], luecke[4], luecke[3]) if serie.kopie_art.get(luecke[0]) is not None else (luecke[1], luecke[3])
            z, warten = _warten_am_ende(
                z, serie, vorgang, jetzt, art=art, datei=luecke[0], index=luecke[2], track=t_f, ende=None, ton=holt, frist=False,
                pausieren=z.modus == "spielt", leise=True, ohne_holen=not holt, position_s=p_f, speichern=False, ziel_ort=(luecke[4], luecke[3]),
            )
            return z, list(so.protokoll) + warten
    if ort is None:
        out: Ausgabe = [
            ev.TonSpielen("fehler"),
            _prot("ERROR", "serie_leer", "fehlerton", vorgang, serie=serie.id),
        ]
        return _ruhe(z, modus="pausiert", ziel=None, serie_id=None, datei=None, **_MEDIEN_AUS, **_STILL_AUS), out
    out = list(so.protokoll)
    assert vor_datei is not None
    if ort.noch_nicht_da:
        # R2-5: die Restregel führt in eine Folge, die noch nicht da ist, und die Serie wird geholt: neues Warten, neue Frist, kein Ton
        holt = _holt(z, serie.id, art, folge)
        z, warten = _warten_am_ende(
            z, serie, vorgang, jetzt, art=art, datei=ort.datei, index=ort.index, track=0, ende=(serie.id, vor_datei), ton=False, frist=holt,
            pausieren=z.modus == "spielt",  # aus einer laufenden Wiedergabe (Konfig, S3) hält MPD an
            ohne_holen=not holt,  # Lücke ohne Netz 4.1: die Restregel führt in eine fehlende Folge, ohne Holen ohne Frist
        )
        return z, out + warten
    if ort.folge_fehlte:
        out.append(_prot("WARNING", "zeiger_folge_fehlt", "naechste_folge", vorgang, serie=serie.id, datei=ort.datei))
    if ort.track_fehlte:
        out.append(_prot("WARNING", "zeiger_track_fehlt", "track_0", vorgang, serie=serie.id, datei=ort.datei))
    befehl, track, position_s = _abspielen_ort(z, serie, ort.datei, ort.track, ort.position_s, vorgang, z.gen + 1, art)
    out.append(befehl)
    out.append(
        _prot(
            "INFO", "spielt", "ok", vorgang, uid=z.figur.uid if z.figur else None, art=art, serie=serie.id,
            folge=ort.datei, track=track, position_s=position_s,
        )
    )
    z = _ruhe(
        z,
        gen=z.gen + 1,
        modus="spielt",
        ziel=art,
        serie_id=serie.id,
        datei=ort.datei,
        index=ort.index,
        track=track,
        position_s=position_s,
        letzte_speicherung=jetzt.mono,
        abschnitt_auto=auto,
        **_MEDIEN_AUS,
        **_STILL_AUS,
    )
    return z, out


def _warten_am_ende(
    z: Zustand, serie: ev.Serie, vorgang: str | None, jetzt: Jetzt, *, art: str, datei: str, index: int, track: int,
    ende: tuple[str, str] | None, ton: bool, frist: bool, pausieren: bool = False, leise: bool = False, ohne_holen: bool = False,
    position_s: float | None = 0.0, speichern: bool = True, ziel_ort: tuple[int, float | None] | None = None,
) -> tuple[Zustand, Ausgabe]:
    """Warten am Ende des Vorhandenen (S4, Design 7.2): Der Zeiger steht auf dem Track oder der Folge, die noch nicht da ist (Position 0), der Zustand ist
    ``beendet`` und die Sitzung wartet. ``ton``: Ton ``holen`` (nicht beim neuen Warten nach der Restregel, R2-5). ``frist``: Frist 2 Minuten ab jetzt
    (R2-5); sonst ohne Frist, nur die ``ZielHolen(ende)`` oder 10 Minuten ohne neue Datei beenden es. Das Ziel des Wartens ist das, das geholt wird.
    ``pausieren``: MPD läuft noch (Vor) und bekommt ``Pausieren("folgenende")`` nach dem Speichern des Zeigers.
    ``leise`` (Start mit Polster 4.1): nur für die beiden automatischen Wege (``FolgeZuEnde(teil)``, nächste Folge fehlt), nicht für „Vor“ und nicht für die Restregel (R2-5):
    die ersten ``STILLE_S`` ohne Ton und mit Ring „spielt“ (``stille_bis``, ``leise_luecke``); der Ton ``holen`` kommt erst mit dem Ablauf der Frist (``_medien_takt``).
    ``ohne_holen`` (Lücke ohne Netz 4.1, GB-20): es wird nicht geholt; ``medien_ziel`` ist das Ziel des Tobies (bei einem Folgen-Tobie mit ``folge``), die Sitzung fragt mit
    ``SyncBedarf("ziel_fehlt", ziel)`` an (Lesezeichen am fehlenden Teil), kein Ton ``holen``; nach der stillen Frist ohne ``ZielHolen(laeuft)`` beginnt das stille Warten (``_luecke_still_beginnen``).
    ``speichern=False`` und ``position_s`` (Wiedereintritt, 4.4): der Zeiger liegt schon auf dem fehlenden Teil und bleibt, wie er ist; ``track`` und ``position_s`` stehen in der Fassung der Folge.
    ``ziel_ort`` (Start mit Polster 6.4, T3): Track und Position **im Original** für das Lesezeichen im Ziel (``Ziel`` trägt immer Original-Koordinaten); ohne Angabe rechnet die Sitzung
    ``track`` und ``position_s`` über ``pointer.im_original`` zurück."""
    leise = leise or ohne_holen  # ohne Holen beginnt es immer mit der stillen Frist (4.1 Punkt 3)
    ton = ton and not leise and not ohne_holen
    if ohne_holen:
        ziel = ev.Ziel(serie.id, folge=datei if art == "folge" else None)
    else:
        ziel = z.holen[0] if z.holen is not None else ev.Ziel(serie.id)
    z = replace(z, ziel=art, serie_id=serie.id, datei=datei, index=index, track=track, position_s=position_s or 0.0)  # type: ignore[arg-type]
    z, out = _speichern(z, "folgenende", jetzt) if speichern else (z, [])
    if pausieren:
        out = out + [ev.Pausieren("folgenende")]
    ton_zuletzt = z.holen_ton_zuletzt
    if ton:
        out = out + [ev.TonSpielen("holen")]
        ton_zuletzt = jetzt.mono
    out = out + [_prot("INFO", "medien_warten", "am_ende", vorgang, serie=serie.id, folge=datei, track=track, frist=frist, leise=leise, ohne_holen=ohne_holen)]
    if ohne_holen:
        if ziel_ort is not None:
            t_o, p_o = ziel_ort
        else:
            t_o, p_o = pointer.im_original(serie, datei, track, position_s or 0.0)
            if position_s is None:
                p_o = None
        bedarf = ev.Ziel(serie.id, serie.ordner, ziel.folge, datei, t_o, p_o)  # das Lesezeichen am fehlenden Teil (Original-Koordinaten, T3)
        out = out + [ev.SyncBedarf("ziel_fehlt", ziel=bedarf)]
    z = _ruhe(
        z, modus="beendet", ende=ende, medien_ziel=ziel, medien_seit=jetzt.mono,
        medien_wartet_bis=jetzt.mono + MEDIEN_WARTEN_S if frist else None, letzte_datei=jetzt.mono, holen_ton_zuletzt=ton_zuletzt,
        stille_bis=jetzt.mono + STILLE_S if leise else None, leise_luecke=leise, luecke_still=False, luecke_still_seit=None,
    )
    return z, out


def _ziel_start(z: Zustand, vorgang: str | None, jetzt: Jetzt) -> tuple[Zustand, Ausgabe] | None:
    """Das zuletzt gespielte Ziel (``z.ziel``, ``z.serie_id``, ``z.datei``) erneut am Zeiger starten."""
    serie = _serie(z, z.serie_id)
    if serie is None or z.ziel is None:
        return None
    return _start(z, serie, vorgang, jetzt, z.ziel, z.datei if z.ziel == "folge" else None)


def _stumm_hinweis(z: Zustand, modus: str) -> tuple[Zustand, Ausgabe]:
    return replace(z, modus=modus), [ev.TonSpielen("hinweis")]


# --------------------------------------------------------------------------
# Auflegen (Figur wird gemeldet)
# --------------------------------------------------------------------------


def _auflegen(
    z: Zustand, uid: str | None, vorgang: str, jetzt: Jetzt, *, warten: bool = True, melden: bool = True,
    start_strom: bool | None = None, entschieden: bool = False,
) -> tuple[Zustand, Ausgabe]:
    """Neue Figur in einem Zustand ohne laufende Wiedergabe behandeln (Teil a: der Rahmen; die Entscheidung steht in ``_entscheiden``).

    Reihenfolge (Ohne Überraschung, P10, R2-2; ``core-interface.md`` 9 Punkt 16, „Wo das Warten gilt“): Warten auf die Strom-Messung (HW8), dann die Prüfung
    „Tobie vom Dienst-Neustart oder Start durch Strom“ (Ergebnis in ``kein_selbststart``), dann Lernen, dann die Entscheidung. Alles davor fällt **vor** jedem Warten
    auf Daten, denn danach (``modus != "leer"``, ``neustart_uid`` verbraucht, ``start_offen`` verbraucht) ließe sich der Neustart nicht mehr erkennen.

    ``start_strom`` (HW8): ``True``/``False`` nur beim Ende des Wartens auf die erste Strom-Messung (Start mit/ohne Strom schon entschieden).

    ``entschieden=True``: Die Neustart-/Strom-Entscheidung steht schon in ``kein_selbststart`` (zweiter Durchgang). ``warten=False`` und ``melden=False`` gelten, wenn das
    Warten im Lernmodus endet (Entscheidung H, 07.11.): Der Tobie wurde schon gemeldet und wird nicht noch einmal abgewartet.
    """
    # (HW8: ein neuer Tobie beendet das Warten auf die Strom-Messung; W1: und das Warten auf Medien, ``holen`` bleibt)
    z = replace(z, lern_wartet_bis=None, lern_ziel=None, strom_wartet_bis=None, **_MEDIEN_AUS, **_STILL_AUS)
    start_grund = "neustart"
    if not entschieden:
        zuo = z.konfig.zuordnungen.get(uid) if (uid is not None and z.konfig is not None) else None
        # Dienst-Neustart (Entscheidung G, 06.11.): der Tobie, der schon vorher lag, startet nicht
        # (ein gesperrter Tobie hat keine Kennung: er steht als ``NEUSTART_GESPERRT`` im Marker)
        kennung = ev.NEUSTART_GESPERRT if uid is None else uid
        neustart = z.neustart_uid is not None and kennung == z.neustart_uid and z.modus == "leer"
        z = replace(z, neustart_uid=None)
        aktion = zuo is not None and zuo.typ == "aktion" and zuo.aktion is not None
        z, entscheid = _start_entscheiden(z, jetzt, start_strom, aktiv=not neustart and not z.stumm and not aktion)
        if entscheid == "warten":
            art_w: Literal["serie", "unbekannt", "gesperrt", "aktion"] = "gesperrt" if uid is None else ("serie" if zuo is not None else "unbekannt")
            return (
                replace(z, figur=Figur(vorgang, uid, art_w), strom_wartet_bis=z.start_mono + STROM_START_WARTEN_S),
                [_prot("INFO", "start_strom", "warten", vorgang, uid=uid, frist_s=STROM_START_WARTEN_S)],
            )
        if entscheid == "strom":
            start_grund = "strom"  # HW8: Start durch Strom verhält sich wie der Dienst-Neustart: pausiert, still
        z = replace(z, kein_selbststart=neustart or entscheid == "strom")
    if warten and z.lernt and uid is not None:
        zuo = z.konfig.zuordnungen.get(uid) if z.konfig is not None else None
        return _lern_warten(z, uid, vorgang, zuo, jetzt)
    return _entscheiden(z, uid, vorgang, jetzt, melden=melden, start_grund=start_grund)


def _art_von(fehlt: tuple[ev.Ziel, str]) -> Literal["serie_fehlt", "folge_fehlt", "nur_lesezeichen"]:
    """Die Art des fehlenden Ziels (``_ziel_fehlt_art``) als Wert von ``medien_art``."""
    return "nur_lesezeichen" if fehlt[1] == "lesezeichen" else fehlt[1]  # type: ignore[return-value]


def _daten_warten(z: Zustand, uid: str | None, vorgang: str, jetzt: Jetzt, art: Literal["serie", "unbekannt", "gesperrt", "aktion"]) -> tuple[Zustand, Ausgabe]:
    """OÜ-A3, OÜ-A6: Konfiguration oder Bibliothek fehlen noch. Nichts melden, nichts ansagen; der Tobie liegt, es spielt nichts (``pausiert`` mit ``wartet_daten``)."""
    z = _ruhe(
        replace(z, figur=Figur(vorgang, uid, art)),
        modus="pausiert", ziel=None, serie_id=None, datei=None, index=0, track=0, position_s=0.0,
        wartet_daten=jetzt.mono, daten_protokolliert=False, still_grund=None, still_ziel=None, **_MEDIEN_AUS,
    )
    return z, [_prot("INFO", "wartet_daten", "beginn", vorgang, uid=uid, konfig=z.konfig is not None, bibliothek=z.bibliothek_da)]


def _still_beginnen(
    z: Zustand, grund: Literal["ohne_zuordnung", "gesperrt", "fehlt"], jetzt: Jetzt, *, ziel: ev.Ziel | None = None, ton: str | None = None,
    vorab: Sequence[object] = (), nachher: Sequence[object] = (), ende_grund: str | None = None,
) -> tuple[Zustand, Ausgabe]:
    """Der Eintritt ins Stillsein (Design 5.1): ``pausiert`` (unter „stumm“ ``gehalten``), der Tobie liegt (``figur``), kein Ziel, kein Warten.

    Löscht ``ziel``, ``serie_id``, ``datei``, Index, Track und Position (wie ``_warten_beginnen``, OB9) **ohne** den Zeiger zu speichern: der gehört dem Tobie,
    der vorher lag, und ist längst gespeichert. ``ton``: die Ansage (``unbekannt``, ``gesperrt``, ``fehlt`` oder ``hinweis``); sie setzt ``still_ton_zuletzt`` und
    (außer ``hinweis``) ``still_angesagt`` (P9). ``vorab``/``nachher``: Befehle vor und nach Ton und Protokoll (``Melden``, ``SyncBedarf``)."""
    f = z.figur
    vorgang = f.vorgang if f is not None else None
    z = _ruhe(
        z, modus="gehalten" if z.stumm else "pausiert", ziel=None, serie_id=None, datei=None, index=0, track=0, position_s=0.0,
        still_grund=grund, still_ziel=ziel, wartet_daten=None, daten_protokolliert=False, **_MEDIEN_AUS,
    )
    out: Ausgabe = list(vorab)
    if ton is not None:
        out.append(ev.TonSpielen(ton))  # type: ignore[arg-type]
        z = replace(z, still_ton_zuletzt=jetzt.mono, still_angesagt=z.still_angesagt or ton != "hinweis")
    daten: dict[str, str | int | float | bool | None] = {"grund": grund}
    if grund == "fehlt" and ziel is not None:
        daten.update(serie=ziel.serie_id, folge=ziel.folge, ende_grund=ende_grund)
    out.append(_prot("INFO", "still", grund, vorgang, uid=f.uid if f is not None else None, **daten))
    out.extend(nachher)
    return z, out


def _entscheiden(
    z: Zustand, uid: str | None, vorgang: str, jetzt: Jetzt, *, melden: bool = True, start_grund: str = "neustart", ablauf: bool = False
) -> tuple[Zustand, Ausgabe]:
    """Die Zeilen OÜ-A3 bis OÜ-A10a (Teil b von ``_auflegen``), auch für OÜ-D1, OÜ-D2 und (``ablauf``) OÜ-D4. Hängt nur von ``kein_selbststart`` und ``stumm`` ab,
    nie vom Zustand, in dem der Tobie aufgelegt wurde.

    ``ablauf``: die 15 s des Wartens auf die Bibliothek sind um, das Ziel gilt als fehlend (OÜ-D4)."""
    z = replace(z, wartet_daten=None, daten_protokolliert=False)
    if z.konfig is None:
        return _daten_warten(z, uid, vorgang, jetzt, "gesperrt" if uid is None else "unbekannt")  # A3
    zuo = z.konfig.zuordnungen.get(uid) if uid is not None else None
    if uid is None:  # A5: gesperrt
        z = replace(z, figur=Figur(vorgang, None, "gesperrt"))
        return _still_beginnen(z, "gesperrt", jetzt, ton=None if z.kein_selbststart else "gesperrt")
    if zuo is None or zuo.typ not in ("serie", "folge", "aktion") or (zuo.typ == "aktion" and zuo.aktion is None):  # A4
        z = replace(z, figur=Figur(vorgang, uid, "unbekannt"))
        return _still_beginnen(
            z, "ohne_zuordnung", jetzt, ton=None if z.kein_selbststart else "unbekannt", vorab=[ev.Melden("unbekannt", uid, None)] if melden else (),
        )
    if zuo.typ == "aktion":
        return replace(z, figur=Figur(vorgang, uid, "aktion")), [ev.AktionAusgeloest(zuo.aktion, vorgang)]  # type: ignore[arg-type]
    if not z.bibliothek_da and not ablauf:  # A6
        return _daten_warten(z, uid, vorgang, jetzt, "serie")
    fehlt = _ziel_fehlt_art(z, zuo, jetzt, ohne_bibliothek=not z.bibliothek_da)
    z = replace(z, figur=Figur(vorgang, uid, "serie"))
    if fehlt is not None and fehlt[1] != "lesezeichen":
        ziel = fehlt[0]
        if z.stumm:  # A9: Hinweiston, ohne Ziel anfragen (E8)
            return _still_beginnen(z, "fehlt", jetzt, ziel=ziel, ton="hinweis", nachher=[ev.SyncBedarf("ziel_fehlt")])
        if z.kein_selbststart:  # A10 (P10): holen, spielen erst auf Tastendruck
            return _still_beginnen(z, "fehlt", jetzt, ziel=ziel, nachher=[ev.SyncBedarf("ziel_fehlt", ziel=ziel)])
        return _warten_beginnen(z, uid, vorgang, ziel, jetzt, art=_art_von(fehlt))  # A8
    if fehlt is not None and not (z.stumm or z.kein_selbststart):  # A8 für „nur Lesezeichen fehlt“ (P2)
        # Lücke ohne Netz 4.4 (CB-1): das Warten am Ende am Zeiger (Anfrage, stille Frist, stilles Warten) gilt mit und ohne laufendes Holen; K3 mit Überspringen nur bei „kommt nie“
        serie_l = _serie(z, zuo.serie_id)
        if serie_l is not None and fehlt[0].lesezeichen_folge is not None:
            datei_l = fehlt[0].lesezeichen_folge
            liste = pointer.folgen_von(serie_l)
            holt = _holt(z, zuo.serie_id, zuo.typ, zuo.folge if zuo.typ == "folge" else None)
            return _warten_am_ende(
                z, serie_l, vorgang, jetzt, art=zuo.typ, datei=datei_l, index=liste.index(datei_l) if datei_l in liste else 0,
                track=_ziel_in_fassung(serie_l, datei_l, fehlt[0].lesezeichen_track, fehlt[0].lesezeichen_position_s)[0], ende=None, ton=holt, frist=False, leise=True, ohne_holen=not holt,
                position_s=_ziel_in_fassung(serie_l, datei_l, fehlt[0].lesezeichen_track, fehlt[0].lesezeichen_position_s)[1], speichern=False,  # der Zeiger liegt schon dort und bleibt unverändert
                ziel_ort=(fehlt[0].lesezeichen_track, fehlt[0].lesezeichen_position_s),  # ``Ziel`` trägt Original-Koordinaten (T3)
            )
        return _warten_beginnen(z, uid, vorgang, fehlt[0], jetzt, art="nur_lesezeichen")
    # A7 und A10a: das Ziel ist spielbar; bei nur fehlendem Lesezeichen unter „stumm“ oder ``kein_selbststart`` setzt ``_ort`` die nächste vorhandene Folge still
    serie = _serie(z, zuo.serie_id)
    assert serie is not None
    ziel_art = zuo.typ
    folge = zuo.folge if zuo.typ == "folge" else None
    out: Ausgabe = [
        _prot("INFO", "zugeordnet", "ok", vorgang, uid=uid, art=ziel_art, ziel=ziel_art, serie=serie.id, folge=folge)
    ]
    if z.stumm or z.kein_selbststart:
        # „stumm“: gehalten, Hinweiston. Dienst-Neustart und Start durch Strom: pausiert, still (Zeiger bleibt, Hauptknopf spielt)
        if z.kein_selbststart:
            modus = "pausiert"
        else:
            modus = z.modus if z.modus in ("beendet", "gehalten") else "gehalten"
        z = replace(z, modus=modus)
        # Felder folgen dem gespeicherten Zeiger des neuen Ziels (nie Reste eines anderen)
        ort = _ort(z, serie, ziel_art, folge)
        if ort is not None:
            z = replace(
                z, ziel=ziel_art, serie_id=serie.id, datei=ort.datei, index=ort.index,  # type: ignore[arg-type]
                track=ort.track, position_s=ort.position_s,
            )
        else:
            z = replace(z, ziel=ziel_art, serie_id=serie.id, datei=None, index=0, track=0, position_s=0.0)  # type: ignore[arg-type]
        if not z.kein_selbststart:
            out.append(ev.TonSpielen("hinweis"))
        else:
            out.append(
                _prot("INFO", "start_strom", "pausiert", vorgang, uid=uid) if start_grund == "strom"
                else _prot("INFO", "dienst_neustart", "pausiert", vorgang, uid=uid)
            )
        return z, out
    # Start mit Polster (5.2): Start-Track da, aber das Polster fehlt (Folge halb geholt): das Ziel anfragen und warten wie bei einem fehlenden Track. Nur mit Selbststart
    # (hier ist es immer erlaubt: „stumm“ und ``kein_selbststart`` sind oben abgezweigt, der Lernmodus vor ``_entscheiden``). Antwortet die App mit ``ZielHolen(ende, offline)``,
    # spielt ``_ende_nach_warten`` sofort (GB-9).
    if selbststart_erlaubt(z):
        pz = _polster_fehlt(z, serie, ziel_art, folge, vorgang, jetzt)
        if pz is not None:
            return _warten_beginnen(z, uid, vorgang, pz, jetzt, art="polster")
    z, start = _start(z, serie, vorgang, jetzt, ziel_art, folge)  # type: ignore[arg-type]
    return z, out + start


def _warten_beginnen(
    z: Zustand, uid: str, vorgang: str, ziel: ev.Ziel, jetzt: Jetzt, *, art: Literal["serie_fehlt", "folge_fehlt", "nur_lesezeichen", "polster"], aus_still: bool = False
) -> tuple[Zustand, Ausgabe]:
    """Das Ziel des aufgelegten Tobies fehlt: warten (OÜ-A8; Design 4 und 7.2). Zustand ``pausiert``, der Tobie liegt, es spielt nichts.

    Wird dieses Ziel schon geholt (``holen``), geht es gleich weiter wie bei ``ZielHolen(laeuft)`` (Ton, Ring). Sonst fragt die Sitzung
    mit ``SyncBedarf("ziel_fehlt", ziel)`` und wartet still (Antwortfrist ``MEDIEN_ANTWORT_FRIST_S``, kein Ton, kein Ring). ``art``: Art des fehlenden Ziels; bei
    ``nur_lesezeichen`` beginnt die 2-Minuten-Frist jetzt (``k3_seit``, P2). ``aus_still``: das Warten kommt aus dem Stillsein (Ton ``holen`` einmal: beim Beginn des Holens, sonst beim Start)."""
    out: Ausgabe = [_prot("INFO", "medien_warten", "beginn", vorgang, uid=uid, serie=ziel.serie_id, folge=ziel.folge, art=art, aus_still=aus_still)]
    z = _ruhe(
        replace(z, figur=Figur(vorgang, uid, "serie")),
        modus="pausiert", ziel=None, serie_id=None, datei=None, index=0, track=0, position_s=0.0,
        still_grund=None, still_ziel=None, wartet_daten=None, daten_protokolliert=False,
        medien_ziel=ziel, medien_seit=jetzt.mono, medien_wartet_bis=jetzt.mono + MEDIEN_ANTWORT_FRIST_S, letzte_datei=None,
        medien_art=art, k3_seit=jetzt.mono if art == "nur_lesezeichen" else None, holen_seit=None, aus_still=aus_still,
    )
    if z.holen is not None and z.holen[0] == ziel:
        z, mehr = _holen_laeuft_warten(z, jetzt)
        return z, out + mehr
    return z, out + [ev.SyncBedarf("ziel_fehlt", ziel=ziel)]


def _holen_laeuft_warten(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Das Holen des Ziels, auf das die Sitzung wartet, läuft (OÜ-W1): die Antwortfrist ist erfüllt, Ton ``holen`` höchstens alle 10 s (auch bei ``aus_still``, Ü3-B10; dann spielt der Start keinen zweiten).

    Am Anfang beginnt das Netz (``holen_seit``) bei **diesem** Aufruf, nicht bei einem älteren ``holen[1]``: ein Holen, das schon lange läuft, hat seinen Fortschritt
    nicht vor dem Warten gemeldet, und das Netz würde das Warten sofort beenden. Die 2 Minuten gibt es nur noch bei ``nur_lesezeichen`` (``k3_seit``, nicht neu gesetzt).
    Im Warten am Ende (``beendet``, W1-S4) bleibt die Frist, wie sie ist (ohne Frist oder die der Restregel, R2-5)."""
    assert z.holen is not None
    if z.leise_luecke:
        return z, []  # stille Frist (4.1 Punkt 6): auch ein erneutes ``laeuft`` spielt keinen Ton; der Ton kommt mit dem Ablauf der Frist
    if z.modus != "beendet":
        z = replace(z, medien_wartet_bis=None, holen_seit=z.holen_seit if z.holen_seit is not None else jetzt.mono)
    if z.holen_ton_zuletzt is None or jetzt.mono - z.holen_ton_zuletzt >= HOLEN_TON_ABSTAND_S - _EPS:
        # Ü3-B10: auch aus dem Stillsein kommt der Ton, wenn das Holen beginnt; er kommt genau einmal je Warten aus dem Stillsein (``aus_still`` ist danach aus,
        # der Start spielt keinen zweiten). Sperrt die 10-s-Grenze den Ton, bleibt ``aus_still`` und der Start spielt ihn.
        return replace(z, holen_ton_zuletzt=jetzt.mono, aus_still=False if z.modus != "beendet" else z.aus_still), [ev.TonSpielen("holen")]
    return z, []


def _start_nach_warten(z: Zustand, jetzt: Jetzt, polster: bool) -> tuple[Zustand, Ausgabe] | None:
    """Ist das Ziel des wartenden Tobies jetzt da? Dann startet es am Lesezeichen (OÜ-W4, OÜ-S9); sonst ``None``. Kam das Warten aus dem Stillsein (``aus_still``),
    kommt zuerst der Ton ``holen``, falls er in diesem Warten noch nicht kam (R2-8, Ü3-B10); sonst ohne Ton (er kam beim Beginn des Holens).

    ``polster`` (Start mit Polster 5.2): nur ``_bibliothek`` (Warten am Anfang) ruft mit ``True``: Wird dieses Ziel geholt (``_holt``) und ist das Polster ab dem endgültigen
    Start-Ort nicht erfüllt, ist das Ziel noch nicht „da“ (``None``, die Sitzung wartet weiter). Alle Ausgänge des Wartens (``_ende_nach_warten``) und das Stillsein rufen mit ``False``."""
    f = z.figur
    zuo = z.konfig.zuordnungen.get(f.uid) if (f is not None and f.uid is not None and z.konfig is not None) else None
    if zuo is None or zuo.typ not in ("serie", "folge") or _ziel_fehlt_art(z, zuo, jetzt) is not None:
        return None
    serie = _serie(z, zuo.serie_id)
    if serie is None or f is None:
        return None
    folge = zuo.folge if zuo.typ == "folge" else None
    if polster and _holt(z, serie.id, zuo.typ, folge) and not _polster_ok(z, serie, f.vorgang, jetzt, zuo.typ, folge):
        return None
    ton: Ausgabe = [ev.TonSpielen("holen")] if z.aus_still else []
    z, start = _start(z, serie, f.vorgang, jetzt, zuo.typ, folge)
    log = _prot("INFO", "zugeordnet", "ok", f.vorgang, uid=f.uid, art=zuo.typ, ziel=zuo.typ, serie=serie.id, folge=folge)
    return z, ton + [log] + start


def _holen_loeschen(z: Zustand, ziel: ev.Ziel | None) -> Zustand:
    """``holen`` löschen, wenn es dieses Ziel ist (OÜ-W3, OÜ-W8; ein Holen für ein anderes Ziel läuft weiter)."""
    if z.holen is not None and ziel is not None and z.holen[0] == ziel:
        return replace(z, holen=None)
    return z


def _ende_nach_warten(z: Zustand, jetzt: Jetzt, grund: str, ende_grund: str | None = None) -> tuple[Zustand, Ausgabe]:
    """Das Warten am Anfang endet, ohne dass es das Ziel gibt (OÜ-W2, OÜ-W3, OÜ-W6 bis OÜ-W9). ``grund``: ``antwortfrist``, ``frist`` (K3), ``netz``, ``ende``.

    Ist das Ziel inzwischen doch da, startet es. **Serie da, nur Lesezeichen-Folge oder -Track fehlt (K3, P2):** die nächste vorhandene Folge (``zeiger_folge_fehlt``);
    ein Folgen-Tobie ohne weiteren Track gilt als „Folgen-Ziel fehlt“. Sonst (Serie oder Folgen-Ziel fehlt) beginnt das Stillsein ``fehlt``: ``holen`` für dieses Ziel
    wird gelöscht, der Ton ``fehlt`` kommt einmal je Auflegen (P9). ``holen`` bleibt sonst (nur ``ZielHolen(ende)`` löscht es)."""
    f = z.figur
    aus_still = z.aus_still
    ziel = z.medien_ziel
    z = _ohne_warten(z)
    zuo = z.konfig.zuordnungen.get(f.uid) if (f is not None and f.uid is not None and z.konfig is not None) else None
    if f is None or f.uid is None or zuo is None or zuo.serie_id is None:
        # im Ablauf nicht erreichbar (OÜ-W11 fängt das Entfernen vorher); sicherheitshalber Stillsein statt eines Zustands ohne Ziel
        return _still_beginnen(z, "ohne_zuordnung", jetzt, ton=None) if f is not None else (z, [])
    out: Ausgabe = [_prot("INFO", "medien_warten", "ende", f.vorgang, uid=f.uid, grund=grund, serie=zuo.serie_id)]
    fertig = _start_nach_warten(replace(z, aus_still=aus_still), jetzt, polster=False)  # alle Ausgänge spielen, was da ist (5.2, GB-1)
    if fertig is not None:
        return fertig[0], out + fertig[1]
    fehlt = _ziel_fehlt_art(z, zuo, jetzt)
    art = fehlt[1] if fehlt is not None else "serie_fehlt"
    serie = _serie(z, zuo.serie_id)
    if art == "lesezeichen" and serie is not None and zuo.typ == "folge" and fehlt is not None and zuo.folge is not None:
        # Folgen-Tobie, Lesezeichen-Track fehlt: weiter ab dem nächsten vorhandenen Track **nach** dem Lesezeichen, nie davor. Gibt es keinen, gilt „Folgen-Ziel fehlt“.
        anzahl = len(pointer.tracks_von(serie, zuo.folge))
        ab = _ziel_in_fassung(serie, zuo.folge, fehlt[0].lesezeichen_track, fehlt[0].lesezeichen_position_s)[0]  # ``Ziel`` trägt Original-Koordinaten, ``tracks`` zählt in der Fassung
        if not any(not pointer.track_fehlt(serie, zuo.folge, i) for i in range(ab, anzahl)):
            art = "folge_fehlt"
    if art == "lesezeichen" and serie is not None:
        ton: Ausgabe = [ev.TonSpielen("holen")] if aus_still else []  # CB8: wie OÜ-W4
        # Lücke ohne Netz 4.3: nur „kommt nie“ (und Fristen) überspringen; endet das Holen aus einem Grund, der später noch gehen kann, wartet die Sitzung am Zeiger
        spaeter = grund == "ende" and ende_grund is not None and ende_grund not in GRUENDE_KOMMT_NIE and ende_grund != "abgehoben" and selbststart_erlaubt(z)
        z, start = _start(z, serie, f.vorgang, jetzt, zuo.typ, zuo.folge if zuo.typ == "folge" else None, luecke_warten=spaeter)
        return z, out + ([] if spaeter else ton) + start
    ziel = fehlt[0] if fehlt is not None else (ziel if ziel is not None else ev.Ziel(zuo.serie_id, folge=zuo.folge if zuo.typ == "folge" else None))
    z = _holen_loeschen(z, ziel)
    z, still = _still_beginnen(z, "fehlt", jetzt, ziel=ziel, ton=None if z.still_angesagt else "fehlt", ende_grund=ende_grund or grund)
    return z, out + still


def _warten_am_ende_bereit(z: Zustand, mit_polster: bool, auch_ohne_holen: bool = False) -> bool:
    """Warten am Ende (S4): Ist der Track oder die Folge, auf die der Zeiger zeigt, jetzt da?

    ``mit_polster`` (Start mit Polster 5.3): zusätzlich muss das Polster ab dem Zeiger (Position 0) erfüllt sein, wenn diese Folge geholt wird. Nur ``BibliothekGeladen`` nach einer
    **lauten** Lücke ruft mit ``True``; die stille Frist, ``ZielHolen(ende)`` und das Netz (GB-2) spielen, sobald der Track da ist.
    ``auch_ohne_holen`` (Tobias 10.12., CR-3): Im stillen Warten, solange ein Sync läuft (``BibliothekGeladen.sync_laeuft``), gilt das Polster auch ohne Holen: erst ab ``POLSTER_S``
    ab der Lücken-Stelle oder wenn der Rest der Folge vollständig da ist (``polster_erfuellt``); sonst stottert die Box, wenn der Hauptteil die Stücke einzeln bringt."""
    serie = _serie(z, z.serie_id)
    if serie is None or z.datei is None or z.datei not in serie.folgen or pointer.track_fehlt(serie, z.datei, z.track):
        return False
    if mit_polster and (auch_ohne_holen or _holt(z, serie.id, z.ziel, z.datei)):
        return pointer.polster_erfuellt(serie, z.datei, z.track, 0.0, POLSTER_S)
    return True


def _polster_pruefen(z: Zustand, serie: ev.Serie, vorgang: str | None, jetzt: Jetzt, art: str, folge: str | None) -> tuple[bool, _StartOrt]:
    """Ist das Polster ab dem **endgültigen** Start-Ort des Ziels erfüllt (``_start_ort`` ohne Nebenwirkung, GB-7)? Ein Ort, den ``_start`` anders behandelt (leere Serie,
    Restregel in eine noch nicht vorhandene Folge, R2-5), gilt als erfüllt: dort wartet oder meldet ``_start`` selbst."""
    so = _start_ort(z, serie, vorgang, jetzt, art, folge)
    if so.ort is None or so.ort.noch_nicht_da:
        return True, so
    ort = so.ort
    _, track, position_s = _abspielen_ort(so.z, so.serie, ort.datei, ort.track, ort.position_s, vorgang, so.z.gen + 1, art)
    return pointer.polster_erfuellt(so.serie, ort.datei, track, position_s, POLSTER_S), so


def _polster_ok(z: Zustand, serie: ev.Serie, vorgang: str | None, jetzt: Jetzt, art: str, folge: str | None) -> bool:
    return _polster_pruefen(z, serie, vorgang, jetzt, art, folge)[0]


def _polster_fehlt(z: Zustand, serie: ev.Serie, art: str, folge: str | None, vorgang: str | None, jetzt: Jetzt) -> ev.Ziel | None:
    """Beim Auflegen (Entscheidung A7, nur mit Selbststart; Start mit Polster 5.2): Ist der Start-Track da, aber das Polster nicht erfüllt (Folge halb geholt)? Dann das Ziel für
    ``SyncBedarf("ziel_fehlt", ziel)``, sonst ``None``. **Keine** Art von ``_ziel_fehlt_art`` (GB-1): Alle Ausgänge des Wartens, der Hauptknopf, „stumm“, Lernmodus, ``kein_selbststart``
    und der Neustart kennen das Polster nicht.

    Das Lesezeichen im Ziel ist das **wirksame** (Ablauf und Restregel schon angewandt, wie ``_ziel_fehlt_art``): Hat die Restregel den Start in die nächste Folge gelegt, steht dort
    ``lesezeichen_folge`` = diese Folge, Track 0, ohne Position; sonst die gespeicherte Position im Original (ohne Rücksprung)."""
    ok, so = _polster_pruefen(z, serie, vorgang, jetzt, art, folge)
    if ok or so.ort is None:
        return None
    ort = so.ort
    roh = _ort(so.z, so.serie, art, folge)
    if roh is not None and (roh.datei, roh.track, roh.position_s) == (ort.datei, ort.track, ort.position_s):
        zeiger = z.zeiger.get(pointer.schluessel(art, serie.id, folge or ""))  # type: ignore[arg-type]
        position = zeiger.position_s if (zeiger is not None and zeiger.datei == ort.datei) else None
        track = zeiger.track if (position is not None and zeiger is not None and serie.kopie_art.get(ort.datei) is not None) else ort.track  # Original-Koordinaten (T3)
        return ev.Ziel(serie.id, serie.ordner, folge, ort.datei, track, position)
    return ev.Ziel(serie.id, serie.ordner, folge, ort.datei, ort.track, None)


def _ende_am_ende(z: Zustand, grund: str, jetzt: Jetzt, ende_grund: str | None = None, *, von_ziel_holen: bool = False) -> tuple[Zustand, Ausgabe]:
    """Ausgang des Wartens am Ende (``ZielHolen(ende)``, Netz, Frist; Start mit Polster 5.3, GB-2): Ist der Track inzwischen da, spielt die Sitzung ihn **ohne** Polster und der Zeiger
    bleibt in der Folge; sonst endet das Warten wie ein Folgenende (``_warten_ende_am_ende``).

    Lücke ohne Netz 4.3 (``von_ziel_holen``, ``ende_grund`` = Grund von ``ZielHolen(ende)``): „kommt nie“ (``GRUENDE_KOMMT_NIE``), „vergeblich“ (``None``: der Lauf ist fertig und der Teil fehlt
    weiter) und ``abgehoben`` beenden das Warten wie heute; jeder andere Grund (später) führt ins stille Warten (``_luecke_still_beginnen``)."""
    if _warten_am_ende_bereit(z, mit_polster=False) and z.figur is not None and z.ziel is not None:
        serie = _serie(z, z.serie_id)
        if serie is not None:
            return _start(z, serie, z.figur.vorgang, jetzt, z.ziel, z.datei if z.ziel == "folge" else None, auto=True)
    if von_ziel_holen and ende_grund is not None and ende_grund not in GRUENDE_KOMMT_NIE and ende_grund != "abgehoben" and z.figur is not None:
        return _luecke_still_beginnen(z, jetzt, ende_grund)
    return _warten_ende_am_ende(z, grund, jetzt)


def _luecke_still_beginnen(z: Zustand, jetzt: Jetzt, grund: str | None = None) -> tuple[Zustand, Ausgabe]:
    """Das stille Warten beginnt (Lücke ohne Netz 4.2): Warten am Ende ohne Holen. Ton ``luecke`` einmal je Lücke (``luecke_angesagt``), Ring und Status ``still``; die stille Frist
    und die Netzfrist entfallen. ``luecke_still_seit`` bleibt, wenn es für diese Lücke schon gesetzt ist (T1: nicht verlängert durch neue Anfragen oder wackliges Netz)."""
    if z.luecke_still and z.medien_ziel is not None:
        return z, []  # schon im stillen Warten (zum Beispiel eine zweite Ablehnung nach dem Hauptknopf)
    vorgang = z.figur.vorgang if z.figur else None
    seit = z.luecke_still_seit if z.luecke_still_seit is not None else jetzt.mono
    z = replace(z, luecke_still=True, luecke_still_seit=seit, stille_bis=None, leise_luecke=False, medien_wartet_bis=None)
    out: Ausgabe = [_prot("INFO", "luecke_still", "beginn", vorgang, grund=grund, serie=z.serie_id, folge=z.datei, track=z.track)]
    if not z.luecke_angesagt:
        out.append(ev.TonSpielen("luecke"))
        z = replace(z, luecke_angesagt=True, still_ton_zuletzt=jetzt.mono)
    return z, out


def _luecke_ziel(z: Zustand) -> ev.Ziel | None:
    """Das Ziel mit dem Lesezeichen am fehlenden Teil für ``SyncBedarf`` im stillen Warten (Hauptknopf, Wiederholung)."""
    serie = _serie(z, z.serie_id)
    if serie is None or z.medien_ziel is None or z.datei is None:
        return None
    return ev.Ziel(serie.id, serie.ordner, z.medien_ziel.folge, z.datei, z.track, z.position_s)


def _ohne_holen_warten(z: Zustand) -> bool:
    """Wartet die Sitzung am Ende, ohne dass für ihr Ziel geholt wird (stille Frist ohne ``laeuft`` oder stilles Warten)?"""
    return z.modus == "beendet" and z.medien_ziel is not None and (z.holen is None or z.holen[0] != z.medien_ziel)


def _luecke_vor(z: Zustand, vorgang: str | None, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """„Vor“ im Warten am Ende ohne Holen (4.2, F2, T2): Fehlt ein Track und liegt dahinter in derselben Folge ein vorhandener, geht es dorthin; sonst (nur die nächste Folge fehlt, oder
    nichts mehr da) bewirkt „Vor“ nichts."""
    serie = _serie(z, z.serie_id)
    if serie is None or z.datei is None or z.datei not in serie.folgen or z.ziel is None:
        return z, []
    tracks = pointer.tracks_von(serie, z.datei)
    j = next((i for i in range(z.track + 1, len(tracks)) if not pointer.track_fehlt(serie, z.datei, i)), None)
    if j is None:
        return z, []
    befehl, track, position_s = _abspielen_ort(z, serie, z.datei, j, 0.0, vorgang, z.gen + 1, z.ziel)
    z = replace(z, track=track, position_s=position_s)
    z, sp = _speichern(z, "trackwechsel", jetzt)
    z = _ruhe(z, modus="spielt", letzte_speicherung=jetzt.mono, gen=z.gen + 1, abschnitt_auto=False, **_MEDIEN_AUS, **_STILL_AUS)
    return z, sp + [befehl]


def _warten_ende_am_ende(z: Zustand, grund: str, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Das Warten am Ende (S4) endet ohne den Track: wie heutiges Folgenende (7.2). Der Zeiger geht auf die nächste vorhandene Folge (Serie) bzw. an den
    Anfang der Folge (Folgen-Tobie) und wird gespeichert; der Zustand bleibt ``beendet``, der nächste Hauptknopf spielt von dort."""
    vorgang = z.figur.vorgang if z.figur else None
    z = _ohne_warten(z)
    out: Ausgabe = [_prot("INFO", "medien_warten", "ende_am_ende", vorgang, grund=grund)]
    serie = _serie(z, z.serie_id)
    if serie is not None and serie.folgen and z.datei is not None and z.ziel is not None:
        if z.datei in serie.folgen and pointer.track_fehlt(serie, z.datei, z.track):
            # Track-Lücke: zuerst die übrigen vorhandenen Tracks derselben Folge hinter der Lücke (7.3 „ohne Holen“), erst dann die nächste Folge
            tracks = pointer.tracks_von(serie, z.datei)
            j = next((i for i in range(z.track + 1, len(tracks)) if not pointer.track_fehlt(serie, z.datei, i)), None)
            if j is not None:
                befehl, t, p = _abspielen_ort(z, serie, z.datei, j, 0.0, vorgang, z.gen + 1)
                z = replace(z, gen=z.gen + 1, modus="spielt", ende=None, track=t, position_s=p, letzte_speicherung=jetzt.mono, abschnitt_auto=True)
                z, sp = _speichern(z, "trackwechsel", jetzt)
                return z, out + sp + [befehl]
        if z.ziel == "folge":
            z = replace(z, track=0, position_s=0.0)
        else:
            n = pointer.naechste(serie, z.datei, z.index, False)
            z = replace(z, datei=n.datei, index=n.index, track=0, position_s=0.0)
        z, sp = _speichern(z, "folgenende", jetzt)
        out += sp
    return replace(z, folge_fertig=True), out  # das Warten endet ohne den Track: wie Folgenende (nur hier, nicht beim Weiterspielen oben)


def _ziel_still_vorbereiten(z: Zustand, jetzt: Jetzt) -> Zustand:
    """Endet das Warten am Anfang oder das Stillsein, ohne dass etwas spielt (``stumm``, Lernmodus, ``kein_selbststart``), setzt es still das Ziel, das der Hauptknopf
    später spielt: das Ziel selbst, wenn es da ist (auch am Lesezeichen laut ``pointer``). Fehlt Serie oder Folge, bleibt der Tobie ohne Ziel (der Aufrufer geht dann ins
    Stillsein ``fehlt``; Ohne Überraschung gibt es kein Ersatz-Hörspiel mehr, R2-12)."""
    f = z.figur
    zuo = z.konfig.zuordnungen.get(f.uid) if (f is not None and f.uid is not None and z.konfig is not None) else None
    if zuo is None or zuo.typ not in ("serie", "folge") or zuo.serie_id is None:
        return z
    art: str = zuo.typ
    folge = zuo.folge if zuo.typ == "folge" else None
    serie = _serie(z, zuo.serie_id)
    ort = _ort(z, serie, art, folge) if serie is not None else None
    if serie is None or ort is None:
        return z
    return replace(z, ziel=art, serie_id=serie.id, datei=ort.datei, index=ort.index, track=ort.track, position_s=ort.position_s)  # type: ignore[arg-type]


def _still_verlassen(z: Zustand, jetzt: Jetzt) -> Zustand:
    """Das Stillsein endet, ohne zu spielen (OÜ-S10, OÜ-S15): der Tobie hat still sein Ziel, der nächste Hauptknopf spielt (``pausiert``, unter „stumm“ ``gehalten``)."""
    return _ziel_still_vorbereiten(replace(z, **_STILL_AUS), jetzt)


def _still_zu_warten(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Das Stillsein ``fehlt`` geht ins Warten, weil die Ziel-Phase für das Ziel läuft (OÜ-S5, OÜ-S15): Ton ``holen`` und Komet (``aus_still``, Ü3-B10). Ist das Ziel schon da,
    startet es mit dem Ton ``holen`` (OÜ-W4)."""
    f = z.figur
    zuo = z.konfig.zuordnungen.get(f.uid) if (f is not None and f.uid is not None and z.konfig is not None) else None
    if f is None or f.uid is None or zuo is None or zuo.typ not in ("serie", "folge"):
        return z, []
    fehlt = _ziel_fehlt_art(z, zuo, jetzt)
    if fehlt is None:
        z = replace(z, aus_still=True, **_STILL_AUS)
        return _start_nach_warten(z, jetzt, polster=False) or (z, [])
    return _warten_beginnen(z, f.uid, f.vorgang, fehlt[0], jetzt, art=_art_von(fehlt), aus_still=True)


def _still_hauptknopf(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """OÜ-S12: Hauptknopf kurz im Stillsein. Löscht ``kein_selbststart`` (der Druck zeigt, dass das Kind hören will), wiederholt die Ansage (höchstens alle 10 s,
    die erste zählt mit; P3) und fragt bei ``fehlt`` das Ziel neu an (OB16; unter „stumm“ ohne Ziel und mit dem Hinweiston)."""
    z = replace(z, kein_selbststart=False)
    if z.still_grund == "fehlt" and z.still_ziel is not None and z.holen is not None and z.holen[0] == z.still_ziel and selbststart_erlaubt(z):
        return _still_zu_warten(z, jetzt)  # CB4: das Ziel wird schon geholt: wie OÜ-S5 ins Warten (Komet), keine Ansage
    out: Ausgabe = []
    if z.still_ton_zuletzt is None or jetzt.mono - z.still_ton_zuletzt >= STILL_ANSAGE_ABSTAND_S - _EPS:
        ton = "hinweis" if z.stumm else {"ohne_zuordnung": "unbekannt", "gesperrt": "gesperrt", "fehlt": "fehlt"}[z.still_grund or "fehlt"]
        out.append(ev.TonSpielen(ton))  # type: ignore[arg-type]
        z = replace(z, still_ton_zuletzt=jetzt.mono, still_angesagt=z.still_angesagt or ton != "hinweis")  # CB6
    if z.still_grund == "fehlt" and z.still_ziel is not None:
        out.append(ev.SyncBedarf("ziel_fehlt") if z.stumm else ev.SyncBedarf("ziel_fehlt", ziel=z.still_ziel))
    return z, out


def _still_konfig(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """``KonfigGeladen`` im Stillsein (OÜ-S1 bis OÜ-S4)."""
    f = z.figur
    assert z.konfig is not None
    if f is None or f.uid is None or z.still_grund == "gesperrt":
        return z, []
    neu = z.konfig.zuordnungen.get(f.uid)
    if neu is None:
        if z.still_grund == "fehlt":  # S4: Zuordnung entfernt
            ton = "unbekannt" if selbststart_erlaubt(z) else None
            return _still_beginnen(z, "ohne_zuordnung", jetzt, ton=ton, vorab=[ev.Melden("unbekannt", f.uid, None)])
        return z, []  # S2
    if z.still_grund == "fehlt":
        neu_ziel = ev.Ziel(neu.serie_id, folge=neu.folge if neu.typ == "folge" else None) if (
            neu.typ in ("serie", "folge") and neu.serie_id is not None
        ) else None
        if neu_ziel is not None and neu_ziel == z.still_ziel:
            return z, []  # S2: für diesen Tobie nichts geändert
    # S1 (ohne Zuordnung, jetzt da) und S3 (zeigt anders)
    if neu.typ == "aktion" or selbststart_erlaubt(z):
        return _entscheiden(replace(z, **_STILL_AUS), f.uid, f.vorgang, jetzt, melden=False)  # wie Auflegen (A7, A8); ``still_angesagt`` bleibt (B3)
    fehlt = _ziel_fehlt_art(z, neu, jetzt)
    if fehlt is None or fehlt[1] == "lesezeichen":
        if neu.typ in ("serie", "folge") and not z.bibliothek_da:
            return _entscheiden(replace(z, **_STILL_AUS), f.uid, f.vorgang, jetzt, melden=False)  # A6: warten auf die Bibliothek
        return _still_verlassen(z, jetzt), []
    ziel = fehlt[0]
    return _still_beginnen(z, "fehlt", jetzt, ziel=ziel, nachher=[ev.SyncBedarf("ziel_fehlt") if z.stumm else ev.SyncBedarf("ziel_fehlt", ziel=ziel)])


def _daten_pruefen(z: Zustand, jetzt: Jetzt, *, ablauf: bool = False) -> tuple[Zustand, Ausgabe]:
    """Warten auf Daten (OÜ-D1, OÜ-D2, OÜ-D4): Ist jetzt alles da, wird entschieden (A4 bis A10a). Ohne Zuordnung oder mit Aktion genügt die Konfiguration (D1);
    mit Zuordnung braucht es auch die Bibliothek (D2), außer die 15 s sind um (``ablauf``, D4: das Ziel gilt als fehlend)."""
    f = z.figur
    if f is None or z.konfig is None:
        return z, []
    zuo = z.konfig.zuordnungen.get(f.uid) if f.uid is not None else None
    braucht_bibliothek = zuo is not None and zuo.typ in ("serie", "folge") and zuo.serie_id is not None
    if braucht_bibliothek and not z.bibliothek_da and not ablauf:
        return z, []
    if z.lernt and f.uid is not None:
        # CB3: wie beim Auflegen geht der Lernmodus vor der Entscheidung (Lernwarten: melden, Frist, nichts spielt)
        z = replace(z, wartet_daten=None, daten_protokolliert=False)
        return _lern_warten(z, f.uid, f.vorgang, zuo, jetzt)
    return _entscheiden(z, f.uid, f.vorgang, jetzt, melden=True, ablauf=ablauf)


def _start_entscheiden(
    z: Zustand, jetzt: Jetzt, start_strom: bool | None, *, aktiv: bool
) -> tuple[Zustand, Literal["strom", "ohne", "warten"]]:
    """HW8: Gilt der Start als „durch Strom“? Verbraucht den Start-Tobie (``start_offen``); später aufgelegte Tobies spielen immer.

    ``strom``: Strom am Eingang beim Start, der Tobie bleibt still. ``ohne``: spielt wie bisher. ``warten``: Strom noch unbekannt, die Frist
    ``STROM_START_WARTEN_S`` seit ``Bereit`` läuft noch und ``Bereit.strom_warten`` ist gesetzt. ``aktiv=False``: Dienst-Neustart, „stumm“
    oder Aktionskarte regeln es selbst."""
    if start_strom is not None:
        return z, "strom" if start_strom else "ohne"
    if not z.start_offen:
        return z, "ohne"
    z = replace(z, start_offen=False)
    if not aktiv or jetzt.mono - z.start_mono > START_TOBIE_FENSTER_S:
        return z, "ohne"
    wert = z.strom.wert
    if wert is not None:
        return z, "strom" if wert else "ohne"
    if z.strom_warten and jetzt.mono - z.start_mono < STROM_START_WARTEN_S:
        return z, "warten"
    return z, "ohne"


def _start_warten_ende(z: Zustand, jetzt: Jetzt, strom: bool) -> tuple[Zustand, Ausgabe]:
    """Das Warten auf die erste Strom-Messung endet (Messung da oder Frist um): der Tobie wird jetzt behandelt (HW8)."""
    f = z.figur
    z = replace(z, strom_wartet_bis=None)
    if f is None:
        return z, []
    z, out = _auflegen(z, f.uid, f.vorgang, jetzt, start_strom=strom)
    return z, [_prot("INFO", "start_strom", "mit_strom" if strom else "ohne_strom", f.vorgang, uid=f.uid)] + out


def _lader(z: Zustand, e: ev.LaderGeaendert, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    z = replace(z, strom=z.strom.mit(e))
    if z.strom_wartet_bis is not None and z.strom.wert is not None:
        return _start_warten_ende(z, jetzt, z.strom.wert)
    return z, []


def _lern_warten(
    z: Zustand, uid: str, vorgang: str, zuo: ev.Zuordnung | None, jetzt: Jetzt
) -> tuple[Zustand, Ausgabe]:
    """Im Lernmodus aufgelegt (Entscheidung H, 07.11.): nichts spielen, still auf HA warten.

    Es kommt nur der Lernton (``learn``). Der Eintrag in ``unknown.json`` läuft wie bisher
    (``Melden("unbekannt")``, ``learn`` meldet zusätzlich ``gelernt``). Die Wartefrist läuft auf ``mono``.
    """
    bekannt = zuo is not None
    aktion = zuo is not None and zuo.typ == "aktion"
    art: Literal["serie", "unbekannt", "gesperrt", "aktion"] = "aktion" if aktion else ("serie" if bekannt else "unbekannt")
    out: Ausgabe = []
    if not bekannt:
        out.append(ev.Melden("unbekannt", uid, None))
    out.append(_prot("INFO", "lern_warten", "beginn", vorgang, uid=uid, bekannt=bekannt, frist_s=LERN_ANTWORT_FRIST_S))
    z = _ruhe(
        replace(z, figur=Figur(vorgang, uid, art)),
        modus="pausiert", ziel=None, serie_id=None, datei=None, index=0, track=0, position_s=0.0,
        lern_wartet_bis=jetzt.mono + LERN_ANTWORT_FRIST_S, lern_ziel=zuo,
    )
    return z, out


def _lern_warten_ende(z: Zustand, grund: str, jetzt: Jetzt, *, melden: bool = False) -> tuple[Zustand, Ausgabe]:
    """Das Warten endet (Zuordnung, abgelehnt, Frist): der Tobie verhält sich wie bei einem normalen Auflegen.

    ``melden=True`` nur bei „abgelehnt“ für einen unbekannten Tobie: Die Outbox hat den Eintrag gelöscht, der
    Tobie wird wieder als „unbekannt“ gemeldet (Entscheidung H, 07.11.).
    """
    f = z.figur
    if f is None or f.uid is None or z.lern_wartet_bis is None:
        return replace(z, lern_wartet_bis=None, lern_ziel=None), []
    z, out = _auflegen(z, f.uid, f.vorgang, jetzt, warten=False, melden=melden, entschieden=True)  # kein_selbststart bleibt (P10, CB1)
    return z, [_prot("INFO", "lern_warten", grund, f.vorgang, uid=f.uid)] + out


def _bestaetigt(z: Zustand, e: ev.Bestaetigt, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """HA lehnt den gelernten Tobie ab: Das Warten endet sofort (Entscheidung H, 07.11.). Alles andere zählt hier nicht."""
    f = z.figur
    if z.lern_wartet_bis is None or f is None or e.art != "gelernt" or e.grund != "abgelehnt" or e.id != f.uid:
        return z, []
    unbekannt = z.konfig is None or f.uid not in z.konfig.zuordnungen
    return _lern_warten_ende(z, "abgelehnt", jetzt, melden=unbekannt)


def _figur_gemeldet(z: Zustand, uid: str | None, vorgang: str, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    f = z.figur
    # Wiedermeldung derselben vorgang-ID (9.1, 9.2)
    if f is not None and f.vorgang == vorgang:
        if z.modus == "unbekannt":
            return _leser_zurueck(z, jetzt)
        return z, []

    if z.lern_wartet_bis is not None and f is not None and f.uid == uid:
        # derselbe Tobie nach verlorenem REMOVED: das Warten geht weiter (Entscheidung H, 07.11.)
        return replace(z, figur=replace(f, vorgang=vorgang)), []

    if f is not None and f.uid == uid and (z.still_grund is not None or z.wartet_daten is not None or (z.medien_ziel is not None and z.modus != "beendet") or z.luecke_still):
        # OÜ-A1 (auch im Warten am Anfang, CB7): dieselbe Kennung mit neuer Vorgangs-ID (verlorenes REMOVED) im Stillsein, im Warten auf Daten oder im Warten auf Medien: keine zweite Ansage, keine zweite Meldung
        return replace(z, figur=replace(f, vorgang=vorgang)), []

    # OÜ-A2: ein anderer Tobie (oder derselbe nach dem Abheben): alles, was am vorigen hing, fällt
    z = replace(z, folge_fertig=False, **_TOBIE_AUS, **_STILL_AUS)
    out: Ausgabe = []
    if z.modus == "unbekannt":
        out.append(ev.Pausieren("leser_unbekannt"))
        z, sp = _speichern(z, "figurwechsel", jetzt)
        out += sp
        z = _ruhe(z, modus="pausiert")
    elif z.modus == "spielt":
        if f is not None and f.uid == uid:
            # 9.4: dieselbe Figur nach verlorenem REMOVED, nichts geschieht
            return replace(z, figur=replace(f, vorgang=vorgang)), []
        out += _grenze_weg(z)
        z, sp = _speichern(z, "figurwechsel", jetzt)
        out += sp
        z = _ruhe(z, modus="pausiert")
        z, neu = _auflegen(z, uid, vorgang, jetzt)
        if not any(isinstance(c, ev.Abspielen) for c in neu):
            out.append(ev.Pausieren("abgehoben"))
        return z, out + neu
    z, neu = _auflegen(z, uid, vorgang, jetzt)
    return z, out + neu


def _leser_zurueck(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Gleiche Figur kam innerhalb der Frist zurück (9.2)."""
    if z.unbekannt_seit is not None and jetzt.mono - z.unbekannt_seit >= LESER_FRIST_S - _EPS:
        return _pausiere(z, "leser_unbekannt", "pause", jetzt)  # Frist schon abgelaufen (9.2)
    if z.mpd_verloren:
        return _ruhe(z, modus="pausiert"), [_prot("WARNING", "leser_zurueck_mpd_weg", "pausiert", z.figur.vorgang if z.figur else None)]
    z = replace(z, modus="spielt", unbekannt_seit=None)
    if z.stumm:
        z = replace(z, ausblenden=(jetzt.mono, z.wirksam))
    return z, []


def _aufgelegt(z: Zustand, e: ev.Aufgelegt, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    return _figur_gemeldet(z, e.uid, e.vorgang, jetzt)


def _gesperrt(z: Zustand, e: ev.Gesperrt, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    return _figur_gemeldet(z, None, e.vorgang, jetzt)


def _abgehoben(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    if z.figur is None:
        return z, []
    out: Ausgabe = []
    z = replace(
        z, figur=None, hb_abweichungen=0, neustart_uid=None, lern_wartet_bis=None, lern_ziel=None, strom_wartet_bis=None,
        update_wartet=False, update_hinweis=None,  # Box-Update: ein zurückgehaltener Start entfällt mit dem Abheben
        **_MEDIEN_AUS, **_STILL_AUS, **_TOBIE_AUS,  # OÜ-S17, OÜ-D5: alle Felder aus 5.1 fallen
    )
    if z.modus in ("spielt", "unbekannt"):
        out += _grenze_weg(z)
        out.append(ev.Pausieren("abgehoben"))
        z, sp = _speichern(z, "pause", jetzt)
        out += sp
        z = _ruhe(z, modus="pausiert")
    elif z.modus in ("beendet", "gehalten"):
        z = replace(z, modus="pausiert")
    return z, out


def _abgehoben_ereignis(z: Zustand, e: ev.Abgehoben, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    return _abgehoben(z, jetzt)


# --------------------------------------------------------------------------
# Leser
# --------------------------------------------------------------------------


def _leser_ausfall(z: Zustand, e: ev.Ereignis, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    z = replace(
        z, nach_hallo=isinstance(e, ev.LeserHallo), hb_abweichungen=0,
        strom=StromQuellen(z.strom.pisugar, None),  # der Leser-Wert gilt nur für die aktuelle Verbindung (V2), wie in ``idle`` und ``led``
    )
    if z.modus == "spielt" and z.ausblenden is None:
        z = replace(z, modus="unbekannt", unbekannt_seit=jetzt.mono, mpd_bis=None)
    return z, []


def _herzschlag(z: Zustand, e: ev.LeserHerzschlag, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    liegt = z.figur is not None
    if not liegt and not e.present and z.neustart_uid is not None:
        z = replace(z, neustart_uid=None)  # der Tobie vom Neustart liegt nicht mehr da
    if z.nach_hallo:
        z = replace(z, nach_hallo=False)
        if not e.present and liegt:
            # die Figur wurde im Ausfall abgehoben (9.3, „Danach“)
            return _abgehoben(replace(z, hb_abweichungen=0), jetzt)
    if e.present != liegt:
        n = z.hb_abweichungen + 1
        if n >= 2:
            return replace(z, hb_abweichungen=0), [ev.LeserPing()]
        return replace(z, hb_abweichungen=n), []
    return replace(z, hb_abweichungen=0), []


# --------------------------------------------------------------------------
# Player
# --------------------------------------------------------------------------


def _position(z: Zustand, e: ev.PlayerPosition, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Position nur übernehmen, wenn MPD läuft (``spielt``, ``unbekannt``) und Serie,
    Folge und Track zum Zeiger passen; sonst ignorieren (6.3, Entscheidung F)."""
    if (
        z.modus in ("spielt", "unbekannt")
        and not _veraltet(z, e)
        and e.serie_id == z.serie_id
        and e.datei == z.datei
        and e.track == z.track
    ):
        return replace(z, position_s=e.position_s), []
    return z, []


def _track_wechsel(z: Zustand, e: ev.TrackWechsel, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """MPD spielt mit dem nächsten Track derselben Folge weiter: Zeiger nachführen, keine Pause.

    Gilt in jedem Zustand mit laufendem MPD (``spielt`` auch beim Ausblenden und in der
    MPD-Frist, ``unbekannt``); sonst ignoriert."""
    if z.modus not in ("spielt", "unbekannt"):
        return z, []
    if _veraltet(z, e):
        return z, [_prot("DEBUG", "track_wechsel_veraltet", "ignoriert", z.figur.vorgang if z.figur else None, gen=e.gen, aktuell=z.gen)]
    vorgang = z.figur.vorgang if z.figur else None
    serie = _serie(z, z.serie_id)
    n = len(pointer.tracks_von(serie, z.datei)) if serie is not None and z.datei is not None else 0
    if e.serie_id != z.serie_id or e.datei != z.datei or not z.track < e.track < n:
        return z, [_prot("WARNING", "track_wechsel_fremd", "ignoriert", vorgang, serie=e.serie_id, datei=e.datei, track=e.track)]
    z = replace(z, track=e.track, position_s=0.0, abschnitt_auto=True)  # automatischer Wechsel (P25)
    return _speichern(z, "trackwechsel", jetzt)


def _folge_zu_ende(z: Zustand, e: ev.FolgeZuEnde, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Letzter Track zu Ende: Pause, Zeiger je Ziel (Serie: nächste Folge; Folge: zurück auf den Anfang).

    Gilt in jedem Zustand mit laufendem MPD. In ``spielt`` (auch in der MPD-Frist) und in
    ``unbekannt`` folgt ``beendet``; beim Ausblenden wegen „stumm“ folgt ``gehalten``.

    W1 (04.12.): ``teil=True``: die vor einer Lücke abgeschnittene Liste ist zu Ende (7.2): Ist der nächste Track inzwischen da, geht es ohne Ton und
    ohne Pause weiter; fehlt er und wird die Serie geholt, wartet die Sitzung am Track (S4). Fehlt die nächste **Folge** und wird die Serie geholt, wartet sie
    an der Folge (S4). Unter „stumm“ (Ausblenden) startet nie etwas von selbst."""
    if z.modus not in ("spielt", "unbekannt"):
        return z, []
    if _veraltet(z, e):
        return z, [_prot("DEBUG", "folge_zu_ende_veraltet", "ignoriert", z.figur.vorgang if z.figur else None, gen=e.gen, aktuell=z.gen)]
    if e.serie_id != z.serie_id or e.datei != z.datei:
        return z, [_prot("WARNING", "folge_zu_ende_fremd", "ignoriert", z.figur.vorgang if z.figur else None, serie=e.serie_id, datei=e.datei)]
    out: Ausgabe = _grenze_weg(z)
    serie = _serie(z, z.serie_id)
    ausblenden = z.ausblenden is not None
    vorgang = z.figur.vorgang if z.figur else None
    beendete = (z.serie_id, e.datei)
    holt = serie is not None and not ausblenden and not z.stumm and _holt(z, serie.id)
    if e.teil and serie is not None:
        tracks = pointer.tracks_von(serie, e.datei)
        naechst = z.track + 1
        if naechst < len(tracks):
            if ausblenden or z.stumm:
                # „stumm“: nichts startet von selbst; der Zeiger steht auf dem nächsten Track
                z = _ruhe(replace(z, track=naechst, position_s=0.0), modus="gehalten", ende=None)
                z, sp = _speichern(z, "folgenende", jetzt)
                return z, out + sp + [ev.Pausieren("folgenende")]
            j = naechst
            while j < len(tracks) and pointer.track_fehlt(serie, e.datei, j):
                j += 1
            if j < len(tracks) and j == naechst:
                # der nächste Track ist da: weiter, ohne Ton und ohne Pause
                befehl, t, p = _abspielen_ort(z, serie, e.datei, j, 0.0, vorgang, z.gen + 1)
                z, sp = _speichern(replace(z, track=t, position_s=p, abschnitt_auto=True), "trackwechsel", jetzt)
                # der Zustand bleibt, wie er ist (auch ``unbekannt``: die Frist des Lesers läuft weiter, wie bei ``TrackWechsel``)
                return replace(z, gen=z.gen + 1, letzte_speicherung=jetzt.mono), out + sp + [befehl]
            # Lücke bei ``naechst`` (E2: die Liste endet immer vor einer Lücke): mit Holen wie bisher; ohne Holen wartet die Sitzung am fehlenden Track (Lücke ohne Netz 4.1)
            z, warten = _warten_am_ende(
                z, serie, vorgang, jetzt, art=z.ziel or "serie", datei=e.datei, index=z.index, track=naechst, ende=beendete, ton=True, frist=False,
                pausieren=True, leise=True,  # Start mit Polster 4.1: ohne Ton, Ring „spielt“; der Ton kommt nach ``STILLE_S`` (``_medien_takt``)
                ohne_holen=not holt,
            )
            return z, out + warten
    if serie is not None and serie.folgen and z.ziel != "folge":
        # L2: fehlt die nächste Folge in ``soll`` (mit oder ohne Holen), bleibt die Box an ihr stehen; nichts überspringt sie, nur weil sie fehlt
        nxt = pointer.naechste(serie, e.datei, z.index, True)
        if nxt.fehlt and (ausblenden or z.stumm):
            # „stumm“ (GB-9): nichts startet von selbst; ``gehalten``, der Zeiger steht auf der fehlenden Folge (wie beim fehlenden Track)
            z = _ruhe(replace(z, datei=nxt.datei, index=nxt.index, track=0, position_s=0.0), modus="gehalten", ende=None)
            z, sp = _speichern(z, "folgenende", jetzt)
            return z, out + sp + [ev.Pausieren("folgenende")]
        if nxt.fehlt:
            z, warten = _warten_am_ende(
                z, serie, vorgang, jetzt, art="serie", datei=nxt.datei, index=nxt.index, track=0, ende=beendete, ton=True, frist=False, pausieren=True, leise=True,
                ohne_holen=not holt,
            )
            return z, out + warten
    z = _ruhe(z, modus="gehalten" if ausblenden else "beendet", ende=None if ausblenden else beendete, folge_fertig=not ausblenden)
    if serie is not None and serie.folgen:
        if z.ziel == "folge":
            z = replace(z, track=0, position_s=0.0)
        else:
            n = pointer.naechste(serie, e.datei, z.index, False)
            z = replace(z, datei=n.datei, index=n.index, track=0, position_s=0.0)
        z, sp = _speichern(z, "folgenende", jetzt)
        out += sp
    out.append(ev.Pausieren("folgenende"))
    return z, out


def _player_fehler(z: Zustand, e: ev.PlayerFehler, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    vorgang = z.figur.vorgang if z.figur else None
    daten = {"art": e.art, "detail": e.detail, "serie": e.serie_id, "datei": e.datei}
    if z.modus not in ("spielt", "unbekannt"):
        return z, [ev.Protokoll("session", "WARNING", "player_fehler", "ignoriert", vorgang, daten)]
    if (e.datei is not None and e.datei != z.datei) or (e.serie_id is not None and e.serie_id != z.serie_id):
        return z, [ev.Protokoll("session", "WARNING", "player_fehler", "fremde_datei", vorgang, daten)]
    if z.mpd_bis is not None:
        return z, [ev.Protokoll("session", "ERROR", "player_fehler", "in_mpd_frist", vorgang, daten)]
    out: Ausgabe = _grenze_weg(z)
    out.append(ev.TonSpielen("fehler"))
    out.append(ev.Pausieren("fehler"))
    out.append(ev.Protokoll("session", "ERROR", "player_fehler", "pausiert", vorgang, daten))
    serie = _serie(z, z.serie_id)
    if e.art in ("datei_fehlt", "datei_unlesbar") and serie is not None and serie.folgen:
        if z.ziel == "folge":  # Folgen-Zeiger: dieselbe Folge, Track 0, Position 0
            z = replace(z, track=0, position_s=0.0)
        else:
            n = pointer.naechste(serie, z.datei or "", z.index, _holt(z, serie.id))  # fehlt sie und wird geholt: der Zeiger zeigt auf sie
            z = replace(z, datei=n.datei, index=n.index, track=0, position_s=0.0)
        z, sp = _speichern(z, "pause", jetzt)
        out += sp
    return _ruhe(z, modus="pausiert"), out


def _verbindung(z: Zustand, e: ev.PlayerVerbindung, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    vorgang = z.figur.vorgang if z.figur else None
    if z.modus == "unbekannt":
        if not e.ok:
            z = replace(z, mpd_verloren=True)
        return z, [ev.Protokoll("session", "ERROR" if not e.ok else "INFO", "mpd_verbindung", "nur_protokoll", vorgang, {"ok": e.ok})]
    if z.modus != "spielt":
        out: Ausgabe = [ev.Protokoll("session", "WARNING" if not e.ok else "INFO", "mpd_verbindung", "nur_protokoll", vorgang, {"ok": e.ok})]
        if e.ok:
            out.append(ev.Pausieren("fehler"))  # defensiv: MPD ist neu, nichts darf spielen (idempotent)
        return z, out
    if not e.ok:
        if z.mpd_bis is not None or z.ausblenden is not None:
            return replace(z, mpd_verloren=True), [ev.Protokoll("session", "ERROR", "mpd_verbindung", "weg", vorgang, {"ok": False})]
        out = [ev.Protokoll("session", "ERROR", "mpd_verloren", "frist_laeuft", vorgang, {"frist_s": MPD_FRIST_S})]
        z, sp = _speichern(z, "pause", jetzt)
        return replace(z, mpd_verloren=True, mpd_bis=jetzt.mono + MPD_FRIST_S), out + sp
    # ok=True
    if not z.mpd_verloren or z.mpd_bis is None:
        return z, [ev.Protokoll("session", "INFO", "mpd_verbindung", "ok", vorgang, {"ok": True})]
    serie = _serie(z, z.serie_id)
    if jetzt.mono < z.mpd_bis and z.figur is not None and serie is not None and z.datei is not None:
        pos = max(0.0, z.position_s - RUECKSPRUNG_S)
        ausgang = "kopfhoerer" if z.kopfhoerer_steckt else "lautsprecher"
        out = [
            ev.AusgangWaehlen(ausgang),
            _abspielen(z, serie, z.datei, z.track, pos, z.figur.vorgang, z.gen + 1),
        ]
        return replace(z, mpd_verloren=False, mpd_bis=None, position_s=pos, letzte_speicherung=jetzt.mono, gen=z.gen + 1), out
    return _mpd_frist_ende(z)


def _mpd_frist_ende(z: Zustand) -> tuple[Zustand, Ausgabe]:
    return _ruhe(z, modus="pausiert"), [ev.Pausieren("fehler")]


# --------------------------------------------------------------------------
# Bedienung
# --------------------------------------------------------------------------


def _pausiere(z: Zustand, grund: str, speicher_grund: str, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    out: Ausgabe = _grenze_weg(z)
    out.append(ev.Pausieren(grund))  # type: ignore[arg-type]
    z, sp = _speichern(z, speicher_grund, jetzt)
    return _ruhe(z, modus="pausiert"), out + sp


def _hauptknopf(z: Zustand, e: ev.Hauptknopf, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    if e.art != "kurz":
        return z, []  # Hauptknopf lang gehört dem Teilautomat `idle`
    if z.lern_wartet_bis is not None:
        return z, [_prot("INFO", "hauptknopf", "ignoriert", z.figur.vorgang if z.figur else None, grund="lern_warten")]
    z = replace(z, kein_selbststart=False)  # OÜ-S12 gilt für jeden kurzen Druck (CB5)
    if z.wartet_daten is not None:
        return z, []  # Warten auf Daten: sonst nichts (CB5)
    if z.still_grund is not None:
        # OÜ-S12 (OÜ-S13 im Lernmodus: nichts)
        return (z, []) if z.lernt else _still_hauptknopf(z, jetzt)
    if z.luecke_still:
        # Lücke ohne Netz 4.2 (GB-7): eigener Zweig vor dem ``medien_ziel``-Zweig: die Ansage wiederholen (höchstens alle 10 s) und neu anfragen
        out: Ausgabe = []
        if z.still_ton_zuletzt is None or jetzt.mono - z.still_ton_zuletzt >= STILL_ANSAGE_ABSTAND_S - _EPS:
            out.append(ev.TonSpielen("luecke"))
            z = replace(z, still_ton_zuletzt=jetzt.mono, luecke_angesagt=True)
        ziel = _luecke_ziel(z)
        if ziel is not None:
            out.append(ev.SyncBedarf("ziel_fehlt", ziel=ziel))
        return z, out
    if z.medien_ziel is not None:
        # Warten auf Medien (E6): nur der Ton ``holen`` als Rückmeldung, höchstens alle 10 s; solange still gewartet wird, nichts
        if _antwortfrist(z) or z.leise_luecke or (z.holen_ton_zuletzt is not None and jetzt.mono - z.holen_ton_zuletzt < HOLEN_TON_ABSTAND_S - _EPS):
            return z, []
        return replace(z, holen_ton_zuletzt=jetzt.mono), [ev.TonSpielen("holen")]
    if z.modus == "spielt" and z.ausschalten:
        return z, [_prot("INFO", "hauptknopf", "ignoriert", z.figur.vorgang if z.figur else None, grund="ausschalten")]  # Entscheidung Y
    if z.modus == "spielt":
        return _pausiere(z, "knopf", "pause", jetzt)
    if z.modus == "leer" and z.figur is None:
        return z, [ev.TonSpielen("hinweis")]  # Entscheidung Q (10.11.): ohne Tobie startet nichts
    if z.modus in ("pausiert", "beendet", "gehalten"):
        if z.stumm or z.figur is None:  # ohne aufliegenden Tobie startet nichts (Entscheidung Q, 10.11.)
            return z, [ev.TonSpielen("hinweis")]
        if z.modus == "gehalten":
            return z, []
        return _ziel_start(z, z.figur.vorgang if z.figur else None, jetzt) or (z, [])
    return z, []


def _springen(z: Zustand, delta: int, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """``Weiter`` (+1) und ``Zurueck`` (-1), nach Track innerhalb der Folge (9.12)."""
    vorgang = z.figur.vorgang if z.figur else None
    if z.lern_wartet_bis is not None:
        return z, [_prot("INFO", "springen", "ignoriert", vorgang, delta=delta, grund="lern_warten")]
    if z.still_grund is not None or z.wartet_daten is not None:
        return z, []  # OÜ-S13: im Stillsein und im Warten auf Daten bewirken Vor und Zurück nichts
    if z.medien_ziel is not None:
        # Warten auf Medien (E6): Vor tut nichts; Zurück im Warten am Ende (S4) wie in ``beendet`` (die eben gehörte Folge noch einmal)
        if delta < 0 and z.modus == "beendet":
            return _zurueck_nach_ende(z, vorgang, jetzt)
        if delta > 0 and _ohne_holen_warten(z):
            return _luecke_vor(z, vorgang, jetzt)  # Lücke ohne Netz 4.2: F2 (nächster vorhandener Track derselben Folge) und T2 (nur die Folge fehlt: nichts)
        if delta > 0 and z.leise_luecke:
            return _leise_beenden(z, jetzt, ton_immer=True)  # T2 (4.1 Punkt 6): „Vor“ beendet die stille Frist, der Ton ``holen`` kommt sofort
        return z, []
    if z.modus == "spielt" and (z.ausblenden is not None or z.mpd_bis is not None):
        # während des Ausblendens und der MPD-Frist ignoriert (9.10, 9.12)
        return z, [_prot("INFO", "springen", "ignoriert", vorgang, delta=delta)]
    if z.modus == "leer" and z.figur is None:
        return z, [ev.TonSpielen("hinweis")]  # Entscheidung Q (10.11.): ohne Tobie startet nichts
    if z.modus not in ("spielt", "pausiert", "beendet", "gehalten"):
        return z, []
    if z.modus in ("pausiert", "beendet", "gehalten") and (z.stumm or z.figur is None):
        return z, [ev.TonSpielen("hinweis")]  # ohne aufliegenden Tobie startet nichts (Entscheidung Q, 10.11.)
    if z.modus == "gehalten":
        return z, []
    serie = _serie(z, z.serie_id)
    if serie is None or not serie.folgen or z.ziel is None or z.datei is None:
        return z, []
    if z.modus == "beendet":
        if delta > 0:
            # Weiter = Hauptknopf kurz: ab dem Zeiger des Ziels (9.12)
            return _ziel_start(z, vorgang, jetzt) or (z, [])
        return _zurueck_nach_ende(z, vorgang, jetzt)
    if delta > 0:
        holt = _holt(z, serie.id)
        sprung = pointer.weiter(serie, z.ziel, z.datei, z.index, z.track, holt)
        if sprung is None:  # Folgen-Tobie am letzten Track: nur Hinweiston
            return z, [ev.TonSpielen("hinweis")]
        ohne_holen = False
        if not holt and not sprung.fehlt:
            # Lücke ohne Netz: F2 „Vor“ über einen fehlenden Track zum nächsten vorhandenen Track (wie heute); T2 „Vor“ am letzten Track, die nächste Folge fehlt: warten.
            # Liegt hinter einem fehlenden Track kein vorhandener mehr in der Folge (offen: Design nennt den Fall nicht), bleibt es bei der Lücke (L1).
            tracks_z = pointer.tracks_von(serie, z.datei)
            nxt_t = z.track + 1
            if sprung.grund == "folgenende" and nxt_t < len(tracks_z) and pointer.track_fehlt(serie, z.datei, nxt_t):
                sprung = pointer.Sprung(z.datei, z.index, nxt_t, "trackwechsel", True)
                ohne_holen = True
            elif sprung.grund == "folgenende" and z.ziel == "serie":
                nxt = pointer.naechste(serie, z.datei, z.index, True)
                if nxt.fehlt:
                    sprung = pointer.Sprung(nxt.datei, nxt.index, 0, "folgenende", True)
                    ohne_holen = True
        if sprung.fehlt:
            # S4: der nächste Track oder die nächste Folge ist noch nicht da und wird geholt (oder nicht, dann Lücke ohne Netz): der Zeiger geht dorthin, die Sitzung wartet
            vorne: Ausgabe = _grenze_weg(z)
            ohne_holen = ohne_holen or not holt
            z, warten = _warten_am_ende(
                z, serie, vorgang, jetzt, art=z.ziel, datei=sprung.datei, index=sprung.index, track=sprung.track,
                ende=(serie.id, z.datei), ton=True, frist=False, pausieren=z.modus == "spielt", ohne_holen=ohne_holen,
            )
            return z, vorne + warten
    else:
        sprung = pointer.zurueck(z.datei, z.index, z.track, z.position_s, serie=serie, art=z.ziel, abschnitt_auto=z.abschnitt_auto)
    befehl, track, position_s = _abspielen_ort(z, serie, sprung.datei, sprung.track, 0.0, vorgang, z.gen + 1)
    z = replace(z, datei=sprung.datei, index=sprung.index, track=track, position_s=position_s)
    z, sp = _speichern(z, sprung.grund, jetzt)
    z = _ruhe(z, modus="spielt", letzte_speicherung=jetzt.mono, gen=z.gen + 1, abschnitt_auto=False)  # Vor und Zurück löschen ``abschnitt_auto`` (P25)
    return z, sp + [befehl]


def _zurueck_nach_ende(z: Zustand, vorgang: str | None, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """``Zurueck`` in ``beendet``: die eben beendete Folge von vorn (einzige Quelle: ``z.ende``)."""
    # Lücke ohne Netz (CB-2): ohne ``ende`` (Wiedereintritt am Zeiger) gilt die Folge am Zeiger
    serie = _serie(z, z.ende[0] if z.ende is not None else z.serie_id)
    name = z.ende[1] if z.ende is not None else z.datei
    if serie is None or name is None or name not in serie.folgen:
        return z, [ev.TonSpielen("hinweis"), _prot("WARNING", "zurueck_folge_fehlt", "hinweis", vorgang)]
    z = replace(z, serie_id=serie.id, datei=name, index=pointer.folgen_von(serie).index(name), track=0, position_s=0.0)
    z, sp = _speichern(z, "zurueck", jetzt)
    befehl, track, position_s = _abspielen_ort(z, serie, name, 0, 0.0, vorgang, z.gen + 1)
    z = _ruhe(replace(z, track=track, position_s=position_s, luecke_angesagt=False), modus="spielt", letzte_speicherung=jetzt.mono, gen=z.gen + 1, abschnitt_auto=False, **_MEDIEN_AUS)
    return z, sp + [befehl]


def _weiter(z: Zustand, e: ev.Weiter, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    return _springen(z, +1, jetzt)


def _zurueck(z: Zustand, e: ev.Zurueck, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    return _springen(z, -1, jetzt)


def _kopfhoerer_grenze(z: Zustand) -> int | None:
    """Die Kopfhörer-Grenze gilt, wenn ein Stecker steckt **oder** der Kontakt nicht lesbar ist (Entscheidung P)."""
    return z.kopfhoerer_grenze if (z.kopfhoerer_steckt or z.kopfhoerer_unlesbar) else None


def _kopfhoerer(z: Zustand, e: ev.Kopfhoerer, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    ausgang = "kopfhoerer" if e.steckt else "lautsprecher"
    z = replace(z, kopfhoerer_steckt=e.steckt)
    return z, [
        ev.GrenzeGesetzt(GRENZE_KOPFHOERER, _kopfhoerer_grenze(z)),
        ev.AusgangWaehlen(ausgang),
    ]


def _kopfhoerer_lesbar(z: Zustand, e: ev.KopfhoererLesbar, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Entscheidung P (09.11.): Ist der Kontakt nicht lesbar, gilt die Kopfhörer-Grenze, bis er wieder lesbar ist.

    Der Ausgang bleibt, wie er ist (nur die Ohren sind zu schützen). HA bekommt einen Hinweis."""
    unlesbar = not e.lesbar
    if unlesbar == z.kopfhoerer_unlesbar:
        return z, []
    z = replace(z, kopfhoerer_unlesbar=unlesbar)
    out: list = [ev.GrenzeGesetzt(GRENZE_KOPFHOERER, _kopfhoerer_grenze(z))]
    if unlesbar:
        out.append(_prot("WARNING", "kopfhoerer", "unlesbar", grenze=z.kopfhoerer_grenze))
        out.append(ev.EreignisSenden("fehler", {
            "baustein": "kopfhoerer", "code": "kopfhoerer_unlesbar",
            "text": "Der Kopfhörer-Kontakt ist nicht lesbar. Bis er wieder lesbar ist, gilt die Kopfhörer-Grenze.",
        }))
    else:
        out.append(_prot("INFO", "kopfhoerer", "wieder_lesbar"))
    return z, out


# --------------------------------------------------------------------------
# Daten
# --------------------------------------------------------------------------


def _einstellungen(z: Zustand, e: ev.GeraeteEinstellungen, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    z = replace(z, kopfhoerer_grenze=e.lautstaerke_kopfhoerer, neustart_uid=e.neustart_uid)
    if z.kopfhoerer_steckt or z.kopfhoerer_unlesbar:
        return z, [ev.GrenzeGesetzt(GRENZE_KOPFHOERER, e.lautstaerke_kopfhoerer)]
    return z, []


def _still_bibliothek(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """``BibliothekGeladen`` im Stillsein ``fehlt`` (OÜ-S9 bis OÜ-S11). Ist das Ziel jetzt spielbar: mit ``selbststart_erlaubt`` startet es von selbst (Ton ``holen``),
    sonst steht es still bereit (der nächste Hauptknopf spielt). Fehlt nur das Lesezeichen (K3), gilt das Warten wie beim Auflegen (``aus_still``), nie das Stillsein."""
    f = z.figur
    zuo = z.konfig.zuordnungen.get(f.uid) if (f is not None and f.uid is not None and z.konfig is not None) else None
    if f is None or f.uid is None or zuo is None or zuo.typ not in ("serie", "folge"):
        return z, []
    fehlt = _ziel_fehlt_art(z, zuo, jetzt)
    erlaubt = selbststart_erlaubt(z)
    if fehlt is None:
        if erlaubt:  # S9
            z = replace(z, aus_still=True, **_STILL_AUS)
            return _start_nach_warten(z, jetzt, polster=False) or (z, [])
        return _still_verlassen(z, jetzt), []  # S10
    if fehlt[1] == "lesezeichen":
        if erlaubt:  # S11
            return _warten_beginnen(z, f.uid, f.vorgang, fehlt[0], jetzt, art="nur_lesezeichen", aus_still=True)
        return _still_verlassen(z, jetzt), []  # K3 endet nie im Stillsein (P2)
    return z, []


def _fassung_halten(z: Zustand, alt: tuple[ev.Serie, ...], neu: tuple[ev.Serie, ...]) -> tuple[ev.Serie, ...]:
    """Die spielende Folge behält ihre Fassung (``schneller-start.md`` 5.3, P8, P32): Wechselt in einer neuen Bibliothek die Fassung der Folge, die gerade spielt (Original
    gegen Stücke oder umgekehrt), bleiben ihre Tracks, Dauern, ``kopie_art``, ``start_s``, ``quell_tracks``, ``quell_track``, ``quell_start_s`` (GB-14, T3: der Rückweg beim Speichern braucht sie) und Kapitel wie in der Bibliothek, mit der sie gestartet wurde. Die neue Fassung
    gilt ab dem nächsten ``Abspielen`` (``_start``). Gilt, solange MPD die alte Warteschlange hält: ``spielt``, ``unbekannt``, ``pausiert``, ``gehalten`` (CB-2: auch Vor und Zurück
    in der Pause rechnen auf der gehaltenen Fassung, das Lesezeichen springt nicht)."""
    # CP-1: auch in ``beendet`` ohne Warten (``medien_ziel`` fehlt): Zeiger und Zurück/Vor rechnen dort noch in der Fassung, mit der die Folge lief; im Warten gilt ``_luecke_fassung``
    if (z.modus not in ("spielt", "unbekannt", "pausiert", "gehalten") and not (z.modus == "beendet" and z.medien_ziel is None)) or z.serie_id is None or z.datei is None:
        return neu
    datei = z.datei
    vorher = next((s for s in alt if s.id == z.serie_id), None)
    if vorher is None or datei not in vorher.folgen:
        return neu
    aus: list[ev.Serie] = []
    for s in neu:
        if s.id == z.serie_id and datei in s.folgen and s.kopie_art.get(datei) != vorher.kopie_art.get(datei):
            def halte(feld: str) -> dict:
                m = dict(getattr(s, feld))
                if datei in getattr(vorher, feld):
                    m[datei] = getattr(vorher, feld)[datei]
                else:
                    m.pop(datei, None)
                return m

            s = replace(s, **{f: halte(f) for f in ("tracks", "dauern", "kopie_art", "start_s", "kapitel_nr", "fehlende_tracks", "quell_tracks", "quell_track", "quell_start_s", "original_tracks")})
        aus.append(s)
    return tuple(aus)


def _luecke_fassung(z: Zustand, alt: tuple[ev.Serie, ...], neu: tuple[ev.Serie, ...]) -> Zustand:
    """Lücke ohne Netz, GB-13: Wechselt die Fassung der Folge, an der die Sitzung wartet (Original gegen Box-Kopie in Stücken), rechnet ``BibliothekGeladen`` Track und Position des
    Wartens in die neue Fassung um, bevor geprüft wird, ob der Teil da ist. Es wird keine Fassung gehalten (``_fassung_halten``): im Warten läuft MPD nicht, die neue Fassung gilt
    sofort, und ``_start`` rechnet auch den gespeicherten Zeiger um."""
    if z.medien_ziel is None or z.serie_id is None or z.datei is None or z.ziel is None:
        return z
    vorher = next((s for s in alt if s.id == z.serie_id), None)
    jetzt_s = next((s for s in neu if s.id == z.serie_id), None)
    if vorher is None or jetzt_s is None or z.datei not in jetzt_s.folgen:
        return z
    d = z.datei
    if jetzt_s.kopie_art.get(d) == vorher.kopie_art.get(d) and (
        # CP-5: gleiche Art, aber neu gebaut (andere Schnitte): erkennbar an ``start_s`` und den Quell-Feldern, die es schon gibt
        jetzt_s.kopie_art.get(d) is None
        or (jetzt_s.start_s.get(d) == vorher.start_s.get(d) and jetzt_s.quell_track.get(d) == vorher.quell_track.get(d) and jetzt_s.quell_start_s.get(d) == vorher.quell_start_s.get(d))
    ):
        return z
    # GB-14 (T3): Track und Position des Wartens stehen in der alten Fassung; über das Original in die neue umrechnen
    t_o, p_o = pointer.im_original(vorher, z.datei, z.track, z.position_s)
    t_n, p_n = pointer.in_fassung(jetzt_s, z.datei, t_o, p_o)
    return replace(z, track=t_n, position_s=p_n) if (t_n, p_n) != (z.track, z.position_s) else z


def _bibliothek(z: Zustand, e: ev.BibliothekGeladen, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Neue Bibliothek. Eigene Zweige für das Warten auf Daten (OÜ-D2) und das Stillsein (OÜ-S9 bis OÜ-S11). W1 (Design 7.2): Wartet die Sitzung und ist das Ziel
    (oder der Track am Zeiger) jetzt da, spielt sie ohne Ton ab dem Lesezeichen (bei ``aus_still`` mit Ton ``holen``, OÜ-W4). Wechselt die Art des fehlenden Ziels
    zu ``nur_lesezeichen``, beginnt die 2-Minuten-Frist (OÜ-W5). ``letzte_datei`` merkt die Zeit der letzten neuen Datei des Ziels."""
    alt = z.serien
    z = replace(z, serien=_fassung_halten(z, alt, e.serien), serien_neu=e.serien, bibliothek_da=True)
    if z.wartet_daten is not None:
        return _daten_pruefen(z, jetzt)
    if z.still_grund == "fehlt":
        return _still_bibliothek(z, jetzt)
    if z.medien_ziel is not None:
        sid = z.serie_id if z.modus == "beendet" else z.medien_ziel.serie_id
        if _tracks_da(e.serien, sid) > _tracks_da(alt, sid):
            z = replace(z, letzte_datei=jetzt.mono)
        if z.modus == "beendet":
            z = _luecke_fassung(z, alt, e.serien)
            # stille Frist: nur der Track (kurze Lücke, Q2 gilt nicht); laute Lücke: Track und Polster (5.3); stilles Warten: Polster, solange ein Sync läuft (CR-3), sonst spielt die Box, was da ist (nur mit Selbststart)
            if (
                _warten_am_ende_bereit(z, mit_polster=not z.leise_luecke, auch_ohne_holen=z.luecke_still and e.sync_laeuft)
                and z.figur is not None and z.ziel is not None
                and (not z.luecke_still or selbststart_erlaubt(z))
            ):
                serie = _serie(z, z.serie_id)
                if serie is not None:
                    return _start(z, serie, z.figur.vorgang, jetzt, z.ziel, z.datei if z.ziel == "folge" else None, auto=True)
            serie = _serie(z, z.serie_id)
            if serie is not None and z.datei is not None and not z.leise_luecke and z.datei in serie.folgen and not pointer.track_fehlt(serie, z.datei, z.track):
                return _polster_zeile(z, serie.id, z.datei, z.track, 0.0, serie)  # Track da, Polster fehlt (laute Lücke)
            return z, []
        fertig = _start_nach_warten(z, jetzt, polster=True)  # nur hier: Start erst mit Polster (5.2)
        if fertig is not None:
            return fertig
        f = z.figur
        zuo = z.konfig.zuordnungen.get(f.uid) if (f is not None and f.uid is not None and z.konfig is not None) else None
        fehlt = _ziel_fehlt_art(z, zuo, jetzt) if zuo is not None else None
        if fehlt is not None:
            art = _art_von(fehlt)
            if art != z.medien_art:  # W5: nur beim ersten Wechsel zu ``nur_lesezeichen`` beginnt die Frist
                z = replace(z, medien_art=art, k3_seit=jetzt.mono if (art == "nur_lesezeichen" and z.k3_seit is None) else z.k3_seit)
            return z, []
        serie = _serie(z, zuo.serie_id) if zuo is not None else None
        if serie is not None and f is not None and zuo is not None and _holt(z, serie.id, zuo.typ, zuo.folge if zuo.typ == "folge" else None):
            so = _start_ort(z, serie, f.vorgang, jetzt, zuo.typ, zuo.folge if zuo.typ == "folge" else None)
            if so.ort is not None and not so.ort.noch_nicht_da:
                _, t, p = _abspielen_ort(so.z, so.serie, so.ort.datei, so.ort.track, so.ort.position_s, f.vorgang, so.z.gen + 1, zuo.typ)
                return _polster_zeile(z, so.serie.id, so.ort.datei, t, p, so.serie)  # Polster fehlt noch
        return z, []
    return z, []


def _polster_zeile(z: Zustand, serie_id: str, datei: str, track: int, position_s: float, serie: ev.Serie) -> tuple[Zustand, Ausgabe]:
    """CP-4: Protokollzeile ``polster_wartet`` (INFO) bei einem ``BibliothekGeladen`` im Warten, in dem das Polster noch fehlt; nur wenn sich der auf 1 s gerundete Wert geändert hat.
    Zeigt in der Abnahme im Journal, wie weit das Polster ist. Ist das Polster erfüllt, schreibt sie nichts."""
    if pointer.polster_erfuellt(serie, datei, track, position_s, POLSTER_S):
        return z, []
    wert = round(pointer.polster_s(serie, datei, track, position_s))
    if wert == z.polster_log:
        return z, []
    vorgang = z.figur.vorgang if z.figur else None
    zeile = _prot("INFO", "polster_wartet", "fehlt", vorgang, serie=serie_id, folge=datei, track=track, position_s=round(position_s, 1), polster_s=wert, polster_soll_s=POLSTER_S, **pointer.stueck_stand(serie, datei))
    return replace(z, polster_log=wert), [zeile]


def _ziel_holen(z: Zustand, e: ev.ZielHolen, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Was mit dem Holen eines Ziels geschieht (``app`` oder ``idle``); Design 7.1 und 7.2, Ohne Überraschung OÜ-W1, OÜ-W7, OÜ-W8, OÜ-S5 bis OÜ-S8.

    ``laeuft``: ``holen`` setzen (die erste Zeit bleibt); wartet die Sitzung auf dieses Ziel: Ton, Ring (auch bei ``aus_still``, Ü3-B10); im Stillsein ``fehlt`` für dieses Ziel
    geht die Sitzung mit ``selbststart_erlaubt`` ins Warten (S5), sonst bleibt alles (S6). ``vorgemerkt``: die Antwortfrist des stillen Wartens wird auf 30 s ab Auflegen
    verlängert. ``ende``: ``holen`` löschen, wenn es dasselbe Ziel ist (auch im Stillsein, S7); wartet die Sitzung auf dieses Ziel und es fehlt weiter, endet das
    Warten am Anfang (K3: nächste vorhandene Folge, sonst Stillsein ``fehlt``) bzw. das Warten am Ende (W1-S4). Ein ``ende`` für ein anderes Ziel ändert am Warten nichts."""
    ziel = ev.Ziel(e.serie_id, folge=e.folge)
    if e.stand == "laeuft":
        if z.holen is None or z.holen[0] != ziel:
            z = replace(z, holen=(ziel, jetzt.mono))
            if z.medien_ziel is not None and z.modus == "beendet" and z.medien_ziel == ziel:
                z = replace(z, medien_ziel=ziel)  # S4: das Holen für dieses Ziel wurde neu gestartet (GB-3: Serie und Folge des Tobies)
            if z.medien_ziel is not None and z.modus != "beendet":
                z = replace(z, holen_seit=None)  # ein neues Holen: das Netz beginnt neu
        if z.still_grund == "fehlt" and z.still_ziel == ziel:
            return _still_zu_warten(z, jetzt) if selbststart_erlaubt(z) else (z, [])  # S5, S6
        if z.medien_ziel is not None and z.medien_ziel == ziel:
            if z.luecke_still:
                # Lücke ohne Netz 4.2 (GB-2): das stille Warten geht ins Holen über; das Netz zählt neu ab jetzt (nicht ab dem Beginn des stillen Wartens), ``luecke_angesagt`` bleibt
                z = replace(z, luecke_still=False, luecke_still_seit=None, letzte_datei=jetzt.mono, medien_seit=jetzt.mono)  # CB-3: die 30 min zählen je stillem Warten
            return _holen_laeuft_warten(z, jetzt)
        return z, []
    if e.stand == "vorgemerkt":
        # CP-3: beim Warten auf das Polster ist etwas spielbar: keine Verlängerung auf 30 s, es bleibt bei der normalen Antwortfrist
        if (
            z.medien_ziel is not None and z.medien_ziel == ziel and z.modus != "beendet" and z.medien_art != "polster" and _antwortfrist(z)
            and z.medien_seit is not None
        ):
            z = replace(z, medien_wartet_bis=z.medien_seit + MEDIEN_VORGEMERKT_FRIST_S)
        return z, []
    if z.holen is not None and z.holen[0] == ziel:
        z = replace(z, holen=None)
    if z.medien_ziel is None or z.medien_ziel != ziel:
        return z, []  # auch S7: im Stillsein löscht ``ende`` nur ``holen``
    if z.modus == "beendet":
        return _ende_am_ende(z, "ende", jetzt, e.grund, von_ziel_holen=True)  # GB-2: ``ende`` spielt, sobald der Track da ist; 4.3: der Grund zählt
    return _ende_nach_warten(z, jetzt, "ende", e.grund)


def _update_zustand(z: Zustand, e: ev.UpdateZustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """``update.json`` wechselt (Punkt 17): ``testing`` sperrt die Wiedergabe, sein Ende gibt sie frei. Ein zurückgehaltener Start läuft dann von selbst,
    wenn der Selbststart erlaubt ist (wie nach „Ohne Überraschung“: nicht „stumm“, nicht Lernmodus, nicht ``kein_selbststart``)."""
    testing = e.zustand == "testing"
    if testing == z.update_testing:
        return z, []
    if testing:
        z = replace(z, update_testing=True)
        if z.modus == "spielt":  # ``testing`` beginnt, während etwas spielt (nur bei einem laufenden Dienst denkbar): anhalten, wartet bis ``ok``
            z, out = _pausiere(z, "stumm", "pause", jetzt)
            return replace(z, update_wartet=True), [*out, _prot("INFO", "update", "pausiert", z.figur.vorgang if z.figur else None)]
        return z, []
    z = replace(z, update_testing=False)
    wartet, z = z.update_wartet, replace(z, update_wartet=False, update_hinweis=None)
    f = z.figur
    if not wartet or f is None or z.modus == "spielt" or not selbststart_erlaubt(z):
        return z, []
    z, out = _auflegen(z, f.uid, f.vorgang, jetzt, warten=False, melden=False, entschieden=True)
    return z, [_prot("INFO", "update", "start_nach_testing", f.vorgang), *out]


def _update_unterdruecken(z: Zustand, out: Ausgabe) -> tuple[Zustand, Ausgabe]:
    """In ``testing`` spielt nichts (Punkt 17): ein ``Abspielen`` eines beliebigen Weges fällt weg, die Sitzung bleibt ``pausiert`` mit dem Tobie am Zeiger;
    der Tobie bekommt dafür einmal ``hinweis``. Nach ``testing`` startet der Tobie von selbst (``_update_zustand``)."""
    if not any(isinstance(c, ev.Abspielen) for c in out):
        return z, out
    out = [c for c in out if not isinstance(c, ev.Abspielen)]
    if z.modus == "spielt":
        z = _ruhe(z, modus="pausiert")
    z = replace(z, update_wartet=True)
    f = z.figur
    if f is not None and z.update_hinweis != f.vorgang:
        out.append(ev.TonSpielen("hinweis"))
        z = replace(z, update_hinweis=f.vorgang)
    out.append(_prot("INFO", "update", "start_zurueckgehalten", f.vorgang if f is not None else None))
    return z, out


def _resume(z: Zustand, e: ev.ResumeGeladen, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    return replace(z, zeiger={pointer.schluessel_von(zg): zg for zg in e.zeiger}), []


def _bereit(z: Zustand, e: ev.Bereit, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    z = replace(z, start_offen=True, start_mono=jetzt.mono, strom_warten=e.strom_warten)  # HW8
    if e.fruehton:
        # Der Frühdienst hat den Start-Ton schon entschieden (gespielt oder bewusst unterlassen, R10): kein zweiter ``start``
        # und unter „stumm“ auch kein ``hinweis`` an seiner Stelle (Ein/Aus, 10.11.; ``core-interface.md``, 3.3)
        return z, []
    return z, [ev.TonSpielen("start")]


def _ziel_fehlt(z: Zustand, zuo: ev.Zuordnung) -> bool:
    """Zeigt die Zuordnung auf eine Serie oder Folge, die in der lokalen Bibliothek fehlt? (Aktionen: nie.)"""
    if zuo.typ not in ("serie", "folge"):
        return False
    serie = _serie(z, zuo.serie_id)
    if serie is None:
        return True
    return zuo.typ == "folge" and (zuo.folge is None or zuo.folge not in serie.folgen)


def _konfig(z: Zustand, e: ev.KonfigGeladen, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Neue Konfiguration. Fehlt das Ziel einer Zuordnung lokal, kommt ``SyncBedarf("konfig_neu")`` (12.11.); sonst ``_konfig_figur``."""
    z, out = _konfig_figur(z, e, jetzt)
    if z.bibliothek_da and any(_ziel_fehlt(z, zuo) for zuo in e.konfig.zuordnungen.values()):
        out = [*out, ev.SyncBedarf("konfig_neu"), _prot("INFO", "sync_bedarf", "konfig_neu")]
    return z, out


def _konfig_figur(z: Zustand, e: ev.KonfigGeladen, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Neue Konfiguration; bei liegender Figur gilt 9.14 (Ziel ``serie`` oder ``folge``)."""
    z = replace(z, konfig=e.konfig)
    f = z.figur
    if z.lern_wartet_bis is not None:
        # Warten im Lernmodus (Entscheidung H, 07.11.): Nur ein anderes Ziel für diesen Tobie als beim Beginn
        # des Wartens beendet es (bei einem unbekannten Tobie jedes Ziel); dann startet sofort das Ziel.
        neu = e.konfig.zuordnungen.get(f.uid) if (f is not None and f.uid is not None) else None
        if neu is not None and neu != z.lern_ziel:
            return _lern_warten_ende(z, "zugeordnet", jetzt)
        return z, []
    if z.wartet_daten is not None and f is not None:
        return _daten_pruefen(z, jetzt)  # OÜ-D1, OÜ-D2: vor dem Standardweg, der einen ``pausiert``-Tobie mit Zuordnung sofort starten würde
    if z.still_grund is not None and f is not None:
        return _still_konfig(z, jetzt)  # OÜ-S1 bis OÜ-S4
    if z.medien_ziel is not None and (z.modus != "beendet" or z.luecke_still) and f is not None and f.uid is not None:
        # (stilles Warten: CB-5, Zuordnung weg wie OÜ-W11)
        # Warten auf Medien am Anfang (W1, Design 7.2): zeigt die Zuordnung jetzt anders, gilt es wie ein neues Auflegen; sonst nichts
        neu = e.konfig.zuordnungen.get(f.uid)
        neu_ziel = ev.Ziel(neu.serie_id, folge=neu.folge if neu.typ == "folge" else None) if (
            neu is not None and neu.typ in ("serie", "folge") and neu.serie_id is not None
        ) else None
        if neu_ziel is not None and neu_ziel == z.medien_ziel:
            return z, []
        if neu is None:
            # OÜ-W11: die Zuordnung ist weg: melden, ansagen (wenn noch nicht angesagt), still
            z = _ohne_warten(z)
            return _still_beginnen(
                z, "ohne_zuordnung", jetzt, ton=None if z.still_angesagt else "unbekannt", vorab=[ev.Melden("unbekannt", f.uid, None)],
            )
        return _auflegen(z, f.uid, f.vorgang, jetzt, warten=False, melden=False, entschieden=True)  # OÜ-W12
    ft = _figur_ziel(z, e.konfig)
    if f is None or ft is None:
        return z, []  # keine Figur, Aktion, unbekannt, „Serie fehlt“ oder „Folge fehlt“: nichts (6.3)
    zuo, serie, folge = ft
    # nicht das zuletzt gestartete Ziel (anderer Typ, andere Serie oder andere Folge)?
    if z.ziel == zuo.typ and z.serie_id == serie.id and (folge is None or z.datei == folge):
        return z, []
    z = replace(z, figur=replace(f, art="serie"))
    if z.modus == "spielt" and z.ausblenden is None:
        z, sp = _speichern(z, "figurwechsel", jetzt)
        z, start = _start(z, serie, f.vorgang, jetzt, zuo.typ, folge)
        return z, sp + start
    if z.modus in ("pausiert", "beendet"):
        if z.stumm:
            return z, [ev.TonSpielen("hinweis")]
        if not selbststart_erlaubt(z):
            return _ziel_still_vorbereiten(z, jetzt), []  # Neustart/Strom/Lernmodus: nur still umstellen, der Hauptknopf spielt (CB2)
        return _start(z, serie, f.vorgang, jetzt, zuo.typ, folge)
    return z, []


def _lernen(z: Zustand, e: ev.LernenGeaendert, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    z = replace(z, lernt=e.aktiv)
    if e.aktiv:
        return _warten_beenden(z, jetzt)  # OÜ-W10: der Lernmodus beendet das Warten auf Medien (``holen`` bleibt); OÜ-S16: im Stillsein nichts
    return _still_pruefen(z, jetzt)  # OÜ-S15


def _lautstaerke(z: Zustand, e: ev.LautstaerkeGeaendert, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    return replace(z, wirksam=e.wirksam), []


# --------------------------------------------------------------------------
# Ruhe und Strom (Eingänge von quiet, bedtime, idle)
# --------------------------------------------------------------------------


def _warten_beenden(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """OÜ-W10: „stumm“, Lernmodus, Herunterfahren und Dienst-Ende beenden das Warten auf Medien am Anfang ohne Ton (``holen`` bleibt). Fehlt nur das Lesezeichen (K3),
    setzt es still die nächste vorhandene Folge (wie OÜ-A10a), nie Stillsein; sonst beginnt das Stillsein ``fehlt`` (kein Ton, keine neue Anfrage). Das Warten am Ende
    (W1-S4) endet nur ohne sein Feld, der Zeiger bleibt."""
    if z.medien_ziel is None:
        return z, []
    if z.modus == "beendet":
        return _ohne_warten(z), []
    f = z.figur
    zuo = z.konfig.zuordnungen.get(f.uid) if (f is not None and f.uid is not None and z.konfig is not None) else None
    fehlt = _ziel_fehlt_art(z, zuo, jetzt) if zuo is not None else None
    ziel = z.medien_ziel
    z = _ohne_warten(z)
    if fehlt is None or fehlt[1] == "lesezeichen" or f is None:
        return _ziel_still_vorbereiten(z, jetzt), []
    return _still_beginnen(z, "fehlt", jetzt, ziel=fehlt[0] if fehlt is not None else ziel, ende_grund="warten_beendet")


def _still_pruefen(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """OÜ-S15 (``StummEndet``, ``LernenGeaendert(False)``) im Stillsein ``fehlt``: Ist das Ziel inzwischen spielbar, steht es still bereit (kein Selbststart); läuft gerade
    die Ziel-Phase für ``still_ziel`` und ist der Selbststart jetzt erlaubt, wartet die Sitzung (wie OÜ-S5); sonst bleibt das Stillsein."""
    if z.still_grund != "fehlt":
        return z, []
    f = z.figur
    zuo = z.konfig.zuordnungen.get(f.uid) if (f is not None and f.uid is not None and z.konfig is not None) else None
    if zuo is not None and zuo.typ in ("serie", "folge"):
        fehlt = _ziel_fehlt_art(z, zuo, jetzt)
        if fehlt is None or fehlt[1] == "lesezeichen":
            return _still_verlassen(z, jetzt), []
    if z.holen is not None and z.still_ziel is not None and z.holen[0] == z.still_ziel and selbststart_erlaubt(z):
        return _still_zu_warten(z, jetzt)
    return z, []


def _stumm_beginnt(z: Zustand, e: ev.StummBeginnt, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    z = replace(z, stumm=True)
    if z.medien_ziel is not None:
        # W1/OÜ-W10: „stumm“ beendet das Warten auf Medien wie die Wiedergabe; am Anfang steht dann still das Ziel (K3) oder das Stillsein ``fehlt``
        anfang = z.modus != "beendet"
        ende = z.ende
        z, out = _warten_beenden(z, jetzt)
        # im S4-Warten (``beendet``) bleibt ``ende``, damit Zurück danach geht
        return _ruhe(z, modus="gehalten", ende=None if anfang else ende), out
    if z.still_grund is not None:
        return replace(z, modus="gehalten"), []  # OÜ-S14: die Felder bleiben
    if z.modus == "spielt" and z.ausblenden is None:
        if z.mpd_verloren:
            # MPD weg: kein Ausblenden, der Zeiger ist gespeichert (9.10)
            return _ruhe(z, modus="gehalten"), []
        return replace(z, ausblenden=(jetzt.mono, z.wirksam)), []
    return z, []


def _stumm_endet(z: Zustand, e: ev.StummEndet, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    z = replace(z, stumm=False)
    if z.modus == "gehalten":
        z = replace(z, modus="pausiert")
    return _still_pruefen(z, jetzt)  # OÜ-S15


def _gute_nacht_ende(z: Zustand, e: ev.GuteNachtEnde, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    if z.modus in ("spielt", "unbekannt"):
        return _pausiere(z, "gute_nacht", "pause", jetzt)
    return z, []


def _herunterfahren(z: Zustand, e: ev.HerunterfahrenAngefordert, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    z, out = _warten_beenden(z, jetzt)  # W1, OÜ-W10: beendet das Warten auf Medien
    if z.modus in ("spielt", "unbekannt"):
        z, mehr = _pausiere(z, "herunterfahren", "herunterfahren", jetzt)
        return z, out + mehr
    return z, out


def _ausschalten_ausblenden(z: Zustand, e: ev.AusschaltenAusblenden, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Entscheidung Y (11.11.): Hauptknopf lang bei laufendem Hörspiel blendet 2 s aus (Grenze ``ausblenden``), danach macht
    ``HerunterfahrenAngefordert`` Pause und Zeiger. Läuft schon ein Ausblenden („stumm“) oder die MPD-Frist, bleibt es dabei."""
    if z.modus != "spielt" or z.ausblenden is not None or z.mpd_bis is not None:
        return z, []
    return replace(z, ausblenden=(jetzt.mono, z.wirksam), ausschalten=True), []


def _dienst_endet(z: Zustand, e: ev.DienstEndet, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Dienst-Ende: pausieren und Zeiger sichern, aber das Gerät nicht herunterfahren."""
    z, out = _warten_beenden(z, jetzt)  # W1, OÜ-W10: beendet das Warten auf Medien
    if z.modus in ("spielt", "unbekannt"):
        z, mehr = _pausiere(z, "herunterfahren", "herunterfahren", jetzt)
        return z, out + mehr
    return z, out


# --------------------------------------------------------------------------
# Takt
# --------------------------------------------------------------------------


def _leise_beenden(z: Zustand, jetzt: Jetzt, *, ton_immer: bool = False) -> tuple[Zustand, Ausgabe]:
    """Die stille Frist am Ende ist um (Takt) oder „Vor“ beendet sie: die Lücke ist jetzt **laut** (Start mit Polster 4.1 Punkt 4). ``leise_luecke`` und ``stille_bis`` fallen, damit
    wird ``wartet_medien`` wahr (der Ring wechselt immer); der Ton ``holen`` kommt nur, wenn ``HOLEN_TON_ABSTAND_S`` es erlaubt. ``ton_immer`` („Vor“, T2: nach einem Tastendruck braucht
    das Kind eine Rückmeldung, wie ``_warten_am_ende(ton=True)`` ohne Abstandsprüfung): der Ton kommt immer."""
    z = replace(z, stille_bis=None, leise_luecke=False)
    if ton_immer or z.holen_ton_zuletzt is None or jetzt.mono - z.holen_ton_zuletzt >= HOLEN_TON_ABSTAND_S - _EPS:
        return replace(z, holen_ton_zuletzt=jetzt.mono), [ev.TonSpielen("holen")]
    return z, []


def _medien_takt(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Fristen des Wartens auf Medien (W1, Design 7.2 und 7.4). Am Ende (W1-S4, ``beendet``): die Frist der Restregel (R2-5) oder das Sicherheitsnetz ``MEDIEN_NETZ_S`` ohne neue
    Datei des Ziels, dann endet das Warten wie ein Folgenende. Am Anfang drei getrennte Uhren: die Antwortfrist (5 s bzw. 30 s, nur bis ``laeuft``; OÜ-W2, OÜ-W3), die
    2 Minuten ab ``k3_seit`` (nur ``nur_lesezeichen``, OÜ-W6) und das Netz (10 min ohne Fortschritt ab ``max(holen_seit, letzte_datei)``, OÜ-W9)."""
    if z.modus == "beendet":
        if z.luecke_still:
            return z, []  # stilles Warten: keine Frist, kein Netz (E6); ``idle`` hält die Box 30 min wach (T1)
        if z.stille_bis is not None and jetzt.mono >= z.stille_bis - _EPS:
            if _ohne_holen_warten(z):
                return _luecke_still_beginnen(z, jetzt, "frist")  # Lücke ohne Netz 4.1 Punkt 4: kein ``laeuft``, also stilles Warten (ohne Ton ``holen``, GB-15)
            return _leise_beenden(z, jetzt)  # 4.1 Punkt 4: ab hier eine laute Lücke (Ring „lädt“, Ton ``holen``)
        if z.medien_wartet_bis is not None and jetzt.mono >= z.medien_wartet_bis - _EPS:
            return _ende_am_ende(z, "frist", jetzt)
        if z.letzte_datei is not None and jetzt.mono - z.letzte_datei >= MEDIEN_NETZ_S - _EPS:
            return _ende_am_ende(z, "netz", jetzt)
        return z, []
    if z.medien_wartet_bis is not None and jetzt.mono >= z.medien_wartet_bis - _EPS:
        return _ende_nach_warten(z, jetzt, "antwortfrist")
    if z.k3_seit is not None and z.medien_art == "nur_lesezeichen" and jetzt.mono - z.k3_seit >= MEDIEN_WARTEN_S - _EPS:
        return _ende_nach_warten(z, jetzt, "frist")
    if z.medien_wartet_bis is None:
        bezug = max((t for t in (z.holen_seit, z.letzte_datei, z.medien_seit) if t is not None), default=None)
        if bezug is not None and jetzt.mono - bezug >= MEDIEN_NETZ_S - _EPS:
            z = _holen_loeschen(z, z.medien_ziel)  # wie ``ZielHolen(ende)``: das Holen für dieses Ziel gilt als gescheitert
            return _ende_nach_warten(z, jetzt, "netz")
    return z, []


def _takt(z: Zustand, e: ev.Takt, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    if z.wartet_daten is not None:
        # OÜ-D3, OÜ-D4: vor den Frühausgängen. 15 s nach dem Auflegen: fehlt die Konfiguration, wartet die Sitzung still weiter (ein Protokolleintrag); fehlt nur die
        # Bibliothek, gilt das Ziel als fehlend
        if jetzt.mono - z.wartet_daten >= DATEN_WARTEN_S - _EPS:
            if z.konfig is None:
                if not z.daten_protokolliert:
                    return replace(z, daten_protokolliert=True), [_prot("INFO", "wartet_daten", "abgelaufen", z.figur.vorgang if z.figur else None)]
                return z, []
            return _daten_pruefen(z, jetzt, ablauf=True)
        return z, []
    if z.strom_wartet_bis is not None:
        if jetzt.mono >= z.strom_wartet_bis - _EPS:
            return _start_warten_ende(z, jetzt, False)  # HW8: keine Messung in der Frist: „ohne Strom“, der Tobie spielt
        return z, []
    if z.lern_wartet_bis is not None:
        if jetzt.mono >= z.lern_wartet_bis - _EPS:
            return _lern_warten_ende(z, "frist", jetzt)
        return z, []
    if z.medien_ziel is not None:
        return _medien_takt(z, jetzt)
    if z.modus == "unbekannt":
        if z.unbekannt_seit is not None and jetzt.mono - z.unbekannt_seit >= LESER_FRIST_S - _EPS:
            return _pausiere(z, "leser_unbekannt", "pause", jetzt)
        return z, []
    if z.modus != "spielt":
        return z, []
    if z.ausblenden is not None:
        start, von = z.ausblenden
        if z.ausschalten:
            # bleibt bei 0 stehen, bis ``HerunterfahrenAngefordert`` pausiert (die Grenze wird dort gelöscht)
            return z, [ev.GrenzeGesetzt(GRENZE_AUSBLENDEN, rampe(von, 0, start, AUSSCHALT_AUSBLENDEN_S, jetzt.mono))]
        if jetzt.mono - start >= STUMM_AUSBLENDEN_S - _EPS:
            out: Ausgabe = [ev.Pausieren("stumm")]
            z, sp = _speichern(z, "pause", jetzt)
            out += sp
            out.append(ev.GrenzeGesetzt(GRENZE_AUSBLENDEN, None))
            return _ruhe(z, modus="gehalten" if z.stumm else "pausiert"), out
        return z, [ev.GrenzeGesetzt(GRENZE_AUSBLENDEN, rampe(von, 0, start, STUMM_AUSBLENDEN_S, jetzt.mono))]
    if z.mpd_bis is not None:
        if jetzt.mono >= z.mpd_bis - _EPS:
            return _mpd_frist_ende(z)
        return z, []
    if pointer.periodisch_faellig(z.letzte_speicherung, jetzt.mono):
        return _speichern(z, "periodisch", jetzt)
    return z, []


# --------------------------------------------------------------------------
# step
# --------------------------------------------------------------------------

_Handler = Callable[[Zustand, "ev.Ereignis", Jetzt], tuple[Zustand, Ausgabe]]

_HANDLER: dict[type, _Handler] = {
    ev.GeraeteEinstellungen: _einstellungen,
    ev.KonfigGeladen: _konfig,
    ev.BibliothekGeladen: _bibliothek,
    ev.ResumeGeladen: _resume,
    ev.Bereit: _bereit,
    ev.LaderGeaendert: _lader,
    ev.Aufgelegt: _aufgelegt,
    ev.Gesperrt: _gesperrt,
    ev.Abgehoben: _abgehoben_ereignis,
    ev.LeserHallo: _leser_ausfall,
    ev.LeserAlarm: _leser_ausfall,
    ev.LeserHerzschlag: _herzschlag,
    ev.LautstaerkeGeaendert: _lautstaerke,
    ev.TrackWechsel: _track_wechsel,
    ev.FolgeZuEnde: _folge_zu_ende,
    ev.PlayerPosition: _position,
    ev.PlayerFehler: _player_fehler,
    ev.PlayerVerbindung: _verbindung,
    ev.Hauptknopf: _hauptknopf,
    ev.Weiter: _weiter,
    ev.Zurueck: _zurueck,
    ev.Kopfhoerer: _kopfhoerer,
    ev.KopfhoererLesbar: _kopfhoerer_lesbar,
    ev.Takt: _takt,
    ev.StummBeginnt: _stumm_beginnt,
    ev.StummEndet: _stumm_endet,
    ev.LernenGeaendert: _lernen,
    ev.Bestaetigt: _bestaetigt,
    ev.GuteNachtEnde: _gute_nacht_ende,
    ev.HerunterfahrenAngefordert: _herunterfahren,
    ev.AusschaltenAusblenden: _ausschalten_ausblenden,
    ev.DienstEndet: _dienst_endet,
    ev.ZielHolen: _ziel_holen,
    ev.UpdateZustand: _update_zustand,
}


def _signatur(z: Zustand) -> tuple[str, bool, bool, str | None, bool, bool, bool]:
    return (z.modus, z.figur is not None, z.modus == "spielt", z.serie_id, wartet_medien(z), z.leise_luecke, z.luecke_still)


def step(
    zustand: Zustand, ereignis: ev.Ereignis | ev.InternesEreignis, jetzt: Jetzt
) -> tuple[Zustand, tuple[ev.Befehl | ev.InternesEreignis, ...]]:
    handler = _HANDLER.get(type(ereignis))
    if handler is None:
        return zustand, ()
    neu, out = handler(zustand, ereignis, jetzt)  # type: ignore[arg-type]
    if neu.update_testing:
        neu, out = _update_unterdruecken(neu, out)  # type: ignore[assignment]
    if _signatur(neu) != _signatur(zustand):
        out = list(out) + [ev.SitzungGeaendert(neu.modus, neu.figur is not None, neu.modus == "spielt", neu.serie_id, wartet_medien(neu), neu.leise_luecke, neu.luecke_still, neu.luecke_still_seit)]
    return neu, tuple(out)
