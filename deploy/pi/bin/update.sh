#!/usr/bin/env bash
# Tobi Box: Update (Design docs/designs/box-update.md, 5.3). Läuft als root, gestartet von tobibox-update.service (oneshot).
# Liegt nach dem vollen install.sh unter /opt/tobibox/bin/ (Systemteil: ändert sich nur per Hand, dann SYSTEM_REV erhöhen).
#
# Ablauf (Vorwärts-Frist 9 min; sie überwacht der Wächter, update-waechter):
#   1. Sperre, Anfrage lesen (streng, ohne Symlink), Bedingungen wiederholen, update.json "laeuft"
#   2. Wächter starten
#   3. Aufräumen: in releases/ alles löschen außer current
#   4. Flacher Klon der Marke box-vX.Y.Z, Commit und SYSTEM_REV prüfen, Stand bauen (venv am Endpfad, Marke UNFERTIG)
#   5. Umlegen: tobiboxd stoppen, update.json "testing", current atomar neu, tobiboxd starten. Ab hier entscheidet der Wächter.
#
# Zweite Betriebsart (für den vollen install.sh, Umstieg Design 7):
#   update.sh --stand-bauen QUELLE NAME VERSION COMMIT ABSTAND GEAENDERT
#   baut releases/NAME aus QUELLE/box (ohne Sperre, ohne Zustand, ohne Wächter).
#
# Für Tests lassen sich die Pfade umlenken (TOBIBOX_OPT, TOBIBOX_UPD, TOBIBOX_ANF), dazu TOBIBOX_REPO_URL, TOBIBOX_VENV_KOMMANDO,
# TOBIBOX_FREI_KB und TOBIBOX_LADER_TEST (siehe update-waechter). In der Einheit ist davon nichts gesetzt.
set -euo pipefail
umask 022
export LC_ALL=C
export GIT_TERMINAL_PROMPT=0

BIN="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
W="$BIN/update-waechter"
OPT="${TOBIBOX_OPT:-/opt/tobibox}"
UPD="${TOBIBOX_UPD:-/var/lib/tobibox-update}"
ANF="${TOBIBOX_ANF:-/var/lib/tobibox/update}"
export TOBIBOX_OPT="$OPT" TOBIBOX_UPD="$UPD" TOBIBOX_ANF="$ANF"
REPO_URL="${TOBIBOX_REPO_URL:-https://github.com/Adrafu/Tobi_box.git}"
VENV_KOMMANDO="${TOBIBOX_VENV_KOMMANDO:-python3 -m venv}"
# Platzbedarf eines Standes in MB (Klon, pip, venv, Töne). VORLÄUFIG: wird mit Messung F-U1 an Box 1 festgelegt (Design 9).
STAND_BEDARF_MB="${TOBIBOX_STAND_BEDARF_MB:-300}"
PLATZ_RESERVE_MB=100
BAU="$OPT/bau"
PROTOKOLL="$UPD/protokoll"

MODUS=update
ZIEL_V=""
ZIEL_C=""
IN_LAEUFT=0        # 1: "laeuft" steht in update.json und nichts ist umgelegt
IN_TESTING=0       # 1: "testing" ist geschrieben, aber tobiboxd noch nicht wieder gestartet
GESTOPPT=0         # 1: wir haben tobiboxd gestoppt

log() {
    local zeile
    zeile="$(date -u +%Y-%m-%dT%H:%M:%SZ) update.sh: $*"
    printf '%s\n' "$zeile"
    if [ "$MODUS" = update ] && [ -d "$UPD" ]; then printf '%s\n' "$zeile" >>"$PROTOKOLL" 2>/dev/null || true; fi
}

# Fehler beim Bauen: im Update "failed" schreiben (merkt die Version), beim Umstieg nur melden.
scheitern() {   # $1 Code, $2 Text
    log "FEHLER ($1): $2"
    if [ "$MODUS" = update ]; then
        "$W" --zustand-failed --code "$1" --text "$2" --ziel "$ZIEL_V" --commit "$ZIEL_C" --merken --nur-wenn laeuft || true
        if [ -n "$ZIEL_V" ]; then rm -rf "$OPT/releases/$ZIEL_V"; fi
        IN_LAEUFT=0
    fi
    exit 1
}

beim_ende() {
    local rc=$?
    trap - EXIT
    if [ "$MODUS" = update ]; then
        if [ "$IN_LAEUFT" = 1 ]; then
            # Abbruch (Fehler, TERM): nichts ist umgelegt, der alte Stand läuft. Ehrlich melden, aufräumen.
            "$W" --zustand-failed --code bau_fehlgeschlagen --text "Das Update brach ab." --ziel "$ZIEL_V" --commit "$ZIEL_C" \
                --merken --nur-wenn laeuft || true
            if [ -n "$ZIEL_V" ]; then rm -rf "$OPT/releases/$ZIEL_V"; fi
        fi
        if [ "$IN_LAEUFT" = 1 ] || [ "$IN_TESTING" = 1 ]; then
            # tobiboxd darf nicht gestoppt liegen bleiben; ab "testing" entscheidet der Wächter über den Rest.
            if [ "$GESTOPPT" = 1 ]; then
                systemctl reset-failed tobiboxd.service || true
                systemctl start --no-block tobiboxd.service || true
            fi
        fi
    fi
    rm -rf "$BAU"
    exit "$rc"
}

# ---------------------------------------------------------------------------------------------------------------------
# Stand bauen (gemeinsam für Update und Umstieg)
# ---------------------------------------------------------------------------------------------------------------------

stand_bauen() {   # $1 Quelle des Ordners box/ (Pfad), $2 Name, $3 Version, $4 Commit, $5 Abstand, $6 geaendert (true|false)
    local boxdir="$1" name="$2" version="$3" commit="$4" abstand="$5" geaendert="$6"
    local ziel="$OPT/releases/$name" pip_log="$BAU/pip.log"
    mkdir -p "$BAU"
    export TMPDIR="$BAU"
    rm -rf "$ziel"
    mkdir -p "$ziel"
    : >"$ziel/UNFERTIG"
    log "baue Stand $name (Version $version)"
    # shellcheck disable=SC2086  # Befehl mit Argumenten, absichtlich getrennt
    if ! $VENV_KOMMANDO "$ziel/venv" >>"$pip_log" 2>&1; then
        scheitern bau_fehlgeschlagen "Die Python-Umgebung ließ sich nicht anlegen."
    fi
    # Zuerst mit dem Extra "pi" (spidev für den LED-Ring, box/pyproject.toml). Geht das nicht (kein Wheel, kein Compiler), ohne das Extra:
    # Der Ring bleibt dann dunkel, das ist nur eine Warnung. Der zweite Lauf entscheidet über Erfolg und "kein Netz zu PyPI".
    if ! "$ziel/venv/bin/pip" install --quiet --no-cache-dir --disable-pip-version-check "$boxdir[pi]" >>"$pip_log" 2>&1; then
        log "WARNUNG: Extra pi (spidev) ließ sich nicht installieren; baue ohne (LED-Ring bleibt aus; python3-dev und gcc fehlen?)"
        if ! "$ziel/venv/bin/pip" install --quiet --no-cache-dir --disable-pip-version-check "$boxdir" >>"$pip_log" 2>&1; then
            cat "$pip_log" >>"$PROTOKOLL" 2>/dev/null || true
            if grep -qiE 'could not find a version|no matching distribution|connection|network|resolution|temporary failure|timed out|max retries|name or service' "$pip_log"; then
                scheitern kein_netz_pypi "Kein Netz zu PyPI."
            fi
            scheitern bau_fehlgeschlagen "Die Python-Pakete ließen sich nicht bauen."
        fi
    fi
    if [ ! -d "$boxdir/sounds" ]; then
        scheitern bau_fehlgeschlagen "Die Töne fehlen im Stand (box/sounds)."
    fi
    cp -R "$boxdir/sounds" "$ziel/sounds"
    printf '{"version": "%s", "commit": "%s", "abstand": %d, "geaendert": %s}\n' "$version" "$commit" "$abstand" "$geaendert" >"$ziel/VERSION"
    if ! "$ziel/venv/bin/python" -I -c "import tobibox" >>"$pip_log" 2>&1; then
        cat "$pip_log" >>"$PROTOKOLL" 2>/dev/null || true
        scheitern bau_fehlgeschlagen "Der neue Stand lässt sich nicht laden (import tobibox)."
    fi
    sync
    rm -f "$ziel/UNFERTIG"
    sync
    log "Stand $name ist gebaut"
}

if [ "${1:-}" = "--stand-bauen" ]; then
    MODUS=umstieg
    [ $# -eq 7 ] || { echo "Aufruf: update.sh --stand-bauen QUELLE NAME VERSION COMMIT ABSTAND GEAENDERT" >&2; exit 2; }
    trap beim_ende EXIT
    trap 'exit 143' TERM INT
    rm -rf "$BAU"
    mkdir -p "$BAU"
    case "$3" in *[!0-9A-Za-z._+-]*|""|.*) echo "ungültiger Name: $3" >&2; exit 2 ;; esac
    [[ "$4" =~ ^[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}$ ]] || { echo "ungültige Version: $4" >&2; exit 2; }
    [[ "$5" =~ ^[0-9a-f]{40}$ ]] || { echo "ungültiger Commit: $5" >&2; exit 2; }
    [[ "$6" =~ ^[0-9]{1,9}$ ]] || { echo "ungültiger Abstand: $6" >&2; exit 2; }
    case "$7" in true|false) ;; *) echo "geaendert muss true oder false sein" >&2; exit 2 ;; esac
    # Kopie von box/ in den Bauordner: pip schreibt sonst build/ und egg-info in den Klon des Menschen.
    mkdir -p "$BAU/box"
    rsync -a --delete \
        --exclude '__pycache__/' --exclude '*.pyc' --exclude '*.egg-info/' --exclude 'build/' \
        --exclude 'tests/' --exclude 'var/' --exclude 'config/' --exclude 'medien-beispiel/' --exclude 'medien-sprache/' \
        "$2/box/" "$BAU/box/"
    stand_bauen "$BAU/box" "$3" "$4" "$5" "$6" "$7"
    exit 0
fi

# ---------------------------------------------------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------------------------------------------------

# Sperre (flock) nimmt der Wächter-Baustein und führt dann dieses Skript noch einmal aus (die Sperre bleibt bis zum Ende).
if [ -z "${TOBIBOX_SPERRE_GEHALTEN:-}" ]; then
    mkdir -p "$UPD"
    exec "$W" --mit-sperre --warte 5 -- "${BASH_SOURCE[0]}" "$@"
fi

trap beim_ende EXIT
trap 'exit 143' TERM INT
if [ -f "$PROTOKOLL" ] && [ "$(wc -c <"$PROTOKOLL")" -gt 262144 ]; then
    tail -n 1000 "$PROTOKOLL" >"$PROTOKOLL.neu" && mv "$PROTOKOLL.neu" "$PROTOKOLL"
fi
log "Start"

# --- 1. Anfrage und Bedingungen ------------------------------------------------------------------------------------------
zustand="$("$W" --lies zustand)"
case "$zustand" in
    ok|failed) ;;
    *) log "Zustand $zustand: kein neues Update (Anfrage verworfen)"; rm -f -- "$ANF/anfrage.json"; exit 0 ;;
esac
if ! anfrage="$("$W" --anfrage-lesen "$ANF/anfrage.json")"; then
    log "Anfrage verworfen: $anfrage"
    rm -f -- "$ANF/anfrage.json"
    exit 0
fi
rm -f -- "$ANF/anfrage.json"
while IFS='=' read -r k v; do
    case "$k" in
        version) ZIEL_V="$v" ;;
        commit) ZIEL_C="$v" ;;
    esac
done <<EOF
$anfrage
EOF
log "Anfrage: Version $ZIEL_V, Commit $ZIEL_C"

ablehnen() {   # $1 Code ("-" = keiner), $2 Text; nichts umgelegt, die Version wird nicht als fehlgeschlagen gemerkt
    log "abgelehnt: $2"
    "$W" --zustand-failed --code "$1" --text "$2" --ziel "$ZIEL_V" --commit "$ZIEL_C"
    exit 0
}

if ! "$W" --lader-pruefen; then ablehnen - "Die Box hängt nicht am Lader."; fi
if [ -n "${TOBIBOX_FREI_KB:-}" ]; then
    frei_kb="$TOBIBOX_FREI_KB"
else
    mkdir -p "$OPT"
    frei_kb="$(df -Pk "$OPT" | awk 'NR == 2 {print $4}')"
fi
case "$frei_kb" in ""|*[!0-9]*) frei_kb=0 ;; esac
if [ "$frei_kb" -lt $(( (STAND_BEDARF_MB + PLATZ_RESERVE_MB) * 1024 )) ]; then ablehnen kein_platz "Zu wenig Platz."; fi
laufend="$("$W" --stand-version "$OPT/current" 2>/dev/null | sed -n 's/^version=//p' || true)"
if [ -z "$laufend" ]; then laufend=0.0.0; fi
if ! "$W" --version-vergleich "$ZIEL_V" "$laufend"; then ablehnen - "Diese Version ist nicht neuer als die laufende."; fi
fehlgeschlagen="$("$W" --lies fehlgeschlagen)"
case " $fehlgeschlagen " in
    *" $ZIEL_V "*) ablehnen - "Diese Version ist schon einmal fehlgeschlagen." ;;
esac
VORHER="$("$W" --link-lesen "$OPT/current" || true)"
if [ -z "$VORHER" ]; then ablehnen bau_fehlgeschlagen "Es gibt keinen laufenden Stand (current fehlt)."; fi

"$W" --zustand-laeuft --ziel "$ZIEL_V" --commit "$ZIEL_C"
IN_LAEUFT=1

# --- 2. Wächter ------------------------------------------------------------------------------------------------------------
systemctl start --no-block tobibox-update-waechter.service || log "WARNUNG: Wächter ließ sich nicht starten"

# --- 3. Aufräumen -----------------------------------------------------------------------------------------------------------
"$W" --aufraeumen-staende

# --- 4. Bauen -----------------------------------------------------------------------------------------------------------------
mkdir -p "$OPT/releases/$ZIEL_V" "$BAU"
: >"$OPT/releases/$ZIEL_V/UNFERTIG"
export TMPDIR="$BAU"
rc=0
git ls-remote --exit-code --tags "$REPO_URL" "refs/tags/box-v$ZIEL_V" >"$BAU/ls-remote.log" 2>&1 || rc=$?
case "$rc" in
    0) ;;
    2) scheitern bau_fehlgeschlagen "Die Marke box-v$ZIEL_V gibt es nicht." ;;
    *) scheitern bau_fehlgeschlagen "Kein Netz zu GitHub." ;;
esac
if ! git -c advice.detachedHead=false clone --quiet --depth 1 --branch "box-v$ZIEL_V" "$REPO_URL" "$BAU/src" >>"$BAU/ls-remote.log" 2>&1; then
    scheitern bau_fehlgeschlagen "Der Klon der Marke box-v$ZIEL_V ist fehlgeschlagen."
fi
kopf="$(git -C "$BAU/src" rev-parse 'HEAD^{commit}')"
if [ "$kopf" != "$ZIEL_C" ]; then
    scheitern commit_abweichend "Die Marke zeigt auf einen anderen Commit als erwartet."
fi
ziel_rev="$(tr -d '[:space:]' <"$BAU/src/deploy/pi/SYSTEM_REV" 2>/dev/null || true)"
ist_rev="$(tr -d '[:space:]' <"$OPT/SYSTEM_REV" 2>/dev/null || true)"
if [ -z "$ziel_rev" ] || [ "$ziel_rev" != "$ist_rev" ]; then
    scheitern system_rev "Dieser Stand braucht einmal Handarbeit am Pi."
fi
stand_bauen "$BAU/src/box" "$ZIEL_V" "$ZIEL_V" "$ZIEL_C" 0 false
rm -rf "$BAU"

# --- 5. Umlegen ----------------------------------------------------------------------------------------------------------------
log "lege um: $VORHER -> $ZIEL_V"
GESTOPPT=1
systemctl stop tobiboxd.service || true
systemctl reset-failed tobiboxd.service || true
"$W" --zustand-testing --ziel "$ZIEL_V" --commit "$ZIEL_C" --vorher "$VORHER"
IN_LAEUFT=0
IN_TESTING=1
sync
"$W" --link-setzen "$OPT/current" "releases/$ZIEL_V"
systemctl reset-failed tobiboxd.service || true
systemctl start --no-block tobiboxd.service
IN_TESTING=0
log "umgelegt, der Wächter prüft"
exit 0
