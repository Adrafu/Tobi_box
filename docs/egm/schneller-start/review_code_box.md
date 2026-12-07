# Code-Review S1 (Box): Schneller Start

Prüfer ohne Vorwissen, 07.12. Gegenstand: nicht committete Änderungen unter `box/` (`kopie.py`, `auswahl.py`, `sync.py`, `library.py`, `pointer.py`, `session.py`, `events.py`, `ha.py`, `app.py`, vier neue Testdateien). Maßstab: `docs/designs/schneller-start.md` Rev. 3.1, `resolve.md` (P1 bis P54, R1 bis R7), `fundstellen.md` Teil 1.
Methode: Code gelesen, dazu kleine Proben gegen den echten Code (Plan, `weicht_ab`, Sitzungs-Harnisch).

**Zählung: 0 hoch, 4 mittel, 6 niedrig.**

Kurzurteil: Die Löschlogik ist im Kern sicher (MPD-Pfadschutz für `r` und `k`, `r` nur bei vollständiger und mit der NAS gleich großer Kopie, `k` mit 24 h nur bei gültiger Uhr, rsync nie mit `--delete` auf fremde `.box`). Es gibt keinen Fall, in dem etwas gelöscht wird, das spielt oder in der Warteschlange steht. Die Mängel liegen in drei Randfällen (gekürzte Auswahl, Pause während des Fassungswechsels, fehlender Sync-Anstoß) und in kleinen Rechenfehlern.

## Befunde

### CB-1 (mittel): `k` löscht die Kopie sofort, auch wenn die Auswahl nur gekürzt oder der Eintrag weggelassen ist
Stelle: `box/src/tobibox/auswahl.py:683-693` (`_kopie_einheiten`, Zeile `weg = ...`).
Befund: Für Originale unterscheidet `rechne_plan` Abgewähltes (`a`, sofort) von Weggelassenem und bei `gekuerzt` Abgeschnittenem (`b`, nur so viel wie nötig; Regeln P5 und CB-2 in 5.2). `_kopie_einheiten` kennt das nicht: Steht eine Folge nicht in `zu.folgen` (nur genommene Einträge), gilt sie als abgewählt und die Kopie kommt sofort in die Liste `k`. Probe: Eintrag `folgen=["z.mp3"]`, Kopie `Buch.mp3` lokal, Original `Buch.mp3` schon als `r` gelöscht, `gekuerzt=True`: Plan enthält `('k', 'x/.box/Buch.mp3')`. Dasselbe, wenn ein weggelassener Eintrag derselben Serie die Folge enthält.
Folge: Bei einer gekürzten Auswahl (HA-Liste zu lang) oder wenn ein Eintrag der Serie nicht passt, verschwindet die einzige lokale Fassung einer Folge, die noch ausgewählt ist, ohne dass Platz nötig wäre. Der nächste Lauf holt sie wieder (Original oder Kopie), bis dahin fehlt sie. Das Original würde in derselben Lage geschützt (CB-2).
Vorschlag: In `_kopie_einheiten` dieselbe Fallunterscheidung wie bei den Original-Einheiten: bei `gekuerzt` oder wenn der Ordner in `weg_position` steht, `k` nur als `b`-Einheit (nur bei Platzbedarf, letzte Priorität); nur sonst sofort. Test: `gekuerzt=True` und ein weggelassener Eintrag derselben Serie.

### CB-2 (mittel): Fassung wird bei `pausiert` nicht gehalten; „vor“ springt dann in ein falsches Stück
Stelle: `box/src/tobibox/session.py:1566-1569` (`_fassung_halten`, Bedingung `z.modus not in ("spielt", "unbekannt")`), Folge in `_springen` (`session.py:1470` ff.) und `pointer.weiter` (`pointer.py:~262`).
Befund: Auch im Zustand `pausiert` mit aufliegendem Tobie (Hauptknopf kurz) sind Vor und Zurück erlaubt (`_springen`), und MPD hält noch die alte Warteschlange. Wechselt die Bibliothek jetzt von Original auf Stücke, rechnet `weiter` mit der neuen Fassung, aber `z.track` und `z.position_s` sind noch in Original-Koordinaten. Probe mit dem Harnisch: Original auf 500 s, Hauptknopf (Pause), `BibliothekGeladen` mit Stücken, `Weiter` ergibt `Abspielen` von `.box/buch.mp3/002.mp3` ab 0,0 s, also Zeit 120 s (6 Minuten zurück), und der Zeiger wird als (Stück 2, 0) gespeichert.
Folge: Das Lesezeichen springt von Minute 8 auf Minute 2. Der Test `test_spielende_folge_behaelt_ihre_fassung...` prüft für `pausiert` bewusst die neue Fassung, aber nicht, was dann „vor“ tut. Der Übertrag selbst ist sicher: Fortsetzen über Hauptknopf oder neues Auflegen geht über `_start` mit `_uebertragen`, das Lesezeichen bleibt an derselben Stelle (Zeiger bleibt in Original-Koordinaten, `uebertrage_zeiger` ist idempotent).
Vorschlag: Fassung auch bei `pausiert` halten, solange `z.datei` gesetzt ist und die MPD-Warteschlange nicht neu aufgebaut wurde; oder bei `pausiert` und neuer Fassung den Zustand (`track`, `position_s`) mit `uebertrage_zeiger` umrechnen. Einfachste Lösung: Halten gilt für alle Zustände mit gesetztem `z.datei` außer `leer`; aufgehoben wird es beim nächsten `_start`. Test: Probe oben als Test.

### CB-3 (mittel): `weicht_ab` erkennt Änderungen an `kopien` nicht; neue Kopien kommen erst mit dem Stundentakt
Stelle: `box/src/tobibox/auswahl.py:834-858` (`weicht_ab`), Aufrufer `box/src/tobibox/app.py:~758` (`_auswahl_pruefen`).
Befund: `weicht_ab` zählt nur, ob Originale fehlen oder ob Ordner und Folgen abgewählt sind. Probe: Eintrag mit `kopien=["B.mp3"]`, Original lokal, Kopie fehlt: `weicht_ab` = `False` (ganzer Eintrag und Folgen-Ziel). Ebenso `False`, wenn eine Kopie ohne Eintrag liegt. Die App meldet dann `keine_abweichung` und startet keinen Sync.
Folge: Fügt HA `kopien` hinzu (Auslöser 1 aus 4.1: Tobie wird gerade gebraucht), holt die Box die Kopie erst beim nächsten Takt (`intervall_s` 3600). Das Ziel „schneller Start“ wird so verzögert; das Ersetzen des Originals (`r`) ebenfalls. Bei ganzen Serien (`z.ganz`) wird ohnehin nichts geprüft.
Vorschlag: In `weicht_ab` auch anstoßen, wenn ein Eintrag `kopien` hat und eine Folge daraus lokal keine vollständige Kopie hat, oder wenn die Kopie vollständig ist und das Original noch lokal liegt (`r` steht an). `weicht_ab` kennt die Quellenliste nicht; ein unnötiger Lauf wird vom Plan beendet, `ignoriert` und `kopien_lokal` verhindern eine Dauerschleife, sobald die Kopie da ist (Kopie auf NAS fehlt: einmal je Revision begrenzen). Test: Probe oben.

### CB-4 (mittel, Abweichung 1): `r` am Ende desselben Laufs — Fenster zwischen Löschen und Neuladen der Bibliothek
Stelle: `box/src/tobibox/sync.py:1197-1210`.
Bewertung der Abweichung: Fachlich richtig und sicher gegen Datenverlust: Neuberechnung mit frischem `scanne_lokal` und `lies_kopien_lokal`, `kopie_fertig` vergleicht lokale Stücke und `stuecke.json` mit der Größe auf der Quelle; MPD-Pfadvergleich und Revisionsprüfung stehen in `_loesche_einheit`; nach einem Abbruch oder Fehler von rsync wird nicht gelöscht; kein 24-h-Protokoll. Ohne sie bliebe das Original bis zum nächsten Lauf (bis zu einer Stunde) liegen, das Design (5.4) sagt aber „r aus dem Plan am Anfang“ und meint damit Kopien, die schon vor dem Lauf vollständig waren und deren Fassung die Bibliothek schon kennt.
Problem: Das Original wird gelöscht, bevor die Bibliothek (Schritt 9) die Kopie als Fassung kennt. Legt in diesen Sekunden jemand einen Tobie dieser Folge auf, spielt die Sitzung noch mit dem Original-Pfad (alte `z.serien`); MPD meldet „Datei fehlt“ und die Box spielt den Fehlerton. Nichts geht verloren, aber der Start scheitert einmal. Zudem ist die Protokollzeile `geloescht` nicht von einem `r` des ersten Plans zu unterscheiden (nur `art`).
Vorschlag: Zweiten Durchgang hinter Schritt 9 (nach dem Neu-Einlesen und `BibliothekGeladen`) ausführen oder auf den nächsten Lauf verschieben; mindestens einen Test für „Tobie wird während des Löschens aufgelegt“ ergänzen. Ein Zusatztest: `r` bei halb fertiger Kopie (Plan nach rsync-Abbruch).

### CB-5 (niedrig): `_ziel_gemeldet` zählt jedes vorhandene Stück als „da“, ohne Größe
Stelle: `box/src/tobibox/sync.py:1328`.
Befund: `p in lokal` prüft nur die Existenz. Liegt eine alte Fassung der Kopie (gleiche Namen, andere Größe, z. B. nach Neubau durch HA) lokal, gelten die Stücke als schon gemeldet; `bei_datei_da` kommt für das neu geholte Stück nie, die Sitzung wartet bis zum Ende der Ziel-Phase auf Neuladen. Im Aufruf-2-Pfad (Stück k und k+1) tritt es nicht auf, weil `_ziel_gemeldet` dort noch leer ist.
Vorschlag: Mit `x.bytes` aus `stuecke.json` vergleichen (`lokal.get(p) == x.bytes`).

### CB-6 (niedrig): Bedarf des Plans zählt das Original mit, wenn ein anderer Eintrag derselben Serie kein `kopien` trägt
Stelle: `box/src/tobibox/auswahl.py` `_schluessel_eintrag` (je Eintrag) gegenüber `kopie_regeln`/`fasse_zusammen` (je Ordner, Vereinigung).
Befund: Probe: Eintrag A `folgen=[F], kopien=[F]` und Eintrag B ganze Serie ohne `kopien`, Original als `r` schon gelöscht: `bedarf_bytes = 1000`, obwohl der Filter das Original nie holt (Vereinigung). Konservativ falsch.
Folge: Eintrag B kann zu Unrecht als „passt nicht“ gelten, `status.fehlt_mb` zeigt Phantombedarf.
Vorschlag: `aktive_folgen` für alle Einträge desselben Ordners über die Vereinigung bilden (wie der Filter), oder HA verpflichten, `kopien` bei jedem Eintrag zu führen (dann in `data-model` festhalten).

### CB-7 (niedrig): `k` löscht sofort, wenn das Original auf der Quelle fehlt (nicht in P21)
Stelle: `box/src/tobibox/auswahl.py:686` (`or not any(_passt_zu_folge(r, f) for r in q)`).
Befund: P21 nennt als Sofort-Grund nur „nicht mehr in der Auswahl“. Hier kommt „Original nicht auf der Quelle“ dazu. Fachlich vertretbar (HA löscht `.box/<folge>` bei Löschen, P15), aber nicht im Design und von keinem Test mit „Quelle kurz unvollständig“ gedeckt.
Vorschlag: Im Design festhalten (5.4) oder entfernen.

### CB-8 (niedrig): `k` prüft nicht, ob das lokale Original vollständig ist
Stelle: `box/src/tobibox/auswahl.py:688-692`.
Befund: „Original liegt lokal“ ist `any(_passt_zu_folge(...))`, ohne Größenvergleich mit der Quelle. Eine alte, abweichend große Datei gleichen Namens genügt als Bedingung für das Löschen der Kopie nach 24 h.
Vorschlag: Größe mit `q` vergleichen (`dat[f] == q[f]`).

### CB-9 (niedrig): `r` löscht auch dann, wenn die Folge lokal ein Ordner ist
Stelle: `box/src/tobibox/auswahl.py:672-676`.
Befund: `r` prüft nicht, ob das Original eine Datei ist. Die Bibliothek nimmt für eine Ordner-Folge (`f in ordner_tracks`) nie die Kopie. Steht ein Ordner-Name in `kopien` (HA baut nur Einzeldateien, aber der Vertrag verbietet es nicht), würde der Ordner ersetzt, während die Bibliothek weiter den Ordner spielt.
Vorschlag: `r` nur, wenn das Original eine einzelne Datei (`f in dat`, keine Pfade `f/…`).

### CB-10 (niedrig): Phantom-Tests und Lücken
Stelle: Tests.
- Der Filter-Test (`test_filterreihenfolge_wie_im_design`) prüft nur den Text der Filterdatei. Die Wirkung mit echtem rsync prüft `test_hauptlauf_holt_die_kopie_und_nicht_das_original_fremde_kopien_nie` (echter Daemon, fremde und halbe Kopien, Original, Kopie): bei vertauschter Reihenfolge würde er fehlschlagen. Das genügt für P30; es fehlt eine Variante mit Folgen-Ziel im Hauptlauf (nur in der Ziel-Phase getestet) und mit `--delete` bei vorhandener fremder Kopie auf der Box.
- Kein Test für den MPD-Schutz von `k` (Pfad `ordner/.box/<folge>/…` spielt oder steht in der Warteschlange) und für `r` in der Warteschlange (nur `spielt`).
- Kein Test für `k` bei `gekuerzt` (CB-1), keiner für `pausiert` und „vor“ (CB-2), keiner für `weicht_ab` mit neuem `kopien` (CB-3).
- Kein Test für Fall B bei einem Serien-Tobie, dessen Start-Folge keine Kopie hat.

## Testreihe

Aufruf: `cd box && ../.venv/bin/python -m pytest tests -q` (ohne `-n`, nacheinander, Dauer 11 Minuten, 4486 Tests).
Ergebnis: **4436 bestanden, 48 übersprungen, 2 fehlgeschlagen.**

Die 2 Fehlschläge (`tests/unit/test_sounds.py::test_haengendes_programm_wird_nach_dem_zeitlimit_beendet` und `::test_stop_bricht_ab_und_ruft_keinen_haken`) hängen **nicht** mit S1 zusammen: Beide prüfen mit `pgrep -f "^sleep 30$"`, ob kein Prozess „sleep 30“ im System läuft. Während meines Laufs liefen bei mir selbst wartende Schleifen mit `sleep 30`. Nach deren Beenden bestand `test_sounds.py` vollständig (71 von 71). Die Tests sind damit empfindlich gegen fremde `sleep 30`-Prozesse auf dem Rechner (schwacher Test, kein S1-Fehler). Die 18 Fehlschläge des Bau-Agenten in Echtzeit-Tests (cuj, integration, MPD, Leser) traten bei mir nicht auf; sie passen zu den damals parallel laufenden Läufen. Während meines Laufs lief zeitweise ein zweiter `pytest ... -n 4` eines anderen Prozesses (`.venv-test`); trotzdem blieben alle Echtzeit-Tests grün.
Die neuen S1-Tests (`test_sync_kopien`, `test_auswahl_kopien`, `test_library_kopien`, `test_session_kopien`) bestehen alle, auch die mit echtem rsync-Daemon.
Hinweis: Ein Warnungstext in `test_library.py::test_ein_kaputter_ordner_stoppt_die_anderen_nicht` zeigt eine `FileNotFoundError` in `_box_namen`; sie ist abgefangen (`OSError`) und nur Kontext einer ohnehin vorhandenen Wave-Warnung, kein Fehler.

## Geprüft und richtig

- **Löschen `r` und `k`:** je Folge (`Einheit.folge`), `fest`, `unloeschbar_ordner` und `_feste_ziel_ordner` schützen sie nicht (`sync.py:1042`), es schützt der MPD-Vergleich `p == name or p.startswith(name + "/")` mit `name = ordner/folge` bzw. `ordner/.box/folge` (Spielt und Warteschlange); ohne Auskunft von MPD wird nichts gelöscht (fail closed, `plan.loeschliste = []` bei `mpd_ok` falsch).
- **`r` nur bei vollständiger Kopie:** `kopie_fertig` prüft lokale `stuecke.json` gegen lokale Stücke und lokale Dateien gegen die Größen auf der Quelle (Stücke und `stuecke.json`); geschützte Folgen (`geschuetzt_folgen`) fallen aus.
- **`k` mit 24 h:** nur mit `wall` (nur bei `zeit_ok`), `ohne_kopie_seit` wird nur bei gültiger Uhr gesetzt, geht verloren, sobald die Folge wieder in `kopien` steht oder die Kopie fehlt; Rückwärtssprung der Uhr löscht nichts. `stand.update` erhält `ohne_kopie_seit` über Läufe.
- **Grenzen und Protokoll:** `r` zählt für den Platz (`loesch_bytes`), nicht für die 25 % (`loesch_bytes_grenze`) und steht nicht im 24-h-Protokoll; `k` zählt in Grenze und Protokoll; die Namen für die Bestätigung enthalten kein `r`; die 20 %-Regel bleibt beim rsync-Trockenlauf.
- **rsync und `--delete`:** Die letzte Zeile `- /<ordner>/.box/***` steht immer (auch ohne `kopien`), also ist fremde, halbe und `@`-Kopie nie ein Ziel, und `--delete` rührt `.box` fremder Folgen nicht an (ausgeschlossene Pfade sind geschützt, kein `--delete-excluded`). Das Original einer aktiven Folge ist ausgeschlossen und bleibt auf der Box.
- **Filter (5.2, P29, P35):** Reihenfolge Original-Aus, `.box/`, `.box/<folge>/***`, Sperre, Includes der Serie nach den festen Ausschlüssen; nur Folgen mit `stuecke.json` in der Quellenliste; Vereinigung bei gleichem `ordner`; Spiegelmodus `--exclude=.box` in Listen, Trockenlauf und Holen; eine alte Auswahl ohne `kopien` verhält sich wie vorher, außer dass `.box` nie geholt wird (gewollt).
- **Ziel-Phase (P22, P23, P37):** Fall A ein Aufruf mit `serie.json`, `stuecke.json`, Stück 1 (blind `001.mp3`, `0001.mp3`); Fall B Aufruf 1 mit `serie.json` und allen `stuecke.json` der Kopien, Aufruf 2 mit Stück k und k+1 (k aus `stueck_am_zeiger`); „Datei da“ erst mit gültiger `stuecke.json` lokal; Rückfall auf das Original, wenn nach Aufruf 1 keine gültige `stuecke.json` der Start-Folge liegt (Test mit echtem rsync). Z0 läuft danach noch für die übrigen Folgen, aber nicht mehr vor dem Start.
- **Kern:** Übertrag im Zustand beim Laden (`_start`, vor `_lesezeichen` und `_rest_regel`), Rücksprung bleibt in `pointer._track_und_position` und wirkt im Stück; `zaehler` und Zeitstempel bleiben; Rückweg ohne `start_s` beginnt von vorn; `uebertrage_zeiger` ist idempotent; Restregel mit übertragenem Zeiger und hinter dem Gesamtende („dauer unbekannt“, nichts überspringen); `Ziel.lesezeichen_position_s` ist die gespeicherte Position, bei abgelaufenem Lesezeichen `None`.
- **Fassung halten (P8):** bei `spielt` und `unbekannt` bleibt die Fassung (Tracks, Dauern, Art, `start_s`, Kapitel, fehlende Tracks), der Zeiger bleibt dabei in Original-Koordinaten, also bleibt das Lesezeichen. Wiederaufnahme aus `pausiert` geht immer über `_start` mit Übertrag, daher sicher (Ausnahme CB-2).
- **Knöpfe:** `abschnitt_auto` wird bei `TrackWechsel`, `FolgeZuEnde` mit Teil, Warten am Ende (Wiedereinstieg) und Lücke gesetzt, bei Vor, Zurück, Zurück nach Ende und neuem `_start` gelöscht; Regel „unter 3 s und nicht `abschnitt_auto`“; Kapitel springen kapitelweise (auch ohne sichtbare Abschnitte), letzte Position wie heute; Abschnitte unsichtbar: nächste Folge und ganze Folge von vorn.
- **Bibliothek (5.3):** Soll-Liste immer aus `stuecke.json`, Kopie gilt nur bei „vollständig oder Original fehlt“, `start_s` auch ohne Eintrag in `kopie_art`, `.box` ist nie eine Folge, Dauern aus `stuecke.json`.
- **Verträge:** `box_faehig` enthält `boxkopie` immer; `kopien` ist Teilmenge von `folgen`, `[]` gilt wie fehlend; `auswahl.json` speichert die Roh-Nachricht samt `kopien`.
