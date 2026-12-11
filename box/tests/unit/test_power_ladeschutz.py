"""``power`` und der Ladeschutz: Ist lesen, setzen, Rückzug, Notregel, Notbremse (Design ``akku-ladeschutz.md`` 4.1, 4.3, 4.6, 9)."""

from __future__ import annotations

import json

import pytest

from tobibox import events as ev
from tobibox import power as pm
from tobibox.config import StromKonfig
from tobibox.ladeschutz import Ladeschutz
from tobibox.net import Zeitquelle
from tobibox.power import PiSugarFehler, PiSugarStrom, Power, SimStrom
from test_power import AttrappePiSugar  # noqa: I001  (dieselbe Attrappe des pisugar-server)


class Takt:
    """Monotone Zeit und Wanduhr der Tests."""

    def __init__(self) -> None:
        self.mono = 1000.0
        self.wall = 1_764_700_000.0
        self.ok = True

    def vor(self, s: float) -> None:
        self.mono += s
        self.wall += s


class Log:
    def __init__(self) -> None:
        self.zeilen: list[tuple[str, str, str, dict]] = []

    def __call__(self, baustein, ebene, ereignis, ergebnis="ok", vorgang=None, *, meldung=None, sim=False, zeitquelle=None, daten=None):
        self.zeilen.append((ebene, ereignis, ergebnis, dict(daten or {})))

    def ergebnisse(self, ereignis: str = "ladeschutz") -> list[str]:
        return [e for _, ev_, e, _ in self.zeilen if ev_ == ereignis]

    def daten(self, ergebnis: str) -> list[dict]:
        return [d for _, _, e, d in self.zeilen if e == ergebnis]


class Aufbau:
    def __init__(self, tmp_path, akku=50, lader=True, ist=False, aktiv=True, **kw) -> None:
        self.t = Takt()
        self.sim = SimStrom(akku, lader)
        self.sim.setze(ladeschutz=ist)
        self.ls = Ladeschutz(tmp_path / "vorgaben.json", zeit=lambda: (self.t.wall, self.t.ok))
        self.aus: list[ev.Ereignis] = []
        kw.setdefault("intervall_s", 10.0)  # die Tests zählen Messungen im 10-s-Takt (Vorgabe seit B-216: 2 s, siehe die Tests am Ende)
        self.p = Power(
            self.sim, self.aus.append, Zeitquelle(), mono=lambda: self.t.mono, ladeschutz=self.ls, ladeschutz_aktiv=aktiv,
            wanduhr=lambda: (self.t.wall, self.t.ok), **kw,
        )
        self.rufe = 0
        self.p.bei_ladeschutz = self._ruf

    def _ruf(self) -> None:
        self.rufe += 1

    async def schritt(self, s: float = 10.0) -> list[ev.Ereignis]:
        self.t.vor(s)
        return await self.p.pruefe()

    def soll(self, soll: str, bis=None) -> bool:
        d: dict = {"v": 1, "ladeschutz": {"soll": soll}}
        if bis is not None:
            d["ladeschutz"]["bis"] = bis
        return self.ls.nachricht(json.dumps(d))


@pytest.fixture
def log(monkeypatch) -> Log:
    z = Log()
    monkeypatch.setattr(pm, "logge", z)
    return z


@pytest.fixture
def a(tmp_path, log) -> Aufbau:
    return Aufbau(tmp_path)


# --- Setzen und prüfen (4.3) -----------------------------------------------------------------------------------------------


async def test_start_ist_aus_soll_an_genau_ein_setzen(a, log):
    await a.p.start()
    assert a.sim.ladeschutz_gesetzt == [True]
    assert a.ls.ist is True
    for _ in range(3):
        await a.schritt()
    assert a.sim.ladeschutz_gesetzt == [True]  # kein zweites Setzen, solange das Ist stimmt
    assert log.daten("gesetzt") == [{"soll": "an", "an": True, "ist_vorher": False, "grund": "start"}]


async def test_ist_stimmt_schon_nichts_zu_tun(tmp_path, log):
    a = Aufbau(tmp_path, ist=True)
    await a.p.start()
    await a.schritt()
    assert a.sim.ladeschutz_gesetzt == [] and log.ergebnisse() == []


async def test_neue_nachricht_wirkt_bei_der_naechsten_messung(a, log):
    await a.p.start()
    assert a.soll("aus")
    assert a.sim.ladeschutz_gesetzt == [True]  # noch nicht: kein eigener Sofort-Ausloeser
    await a.schritt()
    assert a.sim.ladeschutz_gesetzt == [True, False] and a.ls.ist is False
    assert log.daten("gesetzt")[-1] == {"soll": "aus", "an": False, "ist_vorher": True, "grund": "neu"}


async def test_verloren_nach_neustart_des_pisugar_wird_neu_gesetzt(a, log):
    await a.p.start()
    a.sim.setze(ladeschutz=False)  # sim power --ladeschutz aus
    await a.schritt()
    assert a.sim.ladeschutz_gesetzt == [True, True] and a.ls.ist is True
    assert log.daten("gesetzt")[-1]["grund"] == "verloren" and log.daten("gesetzt")[-1]["ist_vorher"] is False
    assert log.ergebnisse() == ["gesetzt", "gesetzt"]  # nur beim Wechsel, sonst nichts


async def test_aus_bis_schaltet_nach_ablauf_zurueck_auf_an(a):
    await a.p.start()
    assert a.soll("aus_bis", int(a.t.wall) + 100)
    await a.schritt()
    assert a.sim.ladeschutz_gesetzt == [True, False]
    await a.schritt(100)  # Ablauf mit sicherer Uhr
    assert a.sim.ladeschutz_gesetzt == [True, False, True] and a.ls.status()["abgelaufen"] is True


async def test_aus_bis_bei_unsicherer_uhr_bleibt_aus(a):
    await a.p.start()
    a.soll("aus_bis", int(a.t.wall) + 100)
    a.t.ok = False
    await a.schritt(500)
    assert a.sim.ladeschutz_gesetzt == [True, False]
    assert a.ls.ist is False


async def test_rueckzug_10s_30s_2min_dann_alle_10_minuten(a, log):
    """Das Ist bleibt nach dem Setzen falsch: erneut nach 10 s, 30 s, 2 min, danach alle 10 min."""

    async def ohne_wirkung(an: bool) -> None:
        a.sim.ladeschutz_gesetzt.append(an)  # der PiSugar „vergisst“ es

    a.sim.ladeschutz_setzen = ohne_wirkung  # type: ignore[method-assign]
    zeiten = []
    gesamt = 0
    for _ in range(1400):
        n = len(a.sim.ladeschutz_gesetzt)
        await (a.p.start() if gesamt == 0 else a.schritt(1.0))
        if len(a.sim.ladeschutz_gesetzt) > n:
            zeiten.append(gesamt)
        gesamt += 1
    assert zeiten == [0, 10, 40, 160, 760, 1360]
    assert log.ergebnisse() == ["gesetzt", "gescheitert"]  # je Störung nur einmal
    assert log.daten("gescheitert")[0]["was"] == "setzen"


async def test_rueckzug_endet_sobald_das_ist_stimmt_wieder_gut(a, log):
    wirkt = {"an": False}

    async def setzen(an: bool) -> None:
        a.sim.ladeschutz_gesetzt.append(an)
        if wirkt["an"]:
            a.sim._ladeschutz = an

    a.sim.ladeschutz_setzen = setzen  # type: ignore[method-assign]
    await a.p.start()
    await a.schritt()
    assert len(a.sim.ladeschutz_gesetzt) == 2 and log.ergebnisse() == ["gesetzt", "gescheitert"]
    wirkt["an"] = True
    await a.schritt(30)
    assert a.ls.ist is True
    assert log.ergebnisse() == ["gesetzt", "gescheitert"]  # erst drei Messungen in Folge beenden die Abweichung
    await a.schritt()
    assert log.ergebnisse() == ["gesetzt", "gescheitert"]
    await a.schritt()
    assert log.ergebnisse() == ["gesetzt", "gescheitert", "wieder_gut"]
    n = len(a.sim.ladeschutz_gesetzt)
    await a.schritt()
    assert len(a.sim.ladeschutz_gesetzt) == n


async def test_server_fehler_ist_wird_null_und_nur_eine_warnung(a, log):
    await a.p.start()
    a.sim.ladeschutz_fehler = True
    for _ in range(5):
        await a.schritt()
    assert a.ls.ist is None
    assert log.ergebnisse() == ["gesetzt", "gescheitert"]
    assert [z[0] for z in log.zeilen if z[2] == "gescheitert"] == ["WARNING"]
    a.sim.ladeschutz_fehler = False
    await a.schritt()
    assert a.ls.ist is True and log.ergebnisse()[-1] == "gescheitert"  # erst drei passende Messungen in Folge
    await a.schritt()
    await a.schritt()
    assert log.ergebnisse()[-1] == "wieder_gut"


async def test_setzen_scheitert_eine_warnung_je_stoerung(a, log):
    a.sim.ladeschutz_fehler = True
    await a.p.start()
    await a.schritt()
    assert a.ls.ist is None and a.sim.ladeschutz_gesetzt == []  # gelesen wird nicht, also kein Setzen
    assert log.ergebnisse() == ["gescheitert"]


async def test_lesen_ok_aber_setzen_scheitert(a, log):
    async def setzen(an: bool) -> None:
        raise PiSugarFehler("nope")

    a.sim.ladeschutz_setzen = setzen  # type: ignore[method-assign]
    await a.p.start()
    for _ in range(4):
        await a.schritt()
    assert log.ergebnisse() == ["gescheitert"]
    assert a.ls.ist is False  # unverändert gelesen


async def test_messfehler_des_servers_setzt_das_ist_auf_null(a, log):
    await a.p.start()
    assert a.ls.ist is True

    async def kaputt():
        raise PiSugarFehler("weg")

    a.sim.akku = kaputt  # type: ignore[method-assign]
    await a.schritt()
    assert a.ls.ist is None
    assert log.ergebnisse("messen") == ["fehler"]  # die bisherige Warnung bleibt


async def test_fehler_im_ladeschutz_haelt_den_tiefstand_nicht_auf(tmp_path, log):
    a = Aufbau(tmp_path, akku=5, lader=False)

    async def kaputt():
        raise RuntimeError("Ladeschutz kaputt")

    a.sim.ladeschutz_lesen = kaputt  # type: ignore[method-assign]
    neu = await a.p.start()
    assert ev.AkkuTiefstand() in neu
    assert any(z[1] == "ladeschutz" and z[2] == "fehler" and z[0] == "ERROR" for z in log.zeilen)


async def test_fehler_in_der_messung_des_ladeschutzes_haelt_den_tiefstand_nicht_auf(tmp_path, log):
    a = Aufbau(tmp_path, akku=5, lader=False)

    def kaputt(*args):
        raise RuntimeError("messung kaputt")

    a.ls.messung = kaputt  # type: ignore[method-assign]
    neu = await a.p.start()
    assert ev.AkkuTiefstand() in neu


async def test_notbremse_kein_befehl_ist_null_laedt_wird_trotzdem_geschaetzt(tmp_path, log):
    a = Aufbau(tmp_path, akku=40, aktiv=False)
    await a.p.start()
    for i in range(130):  # 21 min, Akku steigt
        a.sim.setze(akku=40 + i // 6)
        await a.schritt()
    assert a.sim.ladeschutz_gesetzt == []
    assert a.ls.ist is None and a.ls.status()["ist"] is None
    assert a.ls.laedt is True
    assert log.ergebnisse() == []


async def test_ohne_ladeschutz_objekt_aendert_sich_nichts(tmp_path):
    sim = SimStrom(5, False)
    p = Power(sim, lambda e: None, Zeitquelle())
    assert ev.AkkuTiefstand() in await p.start()
    assert sim.ladeschutz_gesetzt == []


async def test_rueckruf_nach_jeder_messung_und_jedem_setzen(a):
    await a.p.start()
    assert a.rufe >= 1
    n = a.rufe
    await a.schritt()
    assert a.rufe == n + 1
    a.sim.setze(ladeschutz=False)
    n = a.rufe
    await a.schritt()
    assert a.rufe > n


async def test_fehler_im_rueckruf_haelt_nichts_auf(a):
    def kaputt():
        raise RuntimeError("ha kaputt")

    a.p.bei_ladeschutz = kaputt
    await a.p.start()
    assert a.ls.ist is True


# --- Notregel (4.6) --------------------------------------------------------------------------------------------------------


async def messen(a: Aufbau, schritte: int, akku_von=None) -> list[ev.Ereignis]:
    neu: list = []
    for i in range(schritte):
        if akku_von is not None:
            a.sim.setze(akku=akku_von(i))
        neu += await a.schritt()
    return neu


async def test_notregel_setzt_den_schutz_aus_und_meldet_beim_wechsel(tmp_path, log):
    a = Aufbau(tmp_path, akku=25)
    await a.p.start()
    assert a.sim.ladeschutz_gesetzt == [True]  # Soll an
    await messen(a, 100)  # 16 min bei 25 %, nicht steigend
    assert a.ls.notregel is True
    assert a.sim.ladeschutz_gesetzt == [True, False] and a.ls.ist is False and a.ls.status()["soll"] == "an"
    assert log.ergebnisse().count("notregel_an") == 1
    assert [d for d in log.daten("fehler") if d.get("code") == "akku_faellt_am_strom"]
    await messen(a, 10)
    assert log.ergebnisse().count("notregel_an") == 1  # nur beim Wechsel
    # Ende bei 50 %: Schutz wieder nach Soll
    a.sim.setze(akku=50)
    await a.schritt()
    assert a.ls.notregel is False and log.ergebnisse().count("notregel_aus") == 1
    assert a.sim.ladeschutz_gesetzt == [True, False, True]


async def test_notregel_warnung_und_tiefstand_wie_ohne_strom_mit_flag(tmp_path, log):
    a = Aufbau(tmp_path, akku=25)
    await a.p.start()
    await messen(a, 100)
    assert a.ls.notregel is True
    a.sim.setze(akku=10)
    neu = await a.schritt()
    assert ev.AkkuWarnung(notregel=True) in neu and not any(isinstance(e, ev.AkkuTiefstand) for e in neu)
    a.sim.setze(akku=5)
    neu = await a.schritt()
    assert neu == [ev.AkkuStand(5), ev.AkkuTiefstand(notregel=True)]
    assert (await a.schritt()) == []  # genau einmal


async def test_am_strom_ohne_notregel_keine_warnung_und_kein_tiefstand(tmp_path):
    a = Aufbau(tmp_path, akku=50)
    await a.p.start()
    a.sim.setze(akku=5)
    neu = await a.schritt()
    assert neu == [ev.AkkuStand(5)]
    assert ev.AkkuWarnung() not in neu


async def test_leerer_akku_angesteckt_und_steigend_keine_notregel(tmp_path):
    a = Aufbau(tmp_path, akku=5)
    await a.p.start()
    neu = await messen(a, 200, lambda i: 5 + i // 6)  # 1 Punkt je Minute, 33 min
    assert a.ls.notregel is False and a.ls.laedt is True
    assert not any(isinstance(e, (ev.AkkuTiefstand, ev.AkkuWarnung)) for e in neu)
    assert a.sim.ladeschutz_gesetzt == [True]


async def test_unter_30_prozent_ohne_15_minuten_verlauf_keine_notregel(tmp_path):
    a = Aufbau(tmp_path, akku=25)
    await a.p.start()
    neu = await messen(a, 80)  # 13 min
    assert a.ls.notregel is False and neu == []
    assert a.sim.ladeschutz_gesetzt == [True]


async def test_notregel_bei_soll_aus_meldet_nur(tmp_path, log):
    a = Aufbau(tmp_path, akku=25, ist=False)
    a.soll("aus")
    await a.p.start()
    await messen(a, 100)
    assert a.ls.notregel is True and a.sim.ladeschutz_gesetzt == []  # war schon aus: nichts zu setzen
    assert log.ergebnisse().count("notregel_an") == 1


async def test_notregel_endet_wenn_der_strom_getrennt_wird(tmp_path, log):
    a = Aufbau(tmp_path, akku=25)
    await a.p.start()
    await messen(a, 100)
    assert a.ls.notregel is True
    a.sim.setze(lader=False)
    await messen(a, 7)
    assert a.ls.notregel is False
    assert log.ergebnisse().count("notregel_aus") == 1


# --- Treiber ``PiSugarStrom`` gegen die Attrappe ----------------------------------------------------------------------------


async def test_pisugar_ladeschutz_lesen_und_setzen():
    antworten = {
        "get battery_input_protect_enabled": "battery_input_protect_enabled: true",
        "set_battery_input_protect true": "set_battery_input_protect: done",
        "set_battery_input_protect false": "set_battery_input_protect: done",
    }
    async with AttrappePiSugar(antworten) as srv:
        t = PiSugarStrom("127.0.0.1", srv.port, ("true",))
        assert await t.ladeschutz_lesen() is True
        await t.ladeschutz_setzen(True)
        await t.ladeschutz_setzen(False)
    assert srv.fragen == [
        "get battery_input_protect_enabled", "set_battery_input_protect true", "set_battery_input_protect false",
    ]


async def test_pisugar_ladeschutz_false_und_unverstaendliche_antworten():
    async with AttrappePiSugar({"get battery_input_protect_enabled": "battery_input_protect_enabled: false"}) as srv:
        assert await PiSugarStrom("127.0.0.1", srv.port, ("true",)).ladeschutz_lesen() is False
    async with AttrappePiSugar({"get battery_input_protect_enabled": "battery_input_protect_enabled: ???"}) as srv:
        assert await PiSugarStrom("127.0.0.1", srv.port, ("true",)).ladeschutz_lesen() is None
    async with AttrappePiSugar({"set_battery_input_protect true": "set_battery_input_protect: error"}) as srv:
        with pytest.raises(PiSugarFehler):
            await PiSugarStrom("127.0.0.1", srv.port, ("true",)).ladeschutz_setzen(True)
    async with AttrappePiSugar({"set_battery_input_protect true": "etwas anderes"}) as srv:
        with pytest.raises(PiSugarFehler):
            await PiSugarStrom("127.0.0.1", srv.port, ("true",)).ladeschutz_setzen(True)


async def test_pisugar_ganze_kette_start_setzt_den_schutz(tmp_path):
    antworten = {
        "get battery": "battery: 79.23",
        "get battery_power_plugged": "battery_power_plugged: true",
        "get rtc_time": "rtc_time: 2026-11-05T09:30:00.000+01:00",
        "rtc_rtc2pi": "rtc_rtc2pi: done",
        "get battery_input_protect_enabled": "battery_input_protect_enabled: false",
        "set_battery_input_protect true": "set_battery_input_protect: done",
    }
    async with AttrappePiSugar(antworten) as srv:
        ls = Ladeschutz(tmp_path / "v.json")
        p = Power(PiSugarStrom("127.0.0.1", srv.port, ("true",)), lambda e: None, Zeitquelle(), ladeschutz=ls)
        await p.start()
    assert "set_battery_input_protect true" in srv.fragen


def test_aus_konfig_gibt_notbremse_und_ladeschutz_weiter(tmp_path):
    ls = Ladeschutz()
    p = Power.aus_konfig(StromKonfig(quelle="sim", ladeschutz=False), Zeitquelle(), None, ls)
    assert p.ladeschutz is ls and p.ladeschutz_aktiv is False
    assert Power.aus_konfig(StromKonfig(quelle="sim"), Zeitquelle(), None, ls).ladeschutz_aktiv is True


async def test_wechselndes_ist_loest_nicht_bei_jeder_messung_einen_befehl_aus(a, log):
    """Das Ist ist vor jeder Messung ein anderes: der Rückzug darf nicht nach jedem zufälligen Treffer zurückgesetzt werden."""
    await a.p.start()
    n0 = len(a.sim.ladeschutz_gesetzt)
    for i in range(30):
        a.sim._ladeschutz = bool(i % 2)  # wechselt vor jeder Messung; das Setzen wirkt nicht
        async def ohne_wirkung(an: bool) -> None:
            a.sim.ladeschutz_gesetzt.append(an)
        a.sim.ladeschutz_setzen = ohne_wirkung  # type: ignore[method-assign]
        await a.schritt(10.0)
    # 300 s: Rückzug 10 s, 30 s, 2 min, 10 min erlaubt höchstens eine Handvoll Befehle
    assert len(a.sim.ladeschutz_gesetzt) - n0 <= 6
    assert "wieder_gut" not in log.ergebnisse()


async def test_notbremse_keine_notregel_warnung_und_tiefstand_wie_frueher(tmp_path, log):
    a = Aufbau(tmp_path, akku=25, aktiv=False)
    await a.p.start()
    await messen(a, 130)  # über 20 min bei 25 %, ohne Anstieg
    assert a.ls.notregel is False and a.ls.status()["notregel"] is False
    assert "notregel_an" not in log.ergebnisse()
    assert not [d for d in log.daten("fehler") if d.get("code") == "akku_faellt_am_strom"]
    a.sim.setze(akku=5)
    neu = await a.schritt()
    assert not any(isinstance(e, (ev.AkkuTiefstand, ev.AkkuWarnung)) for e in neu)
    assert a.ls.notregel is False


async def test_ohne_akkuwert_wird_der_stromzustand_trotzdem_nachgefuehrt(tmp_path, log):
    a = Aufbau(tmp_path, akku=40)
    await a.p.start()
    for i in range(130):
        a.sim.setze(akku=40 + i // 6)
        await a.schritt()
    assert a.ls.laedt is True

    async def kein_akku():
        return None

    a.sim.akku = kein_akku  # type: ignore[method-assign]
    a.sim.setze(lader=False)
    await a.schritt()
    assert a.ls.laedt is None  # kein Strom: null, obwohl kein Akkuwert kam


async def test_unverstaendliche_antwort_auf_ladeschutz_lesen_ist_null_ohne_setzen(a, log):
    async def unklar():
        return None

    a.sim.ladeschutz_lesen = unklar  # type: ignore[method-assign]
    await a.p.start()
    await a.schritt()
    assert a.ls.ist is None and a.sim.ladeschutz_gesetzt == []
    assert log.ergebnisse() == ["gescheitert"]
    assert [z[0] for z in log.zeilen if z[2] == "gescheitert"] == ["WARNING"]


async def test_neues_soll_bricht_den_rueckzug_ab_und_setzt_bei_der_naechsten_messung(a, log):
    async def ohne_wirkung(an: bool) -> None:
        a.sim.ladeschutz_gesetzt.append(an)

    a.sim.ladeschutz_setzen = ohne_wirkung  # type: ignore[method-assign]
    await a.p.start()
    for _ in range(100):  # Rückzug wächst bis auf 10 min
        await a.schritt(10.0)
    assert a.p._ls_versuche >= 4
    n = len(a.sim.ladeschutz_gesetzt)
    a.sim._ladeschutz = True  # der Schutz steht (wieder) an, das neue Soll will ihn aus
    assert a.soll("aus")
    await a.schritt(1.0)
    assert len(a.sim.ladeschutz_gesetzt) == n + 1 and a.sim.ladeschutz_gesetzt[-1] is False


# --- B-216 (11.12.): Takt 2 s, das zeitliche Verhalten des Rückzugs bleibt ---------------------------------------------------


async def test_rueckzug_ende_dauert_im_2s_takt_gleich_lang_wie_im_10s_takt(tmp_path, log):
    assert Power(SimStrom(50, True), lambda e: None, Zeitquelle()).intervall_s == 2.0  # neue Vorgabe
    for takt, noetig in ((10.0, 3), (2.0, 11), (1.0, 21), (30.0, 3)):
        a = Aufbau(tmp_path, intervall_s=takt)
        assert a.p._passt_noetig() == noetig
        assert (noetig - 1) * takt >= 20.0 or takt > 10.0  # mindestens 20 s Dauer (bei 30 s: wie bisher 3 Messungen)
    wirkt = {"an": False}
    a = Aufbau(tmp_path, intervall_s=2.0)

    async def setzen(an: bool) -> None:
        a.sim.ladeschutz_gesetzt.append(an)
        if wirkt["an"]:
            a.sim._ladeschutz = an

    a.sim.ladeschutz_setzen = setzen  # type: ignore[method-assign]
    await a.p.start()
    for _ in range(5):  # 10 s im 2-s-Takt: der erste Rückzug läuft ab, dann ``gescheitert``
        await a.schritt(2)
    assert log.ergebnisse() == ["gesetzt", "gescheitert"]
    wirkt["an"] = True
    await a.schritt(30)  # Rückzug abgelaufen: setzt, Ist stimmt (1 passende Messung)
    assert a.ls.ist is True
    for _ in range(9):  # 2 bis 10 passende Messungen: noch nicht (erst die 11., nach 20 s)
        await a.schritt(2)
        assert log.ergebnisse() == ["gesetzt", "gescheitert"]
    await a.schritt(2)
    assert log.ergebnisse() == ["gesetzt", "gescheitert", "wieder_gut"]


async def test_messfehler_kommt_im_2s_takt_nur_einmal_je_minute_ins_protokoll(tmp_path, log):
    a = Aufbau(tmp_path, intervall_s=2.0)
    await a.p.start()

    async def kaputt():
        raise PiSugarFehler("weg")

    a.sim.akku = kaputt  # type: ignore[method-assign]
    for _ in range(25):  # 50 s
        await a.schritt(2)
    assert log.ergebnisse("messen") == ["fehler"]
    for _ in range(10):  # über 60 s hinaus: eine zweite Zeile
        await a.schritt(2)
    assert log.ergebnisse("messen") == ["fehler", "fehler"]
