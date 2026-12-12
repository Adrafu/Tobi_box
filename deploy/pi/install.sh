#!/usr/bin/env bash
# Tobi Box: Installation auf einem Raspberry Pi (AP P.1).
# Zielsystem: Raspberry Pi OS Lite (Legacy, 32 Bit), Debian 12 Bookworm, armhf, Python 3.11.
#
# Aufruf (im geklonten Repo, als root):
#   sudo deploy/pi/install.sh [--ausgabe klinke|i2s] [--karte NAME] [--testmedien] [--schneller-start an|aus]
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
# Das Skript ist idempotent: Es darf nach jedem "git pull" erneut laufen und baut einen neuen Stand (Box-Update, docs/designs/box-update.md):
# Code, Python-Umgebung und Töne liegen unter /opt/tobibox/releases/<Name>/, der Verweis /opt/tobibox/current zeigt auf den laufenden Stand.
# Der Umstieg einer älteren Box (Design 7) geschieht hier: Die alten Ordner /opt/tobibox/venv und /opt/tobibox/app bleiben liegen
# (nach bestandener Abnahme U4 von Hand löschen). Änderungen unter deploy/pi/ erhöhen deploy/pi/SYSTEM_REV (die CI prüft das).
# Es stellt nie Fragen. Eine vorhandene /opt/tobibox/config/tobibox.toml wird nie überschrieben.
# Startzeit (docs/timing.md, Abschnitt 3): MPD ohne Warten auf network.target (Schritt 9), schlankere mpd.conf, abgeschaltete Dienste (Schritt 10).
# Nur auf Wunsch (Schalter --schneller-start an): config.txt ohne initramfs. Ohne den Schalter fasst das Skript das nie an, auch nicht beim Aktualisieren.
# pisugar-server installiert es NICHT (Hersteller-Skript, Modell "PiSugar 3"); es prüft nur, ob er läuft.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEPLOY="$REPO/deploy/pi"
OPT=/opt/tobibox
STATE=/var/lib/tobibox
UPDATE_ZUSTAND=/var/lib/tobibox-update
TODO=()          # Was der Mensch noch tun muss (Zusammenfassung am Ende)
NEUSTART=0       # Neustart nötig (config.txt geändert)
SCHNELLER=""      # leer = config.txt-Startoptionen nicht anfassen; an | aus

AUSGABE=klinke
KARTE=""
TESTMEDIEN=0

schritt() { printf '\n==> %s\n' "$*"; }
info()    { printf '    %s\n' "$*"; }
warnung() { printf '    WARNUNG: %s\n' "$*" >&2; }
fehler()  { printf 'FEHLER: %s\n' "$*" >&2; exit 1; }

hilfe() {
    cat <<'TEXT'
Aufruf: sudo deploy/pi/install.sh [--ausgabe klinke|i2s] [--karte NAME] [--testmedien] [--schneller-start an|aus]

  --ausgabe klinke   Ton über die Klinkenbuchse des Pi 3 A+ (ALSA-Karte "Headphones"). Vorgabe.
  --ausgabe i2s      Ton über den MAX98357A am I2S-Anschluss (setzt das Overlay in config.txt, Neustart nötig).
  --karte NAME       Name der ALSA-Karte erzwingen (nur wenn die Erkennung nicht passt).
  --testmedien       Die gesprochenen Testserien aus box/medien-sprache/ nach /var/lib/tobibox/medien kopieren (nur Serien, die es dort
                     noch nicht gibt; vorhandene Medien bleiben unberührt) und MPD die Datenbank neu einlesen lassen.
  --schneller-start an    Startzeit: schaltet in config.txt die initramfs ab (auto_initramfs=0). Prüft vorher, dass Kernel und cmdline.txt
                          ohne initramfs von der SD-Karte starten können, und lehnt sonst ab. Neustart nötig. Zurück: --schneller-start aus
                          (oder am Mac in der Boot-Partition die Zeile auto_initramfs=0 wieder auf 1 setzen; docs/betrieb/pi-installation.md).
  --schneller-start aus   nimmt das zurück. Ohne diesen Schalter bleibt config.txt in dieser Hinsicht unberührt (auch beim Aktualisieren).
  --hilfe            Diese Hilfe.
TEXT
}

while [ $# -gt 0 ]; do
    case "$1" in
        --ausgabe) [ $# -ge 2 ] || fehler "--ausgabe braucht klinke oder i2s"; AUSGABE="$2"; shift 2 ;;
        --karte)   [ $# -ge 2 ] || fehler "--karte braucht einen Namen"; KARTE="$2"; shift 2 ;;
        --testmedien) TESTMEDIEN=1; shift ;;
        --schneller-start) [ $# -ge 2 ] || fehler "--schneller-start braucht an oder aus"; SCHNELLER="$2"; shift 2 ;;
        --hilfe|-h|--help) hilfe; exit 0 ;;
        *) hilfe >&2; fehler "unbekannter Schalter: $1" ;;
    esac
done
case "$AUSGABE" in klinke|i2s) ;; *) fehler "--ausgabe muss klinke oder i2s sein, nicht '$AUSGABE'" ;; esac
case "$SCHNELLER" in ""|an|aus) ;; *) fehler "--schneller-start muss an oder aus sein, nicht '$SCHNELLER'" ;; esac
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
schritt "2/13 Pakete (MPD, ALSA-Werkzeuge, Python-venv, rsync, minisign, git)"
PAKETE=(mpd alsa-utils python3-venv rsync minisign sudo git ca-certificates)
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
# SPI0 für den LED-Ring: der Dienst braucht Zugriff auf /dev/spidev0.0 (Gruppe spi; nur, wenn es sie gibt).
if getent group spi >/dev/null; then
    usermod -aG spi tobibox
else
    warnung "Gruppe spi fehlt: der LED-Ring braucht sie (Raspberry Pi OS legt sie an)"
fi
install -d -o root -g root -m 0755 "$OPT" "$OPT/bin" "$OPT/releases"
# Zustand des Updates (Design 4): root-eigen, alle lesen; darin legt nur der Dienst Dateien an (Anfrage, Prüfung).
install -d -o root -g root -m 0755 "$UPDATE_ZUSTAND"
install -d -o root -g tobibox -m 0750 "$OPT/config"
install -d -o tobibox -g tobibox -m 0755 "$STATE" "$STATE/medien" "$STATE/.rsync-partial"
install -d -o root -g tobibox -m 0730 "$STATE/update"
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
schritt "4/13 Stand bauen ($OPT/releases/<Name>) und current umlegen"
export TOBIBOX_OPT="$OPT"
# Zuerst prüfen, ob gerade ein Update läuft (mit dem Wächter aus dem Repo: unter $OPT/bin gibt es ihn beim ersten Mal noch nicht),
# erst danach die Werkzeuge ersetzen; sie gehören zum Systemteil. update.sh --stand-bauen nimmt dieselbe Sperre wie ein Update.
ZUSTAND_UPDATE="$("$DEPLOY/bin/update-waechter" --lies zustand)"
case "$ZUSTAND_UPDATE" in
    ok|failed) ;;
    *) fehler "Ein Update läuft gerade (update.json: $ZUSTAND_UPDATE). Bitte warten und install.sh danach noch einmal starten." ;;
esac
# Neben der Zieldatei schreiben und umbenennen: ein laufendes Skript wird nie mitten im Lesen überschrieben.
werkzeug_installieren() {   # $1 Name unter bin/
    install -m 0755 -o root -g root "$DEPLOY/bin/$1" "$OPT/bin/.$1.neu"
    mv -f "$OPT/bin/.$1.neu" "$OPT/bin/$1"
}
werkzeug_installieren update.sh
werkzeug_installieren update-waechter
W="$OPT/bin/update-waechter"
# --no-optional-locks: als root schreibt "git status" sonst .git/index im Klon des Menschen neu (Besitzer root).
git_repo() { git --no-optional-locks -c safe.directory="$REPO" -C "$REPO" "$@"; }
STAND_VERSION=0.0.0
STAND_ABSTAND=0
STAND_COMMIT=0000000000000000000000000000000000000000
STAND_GEAENDERT=true
if git_repo rev-parse --git-dir >/dev/null 2>&1; then
    STAND_COMMIT="$(git_repo rev-parse 'HEAD^{commit}')"
    STAND_GEAENDERT=false
    [ -z "$(git_repo status --porcelain --untracked-files=no)" ] || STAND_GEAENDERT=true
    # Version aus der nächsten Marke box-vX.Y.Z (Schema 0.MINOR.PATCH); ohne Marke 0.0.0.
    if beschreibung="$(git_repo describe --tags --long --match 'box-v[0-9]*' --abbrev=40 2>/dev/null)" \
        && [[ "$beschreibung" =~ ^box-v((0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3}))-([0-9]+)-g[0-9a-f]{40}$ ]]; then
        STAND_VERSION="${BASH_REMATCH[1]}"
        STAND_ABSTAND="${BASH_REMATCH[5]}"  # Gruppen 2 bis 4 sind die Teile der Version
    else
        STAND_ABSTAND="$(git_repo rev-list --count HEAD)"
        info "keine Marke box-vX.Y.Z gefunden: Version 0.0.0"
    fi
else
    warnung "$REPO ist kein Git-Klon: Version 0.0.0, Commit unbekannt"
fi
# Name des Standes: die Version, wenn der Stand genau der Marke entspricht, sonst mit Abstand und Commit (nie ein Ordner, der schon ein anderer Stand ist).
if [ "$STAND_ABSTAND" = 0 ] && [ "$STAND_GEAENDERT" = false ]; then
    STAND_NAME="$STAND_VERSION"
else
    STAND_NAME="$STAND_VERSION-$STAND_ABSTAND-g${STAND_COMMIT:0:7}"
    [ "$STAND_GEAENDERT" = false ] || STAND_NAME="$STAND_NAME-d$(date +%s)"
fi
AKTUELL_VORHER="$("$W" --link-lesen "$OPT/current" || true)"
STAND_NEU=1
if [ -d "$OPT/releases/$STAND_NAME" ]; then
    if [ "$STAND_GEAENDERT" = false ] && [ ! -e "$OPT/releases/$STAND_NAME/UNFERTIG" ] \
        && "$W" --stand-version "$OPT/releases/$STAND_NAME" | grep -qx "commit=$STAND_COMMIT" \
        && "$OPT/releases/$STAND_NAME/venv/bin/python" -I -c "import tobibox" >/dev/null 2>&1; then
        STAND_NEU=0
        info "Stand $STAND_NAME ist schon gebaut: bleibt"
    elif [ "$AKTUELL_VORHER" = "$STAND_NAME" ]; then
        # Der laufende Stand wird nie überbaut.
        STAND_NAME="$STAND_NAME-r$(date +%s)"
    fi
fi
if [ "$STAND_NEU" -eq 1 ]; then
    "$DEPLOY/bin/update.sh" --stand-bauen "$REPO" "$STAND_NAME" "$STAND_VERSION" "$STAND_COMMIT" "$STAND_ABSTAND" "$STAND_GEAENDERT" \
        || fehler "Der Stand $STAND_NAME ließ sich nicht bauen (Meldungen oben; Netz zu PyPI? Wenig Platz? Läuft ein Update?)"
fi
if [ "$AKTUELL_VORHER" != "$STAND_NAME" ]; then
    "$W" --mit-sperre --warte 30 -- "$W" --link-setzen "$OPT/current" "releases/$STAND_NAME"
    VORHER_NAME="$AKTUELL_VORHER"
else
    VORHER_NAME="$("$W" --lies vorher)"
fi
# Höchstens zwei Stände: der neue und der bisherige. Alles andere in releases/ geht (die alten Ordner venv/ und app/ liegen außerhalb).
"$W" --mit-sperre --warte 30 -- "$W" --zustand-installiert --vorher "${VORHER_NAME:-}"
"$W" --mit-sperre --warte 30 -- "$W" --aufraeumen-staende ${VORHER_NAME:+"$VORHER_NAME"}
info "Stand $STAND_NAME ($STAND_VERSION, $(printf '%.7s' "$STAND_COMMIT")) ist current; vorher: ${VORHER_NAME:-keiner}"
if [ -d "$OPT/venv" ] || [ -d "$OPT/app" ]; then
    info "alte Ordner $OPT/venv und $OPT/app bleiben liegen (nach bestandener Abnahme U4 von Hand löschen)"
fi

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

# SPI0 für den LED-Ring (APA102, box/src/tobibox/led_treiber.py): raspi-config schreibt dtparam=spi=on in config.txt. Gilt nach einem Neustart.
if [ -e /dev/spidev0.0 ]; then
    info "SPI0 ist an (/dev/spidev0.0)"
elif command -v raspi-config >/dev/null && raspi-config nonint get_spi 2>/dev/null | grep -qx 0; then
    info "SPI0 ist in config.txt schon eingeschaltet (/dev/spidev0.0 erscheint nach dem Neustart)"
    TODO+=("Pi neu starten (sudo reboot): SPI0 für den LED-Ring wird erst dann sichtbar")
elif command -v raspi-config >/dev/null && raspi-config nonint do_spi 0; then
    info "SPI0 eingeschaltet (raspi-config)"
    NEUSTART=1
    TODO+=("Pi neu starten (sudo reboot): SPI0 für den LED-Ring wurde eingeschaltet")
else
    warnung "SPI0 ließ sich nicht einschalten"
    TODO+=("SPI0 einschalten: sudo raspi-config nonint do_spi 0, dann neu starten (LED-Ring)")
fi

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
# Schreibpuffer begrenzen (Befund S3-B7): wenig Daten warten im Puffer, beim Abschalten gibt es weniger auf die SD-Karte zu schreiben.
installiere "$DEPLOY/sysctl.d/90-tobibox-schreibpuffer.conf" /etc/sysctl.d/90-tobibox-schreibpuffer.conf || true
if sysctl -p /etc/sysctl.d/90-tobibox-schreibpuffer.conf >/dev/null; then info "Schreibpuffer begrenzt (vm.dirty_bytes 16 MB, vm.dirty_background_bytes 4 MB)"; else warnung "Schreibpuffer ließ sich nicht setzen"; fi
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
# Umstieg (Design 7): Die Töne gehören zum Stand. Nur die Zeile [toene] ordner, nur wenn sie noch den alten Wert hat; Sicherung tobibox.toml.vor-update.
# Alles andere in tobibox.toml bleibt unberührt.
TOENE_ALT="$OPT/app/box/sounds/sprache"
TOENE_NEU="$OPT/current/sounds/sprache"
TOML="$OPT/config/tobibox.toml"
# Zwischendatei im selben Ordner (Besitzer und Rechte per cp -a vom Original), dann umbenennen: Strom weg lässt nie eine halbe tobibox.toml zurück.
TOML_TMP="$OPT/config/.tobibox.toml.neu"
cp -a "$TOML" "$TOML_TMP"
# Abschnitt merken nur bei einer echten Kopfzeile ([name] oder [[name]], nichts sonst in der Zeile), nicht bei Zeilen in mehrzeiligen Listen.
awk -v alt="$TOENE_ALT" -v neu="$TOENE_NEU" '
    /^[[:space:]]*\[\[?[A-Za-z0-9_."-]+\]\]?[[:space:]]*(#.*)?$/ { abschnitt = $0; sub(/[[:space:]]*#.*$/, "", abschnitt); gsub(/[[:space:]]/, "", abschnitt) }
    abschnitt == "[toene]" && $0 ~ /^[[:space:]]*ordner[[:space:]]*=/ && (i = index($0, "\"" alt "\"")) > 0 {
        $0 = substr($0, 1, i) neu substr($0, i + length(alt) + 1)
    }
    { print }' "$TOML" >"$TOML_TMP"
if ! cmp -s "$TOML_TMP" "$TOML"; then
    [ -e "$TOML.vor-update" ] || cp -a "$TOML" "$TOML.vor-update"
    sync
    mv -f "$TOML_TMP" "$TOML"
    info "[toene] ordner zeigt jetzt auf $TOENE_NEU (Sicherung: tobibox.toml.vor-update)"
elif ! grep -qF "$TOENE_NEU" "$TOML"; then
    warnung "[toene] ordner in tobibox.toml steht nicht auf $TOENE_NEU (und nicht auf dem alten Wert): von Hand prüfen"
    TODO+=("tobibox.toml: [toene] ordner = \"$TOENE_NEU\" setzen (die Töne gehören zum Stand)")
fi
rm -f "$TOML_TMP"
# Der Dienst darf genau zwei Befehle als root, beide ohne Platzhalter: herunterfahren und das Update starten (Akku-Tiefstand, Hauptknopf lang).
SUDOERS_TMP="$(mktemp)"
printf '# Tobi Box: der Box-Dienst darf herunterfahren (abschalt_kommando in tobibox.toml) und das Update starten\ntobibox ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff\ntobibox ALL=(root) NOPASSWD: /usr/bin/systemctl start --no-block tobibox-update.service\n' >"$SUDOERS_TMP"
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
if runuser -u tobibox -- "$OPT/current/venv/bin/python" -c \
    'from tobibox import config; config.lade("/opt/tobibox/config/tobibox.toml")' 2>"$KONFIG_FEHLER"; then
    info "Konfiguration lässt sich laden"
else
    warnung "Konfiguration fehlerhaft: $(tail -n 1 "$KONFIG_FEHLER")"
    TODO+=("$OPT/config/tobibox.toml korrigieren (siehe Warnung oben)")
fi
rm -f "$KONFIG_FEHLER"
# Starter /usr/local/bin/tobibox, damit "tobibox status" ohne Pfad und ohne --config geht. Jeder Lauf schreibt ihn neu.
# Die Escapes (\$) sind Absicht: nur $OPT wird beim Schreiben eingesetzt, der Rest steht so im Starter.
STARTER_TMP="$(mktemp)"
cat >"$STARTER_TMP" <<STARTER
#!/usr/bin/env bash
# Tobi Box: Starter für das Werkzeug tobibox (von deploy/pi/install.sh geschrieben, bei jedem Lauf neu; nicht von Hand ändern).
# Setzt TOBIBOX_CONFIG auf die Box-Konfiguration, wenn nichts anderes gesetzt ist. Läuft der Aufruf nicht als tobibox,
# startet er das Werkzeug als Benutzer tobibox (wie der Dienst; der Sim-Socket gehört tobibox).
set -euo pipefail
TOBIBOX_CONFIG="\${TOBIBOX_CONFIG:-$OPT/config/tobibox.toml}"
if [ "\$(id -un)" = "tobibox" ]; then
    export TOBIBOX_CONFIG
    exec $OPT/current/venv/bin/tobibox "\$@"
fi
exec sudo -u tobibox env TOBIBOX_CONFIG="\$TOBIBOX_CONFIG" $OPT/current/venv/bin/tobibox "\$@"
STARTER
install -m 0755 -o root -g root "$STARTER_TMP" /usr/local/bin/tobibox
rm -f "$STARTER_TMP"
info "geschrieben: /usr/local/bin/tobibox (Aufruf: tobibox status)"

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
install -m 0644 "$DEPLOY/tobibox-update.service" /etc/systemd/system/tobibox-update.service
install -m 0644 "$DEPLOY/tobibox-update-waechter.service" /etc/systemd/system/tobibox-update-waechter.service
install -m 0644 "$DEPLOY/tobibox-rtc.service" /etc/systemd/system/tobibox-rtc.service   # B-239: Uhr früh aus der RTC
# WLAN-Wächter (B-210): Skript neben der Zieldatei schreiben und umbenennen; derselbe Pfad wie beim Handeinbau (docs/betrieb/wlan-waechter.md).
install -m 0755 -o root -g root "$DEPLOY/bin/wlan-waechter" /usr/local/sbin/.wlan-waechter.neu
mv -f /usr/local/sbin/.wlan-waechter.neu /usr/local/sbin/wlan-waechter
install -m 0644 "$DEPLOY/tobibox-wlan-waechter.service" /etc/systemd/system/tobibox-wlan-waechter.service
install -m 0644 "$DEPLOY/tobibox-wlan-waechter.timer" /etc/systemd/system/tobibox-wlan-waechter.timer
install -d /etc/systemd/system/mpd.service.d
install -m 0644 "$DEPLOY/mpd.service.d/startvolume.conf" /etc/systemd/system/mpd.service.d/startvolume.conf
install -m 0644 "$DEPLOY/mpd.service.d/stopfrist.conf" /etc/systemd/system/mpd.service.d/stopfrist.conf
# Kurze Stopp-Frist auch für die Auslagerungsdatei (Befund S3-B3, 07.12.: swapoff hing beim Abschalten 90 s), nur wenn es die Einheit gibt.
if systemctl cat dphys-swapfile.service >/dev/null 2>&1; then
    install -d /etc/systemd/system/dphys-swapfile.service.d
    install -m 0644 "$DEPLOY/dphys-swapfile.service.d/stopfrist.conf" /etc/systemd/system/dphys-swapfile.service.d/stopfrist.conf
else
    info "dphys-swapfile.service nicht vorhanden: keine Stopp-Frist dafür"
fi
# MPD ohne Warten auf network.target (Befund 01.12.: mpd.service @6.4 s, basic.target @4.4 s; ein Drop-in kann After= nicht entfernen).
# Die Einheit wird aus der installierten Debian-Einheit erzeugt (nur After= ändert sich), nicht als Kopie im Repo: sie bleibt zur
# Paketversion passend und wird bei jedem Lauf neu erzeugt. Passt das Muster nicht, bleibt die Debian-Einheit unverändert.
mpd_einheit_ohne_netzwartezeit() {
    local quelle="" q tmp ziel=/etc/systemd/system/mpd.service
    for q in /usr/lib/systemd/system/mpd.service /lib/systemd/system/mpd.service; do
        if [ -f "$q" ]; then quelle="$q"; break; fi
    done
    if [ -z "$quelle" ]; then warnung "Debian-Einheit mpd.service nicht gefunden: bleibt, wie sie ist"; return 0; fi
    if ! grep -Eq '^After=.*network\.target' "$quelle"; then
        if [ -f "$ziel" ] && grep -q '^# Tobi Box: erzeugt von install.sh' "$ziel"; then rm -f "$ziel"; info "mpd.service: Debian-Einheit wartet nicht mehr auf network.target, eigene Fassung entfernt"; fi
        info "mpd.service: kein network.target in After= (nichts zu ändern)"
        return 0
    fi
    tmp="$(mktemp)"
    {
        printf '# Tobi Box: erzeugt von install.sh aus %s. Einzige Änderung: network.target aus After= gestrichen (Startzeit, docs/betrieb/pi-installation.md).\n' "$quelle"
        sed -E '/^After=/{ s/[[:space:]]+network\.target//g; s/^After=network\.target[[:space:]]*/After=/; }' "$quelle"
    } >"$tmp"
    if grep -E '^After=' "$tmp" | grep -q 'network\.target' || ! grep -q '^ExecStart=' "$tmp"; then
        warnung "mpd.service ließ sich nicht umschreiben (Muster passt nicht): Debian-Einheit bleibt, MPD wartet weiter auf network.target"
        rm -f "$tmp"; return 0
    fi
    if [ -f "$ziel" ] && cmp -s "$tmp" "$ziel"; then
        rm -f "$tmp"; info "mpd.service ohne network.target schon aktuell"
    else
        install -m 0644 -o root -g root "$tmp" "$ziel"; rm -f "$tmp"
        info "geschrieben: $ziel (MPD wartet nicht mehr auf network.target; gilt ab dem nächsten Start)"
    fi
}
mpd_einheit_ohne_netzwartezeit
systemctl daemon-reload
systemctl enable tobibox-audio.service tobibox-fruehton.service tobibox-rtc.service tobiboxd.service mpd.service >/dev/null 2>&1
info "aktiviert: tobibox-audio, tobibox-fruehton, tobibox-rtc, tobiboxd, mpd (alle ohne Warten auf Netz)"
systemctl enable --now tobibox-wlan-waechter.timer >/dev/null 2>&1 || warnung "tobibox-wlan-waechter.timer ließ sich nicht aktivieren"
info "aktiviert: tobibox-wlan-waechter.timer (verbindet das WLAN nach einer Trennung neu)"

# ---------------------------------------------------------------------------------------------------------
schritt "10/13 Startzeit: Dienste abschalten, auf Wunsch initramfs aus"
for u in NetworkManager-wait-online e2scrub_reap ModemManager bluetooth hciuart keyboard-setup; do
    if systemctl list-unit-files "$u.service" 2>/dev/null | grep -q "^$u.service"; then
        systemctl disable "$u.service" >/dev/null 2>&1 || true
        info "abgeschaltet: $u"
    fi
done

# Startzeit, nur auf Wunsch: initramfs abschalten (config.txt, Zeile auto_initramfs). cmdline.txt wird NIE angefasst (eine Zeile, ein Fehler = kein Start).
# Befund 01.12.: Lücke von 5,8 s zwischen dwc_otg und dem Einhängen der Wurzel, dazu "Freeing initrd memory: 10724K" (die initramfs läuft).
# Raspberry Pi OS Bullseye startete ohne initramfs von derselben SD-Karte; ext4 und der SD-Treiber sind im Pi-Kernel fest eingebaut
# (arch/arm/configs/bcm2709_defconfig: CONFIG_EXT4_FS=y, CONFIG_MMC_BCM2835_SDHOST=y). Die Prüfung unten liest das am Pi nach (modules.builtin).
MARKE='# tobibox-schneller-start (vorher: auto_initramfs=1)'
schneller_start_pruefen() {   # gibt 0 zurück, wenn der Pi ohne initramfs starten kann; sonst den Grund auf stdout
    local cmd=/boot/firmware/cmdline.txt mb="/lib/modules/$(uname -r)/modules.builtin"
    [ -f "$cmd" ] || cmd=/boot/cmdline.txt
    [ -f "$cmd" ] || { echo "cmdline.txt nicht gefunden"; return 1; }
    grep -Eq '(^|[[:space:]])root=(PARTUUID=[^[:space:]]+|/dev/mmcblk[0-9]+p[0-9]+)([[:space:]]|$)' "$cmd" \
        || { echo "root= in cmdline.txt ist weder PARTUUID= noch /dev/mmcblkXpY (UUID= oder LABEL= braucht die initramfs)"; return 1; }
    grep -Eq '(^|[[:space:]])rootwait([[:space:]]|$)' "$cmd" || { echo "rootwait fehlt in cmdline.txt"; return 1; }
    grep -Eq '(^|[[:space:]])init=' "$cmd" && { echo "cmdline.txt hat init= (erster Start mit Größenänderung noch nicht gelaufen?)"; return 1; }
    [ "$(findmnt -no FSTYPE /)" = ext4 ] || { echo "Wurzel ist kein ext4"; return 1; }
    case "$(findmnt -no SOURCE /)" in /dev/mmcblk*) ;; *) echo "Wurzel liegt nicht auf der SD-Karte ($(findmnt -no SOURCE /))"; return 1 ;; esac
    [ -r "$mb" ] || { echo "$mb nicht lesbar"; return 1; }
    grep -q 'fs/ext4/ext4\.ko' "$mb" || { echo "ext4 ist im Kernel kein fester Bestandteil"; return 1; }
    grep -q 'mmc/core/mmc_block\.ko' "$mb" || { echo "mmc_block ist im Kernel kein fester Bestandteil"; return 1; }
    grep -Eq 'mmc/host/(bcm2835-sdhost|bcm2835|sdhci-iproc)\.ko' "$mb" || { echo "SD-Treiber ist im Kernel kein fester Bestandteil"; return 1; }
    return 0
}
schneller_start() {   # $1 an | aus
    local neu grund
    neu="$(mktemp)"
    if [ "$1" = an ]; then
        if grep -qxF "$MARKE" "$CONFIG_TXT"; then info "initramfs ist schon abgeschaltet (config.txt)"; rm -f "$neu"; return 0; fi
        if ! grep -Eq '^auto_initramfs=1[[:space:]]*$' "$CONFIG_TXT"; then
            info "config.txt hat keine aktive Zeile auto_initramfs=1: nichts abzuschalten"; rm -f "$neu"; return 0
        fi
        if ! grund="$(schneller_start_pruefen)"; then
            warnung "initramfs bleibt an: $grund"
            TODO+=("--schneller-start an wurde abgelehnt: $grund")
            rm -f "$neu"; return 0
        fi
        awk -v marke="$MARKE" '/^auto_initramfs=1[[:space:]]*$/ && !fertig {print marke; print "auto_initramfs=0"; fertig=1; next} {print}' "$CONFIG_TXT" >"$neu"
        if config_txt_aendern "$neu"; then
            info "$CONFIG_TXT: auto_initramfs=0 (Sicherung: $CONFIG_TXT.vor-tobibox)"
            TODO+=("Pi neu starten (sudo reboot): initramfs ist abgeschaltet. Startet der Pi nicht: SD-Karte am Mac, Boot-Partition, in config.txt auto_initramfs=0 wieder auf 1 setzen")
        fi
    else
        if ! grep -qxF "$MARKE" "$CONFIG_TXT"; then info "initramfs wurde von diesem Skript nicht abgeschaltet: nichts zurückzunehmen"; rm -f "$neu"; return 0; fi
        awk -v marke="$MARKE" '$0 == marke {gesehen=1; next} gesehen && /^auto_initramfs=0[[:space:]]*$/ {print "auto_initramfs=1"; gesehen=0; next} {gesehen=0; print}' "$CONFIG_TXT" >"$neu"
        if config_txt_aendern "$neu"; then
            info "$CONFIG_TXT: auto_initramfs=1 wieder gesetzt"
            TODO+=("Pi neu starten (sudo reboot): initramfs ist wieder an")
        fi
    fi
    rm -f "$neu"
}
if [ -n "$SCHNELLER" ]; then
    schneller_start "$SCHNELLER"
fi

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
# Befund S3-B5: Die Hersteller-Einheit pisugar-poweroff.service läuft parallel zum Stoppen der Dienste und kappt den Strom vor dem
# Aushängen der SD-Karte (am Netzteil dauert es dafür 2 min). Sie wird deaktiviert (nicht maskiert); stattdessen ruft der Hook
# tobibox-pisugar-aus das Hersteller-Programm ganz am Ende des Herunterfahrens auf (systemd-shutdown, ohne Countdown).
if [ -x /usr/bin/pisugar-poweroff ]; then
    if systemctl is-enabled --quiet pisugar-poweroff.service 2>/dev/null; then
        systemctl disable pisugar-poweroff.service >/dev/null 2>&1 || warnung "pisugar-poweroff.service ließ sich nicht deaktivieren"
        info "pisugar-poweroff.service deaktiviert (der Hook schaltet den PiSugar am Ende des Herunterfahrens ab)"
    else
        info "pisugar-poweroff.service ist schon deaktiviert"
    fi
    install -d -o root -g root -m 0755 /usr/lib/systemd/system-shutdown
    install -m 0755 -o root -g root "$DEPLOY/system-shutdown/tobibox-pisugar-aus" /usr/lib/systemd/system-shutdown/tobibox-pisugar-aus
    info "Hook /usr/lib/systemd/system-shutdown/tobibox-pisugar-aus installiert"
else
    warnung "/usr/bin/pisugar-poweroff fehlt"
    TODO+=("pisugar-server mit dem Hersteller-Skript installieren (bringt /usr/bin/pisugar-poweroff mit), dann install.sh nochmal ausführen: Der Hook tobibox-pisugar-aus schaltet damit den PiSugar nach 'poweroff' ab; ohne ihn bleibt die Stromversorgung nach dem Herunterfahren an")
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
        if "$OPT/current/venv/bin/python" -c 'from mpd import MPDClient
c = MPDClient(); c.timeout = 5; c.connect("localhost", 6600); c.update(); c.disconnect()' 2>/dev/null; then
            info "MPD liest die Medien neu ein (update)"
            return 0
        fi
        sleep 1
    done
    warnung "MPD-Aktualisierung (update) ging nicht durch"
    TODO+=("MPD die Medien einlesen lassen: sudo -u tobibox $OPT/current/venv/bin/python -c 'from mpd import MPDClient; c = MPDClient(); c.connect(\"localhost\", 6600); c.update()'")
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
mpd_formate_pruefen() {
    # Die schlankere mpd.conf schaltet Decoder ab: Alle Endungen der Box (docs/data-model.md) müssen weiter bedient werden. MPD-Befehl "decoders".
    local i endungen="" e fehlt=""
    for i in 1 2 3 4 5 6 7 8 9 10; do
        endungen="$("$OPT/current/venv/bin/python" -c 'from mpd import MPDClient
c = MPDClient(); c.timeout = 5; c.connect("localhost", 6600)
s = set()
for d in c.decoders():
    v = d.get("suffix", [])
    s.update([v] if isinstance(v, str) else v)
c.disconnect()
print(" ".join(sorted(s)))' 2>/dev/null)" && [ -n "$endungen" ] && break
        sleep 1
    done
    if [ -z "$endungen" ]; then warnung "MPD-Endungen nicht geprüft (MPD antwortet nicht)"; return 0; fi
    for e in mp3 m4a m4b aac flac ogg opus wav; do
        case " $endungen " in *" $e "*) ;; *) fehlt="$fehlt $e" ;; esac
    done
    if [ -n "$fehlt" ]; then
        warnung "MPD bedient diese Endungen nicht:$fehlt (Decoder in /etc/mpd.conf zu streng abgeschaltet?)"
        TODO+=("MPD-Endungen fehlen:$fehlt. mpd.conf prüfen (decoder-Blöcke), MPD-Befehl decoders ansehen")
    else
        info "MPD bedient alle Endungen der Box: mp3 m4a m4b aac flac ogg opus wav"
    fi
}
if systemctl is-active --quiet mpd.service; then mpd_formate_pruefen; fi
# Die Box liest die Bibliothek beim Start (und nach einem Sync); der Neustart von tobiboxd unten holt die neuen Serien.
if [ "$TESTMEDIEN" -eq 1 ]; then mpd_aktualisieren; fi
if [ "$NEUSTART" -eq 1 ]; then
    info "tobiboxd wird erst nach dem Neustart gestartet"
else
    systemctl restart tobiboxd.service || warnung "tobiboxd.service ließ sich nicht starten (journalctl -u tobiboxd)"
fi

# ---------------------------------------------------------------------------------------------------------
# Die installierte System-Revision erst am Ende (ein abgebrochener Lauf behauptet sie nicht).
install -m 0644 -o root -g root "$DEPLOY/SYSTEM_REV" "$OPT/SYSTEM_REV"
printf '\n=========================================================\n'
printf 'Zusammenfassung\n'
printf '=========================================================\n'
printf '  Stand:          %s/releases/%s (Version %s), current zeigt darauf\n' "$OPT" "$STAND_NAME" "$STAND_VERSION"
printf '  Konfiguration:  %s/config/tobibox.toml\n' "$OPT"
printf '  Zustand/Medien: %s, %s/medien\n' "$STATE" "$STATE"
printf '  Ton:            %s, Karte %s\n' "$AUSGABE" "$KARTE"
printf '  WLAN:           NetworkManager gibt nie auf (autoconnect-retries 0)\n'
printf '  Startzeit:      messen: docs/betrieb/pi-installation.md, Abschnitt "Startzeit messen"\n'
printf '  Prüfen:         systemctl status tobiboxd mpd ; journalctl -u tobiboxd -f\n'
printf '  Aktualisieren:  Knopf in HA; Systemänderungen: cd <Repo> && git pull && sudo deploy/pi/install.sh\n'
if [ "${#TODO[@]}" -gt 0 ]; then
    printf '\nNoch zu tun:\n'
    n=1
    for t in "${TODO[@]}"; do printf '  %d. %s\n' "$n" "$t"; n=$((n + 1)); done
else
    printf '\nNichts mehr zu tun.\n'
fi
