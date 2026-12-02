# Auswahl je Box: Abnahme AW5

Stand 02.12. · Projektleitung · Grundlage: `docs/designs/auswahl-je-box.md` (Rev. 3, Abschnitte 8 und 9), `resolve.md` Runden 1 bis 5.

Wir gehen die Schritte **gemeinsam im Chat** durch, einen nach dem anderen (CLAUDE.md). Jeder Schritt nennt Befehle und
was Tobias sehen oder hören soll. Ergebnisse trägt die Projektleitung hier ein. Nichts wird nebenher im HA geändert.

## Festlegungen der Projektleitung (PL, 02.12.)

- **Keine Abnahme am Mac.** Die Test-Box am Mac (`boxsim`) hat keinen Sync. Ein rsync vom Mac zum NAS über Tailscale kommt
  wegen der Firmen-Sicherheitssoftware nicht in Frage. Was der Mac zeigen könnte (Auswahl empfangen, Status in HA), zeigt der
  Pi genauso. Box und Seite sind mit Tests abgedeckt (Box 3725, HA 2668, Seite 990 grün).
- **Reihenfolge:**
  1. Rechte im Broker.
  2. HA.
  3. Prüfung der Eingangsdaten (O3).
  4. Pi.
  5. Erst ein kleiner Sync.
  6. Dann der große Sync (rund 40 GB).
  7. Dann eine Änderung über 25 % mit Bestätigung.
- **Der erste Sync mit Auswahl löscht die vier Testserien auf dem Pi** (`lange-serie`, `test-serie`, `track-test`,
  `ueberraschung`). Sie sind kleiner als 1 GB, daher keine Grenze und keine Bestätigung. Die echte Überraschung vom NAS
  ersetzt die Test-Überraschung. Das ist gewollt.
- **Nicht am echten System geprüft:** der Zustand „gesperrt“. Man müsste dafür die HA-Datei `auswahl.json` löschen. Die Tests
  decken ihn ab.
- **Sync auch über den Handy-Hotspot** (Tobias, 02.12.: unbegrenztes Datenvolumen). Dort läuft er nach der Regel der Box nur mit
  Lader oder mit Akku über 50 %.

## Schritte

| Nr. | Schritt | Soll | Ergebnis |
|---|---|---|---|
| 0 | Vorbereitung (PL) | Browserlauf der Seite ohne Befund; Betriebsdoku `docs/betrieb/auswahl-je-box.md` | |
| 1 | Netz des Pi | Klären, in welchem Netz der Pi ist | Hotspot (richtig eingeordnet); Sync darüber ist in Ordnung (Tobias) |
| 2 | Rechte im Broker (Tobias) | In der Zugriffsliste des Mosquitto-Add-ons hat `box1` (und `box2`) die Zeile `topic read tobibox/auswahl` (`docs/betrieb/mqtt-konten.md`) | Es gibt keine eigene Zugriffsliste (`/share/mosquitto/` fehlt, keine ACL-Datei unter `/share` und `/config`). Damit darf jedes angemeldete Konto alles; die Box liest `tobibox/auswahl` ohne Änderung. Befund B1 |
| 3 | HA einspielen | Sicherung `/config/tobibox.vor-auswahl`, Stand von GitHub über das HA-Terminal, Neustart nach Tobias' Ja. Im Protokoll kein Fehler von Tobi Box. Seite: unter „Geräte“ der Abschnitt „Auf den Boxen“ mit kleiner Auswahl (Tobie-Ziele und Überraschung) | |
| 4 | Eingangsdaten (O3) | Nur lesen, im HA-Terminal: wie viele Serien je Monat `angelegt_am`. Dank `neu_ab` (Tag des Einspielens) gilt nichts davon als neu. Die Zahlen stehen nur im Chat | 340 Serien, alle mit `angelegt_am` im November 2026 (02.12.). Ohne Stichtag wären bis Ende Dezember alle „neu“ gewesen; mit `neu_ab` keine. Bestanden |
| 5 | Pi aktualisieren | `git pull`, `sudo deploy/pi/install.sh`. Nach dem Start holt die Box die Auswahl (höchstens 60 s warten) und synchronisiert: Testserien weg, Tobie-Ziele und Überraschung da. HA „Geräte“: Box „passt“ | |
| 6 | Tobie spielt | Echter Tonie mit Zuordnung in HA: Das Hörspiel spielt (dabei auch Probelauf 3.6 teilweise) | |
| 7 | Häkchen | Häkchen „Auf die Boxen“ an zwei oder drei Serien. Plakette „Auf Box: Häkchen“ im Filter „Auf den Boxen“. Die Box holt sie | |
| 8 | Abwählen, Lesezeichen | Eine Folge einer Häkchen-Serie anhören, Häkchen weg: Die Box löscht die Serie. Häkchen wieder dran: Die Box holt sie, und das Lesezeichen gilt wieder | |
| 9 | Altersgrenze, groß | Altersgrenze setzen (Vorschau), Auswahl rund 40 GB. Sync (Hotspot geht). HA zeigt je Box „passt“ oder „es fehlen …“ | |
| 10 | Zu viel | Altersgrenze so hoch, dass mehr als frei ist: Hinweis „weggelassen“, Filter „Weggelassen“ zeigt die Einträge | |
| 11 | Über 25 % weg | Altersgrenze stark senken: Die Vorschau warnt („Das nimmt N Einträge …“), speichern. Die Box wartet, Hinweis „Box wartet auf Bestätigung“; „Bestätigen“ als Admin: Die Box löscht | |
| 12 | Aufräumen | Lautstärke-Testwerte auf dem Pi zurück (`start`, `max`, `kopfhoerer`), `leerlauf_abschalten = false` entfernen (beides Tobias, später mit dem Lautsprecher) | |

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
| B1 | Im Broker gibt es keine Zugriffsliste. Die Boxen dürfen damit mehr als in `mqtt-konten.md` vorgesehen (z. B. `tobibox/config` schreiben). Für die Abnahme kein Hindernis. | Offen, später mit Tobias (eigener Punkt, nicht Teil von AW5) |
