"""B-055: Zähler für Zeiger-Schreibungen (Schreibbudget), mit simulierter Uhr."""

from __future__ import annotations

import logging

import pytest
from test_app import FakePlayer, app  # noqa: F401 - Fixture

from tobibox import events as ev
from tobibox.clock import SimUhr
from tobibox.schreibzaehler import BUDGET_TAG, Schreibzaehler

TAG_S = 86400.0
MITTAG = 1_700_000_000.0 + 43200  # mitten am Tag, damit eine Zeitzone den Tageswechsel nicht verschiebt


@pytest.fixture
def aufzeichnung():
    liste: list[logging.LogRecord] = []

    class H(logging.Handler):
        def emit(self, record):
            if getattr(record, "ereignis", "") == "schreibbudget":
                liste.append(record)

    log = logging.getLogger("tobibox")
    h, alt, alt_level = H(), log.handlers[:], log.level
    log.handlers = [h]
    log.setLevel(logging.DEBUG)
    yield liste
    log.handlers = alt
    log.setLevel(alt_level)


def daten(z):
    return z.daten


def test_tageswechsel_schreibt_eine_zeile_mit_der_tageszahl(aufzeichnung):
    uhr, z = SimUhr(wall=MITTAG), Schreibzaehler()
    for _ in range(5):
        z.zaehle(uhr.jetzt())
        uhr.vor(60)
    z.tick(uhr.jetzt())
    assert aufzeichnung == []  # derselbe Tag: keine Zeile
    uhr.vor(TAG_S)
    z.tick(uhr.jetzt())
    assert len(aufzeichnung) == 1
    assert aufzeichnung[0].levelname == "INFO"
    assert daten(aufzeichnung[0])["zeiger"] == 5 and daten(aufzeichnung[0])["budget"] == BUDGET_TAG
    assert z.anzahl == 0
    z.zaehle(uhr.jetzt())
    assert z.anzahl == 1  # der neue Tag zählt von vorn


def test_ueber_dem_budget_ist_die_zeile_eine_warnung(aufzeichnung):
    uhr, z = SimUhr(wall=MITTAG), Schreibzaehler()
    for _ in range(BUDGET_TAG + 1):
        z.zaehle(uhr.jetzt())
    uhr.vor(TAG_S)
    z.tick(uhr.jetzt())
    assert [r.levelname for r in aufzeichnung] == ["WARNING"]
    assert daten(aufzeichnung[0])["zeiger"] == BUDGET_TAG + 1 and daten(aufzeichnung[0])["grund"] == "tageswechsel"


def test_genau_am_budget_ist_noch_keine_warnung(aufzeichnung):
    uhr, z = SimUhr(wall=MITTAG), Schreibzaehler()
    for _ in range(BUDGET_TAG):
        z.zaehle(uhr.jetzt())
    z.abschluss(uhr.jetzt())
    assert [r.levelname for r in aufzeichnung] == ["INFO"]


def test_herunterfahren_schreibt_den_stand_des_tages(aufzeichnung):
    uhr, z = SimUhr(wall=MITTAG), Schreibzaehler()
    z.zaehle(uhr.jetzt())
    z.zaehle(uhr.jetzt())
    z.abschluss(uhr.jetzt())
    assert len(aufzeichnung) == 1 and daten(aufzeichnung[0])["zeiger"] == 2 and daten(aufzeichnung[0])["grund"] == "herunterfahren"


def test_uhr_nicht_ok_zaehlt_weiter_ohne_tageswechsel(aufzeichnung):
    uhr, z = SimUhr(wall=MITTAG, zeit_ok=False), Schreibzaehler()
    z.zaehle(uhr.jetzt())
    uhr.vor(3 * TAG_S)
    z.zaehle(uhr.jetzt())
    assert aufzeichnung == [] and z.anzahl == 2
    uhr.zeit_ok = True
    z.zaehle(uhr.jetzt())  # erster verlässlicher Tag: die bisherigen Schreibungen gehören dazu
    assert aufzeichnung == [] and z.anzahl == 3
    z.abschluss(uhr.jetzt())
    assert len(aufzeichnung) == 1


async def test_app_zaehlt_nur_echte_schreibungen_und_meldet_beim_beenden(app, aufzeichnung):  # noqa: F811
    uhr = SimUhr(wall=MITTAG)
    app.uhr = uhr
    z = lambda pos: ev.ZeigerSpeichern("serie", "s", "f", None, 0, pos, "pause")  # noqa: E731
    app._zeiger_uebergeben(z(1.0), 0.0)
    app._zeiger_uebergeben(z(1.0), 0.0)  # unverändert: keine Schreibung, kein Zählen
    app._zeiger_uebergeben(z(2.0), 0.0)
    await app._leere_zeiger()
    assert app.schreibzaehler.anzahl == app.resume.schreibungen == 2
    app.schreibzaehler.abschluss(app.uhr.jetzt())
    assert len(aufzeichnung) == 1
