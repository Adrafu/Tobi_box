# Spielen während des Syncs: Abnahme W1-4

Stand 04.12. · Projektleitung · Grundlage: `docs/designs/spielen-waehrend-sync.md` (Rev. 3, Abschnitte 1, 4, 8 und 11), `resolve.md`.

Wir gehen die Schritte **gemeinsam im Chat** durch, einen nach dem anderen (CLAUDE.md). Jeder Schritt nennt Befehle und was
Tobias sehen oder hören soll. Ergebnisse trägt die Projektleitung hier ein. Nichts wird nebenher im HA geändert.

## Festlegungen der Projektleitung (PL, 04.12.)

- **Nur am Pi (Box 1).** Die Test-Box am Mac hat keinen Sync (wie AW5).
- **HA bleibt, wie es ist** (S8). Für W1 wird in HA nichts eingespielt. Die Härtung B11 (`188fe67`) kommt mit dem nächsten HA-Einspielen.
- **Wie ein Ziel fehlt:** Tobias ordnet in HA einen **Test-Tobie** (freie NFC-Karte) einer Serie zu, die **nicht** auf der Box ist
  (Filter „Auf den Boxen“ zeigt sie nicht). Das ist der echte Fall aus AW5 B5. Echte Tobies der Kinder und ihre Zuordnungen bleiben unberührt.
  Für jeden Durchgang eine andere Serie, weil die Box die Serie danach behält.
- **Messung:** Zeit vom Auflegen bis zum ersten Ton des Hörspiels: Stoppuhr und Protokoll mit Zeitstempel
  (`journalctl -u tobiboxd -f -o short-precise`).
- **Erst zuhause, dann Hotspot.** Zuhause (direkt) zeigt, dass alles zusammenspielt. Über den Hotspot (Relais `fra`) ist die eigentliche Messung (Design 11).
- **Nicht am Pi geprüft, von Tests abgedeckt:** „stumm“ (E8), Ersetzen durch einen zweiten Tobie mit anderem Ziel, das Sicherheitsnetz 10 min,
  Abbruch in der Löschphase (`vorgemerkt`). S4 (Pause am Track-Ende) nur, wenn es über das Relais von selbst passiert.

## Schritte

| Nr. | Schritt | Soll | Ergebnis |
|---|---|---|---|
| 0 | Vorbereitung (PL) | W1-0 bis W1-3 gebaut, Reviews behoben, ganze Testreihe grün, gepusht | Erledigt (04.12., `03aa868`): 4208 Tests grün |
| 1 | Pi aktualisieren | Netz klären. `git pull`, `sudo deploy/pi/install.sh`. Dienst läuft, „bereit“, im Protokoll kein Fehler. `tobibox status` zeigt den neuen Stand | |
| 2 | Zuhause: erstes Ziel | Test-Tobie in HA einer fehlenden Serie zuordnen, gleich danach auflegen. Innerhalb von etwa 5 s Ton `holen` und blauer Komet. Das Hörspiel beginnt am Anfang, sobald der erste Track da ist. Protokoll: `ziel start`, `teil_geladen`, `ziel ende`. Zeit messen | |
| 3 | Zuhause: Tasten und Abheben | Nächste fehlende Serie zuordnen, auflegen. Im Warten Hauptknopf kurz: Ton `holen` (höchstens alle 10 s). Abheben: Warten endet, Ring aus, das Holen läuft weiter. Wieder auflegen: spielt, sobald da | |
| 4 | Hotspot: Messung | Pi über den Handy-Hotspot. Nächste fehlende Serie zuordnen, auflegen, Zeit bis zum ersten Ton messen. Spielt die Box nach 2 Minuten noch nicht: Rückfall (Überraschung), später Umschalten mit Ton `holen` (S3) | |
| 5 | Ohne Netz: Rückfall und Umschalten | Zuordnen, gleich danach Hotspot aus, Tobie auflegen: sofort Überraschung (S5). Hotspot an: Die Box holt das Ziel und schaltet mit Ton `holen` um (S3) | |
| 6 | Aufräumen | Zuordnungen des Test-Tobies in HA entfernen (Tobias). Nächster Sync löscht die Test-Serien wieder; HA „Geräte“: Box 1 „alles auf der Box“ | |

## Messwerte

| Durchgang | Netz | Serie (Größe erster Track) | Auflegen → Ton `holen` | Auflegen → Hörspiel |
|---|---|---|---|---|

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
