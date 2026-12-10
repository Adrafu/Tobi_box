"""Ladeschutz je Box, HA-Teil (LS2; Design ``docs/designs/akku-ladeschutz.md`` 5, Vertrag W Befehl 69, ``mqtt-v1.md`` 3.8, 3.10, 6.3, ``data-model.md`` 12.3)."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.auth.const import GROUP_ID_USER
from pytest_homeassistant_custom_component.common import CLIENT_ID, async_fire_time_changed

from custom_components.tobibox import const
from custom_components.tobibox.vorgaben import Vorgaben, discovery_nachricht
from custom_components.tobibox.websocket_api import BEFEHL_RECHTE

from .test_websocket_api import fehler, ok, senden

# Folgt der echten Uhr: der Rückfall-Zeitgeber läuft auf der echten HA-Uhr, nicht auf ``jetzt()``.
T0 = datetime.now(UTC).replace(microsecond=0)
T0_S = int(T0.timestamp())
THEMA1 = "tobibox/box1/vorgaben"


@pytest.fixture
async def admin(hass, integration, hass_ws_client):
    return await hass_ws_client(hass)


@pytest.fixture
async def normal(hass, integration, hass_ws_client):
    nutzer = await hass.auth.async_create_user("Normal", group_ids=[GROUP_ID_USER])
    refresh = await hass.auth.async_create_refresh_token(nutzer, CLIENT_ID)
    return await hass_ws_client(hass, hass.auth.async_create_access_token(refresh))


@pytest.fixture
def uhr():
    """Friert die Uhr der Integration auf ``T0`` ein; ``uhr.zeit`` lässt sich setzen."""

    class Uhr:
        zeit = T0

    with patch("custom_components.tobibox.vorgaben.jetzt", side_effect=lambda: Uhr.zeit):
        yield Uhr


def nachrichten(box, thema: str = THEMA1) -> list[Any]:
    return box.nachrichten(thema)


async def weiter(hass, bis: datetime) -> None:
    async_fire_time_changed(hass, bis)
    await hass.async_block_till_done()


# --------------------------------------------------------------------------
# Befehl 69: Rechte, Fehler, Ausgabe, Store
# --------------------------------------------------------------------------


def test_recht_und_faehigkeit():
    assert BEFEHL_RECHTE["box/ladeschutz_setzen"] == "alltag"  # nicht ``lesen``, nicht ``admin``
    assert const.FAEHIGKEITEN[-2:] == ("ladeschutz", "update")


async def test_hello_nennt_ladeschutz_am_ende_der_festen_liste(admin, normal):
    for client in (admin, normal):
        f = (await ok(client, "hello", v=1))["faehigkeiten"]
        assert "ladeschutz" in f and f.index("ladeschutz") == f.index("auswahl") + 1


async def test_alltag_darf_auch_ohne_adminrecht_stellen(normal, integration, uhr):
    assert await ok(normal, "box/ladeschutz_setzen", box="box1", modus="aus") == {"soll": "aus", "bis": None}
    assert integration.vorgaben.soll("box1") == {"soll": "aus", "bis": None}


async def test_fehlercodes(admin, integration):
    assert await fehler(admin, "box/ladeschutz_setzen", box="gibtsnicht", modus="an") == "box_unbekannt"
    assert await fehler(admin, "box/ladeschutz_setzen", box="box1", modus="immer") == "invalid_format"  # unbekannter Modus
    assert await fehler(admin, "box/ladeschutz_setzen", box="box1", modus="aus_bis") == "invalid_format"  # der Wert des Stores ist keine Eingabe
    assert await fehler(admin, "box/ladeschutz_setzen", box="box1") == "invalid_format"
    assert await fehler(admin, "box/ladeschutz_setzen", box="box1", modus=1) == "invalid_format"
    assert await fehler(admin, "box/ladeschutz_setzen", modus="an") == "invalid_format"
    assert integration.vorgaben.soll("box1") == {"soll": "an", "bis": None}


async def test_ausgaben_und_store(admin, integration, uhr, hass_storage):
    assert await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus") == {"soll": "aus", "bis": None}
    assert await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus_24h") == {"soll": "aus_bis", "bis": T0_S + 86400}
    assert await ok(admin, "box/ladeschutz_setzen", box="box1", modus="an") == {"soll": "an", "bis": None}
    await ok(admin, "box/ladeschutz_setzen", box="box2", modus="aus_24h")
    gespeichert = hass_storage["tobibox.vorgaben"]
    assert gespeichert["version"] == 1
    ls1 = gespeichert["data"]["box1"]["ladeschutz"]
    nutzer = ls1["geaendert_von"]
    assert isinstance(nutzer, str) and nutzer  # aus der Verbindung
    assert ls1 == {"soll": "an", "bis": None, "geaendert_am": T0.strftime("%Y-%m-%dT%H:%M:%SZ"), "geaendert_von": nutzer}
    assert gespeichert["data"]["box2"]["ladeschutz"]["bis"] == T0_S + 86400


async def test_geaendert_von_kommt_nie_aus_der_eingabe(admin, integration, uhr):
    # unbekannte Eingabefelder lehnt HA ab; ``geaendert_von`` gibt es als Eingabe nicht
    antwort = await senden(admin, "box/ladeschutz_setzen", box="box1", modus="aus", geaendert_von="x")
    assert antwort["success"] is False and antwort["error"]["code"] == "invalid_format"


async def test_idempotent_wiederholung_aendert_nichts(admin, integration, uhr, box_fabrik):
    box = box_fabrik("box1")
    n0 = len(nachrichten(box))
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")
    am = integration.vorgaben.daten["box1"]["ladeschutz"]["geaendert_am"]
    uhr.zeit = T0 + timedelta(minutes=5)
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")
    assert integration.vorgaben.daten["box1"]["ladeschutz"]["geaendert_am"] == am
    assert len(nachrichten(box)) == n0 + 1  # kein zweites Senden bei gleichem Inhalt
    # ``an`` ohne Eintrag: Endzustand schon erreicht, nichts im Store
    await ok(admin, "box/ladeschutz_setzen", box="box2", modus="an")
    assert "box2" not in integration.vorgaben.daten


async def test_wiederholung_von_aus_24h_setzt_bis_neu(admin, integration, uhr):
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus_24h")
    uhr.zeit = T0 + timedelta(hours=1)
    assert (await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus_24h"))["bis"] == T0_S + 3600 + 86400


# --------------------------------------------------------------------------
# Veröffentlichen
# --------------------------------------------------------------------------


async def test_veroeffentlichen_retained_qos1_schema(admin, integration, uhr, box_fabrik):
    box = box_fabrik("box1")
    start = len(nachrichten(box))  # der Start hat „an“ schon gesendet
    assert start >= 1
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus_24h")
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="an")
    neu = nachrichten(box)[start:]
    assert neu == [
        {"v": 1, "ladeschutz": {"soll": "aus_bis", "bis": T0_S + 86400}},
        {"v": 1, "ladeschutz": {"soll": "aus"}},  # ``bis`` nur bei ``aus_bis``
        {"v": 1, "ladeschutz": {"soll": "an"}},
    ]
    for thema, _n, qos, retain in box.veroeffentlicht():
        if thema == THEMA1:
            assert qos == 1 and retain is True


async def test_start_sendet_fuer_jede_bekannte_box_immer(integration, box_fabrik):
    for name in ("box1", "box2"):
        gesendet = nachrichten(box_fabrik(name), f"tobibox/{name}/vorgaben")
        assert gesendet and all(g == {"v": 1, "ladeschutz": {"soll": "an"}} for g in gesendet)  # beim Start (und beim ersten Verbinden des Brokers) immer


async def test_ohne_doppel_und_immer_beim_wiederverbinden(hass, integration, box_fabrik):
    box, box2 = box_fabrik("box1"), box_fabrik("box2")
    n, n2 = len(nachrichten(box)), len(nachrichten(box2, "tobibox/box2/vorgaben"))
    assert n >= 1
    assert await integration.vorgaben.veroeffentliche("box1") is True  # gleicher Inhalt: nicht erneut
    assert len(nachrichten(box)) == n
    await integration.nachholen()  # Wiederverbinden: immer, für jede Box
    assert len(nachrichten(box)) == n + 1
    assert len(nachrichten(box2, "tobibox/box2/vorgaben")) == n2 + 1


async def test_ohne_mqtt_gilt_der_store_und_das_naechste_verbinden_sendet(admin, integration, uhr, box_fabrik):
    box = box_fabrik("box1")
    n = len(nachrichten(box))
    with patch.object(integration.mqtt, "ist_verbunden", return_value=False):
        assert await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus") == {"soll": "aus", "bis": None}
    assert len(nachrichten(box)) == n  # nichts gesendet
    assert integration.vorgaben.soll("box1")["soll"] == "aus"
    await integration.nachholen()
    assert nachrichten(box)[-1] == {"v": 1, "ladeschutz": {"soll": "aus"}}


async def test_nicht_bestaetigtes_senden_wird_beim_naechsten_mal_wiederholt(admin, integration, uhr, box_fabrik):
    box = box_fabrik("box1")
    with patch.object(integration.mqtt, "_sende", return_value=False):
        await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")
    n = len(nachrichten(box))
    assert await integration.vorgaben.veroeffentliche("box1") is True  # kein „gleicher Inhalt“: der letzte Versuch blieb ohne PUBACK
    assert len(nachrichten(box)) == n + 1


async def test_gescheitertes_senden_wird_nach_30_s_einmal_wiederholt(hass, admin, integration, uhr, box_fabrik):
    box = box_fabrik("box1")
    with patch.object(integration.mqtt, "_sende", return_value=False):
        await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")
    n = len(nachrichten(box))
    assert "box1" in integration.vorgaben._wiederholung
    await weiter(hass, datetime.now(UTC) + timedelta(seconds=31))
    assert len(nachrichten(box)) == n + 1
    assert nachrichten(box)[-1] == {"v": 1, "ladeschutz": {"soll": "aus"}}
    assert "box1" not in integration.vorgaben._wiederholung


async def test_wiederholung_scheitert_auch_dann_kein_dritter_versuch(hass, admin, integration, uhr, box_fabrik):
    box_fabrik("box1")
    with patch.object(integration.mqtt, "_sende", return_value=False) as sende:
        await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")
        n = sende.call_count
        await weiter(hass, datetime.now(UTC) + timedelta(seconds=31))
        assert sende.call_count == n + 1
        assert not integration.vorgaben._wiederholung
        await weiter(hass, datetime.now(UTC) + timedelta(seconds=120))
        assert sende.call_count == n + 1


async def test_ohne_verbindung_keine_wiederholung_und_stop_raeumt_ab(hass, admin, integration, uhr, box_fabrik):
    box_fabrik("box1")
    with patch.object(integration.mqtt, "ist_verbunden", return_value=False):
        await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")
    assert not integration.vorgaben._wiederholung
    with patch.object(integration.mqtt, "_sende", return_value=False):
        await ok(admin, "box/ladeschutz_setzen", box="box1", modus="an")
    assert "box1" in integration.vorgaben._wiederholung
    await integration.vorgaben.async_stop()
    assert not integration.vorgaben._wiederholung


# --------------------------------------------------------------------------
# 24 Stunden
# --------------------------------------------------------------------------


async def test_rueckfall_nach_24_stunden(hass, admin, integration, uhr, box_fabrik, ereignisse):
    box = box_fabrik("box1")
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus_24h")
    ereignisse.clear()
    await weiter(hass, T0 + timedelta(hours=23, minutes=59))
    assert integration.vorgaben.soll("box1")["soll"] == "aus_bis"
    uhr.zeit = T0 + timedelta(hours=24, seconds=1)
    await weiter(hass, T0 + timedelta(hours=24, seconds=1))
    assert integration.vorgaben.soll("box1") == {"soll": "an", "bis": None}
    assert nachrichten(box)[-1] == {"v": 1, "ladeschutz": {"soll": "an"}}  # der Rückfall wird veröffentlicht
    ls = integration.vorgaben.daten["box1"]["ladeschutz"]
    assert ls["geaendert_von"] is None
    await hass.async_block_till_done()
    boxen = [e for e in ereignisse if e["thema"] == "boxen" and e["art"] == "geaendert"]
    assert boxen and boxen[-1]["daten"]["ladeschutz_soll"] == {"soll": "an", "bis": None}  # und als Ereignis gemeldet


async def test_neue_wahl_bricht_den_alten_zeitpunkt_ab(hass, admin, integration, uhr, box_fabrik):
    box = box_fabrik("box1")
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus_24h")
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")
    assert "box1" not in integration.vorgaben._zeitgeber
    n = len(nachrichten(box))
    uhr.zeit = T0 + timedelta(hours=25)
    await weiter(hass, T0 + timedelta(hours=25))
    assert integration.vorgaben.soll("box1") == {"soll": "aus", "bis": None}  # der alte Zeitpunkt wirkt nicht mehr
    assert len(nachrichten(box)) == n
    # eine zweite 24-h-Wahl ersetzt den ersten Zeitpunkt
    uhr.zeit = T0 + timedelta(hours=26)
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus_24h")
    bis = T0_S + 26 * 3600 + 86400
    assert integration.vorgaben._zeitgeber["box1"][0] == bis
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="an")
    assert "box1" not in integration.vorgaben._zeitgeber


async def test_neustart_zeitpunkt_noch_offen_wird_neu_geplant(hass, integration, uhr, hass_storage):
    bis = T0_S + 3600
    hass_storage["tobibox.vorgaben"] = {"version": 1, "data": {"box1": {"ladeschutz": {"soll": "aus_bis", "bis": bis, "geaendert_am": "2026-12-02T08:00:00Z", "geaendert_von": "u"}}}}
    neu = Vorgaben(integration)
    await neu.async_laden()
    assert neu.soll("box1") == {"soll": "aus_bis", "bis": bis}
    assert neu._zeitgeber["box1"][0] == bis
    await neu.async_stop()


async def test_neustart_zeitpunkt_abgelaufen_gilt_sofort_an(hass, integration, uhr, hass_storage):
    hass_storage["tobibox.vorgaben"] = {"version": 1, "data": {"box1": {"ladeschutz": {"soll": "aus_bis", "bis": T0_S - 5, "geaendert_am": "2026-12-01T08:00:00Z", "geaendert_von": "u"}}}}
    neu = Vorgaben(integration)
    await neu.async_laden()
    assert neu.soll("box1") == {"soll": "an", "bis": None}
    assert "box1" not in neu._zeitgeber
    assert hass_storage["tobibox.vorgaben"]["data"]["box1"]["ladeschutz"]["soll"] == "an"  # auch im Store
    await neu.async_stop()


async def test_kaputter_store_eintrag_gilt_als_an(hass, integration, uhr, hass_storage):
    hass_storage["tobibox.vorgaben"] = {"version": 1, "data": {"box1": {"ladeschutz": {"soll": "aus_bis", "bis": "morgen"}}, "box2": {"ladeschutz": {"soll": "quatsch"}}, "x": 5}}
    neu = Vorgaben(integration)
    await neu.async_laden()
    assert neu.daten == {}
    assert neu.soll("box1") == {"soll": "an", "bis": None}


# --------------------------------------------------------------------------
# boxen/list und Ereignis boxen/geaendert
# --------------------------------------------------------------------------


async def test_boxen_list_hat_ladeschutz_soll_und_reicht_den_status_durch(admin, normal, integration, uhr, box_fabrik):
    box = box_fabrik("box1")
    status = await box.status(ladeschutz={"soll": "an", "bis": None, "abgelaufen": False, "an": True, "ist": True, "notregel": False}, laedt=False)
    for client in (admin, normal):
        b = {x["box"]: x for x in (await ok(client, "boxen/list"))["boxen"]}
        assert b["box1"]["ladeschutz_soll"] == {"soll": "an", "bis": None}
        assert b["box2"]["ladeschutz_soll"] == {"soll": "an", "bis": None}
        assert b["box1"]["status"] == status  # unverändert, mit ``ladeschutz`` und ``laedt``
    await ok(admin, "box/ladeschutz_setzen", box="box2", modus="aus_24h")
    b = {x["box"]: x for x in (await ok(normal, "boxen/list"))["boxen"]}
    assert b["box2"]["ladeschutz_soll"] == {"soll": "aus_bis", "bis": T0_S + 86400}
    assert b["box1"]["ladeschutz_soll"] == {"soll": "an", "bis": None}


async def test_aenderung_des_solls_meldet_boxen_geaendert(hass, admin, integration, uhr, ereignisse):
    ereignisse.clear()
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")
    await weiter(hass, T0 + timedelta(seconds=2))  # gebündelte Ereignisse
    boxen = [e for e in ereignisse if e["thema"] == "boxen" and e["art"] == "geaendert" and e["daten"]["box"] == "box1"]
    assert boxen and boxen[-1]["daten"]["ladeschutz_soll"] == {"soll": "aus", "bis": None}
    ereignisse.clear()
    await ok(admin, "box/ladeschutz_setzen", box="box1", modus="aus")  # keine Änderung, kein Ereignis
    await weiter(hass, T0 + timedelta(seconds=4))
    assert not [e for e in ereignisse if e["thema"] == "boxen" and e["art"] == "geaendert"]


# --------------------------------------------------------------------------
# Auswahl „Ladeschutz“ (MQTT-Discovery) und ui/ladeschutz
# --------------------------------------------------------------------------


def erwartete_discovery(box: str) -> dict[str, Any]:
    return {
        "name": "Ladeschutz",
        "unique_id": f"tobibox_{box}_ladeschutz",
        "has_entity_name": True,
        "options": ["An", "24 Stunden aus", "Aus"],
        "state_topic": f"tobibox/{box}/vorgaben",
        "value_template": "{% if value_json.ladeschutz.soll == 'aus_bis' %}24 Stunden aus{% elif value_json.ladeschutz.soll == 'aus' %}Aus{% else %}An{% endif %}",
        "command_topic": f"tobibox/{box}/ui/ladeschutz",
        "device": {"identifiers": [f"tobibox_{box}"]},
    }


async def test_discovery_nachricht_genau_nach_vertrag(integration, box_fabrik):
    for name in ("box1", "box2"):
        thema = f"homeassistant/select/tobibox_{name}/ladeschutz/config"
        daten = box_fabrik(name).nachrichten(thema)
        assert daten and all(d == erwartete_discovery(name) for d in daten)
        assert "availability_topic" not in daten[0] and set(daten[0]["device"]) == {"identifiers"}
        eintraege = {(q, r) for t, _n, q, r in box_fabrik(name).veroeffentlicht() if t == thema}
        assert eintraege == {(1, True)}
    assert json.loads(discovery_nachricht("box1")) == erwartete_discovery("box1")


async def test_discovery_beim_wiederverbinden_und_nie_geloescht(integration, box_fabrik):
    box = box_fabrik("box1")
    thema = "homeassistant/select/tobibox_box1/ladeschutz/config"
    n = len(box.nachrichten(thema))
    await integration.nachholen()
    assert len(box.nachrichten(thema)) == n + 1
    assert all(n != "" and n is not None for n in box.nachrichten(thema))  # nie eine leere Nutzlast (Löschen)


async def test_ui_ladeschutz_gueltig(hass, integration, uhr, box_fabrik):
    box = box_fabrik("box1")
    await box.ui("ladeschutz", "Aus")
    assert integration.vorgaben.soll("box1") == {"soll": "aus", "bis": None}
    assert integration.vorgaben.daten["box1"]["ladeschutz"]["geaendert_von"] is None
    await box.ui("ladeschutz", "24 Stunden aus")
    assert integration.vorgaben.soll("box1") == {"soll": "aus_bis", "bis": T0_S + 86400}
    assert nachrichten(box)[-1] == {"v": 1, "ladeschutz": {"soll": "aus_bis", "bis": T0_S + 86400}}
    await box.ui("ladeschutz", "An")
    assert integration.vorgaben.soll("box1") == {"soll": "an", "bis": None}
    assert nachrichten(box)[-1] == {"v": 1, "ladeschutz": {"soll": "an"}}


@pytest.mark.parametrize("nutzlast", ["aus", "AN", "Ein", "", "24 Stunden aus ", "PRESS"])
async def test_ui_ladeschutz_ungueltig_wird_ignoriert_und_gewarnt(integration, uhr, box_fabrik, caplog, nutzlast):
    box = box_fabrik("box1")
    n = len(nachrichten(box))
    with caplog.at_level(logging.WARNING, logger="custom_components.tobibox.vorgaben"):
        await box.ui("ladeschutz", nutzlast)
    assert integration.vorgaben.soll("box1") == {"soll": "an", "bis": None}
    assert "box1" not in integration.vorgaben.daten
    assert len(nachrichten(box)) == n
    assert any("unbekannte Wahl" in r.message for r in caplog.records)


async def test_ui_ladeschutz_unbekannte_box_wird_ignoriert(integration, uhr, box_fabrik):
    await box_fabrik("box9").ui("ladeschutz", "Aus")
    assert "box9" not in integration.vorgaben.daten
