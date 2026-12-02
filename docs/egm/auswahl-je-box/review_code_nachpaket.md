# Code-Review Nachpaket AW5 (B3, B4, B6, B7)

Stand: 02.12., Prüfung der nicht eingecheckten Änderungen (`git diff`). Nichts geändert, nichts committet.

## Ergebnis in Kürze

B3, B4 und B6 sind richtig umgesetzt; die Randfälle aus dem Auftrag halten. B7 hat die Drosselung und den Vertrag richtig, aber die Zeile je Box in HA kann in drei Fällen etwas Falsches sagen (NP-1 bis NP-3). Der Vertrag in `mqtt-v1.md` 3.3 stimmt mit dem Code überein, es wurde nur `sync.prozent` ergänzt. Der Browser-Prüflauf läuft, sieht die neuen Texte aber nicht (NP-6).

## Befunde

| Nr | Schwere | Datei:Zeile | Befund | Vorschlag |
|---|---|---|---|---|
| NP-1 | mittel | `homeassistant/.../frontend/seiten/geraete.js:601-602` (mit `box/src/tobibox/auswahl.py:1008`) | Hat die Box die neue Revision **abgelehnt** (`status.auswahl.abgelehnt`, z. B. `liste_id_fremd`), bleibt ihre `revision` alt. Die Zeile sagt dann dauerhaft „übernimmt die neue Auswahl“, obwohl sie sie nicht übernimmt (der Hinweis „abgelehnt“ steht nur darunter). Im Mock nicht sichtbar, weil dort `abgelehnt.revision` 11 und `a.revision` 10 ist und HA-Revision 5, also nie „älter“. | Vor „übernimmt“ prüfen: `a.abgelehnt` gesetzt, dann diesen Zustand überspringen (bzw. nur die Hinweiszeile zeigen). Test dazu in `geraete.test.mjs`. |
| NP-2 | mittel | `box/src/tobibox/auswahl.py:1008` und `geraete.js:611-613` | Vor dem ersten Lauf nach der Annahme liefert `AuswahlSpeicher.status()` die **angenommene** Revision mit Nullzahlen (`weggelassen_anzahl` 0, `fehlt_mb` 0). Eine Box, die noch nie einen Plan gerechnet hat (erste Auswahl überhaupt, Sync noch nicht gestartet, `sync.zustand` = `idle`), zeigt dann „alles auf der Box“. Das ist genau die Klage aus B7 („passt“, bevor die Dateien da sind), nur für die erste Auswahl. Betroffen ist nur der Erstfall; bei späteren Revisionen bleibt die Revision bis zum Planstart alt, also steht dort richtig „übernimmt“. | Entweder in HA „alles auf der Box“ nur zeigen, wenn die Box schon einmal einen Lauf zu dieser Revision beendet hat (z. B. `sync.letzter_ende` gesetzt, Sync nicht `fehler`), sonst „übernimmt“; oder Tobias entscheidet, dass der Erstfall so hingenommen wird. |
| NP-3 | mittel | `geraete.js:603-613` | Die Zeile ignoriert `sync.zustand = "fehler"` und `sync.ergebnis = "wartet_bestaetigung"`/`"abgebrochen"`. Bricht der Lauf ab (`rsync_fehler`, `kein_platz`, Netz weg), steht „alles auf der Box“, wenn der Plan vorher 0 weggelassen hatte; die Dateien fehlen aber. Bei `wartet_bestaetigung` steht „alles auf der Box“ oder „es fehlen …“, während das Löschen noch auf die Bestätigung wartet (Hinweis „wartet“ steht nur darunter). Der Entwurf von Tobias nennt vier Zustände; ein fünfter für „Sync fehlgeschlagen“ ist nicht freigegeben. | Mindestens bei `sync.zustand === 'fehler'` nicht „alles auf der Box“ sagen (z. B. „es fehlen …“-Zweig mit Hinweis oder neutral „Sync gestört“); Entscheidung mit Tobias, weil neuer Text. |
| NP-4 | niedrig | `geraete.js:603-606` | Eine Box, die offline ist, zeigt weiter den zuletzt gemeldeten (retained) Status, also „Sync läuft, 44 %“ unbegrenzt. Vorher („passt“) war das nur ungenau, jetzt ist es eine falsche Live-Angabe. | Bei `b.online === false` den Sync-Zweig überspringen (oder „offline“ anhängen). |
| NP-5 | niedrig | `box/src/tobibox/status.py:44-46` | Der Kommentar zu `sync_fortschritt` sagt noch „**kein** Feld des Status-JSON (`mqtt-v1.md` 3.3 bleibt Version 1)“. Das stimmt jetzt nur halb: `sync_fortschritt` bleibt intern, aber `prozent` steht im JSON. Ebenso `app.py:28` („nicht im Vertrag“). | Kommentare angleichen („`prozent` gedrosselt im Status, `sync_fortschritt` ungedrosselt für `tobibox status`“). |
| NP-6 | niedrig | `homeassistant/tests/frontend/browser/pruefe_seite.py:3600-3640` (`ablauf_auswahl`), `server.mjs:371-380` | Der Prüflauf liest die Zeilen `[data-auswahl-box]` gar nicht (kein Text-Vergleich, 0 Treffer im Skript). Er hat „passt“ vorher nicht gesehen und sieht „Sync läuft“ und „alles auf der Box“ auch jetzt nicht. Der Mock kennt weder einen laufenden Sync noch eine ältere Box-Revision; nur „es fehlen …“ und Hinweise kommen vor. Die neue Zeile ist damit nur durch die jsdom-Tests gedeckt. | Im Mock `viel`/`gesperrt` eine dritte Zeile mit `status.sync = {zustand:'laeuft', prozent:44}` und eine mit älterer Revision ergänzen, im Ablauf den Text prüfen (und dass die Zeile in Schmalbreite 320 nicht umbricht/überläuft). |
| NP-7 | niedrig | `box/tests/unit/test_status.py:127-163` | Tests prüfen den Sammler, aber nicht, dass `ha.tick` bei geänderter `prozent` tatsächlich einen neuen Status sendet (Zusammenspiel mit `STATUS_MIN_ABSTAND_S`, `ha.py:623-627`). Im Code ist es richtig (`prozent` ist Teil des verglichenen Dicts), nur nicht abgesichert. Ebenso fehlt ein Test „`SyncFortschritt` ohne vorheriges `SyncGestartet`“ (Zahl bleibt unsichtbar, weil `zustand` nicht `laeuft`; ist richtig). | Ein Test in `test_ha.py`: Status nach `SyncGestartet` + `SyncFortschritt(10)` enthält `prozent` 10, nächste Zahl 12 löst nach 5 s keinen neuen Status aus. |
| NP-8 | niedrig | `box/tests/unit/test_library.py`, `test_auswahl.py` (B4); `homeassistant/tests/test_auswahl.py` (B3) | Nicht gedeckt: (a) Start der App: `auswahl.laden` vor Bibliothek, auch ohne `var/auswahl.json` und mit kaputter Datei (Code ist unkritisch, siehe unten, aber kein Test); (b) B3 bei Häkchen **und** Folgen-Ziel derselben Serie (Code richtig: `_index_neu` setzt dann schon `ganz`); (c) B6: ein abgewählter Ordner **und** die Auswahl `gekuerzt` (keine Zeile) sowie Ordner, der in der Auswahl steht und spielt (keine Zeile). | Je ein kurzer Test, wenn Zeit ist. Kein Blocker. |

## Was ich geprüft habe und für richtig halte

**B7, Box (`status.py`):**
- Erste Zahl geht sofort hinaus (`alt is None`); danach muss Schritt >= 5 Punkte **und** Abstand >= 30 s gelten (Und-Verknüpfung, der spätere Zeitpunkt). Das deckt `test_sync_prozent_gedrosselt_...` ab, einschließlich der Grenzen 29,9 s und 30 s.
- Rücksetzen bei `SyncGestartet`, `SyncFertig`, `SyncAbgebrochen` (alle Gründe). `prozent` steht nur bei `zustand == "laeuft"`; eine Box ohne Feld (alte Version, oder noch keine erste Zahl) lässt es weg, HA zeigt dann „Sync läuft“. `abs()` fängt rückläufige rsync-Prozente ab.
- Der Auswahl-Modus ruft rsync nur einmal (`sync.py:863`) bzw. in der Alt-Variante einmal (`:530`), also ist `--info=progress2` wirklich der Gesamtfortschritt, wie der Vertrag sagt.
- Das Feld ändert das Dict, das `ha.tick` vergleicht; es gilt der Mindestabstand von 5 s (`STATUS_MIN_ABSTAND_S`), wie im Vertragstext.

**B7, HA (`geraete.js`):** Reihenfolge übernimmt, Sync läuft (mit und ohne Zahl), fehlt, alles ist logisch und im jsdom-Test abgedeckt (Revision `null`, `prozent` 0, `null`, 44, `prozent` bei `idle` ignoriert). `Number.isInteger` und der Bereich 0 bis 100 schützen vor Müll. Gibt es eine HA-Revision, aber noch keinen Box-Status (`b.auswahl` fehlt), zeigt die Zeile „meldet noch keine Auswahl“ (richtig, kommt vor der Revisionsprüfung).

**Vertrag (`docs/protocol/mqtt-v1.md`):** Geändert sind nur die Zeile `sync` in 3.3 und ein Beispiel. Der Text (optional, nur bei `laeuft`, erst ab erster Zahl, 5 Punkte **und** 30 s, erste Zahl sofort, `v` bleibt 1) entspricht dem Code. Nichts Nicht-Freigegebenes verändert. (Kleinigkeit: das HA-Entity-Attribut `sync` in `ha.py:176` führt `prozent` jetzt automatisch mit; das ist harmlos.)

**B3 (`media.py`, `auswahl.py` HA):** `folgen_im_ziel` vereinigt alle Folgen-Ziele je Serie, also stimmt „mehrere Folgen-Ziele derselben Serie“. Häkchen plus Folgen-Ziel ergibt schon in `_index_neu` `ganz`. Eine Serie ohne bekannte Folgen (`s.folgen` leer) bleibt `folge` (vorsichtig, in Ordnung). Test deckt `serie/get` und `serien/list`.

**B4 (`library.py`, `app.py`, `auswahl.py` Box):**
- `folgen_ziele()` nennt nur Serien, die ausschließlich über Folgen-Ziele in der Auswahl stehen; mit Häkchen bleibt alles wie vorher (WARNING). Die Namen in `folgen` und in `serie.json` sind derselbe Namensraum (relativ zum Ordner), sonst würde der Vergleich nicht tragen; `_passt_zu_folge` bestätigt das.
- Fehlt eine echte Ziel-Folge, bleibt `folge_fehlt` als WARNING, die übrigen ergeben eine INFO-Zeile je Serie. Test vorhanden. Die Serie selbst (`folgen`, `tracks`) ist unverändert, es ändert sich nur das Protokoll, also keine Wirkung auf `ziel_fehlt` oder die Sperre je Revision (`app.py:689-704` liest die Bibliothek nur zum Prüfen des Ziels, nicht die Zeilen).
- Startreihenfolge: `self.auswahl` wird schon in `App.__init__` angelegt (`app.py:192`), also auch ohne `[mqtt]` vorhanden. `laden()` fängt eine fehlende oder kaputte Datei über `lade_zustandsdatei` mit dem Standardstand ab (`auswahl.py:798`), `folgen_ziele()` liefert dann `{}`. `raeume_auf` läuft weiter **vor** `laden`. Zwischen alter und neuer Stelle liegt nichts, das die Auswahl braucht (Outbox, Gehört). Kein Fehler gefunden.
- Kleiner, hingenommener Nebeneffekt: Zwischen dem Eintreffen einer neuen Revision und dem Ende des nächsten Syncs kann die Bibliothek für eine neu hinzugekommene Ziel-Folge kurz WARNING melden (die Datei fehlt wirklich). Das ist gewollt.

**B6 (`sync.py`):** `_fest_ordner` liefert Ordner mit Grund, `spielt` gewinnt in beiden Reihenfolgen; das einzige Aufrufstück ist angepasst. Die Zeile erscheint nur für Ordner, die lokal liegen und weder in der Auswahl noch geschützt sind, einmal je Ordner und Lauf, nicht bei gekürzter Auswahl. Test vorhanden.

## Prüflauf der Seite

- Werkzeug: `homeassistant/tests/frontend/browser/pruefe_seite.py --nur auswahl`, venv mit Python 3.14 und Playwright im Notizordner, Chrome unter `/Applications/Google Chrome.app` (über `TOBIBOX_BROWSER`).
- Ergebnis: 38 Läufe, 4 verschiedene Befunde in 12 Läufen, alle dieselbe Art: „Karten einer Zeile ungleich hoch: 102 / 284 bzw. 102 / 316“ bei Panelbreiten 900 und 1024 px in `auswahl-viel-geraete` und `auswahl-gesperrt-geraete`. **Nicht neu:** Mit dem Stand von `HEAD` (per `git archive` in den Notizordner entpackt) gibt es dieselben 2 Befunde im Lauf admin/hell/p900. Sie betreffen die Höhe der Box-Karten (Hinweise darunter), nicht die geänderte Zeile. Das ist ein bestehender Befund, kein Fehler des Nachpakets.
- Neuer Text: Der Ablauf sieht „Sync läuft“ oder „alles auf der Box“ **nicht** (siehe NP-6); er hat auch „passt“ nie geprüft.

## Testzahlen

- Box: `pytest tests/unit/test_auswahl.py test_library.py test_status.py test_sync_auswahl.py` mit der Wurzel-`.venv`: 240 passed, 2 skipped.
- Frontend: `node --test tests/frontend/geraete.test.mjs tests/frontend/texte.test.mjs` mit jsdom 24 (im Notizordner installiert, `TOBIBOX_JSDOM_DIR`): 92 von 92 bestanden. Ohne jsdom werden 53 davon übersprungen, darunter der neue B7-Test, es lohnt sich also, jsdom in der Standardumgebung bereitzustellen.
- Prüflauf Browser: siehe oben.

## Nicht geprüft

- `homeassistant/tests/test_auswahl.py` (HA-Python-Test für B3): nicht gelaufen. Es fehlen `pytest_homeassistant_custom_component` und `homeassistant` in der `.venv`. Den B3-Code habe ich nur gelesen.
- Kein Lauf auf echter Hardware, kein Lauf des vollständigen Box-Testsatzes (nur die vier betroffenen Dateien), kein Test des echten rsync-Fortschritts am Pi.
- `box/config/tobibox.toml*`, `*.pw` und `include/config.h` nicht gelesen.
