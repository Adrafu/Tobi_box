# Auswahl je Box: Design

Rev. 3 · 01.12. · **Angenommen (Tobias, 01.12.)** · Entstehung: `docs/egm/auswahl-je-box/` (Entwurf, drei Goldfisch-Reviews, Resolve Runde 1 bis 3) ·
**Änderung 04.12. (W1 Spielen während des Syncs, Tobias freigegeben, `docs/designs/spielen-waehrend-sync.md`):** Abschnitt 5.3 (Ziel-Phase vor Schritt 1), 5.4 (Ziel gilt als fest), 5.5 (Abbruch für ein Ziel, B9 trifft die Ziel-Phase nicht, Sperre `ziel_fehlt` im Zustand `wartet`).
**Änderung 07.12. (Schneller Start, Paket S0, Tobias freigegeben am 07.12.; `docs/designs/schneller-start.md`):** Abschnitt 5.2 (Eintrag mit `kopien`, Platzplan, `weicht_ab`), 5.3 (Filterzeilen für `.box/`, nur mit `stuecke.json` in der Quellenliste), 5.4 und 5.5 (neue Löscharten `r` und `k` je Folge, zwei Summen, Grenzen R1). Die Stellen sind mit „(07.12., Schneller Start)“ markiert.
**Änderung 09.12. (Start mit Polster, `docs/designs/start-polster.md`, Abschnitt 6.6, Tobias freigegeben am 09.12.):** Abschnitt 5.4, Löschart `r` „ersetztes Original“ gilt auch für Ordner-Folgen (mit Schutz über alle Pfade der Folge). Die Stelle ist mit „(09.12., Start mit Polster)“ markiert.

**Änderung gegenüber Rev. 2:** Entscheidungen G2-1 bis G2-14 aus `resolve.md` „Runde 3“ eingearbeitet (Revision als Unix-Zeit, neue Platzprüfung,
Bestätigung als Obergrenze mit Holen ohne Löschen (O5 neu), O1 und O3 im Text, eine Filterdatei, zwei getrennte Schutzgrenzen, Einzelpunkte). Befunde: `review_goldfisch_rev2.md`.
Grundlage: `docs/egm/auswahl-je-box/concepts_brief.md` (Entscheidungen S1 bis S8 und F1 bis F6),
`review_goldfisch_box.md` (GB-1 bis GB-22), `review_goldfisch_ha.md` (GH-1 bis GH-20), `review_goldfisch_rev2.md` (G2-1 bis G2-14), `resolve.md`
(Entscheidungen R1 bis R4, O1 bis O7 und O5 neu von Tobias, Zuordnung jedes Befunds in den Tabellen dort).

Bezüge: Box-Software `docs/designs/box-software.md` (Baustein Sync), Verträge `docs/data-model.md` (1.6/1.7 Dateien
und Schreibbudget, 3 `resume.json`, 5 `serie.json`), `docs/protocol/mqtt-v1.md` (2 Themenbaum, 3.1 `config`, 3.3 `status`,
3.7 `cmd`, 5 Revision und Listen-ID, 6.2 Discovery, 7 Mosquitto-Rechte), `docs/protocol/ha-websocket-v1.md` (3 Befehle,
14.1 Fähigkeiten, 14.2 Kurzform), `docs/protocol/core-interface.md` (3.6 Sync-Ereignisse, 4 Abläufe, Abbruchgründe),
Altersfilter `docs/designs/altersfilter.md`.
Code: Box `box/src/tobibox/sync.py`, `syncregel.py`, `session.py`, `idle.py`, `ha.py`, `store.py`, `status.py`,
`library.py`, `app.py`, `events.py`; HA `homeassistant/custom_components/tobibox/` `store.py`, `hub.py`, `mqtt.py`,
`media.py`, `bibliothek.py`, `eingang.py`, `websocket_api.py`, `const.py`, `frontend/seiten/bibliothek.js`, `serie.js`,
`geraete.js`.

## 1. Ziel

Die Bibliothek auf dem NAS (`tobibox/medien`, am 01.12. rund 94,7 GB) passt nicht auf die SD-Karte der Box
(59 GB). Künftig holt jede Box nur eine **Auswahl**: alles, worauf ein Tobie zeigt, alles mit Häkchen in HA,
alles bis zu einer Altersgrenze und alles, was in den letzten 30 Tagen neu eingegangen ist. Abgewähltes löscht
die Box beim nächsten Sync, aber nie mehr als 25 % auf einmal ohne Bestätigung aus HA. Lesezeichen und „Gehört“
bleiben erhalten. Reicht der Platz nicht, gilt ein fester Vorrang (höherer Vorrang verdrängt niedrigeren), und HA
zeigt, was fehlt.

**Nicht Ziel:** verschiedene Auswahl je Box (S2), Auswahl je Kind oder Konto, Umcodieren oder Verkleinern von
Dateien, Streaming vom NAS, eine Auswahl an der Box selbst.

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| **Eintrag** | eine Serie im Sinne von `serie.json` (auch ein Einzeltitel ist eine Serie mit einer Folge, `data-model.md` 5); bei einem Folgen-Ziel eine Serie mit einer Liste einzelner Folgen |
| **Auswahl** | die von HA berechnete, geordnete Liste der Einträge, die auf die Boxen sollen; eigenes retained Thema `tobibox/auswahl` (4.5) |
| **Grund** | warum ein Eintrag in der Auswahl ist: `tobie`, `haekchen`, `alter`, `neu`; `immer` wird nicht mehr geschickt (Ohne Überraschung, 04.12.; die Box liest ihn wie `tobie`, P7) |
| **Häkchen** | neues Feld `auf_boxen: true` in `serie.json`, gesetzt in HA (S8), mit Zeitpunkt `auf_boxen_am` (4.6) |
| **Altersgrenze** | eine Zahl 0 bis 18 oder „aus“, gemeinsam für beide Boxen (S2), Einstellung `auswahl_alter` in HA (4.6) |
| **Eintrags-Alter** | wie im Altersfilter: `alter_hand`, sonst kleinster Shop-Wert, sonst keins (`media.py:202-209`) |
| **Neu** | in den letzten **30 Tagen** eingegangen (S4, F1); Messgröße siehe 4.4 |
| **genommen / weggelassen / übersprungen** | von der Box in einem Lauf berechnet: genommen = passt und wird geholt bzw. behalten, weggelassen = passt wegen des Vorrangs nicht. **Übersprungen** = in der Stufe `tobie` weggelassen (Ohne Überraschung, 04.12.: `immer` entfällt), obwohl spätere Einträge genommen wurden (O1, 5.2 Punkt 4); alles ab `weggelassen_ab` ist streng weggelassen (F3) |
| **Verdrängen** | die Box löscht Vorhandenes mit niedrigerem Vorrang (oder Abgewähltes), damit höherer Vorrang Platz hat (R4) |
| **Platz** | `f_bavail × f_frsize` des Medien-Dateisystems (`os.statvfs`), nicht `shutil.disk_usage(...).free` (GB-8) |
| **löschbar** | ein lokaler Ordner, den die Box wirklich löschen darf: nicht die spielende Serie, kein Ordner der Warteschlange (`playlistinfo`), kein `nicht_gefunden`-Ordner (5.2 Punkt 2), kein Ordner einer übersprungenen ungültigen Eintragung (5.1), kein Punkt, `@`, `#`, `$` am Anfang (G2-3) |

## 3. Entscheidungen

### Von Tobias

**Brainstorm (S):** S1 vier Regeln mit „oder“ · S2 beide Boxen gleich · S3 fehlendes Tobie-Ziel sofort holen ·
S4 neu = 30 Tage · S5 Vorrang Tobie > Häkchen > Alter > Neu, HA warnt · S6 Eintrag ohne Alter passt nicht zur
Altersgrenze · S7 Abwählen löscht beim nächsten Sync, Lesezeichen und „Gehört“ bleiben · S8 Häkchen in der
Bibliothek, Altersgrenze in den Einstellungen, nur wer bearbeiten darf.

**Fragen des Entwurfs (F):** F1 neue Folge in alter Serie: ganze Serie 30 Tage „neu“ · F2 Tobie auf eine Folge: nur diese
Folge plus `serie.json` · F3 Platzmangel streng nach Vorrang, keine Lücken füllen · F4 Bibliotheksfilter „neu“ bleibt
14 Tage, Auswahl-Neu 30 Tage · F5 Reicht der Platz erst nach dem Löschen: zuerst Abgewähltes löschen, dann holen ·
F6 Altersgrenze am Anfang aus.

**Resolve Runde 1 (R):**

| Nr. | Entscheidung | Wo im Entwurf |
|---|---|---|
| R1 | Eigenes retained Thema `tobibox/auswahl` mit eigener Revision, nicht in `config.json` | 4.5, 5.1, 7 |
| R2 | Löschgrenze 25 % der Medien-Bytes auf der Box, darüber wartet die Box auf Bestätigung aus HA; HA rechnet erst nach vollständiger Prüfung | 4.3, 5.4, 6 |
| R3 | Häkchen (Befehl 67) `alltag`, Altersgrenze `admin` | 4.6, 6 |
| R4 | Verdrängen: Niedrigerer Vorrang wird gelöscht, wenn Platz für höheren gebraucht wird; unter den Tobies jüngste Zuordnung zuerst | 4.1, 5.2 |

**Resolve Runde 2 und 3 (O, G2):** O1 bis O7 siehe Abschnitt 11 (O5 in Runde 3 **neu** entschieden: Bestätigung als Obergrenze, Holen ohne Löschen
beim Warten). Die 14 Entscheidungen G2-1 bis G2-14 (Runde 3, überwiegend PL, nur O5 von Tobias) stehen in `resolve.md` und sind an den Stellen 4.4, 4.5, 4.6, 5.1 bis 5.6, 7 und 8 eingearbeitet.

### Festlegungen der Projektleitung (PL) in diesem Entwurf

| Nr. | Festlegung | Begründung |
|---|---|---|
| P1 | **HA berechnet die Auswahl, die Box setzt sie um.** | Nur HA kennt Häkchen, Alter, Eingang und Größen; die Box kennt nur ID, Name, Typ, Folgen (`events.py:34-48`). |
| P2 | **Transport über das eigene Thema `tobibox/auswahl`** (R1), nicht über `config.json` und nicht über eine NAS-Datei. | Die Revision der Konfiguration behält ihre Bedeutung „ein Mensch hat etwas geändert“; Stände-Rotation, Export, Konfliktschutz und die 256-KiB-Grenze der Zuordnungen bleiben unberührt (GB-5, GH-1, GH-2, GH-4, GH-6). |
| P3 | **HA ordnet, die Box rechnet den Platz** mit den echten Größen aus ihrem `--list-only`-Lauf (5.2). Die `bytes` von HA dienen der Anzeige. | Den Platz und die echten Größen kennt nur die Box; verschieden große Karten brauchen keine Rechnung je Box in HA (GB-8). |
| P4 | **Entfällt (Ohne Überraschung, 04.12.).** Die Überraschungs-Serie kommt nicht mehr auf die Auswahl; HA schickt keinen Grund `immer` mehr. Der Fehler `ueberraschung_ungueltig` entfällt. | Früher der Rückfall bei fehlendem Ziel (`session.py:405-436`); ersetzt durch Ü1 und Ü2 (`docs/designs/ohne-ueberraschung.md`). |
| P5 | **Körnung Eintrag**; ein Folgen-Ziel holt nur die Folge plus `serie.json` (F2). Mehrere Folgen derselben Serie stehen als **eine** Liste `folgen` in einem Eintrag. | Spart Platz, vermeidet doppelte `serie.json` (GH-12). |
| P6 | **Abwählen löscht die Box selbst**, nach den Regeln in 5.3 und 5.4: nur ganze Ordner bzw. Folgen, nie die spielende Serie, ohne rsync-`--delete-excluded`. | Eigener, getesteter Code ist klarer; die spielende Datei bleibt geschützt (`sync.py:453-464`). |
| P7 | **Ohne je eine Auswahl gesehen zu haben, verhält sich die Box wie bisher** (spiegelt alles, mit Platzprüfung und 20-%-Schutz; Schneller Start, 07.12., P35: `.box/` schließt der Filter im Spiegelmodus ganz aus, die Box holt nur Originale). **Hat sie einmal eine Auswahl umgesetzt, behält sie deren Stand**, auch wenn das Thema fehlt oder leer ist (GB-20, GH-5). | Eine ältere HA-Integration oder ein Rückschritt darf die Box nicht in den Spiegelmodus kippen. |
| P8 | **Ungültige Auswahl löscht nie und überschreibt nie den gespeicherten Stand** (G2-4). Eine Nachricht ohne gültigen Eintrag (oder mit mehr als 1 % und mindestens 3 ungültigen, 5.1) wird verworfen, die Box meldet `auswahl_ungueltig` und arbeitet mit dem **gespeicherten** Stand weiter (P7); hat sie nie einen gespeichert, holt sie nichts und löscht nichts. Eine gültige, aber drastisch kleinere Auswahl fängt die Löschgrenze (R2, 5.4) ab. | Ersetzt für das Abwählen den alten 20-%-Schutz. |
| P9 | **HA rechnet nur auf vollständiger Grundlage** und entfernt Einträge vorsichtig (4.3). | Eine unvollständige Prüfung darf keine kleine, gültige Auswahl erzeugen (GH-3). |

## 4. Die Auswahl (HA)

### 4.1 Regeln, Vorrang, Reihenfolge

HA bildet die Auswahl so, in dieser Reihenfolge (S5, P4):

1. (entfällt, Ohne Überraschung, 04.12.) Stufe `immer`: die Überraschungs-Serie kommt nicht mehr auf die Auswahl. Die Nummern bleiben, damit die Verweise auf „Punkt 4“ stimmen.
2. `tobie`: jedes Ziel einer Zuordnung in `config.json` (`ziel.typ` `serie` → der ganze Eintrag; `folge` → nur diese Folge,
   P5). Aktionen haben kein `serie` und fallen weg; gesperrte Tobies stehen nicht in `zuordnungen` (GH-19).
3. `haekchen`: jeder Eintrag mit `auf_boxen: true`.
4. `alter`: jeder Eintrag mit Eintrags-Alter ≤ Altersgrenze (nur wenn die Grenze nicht „aus“ ist; ohne Eintrags-Alter
   passt er nicht, S6).
5. `neu`: jeder Eintrag, der in den letzten 30 Tagen eingegangen ist (4.4).

**Doppelte:** Schlüssel ist die Serie. Ein Eintrag, den mehrere Regeln treffen, steht nur einmal, an der Stelle seines
stärksten Grunds. **Gemischter Fall:** Ist von einer Serie nur eine Folge als Tobie-Ziel gewählt, aber die ganze Serie
über eine schwächere Regel, zerfällt sie in zwei Einträge: den Folgen-Teil (`folgen`, Grund `tobie`) an der Stelle `tobie` und die ganze Serie (ohne Folgen-Liste) an der Stelle der
schwächeren Regel. Das Folgen-Ziel rutscht die ganze Serie also nicht nach vorn (GH-12). Die Box zählt im Platzschritt nur, was frühere Einträge
nicht schon gezählt haben (5.2).

**Reihenfolge innerhalb einer Stufe** (stabil; neue Einträge verdrängen nichts, was schon auf der Box ist, außer bei `neu`, GH-11; O2):

| Stufe | Reihenfolge |
|---|---|
| `tobie` | **jüngste Zuordnung zuerst** (`angelegt_am` der Zuordnung absteigend, R4); Zuordnungen ohne `angelegt_am` zuletzt, dann nach Kennung |
| `haekchen` | nach `auf_boxen_am` aufsteigend (ältere zuerst), dann nach Serien-ID (O2: ältere zuerst) |
| `alter` | nach `angelegt_am` der Serie aufsteigend, dann nach Serien-ID (O2: ältere zuerst) |
| `neu` | nach Eingang absteigend (neueste zuerst) |

### 4.2 Größe

HA zeigt die Größe nur an (P3). Quelle: `folgen_objekte[].groesse_bytes` (`media.py:569-575`, `:738-766`, Zwischenspeicher der
Prüfung). Größe eines Eintrags = Summe seiner Folgen mit `vorhanden = true` (fehlende zählen 0, `media.py:312-314`) plus
4 KiB für `serie.json`; bei Folgen-Ordnern 4 KiB je Track zusätzlich (`tracks × 4 KiB`, HA kennt keine Größe je Datei).
Nicht-Audio-Beilagen fehlen in der Zahl. Es ist eine Schätzung; die Box rechnet mit echten Größen (5.2).

### 4.3 Wann HA rechnet, und wann nicht

**Auslöser** (alle über **einen** Aufruf `hub.auswahl_neu_berechnen()`, GH-7): jede Änderung der Konfiguration (Zuordnungen:
`zuordnung/set` und `/remove`, Lernmodus, Warteschlange, Verschieben und Zusammenführen), jedes `serien_geaendert`
(Einsortieren, Serie anlegen oder löschen, Folge löschen, Papierkorb zurückholen, `medien/pruefen`, Online-Lauf und
Zurücknehmen), Häkchen, Altersgrenze, `alter_hand`, jede Prüfung, der Start von HA und **einmal täglich** (damit `neu`
nach 30 Tagen ausläuft). Nach einer Änderung der Konfiguration rechnet HA sofort (damit ein neu zugeordneter Tobie schnell
geholt wird, S3); Änderungen der Bibliothek werden etwa 5 s gebündelt. In den Zuständen `leer_neu` und `export_neuer`
(`store.py:567`) tut die Berechnung still nichts.

**Voraussetzungen und Schutz (R2, P9, GH-3):**
1. Keine Berechnung, solange `geprueft_am` fehlt oder der Zustand des Speichers nicht `ok` ist (nach dem Start von HA, bei
   nicht eingebundener Freigabe).
2. **Hinzufügen** wirkt sofort. **Entfernen** eines Eintrags, weil er in der Bibliothek fehlt, erst wenn er in **zwei
   Prüfungen in Folge** fehlt. Sichere Gründe wirken sofort: Papierkorb, Zusammenführen, Verschieben, Löschen durch HA selbst.
   Entfernen, weil eine Regel nicht mehr zutrifft (Häkchen weg, Altersgrenze gesenkt), wirkt sofort.
3. Eine Prüfung mit unlesbaren Ordnern (`OSError`, `media.py:836-840`) oder ohne erreichbare Freigabe ändert die Auswahl nicht; Einträge aus
   solchen Ordnern bleiben.
4. Die Zähler „fehlt in Prüfung n“ stehen im HA-Speicher (4.6), nicht im Thema.

**Revision nur bei echter Änderung** (GH-1): Verglichen werden Reihenfolge, Serien, Gründe und Folgen; kein Zeitstempel im Vergleich. Der **Wert** der Revision ist die Unix-Zeit (4.5, G2-1).
`bytes` zählt nur, wenn es sich um mehr als 1 % **gegenüber dem zuletzt veröffentlichten Wert** ändert (der Mutator behält
sonst den alten Wert). Test: zweimal hintereinander rechnen ergibt eine Revision.

**Kürzen:** Siehe 4.5 (Budget). Die Löschschwelle von HA aus (GH-3 Punkt 4) entfällt; die Box schützt (5.4).

### 4.4 „Neu eingegangen“

Heute gibt es `angelegt_am` je **Serie** (`data-model.md` 5; gesetzt beim Anlegen in `eingang.py:1210`, bei Fund eines Ordners ohne
`serie.json` in `media.py:965` und bei `serie/create`, `media.py:1216`). Eine neue Folge in einer vorhandenen Serie hinterlässt kein
Datum; sie wird in `eingang.py:1254-1272` eingetragen (GH-13).

- Neues Feld `folgen_info.<folge>.eingang_am` (ISO-Zeit). **Setzstellen:** (a) `eingang.py:1254-1272` (neue Folge in neuer
  und bestehender Serie), (b) Prüfung, die eine von Hand abgelegte Datei als `neue` Folge aufnimmt (`media.py:977-981`): `jetzt`
  (ein Mensch hat sie eben gebracht, wie bei einem Ordner ohne `serie.json`). Bestehende Folgen bekommen keins (gelten als alt).
- Ein Wert, der kein gültiger ISO-String ist, gilt als fehlend (`_bereinige_info`, `media.py:221-235`, prüft das ergänzen).
- Ein Eintrag ist `neu`, wenn `angelegt_am` oder irgendein `eingang_am` seiner Folgen **jünger als 30 Tage und nicht vor `neu_ab`** liegt (F1: ganze Serie; O3). Die HA-Uhr ist ein Parameter der reinen Funktion (Tests).
- **Stichtag `neu_ab` (O3, G2-8):** Feld `neu_ab` (ISO-Zeit) in der HA-Datei `auswahl.json` (4.6). HA setzt es **bei der ersten Berechnung einer Auswahl** (= Zeitpunkt der Freigabe) und ändert es danach nie. Was vor `neu_ab`
  angelegt oder eingegangen ist, gilt nie als `neu` (es kann über die anderen Regeln trotzdem in der Auswahl stehen). Vor dem ersten Sync die Verteilung von `angelegt_am` am NAS prüfen (Teil von AW5).
- **Verschieben, Zusammenführen, Papierkorb:** `eingang_am` wandert mit (`deepcopy`, `media.py:1460`, `:1555`, `:1744`); die Ziel-Serie gilt
  dann als neu. Das ist gewollt.
- Der Bibliotheksfilter „neu“ bleibt bei 14 Tagen (`const.py:131`, F4); die Auswahl nutzt `AUSWAHL_NEU_TAGE = 30`. In der Oberfläche heißt die
  Plakette „Auf Box: neu“, nicht „Neu“ (6).
- Damit gilt zur Einführung nicht fast jede Serie als neu, obwohl die Bibliothek erst im November in HA kam: nur was nach `neu_ab` eingeht, wird `neu` (O3).

### 4.5 Thema `tobibox/auswahl` (R1)

Retained, QoS 1, HA schreibt, Boxen lesen. Kompaktes JSON (UTF-8, ohne `ensure_ascii`):

```json
{
  "v": 1,
  "revision": 1764547200,
  "liste_id": "…",
  "auswahl_id": "9c1f…",
  "gekuerzt": false,
  "eintraege": [
    { "serie": "5e1a0c7d9b31", "ordner": "test-serie",    "grund": "tobie", "bytes": 734003200 },
    { "serie": "8c21d5e9a0b7", "ordner": "irgendwas",     "grund": "tobie", "bytes": 41943040,
      "folgen": ["folge-03.mp3", "folge-07.mp3"] },
    { "serie": "7b3f2a6e8c14", "ordner": "lange-serie",   "grund": "neu",   "bytes": 2147483648 }
  ]
}
```

- **Revision (G2-1)** ist die **Unix-Zeit in Sekunden** der Veröffentlichung, mindestens die zuletzt veröffentlichte Revision + 1 (`revision = max(jetzt_s, letzte + 1)`). Sie wird nur bei echter Änderung neu vergeben (4.3). Sie überlebt den Verlust von
  `auswahl.json` in HA, weil sie aus der Uhr kommt und nicht aus einem Zähler. **`liste_id`** ist die der Konfiguration; die Regel
  der Box ist die von `mqtt-v1.md` 5.2 (Revision und Listen-ID): gleiche `liste_id` und Revision kleiner oder gleich dem gespeicherten Stand wird nicht angenommen. **Klargestellt (AW1, PL 01.12.):** Gleiche Revision ist derselbe Stand (still, keine Meldung); nur eine kleinere Revision erzeugt `auswahl_abgelehnt`. Die `liste_id` wird mit der der aktuellen Konfiguration verglichen. Die Box setzt eine Auswahl nur um, wenn ihre `liste_id` der der
  Konfiguration entspricht.
- **Abgelehnt (G2-1):** Lehnt die Box eine Auswahl ab, erzeugt sie das Ereignis `auswahl_abgelehnt` mit Grund `revision_zu_niedrig` oder `liste_id_fremd` und schreibt es in den Status (5.6). Bei **fremder `liste_id`** bleibt der alte Stand in Kraft
  (nichts aus der neuen Nachricht wird geholt oder gelöscht), und der Status zeigt „Auswahl wartet auf passende Konfiguration“; sobald Konfiguration und Auswahl dieselbe `liste_id` haben (zum Beispiel nach „Liste neu ausrollen“), setzt die Box die Auswahl um. **`auswahl_id`** ist ein Hash über Reihenfolge, Serien, Gründe, Ordner und Folgen (ohne `bytes`);
  Box und HA erkennen damit Gleichheit.
- **Reihenfolge = Vorrang.** `ordner` ist der relative Ordnername auf dem NAS (kann von der ID abweichen, `data-model.md` 5). `folgen` nur bei
  Folgen-Zielen. `ordner` und `folgen` sind **Dateinamen, keine Muster**.
- **Größe:** höchstens **256 KiB** je Nachricht (neue Ausnahme in `mqtt-v1.md` 1, eigene Prüfung auf der Box, getrennt von `MAX_KONFIG`
  und `tobibox/config`). HA misst die tatsächlich veröffentlichten (kompakten) Bytes und **kürzt am Ende der Reihenfolge**
  (niedrigster Vorrang), setzt `gekuerzt: true` und warnt in der HA-Oberfläche („Auswahl gekürzt“). **`gekuerzt` setzt HA auch, wenn es Namen weglässt** (ungültiges UTF-8, s. u.; G2-5). Die Box behandelt bei `gekuerzt: true` lokale Ordner,
  die nicht in der Liste stehen, als **Weggelassenes**, nicht als Abgewähltes (5.2 Punkt 5). Die Zahl der Einträge ist durch die Bytes begrenzt,
  nicht durch eine feste Zahl (bei rund 150 Bytes je Eintrag etwa 1 700). `konfig_zu_gross` darf nie von der Auswahl ausgelöst
  werden, weil sie nicht in `config.json` steht.
- **Namen, die JSON nicht trägt** (ungültiges UTF-8, `surrogateescape`) lässt HA weg, meldet es und setzt `gekuerzt: true` (G2-5).
- **Prüfung getrennt von `config`:** `validiere_konfig` und `pruefe_konfig` kennen die Auswahl nicht; ein Fehler darin kann die Zuordnungen nicht verwerfen (GB-6). Die Box
  parst sie mit einer eigenen Funktion `parse_auswahl` (5.1).
- **Mosquitto (`mqtt-v1.md` 7):** Das Konto jeder Box darf `tobibox/auswahl` **lesen**, nie schreiben; die HA-Integration darf schreiben. Die Zeile in `pattern`
  und die Leserechte (`mqtt-v1.md` Kopf, Änderung 09.11.) werden ergänzt; Installationsskript und Beispielkonfiguration nachziehen.
- **Nicht im Export:** Die Auswahl wird nie exportiert und nie aus einer Datei gelesen (`konfig/aus_export`, `liste/neu_ausrollen`
  rechnen sie neu, GH-5).

### 4.6 `auf_boxen`, `auswahl_alter` und der HA-Speicher

**`auf_boxen` (GH-14):** Felder `auf_boxen` (bool) und `auf_boxen_am` (ISO) in `Serie` (`media.py:106-130`), in `bekannt` (`media.py:248-250`) und `to_json`;
ungültiger Wert gilt als fehlend (wie `alter_hand`). **Zusammenführen:** hat Quelle oder Ziel ein Häkchen, hat es das Ziel (mit dem älteren `auf_boxen_am`). **Papierkorb:** das Häkchen
geht mit (`media.py:1584`) und kommt zurück. **Überraschungs-Serie:** Der Fehler `ueberraschung_immer` entfällt (Ohne Überraschung, 04.12.). Die alte Überraschungs-Serie ist bis zu ihrer Löschung (Ü3) eine Serie wie jede andere; das Häkchen ist erlaubt.
Befehl 67 `tobibox/serie/auf_boxen_setzen` (Recht `alltag`, R3): Eingaben `serie_id`, `auf_boxen` (bool); Fehler `serie_nicht_gefunden` (`ueberraschung_immer` entfällt, Ohne Überraschung, 04.12.); idempotent; Antwort
Kurzform der Serie (wie Befehl 66, `media.py:1101-1120`); Mengenschutz für `alltag` über `schutz.py` wie bei anderen Massenbefehlen. Er ändert die Auswahl, nicht die Konfiguration.

**`auswahl_alter` (GH-8, R3):** Wert 0 bis 18 (Eintrags-Alter, `media.py:200`) oder `null` = aus (F6); Recht **`admin`** (wie `lesezeichen_tage`, `hub.py:1039-1040`). Speicherort: **nicht**
in `config.json`, sondern in der HA-eigenen Datei **`auswahl.json`** im Datenordner der Integration (P2): `auswahl_alter`, die letzte veröffentlichte Revision (Untergrenze für `max(jetzt_s, letzte + 1)`, 4.5), `liste_id`-Bezug, zuletzt veröffentlichte Auswahl
(für den 1-%-Vergleich), der Stichtag `neu_ab` (4.4) und die Zähler „fehlt in Prüfung“ (4.3). Die nächste Revision bleibt wegen der Uhr höher als die der Box.
**(Runde 4, Tobias 02.12., CH-1; ersetzt die frühere Aussage, ein Verlust der Datei betreffe die Altersgrenze nicht und setze nur `neu_ab` auf heute:)** Die Datei wird atomar mit `.bak` geschrieben. Ist sie kaputt, liest HA die `.bak`. Fehlen beide, obwohl schon einmal eine Auswahl veröffentlicht wurde (zurückgehaltene Nachricht auf `tobibox/auswahl` oder Box-Status mit Revision > 0), ist die Auswahl **gesperrt**: HA rechnet und veröffentlicht nichts, protokolliert einen ERROR, und die Boxen behalten ihren Stand. Die Sperre steht nicht in der Datei, sie ergibt sich beim Laden. Aufheben kann sie nur ein Admin, indem er die Altersgrenze neu setzt (`einstellungen/set`, `auswahl_alter`); dabei wird `neu_ab` = jetzt − 30 Tage, und die Altersgrenze ist dann wieder ein bewusst gesetzter Wert. Die Seite liest den Zustand aus dem Feld `auswahl.gesperrt` (`einstellungen/get`, Thema `auswahl`).
Folge: nicht im Export und nicht in früheren Ständen; ein Konfliktschutz mit `erwartet_revision` ist für die Altersgrenze nicht nötig
(GH-6 entfällt, weil die Konfigurations-Revision sich nicht ändert). `einstellungen/get` und `einstellungen/set` reichen den Wert durch (Schema `websocket_api.py:786-796`). Das Blatt „Alter festlegen“
bietet 0 bis 12 an (`serie.js:565`); die Altersgrenze erlaubt 0 bis 18.

## 5. Die Box

### 5.1 Auswahl lesen, prüfen, speichern, zusammenfassen

- **Lesen:** `ha.py` abonniert `tobibox/auswahl` (eigene Größenprüfung, 256 KiB). Neue Revision nach der Regel `mqtt-v1.md` 5.2 (gleiche Revision: still, kleinere: `auswahl_abgelehnt`; die `liste_id` wird mit der der **aktuellen Konfiguration** verglichen, AW1, PL 01.12.); wird eine Nachricht wegen zu niedriger Revision oder fremder `liste_id` nicht angenommen, entsteht das Ereignis
  `auswahl_abgelehnt` (4.5, G2-1). Eine leere oder fehlende Nachricht ändert nichts (P7). Die Auswahl und der Stand ihrer Umsetzung liegen in `var/auswahl.json` (Rechte 600, atomar geschrieben, `data-model.md` 1.6, nur bei Annahme, Sync-Ende und
  Warten auf Bestätigung, 1.7). Dort stehen auch die gespeicherte Bestätigung (5.4), das Löschprotokoll der letzten 24 Stunden (5.4) und die Sperre je Revision (5.5). Beim Start liest die Box die Datei, auch ohne Netz.
- **Prüfen (`parse_auswahl`, nicht in `validiere_konfig`, GB-6):** Ergebnis „gültig / ungültig / fehlt“. Einzelne ungültige Einträge werden übersprungen und gemeldet. **Übersprungene ungültige Einträge schützen ihren lokalen Ordner wie
  `nicht_gefunden`** (nicht löschen, was zu einem lokalen Ordner gleichen Namens passt; G2-4 b). Sind **mehr als 1 %** der Einträge ungültig **und mindestens 3**, gilt die ganze Nachricht als ungültig. Ebenso, wenn gar kein gültiger Eintrag bleibt.
  **Eine ungültige Nachricht überschreibt nie den gespeicherten Stand** (G2-4 a, P8): Die Box verwirft sie, arbeitet mit dem gespeicherten Stand weiter und meldet `auswahl_ungueltig` zusätzlich (5.6).
  `ordner` ist gültig, wenn: nichtleer, höchstens 255 Bytes, kein `/`, kein `\`, nicht `.` oder `..`, kein Steuerzeichen, kein `.`, `@`, `#`, `$` oder `_` am Anfang, nicht `eingang`
  (ohne Rücksicht auf Groß/Klein; `library.py:174`, `sync.py:88`). Dasselbe gilt für `folgen` (Dateiname ohne `/` und `\`). Das schützt auch gegen `../` beim Löschen.
- **Zusammenfassen je `ordner` (GB-11):** „ganz“ gewinnt, sonst Vereinigung der Folgen; doppelte `ordner` zählen einmal.
- **Namen:** Alle Namen werden **unverändert** verglichen (kein `casefold`, keine Normalisierung; rsync vergleicht genau). Jeder Name im Filter geht durch `_maskiere` (`sync.py:181-183`), das `*`, `?`, `[` und `\` maskiert
  (Probe: `a[1]*` ohne Maskieren wird nicht übertragen).

### 5.2 Plan: Größen, Platz, genommen und weggelassen

1. **Quelle prüfen:** der vorhandene Lauf `--list-only -r` (`sync.py:369`) liefert **echte Größen je Datei**; daraus bestimmt die Box Größe und Zahl der Dateien je Ordner und je Folge (Unterordner eines Folgen-Ordners zählen mit). Sie ignoriert
   die `bytes` von HA (GB-8). Dieser Lauf läuft **ohne Auswahl-Regeln** (nur `AUSSCHLUESSE`), damit er auch die Größen nicht ausgewählter Ordner sieht (G2-9). Für das Ausgabeformat (Tausendertrennzeichen, Ordner-Zeilen, Namen mit Leerzeichen
   und Escapes; heute prüft `sync.py:372` nur auf `-` am Zeilenanfang) gibt es einen eigenen Parser mit Tests am Probebaum aus dem Box-Review (G2-14).
2. **Nicht gefunden (GB-9):** Fehlt ein Ordner der Auswahl auf der Quelle, bekommt er den Grund `nicht_gefunden`: er kommt nicht in den Filter, zählt als weggelassen (mit Grund) und für das Aufräumen als **genommen**
   (nichts löschen, was das NAS gerade nicht liefert). Ein ausgewähltes Folgen-Ziel, dessen Folge fehlt, wird ebenso behandelt.
3. **Platz:** `frei` = `os.statvfs(...).f_bavail × f_frsize` (GB-8). `lokal_i` = was von Eintrag i schon lokal liegt (Größe der Dateien; `max(0, soll_i − lokal_i)` für den Bedarf, GB-8 c).
   Dateien in `.rsync-partial` und `.rsync-tmp` zählen als belegt, solange sie nicht entfernt sind (5.3 Schritt 0, GB-16).
   **Nicht löschbar** sind die spielende Serie, alle Ordner der Warteschlange (`playlistinfo`) und `nicht_gefunden`-Ordner (Begriff „löschbar“, 2; G2-3). Die spielende Serie und die Ordner der Warteschlange fallen aus **Kapazität und Summe**
   (Punkt 4) heraus; ihr Platz steckt schon nicht in `frei`, es wird nichts abgezogen (G2-11).
4. **Verdrängen (R4, O1, F3):** Die Box geht die Liste **der Reihe nach** durch und nimmt Eintrag i, solange `Summe(soll der genommenen Einträge) + reserve ≤ Kapazität`.
   **Kapazität** = `frei` + die lokale Größe aller **löschbaren** Ordner (G2-3). Das heißt: Was einen höheren Vorrang hat, verdrängt
   Niedrigeres, auch Abgewähltes und früher Weggelassenes.
   - **Stufe `tobie` (O1; `immer` entfällt, Ohne Überraschung, 04.12.):** Passt ein Eintrag nicht, wird er **übersprungen** (Position merken) und die Box prüft den nächsten; kleinere spätere Tobie-Ziele werden also trotzdem genommen.
     `kein_platz` kommt nur aus der Platzrechnung (5.6).
   - **Ab Stufe `haekchen` streng (F3):** Der erste Eintrag, der nicht passt, und **alle danach** werden weggelassen; keine Lücken mit kleineren späteren Einträgen. Seine Position ist `weggelassen_ab`.
   Ein Eintrag, der Dateien enthält, die ein früherer Eintrag schon zählt (gemischter Fall, P5), zählt nur den Rest.
5. **Löschliste (nur löschbare Ordner):** (a) **Abgewähltes** (lokale Ordner und Folgen, die nicht in den genommenen Einträgen stehen und nicht `nicht_gefunden`-Einträge oder geschützte ungültige Einträge sind, 5.1) wird immer gelöscht,
   **außer bei `gekuerzt: true`** (4.5): Dann gilt jeder lokale Ordner, der nicht in der Liste steht, als Weggelassenes, nicht als Abgewähltes (G2-5); (b) **Weggelassenes**, das schon da ist (auch übersprungene Einträge), nur so viel, wie
   für den Bedarf der genommenen Einträge nötig ist, in der Reihenfolge niedrigster Vorrang zuerst, größte zuerst. Ein weggelassener Eintrag, den der Platz nicht verdrängt, bleibt liegen.
6. **`fehlt_mb`** = Summe der Größen der weggelassenen Einträge (Platz, der zusätzlich nötig wäre, damit alles passt); übersprungene Einträge zählen mit.
7. **Löschgrenzen (R2, G2-10):** die Summe der Bytes der Löschliste (a und b) wird gegen die Grenzen von 5.4 gehalten.

**Box-Kopien im Plan (07.12., Schneller Start; `schneller-start.md` 5.1, 5.3, P5, P6; additiv):** Ein Eintrag kennt das optionale Feld `kopien` (`mqtt-v1.md`, 3.9). `_schluessel_eintrag` rechnet je Folge mit Kopie **nur die Stücke** (`.box/<folge>/…` laut `stuecke.json`, nie das Original, nie fremde Kopien); Der Plan rechnet mit den **Größen aus dem `--list-only`-Lauf** (`quelle.dateien`, wie für alle Dateien; nur die Stücke, nie das Original); die `bytes` von HA bleiben reine Anzeige. Die lokale `stuecke.json` dient **nur** der Prüfung „vollständig“ (P38, P50). `weicht_ab` zählt eine Folge mit **vollständiger** Kopie als vorhanden (das ersetzte Original fehlt dann nicht). **Spitzenbedarf beim Umstieg:** Die Kopie (etwa 40 % des Originals) muss zusätzlich passen; passt sie nicht, bleibt das Original und die Folge wartet auf Platz wie heute. `kopien` ist bei mehreren Einträgen mit gleichem `ordner` die Vereinigung (`fasse_zusammen`).

### 5.3 Ablauf

0. **Vorarbeit:** liegen gebliebene `.loeschen-*` und `.rsync-tmp` entfernen. In `.rsync-partial` (flach: Teildateien liegen nach **Dateiname** in einem Ordner) entfernt die Box Teildateien, deren Dateiname zu **keinem Namen in der Vereinigung aller
   genommenen Dateinamen** passt; bei gleichen Namen verschiedener Serien darf die Wiederaufnahme verloren gehen (G2-12, GB-15, GB-16). Teildateien **älter als 3 Tage** entfernt die Box **nur bei `zeit_ok`**; ohne `zeit_ok` wird das Alter nicht geprüft
   und nichts nach Alter entfernt (G2-13).
0a. **Ziel-Phase (W1, 04.12.; Ablauf in `spielen-waehrend-sync.md` 5.1 und 5.2):** Hat `app` ein offenes Ziel, läuft vor Schritt 1 die Ziel-Phase. Sie holt nur die Schritte des Ziels mit `var/ziel.filter` (Regeln (1) bis (3) wie `var/auswahl.filter`, dann nur die Includes des Schritts, dann `- *`), **ohne `--delete`**. Vor jedem Schritt prüft sie den Platz; reicht er nicht, endet das Ziel mit `kein_platz`, und der Hauptteil schafft nach 5.2 bis 5.4 Platz. Z0 (Liste des Ziel-Ordners) schreibt `var/teilfolgen.json` (`spielen-waehrend-sync.md` 5.3).
   **Modus am Auslöser:** Bei `ziel_fehlt` läuft **nur** die Ziel-Phase, außer der Hauptteil wäre ohnehin dran (Revision nicht fertig, nicht im Zustand `wartet`, normale Regel erfüllt). Bei anderen Auslösern (Takt, Netz wieder da, Auswahl neu, Bestätigung) mit offenem Ziel: erst die Ziel-Phase nach der Ziel-Regel, dann der volle Hauptteil, wenn die normale Regel gilt.
   **Vor Schritt 1** prüft der Hauptteil die **normale** Regel neu. Gilt sie nicht, endet der Lauf mit `SyncFertig(neu=…)`.
1. Auswahl prüfen und zusammenfassen (5.1), Quelle prüfen und Plan rechnen (5.2); Löschgrenzen (5.4).
2. **Trockenlauf, Platzprüfung und Löschen vor dem Holen nur wenn nötig (F5, GB-4, G2-2, G2-3):**
   - Der Trockenlauf läuft mit denselben Filtern wie der echte Lauf (`sync.py:378-398`; die Filterdatei wird dafür neu geschrieben, Schritt 3). **Die alte Platzprüfung des Trockenlaufs (`sync.py:397`) entfällt im Auswahl-Modus.**
   - **Neue Prüfung vor dem Löschen:** Abbruch mit `kein_platz` **ohne Löschen**, wenn `Trockenlauf-Bytes > frei + geplantes Löschen − Reserve + Toleranz` (Reserve = `reserve_mb`; „geplantes Löschen“ = Bytes der Löschliste, soweit für den Bedarf nötig;
     Toleranz = max(2 % der berechneten Bytes, 200 MB)). Kleinere Abweichungen werden nur ins Log geschrieben (Trockenlauf-Bytes und `max(0, soll − lokal)` stimmen praktisch nie genau überein).
   - **Vorab-Löschen:** Reicht `frei` nicht für den Bedarf der genommenen Einträge plus Reserve, löscht die Box vorab so viel aus der Löschliste, wie nötig ist (Abgewähltes zuerst, dann Weggelassenes in der Reihenfolge von 5.2 Punkt 5). Das geschieht erst nach
     erfolgreicher Quellprüfung (die Quelle war erreichbar) und nach dem Trockenlauf. Es nutzt **denselben Schutz** wie das Aufräumen (Schritt 4: Umbenennen, `currentsong` und `playlistinfo` direkt vor jedem Ordner).
   - **Danach `frei` neu lesen** und vor dem Holen **streng** prüfen: `frei ≥ Trockenlauf-Bytes + Reserve`, ohne Toleranz. Reicht es nicht (etwa weil ein Ordner geschützt blieb), endet der Lauf mit `kein_platz` **vor** dem Holen, nicht mit einem vollgelaufenen rsync (das schon Gelöschte war ohnehin zum Löschen bestimmt).
   - Im Zustand `wartet` (5.4) wird nicht vorab gelöscht, bis die Bestätigung da ist.
3. **Holen:** ein rsync wie heute (`sync.py:475-504`, `--partial-dir`), aber der **ganze Filter** steht in **einer** Datei `var/auswahl.filter` (`--include-from`, Rechte 600, atomar geschrieben, GB-17). **Reihenfolge der Regeln (GB-1, GB-2, G2-9):**
   (1) Ausnahme für die spielende Datei, (2) `AUSSCHLUESSE`, (3) `NIE_AUF_DIE_BOX`, (4) Includes der Auswahl, (5) als **letzte Regel `- *`** (gleich `--exclude=*`, nicht `/*`: nur so bleiben Geschwister-Folgen und Folgen-Ordner eines
   Folgen-Ziels draußen). Alle Regeln (1) bis (5) stehen in dieser Reihenfolge in der Datei; **`befehl()` hängt im Auswahl-Modus keine eigenen `--exclude` mehr an** (sonst stünden die Includes vor den Ausschlüssen, und rsync nimmt die erste passende Regel).
   Die Datei wird vor **jedem** rsync neu geschrieben (Trockenlauf und echter Lauf: Zeile (1) kann sich dazwischen ändern, `sync.py:494-496`). Includes: je ganzem Eintrag `+ /<ordner>/` und `+ /<ordner>/***`; je Folgen-Ziel
   `+ /<ordner>/`, `+ /<ordner>/serie.json`, `+ /<ordner>/<folge>` (bei Folgen-Ordnern zusätzlich `+ /<ordner>/<folge>/***`).
   `--delete` bleibt und wirkt nur innerhalb der eingeschlossenen Ordner (nicht Ausgeschlossenes ist vor `--delete` geschützt, ohne `--delete-excluded`). **rsync-Schutz** (die zweite der zwei Schutzgrenzen, 5.4): der 20-%-Schutz zählt **Dateien in den eingeschlossenen Ordnern**
   (Nenner, GB-18); greift er (`zu_viele_loeschungen`), meldet die Box „wartet auf Bestätigung“ mit Grund `rsync` (5.4), statt für immer zu blockieren.
   **Beim Warten (O5 neu)** enthält die Datei nur die Includes der Ziele aus der Stufe `tobie`, die **ohne Löschen** passen (5.4); `immer` entfällt (Ohne Überraschung, 04.12.).
3a. **Filterzeilen für Box-Kopien (07.12., Schneller Start, `schneller-start.md` 5.2, P3, P29):** Eine gemeinsame Hilfe (`kopie_regeln(ordner, kopien)`) liefert die Zeilen für den Filter des Hauptteils **und** der Ziel-Phase. Sie gelten **nur für Folgen**, deren `stuecke.json` in der Quellenliste des Laufs steht (`quelle.dateien`); für jede andere Folge gilt das Original wie ohne `kopien`. Reihenfolge je Serien-Ordner, **nach** den festen Ausschlüssen (2, 3) und **vor** den Includes der Serie (4): `- /<ordner>/<folge>` (Original nicht holen), `+ /<ordner>/.box/`, `+ /<ordner>/.box/<folge>/***`, dann immer `- /<ordner>/.box/***` (fremde, halbe und `@`-Kopien nie holen), dann die Includes der Serie. Ein automatischer Test mit echtem rsync prüft die Reihenfolge (S1, P30). Die Ausschlüsse schützen `.box` auf der Box vor `--delete`; gelöscht wird über den Plan (5.4).
4. **Aufräumen:** Rest der Löschliste (a) löschen. **Ein Ordner wird gelöscht, indem er zuerst in `.loeschen-<n>` umbenannt** (ein Dot-Ordner, den MPD und die Bibliothek nicht sehen) **und dann rekursiv entfernt wird** (GB-15). Direkt vor jedem Ordner
   fragt die Box `currentsong` **und** `playlistinfo` neu: Liegt die spielende Datei oder irgendein Eintrag der Warteschlange im Ordner, bleibt er bis zum nächsten Sync. Zwischen den Ordnern wird auf `akku_tiefstand` und `dienst_beendet` geprüft, **nicht**
   auf `netz_weg` (Aufräumen braucht kein Netz). In einem Folgen-Ziel-Ordner löscht die Box nur Audiodateien und Unterordner mit Audio (Regel `library.py:177-206`), die nicht in der Vereinigung stehen; `serie.json`, Cover und
   unbekannte Dateien bleiben. Aufräumen ist idempotent und nach Abbruch jederzeit wiederholbar. Ein Tap auf einen Tobie, dessen Ordner gerade umbenannt wird, läuft den normalen `ziel_fehlt`-Weg (G2-14).
5. **Neu einlesen:** MPD `update` (`sync.py:431`) und Bibliothek neu laden. **Nach jedem Lauf, der etwas gelöscht hat, auch nach einem Abbruch** (Netz weg, `akku_tiefstand`, `dienst_beendet`, `rsync_fehler`), werden Bibliothek und MPD neu eingelesen:
   `SyncFertig.geloescht` **und** neues Feld `SyncAbgebrochen.geloescht` (Standardwert 0) zählen rsync **und** Aufräumen; `app.py:555` lädt bei beiden die Bibliothek neu (G2-7, GB-10; heute nur `SyncFertig`). Neues Feld
   `SyncFertig.weggelassen` (Anzahl, Standardwert 0).
6. **Stand schreiben** (`var/auswahl.json`, 5.6).

### 5.4 Löschgrenzen und Bestätigung (R2, G2-6, G2-10)

**Zwei getrennte Schutzgrenzen, jede mit eigenem Nenner:**

| Schutzgrenze | Was sie zählt | Nenner | Greift bei |
|---|---|---|---|
| **Auswahl-Löschgrenze** (neu, hier) | Bytes der Löschliste (5.2 Punkt 5 a und b, Verdrängen und Aufräumen zusammen) | Bytes aller Medienordner auf der Box ohne Dot-Ordner | mehr als **25 %** je Lauf; zusätzlich mehr als **25 % je 24 Stunden** (Löschprotokoll in `var/auswahl.json`), **nur bei `zeit_ok`**, sonst gilt nur die Grenze je Lauf |
| **rsync-Schutz** (vorhanden, 5.3 Schritt 3) | Dateien, die rsync `--delete` löschen würde | Dateien in den eingeschlossenen Ordnern | mehr als 20 % (`zu_viele_loeschungen`) |

- **Keine Grenze bei fast leerer Karte (G2-10):** Liegen weniger als **1 GB** Medien-Bytes auf der Box (erster Sync, leere oder fast leere Karte), gibt es keine Auswahl-Löschgrenze; ein solcher Lauf wartet nie.
- **Warten:** Würde ein Lauf die Auswahl-Löschgrenze überschreiten, **löscht er nichts** und setzt den Status „wartet auf Bestätigung“ (5.6). **Er holt aber weiter (O5 neu, G2-6):** Während die Box wartet, holt sie Ziele der Stufe `tobie`, die **ohne Löschen** passen (Kapazität = nur `frei`, dieselbe Reihenfolge und Überspringen wie 5.2 Punkt 4). Alle anderen Stufen werden in diesem Lauf nicht geholt. Gelöscht wird erst nach der Bestätigung. Im Zustand `wartet` zeigt der Status den **vollen berechneten Plan** (als wäre bestätigt) plus `wartet` (5.6).
- **Bestätigung:** Neuer Box-Befehl `loeschen_bestaetigen` über `tobibox/<box>/cmd` (`mqtt-v1.md` 3.7, mit Quittung und Fehlercode): Felder `revision` (der Auswahl), `bytes`, `anzahl`; **`anzahl`** = Zahl der Ordner bzw. Folgen-Ziele der Löschliste.
  `ttl_s` ist **120**. Die Box nimmt ihn **nur an, wenn gerade ein `wartet` besteht** (sonst Fehler `nichts_wartet`) und Revision, Bytes und Anzahl genau dem **wartenden** Plan entsprechen (sonst `stand_veraltet`). Eine alte Zustellung nach dem Wiederverbinden trifft so keinen später gleich aussehenden
  Plan. Bei unsicherer Uhr gilt `zeit_unsicher` (`mqtt-v1.md` 3.7); HA zeigt dann bei `wartet` zusätzlich „Uhr der Box unsicher“ (G2-13).
  Die Box speichert in `var/auswahl.json` die Bestätigung als **Obergrenze**: `bytes` **+ 2 %** und die **Menge der Namen** der zu löschenden Ordner bzw. Folgen. Sie startet einen Sync (`SyncStarten("loeschen_bestaetigt")`; `sync_erlaubt` gilt weiter, bei
  Akku oder Netz wartet der Lauf, G2-14). Ein späterer Plan darf nur löschen, was in der gespeicherten Menge steht und die Obergrenze nicht überschreitet; geht er darüber hinaus, **wartet die Box erneut**. Die Bestätigung gilt für diese Revision, bis der Plan ausgeführt ist.
  Ändert sich die Auswahl vor der Bestätigung, verfällt das Warten und die Box rechnet neu.
- **Wirkung der Bestätigung:** Sie hebt **beide** Auswahl-Grenzen (je Lauf und je 24 Stunden) für den bestätigten Plan bis zu seiner Obergrenze auf.
- **Auch beim rsync-Schutz** (`zu_viele_loeschungen`, 5.3 Schritt 3): gleicher Mechanismus mit Grund `rsync`; die Bestätigung erlaubt einen einmaligen Lauf ohne den 20-%-Schutz.
- **HA:** zeigt „Box 1 will 12,3 GB (31 Einträge) löschen“ mit Knopf „Bestätigen“ (Befehl 68 `tobibox/auswahl/loeschen_bestaetigen`, Recht `admin`, O4) und rechnet nichts anderes mehr. Die Altersgrenze zeigt vor dem Speichern, was
  wegfällt (6).
- **Bei Wechsel von `liste_id`:** die Grenzen gelten unverändert; es wird nie ohne Bestätigung viel gelöscht (GB-3).
- **Ersatzlos entfallen:** Karenz über zwei Syncs (GB-3 b), die R2 überflüssig macht.
- **Ziel gilt als fest (W1, G6, 04.12.):** Das Ziel eines liegenden Tobies und das offene Ziel gelten beim Vorab-Löschen und Aufräumen als **fest**, wie die spielende Serie und die Warteschlange heute (`_fest_ordner`). Ist das Ziel nicht mehr in der Auswahl, wird es gelöscht, sobald es nicht mehr fest ist.
- **Teilfolgen (W1, `spielen-waehrend-sync.md` 5.3):** Der Hauptteil schreibt nach der Quellen-Liste `var/teilfolgen.json` für alle Ordner-Folgen im Plan mit fehlenden Tracks (atomar, nur bei Änderung).

**Löscharten für Box-Kopien (07.12., Schneller Start; `schneller-start.md` 5.4, P20, P21, P28; R1 von Tobias):** Zwei neue Arten im Plan, beide **je Folge, nicht je Ordner**: `fest`, `unloeschbar_ordner` und die festen Ziel-Ordner schützen sie **nicht** (sonst bliebe das Original im Ordner des aufliegenden Tobies für immer liegen). Es schützt nur der MPD-Pfadvergleich auf die Folge (spielt oder steht in der Warteschlange, Pfad `ordner/folge` bzw. `ordner/.box/folge`).
- **`r` „ersetztes Original“:** das Original einer Folge in `kopien`, sobald die Kopie lokal **vollständig** ist und das Original nicht spielt und nicht in der Warteschlange steht. Gelöscht wird wie heute über `.loeschen-<n>`, **am Ende** wie `a`, **ohne** Eintrag im 24-h-Protokoll (`protokolliere_loeschen`). **Zwei Summen:** `loesch_bytes` für den **Platz** (mit `r`) und eine Summe **ohne `r`** für die 25-%-Grenze je Lauf und je 24 h; `r` zählt also nicht in die Grenze, weil der Inhalt erhalten bleibt (R1). **(09.12., Start mit Polster, `docs/designs/start-polster.md` 6.6):** Art `r` gilt auch für **Ordner-Folgen**: Gelöscht wird der Ordner `<serie>/<folge>/` über `.loeschen-<n>`. Geschützt ist die Folge, wenn **ein** Track von ihr spielt oder in der Warteschlange steht (MPD-Pfadvergleich über alle Pfade der Folge).
- **`k` „Kopie ohne Eintrag“:** `.box/<folge>/` einer Folge, die nicht (mehr) in `kopien` steht, wenn das Original lokal vollständig ist oder die Folge abgewählt ist. Gelöscht wird **erst**, wenn die Folge **24 Stunden** nicht in `kopien` stand (Zeitpunkt je Folge in `var/auswahl.json`, `stand.ohne_kopie_seit`, `data-model.md` 1.6); **sofort** nur, wenn die Folge nicht mehr in der Auswahl steht. Zählt in die 25 % (Bytes) wie heute.
- Die „20 % der Dateien“ gehören zum rsync-Trockenlauf (`zu_viele_loeschungen`); `r` und `k` löschen nicht über rsync und sind davon unberührt.

### 5.5 Auslöser und Verdrahtung

**Auslöser:** wie heute (Takt, Netz neu, Lader, Andocken, HA-Befehl, `ziel_fehlt`); `sync_erlaubt` (Netz, Akku, `syncregel.py:21-33`) gilt unverändert, **auch für `loeschen_bestaetigt`** (G2-14). Neu: Eine **neue Auswahl-Revision** löst `SyncStarten("auswahl_neu")` aus, wenn sich der Plan gegenüber der
Bibliothek ändert (ein ausgewählter Eintrag fehlt, ein nicht ausgewählter ist noch da). Mehrere `konfig_neu` und `auswahl_neu` kurz hintereinander fasst die Box zu einem Lauf zusammen. `ziel_fehlt` und `auswahl_neu` zählen **nur Einträge, die
der letzte Lauf nicht bewusst weggelassen hat** (nicht in `weggelassen_ab` ff. und nicht in `uebersprungen`, 5.6); je Auswahl-Revision gibt es danach eine kleine Sperre, damit sich das nicht endlos wiederholt (GB-12). Im Zustand `wartet` gilt die Sperre für die ganze Revision, aber nur für den Hauptteil: Die Ziel-Phase eines Tobies mit fehlendem Ziel läuft trotzdem (sie löscht nichts; W1, 04.12., `spielen-waehrend-sync.md` 5.1). **Die Sperre setzen eine Bestätigung oder eine neue Revision zurück** (G2-14). Ein Tobie, dessen Ziel noch nicht in der gültigen Auswahl steht, löst `ziel_fehlt` nicht aus
(die Auswahl folgt gleich, 4.3). Das ist auch bei einer abgelehnten Auswahl tragbar: Mit der Zeit-Revision tritt `revision_zu_niedrig` praktisch nur bei falsch gehender HA-Uhr auf, `liste_id_fremd` nur kurz nach „Liste neu ausrollen“ (HA rechnet im selben Schritt neu, 4.5);
in beiden Fällen meldet der Status `abgelehnt` und HA warnt auf „Geräte“ (Box-Karte; AW1, PL 01.12.).

**Konkurrenz (G2-14, geändert durch B9 der Abnahme AW5, Tobias 03.12.):** Kommt eine neue Revision während eines laufenden Syncs, rechnet die Box danach neu. Steckt der Lauf gerade im **Holen** (rsync) und kommt nach der neuen Revision **60 s** lang keine weitere, bricht die Box das Holen ab (Ergebnis `abgebrochen`, Grund `auswahl_neu`) und startet sofort einen neuen Lauf mit der neuen Revision, aber nur, wenn ein Sync gerade erlaubt ist (`sync_erlaubt`); sonst endet der Lauf normal wie bisher. Halb geholte Dateien bleiben im `--partial-dir`. Löschen bleibt wie bisher geschützt (vor jedem Löschen prüft der Lauf die Revision). Grund: Über ein langsames Netz (Relais) wartete eine Änderung sonst stundenlang, und HA zeigte so lange „übernimmt“.

**Ziel-Phase (W1, 04.12.):** B9 trifft die Ziel-Phase nicht. Sie setzt `holen_revision` nicht; eine neue Revision während der Ziel-Phase bricht sie nicht ab und wirkt erst im Hauptteil.
**Abbruch für ein Ziel:** Kommt ein anderes Ziel, bricht die Box einen laufenden Lauf mit Grund `ziel` ab und startet neu, nur in Phasen mit erlaubtem Abbruch (Quelle listen, Trockenlauf, Holen des Hauptteils, Ziel-Schritte). Beim Vorab-Löschen, Aufräumen und Einlesen merkt sie sich das Ziel und startet nach dem Ende sofort einen neuen Lauf; Löschen wird nie unterbrochen. Dasselbe Ziel bricht nie ab. Ein **anderes** Ziel bricht eine laufende Ziel-Phase erst nach **3 s** ohne weiteren Wechsel ab; das alte Ziel geht als „ersetzt“ an `app`. Erster Grund gewinnt: Der Neustart kommt nur, wenn der Abbruchgrund noch `ziel` ist.

**Verdrahtung (GB-13):**
- `ha.py` liest `tobibox/auswahl` und meldet neue Ereignisse `ev.AuswahlNeu` (und `auswahl_abgelehnt`, 4.5); ein eigener Speicher (`var/auswahl.json`) hält Auswahl und Stand. `ev.Konfig` bleibt unverändert, `_KONFIG_FELDER` (`store.py:632-635`) und `validiere_konfig` kennen die Auswahl nicht.
- `Sync.__init__` (`sync.py:196-210`, `app.py:269-274`) bekommt einen Haken `auswahl=lambda: …` und Zugriff auf die lokale Bibliothek.
- Der Vergleich „Auswahl gegen Bibliothek“ liegt in `app.py` (Haken, nicht im Kern) und löst `SyncStarten("auswahl_neu")` aus.
- Nachzuziehen: Literale und Felder `SyncStarten.grund` (`events.py:675`), `idle.py`, `core-interface.md` 3.6 und 4, `status.als_dict` (`status.py:116`), `ha.py` `zusatz`, `SyncFertig(neu, geloescht, weggelassen)`, `SyncAbgebrochen(geloescht)`.

### 5.6 Was die Box meldet

Neue Felder im Status (`mqtt-v1.md` 3.3; klein halten, der Status ist retained und wird bei jeder Änderung gesendet, `MAX_NACHRICHT` 64 KiB, GH-17):

- `speicher_gesamt_mb` (Größe des Medien-Dateisystems).
- `auswahl`: `{ "revision": 1764547200, "auswahl_id": "…", "genommen": 120, "weggelassen_anzahl": 4, "weggelassen_ab": 118, "uebersprungen": [3], "weggelassen_beispiele": ["…"], "nicht_gefunden_anzahl": 0, "fehlt_mb": 3100, "wartet": null, "abgelehnt": null }`.
  - **`weggelassen_ab` (O1, G2-8):** Position (0-basiert, Index im Array `eintraege`) des ersten Eintrags ab Stufe `haekchen`, der nicht passte; **ab dieser Position ist alles weggelassen** (streng nach F3). `null`, wenn kein Eintrag ab `haekchen` wegfiel.
  - **`uebersprungen` (O1, G2-8):** **vollständige** Liste der Positionen (0-basiert; sie betrifft nur `tobie`, also höchstens so viele Einträge wie Tobies), die in der Stufe `tobie` übersprungen wurden (5.2 Punkt 4). HA leitet daraus und aus `weggelassen_ab` ab, welche Einträge weggelassen sind (Filter „Weggelassen“); die Positionsregel „alles ab `genommen`“
    entfällt.
  - `weggelassen_beispiele` hat **höchstens 20** Serien-IDs. `weggelassen_anzahl` zählt übersprungene und streng weggelassene Einträge.
  - `wartet`: `null` oder `{ "revision": 1764547200, "bytes": 13200000000, "anzahl": 31, "grund": "auswahl" | "rsync" }`. Im Zustand `wartet` stehen die übrigen Felder weiter mit dem **vollen berechneten Plan** (als wäre bestätigt); HA braucht ihn für die Anzeige (G2-14).
  - `abgelehnt`: `null` oder `{ "revision": …, "grund": "revision_zu_niedrig" | "liste_id_fremd" }` (G2-1); bei `liste_id_fremd` zeigt HA „Auswahl wartet auf passende Konfiguration“.
- Der Stand liegt in `var/auswahl.json` (5.1) und bleibt über Neustarts erhalten; vor dem ersten Lauf nach einem Neustart meldet die Box den gespeicherten Stand, nicht `null`. `null` nur, wenn nie eine Auswahl umgesetzt wurde.

Neuer Abbruchgrund (`core-interface.md`): `auswahl_ungueltig` (P8); `kein_platz` kommt nur aus der Platzrechnung (Ohne Überraschung, 04.12.): der Trockenlauf braucht mehr als `frei + geplantes Löschen − Reserve + Toleranz` oder nach dem Vorab-Löschen
der Platz nicht reicht (5.3 Schritt 2); `wartet_bestaetigung` ist **kein** Abbruchgrund, sondern der Wert `sync.ergebnis` eines Laufs, der wartet: Er holt, was ohne Löschen passt (O5), endet mit `SyncFertig` und der Status trägt `auswahl.wartet` (AW1, PL 01.12.); `auswahl_ungueltig` bricht nur ab, wenn kein gespeicherter Stand da ist, sonst läuft der Lauf mit dem alten Stand und es gibt nur die Meldung (AW1, PL 01.12.). Neues Ereignis `auswahl_abgelehnt` (4.5). Log: Für Folgen-Ziel-Ordner schreibt die Box eine zusammenfassende Zeile statt je fehlender Folge `folge_fehlt` (`library.py:261-263`, GB-19).
Kleinere Abweichungen zwischen Trockenlauf und Rechnung (5.3 Schritt 2) stehen nur im Log.

### 5.7 Lesezeichen und „Gehört“

Ändern sich nicht. Zeiger hängen an Serien-ID und Folgenname (`data-model.md` 3: „Ein Eintrag für eine Serie oder Folge, die es nicht mehr gibt, bleibt stehen“) und werden beim Löschen nicht angefasst; kommt der Eintrag
zurück, gilt der Zeiger wieder, mit dem Ablauf `lesezeichen_tage`. „Gehört“ liegt in HA (`gehoert.sqlite`) und hängt an Serie und Folge, nicht an Dateien; der Puffer `gehoert.json` der Box nennt ebenfalls nur IDs
(S7 erfüllt ohne Code). **Bekannte Folge von S7 (G2-14):** Lesezeichen laufen nach `lesezeichen_tage` (Vorgabe 14, `pointer.py:209`) auch für Abgewähltes aus; wer ein Tobie zwei Wochen abwählt, verliert sein Lesezeichen. Das kommt in die Eltern-Anleitung (`docs/betrieb/`).

## 6. HA-Seite

- **Häkchen** „Auf die Boxen“ auf der Serien-Seite (`serie.js`, neben „Alter festlegen“), Befehl 67.
- **Bibliothek:** neue Filter „Auf den Boxen“ (alle Einträge der Auswahl, mit Grund als Plakette: Tobie, Häkchen, Alter, „Auf Box: neu“) und „Weggelassen“. **Weggelassen = auf mindestens einer Box weggelassen**
  (Vereinigung; GH-16). Bei einem Folgen-Ziel steht `auswahl_umfang: "folge"`; die Plakette sagt dann „nur Folge“. Ergibt die Rechnung keine Einträge, zeigt der Filter „Auf den Boxen“ den Satz „Keine Einträge in der Auswahl“; veröffentlicht wird nichts (Ohne Überraschung, 04.12.).
- **Einstellungen** (`geraete.js`): Feld Altersgrenze (nur `admin`). `einstellungen/set` kennt dazu `nur_pruefen: true`: Antwort `entfaellt: { anzahl, bytes }` ohne zu speichern; die Seite zeigt bei einem Verlust ab 10 % der
  Auswahl „Das nimmt N Einträge (X GB) von den Boxen“ und fragt nach (GH-10). Darunter eine Zeile „Auswahl: 312 Einträge, 41,2 GB“ und je Box „passt“ oder „es fehlen 3,1 GB, 4 Einträge weggelassen“.
- **Warnung (S5):** Meldet eine Box `weggelassen_anzahl > 0`, zeigt „Geräte“ (Box-Karte, `geraete.js`; nicht die Startseite, AW1, PL 01.12.) einen Hinweis mit Link auf den Filter „Weggelassen“. Ebenso „Auswahl gekürzt“, „Auswahl wartet auf passende Konfiguration“ (`abgelehnt.grund = liste_id_fremd`) und „Box wartet auf Bestätigung“ (Knopf „Bestätigen“, Befehl 68; fehlt `zeit_ok`, zusätzlich „Uhr der Box unsicher“, G2-13).
  Den Filter „Weggelassen“ und die Plakette berechnet HA aus `weggelassen_ab` und `uebersprungen` (5.6).
- Neue Fähigkeit `auswahl` (WS 14.1, am Ende von `FAEHIGKEITEN`; deckt Befehle 67 und 68, `auswahl_alter`, `nur_pruefen`, die neuen Filter und die Warnungen).

**Neue und geänderte Ausgaben (GH-16):**

| Wo | Feld oder Befehl | Typ | Recht | Ereignis |
|---|---|---|---|---|
| Befehl 67 `serie/auf_boxen_setzen` | `serie_id`, `auf_boxen` → Kurzform | neu | `alltag` | `serien.geaendert` (vorhanden) |
| Befehl 68 `auswahl/loeschen_bestaetigen` | `box`, `revision`, `bytes`, `anzahl` | neu | `admin` | `boxen.geaendert` |
| `einstellungen/get` | `auswahl_alter`, `auswahl: { revision, anzahl, bytes, gekuerzt }` | neu | `lesen` | `auswahl.geaendert` (neu) |
| `einstellungen/set` | `auswahl_alter`, `nur_pruefen` → `entfaellt` | neu | `admin` | `auswahl.geaendert` |
| `boxen/list` (Box-Objekt) | `auswahl` aus dem Status (Zahlen, `weggelassen_ab`, `uebersprungen`, `wartet`, `abgelehnt`) | neu | `lesen` | `boxen.geaendert` |
| `serien/list` | Filter `auf_boxen`, `weggelassen`; Kurzform `auf_boxen`, `auswahl_grund`, `auswahl_umfang` (`ganz` oder `folge`) | neu | `lesen` | — |

## 7. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

| Vertrag | Änderung |
|---|---|
| `mqtt-v1.md` 1, 2, 3 | neues Thema `tobibox/auswahl` (retained, HA → Boxen) mit Schema 4.5, Größe 256 KiB eigene Obergrenze; Themenbaum 2 |
| `mqtt-v1.md` 3.3 | Status `speicher_gesamt_mb` und `auswahl` (5.6) mit `weggelassen_ab`, `uebersprungen`, `wartet`, `abgelehnt` |
| `mqtt-v1.md` 3.7 | Box-Befehl `loeschen_bestaetigen` (`ttl_s` 120, nur bei bestehendem `wartet`, `anzahl` = Ordner bzw. Folgen-Ziele) mit Fehlercodes `stand_veraltet` (abweichende Revision, Bytes oder Anzahl) und `nichts_wartet` (kein `wartet`); Box-Ereignis `auswahl_abgelehnt` (Gründe `revision_zu_niedrig`, `liste_id_fremd`) |
| `mqtt-v1.md` 5, 6.2 | Revision (Unix-Zeit in Sekunden, mindestens letzte + 1) und Listen-ID gelten auch für `tobibox/auswahl`; Discovery: Sensor „Auswahl“ (Zahl, kleine Attribute unter 16 KB), Taste „Löschen bestätigen“ nicht nötig (läuft über HA-Oberfläche) |
| `mqtt-v1.md` 7 | Leserecht des Box-Kontos auf `tobibox/auswahl`, Schreibrecht der Integration; Zeile in `pattern`; Installationsskript und Beispiel nachziehen |
| `data-model.md` 1.6, 1.7 | neue Datei `var/auswahl.json` (Stand, gespeicherte Bestätigung als Obergrenze mit Namensmenge, Löschprotokoll 24 h, Sperre je Revision) und `var/auswahl.filter` (alle Filterregeln in fester Reihenfolge, vor jedem rsync neu) der Box, Schreibregeln und Schreibbudget; `auswahl.json` der HA-Integration (`auswahl_alter`, letzte Revision, `liste_id`-Bezug, zuletzt veröffentlichte Auswahl, `neu_ab`, Zähler „fehlt in Prüfung“) |
| `data-model.md` 5 | `serie.json`: `auf_boxen`, `auf_boxen_am`, `folgen_info.<f>.eingang_am` (optional; die Box ignoriert sie; Zeile 623 erweitern); `ordner`/`folgen` im Thema sind Dateinamen, keine Muster |
| `data-model.md` 2 | **keine** Änderung an `config.json` (R1) |
| `ha-websocket-v1.md` | Befehle 67 und 68 (Übersicht `:392`, Stufentabelle `:245`, Beschreibung 3.16 (AW1, PL 01.12.) und Fehlercodes); `einstellungen/get|set` (3.11, `:1401`) mit `auswahl_alter`, `nur_pruefen`, `entfaellt`; `boxen/list`; `serien/list` Filter und Kurzform; Fähigkeit `auswahl` (14.1, `:3005`); Ereignis `auswahl.geaendert` |
| `core-interface.md` 3.6, 4 | `SyncStarten("auswahl_neu" und "loeschen_bestaetigt")`; Abbruchgrund `auswahl_ungueltig` (nur ohne gespeicherten Stand); `SyncFertig.weggelassen` und `geloescht` inklusive Aufräumen; `ev.AuswahlNeu`, `ev.LoeschenBestaetigen` (`ha` an `app`; AW1, PL 01.12.); Ereignis `auswahl_abgelehnt`; `SyncAbgebrochen.geloescht` (Neu einlesen auch nach Abbruch, `app.py:555`); `sync.ergebnis` `wartet_bestaetigung` (kein Abbruchgrund); Abbruchgrund `kein_platz` auch bei Platzmangel nach dem Vorab-Löschen |
| `docs/designs/altersfilter.md` | Nachtrag zu Nicht-Ziel „Änderungen an Box, MQTT oder Sync“ (Zeile 22): Die Altersgrenze der Auswahl wirkt auf Box und Sync, die Filter der Bibliothek weiterhin nicht |
| `docs/designs/box-software.md` | Baustein Sync: „spiegelt den ganzen Ordner“ ersetzen durch Auswahl (P7 für den Rückfall) |
| `docs/designs/ha-oberflaeche.md` | Seiten Bibliothek, Serie, Geräte (Filter, Häkchen, Altersgrenze, Warnungen, Bestätigen; nicht Start, AW1, PL 01.12.) |

## 8. Tests (Auszug)

- **HA, rein:** Auswahl aus Zuordnungen, Häkchen, Alter, Neu; Vorrang und Reihenfolge je Stufe (jüngste Zuordnung zuerst; Zuordnung ohne `angelegt_am`); Doppelte; Folgen-Ziele, mehrere Folgen einer Serie, gemischter Fall;
  **zweimal rechnen = eine Revision**; 1-%-Regel gegen den zuletzt veröffentlichten Wert; Ablauf nach 30 Tagen (Uhr als Parameter); **kein Rechnen ohne `geprueft_am`/Zustand ok**; Prüfung mit
  unlesbarem Ordner ändert nichts; Entfernen erst nach zwei Prüfungen, sofort bei Papierkorb/Zusammenführen; **Kürzen bei 256 KiB** mit 2 000 Einträgen und langen Umlaut-Namen, `gekuerzt` und Warnung;
  `aus_export` und `neu_ausrollen` rechnen neu und übernehmen nie eine Auswahl aus einer Datei; Zusammenführen mit Häkchen; `eingang_am` ungültig = fehlt; `einstellungen/set` mit `nur_pruefen`; Rechte von 67, 68 und `auswahl_alter`;
  **Revision = Unix-Zeit, mindestens letzte + 1** (Uhr als Parameter; nach Verlust von `auswahl.json` bleibt die Revision über der der Box); **`neu_ab`** wird bei der ersten Berechnung gesetzt und danach nie geändert, Einträge vor `neu_ab` sind nie `neu` (Uhr als Parameter); `gekuerzt` auch bei weggelassenen Namen (ungültiges UTF-8).
- **Box, rein:** `parse_auswahl` (Prüfregeln, ungültige Einträge einzeln, `../`, `eingang`, Groß/Klein); Zusammenfassen je Ordner; **Platzrechnung** mit `f_bavail`, `max(0, …)`, Verdrängen, Löschreihenfolge, Reste in `.rsync-partial`;
  **Filterdatei in genau der Reihenfolge von 5.3** (GB-1); Sonderzeichen `[`, `*`, `?`, `\`, Leerzeichen am Ende, `-` am Anfang, Umlaut NFC und NFD; `nicht_gefunden`; Löschgrenze 25 % (knapp darunter/darüber), Bestätigung mit
  falscher Revision; Aufräum-Liste (nie Dotfiles, nie die spielende Serie, nie bei ungültiger Auswahl); nur Audio im Folgen-Ziel-Ordner; Statusgröße; `weggelassen_beispiele` begrenzt.
  **Neu aus Runde 3:** Auswahl abgelehnt (`revision_zu_niedrig`, `liste_id_fremd`: alter Stand bleibt, Status „wartet auf passende Konfiguration“); ungültige Nachricht überschreibt den gespeicherten Stand nie; übersprungene ungültige Einträge schützen ihren lokalen Ordner;
  mehr als 1 % und mindestens 3 ungültige Einträge = ganze Nachricht ungültig; `gekuerzt: true` löscht ohne Platzbedarf nichts; **Platzprüfung** `frei + geplantes Löschen ≥ Trockenlauf-Bytes + Reserve`, Abbruch ohne Löschen bei `Trockenlauf-Bytes > frei + geplantes Löschen − Reserve + max(2 %, 200 MB)`, kleinere Abweichung nur Log, `frei` nach dem Vorab-Löschen neu gelesen und streng geprüft, `kein_platz` vor dem Holen;
  Kapazität ohne spielende Serie, Warteschlangen-Ordner und `nicht_gefunden` (**mit und ohne spielende Serie derselbe Plan**); Vorab-Löschen mit `currentsong`/`playlistinfo`-Schutz; **Überspringen in `tobie`** (O1) mit `uebersprungen` und `weggelassen_ab`, ab `haekchen` streng;
  Bestätigung als Obergrenze (+ 2 %) mit Namensmenge, größerer Plan wartet erneut, Befehl ohne `wartet` abgelehnt (`nichts_wartet`), `ttl_s` 120; **beim Warten werden `tobie`-Ziele geholt, die ohne Löschen passen, und nichts gelöscht** (O5 neu); Filterdatei mit allen Regeln (1) bis (5), je rsync neu geschrieben, Quellen-Lauf ohne Auswahlregeln;
  Auswahl-Löschgrenze 25 % je Lauf und je 24 h (nur bei `zeit_ok`), keine Grenze unter 1 GB Medien-Bytes, rsync-Schutz getrennt (Dateien); **falsche Box-Uhr** (`zeit_ok` falsch: keine Teildateien nach Alter gelöscht, 24-h-Grenze nicht angewandt, HA zeigt „Uhr der Box unsicher“);
  Teildateien nach Dateiname gegen die Vereinigung; Neu einlesen nach Abbruch nach Löschen (`SyncAbgebrochen.geloescht`); Parser für `--list-only` am Probebaum (Tausendertrennzeichen, Leerzeichen, Escapes, Unterordner); im Zustand `wartet` zeigt der Status den vollen berechneten Plan, Sperre je Revision, Rücksetzen durch Bestätigung oder neue Revision;
  `loeschen_bestaetigt` umgeht `sync_erlaubt` nicht; neue Revision während eines Laufs (Lauf endet normal, danach neu rechnen); Tap auf einen Ordner während des Umbenennens läuft den `ziel_fehlt`-Weg.
- **Box, Integration:** echter rsync gegen einen lokalen rsync-Daemon (`test_sync*`, Probebaum aus dem Box-Review mit `a[1]*`, `[x]`, `sp ace `, `-dash`, Folgen-Ordner, Cover, `._`): Auswahl, Folgen-Ziel mit Geschwistern, Abwählen,
  Platzmangel und Verdrängen, Abbruch mitten im Aufräumen (Umbenennen, `.loeschen-*` danach entfernt), Netzverlust nach dem Löschen, Neustart mit gespeichertem Stand (`var/auswahl.json`), fehlendes Thema nach gesehener Auswahl.
- **CUJ:** Tobie neu zugeordnet → Auswahl → Sync holt; Häkchen weg → nächster Sync löscht, Lesezeichen bleibt, Häkchen wieder → Lesezeichen gilt; Altersgrenze stark gesenkt → Box wartet, „Bestätigen“ in HA → Löschen.
- **Am Pi:** echte Bibliothek, Auswahl rund 40 GB, erster Sync über Heim-WLAN, danach eine Auswahl-Änderung über 25 %.

## 9. Arbeitspakete (Vorschlag)

| AP | Inhalt | Modell |
|---|---|---|
| AW1 | Verträge nachziehen (Abschnitt 7) nach Freigabe, inklusive Mosquitto-Rechte und Installationsskript | Sonnet |
| AW2 | HA: reine Funktion Auswahlrechnung (Vorrang, Reihenfolge, Kürzen, 1-%-Regel), `auswahl.json`, Hub-Aufruf, Veröffentlichung auf `tobibox/auswahl`, Schutzregeln 4.3 | Sonnet |
| AW2b | HA: `auf_boxen`/`auf_boxen_am`, `eingang_am`, Befehle 67 und 68, `auswahl_alter` mit `nur_pruefen`, Zusammenführen/Papierkorb, Ausgaben (Tabelle 6) | Sonnet |
| AW3a | Box: Thema lesen, `parse_auswahl`, Speicher `var/auswahl.json`, Status, Verdrahtung (5.5), Auslöser | Sonnet |
| AW3b | Box: Plan (Größen, Platz, Verdrängen), Filterdatei, rsync, Aufräumen (Umbenennen, Schutz), Löschgrenze und `loeschen_bestaetigen`, Partial-Reste | Sonnet |
| AW4 | HA-Seite: Häkchen, Filter, Einstellungen mit Vorschau, Warnungen, Bestätigen | Sonnet |
| AW5 | Abnahme am Mac (Simulation) und am Pi mit echter Bibliothek; vorher Verteilung von `angelegt_am` am NAS prüfen (O3); Hinweis auf Lesezeichen-Ablauf in die Eltern-Anleitung (G2-14) | mit Tobias |

## 10. Entschieden (Fragen F1 bis F6, Tobias, 01.12.)

| Nr. | Frage | Entscheidung | Wo im Entwurf |
|---|---|---|---|
| F1 | Neue Folge in alter Serie: ganze Serie als „neu“? | ja, die **ganze Serie** gilt 30 Tage als neu | 4.4 |
| F2 | Tobie auf eine Folge: nur diese oder ganze Serie? | **nur die Folge** (plus `serie.json`) | P5, 4.1, 5.3 |
| F3 | Platzmangel: kleinere spätere Einträge noch nehmen? | **nein**, streng nach Vorrang | 5.2 Punkt 4 (ab `haekchen` streng; in `tobie` überspringen, O1; `immer` entfällt, Ohne Überraschung, 04.12.) |
| F4 | Filter „neu“ (14 Tage) und Auswahl-Neu (30 Tage) angleichen? | **getrennt lassen** | 4.4, 6 |
| F5 | Reicht der Platz erst nach dem Löschen: zuerst löschen? | **ja, zuerst Abgewähltes löschen**, dann holen (nur wenn nötig) | 5.3 Schritt 2 |
| F6 | Vorgabe der Altersgrenze | am Anfang **aus** | 4.6 |

## 11. Entschieden (Punkte O1 bis O7, Tobias, 01.12.; O5 neu in Runde 3)

| Nr. | Entscheidung | Befund |
|---|---|---|
| O1 | Innerhalb der Stufe `tobie` **überspringen** (Ohne Überraschung, 04.12.: `immer` entfällt): Passt ein großes Tobie-Ziel nicht, werden kleinere spätere Tobie-Ziele trotzdem genommen. Ab `haekchen` bleibt es streng (F3). Eingearbeitet in 5.2 Punkt 4, 5.6 (`weggelassen_ab`, `uebersprungen`) | GB-12, G2-8 |
| O2 | In `haekchen` und `alter` kommen **ältere Einträge zuerst** (`auf_boxen_am` bzw. `angelegt_am`), Neues verdrängt nichts; bei `tobie` jüngste zuerst (R4) | GH-11 |
| O3 | „Neu“ zählt erst **ab einem Stichtag = Tag der Freigabe** der Auswahl; vorher Eingegangenes gilt als alt. Vor dem ersten Sync die Verteilung von `angelegt_am` am NAS prüfen. Eingearbeitet in 4.4, 4.6 (Feld `neu_ab` in `auswahl.json`), 8, AW5 | GH-13, G2-8 |
| O4 | Löschen bestätigen (Befehl 68): **nur `admin`** | R2 |
| O5 | Wartet die Box auf Bestätigung, **löscht sie nichts**, holt aber Ziele der Stufe `tobie` (Ohne Überraschung, 04.12.: `immer` entfällt), die **ohne Löschen** passen (geändert in Runde 3, Tobias 01.12.; vorher: „tut sie in diesem Lauf nichts“). Bestätigung als Obergrenze plus Ordnermenge, `ttl_s` 120, nur bei bestehendem `wartet` (5.4) | R2, G2-6 |
| O6 | **Kein** Schalter „Alles spiegeln“ in diesem Stand | GH-5 |
| O7 | Altersgrenze in **eigener HA-Datei `auswahl.json`** (nicht im Export, nicht in früheren Ständen) | GH-8 |

## 12. Risiken

| Risiko | Folge | Gegenmittel |
|---|---|---|
| Gültige, aber falsche Auswahl (neue Liste, leere Bibliothek, Altersgrenze versehentlich geändert) löscht viel | Box fast leer, Kinder unterwegs ohne Hörspiele | Auswahl-Löschgrenze 25 % je Lauf und je 24 h mit Bestätigung (5.4); HA rechnet nur auf vollständiger Prüfung (4.3); Vorschau bei der Altersgrenze |
| Ordnername auf dem NAS ändert sich oder fehlt | Eintrag nicht gefunden, alte Kopie würde gelöscht | `nicht_gefunden` (5.2): nichts löschen, was das NAS nicht liefert |
| Filter-Fehler (Reihenfolge, Maskierung) holt Cover oder die ganze Serie | Platz weg, Systemdateien auf der Box | Regelreihenfolge mit `--exclude=*` am Ende, Maskierung, Test mit Probebaum (5.3, 8) |
| Größenschätzung von HA weicht ab | Box holt weniger oder mehr als gedacht | Box rechnet mit echten Größen (`--list-only`), HA-Zahl nur zur Anzeige |
| Tägliche Neuberechnung erzeugt jede Nacht eine Revision | viele Syncs | Revision nur bei echter Änderung, 1-%-Regel (4.3) |
| Die gerade spielende Serie wird abgewählt | Abbruch mitten im Hören | nie löschen, `currentsong` und `playlistinfo` direkt vor jedem Ordner (5.3) |
| Abbruch mitten im Löschen (Akku, Neustart) | halbe Ordner in der Bibliothek | Umbenennen in `.loeschen-<n>`, Wiederaufsetzen am Anfang des nächsten Syncs |
| Auswahl zu groß für die Nachricht | Kürzung am Ende der Liste | Kürzen mit `gekuerzt`, Warnung in HA, Zuordnungen unberührt (4.5) |
| Verlust von `auswahl.json` in HA (**Runde 4, Tobias 02.12., CH-1**; früher: setzt `neu_ab` auf heute, Altersgrenze nicht betroffen) | Die Altersgrenze und `neu_ab` gehen verloren; HA könnte eine falsche Auswahl rechnen und die Boxen viel löschen lassen | `.bak` und atomares Schreiben; fehlen beide nach einer früheren Veröffentlichung, ist die Auswahl **gesperrt**: HA rechnet und veröffentlicht nichts, die Boxen behalten ihren Stand (Feld `auswahl.gesperrt`). Aufheben nur durch einen Admin über die Altersgrenze, dabei `neu_ab` = jetzt − 30 Tage; Tobie und Häkchen bleiben; Auswahl-Löschgrenzen mit Bestätigung (5.4) |
| Neustart der Box vergisst den Stand | Warnung „weggelassen“ flackert | `var/auswahl.json` (5.1, 5.6) |
