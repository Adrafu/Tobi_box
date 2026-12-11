"""B-084: ``install.sh --ausgabe i2s`` im Trockenlauf und Beispielkonfiguration gegen den Pinplan.

``install.sh`` braucht root, Debian 12 und armhf und läuft darum nicht am Mac. Geprüft werden hier
(1) die Schalter und (2) der Abschnitt „config.txt für die Ausgabe“, den der Test aus dem Skript
herausschneidet und mit einer Beispiel-``config.txt`` ausführt, ohne etwas am System zu ändern.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tobibox import config

REPO = Path(__file__).resolve().parents[3]
PI = REPO / "deploy" / "pi"
INSTALL = PI / "install.sh"
BEISPIEL = REPO / "box" / "config" / "tobibox.pi.example.toml"
RING_ANLEITUNG = REPO / "docs" / "betrieb" / "ring-und-hauptknopf.md"

pytestmark = pytest.mark.skipif(not shutil.which("bash"), reason="bash fehlt")

CONFIG_TXT = """\
# Beispiel
dtparam=i2c_arm=on
dtparam=audio=on
dtoverlay=vc4-kms-v3d
auto_initramfs=1
"""


def _ausschnitt() -> str:
    """Der Teil von install.sh, der ``config.txt`` für die gewählte Ausgabe in ``$NEU`` schreibt."""
    text = INSTALL.read_text(encoding="utf-8")
    anfang = text.index('NEU="$(mktemp)"')
    ende = text.index('if config_txt_aendern "$NEU"')
    return text[anfang:ende]


def _config_txt_fuer(tmp_path: Path, ausgabe: str, vorher: str = CONFIG_TXT) -> str:
    quelle = tmp_path / "config.txt"
    quelle.write_text(vorher, encoding="utf-8")
    skript = f'AUSGABE="$1"; CONFIG_TXT="$2"\n{_ausschnitt()}\ncat "$NEU"\n'
    r = subprocess.run(["bash", "-c", skript, "x", ausgabe, str(quelle)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert quelle.read_text(encoding="utf-8") == vorher  # der Ausschnitt schreibt nur in die Zwischendatei
    return r.stdout


# --- Schalter -----------------------------------------------------------------------------------------------------

def test_i2s_wird_als_schalterwert_angenommen_und_bricht_erst_an_der_rootpruefung():
    if os.geteuid() == 0:
        pytest.skip("als root würde install.sh wirklich laufen")
    r = subprocess.run(["bash", str(INSTALL), "--ausgabe", "i2s"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 1
    assert "bitte als root" in r.stderr
    assert "--ausgabe muss" not in r.stderr


def test_unbekannte_ausgabe_wird_abgelehnt():
    r = subprocess.run(["bash", str(INSTALL), "--ausgabe", "bluetooth"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 1
    assert "klinke oder i2s" in r.stderr


def test_ausgabe_ohne_wert_wird_abgelehnt():
    r = subprocess.run(["bash", str(INSTALL), "--ausgabe"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 1
    assert "braucht klinke oder i2s" in r.stderr


def test_hilfe_nennt_i2s():
    r = subprocess.run(["bash", str(INSTALL), "--ausgabe", "i2s", "--hilfe"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0
    assert "--ausgabe i2s" in r.stdout and "MAX98357A" in r.stdout


# --- config.txt im Trockenlauf ----------------------------------------------------------------------------------------

def test_i2s_setzt_overlay_und_schaltet_klinke_ab(tmp_path):
    neu = _config_txt_fuer(tmp_path, "i2s")
    zeilen = neu.splitlines()
    assert zeilen.count("dtoverlay=max98357a # tobibox") == 1
    assert "dtparam=audio=on" not in zeilen
    assert "#dtparam=audio=on # tobibox" in zeilen
    # fremde Zeilen bleiben
    assert "dtparam=i2c_arm=on" in zeilen and "auto_initramfs=1" in zeilen and "dtoverlay=vc4-kms-v3d" in zeilen


def test_i2s_ist_wiederholbar(tmp_path):
    erst = _config_txt_fuer(tmp_path, "i2s")
    zweit = _config_txt_fuer(tmp_path, "i2s", vorher=erst)
    assert zweit == erst


def test_klinke_nimmt_i2s_zurueck(tmp_path):
    i2s = _config_txt_fuer(tmp_path, "i2s")
    zurueck = _config_txt_fuer(tmp_path, "klinke", vorher=i2s)
    assert zurueck == CONFIG_TXT


def test_klinke_laesst_eine_saubere_config_txt_unveraendert(tmp_path):
    assert _config_txt_fuer(tmp_path, "klinke") == CONFIG_TXT


# --- Beispielkonfiguration gegen den Pinplan ------------------------------------------------------------------------

def _ring_pinplan() -> dict[str, int]:
    """GPIO-Nummern für MOSI und SCLK aus der Verdrahtungstabelle der Ring-Anleitung."""
    text = RING_ANLEITUNG.read_text(encoding="utf-8")
    gpio = {}
    for m in re.finditer(r"\|\s*Pi Pin \d+ \(GPIO (\d+), (MOSI|SCLK)\)", text):
        gpio[m.group(2)] = int(m.group(1))
    return gpio


def test_pinplan_ring_liegt_auf_spi0():
    assert _ring_pinplan() == {"MOSI": 10, "SCLK": 11}  # SPI0 (BCM2837: MOSI GPIO 10, SCLK GPIO 11)


def test_beispiel_beschreibt_ring_wie_der_pinplan():
    text = BEISPIEL.read_text(encoding="utf-8")
    plan = _ring_pinplan()
    assert f"GPIO {plan['MOSI']} = MOSI" in text
    assert f"GPIO {plan['SCLK']} = SCLK" in text
    assert "SPI0" in text


def test_beispiel_vorgabe_ring_ist_sim_und_geraet_gehoert_zu_spi0():
    konfig = config.lade(BEISPIEL)
    assert konfig.led.treiber == "sim"  # die Box läuft auch ohne Ring
    assert konfig.led.spi_geraet.startswith("/dev/spidev0.")  # Bus 0 = SPI0


def test_beispiel_mit_spi_treiber_bleibt_gueltig(tmp_path):
    text = BEISPIEL.read_text(encoding="utf-8").replace('treiber = "sim"', 'treiber = "spi"', 1)
    ziel = tmp_path / "t.toml"
    ziel.write_text(text, encoding="utf-8")
    konfig = config.lade(ziel)
    assert konfig.led.treiber == "spi" and konfig.led.spi_geraet == "/dev/spidev0.0"
