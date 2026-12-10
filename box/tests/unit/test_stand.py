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


def test_import_von_tobibox_ohne_current_gibt_rueckfall():
    import tobibox

    assert tobibox.__version__ == "0.0.0" and tobibox.__commit__ is None  # Mac und CI: es gibt kein ``/opt/tobibox/current``


@pytest.mark.parametrize("v,ok", [("0.2.1", True), ("1234.0.9999", True), ("12345.0.0", False), ("0.2", False), ("0.2.1\n", False), ("0.2.1 ", False), ("a.b.c", False), ("٠.٢.١", False)])
def test_version_form(v, ok):
    assert stand.ist_version(v) is ok


def test_commit_form():
    assert stand.ist_commit(COMMIT) and not stand.ist_commit(COMMIT + "\n") and not stand.ist_commit(None)


def test_numerischer_vergleich():
    assert stand.version_tupel("0.10.0") > stand.version_tupel("0.9.9")
    assert stand.version_tupel("0.2.1") > stand.version_tupel("0.2.0")
    assert stand.version_tupel("0.2.0") == stand.version_tupel("0.2.0")
