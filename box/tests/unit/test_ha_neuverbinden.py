"""P4-B1: Kommt das Netz zurück, bricht ``ha`` die laufende Wartepause ab und verbindet sofort neu (ohne Broker)."""

from __future__ import annotations

import threading
import time

import pytest

from tobibox import ha
from tobibox.config import MqttKonfig
from tobibox.ha import PahoKlient


class _FalscherPaho:
    """Stand-in für ``paho.mqtt.client.Client``: ``connect`` schlägt immer fehl und zählt die Versuche."""

    def __init__(self) -> None:
        self.versuche = 0
        self.zeiten: list[float] = []
        self.versuch = threading.Event()

    def connect(self, *a, **kw):
        self.versuche += 1
        self.zeiten.append(time.monotonic())
        self.versuch.set()
        raise OSError("kein Netz")

    def loop_start(self): ...
    def loop_stop(self): ...
    def disconnect(self): ...


@pytest.fixture
def klient(monkeypatch):
    monkeypatch.setattr(ha, "WARTEZEITEN_S", (30, 30))  # so lang, dass nur das Wecken einen Versuch auslösen kann
    journal: list[tuple] = []
    monkeypatch.setattr(ha, "logge", lambda *a, **kw: journal.append((a, kw)))
    k = PahoKlient(MqttKonfig("box1", "localhost"), "tobibox/box1/online")
    k._c = _FalscherPaho()
    k.journal = journal
    yield k
    k.stoppen()


def _warte(bedingung, frist=2.0):
    ende = time.monotonic() + frist
    while time.monotonic() < ende:
        if bedingung():
            return True
        time.sleep(0.01)
    return False


def _wartet(k) -> bool:
    return _warte(lambda: k._wartet)


def test_netz_zurueck_bricht_die_pause_ab_und_verbindet_sofort(klient):
    klient.starten()
    assert klient._c.versuch.wait(2) and _wartet(klient)
    assert klient._c.versuche == 1
    klient.netz_geaendert("hotspot")
    assert _warte(lambda: klient._c.versuche == 2), "kein sofortiger Versuch"
    assert klient._c.zeiten[1] - klient._c.zeiten[0] < 2
    sofort = [(a, kw) for a, kw in klient.journal if a[2:4] == ("neu_verbinden", "sofort")]
    assert len(sofort) == 1 and sofort[0][1]["daten"]["grund"] == "netz"


def test_pause_beginnt_danach_wieder_von_vorn(klient):
    klient.starten()
    assert _wartet(klient)
    assert _warte(lambda: klient._stufe >= 1)
    klient._stufe = 3  # die wachsende Pause war schon weit
    klient.netz_geaendert("home")
    assert _warte(lambda: klient._c.versuche == 2)
    assert _wartet(klient)
    waits = [kw["daten"]["sekunden"] for a, kw in klient.journal if a[2:4] == ("neu_verbinden", "wartet")]
    assert waits[-1] == 30 and klient._stufe == 1  # Stufe 0 -> erneute Wartezeit der ersten Stufe, danach Stufe 1


def test_offline_weckt_nicht(klient):
    klient.starten()
    assert _wartet(klient)
    klient.netz_geaendert("offline")
    time.sleep(0.4)
    assert klient._c.versuche == 1


def test_flattern_ein_versuch_je_netzwechsel(klient):
    klient.starten()
    assert _wartet(klient)
    klient.netz_geaendert("home")  # weckt
    klient.netz_geaendert("hotspot")  # im selben Atemzug: der Versuch läuft noch oder die nächste Pause hat nicht begonnen
    klient.netz_geaendert("home")
    time.sleep(0.5)
    assert klient._c.versuche <= 3  # nie ein Sturm: höchstens ein Versuch je Wechsel
    assert klient._c.versuche >= 2


def test_nicht_doppelt_verbinden_wenn_verbunden(klient):
    klient._verbunden = True  # schon verbunden: nichts zu wecken
    klient.netz_geaendert("home")
    assert not klient._wecken.is_set()


def test_herunterfahren_in_der_pause(klient):
    klient.starten()
    assert _wartet(klient)
    t0 = time.monotonic()
    klient.stoppen()
    assert time.monotonic() - t0 < 2
    assert klient._c.versuche == 1


def test_ha_reicht_netzwechsel_an_den_klienten(tmp_path):
    from fixtures.ha_fake import Aufbau

    a = Aufbau(tmp_path)
    gemeldet: list[str] = []
    a.klient.netz_geaendert = gemeldet.append
    a.ha.netz_klasse("home")
    assert gemeldet == ["home"]
