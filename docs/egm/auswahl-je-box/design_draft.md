# Auswahl je Box: Entwurf

Rev. 1 · 01.12. · **Entwurf** (EGM-Schritt 2) · Grundlage: `docs/egm/auswahl-je-box/concepts_brief.md`
(Entscheidungen S1 bis S8 von Tobias, 01.12.).

Bezüge: Box-Software `docs/designs/box-software.md` (Baustein Sync), Verträge `docs/data-model.md` (2 `config.json`,
3 `resume.json`, 5 `serie.json`), `docs/protocol/mqtt-v1.md` (2 Themen, 3 Konfiguration, 4 Status, Discovery),
`docs/protocol/ha-websocket-v1.md` (3 Befehle, 14.1 Fähigkeiten, 14.2 Kurzform), `docs/protocol/core-interface.md`
(Sync-Ereignisse, Abbruchgründe), Altersfilter `docs/designs/altersfilter.md`.
Code: Box `box/src/tobibox/sync.py`, `syncregel.py`, `session.py`, `idle.py`, `ha.py`, `store.py`, `status.py`,
`library.py`; HA `homeassistant/custom_components/tobibox/` `store.py`, `hub.py`, `mqtt.py`, `media.py`,
`bibliothek.py`, `eingang.py`, `websocket_api.py`, `const.py`, `frontend/seiten/bibliothek.js`, `serie.js`,
`geraete.js`.

## 1. Ziel

Die Bibliothek auf dem NAS (`tobibox/medien`, am 01.12. rund 94,7 GB) passt nicht auf die SD-Karte der Box
(59 GB). Künftig holt jede Box nur eine **Auswahl**: alles, worauf ein Tobie zeigt, alles mit Häkchen in HA,
alles bis zu einer Altersgrenze und alles, was in den letzten 30 Tagen neu eingegangen ist. Abgewähltes löscht
die Box beim nächsten Sync. Lesezeichen und „Gehört“ bleiben erhalten. Reicht der Platz nicht, gilt ein fester
Vorrang, und HA zeigt, was fehlt.

**Nicht Ziel:** verschiedene Auswahl je Box (S2), Auswahl je Kind oder Konto, Umcodieren oder Verkleinern von
Dateien, Streaming vom NAS, eine Auswahl an der Box selbst.

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| **Eintrag** | eine Serie im Sinne von `serie.json` (auch ein Einzeltitel ist eine Serie mit einer Folge, `data-model.md` 5) |
| **Auswahl** | die von HA berechnete, geordnete Liste der Einträge (bzw. Folgen), die auf die Boxen sollen |
| **Grund** | warum ein Eintrag in der Auswahl ist: `tobie`, `haekchen`, `alter`, `neu`; dazu `immer` für die Überraschungs-Serie |
| **Häkchen** | neues Feld `auf_boxen: true` in `serie.json`, gesetzt in HA (S8) |
| **Altersgrenze** | eine Zahl 0 bis 18 oder „aus“, gemeinsam für beide Boxen (S2), Einstellung in HA |
| **Eintrags-Alter** | wie im Altersfilter: `alter_hand`, sonst kleinster Shop-Wert, sonst keins (`media.py:202-209`) |
| **Neu** | in den letzten **30 Tagen** eingegangen (S4); Messgröße siehe 4.4 |
| **Platz** | auf der Box: freier Platz des Dateisystems der Medien plus der Platz, den schon vorhandene Einträge der Auswahl belegen |

## 3. Entscheidungen

### Von Tobias (01.12., Brainstorm)

S1 vier Regeln mit „oder“ · S2 beide Boxen gleich · S3 fehlendes Tobie-Ziel sofort holen · S4 neu = 30 Tage ·
S5 Vorrang Tobie > Häkchen > Alter > Neu, HA warnt · S6 Eintrag ohne Alter passt nicht zur Altersgrenze ·
S7 Abwählen löscht beim nächsten Sync, Lesezeichen und „Gehört“ bleiben · S8 Häkchen in der Bibliothek,
Altersgrenze in den Einstellungen, nur wer bearbeiten darf.

### Vorschläge der Projektleitung (PL) in diesem Entwurf

| Nr. | Vorschlag | Begründung |
|---|---|---|
| P1 | **HA berechnet die Auswahl, die Box setzt sie um.** | Nur HA kennt Häkchen, Alter, Eingang und Größen; die Box kennt nur ID, Name, Typ, Folgen (`events.py:34-48`). |
| P2 | **Transport über `tobibox/config`** (neues Feld `auswahl` in `config.json`), nicht über eine Datei auf dem NAS. | Es gibt schon Revision, Retain, Konfliktschutz, Export und Wiederholung (`hub.py:529-557`, `mqtt.py:145-159`). Beide Boxen lesen dasselbe Thema, passt zu S2. Eine NAS-Datei bräuchte einen eigenen Abruf vor dem Sync und hätte keinen Stand. |
| P3 | **HA ordnet, die Box rechnet den Platz.** HA schickt die Einträge in Vorrangfolge mit Größe; die Box nimmt sie der Reihe nach, solange der Platz reicht, und meldet, was nicht passte. | Den Platz kennt nur die Box genau; die zwei Boxen dürfen verschieden große Karten haben, ohne dass HA je Box rechnen muss. |
| P4 | **Die Überraschungs-Serie ist immer dabei** (Grund `immer`, vor allem anderen). | Sie ist der Rückfall bei fehlendem Ziel und gesperrtem Tobie (`session.py:405-436`); fehlt sie, meldet die Box heute schon `ueberraschung_ungueltig`. |
| P5 | **Körnung Eintrag**, mit einer Ausnahme: Zeigt ein Tobie auf eine **Folge** (`ziel.typ = "folge"`), kommt nur diese Folge plus `serie.json` auf die Box, nicht die ganze Serie. | Spart Platz bei großen Serien, aus denen nur eine Folge gebraucht wird. Siehe Frage F2. |
| P6 | **Abwählen löscht die Box selbst**, nach dem Holen, nur ganze Ordner bzw. Folgen, die nicht in der Auswahl sind; nie die gerade spielende Serie. | Ein `--delete-excluded` von rsync würde auch die gerade spielende Datei treffen (heute nur per `--exclude` geschützt, `sync.py:453-464`). Eigener, getesteter Code ist klarer. |
| P7 | **Ohne Feld `auswahl` verhält sich die Box wie bisher** (spiegelt alles). | Verträglich mit einer älteren HA-Integration; die Box wird nie „leer“, nur weil HA noch nichts schickt. |
| P8 | **Fehlende oder kaputte Auswahl löscht nie.** Leere Liste, unbekanntes Format oder keine gültigen Einträge: Die Box holt nichts Neues und löscht nichts, Protokoll und Status melden es. | Ersetzt für das Abwählen den 20-%-Schutz, der bei gewolltem Löschen nicht mehr passt (`sync.py:120-122`). |

## 4. Die Auswahl (HA)

### 4.1 Regeln und Vorrang

HA bildet die Auswahl so, in dieser Reihenfolge (S5, P4):

1. `immer`: die Überraschungs-Serie (genau eine, `typ = "ueberraschung"`).
2. `tobie`: jedes Ziel einer Zuordnung in `config.json` (`ziel.typ` `serie` → der Eintrag; `folge` → nur die Folge, P5).
   Gesperrte Tobies und Aktionen zählen nicht.
3. `haekchen`: jeder Eintrag mit `auf_boxen: true`.
4. `alter`: jeder Eintrag mit Eintrags-Alter ≤ Altersgrenze (nur wenn die Grenze nicht „aus“ ist; ohne Eintrags-Alter
   passt er nicht, S6).
5. `neu`: jeder Eintrag, der in den letzten 30 Tagen eingegangen ist (4.4).

Ein Eintrag, den mehrere Regeln treffen, steht nur einmal in der Liste, an der Stelle seines stärksten Grunds.
Innerhalb einer Stufe: `tobie` nach dem Alter der Zuordnung (`angelegt_am` der Zuordnung, ältere zuerst),
`haekchen` und `alter` nach Name, `neu` nach Eingang (neueste zuerst). So bleibt die Reihenfolge stabil, und
ein neuer Eintrag verdrängt in derselben Stufe nichts, was schon auf der Box ist (außer bei `neu`).

Ist ein Folgen-Ziel (P5) Teil eines Eintrags, der zugleich als Ganzes ausgewählt ist, gilt der ganze Eintrag.

### 4.2 Größe

HA kennt Bytes nur je Folge (`stat_folge`, `media.py:300-314`). Größe eines Eintrags = Summe seiner Folgen plus
`serie.json` (aufgerundet auf 4 KiB je Datei als Puffer für das Dateisystem). Größe eines Folgen-Ziels = Folge
plus `serie.json`. Zählt nur Audio in `folgen`; was rsync ohnehin ausschließt (Cover, versteckte Dateien,
`sync.py:75-83`), bleibt draußen. Die Zahl ist eine Schätzung; die Box rechnet beim Sync selbst nach (5.3).

### 4.3 Wann HA neu rechnet

Bei jeder Änderung von: Zuordnungen, Häkchen, Altersgrenze, `alter_hand`, Shop-Alter (Online-Suche),
Einsortieren, Zusammenführen, Löschen einer Serie; außerdem beim Start von HA und **einmal täglich** (damit `neu`
nach 30 Tagen ausläuft). HA veröffentlicht eine neue Revision nur, wenn sich die Auswahl tatsächlich geändert hat
(dieselbe Regel wie heute, `store.py:570-574`). Größenänderungen allein lösen keine neue Revision aus, außer ein
Eintrag ändert sich um mehr als 1 % (sonst würde jeder Scan alle 600 s eine Revision erzeugen).

### 4.4 „Neu eingegangen“

Heute gibt es nur `angelegt_am` je **Serie** (`data-model.md` 5, gesetzt beim Anlegen, `eingang.py:1210`); eine neue
Folge in einer vorhandenen Serie hinterlässt kein Datum (`eingang.py:1224-1226`). Vorschlag:

- Neues Feld `folgen_info.<folge>.eingang_am` (ISO-Zeit) in `serie.json`, gesetzt beim Einsortieren einer Folge.
  Bestehende Folgen bekommen keins (gelten als alt).
- Ein Eintrag ist `neu`, wenn `angelegt_am` oder irgendein `eingang_am` seiner Folgen jünger als 30 Tage ist.
- Körnung bleibt der Eintrag (ganze Serie), siehe Frage F1.

Der Bibliotheksfilter „neu“ in HA bleibt bei 14 Tagen (`const.py:131`); die Auswahl nutzt eine eigene Konstante
`AUSWAHL_NEU_TAGE = 30`. Siehe Frage F4.

### 4.5 Feld `auswahl` in `config.json`

```json
"auswahl": {
  "v": 1,
  "stand": "2026-12-01T18:00:00+01:00",
  "eintraege": [
    { "serie": "e2a8b6d0c397", "ordner": "ueberraschung", "grund": "immer",  "bytes": 52428800 },
    { "serie": "5e1a0c7d9b31", "ordner": "test-serie",    "grund": "tobie",  "bytes": 734003200 },
    { "serie": "8c21d5e9a0b7", "ordner": "irgendwas",     "grund": "tobie",  "bytes": 41943040, "folge": "folge-03.mp3" },
    { "serie": "7b3f2a6e8c14", "ordner": "lange-serie",   "grund": "neu",    "bytes": 2147483648 }
  ]
}
```

- `ordner` ist der relative Ordnername auf dem NAS (kann von der ID abweichen, `data-model.md` 5); die Box braucht ihn,
  um rsync zu sagen, was sie holen soll, bevor sie die `serie.json` kennt.
- `folge` nur bei Folgen-Zielen (P5).
- Reihenfolge = Vorrang. Grenze: höchstens 2 000 Einträge; mit rund 120 Bytes je Eintrag bleibt das weit unter der
  Obergrenze von 256 KiB für `config.json` (`const.py:83`).
- `pruefe_konfig` und `konfig_zu_mqtt` in HA (`store.py:205-297`) und `_KONFIG_FELDER` auf der Box (`store.py:632-635`)
  lassen heute unbekannte Felder fallen: alle drei bekommen `auswahl`.

## 5. Die Box

### 5.1 Was die Box holt

Mit `auswahl` (P7: ohne bleibt alles wie bisher):

1. **Platz rechnen (P3):** `frei` = freier Platz des Medien-Dateisystems; `belegt_i` = was von Eintrag i schon
   lokal liegt (Größe des Ordners bzw. der Folge). Die Box geht die Liste der Reihe nach durch und nimmt Eintrag i,
   solange `Summe(bytes_i − belegt_i) + reserve ≤ frei + Summe(Größe der abgewählten Ordner)`. Der erste Eintrag,
   der nicht passt, und alle danach werden **weggelassen** (ob kleinere spätere Einträge doch noch genommen werden,
   ist Frage F3).
2. **Holen:** ein rsync wie heute (`sync.py:475-504`), aber mit Filterregeln: `--include=/<ordner>/` und
   `--include=/<ordner>/***` je ganzem Eintrag; je Folgen-Ziel `--include=/<ordner>/`, `--include=/<ordner>/serie.json`,
   `--include=/<ordner>/<folge>` (bei Folgen-Ordnern zusätzlich `/<ordner>/<folge>/***`); am Ende `--exclude=/*`.
   `--delete` bleibt und wirkt nur innerhalb der eingeschlossenen Ordner; der 20-%-Schutz gilt dort weiter.
   Vor dem echten Lauf ein Trockenlauf mit denselben Filtern für die Platzprüfung (wie heute, `sync.py:378-398`).
3. **Aufräumen (P6):** Danach löscht die Box im Medienordner jeden obersten Ordner, der nicht in der genommenen
   Auswahl steht (und bei Folgen-Zielen die Folgen außer der gewählten), **nie** Ordner mit `.`, `@`, `#`, `$` am
   Anfang, nie die gerade spielende Serie (ihr Ordner bleibt bis zum nächsten Sync). Ein weggelassener Eintrag
   (Platz) wird **nicht** gelöscht, wenn er schon vollständig da ist; er bleibt, solange er Platz nicht verdrängt.
4. **Neu einlesen:** MPD `update` und Bibliothek neu laden, wie heute (`sync.py:640-653`, `app.py:555-568`).

Reihenfolge Aufräumen vor Holen? Vorschlag: **erst holen, dann aufräumen**, weil die Box so bei einem Abbruch nie
weniger hat als vorher. Reicht der Platz nur nach dem Aufräumen, löscht die Box zuerst die abgewählten Ordner mit
dem kleinsten Vorrang. Siehe Frage F5.

### 5.2 Wann die Box synchronisiert

Wie heute (Takt, Netz neu, Lader, Andocken, HA-Befehl, `ziel_fehlt`). Neu: Eine neue Konfiguration mit geänderter
`auswahl` löst `SyncBedarf("auswahl_neu")` aus, wenn ein ausgewählter Eintrag fehlt oder ein nicht ausgewählter
noch da ist. Die Regeln `sync_erlaubt` (Netz, Akku, `syncregel.py:21-33`) gelten unverändert. Mehrere
`konfig_neu` kurz hintereinander (Befund 01.12., `laeuft_schon`) fasst die Box zu einem zusammen.

### 5.3 Was die Box meldet

Neue Felder im Status (`mqtt-v1.md` 4):

- `speicher_gesamt_mb` (Größe des Medien-Dateisystems).
- `auswahl`: `{ "stand": <stand der umgesetzten Auswahl>, "eintraege": <Zahl genommen>, "weggelassen": [<serie-IDs>],
  "fehlt_mb": <Platz, der für alles gefehlt hätte> }`; `null`, solange keine Auswahl umgesetzt ist.

Neue Abbruchgründe für den Sync (`core-interface.md`): `auswahl_ungueltig` (P8). `kein_platz` bleibt für den Fall,
dass schon der erste Eintrag (Überraschungs-Serie) nicht passt.

### 5.4 Lesezeichen und „Gehört“

Ändern sich nicht. Zeiger hängen an Serien-ID und Folgenname (`data-model.md` 3) und werden beim Löschen nicht
angefasst (`store.py:382-424`); kommt der Eintrag zurück, gilt der Zeiger wieder, mit dem Ablauf `lesezeichen_tage`.
„Gehört“ liegt in HA (`gehoert.sqlite`) und hängt an Serie und Folge, nicht an Dateien. Der Puffer `gehoert.json`
der Box nennt ebenfalls nur IDs (S7 erfüllt ohne Code).

## 6. HA-Seite

- **Häkchen** „Auf die Boxen“ auf der Serien-Seite (`serie.js`, neben „Alter festlegen“), Befehl 67
  `tobibox/serie/auf_boxen_setzen` (Recht `alltag`, idempotent). Schreibt `auf_boxen` in `serie.json`.
- **Bibliothek:** neuer Filter „Auf den Boxen“ (alle Einträge der Auswahl, mit Grund als Plakette: Tobie, Häkchen,
  Alter, Neu) und „Weggelassen“ (passte nicht).
- **Einstellungen** (`geraete.js`, Befehl 36 `einstellungen/set`): neues Feld `auswahl_alter` (0 bis 18 oder `null`
  = aus, Vorgabe aus). Darunter eine Zeile „Auswahl: 312 Einträge, 41,2 GB“ und je Box „passt“ oder „es fehlen
  3,1 GB, 4 Einträge weggelassen“ aus dem Box-Status.
- **Warnung (S5):** Meldet eine Box `weggelassen`, zeigt die Startseite einen Hinweis mit Link auf den Filter
  „Weggelassen“.
- Neue Fähigkeit `auswahl` (WS 14.1, am Ende von `FAEHIGKEITEN`).
- Kurzform (WS 14.2) bekommt `auf_boxen` (nur wenn gesetzt) und `auswahl_grund` (wenn in der Auswahl).

## 7. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

| Vertrag | Änderung |
|---|---|
| `data-model.md` 2 | `config.json`: neues optionales Feld `auswahl` (4.5); ohne Feld gilt „alles“ (P7) |
| `data-model.md` 5 | `serie.json`: `auf_boxen` (bool, optional); `folgen_info.<f>.eingang_am` (ISO, optional); Box ignoriert beide |
| `mqtt-v1.md` 3, 4 | Konfiguration mit `auswahl`; Status mit `speicher_gesamt_mb` und `auswahl`; Discovery: Sensor „Auswahl“ (Zahl, Attribute) |
| `ha-websocket-v1.md` | Befehl 67; `einstellungen/get|set` mit `auswahl_alter`; Kurzform-Felder; Fähigkeit `auswahl` |
| `core-interface.md` | `SyncBedarf("auswahl_neu")`; Abbruchgrund `auswahl_ungueltig`; Sync-Ergebnis mit `weggelassen` |

## 8. Tests (Auszug)

- HA, rein: Auswahl aus Zuordnungen, Häkchen, Alter, Neu; Vorrang und Reihenfolge; Doppelte; Folgen-Ziele;
  Überraschung immer; Revision nur bei echter Änderung; Ablauf nach 30 Tagen (Uhr als Parameter).
- Box, rein: Platzrechnung (Liste, frei, belegt, Reserve), Filterregeln aus der Auswahl, Aufräum-Liste (nie Dotfiles,
  nie die spielende Serie, nie bei ungültiger Auswahl).
- Box, Integration: echter rsync gegen einen lokalen rsync-Daemon wie heute (`test_sync*`), mit Auswahl, Abwählen,
  Platzmangel, Folgen-Ziel, Abbruch mittendrin.
- CUJ: Tobie neu zugeordnet → Sync holt; Häkchen weg → nächster Sync löscht, Lesezeichen bleibt, Häkchen wieder
  → Lesezeichen gilt.
- Am Pi: echte Bibliothek, Auswahl rund 40 GB, erster Sync über Heim-WLAN.

## 9. Arbeitspakete (Vorschlag)

| AP | Inhalt | Modell |
|---|---|---|
| AW1 | Verträge nachziehen (Abschnitt 7) nach Freigabe | Sonnet |
| AW2 | HA: Auswahl berechnen (reine Funktion + Hub), `auf_boxen`, `eingang_am`, Einstellung, Veröffentlichung | Sonnet |
| AW3 | Box: Konfiguration lesen, Platzrechnung, rsync-Filter, Aufräumen, Status, Auslöser | Sonnet |
| AW4 | HA-Seite: Häkchen, Filter, Einstellungen, Warnung | Sonnet |
| AW5 | Abnahme am Mac (Simulation) und am Pi mit echter Bibliothek | mit Tobias |

## 10. Offene Fragen an Tobias

| Nr. | Frage | Vorschlag PL |
|---|---|---|
| F1 | Kommt bei einer **neuen Folge in einer alten Serie** die ganze Serie als „neu“ auf die Box, oder nur die neue Folge? | ganze Serie (einfacher, Lesezeichen und „nächste Folge“ funktionieren) |
| F2 | Ein Tobie zeigt auf **eine Folge** einer großen Serie: nur diese Folge holen (P5) oder die ganze Serie? | nur die Folge |
| F3 | Platz reicht nicht: Nach dem ersten Eintrag, der nicht passt, **kleinere spätere** noch nehmen? | nein, streng nach Vorrang (vorhersehbar) |
| F4 | Bibliotheksfilter „neu“ (14 Tage) und Auswahl „neu“ (30 Tage) angleichen? | getrennt lassen |
| F5 | Reicht der Platz erst nach dem Löschen: **zuerst löschen**, dann holen? | ja, aber nur Abgewähltes |
| F6 | Vorgabe der Altersgrenze: „aus“? | aus |

## 11. Risiken

| Risiko | Folge | Gegenmittel |
|---|---|---|
| Falsche oder leere Auswahl löscht viel | Box fast leer, Kinder unterwegs ohne Hörspiele | P8; Aufräumen nur nach erfolgreichem Holen; nie mehr als die Abgewählten |
| Ordnername auf dem NAS ändert sich zwischen Auswahl und Sync | Eintrag wird nicht gefunden | Box meldet „nicht gefunden“, nächster Revisionsstand korrigiert; rsync-Quellprüfung wie heute |
| Größenschätzung von HA weicht ab | Box holt weniger oder mehr als gedacht | Box rechnet selbst nach (Trockenlauf), meldet `fehlt_mb` |
| Täglicher Neuberechnung-Lauf erzeugt jede Nacht eine Revision | viele Syncs | Revision nur bei echter Änderung (4.3) |
| Die gerade spielende Serie wird abgewählt | Abbruch mitten im Hören | nie löschen, solange sie spielt (P6) |
