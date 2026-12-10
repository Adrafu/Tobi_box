# Nachtbericht 09./10.12.

Was die Projektleitung über Nacht ohne Tobias erledigt hat, und wo Tobias gebraucht wird. Nichts wurde eingespielt; nichts in HA, am Pi oder am NAS getan.

## Erledigt (alles committet und gepusht)

| Commit | Was |
|---|---|
| 90af3fa | Lücke ohne Netz: Design angenommen (Rev. 2), `docs/designs/luecke-ohne-netz.md` |
| 001deeb | N0 Verträge: `mqtt-v1` (`figur_liegt`, `still.grund = luecke`, unbekannter Grund = kein `still`), `core-interface` (stilles Warten, Gründe, Wiedereintritt, Ton `luecke`), W1 Rev. 7, HA 5.1.1; Abnahme N3 vorbereitet |
| 66d9974 | N1 HA: neue Sätze der Status-Karte (Lücke, Folge zu Ende mit liegendem Tobie, „Ein Tobie liegt auf“); Code-Review sauber (3 niedrige Befunde) |
| f9d54c9 | N2 Box: stilles Warten an Lücken ohne Holen, Wiedereintritt nach Abheben, 30 min wach am Akku, Wiederholung alle 5 min mit Netz, Ton `luecke`; Code-Review mit 1 hohem Befund (Wiedereintritt bei laufendem Holen sprang nach 2 min doch über die Lücke), behoben. Suite 4728 grün |
| 9ad69a0 | S3-B9: Eine Ziel-Anfrage kurz nach dem Start, bevor die Auswahl da ist, wird vorgemerkt statt verworfen |
| 3d89eb4 | Start mit Polster P3: Box spielt Ordner-Kopien (Art `tracks`), Zeiger immer im Original, auch für Einzeldatei-Kopien. Code-Review ohne blockierenden Befund, 5 niedrige behoben. Suite 4814 grün |

## Wo ich Tobias brauche

1. **HA einspielen** (Stand `3d89eb4` oder neuer, über das HA-Terminal von GitHub), danach HA-Neustart mit deinem Ja. Zuerst HA, dann die Box (Design Lücke ohne Netz, E8).
2. **Box 1 aktualisieren** und **Abnahme N3** (`docs/egm/luecke-ohne-netz/abnahme_n3.md`, 11 Schritte, Schritt für Schritt im Chat). Darin auch der Pegel-Test der Lautheit (Schritt 11).
3. **Ton `luecke` anhören:** Die Melodie ist ein synthetischer Platzhalter, die Ansage „Hier geht es gleich weiter.“ ist mit piper gesprochen (`box/sounds/luecke.wav`, `box/sounds/sprache/luecke.wav`).
4. **Messung F3a** vom Pi schicken (Befehl unten); sie ist Voraussetzung für P2 (Ordner-Kopie in HA).
5. **Drei Vertragsklärungen zu P3** (nur Wortlaut, kein neues Verhalten; brauchen dein Ja, weil Verträge):
   - `core-interface.md` 3.8: Feld `Serie.original_tracks` ergänzen (Namen des lokalen Originals, für die Prüfung „Name weicht ab“).
   - `start-polster.md` 6.3/6.4: Feld `quell_track` nachtragen (steht im Vertrag, fehlt im Design).
   - `data-model.md` 5 und Design 6.2: „`quell_track` steigt nie“ heißt richtig „**fällt** nie“ (das Beispiel steigt von 0 auf 1); HA prüft beim Bau (P2) genauso.
6. **Frage zu S3-B9:** Soll beim Auflegen gleich nach dem Start die Ansage „noch nicht auf der Box“ kommen? Heute kommt keine, nach dem Neustart startet ohnehin nichts von selbst.

F3a-Befehl auf dem Pi:

```
cd ~/Tobi_box && git pull && cd box && sudo -u tobibox /opt/tobibox/venv/bin/python tools/messung_erste_tracks.py --config /opt/tobibox/config/tobibox.toml --f3a
```

## Entscheidungen der Projektleitung über Nacht

- Code-Review Box (CB-1 bis CB-7): `docs/egm/luecke-ohne-netz/resolve.md`. Darunter: `nicht_eingerichtet` zählt als „kommt nie“; „Zurück“ nach Wiedereintritt spielt die Folge von vorn.
- Code-Review P3 (CP-1 bis CP-5): Box nimmt Folgen mit unbekannter oder kaputter `stuecke.json` aus der Kopie und holt das Original.
- Bei „kommt nie“ nach Wiedereintritt endet die Box jetzt wie an einem Folgenende (Zeiger auf der nächsten vorhandenen Folge, Hauptknopf spielt), statt sofort weiterzuspielen.

## Danach

P2 (HA Ordner-Kopie) nach F3a, Probebau F3b mit Tobias, P4 (Abnahme). Befund P1A-B1 (Ostwind auf dem NAS) bei Gelegenheit am Pi. Hardware bleibt im Backlog.
