# Goldfisch-Review: Betriebshandbuch (`docs/betrieb/handbuch.md`)

Prüfer: frischer Agent ohne Gesprächsverlauf. Geprüft gegen `deploy/pi/` (install.sh, tobiboxd.service), `box/src/tobibox/` (config.py, store.py, auswahl.py, app.py, ha.py, cli.py), `homeassistant/custom_components/tobibox/` und `frontend/texte.js`. Nichts Vorhandenes geändert.

## Ergebnis in Kürze

- (a) Box neu aufsetzen: Schrittliste ableitbar, aber mit Lücken bei Tailscale-Befehl, Passwort-Datei für den Sync und dem Branch im `git clone`.
- (b) HA einspielen und zurückholen: Befehle stimmig; rsync im HA-Terminal ist nicht prüfbar, es gibt keinen Plan B. Ein Fehler bei wiederholtem Einspielen (Glob `*`).
- (c) HA nach Verlust: Nur die Daten-Seite steht drin. Neuaufbau von HA (Add-ons, Mosquitto, Tailscale, NAS-Freigabe, Integration, Config-Flow) fehlt im Handbuch.
- (d) Fehlerbilder: Ursachen und Befehle meist stimmig. Falsch ist der Pfad `var/` und „jede Zustandsdatei hat eine `.bak`“. „Sync jetzt“ steht nicht in `texte.js`.
- Datenschutz: Das Handbuch selbst ist sauber. Zwei unversionierte Dateien in `box/config/` sind nicht ignoriert (Hinweis N17).

## Die drei besonderen Fragen

**1. `tobibox.toml`: 0640 oder 600?** 0640 ist richtig und sicher. `install.sh` legt `/opt/tobibox/config` mit `root:tobibox 0750` an und `tobibox.toml` mit `root:tobibox 0640`. Der Dienst läuft als `tobibox` (`tobiboxd.service`, `User=tobibox`) und muss die Datei lesen. Auch `tobibox status` (Starter per `sudo -u tobibox`) und die Prüfung in install.sh Schritt 7 (`runuser -u tobibox`) lesen sie. `root:root 600` würde den Dienst am Start hindern. Sicher ist 0640, weil der Ordner für Fremde gesperrt ist und nur die Gruppe `tobibox` (nur der Dienstbenutzer) lesen darf. Es gibt keinen anderen Mitglied-Benutzer: `install.sh` fügt `tobibox` nur zu `audio` und `dialout` hinzu. `mqtt-konten.md` Abschnitt 5 und `tailscale-nas.md` Abschnitt 10 sagen „600“. Das stimmt nur, wenn der Besitzer `tobibox` ist. Das Handbuch (Zeile 13) benennt den Widerspruch, löst ihn aber nicht auf (N6, N7).

**2. rsync im HA-Terminal?** Aus dem Repo nicht prüfbar. Das Repo enthält nichts über die Ausstattung der Terminal-App. Das Handbuch behandelt es richtig als Vorprüfung (`which rsync`), nennt aber keinen Ausweg. Ich weiß nicht sicher, ob die Standard-App „Terminal & SSH“ rsync mitbringt; das ist bitte am Gerät zu prüfen. Dem Leser fehlt der Plan B (N8).

**3. Zustandspfad.** `/var/lib/tobibox` stimmt (`[pfade] zustand` in `tobibox.pi.example.toml`, `STATE` in install.sh). Einen Unterordner `var/` gibt es auf dem Pi **nicht**. Der Code legt `auswahl.json`, `auswahl.filter`, `dauern.json`, `teilfolgen.json` und `vorgaben.json` direkt in das Zustandsverzeichnis (`AuswahlSpeicher(zustand)` und `Path(zustand) / DAUERN_DATEI` in `app.py`; `NAME = "auswahl.json"`). `box/var/` heißt nur am Mac (`zustand = "../var"` in `tobibox.mac.example.toml`). Das Handbuch (Zeile 15) und `data-model.md` („`var/auswahl.json`“) führen den Leser auf dem Pi in die Irre (N1).

## Schrittlisten, wie sie sich aus dem Handbuch ableiten lassen

Markierung: **[R]** geraten, **[L]** Lücke oder unklar, **[W]** Widerspruch zu Doku oder Code.

### (a) Box von Grund auf aufsetzen
1. SD-Karte mit Imager (Raspberry Pi OS Lite Legacy 32 Bit, Bookworm), SSH, WLAN, Benutzer setzen. **[L]** Der Benutzername ist offen; `git clone` und `~/Tobi_box` hängen davon ab. Der Imager-Name der Variante („Legacy“, „Lite“) ist nicht geprüft.
2. `sudo raspi-config nonint do_i2c 0`, Neustart. Stimmt mit install.sh Schritt 12 überein.
3. `pisugar-server` mit Hersteller-Skript. **[L]** Kein Befehl, kein Link; `pisugar-poweroff.service` wird in install.sh geprüft, im Handbuch nicht genannt.
4. `sudo apt install -y git`, `git clone` (Adresse „wie in pi-installation.md“). **[W]** Dort steht `-b claude/beautiful-sagan-mg11gf`, ein Arbeitszweig. Das Handbuch sagt „Branch wie in …“ und trägt damit den Zweig mit (N9).
5. `sudo deploy/pi/install.sh` im Repo-Ordner. Stimmt. **[L]** Bei `--ausgabe i2s` ist der zweite Lauf nach dem Neustart nötig (steht nur im Link).
6. `tobibox.toml` mit Editor bearbeiten: `box_id`, `[mqtt]`, `[sync]`. **[L]** Keine Schlüsselnamen. **[W]** Im `[sync]` darf kein Klartext-Passwort stehen: `config.py` verlangt `passwort_datei` oder `passwort_umgebung`. Das Handbuch sagt nicht, wie die Passwort-Datei entsteht oder wem sie gehört (N5, N6).
7. Tailscale installieren und anmelden. **[L]** Kein Installationsbefehl, kein `tailscale up`-Befehl. Der Name in Tailscale muss `box_id` sein; der Befehl in `tailscale-nas.md` Abschnitt 6 (`--advertise-tags=tag:box`) setzt keinen Namen (N4).
8. `sudo systemctl restart tobiboxd`, prüfen `active (running)` und `bereit`. Stimmt mit `pi-installation.md` überein.
9. Leser prüfen `ls -l /dev/tobibox-leser`; bei neuem Leser `install.sh` noch einmal. Stimmt (install.sh Schritt 8).
10. Erster Abgleich: HA, Box öffnen, „Sync jetzt“. **[W]** Siehe N10. Zuvor muss der Broker-Zugang (Mosquitto `logins`) für die neue `box_id` stehen (Verweis in Abschnitt 1, aber nicht als Schritt der Neuaufsetzung). **[L]**

### (b) HA-Integration einspielen und zurückholen
Einspielen: `which rsync`; Tarball von `codeload.github.com/<konto>/<repo>/tar.gz/<sha>` laden, entpacken, Sicherung als `.tgz` unter `/config/tobibox_sicherung/`, `rsync -rc --delete` nach `/config/custom_components/tobibox/`, HA neu starten, Protokoll ansehen. Befehle sind in sich stimmig (Sicherung enthält `custom_components/tobibox`, der Rückweg entpackt nach `/tmp/tobi-rueck/custom_components/tobibox`).
- **[R]** `<konto>`, `<repo>`, `<sha>`: Der Leser muss das Konto kennen; das Handbuch nennt aus Datenschutzgründen nichts. Ist das Repo öffentlich, geht `curl` ohne Anmeldung (richtig); bei privatem Repo nicht.
- **[W/Fehler]** `/tmp/tobi-neu/*/homeassistant/...`: Läuft der Block zweimal, liegen zwei Ordner unter `/tmp/tobi-neu`, und `rsync` bekommt zwei Quellen (N11).
- **[L]** Keine Prüfung, welcher Stand läuft (z. B. `manifest.json`-Version vergleichen).
- **[L]** Rückholen verlangt ein „Ja“ vor dem Neustart; wo und wie (Chat mit Tobias) bleibt offen. Wer den Handbuchtext ohne Chat nutzt, muss das selbst deuten.
- Die Aussage „Sicherung enthält nur den Code“ stimmt. Hinweis: `/config/tobibox_sicherung/` liegt selbst in `/config` und wandert damit in jede HA-Vollsicherung und wächst (N12).

### (c) HA nach Verlust wiederherstellen
1. HA neu aufsetzen. **[L]** Nicht im Handbuch.
2. Sicherung einspielen: „Einstellungen, System, Sicherungen, Wiederherstellen“. **[L]** Wo die Sicherung liegt (HA-Sicherungen lokal gehen mit dem Gerät verloren), steht nicht im Handbuch; keine Aussage, ob ein Standort außerhalb von HA gesichert wird.
3. Danach „Technik“, „Liste und Sicherung“, „Liste neu ausrollen“ (Bestätigung „Ja, neu ausrollen“). Stimmt mit `texte.js` überein (`neu_ausrollen`, `neu_ja`).
4. Alternative B: „Aus dem Export holen“, prüfen, „Liste neu ausrollen“. Stimmt (`aus_export`, `export_ja`).
5. **[L]** Fehlt völlig: Add-ons (Mosquitto mit `logins`, Tailscale-Add-on, ggf. Terminal-App), NAS-Freigabe in HA einbinden, Integration neu hinzufügen, Zugang zum Broker prüfen, ffmpeg. Das steht verstreut in `mqtt-konten.md` und `tailscale-nas.md` Abschnitt 5, das Handbuch verweist aber nur für die Ablehnungsfälle darauf (N13).
6. **[L]** Welche HA-Daten nicht in der Sicherung stehen und neu entstehen (z. B. Online-Suche läuft neu, Gehört), steht nur verstreut.

### (d) Fehlerbilder
Zu jedem Eintrag in Abschnitt 5 lässt sich Ursache, Prüfung und Lösung ableiten. Abweichungen:
- 5.1: stimmt. 5.2: `kein_platz` stimmt (`sync.py`). 5.5: `zeit_unsicher` stimmt (`idle.py`). 5.7: `liste_id_fremd`, `revision_zu_niedrig` stimmen (`ha.py`, `store.py`). 5.10: `StartLimitBurst=5` in `StartLimitIntervalSec=120` stimmt (tobiboxd.service). 5.6: `kein_ffprobe`, `kein_segment`, `kein_silencedetect` und der Text „nichts in Arbeit“ stimmen mit `texte.js` überein.
- 5.7: „voraus“ meldet HA (`stand.voraus`, „Box hat neueren Stand“); die Box meldet nichts, das Handbuch sagt „Box … meldet ‚voraus‘“. Kleine Ungenauigkeit (N14).
- 5.12: „Neue Tobies“ als Name in HA steht nicht in `texte.js` (nur `neue_tobies_punkt`, `tobies`, `Geräte`). **[R]** (N10).
- 5.1: Das Handbuch sagt „Logs mit grep -i mqtt“; die Protokollnamen im Code sind nicht geprüft.

## Befunde

| Nr. | Stelle | Befund | Schwere | Vorschlag |
|---|---|---|---|---|
| N1 | Abschnitt 1 „Box, Zustand“ (Z. 15); `data-model.md` 1.6 | Das Handbuch nennt einen Unterordner `var/` mit Auswahl, Filter, Vorgaben. Auf dem Pi gibt es ihn nicht. Der Code legt `auswahl.json`, `dauern.json`, `teilfolgen.json`, `vorgaben.json` direkt in `/var/lib/tobibox` ab (`app.py`: `AuswahlSpeicher(zustand)`, `Path(zustand) / DAUERN_DATEI`). Nur am Mac gibt es `box/var`. Ein Leser sucht `/var/lib/tobibox/var/` vergeblich. Auch die Sicherung des Updates liegt unter `sicherung/` im Zustandsverzeichnis. | hoch | Z. 15 ändern: „… und `auswahl.json`, `auswahl.filter`, `vorgaben.json`, `dauern.json`, `teilfolgen.json` (am Mac liegen sie in `box/var`)“. Auf dem Pi einmal `ls -l /var/lib/tobibox` prüfen und in `data-model.md` die Schreibweise `var/…` als Mac-Pfad kennzeichnen. |
| N2 | Abschnitt 1 (Z. 15) | „Jede Zustandsdatei hat eine `.bak`-Kopie“ stimmt nicht. `dauern.json`, `teilfolgen.json` und `ziel.filter` werden ohne `.bak` geschrieben (`data-model.md` 1.6/1.7). | niedrig | „Die meisten Zustandsdateien haben eine `.bak`-Kopie (nicht `dauern.json`, `teilfolgen.json`)“. |
| N3 | Abschnitt 4 „Die Box selbst“ (Z. 110) | `<name>.defekt` und `datei_defekt` stimmen (`store.py`: `pfad.name + ".defekt"`). Aber `schema_zu_neu` löst einen anderen Weg aus (eigene Meldung, kein Umbenennen in jedem Fall). Das Handbuch nennt es nur in Abschnitt 8. | niedrig | Einen Satz zu `schema_zu_neu` im Fehlerbild 5.10 oder 4 ergänzen. |
| N4 | Abschnitt 2 Schritt 6 | Tailscale: Weder Installationsbefehl noch `tailscale up` mit Hostnamen. Der Box-Name in Tailscale muss `box_id` sein, aber `sudo tailscale up --advertise-tags=tag:box` in `tailscale-nas.md` (Abschnitt 6) setzt ihn nicht (`--hostname=<box_id>` fehlt). Außerdem „bitte am Gerät prüfen“ ohne Ergebnis. Der Leser muss raten. | hoch | Die Befehle ins Handbuch holen: `curl -fsSL https://tailscale.com/install.sh | sh`, dann `sudo tailscale up --auth-key=… --advertise-tags=tag:box --hostname=<box_id>` (Optionen am Gerät prüfen) und das Ergebnis dokumentieren. |
| N5 | Abschnitt 2 Schritt 5 | Der Leser erfährt nicht, wie `[sync]` aussieht und dass das Passwort nie in der Datei steht: `config.py` verlangt `passwort_datei` oder `passwort_umgebung` und lehnt Klartext ab. Die Vorlage `tobibox.pi.example.toml` hat die Zeilen auskommentiert (`passwort_datei = "/opt/tobibox/config/sync.pw"`). Das Handbuch nennt weder die Zeilen noch den Weg zur Passwort-Datei. | hoch | Schritt 5 erweitern: Passwort-Datei `sync.pw` anlegen (siehe N6), Abschnitt `[sync]` aus der Vorlage nehmen, `[mqtt]` mit `passwort` (dort ist Klartext erlaubt). |
| N6 | Abschnitt 1 (Z. 13); `tobibox.pi.example.toml`; `tailscale-nas.md` Abschnitt 10 | Die „Rechte 600“ für `*.pw` (z. B. `sync.pw`) sind nur richtig, wenn der **Besitzer `tobibox`** ist. Legt Tobias `sync.pw` als root mit 600 an, kann der Dienst sie nicht lesen (`config.py` prüft keine Rechte, der Sync schlägt dann beim Start oder Lauf fehl, `/opt/tobibox/config` ist `root:tobibox 0750`). Das Handbuch schreibt „sollen Rechte 600 haben“ ohne Besitzer. | hoch | Befehl nennen: `sudo install -m 600 -o tobibox -g tobibox /dev/null /opt/tobibox/config/sync.pw`, dann mit Editor füllen; oder `root:tobibox 640` wie bei `tobibox.toml`. In `mqtt-konten.md` und `tailscale-nas.md` ebenso. |
| N7 | Abschnitt 1 (Z. 13) | Das Handbuch benennt den Widerspruch 600/0640, entscheidet ihn aber nicht („Ob das passt, prüfst du mit `ls -l`“). Tatsächlich: 0640 root:tobibox für `tobibox.toml` ist richtig und gewollt. | mittel | Satz ersetzen: „`tobibox.toml` (0640, Besitzer root, Gruppe `tobibox`) ist richtig. Der Dienst läuft als `tobibox` und liest sie über die Gruppe; der Ordner `/opt/tobibox/config` (0750) sperrt Fremde. Eine Datei mit nur 600 für root würde den Dienst am Start hindern.“ |
| N8 | Abschnitt 3, Zeile `which rsync` | Ob das HA-Terminal rsync hat, ist aus dem Repo nicht prüfbar. Das Handbuch zeigt keinen Ausweg, wenn `which rsync` nichts findet. | mittel | Eine Rückfall-Variante angeben (z. B. rsync in der Terminal-App nachrüsten oder `cp -a` nach vorherigem Löschen, ggf. mit Hinweis auf `__pycache__`), oder den Test vor dem Einspielen am Gerät dokumentieren und das Ergebnis eintragen. |
| N9 | Abschnitt 2 Schritt 3; `pi-installation.md` | Der Clone nutzt den Arbeitszweig `claude/beautiful-sagan-mg11gf`. Das Handbuch verweist darauf („Adresse und Branch wie in …“). Nach dem Löschen des Zweigs oder nach dem Zusammenführen bricht die Anleitung. Zudem ist `git pull` im Update-Befehl (Z. 194) an diesen Zweig gebunden. | mittel | Auf den Hauptzweig umstellen (einen stabilen Namen), im Handbuch den Zweig benennen oder „den Hauptzweig“ sagen. |
| N10 | Abschnitt 2 „Erster Abgleich“ und 5.12 | „Sync jetzt“ steht nicht in `texte.js`. Der Text kommt nur in der alten Komponente `tobibox-panel.js` vor (Zeile 1467), die laut `__init__.py` in „Technik“ eingebettet bleibt. „Auf der Seite ‚Geräte‘ die Box öffnen“ passt dazu nicht sicher. Auch „Neue Tobies“ als Karte oder Überschrift steht nicht in `texte.js`. | mittel | Am laufenden HA prüfen und den Pfad wörtlich eintragen (z. B. „Technik, Boxen, Box wählen, Sync jetzt“). Namen aus `texte.js` verwenden. |
| N11 | Abschnitt 3 „Einspielen“ | `mkdir -p /tmp/tobi-neu && tar xzf …` und der Glob `/tmp/tobi-neu/*/homeassistant/...`: Bei einem zweiten Lauf (z. B. mit anderem `<sha>`) liegen zwei Ordner in `/tmp/tobi-neu`, und `rsync` bekommt zwei Quellen und scheitert oder mischt. `/tmp` im Terminal-Container kann außerdem nach einem Neustart leer sein, das ist unkritisch. | mittel | Vor dem Entpacken `rm -rf /tmp/tobi-neu /tmp/tobi.tgz`. Alternativ `--strip-components=1`. |
| N12 | Abschnitt 3 „Einspielen“ | Die Sicherungen unter `/config/tobibox_sicherung/` wachsen ohne Grenze und werden Teil jeder HA-Vollsicherung. Kein Hinweis zum Aufräumen. Nach einem HA-Totalverlust sind sie nur über eine HA-Sicherung zurück. | niedrig | Aufräum-Regel nennen (z. B. letzte fünf behalten). |
| N13 | Abschnitt 4 | (c) „HA nach Verlust“ ist nur teilweise beschrieben. Es fehlen: HA neu installieren, Sicherung von außerhalb holen, Add-ons (Mosquitto mit `logins`, Tailscale), NAS-Freigabe, Integration einbinden und dass die Boxen bis dahin ihre letzte Kopie behalten. Das Wissen steckt verteilt in `mqtt-konten.md` und `tailscale-nas.md` Abschnitt 5. | hoch | Eine nummerierte Reihenfolge für den Totalverlust ergänzen. Außerdem klären, wo die HA-Sicherung liegt, wenn das Gerät verloren ist. |
| N14 | 5.7 | „Box … meldet ‚voraus‘“: Das meldet HA (`stand.voraus`, Text „Box hat neueren Stand“), nicht die Box. | niedrig | Satz umstellen: „HA zeigt ‚Box hat neueren Stand‘“. |
| N15 | Abschnitt 6, Update | `cd ~/Tobi_box && git pull && sudo deploy/pi/install.sh` setzt voraus, dass der Klon in `~` liegt und nicht durch eine lokale Änderung blockiert wird. Das Skript startet den Dienst neu (laut `pi-installation.md`); eine Box mit laufender Sync-Phase unterbricht den Lauf. Kein Hinweis. | niedrig | Satz: „Nicht während eines Syncs oder Hörens“. |
| N16 | Abschnitt 1 Tailscale | `acl-pruefung.sh` und `acl.example.json` existieren (geprüft). Der Aufruf von `acl-pruefung.sh` steht nicht im Handbuch (kein Befehl, keine Argumente). | niedrig | Aufrufbeispiel aus `tailscale-nas.md` Abschnitt 8 übernehmen oder genauer verlinken. |
| N17 | Datenschutz: `box/config/tobibox.toml.vor-13`, `box/config/tobibox.toml.vorher` | Beide sind untracked und **nicht** in `.gitignore` (dort steht nur `tobibox.toml`). Inhalt geprüft: nur `host = "localhost"`, keine Passwörter, keine Namen. Das Risiko liegt in künftigen Sicherungskopien mit echten Werten. `boxsim.pw` ist über `box/.gitignore` geschützt. | mittel | Vor dem nächsten `git add` die Dateien löschen oder `tobibox.toml.*` ignorieren. Nicht mit `git add -A` aufnehmen. |
| N18 | Datenschutz: Repo allgemein | Im Handbuch selbst: keine Host-, Tailnet-, IP-, WLAN-, NAS-Benutzer- oder Personennamen. `<konto>`/`<repo>` und alle Passwörter sind Platzhalter. In `deploy/nas/rsyncd.example.conf` steht `hosts allow = 100.64.0.0/10`: das ist der Tailscale-Adressbereich, kein einzelnes Gerät, unkritisch. Der Vorname „Tobias“ steht in `docs/betrieb/lautheit.md` (Z. 4) und `deploy/nas/rsyncd.example.conf`; er steht auch in `CLAUDE.md` und gehört dem Projekteigner. Keine Namen von Kindern oder Partnerin gefunden. | niedrig | Kein Handlungsbedarf für das Handbuch. Wer den Vornamen nicht öffentlich will, ersetzt ihn durch „Administrator“. |
| N19 | Abschnitt 1 „Box, Protokoll“ und 5.x | Alle Protokollbefehle nutzen `journalctl -u tobiboxd`. Für `tobibox-fruehton` und `tobibox-audio` fehlt ein Befehl; bei Tonproblemen reicht das Handbuch nicht (Fehlerbild „kein Ton“ fehlt). | niedrig | Fehlerbild „kein Ton“ ergänzen (`systemctl status tobibox-audio`, `amixer -c Headphones scontrols`; siehe `pi-installation.md`). |
| N20 | Abschnitt 5.4 Ringfarben | Die Farben beruhen auf „Stand der Festlegung“ und einem Verweis auf Entscheidungen V und U in `stueckliste-und-psp.md`. Gegen den Firmware-Code nicht geprüft (Firmware liegt außerhalb des Prüfumfangs). Die Zeile „gelb: Leser unterbrochen (Stand 11.11.)“ ist selbst als veraltbar markiert. | niedrig | Mit Firmware abgleichen oder als „Stand“ kennzeichnen. |

## Offene Punkte, die ich nicht prüfen konnte

- rsync im HA-Terminal (siehe oben).
- Ob der Mosquitto-Add-on-Name „logins“ und die Menüwege in HA („Einstellungen, System, Sicherungen, Wiederherstellen“) in der aktuellen HA-Version so heißen. Das Repo enthält nur Dokumentation dazu.
- Ob `tailscale up` mit `--hostname` und die Install-Zeile in der aktuellen Tailscale-Version so laufen.
- Ob `curl` und `tar` im HA-Terminal die genutzten Schalter kennen (BusyBox-Varianten möglich).

## Stand der Einarbeitung (12.12., B-086)

Eingearbeitet im Handbuch (zuerst mit 001587e und 3a4d04b, Rest am 12.12.): N1 (Zustandspfad, kein `var/` am Pi), N2 (`.bak` nur für einen Teil der Dateien), N3 (`schema_zu_neu` in 5.13), N4 (Tailscale-Befehle mit `--hostname`), N5 und N6 (`[sync]`, Passwort-Datei mit Besitzer `tobibox`), N7 (0640 entschieden), N8 (Rückfall-Variante ohne `rsync`), N9 (Standard-Zweig statt Arbeitszweig), N10 (kein Knopf „Sync jetzt“ in der neuen Oberfläche), N11 (Arbeitsordner wird vorher geleert), N12 (Aufräumregel, letzte fünf), N13 (Abschnitt 4 A bis I), N14 (5.7: HA zeigt „Box hat neueren Stand“), N15 (Update nur ohne Sync und Hörspiel), N16 (Aufruf der ACL-Prüfung in Abschnitt 6), N17 (`.gitignore` hat `tobibox.toml.*`), N19 (Fehlerbild 5.14 „Kein Ton“). Dazu Abschnitt 7 neu (Update per Knopf, Rückfall von Hand) und die Aussagen zu Signatur und `releases/` auf dem NAS angeglichen.

Nicht eingearbeitet:
- N18: kein Handlungsbedarf (Befund selbst: unkritisch).
- N20 (Ringfarben gegen die Firmware abgleichen): Firmware liegt außerhalb dieses Auftrags; die Tabelle in 5.4 bleibt als „Stand der Festlegung, am Gerät prüfen“ markiert.
- Offene Punkte „am Gerät prüfen“ (`rsync` im HA-Terminal, Menüpfade in HA, `tailscale up`-Schalter, BusyBox-`curl`/`tar`): im Handbuch als Hinweis gekennzeichnet; nur am Gerät klärbar.
- In `tailscale-nas.md` (Abschnitt 4 und 6, Zeile „Die Box prüft jede Signatur“) und `pi-installation.md` (Abschnitt „Aktualisieren“: „folgen nach U4“) steht noch der alte Stand zu Signatur und Knopf. Andere Dateien als das Handbuch, nicht Teil dieses Auftrags.
