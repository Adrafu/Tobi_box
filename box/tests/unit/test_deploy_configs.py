"""AP P.1: Konfigurationsdateien für den Pi (``deploy/pi/``, ``box/config/tobibox.pi.example.toml``).

Geprüft wird nur der Text der Dateien, nicht der Pi: ob die Kappung am Ausgang hält, zeigt erst der Pi-Probelauf (P.2).
Die echten ``tobibox.toml*`` werden hier nie geöffnet.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from tobibox import config

REPO = Path(__file__).resolve().parents[3]
PI = REPO / "deploy" / "pi"
BEISPIEL = REPO / "box" / "config" / "tobibox.pi.example.toml"

BOX_UNITS = ["tobiboxd.service", "tobibox-fruehton.service", "tobibox-audio.service", "tobibox-update.service", "tobibox-update-waechter.service", "tobibox-rtc.service", "mpd.service.d/startvolume.conf"]


def lies_unit(name: str) -> dict[str, dict[str, list[str]]]:
    """Unit-Datei lesen: Abschnitt -> Schlüssel -> Liste der Werte (Schlüssel dürfen sich wiederholen; ``configparser`` kann das nicht)."""
    ergebnis: dict[str, dict[str, list[str]]] = {}
    abschnitt = ""
    for zeile in (PI / name).read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith(("#", ";")):
            continue
        if zeile.startswith("[") and zeile.endswith("]"):
            abschnitt = zeile[1:-1]
            ergebnis.setdefault(abschnitt, {})
            continue
        schluessel, _, wert = zeile.partition("=")
        ergebnis[abschnitt].setdefault(schluessel.strip(), []).append(wert.strip())
    return ergebnis


def werte(unit: dict[str, dict[str, list[str]]], abschnitt: str, schluessel: str) -> list[str]:
    """Alle Werte, jeder mit Leerzeichen getrennte Eintrag einzeln (``After=a b`` und ``After=c``)."""
    ausgabe: list[str] = []
    for w in unit.get(abschnitt, {}).get(schluessel, []):
        ausgabe.extend(w.split())
    return ausgabe


def asound_text(ausgabe: str = "klinke") -> str:
    """So setzt install.sh /etc/asound.conf zusammen: gemeinsamer Teil plus Teil für die Ausgabe, ohne Kommentarzeilen."""
    text = (PI / "asound.conf").read_text(encoding="utf-8") + (PI / f"asound.ausgang-{ausgabe}.conf").read_text(encoding="utf-8")
    return "\n".join(z for z in text.splitlines() if not z.lstrip().startswith("#"))


def pcm_bloecke(text: str) -> dict[str, str]:
    return {m.group(1): m.group(2) for m in re.finditer(r"pcm\.(\w+)\s*\{(.*?)\n\}", text, re.S)}


def lies_asound() -> tuple[dict[str, float], dict[str, float]]:
    """``max_dB`` und ``min_dB`` je softvol-Gerät aus ``asound.conf``."""
    text = asound_text()
    maxdb: dict[str, float] = {}
    mindb: dict[str, float] = {}
    for m in re.finditer(r"pcm\.(\w+)\s*\{(.*?)\n\}", text, re.S):
        name, rumpf = m.group(1), m.group(2)
        if "type softvol" not in rumpf:
            continue
        maxdb[name] = float(re.search(r"max_dB\s+(-?[\d.]+)", rumpf).group(1))
        mindb[name] = float(re.search(r"min_dB\s+(-?[\d.]+)", rumpf).group(1))
    return maxdb, mindb


# --- asound.conf ---------------------------------------------------------------------------------------------

def test_asound_beide_regler_mit_gleichem_max_db():
    maxdb, mindb = lies_asound()
    assert set(maxdb) == {"tobi_hoerspiel_regler", "tobi_ton_regler"}
    assert maxdb["tobi_hoerspiel_regler"] == maxdb["tobi_ton_regler"]
    assert mindb["tobi_hoerspiel_regler"] == mindb["tobi_ton_regler"]


def test_asound_max_db_ist_eine_kappung_nicht_ueber_null():
    maxdb, _ = lies_asound()
    assert all(-40.0 <= v <= 0.0 for v in maxdb.values())


def test_asound_karte_nur_mit_platzhalter_nie_mit_nummer():
    for ausgabe in ("klinke", "i2s"):
        code = asound_text(ausgabe)
        assert "@KARTE@" in code
        assert not re.search(r"hw:\d", code)
        assert not re.search(r"card\s+\d", code)


@pytest.mark.parametrize("ausgabe", ["klinke", "i2s"])
def test_asound_plug_vor_jedem_softvol(ausgabe):
    """Anwendungsgeräte: plug -> softvol -> tobi_ausgang; Namen für MPD, aplay und tobibox.toml bleiben, Reglernamen auch."""
    code = asound_text(ausgabe)
    b = pcm_bloecke(code)
    for geraet, regler, name in [("tobi_hoerspiel", "tobi_hoerspiel_regler", "Tobi Hoerspiel"), ("tobi_ton", "tobi_ton_regler", "Tobi Ton")]:
        assert "type plug" in b[geraet] and f'slave.pcm "{regler}"' in b[geraet]
        assert "type softvol" in b[regler] and 'slave.pcm "tobi_ausgang"' in b[regler]
        assert f'name "{name}"' in b[regler]
    assert "type plug" in b["tobi_ausgang"]  # auch vor hw bzw. dmix: Rate, Kanäle und Format der Karte


def test_asound_klinke_ohne_dmix_direkt_auf_hw():
    code = asound_text("klinke")
    assert "dmix" not in code
    assert 'slave.pcm "hw:@KARTE@,0"' in pcm_bloecke(code)["tobi_ausgang"]


def test_asound_i2s_mit_dmix_fuer_beide_benutzer():
    code = asound_text("i2s")
    b = pcm_bloecke(code)
    assert "type dmix" in b["tobi_dmix"]
    assert "ipc_gid audio" in code and "ipc_perm 0660" in code
    assert 'slave.pcm "tobi_dmix"' in b["tobi_ausgang"]
    assert "rate 48000" in code and "channels 2" in code


def test_install_sh_setzt_asound_aus_zwei_vorlagen_zusammen():
    text = (PI / "install.sh").read_text(encoding="utf-8")
    assert 'asound.ausgang-$AUSGABE.conf' in text
    assert (PI / "asound.ausgang-klinke.conf").is_file() and (PI / "asound.ausgang-i2s.conf").is_file()


def test_softvol_bereich_passt_zu_asound():
    maxdb, mindb = lies_asound()
    bereich = maxdb["tobi_hoerspiel_regler"] - mindb["tobi_hoerspiel_regler"]
    konfig = config.lade(BEISPIEL)
    assert konfig.toene.softvol_bereich_db == pytest.approx(bereich)
    assert konfig.toene.kennlinie == config.KENNLINIE_ALSA_SOFTVOL


# --- mpd.conf --------------------------------------------------------------------------------------------------

def mpd_zeilen() -> list[str]:
    return [z.strip() for z in (PI / "mpd.conf").read_text(encoding="utf-8").splitlines() if z.strip() and not z.strip().startswith("#")]


def test_mpd_replaygain_zeilen():
    z = mpd_zeilen()
    assert any(x.split() == ["replaygain", '"track"'] for x in z)
    assert any(x.split() == ["replaygain_preamp", '"0"'] for x in z)
    assert any(x.split() == ["replaygain_missing_preamp", '"-6"'] for x in z)
    assert any(x.split() == ["replaygain_limit", '"yes"'] for x in z)


def test_mpd_puffer_und_nie_von_selbst_weiterspielen():
    z = mpd_zeilen()
    assert any(x.split() == ["audio_buffer_size", '"1024"'] for x in z)
    assert not any(x.startswith("buffer_before_play") for x in z)  # timing.md: in MPD 0.23 veraltet
    assert not any(x.startswith("state_file") for x in z)
    assert any(x.split() == ["restore_paused", '"yes"'] for x in z)
    assert any(x.split() == ["auto_update", '"no"'] for x in z)


def test_mpd_ausgabe_ueber_softvol_mit_hardware_mixer():
    text = "\n".join(mpd_zeilen())
    assert 'device       "tobi_hoerspiel"' in text
    assert 'mixer_type   "hardware"' in text
    assert 'mixer_control "Tobi Hoerspiel"' in text
    assert 'buffer_time  "100000"' in text


def test_mpd_laeuft_als_benutzer_mpd_in_gruppe_audio():
    z = mpd_zeilen()
    assert any(x.split() == ["user", '"mpd"'] for x in z)
    assert any(x.split() == ["group", '"audio"'] for x in z)
    for pfad in ("playlist_directory", "db_file", "sticker_file"):
        assert any(x.startswith(pfad) and "/var/lib/mpd/" in x for x in z), pfad  # Debian-Pfade, Besitzer mpd


def test_install_sh_mpd_rechte_und_ipc_aufraeumen():
    text = (PI / "install.sh").read_text(encoding="utf-8")
    assert "chown -R mpd:audio /var/lib/mpd" in text
    assert 'chmod -R a+rX "$STATE/medien"' in text  # mpd liest die Medien des Benutzers tobibox
    assert "ipcrm -m" in text and "ipcrm -s" in text and "0x005b38b" in text
    assert "== 0" in text  # nur Reste ohne angehängten Prozess (nattch 0)
    assert format(5978293, "08x") == "005b38b5"  # ipc_key aus der I2S-Vorlage


def test_mpd_musikordner_ist_medienordner_der_box():
    konfig = config.lade(BEISPIEL)
    m = re.search(r'music_directory\s+"([^"]+)"', (PI / "mpd.conf").read_text(encoding="utf-8"))
    assert m and Path(m.group(1)) == konfig.pfade.medien


def test_mpd_dropin_ordnet_nach_ton_und_setzt_startlautstaerke():
    u = lies_unit("mpd.service.d/startvolume.conf")
    assert {"sound.target", "local-fs.target"} <= set(werte(u, "Unit", "After"))
    assert any("tobibox-audio-init.sh startvolume" in w for w in u["Service"]["ExecStartPost"])
    assert "Description" not in u.get("Unit", {}) and "ExecStart" not in u.get("Service", {})  # ersetzt die Debian-Unit nicht


# --- tobiboxd.service ----------------------------------------------------------------------------------------------

def test_tobiboxd_notify_und_neustartwerte():
    u = lies_unit("tobiboxd.service")
    assert u["Service"]["Type"] == ["notify"]
    assert u["Service"]["Restart"] == ["on-failure"]
    assert u["Service"]["RestartSec"] == ["3"]
    assert u["Service"]["TimeoutStartSec"] == ["300"]
    # F3 (07.12.): eine ausdrückliche Stopp-Frist mit Reserve über der Gesamtfrist von ``beende`` und dem Warten auf Threads, klar unter der Vorgabe von 90 s
    from tobibox import app as app_modul
    frist = float(u["Service"]["TimeoutStopSec"][0])
    assert frist >= app_modul.ENDE_GESAMT_S + app_modul.THREAD_ENDE_WARTEN_S + 10
    assert frist < 90
    assert u["Service"]["StandardOutput"] == ["journal"]
    assert u["Unit"]["StartLimitIntervalSec"] == ["120"]
    assert u["Unit"]["StartLimitBurst"] == ["5"]


def test_tobiboxd_laufzeitverzeichnis_bleibt_bestehen():
    u = lies_unit("tobiboxd.service")
    assert u["Service"]["RuntimeDirectory"] == ["tobibox"]
    assert u["Service"]["RuntimeDirectoryPreserve"] == ["yes"]
    f = lies_unit("tobibox-fruehton.service")
    assert f["Service"]["RuntimeDirectory"] == u["Service"]["RuntimeDirectory"]
    assert f["Service"]["RuntimeDirectoryPreserve"] == ["yes"]


def test_tobiboxd_reihenfolge_nach_ton_und_mpd_ohne_netz():
    u = lies_unit("tobiboxd.service")
    assert {"local-fs.target", "sound.target", "mpd.service"} <= set(werte(u, "Unit", "After"))
    assert "mpd.service" in werte(u, "Unit", "Wants")
    assert werte(u, "Install", "WantedBy") == ["multi-user.target"]
    assert u["Unit"].get("DefaultDependencies") is None  # Vorgabe-Abhängigkeiten bleiben


def test_startlimit_steht_in_unit_nicht_in_service():
    """B-238 (U4-B2): ``StartLimit*`` unter ``[Service]`` ignoriert systemd (nur eine Warnung im Journal)."""
    for name in [n for n in BOX_UNITS if n.endswith(".service")] + ["tobibox-wlan-waechter.service"]:
        u = lies_unit(name)
        falsch = [k for k in u.get("Service", {}) if k.startswith("StartLimit")]
        assert not falsch, f"{name}: {falsch} gehört nach [Unit]"
    w = lies_unit("tobibox-update-waechter.service")
    assert w["Unit"]["StartLimitIntervalSec"] == ["0"]


def test_rtc_einheit_stellt_die_uhr_vor_dem_dienst_ohne_ihn_aufzuhalten():
    """B-239 (U4-B8): kleine Oneshot-Einheit nach ``pisugar-server``, vor Wächter und Dienst; knapp, immer erfolgreich, kein Zyklus mit dem Frühton."""
    u = lies_unit("tobibox-rtc.service")
    assert "pisugar-server.service" in werte(u, "Unit", "After")
    assert {"tobibox-update-waechter.service", "tobiboxd.service"} <= set(werte(u, "Unit", "Before"))
    # Der Frühton hängt an sysinit.target (DefaultDependencies=no), pisugar-server kommt nach basic.target: ein Before= wäre ein Zyklus
    assert "tobibox-fruehton.service" not in werte(u, "Unit", "Before")
    assert werte(u, "Install", "WantedBy") == ["multi-user.target"]
    sv = u["Service"]
    assert sv["Type"] == ["oneshot"] and int(sv["TimeoutStartSec"][0]) <= 10
    assert sv["ExecStart"] == ["-/opt/tobibox/current/venv/bin/tobibox rtc-stellen"]  # "-": ein Fehler hält den Start nie auf
    assert sv["Environment"].count("TOBIBOX_CONFIG=/opt/tobibox/config/tobibox.toml") == 1


def test_install_sh_installiert_und_aktiviert_die_rtc_einheit():
    t = (PI / "install.sh").read_text()
    assert 'install -m 0644 "$DEPLOY/tobibox-rtc.service" /etc/systemd/system/tobibox-rtc.service' in t
    zeile = next(z for z in t.splitlines() if z.startswith("systemctl enable ") and "tobiboxd.service" in z)
    assert "tobibox-rtc.service" in zeile


def test_tobiboxd_pfade_wie_fruehdienst():
    u = lies_unit("tobiboxd.service")
    f = lies_unit("tobibox-fruehton.service")
    assert u["Service"]["User"] == f["Service"]["User"] == ["tobibox"]
    assert u["Service"]["Environment"][0] == f["Service"]["Environment"][0]  # TOBIBOX_CONFIG
    assert u["Service"]["ExecStart"][0].startswith("/opt/tobibox/current/venv/bin/tobiboxd --config /opt/tobibox/config/tobibox.toml")
    assert f["Service"]["ExecStart"][0].startswith("/opt/tobibox/current/venv/bin/python -m tobibox.fruehton")
    assert u["Unit"]["ConditionPathExists"] == f["Unit"]["ConditionPathExists"] == ["/opt/tobibox/config/tobibox.toml"]


def test_tobiboxd_startet_python_direkt_ohne_shell():
    ex = lies_unit("tobiboxd.service")["Service"]["ExecStart"][0]
    assert not re.search(r"(^|/)(sh|bash)\b", ex.split()[0])


@pytest.mark.parametrize("name", BOX_UNITS)
def test_box_einheiten_warten_nicht_auf_das_netz(name):
    text = (PI / name).read_text(encoding="utf-8")
    code = "\n".join(z for z in text.splitlines() if not z.lstrip().startswith("#"))
    assert "network-online.target" not in code
    assert "NetworkManager-wait-online" not in code


@pytest.mark.parametrize("name", ["tobibox-fruehton.service", "tobibox-audio.service"])
def test_fruehe_einheiten_nach_ton_ausgang(name):
    u = lies_unit(name)
    assert "sound.target" in werte(u, "Unit", "After")


def test_fruehdienst_wartet_auf_ton_regler_ohne_before_tobiboxd():
    f = lies_unit("tobibox-fruehton.service")
    assert "tobibox-audio.service" in werte(f, "Unit", "After")
    assert "Before" not in f["Unit"]


def test_init_skript_alle_aufrufe_mit_timeout_und_endet_mit_null():
    zeilen = [z for z in (PI / "tobibox-audio-init.sh").read_text(encoding="utf-8").splitlines() if not z.lstrip().startswith("#")]
    subprocess.run(["bash", "-n", str(PI / "tobibox-audio-init.sh")], check=True)
    for z in zeilen:
        for programm in ("aplay", "amixer"):
            if re.search(rf"\b{programm}\b", z) and "echo" not in z.split(programm)[0]:
                assert re.search(rf"timeout( -k \d+)? \d+ {programm}\b", z), z
    assert "-r 48000" in "\n".join(zeilen) and "-r 44100" not in "\n".join(zeilen)  # Format der Kette
    assert zeilen[-1].strip() == "exit 0"


def test_ton_regler_dienst_zeitgrenze_ueber_dem_skript():
    u = lies_unit("tobibox-audio.service")
    # Skript im schlimmsten Fall: 5 s Karte + 2 x 4 s aplay + 3 x 4 s amixer = 25 s
    assert int(u["Service"]["TimeoutStartSec"][0]) > 25


def test_ton_regler_dienst_ist_oneshot():
    u = lies_unit("tobibox-audio.service")
    assert u["Service"]["Type"] == ["oneshot"]
    assert u["Service"]["ExecStart"][0].endswith("tobibox-audio-init.sh init")


# --- tobiboxd meldet READY=1 ---------------------------------------------------------------------------------------

def test_tobiboxd_meldet_ready_per_sd_notify():
    app = (REPO / "box" / "src" / "tobibox" / "app.py").read_text(encoding="utf-8")
    assert "notify.bereit()" in app
    assert re.search(r"melde_bereit: bool = True", app)  # der Dienst (main) meldet vorgabemäßig
    notify = (REPO / "box" / "src" / "tobibox" / "notify.py").read_text(encoding="utf-8")
    assert '"READY=1"' in notify


# --- Pi-Beispielkonfiguration ----------------------------------------------------------------------------------------

def test_pi_beispiel_laedt_ohne_warnung(capfd):
    konfig = config.lade(BEISPIEL)
    ausgabe = capfd.readouterr()
    assert "unbekannte_schluessel" not in ausgabe.out + ausgabe.err
    assert "unbekannte_abschnitte" not in ausgabe.out + ausgabe.err
    assert konfig.strom is not None and konfig.strom.quelle == "pisugar"
    assert konfig.strom.taste_pisugar is True  # Vorgabe wegen quelle = "pisugar"
    assert konfig.protokoll.ziel == "stdout"
    assert konfig.lautstaerke.start <= konfig.lautstaerke.max
    assert konfig.netz is None and konfig.mqtt is None and konfig.sync is None


def test_pi_beispiel_pfade_und_ton():
    konfig = config.lade(BEISPIEL)
    assert konfig.pfade.zustand == Path("/var/lib/tobibox")
    assert konfig.pfade.medien == Path("/var/lib/tobibox/medien")
    assert konfig.toene.ordner == Path("/opt/tobibox/app/box/sounds/sprache")
    assert list(konfig.toene.kommando[:4]) == ["aplay", "-q", "-D", "tobi_ton"]
    assert "{datei}" in konfig.toene.kommando
    assert (REPO / "box" / "sounds" / "sprache" / "start.wav").is_file()


def test_pi_beispiel_leser_name_passt_zur_udev_regel():
    konfig = config.lade(BEISPIEL)
    regel = (PI / "99-tobibox-reader.rules.example").read_text(encoding="utf-8")
    m = re.search(r'SYMLINK\+="([^"]+)"', regel)
    assert m and konfig.leser.geraet == "/dev/" + m.group(1)
    assert 'ATTRS{idVendor}=="303a"' in regel and "SERIENNUMMER" in regel
    assert "tobibox-leser" in regel


def test_pi_beispiel_ohne_geheimnisse_und_echte_namen():
    for datei in [BEISPIEL, *PI.glob("*")]:
        if not datei.is_file():
            continue
        text = datei.read_text(encoding="utf-8")
        assert not re.search(r"(?im)^\s*(passwort|password)\s*=\s*\"(?!<)", text), datei
        assert not re.search(r"(?im)^\s*[a-z_]*ssid\s*=", text), datei  # nur auskommentiert, mit Platzhalter


def test_pi_abschaltkommando_passt_zur_sudoers_regel():
    konfig = config.lade(BEISPIEL)
    k = list(konfig.strom.abschalt_kommando)
    assert k[:2] == ["sudo", "-n"]
    install = (PI / "install.sh").read_text(encoding="utf-8")
    assert " ".join(k[2:]) in install  # dieselbe Zeile steht in der sudoers-Regel von install.sh


# --- install.sh ---------------------------------------------------------------------------------------------------

def test_install_sh_syntax_und_schalter():
    pfad = PI / "install.sh"
    subprocess.run(["bash", "-n", str(pfad)], check=True)
    text = pfad.read_text(encoding="utf-8")
    assert "set -euo pipefail" in text
    assert "--ausgabe" in text and "klinke" in text and "i2s" in text
    assert "dtoverlay=max98357a" in text
    assert "pisugar-server" in text and "apt-get install" in text
    assert "pisugar" not in re.findall(r"PAKETE=\(([^)]*)\)", text)[0]  # wird nicht installiert
    for dienst in ["NetworkManager-wait-online", "e2scrub_reap", "ModemManager", "bluetooth", "hciuart", "keyboard-setup"]:
        assert dienst in text


def test_install_sh_ueberschreibt_vorhandene_konfiguration_nie():
    text = (PI / "install.sh").read_text(encoding="utf-8")
    m = re.search(r'if \[ -e "\$OPT/config/tobibox.toml" \]; then(.*?)\nelse(.*?)\nfi\n', text, re.S)
    assert m and "bleibt unverändert" in m.group(1) and "tobibox.pi.example.toml" in m.group(2)


def test_install_sh_wlan_gibt_nie_auf_und_laesst_stromsparen_in_ruhe():
    text = (PI / "install.sh").read_text(encoding="utf-8")
    assert "connection.autoconnect-retries 0" in text
    assert "802-11-wireless" in text
    assert "networkmanager-tobibox.conf" in text
    assert "powersave" not in text.lower()  # Stromsparfunktion bleibt auf der Systemvorgabe
    conf = (PI / "networkmanager-tobibox.conf").read_text(encoding="utf-8")
    zeilen = [z.strip() for z in conf.splitlines() if z.strip() and not z.strip().startswith("#")]
    assert zeilen == ["[main]", "autoconnect-retries-default=0"]


def test_install_sh_legt_zustandsverzeichnis_vor_adduser_an():
    text = (PI / "install.sh").read_text(encoding="utf-8")
    mkdir = text.index('install -d -o root -g root -m 0755 "$STATE"')
    assert mkdir < text.index("adduser --system")
    assert 'install -d -o tobibox -g tobibox -m 0755 "$STATE" "$STATE/medien"' in text  # Besitz wie bisher


def test_install_sh_testmedien_ueberschreiben_nichts():
    text = (PI / "install.sh").read_text(encoding="utf-8")
    assert "--testmedien" in text and "box/medien-sprache" in text
    assert "--ignore-existing" in text and "--chown=tobibox:tobibox" in text
    assert '[ -e "$STATE/medien/$name" ]' in text  # vorhandene Serienordner bleiben unberührt
    block = text[text.index("TESTMEDIEN_NEU=0"):text.index("mpd_aktualisieren()")]
    code = "\n".join(z for z in block.splitlines() if not z.lstrip().startswith("#"))
    assert "--delete" not in code and "rm " not in code
    assert "c.update()" in text  # auto_update ist aus: MPD muss neu einlesen
    assert 'auto_update        "no"' in (PI / "mpd.conf").read_text(encoding="utf-8")
    medien = REPO / "box" / "medien-sprache"
    assert any((d / "serie.json").is_file() for d in medien.iterdir() if d.is_dir())


def test_install_sh_ersetzt_pisugar_poweroff_durch_hook():
    text = (PI / "install.sh").read_text(encoding="utf-8")
    m = re.search(r"if \[ -x /usr/bin/pisugar-poweroff \]; then.*?\nfi\n", text, re.S)
    assert m
    block = m.group(0)
    assert "systemctl disable pisugar-poweroff.service" in block
    assert "mask" not in block and "systemctl enable pisugar" not in text  # deaktivieren, nicht maskieren
    assert "install -d -o root -g root -m 0755 /usr/lib/systemd/system-shutdown" in block
    assert re.search(
        r'install -m 0755 -o root -g root "\$DEPLOY/system-shutdown/tobibox-pisugar-aus" /usr/lib/systemd/system-shutdown/tobibox-pisugar-aus',
        block,
    )
    assert "TODO+=" in block and "WARNUNG" not in block and "warnung" in block  # fehlt das Programm: Warnung + TODO


HOOK = PI / "system-shutdown" / "tobibox-pisugar-aus"


def lauf_hook(tmp_path: Path, arg: str, opts: str | None, programm: bool = True) -> list[str] | None:
    """Hook mit sh und Fake-Programm laufen lassen; gibt die Argumente zurück, mit denen das Programm gerufen wurde (None: nicht gerufen)."""
    out = tmp_path / "args.txt"
    out.unlink(missing_ok=True)
    (tmp_path / "fake-poweroff").unlink(missing_ok=True)
    fake = tmp_path / "fake-poweroff"
    if programm:
        fake.write_text('#!/bin/sh\nfor a in "$@"; do printf \'%s\\n\' "$a"; done > "' + str(out) + '"\n', encoding="utf-8")
        fake.chmod(0o755)
    defaults = tmp_path / "defaults"
    if opts is not None:
        defaults.write_text(f"# Hersteller\nOPTS={opts}\n", encoding="utf-8")
    env = {"PATH": "/usr/bin:/bin", "PISUGAR_POWEROFF_BIN": str(fake), "PISUGAR_DEFAULTS": str(defaults)}
    r = subprocess.run(["sh", str(HOOK), arg], env=env, capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stderr
    return out.read_text(encoding="utf-8").splitlines() if out.exists() else None


def test_hook_ist_ausfuehrbar_und_posix_sh():
    assert HOOK.stat().st_mode & 0o111
    assert HOOK.read_text(encoding="utf-8").startswith("#!/bin/sh\n")


def test_hook_zerlegt_anfuehrungszeichen_und_setzt_countdown_null(tmp_path):
    args = lauf_hook(tmp_path, "poweroff", "\"--model 'PiSugar 3' --countdown 3\"")
    assert args == ["--model", "PiSugar 3", "--countdown", "0"]


def test_hook_liest_die_echte_zeile_der_box_ohne_anfuehrungszeichen(tmp_path):
    # So steht sie auf der Box: Leerzeichen nach "=", kein Anführungszeichen um den Wert; "." würde "--model" als Befehl ausführen.
    args = lauf_hook(tmp_path, "poweroff", " --model 'PiSugar 3' --countdown 3")
    assert args == ["--model", "PiSugar 3", "--countdown", "0"]


def test_hook_entfernt_countdown_in_allen_formen(tmp_path):
    for opts in ["\"--countdown=7 --model 'PiSugar 3'\"", "\"-m 'PiSugar 3' -c 7\"", "\"-c 7 -m 'PiSugar 3'\"", "\"-m 'PiSugar 3' -c7\""]:
        args = lauf_hook(tmp_path, "poweroff", opts)
        assert args is not None and args[-2:] == ["--countdown", "0"], opts
        assert args.count("--countdown") == 1 and "7" not in args and "PiSugar 3" in args, opts
        assert len(args) == 4, opts


def test_hook_behaelt_andere_optionen(tmp_path):
    args = lauf_hook(tmp_path, "poweroff", "\"--model 'PiSugar 3' --retries 5\"")
    assert args == ["--model", "PiSugar 3", "--retries", "5", "--countdown", "0"]


def test_hook_tut_bei_halt_dasselbe_aber_nicht_bei_reboot_und_kexec(tmp_path):
    assert lauf_hook(tmp_path, "halt", "\"-m 'PiSugar 3'\"") == ["-m", "PiSugar 3", "--countdown", "0"]
    for arg in ["reboot", "kexec", ""]:
        assert lauf_hook(tmp_path, arg, "\"-m 'PiSugar 3'\"") is None, arg


def test_hook_still_ohne_datei_oder_programm(tmp_path):
    assert lauf_hook(tmp_path, "poweroff", None) is None
    assert lauf_hook(tmp_path, "poweroff", "\"-m 'PiSugar 3'\"", programm=False) is None


def test_alle_skripte_ausfuehrbar():
    for name in ["install.sh", "tobibox-audio-init.sh", "bin/update.sh", "bin/update-waechter"]:
        assert (PI / name).stat().st_mode & 0o111, name


def starter_text() -> str:
    """So landet der Starter nach dem Schreiben durch install.sh auf der Box: Text zwischen ``<<STARTER`` und ``STARTER``, ``$OPT`` und ``\\$`` aufgelöst."""
    text = (PI / "install.sh").read_text(encoding="utf-8")
    opt = re.search(r"^OPT=(\S+)$", text, re.M).group(1)
    roh = re.search(r"<<STARTER\n(.*?)\nSTARTER\n", text, re.S).group(1)
    return roh.replace("\\$", "$").replace("$OPT", opt) + "\n"


def test_install_sh_schreibt_den_starter_nach_usr_local_bin_tobibox():
    text = (PI / "install.sh").read_text(encoding="utf-8")
    assert re.search(r'install -m 0755 -o root -g root "\$STARTER_TMP" /usr/local/bin/tobibox', text)
    s = starter_text()
    assert s.startswith("#!/usr/bin/env bash\n")
    assert "TOBIBOX_CONFIG" in s and "/opt/tobibox/config/tobibox.toml" in s
    assert "sudo -u tobibox env TOBIBOX_CONFIG=" in s
    assert "/opt/tobibox/current/venv/bin/tobibox" in s and "$OPT" not in s


def test_starter_ist_gueltiges_shell(tmp_path):
    datei = tmp_path / "tobibox"
    datei.write_text(starter_text(), encoding="utf-8")
    r = subprocess.run(["bash", "-n", str(datei)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


# --- Stopp-Fristen beim Abschalten (S3-B3) -------------------------------------------------------------------------

def test_stopfrist_dropins_mpd_und_swapfile():
    for name in ("mpd.service.d/stopfrist.conf", "dphys-swapfile.service.d/stopfrist.conf"):
        u = lies_unit(name)
        assert u["Service"]["TimeoutStopSec"] == ["10"]
        assert "ExecStart" not in u.get("Service", {})  # nur Drop-in, ersetzt die Einheit nicht
    install = (PI / "install.sh").read_text(encoding="utf-8")
    assert "mpd.service.d/stopfrist.conf" in install and "/etc/systemd/system/mpd.service.d/stopfrist.conf" in install
    assert "dphys-swapfile.service.d/stopfrist.conf" in install
    assert "/etc/systemd/system/dphys-swapfile.service.d/stopfrist.conf" in install
    assert "systemctl cat dphys-swapfile.service" in install  # nur, wenn die Einheit existiert
    assert install.index("dphys-swapfile.service.d/stopfrist.conf") < install.index("systemctl daemon-reload")


# --- Schreibpuffer des Kernels (S3-B7) -----------------------------------------------------------------------------

def test_schreibpuffer_datei_hat_genau_die_zwei_werte():
    text = (PI / "sysctl.d" / "90-tobibox-schreibpuffer.conf").read_text(encoding="utf-8")
    werte_gefunden = {}
    for zeile in text.splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#"):
            continue
        schluessel, _, wert = zeile.partition("=")
        werte_gefunden[schluessel.strip()] = wert.strip()
    assert werte_gefunden == {"vm.dirty_background_bytes": "4194304", "vm.dirty_bytes": "16777216"}


def test_install_sh_installiert_und_laedt_schreibpuffer():
    text = (PI / "install.sh").read_text(encoding="utf-8")
    assert "sysctl.d/90-tobibox-schreibpuffer.conf" in text
    assert "/etc/sysctl.d/90-tobibox-schreibpuffer.conf" in text
    assert "sysctl -p /etc/sysctl.d/90-tobibox-schreibpuffer.conf" in text
    assert text.index("sysctl -p /etc/sysctl.d/90-tobibox-schreibpuffer.conf") > text.index("installiere \"$DEPLOY/sysctl.d/")
