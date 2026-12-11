# Lautheitsangleich AP 3.9: Änderung an D6 (Entwurf)

Stand 07.12.2026. Ergänzt `docs/designs/box-software.md` D6 und AP 3.9. Ändert **keinen** Vertrag; D6 selbst ist nach der Abnahme anzupassen (Custom-Modus, Version 3.8, P57; siehe Abschnitt 8).
Grundlage: `fakten.md`, Review `review_goldfisch.md`. Offene Punkte stehen als **Frage an Tobias**.

## 1. Was sich gegenüber D6 ändert

1. **Custom statt Easy-Modus.** Easy-Modus hat keine Ausschlussliste und geht in jeden Unterordner, auch in `.box/` und `_papierkorb/` (`fakten.md` a und c).
   `lautheit.sh` sucht die Dateien selbst (`find`, mit Ausschlüssen und Mindestalter) und gibt sie an `rsgain custom` weiter. Sonst bleibt D6: `-S`, −18 LUFS, Track, feste Version.
2. **Repo:** `complexlogic/rsgain`. **Version:** v3.8 (02.09.2026), statischer Linux-Build (`rsgain-3.8-Linux.tar.xz`, amd64; nicht das `.deb`, siehe `fakten.md`, 08.12.), SHA-256 im Dockerfile. Das Basisbild `debian:trixie-slim` ist mit Digest festgenagelt.
3. **Kein cron, sondern eine Schleife als PID 1** (`entrypoint.sh`, alle `INTERVALL_S` = 900 s). Grund: Nur so erreicht ein Stopp-Signal den laufenden Lauf (Abschnitt 4). Die Datei `crontab` aus AP 3.9 entfällt; der Takt von 15 min bleibt.

## 2. Welche Dateien

- Wurzel: nur `/medien` (die Freigabe `medien/`). Nie `eingang/`, `hoerkopien/`, `export/`, `releases/`.
- Endungen (ohne Groß-/Kleinschreibung): `mp3`, `m4a`, `flac`, `ogg`, `opus`. Nicht `m4b`, `aac` (rsgain kennt sie nicht), nicht `wav`. Die Endungsliste schließt auch `.part` und `.tmp` aus.
- **Ausgeschlossen:** *Ordner*, deren Name mit `.`, `_`, `@`, `#` oder `$` beginnt (damit `.box`, `_upload`, `_papierkorb`, `@eaDir`, `#recycle`, `$RECYCLE.BIN`), und der Ordner `eingang` (egal welche Schreibweise);
  *Punkt-Dateien* (`.DS_Store`, `._*`). Normale Dateien, deren Name mit `_`, `#`, `@` oder `$` beginnt, zählen mit.
- **Mindestalter** 30 min, geprüft an **Änderungszeit und ctime** (`-mmin +N -cmin +N`): Eine per SMB kopierte Datei behält oft die alte Änderungszeit; die ctime setzt das Dateisystem beim Anlegen. Das Mindestalter schützt vor halb kopierten Dateien, **nicht** vor HA, das eine alte Datei liest (dort greift die Verwerfung `VERALTET`).
- **Zustandsdatei** `/state/lautheit.state` in einem benannten Docker-Volume (**nicht** auf der Freigabe): eine Zeile je Datei, Tab-getrennt: Pfad, Größe, Änderungszeit, Ergebnis (`getaggt` oder `fehler:<n>`).
  Stimmen Pfad, Größe und Zeit und steht dort `getaggt`, wird die Datei **nicht gelesen**. Eine von HA ersetzte Datei hat andere Größe/Zeit und wird neu geprüft. Nach jedem erfolgreichen Stapel (nur bei `PROBE=0`) wird jede Datei neu geprüft und eingetragen:
  Tag da: `getaggt`, sonst Fehlzähler +1. Nach **3** Fehlern wird die Datei übersprungen, bis sich Größe oder Zeit ändern; das Protokoll nennt das einmal je Lauf in einer Zusammenfassung (`Zustand: …`). Geschrieben wird atomar (tmp + `mv`), nach **jedem** Stapel, also übersteht der Zustand einen Stopp.
  `PROBE=1` trägt nichts als `getaggt` ein, was nicht wirklich schon getaggt war. Ohne beschreibbaren `/state` läuft der Lauf mit Warnung und ohne Zustand (dann liest jeder Lauf wieder alle Dateien).
- **Nur Dateien ohne Tag** (Vorfilter vor den Deckeln, nur für Dateien ohne Zustandseintrag): Ein billiger Tag-Test je Datei sucht ohne Groß-/Kleinschreibung nach `replaygain_track_gain` im ersten 1 MiB und in den letzten 256 KiB (Nullbytes werden vorher entfernt; bei einem ID3v2-Kopf wird der ganze Tag durchsucht, höchstens 16 MiB).
  Das deckt ID3-TXXX, Vorbis-Kommentare (flac, ogg, opus) und das m4a-Atom `----:com.apple.iTunes:replaygain_track_gain`. `rsgain -S` bleibt als zweite Sicherung.
  Grenze (behoben 08.12.): Ein ID3-Rahmen in UTF-16 und ein Tag hinter dem ersten MiB (großes Cover) wurden nicht gefunden; rsgain `-S` übersprang solche Dateien still, sie landeten im Fehler-Merker (Befund im Abschnitt „Einrichtung am NAS“). Jetzt entfernt der Test die Nullbytes vor dem `grep` und liest bei einem ID3v2-Kopf die Tag-Größe (Bytes 6 bis 9, synchsafe, plus Kopf und Footer), gedeckelt auf 16 MiB. Dateien im Zustand `X` (nach 3 Fehlern) bekommen im Schritt 4 trotzdem diesen Tag-Test: Tag da, dann `getaggt`; sonst bleiben sie übersprungen und gehen nicht an rsgain. rsgain/TagLib schreiben Latin-1 für diesen Namen.

## 3. Der Aufruf

```
nice -n 19 ionice -c3 rsgain custom -q -S -s i -l -18 -c p -I keep -O <höchstens 5 Dateien>
```

- `-s i` schreibt (bei `PROBE=1` stattdessen `-s s`, nur messen), `-l -18` Ziel, `-c p` Clip-Schutz nur bei positivem Gain wie im Easy-Modus, `-I keep` ID3v2-Version behalten, **kein** `-a` (Track).
- Der Custom-Modus ist einfädig. `nice` und `ionice` nur, wenn vorhanden (`ionice` kann im Container wirkungslos sein).
- Stapel zu **5** Dateien; zwischen den Stapeln prüft das Skript, ob ein Stopp angefordert ist.
- rsgain 3.8, `rsgain-3.8-Linux.tar.xz` (statisch), SHA-256 `4939de3b…65a0`. (08.12.: .deb braucht libswresample6 (FFmpeg 8), trixie hat es nicht; umgestellt auf den statischen Linux-Build (FFmpeg 9), gleiche Version 3.8.)
- Opus: Standard-RG-Tags (`-o d`, Voreinstellung).

## 4. Sichere Voreinstellungen und Stopp

- **`PROBE=1` ist Voreinstellung** in Skript und `compose.yaml`: Es wird nichts geschrieben, bis Tobias `PROBE: "0"` setzt (`lautheit.md`, Abschnitt 5).
- **Zahlenwerte** (`MIN_ALTER_MIN`, `MAX_DATEIEN`, `MAX_BYTES`, `PROBE`) werden geprüft. Leer oder keine Zahl: Abbruch mit Code 2, es wird nichts geschrieben.
- **Deckel je Lauf:** `MAX_DATEIEN` (Voreinstellung 5) und `MAX_BYTES` (2 GiB; mindestens eine Datei kommt immer dran, auch wenn sie größer ist). Beide zählen **nach** dem Tag-Filter, jeder Lauf macht also mit den nächsten ungetaggten Dateien weiter.
- **Stopp während des Schreibens:** TagLib schreibt in der vorhandenen Datei; ein harter Abbruch mitten im Schreiben kann sie beschädigen. Darum: `entrypoint.sh` gibt SIGTERM an `lautheit.sh` weiter, das den laufenden Stapel zu Ende schreibt und keinen neuen beginnt;
  `stop_grace_period: 15m`; Stapel zu 5 Dateien. Regel für Tobias: **Container nur stoppen oder neu erstellen, wenn im Protokoll „Lauf Ende“ steht.** Bei Stromausfall oder hartem NAS-Neustart bleibt das Restrisiko (Frage an Tobias 4, Sicherung).
- **Läuft nicht als root:** `PUID`/`PGID` (nicht 0) in `compose.yaml`; `entrypoint.sh` startet jeden Lauf mit `setpriv`. `no-new-privileges`, Protokollgrenze 10 MB × 3, Mount ohne Anlegen des Quellpfads (`create_host_path: false`).
- Fehler von `find` stehen im Protokoll (`FEHLER bei der Suche`) und machen den Lauf rot.

## 5. Erster großer Lauf: Ausrollen und Kosten

Zahlen: Etwa **89** Einzeldatei-Folgen haben heute eine Box-Kopie; rund **1425** lange mp3-Originale gibt es insgesamt. Eine Kopie wird nur neu gebaut, wenn ihr Original getaggt wird, also **etwa 89 Folgen, nicht 1425**.
Alle anderen langen Originale bekommen ihre Kopie später **einmal und gleich mit Tags**, wenn sie vorher getaggt wurden.

1. **HA:** Jede der ~89 Folgen mit Kopie wird als „veraltet“ erkannt und neu gebaut (dekodieren, kodieren, ablegen), einzeln in der Schlange. Dauer **ungemessen**; Tempo aus dem Bestandslauf S3 ablesen.
   Läuft der HA-Bestandslauf gleichzeitig, baut er Kopien, die der nächste Lauf sofort wieder „veraltet“ macht: doppelte Arbeit. Besser **erst taggen, dann Kopien bauen lassen**, oder die ~89 als eigene Stufe zuerst.
2. **Box 1:** Während eine Folge ihre Kopie verliert, fällt die Box auf das **Original** zurück. Liegt es dort nicht (Art `r`), wird es **ganz geholt**: bei ~89 Folgen mit bis ~180 MB sind das **bis rund 16 GB**, danach wieder gelöscht. Alle übrigen getaggten Originale auf der Box werden **einmal ganz neu übertragen**. Hotspot-Volumen ist egal; Zeit und Akku zählen.
3. **`kein_platz`:** Der rsync-Trockenlauf zählt die volle Größe aller geänderten Dateien als Bedarf. Ob eine Stufe passt, hängt am freien Platz der Box, nicht an der Dateizahl. Darum der Byte-Deckel. Regel: Stufe ≤ freier Platz der Box minus 200 MB Reserve (in HA je Box ablesen).
   Ob die entfallenden Kopien-Stücke unter `.box/` in die 25-%-Grenze zählen, ist **ungeprüft**; Probe mit einer Folge, dann Sync-Protokoll prüfen.
4. **Hörkopie (HA):** Jede getaggte Datei bekommt eine neue Kennung; die `.m4a` wird beim nächsten Hören neu kodiert, die alte geräumt. Nur Zeit, kein Schaden.
5. **Spielende Folge:** Der Sync nimmt die spielende Datei aus. Beim Wechsel Kopie → Original während des Hörens kann die Box die Quelle wechseln (Position, Pause, Meldung): in Stufe 1 an **einer** Folge mit Kopie **während der Wiedergabe** beobachten, nie bei Kinder-Nutzung.
6. **Box 2:** gleiche Wirkung, sobald sie die Dateien hat.
7. **rsgain selbst** dekodiert jede Datei einmal, einfädig, mit `nice 19`. Dauer **ungemessen** (Annahme 50 bis 200× Echtzeit; für ~1425 Dateien zu 1 bis 3 h Hörzeit: Tage, nicht Stunden). **Vor Stufe 2 an 5 Dateien messen.**
8. **Lautstärkesprung:** Während der Stufen sind getaggte Dateien −18 LUFS, ungetaggte −6 dB (`replaygain_missing_preamp`); das kann hörbar springen (Frage 6).
9. **MPD liest die Tags?** rsgain schreibt `REPLAYGAIN_TRACK_GAIN` in Großbuchstaben. MPD vergleicht nach meinem Wissen ohne Unterscheidung (ungeprüft). **Prüfschritt am Pi** in Stufe 1 (`lautheit.md`).

**Ausrollen in Stufen** (Schritte mit Prüfung in `docs/betrieb/lautheit.md`): Probe (`PROBE=1`) → 5 Dateien schreiben → eine Folge mit Kopie, Beobachtung → 20 → Bytes/Dateien erhöhen → ohne Deckel.

## 6. Trockenlauf und Zählen

- **Trockenlauf:** `PROBE=1` ruft `rsgain custom -S -s s` (schreibt nichts). Das Protokoll nennt vorher `Kandidaten` (nach Ausschluss und Alter), `gewaehlt` (ohne Tag, nach Deckeln) und die Bytes. Es misst trotzdem jede gewählte Datei.
- Ein Zählmodus ohne Messen fehlt in rsgain; den Zähler `Kandidaten` und `gewaehlt` liefert der Tag-Test des Skripts.
- **Ungeprüft:** Ausgangscode von rsgain, wenn alle Dateien schon Tags haben (Prüfschritt am Gerät). Der Tag-Filter vorher verhindert diesen Fall im Normalbetrieb.
- Lesekosten: Der Tag-Test liest je Datei bis 1,25 MiB. Ohne Merker wären das bei ~5000 Dateien rund 6 GB alle 15 min. Mit der Zustandsdatei liest ein Dauerlauf nur neue oder geänderte Dateien (das Protokoll zeigt `Tagtest=<Zahl>`); der erste Lauf nach dem Anlegen liest einmal alle.

## 7. Protokoll und Beweis, dass es läuft

- Container-Protokoll (Container Station, „Protokoll“; `docker logs`): je Lauf `Lauf Start: Kandidaten=… gewaehlt=… Bytes=… Probe=…`, die rsgain-Ausgabe, `Lauf Ende: OK|FEHLER|GESTOPPT (… s)`. Ein Lauf ohne neue Dateien ist kurz.
- **Beweis für Tobias:** (1) Schlusszeile alle 15 min; (2) am Mac eine Datei prüfen: `ffprobe -hide_banner -show_entries format_tags datei.mp3` zeigt `REPLAYGAIN_TRACK_GAIN`; (3) der nächste Lauf wählt andere Dateien (`gewaehlt`), die erste bleibt unverändert.
- Fehler von rsgain (kaputte Datei) machen die Schlusszeile `FEHLER`; der Lauf macht mit den übrigen Stapeln weiter. Eine Datei, die dreimal nicht getaggt werden konnte, wird übersprungen, bis sich Größe oder Zeit ändern (Zustandsdatei, Abschnitt 2); das Protokoll fasst sie je Lauf zusammen.

## 8. Fragen an Tobias

**Frage an Tobias 1 (Umfang und Reihenfolge).** Wie soll der erste Durchgang laufen?
- (a) Erst alles taggen, **danach** HA die Kopien bauen lassen (HA-Bestandslauf bis dahin ruhen): wenig doppelte Arbeit, die ~89 vorhandenen Kopien werden einmal neu gebaut.
- (b) Zuerst die ~89 Folgen mit Kopie als eigene Stufe, dann der Rest.
- (c) Nur mp3 zuerst (deckt die ~1425 langen Dateien, geringeres Risiko), andere Formate später.
Kosten: ~89 Neubauten und bis ~16 GB Neuholen auf Box 1; Dauer des Taggens Tage. **Empfehlung:** (a) mit (c), in Stufen nach Serien, nachts, Box am Strom.

**Frage an Tobias 2 (Rückfall aufs Original, bleibt wie gestellt).** Ist es in Ordnung, dass die Box während des Neubaus einer Kopie (1 bis 3 h je Folge, wenn nicht mehr) das Original spielt und es evtl. erst ganz holt (bis ~180 MB)?
Ja: nachts, Box am Strom. Nein: zuerst ein HA-Paket „Original getaggt, Kopie bleibt gültig“ (Änderung an Schneller Start, Design und Vertrag, **nicht** Teil dieses Auftrags).

**Frage an Tobias 3 (Mindestalter und Takt).** Mindestalter 30 min (Änderungszeit und ctime) und Takt 15 min: Eine von Hand kopierte Datei wird nach 30 bis 45 min getaggt. Hat die Box sie vorher geholt, wird sie einmal nachübertragen (in D6 hingenommen). Passt das, oder lieber 60 min?

**Frage an Tobias 4 (Sicherung).** Gibt es vor dem ersten Schreiblauf einen **QNAP-Snapshot oder eine Sicherung** von `medien/`? Taggen ist ohne Rückweg (`-s d` entfernt nur die Tags, repariert aber keine beschädigte Datei). Wer macht sie, und wann?

**Frage an Tobias 5 (Formate).** Welche Formate liegen wirklich in `medien/`? Zählbefehl (am NAS-Terminal oder Mac, Pfad anpassen):
`find <Pfad-zu-medien> -type f \( -iname '*.mp3' -o -iname '*.m4a' -o -iname '*.m4b' -o -iname '*.aac' -o -iname '*.flac' -o -iname '*.ogg' -o -iname '*.opus' -o -iname '*.wav' \) | sed 's/.*\.//' | tr 'A-Z' 'a-z' | sort | uniq -c`
Sind m4b/aac dabei, bleiben sie ohne Tags (−6 dB). Opus: Liest MPD die Standard-RG-Tags? (Prüfung am Pi.)

**Frage an Tobias 6 (Lautstärkesprung).** Während der Stufen sind getaggte Dateien auf −18 LUFS, ungetaggte um 6 dB leiser. Ist dieser Sprung zwischen Folgen für die Kinder in Ordnung? Sonst nur serienweise taggen.

**Frage an Tobias 7 (Zeitpunkt und wer schaut).** Wann (Nacht, Box am Strom, beide Boxen an?) und wer beobachtet (HA-Technik-Seite „veraltet/neu gebaut“, Sync-Protokoll, Box 1, Container-Protokoll)? Stufe 1 braucht dich einmal am Gerät.

**Frage an Tobias 8 (Box 2).** Soll Box 2 mit abgestimmt werden (Stand der Auswahl dort, gleiche Wirkung)? Oder erst Box 1 abnehmen, dann Box 2?

**Offen für D6 nach der Abnahme:** Custom-Modus, Version 3.8, P57 („HA baut sofort“; der Satz „erst wenn getaggt“ in D6 ist überholt), Wegfall von `crontab`.

## 9. Nicht Teil dieses Auftrags

Änderungen an HA, Box, Verträgen oder angenommenen Designs. Ein Schutz in HA (Frage 2) wäre ein eigenes Paket.

## Entscheidungen der Projektleitung (07.12.)

Nach dem Goldfisch-Review (`review_goldfisch.md`, 21 Befunde):

1. Getaggte Dateien werden **vor** den Deckeln ausgefiltert (billiger Tag-Test, `-S` als zweite Sicherung).
2. `PROBE=1` ist Voreinstellung in Skript und `compose.yaml`; Schreiben nur nach bewusstem `PROBE=0`.
3. Das Mindestalter prüft Änderungszeit **und** ctime.
4. Stopp während des Schreibens: SIGTERM-Behandlung, `stop_grace_period` 15 min, Stapel zu 5; Container nur nach „Lauf Ende“ stoppen.
5. Zahlen richtiggestellt: ~89 Folgen mit Box-Kopie werden einmal neu gebaut; 1425 ist die Zahl der langen mp3-Dateien.
6. Byte-Deckel `MAX_BYTES` neben `MAX_DATEIEN`; beide nach dem Tag-Filter.
7. Mittlere und niedrige Befunde sind eingearbeitet: Zahlenprüfung (fail-closed), `find`-Fehler im Protokoll, einheitliche Ausschlüsse, `nice`/`ionice`, kein root (PUID/PGID), Basisbild mit Digest, Protokollgrenzen, Modellname entfernt.
8. Fragen 1 und 3 neu gefasst, Fragen 4 bis 8 ergänzt (Sicherung, Formate, Zeitpunkt, Lautstärkesprung, Box 2); Frage 2 bleibt.
9. Dieser Abschnitt hält die Entscheidungen fest.
10. **Zustandsdatei statt Dauerlesen:** Ein kleiner Zustand im Container-Volume `/state` (Pfad, Größe, Änderungszeit, `getaggt` / `fehler:<n>`) erspart das Lesen schon geprüfter Dateien (~6 GB alle 15 min wären zu viel). Schlüssel Größe plus Zeit; nach 3 Fehlern wird die Datei übersprungen, bis sich Größe oder Zeit ändern; atomar geschrieben, nach jedem Stapel; `PROBE=1` trägt nichts als `getaggt` ein. (Als PL-Entscheidung 10 geführt.)

## Antworten von Tobias (08.12.)

- **Frage 1 (Reihenfolge):** (a) mit (c). Erst alle mp3 in Stufen taggen, danach baut HA die Kopien neu; andere Formate später. HA hat keinen Schalter zum Ruhen des Bestandslaufs; Kopien, die HA bis zum Taggen baut, werden einmal mehr gebaut. Das ist hingenommen.
- **Frage 2 (Rückfall aufs Original):** Ja, in Ordnung. Kein HA-Paket „Kopie bleibt gültig“.
- **Frage 3 (Mindestalter und Takt):** 30 min und 15 min bleiben.
- **Frage 4 (Sicherung):** Es gibt schon eine Sicherung von `medien/`. Kein eigener Snapshot nötig.
- **Frage 6 (Lautstärkesprung):** In Ordnung.
- **Frage 7 (Zeitpunkt):** Alles nachts, auch Stufe 1; Prüfung am Morgen gemeinsam im Chat.
- **Frage 8 (Box 2):** Entfällt. Es gibt keine Box 2 und noch keinen fertigen Prototyp; „Box 1“ ist Tobias' Entwicklungsboard, Kinder hören noch nicht darauf. Die fertigen Boxen holen später alles einmal mit Tags. Damit sind auch Rücksichten auf Kinder-Nutzung (Fragen 2, 6, Abschnitt 5 Punkt 5) gegenstandslos.
- **Frage 5 (Formate):** Zählung am 08.12. (HA-Terminal, ohne `.box`): 22524 mp3, 10 wav, 6 ogg, 5 m4a, 2 flac; kein m4b, aac oder opus.
  Folgen (PL): Die 13 Dateien in ogg, m4a und flac laufen einfach mit; eine eigene Stufe „nur mp3“ (Option c) lohnt nicht. Die 10 wav bleiben ohne Tags (−6 dB), das Skript nimmt wav nicht auf.
  **Neue Größenordnung:** 22524 statt der in Abschnitt 6 angenommenen ~5000 Dateien. Der erste Tag-Test liest einmal rund 27 GB (22524 × 1,25 MiB), danach nur Neues (Zustandsdatei). Mit dem Deckel 5 Dateien je 15 min wären es 480 am Tag, also rund 47 Tage: Die Deckel werden nach Stufe 1 deutlich erhöht oder aufgehoben (Ausrollen, Abschnitt 5). Wie lange rsgain wirklich braucht, zeigt die Messung an 5 Dateien in Stufe 1.

## Einrichtung am NAS (08.12.), Befunde

- **Hardlinks:** 11168 Dateien in `medien/` haben mehrere Namen. Die übrigen Namen liegen nur im Papierkorb der Freigabe `tobibox` (`@Recycle`, auch der alte entpackte Eingang). Außerhalb der Freigabe gibt es keine mehrfach verlinkten Dateien (Gegenprobe über Inodes: 0). Taggen ändert also nichts außerhalb von `tobibox`.
- **Rechte:** Ordner und Dateien in `medien/` sind für alle beschreibbar; der Lauf nutzt PUID 1000, PGID 100 (`everyone`), ohne die Admin-Gruppe (`--clear-groups`).
- **Bau:** Das `.deb` von rsgain 3.8 ließ sich auf Debian trixie nicht installieren (braucht `libswresample6`). Umgestellt auf den statischen Linux-Build derselben Version.
- **Docker-CLI am QNAP:** braucht `DOCKER_CONFIG` auf einen beschreibbaren Ordner (z. B. `/tmp/docker-<konto>`), sonst `mkdir …/container-station/homes/<konto>: permission denied`.
- **tar am QNAP:** Beim Entpacken des Tarballs scheitert `tar` mit `Cannot change mode ... Bad address` (QNAP-Kern, Docker 27.1.2-qnap, seccomp kennt den neuen chmod-Aufruf der trixie-glibc nicht); `chmod` aus coreutils geht. Darum streamt der Bau nur die Datei `rsgain` aus dem Archiv (`tar -xJO`), ohne Ordner und Rechte; `presets/` braucht nur der Easy-Modus.
- **Zählung richtiggestellt:** Die erste Zählung (22524 mp3) lief über die ganze Freigabe und hat den Papierkorb `@Recycle` mitgezählt (11234 mp3, die Hardlink-Zweitnamen). In `medien/` liegen **11290 mp3**, davon 182 in `_papierkorb` und `_upload` (ausgelassen); der Lauf zählt `Kandidaten=11108`. Die Lesekosten des ersten Tag-Tests und die Dauer halbieren sich entsprechend.
- **Probelauf (PROBE=1) am 08.12. bestanden:** Bau mit rsgain 3.8 (statisch, TagLib 2.3.1), Lauf 30 s (davon ~23 s Liste und Zustand, ~7 s Messung von 5 Dateien mit 82 MB, also grob 12 MB/s). `Tagtest=6 gewaehlt=5`: das Skript liest eine Datei mehr, als es wählt (es merkt erst an der sechsten, dass der Deckel voll ist); keine Datei war vorher getaggt. Messwerte plausibel (um −20 LUFS, Gain +1,7 bis +3,1 dB, kein Clipping). Nichts geschrieben.
- **Erster Schreiblauf (PROBE=0, 5 Dateien) am 08.12. bestanden:** `Lauf Ende: OK (27s)`. In der Datei steht `REPLAYGAIN_TRACK_GAIN` mit dem gemessenen Wert; Änderungszeit neu, Zahl der Hardlinks gleich (rsgain schreibt in die vorhandene Datei). Der Tag-Test im Container erkennt den Tag (GNU grep); Zustand `5 getaggt`. Hinweis: Busybox `tr` auf dem QNAP taugt nicht für die Prüfung von Hand, `od` und `comm` fehlen; `find` dort kennt kein `-cmin`.
- **Offen aus Stufe 1:** eine Folge mit Box-Kopie (Neubau in HA, Sync an Box 1) und der Pegel-Test am Pi (wendet MPD den Tag an?).
- **Ohne Deckel ab 08.12., 12:32 UTC (Entscheidung Tobias):** Die Deckel sollten vor `kein_platz` an Box 1, vor großem Schaden bei Fehlern und vor HA-Last schützen; mit Entwicklungsboard, bestandener Probe und Sicherung nicht nötig. Erster Lauf: Tag-Test über alle Dateien 13 min, `Kandidaten=11103 gewaehlt=11101` (2 Dateien hatten schon Tags; die 5 frisch getaggten waren noch jünger als 30 min), 94,6 GB. Erwartet einige Stunden.
- **Endergebnis des Laufs (08.12.):** 10986 Dateien getaggt, 122 mp3 als Fehler gemerkt (`fehler:<n>`), obwohl sie getaggt waren: Fehlalarm des Tag-Tests (Ordner: zwei „Was ist was“-Folgen, ein Hörspiel, drei Einzeldateien). Ursachen: (1) ID3v2.3 mit TXXX-Rahmen in UTF-16 (Nullbytes zwischen den Buchstaben, `grep` findet nichts); (2) eine mp3 mit ID3v2-Tag von rund 1,39 MB (Cover), der Tag-Text liegt bei Byte 1385072, hinter dem ersten MiB. rsgain `-S` erkannte den Tag und übersprang still, daher kein Eintrag in der `-O`-Ausgabe. Behoben im Skript (siehe Abschnitt 2); die 44 Dateien mit `fehler:3` heilen beim nächsten Lauf von selbst (`geheilt=<n>` in der `Zustand:`-Zeile). Das Docker-Image muss neu gebaut werden (`lautheit.sh` wird ins Image kopiert).
- **Fremde Tags neu geschrieben (08.12., Tobias' Entscheidung):** Die vorhandenen Tags stammten von einem unbekannten Programm. Alle 122 Dateien einmalig ohne `-S` mit −18 LUFS neu getaggt (`docker compose run` mit `rsgain custom -s i -l -18 -c p -I keep`, als PUID/PGID), RC=0. Ergebnis: Die „Was ist was“-Werte blieben fast gleich (das fremde Programm rechnete offenbar auch auf −18 LUFS), beim Hörspiel wichen sie bis etwa 0,5 dB ab. Offen: Neue Dateien mit fremden Tags überspringt `-S` weiter; ob sie künftig immer neu geschrieben werden, ist nicht entschieden. **Entschieden 11.12. (Tobias, B-005): ja**, neue Dateien mit fremden Lautheits-Tags werden neu gemessen und getaggt (Bau: Backlog B-005).

- **B-005 gebaut (11.12.):** Fremde Tags bei neuen Dateien: `lautheit.sh` ruft `rsgain` ohne `-S` auf und nimmt jede Datei ohne Zustandseintrag (Pfad, Größe, Zeit) in die Auswahl, auch mit vorhandenem Tag. Merker gegen die Endlosschleife ist die Zustandsdatei; „getaggt“ wird erst eingetragen, wenn der Tag da ist und sich Größe oder Zeit geändert haben (sonst Fehlzähler, nach 3 Fehlern heilt der Tag-Test wie bisher). Test: `box/tests/deploy/test_lautheit_nas.py`. Das Image muss neu gebaut werden.
