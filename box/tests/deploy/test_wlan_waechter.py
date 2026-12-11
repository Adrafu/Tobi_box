"""WLAN-Wächter (B-210): ``deploy/pi/bin/wlan-waechter`` mit Attrappe ``nmcli`` und ``logger`` im PATH."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SKRIPT = REPO / "deploy" / "pi" / "bin" / "wlan-waechter"

NMCLI = r"""#!/usr/bin/env bash
d="$FAKE_NM"
echo "$*" >>"$d/calls.log"
case "$*" in
  "-t -f RUNNING general") cat "$d/running" 2>/dev/null || echo running ;;
  "-t -f DEVICE,TYPE,STATE device") cat "$d/devices" ;;
  "-t -f SSID dev wifi list --rescan auto") cat "$d/scan" 2>/dev/null ;;
  "-t -f UUID,TYPE,AUTOCONNECT,AUTOCONNECT-PRIORITY connection show") cat "$d/profile" ;;
  "-g 802-11-wireless.ssid connection show uuid "*) cat "$d/ssid.${@: -1}" ;;
  "--wait "*" connection up uuid "*)
    u="${@: -1}"
    if [ -e "$d/up_fehler.$u" ]; then exit 4; fi
    exit 0 ;;
esac
exit 0
"""


class Welt:
    def __init__(self, root: Path):
        self.d = root / "nm"
        self.d.mkdir()
        bin_ = root / "bin"
        bin_.mkdir()
        (bin_ / "nmcli").write_text(NMCLI)
        (bin_ / "nmcli").chmod(0o755)
        (bin_ / "logger").write_text('#!/usr/bin/env bash\necho "$*" >>"$FAKE_NM/log.txt"\n')
        (bin_ / "logger").chmod(0o755)
        if not shutil.which("flock"):  # macOS: Ersatz mit fcntl (auf dem Pi gibt es das echte flock)
            (bin_ / "flock").write_text(
                '#!/usr/bin/env bash\nexec python3 -c "import fcntl,sys\n'
                'try: fcntl.flock(int(sys.argv[1]), fcntl.LOCK_EX|fcntl.LOCK_NB)\n'
                'except OSError: sys.exit(1)" "${@: -1}"\n'
            )
            (bin_ / "flock").chmod(0o755)
        self.bin = bin_
        self.lock = root / "lock"
        self.geraet("wlan0:wifi:disconnected")
        self.scan("Heim")

    def geraet(self, *zeilen):
        (self.d / "devices").write_text("\n".join(zeilen) + "\n")

    def scan(self, *ssids):
        (self.d / "scan").write_text("".join(s + "\n" for s in ssids))

    def profile(self, *eintraege):
        """Eintrag: (uuid, ssid, prio) oder (uuid, ssid, prio, typ, auto)."""
        zeilen = []
        for e in eintraege:
            uuid, ssid, prio, *rest = e
            typ, auto = rest if rest else ("802-11-wireless", "yes")
            zeilen.append(f"{uuid}:{typ}:{auto}:{prio}")
            (self.d / f"ssid.{uuid}").write_text(ssid + "\n")
        (self.d / "profile").write_text("\n".join(zeilen) + "\n")

    def laufen(self, **extra):
        env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "FAKE_NM": str(self.d),
            "TOBIBOX_WLAN_LOCK": str(self.lock),
            **extra,
        }
        return subprocess.run(["bash", str(SKRIPT)], env=env, capture_output=True, text=True, timeout=30)

    def calls(self):
        p = self.d / "calls.log"
        return p.read_text().splitlines() if p.exists() else []

    def ups(self):
        return [c.split()[-1] for c in self.calls() if " connection up uuid " in c]

    def log(self):
        p = self.d / "log.txt"
        return p.read_text() if p.exists() else ""


@pytest.fixture
def welt(tmp_path):
    return Welt(tmp_path)


def test_verbunden_kein_up(welt):
    welt.geraet("wlan0:wifi:connected")
    welt.profile(("u1", "Heim", 0))
    assert welt.laufen().returncode == 0
    assert welt.ups() == []


@pytest.mark.parametrize("zst", ["connecting (prepare)", "connecting (need authentication)", "connecting (getting IP configuration)"])
def test_in_aktivierung_kein_up(welt, zst):
    welt.geraet(f"wlan0:wifi:{zst}")
    welt.profile(("u1", "Heim", 0))
    assert welt.laufen().returncode == 0
    assert welt.ups() == []


def test_getrennt_und_sichtbar_up_mit_uuid(welt):
    welt.profile(("u1", "Heim", 0))
    r = welt.laufen()
    assert r.returncode == 0
    assert welt.ups() == ["u1"]
    assert any("--wait 40 " in c for c in welt.calls())
    assert "u1" in welt.log()


def test_prioritaet_absteigend_und_erster_erfolg_beendet(welt):
    welt.scan("Heim", "Hotspot")
    welt.profile(("u1", "Heim", 0), ("u2", "Hotspot", 10), ("u3", "Heim", 5))
    welt.laufen()
    assert welt.ups() == ["u2"]


def test_ssid_nicht_sichtbar_kein_up(welt):
    welt.scan("Fremd")
    welt.profile(("u1", "Heim", 0))
    assert welt.laufen().returncode == 0
    assert welt.ups() == []


def test_up_scheitert_naechstes_profil(welt):
    welt.scan("Heim", "Hotspot")
    welt.profile(("u1", "Heim", 0), ("u2", "Hotspot", 10))
    (welt.d / "up_fehler.u2").write_text("")
    r = welt.laufen()
    assert r.returncode == 0
    assert welt.ups() == ["u2", "u1"]


def test_alle_scheitern_exit_0(welt):
    welt.profile(("u1", "Heim", 0))
    (welt.d / "up_fehler.u1").write_text("")
    assert welt.laufen().returncode == 0
    assert welt.ups() == ["u1"]


def test_autoconnect_no_und_kein_wifi_profil_ignoriert(welt):
    welt.profile(("u1", "Heim", 0, "802-11-wireless", "no"), ("u2", "Heim", 0, "802-3-ethernet", "yes"))
    welt.laufen()
    assert welt.ups() == []


def test_ssid_mit_doppelpunkt(welt):
    welt.scan(r"Cafe\:Gast")
    welt.profile(("u1", r"Cafe\:Gast", 0))
    welt.laufen()
    assert welt.ups() == ["u1"]


def test_networkmanager_aus_nichts(welt):
    (welt.d / "running").write_text("not running\n")
    welt.profile(("u1", "Heim", 0))
    assert welt.laufen().returncode == 0
    assert welt.ups() == []
    assert not any("DEVICE" in c for c in welt.calls())


def test_kein_wifi_geraet_nichts(welt):
    welt.geraet("eth0:ethernet:connected", "lo:loopback:unmanaged")
    welt.profile(("u1", "Heim", 0))
    assert welt.laufen().returncode == 0
    assert welt.ups() == []


def test_sperre_belegt_nichts(welt):
    welt.profile(("u1", "Heim", 0))
    import fcntl

    with open(welt.lock, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert welt.laufen().returncode == 0
        assert welt.calls() == []


def test_keine_passwoerter_angefragt(welt):
    welt.profile(("u1", "Heim", 0))
    welt.laufen()
    assert not any("secret" in c or "psk" in c or "show-secrets" in c or " -s " in c for c in welt.calls())


def test_syntax():
    assert subprocess.run(["bash", "-n", str(SKRIPT)]).returncode == 0
    sc = shutil.which("shellcheck")
    if sc:
        assert subprocess.run([sc, "-S", "warning", str(SKRIPT)]).returncode == 0
