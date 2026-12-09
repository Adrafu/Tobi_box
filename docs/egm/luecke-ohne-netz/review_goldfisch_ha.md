# Goldfisch-Review „Lücke ohne Netz“: Home Assistant und Verträge

Prüfer: Goldfisch (frisch, nur Entwurf Rev. 1 und die genannten Dateien). Schwerpunkt: Abschnitte 6 und 7 und alles, was HA sieht.
Pfade: `homeassistant/custom_components/tobibox/frontend/` kurz `fe/`; `box/src/tobibox/` kurz `box/`.

## Kurzfassung

Die Richtung stimmt, `figur_liegt` ist ein kleiner, sauberer Schritt. Offen sind vor allem: (1) die Behauptung „ältere HA: kein Bruch“ stimmt nur halb, die alte HA sagt dann etwas Falsches; (2) der Grund `luecke` ist als Vertragsänderung nicht vollständig beschrieben (Versionsregel, `serie_id`/`folge`, Beschreibung von `still`); (3) die Satztabelle in 6 deckt nicht alle Kombinationen ab und hat Lücken im Wortlaut; (4) der Satz „Es geht weiter“ verspricht mehr, als die Box am Akku hält.

## Befunde

**GH-1 (hoch) Ältere HA mit neuer Box zeigt einen falschen Satz, nicht nur den „alten“.**
Beleg: Entwurf 6 („Kein Bruch“); `fe/texte.js:746` (`STILL_SAETZE[grund]` unbekannt → Zweig fällt durch), `texte.js:770-773` (`bereit`: „Es liegt kein Tobie auf.“); Kommentar `texte.js:713`.
Im stillen Warten ist `zustand` = `beendet`. Eine ältere HA kennt `luecke` nicht und sagt „Box 1 ist bereit. Es liegt kein Tobie auf.“ Das stimmt nicht: Der Tobie liegt, die Box wartet auf den Rest. Das ist kein Absturz, aber genau die Fehlinformation, die L3 beheben soll, und sie trifft den Hauptfall (Eltern schauen nach, warum die Box nicht weiterspielt).
Vorschlag: Im Entwurf ehrlich als „falscher, aber harmloser Satz bis zum HA-Update“ festhalten. Einspiel-Reihenfolge **HA zuerst, dann Box** festlegen (neue HA mit alter Box ist harmlos, siehe GH-6). Das ist die Umkehrung der Regel „Box zuerst, dann HA“ bei `boxkopie` (`mqtt-v1.md` 3.3, Zeile `box_faehig`); im Entwurf ausdrücklich begründen.

**GH-2 (mittel) Versionsregel: ein neuer Wert eines vorhandenen Felds ist in Abschnitt 8 nicht gedeckt.**
Beleg: `mqtt-v1.md` 1093-1110 (ohne Erhöhung: neue optionale Felder, neue `art`-Werte, neue Entitäten, Themen; „Wertebereich geändert“ → Erhöhung von `v`). Für `box_faehig` steht ausdrücklich „Empfänger ignorieren unbekannte Werte“ (`mqtt-v1.md` 3.3, Tabelle); für `still.grund` steht das nicht.
Entwurf 7 sagt nur „Abschnitt 8 (optionale Felder, `v` bleibt)“.
Vorschlag: In Abschnitt 8 einen Satz „Neu zugesichert (Lücke ohne Netz): ein Empfänger behandelt einen unbekannten `still.grund` wie fehlendes `still`“ aufnehmen und in der `still`-Zeile begründen, warum `v` bleibt. Der Kommentar `texte.js:713` behauptet das schon; der Vertrag muss es tragen.

**GH-3 (mittel) `serie_id`/`folge` für `luecke` widersprechen Vertrag und Code.**
Beleg: Entwurf 4.2 (`still` = `{"grund": "luecke", "serie_id", "folge"}`); `box/session.py:230-236` (`still_info`: nur bei `fehlt`); `box/status.py` (`z.still == "fehlt"`); `mqtt-v1.md:212` („nur bei `fehlt`“); `core-interface.md:402` (Literal und `still_serie` „nur bei `still="fehlt"`“); `fe/seiten/geraete.js:195` (`stillSerie` nur bei `fehlt`).
Der Entwurf lässt offen, ob `luecke` diese Felder trägt; 7 nennt es nicht. HA braucht sie nicht: Der Serienname kommt aus `status.serie` (Box meldet im Warten am Ende die Serie).
Vorschlag: Festlegen „bei `luecke` nur `grund`, ohne `serie_id`/`folge`“, in 4.2 korrigieren, in 7 nennen (`mqtt-v1` 3.3, `core-interface` 12.1, `ZustandMelden.still` Literal). Danach `still_info` unverändert bis auf den Literal.

**GH-4 (mittel) Satz für `luecke` ohne Rückfall, wenn der Serienname fehlt.**
Beleg: Entwurf 6, Zeile 1; `texte.js:747-750` (nur `fehlt` hat `still_fehlt_ohne_serie`); Vorbild Ü3-B12 (`texte.test.mjs` ~140-146, „pausiert ohne Serie, keine leeren Anführungszeichen“).
Bleibt `status.serie` leer (Serie nicht in der Bibliothek, Name unbekannt), käme „„“ ist noch nicht ganz auf der Box“.
Vorschlag: Variante ohne Serie („{Box}: Ein Hörspiel ist noch nicht ganz auf der Box. …“) in 6 und im Test aufnehmen.

**GH-5 (mittel) Satztabelle deckt nicht alle Kombinationen ab, Reihenfolge fehlt.**
Beleg: Entwurf 6 Tabelle; `texte.js:728-775` (Reihenfolge nie gemeldet → offline → still → spielt → pausiert → herunterfahren → bereit).
Unklar bleibt:
- `leer` ohne Feld `figur_liegt` (ältere Box): Zeile 4 („leer … wie heute“) und Zeile 5 („Feld fehlt → ‚ist bereit.‘“) widersprechen sich. Eine alte Box im Zustand `leer` verlöre ohne Not „Es liegt kein Tobie auf.“, und das war richtig. Bessere Regel: Feld fehlt → alter Satz bei `leer`, neutral nur bei `beendet`/`gehalten`/`unbekannt` (dort war der alte Satz oft falsch).
- `pausiert` ohne Serie mit `figur_liegt` wahr (z. B. nach beendetem Warten, `session.py:739`): „Box ist pausiert.“, nichts zum Tobie. Soll es bleiben? Dann sagen.
- `spielt`/`pausiert` mit `figur_liegt` falsch: Entwurf schweigt; ausdrücklich „unverändert“.
- `online` falsch/`null`: `figur_liegt` wird ignoriert (Wert ist alt); `herunterfahren`: Wächter `zustand !== 'herunterfahren'` muss auch für `luecke` gelten.
- Vorrang `still` (ohne_zuordnung, gesperrt, fehlt, luecke) vor `beendet`+`figur_liegt`: sagen.
- `lernmodus` wahr mit liegendem Tobie: „Ein Tobie liegt auf.“ ist wahr, aber nicht der Lernmodus-Tobie. Prüfen oder als bekannt vermerken.
- Akku-Warnung: Sie hängt an `lage` (`texte.js:777`), gilt also auch für `luecke`/neue `bereit`-Lagen; im Entwurf nennen, im Test belegen.
Vorschlag: Statt der Tabelle eine geordnete Liste „erste zutreffende Zeile“ plus Testmatrix (zustand × still × figur_liegt × online × Akku).

**GH-6 (mittel) Neue HA mit älterer Box.**
Beleg: Entwurf 6 (nur Zeile 5); `geraete.test.mjs:136`, `texte.test.mjs:154-167`.
Eine ältere Box sendet weder `figur_liegt` noch `luecke`; die neue HA zeigt „bereit.“ ohne Aussage. Das ist sicher, aber für `leer` eine Verschlechterung (GH-5). Im Entwurf als bewusste Entscheidung festhalten, die Tests anpassen.

**GH-7 (mittel) Wortlaut `luecke` verspricht zu viel und erklärt zu wenig.**
Beleg: Entwurf 6 „… noch nicht ganz auf der Box. Es geht weiter, sobald der Rest da ist.“; Gründe in 4.3 (`kein_platz`, `regel`, `akku_tiefstand` …).
- Bei `kein_platz` kommt der Rest nie von selbst; der Satz stimmt dann nicht.
- Er sagt nicht, was Eltern tun können oder müssen (Tobie liegen lassen, Box ins WLAN). „Ganz“ ist eine Wortwahl, die Eltern leicht überlesen.
- HA kennt `status.netz` und `status.sync` und könnte einen Nebentext ableiten („Die Box ist gerade nicht im WLAN.“).
Vorschlag: „{Box}: „{Serie}“ wartet auf den Rest. Der Tobie kann liegen bleiben.“ plus Nebentext aus `netz` (`offline` → „Die Box ist nicht im WLAN.“) und bei `kein_platz` ein eigener Satz (dafür bräuchte `still` ein Zusatzfeld; sonst als bekannte Grenze notieren).

**GH-8 (mittel) „Es geht weiter“ stimmt am Akku nur 10 Minuten.**
Beleg: Entwurf E6/R1; `box/idle.py:173-175` (`belegt`: stilles Warten zählt nicht), Entwurf 4.2 („ohne Strom geht die Box nach 10 min aus“).
Gerade im Hauptfall (unterwegs, ohne Netz, am Akku) schaltet die Box nach 10 min ab. HA zeigt dann „geht gerade aus“, danach „aus oder nicht im WLAN“. Das Lesezeichen bleibt, aber nach dem Einschalten startet der Tobie nicht von selbst (`kein_selbststart`), und die Box sagt wieder `bereit`/„Tobie liegt auf“. Das bleibt in HA unerklärt. Auch die Ansage F1 („dann geht es gleich weiter“) wird dort falsch.
Vorschlag: Nebentext bei `lader` ≠ wahr: „Am Akku schaltet sich die Box nach 10 Minuten aus.“ Prüfen, ob E6 an dieser Stelle gewollt ist (Entscheidung Tobias), und F1 anpassen.

**GH-9 (mittel) `figur_liegt` ist nicht in jedem Zustand „richtig“, und „wenn bekannt“ ist unklar.**
Beleg: `box/session.py:202-203` (`figur is not None`); `core-interface.md:1086` (Leser-Ausfall: Tobie „gilt weiter als liegend“); `box/core.py:108`; `box/status.py` (`als_dict`: ohne `ZustandMelden` nur `zustand` „leer“); `events.py:576` (Pflicht-bool).
- Leser unterbrochen: `figur_liegt` bleibt wahr, obwohl niemand das prüfen kann; HA zeigt „Tobie liegt auf“. Vertretbar, aber in 6 nennen.
- Dienst-Neustart mit liegendem Tobie: kurz falsch, bis der Leser meldet (CUJ 20); die Statusnachricht ist retained.
- Unbekannte/gesperrte Karte: `figur_liegt` muss wahr sein (Ring `still` verlangt es, `led.py:604`); als Test festschreiben.
- „immer wenn bekannt“ widerspricht „optional“: Der Kern kennt es immer. Vorschlag: „Box sendet das Feld immer, sobald ein `ZustandMelden` vorliegt; davor fehlt es.“

**GH-10 (mittel) Ausstieg aus dem stillen Warten muss `still` immer zurücksetzen.**
Beleg: Entwurf 4.2 (neues Flag `still_luecke`); `box/session.py:265` (`_TOBIE_AUS`), `session.py:230` (`still_info` liest nur `still_grund`).
Bleibt `still_luecke` nach Abheben, anderem Tobie, Lernmodus, „stumm“, `ZielHolen(laeuft)`, Herunterfahren oder Sitzungsende gesetzt, bleibt HA bei „wartet auf den Rest“. Vorschlag: Flag in `_TOBIE_AUS` und `_STILL_AUS` aufnehmen, Test „nach jedem Ausstieg `status.still` fehlt“. Prüfen, ob ein eigenes Flag oder `still_grund = "luecke"` besser passt (dann gäbe es eine Quelle der Wahrheit für Ring und Status).

**GH-11 (niedrig) Andere Stellen in HA, die der Entwurf nicht nennt.**
Beleg: `box/ha.py:174` und `mqtt-v1.md` 6.2: Sensor `zustand` zeigt im stillen Warten weiter „beendet“; Sensor `serie` („Läuft gerade“) zeigt die Serie. `fe/seiten/box.js:77` (Detailseite, „Läuft gerade“ nur bei spielt/pausiert, also leer); Technik-Seiten und altes Panel (`tobibox-panel.js`) werten `still` nicht aus.
Vorschlag: Im Entwurf stehen lassen „keine neue Entität, `zustand` bleibt `beendet`“ oder eine Entität `figur_liegt` (binary_sensor) bewusst in 6.2 aufnehmen. Dazu: Der Satz in `ha-oberflaeche.md` 5.1.1 (Tabelle `leer, beendet, gehalten, unbekannt`) wird mit geändert; die Box-Detailseite erbt ihn über `statusSatz`, das im Entwurf nicht steht.

**GH-12 (niedrig) Wortlaut „Tobie“ und „fertig“ in der Zeile `beendet`.**
Beleg: Entwurf 6, Zeile 2: „{Box} ist mit „{Serie}“ fertig. Der Tobie liegt noch.“; Entwurf 6 Achtung (bei `beendet` meldet die Box schon die nächste Folge).
„Mit der Serie fertig“ kann heißen, die ganze Serie sei durch; gemeint ist die Folge. „Der Tobie liegt noch“ klingt schief.
Vorschlag: „{Box}: Die Folge ist zu Ende. Der Tobie liegt noch auf.“ Das braucht keine Serie, also auch keinen Rückfall (GH-4), und umgeht die Folge-Falle.

**GH-13 (niedrig) Ansage F1: „mich“ und „Tobie“.**
Beleg: Entwurf 8, F1 („Lass mich liegen“).
Die Box spricht; „mich“ meint für ein Kind leicht die Box selbst. Der Begriff in den übrigen Ansagen ist „Tobie“ („Diesen Tobie kenne ich noch nicht.“, `core-interface.md:398`).
Vorschlag: „Der Rest kommt noch. Lass den Tobie liegen, dann geht es gleich weiter.“

**GH-14 (niedrig) Vertragsliste in 7 ist unvollständig.**
Beleg: Entwurf 7; `mqtt-v1.md` 12 (Änderungsvermerke), 187 (`zustand`: Bedeutung von `beendet` im Warten), 212 (`still`: „Liegt ein Tobie still“, „Holen läuft nicht“, „serie_id/folge nur bei fehlt“), 255 ff. (Beispiel), 6.2 (Entitäten); `core-interface.md:398` und :562 (Literal `TonSpielen`, Ton `luecke` mit Text), :402 (Literal `still`), Punkt 16 (Warten am Ende), `ZielHolen(ende)`-Gründe.
Vorschlag: 7 als Liste je Datei mit Zeile und neuem Text ausformulieren; `still` neu definieren („Tobie liegt, die Box spielt nicht, weil etwas fehlt oder unbekannt ist“); die Änderung der Reihenfolge `zustand=beendet` + `still` dokumentieren.

**GH-15 (niedrig) Statusmeldungen und Gehört.**
Beleg: Entwurf 4.1 (Speichern „luecke“), 9.
Neue Statuswerte (`figur_liegt`, `still`) lösen zusätzliche retained Meldungen aus (Mindestabstand 5 s gilt). Kein Problem, aber testen: Abheben/Auflegen ohne Zustandswechsel erzeugt genau eine Meldung. „Gehört“: Das stille Warten darf keine Hörzeit und kein `gespielt` erzeugen; als Test notieren.

**GH-16 (niedrig) Tests unvollständig benannt.**
Beleg: Entwurf 9 („Status: `figur_liegt` in allen Zuständen“).
Zusätzlich: `geraete.test.mjs` Karte mit `still: luecke` (Name aus `serie/get`, ohne Serie, Akku-Warnung, offline); `texte.test.mjs` Matrix aus GH-5; Test „HA mit unbekanntem Grund“ (GH-1, GH-2); `box/tests/unit/test_status.py` (`figur_liegt` und `luecke`); Vertragstest für `still_info` (GH-3).
