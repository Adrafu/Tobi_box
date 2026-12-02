"""``ha`` und der Ladeschutz: Thema ``tobibox/<box>/vorgaben``, Status ``ladeschutz`` und ``laedt``, Meldung ``akku_faellt_am_strom``
(Design ``akku-ladeschutz.md`` 4.1, 4.4, 4.6, 9; ``mqtt-v1.md`` 3.3, 3.4, 3.10)."""

from __future__ import annotations

import json

import pytest
from fixtures.ha_fake import Aufbau

from tobibox.clock import SimUhr
from tobibox.ha import STATUS_MIN_ABSTAND_S
from tobibox.ladeschutz import Ladeschutz

VORGABEN = "tobibox/box1/vorgaben"
STATUS = "tobibox/box1/status"
EVENT = "tobibox/box1/event"


def nutz(soll: str = "an", bis=None) -> dict:
    d: dict = {"v": 1, "ladeschutz": {"soll": soll}}
    if bis is not None:
        d["ladeschutz"]["bis"] = bis
    return d


@pytest.fixture
async def box(tmp_path):
    uhr = SimUhr()
    ls = Ladeschutz(tmp_path / "z" / "vorgaben.json", zeit=lambda: (uhr.jetzt().wall, uhr.jetzt().zeit_ok))
    a = await Aufbau(tmp_path / "z", uhr=uhr, ladeschutz=ls).start()
    a.ls = ls  # type: ignore[attr-defined]
    yield a
    await a.stop()


def letzter_status(box: Aufbau) -> dict:
    return box.klient.json_auf(STATUS)[-1]


# --- Abonnieren ------------------------------------------------------------------------------------------------------------


async def test_mit_ladeschutz_wird_vorgaben_abonniert(box):
    assert (VORGABEN, 1) in box.klient.abonniert[0]


async def test_ohne_ladeschutz_wird_nichts_abonniert_und_der_status_hat_die_felder_nicht(tmp_path):
    a = await Aufbau(tmp_path / "z").start()
    assert all(t != VORGABEN for t, _ in a.klient.abonniert[0])
    s = a.klient.json_auf(STATUS)[-1]
    assert "ladeschutz" not in s and "laedt" not in s
    await a.sende(VORGABEN, nutz("aus"))  # kommt nichts, ist es ein Protokollsatz, kein Fehler
    await a.stop()


# --- Nachricht -------------------------------------------------------------------------------------------------------------


async def test_gueltige_nachricht_wird_uebernommen_und_im_status_zurueckgemeldet(box):
    s0 = letzter_status(box)
    assert s0["ladeschutz"] == {"soll": "an", "bis": None, "abgelaufen": False, "an": True, "ist": None, "notregel": False}
    assert s0["laedt"] is None
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    n = len(box.klient.auf(STATUS))
    await box.sende(VORGABEN, nutz("aus"))
    assert len(box.klient.auf(STATUS)) == n + 1  # der Status geht gleich hinaus, nicht erst beim nächsten Takt
    s = letzter_status(box)
    assert s["ladeschutz"]["soll"] == "aus" and s["ladeschutz"]["an"] is False and s["ladeschutz"]["bis"] is None
    assert json.loads(box.ls.pfad.read_text())["ladeschutz"] == {"soll": "aus"}  # ``var/vorgaben.json``


async def test_aus_bis_mit_bis_im_status(box):
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    bis = int(box.uhr.jetzt().wall) + 3600
    await box.sende(VORGABEN, nutz("aus_bis", bis))
    s = letzter_status(box)["ladeschutz"]
    assert (s["soll"], s["bis"], s["abgelaufen"], s["an"]) == ("aus_bis", bis, False, False)


async def test_gleiche_nachricht_noch_einmal_sendet_keinen_neuen_status(box):
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    await box.sende(VORGABEN, nutz("aus"))
    n = len(box.klient.auf(STATUS))
    await box.sende(VORGABEN, nutz("aus"))
    assert len(box.klient.auf(STATUS)) == n


async def test_status_hoechstens_eine_nachricht_je_5_s_dann_holt_tick_nach(box):
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    await box.sende(VORGABEN, nutz("aus"))
    n = len(box.klient.auf(STATUS))
    await box.sende(VORGABEN, nutz("an"))  # nur 0 s später: noch nicht
    assert len(box.klient.auf(STATUS)) == n and letzter_status(box)["ladeschutz"]["soll"] == "aus"
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    box.ha.tick()
    assert len(box.klient.auf(STATUS)) == n + 1 and letzter_status(box)["ladeschutz"]["soll"] == "an"


@pytest.mark.parametrize("roh", [b"{kaputt", b"[]", {"v": 1, "ladeschutz": {"soll": "x"}}, {"v": 2, "ladeschutz": {"soll": "aus"}}])
async def test_ungueltige_nachricht_aendert_nichts(box, roh):
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    await box.sende(VORGABEN, nutz("aus"))
    n = len(box.klient.auf(STATUS))
    await box.sende(VORGABEN, roh)
    assert letzter_status(box)["ladeschutz"]["soll"] == "aus"
    assert len(box.klient.auf(STATUS)) == n
    assert not box.ls.pfad.with_name("vorgaben.json.defekt").exists()


async def test_leere_retained_nachricht_aendert_nichts(box):
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    await box.sende(VORGABEN, nutz("aus"))
    await box.sende(VORGABEN, b"")
    assert letzter_status(box)["ladeschutz"]["soll"] == "aus"


async def test_nachricht_ohne_verbindung_gilt_im_speicher_und_geht_beim_verbinden_mit_hinaus(tmp_path):
    uhr = SimUhr()
    ls = Ladeschutz(tmp_path / "z" / "vorgaben.json", zeit=lambda: (uhr.jetzt().wall, True))
    a = await Aufbau(tmp_path / "z", uhr=uhr, ladeschutz=ls).start(verbunden=False)
    assert ls.nachricht(json.dumps(nutz("aus"))) is True  # z. B. aus var/vorgaben.json nachgeführt
    await a.verbinde()
    assert a.klient.json_auf(STATUS)[-1]["ladeschutz"]["soll"] == "aus"
    await a.stop()


# --- Rückruf von ``power`` -------------------------------------------------------------------------------------------------


async def test_rueckruf_sendet_den_status_nur_bei_aenderung(box):
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    n = len(box.klient.auf(STATUS))
    box.ha.ladeschutz_geaendert()
    assert len(box.klient.auf(STATUS)) == n  # nichts geändert
    box.ls.ist_melden(True)
    box.ha.ladeschutz_geaendert()
    assert len(box.klient.auf(STATUS)) == n + 1 and letzter_status(box)["ladeschutz"]["ist"] is True
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    box.ha.ladeschutz_geaendert()
    assert len(box.klient.auf(STATUS)) == n + 1


async def test_rueckruf_sendet_auch_bei_aenderung_von_laedt(box):
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    n = len(box.klient.auf(STATUS))
    box.ls._laedt, box.ls._am_strom = True, True
    box.ha.ladeschutz_geaendert()
    assert len(box.klient.auf(STATUS)) == n + 1 and letzter_status(box)["laedt"] is True


# --- Notregel -> ``akku_faellt_am_strom`` ----------------------------------------------------------------------------------


def fehler(box: Aufbau) -> list[dict]:
    return [e for e in box.klient.json_auf(EVENT) if e["art"] == "fehler" and e["daten"].get("code") == "akku_faellt_am_strom"]


async def test_notregel_wechsel_meldet_einmal_den_fehler(box):
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    box.ls._notregel = True
    box.ha.ladeschutz_geaendert()
    f = fehler(box)
    assert len(f) == 1 and f[0]["daten"]["baustein"] == "power" and f[0]["daten"]["text"]
    assert letzter_status(box)["ladeschutz"]["notregel"] is True and letzter_status(box)["ladeschutz"]["an"] is False
    box.ha.ladeschutz_geaendert()
    assert len(fehler(box)) == 1  # nicht noch einmal
    box.ls._notregel = False
    box.ha.ladeschutz_geaendert()
    assert len(fehler(box)) == 1  # das Ende meldet nichts
    box.ls._notregel = True
    box.ha.ladeschutz_geaendert()
    assert len(fehler(box)) == 2  # ein neues Auslösen


async def test_meldung_geht_nicht_verloren_wenn_das_erste_senden_scheitert(box):
    box.uhr.vor(STATUS_MIN_ABSTAND_S)
    echt = box.ha.sende_event
    gesperrt = {"an": True}

    def sende(art, daten):
        if gesperrt["an"]:
            return False  # Verbindung weg: nichts geht raus
        return echt(art, daten)

    box.ha.sende_event = sende  # type: ignore[method-assign]
    box.ls._notregel = True
    box.ha.ladeschutz_geaendert()
    assert fehler(box) == []
    gesperrt["an"] = False
    box.ha.ladeschutz_geaendert()
    assert len(fehler(box)) == 1  # beim nächsten Rückruf nachgeholt
    box.ha.ladeschutz_geaendert()
    assert len(fehler(box)) == 1  # und nur einmal


async def test_die_box_veroeffentlicht_oder_loescht_die_select_discovery_nicht(box):
    """Design 5: Die Entität „Ladeschutz“ legt die Integration an; die Box rührt dieses Discovery-Thema nie an (auch nicht zum Löschen)."""
    box.ha._discovery_senden()
    await box.sende("homeassistant/status", b"online")
    await box.sende(VORGABEN, nutz("aus"))
    themen = [t for t, _, _ in box.klient.gesendet]
    assert themen and not any("ladeschutz" in t for t in themen if t.startswith("homeassistant/"))
