# Pi-Installation (AP P.1)

Diese Anleitung richtet die Box-Software auf einem Raspberry Pi 3 A+ ein. Sie gilt für Raspberry Pi OS Lite
(Legacy, 32 Bit, Debian 12 Bookworm). Alle Befehle laufen auf dem Pi, per SSH.

Der Ton kommt im ersten Lauf aus der Klinkenbuchse. Das Skript ist **am Pi noch ungeprüft**; Fehler bitte melden.

## Vorher da sein muss

- SSH, WLAN und Internet (ein Handy-Hotspot genügt; geladen werden nur wenige MB).
- I²C an: `sudo raspi-config nonint do_i2c 0` (danach Neustart).
- `pisugar-server` mit dem Hersteller-Skript installiert (Modell „PiSugar 3“). `install.sh` installiert ihn **nicht**,
  es prüft nur, ob er läuft.
- Der Leser (ESP32) darf schon oder erst später angesteckt sein.

## Installieren

```
sudo apt install -y git
git clone -b claude/beautiful-sagan-mg11gf https://github.com/Adrafu/Tobi_box.git
cd Tobi_box
sudo deploy/pi/install.sh
```

Schalter:

| Schalter | Wirkung |
|---|---|
| `--ausgabe klinke` | Ton über die Klinkenbuchse (ALSA-Karte `Headphones`). Vorgabe. |
| `--ausgabe i2s` | Ton über den MAX98357A: setzt `dtoverlay=max98357a` in `/boot/firmware/config.txt` und schaltet den Onboard-Ton aus. **Neustart nötig.** Nach dem Neustart `install.sh` noch einmal mit `--ausgabe i2s` starten, damit es den Kartennamen findet. |
| `--karte NAME` | Kartenname erzwingen (nur falls die Erkennung nicht passt; Namen zeigt `cat /proc/asound/cards`). |
| `--testmedien` | Kopiert die gesprochenen Testserien aus `box/medien-sprache/` nach `/var/lib/tobibox/medien` (siehe „Testmedien und Test-Tobies“). |
| `--schneller-start an` | Schaltet in `config.txt` die initramfs ab (`auto_initramfs=0`). Nur auf Wunsch, nur nach den Prüfungen des Skripts, Neustart nötig, zurücknehmbar (siehe „Startzeit“). `--schneller-start aus` nimmt es zurück. Ohne den Schalter bleibt `config.txt` in dieser Hinsicht unberührt, auch beim Aktualisieren. |

Das Skript darf beliebig oft laufen. Es stellt keine Fragen und überschreibt nie eine vorhandene
`/opt/tobibox/config/tobibox.toml`.

## Was es tut

1. Prüft: root, Debian 12, armhf, Python 3.11.
2. Installiert Pakete: `mpd`, `alsa-utils`, `python3-venv`, `rsync`, `minisign`, `git`, `ca-certificates`.
3. Legt den Benutzer `tobibox` an (Gruppen `audio`, `dialout`, `spi`) und die Ordner `/opt/tobibox` (Stände unter `releases/`, Konfiguration unter `config/`) und
   `/var/lib/tobibox` (Zustand, `medien/`); prüft `noatime`.
4. Baut einen **Stand** unter `/opt/tobibox/releases/<Name>/` (Python-Umgebung, Töne, `VERSION`) und legt den Verweis `/opt/tobibox/current` darauf; höchstens zwei Stände bleiben. Die alten Ordner `/opt/tobibox/venv` und `/opt/tobibox/app` (frühere Fassung) liegen nur noch auf Boxen, die noch nicht umgestellt sind (Stand 12.12.: Box 1); sie werden nach der Umstellung von Hand gelöscht (`handbuch.md`, Abschnitt 1). In `tobibox.toml` wird einmal `[toene] ordner` auf `/opt/tobibox/current/sounds/sprache` gestellt (Sicherung `tobibox.toml.vor-update`), sonst bleibt die Datei unberührt. Danach laufen Dienst, Frühdienst und `tobibox` aus `current`. Updates per Knopf in HA bauen ebenso einen Stand (`docs/designs/box-update.md`); der volle `install.sh` ist nur noch für Systemänderungen nötig (`deploy/pi/SYSTEM_REV`).
5. Stellt die Ausgabe ein (`klinke` oder `i2s`) und sucht die ALSA-Karte. Schaltet SPI0 für den LED-Ring ein (`raspi-config nonint do_spi 0`, Neustart nötig); den Ring selbst schaltet erst `treiber = "spi"` in `tobibox.toml` ein (siehe unten).
6. Schreibt `/etc/asound.conf` (aus `asound.conf` und `asound.ausgang-klinke.conf` oder `-i2s.conf`), `/etc/mpd.conf` (Sicherung `*.vor-tobibox`; MPD läuft als Benutzer `mpd`), das dauerhafte Protokoll (journald) und die Ton-Regler. Dazu legt es `/etc/sysctl.d/90-tobibox-schreibpuffer.conf` ab und wendet sie sofort an: Der Schreibpuffer des Kernels ist klein (4 MB ab, 16 MB Obergrenze), damit beim Abschalten nicht Dutzende Sekunden auf die SD-Karte geschrieben werden (Befund S3-B7). Rückweg: Datei löschen, dann `sudo sysctl --system`.
7. Kopiert die Pi-Beispielkonfiguration, falls es noch keine gibt, und erlaubt dem Dienst das Herunterfahren
   (`/etc/sudoers.d/tobibox`, nur `systemctl poweroff` und `systemctl start --no-block tobibox-update.service`).
8. Schreibt die udev-Regel `/dev/tobibox-leser` mit der Seriennummer des angesteckten ESP32 (genau einer muss stecken).
9. Installiert die Dienste `tobiboxd`, `tobibox-fruehton`, `tobibox-audio`, `tobibox-update` und `tobibox-update-waechter` (die beiden letzten starten nie von selbst) und das Drop-in für MPD. Keiner wartet auf das Netz. Außerdem erzeugt es `/etc/systemd/system/mpd.service` aus der Debian-Einheit, ohne `network.target` in `After=` (MPD wartete bisher ohne Grund auf den NetworkManager). Dazu kommen kurze Stopp-Fristen (`TimeoutStopSec=10`) als Drop-ins für `mpd` und `dphys-swapfile`, damit das Abschalten nicht 90 s an einem hängenden Dienst wartet (Befund S3-B3).
10. Schaltet `NetworkManager-wait-online`, `e2scrub_reap`, `ModemManager`, `bluetooth`, `hciuart` und `keyboard-setup` ab (Startzeit); mit `--schneller-start an` auch die initramfs.
11. Stellt das WLAN so ein, dass NetworkManager nie aufgibt (siehe „WLAN“).
12. Prüft `pisugar-server` und I²C. Die Hersteller-Einheit `pisugar-poweroff.service` wird **deaktiviert** (nicht maskiert): Sie lief parallel zum Stoppen der Dienste und kappte den Strom vor dem Aushängen der SD-Karte (Befund S3-B5). Stattdessen installiert `install.sh` den Hook `/usr/lib/systemd/system-shutdown/tobibox-pisugar-aus`; er ruft `/usr/bin/pisugar-poweroff` (ohne Countdown) ganz am Ende des Herunterfahrens auf, bei `poweroff` und `halt`, nicht bei `reboot`. Fehlt das Programm, steht ein Hinweis unter „Noch zu tun“. Prüfen am Pi: `systemctl is-enabled pisugar-poweroff.service; ls -l /usr/lib/systemd/system-shutdown/tobibox-pisugar-aus` (erwartet: `disabled` und die Datei mit `-rwxr-xr-x`).
13. Kopiert mit `--testmedien` die Testserien, startet MPD (mit `update`) und `tobiboxd`. Danach fragt es MPD, ob noch alle Endungen der Box bedient werden (mp3, m4a, m4b, aac, flac, ogg, opus, wav); sonst steht eine Warnung unter „Noch zu tun“.

Am Ende steht eine Zusammenfassung mit dem, was du noch tun musst (zum Beispiel Neustart oder Leser anstecken).

## Prüfen

```
systemctl status tobiboxd mpd tobibox-audio
journalctl -u tobiboxd -b
journalctl -u tobiboxd -f          # live
ls -l /dev/tobibox-leser           # nur mit angestecktem Leser
```

`tobiboxd` ist gesund, wenn `systemctl status` den Zustand `active (running)` zeigt (der Dienst meldet `READY=1`, sobald MPD
verbunden ist) und im Protokoll `bereit` steht.

Ton-Regler ansehen: `amixer -c Headphones scontrols`. Es gibt `Tobi Hoerspiel` (Startlautstärke) und `Tobi Ton` (fest 100 %).

## Testmedien und Test-Tobies

Für den ersten Tobie-Test braucht der Pi ein Hörspiel. `sudo deploy/pi/install.sh --testmedien` kopiert die vier gesprochenen
Serien aus `box/medien-sprache/` (wie am Mac, `docs/betrieb/mac-prototyp.md`) in `/var/lib/tobibox/medien`:
`test-serie` (Serien-ID `5e1a0c7d9b31`), `lange-serie` (`7b3f2a6e8c14`), `track-test` (`9d4c1e5a2f68`). Die frühere Serie `ueberraschung` (`e2a8b6d0c397`) wird nicht mehr kopiert (Ohne Überraschung, 04.12.); liegt sie von früher noch auf der Box, gilt sie als normale Serie.

- Es kopiert nur Serienordner, die es dort **noch nicht gibt**. Vorhandenes wird weder überschrieben noch gelöscht. Besitz `tobibox`, für `mpd` lesbar.
- MPD liest die Dateien danach neu ein (`update`; `auto_update` ist aus). Die Box liest die Bibliothek beim Start von `tobiboxd`;
  das Skript startet ihn am Ende ohnehin neu. Wer Medien von Hand dazukopiert: `sudo systemctl restart tobiboxd`.
- Die Serien haben eine `serie.json` mit fester Serien-ID. Ein Ordner ohne `serie.json` spielt auch, mit dem Ordnernamen als ID
  (`box/src/tobibox/library.py`, `docs/data-model.md` Abschnitt 5).
- `box/medien-beispiel/` (Piepser) wird bewusst nicht kopiert.

**Einen Tobie einer Serie zuordnen** (am Pi, ohne HA). Die Kennung (UID) kommt vom echten Leser: Tobie auflegen. Ein unbekannter
Tobie steht danach in `unknown.json`; Kennung und Meldung zeigt

```
tobibox status
```

(`install.sh` legt dafür den Starter `/usr/local/bin/tobibox` an: Er setzt die Konfiguration `/opt/tobibox/config/tobibox.toml` und
startet das Werkzeug als Benutzer `tobibox`. Ohne Pfad und ohne `--config` geht es also von jedem Benutzer aus. Zeile „Meldungen: KENNUNG (unbekannt, 1x) …“; die Kennung steht auch im Protokoll, `journalctl -u tobiboxd -b | grep aufgelegt`.) Zuordnen,
solange der Dienst läuft (der Sim-Socket `/var/lib/tobibox/sim.sock` gehört `tobibox`, daher `sudo -u tobibox`):

```
tobibox sim card KENNUNG --serie 5e1a0c7d9b31
```

Das schreibt `/var/lib/tobibox/config.json` (`tobibox sim card`, `box/src/tobibox/cli.py`; am Mac derselbe Befehl, `mac-prototyp.md` Abschnitt 6.2 und
„Sprach-Töne und gesprochene Testmedien“). Für eine einzelne Folge zusätzlich `--folge folge-02.mp3`. Dann den Tobie abheben und wieder auflegen.
`tobibox sim` kennt keinen Befehl, der einen Tobie „auflegt“; ohne echten Leser gibt es hier also keine UID zum Zuordnen.
`--config` steht hinter `sim`, nicht am Ende. **Nur ohne `[mqtt]`:** Ist die Box mit HA verbunden, ordnet nur HA zu; `sim card`
antwortet dann `quelle_nicht_sim` (gewollt, B9). Die Testserien kennt HA nicht; mit HA geht der Test über echte Serien vom NAS.

## Ton: Klinke und I2S (Stand 01.12.)

- **Klinke:** Der Tonweg hat **kein dmix** (`softvol` → `plug` → `hw:Headphones,0`). dmix scheitert oder hängt auf dem Klinkentreiber des Pi (am Pi gemessen).
  Hörspiel und Töne spielen deshalb **nicht gleichzeitig**: Kommt ein Ton, während ein Hörspiel läuft, hält die Box MPD kurz an
  (ohne Zeiger, ohne Meldung), spielt den Ton und setzt das Hörspiel an derselben Stelle fort (B-223; hat das Kind unterdessen
  pausiert, gewechselt oder abgenommen, kommt es nicht zurück). Gibt MPD das Gerät erst kurz nach dem Anhalten frei, meldet `aplay`
  „Device or resource busy“: die Box versucht es alle 0,2 s noch einmal, höchstens 3 s. Bleibt die Karte belegt, geht der Ton
  verloren (Protokoll `geraet_belegt`), das Hörspiel läuft trotzdem weiter. Am Pi mit Klinke noch zu prüfen (Probelauf 2.3).
- **I2S (`--ausgabe i2s`):** bleibt mit dmix (feste 48000 Hz), beides gleichzeitig. Am Pi noch ungeprüft.
- `install.sh` räumt alte dmix-Reste im Speicher (`ipcs`) selbst auf, wenn niemand daran hängt.

## WLAN (Stand 01.12.)

- **Was passiert ist:** Das WLAN-Profil, das der Raspberry Pi Imager anlegt, wird von NetworkManager nur 4-mal automatisch
  versucht. Der Hotspot antwortete nicht, NetworkManager gab auf (`config -> failed`, `no-secrets`) und versuchte es minutenlang
  nicht mehr. Der Pi blieb offline, obwohl der Hotspot wieder da war.
- **Was `install.sh` setzt (Schritt 11):** `connection.autoconnect-retries 0` (unbegrenzt) bei **allen** WLAN-Profilen, egal wie sie heißen,
  nur wo es noch nicht so ist. Für künftige Profile gilt `autoconnect-retries-default=0` in `/etc/NetworkManager/conf.d/tobibox.conf`
  (Vorlage `deploy/pi/networkmanager-tobibox.conf`). Der Abschnitt `[connection]` kennt diese Eigenschaft nicht, deshalb steht sie unter `[main]`.
- **Stromsparfunktion:** bleibt **bewusst** auf der Systemvorgabe. Das Skript fasst sie nicht an. Ob sie Probleme macht, messen wir im Dauerlauf (P.2).
- **iPhone-Hotspot:** Er ist für den Pi am zuverlässigsten sichtbar, solange die Einstellungsseite „Persönlicher Hotspot“ auf dem iPhone offen ist.
- **WLAN-Wächter (B-210, SYSTEM_REV 4):** Nach einer Trennung lässt ein iPhone-Hotspot den Pi manchmal einige Minuten nicht herein;
  NetworkManager meldet `no-secrets` und verbindet das Profil danach nie mehr von selbst. `install.sh` legt deshalb
  `/usr/local/sbin/wlan-waechter` und den Timer `tobibox-wlan-waechter.timer` an (alle 30 s eine Prüfung). Ist das WLAN-Gerät weder verbunden noch
  im Verbinden, probiert der Wächter die Profile mit `autoconnect yes` nach Priorität durch, aber nur die, deren Netz gerade sichtbar ist
  (`nmcli connection up`, höchstens 40 s je Versuch). Er ändert keine Profile und liest keine Passwörter. Journal: `journalctl -t tobibox-wlan`.
  Für eine Box auf altem Stand: `wlan-waechter.md` (Handeinbau).

## Startzeit (Stand 01.12.)

Soll (`docs/timing.md`, Abschnitt 3): **5 V am Pi bis `Bereit` höchstens 8,5 s, Rückfall 15 s.** Gestoppt am 01.12. (vor diesen Änderungen): 18 s bis zur Ansage.

**Was `install.sh` immer tut (ohne Schalter):** MPD wartet nicht mehr auf `network.target` (Messung: `mpd.service` startete bei 6,4 s, obwohl `basic.target`
schon bei 4,4 s da war; erwartete Einsparung rund 2 s), `mpd.conf` ohne Zeroconf und ohne Decoder und Eingabe-Plugins, die die Box nicht braucht (Einsparung
nur Zehntelsekunden: die Init-Aufrufe sind billig, die Zeit steckt vor der ersten MPD-Logzeile im Laden der Bibliotheken), überflüssige Dienste aus.
Die Formate der Box (mp3, m4a, m4b, aac, flac, ogg, opus, wav) bleiben, `install.sh` prüft sie nach dem Start.

**Nur auf Wunsch: `--schneller-start an` (initramfs aus).** Am Pi lief eine initramfs (`Freeing initrd memory`) und zwischen `dwc_otg` und dem Einhängen der
Wurzel lagen 5,8 s. Ohne initramfs mountet der Kernel die Wurzel selbst: ext4 und der SD-Treiber sind im Pi-Kernel fest eingebaut (`CONFIG_EXT4_FS=y`,
`CONFIG_MMC_BCM2835_SDHOST=y`, `bcm2709_defconfig` des Raspberry-Pi-Kernels), und Raspberry Pi OS Bullseye startete so. Wie viel das hier wirklich bringt,
zeigt erst die Messung (nur ein Teil der 5,8 s ist die initramfs). Warum ein Schalter und kein Vorgabewert: Bleibt der Pi dabei stehen, ist die Box nicht mehr per SSH
erreichbar. Das Skript schreibt deshalb nur, wenn alle Prüfungen bestehen (`root=PARTUUID=` oder `/dev/mmcblk…` mit `rootwait` in `cmdline.txt`, kein `init=`,
Wurzel ist ext4 auf der SD-Karte, ext4, `mmc_block` und SD-Treiber stehen in `modules.builtin`), sonst lehnt es ab und sagt warum. `cmdline.txt` fasst es nie an.

Befehlsfolge am Pi:

```
cd ~/Tobi_box && git pull
sudo deploy/pi/install.sh                       # MPD ohne network.target, schlankere mpd.conf
sudo reboot
# Messung A (siehe unten), Werte notieren, dann:
sudo deploy/pi/install.sh --schneller-start an
sudo reboot
# Messung B, vergleichen
```

Zurücknehmen, wenn der Pi läuft: `sudo deploy/pi/install.sh --schneller-start aus`, dann `sudo reboot`.

Zurücknehmen, wenn der Pi **nicht mehr startet** (am Mac): SD-Karte einstecken, die Partition `bootfs` öffnen, `config.txt` mit einem Texteditor öffnen. Die Zeilen

```
# tobibox-schneller-start (vorher: auto_initramfs=1)
auto_initramfs=0
```

durch die eine Zeile `auto_initramfs=1` ersetzen, speichern, Karte auswerfen. Die Sicherung der Datei vor der ersten Änderung des Skripts liegt als
`/boot/firmware/config.txt.vor-tobibox` auf derselben Partition (Achtung: Sie nimmt auch eine Änderung der Tonausgabe zurück, falls `--ausgabe i2s` danach nicht mehr gesetzt war).
Die initramfs-Dateien bleiben auf der Partition liegen; es ändert sich nur diese eine Zeile.

**Nicht umgesetzt (bewusst):**

- `dtoverlay=vc4-kms-v3d` entfernen: Die Box hat keinen Bildschirm, aber es gibt keinen Beleg, dass die Klinke (`Headphones`, hängt an `dtparam=audio=on`)
  ohne diese Zeile unverändert bleibt, und in der Lücken-Liste von `dmesg` taucht vc4 nicht auf. Erst messen (`systemd-analyze blame`, `dmesg`), dann von Hand testen (`aplay -l` danach prüfen).
- `quiet` in `cmdline.txt`: Nutzen nicht gemessen, `cmdline.txt` muss eine einzige Zeile bleiben; ein Fehler heißt: kein Start.
- `disable_splash=1` (zeigt nur den Regenbogen-Bildschirm der Firmware an einem Bildschirm) und `boot_delay`: ohne Bildschirm kein Nutzen; die Vorgabe von `boot_delay` ist in dieser Sitzung nicht belegt worden.
- `dphys-swapfile` später starten oder durch zram ersetzen: Es liegt nicht auf der kritischen Kette von `tobiboxd`; bei 512 MB RAM bleibt die Auslagerungsdatei als Sicherheitsnetz.
- `tobiboxd` ohne `After=mpd.service` starten (Python-Start parallel zu MPD, etwa 1,2 s): Beim ersten fehlgeschlagenen Verbinden meldet der Player `PlayerVerbindung(False)` und
  protokolliert einen Fehler; das ändert das Verhalten beim Start und ist eine Entscheidung (siehe Bericht), nicht Teil dieses Schritts.

## Startzeit messen

Zwei Kaltstarts hintereinander messen (Strom aus, wieder an), damit Ausreißer auffallen.
Nach jedem Neustart, per SSH:

```
systemd-analyze                                     # Kernel + Userspace
systemd-analyze critical-chain tobiboxd.service     # was hält tobiboxd auf?
systemd-analyze blame | head -25                    # die längsten Einheiten
dmesg | grep -E "Run /init|Freeing initrd|mmcblk0|EXT4-fs"   # Zeit der initramfs und des Einhängens der Wurzel
ls /run/initramfs/fsck.log 2>/dev/null && cat /run/initramfs/fsck.log   # lief fsck in der initramfs?
journalctl -u tobiboxd -b -o cat > /tmp/box.log
/opt/tobibox/current/venv/bin/python /opt/tobibox/current/box/tools/measure_boot.py --log /tmp/box.log
```

`measure_boot.py` braucht `--log` (die JSON-Zeilen des Box-Dienstes; am Pi stehen sie im journald). Es rechnet die 1,25 s der ESP32-Firmware dazu
und sagt je Zeile, ob das Soll (Frühton 5 s, `Bereit` 8,5 s, Rückfall 15 s) gehalten ist. Die Stoppuhr am Gerät (Strom bis Ansage) bleibt die Wahrheit; das Skript misst nur,
was der Dienst weiß.

Wenn MPD weiter lang braucht, trennt dieser Test das Laden der Bibliotheken vom Start von MPD selbst:

```
sudo systemctl stop mpd
echo 3 | sudo tee /proc/sys/vm/drop_caches >/dev/null
time /usr/bin/mpd --version >/dev/null      # kalt
time /usr/bin/mpd --version >/dev/null      # warm
```

Ist die kalte Zeit nahe an den früheren 6,6 s, liegt es am Laden der Bibliotheken von der SD-Karte, nicht an der Konfiguration. Mit `systemctl status mpd.socket` sieht man außerdem, ob
MPD per Socket-Aktivierung startet (das ändert, wann Verbindungen angenommen werden).

## Aktualisieren

Der normale Weg für Updates ist der Knopf „Update“ in Home Assistant (Technik › Boxen › Box). Das steht ausführlich in [handbuch.md](handbuch.md), Abschnitt 7 (Rückfall von Hand: Abschnitt 7.5). Er baut einen Stand unter `/opt/tobibox/releases/<Name>/` (Python-Umgebung, Töne, `VERSION`) und legt `/opt/tobibox/current` darauf um. Der bisherige Stand bleibt als Rückfall liegen.

Der volle Aufruf unten ist nur für Systemänderungen (Einheiten, Pakete, `tobibox.toml`, `deploy/pi/SYSTEM_REV`) und für den Neuaufbau gedacht. Er baut ebenfalls einen Stand und startet den Dienst neu. Die Konfiguration unter `/opt/tobibox/config/` und die Daten unter `/var/lib/tobibox/` (Medien, Zustand) bleiben dabei unberührt. Dafür braucht es Netz, für den Download der Python-Pakete.

```
cd ~/Tobi_box && git pull && sudo deploy/pi/install.sh
```

Nur wenn keine Sync-Phase und kein Hörspiel läuft. Die Ordner `/opt/tobibox/app` und `/opt/tobibox/venv` aus der Zeit vor dem Releases-Aufbau werden nicht mehr benutzt und nicht aktualisiert; sie liegen nur noch auf Boxen, die noch nicht umgestellt sind (Box 1, siehe B-240 im Backlog).

**Reihenfolge (Box-Kopien für lange Hörspiele, 07.12.):** Erst die Box aktualisieren, dann Home Assistant; eine neue Box bekommt vor ihrer Einrichtung in HA die aktuelle Software (`box-kopien.md`, Abschnitte 2 und 3).

## Wichtig zu wissen

- Die Lautstärke-Kappung `max_dB` in `/etc/asound.conf` (Vorlage `deploy/pi/asound.conf`) ist ein **Vorschlag** (−12 dB). Der Wert ist
  noch nicht entschieden; er wird im Probelauf (P.2) mit Ohr und Messung festgelegt.
- Wer Passwörter, WLAN-Namen oder den Broker einträgt, tut das nur in `/opt/tobibox/config/tobibox.toml` auf dem Pi, nie im Repo.
- Der Hauptknopf kommt über den `pisugar-server` (`[strom] quelle = "pisugar"`, `taste_pisugar` ist dann an).
- Die Strom-Abfrage am PiSugar läuft alle 2 s (`[strom] intervall_s = 2`, seit 11.12.; vorher 10 s).
- Der LED-Ring: In `tobibox.toml` unter `[led]` steht `treiber = "sim"` (Vorgabe, `install.sh` ändert das nicht). Für den echten Ring auf `treiber = "spi"` setzen (SPI0, GPIO 10 MOSI und GPIO 11 SCLK über den Pegelwandler SN74AHCT125N), dann `sudo systemctl restart tobiboxd`.

## Wartungsmodus (Einrichten ohne Netzteil)

Ohne Strom am Eingang fährt die Box nach 10 min Leerlauf herunter. Zum Einrichten am Pi in
`/opt/tobibox/config/tobibox.toml` unter `[strom]` eintragen:

```toml
leerlauf_abschalten = false
```

Danach `sudo systemctl restart tobiboxd`. Die Box schaltet im Leerlauf dann nie ab, und beim Start steht im
Protokoll die Warnung „Wartungsmodus: Leerlauf schaltet nicht ab“. Hauptknopf lang (fährt immer herunter),
Akku-Tiefstand und Akku-Warnung gelten weiter. Prüfen: `journalctl -u tobiboxd -b | grep wartungsmodus`.

**Nach dem Einrichten die Zeile wieder entfernen oder auf `true` setzen.** Sonst bleibt eine Box im Rucksack an,
bis der Akku leer ist. HA sieht den Wartungsmodus nicht (das bräuchte ein neues Statusfeld im MQTT-Vertrag).
Ohne Programmänderung geht es auch so: `sudo systemctl stop tobiboxd` hält die Abschaltung ebenfalls an.
