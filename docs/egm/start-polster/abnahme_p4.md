# Abnahme P4 (Ordner-Kopien) mit FF3 (Folge fertig) an Box 1

Stand 10.12.: Schritte 1 bis 4 und 7 bis 11 erledigt; offen 5 und 6 (Hotspot, nach dem Bestandsbau, zusammen mit S3 Schritt 6) · Grundlage: `docs/designs/start-polster.md` 6 und 9 (Am Pi), `docs/egm/folge-fertig/design_draft.md` Rev. 2
Code: P2 (deed801, 66e63f5), P3 (3d89eb4, schon auf Box 1), FF1 (af3cba4), FF2 (078b80f).
Ablauf wie immer: ein Schritt im Chat, Tobias meldet, dann der nächste. Reihenfolge beim Einspielen: zuerst die Box, dann HA (Design 6.6, Handbuch 3).

| Nr | Schritt | Erwartung | Ergebnis |
|---|---|---|---|
| 1 | Box 1 aktualisieren (`git pull`, `sudo deploy/pi/install.sh`), `tobibox status` | Dienst bereit, kein ERROR; Status-JSON enthält `folge_fertig` und `box_faehig` mit `boxkopie_tracks` | 10.12., Stand dc4df3e, `install.sh` ohne Fehler, `bereit` 14:30:45; `tobibox status`: läuft, HA verbunden, Leser ok, keine Fehler; Status-Felder prüfen Schritt 3 und 4 in HA. **Bestanden** |
| 2 | HA einspielen (Handbuch 3, `C=` Stand nach 66e63f5), Neustart nach Ja | Panel lädt, kein Fehler von Tobi Box im Protokoll | 10.12., HA-Terminal mit `C=dc4df3e`, `FERTIG`; Neustart 14:33 nach Ja; im Protokoll nur die übliche Zeile „custom integration“. **Bestanden** |
| 3 | Technik: Warteschlange der Box-Kopien | HA beginnt den Bestandslauf für Ordner-Folgen („… Folgen warten“); Zeitstempel für F3b notieren | 10.12., erst „nichts in Arbeit“ (Bestandslauf startet 2 min nach dem Start), dann „408 Folgen warten (57,6 GB)“ (etwa 14:38). Zweiter Stand etwa 14:49: „400 Folgen warten (56,8 GB)“. **Bestanden** (Bau läuft; Hochrechnung in Schritt 11) |
| 4 | FF3: Folge zu Ende laufen lassen (`ende 5`), Tobie abheben | HA: „Box 1 ist bereit. Es liegt kein Tobie auf.“, kein Cover; vorher „Die Folge ist zu Ende. Der Tobie liegt noch auf.“ | 10.12., Test-Karte (Gigantosaurus, Ordner-Folge), Helfer `ende_folge` (letzter Track der MPD-Warteschlange, 5 s vor Ende; `ende 5` springt nur ans Ende des laufenden Tracks): erst „Box 1: Die Folge ist zu Ende. Der Tobie liegt noch auf.“, nach Abheben „Box 1 ist bereit. Es liegt kein Tobie auf.“ mit Lautsprecher-Symbol (Bilder). **Bestanden**, N3-B2 behoben |
| 5 | Ordner-Folge mit großen Tracks und fertiger Kopie, nicht auf der Box, über den Hotspot auflegen | Hörspiel unter 30 s | |
| 6 | Ordner-Folge mit sehr kurzen Tracks und Kopie, über den Hotspot | Hörspiel unter 30 s | |
| 7 | Ordner-Folge, deren Tracks alle unter 10 MB sind | keine Kopie in HA, Box spielt das Original | 10.12.: Lieder-Serie mit kurzen Einzeldateien (unter 1,5 min) zeigt keine Zeile „… für die Boxen vorbereitet“. Für Ordner-Folgen belegt die Zahl: Warteschlange 408 Folgen = F3a-Kandidaten 498 (403 Ordner-Folgen und 95 Einzeldateien mit einem Track ab 10 MB) minus 89 vorhandene Kopien (Rest 1 aus Rundung und Änderungen am Bestand); Ordner-Folgen ohne großen Track sind also nicht in der Schlange. **Bestanden** |
| 8 | Lesezeichen in Track 3 einer Ordner-Folge mit Kopie: abheben, wieder auflegen | spielt an derselben Stelle weiter (3 s zurück); `resume.json` steht im Original (Track 3) | 10.12., Test-Karte, Gigantosaurus Folge 4 als Kopie (17 Stücke aus 16 Tracks; der erste Track ist in 2 Stücke geteilt). Sprung auf Stück 3 bei 40 s: Zeiger `trackwechsel` Track 1 (Original), 0,0 s. Abgehoben 13:47:24: Zeiger `pause` **Track 1, 77,0 s** (im Original). Aufgelegt 13:47:31: `abspielen` Track 2 (Stück 3), **74,0 s** (3 s zurück), MPD spielt `.box/…/003.mp3`. **Bestanden** |
| 9 | Original lokal vollständig, Kopie halb | Box spielt das Original | Tobias 10.12.: **durch Tests belegt** (Bibliothek: Original voll und Kopie halb → Original; der Zustand ist am Gerät nur kurz während des Holens da) |
| 10 | Zeit bis `BibliothekGeladen` nach Neustart des Dienstes | etwa wie vorher (Vergleich 3,3 s) | 10.12., 14:48:39,93 `Starting` → 14:48:42,90 `bereit`: **3,0 s** (mit Ordner-Kopien von Gigantosaurus Folge 1 bis 4 auf der Box). **Bestanden** |
| 11 | F3b: Bauzeit je Folge aus dem HA-Protokoll, Hochrechnung für den Bestand | Wert festhalten (Schätzung 10 bis 30 h) | 10.12., aus den zwei Ständen (14:38 → etwa 14:49): 8 Folgen und 0,8 GB in etwa 11 min, also knapp 1,5 min je Folge. Hochrechnung für den Rest: **etwa 9 h nach Folgen, etwa 13 h nach Größe**, also im Rahmen der Schätzung. Grobe Werte aus der Anzeige; am Ende des Laufs nachprüfen |

## Beobachtungen

- 10.12., etwa 14:50: Box 1 hat zuhause schon die Kopien von Gigantosaurus Folge 1 bis 3 geholt (`.box/<folge>/`); die Originale von Folge 1 und 2 sind weg (Art `r` für Ordner wirkt), bei Folge 3 liegen beide noch.

## Befunde

| Nr | Befund | Entscheidung |
|---|---|---|
