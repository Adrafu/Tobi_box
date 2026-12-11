#!/usr/bin/env bash
# test_helfer.sh -- Hilfsfunktionen für Abnahmen am Raspberry Pi (Tobi Box).
#
# Zweck:
#   Kurze Befehle für Abnahme-Schritte: wo steht MPD gerade, an eine Stelle
#   springen (Mitte eines Stücks, Übergang zum nächsten, Ende einer Folge),
#   die Stücke-Kopie beim Bau beobachten, das Journal von tobiboxd lesen und
#   WLAN für den Hotspot-Test zeitversetzt wieder verbinden.
#
# Aufruf (auf dem Pi, in der Shell):
#   source ~/Tobi_box/box/tools/test_helfer.sh
#   hilfe            -- listet alle Funktionen
#
# Funktionen:
#   mpdinfo                 aktuelle Datei, Stück n von m, bei/von Sekunden
#   zu_stueck N [SEK]       Stück N (1-basiert) ab SEK Sekunden (Standard 40)
#   zu_grenze N             Stück N ab 5 s vor seinem Ende (Übergang zu N+1)
#   ende_folge              letztes Stück der Warteschlange, 5 s vor dem Ende
#   grenzen MUSTER          stuecke.json einer Folge: Stücke, Quelle, Grenzen
#   stuecke_zaehlen MUSTER  zählt die Stücke-Kopie alle 2 s (Strg+C beendet);
#                           MUSTER trifft Serienordner oder Folgenname
#   journal [MIN]           tobiboxd-Journal der letzten MIN Minuten (Standard 10)
#   journal_b5 [MIN]        wie journal, nur die Abnahme-relevanten Zeilen
#   heim_in [MIN]           WLAN zeitversetzt wieder verbinden (Standard 1 min)
#   hilfe                   diese Liste
#
# Umgebung (optional überschreibbar):
#   TOBIBOX_MEDIEN   Medienordner, Standard /var/lib/tobibox/medien
#   TOBIBOX_ZAEHLEN_PAUSE / _RUNDEN  Pause (Standard 2 s) und Zahl der Runden
#                    (Standard 0 = bis Strg+C) von stuecke_zaehlen; für Tests
#   TOBIBOX_PY       Python, Standard /opt/tobibox/venv/bin/python
#                    (dort liegen python-mpd2 und MPD auf localhost:6600)

TOBIBOX_MEDIEN="${TOBIBOX_MEDIEN:-/var/lib/tobibox/medien}"
TOBIBOX_PY="${TOBIBOX_PY:-/opt/tobibox/venv/bin/python}"

_tb_ist_zahl() {
    case "$1" in
        ''|*[!0-9]*) return 1 ;;
        *) return 0 ;;
    esac
}

mpdinfo() {
    "$TOBIBOX_PY" -c 'from mpd import MPDClient; c=MPDClient(); c.connect("localhost",6600); s=c.status(); print(c.currentsong().get("file"), "| Stück", int(s.get("song",-1))+1, "von", s["playlistlength"], "| bei", s.get("elapsed"), "von", s.get("duration"), "s")'
}

zu_stueck() {
    local nr="$1" sek="${2:-40}"
    if ! _tb_ist_zahl "$nr" || ! _tb_ist_zahl "$sek"; then
        echo "Aufruf: zu_stueck N [SEK]"
        return 1
    fi
    "$TOBIBOX_PY" -c '
import sys
from mpd import MPDClient
nr = int(sys.argv[1])
sek = int(sys.argv[2])
c = MPDClient()
c.connect("localhost", 6600)
laenge = int(c.status()["playlistlength"])
if not 1 <= nr <= laenge:
    print("Stück", nr, "gibt es nicht, die Warteschlange hat", laenge, "Stücke.")
    c.close()
    c.disconnect()
    sys.exit(1)
c.play(nr - 1)
c.seek(nr - 1, sek)
print("Stück", nr, "von", laenge, "| ab", sek, "s")
c.close()
c.disconnect()
' "$nr" "$sek"
}

# Gemeinsame Logik für zu_grenze und ende_folge.
# $1 = Stück-Nummer (1-basiert) oder "letzte".
_tb_zu_position() {
    "$TOBIBOX_PY" -c '
import sys, time
from mpd import MPDClient
wahl = sys.argv[1]
c = MPDClient()
c.connect("localhost", 6600)
laenge = int(c.status()["playlistlength"])
nr = laenge if wahl == "letzte" else int(wahl)
if not 1 <= nr <= laenge:
    print("Stück", nr, "gibt es nicht, die Warteschlange hat", laenge, "Stücke.")
    c.close()
    c.disconnect()
    sys.exit(1)
c.play(nr - 1)
time.sleep(1)
dauer = c.status().get("duration")
if dauer is None:
    print("MPD kennt keine Dauer für Stück", nr)
    c.close()
    c.disconnect()
    sys.exit(1)
ziel = max(0.0, float(dauer) - 5.0)
c.seekcur(ziel)
print("Stück", nr, "von", laenge, "| bei", round(ziel, 1), "von", dauer, "s (5 s vor dem Ende)")
c.close()
c.disconnect()
' "$1"
}

zu_grenze() {
    if ! _tb_ist_zahl "$1"; then
        echo "Aufruf: zu_grenze N"
        return 1
    fi
    _tb_zu_position "$1"
}

ende_folge() {
    _tb_zu_position letzte
}

grenzen() {
    local muster="$1" datei
    if [ -z "$muster" ]; then
        echo "Aufruf: grenzen MUSTER"
        return 1
    fi
    datei=$(find "$TOBIBOX_MEDIEN" -ipath "*/.box/*/stuecke.json" -ipath "*${muster}*" -name stuecke.json 2>/dev/null | sort | head -n 1)
    if [ -z "$datei" ]; then
        echo "Keine stuecke.json zu \"$muster\" unter $TOBIBOX_MEDIEN"
        return 1
    fi
    "$TOBIBOX_PY" -I - "$datei" <<'PYEOF'
import json
import sys

pfad = sys.argv[1]
with open(pfad, encoding="utf-8") as f:
    doc = json.load(f)
art = doc.get("kopie_art")
st = doc.get("stuecke", [])
print("kopie_art:", art, "| Stücke:", len(st))
print("Nr  datei        start_s  dauer_s  quell_track  kapitel  Grenze")


def zahl(wert):
    return f"{wert:.1f}" if isinstance(wert, (int, float)) else str(wert)


for i, s in enumerate(st):
    letzte = i == len(st) - 1
    if letzte:
        grenze = "-"
    elif art == "tracks":
        grenze = "Track-Wechsel" if st[i + 1].get("quell_track") != s.get("quell_track") else "Schnitt im Track"
    elif art == "kapitel":
        grenze = "Kapitel"
    elif art == "abschnitte":
        grenze = "Schnitt"
    else:
        grenze = "-"
    qt = s.get("quell_track", "-")
    kap = s.get("kapitel", "-")
    print(f"{i + 1:<3} {str(s.get('datei')):<12} {zahl(s.get('start_s')):>7}  {zahl(s.get('dauer_s')):>7}  {str(qt):>11}  {str(kap):>7}  {grenze}")
PYEOF
}

stuecke_zaehlen() {
    # Das Muster darf den Serienordner oder den Namen der Folge (hinter .box/)
    # treffen. Gesucht wird nur in den .box-Ordnern (höchstens 3 Ebenen unter
    # den Medien), nicht über alle Medien.
    local muster="$1" n j zeile pause="${TOBIBOX_ZAEHLEN_PAUSE:-2}" runden="${TOBIBOX_ZAEHLEN_RUNDEN:-0}" lauf=0
    local -a boxen
    if [ -z "$muster" ]; then
        echo "Aufruf: stuecke_zaehlen MUSTER (Strg+C beendet)"
        return 1
    fi
    while true; do
        boxen=()
        while IFS= read -r zeile; do
            boxen+=("$zeile")
        done < <(find "$TOBIBOX_MEDIEN" -maxdepth 3 -type d -name .box 2>/dev/null)
        n=0
        j=0
        if [ "${#boxen[@]}" -gt 0 ]; then
            n=$(find "${boxen[@]}" -ipath "*${muster}*" -name '*.mp3' 2>/dev/null | wc -l | tr -d ' ')
            j=$(find "${boxen[@]}" -ipath "*${muster}*" -name stuecke.json 2>/dev/null | wc -l | tr -d ' ')
        fi
        if [ "$j" -gt 0 ]; then
            echo "$(date +%H:%M:%S)  mp3: $n  stuecke.json: ja"
        else
            echo "$(date +%H:%M:%S)  mp3: $n  stuecke.json: nein"
        fi
        lauf=$((lauf + 1))
        if [ "$runden" -gt 0 ] && [ "$lauf" -ge "$runden" ]; then
            return 0
        fi
        sleep "$pause"
    done
}

journal() {
    local min="${1:-10}"
    if ! _tb_ist_zahl "$min"; then
        echo "Aufruf: journal [MIN]"
        return 1
    fi
    journalctl -u tobiboxd --since "-${min}min" --no-pager -o short-precise | grep -v neu_verbinden | tail -60
}

journal_b5() {
    local min="${1:-10}"
    if ! _tb_ist_zahl "$min"; then
        echo "Aufruf: journal_b5 [MIN]"
        return 1
    fi
    journalctl -u tobiboxd --since "-${min}min" --no-pager -o short-precise | grep -v neu_verbinden \
        | grep -E 'aufgelegt|abgehoben|ziel|spielt|polster|luecke|medien_warten|teil_geladen|track_wechsel|sync|netz_klasse|verbunden|fehler' | tail -60
}

heim_in() {
    local min="${1:-1}"
    if ! _tb_ist_zahl "$min"; then
        echo "Aufruf: heim_in [MIN]"
        return 1
    fi
    if ! sudo systemd-run --unit="heim-$(date +%s)" --on-active="${min}min" /usr/bin/nmcli --wait 30 device connect wlan0; then
        echo "systemd-run ist fehlgeschlagen, nichts geplant."
        return 1
    fi
    echo "WLAN-Verbindung wird ausgelöst um $(date -d "+${min} min" +%H:%M:%S)."
}

hilfe() {
    cat <<'HILFE'
mpdinfo                 aktuelle Datei, Stück n von m, bei/von Sekunden
zu_stueck N [SEK]       Stück N ab SEK Sekunden (Standard 40)
zu_grenze N             Stück N ab 5 s vor seinem Ende
ende_folge              letztes Stück, 5 s vor dem Ende
grenzen MUSTER          stuecke.json einer Folge: Stücke und Grenzen
stuecke_zaehlen MUSTER  zählt die Stücke-Kopie alle 2 s (Strg+C)
journal [MIN]           tobiboxd-Journal der letzten MIN Minuten
journal_b5 [MIN]        wie journal, nur Abnahme-Zeilen
heim_in [MIN]           WLAN in MIN Minuten wieder verbinden
hilfe                   diese Liste
HILFE
}
