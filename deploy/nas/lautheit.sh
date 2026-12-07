#!/usr/bin/env bash
# Lautheitsangleich (AP 3.9, D6): schreibt ReplayGain-Tags in neue Dateien unter $MEDIEN.
# Design: docs/egm/lautheit/design_draft.md. Anleitung: docs/betrieb/lautheit.md.
#
# Einstellungen (Umgebung):
#   MEDIEN         Wurzel, nur die Freigabe "medien/" (Voreinstellung /medien)
#   MIN_ALTER_MIN  Mindestalter einer Datei in Minuten (Voreinstellung 30)
#   MAX_DATEIEN    höchstens so viele Dateien je Lauf, 0 = alle (Voreinstellung 0)
#   PROBE          1 = nur messen, nichts schreiben (Trockenlauf)
#   RSGAIN         Programm (Voreinstellung rsgain)
#   LOCKDATEI      Sperrdatei gegen zwei gleichzeitige Läufe
set -u

MEDIEN="${MEDIEN:-/medien}"
MIN_ALTER_MIN="${MIN_ALTER_MIN:-30}"
MAX_DATEIEN="${MAX_DATEIEN:-0}"
PROBE="${PROBE:-0}"
RSGAIN="${RSGAIN:-rsgain}"
LOCKDATEI="${LOCKDATEI:-/tmp/lautheit.lock}"
ZIEL_LUFS="-18"
STAPEL=50

zeit() { date '+%F %T'; }

if command -v flock >/dev/null 2>&1; then
    exec 9>"$LOCKDATEI"
    flock -n 9 || { echo "$(zeit) Lauf uebersprungen: der vorige laeuft noch"; exit 0; }
fi

if [ ! -d "$MEDIEN" ]; then
    echo "$(zeit) FEHLER: $MEDIEN fehlt (Freigabe nicht eingebunden?)"
    exit 1
fi

if [ "$PROBE" = "1" ]; then
    SCHREIBEN="s"   # nur messen, nichts schreiben
else
    SCHREIBEN="i"   # ReplayGain-Tags schreiben
fi
START=$(date +%s)

# Dateien suchen. Nie anfassen (docs/egm/lautheit/fakten.md, a):
#   Namen mit . _ @ # $ am Anfang (.box, _upload, _papierkorb, Systemdateien, Punkt-Dateien),
#   den Ordner eingang, Dateien unter dem Mindestalter. Nur Endungen, die rsgain schreiben kann.
liste=()
while IFS= read -r -d '' datei; do
    liste+=("$datei")
done < <(
    find "$MEDIEN" -mindepth 1 \
        \( -name '.*' -o -name '.box' -o -name '_*' -o -iname 'eingang' -o -name '@*' -o -name '#*' -o -name '$*' \) -prune -o \
        -type f \( -iname '*.mp3' -o -iname '*.m4a' -o -iname '*.flac' -o -iname '*.ogg' -o -iname '*.opus' \) \
        -mmin "+$MIN_ALTER_MIN" -print0 | LC_ALL=C sort -z
)

if [ "$MAX_DATEIEN" -gt 0 ] 2>/dev/null && [ "${#liste[@]}" -gt "$MAX_DATEIEN" ]; then
    liste=("${liste[@]:0:$MAX_DATEIEN}")
fi

echo "$(zeit) Lauf Start: Kandidaten=${#liste[@]} Mindestalter=${MIN_ALTER_MIN}min Deckel=$MAX_DATEIEN Probe=$PROBE Ziel=${ZIEL_LUFS}LUFS"
if [ "${#liste[@]}" -eq 0 ]; then
    echo "$(zeit) Lauf Ende: nichts zu tun (0s)"
    exit 0
fi

# Track-Modus (kein -a), -S: Dateien mit REPLAYGAIN_TRACK_GAIN auslassen, Ziel -18 LUFS,
# Clip-Schutz nur bei positivem Gain wie im Easy-Modus, ID3v2-Version behalten.
printf '%s\0' "${liste[@]}" | xargs -0 -n "$STAPEL" \
    "$RSGAIN" custom -q -S -s "$SCHREIBEN" -l "$ZIEL_LUFS" -c p -I keep -O
RC=$?

DAUER=$(( $(date +%s) - START ))
if [ "$RC" -eq 0 ]; then
    echo "$(zeit) Lauf Ende: OK (${DAUER}s)"
else
    echo "$(zeit) Lauf Ende: FEHLER Code=$RC (${DAUER}s)"
fi
exit "$RC"
