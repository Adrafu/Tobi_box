# Start mit Polster, leise Lücken und Box-Kopie für alle großen Folgen: Entwurf

Rev. 1 (09.12.) · Status: **Entwurf, bereit für die Goldfisch-Reviews** · EGM-Schritt 2

Grundlage: `concepts_brief.md` (Entscheidungen A und C, Q1 bis Q5 von Tobias, Messung F1 und F1b), `fakten.md` (Bestand mit Datei:Zeile).
Ändert: `docs/designs/spielen-waehrend-sync.md` (W1, Rev. 5 → 6) und `docs/designs/schneller-start.md` (Rev. 3.2 → 4).
Bezüge: `docs/designs/ohne-ueberraschung.md`, `docs/designs/auswahl-je-box.md`, `docs/protocol/core-interface.md`, `docs/protocol/mqtt-v1.md`, `docs/data-model.md`.

## 1. Ziel und Grenzen

**Ziel:**

1. **Jede** Folge startet über den Handy-Hotspot **unter 30 s** nach dem Auflegen (bzw. nach dem Speichern der Zuordnung), auch Ordner-Folgen mit großen Tracks
   (S3-B10). Zuhause unter 10 s.
2. Die Box startet erst, wenn **45 s Spielzeit ohne Lücke** da sind (C, Q1), damit sie nicht kurz nach dem Start schon wieder warten muss (S3-B11).
3. Eine kurze Lücke mitten in der Folge bleibt **still**: Die ersten **5 s** Warten bemerkt man nicht. Erst danach kommen der Ton `holen` und der Ring „lädt“ (A, Q5).
4. Nach einer Lücke über 5 s spielt die Box erst weiter, wenn wieder **45 s** da sind (Q2).

**Nicht Ziel:** Streamen vom NAS. Andere Formate als mp3 (bleiben ohne Box-Kopie, wie in Schneller Start). Netze langsamer als etwa 0,7 MiB/s.
Änderungen an Auswahl, „Gehört“ oder HA-Oberfläche.

## 2. Entscheidungen

### Von Tobias (09.12.)

| Nr. | Entscheidung |
|---|---|
| A | Lücke mitten in der Folge: erst still warten, Ton `holen` erst nach einer Frist (Q5: **5 s**) |
| C | Start erst mit Polster, nicht nach dem ersten Track (Q1: **45 s**) |
| Q2 | Nach einer Lücke über 5 s wieder mit Polster weiter |
| Q3 | Ordner-Folgen mit großen Tracks bekommen ebenfalls eine **Box-Kopie**. „Darf ruhig mehr geteilt werden, das läuft nur einmal durch.“ |
| Q4 | Grenze für Box-Kopien senken. Tobias: 15 MB, „wenn du meinst, 10 MB ist besser, nehmen wir das“ → PL-Festlegung E1 |

### Festlegungen der Projektleitung (PL, 09.12.)

- **E1 Grenze 10 MB** (`BOXKOPIE_AB_BYTES = 10 * 1000**2`). Begründung: Fall A brauchte in der Abnahme S3 13,5 s für ein Stück von etwa 2 MB, also etwa
  10 s fest (Konfiguration, Auswahl, Ziel-Phase, Verbindung, Teilladen) plus Übertragung bei etwa 0,7 MiB/s. Ein Track von 15 MB kostet etwa 20 s
  Übertragung, zusammen etwa 30 s, also genau an der Grenze. Mit 10 MB sind es etwa 24 s, mit Reserve.
  Betroffen (F1b): **403 Ordner-Folgen** mit einem Track über 10 MB, dazu die Einzeldateien über 10 MB (heute 89 Kopien ab 20 MB, 90 über 15 MB; die Zahl
  zwischen 10 und 15 MB misst `box/tools/messung_erste_tracks.py`, Erweiterung im Bau).
- **E2 Eine Regel für alle Folgen:** Eine mp3-Folge bekommt eine Box-Kopie, wenn **mindestens ein** Audio-Track **ab 10 MB** groß ist. Eine Einzeldatei ist
  der Sonderfall mit einem Track. Ordner-Folgen mit anderen Formaten als mp3 bleiben ohne Kopie.
- **E3 Die ganze Folge wird kopiert,** nicht nur die großen Tracks. Grund: Eine Folge aus Original und Kopie gemischt bräuchte zwei Quellen für eine Folge in
  Bibliothek, Sync, Platzplan und Löschen. Tobias hat den Mehraufwand ausdrücklich erlaubt (Q3).
- **E4 Stücke halten Track-Grenzen ein:** Jeder Track des Originals wird zu einem oder mehreren Stücken. Kein Stück überspannt eine Track-Grenze. So bleiben
  Zeiger, Knöpfe und „Gehört“ an den Tracks des Originals ausrichtbar.
- **E5 Polster und stille Frist liegen allein in der Sitzung** (Kern). Sync und HA ändern sich dafür nicht.

## 3. Begriffe

| Begriff | Bedeutung |
|---|---|
| **Polster** | Spielzeit ab der Startstelle (Position nach Rücksprung) bis vor den ersten fehlenden Track derselben Folge, aus `Serie.dauern` |
| **Polster erfüllt** | Polster ≥ `POLSTER_S` (45 s) **oder** alle Tracks von der Startstelle bis zum Ende der Folge sind da |
| **stille Frist** | die ersten `STILLE_S` (5 s) eines Wartens mitten in der Folge: kein Ton, kein Ring „lädt“ |
| **laute Lücke** | ein Warten mitten in der Folge, das länger als die stille Frist dauert |
| **Quell-Track** | der Track des Originals, aus dem ein Stück geschnitten ist (Index in der natürlich sortierten Track-Liste) |
| **Ordner-Kopie** | Box-Kopie einer Ordner-Folge (`kopie_art = tracks`, 6.2) |

## 4. Teil A: leise Lücken (Kern)

Heute (W1 7.2, `session.py:1306`): Endet ein gekürztes Stück (`FolgeZuEnde(teil=True)`) oder eine Folge und fehlt das Nächste, während geholt wird, beginnt
sofort das Warten am Ende mit Ton `holen` und Ring „lädt“.

**Neu:**

1. Das Warten am Ende beginnt **ohne Ton**. Die Sitzung setzt `stille_bis = jetzt + STILLE_S`. Solange `jetzt < stille_bis`, liefert `wartet_medien` falsch
   (Ring bleibt, wie er beim Spielen war, `ZustandMelden` unverändert).
2. Kommt der fehlende Track **vor** `stille_bis` (`BibliothekGeladen`), spielt die Box sofort weiter, **ohne** Polster-Prüfung (die Lücke war kurz, Q2 gilt nicht).
3. Ist `stille_bis` erreicht und es wird weiter gewartet (`_medien_takt`): `TonSpielen("holen")` (unter `HOLEN_TON_ABSTAND_S`), `stille_bis = None`,
   Ring „lädt“. Ab hier ist es eine **laute Lücke**: Weiter erst, wenn das Polster ab dem fehlenden Track erfüllt ist (5.3).
4. Gilt für alle Wege ins Warten am Ende: Track fehlt nach `teil`, nächste Folge fehlt (`session.py:1310`, `:1469`) und „Vor“ auf einen fehlenden Track, während
   geholt wird (W1 7.2, Zeile „`spielt`, Vor, nächster Track fehlt, `holen` ist diese Serie“).
5. Was bleibt: Zurück im Warten wie heute; Abheben beendet das Warten (die Frist mit); `ZielHolen(ende)` und das 10-Minuten-Netz wie heute. Kommt
   `ZielHolen(ende)` in der stillen Frist und der Track fehlt weiter, gilt die heutige Zeile (übrige Tracks, sonst Folgenende), ohne Ton.
6. **Pause in der stillen Frist:** Drückt das Kind den Hauptknopf, pausiert die Box wie heute; `stille_bis` wird gelöscht. Nach dem Weiter gilt die normale
   Regel (Track da: spielen; sonst Warten am Ende mit neuer stiller Frist).

**Zustand neu:** `stille_bis: float | None` in `Zustand` (Monotonzeit). Gelöscht von `_auflegen`, `_abgehoben`, `_start`, beim Ton nach Ablauf.

## 5. Teil C: Start mit Polster (Kern)

### 5.1 Polster berechnen

`polster_s(serie, folge, track, position_s) -> float | None`, neu in `pointer.py` (rein, testbar):

- Summe der Dauern der **vorhandenen** Tracks ab `track` bis vor den ersten Track in `fehlende_tracks`, minus `position_s` (Position **nach** Rücksprung,
  wie sie `Abspielen` bekommt).
- Ist ein vorhandener Track ohne Dauer (`None`), zählt er mit **0** (vorsichtig). Fehlt danach nichts mehr bis zum Ende der Folge, ist das Polster trotzdem
  erfüllt (Definition in 3).
- Eine Box-Kopie ist für die Sitzung eine Folge aus Stücken; das Polster zählt dort Stücke. Bei einer Einzeldatei-Folge ohne Kopie (Original unter 10 MB)
  ist die Datei entweder ganz da oder fehlt: Polster erfüllt, sobald sie da ist.

### 5.2 Start am Anfang

Heute startet `_start_nach_warten` (`session.py:838`), sobald der Start-Track da ist (K14).

**Neu (ersetzt K14):** Die Sitzung startet, wenn der Start-Track da ist **und** das Polster erfüllt ist. Das prüft sie bei jedem `BibliothekGeladen` im Warten.
Ist das Polster noch nicht erfüllt, bleibt sie im Warten (Ton und Ring wie heute seit `ZielHolen(laeuft)`; kein zweiter Ton, P6 im Brief).

**Wann das Polster nicht gilt:**
- `holen` ist nicht diese Serie (nichts wird geholt): Die Box spielt, was da ist, wie heute. Sonst würde sie ohne Netz nie starten.
- `ZielHolen(ende)` kommt, während das Polster fehlt: Die Box spielt ab dem Start-Track, was da ist (wie heute nach K14), statt in Stillsein oder Rückfall zu gehen.
  Stillsein bleibt nur, wenn vom Ziel **nichts** Spielbares da ist (`ohne-ueberraschung.md`).
- Die Antwortfrist (5 s) und das Sicherheitsnetz (10 min ohne neue Datei) gelten unverändert.

**Neu auch für teilweise vorhandene Folgen:** Legt das Kind einen Tobie auf, dessen Start-Track da ist, aber das Polster fehlt (Folge halb geholt, zum Beispiel
nach `netz_weg`), gilt das als neue Art „Ziel fehlt“: `polster`. Die Sitzung stellt `SyncBedarf("ziel_fehlt", ziel)` wie bei einem fehlenden Track und wartet.
Kommt nach der Antwortfrist kein `laeuft`, spielt sie, was da ist (kein Stillsein, keine Ansage).

### 5.3 Weiter nach einer lauten Lücke

`_warten_am_ende_bereit` (`session.py:892`) prüft heute nur, ob der Track da ist. **Neu:** Nach einer lauten Lücke (4, Punkt 3) zusätzlich das Polster ab dem
Zeiger (fehlender Track, Position 0). In der stillen Frist nicht (4, Punkt 2).

### 5.4 Ziel-Phase bleibt

Die Ziel-Phase (W1 5.2, Schneller Start 5.5) ändert sich nicht. Sie holt Start-Track und die zwei folgenden einzeln, dann den Rest; bei einer Kopie Stück k und k+1.
Das reicht für 45 s, außer bei sehr kurzen Tracks (F2, etwa 15 Folgen mit erstem Track unter 30 s): Dort kommt das Polster mit dem Schritt „Rest“, der in einem
Aufruf weiterholt. Keine eigene Regel.

### 5.5 Zeitbudget mit Polster (Hotspot, etwa 0,7 MiB/s)

| Fall | Was bis zum Start da sein muss | Schätzung |
|---|---|---|
| Kopie, Fall A | Stück 1 (etwa 2 min, 2 MB) | wie heute, 13,5 s gemessen |
| Kopie, Fall B, Lesezeichen mitten im Stück k | Stück k ab Position; liegt die Position in den letzten 45 s von k, auch k+1 (beide in Aufruf 2) | 8 bis 20 s |
| Ordner-Folge ohne Kopie (alle Tracks unter 10 MB) | Start-Track plus Folge-Tracks bis 45 s | etwa 10 s + höchstens 10 MB Übertragung ≈ 24 s |
| Ordner-Folge mit sehr kurzen Tracks (Ostwind, 9 s je Track) | fünf bis sechs Tracks | etwa 10 s + drei Aufrufe ≈ 15 s |

## 6. Teil Q3/Q4: Box-Kopie für alle großen Folgen

### 6.1 Wer eine Kopie bekommt (HA)

- `_ist_kandidat` (`boxkopie.py:762`): mp3-Folge (Einzeldatei **oder** Ordner, alle Audio-Tracks mp3) mit mindestens einem Track ab `BOXKOPIE_AB_BYTES` (10 MB).
  HA braucht dafür die Größe je Track im Folgen-Objekt (prüfen, ob vorhanden; sonst beim Bestandslauf aus `stat` ergänzen).
- Auslöser und Vorrang wie Schneller Start 4.1 (gebraucht vorn, neu einsortiert, Bestand, veraltet).
- **Kontingent:** 403 Ordner-Folgen mal etwa 70 MB (128 kbit/s) sind grob 28 GB, dazu die Einzeldateien (heute etwa 6 GB). `BOXKOPIE_KONTINGENT_BYTES` von 30 GB
  auf **60 GB**, wenn der freie Platz auf dem NAS es erlaubt (im Review prüfen, Zahl aus dem Bestandslauf).
- **Bauzeit einmalig:** etwa 1,5 min je 30 min Hörspiel. Bei grob 400 Ordner-Folgen von 30 bis 90 min etwa **20 bis 40 h** Hintergrundarbeit, je eine Folge,
  `nice 10`. Gebrauchte Folgen (Tobie zugeordnet) kommen vorn in die Schlange.

### 6.2 Wie die Ordner-Kopie aussieht

Ordner und Namen wie Schneller Start 3: `.box/<folge>/` mit `stuecke.json`, `001.mp3`, `002.mp3` … Der Ordnername ist der Name der Ordner-Folge.

`stuecke.json` **Version 2** (gilt für alle neuen Kopien; Version 1 bleibt lesbar):

```json
{
  "v": 2,
  "kopie_art": "tracks",
  "quelle": [
    { "datei": "01 Teil 1.mp3", "bytes": 52000000, "mtime_ns": 1733400000000000000, "dauer_s": 1301.2 },
    { "datei": "02 Teil 2.mp3", "bytes": 3100000, "mtime_ns": 1733400000000000000, "dauer_s": 77.5 }
  ],
  "kbit": 128,
  "stuecke": [
    { "datei": "001.mp3", "quell_track": 0, "start_s": 0.0,   "dauer_s": 118.4, "bytes": 1894400, "titel": null },
    { "datei": "002.mp3", "quell_track": 0, "start_s": 118.4, "dauer_s": 301.7, "bytes": 4827392, "titel": null },
    { "datei": "005.mp3", "quell_track": 1, "start_s": 0.0,   "dauer_s": 77.5,  "bytes": 1240000, "titel": null }
  ]
}
```

| Feld | Bedeutung (neu oder geändert) |
|---|---|
| `kopie_art` | neu: `tracks` (Ordner-Kopie). `kapitel` und `abschnitte` bleiben für Einzeldateien |
| `quelle` | bei Version 2 eine **Liste**, je Track des Originals in natürlicher Sortierung: Name, Größe, mtime, Dauer. Bei einer Einzeldatei ein Eintrag |
| `stuecke[].quell_track` | Index des Quell-Tracks in `quelle` |
| `stuecke[].start_s` | bei Version 2 **im Quell-Track** gemessen (Summe der gemessenen Dauern der Stücke davor **desselben** Tracks) |

**Schnitte:** Je Quell-Track nach den Regeln von Schneller Start 4.2: Ein Track unter 3 min wird ein Stück. Ein längerer Track wird an Pausen geteilt, das
erste Stück der **ganzen Folge** etwa 2 min, die weiteren etwa 5 min. Neu kodiert (128 kbit/s) oder Copy-Zweig nach derselben Bitraten-Regel, aber **eine**
Entscheidung für die ganze Folge (alle Stücke gleiche Bitrate).

**Veraltet (4.4):** Die Kopie ist veraltet, wenn sich die Liste der Tracks, eine Größe oder eine mtime gegenüber `quelle` ändert.

### 6.3 Box: Bibliothek

- `library.py:410`: Die Kopie gilt auch für Ordner-Folgen. Regel aus Schneller Start 5.3 unverändert: in `kopien` und (vollständig oder Original fehlt lokal).
- Soll-Liste aus `stuecke.json` (wie heute). `var/teilfolgen.json` gilt für die **Original**-Fassung; liest die Bibliothek die Kopie, gilt der Eintrag dort nicht.
- Die Bibliothek merkt sich je Folge zusätzlich `quell_track` je Stück (neues Feld in `Serie`, z. B. `quell_tracks: Mapping[str, tuple[int, ...]]`).

### 6.4 Zeiger und Übertrag (verallgemeinert)

Heute (Schneller Start 5.6) rechnet der Übertrag Sekunden in **einer** Datei. **Neu** rechnet er über (Quell-Track, Position):

- **Original → Kopie:** Zeiger (Track t, Position p) im Original → Stück k = das letzte Stück mit `quell_track == t` und `start_s ≤ p`; Position `p − start_s[k]`.
  Für eine Einzeldatei ist `t = 0` (gleiches Ergebnis wie heute).
- **Kopie → Original (Rückweg, P48):** Stück k, Position q → Track `quell_track[k]`, Position `start_s[k] + q`.
- **Wann:** wie heute beim Laden der Folge (`_uebertragen`) und in der Ziel-Phase (`_ziel_kopie_start`, Fall B). Woran die Sitzung erkennt, in welcher Fassung ein
  Zeiger steht, bleibt `kopie_art` (die Folge spielt als Kopie) und die Grenze „Track-Nummer größer als die Zahl der Tracks im Original“ entfällt als Merkmal:
  **Neu:** Der Zeiger trägt die Fassung ausdrücklich (`fassung: "original" | "kopie"`, additiv in `resume.json`, fehlt = wie heute erkannt). Grund: Bei einer
  Ordner-Folge mit 20 Tracks und einer Kopie mit 30 Stücken ist Track 5 in beiden Fassungen gültig; die heutige Erkennung (Track 0 und Position ab `start_s[1]`)
  reicht nicht.

### 6.5 Knöpfe (Schneller Start 6)

| Kopie-Art | „vor“ | „zurück“ |
|---|---|---|
| `tracks` | nächster **Quell-Track** (alle Stücke mit gleichem `quell_track` sind einer, wie Teile eines Kapitels, P26) | wie heute bei Tracks, je Quell-Track |

Damit verhält sich eine Ordner-Folge mit Kopie für das Kind genau wie ohne Kopie.

### 6.6 Ziel-Phase, Sync, Löschen

- Ziel-Phase Fall A/B (Schneller Start 5.5) unverändert, nur das Start-Stück kommt aus 6.4.
- Filter, Platzplan, „ersetztes Original“ (Art `r`) und „Kopie ohne Eintrag“ gelten **je Folge** wie heute; bei einer Ordner-Folge ist das Original der
  Ordner `<serie>/<folge>/` (Löschen wie heute über `.loeschen-<n>`, Schutz über den MPD-Pfad: kein Track der Folge spielt oder steht in der Warteschlange).
- `kopien` in `mqtt-v1.md` 3.9 nennt weiter Folgennamen; für eine Ordner-Folge ist das der Ordnername.

### 6.7 Was HA von der Box sieht

`status.folge.track` ist bei einer Kopie die Nummer des Stücks. Für Ordner-Folgen zeigt HA heute den Track an (prüfen, wo). **Neu:** Die Box meldet zusätzlich
`folge.quell_track` (additiv, `mqtt-v1.md` 3.3), HA zeigt diesen an, wenn vorhanden.

## 7. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

- **`core-interface.md`:** Sitzungstabelle (Warten am Ende ohne Ton, stille Frist, Start mit Polster, Art `polster`), `Zustand.stille_bis`, `wartet_medien`
  erst nach der stillen Frist; 3.8 `Serie.quell_tracks`, `kopie_art` `tracks`; 6.3 Übertrag über (Quell-Track, Position), Zeiger mit `fassung`; 9 Punkt 16
  (K14 ersetzt).
- **`data-model.md`:** 5 `stuecke.json` Version 2; 3 `resume.json` Feld `fassung` (additiv); 5a Store `boxkopie` (`quelle` als Liste); Abgrenzung `var/teilfolgen.json`.
- **`mqtt-v1.md`:** 3.3 `folge.quell_track` (additiv); 3.9 `kopien` auch für Ordner-Folgen (Text).
- **`ha-websocket-v1.md`:** Grenze 10 MB; Folgen-Objekt mit Größe je Track, falls nötig.
- **`spielen-waehrend-sync.md`:** K14, W1-S4, E7, 7.2, 7.3 (Rev. 6).
- **`schneller-start.md`:** 1 (Grenzen), 2 (Begriffe), 3.1, 4.1 (Kontingent), 4.2, 4.4, 5.3, 5.6, 6 (Rev. 4).

## 8. Tests (Auszug)

- **Kern:** stille Frist (Track kommt nach 2 s: kein Ton, sofort weiter, ohne Polster; nach 6 s: ein Ton bei 5 s, Ring ab 5 s, weiter erst mit 45 s Polster);
  Polster am Start (Start-Track da, Polster 20 s: wartet; nächster Track bringt 50 s: startet; Folge kürzer als 45 s, ganz da: startet); `ZielHolen(ende)` mit
  fehlendem Polster: spielt, was da ist; ohne `holen`: kein Polster; Art `polster` beim Auflegen; Pause in der stillen Frist; Abheben in der stillen Frist.
- **`pointer.polster_s`:** Rücksprung, `None`-Dauer, Lücke direkt nach dem Start-Track, Ende der Folge.
- **Übertrag:** Einzeldatei wie heute; Ordner-Kopie Track t Position p ↔ Stück k (Grenzen − 0,1 s, = , + 0,1 s); Zeiger ohne `fassung` (alte Datei); Rückweg.
- **Knöpfe `tracks`:** vor/zurück über Quell-Tracks, zurück unter 3 s.
- **HA:** Kandidat Ordner-Folge (ein Track 12 MB, Rest klein; alle unter 10 MB; ein Track kein mp3); Schnitte halten Track-Grenzen; `stuecke.json` v2; veraltet
  bei geänderter Track-Liste; Kontingent.
- **Am Pi (Abnahme):** Das Sams und Ostwind über den Hotspot unter 30 s; Lücke unter 5 s still; laute Lücke mit Polster; Ordner-Folge mit Kopie, Lesezeichen in
  Track 3, Übertrag.

## 9. Risiken und offene Punkte

- **R1 Bauzeit und NAS-Last:** 20 bis 40 h einmalig. Der Bestandslauf pausiert schon heute bei Eingang und Prüfung. Offen: ob HA dabei spürbar langsamer wird.
- **R2 Platz auf dem NAS:** Kontingent 60 GB statt 30 GB; freien Platz prüfen.
- **R3 Teilladen gedrosselt** (`TEILLADEN_ABSTAND_S`): Das Polster wird erst beim nächsten Teilladen sichtbar; der Start kann sich um diese Spanne verzögern.
- **R4 Dauer unbekannt** (`None`, VBR ohne Kopf): zählt mit 0, der Start kommt dann erst, wenn die Folge ganz da ist oder genug andere Tracks. Selten.
- **R5 Zeiger mit `fassung`:** neues Feld in einem Vertrag mit vielen Lesern (HA „Gehört“, Hörstellen). Alternative im Review: Fassung aus `kopie_art` und
  Stückzahl ableiten wie heute, nur für `tracks` mit eigener Regel.
- **R6 Einzeldateien zwischen 10 und 20 MB** bekommen neu eine Kopie in Stücken; die meisten sind kurz (unter etwa 10 min). Ein Stück je Datei ist dann richtig.
- **R7 Ordner-Folgen mit gemischter Bitrate:** eine Bitrate für alle Stücke (6.2). Der Copy-Zweig gilt nur, wenn alle Tracks darunter liegen.

## 10. Arbeitspakete (Vorschlag)

- **P0 Verträge** (nach Freigabe; Haiku je Datei, PL prüft).
- **P1 Kern A und C** (Sonnet): `stille_bis`, `polster_s`, Sitzungstabelle, Art `polster`, Tests. Unabhängig von P2 bis P4 einsetzbar.
- **P2 HA Ordner-Kopie** (Sonnet): Kandidat, Schnitte je Track, `stuecke.json` v2, veraltet, Kontingent, Grenze 10 MB.
- **P3 Box Ordner-Kopie** (Sonnet): Bibliothek, `quell_tracks`, Übertrag, Zeiger `fassung`, Knöpfe `tracks`, `status.folge.quell_track`.
- **P4 Abnahme** am Pi mit Tobias (Hotspot und zuhause).

Reihenfolge: P1 zuerst (behebt S3-B11 sofort und macht S3-B10 sichtbar besser für Folgen unter 10 MB), dann P2 und P3 zusammen.
