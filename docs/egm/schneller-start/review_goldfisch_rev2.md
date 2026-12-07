# Schneller Start: Review Goldfisch zu Rev. 2

Gegenstand: `design_draft.md` Rev. 2 (Zeilenangaben `D:n` = dieses Dokument). Gelesen: Entwurf, `concepts_brief.md`, `resolve.md`, beide Reviews der Rev. 1, Code unter `box/src/tobibox/` (`auswahl.py`, `sync.py`, `library.py`, `pointer.py`, `session.py`, `events.py`) und `homeassistant/custom_components/tobibox/` (`auswahl.py`, `media.py`, `mqtt.py`). Nicht geprüft: ffmpeg, MPD und rsync am echten Gerät.

Zählung: **4 hoch, 10 mittel, 4 niedrig** (18 Befunde). Alle Befunde der Rev. 1 (BX1 bis BX18, HA1 bis HA15) und R1 bis R5, P1 bis P19 sind im Kern eingearbeitet. Was davon fehlt oder nur halb steht, ist in R2-11 bis R2-14 und R2-18 gesammelt.

---

## Teil 1: Neue Probleme der Rev. 2 (Aufgabe 2)

### Hoch

#### R2-1 (hoch): Ein „ersetztes Original“ wird nie gelöscht, solange der Tobie liegt oder spielt (5.4, Abnahme 8)

- **Abschnitt:** 5.4 (`D:221-223`), Abnahme 8 (`D:315`).
- **Befund:** Der Plan nimmt jeden Ordner aus der Löschliste, der „fest“ ist. `rechne_plan` überspringt `unloeschbar_ordner = fest | geschuetzt_ordner | auswahl.geschuetzt` ganz (`box/src/tobibox/auswahl.py:466`, `:473`, `:538`). `fest` enthält den **ganzen Serien-Ordner** der spielenden Serie, der Warteschlange und des liegenden Tobies (`box/src/tobibox/sync.py:903-926`). `_loesche_einheit` lehnt zusätzlich jede Einheit ab, deren `u.ordner` in `_feste_ziel_ordner()` steht (`sync.py:1031`). Die neue Löschart sitzt aber genau in diesem Ordner: Das ersetzte Original liegt im Serien-Ordner des Tobies, der es gerade (als Kopie) spielt.
- **Folge:** Abnahme 8 („Original ist nach dem Umstieg gelöscht“) scheitert mit dem Test-Tobie auf der Box. Im Alltag bleibt das Original (bis 180 MB) liegen, solange der Tobie aufliegt. Der Platzgewinn (Abschnitt 1, „weniger auf den Boxen“) tritt erst nach dem Abnehmen des Tobies ein. Der Spitzenbedarf (5.3) verschärft das.
- **Vorschlag:** In 5.4 schreiben: Die beiden neuen Löscharten gelten **je Folge** und nicht je Ordner. Die Festigkeit des Ordners (`fest`, `_feste_ziel_ordner`) schützt sie nicht. Es schützt nur der MPD-Pfadvergleich auf die Folge (`_loesche_einheit`, Pfad `ordner/folge` bzw. `ordner/.box/folge`). Dazu ein Test: Tobie liegt, Kopie vollständig, Original wird gelöscht.

#### R2-2 (hoch): Fällt eine Voraussetzung kurz weg, räumen die Boxen alle Kopien ab und holen alle Originale neu (4.1, 5.1, 5.4, 11)

- **Abschnitt:** 4.1 „Voraussetzungen vor jedem Bau“ (`D:107`), 5.1 (`D:174-185`), 5.4 (`D:224-225`), 11 (`D:340`).
- **Befund:** Der Entwurf sagt nicht, was mit **schon veröffentlichten** `kopien` geschieht, wenn eine Voraussetzung später nicht mehr gilt. Beispiele: HA startet neu und die Boxen haben ihren (retained) Status noch nicht geliefert, ffmpeg-Selbstprüfung (E7) schlägt nach einem HA-Update fehl, eine Box wird abgeschaltet und meldet nichts, der Store geht verloren. `ha/auswahl.py:_serien_daten` rechnet nur aus Speicher und Store (`homeassistant/custom_components/tobibox/auswahl.py:605-630`). Fällt `kopien` aus der Auswahl, ist das Original auf den Boxen nicht mehr ausgeschlossen (5.2). Die Box holt es wieder (Hotspot: 180 MB), und die Löschart „Kopie ohne Eintrag“ (5.4) räumt danach die Kopien ab, **und sie zählt in die Löschgrenzen**. Bei 89 Folgen sind das Gigabytes in beide Richtungen und die 25-%-Grenze löst `wartet_bestaetigung` aus (`sync.py:957-975`).
- **Vorschlag:** (a) Die Voraussetzungen in 4.1 gelten nur fürs **Neu-Anlegen** (Bau und neu in `kopien` aufnehmen), nie fürs Entfernen. Entfernt wird eine Folge aus `kopien` nur aus fachlichem Grund (Original veraltet oder gelöscht, Kopie weg, Folge abgewählt). (b) „Kopie ohne Eintrag“ löscht erst, wenn die Folge **mindestens 24 h** (oder einen Revisionswechsel mit stabilem Store) nicht in `kopien` stand; „sofort“ nur bei abgewählter Folge. (c) In 10 als Risiko aufnehmen.

#### R2-3 (hoch): „Alle eingerichteten Boxen müssen die Fähigkeit melden“ blockiert alles, solange Box 2 fehlt (4.1, 11, Abnahme)

- **Abschnitt:** 4.1 (`D:107`), 11 (`D:340-341`), 10 („Box ohne Kopie-Fähigkeit“, `D:327`).
- **Befund:** Abnahme 1 bis 9 laufen an Box 1. Box 2 ist laut `CLAUDE.md` (Ladeschutz, „offen … Box 2“) noch nicht fertig. Steht sie in `hub.boxen` (eingerichtet), aber ohne neue Software oder ohne Status, baut HA nichts und meldet kein `kopien`, also kann S3 an Box 1 nicht stattfinden. Das Design sagt nur „Box 2, sobald sie in Betrieb geht“ (`D:340`), definiert aber nicht, wann eine Box „eingerichtet“ ist und was bei einer Box gilt, die wochenlang offline ist. `box_faehig` kommt aus dem Status (`mqtt-v1.md:204`, HA liest es in `homeassistant/custom_components/tobibox/mqtt.py:274`); eine nie gesehene Box hat kein `box_faehig`, eine Box mit altem Stand hat es nicht, eine ausgeschaltete Box hat höchstens einen alten retained Status.
- **Vorschlag:** Entscheidung für Tobias in `resolve.md` aufnehmen, Vorschlag: Die Sperre gilt **je Box**, nicht für alle. HA ordnet `kopien` nur den Boxen zu, die die Fähigkeit melden (oder sendet die Auswahl so, dass eine ältere Box die Kopien nicht holt; das geht bei einer gemeinsamen retained Auswahl schlecht, siehe unten). Praktisch: Bau erlaubt, sobald **mindestens eine** Box es kann, und ein Schalter in HA „Box 2 zählt (noch) nicht“. Das Risiko der alten Box (`ganz`-Einträge holen `.box/` mit, `+ /<ordner>/***`, BX15) bleibt für die alte Box bestehen und wird mit dem Schalter bewusst getragen, oder Box 2 wird vor S3 eingespielt. In jedem Fall muss S3 an Box 1 nicht an Box 2 hängen.

#### R2-4 (hoch): Lesezeichen mitten in der Folge: Zeitbudget und Aufrufzahl passen nicht zu Abnahme 6 (5.5, 5.6, 9)

- **Abschnitt:** 5.5 (`D:229-237`), 5.6 Punkt 3 (`D:247-248`), Abnahme 6 (`D:313`).
- **Befund:** Das Zeitbudget (11 bis 14 s) und der Ein-Aufruf-Start gelten nur für eine **neue Folge bei Stück 1**. Der häufigste Fall am Anfang, ein Bestandstobie mit Lesezeichen mitten im Original (z. B. 40 min), läuft über den Zweig „Lesezeichen in einem späteren Stück: Z0/Z1 wie heute plus `stuecke.json`, dann Start-Stück“ (`D:233`). Das sind **vier** rsync-Aufrufe in Reihe (Z0 `--list-only`, Z1 `serie.json`, `stuecke.json`, Stück k), je 5 bis 8 s Verbindung laut BX12, dazu die Stück-Übertragung: **etwa 25 bis 35 s**. Abnahme 6 verlangt für genau diesen Fall „auch über den Hotspot unter 30 s“. Das Ziel ist so nicht gesichert. Zudem rechnet die Ziel-Phase heute mit Z0 (`sync.py:1281-1290`), das Original steht dort drin; mit dem Ausschluss nach 5.2 fehlt es in der Liste, Z0 muss ohnehin angepasst werden.
- **Vorschlag:** In 5.5 den Lesezeichen-Fall ausdrücklich rechnen und auf höchstens **zwei** Aufrufe bringen: Aufruf 1 holt `serie.json` und `.box/<folge>/stuecke.json` (ohne Z0, Namen sind durch `kopien` und `Ziel.lesezeichen_folge` bekannt); die Ziel-Phase rechnet das Start-Stück aus; Aufruf 2 holt `001.mp3` **nicht**, sondern Stück k (und k+1 gleich mit). Z0 entfällt bei Folgen mit Kopie ganz. Das Budget als zweite Zeile in 5.5, die Abnahme 6 als gesonderter Messpunkt (F4 auch für zwei Aufrufe).

### Mittel

#### R2-5 (mittel): Der Ein-Aufruf-Start kennt die Start-Folge nicht (5.5)

- **Abschnitt:** 5.5 (`D:231-232`).
- **Befund:** Die Start-Folge einer Serie ohne Lesezeichen ist `soll[0]`, und `soll` kommt aus `serie.json` (`box/src/tobibox/sync.py:1314-1324`, `:1341-1348`). `serie.json` soll im selben Aufruf geholt werden. Ohne sie weiß die Box nicht, **welche** `.box/<folge>/…` sie holen soll. Der Ein-Aufruf-Start gilt daher nur für Folgen-Tobies und für Serien-Tobies mit gültigem Lesezeichen in einer Folge mit Kopie. Für den Serien-Tobie ohne Lesezeichen (neu zugeordnet, erster Start) fehlt die Regel.
- **Vorschlag:** In 5.5 festhalten: Ohne Lesezeichen-Folge zuerst `serie.json` allein (ein Aufruf), dann der Ein-Aufruf-Start (zwei Aufrufe), oder HA schreibt die Start-Folge je Serie in die Auswahl (`start`), was ein neues Feld wäre. Die zweite Variante ist teurer; die erste mit Messung F4 festlegen.

#### R2-6 (mittel): Woher kommt die Soll-Liste (`teilfolgen.json` oder `stuecke.json`), und in welcher Reihenfolge kommen die Dateien? (5.3, 5.5)

- **Abschnitt:** 5.3 (`D:205-207`), 5.5 (`D:229-232`).
- **Befund:** 5.3 sagt „Teilfolge, Soll-Liste aus `stuecke.json`“. 5.5 sagt „wie eine Ordner-Folge“. Bei Ordner-Folgen schreibt die Ziel-Phase die Soll-Liste in `var/teilfolgen.json`, **bevor** der erste Track kommt (`sync.py:1328-1339`), und die Bibliothek baut die Pfade als `f"{folge}/{n}"` (`box/src/tobibox/library.py:333`), das wären hier falsche Pfade (`Madagascar.MP3/001.mp3` statt `.box/Madagascar.MP3/001.mp3`). Das Design legt nicht fest, ob die Bibliothek die Soll-Liste **selbst** aus `stuecke.json` liest (dann braucht `teilfolgen.json` für Kopien keinen Eintrag) oder ob die Sync-Schicht sie schreibt (dann muss `library.py:333` und die Schlüsselbildung geändert werden). Beim Ein-Aufruf-Start ist die Liste vor dem rsync gar nicht bekannt.
  Dazu die Reihenfolge: rsync sendet sortiert. `001.mp3` kommt vor `stuecke.json`. Die „Datei da“-Meldung (alle 2 s, `sync.py` `_ziel_schritt`) kann das erste Stück melden, bevor `stuecke.json` lokal liegt. Dann ist die Kopie laut 3.1 „nicht vorhanden“, die Folge fehlt der Bibliothek, und die Sitzung bekommt eine Folge ohne Tracks (K3-Rückfall, `session.py:277-291`). Das Fenster ist klein (`stuecke.json` ist wenige KB), aber es ist ein Rennen genau im Hotspot-Ziel.
- **Vorschlag:** In 5.3 festlegen: Die Bibliothek liest die Soll-Liste einer Kopie immer aus `stuecke.json` (Pfade `.box/<folge>/<datei>`), `var/teilfolgen.json` bleibt für Ordner-Folgen. In 5.5: Die Ziel-Phase meldet „Datei da“ für ein Stück erst, wenn `stuecke.json` lokal gültig ist; bei zwei Aufrufen (R2-4) ist das von selbst erfüllt.

#### R2-7 (mittel): Übertrag: Restregel und Ablauf lesen den gespeicherten Zeiger; 5.6 Punkt 1 und 3 widersprechen sich

- **Abschnitt:** 5.6 (`D:243-252`).
- **Befund:**
  1. `_rest_regel` und `_lesezeichen` holen den Zeiger selbst aus `z.zeiger` (`box/src/tobibox/session.py:371`, `:416`), und die Restregel misst „am gespeicherten Zeiger (vor dem Rücksprung)“ (`session.py:358-361`). Nach 5.6 Punkt 1 wird der umgerechnete Zeiger aber „nur bei der nächsten regulären Speicherung“ gespeichert. Die Restregel sähe dann (Track 0, Position 2400 s) gegen die Dauer von 14 Stücken: `position_s > dauern[0] + REST_TOLERANZ_S` führt zu „dauer_unbekannt“ (`session.py:386-391`), die Regel „Rest unter X s = fertig“ greift bei Übertragenen nie. Die Aussage „erst Rücksprung, dann Übertrag, dann Restregel“ ist mit dem Code nicht erfüllbar, ohne dass der Übertrag den Zeiger **im Zustand** (`z.zeiger`) ersetzt, bevor `_lesezeichen` und `_rest_regel` laufen.
  2. Punkt 1 sagt, der Kern rechne „beim Bilden des `Ziel`“ um. Beim Bilden des Ziels ist die Folge aber **nicht lokal** (`_ziel_fehlt_art`, `session.py:258-291`), und `stuecke.json` liegt noch auf dem NAS. Der Kern kann dort nicht umrechnen. Punkt 3 (die Ziel-Phase rechnet) ist die einzig mögliche Lösung. Punkt 1 muss auf „beim Abspielen“ eingeschränkt werden.
- **Vorschlag:** 5.6 Punkt 1/2 so schreiben: Der Übertrag ersetzt den Zeiger im Zustand beim Laden der Folge (vor `_lesezeichen`); die Speicherung bleibt wie heute. Beim `Ziel` gilt nur Punkt 3. Test: Restregel mit übertragenem Zeiger (Rest 20 s, Rest 200 s).

#### R2-8 (mittel): Knöpfe „zurück“: der „automatische Wechsel“ braucht neuen Zustand und mehrere Stellen (6)

- **Abschnitt:** 6 (`D:264-274`).
- **Befund:**
  1. Automatische Stückwechsel entstehen an **mindestens vier** Stellen: `TrackWechsel` (MPD), `FolgeZuEnde` mit `e.teil` (`box/src/tobibox/session.py:1250-1262`), das Warten am Ende (S4, `session.py:865-885`) und der Weg über eine Lücke. `pointer.zurueck` ist rein (`pointer.py:253-258`) und kennt keine Zeit. Der Zustand hat kein Feld „Abschnitt begann automatisch“. Das Design sagt nur „als Eingabe“ (`D:274`).
  2. Die Formulierung „unter 3 s im Abschnitt: voriger Abschnitt, außer in den ersten 3 s nach einem automatischen Wechsel“ beschreibt **dasselbe Zeitfenster zweimal**. Gemeint ist offenbar: Begann der Abschnitt automatisch und ist die Position unter 3 s, dann von vorn; sonst die alte Regel. Das sollte so dastehen, sonst entstehen zwei Implementierungen.
  3. Maßstab sollte die **Abspielposition** sein, nicht die Uhr (Pause, Warten auf ein fehlendes Stück (S4) zählen sonst mit). `jetzt.mono` läuft in der Pause weiter.
- **Vorschlag:** Zustand `abschnitt_auto: bool` (gesetzt bei jedem automatischen Wechsel, gelöscht bei Vor, Zurück, Sprung, neuem `Abspielen`). Regel: `zurueck` bei `kopie_art=abschnitte`, sichtbar: `position < 3 s` und nicht `abschnitt_auto` → voriger Abschnitt; sonst derselbe von vorn. Tests für alle vier Wechselwege und für „zurück, zurück“ (zweiter Druck geht zum vorigen Abschnitt).

#### R2-9 (mittel): Der Kapitel-Zweig ist an mehreren Stellen unvollständig (4.2, 3.1, 6, 9)

- **Abschnitt:** 4.2 Schritt 2 (`D:117-121`), 3.1 (`D:68-91`), 6 (`D:270-272`).
- **Befund:**
  1. **Schema:** 6 verlangt ein Feld `kapitel` (Nummer) je Stück. In 3.1 (Beispiel und Tabelle, `D:68-86`) fehlt es. Ohne dieses Feld gelten laut 6 „gleicher Titel und Kapitelnummer“, und `titel` ist in der Tabelle als „Kapiteltitel, sonst null“ beschrieben. Kapitel mit gleichem Titel (z. B. „Kapitel“) lassen sich nicht trennen.
  2. **Erstes Stück:** R3 verlangt etwa 2 min. Bei `kopie_art = kapitel` ist das erste Stück das erste Kapitel (bis zu 10 min = 9,6 MB bei 128 kbit/s, über das Relais etwa 13 s). Das reißt das Zeitbudget 5.5, das mit 2 MB rechnet. Die „Marken bei 2 min“ gelten nur in der Pausen-Variante.
  3. **Zusammenlegen:** „Ein Kapitel unter 20 s wird mit dem folgenden zusammengelegt“: Das zusammengelegte Stück hat zwei Kapitelnummern und zwei Titel. Was ist mit einem **letzten** Kapitel unter 20 s?
  4. **Schnitte mitten im Ton:** Kapitel-Anfänge liegen nicht in Pausen. Abnahme 5 hört „einen harten Schnitt, falls es einen gibt“; die Kapitel-Schnitte sind aber immer „hart“. Bei `-reservoir 0` ist nur der Bit-Reservoir-Fehler beseitigt, nicht der fehlende MDCT-Überlapp am ersten Rahmen jedes Stücks (kurzes Knacken möglich).
  5. **Test:** R4 verlangt „Tests mit erzeugten Dateien mit Kapiteln“. Die Abnahme (9) hat keine Datei mit Kapiteln; Abnahme 7 („alle drei Zeilen“) braucht aber eine. In 11 steht nichts über das Erzeugen der Testdateien.
- **Vorschlag:** 3.1 um `kapitel` (int, nur bei `kapitel`) ergänzen. Beim ersten Kapitel über 3 min zusätzlich an der Pause-Marke bei 2 min schneiden (zählt für die Knöpfe als dasselbe Kapitel). Zusammenlegen: das Stück trägt Titel und Nummer des **ersten**; das letzte Kapitel unter 20 s geht an das vorige. In Abnahme 5 ausdrücklich einen Kapitelschnitt mitten im Ton hören; in 9 eine erzeugte Testdatei mit Kapiteln (ffmpeg, Metadaten) aufnehmen.

#### R2-10 (mittel): Der Nur-Schneiden-Zweig hat den Reservoir-Fehler weiter, auch beim harten Schnitt (4.2 Schritt 3, 10)

- **Abschnitt:** 4.2 Schritt 3 (`D:123-128`), 10 (`D:322-323`).
- **Befund:** `-reservoir 0` wirkt nur beim Neu-Kodieren. Der `-c copy`-Zweig (Original höchstens 160 kbit/s, etwa 40 % laut Rev. 1, oder ohne `libmp3lame`) behält die Bit-Reservoir-Verweise des Originals. Das erste Bild eines Stücks verweist dann auf Daten des vorigen Stücks (1 bis 2 Rahmen, 26 bis 52 ms Fehler). In einer Pause hört man es nicht, beim Rückfall „harter Schnitt“ an der Marke (`D:121`) schon. Diesen Rückfall gibt es im Copy-Zweig weiterhin.
- **Vorschlag:** Im Copy-Zweig **kein** harter Schnitt: Fenster auf ±300 s erweitern, sonst die betroffenen Marken auslassen (längeres Stück) oder das Stück einzeln neu kodieren. In 10 benennen. Abnahme 5 muss je einen Copy-Fall (≤160 kbit/s) und einen Re-Encode-Fall enthalten.

#### R2-11 (mittel): Löschart und Löschgrenzen: die Umsetzung im Plan fehlt, und eine Angabe stimmt nicht (5.4)

- **Abschnitt:** 5.4 (`D:218-225`).
- **Befund:** Der Entwurf sagt, die Art „zählt nicht in die Löschgrenzen“. Im Code stehen dem drei Dinge im Weg, die das Design nicht nennt:
  1. `Plan.loesch_bytes` summiert die ganze `loeschliste` (`box/src/tobibox/auswahl.py:392-393`) und dient **zugleich** für die 25-%-Grenze (`sync.py:957-975`) und für die Platzrechnung (`sync.py:1139`: `frei + geplantes_loeschen - reserve`). Das ersetzte Original muss beim Platz zählen und bei der Grenze nicht: zwei Summen.
  2. Vorab-Löschen gilt nur, „wenn nötig“ (Schritt 6), und das Aufräumen am Ende löscht nur `u.art == "a"` (`sync.py:1181`). Eine neue Art würde sonst nie ausgeführt.
  3. `sp.protokolliere_loeschen(u.bytes, wall)` schreibt jede Löschung in das 24-h-Protokoll (`sync.py:1053`). Sonst zählen die ersetzten Originale am nächsten Tag doch mit.
  4. Die Angabe „20 % der Dateien“ (`D:223`) gehört zum rsync-Trockenlauf (`zu_viele_loeschungen`, `sync.py:1127`), nicht zu den Plan-Löschungen. Die neuen Arten löschen nicht über rsync und sind davon unberührt; „Kopie ohne Eintrag“ zählt in die 25 % (Bytes), nicht in die 20 %.
- **Vorschlag:** 5.4 um drei Sätze ergänzen: eigene Art `r` (ersetztes Original) mit eigener Summe `loesch_bytes_ohne_grenze`; Ausführung am Ende wie `a`; kein Eintrag im 24-h-Protokoll. Den Satz zu den 20 % streichen oder auf rsync beziehen.

#### R2-12 (mittel): Der Rückfall auf das Original gilt nur in der Ziel-Phase, nicht im Hauptteil (5.2, 5.5)

- **Abschnitt:** 5.2 (`D:189-201`), 5.5 (`D:234`).
- **Befund:** BX8 (c) verlangte, dass eine Folge in `kopien` nur zählt, wenn die Quellenliste `stuecke.json` zeigt, sonst das Original gilt, „für Filter und Ziel-Phase“. Rev. 2 setzt das nur für die Ziel-Phase um (`D:234`). Der Filter des Hauptteils (5.2) schließt das Original **immer** aus, wenn der Name in `kopien` steht. Fehlt `.box/<folge>/stuecke.json` auf dem NAS (Fenster beim Neubau, HA-Store und Platte weichen ab, Umbenennen nach 4.2 Schritt 6 oder Löschen nach 4.4 vor der neuen Revision, die wegen Bündelung (P9) bis zu 15 min brauchen kann), holt die Box gar nichts und hat nichts. `D:158-159` und `D:155` nehmen zuerst aus `kopien`, aber ohne Warten auf die Revision.
- **Vorschlag:** In 5.2: Die Filterzeilen für `kopien` nur für Folgen, deren `stuecke.json` in der Quellenliste des Laufs steht (die Liste gibt es schon, `quelle.dateien`). Sonst Original wie ohne `kopien`. In 4.4 „zuerst aus `kopien` nehmen“ von der 15-min-Bündelung ausnehmen (siehe R2-15).

#### R2-13 (mittel): Zugesagte Prüfungen stehen nicht in der Abnahme oder den Tests (4.3, 5.2, 9)

- **Abschnitt:** 4.3 (`D:147`), 5.2 (`D:189-190`), 9 (`D:307-316`).
- **Befund:**
  1. 4.3 sagt „Prüfpunkt in der Abnahme“ (liest `rsgain` `.box/`?). Die Abnahme 1 bis 9 hat keinen solchen Punkt. Ebenso fehlt: HA15 „Ordnername endet auf `.MP3`“ (QNAP-Indexer, Skripte, die `*.MP3` suchen), und die Probe, ob jedes Stück die ReplayGain-Tags trägt (`ffprobe`), denn der Segment-Muxer muss die globalen Tags in jede Datei schreiben.
  2. P3 verlangt „Test mit echtem rsync“. 5.2 sagt nur „mit rsync geprüft im Review“. Es steht kein Test in `box/tests` in 11 oder 5.2.
  3. R4 verlangt Tests mit erzeugten Kapitel-Dateien (siehe R2-9).
  4. BX15 verlangt das Verhalten einer alten Box. Abnahme enthält es nicht (nur Risiko 10).
- **Vorschlag:** Abnahme um vier Zeilen ergänzen: (10) `rsgain`-Lauf nach dem Bau: `.box` unverändert; (11) `ffprobe` aller Stücke: Tags vorhanden und gleich; (12) Box ohne Fähigkeit: Verhalten dokumentiert; (13) echter-rsync-Test der Filterreihenfolge als automatischer Test in S1.

#### R2-14 (mittel): Abschnitt 7 ist lückenhaft (Verträge)

- **Abschnitt:** 7 (`D:276-287`).
- **Befund:** Gegenüber den Vorschlägen aus BX (Tabelle „Verträge, die der Entwurf vergisst“) und dem Code fehlen:
  - `docs/data-model.md` zu `var/teilfolgen.json` (Schlüssel und Pfadform für Kopien, siehe R2-6) und zu `var/auswahl.json` (`kopien` in der gespeicherten Auswahl, Prüfung beim Laden).
  - `docs/protocol/mqtt-v1.md` 3.3: der Wert `boxkopie` in `box_faehig` (`mqtt-v1.md:204`). 7 nennt nur „Mindestversion der Box“; 11 sagt „Meldet im Status, dass sie Kopien kann“. Die Fähigkeit in `box_faehig` ist das bestehende Muster (`box/src/tobibox/ha.py:610`), eine Versionsprüfung wäre ein zweiter Weg. Ein Weg festlegen.
  - `docs/designs/gehoert.md`: Bedeutung von `folge_dauer_s` und Track bei Folgen aus Stücken (5.7 beschreibt es, aber 7 nennt das Dokument nicht).
  - `ha/hoerkopie.py:6` (Modulkopf mit dem Satz „Box bekommt immer das Original“) und `docs/data-model.md` 1.6 sind genannt, der Modulkopf nicht.
  - Texte: `frontend/seiten/technik.js` für die Schlangenlänge (`hello.grenzen`).
- **Vorschlag:** Tabelle 7 um diese Zeilen ergänzen; S0 gilt erst als fertig, wenn alle diese Verträge stehen.

### Niedrig

#### R2-15 (niedrig): Bündeln (P9) und „zuerst aus `kopien` nehmen“ (4.4) brauchen eine klare Unterscheidung

- **Abschnitt:** 5.1 (`D:184-185`), 4.4 (`D:155`).
- **Befund:** 5.1 bündelt „Änderungen an `kopien` aus dem Bestandslauf“ auf 15 min. 4.4 verlangt „zuerst aus `kopien` nehmen, dann `.box/<folge>/` löschen“. Wenn das Entfernen mitgebündelt wird, löscht HA die Dateien, bevor die Boxen es wissen (R2-12). Das Design sagt nicht, dass Entfernen sofort veröffentlicht wird und wie HA das „zuerst“ sicherstellt (Rückmeldung der Revision durch die Boxen gibt es nicht, nur `vorgeschichte_melden`).
- **Vorschlag:** In 5.1: Hinzufügen darf gebündelt werden, **Entfernen nie**. In 4.4: nach dem Veröffentlichen (PUBACK) wenige Sekunden bis zum Löschen; wegen R2-12 ist das ohnehin ungefährlich.

#### R2-16 (niedrig): `lesezeichen_position_s` mit oder ohne Rücksprung (5.6)

- **Abschnitt:** 5.6 Punkt 2 und 3 (`D:246-248`).
- **Befund:** Punkt 2 legt fest: erst 3 s zurück, dann umrechnen. Punkt 3 sagt nur, `Ziel` bekomme `lesezeichen_position_s`. Ob die Position mit oder ohne den Rücksprung in das Ziel geht, steht nicht da. Rechnet die Ziel-Phase mit der Roh-Position, holt sie bei Position = `start_s[k] + 1 s` das Stück k, der Kern landet aber nach dem Rücksprung in Stück k−1. Das Stück k−1 fehlt dann (S4-Warten, im Hotspot Sekunden bis Minuten).
- **Vorschlag:** `lesezeichen_position_s` ist die **wirksame** Position (nach Rücksprung und Ablauf), wie `lesezeichen_track` „der wirksame Start“ ist (`box/src/tobibox/events.py:75-80`). Test dazu.

#### R2-17 (niedrig): Knöpfe verhalten sich anders, solange die Box noch das Original spielt (6)

- **Abschnitt:** 6 (`D:260-274`).
- **Befund:** Die Knopf-Regeln hängen an `kopie_art` aus `stuecke.json`. Spielt die Box bis zur Vollständigkeit das Original (5.3), gilt für denselben Tobie „vor = nächste Folge / Hinweiston“ und „zurück = von vorn“. Nach dem Umstieg springt „vor“ plötzlich zum nächsten Abschnitt. Das ist im Design nicht benannt; Kinder merken es. Außerdem fällt die Regel in `ci` 9 Punkt 12 zusammen mit dem Wechsel der Fassung (BX9), der erst beim nächsten `Abspielen` gilt.
- **Vorschlag:** Einen Satz in 6: „Solange das Original spielt, gilt das Verhalten wie heute; die Abschnitte gelten ab dem nächsten `Abspielen`.“

#### R2-18 (niedrig): Kleinigkeiten und nicht übernommene Randpunkte der Rev. 1

- **Kontingent:** 4.1 nennt „Kontingent `.box` nicht überschritten“ ohne Wert. Rev. 1 hatte 30 GB (HA9.2, BX18). Der Wert oder die Konstante (`ha/const.py`-Muster) gehört in 4.1 oder 4.5.
- **Papierkorb-Größe (HA12):** `papierkorb_anlegen` und `loesche_baum` rechnen `.box` nicht mit; `groesse_bytes` im Papierkorb ist zu klein. Rev. 2 übernimmt nur `_index_neu` (`D:162`). Eine Zeile in den Notizen von `dm` 5a.
- **`cover.py:321` (HA12):** Test, dass `.box` nie in einen Cover-Pfad rutscht, fehlt.
- **HA6.2:** `stat_folge` liefert keinen `mtime` (`homeassistant/custom_components/tobibox/media.py:329-343`); die Prüfung „Kopie passt zum Original“ nutzt laut 4.4 `pruefung_signatur` (hat `st_mtime_ns`, `media.py:366-373`). Das reicht, aber nur zu den Zeitpunkten `medien/pruefen` und Start. Zwischen zwei Prüfungen kann `kopien` ein Original melden, das schon ersetzt ist. In 4.4 sagen, wie oft `medien/pruefen` läuft, oder dass das ausreicht.
- **Ordnername `Madagascar.MP3`:** siehe R2-13 Punkt 1.

---

## Teil 2: Befunde der Rev. 1, die in Rev. 2 fehlen, falsch oder widersprüchlich sind (Aufgabe 1)

Alle übrigen Befunde (BX1 bis BX18, HA1 bis HA15) und Entscheidungen (R1 bis R5, P1 bis P19) sind in Rev. 2 an der genannten Stelle richtig und vollständig. Nur die folgenden nicht:

| Nr. | Befund / Entscheidung | Stand in Rev. 2 | Siehe |
|---|---|---|---|
| BX1 / P2 | Löschart „ersetztes Original“ | Beschrieben (5.4), aber im Code nicht ausführbar, solange der Ordner fest ist; Ausführung und Grenzsumme fehlen | R2-1, R2-11 |
| BX6 / R1 | Grenze zählt nicht | Satz da (5.4), Umsetzung (zwei Summen, 24-h-Protokoll) nicht; „20 % der Dateien“ falsch zugeordnet | R2-11 |
| BX8 (c) / P7 | Rückfall, wenn `stuecke.json` auf dem NAS fehlt | nur Ziel-Phase (5.5), nicht Hauptteil (5.2) | R2-12 |
| BX12 / P10 | Zeitbudget | nur Fall „neue Folge“ gerechnet; Lesezeichen-Fall (Abnahme 6) fehlt | R2-4, R2-5 |
| BX14 Punkt 5, 8 / P4 | Reihenfolge Rücksprung, Übertrag, Restregel | mit dem Code (Restregel liest gespeicherten Zeiger) nicht erfüllbar; Punkt 1 widerspricht Punkt 3 | R2-7, R2-16 |
| BX15 / P12 | alte Boxen | Reihenfolge der Einführung festgelegt, aber blockiert bei Box 2 offline und die Abnahme an Box 1 | R2-3 |
| BX16 / R2 | Knopf „zurück“ | Regel steht, Formulierung doppelt, neuer Zustand und Wechselwege nicht benannt | R2-8 |
| BX17 / P13 | Reservoir | nur für Neu-Kodieren; Copy-Zweig und Kapitel-Schnitte ungelöst | R2-9, R2-10 |
| BX18 / P18 / HA9.2 | Kontingent | Wert fehlt | R2-18 |
| HA1 / P11 | rsgain `.box`, Tags prüfen | 4.3 verweist auf die Abnahme, Abnahme hat den Punkt nicht | R2-13 |
| HA6.4 / P7 | zuerst `kopien`, dann löschen | Reihenfolge steht (4.4), Warten auf die Revision und Bündelung ungeklärt | R2-12, R2-15 |
| HA11 / P17 | Tabelle 7 | `var/teilfolgen.json`, `var/auswahl.json`, `box_faehig` in `mqtt` 3.3, `gehoert.md`, Modulkopf `hoerkopie.py:6` fehlen | R2-14 |
| HA12 | Papierkorb-Größe, `cover.py` | nicht übernommen | R2-18 |
| HA13 / R4 | Kapitel gleich mitbauen | Weg beschrieben; Schema (`kapitel`), erstes Stück, Zusammenlegen, Testdatei fehlen | R2-9 |
| HA15 | Ordnername `.MP3`, Rechte | Rechte in Abnahme 2; Ordnername nicht | R2-13 |
| P3 | Test mit echtem rsync | als Test nicht gefordert | R2-13 |

---

## Teil 3: Baubarkeit der Reihenfolge S0, S1/S2, S3 und Lücken in Abschnitt 7 (Aufgabe 3)

**Grundsätzlich baubar.** S1 (Box) und S2 (HA) hängen nur an den Verträgen `stuecke.json`, `kopien` und `box_faehig`. Das Parallelbauen nach S0 ist möglich, wenn S0 das Schema von `stuecke.json` (inklusive `kapitel`, siehe R2-9) und die Pfadform der Soll-Liste (R2-6) festschreibt.

Was fehlt oder zu klären ist:

1. **S0 ist unvollständig**, solange Abschnitt 7 die Zeilen aus R2-14 nicht hat. Besonders `kapitel`, Soll-Liste/Pfade, `box_faehig: boxkopie`.
2. **Testdaten für S1:** Die Box-Seite (Bibliothek, Plan, Ziel-Phase, Übertrag, Knöpfe) braucht Kopien mit `stuecke.json` zum Testen, bevor HA baut. Dafür fehlt ein kleiner Erzeuger (Skript, das aus einer mp3 ein `.box/<folge>/` mit 3 Stücken baut, mit und ohne Kapitel) in S0 oder S1. Ohne ihn hängt S1 faktisch an S2.
3. **Echter rsync-Test** (P3) gehört in S1, als eigener Punkt.
4. **S3 an Box 1** geht nur, wenn die Sperre aus R2-3 nicht an Box 2 hängt.
5. **Messung F4** (vor dem Bau) muss auch den Zwei-Aufruf-Weg des Lesezeichen-Falls (R2-4) und die Reihenfolge `stuecke.json` / Stück messen.
6. **Abnahme 9** (Original in HA ersetzen) kollidiert mit R2-2, wenn die Box das Original neu holt, und mit R2-12; der Ablauf muss zur Regel „Entfernen sofort, Löschen später“ passen.
7. **Rechenzeit:** Abnahme 1 misst sie erst nach dem Bau; der Bestandslauf (89 Folgen) sollte vor S3 mindestens für eine Folge gelaufen sein, sonst ist „unter 10 s zuhause“ nicht prüfbar.

---

## Geprüft und richtig (Auswahl)

- Filterreihenfolge in 5.2 entspricht dem Befund BX10 und der Vereinigung bei gleichem `ordner` (`fasse_zusammen`).
- Der Name `kopie_art` ist frei (`pointer.Art` ist nur `serie`/`folge`, `pointer.py:33`).
- `Serie.soll` ist die richtige Quelle für „nur eine Folge“ (`pointer.folgen_von`, `pointer.py:51`).
- `auswahl_id` nur mit vorhandenem Feld hashen (`homeassistant/custom_components/tobibox/auswahl.py:255-259`): Der Vorschlag lässt alte Hashes gleich.
- Abnahme-Punkt 2 (Rechte für `.box`) ist da (HA15).
- `.box/` bleibt bei `scanne_lokal` und `einheiten_im_ordner` sichtbar bzw. unsichtbar wie in 5.3 angenommen (`box/src/tobibox/auswahl.py:289-313`, `:324-340`): Dateien unter `.box` zählen in `lokal_bytes_ordner`, ihre Einheit nicht.
