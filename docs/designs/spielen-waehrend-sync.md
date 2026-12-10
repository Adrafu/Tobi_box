# Spielen während des Syncs (W1): Design

Rev. 7 (09.12., Lücke ohne Netz, siehe unten) · Rev. 6 (09.12., Start mit Polster) · Rev. 5 (07.12., Nachtrag Ü-3) · Rev. 4: **angepasst nach `ohne-ueberraschung.md` (angenommen 04.12.)** · Geschichte: Rev. 3 angenommen (Tobias, 04.12.: „Ja, freigeben“, mit den Vertragsänderungen aus Abschnitt 10) · Entstehung: `docs/egm/spielen-waehrend-sync/`
(Concepts Brief, Fakten, Entwurf Rev. 1 bis 3, drei Goldfisch-Reviews, `resolve.md`).

Grundlage: `concepts_brief.md` (W1-S1 bis W1-S8, Tobias 04.12.; P1 bis P7, PL),
`fakten.md` (Bestand mit Datei:Zeile, 04.12.), `resolve.md` (Befunde G1 bis G14, K1 bis K22, R2-1 bis R2-17; Entscheidungen K3, K14, K7, K9, K18 von Tobias).
Bezüge: `docs/designs/start-polster.md` (Rev. 2, 09.12.), `docs/designs/box-software.md`, `docs/designs/auswahl-je-box.md` (Rev. 3, mit B9), `docs/protocol/core-interface.md`,
`docs/protocol/mqtt-v1.md`, `docs/data-model.md`.

**Rev. 7 gegenüber Rev. 6 (Lücke ohne Netz, 09.12.; `docs/designs/luecke-ohne-netz.md` Rev. 2, Abschnitt 7, Tobias 09.12. freigegeben):** Das Warten am Ende **ohne Holen** wird zum stillen Warten: kein Ton `holen`, das Lesezeichen bleibt am fehlenden Teil, die Box spielt von selbst weiter, sobald der Teil da ist und der Tobie liegt (L1, L2). Die Restregel (R2-5) und das Abspielen einer Teilfolge (E2) gelten dafür auch ohne Holen. „Vor“ am Ende einer Folge, deren nächste Folge fehlt, wartet (T2). Betroffen: 7.2 (Zeilen zum Warten am Ende), 7.3. Die Stellen sind mit „(geändert durch Lücke ohne Netz, `luecke-ohne-netz.md` X.Y)“ markiert.

**Rev. 6 gegenüber Rev. 5 (Start mit Polster, 09.12.; `docs/designs/start-polster.md` Rev. 2, Tobias 09.12.):** K14 (Start nach dem ersten Track) wird durch den Start mit Polster eingeschränkt: Die Box startet erst mit 45 s Spielzeit ohne Lücke (start-polster 5.2). Die Pause am Folgen- und Track-Ende (W1-S4) und der Ton `holen` (E7) kommen erst nach einer stillen Frist von 5 s (start-polster 4.1, T1, T2). Betroffen: Abschnitt 3 (K14, W1-S4, E7), 7.2 und 7.3. Die Stellen sind mit „(geändert durch Start mit Polster, `start-polster.md` X.Y)“ markiert.

**Rev. 5 gegenüber Rev. 4 (Nachtrag 07.12., Abnahme Ü-3; Ü3-B4, Ü3-B9, Ü3-B10; Festlegung PL und Tobias, 07.12.):** Ein Ziel, das nicht in der gültigen
Auswahl steht, wartet in `app` höchstens 10 s auf eine neuere Auswahl (Ü3-B4; 5.4, 5.5, 6.1). Ein von `idle` abgelehntes Ziel (`offline`, `regel`, `zu_frueh`)
bleibt offenes Ziel und beginnt den nächsten erlaubten Lauf mit der Ziel-Phase (Ü3-B9; 5.5, 6.3). Der Ton `holen` kommt beim Beginn des Holens auch aus dem
Stillsein, genau einmal je Warten (Ü3-B10; E7). Die Stellen sind mit „(07.12., Ü3-Bn)“ markiert.

**Rev. 2 gegenüber Rev. 1:** Track statt ganzer Folge (K14), dafür Soll-Trackliste `var/teilfolgen.json` und kein `--delay-updates` (G2).
`idle` ändert sich (G1, K1). `app` hält ein offenes Ziel und meldet jedes Ende (G3, K7). Reihenfolge aus `serie.json` (`Serie.soll`, K2).
Ton und Ring erst, wenn Holen wirklich läuft (K5). Rückfall je nach Fall (K3). Modus „nur Ziel-Phase“ (G7). „stumm“ startet nie von selbst (K10).

**Rev. 3 gegenüber Rev. 2** (`review_goldfisch_rev2.md`): `ende` gehört zur Ziel-Phase, `app` führt Ziel und Phase je Lauf (R2-1). Ein gekürztes Stück endet mit
`FolgeZuEnde.teil` statt mit einem Folgenende (R2-2). Gekürzt wird nur, solange geholt wird (R2-3); auch der Hauptteil schreibt `teilfolgen.json` (R2-4).
Start-Track und die zwei folgenden je ein eigener Schritt (R2-6). Stand `vorgemerkt` (R2-9). Teilladen der Bibliothek (R2-10). Modus am Auslöser (R2-11).
`idle` fährt beim Neustart nicht herunter (R2-8). Dazu R2-5, R2-7, R2-12 bis R2-17.

**Rev. 4 gegenüber Rev. 3 (Ohne Überraschung, 04.12.; `docs/designs/ohne-ueberraschung.md`, dort Ü1 bis Ü7, P2 bis P10):** Die Überraschungs-Serie entfällt, damit
auch der Rückfall auf sie: K3 „Serie fehlt“, W1-S3 (Umschalten aus der Überraschung), der Rückfall in W1-S5 und R5 („Gehört“ beim Umschalten) entfallen. Fehlt vom Tobie
alles Spielbare, wartet die Box ohne 2-Minuten-Grenze und bleibt danach still (Stillsein, Ring blau pulsierend; Tabellen in `ohne-ueberraschung.md` 5.2). Die
2-Minuten-Frist gilt nur noch, wenn die Serie da ist und nur das Lesezeichen fehlt (`nur_lesezeichen`, P2). E8 und das Warten am Ende (W1-S4) bleiben. 7.4 nach P10.
Geändert sind 1, 3, 4, 7.2, 7.3, 7.4, 8, 10, 11, 12. Stellen sind mit „(Ohne Überraschung, 04.12.)“ markiert.

## 1. Ziel

Legt ein Kind einen Tobie auf, dessen Hörspiel noch nicht auf der Box ist, holt die Box **genau dieses Hörspiel zuerst** und spielt,
**sobald der Track am Lesezeichen da ist**. Bis dahin wartet die Box sichtbar (Ton, Ring „lädt“). Geht Holen nicht, sagt sie kurz, dass das Hörspiel noch nicht auf der Box ist, und bleibt still
(Stillsein, `ohne-ueberraschung.md`); kommt es später, während der Tobie liegt, startet es von selbst. Nur wenn die Serie da ist und bloß das Lesezeichen
fehlt, spielt die Box nach 2 Minuten die nächste vorhandene Folge. Es gibt keine Überraschung und kein Umschalten mehr (Ohne Überraschung, 04.12.). HA ändert sich nicht.

Nicht Ziel: Streamen vom NAS; paralleles Holen; Anzeige in HA (W1-S8); Änderungen an der Auswahl (welche Einträge auf die Box kommen).

## 2. Begriffe

- **Ziel:** Serie (Serien-Tobie) oder Folge (Folgen-Tobie) der Zuordnung eines aufgelegten Tobies, mit Lesezeichen (Folge, Track).
- **Ziel-Phase:** der neue erste Teil eines Sync-Laufs, der nur das Ziel holt (Abschnitt 5). Danach folgt, wenn er dran ist, der **Hauptteil** (der heutige Lauf).
- **Ziel-Schritt:** ein rsync-Aufruf der Ziel-Phase für einen Teil des Ziels.
- **Offenes Ziel:** das Ziel, das `app` sich merkt, bis es ganz auf der Box ist oder nicht mehr gilt (6.3).
- **Warten auf Medien:** Zustand der Wiedergabe-Sitzung: Ein Tobie liegt, sein Ziel wird geholt, gespielt wird noch nichts (Abschnitt 7).
- **Rückfall:** Nur noch bei `nur_lesezeichen`: Die Box gibt das Warten auf und spielt die nächste vorhandene Folge (7.2). Sonst endet das Warten im Stillsein (`ohne-ueberraschung.md`; Ohne Überraschung, 04.12.).
- **Track da:** Die Datei liegt fertig im Medienordner (rsync legt sie erst fertig dorthin) und die Bibliothek ist danach neu geladen.
- **Teilfolge:** eine Ordner-Folge, von der erst ein Teil der Tracks da ist. Ihre Soll-Trackliste steht in `var/teilfolgen.json` (5.3).

## 3. Entscheidungen

### Von Tobias (04.12.)

- **W1-S1 bis W1-S8** wie im `concepts_brief.md`: Ziel zuerst ab Lesezeichen (W1-S1), Warten mit Anzeige (W1-S2), Umschalten aus dem Rückfall (W1-S3), Pause am
  Folgenende und weiter, wenn da (W1-S4), sofort Rückfall wenn Holen nicht geht, sonst nach 2 Minuten (W1-S5), Akku über der Warnung reicht für das Ziel (W1-S6),
  Ton und Ring „lädt“ (W1-S7), HA unverändert (W1-S8).
  **Ohne Überraschung (04.12.):** W1-S3 entfällt. W1-S5 gilt nur noch für `nur_lesezeichen` (nächste vorhandene Folge nach 2 Minuten, P2); sonst gilt Ü2 (Warten ohne
  Grenze, danach Stillsein). W1-S1, W1-S2, W1-S4, W1-S6, W1-S7, W1-S8 bleiben.
- **K14 Start mit Polster (geändert durch Start mit Polster, `start-polster.md` 5.2; ersetzt „Erster Track reicht“):** Bei einer Ordner-Folge startet die Box
  nicht mehr ab dem ersten fertigen Track am Lesezeichen, sondern erst, wenn der Start-Track da ist **und** das Polster (45 s Spielzeit ohne Lücke) erfüllt ist.
  Nicht bei Hauptknopf, „stumm“, Lernmodus und Neustart (start-polster 5.2). Fehlt beim Weiterspielen der nächste Track noch, gilt W1-S4 auf Track-Ebene.
- **W1-S4 mit stiller Frist (geändert durch Start mit Polster, `start-polster.md` 4.1, 5.3, T1, T2):** Eine Lücke am Folgen- oder Track-Ende, die von selbst
  entsteht, bleibt die ersten **5 s** still: kein Ton, Ring „spielt“. Kommt der Track in dieser Zeit, geht es ohne Polster weiter. Erst nach 5 s: Ton `holen`,
  Ring „lädt“ (laute Lücke). Danach startet es erst mit Polster (start-polster 5.3). „Vor“ auf einen fehlenden Track ist keine stille Lücke: Ton sofort (T2).
- **K3 Serie da, Lesezeichen-Folge fehlt:** Erst warten wie W1-S1. Geht Holen nicht oder dauert es über 2 Minuten: die nächste vorhandene Folge der
  eigenen Serie (wie heute). Keine Überraschung und kein späteres Umschalten. Bleibt (P2, Ohne Überraschung, 04.12.): die 2 Minuten zählen ab dem Moment,
  in dem die Art `nur_lesezeichen` ist.
- **K3 „Serie fehlt“ entfällt (Ohne Überraschung, 04.12.):** Fehlt die Serie oder das Folgen-Ziel, gibt es keinen Rückfall; die Box wartet ohne 2-Minuten-Grenze
  und bleibt danach still (`ohne-ueberraschung.md`, Ü2).

### Festlegungen der Projektleitung (PL, 04.12.)

- **E2 Nacheinander, nie parallel:** Die Ziel-Phase ist Teil **eines** Laufs vor dem Hauptteil. Ein laufender Lauf wird für ein neues Ziel in einer
  Netz-Phase abgebrochen und mit Ziel-Phase neu gestartet (5.1). Kein zweiter rsync neben dem laufenden (`fakten.md` 1.5).
- **E3 Ziel-Phase ohne Löschen:** kein `--delete`, kein Trockenlauf der ganzen Auswahl, keine 25-%-Grenze, kein Vorab-Löschen.
- **E4 Bibliothek kennt das Soll:** `Serie.soll` (Folgen laut `serie.json`, in dieser Reihenfolge) und die Soll-Tracks von Teilfolgen (5.3).
- **E5 Ein Ereignis für das Holen:** `ZielHolen(stand="laeuft" | "ende", grund)`. „Track da“ erfährt die Sitzung über `BibliothekGeladen`.
- **E6 Tasten im Warten:** Hauptknopf kurz: Ton `holen` als Rückmeldung (höchstens alle 10 s; Tobias 04.12.). Vor: nichts.
  Zurück: im W1-S4-Warten wie heute in `beendet` (eben gehörte Folge noch einmal). Abnehmen beendet das Warten (P3); geholt wird weiter.
- **E7 Ein Ton für Warten:** neuer Ton `holen` (kurz, freundlich, Pegel nach Entscheidung J): bei Beginn des Wartens (nicht bei einer stillen Lücke am Ende, siehe W1-S4 oben), beim Beginn des Holens auch aus dem Stillsein (`ohne-ueberraschung.md`, `aus_still`; 07.12., Ü3-B10: genau einmal je Warten,
  sonst beim Start), wenn das Hörspiel kommt, und bei der Pause am Folgen- oder Track-Ende (W1-S4), dort erst nach der stillen Frist von 5 s (geändert durch Start mit Polster, `start-polster.md` 4.1, T1; bei „Vor“ auf einen fehlenden Track sofort, T2). Das Umschalten aus der Überraschung entfällt
  (Ohne Überraschung, 04.12.).
- **E8 „stumm“:** Unter „stumm“ wartet die Box nicht, startet nie von selbst und holt ohne Vorrang (wie heute, keine Ziel-Phase, keine Akku-Ausnahme).

## 4. Ablauf im Überblick

1. Tobie wird aufgelegt, Bibliothek ist geladen, Ziel fehlt (Serie fehlt, Folgen-Ziel fehlt, Lesezeichen-Folge oder Lesezeichen-Track fehlt), nicht „stumm“.
2. Holt die Box dieses Ziel schon (`holen` in der Sitzung): gleich weiter mit Schritt 5, ohne neuen Bedarf.
3. Sonst: Sitzung stellt `SyncBedarf("ziel_fehlt", ziel)` und wartet still (Antwortfrist **5 s**, kein Ton, kein Ring).
4. `idle` prüft Regel für das Ziel (W1-S6), offline, Herunterfahren, Update. Nein → sofort `ZielHolen(ende, grund)`: Ende des Wartens (Stillsein bzw. bei `nur_lesezeichen` Rückfall, Schritt 9).
   Ja → `SyncStarten("ziel_fehlt", ziel)` an `app`. `app` prüft Auswahl (P5, P6) und startet den Lauf oder bricht den laufenden ab (5.1).
   Geht nicht → `ZielHolen(ende, grund)`: Ende des Wartens (Schritt 9). Geht → `ZielHolen(laeuft)`.
5. Sitzung: Ton `holen`, Ring „lädt“. Frist **2 Minuten** nur bei `nur_lesezeichen`, ab dem Wechsel der Art (P2); sonst keine Frist (Ü2), nur das Sicherheitsnetz
   von 10 Minuten ohne Fortschritt (`ohne-ueberraschung.md` 5.2, OÜ-W9).
6. Ziel-Phase: Liste, `serie.json`, dann die Lesezeichen-Folge ab dem Lesezeichen-Track. Sobald dieser Track fertig ist, lädt `app` die Bibliothek neu;
   `BibliothekGeladen` → die Sitzung spielt ab Lesezeichen.
7. Die Ziel-Phase holt weiter die nächsten Folgen in der Reihenfolge von `serie.json`, dann den Rest des Ziels. Neue Tracks kommen laufend in die Bibliothek.
8. Das Ende der Ziel-Phase meldet `app` mit `ZielHolen(ende)`. Danach der Hauptteil, beim Auslöser `ziel_fehlt` nur, wenn er auch ohne Ziel dran wäre (G7).
9. `ende` oder Antwortfrist ohne `laeuft`, Ziel fehlt weiter: bei `nur_lesezeichen` (oder nach Ablauf der 2 Minuten) die nächste vorhandene Folge (7.2); sonst Stillsein
   `fehlt` mit Ton `fehlt` (einmal je Auflegen) und Ring blau pulsierend (`ohne-ueberraschung.md` 5.2, OÜ-W3, OÜ-W8). Kommt das Hörspiel später, während der Tobie liegt,
   startet es von selbst (`ohne-ueberraschung.md`, OÜ-S5, OÜ-S9; Ohne Überraschung, 04.12.).

## 5. Sync: Ziel-Phase (`sync.py`)

### 5.1 Auslöser, Abbruch, Modus

- `SyncStarten` bekommt ein optionales Feld `ziel: Ziel | None` (Standard `None`).
  `Ziel(serie_id, ordner, folge | None, lesezeichen_folge | None, lesezeichen_track: int)`. Die Sitzung füllt Serie, Folge und Lesezeichen
  (aus Zuordnung und Zeiger), `app` ergänzt `ordner` aus der gültigen Auswahl. Die Sitzung wendet den Lesezeichen-Ablauf (Entscheidung N, 14 Tage)
  **vorher** an: `lesezeichen_track` ist der wirksame Start (R2-5). Zwei Ziele sind gleich, wenn `serie_id` und `folge` gleich sind (Lesezeichen zählt nicht).
- **Jeder** Lauf beginnt mit der Ziel-Phase, wenn `app` ein offenes Ziel hat (6.3), egal wer ihn auslöst (Ziel, Takt, Netz wieder da, Auswahl neu, B9).
- **Kein Lauf aktiv:** Lauf mit Ziel-Phase starten.
- **Lauf aktiv, Abbruch erlaubt** (neue Marke, gesetzt in Quelle listen, Trockenlauf, Holen des Hauptteils, Ziel-Schritten; ohne `await` zwischen Prüfung
  und Anforderung, wie `holen_revision`): abbrechen mit Grund `ziel` und neu starten.
- **Lauf aktiv, Abbruch nicht erlaubt** (Vorab-Löschen, Aufräumen, Einlesen): Ziel merken, nach dem Ende sofort neuer Lauf. Löschen wird nie unterbrochen.
- **Erster Grund gewinnt:** Neustart nur, wenn der Abbruchgrund noch `ziel` ist (nicht Akku-Tiefstand, Dienstende, Netz weg) und die Ziel-Regel gilt.
- **Entprellen:** Dasselbe Ziel bricht nie ab. Ein **anderes** Ziel bricht eine laufende Ziel-Phase erst nach **3 s** ohne weiteren Wechsel ab;
  das alte Ziel bekommt `ZielHolen(ende, "ersetzt")` und wird vom Hauptteil oder dem nächsten Lauf geholt (keine Warteschlange).
- **B9 trifft die Ziel-Phase nicht:** Die Ziel-Phase setzt `holen_revision` nicht. Eine neue Revision wirkt erst im Hauptteil.
- **Modus hängt am Auslöser (G7, R2-11):**
  - Auslöser `ziel_fehlt`: **nur Ziel-Phase**, außer der Hauptteil wäre ohnehin dran (Revision nicht fertig, nicht im Zustand `wartet`, normale Regel
    erfüllt). Sonst endet der Lauf nach der Ziel-Phase mit `SyncFertig(neu=…)`. Die Sperre `ziel_fehlt` im Zustand `wartet` (`app.py:766-777`) gilt
    nur noch für den Hauptteil.
  - Andere Auslöser (Takt, Netz wieder da, Auswahl neu, Bestätigung) mit offenem Ziel: Ziel-Phase nach der Ziel-Regel, dann der volle Hauptteil wie heute,
    wenn die normale Regel gilt.
  - `Sync.start(grund, ziel)` prüft die Regel je Teil (5.4), nicht einmal für den ganzen Lauf.

### 5.2 Ziel-Schritte

Nach Schritt 0 (Vorarbeit, `auswahl-je-box.md` 5.3) und vor Schritt 1:

- **Z0 Liste:** `rsync --list-only` für den Ordner des Ziels (Namen und Größen). Leer oder Ordner fehlt → `ende("nicht_auf_nas")`.
  Sync schreibt die Soll-Tracks aller fehlenden oder unvollständigen Ordner-Folgen des Ziels nach `var/teilfolgen.json` (5.3).
- **Z1 `serie.json`:** holen, wenn sie fehlt oder auf der Quelle anders ist. Daraus die Reihenfolge `soll`.
- **Start-Folge:** die Lesezeichen-Folge; ohne Lesezeichen die erste Folge in `soll`; bei einem Folgen-Ziel diese Folge.
  Steht die Lesezeichen-Folge nicht in der Liste: Serie auf der Box → K3 (Rückfall in die eigene Serie, die Ziel-Phase holt trotzdem weiter);
  Serie fehlt → erste Folge in `soll`.
- **Schleife:** Bei einer Ordner-Folge zuerst je ein eigener Schritt für den **Start-Track** und die **zwei** Tracks danach (natürliche Reihenfolge, R2-6),
  dann ein Schritt für die übrigen Tracks der Start-Folge ab dort. Bei einer Datei-Folge ein Schritt. Dann je ein Schritt für die
  nächsten **drei** fehlenden Folgen in `soll` nach der Start-Folge. Dann **ein** Schritt für den ganzen Rest des Ziels (übrige Folgen und Tracks vor dem
  Lesezeichen). Bei einem Folgen-Ziel gibt es nur die Start-Folge und ihren Rest.
- Jeder Schritt: Filterdatei `var/ziel.filter` (Regeln (1) bis (3) wie `auswahl.filter`, dann nur die Includes des Schritts, dann `- *`), **ohne `--delete`**,
  mit `--partial-dir` und `--temp-dir` wie heute.
- **Platz:** Vor jedem Schritt `frei ≥ Bytes des Schritts + Reserve` (Größen aus Z0). Für den Start reicht die Start-Folge. Reicht es nicht: `ende("kein_platz")`
  für das Ziel; der Hauptteil kann danach nach `auswahl-je-box.md` 5.2 bis 5.4 Platz schaffen.
- **Warum einzelne Schritte:** rsync holt innerhalb eines Aufrufs immer in seiner Sortierung (`fakten.md` 2). Ein Schritt je Folge hält die Reihenfolge von
  `serie.json` ein; für die nächsten drei Folgen lohnt der Verbindungsaufbau, für den Rest nicht.

**Folgen mit Box-Kopie (Schneller Start, 07.12.; `docs/designs/schneller-start.md` 5.5, P22; Tobias freigegeben am 07.12.):** Steht eine Folge in `kopien` (`mqtt-v1.md`, 3.9), behandelt die Ziel-Phase sie wie eine Ordner-Folge mit dem Pfad `.box/<folge>`; das Original kommt in **keinem** Schritt vor, auch nicht im Schritt „Rest“. **Kein Z0** für diese Folgen (die Namen sind durch `kopien` und das Lesezeichen bekannt). **Höchstens zwei rsync-Aufrufe** bis zum Start: *Fall A* (Folge bekannt, Start bei Stück 1, Folgen-Tobie ohne Lesezeichen): **ein** Aufruf mit `serie.json`, `.box/<folge>/stuecke.json` und `.box/<folge>/001.mp3`. *Fall B* (Serien-Tobie, oder Folgen-Tobie mit Lesezeichen): Aufruf 1 holt `serie.json` und die `stuecke.json` **aller Folgen der Serie in `kopien`** (wenige KB); daraus rechnet die Ziel-Phase die Start-Folge (Lesezeichen-Folge, sonst die erste in `soll`) und das Start-Stück k (`core-interface.md`, 6.3, Übertrag); Aufruf 2 holt Stück k und k+1, der Start kommt, sobald k da ist. Danach die weiteren Stücke einzeln, dann der Rest. **Rückfall (P37):** Ohne Z0 gibt es hier keine Quellenliste. Die Ziel-Phase erkennt den Rückfall nach Aufruf 1: Liegt danach `.box/<folge>/stuecke.json` der Start-Folge nicht lokal vor (HA baut gerade neu), holt sie die Folge als Original wie heute (ein weiterer Aufruf, selten). Die Bedingung „`stuecke.json` in `quelle.dateien`“ (`auswahl-je-box.md`, 5.3 Schritt 3) gilt nur im Hauptteil, der die Quellenliste hat. Der Zeiger-Übertrag rechnet `lesezeichen_position_s` als gespeicherte Position (P36): Die Ziel-Phase holt Stück k und k+1.

### 5.3 Tracks einzeln sichtbar; Teilfolgen (K14)

- **Kein `--delay-updates`**, kein eigener Partial-Ordner. Jede Datei erscheint wie heute erst fertig im Medienordner (Partial und Temp liegen außerhalb).
  Der Partial-Ordner wird nicht geleert; ein abgebrochener Schritt setzt beim nächsten Mal fort.
- **Fertige Tracks erkennen:** Während eines Ziel-Schritts prüft Sync alle **2 s**, welche Soll-Dateien des Schritts jetzt im Medienordner liegen (nur `stat`).
  Ist eine neue dazugekommen, meldet Sync das an `app` („Datei da“, intern). Eine Datei am Zielort ist immer ganz, weil rsync sie erst fertig dorthin legt.
- **`var/teilfolgen.json`** (neue Zustandsdatei, Vertrag `data-model.md`):
  `{"schema_version": 1, "folgen": {"<ordner>/<folge>": ["01.mp3", "02.mp3", …]}}`, Tracks in natürlicher Sortierung (wie die Bibliothek sortiert).
  Geschrieben von Sync nach Z0 **und** nach der Quellen-Liste des Hauptteils für alle Ordner-Folgen im Plan mit fehlenden Tracks (R2-4), atomar nach 1.2,
  nur bei Änderung. Jede Liste **ersetzt** die Einträge ihrer Folgen ganz (fehlt ein Track auf dem NAS, verschwindet er aus dem Eintrag).
  Z0 und Hauptteil benutzen dieselbe Audio-Erkennung, dieselben Ausschlüsse und dieselbe Sortierung wie die Bibliothek (eine Funktion in `library.py`),
  `--list-only` mit `-8` wie Schritt 1 (R2-13). Abgleich nur über Namen, nicht über Größen. Ein Eintrag fällt weg, sobald alle seine Tracks da sind, oder seine Serie nicht mehr
  auf der Box ist (am Ende jedes Schritts und jedes Laufs geprüft). Die Bibliothek liest sie nur.
- **Box-Kopie (Schneller Start, 07.12., P23):** Die Soll-Liste einer Kopie liest die Bibliothek **immer aus `stuecke.json`** (Pfade `.box/<folge>/<datei>`); `var/teilfolgen.json` gilt nur für Ordner-Folgen. Die Ziel-Phase meldet „Datei da“ für ein Stück **erst, wenn `stuecke.json` lokal gültig ist** (rsync sendet sortiert; bei Fall B ist das von selbst erfüllt).
- **Bibliothek:** Für eine Ordner-Folge mit Eintrag ist `Serie.tracks[folge]` die **Soll-Liste**; `Serie.fehlende_tracks[folge]` nennt die Tracks, die noch
  nicht da sind. Eine Teilfolge ohne einen einzigen Track zählt als fehlende Folge. Ohne Eintrag gilt wie heute: Tracks = was im Ordner liegt.
- **Bekannte Grenze:** rsync sortiert Bytes, die Bibliothek natürlich. Bei Track-Namen ohne führende Null (`1.mp3` … `100.mp3`) kommen nach den drei
  einzelnen Start-Tracks die übrigen in Byte-Reihenfolge. W1-S4 auf Track-Ebene wartet dann länger; nichts geht verloren.
- **Ersetzter Track:** Holt rsync eine neuere Fassung eines Tracks, der schon da ist, zählt er weiter als da; die neue Fassung gilt ab dem nächsten Laden.
  Harmlos.

### 5.4 Regel, Revision, Schutz

- **Ziel-Regel (W1-S6):** `sync_erlaubt(..., nur_ziel=True)`: `home` immer; `hotspot`: Lader **oder** Akku über `warnung_prozent` (Konfiguration, 10 %);
  `offline`: nein. Hotspot ohne Lader mit unbekanntem Akku: nein (wie heute). Die Regel steht nur in `syncregel.py`. `warnung_prozent` kommt wie
  `leerlauf_abschalten` über den Zustand an `idle` (`idle.py:144`) und als Wert an `Sync` (der Kern liest keine Konfiguration) (R2-17).
- **Hauptteil:** vor Schritt 1 die **normale** Regel neu prüfen. Gilt sie nicht, endet der Lauf mit `SyncFertig(neu=…)`; „Rest wartet auf die Regel“ steht nur im
  Protokoll (G11). Der Takt versucht es später wie heute.
- Akku-Tiefstand (5 %) bricht auch die Ziel-Phase ab (wie heute). Ein Lauf, der bei 12 % beginnt, darf bis 5 % laufen (Folge von W1-S6).
- **Revision:** Die Ziel-Phase prüft das Ziel beim Start gegen die gültige Auswahl (P5, P6). Eine neue Revision während der Ziel-Phase bricht nicht ab.
  Fehlt das Ziel in der gültigen Auswahl, wartet `app` höchstens 10 s auf eine **neuere** Auswahl (6.1, 07.12., Ü3-B4). Enthält sie das Ziel, beginnt die
  Ziel-Phase auch im Lauf `auswahl_neu` (W1-Regel für laufende Läufe).
- **Schutz im Hauptteil (G6):** Das Ziel eines liegenden Tobies und das offene Ziel gelten beim Vorab-Löschen und Aufräumen als **fest**, wie die spielende
  Serie und die Warteschlange heute (`_fest_ordner`). Ist das Ziel nicht mehr in der Auswahl, wird es gelöscht, sobald es nicht mehr fest ist.

### 5.5 Ende und Fehler

| Fall | `ZielHolen` | Lauf |
|---|---|---|
| Ziel nicht in der gültigen Auswahl (P5) | `vorgemerkt`; ohne neuere Auswahl mit dem Ziel nach höchstens 10 s `ende("nicht_in_auswahl")`, sonst Ziel-Phase (07.12., Ü3-B4) | kein Lauf für das Ziel, bis die Frist um ist oder die Auswahl da ist |
| Wartend auf die Auswahl: Abheben bzw. anderes Ziel (07.12., Ü3-B4) | `ende("abgehoben")` bzw. `ende("ersetzt")` für das wartende Ziel | kein Lauf für das Ziel |
| Ziel weggelassen (P6) | `ende("weggelassen")` | kein Lauf für das Ziel |
| Regel, offline, `zu_frueh`, Herunterfahren, Update (`idle`) | `ende("regel" \| "offline" \| "zu_frueh" \| "beschaeftigt")`; bei `regel`, `offline`, `zu_frueh` bleibt das Ziel offen (6.3, 07.12., Ü3-B9) | kein Lauf |
| `Sync.start` lehnt ab (`regel`, `nicht_eingerichtet`, `nichts_zu_holen`) | `ende(grund)` von `app` | kein Lauf |
| Abbruch gerade nicht erlaubt (Löschen, Aufräumen, Einlesen) | `vorgemerkt` | Ziel-Phase im nächsten Lauf, gleich danach |
| Z0 leer oder Ordner fehlt (K13) | `ende("nicht_auf_nas")` | Hauptteil, wenn dran (5.1) |
| Kein Platz für den nächsten Schritt | `ende("kein_platz")` | Hauptteil, wenn dran |
| Netz weg, `quelle_fehlt`, `anmeldung`, `rsync_fehler` | `ende(grund)` | endet mit `SyncAbgebrochen(grund)` |
| Akku-Tiefstand, Dienstende | `ende(grund)` | endet wie heute |
| Ersetzt durch ein anderes Ziel | `ende("ersetzt")` für das alte | Neustart mit dem neuen |
| Ziel-Phase fertig | `ende()` (ohne Grund) | Hauptteil, wenn dran, sonst `SyncFertig` |

Schon geholte Tracks bleiben immer. `app` lädt danach die Bibliothek neu (6.2).

## 6. `app` (Vermittlung)

### 6.1 Antworten, Ziel und Phase je Lauf (R2-1)

- `app` führt je Lauf `lauf_ziel: Ziel | None` und `phase: "ziel" | "haupt" | "aus"`.
- **`laeuft`:** beim Beginn der Ziel-Phase (auch in einem Takt-Lauf mit offenem Ziel) und als Antwort auf jede Anfrage für dieses Ziel, solange `phase == "ziel"`.
- **`vorgemerkt`:** Ein Lauf ist in einer Phase ohne Abbruch (5.1); die Ziel-Phase kommt gleich danach (R2-9).
- **`ende`:** **genau eins** beim Verlassen der Ziel-Phase, aus jedem Grund (fertig, Fehler, Abbruch, ersetzt), danach `lauf_ziel = None`. Läuft danach der
  Hauptteil, ist das Holen des Ziels für die Sitzung trotzdem vorbei. `ersetzt` ist der Grund dieses einen Endes und kommt erst, wenn die alte Ziel-Phase
  wirklich aufgehört hat; das neue Ziel bekommt sein eigenes `laeuft`.
- **Ohne Lauf:** Lehnt `Sync.start` ab (`regel`, `nicht_eingerichtet`, `nichts_zu_holen`), antwortet `app` selbst mit `ende(grund)`. Liefert `Sync.start` `False`, weil inzwischen ein Lauf begann, gilt der Weg „Lauf aktiv“ (5.1).
- **Warten auf eine neuere Auswahl (07.12., Ü3-B4):** Steht das Ziel nicht in der gültigen Auswahl (`nicht_in_auswahl`), antwortet `app` mit `vorgemerkt`
  und wartet höchstens `ZIEL_AUSWAHL_WARTEN_S` = 10 s auf eine **neuere** Auswahl. Die Konfiguration kommt bei einem neu zugeordneten Tobie oft etwa 250 ms
  vor der Auswahl. Enthält die neue Auswahl das Ziel, beginnt die Ziel-Phase (auch im Lauf `auswahl_neu`). Sonst, oder wenn die 10 s um sind,
  `ende("nicht_in_auswahl")`. Abheben während des Wartens: `ende("abgehoben")`; ein anderes Ziel: `ende("ersetzt")` für das wartende Ziel. Je Ziel genau ein `ende`.
- Jede Anfrage bekommt innerhalb von 5 s eine Antwort. Ablehnungen von `idle` (5.5) gehen ohne `app` direkt an die Sitzung, mit demselben Ereignis.

### 6.2 Bibliothek nachziehen

- Bei „Datei da“ (5.3): MPD `update` für den Ordner des Ziels (`player._aktualisiere`, `fakten.md` 3.3), dann **Teilladen**: nur der Ordner des Ziels wird neu
  gelesen (`_serie_aus_ordner`) und in die Serienliste getauscht; `BibliothekGeladen` trägt wie heute die ganze Bibliothek (R2-10).
  Höchstens **ein** Teilladen je 5 s; das erste nach einem Warten sofort.
- Dauern: ein Speicher im Prozess, den jedes Laden (auch `DauerLauf`) mitnutzt, damit kein Kopf zweimal gelesen wird. `var/dauern.json` schreibt nur das
  letzte volle Laden des Laufs, wie heute.
- `_bibliothek_neu_laden` verwirft keine Anforderung während eines laufenden Ladens (`app.py:780-781`): sie wird gemerkt und danach nachgeholt.
- Nach **jedem** Ende eines Laufs, der etwas geholt hat, Bibliothek neu laden (heute nur nach Löschen, `app.py:612`).
- **Reihenfolge:** `ZielHolen(ende)` geht erst **nach** dem letzten `BibliothekGeladen` der Ziel-Phase in den Kern (gleiche Warteschlange).

### 6.3 Offenes Ziel

- `app` merkt sich das Ziel des letzten `SyncStarten` mit Ziel als **offenes Ziel**.
- Es bleibt, bis das Ziel ganz da ist (Ziel-Phase ohne Fehler fertig), ein anderes Ziel es ersetzt, oder es nicht mehr in der gültigen Auswahl steht
  (`nicht_in_auswahl`, `weggelassen`, `nicht_auf_nas`).
- Nach `regel`, `offline`, Netz weg, Akku-Tiefstand bleibt es: Der nächste Lauf (Takt, Netz wieder da) beginnt mit seiner Ziel-Phase. So greift W1-S3 nach einem
  Netzverlust früh, und eine abgebrochene Teil-Serie wird zuerst fertig (G9).
- Nach `kein_platz` ruht es, bis ein Hauptteil gelaufen ist (der Platz schaffen kann); dann gilt es wieder (R2-15).
- **Von `idle` abgelehnt (07.12., Ü3-B9):** Lehnt `idle` eine Ziel-Anfrage selbst ab (`offline`, `regel`, `zu_frueh`), bekommt die Sitzung `ende(grund)` wie
  bisher, ohne zweites `ende`. `idle` hält die Ablehnung in seinem Zustand fest (`abgelehnt`, `abgelehnt_nr`). `app` liest das nach jedem Schritt und merkt
  das Ziel als offenes Ziel vor (`ZielVermittlung.merke`), wenn es in der gültigen Auswahl steht. Der nächste erlaubte Lauf (Netz zurück, Takt, Regel
  erfüllt) beginnt dann mit der Ziel-Phase.
- **Abweichung von P3 nur für dieses vorgemerkte Ziel (07.12., Ü3-B9):** Wird der Tobie abgehoben, ein anderer Tobie aufgelegt oder ein gesperrter Tonie aufgelegt (`Gesperrt`, 07.12., Entscheidung PL), fällt es weg. Ein
  Wiederauflegen derselben Kennung lässt es stehen. Ein offenes Ziel aus einer angenommenen Anfrage bleibt auch beim Abheben.
- Abnehmen des Tobies ändert es sonst nicht (P3). Es wird nicht gespeichert; nach einem Neustart ist es weg (K19).

## 7. Kern

### 7.1 Neue Eingänge und Felder

- Ereignis **`ZielHolen(serie_id, folge | None, stand: "laeuft" | "vorgemerkt" | "ende", grund: str | None)`** von `app` oder intern von `idle`.
- `idle`: `ziel_fehlt` mit Ziel wird bei laufendem oder offenem Sync **nicht** ignoriert, sondern als `SyncStarten("ziel_fehlt", ziel)` weitergegeben.
  Die 60-s-Sperre (`ZIEL_FEHLT_SPERRE_S`) gilt je Ziel. Ablehnung → `ZielHolen(ende, grund)` im selben Durchlauf. Regel mit `nur_ziel=True`.
  Dazu (R2-8): `SyncAbgebrochen("ziel")` beendet in `idle` den Sync **nicht** (der Neustart folgt; sonst fährt die Box ohne Strom in der Lücke herunter).
  Warten auf Medien zählt als **belegt** (über `SitzungGeaendert`). Jedes `ZielHolen` löscht `sync_offen`.
- `Abspielen.gekuerzt: bool` (Liste vor einer Lücke abgeschnitten, 7.3) und `FolgeZuEnde.teil: bool` (der Player setzt es, wenn `gekuerzt` war) (R2-2).
- `Serie.soll: tuple[str, ...]` (Folgen laut `serie.json`, ohne gewollt Weggelassene, B4; leer ohne `serie.json`). `fehlend` wird daraus abgeleitet.
- `Serie.fehlende_tracks: Mapping[str, frozenset[str]]` (5.3). `Serie.tracks[folge]` ist bei Teilfolgen die Soll-Liste.
- `Zustand`: `medien_ziel: Ziel | None` (gesetzt = Warten), `medien_wartet_bis: float | None` (Frist; `None` = ohne Frist, W1-S4),
  `holen: (Ziel, laeuft_seit: float) | None` (das Ziel, das gerade geholt wird; höchstens eins), `holen_ton_zuletzt: float | None`,
  `letzte_datei: float | None` (Zeit des letzten `BibliothekGeladen` mit neuer Datei des Ziels; für das 10-Minuten-Netz).
- `ZielHolen(laeuft)` ohne Warten setzt nur `holen`. `ZielHolen(ende)` löscht `holen` nur, wenn das Ziel gleich ist; ein `ende` für ein anderes Ziel als
  `medien_ziel` ändert am Warten nichts.
- `ZustandMelden.wartet_medien: bool = False` (für den Ring), berechnet in `session.py` wie `kennzeichen`.

### 7.2 Zeilen der Tabelle „Wiedergabe-Sitzung“ (neu oder geändert)

„Ziel fehlt“ heißt: Serie fehlt, Folgen-Ziel fehlt, Lesezeichen-Folge steht in `fehlend` oder Lesezeichen-Track steht in `fehlende_tracks`.
Nur bei `bibliothek_da`. **„Serie da“** heißt: mindestens eine Folge der Serie ist da; eine Serie mit `serie.json`, aber ohne Folge, gilt als fehlend (R2-7).

| Zustand | Ereignis | Aktion | neuer Zustand |
|---|---|---|---|
| `leer`, `pausiert`, `beendet` | `PLACED`, Ziel fehlt, nicht „stumm“, `holen` ist dieses Ziel | wie Zeile `ZielHolen(laeuft)` (Frist läuft weiter ab `laeuft_seit`) | Warten |
| `leer`, `pausiert`, `beendet` | `PLACED`, Ziel fehlt, nicht „stumm“, sonst | `SyncBedarf("ziel_fehlt", ziel)`, Antwortfrist 5 s, still | Warten |
| Warten | `ZielHolen(laeuft)` für das Ziel | `holen` setzen, `TonSpielen("holen")` (höchstens alle 10 s; in der stillen Frist `leise_luecke` kein Ton, `start-polster.md` 4.1, geändert durch Start mit Polster), Ring; Frist 120 s nur bei `nur_lesezeichen`, ab Wechsel der Art (P2; Ohne Überraschung, 04.12.) | Warten |
| Warten (still) | `ZielHolen(vorgemerkt)` | Antwortfrist auf 30 s ab Auflegen verlängern; kein Ton, kein Ring | Warten (still) |
| Warten (still) | Antwortfrist abgelaufen ohne `laeuft` | `nur_lesezeichen`: nächste vorhandene Folge, `spielt`; sonst Stillsein `fehlt` (`ohne-ueberraschung.md` 5.2, OÜ-W2, OÜ-W3; Ohne Überraschung, 04.12.) | `spielt` bzw. Stillsein |
| Warten | `BibliothekGeladen`, Lesezeichen-Track jetzt da, Polster erfüllt (geändert durch Start mit Polster, `start-polster.md` 5.2; ersetzt K14) | Abspielen ab Lesezeichen (ohne Ton). Polster nicht erfüllt: Warten bleibt, ohne Ton | `spielt` bzw. Warten |
| Warten | `ZielHolen(ende)`, Antwortfrist oder Frist abgelaufen, Ziel fehlt weiter | Ohne Polster-Prüfung (`start-polster.md` 5.2). `holen` löschen (bei `ende`); `nur_lesezeichen`: nächste vorhandene Folge, `spielt`; sonst Stillsein `fehlt` (`ohne-ueberraschung.md` 5.2, OÜ-W6 bis OÜ-W9; Ohne Überraschung, 04.12.) | `spielt` bzw. Stillsein |
| Warten | `REMOVED` | Warten beenden (geholt wird weiter) | `pausiert` (ohne Tobie) |
| Warten | Hauptknopf kurz | `TonSpielen("holen")` (höchstens alle 10 s); in der stillen Frist nichts (`start-polster.md` 4.1, geändert durch Start mit Polster) | Warten |
| Warten | Vor | nichts | Warten |
| Warten | `StummBeginnt` | Warten beenden wie bei `spielt` | `gehalten` |
| Warten | `KonfigGeladen`, Zuordnung zeigt jetzt anders | wie neues `PLACED` mit dem neuen Ziel | je nach Ziel |
| Warten | `KonfigGeladen`, Zuordnung gleich | nichts | Warten |
| Warten | `LernenGeaendert(True)`, `HerunterfahrenAngefordert`, `DienstEndet` | Warten beenden (wie Abnehmen), dann wie heute; ohne spielbares Ziel Stillsein (`ohne-ueberraschung.md` 5.2, OÜ-W10) | wie heute |
| `spielt` | `FolgeZuEnde(teil=True)`, nächster Track inzwischen da | `Abspielen` ab dem nächsten Track (ohne Ton, ohne Pause) | `spielt` |
| `spielt` | Vor, nächster Track fehlt, `holen` ist diese Serie | wie Zeile W1-S4 unten (Zeiger auf den fehlenden Track, Ton, Warten), aber **Ton sofort, ohne stille Frist** (T2, `start-polster.md` 4.1, geändert durch Start mit Polster) | `beendet` + Warten |
| `spielt` | Vor, nächster Track fehlt, sonst | nächster vorhandener Track, sonst nächste Folge (wie heute) | `spielt` |
| `spielt` | Folge oder Teilfolge (`teil=True`) zu Ende, nächster Track oder nächste Folge (in `soll`) fehlt, `holen` ist diese Serie | Zeiger auf den fehlenden Track bzw. die fehlende Folge (Track 0, Position 0) speichern; **kein** Ton, `leise_luecke` setzen, `stille_bis` = jetzt + 5 s (`start-polster.md` 4.1, geändert durch Start mit Polster; vorher Ton sofort) | `beendet` + Warten, stille Frist (ohne Frist) |
| `spielt` | Folge oder Teilfolge (`teil=True`) zu Ende oder Vor am letzten Track, nächster Teil fehlt, `holen` ist diese Serie **nicht** (geändert durch Lücke ohne Netz, `luecke-ohne-netz.md` 4.1, L1, L2, T2) | Zeiger auf den fehlenden Teil speichern; stille Frist 5 s wie oben (`leise_luecke`, kein Ton, Ring „spielt“). Kommt `ZielHolen(laeuft)` in dieser Zeit: Warten mit Holen. Sonst **stilles Warten**: `luecke_still`, Ring `STILL`, Ton `luecke` einmal je Lücke (F1, E5), **kein** Ton `holen` (GB-15) | `beendet` + stilles Warten |
| `beendet` + stilles Warten (`luecke_still`) | `ZielHolen(laeuft)` | `luecke_still` aus, `letzte_datei` und `medien_seit` = jetzt (GB-2), Warten mit Holen; Ton `holen` mit dem üblichen Abstand (F3) | `beendet` + Warten |
| `beendet` + stilles Warten (`luecke_still`) | `BibliothekGeladen`, der Teil ist da | Abspielen ab Zeiger, wenn `selbststart_erlaubt`; mit Polster (`start-polster.md` 5.3), wenn geholt wird; ohne Holen spielt die Box, was da ist (GB-19); **(Tobias 10.12., CR-3)** im stillen Warten mit laufendem Sync ebenfalls erst mit Polster (`luecke-ohne-netz.md` 4.2) | `spielt` |
| `beendet` + stilles Warten (`luecke_still`) | Hauptknopf kurz | Ton `luecke` wiederholen (höchstens alle 10 s), `SyncBedarf("ziel_fehlt", ziel)` neu anfragen (GB-7) | Warten (still) |
| `beendet` + stilles Warten (`luecke_still`) | Vor | fehlt ein Track und liegt dahinter in derselben Folge ein vorhandener: dorthin (F2); fehlt nur noch die nächste Folge: nichts (T2) | `spielt` bzw. Warten (still) |
| `beendet` + stilles Warten (`luecke_still`) | Zurück | Folge von vorn; das Lesezeichen wandert mit (GB-7) | `spielt` |
| `beendet` + stilles Warten (`luecke_still`) | `ZielHolen(ende)` mit Grund „kommt nie“ oder „vergeblich“ | Warten beenden wie heute (übrige vorhandene Tracks, sonst Folgenende) (`luecke-ohne-netz.md` 4.3) | wie heute |
| `beendet` + stilles Warten (`luecke_still`) | `ZielHolen(ende)` mit einem anderen Grund | stilles Warten bleibt (4.3, E3) | Warten (still) |
| `beendet` + stilles Warten (`luecke_still`) | Abheben, anderer Tobie, Lernmodus, Herunterfahren, „stumm“ | wie heute; `luecke_still` und `luecke_angesagt` löschen (GH-10); Zeiger bleibt gespeichert | je nach Fall |
| `beendet` + stilles Warten (`luecke_still`) | Netz da, 5 min seit dem letzten Versuch | Ziel erneut anfragen (Takt, GB-10) | Warten (still) |
| `beendet` + Warten, stille Frist (`leise_luecke`) | `BibliothekGeladen`, der Track ist da (vor Ablauf der Frist) | Abspielen ab Zeiger, ohne Ton, ohne Polster-Prüfung (`start-polster.md` 4.1, Punkt 3) | `spielt` |
| `beendet` + Warten, stille Frist (`leise_luecke`) | `stille_bis` erreicht, Track fehlt weiter | `leise_luecke` löschen, `wartet_medien` setzen (Ring „lädt“), Ton `holen`, wenn `HOLEN_TON_ABSTAND_S` es erlaubt (`start-polster.md` 4.1, Punkt 4) | `beendet` + Warten (laute Lücke) |
| `beendet` + Warten, stille Frist (`leise_luecke`) | `ZielHolen(ende)` oder Netz | wie Zeile „`beendet` + Warten (W1-S4)“ unten, ohne Ton (`start-polster.md` 4.1) | wie heute |
| `beendet` + Warten (W1-S4, laute Lücke) | `BibliothekGeladen`, der Track ist da und das Polster erfüllt | Abspielen ab Zeiger (`start-polster.md` 5.3, geändert durch Start mit Polster) | `spielt` |
| `beendet` + Warten (W1-S4, mit Holen) | `ZielHolen(ende)` und Track fehlt weiter, oder 10 min ohne neue Datei des Ziels | Warten beenden; bei einer Track-Lücke zuerst die übrigen vorhandenen Tracks derselben Folge, sonst wie heutiges Folgenende (nächste vorhandene Folge, sonst `beendet`) (PL, Review W1-2) | wie heute |
| `beendet` + Warten (W1-S4) | `PLACED` eines anderen Tobies | wie heute (`_auflegen` löscht das Warten) | je nach Tobie |
| `beendet` + Warten (W1-S4) | Zurück | wie heute in `beendet` (eben gehörte Folge noch einmal) | `spielt` |
| `leer`, `pausiert` | `PLACED`, Ziel fehlt, „stumm“ | `gehalten`, Hinweiston, `SyncBedarf` **ohne** Ziel (E8); ohne spielbares Ziel Stillsein `fehlt` (`ohne-ueberraschung.md` 5.2, OÜ-A9; Ohne Überraschung, 04.12.) | `gehalten` |

**Zeilen „W1-S4“ in 7.2 gelten nur noch mit Holen** (geändert durch Lücke ohne Netz, `luecke-ohne-netz.md` 4.1, 4.2): Ohne Holen gilt das stille Warten.

**Rückfall (K3, geändert; Ohne Überraschung, 04.12.):**

- **Serie fehlt** oder **Folgen-Ziel fehlt:** kein Rückfall mehr. Warten ohne Frist, danach Stillsein `fehlt`; das Verhalten (Zeilen OÜ-A8 bis OÜ-A10, OÜ-W1 bis OÜ-W13, OÜ-S1 bis OÜ-S18)
  steht in `ohne-ueberraschung.md` 5.2 und wird hier nicht wiederholt. Kommt das Ziel später, startet es von selbst (kein W1-S3).
- **Serie da, nur Lesezeichen-Folge oder Lesezeichen-Track fehlt** (`nur_lesezeichen`): nach 2 Minuten, bei `ZielHolen(ende)` oder ohne `laeuft` nach der Antwortfrist die
  erste vorhandene Folge in `soll` nach dem Lesezeichen (heute `zeiger_folge_fehlt`). Kein späteres Umschalten. Unter „stumm“ oder nach Neustart wird sie still gesetzt
  (`ohne-ueberraschung.md` OÜ-A10a, OÜ-W10). **Geändert durch Lücke ohne Netz (`luecke-ohne-netz.md` 4.4):** Liegt beim Auflegen, nach „stumm“ aus, nach dem Lernmodus aus oder nach dem Neustart mit Hauptknopf der Zeiger auf einem fehlenden Teil, der noch kommen kann, gilt das Warten am Ende aus 4.1: Anfrage, stille Frist, dann stilles Warten. Der Skip nach 2 Minuten bleibt nur, wenn das Ziel „kommt nie“ meldet.

**Unter „stumm“** startet die Sitzung nie von selbst: kein Warten, kein Selbststart aus dem Stillsein, kein W1-S4-Weiter (E8; `selbststart_erlaubt`, `ohne-ueberraschung.md` 5.1).

**„Gehört“ (R2-2):** `FolgeZuEnde(teil=True)` ist kein Ende der Folge. Die „Gehört“-Sitzung bleibt offen und läuft weiter, wenn das Hörspiel nach dem Warten
weiterspielt (Pausenregel wie heute, 30 Minuten). Die 60-s-Regel bei unbekannter Dauer greift dabei nicht.

### 7.3 Zeiger, nächste Folge, Abspielen

- **Eine** Funktion „nächste Folge“ über `soll` für alle Aufrufer: Folgenende, Restregel (Entscheidung I), Lesezeichen-Ablauf (N), Vor/`springe`,
  `_player_fehler`. Fehlt die nächste Folge und ist `holen` diese Serie: W1-S4. Fehlt sie ohne Holen: stilles Warten am Ende an der fehlenden Folge (geändert durch Lücke ohne Netz, `luecke-ohne-netz.md` L2, 4.1). Die nächste vorhandene Folge gilt nur bei „kommt nie“ oder „vergeblich“ (4.3), sonst wie heute. Bei einem Folgenende gilt dabei die stille Frist von 5 s, kein Ton davor; bei „Vor“ (7.2) nicht (`start-polster.md` 4.1, geändert durch Start mit Polster).
- Ohne `soll` (keine `serie.json`) wie heute über die vorhandenen Folgen.
- `Zeiger.index` zählt in `soll`. **Alle** Zeigerfunktionen (`index_am_zeiger`, `ort_am_zeiger`, `aktueller_index`, `springe`, `pointer.py`) rechnen in `soll`
  (R2-16). Zeiger nie zurück auf Folge 1, solange geholt wird.
- Der Lesezeichen-Ablauf ist schon vor der Anfrage angewandt (5.1). Nach dem Warten prüft der Start die Restregel; bei einer Teilfolge entfällt sie
  (Dauer unbekannt). Ergibt sie eine fehlende nächste Folge, beginnt ein neues Warten mit **neuer** Frist von 2 Minuten, ohne neuen Ton (R2-5). **Geändert durch Lücke ohne Netz (`luecke-ohne-netz.md` 4.1, GB-9):** Ohne Holen gilt stattdessen das stille Warten ohne Frist (kein Skip); mit Holen bleibt es bei der Frist; die Restregel hat keine stille Frist (`start-polster.md` 4.1, geändert durch Start mit Polster). Dieses Warten hat die Art `nur_lesezeichen` (die Serie ist da); die Frist gilt darum weiter, `k3_seit` beginnt neu (Ohne Überraschung, 04.12., PL).
- **Abspielen einer Teilfolge** (R2-3; geändert durch Lücke ohne Netz, E2: auch ohne Holen): `Abspielen.tracks` ist die Soll-Liste **bis vor den ersten fehlenden Track ab dem
  Start-Track**, `gekuerzt = True`. Fehlende Tracks vor dem
  Start-Track überspringt der Player schon heute (`player._vorhandene_tracks`). So spielt MPD nie über eine Lücke, und die Nummern der Tracks bleiben die der
  Soll-Liste (Lesezeichen bleibt richtig). `FolgeZuEnde(teil=True)` am Ende dieses Stücks führt in die Zeilen von 7.2.
- **Ohne Holen** (geändert durch Lücke ohne Netz, E2, 09.12.): dasselbe, die Liste endet vor der ersten Lücke, `gekuerzt = True`. Der Player spielt nie über eine Lücke;
  die Folge endet an der Lücke als `FolgeZuEnde(teil=True)` und geht ins stille Warten (7.2). So geht kein vorhandener Track hinter einer Lücke verloren.
- Zurück auf einen fehlenden Track vor dem Lesezeichen spielt still den aktuellen Track neu (der Player überspringt die Lücke). Bekannt, harmlos.

### 7.4 Wo im Code (K12)

- `medien_*` und das Warten am **Anfang** von `_auflegen` und in `_abgehoben` löschen; `holen` nur bei `ZielHolen(ende)` löschen.
- Das Warten kommt in `_auflegen` **nach** den Zweigen Lernen, Strom-Start (HW8), Dienst-Neustart, „stumm“ und Aktionskarte (Entscheidung G bleibt).
- `_takt`: der Zweig für Fristen des Wartens steht **vor** `if z.modus != "spielt": return`.
- `_start` löscht `medien_*`. `_ruhe` und `_pausiere` lassen sie stehen.
- Neustart des Dienstes oder der Box (Ohne Überraschung, 04.12., P10): Das Warten ist weg, ebenso das offene Ziel aus `app`. Entscheidung G gilt weiter: Der Tobie liegt,
  nichts spielt von selbst (`kein_selbststart`, `ohne-ueberraschung.md` 5.1). Fehlt sein Ziel, fragt die Sitzung es an (`SyncBedarf("ziel_fehlt", ziel)`) und
  das Hörspiel wird geholt; gespielt wird erst auf Tastendruck. Vorher: „nach Neustart kein Ziel“.

## 8. Ton und Ring

- Neuer Ton `holen` (E7): `events.TonSpielen`, `make_sounds.py`, `lautheit.json`, Tests (`fakten.md` 6.1). Steht in `_TOENE_UNTER_STUMM` (`core.py:43`), falls er
  doch einmal unter „stumm“ ausgelöst wird.
- Neuer Ring-Zustand **`laedt`**: ein langsam umlaufender Punkt mit Schweif (Vorlage Komet aus `_aufwachen`), Blau, 12 bis 25 %, solange `wartet_medien`.
  In „leiser“ und bei Gute Nacht gedämpft wie die Lade-Anzeige (`LADEN_HELL_RUHE`, `AKKU_HELL_LEISER`). Vorrang: unter Aufwachen, Akku, unbekannte Karte, Leser
  unterbrochen, Lernmodus; **vor** Pause. Gilt auch im Strom-Zustand `leerlauf` mit liegendem Tobie. CUJ 18 in `box-software.md` ergänzen.

## 9. HA

Unverändert (W1-S8). `mqtt-v1.md` bleibt: `sitzung` ist im Warten `pausiert` bzw. `beendet`; `sync` meldet „läuft“ und in der Ziel-Phase **kein** `prozent`
(der Vertrag erlaubt das, „wenn die Box die erste Zahl hat“). Der neue Abbruchgrund `ziel` erscheint als Freitext in `grund`.

## 10. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

- **`core-interface.md`:**
  - `ZielHolen` (neu, Stände `laeuft`, `vorgemerkt`, `ende`), Datentyp `Ziel` (Gleichheit über Serie und Folge), `SyncStarten.ziel`, `SyncBedarf.ziel` wird
    `Ziel` (bisher `tuple[str, str | None]`, `core-interface.md:350`), Abbruchgrund `ziel`, `ZustandMelden.wartet_medien`, `TonSpielen` `holen`,
    `Abspielen.gekuerzt`, `FolgeZuEnde.teil`.
  - Satz zu `SyncStarten` (`core-interface.md:382`, „nicht doppelt“): gilt nicht für `ziel_fehlt` mit Ziel.
  - `Serie.soll`, `Serie.fehlende_tracks`, `Serie.tracks` bei Teilfolgen (3.8).
  - 5.2 `idle`: `ziel_fehlt` mit Ziel nicht ignorieren, Sperre je Ziel (statt `bedarf_ziel` mit einem Platz), Ablehnung als `ZielHolen(ende)`, Regel `nur_ziel`,
    `SyncAbgebrochen("ziel")` beendet den Sync nicht, Warten auf Medien ist belegt.
  - Zeigerregel 6.3: nächste Folge über `soll`; fehlt sie und wird geholt, Warten (W1-S4).
  - Zeilen 670 bis 672: Die Fassung mit Umschalten aus der Überraschung (Rev. 3) entfällt; maßgeblich ist `ohne-ueberraschung.md` Abschnitt 7 (Ohne Überraschung, 04.12.).
  - Abschnitt 9 (Fälle) und die Sitzungstabelle nach 7.2.
- **`box-software.md`:** Tabelle Wiedergabe-Sitzung (Zeile „`PLACED` … fehlende Serie oder Folge“ und neue Zeilen nach 7.2); Absatz „Zeiger auf eine
  fehlende Folge“ (bisher: „kommt die Folge später, gilt die Zuordnung beim nächsten Auflegen“; neu: Warten, dann K3); CUJ 18 (Ring `laedt`); Tonliste
  (`holen`; das Umschalten aus der Überraschung entfällt, Ohne Überraschung, 04.12.); Sync (Ziel-Phase, Tracks einzeln, `var/teilfolgen.json`, offenes Ziel).
- **`auswahl-je-box.md`:** 5.3 (Ziel-Phase vor Schritt 1, Modus „nur Ziel-Phase“), 5.5 (Abbruch für Ziel, B9 trifft die Ziel-Phase nicht, Sperre im
  Zustand `wartet` nur für den Hauptteil), 5.4 (Ziel gilt als fest).
- **`docs/designs/gehoert.md`:** `FolgeZuEnde(teil=True)` ist kein Folgenende (R2-2).
- **`data-model.md`:** neue Zustandsdatei `var/teilfolgen.json` (Format 5.3, Schreiben durch Z0 und Hauptteil, Lesen); `var/ziel.filter` in der Dateitabelle; Schreibbudget
  (Filter je Schritt, `teilfolgen.json` je Schritt nur bei Änderung, `dauern.json` unverändert einmal je Lauf).
- **`mqtt-v1.md`:** keine Änderung.

## 11. Tests (Auszug)

- **Kern** (`SitzungsHarnisch.takt`, ohne Wartezeit): alle Zeilen aus 7.2. Antwortfrist 5 s still; Ton und Ring erst bei `laeuft`; Frist 2 Minuten nur bei `nur_lesezeichen`, ab dem Wechsel der Art (nicht ab `laeuft`), erneutes Auflegen setzt sie nicht zurück; `ende` vor und nach `BibliothekGeladen`; Rückfall nur bei `nur_lesezeichen` (K3; die Fälle ohne spielbares Ziel testet `ohne-ueberraschung.md` Abschnitt 8); W1-S3 entfällt; W1-S4 auf Folgen- und Track-Ebene; Zurück im W1-S4-Warten; Sicherheitsnetz 10 min; `StummBeginnt` im Warten;
  `KonfigGeladen` im Warten; Restregel, Vor und Player-Fehler mit fehlender nächster Folge; Zeiger nie zurück auf Folge 1; Teilfolge spielt nicht über die Lücke.
- **`idle`:** Ziel bei laufendem Sync wird weitergegeben; Sperre je Ziel; Ablehnung gibt sofort `ZielHolen(ende)`; kein Herunterfahren bei
  `SyncAbgebrochen("ziel")` mit fälligem Leerlauf; Warten ist belegt; `ZielHolen` löscht `sync_offen`.
- **Player und „Gehört“:** `FolgeZuEnde.teil` bei gekürzter Liste; „Gehört“ schließt bei `teil` nicht.
- **Bibliothek:** `soll` aus `serie.json`; Teilfolge mit `teilfolgen.json`; leere Teilfolge zählt als fehlend; ohne Eintrag wie heute.
- **Sync** (echter rsync-Daemon wie `test_cuj09`, `--bwlimit`): Reihenfolge Z0, `serie.json`, Start-Folge ab Lesezeichen-Track, drei Folgen, Rest; „Datei da“
  kommt je Track; `teilfolgen.json` wird geschrieben und aufgeräumt; leere Liste → `nicht_auf_nas`; kein Platz → `kein_platz`; Abbruch im Holen und in der
  Planphase des Hauptteils; kein Abbruch im Löschen; B9 während der Ziel-Phase bricht nicht ab; anderes Ziel erst nach 3 s; Modus „nur Ziel-Phase“;
  Ziel ist im Aufräumen fest.
- **`app`:** genau ein `ZielHolen(ende)` je Ziel-Phase für jeden Grund, auch beim Ersetzen (altes Ziel bekommt `ersetzt`, neues kein falsches `ende`);
  `vorgemerkt` in Phasen ohne Abbruch; Antworten ohne Lauf; Takt-Lauf mit offenem Ziel meldet `laeuft`; Teilladen; Reihenfolge nach `BibliothekGeladen`; offenes Ziel überlebt `offline` und startet den nächsten Lauf mit Ziel-Phase.
- **CUJ:** Tobie auf fehlendes Hörspiel, langsames Holen: Ton, Ring „lädt“, Start mit 45 s Polster (Rev. 6; vorher nach dem ersten Track); Track-Ende vor dem nächsten Track: bis 5 s still weiter (Ring „spielt“), danach Ton und weiter mit Polster. Tests dazu: `start-polster.md` 9.
- **Am Pi (Abnahme):** über den Hotspot (Relais) messen, wie lange vom Auflegen bis zum ersten Ton des Hörspiels vergeht.

## 12. Risiken und offene Punkte

- **R1 Planphase über das Relais:** Ein Abbruch in Liste oder Trockenlauf kostet eine wiederholte Liste. Durch „nur Ziel-Phase“ (G7) seltener. Nicht gemessen.
- **R2 Verbindungsaufbau je Schritt:** bis zu sieben rsync-Aufrufe je Ziel (Liste, `serie.json`, Start-Folge, drei Folgen, Rest). Messen; notfalls die drei
  Folgen zusammenlegen.
- **R3 Teil-Serien:** `weicht_ab` bleibt unverändert; der Rest kommt über das offene Ziel (6.3) und den Takt.
- **R4 Ordner-Folgen ohne Eintrag:** erledigt (R2-4), der Hauptteil schreibt die Einträge ebenfalls. Bleibt nur für Ordner-Folgen, die vor W1 halb geholt wurden.
- **R5 entfällt (Ohne Überraschung, 04.12.):** Es gibt keine Überraschung im Rückfall und kein Umschalten mehr.
- **R6 Akku:** W1-S6 erlaubt Holen auf dem Hotspot bis zur Warnung; ein großes Ziel kann die Laufzeit unterwegs spürbar kürzen.
- **R7 Ruhezeiten:** Ton `holen` unter „leiser“ folgt der Grenze (Entscheidung J); unter „stumm“ kein Warten (E8).
- **R8 Prüfung alle 2 s:** einige `stat` je Schritt; vernachlässigbar.

## 13. Arbeitspakete (Vorschlag)

- **W1-0 Verträge** (nach Freigabe): `core-interface.md`, `box-software.md`, `auswahl-je-box.md`, `data-model.md` (Haiku je Datei, PL prüft).
- **W1-1 Sync** (Sonnet): Ziel-Phase, Schritte, Filter, „Datei da“, `teilfolgen.json`, Abbruchmarke, Modus, Schutz.
- **W1-2 Kern** (Sonnet): `idle`, Bibliothek (`soll`, Teilfolgen), `ZielHolen`, Sitzung, Zeiger, nächste Folge.
- **W1-3 app, Ton, Ring** (Sonnet): Antworten, offenes Ziel, Bibliothek nachziehen, Ton `holen`, Ring `laedt`.
- **W1-4 Abnahme** am Pi mit Tobias (Hotspot und daheim).

Reihenfolge: W1-0, dann W1-2 (Ereignisse und Bibliothek zuerst), dann W1-1 und W1-3.
