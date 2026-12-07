# Schneller Start: Review Goldfisch, Seite der Box

Gegenstand: `design_draft.md` Rev. 1, Abschnitte 5, 6, 9, 10 (soweit sie die Box berühren). Geprüft gegen `fakten.md`, `deploy/pi/mpd.conf` und den Code unter `box/src/tobibox/`.
Den rsync-Filter habe ich mit rsync 3.5.2 lokal nachgespielt. Nicht geprüft: MPD und mp3-Schnitt auf dem echten Pi, ffmpeg auf dem QNAP.

Zählung: 6 hoch, 9 mittel, 3 niedrig (18 Befunde).

---

## Hoch

### BX1: Das Original wird auf der Box nie gelöscht (hoch)

**Behauptung (5.1, Abnahme 9.7):** „ein Original auf der Box fällt beim nächsten Lauf wie jede abgewählte Datei weg“; „Original auf der Box ist nach dem Umstieg gelöscht, Platz frei“.

**Befund:** Das stimmt nicht, aus zwei Gründen.
1. Die Zeile `- /<ordner>/<folge>` ist ein Ausschluss. Ohne `--delete-excluded` schützt ein Ausschluss die Datei auf der Empfängerseite vor `--delete`. Das sagt der Code selbst: `box/src/tobibox/sync.py:131-144` („`--exclude` schützt sie auch vor `--delete`“) und `sync.py:138` („kein `--delete-excluded`“).
   Probe mit rsync 3.5.2: Filter `- /ord/A.MP3`, `+ /ord/.box/`, `+ /ord/.box/A.MP3/***`, `- /ord/.box/***`, `+ /ord/***`, `- *`. Lag `ord/A.MP3` schon im Ziel, blieb es nach `rsync -r --delete` liegen.
2. Gelöscht wird auf der Box nicht über rsync, sondern über die Löschliste des Plans (`sync.py:31`, `_loesche_einheit` `sync.py:1020`). In `rechne_plan` (`box/src/tobibox/auswahl.py:537-557`) wird ein Ordner mit `zu.ganz` übersprungen. Bei Folgen-Zielen bleibt jede Folge in `zu.folgen`. Das Original taucht also nie in der Löschliste auf. `einheiten_im_ordner` (`auswahl.py:324-340`) überspringt Ordner mit `.` am Anfang und kennt `.box` nicht.

**Folge:** Nach dem Umstieg liegen Original und Kopie nebeneinander. Das sind etwa 140 % statt 40 % und der Platzgewinn von Abschnitt 1 entfällt. Abnahme 9.7 schlägt fehl.

**Vorschlag:** Neue Löschart „ersetztes Original“ im Plan. Ein Original wird eine Einheit der Löschliste, sobald (a) `kopien` die Folge nennt, (b) die Kopie lokal vollständig ist (alle Stücke laut `stuecke.json` da, `stuecke.json` gültig) und (c) das Original nicht spielt oder in der Warteschlange steht (bestehender MPD-Schutz in `_loesche_einheit`). Die Einheit wird im Design 5.1 und in `docs/designs/auswahl-je-box.md` beschrieben. Das Löschen läuft über das vorhandene Umbenennen nach `.loeschen-<n>`. Bis die Kopie vollständig da ist, bleibt das Original liegen, sonst gibt es eine Lücke.

### BX2: Die Ziel-Phase hat eigene Filter, 5.1 und 5.3 nennen nur `baue_filter` (hoch)

**Behauptung (5.1, 5.3):** Filter in `auswahl.py:baue_filter`; die Ziel-Phase „behandelt eine Folge mit Kopie wie eine Ordner-Folge“; Z0 listet zusätzlich `.box/<folge>/`, Z1 holt `stuecke.json`.

**Befund:** Die Ziel-Phase baut ihre Filter selbst (`sync.py:1263-1385`, `_schreibe_ziel_filter` `sync.py:1262`), ohne `baue_filter`.
- `zerlege_folgen` (`sync.py:278-295`) kennt nur Pfade mit 1 oder 2 Teilen. `.box/<folge>/001.mp3` hat 3 Teile und fällt weg. Das Original steht in `datei_folgen`, also läuft `start in datei_folgen` (`sync.py:1350`) in den Ein-Schritt-Weg für die ganze Datei. Genau das soll nicht passieren.
- Der letzte Schritt „rest“ (`sync.py:1368-1376`) nimmt bei Folgen-Ziel `inc_folge(start)` (holt das Original) und bei `z.ganz` `+ /po/***` (holt Original **und** alle `.box/`-Ordner der Serie).
- Z0 (`sync.py:1281`) listet mit `+ /po/***` alles. Das ist richtig, aber der Code muss daraus eine dritte Struktur „Kopie je Folge“ machen. Die Stückpfade sind `.box/<folge>/<nnn>.mp3` und stehen so auch in `var/teilfolgen.json` und in `Serie.tracks` (siehe BX9).
- Z1 braucht Includes für `.box/`, `.box/<folge>/` und `.box/<folge>/stuecke.json`. Sonst kommt nichts an.

**Vorschlag:** In 5.3 ausdrücklich die Stellen nennen und eine Hilfsfunktion `kopie_includes(ordner, folge)` / `kopie_ausschluesse` verlangen, die `baue_filter` **und** `_ziel_ablauf` gemeinsam benutzen. In `_ziel_ablauf` gilt: Hat die Folge laut `kopien` (und laut Z0: `stuecke.json` und mindestens ein Stück auf dem NAS) eine Kopie, wird sie wie eine Ordner-Folge mit Pfad `.box/<folge>` behandelt, und das Original kommt in keinem Schritt vor. Tests: Ziel-Phase mit Kopie, mit `z.ganz`, mit Folgen-Ziel, mit Lesezeichen in Stück 5.

### BX3: Das Ziel kennt die Position nicht, das erste Stück ist dann das falsche (hoch)

**Behauptung (5.3):** „Start-Stück `s` aus dem Zeiger, umgerechnet nach 5.4“.

**Befund:** `ev.Ziel` trägt nur `lesezeichen_folge` und `lesezeichen_track` (`box/src/tobibox/events.py:75-86`), keine Position. Die Sitzung füllt es mit dem Track des Zeigers (`session.py:278`). Bei einem alten Zeiger (Track 0, Position 40 min) ist `lesezeichen_track = 0`, also `s = 0`.
Die Ziel-Phase holt dann Stück 0, 1, 2 und danach den Rest in rsync-Reihenfolge (001, 002, …). Gespielt werden soll aber Stück 8. Das Stück 8 kommt erst nach 3 bis 7, rund 25 MB, über das Relais etwa 35 s. Das 30-s-Ziel (Abnahme 9.5 in Verbindung mit 9.3) wird für genau die Tobies verfehlt, die schon ein Lesezeichen im Original haben, also für alle Bestandstobies.

**Vorschlag:** `Ziel` bekommt `lesezeichen_position_s` (Vertrag `core-interface.md` 3.8, in 7 nachtragen). `_ziel_ablauf` rechnet nach Z1 mit `stuecke.json` um (`s` und Position im Stück) und holt erst dann. Wegen des Ablaufs der Lesezeichen (Entscheidung N) ist `lesezeichen_track` schon 0, wenn der Zeiger abgelaufen ist (`session.py:278`). Dann ist `s = 0` richtig und die Position wird nicht benutzt; das muss im Design stehen.

### BX4: „Der Platzplan braucht keine Änderung“ stimmt nicht (hoch)

**Behauptung (5.1):** „Der Platzplan rechnet mit den echten Größen aus `--list-only` … und braucht keine Änderung.“

**Befund:** `rechne_plan` zählt, was der Eintrag aus der Quelle „braucht“, über `_schluessel_eintrag` (`auswahl.py:404-417`).
- Bei `ganz` ist das `dict(q)`: Original **und** alle `.box/`-Dateien der Serie, auch die Kopien, die der Filter nie holt.
- Bei Folgen-Zielen zählt `_passt_zu_folge` (`auswahl.py:400-401`) nur Pfade, die mit dem Folgennamen beginnen. Gezählt wird das Original, die Kopie (`.box/<folge>/…`) nicht.
Damit stimmen `soll`, `bedarf`, Kapazität und `fits` nicht. `plan.dateien` und `_dateien_im_umfang` (`sync.py:1010-1018`, Nenner des rsync-Schutzes) sind ebenfalls falsch. Folge: falsches „passt nicht“ (Weggelassenes) oder, bei Folgen-Zielen, zu wenig Platz geplant und `kein_platz` erst im Trockenlauf.
Dazu kommt der Spitzenbedarf: Während des Umstiegs liegen Original und Kopie gleichzeitig auf der Box (BX1).

**Vorschlag:** `Eintrag` bekommt `kopien`. `_schluessel_eintrag` rechnet je Folge mit Kopie: Kopie-Dateien statt Original; `.box/` fremder Folgen nie. In `docs/designs/auswahl-je-box.md` 5.2 beschreiben; Tests für `ganz` und Folgen-Ziel. Der Spitzenbedarf gehört in 5.1 (Reserve oder „Kopie zuerst, dann erst Original löschen, wenn Platz knapp: Original zuerst weg, solange Kopie nicht begonnen ist“ entscheiden).

### BX5: Mögliche Falle bei MPD: Ordner mit `.` am Anfang (hoch, ungeprüft)

**Behauptung (3, 5.2):** `.box/` wird von HA und Box-Bibliothek übersprungen und dient deshalb als Versteck. Die Box „liest `.box/` ab jetzt“.

**Befund:** Die Box-Bibliothek liest nur über das Dateisystem. Abgespielt wird aber über MPD: `_abspielen` hängt `f"{ordner}/{track}"` per `add` an (`box/src/tobibox/player.py:407-448`). `deploy/pi/mpd.conf` setzt `auto_update "no"`, die Box ruft `update` selbst auf. Ob MPD beim Einlesen Ordner und Dateien mit `.` am Anfang übernimmt, ist weder im Repo noch in `fakten.md` belegt. Ich halte es für wahrscheinlich, dass MPD versteckte Einträge überspringt. Dann gibt `add` „No such directory“, `_abspielen` überspringt alle Tracks (`datei_fehlt`) und es kommt `kein Track der Folge im MPD-Bestand`. Das wäre das Ende des ganzen Entwurfs, und erst die Abnahme am Pi würde es zeigen.

**Vorschlag:** Vor dem Bau (Abschnitt 9, F3 erweitern) ein Test am Pi: `mkdir -p …/medien/<serie>/.box/x`, mp3 hinein, `mpc update`, `mpc ls`/`mpc add`. Fällt er schlecht aus, ist die Alternative ein Name ohne Punkt, der HA und Box-Bibliothek trotzdem nicht als Folge zählt (z. B. fester Name `_box`; `_…` ist schon für `_upload`, `_papierkorb` reserviert, `auswahl.py:101-104`), mit Ausnahme in `ha/media.py` und `library.py`. Das ändert dann Abschnitt 3 und die Filter.

### BX6: Löschgrenze 25 % und „Dateien-Schutz“ bremsen den Umstieg aus (hoch)

**Behauptung (5.1):** „Löschregeln wie heute“.

**Befund:** Löscht die Box erst mit BX1 behoben die Originale, sind das bei vielen langen Einzeldateien schnell mehr als 25 % der Medien-Bytes (`auswahl.py:44`, `_pruefe_grenzen` `sync.py:957-975`), die Grenze gilt je Lauf und je 24 Stunden. Dann wartet die Box auf Bestätigung durch Eltern (`wartet_bestaetigung`) und holt in dieser Zeit nichts Neues (`sync.py:1219`, „beim Warten nur `tobie`“). Das tritt gerade beim ersten Lauf nach der Einführung auf, wenn die Kopien nach und nach fertig werden und die Auswahl jedes Mal neu rechnet.

**Vorschlag:** Entscheiden (Tobias): Ersetztes Original zählt **nicht** in die 25-%-Grenze, weil der Inhalt erhalten bleibt, nur wenn die Kopie lokal vollständig ist. Im Design 5.1 festhalten und `_pruefe_grenzen` entsprechend anpassen. Abnahme 9 um „viele Originale gleichzeitig“ ergänzen.

---

## Mittel

### BX7: Auswahl-Auswertung `weicht_ab` und `.box`-Reste (mittel)

**Befund:** `weicht_ab` (`auswahl.py:668-701`, benutzt in `app.py:759`) prüft bei Folgen-Zielen, ob zu jeder Folge ein Pfad `r == f` oder `f/…` lokal liegt. Ist das Original weg und nur `.box/<f>/…` da, gilt die Folge als fehlend und die Box startet bei jeder Auswahl einen Sync „auswahl_neu“ (`keine_abweichung` wird nie erreicht). Umgekehrt ist `.box/<folge>/` keine Einheit (`einheiten_im_ordner` überspringt `.`-Ordner). Wird eine Folge in einem Folgen-Ziel-Ordner abgewählt, bleibt ihre Kopie liegen.
Dazu: Eine Kopie, die in `kopien` nicht mehr steht, wird wegen `- /<ordner>/.box/***` nie von rsync gelöscht (Ausschluss schützt).

**Vorschlag:** `weicht_ab` und `einheiten_im_ordner` um „Folge hat Kopie lokal“ erweitern. Eigene Löschart „Kopie ohne Eintrag in `kopien`“ (aber nicht, solange das Original fehlt, sonst steht die Folge ohne Ton da). Tests.

### BX8: Vorrang der Kopie in der Bibliothek ist zu grob (mittel)

**Behauptung (5.2):** Eine Kopie mit gültiger `stuecke.json` gilt „vor“ der Datei. Fehlt ein Stück, ist es eine Teilfolge.

**Befund:**
1. Liegt das Original **vollständig** auf der Box und kommt die Kopie erst nach und nach, würde die Bibliothek sofort auf die Teilfolge umschalten (neue Lücken, Wartezeit auf Stück n, obwohl die ganze Datei da ist). Das ist eine Verschlechterung gegenüber heute.
2. Keine Prüfung gegen das Original: Ändert sich das Original auf dem NAS, bleibt eine alte Kopie auf der Box liegen (der Ausschluss schützt sie, BX7) und wird weiter vorgezogen, obwohl `quelle` nicht mehr passt. Die Box hat `quelle.bytes` und `mtime_ns` aus `stuecke.json` und kann sie mit einem lokalen Original vergleichen.
3. Rennen bei HA: Baut HA eine Kopie neu (4.2 Schritt 5: Umbenennen nach `.alt`), fehlt `.box/<folge>/` auf dem NAS kurz. Die Box sieht ein `kopien` mit Eintrag, aber keine `stuecke.json`; der Filter lässt das Original weg, es kommt nichts.

**Vorschlag:** (a) Kopie hat Vorrang nur, wenn sie vollständig ist, oder wenn das Original lokal fehlt. (b) Ist das Original lokal da, muss `quelle` zu Größe und Zeit passen, sonst gilt die Kopie nicht. (c) Eine Folge in `kopien` zählt für Filter und Ziel-Phase nur, wenn Z0/die Quellenliste `stuecke.json` zeigt; sonst gilt das Original (Rückfall, auch für Ziel-Phase).

### BX9: Bibliothekswechsel während des Spielens (mittel)

**Befund:** Spielt die Box das Original und die Kopie wird fertig (oder wird als Teilfolge sichtbar), lädt `app` die Bibliothek neu (`BibliothekGeladen`, `app.py:929-947`). `Serie.tracks[folge]` wechselt von `(Original,)` zu den Stücken. Die MPD-Warteschlange hat aber nur das Original. Danach zeigen `weiter`/`zurueck` (`pointer.py:232-258`) und die Positionsmeldung auf einen Track, der in der Warteschlange nicht existiert. Position und Track werden mit dem neuen Modell gespeichert (Track 0, Position 2400 s) und erst beim nächsten Laden umgerechnet.

**Vorschlag:** Die Folge, die gerade spielt, bleibt bis zum Ende der Sitzung (oder bis zum Wechsel der Folge) bei der Fassung, mit der sie begonnen wurde. Der Wechsel zur Kopie gilt erst beim nächsten `Abspielen`. In 5.2 festhalten, Test mit „Kopie erscheint, während das Original spielt“.

### BX10: Reihenfolge der Filterzeilen muss im Design stehen (mittel)

**Befund:** rsync nimmt die erste passende Regel. Meine Probe mit vertauschter Reihenfolge (`- /ord/.box/***` vor `+ /ord/.box/A.MP3/***`) holte **keine** Kopie, und das Original fehlte auch. 5.1 beschreibt die Reihenfolge nur teilweise („zuerst `-` Original, dann `+ .box/`, `+ .box/<folge>/***`. Sonst `- .box/***`“).
Richtig (und von mir getestet): `- /<o>/<folge>` (je Kopie), `+ /<o>/.box/`, `+ /<o>/.box/<folge>/***` (je Kopie), `- /<o>/.box/***`, dann erst `+ /<o>/***` bzw. `+ /<o>/serie.json` + Folgen. Die Zeilen müssen **vor** den Includes der Serie stehen und **nach** den Regeln (1) bis (3). Ohne `kopien` (alte Auswahl) entfällt `- .box/***` nicht: Es schützt die Box vor fremden Kopien.
Bei mehreren Einträgen mit gleichem `ordner` (`fasse_zusammen`, `auswahl.py:220-232`) ist `kopien` die Vereinigung.

**Vorschlag:** Reihenfolge und Vereinigung in 5.1 ausschreiben; `Zusammen` bekommt `kopien`; Unit-Test mit rsync (`--list-only` gegen ein Verzeichnis) in `box/tests`.

### BX11: Jede fertige Kopie ändert die `auswahl_id` (mittel)

**Behauptung (5.1):** „`auswahl_id` rechnet `kopien` mit ein (eine neue Kopie ist eine neue Auswahl).“

**Befund:** Der Bestandslauf (4.1) macht über 89 Dateien nacheinander Kopien fertig. Jede ändert `kopien` und damit `auswahl_id` und `revision`. Die Box startet bei jeder neuen Revision einen Sync („auswahl_neu“, `app.py:759-762`), neue Revisionen brechen laufendes Löschen ab (CB-3) und die Prüfung der 25-%-Grenze beginnt von vorn. Das kann auf Box 1 (Akku, Hotspot) viele kurze Läufe machen.

**Vorschlag:** HA bündelt Änderungen von `kopien` (höchstens eine Auswahl-Änderung je 15 Minuten, oder erst beim Ende des Hintergrundlaufs je Serie). Die Box ignoriert eine Auswahl, die sich nur in `kopien` einer Folge ändert, die nicht lokal liegt und nicht zur Ziel-Phase gehört, bis zum nächsten Takt. Im Design festhalten.

### BX12: Zeitbudget 5.3 ist knapp gerechnet (mittel)

**Behauptung:** Z0 und Z1 je etwa 2 s, erstes Stück 7 s, Abfrage 2 s, Teilladen und MPD-Update 1 s: etwa 14 s über das Relais.

**Befund:** Mit „Ping 1,3 s“ ist eine rsync-Daemon-Verbindung deutlich teurer als 2 s: TCP, Begrüßung, Modulwahl und Anmeldung (Challenge), Dateiliste, erst dann Daten, grob 4 bis 6 Umläufe, also 5 bis 8 s je Aufruf. Die Ziel-Phase braucht mindestens drei Aufrufe (Z0, Z1, erstes Stück). Realistisch liegt der Wert bei 22 bis 30 s, nicht 14 s. Dazu das Aufwecken der Tailscale-Verbindung nach Ruhe. Zahlen zu dieser Strecke gibt es nicht (`fakten.md` 12 „nicht gefunden“). Die 30 s aus dem Ziel sind damit nicht gesichert, besonders mit BX3.

**Vorschlag:** Vor dem Bau messen (F3): Zeit eines `--list-only` und eines Ein-Datei-Aufrufs über das Relais. Wenn nötig, Aufrufe sparen: Für eine neue Folge (`s = 0`) ein einziger rsync, der `serie.json`, `.box/<folge>/stuecke.json` und `001.mp3` zusammen holt (Name des ersten Stücks ist per Konvention `001.mp3`), ohne vorheriges Z0; die Soll-Liste kommt aus `stuecke.json`. So fällt Z0 weg. 5.2 sagt ohnehin „Soll-Liste aus `stuecke.json`“.

### BX13: ReplayGain: Rennen mit `rsgain` (mittel)

**Behauptung (4.2 Schritt 4):** Tags des Originals werden in jedes Stück kopiert.

**Befund:** `rsgain` läuft alle 15 min auf dem NAS und schreibt Tags in „neue Dateien“ (`docs/designs/box-software.md` D6, Zeilen 289-296). Wird die Kopie gebaut, bevor das Original getaggt ist, haben alle Stücke keine Tags (leiser um 6 dB, `mpd.conf` `replaygain_missing_preamp -6`). Sieht `rsgain` später `.box/` an, schreibt es **je Stück** einen eigenen Track-Gain. Dann springt die Lautstärke an den Stückgrenzen. Ob `rsgain` Unterordner erfasst, ist offen (`fakten.md` 14). Wird das Original später getaggt, ändert sich seine Größe und Zeit, die Kopie ist veraltet und wird neu gebaut.

**Vorschlag:** Kopie erst bauen, wenn das Original ReplayGain-Tags trägt (sonst warten, Zustand „wartet auf Lautheit“). `rsgain` darf `.box` nie anfassen (Ausschluss in der Container-Konfiguration prüfen; wirkt `-S` für Stücke mit Tags?). In 9 messen: `mpc` Lautstärke, oder `ffprobe` der Stücke.

### BX14: Übertrag: Ort, Reihenfolge und Randfälle fehlen (mittel)

**Behauptung (5.4):** Umrechnung „beim Laden der Bibliothek und in der Ziel-Phase“.

**Befund / Lücken:**
1. **Wer schreibt?** Die Bibliothek ist eine reine Leseschicht; `resume.json` gehört der Sitzung/dem Kern (`store.py`, Schreibbudget `dm` 1.7). Der Entwurf sagt nicht, welche Stelle umrechnet und speichert. Die Bibliothek wird alle 5 s teilweise neu geladen (`TEILLADEN_ABSTAND_S`).
2. **Idempotenz:** Nach der Umrechnung steht der Zeiger auf Track ≥ 1 und löst die Regel nicht erneut aus. Ein Zeiger auf Track 0 in Stück 0 bleibt, dazu muss die Grenze „hinter dem Ende von Stück 0“ definiert sein: `dauer_s` aus `stuecke.json` oder `start_s` des Stücks 1? Empfehlung: `start_s` von Stück 1 (dann ist der Übergang eindeutig, ohne Rundungsfehler der Kopfdauer).
3. **Zeitstempel und Zähler:** Die Umrechnung darf `zaehler` und `benutzt_wall` nicht ändern (sonst verlängert sie das Lesezeichen, Entscheidung N, oder löst eine Speicherung aus). `neuer_zeiger` (`pointer.py:~290`) erhöht den Zähler; nicht benutzen.
4. **Rücksprung 3 s:** Liegt die Position bis 3 s hinter dem Stückanfang, springt der Rücksprung (`ruecksprung`, `pointer.py:97`) nicht ins vorige Stück. Das Kind verpasst bis zu 3 s. Besser: erst `Position − 3 s` rechnen, dann umrechnen.
5. **Restregel:** Reihenfolge festlegen: erst Übertrag, dann Restregel (`session.py:355-395`). Sonst gilt „Position mehr als 2 s hinter der Trackdauer → Ausnahme“ und die Folge wird nicht als fertig erkannt.
6. **Teilfolge:** Wird auf Stück `k` umgerechnet, das noch fehlt, wartet die Sitzung (S4). Ist das auch gewollt, wenn `lesezeichen` abgelaufen ist? Dann ist das Ziel `s = 0` und die Frage stellt sich nicht; ausdrücklich schreiben.
7. **Rückweg verliert die Stelle** (`ci:605-608`): Das betrifft auch den Fall, dass HA eine Kopie löscht (Fehler, Aufräumlauf, Original ersetzt), nicht nur ein geändertes Original. Als bekannte Grenze benennen. Stückgrenzen sind 5 min, den Verlust kann man bei Abschnitten durch eine Rückrechnung beim Umstieg auf das Original (Start = `start_s[k] + Position`) vermeiden, falls `stuecke.json` noch lokal liegt.
8. **`kbit: null`-Fall:** `start_s` ist die Zeit im Original, die Stücke sind Kopie ohne neu Kodieren, die Rechnung ist dieselbe. Beim neu Kodieren stimmen Zeitachsen bis auf einen Rahmen (26 ms) und die Encoder-Vorlaufzeit (etwa 25 ms) überein; das ist für ±3 s unkritisch. `start_s` sollte aber die **tatsächlich geschnittene** Stelle sein (aus `-segment_list`), nicht die gewünschte.

**Vorschlag:** Abschnitt 5.4 um diese Punkte ergänzen; Tests laut Abschnitt 10 („Zeiger an Stückgrenzen“) ausformulieren: Position `start_s[k] − 0,1`, `= start_s[k]`, `+ 0,1`, Position hinter dem Gesamtende, Zeiger abgelaufen, Serien-Zeiger und Folgen-Zeiger.

### BX15: Kopien auf alten Boxen sind teurer als „stört nicht“ (mittel)

**Behauptung (5.1, 10):** Eine Box mit altem Stand „holt das Original und mit `***` auch `.box/`, liest `.box/` aber nicht. Das kostet Platz, stört nicht.“

**Befund:** Das Parsen ist unkritisch (`parse_auswahl`/`parse_eintrag` ignoriert unbekannte Felder, `auswahl.py:192-203`). Aber bei `ganz` holt die alte Box alle Kopien der Serie dazu (etwa +40 % für alle langen Dateien). Der Plan zählt das zwar mit (`dict(q)` enthält `.box/`), aber ein Stand mit knappem Platz kippt dadurch nach „weggelassen“. Das trifft Box 2, solange sie nicht aktualisiert ist.

**Vorschlag:** In 11 festlegen: S2 (Box) wird eingespielt, **bevor** HA `kopien` meldet und bevor der Hintergrundlauf Kopien baut; ersatzweise baut HA erst Kopien, wenn die Box-Version (Status `version`) es kann. Das gilt auch dann, wenn nur eine der beiden Boxen aktualisiert ist.

---

## Niedrig

### BX16: Knöpfe: Namen und Quellen der Lage (niedrig)

- „`art`“ ist in `pointer.py` schon der Zeigerart `serie`/`folge` zugeordnet (`Art = Literal["serie","folge"]`, `pointer.py:~25`). Abschnitt 6 schreibt „mit `art` und der Lage als Eingabe“. Für die Kopieart einen anderen Namen wählen (`kopie_art`), sonst Verwechslung in Code und Vertrag.
- „Nur eine Folge“: gemeint ist `folgen_von(serie)` = `Serie.soll or Serie.folgen` (`pointer.py:51`). `Serie.soll` lässt gewollt weggelassene Folgen weg (`library.py:~404`, B4). Für ein Serien-Tobie ist die ganze Serie in der Auswahl, daher meistens richtig; bei Folgen-Zielen nicht. Im Design festhalten, dass `soll` zählt.
- „Tobie auf genau eine Folge“ ist die Art des Zeigers/Ziels `folge` (`pointer.weiter` bekommt `art`), die Sitzung kennt sie (`zuo.typ == "folge"`). Passt.
- Wird einer Serie später eine zweite Folge hinzugefügt, ändert sich die Bedeutung von „vor“ von selbst. Hinweis in `ci` 9 Punkt 12.
- Q9: Wer innerhalb 3 s nach einer unmerklichen Stückgrenze „zurück“ drückt, landet im vorigen Stück (5 min zurück). Für Kinder wahrscheinlich nicht gewollt: Besser „zurück“ mit unter 3 s **seit dem Stückanfang** nur dann ins vorige Stück, wenn der Knopf nicht innerhalb von 3 s nach dem automatischen Stückwechsel gedrückt wird, oder in beiden Lagen immer „Folge von vorn“ (Q9, Variante b). Das ist die Entscheidung für Tobias.

### BX17: Lückenlosigkeit: Hinweise für die Kodierung (niedrig)

**Befund:** `mpd.conf` setzt nichts zu `gapless`/`crossfade`, MPD-Vorgabe ist lückenlos ohne Überblendung (richtig, wie `fakten.md` 8). `audio_buffer_size 1024` (1 MiB) genügt, MPD liest das nächste Lied vor.
Was der Entwurf nicht festlegt:
- **Bit-Reservoir:** libmp3lame benutzt standardmäßig ein Reservoir. Das erste Bild eines mit `-c copy` geschnittenen Stücks verweist auf Daten des vorigen Stücks, der Decoder gibt dort Stille/Fehler aus (1 bis 2 Rahmen, 26 bis 52 ms). In einer Pause hört man es nicht, beim harten Schnitt schon. Vorschlag: `-reservoir 0` bei `libmp3lame` oder bei hartem Schnitt zusätzlich im Entwurf vermerken, und in Abnahme 9.4 gezielt einen harten Schnitt hören.
- **Format festlegen:** `-ar 44100 -ac 2` (oder die Rate des Originals, aber einheitlich), damit MPD in der Folge nie das Format wechselt. Beim Nur-Schneiden gilt das Format des Originals.
- **Xing/Info-Kopf je Stück:** Der Segment-Muxer schreibt je Datei einen mp3-Kopf. Mit Info-Rahmen rechnet `audiodauer.py` genau, ohne bei CBR aus der ersten Rahmen-Bitrate; beides geht. Nur bei `kbit: null` und wechselnder Bitrate ohne Xing-Kopf ist die Dauer `None` (`audiodauer.py:5`, `_bitrate_wechselt`); dann fehlt die Restregel und `folge_dauer_s` ist `None`, HA nimmt dann die Medieninfo (`mqtt:805`). Unkritisch, aber in 5.5 nennen.

### BX18: Größenangaben (niedrig)

- „etwa 60 MB je Kopie“ (1) passt nicht zum Beispiel 4501 s (75 min) bei 128 kbit/s: etwa 72 MB (301,7 s × 16 000 B/s = 4,83 MB, wie im Beispiel in 3.1). Bei 89 Dateien sind das eher 6 GB. Der Kontingentwert 30 GB (4.2) bleibt ausreichend.
- Beim 5-min-Stück bei 320 kbit/s (nur schneiden, F3 offen) sind es 12 MB, nicht 11 MB. Unwichtig.

---

## Geprüft und richtig

- **Datei hat Vorrang vor Ordner heute** (`box/src/tobibox/library.py:374-377`); die Umkehr für Kopien ist eine echte Änderung an dieser Stelle und in 5.2 richtig beschrieben.
- **`.`-Ordner werden von der Box-Bibliothek nicht als Folge gelesen** (`_UNSICHTBAR`, `library.py:~93`; `_ist_ordner_kandidat`). Der Sync nimmt sie bei `ganz` mit (`+ /<o>/***`), bei Folgen-Zielen nicht.
- **rsync-Filter (nach Reihenfolge, BX10):** `- /o/A.MP3`, `+ /o/.box/`, `+ /o/.box/A.MP3/***`, `- /o/.box/***`, `+ /o/***`, `- *` holt `serie.json`, `B.MP3` und `.box/A.MP3/*`, nicht `A.MP3`, nicht `.box/B.MP3/*` (Probe mit rsync 3.5.2). `***` schließt den Ordner selbst ein.
- **Alte Box bleibt lauffähig:** unbekannte Felder im Eintrag werden ignoriert; `.box` wird nicht gelesen.
- **Rückfall bei Track ≥ Anzahl** (Anfang) gilt wie in `ci:605-608` beschrieben; `RUECKSPRUNG_S` und `ZURUECK_NEU_S` sind je 3 s (`pointer.py:22-23`).
- **Heutige Tasten:** `weiter` bei letztem Track mit Ziel `folge` ergibt `None` (Hinweiston), mit Ziel `serie` die nächste Folge zyklisch (`pointer.py:232-250`). `zurueck`: unter 3 s und Track > 0 voriger Track, sonst derselbe von vorn (`pointer.py:253-258`). Das passt zu den Tabellenzeilen „wie heute“ in 6.
- **Ziel-Phase heute:** Datei-Folge ein Schritt, Ordner-Folge Start-Track plus zwei weitere einzeln (`ZIEL_TRACKS_EINZELN = 3`) und Rest (`sync.py:1350-1365`); Teilfolgen nur für Ordner-Folgen (`zerlege_folgen`, `sync.py:278-295`).
- **Stücknamen `001.mp3` …** sortieren natürlich und nach Bytes gleich (`library.audio_tracks`), die Grenze aus `w1:158-160` entfällt damit.
- **Gehört:** Stückwechsel (Trackwechsel) beenden keine Sitzung und setzen nur die Basislinie neu (`box/src/tobibox/gehoert.py`, Kopf); `folge_dauer_s` ist die Summe der Stücke und bei Teilfolgen `None`. HA nimmt dann die Medieninfo des Originals. Das ist unkritisch.
- **Status `folge.track`:** Im HA-Code (`homeassistant/custom_components/tobibox/*.py`) habe ich keine Stelle gefunden, die `track` aus dem Box-Status liest; der Prüfpunkt in 5.5 kann geschlossen werden (nur Suche über `get("track")`, `["track"]`).
- **MPD-Standard:** `replaygain "track"`, `replaygain_missing_preamp -6`, keine Einstellung zu `gapless` oder `crossfade` in `deploy/pi/mpd.conf`; der Entwurf zitiert das richtig.
- **Größe des ersten Stücks:** 301,7 s × 16 000 B/s = 4,8 MB; über 0,75 MiB/s etwa 6 s. Die Rechnung „etwa 7 s“ stimmt.
- **Dauer-Zwischenspeicher `var/dauern.json`:** schlüsselt je Pfad mit Größe und Zeit; neue Stücke sind einfach neue Einträge; die Kopfdaten-Dauer für CBR-mp3 ist ohne Xing aus der ersten Rahmen-Bitrate berechenbar (`audiodauer.py:5`).

## Verträge, die der Entwurf (7) vergisst

| Dokument | Fehlt |
|---|---|
| `core-interface.md` 3.8 / 3.6 | `Ziel.lesezeichen_position_s` (BX3); Regel „eine spielende Folge behält ihre Fassung“ (BX9) |
| `data-model.md` 1.6 / `var/teilfolgen.json` (`dm:326-335`) | Soll-Liste mit Pfaden `.box/<folge>/<nnn>.mp3`; Eintrag `kopien` in gespeicherter `var/auswahl.json` |
| `docs/designs/auswahl-je-box.md` 5.2 bis 5.5 | Löschart „ersetztes Original“ und „verwaiste Kopie“ (BX1, BX7), Platzrechnung (BX4), Löschgrenze (BX6), `weicht_ab` (BX7) |
| `mqtt-v1.md` 3.9 | `bytes` bleibt Anzeige; `auswahl_id` und Bündelung (BX11); Mindestversion der Box (BX15) |
| `docs/designs/box-software.md` D6 | `rsgain` und `.box` (BX13) |
| `docs/betrieb/` (Einspielen) | Reihenfolge: Box-Version vor `kopien` (BX15) |

## Fehlende Risiken (Ergänzung zu 10)

- MPD und `.box` (BX5)
- Original bleibt liegen (BX1)
- 25-%-Grenze beim Umstieg (BX6)
- Wechsel der Fassung mitten im Spielen (BX9)
- Lautheit je Stück durch `rsgain` (BX13)
- Zahl der rsync-Aufrufe in der Ziel-Phase (BX12)
- Änderungsschwemme durch `kopien` in `auswahl_id` (BX11)
