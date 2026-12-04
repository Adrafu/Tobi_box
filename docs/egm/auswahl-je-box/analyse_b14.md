# Analyse B14: Start dauert mit voller Bibliothek etwa 85 s

Stand 04.12.2026. Nur Analyse, kein Code geändert. Quelle des Befunds: `abnahme_aw5.md`, Zeile B14.

## Zusammenfassung

1. **Ursache:** `App._starte` liest vor `Bereit` die ganze Bibliothek und öffnet dabei **jede der 3470 Audiodateien** (bis 256 KB je Datei), um die Dauer zu bestimmen (`library._dauern` → `audiodauer.dauer_s`). Das sind bis zu rund 890 MB von der SD-Karte, dazu etwa 14 s Python-Rechenzeit. Das Einlesen läuft in einem Thread, `READY=1` kommt aber erst danach.
2. **Beenden:** Der SIGTERM-Handler ist früh installiert, setzt aber nur ein Flag. Ausgewertet wird es erst nach `starte()` (`app.py:1434-1436`). Solange der Start läuft, hört der Dienst nicht auf SIGTERM. Das erklärt das 90-s-Töten.
3. **Sicherheit:** Ort und Mechanismus sind sicher (Code und Protokoll passen genau). Die Aufteilung der 82 s in „SD-Lesen“ (etwa 65 s) und „Rechnen“ (etwa 14 s) ist **geschätzt** (Mac-Messung plus die gemessenen 14 s CPU). B12 ist nur eine **Begleiterscheinung** (gleiche Ursache: viele Dateien, langsame SD), kein Blockieren.
4. **Empfehlung:** (1) Dauern zwischenspeichern (`var/`-Datei, Schlüssel Pfad + Größe + mtime), sodass nur neue oder geänderte Dateien geöffnet werden; (2) SIGTERM schon während des Starts auswerten, mit Abbruch-Flag für den Einlese-Thread; (3) `TimeoutStopSec=30` als Netz. Erwartete Startzeit der Bibliothek danach: etwa 2 bis 4 s statt 82 s (Schätzung); der allererste Start nach dem Einspielen bleibt einmalig lang.
5. **Nächster Schritt:** Ein lesender Befehl am Pi (Abschnitt 5) bestätigt die Aufteilung SD/CPU und die Dateiformate, bevor gebaut wird.

## 1. Was läuft zwischen `auswahl geladen` und `mpd_verbindung`?

Start-Reihenfolge in `box/src/tobibox/app.py`, `_starte` (ab Zeile 1195):

| Zeile | Schritt | Zeit |
|---|---|---|
| 1196 | Protokoll `start ok` | 11:53:16.33 |
| 1197 | `raeume_auf` (Reste halber Schreibvorgänge) | ms |
| 1198 | `await asyncio.to_thread(self.auswahl.laden)` → Protokoll `auswahl geladen` | 11:53:16.36 |
| **1199** | **`await asyncio.to_thread(library.lade_bibliothek, medien, folgen_ziele=…)`** | **bis 11:54:38** |
| 1200-1202 | Outbox, Gehört laden (klein) | ms |
| 1211 | `self.player.start()` (erst jetzt!) | |
| 1229 | `player.warte_verbunden` → `mpd_verbindung ok` | 11:54:38.94 |
| 1232-1250 | Kopfhörer, `Bereit`, Leser, Sim, Stufe 3a/4, `notify.bereit()` | 11:54:39.17 |

Der Player (und damit die MPD-Verbindung) startet **nach** der Bibliothek. Die 82 s zwischen `auswahl geladen` und `mpd_verbindung` sind also fast vollständig `lade_bibliothek`. MPD selbst läuft schon (`After=mpd.service`) und verbindet in Millisekunden.

Was `lade_bibliothek` tut (`box/src/tobibox/library.py`):

- `lade_bibliothek` (Zeile 285 ff.): sortiert die Ordner im Medienordner, ruft je Ordner `_serie_aus_ordner`.
- `_serie_aus_ordner` (Zeile 226 ff.): `iterdir` + `is_file` je Eintrag (`_vorhandene_dateien`, Zeile 160), `_folgen_ordner` (Zeile 168: `iterdir`, `is_dir`, je Unterordner `iterdir` + `is_file`), `serie.json` lesen, und am Ende **`_dauern(ordner, tracks)`** (Zeile 249 und 281).
- `_dauern` (Zeile 210) ruft für **jeden Track** `audiodauer.dauer_s`.
- `audiodauer.dauer_s` (`audiodauer.py:34`): öffnet die Datei und liest nur Kopfdaten, aber:
  - **MP3** (`_mp3`, Zeile 64-77): `stat`, `read(10)`, `seek`, **`read(256 KB)`** (`_MP3_PRUEF_BYTES`, Zeile 28), `seek` ans Ende, `read(128)`. Das gilt für jede MP3, auch wenn ein Xing-/Info-Kopf schon in den ersten Bytes steht. Danach läuft eine Python-Schleife über den Puffer (`_bitrate_wechselt`, Zeile 112: bis zu etwa 600 Frames je Datei).
  - **M4A/M4B** (`_mp4`): nur `moov/mvhd` über Seeks, wenig Daten (aber Seeks; liegt `moov` am Ende, ein paar Blöcke).
  - **FLAC**: 42 Byte. **WAV**: Kopf.
- Es wird **kein** ffprobe/mutagen benutzt, **kein** Hash, **keine** MPD-Datenbank. Nur `stat`/`iterdir` und das Lesen der Kopfdaten.

Synchron oder Thread? `lade_bibliothek` läuft in `asyncio.to_thread` (Zeile 1199), blockiert den Event-Loop also nicht. Aber `_starte` **wartet** mit `await` auf das Ergebnis, bevor es weitergeht. Für den Ablauf ist es damit synchron. Dasselbe gilt für das Neuladen nach einem Sync (`_bibliothek_neu_laden`, Zeile 772-781): Thread, aber dieselbe volle Einlese-Arbeit.

### Wie erklären sich die 82 s?

Eigene Messung am Mac (Scratchpad, nicht im Repo): 73 Serien, 3468 MP3 zu je 320 KB (ohne Xing-Kopf, CBR, also der Weg über `_bitrate_wechselt`), gleiche Ordnerstruktur wie die Box (Serie / Folgen-Ordner / Tracks).

| Messung am Mac (M-Prozessor, SSD, warm) | wall | CPU |
|---|---|---|
| `lade_bibliothek` ohne Dauern (nur Ordner, `stat`, Namen) | 0,12 s | 0,06 s |
| `lade_bibliothek` komplett, warm | 2,5 bis 2,8 s | 1,7 s |
| `dauer_s` je MP3 | 0,49 ms | 0,49 ms |
| erster Lauf direkt nach dem Anlegen der Dateien | 19,9 s | 5,3 s |

(Der erste Lauf zeigt nur, dass kaltes Lesen die Zeit um ein Vielfaches treibt; er ist wegen des Schreibens kurz zuvor nicht sauber.)

Hochrechnung auf den Pi 3A+ (Annahmen kenntlich):

- **CPU:** Cortex-A53 ist grob 6- bis 10-mal langsamer als der Mac bei dieser Python-Schleife: 0,49 ms → etwa 3 bis 5 ms je MP3, bei 3470 Dateien etwa 10 bis 17 s. Das passt zur **gemessenen** Gesamt-CPU des Prozesses von 14 s nach dem Start (darin steckt auch Python-Start und Importe, etwa 2 s). Die Dauer-Berechnung ist also fast die ganze Rechenzeit.
- **Warten auf die SD:** 82 s Wall minus etwa 14 s CPU = etwa 65 bis 70 s, in denen der Prozess nicht rechnet. Das ist Lesen von der SD-Karte (oder Warten auf CPU, wenn MPD/Sync gleichzeitig laufen; siehe unten). 3470 Dateien × 256 KB = bis etwa 890 MB; bei 10 bis 15 MB/s echter SD-Lese-Rate (zufällige Positionen, eine Datei nach der anderen) sind das 60 bis 90 s. Das passt.
- Dass der Arbeitssatz (etwa 890 MB) **größer als der RAM** (512 MB) ist, heißt auch: Ein zweiter Lauf direkt danach ist am Pi **nicht** schneller; der Seitenspeicher hilft kaum.
- Nur Ordner/`stat` (ohne Dauern): am Mac 0,1 s, am Pi geschätzt 1 bis 3 s (3470 Inodes von der SD, kalt). Das ist der Teil, der bleiben darf.
- Unbekannt: Dateiformat und -größe der echten Bibliothek. Sind es überwiegend M4A/M4B, fällt das 256-KB-Lesen weg und die Ursache läge eher in vielen kleinen Zugriffen (Seeks). Auch ob MPD gleichzeitig noch scannt (Konkurrenz um SD und CPU), ist offen. Beides klärt der Befehl in Abschnitt 5.

Die Ursachen-Aussage (Dauer-Lesen aller Dateien vor `Bereit`) ist sicher. Die genaue Aufteilung ist geschätzt.

## 2. Warum reagiert der Prozess währenddessen nicht auf SIGTERM?

`App.laufe` (`app.py:1428-1439`):

```
for sig in (SIGTERM, SIGINT): loop.add_signal_handler(sig, self.anhalten)   # Zeile 1431-1433, früh
await self.starte()                                                          # Zeile 1434: 82 s und mehr
await self._stopp.wait()                                                     # Zeile 1435
await self.beende()                                                          # Zeile 1437
```

`anhalten` (Zeile 1183) setzt nur `self._stopp`. Das Flag wird erst **nach** `starte()` geprüft. Der Handler ist also installiert (der Event-Loop läuft ja, die Bibliothek liegt im Thread), tut aber während des Starts nichts. Erst wenn `starte()` fertig ist, wird `_stopp` gesehen und `beende()` läuft. Genau das passt zum Vorfall: Der alte Prozess startete kurz nach dem Booten (kalter Seitenspeicher, MPD scannt eventuell parallel, also eher länger als 82 s), `systemctl restart` schickte SIGTERM, der Dienst wurde erst nach 90 s (`TimeoutStopSec` Standard) per SIGKILL beendet.

Zwei weitere Stellen verlängern das Problem:

- `beende()` und `_starte` können einen laufenden `to_thread`-Thread **nicht abbrechen**. Auch wenn man `starte()` abbräche, wartet `asyncio.run` beim Verlassen auf den Standard-Executor (`shutdown_default_executor`). Der Einlese-Thread würde also zu Ende laufen. Ein Abbruch braucht deshalb ein Flag, das `lade_bibliothek` zwischen den Ordnern prüft (heute gibt es keins).
- Dasselbe gilt am Ende eines Syncs (`_bibliothek_neu_laden`, Zeile 772): Wird während dieses Neuladens beendet, wartet der Prozess beim Verlassen auf den Thread.

Hängt B12 damit zusammen? **Nur mittelbar, nicht als Blockade.** `Sync._nach_abbruch` (`sync.py:446-461`) ruft bei `dienst_beendet` `einlesen()` mit `asyncio.wait_for(…, 5.0)` auf. `einlesen()` (`sync.py:1173-1186`) schickt MPD `update` und **wartet dann, bis `updating_db` verschwindet** (Schleife, bis 300 s). Mit 3470 Dateien dauert das MPD-Update auf der SD länger als 5 s, `wait_for` bricht ab, es wird ein leeres `TimeoutError()` als WARNING protokolliert. Das `update` selbst ist längst bei MPD angekommen („geht sofort an MPD hinaus“, Kommentar Zeile 448). B12 ist daher harmlos und nur eine Folge davon, dass alles mit großer Bibliothek langsam geworden ist (gleiche Grundursache wie B14), aber nicht der Grund für das SIGTERM-Problem. Kleiner Nebenpunkt: Beim Beenden ist das Warten auf das Ende des MPD-Updates unnötig; ein INFO statt WARNING (oder gar kein Warten) würde reichen.

## 3. Muss das vor „bereit“ fertig sein?

**Zum Spielen braucht ein Tobie** (Zuordnung `uid → serie_id/folge`, `session.py`): die `Serie` mit `ordner`, `folgen`, `tracks` (Namen und Pfade). Die **Dauern** (`Serie.dauern`) braucht nur die Restregel (Entscheidung I: Rest unter 15 s zählt als fertig gehört; `session.py:176-215`). Ohne Dauer gilt dort „Dauer unbekannt“, Protokoll `rest_regel`/`dauer_unbekannt`, und es wird nichts übersprungen (`_rest_regel`). Die Wiedergabe selbst läuft also **ohne Dauern** (Folge-Nummer, Zeiger und Position brauchen sie nicht). Dauern sind Komfort („gilt als fertig“), nicht Voraussetzung.

Was Design und Verträge sagen:

- `docs/protocol/core-interface.md:229`: `Bereit` heißt „Alle vorigen Daten sind geliefert und MPD ist erreichbar“; bis `Bereit` hält `app` die Leser-Ereignisse zurück. Die **Struktur** der Bibliothek muss also vor `Bereit` da sein (sonst sähe jedes Ziel „fehlend“ aus, vgl. `Zustand.bibliothek_da`, `session.py:90`, und Punkt 13 in `core-interface.md` ab Zeile ~1463: „Kein Zeiger-Eingang vor `Bereit`“). Die **Dauern** stehen dort nirgends als Bedingung.
- `docs/protocol/core-interface.md:227`: `BibliothekGeladen` „Ersetzt die bisherige Bibliothek“. Ein **zweites** `BibliothekGeladen` ist also schon heute vertragskonform (es kommt nach jedem Sync).
- `docs/timing.md:162`: „`Bereit` hängt nur an MPD.“ Der Code tut das heute **nicht**: Er wartet auf die Bibliothek mit allen Dauern. Ziel 8,5 s ab 5 V ist so mit 3470 Dateien nicht zu halten.
- `docs/designs/box-software.md:427-430` (I5): „Die Bibliothek liest die Dauer jedes Tracks beim … Laden“, „MPD wird dafür nicht gefragt“. Das beschreibt den heutigen Weg, ohne Zeitgrenze. Ein Cache ändert diese Aussage nicht; ein zweistufiges Laden ändert „beim Laden“ (nach `Bereit` nachgeliefert).
- `docs/data-model.md`: Dateien unter `var/` sind dort beschrieben (`config.json`, `resume.json`, `unknown.json`, …). **Einen Zwischenspeicher für die Bibliothek oder die Dauern gibt es nicht** (`ls box/var` zeigt nur diese Dateien; im Code ist `lade_bibliothek` ohne Zustand, nur Dateisystem). Jedes Neuladen (Start und nach jedem Sync mit neuen oder gelöschten Folgen, `app.py:604-607`) liest alles neu.

## 4. Lösungsvorschläge

Alle Zeiten sind Schätzungen für den Pi 3A+ (nicht gemessen).

### A. Dauern zwischenspeichern (Empfehlung, Hauptweg)

Datei `var/dauern.json` (oder ähnlich): je Track Pfad relativ zum Medienordner → `(Größe, mtime_ns, Dauer)`. `lade_bibliothek` bekommt den Zwischenspeicher als Parameter. Beim Lesen: `stat` je Datei (läuft ohnehin über `is_file`), Treffer bei gleicher Größe und mtime → Dauer aus dem Speicher; nur neue oder geänderte Dateien werden geöffnet. Speichern nach dem Lauf (atomar, wie `config.json`, mit Rückfall bei kaputter Datei = einfach komplett neu lesen).

- **Aufwand:** klein bis mittel (ein kleines Modul, Änderung in `library._dauern`, `app.py` an zwei Stellen, Tests). Sonnet.
- **Risiko:** gering. Ein kaputter oder fehlender Speicher fällt auf heute zurück. Veraltete Werte nur, wenn eine Datei bei gleicher Größe **und** gleichem mtime geändert wird (rsync setzt mtime; praktisch ausgeschlossen). `tobibox status` und Tests rufen `lade_bibliothek` ohne Speicher auf; das bleibt möglich.
- **Vertrag/Design:** `docs/data-model.md` (neue Datei unter `var/`, mit Atomarität wie die anderen) und eine Zeile in `box-software.md` I5 („gelesen oder aus dem Zwischenspeicher“). `core-interface.md` bleibt unverändert. Das benenne ich nur; ändern soll es der Projektleiter.
- **Wirkung:** Start: nur noch Ordner und `stat` (am Pi geschätzt 1 bis 3 s) plus Lesen des Speichers (etwa 300 KB JSON, unter 0,5 s). Bibliothek also etwa 2 bis 4 s statt 82 s. **Auch das Neuladen nach jedem Sync** (heute jedes Mal ein erneuter Vollscan mit 80 s SD-Last und 14 s CPU, während die Box vielleicht spielt) wird billig. Der **erste** Start nach dem Einspielen bleibt einmal lang (etwa 80 s); er kann beim Einspielen bewusst vorab gemacht werden (z. B. ein Aufruf aus `install.sh` vor dem Start, oder die zweistufige Variante C als Zusatz).

### B. SIGTERM schon während des Starts auswerten (Empfehlung, klein, unabhängig)

In `laufe`: `starte()` als Aufgabe laufen lassen und auf „Aufgabe fertig oder `_stopp`“ warten (`asyncio.wait(..., FIRST_COMPLETED)`). Kommt `_stopp` zuerst, `starte` abbrechen (`_starte` hat schon einen `except BaseException → _raeume_auf`, `app.py:1189-1193`). Dazu ein `threading.Event` als Parameter `abbruch` für `lade_bibliothek` (Prüfung je Ordner, beendet die Schleife). Ohne dieses Flag hielte der Thread den Prozess beim Verlassen trotzdem fest (Abschnitt 2).

- **Aufwand:** klein (etwa 30 Zeilen plus Tests). Sonnet.
- **Risiko:** gering bis mittel: Ein halb gestarteter Dienst muss sauber aufräumen (`_raeume_auf` gibt es; Test mit Beenden in jeder Startphase wäre nötig). Beim Abbruch vor `Bereit` ist noch nichts gespielt, nichts zu speichern.
- **Vertrag/Design:** keiner. `box-software.md` Beenden-Abschnitt könnte einen Satz bekommen.
- **Wirkung:** Beenden nach SIGTERM in Sekunden statt bis zu 90 s, auch wenn der Start noch läuft. Ändert die Startzeit selbst nicht.

### C. Zweistufig laden: Struktur vor `Bereit`, Dauern danach im Thread

Stufe 1: nur Ordner und Namen (0,1 s am Mac), `BibliothekGeladen` mit leeren `dauern`, dann `Bereit`. Stufe 2: im Hintergrund die Dauern lesen, danach **ein zweites** `BibliothekGeladen` (laut Vertrag erlaubt, ersetzt die bisherige Bibliothek).

- **Aufwand:** mittel (`library` teilen, `app` zwei Stufen, Test, dass ein laufendes Hörspiel beim Austausch nicht gestört wird: `session._bibliothek` ersetzt nur `serien`, das müsste mit einer laufenden Sitzung geprüft werden).
- **Risiko:** mittel. In den ersten Minuten fehlt die Restregel (Entscheidung I): Ein Tobie, der kurz vor Ende abgebrochen wurde, würde ab Position wieder starten statt die nächste Folge. Außerdem 80 s SD-Last im Hintergrund direkt nach dem Start, genau wenn ein Kind das erste Hörspiel startet (Aussetzer-Gefahr: Ziel „keine Lücke über 1,5 s“, `timing.md`). Mit A kommt dieser Lastberg nur einmal.
- **Vertrag/Design:** `box-software.md` I5 („beim Laden“) und `core-interface.md` 3.3 (Hinweis: zweites `BibliothekGeladen` nach `Bereit`, Zeile 227 erlaubt es schon, Punkt 13 bleibt gültig, weil das erste vor `Bereit` kommt).
- **Wirkung:** `Bereit` nach 2 bis 4 s auch beim ersten Start, aber nur mit der SD-Last im Hintergrund. Als **Ergänzung** zu A sinnvoll, falls der einmalige lange erste Start stört; allein nicht empfohlen.

### D. Bereit sofort, Bibliothek ganz im Hintergrund

Wie C, aber auch die Struktur kommt nach `Bereit`. Dann spielt ein Tobie in den ersten Minuten nicht (die Zuordnung findet keine Serie; ohne `bibliothek_da` hält der Kern das Auflegen zurück oder spielt die Überraschung). Verbessert nur die Meldung „bereit“, nicht den Nutzen. **Nicht empfohlen** (verletzt Punkt 13 in `core-interface.md`).

### E. Nur den Ordner des aufgelegten Tobies sofort lesen

Die Zuordnung `uid → Serie` kennt der Kern erst aus `KonfigGeladen` und `session`; `app` müsste die Zuordnung auswerten und die Bibliothek bedarfsweise laden. Das verschiebt Wissen in `app`, ändert den Ablauf in `session` (liest heute die ganze Liste) und das Verhalten für „Überraschungs-Serie“, „weiter“ usw. Großer Eingriff für wenig Gewinn gegenüber A. **Nicht empfohlen.**

### F. Dauer nur aus kürzerem Lesen ermitteln (kleine Zusatzverbesserung)

In `_mp3` erst 8 bis 16 KB lesen; steht dort ein Xing-/Info-Kopf, ist man fertig. Nur bei fehlendem Kopf die vollen 256 KB lesen. Ergebnis bleibt gleich (reines Umbauen, `test_audiodauer` deckt es ab). Spart SD-Daten und CPU, wenn die meisten Dateien einen Kopf haben (LAME und ffmpeg schreiben ihn standardmäßig). Allein reicht das nicht (3470 × Dateizugriff mit Seek auf der SD sind weiter grob 15 bis 30 s), aber es beschleunigt den Kaltstart ohne Zwischenspeicher und jeden Fall mit neuen Dateien. Aufwand klein, Risiko klein, kein Vertrag betroffen.

### G. Dauer aus MPD fragen (`listallinfo`)

MPD kennt die Dauer schon. Eine Abfrage wäre schnell. Widerspricht I5 („MPD wird dafür nicht gefragt“, Grund: eigene Quelle, Test ohne MPD, Konsistenz mit der Restregel) und hängt davon ab, dass MPDs Datenbank gerade aktuell ist (nach einem Sync erst nach `update`). **Nicht empfohlen**; Vertrag und Reihenfolge müssten geändert werden.

### H. `TimeoutStopSec`

In `deploy/pi/tobiboxd.service` (heute nicht gesetzt, also 90 s). Auf etwa 30 s begrenzen: Das Beenden dauert normal unter 2 s; die längste geplante Kette in `beende()` (`ENDE_WARTEN_S` 5 s je Schritt, `ABBRUCH_SYNC_WARTEN_S` 15 s) kann mehr werden, daher nicht unter 30 s. Ein Töten während des Starts ist harmlos (noch nichts gespeichert, `raeume_auf` räumt halbe Dateien auf).

- **Aufwand:** eine Zeile; `box/tests/unit/test_deploy_configs.py` prüft die Einheit (Zeile 204, `TimeoutStartSec`); ein Test für den neuen Wert wäre sinnvoll.
- **Risiko:** gering; verdeckt aber nur das Symptom, löst B14 nicht.
- **Vertrag/Design:** keiner (`deploy/`). **Wirkung:** `systemctl restart` und `install.sh` hängen höchstens 30 s statt 90 s.

### Empfohlene Reihenfolge

1. **B und H** zuerst (klein, entschärfen das Einspielen und `systemctl restart` sofort).
2. **A** (löst B14 an der Wurzel, auch den Vollscan nach jedem Sync); **F** gleich mit, es ist klein und macht den einmaligen ersten Lauf kürzer.
3. **C** nur, wenn der einmalige lange erste Start (nach dem Einspielen von A) ein Problem ist.
4. B12 als Mini-Anpassung: beim Beenden `mpd_einlesen` mit Timeout als INFO statt WARNING.

Erwartete Startzeit der Bibliothek am Pi mit A: etwa 2 bis 4 s (Schätzung). Ob die 8,5 s ab 5 V insgesamt halten, hängt am Rest des Starts (Kernel, MPD, Python-Import) und ist am Pi zu messen (`box/tools/measure_boot.py`).

## 5. Messbefehl für Tobias (nur lesend)

Läuft als Benutzer `tobibox` mit der Umgebung des Dienstes, ändert nichts, schreibt nichts, stört den Dienst nur durch zusätzliche SD-Last (daher mit `nice`; auf SD wirkt `ionice` meist nicht). Ein Block, auf dem Pi einfügen:

```
sudo -u tobibox env TOBIBOX_CONFIG=/opt/tobibox/config/tobibox.toml nice -n 19 /opt/tobibox/venv/bin/python - <<'EOF'
import os, time, collections
from pathlib import Path
from tobibox import library, audiodauer
from tobibox.config import lade
medien = str(lade(os.environ["TOBIBOX_CONFIG"]).pfade.medien)
def zeit(name, f):
    w, c = time.perf_counter(), time.process_time()
    r = f()
    print(f"{name}: wall {time.perf_counter()-w:6.1f} s, cpu {time.process_time()-c:6.1f} s")
    return r
dateien = [p for p in Path(medien).rglob("*") if p.is_file() and p.suffix.lower() in library.AUDIO_ENDUNGEN]
gr = collections.Counter(p.suffix.lower() for p in dateien)
print("Dateien:", len(dateien), dict(gr), "Summe MB:", sum(p.stat().st_size for p in dateien)//2**20, "kleiner als 256 KB:", sum(p.stat().st_size < 262144 for p in dateien))
orig = audiodauer.dauer_s
audiodauer.dauer_s = lambda p: None
zeit("1 nur Ordner und Dateinamen (ohne Dauer)", lambda: library.lade_bibliothek(medien, leise=True))
audiodauer.dauer_s = orig
zeit("2 komplett mit Dauer, Lauf 1", lambda: library.lade_bibliothek(medien, leise=True))
zeit("3 komplett mit Dauer, Lauf 2", lambda: library.lade_bibliothek(medien, leise=True))
EOF
```

Was die Zahlen sagen:

- Zeile „Dateien“: Formate (`.mp3` / `.m4a` / …), Gesamtgröße, Zahl der Dateien unter 256 KB. Überwiegend große MP3 bestätigt die Rechnung aus Abschnitt 1.
- Messung 1 (ohne Dauer): Ist das etwa 1 bis 3 s, bleibt dieser Teil beim Start (Zwischenspeicher-Weg A trägt).
- Messung 2 minus Messung 1 = Kosten der Dauer-Bestimmung. `wall` ≫ `cpu` heißt: Zeit geht beim Lesen der SD verloren (Erwartung: wall etwa 60 bis 80 s, cpu etwa 10 bis 15 s). Sind `wall` und `cpu` ähnlich, ist es doch CPU-Zeit (dann wäre F wichtiger als A).
- Messung 3 (Lauf 2): ähnlich wie Lauf 1 heißt, der Arbeitssatz passt nicht in den Seitenspeicher; deutlich schneller heißt, es ist hauptsächlich Kaltlesen.
- Stört MPD gerade (`updating_db`), sind die Werte höher; dann nach einigen Minuten Ruhe wiederholen.

Der Befehl wurde am Mac mit demselben Python-Code gegen den Testbaum geprüft (nur der Pfad kam dort aus einer Testvariablen statt aus der Konfiguration); am Pi liest er den Medienpfad aus der Konfiguration des Dienstes, ohne ihn oder andere Werte auszugeben.


## 6. Messung am Pi (Tobias, 04.12.)

```
Dateien: 3438 {'.mp3': 3438} Summe MB: 30863 kleiner als 256 KB: 2
1 nur Ordner und Dateinamen (ohne Dauer): wall    0.7 s, cpu    0.6 s
2 komplett mit Dauer, Lauf 1: wall   82.7 s, cpu   10.2 s
3 komplett mit Dauer, Lauf 2: wall   83.0 s, cpu   10.5 s
```

Bewertung (PL): Die Struktur kostet unter 1 s. Die Dauern kosten 82 s, davon etwa 10 s Rechnen und etwa 72 s Warten auf die SD-Karte. Lauf 2 ist nicht schneller: 3438 × 256 KB passen nicht in den Seitenspeicher. Der Zwischenspeicher (A) trifft also den Hauptteil; kürzeres Lesen (F) hilft beim ersten Start und bei neuen Dateien nach einem Sync, aber nur, wenn die MP3 einen Xing/Info-Kopf haben.
