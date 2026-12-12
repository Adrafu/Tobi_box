"""Box-Update, Paket U2: ``deploy/pi/bin/update.sh`` und ``update-waechter`` ohne Pi.

Quelle ist ein lokales Git-Repo mit Marken ``box-vX.Y.Z``. ``systemctl`` und die Python-Umgebung (``venv``, ``pip``, ``python``) sind
Attrappen; alle Wurzelpfade, die Uhr (Uptime) und die Boot-ID sind umgelenkt (``TOBIBOX_*``). Es läuft nichts als root und nichts am echten System.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
BIN = REPO / "deploy" / "pi" / "bin"
SHA0 = "a" * 40

SYSTEMCTL = r"""#!/usr/bin/env bash
d="$FAKE_SC"
echo "$*" >>"$d/calls.log"
last="${@: -1}"
case "$1" in
  is-active) s="$(cat "$d/aktiv.$last" 2>/dev/null || echo active)"; echo "$s" ;;
  show) case "$3" in
          NRestarts) cat "$d/nrestarts.$last" 2>/dev/null || echo 0 ;;
          ActiveEnterTimestampMonotonic) cat "$d/enter.$last" 2>/dev/null || echo 0 ;;
          *) echo ;;
        esac ;;
  stop) echo inactive >"$d/aktiv.$last"
        if [ "$last" = tobiboxd.service ] && [ -e "$d/kill_bei_stop" ]; then kill -9 "$PPID"; fi ;;
  start) if [ -e "$d/start_fehler.$last" ]; then exit 1; fi
         echo active >"$d/aktiv.$last"
         if [ "$last" = tobibox-update-waechter.service ] && [ -e "$d/kill_bei_waechter_start" ]; then kill -9 "$PPID"; fi ;;
  reset-failed) if [ "$last" = tobiboxd.service ] && [ -e "$d/kill_bei_zweitem_reset" ] \
                   && [ "$(grep -c '^reset-failed tobiboxd.service$' "$d/calls.log")" -ge 2 ]; then kill -9 "$PPID"; fi ;;
esac
exit 0
"""

FAKESYNC = r"""#!/usr/bin/env bash
if [ -e "$FAKE_SC/kill_bei_sync" ] && grep -q '"testing"' "$TOBIBOX_UPD/update.json" 2>/dev/null; then kill -9 "$PPID"; fi
exit 0
"""

FAKEVENV = r"""#!/usr/bin/env bash
set -e
mkdir -p "$1/bin"
cat >"$1/bin/pip" <<'PIP'
#!/usr/bin/env bash
echo "pip $*" >>"$FAKE_SC/pip.log"
if [ -e "$FAKE_SC/pip_netz_fehler" ]; then echo "Could not find a version that satisfies the requirement" >&2; exit 1; fi
if [ -e "$FAKE_SC/pip_kill" ]; then kill -9 "$PPID"; exit 1; fi
if [ -e "$FAKE_SC/pip_waechter_tot" ]; then echo inactive >"$FAKE_SC/aktiv.tobibox-update-waechter.service"; : >"$FAKE_SC/start_fehler.tobibox-update-waechter.service"; fi
if [ -e "$FAKE_SC/pip_schlaf" ]; then echo laeuft >"$FAKE_SC/pip_schlaeft"; exec sleep 60; fi
if [ -e "$FAKE_SC/pip_extra_fehler" ]; then case "$*" in *"[pi]"*) exit 1 ;; esac; fi
exit 0
PIP
cat >"$1/bin/python" <<'PY'
#!/usr/bin/env bash
case "$*" in *spidev*) if [ -e "$FAKE_SC/spidev_fehlt" ]; then echo "no spidev" >&2; exit 1; fi ;; esac
case "$*" in *sys.argv*) echo "$*" >>"$FAKE_SC/versionspruefung.log"; if [ -e "$FAKE_SC/version_falsch" ]; then echo "0.0.0 statt Ziel" >&2; exit 1; fi ;; esac
if [ -e "$FAKE_SC/import_fehler" ]; then echo "ImportError" >&2; exit 1; fi
exit 0
PY
chmod +x "$1/bin/pip" "$1/bin/python"
"""


def git(cwd, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.invalid", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()


class Welt:
    def __init__(self, root: Path):
        self.root = root
        self.opt, self.upd, self.anf, self.fake = root / "opt", root / "upd", root / "anf", root / "fake"
        self.quelle = root / "quelle"
        (self.fake / "bin").mkdir(parents=True)
        for n, text in (("systemctl", SYSTEMCTL), ("fakevenv", FAKEVENV), ("sync", FAKESYNC)):
            (self.fake / "bin" / n).write_text(text)
            (self.fake / "bin" / n).chmod(0o755)
        (self.opt / "bin").mkdir(parents=True)
        for n in ("update.sh", "update-waechter"):
            shutil.copy(BIN / n, self.opt / "bin" / n)
        self.upd.mkdir()
        self.anf.mkdir()
        (self.opt / "SYSTEM_REV").write_text("1\n")
        alt = self.opt / "releases" / "0.1.0"
        (alt / "venv" / "bin").mkdir(parents=True)
        (alt / "VERSION").write_text(json.dumps({"version": "0.1.0", "commit": "1" * 40, "abstand": 0, "geaendert": False}))
        (self.opt / "current").symlink_to("releases/0.1.0")
        self.uptime(1000.0)
        (self.fake / "boot_id").write_text("bootA\n")
        (self.fake / "tmp").mkdir()
        git(root, "init", "-q", "-b", "main", str(self.quelle))
        self.tags: dict[str, str] = {}
        self.marke("0.2.0")

    # --- Quelle ---
    def marke(self, version: str, rev: int = 1, annotiert: bool = False) -> str:
        (self.quelle / "box" / "sounds" / "sprache").mkdir(parents=True, exist_ok=True)
        (self.quelle / "box" / "sounds" / "sprache" / "start.wav").write_text("RIFF" + version)
        (self.quelle / "box" / "pyproject.toml").write_text("[project]\nname='x'\n")
        (self.quelle / "deploy" / "pi").mkdir(parents=True, exist_ok=True)
        (self.quelle / "deploy" / "pi" / "SYSTEM_REV").write_text(f"{rev}\n")
        git(self.quelle, "add", "-A")
        git(self.quelle, "commit", "-q", "-m", f"Stand {version}")
        if annotiert:
            git(self.quelle, "tag", "-a", "-m", "Freigabe", f"box-v{version}")
        else:
            git(self.quelle, "tag", f"box-v{version}")
        sha = git(self.quelle, "rev-parse", "HEAD")
        self.tags[version] = sha
        return sha

    # --- Umgebung ---
    def env(self, **extra):
        e = dict(os.environ)
        e.update(
            PATH=f"{self.fake / 'bin'}{os.pathsep}{os.environ['PATH']}", FAKE_SC=str(self.fake),
            TOBIBOX_OPT=str(self.opt), TOBIBOX_UPD=str(self.upd), TOBIBOX_ANF=str(self.anf),
            TOBIBOX_REPO_URL=f"file://{self.quelle}", TOBIBOX_VENV_KOMMANDO=str(self.fake / "bin" / "fakevenv"),
            TOBIBOX_UPTIME_DATEI=str(self.fake / "uptime"), TOBIBOX_BOOT_ID_DATEI=str(self.fake / "boot_id"),
            TOBIBOX_LADER_TEST="ja", TOBIBOX_FREI_KB="99999999", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null",
        )
        e.update(extra)
        return e

    def uptime(self, s: float):
        (self.fake / "uptime").write_text(f"{s} 0.0\n")

    def anfrage(self, version="0.2.0", commit=None, boot="bootA", uptime=990.0, **ueberschreiben):
        d = {"schema_version": 1, "version": version, "commit": commit or self.tags.get(version, SHA0),
             "befehl_id": "f3a8d2c1-0b64-4e8a-a5d7-2c9e1b4f6a08", "boot_id": boot, "uptime_s": uptime}
        d.update(ueberschreiben)
        (self.anf / "anfrage.json").write_text(json.dumps(d))

    def update(self, *args, **extra):
        return subprocess.run([str(self.opt / "bin" / "update.sh"), *args], env=self.env(**extra), capture_output=True, text=True, timeout=120)

    def waechter(self, *args, **extra):
        return subprocess.run([str(self.opt / "bin" / "update-waechter"), *args], env=self.env(**extra), capture_output=True, text=True,
                              timeout=60)

    def zustand(self):
        p = self.upd / "update.json"
        return json.loads(p.read_text()) if p.exists() else None

    def calls(self) -> list[str]:
        p = self.fake / "calls.log"
        return p.read_text().splitlines() if p.exists() else []

    def marker(self, name):
        (self.fake / name).write_text("")

    def aktiv_seit(self, vor_s: float, unit="tobiboxd.service"):
        jetzt = float((self.fake / "uptime").read_text().split()[0])
        (self.fake / f"enter.{unit}").write_text(str(int((jetzt - vor_s) * 1e6)))

    def vorwaerts(self, version="0.2.0"):
        self.anfrage(version)
        r = self.update()
        assert r.returncode == 0, r.stdout + r.stderr
        z = self.zustand()
        assert z["zustand"] == "testing", z
        return z

    def pruefung(self, pruef_id, bestanden=True, grund=None):
        (self.anf / "pruefung.json").write_text(json.dumps(
            {"schema_version": 1, "pruef_id": pruef_id, "bestanden": bestanden, "grund": grund,
             "hart": {"mpd": True, "leser": None, "zustandsdateien": True, "toene": True},
             "weich": {"mqtt": True, "netz": True, "werkzeuge": True}, "version": "0.2.0"}))


@pytest.fixture
def welt(tmp_path):
    return Welt(tmp_path)


# --- Vorwärts ------------------------------------------------------------------------------------------------------

def test_vorwaerts_gut_baut_den_stand_und_legt_um(welt):
    z = welt.vorwaerts()
    assert (z["ziel"], z["vorher"], z["version"], z["commit"]) == ("0.2.0", "0.1.0", "0.2.0", welt.tags["0.2.0"])
    assert z["starts_ohne_ready"] == 0 and z["pruef_id"] and z["boot_id"] == "bootA" and z["gestartet_uptime_s"] == 1000.0
    assert os.readlink(welt.opt / "current") == "releases/0.2.0"
    stand = welt.opt / "releases" / "0.2.0"
    assert not (stand / "UNFERTIG").exists()
    assert json.loads((stand / "VERSION").read_text()) == {"version": "0.2.0", "commit": welt.tags["0.2.0"], "abstand": 0, "geaendert": False}
    assert (stand / "sounds" / "sprache" / "start.wav").is_file()
    assert not (welt.opt / "bau").exists() and not (welt.anf / "anfrage.json").exists()
    calls = welt.calls()
    assert calls.index("stop tobiboxd.service") < calls.index("start --no-block tobiboxd.service")
    assert "start --no-block tobibox-update-waechter.service" in calls
    assert "[pi]" in (welt.fake / "pip.log").read_text()  # Extra pi (spidev) wird versucht
    assert (welt.upd / "protokoll").is_file()


def test_annotierte_marke_geht_auch(welt):
    sha = welt.marke("0.2.1", annotiert=True)
    welt.anfrage("0.2.1")
    assert welt.update().returncode == 0
    assert welt.zustand()["zustand"] == "testing" and welt.zustand()["commit"] == sha


def test_extra_pi_fehlt_nur_warnung(welt):
    welt.marker("pip_extra_fehler")
    z = welt.vorwaerts()
    assert z["zustand"] == "testing"


def test_marke_fehlt(welt):
    welt.anfrage("0.9.9", commit=SHA0)
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and "Marke" in z["grund"] and z["rueckfall"] is False and z["fehlgeschlagen"] == []
    assert os.readlink(welt.opt / "current") == "releases/0.1.0" and not (welt.opt / "releases" / "0.9.9").exists()
    assert "stop tobiboxd.service" not in welt.calls()


def test_commit_passt_nicht(welt):
    welt.anfrage("0.2.0", commit="b" * 40)
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["grund_code"] == "commit_abweichend"
    assert not (welt.fake / "pip.log").exists() and not (welt.opt / "releases" / "0.2.0").exists()


def test_system_rev_anders(welt):
    welt.marke("0.3.0", rev=2)
    welt.anfrage("0.3.0")
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["grund_code"] == "system_rev" and "Handarbeit" in z["grund"]
    assert not (welt.fake / "pip.log").exists() and "stop tobiboxd.service" not in welt.calls()


def test_version_schon_failed(welt):
    z = welt.vorwaerts()                                    # ein Rückfall sperrt die Version (B-208)
    welt.pruefung(z["pruef_id"], bestanden=False, grund="mpd")
    welt.waechter("--einmal")
    assert welt.zustand()["rueckfall"] is True and welt.zustand()["fehlgeschlagen"] == ["0.2.0"]
    davor = len(welt.calls())
    welt.anfrage("0.2.0")
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and "schon einmal" in z["grund"]
    assert len(welt.calls()) == davor


def test_failed_vor_dem_umlegen_sperrt_die_version_nicht(welt):
    """B-208: kein Netz, kein Platz, Bau, Marke fehlt: ``fehlgeschlagen`` bleibt leer, auch mit ``--merken`` (alter Aufruf)."""
    welt.waechter("--zustand-failed", "--code", "bau_fehlgeschlagen", "--text", "x", "--ziel", "0.2.0", "--commit", welt.tags["0.2.0"], "--merken")
    assert welt.zustand()["zustand"] == "failed" and welt.zustand()["fehlgeschlagen"] == []
    welt.marker("pip_netz_fehler")
    welt.anfrage()
    welt.update()
    z = welt.zustand()
    assert z["grund_code"] == "kein_netz_pypi" and z["rueckfall"] is False and z["fehlgeschlagen"] == []
    (welt.fake / "pip_netz_fehler").unlink()
    welt.anfrage()                                           # dieselbe Version noch einmal: wird versucht, nicht abgelehnt
    welt.update()
    assert welt.zustand()["zustand"] == "testing"


def test_nicht_neuer_wird_abgelehnt(welt):
    welt.marke("0.0.5")
    welt.anfrage("0.0.5")
    welt.update()
    assert "nicht neuer" in welt.zustand()["grund"] and welt.calls() == []


def test_nicht_am_lader_und_kein_platz(welt):
    welt.anfrage()
    welt.update(TOBIBOX_LADER_TEST="nein")
    assert "Lader" in welt.zustand()["grund"]
    welt.anfrage()
    welt.update(TOBIBOX_FREI_KB="1000")
    z = welt.zustand()
    assert z["grund_code"] == "kein_platz" and "Platz" in z["grund"]
    assert welt.zustand()["fehlgeschlagen"] == []  # Ablehnung vor dem Bau merkt die Version nicht


def test_kein_netz_zu_pypi(welt):
    welt.marker("pip_netz_fehler")
    welt.anfrage()
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["grund_code"] == "kein_netz_pypi" and "PyPI" in z["grund"]
    assert not (welt.opt / "releases" / "0.2.0").exists() and os.readlink(welt.opt / "current") == "releases/0.1.0"


def test_cu1_2_bauschritt_prueft_die_version_des_neuen_standes(welt):
    welt.marker("version_falsch")
    welt.anfrage()
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["grund_code"] == "bau_fehlgeschlagen" and "stop tobiboxd.service" not in welt.calls()
    assert z["fehlgeschlagen"] == [] and os.readlink(welt.opt / "current") == "releases/0.1.0"
    assert "0.2.0" in (welt.fake / "versionspruefung.log").read_text()  # die erwartete Version geht als Argument mit


def test_importfehler_im_neuen_stand_bricht_vor_dem_umlegen_ab(welt):
    welt.marker("import_fehler")
    welt.anfrage()
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["grund_code"] == "bau_fehlgeschlagen" and "stop tobiboxd.service" not in welt.calls()


def test_aufraeumen_loescht_alles_ausser_current(welt):
    (welt.opt / "releases" / "0.0.9").mkdir()
    (welt.opt / "releases" / "halb").mkdir()
    welt.vorwaerts()
    assert sorted(os.listdir(welt.opt / "releases")) == ["0.1.0", "0.2.0"]


# --- Abbruch und Wächter -------------------------------------------------------------------------------------------

def test_abbruch_in_schritt_4_der_waechter_raeumt_auf(welt):
    welt.marker("pip_kill")
    welt.anfrage()
    r = welt.update()
    assert r.returncode != 0
    z = welt.zustand()
    assert z["zustand"] == "laeuft"
    assert (welt.opt / "releases" / "0.2.0" / "UNFERTIG").exists()
    (welt.fake / "aktiv.tobibox-update.service").write_text("inactive\n")
    welt.uptime(1100.0)
    assert welt.waechter("--einmal").returncode == 0
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["rueckfall"] is False and z["fehlgeschlagen"] == []
    assert not (welt.opt / "releases" / "0.2.0").exists() and os.readlink(welt.opt / "current") == "releases/0.1.0"


def test_laeuft_frist_um_stoppt_den_update_dienst(welt):
    welt.waechter("--zustand-laeuft", "--ziel", "0.2.0", "--commit", welt.tags["0.2.0"])
    (welt.opt / "releases" / "0.2.0").mkdir()
    welt.uptime(1100.0)
    welt.waechter("--einmal")
    assert welt.zustand()["zustand"] == "laeuft"          # lebt, Frist nicht um
    welt.uptime(1000.0 + 541)
    welt.waechter("--einmal")
    z = welt.zustand()
    assert "stop tobibox-update.service" in welt.calls()
    assert z["zustand"] == "failed" and z["grund_code"] == "frist_vorwaerts" and not (welt.opt / "releases" / "0.2.0").exists()


def test_laeuft_nach_neustart_ist_failed(welt):
    welt.waechter("--zustand-laeuft", "--ziel", "0.2.0", "--commit", welt.tags["0.2.0"])
    (welt.fake / "boot_id").write_text("bootB\n")
    welt.waechter("--einmal")
    assert welt.zustand()["zustand"] == "failed"


def test_testing_bestanden_wird_ok(welt):
    z = welt.vorwaerts()
    welt.uptime(1100.0)
    welt.aktiv_seit(30)
    welt.pruefung(z["pruef_id"])
    welt.waechter("--einmal")
    assert welt.zustand()["zustand"] == "testing"          # erst 30 s aktiv, Nachprüfung verlangt 60 s
    welt.aktiv_seit(70)
    welt.waechter("--einmal")
    ok = welt.zustand()
    assert ok["zustand"] == "ok" and ok["version"] == "0.2.0" and ok["ziel"] is None and ok["vorher"] == "0.1.0"
    assert os.readlink(welt.opt / "current") == "releases/0.2.0"
    assert welt.waechter("--einmal").returncode == 0       # bei ok tut er nichts


def _ok_mit_vorher(welt):
    """0.1.0 -> 0.2.0 bis ``ok``: ``current`` 0.2.0, ``vorher`` 0.1.0."""
    z = welt.vorwaerts()
    welt.uptime(1100.0)
    welt.aktiv_seit(70)
    welt.pruefung(z["pruef_id"])
    welt.waechter("--einmal")
    ok = welt.zustand()
    assert ok["zustand"] == "ok" and ok["vorher"] == "0.1.0"
    welt.uptime(1000.0)                                     # frische Anfragen sind wieder jung genug
    return ok


def test_b237_absagen_lassen_vorher_und_den_vorigen_stand_stehen(welt):
    """B-237 (U4-B7): Absage vor dem Umlegen (nicht neuer, ``system_rev``, Bau) ändert ``vorher`` nicht; das Aufräumen löscht den vorigen Stand nicht."""
    _ok_mit_vorher(welt)
    welt.anfrage("0.2.0")                                   # nicht neuer als die laufende
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["rueckfall"] is False and z["vorher"] == "0.1.0"
    welt.marke("0.3.0", rev=2)
    welt.anfrage("0.3.0")                                   # Absage erst nach dem Aufräumen (Schritt 4)
    welt.update()
    z = welt.zustand()
    assert z["grund_code"] == "system_rev" and z["vorher"] == "0.1.0"
    assert sorted(os.listdir(welt.opt / "releases")) == ["0.1.0", "0.2.0"]
    welt.anfrage("0.2.1")                                   # die Marke gibt es nicht: Fehler nach dem Aufräumen
    welt.update()
    assert welt.zustand()["zustand"] == "failed" and welt.zustand()["vorher"] == "0.1.0" and (welt.opt / "releases" / "0.1.0").is_dir()


def test_b237_ungueltige_anfrage_laesst_vorher_stehen(welt):
    _ok_mit_vorher(welt)
    welt.anfrage("0.3.0", boot="anderer-boot")
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["vorher"] == "0.1.0" and (welt.opt / "releases" / "0.1.0").is_dir()


def test_b237_nach_ok_bleiben_nur_current_und_vorher(welt):
    """Das Aufräumen am Start behält ``vorher``; der Stand davor fällt erst nach bestandener Prüfung weg (es bleibt bei zwei Ständen)."""
    _ok_mit_vorher(welt)
    welt.marke("0.3.0")
    z = welt.vorwaerts("0.3.0")
    assert sorted(os.listdir(welt.opt / "releases")) == ["0.1.0", "0.2.0", "0.3.0"] and z["vorher"] == "0.2.0"
    welt.uptime(1200.0)
    welt.aktiv_seit(70)
    welt.pruefung(z["pruef_id"])
    welt.waechter("--einmal")
    assert welt.zustand()["zustand"] == "ok"
    assert sorted(os.listdir(welt.opt / "releases")) == ["0.2.0", "0.3.0"]


def test_pruefung_mit_falscher_id_zaehlt_nicht(welt):
    welt.vorwaerts()
    welt.uptime(1100.0)
    welt.aktiv_seit(70)
    welt.pruefung("00000000-0000-4000-8000-000000000000")
    welt.waechter("--einmal")
    assert welt.zustand()["zustand"] == "testing"


def test_testing_durchgefallen_geht_zurueck(welt):
    z = welt.vorwaerts()
    welt.pruefung(z["pruef_id"], bestanden=False, grund="mpd")
    welt.waechter("--einmal")
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is True and f["grund_code"] == "pruefung_durchgefallen" and "mpd" in f["grund"]
    assert f["version"] == "0.1.0" and f["ziel"] == "0.2.0" and f["fehlgeschlagen"] == ["0.2.0"] and f["ergebnis_id"]
    assert os.readlink(welt.opt / "current") == "releases/0.1.0"


def test_nachpruefung_scheitert_bei_neustarts(welt):
    z = welt.vorwaerts()
    welt.uptime(1100.0)
    welt.aktiv_seit(70)
    (welt.fake / "nrestarts.tobiboxd.service").write_text("2\n")
    welt.pruefung(z["pruef_id"])
    welt.waechter("--einmal")
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["grund_code"] == "nachpruefung"


def test_pruef_frist_um_geht_zurueck(welt):
    welt.vorwaerts()
    welt.uptime(1000.0 + 361)
    davor = len(welt.calls())
    welt.waechter("--einmal")
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is True and f["grund_code"] == "frist_pruefung"
    assert os.readlink(welt.opt / "current") == "releases/0.1.0"
    neu = welt.calls()[davor:]
    assert neu.index("stop tobiboxd.service") < neu.index("reset-failed tobiboxd.service") < neu.index("start --no-block tobiboxd.service")


def test_neustart_in_testing_beginnt_die_frist_neu(welt):
    welt.vorwaerts()
    (welt.fake / "boot_id").write_text("bootB\n")
    welt.uptime(30.0)
    welt.waechter("--einmal")
    z = welt.zustand()
    assert z["zustand"] == "testing" and z["boot_id"] == "bootB" and z["gestartet_uptime_s"] == 30.0


def test_dritter_start_ohne_ready_legt_im_fruehschritt_zurueck(welt):
    welt.vorwaerts()
    for erwartet in (1, 2):
        assert welt.waechter("--start").returncode == 0
        assert welt.zustand()["starts_ohne_ready"] == erwartet and welt.zustand()["zustand"] == "testing"
    vorher = len(welt.calls())
    assert welt.waechter("--start").returncode == 0
    assert welt.zustand()["zustand"] == "zurueck" and os.readlink(welt.opt / "current") == "releases/0.1.0"
    neu = welt.calls()[vorher:]
    assert "start --no-block tobibox-update-waechter.service" in neu and not any(c.startswith("stop") for c in neu)
    welt.waechter("--einmal")
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is True and f["grund_code"] == "start_ohne_ready"
    assert "stop tobiboxd.service" not in welt.calls()[vorher:]  # derselbe Start läuft schon mit dem alten Stand: kein Stopp


def test_ready_setzt_den_zaehler_zurueck(welt):
    z = welt.vorwaerts()
    welt.waechter("--start")
    welt.uptime(1010.0)
    welt.waechter("--einmal")                               # tobiboxd ist "active": READY war da
    assert welt.zustand()["starts_ohne_ready"] == 0 and z["pruef_id"] == welt.zustand()["pruef_id"]


def test_fruehschritt_ist_harmlos(welt):
    assert welt.waechter("--start").returncode == 0 and welt.calls() == []       # ohne update.json: nichts
    (welt.upd / "update.json").write_text("kein json{")
    assert welt.waechter("--start").returncode == 0 and welt.calls() == []
    (welt.upd / "update.json").write_text(json.dumps({"schema_version": 2, "zustand": "ok"}))
    assert welt.waechter("--start").returncode == 0 and welt.calls() == []


# --- Anfragen ------------------------------------------------------------------------------------------------------

def _symlink_anfrage(w):
    ziel = w.root / "fremd.json"
    w.anfrage()
    (w.anf / "anfrage.json").rename(ziel)
    (w.anf / "anfrage.json").symlink_to(ziel)


@pytest.mark.parametrize("fall", ["symlink", "zu_gross", "boot_id", "zu_alt", "newline", "unicode", "kurz", "commit_gross", "kein_json", "schema"])
def test_ungueltige_anfrage_wird_verworfen(welt, fall):
    if fall == "symlink":
        _symlink_anfrage(welt)
    elif fall == "zu_gross":
        welt.anfrage(befehl_id="x" * 2000)
    elif fall == "boot_id":
        welt.anfrage(boot="anderer")
    elif fall == "zu_alt":
        welt.anfrage(uptime=600.0)
    elif fall == "newline":
        welt.anfrage(version="0.2.0\n")
    elif fall == "unicode":
        welt.anfrage(version="0.2.０")
    elif fall == "kurz":
        welt.anfrage(version="0.2")
    elif fall == "commit_gross":
        welt.anfrage(commit="A" * 40)
    elif fall == "schema":
        welt.anfrage(schema_version=2)
    else:
        (welt.anf / "anfrage.json").write_text("{")
    r = welt.update()
    assert r.returncode == 0
    z = welt.zustand()  # CU1-11: HA erfährt es (failed ohne Ziel); die Version wird nicht gesperrt
    assert z["zustand"] == "failed" and "Anfrage" in z["grund"] and z["ziel"] is None and z["fehlgeschlagen"] == [] and z["rueckfall"] is False
    assert welt.calls() == [] and not (welt.fake / "pip.log").exists()
    assert not os.path.lexists(welt.anf / "anfrage.json")
    assert not (welt.opt / "releases" / "0.2.0").exists()


def test_anfrage_waehrend_laufendem_update_wird_verworfen(welt):
    welt.waechter("--zustand-laeuft", "--ziel", "0.2.0", "--commit", welt.tags["0.2.0"])
    welt.anfrage("0.2.0")
    assert welt.update().returncode == 0
    assert welt.zustand()["zustand"] == "laeuft" and not os.path.lexists(welt.anf / "anfrage.json")


def test_sperre_belegt_aendert_nichts(welt):
    halter = subprocess.Popen([str(welt.opt / "bin" / "update-waechter"), "--mit-sperre", "--", "sleep", "20"], env=welt.env())
    try:
        import time
        time.sleep(1.0)
        welt.anfrage()
        r = welt.update(TOBIBOX_UPD=str(welt.upd))
        assert r.returncode == 75 and welt.zustand() is None
    finally:
        halter.kill()
        halter.wait()


@pytest.mark.parametrize("v", ["0.2.0\n", "0.2.０", " 0.2.0", "0.2.0 ", "00000.2.0", "0.2", "a.b.c", "", "01.2.0", "0.02.0", "0.2.00"])
def test_strenge_version_im_vergleich(welt, v):
    assert welt.waechter("--version-vergleich", v, "0.1.0").returncode == 2


def test_version_vergleich_ist_numerisch(welt):
    assert welt.waechter("--version-vergleich", "0.10.0", "0.9.0").returncode == 0
    assert welt.waechter("--version-vergleich", "0.2.0", "0.2.0").returncode == 1
    assert welt.waechter("--version-vergleich", "0.2.0", "0.10.0").returncode == 1


# --- Werkzeuge -----------------------------------------------------------------------------------------------------

def test_trocken_aendert_nichts_und_ist_heil(welt):
    z = welt.vorwaerts()
    welt.uptime(1000.0 + 400)
    vorher = (welt.upd / "update.json").read_text()
    calls = len(welt.calls())
    r = welt.waechter("--trocken")
    assert r.returncode == 0 and "trocken: ok" in r.stdout
    assert (welt.upd / "update.json").read_text() == vorher and os.readlink(welt.opt / "current") == "releases/0.2.0"
    assert not any(c.split()[0] in ("stop", "start", "reset-failed") for c in welt.calls()[calls:]) and z["zustand"] == "testing"


@pytest.mark.parametrize("skript", [BIN / "update.sh", REPO / "deploy" / "pi" / "install.sh"], ids=lambda p: p.name)
def test_skript_syntax_einzeln(skript):
    # CU2-6: "bash -n a b" prüft nur die erste Datei; deshalb je Datei ein eigener Aufruf.
    subprocess.run(["bash", "-n", str(skript)], check=True)


def test_waechter_syntax_ohne_pycache():
    quelle = (BIN / "update-waechter").read_text(encoding="utf-8")
    compile(quelle, "update-waechter", "exec")
    assert not (BIN / "__pycache__").exists()


def test_ci_prueft_jede_datei_einzeln():
    ci = (REPO / ".github" / "workflows" / "ci-box.yml").read_text(encoding="utf-8")
    assert "bash -n deploy/pi/bin/update.sh deploy/pi/install.sh" not in ci
    assert "bash -n deploy/pi/bin/update.sh\n" in ci and "bash -n deploy/pi/install.sh\n" in ci
    assert "-m py_compile" not in ci  # schreibt __pycache__ in den Arbeitsbaum


@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync fehlt")
def test_stand_bauen_fuer_den_umstieg(welt):
    r = welt.update("--stand-bauen", str(welt.quelle), "0.2.0", "0.2.0", welt.tags["0.2.0"], "0", "false")
    assert r.returncode == 0, r.stdout + r.stderr
    stand = welt.opt / "releases" / "0.2.0"
    assert json.loads((stand / "VERSION").read_text())["commit"] == welt.tags["0.2.0"]
    assert not (stand / "UNFERTIG").exists() and (stand / "sounds" / "sprache" / "start.wav").is_file()
    assert welt.zustand() is None and os.readlink(welt.opt / "current") == "releases/0.1.0"
    schlecht = welt.update("--stand-bauen", str(welt.quelle), "../x", "0.2.0", welt.tags["0.2.0"], "0", "false")
    assert schlecht.returncode == 2


# --- install.sh und Einheiten (nur Text) ------------------------------------------------------------------------------

PI = REPO / "deploy" / "pi"


def test_install_sh_u2_bausteine():
    t = (PI / "install.sh").read_text(encoding="utf-8")
    assert "git ca-certificates" in t
    assert "systemctl start --no-block tobibox-update.service" in t and "systemctl poweroff" in t
    assert "do_spi 0" in t and "usermod -aG spi tobibox" in t and "getent group spi" in t
    assert 'install -m 0644 -o root -g root "$DEPLOY/SYSTEM_REV" "$OPT/SYSTEM_REV"' in t
    assert "install -d -o root -g tobibox -m 0730" in t and "tobibox.toml.vor-update" in t
    assert "$OPT/venv/bin" not in t  # alles läuft aus current


def test_system_rev_ist_eine_zahl():
    # Die CI verlangt bei jeder Änderung unter deploy/pi/ eine höhere Zahl: der Test darf nicht an einem Wert hängen.
    text = (PI / "SYSTEM_REV").read_text()
    assert text.endswith("\n") and text.strip().isdigit() and text.strip().isascii() and int(text) >= 1


def test_update_sh_variable_vor_eckiger_klammer_in_geschweiften_klammern():
    # shellcheck (CI, -S warning) meldet SC1087 bei "$var[...]"; gemeint ist hier Variable plus Text "[pi]".
    for pfad in (PI / "bin" / "update.sh", PI / "install.sh", PI / "bin" / "wlan-waechter"):
        for nr, zeile in enumerate(pfad.read_text().splitlines(), 1):
            assert not re.search(r"\$[A-Za-z_][A-Za-z0-9_]*\[", zeile.split("#")[0]), f"{pfad.name}:{nr}: {zeile.strip()}"


def test_einheiten_laufen_aus_current_und_haben_fruehschritt():
    d = (PI / "tobiboxd.service").read_text()
    assert "ExecStartPre=-+/opt/tobibox/bin/update-waechter --start" in d
    assert "ExecStart=/opt/tobibox/current/venv/bin/tobiboxd" in d and not [z for z in d.splitlines() if "/opt/tobibox/venv" in z and not z.startswith("#")]
    assert "/opt/tobibox/current/venv/bin/python" in (PI / "tobibox-fruehton.service").read_text()
    u = (PI / "tobibox-update.service").read_text()
    assert "Type=oneshot" in u and "TimeoutStartSec=10min" in u and "StartLimitBurst=10" in u and "\n[Install]" not in u
    w = (PI / "tobibox-update-waechter.service").read_text()
    assert "ExecStart=/opt/tobibox/bin/update-waechter" in w and "\n[Install]" not in w


def test_update_einheit_stoert_das_hoeren_nicht():
    u = (PI / "tobibox-update.service").read_text()
    # CU2-2: Klasse "idle" bekäme neben MPD nie Platte; best-effort mit niedrigster Stufe, kleines Gewicht
    assert "IOSchedulingClass=idle" not in u
    assert "IOSchedulingClass=best-effort" in u and "IOSchedulingPriority=7" in u and "IOWeight=" in u
    # CU2-19: Ablehnungen zählen als Start, deshalb großzügig
    assert "StartLimitBurst=10" in u


# --- Review CU2: Abbruch, Strom weg, Rückfall -----------------------------------------------------------------------------

def _tot(welt, marker):
    """update.sh läuft bis zur Attrappe, die ihn mit ``kill -9`` beendet; danach gibt es keinen Prozess mehr (nur Zustand auf Platte)."""
    welt.marker(marker)
    welt.anfrage()
    r = welt.update()
    assert r.returncode == -signal.SIGKILL, r.stdout + r.stderr
    (welt.fake / marker).unlink()


def _update_dienst_aus(welt):
    (welt.fake / "aktiv.tobibox-update.service").write_text("inactive\n")


def test_kill9_vor_schritt_3(welt):
    (welt.opt / "releases" / "halb").mkdir()
    _tot(welt, "kill_bei_waechter_start")      # tot nach "laeuft" und Wächterstart, vor dem Aufräumen
    assert welt.zustand()["zustand"] == "laeuft" and (welt.opt / "releases" / "halb").exists()
    _update_dienst_aus(welt)
    welt.uptime(1100.0)
    assert welt.waechter("--einmal").returncode == 0
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["rueckfall"] is False and z["fehlgeschlagen"] == []
    assert os.readlink(welt.opt / "current") == "releases/0.1.0" and "stop tobiboxd.service" not in welt.calls()


def test_kill9_in_schritt_5_nach_dem_stopp(welt):
    _tot(welt, "kill_bei_stop")
    assert welt.zustand()["zustand"] == "laeuft" and os.readlink(welt.opt / "current") == "releases/0.1.0"
    assert (welt.fake / "aktiv.tobiboxd.service").read_text().strip() == "inactive"
    _update_dienst_aus(welt)
    welt.uptime(1100.0)
    davor = len(welt.calls())
    welt.waechter("--einmal")
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["fehlgeschlagen"] == [] and not (welt.opt / "releases" / "0.2.0").exists()
    assert "start --no-block tobiboxd.service" in welt.calls()[davor:]          # der gestoppte Dienst läuft wieder


def test_kill9_zwischen_testing_und_umlegen(welt):
    _tot(welt, "kill_bei_sync")
    z = welt.zustand()
    assert z["zustand"] == "testing" and os.readlink(welt.opt / "current") == "releases/0.1.0"
    _update_dienst_aus(welt)
    welt.uptime(1100.0)
    davor = len(welt.calls())
    welt.waechter("--einmal")
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is True and "Umlegen" in f["grund"] and f["version"] == "0.1.0"
    assert os.readlink(welt.opt / "current") == "releases/0.1.0" and "start --no-block tobiboxd.service" in welt.calls()[davor:]


def test_kill9_nach_dem_umlegen_vor_dem_start_wartet_nicht_die_ganze_frist(welt):
    _tot(welt, "kill_bei_zweitem_reset")
    assert welt.zustand()["zustand"] == "testing" and os.readlink(welt.opt / "current") == "releases/0.2.0"
    assert (welt.fake / "aktiv.tobiboxd.service").read_text().strip() == "inactive"
    _update_dienst_aus(welt)
    welt.uptime(1030.0)
    welt.waechter("--einmal")
    assert welt.zustand()["zustand"] == "testing"                    # unter 60 s: noch Geduld
    welt.uptime(1000.0 + 61)
    davor = len(welt.calls())
    welt.waechter("--einmal")                                        # CU2-9: nicht erst nach 6 min
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is True and f["grund_code"] == "start_ohne_ready"
    assert os.readlink(welt.opt / "current") == "releases/0.1.0" and "start --no-block tobiboxd.service" in welt.calls()[davor:]


def test_term_im_bau_schreibt_den_grund_nicht_selbst(welt):
    welt.marker("pip_schlaf")
    welt.anfrage()
    p = subprocess.Popen([str(welt.opt / "bin" / "update.sh")], env=welt.env(), start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(200):
            if (welt.fake / "pip_schlaeft").exists():
                break
            time.sleep(0.1)
        assert (welt.fake / "pip_schlaeft").exists()
        os.killpg(p.pid, signal.SIGTERM)
        p.wait(timeout=30)
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
    # CU2-10: Der Wächter bricht bei Fristablauf per TERM ab; den Grund "frist_vorwaerts" setzt dann er, nicht der Trap.
    assert welt.zustand()["zustand"] == "laeuft"
    welt.uptime(1000.0 + 541)
    welt.waechter("--einmal")
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["grund_code"] == "frist_vorwaerts" and not (welt.opt / "releases" / "0.2.0").exists()


def test_strom_weg_in_laeuft(welt):
    welt.waechter("--zustand-laeuft", "--ziel", "0.2.0", "--commit", welt.tags["0.2.0"])
    (welt.opt / "releases" / "0.2.0").mkdir()
    (welt.opt / "releases" / "0.2.0" / "UNFERTIG").write_text("")
    (welt.fake / "boot_id").write_text("bootB\n")                   # neuer Start, keine Prozesse von vorher
    welt.uptime(30.0)
    assert welt.waechter("--start").returncode == 0
    assert welt.calls() == ["start --no-block tobibox-update-waechter.service"]
    welt.waechter("--einmal")
    z = welt.zustand()
    assert z["zustand"] == "failed" and z["fehlgeschlagen"] == [] and not (welt.opt / "releases" / "0.2.0").exists()
    assert os.readlink(welt.opt / "current") == "releases/0.1.0"


def test_strom_weg_zwischen_testing_und_link(welt):
    _tot(welt, "kill_bei_sync")
    (welt.fake / "boot_id").write_text("bootB\n")
    welt.uptime(30.0)
    _update_dienst_aus(welt)
    assert welt.waechter("--start").returncode == 0                  # Frühschritt: zählt einen Start ohne READY, legt noch nicht zurück
    assert welt.zustand()["zustand"] == "testing" and welt.zustand()["starts_ohne_ready"] == 1
    welt.waechter("--einmal")                                        # erster Schritt nach dem Boot: Frist beginnt neu
    assert welt.zustand()["zustand"] == "testing" and welt.zustand()["boot_id"] == "bootB"
    welt.waechter("--einmal")
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is True and os.readlink(welt.opt / "current") == "releases/0.1.0"


def test_zustand_zurueck_aus_der_schleife(welt):
    welt.vorwaerts()
    d = json.loads((welt.upd / "update.json").read_text())
    d.update(zustand="zurueck", grund="Der neue Stand wurde zurückgelegt.", grund_code="nachpruefung")
    (welt.upd / "update.json").write_text(json.dumps(d))
    davor = len(welt.calls())
    welt.waechter("--einmal")
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is True and f["grund_code"] == "nachpruefung" and f["fehlgeschlagen"] == ["0.2.0"]
    assert os.readlink(welt.opt / "current") == "releases/0.1.0"
    neu = welt.calls()[davor:]
    assert neu.index("stop tobiboxd.service") < neu.index("start --no-block tobiboxd.service")


def test_zustand_zurueck_mit_schon_gesetztem_verweis_stoppt_den_dienst_nicht(welt):
    # Der Frühschritt hat current schon zurückgelegt (derselbe Start läuft mit dem alten Stand): kein Stopp.
    welt.vorwaerts()
    for _ in range(3):
        welt.waechter("--start")
    assert welt.zustand()["zustand"] == "zurueck"
    davor = len(welt.calls())
    welt.waechter("--einmal")
    assert welt.zustand()["zustand"] == "failed" and "stop tobiboxd.service" not in welt.calls()[davor:]


def test_rueckfall_ohne_vorher_meldet_ehrlich_und_stoppt_nichts(welt):
    z = welt.vorwaerts()
    shutil.rmtree(welt.opt / "releases" / "0.1.0")
    welt.pruefung(z["pruef_id"], bestanden=False, grund="mpd")
    davor = len(welt.calls())
    welt.waechter("--einmal")
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is False and "vorige Stand fehlt" in f["grund"] and f["fehlgeschlagen"] == []
    assert not any(c.startswith("stop") for c in welt.calls()[davor:])


def test_fruehschritt_ohne_vorher_schreibt_failed(welt):
    welt.vorwaerts()
    shutil.rmtree(welt.opt / "releases" / "0.1.0")
    davor = len(welt.calls())
    for _ in range(3):
        assert welt.waechter("--start").returncode == 0
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["grund_code"] == "start_ohne_ready" and not any(c.startswith("stop") for c in welt.calls()[davor:])


def test_update_lehnt_ab_wenn_der_laufende_stand_nicht_lesbar_ist(welt):
    # CU2-11 (a): ohne lesbaren vorigen Stand gäbe es später keinen Rückfall: gar nicht erst umlegen.
    (welt.opt / "releases" / "0.1.0" / "VERSION").unlink()
    welt.anfrage()
    welt.update()
    z = welt.zustand()
    assert z["zustand"] == "failed" and "laufende Stand" in z["grund"] and not (welt.fake / "pip.log").exists()
    assert not any(c.startswith("stop") for c in welt.calls())


@pytest.mark.skipif(os.geteuid() == 0, reason="als root lässt sich ein Ordner nicht schreibgeschützt machen")
def test_rueckfall_startet_den_dienst_auch_wenn_der_verweis_nicht_geht(welt):
    z = welt.vorwaerts()
    welt.pruefung(z["pruef_id"], bestanden=False, grund="mpd")
    davor = len(welt.calls())
    os.chmod(welt.opt, 0o555)
    try:
        r = welt.waechter("--einmal")
        assert r.returncode != 0                                     # die Schleife fängt die Ausnahme, der Einzelschritt zeigt sie
        neu = welt.calls()[davor:]
        assert "stop tobiboxd.service" in neu and neu[-1] == "start --no-block tobiboxd.service"   # CU2-11 (b)
        assert welt.zustand()["zustand"] == "zurueck"
    finally:
        os.chmod(welt.opt, 0o755)
    welt.waechter("--einmal")                                        # nächster Takt, Platte wieder gut
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is True and os.readlink(welt.opt / "current") == "releases/0.1.0"


# --- Review CU2: Wächter vor dem Umlegen, Platz, Sperre, Warnungen ------------------------------------------------------------

def test_ohne_laufenden_waechter_wird_nichts_umgelegt(welt):
    (welt.fake / "aktiv.tobibox-update-waechter.service").write_text("inactive\n")
    (welt.fake / "start_fehler.tobibox-update-waechter.service").write_text("")
    welt.anfrage()
    welt.update(TOBIBOX_WAECHTER_VERSUCHE="1")
    z = welt.zustand()
    assert z["zustand"] == "failed" and "Wächter" in z["grund"] and os.readlink(welt.opt / "current") == "releases/0.1.0"
    assert not any(c.startswith("stop") for c in welt.calls())


def test_waechter_stirbt_waehrend_des_baus_nichts_wird_umgelegt(welt):
    welt.marker("pip_waechter_tot")
    welt.anfrage()
    welt.update(TOBIBOX_WAECHTER_VERSUCHE="1")
    z = welt.zustand()
    assert z["zustand"] == "failed" and "Wächter" in z["grund"] and os.readlink(welt.opt / "current") == "releases/0.1.0"
    assert "stop tobiboxd.service" not in welt.calls()


@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync fehlt")
def test_stand_bauen_prueft_den_platz(welt):
    r = welt.update("--stand-bauen", str(welt.quelle), "0.2.0", "0.2.0", welt.tags["0.2.0"], "0", "false", TOBIBOX_FREI_KB="1000")
    assert r.returncode != 0 and "Platz" in r.stdout + r.stderr
    assert not (welt.opt / "releases" / "0.2.0").exists() and not (welt.fake / "pip.log").exists()


@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync fehlt")
def test_stand_bauen_weicht_einem_laufenden_update(welt):
    welt.waechter("--zustand-laeuft", "--ziel", "0.2.0", "--commit", welt.tags["0.2.0"])
    r = welt.update("--stand-bauen", str(welt.quelle), "0.2.1", "0.2.1", welt.tags["0.2.0"], "0", "false")
    assert r.returncode != 0 and "Update läuft" in r.stdout + r.stderr
    assert not (welt.opt / "releases" / "0.2.1").exists() and welt.zustand()["zustand"] == "laeuft"


@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync fehlt")
def test_stand_bauen_nimmt_die_sperre(welt):
    halter = subprocess.Popen([str(welt.opt / "bin" / "update-waechter"), "--mit-sperre", "--", "sleep", "20"], env=welt.env())
    try:
        time.sleep(1.0)
        r = welt.update("--stand-bauen", str(welt.quelle), "0.2.0", "0.2.0", welt.tags["0.2.0"], "0", "false", TOBIBOX_SPERRE_WARTE="1")
        assert r.returncode == 75 and not (welt.opt / "releases" / "0.2.0").exists()
    finally:
        halter.kill()
        halter.wait()


def test_fehlendes_spidev_wird_im_protokoll_gewarnt(welt):
    geraet = welt.root / "spidev0.0"
    geraet.write_text("")
    welt.marker("spidev_fehlt")
    welt.anfrage()
    assert welt.update(TOBIBOX_SPIDEV_GERAET=str(geraet)).returncode == 0
    assert welt.zustand()["zustand"] == "testing" and "spidev" in (welt.upd / "protokoll").read_text()


def _pisugar_server(antwort: bytes):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    gesehen = []

    def lauf():
        c, _ = srv.accept()
        gesehen.append(c.recv(100))
        c.sendall(antwort[:5])
        time.sleep(0.2)                                              # geteilte Antwort
        c.sendall(antwort[5:])
        c.close()
        srv.close()

    th = threading.Thread(target=lauf, daemon=True)
    th.start()
    return srv.getsockname()[1], gesehen, th


@pytest.mark.parametrize("antwort,erwartet", [(b"battery_power_plugged: true\n", 0), (b"battery_power_plugged: false\n", 1)])
def test_lader_pruefen_nimmt_den_port_aus_der_konfiguration(welt, antwort, erwartet):
    port, gesehen, th = _pisugar_server(antwort)
    (welt.opt / "config").mkdir()
    (welt.opt / "config" / "tobibox.toml").write_text(f"[strom]\n# pisugar_port = 1\npisugar_port = {port}  # eigener Port\n[andere]\npisugar_port = 9\n")
    r = welt.waechter("--lader-pruefen", TOBIBOX_LADER_TEST="")
    th.join(5)
    assert r.returncode == erwartet and gesehen == [b"get battery_power_plugged\n"]


# --- Review CU2: install.sh (Stücke des echten Skripts, ohne root) --------------------------------------------------------------

INSTALL = REPO / "deploy" / "pi" / "install.sh"
FAKE_INSTALL = r"""#!/usr/bin/env bash
# Attrappe für install(1): ohne -o/-g (kein root), sonst Kopieren oder Ordner anlegen.
modus=""; dir=0; args=()
while [ $# -gt 0 ]; do
  case "$1" in -m) modus="$2"; shift 2 ;; -o|-g) shift 2 ;; -d) dir=1; shift ;; *) args+=("$1"); shift ;; esac
done
if [ "$dir" = 1 ]; then mkdir -p "${args[@]}"; exit 0; fi
cp "${args[0]}" "${args[1]}"
[ -z "$modus" ] || chmod "$modus" "${args[1]}"
"""


def _stueck(von: str, bis: str, einschliesslich_bis: bool = False) -> str:
    text = INSTALL.read_text(encoding="utf-8")
    a = text.index(von)
    b = text.index(bis, a)
    return text[a:(b + len(bis) if einschliesslich_bis else b)]


def _install_stueck(welt, code: str, **env):
    kopf = (
        'set -euo pipefail\nschritt() { :; }\ninfo() { echo "info: $*"; }\nwarnung() { echo "warnung: $*" >&2; }\n'
        'fehler() { echo "FEHLER: $*" >&2; exit 1; }\nTODO=()\n'
        f'REPO={welt.quelle}\nDEPLOY={REPO / "deploy" / "pi"}\nOPT={welt.opt}\n'
    )
    skript = welt.root / "stueck.sh"
    skript.write_text(kopf + code + '\necho FERTIG\n')
    (welt.fake / "bin" / "install").write_text(FAKE_INSTALL)
    (welt.fake / "bin" / "install").chmod(0o755)
    return subprocess.run(["bash", str(skript)], env=welt.env(**env), capture_output=True, text=True, timeout=120)


def SCHRITT4() -> str:
    """Der Text von Schritt 4 aus dem echten install.sh (ohne die Kopfzeile ``schritt ...``)."""
    return _stueck('schritt "4/13', 'schritt "5/13').split("\n", 1)[1].rsplit("\n# ----", 1)[0]


TOML_ALT = """# Tobi Box
[strom]
quelle = "pisugar"
[toene]
ordner = "{alt}"   # Töne
liste = [
  ["a", "b"],
  ["ordner = \\"{alt}\\""],
]
[sonst]
ordner = "{alt}"
"""


def test_install_toml_umstieg_atomar_und_zielgenau(welt):
    alt = f"{welt.opt}/app/box/sounds/sprache"
    (welt.opt / "config").mkdir()
    toml = welt.opt / "config" / "tobibox.toml"
    toml.write_text(TOML_ALT.format(alt=alt))
    toml.chmod(0o640)
    code = _stueck("TOENE_ALT=", 'rm -f "$TOML_TMP"', True)
    r = _install_stueck(welt, code)
    assert r.returncode == 0 and "FERTIG" in r.stdout, r.stdout + r.stderr
    neu = toml.read_text()
    assert f'ordner = "{welt.opt}/current/sounds/sprache"   # Töne' in neu
    assert f'[sonst]\nordner = "{alt}"' in neu                       # anderer Abschnitt bleibt
    assert f'["ordner = \\"{alt}\\""]' in neu                      # Zeile in der Liste bleibt
    assert (welt.opt / "config" / "tobibox.toml.vor-update").read_text() == TOML_ALT.format(alt=alt)
    assert oct(toml.stat().st_mode & 0o777) == "0o640"
    assert [n for n in os.listdir(welt.opt / "config") if n.startswith(".")] == []   # keine Reste der Zwischendatei
    # zweiter Lauf: nichts mehr zu tun, Sicherung bleibt die erste
    r2 = _install_stueck(welt, code)
    assert r2.returncode == 0 and toml.read_text() == neu and "warnung" not in r2.stderr


def test_install_toml_unbekannter_wert_gibt_nur_eine_warnung(welt):
    (welt.opt / "config").mkdir()
    toml = welt.opt / "config" / "tobibox.toml"
    toml.write_text('[toene]\nordner = "/woanders"\n')
    r = _install_stueck(welt, _stueck("TOENE_ALT=", 'rm -f "$TOML_TMP"', True))
    assert r.returncode == 0 and "von Hand prüfen" in r.stderr and toml.read_text() == '[toene]\nordner = "/woanders"\n'
    assert not (welt.opt / "config" / "tobibox.toml.vor-update").exists()


@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync fehlt")
def test_install_umstieg_ohne_current_baut_und_legt_um(welt):
    (welt.opt / "current").unlink()
    shutil.rmtree(welt.opt / "releases" / "0.1.0")
    shutil.rmtree(welt.opt / "bin")
    (welt.opt / "bin").mkdir()
    (welt.opt / "venv").mkdir()                                      # alte Ordner bleiben liegen
    r = _install_stueck(welt, SCHRITT4())
    assert r.returncode == 0 and "FERTIG" in r.stdout, r.stdout + r.stderr
    assert os.readlink(welt.opt / "current") == "releases/0.2.0"
    assert (welt.opt / "bin" / "update.sh").is_file() and (welt.opt / "bin" / "update-waechter").is_file()
    assert (welt.opt / "venv").is_dir() and "bleiben liegen" in r.stdout
    z = welt.zustand()
    assert z["zustand"] == "ok" and z["version"] == "0.2.0" and z["commit"] == welt.tags["0.2.0"] and z["vorher"] is None
    # zweiter Lauf: der Stand ist schon gebaut und bleibt; nichts wird neu gebaut
    r2 = _install_stueck(welt, SCHRITT4())
    assert r2.returncode == 0 and "ist schon gebaut" in r2.stdout


@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync fehlt")
def test_install_laeuft_nicht_mitten_im_update(welt):
    welt.waechter("--zustand-laeuft", "--ziel", "0.2.0", "--commit", welt.tags["0.2.0"])
    (welt.opt / "bin" / "update.sh").unlink()
    r = _install_stueck(welt, SCHRITT4())
    assert r.returncode == 1 and "Update läuft" in r.stderr
    assert not (welt.opt / "bin" / "update.sh").exists()             # nichts kopiert, bevor der Zustand geprüft ist


def test_install_git_laesst_den_klon_des_menschen_in_ruhe():
    text = INSTALL.read_text(encoding="utf-8")
    assert "git_repo() { git --no-optional-locks " in text


# --- Vertrag zwischen Dienst und Skripten (CU2-7, CU1-8, CU1-12; läuft in der CI mit) -------------------------------
# Python-Seite: ``tobibox.update`` (Dienst). Skript-Seite: ``update.sh`` und ``update-waechter``. Jede Seite liest, was die andere schreibt; dazu
# Musterdateien eines **früheren** Standes (``tests/fixtures/update_formate``): ein neuer Dienst muss sie lesen, ein neuer Wächter ebenso.

FORMATE = Path(__file__).resolve().parents[1] / "fixtures" / "update_formate"
COMMIT_X = "b7827b2c1d4e5f60718293a4b5c6d7e8f9012345"


def _muster(name):
    return json.loads((FORMATE / name).read_text(encoding="utf-8"))


def test_vertrag_die_anfrage_des_dienstes_wird_von_update_sh_gelesen_und_baut_ein_update(welt):
    from tobibox import update as dienst

    dienst.schreibe_anfrage(welt.anf, version="0.2.0", commit=welt.tags["0.2.0"], befehl_id="f3a8d2c1-0b64-4e8a-a5d7-2c9e1b4f6a08",
                            boot_id="bootA", uptime_s=990.0)
    r = welt.waechter("--anfrage-lesen", str(welt.anf / "anfrage.json"))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "version=0.2.0" in r.stdout and f"commit={welt.tags['0.2.0']}" in r.stdout
    r = welt.update()
    assert r.returncode == 0, r.stdout + r.stderr
    assert welt.zustand()["zustand"] == "testing"


def test_vertrag_anfrage_felder_und_muster_stimmen_ueberein(welt, tmp_path):
    from tobibox import update as dienst

    dienst.schreibe_anfrage(tmp_path, version="0.2.1", commit=COMMIT_X, befehl_id="b", boot_id="x", uptime_s=1.0)
    assert set(json.loads((tmp_path / "anfrage.json").read_text())) == set(_muster("anfrage.json"))  # der Schreiber hat kein Feld verloren oder dazubekommen
    m = _muster("anfrage.json")
    m["boot_id"] = "bootA"
    (welt.anf / "anfrage.json").write_text(json.dumps(m))
    welt.uptime(1000.0)
    assert welt.waechter("--anfrage-lesen", str(welt.anf / "anfrage.json")).returncode == 0  # das Muster des früheren Standes ist lesbar


def test_vertrag_die_pruefung_des_dienstes_wird_vom_waechter_gelesen_ok_und_durchgefallen(welt):
    from tobibox import update as dienst

    z = welt.vorwaerts()
    welt.uptime(1100.0)
    welt.aktiv_seit(70)
    dienst.schreibe_pruefung(
        welt.anf, pruef_id=z["pruef_id"], bestanden=True, grund=None, version="0.2.0",
        hart={"stand": True, "mpd": True, "leser": None, "zustandsdateien": True, "toene": True}, weich={"mqtt": True, "netz": False, "werkzeuge": True},
    )
    welt.waechter("--einmal")
    assert welt.zustand()["zustand"] == "ok"


def test_vertrag_pruefung_durchgefallen_mit_dem_punkt_stand(welt):
    from tobibox import update as dienst

    z = welt.vorwaerts()
    dienst.schreibe_pruefung(
        welt.anf, pruef_id=z["pruef_id"], bestanden=False, grund="stand", version="0.1.0",
        hart={"stand": False, "mpd": True, "leser": None, "zustandsdateien": True, "toene": True}, weich={"mqtt": True, "netz": True, "werkzeuge": True},
    )
    welt.waechter("--einmal")
    f = welt.zustand()
    assert f["zustand"] == "failed" and f["rueckfall"] is True and f["grund"] == "Die Prüfung ist durchgefallen: stand."
    assert f["fehlgeschlagen"] == ["0.2.0"]


def test_vertrag_pruefung_des_fruehen_standes_ohne_punkt_stand_ist_fuer_den_waechter_lesbar(welt):
    z = welt.vorwaerts()
    m = _muster("pruefung.json")
    m["pruef_id"] = z["pruef_id"]
    (welt.anf / "pruefung.json").write_text(json.dumps(m))
    welt.uptime(1100.0)
    welt.aktiv_seit(70)
    welt.waechter("--einmal")
    assert welt.zustand()["zustand"] == "ok"


def test_vertrag_pruefung_felder_des_schreibers_sind_die_des_musters(tmp_path):
    from tobibox import update as dienst

    dienst.schreibe_pruefung(tmp_path, pruef_id="p", bestanden=True, grund=None, hart={}, weich={}, version="0.2.0")
    assert set(json.loads((tmp_path / "pruefung.json").read_text())) == set(_muster("pruefung.json"))


def test_vertrag_update_json_des_waechters_wird_vom_dienst_in_jedem_zustand_gelesen(welt):
    from tobibox import update as dienst

    welt.waechter("--zustand-failed", "--text", "x")
    u = dienst.lese_update_json(welt.upd)
    assert u is not None and u.zustand == "failed" and u.rueckfall is False and u.fehlgeschlagen == () and u.ergebnis_id
    welt.waechter("--zustand-laeuft", "--ziel", "0.2.0", "--commit", welt.tags["0.2.0"])
    u = dienst.lese_update_json(welt.upd)
    assert u is not None and u.zustand == "laeuft" and u.ziel == "0.2.0" and u.ziel_commit == welt.tags["0.2.0"]
    welt.waechter("--zustand-testing", "--ziel", "0.2.0", "--commit", welt.tags["0.2.0"], "--vorher", "0.1.0")
    u = dienst.lese_update_json(welt.upd)
    assert u is not None and u.zustand == "testing" and u.pruef_id and u.ziel == "0.2.0" and u.version == "0.2.0"
    d = json.loads((welt.upd / "update.json").read_text())
    assert set(d) == set(_muster("update_testing.json"))  # der Schreiber hat kein Feld verloren oder dazubekommen


def test_vertrag_rueckfall_failed_vom_waechter_wird_vom_dienst_gelesen(welt):
    from tobibox import update as dienst

    z = welt.vorwaerts()
    welt.pruefung(z["pruef_id"], bestanden=False, grund="mpd")
    welt.waechter("--einmal")
    u = dienst.lese_update_json(welt.upd)
    assert u is not None and u.zustand == "failed" and u.rueckfall is True and u.fehlgeschlagen == ("0.2.0",) and u.version == "0.1.0"
    assert set(json.loads((welt.upd / "update.json").read_text())) == set(_muster("update_failed_rueckfall.json"))


@pytest.mark.parametrize("name", ["update_testing.json", "update_failed_rueckfall.json"])
def test_vertrag_muster_des_fruehen_standes_liest_der_dienst(name):
    from tobibox import update as dienst

    u = dienst.parse_update_json((FORMATE / name).read_bytes())
    assert u is not None and u.zustand in ("testing", "failed")


def test_vertrag_muster_des_fruehen_standes_liest_der_waechter(welt):
    (welt.upd / "update.json").write_text((FORMATE / "update_testing.json").read_text())
    r = welt.waechter("--lies", "zustand")
    assert r.returncode == 0 and r.stdout.strip() == "testing"
    assert welt.waechter("--lies", "fehlgeschlagen").stdout.strip() == "0.1.9"


def test_vertrag_platzbedarf_ist_in_dienst_und_update_sh_gleich():
    """CU1-12: Dieselbe Zahl an beiden Stellen; sonst lehnt einmal der Dienst und einmal ``update.sh`` ab, mit verschiedenen Rückmeldungen."""
    import re

    from tobibox import update as dienst

    m = re.search(r'STAND_BEDARF_MB="\$\{TOBIBOX_STAND_BEDARF_MB:-(\d+)\}"', (BIN / "update.sh").read_text())
    assert m and int(m.group(1)) == dienst.STAND_BEDARF_MB
    assert re.search(r"^PLATZ_RESERVE_MB=(\d+)$", (BIN / "update.sh").read_text(), re.M).group(1) == str(dienst.PLATZ_RESERVE_MB)
