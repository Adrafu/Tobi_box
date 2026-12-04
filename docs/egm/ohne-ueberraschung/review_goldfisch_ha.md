# Review Goldfisch HA, Verträge, Migration: „Ohne Überraschung“ (Rev. 1)

Geprüft: `design_draft.md` Abschnitte 3 (P7), 6, 7, 9 (R3), 10 (Zeilenangaben `D:` beziehen sich darauf), dazu `fakten.md` Abschnitt 5 gegen den HA-Code
(`homeassistant/custom_components/tobibox/`), die Verträge und die Designs `auswahl-je-box.md`, `ha-oberflaeche.md`.
Schweregrade: blockierend (so nicht baubar oder führt zu falschem Verhalten), wichtig (Lücke oder Fehler, vor dem Bau klären), klein.

Vorab eine Klarstellung, die mehrere Befunde betrifft: Die Seite, die Eltern sehen, ist `frontend/tobibox-app.js` mit `frontend/seiten/*.js` und
`frontend/texte.js` (`__init__.py:33-36`). Die „alte Komponente“ `frontend/tobibox-panel.js` wird nur noch ausgeliefert (`tests/test_init.py:40`), nirgends
eingebettet (README behauptet „eingebettet in Technik“, `homeassistant/README.md:204`; im Code findet sich kein Verweis außer in Tests). Banner, Knopf
„Überraschungs-Serie anlegen“, Marke „Überraschung“ und die beiden Papierkorb-Warnungen stehen **nur in `tobibox-panel.js`** (Zeilen 474-478, 549, 558, 578,
753, 1250-1253, 1261, 1626-1629).

---

## OH1 (blockierend) Abschnitt 6.3 beschreibt die tote Seite und enthält einen falschen Text

- **D:122-127.** „Entfällt: Banner, Knopf, Marke … Neue Texte: Papierkorb eines Tobies … / Verschieben der Folge eines Folgen-Tobies …“. Die Vorlage ist
  `fakten.md:229-237`, und die zeigt auf `tobibox-panel.js`, die tote Komponente.
- **Falsch zugeordnet:**
  - `tobibox-panel.js:558` („Tobie spielt jetzt die Überraschung, bis die Folge zurück ist“) ist der Hinweis nach **`folge/delete`** (Papierkorb, Funktion
    `folgeLoeschen`), nicht nach Verschieben. `fakten.md:235` nennt es „nach Verschieben“; der Entwurf übernimmt den Fehler.
  - **`folge/verschieben` schreibt die Zuordnung um** (`ha-websocket-v1.md:755-766`, `media.py` Verschieben): Der Folgen-Tobie folgt der Folge. Der Satz
    „Dieser Tobie findet seine Folge dann nicht mehr, bis sie zurück ist“ wäre beim Verschieben **falsch**. Der echte Verschieben-Dialog
    (`texte.js:1058-1061`, `SERIE.verschieben.tobies`) sagt richtig „spielt sie danach weiter, beginnt aber von vorn“ und braucht keine Änderung.
  - „Papierkorb eines Tobies“ gibt es nicht. Gemeint sind Papierkorb einer **Folge** oder **Serie**, auf die Tobies zeigen (`panel.js:549`, `:578`).
    „Die Box kennt diesen Tobie danach nicht mehr“ (`D:126`) ist ebenfalls falsch: Die Zuordnung **bleibt** (`ha-websocket-v1.md:694`, 651); die Box kennt
    den Tobie, hat aber das Hörspiel nicht (`still` `fehlt`).
- **In der echten Seite** sagen die Texte schon etwas Passendes und müssen nicht neu geschrieben werden: `texte.js:1071-1076` („N Tobies spielen dann
  nichts mehr: …“) und `texte.js:341-345` („Diesen Tobie vergessen“: „spielt dann nichts mehr … erscheint er … als neuer Tobie“). Sie waren bisher sogar
  falsch (die Box spielte die Überraschung) und stimmen nach dem Umbau.
- **Vorschlag:**
  1. 6.3 neu fassen: Tabelle „Stelle, Datei:Zeile, Aktion“ für die **echte** Seite. Zu ändern sind dort nur `texte.js:100` und `:128` (Fehlertexte),
     `texte.js:1193` und `:1196` (`grund.immer`, `plakette.immer`), `serie.js:231-239, 312, 384, 567`, `technik.js:278`, `tobies.js:357`, `online.js:50`.
  2. Die zwei „Neuen Texte“ streichen. Als Ersatz höchstens: `SERIE.papierkorb.tobies` ergänzen um „… bis es zurück ist“ (optional).
  3. **Entscheiden, was mit `tobibox-panel.js` geschieht** (löschen, oder nur die Überraschungs-Stellen entfernen). Daran hängen `panel.test.mjs`,
     `panel_quiet.test.mjs`, `mock-hass.mjs`. Im Entwurf steht dazu nichts; ein Agent würde sonst totes Verhalten pflegen.
  4. `fakten.md:235` berichtigen.

## OH2 (wichtig) P7 „so passt jede Reihenfolge“ stimmt nicht: neues HA mit alter Box zerstört die Überraschung sofort, nicht erst bei Ü3

- **D:42-43, D:161 (R3), D:171.** R3 sagt nur „alte Box spielt bei unbekannten Tobies den Fehlerton“. Der Auslöser ist aber früher: Das neue HA schickt `immer`
  nicht mehr (`auswahl.py:179-181`). Die Überraschungs-Serie (HA: gewöhnliche Serie ohne Häkchen, Alter, Neu-Datum) fällt aus der Auswahl und die **alte Box
  löscht sie bei ihrem nächsten Sync** (Abgewähltes). Danach gilt auf ihr `ueberraschung_fehlt` für jeden unbekannten Tobie **und** für jeden Rückfall
  (`serie_fehlt`, `folge_fehlt`). Das passiert ohne dass Tobias etwas löscht.
- Lücken in der Reihenfolge `D:171` („Box einspielen, dann Ü-2“):
  - Es gibt **zwei** Boxen. Box 2 ist laut `CLAUDE.md` bei Ladeschutz noch offen und könnte später folgen. Steht Box 2 beim HA-Einspielen noch auf alter
    Software, gilt der Fall oben für Box 2.
  - Neue Box mit **altem** HA (Fenster zwischen Ü-1 und Ü-2): harmlos für den Betrieb (die Box liest `immer` weiter, P7), aber das alte HA sagt in den
    Dialogen noch „bis zur Wiederherstellung die Überraschung“ und bei fehlender Überraschung das Banner. Nur Anzeige; im Entwurf nicht erwähnt.
  - **Drei Zeitpunkte für das Löschen:** `D:29-30` „nach dem Bau“, `D:130` „nach dem Einspielen von Box und HA“, `D:169` „nach Abnahme Ü-3 am Pi“. Zwischen
    HA-Einspielen und Löschen liegt die Überraschung als gewöhnliche Serie in HA (sichtbar in Bibliothek und, wenn die Filter entfallen, auch in der Zielwahl
    für alle), ist aber nicht mehr in der Auswahl.
- **Vorschlag:**
  1. In P7 ehrlich schreiben: „Reihenfolge Box vor HA ist **Pflicht**, nicht nur Vorsicht: ein HA ohne `immer` entzieht der alten Box die Überraschung.“
  2. Bedingung für Ü-2: **beide** Boxen laufen mit Ü-1 (nachprüfbar am `status`-Feld der Softwareversion bzw. `box_faehig`; falls nicht vorhanden, ein
     neuer Wert in `box_faehig`, additiv).
  3. Ein einziger Zeitpunkt für Ü3 (Vorschlag: nach Ü-3, wenn beide Boxen ohne Überraschung gehört wurden).
  4. Während des Fensters „HA neu, Serie noch da“ die `typ`-Filter in der Zielwahl **nicht** entfernen (siehe OH4), sonst legen Nicht-Administratoren
     Folgen in die Überraschung.

## OH3 (wichtig) Eine leere Auswahl wird nie veröffentlicht: die Box behält dann den alten Stand mit `immer`

- **D:113 „Stufe `immer` entfällt“.** Bisher war die Auswahl durch die Überraschung nie leer. `auswahl.py:746-749`: „eine leere Auswahl wird nie
  veröffentlicht … der alte Stand bleibt“. Dahinter steht `mqtt-v1.md:660-662`: Eine Nachricht ohne gültigen Eintrag ist für die Box ungültig; „eine leere oder
  fehlende Nachricht ändert nichts“.
- **Folgen** ohne Tobie-Zuordnung, Häkchen, Alter und Neu-Eintrag (zum Beispiel jemand löst die letzte Zuordnung und setzt die Häkchen zurück, oder
  Neuinstallation):
  - Die Box behält die zuletzt veröffentlichte Auswahl, also auch die alte Überraschung mit Grund `immer`, und löscht nichts mehr.
  - HA zeigt in „Auf den Boxen“ weiter `zusammenfassung()` des alten Stands (`auswahl.py:836-850`, `anzahl`, `bytes` aus `veroeffentlicht`), nicht „Noch keine
    Auswahl“ (`texte.js:1199` `summe_leer`). B7 (`geraete.js:653-686`) zeigt dann „alles auf der Box“ für einen Plan, den es nicht mehr gibt.
- Im Normalfall ist die Auswahl nicht leer (es gibt Tobies), darum „wichtig“ und nicht blockierend. Es ist aber eine neue Randlage, die der Entwurf nicht kennt.
- **Vorschlag:** In 6.1 festlegen: Eine leere Auswahl wird als eigener Zustand behandelt, entweder (a) Vertragsänderung: eine **leere Liste mit
  `eintraege: []`** ist gültig und leert die Auswahl (Box löscht dann alles Abgewählte, mit der Löschgrenze und Bestätigung wie sonst), oder (b) HA zeigt bei
  leerer Rechnung „Keine Einträge in der Auswahl“, statt den alten Stand zu melden. Mit Tobias entscheiden; (a) ändert `mqtt-v1.md` 3.9 und `parse_auswahl`
  und gehört dann in Abschnitt 7.

## OH4 (wichtig) `typ` muss in HA gelesen, geschrieben und ausgegeben werden bleiben; die `typ`-Ausnahmen in `auswahl.py` sind nicht erfasst

- **D:42, D:117, D:124, D:112-113.** Der Entwurf sagt: `serie/create` ohne `typ`, Filter entfallen, Stufe `immer` entfällt. Er sagt nicht, was HA mit
  einer **vorhandenen** Serie `typ="ueberraschung"` bis Ü3 tut, und nennt `auswahl.py:200, 208, 225, 233, 244` nicht.
- **Gefahren:**
  - `media.py:257` und `:985` akzeptieren nur `normal` oder `ueberraschung`. Wird dort auf `normal` verengt, gilt die Serie als ungültig und
    `media.py:977-995` **schreibt `typ` still auf `normal` um** (`serie_json_ungueltig_repariert`). Das ist vielleicht gewünscht, aber es ändert die Datei
    auf dem NAS, die die alte Box (Box 2) noch liest. Ausdrücklich festlegen.
  - **Das Feld `typ` in der Ausgabe** (`ha-websocket-v1.md:450`; `media.py:143, 706`) darf nicht verschwinden: `serie.js:239, 317, 322` und `online.js:51`
    **verlangen** `s.typ === 'normal'` (Menüs „Dateien“, „Zusammenführen“, „Online suchen“). Fehlt das Feld, verschwinden diese Menüpunkte für alle Serien.
    Ebenso `eingang.py:1115`, `neu_einsortieren.py:360`, `online.py:1037, 1738, 1787, 2239`, `media.py:1603`.
  - `auswahl.py:200, 208` (Stufe `tobie`), `:225` (`haekchen`), `:233` (`alter`), `:244` (`neu`) schließen `typ == "ueberraschung"` aus. Bleiben sie nach
    Wegfall von `immer` stehen, kommt eine Überraschungs-Serie, auf die ein Tobie zeigt (siehe OH5), **nie** in die Auswahl; entfernt man sie, kommt sie über
    `alter` (AF-6 erlaubt `alter_hand` auch dort, `serie.test.mjs:1096-1112`) wieder hinein.
- **Vorschlag:** In 6.1/6.2 festhalten: (1) `typ` bleibt Pflichtfeld in `serie.json`, wird weiter mit `normal` geschrieben (die alte Box verlangt es) und
  bleibt in `serien/list`, `serie/get` unverändert; (2) HA liest `ueberraschung` und **behandelt es in jeder Logik wie `normal`** (die vier Ausnahmen in
  `auswahl.py` entfernen, die Prüfungen `!= "normal"` in `eingang.py`, `online.py` usw. weiter erlauben oder ausdrücklich lassen: Entscheidung nötig);
  (3) die Filter in Zielwahl, Suche, Technik erst mit Ü3 entfernen oder, einfacher, gleich entfernen und die Folge-Verschiebung in die Überraschung bleibt
  durch den Wegfall der Admin-Sperre für alle offen (bewusst entscheiden).

## OH5 (wichtig) Bestehende Zuordnungen auf die Überraschung und der Löschschritt Ü3

- **D:29-30, D:129-131.** Eine Zuordnung `ziel.serie = Überraschung` kann es trotz des Verbots in `hub.py:879-893` geben:
  - Administratoren dürfen Folgen in die Überraschung verschieben (`media.py:1508-1509`, G23). **Verschieben schreibt dabei die Zuordnungen der betroffenen
    Folgen-Tobies um** (`ha-websocket-v1.md:763`); sie zeigen dann auf die Überraschung. Das Verbot in `hub.py` greift bei `zuordnung/set`, nicht dort.
  - Hochladen mit `serie_id` = Überraschung (`ha-websocket-v1.md:2198`, 2747: „Befüllen, D4“).
- **Folge für Ü3:** Beim Löschen der Serie in HA kommt (richtig) die Rückfrage „N Tobies zeigen darauf“ (`media.py` Papierkorb). Die Zuordnungen **bleiben**
  (`ha-websocket-v1.md:694`); die Tobies stehen danach auf `still` `fehlt` und `ZielHolen` findet nichts: Dauer-Schweigen mit der Ansage „noch nicht auf der Box“.
- **Vorschlag:** In 6.4 den Löschschritt als **Checkliste** schreiben: (1) in HA prüfen, ob Tobies auf die Überraschung zeigen (Dialog); wenn ja, diese
  Tobies vorher umhängen oder lösen; (2) erst dann in den Papierkorb; (3) danach wird die Überraschung nicht aus dem Papierkorb zurückgeholt (Wiederherstellen
  funktioniert technisch weiter und legt eine gewöhnliche Serie hin, P7).
  Ein Prüfschritt „gibt es eine Zuordnung auf die Überraschung?“ gehört in Ü-3.

## OH6 (wichtig) Abschnitt 7 „Änderungen an Verträgen“ ist unvollständig; zwei Entfernungen sind nicht additiv

- **D:133-143.** Nach `grep` stehen in den Verträgen die Überraschung oder `immer` an diesen Stellen (Auswahl, die der Entwurf nicht nennt):
  - `ha-websocket-v1.md`: `:15` (Fähigkeiten, Fehlercodes), `:110` und `:254`, `:318` (Admin-Ausnahme), `:450` (`typ`), **`:527` (`serien/list`-Feld `ueberraschung`
    mit „Seite bietet Anlegen“)**, `:583` (`serie/create.typ`), `:592`, `:651` (`betroffene_tobies`), **`:694-697` (`serie/delete`-Antwort `ueberraschung`)**,
    `:735`, `:769`, `:956` (`neue_tobies/verwerfen`), `:1008`, **`:1049`** (`zuordnung/remove`: „spielt die Überraschung und meldet ihn beim nächsten Auflegen“),
    `:1068`, `:1558`, `:1599`, `:1733`, `:1898` (Befehl 67), `:2198`, `:2412`, `:2471`, `:2480`, `:2509`, `:2747`, `:2768`, `:3127` (`auswahl_grund`), `:3431`, `:3439`.
    Der Entwurf nennt `serie/create`, zwei Fehlercodes und `folge/verschieben`.
  - `mqtt-v1.md`: `:234` (`uebersprungen` „plus Überraschungs-Serien“), **`:584-586`** (Lernmodus: „dann spielt die Box die Überraschungs-Serie, bis sie da ist“),
    `:606`, `:625` (`grund`), **`:680` (4.1 Schritt 1: „und spielt die Überraschungs-Serie“)**, **`:723`, `:733`** (Lernmodus, abgelehnt: „ein unbekannter die
    Überraschung mit dem Ton `unbekannt`“). Der Entwurf nennt nur „Auswahl-Grund `immer`“. Der Ablauf 4.1 ist aber das Herz von Ü1.
  - `data-model.md`: zusätzlich `:457` (`ziel.serie`), `:513-514`, `:566` (`resume.json`: „Zeiger … die Überraschungs-Serie“), `:704`, `:794-797`, `:850-857`
    (Beispiel `serie.json` der Überraschung), `:1274`, `:1307`, `:1319`.
  - `core-interface.md`: 29 Stellen; der Entwurf listet sie pauschal (Sitzungstabelle usw.), das reicht für den Vertrag nur mit einer Stellenliste.
- **Nicht additiv** (nach den Regeln von `ha-websocket-v1.md` Abschnitt 9 und `mqtt-v1.md` Abschnitt 8 muss das ausdrücklich im Änderungskopf stehen, wie bei
  den früheren Änderungen vom 12.11., 19.11., 23.11.):
  1. `serien/list` verliert das Feld `ueberraschung` (und `serie/delete`, `folge/delete` ebenso, `media.py:1089, 1491`). Die Verträge sagen für die
     Felder dort „stehen immer da“. Eine ältere Seite (Browser-Zwischenspeicher nach dem Update) fragt `=== 'fehlt'`: ohne Feld kein Banner, also harmlos, aber es
     ist ein Wegfall und gehört in die Liste „nicht additiv“.
  2. `serie/create` und Dienst `serie_anlegen` **lehnen `typ` ab**, wenn es aus dem Schema fällt (Eingaben mit unbekannten Feldern lehnt HA ab,
     `ha-websocket-v1.md:224-225`; `services.py:218` hat ein striktes `vol.Schema`). Eine Automation mit `typ: normal` bräche. **Vorschlag:** `typ` bleibt
     optional und erlaubt nur `normal` (ein Wert, dem alten Aufrufer gegenüber verträglich); `ueberraschung` gibt `invalid_format`.
  3. Fehlercodes `ueberraschung_existiert`, `ueberraschung_immer` entfallen: Empfänger (Seite, `texte.js:100, 128`) kennen sie und fallen bei Unbekanntem auf den
     Standardtext zurück; als „Wertebereich schrumpft“ benennen.
- `v` bleibt 1 (Wertebereich schrumpft, nichts wird dazugefügt); das ausdrücklich so schreiben.
- **Vorschlag:** Abschnitt 7 durch eine Tabelle „Vertrag, Stelle (Zeile), Änderung, additiv ja/nein“ ersetzen; Ü-0 (Haiku) kann sie sonst nicht vollständig
  abarbeiten. Die Zeilen oben sind der Anfang.

## OH7 (wichtig) `still` wird in HA als `pausiert` gemeldet: die Statuskarte sagt dann „pausiert bei „““

- **D:60-61 (5.1)**, `mqtt-v1.md:183`. `still` geht als `pausiert` nach außen. Die Seite baut daraus den Satz `STATUS.pausiert`
  („{anzeige} ist pausiert bei „{serie}“.“, `texte.js:221, 748-750`) mit `serie = box.serie || ''` (`texte.js:714`).
- Folgen:
  - `still` `unbekannt`: keine Serie, Satz „Box 1 ist pausiert bei „“.“ (leere Anführungszeichen). Bisher kam `pausiert` ohne Serie selten vor
    (Warten nach `REMOVED`); jetzt ist es ein **Dauerzustand** bei jedem neuen Tobie.
  - `still` `fehlt`: „Box 1 ist pausiert bei „Serie X““ mit Cover und Spielanzeige (`geraete.js:269-273`, `spielt = … ['spielt','pausiert']`). Die Eltern sehen
    „pausiert“, obwohl die Box schweigt, weil sie das Hörspiel nicht hat, und nirgends in HA steht das. Der Entwurf stellt in `D:13` zwar „keine neue Funktion
    für Eltern“ fest, aber diese Anzeige wird durch ihn **falsch**.
- **Vorschlag:** Entscheiden und im Vertrag festhalten (additiv):
  1. Welche Felder trägt `sitzung`/`status` bei `still` (`serie`, `folge`, `ziel`)? Für `unbekannt` leer, für `fehlt` das Ziel.
  2. Neues optionales Statusfeld oder neuer `grund`-Wert (zum Beispiel `still_grund` = `unbekannt` | `fehlt`; Empfänger ignorieren Unbekanntes,
     `mqtt-v1.md:23`), und in `statusSatz` zwei Sätze: „{anzeige}: Ein Tobie liegt auf, die Box kennt ihn noch nicht.“ und „{anzeige}: „{serie}“ ist noch nicht
     auf der Box.“. Mindestens: ohne Serie einen eigenen Satz statt „pausiert bei „““.

## OH8 (wichtig) Gesperrter Tobie: neue Ansage „kenne ich noch nicht“ führt Eltern in eine Sackgasse

- **D:34 (P1)** und Tabellenzeile D:67 („`TonSpielen("unbekannt")` … nicht bei gesperrt“ steht nur bei `Melden`, der Ton bleibt).
- Heute spielt ein gesperrter Tonie ohne Ton und ohne Meldung (`fakten.md:84-89`). Neu hört man „Diesen Tobie kenne ich noch nicht.“, aber es gibt **keine
  Meldung an HA**, also kein „Neuer Tobie erkannt“ und kein Zuordnen (`reader-v1.md:447`: die Kennung ist nicht lesbar). Eltern folgen der Ansage und finden in HA
  nichts. Der Hauptknopf (P3) wiederholt sie.
- **Vorschlag:** Für gesperrt entweder keine Ansage (nur Ring, wie heute ohne Ton) oder einen eigenen Text („Diesen Tobie kann ich nicht lesen.“). Mit Tobias
  entscheiden; mindestens im Entwurf die Folge für Eltern benennen. Betrifft Abschnitt 5.3 und `toene-liste.md`.

## OH9 (wichtig) Tabelle 5.2: Zeile 68 (Bibliothek nicht geladen) kollidiert mit Zeile 67 für Tobies ohne Zuordnung

- **D:67-68, D:39-40 (P5).** Zeile 67 gilt für `PLACED` ohne Zuordnung (unabhängig von der Bibliothek) und löst `Melden("unbekannt")` aus. Zeile 68 gilt für
  `PLACED` bei nicht geladener Bibliothek und sagt „nichts“. Für einen **unbekannten** Tobie direkt nach dem Start (Bibliothek noch nicht da) sind beide
  Zeilen zutreffend. Bleibt die Meldung dann aus, fehlt der Tobie in HA unter „Neue Tobies“ bis zum nächsten Auflegen; die Ansage kommt womöglich erst später.
- **Vorschlag:** Zeile 68 auf „Zuordnung da, Bibliothek nicht geladen“ einschränken und ausdrücklich schreiben: Ohne Zuordnung entscheidet die Bibliothek nichts, Ton
  und Meldung sofort.

## OH10 (klein) `kein_platz` und `uebersprungen` nach dem Wegfall von `immer`

- **D:102, D:143.** `kein_platz` gilt heute, wenn schon die Überraschung nicht passt (`auswahl-je-box.md:261, 364`; `core-interface.md:28, 284`).
  Ohne `immer` gibt es diesen Fall nicht mehr; ob `kein_platz` bleibt (mit anderem Sinn, zum Beispiel „erster Eintrag passt nicht“) oder wegfällt, steht nirgends. Die
  Seite kennt `kein_platz` nicht (kein Treffer in `homeassistant/`), nur der Vertrag; trotzdem festlegen.
- `mqtt-v1.md:234, 357` („höchstens so viele wie Tobies plus Überraschungs-Serien“) und die Stufen-Beschreibung „`immer` und `tobie` werden übersprungen“ anpassen.

## OH11 (klein) Betriebsanleitungen und README mit der Überraschung fehlen im Entwurf

- Eltern-Anleitung `docs/betrieb/auswahl-je-box.md:15, 32, 52` („Auf Box: immer“), `docs/betrieb/toene-liste.md:22`, `docs/betrieb/pi-probelauf.md:168`,
  `docs/betrieb/pi-installation.md:76, 83`, `docs/betrieb/mac-prototyp.md` (viele), `homeassistant/README.md:62`, `docs/designs/ha-oberflaeche.md:259, 432, 542, 684, 862,
  909, 936` und `docs/designs/auswahl-je-box.md:39, 44, 82, 95, 182, 218, 219, 417, 463` sind nicht in 7 aufgeführt (dort nur die Designs im Groben).
- **Vorschlag:** Eine Zeile in 7: „Betriebsdokumente und README: Haiku, Doku-Abgleich nach Ü-1/Ü-2“. Ohne sie bleibt „Auf Box: immer“ im Handbuch stehen.

## OH12 (klein) Statistik „Gehört“ und die Überraschung

- Der Entwurf erwähnt „Gehört“ nur für `still` (`D:60`). Offen aus `fakten.md:189-194`: Bisherige Sitzungen der Überraschung stehen in HA (kurze Sitzungen bei jedem
  unbekannten Tobie, Hörzeit ein paar Sekunden). Nach Ü3 zeigt die Seite sie als Zeile „Gelöscht“ (`gehoert_abfrage.py:176-193, 392`), und die Hörzeit je Box
  und Woche enthält sie weiter. Kein Fehler, aber ein sichtbarer Rest.
- **Vorschlag:** Eine Zeile in 6.4: „Alte Sitzungen der Überraschung bleiben, erscheinen als „Gelöscht“; ein Aufräumen ist nicht vorgesehen.“ Oder entscheiden, sie über
  `gehoert/loeschen` zu entfernen (dann Befehl, Recht und Bestätigung nach `gehoert.md`).

## OH13 (klein) Ansagetext `fehlt` und die Fälle, die er abdeckt

- **D:94, D:27.** „Dieses Hörspiel ist noch nicht auf der Box.“ sagt „noch nicht“, also „kommt bald“. Das stimmt nicht, wenn das Hörspiel **im Papierkorb** liegt
  (Zuordnung bleibt, `ha-websocket-v1.md:694`), wenn es wegen **Platzmangels weggelassen** wurde (`box_fehlt`, `texte.js:1210, 1239`) oder wenn die Netz-Regel das Holen verbietet.
  Dann bleibt die Box dauernd still, und die Eltern haben keinen Hinweis, wo sie nachsehen sollen.
- **Vorschlag:** Text beibehalten (kurz, kindgerecht), aber in HA bei `still` `fehlt` (OH7) den Grund sichtbar machen oder im Papierkorb-Dialog „bis zur
  Wiederherstellung schweigt die Box bei diesem Tobie“ sagen. Für Kinder ist der Satz brauchbar; der Eltern-Hinweis gehört in HA.

## OH14 (klein) Vormerkung „nächster neuer Tobie“ und Ansage „kenne ich noch nicht“

- **D:25 (Ü1), D:72.** Hat Tobias in HA ein Ziel vorgemerkt (Warteschlange, `warteschlange.py:201-222`), ordnet HA die Kennung Sekunden nach dem Auflegen zu, die Box
  sagt aber zuerst „Diesen Tobie kenne ich noch nicht.“ und spielt dann das Hörspiel (Zeile 72). Heute war es dasselbe („… Hier ist eine Überraschung.“). Ohne die
  Überraschung wirkt es aber widersprüchlich: erst „unbekannt“, dann „normales“ Hörspiel.
- **Vorschlag:** Nur vermerken (Tobias entscheiden lassen): kein Eingriff in dieser Revision, oder die Ansage kurz verzögern. In `D:13` ist die Warteschlange
  als „unverändert“ bezeichnet; das stimmt für den Code, nicht für das Hörerlebnis.

## OH15 (klein) „Stumm“: `gehalten` und `pausiert` für `still`

- **D:80, D:87** (`still` unter „stumm“ wird `pausiert` gemeldet) gegenüber `spielen-waehrend-sync.md:261` und `core-interface.md:1125, 1339` (unter „stumm“ gilt
  Zustand `gehalten`, der Ring zeigt 5 s dunkelrot). Für `still` `fehlt` unter „stumm“ ist `gehalten` vom Vertrag her dasselbe wie heute („`PLACED`, Ziel fehlt,
  stumm → `gehalten`“). Der Entwurf sagt „sofort `still` (`fehlt`)“, nennt aber keinen Zustand. HA unterscheidet beide Zustände nicht (`texte.js:748` kennt nur
  `pausiert`), also nur Vertragsklarheit.
- **Vorschlag:** In 5.2 ausdrücklich schreiben: unter „stumm“ gilt `gehalten`, `still` nur ohne „stumm“.

---

## Antworten auf die gestellten Prüffragen (Kurzform)

- **Alt/neu in beide Richtungen:** Neue Box + altes HA: Betrieb in Ordnung (die Box liest `immer`, P7), nur alte Texte und ein Banner (OH2). Alte Box + neues HA:
  die Überraschung wird der Box beim nächsten Sync entzogen (OH2). Nach Ü3: ohne Zuordnung auf die Überraschung ohne Folgen; sonst `fehlt` (OH5).
- **Grund `immer`:** Die Box darf ihn weiter lesen; die Seite kennt ihn noch (`texte.js:1193, 1196`); HA schickt ihn nicht mehr. OK, bis auf OH3 (leere Auswahl)
  und OH4 (`auswahl.py`-Ausnahmen).
- **„Gehört“-Einträge:** OH12. **„Auf den Boxen“ / B7:** `geraete.js:640-690`; „es fehlen“ und „alles auf der Box“ bleiben richtig, außer bei leerer Auswahl (OH3).
- **Versionierung:** `v` bleibt 1; zwei Entfernungen und ein schrumpfender Wertebereich gehören in die Liste „nicht additiv“ (OH6).
- **Widersprüche im Entwurf:** drei Zeitpunkte für Ü3 (OH2); Zeile 67/68 (OH9); `still` unter „stumm“ (OH15); P1 „ohne Meldung“ mit Ton `unbekannt` (OH8).
- **Von `fakten.md` Abschnitt 5 nicht erfasst:** `texte.js:1193, 1196` (Grund- und Plakettentext `immer`), `texte.js:1071-1076` und `:341-345` (die echten, schon
  passenden Texte), die `typ`-Abhängigkeiten in `serie.js:239, 317, 322`, `online.js:51`, `eingang.py:1115`, `neu_einsortieren.py:360`, `online.py:1037, 1738, 1787, 2239`,
  `media.py:1603`; die Vertragsstellen in OH6; `homeassistant/README.md:62`, `docs/betrieb/auswahl-je-box.md`.

## Zählung

blockierend: 1 (OH1) · wichtig: 8 (OH2 bis OH9) · klein: 6 (OH10 bis OH15)
