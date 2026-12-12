# Box-Update aus HA: Abnahme U4 an Box 2

**Ergebnis 12.12.: bestanden** (alle Schritte an Box 2, Teil A mit Marke `box-v0.2.1` nach Fix U4-B5; Befunde unten) · Stand 11.12. abends (Entwurf, Abnahme am 12.12.) · Grundlage: `docs/designs/box-update.md` Abschnitte 2 bis 10 (Rev. 3), `docs/data-model.md` 6 und 7, Reviews `review_code_u1.md` bis `_u3.md` · Code: U1 (4539848), U2 (a28281b), U3 (ee593c5), Befunde behoben (B-060 bis B-064, B-207 bis B-209), Marke `box-v0.2.0` auf `ad7d274`, HA eingespielt (`ad7d274`).
Ablauf wie immer: die Projektleitung geht die Schritte im Chat einzeln mit Tobias durch; Tobias meldet das Ergebnis, dann der nächste Schritt. Nichts nebenher im echten HA tun (nur die Knöpfe, die ein Schritt nennt). Jeder Befehlsblock beginnt mit `date +%T`.

## Ziel

Belegen, dass das Update aus HA an einer echten Box heil läuft und dass jede Störung auf dem alten, laufenden Stand endet, ohne dass jemand an den Pi muss. Gemessen wird dabei, was F-U1 (B-047) noch offen hat: Dauer, RAM-Spitze, `pip`.

## Besonderheiten dieser Abnahme

- **Box 2, nicht Box 1** (Box 1 ist aus). Box 2 ist frisch mit `install.sh` eingerichtet und hat den Releases-Aufbau schon: `/opt/tobibox/releases/0.0.0-769-g49983c5`, `current` darauf, Version 0.0.0. **Der Schritt „Umstieg“ aus Design 10 und 7 entfällt hier.** Er bleibt für Box 1 offen (später, mit dem vollen `install.sh` der Marke; dort die alten Ordner `/opt/tobibox/venv` und `app` nach der Abnahme löschen).
- **Leser:** Box 2 nutzt vorerst den Leser von Box 1. Die Prüfung nach dem Umlegen verlangt `HELLO` nur, wenn ein Leser angesteckt ist (Design 5.6; 20 s Schonfrist). Vor Schritt 1 klären, ob der Leser an Box 2 steckt (Schritt 0).
- **Nur eine öffentliche Marke (`box-v0.2.0`).** Die Störfälle brauchen weitere Marken. **Keine davon wird öffentlich gesetzt.** Der Code lässt das zu: `update.sh` nimmt die Quelle aus `TOBIBOX_REPO_URL` (Vorgabe GitHub) und `update.sh` liest die Anfrage aus einer Datei. Wir legen auf Box 2 ein **lokales Testrepo** an (`/var/lib/tobibox-abnahme/repo`, nur root, nur auf Box 2) mit eigenen Testmarken `box-v0.2.1` bis `box-v0.2.10`, hängen es per Drop-in an `tobibox-update.service` und schreiben die Anfrage mit einem kleinen Hilfsskript (Teil B). Das ist Systemarbeit am Pi von Hand und wird am Ende zurückgebaut (Aufräumen). **Die Projektleitung setzt für diese Abnahme keine neue öffentliche Marke und braucht dafür keine Freigabe.** Nur wenn Tobias statt des Testrepos eine echte Marke will (z. B. `box-v0.2.1` auf GitHub), gilt die Regel aus Design 2: erst sein Ja im Chat.
- **Was das Hilfsskript nicht prüft:** Der Dienst (`update.py`, `idle.py`) prüft vor dem Auslösen Heimnetz, Lader, kein Hörspiel, kein Sync, Platz, Downgrade und fehlgeschlagene Version. Das Hilfsskript umgeht diese erste Hälfte; `update.sh` wiederholt Lader, Platz, Downgrade und „schon fehlgeschlagen“ als root. Die Dienst-Ablehnungen (Heimnetz, Hörspiel, Lader) prüfen wir deshalb **mit dem Knopf in HA**, und zwar vor dem ersten Update (Teil A, Schritte 1 bis 3), solange HA noch „Verfügbar: 0.2.0“ anbietet.
- **Zeiten:** `date +%T` zeigt die Ortszeit, das Protokoll von `update.sh` (`/var/lib/tobibox-update/protokoll`) und `journalctl -o short-precise` zeigen Ortszeit bzw. UTC (`…Z`). Beim Vergleichen die Verschiebung beachten.

## Voraussetzungen

| Was | Soll |
|---|---|
| Box 2 | im Heim-WLAN, am Lader, SSH vom Mac geht (`ssh box2 …`; `box2` ist hier ein Platzhalter, der echte Name steht nur in der SSH-Konfiguration des Macs) |
| Stand | `current` zeigt auf `releases/0.0.0-769-g49983c5`, `tobibox --version` meldet 0.0.0, `update.json` steht auf `ok` |
| HA | Technik › Boxen › Box 2: „Version 0.0.0 (49983c5)“, „Verfügbar: 0.2.0“, Knopf „Aktualisieren“ |
| Testkarte | Box 2 zugeordnet, spielt (Tobie liegt griffbereit) |
| Zweites Terminal | für das mitlaufende Journal (Schritt 0) |
| Platz | mindestens 500 MB frei auf `/opt/tobibox` (der vorläufige Bedarf in `update.sh` ist 300 MB plus 100 MB Reserve; der echte Bedarf ist ein Messwert dieser Abnahme) |
| Hotspot | Handy-Hotspot bereit, Profil auf Box 2 vorhanden (für Schritt 1) |

## Bestanden, wenn

1. Der Knopf bringt Box 2 von 0.0.0 auf 0.2.0; HA zeigt die Texte aus Design 6; `tobibox status` und der Status in HA nennen 0.2.0 samt Commit `ad7d274`.
2. Beim Laden spielt die Box ohne Aussetzer weiter; in der Prüfung (1 bis 2 min) schweigt sie, ein aufgelegter Tobie bekommt einmal `hinweis` und startet danach von selbst.
3. Jeder Störfall endet auf einem laufenden Stand (`tobiboxd` aktiv, `update.json` `ok` oder `failed`, nie `laeuft`, `testing` oder `zurueck` auf Dauer), der Grund steht in HA und im Protokoll, und nach einem Rückfall ohne Netz ist die Box wieder normal bedienbar.
4. Alle Ablehnungen kommen mit dem vorgesehenen Text und ohne dass etwas umgelegt wird.
5. Dauer, RAM-Spitze und `pip`-Zeit sind gemessen und eingetragen (Tabelle „Messwerte“).

Befund = jede Abweichung davon, jeder Zustand, der hängen bleibt, jeder Ton oder Text, der anders ist als beschrieben, jede Zeile `ERROR` im Journal, die der Schritt nicht erwartet.

## Hilfsbefehle (gelten für alle Schritte)

Zweites Terminal, läuft die ganze Abnahme mit:

```
date +%T; ssh box2 'journalctl -f -u tobiboxd -u tobibox-update -u tobibox-update-waechter -o short-precise'
```

Zustand auf einen Blick (nach jedem Schritt):

```
date +%T; ssh box2 'cat /var/lib/tobibox-update/update.json; echo; readlink /opt/tobibox/current; ls /opt/tobibox/releases; systemctl is-active tobiboxd tobibox-update-waechter; tail -n 15 /var/lib/tobibox-update/protokoll'
```

Journal eines Schritts nachlesen (statt `HH:MM:SS` die Uhrzeit aus dem `date +%T` des Schritts):

```
date +%T; ssh box2 'journalctl -u tobiboxd -u tobibox-update -u tobibox-update-waechter --since "HH:MM:SS" --no-pager -o short-precise | grep -vi "mpd"'
```

Unit-Namen (aus `deploy/pi/`): `tobiboxd` (Box-Dienst, mit Frühschritt `update-waechter --start`), `tobibox-update` (`update.sh`, oneshot), `tobibox-update-waechter` (Wächter). Ereignisse der Box im Journal von `tobiboxd`: Baustein `update` (`ausloesen` `gestartet` oder `abgelehnt`, `zustand` `laeuft`/`testing`/`zurueck`/`failed`/`ok`, `ergebnis_gemeldet`, `sperre_an`/`sperre_aus`).

---

## Teil A: Der normale Weg (Update per Knopf auf die öffentliche Marke)

### Schritt 0: Ausgangslage und Vorbereitung

**Tobias/Projektleitung:** Ausgangslage lesen, Messwerte vorher festhalten, Journal im zweiten Terminal starten.

```
date +%T; ssh box2 'tobibox --version; readlink /opt/tobibox/current; ls -l /opt/tobibox/releases; cat /opt/tobibox/current/VERSION; cat /opt/tobibox/SYSTEM_REV; cat /var/lib/tobibox-update/update.json; echo; df -m /opt/tobibox | tail -1; free -m; du -sm /opt/tobibox/releases/*; ls -l /dev/tobibox-leser; tobibox status'
```

**Soll:** `tobibox 0.0.0`; `current` → `releases/0.0.0-769-g49983c5`; `VERSION` mit `"version": "0.0.0"`; `SYSTEM_REV` 5 (gleich wie in der Marke); `update.json` mit `"zustand": "ok"`; mindestens 500 MB frei; `tobibox status` ohne Fehler. `/dev/tobibox-leser` da heißt: Leser steckt (dann prüft die Prüfung `HELLO` hart); fehlt er: in der Spalte „Ergebnis“ vermerken, die Prüfung zählt dann den Leser nach 20 s als „nicht angesteckt“.
**Messwerte vorher** eintragen: freier Platz, freier RAM (`free -m`, Spalte available), Größe des Standes (`du`).
**Befund, wenn:** `update.json` nicht `ok`; Version nicht 0.0.0; `SYSTEM_REV` abweichend (dann lehnt `update.sh` später mit `system_rev` ab).

### Schritt 1: Ablehnung im Hotspot (Knopf, Design 5.2: „Die Box ist nicht im Heimnetz.“)

Box 2 ist noch auf 0.0.0, HA bietet 0.2.0 an: Das ist der einzige Zeitpunkt, an dem der Knopf Ablehnungen zeigen kann. **Nicht in HA nebenher auf „Aktualisieren“ drücken, bevor dieser Schritt dran ist.**

**Vorbereitung** (wie N3): dem Heim-Profil das automatische Verbinden nehmen, Rückweg per Zeitgeber absichern. Profilnamen aus `ssh box2 'nmcli -t -f NAME,TYPE connection show'` (`<Heim>` und `<Hotspot>` sind Platzhalter).

```
date +%T; ssh box2 'sudo nmcli connection modify "<Heim>" connection.autoconnect no; sudo systemd-run --on-active=10min --unit=abnahme-zurueck nmcli connection up "<Heim>"; sudo nmcli connection up "<Hotspot>"'
```

(Die SSH-Verbindung bricht ab, weil die Box das Netz wechselt. Das ist erwartet.) Handy-Hotspot muss an sein.
**Tobias:** In HA Technik › Boxen › Box 2 „Aktualisieren“. Sieht HA die Box im Hotspot nicht, ist der Knopf nicht erreichbar: dann die Box wieder ins Heim-WLAN holen (`sudo nmcli connection up "<Heim>"`) und diesen Schritt als „nicht prüfbar, durch Tests belegt“ eintragen.
**Soll:** HA zeigt die Absage „Die Box ist nicht im Heimnetz.“ (Ereignis `befehl_abgelehnt`, `detail`); `update.json` bleibt `ok`, nichts im Ordner `releases/` ändert sich; die Box hat nichts gebaut.
**Zurück:** nach der Prüfung ins Heim-WLAN, Zeitgeber löschen, Autoconnect wieder an:

```
date +%T; ssh box2 'sudo systemctl stop abnahme-zurueck.timer; sudo nmcli connection up "<Heim>"; sudo nmcli connection modify "<Heim>" connection.autoconnect yes'
journalctl -u tobiboxd --since "HH:MM:SS" -o cat | grep -E "update_befehl|abgelehnt"   # auf der Box, nach der Rückkehr
```

**Befund, wenn:** die Box baut trotzdem; HA zeigt keinen Text; ein Eintrag in `fehlgeschlagen`.

### Schritt 2: Ablehnung „Es läuft gerade ein Hörspiel.“

**Tobias:** Testkarte auflegen, die Box spielt; in HA „Aktualisieren“.
**Soll:** HA zeigt „Es läuft gerade ein Hörspiel.“; die Wiedergabe läuft unbeeinflusst weiter; `update.json` bleibt `ok`. Danach Tobie abheben.
**Befund, wenn:** die Wiedergabe stockt oder das Update trotzdem startet.

### Schritt 3 (optional): Ablehnung „Die Box hängt nicht am Lader.“

**Tobias:** Netzteil abziehen, in HA „Aktualisieren“; danach Netzteil wieder anstecken.
**Soll:** HA zeigt „Die Box hängt nicht am Lader.“; nichts umgelegt.

### Schritt 4: Update per Knopf starten (0.0.0 → 0.2.0) und messen

Vorher die RAM-Aufzeichnung starten (alle 2 s `MemAvailable` und `SwapFree`, geschrieben auf die SD-Karte, nicht in den RAM):

```
date +%T; ssh box2 'sudo bash -s' <<'EOF2'
mkdir -p /var/lib/tobibox-abnahme
cat > /var/lib/tobibox-abnahme/ram.sh <<'EOS'
#!/bin/bash
while :; do echo "$(date +%T) $(awk '/MemAvailable/{print $2}' /proc/meminfo) $(awk '/SwapFree/{print $2}' /proc/meminfo)"; sleep 2; done
EOS
chmod 755 /var/lib/tobibox-abnahme/ram.sh
systemd-run --unit=abnahme-ram --collect sh -c '/var/lib/tobibox-abnahme/ram.sh >> /var/lib/tobibox-abnahme/ram.log'
EOF2
```

**Tobias:** In HA Technik › Boxen › Box 2 **„Aktualisieren“**. Uhrzeit notieren (`date +%T` vorher).
**Soll in HA, der Reihe nach:** „Das Update wurde an die Box geschickt. Den Fortschritt siehst du hier.“ → „Wird geladen … (die Box spielt weiter)“ → nach dem Umlegen „Wird geprüft …“ → „Aktualisiert auf 0.2.0“. Dazu „Version 0.2.0 (ad7d274)“ und „Verfügbar: 0.2.0“; der Knopf ist danach gesperrt oder zeigt „schon die neueste Version“.
**Soll im Journal** (zweites Terminal): `tobiboxd`: `update` `ausloesen` `gestartet` (Version 0.2.0, Commit `ad7d274…`), `update` `zustand` `laeuft`, `sperre_an`. `tobibox-update`: „Start“, „Anfrage: Version 0.2.0, Commit …“, „baue Stand 0.2.0“, „Stand 0.2.0 ist gebaut“, „lege um: 0.0.0-769-g49983c5 -> 0.2.0“, „umgelegt, der Wächter prüft“. `tobibox-update-waechter`: nach der Prüfung „Update auf 0.2.0 bestanden“. `tobiboxd`: `update` `zustand` `testing`, später `ok`; Ereignisse `UpdateGestartet` und `SelbsttestErgebnis` (bestanden). Keine Zeile `ERROR`.
**Messen** (alles aus dem Protokoll, danach in die Tabelle „Messwerte“):

```
date +%T; ssh box2 'cat /var/lib/tobibox-update/protokoll; du -sm /opt/tobibox/releases/*; df -m /opt/tobibox | tail -1; sort -k2 -n /var/lib/tobibox-abnahme/ram.log | head -3  # kleinster freier RAM; free -m'
```

- Gesamtdauer: Knopf bis „Aktualisiert“ (HA-Uhr, Handy-Stoppuhr).
- Klon und Prüfungen: „Start“ bis „baue Stand“; `pip` und Töne: „baue Stand“ bis „ist gebaut“; Prüfung: „umgelegt“ bis „Update auf … bestanden“ (Protokoll in UTC).
- RAM-Spitze: der kleinste Wert in `ram.log` (zweite Spalte, in KB) gegen den Wert aus Schritt 0; dazu ob `SwapFree` sinkt.
- Platz: Größe des neuen Standes (`du`), Unterschied bei `df` vor und nach dem Update (Spitze während des Baus: Klon plus venv plus pip-Ordner `/opt/tobibox/bau`, `df` während des Baus in einer zweiten Sitzung mitschreiben, wenn möglich).
- **Grenze:** Vorwärts-Frist 9 min (Wächter). Läuft das Laden länger als 5 min, ist das ein Befund (B-047 entscheidet daraus, ob die Frist oder der vorläufige Platzbedarf von 300 MB geändert werden muss).

RAM-Aufzeichnung danach beenden: `ssh box2 'sudo systemctl stop abnahme-ram'` (und für den zweiten Messwert in Schritt 11 vorher wieder mit dem `systemd-run`-Befehl starten).
**Befund, wenn:** ein Text in HA anders ist; Zustand nach 12 min nicht `ok`; RAM unter 50 MB frei; Swap voll; ein Rückfall (dann Protokoll und `pruefung.json` sichern: `ssh box2 'sudo cat /var/lib/tobibox/update/pruefung.json'`; die Datei kann der Dienst nach der Prüfung schon gelöscht haben).

### Schritt 5: Hören während des Ladens („Update, während die Box spielt“)

Dieser Schritt läuft **im selben Update wie Schritt 4**, nicht als neuer Lauf. **Tobias:** Sobald HA „Wird geladen … (die Box spielt weiter)“ zeigt und das Journal „baue Stand 0.2.0“ meldet, **Testkarte auflegen**. Die Box darf spielen, weil nur `testing` die Wiedergabe sperrt (Design 5.7). `pip` und `git` laufen mit niedriger CPU- und Platten-Priorität (`Nice=10`, `CPUWeight=20`).
**Soll:** Der Ton läuft ohne Aussetzer und ohne Knacken bis zum Umlegen. In HA zeigt die Box „spielt“. Kein `underrun`/`player_fehler` im Journal (`journalctl -u tobiboxd --since "…" | grep -E "player_fehler|underrun"`).
**Befund, wenn:** hörbarer Aussetzer von mehr als einer Sekunde (vermerken, wann: Klon, `pip`, Umlegen).
*(Ist das Laden schon vorbei, bevor die Karte liegt, ist das ein Ergebnis für die Messwerte, kein Fehler: dann Schritt 5 mit einem späteren Update aus Teil B wiederholen.)*

### Schritt 6: Umlegen, Prüfung, Rückkehr zum Spielen

**Tobias:** Die Testkarte **liegen lassen**, bis das Journal „umgelegt, der Wächter prüft“ zeigt.
**Soll beim Umlegen** (Design 5.7, 11.2): Die Wiedergabe endet, die Box ist etwa 1 bis 2 min still, HA zeigt „Wird geprüft …“. Der liegende Tobie bekommt **einmal** den Ton `hinweis` (Journal `update` `pausiert`, danach `start_nach_testing`; kein zweiter Ton). Nach „Aktualisiert auf 0.2.0“ **startet der Tobie von selbst** an der Stelle, an der er unterbrochen wurde (Lesezeichen, `start_nach_testing`).
**Soll am Pi:** `systemctl is-active tobiboxd` `active`; `tobibox-update-waechter` ist beendet (`inactive`; er endet bei `ok`).
**Befund, wenn:** der Tobie nicht von selbst startet; `hinweis` zweimal oder gar nicht; Ton während `testing`; die Prüfung länger als 6 min dauert; die Box in `testing` hängen bleibt.

### Schritt 7: Danach prüfen

```
date +%T; ssh box2 'tobibox --version; readlink /opt/tobibox/current; ls /opt/tobibox/releases; cat /opt/tobibox/current/VERSION; cat /var/lib/tobibox-update/update.json; echo; systemctl is-active tobiboxd mpd; ls /var/lib/tobibox-update /var/lib/tobibox/update; grep -n "ordner" /opt/tobibox/config/tobibox.toml | head -3; tobibox status'
```

**Soll:** `tobibox 0.2.0`; `current` → `releases/0.2.0`; `releases/` enthält `0.2.0` und `0.0.0-769-g49983c5` (höchstens zwei Stände); `VERSION` mit `version` 0.2.0, `commit` `ad7d274…`, `abstand` 0, `geaendert` false; `update.json` `ok` mit `version` 0.2.0 und `vorher` `0.0.0-769-g49983c5`; **kein** `UNFERTIG` in `releases/0.2.0`; im Ordner `/var/lib/tobibox/update` keine alte `anfrage.json` (höchstens die Marke `gemeldet` des Dienstes); `[toene] ordner` zeigt auf `/opt/tobibox/current/sounds/sprache`; `tobibox status` ohne Fehler, nennt Version und Commit; HA: Karte Box 2 „Version 0.2.0 (ad7d274)“.
Die Zustandsdateien (`config.json`, `resume.json`, `unknown.json`, …) sind unverändert (der Rückfall spielt sie nie zurück): `ls -l --time-style=full-iso /var/lib/tobibox/*.json` zeigt keine Änderung, die nicht vom normalen Betrieb stammt.
**Befund, wenn:** ein Wert abweicht, ein dritter Stand liegt, `UNFERTIG` bleibt, `update.json` nicht `ok`.

### Schritt 8: Neustart-Probe

```
date +%T; ssh box2 'sudo reboot'
```

**Soll:** Die Box ist nach rund 1 bis 2 min wieder da (Zeit notieren), `tobibox --version` 0.2.0, `update.json` `ok`, der Wächter läuft nicht, in HA wieder online. Der Frühschritt `ExecStartPre` tut ohne Zustand `laeuft`/`testing` nichts: Journal zeigt keine Zeile des Wächters.
**Befund, wenn:** der Wächter startet; die Box braucht länger als der Normalstart; Fehler im Journal.

### Schritt 9: Rückwärts lesbar (Handprobe, Design 2 und 10)

Der **alte** Stand (0.0.0) liest die Zustandsdateien, die jetzt der neue Stand geschrieben hat. Der Dienst läuft dabei weiter; `tobibox status` liest nur.

```
date +%T; ssh box2 'sudo -u tobibox /opt/tobibox/releases/0.0.0-769-g49983c5/venv/bin/tobibox status; ls -l /var/lib/tobibox/*.json; journalctl -u tobiboxd -b -o cat | grep -E "datei_defekt|datei_aus_bak|schema_zu_neu" | tail'
```

**Soll:** `tobibox status` des alten Standes meldet keinen Fehler und keine unlesbare Datei; im Journal kein `datei_defekt`, `datei_aus_bak` oder `schema_zu_neu` (Rev. 3: der alte Stand liest, was der neue schreibt). Zeigt `tobibox status` Version 0.0.0 und nennt `update.json` mit `0.2.0` ohne Fehler, ist das richtig.
**Befund, wenn:** der alte Stand eine Datei als zu neu ablehnt (`schema_zu_neu`): das ist die Regel „Formate rückwärts lesbar“ verletzt.

---

## Teil B: Störfälle

**12.12.: Alle Testmarken liegen eine Version höher als unten geschrieben** (0.2.1 ist inzwischen eine echte Marke mit dem Fix U4-B5): Grundlage ist `box-v0.2.1` (0bb91d1) statt `box-v0.2.0`; gut 0.2.2, `SYSTEM_REV`+1 0.2.3, gut 0.2.4, Importfehler 0.2.5, Ton fehlt 0.2.6, gut 0.2.7 bis 0.2.11. Schritt 11 wird 0.2.1 → 0.2.2.

Alles ab hier läuft über das **lokale Testrepo** (siehe „Besonderheiten“). Nichts davon geht nach GitHub. Die Testmarken laufen mit der Version hoch (die Box nimmt nur höhere Versionen); die Reihenfolge unten ist so gewählt, dass jede Marke höher ist als der Stand, der dann läuft.

| Testmarke | Inhalt | gebraucht in |
|---|---|---|
| `box-v0.2.1` | Commit wie 0.2.0 (gut) | Schritt 11, 12 |
| `box-v0.2.2` | wie 0.2.0, aber `SYSTEM_REV` + 1 | Schritt 13 |
| `box-v0.2.3` | wie 0.2.0 | Schritte 14 und 15 (beide abgelehnt) |
| `box-v0.2.4` | `raise` am Ende von `box/src/tobibox/app.py` (Importfehler beim Start) | Schritt 16 und 17 |
| `box-v0.2.5` | `box/sounds/sprache/hinweis.wav` fehlt (Prüfung fällt durch) | Schritt 18 |
| `box-v0.2.6` | wie 0.2.0 | Schritt 19, 20 |
| `box-v0.2.7` | wie 0.2.0 | Schritt 21 (Versuch) |
| `box-v0.2.8` | wie 0.2.0 | Schritt 22 |
| `box-v0.2.9` | wie 0.2.0 | Schritt 23 |
| `box-v0.2.10` | wie 0.2.0 | Schritt 24 |

Marken auf demselben Commit wie 0.2.0 genügen für die guten Fälle: Die Box vergleicht den Commit der Marke mit dem der Anfrage und baut `VERSION` aus dem Namen der Marke; es braucht keinen neuen Code. Das erste Update (0.2.0 → 0.2.1) baut trotzdem einen vollständigen Stand (neuer Ordner, `venv`, `pip`).

### Schritt 10: Testrepo, Drop-in und Hilfsskript einrichten (Systemarbeit am Pi, von Hand)

**Projektleitung/Tobias:** auf Box 2, als root. Nichts davon ändert den Stand oder eine Datei außer `/var/lib/tobibox-abnahme/` und dem Drop-in.

```
date +%T; ssh box2 'sudo bash -s' <<'EOF'
set -eu
D=/var/lib/tobibox-abnahme
mkdir -p "$D"
cd "$D"
rm -rf repo
git clone -q https://github.com/Adrafu/Tobi_box.git repo
cd repo
G="git -c user.name=Abnahme -c user.email=abnahme@example.invalid"
for v in 0.2.1 0.2.3 0.2.6 0.2.7 0.2.8 0.2.9 0.2.10; do git tag "box-v$v" box-v0.2.0; done
# 0.2.2: andere SYSTEM_REV
git checkout -q -b t022 box-v0.2.0
echo $(( $(cat deploy/pi/SYSTEM_REV) + 1 )) > deploy/pi/SYSTEM_REV
git add deploy/pi/SYSTEM_REV; $G commit -q -m "Abnahme: SYSTEM_REV +1"; git tag box-v0.2.2
# 0.2.4: Importfehler beim Start
git checkout -q -b t024 box-v0.2.0
printf '\nraise RuntimeError("abnahme: kaputte Marke")\n' >> box/src/tobibox/app.py
git add box/src/tobibox/app.py; $G commit -q -m "Abnahme: Importfehler"; git tag box-v0.2.4
# 0.2.5: Ton fehlt
git checkout -q -b t025 box-v0.2.0
git rm -q box/sounds/sprache/hinweis.wav; $G commit -q -m "Abnahme: Ton fehlt"; git tag box-v0.2.5
git checkout -q box-v0.2.0
git tag -l 'box-v*'
mkdir -p /etc/systemd/system/tobibox-update.service.d
printf '[Service]\nEnvironment=TOBIBOX_REPO_URL=file://%s/repo\n' "$D" > /etc/systemd/system/tobibox-update.service.d/abnahme.conf
systemctl daemon-reload
cat > "$D/anfrage.sh" <<'EOS'
#!/bin/bash
# Abnahme U4: Anfrage von Hand schreiben (wie der Dienst) und update.sh starten. Aufruf: anfrage.sh VERSION [COMMIT]
set -eu
V="$1"
C="${2:-$(git -C /var/lib/tobibox-abnahme/repo rev-parse "box-v$V^{commit}")}"
BOOT="$(cat /proc/sys/kernel/random/boot_id)"
UP="$(cut -d' ' -f1 /proc/uptime)"
sudo -u tobibox /opt/tobibox/current/venv/bin/python -I -c '
import sys
from tobibox.update import schreibe_anfrage
schreibe_anfrage("/var/lib/tobibox/update", version=sys.argv[1], commit=sys.argv[2], befehl_id="abnahme-" + sys.argv[1], boot_id=sys.argv[3], uptime_s=float(sys.argv[4]))
' "$V" "$C" "$BOOT" "$UP"
systemctl start --no-block tobibox-update.service
echo "Anfrage $V ($C) geschickt"
EOS
chmod 755 "$D/anfrage.sh"
systemctl cat tobibox-update.service | grep -A1 "^\[Service\]" | head -4
EOF
```

**Soll:** `git tag -l` listet `box-v0.2.0` bis `box-v0.2.10` (11 Marken); `systemctl cat` zeigt das Drop-in mit `TOBIBOX_REPO_URL=file:///var/lib/tobibox-abnahme/repo`. Das Repo gehört root (sonst lehnt git als root wegen „dubious ownership“ ab).
**Befund, wenn:** `git clone` oder einer der Befehle scheitert (Netz); das Drop-in fehlt in `systemctl cat`.
*(Die Anfrage von Hand geht nur, weil `/var/lib/tobibox/update/` 0730 ist und der Dienstbenutzer `tobibox` dort Dateien anlegen darf; der Aufruf als `sudo -u tobibox` ist genau das, was der Dienst tut.)*

### Schritt 11: Gutes Update 0.2.0 → 0.2.1 mit Testmarke (zweiter Lauf, Aufräumen)

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.1'
```

**Soll:** wie Schritt 4 (Journal, HA „Wird geladen …“ → „Wird geprüft …“ → „Aktualisiert auf 0.2.1“), Commit in HA `ad7d274` (gleicher Commit, andere Version); danach `releases/` mit `0.2.1` und `0.2.0` — der Ordner `0.0.0-769-g49983c5` ist **weg** (Aufräumen zu Beginn, V-12; `vorher` ist jetzt `0.2.0`). Dauer und RAM wie in Schritt 4 messen (zweiter Messwert; der Klon geht jetzt über `file://`, nicht über das Netz, die `pip`-Zeit ist trotzdem echt).
**Befund, wenn:** drei Stände bleiben liegen; `vorher` falsch.

### Schritt 12: Ablehnung Downgrade und gleiche Version

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.1; sleep 10; cat /var/lib/tobibox-update/update.json; tail -n 5 /var/lib/tobibox-update/protokoll'
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.0; sleep 10; cat /var/lib/tobibox-update/update.json; tail -n 5 /var/lib/tobibox-update/protokoll'
```

**Soll (beide Male):** Protokoll „abgelehnt: Diese Version ist nicht neuer als die laufende.“; `update.json` `failed`, `rueckfall` false, `grund` „Diese Version ist nicht neuer als die laufende.“, `fehlgeschlagen` ohne Eintrag; `current` unverändert (`0.2.1`); HA: „Update nicht möglich: Diese Version ist nicht neuer als die laufende.“
*(Der Dienst lehnt dasselbe schon vor dem Auslösen mit demselben Text ab; hier prüft die zweite Sperre von `update.sh`.)*
**Befund, wenn:** irgendetwas gebaut oder umgelegt wird; die Version in `fehlgeschlagen` landet.

### Schritt 13: Ablehnung andere `SYSTEM_REV`

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.2'
```

**Soll:** Protokoll „FEHLER (system_rev): Dieser Stand braucht einmal Handarbeit am Pi.“; `update.json` `failed`, `grund_code` `system_rev`, `rueckfall` false, `fehlgeschlagen` ohne `0.2.2`; der halbe Ordner `releases/0.2.2` ist gelöscht; HA „Update nicht möglich: Dieser Stand braucht einmal Handarbeit am Pi.“; `current` unverändert. Dauer bis zur Absage (Klon): messen, höchstens eine Minute.
**Befund, wenn:** `UNFERTIG` oder `bau/` bleibt liegen (`ls /opt/tobibox/releases /opt/tobibox/bau`); die Box baut trotzdem.

### Schritt 14: Ablehnung „zu wenig Platz“

Ein zweites Drop-in täuscht wenig Platz vor (Testschalter `TOBIBOX_FREI_KB` aus `update.sh`; er wirkt nur in `update.sh`, nicht im Dienst):

```
date +%T; ssh box2 'sudo bash -c "printf \"[Service]\nEnvironment=TOBIBOX_FREI_KB=1000\n\" > /etc/systemd/system/tobibox-update.service.d/platz.conf; systemctl daemon-reload"; sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.3; sleep 10; cat /var/lib/tobibox-update/update.json; tail -n 4 /var/lib/tobibox-update/protokoll'
```

**Soll:** Protokoll „abgelehnt: Zu wenig Platz.“; `update.json` `failed`, `grund_code` `kein_platz`, `fehlgeschlagen` leer; HA „Update nicht möglich: Zu wenig Platz.“; `releases/` unverändert.
**Danach das Drop-in wieder entfernen:**

```
date +%T; ssh box2 'sudo rm /etc/systemd/system/tobibox-update.service.d/platz.conf; sudo systemctl daemon-reload; systemctl cat tobibox-update.service | grep Environment'
```

**Soll:** nur noch `TOBIBOX_REPO_URL` (und `PYTHONUNBUFFERED`, `HOME`).
*(Die echte Prüfung im Dienst gegen den gemessenen Bedarf: Platz vorgeben ist auf Box 2 sonst nur mit gefüllter Karte möglich; das deckt `test_update_dienst.py` ab. Wer will, füllt mit `fallocate -l` auf `/opt/tobibox` Platz weg und prüft den Dienst-Text „Die Box hat zu wenig freien Platz für das Update.“ mit dem Knopf, sobald HA wieder eine neue Version anbietet; auf Box 2 nach 0.2.0 ist das nur mit einer neuen öffentlichen Marke möglich: nicht Teil dieser Abnahme.)*

### Schritt 15: Ablehnung falscher Commit

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.3 0123456789abcdef0123456789abcdef01234567; sleep 60; cat /var/lib/tobibox-update/update.json; tail -n 5 /var/lib/tobibox-update/protokoll'
```

**Soll:** Protokoll „FEHLER (commit_abweichend): Die Marke zeigt auf einen anderen Commit als erwartet.“; `update.json` `failed`, `grund_code` `commit_abweichend`, `fehlgeschlagen` leer (nichts umgelegt, die Version bleibt frei, B-208); `releases/0.2.3` gelöscht; `current` unverändert (`0.2.1`).
**Befund, wenn:** die Box baut und umlegt.

### Schritt 16: Kaputte Marke (Importfehler beim Start) → Rückfall

**Tobias:** Testkarte **nicht** auflegen (die Box soll im Leerlauf sein). Zeit notieren.

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.4'
```

**Soll:** Laden und Umlegen wie Schritt 11. Dann startet der neue Stand nicht: `tobiboxd` bricht beim Import ab (`RuntimeError: abnahme: kaputte Marke`), `Restart=on-failure` startet nach 3 s neu; der **Frühschritt** zählt Starts ohne `READY` (`update.json` `starts_ohne_ready`); **beim dritten** legt er `current` auf `0.2.1` zurück (`zurueck`, `grund_code` `start_ohne_ready`), derselbe Start läuft mit dem alten Stand. Danach schreibt der Wächter `failed` mit `rueckfall` true und `fehlgeschlagen` `["0.2.4"]`. Zeit vom Umlegen bis zur laufenden Box: einige Sekunden bis höchstens etwa 1 bis 2 min (Start-Frist 60 s, Prüf-Frist 6 min sind die Obergrenze). Die Box ist mit **0.2.1** wieder oben, `tobibox --version` 0.2.1; HA: „Zurück auf 0.2.1: Der neue Stand startete nicht.“; Journal von `tobiboxd`: `update` `zustand` `zurueck`, dann `failed`, `ergebnis_gemeldet`; Ereignis `fehler` mit `baustein` `update`, `code` `rueckfall`. `releases/0.2.4` bleibt bis zum nächsten Update liegen (wird dann gelöscht). Die Testkarte danach auflegen: sie spielt.
**Befund, wenn:** die Box nach 6 min nicht wieder spielt; `current` bleibt auf `0.2.4`; `update.json` hängt in `testing` oder `zurueck`; `StartLimit` (5 Starts in 120 s) schaltet `tobiboxd` auf `failed` und die Box bleibt stumm (dann `systemctl reset-failed tobiboxd` und Befund).

### Schritt 17: Gleiche fehlgeschlagene Version noch einmal

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.4; sleep 10; cat /var/lib/tobibox-update/update.json; tail -n 3 /var/lib/tobibox-update/protokoll'
```

**Soll:** Protokoll „abgelehnt: Diese Version ist schon einmal fehlgeschlagen.“; `update.json` `failed`, `rueckfall` **false**, aber `fehlgeschlagen` enthält weiter `0.2.4` (der Eintrag bleibt); nichts gebaut. HA zeigt die Absage. In HA bietet der Knopf `0.2.4` ohnehin nicht an (gemerkte Version): nicht prüfbar, da HA keine Marke `0.2.4` kennt.
**Befund, wenn:** die Version erneut gebaut wird.

### Schritt 18: Prüfung fällt durch, Netz weg nach dem Umlegen → Rückfall ohne Netz

Die Marke `0.2.5` hat keinen Ton `hinweis.wav`; der harte Prüfpunkt `toene` fällt durch (Design 5.6). Das Netz verschwindet absichtlich **nach dem Umlegen**: Der Rückfall braucht kein Netz, kein `pip`, kein `install.sh` (Design 5.4).
**Vorbereitung** (Zeitgeber, wie Schritt 1; Hotspot-Profil nicht nötig, es genügt `nmcli device disconnect`):

```
date +%T; ssh box2 'sudo bash -s' <<'EOF'
cat > /var/lib/tobibox-abnahme/netz-weg.sh <<'EOS'
#!/bin/bash
# wartet auf "testing", trennt das WLAN, holt es nach 8 min zurück
for i in $(seq 1 900); do grep -q '"zustand": "testing"' /var/lib/tobibox-update/update.json 2>/dev/null && break; sleep 1; done
date +%T >> /var/lib/tobibox-abnahme/netz.log; echo "testing gesehen, trenne WLAN" >> /var/lib/tobibox-abnahme/netz.log
nmcli device disconnect wlan0 >> /var/lib/tobibox-abnahme/netz.log 2>&1
sleep 480
nmcli device connect wlan0 >> /var/lib/tobibox-abnahme/netz.log 2>&1
date +%T >> /var/lib/tobibox-abnahme/netz.log; echo "WLAN wieder verbunden" >> /var/lib/tobibox-abnahme/netz.log
EOS
chmod 755 /var/lib/tobibox-abnahme/netz-weg.sh
systemd-run --unit=abnahme-netz --collect /var/lib/tobibox-abnahme/netz-weg.sh
systemd-run --on-active=25min --unit=abnahme-netz-sicher nmcli device connect wlan0
EOF
```

Dann die Anfrage (SSH läuft bis dahin; sie bricht beim Trennen ab, das ist erwartet):

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.5'
```

**Soll:** Laden und Umlegen; Prüfung durchgefallen (`pruefung.json` `bestanden` false, `grund` `toene`); der Wächter legt `current` auf `0.2.1` zurück (`zurueck` → `failed`, `grund_code` `pruefung_durchgefallen`, `rueckfall` true), **ohne Netz**; Box mit `0.2.1` oben, die Testkarte spielt (Tobias legt sie nach dem Rückfall auf, das WLAN ist da noch weg). Nach 8 min verbindet das Skript das WLAN wieder; HA meldet danach „Zurück auf 0.2.1: Die Prüfung ist durchgefallen: toene.“ und `fehlgeschlagen` enthält `0.2.5`. **Nach der Rückkehr** das Journal mit `--since` lesen (die SSH-Sitzung war weg) und `cat /var/lib/tobibox-abnahme/netz.log`.
**Befund, wenn:** die Box ohne Netz nicht zurückgeht; der Rückfall länger als die Prüf-Frist (6 min ab Umlegen) dauert; `update.json` hängt; das WLAN kommt nicht zurück (dann `sudo nmcli device connect wlan0`, Zeitgeber `abnahme-netz-sicher` springt nach 25 min ein).
*(Der Fall „Netz weg im Rückfall mit gutem Stand“ ist damit nicht gesondert nötig: Die Prüfung `mqtt`/`netz` ist weich.)*

### Schritt 19: `kill -9` auf `update.sh` in Schritt 4 (Bauen)

Marke `0.2.6`. Das Laden läuft mehrere Minuten; wir töten `update.sh` mitten im `pip`.

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.6'
```

Sobald das Journal „baue Stand 0.2.6“ zeigt und `pip` läuft (`ssh box2 'pgrep -af pip'`):

```
date +%T; ssh box2 'sudo pkill -9 -f "/opt/tobibox/bin/update.sh"; sleep 40; cat /var/lib/tobibox-update/update.json; ls /opt/tobibox/releases /opt/tobibox/bau 2>&1; systemctl is-active tobiboxd; pgrep -a "pip|git" || echo "kein pip/git"'
```

**Soll:** Der Wächter erkennt binnen etwa 20 s, dass `tobibox-update.service` tot ist (`schritt_laeuft`: „Das Update brach ab.“): `update.json` `failed`, `grund_code` `bau_fehlgeschlagen`, `rueckfall` false, `fehlgeschlagen` **ohne** `0.2.6`; der halbe Ordner `releases/0.2.6` und `bau/` sind gelöscht; `pip` und `git` laufen nicht mehr (Kontrollgruppe der Einheit beendet); `current` unverändert; `tobiboxd` lief die ganze Zeit; HA „Update nicht möglich: Das Update brach ab.“.
**Befund, wenn:** der Zustand auf `laeuft` hängen bleibt (Frist 9 min wäre die Obergrenze: dann `frist_vorwaerts`); der halbe Ordner bleibt; `pip` läuft verwaist weiter.

### Schritt 20: Wiederholung derselben Version nach dem Abbruch (nicht gesperrt) und Erfolg

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.6'
```

**Soll:** Das Update läuft jetzt durch (der Abbruch vor dem Umlegen sperrt die Version nicht, B-208) und endet mit `ok`, `tobibox --version` 0.2.6, `releases/` mit `0.2.6` und `0.2.1`.
**Befund, wenn:** „schon einmal fehlgeschlagen“ erscheint.

### Schritt 21 (Versuch): `kill -9` in Schritt 3 und Schritt 5

Beide Fenster sind sehr kurz (Aufräumen: Sekundenbruchteile; Umlegen: etwa eine Sekunde). Ein Treffer ist nicht garantiert; die Fälle sind in den Tests belegt (`deploy/pi`-Tests). Versuch mit einem Beobachter, der `update.sh` in dem Moment tötet, in dem `update.json` den Zustand wechselt:

```
date +%T; ssh box2 'sudo bash -s' <<'EOF'
# Schritt 5: töten, sobald "testing" in update.json steht (zwischen Zustand und Verweis/Start)
systemd-run --unit=abnahme-kill5 --collect bash -c 'for i in $(seq 1 3000); do grep -q "\"testing\"" /var/lib/tobibox-update/update.json && { pkill -9 -f /opt/tobibox/bin/update.sh; echo getroffen $(date +%T) >> /var/lib/tobibox-abnahme/kill.log; exit; }; sleep 0.05; done'
EOF
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.7'
```

**Soll, wenn getroffen** (`kill.log` hat eine Zeile): entweder war der Verweis schon gesetzt und `tobiboxd` startet nicht von `update.sh` aus: der Wächter legt nach der Start-Frist (60 s) zurück (`start_ohne_ready` „Der neue Stand wurde nicht gestartet.“) oder `current` stand noch auf dem alten Stand: `bau_fehlgeschlagen` „Das Umlegen brach ab.“. Beides endet mit `current` auf `0.2.6`, `tobiboxd` aktiv (spätestens nach 1 min), `update.json` `failed` mit `rueckfall` true. Hat das Skript das Fenster verpasst und `update.sh` lief fertig, steht `ok` mit 0.2.7: dann **nicht wiederholen**, als „Fenster nicht getroffen“ eintragen. Schritt 3 (Aufräumen) wird nicht gesondert versucht (zu kurz, im Test belegt).
**Befund, wenn:** `tobiboxd` nach dem Treffer nicht wieder läuft oder `update.json` nicht binnen 2 min `ok`/`failed` zeigt.

### Schritt 22: Strom weg in `laeuft`

Harter Reset ohne Sync (wie Strom weg; das Dateisystem wird nicht ausgehängt). Gelegentlich kann die SD-Karte danach eine Prüfung brauchen; das Risiko ist klein, die Box überlebt es im Normalfall (ext4, Journal).

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.8'
```

Sobald „baue Stand 0.2.8“ im Journal steht:

```
date +%T; ssh box2 'sudo sh -c "echo 1 > /proc/sys/kernel/sysrq; echo b > /proc/sysrq-trigger"'
```

(Wer will, nimmt stattdessen den echten Weg: Akku-Schalter am PiSugar; den Netzstecker allein zu ziehen reicht nicht, die Box läuft dann am Akku weiter.) Zeit notieren, auf die Box warten (1 bis 2 min).
**Soll:** Die Box startet mit dem alten Stand `0.2.6` (`current` wurde nie umgelegt); der Frühschritt sieht `laeuft` und startet den Wächter; der Wächter erkennt die andere `boot_id` und schreibt `failed` (`bau_fehlgeschlagen`, „Die Box wurde während des Updates neu gestartet.“, `rueckfall` false), löscht den halben Ordner `releases/0.2.8` und `bau/`; HA zeigt „Update nicht möglich: Die Box wurde während des Updates neu gestartet.“; `fehlgeschlagen` ohne `0.2.8`; die Testkarte spielt.
**Befund, wenn:** der Zustand `laeuft` bleibt (Notbremse im Dienst nach 20 min wäre das letzte Netz, `wachter_ausgefallen`); der halbe Ordner bleibt; die Box ohne Eingriff nicht startet.

### Schritt 23: Strom weg in `testing`

Marke `0.2.9`. Der Reset kommt, **nachdem** das Umlegen im Journal steht (`lege um` / `update zustand testing`):

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.9'
# sobald das Journal "umgelegt, der Wächter prüft" zeigt:
date +%T; ssh box2 'sudo sh -c "echo b > /proc/sysrq-trigger"'
```

**Soll:** Nach dem Start läuft `current` auf `0.2.9` (der Verweis war schon umgelegt); der Frühschritt sieht `testing`, startet den Wächter und zählt den Start; `tobiboxd` startet den neuen Stand; die Prüfung läuft neu (Frist beginnt neu, data-model 7.1). **Entweder** `ok` (0.2.9 gut: `tobibox --version` 0.2.9) **oder** `zurueck` und `failed` mit `fehlgeschlagen` `0.2.9`, wenn die Prüfung dabei durchfiele; in beiden Fällen binnen etwa 8 min wieder ein stabiler Zustand, nie `testing` für immer. Erwartet (gute Marke): `ok`.
**Befund, wenn:** die Box dauerhaft in `testing` hängt; der Tobie spielt danach nicht; der Zähler `starts_ohne_ready` löst fälschlich einen Rückfall bei einem gesunden Stand aus (nach dem Reset darf es nur ein Start ohne `READY` gewesen sein).

### Schritt 24: Hauptknopf lang in `testing`

Marke `0.2.10`. Tobias drückt den Hauptknopf lang, sobald HA „Wird geprüft …“ zeigt (Fenster etwa 1 bis 2 min).

```
date +%T; ssh box2 'sudo /var/lib/tobibox-abnahme/anfrage.sh 0.2.10'
```

**Soll:** Die Box fährt sauber herunter (Hauptknopf lang schaltet auch in `testing` ab, Design 5.7). Beim nächsten Einschalten (Hauptknopf kurz oder Strom) greift wie in Schritt 23 der Frühschritt: der Wächter prüft weiter und endet in `ok` (oder `failed` mit Rückfall). Keine Meldung „Update gesperrt“ in HA, keine hängende Sperre (`sperre_aus` im Journal).
**Befund, wenn:** die Box sich nicht ausschalten lässt; nach dem Einschalten bleibt `testing` stehen.

---

## Teil C: Messwerte (F-U1 / B-047)

Aus Schritt 4 (öffentliche Marke, echtes Netz) und Schritt 11 (Testmarke, `file://`) eintragen.

| Messwert | Schritt 4 (0.0.0 → 0.2.0) | Schritt 11 (0.2.0 → 0.2.1) | Grenze, Bemerkung |
|---|---|---|---|
| Gesamtdauer Knopf bis „Aktualisiert“ | – (durchgefallen; bis Rückfall gemeldet 5 min 19 s); zweiter Lauf 0.0.0 → 0.2.1: **2 min 5 s** bis `ok` | | Vorwärts-Frist 9 min (Wächter) |
| Klon und Prüfungen (Start bis „baue Stand“) | 9 s; 0.2.1: 10 s | | |
| `pip` und Töne („baue Stand“ bis „gebaut“) | 46 s (CPU des Dienstes 49 s); 0.2.1: 45 s | | install.sh (Neuinstallation) 11.12.: 296 s |
| Prüfung (umgelegt bis „bestanden“) | 4 min bis „durchgefallen“ (Frist 240 s), Rückfall 6 s später; 0.2.1: 6 s bis „bestanden“, Wächter-Nachprüfung bis `ok` 68 s | | Soll 1 bis 2 min, Frist 6 min |
| Größe eines Standes (`du -sm`) | 32 MB | | 11.12. Neuinstallation: 32 MB |
| Platzbedarf in der Spitze (Klon, venv, `bau/`, `df` vor/mitten/nach) | 73 MB (frei 93237 → 93164 MB in der Spitze) | | vorläufiger Bedarf in `update.sh`/`update.py`: 300 MB plus 100 MB Reserve |
| freier RAM vor / kleinster Wert beim Update (`ram.log`) | 261 MB / 196 MB (08:35:14, beim Bauen); 0.2.1: kleinster 220 MB | | Neuinstallation: 306 MB frei danach |
| Swap in der Spitze | nicht genutzt | | |
| `pip`-Zeit allein (`pip.log`, falls sichtbar: `journalctl -u tobibox-update`) | | | |
| Hörtest beim Laden (Schritt 5) | kein Aussetzer | | Aussetzer ja/nein, wann |

Folge: Ergibt die Messung einen anderen Platzbedarf als 300 MB, ändert die Projektleitung `STAND_BEDARF_MB` in `update.sh` und `update.py` (Systemteil: erhöht `SYSTEM_REV`) und nimmt es ins Backlog (B-047); nicht in dieser Abnahme.

## Ergebnisse je Schritt

| Nr. | Schritt | Soll | Ergebnis |
|---|---|---|---|
| 0 | Ausgangslage | 0.0.0, `ok`, genug Platz, Leser steckt oder nicht | bestanden 08:13: 0.0.0, `ok`, `SYSTEM_REV` 5, 93 GB frei, RAM 260 MB frei, Stand 32 MB; Leser zuerst nicht, ab Schritt 2 gesteckt (Firmware 1.0.0) |
| 1 | Ablehnung Hotspot | „Die Box ist nicht im Heimnetz.“ | bestanden 08:18 (Text in HA und Journal, nichts gebaut). Auf Box 2 heißt das Heim-Profil `heim`, `preconfigured` ist der Hotspot (anders als Box 1); erster Versuch schaltete deshalb falsch, rückgängig gemacht |
| 2 | Ablehnung Hörspiel | „Es läuft gerade ein Hörspiel.“ | bestanden 08:32, Wiedergabe lief weiter |
| 3 | Ablehnung Lader (optional) | „Die Box hängt nicht am Lader.“ | bestanden 08:33 |
| 4 | Knopf 0.0.0 → 0.2.0 | Texte in HA, Journal, `ok`, gemessen | **durchgefallen** (U4-B5): Knopf 08:34:30, gebaut 08:35:26, umgelegt 08:35:28, Prüfung 4 min ohne Erfolg (`hart_mpd` false, alles andere true), 08:39:41 Rückfall auf 0.0.0, `failed`, HA „Zurück auf 0.0.0: Die Prüfung ist durchgefallen: mpd.“ und Sperre für 0.2.0. Der Rückfall selbst lief wie im Design. **Zweiter Lauf 0.0.0 → 0.2.1** (Marke `box-v0.2.1` auf 0bb91d1 mit Fix U4-B5): **bestanden**, Knopf 09:19:34, gebaut 09:20:29, umgelegt 09:20:31, Prüfung bestanden 09:20:37 (2,4 s), Wächter 09:21:36, `ok` 09:21:39; HA „Aktualisiert auf 0.2.1“, „Die Box hat schon die neueste Version.“ |
| 5 | Hören beim Laden | kein Aussetzer | bestanden: Karte lag ab 08:34:46, kein Aussetzer bis zum Umlegen |
| 6 | Umlegen, Prüfung, Tobie startet von selbst | `hinweis` einmal, Start nach `ok` | teilweise: still in `testing` ja; statt `hinweis` kam die Ansage „bereit“ (Frühton beim Neustart), der liegende Tobie wurde „nach Neustart pausiert“ (U4-B4). Nach dem Rückfall blieb die Box still (U4-B6). Start nach `ok`: **entfällt** (Tobias 12.12.: während eines Updates liegt nie eine Karte); zweiter Lauf ohne Karte |
| 7 | Danach prüfen | Version, Stände, `VERSION`, `update.json` | bestanden 09:22: 0.2.1 (0bb91d1, `abstand` 0), `current` richtig, `ok`, `vorher` 0.0.0, `fehlgeschlagen` [0.2.0], nur zwei Stände (0.2.0 weggeräumt), kein `UNFERTIG`, Wächter beendet; `pruefung.json` bleibt liegen (erlaubt) |
| 8 | Neustart | läuft, Wächter nicht aktiv | bestanden: reboot 09:23:25, System 09:23:40, `tobiboxd` aktiv 09:24:04; Wächter lief nicht; einmal `ha verbinden fehler` (Timeout) direkt nach dem Start, danach verbunden |
| 9 | Alter Stand liest neue Dateien | kein `schema_zu_neu` | bestanden 09:25: `tobibox status` aus 0.0.0 ohne Fehler, kein `datei_defekt`/`datei_aus_bak`/`schema_zu_neu` |
| 10 | Testrepo einrichten | 11 Marken, Drop-in | bestanden 09:29 (12 Marken 0.2.0 bis 0.2.11 auf Basis 0.2.1, Drop-in da; von der Projektleitung ausgeführt) |
| 11 | Gutes Update 0.2.1 | wie Schritt 4, nur zwei Stände | bestanden (als 0.2.1 → 0.2.2): Anfrage 09:29:51, Klon 6 s, Bau 48 s, umgelegt 09:30:50, `ok` nach rund 2 min; 0.0.0 weggeräumt, Stände 0.2.1 und 0.2.2, `vorher` 0.2.1; RAM kleinster 229 MB |
| 12 | Downgrade, gleiche Version | „nicht neuer“, nichts gebaut | bestanden 09:32 (0.2.2 und 0.2.1 je nach 1 s abgelehnt, `grund_code` null); setzt `vorher` auf null (U4-B7) |
| 13 | Andere `SYSTEM_REV` | `system_rev`, „Handarbeit am Pi“ | bestanden (0.2.3): Absage nach 8 s, halber Ordner weg, kein `bau/`; das Aufräumen löschte dabei 0.2.1 (U4-B7) |
| 14 | Zu wenig Platz | `kein_platz`, nichts gebaut | bestanden (0.2.4, `TOBIBOX_FREI_KB=1000`): Absage nach 1 s; Drop-in entfernt |
| 15 | Falscher Commit | `commit_abweichend`, nichts umgelegt | bestanden (0.2.4): Absage nach 6 s, nichts umgelegt, 0.2.4 nicht gesperrt, kein Ordner liegen geblieben |
| 16 | Importfehler → Rückfall | zurück auf 0.2.1, `fehlgeschlagen` `0.2.4` | bestanden (als 0.2.5, zurück auf 0.2.2): umgelegt 09:34:58, zwei Fehlstarts, Rückfall 09:35:11 (13 s), `start_ohne_ready`, `fehlgeschlagen` [0.2.0, 0.2.5], gemeldet |
| 17 | Gleiche fehlgeschlagene Version | „schon einmal fehlgeschlagen“ | bestanden 09:35 (Absage nach 1 s, Eintrag bleibt) |
| 18 | Prüfung fällt durch, Netz weg | Rückfall ohne Netz | bestanden (0.2.6, Ton fehlt): umgelegt 09:36:55, WLAN sofort getrennt, Prüfung durchgefallen `toene` 09:37:02, Rückfall 09:37:06, Dienst auf 0.2.2 09:37:09 noch offline; der WLAN-Wächter holte das Netz schon 09:37:29 zurück (nicht erst nach 8 min), dann Meldung an HA |
| 19 | `kill -9` beim Bauen | `failed`, aufgeräumt, Version frei | bestanden (0.2.7): Kill 09:45:59 während `pip`, Wächter nach 10 s „Das Update brach ab.“, halber Ordner und `bau/` weg, kein verwaister `pip`, 0.2.7 nicht gesperrt |
| 20 | Wiederholung nach Abbruch | läuft durch bis `ok` | bestanden: 0.2.7 bis `ok` in rund 2 min |
| 21 | `kill -9` Umlegen (Versuch) | `current` alt, Box läuft | nicht getroffen (0.2.8 lief bis `ok`; `pkill -x update.sh` fand den Prozess nicht, er läuft als `bash`); durch Tests belegt, nicht wiederholt. Hinweis für das Skript: `pkill -f` trifft auch die eigene Befehlszeile |
| 22 | Strom weg in `laeuft` | `failed` „neu gestartet“, aufgeräumt | bestanden (0.2.9, `sysrq b` 10:02:32 beim Bauen): alter Stand 0.2.8 läuft, „Die Box wurde während des Updates neu gestartet.“, aufgeräumt, nicht gesperrt, gemeldet |
| 23 | Strom weg in `testing` | `ok` oder Rückfall, nie hängend | bestanden (0.2.10, `sysrq b` 10:06:48 nach dem Umlegen): Start mit 0.2.10, Prüfung neu bestanden, `ok` 10:08:28, kein falscher Rückfall |
| 24 | Hauptknopf lang in `testing` | Abschalten, danach stabiler Zustand | bestanden (0.2.11): Hauptknopf lang in `testing`, sauber heruntergefahren, nach dem Einschalten Prüfung neu, `ok` 10:12:41 |

## Befunde

| Nr. | Befund | Entscheidung |
|---|---|---|
| U4-B1 (niedrig) | Meldung „Die Box box2 hat update abgelehnt. …“ nennt internen Namen und rohes Befehlswort; besser „Box 2 hat das Update abgelehnt. …“ (auch „Fehler auf der Box box2 (update)“) | offen |
| U4-B2 (niedrig) | `tobibox-update-waechter.service`: `StartLimitIntervalSec=0` steht in `[Service]`, systemd ignoriert ihn (gehört in `[Unit]`); wirkt praktisch nicht, weil `RestartSec=5` die Grenze nie erreicht | offen |
| U4-B3 (niedrig) | Knopf „Aktualisieren“ bleibt sichtbar während „Wird geladen …“ und nach dem Rückfall, obwohl er nichts auslösen kann (die Box lehnt ab bzw. 0.2.0 ist gesperrt) | offen |
| U4-B4 (Entscheidung, entfällt) | Beim Umlegen spielt der neue Dienst die Ansage „Tobi Box ist bereit“ (Frühton `neustart`); der liegende Tobie wird „nach Neustart pausiert“ statt einmal `hinweis` (Design 5.7) | kein Handlungsbedarf: während eines Updates liegt nie eine Karte (Tobias 12.12.) |
| U4-B5 (hoch) | Update-Prüfung fällt an jeder echten Box durch: `player.ausgabe_pruefen` wartet mit `asyncio.wait_for` auf `outputs()` von python-mpd2 (`CommandResultIterable`), das läuft immer in die Zeitgrenze; am Pi nachgestellt, `async for` geht sofort. Tests nutzten einen Fake. | behoben bd41ac8 (Test mit echtem python-mpd2 gegen Fake-Server), Marke `box-v0.2.1`, zweiter Lauf bestanden |
| U4-B7 (niedrig) | Eine Absage in `update.sh` (z. B. „nicht neuer“) schreibt `vorher` null; das Aufräumen beim nächsten Lauf behält nur `current` und `vorher` und löscht so den vorigen Stand (Schritt 13 löschte 0.2.1). Der automatische Rückfall ist nicht betroffen (`vorher` wird beim Umlegen neu gesetzt), nur ein Zurück von Hand | offen |
| U4-B8 (niedrig, Beobachtung) | Nach jedem harten Neustart steht die Uhr der Box zuerst etwa eine Minute zurück (Journal-Zeiten vor dem Reset-Zeitpunkt), bis NTP sie stellt; die RTC geht nach oder wird zu selten gestellt | prüfen (zu B-217/R11) |
| U4-B6 (Entscheidung, entfällt) | Nach dem Rückfall bleibt der liegende Tobie still („nach Neustart pausiert“); nach `ok` soll er von selbst starten, nach Rückfall ist es nicht festgelegt | kein Handlungsbedarf (wie U4-B4) |

## Aufräumen

Nach der Abnahme (oder bei Abbruch jederzeit), in dieser Reihenfolge:

1. Laufende Hilfen stoppen und Drop-ins entfernen:

```
date +%T; ssh box2 'sudo systemctl stop abnahme-ram abnahme-netz abnahme-netz-sicher.timer abnahme-zurueck.timer abnahme-kill5 2>/dev/null; sudo rm -f /etc/systemd/system/tobibox-update.service.d/abnahme.conf /etc/systemd/system/tobibox-update.service.d/platz.conf; sudo rmdir /etc/systemd/system/tobibox-update.service.d 2>/dev/null; sudo systemctl daemon-reload; systemctl cat tobibox-update.service | grep -c Environment; ls /etc/systemd/system/tobibox-update.service.d 2>&1 | head -2'
```

   **Soll:** kein Drop-in mehr, `TOBIBOX_REPO_URL` nicht mehr gesetzt (danach würde ein Knopf wieder GitHub nehmen).
2. WLAN: Autoconnect des Heim-Profils wieder `yes`, Verbindung steht (`nmcli -t -f NAME,AUTOCONNECT connection show`).
3. Testrepo und Hilfsdateien löschen: `ssh box2 'sudo rm -rf /var/lib/tobibox-abnahme'` (Messdateien `ram.log`, `kill.log`, `netz.log` vorher am Mac sichern, wenn die Werte noch gebraucht werden).
4. **Version der Box in Ordnung bringen.** Die Testmarken haben Box 2 auf eine Version gehoben, die es auf GitHub nicht gibt (z. B. 0.2.10). Eine spätere echte Marke `box-v0.2.1` wäre dann für die Box „nicht neuer“. Deshalb Box 2 über den vollen `install.sh` auf den Stand eines echten Commits zurückbauen (`git pull`, `sudo deploy/pi/install.sh`, baut einen Stand mit der Version der nächsten echten Marke aus `git describe`, hier 0.2.0 oder 0.0.0, und legt `vorher` auf den bisherigen). Danach in HA prüfen: Version nicht höher als die höchste öffentliche Marke, `update.json` `ok`. Die Projektleitung merkt dieses Zurückbauen als Teil der Abnahme im Backlog (B-048) vor.
5. Kontrolle: `systemctl is-active tobiboxd mpd`, `cat /var/lib/tobibox-update/update.json`, HA-Karte Box 2, Testkarte spielt.
6. Ergebnis, Messwerte und Befunde in dieses Dokument und in `docs/plan/backlog.md` (B-047, B-048) eintragen, im selben Commit.
7. **Box 1 später:** Umstieg (Design 7, mit dem vollen `install.sh` der Marke `box-v0.2.0`, danach die alten Ordner `/opt/tobibox/venv` und `/opt/tobibox/app` löschen) und dieselben Schritte 4 bis 9 an Box 1; Störfälle nur, soweit sie sich von Box 2 unterscheiden könnten (anderer Leser, andere SD-Karte).

## Abschluss 12.12.

Aufräumen 1 bis 3 erledigt (10:14, Drop-in weg, `TOBIBOX_REPO_URL` nicht mehr gesetzt, Testrepo gelöscht, WLAN-Profile beide `autoconnect` yes, keine Abnahme-Zeitgeber). **Offen aus Aufräumen 4:** Box 2 läuft auf der Testversion 0.2.11 (Commit 0bb91d1 wie `box-v0.2.1`); eine echte Marke kommt erst ab 0.2.12 oder 0.3.0 per Knopf auf Box 2. Weg: nächste echte Marke `box-v0.3.0`.

**Erledigt 10:23:** Marke `box-v0.3.0` (0acef48, Box-Code wie 0.2.1) per Knopf aus GitHub auf Box 2: Bau 48 s, `ok`, `vorher` 0.2.11, Drop-in weg. Box 2 läuft wieder auf einer echten Marke.
