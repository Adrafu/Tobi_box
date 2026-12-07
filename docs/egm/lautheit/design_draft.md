# Lautheitsangleich AP 3.9: Änderung am angenommenen Design (Entwurf)

Stand 07.12.2026. Ergänzt `docs/designs/box-software.md` D6 und AP 3.9. Ändert **kein** angenommenes Design und keinen Vertrag.
Grundlage: `fakten.md` (gleicher Ordner). Offene Punkte stehen als **Frage an Tobias**.

## 1. Was sich gegenüber D6 ändert

1. **Custom statt Easy-Modus.** Easy-Modus hat keine Ausschlussliste und geht in jeden Unterordner, auch in `.box/` und `_papierkorb/` (`fakten.md` a und c).
   `lautheit.sh` sucht die Dateien selbst (`find`, mit Ausschlüssen und Mindestalter) und gibt sie an `rsgain custom` weiter. Sonst bleibt D6: `-S`, −18 LUFS, Track, feste Version.
2. **Repo-Name:** `complexlogic/rsgain` (in D6 steht nichts, im Auftrag stand `complex-sw`).
3. **Version:** v3.8 (02.09.2026), `.deb` für amd64, mit SHA-256 im Dockerfile festgenagelt. Ein offizielles Dockerfile gibt es (Debian trixie plus `.deb`); wir nehmen denselben Weg.

## 2. Welche Dateien

- Wurzel: nur `/medien` im Container (die Freigabe `medien/`). Nie `eingang/`, `hoerkopien/`, `export/`, `releases/`.
- Endungen (ohne Groß-/Kleinschreibung): `mp3`, `m4a`, `flac`, `ogg`, `opus`. Nicht `m4b`, `aac` (rsgain kennt sie nicht), nicht `wav` (nicht nötig).
- **Ausgeschlossen** (`find -prune`): Namen mit `.`, `_`, `@`, `#`, `$` am Anfang; `eingang`; `.box` (durch `.` gedeckt, zusätzlich eigene Prüfung); Dateien `*.part`, `*.tmp`, `*@*`; `Thumbs.db`, `desktop.ini`.
- **Mindestalter:** 30 min (`-mmin +30`, Wert `MIN_ALTER_MIN`). Grund: Handkopien vom PC per SMB sind nicht atomar; HA selbst verschiebt atomar und braucht es nicht.
- Dateien, die rsgain schon getaggt vorfindet, überspringt `-S` (nur Prüfung, ob `REPLAYGAIN_TRACK_GAIN` da ist).

## 3. Der Aufruf

```
rsgain custom -q -S -s i -l -18 -c p -I keep -O <Dateien>
```

- `-s i` schreibt, `-l -18` Ziel, `-c p` Clip-Schutz nur bei positivem Gain (wie Easy-Modus), `-I keep` ID3v2-Version behalten, **kein** `-a` (Track). `-O` druckt Messwerte nach stdout (Protokoll).
- Je `xargs`-Stapel höchstens 50 Dateien. Ein Lauf gleichzeitig (`flock`).
- rsgain-Version 3.8, `rsgain_3.8_amd64.deb`, SHA-256 `4ee99636…3020`. Ein Update der Version ist eine bewusste Änderung am Dockerfile.
- Opus: Standard-RG-Tags (`-o d`, Voreinstellung). **Frage an Tobias:** Gibt es Opus in der Bibliothek? Falls ja, prüfen, dass MPD sie so liest.

## 4. Erster großer Lauf: Ausrollen und Kosten

Was passiert, wenn alle ~1425 langen Originale (und die übrigen Dateien) getaggt werden (`fakten.md` b):

1. **HA:** Jede Folge mit Box-Kopie wird als „veraltet“ erkannt und **neu gebaut** (dekodieren, kodieren, ablegen), einzeln in der Schlange. Dauer: Folgen je 1 bis 3 h Hörzeit; Bau etwa so lang wie die bisherigen Bestandsläufe (**Annahme**, Tempo aus dem Bestandslauf S3 ablesen). Kopien gibt es höchstens 30 GB (`BOXKOPIE_KONTINGENT_BYTES`).
2. **Box 1:** Für jede Folge, die gerade ihre Kopie verliert, fällt die Box auf das Original zurück. Liegt das Original dort nicht (Art `r`), wird es **ganz geholt** (bis ~180 MB), nach dem Neubau der Kopie später wieder gelöscht. Alle übrigen getaggten Originale auf der Box werden **einmal ganz neu übertragen**. Über den Hotspot ist das Datenvolumen unbegrenzt (Notiz Hotspot), Zeit und Akku zählen.
3. **`kein_platz`:** Der Trockenlauf rechnet die Größe aller geänderten Dateien voll als Bedarf. Bei vielen Originalen auf der Box bricht der Lauf ab. Ein Stufenlauf (unten) vermeidet das.
4. **Box 2:** gleiche Wirkung, wenn sie die Dateien hat.
5. rsgain selbst: dekodiert jede Datei einmal. Dauer **ungemessen** (Annahme 50 bis 200× Echtzeit; bei ~1425 Dateien zu je 1 bis 3 h Hörzeit also Stunden bis ein bis zwei Tage; **vor dem Großlauf an 5 Dateien messen**).

**Stufenlauf:** `lautheit.sh` hat einen Deckel `MAX_DATEIEN` je Lauf (Voreinstellung 0 = ohne). Vorschlag für den Start: 20 je Lauf, Wert in `compose.yaml`.
Reihenfolge: `PROBE=1` (nur messen, nichts schreiben, Protokoll lesen) → `MAX_DATEIEN=5` ein Lauf → in HA und an Box 1 beobachten (Kopie neu, Sync, kein `kein_platz`) → hochsetzen → am Ende 0.
Weil `find` die Dateien in fester Reihenfolge liefert und `-S` getaggte überspringt, macht jeder Lauf mit dem Deckel einfach mit den nächsten weiter.

**Frage an Tobias 1:** Alles auf einmal oder nur die Hörspiele ohne Box-Kopie vorerst auslassen? Alles taggen heißt: alle ~1425 Kopien werden neu gebaut und alle getaggten Dateien auf der Box neu geholt. Ohne Tags bleiben Original und Kopie gleich laut (beide −6 dB, P57), kurze Titel mit Tags wären aber lauter als lange ohne. Mein Vorschlag: Stufenlauf wie oben, in Serien, nachts.
**Frage an Tobias 2:** Ist ein Ausfall der Box-Kopie während des Neubaus (Rückfall aufs Original, evtl. 180 MB Neuholen je Folge) in Ordnung, oder soll vor dem Großlauf ein Wunsch an HA, „Original getaggt, Kopie bleibt gültig“? (Letzteres wäre Änderung an Schneller Start, Design und Vertrag, **nicht** Teil dieses Auftrags.)
**Frage an Tobias 3:** Mindestalter 30 min und Takt 15 min in Ordnung? (Eine von Hand kopierte Datei wird dann nach 30 bis 45 min getaggt; wenn die Box sie vorher geholt hat, wird sie einmal nachübertragen, in D6 hingenommen.)

## 5. Trockenlauf und Zählen

- **Trockenlauf:** `PROBE=1` ruft `rsgain custom -S -s s` (Voreinstellung, schreibt nichts). Es misst trotzdem jede Datei (dauert wie der echte Lauf), zeigt aber, was passieren würde.
- **Zählen:** `lautheit.sh` meldet vor jedem Lauf die Zahl der Kandidaten (gefundene Dateien nach Ausschluss und Alter), nicht die Zahl der noch ungetaggten (das weiß nur rsgain). Ein reiner Zählmodus ohne Messen fehlt in rsgain.
- **Ungeprüft:** ob `-S` im Messmodus getaggte Dateien überspringt. In der Einrichtung als Prüfschritt (lautheit.md).

## 6. Protokoll und Beweis, dass es läuft

- Container-Protokoll (Container Station, „Protokoll“; `docker logs`): je Lauf eine Kopfzeile (`Lauf Start`, Zeit, Version, Kandidaten, Deckel, Probe), die rsgain-Ausgabe, eine Schlusszeile (`Lauf Ende`, Ausgangscode, Dauer). Ein Lauf ohne neue Dateien dauert nur das Lesen der Tags.
- **Beweis für Tobias:** (1) Schlusszeile alle 15 min; (2) am Mac eine Datei prüfen: `ffprobe -hide_banner -show_entries format_tags datei.mp3` zeigt `REPLAYGAIN_TRACK_GAIN`; (3) ein zweiter Lauf ändert nichts (Änderungszeit der Datei bleibt gleich).
- Gibt rsgain Fehler zurück (z. B. kaputte Datei), steht `FEHLER` in der Schlusszeile; der Lauf macht mit den übrigen weiter. Eine Fehlerdatei wird bei jedem Lauf neu versucht (Preis: etwas Rechenzeit).

## 7. Nicht Teil dieses Auftrags

Änderungen an HA, Box, Verträgen oder angenommenen Designs. Ein Schutz in HA gegen den Neubau (Frage 2) wäre ein eigenes Paket.
