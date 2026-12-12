"""Strom-Schnittstelle (``core-interface.md`` 3.5, 3.6 und 4; Design „Netz, Sync, Strom“).

``Power`` ist die Fassade für den Dienst. Dahinter steht ein Treiber:

* ``SimStrom`` (Mac und Test): Akku und Lader werden vorgegeben (``tobibox sim power --charger on --battery 40``;
  ``sim`` ruft ``SimStrom.setze`` und danach ``Power.pruefe``). „Herunterfahren“ wird nur protokolliert.
* ``PiSugarStrom`` (Pi): spricht mit ``pisugar-server`` (TCP, Text: ``get battery`` -> ``battery: 79.2``).

Ladeschutz (02.12., Design ``akku-ladeschutz.md`` 4.1 bis 4.6): ``Power`` hält den Ladeschutz des PiSugar nach dem Soll aus ``ladeschutz.py``
(Ist lesen, bei Abweichung ``set_battery_input_protect`` senden, Rückzug 10 s, 30 s, 2 min, dann alle 10 min), gibt jede Messung an
``ladeschutz.messung`` und behandelt Warnung und Tiefstand bei aktiver Notregel wie ohne Strom.

``power`` sendet ``AkkuStand``, ``LaderGeaendert``, ``AkkuTiefstand``, ``Hauptknopf`` (Taste des PiSugar, als Tastenereignis)
und ``ZeitquelleGeaendert`` (RTC beim Start gelesen). Es führt den Befehl ``Herunterfahren`` aus. Die Regel für den Sync
im Hotspot (Lader oder Akku über 50 %) steht in ``syncregel`` (eine Quelle für ``power`` und ``sync``); ``sync_erlaubt``
wird hier nur wieder angeboten.
"""

from __future__ import annotations

import asyncio
import inspect
import math
import re
import time
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime, timezone
from typing import Any, Literal, Protocol

from . import events as ev
from . import uhrregel
from .config import StromKonfig
from .eventlog import logge
from .ladeschutz import Ladeschutz
from .net import NTP_MARKE, Zeitquelle
from .syncregel import HOTSPOT_AKKU_MIN_PROZENT, sync_erlaubt  # noqa: F401  (die eine Regel, hier nur wieder angeboten)

#: Der Tiefstand gilt wieder als „nicht erreicht“, wenn der Akku um so viel über der Grenze liegt (kein Flattern).
TIEFSTAND_ABSTAND_PROZENT = 3
RTC_FRUEHESTENS = uhrregel.RTC_FRUEHESTENS  # die eine Regel, auch für den Frühdienst (``uhrregel.py``)
PISUGAR_FRIST_S = 3.0
#: So lange darf ``systemctl poweroff`` (oder das eingestellte Kommando) höchstens brauchen, bevor es als Fehler gilt (B1).
ABSCHALT_FRIST_S = 60.0
#: Nach einem fehlgeschlagenen Herunterfahren meldet ``power`` einen fortbestehenden Tiefstand frühestens nach so vielen Sekunden
#: wieder (B1: ein Tiefstand darf nicht „verbraucht“ sein; kein Dauerfeuer).
TIEFSTAND_WIEDERHOLEN_S = 60.0
#: Rückzug beim Setzen des Ladeschutzes, wenn das Ist danach falsch bleibt (``core-interface.md`` 11, Design 4.3): erneut nach 10 s,
#: 30 s, 2 min, danach alle 10 min (der letzte Wert wiederholt sich).
LADESCHUTZ_RUECKZUG_S: tuple[float, ...] = (10.0, 30.0, 120.0, 600.0)
LADESCHUTZ_PASST_MESSUNGEN = 3  # mindestens so viele Messungen in Folge muss das Ist zum Soll passen, bevor der Rückzug zurückgesetzt wird
#: ... und zwar über mindestens so viele Sekunden (3 Messungen im 10-s-Takt = 20 s). Bei kürzerem Takt zählt die Zeit, nicht die Zahl (B-216, 11.12.).
LADESCHUTZ_PASST_S = 20.0
#: Strom-Messung am PiSugar alle 2 s (B-216, 11.12.; vorher 10 s): die Anzeige am Ring folgt dem An- und Abstecken schneller.
INTERVALL_VORGABE_S = 2.0

#: HW5 (Entscheidung 11.11., ``docs/egm/hardware-pruefung/resolve.md``): Diese PiSugar-Einstellungen fallen nach einem Reset auf den Werkswert zurück,
#: deshalb prüft ``Power`` sie bei jedem Start und setzt sie bei Abweichung. Anti-Mistouch aus (ein kurzer Druck schaltet ein), Einschalten bei Strom
#: an (Plan 3.18 R8; ``[strom] auto_power_on`` ändert das). ``button_enable`` gehört nicht dazu (CR-R2): es schaltet nur die leere Shell-Zeile der Taste,
#: die Tastenereignisse kommen immer. Achtung (CR-R3): ``get`` liest die Konfigurationsdatei des Servers, nicht den Chip; ``set`` speichert zuerst dort.
#: Mit ``auto_power_on`` lehnt der Server ``rtc_alarm_set`` ab (CR-R4).
PISUGAR_SOLL: dict[str, bool] = {"anti_mistouch": False, "auto_power_on": True}
EINSTELLUNG_VERSUCHE_MAX = 10  # mindestens so viele Versuche, je Messung einmal, Start eingeschlossen; ``pisugar-server`` lauscht beim Dienststart vielleicht noch nicht
EINSTELLUNG_FENSTER_S = 100.0  # ... und über mindestens so viele Sekunden (10 Versuche im 10-s-Takt); bei kürzerem Takt mehr Versuche (B-216, 11.12.)
#: B-217: Weicht die RTC um mehr als so viele Sekunden von der (NTP-)Systemzeit ab, stellt die Box sie (``rtc_pi2rtc``).
RTC_ABWEICHUNG_MAX_S = 5.0
#: R11-3: So viele Lesefehler der RTC (je Messdurchgang einer) gelten als Störung; danach gibt B-217 für diesen Start auf.
RTC_LESE_VERSUCHE_MAX = 3
#: Eine Störung beim Messen kommt höchstens so oft ins Protokoll (bei 2 s Takt sonst 30 Zeilen je Minute); die erste immer.
MESSFEHLER_LOG_ABSTAND_S = 60.0


# --------------------------------------------------------------------------
# Treiber
# --------------------------------------------------------------------------


class StromTreiber(Protocol):
    """Was ``Power`` vom Gerät braucht. Alle Werte ``None``, wenn unbekannt."""

    async def akku(self) -> int | None: ...
    async def lader(self) -> bool | None: ...
    async def rtc(self) -> datetime | None: ...
    async def herunterfahren(self, grund: str) -> None:
        """Wirft eine Ausnahme (``OSError``/``HerunterfahrenFehler``), wenn das Herunterfahren nicht gewirkt hat."""
        ...


class HerunterfahrenFehler(OSError):
    """Das Abschalt-Kommando fehlt, endete mit einem Fehler oder brauchte zu lange."""


class SimStrom:
    """Mac und Test. Standard: Lader und Akku unbekannt, bis ``setze`` sie vorgibt."""

    simuliert = True  # „Herunterfahren“ wird nur protokolliert

    def __init__(self, akku: int | None = None, lader: bool | None = None, rtc: datetime | None = None) -> None:
        self._akku, self._lader, self._rtc = akku, lader, rtc
        self.heruntergefahren: list[str] = []  # die Gründe, mit denen „Herunterfahren“ verlangt wurde
        # Ladeschutz (02.12.): der PiSugar startet mit „aus“ (Design 2); ``None`` = unbekannt
        self._ladeschutz: bool | None = False
        self.ladeschutz_gesetzt: list[bool] = []  # die Werte, die ``power`` gesetzt hat (Tests)
        self.ladeschutz_fehler = False  # Test: der „Server“ antwortet nicht
        # HW5: Werkszustand des PiSugar; ``None`` = Antwort nicht lesbar
        self.einstellungen: dict[str, bool | None] = {"anti_mistouch": True, "auto_power_on": False}
        self.einstellungen_gesetzt: list[tuple[str, bool]] = []
        self.einstellung_fehler = False  # Test: der „Server“ antwortet nicht
        self.einstellung_ohne_wirkung = False  # Test: „done“, aber der Wert bleibt
        self.setzen_speichert_dann_fehler = False  # Test: wie „I2C not connected“: Wert gespeichert, Antwort ein Fehler
        self.einstellung_versuche = 0  # gezählte Lesezugriffe

    def setze(  # type: ignore[assignment]
        self, *, akku: int | None = ..., lader: bool | None = ..., rtc: datetime | None = ..., ladeschutz: bool | None = ...
    ) -> None:
        """Nur die angegebenen Werte ändern (``None`` heißt „unbekannt“). ``ladeschutz`` ist das Ist des Schutzes von außen (``sim power --ladeschutz``)."""
        if ladeschutz is not ...:
            self._ladeschutz = ladeschutz
        if akku is not ...:
            self._akku = akku
        if lader is not ...:
            self._lader = lader
        if rtc is not ...:
            self._rtc = rtc

    async def akku(self) -> int | None:
        return self._akku

    async def lader(self) -> bool | None:
        return self._lader

    async def rtc(self) -> datetime | None:
        return self._rtc

    async def ladeschutz_lesen(self) -> bool | None:
        if self.ladeschutz_fehler:
            raise PiSugarFehler("pisugar-server nicht erreichbar (Simulation)")
        return self._ladeschutz

    async def ladeschutz_setzen(self, an: bool) -> None:
        if self.ladeschutz_fehler:
            raise PiSugarFehler("pisugar-server nicht erreichbar (Simulation)")
        self.ladeschutz_gesetzt.append(an)
        self._ladeschutz = an

    async def einstellung_lesen(self, name: str) -> bool | None:
        self.einstellung_versuche += 1
        if self.einstellung_fehler:
            raise PiSugarFehler("pisugar-server nicht erreichbar (Simulation)")
        return self.einstellungen[name]

    async def einstellung_setzen(self, name: str, wert: bool) -> None:
        if self.einstellung_fehler:
            raise PiSugarFehler("pisugar-server nicht erreichbar (Simulation)")
        self.einstellungen_gesetzt.append((name, wert))
        if not self.einstellung_ohne_wirkung:
            self.einstellungen[name] = wert
        if self.setzen_speichert_dann_fehler:
            raise PiSugarFehler("I2C not connected (Simulation)")

    async def herunterfahren(self, grund: str) -> None:
        self.heruntergefahren.append(grund)
        logge("power", "INFO", "herunterfahren", "simuliert", sim=True, daten={"grund": grund})


class PiSugarFehler(OSError):
    """``pisugar-server`` ist nicht erreichbar oder antwortet unverständlich."""


_ANTWORT = re.compile(r"^([a-z_0-9]+):\s*(.*)$")


def parse_antwort(zeile: str, name: str) -> str:
    """``battery: 79.2`` -> ``79.2`` (prüft den Namen). Wirft ``PiSugarFehler``."""
    m = _ANTWORT.match(zeile.strip())
    if m is None or m.group(1) != name:
        raise PiSugarFehler(f"unerwartete Antwort auf 'get {name}': {zeile.strip()[:80]!r}")
    return m.group(2).strip()


def parse_wert(text: str) -> bool | None:
    """Wert einer Einstellungsantwort: das letzte Wort (``true`` oder ``single true``, CR-R1); ``None``, wenn nicht lesbar."""
    worte = text.split()
    return {"true": True, "1": True, "false": False, "0": False}.get(worte[-1].lower()) if worte else None


def parse_rtc(text: str) -> datetime | None:
    """``2026-11-05T09:30:00.000+01:00`` -> ``datetime`` mit Zeitzone; ``None``, wenn nicht lesbar."""
    try:
        t = datetime.fromisoformat(text.strip())
    except ValueError:
        return None
    return t if t.tzinfo is not None else t.replace(tzinfo=timezone.utc)


class PiSugarStrom:
    """Pi: ``pisugar-server`` auf ``127.0.0.1:8423``. **Auf dem Pi zu prüfen** (Befehlsnamen und Antworten).

    Bis PiSugar da ist, ist dieser Treiber nur gegen eine Attrappe getestet (``tests/unit/test_power.py``).
    """

    def __init__(self, host: str, port: int, abschalt_kommando: tuple[str, ...], frist_s: float = PISUGAR_FRIST_S) -> None:
        self.host, self.port, self.frist_s = host, port, frist_s
        self.abschalt_kommando = abschalt_kommando

    async def _frage(self, befehl: str) -> str:
        """Eine Frage, eine Antwortzeile. Jede Frage öffnet eine neue Verbindung (selten, einfach, robust)."""
        try:
            leser, schreiber = await asyncio.wait_for(asyncio.open_connection(self.host, self.port), self.frist_s)
        except (OSError, asyncio.TimeoutError) as e:
            raise PiSugarFehler(f"pisugar-server nicht erreichbar: {e!r}") from e
        try:
            schreiber.write((befehl + "\n").encode())
            await asyncio.wait_for(schreiber.drain(), self.frist_s)
            zeile = await asyncio.wait_for(leser.readline(), self.frist_s)
        except (OSError, asyncio.TimeoutError) as e:
            raise PiSugarFehler(f"pisugar-server antwortet nicht: {e!r}") from e
        finally:
            schreiber.close()
        if not zeile:
            raise PiSugarFehler("pisugar-server hat die Verbindung ohne Antwort geschlossen")
        return zeile.decode("utf-8", "replace")

    async def _hole(self, name: str) -> str:
        return parse_antwort(await self._frage(f"get {name}"), name)

    async def akku(self) -> int | None:
        try:
            return max(0, min(100, round(float(await self._hole("battery")))))
        except ValueError:
            return None

    async def lader(self) -> bool | None:
        # „Netzteil steckt“ ist richtig, auch wenn der Akku voll ist und nicht mehr lädt
        try:
            wert = await self._hole("battery_power_plugged")
        except PiSugarFehler:
            wert = await self._hole("battery_charging")
        return {"true": True, "false": False}.get(wert.lower())

    async def rtc(self) -> datetime | None:
        return parse_rtc(await self._hole("rtc_time"))

    async def uhr_aus_rtc_setzen(self) -> None:
        """Lässt ``pisugar-server`` die Systemuhr aus der RTC setzen (er läuft mit den nötigen Rechten)."""
        await self._frage("rtc_rtc2pi")

    async def rtc_aus_uhr_setzen(self) -> None:
        """B-217: ``rtc_pi2rtc`` -> ``rtc_pi2rtc: done``. Der Server stellt die RTC aus der Systemuhr. Alles andere ist ein Fehler."""
        name = "rtc_pi2rtc"
        antwort = parse_antwort(await self._frage(name), name)
        if antwort.lower() != "done":
            raise PiSugarFehler(f"unerwartete Antwort auf '{name}': {antwort[:80]!r}")

    async def ladeschutz_lesen(self) -> bool | None:
        """``get battery_input_protect_enabled`` -> ``battery_input_protect_enabled: true|false`` (am Pi bestätigt, 02.12.)."""
        wert = await self._hole("battery_input_protect_enabled")
        return {"true": True, "false": False}.get(wert.lower())

    async def ladeschutz_setzen(self, an: bool) -> None:
        """``set_battery_input_protect true|false`` -> ``set_battery_input_protect: done``. Alles andere ist ein Fehler."""
        name = "set_battery_input_protect"
        antwort = parse_antwort(await self._frage(f"{name} {'true' if an else 'false'}"), name)
        if antwort.lower() != "done":
            raise PiSugarFehler(f"unerwartete Antwort auf '{name}': {antwort[:80]!r}")

    #: HW5: Name -> (Lesebefehl, Antwortname, Setzbefehl, Argument für beide, Schreibweise des Wertes). Befehle nach README ``pisugar-power-manager-rs``;
    #: am Pi zu prüfen (``docs/betrieb/pisugar-wecker.md``).
    _EINSTELLUNGEN: dict[str, tuple[str, str, str, str, tuple[str, str]]] = {
        "anti_mistouch": ("get anti_mistouch", "anti_mistouch", "set_anti_mistouch", "", ("false", "true")),
        "auto_power_on": ("get auto_power_on", "auto_power_on", "set_auto_power_on", "", ("false", "true")),
    }

    async def einstellung_lesen(self, name: str) -> bool | None:
        """Ist-Wert einer PiSugar-Einstellung (``PISUGAR_SOLL``); ``None``, wenn die Antwort nicht lesbar ist. ``KeyError`` bei unbekanntem Namen."""
        lese, antwort_name, *_ = self._EINSTELLUNGEN[name]
        zeile = await self._frage(lese)
        try:
            wert = parse_antwort(zeile, antwort_name)
        except PiSugarFehler:
            return None
        return parse_wert(wert)

    async def einstellung_setzen(self, name: str, wert: bool) -> None:
        """``set_anti_mistouch false`` -> ``set_anti_mistouch: done``. Alles andere ist ein Fehler, auch ``I2C not connected`` (CR-R3)."""
        _, _, setze, arg, (aus, an) = self._EINSTELLUNGEN[name]
        antwort = parse_antwort(await self._frage(" ".join(p for p in (setze, arg, an if wert else aus) if p)), setze)
        if antwort.lower() != "done":
            raise PiSugarFehler(f"unerwartete Antwort auf '{setze}': {antwort[:80]!r}")

    async def oeffne_strom(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        """Eine eigene, dauerhaft offene Verbindung (Tastenmeldungen, B2): der Server schickt ``single``/``double``/``long`` von selbst."""
        try:
            return await asyncio.wait_for(asyncio.open_connection(self.host, self.port), self.frist_s)
        except (OSError, asyncio.TimeoutError) as e:
            raise PiSugarFehler(f"pisugar-server nicht erreichbar: {e!r}") from e

    async def herunterfahren(self, grund: str) -> None:
        """Abschalt-Kommando ausführen und prüfen (B1): Rückgabecode 0 und innerhalb ``ABSCHALT_FRIST_S``.

        Fehlendes Kommando, Rückgabecode ungleich 0 und Zeitüberschreitung sind ``HerunterfahrenFehler``."""
        logge("power", "INFO", "herunterfahren", "ausgefuehrt", daten={"grund": grund})
        try:
            proc = await asyncio.create_subprocess_exec(
                *self.abschalt_kommando, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL
            )
        except OSError as e:
            raise HerunterfahrenFehler(f"{self.abschalt_kommando[0]} nicht startbar: {e!r}") from e
        try:
            code = await asyncio.wait_for(proc.wait(), ABSCHALT_FRIST_S)
        except asyncio.TimeoutError as e:
            raise HerunterfahrenFehler(f"{self.abschalt_kommando[0]} brauchte länger als {ABSCHALT_FRIST_S:g} s") from e
        if code != 0:
            raise HerunterfahrenFehler(f"{self.abschalt_kommando[0]} endete mit Rückgabecode {code}")


# --------------------------------------------------------------------------
# Fassade
# --------------------------------------------------------------------------


class Power:
    """Fragt den Treiber und sendet nur Änderungen (und die erste Messung). Eine Aufgabe ``lauf()`` in ``app``."""

    def __init__(
        self,
        treiber: StromTreiber,
        ausgabe: Callable[[ev.Ereignis], Any] | None = None,
        zeit: Zeitquelle | None = None,
        *,
        tiefstand_prozent: int = 5,
        warnung_prozent: int = 10,
        intervall_s: float = INTERVALL_VORGABE_S,
        taste_pisugar: bool = False,
        taste_warte_start_s: float = 1.0,
        taste_warte_max_s: float = 30.0,
        mono: Callable[[], float] = time.monotonic,
        ladeschutz: Ladeschutz | None = None,
        ladeschutz_aktiv: bool = True,
        wanduhr: Callable[[], tuple[float, bool]] | None = None,
        einstellungen: Mapping[str, bool] | None = None,
        rtc_stellen: bool = False,
        ntp_laeuft: Callable[[], bool] | None = None,
    ) -> None:
        self.treiber = treiber
        #: R11-1: Ist die Systemuhr schon über NTP gestellt (Dienst-Neustart), setzt ``start`` sie nicht aus der RTC; sonst vergliche B-217 die RTC
        #: mit einer Uhr, die eben aus ihr kam (Abweichung 0). ``None``: nie als gestellt behandeln (Tests, Sim).
        self._ntp_laeuft = ntp_laeuft
        self._rtc_lese_fehler = 0
        #: B-217: Die RTC nach sicherer NTP-Zeit stellen, höchstens einmal je Start (``_rtc_offen``); ``False``: nie
        self.rtc_stellen = rtc_stellen
        self._rtc_offen = rtc_stellen
        #: HW5: Soll der PiSugar-Einstellungen (``PISUGAR_SOLL``); ``None``: nichts prüfen
        self.einstellungen: dict[str, bool] | None = dict(einstellungen) if einstellungen else None
        self._einst_offen = self.einstellungen is not None  # noch nicht erledigt
        self._einst_versuche = 0
        self._einst_unbestaetigt: set[str] = set()  # Setzen scheiterte: das Gegenlesen (Konfiguration des Servers) beweist nichts (CR-R3)
        self._ausgabe = ausgabe
        self.zeit = zeit
        self.tiefstand_prozent = tiefstand_prozent
        self.warnung_prozent = warnung_prozent
        self.intervall_s = intervall_s
        self.akku: int | None = None  # letzter bekannter Akkustand
        self.am_lader: bool | None = None
        self._tiefstand_gemeldet = False
        self._warnung_gemeldet = False  # Entscheidung Z, zweite Stufe (11.11.)
        self._tiefstand_wieder_ab: float | None = None  # mono; nach einem fehlgeschlagenen Herunterfahren
        self.taste_pisugar = taste_pisugar
        self.taste_warte_start_s = taste_warte_start_s
        self.taste_warte_max_s = taste_warte_max_s
        self._mono = mono
        # Ladeschutz (02.12.): ``ladeschutz`` hält Soll und Schätzung; ``ladeschutz_aktiv = False`` ist die Notbremse (``[strom] ladeschutz``)
        self.ladeschutz = ladeschutz
        self.ladeschutz_aktiv = ladeschutz_aktiv
        if ladeschutz is not None:
            ladeschutz.notregel_erlaubt = ladeschutz_aktiv
        self._wanduhr = wanduhr or (lambda: (time.time(), True))
        #: Rückruf nach jeder Messung und nach jedem Setzen (``core-interface.md`` 3.6); ``app`` setzt ihn auf ``ha``
        self.bei_ladeschutz: Callable[[], Any] | None = None
        self._ls_letzt_soll: bool | None = None  # „Schutz an?“ bei der letzten Prüfung (``None``: noch keine, also Grund ``start``)
        self._ls_versuche = 0  # Setzen-Versuche in der laufenden Abweichung
        self._ls_naechster: float | None = None  # mono; frühestens dann der nächste Versuch (Rückzug)
        self._ls_episode: tuple[bool | None, str] | None = None  # (``ist_vorher``, ``grund``) der laufenden Abweichung
        self._ls_gesetzt_gemeldet = False
        self._ls_nach_ok = False  # das Lesen gleich nach dem letzten Setzen hat das Soll gezeigt
        self._ls_passt = 0  # aufeinanderfolgende Messungen, bei denen das Ist zum Soll passt (erst bei ``_passt_noetig`` endet die Abweichung)
        self._messfehler_log_ab: float | None = None  # mono; vorher kein weiterer Protokolleintrag ``messen``/``fehler``
        self._ls_gestoert = False  # ``gescheitert`` ist protokolliert, ``wieder_gut`` steht noch aus

    @classmethod
    def aus_konfig(
        cls,
        konfig: StromKonfig,
        zeit: Zeitquelle | None = None,
        ausgabe: Callable[[ev.Ereignis], Any] | None = None,
        ladeschutz: Ladeschutz | None = None,
        wanduhr: Callable[[], tuple[float, bool]] | None = None,
    ) -> Power:
        treiber: StromTreiber = (
            SimStrom()
            if konfig.simulation
            else PiSugarStrom(konfig.pisugar_host, konfig.pisugar_port, konfig.abschalt_kommando)
        )
        soll = None if konfig.simulation or not konfig.pisugar_einstellungen else {**PISUGAR_SOLL, "auto_power_on": konfig.auto_power_on}
        rtc_stellen = konfig.rtc_stellen and not konfig.simulation
        return cls(
            treiber, ausgabe, zeit, tiefstand_prozent=konfig.tiefstand_prozent,
            warnung_prozent=konfig.warnung_prozent, intervall_s=konfig.intervall_s,
            taste_pisugar=konfig.taste_pisugar, ladeschutz=ladeschutz, ladeschutz_aktiv=konfig.ladeschutz, wanduhr=wanduhr,
            einstellungen=soll, rtc_stellen=rtc_stellen,
            ntp_laeuft=None if konfig.simulation else NTP_MARKE.exists,
        )

    def _passt_noetig(self) -> int:
        """So viele passende Messungen in Folge beenden die Abweichung: 3 im 10-s-Takt, im kürzeren Takt entsprechend mehr (gleiche Zeit)."""
        zeit = math.ceil(round(LADESCHUTZ_PASST_S / max(self.intervall_s, 0.001), 6)) + 1
        return max(LADESCHUTZ_PASST_MESSUNGEN, zeit)

    def _einstellung_versuche_max(self) -> int:
        return max(EINSTELLUNG_VERSUCHE_MAX, math.ceil(round(EINSTELLUNG_FENSTER_S / max(self.intervall_s, 0.001), 6)))

    async def _gib(self, e: ev.Ereignis, neu: list[ev.Ereignis]) -> None:
        neu.append(e)
        if self._ausgabe is not None:
            r = self._ausgabe(e)
            if inspect.isawaitable(r):
                await r

    # -- Start ---------------------------------------------------------------------

    async def start(self) -> list[ev.Ereignis]:
        """Beim Dienststart: RTC lesen (Zeitquelle melden), dann die erste Messung von Lader und Akku."""
        neu: list[ev.Ereignis] = []
        plausibel = False
        try:
            t = await self.treiber.rtc()
            plausibel = uhrregel.rtc_plausibel(t)
            logge("power", "INFO", "rtc", "plausibel" if plausibel else "unbrauchbar",
                  daten={"rtc": t.isoformat() if t else None})
            if plausibel and hasattr(self.treiber, "uhr_aus_rtc_setzen") and not self._ntp_schon_da():
                await self.treiber.uhr_aus_rtc_setzen()  # type: ignore[attr-defined]
        except PiSugarFehler as e:
            logge("power", "WARNING", "rtc", "fehler", daten={"detail": str(e)})
        if self.zeit is not None:
            z = self.zeit.rtc(plausibel)
            if z is not None:
                await self._gib(z, neu)
        neu.extend(await self.pruefe())
        return neu

    def _ntp_schon_da(self) -> bool:
        """R11-1: Die NTP-Marke von ``timesyncd`` besteht schon (Dienst-Neustart auf laufendem Pi): die Systemuhr ist besser als die RTC."""
        try:
            return self._ntp_laeuft is not None and bool(self._ntp_laeuft())
        except OSError:
            return False

    # -- laufende Messung ----------------------------------------------------------

    async def pruefe(self) -> list[ev.Ereignis]:
        """Ein Durchgang. Gibt die neuen Ereignisse zurück und sendet sie an ``ausgabe``."""
        if self._einst_offen:  # HW5: vor der ersten Messung (unabhängig von ihr); wiederholt bis erledigt oder ``EINSTELLUNG_VERSUCHE_MAX``
            self._einst_offen = not await self.einstellungen_pruefen()
        neu: list[ev.Ereignis] = []
        try:
            lader = await self.treiber.lader()
            akku = await self.treiber.akku()
        except PiSugarFehler as e:
            jetzt = self._mono()
            if self._messfehler_log_ab is None or jetzt >= self._messfehler_log_ab:  # nicht bei jeder Messung (B-216)
                self._messfehler_log_ab = jetzt + MESSFEHLER_LOG_ABSTAND_S
                logge("power", "WARNING", "messen", "fehler", daten={"detail": str(e)})
            self._ladeschutz_ausfall(e)
            return neu
        self._messfehler_log_ab = None  # Messung gelungen: die nächste Störung wird wieder gleich gemeldet
        if lader is not None and lader != self.am_lader:
            self.am_lader = lader
            await self._gib(ev.LaderGeaendert(lader), neu)
        if akku is not None and akku != self.akku:
            self.akku = akku
            await self._gib(ev.AkkuStand(akku), neu)
        self._ladeschutz_messung(akku, lader)  # eigenes try/except; die Notregel muss vor Warnung und Tiefstand feststehen
        if self._warnung_pruefen():
            await self._gib(ev.AkkuWarnung(notregel=self._notregel()), neu)
        if await self._tiefstand_pruefen():
            await self._gib(ev.AkkuTiefstand(notregel=self._notregel()), neu)
        await self._ladeschutz_pruefen()  # zuletzt, mit eigenem try/except: ein Fehler dort hält keine Meldung oben auf
        if self._rtc_offen:  # B-217 nach der Messung (R11-5): ein hängender Server hält Akku und Lader nicht auf; einmal je Start
            await self._rtc_pruefen()
        return neu

    async def _rtc_pruefen(self) -> None:
        """B-217: Ist die Systemzeit über NTP sicher (``zeit_ok``), die RTC lesen und vergleichen. Weicht sie um mehr als ``RTC_ABWEICHUNG_MAX_S`` ab
        oder ist sie unbrauchbar, ``rtc_pi2rtc``. Ein Versuch je Start (Lesefehler: bis ``RTC_LESE_VERSUCHE_MAX``); Fehler nur ins Protokoll (WARNING), nie den Ablauf anhalten."""
        z = self.zeit
        if z is None or z.quelle != "ntp" or not z.vertrauenswuerdig or not hasattr(self.treiber, "rtc_aus_uhr_setzen"):
            return  # noch nicht sicher (oder kein PiSugar): später wieder
        try:
            try:
                t = await self.treiber.rtc()
            except PiSugarFehler:  # R11-3: kurze Störung (Server startet noch): im nächsten Durchgang erneut, höchstens ``RTC_LESE_VERSUCHE_MAX``-mal
                self._rtc_lese_fehler += 1
                if self._rtc_lese_fehler >= RTC_LESE_VERSUCHE_MAX:
                    self._rtc_offen = False
                raise
            self._rtc_offen = False  # gelesen: ab hier genau ein Versuch
            wall, _ = self._wanduhr()
            plausibel = uhrregel.rtc_plausibel(t)
            abweichung = abs(t.timestamp() - wall) if t is not None else None
            if plausibel and abweichung is not None and abweichung <= RTC_ABWEICHUNG_MAX_S:
                logge("power", "INFO", "rtc", "stimmt", daten={"rtc": t.isoformat() if t else None, "abweichung_s": round(abweichung, 1)})
                return
            await self.treiber.rtc_aus_uhr_setzen()  # type: ignore[attr-defined]
            logge("power", "INFO", "rtc", "gestellt",
                  daten={"alt": t.isoformat() if t else None, "abweichung_s": None if abweichung is None else round(abweichung)})
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - nie den Start oder die Messung anhalten
            logge("power", "WARNING", "rtc", "stellen_fehler", daten={"detail": str(e)[:200]})

    async def einstellungen_pruefen(self) -> bool:
        """HW5: Ist-Werte der PiSugar-Einstellungen lesen, bei Abweichung setzen und gegenlesen. ``True``: erledigt (oder nichts zu tun).

        Fehler kommen nur ins Protokoll (WARNING) und halten nie den Start auf. Nach ``_einstellung_versuche_max()`` Versuchen (mindestens 100 s) gibt es
        auf: ``True``, damit nicht ewig wiederholt wird (die Warnung steht dann im Protokoll)."""
        if not self.einstellungen or not hasattr(self.treiber, "einstellung_lesen"):
            return True
        self._einst_versuche += 1
        fertig = True
        try:
            for name, soll in self.einstellungen.items():
                ist = await self.treiber.einstellung_lesen(name)  # type: ignore[attr-defined]
                if ist == soll and name not in self._einst_unbestaetigt:
                    continue
                self._einst_unbestaetigt.add(name)
                await self.treiber.einstellung_setzen(name, soll)  # type: ignore[attr-defined]
                self._einst_unbestaetigt.discard(name)
                danach = await self.treiber.einstellung_lesen(name)  # type: ignore[attr-defined]
                daten = {"name": name, "vorher": ist, "soll": soll}
                if danach is not None and danach != soll:
                    logge("power", "WARNING", "einstellung", "wirkt_nicht", daten={**daten, "danach": danach})
                    fertig = False
                else:
                    logge("power", "INFO", "einstellung", "gesetzt", daten=daten)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - nie den Start oder die Messung anhalten
            logge("power", "WARNING", "einstellung", "fehler", daten={"detail": str(e)[:200]})
            fertig = False
        if not fertig and self._einst_versuche >= self._einstellung_versuche_max():
            logge("power", "WARNING", "einstellung", "aufgegeben", daten={"versuche": self._einst_versuche})
            return True
        return fertig

    def _notregel(self) -> bool:
        """Gilt die Ladeschutz-Notregel? Dann behandeln Warnung und Tiefstand die Box wie ohne Strom (Design 4.6, H1)."""
        return self.ladeschutz_aktiv and self.ladeschutz is not None and self.ladeschutz.notregel

    def _ohne_strom(self) -> bool:
        return self.am_lader is False or self._notregel()

    def _warnung_pruefen(self) -> bool:
        """``True`` genau einmal, wenn der Akku ohne Strom die Warn-Grenze erreicht (Entscheidung Z, zweite Stufe, 11.11.).

        Nur oberhalb der Tiefstand-Grenze: ist der Akku schon so leer, gilt allein der Tiefstand (``akku_leer``). Neu bewaffnet wird
        erst, wenn der Akku über ``warnung_prozent + TIEFSTAND_ABSTAND_PROZENT`` gestiegen ist oder Strom anlag (oder unbekannt war)."""
        if not self._ohne_strom() or self.akku is None:
            self._warnung_gemeldet = False
            return False
        if self.akku > self.warnung_prozent + TIEFSTAND_ABSTAND_PROZENT:
            self._warnung_gemeldet = False
            return False
        if self.akku > self.warnung_prozent or self._warnung_gemeldet:
            return False
        self._warnung_gemeldet = True  # auch beim Tiefstand: danach keine Warnung mehr, bis neu bewaffnet ist
        if self.akku <= self.tiefstand_prozent:
            return False
        logge("power", "INFO", "akku_warnung", "erreicht", daten={"akku": self.akku})
        return True

    async def _tiefstand_pruefen(self) -> bool:
        """``True`` genau einmal, wenn der Akku die Grenze erreicht und die Box sicher nicht am Lader ist.

        Ist der Lader unbekannt (``None``), meldet ``power`` keinen Tiefstand: ein Fühler-Fehler schaltet keine Box ab."""
        if not self._ohne_strom() or self.akku is None:
            self._tiefstand_gemeldet = False  # am Lader oder unbekannt: neu bewaffnen
            return False
        if self._tiefstand_gemeldet and self._tiefstand_wieder_ab is not None and self._mono() >= self._tiefstand_wieder_ab:
            self._tiefstand_gemeldet = False  # das Herunterfahren hat nicht gewirkt: noch einmal melden (B1)
            self._tiefstand_wieder_ab = None
        if self.akku <= self.tiefstand_prozent:
            if not self._tiefstand_gemeldet:
                self._tiefstand_gemeldet = True
                logge("power", "WARNING", "akku_tiefstand", "erreicht", daten={"akku": self.akku})
                return True
            return False
        if self.akku > self.tiefstand_prozent + TIEFSTAND_ABSTAND_PROZENT:
            self._tiefstand_gemeldet = False
        return False

    # -- Ladeschutz (02.12.; Design 4.3, 4.5, 4.6) ---------------------------------------------------------------------

    def _ladeschutz_rueckruf(self) -> None:
        if self.bei_ladeschutz is None:
            return
        try:
            r = self.bei_ladeschutz()
            if inspect.isawaitable(r):  # ein Rückruf darf nicht warten: Aufgabe ist Sache des Aufrufers, hier nur schließen
                close = getattr(r, "close", None)
                if close is not None:
                    close()
        except Exception as e:  # noqa: BLE001 - ein Fehler beim Melden hält die Messung nicht auf
            logge("power", "ERROR", "ladeschutz", "rueckruf_fehler", daten={"detail": repr(e)[:200]})

    def _ladeschutz_messung(self, akku: int | None, lader: bool | None) -> None:
        """Die Messung an ``ladeschutz`` geben („lädt“ schätzen, Notregel) und den Wechsel der Notregel protokollieren."""
        ls = self.ladeschutz
        if ls is None or (akku is None and lader is None):
            return
        try:
            ls.notregel_erlaubt = self.ladeschutz_aktiv  # Notbremse: keine Notregel
            vorher = ls.notregel
            ls.messung(self._mono(), akku, lader)
            nachher = ls.notregel
            if nachher != vorher:
                soll = ls.status()["soll"]
                if nachher:
                    logge("power", "INFO", "ladeschutz", "notregel_an", daten={"soll": soll})
                    # ``ha`` meldet ``akku_faellt_am_strom`` an HA (Wechsel false -> true); hier die Zeile des Ereignisprotokolls (``data-model.md`` 8)
                    logge("power", "ERROR", "fehler", "fehler", daten={"code": "akku_faellt_am_strom", "akku": akku})
                else:
                    logge("power", "INFO", "ladeschutz", "notregel_aus", daten={"soll": soll})
        except Exception as e:  # noqa: BLE001 - hält Warnung und Tiefstand nicht auf
            logge("power", "ERROR", "ladeschutz", "messung_fehler", daten={"detail": repr(e)[:200]})

    def _ladeschutz_ausfall(self, e: Exception) -> None:
        """Der Server antwortet nicht (Lader/Akku nicht lesbar): das Ist ist unbekannt; eine Warnung je Störung."""
        ls = self.ladeschutz
        if ls is None or not self.ladeschutz_aktiv:
            return
        try:
            ls.ist_melden(None)
            self._ls_stoerung("lesen", e)
            self._ladeschutz_rueckruf()
        except Exception as ex:  # noqa: BLE001
            logge("power", "ERROR", "ladeschutz", "fehler", daten={"detail": repr(ex)[:200]})

    def _ls_soll_text(self) -> str:
        return str(self.ladeschutz.status()["soll"]) if self.ladeschutz is not None else "an"

    def _ls_stoerung(self, was: str, e: Exception | str) -> None:
        """``gescheitert``: einmal je Störung (bis ``wieder_gut``)."""
        if self._ls_gestoert:
            return
        self._ls_gestoert = True
        logge("power", "WARNING", "ladeschutz", "gescheitert", daten={"soll": self._ls_soll_text(), "was": was, "detail": str(e)[:120]})

    def _ls_gleich(self) -> None:
        """Das Ist stimmt mit dem Soll überein: die Abweichung ist zu Ende."""
        if self._ls_gestoert:
            logge("power", "INFO", "ladeschutz", "wieder_gut", daten={"soll": self._ls_soll_text()})
        self._ls_gestoert = False
        self._ls_versuche = 0
        self._ls_naechster = None
        self._ls_episode = None
        self._ls_gesetzt_gemeldet = False
        self._ls_passt = 0
        self._ls_nach_ok = False

    async def _ladeschutz_pruefen(self) -> None:
        """Eigenes ``try/except``: ein Fehler im Ladeschutz hält Lader, Akku, Warnung und Tiefstand nicht auf (Design 4.1)."""
        try:
            await self._ladeschutz_abgleich()
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            logge("power", "ERROR", "ladeschutz", "fehler", daten={"detail": repr(e)[:200]})

    async def _ladeschutz_abgleich(self) -> None:
        """Ist lesen und bei Abweichung vom Soll setzen (Design 4.3). Der Rückzug zählt nur, solange das Ist falsch bleibt."""
        ls = self.ladeschutz
        if ls is None:
            return
        lesen = getattr(self.treiber, "ladeschutz_lesen", None)
        setzen = getattr(self.treiber, "ladeschutz_setzen", None)
        if not self.ladeschutz_aktiv or lesen is None or setzen is None:
            ls.ist_melden(None)  # Notbremse oder kein PiSugar: das Register wird nicht angerührt
            self._ladeschutz_rueckruf()
            return
        wall, zeit_ok = self._wanduhr()
        soll_an = ls.schutz_soll(wall, zeit_ok)
        jetzt = self._mono()
        try:
            ist = await lesen()
        except PiSugarFehler as e:
            ls.ist_melden(None)
            self._ls_passt = 0
            self._ls_stoerung("lesen", e)
            self._ladeschutz_rueckruf()
            return
        ls.ist_melden(ist)
        if ist is None:  # der Server hat geantwortet, aber unverständlich
            self._ls_passt = 0
            self._ls_stoerung("lesen", "unverständliche Antwort")
            self._ladeschutz_rueckruf()
            return
        if ist == soll_an:
            self._ls_passt += 1
            self._ls_episode = None  # eine spätere Abweichung ist eine neue
            self._ls_gesetzt_gemeldet = False
            if self._ls_passt >= self._passt_noetig():
                self._ls_gleich()  # das Ist hält seit ``_passt_noetig`` Messungen (20 s): der Rückzug endet, ``wieder_gut``
            self._ls_letzt_soll = soll_an
            self._ladeschutz_rueckruf()
            return
        self._ls_passt = 0
        # Abweichung. Grund: ``start`` (erste Prüfung nach dem Dienststart), ``neu`` (das gewünschte „an?“ hat sich geändert: neue Nachricht,
        # Ablauf von ``aus_bis`` oder Notregel), sonst ``verloren`` (der Schutz fiel von außen, z. B. Neustart des PiSugar).
        if self._ls_episode is None:
            grund = "start" if self._ls_letzt_soll is None else ("neu" if soll_an != self._ls_letzt_soll else "verloren")
            self._ls_episode = (ist, grund)
        if self._ls_letzt_soll is not None and soll_an != self._ls_letzt_soll:
            # das gewünschte „an?“ hat sich geändert (neue Nachricht, Ablauf, Notregel): kein Rückzug, sofort setzen (core-interface 3.6)
            self._ls_naechster = None
            self._ls_versuche = 0
            self._ls_passt = 0
        self._ls_letzt_soll = soll_an
        if self._ls_naechster is not None and jetzt < self._ls_naechster:
            self._ladeschutz_rueckruf()
            return  # Rückzug: noch nicht wieder versuchen
        if self._ls_versuche > 0 and not self._ls_nach_ok:
            self._ls_stoerung("setzen", "Ist bleibt nach dem Setzen falsch")
        try:
            await setzen(soll_an)
        except PiSugarFehler as e:
            self._ls_stoerung("setzen", e)
        else:
            if not self._ls_gesetzt_gemeldet:
                self._ls_gesetzt_gemeldet = True
                vorher, grund = self._ls_episode
                logge("power", "INFO", "ladeschutz", "gesetzt",
                      daten={"soll": self._ls_soll_text(), "an": soll_an, "ist_vorher": vorher, "grund": grund})
            try:
                nach = await lesen()
            except PiSugarFehler:
                nach = None
            ls.ist_melden(nach)
            self._ls_nach_ok = nach == soll_an
            if self._ls_nach_ok:
                # gesetzt und bestätigt: die Abweichung ist erledigt, der Rückzug aber noch nicht (erst ``_passt_noetig`` passende Messungen in Folge, 20 s)
                self._ls_episode = None
                self._ls_gesetzt_gemeldet = False
                self._ls_passt = 1
        if self._ls_episode is not None or self._ls_nach_ok:  # noch nicht sicher gleich: Rückzug planen
            n = min(self._ls_versuche, len(LADESCHUTZ_RUECKZUG_S) - 1)
            self._ls_versuche += 1
            self._ls_naechster = jetzt + LADESCHUTZ_RUECKZUG_S[n]
        self._ladeschutz_rueckruf()

    async def lauf(self) -> None:
        """Dauerlauf (eine Aufgabe in ``app``)."""
        while True:
            try:
                await self.pruefe()
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 - der Dauerlauf darf nie stehen bleiben
                logge("power", "ERROR", "pruefen", "fehler", daten={"detail": repr(e)})
            await asyncio.sleep(self.intervall_s)

    # -- Taste und Befehl ----------------------------------------------------------

    async def taste(self, art: Literal["kurz", "lang"]) -> list[ev.Ereignis]:
        """Die Taste des PiSugar wurde gedrückt: ein ``Hauptknopf`` (kurz: Pause/Weiter, lang: Herunterfahren, CUJ 19)."""
        if art not in ("kurz", "lang"):
            raise ValueError(f"unbekannte Tastenart {art!r}")
        neu: list[ev.Ereignis] = []
        await self._gib(ev.Hauptknopf(art), neu)
        return neu

    async def taste_lauf(self) -> None:
        """Dauerlauf (nur mit ``[strom] taste_pisugar``): hält eine eigene Verbindung zum ``pisugar-server`` offen und ruft ``taste`` auf.

        Befund am Pi (01.12.): Der Server schickt bei Druck auf BTN von sich aus eine Zeile ``single``, ``double`` oder ``long`` an jeden
        offenen Client. Der Hauptknopf liegt parallel zu BTN (Entscheidung Tobias, Weg B): ``single`` = kurz, ``long`` = lang,
        ``double`` ohne Bedeutung. Bricht die Verbindung ab oder fehlt der Server, wird mit steigender Wartezeit neu verbunden
        (``taste_warte_start_s`` bis ``taste_warte_max_s``); je Ausfall eine Warnung, die Wiederverbindung als INFO."""
        oeffne = getattr(self.treiber, "oeffne_strom", None)
        if not self.taste_pisugar or oeffne is None:
            return
        warte = self.taste_warte_start_s
        gestoert = False
        while True:
            schreiber = None
            try:
                leser, schreiber = await oeffne()
                if gestoert:
                    logge("power", "INFO", "taste", "wieder_verbunden")
                    gestoert = False
                warte = self.taste_warte_start_s
                while True:
                    zeile = await leser.readline()
                    if not zeile:
                        raise PiSugarFehler("pisugar-server hat die Verbindung geschlossen")
                    text = zeile.decode("utf-8", "replace")
                    art = parse_taste(text)
                    if art is None:
                        logge("power", "DEBUG", "taste", "ignoriert", daten={"zeile": text.strip()[:80]})
                        continue
                    try:
                        await self.taste(art)
                    except asyncio.CancelledError:
                        raise
                    except Exception as e:  # noqa: BLE001 - ein Fehler beim Weitergeben beendet nicht die Verbindung
                        logge("power", "ERROR", "taste", "fehler", daten={"detail": repr(e)[:200]})
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 - der Dauerlauf darf nie stehen bleiben
                if not gestoert:
                    gestoert = True
                    logge("power", "WARNING", "taste", "verbindung_verloren", daten={"detail": repr(e)[:200]})
            finally:
                if schreiber is not None:
                    schreiber.close()
            await asyncio.sleep(warte)
            warte = min(warte * 2, self.taste_warte_max_s)

    async def fuehre_aus(self, befehl: ev.Befehl) -> bool:
        """Führt ``Herunterfahren`` aus (in der Simulation nur protokolliert). Andere Befehle: nicht seine Sache.

        Gibt ``True`` zurück, wenn das Kommando gewirkt hat. Sonst sendet ``power`` ``HerunterfahrenFehlgeschlagen`` (B1;
        ``simuliert=True`` am Mac, sonst mit dem Fehlertext) und gibt ``False`` zurück."""
        if not isinstance(befehl, ev.Herunterfahren):
            return True
        simuliert = bool(getattr(self.treiber, "simuliert", False))
        neu: list[ev.Ereignis] = []
        try:
            await self.treiber.herunterfahren(befehl.grund)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - jeder Fehler heißt: nicht heruntergefahren
            logge("power", "ERROR", "herunterfahren", "fehler", daten={"grund": befehl.grund, "detail": repr(e)[:200]})
            self._tiefstand_wieder_ab = self._mono() + TIEFSTAND_WIEDERHOLEN_S
            await self._gib(ev.HerunterfahrenFehlgeschlagen(str(e) or repr(e)), neu)
            return False
        if simuliert:
            self._tiefstand_wieder_ab = self._mono() + TIEFSTAND_WIEDERHOLEN_S
            await self._gib(ev.HerunterfahrenFehlgeschlagen("", simuliert=True), neu)
            return False
        return True


def parse_taste(text: str) -> Literal["kurz", "lang"] | None:
    """Eine Zeile des ``pisugar-server`` als ``kurz`` / ``lang``; ``None``: keine Taste (auch ``double``).

    Der Server schickt die nackten Wörter ``single``, ``double`` und ``long`` (Befund am Pi, 01.12.). Leerzeichen und Groß-/Kleinschreibung
    zählen nicht; ein Präfix ``name: wert`` wird ebenfalls verstanden. Zusätzlich: ``short``, ``kurz``, ``lang``."""
    t = text.strip().lower()
    wert = t.split(":", 1)[1].strip() if ":" in t else t
    if wert in ("long", "lang"):
        return "lang"
    if wert in ("single", "short", "kurz"):
        return "kurz"
    return None


#: B-239: Der frühe Schritt ``tobibox rtc-stellen`` (Einheit ``tobibox-rtc.service``) wartet so lange auf ``pisugar-server`` (er lauscht kurz nach seinem
#: Start vielleicht noch nicht): höchstens ``RTC_FRUEH_VERSUCHE`` Versuche im Abstand ``RTC_FRUEH_PAUSE_S``. Er hält den Start von ``tobiboxd`` auf, deshalb knapp.
RTC_FRUEH_VERSUCHE = 6
RTC_FRUEH_PAUSE_S = 0.5


async def rtc_frueh_stellen(
    treiber: PiSugarStrom,
    ntp_laeuft: Callable[[], bool],
    *,
    versuche: int = RTC_FRUEH_VERSUCHE,
    pause_s: float = RTC_FRUEH_PAUSE_S,
    schlafen: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> str:
    """B-239: Die Systemuhr früh aus der RTC des PiSugar stellen (``rtc_rtc2pi``), mit **denselben Regeln wie** ``Power.start`` (B-217, R11-1/3/5).

    Gestellt wird nur, wenn die RTC lesbar und plausibel ist (``uhrregel.rtc_plausibel``) und die NTP-Marke noch fehlt (R11-1: ist die Uhr schon über NTP
    gestellt, ist sie besser als die RTC). ``pisugar-server`` wird mehrfach versucht (er lauscht beim Start vielleicht noch nicht). Wirft nie:
    Rückgabe ist der Grund als Text (``gestellt``, ``ntp_schon_da``, ``rtc_unbrauchbar``, ``server_fehlt``, ``stellen_fehlgeschlagen``).
    ``Power.start`` darf danach noch einmal stellen (gleiche RTC, kein Schaden) oder lässt es wegen der NTP-Marke."""
    t: datetime | None = None
    gelesen = False
    for i in range(max(1, versuche)):
        try:
            if ntp_laeuft():
                return "ntp_schon_da"
        except OSError:
            pass
        try:
            t = await treiber.rtc()
            gelesen = True
            break
        except PiSugarFehler:
            if i + 1 < versuche:
                await schlafen(pause_s)
    if not gelesen:
        return "server_fehlt"
    if not uhrregel.rtc_plausibel(t):
        return "rtc_unbrauchbar"
    try:
        if ntp_laeuft():
            return "ntp_schon_da"
    except OSError:
        pass
    try:
        await treiber.uhr_aus_rtc_setzen()
    except PiSugarFehler:
        return "stellen_fehlgeschlagen"
    return "gestellt"
