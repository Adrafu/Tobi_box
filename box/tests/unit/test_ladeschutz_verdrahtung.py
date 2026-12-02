"""Ladeschutz: Konfiguration, ``sim power --ladeschutz``, ``app`` und ``idle`` mit ``notregel=True`` am Strom (Design ``akku-ladeschutz.md`` 4.1, 4.6)."""

from __future__ import annotations

import io

import pytest
from fixtures.dienst import baue_dienst, mqtt_abschnitt, netz_strom_abschnitt
from test_idle import Rahmen

from tobibox import cli
from tobibox import config as konfig_modul
from tobibox import events as ev
from tobibox.ladeschutz import Ladeschutz
from tobibox.sim import Ungueltig

# --- Konfiguration ---------------------------------------------------------------------------------------------------------


def test_konfiguration_ladeschutz_vorgabe_true_und_notbremse():
    basis = {"pfade": {"zustand": "/tmp/z", "medien": "/tmp/m"}}
    assert konfig_modul.pruefe({**basis, "strom": {"quelle": "pisugar"}}).strom.ladeschutz is True
    assert konfig_modul.pruefe({**basis, "strom": {"quelle": "pisugar", "ladeschutz": False}}).strom.ladeschutz is False
    for falsch in ("nein", 0, 1, None):
        with pytest.raises(konfig_modul.KonfigFehler):
            konfig_modul.pruefe({**basis, "strom": {"quelle": "pisugar", "ladeschutz": falsch}})


# --- tobibox sim power --ladeschutz ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "argv, erwartet",
    [
        (["power", "--ladeschutz", "aus"], {"befehl": "strom", "ladeschutz": False}),
        (["power", "--ladeschutz", "an"], {"befehl": "strom", "ladeschutz": True}),
        (["power", "--charger", "on", "--ladeschutz", "an"], {"befehl": "strom", "lader": True, "ladeschutz": True}),
    ],
)
def test_sim_power_ladeschutz_baut_die_zeile(tmp_path, kurz, monkeypatch, argv, erwartet):
    toml = tmp_path / "t.toml"
    toml.write_text(f'[pfade]\nzustand = "{kurz}"\nmedien = "{kurz}"\n')
    gesendet = []
    monkeypatch.setattr(cli, "_frage_socket", lambda pfad, zeile: gesendet.append(zeile) or {"ok": True})
    assert cli.main(["sim", "--config", str(toml), *argv], io.StringIO()) == 0
    assert gesendet == [erwartet]


@pytest.mark.parametrize("argv", [["power", "--ladeschutz", "vielleicht"], ["power", "--ladeschutz", "an", "--source", "leser", "--charger", "on"]])
def test_sim_power_ladeschutz_lehnt_falsches_ab(tmp_path, kurz, argv, capsys):
    toml = tmp_path / "t.toml"
    toml.write_text(f'[pfade]\nzustand = "{kurz}"\nmedien = "{kurz}"\n')
    with pytest.raises(SystemExit) as e:
        cli.main(["sim", "--config", str(toml), *argv], io.StringIO())
    assert e.value.code == 2


# --- app und sim ------------------------------------------------------------------------------------------------------------


@pytest.fixture
async def d(tmp_path, kurz, monkeypatch):
    dienst = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt())
    await dienst.app.starte()
    yield dienst
    await dienst.app.beende()


async def test_app_baut_ladeschutz_mit_datei_im_zustandsverzeichnis(d):
    a = d.app
    assert isinstance(a.ladeschutz, Ladeschutz) and a.power.ladeschutz is a.ladeschutz
    assert a.ladeschutz.pfad == d.zustand / "vorgaben.json"
    assert a.power.treiber.ladeschutz_gesetzt == [True]  # Vorgabe ``an``, beim Start gesetzt


async def test_sim_ladeschutz_aus_ist_verloren_und_power_setzt_neu(d):
    t = d.app.power.treiber
    assert (await d.sim(befehl="strom", ladeschutz=False)) == {"ok": True}
    assert t._ladeschutz is False  # von außen weggenommen
    d.app.power._ls_naechster = None  # der Rückzug nach dem ersten Setzen läuft in Echtzeit: hier nicht abwarten
    await d.app.power.pruefe()  # die nächste Messung
    assert t._ladeschutz is True and t.ladeschutz_gesetzt == [True, True]
    with pytest.raises(Ungueltig, match="ladeschutz ungueltig"):
        await d.sim(befehl="strom", ladeschutz="ja")
    assert (await d.sim(befehl="strom", ladeschutz=False, lader=True, akku=50)) == {"ok": True}
    assert d.app.power.am_lader is True and d.app.power.akku == 50


async def test_ohne_strom_gibt_es_keinen_ladeschutz(tmp_path, kurz, monkeypatch):
    dienst = baue_dienst(tmp_path, kurz, monkeypatch)
    assert dienst.app.ladeschutz is None and dienst.app.power is None


async def test_mit_mqtt_und_strom_ist_der_rueckruf_verdrahtet(tmp_path, kurz, monkeypatch):
    dienst = baue_dienst(tmp_path, kurz, monkeypatch, netz_strom_abschnitt() + mqtt_abschnitt(1))
    a = dienst.app
    assert a.ha is not None and a.ha.ladeschutz is a.ladeschutz
    assert a.power.bei_ladeschutz == a.ha.ladeschutz_geaendert


# --- idle: ``notregel=True`` gilt auch am Strom ----------------------------------------------------------------------------


def test_idle_tiefstand_am_strom_ohne_notregel_wird_ignoriert():
    r = Rahmen(strom=True)
    assert r.sende(ev.AkkuTiefstand()) == []
    assert r.sende(ev.AkkuWarnung()) == []


def test_idle_tiefstand_mit_notregel_faehrt_am_strom_herunter():
    r = Rahmen(strom=True)
    assert r.sende(ev.AkkuTiefstand(notregel=True)) == [ev.TonSpielen("akku_leer"), ev.HerunterfahrenAngefordert("akku_tiefstand")]
    assert r.modus == "herunterfahren"


def test_idle_warnung_mit_notregel_gibt_ton_und_ring_am_strom():
    r = Rahmen(strom=True)
    assert r.sende(ev.AkkuWarnung(notregel=True)) == [ev.TonSpielen("akku_warnung"), ev.AkkuAnzeigen("akku_warnung", 5.0)]


def test_idle_ohne_strom_bleibt_alles_wie_zuvor():
    r = Rahmen(strom=False)
    assert r.sende(ev.AkkuWarnung()) == [ev.TonSpielen("akku_warnung"), ev.AkkuAnzeigen("akku_warnung", 5.0)]
    assert r.sende(ev.AkkuTiefstand(notregel=False)) == [ev.TonSpielen("akku_leer"), ev.HerunterfahrenAngefordert("akku_tiefstand")]


def test_ereignisse_haben_notregel_vorgabe_false():
    assert ev.AkkuTiefstand().notregel is False and ev.AkkuWarnung().notregel is False
    assert ev.AkkuTiefstand() == ev.AkkuTiefstand(False) and ev.AkkuTiefstand(True) != ev.AkkuTiefstand()


def test_idle_tiefstand_mit_notregel_bei_wiedergabe_am_strom_ton_ausblenden_herunterfahren():
    """Wie ohne Strom (Entscheidung Z, 11.11.): erst die Durchsage, dann 2 s ausblenden, dann herunterfahren."""
    from test_idle import AUSSCHALT_AUSBLENDEN_S, belegt

    r = Rahmen(strom=True)
    belegt(r)
    assert r.sende(ev.AkkuTiefstand(notregel=True)) == [ev.TonSpielen("akku_leer")]
    assert r.sende(ev.TonFolgeEnde()) == [ev.AusschaltenAusblenden(AUSSCHALT_AUSBLENDEN_S)]
    assert r.vor(AUSSCHALT_AUSBLENDEN_S + 0.1) == [ev.HerunterfahrenAngefordert("akku_tiefstand")]
    assert r.modus == "herunterfahren"
