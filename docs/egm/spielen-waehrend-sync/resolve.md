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

## 4. Nächster Schritt

Kurzer zweiter Goldfisch-Blick auf die neuen Teile von Rev. 2 (Track-Ebene, `var/teilfolgen.json`, offenes Ziel in `app`, `idle`),
danach Freigabe durch Tobias und Bau W1-0 bis W1-4.
