"""AP 3.9: Konfiguration des Lautheitsangleichs (D6).

Geprüft wird der Text der Dateien und, mit einem falschen ``rsgain``, die Auswahl der Dateien in ``deploy/nas/lautheit.sh``
(Ausschlüsse, Mindestalter, Deckel, Trockenlauf). Die echte Prüfung ist die Messung am Pi und der Lauf auf dem NAS.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
NAS = REPO / "deploy" / "nas"
SKRIPT = NAS / "lautheit.sh"
MPD_DATEIEN = [REPO / "deploy" / "pi" / "mpd.conf", REPO / "box" / "config" / "mpd.mac.example.conf"]

BASH = shutil.which("bash")


def _werte(pfad: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#"):
            continue
        teile = zeile.split(None, 1)
        if len(teile) == 2:
            out[teile[0]] = teile[1].strip().strip('"')
    return out


@pytest.mark.parametrize("pfad", MPD_DATEIEN, ids=lambda p: p.name)
def test_mpd_replaygain_zeilen(pfad: Path) -> None:
    w = _werte(pfad)
    assert w["replaygain"] == "track"
    assert w["replaygain_preamp"] == "0"
    assert w["replaygain_missing_preamp"] == "-6"
    assert w["replaygain_limit"] == "yes"


def test_skript_text() -> None:
    text = SKRIPT.read_text(encoding="utf-8")
    assert " -S " in text  # getaggte Dateien überspringen
    assert 'ZIEL_LUFS="-18"' in text and '-l "$ZIEL_LUFS"' in text
    assert " -a " not in text  # Track-Modus, kein Album
    for ausschluss in ("-name '.*'", "-name '.box'", "-name '_*'", "-iname 'eingang'"):
        assert ausschluss in text, ausschluss
    assert "-mmin" in text


def test_dockerfile_fest_und_amd64() -> None:
    text = (NAS / "Dockerfile").read_text(encoding="utf-8")
    assert "ARG RSGAIN_VERSION=3.8" in text
    assert "amd64" in text and "sha256sum -c" in text
    assert "latest" not in text.lower()


def test_crontab_und_compose() -> None:
    cron = (NAS / "crontab").read_text(encoding="utf-8")
    assert any(z.startswith("*/15 * * * *") for z in cron.splitlines())
    compose = (NAS / "compose.yaml").read_text(encoding="utf-8")
    assert ":/medien" in compose and "eingang" not in compose


def test_keine_privaten_daten() -> None:
    import re

    for pfad in [SKRIPT, NAS / "Dockerfile", NAS / "crontab", NAS / "compose.yaml", REPO / "docs" / "betrieb" / "lautheit.md"]:
        text = pfad.read_text(encoding="utf-8")
        assert not re.search(r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}", text), pfad
        assert ".ts.net" not in text, pfad


# --- Auswahl der Dateien, mit falschem rsgain ---------------------------------------------------------------------


@pytest.fixture
def baum(tmp_path: Path) -> Path:
    medien = tmp_path / "medien"
    alt = time.time() - 3 * 3600
    neu = time.time() - 120  # vor zwei Minuten

    def datei(rel: str, zeit: float = alt) -> None:
        p = medien / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
        os.utime(p, (zeit, zeit))

    datei("serie-a/folge-01.mp3")
    datei("serie-a/folge-02.MP3")
    datei("serie-a/Folge 03.m4a")
    datei("serie-a/cd/01.flac")
    datei("serie-a/neu.mp3", neu)  # zu jung
    datei("serie-a/cover.jpg")  # kein Ton
    datei("serie-a/serie.json")
    datei("serie-a/buch.m4b")  # rsgain kennt m4b nicht
    datei("serie-a/halb.mp3.part")
    datei("serie-a/.box/folge-01.mp3/001.mp3")
    datei("serie-a/.box/folge-01.mp3@ab12cd34/001.mp3")
    datei("serie-a/.versteckt.mp3")
    datei("serie-a/._folge-01.mp3")
    datei("_upload/abc/x.mp3")
    datei("_papierkorb/id/folge.mp3")
    datei("Eingang/x.mp3")
    datei("eingang/y.mp3")
    datei("serie-b/@eaDir/z.mp3")
    datei("serie-b/#recycle/z.mp3")
    datei("serie-b/folge.ogg")
    datei("serie-b/folge.opus")
    return medien


@pytest.fixture
def falsches_rsgain(tmp_path: Path) -> Path:
    prog = tmp_path / "rsgain"
    prog.write_text('#!/usr/bin/env bash\nprintf "ARGS %s\\n" "$*" >> "$FAKE_LOG"\nfor a in "$@"; do case "$a" in /*) echo "DATEI $a" >> "$FAKE_LOG";; esac; done\nexit "${FAKE_RC:-0}"\n')
    prog.chmod(prog.stat().st_mode | stat.S_IEXEC)
    return prog


def _lauf(baum: Path, prog: Path, log: Path, **env: str) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    umgebung = {**os.environ, "MEDIEN": str(baum), "RSGAIN": str(prog), "FAKE_LOG": str(log), "LOCKDATEI": str(log) + ".lock", **env}
    r = subprocess.run([BASH, str(SKRIPT)], env=umgebung, capture_output=True, text=True, timeout=60, check=False)
    dateien = [z[len("DATEI "):] for z in (log.read_text().splitlines() if log.exists() else []) if z.startswith("DATEI ")]
    return r, sorted(os.path.relpath(d, baum) for d in dateien)


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_auswahl_und_ausschluesse(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    r, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log")
    assert r.returncode == 0, r.stdout + r.stderr
    assert dateien == sorted(
        ["serie-a/folge-01.mp3", "serie-a/folge-02.MP3", "serie-a/Folge 03.m4a", "serie-a/cd/01.flac", "serie-b/folge.ogg", "serie-b/folge.opus"]
    )
    args = (tmp_path / "log").read_text()
    assert "custom -q -S -s i -l -18" in args
    assert " -a " not in args
    assert "Kandidaten=6" in r.stdout and "Lauf Ende: OK" in r.stdout


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_mindestalter_wirkt(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    _, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log", MIN_ALTER_MIN="5")
    assert "serie-a/neu.mp3" not in dateien
    _, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log2", MIN_ALTER_MIN="1")
    assert "serie-a/neu.mp3" in dateien


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_deckel_und_trockenlauf(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    r, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log", MAX_DATEIEN="2", PROBE="1")
    assert len(dateien) == 2 and "Kandidaten=2" in r.stdout
    assert "-s s" in (tmp_path / "log").read_text()
    assert "-s i" not in (tmp_path / "log").read_text()


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_fehlercode_wird_gemeldet(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    r, _ = _lauf(baum, falsches_rsgain, tmp_path / "log", FAKE_RC="1")
    assert r.returncode != 0 and "FEHLER" in r.stdout


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_fehlende_freigabe_ruft_rsgain_nicht(tmp_path: Path, falsches_rsgain: Path) -> None:
    r, dateien = _lauf(tmp_path / "gibt-es-nicht", falsches_rsgain, tmp_path / "log")
    assert r.returncode != 0 and not dateien and "FEHLER" in r.stdout
