# Schneller Start bei langen Einzeldateien: Design

Rev. 4 · 09.12. · **Angenommen mit Start mit Polster** (`start-polster.md` Rev. 2, Tobias 09.12.: „Ja, P0 und P1 starten“) · Rev. 3.2 · 07.12. · **Angenommen (Tobias, 07.12.: „Ja, annehmen“), Vertragsänderungen aus Abschnitt 7 freigegeben (Tobias, 07.12.: „Ja, freigeben“)** · Entstehung: `docs/egm/schneller-start/` (Fakten, Concepts Brief, Entwurf Rev. 1 bis 3, drei Goldfisch-Reviews, `resolve.md`). Grundlage: `concepts_brief.md` (Vorgaben 1 bis 12), `fakten.md` (Verweise `Pfad:Zeile`),
`resolve.md` (Entscheidungen R1 bis R6 von Tobias, P1 bis P34 der Projektleitung), `review_goldfisch_rev2.md` (R2-1 bis R2-18).
Kurzformen wie in `fakten.md`: `dm` = `docs/data-model.md`, `ci` = `docs/protocol/core-interface.md`, `mqtt` = `docs/protocol/mqtt-v1.md`,
`ws` = `docs/protocol/ha-websocket-v1.md`, `bs` = `docs/designs/box-software.md`, `w1` = `docs/designs/spielen-waehrend-sync.md`,
`aw` = `docs/designs/auswahl-je-box.md`.

**Rev. 4 gegenüber Rev. 3.2 (09.12., Start mit Polster, `docs/designs/start-polster.md` Rev. 2, Tobias 09.12.):** Ordner-Folgen mit mindestens einem Track ab 10 MB bekommen jetzt auch eine Box-Kopie (`kopie_art = tracks`, start-polster 6.1, 6.2). Die Grenze ist **10 MB** statt 20 MB (start-polster E1). Die Box startet erst mit 45 s Polster (start-polster 5.2). Zeiger werden immer im Original gespeichert, der Rückweg beim Speichern (start-polster 6.4). Geändert sind die Abschnitte 1, 2, 3.1, 4.1, 4.2, 4.4, 5.3, 5.6 und 6. Die Stellen sind mit „(geändert durch Start mit Polster, `start-polster.md` X.Y)“ markiert. Nicht geändert (offen für eine spätere Runde): 5.5 (Zeitbudget), 7 bis 11.

**Rev. 3.2 (07.12., Abnahme S3, P57, Tobias: „Sofort“):** Ohne Lautheits-Tags im Original baut HA sofort, kein Warten mehr (4.3).

**Rev. 3.1 (07.12., nach S0: P35 bis P45; Vertragsprüfung P46 bis P53):** Präzisierungen aus dem Bau der Verträge, keine neue Entscheidung von Tobias (`resolve.md`, letzter Abschnitt): Spiegelmodus ohne `.box/` (5.2, P35), Übertrag ohne Rücksprung (5.6, P36), Rückfall der Ziel-Phase nach Aufruf 1 (5.5, P37), Löscharten und „vollständig“ (5.4, P38), `box_faehig` immer (7, P41), nur HA rechnet `auswahl_id` (5.1, P42), HA-Seite (4.4, P44), Testdaten (11, P45). **Pfade (P43):** Die Angaben `ha/…` in diesem Design sind als `homeassistant/custom_components/tobibox/…` zu lesen; für den Bau gilt `docs/egm/schneller-start/fundstellen.md`.

**Rev. 3 gegenüber Rev. 2:** alle Befunde der Goldfisch-Review zur Rev. 2 nach `resolve.md` eingearbeitet (Liste am Ende, „Änderungen in Rev. 3“). Neu vor allem: Voraussetzungen nur fürs Neu-Anlegen und Sperre je Box (4.1),
Kapitel-Schnitt und Copy-Zweig ohne harten Schnitt (4.2), Entfernen sofort und Löschen später (4.4), Löscharten je Folge mit Art `r` (5.4), kein Z0 und höchstens zwei Aufrufe (5.5),
Übertrag im Zustand beim Laden (5.6), `abschnitt_auto` für „zurück“ (6).

**Rev. 2 gegenüber Rev. 1:** alle Befunde der Goldfisch-Reviews (`review_goldfisch_box.md` BX1 bis BX18, `review_goldfisch_ha.md` HA1 bis HA15) nach
`resolve.md` eingearbeitet. Neu vor allem: Löschen des Originals auf der Box (5.4), Position im Ziel (5.6), Platzplan (5.3), HA bewegt Kopien nie mit (4.4),
Lautheit (4.3), erstes Stück 2 min (4.2), Kapitel-Weg (6), „zurück“ (6), Einführung in Reihenfolge (11).

## 1. Ziel und Grenzen

**Ziel:** Liegt ein Tobie auf, dessen Hörspiel ein Kandidat ist (2, geändert durch Start mit Polster) und noch nicht auf der Box liegt, beginnt das Hörspiel **unter 30 s**
nach dem Auflegen, auch über den Handy-Hotspot (Relais, etwa 0,75 MiB/s, Ping etwa 1,3 s; Brief). Zuhause **unter 10 s**.

**Weg:** HA legt für jeden Kandidaten (Einzeldatei oder Ordner-Folge, `start-polster.md` 6.1) eine **Box-Kopie** an: neu kodiert (128 kbit/s) und in **Stücke** geteilt (an Kapiteln, sonst an Pausen; das
erste Stück etwa 2 min, die weiteren etwa 5 min). Die Box holt und spielt die Stücke statt des Originals. Die Box startet nicht mehr nach dem ersten Stück (etwa 2 MB), sondern erst mit 45 s Polster (geändert durch Start mit Polster, `start-polster.md` 5.2; bisher nach dem ersten Track, W1, `fakten.md` 9).

**Nicht Ziel:**
- Kein Eingriff am Router (Brief 3).
- HA selbst (Bibliothek, Reinhören, Hörstellen, Kapitelanzeige, „Gehört“) arbeitet weiter mit dem **Original**.
- Kurze Einzeldateien und Ordner-Folgen ohne Track ab 10 MB bleiben, wie sie sind (geändert durch Start mit Polster, `start-polster.md` 6.1; bisher: Ordner-Folgen ohne Kopie).
- **Andere Formate als mp3** bekommen keine Kopie (heute gibt es auf der Box nur mp3, Brief). FLAC, m4a usw. sind eine bewusste Grenze für später (HA15).
- Kein Spielen einer halb geladenen Datei.

**Größenordnung:** 89 Folgen (Brief F1), davon 31 die einzige Folge ihrer Serie (F2). Bei 128 kbit/s etwa 1 MB je Minute: eine 75-min-Folge etwa 72 MB,
alle zusammen etwa 6 GB zusätzlich auf dem NAS (BX18). Auf den Boxen wird es **weniger**: Die Kopie ersetzt ein Original mit oft 320 kbit/s (5.4).

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| **lange Einzeldatei** | eine Folge aus genau einer mp3-Datei mit mindestens `BOXKOPIE_AB_BYTES` (10 MB; geändert durch Start mit Polster, `start-polster.md` 2, E1; bisher 20 MB) |
| **Kandidat** | Einzeldatei oder Ordner-Folge, deren Tracks alle mp3 sind und von denen mindestens einer `BOXKOPIE_AB_BYTES` groß ist; eine Einzeldatei ist der Fall mit einem Track (geändert durch Start mit Polster, `start-polster.md` 6.1, E2) |
| **Quell-Track** | Track des Originals, aus dem ein Stück geschnitten ist; Index in `quelle.tracks` (geändert durch Start mit Polster, `start-polster.md` 3) |
| **Box-Kopie** | der Ordner `.box/<folge>/` mit den Stücken und der Beschreibung `stuecke.json` |
| **Stück** | eine mp3-Datei der Box-Kopie; für die Box ein Track der Folge |
| **Kopie-Art** (`kopie_art`) | `kapitel` (an Kapiteln der Datei geschnitten) oder `abschnitte` (an Pausen), neu `tracks` (Ordner-Folge, je Track geschnitten; geändert durch Start mit Polster, `start-polster.md` 6.2). Eigener Name, weil `art` in `pointer.py` schon die Zeigerart `serie`/`folge` ist (BX16) |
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

HA schreibt sie als **letzte** Datei der Kopie (4.2). Ohne gültige `stuecke.json` gilt die Kopie als nicht vorhanden. Geändert durch Start mit Polster (`start-polster.md` 6.2, GH-3): `v` bleibt 1, alle neuen Felder sind zusätzlich; eine alte Box lehnt `kopie_art = tracks` ab.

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

Bei `kopie_art = kapitel` tragen die Stücke zusätzlich `kapitel` (Nummer), z. B. `{ "datei": "003.mp3", …, "kapitel": 2, "titel": "Der Besuch" }`.

| Feld | Bedeutung |
|---|---|
| `kopie_art` | `kapitel`, `abschnitte` oder `tracks` (Knöpfe, 6; `tracks` geändert durch Start mit Polster, `start-polster.md` 6.2) |
| `quelle` | Größe, Änderungszeit (ns) und Dauer des Originals, aus dem die Kopie gebaut ist. Bei `tracks` zusätzlich `tracks`: je Track des Originals in natürlicher Sortierung Name, Größe, Änderungszeit und Dauer (geändert durch Start mit Polster, `start-polster.md` 6.2) |
| `kbit` | Bitrate der Stücke, wenn alle Stücke mit derselben Bitrate neu kodiert wurden; sonst `null` (nur geschnitten, wie bisher, oder Tracks verschieden behandelt). Geändert durch Start mit Polster (`start-polster.md` 6.2, GH-7) |
| `stuecke` | in Spielreihenfolge. `start_s` = Summe der **gemessenen** Dauern der Stücke davor (nicht die geplante Schnittstelle, BX14.8, HA8.5); `dauer_s` gemessen mit `ffprobe`; `bytes` echte Größe; `titel` bei Kapiteln der Kapiteltitel, sonst `null` |
| `stuecke[].kapitel` | Nummer des Kapitels (Zahl), **nur** bei `kopie_art = kapitel`. Stücke mit gleicher Nummer sind ein Kapitel (weiter geteilte Kapitel, 4.2); ein zusammengelegtes Stück trägt die Nummer des ersten Kapitels (P26) |
| `stuecke[].quell_track`, `stuecke[].quell_start_s` | neu (geändert durch Start mit Polster, `start-polster.md` 6.2): Index des Quell-Tracks in `quelle.tracks` und Position im Quell-Track; je Quell-Track bei 0 beginnend und fortlaufend. Fehlen sie (Einzeldatei), gilt `quell_track = 0` und `quell_start_s = start_s` |

Namen der Stücke `001.mp3`, `002.mp3` … (drei Stellen, ab 1000 Stücken vier), damit natürliche Sortierung und rsync dieselbe Reihenfolge haben.

**Platte gilt (HA14):** `stuecke.json` ist die Wahrheit. Der Store in HA (4.5) ist ein Zwischenspeicher; eine gültige `stuecke.json` mit passender `quelle` wird beim Start
und im Bestandslauf übernommen („wiedergefunden“), nicht neu gebaut.

## 4. Wie HA die Kopie baut

### 4.1 Wann

**E2 (PL):** Eine eigene Schlange `boxkopie`, **ohne** gemeinsame Sperre mit den Hörkopien: Hörkopie und Box-Kopie dürfen zugleich laufen, je eine Datei,
beide `nice 10` und mit Speichergrenze (`ha/hoerkopie.py:219-227`) (`resolve.md` P14).

Auslöser, in dieser Reihenfolge des Vorrangs:
1. **Gebraucht:** Eine Folge steht in einem Eintrag mit `grund` `tobie` (neue Zuordnung oder Folge neu in einem `tobie`-Eintrag): **vorn** in die Schlange (HA10).
2. **Neu einsortiert:** nach dem Einsortieren eines Kandidaten (Einzeldatei oder Ordner-Folge; geändert durch Start mit Polster, `start-polster.md` 6.1) (Einhängestelle neben `ha/eingang.py:1329`).
3. **Bestand:** ein Hintergrundlauf über alle Kandidaten ohne gültige Kopie (geändert durch Start mit Polster, `start-polster.md` 6.1; bisher nur lange Einzeldateien), gestartet mit Verzögerung nach dem Start der Integration. Reihenfolge:
   Folgen in Auswahl-Einträgen (`tobie` vor den anderen), dann der Rest. Er **pausiert**, solange der Eingang sortiert oder `medien/pruefen` läuft (HA9.6).
4. **Veraltet:** `quelle` passt nicht mehr zum Original (4.4).

**Voraussetzungen gelten nur fürs Neu-Anlegen (P21; gilt auch für `boxkopie_tracks`, `start-polster.md` 6.6):** Sie gelten, wenn eine Kopie **gebaut** wird oder eine Folge **neu in `kopien`** aufgenommen wird, nie fürs Entfernen aus `kopien` (5.1):
- ffmpeg kann es (E7, 9),
- **mindestens eine Box** meldet `boxkopie` in `box_faehig` (`mqtt` 3.3; Sperre **je Box**, nicht für alle, R6, ersetzt P12; es gibt nur eine Box, 11); für Ordner-Folgen `boxkopie_tracks` (geändert durch Start mit Polster, `start-polster.md` 6.6, GH-4),
- freier Platz auf dem NAS für die Kopie plus Reserve (`dateien.freier_platz`),
- Kontingent `.box` nicht überschritten (Summe `boxkopie.bytes` im Store gegen `BOXKOPIE_KONTINGENT_BYTES`, 4.5, HA9.2; Wert 500 GB, Tobias 10.12. nach Messung F3a, `start-polster.md` 7),
- Original hat **ReplayGain-Tags** (4.3).

### 4.2 Schritte

Gebaut wird **im HA-Temp-Verzeichnis**, nicht auf dem NAS (HA1); erst die fertige Kopie geht auf das NAS.

**Bau je Track (geändert durch Start mit Polster, `start-polster.md` 6.2):** Bei einer Ordner-Folge (`kopie_art = tracks`) läuft der Bau über jeden Track der Folge (`BoxAuftrag.tracks`, Schleife über `_baue_track`; Einzeldatei = ein Eintrag). Schnitte, Bitrate und ReplayGain gelten je Track (Schritte 2, 3, 5). Die Stücke sind über die ganze Folge nummeriert. Zeitgrenzen gelten je ffmpeg-Lauf, die Platzprüfung über die Summe.

1. **Prüfen:** Kandidat (Einzeldatei oder Ordner-Folge): alle Tracks mp3, mindestens ein Track ab `BOXKOPIE_AB_BYTES` (10 MB; geändert durch Start mit Polster, `start-polster.md` 6.1), Dauer bekannt (Medieninfo), Original hat ReplayGain-Tags (sonst 4.3).
2. **Schnittstellen finden.** Ob neu kodiert oder nur geschnitten wird (Schritt 3), steht vorher fest (Bitrate des Originals, E7).
   - **Kapitel** (nur Einzeldatei; Medieninfo `kapitel`, mindestens zwei; bei `tracks` werden ID3-Kapitel nicht benutzt, `start-polster.md` 6.2): an den Kapitelanfängen schneiden, `kopie_art = kapitel`. Jedes Stück trägt `kapitel` (Nummer) und `titel` (3.1, P26).
     - **Zusammenlegen:** Ein Kapitel unter 20 s geht ins folgende; das Stück trägt Titel und Nummer des **ersten**. Ein **letztes** Kapitel unter 20 s geht ins vorige.
     - **Erstes Kapitel über 3 min:** zusätzlich an der Pausen-Marke bei 2 min schneiden (Suche wie unten, Fenster ±30 s), damit das erste Stück klein bleibt. Für die Knöpfe ist das dasselbe Kapitel (6). Dafür läuft auch bei `kapitel` ein `silencedetect`-Lauf.
     - Ein Kapitel über 10 min bekommt zusätzlich Schnitte an Pausen (wie unten); die Teile zählen für die Knöpfe als **ein** Kapitel (6).
     - Kapitelanfänge liegen nicht in Pausen: Das sind Schnitte mitten im Ton. Abnahme 5 hört einen.
   - **Sonst Pausen** (`kopie_art = abschnitte`): ein `silencedetect`-Lauf (`-v info -af silencedetect=noise=-35dB:d=0.4 -f null -`, eigene Auswertung von stderr,
     HA8.7). Marken bei **2 min**, dann alle **5 min** (7, 12, 17 … min) (R3). Je Marke die Mitte der Pause, die **am nächsten** liegt, im Fenster ±60 s
     (bei der 2-min-Marke ±30 s); sonst im Fenster ±120 s die längste Pause. Gibt es keine Pause:
     - **Neu-Kodieren:** **harter Schnitt** an der Marke.
     - **Copy-Zweig: kein harter Schnitt** (P27, R2-10): Suchfenster ±300 s, sonst die Marke **auslassen** (längeres Stück, Risiko in 10).
     Ein letztes Stück unter 60 s wird an das vorige gehängt.
   - **Bei `tracks`** (geändert durch Start mit Polster, `start-polster.md` 6.2; je Track): Ein Track unter 3 min wird ein Stück; ein längerer Track wird an Pausen geteilt (Regeln wie oben). Nur das **erste Stück der ganzen Folge** hat etwa 2 min (`plane_schnitte(..., erster_der_folge)`), alle weiteren etwa 5 min. Die Pausensuche läuft je Track.
3. **Kodieren und schneiden in einem Lauf** (**E3**, HA8.2): ein ffmpeg-Aufruf liest das Original und schreibt mit dem Muxer `segment` und `segment_times` direkt die Stücke.
   - `-map 0:a:0 -vn -map_metadata -1` (kein Bild, keine Tags, HA8.1).
   - `-c:a libmp3lame -b:a 128k -reservoir 0` (kein Bit-Reservoir: jeder Rahmen steht für sich, auch ein harter Schnitt klingt sauber, BX17, HA8.4).
   - **Kanäle und Abtastrate des Originals** behalten; ein Mono-Original bekommt 64 kbit/s (HA8.6).
   - Kopfdaten je Stück so, dass kein Decoder an der Grenze Vor- oder Nachlauf abschneidet (Option `write_xing` im Segment-Format prüfen, HA8.3); Prüfung in der Abnahme 5.
   - Hat das Original schon höchstens 160 kbit/s (bei `tracks` jeder Track für sich, geändert durch Start mit Polster, `start-polster.md` 6.2, GH-7), oder fehlt `libmp3lame`: **nur schneiden** (`-c copy`, ebenfalls ohne Bild und Tags), `kbit: null`. Hier wirkt `-reservoir 0` nicht, das Bit-Reservoir des Originals bleibt;
   - **B-212, Entscheidung Tobias 11.12.: immer neu kodieren.** Der Satz davor gilt nur noch als Rückfall, wenn `libmp3lame` fehlt. Ein Schnitt mit `-c copy` behält das Bit-Reservoir des Originals; der Decoder gibt am Anfang jedes Stücks ab Stück 2 rund 40 ms Stille aus (das leise Stocken, nachgestellt mit Test-MP3). Auch Originale bis 160 kbit/s werden deshalb mit 128 kbit/s (Mono 64) und `-reservoir 0` neu kodiert; `kbit` ist dann überall eine Zahl. Kopien, die vorher nur geschnitten wurden (`kbit: null`), erkennt der Bestandslauf als veraltet und baut sie neu (`ist_alter_schnitt`). Die Grenze 160 kbit/s und die Fenster des Copy-Zweigs (P27) gelten nur noch im Rückfall.
     darum gibt es im Copy-Zweig keinen harten Schnitt (Schritt 2), und die Abnahme 5 hört einen Copy-Fall.
4. **Messen:** jedes Stück mit `ffprobe` (Dauer); `start_s` als Summe der echten Dauern. **Plausibilität** (HA9.4; bei `tracks` je Track gegen `quelle.tracks`, `start-polster.md` 6.2): Summe der Dauern weicht höchstens 2 s von
   `quelle.dauer_s` ab; Größe je Stück passt zur Bitrate (±20 %). Sonst Fehler `unplausibel`.
5. **Lautheit:** In jedes Stück die ReplayGain-Tags des Originals (`REPLAYGAIN_TRACK_GAIN`, `REPLAYGAIN_TRACK_PEAK`) **ausdrücklich** schreiben (aus dem `ffprobe` des Originals; bei `tracks` aus dem jeweiligen Track, geändert durch Start mit Polster, `start-polster.md` 6.2) (HA1).
   Alle Stücke haben damit denselben Gain; `rsgain -S` überspringt sie, falls es sie je liest.
6. **Ablegen** (HA4), im Executor. **Seit CP2-10 (10.12., 4d1ab07):** Das Kopieren der Stücke nach `.box/<folge>@<kennung>/` läuft **ohne** Serien-Sperre (die Serie bleibt in HA bearbeitbar; das Aufräumen überspringt eine Serie, in die gerade kopiert wird); nur die zweite Prüfung (`VERALTET`/`VERWORFEN`), das Umbenennen und der Store laufen unter der Sperre:
   - prüfen: Serien-Ordner und Original noch da, `quelle` unverändert; sonst verwerfen.
   - `.box/` anlegen **ohne** `parents=True`.
   - Stücke nach `.box/<folge>@<kennung>/` kopieren (neuer Name, kein Fenster ohne Kopie, HA6.4), `stuecke.json` als letzte Datei,
     dann umbenennen nach `.box/<folge>/`. Lag dort schon eine Kopie, ist die Folge vorher aus `kopien` genommen worden (4.4); die alte wird erst danach gelöscht.
   - Store setzen (4.5), Auswahl anfordern (5.1).
7. **Grenzen** (HA9.1): je Prozess eine eigene Zeitgrenze (Pausensuche, Kodieren, Messen), aus der Dauer der Folge und dem gemessenen Tempo (9); Dauerdeckel 48 h gilt.
   NAS weg: Schlange pausiert, kein Fehler (Muster `ha/hoerkopie.py:300-318`). Kein Platz: Fehler `kein_speicher`.

### 4.3 Lautheit und `rsgain`

Die Lautheit soll `rsgain` auf dem NAS alle 15 min in neue Dateien schreiben (`bs` D6). **Stand 07.12. (P57, Abnahme S3-B1):** Diesen Lauf gibt es noch nicht (Plan 7.2), kein Original trägt Tags. Damit Kopie und Original gleich laut sind (HA1, BX13):
- Trägt das Original `REPLAYGAIN_TRACK_GAIN`, setzt HA die Tags ausdrücklich in jedes Stück.
- Trägt es keine, baut HA **sofort** ohne Tags (P57, ersetzt das Warten aus P11). Kopie und Original spielen dann beide mit `replaygain_missing_preamp` (−6 dB), also gleich laut. Den Zustand `wartet_auf_lautheit` legt HA nicht mehr an; er bleibt im Vertrag für alte Einträge, die der nächste Bestandslauf baut.
- Schreibt `rsgain` später ins Original, ändert sich `quelle`: Die Kopie wird neu gebaut (4.4). Das passiert höchstens einmal, weil `rsgain -S` getaggte Dateien überspringt.
- Ob `rsgain` versteckte Ordner liest, ist offen; es schadet nicht, weil die Stücke schon Tags tragen (5). Prüfpunkt in der Abnahme.

### 4.4 Folgen von Änderungen in HA

**E8 (PL, HA3):** Eine Kopie wird **nie mitbewegt.** Sie ist abgeleitet und billig neu zu bauen.

**Entfernen sofort, Löschen später (P29):** HA nimmt die Folge **sofort** aus `kopien` und veröffentlicht die neue Auswahl (nie gebündelt, 5.1). Erst **10 s nach dem Veröffentlichen** (nach dem PUBACK) wird `.box/<folge>/` gelöscht.
Die Boxen melden die Revision nicht zurück; die Frist ist kurz, und der Filter fällt ohnehin auf das Original zurück, solange `stuecke.json` fehlt (5.2).

| Aktion in HA | Kopie |
|---|---|
| Original ersetzt oder geändert (`quelle` passt nicht; geprüft in `medien/pruefen` über `pruefung_signatur` und beim Start, HA7) | **zuerst** aus `kopien` nehmen (neue Auswahl sofort), 10 s nach dem Veröffentlichen `.box/<folge>/` löschen, dann neu bauen |
| Folge löschen (Papierkorb), Folge verschieben, Serien zusammenführen, „Anders einsortieren“ | Folge aus `kopien` nehmen, 10 s nach dem Veröffentlichen `.box/<folge>/` löschen, Store-Eintrag `boxkopie` entfernen (`uebertrage_folge` nimmt ihn nicht mit) |
| Zusammenführen | die Quell-Serie wird vor dem Papierkorb von `.box/` bereinigt |
| Wiederherstellen aus dem Papierkorb | nur das Original kommt zurück. Die Platte gilt (P44): HA liest `stuecke.json`, prüft `quelle` gegen das Original (bei Ordner-Folgen gegen die Signatur aus `stat_folge`, geändert durch Start mit Polster, `start-polster.md` 6.2) und legt den Store-Eintrag neu an („wiedergefunden“); bis dahin ändert sich `kopien` nicht. Sonst Bau anstoßen (neben `self.hub.dauer.anstossen`, `media.py`, Folge und Serie) |
| Serie ganz in den Papierkorb, Serie wiederherstellen (auch unter anderem Ordnernamen) | `.box/` geht mit dem Serien-Ordner; die Kopien bleiben gültig, weil sie nur vom Namen der Folge abhängen |
| Waise (Kopie ohne Folge), `@…`-Reste | Aufräumen beim Start und nach dem Bestandslauf, nur nach gelungener Freigabeprüfung (`geprueft_am`), nie bei fehlendem NAS (HA4) |

**HA-Seite (P44; geändert durch Start mit Polster, `start-polster.md` 6.2, GH-1, GH-2, GH-10):** „Original veraltet“ prüft `quelle` aus `stuecke.json` gegen `stat` des Originals; bei Ordner-Folgen gegen die Signatur aus `stat_folge` (Name, Größe, Änderungszeit je Track), im Speicher bei jedem `medien/pruefen`. `lege_ab` prüft kurz vor dem Ablegen dieselbe Signatur; `lese_kopie` prüft die Stücke mit einem `scandir` je Kopie statt `stat` je Stück. Es gibt keinen eigenen Signatur-Speicher. „Anders einsortieren“ löscht die Kopie wie die übrigen Bewegungen (E8). ffprobe wird neben dem ffmpeg von HA gesucht, sonst `shutil.which`; fehlt es, gibt es keine Fähigkeit `boxkopie` (E7). Die Technik-Seite hört auf `serien_geaendert`. „Entfernen sofort“ sitzt in `Auswahl._halten` und `_nachsenden`.

**Wie oft `medien/pruefen` läuft (P33):** alle 10 min (`PRUEF_INTERVALL_S` = 600, Timer `_timer_pruefung` in `hub.py`), beim Start der Integration und wenn die Seite geöffnet wird. Zwischen zwei Prüfungen kann die Box höchstens eine **veraltete Kopie** spielen,
weil das Original schon ersetzt ist. Das wird hingenommen (10).

**Kleinigkeiten (P33):** `_index_neu` (`ha/eingang.py:638-657`) lässt Punkt-Ordner aus (HA12). Der Papierkorb rechnet `.box` in `groesse_bytes` mit (`papierkorb_anlegen`, `loesche_baum`; Notiz in `dm` 5a).
Ein Test stellt sicher, dass `.box` nie ein Cover-Pfad wird (`cover.py:321`).

### 4.5 Zustand

Store `tobibox.medieninfo` je Folge: `boxkopie: {"zustand": "fertig"|"fehler"|"wartet_auf_lautheit", "quelle": {…}, "kopie_art", "stuecke", "bytes", "zeit", "grund"?}`.
`wartet` (in der Schlange) nur im Arbeitsspeicher. Nach einem Fehler: neuer Versuch nach 6 h und beim nächsten Start; Befehl 45 (`hoerkopie/neu_erzeugen`) bekommt
eine Variante für Box-Kopien (HA9.5).
Das Kontingent für `.box` ist die Konstante `BOXKOPIE_KONTINGENT_BYTES` (500 GB seit 10.12., Muster `Final` wie `HOERKOPIE_SCHLANGE_BYTES` in `ha/const.py`, P33; eine Sicherung gegen Fehler, keine Platzplanung).

## 5. Was die Box tut

### 5.1 Auswahl

**E4 (PL):** HA sagt der Box in der **Auswahl**, welche Folgen eine fertige Box-Kopie haben. Neues optionales Feld je Eintrag, auch bei ganzen Serien (HA6.7):

```json
{ "serie": "7b3f2a6e8c14", "ordner": "Madagascar", "grund": "tobie", "bytes": 61000000, "kopien": ["Madagascar.MP3"] }
```

- `kopien`: Namen der Folgen dieses Eintrags mit fertiger, zum Original passender Kopie (Store). Fehlt das Feld, gibt es keine. Prüfregel wie `folgen`
  (Dateinamen, keine Muster); bei einem Folgen-Ziel ist `kopien` eine Teilmenge von `folgen`, sonst ist der Eintrag ungültig (HA6.5, HA11).
- `bytes` rechnet für diese Folgen mit den Stücken plus 4096 je Stück plus `stuecke.json` (HA6.6).
- `auswahl_id` rechnet `kopien` mit ein, **nur wenn vorhanden** (alte Hashes bleiben gleich); nur HA rechnet sie, die Box vergleicht den Wert (P42); `_eintrag_ok` prüft das Feld (HA6.5).
- **Bündeln nur fürs Hinzufügen (P9, P29):** Neue Folgen in `kopien` aus dem Bestandslauf führen höchstens alle 15 min zu einer neuen Revision. Wird eine Folge gerade von einem Tobie gebraucht
  (Auslöser 1 in 4.1), sofort. **Entfernen aus `kopien` wird nie gebündelt**, sondern sofort veröffentlicht (4.4).
- **Wegfall einer Voraussetzung (P21):** Die Voraussetzungen aus 4.1 gelten nur fürs Neu-Anlegen. Eine Folge fällt nur aus fachlichem Grund aus `kopien` (Original veraltet oder gelöscht, Kopie weg oder kaputt, Folge oder Serie abgewählt), nie, weil z. B. eine Box kurz keinen Status meldet.

### 5.2 Filter

Eine gemeinsame Hilfe (`kopie_regeln(ordner, kopien)`) liefert die Zeilen für `baue_filter` **und** für die Ziel-Phase (BX2). Die Zeilen für `kopien` gelten **nur für Folgen, deren `stuecke.json` in der Quellenliste des Laufs steht**
(`quelle.dateien`, die Liste gibt es schon, P29, R2-12); für jede andere Folge gilt das Original, wie ohne `kopien`. So holt die Box nie „nichts“, wenn `stuecke.json` auf dem NAS gerade fehlt (Neubau, Umbenennen nach 4.2 Schritt 6,
Löschen nach 4.4). Reihenfolge je Serien-Ordner (BX10, mit rsync geprüft im Review; automatischer Test mit echtem rsync in S1, 11):

```
- /<ordner>/<folge>            ← je Folge in kopien mit stuecke.json in quelle.dateien: Original nicht holen
+ /<ordner>/.box/
+ /<ordner>/.box/<folge>/***   ← je Folge in kopien mit stuecke.json in quelle.dateien
- /<ordner>/.box/***           ← immer: fremde, halbe und @-Kopien nie holen
+ /<ordner>/***                ← bzw. serie.json und die Folgen des Eintrags (wie heute)
```

Diese Zeilen stehen **nach** den festen Ausschlüssen und **vor** den Includes der Serie. Haben mehrere Einträge denselben `ordner`, ist `kopien` die Vereinigung (`fasse_zusammen`).
Ausschlüsse schützen auf der Box vor `--delete`; gelöscht wird über den Plan (5.4).
**Spiegelmodus (P35):** Hat die Box nie eine Auswahl gesehen, spiegelt sie wie bisher alles, aber der Filter schließt `.box/` **ganz** aus; sie holt und spielt nur Originale.

### 5.3 Bibliothek und Platzplan

**E5 (PL, BX8, HA7, P23):** Die Folge `<folge>` ist für die Box eine **Folge aus den Stücken** von `.box/<folge>/`, wenn
- sie in der gespeicherten Auswahl unter `kopien` steht, **und**
- die Kopie **vollständig** ist **oder** das Original lokal fehlt (dann ist sie eine Teilfolge wie heute).

Die **Soll-Liste** einer Kopie liest die Bibliothek **immer aus `stuecke.json`**, mit den Pfaden `.box/<folge>/<datei>` (nicht als `<folge>/<n>` wie bei Ordner-Folgen, `library.py:333`). `var/teilfolgen.json` bleibt für Ordner-Folgen.

Sonst gilt das Original. Liegt das Original vollständig auf der Box und kommt die Kopie erst nach und nach, spielt die Box bis zur Vollständigkeit weiter das Original.
Die Bibliothek merkt sich je Folge `kopie_art` und `start_s` der Stücke; bei `tracks` zusätzlich `quell_tracks` und `quell_start_s` (geändert durch Start mit Polster, `start-polster.md` 6.3).
**Ordner-Folgen (geändert durch Start mit Polster, `start-polster.md` 6.3, GB-10):** „Original lokal“ heißt bei einer Ordner-Folge: mindestens ein Track ist da (ein leerer Rumpf zählt nicht). Die Kopie gilt, wenn sie vollständig ist oder das Original nicht lokal ist; sonst das Original. `quell_tracks` und `quell_start_s` liefert die Bibliothek für jede Folge mit lokaler gültiger `stuecke.json`, auch wenn das Original gilt (für den Rückweg, 5.6).

**Wechsel während des Spielens (BX9):** Die Folge, die gerade spielt, behält ihre Fassung bis zum nächsten `Abspielen` (neue Sitzung, Folgenwechsel, Sprung).

**Platzplan (BX4):** `Eintrag` kennt `kopien`. `_schluessel_eintrag` rechnet je Folge mit Kopie **nur die Stücke** (`.box/<folge>/…`), nie das Original, nie fremde
Kopien. `weicht_ab` zählt eine Folge mit vollständiger Kopie als vorhanden (BX7). Spitzenbedarf beim Umstieg: Die Kopie (etwa 40 % des Originals) muss zusätzlich passen;
passt sie nicht, bleibt das Original und die Folge wartet auf Platz wie heute.

### 5.4 Löschen auf der Box

Zwei neue Löscharten im Plan (`aw` 5.2 bis 5.5). Beide gelten **je Folge, nicht je Ordner** (P20): `fest`, `unloeschbar_ordner` und `_feste_ziel_ordner` schützen sie **nicht**, sonst bliebe das Original im Ordner des
aufliegenden Tobies für immer liegen. Es schützt nur der MPD-Pfadvergleich auf die Folge (spielt oder steht in der Warteschlange, bestehender Schutz in `_loesche_einheit`; Pfad `ordner/folge` bzw. `ordner/.box/folge`).
Test: Tobie liegt auf, Kopie vollständig, Original wird gelöscht.

- **„ersetztes Original“, Art `r` (BX1, P28):** das Original einer Folge in `kopien`, sobald die Kopie lokal **vollständig** ist und das Original nicht spielt und nicht in der Warteschlange steht.
  Gelöscht wird wie heute über `.loeschen-<n>`.
  - **Zwei Summen** im Plan: `loesch_bytes` für den **Platz** (mit `r`) und eine Summe **ohne `r`** für die 25-%-Grenze je Lauf und 24 h. `r` zählt also nicht in die Grenze, weil der Inhalt erhalten bleibt (R1).
  - `r` wird **am Ende** ausgeführt wie `a`, **ohne** Eintrag im 24-h-Protokoll (`protokolliere_loeschen`).
  - Die „20 % der Dateien“ gehören zum rsync-Trockenlauf (`zu_viele_loeschungen`); die neuen Arten löschen nicht über rsync und sind davon unberührt.
- **„Kopie ohne Eintrag“ (BX7, P21):** `.box/<folge>/` einer Folge, die nicht (mehr) in `kopien` steht, wenn das Original lokal vollständig ist oder die Folge abgewählt ist.
  Gelöscht wird **erst**, wenn die Folge **24 h** nicht in `kopien` stand (Zeitpunkt je Folge in `var/`); **sofort** nur, wenn die Folge nicht mehr in der Auswahl steht.
  Zählt in die 25 % (Bytes) wie heute, nicht in die 20 % (Dateien).

### 5.5 Ziel-Phase (W1)

Die Ziel-Phase (`box/sync.py:1263-1385`) behandelt eine Folge in `kopien` wie eine Ordner-Folge mit dem Pfad `.box/<folge>` (BX2):
- `zerlege_folgen` kennt Pfade `.box/<folge>/<stück>`; das Original kommt in **keinem** Schritt vor, auch nicht im Schritt „rest“.
- **Kein Z0** für Folgen mit Kopie (P22): Das Original steht nicht in der Liste, die Namen sind durch `kopien` und `Ziel.lesezeichen_folge` bekannt.
- **Höchstens zwei rsync-Aufrufe** bis zum Start (P22, P10, BX12, R2-4, R2-5):
  - **Fall A, ein Aufruf:** Folge bekannt und Start bei Stück 1 (Folgen-Tobie ohne Lesezeichen). Der Aufruf holt `serie.json`, `.box/<folge>/stuecke.json` und `.box/<folge>/001.mp3`.
  - **Fall B, zwei Aufrufe:** Serien-Tobie (mit oder ohne Lesezeichen) und Folgen-Tobie mit Lesezeichen. **Aufruf 1** holt `serie.json` und die `stuecke.json` **aller Folgen der Serie in `kopien`** (wenige KB). Daraus rechnet die Ziel-Phase die Start-Folge
    (Lesezeichen-Folge, sonst `soll[0]`) und das Start-Stück k (5.6). **Aufruf 2** holt Stück k und k+1; der Start kommt, sobald k da ist.
  - Danach die weiteren Stücke einzeln, dann der Rest.
- **Soll-Liste und „Datei da“ (P23):** Die Bibliothek liest die Soll-Liste einer Kopie **immer aus `stuecke.json`** (Pfade `.box/<folge>/<datei>`, 5.3); `var/teilfolgen.json` bleibt für Ordner-Folgen. Die Ziel-Phase meldet „Datei da“ für ein Stück **erst, wenn `stuecke.json` lokal gültig ist**
  (rsync sendet sortiert, `001.mp3` käme sonst vor `stuecke.json`; bei Fall B ist das von selbst erfüllt).
- Steht die Folge in `kopien`, aber auf dem NAS fehlt `stuecke.json` (HA baut gerade neu): Rückfall auf das Original (BX8.3; im Hauptteil durch 5.2). **In der Ziel-Phase (P37)** gibt es ohne Z0 keine Quellenliste: Sie erkennt den Rückfall nach Aufruf 1; liegt danach `.box/<folge>/stuecke.json` der Start-Folge nicht lokal vor, holt sie die Folge als Original wie heute (ein weiterer Aufruf, selten). Die Bedingung `quelle.dateien` gilt nur im Hauptteil.

**Zeitbudget über das Relais (Schätzung, gemessen in F4 und der Abnahme).** Rechengrundlage: Verbindung und Anmeldung je Aufruf 5 bis 8 s (BX12), Relais 0,75 MiB/s, Stück von 2 min bei 128 kbit/s etwa 1,9 MB (etwa 2,4 s), Stück von 5 min etwa 4,8 MB (etwa 6 s), Abfrage 2 s, Teilladen und MPD-Update etwa 1 s.

| Fall | Rechnung | Summe |
|---|---|---|
| A, neue Folge, Start bei Stück 1 | 1 Aufruf (5 bis 8 s) + Stück 1 (2,4 s) + 2 s + 1 s | **etwa 10 bis 13 s** |
| B, Lesezeichen mitten in der Folge | Aufruf 1 (5 bis 8 s, wenige KB) + Aufruf 2 (5 bis 8 s) + Stück k (2,4 s bei 2 min, 6 s bei 5 min) + 2 s + 1 s | **etwa 16 bis 26 s** (Stück k von 5 min: etwa 20 bis 26 s) |

Zuhause etwa 2 bis 3 s. Fall B liegt knapp unter dem Ziel von 30 s; die Messung F4 (9) entscheidet, ob das hält.

**Gemessen (F4, 07.12., Box 1, `box/tools/messung_f4.py`, je drei Läufe, nur rsync ohne Abfrage und Teilladen):** Hotspot über das Relais: Verbindung und Anmeldung je Aufruf **etwa 1,6 s** (nicht 5 bis 8 s), Durchsatz **etwa 0,70 MiB/s**; Fall A (3 kleine Dateien und 2 MB) **4,6 s**, Fall B (Aufruf 1 mit 2 kleinen Dateien 1,6 s, Aufruf 2 mit 5 MB 7,9 s) **9,5 s**. Mit Abfrage und Teilladen (etwa 3 s): Fall A etwa 8 s, Fall B etwa 13 s, beide klar unter 30 s. Zuhause: Verbindung 0,4 s, 7,8 MiB/s, Fall A 0,7 s, Fall B 1,4 s. Die Dateien kommen nach Namen sortiert an (`serie.json` vor dem Stück). Das Budget hält; zwei Aufrufe kosten über das Relais nur etwa 1,6 s mehr als einer.

### 5.6 Zeiger und Übertrag

Der Zeiger bleibt (Folge, Track, Position im Track) (`dm:573-585`). Bei einer Folge aus Stücken ist Track = Stück.

**Gespeichert wird immer im Original (geändert durch Start mit Polster, `start-polster.md` 6.4, T3):** Der Zeiger ist (Track t, Position p) im **Original**; bei einer Einzeldatei ist t = 0. Kein neues Feld. Alte Zeiger einer Einzeldatei-Kopie in Stück-Koordinaten bleiben lesbar (`pointer.py:157`).

**Übertrag (E6, P4, BX14, P24; geändert durch Start mit Polster, `start-polster.md` 6.4):** Beim Laden rechnet die Sitzung den gespeicherten Zeiger in das Stück um (Original → Kopie). Bisher: Zeigt ein Zeiger auf **Track 0** mit einer Position **ab `start_s` von Stück 2**, gehört er zum Original und wird umgerechnet.
1. **Wer und wann:** Der Übertrag ersetzt den Zeiger **im Zustand beim Laden der Folge** (Sitzung), **vor** `_lesezeichen` und `_rest_regel`, denn beide lesen den Zeiger aus dem Zustand (`session.py:371`, `:416`).
   Gespeichert wird wie heute bei der nächsten regulären Speicherung; `zaehler` und `benutzt_am` ändern sich durch den Übertrag nicht. **Beim Bilden des `Ziel`** ist die Folge noch nicht lokal: Dort rechnet der Kern nicht um, sondern nur die Ziel-Phase (Punkt 3).
2. **Reihenfolge (P36):** Der Übertrag rechnet den **gespeicherten** Zeiger (Position im Original, ohne Rücksprung) um: Stück k = das letzte mit `quell_track` = t und `quell_start_s` ≤ Position (bei Einzeldatei `start_s`), Position − `quell_start_s[k]` (geändert durch Start mit Polster, `start-polster.md` 6.4). Die Restregel misst wie heute vor dem Rücksprung (mit dem übertragenen Zeiger gegen die Dauer des Stücks). Der Rücksprung bleibt in `pointer._track_und_position`, wirkt einmal und **innerhalb des Stücks** (bei 0 begrenzt; Stücke beginnen an Pausen oder Kapiteln).
3. **Ziel:** `Ziel` bekommt `lesezeichen_position_s`; das ist die **gespeicherte** Position im Original (P36); `lesezeichen_track` bleibt der wirksame Start (`ci` 3.8, BX3, R2-16).
   Die Ziel-Phase rechnet nach `stuecke.json` (Aufruf 1, 5.5) das Start-Stück aus und holt Stück k und k+1 zuerst. Bei `tracks` rechnet sie dafür mit `quell_track` und `quell_start_s` (`_ziel_kopie_start`, `start-polster.md` 6.4). Ist das Lesezeichen abgelaufen (Entscheidung N), ist `lesezeichen_track = 0` und die Position wird nicht benutzt: Start bei Stück 1.
4. **Fehlt das Stück noch** (Teilfolge), wartet die Sitzung wie heute (S4).
5. **Rückweg (P48; geändert durch Start mit Polster, `start-polster.md` 6.4): Der Rückweg läuft beim Speichern, nicht beim Laden.** Welche Fassung gilt, sagt allein `kopie_art` (Folge darin = Stücke). Die Bibliothek liefert `start_s` (bei `tracks`: `quell_tracks` und `quell_start_s`) für jede Folge mit lokaler `stuecke.json`, auch für eine Kopie ohne Eintrag (sie bleibt 24 h liegen, P21). `_speichern` rechnet Stück k und Position q zurück: Track `quell_track[k]`, Position `quell_start_s[k] + q` (bei Einzeldatei `start_s[k] + q`); die Sitzung kennt dafür die gehaltene Fassung (`_fassung_halten`). Ohne `start_s` beginnt die Folge von vorn.
   Sonst gilt die bestehende Regel (`ci:605-608`, Anfang) als bekannte Grenze.
6. **Tests:** Position bei `start_s[k]` − 0,1 s, = `start_s[k]`, + 0,1 s, hinter dem Gesamtende; Lesezeichen abgelaufen; Serien- und Folgen-Zeiger; Rücksprung über eine Stückgrenze;
   **Restregel mit übertragenem Zeiger** (Rest 20 s und Rest 200 s); **Lesezeichen 1 s nach einer Stückgrenze** (der Rücksprung bleibt im Stück, bei 0 begrenzt; die Ziel-Phase holt Stück k und k+1).
   Dazu für Ordner-Kopien (geändert durch Start mit Polster): die Tests aus `start-polster.md` 9 (Übertrag: (t, p) ↔ Stück k an den Grenzen, Speichern im Original, t außerhalb von `quelle.tracks`, Namen weicht ab, Fassungswechsel im Warten am Ende).

### 5.7 Was HA von der Box sieht

- Status `folge.track` (`mqtt:188`) ist bei einer Folge aus Stücken die Nummer des Stücks. HA zeigt den Track bei Einzeldateien nicht an.
- `gespielt`: `folge_dauer_s` ist die Summe der Stücke (bei `kbit: null` und wechselnder Bitrate ohne Xing-Kopf `None`, BX17); HA nimmt lieber die Medieninfo des Originals (`mqtt:805`).
- Hörstellen in HA bleiben getrennt (`fakten.md` 5).

## 6. Knöpfe

**Lage „Abschnitte sichtbar“:** Die Serie hat **nur eine Folge** (`Serie.soll` bzw. `folgen`, wie `pointer.folgen_von`, BX16) **oder** der Tobie zeigt auf **genau eine Folge** (Zeigerart `folge`).

| Kopie-Art | Lage | „vor“ | „zurück“ |
|---|---|---|---|
| `kapitel` | immer | nächstes Kapitel (Brief 5, R4); im letzten Kapitel wie heute beim letzten Track | wie heute bei Tracks, je Kapitel |
| `abschnitte` | sichtbar | nächster Abschnitt; im letzten Abschnitt wie heute beim letzten Track (Serie: nächste Folge, bei einer Folge von vorn; Folge: Hinweiston) | Position **unter 3 s** und `abschnitt_auto` **nicht** gesetzt: voriger Abschnitt; sonst dieser Abschnitt von vorn (R2, P25) |
| `abschnitte` | sonst | nächste Folge (Abschnitte unsichtbar) | ganze Folge von vorn (wie heute bei einer Einzeldatei) |
| `tracks` (geändert durch Start mit Polster, `start-polster.md` 6.5) | immer (wie `kapitel`; PL 09.12.) | nächster Quell-Track (Kapitel-Logik, `kapitel_nr = quell_track + 1`) | Position unter 3 s im Quell-Track: voriger Quell-Track; sonst Anfang dieses Quell-Tracks |

**„zurück“ bei `abschnitte` (P25, R2-8):** Neuer Zustand `abschnitt_auto` (bool). Gesetzt bei **jedem automatischen** Wechsel: `TrackWechsel`, `FolgeZuEnde` mit Teil, Warten am Ende (S4), Lücke.
Gelöscht bei Vor, Zurück, Sprung und neuem `Abspielen`. Maß ist die **Abspielposition** im Abschnitt, nicht die Uhr (Pause und Warten zählen nicht mit).
Tests: alle vier automatischen Wechselwege und „zurück, zurück“ (der zweite Druck geht zum vorigen Abschnitt).

„Kapitel“ bei `kopie_art = kapitel`: Ist ein Kapitel an Pausen weiter geteilt (4.2, über 10 min oder erstes Kapitel über 3 min), springen die Knöpfe über alle Teile dieses Kapitels. Dafür trägt jedes
Stück in `stuecke.json` `kapitel` (Nummer) und `titel`; aufeinanderfolgende Stücke mit gleicher Nummer gelten als ein Kapitel (P26). Ein zusammengelegtes Stück trägt Nummer und Titel des ersten Kapitels.

„Tracks“ bei `kopie_art = tracks` (geändert durch Start mit Polster, `start-polster.md` 6.5, P26): Die Knöpfe laufen über die vorhandene Kapitel-Logik der Box (`pointer.py:261-262`, `:333-342`) mit `kapitel_nr = quell_track + 1`, also nach Quell-Tracks, nicht nach Stücken. Für das Kind verhält sich die Folge wie ohne Kopie.

**Solange das Original spielt** (die Kopie ist noch nicht vollständig, 5.3), gilt das Verhalten wie heute; die Abschnitte gelten ab dem nächsten `Abspielen` (P32).

Kommt zu einer Serie mit einer Folge eine zweite dazu, ändert sich die Lage von selbst (Hinweis in `ci` 9 Punkt 12). Code: `box/src/tobibox/pointer.py` (`weiter`, `zurueck`) bekommt `kopie_art`,
Lage und `abschnitt_auto` als Eingabe; der Zustand `abschnitt_auto` liegt in der Sitzung.

## 7. Verträge, die sich ändern

| Dokument | Änderung |
|---|---|
| `docs/data-model.md` | 5: reservierter Name `.box`, Folge aus Stücken (5.3); neue Datei `stuecke.json` (3.1, mit `kapitel`); 5a: Feld `boxkopie` in `tobibox.medieninfo`, Verhalten von `uebertrage_folge`, `loesche_folge`, `bereinige`, Papierkorb-Größe mit `.box`; 3 `resume.json`: Übertrag (5.6); 1.6 und 10: `.box/` als Schreibbereich von HA in `medien/`; 11: Satz „die Box bekommt immer das Original“ ändern; **`var/teilfolgen.json`**: gilt nur für Ordner-Folgen, nicht für Kopien (5.3); **`var/auswahl.json`**: Feld `kopien` in der gespeicherten Auswahl, Prüfung beim Laden; `var/`: Zeitpunkt „nicht in `kopien` seit“ (5.4) |
| `docs/protocol/mqtt-v1.md` | 3.9 Auswahl: Feld `kopien` (Prüfregel, Teilmenge), `bytes`, `auswahl_id`, Bündelung nur beim Hinzufügen; 3.3 Status `folge.track` (Stück); **3.3 Wert `boxkopie` in `box_faehig`** (einziger Weg, keine Versionsprüfung, R6, P31) |
| `docs/protocol/core-interface.md` | 3.8 `Serie`: `kopie_art`, `start_s` je Folge; `Ziel.lesezeichen_position_s` (gespeicherte Position, P36; Vorgabe `None`); 6.3 Übertrag im Zustand beim Laden; „spielende Folge behält ihre Fassung“; 9 Punkt 12 Knöpfe, Zustand `abschnitt_auto` |
| `docs/protocol/ha-websocket-v1.md` | 14.1/3.1 Fähigkeit `boxkopie`; 14.2/14.7 Folge-Objekt und Medieninfo `boxkopie`; 14.8 Satz zur Box und zu Papierkorb/Umbenennen; Befehl 45 für Box-Kopien; `hello.grenzen` mit Schlange |
| `docs/designs/box-software.md` | F6 Knöpfe; D6 Lautheit der Stücke; Verweis auf dieses Design |
| `docs/designs/spielen-waehrend-sync.md` | 5.2/5.3 Ziel-Schritte mit Kopie, kein Z0, höchstens zwei Aufrufe |
| `docs/designs/auswahl-je-box.md` | 5.2 bis 5.5: Filter, Plan, Löscharten (Art `r`, zwei Summen), Grenzen (R1), `weicht_ab` |
| `docs/designs/gehoert.md` | `folge_dauer_s` und Track bei Folgen aus Stücken (5.7) |
| `homeassistant/custom_components/tobibox/ha/hoerkopie.py` | Modulkopf: Satz „die Box bekommt immer das Original“ ändern |
| `homeassistant/custom_components/tobibox/frontend/seiten/technik.js` | Länge der Schlange `boxkopie` (`hello.grenzen`) |
| `docs/betrieb/` | Einspielen in Reihenfolge (11), Betriebsregel „neue Box zuerst einspielen“; Rechte der Freigabe für `.box` |

S0 ist erst fertig, wenn alle diese Zeilen stehen (P31).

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
nur schneiden. Ohne `ffprobe`, `segment` oder `silencedetect`: keine Kopien (Fähigkeit `boxkopie` fehlt), Grund in der Anzeige über `hello.grenzen.boxkopie_grund` (`kein_ffprobe`, `kein_segment`, `kein_silencedetect`, `nur_schneiden`, P51) (F3; im HA-Terminal nicht prüfbar, Schutzmodus bleibt an, R5).

**F4 (vor dem Bau, Tobias am Pi über den Hotspot, P22):** Gemessen werden **beide** Wege des Zeitbudgets (5.5):
1. **Ein Aufruf:** ein rsync-Aufruf mit drei kleinen Dateien und einem Stück von etwa 2 MB (Fall A).
2. **Zwei Aufrufe:** ein Aufruf nur mit zwei kleinen Dateien, danach ein zweiter mit einem Stück von etwa 5 MB (Fall B).
Dazu ein `rsync --list-only` zum Vergleich. Festgehalten wird auch, ob `stuecke.json` vor oder nach dem Stück ankommt. Grundlage für das Zeitbudget 5.5.

**Vor S3 (P34):** Der Bestandslauf (4.1, Auslöser 3) ist mindestens für die Testfolgen gelaufen, sonst ist „unter 10 s zuhause“ nicht prüfbar. Die Rechenzeit für alle 89 Folgen wird danach aus dem Protokoll gelesen.

**Abnahme an Box 1** (S3; es gibt nur eine Box, R6):
1. Protokoll von HA zeigt die ffmpeg-Fähigkeiten; eine lange Einzeldatei bekommt eine Kopie; HA zeigt „vorbereitet“; auf dem NAS liegt `.box/<folge>/`; Rechenzeit festhalten.
2. Die Box darf `.box` lesen (Rechte der Freigabe). Ein Ordnername auf `.MP3` stört den QNAP-Index nicht (P30).
3. Zuhause: Test-Tobie, fehlende Folge mit Kopie → Hörspiel **unter 10 s**.
4. Hotspot, Fall A (neue Folge, Start bei Stück 1, ein Aufruf): **unter 30 s**.
5. Übergänge: drei Stückgrenzen anhören, darunter ein **Kapitelschnitt mitten im Ton** (Testdatei mit Kapiteln) und ein harter Schnitt, falls es einen gibt; **je ein Fall** aus dem Neu-Kodier-Zweig und dem Copy-Zweig (Original höchstens 160 kbit/s) (P26, P27). Keine hörbare Lücke; Lautstärke wie andere Hörspiele.
6. Zeiger, Hotspot, Fall B (zwei Aufrufe): altes Lesezeichen mitten im Original (z. B. 40 min) → nach dem Umstieg spielt die Box an derselben Stelle weiter (±3 s), **unter 30 s** (P22).
7. Knöpfe nach 6 in allen drei Zeilen; „zurück“ auf allen vier Wegen und „zurück, zurück“ (P25); solange das Original spielt, Verhalten wie heute (P32).
8. Original auf der Box ist nach dem Umstieg gelöscht, **auch wenn der Tobie aufliegt**, ohne Bestätigung, auch bei mehreren zugleich; Platz frei (P20).
9. Original in HA ersetzen (Ablauf „Entfernen sofort, Löschen später“, P29, P34): HA nimmt die Folge sofort aus `kopien`; 10 s danach wird `.box/<folge>/` gelöscht; die Box holt und spielt das Original; die alte Kopie auf der Box wird erst nach 24 h ohne Eintrag gelöscht (Zeitpunkt in `var/` zum Test vorstellen, P21); die neue Kopie kommt und wird wieder in `kopien` aufgenommen.
10. `rsgain` läuft nach dem Bau über die Freigabe: `.box` bleibt unverändert (P30, 4.3).
11. `ffprobe` aller Stücke einer Kopie: die ReplayGain-Tags sind da und gleich (P30).

Eine alte Box ohne die Fähigkeit gibt es nicht (R6), dafür gibt es keinen Abnahmepunkt; die Betriebsregel steht in 11.

## 10. Risiken

| Risiko | Gegenmittel |
|---|---|
| ffmpeg in HA ohne `libmp3lame` | nur schneiden (Copy-Zweig); das erste Stück (2 min bei 320 kbit/s) hat etwa 4,8 MB, über das Relais etwa 6 s |
| Copy-Zweig: kein harter Schnitt, Stücke können länger werden (P27) | Fenster ±300 s, sonst Marke auslassen. Fällt die 2-min-Marke aus, ist das erste Stück bis etwa 7 min lang (bei 320 kbit/s bis etwa 17 MB, über das Relais gut 20 s): Das Ziel 30 s kann dann **verfehlt** werden. Hingenommen, der Fall ist selten (nur ohne `libmp3lame`, oder Original höchstens 160 kbit/s mit wenigen Pausen); HA meldet die Kopie-Art in der Anzeige |
| Lücken oder Knacken an Stückgrenzen | ein Kodierlauf mit `segment`, `-reservoir 0`, Schnitt in Pausen, Kopfdaten prüfen; Kapitelschnitte liegen mitten im Ton; Abnahme 5 |
| Rechenzeit auf dem QNAP für 89 Dateien | Hintergrund, eine Datei zugleich, `nice`, gebrauchte Folgen zuerst; gemessen in Abnahme 1 und im Bestandslauf vor S3 |
| Lautstärkesprünge | Tags aus dem Original in jedes Stück; warten auf `rsgain`; Abnahme 10 und 11 |
| Waisen auf NAS und Box | nie mitbewegen (4.4), Aufräumen, Löschart „Kopie ohne Eintrag“ (5.4) |
| Neue Box mit alter Software holt Original **und** `.box` | Betriebsregel (R6, 11): Eine neue Box bekommt vor ihrer Einrichtung in HA die aktuelle Software |
| Eine Voraussetzung fällt kurz weg (HA-Neustart, Status der Box noch nicht da, ffmpeg-Prüfung schlägt fehl, Store weg) (P21) | Voraussetzungen gelten nur fürs Neu-Anlegen (4.1); `kopien` bleibt, bis ein fachlicher Grund da ist; „Kopie ohne Eintrag“ löscht erst nach 24 h. Bleibt ein Rest: eine Folge fällt kurz aus `kopien`, die Box holt das Original, die Kopie bleibt aber 24 h liegen |
| Flut neuer Auswahl-Revisionen | Bündeln beim Hinzufügen (5.1) |
| Übertrag rechnet falsch | Zustand beim Laden, Reihenfolge und Tests (5.6); Abnahme 6 |
| Zeitbudget über das Relais zu knapp | kein Z0, höchstens zwei Aufrufe, erstes Stück 2 min; Messung F4 für beide Wege |
| Viele Originale auf einmal ersetzen | zählt nicht in die Löschgrenzen (R1, 5.4) |
| Zwischen zwei Prüfungen von `medien/pruefen` ist ein Original schon ersetzt (P33) | die Box spielt höchstens eine veraltete Kopie, bis die nächste Prüfung läuft (höchstens 10 min plus Bau); hingenommen (4.4) |

## 11. Bau und Einführung

- **S0 Verträge** (`dm`, `mqtt`, `ci`, `ws`, `gehoert`, Designs, Modulkopf, Technik-Seite nach 7). S0 ist erst fertig, wenn **alle** Zeilen aus 7 stehen (P31). Dazu ein **Testkopien-Skript** (P34): baut aus einer mp3 ein `.box/<folge>/` mit 3 Stücken und `stuecke.json`, mit und ohne Kapitel, für die Tests von S1. Damit hängt S1 nicht an S2.
- **Testdaten (P45):** Box-Tests nehmen `dauer_s` aus `stuecke.json` (`box/tools/testkopie.py --ohne-ffmpeg`); echte mp3 nur im rsync- und im Abnahme-Test.
- **S1 Box:** Filter (5.2), Bibliothek und Plan (5.3), Löscharten (5.4), Ziel-Phase (5.5), Übertrag und `Ziel` (5.6), Knöpfe (6). Meldet `boxkopie` in `box_faehig`. Dazu ein **automatischer Test mit echtem rsync** für die Reihenfolge der Filterzeilen (P30, P3). Die Tests nutzen die Testkopien aus S0.
- **S2 HA:** Selbstprüfung ffmpeg (9), Schlange und Bau (4.1 bis 4.3), Änderungen (4.4), Zustand (4.5), Auswahl mit `kopien` (5.1), Anzeige (8).
- **S3 Abnahme** (9) **nur an Box 1**, vorher F4 und der Bestandslauf für die Testfolgen.

**Reihenfolge der Einführung (BX15, R6):** erst die Box auf S1, dann HA auf S2. Die Sperre gilt **je Box**: HA baut und meldet `kopien`, sobald **mindestens eine** Box `boxkopie` in `box_faehig` meldet (`mqtt` 3.3). Es gibt nur eine Box. **Betriebsregel:** Eine neue Box bekommt vor ihrer Einrichtung in HA die aktuelle Software. S1 und S2 können parallel gebaut werden, wenn S0 steht.

## Änderungen in Rev. 3

Nach dem Resolve der Rev. 2 (`resolve.md`: R6 von Tobias, P20 bis P34 der Projektleitung; Befunde R2-1 bis R2-18 aus `review_goldfisch_rev2.md`):

| Abschnitt | Änderung | Entscheidung |
|---|---|---|
| 3.1 | Feld `kapitel` im Schema | P26 |
| 4.1 | Voraussetzungen nur fürs Neu-Anlegen; Sperre je Box (mindestens eine Box mit `boxkopie`); Kontingent 30 GB als Konstante | R6 (ersetzt P12), P21, P33 |
| 4.2 | Kapitel: erstes Kapitel über 3 min wird bei 2 min geschnitten, Zusammenlegen (erstes gewinnt, letztes geht ins vorige); Copy-Zweig ohne harten Schnitt (±300 s, sonst Marke auslassen) | P26, P27 |
| 4.4 | Entfernen sofort, Löschen 10 s nach dem Veröffentlichen; Häufigkeit von `medien/pruefen`; Papierkorb rechnet `.box` mit; Test Cover-Pfad | P29, P33 |
| 5.1 | Bündeln nur beim Hinzufügen, Entfernen sofort; `kopien` bleibt bei kurzem Wegfall einer Voraussetzung | P29, P21 |
| 5.2 | Filterzeilen nur, wenn `stuecke.json` in `quelle.dateien` steht | P29 |
| 5.3 | Soll-Liste immer aus `stuecke.json`; `var/teilfolgen.json` nur für Ordner-Folgen | P23 |
| 5.4 | Beide Löscharten je Folge, `fest` schützt nicht; Art `r`, zwei Summen, kein 24-h-Protokoll, 20 % gehören zu rsync; „Kopie ohne Eintrag“ erst nach 24 h | P20, P21, P28 |
| 5.5 | Kein Z0 bei Kopien, höchstens zwei Aufrufe, Budget für beide Fälle; „Datei da“ erst mit gültiger `stuecke.json` | P22, P23 |
| 5.6 | Übertrag im Zustand beim Laden; beim `Ziel` rechnet nur die Ziel-Phase; gespeicherte Position (Rev. 3.1, P36); weitere Tests | P24, P36 |
| 6 | `abschnitt_auto` und eine klare Regel nach Abspielposition; Satz zum Original; `kapitel` für die Knöpfe | P25, P26, P32 |
| 7 | Tabelle um `var/teilfolgen.json`, `var/auswahl.json`, `box_faehig`, `gehoert.md`, Modulkopf `hoerkopie.py`, `technik.js` ergänzt | P31 |
| 9 | F4 misst einen und zwei Aufrufe; Bestandslauf vor S3; Abnahme 2, 5, 6, 7, 8, 9 ergänzt, neu 10 und 11; kein Punkt zur alten Box | P22, P26, P27, P30, P32, P34, R6 |
| 10 | Risiken aus P21, P27, P33 neu; alte Box ersetzt durch Betriebsregel | P21, P27, P33, R6 |
| 11 | Testkopien-Skript in S0, echter rsync-Test in S1, Bestandslauf vor S3, S3 nur an Box 1; Einführung je Box | P34, P30, R6 |
