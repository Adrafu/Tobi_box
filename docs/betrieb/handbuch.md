# Betriebshandbuch Tobi Box

Zum Nachschlagen. Jeder Abschnitt hat einen kurzen Absatz und einen Link auf das ausführliche Dokument.

Platzhalter in spitzen Klammern ersetzt du durch deine Werte: `<box>` (Box-Name, zum Beispiel Box 1), `<NAS>`, `<HA>`, `<konto>` (GitHub-Konto), `<repo>`, `<sha>` (Commit-Nummer), `<passwort>`. Passwörter, Tailnet-Namen, Adressen und WLAN-Namen stehen nie in diesem Dokument und nie im Repo.

Mit **(am Gerät prüfen)** markiert sind Angaben, die nur am Gerät selbst belegt werden können. Dort den Bildschirm nehmen, nicht dieses Dokument.

---

## 1. Was ist wo

**Box, Programm.** Jeder Stand liegt unter `/opt/tobibox/releases/<Name>/`, mit Python-Umgebung `venv/`, den Tönen `sounds/` und der Datei `VERSION`. Der Verweis `/opt/tobibox/current` zeigt auf den laufenden Stand; die Dienste und der Befehl `tobibox` nutzen ihn. Die Ordner `/opt/tobibox/app` und `/opt/tobibox/venv` aus der Zeit vor dem Releases-Aufbau bleiben liegen und werden erst nach bestandener Abnahme U4 von Hand gelöscht. Die Dienste heißen `tobiboxd`, `tobibox-fruehton` und `tobibox-audio`. Siehe [pi-installation.md](pi-installation.md).

**Box, Konfiguration.** `/opt/tobibox/config/tobibox.toml`. Hier stehen `box_id`, `[mqtt]`, `[sync]`, `[strom]` und die Lautstärke. Der Ordner `/opt/tobibox/config` gehört `root:tobibox` (0750). `tobibox.toml` ist `root:tobibox` mit 0640. Das ist richtig: Der Dienst läuft als Benutzer `tobibox` und liest die Datei über die Gruppe. Fremde kommen nicht hinein. Eine Datei mit 600 für root würde den Dienst am Start hindern. Passwörter stehen in `[mqtt]` (Klartext erlaubt) und in einer Passwort-Datei für den Sync, nie im Repo. Siehe [mqtt-konten.md](mqtt-konten.md), Abschnitt 5.

**Box, Passwort-Dateien (`*.pw`).** Die Datei für den Sync (`sync.pw`) muss dem Dienstbenutzer gehören, sonst kann er sie nicht lesen. Siehe Abschnitt 2, Schritt 5.

**Box, Zustand.** Direkt in `/var/lib/tobibox` (Pi). Dort liegen `medien/` (die Hörspiele) und die Zustandsdateien: `config.json`, `resume.json`, `unknown.json`, `update.json`, `lauf.json`, `gehoert.json`, `auswahl.json`, `auswahl.filter`, `ziel.filter`, `dauern.json`, `teilfolgen.json`, `vorgaben.json`. Eine `.bak`-Kopie haben nach Datenmodell 1.2 `config.json`, `resume.json`, `unknown.json`, `update.json`, `auswahl.json` und `vorgaben.json`. `dauern.json`, `teilfolgen.json` und die Filterdateien haben keine. Ob sie auf dem Gerät so liegen: `ls -l /var/lib/tobibox` (am Gerät prüfen). Den Pfad steuert der Schlüssel `zustand` unter `[pfade]`. Das Unterverzeichnis `var/` gibt es auf dem Pi nicht. Es ist nur am Mac (`box/var`). Siehe [../data-model.md](../data-model.md), Abschnitt 1.6.

**Box, Protokoll.** Keine Textdatei. Es läuft über journald: `journalctl -u tobiboxd`. Siehe [pi-probelauf.md](pi-probelauf.md), Abschnitt 3.1.

**Home Assistant, Integration.** `/config/custom_components/tobibox` (im HA-Terminal). Die Konfiguration (Zuordnungen, Revision, Listen-ID) liegt im HA-Speicher `.storage/tobibox`. Die Seite „Tobi Box“ steht in der Seitenleiste. Unter „Technik“ liegen „Boxen“ und „Liste und Sicherung“. Siehe [ha-seite-alltag.md](ha-seite-alltag.md) und [../designs/box-software.md](../designs/box-software.md), Baustein 4.

**HA-Add-ons und Freigabe.** Mosquitto-Add-on mit den Box-Konten unter `logins`. Tailscale-Add-on mit Tag `tag:ha`. Die NAS-Freigabe `tobibox` als Netzwerkspeicher (SMB). Siehe Abschnitt 4 und [tailscale-nas.md](tailscale-nas.md), Abschnitt 5.

**NAS, Freigabe `tobibox`.**
- `medien/`: ein Ordner je Serie, mit `serie.json` und den Audiodateien. Dort liegen auch `_papierkorb/` und `_upload/`.
- `eingang/`: neben `medien/`. Hier legst du neue Dateien ab. HA sortiert sie ein.
- `export/config.json`: automatische Kopie der Konfiguration.
- `releases/`: Update-Pakete.
- `.box/`: Box-Kopien in den Serien-Ordnern.

Die Boxen holen nur `medien/`, per rsync. Siehe [tailscale-nas.md](tailscale-nas.md), Abschnitt 4, und [box-kopien.md](box-kopien.md).

**Tailscale.** Jedes Gerät hat ein Tag: Box `tag:box`, HA `tag:ha`, NAS `tag:nas`. Die Regeln stehen in `deploy/tailscale/acl.example.json`. Die Prüfung steht in Abschnitt 6. Siehe [tailscale-nas.md](tailscale-nas.md), Abschnitt 2 und 8.

**MQTT-Konten.** Jede Box hat ein eigenes Konto. Der Name ist `box_id`. Das Konto steht im Mosquitto-Add-on unter `logins`. Dasselbe Passwort steht auf der Box unter `[mqtt]`. Das sind die einzigen zwei Stellen. Siehe [mqtt-konten.md](mqtt-konten.md).

**Rsync-Konto (NAS).** Ein gemeinsames Konto für alle Boxen. Es darf im NAS lesen und schreiben. Das Passwort steht nur auf den Boxen. Siehe [tailscale-nas.md](tailscale-nas.md), Abschnitt 4 und 10.

**Signierschlüssel.** Nur auf deinem Mac. Nicht im Repo, nicht auf NAS oder HA. Der Prüfschlüssel liegt auf der Box. Siehe [../designs/box-software.md](../designs/box-software.md), Abschnitt zu Update und Signatur.

**Sicherungskopien der Konfiguration.** Lege keine Kopie von `tobibox.toml` mit echten Werten im Repo ab. Vor jedem Commit prüfen (`git status`), dass keine solche Datei dabei ist.

**Lautheit (rsgain), im Aufbau:** [lautheit.md](lautheit.md)

---

## 2. Box neu aufsetzen

Die ausführliche Anleitung ist [pi-installation.md](pi-installation.md). Hier die Kurzform.

**Vorher.** Ein Konto für die Box im Mosquitto-Add-on anlegen (`box_id`, Passwort) und das Passwort notieren. Siehe [mqtt-konten.md](mqtt-konten.md), Abschnitt 2 und 4. Das NAS-Konto für den Sync ist vorhanden. Das Tailscale-Konto hat den Tag `tag:box` vorbereitet.

**SD-Karte.** Ein fertiges Box-Image ist im Repo nicht beschrieben. Heute schreibst du Raspberry Pi OS Lite (Legacy, 32 Bit, Bookworm) mit dem Imager auf die Karte. Im Imager stellst du SSH, WLAN und den Benutzer ein. Ob der Imager-Name der Variante passt: am Gerät prüfen.

**Auf dem Pi, per SSH:**
1. I²C einschalten: `sudo raspi-config nonint do_i2c 0`, dann Neustart.
2. Den Dienst `pisugar-server` mit dem Hersteller-Skript installieren (Modell PiSugar 3). `install.sh` installiert ihn nicht, es prüft nur, ob er läuft (`systemctl is-active pisugar-server`). Siehe [pisugar-wecker.md](pisugar-wecker.md).
3. `sudo apt install -y git`. Dann das Repo klonen, ohne Arbeitszweig, also der Standard-Zweig des Repos:
   `git clone https://github.com/<konto>/<repo>.git && cd <repo>` (am Gerät prüfen, welcher Zweig der Standard ist).
4. `sudo deploy/pi/install.sh` im Repo-Ordner. Das Skript darf beliebig oft laufen und überschreibt keine vorhandene `tobibox.toml`. Schalter (`--ausgabe i2s`, `--testmedien`) siehe [pi-installation.md](pi-installation.md). Bei `--ausgabe i2s` ist ein zweiter Lauf nach dem Neustart nötig.
5. `tobibox.toml` mit einem Editor öffnen. Nicht das Passwort als Befehl eintippen. Trage ein:
   - `box_id` (Box-Name, wie im Mosquitto-Konto und in Tailscale),
   - `[mqtt]`: Broker (`host` als Name im Tailnet, `port` 1883), Konto (`box_id`) und `passwort` (Klartext ist hier erlaubt),
   - `[sync]`: `host` (NAS-Name im Tailnet), `port` (873), `modul` (`tobibox`), `pfad` (`medien`), `benutzer` (das gemeinsame NAS-Konto) und `passwort_datei`. In `[sync]` darf **kein** `passwort` stehen. Das lehnt die Box ab.

   Die Passwort-Datei für den Sync legst du so an, damit der Dienst sie lesen kann:
   ```
   sudo install -m 600 -o tobibox -g tobibox /dev/null /opt/tobibox/config/sync.pw
   sudo nano /opt/tobibox/config/sync.pw
   ```
   Darin steht nur das Passwort, in einer Zeile. Der Pfad dazu steht in `passwort_datei`. Der Dienstbenutzer `tobibox` muss die Datei lesen können. Eine Datei, die `root` mit 600 gehört, kann der Dienst nicht lesen (am Gerät prüfen: `journalctl -u tobiboxd -b -o cat` nach dem ersten Sync-Lauf). Siehe [tailscale-nas.md](tailscale-nas.md), Abschnitt 10.
6. Tailscale installieren, nach der Anleitung von Tailscale für Linux (am Gerät prüfen). Dann anmelden. Der Auth-Key wird am Terminal eingegeben und nicht in den Befehl geschrieben:
   ```
   read -rs -p "Auth-Key: " K; sudo tailscale up --auth-key="$K" --advertise-tags=tag:box --hostname=<box_id>; unset K
   ```
   Der Key hat Tag `tag:box`, ist nicht wiederverwendbar und hat einen kurzen Ablauf. Der Name in Tailscale ist `box_id`. Kontrolle mit `tailscale status` (am Gerät prüfen: Optionen und Name). Danach den Schlüssel-Ablauf für die Box abschalten. Siehe [tailscale-nas.md](tailscale-nas.md), Abschnitt 6 und 7.
7. Dienst neu starten: `sudo systemctl restart tobiboxd`. Gesund ist es, wenn `systemctl status tobiboxd` den Zustand `active (running)` zeigt und das Protokoll `bereit` meldet.
8. Den Leser anstecken und prüfen: `ls -l /dev/tobibox-leser`. Bei einem neuen Leser `install.sh` noch einmal starten.

**Wartungsmodus (nur zum Einrichten).** In `tobibox.toml` unter `[strom]` den Schlüssel `leerlauf_abschalten` auf `false` setzen, dann Dienst neu starten. Danach die Zeile wieder entfernen. Sonst bleibt die Box an, bis der Akku leer ist. Siehe [pi-installation.md](pi-installation.md), Abschnitt „Wartungsmodus“.

**Erster Abgleich.**
- Die Box bekommt ihre Konfiguration von HA über MQTT (Thema `tobibox/config`). Sie übernimmt sie, wenn die Listen-ID neu ist oder die Revision höher. Sonst behält sie ihre letzte Kopie.
- Die Auswahl je Box kommt über `tobibox/auswahl`. Siehe [auswahl-je-box.md](auswahl-je-box.md).
- Der Sync startet dann von selbst. In der aktuellen Oberfläche gibt es **keinen** Knopf „Sync jetzt“ (den gab es nur im alten Panel). Den Fortschritt siehst du unter „Geräte“ (Zeile der Box: „Sync läuft, … %“) und unter „Technik“, „Boxen“. Ob es einen Knopf zum Anstoßen gibt: am Gerät prüfen.
- Ohne HA gibt es Testhörspiele: `sudo deploy/pi/install.sh --testmedien`. Siehe [pi-installation.md](pi-installation.md), Abschnitt „Testmedien“.

---

## 3. HA-Integration einspielen und zurückholen

Die Integration kommt direkt von GitHub, über das HA-Terminal. Der Commit `<sha>` steht fest. Neustart erst nach deinem Ja. Ist eine Box zu aktualisieren, zuerst die Box (Abschnitt 8, [box-kopien.md](box-kopien.md), Abschnitt 2).

**Vorher: prüfen, ob die nötigen Werkzeuge da sind.** `which rsync curl tar` im HA-Terminal. Fehlt `rsync` (am Gerät prüfen), nimm die Rückfall-Variante unten. Dort steht der Befehl, der `cp` statt `rsync` nutzt.

**Einspielen.** Im HA-Terminal. Der Befehl räumt den Arbeitsordner vorher leer, legt die Sicherung an und kopiert dann. Gibt es einen Fehler, bricht er ab, bevor er kopiert:

```
C=<sha>; T=/tmp/tbdeploy; rm -rf $T && mkdir -p $T /config/tobibox_sicherung && curl -sfL https://codeload.github.com/<konto>/<repo>/tar.gz/$C | tar xz -C $T && S=$(ls -d $T/*/homeassistant/custom_components/tobibox) && test -f $S/manifest.json && cd /config/custom_components && tar czf /config/tobibox_sicherung/$(date +%F_%H%M).tgz --exclude=__pycache__ tobibox && rsync -rc --inplace --delete --exclude __pycache__ $S/ /config/custom_components/tobibox/
```

Die Sicherung liegt danach unter `/config/tobibox_sicherung/`. Dann HA neu starten, nur nach deinem Ja. Danach das HA-Protokoll ansehen. Die Zeile „custom integration“ ist normal. Ein Fehler von Tobi Box ist es nicht.

**Rückfall-Variante, wenn `rsync` fehlt.** Die Sicherung läuft gleich, nur das letzte Kopieren ändert sich. Der Teil bis `tar czf` ist identisch. Dann statt `rsync`:

```
S=$(ls -d /tmp/tbdeploy/*/homeassistant/custom_components/tobibox) && rm -rf /config/tobibox_neu && cp -r $S /config/tobibox_neu && rm -rf /config/tobibox_neu/__pycache__ && rm -rf /config/custom_components/tobibox && mv /config/tobibox_neu /config/custom_components/tobibox
```

Die Kopie geht in einen frischen Ordner außerhalb von `custom_components`, erst dann wird der alte Ordner ersetzt. Schlägt die Sicherung fehl, nichts davon ausführen.

**Zurückholen.** Erst die jetzige Fassung sichern (der `tar czf`-Befehl oben, mit eigenem Namen). Dann die gewünschte Sicherung auspacken und zurückkopieren. Die Sicherung enthält den Ordner `tobibox/`:

```
ls -l /config/tobibox_sicherung/
rm -rf /tmp/tbrueck && mkdir -p /tmp/tbrueck && tar xzf /config/tobibox_sicherung/<datei>.tgz -C /tmp/tbrueck && test -f /tmp/tbrueck/tobibox/manifest.json && rsync -rc --inplace --delete --exclude __pycache__ /tmp/tbrueck/tobibox/ /config/custom_components/tobibox/
```

Fehlt `rsync`, gilt die Rückfall-Variante, mit `S=/tmp/tbrueck/tobibox`. Dann HA neu starten, nur nach deinem Ja. Diese Sicherung enthält nur den Code. Die Daten (Konfiguration, Favoriten, Gehört) stellst du mit der HA-Sicherung wieder her, siehe Abschnitt 4.

**Aufräumen.** Der Ordner `/config/tobibox_sicherung/` wächst. Er ist Teil jeder HA-Vollsicherung. Behalte die letzten fünf Dateien. Ältere zeigst du mit `ls -t /config/tobibox_sicherung/ | tail -n +6` und löschst sie erst nach deinem Ja.

---

## 4. HA wiederherstellen

**A. HA neu aufsetzen.** Das Gerät mit HA neu installieren (am Gerät prüfen: Installationsweg des Geräts).

**B. Sicherung holen.** Die HA-Sicherung liegt dort, wo du sie gesichert hast (am Gerät prüfen: Sicherungsziel, z. B. ein Netzlaufwerk oder der Cloud-Dienst). Ohne eigene HA-Sicherung fehlen die Daten, die nur dort liegen (siehe Punkt H). Die Zuordnungen kommen auch aus dem NAS-Export.

**C. Add-ons einrichten.**
- **Mosquitto-Add-on** installieren. Unter `logins` die Box-Konten eintragen. Passwörter wie auf den Boxen (in `[mqtt]`) oder neu setzen und auf jeder Box `passwort` ändern. Siehe [mqtt-konten.md](mqtt-konten.md), Abschnitt 4 (am Gerät prüfen: Oberfläche YAML oder Felder).
- **Tailscale-Add-on** installieren, mit Tag `tag:ha` anmelden. Siehe [tailscale-nas.md](tailscale-nas.md), Abschnitt 5.
- **Terminal-App** für den Einspielbefehl (Abschnitt 3). Prüfen, ob `rsync` drin ist (am Gerät prüfen).
- **ffmpeg** prüfen, sonst keine Box-Kopien (Abschnitt 5.6).

**D. NAS-Freigabe einbinden.** Die Freigabe `tobibox` als Netzwerkspeicher (SMB) unter Einstellungen, System, Speicher (am Gerät prüfen). HA braucht Schreibrecht auf `medien/`, `eingang/`, `export/` und `releases/`. Siehe [tailscale-nas.md](tailscale-nas.md), Abschnitt 5.

**E. Integration einspielen.** Abschnitt 3, Einspielen. HA erst nach deinem Ja neu starten.

**F. Konfiguration zurückholen.** Unter „Technik“, „Liste und Sicherung“:
- Ist der NAS-Export da: **„Aus dem Export holen“**, prüfen, dann **„Liste neu ausrollen“** (Bestätigung „Ja, neu ausrollen“).
- Ist kein Export da, aber eine HA-Sicherung: siehe Abschnitt 4, Punkt G.

Die Boxen behalten bis dahin ihre letzte Kopie und spielen weiter. Eine Box, die eine Liste ablehnt, zeigt das in HA.

**G. HA-Sicherung einspielen (Alternative).** Einstellungen, System, Sicherungen, Wiederherstellen (am Gerät prüfen: Menüpfad). Danach „Liste neu ausrollen“ aus Punkt F. Der Grund: Eine alte Revision würde von den Boxen abgelehnt. Die neue Listen-ID wird von allen Boxen übernommen.

**H. Was ohne Sicherung verloren ist.** Gehört-Verlauf (`gehoert.sqlite`), Favoriten, Ladeschutz-Vorgaben und die Online-Suche liegen nur in der HA-Sicherung. Die Online-Suche läuft neu, die anderen Daten sind dann weg. Die Serien selbst liegen auf dem NAS und bleiben da.

**I. Prüfen.** Unter „Geräte“ sind die Boxen wieder online. Keine Warnleiste „Die Liste der Tobies braucht eine Entscheidung“ steht oben. Die Box holt ihre Auswahl erneut.

**Schutz.** Ist der HA-Speicher leer oder der Export neuer, veröffentlicht die Integration **nichts**. Dann entscheidest du: Export holen oder neu ausrollen. Siehe [../protocol/mqtt-v1.md](../protocol/mqtt-v1.md).

**Die Box selbst.** Ist eine Zustandsdatei kaputt, siehe Abschnitt 5.13.

---

## 5. Fehlerbilder

Jeder Eintrag: Anzeichen, Ursache, Prüfung, Lösung. Die Befehle laufen auf dem Pi.

**5.1 Box zeigt nichts in HA (MQTT).**
- Ursache: Die Box ist nicht am Broker angemeldet. Das Konto oder das Passwort stimmt nicht, die Box ist nicht im Tailnet, oder eine ACL-Datei sperrt das Konto.
- Prüfen: `journalctl -u tobiboxd -b -o cat | grep -i mqtt` und `tailscale status`. Im HA-Protokoll des Mosquitto-Add-ons stehen Anmeldefehler.
- Lösung: Passwort in `[mqtt]` und im Add-on gleich machen. Add-on neu starten, dann `sudo systemctl restart tobiboxd`. Bei einer ACL-Datei die Zeilen des Kontos prüfen, siehe [mqtt-konten.md](mqtt-konten.md), Abschnitt 3 und 4.

**5.2 `kein_platz` (Sync hört auf).**
- Ursache: Die Auswahl ist größer als der freie Platz auf der Box.
- Prüfen: `df -h /var/lib/tobibox` und `journalctl -u tobiboxd -b -o cat | grep kein_platz`. Die Zeile nennt Bedarf und Frei.
- Lösung: Die Auswahl kürzen, also die Altersgrenze anheben oder Serien abwählen. Siehe [auswahl-je-box.md](auswahl-je-box.md), Abschnitt 2 und 5. Dateien auf der Box nicht von Hand löschen. Der Sync entfernt, was nicht mehr ausgewählt ist.

**5.3 Sync bricht ab oder bleibt stehen.**
- Ursache: Das NAS ist nicht erreichbar, das Netz ist langsam, oder der Platz reicht nicht.
- Prüfen: `tailscale status`, `journalctl -u tobiboxd -b -o cat | grep -i sync | tail`. Ob das NAS-Konto antwortet, prüft die Probe in Abschnitt 6.
- Lösung: Netz prüfen. Über den Handy-Hotspot ist der Sync sehr langsam. Das ist kein Fehler der Box (siehe [Abnahme AW5, Befund B2](../egm/auswahl-je-box/abnahme_aw5.md)). Den Abgleich laufen lassen. Ob ein Neustart des Dienstes ihn anstößt: am Gerät prüfen.

**5.4 Ringfarben.** Stand der Festlegung, siehe [../plan/stueckliste-und-psp.md](../plan/stueckliste-und-psp.md), Entscheidungen V und U. Die Firmware ist hier nicht geprüft; am Gerät prüfen.

| Ring | Bedeutung |
|---|---|
| blauer Komet | Die Box holt das Hörspiel gerade. |
| kurz magenta, dann blau pulsierend, still | unbekannter Tobie. Die Ansage sagt es. |
| blau pulsierend, still | Tobie gesperrt oder Hörspiel noch nicht auf der Box. |
| bernstein, nach 10 s aus | Pause. |
| blau atmend | Lernmodus. |
| gelb | Leser unterbrochen (Stand 11.11.). |
| rot pulsierend | Akku-Tiefstand. |
| ganz dunkelrot, nach 5 s aus | stumm. |

**5.5 Warnung „zeit unsicher“ (`quiet`).**
- Ursache: Nach einem Start kennt die Box die Uhrzeit noch nicht. Ohne NTP ist die Uhr unsicher. Dann spielt die Box leiser (höchstens 15 %). Lernmodus, Sync und Update werden mit `zeit_unsicher` abgelehnt.
- Prüfen: `journalctl -u tobiboxd -b -o cat | grep zeit_unsicher`.
- Lösung: Etwa 2 bis 3 Sekunden warten. Danach gilt wieder normale Lautstärke. Bleibt die Meldung, die Uhr prüfen (`timedatectl`, PiSugar-Uhr, siehe [pisugar-wecker.md](pisugar-wecker.md)), dann den Befehl erneut anstoßen. Siehe [pi-probelauf.md](pi-probelauf.md), Abschnitt 3.1.

**5.6 HA zeigt „Für die Boxen vorbereiten: nichts in Arbeit“.**
- Ursache: Die Warteschlange ist leer. Das ist normal, wenn nichts ansteht.
- Wenn lange Dateien da sind und trotzdem keine Kopien entstehen, steht der Grund unter „Technik“. Grund `kein_ffprobe`, `kein_segment` oder `kein_silencedetect`: ffmpeg fehlt auf HA. Oder keine Box meldet `boxkopie`: die Box ist zu alt.
- Prüfen: Technik-Seite (Grund) und auf der Box `tobibox status` (`boxkopie` in `box_faehig`).
- Lösung: Die Box aktualisieren (Abschnitt 6). ffmpeg auf HA prüfen, siehe [ha-testpanel-messungen.md](ha-testpanel-messungen.md), Messung 3. Hat eine Kopie den Zustand „Fehler“, in HA neu erzeugen lassen, siehe [box-kopien.md](box-kopien.md), Abschnitt 5.

**5.7 Box lehnt eine Liste ab (`liste_id_fremd`, `revision_zu_niedrig`), oder HA zeigt „Box hat einen neueren Stand“.**
- Ursache: Nach einer HA-Wiederherstellung oder nach dem Zurückspielen einer alten Version.
- Prüfen: unter „Technik“, „Liste und Sicherung“ steht die Meldung. Die Box selbst meldet keinen Vergleich.
- Lösung: „Liste neu ausrollen“ (Abschnitt 4). Bei „neueren Stand“ zuerst entscheiden, welcher Stand gelten soll, dann neu ausrollen.

**5.8 HA veröffentlicht die Konfiguration nicht.**
- Ursache: Der HA-Speicher ist leer oder der Export ist neuer.
- Lösung: Entscheidung nach Abschnitt 4 (Schutz).

**5.9 Box wartet auf Bestätigung.**
- Ursache: Mit der neuen Auswahl fällt mehr als 25 % weg.
- Lösung: In HA bestätigen. Siehe [auswahl-je-box.md](auswahl-je-box.md), Abschnitt 4.

**5.10 Dienst startet nicht oder ist abgebrochen.**
- Ursache: Fünf Starts in 120 s. Dann gibt systemd auf.
- Prüfen: `systemctl status tobiboxd` und `journalctl -u tobiboxd -b -o cat | tail -50`.
- Lösung: Ursache beheben, dann `sudo systemctl reset-failed tobiboxd` und `sudo systemctl start tobiboxd`. Siehe [../../deploy/pi/tobiboxd.service](../../deploy/pi/tobiboxd.service).

**5.11 Tobie liegt auf, die Box bleibt still.**
- Ursache: Nach einem Neustart des Dienstes bleibt die Box pausiert. Das ist gewollt, siehe [pi-probelauf.md](pi-probelauf.md), Abschnitt 1.5.
- Lösung: Tobie abheben und wieder auflegen.

**5.12 Unbekannter Tobie.**
- Ansage „Diesen Tobie kenne ich noch nicht.“. Die Kennung steht in `unknown.json`. In HA erscheint unter „Geräte“ die Karte „N neue Tobies auf <Box>“.
- Lösung: In HA einer Serie oder Folge zuordnen, siehe [ha-seite-alltag.md](ha-seite-alltag.md), Abschnitt „Tobies“.

**5.13 Zustandsdatei defekt oder zu neu (Protokoll).**
- `datei_defekt`: Die Datei ist kaputt. Die Box benennt sie in `<name>.defekt` um und nimmt die `.bak`-Kopie. Ist auch die kaputt, fängt sie leer an. `datei_aus_bak` heißt: die Datei fehlte und die `.bak` wurde zurückgeschrieben.
- `schema_zu_neu`: Eine neuere Version hat die Datei geschrieben. Die Box liest sie nicht. Lösung: Abschnitt 8 (Reihenfolge).
- Prüfen: `journalctl -u tobiboxd -b -o cat | grep -E 'datei_defekt|datei_aus_bak|schema_zu_neu'`. Siehe [../data-model.md](../data-model.md), Abschnitt 1.3 und 1.5.

**5.14 Kein Ton.**
- Prüfen: `systemctl status tobibox-audio tobibox-fruehton`, `amixer -c Headphones scontrols` (Regler `Tobi Hoerspiel` und `Tobi Ton`), `journalctl -u tobiboxd -b -o cat | grep -E 'player_fehler|kommando_fehler'`.
- Ursache: Die Karte ist belegt (`Device or resource busy`), oder der Ausgang ist falsch gewählt. Siehe [pi-installation.md](pi-installation.md), Abschnitt „Ton“.
- Lösung: Die Lautstärke-Regler prüfen. Den Ausgang mit `install.sh --ausgabe` nachstellen, siehe [pi-installation.md](pi-installation.md).

---

## 6. Wichtige Befehle

- `tobibox status`: Prüfpunkte, letzte Fehler, Versionen und unbekannte Tobies. Ohne Pfad und ohne `--config` aufrufbar.
- `systemctl status tobiboxd mpd tobibox-audio tobibox-fruehton`: Zustand der Dienste.
- `journalctl -u tobiboxd -b -o cat`: Protokoll seit dem Start, eine Zeile je Ereignis. Mit `-f` live. Der Name ist `tobiboxd`, nicht `tobibox`.
- `sudo systemctl restart tobiboxd`: nach Änderungen an `tobibox.toml`.
- `tailscale status`: sieht die Box HA und das NAS?
- NAS-Probe, ob das Konto antwortet (Adresse und Konto aus [tailscale-nas.md](tailscale-nas.md), Abschnitt 8):
  ```
  NAS_HOST=<NAS> HA_HOST=<HA> GESPERRT="<NAS>:22 <HA>:8123" bash deploy/tailscale/acl-pruefung.sh
  ```
  Ergebnis: Exitcode 0 und „ACL wie erwartet“.
- Update der Box, nur wenn keine Sync-Phase und kein Hörspiel läuft:
  ```
  cd ~/Tobi_box && git pull && sudo deploy/pi/install.sh
  ```
  Das Skript baut einen neuen Stand unter `/opt/tobibox/releases/<Name>/`, legt `/opt/tobibox/current` darauf um und startet den Dienst neu. Der bisherige Stand bleibt als Rückfall liegen. Dafür braucht es Netz. Siehe [pi-installation.md](pi-installation.md), Abschnitt „Aktualisieren“.
  Update per Knopf und Rückfall von Hand folgt nach U4.

---

## 7. Update mit Signatur

Kommt mit AP 3.8, noch nicht gebaut.

---

## 8. Reihenfolge bei Schema-Sprüngen

Ändert eine Version das Format einer Datei (`schema_version`), gilt diese Reihenfolge:

1. Zuerst **alle Boxen** aktualisieren (`git pull`, `install.sh`). Danach jede Box mit `tobibox status` prüfen.
2. Danach **HA** einspielen (Abschnitt 3). HA verteilt dann die neue Version über die Konfiguration.

Der Grund: Eine Box liest eine ältere Version und migriert sie. Eine neuere Version, die sie nicht kennt, liest sie nicht (`schema_zu_neu`). Siehe [../data-model.md](../data-model.md), Abschnitt 1.5.

Für Version 2 gilt das schon, es stehen keine Boxen im Feld (Entscheidung F, 05.11.). Siehe [../designs/box-software.md](../designs/box-software.md), Arbeitspaket 3.12.
