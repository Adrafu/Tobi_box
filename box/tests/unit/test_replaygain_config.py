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
    assert " -S " in text  # getaggte Dateien überspringen (zweite Sicherung)
    assert 'ZIEL_LUFS="-18"' in text and '-l "$ZIEL_LUFS"' in text
    assert " -a " not in text  # Track-Modus, kein Album
    for ausschluss in ("-type d", "-name '.*'", "-name '_*'", "-iname 'eingang'", "-name '@*'", "-name '#*'", "-name '$*'"):
        assert ausschluss in text, ausschluss
    assert '-mmin "+$MIN_ALTER_MIN"' in text and '-cmin "+$MIN_ALTER_MIN"' in text
    assert 'PROBE="${PROBE-1}"' in text  # sichere Voreinstellung: schreibt nichts
    assert "trap " in text and "TERM" in text
    assert "replaygain_track_gain" in text and "1048576" in text and "262144" in text


def test_dockerfile_fest_und_amd64() -> None:
    text = (NAS / "Dockerfile").read_text(encoding="utf-8")
    assert "ARG RSGAIN_VERSION=3.8" in text
    assert "amd64" in text and "sha256sum -c" in text
    assert "rsgain-${RSGAIN_VERSION}-Linux.tar.xz" in text and "xz-utils" in text  # statischer Build, kein .deb
    assert "rsgain.deb" not in text and "_amd64.deb" not in text
    assert "ARG RSGAIN_SHA256=4939de3b2022a50edc0751343b10a791ea8c1c9ca6505012f21413bf8de365a0" in text
    assert "rsgain --version" in text  # Rauchtest beim Bau
    assert "latest" not in text.lower()
    assert "FROM debian:trixie-slim@sha256:" in text
    assert "TS-464" not in text


def test_entrypoint_und_compose() -> None:
    ep = (NAS / "entrypoint.sh").read_text(encoding="utf-8")
    assert "setpriv" in ep and "INTERVALL_S:-900" in ep and "kill -TERM" in ep
    compose = (NAS / "compose.yaml").read_text(encoding="utf-8")
    assert ":/medien" in compose or "target: /medien" in compose
    for verboten in ("eingang", "hoerkopien"):
        assert verboten not in compose.replace("# ", "")  # nur medien/ wird eingebunden
    assert 'PROBE: "1"' in compose
    assert "stop_grace_period: 15m" in compose
    assert "MAX_BYTES" in compose and "MAX_DATEIEN" in compose
    assert "max-size" in compose and "PUID" in compose and "PGID" in compose
    assert "create_host_path: false" in compose


def test_keine_privaten_daten() -> None:
    import re

    for pfad in [SKRIPT, NAS / "Dockerfile", NAS / "entrypoint.sh", NAS / "compose.yaml", REPO / "docs" / "betrieb" / "lautheit.md"]:
        text = pfad.read_text(encoding="utf-8")
        assert not re.search(r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}", text), pfad
        assert ".ts.net" not in text, pfad


# --- Auswahl der Dateien, mit falschem rsgain ---------------------------------------------------------------------


def _datei(medien: Path, rel: str, zeit: float | None = None, inhalt: bytes = b"x") -> Path:
    p = medien / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(inhalt)
    t = zeit if zeit is not None else time.time() - 3 * 3600
    os.utime(p, (t, t))
    return p


@pytest.fixture
def baum(tmp_path: Path) -> Path:
    medien = tmp_path / "medien"
    zukunft = time.time() + 3600
    _datei(medien, "serie-a/folge-01.mp3")
    _datei(medien, "serie-a/folge-02.MP3")
    _datei(medien, "serie-a/Folge 03 äöü $x 'q'.m4a")
    _datei(medien, "serie-a/-anfang.mp3")
    _datei(medien, "serie-a/_Intro.mp3")  # normale Datei mit _ am Anfang zählt mit
    _datei(medien, "serie-a/cd/01.flac")
    _datei(medien, "serie-a/neu.mp3", zukunft)  # Änderungszeit jung/in der Zukunft: auslassen
    _datei(medien, "serie-a/cover.jpg")
    _datei(medien, "serie-a/serie.json")
    _datei(medien, "serie-a/buch.m4b")
    _datei(medien, "serie-a/halb.mp3.part")
    _datei(medien, "serie-a/.box/folge-01.mp3/001.mp3")
    _datei(medien, "serie-a/.box/folge-01.mp3@ab12cd34/001.mp3")
    _datei(medien, "serie-a/.versteckt.mp3")
    _datei(medien, "serie-a/._folge-01.mp3")
    _datei(medien, "_upload/abc/x.mp3")
    _datei(medien, "_papierkorb/id/folge.mp3")
    _datei(medien, "Eingang/x.mp3")
    _datei(medien, "eingang/y.mp3")
    _datei(medien, "serie-b/@eaDir/z.mp3")
    _datei(medien, "serie-b/#recycle/z.mp3")
    _datei(medien, "serie-b/$RECYCLE.BIN/z.mp3")
    _datei(medien, "serie-b/folge.ogg")
    _datei(medien, "serie-b/folge.opus")
    _datei(medien, "serie-c/schon.mp3", inhalt=b"ID3\x00REPLAYGAIN_TRACK_GAIN\x00-3 dB")  # schon getaggt
    time.sleep(2.1)  # ctime ist jetzt: damit MIN_ALTER_MIN=0 sie als "älter als 0 min" sieht
    return medien


ERWARTET = sorted(
    [
        "serie-a/folge-01.mp3",
        "serie-a/folge-02.MP3",
        "serie-a/Folge 03 äöü $x 'q'.m4a",
        "serie-a/-anfang.mp3",
        "serie-a/_Intro.mp3",
        "serie-a/cd/01.flac",
        "serie-b/folge.ogg",
        "serie-b/folge.opus",
        # B-005 (Tobias, 11.12.): neue Dateien mit fremdem Lautheits-Tag werden neu gemessen und getaggt (kein -S).
        "serie-c/schon.mp3",
    ]
)


@pytest.fixture
def falsches_rsgain(tmp_path: Path) -> Path:
    """Schreibt ``REPLAYGAIN_TRACK_GAIN`` in jede Datei unter ``/`` (außer bei ``FAKE_NICHT_TAGGEN=1``); ``FAKE_PAUSE`` Sekunden je Aufruf."""
    prog = tmp_path / "rsgain"
    prog.write_text(
        "#!/usr/bin/env bash\n"
        'printf "ARGS %s\\n" "$*" >> "$FAKE_LOG"\n'
        '[ -n "${FAKE_PAUSE:-}" ] && sleep "$FAKE_PAUSE"\n'
        'for a in "$@"; do case "$a" in /*)\n'
        '  echo "DATEI $a" >> "$FAKE_LOG"\n'
        '  [ "${FAKE_NICHT_TAGGEN:-0}" = 1 ] || [ "$SCHREIBEN_ERWARTET" = s ] || echo REPLAYGAIN_TRACK_GAIN=-3 >> "$a";;\n'
        "esac; done\n"
        'exit "${FAKE_RC:-0}"\n'
    )
    prog.chmod(prog.stat().st_mode | stat.S_IEXEC)
    return prog


def _lauf(baum: Path, prog: Path, log: Path, **env: str) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    umgebung = {
        **os.environ,
        "MEDIEN": str(baum),
        "RSGAIN": str(prog),
        "FAKE_LOG": str(log),
        "LOCKDATEI": str(log) + ".lock",
        "STATE_DIR": str(baum.parent / "state"),
        "PROBE": "0",
        "MIN_ALTER_MIN": "0",
        "MAX_DATEIEN": "0",
        "MAX_BYTES": "0",
        **env,
    }
    umgebung["SCHREIBEN_ERWARTET"] = "s" if umgebung["PROBE"] == "1" else "i"
    r = subprocess.run([BASH, str(SKRIPT)], env=umgebung, capture_output=True, text=True, timeout=60, check=False)
    dateien = [z[len("DATEI ") :] for z in (log.read_text().splitlines() if log.exists() else []) if z.startswith("DATEI ")]
    return r, sorted(os.path.relpath(d, baum) for d in dateien)


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_auswahl_und_ausschluesse(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    r, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log")
    assert r.returncode == 0, r.stdout + r.stderr
    assert dateien == ERWARTET
    args = (tmp_path / "log").read_text()
    assert "custom -q -s i -l -18 -c p -I keep -O" in args
    assert " -S " not in args  # B-005: fremde Tags werden überschrieben
    assert " -a " not in args
    assert "Lauf Ende: OK" in r.stdout


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_fremd_getaggte_werden_neu_getaggt_eigene_nicht_und_verbrauchen_den_deckel_nicht(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    # B-005: ein fremder Tag ohne Zustandseintrag ist kein Merker. Das alte Verhalten (Vorab-Filter hat_tag) ist entfallen.
    r, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log")
    assert "serie-c/schon.mp3" in dateien
    assert f"Tagtest={len(ERWARTET)} gewaehlt={len(ERWARTET)}" in r.stdout
    # Zweiter Lauf: der eigene Merker gilt, nichts wird noch einmal getaggt, auch die Fremd-Datei nicht.
    time.sleep(2.1)
    r2, d2 = _lauf(baum, falsches_rsgain, tmp_path / "log2", MAX_DATEIEN="2")
    assert d2 == [] and f"getaggt(Merker)={len(ERWARTET)}" in r2.stdout and "gewaehlt=0" in r2.stdout


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_tag_am_ende_der_datei_wird_erkannt(tmp_path: Path, falsches_rsgain: Path) -> None:
    # hat_tag prüft seit B-005 nur noch nach dem Schreiben und bei "fehler:3" (Heilung), nicht mehr vorab: Zugang über den Zustand.
    medien = tmp_path / "medien"
    gross = _datei(medien, "s/gross.m4a", inhalt=b"\0" * (2 * 1024 * 1024) + b"----:com.apple.iTunes:replaygain_track_gain")
    mitte = _datei(medien, "s/mitte.mp3", inhalt=b"\0" * (3 * 1024 * 1024))
    _fehler3(tmp_path, gross, mitte)
    time.sleep(2.1)
    _lauf(medien, falsches_rsgain, tmp_path / "log")
    assert _nach_lauf(tmp_path) == {"gross.m4a": "getaggt", "mitte.mp3": "fehler:3"}


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_deckel_kommt_in_drei_laeufen_weiter(tmp_path: Path, falsches_rsgain: Path) -> None:
    medien = tmp_path / "medien"
    for n in range(1, 6):
        _datei(medien, f"s/f{n}.mp3")
    time.sleep(2.1)
    gesehen: list[list[str]] = []
    for i in range(4):
        r, dateien = _lauf(medien, falsches_rsgain, tmp_path / f"log{i}", MAX_DATEIEN="2")
        assert r.returncode == 0, r.stdout
        gesehen.append(dateien)
    assert gesehen == [["s/f1.mp3", "s/f2.mp3"], ["s/f3.mp3", "s/f4.mp3"], ["s/f5.mp3"], []]


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_byte_deckel(tmp_path: Path, falsches_rsgain: Path) -> None:
    medien = tmp_path / "medien"
    _datei(medien, "s/a.mp3", inhalt=b"a" * 600)
    _datei(medien, "s/b.mp3", inhalt=b"b" * 600)
    _datei(medien, "s/c.mp3", inhalt=b"c" * 5000)  # größer als der Deckel: kommt allein dran, wenn sie vorn steht
    time.sleep(2.1)
    _, dateien = _lauf(medien, falsches_rsgain, tmp_path / "log", MAX_BYTES="1000")
    assert dateien == ["s/a.mp3"]
    _, dateien = _lauf(medien, falsches_rsgain, tmp_path / "log2", MAX_BYTES="1000")
    assert dateien == ["s/b.mp3"]
    _, dateien = _lauf(medien, falsches_rsgain, tmp_path / "log3", MAX_BYTES="1000")
    assert dateien == ["s/c.mp3"]  # mindestens eine Datei je Lauf


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_mindestalter_prueft_ctime_und_mtime(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    # Änderungszeit überall alt, ctime ist von eben (utime setzt sie): bei 1 min darf nichts drankommen
    r, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log", MIN_ALTER_MIN="1")
    assert dateien == [] and "gewaehlt=0" in r.stdout
    # mit 0 min: nur die Datei mit Änderungszeit in der Zukunft bleibt draußen
    _, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log2", MIN_ALTER_MIN="0")
    assert "serie-a/neu.mp3" not in dateien and dateien == ERWARTET


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_probe_schreibt_nicht_und_deckel_wirkt(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    r, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log", MAX_DATEIEN="2", PROBE="1")
    assert len(dateien) == 2 and "gewaehlt=2" in r.stdout
    assert "-s s" in (tmp_path / "log").read_text() and "-s i" not in (tmp_path / "log").read_text()
    for d in dateien:
        assert b"REPLAYGAIN" not in (baum / d).read_bytes()


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_probe_ist_voreinstellung(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k != "PROBE"}
    env.update(MEDIEN=str(baum), RSGAIN=str(falsches_rsgain), FAKE_LOG=str(tmp_path / "log"), LOCKDATEI=str(tmp_path / "lock"), STATE_DIR=str(tmp_path / "state"), MIN_ALTER_MIN="0", SCHREIBEN_ERWARTET="s")
    r = subprocess.run([BASH, str(SKRIPT)], env=env, capture_output=True, text=True, timeout=60, check=False)
    assert "Probe=1" in r.stdout and "-s i" not in (tmp_path / "log").read_text()


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
@pytest.mark.parametrize("name,wert", [("MAX_DATEIEN", ""), ("MAX_DATEIEN", "zwanzig"), ("MAX_BYTES", "-1"), ("MIN_ALTER_MIN", "x"), ("PROBE", "2")])
def test_ungueltige_werte_schreiben_nichts(baum: Path, falsches_rsgain: Path, tmp_path: Path, name: str, wert: str) -> None:
    r, dateien = _lauf(baum, falsches_rsgain, tmp_path / "log", **{name: wert})
    assert r.returncode == 2 and not dateien and "FEHLER" in r.stdout


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_fehlercode_wird_gemeldet(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    r, _ = _lauf(baum, falsches_rsgain, tmp_path / "log", FAKE_RC="1")
    assert r.returncode != 0 and "FEHLER" in r.stdout


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_fehlende_freigabe_ruft_rsgain_nicht(tmp_path: Path, falsches_rsgain: Path) -> None:
    r, dateien = _lauf(tmp_path / "gibt-es-nicht", falsches_rsgain, tmp_path / "log")
    assert r.returncode != 0 and not dateien and "FEHLER" in r.stdout


@pytest.mark.skipif(BASH is None or shutil.which("flock") is None, reason="flock fehlt (am Mac nicht da)")
def test_sperre_ueberspringt_zweiten_lauf(baum: Path, falsches_rsgain: Path, tmp_path: Path) -> None:
    log = tmp_path / "log"
    env = {**os.environ, "MEDIEN": str(baum), "RSGAIN": str(falsches_rsgain), "FAKE_LOG": str(log), "LOCKDATEI": str(log) + ".lock", "STATE_DIR": str(tmp_path / "state"), "PROBE": "0", "MIN_ALTER_MIN": "0", "FAKE_PAUSE": "2", "SCHREIBEN_ERWARTET": "i"}
    erster = subprocess.Popen([BASH, str(SKRIPT)], env=env, stdout=subprocess.PIPE, text=True)
    time.sleep(1)
    zweiter = subprocess.run([BASH, str(SKRIPT)], env=env, capture_output=True, text=True, timeout=30, check=False)
    erster.communicate(timeout=60)
    assert "uebersprungen" in zweiter.stdout


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_stopp_beendet_den_laufenden_stapel_und_beginnt_keinen_neuen(tmp_path: Path, falsches_rsgain: Path) -> None:
    import signal

    medien = tmp_path / "medien"
    for n in range(1, 13):  # 12 Dateien = 3 Stapel zu 5
        _datei(medien, f"s/f{n:02d}.mp3")
    time.sleep(2.1)
    log = tmp_path / "log"
    env = {**os.environ, "MEDIEN": str(medien), "RSGAIN": str(falsches_rsgain), "FAKE_LOG": str(log), "LOCKDATEI": str(log) + ".lock", "STATE_DIR": str(tmp_path / "state"),
           "PROBE": "0", "MIN_ALTER_MIN": "0", "MAX_DATEIEN": "0", "MAX_BYTES": "0", "FAKE_PAUSE": "2", "SCHREIBEN_ERWARTET": "i"}
    p = subprocess.Popen([BASH, str(SKRIPT)], env=env, stdout=subprocess.PIPE, text=True)
    time.sleep(1)  # der erste Stapel läuft
    p.send_signal(signal.SIGTERM)
    aus, _ = p.communicate(timeout=60)
    assert "Stopp angefordert" in aus and "GESTOPPT nach 5 von 12" in aus
    getaggt = [d for d in medien.rglob("*.mp3") if b"REPLAYGAIN" in d.read_bytes()]
    assert len(getaggt) == 5  # der laufende Stapel wurde zu Ende geschrieben, kein zweiter begonnen
    zustand = (tmp_path / "state" / "lautheit.state").read_text().splitlines()
    assert len([z for z in zustand if z.endswith("\tgetaggt")]) == 5  # der Zustand überlebt den Stopp
    env["FAKE_PAUSE"] = ""
    r2 = subprocess.run([BASH, str(SKRIPT)], env=env, capture_output=True, text=True, timeout=60, check=False)
    assert "Tagtest=7" in r2.stdout and "gewaehlt=7" in r2.stdout  # die 5 getaggten werden nicht mehr gelesen


def _zustand(tmp_path: Path) -> list[list[str]]:
    return [z.split("\t") for z in (tmp_path / "state" / "lautheit.state").read_text().splitlines()]


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_zustand_zweiter_lauf_liest_nichts_und_geaenderte_mtime_prueft_neu(tmp_path: Path, falsches_rsgain: Path) -> None:
    medien = tmp_path / "medien"
    for n in range(1, 4):
        _datei(medien, f"s/f{n}.mp3")
    time.sleep(2.1)
    r1, d1 = _lauf(medien, falsches_rsgain, tmp_path / "log1")
    assert len(d1) == 3 and "Tagtest=3" in r1.stdout
    assert sorted(z[3] for z in _zustand(tmp_path)) == ["getaggt"] * 3
    time.sleep(2.1)  # die frisch getaggten Dateien müssen wieder "alt" (ctime) sein
    r2, d2 = _lauf(medien, falsches_rsgain, tmp_path / "log2")
    assert d2 == [] and "Tagtest=0" in r2.stdout and "getaggt(Merker)=3" in r2.stdout
    # HA ersetzt eine Datei: neue Zeit (und Größe) -> wird neu geprüft, ist ungetaggt -> kommt dran
    ersetzt = medien / "s/f2.mp3"
    ersetzt.write_bytes(b"neu")
    t = time.time() - 3600
    os.utime(ersetzt, (t, t))
    time.sleep(2.1)
    r3, d3 = _lauf(medien, falsches_rsgain, tmp_path / "log3")
    assert "Tagtest=1" in r3.stdout and d3 == ["s/f2.mp3"]


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_zustand_fehlerzaehler_stoppt_nach_drei(tmp_path: Path, falsches_rsgain: Path) -> None:
    medien = tmp_path / "medien"
    _datei(medien, "s/kaputt.mp3")
    _datei(medien, "s/gut.mp3")
    time.sleep(2.1)
    for i in (1, 2, 3):
        r, dateien = _lauf(medien, falsches_rsgain, tmp_path / f"log{i}", FAKE_NICHT_TAGGEN="1", FAKE_RC="1")
        assert "kaputt.mp3" in " ".join(dateien) and r.returncode != 0
        assert ["fehler:%d" % i] == [z[3] for z in _zustand(tmp_path) if z[0].endswith("kaputt.mp3")]
    r4, d4 = _lauf(medien, falsches_rsgain, tmp_path / "log4", FAKE_NICHT_TAGGEN="1", FAKE_RC="1")
    assert d4 == [] and "fehler>=3(uebersprungen)=2" in r4.stdout and "uebersprungen nach Fehlern" in r4.stdout and "Tagtest=0" in r4.stdout
    # Größe/Zeit ändern sich: neuer Versuch
    kaputt = medien / "s/kaputt.mp3"
    kaputt.write_bytes(b"anders")
    time.sleep(2.1)
    _, d5 = _lauf(medien, falsches_rsgain, tmp_path / "log5", FAKE_NICHT_TAGGEN="1", FAKE_RC="1")
    assert any("kaputt.mp3" in d for d in d5)


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_probe_traegt_nichts_als_getaggt_ein(tmp_path: Path, falsches_rsgain: Path) -> None:
    medien = tmp_path / "medien"
    _datei(medien, "s/a.mp3")
    _datei(medien, "s/schon.mp3", inhalt=b"REPLAYGAIN_TRACK_GAIN=-1")
    time.sleep(2.1)
    _lauf(medien, falsches_rsgain, tmp_path / "log", PROBE="1")
    zeilen = _zustand(tmp_path)
    assert zeilen == []  # B-005: ein fremder Tag ist kein Merker; die Probe schreibt nichts in den Zustand


# --- Tag-Test: UTF-16, grosser ID3v2-Tag, Dateien nach Fehlern (08.12.) --------------------------------------------


def _fehler3(tmp_path: Path, *dateien: Path) -> None:
    """Trägt die Dateien als "fehler:3" ein: Sie gehen nie an rsgain, nur der Tag-Test (hat_tag) entscheidet über Heilung."""
    for d in dateien:
        _zustand_schreiben(tmp_path, d, "fehler:3")


def _nach_lauf(tmp_path: Path) -> dict[str, str]:
    return {z[0].rsplit("/", 1)[1]: z[3] for z in _zustand(tmp_path)}


def _synchsafe(n: int) -> bytes:
    return bytes([(n >> 21) & 127, (n >> 14) & 127, (n >> 7) & 127, n & 127])


def _id3(rahmen: bytes, fuellung: int = 0, flags: int = 0) -> bytes:
    """ID3v2.3-Kopf mit Rahmen und ``fuellung`` Nullbytes (wie ein Cover-Rahmen, nur ohne Text) danach."""
    return b"ID3\x03\x00" + bytes([flags]) + _synchsafe(len(rahmen) + fuellung) + rahmen + b"\0" * fuellung



def _txxx_utf16() -> bytes:
    text = "replaygain_track_gain".encode("utf-16-le") + b"\0\0" + "-3 dB".encode("utf-16-le")
    inhalt = b"\x01\xff\xfe" + text  # Kodierung 1 (UTF-16 mit BOM)
    return b"TXXX" + len(inhalt).to_bytes(4, "big") + b"\0\0" + inhalt


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_tag_in_utf16_wird_erkannt(tmp_path: Path, falsches_rsgain: Path) -> None:
    medien = tmp_path / "medien"
    a = _datei(medien, "s/utf16.mp3", inhalt=_id3(_txxx_utf16()) + b"\xff\xfb" * 100)
    b = _datei(medien, "s/ohne.mp3", inhalt=_id3(b"") + b"\xff\xfb" * 100)
    _fehler3(tmp_path, a, b)
    time.sleep(2.1)
    _lauf(medien, falsches_rsgain, tmp_path / "log")
    assert _nach_lauf(tmp_path) == {"utf16.mp3": "getaggt", "ohne.mp3": "fehler:3"}  # Fehlalarm heilt, kein Fehlalarm bei ohne


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_tag_hinter_1_mib_in_grossem_id3v2_tag(tmp_path: Path, falsches_rsgain: Path) -> None:
    medien = tmp_path / "medien"
    gross = _id3(b"", fuellung=1_400_000)  # "Cover"
    gross += _txxx_utf16()
    # Groesse im Kopf neu setzen: Fuellung + TXXX-Rahmen
    n = 1_400_000 + len(_txxx_utf16())
    gross = gross[:6] + _synchsafe(n) + gross[10:]
    a = _datei(medien, "s/cover.mp3", inhalt=gross + b"\xff\xfb" * 100)
    # gleiche Grösse des Kopfes, aber kein Tag: darf nicht als getaggt gelten
    leer = _id3(b"", fuellung=1_400_000)
    b = _datei(medien, "s/leer.mp3", inhalt=leer + b"\xff\xfb" * 100)
    # Kein ID3-Kopf: nach 1 MiB wird nicht mehr gesucht
    c = _datei(medien, "s/roh.mp3", inhalt=b"\0" * 1_400_000 + b"replaygain_track_gain" + b"\0" * 300_000)
    _fehler3(tmp_path, a, b, c)
    time.sleep(2.1)
    assert gross.index(b"r\0e\0p\0l") > 1_048_576
    _lauf(medien, falsches_rsgain, tmp_path / "log")
    assert _nach_lauf(tmp_path) == {"cover.mp3": "getaggt", "leer.mp3": "fehler:3", "roh.mp3": "fehler:3"}


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_id3v2_footer_flag_und_deckel(tmp_path: Path, falsches_rsgain: Path) -> None:
    medien = tmp_path / "medien"
    # Tag-Text liegt hinter der Groesse aus dem Kopf, aber innerhalb der 10 Byte des Footers
    kopf = _id3(b"", fuellung=1_100_000, flags=0x10)
    a = _datei(medien, "s/footer.mp3", inhalt=kopf + b"3DI" + b"replaygain_track_gain")
    # ID3-Tag ueber 16 MiB: Suche endet bei 16 MiB
    riesig = b"ID3\x03\x00\x00" + _synchsafe(20 * 1024 * 1024) + b"\0" * (17 * 1024 * 1024) + b"replaygain_track_gain" + b"\0" * (300 * 1024)
    b = _datei(medien, "s/riesig.mp3", inhalt=riesig)
    _fehler3(tmp_path, a, b)
    time.sleep(2.1)
    _lauf(medien, falsches_rsgain, tmp_path / "log")
    assert _nach_lauf(tmp_path) == {"footer.mp3": "getaggt", "riesig.mp3": "fehler:3"}


def _zustand_schreiben(tmp_path: Path, datei: Path, ergebnis: str) -> None:
    st = datei.stat()
    (tmp_path / "state").mkdir(exist_ok=True)
    with (tmp_path / "state" / "lautheit.state").open("a") as f:
        f.write(f"{datei}\t{st.st_size}\t{int(st.st_mtime)}\t{ergebnis}\n")


@pytest.mark.skipif(BASH is None, reason="bash fehlt")
def test_datei_nach_fehlern_mit_tag_wird_getaggt_ohne_tag_bleibt_uebersprungen(tmp_path: Path, falsches_rsgain: Path) -> None:
    medien = tmp_path / "medien"
    mit = _datei(medien, "s/mit.mp3", inhalt=_id3(_txxx_utf16()))
    ohne = _datei(medien, "s/ohne.mp3", inhalt=_id3(b""))
    _zustand_schreiben(tmp_path, mit, "fehler:3")
    _zustand_schreiben(tmp_path, ohne, "fehler:3")
    time.sleep(2.1)
    r, dateien = _lauf(medien, falsches_rsgain, tmp_path / "log")
    assert dateien == []  # rsgain wird nie aufgerufen
    assert not (tmp_path / "log").exists()
    assert "fehler>=3(uebersprungen)=1 geheilt=1" in r.stdout
    assert r.stdout.count("uebersprungen nach Fehlern") == 1 and "s/ohne.mp3" in r.stdout and "s/mit.mp3" not in r.stdout
    zustand = {z[0].rsplit("/", 1)[1]: z[3] for z in _zustand(tmp_path)}
    assert zustand == {"mit.mp3": "getaggt", "ohne.mp3": "fehler:3"}
    # naechster Lauf: mit.mp3 ist Merker, ohne.mp3 weiter uebersprungen
    r2, d2 = _lauf(medien, falsches_rsgain, tmp_path / "log2")
    assert d2 == [] and "getaggt(Merker)=1 fehler>=3(uebersprungen)=1 geheilt=0" in r2.stdout
