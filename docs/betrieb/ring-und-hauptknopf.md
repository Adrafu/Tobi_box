# LED-Ring und Hauptknopf am Pi anschließen (Breadboard, Box 1)

Stand 11.12. (B-065). Wir gehen das im Chat Schritt für Schritt durch; diese Seite ist die Grundlage.

## Was gebraucht wird

- LuMini-Ring 2″ (40× APA102), Pegelwandler SN74AHCT125N (DIP-14), Breadboard, Steckkabel.
- Für den Hauptknopf: Taster, Multimeter.
- Software: Stand `511b192` (Testtag T0). Darin ist der Ring-Treiber. Die PiSugar-Einstellungen beim Start (HW5) haben in diesem Stand noch Fehler (behoben erst in 7a30995, nach dem Update-Umbau). Darum gilt bis zum Umstieg in `tobibox.toml` unter `[strom]`: `pisugar_einstellungen = false`.

## 1. Verdrahtung Ring (Pi aus)

| Von | Nach |
|---|---|
| Pi Pin 2 (5 V) | Chip Pin 14 (VCC) und Ring `5V` |
| Pi Pin 6 (GND) | Chip Pin 7 (GND) und Ring `GND` |
| Pi Pin 19 (GPIO 10, MOSI) | Chip Pin 2 (1A) |
| Pi Pin 23 (GPIO 11, SCLK) | Chip Pin 5 (2A) |
| Chip Pin 3 (1Y) | Ring `DI` (Daten) |
| Chip Pin 6 (2Y) | Ring `CI` (Takt) |
| Chip Pin 1 (1OE) und Pin 4 (2OE) | GND (Kanal 1 und 2 an) |
| Chip Pin 10 und Pin 13 (3OE, 4OE) | 5 V (Kanal 3 und 4 aus) |
| Chip Pin 9 und Pin 12 (3A, 4A) | GND (nicht offen lassen) |

Die Kerbe des Chips zeigt nach links, Pin 1 ist links unten. Die Helligkeit ist in der Software auf 25 % gedeckelt; so reicht der 5-V-Pin des Pi.

## 2. SPI und Paket (einmal)

```bash
sudo raspi-config nonint do_spi 0
sudo usermod -aG spi tobibox
sudo reboot
```

Das Paket `spidev` kommt beim Bau eines Standes mit (Extra `pi`, `deploy/pi/bin/update.sh`). Auf einer Box mit Releases-Aufbau ist also kein `pip` von Hand nötig. Nur auf Box 1, die noch den alten Ordner `/opt/tobibox/venv` hat, gilt bis zur Umstellung (B-240): `sudo /opt/tobibox/venv/bin/pip install "spidev>=3.6,<4"`. Ein Paket, das von Hand in einen Stand unter `releases/` installiert wird, ist beim nächsten Update weg.

Nach dem Neustart: `ls -l /dev/spidev0.0` zeigt das Gerät; `/opt/tobibox/current/venv/bin/python -c "import spidev"` (Box 1: `/opt/tobibox/venv/bin/python`) meldet keinen Fehler.

## 3. Ring einschalten

In `/opt/tobibox/config/tobibox.toml` unter `[led]`: `treiber = "spi"`. Dann `sudo systemctl restart tobiboxd`.

- Sehen: der Ring zeigt den Zustand der Box (Akku-Anzeige, Lauflicht beim Start, Farbe beim Spielen).
- Journal: `journalctl -u tobiboxd -b | grep -iE "spi|ring"`; kein „ohne Ring“.
- Fehlt etwas (SPI aus, Paket fehlt, Gruppe fehlt), steht eine Warnung im Journal und die Box läuft ohne Ring weiter.

## 4. Hauptknopf (erst messen)

Der Hauptknopf kommt parallel zur Taste `BTN` des PiSugar; die Box hört die Taste schon heute (kurz und lang über den `pisugar-server`). Bevor etwas gelötet wird, messen wir (B-096):

1. Spannung zwischen dem `BTN`-Lötpunkt und GND, Taste losgelassen.
2. Dasselbe mit gedrückter Taste.

Ergebnis im Chat melden. Erst danach legen wir fest, wie der Taster angeschlossen wird.

Prüfen, ob die Taste ankommt: `nc -q 1 127.0.0.1 8423` offen lassen und die PiSugar-Taste drücken; es erscheinen `single`, `double` oder `long`. Im Journal von `tobiboxd` steht kurz oder lang am Kern.
