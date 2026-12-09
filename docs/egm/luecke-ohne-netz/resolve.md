# Lücke ohne Netz: Resolve

Stand 09.12. · EGM-Schritt 4 · Grundlage: `design_draft.md` Rev. 1, Reviews `review_goldfisch_box.md` (GB-1 bis GB-22) und `review_goldfisch_ha.md` (GH-1 bis GH-16)

## Entscheidungen von Tobias (09.12.)

| Nr. | Frage | Entscheidung |
|---|---|---|
| F1 | Text der Ansage `luecke` | „Hier geht es gleich weiter.“ |
| F2 | „Vor“ ohne Holen über einen fehlenden **Track** | „Vor“ springt weiter zum nächsten vorhandenen Track (wie heute) |
| F3 | Ton `holen`, wenn das stille Warten ins Holen übergeht | Ja (mit dem üblichen Abstand) |
| T1 | Stilles Warten am Akku (GB-12, GH-8) | **30 min wach**, danach die normale Regel (10 min ohne Wiedergabe, dann aus) |
| T2 | „Vor“ am letzten Track, nächste **Folge** fehlt (GB-8) | **Anhalten und warten** an der fehlenden Folge (L2) |

## Festlegungen der Projektleitung zu den Befunden

### Box

| Befund | Festlegung |
|---|---|
| GB-1 Auflegen am Lesezeichen auf fehlendem Teil (K3, 2 min, Skip) | Neu „Wiedereintritt“ (Rev. 2, 4.4): Liegt der Zeiger auf einem fehlenden Teil, der kommen kann, gilt beim Auflegen, nach „stumm“, Lernmodus und Neustart (Hauptknopf) dasselbe Warten am Ende wie in 4.1 (mit Anfrage, stiller Frist, dann stilles Warten). K3 mit Skip nur nach „kommt nie“. Auch der Start **auf** einem fehlenden Track (`_abspielen_ort`, GB-14) geht ins Warten. |
| GB-2 10-min-Frist nach Übergang ins Holen | `letzte_datei` und `medien_seit` beim Übergang auf jetzt setzen. Test mit 1 h stillem Warten. |
| GB-3 `medien_ziel` passt nicht bei Folgen-Tobie | `medien_ziel` = Ziel des Tobies (mit `folge` bei Folgen-Tobie), gleich dem Ziel in `SyncBedarf`; Vergleich in `_ziel_holen` über Serie und Folge des Tobies. Test. |
| GB-4 `ersetzt`, `abgebrochen` | Gruppe „später“ (Warten bleibt). Nur `abgehoben` ist Sitzungsende. |
| GB-5 Track kommt nie | Neue Regel „vergeblich“: Endet ein Lauf mit `ende(None)` (fertig, Ziel-Phase und Rest gelaufen) und der Teil fehlt weiter, gilt er als „kommt nie“: Warten beenden wie heute (übrige vorhandene Tracks, sonst Folgenende). |
| GB-6 Folge in `soll`, nicht auf dem NAS | Bekannte Folge: Ohne Netz wartet die Box; der erste Lauf mit Netz liefert `nicht_auf_nas` und beendet das Warten. Test. |
| GB-7 Hauptknopf, Vor, Zurück im stillen Warten | Eigener Zweig vor dem `medien_ziel`-Zweig (Bauauftrag). Hauptknopf: Ansage wiederholen (10 s) und neu anfragen. „Vor“ (F2, T2): zum nächsten vorhandenen Track derselben Folge; fehlt nur noch die nächste Folge, bleibt es beim Warten. „Zurück“: Folge von vorn (wie heute), das Lesezeichen darf dabei wandern. |
| GB-8 F2 und Folgen | Geklärt durch T2. Gilt auch für „Vor“ im Spielen am letzten Track (`pointer.weiter` ohne Holen darf keine fehlende Folge überspringen). |
| GB-9 Restregel und „stumm“ | Restregel: Start in fehlender Folge N+1 ohne Holen → Warten wie 4.1 statt Frist 120 s mit Skip. „stumm“: bei fehlender nächster Folge `gehalten` mit Zeiger auf der fehlenden Folge (wie heute beim Track). |
| GB-10 Wiederholung bei Netz ohne Erfolg | Für ein offenes Ziel bei liegendem Tobie im stillen Warten versucht die Box es alle **5 min** erneut (statt `intervall_s`), solange Netz da ist; dazu `setze_netz` mit Ziel-Regel (Entwurf 5). |
| GB-11 Ansage im Kreis | Flag „angesagt“ je Auflegen und Lücke; zurück nur bei Abheben, neuem Track oder geschlossener Lücke. Ton `holen` mit `HOLEN_TON_ABSTAND_S`. |
| GB-12 idle | T1: stilles Warten zählt 30 min als belegt (ab Beginn des stillen Wartens, nicht verlängert durch Anfragen). Beim Herunterfahren Zeiger sicher speichern (heute schon, Test). |
| GB-13 Fassungswechsel (Box-Kopie) | `beendet` mit `medien_ziel` in `_fassung_halten` aufnehmen bzw. Zeiger bei `BibliothekGeladen` über `_uebertragen` umrechnen. Test Lücke in Stücken. Einzeldatei-Folge ohne `fehlende_tracks`: keine Lücke erkennbar, wie heute (genannt). |
| GB-14 E2 Nebenwirkungen | E2 bleibt. `FolgeZuEnde.teil` heißt künftig „Liste vor einer Lücke gekürzt“; Doku in Player und `core-interface`. Veraltete `fehlende_tracks`: über GB-5 (vergeblicher Lauf) abgedeckt. |
| GB-15 Eintritt | Vorhandenen Speichergrund `folgenende` nicht verwenden, sondern den vorhandenen Weg von `_warten_am_ende` (speichert schon); kein neuer Grund. `beschaeftigt` von `app`: Ziel bleibt offen (prüfen, sonst `merke`). Ablauf der 5-s-Frist ohne `holen`: stilles Warten, **kein** Ton `holen`. |
| GB-16 Lernmodus, „stumm“ | Nach „stumm“ aus / Lernmodus aus mit Zeiger auf Lücke: Wiedereintritt wie GB-1. |
| GB-17 Ring und Status | `still_info` und `status.py` um `luecke` erweitern; Kennzeichen (`_kenn`) mit dem neuen Feld. |
| GB-18 | Siehe GH-1. |
| GB-19 Polster nach stillem Warten | Reihenfolge `BibliothekGeladen` vor `ZielHolen(laeuft)` testen; sonst wie Entwurf. |
| GB-20 `SyncBedarf` nur ohne Holen | Parameter `ohne_holen` ausdrücklich, Vor und Restregel mit Holen unverändert. |
| GB-21 Tests | Testmatrix stilles Warten × Ereignisse und Zeit-Tests mit Stunden in den Entwurf (9). |
| GB-22 Namen | Zustand `luecke_still`, Ton `luecke`, Status-Grund `luecke`; `TonSpielen`-Literal in N0. |

### HA und Verträge

| Befund | Festlegung |
|---|---|
| GH-1 Ältere HA mit neuer Box | Einspielen **HA zuerst, dann Box**; im Entwurf begründet. Bis dahin falscher, harmloser Satz. |
| GH-2 Versionsregel | mqtt-v1 Abschnitt 8: „Ein Empfänger behandelt einen unbekannten `still.grund` wie fehlendes `still`.“ `v` bleibt. |
| GH-3 `serie_id`/`folge` bei `luecke` | Nur `grund`; der Serienname kommt aus `status.serie`. |
| GH-4 Rückfall ohne Serie | Satz ohne Serie aufnehmen. |
| GH-5, GH-6 Satzliste | Geordnete Liste „erste zutreffende Zeile“ (Rev. 2, 6). Fehlt `figur_liegt` (ältere Box): alter Satz bei `leer`, neutral „ist bereit.“ nur bei `beendet`, `gehalten`, `unbekannt`. `spielt`/`pausiert` unverändert. |
| GH-7 Wortlaut `luecke` | „{Box}: „{Serie}“ wartet auf den Rest. Der Tobie kann liegen bleiben.“ Nebentext bei `netz` offline: „Die Box ist gerade nicht im WLAN.“ `kein_platz` als bekannte Grenze. |
| GH-8 Akku | T1; Nebentext bei `lader` ≠ wahr nicht nötig (30 min). |
| GH-9 `figur_liegt` | Box sendet das Feld immer, sobald ein `ZustandMelden` vorliegt. Leser unterbrochen: gilt als liegend (wie Vertrag). Unbekannte und gesperrte Karte: wahr (Test). |
| GH-10 Ausstieg setzt `still` zurück | Flag in `_TOBIE_AUS` und `_STILL_AUS`; Test je Ausstieg. |
| GH-11 Sensoren | Keine neue Entität; Sensor `zustand` bleibt `beendet`. Box-Detailseite erbt den Satz (nennen). |
| GH-12 Satz bei `beendet` | „{Box}: Die Folge ist zu Ende. Der Tobie liegt noch auf.“ |
| GH-13 Ansage | Erledigt durch F1. |
| GH-14 Vertragsliste | Rev. 2, 7 als Liste je Datei. |
| GH-15 Statusmeldungen, Gehört | Stilles Warten erzeugt keine Hörzeit; Tests. |
| GH-16 Tests | In Rev. 2, 9. |

## Code-Review Box (09.12., `review_code_box.md`), Festlegungen PL

| Befund | Festlegung |
|---|---|
| CB-1 Wiedereintritt nur ohne Holen | Gilt auch, wenn schon geholt wird; K3 mit Skip nur bei „kommt nie“ |
| CB-2 „Zurück“ nach Wiedereintritt stumm | Spielt die Folge von vorn |
| CB-3 30 min über langes Holen | `luecke_still_seit` neu bei jedem neuen stillen Warten |
| CB-4 Ton unter „stumm“ | wie Ansage `fehlt` |
| CB-5 Zuordnung entfernt | Warten endet, dann wie bei `gehalten`/`pausiert` (Ohne Überraschung) |
| CB-6 `nicht_eingerichtet` | zählt als „kommt nie“ (ohne [sync] kommt nie etwas) |
| CB-7 Testlücken | ergänzen |

## Weiter

Rev. 2 des Entwurfs, dann Freigabe der Verträge durch Tobias, dann Bau (N0 bis N3).
