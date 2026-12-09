# Start mit Polster: Abnahme P1-A an Box 1

Stand 09.12. · Grundlage: `docs/designs/start-polster.md` Abschnitte 4 und 5, `docs/designs/box-software.md` 987 (Ring, geändert 09.12.) · Code: P1 `9f9b71f`, Ring `d1c120e`.
Ablauf wie immer: ein Schritt im Chat, Tobias meldet, dann der nächste. Netz: Handy-Hotspot.

| Nr. | Schritt | Erwartung | Ergebnis |
|---|---|---|---|
| 1 | Box 1 aktualisieren (`git pull`, `sudo deploy/pi/install.sh`) | Dienst „bereit“, kein ERROR | 09.12., 14:04 (Hotspot): `install.sh` ohne Fehler, `bereit` `ok`, kein ERROR. **Bestanden** |
| 2 | Ring: Tobie auflegen, nach 15 s „vor“ innerhalb der Folge, Pause und weiter, abheben und wieder auflegen | hell beim Auflegen, kein Hellwerden bei „vor“ in derselben Folge, hell nach Pause, hell nach Wiederauflegen | 09.12., Box 1 ohne Ring, geprüft über die Ring-Zeilen im Journal (Test-Karte, Serie Sesamstraße): Auflegen `laeuft`; „vor“ sprang in die nächste Folge (erste Folge ist eine Einzeldatei), helles Atmen begann neu (Glühen 10 s nach „vor“); Pause und weiter `pause`, `laeuft`, nach 10 s `laeuft_gluehen`; automatischer Trackwechsel in derselben Folge ohne neue Ring-Zeile (bleibt Glühen); Abheben `pause`, Wiederauflegen `aufwachen`, `laeuft`. **Bestanden** |
| 3 | Start mit Polster: Test-Karte einer Serie zuordnen, die nicht auf der Box liegt; auflegen | Holen-Ton, Ring „lädt“, Start sobald das Polster da ist, unter 30 s | 09.12., Hotspot, Serie Ostwind: Holen-Ton gleich am Anfang (Tobias), Ring `laedt`; Ziel-Sync sofort (laufender Sync abgebrochen). Track #02 (5,8 MB, rund 6 min) fertig nach 17,1 s, `teil_geladen` 0,65 s später, Start nach 17,8 s (Tobias: etwa 15 s). Keine Zeile `polster_wartet`: der erste Track deckt die 45 s schon allein, das erste Neulesen fand das Polster erfüllt. Die Wartezeit ist reine Holzeit eines Tracks (etwa 0,5 MB/s, 12 s je Track). **Bestanden** |
| 4 | Laute Lücke: neue Serie, gleich nach dem Start ans Track-Ende springen (Hilfsbefehl `ende 2`), der nächste Track ist noch nicht da | nach 5 s Holen-Ton, Ring `laedt`; weiter, sobald der Track da ist | 09.12., Hotspot, „Die drei ??? Kids“, Folge „Radio Rocky Beach“ (Serie nicht auf der Box): Start nach 22,6 s; nach `ende 2` `medien_warten` `am_ende`, Ring bleibt `laeuft`, 5,1 s später `laedt` und Holen-Ton (Tobias: wie geplant); nächster Track da nach 16,8 s Lücke, sofort weiter. **Bestanden** |
| 5 | Stille Lücke: nach dem Weiterspielen ans Ende springen, aber mit mehr Rest (`ende 8`), so dass der nächste Track in unter 5 s kommt | kein Ton, Ring bleibt `laeuft`/`laeuft_gluehen`, Ton geht ohne Pause weiter; Zeit „Datei da“ bis `teil_geladen` unter 4 s | 09.12., andere Folge derselben Serie, `ende 15` gleich nach dem Start: `am_ende` 15:38:44,4, nächster Track `teil_geladen` 15:38:48,3 (Lücke 4,0 s), kein Ton, Ring bleibt `laeuft_gluehen`, sofort weiter (Tobias: wie geplant). **Bestanden**  |
| 6 | „Vor“ auf einen Track, der noch fehlt | Holen-Ton sofort, Ring `laedt` | 09.12., „Die drei !!!“, eine Folge nicht auf der Box: Start nach 27,4 s; „vor“ 4,5 s nach dem Start auf den fehlenden Track 2: `am_ende`, Ring `laedt` nach 0,08 s, Holen-Ton sofort (Tobias); Track da, weiter nach 17,3 s. **Bestanden** |
| 7 | Halbe Folge ohne Netz: Hotspot aus, Tobie einer halb geholten Folge auflegen | Start sofort, ohne 5 s Warten | |

**Messung „Datei fertig“ bis `teil_geladen`** (Änderungszeit der Datei auf der Box gegen Journal, 11 Tracks aus Schritt 4 und 5): 0,55 bis 1,91 s, meist um 0,6 s. Grenze 4 s eingehalten.

Hinweis zu 4 bis 6: Die Tracks sind rund 6 min lang, über den Hotspot kommt ein Track in etwa 12 s. Von selbst entsteht darum keine Lücke; der Hilfsbefehl `ende <s>` springt mit MPD direkt auf `<s>` Sekunden vor das Ende des laufenden Tracks.

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
| P1A-B1 | Liste NAS gegen Box: „Ostwind“ erscheint mit 2 fehlenden Einträgen, obwohl „Pferde verstehen mit Ostwind“ auf der Box liegt; vermutlich ein zweiter Ordner mit fast gleichem Namen auf dem NAS (Schreibweise, Leerzeichen, Unicode). Nicht Teil von Start mit Polster. | später ansehen |
