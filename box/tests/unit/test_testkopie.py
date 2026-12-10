"""Testkopien-Skript (``tools/testkopie.py``, P34): ``--ohne-ffmpeg`` baut ``.box/<folge>/`` mit gültiger ``stuecke.json`` (Schema 3.1). Kein ffmpeg nötig."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location("testkopie", Path(__file__).resolve().parents[2] / "tools" / "testkopie.py")
tk = importlib.util.module_from_spec(_SPEC)
sys.modules["testkopie"] = tk
_SPEC.loader.exec_module(tk)


def _lies(ordner: Path) -> dict:
    return json.loads((ordner / "stuecke.json").read_text(encoding="utf-8"))


def test_abschnitte_ohne_ffmpeg(tmp_path):
    kopie = tk.baue_testkopie(tmp_path, "Folge.MP3", None, ohne_ffmpeg=True)
    assert kopie == tmp_path / ".box" / "Folge.MP3"
    doc = _lies(kopie)
    assert tk.pruefe_stuecke(doc) == []
    assert doc["kopie_art"] == "abschnitte" and doc["v"] == 1
    assert [s["datei"] for s in doc["stuecke"]] == ["001.mp3", "002.mp3", "003.mp3"]
    assert [s["start_s"] for s in doc["stuecke"]] == [0.0, 120.0, 420.0]
    assert all("kapitel" not in s and s["titel"] is None for s in doc["stuecke"])
    for s in doc["stuecke"]:
        assert (kopie / s["datei"]).stat().st_size == s["bytes"]
    assert sorted(p.name for p in (tmp_path / ".box").iterdir()) == ["Folge.MP3"]  # kein @-Rest


def test_kapitel_ohne_ffmpeg(tmp_path):
    doc = _lies(tk.baue_testkopie(tmp_path, "F.mp3", None, kapitel=True, ohne_ffmpeg=True))
    assert tk.pruefe_stuecke(doc) == []
    assert doc["kopie_art"] == "kapitel"
    assert [s["kapitel"] for s in doc["stuecke"]] == [1, 2, 3]
    assert all(isinstance(s["titel"], str) and s["titel"] for s in doc["stuecke"])


def test_quelle_aus_vorhandener_datei_und_ersetzen(tmp_path):
    eingabe = tmp_path / "eingabe.mp3"
    eingabe.write_bytes(b"x" * 1234)
    tk.baue_testkopie(tmp_path, "F.mp3", eingabe, ohne_ffmpeg=True)
    kopie = tk.baue_testkopie(tmp_path, "F.mp3", eingabe, kapitel=True, ohne_ffmpeg=True)
    doc = _lies(kopie)
    assert doc["quelle"]["bytes"] == 1234 and doc["quelle"]["mtime_ns"] == eingabe.stat().st_mtime_ns
    assert doc["kopie_art"] == "kapitel"


def test_pruefung_erkennt_fehler(tmp_path):
    doc = _lies(tk.baue_testkopie(tmp_path, "F.mp3", None, ohne_ffmpeg=True))
    schlecht = json.loads(json.dumps(doc))
    schlecht["stuecke"][1]["start_s"] = 5.0
    assert any("start_s" in f for f in tk.pruefe_stuecke(schlecht))
    schlecht = json.loads(json.dumps(doc))
    schlecht["stuecke"][0]["kapitel"] = 1  # nur bei kopie_art kapitel
    assert any("kapitel" in f for f in tk.pruefe_stuecke(schlecht))
    schlecht = json.loads(json.dumps(doc))
    schlecht["kopie_art"] = "x"
    assert "kopie_art" in tk.pruefe_stuecke(schlecht)


def test_cli_nur_ziel(tmp_path, capsys):
    assert tk.main(["--ohne-ffmpeg", str(tmp_path)]) == 0
    assert (tmp_path / ".box" / "Testfolge.mp3" / "stuecke.json").is_file()
    with pytest.raises(SystemExit):
        tk.main([])


def test_regeln_p49(tmp_path):
    doc = _lies(tk.baue_testkopie(tmp_path, "F.mp3", None, kapitel=True, ohne_ffmpeg=True))
    ok = json.loads(json.dumps(doc))
    ok["stuecke"][0]["titel"] = None  # titel null ist auch bei kapitel erlaubt
    ok["stuecke"][1]["kapitel"] = 1  # gleiche Nummer = weiter geteiltes Kapitel
    ok["stuecke"][2]["kapitel"] = 5  # Lücken erlaubt (Zusammenlegen)
    assert tk.pruefe_stuecke(ok) == []
    schlecht = json.loads(json.dumps(ok))
    schlecht["stuecke"][2]["kapitel"] = 0
    assert any("kapitel" in f for f in tk.pruefe_stuecke(schlecht))
    schlecht = json.loads(json.dumps(ok))
    schlecht["stuecke"][1]["kapitel"] = 3
    schlecht["stuecke"][2]["kapitel"] = 2  # fallend
    assert any("kapitel" in f for f in tk.pruefe_stuecke(schlecht))
    toleranz = json.loads(json.dumps(ok))
    toleranz["stuecke"][1]["start_s"] += 0.4  # innerhalb ± 0,5 s
    assert tk.pruefe_stuecke(toleranz) == []
    toleranz["stuecke"][1]["start_s"] += 0.2  # 0,6 s daneben
    assert any("start_s" in f for f in tk.pruefe_stuecke(toleranz))
    leer = json.loads(json.dumps(ok))
    leer["stuecke"] = []
    assert "stuecke" in tk.pruefe_stuecke(leer)
    erst = json.loads(json.dumps(ok))
    erst["stuecke"][0]["start_s"] = 1.0
    assert any("start_s" in f for f in tk.pruefe_stuecke(erst))


def test_vierstellige_namen_ab_1000(tmp_path):
    stuecke = [{"datei": f"{i:04d}.mp3", "start_s": float(i - 1), "dauer_s": 1.0, "bytes": 10, "titel": None} for i in range(1, 1001)]
    doc = {"v": 1, "kopie_art": "abschnitte", "quelle": {"bytes": 1, "mtime_ns": 1, "dauer_s": 1000.0}, "kbit": 128, "stuecke": stuecke}
    assert tk.pruefe_stuecke(doc) == []
    doc["stuecke"][5]["datei"] = "006.mp3"
    assert any("datei" in f for f in tk.pruefe_stuecke(doc))


def test_tracks_pruefung_kennt_die_sortierung_von_quelle_tracks():
    """CP-3: wie ``parse_stuecke`` der Box: ``quelle.tracks`` muss natürlich sortiert sein."""
    from test_kopie_tracks import doc as tracks_doc

    d = tracks_doc()
    assert tk.pruefe_stuecke(d) == []
    d["quelle"]["tracks"].reverse()
    assert any("sortiert" in f for f in tk.pruefe_stuecke(d))
    d2 = tracks_doc()
    d2["quelle"]["tracks"][0]["datei"], d2["quelle"]["tracks"][1]["datei"] = "10 b.mp3", "9 a.mp3"  # 10 vor 9: nicht natürlich
    assert any("sortiert" in f for f in tk.pruefe_stuecke(d2))
