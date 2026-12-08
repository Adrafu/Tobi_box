# Schneller Start: Abnahme S3 an Box 1

Stand 07.12. · **Geplant** · Projektleitung · Grundlage: `docs/designs/schneller-start.md` Abschnitt 9 (Abnahme 1 bis 11), Betrieb `docs/betrieb/box-kopien.md`.

Wir gehen die Schritte **gemeinsam im Chat** durch, einen nach dem anderen (CLAUDE.md). Jeder Schritt nennt Befehle und was Tobias sehen oder
hören soll. Ergebnisse trägt die Projektleitung hier ein. Nichts wird nebenher im HA geändert.

## Festlegungen der Projektleitung (PL, 07.12.)

- **Reihenfolge ist Pflicht (Design 11):** erst Box 1, prüfen, dann HA. Zwischen beiden sieht die neue Box keine `kopien` und verhält sich wie bisher.
- **Testfolgen:** zwei bis drei lange Einzeldateien aus der Bibliothek, die nicht den Kindern zugeordnet sind, dazu eine erzeugte Datei mit Kapiteln
  (`box/tools/testkopie.py --erzeuge-quelle`, über die HA-Seite als Test-Serie hochgeladen). Für den Copy-Zweig eine Folge mit fester Bitrate höchstens 160 kbit/s,
  falls es eine gibt; sonst eine erzeugte (P55). Test-Tobies sind freie NFC-Karten.
- **Hotspot:** Profil `preconfigured` (`sudo nmcli connection up "preconfigured"`), zurück mit dem Heim-Profil.
- **Protokolle:** Box `journalctl -u tobiboxd -f -o cat` (UTC, Ortszeit +1); HA über die Protokoll-Seite.

## Schritte

| Nr. | Schritt | Soll | Ergebnis |
|---|---|---|---|
| 0 | Vorbereitung (PL) | S0 bis S2 gebaut, Code-Reviews behoben, Tests grün, gepusht | Erledigt (07.12.): S0 `eca5733`, `8b19f94`; S2 HA `92c6033` (Python 2840 grün, 1 rot ogg, Umgebung; jsdom 1028); S1 Box `1d60754` (Unit-Tests grün, volle Reihe zuvor 4450 grün, 2 bekannte Echtzeit-Wackler) |
| 1 | Box 1 aktualisieren | Zuhause. `cd ~/Tobi_box && git pull && sudo deploy/pi/install.sh`. Dienst „bereit“, kein ERROR. Status meldet `boxkopie` in `box_faehig` | 07.12., 16:30 UTC, zuhause: `install.sh` ohne Fehler, Dienst `start` und `bereit`, kein ERROR; nur die bekannte Warnung `quiet zeit unsicher` (wie Ü-3). `box_faehig` prüfen wir in Schritt 2 über HA. Bestanden |
| 2 | HA einspielen und neu starten | Über das HA-Terminal von GitHub wie bisher; Neustart nur nach Tobias' Ja. HA-Protokoll zeigt die ffmpeg-Fähigkeiten (E7); Technik-Seite zeigt Schlange und keinen Grund (Abnahme 1) | 07.12.: eingespielt bei `9146766` (18 Dateien geändert), Neustart 17:33 nach Tobias' Ja, E7 ohne Warnung, Technik ohne Grund. **Aber:** „nichts in Arbeit“, alle 89 langen Einzeldateien im Zustand `wartet_auf_lautheit` (S3-B1). Nach der Änderung P57 erneut prüfen |
| 3 | Kopie entsteht | Testfolgen in der Bibliothek; HA baut (Bestandslauf oder Befehl 45 „neu erzeugen“). Folge zeigt „vorbereitet“; auf dem NAS liegt `.box/<folge>/` mit Stücken und `stuecke.json`; Rechenzeit festhalten (Abnahme 1). `rsgain` ändert `.box` nicht (10). `ffprobe` aller Stücke: nur ReplayGain-Tags, gleich (11). Rechte und QNAP-Index (2) | 07.12., nach P57 (`fe52c95`, Neustart 18:3x): Bestandslauf baut von selbst, etwa 20 Folgen je 30 min (rund 1,5 min je Folge). 19:2x: 41 `fertig`, 1 `fehler`, 47 warten; 42 `stuecke.json` auf dem NAS. Beispiel „Der kleine König sagt Gute Nacht“ (40 min, 70 MB): 9 Stücke, erstes 2:15, dann etwa 5 min, `abschnitte`, 128 kbit, `quelle` stimmt; Rechte wie das Original. Tags (11): leerer ID3-Kopf, kein Titel, kein Name, ReplayGain entfällt (Original ohne Tags, P57). `rsgain` (10) entfällt, es gibt ihn nicht (S3-B1). QNAP-Index (2) offen. Bestanden bis auf (2) |
| 4 | Zuhause, Folge fehlt | Test-Tobie auf eine fehlende Testfolge mit Kopie: Hörspiel **unter 10 s** (Abnahme 3) | |
| 5 | Hotspot, Fall A | Neue Folge, Start bei Stück 1: **unter 30 s** (Abnahme 4) | |
| 6 | Hotspot, Fall B | Lesezeichen mitten im Original (z. B. 40 min) einer Folge, die noch als Original auf der Box liegt; nach dem Umstieg an derselben Stelle (±3 s), **unter 30 s** (Abnahme 6) | |
| 7 | Übergänge | Drei Stückgrenzen anhören, darunter ein Kapitelschnitt mitten im Ton und je ein Fall aus Neu-Kodieren und Copy-Zweig; keine hörbare Lücke, Lautstärke wie sonst (Abnahme 5) | |
| 8 | Knöpfe | Alle drei Zeilen der Tabelle 6, „zurück“ auf allen vier Wegen und „zurück, zurück“; solange das Original spielt, wie heute (Abnahme 7) | |
| 9 | Original gelöscht | Nach dem Umstieg ist das Original weg, auch wenn der Tobie liegt, ohne Bestätigung; Platz frei (Abnahme 8) | |
| 10 | Original ersetzen | In HA das Original einer Testfolge ersetzen: sofort aus `kopien`, Box holt und spielt das Original, alte Kopie bleibt bis 24 h, neue Kopie kommt (Abnahme 9) | |

## Befunde

| Nr. | Befund | Stand |
|---|---|---|
| S3-B1 | Keine Kopie entsteht: Alle 89 Kandidaten warten auf Lautheit. Ursache: Keines der 1425 langen mp3-Originale auf dem NAS trägt ReplayGain-Tags, weil der `rsgain`-Lauf (Plan 7.2, AP 3.9 in Stufe 3b) nie gebaut wurde. Der HA-Code liest die Tags richtig. | Entscheidung P57 (Tobias, 07.12., „Sofort“): ohne Tags sofort bauen, gebaut und eingespielt (`fe52c95`). 7.2 bleibt offen (AP 3.9 in Stufe 3b, nie begonnen) |
| S3-B2 | Zwei Folgen enden mit `kodieren_fehlgeschlagen`, schon vor P57 (16:57 UTC); die Dauer war gemessen, also scheitert die Prüfung „Codec ist mp3“: Datei heißt `.mp3`, enthält aber etwas anderes (vermutlich mp2 oder AAC). Eine davon ist später doch gebaut worden. Der `grund` ist ungenau | Behoben (`00bba92`): eigener Grund `kein_mp3`, kein neuer Versuch alle 6 h, nur bei geänderter Quelle oder „neu erzeugen“. Vertragszeile in `ha-websocket-v1.md` 14.2: Tobias' Ja 08.12., eingetragen; HA noch nicht eingespielt |
| S3-B3 | Abschalten mit dem Hauptknopf dauerte sehr lange, während Box 1 die Stücke der Kopien holte (07.12. abends). Analyse `analyse_abschalten.md` (F1 bis F6): Herunterfahren brach den Sync nicht ab, das Programmende wartete ohne Grenze auf Threads, Fristen summierten sich auf 90 s. | PL: Fehler im Bau. Behoben (`7519b1e`, Code-Review `review_code_abschalten.md` A-1 bis A-7): Abschalten bricht den Sync ab, danach startet keiner mehr, Dienst endet in höchstens etwa 30 s, `TimeoutStopSec=45`. Vertragsergänzung Grund `herunterfahren` (`core-interface.md`): Tobias' Ja 08.12., eingetragen. Prüfen am Pi: Journal des alten Abschaltens, dann neu einspielen und Abschalten während eines Syncs. **Journal 08.12.:** Der Sync war beim Abschalten schon fertig (19:25:42); `tobiboxd` stoppte in 6,6 s. Die Wartezeit (Knopf 19:28:54, Ende 19:31:06) kam von zwei anderen Diensten mit je 90 s Frist: `mpd.service` hing nach `player: played …` und wurde nach 90 s getötet; `dphys-swapfile` (swapoff auf der SD-Karte) ebenso. Von Hand stoppt MPD beim Spielen in ~3 s; vermutlich Konkurrenz um die SD-Karte (MPD-Datenbank nach dem Einlesen, swapoff). `7519b1e` bleibt richtig (Abschalten während eines Syncs), traf aber diesmal nicht zu. Abhilfe: Drop-ins `TimeoutStopSec=10` für `mpd` und `dphys-swapfile` (MPD hat kein `state_file`, nichts geht verloren). |
| S3-B4 | Tobie aufgelegt (08.12., 13:23 UTC), Start spürbar verzögert, während der QNAP die Originale taggt und Box 1 dauernd synct. Journal: `session spielt` sofort, aber `abspielen gesendet` erst 4,6 s bzw. 9,6 s später, jeweils direkt nach `zeiger_gespeichert`; `pausieren_fertig` brauchte 3 s. Der Abspielbefehl wartet also auf das Speichern des Zeigers (`resume.json`), und das Speichern auf die ausgelastete SD-Karte (Sync schreibt, MPD liest ein, Dauern gelesen). Zusätzlich bricht jede neue Auswahl-Revision von HA den Sync ab (`holen_abbrechen`, `auswahl_neu`), solange sich Originale ändern. | Offen. Zuerst Analyse (Agent): Reihenfolge Speichern vor Abspielen, Schreiben mit `fsync` im Befehlsweg; Ziel: Abspielen wartet nie auf die SD-Karte. Prüfen nach dem Taggen, ob der Start ohne laufenden Sync wieder unter 10 s liegt (Schritt 4). |
