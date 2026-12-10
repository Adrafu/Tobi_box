# Abnahme P4 (Ordner-Kopien) mit FF3 (Folge fertig) an Box 1

Stand 10.12.: vorbereitet · Grundlage: `docs/designs/start-polster.md` 6 und 9 (Am Pi), `docs/egm/folge-fertig/design_draft.md` Rev. 2
Code: P2 (deed801, 66e63f5), P3 (3d89eb4, schon auf Box 1), FF1 (af3cba4), FF2 (078b80f).
Ablauf wie immer: ein Schritt im Chat, Tobias meldet, dann der nächste. Reihenfolge beim Einspielen: zuerst die Box, dann HA (Design 6.6, Handbuch 3).

| Nr | Schritt | Erwartung | Ergebnis |
|---|---|---|---|
| 1 | Box 1 aktualisieren (`git pull`, `sudo deploy/pi/install.sh`), `tobibox status` | Dienst bereit, kein ERROR; Status-JSON enthält `folge_fertig` und `box_faehig` mit `boxkopie_tracks` | |
| 2 | HA einspielen (Handbuch 3, `C=` Stand nach 66e63f5), Neustart nach Ja | Panel lädt, kein Fehler von Tobi Box im Protokoll | |
| 3 | Technik: Warteschlange der Box-Kopien | HA beginnt den Bestandslauf für Ordner-Folgen („… Folgen warten“); Zeitstempel für F3b notieren | |
| 4 | FF3: Folge zu Ende laufen lassen (`ende 5`), Tobie abheben | HA: „Box 1 ist bereit. Es liegt kein Tobie auf.“, kein Cover; vorher „Die Folge ist zu Ende. Der Tobie liegt noch auf.“ | |
| 5 | Ordner-Folge mit großen Tracks und fertiger Kopie, nicht auf der Box, über den Hotspot auflegen | Hörspiel unter 30 s | |
| 6 | Ordner-Folge mit sehr kurzen Tracks und Kopie, über den Hotspot | Hörspiel unter 30 s | |
| 7 | Ordner-Folge, deren Tracks alle unter 10 MB sind | keine Kopie in HA, Box spielt das Original | |
| 8 | Lesezeichen in Track 3 einer Ordner-Folge mit Kopie: abheben, wieder auflegen | spielt an derselben Stelle weiter (3 s zurück); `resume.json` steht im Original (Track 3) | |
| 9 | Original lokal vollständig, Kopie halb | Box spielt das Original | |
| 10 | Zeit bis `BibliothekGeladen` nach Neustart des Dienstes | etwa wie vorher (Vergleich 3,3 s) | |
| 11 | F3b: Bauzeit je Folge aus dem HA-Protokoll, Hochrechnung für den Bestand | Wert festhalten (Schätzung 10 bis 30 h) | |

## Befunde

| Nr | Befund | Entscheidung |
|---|---|---|
