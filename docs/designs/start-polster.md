# Start mit Polster, leise Lücken und Box-Kopie für alle großen Folgen

Rev. 2 (09.12.) · Status: **angenommen (Tobias, 09.12.); Vertragsänderungen aus Abschnitt 8 freigegeben** · Entstehung und Reviews: `docs/egm/start-polster/`

Grundlage (in `docs/egm/start-polster/`): `concepts_brief.md` (Entscheidungen A und C, Q1 bis Q5, Messung F1 und F1b), `fakten.md` (Bestand mit Datei:Zeile), `resolve.md` (alle Befunde und Festlegungen).
Ändert: `docs/designs/spielen-waehrend-sync.md` (W1, Rev. 5 → 6) und `docs/designs/schneller-start.md` (Rev. 3.2 → 4).
Bezüge: `docs/designs/ohne-ueberraschung.md`, `docs/designs/auswahl-je-box.md`, `docs/protocol/core-interface.md`, `docs/protocol/mqtt-v1.md`, `docs/protocol/ha-websocket-v1.md`, `docs/data-model.md`.

Änderungen gegenüber Rev. 1: Polster nie in Ausgängen des Wartens (GB-1, GB-2); Teilladen ohne Drosselung beim Warten (GB-3); Ring „spielt“ in der stillen Frist (T1); „Vor“ sofort mit Ton (T2); Zeiger immer im Original (T3, kein Feld `fassung`); `stuecke.json` bleibt Version 1 mit Zusatzfeldern (GH-3); Fähigkeit `boxkopie_tracks` (GH-4); Bitrate je Track (GH-7); Messung F3 vor dem Bau (GH-8); `folge.quell_track` entfällt (GH-12).

## 1. Ziel und Grenzen

**Ziel:**

1. **Jede** Folge startet über den Handy-Hotspot **unter 30 s** nach dem Auflegen (bzw. nach dem Speichern der Zuordnung), auch Ordner-Folgen mit großen Tracks (S3-B10). Zuhause unter 10 s.
2. Die Box startet erst, wenn **45 s Spielzeit ohne Lücke** da sind (C, Q1), damit sie nicht kurz nach dem Start wieder warten muss (S3-B11).
3. Eine Lücke, die von selbst entsteht (Track- oder Folgenende), bleibt die ersten **5 s** unbemerkt: kein Ton, Ring wie beim Spielen (A, Q5, T1).
4. Nach einer Lücke über 5 s spielt die Box erst weiter, wenn wieder **45 s** da sind (Q2).

**Nicht Ziel:** Streamen vom NAS. Box-Kopien für andere Formate als mp3. Netze langsamer als etwa 0,7 MiB/s. Änderungen an Auswahl-Oberfläche, „Gehört“ oder Hörstellen in HA.

## 2. Entscheidungen

### Von Tobias (09.12.)

| Nr. | Entscheidung |
|---|---|
| A | Lücke mitten in der Folge: erst still warten, Ton `holen` erst nach einer Frist (Q5: **5 s**) |
| C | Start erst mit Polster, nicht nach dem ersten Track (Q1: **45 s**) |
| Q2 | Nach einer Lücke über 5 s wieder mit Polster weiter |
| Q3 | Ordner-Folgen mit großen Tracks bekommen ebenfalls eine **Box-Kopie** („darf ruhig mehr geteilt werden, das läuft nur einmal durch“) |
| Q4 | Grenze für Box-Kopien senken; Wahl der Zahl an die PL abgegeben → E1 |
| T1 | In der stillen Frist zeigt der Ring weiter „spielt“ |
| T2 | „Vor“ auf einen fehlenden Track: sofort Ton `holen`, keine stille Frist |
| T3 | Der Zeiger wird immer in Original-Koordinaten gespeichert (Track und Stelle im Original) |

### Festlegungen der Projektleitung (PL)

- **E1 Grenze 10 MB** (`BOXKOPIE_AB_BYTES = 10 * 1000**2`). Messung F4: Fall A mit Abfrage und Teilladen etwa 8 s fest, dazu etwa 0,7 MiB/s Übertragung. 15 MB lägen bei etwa 28 s, zu knapp
  für ein Polster und eine Ordner-Folge ohne Kopie (mit Z0). 10 MB ergibt etwa 22 s und lässt Reserve. Die Abnahme misst eine Ordner-Folge mit einem Start-Track knapp unter 10 MB.
  Betroffen (F1b): **403 Ordner-Folgen** mit einem Track ab 10 MB, dazu die Einzeldateien ab 10 MB.
- **E2 Eine Regel für alle Folgen:** Eine Folge bekommt eine Box-Kopie, wenn alle Audio-Tracks die Endung mp3 haben und **mindestens ein** Track **ab 10 MB** groß ist. Eine Einzeldatei ist
  der Fall mit einem Track.
- **E3 Die ganze Folge wird kopiert,** nicht nur die großen Tracks. Grund: Eine Folge aus Original und Kopie gemischt bräuchte zwei Quellen in Bibliothek, Sync, Platzplan und Löschen.
  Messung F3 (a) liefert dazu die Platzzahl beider Wege.
- **E4 Stücke halten Track-Grenzen ein:** Jeder Track des Originals wird zu einem oder mehreren Stücken; kein Stück überspannt eine Track-Grenze. So lassen sich Zeiger und Knöpfe auf die Tracks des Originals umrechnen.
- **E5 Polster und stille Frist liegen in der Sitzung** (Kern). Die App ändert nur die Drosselung des Teilladens (4.3). Sync und HA ändern sich dafür nicht.

## 3. Begriffe

| Begriff | Bedeutung |
|---|---|
| **Polster** | Spielzeit ab dem Start-Ort bis vor den ersten fehlenden Track derselben Folge (5.1) |
| **Polster erfüllt** | Polster ≥ `POLSTER_S` (45 s) **oder** ab dem Start-Ort fehlt bis zum Ende der Folge nichts |
| **stille Frist** | die ersten `STILLE_S` (5 s) eines Wartens am Ende, das von selbst entsteht: kein Ton, Ring „spielt“ |
| **laute Lücke** | ein Warten am Ende, das länger als die stille Frist dauert oder mit „Vor“ begann |
| **Quell-Track** | der Track des Originals, aus dem ein Stück geschnitten ist; Index in `quelle.tracks` (natürlich sortiert, gleicher Schlüssel in HA und Box) |
| **Ordner-Kopie** | Box-Kopie einer Ordner-Folge (`kopie_art = tracks`, 6.2) |

## 4. Teil A: leise Lücken (Kern und App)

Heute (W1 7.2, `session.py:1306`): Endet ein gekürztes Stück (`FolgeZuEnde(teil=True)`) oder eine Folge und fehlt das Nächste, während geholt wird, beginnt sofort das Warten am Ende mit Ton `holen` und Ring „lädt“.

### 4.1 Regel

1. **Wann:** Die stille Frist gilt nur für die beiden automatischen Wege ins Warten am Ende: Track fehlt nach `FolgeZuEnde(teil)` und nächste Folge fehlt (`session.py:1306`, `:1310`).
   **Nicht** für „Vor“ auf einen fehlenden Track (`:1469`, T2: Ton sofort wie heute) und **nicht** für die Restregel R2-5 (`_start` `:563`, wartet heute ohne Ton, aber mit Ring „lädt“; bleibt so).
   `_warten_am_ende` bekommt dafür einen Parameter `leise: bool`.
2. **Beginn:** Kein Ton. Die Sitzung setzt `stille_bis = jetzt + STILLE_S` und `leise_luecke = True`. `wartet_medien` ist in dieser Zeit falsch.
3. **Track kommt vor `stille_bis`** (`BibliothekGeladen`): sofort weiter, **ohne** Polster-Prüfung (die Lücke war kurz, Q2 gilt nicht).
4. **`stille_bis` erreicht** (`_medien_takt`): `stille_bis = None`, `leise_luecke = False`, `wartet_medien` wahr (Ring „lädt“), Ton `holen`, wenn `HOLEN_TON_ABSTAND_S` es erlaubt
   (der Ring wechselt immer, der Ton nur mit Abstand). Ab hier ist es eine **laute Lücke** (5.3).
5. **Gleichzeitig:** Kommen `BibliothekGeladen` und der Ablauf der Frist im selben Takt, gilt das Ereignis zuerst (Track da → weiter ohne Polster).
6. **In der stillen Frist:**
   - Hauptknopf: nichts (wie in der Antwortfrist, `_hauptknopf` `:1413` prüft zusätzlich `leise_luecke`).
   - Erneutes `ZielHolen(laeuft)`: kein Ton (`_holen_laeuft_warten` `:825` prüft `leise_luecke`).
   - Zurück, Abheben, stumm, Lernmodus, Herunterfahren, Dienstende: wie heute. Sie beenden das Warten über `_MEDIEN_AUS` (`:239`), das jetzt auch `stille_bis` und `leise_luecke` löscht.
   - „Vor“: beendet die stille Frist; es gilt die Regel für „Vor“ (Ton sofort).
   - `ZielHolen(ende)` oder Netz: wie heute (`_warten_ende_am_ende`), ohne Ton.

### 4.2 Ring und Leerlauf (T1)

Im Warten am Ende ist der Modus `beendet` (`_warten_am_ende` `:617`); der Ring zeigt dafür heute die Pause-Anzeige (`led.py:582-602`). **Neu:** `ZustandMelden.leise_luecke` (bool).
- Der Ring wertet es vor der Pause-Anzeige aus und zeigt „spielt“ (`LAEUFT`).
- `idle.belegt` (`idle.py:176`) zählt `leise_luecke` als belegt; die Box geht in der stillen Frist nicht in den Leerlauf.
- `SitzungGeaendert` und der Status an HA zeigen `beendet` wie heute; HA liest den Modus nur für die Anzeige, ein Wechsel für 5 s ist hinnehmbar.

### 4.3 Teilladen ohne Drosselung beim Warten (GB-3)

Die Box sieht einen neuen Track heute erst nach Beobachter (2 s), Drosselung (`TEILLADEN_ABSTAND_S` 5 s, `app.py:136`) und MPD-Update. Das ist länger als die stille Frist.
**Neu:** Solange die Sitzung auf Medien wartet (`wartet_medien` oder `leise_luecke`, Warten am Anfang oder am Ende), lädt die App beim nächsten „Datei da“ ohne Drosselung.
Die App liest das aus `SitzungGeaendert`. **Messung in der Abnahme:** Zeit vom Eintreffen der Datei bis `BibliothekGeladen`. Liegt sie über 4 s, wird die stille Frist neu besprochen.

## 5. Teil C: Start mit Polster (Kern)

### 5.1 Polster berechnen

`polster_s(serie, folge, track, position_s) -> float`, neu in `pointer.py` (rein, testbar):

- Rest des Start-Tracks `max(0, dauer − position_s)`, dann die Dauern der folgenden Tracks bis vor den ersten Track in `fehlende_tracks`. Gezählt wird nur in **dieser Folge**.
- Ein vorhandener Track ohne Dauer (`None`) zählt **0**, die Summe läuft weiter. Die Grenze ist `fehlende_tracks`, nicht `None` (fehlende und kopflose Tracks haben beide `None`).
- Fehlt ab dem Start-Track bis zum Ende der Folge nichts: Polster erfüllt, egal wie lang.
- Bei einer Box-Kopie zählt die Funktion die Stücke (`dauer_s` aus `stuecke.json`, genau).
- Gerechnet wird auf dem **endgültigen** Start-Ort (5.2, GB-7).

### 5.2 Start am Anfang

Heute startet `_start_nach_warten` (`session.py:838`), sobald der Start-Track da ist (K14).

**Neu (ersetzt K14 in einem Fall):** Bei `BibliothekGeladen` im Warten am Anfang startet die Sitzung erst, wenn der Start-Track da ist **und** das Polster erfüllt ist.
Ist es noch nicht erfüllt, bleibt sie im Warten; Ton und Ring wie heute seit `ZielHolen(laeuft)`, kein zweiter Ton.

**Start-Ort:** Eine reine Funktion `_start_ort(z, serie, art, folge, jetzt) -> (Ort, Protokoll)` wird aus `_start` (`:545-581`) herausgelöst: Übertrag, Lesezeichen (Ablauf), Restregel und
`_abspielen_ort`. Die Polster-Prüfung rechnet auf diesem Ort. Die Protokollzeilen schreibt nur der echte Start.

**Wann das Polster nicht gilt (GB-1):**
- Es wird nicht geholt: `_holt(z, serie.id, art, folge)` ist falsch. Die Box spielt, was da ist, wie heute.
- Alle Ausgänge von `_ende_nach_warten` (Antwortfrist, Frist, Netz, `ZielHolen(ende)`): Die Box spielt ab dem Start-Ort, was da ist. Stillsein bleibt nur, wenn vom Ziel **nichts**
  Spielbares da ist (`ohne-ueberraschung.md`). `_start_nach_warten(z, jetzt, polster: bool)`: `_bibliothek` ruft mit `True`, `_ende_nach_warten` mit `False`.
- Hauptknopf (`_ziel_start`), stumm, Lernmodus, `kein_selbststart` und Dienst-Neustart: ohne Polster.
- Starts aus dem Stillsein (`fehlt` wird spielbar): ohne Polster (Code-Review P1).

**Beim Auflegen (Entscheidung A7, nur mit Selbststart):** Ist der Start-Track da, aber das Polster nicht erfüllt (Folge halb geholt), prüft eine eigene Funktion `_polster_fehlt(z, serie, art, folge)`
(**keine** Art von `_ziel_fehlt_art`). Dann stellt die Sitzung `SyncBedarf("ziel_fehlt", ziel)` und wartet wie bei einem fehlenden Track.
- Antwortet die App sofort mit `ZielHolen(ende, offline)` (`app.py:1268`), spielt die Box sofort (GB-9, kein Warten ohne Netz).
- Kommt `laeuft`, gilt das Warten am Anfang mit Polster.
- Kommt nach der Antwortfrist nichts: spielen, was da ist.

### 5.3 Weiter nach einer lauten Lücke

`_warten_am_ende_bereit(z, mit_polster: bool)` (`session.py:892`):
- `BibliothekGeladen` nach einer lauten Lücke: Track da **und** Polster ab dem Zeiger (fehlender Track, Position 0) erfüllt.
- `BibliothekGeladen` in der stillen Frist: nur Track da (4.1 Punkt 3).
- `ZielHolen(ende)`, Netz und die Frist der Restregel R2-5: nur Track da (GB-2, Code-Review P1). Ist der Track da, spielt die Box; der Zeiger springt nicht in die nächste Folge.
- **Hinweis Lücke ohne Netz (09.12., `luecke-ohne-netz.md` 4.2):** Nach dem stillen Warten am Ende ohne Holen spielt die Box, was da ist, sobald der Teil kommt. Dort gilt kein Polster; mit Holen gilt der Polster wie oben. **(Tobias 10.12., CR-3)** Ausnahme: im stillen Warten, solange ein Sync läuft, gilt es auch ohne Holen (`luecke-ohne-netz.md` 4.2).

### 5.4 Ziel-Phase bleibt

Die Ziel-Phase (W1 5.2, Schneller Start 5.5) ändert sich nicht. Sie holt Start-Track und die zwei folgenden einzeln, dann den Rest; bei einer Kopie Stück k und k+1.
Das reicht für 45 s, außer bei sehr kurzen Tracks (etwa 15 Folgen mit erstem Track unter 30 s): Dort kommt das Polster mit dem Schritt „Rest“. Bei Namen ohne führende Nullen kommt der Rest in Byte-Reihenfolge; das Polster wächst dann später (bekannte Grenze).

### 5.5 Zeitbudget mit Polster (Hotspot, etwa 0,7 MiB/s, etwa 8 s fest nach F4)

| Fall | Was bis zum Start da sein muss | Schätzung |
|---|---|---|
| Kopie, Fall A | Stück 1 (etwa 2 min, 2 MB) | etwa 11 s (Abnahme S3: 13,5 s mit Abbruch des Vorlaufs) |
| Kopie, Fall B, Lesezeichen mitten im Stück k | Stück k; liegt die Position in den letzten 45 s von k, auch k+1 (beide in Aufruf 2) | 10 bis 20 s |
| Ordner-Folge ohne Kopie (alle Tracks unter 10 MB) | Z0, Start-Track und weitere Tracks bis 45 s | bis etwa 25 s |
| Ordner-Folge mit sehr kurzen Tracks (9 s je Track) | fünf bis sechs Tracks | etwa 15 s |

## 6. Teil Q3/Q4: Box-Kopie für alle großen Folgen

### 6.1 Wer eine Kopie bekommt (HA)

- `_ist_kandidat` (`boxkopie.py:762`): Einzeldatei oder Ordner-Folge, alle Audio-Tracks mit Endung mp3, mindestens ein Track ab `BOXKOPIE_AB_BYTES` (10 MB).
  Ordner-Folgen nur, wenn mindestens eine Box `boxkopie_tracks` meldet (6.6).
- Die Daten dazu liefert `stat_folge` (`media.py:329-345`) im selben Durchlauf, ohne zusätzlichen Plattenzugriff: `max_track_bytes`, `nur_mp3` und die Signatur der Tracks
  `sorted((name, bytes, mtime_ns))`. Sie bleiben intern (`SerieInfo`, `platte`-Tupel als `NamedTuple`); das Folgen-Objekt im WebSocket-Vertrag ändert sich nicht.
- Kein Kandidat (Folge ohne Kopie, Grund im Store): ein Track `kein_mp3` oder `vbr_ohne_lame`, Name zu lang (`NAME_ZU_LANG`).
- Auslöser und Vorrang wie Schneller Start 4.1 (gebraucht vorn, neu einsortiert, Bestand, veraltet).

### 6.2 Wie die Ordner-Kopie aussieht

Ordner und Namen wie Schneller Start 3: `.box/<folge>/` mit `stuecke.json`, `001.mp3`, `002.mp3` … über die **ganze** Folge nummeriert (vierstellig ab 1000 Stücken). Der Ordnername ist der Name der Ordner-Folge.

`stuecke.json` bleibt **Version 1**; alles Neue ist zusätzlich (GH-3). Einzeldatei-Kopien bleiben wie heute.

```json
{
  "v": 1,
  "kopie_art": "tracks",
  "quelle": {
    "bytes": 55100000, "mtime_ns": 1733400000000000000, "dauer_s": 1378.7,
    "tracks": [
      { "datei": "01 Teil 1.mp3", "bytes": 52000000, "mtime_ns": 1733400000000000000, "dauer_s": 1301.2 },
      { "datei": "02 Teil 2.mp3", "bytes": 3100000,  "mtime_ns": 1733300000000000000, "dauer_s": 77.5 }
    ]
  },
  "kbit": 128,
  "stuecke": [
    { "datei": "001.mp3", "start_s": 0.0,    "dauer_s": 118.4, "bytes": 1894400, "titel": null, "quell_track": 0, "quell_start_s": 0.0 },
    { "datei": "002.mp3", "start_s": 118.4,  "dauer_s": 301.7, "bytes": 4827392, "titel": null, "quell_track": 0, "quell_start_s": 118.4 },
    { "datei": "006.mp3", "start_s": 1301.2, "dauer_s": 77.5,  "bytes": 1240000, "titel": null, "quell_track": 1, "quell_start_s": 0.0 }
  ]
}
```

| Feld | Bedeutung (neu oder geändert) |
|---|---|
| `kopie_art` | neu: `tracks`. `kapitel` und `abschnitte` bleiben für Einzeldateien. Eine Konstante `KOPIE_ARTEN` an einer Stelle in HA (GH-5) |
| `quelle` | bleibt ein Objekt: `bytes` Summe, `mtime_ns` größte, `dauer_s` Summe. Neu `tracks`: je Track des Originals in natürlicher Sortierung Name, Größe, mtime, Dauer |
| `start_s` | **unverändert** kumulativ über die ganze Kopie |
| `stuecke[].quell_track` | neu: Index in `quelle.tracks` |
| `stuecke[].quell_start_s` | neu: Position im Quell-Track; je Quell-Track bei 0 beginnend und fortlaufend |
| `kbit` | Zahl, wenn alle Stücke mit derselben Bitrate neu kodiert wurden; sonst `null` (nur geschnitten oder gemischt, wie bisher; GH-7) |

Fehlen `quell_track` und `quell_start_s` (Einzeldatei), gilt `quell_track = 0` und `quell_start_s = start_s`. So gibt es auf der Box **einen** Rechenweg für beide Arten.

**Prüfung** (`pruefe_stuecke` in HA, `parse_stuecke` auf der Box) zusätzlich: `quell_track` fällt nie (bleibt gleich oder steigt; Klärung 10.12.), ist höchstens `len(quelle.tracks) − 1`, jeder Quell-Track hat mindestens ein Stück,
`quell_start_s` je Quell-Track lückenlos; Plausibilität **je Track**: Summe der Stück-Dauern eines Quell-Tracks gegen dessen Dauer in `quelle.tracks` (±2 s). Bei `tracks` sind `quell_track` und `quell_start_s` Pflicht.

**Bau (GH-6):** `BoxAuftrag.tracks` (Liste von Pfad und Größe; Einzeldatei = ein Eintrag); `baue_kopie` als Schleife über `_baue_track`; der Einzeldatei-Weg bleibt gleich.
- Schnitte je Track nach Schneller Start 4.2: Ein Track unter 3 min wird ein Stück; ein längerer Track wird an Pausen geteilt. (**Nachtrag 10.12., CP2-8:** gebaut ist: Ein Track bis etwa 6 min bleibt ein Stück, nur der erste Track der Folge wird ab etwa 3 min geteilt, weil nur dort die 2-min-Marke gilt; PL angenommen.) Nur das **erste Stück der ganzen Folge** hat etwa 2 min
  (`plane_schnitte(..., erster_der_folge)`), alle weiteren etwa 5 min. ID3-Kapitel einzelner Tracks werden bei `tracks` nicht benutzt.
- Bitrate **je Track** (`kbit_fuer` je Track): neu kodieren mit 128 kbit/s oder Copy-Zweig.
- ReplayGain je Track aus dem jeweiligen Original. Zeitgrenzen je ffmpeg-Lauf; Platzprüfung über die Summe.

**Veraltet und wiedergefunden (GH-2, ändert P44):** Für Ordner-Folgen vergleicht HA die Signatur aus `stat_folge` mit `quelle.tracks`, nicht `stat` des Ordners. Der Vergleich läuft im Speicher bei jedem `medien/pruefen`; `lege_ab` prüft kurz vor dem Ablegen dieselbe Signatur. `lese_kopie` prüft die Stücke mit einem `scandir` je Kopie statt `stat` je Stück (GH-10).

### 6.3 Box: Bibliothek (GB-10)

**Regel (ersetzt `library.py:409-431` für Ordner-Folgen):**
- Das Original einer Ordner-Folge ist lokal, wenn `ordner_tracks.get(f)` mindestens einen Track hat (ein leerer Rumpf zählt nicht).
- Die Kopie gilt, wenn `f in kopien` und (die Kopie ist vollständig **oder** das Original ist nicht lokal). Sonst gilt das Original. Das ist die Regel aus Schneller Start 5.3, sauber für Ordner gefasst.
- `start_s`, `quell_tracks`, `quell_track` und `quell_start_s` setzt die Bibliothek für **jede** Folge mit lokaler gültiger `stuecke.json`, auch wenn das Original gilt (für den Rückweg).
- `var/teilfolgen.json` gilt nur für die Original-Fassung. Wird das Original gelöscht (Art `r`), fällt der Eintrag mit weg.
- Eine `stuecke.json` mit unbekannter `kopie_art` zählt nicht als aktive Kopie (`aktive_kopien`, Härtung für alte und neue Stände, GH-4).
- Neue Felder in `Serie`: `quell_tracks`, `quell_track` und `quell_start_s` je Folge, dazu `original_tracks` (Namen der Tracks des lokalen Originals einer Ordner-Folge, deren Kopie gilt; für die Prüfung „Name weicht ab“ in 6.4); `kopie_art` erlaubt `tracks`. (Klärung 10.12., Tobias: `quell_track` und `original_tracks` nachgetragen.)

### 6.4 Zeiger und Übertrag (T3)

**Gespeichert wird immer im Original:** (Track t im Original, Position p im Track t). Bei einer Einzeldatei ist t = 0. Kein neues Feld; `resume.json` ändert sich in der Form nicht.

- **Beim Laden (Original → Kopie):** wie heute in `_uebertragen` (beim Laden der Folge, vor Lesezeichen und Restregel): Stück k = das letzte Stück mit `quell_track == t` und `quell_start_s ≤ p`,
  Position `p − quell_start_s[k]`. Der Rücksprung (3 s) wirkt danach im Stück, bei 0 begrenzt (P36 bleibt).
- **Beim Speichern (Kopie → Original):** `_speichern` rechnet Stück k, Position q zurück: Track `quell_track[k]`, Position `quell_start_s[k] + q`. Die Sitzung kennt dafür die gehaltene Fassung (`_fassung_halten`).
- **Grenzen:** t ≥ `len(quelle.tracks)` oder ist das Original lokal und weicht der Name von `quelle.tracks[t].datei` ab: Folge von vorn, Protokollzeile. p hinter dem Ende des Quell-Tracks: letztes Stück des Tracks.
- **Alte Zeiger:** Bisher standen Zeiger bei Einzeldatei-Kopien in Stück-Koordinaten. Die vorhandene Erkennung (`pointer.py:157`: Track > 0 bei einem Original mit einem Track = Stück) bleibt zum Lesen.
  Bei Ordner-Folgen gab es keine Kopie, alte Zeiger stehen also immer im Original.
- **Ziel und Ziel-Phase:** `Ziel` trägt immer Original-Koordinaten. `_ziel_kopie_start` (`sync.py:1543-1603`) rechnet nach Aufruf 1 aus `stuecke.json` (`quell_track`, `quell_start_s`) das Start-Stück k und holt k und k+1 (eigene Bauaufgabe in P3).
- **Fassungswechsel während des Wartens am Ende (GB-14):** Wechselt die Fassung der Folge, während die Sitzung im Warten am Ende steht, rechnet sie den Zeiger über das Original in die neue Fassung um.
  `_fassung_halten` führt `quell_tracks`, `quell_track` und `quell_start_s` mit.
- Damit ändern sich P24 und P48 aus Schneller Start (Rückweg nicht mehr beim Laden, sondern beim Speichern).

### 6.5 Knöpfe (ändert P26)

Bei `kopie_art = tracks` setzt die Bibliothek `kapitel_nr = quell_track + 1`, und die Knöpfe laufen über die vorhandene Kapitel-Logik (`pointer.py:261-262`, `:333-342`):
„vor“ springt zum nächsten Quell-Track, „zurück“ zum Anfang des Quell-Tracks (unter 3 s im Quell-Track: zum vorigen). Für das Kind verhält sich die Folge wie ohne Kopie. Die Regel gilt immer (Lage „immer“ wie bei `kapitel`, PL 09.12.).

### 6.6 Sync, Löschen, Fähigkeit

- **Fähigkeit (GH-4):** Neuer Wert `boxkopie_tracks` in `box_faehig` (`mqtt-v1.md` 3.3). HA nimmt eine Ordner-Folge nur in `kopien` auf und baut sie nur, wenn mindestens eine Box ihn meldet.
  Wie bei P21 gilt das nur fürs Neu-Anlegen, nie fürs Entfernen. Einspielen: Box zuerst, dann HA.
- Ziel-Phase Fall A/B (Schneller Start 5.5) unverändert, Start-Stück aus 6.4.
- Filter, Platzplan und „Kopie ohne Eintrag“ gelten je Folge wie heute.
- **„Ersetztes Original“, Art `r` (GB-11):** gilt auch für Ordner (CB-9 wird aufgehoben, `auswahl.py:723-726`). Gelöscht wird der Ordner `<serie>/<folge>/` über `.loeschen-<n>`.
  Schutz: Kein Track der Folge spielt oder steht in der Warteschlange (MPD-Pfadvergleich über alle Pfade der Folge). `_original_bytes`, `_original_vollstaendig` und `kopie_fertig` rechnen für Ordner.
- `kopien` in `mqtt-v1.md` 3.9 nennt weiter Folgennamen; für eine Ordner-Folge ist das der Ordnername.
- HA: `folge_weg`, `serie_weg`, `anstossen` und der Papierkorb arbeiten über den Folgennamen und passen auch für Ordner-Folgen.

### 6.7 Was HA von der Box sieht

Unverändert: `status.folge.track` ist bei einer Kopie die Nummer des Stücks; HA liest das Feld nicht. „Gehört“: Die Box meldet als `folge_dauer_s` die Summe der Stücke; fehlt sie, nimmt HA die Medieninfo des Originals.

## 7. Messung F3 (vor dem Bau von P2)

- **F3a Platz:** Summe der Dauern aller Kandidaten (403 Ordner-Folgen und Einzeldateien ab 10 MB) aus der Medieninfo in HA; mal 16 KB/s ergibt den Platz bei 128 kbit/s. Dazu dieselbe Summe nur über die großen Tracks (Vergleich für E3).
- **F3b Bauzeit:** Probebau einer Ordner-Folge mit etwa 20 Tracks auf dem HA-Rechner. **PL 10.12.:** kein eigener Probebau; die Bauzeit wird beim ersten echten Bau nach P2 gemessen (Abnahme P4), P2 wartet nicht darauf.
- Danach legt die PL `BOXKOPIE_KONTINGENT_BYTES` fest (**10.12.: F3a gemessen, höchstens etwa 71 GB; Tobias: 500 GB**, nur Sicherung gegen Fehler; Umsetzung der Konstante mit P2) und schätzt die Bauzeit des Bestands (Schätzung 10 bis 30 h).
  Kopien im Papierkorb zählen nicht ins Kontingent, liegen aber 30 Tage auf dem NAS.

## 8. Änderungen an Verträgen (nur mit Zustimmung von Tobias)

- **`core-interface.md`:** Sitzungstabelle (stille Frist, Start mit Polster, Polster beim Auflegen, `_warten_am_ende_bereit` mit und ohne Polster); 4 `ZustandMelden.leise_luecke`,
  `wartet_medien` erst nach der stillen Frist; 3.8 `Serie.quell_tracks`, `quell_start_s`, `kopie_art` `tracks`; 6.3 Zeiger immer im Original, Übertrag beim Laden, Rückweg beim Speichern; 9 Punkt 16 (K14 eingeschränkt).
- **`data-model.md`:** 5 `stuecke.json` (`kopie_art` `tracks`, `quelle.tracks`, `quell_track`, `quell_start_s`, `kbit` darf `null` sein); 3 `resume.json` Bedeutung (immer Original); 5a Store `boxkopie` (`tracks`, Summen);
  9 Papierkorb-Größe mit Ordner-Kopien; Abgrenzung `var/teilfolgen.json`.
- **`mqtt-v1.md`:** 3.3 `box_faehig` Wert `boxkopie_tracks`; 3.9 `kopien` auch für Ordner-Folgen (Text).
- **`ha-websocket-v1.md`:** Konstanten `BOXKOPIE_AB_BYTES` (10 MB, auch Ordner) und `BOXKOPIE_KONTINGENT_BYTES`; 14.2 `kopie_art` mit `tracks`, Satz über lange Einzeldateien; 14.7/14.8 Medieninfo; `hello.grenzen.boxkopie_schlange` (Summe der Tracks).
- **`auswahl-je-box.md`:** Art `r` auch für Ordner.
- **`spielen-waehrend-sync.md`:** K14, W1-S4, E7, 7.2, 7.3 (Rev. 6).
- **`schneller-start.md`:** 1, 2, 3.1, 4.1, 4.2, 4.4 (P44), 5.3, 5.6 (P24, P36, P48), 6 (P26), P21 (Rev. 4).
- **`docs/betrieb/box-kopien.md`** und Texte in `texte.js` (Wortlaut „lange Einzeldatei“, Zähler „Folgen“ statt „Dateien“).

## 9. Tests (Auszug)

- **Stille Frist:** Track nach 2 s → kein Ton, Ring „spielt“, weiter ohne Polster; nach 6 s → Ton bei 5 s, Ring ab 5 s, weiter erst mit 45 s; Hauptknopf und `laeuft` in der Frist → kein Ton;
  „Vor“ → Ton sofort; Restregel R2-5 → keine stille Frist; Ereignis und Frist im selben Takt; Abheben, stumm, Lernmodus in der Frist; `idle` bleibt belegt.
- **Polster am Start:** Start-Track da, Polster 20 s → wartet; nächster Track bringt 50 s → startet; Folge kürzer als 45 s, ganz da → startet; Antwortfrist, Frist, Netz, `ende` mit fehlendem Polster → spielt,
  kein Stillsein; ohne Holen → kein Polster; Auflegen mit halber Folge offline → sofort; Hauptknopf, stumm, Lernmodus, Neustart → ohne Polster; `KonfigGeladen` im Polster-Warten.
- **Laute Lücke:** Track da, Polster 10 s, `ZielHolen(ende)` → spielt, Zeiger bleibt in der Folge.
- **`polster_s`:** Rücksprung, Dauer kleiner als Position, `None`-Dauer, Lücke direkt nach dem Start-Track, Ende der Folge, Kopie.
- **Übertrag:** Einzeldatei wie heute; Ordner-Kopie (t, p) ↔ Stück k an den Grenzen (−0,1 s, =, +0,1 s); Speichern im Original; alter Stück-Zeiger einer Einzeldatei; t außerhalb von `quelle.tracks`;
  Name weicht ab; Restregel mit übertragenem Ordner-Zeiger (Rest 10 s, Rest 100 s); Fassungswechsel im Warten am Ende.
- **Bibliothek:** leerer Rumpf und Kopie vollständig; Original voll und Kopie halb (Original); Original halb und Kopie halb (Original); Original weg und Kopie halb (Kopie, Teilfolge); unbekannte `kopie_art`.
- **Knöpfe `tracks`:** zurück in Stück 3 von Quell-Track 2 (4 s im Stück, 130 s im Track → Anfang des Tracks); vor im letzten Stück eines Tracks, nächster Track fehlt und wird geholt.
- **HA:** Kandidat (ein Track 12 MB, Rest klein; alle unter 10 MB; ein Track kein mp3; Box ohne `boxkopie_tracks`); Nummerierung über Tracks und 1000er-Grenze; Plausibilität je Track; Bitrate je Track;
  `stuecke.json` mit Zusatzfeldern; Store-Eintrag mit `tracks` bleibt gültig; veraltet bei geänderter Track-Liste; Papierkorb löschen und wiederherstellen (wiedergefunden, nicht neu gebaut); Einsortieren einer wachsenden Ordner-Folge.
- **Am Pi (Abnahme):** Ordner-Folge mit großen Tracks und Ordner-Folge mit sehr kurzen Tracks über den Hotspot unter 30 s; Ordner-Folge mit Start-Track knapp unter 10 MB ohne Kopie;
  Lücke unter 5 s still; laute Lücke mit Polster; Zeit bis `BibliothekGeladen` (4.3); Ordner-Kopie mit Lesezeichen in Track 3; Original da und Kopie halb.

## 10. Risiken und offene Punkte

- **R1 Bauzeit und NAS-Last:** einmalig, Schätzung nach F3b. Der Bestandslauf pausiert bei Eingang und Prüfung.
- **R2 Platz auf dem NAS:** Kontingent nach F3a.
- **R3 Sichtbarkeit eines Tracks** (4.3): Ist sie trotz ungedrosseltem Teilladen über 4 s, verfehlt die stille Frist ihr Ziel.
- **R4 Dauer unbekannt** (`None`): zählt 0; der Start kommt dann, wenn genug andere Tracks da sind oder die Folge ganz. Selten.
- **R5 Ordner-Namen zu lang** (`NAME_ZU_LANG`): diese Folgen bekommen keine Kopie. Anzahl im Bestand zählen.
- **R6 Viele Revisionen der Auswahl** während des Bestandsbaus (Bündeln je 15 min): beobachten.

## 11. Arbeitspakete (Vorschlag)

- **P0 Verträge** (nach Freigabe; Haiku je Datei, PL prüft).
- **P1 Kern und App, Teil A und C** (Sonnet): `stille_bis`, `leise_luecke`, Ring und `idle`, Teilladen ohne Drosselung, `_start_ort`, `polster_s`, `_polster_fehlt`, Sitzungstabelle, Tests.
  Unabhängig von P2 und P3 einsetzbar; behebt S3-B11.
- **P1-A Abnahme Teil A und C** am Pi (Hotspot).
- **F3 Messung** (Platz und Probebau, Sonnet und Tobias).
- **P3 Box Ordner-Kopie** (Sonnet): Bibliothek, `quell_tracks`, Zeiger im Original (Speichern), Übertrag, `_ziel_kopie_start`, Knöpfe `tracks`, Art `r` für Ordner, `boxkopie_tracks`. Vor P2 eingespielt.
- **P2 HA Ordner-Kopie** (Sonnet): Kandidat, `stat_folge`, Bau je Track, `stuecke.json` mit Zusatzfeldern, Signatur, Kontingent, Grenze 10 MB, Texte.
- **P4 Abnahme** am Pi mit Tobias (Hotspot und zuhause).
