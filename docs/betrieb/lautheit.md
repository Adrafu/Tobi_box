# Lautheitsangleich auf dem NAS einrichten (AP 3.9, D6)

*   **Status:** Stand 11.12.: gebaut und auf dem NAS in Betrieb, alle Dateien auf Box 1 getaggt, Pegel-Test am Pi bestanden (10.12.). Offen: Image-Neubau und erster Lauf mit fremden Tags (B-005), Neu-Tagging von 122 Dateien (B-092). Die Schritte unten sind die Anleitung; was davon schon gelaufen ist, steht im Backlog.
*   **Zielgruppe:** Tobias. Die Schritte am NAS kann nur er ausführen.
*   **Gehört zu:** `docs/designs/box-software.md` (D6, AP 3.9), `docs/egm/lautheit/design_draft.md` (Änderungen, Kosten, Fragen), `docs/egm/lautheit/fakten.md`.
*   **Dateien:** `deploy/nas/Dockerfile`, `lautheit.sh`, `entrypoint.sh`, `compose.yaml` (mit dem Volume `lautheit_state`).

Wo eine Angabe nicht sicher ist, steht **„bitte am Gerät prüfen“**.

## 1. Was der Container tut

Alle 15 Minuten sucht er in der Freigabe `medien/` nach Tondateien (`mp3`, `m4a`, `flac`, `ogg`, `opus`), die **älter als 30 Minuten** sind (Änderungszeit **und** ctime),
und noch **keinen** ReplayGain-Tag haben. Davon nimmt er je Lauf höchstens `MAX_DATEIEN` Dateien und `MAX_BYTES` Bytes und schreibt den Tag (Ziel −18 LUFS, je Titel, nicht je Album) in Stapeln zu 5 Dateien.

Er fasst **nie** an: Ordner mit `.`, `_`, `@`, `#` oder `$` am Anfang (`.box` mit den Box-Kopien, `_upload`, `_papierkorb`, `@eaDir`, `#recycle`), den Ordner `eingang`, Punkt-Dateien.
Den Eingang und `hoerkopien/` bindet er gar nicht erst ein.

**Zustand:** Damit er nicht jede Datei alle 15 Minuten neu liest, merkt er sich in einem Docker-Volume (`lautheit_state`, eingehängt als `/state`, **nicht** auf der Freigabe) je Datei Größe, Änderungszeit und Ergebnis (`getaggt` oder `fehler:<n>`).
Ändert HA eine Datei, gilt sie als neu und wird wieder geprüft. Eine Datei, die dreimal nicht getaggt werden konnte, wird übersprungen, bis sie sich ändert; das Protokoll zeigt das je Lauf in der Zeile `Zustand:`.
Löschst du das Volume, liest der nächste Lauf einmal alle Dateien (Tag-Test), sonst passiert nichts Schlimmes.

**Sicher ab Werk:** `PROBE: "1"` schreibt **nichts**. Erst wenn du es in Abschnitt 5 auf `"0"` stellst, schreibt er.

**Folgen jeder Taggung:** Die Datei ändert Größe und Änderungszeit. HA baut ihre Box-Kopie neu (etwa 89 Folgen haben heute eine), und Box 1 holt die Datei noch einmal.
Darum läuft der erste Durchgang in Stufen. Einzelheiten und Kosten: `docs/egm/lautheit/design_draft.md`, Abschnitt 5.

## 2. Voraussetzungen und Vorprüfungen

1.  Container Station ist auf dem QNAP installiert (bitte am Gerät prüfen: App Center, „Container Station“).
2.  Das NAS hat Internet (der Bau lädt `rsgain` von GitHub und Pakete von Debian).
3.  Du kennst den Pfad der Freigabe, z. B. `/share/<freigabe>/tobibox/medien` (bitte am Gerät prüfen: Dateistation, Eigenschaften des Ordners).
4.  **Sicherung:** Vor dem ersten Schreiblauf ein Snapshot oder eine Sicherung von `medien/` (Frage an Tobias 4 im Entwurf). Taggen hat keinen Rückweg.
5.  **PUID und PGID:** Der Container läuft nicht als root, sondern als ein Konto, das auf `medien/` schreiben darf. Die Zahlen findest du am NAS-Terminal (SSH, bitte am Gerät prüfen):
    `id <konto>` zeigt `uid=…` und `gid=…`. Welches Konto die Dateien in `medien/` besitzt oder schreiben darf, siehst du mit `ls -ln <pfad-zu-medien>`.
    Trage beide Zahlen in `compose.yaml` bei `PUID` und `PGID` ein (nicht 0).
6.  **Schreibtest:** Lege in einem Wegwerf-Ordner unter `medien/` (z. B. `medien/_test`) mit demselben Konto eine Datei an (`touch`). Klappt das nicht, stimmen PUID/PGID oder die Rechte nicht. Ordner danach löschen.
7.  **Bau-Test:** Ob Container Station `build:` aus einer Compose-Datei akzeptiert, bitte am Gerät prüfen. Sonst im NAS-Terminal im Ordner mit den Dateien `docker build -t tobibox-lautheit:3.8 .` ausführen und in `compose.yaml` die Zeile `build: .` entfernen.

## 3. Dateien aufs NAS bringen

1.  Die vier Dateien aus `deploy/nas/` (`Dockerfile`, `lautheit.sh`, `entrypoint.sh`, `compose.yaml`) in einen eigenen Ordner auf dem NAS legen, z. B. `lautheit`, **außerhalb** von `medien/`.
2.  In `compose.yaml` `<freigabe>` im Pfad ersetzen, `PUID` und `PGID` eintragen. Es bleibt genau eine Einbindung: `medien`.

## 4. Container anlegen

1.  Container Station öffnen, Anwendungen, „Erstellen“, den Ordner mit `compose.yaml` wählen (bitte am Gerät prüfen). Name: `tobibox-lautheit`.
2.  Beim Bau prüft `sha256sum`, dass das `rsgain`-Paket das erwartete ist. Schlägt das fehl: **nicht umgehen**, melden.
3.  Der Container startet mit `PROBE: "1"` und `MAX_DATEIEN: "5"`. Im Protokoll steht `Lautheits-Container gestartet` und alle 15 Minuten `Lauf Start … Probe=1` und `Lauf Ende`. **Es wird nichts geschrieben.**

**Wichtig: Container nur stoppen oder neu erstellen, wenn im Protokoll „Lauf Ende“ steht.** Ein harter Abbruch mitten im Schreiben kann eine Datei beschädigen.
Ein normaler Stopp wartet bis zu 15 Minuten, bis der laufende Stapel fertig ist (`stop_grace_period`); im Protokoll erscheint `Stopp angefordert` und dann `Lauf Ende: GESTOPPT`.
Auch bei Stromausfall oder hartem Neustart des NAS ist das ein Restrisiko: darum die Sicherung (Abschnitt 2).

## 5. Erster Durchgang in Stufen

Vorher: einen Tag wählen, an dem die Box nicht gebraucht wird (nachts, Box am Strom). HA und Box 1 sollen laufen, damit du die Wirkung siehst. Den HA-Bestandslauf der Box-Kopien möglichst ruhen lassen, bis das Taggen durch ist (sonst doppelte Arbeit).

1.  **Nur messen (Trockenlauf).** `PROBE: "1"`, `MAX_DATEIEN: "5"`. Im Protokoll: `Lauf Start: Kandidaten=… gewaehlt=5 Bytes=…` und die Messwerte von `rsgain`. Es wird **nichts** geschrieben.
    Notiere die Dauer (`Lauf Ende … (…s)`): So lange brauchen 5 Dateien. Prüfe außerdem:
    *   Taucht keine Datei auf, die unser Lauf schon getaggt hat (`gewaehlt` zählt nur Dateien ohne Merker; Dateien mit fremdem Tag zählen mit, sie werden neu geschrieben)?
    *   Welchen Ausgangscode meldet `rsgain`, wenn alle Dateien schon Tags haben? (bitte am Gerät prüfen; nur zur Kenntnis)
    *   Freier Platz je Box in HA ablesen: eine Stufe darf höchstens so groß sein wie der freie Platz minus 200 MB.
2.  **Umschalten auf Schreiben (erst nach dem Trockenlauf).** `PROBE: "0"`, `MAX_DATEIEN: "5"`, `MAX_BYTES` klein lassen (2 GiB). Container neu erstellen (**nur nach „Lauf Ende“**). Nach dem ersten Lauf:
    *   Am Mac: `ffprobe -hide_banner -show_entries format_tags <datei>` zeigt `REPLAYGAIN_TRACK_GAIN` und `REPLAYGAIN_TRACK_PEAK`.
    *   Nächster Lauf (15 min später): `gewaehlt` sind die **nächsten** Dateien, die ersten bleiben unverändert (Änderungszeit gleich).
3.  **Eine Folge mit Box-Kopie.** Taggen lassen, in HA die Technik-Seite beobachten („veraltet“, neu gebaut), an Box 1 den Sync (kein `kein_platz`, keine Warnung zur 25-%-Grenze). Nicht während die Kinder die Box nutzen. Einmal **während der Wiedergabe** dieser Folge beobachten, was die Box tut (Position, Pause, Meldung).
4.  **Pegel prüfen (am Pi).** Eine getaggte Datei auf der Box mit MPD spielen und prüfen, ob MPD den Tag anwendet (MPD-Protokoll, `replay_gain_status`); den Pegel mit einer ungetaggten Datei vergleichen (Messung D6, `box/lautheit.json`). Bitte am Gerät prüfen.
5.  **Mehr.** `MAX_DATEIEN: "20"`, `MAX_BYTES` nach freiem Platz auf der Box, dann höher, jeweils über Nacht. Während der Stufen springt die Lautstärke zwischen getaggten und noch ungetaggten Dateien (−6 dB).
6.  **Alles.** Wenn nichts schief ging: `MAX_DATEIEN: "0"` und `MAX_BYTES: "0"` (keine Deckel). Danach taggt der Container im Dauerbetrieb nur noch neue Dateien.

Die Werte stehen in `compose.yaml` unter `environment:`. Ungültige Zahlen (leer, Buchstaben) lassen den Lauf **ohne Schreiben** mit `FEHLER` abbrechen.

## 6. Woran du siehst, dass es läuft

*   Im Protokoll alle 15 Minuten: `Lauf Start: Kandidaten=… gewaehlt=…` und `Lauf Ende: OK (…s)`.
*   `Lauf Ende: FEHLER`: ein Teil ging nicht (kaputte Datei, kein Schreibrecht) oder `FEHLER bei der Suche` (Zugriffsfehler beim Durchsuchen). Die Zeilen darüber nennen den Grund. Der Lauf macht mit den übrigen Stapeln weiter.
*   `Zustand: getaggt(Merker)=… fehler>=3(uebersprungen)=… geheilt=…`: wie viele Dateien übersprungen werden; `geheilt` zählt Dateien, die nach Fehlern doch einen Tag haben und nun als getaggt gelten. Bei `fehler>=3` stehen darunter bis zu 5 Dateinamen; prüfe sie (kaputt oder nicht beschreibbar?). `Tagtest=…` in der Startzeile zeigt, wie viele Dateien ohne Merker der Lauf geprüft hat; im Dauerbetrieb sollte es klein sein.
*   **Fremde Tags (B-005, 11.12.):** Der Merker ist die Zustandsdatei (`/state/lautheit.state`, Docker-Volume), nicht der Tag in der Datei. Neue Dateien mit Tags aus einem fremden Programm werden daher einmal neu gemessen und auf −18 LUFS neu getaggt (kein `-S` mehr); danach steht „getaggt“ im Zustand und der Lauf lässt sie in Ruhe. „Getaggt“ gilt erst, wenn der Tag da ist und `rsgain` die Datei verändert hat. Geht das Volume verloren, werden alle Dateien einmal neu getaggt (Deckel `MAX_DATEIEN`/`MAX_BYTES` gelten weiter).
*   **Image neu bauen (nach dieser Änderung nötig, zu Hause):** `lautheit.sh` steckt im Image. Im NAS-Terminal im Ordner mit den Dateien `docker build -t tobibox-lautheit:3.8 .` (oder in Container Station den Container mit `build: .` neu erstellen), danach Container neu starten, am besten nach „Lauf Ende“. Ersten Lauf im Protokoll prüfen: `Lauf Ende: OK`, `gewaehlt` entspricht den neuen Dateien.
*   `Lauf uebersprungen: der vorige laeuft noch`: in Ordnung, wenn ein Stapel länger als 15 Minuten dauert.
*   Eine Datei prüfen: `ffprobe` wie oben.

## 7. Zusammenspiel mit MPD und der Lautstärke

*   MPD wendet ReplayGain je Titel an (`replaygain "track"`, `replaygain_preamp 0`, `replaygain_missing_preamp -6`, `replaygain_limit yes` in `deploy/pi/mpd.conf`).
    Der Test `box/tests/unit/test_replaygain_config.py` prüft diese Zeilen.
*   Dateien ohne Tags spielt MPD um 6 dB leiser. Das gleicht sich aus, sobald der Container sie getaggt hat.
*   ReplayGain ändert nur die Grundlautstärke. Die Lautstärke-Regel der Box (Drehregler, Obergrenze) bleibt darüber bestehen.
*   Positiver Gain ist möglich. `replaygain_limit` schützt vor Übersteuern; die Obergrenze am Ausgang (ALSA) bleibt.
*   Eine Datei, die die Box vor dem Taggen geholt hat, wird einmal nachübertragen. Das ist hingenommen.

## 8. Zurück und Abbruch

*   Container anhalten: Container Station, `tobibox-lautheit`, „Stoppen“, **nach „Lauf Ende“**. Schon getaggte Dateien bleiben getaggt.
*   Sofort aufhören zu schreiben, ohne den Container zu stoppen: `PROBE` auf `"1"` setzen geht nur mit Neu-Erstellen; also lieber warten, bis „Lauf Ende“ im Protokoll steht.
*   Tags entfernen gibt es hier nicht (`rsgain custom -s d <Datei>` würde sie löschen; nur nach Rücksprache). Eine beschädigte Datei stellst du aus der Sicherung wieder her.
*   Die Version von `rsgain` steht im Dockerfile (`RSGAIN_VERSION`, `RSGAIN_SHA256`). Ein Update ist eine bewusste Änderung; die Prüfsumme (`RSGAIN_SHA256`) gehört zum Tarball `rsgain-<Version>-Linux.tar.xz` (statischer Linux-Build) und steht auf der GitHub-Seite der Version.
*   Das Basisbild ist mit Digest festgenagelt; die `apt`-Pakete nicht. Ein neuer Bau kann andere Paketstände holen.
