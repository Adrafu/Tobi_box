"""Bündeln von Ereignissen (``emit_gebuendelt``) und B11: ein Fehler in der Daten-Funktion darf den Schlüssel nicht festsetzen."""

from __future__ import annotations

import logging
from datetime import timedelta

import homeassistant.util.dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .conftest import ereignis_arten


async def test_buendeln_erstes_sofort_weitere_zusammengefasst(hass, integration, ereignisse):
    integration._buendel.clear()
    aufrufe = []

    def daten() -> dict:
        aufrufe.append(1)
        return {"n": len(aufrufe)}

    for _ in range(3):
        integration.emit_gebuendelt(("t", 1), "boxen", "geaendert", daten, 1.0)
    assert len(aufrufe) == 1 and ereignis_arten(ereignisse, "boxen") == ["geaendert"]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    await hass.async_block_till_done()
    assert len(aufrufe) == 2 and ereignis_arten(ereignisse, "boxen") == ["geaendert", "geaendert"]  # eines für die zusammengefassten
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=4))
    await hass.async_block_till_done()
    assert ("t", 1) not in integration._buendel and len(aufrufe) == 2


async def test_fehler_in_daten_fn_setzt_schluessel_nicht_fest(hass, integration, ereignisse, caplog):
    integration._buendel.clear()
    schluessel = ("t", 2)

    def kaputt() -> dict:
        raise ValueError("unerwartete Statusdaten")

    with caplog.at_level(logging.WARNING):
        integration.emit_gebuendelt(schluessel, "boxen", "geaendert", kaputt, 1.0)
    assert "konnte nicht gebildet werden" in caplog.text and "unerwartete Statusdaten" in caplog.text
    assert schluessel not in integration._buendel  # B11: nichts hängt
    integration.emit_gebuendelt(schluessel, "boxen", "geaendert", lambda: {"ok": 1}, 1.0)
    assert ereignis_arten(ereignisse, "boxen") == ["geaendert"]  # sofort wieder, ohne HA-Neustart


async def test_fehler_im_verzoegerten_zweig_setzt_schluessel_nicht_fest(hass, integration, ereignisse, caplog):
    integration._buendel.clear()
    schluessel = ("t", 3)
    zustand = {"kaputt": False}

    def daten() -> dict:
        if zustand["kaputt"]:
            raise ValueError("nachher kaputt")
        return {"ok": 1}

    integration.emit_gebuendelt(schluessel, "boxen", "geaendert", daten, 1.0)
    integration.emit_gebuendelt(schluessel, "boxen", "geaendert", daten, 1.0)  # wartet
    zustand["kaputt"] = True
    with caplog.at_level(logging.WARNING):
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
        await hass.async_block_till_done()
    assert "konnte nicht gebildet werden" in caplog.text
    assert schluessel not in integration._buendel
    zustand["kaputt"] = False
    integration.emit_gebuendelt(schluessel, "boxen", "geaendert", daten, 1.0)
    assert ereignis_arten(ereignisse, "boxen") == ["geaendert", "geaendert"]
