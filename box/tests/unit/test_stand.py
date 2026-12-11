"""``stand.py``: ``VERSION`` des laufenden Standes lesen (``data-model.md``, Abschnitt 6), strenge Formen, Rückfall ``0.0.0``."""

from __future__ import annotations

import json
import os

import pytest

from tobibox import stand

COMMIT = "b7827b2c1d4e5f60718293a4b5c6d7e8f9012345"


def schreibe(pfad, **felder):
    d = {"version": "0.2.1", "commit": COMMIT, "abstand": 0, "geaendert": False}
    d.update(felder)
    pfad.write_text(json.dumps(d) + "\n", encoding="utf-8")
    return pfad


def test_liest_gueltige_datei(tmp_path):
    s = stand.lese(schreibe(tmp_path / "VERSION"))
    assert s == stand.Stand("0.2.1", COMMIT, 0, False)


@pytest.mark.parametrize("kaputt", [
    {"version": "0.2"}, {"version": "0.2.1\n"}, {"version": "٠.٢.١"}, {"version": 3},
    {"commit": "B7827B2C1D4E5F60718293A4B5C6D7E8F9012345"}, {"commit": COMMIT[:39]}, {"commit": COMMIT + "\n"},
    {"abstand": -1}, {"abstand": True}, {"abstand": "0"}, {"geaendert": 1}, {"geaendert": "nein"},
])
def test_strenge_pruefung(tmp_path, kaputt):
    assert stand.lese(schreibe(tmp_path / "VERSION", **kaputt)) is None


def test_fehlendes_feld_ist_ungueltig(tmp_path):
    p = tmp_path / "VERSION"
    p.write_text(json.dumps({"version": "0.2.1", "commit": COMMIT}), encoding="utf-8")
    assert stand.lese(p) is None


@pytest.mark.parametrize("inhalt", [b"", b"kein json", b"[1]", b"\xff\xfe", b"{" + b" " * 2000 + b"}"])
def test_kaputte_datei_ist_nicht_vorhanden(tmp_path, inhalt):
    p = tmp_path / "VERSION"
    p.write_bytes(inhalt)
    assert stand.lese(p) is None


def test_fehlende_datei_und_ordner(tmp_path):
    assert stand.lese(tmp_path / "gibt-es-nicht") is None
    assert stand.lese(tmp_path) is None


def test_symlink_wird_nicht_gelesen(tmp_path):
    echt = schreibe(tmp_path / "echt")
    (tmp_path / "VERSION").symlink_to(echt)
    assert stand.lese(tmp_path / "VERSION") is None


def test_pfad_ueber_current_darf_ein_symlink_sein(tmp_path):
    (tmp_path / "releases" / "0.2.1").mkdir(parents=True)
    schreibe(tmp_path / "releases" / "0.2.1" / "VERSION")
    os.symlink("releases/0.2.1", tmp_path / "current")
    assert stand.lese(tmp_path / "current" / "VERSION").version == "0.2.1"


def test_lade_rueckfall(tmp_path):
    assert stand.lade(tmp_path / "nichts") == ("0.0.0", None)
    assert stand.lade(schreibe(tmp_path / "VERSION")) == ("0.2.1", COMMIT)


def test_lade_ohne_pfad_hat_keinen_current_noetig(tmp_path, monkeypatch):
    """CU1-8: gilt auch auf der Box selbst (dort gibt es ``/opt/tobibox/current``): beide Orte werden umgelenkt."""
    monkeypatch.setattr(stand, "STAND_DATEI", tmp_path / "nichts" / "VERSION")
    monkeypatch.setattr(stand.sys, "prefix", str(tmp_path / "kein" / "venv"))
    assert stand.lade() == ("0.0.0", None)


def test_cu1_2_version_kommt_aus_dem_ordner_des_eigenen_standes_nicht_aus_current(tmp_path, monkeypatch):
    eigener = tmp_path / "releases" / "0.2.2"
    (eigener / "venv").mkdir(parents=True)
    schreibe(eigener / "VERSION", version="0.2.2")
    schreibe(tmp_path / "current-VERSION", version="0.2.1")  # der alte Stand hinter ``current``
    monkeypatch.setattr(stand, "STAND_DATEI", tmp_path / "current-VERSION")
    monkeypatch.setattr(stand.sys, "prefix", str(eigener / "venv"))
    assert stand.lade() == ("0.2.2", COMMIT)


def test_cu1_2_kaputte_eigene_version_faellt_nicht_auf_current_zurueck_wenn_sie_da_ist(tmp_path, monkeypatch):
    eigener = tmp_path / "releases" / "0.2.2"
    (eigener / "venv").mkdir(parents=True)
    (eigener / "VERSION").write_text("{kaputt")
    schreibe(tmp_path / "current-VERSION", version="0.2.1")
    monkeypatch.setattr(stand, "STAND_DATEI", tmp_path / "current-VERSION")
    monkeypatch.setattr(stand.sys, "prefix", str(eigener / "venv"))
    assert stand.lade() == ("0.0.0", None)  # sonst gälte der alte Stand als der neue


def test_cu1_2_ohne_eigene_version_gilt_current(tmp_path, monkeypatch):
    schreibe(tmp_path / "current-VERSION", version="0.2.1")
    monkeypatch.setattr(stand, "STAND_DATEI", tmp_path / "current-VERSION")
    monkeypatch.setattr(stand.sys, "prefix", str(tmp_path / "irgendwo" / "venv"))
    assert stand.lade() == ("0.2.1", COMMIT)


def test_cu1_10_standard_toene_im_gebauten_stand(tmp_path):
    modul = tmp_path / "releases" / "x" / "venv" / "lib" / "python3.11" / "site-packages" / "tobibox" / "app.py"
    modul.parent.mkdir(parents=True)
    (tmp_path / "releases" / "x" / "sounds").mkdir()
    assert stand.standard_toene(modul, prefix=tmp_path / "releases" / "x" / "venv") == tmp_path / "releases" / "x" / "sounds"


def test_cu1_10_standard_toene_im_quellbaum(tmp_path):
    modul = tmp_path / "box" / "src" / "tobibox" / "app.py"
    modul.parent.mkdir(parents=True)
    (tmp_path / "box" / "sounds").mkdir()
    assert stand.standard_toene(modul, prefix=tmp_path / "nichts" / "venv") == tmp_path / "box" / "sounds"


@pytest.mark.parametrize("v,ok", [("0.2.1", True), ("1234.0.9999", True), ("12345.0.0", False), ("0.2", False), ("0.2.1\n", False), ("0.2.1 ", False), ("a.b.c", False), ("٠.٢.١", False), ("0.0.0", True), ("01.2.3", False), ("1.02.3", False), ("1.2.03", False), ("00.0.0", False), ("0.10.0", True)])
def test_version_form(v, ok):
    assert stand.ist_version(v) is ok


def test_commit_form():
    assert stand.ist_commit(COMMIT) and not stand.ist_commit(COMMIT + "\n") and not stand.ist_commit(None)


def test_numerischer_vergleich():
    assert stand.version_tupel("0.10.0") > stand.version_tupel("0.9.9")
    assert stand.version_tupel("0.2.1") > stand.version_tupel("0.2.0")
    assert stand.version_tupel("0.2.0") == stand.version_tupel("0.2.0")
