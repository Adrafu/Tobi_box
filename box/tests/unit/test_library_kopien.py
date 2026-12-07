"""Bibliothek mit Box-Kopien (``docs/designs/schneller-start.md`` 5.3; P46, P48, P52): Folge aus Stücken über ``stuecke.json``."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from tobibox import library

_spec = importlib.util.spec_from_file_location("testkopie", Path(__file__).resolve().parents[2] / "tools" / "testkopie.py")
testkopie = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("testkopie", testkopie)
_spec.loader.exec_module(testkopie)

F = "Buch.mp3"
SJ = {"schema_version": 1, "id": "reihe", "name": "Reihe", "typ": "normal", "folgen": [F, "Zwei.mp3"], "angelegt_am": "2025-01-01T00:00:00Z"}
KOPIEN = {"reihe": frozenset({F})}


def baue(tmp_path, *, original=True, kapitel=False, stuecke_da=3):
    o = tmp_path / "medien" / "reihe"
    o.mkdir(parents=True)
    (o / "serie.json").write_text(json.dumps(SJ))
    if original:
        (o / F).write_bytes(b"x" * 100)
    (o / "Zwei.mp3").write_bytes(b"y" * 100)
    testkopie.baue_testkopie(o, F, None, kapitel=kapitel, ohne_ffmpeg=True)
    for i in range(stuecke_da + 1, 4):
        (o / ".box" / F / f"{i:03d}.mp3").unlink()
    return tmp_path / "medien"


def serie(medien, kopien=KOPIEN):
    b = library.lade_bibliothek(medien, kopien=kopien, leise=True)
    return next(s for s in b.serien if s.id == "reihe")


def test_vollstaendige_kopie_ist_die_fassung_der_folge(tmp_path):
    s = serie(baue(tmp_path))
    assert s.kopie_art == {F: "abschnitte"}
    assert s.tracks[F] == tuple(f".box/{F}/{i:03d}.mp3" for i in (1, 2, 3))
    assert s.start_s[F] == (0.0, 120.0, 420.0)
    assert s.dauern[F] == (120.0, 300.0, 300.0)  # P52: ``dauer_s`` aus ``stuecke.json``
    assert not s.fehlende_tracks.get(F)
    assert s.tracks["Zwei.mp3"] == ("Zwei.mp3",) and "Zwei.mp3" not in s.kopie_art


def test_kapitel_nummern_je_stueck(tmp_path):
    s = serie(baue(tmp_path, kapitel=True))
    assert s.kopie_art[F] == "kapitel" and s.kapitel_nr[F] == (1, 2, 3)


def test_ohne_eintrag_in_kopien_gilt_das_original_start_s_ist_trotzdem_da(tmp_path):
    s = serie(baue(tmp_path), kopien={})
    assert F not in s.kopie_art and s.tracks[F] == (F,)
    assert s.start_s[F] == (0.0, 120.0, 420.0)  # P48: auch für eine Kopie ohne Eintrag (Rückweg)


def test_unvollstaendige_kopie_mit_original_gilt_nicht(tmp_path):
    s = serie(baue(tmp_path, stuecke_da=2))
    assert F not in s.kopie_art and s.tracks[F] == (F,)


def test_teilfolge_aus_stuecken_wenn_das_original_lokal_fehlt(tmp_path):
    s = serie(baue(tmp_path, original=False, stuecke_da=2))
    assert s.kopie_art[F] == "abschnitte" and F in s.folgen
    assert s.fehlende_tracks[F] == frozenset({f".box/{F}/003.mp3"})  # die Soll-Liste kommt aus ``stuecke.json`` (P23)


def test_ohne_ein_einziges_stueck_fehlt_die_folge(tmp_path):
    s = serie(baue(tmp_path, original=False, stuecke_da=0))
    assert F not in s.folgen


def test_ungueltige_stuecke_json_wird_ignoriert(tmp_path):
    m = baue(tmp_path)
    (m / "reihe" / ".box" / F / "stuecke.json").write_text("{kaputt")
    s = serie(m)
    assert F not in s.kopie_art and F not in s.start_s and s.tracks[F] == (F,)


def test_box_ordner_ist_nie_eine_folge(tmp_path):
    s = serie(baue(tmp_path))
    assert ".box" not in s.folgen and all(not f.startswith(".") for f in s.folgen)
