# Start mit Polster: Abnahme P1-A an Box 1

Stand 09.12. · Grundlage: `docs/designs/start-polster.md` Abschnitte 4 und 5, `docs/designs/box-software.md` 987 (Ring, geändert 09.12.) · Code: P1 `9f9b71f`, Ring `d1c120e`.
Ablauf wie immer: ein Schritt im Chat, Tobias meldet, dann der nächste. Netz: Handy-Hotspot.

| Nr. | Schritt | Erwartung | Ergebnis |
|---|---|---|---|
| 1 | Box 1 aktualisieren (`git pull`, `sudo deploy/pi/install.sh`) | Dienst „bereit“, kein ERROR | |
| 2 | Ring: Tobie auflegen, nach 15 s „vor“ innerhalb der Folge, Pause und weiter, abheben und wieder auflegen | hell beim Auflegen, kein Hellwerden bei „vor“ in derselben Folge, hell nach Pause, hell nach Wiederauflegen | |
| 3 | Start mit Polster: Test-Karte einer Ordner-Folge mit kurzen Tracks zuordnen, die nicht auf der Box liegt; auflegen | Holen-Ton, Journal `polster_wartet` mit wachsendem Wert, Start erst ab 45 s Polster, unter 30 s | |
| 4 | Stille Lücke: dieselbe Folge weiterhören, bis ein Track kurz fehlt | kein Ton, Ring „spielt“; kommt der Track in 5 s, geht es ohne Pause weiter; Zeit „Datei da“ bis `teil_geladen` unter 4 s | |
| 5 | Laute Lücke (wenn sie vorkommt) | Ton nach 5 s, Ring „lädt“, weiter erst mit 45 s Polster | |
| 6 | Halbe Folge ohne Netz: Hotspot aus, Tobie einer halb geholten Folge auflegen | Start sofort, ohne 5 s Warten | |

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
