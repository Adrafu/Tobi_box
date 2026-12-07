# Schneller Start bei langen Einzeldateien: Entwurf

Stand 07.12. · **Rev. 2** · Projektleitung · Grundlage: `concepts_brief.md` (Vorgaben 1 bis 12), `fakten.md` (Verweise `Pfad:Zeile`),
`resolve.md` (Entscheidungen R1 bis R5 von Tobias, P1 bis P19 der Projektleitung).
Kurzformen wie in `fakten.md`: `dm` = `docs/data-model.md`, `ci` = `docs/protocol/core-interface.md`, `mqtt` = `docs/protocol/mqtt-v1.md`,
`ws` = `docs/protocol/ha-websocket-v1.md`, `bs` = `docs/designs/box-software.md`, `w1` = `docs/designs/spielen-waehrend-sync.md`,
`aw` = `docs/designs/auswahl-je-box.md`.

**Rev. 2 gegenüber Rev. 1:** alle Befunde der Goldfisch-Reviews (`review_goldfisch_box.md` BX1 bis BX18, `review_goldfisch_ha.md` HA1 bis HA15) nach
`resolve.md` eingearbeitet. Neu vor allem: Löschen des Originals auf der Box (5.4), Position im Ziel (5.6), Platzplan (5.3), HA bewegt Kopien nie mit (4.4),
Lautheit (4.3), erstes Stück 2 min (4.2), Kapitel-Weg (6), „zurück“ (6), Einführung in Reihenfolge (11).

## 1. Ziel und Grenzen

**Ziel:** Liegt ein Tobie auf, dessen Hörspiel eine lange Einzeldatei ist und noch nicht auf der Box liegt, beginnt das Hörspiel **unter 30 s**
nach dem Auflegen, auch über den Handy-Hotspot (Relais, etwa 0,75 MiB/s, Ping etwa 1,3 s; Brief). Zuhause **unter 10 s**.

**Weg:** HA legt für jede lange Einzeldatei eine **Box-Kopie** an: neu kodiert (128 kbit/s) und in **Stücke** geteilt (an Kapiteln, sonst an Pausen; das
erste Stück etwa 2 min, die weiteren etwa 5 min). Die Box holt und spielt die Stücke statt des Originals. Weil die Box eine Folge aus mehreren Tracks schon
heute nach dem ersten Track spielt (W1, `fakten.md` 9), startet sie nach dem ersten Stück (etwa 2 MB).

**Nicht Ziel:**
- Kein Eingriff am Router (Brief 3).
- HA selbst (Bibliothek, Reinhören, Hörstellen, Kapitelanzeige, „Gehört“) arbeitet weiter mit dem **Original**.
- Ordner-Folgen und kurze Einzeldateien bleiben, wie sie sind.
- **Andere Formate als mp3** bekommen keine Kopie (heute gibt es auf der Box nur mp3, Brief). FLAC, m4a usw. sind eine bewusste Grenze für später (HA15).
- Kein Spielen einer halb geladenen Datei.

**Größenordnung:** 89 Folgen (Brief F1), davon 31 die einzige Folge ihrer Serie (F2). Bei 128 kbit/s etwa 1 MB je Minute: eine 75-min-Folge etwa 72 MB,
alle zusammen etwa 6 GB zusätzlich auf dem NAS (BX18). Auf den Boxen wird es **weniger**: Die Kopie ersetzt ein Original mit oft 320 kbit/s (5.4).

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| **lange Einzeldatei** | eine Folge aus genau einer mp3-Datei mit mindestens `BOXKOPIE_AB_BYTES` (20 MB) |
| **Box-Kopie** | der Ordner `.box/<folge>/` mit den Stücken und der Beschreibung `stuecke.json` |
| **Stück** | eine mp3-Datei der Box-Kopie; für die Box ein Track der Folge |
| **Kopie-Art** (`kopie_art`) | `kapitel` (an Kapiteln der Datei geschnitten) oder `abschnitte` (an Pausen). Eigener Name, weil `art` in `pointer.py` schon die Zeigerart `serie`/`folge` ist (BX16) |
| **vollständig** (auf der Box) | `stuecke.json` gültig und alle Stücke daraus mit der Größe aus `stuecke.json` lokal vorhanden |

## 3. Wo die Box-Kopie liegt (NAS)

**E1 (PL):** Die Box-Kopie liegt **im Serien-Ordner unter `medien/`**, in einem versteckten Ordner `.box/`:

```
medien/<serie-ordner>/
  serie.json
  Madagascar.MP3                  ← Original (HA, Reinhören)
  .box/
    Madagascar.MP3/               ← Box-Kopie, Ordnername = Name der Folge
      stuecke.json
      001.mp3
      002.mp3
```

- Die Box erreicht nur `…/tobibox/medien/` (`fakten.md` 9); `hoerkopien/` bleibt für die Boxen gesperrt.
- HA liest Ordner mit `.` am Anfang an keiner Stelle als Folge, zählt und misst sie nicht (geprüft: `liste_auf_platte`, `ordner_groesse`, `zaehle_audio`,
  `ist_audio`, `tracks_in_ordner`, `_audio_uebrig`, `_liste_ordner`, `audio.suche_datei`; `review_goldfisch_ha.md`, „Geprüft und richtig“).
- **MPD liest Ordner mit `.` ein** (am Pi geprüft 07.12., `resolve.md` P1). Die Box-Bibliothek liest `.box/` ab jetzt selbst (5.2).
- Der Ordnername ist **genau der Name der Folge** (Dateiname mit Endung). Damit bleibt die Folge für Zeiger, Zuordnungen, Auswahl und „Gehört“ dieselbe.
- `.box` ist ein **reservierter Name** im Serien-Ordner (`dm` 5). HA schreibt in `medien/` bisher nur `serie.json` und Cover; `.box/` ist der zweite Schreibbereich (`dm` 1.6 und 10).

### 3.1 `stuecke.json`

HA schreibt sie als **letzte** Datei der Kopie (4.2). Ohne gültige `stuecke.json` gilt die Kopie als nicht vorhanden.

```json
{
  "v": 1,
  "kopie_art": "abschnitte",
  "quelle": { "bytes": 179306496, "mtime_ns": 1733400000000000000, "dauer_s": 4501.3 },
  "kbit": 128,
  "stuecke": [
    { "datei": "001.mp3", "start_s": 0.0,   "dauer_s": 118.4, "bytes": 1894400, "titel": null },
    { "datei": "002.mp3", "start_s": 118.4, "dauer_s": 301.7, "bytes": 4827392, "titel": null }
  ]
}
```

| Feld | Bedeutung |
|---|---|
| `kopie_art` | `kapitel` oder `abschnitte` (Knöpfe, 6) |
| `quelle` | Größe, Änderungszeit (ns) und Dauer des Originals, aus dem die Kopie gebaut ist |
| `kbit` | Bitrate der Stücke; `null`, wenn nur geschnitten und nicht neu kodiert wurde |
| `stuecke` | in Spielreihenfolge. `start_s` = Summe der **gemessenen** Dauern der Stücke davor (nicht die geplante Schnittstelle, BX14.8, HA8.5); `dauer_s` gemessen mit `ffprobe`; `bytes` echte Größe; `titel` bei Kapiteln der Kapiteltitel, sonst `null` |

Namen der Stücke `001.mp3`, `002.mp3` … (drei Stellen, ab 1000 Stücken vier), damit natürliche Sortierung und rsync dieselbe Reihenfolge haben.

**Platte gilt (HA14):** `stuecke.json` ist die Wahrheit. Der Store in HA (4.5) ist ein Zwischenspeicher; eine gültige `stuecke.json` mit passender `quelle` wird beim Start
und im Bestandslauf übernommen („wiedergefunden“), nicht neu gebaut.

## 4. Wie HA die Kopie baut

### 4.1 Wann

**E2 (PL):** Eine eigene Schlange `boxkopie`, **ohne** gemeinsame Sperre mit den Hörkopien: Hörkopie und Box-Kopie dürfen zugleich laufen, je eine Datei,
beide `nice 10` und mit Speichergrenze (`ha/hoerkopie.py:219-227`) (`resolve.md` P14).

Auslöser, in dieser Reihenfolge des Vorrangs:
1. **Gebraucht:** Eine Folge steht in einem Eintrag mit `grund` `tobie` (neue Zuordnung oder Folge neu in einem `tobie`-Eintrag): **vorn** in die Schlange (HA10).
2. **Neu einsortiert:** nach dem Einsortieren einer langen Einzeldatei (Einhängestelle neben `ha/eingang.py:1329`).
3. **Bestand:** ein Hintergrundlauf über alle langen Einzeldateien ohne gültige Kopie, gestartet mit Verzögerung nach dem Start der Integration. Reihenfolge:
   Folgen in Auswahl-Einträgen (`tobie` vor den anderen), dann der Rest. Er **pausiert**, solange der Eingang sortiert oder `medien/pruefen` läuft (HA9.6).
4. **Veraltet:** `quelle` passt nicht mehr zum Original (4.4).

**Voraussetzungen vor jedem Bau:** ffmpeg kann es (E7, 9), alle eingerichteten Boxen melden eine Version, die Kopien kann (11, BX15), freier Platz auf dem NAS
für die Kopie plus Reserve (`dateien.freier_platz`), Kontingent `.box` nicht überschritten (Summe `boxkopie.bytes` im Store, HA9.2), Original hat
**ReplayGain-Tags** (4.3).

### 4.2 Schritte

Gebaut wird **im HA-Temp-Verzeichnis**, nicht auf dem NAS (HA1); erst die fertige Kopie geht auf das NAS.

1. **Prüfen:** Einzeldatei, mp3, mindestens `BOXKOPIE_AB_BYTES`, Dauer bekannt (Medieninfo), Original hat ReplayGain-Tags (sonst 4.3).
2. **Schnittstellen finden:**
   - **Kapitel** (Medieninfo `kapitel`, mindestens zwei): an den Kapitelanfängen schneiden, `kopie_art = kapitel`. Ein Kapitel unter 20 s wird mit dem folgenden
     zusammengelegt. Ein Kapitel über 10 min bekommt zusätzlich Schnitte an Pausen (wie unten), die Teile zählen für die Knöpfe als **ein** Kapitel (6).
   - **Sonst Pausen** (`kopie_art = abschnitte`): ein `silencedetect`-Lauf (`-v info -af silencedetect=noise=-35dB:d=0.4 -f null -`, eigene Auswertung von stderr,
     HA8.7). Marken bei **2 min**, dann alle **5 min** (7, 12, 17 … min) (R3). Je Marke die Mitte der Pause, die **am nächsten** liegt, im Fenster ±60 s
     (bei der 2-min-Marke ±30 s); sonst im Fenster ±120 s die längste Pause; sonst **harter Schnitt** an der Marke. Ein letztes Stück unter 60 s wird an das vorige gehängt.
3. **Kodieren und schneiden in einem Lauf** (**E3**, HA8.2): ein ffmpeg-Aufruf liest das Original und schreibt mit dem Muxer `segment` und `segment_times` direkt die Stücke.
   - `-map 0:a:0 -vn -map_metadata -1` (kein Bild, keine Tags, HA8.1).
   - `-c:a libmp3lame -b:a 128k -reservoir 0` (kein Bit-Reservoir: jeder Rahmen steht für sich, auch ein harter Schnitt klingt sauber, BX17, HA8.4).
   - **Kanäle und Abtastrate des Originals** behalten; ein Mono-Original bekommt 64 kbit/s (HA8.6).
   - Kopfdaten je Stück so, dass kein Decoder an der Grenze Vor- oder Nachlauf abschneidet (Option `write_xing` im Segment-Format prüfen, HA8.3); Prüfung in der Abnahme 9.
   - Hat das Original schon höchstens 160 kbit/s, oder fehlt `libmp3lame`: **nur schneiden** (`-c copy`, ebenfalls ohne Bild und Tags), `kbit: null`.
4. **Messen:** jedes Stück mit `ffprobe` (Dauer); `start_s` als Summe der echten Dauern. **Plausibilität** (HA9.4): Summe der Dauern weicht höchstens 2 s von
   `quelle.dauer_s` ab; Größe je Stück passt zur Bitrate (±20 %). Sonst Fehler `unplausibel`.
5. **Lautheit:** In jedes Stück die ReplayGain-Tags des Originals (`REPLAYGAIN_TRACK_GAIN`, `REPLAYGAIN_TRACK_PEAK`) **ausdrücklich** schreiben (aus dem `ffprobe` des Originals) (HA1).
   Alle Stücke haben damit denselben Gain; `rsgain -S` überspringt sie, falls es sie je liest.
6. **Ablegen unter der Serien-Sperre** (HA4), im Executor:
   - prüfen: Serien-Ordner und Original noch da, `quelle` unverändert; sonst verwerfen.
   - `.box/` anlegen **ohne** `parents=True`.
   - Stücke nach `.box/<folge>@<kennung>/` kopieren (neuer Name, kein Fenster ohne Kopie, HA6.4), `stuecke.json` als letzte Datei,
     dann umbenennen nach `.box/<folge>/`. Lag dort schon eine Kopie, ist die Folge vorher aus `kopien` genommen worden (4.4); die alte wird erst danach gelöscht.
   - Store setzen (4.5), Auswahl anfordern (5.1).
7. **Grenzen** (HA9.1): je Prozess eine eigene Zeitgrenze (Pausensuche, Kodieren, Messen), aus der Dauer der Folge und dem gemessenen Tempo (9); Dauerdeckel 48 h gilt.
   NAS weg: Schlange pausiert, kein Fehler (Muster `ha/hoerkopie.py:300-318`). Kein Platz: Fehler `kein_speicher`.

### 4.3 Lautheit und `rsgain`

Die Lautheit schreibt `rsgain` auf dem NAS alle 15 min in neue Dateien (`bs` D6). Damit Kopie und Original gleich laut sind (HA1, BX13):
- Eine Kopie wird erst gebaut, wenn das Original `REPLAYGAIN_TRACK_GAIN` trägt. Sonst Zustand `wartet_auf_lautheit`, neuer Versuch nach 20 min.
- Nach 24 h ohne Tags wird ohne gebaut; die Anzeige (8) sagt es.
- Schreibt `rsgain` später ins Original, ändert sich `quelle`: Die Kopie wird neu gebaut (4.4). Das passiert höchstens einmal, weil `rsgain -S` getaggte Dateien überspringt.
- Ob `rsgain` versteckte Ordner liest, ist offen; es schadet nicht, weil die Stücke schon Tags tragen (5). Prüfpunkt in der Abnahme.

### 4.4 Folgen von Änderungen in HA

**E8 (PL, HA3):** Eine Kopie wird **nie mitbewegt.** Sie ist abgeleitet und billig neu zu bauen.

| Aktion in HA | Kopie |
|---|---|
| Original ersetzt oder geändert (`quelle` passt nicht; geprüft in `medien/pruefen` über `pruefung_signatur` und beim Start, HA7) | **zuerst** aus `kopien` nehmen (neue Auswahl), dann `.box/<folge>/` löschen, dann neu bauen |
| Folge löschen (Papierkorb), Folge verschieben, Serien zusammenführen, „Anders einsortieren“ | `.box/<folge>/` sofort löschen, Store-Eintrag `boxkopie` entfernen (`uebertrage_folge` nimmt ihn nicht mit) |
| Zusammenführen | die Quell-Serie wird vor dem Papierkorb von `.box/` bereinigt |
| Wiederherstellen aus dem Papierkorb | nur das Original kommt zurück; danach Bau anstoßen (neben `self.hub.dauer.anstossen`, `ha/media.py:1835`) |
| Serie ganz in den Papierkorb, Serie wiederherstellen (auch unter anderem Ordnernamen) | `.box/` geht mit dem Serien-Ordner; die Kopien bleiben gültig, weil sie nur vom Namen der Folge abhängen |
| Waise (Kopie ohne Folge), `@…`-Reste | Aufräumen beim Start und nach dem Bestandslauf, nur nach gelungener Freigabeprüfung (`geprueft_am`), nie bei fehlendem NAS (HA4) |

`_index_neu` (`ha/eingang.py:638-657`) lässt Punkt-Ordner aus (HA12).

### 4.5 Zustand

Store `tobibox.medieninfo` je Folge: `boxkopie: {"zustand": "fertig"|"fehler"|"wartet_auf_lautheit", "quelle": {…}, "kopie_art", "stuecke", "bytes", "zeit", "grund"?}`.
`wartet` (in der Schlange) nur im Arbeitsspeicher. Nach einem Fehler: neuer Versuch nach 6 h und beim nächsten Start; Befehl 45 (`hoerkopie/neu_erzeugen`) bekommt
eine Variante für Box-Kopien (HA9.5).

## 5. Was die Box tut

### 5.1 Auswahl

**E4 (PL):** HA sagt der Box in der **Auswahl**, welche Folgen eine fertige Box-Kopie haben. Neues optionales Feld je Eintrag, auch bei ganzen Serien (HA6.7):

```json
{ "serie": "7b3f2a6e8c14", "ordner": "Madagascar", "grund": "tobie", "bytes": 61000000, "kopien": ["Madagascar.MP3"] }
```

- `kopien`: Namen der Folgen dieses Eintrags mit fertiger, zum Original passender Kopie (Store). Fehlt das Feld, gibt es keine. Prüfregel wie `folgen`
  (Dateinamen, keine Muster); bei einem Folgen-Ziel ist `kopien` eine Teilmenge von `folgen`, sonst ist der Eintrag ungültig (HA6.5, HA11).
- `bytes` rechnet für diese Folgen mit den Stücken plus 4096 je Stück plus `stuecke.json` (HA6.6).
- `auswahl_id` rechnet `kopien` mit ein, **nur wenn vorhanden** (alte Hashes bleiben gleich); `_eintrag_ok` prüft das Feld (HA6.5).
- **Bündeln (P9):** Änderungen an `kopien` aus dem Bestandslauf führen höchstens alle 15 min zu einer neuen Revision. Wird eine Folge gerade von einem Tobie gebraucht
  (Auslöser 1 in 4.1), sofort.

### 5.2 Filter

Eine gemeinsame Hilfe (`kopie_regeln(ordner, kopien)`) liefert die Zeilen für `baue_filter` **und** für die Ziel-Phase (BX2). Reihenfolge je Serien-Ordner (BX10,
mit rsync geprüft im Review):

```
- /<ordner>/<folge>            ← je Folge in kopien: Original nicht holen
+ /<ordner>/.box/
+ /<ordner>/.box/<folge>/***   ← je Folge in kopien
- /<ordner>/.box/***           ← immer: fremde, halbe und @-Kopien nie holen
+ /<ordner>/***                ← bzw. serie.json und die Folgen des Eintrags (wie heute)
```

Diese Zeilen stehen **nach** den festen Ausschlüssen und **vor** den Includes der Serie. Haben mehrere Einträge denselben `ordner`, ist `kopien` die Vereinigung (`fasse_zusammen`).
Ausschlüsse schützen auf der Box vor `--delete`; gelöscht wird über den Plan (5.4).

### 5.3 Bibliothek und Platzplan

**E5 (PL, BX8, HA7):** Die Folge `<folge>` ist für die Box eine **Folge aus den Stücken** von `.box/<folge>/`, wenn
- sie in der gespeicherten Auswahl unter `kopien` steht, **und**
- die Kopie **vollständig** ist **oder** das Original lokal fehlt (dann ist sie eine Teilfolge wie heute, Soll-Liste aus `stuecke.json`).

Sonst gilt das Original. Liegt das Original vollständig auf der Box und kommt die Kopie erst nach und nach, spielt die Box bis zur Vollständigkeit weiter das Original.
Die Bibliothek merkt sich je Folge `kopie_art` und `start_s` der Stücke.

**Wechsel während des Spielens (BX9):** Die Folge, die gerade spielt, behält ihre Fassung bis zum nächsten `Abspielen` (neue Sitzung, Folgenwechsel, Sprung).

**Platzplan (BX4):** `Eintrag` kennt `kopien`. `_schluessel_eintrag` rechnet je Folge mit Kopie **nur die Stücke** (`.box/<folge>/…`), nie das Original, nie fremde
Kopien. `weicht_ab` zählt eine Folge mit vollständiger Kopie als vorhanden (BX7). Spitzenbedarf beim Umstieg: Die Kopie (etwa 40 % des Originals) muss zusätzlich passen;
passt sie nicht, bleibt das Original und die Folge wartet auf Platz wie heute.

### 5.4 Löschen auf der Box

Zwei neue Löscharten im Plan (`aw` 5.2 bis 5.5):
- **„ersetztes Original“ (BX1):** das Original einer Folge in `kopien`, sobald die Kopie lokal **vollständig** ist und das Original nicht spielt und nicht in der Warteschlange steht
  (bestehender MPD-Schutz in `_loesche_einheit`). Gelöscht wird wie heute über `.loeschen-<n>`.
  **Zählt nicht in die Löschgrenzen** (25 % je Lauf und 24 h, 20 % der Dateien), weil der Inhalt erhalten bleibt (R1).
- **„Kopie ohne Eintrag“ (BX7):** `.box/<folge>/` einer Folge, die nicht (mehr) in `kopien` steht, wenn das Original lokal vollständig ist oder die Folge abgewählt ist.
  Zählt in die Grenzen wie heute.

### 5.5 Ziel-Phase (W1)

Die Ziel-Phase (`box/sync.py:1263-1385`) behandelt eine Folge in `kopien` wie eine Ordner-Folge mit dem Pfad `.box/<folge>` (BX2):
- `zerlege_folgen` kennt Pfade `.box/<folge>/<stück>`; das Original kommt in **keinem** Schritt vor, auch nicht im Schritt „rest“.
- **Neue Folge, Start bei Stück 1 (P10, BX12):** **ein einziger** rsync-Aufruf holt `serie.json`, `.box/<folge>/stuecke.json` und `.box/<folge>/001.mp3`, ohne vorheriges Z0.
  Die Soll-Liste der Teilfolge kommt aus `stuecke.json`. Danach Stück 2 und 3 einzeln, dann der Rest.
- **Lesezeichen in einem späteren Stück:** Z0/Z1 wie heute plus `stuecke.json`, dann Start-Stück nach 5.6.
- Steht die Folge in `kopien`, aber auf dem NAS fehlt `stuecke.json` (HA baut gerade neu): Rückfall auf das Original (BX8.3).

**Zeitbudget über das Relais (Schätzung, gemessen in F4 und der Abnahme):** ein rsync-Aufruf mit Anmeldung und Liste etwa 5 bis 8 s (BX12), erstes Stück 2 MB etwa 3 s,
Abfrage 2 s, Teilladen und MPD-Update etwa 1 s: **etwa 11 bis 14 s** für eine neue Folge. Zuhause etwa 2 s.

### 5.6 Zeiger und Übertrag

Der Zeiger bleibt (Folge, Track, Position im Track) (`dm:573-585`). Bei einer Folge aus Stücken ist Track = Stück.

**Übertrag (E6, P4, BX14):** Zeigt ein Zeiger auf **Track 0** mit einer Position **ab `start_s` von Stück 2**, gehört er zum Original und wird umgerechnet:
1. **Wer:** der Kern (Sitzung) beim Abspielen und beim Bilden des `Ziel`, nicht die Bibliothek. Gespeichert wird der umgerechnete Zeiger nur bei der nächsten
   regulären Speicherung; `zaehler` und `benutzt_am` ändern sich durch den Übertrag nicht.
2. **Reihenfolge:** erst der Rücksprung von 3 s auf die Position im Original, dann Übertrag (Stück = das letzte mit `start_s` ≤ Position, Position − `start_s`), dann die Restregel.
3. **Ziel:** `Ziel` bekommt `lesezeichen_position_s` (`ci` 3.8, BX3). Die Ziel-Phase rechnet nach `stuecke.json` das Start-Stück aus und holt es zuerst.
   Ist das Lesezeichen abgelaufen (Entscheidung N), ist `lesezeichen_track = 0` und die Position wird nicht benutzt: Start bei Stück 1.
4. **Fehlt das Stück noch** (Teilfolge), wartet die Sitzung wie heute (S4).
5. **Rückweg:** Liegt `stuecke.json` lokal noch vor, wenn die Box wieder das Original nimmt (Kopie ungültig), rechnet sie zurück: Position = `start_s[k]` + Position im Stück.
   Sonst gilt die bestehende Regel (`ci:605-608`, Anfang) als bekannte Grenze.
6. **Tests:** Position bei `start_s[k]` − 0,1 s, = `start_s[k]`, + 0,1 s, hinter dem Gesamtende; Lesezeichen abgelaufen; Serien- und Folgen-Zeiger; Rücksprung über eine Stückgrenze.

### 5.7 Was HA von der Box sieht

- Status `folge.track` (`mqtt:188`) ist bei einer Folge aus Stücken die Nummer des Stücks. HA zeigt den Track bei Einzeldateien nicht an.
- `gespielt`: `folge_dauer_s` ist die Summe der Stücke (bei `kbit: null` und wechselnder Bitrate ohne Xing-Kopf `None`, BX17); HA nimmt lieber die Medieninfo des Originals (`mqtt:805`).
- Hörstellen in HA bleiben getrennt (`fakten.md` 5).

## 6. Knöpfe

**Lage „Abschnitte sichtbar“:** Die Serie hat **nur eine Folge** (`Serie.soll` bzw. `folgen`, wie `pointer.folgen_von`, BX16) **oder** der Tobie zeigt auf **genau eine Folge** (Zeigerart `folge`).

| Kopie-Art | Lage | „vor“ | „zurück“ |
|---|---|---|---|
| `kapitel` | immer | nächstes Kapitel (Brief 5, R4); im letzten Kapitel wie heute beim letzten Track | wie heute bei Tracks, je Kapitel |
| `abschnitte` | sichtbar | nächster Abschnitt; im letzten Abschnitt wie heute beim letzten Track (Serie: nächste Folge, bei einer Folge von vorn; Folge: Hinweiston) | unter 3 s im Abschnitt: voriger Abschnitt, **außer** in den ersten 3 s nach einem **automatischen** Wechsel (dann dieser Abschnitt von vorn); sonst dieser Abschnitt von vorn (R2) |
| `abschnitte` | sonst | nächste Folge (Abschnitte unsichtbar) | ganze Folge von vorn (wie heute bei einer Einzeldatei) |

„Kapitel“ bei `kopie_art = kapitel`: Ist ein Kapitel an Pausen weiter geteilt (4.2, über 10 min), springen die Knöpfe über alle Teile dieses Kapitels; dafür trägt jedes
Stück in `stuecke.json` den `titel` seines Kapitels, und aufeinanderfolgende Stücke mit gleichem `titel` und Kapitelnummer gelten als ein Kapitel (Feld `kapitel`: Nummer, nur bei `kapitel`).

Kommt zu einer Serie mit einer Folge eine zweite dazu, ändert sich die Lage von selbst (Hinweis in `ci` 9 Punkt 12). Code: `box/pointer.py` (`weiter`, `zurueck`) bekommt `kopie_art`,
Lage und „automatischer Wechsel vor weniger als 3 s“ als Eingabe.

## 7. Verträge, die sich ändern

| Dokument | Änderung |
|---|---|
| `docs/data-model.md` | 5: reservierter Name `.box`, Folge aus Stücken (5.3); neue Datei `stuecke.json` (3.1); 5a: Feld `boxkopie` in `tobibox.medieninfo`, Verhalten von `uebertrage_folge`, `loesche_folge`, `bereinige`; 3 `resume.json`: Übertrag (5.6); 1.6 und 10: `.box/` als Schreibbereich von HA in `medien/`; 11: Satz „die Box bekommt immer das Original“ ändern |
| `docs/protocol/mqtt-v1.md` | 3.9 Auswahl: Feld `kopien` (Prüfregel, Teilmenge), `bytes`, `auswahl_id`, Bündelung; 3.3 Status `folge.track` (Stück); Mindestversion der Box |
| `docs/protocol/core-interface.md` | 3.8 `Serie`: `kopie_art`, `start_s` je Folge; `Ziel.lesezeichen_position_s`; 6.3 Übertrag und Reihenfolge; „spielende Folge behält ihre Fassung“; 9 Punkt 12 Knöpfe |
| `docs/protocol/ha-websocket-v1.md` | 14.1/3.1 Fähigkeit `boxkopie`; 14.2/14.7 Folge-Objekt und Medieninfo `boxkopie`; 14.8 Satz zur Box und zu Papierkorb/Umbenennen; Befehl 45 für Box-Kopien; `hello.grenzen` mit Schlange |
| `docs/designs/box-software.md` | F6 Knöpfe; D6 Lautheit der Stücke; Verweis auf dieses Design |
| `docs/designs/spielen-waehrend-sync.md` | 5.2/5.3 Ziel-Schritte mit Kopie, Ein-Aufruf-Start |
| `docs/designs/auswahl-je-box.md` | 5.2 bis 5.5: Filter, Plan, Löscharten, Grenzen (R1), `weicht_ab` |
| `docs/betrieb/` | Einspielen in Reihenfolge (11); Rechte der Freigabe für `.box` |

## 8. Anzeige in HA

Klein halten. In der Ansicht einer Folge bei einer langen Einzeldatei eine Zeile:
- „Für die Boxen vorbereitet (14 Stücke, 72 MB).“
- „Wird für die Boxen vorbereitet.“
- „Wartet auf die Lautstärke-Messung.“ / „Ohne Lautstärke-Messung vorbereitet.“
- „Für die Boxen nicht vorbereitet: <Grund>.“

Technik-Seite: Länge der Schlange `boxkopie` (`hello.grenzen`). Die Seite aktualisiert sich über `serien_geaendert`. Texte in `strings.json`, `translations/`, `frontend/texte.js`.
Kein eigener Knopf; „neu erzeugen“ über Befehl 45.

## 9. Messungen und Abnahme

**E7 (PL):** Die Integration fragt beim Start ihr ffmpeg ab (`-encoders`, `-filters`, `-muxers`, Option `reservoir`) und schreibt das Ergebnis ins Protokoll. Ohne `libmp3lame`:
nur schneiden. Ohne `silencedetect` oder `segment`: keine Kopien (Fähigkeit `boxkopie` fehlt), Grund in der Anzeige (F3; im HA-Terminal nicht prüfbar, Schutzmodus bleibt an, R5).

**F4 (vor dem Bau, Tobias am Pi über den Hotspot):** Dauer eines `rsync --list-only` und eines Aufrufs mit einer Datei von etwa 2 MB über das Relais. Grundlage für das Zeitbudget 5.5.

**Abnahme an Box 1:**
1. Protokoll von HA zeigt die ffmpeg-Fähigkeiten; eine lange Einzeldatei bekommt eine Kopie; HA zeigt „vorbereitet“; auf dem NAS liegt `.box/<folge>/`; Rechenzeit festhalten.
2. Die Box darf `.box` lesen (Rechte der Freigabe).
3. Zuhause: Test-Tobie, fehlende Folge mit Kopie → Hörspiel **unter 10 s**.
4. Hotspot: dasselbe → **unter 30 s**.
5. Übergänge: drei Stückgrenzen anhören, darunter ein harter Schnitt, falls es einen gibt; keine hörbare Lücke; Lautstärke wie andere Hörspiele.
6. Zeiger: altes Lesezeichen mitten im Original (z. B. 40 min) → nach dem Umstieg spielt die Box an derselben Stelle weiter (±3 s), auch über den Hotspot unter 30 s.
7. Knöpfe nach 6 in allen drei Zeilen.
8. Original auf der Box ist nach dem Umstieg gelöscht, ohne Bestätigung, auch bei mehreren zugleich; Platz frei.
9. Original in HA ersetzen → Kopie verschwindet aus `kopien`, die Box spielt das Original, die neue Kopie kommt.

## 10. Risiken

| Risiko | Gegenmittel |
|---|---|
| ffmpeg in HA ohne `libmp3lame` | nur schneiden; das erste Stück (2 min bei 320 kbit/s) hat etwa 5 MB, über das Relais etwa 7 s |
| Lücken an Stückgrenzen | ein Kodierlauf mit `segment`, `-reservoir 0`, Schnitt in Pausen, Kopfdaten prüfen; Abnahme 5 |
| Rechenzeit auf dem QNAP für 89 Dateien | Hintergrund, eine Datei zugleich, `nice`, gebrauchte Folgen zuerst; gemessen in Abnahme 1 |
| Lautstärkesprünge | Tags aus dem Original in jedes Stück; warten auf `rsgain` |
| Waisen auf NAS und Box | nie mitbewegen (4.4), Aufräumen, Löschart „Kopie ohne Eintrag“ (5.4) |
| Box ohne Kopie-Fähigkeit holt Original **und** `.box` | HA baut und meldet erst, wenn alle Boxen es können (11) |
| Flut neuer Auswahl-Revisionen | Bündeln (5.1) |
| Übertrag rechnet falsch | Reihenfolge und Tests (5.6); Abnahme 6 |
| Zeitbudget über das Relais zu knapp | Ein-Aufruf-Start, erstes Stück 2 min; Messung F4 |
| Viele Originale auf einmal ersetzen | zählt nicht in die Löschgrenzen (R1) |

## 11. Bau und Einführung

- **S0 Verträge** (`dm`, `mqtt`, `ci`, `ws`, Designs nach 7).
- **S1 Box:** Filter (5.2), Bibliothek und Plan (5.3), Löscharten (5.4), Ziel-Phase (5.5), Übertrag und `Ziel` (5.6), Knöpfe (6). Meldet im Status, dass sie Kopien kann.
- **S2 HA:** Selbstprüfung ffmpeg (9), Schlange und Bau (4.1 bis 4.3), Änderungen (4.4), Zustand (4.5), Auswahl mit `kopien` (5.1), Anzeige (8).
- **S3 Abnahme** (9), vorher F4.

**Reihenfolge der Einführung (BX15):** erst **beide Boxen** auf S1 (Box 2, sobald sie in Betrieb geht), dann HA auf S2. HA baut und meldet `kopien` erst, wenn alle eingerichteten
Boxen die Fähigkeit melden. S1 und S2 können parallel gebaut werden, wenn S0 steht.
