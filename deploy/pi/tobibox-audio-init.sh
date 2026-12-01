#!/bin/sh
# Ton-Regler der Tobi Box vorbereiten (AP P.1). Aufruf: tobibox-audio-init.sh [init|startvolume]
#   init          (Vorgabe) beide softvol-Geräte einmal still öffnen, damit die Regler da sind; "Tobi Ton" auf 100 %,
#                 "Tobi Hoerspiel" auf die Startlautstärke
#   startvolume   nur "Tobi Hoerspiel" auf die Startlautstärke (von MPD per ExecStartPost vor dem ersten Abspielen)
# Umgebung (aus /opt/tobibox/config/audio.env, von install.sh geschrieben): TOBIBOX_KARTE (Kartenname), TOBIBOX_START_PROZENT.
# Hinweis: Die Prozentzahl von amixer und die von MPD sind nicht dieselbe Kurve; der Dienst setzt die genaue Lautstärke gleich danach.
# Dieses Skript ist nur ein Sicherheitsnetz (nie laut beginnen). Es endet immer mit 0: ein Fehler hier darf den Start nicht aufhalten.
KARTE="${TOBIBOX_KARTE:-Headphones}"
START="${TOBIBOX_START_PROZENT:-20}"
MODUS="${1:-init}"

# Auf die Karte warten (höchstens 5 s).
i=0
while [ "$i" -lt 50 ]; do
    grep -q "\[$KARTE *\]" /proc/asound/cards 2>/dev/null && break
    i=$((i + 1))
    sleep 0.1
done

if [ "$MODUS" = "init" ]; then
    for geraet in tobi_ton tobi_hoerspiel; do
        head -c 8192 /dev/zero | aplay -q -D "$geraet" -t raw -f S16_LE -r 44100 -c 2 - 2>/dev/null || echo "tobibox-audio-init: $geraet liess sich nicht oeffnen" >&2
    done
    amixer -q -c "$KARTE" sset 'Tobi Ton' 100% 2>/dev/null || echo "tobibox-audio-init: Regler Tobi Ton fehlt" >&2
fi
amixer -q -c "$KARTE" sset 'Tobi Hoerspiel' "${START}%" 2>/dev/null || echo "tobibox-audio-init: Regler Tobi Hoerspiel fehlt" >&2
exit 0
