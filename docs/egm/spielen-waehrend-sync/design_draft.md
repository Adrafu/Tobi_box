# Spielen während des Syncs (W1): Entwurf

Stand 04.12. · Rev. 1 · Projektleitung · EGM-Schritt 2 · Grundlage: `concepts_brief.md` (S1 bis S8, Tobias 04.12.; P1 bis P7, PL),
`fakten.md` (Bestand mit Datei:Zeile, 04.12.). Bezüge: `docs/designs/box-software.md`, `docs/designs/auswahl-je-box.md` (Rev. 3, mit B9),
`docs/protocol/core-interface.md`, `docs/protocol/mqtt-v1.md`, `docs/data-model.md`.

## 1. Ziel

Legt ein Kind einen Tobie auf, dessen Hörspiel noch nicht auf der Box ist, holt die Box **genau dieses Hörspiel zuerst** und spielt,
**sobald die Folge am Lesezeichen da ist**. Bis dahin wartet die Box sichtbar (Ton, Ring „lädt“). Geht Holen nicht oder dauert es zu
lange, spielt wie heute die Überraschung; kommt die Folge später doch, schaltet die Box von selbst um. HA ändert sich nicht.

Nicht Ziel: Streamen vom NAS; paralleles Holen; Anzeige in HA (S8); Änderungen an der Auswahl (welche Einträge auf die Box kommen).

## 2. Begriffe

- **Ziel:** Serie (Serien-Tobie) oder Folge (Folgen-Tobie) der Zuordnung eines aufgelegten Tobies.
- **Ziel-Phase:** der neue erste Teil eines Sync-Laufs, der nur das Ziel holt (Abschnitt 5). Danach folgt der **Hauptteil** (der heutige Lauf).
- **Ziel-Schritt:** ein einzelner rsync-Aufruf der Ziel-Phase für einen Teil des Ziels.
- **Warten auf Medien:** Zustand der Wiedergabe-Sitzung, in dem ein Tobie liegt, sein Ziel geholt wird und noch nichts spielt (Abschnitt 7).
- **Rückfall:** die Überraschung spielt für einen liegenden Tobie, dessen Ziel fehlt (heute der einzige Weg, `serie_fehlt`/`folge_fehlt`).
- **Folge da:** alle Dateien der Folge liegen im Medienordner und die Bibliothek ist danach neu geladen. Eine Folge ist eine Datei oder ein
  Ordner mit Tracks.

## 3. Entscheidungen

### Von Tobias (04.12., `concepts_brief.md`)

S1 Ziel zuerst, ab der Lesezeichen-Folge, spielen sobald diese da ist. S2 Bis dahin warten mit Anzeige. S3 Kommt die Folge im Rückfall,
automatisch umschalten (kurzer Ton). S4 Hört das Kind schneller als geholt wird: Pause mit Ton, weiter, sobald die nächste Folge da ist,
solange der Tobie liegt. S5 Holen geht nicht: sofort Rückfall; geht es, aber die Folge ist nach 2 Minuten nicht da: Rückfall (und S3
später). S6 Für das Ziel gilt auf dem Hotspot statt „Lader oder Akku über 50 %“ nur „Akku über der Warnung (10 %)“. S7 Ton beim
Auflegen, dann Ring „lädt“. S8 HA unverändert.

### Festlegungen der Projektleitung in diesem Entwurf (PL, 04.12.)

- **E1 Folge statt Track (ändert P1):** „Da“ gilt je **Folge**, nicht je Track. Ein Folgen-Ordner erscheint als Ganzes (5.3, eigener
  Partial-Ordner mit `--delay-updates`). Grund: Die Bibliothek liest Tracks von der Platte; ein halber Ordner sähe aus wie eine kürzere,
  vollständige Folge, und ein Lesezeichen auf einen späteren Track ginge verloren (`fakten.md` 4.5). Einzeldateien sind wie bisher
  ohnehin ganz oder gar nicht sichtbar.
- **E2 Nacheinander, nie parallel:** Die Ziel-Phase ist Teil **eines** Laufs vor dem Hauptteil. Ein laufender Lauf wird für ein neues
  Ziel abgebrochen und mit Ziel-Phase neu gestartet (wie B9, aber ohne Ruhefrist). Ein zweiter rsync neben dem laufenden ist nicht
  tragbar (`fakten.md` 1.5).
- **E3 Ziel-Phase ohne Löschen:** kein `--delete`, kein Trockenlauf der ganzen Auswahl, keine 25-%-Grenze, kein Vorab-Löschen. Passt das
  Ziel nicht in den freien Platz, gilt „geht nicht“ (S5); der Hauptteil kann danach nach den Regeln von 5.2 bis 5.4 der Auswahl Platz
  schaffen und holen (dann S3).
- **E4 Bibliothek kennt fehlende Folgen:** `Serie` bekommt die Liste der Folgen, die laut `serie.json` fehlen (`library.py` kennt sie
  schon, `fakten.md` 4.5). Nur so kann die Sitzung bei S4 „warten“ statt „Folge 1 noch einmal“ und den Zeiger richtig setzen.
- **E5 Die Sitzung erfährt „Holen läuft / geht nicht“** über ein neues Ereignis von `app` (7.1). „Folge da“ erfährt sie über
  `BibliothekGeladen` (kein eigenes Ereignis).
- **E6 Tasten im Warten:** Hauptknopf kurz, Vor und Zurück werden ignoriert (wie im Lernwarten). Abnehmen beendet das Warten (P3).
  Unter „stumm“ wird nicht gewartet: wie heute `gehalten` mit Hinweiston; geholt wird trotzdem.
- **E7 Ein Ton für Warten:** neuer Ton `holen` (kurz, freundlich, Pegel wie normale Töne nach Entscheidung J): beim Beginn des Wartens
  (S7), beim Umschalten aus dem Rückfall (S3) und bei der Pause am Folgenende (S4). Der Start nach dem Warten hat keinen eigenen Ton.

## 4. Ablauf im Überblick

1. Tobie wird aufgelegt, Ziel fehlt (Serie fehlt, Lesezeichen-Folge fehlt oder Folgen-Ziel fehlt), Ruhe nicht „stumm“.
2. Sitzung: Ton `holen`, Zustand **Warten auf Medien** mit kurzer Frist (Antwortfrist **5 s**), `SyncBedarf("ziel_fehlt", ziel)` wie heute.
3. `idle`/`app` prüfen: Ziel in der gültigen Auswahl und nicht weggelassen (P5, P6), Regel für das Ziel (S6), Platz (E3, in der Ziel-Phase).
   - Geht nicht: Ereignis **`ZielHolen(stand="geht_nicht", grund)`**: Sitzung geht sofort in den Rückfall (S5).
   - Geht: Ein Lauf mit diesem Ziel startet (oder der laufende bricht ab und startet neu, E2). Ereignis **`ZielHolen(stand="laeuft")`**:
     Frist der Sitzung wird **120 s** ab Auflegen (S5).
4. Ziel-Phase holt zuerst `serie.json` und die Lesezeichen-Folge. Danach lädt `app` die Bibliothek neu und MPD liest den Ordner ein.
   `BibliothekGeladen` mit der Folge: Die Sitzung spielt ab Lesezeichen.
5. Die Ziel-Phase holt danach die nächsten Folgen einzeln (S4), dann den Rest des Ziels in einem Schritt (5.2). Nach jedem Schritt: Bibliothek neu.
6. Danach der Hauptteil wie heute (Plan, Trockenlauf, Löschen, Holen, Aufräumen, Einlesen), aber erst nach erneuter Prüfung der normalen Regel.
7. Frist (120 s) abgelaufen, Ziel-Phase scheitert (Netz weg, Quelle fehlt, kein Platz) oder Antwortfrist (5 s) ohne Antwort: Rückfall.
   Kommt die Folge später (Ziel-Phase oder Hauptteil), schaltet die Sitzung um (S3), solange der Tobie liegt.

## 5. Sync: Ziel-Phase (`sync.py`)

### 5.1 Auslöser und Abbruch

- `SyncStarten` bekommt ein optionales Feld `ziel: (serie_id, folge | None)` (Standard `None`; Grund bleibt `ziel_fehlt`).
- **Kein Lauf aktiv:** Lauf mit Ziel starten (Regel nach 5.4).
- **Lauf aktiv, in einer Netz-Phase** (Quelle listen, Trockenlauf, Holen, oder schon Ziel-Phase für ein anderes Ziel): abbrechen mit
  Grund `ziel` (neuer Abbruchgrund, wie `auswahl_neu` aus B9) und sofort mit dem neuen Ziel neu starten. Halbe Dateien bleiben im Partial.
- **Lauf aktiv, in einer lokalen Phase** (Vorab-Löschen, Aufräumen, Einlesen): Ziel merken, nach dem Ende des Laufs sofort neuer Lauf mit Ziel
  (sie dauern Sekunden; Löschen wird nie unterbrochen).
- **Entprellung (P2):** Ein neues Ziel ersetzt ein gemerktes. Wird derselbe Tobie neu aufgelegt, während die Ziel-Phase für ihn läuft: kein Abbruch.
- Liegt die Box im Zustand „wartet auf Bestätigung“ (5.4 Auswahl), gilt die Ziel-Phase trotzdem (sie löscht nichts); die heutige Sperre
  `ziel_fehlt` im Zustand `wartet` (`app.py:771-772`) wird dafür gelockert.

### 5.2 Ziel-Schritte

Nach Schritt 0 (Vorarbeit, 5.3 Auswahl) und **vor** Schritt 1:

- **Z0 Liste:** `rsync --list-only` nur für den Ordner des Ziels (Größen der fehlenden Dateien). Platz: `frei ≥ Bytes des Ziels + Reserve`
  (für ein Folgen-Ziel nur diese Folge). Reicht es nicht: `ZielHolen(geht_nicht, kein_platz)`, Ziel-Phase endet, Hauptteil läuft.
- **Z1:** `serie.json` (falls fehlend) und die **Lesezeichen-Folge** (bei Folgen-Ziel: diese Folge). Fehlt kein Lesezeichen: Folge 1.
- **Z2 bis Z4:** die drei nächsten fehlenden Folgen in natürlicher Reihenfolge nach der Lesezeichen-Folge, je ein Schritt (für S4).
- **Z5:** alle übrigen fehlenden Folgen des Ziels in einem Schritt.
- Bei einem Folgen-Ziel gibt es nur Z0 und Z1.
- Jeder Schritt: eigene Filterdatei `var/ziel.filter` (Regeln (1) bis (3) wie `auswahl.filter`, dann nur die Includes des Schritts, dann `- *`),
  **ohne `--delete`**. Nach jedem erfolgreichen Schritt meldet `Sync` an `app` „Schritt fertig“ (intern), `app` lädt die Bibliothek neu (6.2).
- Fortschritt im Status (S8): `sync.laeuft` ist wahr, `sync.prozent` bleibt in der Ziel-Phase 0 (der Plan des Laufs steht noch nicht; Vertrag
  unverändert).

**Warum Z2 bis Z4 einzeln:** rsync holt immer alphabetisch (`fakten.md` 2), und Bibliothek und Sitzung sehen eine Folge erst nach Ende des Schritts.
Ein Schritt je Folge kostet über das Relais einige Sekunden Verbindungsaufbau; für die nächsten drei Folgen lohnt das, für den Rest nicht.

### 5.3 Ganze Folgen-Ordner

Für Schritte mit Folgen-Ordnern nutzt rsync einen **eigenen, vor dem Schritt geleerten** Partial-Ordner `.rsync-partial-ziel` (absolut,
gleiches Dateisystem) und `--delay-updates`: Die Dateien des Ordners werden erst am Ende des Schritts gemeinsam an ihren Platz gelegt (E1).
Die Falle aus `box-software.md` (flache Ablage nach Dateiname, Kollision zweier `serie.json`) greift nicht: ein Schritt holt höchstens eine
Serie, und der Ordner ist leer. Bricht der Schritt ab, wird `.rsync-partial-ziel` beim nächsten Lauf geleert (Vorarbeit).

### 5.4 Regel (S6)

- Ziel-Phase: `sync_erlaubt(..., nur_ziel=True)`: `home` immer; `hotspot`: Lader **oder** Akku über `warnung_prozent` (Konfiguration, 10 %);
  `offline`: nein. `app` reicht `warnung_prozent` an `idle` und `Sync` durch (der Kern liest keine Konfiguration).
- **Hauptteil:** vor Schritt 1 die **normale** Regel neu prüfen. Gilt sie nicht, endet der Lauf nach der Ziel-Phase mit
  `SyncAbgebrochen("regel")`; der Takt versucht es später wie heute.
- Akku-Tiefstand (5 %) bricht auch die Ziel-Phase ab (wie heute). Ein Lauf, der bei 12 % beginnt, darf bis 5 % laufen (Folge von S6, bekannt).

### 5.5 Ende und Fehler

- Ziel-Phase scheitert (Netz weg, `quelle_fehlt`, `anmeldung`, `rsync_fehler`): `ZielHolen(geht_nicht, grund)`, der Lauf endet wie heute mit
  `SyncAbgebrochen(grund)`. Schon geholte Folgen bleiben, `app` lädt die Bibliothek neu (6.2).
- Ziel-Phase fertig: `ZielHolen(fertig)` (die Sitzung braucht das für S4: „wartet“ nur, solange geholt wird).

## 6. `app` (Vermittlung)

### 6.1 Entscheidung „geht / geht nicht“

`app` bündelt, was heute an drei Stellen liegt (`fakten.md` 9, Punkt 6): Auswahl (P5: nicht in der gültigen Auswahl → `nicht_in_auswahl`;
P6: weggelassen → `weggelassen`), Regel für das Ziel (5.4 → `regel` oder `netz_weg`), Herunterfahren/Update (→ `beschaeftigt`). Ergebnis
ist genau **ein** `ZielHolen` je `SyncBedarf("ziel_fehlt")`, innerhalb von 5 s. Spätere Fehler der Ziel-Phase kommen als weiteres `ZielHolen(geht_nicht)`.

### 6.2 Bibliothek nachziehen

- Nach jedem Ziel-Schritt: MPD `update` für den Ordner des Ziels (`player._aktualisiere` gibt es, `fakten.md` 3.3), dann Bibliothek neu laden
  (seit B14 etwa 1 s) und `BibliothekGeladen` in den Kern.
- `_bibliothek_neu_laden` darf eine Anforderung während eines laufenden Ladens nicht verwerfen (`app.py:780-781`): sie wird gemerkt und danach
  nachgeholt.
- Nach **jedem** Abbruch eines Laufs, der etwas geholt hat, Bibliothek neu laden (heute nur nach Löschen, `app.py:612`).

## 7. Kern: Wiedergabe-Sitzung (`session.py`)

### 7.1 Neue Eingänge und Felder

- Ereignis **`ZielHolen(serie_id, folge | None, stand: "laeuft" | "geht_nicht" | "fertig", grund: str | None)`** von `app`.
- `Serie.fehlend: tuple[str, ...] = ()`: Folgen laut `serie.json`, die nicht auf der Platte sind (E4); gewollt weggelassene Geschwister eines
  Folgen-Ziels gehören nicht dazu (B4).
- `Zustand`: `medien_wartet_bis: float | None`, `medien_ziel: (serie_id, folge) | None`, `rueckfall_fuer: (serie_id, folge) | None`,
  `ziel_holen_laeuft: set` (Ziele mit `laeuft` ohne `fertig`/`geht_nicht`).
- `ZustandMelden.wartet_medien: bool = False` (für den Ring).

### 7.2 Zeilen der Tabelle „Wiedergabe-Sitzung“ (neu oder geändert)

| Zustand | Ereignis | Aktion | neuer Zustand |
|---|---|---|---|
| `leer`, `pausiert` | `PLACED`, Ziel fehlt (Serie, Folgen-Ziel oder Lesezeichen-Folge in `fehlend`), nicht „stumm“ | `TonSpielen("holen")`, `SyncBedarf("ziel_fehlt", ziel)`, Frist 5 s | `pausiert` + Warten |
| Warten | `ZielHolen(laeuft)` für das Ziel | Frist = Auflegen + 120 s | Warten |
| Warten | `ZielHolen(geht_nicht)`, oder Frist abgelaufen | Rückfall: Überraschung abspielen, `rueckfall_fuer` = Ziel | `spielt` |
| Warten | `BibliothekGeladen`, Lesezeichen-Folge (bzw. Folgen-Ziel) jetzt da | Abspielen ab Lesezeichen (ohne Ton) | `spielt` |
| Warten | `REMOVED` | Warten beenden | `pausiert` (ohne Tobie) |
| Warten | Hauptknopf kurz, Vor, Zurück | nichts | Warten |
| Rückfall (`spielt`, `pausiert` mit liegendem Tobie, `rueckfall_fuer` gesetzt) | `BibliothekGeladen`, Ziel jetzt da | Zeiger der Überraschung speichern, `TonSpielen("holen")`, Abspielen Ziel ab Lesezeichen (S3) | `spielt` |
| `spielt` | Folge zu Ende, nächste Folge in `fehlend` und Ziel in `ziel_holen_laeuft` | Zeiger auf **diese** nächste Folge, Track 0, speichern; `TonSpielen("holen")`, Pause | `pausiert` + Warten (ohne Frist) |
| Warten (ohne Frist, S4) | `BibliothekGeladen`, die Folge ist da | Abspielen | `spielt` |
| Warten (ohne Frist, S4) | `ZielHolen(geht_nicht)` oder `ZielHolen(fertig)` und Folge fehlt weiter | wie heutiges Folgenende: `beendet` | `beendet` |
| `leer`, `pausiert` | `PLACED`, Ziel fehlt, „stumm“ | wie heute (`gehalten`, Hinweiston), zusätzlich `SyncBedarf` | `gehalten` |

- **Zeiger bei fehlender nächster Folge (E4):** `naechste_folge` zählt `fehlend` mit (natürliche Reihenfolge aller Soll-Folgen). Ohne laufendes Holen
  gilt wie heute „nächste vorhandene Folge“ (`box-software.md`, „Zeiger auf eine fehlende Folge“).
- **Lesezeichen-Folge fehlt, Serie da:** heute spielt still eine andere Folge (`zeiger_folge_fehlt`). Neu: Steht die Folge in `fehlend`, gilt
  „Ziel fehlt“ (Warten). Steht sie nicht in `fehlend` (gewollt weggelassen), wie heute.

## 8. Ton und Ring

- Neuer Ton `holen` (E7): `events.TonSpielen`, `make_sounds.py`, `lautheit.json`, Tests (`fakten.md` 6.1). Unter „stumm“ wird nicht gewartet, also
  kein `holen` unter „stumm“.
- Neuer Ring-Zustand **`laedt`**: ein langsam umlaufender Punkt mit Schweif (Vorlage Komet aus `_aufwachen`), Farbe Blau, 12 bis 25 %, solange
  `wartet_medien`. Vorrang: unter Aufwachen, Akku, unbekannte Karte, Leser unterbrochen, Lernmodus; **vor** Pause (die 10-s-Regel der Pause gilt
  nicht). CUJ 18 in `box-software.md` ergänzen.

## 9. HA

Unverändert (S8). `mqtt-v1.md` bleibt: `sitzung` ist im Warten `pausiert`, `sync` meldet „läuft“ mit 0 % in der Ziel-Phase. Teil-Serien erscheinen
im Status und in der Bibliothek der Box, solange der Hauptteil läuft (siehe 12, Risiko R3).

## 10. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

- `core-interface.md`: `ZielHolen` (neu, 3.x und 4), `Serie.fehlend` (3.8), `SyncStarten.ziel`, Abbruchgrund `ziel`, `ZustandMelden.wartet_medien`,
  `TonSpielen` `holen`, Zeigerregel „nächste Folge zählt `fehlend` mit, solange geholt wird“ (6.3), Sitzungstabelle (9).
- `box-software.md`: Tabelle Wiedergabe-Sitzung, „Zeiger auf eine fehlende Folge“, CUJ 18 (Ring), Tonliste, Sync (Ziel-Phase, Partial-Ordner).
- `auswahl-je-box.md`: 5.3 (Ziel-Phase vor Schritt 1), 5.5 (Abbruch für Ziel, Lockerung im Zustand `wartet`).
- `mqtt-v1.md`, `data-model.md`: keine Änderung (die Filterdatei `var/ziel.filter` ist wie `auswahl.filter` eine Arbeitsdatei; in `data-model.md` 1.6
  eine Zeile, falls die Tabelle alle Dateien unter `var/` führen soll).

## 11. Tests (Auszug)

- Kern (ohne Wartezeit, `SitzungsHarnisch.takt`): alle Zeilen aus 7.2; Antwortfrist 5 s; Frist 120 s; S3 aus `spielt` und `pausiert`; S4 mit
  `fehlend`; Zeiger nie zurück auf Folge 1, solange geholt wird; „stumm“; Abnehmen; zwei Tobies nacheinander (P2).
- Sync (echter rsync-Daemon wie `test_cuj09`, `--bwlimit`): Z0 bis Z5 in der richtigen Reihenfolge; Folgen-Ordner erscheint als Ganzes; Platz reicht
  nicht → `geht_nicht`; Abbruch eines Hauptteils im Holen und in der Planphase; kein Abbruch im Löschen; Regel nach der Ziel-Phase neu.
- CUJ: Tobie auf fehlendes Hörspiel, langsames Holen: Ton, Ring „lädt“, Start nach Z1; Folgenende vor Z2: Pause, weiter nach Z2.
- Am Pi (Abnahme): über den Hotspot (Relais) messen, wie lange vom Auflegen bis zum ersten Ton des Hörspiels vergeht.

## 12. Risiken und offene Punkte

- **R1 Planphase über das Relais:** Läuft der Hauptteil gerade in Quelle listen oder Trockenlauf, bricht er ab (5.1); der neue Lauf beginnt mit
  der Ziel-Phase und wiederholt die Planphase erst danach. Kosten: eine wiederholte Liste. Nicht gemessen.
- **R2 Verbindungsaufbau je Schritt:** Z0 bis Z4 sind bis zu fünf rsync-Aufrufe; über das Relais je einige Sekunden. Messen; notfalls Z2 bis Z4
  zusammenlegen.
- **R3 Teil-Serien sichtbar:** Nach der Ziel-Phase liegt eine Serie teilweise auf der Box. `weicht_ab` (Auswahl) darf das nicht als „ausgewählter
  Eintrag fehlt“ werten und keinen weiteren Lauf auslösen; im Hauptteil kommt der Rest. Prüfen.
- **R4 `--delay-updates` am Pi** (rsync-Version) und eigener Partial-Ordner: vor dem Bau am Pi kurz gegenprüfen.
- **R5 „Gehört“ beim Umschalten:** Die kurze Überraschung im Rückfall kann als eigene Sitzung in „Gehört“ landen (wie heute im Rückfall).
- **R6 Akku:** S6 erlaubt Holen auf dem Hotspot bis zur Warnung; ein großes Ziel kann die Laufzeit unterwegs spürbar kürzen.
- **R7 Ruhezeiten:** Ton `holen` unter „leiser“ folgt der Grenze (Entscheidung J); unter „stumm“ wird nicht gewartet (E6).

## 13. Arbeitspakete (Vorschlag)

- **W1-0 Verträge** (nach Freigabe): `core-interface.md`, `box-software.md`, `auswahl-je-box.md` (Haiku je Datei, PL prüft).
- **W1-1 Sync** (Sonnet): Ziel-Phase, Schritte, Filter, Partial, Abbruch, Regel.
- **W1-2 Kern** (Sonnet): `Serie.fehlend`, `ZielHolen`, Sitzung, Zeiger.
- **W1-3 app, Ton, Ring** (Sonnet): Vermittlung, Bibliothek nachziehen, Ton `holen`, Ring `laedt`.
- **W1-4 Abnahme** am Pi mit Tobias (Hotspot und daheim).
