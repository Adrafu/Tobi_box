"""APA102-Ausgabe des LED-Rings am Pi über Hardware-SPI0 (Entscheidung 10.12.: ``/dev/spidev0.0``, GPIO 10 MOSI, GPIO 11 SCLK, kein Bit-Bang).

``led.Ring.apa102_rahmen()`` liefert die fertigen Bytes; dieses Modul bringt sie auf den Ring. Eine kleine Schnittstelle,
``RahmenSchreiber`` („Rahmen schreiben“), mit drei Varianten:

* ``SimRahmen``: Mac und Vorgabe. Nichts an Hardware, ``RingAusgabe`` rechnet nicht einmal den Rahmen.
* ``AttrappeRahmen``: Tests. Nimmt die Rahmen auf.
* ``SpiRahmen``: Pi. ``import spidev`` und das Öffnen des Geräts erst beim ersten Schreiben. Fehlt das Modul oder das Gerät, steht **eine**
  Warnung im Protokoll und die Box läuft ohne Ring weiter.

``RingAusgabe`` schreibt bei jeder Änderung des Rahmens und sonst nicht. Weil der Ring später Strom bekommen kann als der Pi (Schalter des
Wächters, Ein/Aus Schritt 2) oder ein Störimpuls ein Bild verfälschen kann, wiederholt sie ein unverändertes Bild nach ``AUFFRISCHEN_S``.
Ein Rahmen sind 4 + 4 * 40 + 3 Byte, bei 1 MHz etwa 1,4 ms; das Schreiben läuft deshalb ohne eigenen Faden in der LED-Schleife.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import Any, Protocol

from .config import LedKonfig
from .eventlog import logge
from .led import AUS, Ring, ring_fuer

WIEDERHOLEN_S = 30.0  # Öffnen des SPI-Geräts gescheitert (OSError): so lange warten, dann still noch einmal versuchen (CR-R7)
AUFFRISCHEN_S = 2.0  # unverändertes Bild nach so vielen Sekunden noch einmal senden

_GERAET = re.compile(r"^/dev/spidev(\d+)\.(\d+)$")


class RahmenSchreiber(Protocol):
    """Was ``RingAusgabe`` braucht: Bytes an den Ring und zumachen."""

    braucht_rahmen: bool

    def schreibe(self, rahmen: bytes) -> None: ...
    def schliesse(self) -> None: ...


class SimRahmen:
    """Mac und Vorgabe: nichts an Hardware."""

    braucht_rahmen = False

    def schreibe(self, rahmen: bytes) -> None:
        pass

    def schliesse(self) -> None:
        pass


class AttrappeRahmen:
    """Tests: nimmt die Rahmen auf."""

    braucht_rahmen = True

    def __init__(self) -> None:
        self.rahmen: list[bytes] = []
        self.geschlossen = False

    def schreibe(self, rahmen: bytes) -> None:
        self.rahmen.append(rahmen)

    def schliesse(self) -> None:
        self.geschlossen = True


def _spidev_oeffnen(bus: int, geraet: int, takt_hz: int) -> Any:
    import spidev  # erst hier: am Mac gibt es das Paket nicht

    spi = spidev.SpiDev()
    spi.open(bus, geraet)
    try:
        spi.max_speed_hz = takt_hz
        spi.mode = 0  # APA102: Takt in Ruhe niedrig, Daten bei steigender Flanke
    except Exception:
        spi.close()  # kein offenes Gerät zurücklassen (CR-R7)
        raise
    return spi


class SpiRahmen:
    """Pi: ein SPI-Gerät. Öffnet beim ersten Schreiben; ohne Modul oder Gerät eine Warnung und danach still ohne Ring.

    ``oeffne(bus, geraet, takt_hz)`` ist die Naht für Tests (Standard: ``spidev``)."""

    braucht_rahmen = True

    def __init__(
        self,
        geraet: str = "/dev/spidev0.0",
        takt_hz: int = 1_000_000,
        oeffne: Callable[[int, int, int], Any] | None = None,
        mono: Callable[[], float] = time.monotonic,
    ) -> None:
        self.geraet, self.takt_hz = geraet, takt_hz
        self._oeffne = oeffne or _spidev_oeffnen
        self._spi: Any = None
        self._ohne_ring = False  # Modul fehlt: nicht noch einmal versuchen
        self._mono = mono
        self._wieder_ab = 0.0  # Gerät ließ sich nicht öffnen: frühestens dann wieder versuchen (CR-R7)
        self._gewarnt = False

    def schreibe(self, rahmen: bytes) -> None:
        """Wirft ``OSError``, wenn das Schreiben scheitert (``RingAusgabe`` fängt das)."""
        if self._ohne_ring:
            return
        if self._spi is None:
            if self._mono() < self._wieder_ab or not self._starte():
                return
        schreib = getattr(self._spi, "writebytes2", None)
        if schreib is not None:
            schreib(rahmen)
        else:
            self._spi.xfer2(list(rahmen))

    def _starte(self) -> bool:
        m = _GERAET.match(self.geraet)
        try:
            if m is None:
                raise OSError(f"kein SPI-Gerät: {self.geraet!r}")
            self._spi = self._oeffne(int(m.group(1)), int(m.group(2)), self.takt_hz)
        except (ImportError, OSError) as e:  # Modul fehlt, Gerät fehlt, SPI nicht eingeschaltet, keine Rechte
            if isinstance(e, ImportError):
                self._ohne_ring = True
            else:
                self._wieder_ab = self._mono() + WIEDERHOLEN_S
            if self._gewarnt:
                return False
            self._gewarnt = True
            logge("led", "WARNING", "spi", "nicht_verfuegbar",
                  meldung="LED-Ring: SPI nicht verfügbar, die Box läuft ohne Ring weiter "
                          "(Paket spidev, SPI einschalten, Gruppe spi; docs/betrieb/pi-installation.md).",
                  daten={"geraet": self.geraet, "detail": repr(e)[:200]})
            return False
        logge("led", "INFO", "spi", "geoeffnet", daten={"geraet": self.geraet, "takt_hz": self.takt_hz})
        return True

    def schliesse(self) -> None:
        spi, self._spi = self._spi, None
        if spi is not None:
            try:
                spi.close()
            except Exception:  # noqa: BLE001 - beim Beenden egal
                pass


class RingAusgabe:
    """Bringt ``Ring``-Bilder auf den Ring: nur bei Änderung des Rahmens (und zur Auffrischung), Fehler nur ins Protokoll."""

    def __init__(
        self, schreiber: RahmenSchreiber, mono: Callable[[], float] = time.monotonic, auffrischen_s: float = AUFFRISCHEN_S
    ) -> None:
        self.schreiber = schreiber
        self._mono = mono
        self.auffrischen_s = auffrischen_s
        self._letzt: bytes | None = None
        self._letzt_zeit = 0.0
        self._gestoert = False  # eine Störung ist protokolliert, die Entwarnung steht noch aus
        self._zu = False

    def zeige(self, ring: Ring) -> bool:
        """Schreibt den Rahmen von ``ring``, wenn er sich geändert hat. ``True``, wenn geschrieben wurde. Wirft nie."""
        if self._zu or not self.schreiber.braucht_rahmen:
            return False
        rahmen = ring.apa102_rahmen()
        jetzt = self._mono()
        if rahmen == self._letzt and jetzt - self._letzt_zeit < self.auffrischen_s:
            return False
        return self._schreibe(rahmen, jetzt)

    def _schreibe(self, rahmen: bytes, jetzt: float) -> bool:
        self._letzt, self._letzt_zeit = rahmen, jetzt
        try:
            self.schreiber.schreibe(rahmen)
        except Exception as e:  # noqa: BLE001 - der Ring darf die Box nie anhalten
            if not self._gestoert:
                self._gestoert = True
                logge("led", "WARNING", "spi", "schreiben_fehlgeschlagen", daten={"detail": repr(e)[:200]})
            return False
        if self._gestoert:
            self._gestoert = False
            logge("led", "INFO", "spi", "wieder_gut")
        return True

    def schliesse(self) -> None:
        """Dunkles Bild senden und das Gerät zumachen (beim Beenden des Dienstes). Zweimal aufrufen ist harmlos."""
        if self._zu:
            return
        if self.schreiber.braucht_rahmen:
            self._schreibe(ring_fuer(AUS, 0.0).apa102_rahmen(), self._mono())
        self._zu = True
        self.schreiber.schliesse()


def schreiber_aus_konfig(k: LedKonfig) -> RahmenSchreiber:
    """``[led] treiber``: ``sim`` (Vorgabe) oder ``spi``."""
    if k.treiber == "spi":
        return SpiRahmen(k.spi_geraet, k.spi_takt_hz)
    return SimRahmen()
