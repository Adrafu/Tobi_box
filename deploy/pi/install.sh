#!/usr/bin/env bash
# Tobi Box: Installation auf einem Raspberry Pi (AP P.1).
# Zielsystem: Raspberry Pi OS Lite (Legacy, 32 Bit), Debian 12 Bookworm, armhf, Python 3.11.
#
# Aufruf (im geklonten Repo, als root):
#   sudo deploy/pi/install.sh [--ausgabe klinke|i2s] [--karte NAME] [--testmedien]
#
# Tonweg (Schalter --ausgabe), beides als zwei Vorlagen, die zu /etc/asound.conf zusammengesetzt werden:
#   asound.conf (gemeinsam: Regler "Tobi Hoerspiel" und "Tobi Ton", davor plug)
#   + asound.ausgang-klinke.conf   Klinke: OHNE dmix (softvol -> plug -> hw:Headphones,0). dmix hängt oder scheitert auf dem
#                                  bcm2835-Treiber (Befund am Pi, 01.12.). Hörspiel und Töne teilen sich die Karte über die
#                                  Unterkanäle der Firmware; ob das gleichzeitig geht, ist am Pi zu prüfen (P.2). Ist die Karte
#                                  belegt, scheitert das Öffnen sofort mit "busy", es blockiert nie (die Box beendet aplay außerdem
#                                  nach einer Zeitgrenze).
#   + asound.ausgang-i2s.conf      I2S (MAX98357A): MIT dmix (feste 48000 Hz), beides gleichzeitig.
# MPD läuft als Benutzer mpd (Zeile "user" in mpd.conf). Alte dmix-Reste im Speicher (ipcs) räumt das Skript beim Dienst-Neustart auf.
#
# Das Skript ist idempotent: Es darf nach jedem "git pull" erneut laufen und aktualisiert den Code.
# Es stellt nie Fragen. Eine vorhandene /opt/tobibox/config/tobibox.toml wird nie überschrieben.
# pisugar-server installiert es NICHT (Hersteller-Skript, Modell "PiSugar 3"); es prüft nur, ob er läuft.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEPLOY="$REPO/deploy/pi"
OPT=/opt/tobibox
STATE=/var/lib/tobibox
TODO=()          # Was der Mensch noch tun muss (Zusammenfassung am Ende)
NEUSTART=0       # Neustart nötig (config.txt geändert)

AUSGABE=klinke
KARTE=""
TESTMEDIEN=0

schritt() { printf '\n==> %s\n' "$*"; }
info()    { printf '    %s\n' "$*"; }
warnung() { printf '    WARNUNG: %s\n' "$*" >&2; }
fehler()  { printf 'FEHLER: %s\n' "$*" >&2; exit 1; }

hilfe() {
    cat <<'TEXT'
Aufruf: sudo deploy/pi/install.sh [--ausgabe klinke|i2s] [--karte NAME] [--testmedien]

  --ausgabe klinke   Ton über die Klinkenbuchse des Pi 3 A+ (ALSA-Karte "Headphones"). Vorgabe.
  --ausgabe i2s      Ton über den MAX98357A am I2S-Anschluss (setzt das Overlay in config.txt, Neustart nötig).
  --karte NAME       Name der ALSA-Karte erzwingen (nur wenn die Erkennung nicht passt).
  --testmedien       Die gesprochenen Testserien aus box/medien-sprache/ nach /var/lib/tobibox/medien kopieren (nur Serien, die es dort
                     noch nicht gibt; vorhandene Medien bleiben unberührt) und MPD die Datenbank neu einlesen lassen.
  --hilfe            Diese Hilfe.
TEXT
}

while [ $# -gt 0 ]; do
    case "$1" in
        --ausgabe) [ $# -ge 2 ] || fehler "--ausgabe braucht klinke oder i2s"; AUSGABE="$2"; shift 2 ;;
        --karte)   [ $# -ge 2 ] || fehler "--karte braucht einen Namen"; KARTE="$2"; shift 2 ;;
        --testmedien) TESTMEDIEN=1; shift ;;
        --hilfe|-h|--help) hilfe; exit 0 ;;
        *) hilfe >&2; fehler "unbekannter Schalter: $1" ;;
    esac
done
case "$AUSGABE" in klinke|i2s) ;; *) fehler "--ausgabe muss klinke oder i2s sein, nicht '$AUSGABE'" ;; esac
case "$KARTE" in *[!A-Za-z0-9_-]*) fehler "--karte darf nur Buchstaben, Ziffern, _ und - enthalten" ;; esac

# ---------------------------------------------------------------------------------------------------------
schritt "1/13 Voraussetzungen prüfen"
[ "$(id -u)" -eq 0 ] || fehler "bitte als root starten: sudo deploy/pi/install.sh"
# shellcheck disable=SC1091
. /etc/os-release
[ "${ID:-}" = "debian" ] || [ "${ID_LIKE:-}" = "debian" ] || fehler "kein Debian/Raspberry Pi OS (ID=${ID:-?})"
[ "${VERSION_ID:-}" = "12" ] || fehler "Debian 12 (Bookworm) nötig, gefunden: ${VERSION_ID:-?}"
ARCH="$(dpkg --print-architecture)"
[ "$ARCH" = "armhf" ] || fehler "armhf (32 Bit) nötig, gefunden: $ARCH"
command -v python3 >/dev/null || fehler "python3 fehlt"
python3 -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) else 1)' \
    || fehler "Python 3.11 nötig, gefunden: $(python3 -V 2>&1)"
[ -d "$REPO/box/src/tobibox" ] || fehler "Repo nicht gefunden unter $REPO (box/src/tobibox fehlt)"
info "Debian 12, armhf, $(python3 -V), Ausgabe: $AUSGABE"

# ---------------------------------------------------------------------------------------------------------
schritt "2/13 Pakete (MPD, ALSA-Werkzeuge, Python-venv, rsync, minisign)"
PAKETE=(mpd alsa-utils python3-venv rsync minisign sudo)
FEHLEN=()
for p in "${PAKETE[@]}"; do
    dpkg -s "$p" >/dev/null 2>&1 || FEHLEN+=("$p")
done
if [ "${#FEHLEN[@]}" -gt 0 ]; then
    info "installiere: ${FEHLEN[*]}"
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends "${FEHLEN[@]}"
else
    info "alles schon da"
fi

# ---------------------------------------------------------------------------------------------------------
schritt "3/13 Benutzer, Gruppen und Verzeichnisse"
# Zustandsverzeichnis zuerst: adduser warnt sonst, dass das Heimverzeichnis nicht erreichbar ist. Besitz und Rechte setzt install -d unten.
install -d -o root -g root -m 0755 "$STATE"
if ! id tobibox >/dev/null 2>&1; then
    adduser --system --group --home "$STATE" --no-create-home --shell /usr/sbin/nologin tobibox >/dev/null
    info "Benutzer tobibox angelegt"
fi
usermod -aG audio,dialout tobibox
install -d -o root -g root -m 0755 "$OPT" "$OPT/bin" "$OPT/app"
install -d -o root -g tobibox -m 0750 "$OPT/config"
install -d -o tobibox -g tobibox -m 0755 "$STATE" "$STATE/medien" "$STATE/.rsync-partial"
# MPD läuft als Benutzer mpd (Gruppe audio): eigene Ordner anlegen und die Medien für alle lesbar machen (Dateien o+r, Ordner o+rx).
id mpd >/dev/null 2>&1 || fehler "Benutzer mpd fehlt (Paket mpd nicht installiert?)"
usermod -aG audio mpd
install -d -o mpd -g audio -m 0755 /var/lib/mpd /var/lib/mpd/playlists
chown -R mpd:audio /var/lib/mpd   # Reste aus der Zeit, als MPD als root lief (Datenbank, sticker.sql), sonst nicht beschreibbar
chmod -R a+rX "$STATE/medien"
info "Code: $OPT, Zustand und Medien: $STATE"

# Zustandsverzeichnis mit noatime (jedes Lesen schreibt sonst auf die SD-Karte). Pi OS hat es auf / meist schon.
if findmnt -no OPTIONS --target "$STATE" | tr ',' '\n' | grep -qx noatime; then
    info "Dateisystem von $STATE ist mit noatime eingebunden"
else
    MP="$(findmnt -no TARGET --target "$STATE")"
    if [ ! -e /etc/fstab.vor-tobibox ]; then cp -a /etc/fstab /etc/fstab.vor-tobibox; fi
    if awk -v mp="$MP" '$1 !~ /^#/ && $2 == mp {found=1} END {exit !found}' /etc/fstab; then
        awk -v mp="$MP" 'BEGIN{OFS="\t"} $1 !~ /^#/ && $2 == mp && $4 !~ /noatime/ {$4 = $4 ",noatime"} {print}' /etc/fstab >/etc/fstab.neu
        mv /etc/fstab.neu /etc/fstab
        mount -o remount,noatime "$MP" || warnung "remount mit noatime fehlgeschlagen; gilt nach dem nächsten Neustart"
        info "noatime für $MP in /etc/fstab ergänzt (Sicherung: /etc/fstab.vor-tobibox)"
    else
        warnung "$MP steht nicht in /etc/fstab; noatime bitte von Hand setzen"
        TODO+=("noatime für $MP in /etc/fstab setzen (Schreibbudget)")
    fi
fi

# ---------------------------------------------------------------------------------------------------------
schritt "4/13 Code nach $OPT/app kopieren und Python-Umgebung bauen"
# Eigener Unterordner app/: --delete kann config/, venv/ und den Zustand nie berühren.
# Nicht kopiert: Tests, lokale Testmedien, Laufzeitdaten und die Konfigurationen (config/ enthält lokale Dateien mit Passwörtern).
mkdir -p "$OPT/app/box"
rsync -a --delete \
    --exclude '__pycache__/' --exclude '*.pyc' --exclude '*.egg-info/' --exclude 'build/' \
    --exclude 'tests/' --exclude 'var/' --exclude 'config/' --exclude 'medien-beispiel/' --exclude 'medien-sprache/' \
    "$REPO/box/" "$OPT/app/box/"
if [ ! -x "$OPT/venv/bin/python" ]; then
    python3 -m venv "$OPT/venv"
    info "venv angelegt"
fi
# Erst die festen Abhängigkeiten (pyproject.toml), dann das Paket selbst neu (gleiche Versionsnummer: --force-reinstall).
"$OPT/venv/bin/pip" install --quiet --disable-pip-version-check "$OPT/app/box"
"$OPT/venv/bin/pip" install --quiet --disable-pip-version-check --force-reinstall --no-deps "$OPT/app/box"
rm -rf "$OPT/app/box/build" "$OPT/app/box/src/tobibox.egg-info"
info "Paket tobibox installiert: $("$OPT/venv/bin/python" -c 'import tobibox; print(tobibox.__version__)')"

# ---------------------------------------------------------------------------------------------------------
schritt "5/13 ALSA-Karte und Ausgabe ($AUSGABE)"
CONFIG_TXT=/boot/firmware/config.txt
[ -f "$CONFIG_TXT" ] || CONFIG_TXT=/boot/config.txt
config_txt_aendern() {   # $1 = neuer Inhalt liegt in /tmp-Datei $2
    if ! cmp -s "$CONFIG_TXT" "$1"; then
        [ -e "$CONFIG_TXT.vor-tobibox" ] || cp -a "$CONFIG_TXT" "$CONFIG_TXT.vor-tobibox"
        cat "$1" >"$CONFIG_TXT"
        NEUSTART=1
        return 0
    fi
    return 1
}
NEU="$(mktemp)"
if [ "$AUSGABE" = "i2s" ]; then
    # Overlay "max98357a" (raspberrypi/linux, overlays/README: "Configures the Maxim MAX98357A I2S DAC"; Adafruit nennt für diesen
    # Chip dasselbe Overlay) ist der Treiber für genau diesen Verstärker. Es braucht keine eigene Karte "hifiberry-dac".
    # Parameter: no-sdmode (SD_MODE-Pin nicht verwalten), sdmode-pin (Vorgabe GPIO4). Pin und Verdrahtung sind noch offen (Breadboard).
    # Onboard-Audio aus: sonst gäbe es zwei Karten und die Nummern verschöben sich.
    sed -e 's/^dtparam=audio=on[[:space:]]*$/#dtparam=audio=on # tobibox/' "$CONFIG_TXT" \
        | grep -v '^dtoverlay=max98357a # tobibox$' >"$NEU"
    printf 'dtoverlay=max98357a # tobibox\n' >>"$NEU"
else
    # Klinke: eigene Zeilen zurücknehmen (falls vorher i2s gewählt war).
    sed -e 's/^#dtparam=audio=on # tobibox$/dtparam=audio=on/' "$CONFIG_TXT" | grep -v '^dtoverlay=max98357a # tobibox$' >"$NEU"
fi
if config_txt_aendern "$NEU"; then
    info "$CONFIG_TXT geändert (Sicherung: $CONFIG_TXT.vor-tobibox)"
    TODO+=("Pi neu starten (sudo reboot): $CONFIG_TXT wurde für die Ausgabe '$AUSGABE' geändert")
else
    info "$CONFIG_TXT passt schon"
fi
rm -f "$NEU"

if [ -z "$KARTE" ]; then
    if [ "$AUSGABE" = "klinke" ]; then
        KARTE=Headphones
    else
        # Name der I2S-Karte: erste Karte, die weder Klinke noch HDMI ist. Gibt es sie noch nicht (vor dem Neustart), steht ein Platzhalter.
        KARTE="$(sed -n 's/^ *[0-9]* \[\([A-Za-z0-9_-]*\) *\].*/\1/p' /proc/asound/cards 2>/dev/null | grep -v -e '^Headphones$' -e '^vc4hdmi' | head -n 1 || true)"
        if [ -z "$KARTE" ]; then
            KARTE=MAX98357A
            warnung "I2S-Karte noch nicht sichtbar (vor dem Neustart normal); vorläufiger Name: $KARTE"
            TODO+=("Nach dem Neustart 'cat /proc/asound/cards' ansehen und install.sh noch einmal mit --ausgabe i2s --karte <Name> starten")
        fi
    fi
fi
info "ALSA-Karte: $KARTE"
if ! grep -q "\[$KARTE *\]" /proc/asound/cards 2>/dev/null; then
    warnung "Karte '$KARTE' ist im Moment nicht in /proc/asound/cards"
fi

# ---------------------------------------------------------------------------------------------------------
schritt "6/13 Konfigurationsdateien (ALSA, MPD, journald, Ton-Regler)"
installiere() {   # $1 Quelle, $2 Ziel, $3 Modus; ersetzt @KARTE@; gibt 0 zurück, wenn sich etwas geändert hat
    local quelle="$1" ziel="$2" modus="${3:-0644}" tmp
    tmp="$(mktemp)"
    sed "s/@KARTE@/$KARTE/g" "$quelle" >"$tmp"
    install -d "$(dirname "$ziel")"
    if [ -f "$ziel" ] && cmp -s "$tmp" "$ziel"; then rm -f "$tmp"; return 1; fi
    install -m "$modus" -o root -g root "$tmp" "$ziel"
    rm -f "$tmp"
    info "geschrieben: $ziel"
    return 0
}
GEAENDERT_MPD=0
if [ -f /etc/mpd.conf ] && [ ! -e /etc/mpd.conf.vor-tobibox ]; then cp -a /etc/mpd.conf /etc/mpd.conf.vor-tobibox; fi
[ -f /etc/asound.conf ] && [ ! -e /etc/asound.conf.vor-tobibox ] && ! grep -q 'tobi_hoerspiel' /etc/asound.conf && cp -a /etc/asound.conf /etc/asound.conf.vor-tobibox
ASOUND_TMP="$(mktemp)"
cat "$DEPLOY/asound.conf" "$DEPLOY/asound.ausgang-$AUSGABE.conf" >"$ASOUND_TMP"
installiere "$ASOUND_TMP" /etc/asound.conf && GEAENDERT_MPD=1
rm -f "$ASOUND_TMP"
installiere "$DEPLOY/mpd.conf" /etc/mpd.conf && GEAENDERT_MPD=1
installiere "$DEPLOY/journald-tobibox.conf" /etc/systemd/journald.conf.d/tobibox.conf && systemctl restart systemd-journald
installiere "$DEPLOY/tobibox-audio-init.sh" "$OPT/bin/tobibox-audio-init.sh" 0755 || true
printf 'TOBIBOX_KARTE=%s\nTOBIBOX_START_PROZENT=20\n' "$KARTE" >"$OPT/config/audio.env.neu"
if ! cmp -s "$OPT/config/audio.env.neu" "$OPT/config/audio.env" 2>/dev/null; then
    mv "$OPT/config/audio.env.neu" "$OPT/config/audio.env"; GEAENDERT_MPD=1
else
    rm -f "$OPT/config/audio.env.neu"
fi
chown root:tobibox "$OPT/config/audio.env"; chmod 0640 "$OPT/config/audio.env"

# ---------------------------------------------------------------------------------------------------------
schritt "7/13 Konfiguration der Box"
if [ -e "$OPT/config/tobibox.toml" ]; then
    info "$OPT/config/tobibox.toml gibt es schon: bleibt unverändert"
else
    install -m 0640 -o root -g tobibox "$REPO/box/config/tobibox.pi.example.toml" "$OPT/config/tobibox.toml"
    info "Beispiel kopiert nach $OPT/config/tobibox.toml"
    TODO+=("$OPT/config/tobibox.toml prüfen (Lautstärke, später [netz], [mqtt], [sync]); Passwörter nur dort eintragen")
fi
# Der Dienst darf genau einen Befehl als root: herunterfahren (Akku-Tiefstand, Hauptknopf lang).
SUDOERS_TMP="$(mktemp)"
printf '# Tobi Box: der Box-Dienst darf herunterfahren (abschalt_kommando in tobibox.toml)\ntobibox ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff\n' >"$SUDOERS_TMP"
if visudo -cqf "$SUDOERS_TMP"; then
    if ! cmp -s "$SUDOERS_TMP" /etc/sudoers.d/tobibox 2>/dev/null; then
        install -m 0440 -o root -g root "$SUDOERS_TMP" /etc/sudoers.d/tobibox
        info "geschrieben: /etc/sudoers.d/tobibox"
    fi
else
    warnung "sudoers-Regel ungültig, nicht installiert"
fi
rm -f "$SUDOERS_TMP"
KONFIG_FEHLER="$(mktemp)"
if runuser -u tobibox -- "$OPT/venv/bin/python" -c \
    'from tobibox import config; config.lade("/opt/tobibox/config/tobibox.toml")' 2>"$KONFIG_FEHLER"; then
    info "Konfiguration lässt sich laden"
else
    warnung "Konfiguration fehlerhaft: $(tail -n 1 "$KONFIG_FEHLER")"
    TODO+=("$OPT/config/tobibox.toml korrigieren (siehe Warnung oben)")
fi
rm -f "$KONFIG_FEHLER"

# ---------------------------------------------------------------------------------------------------------
schritt "8/13 Leser (ESP32-S3): udev-Regel"
ESP=()
for d in /sys/bus/usb/devices/*; do
    [ -r "$d/idVendor" ] && [ -r "$d/idProduct" ] || continue
    if [ "$(cat "$d/idVendor")" = "303a" ] && [ "$(cat "$d/idProduct")" = "1001" ]; then
        [ -r "$d/serial" ] && ESP+=("$(cat "$d/serial")")
    fi
done
if [ "${#ESP[@]}" -eq 1 ]; then
    sed "s/SERIENNUMMER/${ESP[0]}/" "$DEPLOY/99-tobibox-reader.rules.example" >/etc/udev/rules.d/99-tobibox-reader.rules
    udevadm control --reload-rules
    udevadm trigger --subsystem-match=tty --action=add
    info "Regel geschrieben (Seriennummer ${ESP[0]}); Gerät: /dev/tobibox-leser"
elif [ "${#ESP[@]}" -gt 1 ]; then
    warnung "${#ESP[@]} ESP32 angesteckt: Seriennummer nicht eindeutig, es wird keine Regel geschrieben"
    TODO+=("Nur den Leser anstecken und install.sh noch einmal ausführen (udev-Regel für /dev/tobibox-leser)")
else
    info "kein ESP32 angesteckt: keine udev-Regel (Vorlage: deploy/pi/99-tobibox-reader.rules.example)"
    TODO+=("Leser (ESP32) anstecken und install.sh noch einmal ausführen: es setzt dann die Seriennummer in die udev-Regel ein")
fi

# ---------------------------------------------------------------------------------------------------------
schritt "9/13 systemd-Einheiten"
install -m 0644 "$DEPLOY/tobiboxd.service" /etc/systemd/system/tobiboxd.service
install -m 0644 "$DEPLOY/tobibox-fruehton.service" /etc/systemd/system/tobibox-fruehton.service
install -m 0644 "$DEPLOY/tobibox-audio.service" /etc/systemd/system/tobibox-audio.service
install -d /etc/systemd/system/mpd.service.d
install -m 0644 "$DEPLOY/mpd.service.d/startvolume.conf" /etc/systemd/system/mpd.service.d/startvolume.conf
systemctl daemon-reload
systemctl enable tobibox-audio.service tobibox-fruehton.service tobiboxd.service mpd.service >/dev/null 2>&1
info "aktiviert: tobibox-audio, tobibox-fruehton, tobiboxd, mpd (alle ohne Warten auf Netz)"

# ---------------------------------------------------------------------------------------------------------
schritt "10/13 Dienste abschalten, die die Startzeit kosten"
for u in NetworkManager-wait-online e2scrub_reap ModemManager bluetooth hciuart keyboard-setup; do
    if systemctl list-unit-files "$u.service" 2>/dev/null | grep -q "^$u.service"; then
        systemctl disable "$u.service" >/dev/null 2>&1 || true
        info "abgeschaltet: $u"
    fi
done

# ---------------------------------------------------------------------------------------------------------
schritt "11/13 WLAN: nie aufgeben (NetworkManager)"
# Befund am Pi (01.12.): NetworkManager probiert ein Profil nach der Vorgabe nur 4-mal (autoconnect-retries -1 = 4) und gibt dann
# auf ("config -> failed, reason no-secrets"); der Pi blieb offline, obwohl der Hotspot wieder da war. 0 heißt: unbegrenzt.
# Gilt für alle WLAN-Profile, egal wie sie heißen. Die WLAN-Stromsparfunktion bleibt bewusst auf der Systemvorgabe (Messung P.2).
# Für künftige Profile: [main] autoconnect-retries-default=0 (networkmanager-tobibox.conf). Der Schlüssel [connection] kennt
# connection.autoconnect-retries NICHT (Liste "Supported Properties" der NetworkManager.conf 1.42).
if systemctl is-active --quiet NetworkManager && command -v nmcli >/dev/null; then
    if installiere "$DEPLOY/networkmanager-tobibox.conf" /etc/NetworkManager/conf.d/tobibox.conf; then
        systemctl reload NetworkManager || warnung "NetworkManager ließ sich nicht neu einlesen"
    fi
    WLAN_ANZAHL=0
    while IFS=: read -r uuid typ; do
        [ "$typ" = "802-11-wireless" ] || continue
        WLAN_ANZAHL=$((WLAN_ANZAHL + 1))
        aktuell="$(nmcli -g connection.autoconnect-retries connection show uuid "$uuid" 2>/dev/null || true)"
        if [ "$aktuell" = "0" ]; then
            info "WLAN-Profil $uuid: probiert schon unbegrenzt"
        elif nmcli connection modify uuid "$uuid" connection.autoconnect-retries 0; then
            info "WLAN-Profil $uuid: probiert jetzt unbegrenzt (war: ${aktuell:-?})"
        else
            warnung "WLAN-Profil $uuid ließ sich nicht ändern"
        fi
    done < <(nmcli -t -f UUID,TYPE connection show 2>/dev/null || true)
    if [ "$WLAN_ANZAHL" -eq 0 ]; then
        info "kein WLAN-Profil vorhanden (noch nichts einzustellen; neue Profile erben die Vorgabe aus der conf.d-Datei)"
    fi
else
    info "NetworkManager läuft nicht (oder nmcli fehlt): WLAN-Einstellung übersprungen"
fi

# ---------------------------------------------------------------------------------------------------------
schritt "12/13 PiSugar und I2C prüfen (wird nicht installiert)"
if systemctl is-active --quiet pisugar-server; then
    info "pisugar-server läuft"
else
    warnung "pisugar-server läuft nicht"
    TODO+=("pisugar-server mit dem Hersteller-Skript installieren (Modell: PiSugar 3), danach: sudo systemctl restart tobiboxd")
fi
# pisugar-poweroff.service schaltet den PiSugar nach "poweroff" ab (sonst bleibt der Akku am Pi hängen). Nur prüfen, nie ändern.
if systemctl is-enabled --quiet pisugar-poweroff.service 2>/dev/null; then
    info "pisugar-poweroff.service ist aktiviert"
else
    warnung "pisugar-poweroff.service ist nicht aktiviert"
    TODO+=("pisugar-poweroff.service prüfen (systemctl is-enabled pisugar-poweroff): Er schaltet den PiSugar nach 'poweroff' ab; ohne ihn bleibt die Stromversorgung nach dem Herunterfahren an")
fi
if [ -e /dev/i2c-1 ]; then
    info "I2C ist an (/dev/i2c-1)"
else
    warnung "I2C ist aus"
    TODO+=("I2C einschalten: sudo raspi-config nonint do_i2c 0, dann neu starten")
fi

# ---------------------------------------------------------------------------------------------------------
schritt "13/13 Dienste starten"
ipc_aufraeumen() {
    # Reste von dmix (Schlüssel 5978293 = 0x005b38b5 und der nächste) wegräumen, wenn niemand angehängt ist (nattch 0).
    # Sie gehören sonst root mit falschen Rechten und blockieren oder verwirren das nächste dmix. Läuft ohne Reste leer durch.
    local id n=0
    for id in $(ipcs -m | awk 'tolower($1) ~ /^0x005b38b[56]$/ && $6 == 0 {print $2}'); do
        ipcrm -m "$id" 2>/dev/null && n=$((n + 1))
    done
    # Semaphor nur, wenn kein Speichersegment mit diesem Schlüssel mehr angehängt ist.
    if ! ipcs -m | awk 'tolower($1) ~ /^0x005b38b[56]$/ && $6 > 0 {f=1} END {exit !f}'; then
        for id in $(ipcs -s | awk 'tolower($1) ~ /^0x005b38b[56]$/ {print $2}'); do
            ipcrm -s "$id" 2>/dev/null && n=$((n + 1))
        done
    fi
    info "dmix-Reste aufgeräumt: $n"
}
TESTMEDIEN_NEU=0
if [ "$TESTMEDIEN" -eq 1 ]; then
    # Nur ganze Serienordner, die es im Medienordner noch nicht gibt. Nichts wird überschrieben oder gelöscht (kein --delete).
    # --ignore-existing zusätzlich als Sicherung. Besitz tobibox (Sync schreibt dorthin), Ordner 755 und Dateien 644 (MPD liest als mpd).
    for d in "$REPO"/box/medien-sprache/*/; do
        [ -d "$d" ] || continue
        name="$(basename "$d")"
        if [ -e "$STATE/medien/$name" ]; then
            info "Testmedien: $name gibt es schon, bleibt unberührt"
        else
            rsync -rt --ignore-existing --chown=tobibox:tobibox --chmod=D0755,F0644 "$d" "$STATE/medien/$name/"
            TESTMEDIEN_NEU=$((TESTMEDIEN_NEU + 1))
            info "Testmedien: $name kopiert"
        fi
    done
fi
mpd_aktualisieren() {
    # auto_update ist aus (mpd.conf): neue Dateien kennt MPD erst nach "update". Antwort kommt sofort, das Einlesen läuft im Hintergrund.
    local i
    for i in 1 2 3 4 5 6 7 8 9 10; do
        if "$OPT/venv/bin/python" -c 'from mpd import MPDClient
c = MPDClient(); c.timeout = 5; c.connect("localhost", 6600); c.update(); c.disconnect()' 2>/dev/null; then
            info "MPD liest die Medien neu ein (update)"
            return 0
        fi
        sleep 1
    done
    warnung "MPD-Aktualisierung (update) ging nicht durch"
    TODO+=("MPD die Medien einlesen lassen: sudo -u tobibox $OPT/venv/bin/python -c 'from mpd import MPDClient; c = MPDClient(); c.connect(\"localhost\", 6600); c.update()'")
}
if [ "$GEAENDERT_MPD" -eq 1 ]; then
    systemctl stop mpd.service || true
    ipc_aufraeumen
    systemctl restart tobibox-audio.service || warnung "tobibox-audio.service ließ sich nicht starten"
    systemctl restart mpd.service || warnung "mpd.service ließ sich nicht starten (journalctl -u mpd)"
else
    ipc_aufraeumen
    systemctl start mpd.service || true
fi
# Die Box liest die Bibliothek beim Start (und nach einem Sync); der Neustart von tobiboxd unten holt die neuen Serien.
if [ "$TESTMEDIEN" -eq 1 ]; then mpd_aktualisieren; fi
if [ "$NEUSTART" -eq 1 ]; then
    info "tobiboxd wird erst nach dem Neustart gestartet"
else
    systemctl restart tobiboxd.service || warnung "tobiboxd.service ließ sich nicht starten (journalctl -u tobiboxd)"
fi

# ---------------------------------------------------------------------------------------------------------
printf '\n=========================================================\n'
printf 'Zusammenfassung\n'
printf '=========================================================\n'
printf '  Code:           %s/app/box  (Umgebung: %s/venv)\n' "$OPT" "$OPT"
printf '  Konfiguration:  %s/config/tobibox.toml\n' "$OPT"
printf '  Zustand/Medien: %s, %s/medien\n' "$STATE" "$STATE"
printf '  Ton:            %s, Karte %s\n' "$AUSGABE" "$KARTE"
printf '  WLAN:           NetworkManager gibt nie auf (autoconnect-retries 0)\n'
printf '  Prüfen:         systemctl status tobiboxd mpd ; journalctl -u tobiboxd -f\n'
printf '  Aktualisieren:  cd <Repo> && git pull && sudo deploy/pi/install.sh\n'
if [ "${#TODO[@]}" -gt 0 ]; then
    printf '\nNoch zu tun:\n'
    n=1
    for t in "${TODO[@]}"; do printf '  %d. %s\n' "$n" "$t"; n=$((n + 1)); done
else
    printf '\nNichts mehr zu tun.\n'
fi
