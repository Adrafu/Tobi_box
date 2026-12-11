"""B-213: ``stuecke_zaehlen`` in ``box/tools/test_helfer.sh`` (Muster trifft Serie oder Folge)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
HELFER = REPO / "box" / "tools" / "test_helfer.sh"

pytestmark = pytest.mark.skipif(not shutil.which("bash"), reason="bash fehlt")


def _zaehlen(medien: Path, muster: str) -> str:
    env = dict(
        os.environ,
        TOBIBOX_MEDIEN=str(medien),
        TOBIBOX_ZAEHLEN_RUNDEN="1",
        TOBIBOX_ZAEHLEN_PAUSE="0",
    )
    r = subprocess.run(
        ["bash", "-c", f'source "{HELFER}"; stuecke_zaehlen "$1"', "x", muster],
        capture_output=True, text=True, env=env, timeout=30,
    )
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


@pytest.fixture
def medien(tmp_path: Path) -> Path:
    folge = tmp_path / "Hoerspiele" / "Serie Alpha" / ".box" / "Folge Zwei Sturm"
    folge.mkdir(parents=True)
    (folge / "001.mp3").write_bytes(b"x")
    (folge / "002.mp3").write_bytes(b"x")
    (folge / "stuecke.json").write_text("{}")
    anderes = tmp_path / "Hoerspiele" / "Serie Beta" / ".box" / "Folge Eins"
    anderes.mkdir(parents=True)
    (anderes / "001.mp3").write_bytes(b"x")
    # mp3 ausserhalb von .box darf nie zaehlen
    (tmp_path / "Hoerspiele" / "Serie Alpha" / "Original Sturm.mp3").write_bytes(b"x")
    return tmp_path


def test_muster_trifft_serienordner(medien):
    assert _zaehlen(medien, "alpha").endswith("mp3: 2  stuecke.json: ja")


def test_muster_trifft_namen_der_folge(medien):
    assert _zaehlen(medien, "Zwei Sturm").endswith("mp3: 2  stuecke.json: ja")


def test_muster_ohne_treffer(medien):
    assert _zaehlen(medien, "gibtsnicht").endswith("mp3: 0  stuecke.json: nein")


def test_folge_ohne_json(medien):
    assert _zaehlen(medien, "Folge Eins").endswith("mp3: 1  stuecke.json: nein")


def test_ohne_box_ordner(tmp_path):
    assert _zaehlen(tmp_path, "x").endswith("mp3: 0  stuecke.json: nein")
