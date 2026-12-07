#!/usr/bin/env bash
# PID 1 im Lautheits-Container: ruft alle INTERVALL_S Sekunden lautheit.sh auf (Voreinstellung 900 = 15 min).
# Ein Stopp (docker stop, "Neu erstellen") gibt SIGTERM an den laufenden Lauf weiter und wartet,
# bis dessen Stapel fertig ist (stop_grace_period in compose.yaml). Der Lauf selbst laeuft ohne root (PUID/PGID).
set -u
INTERVALL_S="${INTERVALL_S:-900}"
PUID="${PUID:-}"
PGID="${PGID:-}"
for w in "$INTERVALL_S" "$PUID" "$PGID"; do
    case "$w" in ''|*[!0-9]*) echo "FEHLER: INTERVALL_S, PUID und PGID muessen Zahlen sein"; exit 2;; esac
done
if [ "$PUID" -eq 0 ] || [ "$PGID" -eq 0 ]; then echo "FEHLER: PUID und PGID duerfen nicht 0 (root) sein"; exit 2; fi

export HOME=/tmp
STATE_DIR="${STATE_DIR:-/state}"
mkdir -p "$STATE_DIR" && chown "$PUID:$PGID" "$STATE_DIR"   # Zustand liegt im Docker-Volume, nicht auf der Freigabe
KIND=""
ENDE=0
trap 'ENDE=1; [ -n "$KIND" ] && kill -TERM "$KIND" 2>/dev/null' TERM INT

echo "$(date '+%F %T') Lautheits-Container gestartet (alle ${INTERVALL_S}s, PROBE=${PROBE:-1}, MAX_DATEIEN=${MAX_DATEIEN:-5}, MAX_BYTES=${MAX_BYTES:-2147483648})"
while [ "$ENDE" -eq 0 ]; do
    setpriv --reuid="$PUID" --regid="$PGID" --clear-groups /usr/local/bin/lautheit.sh &
    KIND=$!
    while kill -0 "$KIND" 2>/dev/null; do wait "$KIND"; done
    KIND=""
    [ "$ENDE" -eq 1 ] && break
    sleep "$INTERVALL_S" &
    wait $!
done
echo "$(date '+%F %T') Lautheits-Container beendet"
