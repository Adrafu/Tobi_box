# Spielen während des Syncs (W1): Resolve

Stand 04.12. · EGM-Schritt 4 · Grundlage: `design_draft.md` Rev. 1, `review_goldfisch_sync.md` (G1 bis G14),
`review_goldfisch_kern.md` (K1 bis K22). Ergebnis: `design_draft.md` Rev. 2.

## 1. Entscheidungen von Tobias (04.12.)

| Nr. | Frage | Antwort Tobias |
|---|---|---|
| K3 | Serie ist auf der Box, nur die Folge am Lesezeichen fehlt. Was nach „geht nicht“ oder 2 Minuten? | **Warten, sonst nächste Folge.** Erst warten wie S1 (Ton, Ring). Geht Holen nicht oder dauert es über 2 Minuten: die nächste vorhandene Folge der **eigenen** Serie (wie heute). Keine Überraschung, kein späteres Umschalten. |
| K14 | Folgen aus einem Ordner mit mehreren Tracks: worauf wartet das Kind? | **Erster Track reicht.** Die Box spielt ab dem ersten fertigen Track am Lesezeichen; der Rest kommt nach. Ersetzt E1 („ganze Folge“). |

Folge von K14: Die Bibliothek braucht für unvollständige Ordner-Folgen die **Soll-Liste der Tracks** (sonst sieht ein halber Ordner aus wie eine
kürzere, vollständige Folge, und das Lesezeichen auf einen späteren Track geht verloren). Die Liste kommt aus der Quellen-Liste der Ziel-Phase und
liegt in einer neuen Zustandsdatei `var/teilfolgen.json` (Vertrag `data-model.md`). Damit fällt `--delay-updates` weg, und mit ihm Befund G2.

## 2. Beschlüsse zu den Befunden

PL = Projektleitung. „Rev. 2“ nennt den Abschnitt im Entwurf.

### Blockierend

| Befund | Beschluss | Rev. 2 |
|---|---|---|
| G1, K1 `idle` lässt `ziel_fehlt` nicht durch, keine Antwort bei Ablehnung | **PL:** `idle` ändert sich und kommt in Vertrag und Paket. `ziel_fehlt` mit Ziel wird bei laufendem oder offenem Sync **nicht** ignoriert, sondern als `SyncStarten` mit Ziel weitergegeben. Die 60-s-Sperre gilt je Ziel, nicht je Box. Lehnt `idle` ab (Regel, offline, Herunterfahren, Update), gibt es im selben Durchlauf `ZielHolen(ende, grund)` an die Sitzung. Prüfungen, die nur `app` kann (Auswahl, Platz, NAS), antworten über `app`. Die Sitzung sieht in beiden Fällen dasselbe Ereignis. | 6.1, 7.1 |
| G2 `--delay-updates` mit flachem Partial, Leeren verliert Fortsetzen | **Erledigt durch K14:** kein `--delay-updates`, kein eigener Partial-Ordner. Jede Datei erscheint wie heute erst fertig (Partial und Temp außerhalb der Medien). Der Partial-Ordner wird nicht geleert; Fortsetzen nach Abbruch bleibt. | 5.3 |
| G3 B9 und andere Abbrüche treffen die Ziel-Phase, Sitzung hängt | **PL:** Die Ziel-Phase setzt `holen_revision` nicht; B9 wirkt erst im Hauptteil. `app` ist der **einzige** Ort, der das Ende eines Holens meldet: bei **jedem** Ende eines Laufs (fertig oder abgebrochen, jeder Grund) genau ein `ZielHolen(ende)` für das offene Ziel. `app` hält ein **offenes Ziel**; jeder Lauf (Takt, Netz wieder da, Auswahl neu, Neustart nach B9) beginnt mit dessen Ziel-Phase, bis das Ziel ganz da ist. So kommt nach Netzverlust zuerst das Ziel, und S3 greift früh. | 5.1, 6.1, 6.3 |
| K2 Reihenfolge der Folgen „natürlich“ widerspricht `serie.json` | **PL:** `Serie.soll` = alle Folgen laut `serie.json` in dieser Reihenfolge (ohne gewollt Weggelassene, B4). `fehlend` wird daraus abgeleitet. Ziel-Schritte, nächste Folge, S4, Vor und Restregel nutzen `soll`. Ohne `serie.json` gibt es kein `soll`: Warten nur, bis die Serie da ist (S1, S2, S5); S4 entfällt dort. | 5.2, 7.1, 7.3 |

### Wichtig

| Befund | Beschluss | Rev. 2 |
|---|---|---|
| K3 Serie da, Lesezeichen-Folge fehlt | **Tobias:** warten, sonst nächste vorhandene Folge der eigenen Serie; keine Überraschung, kein S3. | 3, 7.2 |
| K14 Ganzer Ordner statt eine Datei | **Tobias:** erster Track reicht; Soll-Trackliste in `var/teilfolgen.json`. | 3, 5.3, 7.3 |
| G4, K4 `ende` vor `BibliothekGeladen` | **PL:** `app` schickt `ZielHolen(ende)` erst **nach** dem letzten `BibliothekGeladen` des Laufs (feste Reihenfolge). Die Sitzung prüft bei `ende` zuerst, ob das Gewartete inzwischen da ist. Zeile „`ende` und Ziel fehlt weiter → sofort Rückfall“ ergänzt. Die 2-Minuten-Frist hängt am Ziel und beginnt beim ersten `laeuft`; erneutes Auflegen startet sie nicht neu. | 6.2, 7.2 |
| G5 Datenweg Ziel → Sync; `serie.json` zuerst | **PL:** `Ziel(serie_id, ordner, folge, lesezeichen_folge, lesezeichen_track)`. Die Sitzung füllt Serie, Folge und Lesezeichen aus Zuordnung und Zeiger; `app` ergänzt den Ordner aus der Auswahl. `serie.json` ist ein eigener Schritt vor der ersten Folge. | 5.1, 5.2 |
| G6 Revision ändert sich, Ziel fliegt raus, Aufräumen trifft das Ziel | **PL:** Die Ziel-Phase prüft das Ziel beim **Start** gegen die gültige Auswahl. Eine neue Revision bricht sie nicht ab (G3). Das Ziel eines liegenden Tobies und das offene Ziel zählen im Hauptteil als **fest** (nicht löschen, nicht aufräumen), wie die spielende Serie. | 5.4 |
| G7 Nach jeder Ziel-Phase ein voller Hauptteil | **PL:** Modus „nur Ziel-Phase“. Der Hauptteil läuft nur, wenn er auch ohne Ziel jetzt dran wäre (Revision nicht fertig, nicht `wartet`, normale Regel erfüllt). Sonst endet der Lauf nach der Ziel-Phase mit `SyncFertig`. | 5.1, 5.4 |
| G8 Phasenmarke, Grund, Regel beim Neustart, Entprellen | **PL:** neue Marke „Abbruch für Ziel erlaubt“, ohne `await` gesetzt wie `holen_revision` (Netz-Phasen ja, Löschen, Aufräumen, Einlesen nein). Der erste Abbruchgrund gewinnt; Neustart nur, wenn er `ziel` ist und die Ziel-Regel gilt. Ein **anderes** Ziel bricht erst nach 3 s Ruhe ab. | 5.1 |
| G9 `weicht_ab` übersieht Teil-Serien | **PL:** Durch das offene Ziel (G3) erledigt: Der nächste Lauf beginnt wieder mit der Ziel-Phase und holt den Rest. `weicht_ab` bleibt unverändert. | 6.3, 12 |
| K5 Ton und Ring vor „Holen geht“ | **PL:** Ton `holen` und Ring „lädt“ erst bei `ZielHolen(laeuft)`. Die Antwortfrist von 5 s ist still. | 7.2, 8 |
| K6 Feld wird alt, abheben und wieder auflegen | **PL:** ein Feld `holen` (Ziel, läuft seit) statt einer Menge. `app` meldet ein ersetztes Ziel mit `ende("ersetzt")`. Beim Auflegen prüft die Sitzung zuerst `holen`: gleiches Ziel läuft → gleich warten, ohne neuen Bedarf und ohne neue Antwortfrist. Ton `holen` höchstens alle 10 s. | 7.1, 7.2 |
| K7 S4 ohne Ende | **PL:** Ende kommt immer von `app` (G3). Dazu ein Sicherheitsnetz im Kern: 10 Minuten ohne neue Datei des Ziels beenden das Warten wie `ende`. | 7.2 |
| K8 Vertragstexte widersprechen S3 | **PL:** Abschnitt 10 nennt die Stellen (`core-interface.md` 670 bis 672, Abschnitt 9; `box-software.md` Sitzungstabelle und „Zeiger auf eine fehlende Folge“) mit neuem Wortlaut. | 10 |
| K9 S3 aus `beendet`, `pausiert`; Feld `rueckfall_fuer` | **PL:** S3 in `spielt` und `beendet` mit Ton. In `pausiert` **still** tauschen: Ziel wird gesetzt, nichts spielt; der nächste Hauptknopf spielt das richtige Hörspiel (Vorschlag, Tobias bestätigt mit dem Vertrag). Kein Feld `rueckfall_fuer`: Rückfall heißt „Tobie liegt, Zuordnung zeigt auf X, gespielt wird die Überraschung“. | 7.2 |
| K10 „stumm“ | **PL:** Unter „stumm“ startet die Sitzung **nie** von selbst. Beginnt „stumm“ im Warten, endet das Warten wie bei `spielt` (`gehalten`). S3 unter „stumm“: kein Umschalten. Ton `holen` kommt in `_TOENE_UNTER_STUMM`. | 7.2, 8 |
| K11 Nächste Folge, Restregel, Vor, Player-Fehler | **PL:** eine gemeinsame Funktion „nächste Folge“ über `soll` für alle Aufrufer. Fehlt die nächste und holt die Box sie gerade: S4. Nach dem Warten prüft der Start Restregel und Lesezeichen-Ablauf neu; das Ergebnis kann wieder Warten sein. | 7.3 |
| K12 Felder und Reihenfolge in `_auflegen`, `_takt`, `KonfigGeladen` | **PL:** Absatz „Wo im Code“ in Rev. 2. | 7.4 |
| K13 Ziel nicht auf dem NAS | **PL:** Leere Liste oder fehlender Ordner → `ende("nicht_auf_nas")`. Fehlt nur die Lesezeichen-Folge auf dem NAS: Serie da → K3; Serie fehlt → erste Folge in `soll`. | 5.2, 5.5 |

### Klein

| Befund | Beschluss | Rev. 2 |
|---|---|---|
| G10 Z0 leer, Fehlerwege, Platz | **PL:** leere Liste = `nicht_auf_nas`. Fehlertabelle. Platz: für den Start reicht die erste Folge plus Reserve; jeder weitere Schritt prüft seinen eigenen Platz. | 5.5 |
| G11 `SyncAbgebrochen("regel")` nach erfolgreicher Ziel-Phase | **PL:** Lauf endet mit `SyncFertig(neu=…)`; „Rest wartet auf die Regel“ nur im Protokoll. | 5.4 |
| G12 `prozent` „bleibt 0“ | **PL:** In der Ziel-Phase fehlt `prozent` (Vertrag erlaubt das). | 9 |
| G13 Schreiblast, `data-model.md` | **PL:** `var/ziel.filter` und `var/teilfolgen.json` in die Dateitabelle. Neuladen in der Ziel-Phase höchstens alle 5 s und **ohne** Schreiben von `dauern.json`; geschrieben wird nur beim letzten Laden des Laufs. | 6.2, 10 |
| G14 Schleife, zwei Stände, Ton beim Umschalten | **PL:** Ziel-Schritte als eine Schleife. `ZielHolen` hat zwei Stände: `laeuft` und `ende` (mit Grund; ohne Grund = fertig). Ton beim Umschalten (S3) bewusst, in `box-software.md` vermerkt. | 5.2, 7.1 |
| K15 „ohne Frist“ | **PL:** `medien_ziel` gesetzt = Warten; `medien_wartet_bis` nur die Frist (`None` = ohne). | 7.1 |
| K16 `bibliothek_da`, leerer Ordner | **PL:** Warten nur bei `bibliothek_da`. Ein leerer Folgen-Ordner zählt als fehlend. | 7.2 |
| K17 Ring in Ruhezeiten, `leerlauf` | **PL:** gedämpft wie die Lade-Anzeige in „leiser“ und Gute Nacht; Ring auch bei Strom-Zustand `leerlauf`. | 8 |
| K18 Tasten im S4-Warten | **PL:** S4 bleibt im Zustand `beendet` mit Warten; Zurück bleibt möglich. Hauptknopf kurz im Warten: Ton `holen` als Rückmeldung (Vorschlag, Tobias bestätigt mit dem Vertrag). Vor: nichts. | 7.2 |
| K19 Neustart im Warten | **PL:** Warten und offenes Ziel werden nicht gespeichert. Entscheidung G gilt. | 7.4 |
| K20 Entprellen A → B → A | **PL:** 3 s Ruhe, bevor ein anderes Ziel abbricht (G8). Ein ersetztes Ziel holt der Hauptteil oder der nächste Lauf, keine Warteschlange. | 5.1 |
| K21 `Zeiger.index` | **PL:** Index immer aus `soll`. | 7.3 |
| K22 Ziel-Phase unter „stumm“ | **PL:** Unter „stumm“ `SyncBedarf` ohne Ziel (wie heute), keine Ziel-Phase, keine Akku-Ausnahme. | 7.2 |

## 3. Von Tobias bestätigt (04.12., „Ja, alle drei“)

1. **K9:** S3 in `pausiert` still tauschen (nichts spielt von selbst, der nächste Hauptknopf spielt das richtige Hörspiel).
2. **K18:** Hauptknopf kurz während des Wartens: Ton `holen` als Rückmeldung (höchstens alle 10 s).
3. **K7:** Sicherheitsnetz 10 Minuten ohne neue Datei des Ziels beendet das Warten am Folgenende.

Offen: Freigabe der Vertragsänderungen nach `design_draft.md` Abschnitt 10 (nach dem zweiten Goldfisch-Blick).

## 4. Zweiter Goldfisch-Blick auf Rev. 2 (`review_goldfisch_rev2.md`, R2-1 bis R2-17)

Alle Beschlüsse PL (04.12.), eingearbeitet in Rev. 3. Keine Frage an Tobias: Die Befunde ändern nicht, was das Kind erlebt, sondern machen es baubar.

| Befund | Beschluss | Rev. 3 |
|---|---|---|
| R2-1 (blockierend) `ende` doppeldeutig, falsches Ziel beim Ersetzen, Wege ohne Lauf | `ende` gehört zur **Ziel-Phase**, nicht zum Lauf. `app` führt je Lauf `lauf_ziel` und `phase` (`ziel` / `haupt` / `aus`). `laeuft` beim Beginn der Ziel-Phase und als Antwort, solange sie für dieses Ziel läuft; genau ein `ende` beim Verlassen der Ziel-Phase (jeder Grund), danach `lauf_ziel = None`. `ersetzt` ist der Grund dieses einen Endes und kommt erst, wenn die alte Ziel-Phase wirklich aufhört. Antworten ohne Lauf (`regel`, `nicht_eingerichtet`, `nichts_zu_holen`) gibt `app` selbst als `ende(grund)`. Startet ein Takt-Lauf mit offenem Ziel, meldet `app` ebenfalls `laeuft`; die Sitzung merkt sich dann nur `holen`. | 6.1 |
| R2-2 (blockierend) Ende eines gekürzten Stücks sieht aus wie ein Folgenende | `Abspielen.gekuerzt` und `FolgeZuEnde.teil`. Sitzung und „Gehört“ behandeln `teil` nicht als Folgenende. Neue Zeilen: Stück zu Ende und nächster Track inzwischen da → gleich weiter; Vor auf einen fehlenden Track → S4, wenn geholt wird, sonst nächster vorhandener Track. | 7.2, 7.3 |
| R2-3 Kürzen ohne Holen schneidet Tracks ab | Gekürzt wird nur, solange `holen` diese Serie ist. Sonst spielt der Player alle vorhandenen Tracks wie heute (Lücken überspringen). Z0 ersetzt Einträge vollständig. | 5.3, 7.3 |
| R2-4 Abbruch im Hauptteil erzeugt Teilfolgen ohne Eintrag | Der Hauptteil schreibt die Einträge für alle Ordner-Folgen im Plan aus seiner Quellen-Liste wie Z0; damit hält er sie auch aktuell (Track auf dem NAS weg → Eintrag neu). R4 entfällt. | 5.3, 12 |
| R2-5 Lesezeichen-Ablauf (14 Tage) widerspricht dem Start-Track | Die Sitzung wendet den Lesezeichen-Ablauf **vor** dem Füllen des Ziels an; `lesezeichen_track` ist der wirksame Start. Ein zweites Warten nach der Restregel bekommt eine neue Frist von 2 Minuten. | 5.1, 7.3 |
| R2-6 rsync sortiert Bytes (`10.mp3` vor `2.mp3`) | Die ersten drei Tracks ab dem Start-Track holt je ein eigener Schritt; danach der Rest der Start-Folge. Für spätere Tracks bleibt die Grenze (S4 wartet länger). | 5.2, 5.3 |
| R2-7 Serie mit `serie.json`, aber ohne Folge | „Serie da“ heißt: mindestens eine Folge da. Sonst gilt „Serie fehlt“ (Überraschung, S3 möglich). | 7.2 |
| R2-8 `idle` fährt beim Neustart des Laufs herunter; Warten nicht belegt; `sync_offen` hängt | `SyncAbgebrochen("ziel")` beendet in `idle` den Sync nicht (Neustart folgt). Warten auf Medien zählt als belegt (`SitzungGeaendert`). `ZielHolen` löscht `sync_offen`. | 7.1 |
| R2-9 Abbruch nicht erlaubt: Ton und Frist, obwohl nichts geholt wird | Neuer Stand `vorgemerkt`: Sitzung wartet still weiter, Antwortfrist 30 s; erst `laeuft` bringt Ton, Ring und Frist. Kommt bis dahin kein `laeuft`: Rückfall, S3 später. | 6.1, 7.2 |
| R2-10 Ganze Bibliothek alle 5 s; Dauern „im Speicher“ fehlt | Teilladen: nur der Ordner des Ziels wird neu gelesen und in die Serienliste getauscht. Dauern über einen Speicher im Prozess, den `DauerLauf` mitnutzt; geschrieben wird weiter nur am Ende des Laufs. | 6.2 |
| R2-11 Modus „nur Ziel-Phase“ hängt am Auslöser; Regel in `Sync.start` | Modus nur bei Auslöser `ziel_fehlt`. `Sync.start(grund, ziel)` prüft je Teil: Ziel-Phase mit `nur_ziel`, Hauptteil mit der normalen Regel. Ein Takt mit offenem Ziel holt das Ziel nach der Ziel-Regel und den Hauptteil nur nach der normalen Regel. | 5.1, 5.4 |
| R2-12 Fehlende Zeilen | Zeilen für Antwortfrist, Lernen, Herunterfahren, neuer Tobie im S4-Warten, `KonfigGeladen` ohne Änderung, `ende` für ein anderes Ziel. Feld `letzte_datei` für das 10-Minuten-Netz. | 7.1, 7.2 |
| R2-13 Soll-Liste: gleiche Erkennung, ersetzte Tracks | Z0 nutzt dieselbe Audio-Erkennung, dieselben Ausschlüsse und dieselbe Sortierung wie die Bibliothek (eine Funktion in `library.py`), mit `-8`. Ein ersetzter Track zählt als da; harmlos, vermerkt. Abgleich nur über Namen. | 5.3 |
| R2-14 Vertragsliste unvollständig | `SyncBedarf.ziel` wird `Ziel`; Sperre je Ziel; Gleichheit von `Ziel` nur über Serie und Folge; Satz zu `SyncStarten` „nicht doppelt“. Ergänzt. | 10 |
| R2-15 Offenes Ziel bei `kein_platz` | Bei `kein_platz` ruht das offene Ziel, bis ein Hauptteil gelaufen ist; dann gilt es wieder. | 6.3 |
| R2-16 Zeigerfunktionen zählen in `folgen` | Alle Zeigerfunktionen rechnen in `soll`; Rückfall K3 = erste vorhandene Folge in `soll` nach dem Lesezeichen. | 7.3 |
| R2-17 `nur_ziel` bei unbekanntem Akku; Weitergabe | Hotspot, kein Lader, Akku unbekannt: nicht erlaubt (wie heute). `warnung_prozent` kommt wie `leerlauf_abschalten` über den Zustand an `idle`; die Regel steht nur in `syncregel.py`. | 5.4 |

## 5. Nächster Schritt

Freigabe der Vertragsänderungen (`design_draft.md` Abschnitt 10) durch Tobias, Design nach `docs/designs/spielen-waehrend-sync.md`, dann Bau W1-0 bis W1-4.
