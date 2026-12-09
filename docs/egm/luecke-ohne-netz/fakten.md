# Lücke ohne Netz: Fakten aus Code und Design

Stand 09.12. · Zuarbeit zum Brief (`concepts_brief.md`), kein Entwurf. Belege: Datei:Zeile. Alle Pfade unter `box/src/tobibox/`, wenn nichts anderes steht.

## 1. `_folge_zu_ende` (session.py:1374-1437)

Vorab: `holt = serie vorhanden, kein Ausblenden, nicht stumm, _holt(z, serie.id)` (1394). `_holt` (239-249) ist wahr nur, wenn `z.holen` (Ziel + Zeit des ersten `laeuft`) dieselbe Serie meint und bei einem Folgen-Ziel genau diese Folge.

**Wann `holen` gesetzt oder gelöscht wird** (`_ziel_holen`, 1771-1805): `laeuft` setzt `holen` (1781). Nur `ende` löscht es (1799), und zwar für **jeden** Grund gleich. `_holen_loeschen` (911) und das 10-min-Netz (2031) löschen es auch. Die Sitzung wertet den Grund bei `beendet` nicht aus (1803-1804: `_ende_am_ende(z, "ende")`); er geht nur ins Protokoll (`_ende_nach_warten`, nur Warten am Anfang).

**Gründe, mit denen `ZielHolen(ende)` entsteht** (alle führen zu `holen = None`):
- `None` = fertig (sync.py:1375 über `bei_ziel_ende`, zielvermittlung.py:394-411).
- Weiche Enden der Ziel-Phase: `nicht_auf_nas` (sync.py:1417, 1482), `kein_platz` (sync.py:1619, 879), `nicht_in_auswahl` (sync.py:1365, 1389).
- Aus `gueltig()` (zielvermittlung.py:111-122): `keine_auswahl` (wird zu `nicht_in_auswahl` umgeschrieben, 194), `nicht_in_auswahl`, `weggelassen`.
- Harte Abbrüche des Laufs (`_grund_aus_code`, sync.py:1867-1876; `_lauf_ende_pflege` 698): `netz_weg`, `anmeldung`, `quelle_fehlt`, `rsync_fehler`, `akku_tiefstand`, `dienst_beendet`, `abgebrochen`.
- Ablehnung durch `idle` (idle.py:286-293): `beschaeftigt`, `regel`, `offline`, `zu_frueh`. Durch `app`: `nicht_eingerichtet` (app.py:1279), `beschaeftigt` (app.py:1247).
- Vermittlung: `ersetzt` (anderes Ziel), `abgehoben` (zielvermittlung.py:300).

**Nur diese Gründe machen das Ziel „nicht mehr gültig“ (offenes Ziel fällt weg, zielvermittlung.py:35, 400-402):** `nicht_in_auswahl`, `weggelassen`, `nicht_auf_nas` und fertig (`None`). `kein_platz` setzt `ruht` (403-405), das Ziel bleibt offen. Alle anderen Gründe (auch `netz_weg`) lassen `offen` stehen (`lauf_ende`, 442-448).

**Ablauf mit `teil=True`** (`FolgeZuEnde.teil` setzt der Player, wenn das letzte `Abspielen` gekürzt war; player.py:112, 213, 781). Gekürzt wird nur, wenn `_holt` beim Start wahr war (session.py:489-506).
1. Es gibt einen weiteren Track in der Soll-Liste (`naechst < len(tracks)`, 1398). Unter Ausblenden: `gehalten`, Zeiger auf nächsten Track (1399-1403).
2. `j` = erster vorhandener Track ab `naechst` (1405). Ist `j == naechst` (nächster da) **oder** `not holt` mit einem vorhandenen Track hinter der Lücke: weiterspielen, kein Ton, keine Pause (1407-1412). **Heute überspringt die Box also bei `holt` falsch die Lücke mitten in der Folge.**
3. `holt` und Lücke (`j != naechst`): `_warten_am_ende(..., leise=True, frist=False, pausieren=True)` (1413-1418). Zustand `beendet`, Zeiger auf den fehlenden Track, Position 0.
4. Sonst (kein Track mehr da, `holt` falsch) fällt es auf das normale Folgenende durch (1419, 1427-1437).

**Normales Folgenende** (1420-1437): Bei Serien-Tobie und `holt`: ist die nächste Folge in `soll` nicht da (`pointer.naechste(..., geholt=True).fehlt`, pointer.py:254-266) → `_warten_am_ende(leise=True)` (1420-1426). Sonst (`holt` falsch, auch bei Folgen-Tobie): `beendet`, `ende=(Serie, Folge)`, Folgen-Tobie Track 0 / Position 0, Serien-Tobie `pointer.naechste(..., False)` = nächste **vorhandene** Folge (1427-1433), Zeiger speichern (`folgenende`), `Pausieren("folgenende")`.

**P1A-B2 war der Fall ohne `teil`:** Ohne Holen beim Start ist die Liste nicht gekürzt (`_abspielen_ort` 498-506: ganze Soll-Liste, der Player überspringt fehlende Tracks). Am letzten vorhandenen Track kommt `FolgeZuEnde` mit `teil=False` und `holt=False`: Pfad „Normales Folgenende“. Lücken **vor** einem vorhandenen Track werden ohne Holen still übersprungen (Vor: `pointer.weiter` ohne `geholt`, pointer.py:286-310; Tests siehe 10).

## 2. Warten am Ende

- **Eintritt** `_warten_am_ende` (642-668): Zeiger auf Track/Folge, `modus="beendet"`, `medien_ziel = holen[0]` oder `Ziel(serie)`, `medien_wartet_bis = None` (`frist=False`) oder +120 s (`frist=True`, nur Restregel), `letzte_datei = jetzt`, `stille_bis = +5 s` und `leise_luecke=True`, wenn `leise`. Ton `holen` nur ohne `leise`. Emittiert **kein** `SyncBedarf`: es setzt voraus, dass schon geholt wird.
- **Stille Frist** (`STILLE_S` 5 s, 95): kein Ton, Ring „spielt“, `wartet_medien` falsch, für `idle` belegt. Ende: Takt (2017-2018), „Vor“ (1555), dann `_leise_beenden` (2002-2009): laute Lücke, Ring `laedt`, Ton `holen` (Abstand 10 s).
- **Ausgänge** (`_medien_takt` 2012-2023, `_ziel_holen` 1803, Bibliothek 1727-1736):
  - `BibliothekGeladen`, Track da: stille Frist spielt ohne Polster, laute Lücke erst mit `POLSTER_S` 45 s (`_warten_am_ende_bereit` 954-964); Zeiger bleibt, `_start(auto=True)`.
  - `ZielHolen(ende, <jeder Grund>)` → `_ende_am_ende` (1001-1008): Track da → spielt ohne Polster, Zeiger bleibt in der Folge. Sonst `_warten_ende_am_ende` (1011-1035): zuerst die übrigen vorhandenen Tracks hinter der Lücke (1019-1027), sonst **Folgenende**: Folgen-Tobie Track 0, Serien-Tobie `naechste(..., False)`, Zeiger speichern, Zustand `beendet`.
  - 10 min ohne neue Datei (`MEDIEN_NETZ_S` 600 s, gerechnet ab `letzte_datei`; neue Datei setzt zurück, 1725-1726): `_ende_am_ende("netz")`, gleiche Folge wie oben (2021-2022). `leise_luecke` hat keine eigene Frist außer den 5 s.
  - `medien_wartet_bis` (120 s) nur nach Restregel (`_start` 605-611).
  - Abheben (1282-1298, `_MEDIEN_AUS`), „stumm“ (`_stumm_beginnt` 1940-1948: Warten endet, `gehalten`, `ende` bleibt), Lernmodus, Herunterfahren, Dienst-Ende (`_warten_beenden` 1906-1921: bei `beendet` nur `_ohne_warten`, Zeiger bleibt), anderer Tobie (`_auflegen` 704).
  - Hauptknopf: nur Ton `holen` alle 10 s, nicht in der stillen Frist (1524-1528). „Zurück“ spielt die eben beendete Folge von vorn (`_zurueck_nach_ende` 1598).
- **Zeiger danach:** Track da → bleibt am fehlenden Track (`spielt`). Ende ohne Track → Track 0 bzw. nächste vorhandene Folge (Lesezeichen geht verloren, `_speichern("folgenende")` 1033).
- `ZielHolen(laeuft)` im Warten am Ende: `holen` gesetzt, `medien_ziel` wird auf das Vermittlungs-Ziel gezogen, wenn gleiche Serie (1782-1783), dann `_holen_laeuft_warten` (871-886, Ton `holen`). `ZielHolen(ende)` für **anderes** Ziel ändert nichts (1801).

## 3. Stillsein (docs/designs/ohne-ueberraschung.md, session.py)

- **Zustand:** kein eigener Modus. `still_grund` ∈ `ohne_zuordnung` | `gesperrt` | `fehlt`, `still_ziel`, `still_angesagt`, `still_ton_zuletzt` (177-181). `modus` = `pausiert` (unter „stumm“ `gehalten`). Eintritt `_still_beginnen` (745-769): löscht `ziel`, `serie_id`, `datei`, Index, Track, Position **ohne zu speichern** (751) → **das Lesezeichen im Zustand geht verloren**, der Zeiger liegt im Zeigerspeicher des Tobies.
- **Ansage:** Ton `fehlt` beim Eintritt, einmal je Auflegen (`still_angesagt`, P9; 950); Hauptknopf kurz wiederholt sie höchstens alle 10 s (`STILL_ANSAGE_ABSTAND_S`, 1081-1084) und fragt bei `fehlt` das Ziel neu an (1085-1086). Ton-Text laut Design 5.3: „Dieses Hörspiel ist noch nicht auf der Box.“ (nach Serie/Folge, nicht nach Track).
- **Ring:** `led.py:605` `STILL` (blau, atmend 12-25 %), Bedingung `z.still is not None and z.figur_liegt`; hinter „stumm“, vor Pause, auch im Leerlauf (led.py:79-82, 302-307).
- **Start von selbst:** `BibliothekGeladen` → `_still_bibliothek` (1665-1683): Ziel spielbar und `selbststart_erlaubt` → `_start_nach_warten(polster=False)` mit Ton `holen`; sonst `_still_verlassen` (still bereit, Hauptknopf spielt). `ZielHolen(laeuft)` für `still_ziel` → `_still_zu_warten` (1060-1071, nur mit `selbststart_erlaubt`). `selbststart_erlaubt` (224-227): nicht „stumm“, nicht Lernmodus, nicht `kein_selbststart` (Dienst-Neustart / Start durch Strom).
- **Dauer:** keine Frist. Beendet durch: Abheben/anderer Tobie (`_STILL_AUS`, `_TOBIE_AUS`), neue Konfig (`_still_konfig` 1090-1117), `ZielHolen(laeuft)`, `BibliothekGeladen`, „stumm“ endet / Lernmodus aus (`_still_pruefen` 1924-1937). `ZielHolen(ende)` löscht nur `holen` (S7, 1802). „Vor“/„Zurück“ bewirken nichts (1549-1550).
- **idle:** Stillsein zählt **nicht** als belegt (idle.py:177-179: nur `spielt`, `unbekannt`, `wartet_medien`, `leise_luecke`). Ohne Strom schaltet die Box nach 10 min aus (siehe 6).
- **Wiederverwendbar für „stilles Warten mitten in der Folge“:**
  - Ring `still`, Statusfeld `still`, Ton-Mechanik (`TonSpielen`, `still_angesagt`), `selbststart_erlaubt`, der Hauptknopf-Pfad (`_still_hauptknopf`), `SyncBedarf("ziel_fehlt", ziel)` mit Anfrage nach Auflegen.
  - **Nicht wiederverwendbar ohne Änderung:** `_still_beginnen` löscht den Zeiger (751-759). `_start_nach_warten` startet am Zeiger des Tobies über `_ziel_fehlt_art`/`_ort`, nicht am Track aus dem Warten (897-908). Design 5.1/S4: „Warten am Ende endet nie im Stillsein“ (Test `test_s4_warten_am_ende_nie_stillsein`, test_session_ohne_ueberraschung.py:774).
  - Eher nah: das Warten am Ende selbst (`beendet` + `medien_ziel`, Zeiger bleibt) – es fehlen nur Ansage, Ring `still` (statt `laedt`/Pause), „kein Holen“ (`wartet_medien` falsch) und Fristverhalten.

## 4. Rückkehr des Netzes, Sync mit Ziel

- Kette im Journal: `netz_klasse hotspot` → `Sync.setze_netz` (sync.py:478-490): wechselt die Regel von „nicht erlaubt“ zu „erlaubt“, wird `letzter_start = None` (489). Der nächste `Takt` (`TAKT_S` 0,1 s, app.py:91) in `_ereignisschleife` (app.py:1084-1095) fragt `ziele.ziel_fuer_lauf()` und ruft `sync.takt(ziel=...)` (sync.py:596-604) → `sync gestartet grund takt ziel true` (sync.py:710).
- **Woher das Ziel:** `ZielVermittlung.offen` (zielvermittlung.py:66, 124-134). Es bleibt aus einer angenommenen Anfrage (`_anfrage` 215-216, nach Abheben auch) oder aus `merke()` bei Ablehnung durch `idle` mit `offline`/`regel`/`zu_frueh` (136-148, fällt bei Abheben/anderem Tobie weg, 150-156). Es fällt weg bei `nicht_in_auswahl`, `weggelassen`, `nicht_auf_nas`, fertig (400-402) und wenn `gueltig()` es nicht mehr findet (130-132); `kein_platz` setzt `ruht` (403-405). **`netz_weg`, `regel`, `offline`: bleibt offen.**
- Die Ziel-Phase holt nach der ersten Datei(en) auch den „Rest“ der Folge/Serie (`_ziel_ablauf`, sync.py:1488-1520, Schritt `rest` mit `immer=True`): eine halb geholte Folge wird also vervollständigt. Das Ziel trägt das Lesezeichen aus der letzten Anfrage (`Ziel.lesezeichen_*`, events.py:82-96), nicht den aktuellen Track.
- **Bekommt die Sitzung es mit?** `bei_phase("ziel")` → `ZielHolen(laeuft)` (zielvermittlung.py:378-387); nach der Ziel-Phase `ZielHolen(ende)` (394-414); neue Dateien → `BibliothekGeladen` (app.py:693-696, Teilladen ohne Drosselung während Warten, core-interface 9 Pkt 5a). Heute ist die Sitzung nach P1A-B2 `beendet` **ohne** `medien_ziel`: `laeuft` setzt nur `holen` (1781), `BibliothekGeladen` tut nichts (1723, 1755). Wäre sie im Warten am Ende (`medien_ziel` gesetzt), würden `laeuft`, `BibliothekGeladen` (1727-1732) und `ende` (1803) schon richtig greifen.
- **Risiko zur Prüfung:** `setze_netz` vergleicht mit der **normalen** Regel (`erlaubt()` ohne `nur_ziel`, sync.py:482, 489), der Takt prüft aber die Ziel-Regel (600). Im Hotspot ohne Lader und mit Akku zwischen `warnung_prozent` und 50 % wird `letzter_start` nicht zurückgesetzt; der Takt wartet dann das Intervall ab (`intervall_s` Vorgabe 3600, config.py:109, 183). Im Journal der Abnahme (Hotspot am Lader/Akku hoch) war das nicht sichtbar.

## 5. „Kommt noch“ gegen „kommt nie“

- **Auf der Box bekannt:**
  - `Serie.soll` (serie.json der NAS, ohne gewollt Weggelassene, events.py:53-54; library.py:455) → `Serie.fehlend` = in `soll`, nicht lokal (events.py:66-70). Ohne `serie.json` ist `soll` leer: keine Folgen-Lücke erkennbar.
  - „Weggelassen“ nur, wenn die Auswahl ein Folgen-Ziel für die Serie kennt (`folgen_ziele`, library.py:440-455): dann steht die Folge nicht in `soll`. Ob die Folge auf der **NAS** liegt, weiß die Box nicht (serie.json listet auch Folgen ohne Datei; erst Z0-Liste im Lauf, sync.py:1425-1432).
  - `Serie.fehlende_tracks` aus `var/teilfolgen.json` (library.py:12-19, 360-395): Soll-Tracks von Ordner-Folgen laut NAS-Liste, geschrieben in der Ziel-Phase (sync.py:1472) und nach dem Hauptteil (1759-). Der Eintrag bleibt, bis alle Tracks lokal sind oder die Serie von der Box verschwindet (`_teilfolgen_pflegen`, sync.py:1724-1742) → er bleibt auch nach `netz_weg`/`kein_platz` stehen. Er sagt „die NAS hatte diesen Track“ (Stand letzter Liste), nicht „kommt sicher“. Für Einzeldatei-Folgen und Folgen aus Box-Kopie (`stuecke.json`) gilt Ähnliches, nur der Pfad der Soll-Liste ist ein anderer (library.py:21-24).
  - Auswahl (`AuswahlSpeicher`, `ziel_eintrag`, zielvermittlung.py:38-45, 111-122; `sp.stand["ignoriert"]` für Weggelassenes): `app._liegendes_ziel()` (app.py:1020-1028) liefert für den liegenden Tobie `gueltig(...)[0]` – `None` bei „nicht in Auswahl“ / „weggelassen“. Das ist die sauberste Quelle für „gilt nicht mehr“ in der Box, aber nur auf Serien-/Folgen-Ebene, nicht für einzelne Tracks.
- **Der Kern (`session`) kennt nichts davon:** er sieht nur das Ergebnis `ZielHolen(ende, grund)` und wertet den Grund bei `beendet` nicht aus (1803-1804). `nicht_auf_nas`, `nicht_in_auswahl`, `weggelassen` kommen als Grund an, werden aber nicht von `netz_weg`/`kein_platz`/`offline` unterschieden. `ev.Serie`/`pointer` kennen `soll`/`fehlend`, nicht „weggelassen wegen Platz“.
- `kein_platz`: Ziel bleibt offen, `ruht` bis ein Hauptteil gelaufen ist (zielvermittlung.py:68, 208-212, 388-389) – „kommt vielleicht“.

## 6. idle.py

- `belegt` (idle.py:177-179): `spielt`, `unbekannt`, `wartet_medien`, `leise_luecke`. Ein liegender Tobie in `beendet`, `pausiert`, `gehalten` zählt **nicht** (Entscheidung O, Kopf idle.py:50-56). `figur_liegt` ist in `idle.Zustand` vorhanden (122, 459), wird aber für `belegt` nicht benutzt.
- Abschaltung nur **ohne Strom** nach `LEERLAUF_S` 600 s (idle.py:92-103, 394-413); mit Strom oder Strom unbekannt nie. Aufschub: Lernmodus, Sync läuft, Update, `sync_offen` (`blockiert` 188-190). Wartungsmodus `leerlauf_abschalten=false` nie.
- Folge für L1: stilles Warten offline (`beendet`, kein `holen` → `wartet_medien` falsch, 216) ist **nicht belegt**; die Box kann nach 10 min ohne Strom ausgehen. Mit `holen` und laufendem Sync ist sie belegt. Das Lesezeichen bleibt beim Ausschalten (`_herunterfahren` 1972-1977, `_warten_beenden` bei `beendet` löscht nur das Warten). Nach dem Einschalten startet der liegende Tobie nicht von selbst (`kein_selbststart`, 152, 182).

## 7. LED (led.py)

- Reihenfolge in der Ringwahl (led.py:586-615): `UNBEKANNTE_KARTE`, `LESER_UNTERBROCHEN`, `LERNEN`, `wartet_medien` → `LAEDT` (blauer Komet, 12-25 %, 595), „stumm“ (597-603, danach `AUS`), `still is not None and figur_liegt` → `STILL` (604-605, blau pulsierend), Leerlauf-Regel (606), `spielt` oder `leise_luecke` → `LAEUFT` (608-613), `pausiert`/`gehalten`/`beendet` → `PAUSE` (bernstein, nach 10 s `AUS`, 615-618).
- Stillsein/`fehlt`: `STILL`. Warten mit Holen: `LAEDT`. Stille Frist am Ende: `LAEUFT`. **Warten am Ende ohne Holen** (neu bei L1): hätte weder `LAEDT` noch `STILL`, sondern `PAUSE`, nach 10 s dunkel. Ring `STILL` hängt an `ZustandMelden.still` (led.py:604), nicht an `sitzung`.

## 8. Status an HA

- **Box-Aufbau:** `ZustandMelden` (events.py:561-583) → `core._zusammenfassung` (core.py:91-115) → `Status.als_dict` (status.py:150-186). Felder des Status-JSON (mqtt-v1.md 3.3, Zeilen 174-212): `v`, `ts`, `zustand` (= `sitzung`, sonst `herunterfahren`), `lernmodus`, `serie`, `folge` {name, track}, `akku_prozent`, `lader`, `netz`, `sync`, `speicher_frei_mb`, `version`, `firmware`, `protokoll`, `leser`, `letzter_fehler`, `zeitquelle`, `zeit_ok`, `konfig`, `update`, optional `box_faehig`, `gehoert_wartet`, `auswahl`, `ladeschutz`, `laedt`, `still` {grund, serie_id, folge}.
- **`figur_liegt` gibt es schon** in `session.figur_liegt` (session.py:202), `ZustandMelden.figur_liegt` (events.py:576, core.py:108) und `SitzungGeaendert` (events.py:762), wird aber von `status.py:150-186` **nicht ausgegeben**. L3 ist also nur: Feld in `als_dict` aufnehmen (neben `still`, status.py:181-183), Tabellenzeile in mqtt-v1.md 3.3 (nach Zeile 212), Mapping in core-interface.md 12.1 (Z. 1806ff.) und 4 (Z. 402).
- **Versionsregel** (mqtt-v1.md 8, Z. 1093-1115): neue **optionale** Felder, ohne `v` zu erhöhen; Empfänger ignorieren Unbekanntes. `still` (04.12.) und `laedt`, `ladeschutz` (02.12.) sind so eingeführt worden (Kopfnotiz Z. 12; Zusammenspiel Z. 1107). Entscheidung hängt an Namen und Typ (bool vs. Objekt), nicht an `v`.
- Für `beendet`/`pausiert`/`gehalten` meldet die Box heute `serie`/`folge` aus dem Zustand (status.py:157-161): bei `beendet` steht dort die **nächste** Folge (Zeiger schon vorgerückt, 1433).

## 9. HA: Satz „ist bereit. Es liegt kein Tobie auf.“

- Gebaut in `homeassistant/custom_components/tobibox/frontend/texte.js`: `STATUS.bereit` (Z. 221) und `statusSatz` (Z. 720-785); der Zweig `else` (771-773) gilt für `leer`, `beendet`, `gehalten`, `unbekannt` und alles Unbekannte. Reihenfolge der Zweige: offline (738-745), `still` (746-751), `spielt`, `pausiert`, `herunterfahren`, sonst `bereit`.
- Aufruf: `seiten/geraete.js:278` in `daten(box)`; liest `st.still`, `st.zustand`, `st.serie`, `st.folge`, `st.akku_prozent`, `st.lader`, `st.laedt`. `st` ist das durchgereichte Status-JSON (Zeile 267). `figur_liegt` o. ä. wird nirgends gelesen.
- Design: `docs/designs/ha-oberflaeche.md` 5.1.1 (Z. 343-365), Tabellenzeile Z. 353 „`leer`, `beendet`, `gehalten`, `unbekannt` → bereit, Es liegt kein Tobie auf.“ Die `still`-Zeilen (354-356) ersetzen den Satz zur Wiedergabe.
- Ältere HA ignoriert ein neues Feld (mqtt-v1.md 8) und zeigt weiter „kein Tobie“; sie fällt ins `else`.

## 10. Tests, die das heutige Verhalten festschreiben

Box (`box/tests/unit/`):
- `test_session_medien.py`: `test_s4_ende_mit_fehlendem_track_beendet_das_warten_wie_folgenende` (531), `test_s4_zehn_minuten_ohne_neue_datei_beenden_das_warten` (541), `test_teil_ende_holen_vorbei_und_track_da_spielt_weiter` (613, überspringt Lücke), `test_teil_ende_holen_vorbei_nichts_mehr_da_normales_folgenende` (624), `test_folge_zu_ende_naechste_folge_fehlt_ohne_holen_wie_heute` (650), `test_folgen_tobie_ende_ohne_s4_auch_wenn_geholt_wird` (658), `test_vor_naechster_track_fehlt_ohne_holen_naechster_vorhandener_track` (Vor überspringt Lücke), `test_s4_nicht_unter_stumm_teil_ende_haelt_am_naechsten_track` (603, unter „stumm“ gilt weiter).
- `test_session_polster.py`: `test_ziel_holen_ende_in_der_stillen_frist_ohne_den_track_beendet_das_warten` (281), `test_laute_luecke_*` (592, 601, 609), `test_netz_zaehlt_ab_dem_beginn_der_stillen_frist_und_beendet_danach_das_warten` (726), `test_idle_bleibt_in_der_stillen_frist_belegt` (289).
- `test_session_ohne_ueberraschung.py`: `test_s4_warten_am_ende_nie_stillsein` (774), `test_s7_holen_ende_loescht_holen` (584; Stillsein, bleibt).
- `test_status.py:84` (`still` nur im Stillsein; ergänzt sich um das neue Feld, kein Bruch), `test_led.py` (Ringwahl, nur bei neuem Ringzustand).
- CUJ: `tests/cuj/test_cuj01_folgen_tobie.py` (57-96), `test_cuj01_folge_mit_tracks.py` (60, 142), `test_cuj02_abheben.py:78` setzen `beendet` am Ende **mit** vollständiger Folge; unberührt, solange L1/L2 nur bei Lücken greifen.
HA (`homeassistant/tests/frontend/`):
- `texte.test.mjs:154-167` (`leer`, `beendet`, `gehalten`, `unbekannt` → „Es liegt kein Tobie auf“) und `geraete.test.mjs:136` (`data-lage="bereit"`) ändern sich bei L3 für `beendet`/`gehalten`/`unbekannt` mit liegendem Tobie.

## Was der Entwurf entscheiden muss (mit Stellen)

1. **Wo L1 greift:** nur `holt`-falsch-Zweige oder auch Netz-Ende? Stellen: `_folge_zu_ende` 1394-1437 (Lücke bei `teil`, fehlende Folge, **und** der Fall `teil=False` bei nicht gekürzter Liste: das Überspringen im Player, `_abspielen_ort` 498-506, `pointer.weiter` 286-310). Heute springt die Box über Lücken, wenn `holt` falsch ist; bei L1 müsste sie dort stehen bleiben und warten.
2. **Zustand für das stille Warten:** Erweiterung des Wartens am Ende (`beendet` + `medien_ziel` ohne Holen, Zeiger bleibt) oder Stillsein-Variante (`still_grund` mit Zeigererhalt, `_still_beginnen` löscht Zeiger, 751-759)? Betroffen: `_warten_am_ende` (642), `_ende_am_ende` (1001), `_still_bibliothek`/`_start_nach_warten` (1665, 889), Design 5.1/S4 („Warten am Ende nie im Stillsein“).
3. **Q1 Ansage und Ring:** neuer Ton oder `fehlt` mit passendem Text; Ring `STILL` setzt `ZustandMelden.still` voraus (led.py:604, core.py:100-115, status.py:181); Warten ohne Holen hat sonst Ring `PAUSE`→dunkel (led.py:615-618).
4. **Q2 kommt nie:** `ZielHolen(ende, grund)` wird bei `beendet` nicht ausgewertet (session.py:1803). Entscheiden, welche Gründe das Warten beenden (`nicht_auf_nas`, `nicht_in_auswahl`, `weggelassen` = Ziel gilt nicht mehr, zielvermittlung.py:35) und welche es offen lassen (`netz_weg`, `offline`, `regel`, `kein_platz`, `rsync_fehler`, `anmeldung`, `quelle_fehlt`, `beschaeftigt`, `zu_frueh`, `akku_tiefstand`, `dienst_beendet`). Quelle für „gilt noch“: `ZielVermittlung.gueltig` / `app._liegendes_ziel` (app.py:1020-1028); der Kern kennt dies nicht. L2: ohne `serie.json` (kein `soll`) gibt es keine erkennbare fehlende Folge.
5. **Q3 Dauer:** `MEDIEN_NETZ_S` 600 s (session.py:93, 2021, 1725) beendet das Warten am Ende heute; `idle` schaltet ohne Strom nach 600 s ab, wenn nicht belegt (idle.py:177-179, 391-413). Soll stilles Warten belegt zählen (`leise_luecke`-ähnlich, SitzungGeaendert/idle) oder darf `idle` ausschalten (Lesezeichen bleibt, Neustart ohne Selbststart)?
6. **Q4 mit Netz, ohne Holen:** `ZielHolen(ende)` mit Grund `None`/`rsync_fehler` etc. ist ein heutiger Ausgang (1803); `ende` + Track weiter fehlt → wie heute Folgenende oder Warten (L1)? Außerdem: wer fordert nach Ende des Holens neu an – nur Takt mit `offen` (app.py:1092) oder auch `SyncBedarf` aus der Sitzung (Warten am Ende sendet keinen, 642-668; Sperre `ZIEL_FEHLT_SPERRE_S` 60 s, idle.py:98-100)?
7. **Netz-Rückkehr im Hotspot:** `setze_netz` prüft die normale Regel (sync.py:482-490), der Takt die Ziel-Regel; Intervall 3600 s kann den Neustart verzögern (Abschnitt 4, Risiko). Das offene Ziel trägt das **alte** Lesezeichen aus der Anfrage (events.py:82-96); die Ziel-Phase holt mit „Rest“ trotzdem die ganze Folge/Serie.
8. **Zustände, die L1 beenden dürfen:** Abheben (1282), „stumm“ (1940), Lernmodus (1890), Herunterfahren (1972), Hauptknopf (1513, Ton), „Vor“/„Zurück“ (1544, 1598), anderer Tobie (`_auflegen` 704); `selbststart_erlaubt` (224) für den Weiterstart; `kein_selbststart` nach Neustart.
9. **Pointer/Serien-Tobie (L2):** `pointer.naechste(..., geholt)` (pointer.py:254-266) liefert `fehlt=True` nur mit `geholt`; für L2 braucht es einen von `holt` unabhängigen Weg („Folge in `soll`, nicht da“) und die Regel, wann eine fehlende Folge als „nie“ gilt (nicht in `soll`, weil weggelassen: library.py:440-455).
10. **L3 Feld:** Name/Typ (`figur_liegt` bool, schon im Kern; status.py:150-186 ergänzen), mqtt-v1.md 3.3 + 8, core-interface 4/12.1; HA `statusSatz` (texte.js:720-785) und 5.1.1; Sätze für `beendet`/`gehalten`/`unbekannt` mit/ohne Tobie und `still`; ältere HA fällt auf den alten Satz zurück. Auch zu klären: `serie`/`folge` im Status zeigt bei `beendet` bereits die **nächste** Folge (session.py:1433).
11. **Tests:** die Liste in Abschnitt 10; vor allem 531, 541, 613, 624, 650, 658 (Medien) und 281, 592-609, 726 (Polster) müssen für L1/L2 neu gefasst werden.
