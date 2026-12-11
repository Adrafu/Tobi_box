"""Einziger Zusammenbau-Punkt: baut Uhr und Module und verdrahtet sie.

reader / player -> Ereignisschlange -> ``core.step`` -> Befehle -> Ausführer.
Der Takt (``TAKT_S`` = 0,1 s) kommt von hier. Befehle laufen in der gegebenen
Reihenfolge in einer eigenen Aufgabe, damit die Ereignisschleife nie auf MPD
oder die Platte wartet (``core-interface.md``, 6.5).

Nie zwei Dinge gleichzeitig (Entscheidung L, 09.11.; ``core-interface.md``, 8.1 und 6.5):

* **Ton vor Hörspiel.** Enthält eine Ausgabe Töne und ``Abspielen``, geben die Töne zuerst an die Tonspur
  (``verarbeite`` stellt sie in der Warteschlange vor das ``Abspielen``). Das Hörspiel startet erst, wenn die
  Spur leer ist, also nach dem Ende des letzten Tons. Läuft kein Ton, startet es sofort und ohne Umweg.
* **Der Ausführer wartet nie auf einen Ton.** Ein verzögerter Start ist eine eigene Aufgabe (``_Start``). Ein
  späteres ``Pausieren`` oder ``Abspielen`` verwirft ihn, solange er noch wartet; zusätzlich prüft er vor dem
  Start, ob die Wiedergabe-Generation ``gen`` und der Zustand des Kerns noch zu ihm passen.
* **Ton während das Hörspiel läuft.** Die Tonspur hält MPD kurz an und setzt es danach fort
  (``Player.ton_pause_beginn`` / ``ton_pause_ende``), ohne dass der Kern es erfährt.

Stufe 3a (AP 3.7): HA, Netz, Strom und Sync hängen hier im Dienst.

* ``[mqtt]`` da: ``Ha`` spricht MQTT. Es veröffentlicht die Meldungen (``Ausgang.melde_async``, danach ``ha.melde``), führt
  ``EreignisSenden`` aus und gibt Konfiguration, Befehle und ``Bestaetigt`` in die Ereignisschleife. Der HA-Ersatz der Stufe 2
  schweigt dann. Ohne ``[mqtt]`` bleibt er aktiv (Mac ohne Broker).
* ``[netz]`` und ``[strom]``: ``Netz`` und ``Power`` messen und senden ``NetzKlasse``, ``AkkuStand``, ``LaderGeaendert`` und
  die Zeitquelle (geteiltes ``Zeitquelle``-Objekt). ``ZeitquelleGeaendert`` stellt die Uhr (``setze_quelle``).
* ``[sync]``: ``Sync`` bekommt Netz-Klasse, Lader und Akku, ``Takt`` für den zeitgesteuerten Start, ``SyncStarten`` und
  ``SyncAbbrechen`` aus dem Kern. Nach einem Sync lädt ``app`` die Bibliothek neu (``BibliothekGeladen``).
* ``SyncFortschritt`` (Ereignis von ``sync``, kein Kernereignis) geht nur an den Statussammler und die Anzeige, nie in den Kern; der Statussammler macht daraus
  das gedrosselte ``sync.prozent`` im Status (``mqtt-v1.md`` 3.3).

Stufe 4 (AP 4.8): Hardware-Funktionen, am Mac mit Simulation hinter derselben Schnittstelle.

* **LED-Ring:** ``LedLogik`` bekommt jedes ``ZustandMelden`` und die Strom-Ereignisse (``beobachte``). Alle ``LED_TAKT_S`` rechnet
  ``_led_lauf`` das Bild: in die Anzeige (``anzeige.ring``, Feld ``farben``), ins Protokoll (nur bei Wechsel des Ring-Zustands)
  und als eine Zeile ins Terminal (nur wenn ``stderr`` ein Terminal ist oder ``ring_ausgabe`` gesetzt ist).
* **Tasten und Drehregler:** ``Bedienung`` (``[tasten]``). Am Pi hängt ``GpioTreiber`` daran (``quelle = "gpio"``); am Mac kommen die
  Eingänge von ``tobibox sim``. ``setze_lautstaerke`` führt Wunsch und Grenze des Kerns nach jedem Schritt nach.
* **Kopfhörer:** ``Buchse`` (``[kopfhoerer]``) mit ``SimKopfhoerer`` oder ``GpioKopfhoerer``. Die erste Messung kommt nach
  ``GeraeteEinstellungen`` (die Kopfhörer-Grenze ist dann bekannt) und vor ``Bereit`` (der Startton klingt schon mit der richtigen Grenze).
* **Leerlauf:** ``HerunterfahrenAngefordert`` bleibt im Kern; der Befehl ``Herunterfahren`` geht wie in AP 3.7 an ``power.fuehre_aus``.
"""

from __future__ import annotations

import argparse
import asyncio
import concurrent.futures
import contextlib
import dataclasses
import logging
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from . import __commit__, __version__, bootid, core, eventlog, fruehton, lauf, library, nachfuehrung, notify, pointer, selftest, store, uhrregel
from . import config as konfig_modul
from . import idle as idle_modul
from . import session as session_modul
from . import simzustand
from . import sync as sync_modul
from . import update as update_modul
from .stand import standard_toene
from . import updatepruefung
from . import events as ev
from .clock import SystemUhr, Uhr
from . import kopie as kp
from .auswahl import AuswahlSpeicher, scanne_lokal, weicht_ab
from .ausgang import Ausgang
from .dauerspeicher import NAME as DAUERN_DATEI
from .dauerspeicher import DauerSpeicher
from .controls import Bedienung, GpioTreiber
from .gehoert_puffer import GehoertPuffer
from .ha import Ha
from .headphones import Buchse, GpioKopfhoerer, SimKopfhoerer
from .led import DECKEL_PROZENT, LedLogik
from .led_treiber import RingAusgabe, schreiber_aus_konfig
from .net import Netz, SimSsid, TimedatectlNtp, Zeitquelle
from .player import Player
from .ladeschutz import DATEI as LADESCHUTZ_DATEI
from .ladeschutz import Ladeschutz
from .power import Power, SimStrom
from .reader import Leser
from .schreibzaehler import Schreibzaehler
from .zielvermittlung import ZielVermittlung
from .sounds import Kennlinie, Toene
from .status import Statussammler
from .sync import MpdHaken, Sync, SyncFortschritt
from .volume import wirksame_grenze
from .store import KonfigStore, ResumeStore, raeume_auf

TAKT_S = 0.1
LED_TAKT_S = 0.1  # Ring neu rechnen und zeigen (Atmen, Blinken, Lauflicht)
VERBINDEN_WARTEN_S = 10.0  # so lange wartet ``starte`` auf MPD, bevor ``Bereit`` kommt
ENDE_WARTEN_S = 5.0
ABBRUCH_SYNC_WARTEN_S = 15.0  # ``sync`` wartet nach SIGTERM bis zu 10 s auf rsync
#: F2/F3: Gesamtfrist für die Schritte von ``beende`` samt ``_raeume_auf``. Jeder Schritt bekommt höchstens den Rest (mindestens ``ENDE_MIN_SCHRITT_S``).
#: Das Speichern von „Gehört“ und Outbox (A-1) hat feste Fristen, die die früheren Schritte nicht aufbrauchen können. Worst Case insgesamt:
#: ``ENDE_GESAMT_S`` + feste Speicher-Fristen + bis zu 20 Schritte à ``ENDE_MIN_SCHRITT_S`` + ``SCHLEIFE_AUFGABEN_WARTEN_S`` + ``THREAD_ENDE_WARTEN_S``,
#: also etwa 30 s (Test ``test_f3_zahlen_passen_zusammen``). ``TimeoutStopSec`` der Einheit (``deploy/pi/tobiboxd.service``) liegt mit Reserve darüber.
THREAD_PRAEFIX = "tobibox-w"
ENDE_GESAMT_S = 16.0
ENDE_MIN_SCHRITT_S = 0.2
GEHOERT_ENDE_WARTEN_S = 4.0  # F5, A-1: „Gehört“ schreiben (``fsync`` im Thread); feste Frist, unabhängig von der Gesamtfrist
#: S3-B4: Zeiger-Schreiber am Dienstende leeren. So viel wie vorher ``befehle`` und ``befehle_nach`` zusammen (je 5 s) auf das Schreiben warten durften;
#: der Schritt zählt zur Gesamtfrist ``ENDE_GESAMT_S`` (nicht ``fest``), ``_warte`` kappt ihn auf den Rest, er geht nie darüber hinaus.
ZEIGER_ENDE_WARTEN_S = 10.0
#: S3-B4: Beim ``Herunterfahren`` läuft das Leeren des Schreibers **parallel** zum Warten auf ``akku_leer`` (``TON_VOR_HERUNTERFAHREN_S``, 5 s) und gilt ab Beginn des Befehls,
#: ``poweroff`` kommt also nach höchstens ``max(5, 8)`` s statt nach 5 + 8 s. Es ist kein Teil von ``ENDE_GESAMT_S`` (``beende`` ist ein anderer Weg). Worst Case bis ``poweroff``:
#: 8 s (Zeiger) + wenige ``to_thread``-Aufrufe (``lauf.loesche``); danach beendet systemd den Dienst über ``beende`` (höchstens ~30 s, siehe oben), gerechnet ab ``poweroff``,
#: nicht ab dem Befehl. ``TimeoutStopSec`` (45 s) zählt erst ab dem Stopp-Auftrag, die 8 s liegen davor und verbrauchen nichts davon.
ZEIGER_VOR_HERUNTERFAHREN_S = 8.0
OUTBOX_ENDE_WARTEN_S = 2.0  # A-1: Outbox am Ende von ``beende``; feste Frist
SCHLEIFE_AUFGABEN_WARTEN_S = 1.0  # ``lauf_mit_frist``: Aufgaben, die nach dem Lauf noch offen sind
LOESCHRESTE_WARTEN_S = 60.0  # A-5: Aufräumen von ``.loeschen-*`` beim Start
AUFGABEN_ENDE_WARTEN_S = 3.0  # abgebrochene Hintergrundaufgaben in ``_raeume_auf``
THREAD_ENDE_WARTEN_S = 3.0  # F2: so lange wartet das Prozessende auf Threads (``rmtree``, ``fsync``), danach geht der Prozess hart aus
#: ``[netz] quelle = "sim"`` ohne eigene Namen: Mit diesen WLAN-Namen bildet ``tobibox sim net`` die Klassen ab.
SIM_HEIM_SSID = "sim-heim"
SIM_HOTSPOT_SSID = "sim-hotspot"
#: Start-Sync am Lader, solange die Netz-Klasse noch unbekannt ist: so lange wartet ``App`` auf die erste ``NetzKlasse`` (B7).
NETZ_KLASSE_WARTEN_S = 30.0
#: Pi ohne ``[netz]`` und ``[strom]``: so oft prüft ``App`` die NTP-Synchronisierung der Systemuhr (B15).
SYSTEMUHR_PRUEFEN_S = 10.0
#: Steht die Marke des Frühtons auf ``start``, wartet ``App`` mit jedem Ton des Kerns bis ``fertig``, höchstens so lange ab ``Bereit`` (Ein/Aus, 10.11.).
FRUEHTON_WARTEN_S = 3.0
FRUEHTON_PRUEFEN_S = 0.1
#: Vor dem Herunterfahren wartet ``App`` höchstens so lange auf den Ton ``akku_leer`` (B12).
TON_VOR_HERUNTERFAHREN_S = 5.0
#: Auswahl je Box (5.5): mehrere ``konfig_neu`` und ``auswahl_neu`` kurz hintereinander fasst die Box zu einem Lauf zusammen.
AUSWAHL_SAMMELN_S = 2.0
#: B9 (Auswahl je Box, 5.5): Kommt während des Holens eine neue Revision und danach so lange keine weitere, bricht die Box das Holen ab und startet neu.
AUSWAHL_ABBRUCH_RUHE_S = 60.0
#: CB-8: So lange wartet der erste Sync nach dem Start höchstens auf die zurückgehaltene Auswahl (nur mit ``[mqtt]``).
AUSWAHL_THEMA_WARTEN_S = 60.0
#: W1-3 (6.2): Teilladen der Bibliothek für den Ziel-Ordner höchstens so oft (das erste nach einem Warten sofort)
TEILLADEN_ABSTAND_S = 5.0
#: Start mit Polster 4.3: so oft prüft die Drosselung des Teilladens, ob die Sitzung inzwischen auf Medien wartet (dann entfällt sie)
TEILLADEN_PRUEFEN_S = 0.25
#: Start mit Polster 4.3 (CP-1): Mindestabstand zwischen zwei Teilladen, solange die Sitzung auf Medien wartet (statt ``TEILLADEN_ABSTAND_S``)
TEILLADEN_WARTEN_ABSTAND_S = 1.0
#: Lücke ohne Netz 5 (GB-10): Im stillen Warten startet der Takt ein offenes Ziel mit Netz spätestens alle 5 min neu (statt ``[sync] intervall_s``)
LUECKE_WIEDERHOLUNG_S = 300.0
#: P4-B5c (Lücke ohne Netz 5): Im stillen Warten mit laufendem Sync liest ``app`` die Zielserie so oft neu (der Hauptteil meldet keine Dateien)
LUECKE_NACHLESEN_S = 10.0
#: W1-3: ``bei_ziel_ende`` wartet höchstens so lange auf das Teilladen, bevor ``ZielHolen(ende)`` in den Kern geht
TEILLADEN_WARTEN_MAX_S = 15.0
ENV_KONFIG = "TOBIBOX_CONFIG"
STANDARD_KONFIG = "tobibox.toml"
STANDARD_TOENE = standard_toene(__file__)  # Quellbaum: ``box/sounds``; gebauter Stand: ``<stand>/sounds`` (CU1-10)

log = logging.getLogger("tobibox.app")

#: ``SyncAbgebrochen`` mit diesen Gründen ist kein Ende eines Laufs (``Sync.start`` oder ``app`` hat abgelehnt)
_KEIN_LAUF = ("regel", "nicht_eingerichtet", "nichts_zu_holen")


def _ziel_in_auswahl(a, ziel: tuple[str, str | None]) -> bool:
    """Steht das Ziel (Serie, bei einem Folgen-Ziel die Folge) in der gültigen Auswahl? Ein Eintrag zählt über Serien-ID oder Ordner."""
    serie, folge = ziel
    for e in a.eintraege:
        if serie not in (e.serie, e.ordner):
            continue
        if e.folgen is None or folge is None or folge in e.folgen:
            return True
    return False


@dataclass(slots=True)
class _Start:
    """Ein ``Abspielen``, das auf das Ende der Töne wartet (Entscheidung L)."""

    befehl: ev.Abspielen
    task: asyncio.Task | None = None
    wartet: bool = True  # ``False``, sobald der Start wirklich beginnt: dann nicht mehr abbrechen


def _ring_zeile(r) -> str:  # type: ignore[no-untyped-def]
    """Der Ring als eine Zeile: Zustand, Helligkeit und zehn Farbpunkte (ANSI-Truecolor), gerundet auf ganze Prozent."""
    # Farben auf den Deckel bezogen (volle Farbe bei 25 %), sonst wären die Punkte im Terminal kaum zu sehen
    f = min(1.0, r.helligkeit / DECKEL_PROZENT)
    punkte = "".join(
        f"\x1b[38;2;{round(c[0] * f)};{round(c[1] * f)};{round(c[2] * f)}m\u25cf" for c in r.leds[::4]
    )
    return f"Ring: {r.zustand:<16} {round(r.helligkeit):3d} %  {punkte}\x1b[0m"


def _terminal_zeile(text: str) -> None:
    """Eine Zeile im Terminal, die sich selbst überschreibt (``stderr``, nur wenn ein Terminal dranhängt)."""
    sys.stderr.write("\r\x1b[2K" + text if text else "\r\x1b[2K\n")
    sys.stderr.flush()


def _ms(seit: float) -> int:
    return round((time.monotonic() - seit) * 1000)


def _protokolliere_leser(e: ev.Ereignis) -> None:
    """Die Kette des Auflegens und Abhebens ins Ereignisprotokoll (``data-model.md``, 8).

    ``PLACED`` und ``LOCKED`` kommen von der Firmware schon entprellt (``reader-v1.md``); der Dienst
    schreibt deshalb ``aufgelegt`` und ``entprellt`` im selben Augenblick. ``zugeordnet`` und
    ``spielt`` schreibt die Sitzung. Der Zeitstempel von ``aufgelegt`` ist der Startpunkt der
    Messung (``tools/measure_audio_latency.py``).
    """
    if isinstance(e, ev.Aufgelegt):
        eventlog.logge("reader", "INFO", "aufgelegt", "ok", e.vorgang,
                       daten={"uid": e.uid, "typ": e.typ, "tonie": e.tonie, "seq": e.seq})
        eventlog.logge("reader", "INFO", "entprellt", "ok", e.vorgang, daten={"seq": e.seq})
    elif isinstance(e, ev.Gesperrt):
        eventlog.logge("reader", "INFO", "aufgelegt", "ok", e.vorgang, daten={"uid": None, "gesperrt": True, "seq": e.seq})
        eventlog.logge("reader", "INFO", "entprellt", "ok", e.vorgang, daten={"seq": e.seq})
    elif isinstance(e, ev.Abgehoben):
        eventlog.logge("reader", "INFO", "abgehoben", "ok", e.vorgang, daten={"seq": e.seq})


class App:
    def __init__(
        self,
        konfig: konfig_modul.BoxKonfig,
        *,
        uhr: Uhr | None = None,
        melde_bereit: bool = True,
        boot_id: bootid.BootId = bootid.lese,
        ring_ausgabe: Callable[[str], None] | None = None,
        marken: Path | str | None = None,
        update_ordner: Path | str | None = None,
        opt_ordner: Path | str | None = None,
    ) -> None:
        self.konfig = konfig
        self.uhr: Uhr = uhr or SystemUhr()
        self._melde_bereit = melde_bereit
        self._boot_id = boot_id
        self._marken = Path(marken) if marken is not None else fruehton.MARKEN_VERZEICHNIS  # Marke des Frühtons (``fruehton.py``)
        self._fruehton_wort: str | None = None  # ``start``, solange der Frühton noch läuft und ``app`` auf ihn wartet
        self._fruehton_bis = 0.0
        self._marker_uid: str | None = None  # zuletzt in ``lauf.json`` festgehaltener Tobie
        self._letzter_vorgang: str | None = None
        self._herunterfahren = False  # nach Herunterfahren kein Marker mehr
        zustand = konfig.pfade.zustand
        self.resume = ResumeStore(zustand)
        self.schreibzaehler = Schreibzaehler()  # B-055: Zeiger-Schreibungen je Tag, nur im Speicher
        # S3-B4: ``ZeigerSpeichern`` wird nur übergeben; ein Schreiber schreibt in der Reihenfolge der Übergabe, der Ausführer wartet nicht auf die SD-Karte
        self._zeiger_schlange: asyncio.Queue[tuple[ev.ZeigerSpeichern, float]] = asyncio.Queue()
        self._zeiger_schreiber: asyncio.Task | None = None
        self._zeiger_offen = 0  # übergeben, noch nicht fertig geschrieben (für die Meldung bei Zeitüberschreitung)
        self.konfig_store = KonfigStore(zustand)
        self.auswahl = AuswahlSpeicher(zustand)  # ``var/auswahl.json`` (Auswahl je Box); ``ha`` und ``sync`` teilen ihn
        self.bibliothek = library.Bibliothek(())
        self.dauern = DauerSpeicher(Path(zustand) / DAUERN_DATEI)  # ``var/dauern.json``: Dauern je Track, damit Start und Neuladen nicht jede Datei öffnen (B14)
        self.teilfolgen_pfad = Path(zustand) / library.TEILFOLGEN_DATEI  # ``var/teilfolgen.json``: Soll-Tracks der Teilfolgen (W1; nur lesen, ``sync`` schreibt)
        self._bereit_gesendet = False  # ab ``Bereit`` gehört das Beenden dem normalen Weg (``beende``), nicht dem Abbruch des Starts (B14)
        self._abbruch_laden = threading.Event()  # ``anhalten`` setzt es; ``lade_bibliothek`` (Thread) endet dann schnell, ohne zu schreiben (B14)
        # ``leser.geraet = "sim"``: kein Leser, die Leser-Ereignisse kommen aus ``sim`` (12.2: ``simulation``)
        self.status = Statussammler(leser_simulation=konfig.leser.simulation)
        self.status.auswahl_wartet = self.auswahl.wartet_aktiv  # ``sync.ergebnis = wartet_bestaetigung`` (12.1)
        self.ausgang = Ausgang(
            zustand, self.uhr, self.ereignisse_ein, self.konfig_store, self.status_auskunft, self.anzeige_auskunft,
            asynchron=True
        )
        self.outbox = self.ausgang.outbox
        # Stufe B „Gehört“: Beobachter und Puffer ``gehoert.json`` (Kennung des Geräts und Folgendauer holt er sich beim Laden und je Sitzung)
        self.gehoert = GehoertPuffer(zustand, boot_id=lambda: self._boot_id(), dauer=self._folge_dauer_s, asynchron=True)
        self.sim = self.ausgang.sim
        self.ha_ersatz = self.ausgang.ha_ersatz
        self._baue_stufe_3a()
        self._baue_stufe_4(ring_ausgabe)
        self._verloren_basis = len(store.verlorene_dateien)  # ``datei_verloren`` zählt erst seit dem Start
        self.kern = core.neuer_zustand(
            konfig.strom.leerlauf_abschalten if konfig.strom else True,
            konfig.strom.warnung_prozent if konfig.strom else idle_modul.ZIEL_AKKU_VORGABE_PROZENT,
        )
        self.ereignisse: asyncio.Queue[ev.Ereignis] = asyncio.Queue()
        self.befehle: asyncio.Queue[tuple[ev.Befehl, float]] = asyncio.Queue()
        # Box-Update (``docs/designs/box-update.md`` 5.2; ``core-interface.md`` Punkt 17): auslösen, ``update.json`` lesen, Ergebnis melden. Am Mac und in der
        # Simulation (``SimStrom`` oder kein ``[strom]``) kein ``sudo`` und keine Anfrage-Datei: nur das Journal (wie beim Herunterfahren).
        self.update = update_modul.UpdateDienst(
            laufende_version=__version__,
            anfrage_ordner=Path(zustand) / update_modul.ANFRAGE_ORDNER_NAME,
            update_ordner=update_ordner if update_ordner is not None else update_modul.UPDATE_ORDNER,
            opt_ordner=opt_ordner if opt_ordner is not None else update_modul.OPT_ORDNER,
            ausgabe=self.ereignisse.put_nowait,
            melde_fehler=self._update_melde_fehler,
            boot_id=lambda: self._boot_id(),
            simuliert=self.power is None or bool(getattr(self.power.treiber, "simuliert", False)),
        )
        self._update_pruefung_aufgabe: asyncio.Task | None = None
        self.player = Player(
            self.ereignisse.put_nowait, konfig.mpd.host, konfig.mpd.port, medien=konfig.pfade.medien
        )
        self.leser = Leser(self.ereignisse.put_nowait, konfig.leser.geraet)
        self.toene = Toene(
            konfig.toene.ordner or STANDARD_TOENE,
            konfig.toene.kommando,
            kennlinie=Kennlinie(konfig.toene.kennlinie, konfig.toene.softvol_bereich_db),
            vor=self._ton_vor,
            nach=self._ton_nach,
            pegel_quelle=self._ton_pegel,
            bevor=self._warte_fruehton,
        )
        self._start: _Start | None = None  # verzögerter Start, solange er auf die Töne wartet
        # Pegel der Töne (Entscheidung J, 09.11.): die **dauerhafte** wirksame Grenze und Lautstärke des Kerns, ohne die
        # Rampen „ausblenden“ und „gute_nacht“ (sonst wären Töne nach dem Ausblenden unhörbar, B2). Sie werden nach
        # jedem Kern-Schritt nachgeführt (``_ton_pegel_nachfuehren``); vor dem ersten Befehl gilt die Konfiguration.
        self.grenze = konfig.lautstaerke.max
        self.lautstaerke = min(konfig.lautstaerke.start, konfig.lautstaerke.max)
        self.bereit = asyncio.Event()
        self._stopp = asyncio.Event()
        self._ende_bis: float | None = None  # F3: Ablauf der Gesamtfrist (``loop.time()``), gesetzt von ``beende``
        self._aufgaben: list[asyncio.Task] = []
        self._hintergrund: set[asyncio.Task] = set()  # kurze Aufgaben (Sync abbrechen, Bibliothek neu laden) und der Zeiger-Schreiber (lebt dauerhaft, ``_raeume_auf`` bricht ihn ab)
        self._bibliothek_laedt = False
        # W1-3 (6.2): ein Laden nach dem anderen; Anforderungen während eines Ladens werden gemerkt, nicht verworfen
        self._lade_sperre = asyncio.Lock()
        self._neu_laden_gemerkt = False
        self._teil_offen: set[str] = set()  # Ordner, die das nächste Teilladen liest
        self._teil_aufgabe: asyncio.Task | None = None
        self._teil_zuletzt = float("-inf")
        self._teil_ende = float("-inf")  # CR-1: ``time.monotonic`` am Ende des letzten Durchgangs von ``_teil_lauf``; der Abstand des Nachlesens zählt ab hier
        self._nachlesen_voll = False  # CR-4: ``lade_teil`` ging nicht (doppelte Serien-ID, volles Laden): in dieser Lücke nicht noch einmal nachlesen
        self._sync_aus = False  # CR-3: ``SyncFertig`` oder Abbruch gesehen, noch kein neues ``SyncGestartet`` (``BibliothekGeladen.sync_laeuft``)
        self._teil_journal: dict[str, tuple[object, int, int]] = {}  # CR-5: je Ordner der letzte Stand der ``teil_geladen``-Zeile, Zahl und längste Dauer der übersprungenen Runden
        self._haupt_begonnen = False  # der Lauf hat den Hauptteil begonnen (das Holen kann Dateien gebracht haben)
        self._mpd_offen: set[str] = set()  # Ordner mit geholten Dateien, die MPD noch nicht (ganz) eingelesen hat: erst einlesen, dann ``_lade_voll``
        self._geholt = False  # der Lauf hat Dateien geholt (``bei_datei_da``): nach seinem Ende lädt ``app`` die Bibliothek neu
        self._feste_ziele_stand: tuple[str, ...] | None = None
        #: Auswahl je Box (5.5): ein Lauf war gerade im Gange, als eine neue Revision oder eine Bestätigung kam; danach wird nachgeholt
        self._nachlauf: str | None = None
        self._auswahl_aufgabe: asyncio.Task | None = None
        self._holen_abbruch_aufgabe: asyncio.Task | None = None  # B9: Ruhefrist, nach der ein laufendes Holen einer neuen Revision weicht

    def _baue_stufe_3a(self) -> None:
        """HA, Netz, Strom und Sync aus der Konfiguration (jeder Abschnitt ist optional)."""
        k = self.konfig
        self.zeitquelle: Zeitquelle | None = None
        self.netz: Netz | None = None
        self.power: Power | None = None
        self.ladeschutz: Ladeschutz | None = None  # nur mit ``[strom]`` (sonst kein Ladeschutz, Design 4.1)
        self.ha: Ha | None = None
        self.sync: Sync | None = None
        self._abgelehnt_nr = 0  # zuletzt gesehener ``idle.abgelehnt_nr`` (``_abgelehnte_ziele_merken``)
        self.ziele: ZielVermittlung | None = None  # nur mit ``[sync]``
        self._systemuhr_ntp: TimedatectlNtp | None = None
        self._netz_bekannt = asyncio.Event()  # erste ``NetzKlasse`` ist angekommen (B7)
        self._sim_werte = simzustand.SimWerte()  # zuletzt gesetzte Sim-Werte, über den Neustart gemerkt (``simzustand``)
        self._leser_strom_wieder: bool | None = None  # wiederhergestellter Strom des simulierten Lesers (kommt gleich nach ``Bereit``)
        if k.netz is None and k.strom is None and self._systemuhr_pruefen_noetig():
            # Pi ohne ``[netz]`` und ``[strom]`` (B15): Die Systemuhr gilt nur mit NTP-Synchronisierung als sicher.
            self.zeitquelle = Zeitquelle(system=False)
            self._systemuhr_ntp = TimedatectlNtp()
            self._uebernimm_zeitquelle(self.zeitquelle.quelle, self.zeitquelle.vertrauenswuerdig)
            eventlog.logge(
                "app", "WARNING", "systemuhr", "ntp_pflicht",
                meldung="Ohne [netz] und [strom] gilt die Systemuhr nur mit NTP-Synchronisierung als sicher.",
            )
        if k.netz is not None or k.strom is not None:
            # Am Mac (alles ``sim``) gilt die Systemuhr; sonst bewerten NTP (``net``) und RTC (``power``) die Uhr.
            system = uhrregel.alle_sim(k.netz, k.strom)
            self.zeitquelle = Zeitquelle(system=system)
            self._uebernimm_zeitquelle(self.zeitquelle.quelle, self.zeitquelle.vertrauenswuerdig)
        if k.netz is not None:
            netz_k = k.netz
            if netz_k.simulation:
                netz_k = replace(
                    netz_k, heim_ssid=netz_k.heim_ssid or SIM_HEIM_SSID, hotspot_ssid=netz_k.hotspot_ssid or SIM_HOTSPOT_SSID
                )
            self.netz = Netz.aus_konfig(netz_k, self.zeitquelle, self.ereignisse_ein)
            if isinstance(self.netz._ssid, SimSsid):
                self.sim.netz_haken = self._sim_netz
        if k.strom is not None:
            wanduhr = lambda: (lambda j: (j.wall, j.zeit_ok))(self.uhr.jetzt())  # noqa: E731
            # Ladeschutz (02.12.): Soll aus ``var/vorgaben.json`` und von ``tobibox/<box>/vorgaben``; ``power`` setzt ihn am PiSugar
            self.ladeschutz = Ladeschutz(Path(k.pfade.zustand) / LADESCHUTZ_DATEI, zeit=wanduhr)
            self.power = Power.aus_konfig(k.strom, self.zeitquelle, self.ereignisse_ein, self.ladeschutz, wanduhr)
            if isinstance(self.power.treiber, SimStrom):
                self.sim.strom_haken = self._sim_strom
                self.sim.ladeschutz_haken = self._sim_ladeschutz
        self._sim_werte_wiederherstellen()
        if k.leser.simulation:
            self.sim.leser_strom_haken = self._sim_leser_strom
        if k.mqtt is not None:
            self.ha = Ha(
                k.mqtt, konfig_store=self.konfig_store, outbox=self.outbox, status=self.status, uhr=self.uhr,
                ausgabe=self.ereignisse_ein, medien=k.pfade.medien, serien=lambda: self.bibliothek.serien,
                gehoert=self.gehoert, auswahl=self.auswahl, ladeschutz=self.ladeschutz,
            )
            if self.power is not None:
                self.power.bei_ladeschutz = self.ha.ladeschutz_geaendert  # nach jeder Messung und jedem Setzen
            self.ausgang.ha = self.ha  # ab jetzt bestätigt HA, nicht der HA-Ersatz
        if k.sync is not None:
            haken = MpdHaken(k.mpd.host, k.mpd.port)
            self.sync = Sync(
                k.sync, k.pfade.medien, ausgabe=self.ereignisse_ein,
                aktuelle_datei=haken.aktuelle_datei, einlesen=haken.einlesen,
                rsync=k.sync.rsync or "rsync", bibliothek_laden=self._bibliothek_neu_laden,
                auswahl=self.auswahl, playlist_dateien=haken.playlist_dateien,
                zeit=lambda: (lambda j: (j.wall, j.zeit_ok))(self.uhr.jetzt()),
                # CB-8: Mit ``[mqtt]`` wartet der erste Sync nach dem Start auf die zurückgehaltene Auswahl, bevor „nie gesehen“ gilt
                auswahl_warten_s=AUSWAHL_THEMA_WARTEN_S if k.mqtt is not None else 0.0,
                zustand=k.pfade.zustand,
                warnung_prozent=k.strom.warnung_prozent if k.strom is not None else idle_modul.ZIEL_AKKU_VORGABE_PROZENT,
            )
            # W1-3: ``ZielVermittlung`` führt Ziel und Phase je Lauf; ``Sync`` ruft sie und die Bibliothek über Rückrufe
            self.ziele = ZielVermittlung(
                self.sync, self.auswahl, lambda e: self.ereignisse.put_nowait(e), self._spawn, self._herunterfahren_laeuft,
                self._teil_fertig, self._nach_lauf,
            )
            self.sync.bei_phase = self._bei_phase
            self.sync.start_gesperrt = self._sync_gesperrt  # F4: kein Lauf nach dem Beschluss, aus keinem Weg; Box-Update: nicht in ``laeuft`` und ``testing``
            self.sync.bei_ziel_ende = self.ziele.bei_ziel_ende
            self.sync.bei_datei_da = self._datei_da
            self.sync.bei_mpd_offen = self._mpd_offen_merken

    def _systemuhr_pruefen_noetig(self) -> bool:
        """Echte Systemuhr auf Linux (Pi): ohne NTP ist die Zeit unsicher. Am Mac (und mit Test-Uhr) gilt sie als sicher.

        ``[uhr] ntp_pflicht`` überstimmt die Vorgabe nach dem Betriebssystem (es gibt keine Abfrage „bin ich am Mac?“ im Dienst)."""
        if not isinstance(self.uhr, SystemUhr):
            return False
        return uhrregel.systemuhr_pruefen_noetig(self.konfig.uhr.ntp_pflicht)

    def _baue_stufe_4(self, ring_ausgabe: Callable[[str], None] | None) -> None:
        """LED-Ring, Tasten und Drehregler, Kopfhörer-Buchse (AP 4.8). Ohne Abschnitt in der Konfiguration gilt ``sim``."""
        k = self.konfig
        self._loop: asyncio.AbstractEventLoop | None = None
        self.led = LedLogik()
        self.ring_ausgabe = RingAusgabe(schreiber_aus_konfig(k.led))  # APA102 am Pi (``[led] treiber``)
        self._ring_zustand: str | None = None
        self._ring_text = ""
        self._ring_ausgabe = ring_ausgabe if ring_ausgabe is not None else (_terminal_zeile if sys.stderr.isatty() else None)
        self._ring_zeile_offen = False
        self.bedienung = Bedienung(
            self._bedienung_ein,
            lang_s=k.tasten.lang_s,
            stand=min(k.lautstaerke.start, k.lautstaerke.max),
            grenze=k.lautstaerke.max,
        )
        self.gpio_tasten: GpioTreiber | None = None
        if not k.tasten.simulation:
            t = k.tasten
            self.gpio_tasten = GpioTreiber(
                self.bedienung, pin_vor=t.pin_vor, pin_zurueck=t.pin_zurueck,  # type: ignore[arg-type]
                pin_dreh_a=t.pin_dreh_a, pin_dreh_b=t.pin_dreh_b, pin_haupt=t.pin_haupt,  # type: ignore[arg-type]
            )
        kh = k.kopfhoerer
        self.kopfhoerer_treiber: SimKopfhoerer | GpioKopfhoerer = (
            SimKopfhoerer() if kh.simulation else GpioKopfhoerer(kh.gpio_pin, aktiv_niedrig=kh.aktiv_niedrig)  # type: ignore[arg-type]
        )
        self.buchse = Buchse(self.kopfhoerer_treiber, self.ereignisse_ein, intervall_s=kh.intervall_s)
        if kh.simulation:
            self.sim.kopfhoerer_haken = self._sim_kopfhoerer
        self.sim.zeit_haken = self._sim_zeit
        self.sim.regler_haken = self._sim_regler
        self.sim.quelle_sim = self._sim_quellen()

    def _sim_quellen(self) -> dict[str, bool]:
        """Welche Eingänge darf ``sim`` bedienen (B9)? Nur die, deren Quelle ``sim`` ist, oder alle mit ``[sim] erlauben = true``.

        Ohne ``[netz]``/``[strom]`` gibt ``sim`` ``NetzKlasse``, ``AkkuStand`` und ``LaderGeaendert`` selbst aus (Mac): erlaubt.
        Die Zeit stellt ``sim`` nur, wenn die Systemuhr nicht von NTP abhängt (Mac, ``[netz]``/``[strom]`` auf ``sim``)."""
        k = self.konfig

        def ok(quelle_sim: bool) -> bool:
            return k.sim.erlauben or quelle_sim

        tasten = ok(k.tasten.simulation)
        return {
            "hauptknopf_kurz": tasten, "hauptknopf_lang": tasten, "weiter": tasten, "zurueck": tasten, "regler": tasten,
            "kopfhoerer": ok(k.kopfhoerer.simulation),
            "strom": ok(k.strom is None or k.strom.simulation),
            "netz": ok(k.netz is None or k.netz.simulation),
            "zeit": ok(
                (k.netz is None or k.netz.simulation) and (k.strom is None or k.strom.simulation)
                and self._systemuhr_ntp is None
            ),
            "ha": ok(k.mqtt is None),
        }

    async def _sim_regler(self, delta: int) -> None:
        """``tobibox sim regler``: wie der Drehregler über ``Bedienung`` (kein Hochdrehen über die Grenze, B14)."""
        self.bedienung.drehen_prozent(delta)

    def _bedienung_ein(self, e: ev.Ereignis) -> None:
        """Eingang der ``Bedienung``. gpiozero ruft aus eigenen Threads: dann über die Ereignisschleife."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            if self._loop is not None and not self._loop.is_closed():
                self._loop.call_soon_threadsafe(self.ereignisse.put_nowait, e)
                return
        self.ereignisse.put_nowait(e)

    async def _sim_kopfhoerer(self, steckt: bool) -> None:
        """``tobibox sim headphones``: Stecker am simulierten Schaltkontakt, ``Buchse`` meldet sofort (ohne Entprellen)."""
        assert isinstance(self.kopfhoerer_treiber, SimKopfhoerer)
        self.kopfhoerer_treiber.setze(steckt)
        await self.buchse.melde(steckt)

    def _sim_zeit(self, wall: float | None) -> bool:
        """``tobibox sim time``: Wanduhr stellen. ``SystemUhr.stelle_wall`` (Mac), im Test ``SimUhr.setze_wall``."""
        stelle = getattr(self.uhr, "stelle_wall", None)
        if stelle is not None:
            stelle(wall)
            return True
        if wall is not None and hasattr(self.uhr, "setze_wall"):
            self.uhr.setze_wall(wall)  # type: ignore[attr-defined]
            return True
        return False

    def _uebernimm_zeitquelle(self, quelle: ev.ZeitQuelle, vertrauenswuerdig: bool) -> None:
        """``ZeitquelleGeaendert`` stellt die Uhr: ``SystemUhr.setze_quelle`` (im Test ``SimUhr.setze_zeit``)."""
        for name in ("setze_quelle", "setze_zeit"):
            stelle = getattr(self.uhr, name, None)
            if stelle is not None:
                stelle(quelle, vertrauenswuerdig)
                return

    def _sim_werte_wiederherstellen(self) -> None:
        """Gemerkte Sim-Werte (``simzustand``) in die Sim-Treiber stellen, **bevor** ``Bereit`` und die erste Messung kommen.

        Nur Sim-Quellen (``SimStrom``, ``SimSsid``, simulierter Leser); echte Treiber nie. Die Messungen (``power.start``, ``net.lauf``)
        melden die Werte als erste Messung (keine Andock-Rückmeldung). Der Strom des simulierten Lesers kommt als Ereignis gleich nach ``Bereit``."""
        k = self.konfig
        sim_strom = self.power is not None and isinstance(self.power.treiber, SimStrom)
        sim_netz = self.netz is not None and isinstance(self.netz._ssid, SimSsid)
        if not (sim_strom or sim_netz or k.leser.simulation):
            return
        w = simzustand.lade(k.pfade.zustand)
        if w.leer:
            return
        if sim_strom:
            assert self.power is not None and isinstance(self.power.treiber, SimStrom)
            self.power.treiber.setze(lader=w.pisugar, akku=w.akku)
        else:
            w = w.mit(pisugar=None, akku=None)
        if sim_netz:
            assert self.netz is not None and isinstance(self.netz._ssid, SimSsid)
            self.netz._ssid.setze({"home": self.netz.konfig.heim_ssid, "hotspot": self.netz.konfig.hotspot_ssid}.get(w.netz))
        else:
            w = w.mit(netz=None)
        if k.leser.simulation:
            self._leser_strom_wieder = w.leser
        else:
            w = w.mit(leser=None)
        self._sim_werte = w
        eventlog.logge(
            "app", "INFO", "sim_zustand", "wiederhergestellt",
            daten={"pisugar": w.pisugar, "leser": w.leser, "akku": w.akku, "netz": w.netz},
        )

    def _sim_merke(self, **werte) -> None:  # type: ignore[no-untyped-def]
        self._sim_werte = self._sim_werte.mit(**werte)
        simzustand.speichere(self.konfig.pfade.zustand, self._sim_werte)

    async def _sim_strom(self, lader: bool | None, akku: int | None) -> None:
        """``tobibox sim power``: Treiber einstellen, ``power`` sofort messen lassen."""
        assert self.power is not None and isinstance(self.power.treiber, SimStrom)
        werte: dict = {}
        if lader is not None:
            werte["lader"] = lader
        if akku is not None:
            werte["akku"] = akku
        self.power.treiber.setze(**werte)
        self._sim_merke(**({"pisugar": lader} if lader is not None else {}), **({"akku": akku} if akku is not None else {}))
        await self.power.pruefe()

    async def _sim_ladeschutz(self, an: bool) -> None:
        """``tobibox sim power --ladeschutz an|aus``: das Ist des simulierten PiSugar ändern; ``power`` stellt es bei der nächsten Messung wieder her."""
        assert self.power is not None and isinstance(self.power.treiber, SimStrom)
        self.power.treiber.setze(ladeschutz=an)

    def _sim_leser_strom(self, lader: bool) -> None:
        """``tobibox sim power --source reader``: den Wert des simulierten Lesers merken."""
        self._sim_merke(leser=lader)

    async def _sim_netz(self, klasse: str) -> None:
        """``tobibox sim net``: das simulierte WLAN passend setzen, ``net`` sofort messen lassen."""
        assert self.netz is not None and isinstance(self.netz._ssid, SimSsid)
        ssid = {"home": self.netz.konfig.heim_ssid, "hotspot": self.netz.konfig.hotspot_ssid}.get(klasse)
        self.netz._ssid.setze(ssid)
        self._sim_merke(netz=klasse)
        await self.netz.pruefe()

    def _spawn(self, coro, name: str) -> asyncio.Task:
        t = asyncio.get_running_loop().create_task(coro, name=name)
        self._hintergrund.add(t)
        t.add_done_callback(self._hintergrund.discard)
        return t

    # ------------------------------------------------------------------
    # Kern
    # ------------------------------------------------------------------

    def ereignisse_ein(self, e: ev.Ereignis) -> None:
        """Eingang für ``sim`` und den HA-Ersatz (später: MQTT)."""
        self.ereignisse.put_nowait(e)

    def verarbeite(self, e: ev.Ereignis) -> tuple[ev.Befehl, ...]:
        """Ein Ereignis durch den Kern; die Befehle gehen an den Ausführer."""
        if isinstance(e, ev.ZeitquelleGeaendert):
            self._uebernimm_zeitquelle(e.quelle, e.vertrauenswuerdig)  # vor ``jetzt``: schon dieses Ereignis sieht die neue Uhr
        jetzt = self.uhr.jetzt()
        if isinstance(e, ev.BibliothekGeladen):
            laeuft = self.sync is not None and self.sync.laeuft and not self._sync_aus
            if e.sync_laeuft != laeuft:
                e = replace(e, sync_laeuft=laeuft)  # CR-3: im Augenblick des Verarbeitens, nach einem schon gesehenen ``SyncFertig``; der Kern kennt den Sync sonst nicht
        sim = self.ausgang.war_sim(e)
        self._sicher(lambda: _protokolliere_leser(e), "protokoll_leser")
        self._sicher(lambda: self.status.beobachte(e, jetzt), "status")
        if not sim and self.sim.liegt is not None:
            # Ein Tobie liegt nur in der Simulation. Der echte Leser darf parallel laufen (``mac-prototyp.md``): Er meldet
            # „nichts da“, was für den simulierten Tobie nichts heißt. Der Kern kennt die Herkunft nicht, deshalb filtert
            # die Schale: Ein echter Tobie löst den simulierten ab, sonst erreicht den Kern nichts vom Leser.
            if isinstance(e, (ev.Aufgelegt, ev.Gesperrt)):
                self.sim.liegt = None
            elif isinstance(e, (ev.LeserHallo, ev.LeserHerzschlag, ev.LeserAlarm, ev.Abgehoben)):
                eventlog.logge("app", "DEBUG", "leser", "ignoriert_sim_tobie_liegt", daten={"ereignis": type(e).__name__})
                return ()
        if isinstance(e, SyncFortschritt):
            return ()  # nur Anzeige (Statussammler); der Kern kennt das Ereignis nicht
        if isinstance(e, ev.AuswahlNeu):
            self._sicher(lambda: self._auswahl_neu(e), "auswahl_neu")  # Auswahl je Box: ``app`` entscheidet, der Kern kennt sie nicht
            return ()
        if isinstance(e, ev.LoeschenBestaetigen):
            self._sicher(lambda: self._loeschen_bestaetigen(e, jetzt), "loeschen_bestaetigen")
            return ()
        if isinstance(e, ev.NetzKlasse) and self.ha is not None:
            self.ha.netz_klasse(e.klasse)  # P4-B1: Netz zurück -> MQTT sofort neu verbinden statt die Pause abzuwarten
        self._sicher(lambda: self._melde_an_sync(e), "sync_eingabe")
        if isinstance(e, ev.Abgehoben) and self.ziele is not None:
            self._sicher(self.ziele.abgehoben, "ziel_abgehoben")  # ein wartendes Ziel (noch nicht in der Auswahl) endet
        if self.ziele is not None and (
            isinstance(e, (ev.Abgehoben, ev.Gesperrt))
            or (isinstance(e, ev.Aufgelegt) and (self.kern.session.figur is None or self.kern.session.figur.uid != e.uid))  # dieselbe Kennung: Wiedermeldung (OÜ-A1)
        ):
            self._sicher(self.ziele.tobie_weg, "ziel_tobie_weg")  # ein nur vorgemerktes offenes Ziel (Ablehnung von ``idle``) gehört dem alten Tobie
        if isinstance(e, ev.Bestaetigt):
            # Zuerst die Outbox (``core-interface.md``, Abschnitt 3 und 7). Den Kern erreicht nur eine
            # Bestätigung für einen gelernten Tobie, die die Outbox angenommen hat (offener Eintrag, passendes
            # ``zuletzt``): Das Warten im Lernmodus endet bei „abgelehnt“ (Entscheidung H, 07.11.).
            angenommen = self.ausgang.bestaetigt(e, sim=sim)
            if e.art != "gelernt" or not angenommen:
                return ()
        if isinstance(e, (ev.Aufgelegt, ev.Gesperrt)) or (isinstance(e, ev.Abgehoben) and e.vorgang):
            self._letzter_vorgang = e.vorgang
        war_unten = self.kern.teil["idle"].modus == "herunterfahren"
        self.kern, befehle = core.step(self.kern, e, jetzt)
        if war_unten and self.kern.teil["idle"].modus != "herunterfahren":
            # Das Herunterfahren hat nicht gewirkt (B1) oder war simuliert: Das Gerät läuft weiter, der Marker in ``lauf.json`` gilt wieder
            self._herunterfahren = False
            self._marker_uid = None
        # Ab hier darf keine Ausnahme die Befehle dieses Schritts verlieren: der Kern ist schon weiter (B11)
        self._sicher(self._ton_pegel_nachfuehren, "ton_pegel")
        self._sicher(self._abgelehnte_ziele_merken, "ziel_abgelehnt_merken")
        self._sicher(self._feste_ziele_nachfuehren, "feste_ziele")
        self._sicher(lambda: self._nachfuehren_stufe_4(e, befehle, jetzt), "stufe_4")
        self._sicher(lambda: self.ausgang.nach_kern(self.kern), "ausgang")
        # „Gehört“ sieht Ereignis und Befehle; bei ``Herunterfahren`` schreibt es **synchron**, bevor der Befehl ausgeführt wird
        self._sicher(lambda: self.gehoert.beobachte(e, befehle, jetzt), "gehoert")
        auszufuehren: list[ev.Befehl] = []
        for b in befehle:
            try:
                self.status.befehl(b, jetzt)
                if isinstance(b, ev.Protokoll):
                    # Protokollzeilen sofort schreiben: Sie halten die Entscheidung fest (zugeordnet, spielt) und
                    # gehören vor die Ausführung der Befehle derselben Verarbeitung (Kette von CUJ 1, Messung).
                    eventlog.logge_befehl(b, sim=sim)
            except Exception:  # noqa: BLE001
                self._ausnahme("befehl_vorbereiten", b)
            if not isinstance(b, ev.Protokoll):
                auszufuehren.append(b)
        try:
            geordnet = self._toene_vor_start(auszufuehren)
        except Exception:  # noqa: BLE001
            self._ausnahme("toene_ordnen")
            geordnet = auszufuehren
        for b in geordnet:
            self.befehle.put_nowait((b, jetzt.mono))
        self._sicher(self._marker_nachfuehren, "marker")
        return befehle

    def _folge_dauer_s(self, serie_id: str, datei: str) -> int | None:
        """Dauer der Folge in ganzen Sekunden aus der Bibliothek, ``None`` wenn ein Track unbekannt ist."""
        for s in self.bibliothek.serien:
            if s.id == serie_id:
                d = s.dauern.get(datei)
                if not d or len(d) != len(s.tracks.get(datei, (datei,))) or any(x is None for x in d):
                    return None
                gesamt = round(sum(d))  # type: ignore[arg-type]
                return gesamt if gesamt > 0 else None
        return None

    def _ausnahme(self, stelle: str, b: ev.Befehl | None = None) -> None:
        log.exception("Kern: Ausnahme bei %s", stelle)
        eventlog.logge("app", "ERROR", "nachfuehrung", "fehler", daten={"stelle": stelle, "befehl": type(b).__name__ if b else None})

    def _sicher(self, aufruf: Callable[[], object], stelle: str) -> None:
        """Eine Nachführung, die fehlschlagen darf, ohne den Schritt des Kerns zu stoppen (B11)."""
        try:
            aufruf()
        except Exception:  # noqa: BLE001
            self._ausnahme(stelle)

    def _nachfuehren_stufe_4(self, e: ev.Ereignis, befehle: Sequence[ev.Befehl], jetzt: ev.Jetzt) -> None:
        """Ring und Bedienung folgen dem Kern (derselbe Code wie im Testaufbau: ``nachfuehrung``)."""
        nachfuehrung.stufe_4(self.led, self.bedienung, self.kern, e, befehle, jetzt.mono)

    def _melde_an_sync(self, e: ev.Ereignis) -> None:
        """Netz-Klasse, Lader und Akku für die Regel des Syncs (``setze_*``); ein Netzverlust bricht einen laufenden Sync ab."""
        sy = self.sync
        if sy is None:
            return
        if isinstance(e, ev.NetzKlasse):
            sy.setze_netz(e.klasse)
            self._netz_bekannt.set()
        elif isinstance(e, ev.LaderGeaendert):
            if self.status.lader is not None:
                sy.setze_lader(self.status.lader)  # der zusammengeführte Wert beider Quellen (Ein/Aus, 10.11.); ``status`` hat ``e`` schon gesehen
        elif isinstance(e, ev.AkkuStand):
            sy.setze_akku(e.prozent)
        elif isinstance(e, ev.SyncGestartet):
            self._sync_aus = False
        elif isinstance(e, ev.SyncFertig) and (e.neu or e.geloescht or self._geholt or self.kern.session.luecke_still):
            # CR-3: im stillen Warten liest die Box nach dem Ende des Syncs immer neu: kommt nichts mehr, spielt sie dann, was da ist
            self._geholt = False
            self._spawn(self._bibliothek_neu_laden(), "tobibox-bibliothek")  # neue Folgen sind auf der Platte
        elif isinstance(e, ev.SyncAbgebrochen) and (
            e.geloescht > 0 or ((self._geholt or self._haupt_begonnen or self.kern.session.luecke_still) and e.grund not in _KEIN_LAUF)
        ):
            self._geholt = False
            self._spawn(self._bibliothek_neu_laden(), "tobibox-bibliothek")  # gelöscht oder (Ziel-Phase) geholt, dann abgebrochen (G2-7, W1-3)
        if isinstance(e, ev.SyncFertig) or (isinstance(e, ev.SyncAbgebrochen) and e.grund not in _KEIN_LAUF):
            self._haupt_begonnen = False
            self._sync_aus = True
            if isinstance(e, ev.SyncAbgebrochen) and e.grund == "auswahl_neu" and self._nachlauf == "auswahl_neu":
                self._nachlauf = None  # B9: ``_holen_abbrechen`` startet den neuen Lauf selbst, sofort
            # W1-3: Ende der Ziel-Phase oder des Laufs mit Ziel; nach ``ziel`` (oder mit vorgemerktem Ziel) startet ``ZielVermittlung`` neu und ruft ``_nach_lauf`` selbst
            if self.ziele is None or not self.ziele.lauf_ende(e):
                self._nach_lauf()

    # ------------------------------------------------------------------
    # Auswahl je Box (``auswahl-je-box.md`` 5.4, 5.5)
    # ------------------------------------------------------------------

    def _auswahl_neu(self, e: ev.AuswahlNeu) -> None:
        """Neue Auswahl-Revision: Plan gegen die Bibliothek vergleichen und bei Abweichung ``SyncStarten("auswahl_neu")`` ausgeben.
        Mehrere Revisionen kurz hintereinander werden zu einem Vergleich zusammengefasst."""
        eventlog.logge("app", "INFO", "auswahl", "neu", daten={"revision": e.revision})
        if self.ziele is not None:
            self.ziele.auswahl_neu()  # ein Ziel, das auf diese Auswahl wartet (Konfiguration vor Auswahl), beginnt jetzt mit der Ziel-Phase
        self._plane_auswahl_pruefung()
        self._plane_holen_abbruch(e.revision)

    def _plane_holen_abbruch(self, revision: int) -> None:
        """B9: Steckt der Lauf im Holen einer **anderen** Revision, beginnt die Ruhefrist (jede weitere Revision startet sie neu).
        Außerhalb des Holens (Liste, Plan, Aufräumen) passiert nichts: Der Lauf endet dann von selbst (``_revision_gilt``, ``_nachlauf``)."""
        sy = self.sync
        if sy is None or self._herunterfahren_laeuft():
            return
        t = self._holen_abbruch_aufgabe
        if t is not None and not t.done():
            t.cancel()
        h = sy.holen_revision
        if h is None or h == revision:
            return
        self._holen_abbruch_aufgabe = asyncio.get_running_loop().create_task(self._holen_abbrechen(revision), name="tobibox-holen-abbruch")
        self._hintergrund.add(self._holen_abbruch_aufgabe)
        self._holen_abbruch_aufgabe.add_done_callback(self._hintergrund.discard)

    async def _holen_abbrechen(self, revision: int) -> None:
        """B9: Nach der Ruhefrist das Holen abbrechen (``abgebrochen``/``auswahl_neu``) und sofort mit der neuen Revision neu starten,
        aber nur, wenn ein Sync gerade erlaubt ist; sonst endet der Lauf normal und ``_nachlauf`` rechnet danach neu."""
        try:
            await asyncio.sleep(AUSWAHL_ABBRUCH_RUHE_S)
            sy, a = self.sync, self.auswahl.auswahl
            if sy is None or a is None or a.revision != revision or self._herunterfahren_laeuft():
                return
            h = sy.holen_revision
            if h is None or h == revision or not sy.erlaubt():
                return
            eventlog.logge("app", "INFO", "auswahl", "holen_abbrechen", daten={"revision": revision, "holt": h})
            if not sy.holen_abbrechen("auswahl_neu"):
                return
            await sy.warte_ende()
            if not self._herunterfahren_laeuft():
                self.befehle.put_nowait((ev.SyncStarten("auswahl_neu"), self.uhr.jetzt().mono))
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            self._ausnahme("holen_abbrechen")

    def _sync_gesperrt(self) -> bool:
        """Kein Sync, aus keinem Weg: nach dem Entschluss zum Herunterfahren (F4) und solange ein Update läuft oder geprüft wird (``update.json`` ``laeuft``/``testing``)."""
        return self._herunterfahren_laeuft() or self.update.sperrt_sync

    def _herunterfahren_laeuft(self) -> bool:
        """Nach dem Entschluss zum Herunterfahren startet kein Sync mehr (B6), auch keiner, den ``app`` selbst anstößt.

        F4: Der Entschluss gilt ab dem Ausblenden (2 s) und dem Warten auf ``akku_leer``, nicht erst mit ``modus == "herunterfahren"``.
        Schlägt das Herunterfahren fehl (``HerunterfahrenFehlgeschlagen``), ist ``idle`` wieder ``aktiv`` und es startet wieder ein Sync."""
        z = self.kern.teil["idle"]
        return z.modus == "herunterfahren" or idle_modul.ausschalten_laeuft(z)

    def _plane_auswahl_pruefung(self) -> None:
        if self.sync is None or self._herunterfahren_laeuft():
            return
        t = self._auswahl_aufgabe
        if t is not None and not t.done():
            return
        self._auswahl_aufgabe = asyncio.get_running_loop().create_task(self._auswahl_pruefen(), name="tobibox-auswahl")
        self._hintergrund.add(self._auswahl_aufgabe)
        self._auswahl_aufgabe.add_done_callback(self._hintergrund.discard)

    async def _auswahl_pruefen(self) -> None:
        try:
            await asyncio.sleep(AUSWAHL_SAMMELN_S)
            while True:  # CB-6: kam während des Scans eine neuere Revision, wird mit ihr neu entschieden (diese Aufgabe läuft ja noch)
                sy, sp = self.sync, self.auswahl
                a = sp.auswahl
                if sy is None or a is None or self._herunterfahren_laeuft():
                    return
                if sy.laeuft:
                    self._nachlauf = self._nachlauf or "auswahl_neu"  # der laufende Lauf endet normal, danach wird neu gerechnet (G2-14)
                    return
                if sp.sperre == a.revision:
                    eventlog.logge("app", "INFO", "auswahl", "gesperrt", daten={"revision": a.revision})
                    return
                if not sy.erlaubt():
                    eventlog.logge("app", "INFO", "auswahl", "sync_nicht_erlaubt", daten={"revision": a.revision})
                    return  # der Takt holt es nach, sobald ein Sync erlaubt ist
                lokal = await asyncio.to_thread(scanne_lokal, self.konfig.pfade.medien)
                neu = sp.auswahl
                if neu is None or neu.revision != a.revision:
                    continue
                if sy.laeuft:  # ein Lauf (Takt, Netz neu) hat während des Scans begonnen
                    self._nachlauf = self._nachlauf or "auswahl_neu"
                    return
                if self._herunterfahren_laeuft():  # F4: während des Scans wurde das Herunterfahren beschlossen
                    return
                kopien_lokal = await asyncio.to_thread(kp.lies_kopien_lokal, self.konfig.pfade.medien, lokal)
                if not weicht_ab(a, lokal, sp.stand.get("ignoriert", ()), kopien_lokal=kopien_lokal):
                    eventlog.logge("app", "INFO", "auswahl", "keine_abweichung", daten={"revision": a.revision})
                    return
                if self._herunterfahren_laeuft():  # F4: auch der zweite Scan dauert
                    return
                self.befehle.put_nowait((ev.SyncStarten("auswahl_neu"), self.uhr.jetzt().mono))
                return
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            self._ausnahme("auswahl_pruefen")

    def _loeschen_bestaetigen(self, e: ev.LoeschenBestaetigen, jetzt: ev.Jetzt) -> None:
        """Box-Befehl ``loeschen_bestaetigen`` (``mqtt-v1.md`` 3.7): Ablaufzeit und ``zeit_ok`` wie bei den anderen Befehlen, dann gegen den
        **wartenden** Plan prüfen. Die Fehlercodes ``nichts_wartet`` und ``stand_veraltet`` stehen nur im Protokoll: HA leitet sie aus dem Status ab.

        # AW3-Annahme: Der Vertrag nennt keinen eigenen Rückkanal für diese Fehlercodes (``befehl_abgelehnt`` gilt dort nur für ``zeit_unsicher``)."""
        daten = {"befehl_id": e.befehl_id, "revision": e.revision}
        if jetzt.wall > e.gueltig_bis:
            eventlog.logge("app", "WARNING", "loeschen_bestaetigen", "abgelaufen", daten=daten)
            return
        if not jetzt.zeit_ok:
            eventlog.logge("app", "WARNING", "loeschen_bestaetigen", "abgelehnt", daten={**daten, "grund": "zeit_unsicher"})
            self.befehle.put_nowait((ev.EreignisSenden("befehl_abgelehnt", {
                "befehl": "loeschen_bestaetigen", "befehl_id": e.befehl_id, "grund": "zeit_unsicher"}), jetzt.mono))
            return
        fehler = self.auswahl.bestaetige(e.revision, e.bytes, e.anzahl)
        if fehler is not None:
            eventlog.logge("app", "WARNING", "loeschen_bestaetigen", fehler, daten=daten)
            return
        eventlog.logge("app", "INFO", "loeschen_bestaetigen", "angenommen", daten={**daten, "bytes": e.bytes, "anzahl": e.anzahl})
        if self._herunterfahren_laeuft():
            return  # die Bestätigung ist gespeichert; der nächste Lauf (Takt) setzt sie um
        if self.sync is not None and self.sync.laeuft:
            self._nachlauf = "loeschen_bestaetigt"  # der laufende Lauf endet normal, danach startet der bestätigte Lauf
            return
        self.befehle.put_nowait((ev.SyncStarten("loeschen_bestaetigt"), jetzt.mono))

    def _nach_lauf(self) -> None:
        """Ein Lauf ist zu Ende: eine Bestätigung oder neue Auswahl, die während des Laufs kam, wird jetzt behandelt."""
        n, self._nachlauf = self._nachlauf, None
        if self._herunterfahren_laeuft():
            return
        if n == "loeschen_bestaetigt":
            self.befehle.put_nowait((ev.SyncStarten("loeschen_bestaetigt"), self.uhr.jetzt().mono))
        elif n == "auswahl_neu":
            self._plane_auswahl_pruefung()

    def _ziel_fehlt_gesperrt(self, ziel: tuple[str, str | None] | None = None) -> bool:
        """``ziel_fehlt`` startet nur einen Lauf, der das Ziel holen kann (5.5, Runde 4 CB-4):

        * ohne gespeicherte Auswahl: wie bisher (nicht gesperrt);
        * ein Ziel, das **nicht in der gültigen Auswahl** steht, löst keinen Lauf aus (die Auswahl folgt gleich, 4.3);
        * ist die Revision gesperrt (ihr Lauf ist fertig oder wartet), bleibt ``ziel_fehlt`` **für dieses Ziel** gesperrt, wenn der letzte Lauf es bewusst
          weggelassen oder auf der Quelle nicht gefunden hat (``ignoriert``); im Zustand ``wartet`` für alle Ziele dieser Revision.

        Ohne Angabe des Ziels (``ziel=None``, ältere Aufrufer) gilt die grobe Regel: etwas weggelassen, nicht gefunden oder ``wartet`` sperrt alle."""
        sp = self.auswahl
        a = sp.auswahl
        if a is None:
            return False
        if ziel is not None and not _ziel_in_auswahl(a, ziel):
            return True
        if sp.sperre != a.revision:
            return False
        if sp.wartet_aktiv():
            return True
        st = sp.stand
        if ziel is None:
            return bool(st.get("weggelassen_anzahl") or st.get("nicht_gefunden_anzahl"))
        return ziel[0] in set(st.get("ignoriert", ()))

    async def _bibliothek_neu_laden(self) -> bool:
        """Medienordner neu lesen und als ``BibliothekGeladen`` in die Ereignisschleife geben (nach einem Lauf, der etwas geholt oder gelöscht hat).

        W1-3 (6.2): Eine Anforderung während eines Ladens wird **gemerkt** und danach nachgeholt (früher verworfen); das Laden läuft nie neben einem Teilladen."""
        if self._bibliothek_laedt:
            self._neu_laden_gemerkt = True  # sie liest den Stand von jetzt noch einmal, wenn dieses Laden fertig ist
            return False  # ``sync`` (``r``-Durchgang) wartet darauf nicht: das Ersetzen kommt im nächsten Lauf
        self._bibliothek_laedt = True
        try:
            while True:
                self._neu_laden_gemerkt = False
                async with self._lade_sperre:
                    await self._lade_voll()
                if not self._neu_laden_gemerkt:
                    break
        except library.LadenAbgebrochen:
            eventlog.logge("app", "INFO", "bibliothek", "abgebrochen")  # Dienst endet während des Neuladens
        finally:
            self._bibliothek_laedt = False
        return True

    def _mpd_offen_merken(self, ordner: tuple[str, ...]) -> None:
        """``bei_mpd_offen`` von ``sync`` (vor dem letzten Ereignis des Laufs): diese Ordner hat MPD nach dem Holen noch nicht ganz eingelesen."""
        self._mpd_offen.update(ordner)

    async def _mpd_ordner_einlesen(self, ordner: str) -> None:
        """MPD liest einen Ordner ein und **die Box wartet darauf** (begrenzt). Ein Fehler oder eine Zeitüberschreitung hält nichts auf: ``abspielen`` aktualisiert bei Bedarf selbst."""
        einlesen = getattr(self.player, "einlesen_ordner", None) or getattr(self.player, "aktualisiere_ordner", None)
        if einlesen is None:
            return
        try:
            await einlesen(ordner)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            eventlog.logge("app", "WARNING", "bibliothek", "mpd_update_fehler", daten={"detail": repr(e)})

    async def _mpd_offen_einlesen(self) -> None:
        """Nach dem Lesen des Datenträgers und **vor** dem Veröffentlichen (``BibliothekGeladen``): MPD liest die Ordner ein, die ein Lauf geholt hat (``bei_mpd_offen``, vor
        allem nach einem Abbruch ohne Einlesen) und den des laufenden Ziels (der neu gestartete Lauf holt schon wieder). Erst Lesen, dann ``update``: MPD hat damit mindestens
        alles gesehen, was die Bibliothek zeigt (eine Datei, die dazwischen ankommt, steht nicht in ihr; sie kommt mit ihrem Teilladen).

        Ein Ordner: ``update`` dafür; mehrere: **ein** ``update`` für alles (``""``), damit die Wartezeit (je höchstens ``UPDATE_WARTEN_S``) unter der Sperre klein bleibt.
        Läuft MPD nicht oder dauert es zu lange, lädt die Bibliothek trotzdem (``abspielen`` aktualisiert bei Bedarf selbst)."""
        ordner = set(self._mpd_offen)
        self._mpd_offen.clear()
        ziel = getattr(self.sync, "ziel", None)
        if ziel is not None and getattr(ziel, "ordner", None):
            ordner.add(ziel.ordner)
        if ordner:
            await self._mpd_ordner_einlesen(next(iter(ordner)) if len(ordner) == 1 else "")

    async def _lade_voll(self) -> None:
        """Das volle Laden (unter ``_lade_sperre``)."""
        bib = await asyncio.to_thread(
            library.lade_bibliothek, self.konfig.pfade.medien, folgen_ziele=self.auswahl.folgen_ziele(), kopien=self.auswahl.kopien_je_ordner(),
            dauern=self.dauern, abbruch=self._abbruch_laden, teilfolgen=self.teilfolgen_pfad,
        )
        await self._mpd_offen_einlesen()  # ``BibliothekGeladen`` zeigt nie Dateien, die MPD nicht kennt (nach dem Lesen, vor dem Veröffentlichen)
        self.bibliothek = bib
        self.ereignisse.put_nowait(self.bibliothek.ereignis())
        eventlog.logge("app", "INFO", "bibliothek", "neu_geladen", daten={"serien": len(self.bibliothek.serien)})

    # --- Teilladen (W1-3, 6.2) -------------------------------------------------------------------

    def _bei_phase(self, phase: str, ziel: ev.Ziel | None) -> None:
        """``bei_phase`` von ``sync``: an ``ZielVermittlung``; der Beginn des Hauptteils heißt „es kann geholt sein“ (Neuladen auch nach einem Abbruch, 6.2)."""
        if phase == "haupt":
            self._haupt_begonnen = True
        if self.ziele is not None:
            self.ziele.bei_phase(phase, ziel)

    def _datei_da(self, ziel: ev.Ziel, pfade: tuple[str, ...]) -> None:
        """``bei_datei_da`` von ``sync``: Tracks des Ziels sind fertig (auch doppelt gemeldet: das Teilladen ist wiederholbar, es zählt nichts)."""
        self._geholt = True
        if ziel.ordner:
            self._teil_offen.add(ziel.ordner)
            t = self._teil_aufgabe
            if t is None or t.done():
                self._teil_aufgabe = self._spawn(self._teil_lauf(), "tobibox-teilladen")

    def _luecke_nachlesen(self) -> None:
        """P4-B5c (Lücke ohne Netz 5): Wartet die Box still an einer Lücke (``luecke_still``) und läuft ein Sync, liest sie die Zielserie höchstens alle ``LUECKE_NACHLESEN_S`` neu.

        Der Hauptteil meldet keine Dateien (``bei_datei_da`` kommt nur aus der Ziel-Phase); ohne das Nachlesen sähe der Kern ein später gebrachtes Stück erst mit ``SyncFertig``.
        Dieselben Wege wie das Teilladen der Ziel-Phase (``_teil_offen``, ``_teil_lauf``, ``BibliothekGeladen``). Kein Lesen ohne laufenden Sync, ohne stilles Warten, ohne erlaubten
        Selbststart (stumm, Lernmodus, ``kein_selbststart``: der Kern würde ohnehin nicht starten), nicht beim Herunterfahren (CR-2) und nicht, solange ein Teilladen läuft, ansteht
        oder jünger als der Abstand ist. Der Abstand zählt ab dem **Ende** des letzten Durchgangs (CR-1): ein langer Durchgang auf dem Pi folgt nie ohne Pause auf den vorigen."""
        z = self.kern.session
        if not z.luecke_still:
            self._nachlesen_voll = False  # eine neue Lücke darf wieder nachlesen (CR-4)
            return
        if self.sync is None or not self.sync.laeuft or self._nachlesen_voll or self._herunterfahren_laeuft() or not session_modul.selbststart_erlaubt(z):
            return
        t = self._teil_aufgabe
        if self._teil_offen or (t is not None and not t.done()):
            return
        if time.monotonic() < self._teil_ende + LUECKE_NACHLESEN_S:
            return
        ziel = self._liegendes_ziel()
        if ziel is None or not ziel.ordner:
            return
        self._teil_offen.add(ziel.ordner)
        self._teil_aufgabe = self._spawn(self._teil_lauf(), "tobibox-teilladen")

    async def _teil_lauf(self) -> None:
        """Höchstens ein Teilladen je ``TEILLADEN_ABSTAND_S``, das erste nach einem Warten sofort; mit nur ``TEILLADEN_WARTEN_ABSTAND_S`` Abstand, solange die Sitzung auf Medien wartet (4.3)."""
        try:
            while self._teil_offen:
                # Start mit Polster 4.3: Wartet die Sitzung auf Medien (oder läuft die stille Frist), entfällt die Drosselung. Die Sitzung kann auch während des Wartens
                # zu warten beginnen: darum in kleinen Schritten schlafen und neu prüfen
                while True:
                    # beim Warten nur der kleine Mindestabstand (CP-1: die Last bleibt gedeckelt), sonst die Drosselung; sie gilt wieder, sobald das Warten endet
                    abstand = TEILLADEN_WARTEN_ABSTAND_S if session_modul.wartet_auf_ziel(self.kern.session) else TEILLADEN_ABSTAND_S
                    rest = self._teil_zuletzt + abstand - time.monotonic()
                    if rest <= 0:
                        break
                    await asyncio.sleep(min(rest, TEILLADEN_PRUEFEN_S))
                ordner = sorted(self._teil_offen)
                self._teil_offen.clear()
                self._teil_zuletzt = time.monotonic()
                for o in ordner:
                    try:
                        await self._teil_laden(o)
                    except asyncio.CancelledError:
                        raise
                    except Exception as e:  # noqa: BLE001 - ein Fehler in einem Ordner verliert die übrigen nicht
                        self._ausnahme("teilladen")
                        eventlog.logge("app", "ERROR", "bibliothek", "teilladen_fehler", daten={"ordner": ascii(o), "detail": repr(e)})
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - das Teilladen darf nichts anhalten
            self._ausnahme("teilladen")
            eventlog.logge("app", "ERROR", "bibliothek", "teilladen_fehler", daten={"detail": repr(e)})
        finally:
            self._teil_ende = time.monotonic()  # CR-1: auch nach Ausnahme oder Abbruch, sonst folgt der nächste Durchgang sofort

    async def _teil_laden(self, ordner: str) -> None:
        """MPD ``update`` für den Ordner (mit Warten), dann nur diesen Ordner neu lesen; ``BibliothekGeladen`` trägt die ganze Bibliothek."""
        t0 = time.monotonic()
        try:
            async with self._lade_sperre:
                bib = await asyncio.to_thread(
                    library.lade_teil, self.konfig.pfade.medien, ordner, self.bibliothek, folgen_ziele=self.auswahl.folgen_ziele(), kopien=self.auswahl.kopien_je_ordner(),
                    dauern=self.dauern, abbruch=self._abbruch_laden, teilfolgen=self.teilfolgen_pfad,
                )
                if bib is None:
                    self._nachlesen_voll = True  # CR-4: das Nachlesen dieser Lücke hört auf (sonst alle 10 s die ganze Bibliothek); ``SyncFertig`` liest ohnehin neu
                    await self._lade_voll()  # nicht sicher teilbar (doppelte Serien-ID): das volle Laden
                    return
                await self._mpd_ordner_einlesen(ordner)  # nach dem Lesen, vor dem Veröffentlichen, und warten: nie Dateien zeigen, die MPD nicht kennt
                self.bibliothek = bib
                self.ereignisse.put_nowait(bib.ereignis())
                dauer_ms = round((time.monotonic() - t0) * 1000)
                stand = await self._stueck_stand_log(ordner, bib)
                self._teil_geladen_zeile(ordner, len(bib.serien), stand, dauer_ms)
        except library.LadenAbgebrochen:
            eventlog.logge("app", "INFO", "bibliothek", "abgebrochen")

    def _teil_geladen_zeile(self, ordner: str, serien: int, stand: dict, dauer_ms: int) -> None:
        """Journal ``teil_geladen`` (CR-5): INFO nur, wenn sich ``serien`` oder der Stück-Stand der Zielfolge gegenüber der letzten Zeile dieses Ordners geändert haben, sonst DEBUG.
        Die nächste INFO-Zeile nennt Zahl (``ohne_aenderung``) und längste Dauer (``dauer_ms_max``) der übersprungenen Runden, so geht die Messung (CR-1) nicht verloren."""
        schluessel = (serien, tuple(sorted(stand.items(), key=lambda kv: kv[0])))
        letzt = self._teil_journal.get(ordner)
        if letzt is not None and letzt[0] == schluessel:
            self._teil_journal[ordner] = (schluessel, letzt[1] + 1, max(letzt[2], dauer_ms))
            eventlog.logge("app", "DEBUG", "bibliothek", "teil_geladen", daten={"ordner": ascii(ordner), "serien": serien, "dauer_ms": dauer_ms, **stand})
            return
        daten: dict = {"ordner": ascii(ordner), "serien": serien, "dauer_ms": dauer_ms, **stand}
        if letzt is not None and letzt[1]:
            daten["ohne_aenderung"] = letzt[1]
            daten["dauer_ms_max"] = letzt[2]
        self._teil_journal[ordner] = (schluessel, 0, 0)
        eventlog.logge("app", "INFO", "bibliothek", "teil_geladen", daten=daten)

    async def _stueck_stand_log(self, ordner: str, bib: library.Bibliothek) -> dict:
        """P4-B5a/b (nur Protokoll): Stück-Stand der Zielfolge des liegenden Tobies, wenn ``ordner`` sein Ziel-Ordner ist (sonst nichts). Ein Fehler hier darf das Teilladen nie stören.

        CR-7: Die Folge kommt aus dem Ziel, sonst aus ``datei`` der Sitzung, sonst aus dem gespeicherten Serien-Zeiger; ist keine bekannt, steht ``ziel_folge`` ausdrücklich als ``None`` da.
        CR-6: ``original_lokal`` und die Stück-Zahl der Kopie kommen von der Platte (``library.kopie_stand``), auch wenn das Original gilt."""
        try:
            ziel = self._liegendes_ziel()
            if ziel is None or ziel.ordner != ordner:
                return {}
            serie = bib.serie(ziel.serie_id)
            if serie is None:
                return {}
            z = self.kern.session
            folge = ziel.folge or (z.datei if z.serie_id == serie.id else None)
            if folge is None:
                zg = z.zeiger.get(pointer.schluessel("serie", serie.id, ""))
                folge = zg.datei if zg is not None else None
            if folge is None or folge not in serie.folgen:
                return {"ziel_serie": serie.id, "ziel_folge": folge}
            platte = await asyncio.to_thread(library.kopie_stand, self.konfig.pfade.medien, serie, folge)
            return {"ziel_serie": serie.id, "ziel_folge": folge, **pointer.stueck_stand(serie, folge), **platte}
        except Exception:  # noqa: BLE001 - nur Diagnose
            return {}

    async def _teil_fertig(self) -> None:
        """Vor ``ZielHolen(ende)``: auf ein laufendes oder wartendes Teilladen warten (höchstens ``TEILLADEN_WARTEN_MAX_S``)."""
        t = self._teil_aufgabe
        if t is None or t.done():
            return
        try:
            await asyncio.wait_for(asyncio.shield(t), TEILLADEN_WARTEN_MAX_S)
        except asyncio.TimeoutError:
            pass
        except asyncio.CancelledError:
            if not t.cancelled():
                raise  # der Sync-Task selbst wird abgebrochen: nie schlucken
        except Exception:  # noqa: BLE001 - nur eine Ausnahme der Lade-Aufgabe ``t``
            pass

    # --- Feste Ziele (5.4) ----------------------------------------------------------------------

    def _liegendes_ziel(self) -> ev.Ziel | None:
        """Das Ziel des liegenden Tobies (Zuordnung ``serie`` oder ``folge``) mit Ordner aus der gültigen Auswahl; ``None``, wenn keines bekannt ist."""
        z = self.kern.session
        f, konfig = z.figur, z.konfig
        if f is None or f.uid is None or f.art == "aktion" or konfig is None or self.ziele is None:
            return None
        zuo = konfig.zuordnungen.get(f.uid)
        if zuo is None or zuo.typ not in ("serie", "folge") or zuo.serie_id is None:
            return None
        return self.ziele.gueltig(ev.Ziel(zuo.serie_id, folge=zuo.folge if zuo.typ == "folge" else None))[0]

    def _abgelehnte_ziele_merken(self) -> None:
        """Hat ``idle`` in diesem Schritt eine Ziel-Anfrage selbst abgelehnt (``offline``, ``regel``, ``zu_frueh``), wird das Ziel zum offenen Ziel (W1 6.3):
        Die Anfrage erreicht ``ZielVermittlung`` sonst nie, und der nächste Lauf käme ohne Ziel-Phase."""
        idle = self.kern.teil["idle"]
        if idle.abgelehnt_nr == self._abgelehnt_nr:
            return
        self._abgelehnt_nr = idle.abgelehnt_nr
        if self.ziele is not None and idle.abgelehnt is not None:
            self.ziele.merke(idle.abgelehnt[0], idle.abgelehnt[1])

    def _feste_ziele_nachfuehren(self) -> None:
        """``sync.setze_feste_ziele`` bei jeder Änderung: offenes Ziel und Ziel des liegenden Tobies."""
        if self.sync is None or self.ziele is None:
            return
        ziele = [*self.ziele.feste_ziele(), self._liegendes_ziel()]
        stand = tuple(sorted({z.ordner for z in ziele if z is not None and z.ordner}))
        if stand != self._feste_ziele_stand:
            self._feste_ziele_stand = stand
            self.sync.setze_feste_ziele(ziele)

    def _ton_pegel_nachfuehren(self) -> None:
        """``grenze`` und ``lautstaerke`` für Töne aus dem Zustand des Kerns (``nachfuehrung.ton_pegel``)."""
        werte = nachfuehrung.ton_pegel(self.kern)
        if werte is not None:  # sonst gelten die Werte aus der Konfiguration
            self.grenze, self.lautstaerke = werte

    def _ton_pegel(self) -> tuple[int, int, int | None]:
        """Die Werte für den Pegel eines Tons, im Augenblick, in dem er an der Reihe ist (B6)."""
        return self.grenze, self.lautstaerke, self._hinweis_pegel()

    @staticmethod
    def _toene_vor_start(befehle: Sequence[ev.Befehl]) -> list[ev.Befehl]:
        """Töne einer Ausgabe vor das ``Abspielen`` stellen (Entscheidung L, Ton vor Hörspiel).

        Der Kern gibt ``Abspielen`` (Rang 5) vor ``TonSpielen`` (Rang 6) aus (``core-interface.md``, 6.4). Der Ausführer
        übergibt einen Ton nur an die Tonspur und wartet nicht; damit der Start die Töne derselben Ausgabe
        schon in der Spur findet und auf sie wartet, steht der Ton in der Warteschlange vor dem Start. Alle anderen
        Befehle behalten ihre Reihenfolge.
        """
        toene = [b for b in befehle if isinstance(b, (ev.TonSpielen, ev.StatusPruefen))]
        if not toene or not any(isinstance(b, ev.Abspielen) for b in befehle):
            return list(befehle)
        rest = [b for b in befehle if not isinstance(b, (ev.TonSpielen, ev.StatusPruefen))]
        i = next(n for n, b in enumerate(rest) if isinstance(b, ev.Abspielen))
        return rest[:i] + toene + rest[i:]

    def _marker_nachfuehren(self) -> None:
        """``lauf.json`` bei jedem Wechsel des liegenden Tobies (Entscheidung G, 06.11.)."""
        if not self._herunterfahren:
            self._marker_uid = lauf.nachfuehren(
                self.konfig.pfade.zustand, self._boot_id(), self.kern.session, self._marker_uid
            )

    async def _ereignisschleife(self) -> None:
        while True:
            e = await self.ereignisse.get()
            try:
                self.verarbeite(e)
                if isinstance(e, ev.Takt):
                    self._luecke_nachlesen()
                if (
                    isinstance(e, ev.Takt) and self.sync is not None
                    and not self._herunterfahren_laeuft()  # nach dem Entschluss zum Herunterfahren startet kein Sync mehr (B6, F4)
                ):
                    # zeitgesteuerter Sync: startet nur, wenn Intervall und Regel es erlauben; mit offenem Ziel beginnt er mit der Ziel-Phase (6.3)
                    ziel = self.ziele.ziel_fuer_lauf() if self.ziele is not None else None
                    if ziel is None and self.ziele is not None and self.ziele.offen is None and self.kern.session.luecke_still:
                        # Ein Ablehnungsgrund ohne ``merke`` (zum Beispiel ``beschaeftigt``) lässt kein offenes Ziel zurück: im stillen Warten gilt das Ziel des liegenden Tobies.
                        # Nicht bei ``ruht`` (``offen`` ist dann gesetzt): kein Platz bleibt kein Platz.
                        ziel = self._liegendes_ziel()
                    if ziel is None:
                        await self.sync.takt()
                    elif self.kern.session.luecke_still:
                        # Lücke ohne Netz 5 (GB-10): Liegt der Tobie im stillen Warten, versucht es der Takt mit Netz spätestens alle 5 min erneut (statt ``intervall_s``)
                        await self.sync.takt(intervall_s=min(self.sync.konfig.intervall_s, LUECKE_WIEDERHOLUNG_S), ziel=ziel)
                    else:
                        await self.sync.takt(ziel=ziel)
            except Exception:  # ein Fehler im Kern darf die Box nicht anhalten
                log.exception("Kern: Ausnahme bei %s", type(e).__name__)
                eventlog.logge("app", "ERROR", "kern_ausnahme", "fehler", daten={"ereignis": type(e).__name__})
            finally:
                self.ereignisse.task_done()

    async def _taktgeber(self) -> None:
        loop = asyncio.get_running_loop()
        naechster = loop.time() + TAKT_S
        while True:
            await asyncio.sleep(max(0.0, naechster - loop.time()))
            self.ereignisse.put_nowait(ev.Takt())
            with contextlib.suppress(Exception):
                self.schreibzaehler.tick(self.uhr.jetzt())  # Tageswechsel: Journalzeile mit der Tageszahl
            naechster += TAKT_S
            if naechster < loop.time():  # nach langem Stillstand nicht aufholen
                naechster = loop.time() + TAKT_S

    # ------------------------------------------------------------------
    # Befehle ausführen
    # ------------------------------------------------------------------

    def _hinweis_pegel(self) -> int | None:
        """``hinweis_pegel`` aus der Rohkonfiguration (``Konfig`` hat das Feld nicht).

        ``ton_pegel`` wird seit Entscheidung J (09.11.) nicht mehr gelesen: Töne folgen ``self.lautstaerke``.
        """
        w = self.konfig_store.roh.get("hinweis_pegel")
        return w if isinstance(w, int) and not isinstance(w, bool) and 0 <= w <= 100 else None

    async def _fuehre_aus(self, b: ev.Befehl, mono: float) -> None:
        if isinstance(b, ev.LautstaerkeSetzen):
            await self.player.lautstaerke_setzen(b.prozent, b.grenze)
        elif isinstance(b, ev.AusgangWaehlen):
            await self.player.ausgang_waehlen(b.ausgang)
        elif isinstance(b, ev.Pausieren):
            self._verwirf_start("pausieren")  # eine Pause gewinnt gegen einen noch wartenden Start
            vorgang = self._vorgang()
            eventlog.logge("app", "INFO", "pausieren", "gesendet", vorgang, daten={"grund": b.grund})
            t0 = time.monotonic()
            await self.player.pausieren(b)
            eventlog.logge("app", "INFO", "pausieren_fertig", "ok", vorgang, daten={"dauer_ms": _ms(t0)})
        elif isinstance(b, ev.Abspielen):
            await self._abspielen(b)
        elif isinstance(b, ev.ZeigerSpeichern):
            self._zeiger_uebergeben(b, mono)  # S3-B4: nicht abwarten, ``Abspielen`` folgt sofort
        elif isinstance(b, ev.TonSpielen):
            self.toene.spiele(b.ton)
        elif isinstance(b, ev.Protokoll):
            eventlog.logge_befehl(b)  # normalerweise schon in ``verarbeite`` geschrieben
        elif isinstance(b, ev.LeserPing):
            self.leser.ping()
        elif isinstance(b, ev.Herunterfahren):
            self._herunterfahren = True
            # S3-B4: Was an Zeigern noch aussteht, muss auf der Platte sein, bevor ``poweroff`` kommt (mit Frist)
            # Das Leeren läuft parallel zum Warten auf den Ton und zum Beenden des Syncs (B-1): ``poweroff`` verzögert sich nicht um die Schreibzeit.
            zeiger_leeren = asyncio.get_running_loop().create_task(
                self._zeiger_leeren("zeiger_vor_herunterfahren", ZEIGER_VOR_HERUNTERFAHREN_S), name="tobibox-zeiger-leeren"
            )
            if self.sync is not None and self.sync.laeuft:  # F1, Netz und doppelter Boden: ``idle`` hat ``SyncAbbrechen`` meist schon gegeben (erster Grund gewinnt)
                self._spawn(self.sync.abbrechen("herunterfahren"), "tobibox-sync-abbrechen")
            await asyncio.to_thread(lauf.loesche, self.konfig.pfade.zustand)
            eventlog.logge("app", "INFO", "herunterfahren", "angefordert", daten={"grund": b.grund})
            await self._warte_ton_ende()  # ``akku_leer`` soll noch zu hören sein (B12)
            await zeiger_leeren  # fängt selbst Zeitüberschreitung und Fehler ab
            if self.power is not None:
                # Pi: pisugar/systemctl poweroff. Schlägt es fehl (oder ist es simuliert), sendet ``power`` ``HerunterfahrenFehlgeschlagen``
                await self.power.fuehre_aus(b)
            else:  # kein ``[strom]``: nichts, was herunterfährt (Mac)
                self.ereignisse.put_nowait(ev.HerunterfahrenFehlgeschlagen("", simuliert=True))
        elif isinstance(b, ev.AkkuAnzeigen):
            pass  # setzt ``led`` um (``nachfuehrung.stufe_4``), kein Ausführer
        elif isinstance(b, ev.ZustandMelden):
            pass  # der Statussammler hat sie in ``verarbeite`` schon gesehen
        elif isinstance(b, ev.Melden):
            await self._melde(b)
        elif isinstance(b, ev.EreignisSenden):
            eventlog.logge("app", "INFO", "ereignis_senden", b.art, daten=dict(b.daten))
            if self.ha is not None:
                self.ha.fuehre_aus(b)  # ``tobibox/<box>/event``
        elif isinstance(b, ev.StatusPruefen):
            self._status_pruefen(b)
        elif isinstance(b, ev.SyncStarten):
            await self._sync_starten(b)
        elif isinstance(b, ev.SyncAbbrechen):
            if self.sync is not None:  # ``abbrechen`` wartet auf rsync: nicht im Ausführer, sonst steht die Wiedergabe
                self._spawn(self.sync.abbrechen(b.grund), "tobibox-sync-abbrechen")
        elif isinstance(b, ev.UpdateStarten):
            # Auslösen (Design 5.2): die Bedingungen von ``idle`` sind erfüllt; Platz, Downgrade, schon fehlgeschlagen und Form prüft ``update``. Eigene Aufgabe:
            # das ``sudo`` darf den Ausführer (Pause, Zeiger, Töne) nicht aufhalten.
            self._spawn(self._update_starten(b, mono), "tobibox-update-starten")
        else:
            eventlog.logge("app", "DEBUG", "befehl_nicht_umgesetzt", "ignoriert", daten={"befehl": type(b).__name__})

    async def _update_starten(self, b: ev.UpdateStarten, mono: float) -> None:
        """``UpdateStarten`` ausführen. Eine Ablehnung geht als ``befehl_abgelehnt`` mit ``detail`` an HA, ein gescheiterter Start als ``fehler`` (``update_fehlgeschlagen``)."""
        try:
            detail = await self.update.ausloesen(b)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - nie eine ungefangene Ausnahme aus dem Auslösen
            eventlog.logge("app", "ERROR", "befehl_fehler", "fehler", daten={"befehl": "UpdateStarten", "detail": repr(e)[:200]})
            detail = update_modul.TEXT_START
        if detail is None:
            return
        if detail == update_modul.TEXT_START:
            await self._fuehre_aus(ev.EreignisSenden("fehler", {"baustein": "update", "code": "update_fehlgeschlagen", "text": detail}), mono)
        else:
            await self._fuehre_aus(
                ev.EreignisSenden("befehl_abgelehnt", {"befehl": "update", "befehl_id": b.befehl_id, "grund": "bedingung", "detail": detail}), mono
            )

    def _update_melde_fehler(self, baustein: str, code: str, text: str) -> bool:
        """Ergebnis des Updates an HA (``fehler``). ``False``, solange die Meldung nicht hinausging (kein MQTT): ``update`` versucht es später noch einmal."""
        if self.ha is None:
            return True  # kein ``[mqtt]``: es gibt niemanden, dem etwas zu melden wäre
        if not getattr(self.ha, "verbunden", True):
            return False  # CU1-9: nicht alle 5 s ein WARNING ``event nicht_gesendet``; der nächste Takt versucht es noch einmal
        return self.ha.sende_event("fehler", {"baustein": baustein, "code": code, "text": text})

    async def _loeschreste_raeumen(self) -> None:
        """A-5: Beim Dienststart die ``.loeschen-*`` im Medienordner entfernen (ein hartes Ende mitten im ``rmtree``), höchstens ``LOESCHRESTE_WARTEN_S``."""
        try:
            await asyncio.wait_for(asyncio.to_thread(sync_modul.raeume_loeschreste, self.konfig.pfade.medien), LOESCHRESTE_WARTEN_S)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - nur Aufräumen
            eventlog.logge("app", "WARNING", "start", "loeschreste_fehler", daten={"detail": repr(e)[:100]})

    async def _warte_ton_ende(self) -> None:
        """Vor dem Herunterfahren den laufenden Ton (``akku_leer``) ausspielen lassen, höchstens ``TON_VOR_HERUNTERFAHREN_S``."""
        warte = getattr(self.toene, "warte_leer", None)
        if warte is None or not self._toene_laufen():
            return
        try:
            await asyncio.wait_for(warte(), TON_VOR_HERUNTERFAHREN_S)
        except (asyncio.TimeoutError, Exception) as e:  # noqa: BLE001 - das Herunterfahren hat Vorrang
            eventlog.logge("app", "WARNING", "herunterfahren", "ton_wartet_nicht", daten={"detail": repr(e)[:100]})

    async def _start_sync_nach_netz(self, b: ev.SyncStarten) -> None:
        """Start-Sync am Lader, bevor die erste Netz-Klasse da ist (B7): auf sie warten, mit Frist, dann starten."""
        assert self.sync is not None
        try:
            await asyncio.wait_for(self._netz_bekannt.wait(), NETZ_KLASSE_WARTEN_S)
        except asyncio.TimeoutError:
            eventlog.logge("app", "WARNING", "sync", "netz_klasse_fehlt", daten={"frist_s": NETZ_KLASSE_WARTEN_S})
        if self._herunterfahren_laeuft():  # F4: während des Wartens (bis 30 s) wurde das Herunterfahren beschlossen
            self._sync_start_verworfen(b)
            return
        try:
            await self._lauf_starten(b.grund)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            eventlog.logge("app", "ERROR", "befehl_fehler", "fehler", daten={"befehl": "SyncStarten", "detail": repr(e)})
            self.ereignisse.put_nowait(ev.SyncAbgebrochen("rsync_fehler"))

    async def _lauf_starten(self, grund: str) -> bool:
        """Ein Lauf für jeden Auslöser außer ``ziel_fehlt`` mit Ziel: ``sync`` bekommt das offene Ziel mit (6.3)."""
        assert self.sync is not None
        if self._herunterfahren_laeuft():  # F4: auch ein Aufruf, der schon vor dem Beschluss unterwegs war
            eventlog.logge("app", "INFO", "sync", "start_verworfen", daten={"grund": grund, "weil": "herunterfahren"})
            return False
        if self.update.sperrt_sync:  # Box-Update: auch ein Aufruf, der vor ``laeuft`` unterwegs war (Warten auf die Netz-Klasse)
            eventlog.logge("app", "INFO", "sync", "start_verworfen", daten={"grund": grund, "weil": "update"})
            self.ereignisse.put_nowait(ev.SyncAbgebrochen("update"))
            return False
        ziel = self.ziele.ziel_fuer_lauf() if self.ziele is not None else None
        if ziel is None:
            return await self.sync.start(grund)
        return await self.sync.start(grund, ziel)

    def _sync_start_verworfen(self, b: ev.SyncStarten, weil: str = "herunterfahren") -> None:
        """F4: Ein ``SyncStarten`` nach dem Entschluss zum Herunterfahren: protokollieren und so beantworten, dass nichts wartet
        (``ZielHolen(ende, beschaeftigt)`` für ein Ziel, sonst ``SyncAbgebrochen("regel")`` wie bei einer verneinenden Regel)."""
        eventlog.logge("app", "INFO", "sync", "start_verworfen", daten={"grund": b.grund, "weil": weil})
        if b.ziel is not None:
            if self.ziele is not None:
                self.ziele.merke(b.ziel, "beschaeftigt")  # Lücke ohne Netz 5: das Ziel bleibt offen, damit die Wiederholung im stillen Warten greift
            self.ereignisse.put_nowait(ev.ZielHolen(b.ziel.serie_id, b.ziel.folge, "ende", "beschaeftigt"))
        else:
            # Herunterfahren: wie eine verneinende Regel. Update (``laeuft``/``testing``): der eigene Grund ``update`` (``core-interface.md`` 3.6, Punkt 17)
            self.ereignisse.put_nowait(ev.SyncAbgebrochen("update" if weil == "update" else "regel"))

    async def _sync_starten(self, b: ev.SyncStarten) -> None:
        if self.sync is not None and self._herunterfahren_laeuft():
            self._sync_start_verworfen(b)
            return
        if self.sync is not None and self.update.sperrt_sync:
            self._sync_start_verworfen(b, "update")
            return
        if self.sync is not None:
            if b.grund == "ziel_fehlt" and b.ziel is not None and self.ziele is not None:
                await self.ziele.anfrage(b)  # 6.1: ``laeuft`` / ``vorgemerkt`` / ``ende``, Abbruch für ein anderes Ziel, offenes Ziel
                return
            if b.grund == "ziel_fehlt" and self._ziel_fehlt_gesperrt(self.kern.teil["idle"].bedarf_ziel):
                eventlog.logge("app", "INFO", "sync", "ziel_fehlt_gesperrt")
                # ``idle`` wartet auf eine Antwort (``sync_offen``): ein eigener Grund, den der Statussammler nicht als Ergebnis zählt.
                # CB-5: Läuft schon ein Lauf (``app`` hat ihn selbst gestartet), beantwortet dessen ``SyncGestartet`` die Frage; ein ``SyncAbgebrochen``
                # würde ``idle`` sonst „kein Sync läuft“ glauben machen.
                if not self.sync.laeuft:
                    self.ereignisse.put_nowait(ev.SyncAbgebrochen("nichts_zu_holen"))
                return
            if b.grund == "start_lader" and self.netz is not None and not self.sync.netz_bekannt:
                # Die Netz-Klasse wird noch gemessen (``nmcli``, NAS): nicht mit ``regel`` abbrechen, sondern kurz warten.
                # Eigene Aufgabe, damit der Ausführer (Pause, Zeiger) nicht wartet.
                self._spawn(self._start_sync_nach_netz(b), "tobibox-sync-start")
                return
            await self._lauf_starten(b.grund)  # die Regel (Heim / Hotspot und Akku) prüft ``sync``; sonst ``SyncAbgebrochen("regel")``
            return
        # ohne ``[sync]`` gibt es nichts zu holen; die Antwort verhindert, dass ein Sync „offen“ bleibt (``idle``)
        eventlog.logge("app", "INFO", "sync", "nicht_eingerichtet", daten={"grund": b.grund})
        # ein eigener Grund, damit ``idle`` den Start-Sync am Lader nicht ständig wiederholt (nur ``netz_weg`` und ``regel``)
        self.ereignisse.put_nowait(ev.SyncAbgebrochen("nicht_eingerichtet"))
        if b.ziel is not None:
            self.ereignisse.put_nowait(ev.ZielHolen(b.ziel.serie_id, b.ziel.folge, "ende", "nicht_eingerichtet"))

    # ------------------------------------------------------------------
    # Wiedergabestart und Töne (Entscheidung L, 09.11.)
    # ------------------------------------------------------------------

    def _toene_laufen(self) -> bool:
        """Läuft oder wartet ein Ton? (Attrappen ohne Tonspur gelten als still.)"""
        return bool(getattr(self.toene, "beschaeftigt", False))

    async def _abspielen_jetzt(self, b: ev.Abspielen) -> None:
        eventlog.logge(
            "app", "INFO", "abspielen", "gesendet", b.vorgang,
            daten={"serie": b.serie_id, "folge": b.datei, "track": b.track, "position_s": b.position_s},
        )
        t0 = time.monotonic()
        await self.player.abspielen(b)
        eventlog.logge("app", "INFO", "abspielen_fertig", "ok", b.vorgang, daten={"dauer_ms": _ms(t0)})

    async def _abspielen(self, b: ev.Abspielen) -> None:
        """Start jetzt, wenn kein Ton läuft; sonst erst nach dem Ende der Töne (Ton vor Hörspiel)."""
        self._verwirf_start("neuer_start")
        if not self._toene_laufen():
            await self._abspielen_jetzt(b)  # normales Auflegen ohne Ton: kein Umweg, kein Verzug
            return
        start = _Start(b)
        start.task = asyncio.get_running_loop().create_task(self._start_nach_toenen(start), name="tobibox-start")
        self._start = start
        eventlog.logge("app", "INFO", "abspielen", "wartet_auf_toene", b.vorgang, daten={"gen": b.gen})

    def _start_gueltig(self, b: ev.Abspielen) -> str | None:
        """``None`` wenn der Start noch gilt, sonst der Grund. ``gen`` allein reicht nicht: Abheben erhöht sie nicht."""
        s = self.kern.session
        if s.gen != b.gen:
            return "gen_veraltet"
        if s.modus not in ("spielt", "unbekannt"):
            return "nicht_mehr_spielt"
        return None

    async def _start_nach_toenen(self, start: _Start) -> None:
        b = start.befehl
        try:
            await self.toene.warte_leer()  # type: ignore[attr-defined]
            # Ab hier kein ``await`` bis zum Aufruf des Players: nichts kann dazwischenkommen.
            grund = self._start_gueltig(b)
            if grund is not None:
                eventlog.logge("app", "INFO", "abspielen", "verworfen", b.vorgang, daten={"grund": grund, "gen": b.gen})
                return
            start.wartet = False
            await self._abspielen_jetzt(b)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # darf die Box nicht anhalten
            eventlog.logge("app", "ERROR", "befehl_fehler", "fehler", daten={"befehl": "Abspielen", "detail": repr(e)})
        finally:
            if self._start is start:
                self._start = None

    def _verwirf_start(self, grund: str) -> None:
        """Einen noch wartenden Start verwerfen. Ein Start, der schon läuft, bleibt (der Player ordnet ihn vor)."""
        s = self._start
        if s is None or not s.wartet or s.task is None:
            return
        s.task.cancel()
        self._start = None
        eventlog.logge("app", "INFO", "abspielen", "verworfen", s.befehl.vorgang, daten={"grund": grund, "gen": s.befehl.gen})

    async def _ton_vor(self) -> None:
        """Anfang einer Tonfolge: spielt MPD gerade, kurz anhalten (kein Zeiger, kein Status)."""
        await self.player.ton_pause_beginn()

    async def _ton_nach(self) -> None:
        """Ende einer Tonfolge: an derselben Stelle fortsetzen, außer ein neuer Start wartet schon."""
        # Beides wird erst unter der Sperre des Players befragt, kurz vor dem Fortsetzen (B8): kommt ein neuer Start
        # oder ein weiterer Ton in diesem Augenblick, blitzt das alte Hörspiel nicht noch einmal auf.
        await self.player.ton_pause_ende(
            fortsetzen=lambda: not (self._start is not None and self._start.wartet),
            halten=lambda: bool(getattr(self.toene, "folge_wartet", False)),
        )
        if not getattr(self.toene, "folge_wartet", False):
            self.ereignisse.put_nowait(ev.TonFolgeEnde())  # ``idle`` wartet nach ``akku_leer`` darauf (Entscheidung Z, 11.11.)

    async def _melde(self, b: ev.Melden) -> None:
        """Unbekannten oder gelernten Tobie in ``unknown.json`` eintragen (``outbox``)."""
        # Stufe 2: ``sim`` spielt HA; Stufe 3a: Veröffentlichung per MQTT
        await self.ausgang.melde_async(b, self.uhr.jetzt())

    def pruefbericht(self, jetzt: ev.Jetzt) -> selftest.Pruefbericht:
        """Die vier Prüfpunkte der Status-Karte (12.3). Netz, Leser und Speicher kennt der Dienst, nicht ``selftest``."""
        return selftest.pruefe(
            self.konfig.pfade.medien,
            leser=self.status.leser(jetzt.mono),
            netz=self.status.netz,
            ha_verbunden=self.status.ha_verbunden,
            datei_verloren=len(store.verlorene_dateien) > self._verloren_basis,
            bibliothek=self.bibliothek,
            teilfolgen=self.teilfolgen_pfad,
        )

    # ------------------------------------------------------------------
    # Update-Prüfung (Design 5.6; eigener Weg, nicht die Status-Karte)
    # ------------------------------------------------------------------

    def _update_pruefung_starten(self) -> None:
        """Nach ``READY`` und nur im Zustand ``testing``: still prüfen, ``pruefung.json`` schreiben, ``SelbsttestErgebnis`` geben."""
        u = self.update.aktuell
        if u is None or u.zustand != "testing":
            return
        if not u.pruef_id:
            eventlog.logge("selftest", "ERROR", "update_pruefung", "ohne_pruef_id", daten={"ziel": u.ziel})
            return
        self._update_pruefung_aufgabe = asyncio.create_task(self._update_pruefen(u.pruef_id, u.ziel, u.ziel_commit), name="tobibox-update-pruefung")
        self._aufgaben.append(self._update_pruefung_aufgabe)

    def _pruefe_leser(self) -> bool | None:
        """Hart: ``HELLO`` mit passendem Protokoll, **wenn ein Leser angesteckt ist**; sonst ``None`` (nicht geprüft)."""
        if self.konfig.leser.simulation or not self.leser.angesteckt():
            return None
        return self.status.leser(self.uhr.jetzt().mono) == "ok"

    async def _update_pruefen(self, pruef_id: str, ziel: str | None = None, ziel_commit: str | None = None) -> None:
        eventlog.logge("selftest", "INFO", "update_pruefung", "beginnt", daten={"pruef_id": pruef_id, "version": __version__})
        zustand = self.konfig.pfade.zustand
        toene = self.konfig.toene.ordner or STANDARD_TOENE
        # CU1-6: eine alte ``pruefung.json`` (auch mit derselben ``pruef_id``, nach einem Neustart des Dienstes in ``testing``) gilt nicht für diesen Lauf
        await asyncio.to_thread(update_modul.loesche_pruefung, Path(zustand) / update_modul.ANFRAGE_ORDNER_NAME)
        hart = {
            "stand": lambda: updatepruefung.pruefe_stand(__version__, __commit__, ziel, ziel_commit),  # CU1-2
            "mpd": self.player.ausgabe_pruefen,
            "leser": self._pruefe_leser,
            "zustandsdateien": lambda: asyncio.to_thread(updatepruefung.pruefe_zustandsdateien, zustand),
            "toene": lambda: asyncio.to_thread(updatepruefung.pruefe_toene, toene),
        }
        weich = {
            "mqtt": lambda: self.status.ha_verbunden,
            "netz": lambda: self.status.netz in ("home", "hotspot"),
            "werkzeuge": lambda: updatepruefung.pruefe_werkzeuge(self.update.opt_ordner / "bin"),
        }
        erg = await updatepruefung.pruefe(hart, weich)
        try:
            await asyncio.to_thread(
                update_modul.schreibe_pruefung, Path(zustand) / update_modul.ANFRAGE_ORDNER_NAME, pruef_id=pruef_id, bestanden=erg.bestanden,
                grund=erg.grund, hart=erg.hart, weich=erg.weich, version=__version__,
            )
        except OSError as e:  # ohne die Datei fällt die Prüfung für den Wächter in die Frist: das ist der sichere Weg (Rückfall)
            eventlog.logge("selftest", "ERROR", "update_pruefung", "datei_fehler", daten={"detail": repr(e)[:200]})
        eventlog.logge(
            "selftest", "INFO" if erg.bestanden else "WARNING", "update_pruefung", "bestanden" if erg.bestanden else "durchgefallen",
            daten={"pruef_id": pruef_id, "grund": erg.grund, **{f"hart_{k}": v for k, v in erg.hart.items()}, **{f"weich_{k}": v for k, v in erg.weich.items()}},
        )
        self.ereignisse.put_nowait(ev.SelbsttestErgebnis(erg.bestanden, erg.grund))

    def _status_pruefen(self, b: ev.StatusPruefen) -> None:
        """Status-Admin-Karte (CUJ 11): je Prüfpunkt ein Ton, nacheinander."""
        bericht = self.pruefbericht(self.uhr.jetzt())
        eventlog.logge(
            "selftest", "INFO" if bericht.alles_ok else "WARNING", "status_geprueft",
            "ok" if bericht.alles_ok else "fehler", b.vorgang,
            daten={p.name: ("ok" if p.ok else f"FEHLER {p.detail}") for p in bericht.punkte},
        )
        self.toene.spiele_folge(bericht.toene)

    def status_auskunft(self) -> dict:
        """Antwort auf ``sim`` ``status`` (für ``tobibox status``): Status-JSON, Prüfpunkte, offene Meldungen."""
        jetzt = self.uhr.jetzt()
        frei = selftest.messe(self.konfig.pfade.medien, self.bibliothek).frei_mb
        return {
            "status": self.status.als_dict(jetzt, self.bibliothek.serien, frei),
            "pruefpunkte": self.pruefbericht(jetzt).als_dict(),
            "offen": [dataclasses.asdict(e) for e in self.outbox.offen()],
            "verbindungen": self.verbindungen(),
        }

    def verbindungen(self) -> dict:
        """Was ``tobibox status`` zusätzlich zeigt (AP 3.7): HA-Verbindung, Netz, Akku, Sync samt Zwischenstand."""
        st = self.status
        return {
            "ha": {"eingerichtet": self.ha is not None, "verbunden": st.ha_verbunden},
            "netz": {"eingerichtet": self.netz is not None, "klasse": st.netz},
            "strom": {"eingerichtet": self.power is not None, "akku_prozent": st.akku, "lader": st.lader},
            "sync": {"eingerichtet": self.sync is not None, **st.sync, "fortschritt": st.sync_fortschritt},
        }

    def anzeige_auskunft(self) -> dict:
        """Antwort auf ``sim`` ``anzeige`` (Oberfläche, AP 4.9): leicht genug für eine Abfrage alle 300 ms.

        ``status`` wie ``status_auskunft`` (ohne freien Speicher und Prüfpunkte) und ``anzeige`` mit Lautstärke,
        Grenzen, Position, Kopfhörer, dem liegenden Tobie und dem Ring (``ring``: ``ring_dict`` von ``led`` plus ``farben``).
        """
        jetzt = self.uhr.jetzt()
        k = self.kern
        z = k.session
        figur = None if z.figur is None else {"uid": z.figur.uid, "vorgang": z.figur.vorgang, "art": z.figur.art}
        zeile = k.gemeldet
        return {
            "status": self.status.als_dict(jetzt, self.bibliothek.serien, None),
            "offen": [dataclasses.asdict(e) for e in self.outbox.offen()],
            "anzeige": {
                "lautstaerke": k.wirksam_gemeldet if k.wirksam_gemeldet is not None else self.lautstaerke,
                "wunsch": k.wunsch,
                "grenze": wirksame_grenze(k.grenzen),
                "grenzen": dict(k.grenzen),
                "serie_id": z.serie_id,
                "folge": z.datei,
                "track": z.track,
                "position_s": round(z.position_s, 1),
                "kopfhoerer": z.kopfhoerer_steckt,
                "stumm": z.stumm,
                "ruhe": zeile.ruhe if zeile is not None else "normal",
                "gute_nacht": zeile.gute_nacht if zeile is not None else "aus",
                "strom": zeile.strom if zeile is not None else "aktiv",
                # Strom am Eingang je Quelle (die Seite schreibt jeden Haken aus seiner Quelle; ``status.lader`` ist der zusammengeführte Wert)
                "strom_quellen": {"pisugar": self.status.strom_quellen.pisugar, "leser": self.status.strom_quellen.leser},
                "figur": figur,
                "sync_fortschritt": self.status.sync_fortschritt,
                "ring": self.ring_anzeige(),
            },
        }

    # ------------------------------------------------------------------
    # LED-Ring (AP 4.8)
    # ------------------------------------------------------------------

    def _led_ausblenden(self) -> None:
        """Stand des Ausblendens von „Gute Nacht“ aus dem Zustand von ``bedtime`` an ``led`` (Glimmen wird schwächer)."""
        nachfuehrung.led_ausblenden(self.led, self.kern)

    def ring_anzeige(self) -> dict:
        """Das Bild des Rings jetzt: ``led.ring_dict`` und dieselben Farben als ``farben`` (Format der Oberfläche)."""
        self._led_ausblenden()
        d = self.led.ring_dict(self.uhr.jetzt().mono)
        d["farben"] = d["leds"]
        return d

    def _zeige_ring(self) -> None:
        """Ein Schritt: Ring rechnen; bei Wechsel des Zustands ins Protokoll, bei geänderter Zeile ins Terminal."""
        self._led_ausblenden()
        r = self.led.ring(self.uhr.jetzt().mono)
        self.ring_ausgabe.zeige(r)
        if r.zustand != self._ring_zustand:
            self._ring_zustand = r.zustand
            eventlog.logge("led", "INFO", "ring", r.zustand, daten={"helligkeit": round(r.helligkeit, 1)})
        if self._ring_ausgabe is not None:
            text = _ring_zeile(r)
            if text != self._ring_text:
                self._ring_text = text
                self._ring_ausgabe(text)
                self._ring_zeile_offen = True

    async def _led_lauf(self) -> None:
        while True:
            try:
                self._zeige_ring()
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 - die Anzeige darf die Box nie anhalten
                eventlog.logge("led", "ERROR", "ring", "fehler", daten={"detail": repr(e)})
            await asyncio.sleep(LED_TAKT_S)

    def _vorgang(self) -> str | None:
        """Vorgangs-ID des letzten Auflegens oder Abhebens (für Zeilen von Befehlen ohne eigene ID)."""
        return self._letzter_vorgang

    def _zeiger_schreiber_sicher(self) -> None:
        """Der Schreiber läuft, solange etwas in der Schlange liegt; ist er gestorben (oder abgebrochen), startet er neu."""
        if self._zeiger_schlange.qsize() > 0 and (self._zeiger_schreiber is None or self._zeiger_schreiber.done()):
            self._zeiger_schreiber = self._spawn(self._zeiger_schreiben(), "tobibox-zeiger-schreiber")
            self._zeiger_schreiber.add_done_callback(self._zeiger_schreiber_ende)

    def _zeiger_schreiber_ende(self, t: asyncio.Task) -> None:
        if not t.cancelled() and t.exception() is not None:  # sonst erst beim Prozessende „never retrieved“
            with contextlib.suppress(Exception):
                eventlog.logge("app", "ERROR", "zeiger_schreiber", "gestorben", daten={"detail": repr(t.exception())[:200]})

    def _zeiger_uebergeben(self, b: ev.ZeigerSpeichern, mono: float) -> None:
        """``ZeigerSpeichern`` an den einen Schreiber geben (S3-B4); er startet beim ersten Zeiger und nach einem Ausfall neu."""
        self._zeiger_offen += 1
        self._zeiger_schlange.put_nowait((b, mono))
        self._zeiger_schreiber_sicher()

    async def _zeiger_schreiben(self) -> None:
        """Der Schreiber: ein Zeiger nach dem anderen, in Übergabe-Reihenfolge, im Thread (``resume.speichern`` schreibt atomar mit ``fsync``)."""
        while True:
            b, mono = await self._zeiger_schlange.get()
            try:
                if await asyncio.to_thread(self.resume.speichern, b, mono):
                    self.schreibzaehler.zaehle(self.uhr.jetzt())
            except Exception as e:  # noqa: BLE001 - wie vorher im Ausführer: loggen, der Schreiber macht weiter
                with contextlib.suppress(Exception):  # auch ein Fehler beim Loggen beendet den Schreiber nicht
                    eventlog.logge("app", "ERROR", "befehl_fehler", "fehler", daten={"befehl": type(b).__name__, "detail": repr(e)})
            finally:
                self._zeiger_offen -= 1
                self._zeiger_schlange.task_done()

    async def _leere_zeiger(self) -> None:
        """Wartet, bis alle übergebenen Zeiger geschrieben sind (der Aufrufer setzt die Frist). Startet einen toten Schreiber neu."""
        self._zeiger_schreiber_sicher()
        await self._zeiger_schlange.join()

    async def _zeiger_leeren(self, schritt: str, frist_s: float) -> None:
        """``_leere_zeiger`` mit Frist (von ``_warte`` auf die Gesamtfrist gekappt); bei Zeitüberschreitung steht die Zahl der offenen Zeiger im Journal."""
        offen = self._zeiger_offen
        if offen == 0:
            return
        try:
            await self._warte(self._leere_zeiger(), schritt, frist_s)
        finally:
            if self._zeiger_offen > 0:
                eventlog.logge("app", "WARNING", "beende", "zeiger_offen", daten={"schritt": schritt, "offen": self._zeiger_offen})

    async def _ausfuehrer(self) -> None:
        while True:
            b, mono = await self.befehle.get()
            try:
                await self._fuehre_aus(b, mono)
            except Exception as e:  # Ausführung darf die Schlange nicht anhalten
                eventlog.logge("app", "ERROR", "befehl_fehler", "fehler", daten={"befehl": type(b).__name__, "detail": repr(e)})
            finally:
                self.befehle.task_done()

    # ------------------------------------------------------------------
    # Lebenslauf
    # ------------------------------------------------------------------

    def anhalten(self) -> None:
        self._abbruch_laden.set()  # ein laufendes Laden der Bibliothek (Thread) endet je Ordner und Track
        self._stopp.set()

    async def starte(self) -> None:
        """Daten laden, Kern starten, Leser und Player starten, ``READY=1`` melden."""
        try:
            await self._starte()
        except (asyncio.CancelledError, library.LadenAbgebrochen):
            if self._stopp.is_set():  # Beenden während des Starts (B14): kein Fehler
                eventlog.logge("app", "INFO", "start", "abgebrochen")
            else:
                eventlog.logge("app", "ERROR", "start", "fehler")
            await self._raeume_auf()
            raise
        except BaseException:
            eventlog.logge("app", "ERROR", "start", "fehler")
            await self._raeume_auf()
            raise

    async def _starte(self) -> None:
        eventlog.logge("app", "INFO", "start", "ok", daten={"version": __version__, "commit": __commit__})
        raeume_auf(self.konfig.pfade.zustand)  # Reste halber Schreibvorgänge: nur hier, nie zur Laufzeit
        self._spawn(self._loeschreste_raeumen(), "tobibox-loeschreste")  # A-5: ``.loeschen-*`` eines harten Endes, im Thread und mit Frist
        await asyncio.to_thread(self.auswahl.laden)  # ``var/auswahl.json``: auch ohne Netz (5.1); vor der Bibliothek (B4: Folgen-Ziele)
        self.bibliothek = await asyncio.to_thread(
            library.lade_bibliothek, self.konfig.pfade.medien, folgen_ziele=self.auswahl.folgen_ziele(), kopien=self.auswahl.kopien_je_ordner(),
            dauern=self.dauern, abbruch=self._abbruch_laden, teilfolgen=self.teilfolgen_pfad,
        )
        self.outbox.laden()  # offene Meldungen (unknown.json) bleiben über den Neustart
        self.gehoert.laden(self.uhr.jetzt())  # gehoert.json: eine offene Sitzung (Absturz, Strom weg) wird zur Zeile ``abbruch``
        if self.outbox.offen():
            eventlog.logge("app", "INFO", "start", "offene_meldungen", daten={"anzahl": len(self.outbox.offen())})
        self._aufgaben = [
            asyncio.create_task(self._ausfuehrer(), name="tobibox-ausfuehrer"),
            asyncio.create_task(self._ereignisschleife(), name="tobibox-ereignisse"),
        ]
        self.player.start()
        # Reihenfolge wie im Vertrag (3.3): Einstellungen zuerst (daraus entsteht
        # die erste Lautstärke), Leser-Ereignisse erst nach ``Bereit``.
        # Marker mit gleicher Kennung des Starts: Neustart ohne Ausschalten (Entscheidung G, 06.11.)
        neustart_uid = lauf.lese_neustart_uid(self.konfig.pfade.zustand, self._boot_id())
        self._marker_uid = neustart_uid
        if neustart_uid is not None:
            eventlog.logge("app", "INFO", "start", "dienst_neustart", daten={"uid": neustart_uid})
        for e in (
            replace(self.konfig.geraete_einstellungen(), neustart_uid=neustart_uid),
            *self.update.anfangszustand(),  # ``update.json`` nach den Geräte-Einstellungen (der Marker ``lauf.json`` braucht ``neustart_uid`` zuerst), vor ``Bereit``: in ``testing`` spielt nichts, auch kein Tobie, der gleich nach ``Bereit`` aufgelegt wird
            self.konfig_store.laden(),
            self.bibliothek.ereignis(),
            self.resume.laden(),
        ):
            self.ereignisse.put_nowait(e)
        # Erst wenn MPD verbunden ist (und damit die Lautstärke gilt), kommt ``Bereit``;
        # ohne MPD startet die Box trotzdem (Wiedergabe meldet dann PlayerFehler).
        if not await self.player.warte_verbunden(VERBINDEN_WARTEN_S):
            eventlog.logge("app", "WARNING", "start", "mpd_nicht_verbunden", daten={"timeout_s": VERBINDEN_WARTEN_S})
        self._loop = asyncio.get_running_loop()
        # Kopfhörer: erste Messung nach ``GeraeteEinstellungen`` (sie stehen vorn in der Schlange), vor ``Bereit``
        await self.buchse.start()
        self._bereit_gesendet = True  # kein ``await`` bis zu ``Bereit``: ab hier können Tobies spielen, ein Beenden muss ``beende`` durchlaufen
        self.ereignisse.put_nowait(ev.Bereit(fruehton=self._fruehton_auswerten(), strom_warten=self._strom_misst_selbst()))
        if self._leser_strom_wieder is not None:
            # wiederhergestellter Strom des simulierten Lesers: erste Messung dieser Quelle (``idle``: keine Andock-Rückmeldung)
            self.ereignisse.put_nowait(ev.LaderGeaendert(self._leser_strom_wieder, "leser"))
        await self._leere_ereignisse()
        if not self.konfig.leser.simulation:
            self.leser.start()
        try:
            await self.sim.start()
        except OSError as e:  # ein Hilfs-Treiber darf die Box nicht verhindern
            eventlog.logge(
                "app", "ERROR", "sim_start", "fehler",
                meldung="sim.sock konnte nicht geöffnet werden; die Box läuft ohne Simulations-Treiber weiter",
                daten={"pfad": str(self.sim.pfad), "detail": str(e) or repr(e)},
            )
        self._aufgaben.append(asyncio.create_task(self._taktgeber(), name="tobibox-takt"))
        await self._starte_stufe_3a()
        self._starte_stufe_4()
        self.bereit.set()
        if self._melde_bereit:
            notify.bereit()
        eventlog.logge("app", "INFO", "bereit", "ok")
        self._aufgaben.append(asyncio.create_task(self.update.lauf(), name="tobibox-update"))
        self._update_pruefung_starten()

    def _strom_misst_selbst(self) -> bool:
        """HW8: Kommt gleich nach ``Bereit`` von selbst eine erste Strom-Messung? Nur mit einem echten Treiber (PiSugar). ``SimStrom`` (Mac, Tests)
        liefert erst, wenn ``sim`` einen Wert setzt; dort gilt „unbekannt“ sofort als „ohne Strom“ (kein Warten). Mit einem **wiederhergestellten**
        Strom-Wert (``simzustand``) kommt die erste Messung dagegen gleich (``power.start``, Leser-Ereignis nach ``Bereit``): dann wartet der Kern wie am Pi."""
        if self.power is not None and not isinstance(self.power.treiber, SimStrom):
            return True
        if self._leser_strom_wieder is not None:
            return True
        return self.power is not None and self._sim_werte.pisugar is not None

    def _fruehton_auswerten(self) -> bool:
        """Die Marke des Frühtons **bei ``Bereit``** lesen (V1, Ein/Aus, 10.11.) und die Gegenmarke setzen.

        Gibt es noch keine Marke, legt ``app`` ``uebernommen`` an: Ein später startender Frühdienst darf dann nicht mehr spielen
        (nie zwei Töne). War eine Marke da, spielt der Kern keinen ``start`` (``Bereit.fruehton``). Bei einem Dienst-Neustart ohne Ausschalten
        (gleiche Boot-Kennung wie in ``lauf.json``) wird die Marke ignoriert."""
        neustart = lauf.gleicher_start(self.konfig.pfade.zustand, self._boot_id())
        wort = fruehton.uebernimm_marke(self._marken, neustart=neustart)
        eventlog.logge("app", "INFO", "fruehton", wort or ("neustart" if neustart else "keiner_da"))
        if wort == fruehton.START:
            self._fruehton_wort = wort
            self._fruehton_bis = time.monotonic() + FRUEHTON_WARTEN_S
        elif wort is not None:
            fruehton.loesche_marke(self._marken)  # ``keiner`` oder ``fertig``: erledigt
        return wort is not None

    async def _warte_fruehton(self) -> None:
        """Vor jedem Ton des Kerns: Läuft der Frühton noch (Marke ``start``), warten bis ``fertig``, höchstens ``FRUEHTON_WARTEN_S`` ab ``Bereit``."""
        if self._fruehton_wort != fruehton.START:
            return
        while time.monotonic() < self._fruehton_bis and fruehton.lese_marke(self._marken) == fruehton.START:
            await asyncio.sleep(FRUEHTON_PRUEFEN_S)
        if fruehton.lese_marke(self._marken) == fruehton.START:
            eventlog.logge("app", "WARNING", "fruehton", "frist_um", daten={"frist_s": FRUEHTON_WARTEN_S})
        self._fruehton_wort = None
        fruehton.loesche_marke(self._marken)

    async def _starte_stufe_3a(self) -> None:
        """HA, Netz und Strom starten, nachdem ``Bereit`` verarbeitet ist (ihre Ereignisse treffen einen bereiten Kern)."""
        if self.ha is not None:
            await self.ha.start()  # verbindet im Hintergrund; ohne Broker läuft die Box offline weiter
        if self.netz is not None:
            self._aufgaben.append(asyncio.create_task(self.netz.lauf(), name="tobibox-netz"))
        if self._systemuhr_ntp is not None:
            self._aufgaben.append(asyncio.create_task(self._systemuhr_lauf(), name="tobibox-systemuhr"))
        if self.power is not None:
            self._aufgaben.append(asyncio.create_task(self._strom_lauf(), name="tobibox-strom"))
            if self.power.taste_pisugar:  # B2: Hauptknopf über den Tastenstrom des PiSugar (Weg B)
                self._aufgaben.append(asyncio.create_task(self.power.taste_lauf(), name="tobibox-taste"))

    def _starte_stufe_4(self) -> None:
        """Ring, Kopfhörer-Messung und (am Pi) Tasten starten."""
        self._aufgaben.append(asyncio.create_task(self._led_lauf(), name="tobibox-led"))
        self._aufgaben.append(asyncio.create_task(self.buchse.lauf(), name="tobibox-kopfhoerer"))
        k = self.konfig
        if not k.tasten.simulation and k.tasten.pin_haupt is None and (self.power is None or not self.power.taste_pisugar):
            eventlog.logge(
                "app", "WARNING", "hauptknopf", "ohne_quelle",
                meldung="Der Hauptknopf hat keine Quelle: [tasten] pin_haupt fehlt und [strom] taste_pisugar ist aus "
                        "(Pause, Weiter und Abschalten per Hauptknopf gehen nicht; docs/betrieb/pisugar-wecker.md).",
            )
        if self.gpio_tasten is not None:
            try:
                self.gpio_tasten.start()
            except Exception as e:  # noqa: BLE001 - ohne Tasten läuft die Box weiter (kein gpiozero, Pin belegt)
                eventlog.logge("app", "ERROR", "tasten_start", "fehler", daten={"detail": repr(e)})
            else:
                eventlog.logge("app", "INFO", "tasten", "gpio")

    async def _systemuhr_lauf(self) -> None:
        """Pi ohne ``[netz]`` und ``[strom]`` (B15): NTP-Synchronisierung prüfen; ein Wechsel stellt die Zeitquelle."""
        assert self._systemuhr_ntp is not None and self.zeitquelle is not None
        while True:
            try:
                z = self.zeitquelle.ntp(await self._systemuhr_ntp.synchron())
                if z is not None:
                    self.ereignisse.put_nowait(z)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                eventlog.logge("app", "ERROR", "systemuhr", "fehler", daten={"detail": repr(e)})
            await asyncio.sleep(SYSTEMUHR_PRUEFEN_S)

    async def _strom_lauf(self) -> None:
        """RTC lesen und erste Messung (``Power.start``), dann dauernd messen (``Power.lauf``)."""
        assert self.power is not None
        try:
            await self.power.start()
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - ein Fehler beim Start darf die Messung nicht verhindern
            eventlog.logge("app", "ERROR", "strom_start", "fehler", daten={"detail": repr(e)})
        await self.power.lauf()

    async def _leere_ereignisse(self) -> None:
        await self.ereignisse.join()

    async def _warte(self, aufruf, name: str, timeout_s: float = ENDE_WARTEN_S, fest: bool = False) -> None:
        """Einen Schritt des Beendens mit Zeitgrenze; Fehler stoppen die übrigen Schritte nicht.

        F3: Nach ``beende`` gilt zusätzlich die Gesamtfrist: ein Schritt bekommt höchstens den Rest (mindestens ``ENDE_MIN_SCHRITT_S``)."""
        if self._ende_bis is not None and not fest:  # ``fest``: das Speichern am Ende, die Gesamtfrist kürzt es nicht (A-1)
            timeout_s = min(timeout_s, max(ENDE_MIN_SCHRITT_S, self._ende_bis - asyncio.get_running_loop().time()))
        try:
            await asyncio.wait_for(aufruf, timeout_s)
        except asyncio.CancelledError:
            raise
        except asyncio.TimeoutError:
            eventlog.logge("app", "WARNING", "beende", "zeitueberschreitung", daten={"schritt": name})
        except Exception as e:
            eventlog.logge("app", "ERROR", "beende", "fehler", daten={"schritt": name, "detail": repr(e)})

    async def _raeume_auf(self) -> None:
        """Alles stoppen, jeder Schritt unabhängig: Aufgaben, Player, Töne, Leser."""
        self._abbruch_laden.set()  # auch ein Neuladen der Bibliothek (Thread) endet, ohne ``var/dauern.json`` zu schreiben
        if self._start is not None and self._start.task is not None:
            self._start.task.cancel()
            self._aufgaben.append(self._start.task)
            self._start = None
        alle = [*self._aufgaben, *self._hintergrund]
        for t in alle:
            t.cancel()
        if alle:  # F2: eine Aufgabe, die das Abbrechen nicht annimmt, hält das Beenden nicht auf
            rest = AUFGABEN_ENDE_WARTEN_S
            if self._ende_bis is not None:
                rest = min(rest, max(ENDE_MIN_SCHRITT_S, self._ende_bis - asyncio.get_running_loop().time()))
            fertig, offen = await asyncio.wait(alle, timeout=rest)
            for t in fertig:
                if not t.cancelled():
                    with contextlib.suppress(Exception):
                        t.exception()
            if offen:
                eventlog.logge("app", "WARNING", "beende", "zeitueberschreitung", daten={"schritt": "aufgaben", "offen": len(offen)})
        # CR-R6: Das dunkle Bild gleich nach dem Ende der LED-Aufgabe, **vor** den Schritten, die bis zu ihrer Frist dauern oder hängen können (sonst bleibt das letzte
        # Bild stehen, bis ``TimeoutStopSec`` greift). Zweimal schließen ist harmlos.
        self.ring_ausgabe.schliesse()
        if self.sync is not None:
            await self._warte(self.sync.beenden(), "sync", ABBRUCH_SYNC_WARTEN_S)  # rsync-Kindprozess beenden
        await self._warte(self.player.pausiere_hart(), "pause_hart")
        await self._warte(self.player.stop(), "player")
        await self._warte(self.toene.stop(), "toene")
        await self._warte(self.sim.stop(), "sim")
        await self._warte(self.leser.stop(), "leser")
        if self.gpio_tasten is not None:
            with contextlib.suppress(Exception):
                self.gpio_tasten.stop()
        schliesse = getattr(self.kopfhoerer_treiber, "schliesse", None)
        if schliesse is not None:
            with contextlib.suppress(Exception):
                schliesse()
        if self._ring_zeile_offen and self._ring_ausgabe is not None:
            self._ring_ausgabe("")  # Zeile beenden
            self._ring_zeile_offen = False
        await self._warte(self.outbox.warte_gespeichert(), "outbox")
        await self._warte(self.gehoert.warte_gespeichert(), "gehoert")
        if self.ha is not None:
            await self._warte(self.ha.stop(), "ha")  # zuerst ``offline`` veröffentlichen, dann trennen

    async def beende(self) -> None:
        """Sauber beenden: Leser zu, laufende Wiedergabe pausieren und Zeiger sichern.

        Danach geht immer ein harter Pause-Befehl direkt an MPD (auch ohne Serie).
        Die systemd-Unit hat dafür weder ``ExecStop`` noch ``ExecStopPost``: Stürzt der Dienst ab oder erreicht er diesen Weg nicht,
        pausiert niemand MPD; ``TimeoutStopSec`` (mit Reserve über ``ENDE_GESAMT_S``) setzt der Einheit die Grenze.
        Die Gesamtfrist ``ENDE_GESAMT_S`` gilt für die Schritte zusammen (F3); das Speichern von „Gehört“ und Outbox hat feste Fristen (A-1).
        """
        notify.stoppt()
        self._ende_bis = asyncio.get_running_loop().time() + ENDE_GESAMT_S
        try:
            await self._warte(self.leser.stop(), "leser")
            await self._warte(self.sim.stop(), "sim")
            for t in self._aufgaben:
                if t.get_name() == "tobibox-takt":
                    t.cancel()
            if self.kern.session.modus in ("spielt", "unbekannt"):
                # Dienst-Ende, nicht Herunterfahren des Geräts
                self.ereignisse.put_nowait(ev.DienstEndet())
                await self._warte(self._leere_ereignisse(), "ereignisse")
            await self._warte(self.befehle.join(), "befehle")
            # Ereignisse aus den letzten Befehlen (frische Position) noch verarbeiten,
            # danach die daraus entstandenen Befehle (Zeiger speichern).
            await self._warte(self._leere_ereignisse(), "ereignisse_nach")
            await self._warte(self.befehle.join(), "befehle_nach")
            await self._zeiger_leeren("zeiger", ZEIGER_ENDE_WARTEN_S)  # S3-B4: Zeiger aus den letzten Befehlen, innerhalb ``ENDE_GESAMT_S``
            with contextlib.suppress(Exception):
                self.schreibzaehler.abschluss(self.uhr.jetzt())  # B-055: Tageszahl der Zeiger-Schreibungen ins Journal
            # auch ohne laufende Wiedergabe; ``fsync`` im Thread und mit Frist (F5), die Ereignisschleife steht nie darauf. Im Normalfall ist es vor ``poweroff`` fertig.
            # Der Zustand wird auf der Schleife gerechnet und als Abzug im Thread geschrieben (A-2): kein gemeinsamer Zugriff.
            await self._warte(self.gehoert.dienst_ende_async(self.uhr.jetzt()), "gehoert_dienst_ende", GEHOERT_ENDE_WARTEN_S, fest=True)
            await self._warte(self.outbox.warte_gespeichert(), "outbox", OUTBOX_ENDE_WARTEN_S, fest=True)
            self._dienst_ende_marker()
        finally:
            await self._raeume_auf()
            eventlog.logge("app", "INFO", "ende", "ok")

    def _dienst_ende_marker(self) -> None:
        if not self._herunterfahren:
            lauf.dienst_ende(self.konfig.pfade.zustand, self._boot_id(), self.kern.session)

    async def laufe(self) -> None:
        """Starten, auf SIGTERM/SIGINT warten, sauber beenden."""
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            with contextlib.suppress(NotImplementedError, RuntimeError):
                loop.add_signal_handler(sig, self.anhalten)
        # B14: SIGTERM/SIGINT gelten auch während des Starts (sonst wartet der Dienst, bis die Bibliothek gelesen ist, und systemd tötet ihn)
        start = asyncio.ensure_future(self.starte())
        stopp = asyncio.ensure_future(self._stopp.wait())
        try:
            await asyncio.wait({start, stopp}, return_when=asyncio.FIRST_COMPLETED)
        except BaseException:  # ``laufe`` selbst wird abgebrochen: ``starte`` nicht verwaist lassen
            start.cancel()
            raise
        finally:
            stopp.cancel()
        if not start.done():
            if not self._bereit_gesendet:
                start.cancel()  # vor ``Bereit``: ``starte`` räumt auf und protokolliert ``start``/``abgebrochen``
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await start
                return
            await start  # nach ``Bereit`` (kurz vor dem Ende des Starts): zu Ende starten, dann wie sonst beenden
        try:
            start.result()
        except (asyncio.CancelledError, library.LadenAbgebrochen):
            return  # Beenden während des Starts, ``starte`` hat schon aufgeräumt
        await self._stopp.wait()
        with contextlib.suppress(asyncio.TimeoutError):
            await self.beende()


def baue_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tobiboxd", description="Box-Dienst der Tobi Box")
    p.add_argument("--version", action="version", version=f"tobiboxd {__version__}")
    p.add_argument("--config", help=f"tobibox.toml (sonst ${ENV_KONFIG} oder ./{STANDARD_KONFIG})")
    return p


def _hart_beenden(code: int = 0) -> None:
    """Letzter Ausweg beim Prozessende (F2): Protokoll leeren, dann ohne Warten auf Threads aus dem Prozess."""
    with contextlib.suppress(Exception):
        logging.shutdown()
    for strom in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            strom.flush()
    os._exit(code)


def lauf_mit_frist(
    coro, thread_warten_s: float = THREAD_ENDE_WARTEN_S, hart_beenden: Callable[[int], None] = _hart_beenden,
) -> None:
    """``asyncio.run`` mit Frist für das Prozessende (F2).

    Unter Python 3.11 wartet ``asyncio.run`` ohne Zeitgrenze auf jeden ``asyncio.to_thread``-Thread (``rmtree`` eines Originals, ``fsync`` im Stau), und der
    Interpreter wartet beim Beenden noch einmal auf die Arbeiter des Executors. Hier hat der Executor eigene Namen; nach dem Lauf wartet ``lauf_mit_frist``
    höchstens ``thread_warten_s`` auf sie und ruft sonst ``hart_beenden``. Dateien bleiben ganz: alle Zustandsdateien werden atomar geschrieben
    (``schreibe_atomar``), ein abgebrochenes ``rmtree`` hinterlässt nur ``.loeschen-*``, das der nächste Dienststart (A-5) oder Sync aufräumt."""
    schleife = asyncio.new_event_loop()
    asyncio.set_event_loop(schleife)
    executor = concurrent.futures.ThreadPoolExecutor(thread_name_prefix=THREAD_PRAEFIX)
    schleife.set_default_executor(executor)
    fehler = True
    try:
        schleife.run_until_complete(coro)
        fehler = False
    finally:
        try:
            offen = [t for t in asyncio.all_tasks(schleife) if not t.done()]
            for t in offen:
                t.cancel()
            if offen:
                schleife.run_until_complete(asyncio.wait(offen, timeout=SCHLEIFE_AUFGABEN_WARTEN_S))
                for t in offen:  # Ausnahmen abholen (wie ``asyncio.run``), sonst „exception was never retrieved“
                    if t.done() and not t.cancelled():
                        with contextlib.suppress(BaseException):
                            t.exception()
            schleife.run_until_complete(schleife.shutdown_asyncgens())
        except Exception:  # noqa: BLE001 - das Prozessende darf daran nicht scheitern
            log.exception("Prozessende: Aufräumen der Schleife")
        executor.shutdown(wait=False)
        asyncio.set_event_loop(None)
        schleife.close()
        # A-3: auch nach einer Ausnahme (Exit-Code bleibt ungleich 0), sonst wartet der Interpreter wieder ohne Grenze auf die Arbeiter
        ende = time.monotonic() + thread_warten_s
        haengt = []
        for t in threading.enumerate():
            if t.name.startswith(THREAD_PRAEFIX) and t is not threading.current_thread():
                t.join(max(0.0, ende - time.monotonic()))
                if t.is_alive():
                    haengt.append(t.name)
        if haengt:
            eventlog.logge("app", "WARNING", "ende", "threads_haengen", daten={"anzahl": len(haengt), "warten_s": thread_warten_s})
            hart_beenden(1 if fehler else 0)


def main(argv: Sequence[str] | None = None) -> int:
    args = baue_parser().parse_args(argv)
    pfad = Path(args.config or os.environ.get(ENV_KONFIG) or STANDARD_KONFIG)
    try:
        konfig = konfig_modul.lade(pfad)
    except konfig_modul.KonfigFehler as e:
        print(f"tobiboxd: {e}", file=sys.stderr)
        return 2
    if konfig.sync is not None:
        try:
            sync_modul.pruefe_rsync(konfig.sync.rsync or "rsync")
        except sync_modul.RsyncUngeeignet as e:
            print(f"tobiboxd: {e}", file=sys.stderr)
            return 2
    p = konfig.protokoll
    eventlog.einrichten(ziel=p.ziel, datei=p.datei, ebene=p.ebene, max_bytes=p.max_bytes, anzahl=p.anzahl)
    konfig.pfade.zustand.mkdir(parents=True, exist_ok=True)
    lauf_mit_frist(App(konfig).laufe())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
