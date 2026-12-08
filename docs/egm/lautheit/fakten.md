# Lautheitsangleich (AP 3.9): Fakten

Stand 07.12.2026. Grundlage für `design_draft.md`. Pfade sind relativ zum Repo.
Was ich nicht prüfen konnte, steht als **ungeprüft**.

## a) Was der Lauf nie anfassen darf

Der Lauf bekommt nur `medien/` als Wurzel. Alles daneben (`eingang/`, `hoerkopien/`, `export/`, `releases/`) liegt außerhalb
(`docs/data-model.md:201`, `:200`; `deploy/nas/rsyncd.example.conf` Modul `[medien]` zeigt auf `.../tobibox/medien`).
Innerhalb von `medien/` gilt:

| Was | Warum nicht | Fundstelle |
|---|---|---|
| `medien/<serie>/.box/` (Box-Kopien, `001.mp3`, `stuecke.json`, `<folge>@<kennung>/`) | Stücke tragen Tags schon oder bewusst keine (P57). `stuecke.json` hält die Bytes jedes Stücks; ändert sich ein Stück, ist die Kopie kaputt (`kopie nicht vollständig`). `.box` ist keine Folge. | `docs/data-model.md:815`, `:846`; `docs/designs/schneller-start.md:154-157`; `boxkopie.py:468` |
| alle Namen mit `.` am Anfang (`.DS_Store`, `._*`, `.box`, `.loeschen-*`) | keine Folgen; Systemdateien | `docs/data-model.md:752`, `:791`; `dateien.py:143` |
| `medien/_upload/`, `_papierkorb/`, jeder Ordner mit `_` am Anfang | Upload im Aufbau (Staging, `*.part`); Papierkorb ist Ablage, keine Bibliothek | `media.py:82-84`; `eingang.py:1379`; `media.py:955-961` |
| Ordner `eingang` (egal welche Schreibweise) | Eingang, auch wenn jemand ihn in `medien/` anlegt | `media.py:84`; `rsyncd.example.conf` (exclude) |
| Ordner mit `@`, `#`, `$` am Anfang, `Thumbs.db`, `desktop.ini`, `@eaDir`, `#recycle`, `$RECYCLE.BIN`, `@Recycle` | QNAP- und Windows-Systemordner | `docs/data-model.md:791` |
| Dateien `*.part`, `*.tmp`, `*.<hex>.tmp`, `<name>@*` | HA-Zwischenstände (`schreibe_json_atomar` legt `.<hex>.tmp` an, Hörkopie `.m4a.part`, Cover `.<name>.<hex>.tmp`) | `dateien.py:48`; `hoerkopie.py:289`; `cover.py:268` |
| `cover*.jpg`, `cover*.png`, `folder.jpg`, `serie.json` | keine Audioendung, werden von rsgain ohnehin nicht gelesen; Cover sind HA-eigen | `docs/data-model.md:800` |
| `hoerkopien/<serie>/<kennung>.m4a` | liegt neben `medien/`, nicht in der Wurzel; es sind Kodier-Ergebnisse, keine Originale | `docs/data-model.md:199` |

Dateien, die der Lauf **nicht ganz neu** anfassen darf: Dateien, die noch geschrieben werden (PC kopiert von Hand per SMB nach `medien/`). HA verschiebt
aus dem Eingang mit Umbenennen (`dateien.verschiebe_ohne_ueberschreiben`, `eingang.py:1379-1392`), da ist die Datei sofort fertig. Handkopien sind nicht atomar:
darum Mindestalter, geprüft an Änderungszeit **und** ctime (SMB-Kopien behalten oft die alte Änderungszeit des Originals; die ctime setzt das Dateisystem beim Anlegen).

## b) Was passiert, wenn rsgain Bytes oder mtime des Originals ändert

rsgain schreibt per TagLib `file.save(...)` **an Ort und Stelle** (`src/tag.cpp:479-495` im rsgain-Repo); der mtime ändert sich dabei (außer mit `-p`, Custom-Modus).
Bytes ändern sich in jedem Fall (ID3v2-Rahmen kommt dazu, oft einige hundert Byte bis KB; wenn schon Padding da ist, kann die Größe gleich bleiben, **ungeprüft**).

| Stelle | Wirkung | Fundstelle |
|---|---|---|
| **Box-Kopie (HA)** | `quelle` (`bytes`, `mtime_ns`) passt nicht mehr: Alle 10 min (`medien/pruefen`) merkt HA „Original veraltet“, nimmt die Folge **zuerst** aus `kopien` (neue Auswahl sofort), löscht `.box/<folge>/` 10 s später und baut **neu** (Dekodieren und Kodieren der ganzen Folge, jetzt mit Tags in jedem Stück). Zwischen Entfernen und Fertigbau fällt die Box auf das **Original** zurück, `rsync` holt es, wenn es nicht lokal ist. | `boxkopie.py:800-824`, `:920-935`; `schneller-start.md:179-188`; `media.py:940` |
| Bau läuft gerade, rsgain schreibt mitten drin | `lege_ab` vergleicht `quelle` unter der Serien-Sperre; stimmt es nicht: `VERALTET`, Kopie wird verworfen und neu gebaut. Kein Schaden. Lesen während des Schreibens kann ein Stück kaputt machen; dann greift die Plausibilitätsprüfung (`unplausibel`) oder `VERALTET`. | `boxkopie.py:448-461`; `schneller-start.md:150` |
| **Hörkopie (HA, Audio-Ansicht)** | Kennung ist `sha1(folge|track|bytes|mtime_ns)`: neue Kennung, neue `.m4a` wird beim nächsten Hören kodiert; die alte ist Waise und wird beim Start geräumt. | `hoerkopie.py:84-86`, `:263-269`, `:327-345` |
| **`medieninfo`** | Dauer ist je Serie und Folge gespeichert (`setze_dauer`), **nicht** nach Dateistatistik: keine neue Messung, Dauer bleibt gleich (Tags ändern die Dauer nicht). Der Store `boxkopie` hat `quelle` (siehe oben). | `medieninfo.py:95`, `:225-265`; `dauer.py` (kein `stat`) |
| **Format-/Kopierschutzprüfung** | `pruefung_signatur` (mtime, Größe) ändert sich: HA prüft die Folge einmal neu. Harmlos. | `media.py:366-371`, `:1043-1049` |
| **Cover und `serie.json`** | Cover wird nicht aus Tags neu gebaut, wenn `cover.jpg` schon da ist (Name/Größe/mtime der **Bilddatei** zählen, nicht die der MP3). `serie.json` bleibt gleich. **Ungeprüft:** ob HA bei neuem `mtime` der MP3 das automatische Cover neu zieht. | `cover.py:225` |
| **Eingang, Duplikaterkennung** | Index über `pruefsumme` (ffprobe); `_index_treffer_alle` vergleicht die Größe. Eine getaggte Datei hat eine andere Größe: ein später hochgeladenes, ungetaggtes Duplikat wird evtl. nicht mehr als Duplikat erkannt. Niedrig. | `eingang.py:640-672` |
| **Box-Sync (rsync)** | `rsync` ohne `--checksum`, Quick-Check Größe plus mtime: Jede getaggte Datei, die auf der Box liegt, wird **ganz neu übertragen** (über `--temp-dir`, dann Umbenennen). | `box/src/tobibox/sync.py:36`, `:820`, `:1773` |
| **Dauer-Speicher auf der Box** | Schlüssel (Größe, mtime): geänderte Datei wird einmal neu geöffnet. | `docs/data-model.md:325` |
| **Auswahl, Größe, 25 %, `kein_platz`** | (1) Die Auswahl rechnet `bytes` aus `stat`; ein paar KB Unterschied je Datei sind Rauschen. (2) **Der Trockenlauf zählt „Total transferred file size“ = die volle Größe aller geänderten Dateien**; er rechnet die ersetzten alten Versionen nicht ab. Liegen also viele Originale auf der Box, kann `bytes_noetig` über `frei + geplantes_Löschen − Reserve (200 MB)` liegen: Abbruch mit `kein_platz`, obwohl nach dem Ersetzen genau gleich viel belegt wäre. (3) Die 25-%-Grenze gilt für **Löschungen**; geänderte Dateien sind keine. Fällt die Kopie weg (siehe oben), löscht die Box die Stücke (`.box/…`); ob das in die 25 % zählt, hängt an `loesch_bytes_grenze` (ohne Art `r`). **Ungeprüft**, im Stufenlauf beobachten. | `sync.py:802-808`, `:1144-1161`, `:968-985`; `auswahl.py:419`, `:758` |
| **Datei wird gerade gespielt** | Der Sync nimmt die von MPD gemeldete spielende Datei aus (`--exclude`); ohne Auskunft von MPD wird nichts gelöscht. Sie wird beim nächsten Lauf nachgezogen. | `sync.py:787-812`, `:1553` |
| **Datei wird gerade geholt, rsgain schreibt** | rsync liest eine sich ändernde Datei: Übertragung kann mit Prüfsummen-Fehler (rsync wiederholt automatisch) oder als unvollständig enden; beim nächsten Lauf passen Größe/mtime nicht, sie wird noch einmal geholt. Kein Dauerschaden (rsync schreibt über `--temp-dir`). **Ungeprüft** am echten NAS. | `sync.py:820` |
| **HA liest, rsgain schreibt** | HA liest über SMB (`ffprobe`, ffmpeg). In-place-Schreiben ist nicht atomar: ein Lesen mittendrin kann einen Fehlversuch geben (`ffprobe` Fehler, `kodieren_fehlgeschlagen`); Wiederholung nach 6 h oder neue Prüfung. Das Mindestalter hilft dagegen **nicht**: HA kann eine alte Datei jederzeit lesen. Es gibt nur die Verwerfung durch `VERALTET` und die Wiederholung. Dass nur ein Lauf gleichzeitig schreibt, verhindert `flock`. | `schneller-start.md:197` |
| **Rückfall der Box ohne Kopie** | Während des Neubaus (Minuten bis Stunden, je Folge) spielt die Box das Original. Ist es lokal ersetzt (Art `r`), muss sie es **erst holen** (bis etwa 180 MB je Folge). | `schneller-start.md:260`, `:179-185` |

## c) rsgain, aus den Quellen

Quelle: `github.com/complexlogic/rsgain` (**nicht** `complex-sw`; die gibt es nicht), Man-Page `docs/rsgain.1` (2026-09-16), `README.md`, Quelltext.

- **Letzte Version:** v3.8, veröffentlicht 02.09.2026. Linux-amd64-Paket: `rsgain_3.8_amd64.deb`, 527328 Byte, SHA-256 `4ee99636264f360c17d419ca6a03426b05cd98a3c66907b0152e273736a73020` (Angabe der GitHub-API).
- **08.12.: .deb braucht libswresample6 (FFmpeg 8), trixie hat es nicht; umgestellt auf den statischen Linux-Build (FFmpeg 9), gleiche Version 3.8.** Asset `rsgain-3.8-Linux.tar.xz`, 1915052 Byte, SHA-256 `4939de3b2022a50edc0751343b10a791ea8c1c9ca6505012f21413bf8de365a0` (Angabe der GitHub-API). Das `.deb` oben gilt nicht mehr.
- **Offizielles Dockerfile gibt es doch** (README „Docker“): `FROM debian:trixie`, lädt dasselbe `.deb` (`ARG VERSION=3.8 ARCH=amd64`), `ENTRYPOINT rsgain`. Die Annahme im Design („kein offizielles Bild“) stimmt für ein fertiges **Bild**; ein Dockerfile liegt im Repo.
- **Easy-Modus** (`rsgain easy [OPTIONEN] VERZEICHNIS`): läuft rekursiv, nimmt **jeden** Unterordner (`recursive_directory_iterator`, kein Filter für `.`-Ordner, `src/easymode.cpp:850`). Optionen: `-q`, `-S`, `-m n`, `-p preset`, `-O`. **Es gibt keine Option zum Ausschließen von Ordnern.** Voreinstellung: −18 LUFS, **Album-Tags an**, Sample-Peak, Clip-Schutz nur bei positivem Gain, großgeschriebene Tags, ID3v2-Version behalten (sonst 3), Opus: Standard-RG-Tags. Track-Modus: Preset `-p no_album` (liegt dem Paket bei). Das Ziel −18 kann man im Easy-Modus nicht auf der Kommandozeile setzen, nur über Preset (`TargetLoudness`); Voreinstellung ist −18.
- **Custom-Modus** (`rsgain custom [OPTIONEN] DATEIEN...`): Dateiliste auf der Kommandozeile, kein Rekursieren. Optionen u. a. `-s i` (schreiben; Voreinstellung ist `-s s`, nur messen, **nichts** schreiben), `-S`, `-l -18`, `-c p`, `-a` (Album, aus lassen), `-p` (mtime erhalten), `-I keep|3|4`, `-o d|r|s|t|a`, `-q`, `-O` (Messwerte nach stdout). Voreinstellung Clip-Schutz: keiner (`n`).
- **`-S`:** prüft nur, ob `REPLAYGAIN_TRACK_GAIN` da ist; es prüft nicht, ob der Wert zum Ziel passt. Bei Album-Modus gilt „eine ungetaggte Datei im Ordner → alle scannen“; ohne `-a` kein Problem.
- **Track oder Album:** Easy: Album an, mit `-p no_album` Track. Custom: Track, außer mit `-a`.
- **MP3-Tags:** ID3v2, TXXX-Rahmen `REPLAYGAIN_TRACK_GAIN`, `_TRACK_PEAK`, `_TRACK_RANGE`, `_REFERENCE_LOUDNESS` (`src/tag.cpp:156-162`, `:479-495`). Version: vorhandene behalten, sonst ID3v2.3. ID3v1 und Audiostrom bleiben. Das passt zu `ffprobe` in HA (`boxkopie.py:342`, Schlüssel kleingeschrieben) und zu MPD.
- **Andere Formate:** m4a (MP4-Atome, `----:com.apple.iTunes:`), flac und ogg (Vorbis-Comment), opus (Standard-RG-Tags, Kopf-Gain auf 0; Modus `r` schreibt `R128_*`). `m4b` und `aac` stehen **nicht** in der Liste der Man-Page; `wav` schon.
- **Atomar?** Nein. TagLib `save()` schreibt in die vorhandene Datei, wächst der Tag über das Padding, wird der Rest der Datei verschoben (Neuschreiben im selben Inode). Ein Abbruch mitten drin kann eine Datei beschädigen. Die Man-Page sagt dazu nichts (aus dem Quelltext und TagLib-Verhalten abgeleitet, **ungeprüft** auf dem NAS).
- **Trockenlauf:** Ja, Custom `-s s` (Voreinstellung) misst und schreibt nichts. Zählmodus gibt es nicht; `-O` gibt Messwerte aus. **Ungeprüft:** ob `-S` im Modus `-s s` bereits getaggte Dateien überspringt und still bleibt.
- **Dauer:** Die Messung dekodiert die ganze Datei. Eine Zahl für den N5095 habe ich nicht; Größenordnung 50 bis 200 mal Echtzeit je Kern (**Annahme**, vor dem Großlauf an einer Handvoll Dateien messen).

## d) Audioformate der Bibliothek

`mp3, m4a, m4b, aac, flac, ogg, opus, wav` (`docs/data-model.md:755`; `const.ENDUNGEN`). Die rund 1425 langen Originale sind mp3. Eine Box-Kopie haben bisher nur etwa 89 Einzeldatei-Folgen (mp3, ab `BOXKOPIE_AB_BYTES`, `schneller-start.md:129`); nur diese werden beim Taggen neu gebaut.
rsgain kann davon mp3, m4a, flac, ogg, opus, wav; nicht m4b und aac. Der Entwurf taggt `mp3 m4a flac ogg opus`.
