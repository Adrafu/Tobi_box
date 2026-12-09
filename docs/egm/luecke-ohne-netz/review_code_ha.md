# Code-Review HA (Lücke ohne Netz, N1) — frischer Reviewer

Geprüft: `git diff -- homeassistant/` (texte.js, seiten/geraete.js, 2 Testdateien) gegen Design 6, ha-oberflaeche 5.1.1, mqtt-v1 (3.3).
Tests: `node --test *.test.mjs` mit jsdom (TOBIBOX_JSDOM_DIR): 1032 von 1032 grün, 0 übersprungen.

## Befunde

- **CH-1 (niedrig)** `texte.js:~783`: `figur_liegt === null` wird wie „fehlt“ behandelt (Zeile 8). Der Vertrag kennt nur bool oder fehlt, also harmlos und defensiv; Design nennt `null` nicht. Vorschlag: so lassen, im Kommentar erwähnen.
- **CH-2 (niedrig)** `texte.js` (Lage 'bereit'): Ein anderer `zustand` als `beendet/gehalten/unbekannt/leer` (z. B. künftiger Wert) mit `figur_liegt: true` fällt auf Zeile 9 („Es liegt kein Tobie auf.“), obwohl ein Tobie liegt. Entspricht dem Wortlaut des Designs (Zeile 9 „sonst“), ist aber bei neuem Zustand falsch. Vorschlag: kein Handlungsbedarf, ggf. Test „unbekannter Zustand“ ergänzen.
- **CH-3 (niedrig)** Testlücke: keine Prüfung, dass `still.grund = luecke` bei `zustand: spielt/pausiert` vor Zeile 5 greift (Design: Zeile 3 vor 5). Code tut es (Reihenfolge stimmt); ein Einzeiler im Test würde das festhalten. Außerdem fehlt ein Test „Konfig-Hinweis bei luecke“ (Code greift, da `konfigWartet` am Ende für alle Lagen außer herunterfahren gilt).

Keine mittleren oder hohen Befunde.

## Was stimmt

- **Aufrufer:** `statusSatz` hat nur einen Aufrufer (`seiten/geraete.js:278`, `BoxStatus.daten`); Karte, Geräte-Liste und Box-Detailseite nutzen es darüber. `tobibox-panel.js` und `seiten/box.js` rufen es nicht auf (panel zeigt nur `akku_prozent`). `figur_liegt` und `netz` werden dort aus `st` durchgereicht; `stillSerie()` bleibt auf `fehlt` begrenzt, der Serienname bei `luecke` kommt aus `info.name` bzw. `st.serie.name`.
- **Reihenfolge:** nie gemeldet (1), offline (2, `figur_liegt` unbeachtet), `still` Grund `luecke`/andere (3/4, nicht bei `herunterfahren`), spielt/pausiert/herunterfahren (5), beendet+liegt (6), gehalten/unbekannt+liegt (7), fehlt-Feld (8), sonst (9). Entspricht Design 6 und 5.1.1.
- **Texte:** Anführungszeichen „…“, Platzhalter `{anzeige}`/`{serie}` und Satzbau wie bei `still_fehlt`/`still_fehlt_ohne_serie`; alle Sätze in `STATUS`, der Sperr-Test „jeder Satz steht in texte.js“ ist grün. Nebentext „Die Box ist gerade nicht im WLAN.“ nur bei `luecke` und `netz === 'offline'`, vor dem Akku.
- **Akku-Warnung / Konfig-Hinweis / offline / herunterfahren:** unverändert und wirksam: Warnung ersetzt den letzten Nebentext (Akku) und bleibt bei `luecke` und den neuen Bereit-Sätzen; offline und herunterfahren ohne Warnung; Konfig-Hinweis hängt weiter hinten an; `herunterfahren` schlägt `luecke`.
- **Tests nicht nur grün gemacht:** Der alte Test „leer, beendet, gehalten, unbekannt sind bereit“ war durch das neue Verhalten (Zeilen 6 bis 8) tatsächlich überholt und wurde fachlich ersetzt (Zeile 9 für `leer`/`false`, `leer` mit `true` bleibt Zeile 9). Neue Tests prüfen Zeilen 2, 3, 6 bis 9, ältere Box, unbekannten Grund, Akku-Warnung, `herunterfahren` und die DOM-Karte. Keine abgeschwächten Assertions gefunden.
