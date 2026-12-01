# Code-Review HA-Seite: Auswahl je Box (AW2/AW2b, Commit d535c6c)

Maßstab: `docs/designs/auswahl-je-box.md` (3, 4.1 bis 4.6, 5.4 HA-Teil, 6), `docs/protocol/ha-websocket-v1.md`, `docs/protocol/mqtt-v1.md` 3.9 und 5.4, `docs/data-model.md` 1.6.
Geprüft: `auswahl.py` ganz, die Änderungen in `hub.py`, `media.py`, `mqtt.py`, `websocket_api.py`, `bibliothek.py`, `eingang.py`, `const.py`, die 69 neuen Tests in `tests/test_auswahl.py`.
Tests: `pytest tests`: 2648 grün, 1 rot (bekannt: `test_ffprobe::test_tags_ogg_stehen_im_strom`, kein libvorbis), 13 übersprungen.

## Kurzurteil

Die Rechnung selbst ist sauber und folgt dem Design: Vorrang, Reihenfolge je Stufe, gemischter Fall, `neu_ab`, 30 Tage, 1-%-Regel, Kürzen bei 256 KiB, Revision als Unix-Zeit mit `max(jetzt, letzte+1)`, Speichern vor Veröffentlichen, Sperre gegen gleichzeitiges Rechnen, Pause bei Verschieben und Zusammenführen. Die Rechte (67 alltag, 68 admin, `auswahl_alter` admin) und die Fehlercodes stimmen mit dem Vertrag. Es gibt keinen Weg, auf dem eine **leere** Auswahl hinausgeht.

Eine **stark geschrumpfte** Auswahl kann HA aber veröffentlichen, und der klarste Weg ist ein Fehler im Design selbst: Geht `auswahl.json` verloren oder ist sie beschädigt, steht die Altersgrenze stumm auf „aus“, und HA veröffentlicht sofort die kleinere Auswahl (CH-1). Dazu kommen eine Vorschau, die bei „nicht bereit“ „nichts fällt weg“ sagt (CH-2), und ein ständiges `gekuerzt: true` durch einzelne Ordnernamen, das das Abwählen auf der Box abschaltet, ohne dass es jemand sieht (CH-3). Alles andere ist niedrig. Die Box-Grenze (25 %) fängt große Sprünge ab; HA selbst bremst nicht (so entschieden, aber siehe CH-4).

Empfehlung: CH-1 und CH-2 vor der Abnahme am Pi beheben, CH-3 mindestens sichtbar machen.

## Befunde

### CH-1 (hoch): Verlust oder Beschädigung von `auswahl.json` schaltet die Altersgrenze stumm aus und veröffentlicht sofort eine geschrumpfte Auswahl

- `auswahl.py:404-414` (`async_laden`), `:416-440` (`_uebernehme`), `:603-650` (`_rechne`); Design 4.6 und 12.
- Szenario: Die Altersgrenze steht auf 6 und trägt etwa 15 % der Auswahl. `auswahl.json` fehlt (Datei gelöscht, HA aus einem Backup ohne `<config>/tobibox/` zurückgespielt, Platte voll beim Schreiben) oder ist halb geschrieben bzw. hat anderes `schema_version`. `async_laden` fängt `OSError` und `ValueError` ohne eine Logzeile und beginnt mit Vorgaben: `alter = None`, `neu_ab = None`, `veroeffentlicht = None`, `fehlt = {}`. Nach der ersten Prüfung rechnet HA ohne Altersregel, setzt `neu_ab` auf heute und veröffentlicht sofort (die Revision ist dank Uhr höher). Alle `alter`- und `neu`-Einträge fallen weg. Unter 25 % der Bytes (Löschgrenze der Box) löscht die Box das ohne Rückfrage. Das Design sagt in 4.6 und 12 „Tobie, Häkchen und Alter sind nicht betroffen“. Das stimmt nicht: Die **Einstellung** der Altersgrenze liegt in genau dieser Datei, nur die Regel bleibt.
- Der Test `test_auswahl_json_wird_atomar_geschrieben_und_gelesen` (`kaputte Datei: Vorgaben, kein Absturz`) hält dieses Verhalten ausdrücklich fest.
- Vorschlag: (a) Unterscheiden zwischen „Datei fehlt“ (nur beim allerersten Start in Ordnung) und „Datei da, aber unlesbar/ungültig“. Bei Letzterem laut loggen (`_LOGGER.error`), nicht rechnen und eine Meldung für die Administratoren zeigen, bis die Altersgrenze neu bestätigt ist. (b) Wenn die Datei fehlt, aber Boxen schon eine umgesetzte Revision melden (`status.auswahl.revision > 0`), ebenso nicht veröffentlichen, bis ein Administrator die Altersgrenze gesetzt hat. (c) Billig und zusätzlich: Vor jedem Überschreiben die vorige Datei als `auswahl.json.bak` behalten und beim Laden darauf zurückfallen (wie `var/`-Dateien der Box). (d) Design 4.6 und 12 berichtigen.

### CH-2 (mittel): Die Vorschau der Altersgrenze meldet „nichts fällt weg“, wenn HA gar nicht rechnen kann

- `auswahl.py:749-752` (`vorschau_alter`: `if not self.bereit(): return {"anzahl": 0, "bytes": 0}`), `hub.py:1096-1110` (`nur_pruefen`), `auswahl.py:767-775` (`setze_alter`).
- Szenario: Kurz nach dem Start von HA (vor der ersten fertigen Prüfung, `geprueft_am` fehlt) oder bei einem Speicher, der nicht „ok“ ist, fragt die Seite `nur_pruefen: true` mit `auswahl_alter: 3`. Antwort `entfaellt: {0, 0}`, die Seite fragt nicht nach (Schwelle 10 %). Der Administrator speichert; `setze_alter` schreibt den Wert, `_rechne` tut „still nichts“, und die erste Prüfung danach veröffentlicht die geschrumpfte Auswahl, ohne dass jemand die Zahl gesehen hat. Bei Zustand `export_neuer`/`leer_neu` liefert `nur_pruefen` sogar `entfaellt: {0,0}` statt `konfig_nicht_bereit`.
- Vorschlag: `nur_pruefen` bei „nicht bereit“ mit einem Fehler beantworten (`medien_nicht_erreichbar` oder `konfig_nicht_bereit`, kein neuer Code nötig) statt mit Nullen. `setze_alter` ebenso ablehnen, solange `bereit()` falsch ist, oder mindestens beim Speichern nicht „geändert“ melden. Test dafür ergänzen.

### CH-3 (mittel): Ein einziger Ordnername, den die Box ablehnt, setzt dauerhaft `gekuerzt: true`; das Abwählen ist damit auf der Box abgeschaltet und niemand sieht es

- `auswahl.py:143-150` (`eintrag`), `:604-607` (nur `_LOGGER.warning`), `:287-300` (`baue_nachricht(gekuerzt_vorab=...)`); Vertrag `mqtt-v1.md` 3.9, Design 4.5 (G2-5).
- Szenario: Ein Ordner heißt „#1 Hits“ oder „$Special“ (`_` und `.` am Anfang sind schon keine Serien, `@ # $` sind erlaubt). HA lässt ihn weg (richtig nach Vertrag), setzt aber `gekuerzt: true` für die ganze Nachricht. Folge: Die Box behandelt **alle** nicht gelisteten lokalen Ordner als „Weggelassenes“, nicht als „Abgewähltes“; Häkchen weg oder Altersgrenze gesenkt löscht dann auf den Boxen nichts mehr, außer es wird Platz gebraucht. Ein Tobie auf diese Serie holt nichts, ohne Hinweis. Zu sehen ist nur „Auswahl gekürzt“ in der Oberfläche, das sich wie echtes Kürzen liest, und eine Logzeile.
- Vorschlag: Die weggelassenen Namen (Anzahl und die ersten) in `einstellungen/get.auswahl` und im Ereignis `auswahl` mitgeben (additiv, z. B. `namen_weggelassen: 1`) und in der Oberfläche getrennt von „gekürzt“ melden. Am Eintrag der Serie einen Hinweis („Ordnername für die Boxen nicht geeignet, bitte umbenennen“) in `hinweise` der Prüfung. Das Umbenennen des Ordners ist die einzige Abhilfe, also braucht die Seite die Information.

### CH-4 (niedrig-mittel): HA bremst bei starkem Schrumpfen nicht; „leer nicht veröffentlichen“ deckt nur den Fall exakt leer ab

- `auswahl.py:623-627`, `:568-600`; Design 4.3 („Die Löschschwelle von HA aus entfällt“) und 12.
- Szenario: Die Freigabe ist eingehängt, liefert aber über zwei Prüfungen (20 Minuten) nur 3 von 300 Ordnern, ohne `OSError` (Rechte-Fehler, halbes Einhängen, Umbau des NAS). Alle fehlenden Einträge laufen durch den Zähler „zwei Prüfungen“, danach geht eine Auswahl mit 3 Einträgen hinaus. Genauso `konfig/aus_export` mit einem alten Export oder `liste/neu_ausrollen` im Zustand `leer_neu` (leere Zuordnungen): Tobie-Einträge fallen sofort weg (richtig nach Design 4.3 Punkt 2). In allen Fällen entscheidet allein die Box-Grenze (25 % je Lauf, Bestätigung). Das ist gewollt, aber ein einziger Schutz; die Box-Grenze ist bei weniger als 1 GB Medien auf der Box aus (G2-10).
- Vorschlag (kein Muss): In `_rechne` die Zahl der Einträge der neuen mit der veröffentlichten Auswahl vergleichen; fällt sie um mehr als die Hälfte (und mindestens 20 Einträge), die Veröffentlichung nur nach einer dritten Prüfung oder nach „Bestätigen“ in HA ausführen und im Snapshot `schrumpft: true` zeigen. Sonst im Design 12 ausdrücklich festhalten, dass HA hier nichts bremst.

### CH-5 (niedrig): Eine Folge eines Folgen-Ziels fällt sofort weg, ohne den Zwei-Prüfungen-Schutz

- `auswahl.py:582` (`if k in neue: continue`) zusammen mit `berechne` (`:190-196`, `folgen_pos` nur für vorhandene Folgen).
- Szenario: Eintrag `X` mit `folgen: [a, b]`. Eine Prüfung findet `b.mp3` nicht (`_pruefe_ordner` streicht die Folge sogar aus `serie.json`, schon vorher so). Der Schlüssel `(X, "folgen")` ist weiterhin da, also ersetzt der neue Eintrag `[a]` den alten sofort; nur wenn **alle** Folgen fehlen, greift das Halten. Die Box löscht `b` (Audio im Folgen-Ziel-Ordner) beim nächsten Sync, unter 25 % ohne Rückfrage.
- Vorschlag: Beim Zusammenführen in `_halten` auch fehlende Einzelfolgen halten (Folgen aus `alt`, die nur wegen `b.fehlend` fehlen, mit Zähler je `<serie>|folgen` anhängen), oder im Design festhalten, dass das so gewollt ist.

### CH-6 (niedrig): Uhr: `neu_ab` aus einer falschen HA-Uhr wird nie geprüft

- `auswahl.py:611-613`, `:229-240`.
- Szenario: Die erste Berechnung läuft mit einer Uhr, die zu weit vorn steht (VM ohne Zeitsynchronisation). `neu_ab` liegt in der Zukunft und wird „nie geändert“; `neu` bleibt bis dahin leer, ohne Meldung. Springt die Uhr später vorwärts, laufen alle `neu`-Einträge auf einmal ab. Die Revision bleibt dank `max(jetzt, letzte+1)` monoton, aber nach Verlust von `auswahl.json` und korrigierter Uhr lehnt die Box ab (`revision_zu_niedrig`; wird gemeldet, siehe Design 5.5).
- Vorschlag: Beim Lesen und beim Rechnen `neu_ab = min(neu_ab, jetzt)` verwenden (Stichtag nie in der Zukunft). Kein weiterer Aufwand nötig.

### CH-7 (niedrig): Ein dauerhaft unlesbarer Ordner stoppt das Entfernen aller fehlenden Einträge

- `auswahl.py:576-577` (`zaehlt = pruefung and not unlesbar`).
- Szenario: Ein Ordner bleibt wegen Rechten dauerhaft `OSError`. Dann zählt **keine** Prüfung mehr, auch nicht für Serien, die von Hand wirklich gelöscht wurden. Ihre Einträge bleiben für immer in der Auswahl (die Box meldet `nicht_gefunden`). Die Annahme (AW2) behebt nur Hinzufügen und Regelwegfall. Vertretbar, aber wer es merkt, merkt es spät.
- Vorschlag: Zähler nur für Einträge anhalten, deren Ordner in `unlesbare_ordner` stehen könnte (HA kennt `info.ordner` der alten Serie nicht mehr; den Ordnernamen steht aber im Eintrag `ordner`). Also `zaehlt` je Eintrag: `p["ordner"] not in unlesbar`.

### CH-8 (niedrig): Zwei Veröffentlichungen für einen `einstellungen/set` mit Konfiguration und `auswahl_alter`

- `hub.py:1117-1145`.
- Szenario: `lesezeichen_tage` und `auswahl_alter` in einem Aufruf: `aendere_konfig` rechnet und veröffentlicht schon mit der alten Altersgrenze (nur wenn sich sonst etwas ändert, also meist nicht), danach `setze_alter`. Die Revision kann doppelt entstehen. Harmlos, aber nicht atomar; der Test `test_auswahl_alter_zusammen_mit_anderen_einstellungen` prüft nur den Erfolg.
- Vorschlag: Altersgrenze zuerst setzen, ohne zu rechnen, dann die Konfiguration ändern (rechnet einmal). Niedrige Priorität.

### CH-9 (niedrig): Sperre hält über PUBACK; Befehle der Seite warten mit

- `auswahl.py:466-471` (`neu_berechnen` hält `_sperre` über Speichern und `veroeffentliche_auswahl`), Aufrufer in `hub.py:582` (`aendere_konfig`), `media.py:1149`, `:1182`.
- Szenario: Der Broker antwortet nicht (PUBACK-Zeitlimit 5 s). `zuordnung/set`, Häkchen und Alter von Hand warten jeweils ihre eigene Rechnung hinter der laufenden ab, hintereinander. Die Konfiguration selbst wartet schon heute auf PUBACK, es verdoppelt sich also nur. Ein Deadlock ist nicht möglich (keine umgekehrte Reihenfolge der Sperren gefunden: `_sperre` vor `_pub_sperre`, nirgends umgekehrt).
- Vorschlag: In `aendere_konfig` und in 67 nur `anfordern()` (gebündelt) statt der unmittelbaren Rechnung, oder die Veröffentlichung als Hintergrundaufgabe nach dem Entsperren. Niedrig.

### CH-10 (niedrig): Befehl 68 antwortet nach PUBACK, nicht nach der Quittung der Box

- `hub.py:494-514`; Vertrag 3.16 sagt „die Quittung der Box wird abgewartet wie bei anderen box-bezogenen Befehlen“.
- Das ist dasselbe Verhalten wie `box/sync` (AW2-Annahme, siehe unten). Weicht die Box doch ab (`nichts_wartet`, `stand_veraltet`, Box-Uhr), sieht die Seite nur „ok“ und später den Status. Vorschlag: im Vertrag den Satz auf „bis PUBACK“ ändern oder dem vorhandenen Mechanismus für Quittungen folgen, wenn es einen gibt.

## Bewertung der Stellen mit `# AW2-Annahme:`

| Stelle | Urteil |
|---|---|
| `auswahl.py:145` ungültige Namen weglassen, melden, `gekuerzt` setzen | vertretbar und nach Vertrag richtig (sonst verwürfe die Box die Nachricht bei mehr als 1 % und 3 ungültigen). Das „melden“ ist zu dünn: CH-3 |
| `auswahl.py:172` Überraschungs-Serien: ältere zuerst, dann ID | vertretbar |
| `auswahl.py:216` Häkchen ohne gültiges `auf_boxen_am` am Ende der Stufe | vertretbar |
| `auswahl.py:229` `neu`: jüngster passender Zeitpunkt, „später als jetzt minus 30 Tage“ | vertretbar, passt zu 4.4 und zur Sortierung |
| `auswahl.py:256` 1-%-Regel je Eintrag | vertretbar; die Summe kann nicht unbemerkt wandern, weil jeder Eintrag am zuletzt veröffentlichten Wert gemessen wird |
| `auswahl.py:379` `ausstehend` bis PUBACK, Nachholen beim Wiederverbinden | gut, schließt eine echte Lücke (Broker beim Start weg). Gleicher Inhalt, gleiche Revision, die Box meldet „derselbe Stand“; unkritisch |
| `auswahl.py:572` unlesbare Prüfung zählt nicht, Hinzufügen und Regelwegfall wirken | vertretbar, aber CH-7 |
| `auswahl.py:624` leere Auswahl wird nie veröffentlicht | vertretbar und schützend; deckt aber nur „exakt leer“, siehe CH-4. Nebenwirkung: Wer absichtlich alles abwählt (kein Tobie, keine Überraschung, kein Häkchen, Alter aus), bekommt die alte Auswahl nie ersetzt; sehr unwahrscheinlich |
| `auswahl.py:707` `zusammenfassung` mit Nullen statt `null` | vertretbar (Vertrag: Objekt) |
| `auswahl.py:732` unbekannte Revision der Box zählt für „Weggelassen“ nicht | vertretbar; nach einem HA-Neustart kennt HA nur die letzte Revision, eine Box auf einer älteren fehlt kurz im Filter |
| `auswahl.py:752` Vorschau gegen frisch gerechnet, nicht gegen veröffentlicht | vertretbar, aber CH-2 (Nullen bei „nicht bereit“) |
| `hub.py:382` Auslöser an `emit("medien", ...)` | vertretbar und besser als 40 Einzelstellen; jedes `serien_geaendert` (auch Cover, Dauer) löst eine Rechnung nach 5 s aus, sie ändert meist nichts und ist billig |
| `hub.py:499` Vorab-Prüfung `nichts_wartet`/`stand_veraltet` gegen den Status | vertretbar; die Box prüft ohnehin noch einmal. Siehe CH-10 |
| `hub.py:1110` `nur_pruefen` ohne `auswahl_alter` = `invalid_format`, übrige Eingaben bleiben unbeachtet | vertretbar |
| `media.py:179` `auf_boxen` nur wenn `true` im `stand` | vertretbar: ältere Stände bleiben gleich, und das Häkchen von Hand in `serie.json` löst `serien_geaendert` aus. Nebenwirkung: Ein Häkchen setzt gerade bearbeitende andere Benutzer auf `stand_veraltet`; selten |
| `media.py:1160` Mengenschutz bucht nur echte Änderungen, prüft vorher | vertretbar; geringe Doppelbuchung bei zwei gleichzeitigen Aufrufen wie bei den anderen Befehlen |

## Testlücken

- **TL-1** (zu CH-1): Es gibt keinen Test „Altersgrenze gesetzt, `auswahl.json` verloren oder beschädigt“. `test_revision_unix_zeit_..._nach_verlust_der_datei` prüft nur die Revision und `neu_ab`; der Test mit der kaputten Datei zementiert die stillen Vorgaben.
- **TL-2** (zu CH-4): Kein Test, dass nach zwei Prüfungen mit fast leerer Freigabe (nicht exakt leer) eine Auswahl mit wenigen Einträgen hinausgeht. Der Test `test_leere_auswahl_wird_nicht_veroeffentlicht` deckt nur „nie etwas veröffentlicht“, nicht „bestehende Auswahl, Freigabe danach leer“ (Verhalten laut Code: alte Auswahl bleibt, das ist gut und sollte festgehalten werden).
- **TL-3** (zu CH-2): Kein Test für `nur_pruefen` bei nicht bereiter Prüfung.
- **TL-4** (zu CH-5): Kein Test für den Verlust einer einzelnen Folge eines Folgen-Ziels über eine Prüfung.
- **TL-5** (zu CH-3): Der Test `test_ordnernamen_die_die_box_ablehnt_...` prüft die reine Funktion; es fehlt ein Integrationstest, dass `gekuerzt` in `einstellungen/get` steht und was die Seite davon erfährt.
- **TL-6**: Kein Test für gleichzeitige Aufrufe (Häkchen setzen während `serien_zusammenfuehren` läuft). Die Pause zählt hoch und rechnet am Ende; das Verhalten ist richtig, aber nur für `folge/verschieben` getestet (`test_folge_verschieben_sendet_keine_auswahl_mit_halb_umgezogenem_ziel`).
- **TL-7**: Kein Test für die Uhr (`neu_ab` in der Zukunft, CH-6).

## Geprüft, in Ordnung

- **Revision**: monoton (`max(jetzt, letzte+1)`, beim Laden `max(roh, veröffentlicht.revision)`), nur bei echter Änderung (Vergleich ohne Zeitstempel, Eintragsliste, `gekuerzt`, `liste_id`), vor dem Veröffentlichen gespeichert. Gleicher Inhalt erneut senden (`ausstehend`) behält die Revision, die Box meldet „derselbe Stand“.
- **Keine leere Auswahl**, auch nicht bei Neustart (`bereit()` verlangt Speicher „ok“, Konfiguration und `geprueft_am`), Verlust der Freigabe (`medien_nicht_erreichbar` bricht die Prüfung ab, `geprueft_am` bleibt), unlesbare Ordner (Einträge bleiben, Prüfung zählt nicht).
- **Entfernen vorsichtig**: Fehlen in zwei Prüfungen in Folge mit persistiertem Zähler; ein Zähler läuft nur mit `pruefung=True`; mehrere Prüfungen im 5-s-Fenster zählen einmal; Prüfung, die nicht rechnen darf (Pause, nicht bereit), zählt nicht (sichere Richtung). Sichere Gründe (Papierkorb, Zusammenführen, Verschieben, Löschen) wirken sofort; `_sicher_*` wird nur nach einem tatsächlichen Lauf geleert.
- **Export und Neu ausrollen**: `konfig/aus_export` und `liste/neu_ausrollen` rechnen mit neuer `liste_id` im selben Schritt neu; `_rechne` vergleicht auch die `liste_id`; `nachholen` rechnet neu, wenn sie nicht mehr passt; die Auswahl kommt nie aus einer Datei des Exports. In `leer_neu` und `export_neuer` wird nicht gerechnet.
- **Nebenläufigkeit**: Eine Sperre für `_rechne`/`nachholen`/`setze_alter`; Schnappschuss der Bibliothek und Konfiguration ohne `await` zwischen Lesen und Rechnen; `angehalten()` (Zähler) beim Verschieben und Zusammenführen, die Rechnung läuft erst nach dem Freigeben der anderen Sperren; keine umgekehrte Sperrreihenfolge gefunden. `speichern()` läuft nur unter `_sperre`, im Executor, atomar (`.tmp`, `fsync`, `replace`). Die Ereignisschleife wird nur durch O(n)-Rechnung belastet (rund 2000 Einträge, Millisekunden); keine Dateizugriffe in der Schleife.
- **Rechte und Eingaben**: 67 `alltag` mit strengem Bool, `ueberraschung_immer` vor dem Mengenschutz, Zähler wie `liste`, idempotent, `auf_boxen_am` bleibt; 68 `admin`, `_ganz(0, 2**53)`, `box_unbekannt`/`box_offline`/`nichts_wartet`/`stand_veraltet`; `auswahl_alter` und `nur_pruefen` nur Administratoren (`unauthorized`), Wertebereich 0 bis 18 oder `null`, `bool` abgelehnt; die Konfiguration bleibt unberührt (keine Revision, kein `tobibox/config`, kein Export).
- **Regeln, Vorrang, Reihenfolge**: `immer` > `tobie` (jüngste Zuordnung zuerst, ohne `angelegt_am` zuletzt, dann Kennung) > `haekchen` (älteres `auf_boxen_am` zuerst) > `alter` (ältere Serie zuerst, nur ≤ Grenze, ohne Alter nie) > `neu` (neueste zuerst; 30 Tage, nicht vor `neu_ab`); Doppelte beim stärksten Grund; gemischter Fall in zwei Einträge; ein ganzes Ziel deckt Folgen-Ziele; Überraschungs-Serie nie als Tobie/Häkchen doppelt; mehrere Folgen eine Liste in Reihenfolge der Serie.
- **Größen und Kürzen**: `serie.json` 4 KiB plus Folgen, Ordner-Folgen je Track 4 KiB; Maß ist die kompakte JSON-Nachricht, Kopf mit `false` und 16-stelliger `auswahl_id` gemessen (damit auch mit `true`); Kürzen am Ende der Reihenfolge, `gekuerzt` gesetzt, Gründe unverändert.
- **Felder und Ereignisse**: `einstellungen/get` (`auswahl_alter`, `auswahl` mit Revision, Anzahl, Bytes, `gekuerzt`), Thema `auswahl` mit `snapshot` und `geaendert` (inklusive `auswahl_alter`), `boxen/list.auswahl` nur mit den vereinbarten Feldern (ohne `weggelassen_beispiele`, wie im Vertrag), Kurzform `auf_boxen`, `auswahl_grund` (stärkster), `auswahl_umfang`, Filter `auf_boxen` und `weggelassen`, Fähigkeit `auswahl` am Ende von `FAEHIGKEITEN`, Fehlercodes und HTTP-Status, Klartext für `auswahl_abgelehnt`.
- **Häkchen in `serie.json`**: ungültiger Wert gilt als fehlend; Zusammenführen: Häkchen wandert mit dem älteren `auf_boxen_am`; Papierkorb nimmt es mit; `eingang_am` an beiden Setzstellen, ungültiger Wert gilt als fehlend; unbekannte Felder bleiben erhalten.
- **Datei** `<config>/tobibox/auswahl.json` (Ort wie in `data-model.md` 1.6), nicht im Export, nicht aus dem Export gelesen.
- **Wiederherstellung nach Broker-Ausfall**: `ausstehend` überlebt den Neustart und wird nachgeholt (`Hub.nachholen`).
