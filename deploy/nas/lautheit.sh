#!/usr/bin/env bash
# Lautheitsangleich (AP 3.9, D6): schreibt ReplayGain-Tags in neue Dateien unter $MEDIEN.
# Design: docs/egm/lautheit/design_draft.md. Anleitung: docs/betrieb/lautheit.md.
#
# Einstellungen (Umgebung). Ungueltige Zahlen: Abbruch ohne zu schreiben (Code 2).
#   MEDIEN         Wurzel, nur die Freigabe "medien/" (Voreinstellung /medien)
#   PROBE          1 = nur messen, nichts schreiben (Voreinstellung 1), 0 = schreiben
#   MIN_ALTER_MIN  Mindestalter in Minuten, fuer Aenderungszeit UND ctime (Voreinstellung 30)
#   MAX_DATEIEN    hoechstens so viele Dateien je Lauf, 0 = alle (Voreinstellung 5)
#   MAX_BYTES      hoechstens so viele Bytes je Lauf, 0 = alle (Voreinstellung 2 GiB); mindestens eine Datei
#   RSGAIN         Programm (Voreinstellung rsgain)
#   LOCKDATEI      Sperrdatei gegen zwei gleichzeitige Laeufe
#   STATE_DIR      Zustandsordner im Container (Voreinstellung /state, ein Docker-Volume, NICHT auf der Freigabe)
# Beide Deckel zaehlen nach dem Zustands-Filter (nur Dateien, die unser Lauf noch nicht getaggt hat).
# Fremde Tags (B-005): Eine Datei zaehlt erst als getaggt, wenn UNSER Lauf sie geschrieben hat (Zustandsdatei = Merker).
# Auch Dateien mit Tags aus einem fremden Programm werden neu gemessen und neu geschrieben (kein -S).
set -u

MEDIEN="${MEDIEN:-/medien}"
PROBE="${PROBE-1}"
MIN_ALTER_MIN="${MIN_ALTER_MIN-30}"
MAX_DATEIEN="${MAX_DATEIEN-5}"
MAX_BYTES="${MAX_BYTES-2147483648}"
RSGAIN="${RSGAIN:-rsgain}"
LOCKDATEI="${LOCKDATEI:-/tmp/lautheit.lock}"
STATE_DIR="${STATE_DIR:-/state}"
MAX_FEHLER=3   # nach so vielen Fehlversuchen wird eine Datei uebersprungen, bis sich Groesse oder Zeit aendern
ZIEL_LUFS="-18"
STAPEL=5

zeit() { date '+%F %T'; }
zahl() { case "$2" in ''|*[!0-9]*) echo "$(zeit) FEHLER: $1 ist keine Zahl: '$2'. Es wird nichts geschrieben."; exit 2;; esac; }
zahl MIN_ALTER_MIN "$MIN_ALTER_MIN"
zahl MAX_DATEIEN "$MAX_DATEIEN"
zahl MAX_BYTES "$MAX_BYTES"
case "$PROBE" in 0|1) ;; *) echo "$(zeit) FEHLER: PROBE muss 0 oder 1 sein: '$PROBE'. Es wird nichts geschrieben."; exit 2;; esac

# SIGTERM/SIGINT: den laufenden Stapel zu Ende schreiben lassen, keinen neuen beginnen.
STOPP=0
trap 'STOPP=1; echo "$(zeit) Stopp angefordert: der laufende Stapel wird beendet, kein neuer begonnen"' TERM INT

if command -v flock >/dev/null 2>&1; then
    exec 9>"$LOCKDATEI"
    flock -n 9 || { echo "$(zeit) Lauf uebersprungen: der vorige laeuft noch"; exit 0; }
fi

if [ ! -d "$MEDIEN" ]; then
    echo "$(zeit) FEHLER: $MEDIEN fehlt (Freigabe nicht eingebunden?)"
    exit 1
fi

if [ "$PROBE" = "1" ]; then SCHREIBEN="s"; else SCHREIBEN="i"; fi   # s = nur messen, i = schreiben

# Niedrige Prioritaet, wenn die Programme da sind (ionice kann im Container wirkungslos sein).
NIEDRIG=()
command -v nice >/dev/null 2>&1 && NIEDRIG+=(nice -n 19)
command -v ionice >/dev/null 2>&1 && NIEDRIG+=(ionice -c3)

START=$(date +%s)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# Dateigroesse in Byte (GNU stat, sonst BSD stat)
groesse() { stat -c %s "$1" 2>/dev/null || stat -f %z "$1" 2>/dev/null || echo 0; }

# Hat die Datei schon einen ReplayGain-Tag? Gesucht wird ohne Gross-/Kleinschreibung am Anfang (ID3v2,
# Vorbis-Kommentar, m4a-Atom) und in den letzten 256 KiB (m4a mit Atomen am Ende, ID3v1/APE).
# Nullbytes fallen vor dem grep weg: So wird auch ein UTF-16-Rahmen (ID3v2.3/2.4) gefunden.
# Anfang = mindestens 1 MiB; beginnt die Datei mit "ID3", der ganze ID3v2-Tag (Groesse aus den Bytes 6-9,
# je 7 Bit, plus 10 Byte Kopf, plus 10 bei Footer-Flag), hoechstens 16 MiB (ein grosses Cover schiebt den Text weit nach hinten).
hat_tag() {
    local datei="$1" n=1048576 b t
    if [ "$(head -c 3 "$datei" 2>/dev/null)" = "ID3" ]; then
        read -ra b < <(head -c 10 "$datei" 2>/dev/null | od -An -tu1)
        if [ "${#b[@]}" -eq 10 ]; then
            t=$(( ((b[6] & 127) << 21) + ((b[7] & 127) << 14) + ((b[8] & 127) << 7) + (b[9] & 127) + 10 ))
            [ $(( b[5] & 16 )) -ne 0 ] && t=$((t + 10))
            [ "$t" -gt 16777216 ] && t=16777216
            [ "$t" -gt "$n" ] && n=$t
        fi
    fi
    head -c "$n" "$datei" 2>/dev/null | LC_ALL=C tr -d '\000' | LC_ALL=C grep -qai 'replaygain_track_gain' && return 0
    tail -c 262144 "$datei" 2>/dev/null | LC_ALL=C tr -d '\000' | LC_ALL=C grep -qai 'replaygain_track_gain' && return 0
    return 1
}

# 1. Dateien suchen. Nie anfassen (docs/egm/lautheit/fakten.md, a):
#    Ordner mit . _ @ # $ am Anfang (.box, _upload, _papierkorb, @eaDir, #recycle, $RECYCLE.BIN), Ordner eingang,
#    Punkt-Dateien (.DS_Store, ._*), Dateien juenger als MIN_ALTER_MIN (Aenderungszeit und ctime).
#    Normale Dateien, deren Name mit _ # @ $ beginnt, zaehlen mit.
FEHLERSUCHE=0
find "$MEDIEN" -mindepth 1 \
    \( -type d \( -name '.*' -o -name '_*' -o -name '@*' -o -name '#*' -o -name '$*' -o -iname 'eingang' \) -prune \) -o \
    \( -type f ! -name '.*' \( -iname '*.mp3' -o -iname '*.m4a' -o -iname '*.flac' -o -iname '*.ogg' -o -iname '*.opus' \) \
       -mmin "+$MIN_ALTER_MIN" -cmin "+$MIN_ALTER_MIN" -print0 \) \
    2>"$TMP/find.err" | LC_ALL=C sort -z >"$TMP/alle.liste"
FRC=("${PIPESTATUS[@]}")
if [ "${FRC[0]}" -ne 0 ] || [ -s "$TMP/find.err" ]; then
    FEHLERSUCHE=1
    echo "$(zeit) FEHLER bei der Suche (find Code=${FRC[0]}):"
    head -n 5 "$TMP/find.err" | sed 's/^/    /'
fi

# 2. Zustandsdatei: eine Zeile je Datei, durch Tab getrennt: Pfad, Groesse, Aenderungszeit, Ergebnis
#    (getaggt | fehler:<n>). Schluessel ist Pfad+Groesse+Zeit; eine von HA ersetzte Datei wird so neu geprueft.
STATEFILE="$STATE_DIR/lautheit.state"
if mkdir -p "$STATE_DIR" 2>/dev/null && [ -w "$STATE_DIR" ]; then
    [ -f "$STATEFILE" ] || : >"$STATEFILE"
    STATE_OK=1
else
    STATE_OK=0
    STATEFILE="$TMP/leer.state"; : >"$STATEFILE"
    echo "$(zeit) WARNUNG: $STATE_DIR nicht beschreibbar, kein Zustand (jeder Lauf liest alle Dateien)"
fi
: >"$TMP/upd"

# Groesse und Aenderungszeit (GNU stat, sonst BSD stat)
meta() { stat -c '%s %Y' "$1" 2>/dev/null || stat -f '%z %m' "$1" 2>/dev/null; }

# Zustand speichern: Aenderungen aus $TMP/upd ersetzen alte Zeilen; atomar (tmp + mv). Mit Argument "bereinigen"
# fallen Zeilen weg, deren Datei es nicht mehr gibt. Ohne Zustandsordner passiert nichts.
speichere() {
    [ "$STATE_OK" -eq 1 ] || return 0
    awk -F'\t' -v upd="$TMP/upd" 'BEGIN { while ((getline z < upd) > 0) { split(z, f, "\t"); u[f[1]] = z } }
        !($1 in u) { print } END { for (p in u) print u[p] }' "$STATEFILE" >"$STATE_DIR/lautheit.state.tmp" || return 1
    if [ "${1:-}" = "bereinigen" ]; then
        : >"$STATE_DIR/lautheit.state.tmp2"
        while IFS=$'\t' read -r p g m r; do
            [ -e "$p" ] && printf '%s\t%s\t%s\t%s\n' "$p" "$g" "$m" "$r" >>"$STATE_DIR/lautheit.state.tmp2"
        done <"$STATE_DIR/lautheit.state.tmp"
        mv "$STATE_DIR/lautheit.state.tmp2" "$STATE_DIR/lautheit.state.tmp"
    fi
    mv "$STATE_DIR/lautheit.state.tmp" "$STATEFILE"
    : >"$TMP/upd"
}

# 3. Pro Kandidat Groesse und Zeit holen und gegen den Zustand halten:
#    G = unveraendert und getaggt (nichts lesen), X = nach MAX_FEHLER Fehlern (nur Tag-Test, Schritt 4a), P = Tag-Test noetig.
ZSONDER=0
: >"$TMP/meta.liste"
while IFS= read -r -d '' datei; do
    case "$datei" in *$'\t'*|*$'\n'*) ZSONDER=$((ZSONDER + 1)); continue;; esac   # Tab/Zeilenumbruch im Namen: passt nicht in den Zustand
    mt=$(meta "$datei") || continue
    set -- $mt
    printf '%s\t%s\t%s\n' "$datei" "$1" "$2" >>"$TMP/meta.liste"
done <"$TMP/alle.liste"

awk -F'\t' -v maxf="$MAX_FEHLER" -v st="$STATEFILE" '
    BEGIN { while ((getline z < st) > 0) { split(z, f, "\t"); s[f[1]] = f[2]; m[f[1]] = f[3]; r[f[1]] = f[4] } }
    { p = $1; k = "P"; n = 0
      if ((p in r) && s[p] == $2 && m[p] == $3) {
          if (r[p] == "getaggt") k = "G"
          else { n = substr(r[p], 8) + 0; if (n >= maxf) k = "X" }
      }
      print k "\t" p "\t" $2 "\t" $3 "\t" n }' "$TMP/meta.liste" >"$TMP/klass"

KANDIDATEN=$(wc -l <"$TMP/klass" | tr -d ' ')
ZG=$(grep -c '^G' "$TMP/klass")
grep '^P' "$TMP/klass" >"$TMP/klassP"

# 4a. Dateien nach MAX_FEHLER Fehlern: nur der billige Tag-Test (nie an rsgain). Tag da = getaggt (heilt Fehlalarme),
#     sonst bleiben sie uebersprungen. Der Zaehler Tagtest zaehlt nur die Dateien ohne Zustandseintrag.
ZX=0
ZXH=0
: >"$TMP/xrest"
while IFS=$'\t' read -r k datei g m n; do
    if hat_tag "$datei"; then
        printf '%s\t%s\t%s\tgetaggt\n' "$datei" "$g" "$m" >>"$TMP/upd"
        ZXH=$((ZXH + 1))
    else
        ZX=$((ZX + 1))
        printf '%s\n' "$datei" >>"$TMP/xrest"
    fi
done < <(grep '^X' "$TMP/klass")

# 4b. Alle Dateien ohne Merker (auch mit fremdem Tag), dann die Deckel (Anzahl und Bytes). Alles in fester Reihenfolge.
TAGTEST=0
liste=()
lg=()
lm=()
lnn=()
summe=0
while IFS=$'\t' read -r k datei g m n; do
    TAGTEST=$((TAGTEST + 1))
    if [ "${#liste[@]}" -gt 0 ]; then
        [ "$MAX_DATEIEN" -gt 0 ] && [ "${#liste[@]}" -ge "$MAX_DATEIEN" ] && break
        [ "$MAX_BYTES" -gt 0 ] && [ $((summe + g)) -gt "$MAX_BYTES" ] && break
    fi
    liste+=("$datei")
    lg+=("$g")
    lm+=("$m")
    lnn+=("$n")
    summe=$((summe + g))
done <"$TMP/klassP"
speichere

echo "$(zeit) Lauf Start: Kandidaten=$KANDIDATEN Tagtest=$TAGTEST gewaehlt=${#liste[@]} Bytes=$summe Deckel=$MAX_DATEIEN MaxBytes=$MAX_BYTES Mindestalter=${MIN_ALTER_MIN}min Probe=$PROBE Ziel=${ZIEL_LUFS}LUFS"
echo "$(zeit) Zustand: getaggt(Merker)=$ZG fehler>=${MAX_FEHLER}(uebersprungen)=$ZX geheilt=$ZXH Namen-mit-Tab=$ZSONDER"
if [ "$ZX" -gt 0 ]; then
    head -n 5 "$TMP/xrest" | sed 's/^/    uebersprungen nach Fehlern: /'
fi
RC=0
[ "$FEHLERSUCHE" -eq 1 ] && RC=1

# 5. In kleinen Staepeln. Ein Stopp-Signal wirkt erst nach dem laufenden Stapel.
#    Nach jedem Stapel (nur bei PROBE=0) wird jede Datei neu geprueft und der Zustand gespeichert:
#    Tag da = getaggt, sonst Fehlzaehler + 1. Bei PROBE=1 wird nichts als getaggt eingetragen.
i=0
GESTOPPT=0
while [ "$i" -lt "${#liste[@]}" ]; do
    if [ "$STOPP" -eq 1 ]; then GESTOPPT=1; break; fi
    stapel=("${liste[@]:$i:$STAPEL}")
    # Track-Modus (kein -a), kein -S (fremde Tags werden ueberschrieben; die Schleife stoppt ueber den Merker),
    # Ziel -18 LUFS, Clip-Schutz nur bei positivem Gain wie im Easy-Modus, ID3v2-Version behalten.
    ${NIEDRIG[@]+"${NIEDRIG[@]}"} "$RSGAIN" custom -q -s "$SCHREIBEN" -l "$ZIEL_LUFS" -c p -I keep -O "${stapel[@]}"
    src=$?
    [ "$src" -ne 0 ] && RC=1
    if [ "$PROBE" = "0" ]; then
        j=0
        for datei in "${stapel[@]}"; do
            mt=$(meta "$datei") && { set -- $mt; } || set -- 0 0
            # Getaggt erst, wenn der Tag da ist UND rsgain die Datei veraendert hat (sonst koennte ein
            # fremder Tag einen Fehlschlag verdecken). Bleibt sie unveraendert: Fehlzaehler, nach MAX_FEHLER Tag-Test.
            vg="${lg[$((i + j))]}"; vm="${lm[$((i + j))]}"
            if hat_tag "$datei" && { [ "$1" != "$vg" ] || [ "$2" != "$vm" ]; }; then
                printf '%s\t%s\t%s\tgetaggt\n' "$datei" "$1" "$2" >>"$TMP/upd"
            else
                printf '%s\t%s\t%s\tfehler:%s\n' "$datei" "$1" "$2" $(( ${lnn[$((i + j))]} + 1 )) >>"$TMP/upd"
                RC=1
            fi
            j=$((j + 1))
        done
        speichere || echo "$(zeit) WARNUNG: Zustand konnte nicht gespeichert werden"
    fi
    i=$((i + STAPEL))
done
speichere bereinigen || true

DAUER=$(( $(date +%s) - START ))
if [ "$GESTOPPT" -eq 1 ]; then
    echo "$(zeit) Lauf Ende: GESTOPPT nach $i von ${#liste[@]} Dateien (${DAUER}s)"
    exit 0
elif [ "$RC" -eq 0 ]; then
    echo "$(zeit) Lauf Ende: OK (${DAUER}s)"
else
    echo "$(zeit) Lauf Ende: FEHLER (${DAUER}s)"
fi
exit "$RC"
