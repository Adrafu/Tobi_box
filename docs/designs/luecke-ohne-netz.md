# Lücke ohne Netz

Rev. 2 (09.12.) · Status: **angenommen (09.12., Tobias: „Gebe ich frei“), Vertragsänderungen aus Abschnitt 7 freigegeben** · Entstehung und Reviews: `docs/egm/luecke-ohne-netz/`

Grundlage: `concepts_brief.md` (Anlass P1A-B2 und P1A-B3, L1 bis L3), `fakten.md` (Bestand mit Datei:Zeile; Pfade unter `box/src/tobibox/`), `resolve.md` (alle Befunde und Festlegungen).
Ändert: `docs/designs/spielen-waehrend-sync.md` (W1, Rev. 6 → 7), `docs/designs/ohne-ueberraschung.md` (Hinweis zu S4), `docs/designs/ha-oberflaeche.md` 5.1.1.
Bezüge: `docs/designs/start-polster.md`, `docs/protocol/core-interface.md`, `docs/protocol/mqtt-v1.md`, `docs/data-model.md`.

Änderungen gegenüber Rev. 1: Wiedereintritt beim Auflegen (GB-1); Fehler im Übergang behoben (GB-2, GB-3); `ersetzt`/`abgebrochen` warten weiter (GB-4); Regel „vergeblich“ für Teile, die nie kommen (GB-5);
Knöpfe im stillen Warten (GB-7, T2); Restregel und „stumm“ (GB-9); Wiederholung alle 5 min (GB-10); Ansage einmal je Lücke (GB-11); 30 min wach (T1); Fassungswechsel (GB-13);
Status nur mit `grund` (GH-3); Satzliste geordnet (GH-5); Einspielen HA zuerst (GH-1).

## 1. Ziel und Grenzen

**Ziel:**

1. Fehlt mitten in einer Folge ein Track oder bei einem Serien-Tobie die nächste Folge, und die Box holt gerade nicht, dann **bleibt die Box an dieser Stelle stehen**. Das Lesezeichen
   zeigt auf den fehlenden Track bzw. den Anfang der fehlenden Folge. Es springt nicht an den Anfang und nicht über den Rest, solange der Teil noch kommen kann (L1, L2).
2. Solange der Tobie liegt, **spielt die Box von selbst weiter**, sobald der fehlende Teil da ist (L1).
3. HA sagt richtig, ob ein Tobie liegt und dass die Box auf den Rest wartet (L3).

**Nicht Ziel:** Streamen; Holen ohne Netz; Änderungen am Warten **mit** Holen (W1-S4, Start mit Polster); vollständige Folgen (Folgenende wie heute).

## 2. Entscheidungen

### Von Tobias (09.12.)

| Nr. | Entscheidung |
|---|---|
| L1 | Lücke ohne Holen: still warten, Lesezeichen bleibt, von selbst weiter, wenn der Teil da ist und der Tobie liegt |
| L2 | Gilt auch für eine fehlende nächste Folge bei einem Serien-Tobie; keine Folge wird übersprungen, nur weil sie noch fehlt |
| L3 | Die Box meldet, ob ein Tobie liegt; HA sagt es im Satz der Status-Karte |
| F1 | Ansage: „Hier geht es gleich weiter.“ |
| F2 | „Vor“ springt über einen fehlenden **Track** zum nächsten vorhandenen Track (wie heute) |
| F3 | Geht das stille Warten ins Holen über, kommt der Ton `holen` |
| T1 | Das stille Warten hält die Box **30 min** wach; danach gilt die normale Regel |
| T2 | „Vor“ am letzten Track, die nächste **Folge** fehlt: anhalten und warten |

### Festlegungen der Projektleitung (PL)

- **E1 Kein neuer Modus.** Das stille Warten ist eine Form des **Wartens am Ende** (`beendet`, `medien_ziel` gesetzt, Zeiger bleibt). Das Stillsein löscht den Zeiger
  (`_still_beginnen`, session.py:751) und startet am gespeicherten Zeiger statt am Teil aus dem Warten.
- **E2 Liste immer vor der ersten Lücke kürzen** (`_abspielen_ort`, session.py:489-506), nicht nur beim Holen. Jede Lücke endet so als `FolgeZuEnde(teil=True)`; der Player überspringt
  nichts mehr still. `teil` heißt künftig „Liste vor einer Lücke gekürzt“.
- **E3 Der Grund von `ZielHolen(ende)` zählt** (4.3). Nur „kommt nie“ und „vergeblich“ beenden das Warten wie heute.
- **E4 Ring und Status wie das Stillsein:** Ring `STILL`, Status `still` mit Grund `luecke` (nur `grund`, GH-3).
- **E5 Eine Ansage je Lücke** (Ton `luecke`, F1), nicht bei jedem Übergang (GB-11).
- **E6 Keine Frist in der Sitzung;** `idle` hält die Box 30 min wach (T1).
- **E7 Feld `figur_liegt`** (bool) im Status, sobald ein `ZustandMelden` vorliegt.
- **E8 Einspielen HA zuerst, dann Box** (GH-1): Eine neue HA mit alter Box ist harmlos, eine alte HA mit neuer Box zeigt im stillen Warten „Es liegt kein Tobie auf“.

## 3. Begriffe

| Begriff | Bedeutung |
|---|---|
| **Lücke** | in der Soll-Liste einer Folge fehlt ein Track (`fehlende_tracks`), oder bei einem Serien-Tobie fehlt die nächste Folge in `soll` |
| **Warten am Ende** | `beendet`, `medien_ziel` gesetzt, Zeiger auf dem fehlenden Teil (W1-S4) |
| **mit Holen** | `_holt` wahr (session.py:239) |
| **stilles Warten** | Warten am Ende ohne Holen: Flag `luecke_still`, Ring `STILL`, Status `still.grund = luecke` |
| **kommt nie** | `ZielHolen(ende)` mit `nicht_auf_nas`, `nicht_in_auswahl`, `weggelassen` |
| **vergeblich** | `ZielHolen(ende, None)` (Lauf fertig), und der Teil fehlt danach weiter (GB-5) |

## 4. Kern (Sitzung)

### 4.1 Eintritt aus dem Spielen

| Lage | heute | neu |
|---|---|---|
| mit Holen | Warten am Ende mit stiller Frist (Start mit Polster 4.1) | unverändert |
| ohne Holen, Track fehlt, Track dahinter da | springt über die Lücke (session.py:1407-1412) | Warten am Ende, Zeiger auf den ersten fehlenden Track |
| ohne Holen, Track fehlt, nichts mehr da | Folgenende (1427-1433) | Warten am Ende am fehlenden Track |
| Serien-Tobie, nächste Folge fehlt, ohne Holen | nächste vorhandene Folge | Warten am Ende an der fehlenden Folge (L2) |
| dasselbe unter „stumm“ | Folge: nächste vorhandene, gespeichert (GB-9) | `gehalten`, Zeiger auf der fehlenden Folge (wie heute beim Track) |
| Restregel: Start in fehlender Folge N+1 ohne Holen | Frist 120 s, dann nächste vorhandene (GB-9) | Warten wie hier, ohne Frist |
| „Vor“ im Spielen, nächster Track fehlt | nächster vorhandener Track | unverändert (F2) |
| „Vor“ am letzten Track, nächste Folge fehlt | nächste vorhandene Folge | Warten an der fehlenden Folge (T2) |

Ablauf ohne Holen (Aufruf `_warten_am_ende(..., ohne_holen=True)`; GB-20):

1. Zeiger auf den fehlenden Teil, speichern wie heute in `_warten_am_ende` (kein neuer Speichergrund, GB-15).
2. `medien_ziel` = Ziel des Tobies (bei Folgen-Tobie mit `folge`, GB-3). `SyncBedarf("ziel_fehlt", ziel)` mit Lesezeichen am fehlenden Teil.
3. Stille Frist 5 s wie heute (`leise_luecke`, Ring „spielt“). `ZielHolen(laeuft)` in dieser Zeit: normales Warten mit Holen.
4. Frist um ohne `laeuft`, oder `ZielHolen(ende)` mit einem Grund aus „später“ (4.3): **stilles Warten** (4.2). Ein Ablauf der Frist ohne `holen` gibt **keinen** Ton `holen` (GB-15).

### 4.2 Stilles Warten

- **Zustand:** `beendet`, `medien_ziel` bleibt, `holen` `None`, `wartet_medien` falsch, `luecke_still = True`, `luecke_still_seit` (mono), `luecke_angesagt`. Die 10-min-Netzfrist
  (`MEDIEN_NETZ_S`) gilt im stillen Warten nicht.
- **Beim Eintritt:** Ton `luecke` („Hier geht es gleich weiter.“), wenn `luecke_angesagt` falsch; dann wahr. Zurück auf falsch nur bei Abheben, neuem Track oder geschlossener Lücke.
- **Ring:** `STILL`. `ZustandMelden.still = "luecke"` (`still_info`, status.py erweitern; GB-17).
- **Hauptknopf kurz:** Ansage wiederholen (Abstand 10 s) und neu `SyncBedarf("ziel_fehlt")`. Eigener Zweig **vor** dem `medien_ziel`-Zweig (GB-7).
- **„Vor“:** fehlt ein Track und liegt dahinter in derselben Folge ein vorhandener: dorthin (F2). Fehlt nur noch die nächste Folge: nichts (T2).
- **„Zurück“:** die Folge von vorn (wie heute); das Lesezeichen wandert mit.
- **`ZielHolen(laeuft)`** für dieses Ziel: `luecke_still` aus, `letzte_datei` und `medien_seit` = jetzt (GB-2), normales Warten mit Holen, Ton `holen` mit `HOLEN_TON_ABSTAND_S` (F3).
- **`BibliothekGeladen`, Teil da:** weiter am Zeiger, wenn `selbststart_erlaubt`. Mit Polster (Start mit Polster 5.3), wenn geholt wird; ohne Holen spielt die Box, was da ist. **(Tobias 10.12., CR-3)** Solange der Sync noch läuft (`BibliothekGeladen.sync_laeuft`), gilt das Polster auch im stillen Warten: erst weiter, wenn ab der Lücken-Stelle `POLSTER_S` da sind oder der Rest der Folge vollständig ist. Nach dem Ende des Syncs liest `app` neu (auch ohne neue Dateien) und die Box spielt, was da ist; so bleibt sie nie für immer still.
  Zeiger vorher über die Fassung umrechnen (Box-Kopie, `_fassung_halten` um `beendet` mit `medien_ziel` erweitern; GB-13). Test mit beiden Reihenfolgen `BibliothekGeladen`/`laeuft` (GB-19).
- **`ZielHolen(ende)` „kommt nie“ oder „vergeblich“:** Warten beenden wie heute (`_warten_ende_am_ende`, 1011-1035): übrige vorhandene Tracks, sonst Folgenende.
- **Abheben, anderer Tobie, Lernmodus, Herunterfahren, „stumm“:** wie heute; `luecke_still` in `_TOBIE_AUS` und `_STILL_AUS` (GH-10). Der Zeiger ist gespeichert.

### 4.3 Gründe von `ZielHolen(ende)` im Warten am Ende

| Gruppe | Gründe | Wirkung |
|---|---|---|
| kommt nie | `nicht_auf_nas`, `nicht_in_auswahl`, `weggelassen` | Warten beenden wie heute |
| vergeblich | `None` (fertig), Teil fehlt weiter | Warten beenden wie heute |
| später | alle anderen: `netz_weg`, `offline`, `regel`, `zu_frueh`, `beschaeftigt`, `kein_platz`, `rsync_fehler`, `anmeldung`, `quelle_fehlt`, `akku_tiefstand`, `nicht_eingerichtet`, `ersetzt`, `abgebrochen`, `dienst_beendet`, unbekannte | stilles Warten |
| Sitzungsende | `abgehoben` | wie heute |

`None` mit Teil da ist der normale Weg (Teil da → weiter). Der Kern braucht nur den Grund.

### 4.4 Wiedereintritt (GB-1, GB-16)

Liegt beim Auflegen (auch nach Abheben, „stumm“ aus, Lernmodus aus, Dienst-Neustart mit Hauptknopf) der Zeiger auf einem fehlenden Teil, dann gilt **nicht** K3 (`nur_lesezeichen`,
2 min, dann nächste vorhandene; session.py:317-319, 803, 924-933), sondern das Warten am Ende aus 4.1 am Zeiger: Anfrage, stille Frist, dann stilles Warten. Das gilt auch für den
Start **auf** einem fehlenden Track (`_abspielen_ort` verschiebt heute auf den nächsten vorhandenen). K3 mit Skip bleibt nur, wenn das Ziel „kommt nie“ meldet.
Nach Dienst-Neustart (`kein_selbststart`) startet nichts von selbst, wie heute; erst Hauptknopf oder neues Auflegen.

### 4.5 Folgenende bleibt

Eine **vollständige** Folge endet wie heute. Ohne `serie.json` (leeres `soll`) und bei Einzeldatei-Folgen ohne `fehlende_tracks` ist keine Lücke erkennbar; dort bleibt alles wie heute.

## 5. App, Sync und Leerlauf

- **Netz zurück:** `setze_netz` setzt `letzter_start` zurück, wenn die **Ziel-Regel** erlaubt (sync.py:482-490), nicht nur die normale.
- **Wiederholung (GB-10):** Liegt der Tobie im stillen Warten und ist Netz da, startet der Takt das offene Ziel spätestens alle **5 min** neu (statt `intervall_s`). Ohne Netz nichts.
- **`beschaeftigt` von `app`** (app.py:1247): Ziel bleibt offen (`merke`), damit die Wiederholung greift.
- **Teilladen:** ohne Drosselung, solange `wartet_auf_ziel` oder `luecke_still`.
- **Nachtrag 10.12. (P4-B5c): Nachlesen im stillen Warten.** Der Hauptteil eines Syncs meldet keine Dateien (`bei_datei_da` kommt nur aus der Ziel-Phase); ein Stück, das erst dort eintrifft, sähe der Kern sonst erst mit `SyncFertig`. Darum liest `app` im stillen Warten (`luecke_still`) bei laufendem Sync und erlaubtem Selbststart (nicht stumm, nicht Lernmodus, nicht `kein_selbststart`) die Zielserie des liegenden Tobies alle `LUECKE_NACHLESEN_S` (10 s, gezählt ab dem **Ende** des letzten Durchgangs; nicht beim Herunterfahren; bei doppelter Serien-ID nur einmal je Lücke) neu: derselbe Weg wie das Teilladen (`_teil_lauf`, `BibliothekGeladen`), Kern-Zweig 1 aus 4.2 startet dann von selbst. Kein Lesen ohne Sync, ohne stilles Warten, nach Abheben (kein liegendes Ziel mehr) oder solange ein Teilladen läuft oder jünger als 10 s ist. Keine Vertragsänderung.
- **idle (T1):** `luecke_still` zählt als belegt, höchstens 30 min ab `luecke_still_seit`; danach normal (10 min ohne Wiedergabe, dann aus, nur ohne Strom). Der Zeiger ist gespeichert.
- **Gehört:** Das stille Warten erzeugt keine Hörzeit (GH-15).

## 6. Status und HA (L3)

- **Box:** `status.py` gibt `figur_liegt` (bool) aus, sobald ein `ZustandMelden` vorliegt. Leser unterbrochen: gilt als liegend (core-interface). Unbekannte und gesperrte Karte: wahr.
  `still` mit `grund = "luecke"`, ohne `serie_id`/`folge`.
- **HA, Satz der Status-Karte** (`statusSatz`, `ha-oberflaeche.md` 5.1.1; die Box-Detailseite erbt ihn). Erste zutreffende Zeile gilt:

| Nr. | Lage | Satz |
|---|---|---|
| 1 | nie gemeldet | wie heute |
| 2 | offline | wie heute (`figur_liegt` wird nicht ausgewertet) |
| 3 | `still`, Grund `luecke`, nicht `herunterfahren` | „{Box}: „{Serie}“ wartet auf den Rest. Der Tobie kann liegen bleiben.“ Ohne Serie: „{Box}: Ein Hörspiel wartet auf den Rest. Der Tobie kann liegen bleiben.“ Nebentext bei `netz` offline zusätzlich: „Die Box ist gerade nicht im WLAN.“ |
| 4 | `still`, andere Gründe | wie heute |
| 5 | `spielt`, `pausiert`, `herunterfahren` | wie heute (**Nachtrag 10.12.:** `pausiert` mit `folge_fertig` → „bereit“, Nr 5a in `ha-oberflaeche.md` 5.1.1, `docs/egm/folge-fertig/`) |
| 6 | `beendet` mit `figur_liegt` | „{Box}: Die Folge ist zu Ende. Der Tobie liegt noch auf.“ |
| 7 | `gehalten`, `unbekannt` mit `figur_liegt` | „{Box} ist bereit. Ein Tobie liegt auf.“ |
| 8 | `figur_liegt` fehlt (ältere Box), Zustand `beendet`, `gehalten`, `unbekannt` | „{Box} ist bereit.“ |
| 9 | sonst (`leer`, oder `figur_liegt` falsch) | wie heute „… Es liegt kein Tobie auf.“ |

  Akku-Warnung und Konfig-Hinweis wie heute für alle Lagen außer offline und herunterfahren.
- **Entitäten:** keine neue; Sensor `zustand` bleibt `beendet` (GH-11).
- **Ältere HA mit neuer Box:** zeigt im stillen Warten „Es liegt kein Tobie auf.“ Darum HA zuerst einspielen (E8).

## 7. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

- **`mqtt-v1.md`:** 3.3 neue Zeile `figur_liegt` (bool, optional); Zeile `still`: Grund `luecke` („Tobie liegt, Teil der Folge fehlt, Box wartet ohne Holen“), `serie_id`/`folge` weiter nur bei `fehlt`;
  Zeile `zustand`: `beendet` mit `still` = stilles Warten; Abschnitt 8: „Ein Empfänger behandelt einen unbekannten `still.grund` wie fehlendes `still`.“; Änderungsvermerk Abschnitt 12; Beispiel.
- **`core-interface.md`:** 4 `ZustandMelden.still` Literal um `luecke`; `TonSpielen` Literal um `luecke` mit Text F1; Punkt „Warten am Ende“ (16) um stilles Warten, Gründe-Gruppen 4.3,
  Wiedereintritt 4.4, „Vor“ T2; 12.1 Abbildung `figur_liegt`; `FolgeZuEnde.teil` neue Bedeutung (E2).
- **`data-model.md`:** nur, falls Ton-Namen dort aufgezählt sind.
- **Designs:** W1 Rev. 7 (7.2-Tabelle, R2-5, S4-Zeilen), Ohne Überraschung (Hinweis S4: Ring und Status geteilt), HA 5.1.1 (Satzliste aus 6), Start mit Polster (Hinweis 5.3).

## 8. Tests (Auszug)

- **Matrix** stilles Warten × {Hauptknopf, Vor (Track/Folge), Zurück, Abheben, Auflegen, anderer Tobie, stumm an/aus, Lernmodus an/aus, Herunterfahren, `BibliothekGeladen` (Teil da / nicht da / anderer Teil),
  `ZielHolen` laeuft, `ZielHolen` ende je Gruppe, Takt}.
- **Zeit:** 1 h stilles Warten, dann `laeuft`, dann Takt: Warten besteht (GB-2). idle: 29 min belegt, 31 min nicht (T1). Wiederholung alle 5 min mit Netz.
- **Folgen- und Serien-Tobie**, Serie ohne `serie.json`, Folge aus Stücken mit Fassungswechsel, Restregel, „stumm“ an fehlender Folge, Wiedereintritt nach Abheben 3 min ohne Netz (Zeiger unverändert).
- **vergeblich:** `ende(None)` und Teil fehlt → übrige Tracks bzw. Folgenende; Folge in `soll`, nicht auf dem NAS → `nicht_auf_nas` → nächste vorhandene.
- **Ansage** einmal je Lücke bei wackligem Netz (`laeuft`, `ende(netz_weg)`, `laeuft` …).
- **CUJ P1A-B2:** halbe Folge, Netz weg, Track-Ende, stilles Warten, Netz nach 15 min zurück, weiter am richtigen Track; dazu Abheben und Auflegen dazwischen.
- **Status und HA:** `figur_liegt` in allen Zuständen; `still.grund = luecke` ohne Serie; `texte.test.mjs` Satzliste 6 (Zeilen 1 bis 9, mit und ohne Serie, Akku-Warnung, offline);
  `geraete.test.mjs` Karte; ältere Box ohne Feld; HA mit unbekanntem Grund.
- **Neu zu fassen** (fakten 10): `test_session_medien.py` 531, 541, 613, 624, 650, 658 und der „Vor“-Test ohne Holen (Folgen-Fall); `test_session_polster.py` 281, 592-609, 726;
  `test_session_ohne_ueberraschung.py` 774 (bleibt wahr, Hinweis); `texte.test.mjs` 154-167; `geraete.test.mjs` 136.

## 9. Risiken und offene Punkte

- **R1** Box mit Strom wartet, bis der Tobie abgehoben wird; am Akku 30 min, dann aus (T1). Gewollt.
- **R2** `kein_platz`: Der Rest kommt erst nach Platz; die Box wartet still. HA-Satz verspricht nichts Bestimmtes.
- **R3** Veraltete `fehlende_tracks` werden über „vergeblich“ beim nächsten Lauf mit Netz aufgelöst; ohne Netz wartet die Box.
- **R4** Wiederholung alle 5 min mit Netz kostet etwas Akku (Hotspot); begrenzt durch T1.

## 10. Arbeitspakete (Vorschlag)

- **N0 Verträge** (nach Freigabe): 7.
- **N1 HA** (Sonnet): Sätze aus 6, Tests. **Zuerst einspielen** (E8).
- **N2 Kern, App, Sync, idle** (Sonnet): 4 und 5, Ton `luecke` (Sprachdatei wie die vorhandenen Ansagen), Status `figur_liegt`/`luecke`, Tests 8.
- **N3 Abnahme an Box 1** über den Hotspot: P1-A Schritt 7 wiederholen, Serien-Tobie an fehlender Folge, Abheben und Auflegen im stillen Warten, HA-Satz.
