# Goldfisch-Review Rev. 2: Auswahl je Box

Datum: 01.12. · Gegenstand: `design_draft.md` Rev. 2 (Schwerpunkt: Thema `tobibox/auswahl`, Löschgrenze mit
Bestätigung, rsync-Filter und Aufräumen, Vorrang und Verdrängen, Widersprüche und Lücken).
Gelesen: Entwurf ganz, `box/src/tobibox/sync.py`, `app.py`, `library.py`, `pointer.py`, `docs/protocol/mqtt-v1.md`
(3.7, 5), `docs/data-model.md` (1.7, 3). Nicht gelesen: `review_*.md`, `resolve.md`. rsync-Verhalten wurde mit einem
kleinen Probebaum (rsync 3.5.2) nachgestellt.

## Kurzurteil

Der Aufbau trägt: HA ordnet, die Box rechnet und löscht nur mit Grenze, ungültige Nachrichten löschen nichts, die
Filterlogik ist im Kern richtig. **Erst klären, dann bauen:** (1) die Revision der Auswahl kann nach einem Verlust von
`auswahl.json` die Box dauerhaft und stumm einfrieren, (2) die Platzprüfung im Trockenlauf (heute `sync.py:397`) würde
den F5-Ablauf „erst löschen, dann holen“ abbrechen, bevor gelöscht wird, (3) die Platzrechnung setzt Löschbares voraus,
das der Aufräumschritt verweigern darf. Dazu mehrere Stellen, an denen die Box mehr löschen kann als gewollt
(gekürzte oder teilweise ungültige Auswahl). Die übrigen Befunde sind klein genug für eine Nachbesserung im Text.

## Befunde

### G2-1 · blockiert · 4.5, 4.6, 5.1, 5.5: Revisionszähler in `auswahl.json` kann die Box einfrieren

**Was passiert:** Die Box wendet auf die Auswahl die Regel aus `mqtt-v1.md` 5.2 an: gleiche `liste_id` und niedrigere
oder gleiche Revision wird nicht angenommen. Der Zähler liegt aber nur in der HA-Datei `auswahl.json`, die „nicht im
Export und nicht in früheren Ständen“ steht (4.6, O7). Wird HA neu aufgesetzt oder aus einer Sicherung geholt, die
`auswahl.json` nicht (oder älter) enthält, die `liste_id` aber gleich bleibt, zählt HA wieder bei 1 und die Box
ignoriert jede neue Auswahl. Dafür ist kein Ablehnungs-Ereignis vorgesehen (für `config` gibt es `liste_abgelehnt`).
Schlimmer: `ziel_fehlt` wird für Tobies, deren Ziel „noch nicht in der gültigen Auswahl steht“, nicht ausgelöst (5.5):
Ein neu zugeordnetes Tobie wird nie geholt, und nichts meldet es.
Außerdem offen: Was tut die Box, wenn die `liste_id` der Auswahl nicht der der Konfiguration entspricht (4.5 sagt nur
„setzt nicht um“)? Wartet sie, behält sie den alten Stand, was meldet sie? Nach „Liste neu ausrollen“ liegen beide Themen
kurz auseinander.

**Vorschlag:** Entweder Revision aus der Uhrzeit ableiten (monoton, überlebt den Verlust: z. B. Zeitstempel in Sekunden
plus Zähler) oder eine eigene `auswahl_epoche` (zufällig, bei Verlust neu), die wie die Listen-ID alles ersetzt. Der Box
ein Ereignis `auswahl_abgelehnt` (Grund `revision_zu_niedrig`, `liste_id_fremd`) geben und in den Status schreiben.
Festlegen: bei fremder `liste_id` bleibt der letzte Stand, Status zeigt „Auswahl wartet auf passende Konfiguration“.
`ziel_fehlt` darf nicht von der Auswahl unterdrückt werden, wenn diese älter ist als die Konfiguration (Revisions- oder
Zeitvergleich), sonst gilt: sync starten, Auswahl neu anfordern.

### G2-2 · blockiert · 5.2 (Platz), 5.3 Schritt 2 gegen `sync.py:394-398`: Trockenlauf bricht F5 ab

**Was passiert:** Heute endet der Trockenlauf mit `kein_platz`, wenn `frei < bytes_noetig + reserve` (`sync.py:397`).
Der Entwurf legt das Löschen aber **hinter** den Trockenlauf (5.3 Schritt 2: „erst nach … dem Trockenlauf“). Reicht der
Platz nur nach dem Löschen (genau der Fall F5), bricht der Trockenlauf mit der alten Prüfung ab und es wird nie gelöscht.
Setzt der Bauer die Prüfung stattdessen weg, bleibt „Weicht der Trockenlauf von der Rechnung ab, endet er mit
`kein_platz`“ ohne Toleranz: `Total transferred file size` von rsync und die Rechnung `max(0, soll − lokal)` der Box
unterscheiden sich praktisch immer (Teildateien, geänderte Zeitstempel, Beilagen), das wäre dann ein Dauerabbruch.

**Vorschlag:** Schreiben, dass die alte Platzprüfung im Auswahl-Modus entfällt und durch „frei + geplantes Löschen
≥ Trockenlauf-Bytes + reserve“ ersetzt wird. „Weicht ab“ als Zahl festlegen: nur abbrechen, wenn der Trockenlauf mehr
braucht als Rechnung plus Toleranz (etwa 2 % oder 200 MB), kleinere Abweichungen nur loggen. Nach dem Löschen `frei`
neu lesen und ein zweites Mal prüfen (siehe G2-3).

### G2-3 · wichtig · 5.2 Punkt 4, 5.3 Schritt 2 und 4: „Kapazität“ zählt Löschbares, das nicht gelöscht wird

**Was passiert:** Kapazität = `frei` + jeder lokale Ordner außer der spielenden Serie. Der Aufräumschritt lässt aber
auch Ordner stehen, die irgendein Eintrag der Warteschlange enthält (`playlistinfo`), und 5.2 Punkt 2 erklärt
`nicht_gefunden`-Ordner für „genommen“ (nichts löschen). Beide zählen in der Kapazität trotzdem als freimachbar.
Beispiel: Die Warteschlange (Kind hat vorher etwas anderes gehört) enthält einen 8-GB-Ordner mit niedrigem Vorrang, der
Plan nimmt dafür einen neuen Tobie-Eintrag, löscht den Ordner nicht, rsync läuft voll (`ENOSPC`, `rsync_fehler`), und
das wiederholt sich bei jedem Lauf, bis die Warteschlange wechselt. Dasselbe, wenn ein `nicht_gefunden`-Ordner
freigerechnet wird.

**Vorschlag:** Kapazität nur aus **wirklich löschbaren** Ordnern bilden: ohne spielende Serie, ohne alle Ordner der
Warteschlange, ohne `nicht_gefunden`-Ordner. Nach Schritt 2 `frei` neu lesen; reicht es nicht, den Lauf mit `kein_platz`
beenden **vor** dem Holen (nicht rsync voll laufen lassen). Schritt 2 muss denselben Schutz (`currentsong`,
`playlistinfo`) wie Schritt 4 benutzen; das steht dort nur für Schritt 4.

### G2-4 · wichtig · 5.1 (Prüfen), P7/P8, 5.2 Punkt 5: ungültige und teilweise ungültige Auswahl

**Was passiert:** (a) P8 sagt bei „kein gültiger Eintrag“: holt nichts, löscht nichts, meldet `auswahl_ungueltig`.
P7 sagt: Wer einmal eine Auswahl umgesetzt hat, „behält deren Stand“. Offen bleibt, ob eine kaputte retained Nachricht
den gespeicherten gültigen Stand in `var/auswahl.json` **ersetzt** und ob die Box mit dem alten Stand weiter synchronisiert
oder ganz still steht. (b) Einzelne ungültige Einträge werden „übersprungen und gemeldet“. Ihre lokalen Ordner sind dann
weder genommen noch `nicht_gefunden`, also **Abgewähltes**, und werden nach 5.2 Punkt 5a **immer** gelöscht
(bis zur 25-%-Grenze). Ein HA-Fehler, der etwa `ordner` mit führendem `_` oder Punkt erzeugt, löscht so gerade die
betroffenen Hörspiele auf der Box.

**Vorschlag:** (a) Festlegen: eine ungültige Nachricht überschreibt nie den gespeicherten Stand; die Box arbeitet mit dem
alten Stand weiter und meldet `auswahl_ungueltig` nur zusätzlich. (b) Übersprungene Einträge gelten für das Aufräumen als
`nicht_gefunden` (genommen), solange ihr Name zu einem lokalen Ordner passt; ab einer Anzahl (z. B. mehr als 1 % der
Einträge) die ganze Nachricht als ungültig behandeln.

### G2-5 · wichtig · 4.5 (`gekuerzt`), 5.2 Punkt 5: gekürzte Auswahl löscht Listenende wie Abgewähltes

**Was passiert:** Kürzt HA die Liste am Ende (256 KiB, `gekuerzt: true`), sind die entfallenen Einträge für die Box
einfach „nicht in der Auswahl“, also Abgewähltes, das immer gelöscht wird. Gerade die niedrigsten Vorränge (Neu, Alter)
sind meist die größten Ordner. Dasselbe, wenn HA einen Namen „wegen ungültigem UTF-8 weglässt und meldet“ (4.5): Der
lokale Ordner wird gelöscht. Wer sich 1 700 Einträge leistet, hat bei Umlaut-Namen die Grenze schneller als gedacht.

**Vorschlag:** Bei `gekuerzt: true` behandelt die Box lokale Ordner, die nicht in der Liste stehen, wie
**Weggelassenes** (nur zur Platzgewinnung löschen, 5.2 Punkt 5b), nicht wie Abgewähltes. Weggelassene Namen (UTF-8) als
Zahl `nicht_darstellbar` mitschicken oder die Ordner lassen. Test ergänzen: gekürzte Auswahl löscht nichts ohne
Platzbedarf.

### G2-6 · wichtig · 5.4: Bestätigung ist nicht an den Plan gebunden

**Was passiert:** Die Bestätigung nennt `revision`, `bytes`, `anzahl` des wartenden Plans, gilt aber danach „für diese
Revision, bis der Plan ausgeführt ist“. Der nächste Lauf rechnet den Plan neu (Lauf-`frei`, Warteschlange und
spielende Serie ändern sich, ein Eintrag der Quelle wechselt). Wird der Plan dabei größer, löscht die Box mehr als
bestätigt; es gibt keine Obergrenze. Umgekehrt: Weil `frei` schwankt, kann sich `bytes` des wartenden Plans zwischen
Anzeige und Klick leicht ändern, und der Klick scheitert mit `stand_veraltet` (nicht schlimm, aber verwirrend).
`anzahl` ist nicht definiert (Einträge oder Dateien; die HA-Anzeige sagt „Einträge“). Der Befehl kommt über `cmd` mit
`ttl_s`; ein Wert ist nicht festgelegt, eine alte Zustellung nach Wiederverbinden (dauerhafte Sitzung) kann einen später
gleich aussehenden Plan treffen. Außerdem hat das Warten keine Frist: Es blockiert auch das Holen eines **neu**
zugeordneten Tobies (O5), solange niemand bestätigt.

**Vorschlag:** Bestätigung speichert `bytes` als **Obergrenze** (+ kleine Toleranz) und die Liste der Ordnernamen; ein
Lauf, dessen Plan darüber hinausgeht, wartet erneut. `anzahl` als Anzahl der Ordner/Folgen festlegen. `ttl_s` für
`loeschen_bestaetigen` kurz (z. B. 120 s) und Befehl nur annehmen, wenn gerade ein `wartet` besteht. Optional: ein neu
zugeordnetes Tobie-Ziel, das **nichts** zu löschen braucht, darf trotz Warten geholt werden (nur Plan-Teil ohne Löschen).

### G2-7 · wichtig · 5.3 Schritt 4 und 5, `app.py:555`: Abbruch nach dem Löschen lädt die Bibliothek nicht neu

**Was passiert:** Die Bibliothek wird nur bei `SyncFertig` mit `neu` oder `geloescht` neu geladen. Bricht ein Lauf nach
dem Löschen ab (Netz weg beim anschließenden rsync, `akku_tiefstand`, `dienst_beendet`, `rsync_fehler`), gibt es nur
`SyncAbgebrochen`. Die Bibliothek und MPD kennen die gelöschten Serien weiter. Ein Tobie darauf löst `ziel_fehlt` aus,
spielt aber nichts; im Zweifel bis zum nächsten erfolgreichen Sync (Hotspot, Akku niedrig: Stunden). Auch in Schritt 4
selbst: zwischen Umbenennen und Löschen gibt es ein Fenster, in dem ein Tap auf genau dieses Tobie in einen
Fehler läuft.

**Vorschlag:** Nach **jedem** Lauf, der etwas gelöscht hat, auch im Abbruchpfad, Bibliothek und MPD neu einlesen
(`SyncAbgebrochen` mit Feld `geloescht` oder eigenes Ereignis). Im Text festhalten.

### G2-8 · wichtig · 5.2 Punkt 4, 5.6, 10 (F3), 11 (O1 bis O3), 4.4: Entscheidungen O1 bis O3 stehen nicht im Text

**Was passiert:** O1 (Überspringen innerhalb `immer`/`tobie`), O3 (Stichtag für „Neu“) sind entschieden, der Text führt sie
aber nur als „Frage O1“ (5.2, 10, 5.6) bzw. „Frage O3“ (4.4). 5.6 baut auf, dass HA „alles ab Position `genommen` ist
weggelassen“. Mit O1 stimmt das nicht mehr: Überspringt die Box ein großes Tobie-Ziel, steht ein weggelassener Eintrag
vor `genommen`; HA zeigt dann falsche Zahlen und den Filter „Weggelassen“ falsch (die Box schickt nur 20 Beispiele).
O3 (Stichtag): kein Feld, kein Ort im HA-Speicher, kein Test. Dazu: Was heißt „Tag der Freigabe“, und wie kommt er in
HA (Konfig, `auswahl.json`)? Ein Agent muss hier raten.

**Vorschlag:** O1 in 5.2 Punkt 4 und 5.6 einarbeiten: Die Box meldet **alle** weggelassenen Serien-IDs (ein kurzes Array,
ein paar Hundert Einträge reichen; der Status bleibt klein) oder ein Bit je Eintrag in der Auswahlreihenfolge, statt der
Positionsregel. O3: Stichtag als Feld `neu_ab` in `auswahl.json`, beim ersten Berechnen gesetzt, in 4.4 und Tests
(Uhr als Parameter) aufnehmen.

### G2-9 · wichtig · 5.3 Schritt 3, `sync.py:494-496`: Regelreihenfolge hängt von der Option-Reihenfolge ab

**Was passiert:** Der Entwurf verlangt die Reihenfolge (1) spielende Datei, (2) `AUSSCHLUESSE`, (3)
`NIE_AUF_DIE_BOX`, (4) Includes, (5) `--exclude=*`, schreibt die Includes aber in eine Datei für `--include-from`.
`befehl()` hängt heute `--exclude`-Argumente **nach** den `optionen` an. Kommt `--include-from` über `optionen`, stehen
die Includes **vor** den Ausschlüssen. rsync nimmt die erste passende Regel: Ich habe es nachgestellt, `+ /A/***` vor
`--exclude=cover*.jpg` holt `cover.jpg` (und genauso `._*`, `@*`). Steht dagegen alles in der Datei (mit `- `- und
`+ `-Zeilen, `- *` am Ende), stimmt es.

**Vorschlag:** In 5.3 festlegen: **alle** Regeln (1) bis (5) stehen in `var/auswahl.filter` in dieser Reihenfolge,
`befehl()` hängt im Auswahl-Modus keine eigenen `--exclude` mehr an. Zeile (1) ändert sich je Lauf (spielende Datei,
im Trockenlauf und im echten Lauf anders): Datei vor jedem rsync neu schreiben, nicht vor dem Trockenlauf einmal.
Der Quellen-Lauf `--list-only -r` (5.2 Punkt 1) muss **ohne** Auswahl-Regeln laufen (nur `AUSSCHLUESSE`), sonst sieht er
die Größen nicht eingeschlossener Ordner nicht. Das steht nirgends.

### G2-10 · klein · 5.4: Grenze und „fast leere Karte“

**Was passiert:** „Ein Lauf auf leerer oder fast leerer Karte löscht nichts und wartet nie“: „fast leer“ ist keine Zahl.
Bei einer kleinen Basis (z. B. 3 GB nach einer Panne) lässt 25 % wenig zu und der Plan wartet; bei einem Defekt der
Auswahl, der in kleinen Schritten pro Revision je 20 % streicht, gilt die Grenze nur je Lauf, nicht je Tag. Das
Zusammenspiel mit dem 20-%-Schutz der Dateien ist ebenfalls offen: Zählt der Nenner Dateien (rsync) oder Bytes (Auswahl)?

**Vorschlag:** Einen Wert nennen („Medien-Bytes < 1 GB: keine Grenze“). Optional zusätzlich: höchstens 25 % je 24 Stunden
(Zeit der Box mit `zeit_ok`, sonst das Zählen je Lauf). Beide Grenzen (Auswahl-Löschliste, rsync-`--delete`) im Text
getrennt benennen, mit je eigenem Nenner (5.3 Schritt 3 sagt es für die Dateien, 5.4 für die Bytes).

### G2-11 · klein · 5.2 Punkt 4: spielende Serie wird doppelt gezählt

**Was passiert:** Die spielende Serie fehlt in der Kapazität (nicht löschbar) und steht, falls in der Auswahl, auch mit
ihrem `soll` in der Summe. Sie wird also zweimal gerechnet, so lange jemand sie hört. Der letzte passende Eintrag fällt
dann „weggelassen“ heraus, `fehlt_mb` und die Warnung in HA flackern; liegt am Ende des Tages Bedarf an, kann sogar
etwas verdrängt werden.

**Vorschlag:** Die spielende Serie (und die Warteschlangen-Ordner) aus der Kapazität **und** aus der Summe nehmen,
stattdessen ihre lokale Größe von `frei` abziehen. Test: Plan mit und ohne spielende Serie gibt dieselbe Liste.

### G2-12 · klein · 5.2 Punkt 3, 5.3 Schritt 0: `.rsync-partial` ist flach

**Was passiert:** Das Ziel `--partial-dir` ist ein absoluter Pfad (`sync.py:16-21`, `:213`). Dann legt rsync Teildateien
nach dem **Dateinamen** in diesem einen Ordner ab. Zwei Serien mit der Folge `01.mp3` teilen sich einen Teildatei-Slot.
Schritt 0 soll Dateien entfernen, die „zu keiner Datei der genommenen Auswahl passen“, kennt aber nur den Namen. Folge:
Das Aufräumen kann nicht pfadgenau entscheiden, und Fortsetzen nach Abbruch kann zwischen gleichnamigen Dateien
verwechselt werden (der End-Abgleich fängt es ab, kostet aber die Wiederaufnahme).

**Vorschlag:** In 5.3 Schritt 0 festlegen: Abgleich nach Dateiname gegen die **Vereinigung** aller genommenen Dateinamen;
Teildateien, die nur zu abgewählten Namen passen, entfernen. Hinweis, dass gleiche Namen die Wiederaufnahme verlieren
dürfen. Das Alter über `mtime` nur bei `zeit_ok` prüfen (G2-13).

### G2-13 · klein · 5.3 Schritt 0, 5.4: Uhr

**Was passiert:** „Älter als 3 Tage“ rechnet mit der Wanduhr der Box. Ohne Uhr-Synchronisation (Pi ohne RTC, vor NTP)
steht die Zeit auf dem letzten gespeicherten Wert oder weit in der Zukunft; bei „Zukunft“ werden alle Teildateien als alt
gelöscht und große Ordner beginnen neu. Der Befehl `loeschen_bestaetigen` hängt an `zeit_ok` (`mqtt-v1.md` 3.7): bei
unsicherer Uhr wird er abgelehnt (`zeit_unsicher`), das Warten bleibt stehen. Ohne Meldung in der HA-Oberfläche ist das
unklar. Auf der HA-Seite wirkt eine falsche HA-Uhr auf „neu“ (läuft alles ab, schrumpft die Auswahl stark), das fängt die
25-%-Grenze auf.

**Vorschlag:** Alter der Teildateien nur bei `zeit_ok`, sonst nichts löschen. HA zeigt bei `wartet` zusätzlich „Uhr der Box
unsicher“, wenn `zeit_ok` fehlt. In 8 einen Test mit falscher Box-Uhr aufnehmen.

### G2-14 · klein · 5.2 Punkt 1, 5.3 Schritt 3, 5.5: Lücken beim Bauen

Ein Agent müsste raten:
- **Größenformat** von `--list-only -r` (Tausendertrennzeichen, Ordner-Zeilen, Namen mit Leerzeichen und Escapes); heute
  prüft `sync.py:372` nur auf `-` am Zeilenanfang. Vorgabe: Parser und Tests mit dem Probebaum aus dem Box-Review, Unterordner
  eines Folgen-Ordners mitzählen.
- **Wartet und `ziel_fehlt`/`auswahl_neu`:** Was setzt die Sperre (5.5) im Zustand `wartet` zurück, und was zeigt der
  Status? Im Wartezustand sind `genommen`/`weggelassen` unbekannt, die Sperre „bewusst weggelassen“ greift ins Leere.
- **`Sync.start`-Grund** `loeschen_bestaetigt` darf die Regel `sync_erlaubt` nicht umgehen (Akku, Netz); steht nur indirekt da.
- **Konkurrenz:** Ein neuer `auswahl_neu` während eines laufenden Syncs: abbrechen oder nach Ende neu rechnen? Und
  Löschen/Aufräumen und gleichzeitiges Abspielen eines Tobies, dessen Ordner gerade umbenannt wird (Fenster zwischen Prüfung
  und Umbenennen).
- **Lesezeichen:** 5.7 sagt „bleiben erhalten“, `lesezeichen_tage` (`pointer.py:209`, Vorgabe 14) lässt sie nach 14 Tagen
  Abwesenheit trotzdem auslaufen. Das ist richtig, sollte aber als bekannte Folge von S7 in die Anleitung (Eltern: nach
  zwei Wochen abgewählt = Lesezeichen weg).

## Geprüft, in Ordnung

- HA berechnet, Box setzt um; Box rechnet mit echten Größen aus `--list-only`, die HA-`bytes` dienen nur der Anzeige (P3).
- Eigenes Thema statt `config.json`: Konfig-Revision, Stände, Export und `MAX_KONFIG` bleiben unberührt (R1, P2).
- Ungültige oder fehlende Nachricht wird nie zu „alles löschen“; ohne je gesehene Auswahl bleibt es beim Spiegeln mit
  bestehender Platzprüfung (P7, Wirkung vor allem durch `kein_platz` bei zu großer Bibliothek).
- Reihenfolge der Themen: Eine Auswahl, die einer neuen Konfiguration vorauseilt oder hinterherhinkt, bleibt
  ungefährlich (Löschen nur aus der Auswahl, Tobie-Ziele fehlender Einträge lösen nichts aus).
- Include/Exclude-Logik mit `--exclude=*` am Ende und ohne `--delete-excluded`: Nicht ausgewählte Ordner und Geschwister-Folgen
  eines Folgen-Ziels bleiben vor `--delete` geschützt, Abgewähltes wird vom eigenen Aufräumen erledigt (Probe bestanden,
  wenn alle Regeln in einer Datei stehen, siehe G2-9).
- `_maskiere` für `*`, `?`, `[`, `\` und Verankerung mit `/ordner/` passen zu rsync; Steuerzeichen in `ordner` werden abgelehnt.
- Aufräumen: Umbenennen in `.loeschen-<n>` (Dot-Ordner, unsichtbar für MPD und Bibliothek), Wiederaufsetzen am Anfang des
  nächsten Syncs, `currentsong` und `playlistinfo` direkt vor jedem Ordner, nie ohne Netz abbrechen.
- Lesezeichen und „Gehört“ bleiben beim Löschen unberührt (IDs und Folgennamen, `data-model.md` 3, Eintrag „bleibt stehen“).
- Kein Pendeln im Normalfall: Verdrängen nur bei Bedarf (5.2 Punkt 5b), Kapazität unabhängig davon, was schon lokal liegt;
  `neu` läuft nach 30 Tagen aus und steht am Listenende; Revision nur bei echter Änderung mit 1-%-Regel; Sperre je
  Auswahl-Revision gegen Dauerläufe. (Ausnahme: G2-11, das flackernde Weglassen bei laufender Wiedergabe.)
- Zeitquellen im Entwurf: HA rechnet „neu“ mit der HA-Uhr (Parameter für Tests), die Box vergleicht keine Zeiten außer
  bei Teildateien (G2-13).
