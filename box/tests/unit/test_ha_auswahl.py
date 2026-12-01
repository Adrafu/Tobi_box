"""``ha`` und die Auswahl je Box: Thema ``tobibox/auswahl``, Revisions- und Listen-ID-Regel, ``loeschen_bestaetigen``, Status, Discovery."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from fixtures.ha_fake import LISTE_A, LISTE_B, Aufbau, cmd, konfig_json

from tobibox import auswahl as a
from tobibox import events as ev
from tobibox.ha import baue_discovery

AUSWAHL = "tobibox/auswahl"
CONFIG = "tobibox/config"
CMD = "tobibox/box1/cmd"
EVENT = "tobibox/box1/event"
ERZEUGT = datetime(2026, 12, 1, 9, 0, 0, tzinfo=timezone.utc).timestamp()


def nachricht(revision=1764547200, liste_id=LISTE_A, eintraege=None, **kw):
    n = {
        "v": 1, "revision": revision, "liste_id": liste_id, "auswahl_id": f"id{revision}", "gekuerzt": False,
        "eintraege": eintraege if eintraege is not None else [
            {"serie": "e2a8b6d0c397", "ordner": "ueberraschung", "grund": "immer", "bytes": 5},
            {"serie": "5e1a0c7d9b31", "ordner": "test-serie", "grund": "tobie", "bytes": 7},
        ],
    }
    n.update(kw)
    return n


@pytest.fixture
async def box(tmp_path):
    sp = a.AuswahlSpeicher(tmp_path / "z")
    b = Aufbau(tmp_path / "z", auswahl=sp)
    await b.start()
    await b.sende(CONFIG, konfig_json(1, LISTE_A))
    b.speicher = sp
    yield b
    await b.stop()


def events(box, art=None):
    return [e for e in box.klient.json_auf(EVENT) if art is None or e["art"] == art]


def status(box):
    box.ha._status_senden()
    return box.klient.json_auf("tobibox/box1/status")[-1]


async def test_thema_wird_abonniert(box):
    assert (AUSWAHL, 1) in box.klient.abonniert[0]


async def test_gueltige_auswahl_wird_angenommen_gespeichert_und_gemeldet(box):
    await box.sende(AUSWAHL, nachricht())
    (e,) = box.typen(ev.AuswahlNeu)
    assert e.revision == 1764547200 and e.liste_id == LISTE_A and len(e.auswahl.eintraege) == 2
    assert box.speicher.auswahl.revision == 1764547200 and box.speicher.pfad.exists()
    assert events(box, "auswahl_abgelehnt") == [] and events(box, "fehler") == []


async def test_gleiche_revision_still_kleinere_wird_abgelehnt_alter_stand_bleibt(box):
    await box.sende(AUSWAHL, nachricht(100))
    await box.sende(AUSWAHL, nachricht(100))  # retained, bei jedem Verbinden: derselbe Stand, keine Meldung
    assert len(box.typen(ev.AuswahlNeu)) == 1 and events(box, "auswahl_abgelehnt") == []
    await box.sende(AUSWAHL, nachricht(99))
    (ab,) = events(box, "auswahl_abgelehnt")
    assert ab["daten"]["revision"] == 99 and ab["daten"]["grund"] == "revision_zu_niedrig" and "Revision zu niedrig" in ab["daten"]["text"]
    assert box.speicher.auswahl.revision == 100 and len(box.typen(ev.AuswahlNeu)) == 1
    assert status(box)["auswahl"]["abgelehnt"] == {"revision": 99, "grund": "revision_zu_niedrig"}
    await box.sende(AUSWAHL, nachricht(99))  # noch einmal zugestellt: nur einmal gemeldet
    assert len(events(box, "auswahl_abgelehnt")) == 1
    await box.sende(AUSWAHL, nachricht(101))
    assert box.speicher.auswahl.revision == 101 and status(box)["auswahl"]["abgelehnt"] is None


async def test_fremde_liste_id_wird_abgelehnt_alter_stand_bleibt_und_spaeter_umgesetzt(box):
    await box.sende(AUSWAHL, nachricht(100))
    await box.sende(AUSWAHL, nachricht(200, liste_id=LISTE_B))
    (ab,) = events(box, "auswahl_abgelehnt")
    assert ab["daten"]["grund"] == "liste_id_fremd" and ab["daten"]["revision"] == 200
    assert box.speicher.auswahl.revision == 100  # nichts aus der neuen Nachricht
    assert status(box)["auswahl"]["abgelehnt"]["grund"] == "liste_id_fremd"
    # „Liste neu ausrollen“: die Konfiguration bekommt dieselbe ``liste_id``; das Thema wird nicht noch einmal zugestellt
    await box.sende(CONFIG, konfig_json(1, LISTE_B))
    assert box.speicher.auswahl.revision == 200 and len(box.typen(ev.AuswahlNeu)) == 2
    assert status(box)["auswahl"]["abgelehnt"] is None


async def test_auswahl_vor_der_konfiguration_wartet_auf_sie(tmp_path):
    sp = a.AuswahlSpeicher(tmp_path / "z")
    b = await Aufbau(tmp_path / "z", auswahl=sp).start()
    await b.sende(AUSWAHL, nachricht(100))  # noch keine Konfiguration: ``liste_id`` passt nicht
    assert sp.auswahl is None and b.typen(ev.AuswahlNeu) == []
    await b.sende(CONFIG, konfig_json(1, LISTE_A))
    assert sp.auswahl is not None and len(b.typen(ev.AuswahlNeu)) == 1
    await b.stop()


async def test_ungueltige_nachricht_ohne_stand_holt_nichts_und_meldet(box):
    await box.sende(AUSWAHL, nachricht(eintraege=[]))
    assert box.speicher.ungueltig_ohne_stand is True and box.speicher.auswahl is None and box.typen(ev.AuswahlNeu) == []
    (f,) = events(box, "fehler")
    assert f["daten"]["code"] == "auswahl_ungueltig" and f["daten"]["baustein"] == "ha"


async def test_ungueltige_nachricht_ueberschreibt_den_gespeicherten_stand_nie(box):
    await box.sende(AUSWAHL, nachricht(100))
    schlecht = [{"serie": "x", "ordner": "../x", "grund": "tobie", "bytes": 0}] * 3
    await box.sende(AUSWAHL, nachricht(200, eintraege=schlecht + [{"serie": "y", "ordner": "ok", "grund": "tobie", "bytes": 0}]))
    assert box.speicher.auswahl.revision == 100 and box.speicher.ungueltig_ohne_stand is False
    assert [e["daten"]["code"] for e in events(box, "fehler")] == ["auswahl_ungueltig"]
    await box.sende(AUSWAHL, b"kein json")
    assert box.speicher.auswahl.revision == 100


async def test_einzelne_ungueltige_eintraege_werden_gemeldet_der_rest_gilt(box):
    ein = [{"serie": f"s{i}", "ordner": f"o{i}", "grund": "tobie", "bytes": 1} for i in range(300)] + [{"serie": "k", "ordner": "../k", "grund": "tobie"}]
    await box.sende(AUSWAHL, nachricht(100, eintraege=ein))
    assert len(box.speicher.auswahl.eintraege) == 300 and box.speicher.auswahl.ungueltige == 1
    assert [e["daten"]["code"] for e in events(box, "fehler")] == ["auswahl_eintraege_ungueltig"]


async def test_zu_grosse_nachricht_hat_eine_eigene_grenze_von_256_kib(box):
    gross = nachricht(100, eintraege=[{"serie": f"s{i}", "ordner": f"ordner-{i}", "grund": "neu", "bytes": 1} for i in range(1500)])
    roh = json.dumps(gross).encode()
    assert 64 * 1024 < len(roh) < 256 * 1024  # über der 64-KiB-Grenze von ``config``, unter der eigenen
    await box.sende(AUSWAHL, roh)
    assert box.speicher.auswahl is not None and len(box.speicher.auswahl.eintraege) == 1500
    await box.sende(AUSWAHL, b" " * (256 * 1024 + 1))
    assert [e["daten"]["code"] for e in events(box, "fehler")] == ["nachricht_zu_gross"] and box.speicher.auswahl.revision == 100


async def test_leere_nachricht_aendert_nichts(box):
    await box.sende(AUSWAHL, nachricht(100))
    await box.sende(AUSWAHL, b"")
    assert box.speicher.auswahl.revision == 100 and events(box) == []
    assert box.speicher.ungueltig_ohne_stand is False


async def test_status_felder_speicher_gesamt_und_auswahl(box):
    s = status(box)
    assert s["speicher_gesamt_mb"] == 59000 and s["auswahl"] is None  # nie eine Auswahl umgesetzt
    await box.sende(AUSWAHL, nachricht(100))
    box.speicher.merke_stand(a.stand_aus_plan(a.Plan()))
    s = status(box)
    assert s["auswahl"]["revision"] == 100 and s["auswahl"]["auswahl_id"] == "id100" and s["auswahl"]["wartet"] is None
    assert set(s["auswahl"]) >= {"genommen", "weggelassen_anzahl", "weggelassen_ab", "uebersprungen", "weggelassen_beispiele", "nicht_gefunden_anzahl", "fehlt_mb", "abgelehnt"}


async def test_ohne_auswahlspeicher_fehlen_die_neuen_statusfelder(tmp_path):
    b = await Aufbau(tmp_path / "z").start()
    s = b.klient.json_auf("tobibox/box1/status")[-1]
    assert "auswahl" not in s and "speicher_gesamt_mb" not in s
    await b.stop()


# --- loeschen_bestaetigen ------------------------------------------------------------------------------------------


def bestaetigen(**daten):
    return cmd("loeschen_bestaetigen", erzeugt="2026-12-01T09:00:00Z", ttl_s=120, daten=daten or {"revision": 100, "bytes": 13200, "anzahl": 31})


async def test_befehl_wird_zum_ereignis_mit_ablaufzeit(box):
    await box.sende(CMD, bestaetigen())
    (e,) = box.typen(ev.LoeschenBestaetigen)
    assert (e.revision, e.bytes, e.anzahl) == (100, 13200, 31)
    assert e.befehl_id == "6f1c0a7e-3b52-4d1a-9c58-0e2b7a41d9f3" and e.gueltig_bis == ERZEUGT + 120  # ``ttl_s`` 120


async def test_befehl_doppelt_zugestellt_wirkt_einmal(box):
    await box.sende(CMD, bestaetigen())
    await box.sende(CMD, bestaetigen())
    assert len(box.typen(ev.LoeschenBestaetigen)) == 1


@pytest.mark.parametrize("daten", [{}, {"revision": 1, "bytes": 2}, {"revision": "1", "bytes": 2, "anzahl": 3}, {"revision": 1, "bytes": -2, "anzahl": 3}, {"revision": True, "bytes": 2, "anzahl": 3}])
async def test_befehl_mit_ungueltigen_daten(box, daten):
    await box.sende(CMD, cmd("loeschen_bestaetigen", erzeugt="2026-12-01T09:00:00Z", ttl_s=120, daten=daten))
    assert box.typen(ev.LoeschenBestaetigen) == []
    assert [e["daten"]["code"] for e in events(box, "fehler")] == ["befehl_ungueltig"]


# --- Discovery -----------------------------------------------------------------------------------------------------------


def test_discovery_sensor_auswahl():
    d = dict(baue_discovery("box1", "Küche", "1.2.0", []))
    s = d["homeassistant/sensor/tobibox_box1/auswahl/config"]
    assert s["name"] == "Auswahl" and s["unique_id"] == "tobibox_box1_auswahl" and s["state_topic"] == "tobibox/box1/status"
    assert s["value_template"] == "{{ value_json.auswahl.weggelassen_anzahl if value_json.auswahl else 'unbekannt' }}"
    assert s["json_attributes_topic"] == "tobibox/box1/status"
    t = s["json_attributes_template"]
    for k in ("revision", "genommen", "fehlt_mb", "wartet", "abgelehnt_grund"):
        assert k in t
    assert len(json.dumps(s)) < 16 * 1024
    assert not any("loeschen" in k for k in d)  # eine Taste „Löschen bestätigen“ gibt es nicht


async def test_revisionsregel_gilt_nur_innerhalb_derselben_liste_id(box):
    await box.sende(AUSWAHL, nachricht(100))
    await box.sende(CONFIG, konfig_json(2, LISTE_B))  # „Liste neu ausrollen“: neue ``liste_id``
    await box.sende(AUSWAHL, nachricht(50, liste_id=LISTE_B))
    assert box.speicher.auswahl.revision == 50 and box.speicher.auswahl.liste_id == LISTE_B  # wie bei ``KonfigStore.annehmen``
    assert events(box, "auswahl_abgelehnt") == []
