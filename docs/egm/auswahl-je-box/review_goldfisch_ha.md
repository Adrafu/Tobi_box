# Review Goldfisch HA: Auswahl je Box (Entwurf Rev. 1)

Prüfer ohne Vorwissen, Schwerpunkt **HA-Seite und Verträge**. Geprüft: `design_draft.md` und `concepts_brief.md` gegen
`homeassistant/custom_components/tobibox/` (`store.py`, `hub.py`, `mqtt.py`, `media.py`, `eingang.py`, `bibliothek.py`,
`websocket_api.py`, `const.py`, `frontend/seiten/geraete.js`, `serie.js`, `bibliothek.js`), `docs/data-model.md`,
`docs/protocol/mqtt-v1.md`, `docs/protocol/ha-websocket-v1.md`, `docs/designs/altersfilter.md`. Box-Code nur dort gelesen,
wo er den HA-Vertrag berührt. Keine Datei außer diesem Report geändert.

## Faktencheck (kurz)

- **Befehl 67 ist frei.** Höchste vergebene Nummer ist 66 (`ha-websocket-v1.md:392`, Befehlsliste und Stufentabelle Zeile 245). OK.
- **Fähigkeit `auswahl` ist nach 14.1 begründet.** Die Regel (`ha-websocket-v1.md`, 14.1) verlangt eine Fähigkeit für neue
  **Eingaben und Eingabewerte**. Befehl 67, `auswahl_alter` bei `einstellungen/set` und die neuen Filterwerte sind Eingaben.
  Die Kurzform-Felder `auf_boxen` und `auswahl_grund` sind Ausgaben und brauchen keine. Das stimmt mit dem Vorbild `alter`
  überein (`const.py:239-240`, Tabelle `ha-websocket-v1.md:3005`). „Am Ende von `FAEHIGKEITEN`“ stimmt. Offen ist nur, dass
  14.1 eine Tabellenzeile bekommen muss (steht in GH-18).
- **`erwartet_revision`, `konfig_zu_gross`, `KONFIG_MAX_BYTES` und `lesezeichen_tage` sind echt**, die Belege stehen unten.
- **Größen sind zur Rechenzeit da:** `SerieInfo.folgen_objekte[].groesse_bytes` (`media.py:569-575`, `media.py:738-766`) ist ein
  Zwischenspeicher aus der Prüfung. Die Prüfung läuft alle 600 s über **alle** Serien und liest **alle** Dateien neu
  (`hub.py:247`, `media.py:825-880`). Siehe GH-15 für die Einschränkungen.
- **Falsche oder ungenaue Zeilenangaben im Entwurf:**
  - „eine neue Folge in einer vorhandenen Serie hinterlässt kein Datum (`eingang.py:1224-1226`)“: Das ist der Schreibvorgang der
    `serie.json` einer **neuen** Serie. Die Stelle, an der neue Folgen eingetragen werden, ist `eingang.py:1254-1272`.
  - `angelegt_am` wird nicht nur bei `eingang.py:1210` gesetzt, sondern auch bei `media.py:965` (Prüfung findet einen
    Ordner ohne `serie.json`) und `media.py:1216` (`serie/create`).
  - Die 120 Bytes je Eintrag in 4.5 stimmen als Größenordnung, der Schluss „weit unter 256 KiB“ nicht (GH-2).

## Befunde

### GH-1 · hoch · Das Feld `stand` in `auswahl` erzeugt bei jeder Neuberechnung eine neue Revision

**Stelle:** 4.3 („veröffentlicht nur, wenn sich die Auswahl tatsächlich geändert hat“) und 4.5 (`"stand": "2026-12-01T18:00:00+01:00"`).

**Beleg:** `store.py:571-573` vergleicht die **ganze** Konfiguration ohne `revision` und `erzeugt_am`. Steht ein
Zeitstempel in `auswahl`, ist jede Neuberechnung „geändert“ und bekommt Revision + 1, `hub.py:535-541` veröffentlicht, exportiert
und löst `konfig_geaendert` aus. Ein Zeitstempel in `auswahl` widerspricht also der Regel „nur bei echter Änderung“. Auch die
„1-%-Regel“ lässt sich damit nicht umsetzen: Der Vergleich in `async_aendere` ist ein exakter `==`. Eine Schwelle müsste der
Mutator selbst bauen, indem er je Eintrag den alten `bytes`-Wert behält, solange die Abweichung unter 1 % liegt. Der Entwurf
sagt das nicht.

**Vorschlag:** `stand` aus dem Vergleich herausnehmen, oder besser: gar kein Zeitstempel, sondern eine inhaltsabhängige Kennung
(Hash über Reihenfolge, IDs, Gründe). Dann ist „unverändert“ wirklich gleich. Die 1-%-Regel als Mutator-Pflicht festschreiben:
Vergleichswert ist der zuletzt **veröffentlichte** Eintrag, nicht der zuletzt berechnete. Test dafür: Neuberechnung zweimal
hintereinander ergibt eine Revision.

### GH-2 · hoch · Größe: 2 000 Einträge sprengen die Grenze, und `konfig_zu_gross` sperrt dann alle menschlichen Änderungen

**Stelle:** 4.5 („höchstens 2 000 Einträge; rund 120 Bytes … weit unter der Obergrenze von 256 KiB“).

**Beleg:**
- 2 000 × 120 B = 240 000 B = rund 234 KiB, also 91 % der Grenze `KONFIG_MAX_BYTES = 256 * 1024` (`const.py:83`). „Weit
  darunter“ stimmt nicht. Ordnernamen dürfen bis `NAME_MAX_BYTES = 255` lang sein (`const.py:79`), Folgen-Ziele tragen ein zusätzliches
  `folge`-Feld. Die übrige Konfiguration (Zuordnungen mit Namen, Leise-Zeiten) kommt dazu.
- `store.py:577-578` wirft `konfig_zu_gross` (HTTP 413) für **jede** Änderung, die die Gesamtgröße überschreitet. Das trifft dann
  `zuordnung/set`, `lernmodus/antwort` und die Warteschlange (`ha-websocket-v1.md:1005`, `:1555` Regel 7f), also genau die
  Tobies, die Kinder anlernen. Ein zu großer Auswahl-Anteil blockiert damit das Zuordnen.
- Die Box verwirft eine Nachricht über 256 KiB ganz (`box/src/tobibox/ha.py:57`, `:768` `nachricht_zu_gross`). Dann gilt auch die
  menschliche Änderung nicht mehr.
- `konfig_groesse` (`store.py:304-305`) misst mit den Standard-Trennzeichen von `json.dumps` (mit Leerzeichen), veröffentlicht wird
  kompakt (`mqtt.py:151`). Die Prüfung ist daher etwa 8 bis 10 % strenger als die Nachricht. Das ist gut, muss aber bei einer
  Budgetrechnung bekannt sein.

**Vorschlag:** Eigenes Budget für `auswahl` (z. B. höchstens 96 KiB, Rest bleibt für Zuordnungen), mit **Kürzen am Ende der
Vorrangliste** statt Fehler. Das Kürzen meldet HA sichtbar (Warnung „Auswahl gekürzt“). Der Größenfehler `konfig_zu_gross` darf
nie von `auswahl` ausgelöst werden. Die Zahl 2 000 durch die echte Obergrenze in Bytes ersetzen. Offen: Wie viele Einträge hat die
Bibliothek heute wirklich (Zahl im Entwurf fehlt, die Beispielzeile in 6 sagt 312)?

### GH-3 · hoch · Eine unvollständige Prüfung der Freigabe führt zu einer Auswahl, die die Box löscht

**Stelle:** 4.3 („beim Start von HA“, „bei Löschen einer Serie“), P6/P8 (Box löscht Abgewähltes, nur eine **leere** oder ungültige
Liste schützt).

**Beleg:**
- `media.py:836-840`: Ist ein Ordner bei der Prüfung nicht lesbar (`OSError`, z. B. NAS-Aussetzer über die Freigabe), wird er
  mit `continue` übersprungen und fehlt in `gesehen`.
- `media.py:867-871`: `self.serien = ersatz` ersetzt den Bestand, nur **neu angelegte** Serien werden gerettet. Die Serie ist also
  für diesen Lauf weg und stünde nicht mehr in der berechneten Auswahl. Die Box löscht den Ordner beim nächsten Sync.
- `media.py:976`: Fehlen Dateien in der Prüfung, wird `serie.folgen` gekürzt und `serie.json` zurückgeschrieben (bestehendes
  Verhalten). Die Größe der Einträge schrumpft entsprechend.
- Beim Start ist `medien.serien` leer, bis die erste Prüfung durch ist (`hub.py:632`; `media.py` `geprueft_am is None`,
  `_stelle_geprueft_sicher`). Eine Berechnung „beim Start von HA“ vor der ersten Prüfung ergäbe eine Auswahl nur aus Zuordnungen
  ohne auffindbare Serien, also ohne Einträge außer vielleicht der Überraschung.
- Eine Liste mit „nur“ weniger Einträgen ist **gültig**. P8 fängt sie nicht ab, der 20-%-Schutz gilt nur noch innerhalb der
  eingeschlossenen Ordner (5.1 Punkt 2).

**Vorschlag:** Regeln für die Berechnung im Entwurf festschreiben:
1. Keine Berechnung, solange `geprueft_am` fehlt oder `store.zustand != ok`.
2. Aus der Auswahl **entfernen** (anders als Hinzufügen) erst, wenn der Eintrag in zwei aufeinanderfolgenden Prüfungen fehlt oder
   der Ordner nachweislich nicht mehr da ist (Papierkorb, Zusammenführen sind sichere Gründe, ein Lesefehler nicht).
3. Eine Prüfung mit `OSError`-Ordnern oder ohne Erreichbarkeit der Freigabe verändert die Auswahl nicht.
4. Ein Verlust von mehr als einem Schwellwert (z. B. 25 % der Einträge oder 25 GB) in einem Schritt hält die alte Auswahl und
   meldet es in HA (siehe GH-10).

### GH-4 · hoch · Die Auswahl in `config.json` verbraucht die „früheren Stände“ und den Export mit Revisionen, die keine menschliche Änderung sind

**Stelle:** 4.5 und 4.3; P2 („Revision, Retain, Konfliktschutz, Export und Wiederholung gibt es schon“).

**Beleg:** Jede Revision schreibt den Export neu und schiebt die bisherige Datei in `config.1.json` (`hub.py:540` `export_planen`,
`store.py:369-386` `_schiebe_staende`). Es gibt nur `KONFIG_STAENDE_ANZAHL = 10` Stände (`const.py:105`); sie sind der Weg zurück
nach einem Fehler (`konfig/aus_export` mit `stand`, `ha-websocket-v1.md` 2.4). Die Auswahl wird sich bei Uploads, Häkchen,
Altersgrenze, Online-Läufen und täglich ändern. Nach wenigen Tagen sind alle 10 Stände automatische Auswahl-Stände, und eine
irrtümlich gelöschte Zuordnung von letzter Woche ist nicht mehr zurückzuholen. Jede dieser Dateien ist außerdem bis zu rund 250 KB groß.

**Vorschlag:** Entscheiden und festschreiben, eins von beidem:
- (a) `auswahl` bleibt in `config.json`, zählt aber **nicht** für die Stände-Rotation: `_schiebe_staende` legt nur ab, wenn sich
  `zuordnungen`, `leise_zeiten`, `gute_nacht` oder die Einstellungen geändert haben (Vergleich ohne `auswahl`); der Export schreibt die
  Auswahl mit, die Stände nicht.
- (b) eigenes Thema (z. B. `tobibox/auswahl`, retained, eigene Revision), das die Box zusätzlich abonniert. Das trennt menschliche
  und berechnete Daten sauber (GH-1, GH-2, GH-4, GH-6 entfallen weitgehend). P2 spricht dagegen („beide Boxen lesen dasselbe
  Thema“), aber das trifft für ein zweites retained Thema genauso zu, und die Revisionsregeln (Retain, PUBACK-Nachholen) sind
  für das Thema `tobibox/config` heute gerade nur dort programmiert.
Ich neige zu (b), weil die Revision der Konfiguration dann ihre Bedeutung „Menschen haben etwas geändert“ behält. Das ist eine
Entscheidung für Tobias, weil (b) `mqtt-v1.md` stärker ändert.

### GH-5 · hoch · `aus_export` und `liste/neu_ausrollen` verlieren die Auswahl, und P7 macht daraus „alles spiegeln“

**Stelle:** 4.5 („`pruefe_konfig`/`konfig_zu_mqtt` bekommen `auswahl`“), P7 („ohne Feld `auswahl` verhält sich die Box wie bisher“),
Abschnitt 7 (Verträge).

**Beleg:**
- `hub.py:725` und `hub.py:743` bilden `neue_konfig(alt["zuordnungen"], einstellungen)` aus einer **festen Liste** von Feldern
  (`leise_zeiten`, `gute_nacht`, `ton_pegel`, `hinweis_pegel`, `lesezeichen_tage`). `auswahl` und `auswahl_alter` stehen nicht
  darin und gingen verloren. Danach wird sofort veröffentlicht (`hub.py:730`, `:748`), ohne Auswahl.
- Eine Box mit der neuen Listen-ID, aber ohne `auswahl`, spiegelt nach P7 **alles** (94,7 GB auf 59 GB). Das ist bei dieser
  Bibliothek schon heute der Fehler `kein_platz`. Die Box bleibt zwar am Platz-Check hängen, aber die Absicht „wie bisher“
  ist auf einer Box, die nicht alles fassen kann, kein sicherer Rückfall. Ein Dauerzustand ist sie auch, wenn HA zurückgerollt wird oder nach
  einem Rückfall der Integration (ältere Integration kennt `auswahl` nicht und schickt sie nicht mehr).
- Beim Import eines **früheren Standes** (`konfig/aus_export` mit `stand`) kann die gelesene Datei eine alte `auswahl` enthalten
  (`pruefe_konfig` würde sie nach 4.5 durchlassen). Sie verweist dann auf einen längst überholten Zustand.

**Vorschlag:** (1) `aus_export` und `neu_ausrollen` rechnen die Auswahl **im selben Schritt** neu, vor dem Veröffentlichen, und
übernehmen `auswahl_alter` (Whitelist an beiden Stellen und in `store.standard_einstellungen`). Eine aus einer Datei gelesene `auswahl`
wird nie übernommen. (2) P7 ändern: Fehlt `auswahl`, solange die Box schon einmal eine hatte, **hält** sie ihren Stand (kein Holen,
kein Löschen). „Alles spiegeln“ gilt nur, wenn sie nie eine Auswahl gesehen hat, und auch dann nur nach einer Platzprüfung gegen
`speicher_gesamt_mb` (das ist Box-Sache, aber der Vertrag in `data-model.md` 2 muss es sagen).

### GH-6 · mittel · Mehr automatische Revisionen heißt mehr `stand_veraltet` in den Einstellungen

**Stelle:** 6 (Einstellungen), 4.5 („Konfliktschutz“ ist der Grund für P2).

**Beleg:** `einstellungen/set` prüft `erwartet_revision` gegen die **aktuelle** Revision (`hub.py:1041-1043`). `geraete.js:316`
übernimmt die Revision nur aus der Antwort eines eigenen Aufrufs (`einstellungen/get`/`set`), nicht aus dem Ereignis `konfig.geaendert`.
`geraete.js:322` sendet sie bei jeder Änderung mit, `geraete.js:331` schließt bei `stand_veraltet` das Blatt und lädt neu. Läuft
zwischen „Seite geöffnet“ und „Knopf gedrückt“ eine automatische Neuberechnung, verliert der Nutzer seine Eingabe, ohne dass ein
Mensch etwas geändert hätte. Beide Eltern und die Wandtablets benutzen dieselbe Liste.

**Vorschlag:** Wird die Auswahl nicht aus der Revision herausgelöst (GH-4 b), muss der Konfliktschutz nur menschliche Revisionen
zählen (eigener Zähler `revision_mensch`, der bei Auswahl-Änderungen gleich bleibt), oder `geraete.js` übernimmt die Revision
aus `konfig.geaendert`. Ein eigener Test „Auswahl ändert sich zwischen `get` und `set`“ gehört in die Liste in 8.

### GH-7 · mittel · Neuberechnung nicht atomar mit der auslösenden Änderung, Auslöserliste unvollständig

**Stelle:** 4.3.

**Beleg:** Ändert `zuordnung/set` die Zuordnungen (`hub.py:893-909`) und die Auswahl wird erst danach in einem **zweiten** Schritt
neu berechnet, gibt es zwei Revisionen. Dazwischen steht eine Zuordnung in der Liste, deren Ziel nicht in der Auswahl ist.
Die Box ruft dafür `ziel_fehlt`, holt aber nach der alten Auswahl nichts (S3 „sofort holen“ greift ins Leere). Ein Absturz von HA
dazwischen lässt den Zustand bis zur nächsten Berechnung stehen. Die Zuordnungen werden außerdem an mindestens fünf Stellen
geändert: `hub.py:893-909`, `lernmodus.py:374-378`, die Warteschlange (`warteschlange.py:255`, `mit_warteschlange`), das Umschreiben beim
Verschieben und Zusammenführen (`media.py:1475`, `:1580`), `zuordnung/remove`. Auch `serie/create` der Überraschungs-Serie,
`folge/delete`, Papierkorb-Zurückholen und die manuelle `medien/pruefen` (neue Ordner) ändern, was in die Auswahl gehört. Die Liste in 4.3
nennt sie nicht alle.

**Vorschlag:** Berechnung **in `aendere_konfig`** (`hub.py:529`) bzw. `async_aendere` als letzten Schritt nach dem Mutator, im selben
Vergleich und derselben Revision. So kann kein Aufrufer sie vergessen. Der Mutator läuft synchron unter der Sperre; alle Daten
(`medien.serien`, `eintrags_alter_je_serie()`, `folgen_objekte`) liegen im Speicher (`media.py:730-732`). Für Änderungen **ohne**
Konfig-Mutator (Häkchen, Serie-Alter, Prüfung, Online-Lauf, Tagestimer) ein gemeinsamer Aufruf `hub.auswahl_neu_berechnen()` nach
`serien_geaendert` (mit kurzer Bündelung, z. B. 5 s), der intern `aendere_konfig` mit einem reinen Auswahl-Mutator benutzt. In den Zuständen
`leer_neu` und `export_neuer` (`store.py:567`, `konfig_nicht_bereit`) still nichts tun, nicht als Fehler melden. Auslöserliste im
Entwurf auf „jede Änderung der Konfiguration, jedes `serien_geaendert`, nach jeder Prüfung, täglich“ umstellen.

### GH-8 · mittel · `auswahl_alter` hat keinen definierten Speicherort

**Stelle:** 2 (Altersgrenze „Einstellung in HA“), 6 (`einstellungen/set` mit `auswahl_alter`), 7 (Verträge).

**Beleg:** `einstellungen/set` schreibt heute nur in `config.json` (`hub.py:1048-1058`). Der Entwurf nennt `auswahl_alter` in 4.5 und im
Vertragsabschnitt 7 für `data-model.md` 2 **nicht**. Es müssten zusätzlich geändert werden: `einstellungen_aus` (`store.py:283-292`),
`pruefe_konfig` (`store.py:205-297`), `konfig_zu_mqtt` (die Box bekäme das Feld, ignoriert es aber wegen `_KONFIG_FELDER`
in `box/src/tobibox/store.py:631-634`), `standard_einstellungen` (`store.py:82`), das Schema von `einstellungen/set`
(`websocket_api.py:786-796`), `einstellungen/get` und `frontend/seiten/geraete.js`. Außerdem steht `auswahl_alter` dann im Export und in jedem früheren Stand.

**Vorschlag:** Festlegen, wo die Altersgrenze lebt: entweder als Feld in `config.json` (dann Schema, Whitelist in `aus_export` und
`neu_ausrollen`, `data-model.md` 2 und die Liste der Einstellungen ergänzen) oder im HA-Store außerhalb der Revision (dann
nicht im Export und nicht in früheren Ständen). Eine Entscheidung für Tobias. Wertebereich klarstellen: Der Entwurf sagt 0 bis 18,
das Blatt „Alter festlegen“ bietet 0 bis 12 an (`serie.js:565`), gültig ist 0 bis 18 (`media.py:200`).

### GH-9 · mittel · S8 „nur wer bearbeiten darf“ trennt im Rechtemodell nichts

**Stelle:** 3 (S8), 6 (Befehl 67 „Recht `alltag`“).

**Beleg:** Im Vertrag gelten `lesen` und `alltag` für **jeden angemeldeten HA-Nutzer** (`ha-websocket-v1.md:234-238`), ausdrücklich auch Wandtablets
und Gäste mit Konto (`:230`). Es gibt keine Stufe „darf bearbeiten“ unterhalb von `admin`. Der Brief fragte „von wem (nur Eltern/Admins)?“
(`concepts_brief.md:38`), die Antwort S8 lautet „nur wer bearbeiten darf“. Mit `alltag` darf jeder Nutzer Häkchen setzen **und** die Altersgrenze
ändern. Die Altersgrenze entscheidet, was auf beiden Boxen gelöscht wird. Für vergleichbar tief greifende Einstellungen hat der Vertrag `admin`
gewählt (`lesezeichen_tage`, `hub.py:1039-1040`, `ha-websocket-v1.md:246`). Zusätzlich greift `schutz.py` für `alltag`-Nutzer (Mengen,
`zu_viele_aenderungen`) nur dort, wo der Befehl `schutz.liste_pruefen` aufruft. Befehl 66 hat das vorbildlich nicht, Befehl 67 sollte es
beim Umschalten tun, denn jedes Häkchen löst eine Revision und möglicherweise einen Sync aus.

**Vorschlag:** Tobias fragen: (a) Häkchen = `alltag` (nur Zugabe, wie `alter_setzen`), (b) `auswahl_alter` = `admin`-only wie `lesezeichen_tage`
(Abwählen löscht!). Wenn „bearbeiten darf“ „alle Nutzer“ heißt, den Satz in S8 so formulieren.

### GH-10 · mittel · Es fehlt eine Vorschau für das, was eine Änderung löscht

**Stelle:** S7, P6, P8, Risiken (11).

**Beleg:** P8 schützt nur gegen leere oder kaputte Listen. Eine **gültige, aber drastisch kleinere** Auswahl löscht, was dort nicht
mehr steht, ohne Rückfrage: ein Klick auf „Altersgrenze 4“ statt 8, das Zurücknehmen eines Online-Laufs (`online/zuruecknehmen`
entfernt Shop-Alter, `online.py` `_serien_geaendert`), ein versehentliches Entfernen von Häkchen. Der bisherige 20-%-Schutz (`sync.py:120-122`)
ist abgeschaltet (5.1 Punkt 2 hält ihn nur noch innerhalb der Einträge). Löschen ist auf einer Box ohne ständige Verbindung zum NAS
nicht ohne Weiteres umkehrbar, ein Neuholen braucht Heim-WLAN und Zeit.

**Vorschlag:** HA zeigt vor dem Speichern der Altersgrenze und beim Entfernen vieler Häkchen „Das nimmt N Einträge (X GB) von den Boxen“
und verlangt eine Bestätigung ab einer Schwelle. Die Schwelle zusätzlich als Schutz im Vertrag (HA hält die alte Auswahl, bis ein Mensch
bestätigt hat, siehe GH-3 Punkt 4). Das sind neue Ausgaben von `einstellungen/set` (Antwortfeld `entfaellt`) und gehört in den Entwurf von 6.

### GH-11 · mittel · Reihenfolge innerhalb der Stufen: Die Aussage „ein neuer Eintrag verdrängt nichts“ stimmt nicht

**Stelle:** 4.1 (Absatz „Innerhalb einer Stufe …“).

**Beleg:** `haekchen` und `alter` sind „nach Name“ geordnet. Ein neu gesetzter Häkchen-Eintrag mit „A“ am Anfang steht vor allen anderen
Häkchen-Einträgen und verdrängt bei knappem Platz die letzten (also die mit „Z“). Das widerspricht dem Satz im Entwurf (nur die Stufe `tobie` ist
nach `angelegt_am` stabil). Außerdem: Mit „ältere Zuordnung zuerst“ (`angelegt_am` der Zuordnung, `hub.py:901-906`) wird die **neueste** Zuordnung bei
knappem Platz zuerst weggelassen, also gerade der Tobie, den ein Kind eben angelegt hat (S3 will ihn „sofort holen“). Zuordnungen **ohne** `angelegt_am`
(alte Listen, `store.py:242` ist optional) fehlen in der Sortierung, sie hat der Entwurf nicht eingeordnet.

**Vorschlag:** Stabile Schlüssel für alle Stufen: `haekchen` nach dem Zeitpunkt des Häkchens (neues Feld `auf_boxen_am` statt nur `true`, oder
`angelegt_am` der Serie als Ersatz), `alter` nach Eintrags-Alter und dann `angelegt_am`, Zuordnungen ohne Zeitstempel zuerst, dann nach Kennung.
Für `tobie` S3 und S5 miteinander abgleichen (ein frisch zugeordneter Tobie muss auf die Box, wenn irgendetwas dafür gelöscht werden kann). Das ist eine Frage
an Tobias (Vorschlag: Tobie neuester Zuordnung **zuerst** halten, oder die Box nimmt Tobie-Ziele immer vor allem anderen, weil „sofort holen“ so entschieden ist).

### GH-12 · mittel · Folgen-Ziele: Mehrfachziele, Doppelte und Gemischtes sind nicht ausgearbeitet

**Stelle:** P5, 4.1 (letzter Absatz), 4.5 (`folge`), 5.1 Punkt 2.

**Beleg:**
- `ziel.typ = "folge"` ist je Zuordnung eine Folge (`data-model.md` 2). Mehrere Tobies können auf **verschiedene Folgen derselben Serie**
  zeigen. Das Schema in 4.5 hat `folge` als einzelnen String und ordnet jeden Eintrag einer eigenen Stelle zu: Dieselbe `serie.json` wird mehrfach gezählt,
  die Box muss mehrere Einträge mit gleichem `serie` zu einem Filter zusammenfassen. Der Schlüssel für „Doppelte“ ist nicht benannt (Serie? Serie+Folge?).
- „Ist ein Folgen-Ziel Teil eines Eintrags, der zugleich als Ganzes ausgewählt ist, gilt der ganze Eintrag“, und zwar an der Stelle des stärksten Grunds.
  Eine Serie, die nur über `neu` (Stufe 5) als Ganzes kommt, **und** eine Folge davon als Tobie-Ziel (Stufe 2) rutscht komplett nach vorn und kann so andere
  Tobie-Ziele verdrängen. Der Vorteil von P5 (Platz sparen) kehrt sich um.
- Die Box lädt `serie.json` mit **allen** Folgennamen, hat aber nur eine Datei (`box/src/tobibox/library.py:249-262`, „fehlt → übersprungen“, laut
  `data-model.md` 5 zulässig). Pro Bibliotheks-Neuladen entsteht aber je fehlender Folge eine `WARNING`-Zeile `folge_fehlt`. Bei einer Serie mit 40 Folgen und einer
  vorhandenen sind das 39 Zeilen je Laden im Ereignisprotokoll.
- rsync-Filter: In `--include=/<ordner>/<folge>` sind `*`, `?`, `[` und `]` **Platzhalter**. Folgennamen mit `[` kommen vor (typisches Muster
  „Titel [01].mp3“), und die Ordnernamen bereinigt HA nur von `*?"<>|\` (`namen.py:20`), `[` und `]` bleiben. Ohne Maskieren trifft der Filter nichts oder zu viel.
  Das ist Box-Code, aber der Vertrag muss sagen, dass `ordner` und `folge` **wörtlich** gemeint sind.

**Vorschlag:** `folge` als Liste (`"folgen": ["a.mp3", "b.mp3"]`) in **einem** Eintrag je Serie; „Doppelte“-Schlüssel = `serie`; Einträge teilen sich bei gemischtem Fall in
zwei (Folgen-Teil mit dem starken Grund, Rest mit dem schwachen), damit der Vorrang stimmt. In den Vertrag: „`ordner` und `folge` sind Dateinamen, keine Muster“. Die
Warnung `folge_fehlt` auf einer Box mit Teil-Auswahl bewusst dämpfen oder ganz weglassen.

### GH-13 · mittel · `eingang_am`: Setzstellen, Altdaten und der Start der 30 Tage

**Stelle:** 4.4.

**Beleg und Lücken:**
- **Setzen** gehört an **eine** Stelle: `eingang.py:1254-1272` (neue Folge in neuer **und** in bestehender Serie, im selben `info`-Wörterbuch wie `anzeige`/`nummer`).
  Zusätzlich entscheiden: Dateien, die Menschen direkt in einen Serienordner legen und die die Prüfung als `neue` aufnimmt (`media.py:977-981`): kein `eingang_am`
  (Entwurf: „gelten als alt“) oder `jetzt`? Beim Ordner **ohne** `serie.json` setzt die Prüfung `angelegt_am = jetzt_iso()` (`media.py:965`), also gilt ein vom Menschen kopierter Ordner als „neu“. Das ist zufällig die gewünschte Wirkung,
  gehört aber in den Entwurf.
- **Verschieben und Zusammenführen** übernehmen `folgen_info` per `deepcopy` (`media.py:1460`, `:1555`), `eingang_am` wandert mit. Eine kürzlich
  eingegangene Folge macht damit die Ziel-Serie „neu“. Das ist vertretbar, muss aber gesagt werden. Das Zurückholen einer Folge aus dem Papierkorb nimmt `folge_info` mit (`media.py:1744`).
- **Ungültiger Wert** (`eingang_am` kein ISO-String): `_bereinige_info` (`media.py:221-235`) lässt unbekannte Schlüssel ungeprüft durch. Der Entwurf muss sagen: ungültig = fehlt.
- **Altdaten:** Die Bibliothek (94,7 GB) kam vermutlich im November in HA. Dann ist fast **jede** Serie bei `angelegt_am` jünger als 30 Tage und gilt in den
  ersten Wochen als „neu“. Die Stufe 5 liefert dann kaum eine Auswahl, sondern fast alles. Vorrang schützt vor dem Überlaufen, aber die Stufe nützt zum Start nichts. Das
  sollte Tobias vor dem ersten Sync wissen (Angabe der echten Verteilung von `angelegt_am` am NAS).
- `eingang_am` steht nicht im `stand` (nur `STAND_FELDER`, `media.py:100`), das ist richtig.

**Vorschlag:** In 4.4 die drei Setzstellen und die Regel „ungültig = fehlt“ aufnehmen und die Verteilung von `angelegt_am` am NAS vor dem ersten Sync prüfen.

### GH-14 · mittel · `auf_boxen`: Datenmodell und Befehl 67 sind nicht vollständig beschrieben

**Stelle:** 2 (Häkchen), 6, 7.

**Beleg:**
- `Serie` (`media.py:106-130`) hat keinen Platz für `auf_boxen`; unbekannte Felder landen zwar in `extra` und bleiben beim Schreiben erhalten
  (`media.py:249-251`), `auf_boxen` ist dann aber nicht typisiert und nicht gegen ein ungültiges `"ja"` geprüft. Wie bei `alter_hand` braucht es ein Feld, die Aufnahme in
  `bekannt` (`media.py:248-250`), `to_json` und eine Regel „ungültig = fehlt“.
- **Zusammenführen:** Für `alter_hand` gibt es eine Regel (`media.py:1545-1546`, Altersfilter 3.3). Für `auf_boxen` fehlt sie: Hat die Quelle ein Häkchen, das Ziel nicht? Vorschlag: „oder“ (Häkchen
  übernehmen). Ohne Regel gehen Häkchen beim Zusammenführen still verloren, und die Box löscht.
- **Befehl 67** braucht Eingaben (`serie_id`, `auf_boxen` bool), Fehler (`serie_nicht_gefunden`; die Überraschungs-Serie ist immer dabei, ein Häkchen darauf ist sinnlos), Antwort (Kurzform wie
  Nr. 66, `media.py:1101-1120`), Verhalten bei Wiederholung (idempotent steht schon), MQTT („verändert indirekt die Konfiguration“).
- `serie.json` wird bei jedem Häkchen neu geschrieben und von rsync erneut übertragen (klein, aber es ist Schreibverkehr auf dem NAS und auf beiden Boxen).
- Der Papierkorb legt `serie_json` mit ab (`media.py:1584`), das Häkchen kommt beim Zurückholen mit. Gut, aber sagen.

**Vorschlag:** Abschnitt „`auf_boxen`“ mit Feld, Prüfung, Zusammenführen, Papierkorb, Überraschungs-Serie und Befehlsbeschreibung (Muster: AF-Design 4.3).

### GH-15 · niedrig · Größen sind verfügbar, aber mit Einschränkungen

**Stelle:** 4.2.

**Beleg:** `folgen_objekte[].groesse_bytes` kommt aus `stat_folge` (`media.py:300-314`) und ist zur Rechenzeit im Speicher (`media.py:781`). Aber:
- Für Folgen-Ordner kennt HA nur die Summe der Audio-Tracks und die **Zahl** der Tracks, nicht die Größe je Datei. Das „Aufrunden auf 4 KiB je Datei“ ist daher nur als
  `tracks × 4 KiB` zu rechnen.
- `vorhanden = False` gibt Größe 0 (`media.py:312-314`). Fehlende Folgen zählen als 0 und verfälschen die Summe, bis die Prüfung den Namen entfernt hat.
- Nicht-Audio-Dateien neben den Folgen (z. B. Beilagen, die rsync mitnimmt) fehlen in der Rechnung. Das ist als Schätzung dokumentiert (4.2), die Box rechnet nach.
- Die Größe von `serie.json` kennt HA nicht (nehmen: 4 KiB).

**Vorschlag:** Die Sätze in 4.2 entsprechend präzisieren (`tracks × 4 KiB`, `vorhanden=false` zählt nicht mit). Kein Handlungsbedarf bei der Technik selbst.

### GH-16 · mittel · HA-Seite: Datenquellen und Ausgaben sind nicht festgelegt

**Stelle:** 6.

**Beleg und Lücken:**
- Die Zeile „Auswahl: 312 Einträge, 41,2 GB“ und „es fehlen 3,1 GB“ braucht eine Ausgabe im Vertrag. Nirgends steht, ob das in `einstellungen/get`, `boxen/list`
  (Box-Objekt, `hub.py:446`) oder einem neuen Befehl kommt, und welches Ereignis die Seite aktualisiert (Thema `boxen`/`konfig`).
- „Weggelassen“ wird **je Box** gemeldet (5.3, `weggelassen` je Status). Zwei Boxen mit verschieden großen Karten haben verschiedene Mengen. Der Filter in `serien/list` braucht
  die Regel: Vereinigung, Schnittmenge oder je Box? Dafür gibt es keine Eingabe (`filter` hat heute feste Werte, `bibliothek.js:15`).
- Die Plakette „Neu“ (Grund) bedeutet 30 Tage, der Filter „Neu“ bedeutet 14 Tage (`const.py:131`). F4 schlägt „getrennt lassen“ vor. In der Oberfläche sind das zwei Dinge unter einem Namen.
  Vorschlag: Die Plakette „Neu (30 Tage)“ oder „Neu auf der Box“ nennen.
- `auswahl_grund` in der Kurzform: Bei einem Folgen-Ziel gilt der Grund nur für eine Folge. Das Feld sagt für die Serie dann „tobie“, obwohl der Rest nicht auf der Box ist.
  Ein Feld `auswahl_umfang: "ganz" | "folge"` oder eine Folgenliste fehlt.
- Eine Warnung auf der Startseite (`start.js`) ist mit dem Zugriff auf Box-Status Teil der neuen Ausgabe; die Fähigkeit `auswahl` sollte auch sie abdecken.

**Vorschlag:** Eine Tabelle „Neue und geänderte Ausgaben“ (Befehl, Feld, Typ, Recht, Ereignis) in den Entwurf, wie in `altersfilter.md` Abschnitt 4.

### GH-17 · mittel · Das Statusfeld `weggelassen` hat keine Obergrenze

**Stelle:** 5.3.

**Beleg:** `mqtt-v1.md:72` begrenzt Nachrichten auf 64 KiB. Der Status ist retained und wird bei jeder Änderung neu gesendet. `weggelassen` ist eine ungezählte Liste von
12-stelligen IDs (rund 15 Bytes je ID mit Anführungszeichen und Komma). Bei einigen Hundert weggelassenen Einträgen sind das mehrere KB in **jeder** Statusmeldung, auch wenn nur die Lautstärke wechselt.

**Vorschlag:** Nur eine Zahl (`weggelassen_anzahl`) und die ersten 20 IDs im Status, die vollständige Liste in einem eigenen, seltenen Thema oder gar nicht (HA kann sie aus `auswahl` und `speicher_gesamt_mb` nachrechnen,
wenn die Box die Reihenfolge einhält: „alles ab Position N weggelassen“ reicht dann als Zahl `genommen`). Das macht F3 (streng nach Vorrang) zur Voraussetzung. Mit „kleinere spätere noch nehmen“ (F3-Alternative) bräuchte es die Liste.

### GH-18 · niedrig · Vertragsliste in Abschnitt 7 ist unvollständig

**Stelle:** 7.

**Beleg und Lücken:**
- `docs/designs/altersfilter.md:22` nennt „Änderungen an Box, MQTT oder Sync“ ausdrücklich als **Nicht-Ziel**. Das Design muss einen Nachtrag bekommen, dass die Altersgrenze der Auswahl diesen Satz teilweise aufhebt.
- `ha-websocket-v1.md` braucht: Zeile in der Befehlsübersicht (`:392`), in der Stufentabelle (`:245`), die Fähigkeit in 14.1 (`:3005`), Fehlercodes (wenn Befehl 67 neue hat), die Beschreibung in 3.15 und die Änderung bei
  `einstellungen/set` (Abschnitt 3.11, `:1401`).
- `data-model.md`: Zeile 623 („Die Box ignoriert … `alter_hand`“) um `auf_boxen` und `eingang_am` erweitern; Abschnitt 1.6 („Wer schreibt welche Datei“) um die Auswahl; die Größenangabe `KONFIG_MAX_BYTES`.
- `docs/designs/box-software.md` (Baustein Sync) beschreibt noch „spiegelt den ganzen Ordner“; und `docs/designs/ha-oberflaeche.md` die Seiten Bibliothek, Serie, Geräte. Beide fehlen in 7.
- `mqtt-v1.md`: Abschnitt „1“ nennt 256 KiB für `tobibox/config` (`:72`); GH-2 verlangt dort die Aufteilung.

**Vorschlag:** Die Tabelle in 7 um diese Zeilen erweitern, damit AW1 vollständig ist.

### GH-19 · niedrig · Kleine Ungenauigkeiten in 4.1

**Stelle:** 4.1.

**Beleg und Vorschläge:**
- „Gesperrte Tobies und Aktionen zählen nicht.“ Gesperrte Tobies stehen **nicht** in `zuordnungen` (`data-model.md:364`); der Satz ist für sie leer. Aktionen haben kein `serie` und fallen ohnehin weg.
- „genau eine“ Überraschungs-Serie: `Medien.ueberraschung_status()` kennt `fehlt`, `leer`, `mehrere` (`media.py:1122-1129`). Bei `mehrere` meldet die Box heute `ueberraschung_ungueltig` (`box/src/tobibox/library.py:322`), weil sie nur
  **eine nicht leere** akzeptiert (`session.py:163-168`). Der Entwurf sollte sagen: Bei `mehrere` sendet HA **alle**, das Problem bleibt sichtbar (und HA warnt).
- Die Altersgrenze („≤“) und `eintrags_alter` sind richtig übernommen (`media.py:200-208`).
- Die Reihenfolge der Stufen 1 bis 5 stimmt mit S5 überein.

### GH-20 · niedrig · Kurze Tests und Abnahme

**Stelle:** 8.

**Vorschlag:** Folgende HA-Tests fehlen: Neuberechnung zweimal ergibt **eine** Revision (GH-1); Größe überschritten wird gekürzt statt `konfig_zu_gross` (GH-2); Prüfung mit unlesbarem Ordner ändert die Auswahl nicht (GH-3);
`aus_export`/`neu_ausrollen` rechnen die Auswahl neu (GH-5); `einstellungen/set` mit `erwartet_revision` nach einer reinen Auswahl-Änderung (GH-6); Zusammenführen mit Häkchen (GH-14); Mehrfach-Folgenziele einer Serie (GH-12).

## Beantwortung der Prüffragen in Kurzform

- **Fakten:** Zeilenangaben bis auf die in „Faktencheck“ genannten stimmen. Befehl 67 frei. Fähigkeit passt zu 14.1.
- **Berechnung 4.1–4.3:** Vorrang und Doppelte tragen, Sortierung ist nicht stabil (GH-11), Folgen-Ziele sind lückenhaft (GH-12), gesperrte Tobies bedeutungslos (GH-19), Überraschungs-Serie bei `mehrere` unklar (GH-19), Auslöser und Atomarität fehlen (GH-7), Revisionsregel ist mit `stand` und 1-%-Regel nicht umsetzbar (GH-1).
- **Feld `auswahl` (4.5):** Größe unterschätzt (GH-2), Export und Stände leiden (GH-4), `aus_export`/`neu_ausrollen` verlieren es (GH-5), ältere Stände können ein veraltetes Feld tragen (GH-5), Konfliktschutz kollidiert nicht logisch, aber praktisch (GH-6).
- **`eingang_am`:** GH-13. **`auf_boxen`:** GH-14. **Größe:** GH-15. **HA-Seite und Rechte:** GH-9, GH-16. **Lücken für „Bau ohne Rückfragen“:** GH-8, GH-10, GH-16, GH-18.

## Gesamteinschätzung

Die Idee trägt: HA berechnet, die Box setzt um, und die Berechnung selbst (Stufen, Eintrags-Alter, Größen aus dem Speicher) ist mit dem vorhandenen Code gut machbar. Das größte Risiko liegt **nicht** in der
Rechnung, sondern im Transportweg P2: Die Auswahl in `config.json` zu legen vermischt „berechnet“ und „von Menschen geändert“ in einer Revision. Das kostet die früheren Stände (GH-4), belastet den Konfliktschutz
(GH-6), erzeugt mit `stand` Revisionsflut (GH-1) und kann bei Größenüberschreitung das Zuordnen blockieren (GH-2). Zusammen mit dem zweiten Risiko, dass eine **unvollständige** Prüfung eine gültige, aber zu kleine Auswahl erzeugt, die die Box
löscht (GH-3), und dem Rückfallverhalten P7 (GH-5) sind das die vier Punkte, die vor dem Bau entschieden werden müssen. Die übrigen Befunde sind Lücken in der Beschreibung, keine Denkfehler. Mit einem eigenen Thema oder einer
sauber herausgelösten Revision (GH-4) und den Schutzregeln aus GH-3 ist der Entwurf baubar.
