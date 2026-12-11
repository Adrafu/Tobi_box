# Pi-Probelauf: Prüfliste (AP P.2)

Stand: 01.12.2026. Grundlage: `docs/designs/box-software.md`, Abschnitt „Pi-Probelauf (sobald der Pi 3A+ da ist)“,
AP P.2 und die Tabelle „Soll-Werte für den Pi-Probelauf“ (Zeilen 2612 bis 2690), mit den Vorgaben von Tobias vom 01.12.
(Abschnitt „Vorgaben vom 01.12.“ unten). Die Installation steht in `docs/betrieb/pi-installation.md`.

## Wie diese Liste benutzt wird

- **Grundlage, keine Selbstabarbeitung.** Die Prüfungen gehen wir gemeinsam im Chat Schritt für Schritt durch
  (`CLAUDE.md`): ein Schritt mit Befehl und dem, was du sehen oder hören sollst; Tobias meldet das Ergebnis; erst dann
  der nächste Schritt. Niemand arbeitet die Liste allein ab.
- **Soll-Werte sind Vorschläge** der Projektleitung, bis Tobias sie bestätigt oder ändert (`box-software.md`, Zeilen 2655 und 2656).
  Wo Quellen sich widersprechen, gilt die Vorgabe vom 01.12. Widersprüche stehen unten („Befunde aus den Quellen“).
- **Ergebnis** trägt Tobias ein. **Status:** offen, bestanden, verfehlt, verschoben (mit Begründung).
- **Verfehlt:** Rückfallregel aus `docs/timing.md`, Abschnitt 6: erst die Arbeit pro Zyklus senken, dann Rückfrage an Tobias.
  Ein Soll-Wert wird nie still geändert.
- **Befehle** laufen auf dem Pi, per SSH. Für das Werkzeug `tobibox` gilt die Form aus `pi-installation.md`:
  `tobibox <Befehl>` (Starter von `install.sh`, siehe `pi-installation.md`).
- **Protokoll** des Dienstes: `journalctl -u tobiboxd -b -o cat` (eine JSON-Zeile je Ereignis; Ziel `stdout`, `config`
  Abschnitt `[protokoll]`). Die Zeilen bleiben über Neustarts erhalten (Befund 01.12.).

## Vorgaben vom 01.12. (gelten vor dem Design)

- **Start bis bereit:** 8,5 s ab 5 V am Pi, Rückfall 15 s (`docs/timing.md`, Abschnitt 3). Nicht ≤ 40 s
  (`box-software.md`, Zeile 2661; älter, vor Ein/Aus).
- **Neuer Messpunkt Dauerlauf Akku** (Laufzeit beim Abspielen), siehe Abschnitt „Strom und Akku“.
- **Ton:** vorerst über die Klinke (ohne dmix; Hörspiel und Töne evtl. nicht gleichzeitig). I²S mit MAX98357A kommt
  später. Die Prüfpunkte zum Ton gibt es daher zweimal: für die Klinke jetzt und für I²S später. Dazu gehört das
  Festlegen von `max_dB` mit Ohr und Messung.
- **Leser:** wird später angesteckt. Vor dem Anstecken läuft der Probelauf ohne Leser; die Leser-Prüfungen folgen dann.

## Schon erledigt am 01.12. (nicht erneut fordern)

| Punkt | Befund | Beleg |
|---|---|---|
| Start vom Akku | läuft | `docs/plan/stueckliste-und-psp.md`, Zeile 840 (Probelauf Schritt 1–4) |
| I²C (0x57 PiSugar, 0x68 Uhr) | erkannt | Zeile 840 (Schritt 5–6) |
| `pisugar-server` | aktiv, Modell PiSugar 3, `get battery` antwortet | Zeile 840 |
| Lader-Erkennung | `battery_power_plugged` passt zum Netzteil | Zeile 840 (Schritt 7–8) |
| RTC | Uhr des PiSugar gestellt | Zeile 840 |
| Hauptknopf kurz | Hinweiston | Zeile 795 (zweiter Lauf) |
| Hauptknopf lang | sauberes Herunterfahren, danach PiSugar aus | Zeile 795; `pisugar-wecker.md`, Abschnitt 3a |
| Leerlauf-Abschaltung ohne Strom nach 10 min | bestätigt | Zeile 795 („Befund (01.12., geklärt)“) |
| Protokoll über Neustarts | bleibt erhalten | Zeile 795 (zweiter Lauf) |
| Erste Ansage über die Klinke | „Tobibox ist bereit“ beim Start | Zeile 795 |

Nicht erledigt, aber im Probelauf zu prüfen: Hauptknopf an der echten Leitung (BTN, Breadboard; Weg B), Ton am
Lautsprecher (Abschnitte „Ton“ und „Lautstärke-Kappung“).

---

## 1. Start und Zeit

### 1.1 Start: 5 V am Pi bis „Bereit“

- **Soll:** höchstens 8,5 s. **Rückfall:** 15 s (E13). Quelle: `docs/timing.md`, Abschnitt 3, Zeile „5 V am Pi bis Bereit“;
  `docs/betrieb/mac-prototyp.md`, Abschnitt 14.5.
- **Werkzeug:** `box/tools/measure_boot.py` im Repo-Klon auf dem Pi (`~/Tobi_box/box/tools/measure_boot.py`; es gehört nicht zum Stand unter `/opt/tobibox/releases/`, also nach `git pull` weiterhin dort prüfen: `ls ~/Tobi_box/box/tools`). Das Skript ist reine Standardbibliothek und läuft mit `python3`.
- **Methode:** Das Skript rechnet aus Protokoll, `systemd-analyze` und dem Frühdienst die Zeit ab 5 V. Die Firmware
  des ESP32 kommt als Schätzung dazu (`--firmware-s`, Vorgabe 1,25 s). Ablauf:
  1. Pi ganz aus (Netzteil ab, PiSugar aus), dann Strom an.
  2. Stoppuhr ab dem Einschalten; anhalten, wenn die Ansage „bereit“ kommt (Vergleichswert, kein Ersatz für das Skript).
  3. Nach „bereit“ das Protokoll sichern: `journalctl -u tobiboxd -b -o cat > ~/protokoll-start.jsonl`.
  4. Auswerten: `python3 ~/Tobi_box/box/tools/measure_boot.py --log ~/protokoll-start.jsonl`.
  Ohne `--log` bricht das Skript ab (siehe Befunde).
- **Ergebnis:**
- **Status:** offen

### 1.2 Früher Start-Ton (Frühdienst) endet

- **Soll:** höchstens 5 s ab 5 V am Pi. **Rückfall:** Der Frühdienst entfällt, wenn der Python-Start zu lang dauert; der Kern
  spielt dann `start`. Quelle: `docs/timing.md`, Abschnitt 3; `mac-prototyp.md`, 14.5.
- **Werkzeug:** dieselbe Auswertung wie 1.1 (`measure_boot.py`, Zeile „Frühton“).
- **Methode:** wie 1.1; das Skript nennt den Frühton-Wert getrennt.
- **Ergebnis:**
- **Status:** offen

### 1.3 Auflegen aus „Aus“ bis Hörspiel

- **Soll:** 10 s (mit Wecken), Rückfall 15 s. Quelle: `docs/timing.md`, Abschnitt 3.
- **Werkzeug:** Stoppuhr; Protokoll mit `journalctl`.
- **Methode:** Hier geht es um das Wecken durch Tobie. Das ist Schritt 2 von Ein/Aus und ist noch nicht gebaut
  (`mac-prototyp.md`, Abschnitt 13.12 und 14).
- **Ergebnis:**
- **Status:** verschoben bis Schritt 2 (Begründung: Wecken durch Tobie ist nicht gebaut)

### 1.4 Auflegen in „Bereit“ bis Hörspiel

- **Soll:** 3 s. Quelle: `docs/timing.md`, Abschnitt 3 (am Mac gemessen: 0,94 s im Dienst). Die Messung am Ausgang steht unter 4.2.
- **Werkzeug:** `box/tools/measure_audio_latency.py` (siehe 4.2).
- **Ergebnis:**
- **Status:** offen

### 1.5 Tobie liegt beim Start (CUJ 20)

- **Soll:** Liegt ein Tobie beim **Einschalten** ohne Strom, spielt er sofort, sobald „bereit“. Bei einem **Dienst-Neustart**
  bleibt die Box pausiert. Bei Start durch Strom bleibt er pausiert (Entscheidung G, 06.11.; HW8, 11.11.).
  Quelle: `docs/betrieb/mac-prototyp.md`, Abschnitt 12.4; `box-software.md`, Zeile 2665.
- **Werkzeug:** Protokoll (`journalctl -u tobiboxd -b -o cat`), Marker `lauf.json` (am Mac `box/var/lauf.json`; am Pi den Pfad
  im Zustandsordner prüfen, der Pfad ist nicht belegt).
- **Methode:** Tobie auflegen und liegen lassen.
  (a) `sudo systemctl restart tobiboxd`: die Box bleibt pausiert.
  (b) Pi aus und wieder an (Netzteil oder Akku): der Tobie spielt, sobald „bereit“ kommt.
- **Ergebnis:**
- **Status:** offen

---

## 2. Ton (Klinke jetzt, I²S später)

Messung am Ausgang: Mikrofon 10 bis 20 cm vor dem Lautsprecher. Der Pi hat keine Eingangsbuchse; die Aufnahme macht der Mac
oder das Handy (Abschnitt 4.2). Die Lautstärke-Kappung steht am Ende der Liste.

### 2.1 Hörspiel über die Klinke

- **Soll:** Hörspiel ist hörbar, ohne Fehler im Protokoll (`player_fehler`, `kommando_fehler` tauchen nicht auf).
  Quelle: `docs/betrieb/pi-installation.md`, Abschnitt „Ton: Klinke und I2S“.
- **Werkzeug:** `journalctl -u tobiboxd -b -o cat | grep -E 'player_fehler|kommando_fehler'`; Regler `amixer -c Headphones sget 'Tobi Hoerspiel'`.
- **Methode:** Einen Tobie der Testserie `test-serie` (Serien-ID `5e1a0c7d9b31`) zuordnen (Befehl in `pi-installation.md`,
  Abschnitt „Testmedien und Test-Tobies“) und auflegen.
- **Ergebnis:**
- **Status:** offen

### 2.2 Töne über die Klinke

- **Soll:** Töne sind hörbar; `aplay` über das Gerät `tobi_ton` meldet keinen Fehler. Quelle: `box/config/tobibox.pi.example.toml`,
  Abschnitt `[toene]` (Befehl `aplay -q -D tobi_ton`).
- **Werkzeug:** Protokoll wie in 2.1.
- **Methode:** Die Ansage „bereit“ beim Start ist am 01.12. schon gelaufen. Wiederholen mit einem Ton aus dem Ordner
  `box/sounds/sprache`.
- **Ergebnis:**
- **Status:** Ansage 01.12. bestanden; Wiederholung offen

### 2.3 Hörspiel und Ton gleichzeitig (nur Klinke)

- **Soll:** nicht festgelegt. Die Quelle sagt nur, dass es nicht sicher geht (`pi-installation.md`, Abschnitt „Ton“:
  „nicht sicher gleichzeitig … prüfen wir im Probelauf“). Tobias entscheidet, ob der Übergang so tragbar ist.
- **Werkzeug:** `aplay -q -D tobi_ton <Datei>` während ein Hörspiel läuft; `journalctl ... | grep -E "kommando_fehler|geraet_belegt|geraet_frei"`.
- **Methode:** Hörspiel starten, dann einen Ton abspielen. Notieren: Ton hörbar ja/nein, Hörspiel unterbrochen ja/nein,
  Protokollzeile ja/nein. Bei Belegung kommt `Device or resource busy`.
- **Ergebnis:**
- **Status:** Soll festgelegt (Tobias 11.12.): Hörspiel kurz pausieren, Ton spielen, dann weiter. Gebaut (B-223), am Pi offen: Hörspiel starten, Ton auslösen (z. B. Weiter am letzten Track), erwartet: Ton hörbar, Hörspiel setzt an derselben Stelle fort; Journal `geraet_frei` (Wiederholung nötig) oder `geraet_belegt` (Ton verloren)

### 2.4 I²S mit MAX98357A (später, nicht jetzt)

- **Soll:** wie 2.1 bis 2.3 und die Lautstärke-Kappung, auf dem Gerät mit dem Verstärker. Quelle: `pi-installation.md`, Schalter `--ausgabe i2s`.
- **Werkzeug:** `sudo deploy/pi/install.sh --ausgabe i2s`, Neustart, dann `install.sh --ausgabe i2s` erneut (Kartenname);
  `cat /proc/asound/cards`; `amixer -c <Name> scontrols`.
- **Methode:** Dieselben Prüfungen wie oben. Zusätzlich: Gleichzeitigkeit mit dmix (Vorgabe I²S: „beides gleichzeitig“,
  `pi-installation.md`), Befund notieren.
- **Ergebnis:**
- **Status:** verschoben bis der MAX98357A am Breadboard hängt

---

## 3. Leser und Tobies

Der Leser (ESP32-S3 + PN5180, USB) wird später angesteckt. Bis dahin sind die Punkte 3.1 bis 3.6 **verschoben**.

### 3.1 Leser erkannt (udev-Regel)

- **Soll:** `/dev/tobibox-leser` existiert, wenn genau ein Leser steckt. Quelle: `pi-installation.md`, Schritt 8 und Abschnitt „Prüfen“.
- **Werkzeug:** `ls -l /dev/tobibox-leser`; bei neu angestecktem Leser `sudo deploy/pi/install.sh` erneut ausführen.
- **Ergebnis (02.12., Tobias):** Ohne Regel nur `/dev/ttyACM0` (lsusb: `303a:1001 Espressif USB JTAG/serial debug unit`).
  Nach `install.sh` (ohne `git pull`): `/dev/tobibox-leser -> ttyACM0`, im Protokoll `leser_verbunden` (fw 1.0.0, proto 1).
  Auflegen und Abheben kommen an: NTAG-Karte (`typ ntag`) und Tonie (`typ iso15693`, `tonie true`). Eine unbekannte Karte
  spielt die Ansage „den Tobie kenn ich noch nicht“ und die Überraschung. (Stand 02.12. Seit Ohne Überraschung, 04.12.: Die Ansage, dann blau pulsierend und still, ohne Überraschung.)
- **Status:** **erledigt**

**Beobachtungen 02.12. (Leser und Ton):**
- Ein Hörspiel per Tobie ist noch nicht prüfbar: Die Box ist mit HA verbunden (`sim card` → `quelle_nicht_sim`, gewollt), auf
  der Box liegen nur die Testserien (`install.sh --testmedien`), der Sync bricht mit `kein_platz` ab. Prüfung mit „Auswahl je Box“ (AW5).
- **Sehr leise über die Klinke (In-Ears):** Mit den Platzhaltern `[lautstaerke] start = 20, max = 40` kaum hörbar, auch die
  Ansagen (die Töne werden auf die aktuelle Lautstärke skaliert). Ein `speaker-test` direkt auf `plughw:Headphones` ist deutlich
  lauter, Klinke und Kopfhörer sind also in Ordnung. Mit `start = 70` hörbarer, mit `start = 100, max = 100` gut hörbar; danach auch `kopfhoerer = 100` (alles Testwerte, stehen so in der Pi-Konfiguration; vor dem Alltag festlegen, vor allem `kopfhoerer`); „Tobibox ist bereit“ bleibt leise, weil der
  Frühton auf `kopfhoerer` (30) begrenzt ist (gewollt). Startwert, Höchstwert und `max_dB` legt Tobias mit dem Verstärker (I²S)
  und dem echten Lautsprecher fest (P.2); die Klinke mit In-Ears ist dafür kein Maßstab.
- **„Tobibox ist bereit“ bleibt leise, auch mit `kopfhoerer = 100`:** Nach `systemctl restart tobiboxd` meldet `quiet` zuerst
  `zeit unsicher` → „leiser“, Grenze 15 %; `bereit` und die Ansage kommen in genau diesem Moment, gut 2 s später gilt „normal“
  (Protokoll 02.12., 07:39:34–37 UTC). Gewollte Vorsicht, aber die Ansage läuft immer hinein. Prüfen beim Neustart des ganzen Pi
  (PiSugar-Uhr, Startzeit-Messung P.2). Ist sie dort auch leise: Startansage wartet kurz (wenige Sekunden) auf die Uhr. Offen.
- Kleiner Fehler: `tobibox status` zeigt am Pi „Leser: unbekannt … Dienst läuft nicht?“, obwohl er läuft, und nennt
  `journalctl -u tobibox` statt `tobiboxd` (`box/src/tobibox/cli.py`). Nur Anzeige; behoben (Ü3-B1, Ü3-B2): der Leser-Zustand kommt bei laufendem Dienst aus dessen Status, der Hinweis nennt `tobiboxd`.

### 3.2 Auflegen: Zeit bis zum ersten Ton ≤ 1,0 s

- **Soll:** unter 1,0 s, für NTAG-Karte, offenen Tonie und gesperrten Tonie. Quelle: `docs/timing.md`, Abschnitte 3 und 5;
  `box-software.md`, Zeile 2662 (Pi).
- **Werkzeug:** `box/tools/measure_audio_latency.py` (Mac, Auswertung), Protokoll vom Pi.
- **Methode:** Aufnahme am Mac (`rec -r 44100 -c 1 ~/aufnahme.wav`) neben dem Pi-Lautsprecher. Danach am Pi
  `journalctl -u tobiboxd -b -o cat > ~/protokoll-leser.jsonl` und auf den Mac kopieren. Auswertung:
  `python box/tools/measure_audio_latency.py protokoll-leser.jsonl --wav aufnahme.wav --sync-start --klick`.
  `--sync-start` braucht die Marke: erst die Aufnahme starten, dann den Dienst neu starten (`sudo systemctl restart tobiboxd`).
  Die Aufnahmestelle für den Klack ist der Mikrofon-Platz.
- **Ergebnis:**
- **Status:** verschoben bis der Leser angesteckt ist

### 3.3 Abheben: Zeit bis „Ton aus“ ≤ 1,5 s

- **Soll:** unter 1,5 s (1,1 s Lücke, bis 200 ms Zyklus, Messwert). Quelle: `docs/timing.md`, Abschnitte 1 und 3.
- **Werkzeug und Methode:** wie 3.2, Abheben mit anschließendem Pausieren.
- **Ergebnis:**
- **Status:** verschoben bis der Leser angesteckt ist

### 3.4 Lücken 0,8 s und 1,0 s: keine Pause

- **Soll:** null Pausen in 20 Versuchen. Quelle: `docs/timing.md`, Abschnitt 2 („Lücken (CUJ 8)“).
- **Werkzeug:** `journalctl -u tobiboxd -b -o cat | grep '"ereignis":"abgehoben"'` (darf bei Lücken unter 1,1 s nichts liefern).
- **Methode:** Tobie spielen lassen, 10-mal für etwa 0,8 s und 10-mal für 1,0 s abheben und sofort auflegen.
- **Ergebnis:**
- **Status:** verschoben bis der Leser angesteckt ist

### 3.5 Leser-Neustart (USB-Kabel ziehen und stecken)

- **Soll:** wie in `docs/betrieb/mac-prototyp.md`, Abschnitt 11.3 (der Dienst verbindet sich neu; nichts bleibt hängen).
- **Werkzeug:** Protokoll; Abschnitt 11.3 nennt die Zeilen.
- **Ergebnis:**
- **Status:** verschoben bis der Leser angesteckt ist

### 3.6 Vorführung der CUJ-Tests wie am Mac

- **Soll:** CUJ 1, 2, 5, 6, 8 und 13 laufen mit echtem Leser, wie in `docs/betrieb/mac-prototyp.md`, Abschnitte 8 und 11.2.
  Dazu die Zuordnung der Testserien (Pi-Befehl in `pi-installation.md`).
- **Ergebnis:**
- **Status:** verschoben bis der Leser angesteckt ist

### 3.7 Firmware-Zeiten (`cycle_ms`, `HB`-Zeile)

- **Soll:** wie `docs/timing.md`, Abschnitt 3 (NTAG-Karte etwa 176 ms, offener Tonie etwa 58 ms; Streuung unter 200 ms).
- **Werkzeug:** Serieller Monitor. Am Mac beschrieben (`pio device monitor -b 115200`); am Pi ist der Weg nicht belegt und
  muss vorher geklärt werden.
- **Status:** optional, Methode am Pi offen

---

## 4. Strom und Akku

### 4.1 Erledigt am 01.12.

Start vom Akku, PiSugar-Anbindung, Lader-Erkennung, RTC, Hauptknopf kurz und lang, Leerlauf-Abschaltung nach 10 min ohne Strom.
Siehe Tabelle „Schon erledigt“ oben. Nicht erneut prüfen.

### 4.2 Dauerlauf Akku (neu, Laufzeit beim Abspielen)

- **Soll:** eine Laufzeit beim Abspielen, Schätzung 8 bis 9 h (`docs/plan/stueckliste-und-psp.md`, Zeile 794). Das ist
  die Messung, kein Grenzwert; Tobias bewertet das Ergebnis.
- **Werkzeug:** `get battery` und `get battery_power_plugged` über den `pisugar-server` (`docs/betrieb/pisugar-wecker.md`,
  Abschnitte 1 und 2); Protokoll für das Ende (`akku_tiefstand`, siehe 4.4).
- **Entscheidung 11.12. (Tobias, B-017):** eine lange Folge in Schleife, kein Neustart je Folge. Wie die Schleife technisch läuft (der Dienst hat keinen Schleifenbetrieb), wird vor der Messung festgelegt.
- **Vorbereitung:** Akku voll laden, Netzteil ab, Hörspiel läuft. Offen ist, wie das Hörspiel „in Schleife“ läuft
  (siehe Befunde): Der Dienst hat keinen Schleifenbetrieb (`player.py`, Zeile 400: MPD `repeat 0`), und die Testserien sind nur 90 s lang.
- **Methode:** Mitschreib-Kommando, in einer eigenen SSH-Sitzung starten, Ende mit `Ctrl+C` (oder es endet mit dem Herunterfahren):

```
while true; do
  echo "$(date '+%F %T') | $(echo 'get battery' | nc -q 0 127.0.0.1 8423) | $(echo 'get battery_v' | nc -q 0 127.0.0.1 8423) | $(echo 'get battery_power_plugged' | nc -q 0 127.0.0.1 8423)" >> ~/dauerlauf-akku.txt
  sleep 60
done
```

  Die Datei liegt in `~/dauerlauf-akku.txt`. Vor dem Start prüfen: `get battery_v` ist in den Quellen **nicht belegt**
  (siehe Befunde). Prüfen mit `echo 'help xx' | nc -q 0 127.0.0.1 8423` (`pisugar-wecker.md`, Abschnitt 1). Ist der Befehl
  nicht da, die Zeile weglassen. Und `nc -q 0` prüfen, je nach Netcat-Variante auf dem Pi.
- **Ergebnis:** Laufzeit in Stunden (Start 100 % bis Herunterfahren), letzter Akkustand, Datei: `~/dauerlauf-akku.txt`
- **Status:** offen

### 4.3 Netzteil dran: keine Abschaltung

- **Soll:** Mit Strom am Eingang fährt die Box nie von selbst herunter (CUJ 23). Quelle: `docs/betrieb/mac-prototyp.md`, Abschnitt 14.1 und 14.2.
- **Werkzeug:** `journalctl -u tobiboxd -b -o cat | grep '"ereignis":"herunterfahren"'` (darf nicht auftreten, solange Strom anliegt).
- **Methode:** Netzteil an, mindestens 15 min ohne Wiedergabe liegen lassen.
- **Ergebnis:**
- **Status:** offen

### 4.4 Akku-Tiefstand: Warnung und Herunterfahren

- **Soll:** Warnung bei 10 % (`warnung_prozent`), Herunterfahren bei 5 % (`tiefstand_prozent`), Ton „Mein Akku ist fast leer. Ich gehe gleich aus.“ (`akku_leer`).
  Quelle: `box/src/tobibox/config.py`, Zeilen 245 und 246; `mac-prototyp.md`, Abschnitt 13.8, Buchstabe b.
- **Werkzeug:** `journalctl -u tobiboxd -b -o cat | grep -E 'akku_tiefstand|akku_leer'`.
- **Methode:** Ist mit dem Dauerlauf (4.2) verbunden: Das Ende des Laufs ist der Tiefstand. Der Ton hört sich am echten
  Lautsprecher an; den Ton selbst beurteilt Tobias.
- **Ergebnis:**
- **Status:** offen

### 4.5 Herunterfahren: Kommando und Ausschalten des PiSugar

- **Soll:** `sudo -n systemctl poweroff` läuft mit dem Dienstbenutzer; danach schaltet der PiSugar ab (Power bleibt unberührt).
  Quelle: `pi-installation.md`, Schritt 7; `pisugar-wecker.md`, Abschnitt 3a; `mac-prototyp.md`, Abschnitt 13.12 (Frist 60 s).
- **Werkzeug:** `journalctl -u tobiboxd -b -o cat | grep herunterfahren`; `systemctl is-enabled pisugar-poweroff` (seit 08.12. `disabled`; der Hook `tobibox-pisugar-aus` schaltet den PiSugar am Ende des Herunterfahrens ab, siehe `pi-installation.md`, Schritt 12).
- **Methode:** Hauptknopf lang (BTN) drücken. Danach prüfen, ob der Pi aus ist und der PiSugar mit ausgeht.
- **Ergebnis:**
- **Status:** erledigt am 01.12. für den Hauptknopf; Dienst-Kommando am Pi noch zu bestätigen (Frist 60 s offen)

### 4.6 WLAN-Stromsparfunktion (nur bei Bedarf)

- **Soll:** kein Soll-Wert. Die Stromsparfunktion bleibt auf der Systemvorgabe. Ob sie Mehrverbrauch bringt, misst der Dauerlauf
  (`pi-installation.md`, Abschnitt „WLAN“; `stueckliste-und-psp.md`, Zeile 795). Zu messen: Dauerlauf mit und ohne WLAN-Stromsparfunktion.
- **Status:** optional, nicht in der Tabelle von P.2 eingetragen

---

## 5. Speicher und Temperatur

### 5.1 Belegter Arbeitsspeicher, alle Dienste laufen

- **Soll:** höchstens 300 MB belegt. Quelle: `box-software.md`, Zeile 2660.
- **Werkzeug:** `free -m` (Standard unter Pi OS). Die Spalte `used` ist der belegte Speicher; ob `buff/cache` dazugehört,
  ist nicht festgelegt (Vorschlag: nicht dazu).
- **Methode:** Zehn Minuten nach dem Start, alle Dienste laufen (`systemctl status tobiboxd mpd tobibox-audio`). Hinweis: Der Sync
  (Stufe 3a) läuft noch nicht. Der Wert gilt also ohne Sync-Last; die Last des Syncs prüft Stufe 3a.
- **Ergebnis:**
- **Status:** offen (Definition „belegt“ und Speichergröße klären, siehe Befunde)

### 5.2 Temperatur (nur protokollieren)

- **Soll:** kein Soll-Wert (`box-software.md`, Zeile 2668). Nur mitschreiben.
- **Werkzeug:** `vcgencmd measure_temp` und `vcgencmd get_throttled` (Pi-OS-Werkzeuge, im Repo nicht belegt).
  Am 01.12. lag `throttled` bei `0x0` (`stueckliste-und-psp.md`, Zeile 840).
- **Methode:** Temperatur und `throttled` alle paar Minuten während des Dauerlaufs (4.2) notieren.
- **Zweite Messung, schlimmster Fall (neu, Tobias 02.12.):** im **fertigen Gehäuse, Deckel zu**, am Lader, großer Sync (viele GB).
  Alle 5 min `vcgencmd measure_temp`, `vcgencmd get_throttled` und dazu die Temperatur **neben der Akkuzelle** (Fühler oder
  Thermometer) mitschreiben, bis der Sync fertig ist. Grund: Der Sync läuft meist am Lader, also wird der Pi warm, während der Akku
  lädt. Die LiPo-Zelle soll beim Laden nicht über etwa 45 °C kommen, das PETG-Gehäuse soll nicht weich werden. Ergebnis entscheidet
  über Lüftungsschlitze, Kühlkörper und Abstand Zelle–Pi; bei Bedarf Idee: Box meldet die Temperatur an HA und schiebt den Sync bei
  Hitze auf (eigenes Thema).
- **Beobachtung 02.12. (ohne Gehäuse):** großer Sync auf Akku in einer Tasche: 72,0 °C, `throttled=0x80008` (weiche
  Temperaturgrenze aktiv, Pi drosselt sich selbst); danach am Lader offen 41,9 °C, `0x80000` (nur „war einmal“). Keine Unterspannung.
- **Ergebnis:**
- **Status:** offen

### 5.3 Protokoll-Platz (journald)

- **Soll:** höchstens 50 MB (`SystemMaxUse=50M`). Quelle: `deploy/pi/journald-tobibox.conf`; `box-software.md`, Zeile 2637.
- **Werkzeug:** `journalctl --disk-usage`.
- **Ergebnis:**
- **Status:** offen

---

## 6. Stromausfall

### 6.1 Dateien nach hartem Ausschalten lesbar

- **Soll:** Nach hartem Ausschalten ist jede Zustandsdatei lesbar; das Protokoll zeigt kein `datei_verloren`.
  Quelle: `box-software.md`, Zeilen 2340 und 2669; `box/src/tobibox/store.py`, Zeile 225.
- **Werkzeug:** `journalctl -u tobiboxd -b -o cat | grep -E 'datei_(defekt|verloren|aus_bak)'` (store.py, Zeilen 218 bis 225);
  danach `tobibox status` (sie liest die Dateien).
- **Methode:** Ein Hörspiel läuft (Zeiger werden geschrieben). Pi hart ausschalten: Hauptknopf-Power lang am PiSugar
  (`pisugar-wecker.md`, Abschnitt 3a: „Lang: hart aus“), oder Netzteil ziehen. Danach Pi an, Prüfung wie oben.
  Die Zahl der Wiederholungen ist offen (Vorschlag: mehrmals, zu verschiedenen Zeitpunkten während des Schreibens).
- **Hinweis:** Der Container-Test `box/tests/unit/test_store_powerloss.py` (`box-software.md`, Zeile 2331) ist kein Pi-Test.
- **Ergebnis:**
- **Status:** offen

---

## 7. Schreibbudget

### 7.1 Zeigerschreibungen höchstens 320 je Tag und Box

- **Soll:** höchstens 320 Schreibvorgänge für den Zeiger je Tag und Box (2 h Wiedergabe, 40 Pausen oder Wechsel, 40 Track-Wechsel).
  Quelle: `box-software.md`, Zeilen 1700 bis 1704 (Entscheidung F, 05.11.); Datenmodell 1.7 (`docs/designs/gehoert.md`, Zeile 23).
- **Werkzeug:** **Es gibt keinen Zähler im Code.** Eine Messung ist also noch nicht festgelegt.
- **Vorschlag (offen):** Die Änderungszeit von `/var/lib/tobibox/resume.json` (Zustandsordner laut `tobibox.pi.example.toml`,
  Abschnitt `[pfade]`) über eine Stunde mit `stat -c %y` mitschreiben und die Änderungen zählen. Das ist eine Näherung.
- **Ergebnis:**
- **Status:** Methode festgelegt (Tobias 11.12.): Zähler in der Box (Bau B-055)

### 7.2 Protokoll-Schreibungen

- **Soll:** Die Protokollgröße bleibt bei der Obergrenze von 5.3. Die Zahl der Schreibungen selbst ist nicht vorgegeben.
- **Status:** siehe 5.3

---

## 8. Lautstärke-Kappung

Die harte Kappung ist `max_dB` im ALSA-`softvol` (`deploy/pi/asound.conf`, Zeilen 8 bis 12 und 28 bis 52). Die Vorgabe ist −12 dB,
ein **Vorschlag**, noch nicht entschieden. Min_dB ist −63 dB; zusammen 51 dB, passend zu `softvol_bereich_db` in der
Pi-Konfiguration.

### 8.1 max_dB festlegen (Ohr und Messung)

- **Soll:** Ein Wert, den Tobias mit dem Ohr bestätigt und den man an einer festen Stelle messen kann. Startwert −12 dB.
  Quelle: `asound.conf`, Zeile 9; `pi-installation.md`, Abschnitt „Wichtig zu wissen“.
- **Werkzeug:** `amixer -c Headphones sset 'Tobi Hoerspiel' 100%` und `amixer -c Headphones sget 'Tobi Hoerspiel'`. Die Ausgabe
  nennt den Wert in dB; bei 100 % muss das `max_dB` sein (etwa −12,00 dB). Gleiches für `Tobi Ton`.
- **Methode:** Hörspiel bei 100 % laufen lassen, Lautstärke mit dem Ohr beurteilen (Tobias). Pegel an einem festen Punkt
  mit Mikrofon und Pegelanzeige messen (Mac oder Handy; die Messung gehört nicht ins Repo). Ergebnis: neuer Wert in `asound.conf`
  und `softvol_bereich_db` in `tobibox.toml`, dann ein Test (`box/tests/unit/test_deploy_configs.py` prüft den Zusammenhang).
- **Ergebnis:**
- **Status:** offen (Entscheidung Tobias)

### 8.2 Kappung hält bei Dienst-Absturz und Neustart

- **Soll:** Der Ausgang bleibt bei Dienst-Absturz und nach Neustart unter der Grenze. Quelle: `box-software.md`, Zeile 2666.
- **Werkzeug:** `amixer -c Headphones sget 'Tobi Hoerspiel'`; MPD-Lautstärke `(printf 'status\n'; sleep 1) | nc localhost 6600 | grep volume`
  (wie in `mac-prototyp.md`, Abschnitt 11.6).
- **Methode:**
  (a) Hörspiel läuft. `sudo systemctl kill -s KILL tobiboxd`. Nach dem automatischen Neustart den Regler lesen: nie über max_dB.
  (b) `sudo reboot`, danach `amixer -c Headphones sget 'Tobi Ton'` (soll 100 % sein, `asound.conf`, Zeile 12).
- **Ergebnis:**
- **Status:** offen

### 8.3 Startlautstärke

- **Soll:** Der Regler startet bei `start` aus `[lautstaerke]` (Platzhalter `start = 20`, Pi-Vorlage) und nie darüber.
  Quelle: `box/config/tobibox.pi.example.toml`, Abschnitt `[lautstaerke]`; `deploy/pi/mpd.service.d/startvolume.conf`.
- **Werkzeug:** MPD-Befehl wie 8.2.
- **Ergebnis:**
- **Status:** offen (Wert mit Tobias festlegen, siehe Befunde zu `max = 40`)

---

## Befunde aus den Quellen (Widersprüche)

1. **Startzeit:** `docs/designs/box-software.md:2661` (Start bis bereit ≤ 40 s, „Strom an“) gegen `docs/timing.md`, Abschnitt 3
   (5 V am Pi bis Bereit 8,5 s, Rückfall 15 s) und `docs/plan/stueckliste-und-psp.md:794`. Gilt: Vorgabe 01.12. (8,5 s).
   Die Liste nutzt den Wert ab 5 V (nicht ab Strom), wie `timing.md`.
2. **Bezugszeit:** `box-software.md:2661` („Strom an“) gegen `timing.md`, Abschnitt 1 und 3 („ab 5 V“). Der Unterschied ist die
   Firmware-Zeit von etwa 1,25 s (Schätzung).
3. **Auflegen und Abheben:** `box-software.md:2662` und `2664` setzen „≤“ (1,0 s, 1,5 s); `docs/timing.md:9` schreibt „unter“.
   Geringer Unterschied; die Liste folgt `timing.md` (Grenze gerade nicht erreicht).
4. **`measure_boot.py`:** Der Kopf des Skripts (`box/tools/measure_boot.py`, Zeile 6) nennt den Aufruf ohne `--log`.
   Das Programm verlangt `--log` (Zeile 169, `p.error`). Die Liste nutzt `--log`.
5. **`get battery_v`:** steht in `docs/plan/stueckliste-und-psp.md:794` als Befehl für den Dauerlauf. In `pisugar-wecker.md`
   (Befehlstabelle, Abschnitt 2) und in `box/src/tobibox/power.py` gibt es ihn nicht. Vor dem Dauerlauf am Pi prüfen (`help xx`).
6. **Arbeitsspeicher:** `box-software.md:676` nennt 512 MB RAM, `stueckliste-und-psp.md:840` nennt 425 MiB (sichtbar am Pi).
   Die Grenze 300 MB ist ohne Definition, was „belegt“ heißt.
7. **Lautstärke-Vorgabe:** `box/config/tobibox.pi.example.toml`, Abschnitt `[lautstaerke]`, hat `max = 40`, der ALSA-Wert ist −12 dB.
   Die Einheiten und das Verhältnis zueinander sind in den Quellen nicht erklärt.
8. **Klinke und dmix:** `deploy/pi/asound.conf`, Zeile 15 („plug -> hw oder dmix“), gegen `asound.ausgang-klinke.conf`, Zeile 1
   („OHNE dmix“) und `pi-installation.md`. Die Klinken-Datei gilt; der Kommentar in `asound.conf` ist allgemein.
9. **Schreibbudget:** Der Wert 320 steht in `box-software.md`, Zeile 1703. Im Code gibt es keinen Zähler (Abschnitt 7.1).
10. **Tobies für den Dauerlauf:** `mac-prototyp.md`, Abschnitt 11.7 und `pi-installation.md`, „Testmedien“: Die Testserien sind kurz
    (90 s). Eine Schleife dauert damit nicht 8 bis 9 h.

## Offene Fragen an Tobias

- **Dauerlauf:** Wie entsteht das Hörspiel „in Schleife“? Vorschlag: eine einzelne Folge von etwa 9 bis 10 h Länge (im Repo gibt es
  keine), oder Neustart des Tobie nach jeder Folge (dann erst die Abfrage, wie oft). Die Entscheidung liegt bei Tobias.
- **Dauerlauf:** `get battery_v` nutzen, wenn der `pisugar-server` ihn kennt? Erst prüfen (`help xx`).
- **Ton:** Gleichzeitigkeit Hörspiel und Ton über die Klinke: Welches Verhalten ist tragbar? (Soll fehlt.)
- **Ton:** Welcher Pegel an der festen Messstelle ist die Grenze, und wer legt den Wert fest (Ohr allein oder mit Messung)?
- **Lautstärke:** Verhältnis von `max = 40` (`[lautstaerke]`) zum ALSA-Wert −12 dB (Einheiten klären).
- **Arbeitsspeicher:** Was genau ist „belegt“ (`used`, mit oder ohne `buff/cache`)? Die Grenze ist ohne Sync-Last gemeint.
- **Schreibbudget:** Wie zählen wir? Vorschlag in 7.1; Entscheidung Tobias oder Projektleitung.
- **Stromausfall:** Wie oft und zu welchen Zeitpunkten? Die Methode in 6.1 ist ein Vorschlag.
- **Temperatur:** `vcgencmd` ist im Repo nicht belegt; die Methode am Pi bestätigen.
- **Ton am Ausgang:** Der Pi hat keine Eingangsbuchse. Die Aufnahme macht der Mac oder das Handy am Pi-Lautsprecher.
  Ob „Loopback“ (wie in P.2 genannt) überhaupt geht, ist offen; Vorschlag: Mikrofon.
- **WLAN-Stromsparfunktion:** Soll sie im Dauerlauf mit messen? Derzeit nicht in der P.2-Tabelle.
- **Hauptknopf-Leitung (BTN):** Spannung am Breadboard messen (`pisugar-wecker.md`, Abschnitt 3a, „Offen“), bevor der Probelauf den ESP32 einbezieht.
