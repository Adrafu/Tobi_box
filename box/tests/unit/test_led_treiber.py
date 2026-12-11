"""APA102-Treiber am Pi über SPI0 (``led_treiber.py``): Rahmen schreiben, nur bei Änderung, ohne Gerät weiter ohne Ring."""

from __future__ import annotations

import sys

import pytest

from tobibox import config as konfig_modul
from tobibox import led
from tobibox.led import LedLogik, ring_fuer
from tobibox.led_treiber import (
    AttrappeRahmen,
    RingAusgabe,
    SimRahmen,
    SpiRahmen,
    _spidev_oeffnen,
    schreiber_aus_konfig,
)

BASIS = {"pfade": {"zustand": "/tmp/z", "medien": "/tmp/m"}}


class Uhr:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


class FakeSpi:
    """Wie ``spidev.SpiDev``: ``open``, ``max_speed_hz``, ``mode``, ``writebytes2``, ``close``."""

    def __init__(self) -> None:
        self.geoeffnet: tuple[int, int] | None = None
        self.max_speed_hz = 0
        self.mode = -1
        self.gesendet: list[bytes] = []
        self.zu = False
        self.schreib_fehler: Exception | None = None

    def open(self, bus: int, geraet: int) -> None:
        self.geoeffnet = (bus, geraet)

    def writebytes2(self, daten) -> None:
        if self.schreib_fehler is not None:
            raise self.schreib_fehler
        self.gesendet.append(bytes(daten))

    def close(self) -> None:
        self.zu = True


def fake_oeffner(spi: FakeSpi):
    def oeffne(bus: int, geraet: int, takt_hz: int):
        spi.open(bus, geraet)
        spi.max_speed_hz = takt_hz
        spi.mode = 0
        return spi

    return oeffne


# --- RingAusgabe: nur bei Änderung ---------------------------------------------------------------------------------------


def test_schreibt_den_rahmen_von_apa102_rahmen():
    a = AttrappeRahmen()
    r = ring_fuer(led.LAEUFT, 0.0)
    RingAusgabe(a, Uhr()).zeige(r)
    assert a.rahmen == [r.apa102_rahmen()]


def test_schreibt_nur_bei_aenderung():
    a, uhr = AttrappeRahmen(), Uhr()
    aus = RingAusgabe(a, uhr)
    pause = ring_fuer(led.PAUSE, 0.0)
    assert aus.zeige(pause) is True
    uhr.t += 0.1
    assert aus.zeige(pause) is False
    assert aus.zeige(ring_fuer(led.PAUSE, 5.0)) is False  # gleiches Bild
    uhr.t += 0.1
    assert aus.zeige(ring_fuer(led.LAEUFT, 0.0)) is True
    assert len(a.rahmen) == 2


def test_frischt_ein_unveraendertes_bild_nach_der_frist_auf():
    """Der Ring kann später Strom bekommen (Schalter des Wächters): ein stilles Bild wird nach ``AUFFRISCHEN_S`` erneut gesendet."""
    a, uhr = AttrappeRahmen(), Uhr()
    aus = RingAusgabe(a, uhr, auffrischen_s=2.0)
    r = ring_fuer(led.PAUSE, 0.0)
    aus.zeige(r)
    uhr.t += 1.9
    assert aus.zeige(r) is False
    uhr.t += 0.2
    assert aus.zeige(r) is True
    assert len(a.rahmen) == 2


def test_sim_rechnet_keinen_rahmen_und_schreibt_nichts():
    s = SimRahmen()
    aus = RingAusgabe(s, Uhr())
    assert aus.zeige(ring_fuer(led.LAEUFT, 0.0)) is False
    assert s.braucht_rahmen is False


def test_schliesse_schreibt_das_dunkle_bild_und_schliesst():
    a = AttrappeRahmen()
    aus = RingAusgabe(a, Uhr())
    aus.zeige(ring_fuer(led.LAEUFT, 0.0))
    aus.schliesse()
    assert a.rahmen[-1] == ring_fuer(led.AUS, 0.0).apa102_rahmen()
    assert a.geschlossen is True
    aus.schliesse()  # zweimal ist harmlos
    assert len(a.rahmen) == 2


def test_fehler_beim_schreiben_halten_die_box_nicht_an(protokoll):
    class Kaputt(AttrappeRahmen):
        def schreibe(self, rahmen: bytes) -> None:
            raise OSError("Bus weg")

    aus = RingAusgabe(Kaputt(), Uhr())
    assert aus.zeige(ring_fuer(led.LAEUFT, 0.0)) is False  # kein Raise
    assert aus.zeige(ring_fuer(led.PAUSE, 0.0)) is False
    zeilen = protokoll.finde("spi", baustein="led")
    assert len(zeilen) == 1 and zeilen[0]["ebene"] == "WARNING"  # nur einmal je Störung, kein Dauerfeuer


def test_der_ring_aus_der_logik_laeuft_durch(protokoll):
    a, uhr = AttrappeRahmen(), Uhr()
    aus = RingAusgabe(a, uhr)
    logik = LedLogik()
    for i in range(5):
        aus.zeige(logik.ring(float(i)))
    assert a.rahmen and all(len(r) == len(a.rahmen[0]) for r in a.rahmen)


# --- SpiRahmen --------------------------------------------------------------------------------------------------------------


def test_spi_oeffnet_beim_ersten_schreiben_mit_bus_geraet_und_takt():
    spi = FakeSpi()
    s = SpiRahmen("/dev/spidev0.0", 1_000_000, oeffne=fake_oeffner(spi))
    assert spi.geoeffnet is None  # noch nichts geöffnet (Import und Gerät erst bei Benutzung)
    s.schreibe(b"\x00\x01")
    assert spi.geoeffnet == (0, 0) and spi.max_speed_hz == 1_000_000 and spi.mode == 0
    assert spi.gesendet == [b"\x00\x01"]
    s.schliesse()
    assert spi.zu is True


def test_spi_geraet_name_bestimmt_bus_und_geraet():
    spi = FakeSpi()
    SpiRahmen("/dev/spidev1.2", 500_000, oeffne=fake_oeffner(spi)).schreibe(b"x")
    assert spi.geoeffnet == (1, 2)


def test_spi_ohne_modul_warnt_einmal_und_laeuft_ohne_ring(protokoll, monkeypatch):
    monkeypatch.setitem(sys.modules, "spidev", None)  # ``import spidev`` -> ImportError
    s = SpiRahmen("/dev/spidev0.0", 1_000_000)
    s.schreibe(b"a")
    s.schreibe(b"b")  # kein Raise, keine zweite Warnung
    zeilen = protokoll.finde("spi", baustein="led")
    assert len(zeilen) == 1
    assert zeilen[0]["ebene"] == "WARNING" and zeilen[0]["ergebnis"] == "nicht_verfuegbar"
    s.schliesse()


def test_spi_ohne_geraet_warnt_einmal_und_laeuft_ohne_ring(protokoll):
    def oeffne(bus, geraet, takt):
        raise FileNotFoundError("/dev/spidev0.0")

    s = SpiRahmen("/dev/spidev0.0", 1_000_000, oeffne=oeffne)
    s.schreibe(b"a")
    s.schreibe(b"b")
    zeilen = protokoll.finde("spi", baustein="led")
    assert len(zeilen) == 1 and zeilen[0]["ebene"] == "WARNING"


def test_cr_r7_oeffnen_scheitert_spaeter_erneut_versuchen_ohne_neue_warnung(protokoll):
    spi = FakeSpi()
    uhr = Uhr()
    fehler: list[Exception] = [FileNotFoundError("/dev/spidev0.0")]
    gut = fake_oeffner(spi)

    def oeffne(bus, geraet, takt):
        if fehler:
            raise fehler[0]
        return gut(bus, geraet, takt)

    s = SpiRahmen("/dev/spidev0.0", 1_000_000, oeffne=oeffne, mono=uhr)
    s.schreibe(b"a")
    uhr.t += 5
    s.schreibe(b"b")  # zu früh: kein neuer Versuch
    assert spi.geoeffnet is None
    uhr.t += 60
    s.schreibe(b"c")  # noch kaputt: neuer Versuch, aber keine zweite Zeile
    uhr.t += 60
    fehler.clear()
    s.schreibe(b"d")  # Gerät ist da
    assert spi.gesendet == [b"d"]
    zeilen = protokoll.finde("spi", baustein="led")
    assert [z["ergebnis"] for z in zeilen] == ["nicht_verfuegbar", "geoeffnet"]


def test_cr_r7_fehlendes_modul_wird_nicht_wiederholt(monkeypatch):
    monkeypatch.setitem(sys.modules, "spidev", None)
    versuche = []
    uhr = Uhr()
    s = SpiRahmen("/dev/spidev0.0", 1_000_000, mono=uhr)
    s.schreibe(b"a")
    s._oeffne = lambda *a: versuche.append(a)  # ein zweiter Versuch würde hier landen
    uhr.t += 1000
    s.schreibe(b"b")
    assert versuche == []


def test_cr_r7_halb_geoeffnetes_geraet_wird_geschlossen(monkeypatch):
    import types

    class Kaputt(FakeSpi):
        def __setattr__(self, k, v):
            if k == "max_speed_hz" and v:
                raise OSError("EINVAL")
            super().__setattr__(k, v)

    spi = Kaputt()
    monkeypatch.setitem(sys.modules, "spidev", types.SimpleNamespace(SpiDev=lambda: spi))
    with pytest.raises(OSError):
        _spidev_oeffnen(0, 0, 1_000_000)
    assert spi.zu is True


def test_spi_schreibfehler_wird_gemeldet_und_beim_naechsten_mal_erneut_versucht(protokoll):
    spi = FakeSpi()
    s = SpiRahmen("/dev/spidev0.0", 1_000_000, oeffne=fake_oeffner(spi))
    s.schreibe(b"a")
    spi.schreib_fehler = OSError("EIO")
    with pytest.raises(OSError):
        s.schreibe(b"b")  # ``RingAusgabe`` fängt das und protokolliert
    spi.schreib_fehler = None
    s.schreibe(b"c")
    assert spi.gesendet == [b"a", b"c"]


def test_spi_mit_echtem_modul_am_mac_ist_ohne_ring(protokoll):
    """Auf dem Mac gibt es weder ``spidev`` noch ``/dev/spidev0.0``: Warnung, weiter."""
    s = SpiRahmen("/dev/spidev0.0", 1_000_000)
    s.schreibe(b"a")
    assert protokoll.finde("spi", baustein="led")


# --- Konfiguration ------------------------------------------------------------------------------------------------------------


def test_konfiguration_vorgabe_ist_sim():
    k = konfig_modul.pruefe(BASIS)
    assert k.led.treiber == "sim" and k.led.spi_takt_hz == 1_000_000 and k.led.spi_geraet == "/dev/spidev0.0"
    assert isinstance(schreiber_aus_konfig(k.led), SimRahmen)


def test_konfiguration_spi():
    k = konfig_modul.pruefe({**BASIS, "led": {"treiber": "spi", "spi_takt_hz": 2_000_000, "spi_geraet": "/dev/spidev0.1"}})
    s = schreiber_aus_konfig(k.led)
    assert isinstance(s, SpiRahmen) and s.takt_hz == 2_000_000 and s.geraet == "/dev/spidev0.1"


@pytest.mark.parametrize(
    "led_abschnitt",
    [
        {"treiber": "i2c"},
        {"treiber": "spi", "spi_takt_hz": 0},
        {"treiber": "spi", "spi_takt_hz": 50_000_000},
        {"treiber": "spi", "spi_takt_hz": "schnell"},
        {"treiber": "spi", "spi_geraet": "/etc/passwd"},
        {"treiber": "spi", "spi_geraet": "spidev0.0"},
    ],
)
def test_konfiguration_lehnt_falsches_ab(led_abschnitt):
    with pytest.raises(konfig_modul.KonfigFehler):
        konfig_modul.pruefe({**BASIS, "led": led_abschnitt})


# --- Verdrahtung in der App -----------------------------------------------------------------------------------------------------


def test_app_vorgabe_ist_sim_und_spi_wird_aus_der_konfiguration_gebaut(tmp_path, kurz, monkeypatch):
    from fixtures.dienst import baue_dienst

    d = baue_dienst(tmp_path, kurz, monkeypatch)
    assert isinstance(d.app.ring_ausgabe.schreiber, SimRahmen)


def test_app_zeigt_den_ring_ueber_den_treiber_und_schliesst_dunkel(tmp_path, kurz, monkeypatch):
    from fixtures.dienst import baue_dienst

    d = baue_dienst(tmp_path, kurz, monkeypatch, '[led]\ntreiber = "spi"\nspi_takt_hz = 2000000\n')
    assert isinstance(d.app.ring_ausgabe.schreiber, SpiRahmen) and d.app.ring_ausgabe.schreiber.takt_hz == 2_000_000
    a = AttrappeRahmen()
    d.app.ring_ausgabe = RingAusgabe(a)
    d.app._zeige_ring()
    assert len(a.rahmen) == 1
    d.app.ring_ausgabe.schliesse()
    assert a.rahmen[-1] == ring_fuer(led.AUS, 0.0).apa102_rahmen() and a.geschlossen


def test_pi_beispielkonfiguration_laedt_und_bleibt_bei_sim():
    from pathlib import Path

    k = konfig_modul.lade(Path(__file__).resolve().parents[2] / "config" / "tobibox.pi.example.toml")
    assert k.led.treiber == "sim"
    assert k.strom.pisugar_einstellungen is True and k.strom.auto_power_on is True


async def test_cr_r6_dunkles_ringbild_gleich_nach_dem_abbruch_der_aufgaben_vor_den_langsamen_schritten(tmp_path, kurz, monkeypatch):
    """CR-R6: Das letzte Bild darf nicht stehen bleiben, solange ``pausiere_hart`` oder ``player.stop`` noch bis zu ihrer Frist laufen (oder hängen)."""
    from fixtures.dienst import baue_dienst

    d = baue_dienst(tmp_path, kurz, monkeypatch)
    reihenfolge: list[str] = []

    class Spion:
        def schliesse(self):
            reihenfolge.append("ring")

    def zeichne(name):
        async def f(*a, **k):
            reihenfolge.append(name)
        return f

    d.app.ring_ausgabe = Spion()
    monkeypatch.setattr(d.app.player, "pausiere_hart", zeichne("pausiere_hart"))
    monkeypatch.setattr(d.app.player, "stop", zeichne("player.stop"))
    monkeypatch.setattr(d.app.toene, "stop", zeichne("toene.stop"))
    monkeypatch.setattr(d.app.sim, "stop", zeichne("sim.stop"))
    monkeypatch.setattr(d.app.leser, "stop", zeichne("leser.stop"))
    await d.app._raeume_auf()
    assert reihenfolge[0] == "ring" and reihenfolge.count("ring") == 1
    assert reihenfolge.index("ring") < reihenfolge.index("pausiere_hart") < reihenfolge.index("leser.stop")
