# Review S3-B4: Zeiger-Schreiber in `app.py`

Geprüft: `git diff box/src/tobibox/app.py` und `box/tests/unit/test_app_zeiger_schreiber.py` (Stand: Arbeitsbaum, nicht committet).
Maßstab: Vertrag `core-interface.md` 6.4 („Zeiger speichern wartet nicht“), `analyse_startverzoegerung.md`, `analyse_abschalten.md`, `review_code_abschalten.md`, `data-model.md`.

Läufe:
- `test_app_zeiger_schreiber.py`: 8 passed (3 s).
- `tests/cuj`, `unit/test_app.py`, `unit/test_app_toene.py`, `integration/test_resume_neustart.py`: 494 passed, 32 skipped. Achtung: Die CUJ-Tests benutzen das eigene Gerüst in `tests/conftest.py` (ruft `resume.speichern` synchron), sie laufen also **nicht** durch den neuen Schreiber (siehe B-5).
- Volle Suite nicht gelaufen.

## Was ich geprüft habe und für in Ordnung halte

- **Datensemantik (`zaehler`, `benutzt_am`, „unverändert, nicht schreiben“):** unverändert. `ResumeStore.speichern` liest und schreibt `_zeiger` weiter nur im Schreiber-Thread, einer nach dem anderen und in Übergabe-Reihenfolge. Zwei Zeiger desselben Schlüssels in der Schlange: Der zweite sieht den Stand nach dem ersten, wie vorher. Der Kern rechnet mit seinem eigenen `z.zeiger` (`session.py:_speichern`), nicht mit dem Store. Außer `store.py` liest nur `cli.py` die Datei von der Platte (eigener Prozess). Es gibt keinen Leser von `self.resume.zeiger` oder `resume.json` im laufenden Dienst (kein Status, kein HA, kein `gehoert`, kein `lauf.loesche`), den das Verzögern stören könnte.
- **Reihenfolge Rang:** `Herunterfahren` hat Rang 10, `ZeigerSpeichern` Rang 4 (`core.py:50-63`). In einem Stapel steht der Zeiger also immer davor und ist vor dem Drain übergeben.
- **`task_done` / `join()`:** `get()` und `try` folgen ohne `await` aufeinander, `finally: task_done()` läuft auch bei `CancelledError` im Thread-Await. Bei Abbruch hängt `join()` nur, wenn der Schreiber stirbt und Einträge in der Schlange bleiben (B-2).
- **Kein Deadlock Ausführer gegen Schreiber:** Der Schreiber wartet auf nichts vom Ausführer. `join()` im Ausführer (Herunterfahren) hat immer eine Frist (`_warte`).
- **Abbruch am Ende:** `_raeume_auf` bricht den Schreiber über `_hintergrund` ab. Das Abbrechen von `to_thread` kehrt sofort zurück, der Thread läuft zu Ende (atomar, `lauf_mit_frist` fängt ihn mit `THREAD_ENDE_WARTEN_S` ab).
- **Zahlen `test_f3_zahlen_passen_zusammen`:** Der neue Schritt `zeiger` ist nicht `fest`, wird also von `ende_bis` gekappt (mindestens 0,2 s). Der Worst Case von 30 s bleibt, er enthält 20 Mindestschritte, `beende` hat jetzt etwa 8 bis 17.

## Befunde

### B-1 (mittel): Fristen 3 s und 5 s sind kürzer als die gemessene Schreibdauer, Zeiger gehen dann verloren (früher nie)

`app.py:103`, `app.py:106`, `app.py:1134`, `app.py:1766`.

Vorher hat der Ausführer jedes `ZeigerSpeichern` ohne Frist abgewartet; ein `Herunterfahren` danach lief erst, wenn der Zeiger auf der Platte war. Jetzt wartet `Herunterfahren` höchstens 3 s, das Dienstende höchstens 5 s. Die Analyse nennt für genau die Lage, in der das Problem auftritt (Sync läuft, SD ausgelastet), 1,6 s und 11 s bis `zeiger_gespeichert` (`analyse_startverzoegerung.md` Zeile 7).

Szenario A (`akku_leer` während eines Syncs): In der Schlange liegen ein `periodisch`-Zeiger (hängt seit 8 s im `fsync`) und der Zeiger von `Pausieren`/`herunterfahren`. Drain läuft 3 s, `_warte` meldet `zeitueberschreitung`, `lauf.loesche`, Ton, `poweroff`. Der letzte Zeiger ist nie geschrieben; nach dem Neustart fehlt bis zu eine Folge Fortschritt (oder die Folge-Wechsel). Das war vorher durch das unbegrenzte Warten ausgeschlossen. Der Vertrag erlaubt „mit Frist“, nennt aber keine Zahl.

Szenario B (SIGTERM / Dienstende): Vorher konnten `befehle` und `befehle_nach` je bis `ENDE_WARTEN_S` (5 s) auf das Schreiben warten, zusammen bis 10 s (bis `ende_bis`). Jetzt gibt es dafür nur noch einen Schritt mit 5 s. Bei einer 11-s-Schreibung (siehe Analyse) bleibt der Zeiger weg. Die Gesamtfrist von 16 s wird dabei nicht ausgeschöpft.

Zwei Zeiger hintereinander verdoppeln die Wartezeit, und die Schlange schreibt jeden einzeln (siehe B-3).

Vorschlag:
1. Beim Herunterfahren den Drain **nach** `_warte_ton_ende()` legen (oder parallel dazu starten, `asyncio.gather` mit gemeinsamer Frist). Der Schreiber arbeitet dann die 5 s Tonzeit mit ab; die 3 s Reserve bleiben als Zusatz. Der `poweroff` verzögert sich im Normalfall nicht.
2. `ZEIGER_ENDE_WARTEN_S` auf mindestens 10 s (so viel wie vorher `befehle` + `befehle_nach` zusammen), im Rahmen von `ENDE_GESAMT_S` ist das ohne Mehrkosten.
3. Bei Zeitüberschreitung die Zahl der offenen Einträge protokollieren (`self._zeiger_schlange.qsize()` plus der laufende), damit Tobias am Pi sieht, ob es je passiert.
4. Die Zahlen in `core-interface.md` 6.4 nennen (die Entscheidung, wie viel Verlust akzeptiert ist, gehört Tobias).

### B-2 (mittel bis niedrig): Ist der Schreiber gestorben, wartet jeder Drain die volle Frist ab

`app.py:1468-1487`.

Der Schreiber wird nur in `_zeiger_uebergeben` neu gestartet. `except Exception` fängt Fehler von `resume.speichern`, aber nicht Fehler aus dem Handler selbst: Wirft `eventlog.logge(...)` im `except`-Zweig (zum Beispiel Handler-Problem, `repr(e)` mit Sonderfall), stirbt die Aufgabe still. `finally` ruft noch `task_done`, aber alles, was schon in der Schlange liegt, bleibt liegen. Kommt danach `Herunterfahren` (ohne neues `ZeigerSpeichern`), wartet `join()` die ganzen 3 s (Dienstende: 5 s) und schreibt nichts. Auch eine Aufgabe, die ein Abbruch von außen trifft (nicht am Ende), wird so nicht neu gestartet. Der Kommentar „startet nach einem Ausfall neu“ stimmt nur beim nächsten Zeiger.

Vorschlag: `_leere_zeiger` ruft vor `join()` dieselbe Prüfung (`_zeiger_schreiber_sicher()`: Schlange nicht leer und Aufgabe `None`/`done()` → neu starten). Außerdem den `logge`-Aufruf im `except` mit `contextlib.suppress(Exception)` umgeben, damit der Schreiber nicht an der Meldung stirbt. Den Tod der Aufgabe in einem `add_done_callback` protokollieren (sonst „Task exception was never retrieved“ erst beim Prozessende).

### B-3 (niedrig): Schlange unbegrenzt und ohne Zusammenfassen

`app.py:228`, `app.py:1474-1483`.

Bei hängender SD wächst die Schlange (periodisch alle 30 s, dazu Pausen und Wechsel) und jeder Eintrag wird später einzeln mit vollem `fsync` geschrieben. Das verlängert genau die Zeit, die B-1 knapp macht. Nur der letzte Zeiger je Schlüssel ist für die Platte nötig. Zusammenfassen ändert aber den `zaehler` (zählt Schreibungen) und ist damit eine Vertragsfrage (`data-model.md`). Vorschlag: nicht eigenmächtig ändern; als Entscheidung an Tobias geben (mit der Option „ausstehende Zeiger desselben Schlüssels zählen den Zähler trotzdem weiter“, etwa über `neuer_zeiger` mehrfach anwenden und einmal schreiben).

### B-4 (niedrig, bewusst akzeptiert, bitte dokumentieren): Fenster ohne Haltbarkeit bei hartem Stromverlust

`app.py:1124`.

Früher war der Zeiger bei `Pausieren`, Folgenwechsel, Figurwechsel auf der Platte, bevor `Abspielen` begann. Jetzt liegt dazwischen die Schreibzeit (bei Last Sekunden). Ein harter Stromverlust (PiSugar-Abschaltung ohne `Herunterfahren`, `SIGKILL` nach `TimeoutStopSec`, Absturz) in dem Fenster verliert den Zeiger dieses Schritts. Das ist der Preis des Entwurfs und im Vertrag angelegt, steht aber nicht in `data-model.md` 1.2 (Haltbarkeitsregeln). Vorschlag: dort einen Satz ergänzen.

### B-5 (niedrig): Tests: eine zeitabhängige Schwelle, Lücken bei Wiederanlauf, echtem Store und Gerüst

`box/tests/unit/test_app_zeiger_schreiber.py`.

- Zeile 45: `assert app.player.t["abspielen"] - t0 < 0.2` ist absolute Wanduhrzeit auf einem langsamen CI-Rechner (GC, Last, `app`-Fixture, Ton-Wartezeit in `_abspielen`) anfällig; die Analyse empfiehlt genau diese Schwelle, aber sie lässt sich ohne Zeit prüfen: `langsam` blockiert auf einem `threading.Event`, das erst `Spion.abspielen` setzt (`loop.call_soon_threadsafe`/`event.set()`); wartet der Ausführer, hängt der Test in `wait_for` (deterministisch rot). Danach `event` setzen und drainen.
- Der Wiederanlauf (`done()` in `_zeiger_uebergeben`, B-2) ist nicht getestet: Test mit einem `logge`, das wirft, danach ein zweiter Zeiger muss geschrieben werden; und: Schreiber tot, `Herunterfahren` ohne neuen Zeiger.
- Alle Tests ersetzen `resume.speichern`. Kein Test prüft mit dem echten `ResumeStore` auf der Platte: zwei Zeiger desselben Schlüssels hintereinander (zaehler 1 und 2, `benutzt_am`), ein unveränderter Zeiger wird nicht geschrieben (`schreibungen`), Datei nach Drain gültig. Das ist der Teil, den der Kopf der Prüfung („Semantik darf sich nicht ändern“) verlangt.
- `test_dienstende_haelt_die_frist` (Zeile 177 ff.) prüft nur `< 3.0 s` für das ganze `beende`; es beweist nicht, dass `zeiger` abgeschnitten hat (kein Blick auf `zeitueberschreitung`, Schritt `zeiger`). `frei.set()` steht nicht in `finally`; schlägt eine Prüfung fehl, hängt der Thread 5 s.
- `test_herunterfahren_wartet_hoechstens_die_frist`: Frist 0,2 s, Prüfung `< 1.5`; auf langsamer CI knapp, besser 3 s Spielraum. `task.cancel()` ohne `await` (Warnung „Task was destroyed“ möglich); `Spion.befehle` ungenutzt.
- Das Dienst-Gerüst `tests/fixtures/dienst.py` (`ruhe()`) und das CUJ-Gerüst warten nicht auf den Schreiber. Aktuell liest nur `test_cuj02` die Datei (mit `warte`), aber jedes künftige Lesen von `resume.json` nach `ruhe()` ist ein Flaky-Test. `ruhe()` sollte `await self.app._leere_zeiger()` aufnehmen.
- Kein Test deckt `_raeume_auf` mit hängendem Schreiber ab (Schreiber im Thread, Dienstende bricht ab; erwartet: kein Hängen, `task_done` gerufen).

### B-6 (niedrig): Kommentar und Doku

- `app.py:281`: `_hintergrund` heißt „kurze Aufgaben“; jetzt lebt dort auch der Schreiber dauerhaft. Kommentar anpassen (oder den Schreiber in `_aufgaben` führen, dann wäre auch die Reihenfolge in `_raeume_auf` klar).
- `app.py:103`: Kommentar „so wie vorher das Warten auf `befehle`“ stimmt nicht ganz: Vorher wartete `befehle` bis zu 10 s mit (siehe B-1).
- `core-interface.md` 6.4 und `analyse_abschalten.md`: Die Zahlen 3 s und 5 s und der neue Schritt `zeiger` in `beende` fehlen; `ENDE_GESAMT_S`-Rechnung (Summe, `test_f3_zahlen_passen_zusammen`) um den zusätzlichen Mindestschritt ergänzen (die Reserve reicht, es sollte aber dort stehen).

## Pfade, die den Drain umgehen (geprüft)

- `SIGTERM`/`SIGINT`: laufen über `beende` und damit durch den Drain (5 s, B-1).
- `akku_leer` / `Herunterfahren`: Drain vor `lauf.loesche` (3 s, B-1).
- `HerunterfahrenAngefordert` aus `akku_tiefstand`: gleicher Befehl, gleicher Weg.
- Update: `UpdateStarten` ist eine Ablehnung, kein Neustart; kein Schreiben nötig.
- `SIGKILL`, `TimeoutStopSec` (45 s), Absturz, `_hart_beenden`: kein Drain (B-4, nicht änderbar).
- `starte` bricht ab (`_raeume_auf` ohne `beende`): vor `Bereit` gibt es keine Zeiger, danach geht `laufe` über `beende`.

## Urteil

**Freigeben nach Fix.** Die Bauweise (eine Aufgabe, eine Schlange, `to_thread`, Reihenfolge wie bisher) ist richtig, die Daten-Semantik bleibt gleich, und alle 494 verwandten Tests laufen. Vor dem Einspielen B-1 (Drain nach dem Ton, Dienstende-Frist auf die Gesamtfrist heben, Zahl offener Einträge loggen) und B-2 (Wiederanlauf im Drain, `logge` absichern) beheben und einen Test mit echtem `ResumeStore` ergänzen (B-5). B-3, B-4, B-6 können danach folgen.
