# Spielen während des Syncs: Abnahme W1-4

Stand 07.12. · **Abgeschlossen:** die offenen Schritte 2 bis 6 liefen mit der Abnahme Ü-3 (`docs/egm/ohne-ueberraschung/abnahme_ue3.md`, Schritte 4 bis 6) und sind dort bestanden · Projektleitung · Grundlage: `docs/designs/spielen-waehrend-sync.md` (Rev. 3, Abschnitte 1, 4, 8 und 11), `resolve.md`.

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
| 1 | Pi aktualisieren | Netz klären. `git pull`, `sudo deploy/pi/install.sh`. Dienst läuft, „bereit“, im Protokoll kein Fehler. `tobibox status` zeigt den neuen Stand | 04.12. abends, zuhause: `git pull` auf `bdb47dc`, `install.sh` ohne Fehler, „bereit“ um 18:12, kein ERROR im Protokoll. `tobibox status` am Pi: Befehl nicht im Pfad, mit vollem Pfad „Konfigurationsdatei fehlt“ (B1). Bestanden |
| 2 | Zuhause: erstes Ziel | Test-Tobie in HA einer fehlenden Serie zuordnen, gleich danach auflegen. Innerhalb von etwa 5 s Ton `holen` und blauer Komet. Das Hörspiel beginnt am Anfang, sobald der erste Track da ist. Protokoll: `ziel start`, `teil_geladen`, `ziel ende`. Zeit messen | 04.12. 18:49 bis 18:50, Serie „Die Punkies“ (4 Tracks): Warten beginnt, laufender Sync (`auswahl_neu`) für das Ziel abgebrochen (0,4 s), Ziel-Phase startet 1,5 s nach dem Auflegen, Ring `laedt`. Nach 3 s spielt die Box aber schon, und zwar aus der Bibliothek nach dem Abbruch: Der abgebrochene Lauf hatte 3 Tracks der Folge geholt, MPD kannte sie noch nicht → `player_fehler datei_fehlt`, Fehlerton „Da ist etwas schiefgegangen“, Pause. Ziel-Phase holte den 4. Track, `teil_geladen` nach 5,6 s, Ende nach 6,1 s; die Sitzung blieb in der Pause (B2). **Nicht bestanden**, nach Behebung wiederholen. 2. Versuch 20:08 (Serie mit einer Datei): Tobie lag schon, als die Zuordnung kam → erst Überraschung (unbekannt), Sync `konfig_neu` holt 2 Dateien, nach dem Sync schaltet die Sitzung aus der Überraschung um (S3, `umgeschaltet`), Hörspiel 13 s nach dem Auflegen, kein Fehler. Ziel-Phase dabei nicht gelaufen (Reihenfolge Auflegen vor Zuordnen) |
| 3 | Zuhause: Tasten und Abheben | Nächste fehlende Serie zuordnen, auflegen. Im Warten Hauptknopf kurz: Ton `holen` (höchstens alle 10 s). Abheben: Warten endet, Ring aus, das Holen läuft weiter. Wieder auflegen: spielt, sobald da | |
| 4 | Hotspot: Messung | Pi über den Handy-Hotspot. Nächste fehlende Serie zuordnen, auflegen, Zeit bis zum ersten Ton messen. Spielt die Box nach 2 Minuten noch nicht: Rückfall (Überraschung), später Umschalten mit Ton `holen` (S3) | |
| 5 | Ohne Netz: Rückfall und Umschalten | Zuordnen, gleich danach Hotspot aus, Tobie auflegen: sofort Überraschung (S5). Hotspot an: Die Box holt das Ziel und schaltet mit Ton `holen` um (S3) | |
| 6 | Aufräumen | Zuordnungen des Test-Tobies in HA entfernen (Tobias). Nächster Sync löscht die Test-Serien wieder; HA „Geräte“: Box 1 „alles auf der Box“. Lautstärke am Pi zurück auf die Platzhalter (`max` 40, `start` 20, `kopfhoerer` 30; Sicherung `tobibox.toml.vor-w1`), für die Abnahme vorübergehend 100 (Tobias, 04.12.: zu leise an der Klinke) | |

## Messwerte

| Durchgang | Netz | Serie (Größe erster Track) | Auflegen → Ton `holen` | Auflegen → Hörspiel |
|---|---|---|---|---|

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
| B2 | Nach einem Abbruch, in dem schon geholt wurde, lädt `app` die Bibliothek neu (W1-3, `app.py` bei `SyncAbgebrochen` mit `_haupt_begonnen`), aber `sync._nach_abbruch` lässt MPD nur nach Löschen einlesen. Die Bibliothek sieht dann Tracks, die MPD nicht kennt; die wartende Sitzung spielt sie sofort → Fehlerton. | **PL, 04.12.:** Fehler im Bau, kein Design-Thema. Regel: Kein `BibliothekGeladen` zeigt Dateien, die MPD noch nicht eingelesen hat. Behebung durch Agent, dann Schritt 2 mit einer anderen Serie wiederholen |
| B3 | Zuordnen, während der Tobie liegt (der übliche Weg bei einem neuen Tobie: auflegen, HA lernt ihn, Eltern ordnen zu): Die Box spielt die Überraschung (unbekannt), nach `KonfigGeladen` läuft nur ein normaler Sync `konfig_neu` **ohne Ziel-Phase**; nach seinem Ende schaltet die Sitzung um (S3, Ton `holen`). Zuhause 13 s, funktioniert. Über das Relais holt der normale Sync das Ziel aber nicht zuerst. Das Design (7.2) hat dafür keine Zeile; erst Abheben und neu Auflegen startet die Ziel-Phase. | **Tobias, 04.12.:** „Ich glaub wir werden die Überraschung ganz wegnehmen, die ist verwirrend.“ B3 geht damit in ein eigenes EGM-Thema `docs/egm/ohne-ueberraschung/`. Entscheidungen Ü1 bis Ü3 (04.12.) im `concepts_brief.md` dort; Fall A „zugeordnet, während er liegt: wie neu aufgelegt“ löst B3 |
| B1 | `tobibox status` geht am Pi nicht: nicht im Suchpfad, mit `/opt/tobibox/venv/bin/tobibox` meldet es „Konfigurationsdatei fehlt: tobibox.toml“ (sucht nicht unter `/opt/tobibox/config`). | Niedrig, kein Hindernis für W1; später: Pfad und Aufruf in `install.sh` und `pi-installation.md` |
