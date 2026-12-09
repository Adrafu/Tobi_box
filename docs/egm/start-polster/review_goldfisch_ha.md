# Start mit Polster: Goldfisch-Review, HA-Seite und Verträge

Stand 09.12. · geprüft: `design_draft.md` Rev. 1, Abschnitte 1, 2 (E1 bis E5), 6.1, 6.2, 6.6, 6.7, 7, 9, 10 · Pfade: `HA/` = `homeassistant/custom_components/tobibox/`, `B/` = `box/src/tobibox/`.
Nur gelesen, nichts geändert, nichts committet.

## Kurzfassung

Die Richtung stimmt. Der Entwurf unterschätzt aber, wie fest HA und Box heute auf „Original = **eine** Datei“ und auf `quelle` als flaches Objekt gebaut sind.
Das Folgen-Objekt kennt keine Größe je Track. `quelle` als Liste bricht an mindestens zehn Stellen. `stuecke.json` v2 verändert die Bedeutung von `start_s` und
fällt damit durch die Prüfung in HA und auf der Box. Ein neuer Wert `kopie_art = tracks` ließe die Kopie im Store unsichtbar werden (Dauerschleife beim Bauen).
Eine alte Box würde bei einer Ordner-Kopie das Original der Folge nicht mehr holen. Für alle Punkte gibt es einen kleinen, rückwärtskompatiblen Weg (siehe Vorschläge).

Zählung: **4 hoch, 6 mittel, 4 niedrig.**

---

## Befunde

### GH-1 (hoch): Das Folgen-Objekt kennt keine Größe je Track, und `_ist_kandidat` darf nicht auf die Platte

- Das Folgen-Objekt hat nur `tracks` (Zahl) und `groesse_bytes` (Summe): `HA/media.py:795-808`. `stat_folge` (`media.py:329-345`) stat't jeden Track, wirft die Einzelgrößen
  aber in `groesse += …` weg. Die Namen der Tracks (für „alle mp3“) stehen gar nicht im Objekt.
- `_ist_kandidat` (`HA/boxkopie.py:762-777`) ist ausdrücklich „nur Speicher und Store“ und läuft in der Event-Loop (`_einreihen_wenn_noetig`, `auswahl_geaendert`,
  `boxkopie.py:782`). Es darf also nicht selbst `scandir`/`stat` machen.
- Der Entwurf sagt „prüfen, ob vorhanden; sonst beim Bestandslauf aus `stat` ergänzen“ (6.1). Beim Bestandslauf aus `stat` ergänzen wäre genau der verbotene Plattenzugriff.

**Vorschlag:** `stat_folge` liefert zusätzlich `max_track_bytes` und `nur_mp3` (beides fällt im selben Durchlauf ab, kein zusätzlicher Zugriff) und `quell_sig` (siehe GH-2).
Diese Werte bleiben **intern** im `platte`-Tupel und in `SerieInfo`, sie kommen **nicht** ins `serie/get`-Objekt. Der Eintrag „Folgen-Objekt mit Größe je Track“ in Abschnitt 7
(`ha-websocket-v1.md`) entfällt damit. Achtung: `stat_folge` wird an mehreren Stellen als 4er-Tupel entpackt (`media.py:783`, `scanne_serien` 376-390, Tests); besser ein kleines
`NamedTuple`. „Alle Audio-Tracks mp3“ ist `all(endung == "mp3")` über `tracks_in_ordner`; die Endung `.mp3` sagt noch nichts über den Inhalt (der Bau prüft das weiter, `kein_mp3`).

### GH-2 (hoch): `quelle` als Liste bricht HA an mindestens zehn Stellen; „veraltet“ und „wiedergefunden“ vergleichen heute `stat` **einer** Datei

`quelle` ist überall ein flaches Objekt `{bytes, mtime_ns, dauer_s}`:

| Stelle | Was dort passiert |
|---|---|
| `HA/boxkopie_plan.py:466` (`baue_stuecke`) | schreibt `quelle` als Objekt |
| `HA/boxkopie_plan.py:490-492` (`pruefe_stuecke`) | verlangt `isinstance(q, dict)` mit `bytes`, `mtime_ns`, `dauer_s` |
| `B/kopie.py:88-89` (`parse_stuecke`) | dasselbe auf der Box; sonst gilt die Kopie als nicht vorhanden |
| `HA/boxkopie.py:446-448` (`lege_ab`) | `stat != (q["bytes"], q["mtime_ns"])` gegen `stat` **einer** Datei, sonst `VERALTET` |
| `HA/boxkopie.py:630-640` (`_pruefe_serie`, `passt`) und `_merke_fertig` (:664-677) | „wiedergefunden“ über `doc["quelle"]["bytes"]`, `["mtime_ns"]`, `["dauer_s"]` |
| `HA/boxkopie.py:816-824` (`_nach_pruefung`) | Store-`quelle` gegen `_statistik(p / f)` |
| `HA/boxkopie.py:945` (`_ist_endgueltig`), `BauErgebnis.quelle` (:171) | Vergleich `(bytes, mtime_ns)` |
| `HA/medieninfo.py:229-233` (`boxkopie()`) | Store-Eintrag gilt nur mit ganzzahligen `quelle.bytes` und `quelle.mtime_ns`, sonst `None` |
| `HA/medieninfo.py:255-256` (`setze_boxkopie`) | `vorher["quelle"] == quelle` |

Dazu das eigentliche Problem: `_statistik` (`boxkopie.py:166-171`) liefert für einen **Ordner** Größe und mtime des Verzeichniseintrags, nicht des Inhalts.
Ersetzt man einen Track im Ordner, ändert sich die Ordner-mtime je nach Dateisystem und SMB-Stack nicht zuverlässig. Umgekehrt ändert sich die Ordner-mtime beim
Wiederherstellen aus dem Papierkorb (Umbenennen des Ordners), obwohl alle Tracks gleich sind. „Veraltet“ und „wiedergefunden“ wären für Ordner-Folgen also falsch.
Das widerspricht auch P44 in `schneller-start.md` 4.4 („kein eigener Signatur-Speicher“): Für Ordner braucht es eine Signatur.

**Vorschlag:** `quelle` bleibt in `stuecke.json` und im Store ein **Objekt** mit den bisherigen Feldern als Aggregat (`bytes` = Summe, `mtime_ns` = größte mtime,
`dauer_s` = Summe) und bekommt zusätzlich `tracks` (Liste je Track: `datei`, `bytes`, `mtime_ns`, `dauer_s`). Verglichen wird eine Signatur `sorted((name, bytes, mtime_ns))`
(Form wie `pruefung_signatur`, `media.py:366-373`). Die Signatur kommt aus dem `stat_folge`-Durchlauf, der bei jedem `medien/pruefen` ohnehin jeden Track stat't:
Dann ist „veraltet“ ein Vergleich im Speicher (kein zusätzlicher NAS-Zugriff alle 10 min; sonst kommen bei 400 Ordner-Folgen mit je etwa 20 Tracks etwa 8000 zusätzliche `stat` je Prüfung dazu).
`lege_ab` prüft kurz vor dem Ablegen dieselbe Signatur. Der Store-Eintrag behält `bytes` und `mtime_ns` als Aggregat, damit `medieninfo.boxkopie()` unverändert gültig bleibt.

### GH-3 (hoch): `stuecke.json` v2 ändert die Bedeutung von `start_s` und fällt durch beide Prüfungen

- Der Entwurf setzt `start_s` bei v2 „im Quell-Track gemessen“ (6.2). Heute **muss** `start_s[i] = start_s[i-1] + dauer_s[i-1]` gelten (±0,5 s): `HA/boxkopie_plan.py:519-520`,
  `B/kopie.py:109-112`; das erste Stück hat `start_s = 0`. Beim ersten Stück von Track 2 wäre `start_s = 0` statt Summe: Beide Prüfungen lehnen die Datei ab (`unplausibel` in HA, „keine Kopie“ auf der Box).
- Dahinter hängt Code, der `start_s` als **kumulativ** liest: `Stuecke.gesamt_s` (`B/kopie.py:51-53`, Folgendauer für „Gehört“, `folge_dauer_s`), `stueck_am_zeiger`, `original_position` (`kopie.py:193-226`).
  Die Bedeutung eines vorhandenen Feldnamens still zu ändern ist die schlechteste Art von Vertragsänderung.
- `v` auf 2 anzuheben sperrt zudem jede Box ohne den neuen Leser aus, auch für **Einzeldateien**: `parse_stuecke` verlangt `v == 1` (`B/kopie.py:83`). Der Entwurf schreibt v2 „für alle neuen Kopien“ (6.2).
  Das Einspielen der neuen HA-Version vor der neuen Box-Software ließe alle Einzeldatei-Kopien auf der alten Box stumm ausfallen (Rückfall aufs Original, aber der Filter siehe GH-4).

**Vorschlag:** `v` bleibt **1**, alles Neue ist **additiv** und optional:
`start_s` bleibt kumulativ über die ganze Folge; neu `stuecke[].quell_track` (Index) und `stuecke[].quell_start_s` (Position im Quell-Track); `quelle.tracks` (GH-2); `kopie_art = tracks`.
Einzeldatei-Kopien bleiben byte-gleich zu heute. Eine alte Box lehnt `kopie_art = tracks` sauber ab (`B/kopie.py:22`, `KOPIE_ARTEN`). Der Übertrag in 6.4 rechnet dann mit `quell_start_s`
statt mit dem umgedeuteten `start_s`. `pruefe_stuecke` bekommt eine zusätzliche Regel: `quell_track` monoton, nicht größer als `len(quelle.tracks) - 1`, `quell_start_s` je Quell-Track bei 0 beginnend und fortlaufend.

### GH-4 (hoch): Eine Box ohne Ordner-Kopie verliert beim neuen HA das Original der Folge

- Der Filter der Box nimmt für jede Folge in `kopien`, deren `stuecke.json` in der Quellenliste steht, das **Original aus** (`- /<ordner>/<folge>`, `B/auswahl.py:777-794`, `kopie_regeln`).
  „Aktiv“ heißt dort nur: Datei vorhanden (`B/kopie.py:183-187`), nicht: gültig.
- Eine Box mit dem heutigen Stand (Schneller Start, aber ohne Ordner-Kopie) bekäme Ordner-Folgen in `kopien`, holt `.box/<folge>/`, kann aber `stuecke.json` nicht lesen (`kopie_art` unbekannt, `B/library.py:410` liest Kopien nie für Ordner-Folgen). Das Original ist ausgeschlossen. Ergebnis: Die Folge ist auf der Box weder als Original noch als Kopie spielbar, und der Platzplan kann das lokale Original löschen.
- Der Entwurf kennt nur die bestehende Fähigkeit `boxkopie` (7: `mqtt-v1.md` 3.3 bekommt nur `folge.quell_track`). `darf_neu_anlegen` (`HA/boxkopie.py:617-621`) prüft nur `boxen_mit("boxkopie")`.

**Vorschlag:** neuer Wert in `box_faehig`, zum Beispiel `boxkopie_tracks`. HA nimmt Ordner-Folgen nur dann in `kopien` auf (und baut sie), wenn die Box ihn meldet. In Abschnitt 7 bei `mqtt-v1.md` 3.3 ergänzen und in 10 die Reihenfolge festlegen (P3 Box vor oder mit P2). Auch ohne Fähigkeitsflag sollte die Box eine `stuecke.json` mit unbekannter `kopie_art` **nicht** als „aktiv“ zählen (Härtung in `aktive_kopien`); das gehört in den Box-Review.

### GH-5 (mittel): Hart verdrahtete `kopie_art`-Listen: ein Wert `tracks` ließe die Kopie im Store verschwinden

- `HA/medieninfo.py:234`: `roh.get("kopie_art") in ("kapitel", "abschnitte")`, sonst gibt `boxkopie()` `None` zurück. `boxkopie_plan.py:488` (Prüfung), `B/kopie.py:22`.
- Folge: Nach `_merke_ergebnis` (`boxkopie.py:1007-1019`) wäre der Eintrag ungültig. `kopien_von` (`:733-741`) liefert nichts, `_einreihen_wenn_noetig` (`:1087-1099`) sieht „kein Store-Eintrag“ und baut bei der nächsten Rechnung der Auswahl **dieselbe Folge noch einmal** (Dauerschleife, 20 bis 40 h Last).
- Nicht in Abschnitt 7: `data-model.md` 5a (Zeile `boxkopie`, Zeile 922) und `ha-websocket-v1.md` 14.2 (Folge-Objekt, `kopie_art "kapitel"|"abschnitte"`, Zeile 3148) müssen `tracks` nennen.

**Vorschlag:** in P2 eine Konstante `KOPIE_ARTEN` an einer Stelle (`boxkopie_plan.py`), `medieninfo.py` importiert sie; ein Test „Store-Eintrag mit `tracks` bleibt gültig“. Verträge 5a und 14.2 in Abschnitt 7 aufnehmen.

### GH-6 (mittel): BoxAuftrag, Bau-Pipeline und `plane_schnitte` sind für **eine** Datei geschrieben

Der Entwurf nennt den Mehraufwand nur als „Schnitte je Track“. Konkret ändert sich:

- `BoxAuftrag` (`boxkopie.py:200-213`): `quelle: Path`, `groesse: int`. Für Ordner-Folgen eine Liste von Tracks (Pfad, Größe) und der Ordner. `groesse` geht in `schlange_zaehler` (`hello.grenzen.boxkopie_schlange.bytes`) und in die Fehlerergebnisse ein.
- `baue_kopie` (`:312-445`): ein `ffprobe`, eine CBR/VBR-Prüfung, ein `silencedetect`, **ein** ffmpeg-`segment`-Lauf, eine Plausibilität gegen **eine** Dauer. Für Ordner-Folgen eine Schleife je Track mit eigener Schnittliste, danach globale Nummerierung (`001.mp3`… über alle Tracks; ffmpeg schreibt je Lauf ab `000`, also umbenennen) und Vierstellig-Regel ab 1000 Stücken über die ganze Folge.
- **Plausibilität je Track** (Summe der Dauern gegen Quell-Dauer ±2 s, `boxkopie_plan.py:539`) und nicht über die Folge. Bei einer Summe über 50 Tracks würde eine Toleranz von 2 s Abweichungen je Track verdecken.
- `plane_schnitte(dauer_s, kapitel, pausen, kodieren)` (`boxkopie_plan.py:309`) kennt keinen „ersten Track der Folge“: `teile_bereich(…, erster=True)` setzt die 2-min-Marke immer. Für „erstes Stück der **ganzen Folge** etwa 2 min, die weiteren etwa 5 min“ (6.2) braucht es einen Parameter `erster_der_folge`. ID3-Kapitel in einzelnen Tracks (`kapitel`) sind bei `tracks` abzuschalten, sonst entstehen `kapitel`-Nummern je Track und `pruefe_stuecke` verlangt `kopie_art = kapitel` (`boxkopie_plan.py:523-530`).
- Lautheit: ReplayGain-Tags **je Track** aus dem jeweiligen Original (nicht eine Folge-weite Gain-Zahl).
- Zeitgrenzen (`_zeitgrenze`, Sockel 1800 s je Prozess) und `DAUER_DECKEL_S` (48 h) sind je Prozess bzw. je Folge-Summe zu rechnen. Der Deckel gilt dann für die Summe der Dauern.
- Plattenprüfung `dateien.freier_platz(...) < geschaetzt * 1.2` (`:376-378`): die Schätzung ist die Summe über alle Tracks.

**Vorschlag:** In P2 einen eigenen Auftrags-Typ `OrdnerAuftrag` oder `BoxAuftrag.tracks: list[TrackQuelle]` (Einzeldatei = Liste mit einem Eintrag) und `baue_kopie` als Schleife über `_baue_track(...)`, damit der Einzeldatei-Pfad unverändert bleibt. Tests dazu in 8 ergänzen (Nummerierung über Tracks, 1000er-Grenze, Plausibilität je Track).

### GH-7 (mittel): „Eine Bitrate für die ganze Folge“ (6.2, R7) ist nicht nötig und teuer

- `kbit` in `stuecke.json` ist nur Beschreibung und Grundlage der Größenprüfung (`plausibel`, `boxkopie_plan.py:543-547`). Die Box liest es nicht für das Spielen (`B/kopie.py:91-93`, nur Typprüfung).
- Der Entwurf zwingt alle Stücke auf **eine** Entscheidung: Liegt auch nur ein Track über 160 kbit/s oder ist VBR, wird die **ganze** Folge neu kodiert (`kbit_fuer`, `boxkopie_plan.py:344`), also auch Tracks, die schon 128 kbit/s CBR sind (Verlust durch Neu-Kodieren, bis zu etwa 4-mal längere Bauzeit). Ein einziges Mono-Stück (64 kbit/s, HA8.6) ist ein Sonderfall, den das Schema `kbit` (eine Zahl) nicht darstellt.
- Ein einziger Track ohne `libmp3lame`-Möglichkeit (`vbr_ohne_lame`) oder mit falscher Endung (`kein_mp3`) lässt die **ganze** Folge als `fehler` enden. Bei einem Album mit 20 Tracks ist das ein großer Hebel für einen kleinen Defekt.

**Vorschlag:** Entscheidung **je Track** (`kbit_fuer` je Track, Copy-Zweig je Track); `kbit` in der Datei: Zahl, wenn alle neu kodiert wurden und gleich sind, sonst `null`; die Größenprüfung je Stück mit der Bitrate dieses Stücks. Für `kein_mp3` und `vbr_ohne_lame` bei einem Track: Folge als Ganzes ohne Kopie (wie bisher), aber das als bekannten Grund in 6.1 aufschreiben.

### GH-8 (mittel): Schätzungen (Platz, Bauzeit) sind nicht gemessen, und 10 MB bringt fast 1,7-mal mehr Folgen als 15 MB

- F1b: 403 Ordner-Folgen mit mindestens einem Track ab 10 MB, gegenüber 242 ab 15 MB (`concepts_brief.md`). Die Größe dieser 403 Folgen steht nirgends. Der Wert „etwa 70 MB je Folge bei 128 kbit/s“ entspricht 73 min Spielzeit; ein Sams-/Ostwind-Album hat oft 30 bis 60 min.
- Bauzeit: „1,5 min je 30 min Hörspiel“ ist aus **einer** Einzeldatei mit **einem** ffmpeg-Lauf gemessen (Abnahme S3). Hier kommen je Track `ffprobe`, bei VBR/ohne Kopf ein vollständiges Dekodieren (`messe_dekodiert`, `boxkopie.py:263-275`), im Copy-Zweig ein Dekodieren **je Stück** (`:421-423`) und Lesen über SMB hinzu. Die Spanne „20 bis 40 h“ passt nicht zur eigenen Rechnung (403 Folgen mal 1,5 bis 4,5 min ergibt 10 bis 30 h).
- Kontingent: Bei 128 kbit/s sind es etwa 58 MB je Stunde. Der Copy-Zweig (CBR bis 160 kbit/s, `BOXKOPIE_NUR_SCHNEIDEN_KBIT`) kann **größer** werden als 128 kbit/s, also bis zum 1,25-fachen. 28 GB bis 35 GB plus 6 GB Einzeldateien liegt unter 60 GB, aber knapp über 30 GB und damit ohne die Erhöhung nicht machbar. Wichtiger: `kontingent` wirkt erst **vor** dem Bau (`boxkopie.py:1049`, `>=`), und bei Erreichen laufen alle weiteren Folgen in `fehler`/6-h-Wiederholung (`_plane_wiederholen`).
- Auch das Aufräumen: `serie_weg` (`:1347-1354`) nimmt die Store-Einträge heraus, und die Kopien liegen weiter 30 Tage im Papierkorb auf dem NAS (`PAPIERKORB_TAGE`, `const.py:95`), zählen aber nicht mehr im Kontingent. Mit 60 GB Kopien relevant.

**Vorschlag:** Vor der Freigabe zwei Zahlen **messen** statt schätzen: (a) Summe der `dauer_s` aller 403 + 90 Kandidaten (steht in der Medieninfo von HA; mal 16 KB/s ergibt den Platz bei 128 kbit/s), (b) ein Probebau einer Ordner-Folge mit 20 Tracks am HA-Rechner. Dann Kontingent und Bauzeit festlegen. Im Entwurf als offene Messung F3 führen. Optional: Kontingent nur als Warnschwelle, Bauzeit je Folge im Technik-Zähler zeigen.

### GH-9 (mittel): Abschnitt 7 (Vertragsliste) ist unvollständig

Fehlt oder ist ungenau:

1. `mqtt-v1.md` 3.3 `box_faehig`: neuer Wert (GH-4). Und: Die Zeile 3.3 Zeile 190 (`folge.track`) braucht kein `quell_track` (siehe GH-12).
2. `ha-websocket-v1.md`: (a) Konstantentabelle Zeile 3263 (`BOXKOPIE_AB_BYTES` „20 MB: … **genau einer** mp3-Datei“ → neue Regel, 10 MB, auch Ordner), (b) 3264 (`BOXKOPIE_KONTINGENT_BYTES` 30 GB), (c) 14.2 Folge-Objekt (Zeile 3148): Aufzählung von `kopie_art`, der Satz „fehlt bei Folgen, die keine lange Einzeldatei sind“ und die Anzeigebeispiele, (d) 14.7/14.8 (Zeile 3198: „Medieninfo einer langen Einzeldatei“), (e) `hello.grenzen.boxkopie_schlange` („Größe ihrer Quellen“: Summe der Tracks), (f) Befehl 45 mit `kopie: "box"` (Zeile 1538) bleibt, aber der Wortlaut „Folge“ meint auch Ordner-Folgen.
3. `data-model.md`: 5 (`stuecke.json`), 5a (Zeile 922), und **9** (Papierkorb-Größe mit `.box`, Zeile 1106). Zeile 619 (`resume.json` „ändert sich nicht“) widerspricht dem neuen Feld `fassung` ausdrücklich und muss mit geändert werden. 5 Zeile 352 („nur für Ordner-Folgen … nicht für Box-Kopien“) beschreibt `var/teilfolgen.json` und gilt für Ordner-Kopien neu.
4. `docs/betrieb/box-kopien.md` (Betriebsregel, im `mqtt-v1.md`-Kopf genannt) und `docs/protocol/core-interface.md` 3.8: im Entwurf nur teilweise.
5. Frontend: `texte.js:1066` (Zeile „unter einer langen Einzeldatei“, „Stück“/„Datei“ im Zähler) und Technik-Satz (`boxkopien_schlange`: „Dateien“); keine Logik, nur Wortlaut. Die Zeile erscheint für Ordner-Folgen automatisch (sie hängt am Feld `boxkopie`, `serie.js:964-977`; `kopie_art` wird dort nicht gelesen).

### GH-10 (mittel): `folge_weg`, `serie_weg`, `anstossen`, Papierkorb: im Entwurf nicht ausdrücklich behandelt

Die Auslöser arbeiten alle über den **Folgennamen** und gelten damit auch für Ordner-Folgen (`media.py:1447`, `1492`, `1559`, `1578`, `1650`, `1722`, `1855`, `1886`; `neu_einsortieren.py:428-452`). Das ist richtig und sollte in 6.6 so stehen. Zu klären/zu testen:

- **Wiederherstellen aus dem Papierkorb** (`anstossen`, `media.py:1855`): Für Ordner-Folgen heute `_statistik(Ordner)`, siehe GH-2. Mit der Signatur kein Problem, aber ein Test „Ordner-Folge löschen, wiederherstellen, Kopie wird wiedergefunden, nicht neu gebaut“ gehört in 8.
- **Einsortieren neuer Ordner-Folgen** (`eingang.py:1332`, `neu_einsortiert`): Läuft, nachdem die Folge im Cache steht; die neuen Cache-Felder aus GH-1 müssen dann schon da sein. Ein Test mit einer Ordner-Folge, die während des Einsortierens noch wächst (Track wird nachgeliefert), fehlt.
- **`lese_kopie`** (`boxkopie.py:497-509`) prüft **jedes** Stück per `stat`; `lese_befund` läuft für alle Kandidaten bei jedem Bestandslauf, jedem Anstoß und jedem 6-h-Lauf. Bei 400 Ordner-Kopien mit je 50 bis 100 Stücken sind das 20 000 bis 40 000 Aufrufe über SMB je Lauf. Ein Verzeichnis-`scandir` je Kopie statt Einzel-`stat` reicht.
- **Papierkorb für Folgen** (`media.py:1435-1450`): `folge_weg` löscht `.box/<folge>/` erst nach der Frist; die Ordner-Folge selbst geht sofort. Passt. Papierkorb-Größe eines **Serien**-Eintrags rechnet `.box` mit (`media.py:446-451`), bei Ordner-Kopien also bis zu mehrere GB mehr je Serie (siehe GH-8).

### GH-11 (niedrig): E1: Begründung der 10-MB-Grenze mischt zwei Zahlen

- Die 13,5 s von Fall A (Abnahme S3, Versuch 3) enthalten rund 4 s Wartezeit, weil der laufende Ziel-Lauf der Vorgängerserie erst abbrechen musste (`ziel wartet_auf_auswahl`, Konfiguration 24,4 s, Ziel-Phase 28,5 s; `docs/egm/schneller-start/abnahme_s3.md` Schritt 5). Die Ziel-Phase selbst brauchte 9,5 s. Messung F4 (Fall A 4,6 s, mit Abfrage und Teilladen etwa 8 s, `schneller-start.md` 5.5) ist die sauberere Grundlage. Mit etwa 8 s fest wären auch 15 MB (etwa 28 s) knapp unter 30 s; 10 MB ist dann reine Reserve und trotzdem vertretbar. Die Grenze selbst ist nicht falsch, nur die Herleitung („10 s fest“) sollte F4 nennen.
- Die Rechnung „Ordner-Folge ohne Kopie, alle Tracks unter 10 MB: etwa 24 s“ (5.5) enthält kein Z0 (`--list-only` der Ordner-Folge, etwa 1,6 s plus Abfrage; bei Kopien entfällt es, P22) und nicht das Polster (zwei Folgetracks einzeln, W1 5.2). Schätzung eher 27 bis 30 s im ungünstigen Fall; dann ist 10 MB eher eine knappe als eine reichliche Grenze für Ordner-Folgen ohne Kopie, vor allem mit 45 s Polster. Das ist ein Argument für eine **Messung** in der Abnahme (Ordner-Folge mit Start-Track 9,9 MB), nicht für eine andere Zahl.

### GH-12 (niedrig): `status.folge.quell_track` und `fassung` haben in HA keinen Leser

- HA liest `status.folge.track` an keiner Stelle (`HA/mqtt.py`, `gehoert.py`, `hoerstelle.py`, Frontend: kein Treffer; `schneller-start.md` 5.7: „HA zeigt den Track bei Einzeldateien nicht an“). Der Satz in 6.7 „HA zeigt diesen an, wenn vorhanden“ beschreibt also kein bestehendes Verhalten, und ein Vertragsfeld ohne Leser lohnt nicht. **Vorschlag:** 6.7 und den Eintrag in Abschnitt 7 streichen, `folge.track` bleibt die Stücknummer (Tobias entscheidet).
- Zu R5: „Vertrag mit vielen Lesern (HA „Gehört“, Hörstellen)“ stimmt nicht. `resume.json` ist ein reiner Box-Speicher (`hoerstelle.py:10`: „Die Hörstelle der Box (`resume.json`) ist ein anderes System und wird hier nie berührt“; sonst liest HA ihn nicht). Das Feld `fassung` betrifft nur die Box, nicht HA. Dort ist die Wahl frei und gehört in den Box-Review.
- „Gehört“: `folge_dauer_s` kommt von der Box (`gehoert.py:169-173`, Obergrenze `FOLGE_DAUER_MAX_S`). Bei Ordner-Kopien muss die Box die **Summe der Stücke** melden; bei `kbit: null` mit wechselnder Bitrate kann sie `None` sein (BX17). HA nimmt dann die Medieninfo des Originals. Kein Vertragsbruch, aber als Test aufnehmen („Gehört“-Zeile einer Ordner-Folge mit Kopie, Dauer plausibel).

### GH-13 (niedrig): Rest-Kleinigkeiten HA

- `quelle.dauer_s` der Aggregate (GH-2): `_merke_fertig` schreibt `dauer_s` in den Store (`boxkopie.py:675`); für Ordner die Summe der Track-Dauern.
- `NAME_ZU_LANG` (`boxkopie.py:306-309`): Ordnernamen von Ordner-Folgen sind oft länger als Dateinamen (Albumtitel); Prüfung gilt weiter, und die Folge bekommt dann keine Kopie. Anzahl im Bestand mitzählen.
- Der Technik-Zähler `boxkopie_schlange.dateien` zählt Aufträge, nicht Dateien. Mit Ordner-Aufträgen (je Folge viele Dateien) ist das irreführend; Wortlaut („Folgen“) in `texte.js` prüfen.
- `kopien_buendeln` (15-min-Takt für den Bestand, `boxkopie_plan.py:573-617`): 400 Ordner-Kopien über einen Bauzeitraum von Tagen heißen bis zu mehrere hundert Revisionen der Auswahl. Das Bündeln begrenzt auf eine je 15 min; trotzdem ist das jedes Mal eine volle Revision mit Filterneubau auf der Box. Beobachten, nicht ändern.

### GH-14 (niedrig): Widerspruch zu Rev. 3.2 von Schneller Start

Der Entwurf nennt die Änderungen in `schneller-start.md` (Rev. 4), aber folgende Festlegungen werden im Entwurf stillschweigend verändert und sollten dort namentlich auftauchen:

- **P44** („kein eigener Signatur-Speicher“, 4.4): siehe GH-2.
- **P24/P48** (Rückweg „sagt allein `kopie_art`, welche Fassung gilt“, 5.6 Punkt 5) und **P36** (Rücksprung bleibt im Stück): Der Entwurf ersetzt die Erkennung durch `fassung` (6.4); der Rücksprung in 6.4 ist nicht erwähnt (am Track-Anfang = Stück-Anfang bei bisher 0 begrenzt; bei Ordner-Kopien liegt ein Track mitten in der Kopie, der Rücksprung bleibt am Stück, nicht am Quell-Track).
- **P26** (Kapitel-Stücke zählen für die Knöpfe als ein Kapitel) wird für `tracks` auf „Quell-Track“ übertragen (6.5); dazu fehlt die Regel für „zurück unter 3 s“ und `abschnitt_auto` (nur Box).
- **P21** (Voraussetzungen nur fürs Neu-Anlegen): `boxkopie_tracks` aus GH-4 gehört in dieselbe Regel (Voraussetzung nur fürs Neu-Anlegen, nie fürs Entfernen).

---

## Geprüft und richtig

- **Kontext von `.box/`:** HA liest Punkt-Ordner nie als Folge (`schneller-start.md` 3, geprüft); `.box/<ordnername>/` kollidiert nicht mit anderen Namen. `raeume_serie_auf` (`boxkopie.py:517-536`) lässt einen Eintrag, dessen Name genau eine bestehende Folge ist, immer stehen; das gilt für Ordner-Folgen gleich.
- **Auslöser nach Name** (`folge_weg`, `serie_weg`, `serie_box_entfernen`, `anstossen`, `neu_erzeugen`): arbeiten alle mit dem Folgennamen, nicht mit der Datei. Für Ordner-Folgen bleibt das unverändert gültig; der Ablauf „zuerst aus `kopien`, 10 s nach dem Veröffentlichen löschen“ (`boxkopie.py:1300-1318`, `1320-1337`) trägt.
- **Sortierung:** HA und Box sortieren Tracks mit demselben natürlichen Schlüssel (`HA/namen.py:176`, `B/library.py:132-133`, `dauer.py:77`), `quell_track` als Index in der natürlich sortierten Track-Liste ist also auf beiden Seiten gleich definierbar. Die Auswahl der Audio-Dateien (`ist_audio`, `dateien.py:141-143`) ist ebenfalls gemeinsam.
- **`kopien` im Vertrag** (`mqtt-v1.md` 3.9): Prüfregel „Dateinamen“, Teilmenge von `folgen`, `bytes` mit „Stücke plus 4096 je Stück plus `stuecke.json`“ (`boxkopie_plan.py:553-560`), Bündeln nur fürs Hinzufügen: tragen auch für Ordner-Namen, keine Vertragsänderung nötig außer dem Text.
- **Größe in der Auswahl:** Ordner-Folgen rechnen heute `groesse + tracks * 4096` (`auswahl.py:640`); mit Kopie ersetzt `kopie_groesse_fuer_auswahl` diesen Wert, wie bei Einzeldateien.
- **Dateinamen der Stücke:** Eine globale Nummerierung `001.mp3` … passt zur Box-Prüfung (`datei == f"{i:0{breite}d}.mp3"`, `B/kopie.py:103`); 4-stellig ab 1000 Stücken ist auch bei langen Ordner-Folgen (etwa 50 Tracks mit je 2 bis 3 Stücken) selten.
- **`MAX_STUECKE_BYTES` = 2 MiB** (`B/kopie.py:26`) reicht auch für `quelle.tracks` mit 200 Einträgen.
- **Grenze 10 MB als Konstante:** `BOXKOPIE_AB_BYTES` wird nur in `_ist_kandidat` und im Vertrag (Zeile 3263) benutzt; eine Änderung ist ein Einzeiler. Die Frontend-Zeile hängt am Feld `boxkopie`, nicht an der Grenze.
- **E5 (Polster nur in der Sitzung)** berührt HA nicht. Die Wahl, Sync und HA nicht anzufassen, stimmt für Teil A und C.
- **E3 (ganze Folge kopieren)** vermeidet gemischte Quellen. Der Brief hatte versprochen, den Weg „nur große Tracks teilen“ zu **rechnen** (`concepts_brief.md`, nach F1b); der Entwurf begründet nur mit dem Aufwand. Das ist nachvollziehbar, aber unbelegt (siehe GH-8, Messung (a) liefert die Zahl gleich mit: Summe nur der großen Tracks gegen die ganze Folge).
