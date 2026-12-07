# Schneller Start: Review Goldfisch, Seite Home Assistant

Prüfgegenstand: `design_draft.md` Rev. 1 (Abschnitte 3, 4, 5.1 HA-Teil, 7, 8, 10). Gelesen: Entwurf, `fakten.md`, `homeassistant/custom_components/tobibox/`
(`media.py`, `dateien.py`, `hoerkopie.py`, `auswahl.py`, `medieninfo.py`, `eingang.py`, `neu_einsortieren.py`, `audio.py`, `ffprobe.py`, `hub.py`), Verträge und
`box/src/tobibox/sync.py`/`auswahl.py` nur zum Gegenprüfen. `ha/` = `homeassistant/custom_components/tobibox/`.

Ergebnis: **15 Befunde** (4 hoch, 7 mittel, 4 niedrig). Die Grundentscheidung (`.box/` im Serien-Ordner, Ordnername = Name der Folge) trägt für das
**Lesen**. Sie trägt **nicht** für das **Bewegen**: Der Entwurf behauptet an mehreren Stellen, die Kopie ziehe „von selbst“ mit. Im Code stimmt das nur
für den Weg „ganzen Serien-Ordner in den Papierkorb legen“.

---

## Befunde

### HA1 (hoch): Wettlauf mit `rsgain`: Kopie ohne Lautheit, oder sofort veraltet

- **Entwurf:** 4.2 Schritt 4 „ReplayGain-Tags des Originals werden in jedes Stück übernommen“; 3.1/4.3 `quelle` = Größe und `mtime_ns` des Originals,
  Abweichung = veraltet.
- **Befund:** Die Tags kommen nicht von HA, sondern von `rsgain` auf dem NAS, Zeitplan alle 15 min, nur in „neue Dateien“, mit `-S`
  (`docs/designs/box-software.md:286-296`; `box/src/tobibox/sync.py:34-37`). HA schreibt nie ReplayGain (`grep replaygain ha/` ohne Treffer). `neu_einsortiert`
  stößt die Kopie sofort an (Entwurf 4.1, Vorbild `ha/eingang.py:1329`). Dann gilt:
  1. Das Original hat noch **keine** Tags. Die Stücke bekommen keine. Entweder bleiben sie ohne Tag (MPD spielt mit `replaygain_missing_preamp -6`, also 6 dB
     leiser) oder `rsgain` taggt sie später **einzeln**, jedes Stück mit eigenem Gain: hörbare Lautstärkesprünge an jeder Grenze.
  2. Schreibt `rsgain` später die Tags ins Original, ändern sich dessen Größe und `mtime_ns`. Die frisch gebaute Kopie ist sofort „veraltet“ (3.1 `quelle`),
     wird neu gebaut, und bis dahin nimmt die Box das 180-MB-Original. Dieselbe Falle gilt für jede spätere Nachbearbeitung der Tags.
  3. Schreibt `rsgain` Tags in Stücke, ändern sich deren `bytes` gegenüber `stuecke.json` (3.1), und rsync holt sie auf der Box erneut.
  4. Ob `rsgain` versteckte Ordner (`.box/`, `.box/<folge>.part/`) liest, ist nirgends belegt (`fakten.md` 14 „nicht gefunden“, `fakten.md` 18). Ein
     halbfertiges `.part`-Verzeichnis könnte mitten im Bauen angefasst werden.
- **Vorschlag:**
  - Die Kopie erst bauen, wenn das Original ein `REPLAYGAIN_TRACK_GAIN` trägt (ffprobe-Tags). Sonst Zustand `wartet_auf_lautheit`, neuer Versuch nach etwa 20 min
    (zwei `rsgain`-Läufe) und beim nächsten Hintergrundlauf; nach einer Obergrenze (z. B. 24 h) bewusst ohne Tag bauen und das in der Anzeige (8) nennen.
  - Die Tags **ausdrücklich** setzen (`-map_metadata -1` plus `-metadata REPLAYGAIN_TRACK_GAIN=…` und `…_PEAK=…` aus dem Probelauf), nicht auf `-map_metadata 0`
    verlassen. Damit überspringt `rsgain -S` die Stücke, falls es sie je liest.
  - Vor dem Bau am NAS prüfen (Tobias, F3 ergänzen): Liest `rsgain` `.box/`? Wenn ja, `.box` dort ausnehmen oder per Ausschlussliste sichern.
  - Das Aufbauen nicht in `.box/<folge>.part/` unter `medien/` tun, wenn `rsgain` versteckte Ordner liest, sondern lokal (HA-Temp) und erst fertig auf das NAS
    verschieben. Der Entwurf legt das Bauverzeichnis sonst direkt in die Reichweite von `rsgain` und der Box.

### HA2 (hoch): „Gemeinsame Sperre“ mit den Hörkopien widerspricht E2

- **Entwurf:** E2 „eigene Schlange, damit ‚Reinhören vorziehen‘ nicht wartet … Hörkopie und Box-Kopie laufen nie gleichzeitig (eine gemeinsame Sperre)“.
- **Befund:** Das ist ein innerer Widerspruch. Eine Box-Kopie darf bis `HOERKOPIE_ZEITGRENZE_S` = 5400 s laufen (`ha/const.py:323`, `ha/hoerkopie.py:230-251`).
  Hält sie die gemeinsame Sperre, wartet ein vorgezogenes Reinhören (FLAC, OGG, Opus, WAV; `ha/hoerkopie.py:538-575`) bis zu 90 min, während der
  Bestand-Lauf 89 Dateien hintereinander abarbeitet. Die Sperre müsste also fair sein, und genau diese Fairness fehlt. Die vorhandene Schlange kennt
  nur `assert HOERKOPIE_PARALLEL == 1` (`ha/hoerkopie.py:701`) und keine Sperre, auf die sich ein zweiter Dienst setzen ließe.
- **Vorschlag:** Entweder (a) zwei ffmpeg zugleich erlauben (je eine Datei, beide `nice 10`, Speichergrenze je Prozess; ein Pi oder NUC trägt das, wenn F3 die
  Rechenzeit zeigt), oder (b) eine Sperre mit Vorrang: Die Box-Kopie prüft zwischen ihren Schritten (Pausensuche, Kodieren, Schneiden) die Hörkopie-Schlange und
  stellt sich hinten an (bei (b) braucht es Abbruch oder `SIGSTOP`, sonst wartet das Reinhören trotzdem). Empfehlung (a); die 5400 s je Datei gelten dann
  getrennt für jede der drei Phasen (siehe HA9).

### HA3 (hoch): „Zieht von selbst mit“ stimmt nur beim Papierkorb einer ganzen Serie

- **Entwurf:** 3 „Verschieben, Zusammenführen und Papierkorb einer Serie nehmen den Ordner von selbst mit“; 4.3 Tabelle: „Folge umbenannt: `.box/<alt>/` wird
  nach `.box/<neu>/` umbenannt“, „Folge gelöscht: wandert mit in den Papierkorb, beim Wiederherstellen zurück“, „beim Zusammenführen werden die Kopien wie die
  Folgen umbenannt“.
- **Befund (Code):**
  - **Folge umbenennen** ändert nur die Anzeige (`anzeige`), nie den Dateinamen (`ha/media.py:1343-1362`). Die Zeile der Tabelle beschreibt keinen Vorgang, den es gibt.
  - **Folge löschen** legt genau eine Datei in den Papierkorb: `papierkorb_anlegen` verschiebt `quelle` nach `inhalt/<name>` (`ha/media.py:415-477`, Aufruf `ha/media.py:1417-1431`).
    `.box/<folge>/` bleibt als Waise in der Serie. „Wandert mit“ gäbe eine zweite Verschiebung in denselben Eintrag, nicht atomar mit `meta.json`, und
    `papierkorb_wiederherstellen` (Typ `folge`, `ha/media.py:1790-1830`) legt nur `inhalt/<name>` zurück, auch in eine **andere** Serie (Parameter `serie_id`).
  - **Folge verschieben** (`folge_verschieben`, `ha/media.py:1501-1575`, `_verschiebe_folge` `ha/media.py:1577-1585`) bewegt die einzelne Datei; `.box/<folge>/` bleibt in
    der alten Serie. Dieser Weg fehlt in der Tabelle ganz. Auch `medien/…/` hat nach dem Verschieben mit Namensänderung (`eindeutiger_name`, Suffix) einen anderen Namen.
  - **Serien zusammenführen** (`ha/media.py:1587-1720`) verschiebt Folge für Folge (`_verschiebe_folge`), danach geht der **Rest** der Quell-Serie in den Papierkorb
    (`ha/media.py:1678-1690`). Darin liegt dann `.box/` mit Waisen (bis 30 Tage Papierkorb, bei Wiederherstellung der Serie kommt ein Ordner mit Kopien ohne Originale
    zurück). „Von selbst“ gilt hier nicht.
  - **„Anders einsortieren“** (`ha/neu_einsortieren.py:303-325`, `_hole_zurueck`) schiebt Folgen zurück in den Eingang: noch ein Weg mit Waisen, im Entwurf nicht genannt.
  - **`MedienInfo.uebertrage_folge`** kopiert den Eintrag und löscht nur `hoerkopie` (`ha/medieninfo.py:241-250`). Ein neues Feld `boxkopie` würde unter der neuen
    Serie als „fertig“ weiterleben, während die Dateien noch in der alten liegen.
  - **Serie wiederherstellen** unter anderem Ordnernamen (`_stelle_serie_wieder_her`, `eindeutiger_name`, `ha/media.py:1906-1910`): Der Ordnername ändert sich, die
    Kopie darin bleibt gültig, weil sie nur vom Namen der Folge abhängt. Das ist der einzige Fall, in dem „von selbst“ wirklich gilt.
- **Vorschlag:** Die Kopie **nie mitbewegen**. Sie ist abgeleitet und billig neu zu bauen (eine Datei, Hintergrund). Regeln:
  1. Bei Löschen, Verschieben, Zusammenführen, Neu-Einsortieren: `.box/<folge>/` sofort löschen (oder in `.alt` umbenennen und beim Aufräumen entfernen) und den
     Store-Eintrag `boxkopie` nicht übertragen (`uebertrage_folge`: `kopie.pop("boxkopie", None)`).
  2. Papierkorb und Wiederherstellen bewegen nur das Original; nach dem Zurückholen stößt das vorhandene `self.hub.dauer.anstossen` (`ha/media.py:1835`) einen
     Bau an (neuer Aufruf `boxkopie.anstossen`).
  3. Die Waisen-Regel (4.3 letzte Zeile) bleibt die eine Sicherung. Die Tabelle 4.3 auf diese vier Zeilen kürzen (ohne „umbenannt“, ohne „wandert mit“).
  4. Beim Zusammenführen die Quell-Serie vor dem Papierkorb von `.box` bereinigen (sonst bis zu 5 GB in den Papierkorb).

### HA4 (hoch): Ein laufender Bau legt nach Löschen oder Verschieben einen „Geister-Serienordner“ an

- **Entwurf:** 4.2 Schritt 5 „alles in `.box/<folge>.part/` … dann Umbenennen“; 4.1 Hintergrundlauf; Hörkopien als Vorbild.
- **Befund:** Der Bau dauert Minuten bis Stunden. Wird die Folge oder die Serie in der Zeit gelöscht, verschoben oder zusammengeführt, schreibt der Auftrag in einen
  Pfad, der nicht mehr da ist. Die Hörkopie macht dort `ziel.parent.mkdir(parents=True, exist_ok=True)` (`ha/hoerkopie.py:284`), unschädlich unter `hoerkopien/`. Mit
  `parents=True` unter `medien/<ordner>/.box/…` würde dagegen ein **neuer Serien-Ordner ohne `serie.json`** entstehen. Die nächste `medien/pruefen` nähme ihn als neue,
  leere Serie auf (`ha/media.py:972-1000`, Ordner ohne `serie.json`). Die Hörkopie fängt das nur im Ergebnis ab: „Folge inzwischen weg: nichts merken“
  (`ha/hoerkopie.py:726-728`), die Datei lässt sie liegen. Der Auftrag hält auch keine Serien-Sperre (`self.sperren(serie_id)`, `ha/media.py:648-662`), die alle
  Bewegungen nehmen. Das Original kann zwischen Ende des Kodierens und Umbenennen verschwinden oder durch ein anderes ersetzt werden.
- **Vorschlag:**
  - Nie `parents=True`; `.box` nur anlegen, wenn der Serien-Ordner und das Original noch da sind.
  - Den letzten Schritt (Prüfung `quelle` unverändert, `.part` nach Endname umbenennen, Store setzen) **unter** `medien.sperren(serie_id)` ausführen, im Executor
    wie `papierkorb_anlegen`.
  - Waisen- und `.part`-Aufräumen nach dem Muster von `raeume_auf` (`ha/hoerkopie.py:326-364`): nur nach gelungener Freigabeprüfung (`geprueft_am`), nie bei fehlendem NAS.

### HA5 (mittel): Der Umstieg Original → Kopie fällt unter die Löschgrenzen der Boxen

- **Entwurf:** 5.1 „ein Original auf der Box fällt beim nächsten Lauf wie jede abgewählte Datei weg (Löschregeln wie heute)“.
- **Befund:** „Wie heute“ heißt: Auswahl-Löschgrenze 25 % der Medien-Bytes je Lauf und je 24 h, rsync-Schutz 20 % der Dateien, darüber wartet die Box auf die Bestätigung
  eines `admin` in HA (`docs/designs/auswahl-je-box.md:309-320`; Befehl 68). Läuft der Bestand-Lauf über viele Dateien an einem Tag (Entwurf 4.1), kommen auf jeder Box
  viele Originale zu 120 bis 180 MB zum Löschen zusammen. Besonders bei einer Box mit wenig Medien ist das schnell über 25 %. Dann wartet die Box, HA zeigt „wartet“
  und der Platz wird nicht frei. Der Entwurf nennt das nicht; Abnahme 7 („Original ist gelöscht, Platz frei“) kann deshalb scheitern.
  Zusätzlich fehlt die Reihenfolge: Wird das Original gelöscht, bevor die Stücke vollständig auf der Box sind (Hotspot-Abbruch), steht die Folge ohne alles da. Das ist
  Sache der Box-Seite, aber HA muss es als Anforderung ins Design schreiben.
- **Vorschlag:** In 5.1 und 10 ausdrücklich: (1) Original wird nur gelöscht, wenn `stuecke.json` und alle Stücke auf der Box liegen; (2) der Umstieg zählt als „Aufräumen“ der
  Löschgrenze, das Verhalten (Warten oder nicht) steht im Design; (3) HA zeigt in 8 nicht nur „vorbereitet“, sondern der Technik-Seite die Menge, die beim Umstieg anfällt.
  Alternative: Originale mit Kopie bleiben bis zu einem Stichtag auf der Box (Platz statt Risiko), dann ein Bestätigungslauf.

### HA6 (mittel): `kopien`, `bytes`, `auswahl_id`: Lücken in der Umsetzung

- **Entwurf:** 5.1 (E4), 7 Tabelle `mqtt-v1.md` 3.9.
- **Befund und Vorschläge:**
  1. **Quelle der Daten:** `_serien_daten` läuft in der Event-Loop und liest nur Speicher und Store (`ha/auswahl.py:605-630`). `kopien` und die Größe der Kopie müssen aus
     `tobibox.medieninfo` (`boxkopie.zustand`, `bytes`, `quelle`) kommen, nicht von der Platte. Das Feld `SerieDaten` (`ha/auswahl.py:78`) braucht `kopien` je Folge, `eintrag()`
     (`ha/auswahl.py:154-172`) schreibt es nur für Namen in `gueltig`, also nur Teilmenge von `folgen`.
  2. **„Fertig“ muss zum jetzigen Original passen:** Der Store sagt „fertig“, das Original kann sich geändert haben (HA7). Der Vergleich `quelle` gegen Platte braucht `mtime_ns`; `stat_folge`
     liefert heute nur Größe (`ha/media.py:329-343`, Rückgabe ohne `mtime`). Dort erweitern (kein zusätzlicher Dateizugriff), dann bleibt die Berechnung ohne I/O.
  3. **Auslöser:** Jede Zustandsänderung (fertig, veraltet, gelöscht, Fehler) ruft `hub.auswahl.anfordern()` (`ha/auswahl.py:539`; Bündelung 5 s). Im Entwurf steht das nirgends.
     Beim Bestand-Lauf (89 Dateien) entstehen so bis zu 89 Revisionen; jede heißt „neue Auswahl“ für alle Boxen. Bündeln (z. B. höchstens eine Revision je 10 min aus
     diesem Grund) oder die Revision nur ändern, wenn `kopien` sich tatsächlich ändert (so passiert es ohnehin, aber nennen).
  4. **Entfernen aus `kopien` zuerst:** Wird eine Kopie veraltet oder neu gebaut, muss die Folge **zuerst** aus `kopien` (neue Revision), erst danach darf `.box/<folge>/`
     verschwinden oder ersetzt werden. Der Tausch über `.alt` (4.2 Schritt 5) hat zwischen den zwei Umbenennungen ein Fenster ohne `.box/<folge>/`; in dem Fenster
     holt eine Box nichts, und ihr Original ist durch `- /<ordner>/<folge>` schon ausgeschlossen. Besser: neuen Ordner unter einem **neuen Namen** bauen (z. B. `.box/<folge>@<kennung>/`)
     oder erst `kopien` ändern, warten, dann tauschen.
  5. **`auswahl_id`:** `auswahl_id_von` hasht `[serie, ordner, grund, folgen]` (`ha/auswahl.py:255-259`). `kopien` nur **anhängen, wenn vorhanden**, sonst ändert sich jeder
     Hash und jeder Test mit festen Werten. Der Entwurf sagt zudem nicht, dass auch **`_eintrag_ok`** (`ha/auswahl.py:365-376`) das Feld prüfen muss (Liste von Strings, Teilmenge von
     `folgen`), sonst überlebt ein kaputtes Feld in `auswahl.json` jeden Neustart.
  6. **`bytes`:** Bei Ordner-Folgen addiert HA `AUSWAHL_TRACK_BYTES` (4096) je Track (`ha/auswahl.py:614`). Für eine Kopie sinngemäß `bytes` der Stücke + 4096 je Stück + `stuecke.json`.
     Die 1-%-Regel (`bytes_halten`, `ha/auswahl.py:262-274`) hält den alten Wert, wenn sich die Summe kaum ändert: Das stimmt hier, aber der Sprung 179 MB → 60 MB ist größer als 1 %
     und löst die Revision aus (ohnehin nötig).
  7. **Ganze Serie:** Bei Einträgen ohne `folgen` (`ha/auswahl.py:163-164`) muss `kopien` ebenfalls stehen können. Der Entwurf zeigt nur ein Beispiel mit `ordner`/`kopien`, nennt `folgen` nicht.

### HA7 (mittel): „Original geändert“ hat keinen definierten Auslöser, und der Verweis ist falsch

- **Entwurf:** 3.1 und 4.1 „ändert sich das Original, ist die Kopie veraltet (5.3)“; 4.3 „bis dahin gilt die alte Kopie nicht (die Box nimmt das Original)“.
- **Befund:** (a) 5.3 ist die Ziel-Phase der Box, nicht die Regel für veraltet. (b) Nirgends steht, **wann** HA `quelle` mit dem Original vergleicht. HA beobachtet das NAS nicht; die
  vorhandene Stelle ist `medien/pruefen` mit `pruefung_signatur` (`ha/media.py:366-373`, `ha/media.py:1026-1036`). (c) Die Box prüft nur `stuecke.json` auf Gültigkeit (5.2). Auch
  wenn HA die Folge aus `kopien` nimmt, liegt `.box/<folge>/` noch auf NAS und Box, und 5.2 lässt die Bibliothek der Box die alten Stücke **vor** dem Original nehmen. Der Satz „die Box
  nimmt das Original“ stimmt dann nur, wenn die Box die alte Kopie löscht, und rsync schützt ausgeschlossene Pfade bei `--delete` (der Filter `- /<ordner>/.box/***` bewirkt das).
- **Vorschlag:** (1) Prüfung `quelle` gegen Platte in `medien/pruefen` (Signatur schon vorhanden) und beim Start; bei Abweichung sofort `.box/<folge>/` löschen (oder `stuecke.json`
  entfernen: „ohne gültige `stuecke.json` gilt die Kopie als nicht vorhanden“, Entwurf 3.1) und Bau neu anstoßen. (2) Die Box-Bibliothek braucht ein Merkmal, das sie ohne HA entscheiden kann
  (z. B. nimmt sie die Kopie nur, wenn der Name in der aktuellen Auswahl unter `kopien` steht oder wenn `stuecke.json.quelle.bytes` zur Größe des Originals auf der Box passt). Das ist ein Punkt für das
  Box-Goldfisch-Review, aber der Vertrag (`dm`) muss ihn festlegen.

### HA8 (mittel): ffmpeg-Befehl und Schnittverfahren unvollständig

- **Entwurf:** 4.2 Schritt 3, E3 (erst ganz kodieren, dann `-c copy` mit `segment`).
- **Befund und Vorschläge:**
  1. **Strom- und Tagwahl fehlt:** Der Hörkopie-Befehl nimmt `-map 0:a:0 -vn -map_metadata -1` (`ha/hoerkopie.py:119-139`). Ohne diese Optionen tragen in der `-c copy`-Variante
     (Original ≤ 160 kbit/s, ohne `libmp3lame`) **alle Stücke das Titelbild** (APIC; bei Hörspielen oft mehrere 100 kB bis MB) und alle Tags. Das gilt für 40 % der
     Fälle (3.1 `kbit: null`), und das erste Stück wird größer als die 5 MB der Zeitrechnung (5.3).
  2. **Eine Datei statt zwei Schritte:** Der Grund für E3 („einzeln kodierte Stücke haben Vor- und Nachlauf“) entfällt, wenn ein **einziger** Kodierlauf mit
     `-f segment -segment_times …` in einem Aufruf schreibt: Der Encoder läuft durch, geschnitten wird der Ausgabestrom. Das spart die 60-MB-Zwischendatei (Ort unbestimmt:
     NAS oder lokal?) und eine Lese- und Schreibrunde. F3 sollte beide Wege messen.
  3. **Kopfdaten je Stück:** Der mp3-Muxer schreibt je Segment einen Xing/Info-Rahmen mit Encoder-Vor- und -Nachlauf. Ein Decoder, der diese Angabe auswertet, schneidet
     dann an **jeder** Grenze 25 bis 50 ms ab (Lücke genau dort, wo Abnahme 4 hören will). Optionen für das Segment-Format prüfen: `write_xing=0`, `id3v2_version` wählen
     (über `-segment_format_options`).
  4. **Bit-Reservoir:** Ein Schnitt in einem CBR-mp3 lässt die ersten Rahmen nach der Grenze ohne ihre Vordaten. Der Entwurf rechnet mit einem gestörten Rahmen (26 ms);
     `libmp3lame` kann ohne Reservoir kodieren (Option `reservoir 0`, in F3 auf dem HA-ffmpeg prüfen). Dann ist jeder Rahmen eigenständig, und auch der **harte Schnitt**
     (Notfall ohne Pause) klingt sauber.
  5. **`start_s` und `dauer_s` müssen gemessen sein,** nicht geplant: Die Schnittzeiten stammen aus `silencedetect` am Original, geschnitten wird am nächsten Rahmen des neuen Stroms
     (Versatz durch Encoder-Vorlauf). Nach dem Schneiden jedes Stück mit `ffprobe` messen (ein Aufruf je Stück, wie `ha/dauer.py:messe_folge`) und `start_s` als Summe der echten Dauern
     schreiben. Der Zeiger-Übertrag der Box (5.4) rechnet damit; sonst läuft der Fehler über die Stücke auf.
  6. **Kanäle und Abtastrate:** Eine Mono-Quelle mit 22 kHz wird bei „128 kbit/s CBR“ verdoppelt. Entscheidung für Tobias: Kanäle und Abtastrate des Originals behalten (Mono: 64 kbit/s)
     oder bewusst 128 kbit/s Stereo.
  7. **`silencedetect`-Ausgabe** kommt auf stderr (Hörkopie liest stderr nur bis zum Ende, `ha/hoerkopie.py:240-247`); für eine 75-min-Datei einige tausend Zeilen. Die Auswertung braucht eine
     eigene Funktion; `-v info` und `-f null -` benutzen, nicht den Hörkopie-Aufrufer wiederverwenden.

### HA9 (mittel): Grenzen, Zeitbudget und Fehlerbehandlung nicht vollständig übertragen

- **Entwurf:** 4.2 „Grenzen: Zeitgrenze je Datei wie bei Hörkopien (5400 s), Plausibilität, Kontingent `.box` je NAS 30 GB“.
- **Befund und Vorschläge:**
  1. Es gibt mehrere Prozesse (Pausensuche, Kodieren, Schneiden, Messen). **Eine** Grenze von 5400 s für alles ist unklar; je Prozess eine eigene Zeitgrenze setzen (Pausensuche
     60 min Dauer geteilt durch Vielfaches der Echtzeit nach F3), sonst bricht der Bau erst nach 90 min ab.
  2. **Kontingent messen:** `dateien.ordner_groesse` überspringt Ordner mit `.` (`ha/dateien.py:99-113`); die Hörkopie-Kontingentprüfung (`ha/hoerkopie.py:281`) ließe sich so nicht kopieren.
     Die Summe aller `boxkopie.bytes` im Store ist billig und stimmt, solange der Aufräumlauf Waisen entfernt.
  3. **Freier Platz** vor dem Bau prüfen (`dateien.freier_platz`, `ha/hoerkopie.py:285`): fehlt im Entwurf. Auch der „Kein-Platz“-Fehler (`ENOSPC`, `EDQUOT`) und der Fall „NAS weg“
     (`WEG`: Schlange pausiert, nichts als Fehler merken, `ha/hoerkopie.py:300-318`, `fortsetzen` `ha/hub.py:344`) gehören als Muster ausdrücklich genannt.
  4. **Plausibilität** gilt hier anders: Ausgabe ≈ Dauer × 16 000 B/s (128 kbit/s). Ausgabe außerhalb ±20 % oder Summe der Stücke-Dauern abweichend von `quelle.dauer_s` um mehr als
     einige Sekunden = Fehler `unplausibel`, nicht „fertig“. `DAUER_DECKEL_S` (48 h, `ha/const.py:307`) gilt weiter.
  5. **Fehlerzustand ohne Ausweg:** „Ein Fehlversuch je Datei und Start“ (4.2 Schritt 6), und `hoerkopie/neu_erzeugen` (Befehl 45) kennt nur Hörkopien (`ha/hoerkopie.py:644-690`).
     Ohne Knopf (8) hängt eine Folge bis zum nächsten HA-Neustart fest, auch bei behebbaren Ursachen (`kein_speicher`, NAS kurz weg). Vorschlag: Wiederholung nach einigen Stunden, dazu
     Befehl 45 um Box-Kopien erweitern (oder gleich ein eigener Befehl, dann steht er in `ws` 7).
  6. Der Bestand-Lauf hängt am Start der Integration („mit Verzögerung wie `DauerDienst`“). Er muss auch pausieren, solange der Eingang sortiert oder `medien/pruefen` läuft,
     damit nicht zwei Dienste das NAS zugleich lesen.

### HA10 (mittel): Priorität nach Nutzen und knappes Zeitziel im Notweg

- **Entwurf:** 4.1 „zuerst Folgen, die in einer Auswahl stehen (`tobie` vor den anderen)“; 4.2 Schritt 3 „ohne `libmp3lame` … erstes Stück 11 MB … unter 30 s“.
- **Befund:** (a) Wird ein Tobie **neu** einer langen Einzeldatei zugeordnet (Konfig), reiht sich die Folge in den laufenden Bestand-Lauf ein, der bis dahin dauern kann; der Entwurf
  nennt kein Vorziehen. (b) Im Notweg liegt die Rechnung bei etwa 14 s − 7 s + 15 s = 22 s (5.3); die Messung 0,75 MiB/s und Ping 1,3 s ist eine Schätzung. 30 s ist
  ohne Reserve. (c) `Auswahl.serien_in_auswahl`/`folgen_im_ziel` (`ha/auswahl.py:849-853`) liefern die Reihenfolge schon, aber nur für die Boxen insgesamt (eine Liste für alle).
- **Vorschlag:** Auslöser „Zuordnung geändert“ und „Folge neu in `tobie`-Eintrag“ reihen die Folge **vorn** ein (wie `vorgezogen`, `ha/hoerkopie.py:575-590`). Das erste Stück
  **kürzer** wählen (z. B. 90 bis 120 s statt 5 min): halbiert die Wartezeit im Hotspot und macht den Notweg (`-c copy` mit 320 kbit/s: 3 bis 4 MB) tragbar. Der Rest
  bleibt bei 5 min. Kostet nur eine zusätzliche Grenze in `stuecke.json`; für die Knöpfe (6) bleibt es unsichtbar, solange „Abschnitte“ ohnehin unsichtbar sind.

### HA11 (mittel): Vertragsänderungen, die der Entwurf vergisst (Abschnitt 7)

- **Befund:** Die Tabelle in 7 kennt nicht:
  - `ha-websocket-v1.md` 14.1 / 3.1: neue **Fähigkeit** (z. B. `boxkopie`), solange ffmpeg die Voraussetzung ist; ältere Integrationen blenden Zeile und Anzeige (8) sonst falsch ein.
    `hello.grenzen` (`ha/hub.py:1169-1178`) bekommt wohl einen Zähler (Schlange Box-Kopien) für die Technik-Seite (`frontend/seiten/technik.js`).
  - `ha-websocket-v1.md` 14.8: Der Satz „**Die Box bekommt immer das Original**“ und „Papierkorb und Umbenennen berühren die Kopien nicht“ (`ws:3198-3205`) widerspricht dem Entwurf.
    7 nennt nur `data-model.md` 11; 14.8 gehört dazu. Auch `ha/hoerkopie.py:6` (Modulkopf) trägt den Satz.
  - `mqtt-v1.md` 3.9, Zeile zu `folgen`: „Dateinamen auf dem NAS, keine Muster“ (`mqtt:631`, Box vergleicht Namen unverändert). `kopien` braucht dieselbe Prüfregel (`folge_gueltig`) und eine Aussage,
    ob ein Name aus `kopien`, der nicht in `folgen` steht, ungültig ist (Box verwirft die Nachricht ab 1 % ungültiger Einträge; `ha/auswahl.py:152-153`).
  - `data-model.md` 5a (Store `tobibox.medieninfo`): Das Feld `boxkopie` in `folgen.<Folge>` und der Hinweis, dass `uebertrage_folge`/`loesche_folge`/`bereinige` es mitführen.
  - `data-model.md` 10 (Einsortieren) und 1.6: `.box/` als zweiter Schreibbereich von HA **innerhalb** von `medien/` (bisher schreibt HA dort nur `serie.json` und Cover, und der Sync liest sie).
  - Texte: `strings.json`, `translations/`, `frontend/texte.js` für die Zeile in 8; sowie das Ereignis `serien_geaendert` bei Zustandswechsel der Kopie (sonst zeigt die Seite „vorbereitet“ erst nach Neuladen).
- **Vorschlag:** Tabelle 7 um diese Zeilen ergänzen, die Fähigkeit und den Befehl (HA9 Punkt 5) im Vertragsabschnitt `ws` einplanen.

### HA12 (niedrig): Kleinere Auswirkungen auf bestehenden Code

- `EingangsDienst._index_neu` (`ha/eingang.py:638-657`) läuft mit `wurzel.rglob("*")` über **alle** Dateien einer wiederhergestellten Serie und hasht jede Audiodatei; `.box/…/001.mp3`
  zählt mit (nur der Dateiname wird auf `.` geprüft). Folge: bis zu 5 GB nutzlos gehasht, die Treffer sind ohnehin leer. Dotfolder dort auslassen.
- `papierkorb_anlegen` (`ha/media.py:445-446`) und `loesche_baum` (`ha/dateien.py:140-149`) rechnen ohne `.box`: `groesse_bytes` im Papierkorb ist zu klein, das „freigegeben“ nach
  Leeren ebenfalls. Nur Anzeige; in die Notizen von 5a aufnehmen.
- `ha/cover.py:321` listet den Serien-Ordner (`os.scandir`) nach Namen in Kleinschreibung: harmlos, aber `.box` darf nie in einen Cover-Pfad rutschen. Test ergänzen.

### HA13 (niedrig): Der Zweig `art = kapitel` ist ohne Daten

- **Entwurf:** 4.2 Schritt 2, 6 „Kapitel“. **Befund:** `fakten.md` F1 (Brief): Keine der 89 langen Einzeldateien hat Kapitel. Der Zweig (Kapitelgrenzen, Mindestlänge 20 s, Knöpfe nach Kapitel) ist
  nicht prüfbar und doppelt den Aufwand in `pointer.py`. **Vorschlag:** Für S1 streichen („wenn Kapitel gefunden werden: wie `abschnitte` behandeln“), später erweitern. Kapitel aus
  `MedienInfo.kapitel` (`ha/medieninfo.py:151-158`) bleiben für das Original in HA unverändert.

### HA14 (niedrig): Zwei Wahrheiten (Store und `stuecke.json`)

- **Befund:** 3.1 und 4.2 Schritt 6 führen den Zustand zweimal: in `stuecke.json` (Platte) und in `tobibox.medieninfo` (`boxkopie`). Geht der HA-Store verloren (Wiederherstellung einer
  Sicherung), kennt HA keine Kopie, obwohl sie da ist; die Hörkopie löst das mit „wiedergefunden“ (`ha/hoerkopie.py:564-566`). Der Entwurf übernimmt das nicht.
- **Vorschlag:** Die Platte (`stuecke.json`) gilt; der Store ist Zwischenspeicher und enthält zusätzlich `fehler` und `zeit`. Beim Start und im Bestand-Lauf wird eine gültige
  `stuecke.json` mit passendem `quelle` in den Store übernommen („wiedergefunden“), kein Neubau.

### HA15 (niedrig): Verschiedenes

- **Andere Formate:** `ENDUNGEN` umfasst `m4a`, `m4b`, `flac`, `ogg`, `opus`, `wav` (`ha/const.py:40`). Die Messung der Box (nur mp3) gilt heute. Der Entwurf sagt „andere Formate bekommen keine
  Kopie“ (4.2 Schritt 1); bei FLAC (fünffach so groß) wäre der Nutzen am größten. Als bewusste Grenze in 1 („Nicht Ziel“) und 10 festhalten, nicht nur in einem Nebensatz.
- **Namen der Stücke:** `001.mp3` unter `.box/<Folge>.MP3/`: Der Ordner heißt wie eine Audiodatei. Das stört HA nicht (Punkt-Ordner), kann aber QNAP-Indexer oder `rsgain`-Skripte
  verwirren, die nach Endung `*.MP3` suchen und Ordner nicht ausschließen. Mit F3 und dem `rsgain`-Test prüfen.
- **Rechte:** HA legt `.box` mit seinem Nutzer an; das Konto, das die Box zum Lesen nutzt, muss es lesen können (Hörkopien hatten das Problem nie, weil sie nie gelesen werden). In die Abnahme 1 aufnehmen.

---

## Geprüft und richtig

- **HA ignoriert `.box/` beim Auflisten:** `liste_auf_platte` überspringt Namen mit `.` am Anfang (`ha/media.py:354`); die Box-Bibliothek ebenfalls (`box/library.py:93`).
- Auch die Hilfsfunktionen lassen Punkt-Ordner aus: `ordner_groesse` und `zaehle_audio` (`ha/dateien.py:99-122`, `ordner[:] = …`), `ist_audio` (`ha/dateien.py:127`),
  `tracks_in_ordner` (nur Dateien direkt im Ordner, `ha/dateien.py:130-135`), `_audio_uebrig` (`ha/eingang.py:1496-1507`), `_liste_ordner` (`ha/media.py:939-946`).
  `stat_folge`, `pruefung_signatur`, `scanne_serien` arbeiten nur mit Namen aus `serie.folgen`, also nie mit `.box`.
- **HA sieht die Kopie nicht als Folge, zählt sie nicht, sortiert sie nicht in `serie.json` ein:** folgt aus dem Obigen; `_pruefe_ordner` baut `serie.folgen` nur aus `liste_auf_platte`
  (`ha/media.py:1013-1024`).
- **`audio.py` kann `.box` nicht erreichen:** `suche_datei` nimmt die Folge nur, wenn der Name in `serie.folgen` steht (`ha/audio.py:93-113`), der Pfad wird auf `medien/` und Serien-Ordner begrenzt.
- **`hoerkopien/` bleibt für die Boxen gesperrt** (`docs/data-model.md:1066-1067`, `ws:3205`), `medien/` ist der einzige Teilbaum der Box (`fakten.md` 9).
- **Hörkopien-Zeitpunkt:** Bestand nur auf Anfrage (`ws:3200`, `ha/hoerkopie.py:7-9`), deshalb muss der Hintergrundlauf neu gebaut werden (4.1 zu Recht „anders als bei Hörkopien“).
- **Vorlage Neu-Einsortiert:** `ha/eingang.py:1329` ruft `hoerkopie.neu_einsortiert`; ein zweiter Aufruf daneben ist die richtige Einhängestelle.
- **Speichergrenze und `nice`:** `ha/hoerkopie.py:219-227` (`RLIMIT_AS`, `os.nice(10)`); `ffmpeg_programm` (`ha/hoerkopie.py:89-100`) liefert dasselbe ffmpeg wie die Hörkopie.
- **Atomares Schreiben:** `dateien.schreibe_json_atomar` (`ha/dateien.py:54`) existiert für `stuecke.json`; Umbenennen eines Ordners auf derselben Freigabe ist der übliche Weg im Code
  (`verschiebe_ohne_ueberschreiben`, `ha/dateien.py:70-96`).
- **Auswahl ist additiv:** Die Box liest je Eintrag nur bekannte Felder (`box/src/tobibox/auswahl.py:192-203`), ein unbekanntes `kopien` bricht eine alte Box nicht (Entwurf 5.1).
  `auswahl_id` bleibt vergleichbar, solange das Feld nur angehängt wird (HA6 Punkt 5).
- **Bytes der Auswahl sind nur Anzeige** (`mqtt-v1.md:628`), der Platzplan rechnet mit den echten Größen (Entwurf 5.1, `fakten.md` 13).
- **Medieninfo hält die Dauer des Originals** (`ha/medieninfo.py:66-71`): „HA rechnet weiter mit dem Original“ (Entwurf 1) stimmt; `folge_dauer_s` in `gespielt` nimmt HA aus der Medieninfo (`mqtt:805`).
- **Kontingent und Zeitgrenze als Konstanten** nach dem Muster `HOERKOPIE_*` sind in `ha/const.py:321-344` vorhanden und lassen sich nachbauen.
