"""Prüfpunkte und Tonfolge der Status-Admin-Karte (core-interface.md, 12.3)."""

from __future__ import annotations

import wave
from pathlib import Path

import pytest

from tobibox import events as ev
from tobibox import selftest as st

SOUNDS = Path(__file__).resolve().parents[2] / "sounds"


def serie(sid="a", typ="normal", folgen=("1.mp3",)):
    return ev.Serie(id=sid, name=sid, typ=typ, ordner=sid, folgen=tuple(folgen))


GUT = (serie(), serie("b"))


@pytest.mark.parametrize("wert,ok", [("ok", True), ("simulation", True), ("getrennt", False), ("fehler", False)])
def test_leser(wert, ok):
    assert st.pruefe_leser(wert).ok is ok


@pytest.mark.parametrize("serien,ok", [
    (GUT, True),
    (None, False),
    ((), True),  # Ohne Überraschung: nur „Medienordner lesbar“ zählt, eine Überraschungs-Serie wird nicht mehr verlangt
    ((serie(),), True),
    ((serie(folgen=()),), True),
])
def test_medien(serien, ok):
    assert st.pruefe_medien(serien).ok is ok


@pytest.mark.parametrize("netz,ha,ok", [
    ("home", True, True), ("hotspot", True, True), ("home", False, False), ("offline", True, False), ("offline", False, False),
])
def test_netz(netz, ha, ok):
    assert st.pruefe_netz(netz, ha).ok is ok


@pytest.mark.parametrize("frei,verloren,ok", [
    (500, False, True), (499, False, False), (5000, True, False), (None, False, False),
])
def test_speicher(frei, verloren, ok):
    assert st.pruefe_speicher(frei, verloren).ok is ok


def test_tonfolge_reihenfolge_und_toene():
    ps = [st.Pruefpunkt("leser", True, ""), st.Pruefpunkt("medien", False, ""),
          st.Pruefpunkt("netz", True, ""), st.Pruefpunkt("speicher", False, "")]
    assert st.tonfolge(ps) == ["pruef_leser_ok", "pruef_medien_fehler", "pruef_netz_ok", "pruef_speicher_fehler"]


def test_tonfolge_leser_simulation_hat_einen_eigenen_ton():
    assert st.pruefe_leser("simulation").ton == "pruef_leser_simulation"
    assert st.pruefe_leser("ok").ton == "pruef_leser_ok"
    assert st.pruefe_leser("getrennt").ton == "pruef_leser_fehler"
    assert st.tonfolge([st.pruefe_leser("simulation"), st.pruefe_netz("offline", False)]) == [
        "pruef_leser_simulation", "pruef_netz_fehler"]


def test_pruefroutine_ohne_leser_ist_simulation(tmp_path):
    (tmp_path / "leer").mkdir()
    b = st.pruefe(tmp_path / "leer")
    assert [p.name for p in b.punkte] == list(st.PUNKTE)
    assert b.punkte[0].ok and b.punkte[0].detail == "simulation"
    assert b.punkte[1].ok and not b.punkte[2].ok  # leerer, aber lesbarer Medienordner ist in Ordnung (Ohne Überraschung); offline
    assert b.toene[:3] == ["pruef_leser_simulation", "pruef_medien_ok", "pruef_netz_fehler"]
    assert b.als_dict()["ok"] is False


def test_pruefroutine_medienordner_fehlt(tmp_path):
    b = st.pruefe(tmp_path / "nix", leser="getrennt", netz="home", ha_verbunden=True)
    assert b.toene[:3] == ["pruef_leser_fehler", "pruef_medien_fehler", "pruef_netz_ok"]


def test_pruefroutine_speicher_grenze(tmp_path):
    b = st.pruefe(tmp_path, min_frei_mb=10**9)
    assert b.punkte[3].ok is False


@pytest.mark.parametrize("name", ["pruef_ok", "pruef_fehler"])
def test_wavs_vorhanden(name):
    with wave.open(str(SOUNDS / f"{name}.wav")) as w:
        assert w.getnframes() > 0


# --- eine Stelle für Medien und Speicher (Befund 13) -------------------------------------------------


def test_messe_liest_den_ordner_leise_und_ohne_die_handler_zu_tauschen(tmp_path):
    import io
    import logging

    from fixtures.audio import erzeuge_medien

    from tobibox import eventlog

    medien = erzeuge_medien(tmp_path / "m")
    strom = io.StringIO()
    eventlog.einrichten(ziel="stdout", ebene="DEBUG", strom=strom)
    try:
        handler = list(logging.getLogger("tobibox").handlers)
        m = st.messe(medien)
        assert list(logging.getLogger("tobibox").handlers) == handler
    finally:
        eventlog.logger().handlers.clear()
    assert m.bibliothek is not None and len(m.serien) == 3 and m.frei_mb is not None
    assert strom.getvalue() == ""
    assert st.pruefe_medien(m.serien).ok


def test_messe_nimmt_die_geladene_bibliothek_ohne_den_ordner_neu_zu_lesen(tmp_path, monkeypatch):
    from fixtures.audio import erzeuge_medien

    from tobibox import library

    medien = erzeuge_medien(tmp_path / "m")
    bib = library.lade_bibliothek(medien, leise=True)

    def verboten(*a, **k):
        raise AssertionError("darf nicht neu lesen")

    monkeypatch.setattr(library, "lade_bibliothek", verboten)
    assert st.messe(medien, bib).bibliothek is bib


def test_messe_ordner_fehlt_ist_nicht_lesbar(tmp_path):
    m = st.messe(tmp_path / "gibt-es-nicht")
    assert m.bibliothek is None and m.serien is None and not st.pruefe_medien(m.serien).ok


def test_pruefe_und_cli_bewerten_die_medien_gleich(tmp_path):
    from fixtures.audio import erzeuge_serie

    from tobibox import cli
    from tobibox import config as konfig_modul

    medien = tmp_path / "m"
    erzeuge_serie(medien, "rabe", ["a.wav"], serie_id="3f9a1c07b2d4", name="Rabe")
    zustand = tmp_path / "var"
    zustand.mkdir()
    toml = tmp_path / "tobibox.toml"
    toml.write_text(f'[pfade]\nzustand = "{zustand}"\nmedien = "{medien}"\n', encoding="utf-8")
    assert st.pruefe(medien).punkte[1].ok  # ohne Überraschungs-Serie in Ordnung
    assert cli.sammle_status(konfig_modul.lade(toml))["medien"]["zustand"] == "ok"
    weg = tmp_path / "gibt-es-nicht"  # Medienordner nicht lesbar: beide sagen Fehler
    toml.write_text(f'[pfade]\nzustand = "{zustand}"\nmedien = "{weg}"\n', encoding="utf-8")
    assert not st.pruefe(weg).punkte[1].ok
    assert cli.sammle_status(konfig_modul.lade(toml))["medien"]["zustand"] == "FEHLER"


def test_messe_und_pruefe_geben_den_teilfolgen_pfad_an_die_bibliothek(tmp_path):
    """W1-3: ``tobibox status`` und die Prüfroutine lesen ``var/teilfolgen.json`` wie der Dienst (Teilfolge = Soll-Liste)."""
    import json

    from fixtures.audio import erzeuge_folge_ordner, schreibe_serie_json

    serie = tmp_path / "medien" / "baer"
    serie.mkdir(parents=True)
    schreibe_serie_json(serie, "8c21d5e9a0b7", "Bär", ["cd"])
    erzeuge_folge_ordner(serie, "cd", ["01.wav"])
    tf = tmp_path / "teilfolgen.json"
    tf.write_text(json.dumps({"schema_version": 1, "folgen": {"baer/cd": ["01.wav", "02.wav"]}}), encoding="utf-8")
    ohne = st.messe(tmp_path / "medien").bibliothek.serie("8c21d5e9a0b7")
    mit = st.messe(tmp_path / "medien", teilfolgen=tf).bibliothek.serie("8c21d5e9a0b7")
    assert not ohne.fehlende_tracks and dict(mit.fehlende_tracks) == {"cd": frozenset({"cd/02.wav"})}
    assert st.pruefe(tmp_path / "medien", teilfolgen=tf) is not None
