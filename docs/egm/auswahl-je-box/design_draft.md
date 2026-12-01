# Auswahl je Box: Entwurf

Rev. 2 · 01.12. · **Entwurf** (EGM-Schritt 2, überarbeitet nach den Goldfisch-Reviews und Resolve Runde 1) ·
Grundlage: `docs/egm/auswahl-je-box/concepts_brief.md` (Entscheidungen S1 bis S8 und F1 bis F6),
`review_goldfisch_box.md` (GB-1 bis GB-22), `review_goldfisch_ha.md` (GH-1 bis GH-20), `resolve.md`
(Entscheidungen R1 bis R4 von Tobias, Zuordnung jedes Befunds in der Tabelle dort).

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
| **Grund** | warum ein Eintrag in der Auswahl ist: `tobie`, `haekchen`, `alter`, `neu`; dazu `immer` für die Überraschungs-Serie |
| **Häkchen** | neues Feld `auf_boxen: true` in `serie.json`, gesetzt in HA (S8), mit Zeitpunkt `auf_boxen_am` (4.6) |
| **Altersgrenze** | eine Zahl 0 bis 18 oder „aus“, gemeinsam für beide Boxen (S2), Einstellung `auswahl_alter` in HA (4.6) |
| **Eintrags-Alter** | wie im Altersfilter: `alter_hand`, sonst kleinster Shop-Wert, sonst keins (`media.py:202-209`) |
| **Neu** | in den letzten **30 Tagen** eingegangen (S4, F1); Messgröße siehe 4.4 |
| **genommen / weggelassen** | von der Box in einem Lauf berechnet: genommen = passt und wird geholt bzw. behalten, weggelassen = passt wegen des Vorrangs nicht |
| **Verdrängen** | die Box löscht Vorhandenes mit niedrigerem Vorrang (oder Abgewähltes), damit höherer Vorrang Platz hat (R4) |
| **Platz** | `f_bavail × f_frsize` des Medien-Dateisystems (`os.statvfs`), nicht `shutil.disk_usage(...).free` (GB-8) |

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

### Festlegungen der Projektleitung (PL) in diesem Entwurf

| Nr. | Festlegung | Begründung |
|---|---|---|
| P1 | **HA berechnet die Auswahl, die Box setzt sie um.** | Nur HA kennt Häkchen, Alter, Eingang und Größen; die Box kennt nur ID, Name, Typ, Folgen (`events.py:34-48`). |
| P2 | **Transport über das eigene Thema `tobibox/auswahl`** (R1), nicht über `config.json` und nicht über eine NAS-Datei. | Die Revision der Konfiguration behält ihre Bedeutung „ein Mensch hat etwas geändert“; Stände-Rotation, Export, Konfliktschutz und die 256-KiB-Grenze der Zuordnungen bleiben unberührt (GB-5, GH-1, GH-2, GH-4, GH-6). |
| P3 | **HA ordnet, die Box rechnet den Platz** mit den echten Größen aus ihrem `--list-only`-Lauf (5.2). Die `bytes` von HA dienen der Anzeige. | Den Platz und die echten Größen kennt nur die Box; verschieden große Karten brauchen keine Rechnung je Box in HA (GB-8). |
| P4 | **Die Überraschungs-Serie ist immer dabei** (Grund `immer`, vor allem anderen). Gibt es mehrere, schickt HA alle; das Problem bleibt sichtbar (`ueberraschung_ungueltig`) und HA warnt (GH-19). | Sie ist der Rückfall bei fehlendem Ziel (`session.py:405-436`). |
| P5 | **Körnung Eintrag**; ein Folgen-Ziel holt nur die Folge plus `serie.json` (F2). Mehrere Folgen derselben Serie stehen als **eine** Liste `folgen` in einem Eintrag. | Spart Platz, vermeidet doppelte `serie.json` (GH-12). |
| P6 | **Abwählen löscht die Box selbst**, nach den Regeln in 5.3 und 5.4: nur ganze Ordner bzw. Folgen, nie die spielende Serie, ohne rsync-`--delete-excluded`. | Eigener, getesteter Code ist klarer; die spielende Datei bleibt geschützt (`sync.py:453-464`). |
| P7 | **Ohne je eine Auswahl gesehen zu haben, verhält sich die Box wie bisher** (spiegelt alles, mit Platzprüfung und 20-%-Schutz). **Hat sie einmal eine Auswahl umgesetzt, behält sie deren Stand**, auch wenn das Thema fehlt oder leer ist (GB-20, GH-5). | Eine ältere HA-Integration oder ein Rückschritt darf die Box nicht in den Spiegelmodus kippen. |
| P8 | **Ungültige Auswahl löscht nie.** Kein gültiger Eintrag: Die Box holt nichts, löscht nichts, meldet `auswahl_ungueltig`. Eine gültige, aber drastisch kleinere Auswahl fängt die Löschgrenze (R2, 5.4) ab. | Ersetzt für das Abwählen den alten 20-%-Schutz. |
| P9 | **HA rechnet nur auf vollständiger Grundlage** und entfernt Einträge vorsichtig (4.3). | Eine unvollständige Prüfung darf keine kleine, gültige Auswahl erzeugen (GH-3). |

## 4. Die Auswahl (HA)

### 4.1 Regeln, Vorrang, Reihenfolge

HA bildet die Auswahl so, in dieser Reihenfolge (S5, P4):

1. `immer`: die Überraschungs-Serie (`typ = "ueberraschung"`; bei `mehrere` alle).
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

**Reihenfolge innerhalb einer Stufe** (stabil; neue Einträge verdrängen nichts, was schon auf der Box ist, außer bei `neu`, GH-11):

| Stufe | Reihenfolge |
|---|---|
| `tobie` | **jüngste Zuordnung zuerst** (`angelegt_am` der Zuordnung absteigend, R4); Zuordnungen ohne `angelegt_am` zuletzt, dann nach Kennung |
| `haekchen` | nach `auf_boxen_am` aufsteigend (ältere zuerst), dann nach Serien-ID (Frage O2) |
| `alter` | nach `angelegt_am` der Serie aufsteigend, dann nach Serien-ID (Frage O2) |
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

**Revision nur bei echter Änderung** (GH-1): Verglichen werden Reihenfolge, Serien, Gründe und Folgen; kein Zeitstempel.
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
- Ein Eintrag ist `neu`, wenn `angelegt_am` oder irgendein `eingang_am` seiner Folgen jünger als 30 Tage ist (F1: ganze Serie).
- **Verschieben, Zusammenführen, Papierkorb:** `eingang_am` wandert mit (`deepcopy`, `media.py:1460`, `:1555`, `:1744`); die Ziel-Serie gilt
  dann als neu. Das ist gewollt.
- Der Bibliotheksfilter „neu“ bleibt bei 14 Tagen (`const.py:131`, F4); die Auswahl nutzt `AUSWAHL_NEU_TAGE = 30`. In der Oberfläche heißt die
  Plakette „Auf Box: neu“, nicht „Neu“ (6).
- Zur Einführung gilt fast jede Serie als neu, weil die Bibliothek erst im November in HA kam (Frage O3).

### 4.5 Thema `tobibox/auswahl` (R1)

Retained, QoS 1, HA schreibt, Boxen lesen. Kompaktes JSON (UTF-8, ohne `ensure_ascii`):

```json
{
  "v": 1,
  "revision": 17,
  "liste_id": "…",
  "auswahl_id": "9c1f…",
  "gekuerzt": false,
  "eintraege": [
    { "serie": "e2a8b6d0c397", "ordner": "ueberraschung", "grund": "immer", "bytes": 52428800 },
    { "serie": "5e1a0c7d9b31", "ordner": "test-serie",    "grund": "tobie", "bytes": 734003200 },
    { "serie": "8c21d5e9a0b7", "ordner": "irgendwas",     "grund": "tobie", "bytes": 41943040,
      "folgen": ["folge-03.mp3", "folge-07.mp3"] },
    { "serie": "7b3f2a6e8c14", "ordner": "lange-serie",   "grund": "neu",   "bytes": 2147483648 }
  ]
}
```

- **Revision** zählt nur bei echter Änderung (4.3), eigener Zähler in HA (4.6). **`liste_id`** ist die der Konfiguration; die Regel
  der Box ist die von `mqtt-v1.md` 5.2 (Revision und Listen-ID), und die Box setzt eine Auswahl nur um, wenn ihre `liste_id` der der
  Konfiguration entspricht. **`auswahl_id`** ist ein Hash über Reihenfolge, Serien, Gründe, Ordner und Folgen (ohne `bytes`);
  Box und HA erkennen damit Gleichheit.
- **Reihenfolge = Vorrang.** `ordner` ist der relative Ordnername auf dem NAS (kann von der ID abweichen, `data-model.md` 5). `folgen` nur bei
  Folgen-Zielen. `ordner` und `folgen` sind **Dateinamen, keine Muster**.
- **Größe:** höchstens **256 KiB** je Nachricht (neue Ausnahme in `mqtt-v1.md` 1, eigene Prüfung auf der Box, getrennt von `MAX_KONFIG`
  und `tobibox/config`). HA misst die tatsächlich veröffentlichten (kompakten) Bytes und **kürzt am Ende der Reihenfolge**
  (niedrigster Vorrang), setzt `gekuerzt: true` und warnt in der HA-Oberfläche („Auswahl gekürzt“). Die Zahl der Einträge ist durch die Bytes begrenzt,
  nicht durch eine feste Zahl (bei rund 150 Bytes je Eintrag etwa 1 700). `konfig_zu_gross` darf nie von der Auswahl ausgelöst
  werden, weil sie nicht in `config.json` steht.
- **Namen, die JSON nicht trägt** (ungültiges UTF-8, `surrogateescape`) lässt HA weg und meldet es.
- **Prüfung getrennt von `config`:** `validiere_konfig` und `pruefe_konfig` kennen die Auswahl nicht; ein Fehler darin kann die Zuordnungen nicht verwerfen (GB-6). Die Box
  parst sie mit einer eigenen Funktion `parse_auswahl` (5.1).
- **Mosquitto (`mqtt-v1.md` 7):** Das Konto jeder Box darf `tobibox/auswahl` **lesen**, nie schreiben; die HA-Integration darf schreiben. Die Zeile in `pattern`
  und die Leserechte (`mqtt-v1.md` Kopf, Änderung 09.11.) werden ergänzt; Installationsskript und Beispielkonfiguration nachziehen.
- **Nicht im Export:** Die Auswahl wird nie exportiert und nie aus einer Datei gelesen (`konfig/aus_export`, `liste/neu_ausrollen`
  rechnen sie neu, GH-5).

### 4.6 `auf_boxen`, `auswahl_alter` und der HA-Speicher

**`auf_boxen` (GH-14):** Felder `auf_boxen` (bool) und `auf_boxen_am` (ISO) in `Serie` (`media.py:106-130`), in `bekannt` (`media.py:248-250`) und `to_json`;
ungültiger Wert gilt als fehlend (wie `alter_hand`). **Zusammenführen:** hat Quelle oder Ziel ein Häkchen, hat es das Ziel (mit dem älteren `auf_boxen_am`). **Papierkorb:** das Häkchen
geht mit (`media.py:1584`) und kommt zurück. **Überraschungs-Serie:** ein Häkchen ist sinnlos, Befehl 67 meldet `ueberraschung_immer`.
Befehl 67 `tobibox/serie/auf_boxen_setzen` (Recht `alltag`, R3): Eingaben `serie_id`, `auf_boxen` (bool); Fehler `serie_nicht_gefunden`, `ueberraschung_immer`; idempotent; Antwort
Kurzform der Serie (wie Befehl 66, `media.py:1101-1120`); Mengenschutz für `alltag` über `schutz.py` wie bei anderen Massenbefehlen. Er ändert die Auswahl, nicht die Konfiguration.

**`auswahl_alter` (GH-8, R3):** Wert 0 bis 18 (Eintrags-Alter, `media.py:200`) oder `null` = aus (F6); Recht **`admin`** (wie `lesezeichen_tage`, `hub.py:1039-1040`). Speicherort: **nicht**
in `config.json`, sondern in der HA-eigenen Datei **`auswahl.json`** im Datenordner der Integration (P2): `auswahl_alter`, Revisionszähler, `liste_id`-Bezug, zuletzt veröffentlichte Auswahl
(für den 1-%-Vergleich) und die Zähler „fehlt in Prüfung“ (4.3). Folge: nicht im Export und nicht in früheren Ständen; ein Konfliktschutz mit `erwartet_revision` ist für die Altersgrenze nicht nötig
(GH-6 entfällt, weil die Konfigurations-Revision sich nicht ändert). `einstellungen/get` und `einstellungen/set` reichen den Wert durch (Schema `websocket_api.py:786-796`). Das Blatt „Alter festlegen“
bietet 0 bis 12 an (`serie.js:565`); die Altersgrenze erlaubt 0 bis 18.

## 5. Die Box

### 5.1 Auswahl lesen, prüfen, speichern, zusammenfassen

- **Lesen:** `ha.py` abonniert `tobibox/auswahl` (eigene Größenprüfung, 256 KiB). Neue Revision nach der Regel `mqtt-v1.md` 5.2; Eine leere oder
  fehlende Nachricht ändert nichts (P7). Die Auswahl und der Stand ihrer Umsetzung liegen in `var/auswahl.json` (Rechte 600, atomar geschrieben, `data-model.md` 1.6, nur bei Annahme, Sync-Ende und
  Warten auf Bestätigung, 1.7). Beim Start liest die Box die Datei, auch ohne Netz.
- **Prüfen (`parse_auswahl`, nicht in `validiere_konfig`, GB-6):** Ergebnis „gültig / ungültig / fehlt“. Einzelne ungültige Einträge werden übersprungen und gemeldet; `auswahl_ungueltig` nur, wenn gar kein gültiger Eintrag bleibt.
  `ordner` ist gültig, wenn: nichtleer, höchstens 255 Bytes, kein `/`, kein `\`, nicht `.` oder `..`, kein Steuerzeichen, kein `.`, `@`, `#`, `$` oder `_` am Anfang, nicht `eingang`
  (ohne Rücksicht auf Groß/Klein; `library.py:174`, `sync.py:88`). Dasselbe gilt für `folgen` (Dateiname ohne `/` und `\`). Das schützt auch gegen `../` beim Löschen.
- **Zusammenfassen je `ordner` (GB-11):** „ganz“ gewinnt, sonst Vereinigung der Folgen; doppelte `ordner` zählen einmal.
- **Namen:** Alle Namen werden **unverändert** verglichen (kein `casefold`, keine Normalisierung; rsync vergleicht genau). Jeder Name im Filter geht durch `_maskiere` (`sync.py:181-183`), das `*`, `?`, `[` und `\` maskiert
  (Probe: `a[1]*` ohne Maskieren wird nicht übertragen).

### 5.2 Plan: Größen, Platz, genommen und weggelassen

1. **Quelle prüfen:** der vorhandene Lauf `--list-only -r` (`sync.py:369`) liefert **echte Größen je Datei**; daraus bestimmt die Box Größe und Zahl der Dateien je Ordner und je Folge. Sie ignoriert
   die `bytes` von HA (GB-8).
2. **Nicht gefunden (GB-9):** Fehlt ein Ordner der Auswahl auf der Quelle, bekommt er den Grund `nicht_gefunden`: er kommt nicht in den Filter, zählt als weggelassen (mit Grund) und für das Aufräumen als **genommen**
   (nichts löschen, was das NAS gerade nicht liefert). Ein ausgewähltes Folgen-Ziel, dessen Folge fehlt, wird ebenso behandelt.
3. **Platz:** `frei` = `os.statvfs(...).f_bavail × f_frsize` (GB-8). `lokal_i` = was von Eintrag i schon lokal liegt (Größe der Dateien; `max(0, soll_i − lokal_i)` für den Bedarf, GB-8 c).
   Dateien in `.rsync-partial` und `.rsync-tmp` zählen als belegt, solange sie nicht entfernt sind (5.3 Schritt 0, GB-16).
4. **Verdrängen (R4, F3):** Die Box geht die Liste **streng der Reihe nach** durch und nimmt Eintrag i, solange `Summe(soll der genommenen Einträge) + reserve ≤ Kapazität`.
   Kapazität = `frei` + alles, was die Box löschen darf (jeder lokale Ordner, der nicht die spielende Serie ist und keinen Punkt, `@`, `#`, `$` am Anfang hat). Das heißt: Was einen höheren Vorrang hat, verdrängt
   Niedrigeres, auch Abgewähltes und früher Weggelassenes. Der erste Eintrag, der nicht passt, und alle danach werden **weggelassen**; keine Lücken mit kleineren späteren Einträgen (F3), Ausnahme siehe Frage O1.
   Ein Eintrag, der Dateien enthält, die ein früherer Eintrag schon zählt (gemischter Fall, P5), zählt nur den Rest. Die spielende Serie zählt mit ihrer lokalen Größe als belegt.
5. **Löschliste:** (a) **Abgewähltes** (lokale Ordner und Folgen, die nicht in den genommenen Einträgen stehen und nicht `nicht_gefunden`-Einträge sind) wird immer gelöscht; (b) **Weggelassenes**, das schon da ist, nur so viel, wie
   für den Bedarf der genommenen Einträge nötig ist, in der Reihenfolge niedrigster Vorrang zuerst, größte zuerst. Ein weggelassener Eintrag, den der Platz nicht verdrängt, bleibt liegen.
6. **`fehlt_mb`** = Summe der Größen der weggelassenen Einträge (Platz, der zusätzlich nötig wäre, damit alles passt).
7. **Löschgrenze (R2):** die Summe der Bytes der Löschliste (a und b) wird gegen die Bytes der Medien auf der Box gehalten, siehe 5.4.

### 5.3 Ablauf

0. **Vorarbeit:** liegen gebliebene `.loeschen-*` und `.rsync-tmp` entfernen; in `.rsync-partial` Dateien entfernen, die zu keiner Datei der genommenen Auswahl passen oder älter als 3 Tage sind (GB-15, GB-16).
1. Auswahl prüfen und zusammenfassen (5.1), Quelle prüfen und Plan rechnen (5.2); Löschgrenze (5.4).
2. **Löschen vor dem Holen nur wenn nötig (F5, GB-4):** Reicht `frei` nicht für den Bedarf der genommenen Einträge, löscht die Box vorab so viel aus der Löschliste, wie nötig ist (Abgewähltes zuerst, dann Weggelassenes in
   der Reihenfolge von 5.2 Punkt 5). Das geschieht erst nach erfolgreicher Quellprüfung (die Quelle war erreichbar) und nach dem Trockenlauf mit denselben Filtern (`sync.py:378-398`, Größe als Sicherheitsnetz). Weicht der
   Trockenlauf von der Rechnung ab, endet der Lauf mit `kein_platz` und ohne Löschen.
3. **Holen:** ein rsync wie heute (`sync.py:475-504`, `--partial-dir`), aber der Filter steht in einer Datei `var/auswahl.filter` (`--include-from`, Rechte 600, atomar geschrieben, GB-17). **Reihenfolge der Regeln (GB-1, GB-2):**
   (1) Ausnahme für die spielende Datei, (2) `AUSSCHLUESSE`, (3) `NIE_AUF_DIE_BOX`, (4) Includes der Auswahl, (5) als **letzte Regel `--exclude=*`** (nicht `/*`: nur so bleiben Geschwister-Folgen und Folgen-Ordner eines
   Folgen-Ziels draußen). Includes: je ganzem Eintrag `+ /<ordner>/` und `+ /<ordner>/***`; je Folgen-Ziel `+ /<ordner>/`, `+ /<ordner>/serie.json`, `+ /<ordner>/<folge>` (bei Folgen-Ordnern zusätzlich `+ /<ordner>/<folge>/***`).
   `--delete` bleibt und wirkt nur innerhalb der eingeschlossenen Ordner (nicht Ausgeschlossenes ist vor `--delete` geschützt, ohne `--delete-excluded`). Der 20-%-Schutz zählt Dateien **in den eingeschlossenen Ordnern** (Nenner, GB-18);
   greift er (`zu_viele_loeschungen`), meldet die Box „wartet auf Bestätigung“ mit Grund `rsync` (5.4), statt für immer zu blockieren.
4. **Aufräumen:** Rest der Löschliste (a) löschen. **Ein Ordner wird gelöscht, indem er zuerst in `.loeschen-<n>` umbenannt** (ein Dot-Ordner, den MPD und die Bibliothek nicht sehen) **und dann rekursiv entfernt wird** (GB-15). Direkt vor jedem Ordner
   fragt die Box `currentsong` **und** `playlistinfo` neu: Liegt die spielende Datei oder irgendein Eintrag der Warteschlange im Ordner, bleibt er bis zum nächsten Sync. Zwischen den Ordnern wird auf `akku_tiefstand` und `dienst_beendet` geprüft, **nicht**
   auf `netz_weg` (Aufräumen braucht kein Netz). In einem Folgen-Ziel-Ordner löscht die Box nur Audiodateien und Unterordner mit Audio (Regel `library.py:177-206`), die nicht in der Vereinigung stehen; `serie.json`, Cover und
   unbekannte Dateien bleiben. Aufräumen ist idempotent und nach Abbruch jederzeit wiederholbar.
5. **Neu einlesen:** MPD `update` (`sync.py:431`) und Bibliothek neu laden. `SyncFertig.geloescht` zählt rsync **und** Aufräumen (damit die Bibliothek nach reinem Aufräumen neu lädt, `app.py:558-568`, GB-10); neues Feld
   `SyncFertig.weggelassen` (Anzahl, Standardwert 0).
6. **Stand schreiben** (`var/auswahl.json`, 5.6).

### 5.4 Löschgrenze und Bestätigung (R2)

- **Grenze:** Würde ein Lauf mehr als **25 %** der Bytes der Medien auf der Box löschen (Löschliste aus 5.2, Verdrängen und Aufräumen zusammen; Nenner = Bytes aller Medienordner auf der Box ohne Dot-Ordner), **ändert er nichts** und
  setzt den Status „wartet auf Bestätigung“ (5.6). Auch das Holen entfällt in diesem Lauf (einfach und vorhersehbar, Frage O5). Ein Lauf auf leerer oder fast leerer Karte (erster Sync) löscht nichts und wartet nie.
- **Bestätigung:** Neuer Box-Befehl `loeschen_bestaetigen` über `tobibox/<box>/cmd` (`mqtt-v1.md` 3.7, mit Quittung und Fehlercode): Felder `revision` (der Auswahl), `bytes`, `anzahl`. Die Box nimmt ihn an, wenn Revision, Bytes und Anzahl
  genau dem **wartenden** Plan entsprechen, sonst Fehler `stand_veraltet`. Sie merkt sich die Bestätigung in `var/auswahl.json` und startet einen Sync (`SyncStarten("loeschen_bestaetigt")`); die Bestätigung gilt für diese Revision, bis der Plan ausgeführt ist.
  Ändert sich die Auswahl vor der Bestätigung, verfällt das Warten und die Box rechnet neu.
- **Auch beim rsync-Schutz** (`zu_viele_loeschungen`, 5.3 Schritt 3): gleicher Mechanismus mit Grund `rsync`; die Bestätigung erlaubt einen einmaligen Lauf ohne den 20-%-Schutz.
- **HA:** zeigt „Box 1 will 12,3 GB (31 Einträge) löschen“ mit Knopf „Bestätigen“ (Befehl 68 `tobibox/auswahl/loeschen_bestaetigen`, Recht `admin`, Frage O4) und rechnet nichts anderes mehr. Die Altersgrenze zeigt vor dem Speichern, was
  wegfällt (6).
- **Bei Wechsel von `liste_id`:** die Grenze gilt unverändert; es wird nie ohne Bestätigung viel gelöscht (GB-3).
- **Ersatzlos entfallen:** Karenz über zwei Syncs (GB-3 b), die R2 überflüssig macht.

### 5.5 Auslöser und Verdrahtung

**Auslöser:** wie heute (Takt, Netz neu, Lader, Andocken, HA-Befehl, `ziel_fehlt`); `sync_erlaubt` (Netz, Akku, `syncregel.py:21-33`) gilt unverändert. Neu: Eine **neue Auswahl-Revision** löst `SyncStarten("auswahl_neu")` aus, wenn sich der Plan gegenüber der
Bibliothek ändert (ein ausgewählter Eintrag fehlt, ein nicht ausgewählter ist noch da). Mehrere `konfig_neu` und `auswahl_neu` kurz hintereinander fasst die Box zu einem Lauf zusammen. `ziel_fehlt` und `auswahl_neu` zählen **nur Einträge, die
der letzte Lauf nicht bewusst weggelassen hat**; je Auswahl-Revision gibt es danach eine kleine Sperre, damit sich das nicht endlos wiederholt (GB-12). Ein Tobie, dessen Ziel noch nicht in der gültigen Auswahl steht, löst `ziel_fehlt` nicht aus
(die Auswahl folgt gleich, 4.3).

**Verdrahtung (GB-13):**
- `ha.py` liest `tobibox/auswahl` und meldet neue Ereignisse `ev.AuswahlNeu`; ein eigener Speicher (`var/auswahl.json`) hält Auswahl und Stand. `ev.Konfig` bleibt unverändert, `_KONFIG_FELDER` (`store.py:632-635`) und `validiere_konfig` kennen die Auswahl nicht.
- `Sync.__init__` (`sync.py:196-210`, `app.py:269-274`) bekommt einen Haken `auswahl=lambda: …` und Zugriff auf die lokale Bibliothek.
- Der Vergleich „Auswahl gegen Bibliothek“ liegt in `app.py` (Haken, nicht im Kern) und löst `SyncStarten("auswahl_neu")` aus.
- Nachzuziehen: Literale und Felder `SyncStarten.grund` (`events.py:675`), `SyncBedarf.grund` (`events.py:499`), `idle.py`, `core-interface.md` 3.6 und 4, `status.als_dict` (`status.py:116`), `ha.py` `zusatz`, `SyncFertig(neu, geloescht, weggelassen)`.

### 5.6 Was die Box meldet

Neue Felder im Status (`mqtt-v1.md` 3.3; klein halten, der Status ist retained und wird bei jeder Änderung gesendet, `MAX_NACHRICHT` 64 KiB, GH-17):

- `speicher_gesamt_mb` (Größe des Medien-Dateisystems).
- `auswahl`: `{ "revision": 17, "auswahl_id": "…", "genommen": 120, "weggelassen_anzahl": 4, "weggelassen_beispiele": ["…"], "nicht_gefunden_anzahl": 0, "fehlt_mb": 3100, "wartet": null }`.
  `weggelassen_beispiele` hat **höchstens 20** Serien-IDs. Die volle Liste braucht HA nicht, weil sie aus der Auswahl und `genommen` folgt (alles ab Position `genommen` ist weggelassen; gilt bei F3 streng; mit der Ausnahme O1
  ergänzt die Box `weggelassen_anzahl`). `wartet`: `null` oder `{ "revision": 17, "bytes": 13200000000, "anzahl": 31, "grund": "auswahl" | "rsync" }`.
- Der Stand liegt in `var/auswahl.json` (5.1) und bleibt über Neustarts erhalten; vor dem ersten Lauf nach einem Neustart meldet die Box den gespeicherten Stand, nicht `null`. `null` nur, wenn nie eine Auswahl umgesetzt wurde.

Neue Abbruchgründe (`core-interface.md`): `auswahl_ungueltig` (P8); `kein_platz` bleibt für den Fall, dass schon der erste Eintrag (Überraschungs-Serie) nicht passt oder der Trockenlauf abweicht (5.3 Schritt 2);
`wartet_bestaetigung` (kein Fehler, ein Ergebnis). Log: Für Folgen-Ziel-Ordner schreibt die Box eine zusammenfassende Zeile statt je fehlender Folge `folge_fehlt` (`library.py:261-263`, GB-19).

### 5.7 Lesezeichen und „Gehört“

Ändern sich nicht. Zeiger hängen an Serien-ID und Folgenname (`data-model.md` 3: „Ein Eintrag für eine Serie oder Folge, die es nicht mehr gibt, bleibt stehen“) und werden beim Löschen nicht angefasst; kommt der Eintrag
zurück, gilt der Zeiger wieder, mit dem Ablauf `lesezeichen_tage`. „Gehört“ liegt in HA (`gehoert.sqlite`) und hängt an Serie und Folge, nicht an Dateien; der Puffer `gehoert.json` der Box nennt ebenfalls nur IDs
(S7 erfüllt ohne Code).

## 6. HA-Seite

- **Häkchen** „Auf die Boxen“ auf der Serien-Seite (`serie.js`, neben „Alter festlegen“), Befehl 67.
- **Bibliothek:** neue Filter „Auf den Boxen“ (alle Einträge der Auswahl, mit Grund als Plakette: Tobie, Häkchen, Alter, „Auf Box: neu“) und „Weggelassen“. **Weggelassen = auf mindestens einer Box weggelassen**
  (Vereinigung; GH-16). Bei einem Folgen-Ziel steht `auswahl_umfang: "folge"`; die Plakette sagt dann „nur Folge“.
- **Einstellungen** (`geraete.js`): Feld Altersgrenze (nur `admin`). `einstellungen/set` kennt dazu `nur_pruefen: true`: Antwort `entfaellt: { anzahl, bytes }` ohne zu speichern; die Seite zeigt bei einem Verlust ab 10 % der
  Auswahl „Das nimmt N Einträge (X GB) von den Boxen“ und fragt nach (GH-10). Darunter eine Zeile „Auswahl: 312 Einträge, 41,2 GB“ und je Box „passt“ oder „es fehlen 3,1 GB, 4 Einträge weggelassen“.
- **Warnung (S5):** Meldet eine Box `weggelassen_anzahl > 0`, zeigt die Startseite (`start.js`) einen Hinweis mit Link auf den Filter „Weggelassen“. Ebenso „Auswahl gekürzt“ und „Box wartet auf Bestätigung“ (Knopf „Bestätigen“, Befehl 68).
- Neue Fähigkeit `auswahl` (WS 14.1, am Ende von `FAEHIGKEITEN`; deckt Befehle 67 und 68, `auswahl_alter`, `nur_pruefen`, die neuen Filter und die Warnungen).

**Neue und geänderte Ausgaben (GH-16):**

| Wo | Feld oder Befehl | Typ | Recht | Ereignis |
|---|---|---|---|---|
| Befehl 67 `serie/auf_boxen_setzen` | `serie_id`, `auf_boxen` → Kurzform | neu | `alltag` | `serien.geaendert` (vorhanden) |
| Befehl 68 `auswahl/loeschen_bestaetigen` | `box`, `revision`, `bytes`, `anzahl` | neu | `admin` | `boxen.geaendert` |
| `einstellungen/get` | `auswahl_alter`, `auswahl: { revision, anzahl, bytes, gekuerzt }` | neu | `lesen` | `auswahl.geaendert` (neu) |
| `einstellungen/set` | `auswahl_alter`, `nur_pruefen` → `entfaellt` | neu | `admin` | `auswahl.geaendert` |
| `boxen/list` (Box-Objekt) | `auswahl` aus dem Status (Zahlen, `wartet`) | neu | `lesen` | `boxen.geaendert` |
| `serien/list` | Filter `auf_boxen`, `weggelassen`; Kurzform `auf_boxen`, `auswahl_grund`, `auswahl_umfang` (`ganz` oder `folge`) | neu | `lesen` | — |

## 7. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

| Vertrag | Änderung |
|---|---|
| `mqtt-v1.md` 1, 2, 3 | neues Thema `tobibox/auswahl` (retained, HA → Boxen) mit Schema 4.5, Größe 256 KiB eigene Obergrenze; Themenbaum 2 |
| `mqtt-v1.md` 3.3 | Status `speicher_gesamt_mb` und `auswahl` (5.6) |
| `mqtt-v1.md` 3.7 | Box-Befehl `loeschen_bestaetigen` mit Fehlercode `stand_veraltet` |
| `mqtt-v1.md` 5, 6.2 | Revision und Listen-ID gelten auch für `tobibox/auswahl`; Discovery: Sensor „Auswahl“ (Zahl, kleine Attribute unter 16 KB), Taste „Löschen bestätigen“ nicht nötig (läuft über HA-Oberfläche) |
| `mqtt-v1.md` 7 | Leserecht des Box-Kontos auf `tobibox/auswahl`, Schreibrecht der Integration; Zeile in `pattern`; Installationsskript und Beispiel nachziehen |
| `data-model.md` 1.6, 1.7 | neue Datei `var/auswahl.json` und `var/auswahl.filter` der Box, Schreibregeln und Schreibbudget; `auswahl.json` der HA-Integration |
| `data-model.md` 5 | `serie.json`: `auf_boxen`, `auf_boxen_am`, `folgen_info.<f>.eingang_am` (optional; die Box ignoriert sie; Zeile 623 erweitern); `ordner`/`folgen` im Thema sind Dateinamen, keine Muster |
| `data-model.md` 2 | **keine** Änderung an `config.json` (R1) |
| `ha-websocket-v1.md` | Befehle 67 und 68 (Übersicht `:392`, Stufentabelle `:245`, Beschreibung 3.15 und Fehlercodes); `einstellungen/get|set` (3.11, `:1401`) mit `auswahl_alter`, `nur_pruefen`, `entfaellt`; `boxen/list`; `serien/list` Filter und Kurzform; Fähigkeit `auswahl` (14.1, `:3005`); Ereignis `auswahl.geaendert` |
| `core-interface.md` 3.6, 4 | `SyncBedarf("auswahl_neu")`, `SyncStarten("auswahl_neu" und "loeschen_bestaetigt")`; Abbruchgrund `auswahl_ungueltig`; `SyncFertig.weggelassen` und `geloescht` inklusive Aufräumen; `ev.AuswahlNeu`; Ergebnis `wartet_bestaetigung` |
| `docs/designs/altersfilter.md` | Nachtrag zu Nicht-Ziel „Änderungen an Box, MQTT oder Sync“ (Zeile 22): Die Altersgrenze der Auswahl wirkt auf Box und Sync, die Filter der Bibliothek weiterhin nicht |
| `docs/designs/box-software.md` | Baustein Sync: „spiegelt den ganzen Ordner“ ersetzen durch Auswahl (P7 für den Rückfall) |
| `docs/designs/ha-oberflaeche.md` | Seiten Bibliothek, Serie, Geräte, Start (Filter, Häkchen, Altersgrenze, Warnungen, Bestätigen) |

## 8. Tests (Auszug)

- **HA, rein:** Auswahl aus Zuordnungen, Häkchen, Alter, Neu; Vorrang und Reihenfolge je Stufe (jüngste Zuordnung zuerst; Zuordnung ohne `angelegt_am`); Doppelte; Folgen-Ziele, mehrere Folgen einer Serie, gemischter Fall;
  Überraschung immer, bei `mehrere` alle; **zweimal rechnen = eine Revision**; 1-%-Regel gegen den zuletzt veröffentlichten Wert; Ablauf nach 30 Tagen (Uhr als Parameter); **kein Rechnen ohne `geprueft_am`/Zustand ok**; Prüfung mit
  unlesbarem Ordner ändert nichts; Entfernen erst nach zwei Prüfungen, sofort bei Papierkorb/Zusammenführen; **Kürzen bei 256 KiB** mit 2 000 Einträgen und langen Umlaut-Namen, `gekuerzt` und Warnung;
  `aus_export` und `neu_ausrollen` rechnen neu und übernehmen nie eine Auswahl aus einer Datei; Zusammenführen mit Häkchen; `eingang_am` ungültig = fehlt; `einstellungen/set` mit `nur_pruefen`; Rechte von 67, 68 und `auswahl_alter`.
- **Box, rein:** `parse_auswahl` (Prüfregeln, ungültige Einträge einzeln, `../`, `eingang`, Groß/Klein); Zusammenfassen je Ordner; **Platzrechnung** mit `f_bavail`, `max(0, …)`, Verdrängen, Löschreihenfolge, Reste in `.rsync-partial`;
  **Filterdatei in genau der Reihenfolge von 5.3** (GB-1); Sonderzeichen `[`, `*`, `?`, `\`, Leerzeichen am Ende, `-` am Anfang, Umlaut NFC und NFD; `nicht_gefunden`; Löschgrenze 25 % (knapp darunter/darüber), Bestätigung mit
  falscher Revision; Aufräum-Liste (nie Dotfiles, nie die spielende Serie, nie bei ungültiger Auswahl); nur Audio im Folgen-Ziel-Ordner; Statusgröße; `weggelassen_beispiele` begrenzt.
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
| AW5 | Abnahme am Mac (Simulation) und am Pi mit echter Bibliothek | mit Tobias |

## 10. Entschieden (Fragen F1 bis F6, Tobias, 01.12.)

| Nr. | Frage | Entscheidung | Wo im Entwurf |
|---|---|---|---|
| F1 | Neue Folge in alter Serie: ganze Serie als „neu“? | ja, die **ganze Serie** gilt 30 Tage als neu | 4.4 |
| F2 | Tobie auf eine Folge: nur diese oder ganze Serie? | **nur die Folge** (plus `serie.json`) | P5, 4.1, 5.3 |
| F3 | Platzmangel: kleinere spätere Einträge noch nehmen? | **nein**, streng nach Vorrang | 5.2 (Ausnahme O1 ist offen) |
| F4 | Filter „neu“ (14 Tage) und Auswahl-Neu (30 Tage) angleichen? | **getrennt lassen** | 4.4, 6 |
| F5 | Reicht der Platz erst nach dem Löschen: zuerst löschen? | **ja, zuerst Abgewähltes löschen**, dann holen (nur wenn nötig) | 5.3 Schritt 2 |
| F6 | Vorgabe der Altersgrenze | am Anfang **aus** | 4.6 |

## 11. Offen für Tobias

Befunde, die eine Entscheidung brauchen, die S, F und R nicht decken. Der Entwurf gilt mit dem Vorschlag, bis Tobias anders entscheidet.

| Nr. | Frage | Vorschlag PL | Befund |
|---|---|---|---|
| O1 | Passt ein großes Tobie-Ziel nicht, bräche F3 alle späteren Einträge ab, auch kleinere Tobie-Ziele. Innerhalb der Stufen `immer` und `tobie` überspringen und weiternehmen? Ab `haekchen` bleibt es streng (F3). | ja, nur innerhalb `immer` und `tobie` (S3 „sofort holen“); dann meldet die Box die Zahl der weggelassenen Einträge selbst | GB-12 |
| O2 | Reihenfolge in `haekchen` und `alter` (4.1 Tabelle): „ältere zuerst“ nach `auf_boxen_am` bzw. `angelegt_am`, damit neue Einträge nichts verdrängen. Bei `tobie` gilt R4 (jüngste zuerst). Passt das? | ja | GH-11 |
| O3 | Die Bibliothek kam im November in HA; fast jede Serie gilt dann in den ersten Wochen als „neu“ (30 Tage), die Stufe nützt zum Start nichts. Vor dem ersten Sync Verteilung von `angelegt_am` am NAS prüfen; Soll `neu` erst ab einem Stichtag (Einführung der Funktion) zählen? | Verteilung prüfen; Stichtag = Tag der Freigabe | GH-13 |
| O4 | Wer darf in HA das Löschen bestätigen (Befehl 68)? | `admin`, wie die Altersgrenze | R2 (neu) |
| O5 | Wartet die Box auf Bestätigung, tut sie in diesem Lauf **gar nichts** (auch kein Holen von Tobie-Zielen, die ohne Löschen passen). Soll sie dennoch holen, was ohne Löschen passt? | nein, nichts (einfach); Tobias bestätigt dann zügig | R2 |
| O6 | Es gibt keinen bewussten „Spiegelmodus“ mehr, sobald die Box eine Auswahl gesehen hat (P7). Für eine spätere größere Karte: Schalter „Alles spiegeln“ in HA? | später, nicht in diesem Stand | GH-5 |
| O7 | Speicherort der Altersgrenze: eigene Datei `auswahl.json` in HA (nicht im Export, nicht in früheren Ständen, 4.6). Recht gilt R3. Ok? | ja | GH-8 |

## 12. Risiken

| Risiko | Folge | Gegenmittel |
|---|---|---|
| Gültige, aber falsche Auswahl (neue Liste, leere Bibliothek, Altersgrenze versehentlich geändert) löscht viel | Box fast leer, Kinder unterwegs ohne Hörspiele | Löschgrenze 25 % mit Bestätigung (5.4); HA rechnet nur auf vollständiger Prüfung (4.3); Vorschau bei der Altersgrenze |
| Ordnername auf dem NAS ändert sich oder fehlt | Eintrag nicht gefunden, alte Kopie würde gelöscht | `nicht_gefunden` (5.2): nichts löschen, was das NAS nicht liefert |
| Filter-Fehler (Reihenfolge, Maskierung) holt Cover oder die ganze Serie | Platz weg, Systemdateien auf der Box | Regelreihenfolge mit `--exclude=*` am Ende, Maskierung, Test mit Probebaum (5.3, 8) |
| Größenschätzung von HA weicht ab | Box holt weniger oder mehr als gedacht | Box rechnet mit echten Größen (`--list-only`), HA-Zahl nur zur Anzeige |
| Tägliche Neuberechnung erzeugt jede Nacht eine Revision | viele Syncs | Revision nur bei echter Änderung, 1-%-Regel (4.3) |
| Die gerade spielende Serie wird abgewählt | Abbruch mitten im Hören | nie löschen, `currentsong` und `playlistinfo` direkt vor jedem Ordner (5.3) |
| Abbruch mitten im Löschen (Akku, Neustart) | halbe Ordner in der Bibliothek | Umbenennen in `.loeschen-<n>`, Wiederaufsetzen am Anfang des nächsten Syncs |
| Auswahl zu groß für die Nachricht | Kürzung am Ende der Liste | Kürzen mit `gekuerzt`, Warnung in HA, Zuordnungen unberührt (4.5) |
| Neustart der Box vergisst den Stand | Warnung „weggelassen“ flackert | `var/auswahl.json` (5.1, 5.6) |
