# Lücke ohne Netz: Entwurf

Rev. 1 (09.12.) · Status: **Entwurf, bereit für die Goldfisch-Reviews** · EGM-Schritt 2

Grundlage: `concepts_brief.md` (Anlass P1A-B2 und P1A-B3, Entscheidungen L1 bis L3), `fakten.md` (Bestand mit Datei:Zeile; Pfade unter `box/src/tobibox/`).
Ändert: `docs/designs/spielen-waehrend-sync.md` (W1, Rev. 6 → 7), `docs/designs/ohne-ueberraschung.md` (S4), `docs/designs/ha-oberflaeche.md` 5.1.1.
Bezüge: `docs/designs/start-polster.md`, `docs/protocol/core-interface.md`, `docs/protocol/mqtt-v1.md`.

## 1. Ziel und Grenzen

**Ziel:**

1. Fehlt mitten in einer Folge ein Track oder bei einem Serien-Tobie die nächste Folge, und die Box holt gerade nicht, dann **bleibt die Box an dieser Stelle stehen**. Das Lesezeichen
   zeigt auf den fehlenden Track (bzw. den Anfang der fehlenden Folge). Es springt nie an den Anfang und nie über den Rest hinweg (L1, L2).
2. Solange der Tobie liegt, **spielt die Box von selbst weiter**, sobald der fehlende Teil da ist (Netz zurück, Sync holt ihn) (L1).
3. HA sagt richtig, ob ein Tobie liegt (L3).

**Nicht Ziel:** Streamen; Holen ohne Netz; Änderungen am Warten **mit** Holen (W1-S4 und Start mit Polster bleiben); vollständige Folgen (Folgenende wie heute).

## 2. Entscheidungen

### Von Tobias (09.12.)

| Nr. | Entscheidung |
|---|---|
| L1 | Lücke ohne Holen: still warten wie beim fehlenden Tobie in „Ohne Überraschung“, Lesezeichen bleibt, von selbst weiter, wenn der Track da ist und der Tobie liegt |
| L2 | Gilt auch für eine fehlende nächste Folge bei einem Serien-Tobie; die Box überspringt nie eine Folge, nur weil sie noch fehlt |
| L3 | Die Box meldet in ihrem Status, ob ein Tobie liegt; HA sagt es im Satz der Status-Karte |

### Vorschläge der Projektleitung (PL, zur Prüfung)

- **E1 Kein neuer Modus.** Das stille Warten ist eine Form des vorhandenen **Wartens am Ende** (`beendet` mit `medien_ziel`, Zeiger bleibt; fakten 2), nicht des Stillseins.
  Grund: Das Stillsein löscht beim Eintritt den Zeiger der Sitzung (`_still_beginnen`, session.py:751) und startet am gespeicherten Zeiger des Tobies statt am Track aus dem Warten
  (fakten 3). Das Warten am Ende hat die richtigen Ausgänge schon (`BibliothekGeladen` mit Polster, `ZielHolen(laeuft)`, Abheben, „stumm“; fakten 2, 4).
  Neu ist nur, dass es **auch ohne Holen** bestehen bleibt.
- **E2 Liste immer vor der ersten Lücke kürzen.** `_abspielen_ort` (session.py:489-506) kürzt die Track-Liste heute nur, wenn geholt wird. Künftig immer, sobald in der Liste ein
  Track fehlt (`pointer.track_fehlt`). Dann endet jede Lücke als `FolgeZuEnde(teil=True)`, auch ohne Holen; der Player überspringt nichts mehr still (P1A-B2 war `teil=False`, fakten 1).
- **E3 Der Grund von `ZielHolen(ende)` zählt.** Heute behandelt die Sitzung jeden Grund gleich (session.py:1803). Künftig zwei Gruppen (Tabelle in 4.3):
  **„kommt nie“** (Ziel gilt nicht mehr: `nicht_auf_nas`, `nicht_in_auswahl`, `weggelassen`) beendet das Warten wie heute; **alle anderen** Gründe (auch fertig ohne den Track)
  lassen es stehen und machen es still.
- **E4 Ring und Status wie das Stillsein.** Im stillen Warten zeigt der Ring `STILL` (blau pulsierend) und der Status das Feld `still` mit dem neuen Grund `luecke`.
  So sieht HA es ohne neue Logik als „liegt still“ (fakten 8, 9).
- **E5 Eine Ansage, dann still.** Beim Übergang ins stille Warten einmal ein neuer Ton `luecke` (Text siehe Frage F1). Hauptknopf kurz wiederholt ihn (Abstand 10 s, wie Stillsein).
- **E6 Keine Frist, idle wie Stillsein.** Das stille Warten endet nur durch Abheben, anderen Tobie, „stumm“, Lernmodus, Herunterfahren oder „kommt nie“. Es zählt für `idle`
  **nicht** als belegt (wie Stillsein, idle.py:177-179); ohne Strom geht die Box nach 10 min aus. Das Lesezeichen bleibt; nach dem Einschalten startet der Tobie nicht von selbst
  (`kein_selbststart`, wie heute).
- **E7 Feld `figur_liegt`** (bool, optional) im Status. Der Kern hat es schon (`ZustandMelden.figur_liegt`, events.py:576); nur `status.py` gibt es nicht aus (fakten 8).

## 3. Begriffe

| Begriff | Bedeutung |
|---|---|
| **Lücke** | in der Soll-Liste einer Folge fehlt ein Track (`fehlende_tracks`), oder bei einem Serien-Tobie fehlt die nächste Folge in `soll` |
| **Warten am Ende** | wie heute (W1-S4): `beendet`, `medien_ziel` gesetzt, Zeiger auf dem fehlenden Teil |
| **mit Holen** | `_holt` ist wahr (session.py:239): ein `ZielHolen(laeuft)` für diesen Tobie ohne `ende` |
| **stilles Warten** (neu) | Warten am Ende **ohne Holen**: Ring `STILL`, Status `still` mit Grund `luecke`, keine Frist |
| **kommt nie** | `ZielHolen(ende)` mit `nicht_auf_nas`, `nicht_in_auswahl` oder `weggelassen` (Ziel gilt nicht mehr, zielvermittlung.py:35, 400-402) |

## 4. Kern (Sitzung)

### 4.1 Eintritt

An einer Lücke (Track oder Folge, auch über „Vor“, siehe F2) gilt:

| Lage | heute | neu |
|---|---|---|
| mit Holen | Warten am Ende mit stiller Frist (Start mit Polster 4.1) | unverändert |
| ohne Holen, Track hinter der Lücke da | springt über die Lücke (session.py:1407-1412) | Warten am Ende, Zeiger auf den ersten fehlenden Track |
| ohne Holen, nichts mehr da | Folgenende: Zeiger Track 0 bzw. nächste vorhandene Folge (1427-1433) | Warten am Ende, Zeiger auf den fehlenden Teil |
| Serien-Tobie, nächste Folge fehlt, ohne Holen | nächste **vorhandene** Folge (`pointer.naechste(..., False)`) | Warten am Ende an der fehlenden Folge (L2) |

Ablauf ohne Holen:

1. Zeiger auf den fehlenden Teil setzen und **sofort speichern** (`_speichern("luecke")`), damit Abheben, Ausschalten und Absturz ihn nicht verlieren.
2. `SyncBedarf("ziel_fehlt", ziel)` stellen (wie beim Auflegen, `_polster_fehlt`). Das Warten am Ende schickt heute keinen (fakten 6); ohne Anfrage gäbe es kein neues Holen.
3. Stille Frist 5 s wie heute (`leise_luecke`, Ring „spielt“). Kommt in dieser Zeit `ZielHolen(laeuft)`, wird es ein normales Warten mit Holen (Ring `laedt`, Ton `holen`).
4. Kommt `ZielHolen(ende)` mit einem Grund außer „kommt nie“ (sofort bei `offline`, `regel`, `zu_frueh`, `beschaeftigt` von `idle`) oder ist die Frist um ohne `laeuft`:
   **stilles Warten** (4.2).

### 4.2 Stilles Warten

- **Zustand:** `beendet`, `medien_ziel` bleibt, `holen` `None`, `wartet_medien` falsch, neu `still_luecke = True` (Name im Bau frei). Kein `medien_wartet_bis`, die 10-min-Netzfrist
  (`MEDIEN_NETZ_S`, session.py:2021) gilt im stillen Warten **nicht** (E6).
- **Beim Eintritt:** Ton `luecke` einmal (nicht unter „stumm“; unter „stumm“ gibt es kein stilles Warten, die Sitzung ist `gehalten` wie heute, session.py:1399-1403).
- **Ring:** `STILL`. `ZustandMelden.still` bekommt `{"grund": "luecke", "serie_id", "folge"}` (led.py:604 prüft `still` und `figur_liegt`).
- **Hauptknopf kurz:** Ansage wiederholen (Abstand 10 s) und erneut `SyncBedarf("ziel_fehlt")` (Sperre `ZIEL_FEHLT_SPERRE_S` 60 s in `idle` bleibt).
- **„Vor“/„Zurück“:** wie heute im Warten am Ende (Zurück: die Folge von vorn, `_zurueck_nach_ende` 1598). „Vor“ siehe F2.
- **`ZielHolen(laeuft)`** für dieses Ziel (Netz zurück, Takt mit offenem Ziel, fakten 4): `still_luecke` aus, normales Warten mit Holen (Ring `laedt`, Ton `holen` mit Abstand).
- **`BibliothekGeladen`, Teil da:** weiter wie nach einer lauten Lücke, also **mit Polster** (Start mit Polster 5.3), nur wenn `selbststart_erlaubt` (session.py:224).
  Ist das Polster noch nicht erfüllt und wird nicht geholt: trotzdem spielen, was da ist (wie die Ausgänge des Wartens, start-polster 5.2, GB-1).
- **`ZielHolen(ende)` „kommt nie“:** Warten beenden wie heute (`_warten_ende_am_ende`, 1011-1035): zuerst die übrigen vorhandenen Tracks, sonst Folgenende. Hier ist das Überspringen richtig.
- **Abheben, anderer Tobie, Lernmodus, Herunterfahren:** wie heute; der Zeiger ist schon gespeichert.

### 4.3 Gründe von `ZielHolen(ende)`

| Gruppe | Gründe (fakten 1) | im Warten am Ende |
|---|---|---|
| kommt nie | `nicht_auf_nas`, `nicht_in_auswahl`, `weggelassen` | beenden wie heute |
| fertig | `None`, Teil trotzdem nicht da | stilles Warten (der Hauptteil holt den Rest später; Ziel-Phase holt mit „Rest“, fakten 4) |
| ruht | `kein_platz` | stilles Warten |
| später | `netz_weg`, `offline`, `regel`, `zu_frueh`, `beschaeftigt`, `rsync_fehler`, `anmeldung`, `quelle_fehlt`, `akku_tiefstand`, `nicht_eingerichtet` | stilles Warten |
| Ende der Sitzung | `abgehoben`, `ersetzt`, `dienst_beendet`, `abgebrochen` | wie heute (die Sitzung ist ohnehin weg oder wird neu gesetzt) |

Der Kern bekommt nur den Grund; er braucht keine Auswahl und kein NAS-Wissen.

### 4.4 Folgenende bleibt

Eine **vollständige** Folge endet wie heute (Folgen-Tobie Track 0, Serien-Tobie nächste Folge). Nur die Lücke ändert sich. Ohne `serie.json` (leeres `soll`) gibt es keine
erkennbare fehlende Folge; dann bleibt L2 wirkungslos (wie heute).

## 5. App und Sync

- **Netz zurück:** Der Takt startet den Sync mit dem offenen Ziel (fakten 4). Das genügt, wenn das Ziel offen ist. Neu: `setze_netz` setzt `letzter_start` auch dann zurück, wenn
  nur die **Ziel-Regel** erlaubt (sync.py:482-490); sonst kann im Hotspot ohne Lader ein Neustart bis `intervall_s` warten (fakten 4, Risiko; im Bau mit Test belegen).
- **Ziel aus dem stillen Warten:** `SyncBedarf("ziel_fehlt")` aus 4.1 trägt das Lesezeichen am fehlenden Teil (`Ziel.lesezeichen_*`), damit die Ziel-Phase diesen Teil zuerst holt.
- **Teilladen:** wie Start mit Polster 4.3 (ohne Drosselung, solange `wartet_auf_ziel`). Das stille Warten zählt dazu (Name im Bau).

## 6. Status und HA (L3)

- **Box:** `status.py` gibt `figur_liegt` (bool) aus, immer wenn bekannt. Dazu der neue `still`-Grund `luecke`.
- **HA, Satz der Status-Karte** (`texte.js` `statusSatz`, `ha-oberflaeche.md` 5.1.1):

| Lage | Satz |
|---|---|
| `still`, Grund `luecke` | „{Box}: „{Serie}“ ist noch nicht ganz auf der Box. Es geht weiter, sobald der Rest da ist.“ |
| `beendet` mit `figur_liegt` | „{Box} ist mit „{Serie}“ fertig. Der Tobie liegt noch.“ (ohne Serie: „{Box} ist bereit. Ein Tobie liegt auf.“) |
| `gehalten`, `unbekannt` mit `figur_liegt` | „{Box} ist bereit. Ein Tobie liegt auf.“ |
| `leer`, oder `figur_liegt` falsch | wie heute „… Es liegt kein Tobie auf.“ |
| `figur_liegt` fehlt (ältere Box) | „{Box} ist bereit.“ (ohne Aussage über den Tobie) |

  Achtung: Bei `beendet` meldet die Box heute in `serie`/`folge` schon die **nächste** Folge (session.py:1433). Der Satz nennt darum nur die Serie.
- **Ältere HA:** ignoriert `figur_liegt` und den Grund `luecke` (`STILL_SAETZE` kennt ihn nicht, texte.js) und zeigt den alten Satz. Kein Bruch.

## 7. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

- `mqtt-v1.md` 3.3: Feld `figur_liegt` (bool, optional); `still.grund` um `luecke` erweitert; Abschnitt 8 (optionale Felder, `v` bleibt).
- `core-interface.md` 4 und 12.1: `still` mit Grund `luecke`; Abbildung `figur_liegt` in den Status; neuer Ton `luecke`; Grund-Gruppen von `ZielHolen(ende)` (4.3).
- `data-model.md`: Grund `luecke` beim Zeiger-Speichern, falls dort aufgezählt.

## 8. Fragen an Tobias

- **F1 Ansage:** Text des neuen Tons `luecke`. Vorschlag: „Der Rest kommt noch. Lass mich liegen, dann geht es gleich weiter.“ Oder kürzer: „Hier geht es gleich weiter.“
- **F2 „Vor“ ohne Holen:** Heute springt „Vor“ über fehlende Tracks zum nächsten vorhandenen. Vorschlag: so lassen (ein Kind, das „Vor“ drückt, will weiter, nicht warten).
  Alternative: auch „Vor“ hält am fehlenden Track (streng nach L1).
- **F3 Ton nach Netz-Rückkehr:** Wenn das stille Warten ins Holen übergeht, kommt der Ton `holen`. Vorschlag: ja (das Kind hört, dass es weitergeht). Alternative: still bis zum Weiterspielen.

## 9. Tests (Auszug)

- Kern: Lücke ohne Holen → Warten am Ende, Zeiger am fehlenden Track gespeichert; `ZielHolen(ende, offline)` → stilles Warten (Ton `luecke`, `still.grund` `luecke`);
  `ZielHolen(laeuft)` → Warten mit Holen; `BibliothekGeladen` → weiter mit Polster; „kommt nie“ → wie heute; Serien-Tobie mit fehlender Folge (L2); keine 10-min-Frist im
  stillen Warten; „stumm“ unverändert; Abheben und wieder Auflegen startet am gespeicherten Zeiger; idle nicht belegt.
- Liste immer gekürzt (E2); P1A-B2 als Szenario (CUJ): halbe Folge, Netz weg, Track-Ende, Netz zurück, weiter am richtigen Track.
- Status: `figur_liegt` in allen Zuständen; HA: Sätze aus 6, ältere Box ohne Feld.
- Neu zu fassen (fakten 10): `test_session_medien.py` 531, 541, 613, 624, 650, 658; `test_session_polster.py` 281, 592-609, 726; `test_session_ohne_ueberraschung.py` 774
  (S4 „nie Stillsein“ bleibt wahr: das stille Warten ist kein Stillsein, aber Ring und Status teilen sich `still`); `texte.test.mjs` 154-167; `geraete.test.mjs` 136.

## 10. Risiken und offene Punkte

- **R1 Ewiges Warten am Akku:** Ohne Strom schaltet `idle` nach 10 min aus; mit Strom wartet die Box, bis der Tobie abgehoben wird. Gewollt (E6).
- **R2 `ohne-ueberraschung.md` S4** („Warten am Ende nie im Stillsein“) gilt weiter für den Modus; geteilt werden nur Ring und Statusfeld. Der Satz in S4 bekommt einen Hinweis.
- **R3 Gründe-Liste:** Neue Gründe von `ZielHolen(ende)` landen ohne Eintrag in „später“ (stilles Warten). Das ist die sichere Seite.

## 11. Arbeitspakete (Vorschlag)

- **N0 Verträge** (nach Freigabe): mqtt-v1, core-interface, data-model; W1 Rev. 7, Ohne Überraschung S4-Hinweis, HA 5.1.1.
- **N1 Kern und App** (Sonnet): 4 und 5, Ton `luecke` (Sprachdatei wie die vorhandenen Ansagen), Status `figur_liegt`.
- **N2 HA** (Sonnet): Sätze aus 6.
- **N3 Abnahme an Box 1** über den Hotspot: Schritt 7 von P1-A wiederholen, dazu Serien-Tobie mit fehlender Folge und HA-Satz.
