"""HW5: Der Dienst prüft die PiSugar-Einstellungen beim Start und setzt sie, wenn sie abweichen (``power.py``).

Soll: Anti-Mistouch aus (ein kurzer Druck schaltet ein), Einschalten bei Strom an (Plan 3.18 R8). ``button_enable`` gehört nicht dazu (CR-R2).
"""

from __future__ import annotations

import asyncio

import pytest
from test_power import AttrappePiSugar, Sammler

from tobibox import config as konfig_modul
from tobibox.config import StromKonfig
from tobibox.net import Zeitquelle
from tobibox.power import (
    PISUGAR_SOLL,
    PiSugarFehler,
    PiSugarStrom,
    Power,
    SimStrom,
    parse_wert,
)

BASIS = {"pfade": {"zustand": "/tmp/z", "medien": "/tmp/m"}}


def mk(sim: SimStrom | None = None, soll=PISUGAR_SOLL):
    sim = sim or SimStrom(akku=50, lader=False)
    return Power(sim, Sammler(), Zeitquelle(), einstellungen=soll), sim


# --- Soll ------------------------------------------------------------------------------------------------------------------


def test_das_soll_stimmt_mit_dem_plan_ueberein():
    assert PISUGAR_SOLL == {"anti_mistouch": False, "auto_power_on": True}


# --- Power gegen den Sim-Treiber ---------------------------------------------------------------------------------------------


async def test_start_setzt_abweichende_einstellungen(protokoll):
    p, sim = mk()  # SimStrom: Werkszustand (Anti-Mistouch an, Rest aus)
    await p.start()
    assert sim.einstellungen == PISUGAR_SOLL
    assert sorted(sim.einstellungen_gesetzt) == sorted(PISUGAR_SOLL.items())
    zeilen = protokoll.finde("einstellung", baustein="power")
    assert {z["ergebnis"] for z in zeilen} == {"gesetzt"}


async def test_start_fasst_passende_einstellungen_nicht_an(protokoll):
    sim = SimStrom(akku=50, lader=False)
    sim.einstellungen = dict(PISUGAR_SOLL)
    p, _ = mk(sim)
    await p.start()
    assert sim.einstellungen_gesetzt == []
    assert protokoll.finde("einstellung", baustein="power") == []


async def test_nur_die_abweichende_wird_gesetzt():
    sim = SimStrom(akku=50, lader=False)
    sim.einstellungen = {**PISUGAR_SOLL, "auto_power_on": False}
    p, _ = mk(sim)
    await p.start()
    assert sim.einstellungen_gesetzt == [("auto_power_on", True)]


async def test_unbekannter_ist_wert_wird_gesetzt():
    sim = SimStrom(akku=50, lader=False)
    sim.einstellungen = {k: None for k in PISUGAR_SOLL}  # Antwort nicht lesbar
    p, _ = mk(sim)
    await p.start()
    assert sim.einstellungen == PISUGAR_SOLL


async def test_ohne_soll_passiert_nichts():
    p, sim = mk(soll=None)
    await p.start()
    assert sim.einstellungen_gesetzt == []


async def test_fehler_blockieren_den_start_nicht(protokoll):
    sim = SimStrom(akku=50, lader=False)
    sim.einstellung_fehler = True
    p, _ = mk(sim)
    neu = await p.start()  # kein Raise, die Messung läuft
    assert neu  # Akku und Lader wurden gemeldet
    zeilen = protokoll.finde("einstellung", baustein="power")
    assert zeilen and all(z["ebene"] == "WARNING" for z in zeilen)


async def test_setzen_ohne_wirkung_wird_gemeldet(protokoll):
    sim = SimStrom(akku=50, lader=False)
    sim.einstellung_ohne_wirkung = True  # der „Server“ antwortet done, behält den Wert aber nicht
    p, _ = mk(sim)
    await p.start()
    assert any(z["ergebnis"] == "wirkt_nicht" and z["ebene"] == "WARNING" for z in protokoll.finde("einstellung", baustein="power"))


async def test_pruefung_wird_wiederholt_wenn_der_server_beim_start_fehlte():
    """``pisugar-server`` kann beim Start des Dienstes noch nicht lauschen: die nächste Messung versucht es noch einmal."""
    sim = SimStrom(akku=50, lader=False)
    sim.einstellung_fehler = True
    p, _ = mk(sim)
    await p.start()
    assert sim.einstellungen != PISUGAR_SOLL
    sim.einstellung_fehler = False
    await p.pruefe()
    assert sim.einstellungen == PISUGAR_SOLL
    gesetzt = len(sim.einstellungen_gesetzt)
    await p.pruefe()
    assert len(sim.einstellungen_gesetzt) == gesetzt  # erledigt: nicht mehr


async def test_wiederholung_hat_eine_obergrenze():
    sim = SimStrom(akku=50, lader=False)
    sim.einstellung_fehler = True
    p, _ = mk(sim)
    await p.start()
    for _ in range(200):
        await p.pruefe()
    assert p.intervall_s == 2.0 and sim.einstellung_versuche == 50  # begrenzt: mindestens 100 s Versuche, im 2-s-Takt 50 (B-216)
    sim2 = SimStrom(akku=50, lader=False)
    sim2.einstellung_fehler = True
    p2 = Power(sim2, Sammler(), Zeitquelle(), einstellungen=PISUGAR_SOLL, intervall_s=10.0)
    await p2.start()
    for _ in range(50):
        await p2.pruefe()
    assert sim2.einstellung_versuche == 10  # wie bisher im 10-s-Takt (EINSTELLUNG_VERSUCHE_MAX)


# --- Konfiguration ---------------------------------------------------------------------------------------------------------


def test_konfiguration_vorgaben_und_schalter():
    k = konfig_modul.pruefe({**BASIS, "strom": {"quelle": "pisugar"}}).strom
    assert k.pisugar_einstellungen is True and k.auto_power_on is True
    k = konfig_modul.pruefe({**BASIS, "strom": {"quelle": "pisugar", "pisugar_einstellungen": False, "auto_power_on": False}}).strom
    assert k.pisugar_einstellungen is False and k.auto_power_on is False
    for falsch in ("ja", 1, None):
        with pytest.raises(konfig_modul.KonfigFehler):
            konfig_modul.pruefe({**BASIS, "strom": {"quelle": "pisugar", "auto_power_on": falsch}})
        with pytest.raises(konfig_modul.KonfigFehler):
            konfig_modul.pruefe({**BASIS, "strom": {"quelle": "pisugar", "pisugar_einstellungen": falsch}})


def test_aus_konfig_pisugar_bekommt_das_soll_mit_dem_wert_aus_der_konfiguration():
    p = Power.aus_konfig(StromKonfig(quelle="pisugar", auto_power_on=False))
    assert p.einstellungen == {**PISUGAR_SOLL, "auto_power_on": False}
    assert Power.aus_konfig(StromKonfig(quelle="pisugar", pisugar_einstellungen=False)).einstellungen is None


def test_aus_konfig_sim_fasst_nichts_an():
    assert Power.aus_konfig(StromKonfig(quelle="sim")).einstellungen is None


# --- PiSugar-Treiber gegen die Attrappe des pisugar-server -------------------------------------------------------------------

LESEN = {
    "get anti_mistouch": "anti_mistouch: true",
    "get auto_power_on": "auto_power_on: false",
}


async def test_pisugar_liest_und_setzt_mit_den_richtigen_befehlen():
    antworten = {
        **LESEN,
        "set_anti_mistouch false": "set_anti_mistouch: done",
        "set_auto_power_on true": "set_auto_power_on: done",
    }
    async with AttrappePiSugar(antworten) as srv:
        t = PiSugarStrom("127.0.0.1", srv.port, ("true",))
        assert await t.einstellung_lesen("anti_mistouch") is True
        assert await t.einstellung_lesen("auto_power_on") is False
        await t.einstellung_setzen("anti_mistouch", False)
        await t.einstellung_setzen("auto_power_on", True)
    assert srv.fragen[2:] == [
        "set_anti_mistouch false",
        "set_auto_power_on true",
    ]


async def test_pisugar_unlesbare_antwort_ist_unbekannt_und_falsche_bestaetigung_ein_fehler():
    async with AttrappePiSugar({"get anti_mistouch": "anti_mistouch: vielleicht", "set_anti_mistouch false": "set_anti_mistouch: error"}) as srv:
        t = PiSugarStrom("127.0.0.1", srv.port, ("true",))
        assert await t.einstellung_lesen("anti_mistouch") is None
        with pytest.raises(PiSugarFehler):
            await t.einstellung_setzen("anti_mistouch", False)


async def test_pisugar_unbekannter_name_ist_ein_fehler():
    t = PiSugarStrom("127.0.0.1", 1, ("true",))
    with pytest.raises(KeyError):
        await t.einstellung_lesen("gibt_es_nicht")


async def test_start_gegen_den_attrappe_server_setzt_beide():
    stand = dict(LESEN)
    antworten = {
        **stand,
        "set_anti_mistouch false": "set_anti_mistouch: done",
        "set_auto_power_on true": "set_auto_power_on: done",
    }
    async with AttrappePiSugar(antworten) as srv:
        t = PiSugarStrom("127.0.0.1", srv.port, ("true",))
        p = Power(t, Sammler(), Zeitquelle(), einstellungen=PISUGAR_SOLL)
        await p.start()
    sets = [f for f in srv.fragen if f.startswith("set_")]
    assert sorted(sets) == sorted(["set_anti_mistouch false", "set_auto_power_on true"])
    assert asyncio  # (Modul bleibt importiert)


# --- Befunde des Code-Reviews (CR-R1, CR-R2, CR-R3) --------------------------------------------------------------------------


def test_cr_r1_antwortwert_ist_das_letzte_wort():
    """Echte Antwort auf ``get button_enable single`` ist ``button_enable: single true`` (``cmds.rs``): der Wert steht hinten."""
    assert parse_wert("single true") is True
    assert parse_wert("long false") is False
    assert parse_wert("true") is True and parse_wert("0") is False
    assert parse_wert("vielleicht") is None and parse_wert("") is None


def test_cr_r2_keine_tasteneinstellung_im_soll():
    assert not any(n.startswith("taste") for n in PISUGAR_SOLL)
    assert not any(n.startswith("taste") for n in PiSugarStrom._EINSTELLUNGEN)


async def test_cr_r3_i2c_nicht_verbunden_beim_setzen_ist_ein_fehler():
    """Der Server speichert zuerst die Konfiguration und antwortet dann ``I2C not connected``: nicht erledigt."""
    antworten = {**LESEN, "set_anti_mistouch false": "I2C not connected"}
    async with AttrappePiSugar(antworten) as srv:
        t = PiSugarStrom("127.0.0.1", srv.port, ("true",))
        with pytest.raises(PiSugarFehler):
            await t.einstellung_setzen("anti_mistouch", False)


async def test_cr_r3_nach_fehler_beim_setzen_wird_erneut_gesetzt_auch_wenn_das_gegenlesen_passt(protokoll):
    """Das Lesen zeigt nur die Konfiguration des Servers. Ist das Setzen gescheitert, gilt der Wert erst nach einem erfolgreichen Setzen."""
    sim = SimStrom(akku=50, lader=False)
    sim.einstellungen = {**PISUGAR_SOLL, "auto_power_on": False}
    sim.setzen_speichert_dann_fehler = True  # Konfiguration gespeichert, Chip nicht erreicht
    p, _ = mk(sim)
    await p.start()
    assert sim.einstellungen["auto_power_on"] is True  # Gegenlesen würde jetzt passen
    sim.setzen_speichert_dann_fehler = False
    await p.pruefe()
    assert sim.einstellungen_gesetzt == [("auto_power_on", True), ("auto_power_on", True)]
    gesetzt = len(sim.einstellungen_gesetzt)
    await p.pruefe()
    assert len(sim.einstellungen_gesetzt) == gesetzt  # jetzt erledigt
