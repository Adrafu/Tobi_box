"""Lautheitsangleich (B-005): ``deploy/nas/lautheit.sh`` mit Attrappe ``rsgain`` im PATH."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SKRIPT = REPO / "deploy" / "nas" / "lautheit.sh"

# Attrappe: protokolliert die Aufrufe und haengt an jede Datei einen Tag (ausser FAKE_NICHT_SCHREIBEN=1).
RSGAIN = r"""#!/usr/bin/env bash
echo "$*" >>"$FAKE_DIR/calls.log"
[ "${FAKE_NICHT_SCHREIBEN:-0}" = 1 ] && exit 0
for a in "$@"; do
  case "$a" in /*) printf 'REPLAYGAIN_TRACK_GAIN=-1.0 dB\n' >>"$a" ;; esac
done
exit 0
"""

# ctime laesst sich nicht zurueckdatieren: Attrappe, die -cmin weglaesst (Mindestalter prueft dann nur die Aenderungszeit).
FIND = r"""#!/usr/bin/env bash
args=()
while [ $# -gt 0 ]; do
  if [ "$1" = "-cmin" ]; then shift 2; continue; fi
  args+=("$1"); shift
done
exec "$FAKE_REALFIND" "${args[@]}"
"""

pytestmark = pytest.mark.skipif(not shutil.which("bash"), reason="bash fehlt")


class Welt:
    def __init__(self, root: Path):
        self.root = root
        self.medien = root / "medien"
        self.medien.mkdir()
        self.state = root / "state"
        self.fake = root / "fake"
        self.fake.mkdir()
        bin_ = root / "bin"
        bin_.mkdir()
        (bin_ / "rsgain").write_text(RSGAIN)
        (bin_ / "rsgain").chmod(0o755)
        (bin_ / "find").write_text(FIND)
        (bin_ / "find").chmod(0o755)
        if not shutil.which("flock"):
            (bin_ / "flock").write_text("#!/usr/bin/env bash\nexit 0\n")
            (bin_ / "flock").chmod(0o755)
        self.bin = bin_

    def datei(self, name: str, inhalt: bytes) -> Path:
        p = self.medien / name
        p.write_bytes(inhalt)
        alt = 1_700_000_000  # weit genug zurueck (Mindestalter)
        os.utime(p, (alt, alt))
        return p

    def lauf(self, **env):
        e = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "MEDIEN": str(self.medien),
            "STATE_DIR": str(self.state),
            "LOCKDATEI": str(self.root / "lock"),
            "PROBE": "0",
            "MIN_ALTER_MIN": "0",
            "MAX_DATEIEN": "0",
            "MAX_BYTES": "0",
            "FAKE_DIR": str(self.fake),
            "FAKE_REALFIND": shutil.which("find") or "/usr/bin/find",
            **env,
        }
        return subprocess.run(["bash", str(SKRIPT)], env=e, capture_output=True, text=True, timeout=60)

    def aufrufe(self) -> list[str]:
        log = self.fake / "calls.log"
        return log.read_text().splitlines() if log.exists() else []


@pytest.fixture
def welt(tmp_path: Path) -> Welt:
    return Welt(tmp_path)


def test_fremder_tag_wird_neu_getaggt_ohne_S(welt: Welt):
    welt.datei("fremd.mp3", b"AUDIO replaygain_track_gain=-3.0 dB\n")
    r = welt.lauf()
    assert r.returncode == 0, r.stdout
    aufrufe = welt.aufrufe()
    assert len(aufrufe) == 1
    assert " -S " not in f" {aufrufe[0]} "
    assert "fremd.mp3" in aufrufe[0]
    assert "getaggt" in (welt.state / "lautheit.state").read_text()


def test_eigene_datei_wird_nicht_noch_einmal_getaggt(welt: Welt):
    welt.datei("neu.mp3", b"AUDIO\n")
    assert welt.lauf().returncode == 0
    assert len(welt.aufrufe()) == 1
    r = welt.lauf()
    assert r.returncode == 0, r.stdout
    assert len(welt.aufrufe()) == 1  # kein zweiter Aufruf


def test_fremder_tag_ohne_aenderung_ist_kein_erfolg(welt: Welt):
    welt.datei("fremd.mp3", b"AUDIO replaygain_track_gain=-3.0 dB\n")
    r = welt.lauf(FAKE_NICHT_SCHREIBEN="1")
    assert r.returncode == 1
    assert "fehler:1" in (welt.state / "lautheit.state").read_text()


def test_probe_schreibt_keinen_zustand(welt: Welt):
    welt.datei("a.mp3", b"AUDIO\n")
    assert welt.lauf(PROBE="1").returncode == 0
    assert "getaggt" not in (welt.state / "lautheit.state").read_text()
