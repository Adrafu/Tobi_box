"""B-217: Die Box stellt die PiSugar-RTC, sobald die Systemzeit über NTP sicher ist und die RTC abweicht (``power.py``)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from test_power import AttrappePiSugar, Sammler

from tobibox import config as konfig_modul
from tobibox.config import StromKonfig
from tobibox.net import Zeitquelle
from tobibox.power import PiSugarFehler, PiSugarStrom, Power, SimStrom

JETZT = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
BASIS = {"pfade": {"zustand": "/tmp/z", "medien": "/tmp/m"}}


class RtcTreiber(SimStrom):
    """``SimStrom`` mit PiSugar-Verhalten der RTC: lesen, stellen zählen, Fehler einstellbar."""

    def __init__(self, rtc: datetime | None, fehler: Exception | None = None) -> None:
        super().__init__(akku=50, lader=True, rtc=rtc)
        self.gestellt = 0
        self.lese_fehler: Exception | None = None
        self.stell_fehler = fehler

    async def rtc(self):
        if self.lese_fehler is not None:
            raise self.lese_fehler
        return self._rtc

    async def rtc_aus_uhr_setzen(self) -> None:
        self.gestellt += 1
        if self.stell_fehler is not None:
            raise self.stell_fehler


def mk(rtc, *, rtc_stellen=True, ntp=True, **kw):
    t = RtcTreiber(rtc, **kw)
    z = Zeitquelle()
    if ntp:
        z.ntp(True)
    return Power(t, Sammler(), z, wanduhr=lambda: (JETZT.timestamp(), True), rtc_stellen=rtc_stellen), t, z


async def test_weicht_ab_stellt_einmal(protokoll):
    p, t, _ = mk(datetime(2022, 12, 24, tzinfo=timezone.utc))
    await p.start()
    await p.pruefe()
    await p.pruefe()
    assert t.gestellt == 1
    z = protokoll.finde("rtc", baustein="power")
    gestellt = [x for x in z if x["ergebnis"] == "gestellt"]
    assert len(gestellt) == 1 and "2022-12-24" in gestellt[0]["daten"]["alt"] and gestellt[0]["daten"]["abweichung_s"] > 5


async def test_kleine_abweichung_ist_in_ordnung(protokoll):
    p, t, _ = mk(JETZT + timedelta(seconds=3))
    await p.start()
    await p.pruefe()
    assert t.gestellt == 0


async def test_knapp_ueber_der_grenze_stellt():
    p, t, _ = mk(JETZT - timedelta(seconds=6))
    await p.start()
    assert t.gestellt == 1


async def test_unbrauchbare_rtc_wird_gestellt():
    p, t, _ = mk(None)
    await p.start()
    assert t.gestellt == 1


async def test_ohne_zeit_ok_aus_ntp_stellt_nicht():
    p, t, z = mk(datetime(2022, 12, 24, tzinfo=timezone.utc), ntp=False)
    await p.start()
    await p.pruefe()
    assert t.gestellt == 0
    z.rtc(True)  # nur die RTC: auch zeit_ok, aber nicht über NTP
    await p.pruefe()
    assert t.gestellt == 0
    z.ntp(True)  # jetzt über NTP: nachholen
    await p.pruefe()
    assert t.gestellt == 1


async def test_zweites_zeit_ok_im_selben_lauf_stellt_nicht_erneut():
    p, t, z = mk(datetime(2022, 12, 24, tzinfo=timezone.utc))
    await p.start()
    assert t.gestellt == 1
    z.ntp(False)
    z.ntp(True)
    await p.pruefe()
    assert t.gestellt == 1


async def test_stellfehler_ist_warnung_und_kein_neuer_versuch(protokoll):
    p, t, _ = mk(datetime(2022, 12, 24, tzinfo=timezone.utc), fehler=PiSugarFehler("I2C not connected"))
    await p.start()  # kein Absturz
    await p.pruefe()
    assert t.gestellt == 1
    z = [x for x in protokoll.finde("rtc", baustein="power") if x["ergebnis"] == "stellen_fehler"]
    assert len(z) == 1 and z[0]["ebene"] == "WARNING"


async def test_lesefehler_ist_warnung_und_stellt_nicht(protokoll):
    p2, t2, _ = mk(JETZT)
    t2.lese_fehler = PiSugarFehler("nicht erreichbar")
    await p2.pruefe()
    assert t2.gestellt == 0
    assert any(x["ebene"] == "WARNING" and x["ergebnis"] == "stellen_fehler" for x in protokoll.finde("rtc", baustein="power"))


async def test_notbremse_aus_tut_nichts():
    p, t, _ = mk(datetime(2022, 12, 24, tzinfo=timezone.utc), rtc_stellen=False)
    await p.start()
    await p.pruefe()
    assert t.gestellt == 0


async def test_sim_treiber_wird_nie_gestellt():
    sim = SimStrom(akku=50, lader=True, rtc=datetime(2022, 12, 24, tzinfo=timezone.utc))
    z = Zeitquelle()
    z.ntp(True)
    p = Power(sim, Sammler(), z, rtc_stellen=True)
    await p.start()  # kein ``rtc_aus_uhr_setzen`` am Treiber: nichts passiert, kein Fehler
    assert p._rtc_offen is True


def test_aus_konfig_nur_mit_pisugar():
    assert Power.aus_konfig(StromKonfig(quelle="sim")).rtc_stellen is False
    assert Power.aus_konfig(StromKonfig(quelle="pisugar")).rtc_stellen is True
    assert Power.aus_konfig(StromKonfig(quelle="pisugar", rtc_stellen=False)).rtc_stellen is False


def test_konfig_rtc_stellen():
    assert konfig_modul.pruefe({**BASIS, "strom": {"quelle": "pisugar"}}).strom.rtc_stellen is True
    assert konfig_modul.pruefe({**BASIS, "strom": {"quelle": "pisugar", "rtc_stellen": False}}).strom.rtc_stellen is False
    with pytest.raises(konfig_modul.KonfigFehler):
        konfig_modul.pruefe({**BASIS, "strom": {"quelle": "pisugar", "rtc_stellen": "ja"}})


async def test_pisugar_treiber_schickt_rtc_pi2rtc():
    async with AttrappePiSugar({"rtc_pi2rtc": "rtc_pi2rtc: done"}) as srv:
        await PiSugarStrom("127.0.0.1", srv.port, ("true",)).rtc_aus_uhr_setzen()
    assert srv.fragen == ["rtc_pi2rtc"]
    async with AttrappePiSugar({"rtc_pi2rtc": "rtc_pi2rtc: I2C not connected"}) as srv:
        with pytest.raises(PiSugarFehler):
            await PiSugarStrom("127.0.0.1", srv.port, ("true",)).rtc_aus_uhr_setzen()
