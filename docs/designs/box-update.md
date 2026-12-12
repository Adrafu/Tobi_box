> **Angenommen 10.12. (Rev. 3).** Entstehung und Reviews: `docs/egm/update/`. Verträge: `docs/protocol/mqtt-v1.md`, `core-interface.md`, `ha-websocket-v1.md`, `docs/data-model.md` (Änderung 10.12., Paket U0).

# Box-Update aus HA (AP 3.8 neu, Variante B): Entwurf

**Rev. 3, 10.12.2026 abends**, Projektleitung, nach zwei Goldfisch-Runden: `review_goldfisch.md` (U-1 bis U-22, zu Rev. 1) und `review_goldfisch_rev2.md` (V-1 bis V-22, zu Rev. 2). Zuordnung in Abschnitt 12. Rev. 1: 1317aa1, Rev. 2: d42e54f.

Grundlage: `concepts_brief.md` (Entscheidungen von Tobias 08.12.), `fakten.md` (07.12.), `fakten_nachtrag_10-12.md`. Ersetzt nach Annahme den Update-Teil von `docs/designs/box-software.md` (Paket mit Signatur aus `releases/` auf dem NAS) und hebt dort die Ablehnung „Update per `git pull`“ auf (Tobias 08.12., Entscheidung 1).

## 1. Ziel und Grenzen

**Ziel:** Ein Knopf in HA bringt einen freigegebenen Stand auf eine Box, ohne SSH. Besteht die Box danach die Update-Prüfung nicht, geht sie **ohne Netz** auf den vorigen Stand zurück und meldet den Grund in HA. HA zeigt je Box die laufende und die verfügbare Version `X.Y.Z`.

**Kern:** Ein Update baut einen **Stand** (Code, Python-Umgebung, Töne) in einem eigenen Ordner neben dem alten; umgeschaltet wird mit einem Verweis `current` erst ganz am Ende. Zurück heißt: Verweis zurück. Systemteile (apt, MPD, ALSA, systemd-Einheiten, sudoers, Update-Werkzeuge, `tobibox.toml`) ändern sich nur per Hand mit dem vollen `install.sh` (Abschnitt 2, `SYSTEM_REV`).

**Nicht Teil:** Leser-Firmware, Betriebssystem, Systemteile, HA selbst (bleibt: HA-Terminal von GitHub; Regel „erst die Boxen, dann HA“), automatisches Update, Update über den Hotspot.

**Bedingungen beim Auslösen** (wie gebaut, `idle.py`; `core-interface.md` 9 Punkt 9): Heimnetz, am Lader, spielt nicht, kein Sync, kein anderes Update, Uhr sicher, Befehl nicht abgelaufen (300 s). **Neu:** genug Platz (gemessener Bedarf eines Standes plus 100 MB, F-U1); Zielversion höher als die laufende; Zielversion nicht schon einmal `failed` (V-17); gleiche `SYSTEM_REV`.

## 2. Freigabe, Versionen, System-Revision

- **Freigabe = Git-Marke `box-vX.Y.Z`** im öffentlichen Repo. Nur solche Marken kommen per Knopf auf eine Box. Vertrauen: Tobias' GitHub-Konto mit Zwei-Faktor-Anmeldung, keine Signatur (Entscheidung 8). Damit führt root auf der Box Code aus GitHub aus; das ist bewusst so (V-14).
- **Marken schützen:** GitHub-Regel, dass `box-v*` weder verschoben noch gelöscht werden darf. Zusätzlich gibt HA den **Commit** der Marke mit; `update.sh` vergleicht ihn nach dem Klon (V-18). Ein Fehler bekommt eine neue PATCH-Nummer.
- **Wer setzt die Marke:** Tobias gibt im Chat frei („Freigabe 0.2.1“), die Projektleitung setzt und pusht sie. Voraussetzung: ganze Box-Testreihe grün. **Seit 12.12. (Tobias):** Die Projektleitung setzt Marken ohne Rückfrage, sobald die Box-Testreihe grün ist, und nennt Marke und Commit im Chat und im Backlog; bestehende Marken werden nie verschoben.
- **Schema `0.MINOR.PATCH`:** MINOR mit einem angenommenen Design, PATCH mit jeder Freigabe. Erste Marke: `box-v0.2.0`.
- **System-Revision:** `deploy/pi/SYSTEM_REV` (eine Zahl). Der volle `install.sh` schreibt die installierte nach `/opt/tobibox/SYSTEM_REV`. Hat eine Marke eine andere Zahl, lehnt die Box ab: „Dieser Stand braucht einmal Handarbeit am Pi.“ Wer etwas außer `box/` ändert, das die Box braucht, erhöht die Zahl (Stand 12.12.: 6; B-237 bis B-239: `StartLimitIntervalSec` des Wächters nach `[Unit]`, neue Einheit `tobibox-rtc.service`, Aufräumen mit `vorher`); die CI prüft das (Änderung unter `deploy/pi/` ohne neue `SYSTEM_REV` ist rot).
- **Version auf der Box:** Beim Bau eines Standes entsteht `VERSION` (JSON: `version`, `commit`, `abstand` zur Marke, `geaendert`). `tobibox.__version__` liest sie, sonst `0.0.0`. `tobibox status`, Journal `app` `start` und der MQTT-Status zeigen Version und Commit.
- **Formate zwischen zwei Ständen (V-11):** Zustandsdateien (`/var/lib/tobibox`) bleiben für einen Stand rückwärts lesbar: der alte Stand liest, was der neue schreibt (Unbekanntes ignorieren). Ein Formatwechsel, der das bricht, braucht zwei Freigaben (erst lesen können, dann schreiben). CI-Test: Daten des neuen Standes mit dem vorigen Stand laden.

## 3. Woher HA weiß, was verfügbar ist

HA fragt die Marken `box-v*` über die öffentliche GitHub-Schnittstelle ab (ohne Anmeldung, ETag; beim Start, alle 6 h, beim Öffnen der Seite Technik höchstens alle 5 min), vergleicht **numerisch** und nimmt die höchste samt Commit. Der Knopf `update` sendet `cmd` `update` mit `daten.version` und `daten.commit`. Ohne Antwort von GitHub: „verfügbar: unbekannt“, Knopf gesperrt. HA merkt sich je Box eine fehlgeschlagene Version und bietet sie erst wieder an, wenn eine höhere da ist (V-17).

## 4. Aufbau auf der Box

```
/opt/tobibox/
  releases/0.2.0/{venv,sounds,VERSION}  # ein Stand; venv am Endpfad gebaut (V-1), Quelle danach gelöscht (V-13)
  releases/0.2.1/{…, UNFERTIG}          # Marke UNFERTIG: im Bau, kein gültiger Stand
  current -> releases/0.2.1             # tobiboxd, Frühdienst und Starter laufen aus current (V-3)
  bin/update.sh, bin/update-waechter    # Systemteil, nur per vollem install.sh
  SYSTEM_REV
  config/                                # tobibox.toml, nie angefasst
/var/lib/tobibox-update/                 # root:root 0755; nur root schreibt, alle lesen (V-5)
  update.json, sperre (flock), protokoll
/var/lib/tobibox/update/                 # root:tobibox 0730: der Dienst legt hier nur Dateien an (V-16)
  anfrage.json, pruefung.json
```

- **Töne gehören zum Stand (V-2):** `[toene] ordner` zeigt auf `/opt/tobibox/current/sounds/sprache`. Das ändert der Umstieg einmal in `tobibox.toml`.
- **Alle Stellen**, die heute `/opt/tobibox/venv` oder `/opt/tobibox/app` nennen, zeigen danach auf `current`: `tobiboxd.service`, `tobibox-fruehton.service`, der Starter `/usr/local/bin/tobibox`, die Prüfungen in `install.sh` (V-3).
- Es bleiben höchstens zwei Stände: `current` und `vorher`. Konfiguration und Zustand werden nie zurückgespielt.

## 5. Ablauf

### 5.1 Zustände (V-8)

| Zustand | Wer setzt ihn | Was gilt | Wie es weitergeht |
|---|---|---|---|
| `ok` | Wächter | alles normal | Knopf löst aus |
| `laeuft` | `update.sh` | alter Stand läuft; kein neuer Sync | `update.sh` legt um → `testing`; Vorwärts-Frist um oder Fehler → `failed` (nichts umgelegt) |
| `testing` | `update.sh` | neuer Stand läuft; kein Sync, keine Wiedergabe | Wächter: bestanden und nachgeprüft → `ok`; Prüf-Frist um, Prüfung durchgefallen oder dritter Start ohne `READY` → `zurueck` |
| `zurueck` | Wächter oder Frühschritt | Verweis auf `vorher`, Dienst neu | → `failed` |
| `failed` | `update.sh` oder Wächter | alter Stand läuft, Grund steht fest | Knopf (andere Version; nach `failed` vor dem Umlegen auch dieselbe, 11.12., B-208) |

Alle Übergänge unter `flock` auf `/var/lib/tobibox-update/sperre`. Jedes Schreiben von `update.json`: neue Datei, `fsync`, umbenennen, `fsync` des Ordners.

### 5.2 Auslösen (Dienst, Benutzer `tobibox`)

Bedingungen prüfen. Version streng (nur ASCII, `^[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}$` ohne Zeilenumbruch), Commit streng (40 Zeichen `0-9a-f`). `anfrage.json` anlegen (`version`, `commit`, `befehl_id`, `boot_id`, `uptime_s`), dann genau `sudo /usr/bin/systemctl start --no-block tobibox-update.service` (sudoers-Zeile ohne Platzhalter). `update.json` lesen; sobald `laeuft` steht, kein neuer Sync.

### 5.3 Vorwärts (`tobibox-update.service`, root, oneshot)

`update.sh` mit `umask 022`, `trap` für TERM und EXIT, `TimeoutStartSec=10min`, `StartLimitBurst=3`. Vorwärts-Frist: **9 min**.

1. Sperre nehmen. Anfrage ohne Symlinks lesen (höchstens 1 KB), streng parsen, löschen. Verwerfen, wenn `boot_id` anders oder älter als 300 s (Uptime, nie die Uhr). Bedingungen wiederholen, soweit von root prüfbar (Lader, Platz, `SYSTEM_REV`, Version nicht `failed`). `update.json` `laeuft`.
2. **Wächter starten:** `systemctl start --no-block tobibox-update-waechter.service` (V-4).
3. Aufräumen: in `releases/` alles löschen außer `current` und `vorher` (V-12). `vorher` kommt aus `update.json` und bleibt auch nach einer Absage vor dem Umlegen (nicht neuer, `system_rev`, Bau) unverändert (B-237, U4-B7); der Stand davor fällt erst weg, wenn der Wächter `ok` setzt, so bleiben es zwei Stände.
4. `releases/<ziel>/` anlegen mit `UNFERTIG`. Flacher Klon der Marke in einen Bauordner auf der Karte (`TMPDIR` dort, nicht im RAM), Commit vergleichen. Python-Umgebung **direkt in `releases/<ziel>/venv`** bauen (`pip --no-cache-dir`), Töne nach `releases/<ziel>/sounds`, `VERSION` schreiben, Bauordner löschen. Prüfen: `releases/<ziel>/venv/bin/python -I -c "import tobibox"`. `sync`. `UNFERTIG` löschen, `sync`. Kein PyPI erreichbar: `failed` „kein Netz zu PyPI“.
5. Umlegen: `tobiboxd` stoppen, `update.json` `testing` mit neuer `pruef_id`, `vorher` und `nrestarts_start`, `current` atomar neu (`ln -s` + `mv -T`, `fsync`), `reset-failed`, `start --no-block`. Sperre freigeben, Ende.

### 5.4 Wächter (`tobibox-update-waechter.service`, root, fest installiert, V-4)

Ein kleiner Dienst (nur Standardbibliothek) mit einer Schleife alle 5 s. Er endet, sobald der Zustand `ok` oder `failed` ist. Gestartet wird er von `update.sh` und vom Frühschritt von `tobiboxd` (5.5); so läuft er auch nach einem Neustart weiter.

- `laeuft` und Vorwärts-Frist um (`update.sh` hängt oder ist tot): `tobibox-update.service` stoppen (beendet `git` und `pip`), halben Ordner löschen, `failed`. Alter Stand läuft ja noch.
- `testing`: Prüf-Frist **6 min ab Umlegen** (V-9). Liegt `pruefung.json` mit passender `pruef_id` und `bestanden`, prüft er selbst nach: `tobiboxd` `active`, `NRestarts` gleich `nrestarts_start`, seit mindestens 60 s aktiv (V-6). Dann `ok`; den vorvorigen Stand löscht er erst beim nächsten Update.
- `testing` und Frist um, Prüfung durchgefallen oder Nachprüfung scheitert: `zurueck`: `tobiboxd` stoppen, `current` auf `vorher`, `reset-failed`, starten, `failed` mit Grund. Kein Netz, kein `pip`, kein `install.sh`.
- `pruefung.json` liest er ohne Symlinks, höchstens 4 KB, streng.

### 5.5 Frühschritt in `tobiboxd.service` (V-7)

`ExecStartPre=-+/opt/tobibox/bin/update-waechter --start`, Zeitgrenze 10 s. Er ruft **kein** `systemctl stop` auf, endet immer mit 0 und tut ohne `update.json` nichts. Bei `laeuft` oder `testing` startet er den Wächter (`--no-block`). Bei `testing` zählt er Starts, die nie `READY` gemeldet haben (V-20); beim dritten legt er selbst `current` auf `vorher` und setzt `zurueck`; derselbe Start läuft dann schon mit dem alten Stand.

### 5.6 Update-Prüfung (Dienst, eigener Name, ohne Ton)

Im Zustand `testing`, nach `READY`, höchstens 5 min. **Hart:** MPD antwortet und eine Ausgabe öffnet sich; Leser `HELLO` mit passendem Protokoll, **wenn ein Leser angesteckt ist**; Zustandsdateien lesbar; Töne lesbar. **Weich (nur Meldung):** MQTT verbunden, Netz, Update-Werkzeuge heil (`bash -n bin/update.sh`, `update-waechter --trocken`, V-19; in der CI hart). Ergebnis nach `pruefung.json` mit `pruef_id`. Ereignisse `UpdateGestartet` und `SelbsttestErgebnis` (`events.py`).

### 5.7 Während des Updates (V-20, V-22)

- `laeuft`: Die Box spielt wie immer, nur kein neuer Sync. Gerade dieser Teil dauert am längsten.
- `testing` (etwa 1 bis 2 min): kein Sync, keine Wiedergabe. Ein aufgelegter Tobie bekommt einmal den Ton `hinweis` und startet nach `ok` von selbst (wie „Ohne Überraschung“).
- Keine Abschaltung durch Leerlauf in `laeuft` und `testing`. Akku-Tiefstand und Hauptknopf lang schalten trotzdem ab; danach greifen 5.4 und 5.5.

## 6. HA-Seite (V-21)

Seite Technik, je Box: „Version 0.2.1 (b7827b2)“, „Verfügbar: 0.2.2“, Knopf „Aktualisieren“.

| Zustand | Text |
|---|---|
| `laeuft` | „Wird geladen … (die Box spielt weiter)“ |
| `testing` | „Wird geprüft …“ |
| `ok` nach Update | „Aktualisiert auf 0.2.2“ |
| `failed` vor dem Umlegen | „Update nicht möglich: <Grund>“ (z. B. kein Netz, kein Platz) |
| `failed` nach `zurueck` | „Zurück auf 0.2.1: <Grund>“ |

Das Ergebnis bleibt sichtbar, bis das nächste Update läuft.

## 7. Umstieg der heutigen Box (V-15)

Einmal von Hand am Pi, mit dem vollen `install.sh` der Marke `box-v0.2.0`:

1. Pakete um `git` und `ca-certificates` ergänzt.
2. Stand `releases/0.2.0` bauen wie in 5.3 Schritt 4 (ohne Wächter, ohne Prüfung), `current` darauf.
3. `bin/`, Einheiten (`tobiboxd`, Frühdienst und Starter auf `current`, Wächter, Update), sudoers-Zeile, Zustandsordner, `SYSTEM_REV`.
4. `[toene] ordner` in `tobibox.toml` auf `current/sounds/sprache` (einzige Änderung an der Datei, mit Sicherung `tobibox.toml.vor-update`).
5. Dienste neu starten, `tobibox status` zeigt `0.2.0`.
6. Alte `/opt/tobibox/venv` und `/opt/tobibox/app` bleiben bis zur bestandenen Abnahme U4 liegen, dann von Hand löschen.

Die Einheit `tobibox-rtc.service` (B-239, `SYSTEM_REV` 6) gehört zum Systemteil: Oneshot nach `pisugar-server`, vor Wächter und `tobiboxd`; sie ruft `tobibox rtc-stellen` aus `current` und stellt die Systemuhr früh aus der RTC (Regeln wie `Power.start`, `docs/betrieb/pisugar-wecker.md`). Sie braucht einmal den vollen `install.sh`.

Ein späterer voller `install.sh` (neue `SYSTEM_REV`) baut ebenso einen neuen Stand und legt `vorher` auf den bisherigen. Box 2 bekommt alles über den vollen `install.sh`.

## 8. Vertragsänderungen (brauchen Tobias' Ja)

- `mqtt-v1.md`: `update.zustand` zusätzlich `laeuft`, `zurueck`; Status-Feld `commit` neben `version`; `cmd` `update` mit `daten.commit`; Knopf nimmt Version und Commit von GitHub statt aus `releases/` auf dem NAS; neue `detail`-Texte (Platz, Downgrade, schon fehlgeschlagen, System-Revision).
- `core-interface.md`: Auslösen, Sperren je Zustand, Update-Prüfung, Tobie startet nach `ok`.
- `data-model.md`: `update.json`, `anfrage.json`, `pruefung.json`, `VERSION`, `SYSTEM_REV`; Regel „rückwärts lesbar für einen Stand“; Rückfall spielt keine Zustandsdateien zurück.
- `ha-websocket-v1.md`: Version, Commit, verfügbar, Update-Zustand und gemerkte fehlgeschlagene Version je Box.
- `box-software.md`: Update-Abschnitte ersetzen.

## 9. Arbeitspakete

- **F-U1 (vor dem Einfrieren):** an Box 1 messen: Zeit und Platz für einen Stand (Klon, `pip`, venv), RAM-Spitze bei `pip`. Grenze: Vorwärts 9 min.
- **U0** Verträge (nach Ja).
- **U1 Box** (Sonnet): `VERSION`, Auslösen, Sperren, Update-Prüfung, Töne aus `current`, Tobie startet nach `ok`.
- **U2 System** (Sonnet): `update.sh`, `update-waechter` (Dienst und Frühschritt), Einheiten, sudoers, voller `install.sh` mit Ständen und Umstieg, `SYSTEM_REV`-Regel und Format-Rückwärtstest in der CI; Tests mit lokalem Git-Repo und gestellten `systemctl`-Antworten.
- **U3 HA** (Sonnet): GitHub-Abfrage, Anzeige, Knopf, fehlgeschlagene Version merken.

## 10. Abnahme U4 an Box 1

Umstieg; Update auf `box-v0.2.1`, während die Box spielt; Marke mit Importfehler → zurück; `kill -9` auf `update.sh` in Schritt 3, 4 und 5; Strom weg in `laeuft` und in `testing`; Netz weg nach dem Umlegen (Rückfall ohne Netz); Hauptknopf lang in `testing`; Ablehnungen: Hotspot, Downgrade, gleiche fehlgeschlagene Version, andere `SYSTEM_REV`, zu wenig Platz; nach `ok`: alter Stand liest die neuen Zustandsdateien (Handprobe des Rückwärtstests).

## 11. Entscheidungen von Tobias (10.12. abends: alle drei „ja“)

1. **Nur Stände per Knopf**, Systemänderungen (auch Einheiten und `tobibox.toml`) weiter per Hand? **Ja.**
2. **Während der Prüfung (etwa 1 bis 2 min) spielt die Box nicht**; beim Laden davor spielt sie weiter. Ein aufgelegter Tobie bekommt einmal `hinweis` und startet danach von selbst. **Ja.**
3. **Kein Zurückstufen per Knopf** (zurück nur automatisch oder per Hand nach Anleitung). **Ja.**

## 12. Zuordnung der Review-Befunde

| Befund | Wie gelöst |
|---|---|
| U-1, U-17, U-19 | Stand in eigenem Ordner, Umlegen erst am Ende, Rückfall per Verweis (4, 5) |
| U-2, V-9 | Zwei Fristen: Vorwärts 9 min, Prüfung 6 min ab Umlegen; Rückfall ohne Zeitbedarf |
| U-3, V-7 | Frühschritt `-+`, ohne `systemctl stop`, immer Exit 0, 10 s (5.5) |
| U-4, V-4, V-8 | Fester Wächter-Dienst, Start auch beim Booten; Zustandstabelle und `flock` (5.1, 5.4) |
| U-5 | Dienst vor dem Umlegen stoppen, `reset-failed` |
| U-6, V-6 | `testing` und `pruef_id` vor dem Start; Wächter prüft selbst nach |
| U-7, V-5, V-16 | Zustand root-eigen, für alle lesbar; Dienst schreibt nur in `root:tobibox 0730`; strenges Lesen ohne Symlinks |
| U-8 | ASCII-Regel; Commit 40 Hex |
| U-9, U-10 | `boot_id`, Uptime statt Uhr |
| U-11, V-13 | Platz gegen gemessenen Bedarf; Quelle nach dem Bau gelöscht |
| U-12, U-22 | Nur Stände; Systemteile per `SYSTEM_REV`; sudoers statt `.path` |
| U-13, V-15 | Umstieg als Ablauf (7), `git` in den Paketen |
| U-14, V-19 | Werkzeuge in `bin/` nur per Hand; Prüfung `--trocken`, in der CI hart |
| U-15 | Eigene Prüfung, harte und weiche Punkte |
| U-16, V-22 | Sperren je Zustand; Tobie startet nach `ok` |
| U-18, V-17, V-18 | Marken geschützt, Commit geprüft, kein Downgrade, fehlgeschlagene Version gemerkt (seit 11.12. nur nach einem Rückfall; Netz- oder Platzfehler vor dem Umlegen sperren nicht, B-208, CU2-3, CU3-3) |
| U-20, V-21 | Texttabelle (6) |
| U-21, V-20 | Abnahme erweitert (10); Zähler nur für Starts ohne `READY` |
| V-1 | venv am Endpfad, Marke `UNFERTIG` |
| V-2, V-3 | Töne im Stand; alle Pfade auf `current` |
| V-10 | `sync`/`fsync` vor und nach dem Umlegen |
| V-11 | Regel „rückwärts lesbar für einen Stand“, CI-Test |
| V-12 | Aufräumen zu Beginn |
| V-14 | `umask`, Satz zum Vertrauen, eigener Grund „kein PyPI“ |
