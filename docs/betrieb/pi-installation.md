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

Das Skript darf beliebig oft laufen. Es stellt keine Fragen und überschreibt nie eine vorhandene
`/opt/tobibox/config/tobibox.toml`.

## Was es tut

1. Prüft: root, Debian 12, armhf, Python 3.11.
2. Installiert Pakete: `mpd`, `alsa-utils`, `python3-venv`, `rsync`, `minisign`.
3. Legt den Benutzer `tobibox` an (Gruppen `audio`, `dialout`) und die Ordner `/opt/tobibox` (Code, Konfiguration) und
   `/var/lib/tobibox` (Zustand, `medien/`); prüft `noatime`.
4. Kopiert den Code nach `/opt/tobibox/app/box` und baut die Python-Umgebung `/opt/tobibox/venv`.
5. Stellt die Ausgabe ein (`klinke` oder `i2s`) und sucht die ALSA-Karte.
6. Schreibt `/etc/asound.conf` (aus `asound.conf` und `asound.ausgang-klinke.conf` oder `-i2s.conf`), `/etc/mpd.conf` (Sicherung `*.vor-tobibox`; MPD läuft als Benutzer `mpd`), das dauerhafte Protokoll (journald) und die Ton-Regler.
7. Kopiert die Pi-Beispielkonfiguration, falls es noch keine gibt, und erlaubt dem Dienst das Herunterfahren
   (`/etc/sudoers.d/tobibox`, nur `systemctl poweroff`).
8. Schreibt die udev-Regel `/dev/tobibox-leser` mit der Seriennummer des angesteckten ESP32 (genau einer muss stecken).
9. Installiert die Dienste `tobiboxd`, `tobibox-fruehton`, `tobibox-audio` und das Drop-in für MPD. Keiner wartet auf das Netz.
10. Schaltet `NetworkManager-wait-online`, `e2scrub_reap`, `ModemManager`, `bluetooth`, `hciuart` und `keyboard-setup` ab (Startzeit).
11. Stellt das WLAN so ein, dass NetworkManager nie aufgibt (siehe „WLAN“).
12. Prüft `pisugar-server`, `pisugar-poweroff.service` (schaltet den PiSugar nach `poweroff` ab; fehlt er, steht ein Hinweis unter „Noch zu tun“) und I²C.
13. Kopiert mit `--testmedien` die Testserien, startet MPD (mit `update`) und `tobiboxd`.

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
`test-serie` (Serien-ID `5e1a0c7d9b31`), `lange-serie` (`7b3f2a6e8c14`), `track-test` (`9d4c1e5a2f68`), `ueberraschung` (`e2a8b6d0c397`).

- Es kopiert nur Serienordner, die es dort **noch nicht gibt**. Vorhandenes wird weder überschrieben noch gelöscht. Besitz `tobibox`, für `mpd` lesbar.
- MPD liest die Dateien danach neu ein (`update`; `auto_update` ist aus). Die Box liest die Bibliothek beim Start von `tobiboxd`;
  das Skript startet ihn am Ende ohnehin neu. Wer Medien von Hand dazukopiert: `sudo systemctl restart tobiboxd`.
- Die Serien haben eine `serie.json` mit fester Serien-ID. Ein Ordner ohne `serie.json` spielt auch, mit dem Ordnernamen als ID
  (`box/src/tobibox/library.py`, `docs/data-model.md` Abschnitt 5).
- `box/medien-beispiel/` (Piepser) wird bewusst nicht kopiert: Die Serie `ueberraschung` hätte dort einen anderen Inhalt und eine andere ID.

**Einen Tobie einer Serie zuordnen** (am Pi, ohne HA). Die Kennung (UID) kommt vom echten Leser: Tobie auflegen. Ein unbekannter
Tobie steht danach in `unknown.json`; Kennung und Meldung zeigt

```
sudo -u tobibox /opt/tobibox/venv/bin/tobibox status --config /opt/tobibox/config/tobibox.toml
```

(Zeile „Meldungen: KENNUNG (unbekannt, 1x) …“; die Kennung steht auch im Protokoll, `journalctl -u tobiboxd -b | grep aufgelegt`.) Zuordnen,
solange der Dienst läuft (der Sim-Socket `/var/lib/tobibox/sim.sock` gehört `tobibox`, daher `sudo -u tobibox`):

```
sudo -u tobibox /opt/tobibox/venv/bin/tobibox sim card KENNUNG --serie 5e1a0c7d9b31 --config /opt/tobibox/config/tobibox.toml
```

Das schreibt `/var/lib/tobibox/config.json` (`tobibox sim card`, `box/src/tobibox/cli.py`; am Mac derselbe Befehl, `mac-prototyp.md` Abschnitt 6.2 und
„Sprach-Töne und gesprochene Testmedien“). Für eine einzelne Folge zusätzlich `--folge folge-02.mp3`. Dann den Tobie abheben und wieder auflegen.
`tobibox sim` kennt keinen Befehl, der einen Tobie „auflegt“; ohne echten Leser gibt es hier also keine UID zum Zuordnen.

## Ton: Klinke und I2S (Stand 01.12.)

- **Klinke:** Der Tonweg hat **kein dmix** (`softvol` → `plug` → `hw:Headphones,0`). dmix scheitert oder hängt auf dem Klinkentreiber des Pi (am Pi gemessen).
  Hörspiel und Töne spielen deshalb **nicht sicher gleichzeitig**; das ist nur für den Übergang gedacht. Ob die Firmware beide
  Ströme mischt (die Karte hat 8 Unterkanäle), prüfen wir im Probelauf. Ist die Karte belegt, scheitert `aplay` sofort mit
  „Device or resource busy“ und die Box protokolliert `kommando_fehler`. Es blockiert nie, die Box beendet `aplay` ohnehin nach einer Zeitgrenze.
- **I2S (`--ausgabe i2s`):** bleibt mit dmix (feste 48000 Hz), beides gleichzeitig. Am Pi noch ungeprüft.
- `install.sh` räumt alte dmix-Reste im Speicher (`ipcs`) selbst auf, wenn niemand daran hängt.

## WLAN (Stand 01.12.)

- **Was passiert ist:** Das Profil `preconfigured` (aus dem Raspberry Pi Imager) wird von NetworkManager nur 4-mal automatisch
  versucht. Der Hotspot antwortete nicht, NetworkManager gab auf (`config -> failed`, `no-secrets`) und versuchte es minutenlang
  nicht mehr. Der Pi blieb offline, obwohl der Hotspot wieder da war.
- **Was `install.sh` setzt (Schritt 11):** `connection.autoconnect-retries 0` (unbegrenzt) bei **allen** WLAN-Profilen, egal wie sie heißen,
  nur wo es noch nicht so ist. Für künftige Profile gilt `autoconnect-retries-default=0` in `/etc/NetworkManager/conf.d/tobibox.conf`
  (Vorlage `deploy/pi/networkmanager-tobibox.conf`). Der Abschnitt `[connection]` kennt diese Eigenschaft nicht, deshalb steht sie unter `[main]`.
- **Stromsparfunktion:** bleibt **bewusst** auf der Systemvorgabe. Das Skript fasst sie nicht an. Ob sie Probleme macht, messen wir im Dauerlauf (P.2).
- **iPhone-Hotspot:** Er ist für den Pi am zuverlässigsten sichtbar, solange die Einstellungsseite „Persönlicher Hotspot“ auf dem iPhone offen ist.

## Aktualisieren

```
cd ~/Tobi_box
git pull
sudo deploy/pi/install.sh
```

Das Skript kopiert den neuen Code und startet den Dienst neu. Für den Download der Python-Pakete braucht es Netz.

## Wichtig zu wissen

- Die Lautstärke-Kappung `max_dB` in `/etc/asound.conf` (Vorlage `deploy/pi/asound.conf`) ist ein **Vorschlag** (−12 dB). Der Wert ist
  noch nicht entschieden; er wird im Probelauf (P.2) mit Ohr und Messung festgelegt.
- Wer Passwörter, WLAN-Namen oder den Broker einträgt, tut das nur in `/opt/tobibox/config/tobibox.toml` auf dem Pi, nie im Repo.
- Der Hauptknopf kommt über den `pisugar-server` (`[strom] quelle = "pisugar"`, `taste_pisugar` ist dann an).
