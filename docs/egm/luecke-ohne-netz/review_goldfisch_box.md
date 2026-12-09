# Lücke ohne Netz: Goldfisch-Review Box-Software

Reviewer: Goldfisch (Box-Kern und App), 09.12. · Geprüft: `design_draft.md` Rev. 1 gegen `box/src/tobibox/` (session.py, pointer.py, idle.py, led.py, status.py, app.py, sync.py, zielvermittlung.py, library.py), `fakten.md`, `concepts_brief.md`.
Pfade unter `box/src/tobibox/`. Zeilen laut aktuellem Stand im Repo.

Gesamturteil: Die Richtung (E1, Warten am Ende erweitern) trägt. Es gibt aber vier Stellen, an denen das stille Warten nach dem Entwurf **doch wieder über die Lücke springt** (GB-1, GB-2, GB-3, GB-4), und zwei, an denen es **ewig** wartet (GB-5, GB-6). Die ersten drei sind Fehler im Bau, sie gehören vor die Freigabe in den Entwurf.

---

## Hoch

### GB-1 Auflegen am Lesezeichen auf dem fehlenden Teil springt nach 2 Minuten über die Lücke (K3)
Der Entwurf prüft nur „Abheben und wieder Auflegen startet am gespeicherten Zeiger“ (Tests, Abschnitt 9). Der Zeiger liegt aber auf dem **fehlenden** Track bzw. der fehlenden Folge. Beim Auflegen (und beim Hauptknopf nach „stumm“, Lernmodus, Neustart) gilt dann nicht das stille Warten, sondern der alte Weg:
- `_ziel_fehlt_art` (session.py:317-319) liefert Art `lesezeichen`, weil `datei not in serie.folgen` bzw. `track_fehlt`.
- `_entscheiden` (session.py:803-805) startet dann `_warten_beginnen(..., art="nur_lesezeichen")`: Warten am Anfang mit Frist **2 Minuten** (`k3_seit`, session.py:1520ff. `_medien_takt` 2024-2025).
- Nach Ablauf `_ende_nach_warten` (session.py:924-933): Serien-Tobie → **nächste vorhandene Folge**, Folgen-Tobie → nächster vorhandener Track **nach** dem Lesezeichen. Das ist genau das Überspringen, das L1 und L2 verbieten.
- Unter „stumm“ oder `kein_selbststart` setzt `_ort` still die nächste vorhandene Folge (session.py:823-838, Kommentar A10a), das Lesezeichen im Zustand geht auf die andere Folge.

Das Kind, das die Box kurz weglegt und wieder auflegt (oder der Neustart durch Strom), verliert die Stelle nach 2 Minuten ohne Netz. Das ist P1A-B2 in anderer Form.
**Vorschlag:** In den Entwurf einen Abschnitt „Wiedereintritt“: Entscheiden, was K3 (`nur_lesezeichen`, 2-min-Frist) bei einem Lesezeichen auf einem Teil sagt, der laut `fehlende_tracks`/`soll` „kommen kann“. Mindestens: dasselbe stille Warten (Ring `STILL`, Ansage `luecke`) statt Warten am Anfang mit Skip; das Skip nur bei „kommt nie“. Tests: Abheben, Auflegen, 3 min warten, Zeiger unverändert; dasselbe nach „stumm“ und nach Neustart.

### GB-2 Die 10-Minuten-Netzfrist schlägt beim Übergang stilles Warten → Warten mit Holen sofort zu
Der Entwurf (4.2) schaltet `MEDIEN_NETZ_S` im stillen Warten ab und sagt: bei `ZielHolen(laeuft)` „normales Warten mit Holen“. `_medien_takt` (session.py:2020-2022) rechnet aber `jetzt - letzte_datei >= 600`; `letzte_datei` wird nur in `_warten_am_ende` (session.py:666) und bei neuer Datei (1725) gesetzt. `_holen_laeuft_warten` im Zustand `beendet` setzt sie nicht zurück (session.py:871-886). Nach einer Stunde stillem Warten kommt das Netz, `laeuft` trifft ein, und beim nächsten Takt (0,1 s) gilt „10 min ohne neue Datei“ → `_ende_am_ende("netz")` → Folgenende, Lesezeichen weg. Das Holen hat noch keine Datei geliefert.
**Vorschlag:** Beim Übergang (`laeuft` im stillen Warten) `letzte_datei`, `medien_seit` auf `jetzt` setzen. Test: Zeit vorspulen auf 1 h im stillen Warten, dann `laeuft`, dann Takt: Warten besteht.

### GB-3 `medien_ziel` im stillen Warten passt nicht zum Ziel von `ZielHolen`: `ende` wird ignoriert (Folgen-Tobie)
`_warten_am_ende` nimmt ohne Holen `Ziel(serie.id)` als `medien_ziel` (session.py:657, `ev.Ziel(serie.id)` ohne `folge`). `_ziel_holen` vergleicht `z.medien_ziel != ziel` mit `ev.Ziel(e.serie_id, folge=e.folge)` (session.py:1778, 1801) und kehrt bei Ungleichheit still zurück (1801-1802). Bei einem **Folgen-Tobie** (Ziel `(Serie, Folge)`) sind beide ungleich: weder `ende(offline)` (soll ins stille Warten, Schritt 4.1.4) noch `ende(nicht_auf_nas)` („kommt nie“, soll das Warten beenden) kommen an. Das stille Warten für Folgen-Tobies endet dann nie über „kommt nie“ (siehe GB-5). `laeuft` greift dagegen (1782-1783 zieht `medien_ziel` nach).
**Vorschlag:** `medien_ziel` für das stille Warten gleich dem Ziel wählen, das `SyncBedarf` trägt (bei Folgen-Tobie mit `folge`); Vergleich in 1801 auf `serie_id` und `folge` des Tobies stützen. Test: Folgen-Tobie, `ende(nicht_auf_nas)` im Warten.

### GB-4 `ersetzt` und `abgebrochen` stehen in „wie heute“ (= Warten beenden, Skip)
Tabelle 4.3 ordnet `ersetzt`, `abgebrochen` der Zeile „Ende der Sitzung … wie heute (die Sitzung ist ohnehin weg oder wird neu gesetzt)“ zu. Beides trifft die Sitzung bei **liegendem Tobie**:
- `ersetzt`: zielvermittlung.py (`_ende(z, "ersetzt" if grund == "ziel" ...)`, um Z. 430) beim Wechsel des Ziels, z. B. der Hauptknopf im stillen Warten fragt erneut an, während ein Lauf läuft; `ende(ersetzt)` für das alte Ziel, dann `laeuft` für das neue.
- `abgebrochen`/`ziel`: Lauf wird durch ein neues Ziel abgebrochen und sofort neu gestartet (`_neustart`).
Heute wird jedes `ende` im Warten am Ende zum Folgenende (session.py:1803-1804); nach dem Entwurf blieben genau diese zwei Gründe dabei. Dann springt die Box mitten im Neustart des Laufs über die Lücke.
**Vorschlag:** `ersetzt`, `abgebrochen` (und `dienst_beendet`: harmlos) in die Gruppe „später“ (ignorieren bzw. stilles Warten). Nur `abgehoben` ist wirklich Sitzungsende. Test: Hauptknopf im stillen Warten während `laeuft`.

### GB-5 Ewiges Warten bei Lücken, die „nie“ kommen, ohne Ausgang auf Track-Ebene
„Kommt nie“ ist nur auf Serien- und Folgen-Ebene erkennbar (fakten 5; `nicht_auf_nas` ist ein Ergebnis der Z0-Liste je Folge, sync.py:1417, 1482). Für einen **einzelnen Track** gibt es kein „kommt nie“: Fällt ein Track auf der NAS weg, defekte Datei, anderer Name, bleibt der Eintrag in `var/teilfolgen.json` stehen (`_teilfolgen_pflegen` entfernt nur bei vollständig oder Serie weg, sync.py:1724-1742). Der Sync endet mit `ende(None)` (fertig). Der Entwurf (4.3 „fertig“) macht daraus: stilles Warten. Damit wartet die Box **für immer** an Track 3 einer Folge, jeder Hauptknopf löst einen Sync aus (alle 60 s möglich, `ZIEL_FEHLT_SPERRE_S`), jeder Sync endet wieder in `luecke` mit neuer Ansage. Vorher übersprang die Box den Track. Der einzige Ausgang wäre Abheben (siehe GB-1: danach Skip nach 2 min).
**Vorschlag:** Regel „ein vollständiger Lauf (Ziel-Phase **und** Hauptteil, `ende(None)`) ist gelaufen und der Teil fehlt weiter → kommt nie“ und Warten beenden. Dazu der Kern ohne NAS-Wissen: `ende(None)` zählt, wenn der Teil danach noch fehlt, als „kommt nie“, nur `ende` mit „später“-Grund nicht. Alternativ F2-Ausgang („Vor“ überspringt bewusst, siehe GB-8). Das muss in 4.3 stehen, sonst gibt es Kinder vor einer stummen Box.

### GB-6 Gleiches für Serien-Tobies: Folge in `soll` ohne Datei auf der NAS
`serie.json` darf Folgen listen, die auf der NAS gar keine Datei haben (fakten 5). `soll` enthält sie, der Entwurf hält an der „fehlenden Folge“ an (L2). Erst ein Lauf mit Netz liefert `nicht_auf_nas` (sync.py:1417). Ohne Netz (der Anlass) wartet die Box an einer Folge, die nie kommt; im Netz entscheidet der Lauf, aber nur, wenn überhaupt ein Lauf mit diesem Ziel zustande kommt (Akku, Regel, Hotspot-Ziel-Regel). Das ist hinnehmbar, **wenn** GB-5 gelöst ist; es sollte als bekannte Folge im Entwurf stehen, plus Test „Folge in `soll`, nicht auf NAS: nach `nicht_auf_nas` weiter mit der nächsten vorhandenen Folge“.

---

## Mittel

### GB-7 Hauptknopf, Vor, Zurück im stillen Warten: Entwurf widerspricht dem Code
- `_hauptknopf` (session.py:1524-1528) und `_springen` (1551-1558) behandeln `medien_ziel` **vor** allem anderen; im Zustand ohne Holen ist `_antwortfrist` wahr (session.py:210) → Hauptknopf tut nichts, „Vor“ tut nichts. Der Entwurf (4.2) verspricht Ansage-Wiederholung und `SyncBedarf`; das braucht einen **neuen Zweig vor** dem `medien_ziel`-Zweig und ein eigenes Flag. Als Bauauftrag nennen, sonst „wartet_medien/_antwortfrist“-Folgefehler (z. B. `wartet_auf_ziel` bleibt falsch, Teilladen drosselt, Entwurf 5 Absatz 3).
- „Zurück“ (`_zurueck_nach_ende`, 1598-1612) speichert `"zurueck"` auf der Folge von vorn und überschreibt den Zeiger auf dem fehlenden Track: das Lesezeichen geht verloren. Entscheiden: erlaubt (Kind will zurück) oder Zeiger bewahren.

### GB-8 F2 „Vor lassen wie heute“ ist unklar und verletzt L2
Im stillen Warten tut „Vor“ nichts (siehe GB-7); es geht nur im Zustand `spielt` vor der Lücke. Dort springt `pointer.weiter(..., geholt=False)` (pointer.py:286-310) über den fehlenden Track **und** über die fehlende nächste Folge (`naechste(..., False)`), also auch am **letzten** Track einer Folge in die übernächste Folge. Das ist L2 widersprechend (die Box überspringt nie eine Folge, nur weil sie fehlt). F2 nennt nur Tracks. Bitte F2 in zwei Fragen teilen: Track-Lücke und Folgen-Lücke, und festlegen, ob „Vor“ am letzten Track vor der fehlenden Folge hält (stilles Warten mit Zeiger auf der fehlenden Folge) oder springt.

### GB-9 Restregel (R2-5) und „stumm“ führen ebenfalls an der fehlenden Folge vorbei
- Restregel: Beim Auflegen kurz vor dem Ende der Folge N startet die Box in Folge N+1; fehlt sie, `_start` (session.py:605-611) wartet am Ende mit `frist=True` (120 s), danach `_ende_am_ende("frist")` → nächste vorhandene Folge. Entwurf erwähnt die Restregel nicht; L2 „überspringt nie“ gilt hier nicht.
- „stumm“ (`ausblenden`): `_folge_zu_ende` setzt bei fehlender nächster Folge `holt`=False und fällt auf das normale Folgenende durch (session.py:1419-1437): `pointer.naechste(..., False)` → nächste **vorhandene** Folge, gespeichert. Nur der Track-Fall (1399-1403) ist unter „stumm“ abgedeckt. Zeile 4.1 und der Hinweis „stumm unverändert“ (Tests) decken den Folgen-Fall nicht ab.
**Vorschlag:** Beide Fälle in Tabelle 4.1 aufnehmen (Restregel: stilles Warten statt Frist; stumm: Zeiger auf die fehlende Folge, `gehalten`).

### GB-10 Netz-Rückkehr im Hotspot: Intervall und Ziel-Regel, Takt-Wiederholung
Abschnitt 5 benennt das Risiko `setze_netz` (sync.py:482-490) richtig, aber nur als „im Bau mit Test belegen“. Zusätzlich:
- `takt(ziel=...)` prüft `letzter_start` gegen `intervall_s` (sync.py:600-603, Vorgabe 3600 s, config.py:109). Nach einem Lauf mit `rsync_fehler` oder `anmeldung` im Hotspot sitzt das stille Warten bis zu 1 Stunde, wenn das Netz **durchgehend** da ist (kein Wechsel offline→online, `setze_netz` greift nicht). Nur der Hauptknopf (`SyncBedarf`) bringt es früher. Das widerspricht Ziel 2 („von selbst weiter, sobald der Rest da ist“) für Fehler wie `rsync_fehler`, `quelle_fehlt`.
- Für „später“-Gründe gibt es keinen Wiederholabstand für ein offenes Ziel, der kürzer als `intervall_s` ist.
**Vorschlag:** Für ein offenes Ziel bei liegendem Tobie ein eigenes kürzeres Intervall (z. B. 60 s bis 5 min mit Rückfall), oder den Sync-Grund `ziel_fehlt` bei `rsync_fehler` in die Sitzungsprüfung (Hauptknopf) lassen und es im Entwurf so sagen. Die Auswirkung auf Akku (Hotspot-Retry) mitbenennen.

### GB-11 Dauerwiederholung: Ansage und Ton im Kreis
Schleife: stilles Warten → `SyncBedarf` (Hauptknopf oder Netz) → `laeuft` (Ton `holen`) → `ende(netz_weg/rsync_fehler)` → stilles Warten (Ton `luecke`, „beim Übergang einmal“). Bei wackligem Hotspot ergibt das abwechselnd `holen` und `luecke` (Abstand 10 s nur für `holen`, session.py:HOLEN_TON_ABSTAND_S). Der Entwurf legt „einmal“ nur als „beim Übergang“ fest, nicht „einmal je Lücke“ (analog `still_angesagt`, P9).
**Vorschlag:** Flag „angesagt“ je Auflegen und Lücke (Feld wie `still_angesagt`), zurückgesetzt nur beim Abheben, bei Track-Wechsel oder wenn die Lücke geschlossen wurde. F3 (Ton `holen` beim Übergang ins Holen) mit demselben Abstand schützen.

### GB-12 `idle`: Abschalten nach 10 min widerspricht der Ansage und dem Hauptfall
Der Hauptanlass ist eine **mobile** Box am Akku im Hotspot-Randgebiet. Das stille Warten ist nicht `belegt` (idle.py:177-179, `wartet_medien` falsch wegen `_antwortfrist`), die Box schaltet nach `LEERLAUF_S` 600 s aus (idle.py:92-103, 394-413). Die Ansage F1 verspricht aber „Lass mich liegen, dann geht es gleich weiter“. R1 deckt nur den Fall mit Strom ab. Kommt das Netz nach 15 min, ist die Box aus, das Kind muss einschalten, `kein_selbststart` greift, der Hauptknopf fällt auf GB-1.
**Vorschlag:** Entscheiden (Tobias): (a) stilles Warten zählt eine begrenzte Zeit als belegt (z. B. 30 min), die Ansage sagt dann ehrlich „der Rest kommt noch“ ohne Zusage; (b) bewusst aus nach 10 min und der Text der Ansage ohne „dann geht es gleich weiter“. Zusätzlich beim Ausschalten im stillen Warten den Zeiger noch einmal sicher speichern (`_herunterfahren`, session.py:1972).

### GB-13 Fassungswechsel im stillen Warten (Schneller Start, `stuecke.json`)
`_fassung_halten` (session.py:1686-1711) schützt `z.track`/`z.datei` nur in `spielt`, `unbekannt`, `pausiert`, `gehalten`, **nicht** in `beendet`. Das stille Warten dauert nun Stunden; währenddessen kann eine neue Bibliothek kommen, in der dieselbe Folge von „Stücke“ auf „Original“ wechselt (Original wird vollständig; Kopie gilt nur bei fehlendem Original, library.py Kopf, Zeile 22-24) oder umgekehrt. `z.track` ist ein Stück-Index und passt dann nicht mehr zu `serie.tracks`; `_warten_am_ende_bereit` (session.py:954-964) prüft den falschen Track, `_start(auto=True)` startet am falschen Ort. Die Anforderung „Zeiger immer im Original“ (start-polster) gilt für gespeicherte Zeiger (`_uebertragen`), nicht für die Felder im Zustand während `beendet`. `_warten_am_ende` schreibt außerdem `track=naechst, position_s=0.0` in Track-Koordinaten der **aktuellen** Fassung (session.py:655, 656) und speichert damit mit Stück-Index.
**Vorschlag:** Im stillen Warten bei `BibliothekGeladen` den Zeiger über `_uebertragen`/`_fassung` neu berechnen, oder `beendet` in `_fassung_halten` aufnehmen. Test: Teilfolge aus Stücken (Original fehlt), Lücke im Stück, Sync liefert Original → weiter am richtigen Ort. Der Entwurf behandelt Einzeldatei-Folgen und Box-Kopien gar nicht; zumindest „Lücke in Stücken“ und „Einzeldatei-Folge ohne Original“ (`fehlende_tracks` nicht gesetzt: keine Lücke erkennbar) ausdrücklich nennen.

### GB-14 E2 „Liste immer kürzen“: Nebenwirkungen
Beleg: `_abspielen_ort` (session.py:489-506): gekürzt wird nur `if _holt(...)`.
- Folgen mit einem Track, der **dauerhaft** in `fehlende_tracks` steht (GB-5), blockieren künftig; vorher spielte die Box sie ohne diesen Track.
- Der Start auf einem Lesezeichen **hinter** der Lücke: `k` sucht ab `track+1`, die Lücke davor bleibt unberührt, ok. Der Start auf einem fehlenden Track selbst (`t`-Schleife, 495-501) verschiebt den Start auf den nächsten vorhandenen Track und überspringt. Mit L1 müsste dieser Fall ins stille Warten (verwandt mit GB-1).
- `FolgeZuEnde.teil` bekäme immer die Bedeutung „Lücke“, nicht mehr „wird geholt“; Doku und Name (`gekuerzt`) im Player (player.py:112, 213, 781) und `core-interface` anpassen.
- `fehlende_tracks` veraltet: eine Pflege nur im Lauf (sync.py:1472, 1759). Ist der Eintrag stale (Track wurde inzwischen gelöscht oder umbenannt), wartet die Box vergeblich. Im Entwurf nichts zur Frische.
**Vorschlag:** E2 behalten, aber GB-5 und GB-1 dazu entscheiden; Nebenwirkungen in 4.1 als Liste.

### GB-15 Eintritt: Schritte 1 und 2 sind zum Teil schon da, Reihenfolge der Ereignisse
- Schritt 1 („sofort speichern“): `_warten_am_ende` speichert bereits (session.py:656, Grund `folgenende`). Ein neuer Speichergrund `luecke` muss in `ev.ZeigerSpeichern`, `data-model.md` und im Speicher-Typ ergänzt werden, sonst Typfehler; `_speichern` meldet nichts, wenn der Zeiger gleich ist. Besser den vorhandenen Grund nehmen.
- Schritt 2: `SyncBedarf("ziel_fehlt", ziel)` direkt im Eintritt trifft `idle` bei laufendem Spielen am Übergang. Bei `zu_frueh`/`regel` (idle.py:286-293) kommt `ende` sofort, `merke()` hält das Ziel offen (zielvermittlung.py:136-148) und es fällt bei Abheben weg. Passt. Offen: `ende(beschaeftigt)` von `app` (app.py:1247) kommt auch, wenn ein Update läuft: dann stilles Warten ohne spätere Wiederholung (kein `merke`). Prüfen, ob `beschaeftigt` das Ziel offen hält.
- Schritt 3/4: Ablauf der 5-s-Frist ruft heute `_leise_beenden` (laut). Der Entwurf muss sagen, dass `_medien_takt` ohne `holen` stattdessen das stille Warten schaltet (kein Ton `holen`, sonst „holen“ ohne Holen).

---

## Niedrig

### GB-16 Lernmodus und „stumm“ im stillen Warten
`_warten_beenden` (session.py:1906-1921) löscht bei `beendet` nur das Warten; nach „stumm“ aus oder Lernmodus aus ist die Sitzung `beendet`/`gehalten` ohne stilles Warten, kein Ring `STILL`, der Hauptknopf fällt auf GB-1. Im Entwurf nur als Stichwort. Entscheiden: nach „stumm“ aus / Lernmodus aus das stille Warten wieder aufnehmen (wenn Zeiger noch auf Lücke), oder Zustand dokumentieren; Test.

### GB-17 Ring und Status: Reihenfolge und Kenner
- Ring: `LAEDT` vor `STILL` (led.py:595 vor 604). Im stillen Warten ist `wartet_medien` falsch (OK), nach `laeuft` wird es wahr (OK). Bei „stumm“ gilt Zeile 597-603 zuerst: unter „stumm“ ist es dunkel, passend.
- `ZustandMelden.still` bekommt Grund `luecke` (status.py:181-183): `still_info` (session.py:~230) kennt nur die drei Gründe; `serie_id`/`folge` nur bei `fehlt`. Der Entwurf (4.2) will `{"grund": "luecke", "serie_id", "folge"}` und braucht einen Zweig in `status.py:183` (dort `z.still == "fehlt"`) und in `still_info`, plus Testfall.
- `SitzungGeaendert`-Schlüssel (session.py:2128) enthält das neue Flag nicht; `idle` muss es nicht kennen, aber die Statusmeldung braucht ein Signal, wenn nur `still_luecke` wechselt (`_kenn`).

### GB-18 Ältere HA und `beendet`+`still`
`core._zusammenfassung` meldet `zustand` = `beendet` mit `still` gesetzt. Ältere HA (`statusSatz`) prüft `still` vor `spielt`; unbekannter Grund → laut Entwurf „alter Satz“; bitte belegen (`STILL_SAETZE` Rückfall), sonst bleibt der Text leer. (HA-Seite, nur angemerkt; der Goldfisch HA prüft es.)

### GB-19 Wechselwirkung mit Start mit Polster
`_warten_am_ende_bereit` mit Polster (session.py:954-964) wird für „laute Lücke“ benutzt; im stillen Warten (`leise_luecke` falsch) hieße das **Polster 45 s** nach der Lücke. Entwurf 4.2 sagt „mit Polster“ und „ist das Polster nicht erfüllt und wird nicht geholt: trotzdem spielen“. Dann spielt die Box mit dem ersten Teil, der ankommt, und fällt bei der nächsten Lücke wieder ins stille Warten, wenn der nächste Teil nicht nachkommt (Netz bricht ab). Mehrfache Ansagen innerhalb weniger Minuten (GB-11). Hinweis in den Entwurf; Polster-Prüfung `_holt` ist hier falsch/wahr je nach `laeuft` (nach Netz-Rückkehr wahr), also stabil, aber die Reihenfolge `BibliothekGeladen` vor `ZielHolen(laeuft)` ist offen: ein Teil kann kommen, bevor `laeuft` gemeldet wurde. Test mit beiden Reihenfolgen.

### GB-20 W1-Verträge: Aussage „Warten am Ende hat nie `SyncBedarf`“ gilt nicht mehr
`fakten.md` 2: `_warten_am_ende` sendet kein `SyncBedarf`. Der Entwurf ergänzt es für den Fall ohne Holen. Prüfen, dass der Aufruf von „Vor“ (session.py:1560) und der Restregel (605-611) **nicht** ungewollt `SyncBedarf` erzeugt (dort wird bereits geholt, `ton=True`). Der Parameter braucht einen Namen (`ohne_holen`), nicht aus `holen is None` abgeleitet, da die Restregel auch ohne Holen wartet.

### GB-21 Tests: Lücken in der Strategie
- Zeitgesteuerte Tests mit langen Fristen (Stunden, Ablauf der Frist, `_medien_takt`) fehlen als eigene Klasse; GB-2 wäre dort sofort aufgefallen.
- Matrix Zustand × Ereignis fehlt: stilles Warten × {Hauptknopf, Vor, Zurück, Abheben, Auflegen, anderer Tobie, stumm an/aus, Lernmodus an/aus, Herunterfahren, `BibliothekGeladen` (Track da / nicht da / anderer Track), `ZielHolen` {laeuft, ende mit je Grund der 4 Gruppen}, Takt}. Mindestens als tabellarische Testliste.
- Tests für Folgen-Tobie **und** Serien-Tobie, Serie ohne `serie.json` (leeres `soll`), Folge aus Stücken.
- Die Zahl der „neu zu fassenden“ Tests (Abschnitt 9) ist plausibel; 658 (`test_folgen_tobie_ende_ohne_s4_auch_wenn_geholt_wird`) bleibt nach E2 nur mit Änderung gültig.
- CUJ P1A-B2 als Szenario (steht drin) sollte um „Netz kommt nach > 10 min“ und „Abheben und Auflegen dazwischen“ erweitert werden (GB-1, GB-2).

### GB-22 Namen und Verträge
`still_luecke` (Zustand), `still.grund = luecke` und Ton `luecke` teilen sich einen Namen für drei Dinge; im Code besser `luecke_still`, Ton `luecke_ansage`. `core-interface.md` 4: Der Ton braucht eine Sprachdatei (`TonSpielen`-Namensliste in `ev`), `ev.TonSpielen` ist `Literal`; ohne Eintrag Typfehler. In N0 Verträge aufnehmen.

---

## Was stimmt

- Belege zu `_folge_zu_ende`, `_warten_am_ende`, `_ende_am_ende`, Stillsein, `_still_beginnen` (löscht Zeiger), idle `belegt` und Ring-Reihenfolge stimmen mit dem Code überein (fakten.md geprüft an session.py, idle.py, led.py).
- E1 (kein neuer Modus) ist richtig: `_still_beginnen` würde den Zeiger verlieren.
- `figur_liegt` fehlt tatsächlich nur in `status.py` (core.py:108 gibt es her).
