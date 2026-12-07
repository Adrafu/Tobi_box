# Schneller Start bei langen Einzeldateien: Entwurf

Stand 07.12. · Rev. 1 · Projektleitung · Grundlage: `concepts_brief.md` (Vorgaben 1 bis 12), `fakten.md` (Verweise `Pfad:Zeile`).
Kurzformen wie in `fakten.md`: `dm` = `docs/data-model.md`, `ci` = `docs/protocol/core-interface.md`, `mqtt` = `docs/protocol/mqtt-v1.md`,
`ws` = `docs/protocol/ha-websocket-v1.md`, `bs` = `docs/designs/box-software.md`, `w1` = `docs/designs/spielen-waehrend-sync.md`.

## 1. Ziel und Grenzen

**Ziel:** Liegt ein Tobie auf, dessen Hörspiel eine lange Einzeldatei ist und noch nicht auf der Box liegt, beginnt das Hörspiel **unter 30 s**
nach dem Auflegen, auch über den Handy-Hotspot (Relais, etwa 0,75 MiB/s; Brief, Messungen). Zuhause soll es **unter 10 s** sein.

**Weg:** HA legt für jede lange Einzeldatei eine **Box-Kopie** an: neu kodiert mit 128 kbit/s und in **Stücke** geteilt (an Kapiteln, sonst an
Pausen etwa alle 5 min). Die Box holt und spielt die Stücke statt des Originals. Weil die Box eine Folge aus mehreren Tracks schon heute nach dem
ersten Track spielt (W1, `fakten.md` 9), startet sie nach dem ersten Stück (etwa 5 MB).

**Nicht Ziel:**
- Kein Eingriff am Router, kein direkter Weg für Tailscale (Brief 3).
- HA selbst (Bibliothek, Reinhören, Hörstellen, Kapitelanzeige, „Gehört“) arbeitet weiter mit dem **Original**. Die Box-Kopie ist nur für die Boxen.
- Ordner-Folgen und kurze Einzeldateien bleiben, wie sie sind.
- Kein Spielen einer halb geladenen Datei.

**Größenordnung:** 89 Folgen in der Bibliothek (Brief F1), davon 31 die einzige Folge ihrer Serie (F2). Bei etwa 60 MB je Kopie sind das gut 5 GB
zusätzlich auf dem NAS. Auf den Boxen wird es **weniger**, weil die Kopie etwa 40 % des Originals ist.

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| **lange Einzeldatei** | eine Folge aus genau einer Audiodatei mit mindestens `BOXKOPIE_AB_BYTES` (20 MB) (Brief 6, 11) |
| **Box-Kopie** | der Ordner mit den Stücken und der Beschreibung `stuecke.json` für eine lange Einzeldatei |
| **Stück** | eine mp3-Datei der Box-Kopie; für die Box ein Track der Folge |
| **Abschnitt** | ein Stück, das an einer Pause geschnitten ist (keine echten Kapitel) |
| **Art** der Box-Kopie | `kapitel` (an Kapiteln der Datei geschnitten) oder `abschnitte` (an Pausen) |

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
      …
```

Gründe:
- Die Box erreicht nur `…/tobibox/medien/` (`fakten.md` 9). `hoerkopien/` liegt außerhalb und bleibt für die Boxen gesperrt (`dm:1067`).
- HA liest Ordner mit `.` am Anfang **nicht** als Folge (`ha/media.py:354`), die Box-Bibliothek auch nicht (`box/library.py:93`). Die Bibliothek in HA sieht
  die Kopie also nicht, zählt sie nicht und sortiert sie nicht in `serie.json` ein.
- Der Ordnername ist **genau der Name der Folge** (Dateiname mit Endung). Damit bleibt die Folge für Zeiger, Zuordnungen, Auswahl und „Gehört“ dieselbe
  (`fakten.md`, Risiko 1).
- Verschieben, Zusammenführen und Papierkorb einer **Serie** nehmen den Ordner von selbst mit.

`.box` ist ein **reservierter Name** im Serien-Ordner (neu in `dm` 5, „Reservierte Namen“). Der Sync der Box nimmt Ordner mit `.` heute schon mit
(`fakten.md` 9, Ausschlüsse); die Box-Bibliothek muss ihn ab jetzt lesen (5.1).

### 3.1 `stuecke.json`

HA schreibt sie als **letzte** Datei der Kopie (5.2). Ohne gültige `stuecke.json` gilt die Kopie als nicht vorhanden.

```json
{
  "v": 1,
  "art": "abschnitte",
  "quelle": { "bytes": 179306496, "mtime_ns": 1733400000000000000, "dauer_s": 4501.3 },
  "kbit": 128,
  "stuecke": [
    { "datei": "001.mp3", "start_s": 0.0,   "dauer_s": 301.7, "bytes": 4827392 },
    { "datei": "002.mp3", "start_s": 301.7, "dauer_s": 296.2, "bytes": 4739328 }
  ]
}
```

| Feld | Bedeutung |
|---|---|
| `art` | `kapitel` oder `abschnitte` (Knöpfe, 6) |
| `quelle` | Größe, Änderungszeit und Dauer des Originals, aus denen die Kopie gebaut ist; ändert sich das Original, ist die Kopie veraltet (5.3) |
| `kbit` | Bitrate der Stücke; `null`, wenn nur geschnitten und nicht neu kodiert wurde (4.2) |
| `stuecke` | in Spielreihenfolge; `start_s` ist die Stelle im Original, `dauer_s` die Länge des Stücks |

Die Stücke heißen `001.mp3`, `002.mp3` … (drei Stellen mit führender Null, damit die natürliche Sortierung und rsync dieselbe Reihenfolge haben;
die Grenze aus `w1:158-160` greift so nicht). Bei mehr als 999 Stücken vier Stellen.

## 4. Wie HA die Kopie baut

### 4.1 Wann

- **Neu einsortiert:** Nach dem Einsortieren einer langen Einzeldatei kommt sie in die Schlange (wie Hörkopien, `ha/eingang.py:1329`).
- **Bestand:** Ein **Hintergrundlauf** geht einmal über alle langen Einzeldateien ohne gültige Kopie (anders als bei Hörkopien, `ws:3200`). Er startet
  nach dem Start der Integration mit Verzögerung (wie `DauerDienst`) und läuft, bis alle da sind. Reihenfolge: zuerst Folgen, die in einer Auswahl stehen
  (`grund` `tobie` vor den anderen), dann der Rest.
- **Original geändert:** `quelle` passt nicht mehr → neu bauen (5.3).

**E2 (PL):** Eine **eigene Schlange** `boxkopie`, getrennt von den Hörkopien, damit „Reinhören vorziehen“ nicht wartet. Eine Datei zugleich,
`nice 10`, Speichergrenze wie bei Hörkopien (`ha/hoerkopie.py:219-227`). Hörkopie und Box-Kopie laufen nie gleichzeitig (eine gemeinsame Sperre),
damit HA nicht zwei ffmpeg zugleich trägt.

### 4.2 Schritte

1. **Prüfen:** Ist die Folge eine Einzeldatei mit mindestens `BOXKOPIE_AB_BYTES`? Ist das Format eines, das die Box spielt (mp3; andere Formate
   bekommen keine Kopie, heute gibt es nur mp3, Brief)? Dauer bekannt (Medieninfo)?
2. **Schnittstellen finden:**
   - Hat die Datei **Kapitel** (Medieninfo `kapitel`, mindestens zwei): an den Kapitelanfängen schneiden, `art = kapitel`. Kapitel unter 20 s werden
     mit dem folgenden zusammengelegt.
   - Sonst **Pausen** (`art = abschnitte`): ein `silencedetect`-Lauf über die Datei (`noise=-35dB`, `d=0.4`). Für jede Marke bei 5, 10, 15 … min
     die Mitte der Pause, die **am nächsten** an der Marke liegt, im Fenster **±60 s**. Gibt es keine, im Fenster ±120 s die längste Pause. Gibt es auch die
     nicht (Musik ohne Lücke), **harter Schnitt** an der Marke. Ein letztes Stück unter 60 s wird an das vorige gehängt.
3. **Kodieren und schneiden** (**E3, PL**): Die Datei wird **einmal** ganz mit `libmp3lame` 128 kbit/s CBR kodiert und das Ergebnis dann **ohne neues Kodieren**
   (`-c copy`, Muxer `segment` mit `segment_times`) an den Schnittstellen geteilt. Grund: Werden die Stücke einzeln kodiert, bekommt jedes eigenen
   Encoder-Vor- und Nachlauf, und zwischen den Stücken entstehen hörbare Lücken. Ein Schnitt an mp3-Rahmen ist dagegen fast lückenlos; weil er in einer Pause liegt,
   hört man auch einen einzelnen gestörten Rahmen (26 ms) nicht.
   - Hat das Original schon höchstens 160 kbit/s, wird **nicht** neu kodiert, nur geschnitten (`kbit: null`).
   - Fehlt `libmp3lame` im ffmpeg von HA (offen, F3), wird **nur geschnitten**. Das erste Stück hat dann bei 320 kbit/s etwa 11 MB; über das Relais
     sind das etwa 15 s, mit Vorlauf noch unter 30 s.
4. **Lautheit:** Die ReplayGain-Tags des Originals (`REPLAYGAIN_TRACK_GAIN`, `…_PEAK`) werden in **jedes** Stück übernommen. Sonst spielt MPD die Stücke
   6 dB leiser (`fakten.md` 8, Risiko 14). Alle anderen Tags fallen weg.
5. **Ablegen:** alles in `.box/<folge>.part/`, dann `stuecke.json` als letzte Datei, dann Umbenennen nach `.box/<folge>/` (eine alte Kopie vorher nach
   `.box/<folge>.alt/`, danach löschen). Die Box holt nur `.box/<folge>/` (5.1), sieht also nie eine halbe Kopie.
6. **Zustand** im Store `tobibox.medieninfo` je Folge: `boxkopie: {"zustand": "fertig"|"fehler", "quelle": {…}, "art", "stuecke": <Zahl>, "bytes", "zeit", "grund"?}`.
   Ein Fehlversuch je Datei und Start der Integration (wie Hörkopien).

**Grenzen:** Zeitgrenze je Datei wie bei Hörkopien (5400 s), Plausibilität Größe zu Dauer, Kontingent `.box` je NAS 30 GB (Konstante, vorläufig).

### 4.3 Folgen von Änderungen in HA

| Aktion in HA | Box-Kopie |
|---|---|
| Original ersetzt oder geändert | veraltet → neu bauen; bis dahin gilt die alte Kopie **nicht** (die Box nimmt das Original) |
| Folge umbenannt | `.box/<alt>/` wird nach `.box/<neu>/` umbenannt (im selben Schritt wie die Datei) |
| Folge gelöscht (Papierkorb) | `.box/<folge>/` wandert mit in den Papierkorb; beim Wiederherstellen zurück |
| Serie verschoben, zusammengeführt, Papierkorb | der Ordner `.box` geht mit dem Serien-Ordner mit; beim Zusammenführen werden die Kopien wie die Folgen umbenannt |
| Kopie ohne passende Folge (Waise) | wird vom Aufräumlauf gelöscht (beim Start und nach dem Hintergrundlauf) |

## 5. Was die Box tut

### 5.1 Auswahl und Sync

**E4 (PL):** HA sagt der Box in der **Auswahl**, welche Folgen eine fertige Box-Kopie haben. Neues optionales Feld je Eintrag:

```json
{ "serie": "7b3f2a6e8c14", "ordner": "Madagascar", "grund": "tobie", "bytes": 61000000, "kopien": ["Madagascar.MP3"] }
```

- `kopien`: Namen der Folgen dieses Eintrags mit fertiger Box-Kopie. Fehlt das Feld, gibt es keine.
- `bytes` rechnet für diese Folgen mit der Größe der Kopie.
- `auswahl_id` rechnet `kopien` mit ein (eine neue Kopie ist eine neue Auswahl).

Die Box baut daraus den Filter (`box/auswahl.py:baue_filter`): für jede Folge in `kopien` **zuerst** `- /<ordner>/<folge>` (Original weglassen), dann
`+ /<ordner>/.box/`, `+ /<ordner>/.box/<folge>/***`. Sonst `- /<ordner>/.box/***` (fremde oder halbe Kopien nie holen). Damit holt die Box für diese Folgen
nur die Stücke, und ein Original auf der Box fällt beim nächsten Lauf wie jede abgewählte Datei weg (Löschregeln wie heute, die spielende Datei bleibt).

Eine Box mit altem Stand kennt `kopien` nicht: Sie holt das Original und mit `***` auch `.box/`, liest `.box/` aber nicht. Das kostet Platz, stört nicht.
Der Platzplan rechnet mit den echten Größen aus `--list-only` (`fakten.md` 13) und braucht keine Änderung.

### 5.2 Bibliothek

**E5 (PL):** Liegt im Serien-Ordner `.box/<folge>/` mit gültiger `stuecke.json`, ist die Folge `<folge>` für die Box eine **Ordner-Folge aus den Stücken**,
in der Reihenfolge von `stuecke`. Das gilt **vor** der Datei gleichen Namens (umgekehrt zu heute, `box/library.py:374-377`). Ist die Kopie unvollständig
(ein Stück fehlt), ist sie eine **Teilfolge** wie heute (`var/teilfolgen.json`, Soll-Liste aus `stuecke.json`). Die Box merkt sich je Folge die `art`.

### 5.3 Ziel-Phase (W1)

Die Ziel-Phase (`box/sync.py:1263-1385`) behandelt eine Folge mit Kopie wie eine Ordner-Folge:
- Z0 listet zusätzlich `.box/<folge>/`, Z1 holt `serie.json` **und** `stuecke.json`.
- Start-Stück `s` aus dem Zeiger, umgerechnet nach 5.4; dann `s`, die zwei folgenden einzeln, dann der Rest (wie heute).
- Für eine neue Folge ist `s = 0`: Das erste Stück (etwa 5 MB) ist über das Relais nach etwa 7 s da.

**Zeitbudget über das Relais (Schätzung):** Z0 und Z1 je etwa 2 s (Verbindung, Ping 1,3 s), erstes Stück 5 MB etwa 7 s, Abfrage 2 s, Teilladen und
MPD-Update etwa 1 s: **etwa 14 s**. Zuhause etwa 3 s. Gemessen wird in der Abnahme (9).

### 5.4 Zeiger

Der Zeiger bleibt (Folge, Track, Position im Track) (`dm:573-585`). Bei einer Folge mit Kopie ist Track = Stück.

**Übertrag (E6, PL):** Zeigt ein Zeiger auf **Track 0** mit einer Position **hinter dem Ende von Stück 0** (alter Zeiger aus der Zeit des Originals), rechnet die
Box ihn mit den `start_s` aus `stuecke.json` um: Stück = das letzte mit `start_s` ≤ Position, neue Position = Position − `start_s`. Das geschieht beim Laden
der Bibliothek und in der Ziel-Phase (vor der Wahl von `s`). Ein Zeiger, der in Stück 0 liegt, bleibt. Bei normalen Ordner-Folgen kommt eine Position hinter
dem Track-Ende nicht vor; die Regel gilt nur für Folgen mit Kopie.

**Rückweg:** Wird eine Kopie ungültig (Original geändert) und die Box bekommt wieder das Original, zeigt ein Zeiger mit `track` ≥ 1 ins Leere und gilt nach
der bestehenden Regel als Anfang (`ci:605-608`). Das ist selten (das Original ändert sich kaum) und bleibt so.

### 5.5 Was HA von der Box sieht

- Status `folge.track` (`mqtt:188`) ist bei einer Folge mit Kopie die Nummer des Stücks. HA zeigt heute den Track bei Einzeldateien nicht an (Prüfpunkt für das Review).
- `gespielt`: `folge_dauer_s` ist die Summe der Stücke und weicht um Bruchteile von Sekunden vom Original ab; HA nimmt ohnehin lieber die Medieninfo (`mqtt:805`).
- Hörstellen in HA bleiben getrennt (`fakten.md` 5).

## 6. Knöpfe

**Kapitel (`art = kapitel`):** wie eine Ordner-Folge heute: „vor“ nächstes Kapitel, „zurück“ wie heute (unter 3 s voriges, sonst dieses von vorn) (Brief 5).

**Abschnitte (`art = abschnitte`)**, nach Brief 10 und 12:

| Lage | „vor“ | „zurück“ (Vorschlag, **offen Q9**) |
|---|---|---|
| Serie mit **mehreren** Folgen, Tobie auf die Serie | nächste Folge (Abschnitte unsichtbar) | ganze Folge von vorn (wie heute bei einer Einzeldatei) |
| Serie mit **nur einer** Folge, oder Tobie auf **genau eine Folge** | nächster Abschnitt; im letzten Abschnitt wie heute (Serie: von vorn; Folge: Hinweiston) | unter 3 s im Abschnitt: voriger Abschnitt, sonst dieser Abschnitt von vorn |

„Tobie auf genau eine Folge“ ist das Ziel `folge` (`ci:1429-1432`). „Nur eine Folge“ zählt die Folgen in `serie.json`.

**Q9 (Tobias):** Soll „zurück“ so laufen, oder in beiden Lagen immer „ganze Folge von vorn“?

Die Regeln kommen in `ci` 9 Punkt 12 und `bs` F6; Code `box/pointer.py` (`weiter`, `zurueck`) mit `art` und der Lage als Eingabe.

## 7. Verträge, die sich ändern

| Dokument | Änderung |
|---|---|
| `docs/data-model.md` | 5: reservierter Name `.box`, Folge mit Box-Kopie (5.2 hier); neue Datei `stuecke.json` (3.1); 5a: Feld `boxkopie` in `tobibox.medieninfo`; 3 `resume.json`: Übertrag (5.4); 11: Satz „die Box bekommt immer das Original“ ergänzen; 1.6 Wer schreibt welche Datei |
| `docs/protocol/mqtt-v1.md` | 3.9 Auswahl: Feld `kopien`, `bytes`, `auswahl_id`; 3.3 Status `folge.track` (Stück) |
| `docs/protocol/core-interface.md` | 3.8 `Serie`: `art` je Folge; 6.3 Übertrag; 9 Punkt 12 Knöpfe bei Abschnitten |
| `docs/protocol/ha-websocket-v1.md` | 14.2/14.7 Folge-Objekt und Medieninfo: `boxkopie` (Anzeige in HA, 8) |
| `docs/designs/box-software.md` | F6 Knöpfe; Verweis auf dieses Design |
| `docs/designs/spielen-waehrend-sync.md` | 5.2/5.3 Ziel-Schritte mit Kopie |
| `docs/designs/auswahl-je-box.md` | Filter und Größen mit Kopien |

## 8. Anzeige in HA

Klein halten: In der Ansicht einer Folge steht bei einer langen Einzeldatei eine Zeile „Für die Boxen vorbereitet (12 Stücke, 58 MB)“ oder „wird für die Boxen
vorbereitet“ oder bei Fehler „Für die Boxen nicht vorbereitet: <Grund>“. Kein Knopf; „neu erzeugen“ nur über den bestehenden Befehlsweg, falls nötig.

## 9. Messungen und Abnahme

**F3 (ffmpeg in HA):** Im HA-Terminal nicht prüfbar, weil der Schutzmodus der Terminal-App den Zugriff auf den HA-Container sperrt; er bleibt an (Tobias, 07.12.).
Deshalb **E7 (PL):** Die Integration fragt beim Start ihr ffmpeg ab (`-encoders`, `-filters`, `-muxers`) und schreibt das Ergebnis ins Protokoll.
Ohne `libmp3lame`: nur schneiden (4.2, Schritt 3). Ohne `silencedetect` oder `segment`: keine Box-Kopien, Grund in der Anzeige (8).
Die Rechenzeit (Kodieren und Pausensuche für eine 75-min-Datei) wird beim ersten Lauf gemessen und in der Abnahme festgehalten.

**Abnahme an Box 1:**
1. Eine lange Einzeldatei bekommt eine Kopie; HA zeigt „vorbereitet“, auf dem NAS liegt `.box/<folge>/`.
2. Zuhause: Test-Tobie, fehlende Folge mit Kopie → Hörspiel unter 10 s.
3. Hotspot: dasselbe → **unter 30 s**.
4. Übergänge: drei Stückgrenzen anhören, keine hörbare Lücke; Lautstärke wie andere Hörspiele.
5. Zeiger: altes Lesezeichen mitten im Original (z. B. 40 min) → nach dem Umstieg spielt die Box an derselben Stelle weiter (±3 s).
6. Knöpfe nach 6 in beiden Lagen.
7. Original auf der Box ist nach dem Umstieg gelöscht, Platz frei.

## 10. Risiken

| Risiko | Gegenmittel |
|---|---|
| ffmpeg in HA ohne `libmp3lame` | nur schneiden (4.2, Schritt 3); Ziel hält trotzdem |
| Lücken an Stückgrenzen | einmal kodieren, mit `-c copy` schneiden, Schnitt in Pausen (E3); Abnahme 4 |
| Lange Rechenzeit auf dem QNAP für 89 Dateien | Hintergrund, eine Datei zugleich, `nice`, Folgen in Auswahlen zuerst |
| Waisen auf NAS und Box nach Umbenennen, Löschen | Regeln 4.3, Aufräumlauf; Box holt nur, was in `kopien` steht |
| Alte Box ohne `kopien` | holt Original plus `.box`, ignoriert `.box` (5.1) |
| Übertrag rechnet falsch | Abnahme 5; Tests mit Zeigern an Stückgrenzen |
| HA-Bibliothek zeigt `.box` doch an (andere Stelle als `liste_auf_platte`) | Review prüft alle Lesewege von HA |

## 11. Bau (Vorschlag)

- **S0 Verträge** (`dm`, `mqtt`, `ci`, `ws`), nach Resolve.
- **S1 HA:** Schlange `boxkopie`, Schnittstellen, Kodieren, Ablage, Zustand, Aufräumen, Folgen von Änderungen (4), Auswahl mit `kopien` (5.1), Anzeige (8).
- **S2 Box:** Filter (5.1), Bibliothek (5.2), Ziel-Phase (5.3), Übertrag (5.4), Knöpfe (6).
- **S3 Abnahme** (9).

S1 und S2 können parallel laufen, wenn S0 steht.
