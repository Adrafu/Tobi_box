# Ladeschutz für den Akku: Design

Rev. 2.2 · 02.12. · **Angenommen (Tobias, 02.12.)**, Vertragsliste (Abschnitt 8) freigegeben (Tobias, 02.12.) · Entstehung: `docs/egm/akku-grenze/` (`concepts_brief.md` L1 bis L6, `research_pisugar.md` mit Hersteller-Doku und Messungen an Box 1, Entwurf `design_draft.md`, Goldfisch-Reviews `review_goldfisch.md` G1 bis G16 und `review_goldfisch_2.md` H1 bis H9, `resolve.md` mit PL-Festlegungen, R1 bis R5 und M2).

Bezüge: `box/src/tobibox/power.py` (`Power.pruefe`, `PiSugarStrom`, `SimStrom`), `box/src/tobibox/ha.py` (Abonnieren, Status),
`box/src/tobibox/config.py` (`[strom]`, `_STROM_SCHLUESSEL`), `box/src/tobibox/app.py`; Integration
`homeassistant/custom_components/tobibox/` (`hub.py`, `mqtt.py`, `websocket_api.py`, `const.py`, `__init__.py`, Store-Muster
`favoriten.py`), Seite `frontend/seiten/geraete.js`, `frontend/seiten/box.js`, `frontend/texte.js`. Verträge: `mqtt-v1.md`,
`ha-websocket-v1.md`, `core-interface.md`, `data-model.md`.

## 1. Ziel

Jede Box hält den **Ladeschutz des PiSugar 3** eingeschaltet. Der PiSugar begrenzt dann selbst auf etwa 80 %, statt den Akku am Lader
dauernd bei 100 % zu halten. In HA lässt sich der Schutz **je Box** ausschalten, **dauerhaft** oder **für 24 Stunden** (vor einer
Reise), über die Seite „Geräte“ und über eine Entität. HA zeigt „lädt“ nur noch, solange der Akku wirklich Strom bekommt, sonst „am
Strom“.

**Nicht Ziel:** eine frei einstellbare Grenze in Prozent (Stufe S, Abschnitt 11), Eingriffe in den `pisugar-server` oder seine
Konfigurationsdatei, Änderungen an Lader-Ton, Ring, Sync-Regel, Ein/Aus.

## 2. Begriffe

| Begriff | Bedeutung |
|---|---|
| **Ladeschutz** | Funktion der PiSugar-3-Firmware (Register 0x20, Bit 7). Setzen: `set_battery_input_protect true\|false` (Antwort `set_battery_input_protect: done`), lesen: `get battery_input_protect_enabled` (Antwort `battery_input_protect_enabled: true\|false`), beides am Pi bestätigt. Begrenzt auf etwa 80 %. Ab Werk aus, nach einem Neustart wieder aus |
| **Soll** | was HA für die Box will: `an`, `aus` (dauerhaft) oder `aus_bis` mit Zeitpunkt `bis` |
| **Ist** | was der PiSugar meldet: `true`, `false` oder `null` (unbekannt) |
| **Strom am Eingang** | wie bisher `battery_power_plugged`, Statusfeld `lader`; der Ladeschutz ändert daran nichts (Messung Schritt 2). Der HA-Sensor „Lader“ bleibt unverändert (R5) |
| **lädt** | neu: die Box schätzt, ob der Akku gerade wirklich Strom bekommt (4.5). Der PiSugar meldet das nicht: `battery_charging` bleibt mit Ladeschutz `true` |

## 3. Entscheidungen

**Tobias:** L1 erst Hardware-Ladeschutz, eigene Grenze nur bei Bedarf · L2 je Box · L3 einstellbar in HA, Seite „Geräte“ · L4 dauerhaft
aus oder 24 Stunden aus · F1 Vorgabe ohne Nachricht von HA: an · F2 umstellen dürfen alle mit Bearbeiten-Recht (`alltag`), auch
„dauerhaft aus“ (R2 bestätigt) · F3 zusätzlich eine HA-Entität je Box · R1 Box und HA zusammen bauen · R3 „lädt“ nur, solange der Akku
wirklich Strom bekommt, „am Strom“ bei voll oder an der Grenze · R4 Notregel: Akku am Strom unter 30 % → Ladeschutz aus und melden ·
**M2 bestanden** (02.12., nach der Messung an Box 1, `research_pisugar.md`): Der Akku hält mit Schutz am Strom bei etwa 80 % (etwa
3,83 V) mit schnellen, flachen Zyklen; das ist besser als dauernd 100 %, Stufe S bringt mit dieser Hardware nichts.

**Projektleitung:**

| Nr. | Festlegung | Begründung |
|---|---|---|
| P1 | Die **Box-Software** setzt den Ladeschutz, nicht der Server über `bat_protect`. | Die Box kennt das Soll, prüft das Ist und meldet beides; die Server-Datei gehört root. |
| P2 | Die Box prüft das Ist bei jeder Strom-Messung und setzt neu, wenn es abweicht (mit Rückzug, G7). | Der Schutz fällt nach einem Neustart des PiSugar auf „aus“. |
| P3 | Eigenes retained Thema je Box **`tobibox/<box>/vorgaben`** (G5). | `tobibox/config` gilt für alle Boxen; ein `cmd` verfällt und wird bei unsicherer Uhr abgelehnt. |
| P4 | **Keine Revision** im Thema (G6); die Box nimmt die letzte gültige Nachricht und meldet sie im Status zurück. | Retained liefert immer die letzte; eine Unix-Zeit-Revision sperrt nach einem Uhrfehler von HA. |
| P5 | Die 24 Stunden rechnen beide Seiten: HA stellt nach Ablauf auf `an`, die Box schaltet mit sicherer Uhr ebenfalls zurück. | Unterwegs hört die Box HA nicht; mit RTC kennt sie die Zeit. |
| P6 | Die Box merkt sich das Soll in `var/vorgaben.json`. | Unterwegs ohne HA gilt das letzte Soll. |
| P7 | Die HA-Entität ist ein `select`, den die **Integration** per MQTT-Discovery anlegt (nicht die Box). | Drei Zustände; das Soll gehört HA; hängt am selben Gerät wie die Box (H2). |
| P8 | Strom am Eingang bleibt `battery_power_plugged`; der Rückfall auf `battery_charging` bleibt. | Mit Ladeschutz bleibt `battery_charging` am Strom `true` (Messung Schritt 2). |

## 4. Box

### 4.1 Aufbau (G1, G2)

- Neues, reines Modul **`ladeschutz.py`**: Nachricht prüfen, Datei lesen und schreiben, Soll auswerten (4.2), „lädt“ schätzen (4.5),
  Notregel (4.6). Kein I/O außer der Datei; testbar ohne Pi.
- `app.py` erzeugt es und gibt es an `Power` (setzen, prüfen, Ist) und an `ha` (Nachricht hinein, Status hinaus). Uhr und `zeit_ok`
  kommen aus der vorhandenen `Zeitquelle`.
- **Schnitt (H9):** `Power.pruefe` misst wie bisher, gibt die Messung an `ladeschutz.messung(mono, akku, lader)` und fragt danach
  `ladeschutz.schutz_soll(jetzt, zeit_ok)` und `ladeschutz.notregel`. Nur `Power` spricht mit dem PiSugar (Ist lesen, setzen).
  `ha` ruft `ladeschutz.nachricht(nutzlast)` und liest für den Status `ladeschutz.status()`.
  (PL, 02.12.) `schutz_soll` liefert den ausgewerteten Wert **einschließlich der Notregel** (das ist `ladeschutz.an`). `ist_melden(ist)` nimmt das gelesene Ist von `power` entgegen (`status()` liefert es als `ist`). `nachricht(nutzlast)` gibt `True` zurück, wenn sich das gültige Soll geändert hat, sonst `False`. `power` ruft nach jeder Messung und nach jedem Setzen des Ladeschutzes einen Rückruf auf, den `app` beim Aufbau setzt; `ha` vergleicht dann `status()` und `laedt` mit dem zuletzt gesendeten Stand und veröffentlicht den Status nur bei einer Änderung.
- In `Power.pruefe` läuft der Ladeschutz in einer **eigenen Methode mit eigenem `try/except`, nach** Lader, Akku, Warnung und
  Tiefstand. Ein Fehler dort hält keine bisherige Meldung auf.
- `[strom] ladeschutz = true` (Vorgabe; neu in `_STROM_SCHLUESSEL`, G13). `false` ist die Notbremse: Die Box rührt das Register
  nicht an, Ist bleibt `null`, „lädt“ wird trotzdem geschätzt. Die Notregel (4.6) gilt dann nicht; Warnung und Tiefstand
  verhalten sich wie vor dem Ladeschutz (Review LS1, PL 02.12.).
- Mit `[strom] quelle` ungleich `pisugar` (Mac ohne Simulation) gibt es keinen Ladeschutz. `SimStrom` kennt ihn als Wert;
  `tobibox sim power --ladeschutz an|aus` setzt das Ist von außen (Test „verloren“).

### 4.2 Soll bestimmen

1. Letzte gültige Nachricht aus `tobibox/<box>/vorgaben`, vor der ersten Verbindung der Stand aus `var/vorgaben.json`.
2. Sonst Vorgabe `an` (F1).

| Soll | Schutz an? |
|---|---|
| `an` | ja |
| `aus` | nein |
| `aus_bis` | nein, solange die Uhr unsicher ist oder `jetzt < bis`; ja, sobald `zeit_ok` und `jetzt ≥ bis` (dann meldet die Box `soll = an`, `bis = null`, `abgelaufen = true`, G8) |

Prüfung der Nachricht (G8, G15): JSON-Objekt mit `v = 1` und `ladeschutz.soll` aus `an`, `aus`, `aus_bis`; bei `aus_bis` ist `bis`
eine ganze Zahl, höchstens 48 h nach der Box-Uhr (bei unsicherer Uhr wird diese Grenze nicht geprüft). Unbekannte Felder werden
ignoriert. Ungültig: verwerfen, alten Stand behalten, eine Warnung ins Protokoll. Leere Nutzlast ändert nichts.

Datei `var/vorgaben.json`: nur bei Änderung schreiben (atomar, wie die anderen `var/`-Dateien). Lesen wie die anderen
Zustandsdateien (`data-model.md` 1.3, 1.5: kaputt → `.defekt`, `.bak` versuchen); ohne gültige Datei Vorgabe `an` (LS0, PL 02.12.).

### 4.3 Setzen und prüfen (`power.py`)

- Beim Start und bei jeder Messung (`intervall_s`, heute 2 s, vorher 10 s; B-216, 11.12.): Ist lesen. Weicht es von „Schutz an?“ ab: `set_battery_input_protect` senden. Eine neue Nachricht wirkt spätestens bei der nächsten Messung (höchstens `intervall_s`); einen eigenen Sofort-Auslöser gibt es nicht (PL, 02.12.).
- **Rückzug (G7):** Bleibt das Ist nach dem Setzen falsch, erneut nach 10 s, 30 s, 2 min, danach alle 10 min. Der Rückzug endet erst, wenn das Ist über mindestens 20 s zum Soll passt (3 Messungen im 10-s-Takt, 11 im 2-s-Takt; die Zeit bleibt gleich, nicht die Zahl; B-216, 11.12.).
- **Protokoll nur beim Wechsel:** `power`/`ladeschutz`/`gesetzt` (mit `soll`, `ist_vorher`, `grund` = `start`, `neu`, `verloren`),
  `gescheitert` (einmal je Störung), `wieder_gut`.
- Server antwortet nicht: Ist `null`, eine Warnung je Störung (wie `messen`).

### 4.4 Melden

Neues Statusfeld (Status wie bisher nur bei Änderung):

```json
"ladeschutz": { "soll": "aus_bis", "bis": 1764776400, "abgelaufen": false, "an": false, "ist": false, "notregel": false },
"laedt": true
```

| Feld | Bedeutung |
|---|---|
| `ladeschutz.soll`, `bis`, `abgelaufen` | Echo des gültigen Solls (4.2); HA vergleicht damit (G10). `bis` ist **immer vorhanden**: Unix-Sekunden nur bei `aus_bis` vor dem Ablauf, sonst `null` (auch nach dem Ablauf und bei `an`/`aus`; PL, 02.12.) |
| `ladeschutz.an` | ausgewerteter Wahrheitswert nach 4.2 und 4.6 |
| `ladeschutz.ist` | Meldung des PiSugar; `null` unbekannt, Mac, Notbremse |
| `ladeschutz.notregel` | `true`, solange die Notregel (4.6) den Schutz aussetzt |
| `laedt` | Schätzung nach 4.5: `true`, `false`, `null` (kein Strom am Eingang oder noch keine Schätzung) |

Kein neuer Fehlercode für Soll ≠ Ist (G14); HA leitet die Abweichung aus dem Status ab.

### 4.5 „lädt“ schätzen (R3, H3, H4, H8)

Der PiSugar meldet nicht, ob der Akku wirklich Strom bekommt. Die Box schätzt es aus dem Verlauf des Akkustands:

- **Verlauf:** `ladeschutz.py` bekommt jede erfolgreiche Messung aus `Power.pruefe` (Akku in ganzen Prozent, Strom am Eingang,
  `time.monotonic`) und hält die letzten 20 min. Messungen mit Fehler fehlen einfach (Lücken sind erlaubt).
- **Kein Strom am Eingang:** `laedt = null`, Verlauf wird verworfen. Ein Ausfall des Stroms unter 60 s (vorhandene Regel „Strom
  unbekannt“) verwirft ihn nicht.
- **Noch keine 15 min Verlauf am Strom** (gerade angesteckt oder Dienst neu gestartet): `laedt = null`. HA zeigt dann neutral „am
  Strom“ (6).
- **An der Grenze:** Ist der Schutz an (Ist `true`) und der Median der letzten 3 min **mindestens 77 %**, gilt `laedt = false`
  ohne Vergleich. Grund (Messung 02.12.): An der Grenze springt der Stand innerhalb einer Minute um bis zu ±4 Punkte
  (77,6 bis 85,3 %); ein Vergleich würde dort flackern.
- **Voll ohne Schutz (Tobias, 02.12.):** Ist der Schutz aus (Ist `false`) und der Median der letzten 3 min **mindestens 97 %**,
  gilt ebenso `laedt = false` ohne Vergleich (der Akku ist voll und springt dort genauso).
- **Sonst** vergleicht die Box den Median der Messungen der letzten 3 min mit dem Median der Messungen vor 15 min (±3 min):
  Unterschied **mindestens +3 Punkte** → `laedt = true`; **0 oder weniger** → `laedt = false`; dazwischen bleibt der alte Wert.
- Werte (20 min, 15 min, 3 min, 77 %, 97 %, +3/0) sind Konstanten in `ladeschutz.py`. Der 10-s-Mitschrieb von Box 1 (02.12.) kommt als
  Prüfdaten in die Tests (9).

### 4.6 Notregel (R4, H1, H5)

- **Auslösen:** Strom am Eingang, `laedt = false` (also mindestens 15 min Verlauf, nicht steigend) und Akku unter **30 %**. Ein
  leerer, frisch angesteckter Akku, der lädt, löst sie nicht aus.
- **Wirkung:** Die Box meldet einmal je Auslösen der Notregel `fehler` mit `code = "akku_faellt_am_strom"` (`ha` veröffentlicht direkt, kein Kern-Ereignis; LS0). `ha` meldet bei jedem Wechsel von `status().notregel` von `false` auf `true` (PL, 02.12.). Ist der Schutz an, setzt sie ihn aus
  (`notregel = true`, Schutz aus, Soll bleibt). Ist er schon aus (Soll `aus`), meldet sie nur (dann liefert das Netzteil zu wenig).
- **Warnung und Tiefstand (H1):** Solange die Notregel gilt, behandeln `_warnung_pruefen` und `_tiefstand_pruefen` die Box wie
  **ohne Strom** und geben `AkkuWarnung`/`AkkuTiefstand` mit `notregel=True` aus; `idle` wertet sie dann auch am Strom aus (LS0).
  Fällt der Akku trotz Strom weiter, warnt die Box und fährt bei der Tiefstand-Grenze geordnet herunter.
- **Ende:** wenn der Akku wieder **50 %** erreicht (dann Schutz wieder nach Soll), wenn der Strom getrennt wird oder der Dienst neu
  startet. Nach einem Neustart gilt sie neu erst nach 15 min Verlauf.

### 4.7 Was sich nicht ändert

Strom am Eingang, Lader-Ton, Lauflicht und Ladestand-Ring, Sync-Regel im Hotspot, Akku-Warnung, Tiefstand, Leerlauf, Ein/Aus.

## 5. HA (Integration)

- **Eigener Store** `tobibox.vorgaben` (Muster `tobibox.favoriten`, G9): je Box `ladeschutz: { soll, bis, geaendert_am,
  geaendert_von }`. Ohne Eintrag gilt `an`.
- **Veröffentlichen:** `tobibox/<box>/vorgaben` retained, QoS 1, nach jeder Änderung und beim Start der Integration für jede bekannte
  Box (beim Start und beim Wiederverbinden immer); sonst wird gleicher Inhalt wie beim letzten Senden nicht erneut gesendet.
- **24 Stunden:** `aus_24h` setzt `soll = aus_bis`, `bis = jetzt + 24 h` und plant den Rückfall (`async_track_point_in_time`). Jede
  neue Wahl bricht den alten Zeitpunkt ab. Nach einem Neustart von HA wird er aus dem Store neu geplant; liegt er zurück, gilt sofort `an`.
- **Befehl 69** `tobibox/box/ladeschutz_setzen`: `box`, `modus` = `an` | `aus` | `aus_24h` → neues Soll. Recht `alltag`. Idempotent.
  Fehler: `box_unbekannt`, `invalid_format` (auch für einen unbekannten `modus`). Ist MQTT nicht verbunden, gilt das Soll im Store und wird beim nächsten Verbinden veröffentlicht. Ereignis `boxen.geaendert` (Auslösebedingung um Änderungen des Solls erweitern, G3).
- **`boxen/list`:** Box-Objekt bekommt `ladeschutz_soll` (`{ soll, bis }` aus dem Store).
- **Entität (F3, P7, H2):** Die Integration legt je Box eine Auswahl `select` „Ladeschutz“ **über MQTT-Discovery** an (sie darf
  als Konto `homeassistant` alle Themen schreiben): `homeassistant/select/tobibox_<box>/ladeschutz/config`, retained, Gerät mit
  `identifiers: ["tobibox_<box>"]` wie die Discovery der Box (`mqtt-v1.md` 6.1, gleiche Domäne `mqtt`, also **dasselbe Gerät**),
  `unique_id` `tobibox_<box>_ladeschutz`, Optionen **An**, **24 Stunden aus**, **Aus**, `state_topic` `tobibox/<box>/vorgaben`
  (Wert aus `ladeschutz.soll`), `command_topic` `tobibox/<box>/ui/ladeschutz` (Muster 3.8, die Integration abonniert `ui/+` schon).
  **Ohne** `availability_topic`: Die Auswahl geht auch, wenn die Box offline ist. Eine Wahl ruft dieselbe Funktion wie Befehl 69. Keine
  eigene Plattform der Integration. Die Box löscht fremde Discovery-Themen nicht (in LS1 prüfen). HA-Entitäten kennen das Recht
  `alltag` nicht; wer HA bedienen darf, darf sie stellen.
- **Fähigkeit** `ladeschutz` am Ende von `FAEHIGKEITEN`.

## 6. Seite

Auf der Box-Detailseite (`#box-<id>`) in der Zeile **Akku**:

- Text: „Akku 64 %, lädt.“ wenn `laedt = true`; „Akku 80 %, am Strom.“ wenn Strom am Eingang und `laedt` `false` oder `null`;
  ohne Strom wie heute. Kommt kein `laedt` (alte Box), bleibt die heutige Anzeige. Das gilt **überall**, wo heute „lädt“ steht (Status-Karte, Geräte,
  Start; Stellen nach G11: `texte.js`, `box.js`, `geraete.js`; `ha-oberflaeche.md` 5.1.1 und 5.1.2).
- Darunter **„Ladeschutz (lädt nur bis etwa 80 %)“** mit drei Knöpfen **An** · **24 Stunden aus** · **Aus**; der gewählte ist
  hervorgehoben; bei `aus_bis`: „Aus bis morgen, 15:10 Uhr, dann wieder an.“
- Hinweise: Echo der Box ≠ Soll in HA: „Wird übernommen, sobald Box 1 online ist.“ (offline) bzw. „Noch nicht übernommen.“ (online,
  länger als 1 min); `ist = null`: „Box 1 meldet den Ladeschutz nicht.“; `notregel`: „Ladeschutz ausgesetzt: Der Akku wurde am Strom
  leerer. Bitte ansehen.“ (orange).
- Ohne Fähigkeit `ladeschutz` keine Ladeschutz-Zeile.

Hinweis: Der Sensor „Lader“ der Discovery hat die Geräteklasse `battery_charging` (`mqtt-v1.md` 6.2). Er bedeutet weiter „Strom am
Eingang“; HA zeigt ihn als „lädt“. Das bleibt (keine Änderung an der Discovery), die Seite ist maßgeblich.

## 7. Einführung (G4)

1. **Mosquitto-Recht** `pattern read tobibox/%u/vorgaben` (bzw. `topic read tobibox/boxN/vorgaben` je Konto) eintragen, Add-on neu
   starten — **nur nach Tobias' Ja**.
2. Box (versteht das Thema, Vorgabe `an`; ohne Recht bleibt sie bei Vorgabe bzw. Datei).
3. Integration und Seite.

## 8. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

| Vertrag | Änderung |
|---|---|
| `mqtt-v1.md` 1, 2 | neues Thema `tobibox/<box>/vorgaben` (retained, QoS 1, HA → Box) in Grundsätzen und Themenbaum |
| `mqtt-v1.md` 3 (neu 3.10) | Schema `{"v":1, "ladeschutz": {"soll": "an"\|"aus"\|"aus_bis", "bis": <int>}}`, Prüfregeln 4.2, keine Revision |
| `mqtt-v1.md` 3.3 | Statusfelder `ladeschutz` und `laedt` (4.4) |
| `mqtt-v1.md` 3.4 | Fehlercode `akku_faellt_am_strom` |
| `mqtt-v1.md` 4.4, 7, 8 | Verbinden (Abonnieren), Leserecht beider ACL-Formen, Versionierung; Beispieldatei `homeassistant/mosquitto/accesscontrollist.example`, `docs/betrieb/mqtt-konten.md` |
| `data-model.md` 1.x | Box `var/vorgaben.json`; HA Store `tobibox.vorgaben` |
| `ha-websocket-v1.md` | Befehl 69 (Übersicht, 2.1 Rechte, 2.3, 3.7, 4.1 `boxen.geaendert`, Fehlercodes), Box-Objekt `ladeschutz_soll`, Fähigkeit `ladeschutz` (14.1, `const.py`) |
| `core-interface.md` 3.5, 3.6, 9 | `power` mit Ladeschutz und „lädt“, Soll kommt über `ha` (kein Kern-Ereignis), `[strom] ladeschutz` |
| `docs/designs/ha-oberflaeche.md` 5.1.1, 5.1.2 | „lädt“/„am Strom“, Ladeschutz-Zeile |
| `docs/betrieb/pisugar-wecker.md` | Pfad `/etc/pisugar-server/config.json` berichtigen; Abschnitt Ladeschutz |
| alle vier Verträge | Änderungsprotokoll am Anfang (H7) |
| `mqtt-v1.md` 3.8, 5.3, 6 | `ui/ladeschutz` (Integration); Ausnahme „keine Revision“ für `vorgaben`; Discovery des `select` durch die Integration |
| `ha-websocket-v1.md` | zusätzlich Übersichtstabelle, Gemeinsame Objekte, 2.4 |
| `core-interface.md` 6.5, 10, 11, 12.1 | Konstanten (4.5, 4.6), Statusaufbau |
| `data-model.md` 1.6, 1.7, 8, 12 | Schreibregeln, Ereignisprotokoll (`ladeschutz`, `akku_faellt_am_strom`) |
| `docs/plan/stueckliste-und-psp.md` | Revision und PSP |

## 9. Tests (Auszug)

- `ladeschutz.py`: Soll-Auswertung (alle Zeilen aus 4.2, unsichere Uhr, `bis` zu weit, abgelaufen); Datei fehlt / kaputt / neuer;
  leere Nutzlast; „lädt“ (angesteckt unter/über der Grenze, steigend, gleichbleibend, mit/ohne Schutz; **10-s-Mitschrieb von
  Box 1 an der Grenze → durchgehend `false`**; Schutz aus und 97 bis 100 % springend → `false`); Notregel an und Ende; **leerer Akku angesteckt und steigend → keine Notregel**; unter 30 % am Strom, aber noch keine 15 min Verlauf → keine Notregel.
- `power`: Ist ≠ Soll → genau ein Setzen; verloren → neu gesetzt, Protokoll `verloren`; Rückzug; Server-Fehler → `null`, eine
  Warnung; Fehler im Ladeschutz hält Tiefstand nicht auf; Notbremse → kein Befehl.
- `ha` (Box): Abonnieren, gültige/ungültige Nachricht, Status-Echo.
- Integration: Befehl 69 mit Rechten, 24-h-Zeitpunkt (neue Wahl bricht alten ab, Neustart offen/abgelaufen), Store, Veröffentlichen
  ohne Doppel, `boxen.geaendert`, Entität `select`.
- Seite: „lädt“/„am Strom“/alte Box, drei Knöpfe, Hinweise, ohne Fähigkeit.
- Abnahme an Box 1 mit Tobias, Schritt für Schritt: Schutz in HA aus und an (Ist im Status), Entität, `sudo reboot` → Schutz wieder an,
  24 h mit einer von Hand veröffentlichten Nachricht `aus_bis = jetzt + 120 s` (nur nach Tobias' Ja, G16), „lädt“/„am Strom“.

## 10. Arbeitspakete

| Paket | Inhalt | Modell | Hängt an |
|---|---|---|---|
| LS0 | Verträge (Abschnitt 8) | Haiku (Abgleich), PL prüft | Tobias' Ja |
| LS1 | Box: `ladeschutz.py`, `power.py`, `ha.py`, `config.py`, Sim, Tests | Sonnet | LS0 |
| LS2 | Integration: Store, Veröffentlichen, 24 h, Befehl 69, `boxen/list`, `boxen.geaendert`, `select`, Fähigkeit, Tests | Sonnet | LS0 |
| LS3 | Seite: Akku-Zeile, „lädt“/„am Strom“ überall, Knöpfe, Hinweise, Texte, Tests, Browserlauf | Sonnet | LS2 |
| LS4 | Doku (`pisugar-wecker.md`, Betriebsdoku), Einführung nach 7, Abnahme mit Tobias | PL, Haiku | LS1–LS3 |

LS1 und LS2 laufen parallel. **Tor vor LS0 (M2): bestanden** am 02.12. (3, 11). **Reihenfolge:** LS0, LS1 und LS3 berühren Dateien, an denen
die Abnahme „Auswahl je Box“ (AW5) noch offene Änderungen hat (`mqtt-v1.md`, `app.py`, `status.py`, `geraete.js`, `texte.js`). Gebaut
wird erst, wenn diese Änderungen committet sind.

## 11. Messungen und Stufe S

| Nr. | Frage | Folge |
|---|---|---|
| M1 | Wo stoppt der Schutz beim Einladen von unten? Box auf etwa 60 % entladen, mit Schutz anstecken, Mitschrieb bis zum Stillstand | in LS4. Von oben gemessen: Schwelle etwa 3,82 V, Stand etwa 80 % |
| M2 | Leert sich der Akku am Strom mit Schutz? | **bestanden** (02.12.): Er fällt von 100 % auf etwa 80 % und hält dort mit schnellen, flachen Zyklen; der Pi zieht bei gesperrtem Laden aus dem Akku, einen Weg daran vorbei gibt es wohl nicht |
| M3 | Übersteht der Schutz `sudo reboot`, Herunterfahren am Strom, Neustart des Servers? | in LS4; bestätigt P2 |
| M4 | Verlauf von `battery`, `battery_v` mit Schutz | erledigt (5-min-Mitschrieb über 3,5 h, 10-s-Mitschrieb); Konstanten in 4.5 |

**Stufe S:** eigene Grenze in Prozent über `set_allow_charging` (springt bei jedem Ausschalten auf „an“). Nach M2 nicht geplant: Da
der Pi bei gesperrtem Laden aus dem Akku zieht, würde sie den Akku nur tiefer zyklen.

## 12. Risiken

- Die Schwelle ist nur von oben gemessen (etwa 3,82 V, etwa 80 %); M1 von unten folgt in LS4. Box 2 kann leicht abweichen.
- Die Prozentanzeige folgt der Spannung und springt an der Grenze um bis zu ±4 Punkte; HA zeigt dort den schwankenden Wert. „lädt“
  ist durch die Regel in 4.5 dagegen abgesichert.
- Der Akku macht am Strom dauernd flache Zyklen um 80 %. Nach dem, was über Lithium-Akkus bekannt ist, schonender als dauernd
  100 %, aber nicht gemessen über Monate.
- Ohne Mosquitto-Recht bekommt die Box das Thema nicht und bleibt bei Vorgabe bzw. Datei.
