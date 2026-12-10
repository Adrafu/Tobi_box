"""Teilautomat Strom / Leerlauf (``core-interface.md``, 5.2 und 9 Punkt 9; Tabelle „Strom / Leerlauf“, CUJ 16, 23 bis 25).

Reine Funktionen: kein Zugriff auf Dateien, Netz, Uhr oder Zufall. Zustände ``aktiv``, ``leerlauf`` (nichts wird gespielt, die Box ist
*Bereit*), ``herunterfahren``. Alle Fristen laufen auf ``jetzt.mono``.

**Strom, Frist und Andocken (Ein/Aus, 10.11.).** „Strom“ heißt Strom am Eingang der Box aus jeder Quelle. Zwei Quellen liefern ihn
(``stromwert.StromQuellen``): ``pisugar-server`` und der Leser (Zeile ``LADER``); bei Widerspruch gilt der Leser, solange seine Verbindung
steht und der Wert aus der aktuellen Verbindung stammt (V2: ``LeserHallo`` und ``LeserAlarm`` löschen ihn).

* **Ausnahme Wartungsmodus** (``[strom] leerlauf_abschalten = false``, Tobias, 01.12.): ``Zustand.leerlauf_abschalten`` ist ``False``, der Zähler
  läuft nie, der Leerlauf schaltet nie ab. ``Hauptknopf`` lang und Akku-Tiefstand fahren weiter herunter. Beim ``Bereit`` einmal ein WARNING.
* **Frist ``LEERLAUF_S`` = 600 s, nur ohne Strom.** Der Zähler läuft nur, wenn nichts gespielt wird (``belegt``: die Sitzung spielt oder ist
  ``unbekannt``; ein liegender Tobie allein zählt nicht, Entscheidung O) **und kein Strom anliegt**. Strom kommt: der Zähler wird verworfen.
  Strom geht: er beginnt **ab diesem Zeitpunkt** neu (R9). Mit Strom schaltet die Box nie von selbst ab.
* **Unbekannt.** Hat noch keine Quelle einen Wert geliefert, ist der Strom unbekannt: der Zähler zählt nicht, nichts wird ausgelöst. Nach
  ``STROM_UNBEKANNT_S`` = 60 s seit dem ersten Aufruf gilt unbekannt als kein Strom (der Zähler beginnt dann). Unbekannt zählt für Tiefstand,
  Update und Netz-Regel wie „kein Strom“ (V15).
* **Erste Messung** (der erste Wert irgendeiner Quelle im laufenden Dienst, auch ein später): Der Zustand folgt dem Wert sofort (V4); die
  Rückmeldung (Ring, Ton) entfällt. Ist er „Strom“, gibt ``idle`` einmal ``SyncStarten("start_lader")`` aus, sobald ``Bereit`` da ist.
* **Andocken / Abziehen** sind ein Wechsel des **zusammengeführten** Werts nach der ersten Messung, ausgelöst durch eine Quelle, die vorher schon
  einen Wert hatte (V3: der erste Wert einer zweiten Quelle und das Löschen des Leser-Werts sind keine Rückmeldung). Die Rückmeldung gibt es nur,
  wenn die Sperre ``LADER_SPERRE_S`` frei ist (seit der letzten Rückmeldung **und** seit ``Bereit``): ``AkkuAnzeigen`` (Ring; 5 s, spielt die
  Sitzung 3 s), beim Andocken dazu der Ton ``lader`` (nur wenn nichts spielt und kein Update läuft; Regel 6.2.2a streicht ihn in Leise-Zeiten,
  bei unsicherer Uhr und im Lernmodus) und ein Sync-Check (einmal, nicht während eines Updates). Im Zustand ``herunterfahren`` gibt es keine
  Rückmeldung (V15).
* **Widerspruch** der Quellen wird erst protokolliert (WARNING), wenn er ``STROM_WIDERSPRUCH_S`` anhält, sonst nur DEBUG (V16).
* Die Wiederholung des Start-Syncs ist entfallen; den nächsten Anstoß geben der Takt, das Andocken und HA.

**Was „Leerlauf“ heißt** (Entscheidung O, 09.11.). Es wird nichts gespielt, **egal ob ein Tobie liegt**. Das steht hier als
``belegt``. Ein liegender Tobie in ``pausiert``, ``beendet`` oder ``gehalten`` hält die Box nicht an (Gute Nacht, „stumm“-Fenster: sonst bliebe
sie die ganze Nacht an). Es gelten weiter die Ausnahmen Sync, Update und Lernmodus; Bedienung setzt den Zähler zurück. Beim
Einschalten spielt ein liegender Tobie wie bisher sofort weiter (Entscheidung G).

**Bedienung setzt den Zähler zurück** (Entscheidung der Projektleitung, AP 4.8): Hauptknopf (kurz), ``Weiter``, ``Zurueck``,
``LautstaerkeDrehen`` und ``Kopfhoerer``. HA-Befehle (Sync, Update) setzen den Zähler nicht zurück.

**Abschaltung nach ``LEERLAUF_S``.** Läuft der Zähler ab, ist die Abschaltung ``faellig``. Sie wartet, solange der Lernmodus läuft, ein Sync
oder ein Update läuft oder ein Sync **offen** ist (``SyncStarten`` ausgegeben, Antwort fehlt noch, höchstens ``SYNC_ANTWORT_FRIST_S``).
Die Wartezeit ist ein Zustand, kein neuer Zähler: Endet der Sync oder das Update und die Box ist noch im Leerlauf ohne Strom, fährt sie sofort
herunter. Endet der **Lernmodus**, beginnt der Zähler neu. Kommt Strom, verfällt die Abschaltung.

``Hauptknopf`` lang und ``AkkuTiefstand`` (nicht am Lader) fahren immer herunter, auch während Sync, Update oder Lernmodus (am Strom ignoriert
``idle`` den Tiefstand). Beim Tiefstand wird ein laufender oder offener Sync abgebrochen und einmal der Ton ``akku_leer`` ausgegeben (B12).

**Ein fehlgeschlagenes Herunterfahren ist nicht endgültig** (B1, 09.11.). Meldet ``power`` ``HerunterfahrenFehlgeschlagen``, verlässt ``idle``
den Zustand ``herunterfahren`` und zählt neu; Protokoll und ``EreignisSenden("fehler")`` an HA. Am Mac (``simuliert=True``) wird das Herunterfahren
nur protokolliert; nach ``SIMULATION_RUECKKEHR_S`` kehrt ``idle`` in den normalen Zustand zurück.

**HA-Befehle ``HaSyncAnstossen`` / ``HaUpdateAnstossen``** prüft ``idle`` (Ablaufzeit, Uhr, beim Update die Bedingungen) und reicht sie als
``SyncStarten("ha")`` / ``UpdateStarten`` weiter (Punkt 9.9).

**Sync wegen fehlender Medien (12.11.).** ``session`` meldet ``SyncBedarf("konfig_neu" | "ziel_fehlt")``. ``idle`` macht daraus ``SyncStarten`` mit
demselben Grund, wenn der Sync-Regel (``syncregel.sync_erlaubt``: Netz-Klasse, Strom, Akku) genügt, die Box nicht herunterfährt, kein Update und kein
Sync läuft oder offen ist; ``ziel_fehlt`` zusätzlich frühestens ``ZIEL_FEHLT_SPERRE_S`` nach dem letzten Versuch. Sonst nur Protokoll ``sync`` /
``nicht_erlaubt`` (oder ``ignoriert``) mit ``grund``. Ein offener Sync hält die Abschaltung wie jeder andere.

**Auswahl je Box (01.12.).** ``SyncStarten("auswahl_neu")`` und ``SyncStarten("loeschen_bestaetigt")`` gibt ``app`` selbst aus (``AuswahlNeu`` und
``LoeschenBestaetigen`` gehen an ``app``, nicht an den Kern); ``idle`` sieht sie nur als ``SyncGestartet`` und ``SyncFertig`` / ``SyncAbgebrochen``. Ein von
``app`` unterdrücktes ``ziel_fehlt`` (der letzte Lauf hat das Ziel bewusst weggelassen) wird mit ``SyncAbgebrochen("nichts_zu_holen")`` beantwortet, damit
``sync_offen`` nicht hängen bleibt.

**Das Ziel eines aufgelegten Tobies (W1, 04.12.; ``docs/designs/spielen-waehrend-sync.md`` 7.1).** ``SyncBedarf("ziel_fehlt")`` **mit** ``ziel``:

* wird bei laufendem oder offenem Sync **nicht** ignoriert, sondern als ``SyncStarten("ziel_fehlt", ziel)`` weitergegeben (``app`` bricht den laufenden Lauf
  für das Ziel ab oder merkt es vor); ohne ``ziel`` bleibt alles wie vorher;
* die 60-s-Sperre ``ZIEL_FEHLT_SPERRE_S`` gilt **je Ziel** (``ziel_versuche``);
* jede Ablehnung (Herunterfahren, Update, Regel, offline, Sperre) wird im selben Durchlauf als ``ZielHolen(ende, grund)`` an die Sitzung gegeben, damit
  sie nicht auf die Antwortfrist wartet; ``grund``: ``beschaeftigt``, ``regel``, ``offline``, ``zu_frueh``. Bei ``offline``, ``regel`` und ``zu_frueh`` merkt
  ``idle`` die Ablehnung in ``abgelehnt`` / ``abgelehnt_nr``: ``app`` macht das Ziel zum offenen Ziel (Design W1 6.3), sonst käme der nächste Lauf ohne Ziel-Phase;
* die Regel ist die Ziel-Regel (``sync_erlaubt(..., nur_ziel=True)``): im Hotspot genügt der Akku über ``warnung_prozent`` (kommt wie
  ``leerlauf_abschalten`` über den Zustand);
* ``SyncAbgebrochen("ziel")`` beendet den Sync **nicht** (``app`` startet gleich neu; sonst führe die Box in der Lücke herunter);
* Warten auf Medien (``SitzungGeaendert.wartet_medien``) und die stille Frist am Ende (``leise_luecke``) zählen als belegt; jedes ``ZielHolen`` löscht ``sync_offen``.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from . import events as ev
from .events import Jetzt
from .stromwert import StromQuellen
from .syncregel import ZIEL_AKKU_VORGABE_PROZENT, sync_erlaubt
from .volume import GRENZE_AUSBLENDEN

#: 10 min Leerlauf ohne Strom bis zur Abschaltung (``core-interface.md``, Konstanten; vorher 20 min).
LEERLAUF_S = 600.0
#: Sperre für jede Rückmeldung beim Andocken oder Abziehen (Ring, Ton, Sync), gerechnet ab der letzten Rückmeldung oder ab ``Bereit``.
LADER_SPERRE_S = 10.0
#: So lange gilt „Strom unbekannt“; danach „kein Strom“.
STROM_UNBEKANNT_S = 60.0
#: Ein Widerspruch der beiden Strom-Quellen wird erst nach so langer Dauer als WARNING protokolliert (V16).
STROM_WIDERSPRUCH_S = 5.0
#: Dauer der Akku-Anzeige am Ring beim Andocken und Abziehen; spielt die Sitzung, die kürzere.
ANDOCK_RING_S = 5.0
ANDOCK_RING_SPIELT_S = 3.0
WARNUNG_RING_S = 5.0  # Entscheidung Z, zweite Stufe (11.11.): so lange zeigt der Ring bei ``AkkuWarnung`` den Ladestand
#: So lange hält ein ausgegebenes ``SyncStarten`` ohne Antwort die Abschaltung höchstens auf.
SYNC_ANTWORT_FRIST_S = 60.0
#: Sync-Bedarf ``ziel_fehlt`` (12.11.): frühestens so lange nach dem letzten Versuch wieder (``konfig_neu`` wartet nicht).
ZIEL_FEHLT_SPERRE_S = 60.0
#: Abbruchgrund des Syncs für ein neues Ziel (W1): kein Ende des Syncs, ``app`` startet sofort neu
ABBRUCH_FUER_ZIEL = "ziel"
#: Hauptknopf lang bei laufendem Hörspiel: so lange wird ausgeblendet, dann Pause, Zeiger, Herunterfahren (Entscheidung Y, 11.11.).
AUSSCHALT_AUSBLENDEN_S = 2.0
#: Akku-Tiefstand bei laufendem Hörspiel: so lange wartet ``idle`` höchstens auf das Ende des Tons ``akku_leer`` (``TonFolgeEnde``),
#: bevor es trotzdem ausblendet (Entscheidung Z, 11.11.; ein Ton ist in ``sounds`` auf 10 s begrenzt).
AKKU_TON_WARTEN_S = 12.0
#: Am Mac wird das Herunterfahren nur protokolliert; so lange bleibt ``idle`` danach in ``herunterfahren`` (B1).
SIMULATION_RUECKKEHR_S = 10.0

Ausgabe = tuple[ev.Befehl | ev.InternesEreignis, ...]

#: Zustände von ``update.json``, in denen kein Leerlauf zählt, kein Sync startet und (``testing``) nichts spielt (Punkt 17)
UPDATE_SPERRT = ("laeuft", "testing")


@dataclass(frozen=True, slots=True)
class Zustand:
    modus: str = "aktiv"  # "aktiv" | "leerlauf" | "herunterfahren"
    frist_bis: float | None = None  # mono; nur in ``leerlauf`` ohne Strom, sonst ``None`` (der Zähler läuft nicht)
    faellig: bool = False  # nur in ``leerlauf``: die Zeit ist um, die Abschaltung wartet auf Sync, Update, Lernmodus
    # was die Sitzung meldet
    spielt: bool = False
    figur_liegt: bool = False
    unbekannt: bool = False  # Sitzung im Zustand ``unbekannt`` (Leser-Unterbrechung)
    # was läuft
    lernt: bool = False
    sync_laeuft: bool = False
    update_laeuft: bool = False
    sync_offen_bis: float | None = None  # mono; ``SyncStarten`` ausgegeben, Antwort fehlt
    akku: int | None = None  # letzter ``AkkuStand`` (für die Sync-Regel bei ``SyncBedarf``)
    bedarf_mono: float | None = None  # mono des letzten Versuchs, wegen fehlender Medien zu syncen (12.11.)
    bedarf_ziel: tuple[str, str | None] | None = None  # ``(serie_id, folge)`` von ``SyncBedarf.ziel`` dieses Versuchs (CB-4): ``app`` liest es beim ``SyncStarten("ziel_fehlt")``
    # Sperre ``ZIEL_FEHLT_SPERRE_S`` je Ziel (W1): ``((serie_id, folge), mono)`` der letzten Versuche, höchstens die der letzten 60 s
    ziel_versuche: tuple[tuple[tuple[str, str | None], float], ...] = ()
    wartet_medien: bool = False  # die Sitzung wartet auf Medien (W1): zählt als belegt
    leise_luecke: bool = False  # stille Frist am Ende (Start mit Polster 4.2): zählt als belegt
    luecke_still: bool = False  # stilles Warten (Lücke ohne Netz): zählt höchstens ``LUECKE_WACH_S`` ab ``luecke_still_seit`` als belegt (T1)
    luecke_still_seit: float | None = None
    # Letzte Ziel-Anfrage, die ``idle`` selbst abgelehnt hat (``offline``, ``regel``, ``zu_frueh``): ``app`` liest sie nach jedem Schritt und merkt das Ziel als
    # offenes Ziel vor (Design W1 6.3: es überlebt ``offline`` und ``regel``). ``abgelehnt_nr`` zählt, damit auch dieselbe Ablehnung noch einmal auffällt.
    abgelehnt: tuple[ev.Ziel, str] | None = None
    abgelehnt_nr: int = 0
    # Umgebung
    quellen: StromQuellen = StromQuellen()  # Strom: letzter Wert je Quelle
    gemessen: bool = False  # irgendeine Quelle hat schon einen Wert geliefert (die erste Messung ist vorbei)
    start_mono: float | None = None  # mono des ersten Aufrufs (für ``STROM_UNBEKANNT_S``)
    klasse: str | None = None
    bereit: bool = False
    bereit_mono: float | None = None
    rueckmeldung_mono: float | None = None  # letzte Rückmeldung (Ring, Ton, Sync) beim Andocken oder Abziehen
    start_geprueft: bool = False  # der Sync-Check der ersten Messung (oder ein Andocken) ist erledigt
    widerspruch_seit: float | None = None  # mono; die Quellen widersprechen sich seit diesem Zeitpunkt
    widerspruch_gemeldet: bool = False
    # Rückkehr aus ``herunterfahren`` (Simulation): Zeitpunkt auf ``mono``
    ende_bis: float | None = None
    # Hauptknopf lang bei laufendem Hörspiel (Entscheidung Y): das Ausblenden endet zu diesem Zeitpunkt (mono), dann wird heruntergefahren
    aus_bis: float | None = None
    aus_grund: str = "hauptknopf"  # Grund des Herunterfahrens am Ende des Ausblendens: "hauptknopf" | "akku_tiefstand" (Entscheidung Z)
    # Akku-Tiefstand bei laufendem Hörspiel (Entscheidung Z): ``akku_leer`` läuft, das Ausblenden beginnt mit ``TonFolgeEnde`` oder spätestens dann
    ton_bis: float | None = None
    # Wartungsmodus (Tobias, 01.12.): ``False`` (``[strom] leerlauf_abschalten = false``): der Leerlauf löst keine Abschaltung aus
    leerlauf_abschalten: bool = True
    # ``[strom] warnung_prozent``: im Hotspot genügt für das Ziel eines aufgelegten Tobies ein Akku darüber (W1, Ziel-Regel)
    warnung_prozent: int = ZIEL_AKKU_VORGABE_PROZENT

    @property
    def am_lader(self) -> bool | None:
        """Der zusammengeführte Strom-Wert (``None``: noch von keiner Quelle geliefert)."""
        return self.quellen.wert


def neuer_zustand(leerlauf_abschalten: bool = True, warnung_prozent: int = ZIEL_AKKU_VORGABE_PROZENT) -> Zustand:
    return Zustand(leerlauf_abschalten=leerlauf_abschalten, warnung_prozent=warnung_prozent)


def kennzeichen(zustand: Zustand) -> str:
    return zustand.modus


#: Lücke ohne Netz (T1): So lange zählt das stille Warten höchstens als belegt (ab ``luecke_still_seit``); danach gilt die normale Regel
LUECKE_WACH_S = 1800.0


def belegt(z: Zustand, jetzt: Jetzt | None = None) -> bool:
    """Gegenteil von Leerlauf: es spielt etwas oder die Sitzung wartet auf Medien (ein liegender Tobie allein zählt nicht, Entscheidung O).

    Das stille Warten (``luecke_still``) zählt ``LUECKE_WACH_S`` ab seinem Beginn als belegt; ohne ``jetzt`` gilt es als belegt."""
    if z.luecke_still and (jetzt is None or z.luecke_still_seit is None or jetzt.mono - z.luecke_still_seit < LUECKE_WACH_S):
        return True
    return z.spielt or z.unbekannt or z.wartet_medien or z.leise_luecke


def ausschalten_laeuft(z: Zustand) -> bool:
    """Wartet ``idle`` auf das Ende von ``akku_leer`` oder blendet es aus? Dann zählt keine Taste (Entscheidung Y und Z)."""
    return z.aus_bis is not None or z.ton_bis is not None


def sync_offen(z: Zustand) -> bool:
    return z.sync_offen_bis is not None


def blockiert(z: Zustand) -> bool:
    """Wartet die Abschaltung auf etwas? Lernmodus, Sync, Update oder ein offener Sync."""
    return z.lernt or z.sync_laeuft or z.update_laeuft or sync_offen(z)


def strom(z: Zustand, jetzt: Jetzt) -> bool | None:
    """Strom für die Frist: der zusammengeführte Wert; ohne Wert nach ``STROM_UNBEKANNT_S`` „kein Strom“, davor ``None`` (unbekannt)."""
    w = z.quellen.wert
    if w is not None:
        return w
    if z.start_mono is not None and jetzt.mono - z.start_mono >= STROM_UNBEKANNT_S:
        return False
    return None


def _prot(ebene: str, ereignis: str, ergebnis: str, **daten: str | int | float | bool | None) -> ev.Protokoll:
    return ev.Protokoll("idle", ebene, ereignis, ergebnis, None, daten)  # type: ignore[arg-type]


def _sync_abbrechen(z: Zustand) -> tuple[Zustand, tuple[ev.Befehl, ...]]:
    """Ein beschlossenes Herunterfahren bricht einen laufenden (oder offenen) Sync ab, Grund ``herunterfahren`` (Befund F1, 07.12.).
    Das Löschen ist absturzsicher (Umbenennen, dann Löschen; ``.loeschen-*`` räumt der nächste Dienststart oder Sync): wie beim Akku-Tiefstand."""
    if z.sync_laeuft or sync_offen(z):
        return replace(z, sync_laeuft=False, sync_offen_bis=None), (ev.SyncAbbrechen("herunterfahren"),)  # type: ignore[arg-type]
    return z, ()


def _herunterfahren(z: Zustand, grund: str, *vorher: ev.Befehl | ev.InternesEreignis) -> tuple[Zustand, Ausgabe]:
    z, abbrechen = _sync_abbrechen(z)  # F1: auch Hauptknopf, Leerlauf und das Ende des Ausblendens (der Akku-Tiefstand hat seinen Abbruch in ``vorher``)
    neu = replace(z, modus="herunterfahren", faellig=False, frist_bis=None, aus_bis=None, ton_bis=None)
    return neu, (
        *abbrechen,
        *vorher,
        _prot("INFO", "herunterfahren", "angefordert", grund=grund),
        ev.HerunterfahrenAngefordert(grund),  # type: ignore[arg-type]
    )


def _abgelehnt(befehl: str, befehl_id: str, grund: str, detail: str | None = None) -> ev.EreignisSenden:
    daten: dict[str, str | int | bool | None] = {"befehl": befehl, "befehl_id": befehl_id, "grund": grund}
    if detail is not None:
        daten["detail"] = detail
    return ev.EreignisSenden("befehl_abgelehnt", daten)


def _ha_befehl_pruefen(
    z: Zustand, e: ev.HaSyncAnstossen | ev.HaUpdateAnstossen, name: str, jetzt: Jetzt
) -> Ausgabe | None:
    """Ablaufzeit und Uhr (Punkt 9.9). ``None``: der Befehl ist angenommen und wird weiter geprüft."""
    if jetzt.wall > e.gueltig_bis:
        return (_prot("WARNING", f"{name}_befehl", "abgelaufen", befehl_id=e.befehl_id),)
    if not jetzt.zeit_ok:
        return (
            _prot("WARNING", f"{name}_befehl", "abgelehnt", grund="zeit_unsicher", befehl_id=e.befehl_id),
            _abgelehnt(name, e.befehl_id, "zeit_unsicher"),
        )
    return None


def _update_bedingung(z: Zustand) -> str | None:
    """Erste nicht erfüllte Bedingung für ein Update (Text für ``detail``), sonst ``None``. Unbekannter Strom zählt als „kein Strom“ (V15)."""
    if z.klasse != "home":
        return "Die Box ist nicht im Heimnetz."
    if z.am_lader is not True:
        return "Die Box hängt nicht am Lader."
    if z.spielt:
        return "Es läuft gerade ein Hörspiel."
    if z.sync_laeuft or sync_offen(z):
        return "Es läuft gerade ein Sync."
    if z.update_laeuft:
        return "Es läuft schon ein Update."
    return None


def _sync_check(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Erste bekannte Messung „Strom“: einmal prüfen, ob ein Sync ansteht (``sync`` entscheidet nach der Netz-Regel)."""
    if z.start_geprueft or not z.bereit or z.am_lader is not True:
        return z, ()
    return replace(z, start_geprueft=True, sync_offen_bis=jetzt.mono + SYNC_ANTWORT_FRIST_S), (
        ev.SyncStarten("start_lader"),
        _prot("INFO", "start_sync", "angefordert", grund="start_lader"),
    )


def _als_ziel(ziel: ev.Ziel | tuple[str, str | None] | None) -> ev.Ziel | None:
    """``SyncBedarf.ziel`` als ``Ziel``; das alte Paar ``(serie_id, folge)`` wird angenommen."""
    if ziel is None or isinstance(ziel, ev.Ziel):
        return ziel
    return ev.Ziel(ziel[0], None, ziel[1])


def _sync_bedarf(z: Zustand, e: ev.SyncBedarf, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Medien fehlen lokal (12.11.): sofort syncen, unter denselben Regeln wie jeder Sync. Ist keiner erlaubt, nur Protokoll.

    Mit Ziel (``ziel_fehlt``, W1) gilt statt „kein Sync läuft schon“ die Sperre je Ziel und die Ziel-Regel, und jede Ablehnung geht als
    ``ZielHolen(ende, grund)`` an die Sitzung."""
    ziel = _als_ziel(e.ziel) if e.grund == "ziel_fehlt" else None

    def nein(grund: str, ergebnis: str = "nicht_erlaubt", ende: str | None = None) -> tuple[Zustand, Ausgabe]:
        aus: list[ev.Befehl | ev.InternesEreignis] = [_prot("INFO", "sync", ergebnis, sync_grund=e.grund, grund=grund)]
        zn = z
        if ziel is not None and ende is not None:
            aus.append(ev.ZielHolen(ziel.serie_id, ziel.folge, "ende", ende))
            if ende in ("offline", "regel", "zu_frueh"):  # das Ziel bleibt offen für den nächsten erlaubten Lauf (``app`` liest ``abgelehnt``)
                zn = replace(z, abgelehnt=(ziel, ende), abgelehnt_nr=z.abgelehnt_nr + 1)
        return zn, tuple(aus)

    if z.modus == "herunterfahren" or ausschalten_laeuft(z):  # F4: auch während des Ausblendens und des Wartens auf ``akku_leer`` startet nichts mehr
        return nein("herunterfahren", ende="beschaeftigt")
    if z.update_laeuft:
        return nein("update", ende="beschaeftigt")
    if ziel is None:
        if z.sync_laeuft or sync_offen(z):
            return nein("laeuft_schon", "ignoriert")
        if e.grund == "ziel_fehlt" and z.bedarf_mono is not None and jetzt.mono - z.bedarf_mono < ZIEL_FEHLT_SPERRE_S:
            return nein("zu_frueh", "ignoriert")
        z = replace(z, bedarf_mono=jetzt.mono, bedarf_ziel=None)
        erlaubt, grund = sync_erlaubt(z.klasse, z.am_lader, z.akku)
        if not erlaubt:
            return nein(grund)
        return replace(z, sync_offen_bis=jetzt.mono + SYNC_ANTWORT_FRIST_S), (
            ev.SyncStarten(e.grund),
            _prot("INFO", "start_sync", "angefordert", grund=e.grund),
        )
    schluessel = (ziel.serie_id, ziel.folge)
    letzter = dict(z.ziel_versuche).get(schluessel)
    if letzter is not None and jetzt.mono - letzter < ZIEL_FEHLT_SPERRE_S:
        return nein("zu_frueh", "ignoriert", "zu_frueh")
    versuche = tuple((k, t) for k, t in z.ziel_versuche if k != schluessel and jetzt.mono - t < ZIEL_FEHLT_SPERRE_S)
    z = replace(z, bedarf_mono=jetzt.mono, bedarf_ziel=schluessel, ziel_versuche=versuche + ((schluessel, jetzt.mono),))
    erlaubt, grund = sync_erlaubt(z.klasse, z.am_lader, z.akku, nur_ziel=True, warnung_prozent=z.warnung_prozent)
    if not erlaubt:
        return nein(grund, ende="offline" if grund == "netz_weg" else "regel")
    return replace(z, sync_offen_bis=jetzt.mono + SYNC_ANTWORT_FRIST_S), (
        ev.SyncStarten("ziel_fehlt", ziel),
        _prot("INFO", "start_sync", "angefordert", grund="ziel_fehlt", ziel=ziel.serie_id, folge=ziel.folge),
    )


def _sperre_frei(z: Zustand, jetzt: Jetzt) -> bool:
    if not z.bereit or z.bereit_mono is None:
        return False
    ab = z.bereit_mono if z.rueckmeldung_mono is None else max(z.bereit_mono, z.rueckmeldung_mono)
    return jetzt.mono >= ab + LADER_SPERRE_S


def _bedient(z: Zustand, jetzt: Jetzt) -> Zustand:
    """Bedienung (Taste, Drehregler, Kopfhörer): der Zähler beginnt neu (nur wenn er läuft, also ohne Strom)."""
    if z.modus == "leerlauf" and z.frist_bis is not None:
        return replace(z, faellig=False, frist_bis=jetzt.mono + LEERLAUF_S)
    return z


def _widerspruch(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Widerspruch der Quellen: DEBUG beim Beginn, WARNING erst nach ``STROM_WIDERSPRUCH_S`` (V16), einmal je Widerspruch."""
    if not z.quellen.widerspruch:
        if z.widerspruch_seit is None:
            return z, ()
        return replace(z, widerspruch_seit=None, widerspruch_gemeldet=False), ()
    if z.widerspruch_seit is None:
        return replace(z, widerspruch_seit=jetzt.mono), (
            _prot("DEBUG", "strom", "widerspruch_beginnt", pisugar=z.quellen.pisugar, leser=z.quellen.leser),
        )
    if not z.widerspruch_gemeldet and jetzt.mono - z.widerspruch_seit >= STROM_WIDERSPRUCH_S:
        return replace(z, widerspruch_gemeldet=True), (
            _prot("WARNING", "strom", "widerspruch", pisugar=z.quellen.pisugar, leser=z.quellen.leser, gilt="leser"),
        )
    return z, ()


def _ausblenden_beginnt(z: Zustand, jetzt: Jetzt, grund: str) -> tuple[Zustand, Ausgabe]:
    """Das Ausblenden vor dem Herunterfahren beginnt (Entscheidung Y und Z). Ein laufender Sync endet schon jetzt (F1)."""
    z, abbrechen = _sync_abbrechen(z)
    return replace(z, aus_bis=jetzt.mono + AUSSCHALT_AUSBLENDEN_S, aus_grund=grund, ton_bis=None), (
        *abbrechen,
        _prot("INFO", "herunterfahren", "ausblenden_beginnt", grund=grund, dauer_s=AUSSCHALT_AUSBLENDEN_S),
        ev.AusschaltenAusblenden(AUSSCHALT_AUSBLENDEN_S),
    )


def _auswerten(z: Zustand, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Zähler und Abschaltung nach jedem Ereignis nachführen."""
    if z.modus == "herunterfahren":
        return z, ()
    out: list[ev.Befehl | ev.InternesEreignis] = []

    if z.sync_offen_bis is not None and jetzt.mono >= z.sync_offen_bis:
        z = replace(z, sync_offen_bis=None)
        out.append(_prot("WARNING", "sync_antwort", "fehlt"))

    z, w = _widerspruch(z, jetzt)
    out.extend(w)

    if z.modus == "aktiv" and not belegt(z, jetzt):
        z = replace(z, modus="leerlauf", frist_bis=None, faellig=False)
        out.append(_prot("DEBUG", "leerlauf", "bereit"))
    elif z.modus == "leerlauf" and belegt(z, jetzt):
        z = replace(z, modus="aktiv", faellig=False, frist_bis=None)
        out.append(_prot("DEBUG", "leerlauf", "zaehler_verworfen"))

    if z.modus == "leerlauf" and not z.leerlauf_abschalten:
        # Wartungsmodus: der Zähler läuft nie, die Abschaltung wird nie fällig (Hauptknopf lang und Tiefstand gelten weiter)
        z = replace(z, frist_bis=None, faellig=False)
    elif z.modus == "leerlauf":
        s = strom(z, jetzt)
        if s is not False:
            # mit Strom oder noch unbekannt: der Zähler läuft nicht (Strom verwirft ihn)
            if z.frist_bis is not None or z.faellig:
                out.append(_prot("DEBUG", "leerlauf", "zaehler_verworfen", grund="strom" if s else "unbekannt"))
            z = replace(z, frist_bis=None, faellig=False)
        elif z.frist_bis is None:
            z = replace(z, frist_bis=jetzt.mono + LEERLAUF_S, faellig=False)
            out.append(_prot("DEBUG", "leerlauf", "zaehler_gestartet", frist_s=LEERLAUF_S))
        if z.frist_bis is not None:
            if not z.faellig and jetzt.mono >= z.frist_bis:
                z = replace(z, faellig=True)
                if blockiert(z):
                    out.append(_prot(
                        "INFO", "leerlauf", "wartet",
                        lernmodus=z.lernt, sync=z.sync_laeuft or sync_offen(z), update=z.update_laeuft,
                    ))
            if z.faellig and not blockiert(z):
                z, aus = _herunterfahren(z, "leerlauf")
                out.extend(aus)
    return z, tuple(out)


def _strom_geaendert(z: Zustand, e: ev.LaderGeaendert, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """Ein Strom-Wert einer Quelle. Der Zustand folgt dem zusammengeführten Wert sofort (V4); Rückmeldungen nur bei Andocken und Abziehen."""
    vorher_quelle = z.quellen.leser if e.quelle == "leser" else z.quellen.pisugar
    alt = z.quellen.wert
    z = replace(z, quellen=z.quellen.mit(e))
    neu = z.quellen.wert
    erste = not z.gemessen
    z = replace(z, gemessen=True)
    if erste or vorher_quelle is None:
        # erste Messung, oder erster Wert einer zweiten Quelle (V3): nur der Sync-Check, nie Ring oder Ton
        return _sync_check(z, jetzt)
    if neu == alt or alt is None or neu is None:
        return z, ()
    z = replace(z, start_geprueft=True)  # ein richtiges Andocken oder Abziehen ersetzt den Sync-Check der ersten Messung
    if z.modus == "herunterfahren" or not _sperre_frei(z, jetzt):
        return z, (_prot("DEBUG", "strom", "rueckmeldung_gesperrt", strom=neu),)
    z = replace(z, rueckmeldung_mono=jetzt.mono)
    belegt_jetzt = belegt(z, jetzt)
    dauer = ANDOCK_RING_SPIELT_S if belegt_jetzt else ANDOCK_RING_S
    out: list[ev.Befehl | ev.InternesEreignis] = [
        _prot("INFO", "strom", "andocken" if neu else "abziehen", pisugar=z.quellen.pisugar, leser=z.quellen.leser),
        ev.AkkuAnzeigen("andocken" if neu else "abziehen", dauer),
    ]
    if neu:
        if not belegt_jetzt and not z.update_laeuft:
            out.append(ev.TonSpielen("lader"))  # Regel 6.2.2a des Kerns streicht ihn in Leise-Zeiten, bei unsicherer Uhr, im Lernmodus
        if not z.update_laeuft and not z.sync_laeuft and not sync_offen(z):
            z = replace(z, sync_offen_bis=jetzt.mono + SYNC_ANTWORT_FRIST_S)
            out += [ev.SyncStarten("start_lader"), _prot("INFO", "start_sync", "angefordert", grund="andocken")]
    return z, tuple(out)


def _leser_verbindung(z: Zustand, jetzt: Jetzt, grund: str) -> tuple[Zustand, Ausgabe]:
    """Neues ``HELLO`` oder Ausfall des Lesers: sein Strom-Wert gilt nicht mehr (V2), es gilt ``pisugar``. Keine Rückmeldung (V3)."""
    if z.quellen.leser is None:
        return z, ()
    return replace(z, quellen=StromQuellen(z.quellen.pisugar, None)), (_prot("DEBUG", "strom", "leser_wert_verfallen", grund=grund),)


def _verarbeite(z: Zustand, e: ev.Ereignis | ev.InternesEreignis, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    if isinstance(e, ev.SitzungGeaendert):
        z = replace(z, spielt=e.spielt, figur_liegt=e.figur_liegt, unbekannt=e.zustand == "unbekannt", wartet_medien=e.wartet_medien, leise_luecke=e.leise_luecke, luecke_still=e.luecke_still, luecke_still_seit=e.luecke_still_seit)
        if ausschalten_laeuft(z) and not z.spielt:
            # vor oder während des Ausblendens hat das Hörspiel geendet (Folge zu Ende, abgehoben): nichts mehr auszublenden
            return _herunterfahren(z, z.aus_grund, ev.GrenzeGesetzt(GRENZE_AUSBLENDEN, None))
        return z, ()

    if isinstance(e, ev.LernenGeaendert):
        z = replace(z, lernt=e.aktiv)
        if not e.aktiv and z.modus == "leerlauf" and z.frist_bis is not None:
            z = replace(z, faellig=False, frist_bis=jetzt.mono + LEERLAUF_S)  # der Zähler beginnt neu
        return z, ()

    if isinstance(e, ev.Hauptknopf):
        if e.art == "lang":
            if ausschalten_laeuft(z):
                return z, (_prot("INFO", "herunterfahren", "ignoriert", grund="ausblenden_laeuft"),)  # kein Abbruch, kein Neustart
            if z.spielt and not z.unbekannt:
                # Entscheidung Y (11.11.): erst 2 s ausblenden; die Sitzung pausiert und speichert, wenn ``HerunterfahrenAngefordert`` kommt
                return _ausblenden_beginnt(z, jetzt, "hauptknopf")
            return _herunterfahren(z, "hauptknopf")
        return _bedient(z, jetzt), ()

    if isinstance(e, (ev.Weiter, ev.Zurueck, ev.LautstaerkeDrehen, ev.Kopfhoerer)):
        return _bedient(z, jetzt), ()

    if isinstance(e, ev.TonFolgeEnde):
        if z.ton_bis is not None and z.spielt:
            return _ausblenden_beginnt(z, jetzt, "akku_tiefstand")  # Entscheidung Z: die Durchsage ist zu Ende, jetzt 2 s ausblenden
        return z, ()

    if isinstance(e, ev.AkkuWarnung):
        # Entscheidung Z, zweite Stufe (11.11.): nur Ton und Akku-Anzeige; das Hörspiel läuft weiter (der Ton pausiert es kurz, Regel L)
        # Ladeschutz-Notregel (02.12.): ``notregel=True`` gilt auch am Strom (der Akku fällt trotz Netzteil)
        if z.am_lader is True and not e.notregel:
            return z, (_prot("INFO", "akku_warnung", "ignoriert", grund="am_lader"),)
        if ausschalten_laeuft(z) or z.modus == "herunterfahren":
            return z, (_prot("INFO", "akku_warnung", "ignoriert", grund="ausschalten_laeuft"),)
        return z, (
            ev.TonSpielen("akku_warnung"),
            ev.AkkuAnzeigen("akku_warnung", WARNUNG_RING_S),
            _prot("INFO", "akku_warnung", "ausgegeben"),
        )

    if isinstance(e, ev.AkkuTiefstand):
        if z.am_lader is True and not e.notregel:  # mit ``notregel`` (Ladeschutz, 02.12.) auch am Strom: geordnet herunterfahren
            return z, (_prot("WARNING", "akku_tiefstand", "ignoriert", grund="am_lader"),)
        if ausschalten_laeuft(z):
            return z, (_prot("INFO", "akku_tiefstand", "ignoriert", grund="ausschalten_laeuft"),)  # es wird schon heruntergefahren
        abbrechen: tuple[ev.Befehl, ...] = ()
        if z.sync_laeuft or sync_offen(z):
            abbrechen = (ev.SyncAbbrechen("akku_tiefstand"),)
        z = replace(z, sync_laeuft=False, sync_offen_bis=None)
        if z.spielt and not z.unbekannt:
            # Entscheidung Z (11.11.): erst die Durchsage ``akku_leer`` (das Hörspiel pausiert dafür und läuft danach weiter, Regel L),
            # dann 2 s ausblenden, Stelle speichern, herunterfahren
            return replace(z, ton_bis=jetzt.mono + AKKU_TON_WARTEN_S, aus_grund="akku_tiefstand"), (
                *abbrechen,
                ev.TonSpielen("akku_leer"),
                _prot("INFO", "herunterfahren", "wartet_auf_ton", grund="akku_tiefstand", frist_s=AKKU_TON_WARTEN_S),
            )
        return _herunterfahren(z, "akku_tiefstand", *abbrechen, ev.TonSpielen("akku_leer"))

    if isinstance(e, ev.LaderGeaendert):
        return _strom_geaendert(z, e, jetzt)

    if isinstance(e, (ev.LeserHallo, ev.LeserAlarm)):
        return _leser_verbindung(z, jetzt, "hello" if isinstance(e, ev.LeserHallo) else "ausfall")

    if isinstance(e, ev.Bereit):
        z, out = _sync_check(replace(z, bereit=True, bereit_mono=jetzt.mono), jetzt)
        if not z.leerlauf_abschalten:
            out = (_prot("WARNING", "wartungsmodus", "an",
                         meldung="Wartungsmodus: Leerlauf schaltet nicht ab ([strom] leerlauf_abschalten = false)"), *out)
        return z, out

    if isinstance(e, ev.NetzKlasse):
        return replace(z, klasse=e.klasse), ()

    if isinstance(e, ev.AkkuStand):
        return replace(z, akku=e.prozent), ()

    if isinstance(e, ev.SyncBedarf):
        return _sync_bedarf(z, e, jetzt)

    if isinstance(e, ev.SyncGestartet):
        return replace(z, sync_laeuft=True, sync_offen_bis=None), ()
    if isinstance(e, ev.SyncAbgebrochen) and e.grund == ABBRUCH_FUER_ZIEL:
        # ein Abbruch für ein neues Ziel (W1): ``app`` startet gleich neu, der Sync läuft für ``idle`` weiter (sonst fährt die Box in der Lücke herunter)
        return z, (_prot("DEBUG", "sync", "abbruch_fuer_ziel"),)
    if isinstance(e, ev.ZielHolen):
        return replace(z, sync_offen_bis=None), ()  # jedes ``ZielHolen`` ist die Antwort auf die Anfrage
    if isinstance(e, (ev.SyncFertig, ev.SyncAbgebrochen)):
        return replace(z, sync_laeuft=False, sync_offen_bis=None), ()
    if isinstance(e, ev.UpdateGestartet):
        return replace(z, update_laeuft=True), ()
    if isinstance(e, ev.UpdateZustand):
        # ``laeuft`` und ``testing`` sperren Leerlauf-Abschaltung und Sync; ``ok``, ``zurueck`` und ``failed`` nicht (Punkt 17). Das Ergebnis der Update-Prüfung
        # (``SelbsttestErgebnis``) beendet die Sperre nicht: das entscheidet allein der Wächter (``ok`` oder ``zurueck``).
        laeuft = e.zustand in UPDATE_SPERRT
        if laeuft == z.update_laeuft:
            return z, ()
        return replace(z, update_laeuft=laeuft), (_prot("INFO", "update", "sperre_an" if laeuft else "sperre_aus", zustand=e.zustand),)

    if isinstance(e, ev.HaSyncAnstossen):
        abgelehnt = _ha_befehl_pruefen(z, e, "sync", jetzt)
        if abgelehnt is not None:
            return z, abgelehnt
        if z.sync_laeuft or sync_offen(z):
            return z, (_prot("INFO", "sync_befehl", "ignoriert", grund="laeuft_schon", befehl_id=e.befehl_id),)
        return replace(z, sync_offen_bis=jetzt.mono + SYNC_ANTWORT_FRIST_S), (
            ev.SyncStarten("ha"),
            _prot("INFO", "sync_befehl", "angenommen", befehl_id=e.befehl_id),
        )

    if isinstance(e, ev.HaUpdateAnstossen):
        abgelehnt = _ha_befehl_pruefen(z, e, "update", jetzt)
        if abgelehnt is not None:
            return z, abgelehnt
        detail = _update_bedingung(z)
        if detail is not None:
            return z, (
                _prot("WARNING", "update_befehl", "abgelehnt", grund="bedingung", detail=detail, befehl_id=e.befehl_id),
                _abgelehnt("update", e.befehl_id, "bedingung", detail),
            )
        return z, (
            ev.UpdateStarten(e.befehl_id, e.version, e.commit),
            _prot("INFO", "update_befehl", "angenommen", befehl_id=e.befehl_id, version=e.version),
        )

    return z, ()  # ``Takt`` und alles Übrige: nur der Zähler (``_auswerten``)


def _zurueck_aus_herunterfahren(z: Zustand, jetzt: Jetzt, *vorher: ev.Befehl) -> tuple[Zustand, Ausgabe]:
    """Das Herunterfahren hat nicht gewirkt: wieder ``aktiv``, der Leerlauf-Zähler beginnt neu (ohne Strom)."""
    z = replace(z, modus="aktiv", faellig=False, frist_bis=None, ende_bis=None)
    z, mehr = _auswerten(z, jetzt)
    return z, (*vorher, *mehr)


def _im_herunterfahren(z: Zustand, e: ev.Ereignis | ev.InternesEreignis, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    """``herunterfahren`` ist beschlossen: nur das Ergebnis des Befehls und der Zustand der Umgebung zählen (keine Rückmeldung, V15)."""
    if isinstance(e, ev.HerunterfahrenFehlgeschlagen):
        if e.simuliert:
            if z.ende_bis is not None:
                return z, ()
            return replace(z, ende_bis=jetzt.mono + SIMULATION_RUECKKEHR_S), (
                _prot("INFO", "herunterfahren", "simuliert", rueckkehr_in_s=SIMULATION_RUECKKEHR_S),
            )
        text = f"Herunterfahren fehlgeschlagen: {e.detail}"[:200] if e.detail else "Herunterfahren fehlgeschlagen."
        return _zurueck_aus_herunterfahren(
            z, jetzt,
            _prot("ERROR", "herunterfahren", "fehlgeschlagen", detail=e.detail[:200]),
            ev.EreignisSenden("fehler", {"baustein": "power", "code": "herunterfahren_fehlgeschlagen", "text": text}),
        )
    if z.ende_bis is not None and jetzt.mono >= z.ende_bis:
        return _zurueck_aus_herunterfahren(z, jetzt, _prot("INFO", "herunterfahren", "simulation_zurueck"))
    # Umgebung nachführen, damit die Rückkehr auf dem richtigen Stand beginnt (keine Befehle)
    if isinstance(e, ev.SitzungGeaendert):
        z = replace(z, spielt=e.spielt, figur_liegt=e.figur_liegt, unbekannt=e.zustand == "unbekannt", wartet_medien=e.wartet_medien, leise_luecke=e.leise_luecke, luecke_still=e.luecke_still, luecke_still_seit=e.luecke_still_seit)
    elif isinstance(e, ev.LernenGeaendert):
        z = replace(z, lernt=e.aktiv)
    elif isinstance(e, ev.LaderGeaendert):
        z = replace(z, quellen=z.quellen.mit(e), gemessen=True)
    elif isinstance(e, (ev.LeserHallo, ev.LeserAlarm)):
        z = replace(z, quellen=StromQuellen(z.quellen.pisugar, None))
    elif isinstance(e, ev.NetzKlasse):
        z = replace(z, klasse=e.klasse)
    elif isinstance(e, ev.SyncBedarf) and e.grund == "ziel_fehlt":
        ziel = _als_ziel(e.ziel)
        if ziel is not None:  # die Sitzung wartet auf die Antwort (W1): beschlossenes Herunterfahren heißt „beschäftigt“
            return z, (
                _prot("INFO", "sync", "nicht_erlaubt", sync_grund=e.grund, grund="herunterfahren"),
                ev.ZielHolen(ziel.serie_id, ziel.folge, "ende", "beschaeftigt"),
            )
    return z, ()


def step(zustand: Zustand, ereignis: ev.Ereignis | ev.InternesEreignis, jetzt: Jetzt) -> tuple[Zustand, Ausgabe]:
    if zustand.start_mono is None:
        zustand = replace(zustand, start_mono=jetzt.mono)
    if zustand.modus == "herunterfahren":
        return _im_herunterfahren(zustand, ereignis, jetzt)
    z, out = _verarbeite(zustand, ereignis, jetzt)
    if z.modus != "herunterfahren" and z.ton_bis is not None and jetzt.mono >= z.ton_bis:
        z, aus = _ausblenden_beginnt(z, jetzt, "akku_tiefstand")  # der Ton hat nicht gemeldet, dass er zu Ende ist: trotzdem ausblenden
        out = out + aus
    if z.modus != "herunterfahren" and z.aus_bis is not None and jetzt.mono >= z.aus_bis:
        z, aus = _herunterfahren(z, z.aus_grund)  # das Ausblenden ist zu Ende (Entscheidung Y und Z)
        out = out + aus
    z, mehr = _auswerten(z, jetzt)
    return z, out + mehr
