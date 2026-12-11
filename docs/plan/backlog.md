---
kanban-plugin: basic
---

## Tobias: entscheiden

- [ ] **B-212** T3-B1: leises Stocken am Abschnitts-Schnitt (Madagascar, Stück 1→2). **Ursache (nachgestellt 11.12. mit Test-MP3 aus Sinuston, ffmpeg 8):** Es liegt am Schnitt im Copy-Zweig (`-c:a copy`, CBR-Original höchstens 160 kbit/s, `kbit_fuer`), nicht an MPD. Die Rahmen kommen mit Bit-Reservoir des Originals; Stück 2 beginnt mit Rahmen, deren Daten im Rahmen davor liegen. Der Decoder kann sie nicht auflösen und gibt **Stille** aus: 128 kbit/s CBR **41 ms** (rund 2 Rahmen) am Anfang jedes Stückes ab Stück 2; bei schwankender Bitrate (VBR) bis etwa 200 ms. Das ist das „leise Stocken“, keine Lücke in den Zeiten. Neu kodiert (`-reservoir 0`, Tobias-Fall `tracks` und alle Originale über 160 kbit/s oder VBR) bleibt nur etwa 8 ms Einschwingen am Stückanfang (Decoder ohne Überlapp des Vorgängerrahmens, bei jedem MP3-Schnitt unvermeidbar), nichts hörbar. Rahmen mit leerem Reservoir (`main_data_begin` 0, als Schnittpunkt ohne Verlust) sind selten (2 von 2299 Rahmen), Schnitt dort ist keine Lösung. Nicht geprüft: MPD selbst (nur ffmpeg-Decoder gemessen; mpg123/mad verhalten sich bei fehlendem Reservoir gleich, sie lassen die Rahmen stumm); Bitrate von Madagascar nicht am NAS gelesen, nur aus dem Befund geschlossen. **Vorschlag (braucht Entscheidung, ändert die Form der Kopien):** den Copy-Zweig streichen und auch Originale unter 160 kbit/s auf 128 kbit/s mit `-reservoir 0` neu kodieren (`kbit_fuer` ohne `nur_schneiden_ab_kbit`-Zweig; `kbit` im Manifest dann überall 128 statt `null`; betroffene Kopien neu bauen, Kosten: Bauzeit je Folge, kleine Qualitätseinbuße bei 128 bis 160 kbit/s). Alternative kleiner: nur die ersten 3 Rahmen jedes Stückes ab Stück 2 neu kodieren und davorsetzen (aufwendiger, nicht empfohlen). Oder hinnehmen: etwa 40 ms Stille je Schnitt, nur bei Originalen bis 160 kbit/s #box #ha · S · `docs/egm/start-polster/testtag_11-12.md` T3, `boxkopie_plan.py` `kbit_fuer`/`baue_ffmpeg_befehl`
- [ ] **B-004** Töne: Platzhalter anhören, Liste und Klang festlegen (Melodie `luecke`, Ton `lader`, ggf. eigene Aufnahmen) #box · M · `docs/betrieb/toene-liste.md`, `box-software.md` Offene Fragen
- [ ] **B-013** Taster gefallen nicht: Modell und Farben auswählen #hardware · S · Chat 25.11.; `bestellliste-charge1.md`
- [ ] **B-014** **Tobias 11.12.: später, wenn die Kopfhörer-Erkennung am Breadboard dran ist.** Kopfhörer-Modell für die Pegelmessung festlegen #hardware · S · `docs/egm/hardware-pruefung/review.md` Frage 10



## Tobias: bestellen

- [ ] **B-020** Conrad-Bestellung 2× Pi 3 A+ (Lieferung April 2027) stornieren; die Pi 3 A+ sind von einem anderen Händler da #bestellung · S · `bestellliste-charge1.md`
- [ ] **B-021** LED-Ringe: 2 von 3 fehlen noch (Mouser, Nachlieferung abwarten oder nachfragen); einer reicht für Box 1 #bestellung · S · `bestellliste-charge1.md`
- [ ] **B-022** Charge 2: PCM5102A-DAC für den Kopfhörer (zeitweise nicht lieferbar) #bestellung · S · `bestellliste-charge1.md` „Bewusst noch nicht“
- [ ] **B-023** Charge 2: Klinkenbuchse 3,5 mm mit getrennten Schaltkontakten plus Widerstände (Teiler, SD_MODE) #bestellung · S · `hardware-pruefung/resolve.md` HW9
- [ ] **B-024** Charge 2: USB-Tester für Strom und Laufzeit (z. B. UNI-T UT658A) #bestellung · S · `bestellliste-charge1.md`
- [ ] **B-025** Charge 2: Neodym-Magnete 10 × 3 mm (Magnet im Deckel, HW3); für den ersten Nachtest reicht ein vorhandener #bestellung · S · `hardware-pruefung/resolve.md` HW3
- [ ] **B-026** Charge 2: µA-Messgerät (Klasse PPK2) für Ruhestrom M2/M3 #bestellung · S · `hardware-pruefung/review.md` H5
- [ ] **B-027** Charge 2: Federwaage (Abzugskraft, Kipptest am Sockel) #bestellung · S · `ladestation/resolve.md` H1
- [ ] **B-028** USB-C-Buchse für den Boxboden: Kandidaten kaufen (Electrokit 41036209, SCCC 6-Pin SMD + 5,1 kΩ 0805) #bestellung · S · `docs/egm/ladestation/einkaufsliste_buchse.md`
- [ ] **B-029** Gewinkeltes USB-C-Kabel/Stecker für den Sockel #bestellung · S · `ladestation/resolve.md` R10
- [ ] **B-030** Netzteile für die Sockel: Raspberry Pi 15 W USB-C (2, +1 Reserve) #bestellung · S · `ladestation/einkaufsliste_muster.md`
- [ ] **B-031** Später nach Schaltplan: Träger-Platine und Buchsen-Platine beim Hersteller fertigen lassen (siehe B-104) #bestellung · M · `hardware-pruefung/resolve.md` HW2
- [ ] **B-032** Später nach Messungen: Einzelteile der Wächter-Elektronik (Regler, Puffer, Weiche, Teiler, ggf. USB-Schalter, USB-Kabel ohne VBUS) – nur falls nicht über die Platine #bestellung · M · `hardware-pruefung/review.md` 300–313
- [ ] **B-033** Später nach CAD: Gehäusematerial (PETG, TPU, M2.5-Gewindeeinsätze, Torx-Schrauben) #bestellung · S · PSP 1.1
- [ ] **B-034** Später nach CAD: Akustik (Akustikgewebe, Dichtband, Dichtmasse) #bestellung · S · PSP 4.5
- [ ] **B-035** Verkabelung: JST-Kabel, Litze, Schrumpfschlauch, Lochraster, Lötzinn, Flussmittel, Kleber #bestellung · S · PSP 1.1
- [ ] **B-036** Encoder-Knopf (Alu) und Ersatzkappen der Taster – Stand prüfen #bestellung · S · PSP 1.1
- [ ] **B-037** NTAG215-Karten: Plan 50, da sind 30 #bestellung · S · `bestellliste-charge1.md`
- [ ] **B-038** Reserveteile (Pi 3 A+, SD, PN5180, ESP32-S3, MAX98357A, Ring) #bestellung · S · PSP 1.2
- [ ] **B-039** Nicht mehr bestellen (durch R9/R10 entfallen): Ideal-Dioden Pololu, Pogo-Pins, Magnete 8×3, Reeds, Load-Switches – in der Stückliste streichen (B-071) #bestellung · S · `ladestation/resolve.md` R9, R10

## Test mit Tobias (Box 1, ohne neue Hardware)

- [ ] **B-044** Testtag T4 (S3 Schritt 10): Original ersetzen, HA baut neu. 11.12.: HA löscht und baut neu (3,5 min), Box holt das Original; die neue Kopie erreicht die Box nicht (B-214); nach dem Fix erneut prüfen #box #ha · S · `testtag_11-12.md` T4
- [ ] **B-045** P4-B3 gegenprüfen: Rückkehr ins Heim-WLAN von selbst (zweimal beobachtet, dass es nicht klappte) #box · S · Chat 10.12.; `abnahme_p4.md`
- [ ] **B-046** F3b: Dauer des Bestandsbaus der Box-Kopien am Ende des Laufs nachprüfen #ha · S · `abnahme_p4.md` Schritt 11
- [ ] **B-047** F-U1: an Box 1 messen, wie lange und wie groß ein Stand wird (Klon, pip, RAM-Spitze) #box #update · M · `box-update.md` 9. **11.12. an Box 2 (Neuinstallation, nicht Update):** `install.sh` 296 s, Stand 32 MB, danach 306 MB RAM frei; RAM-Spitze und pip beim Update noch offen. Auffällig: Stand heißt `0.0.0-769-g…` (keine Versionsmarke im Repo)
- [ ] **B-048** U4: Abnahme Box-Update an **Box 2** (Tobias 11.12.: Box 1 ist übers Wochenende aus; Box 2 hat schon den Releases-Aufbau, der Schritt „Umstieg“ bleibt für Box 1 später) (Umstieg, Update, kaputte Marke, kill -9, Strom weg, Netz weg, Ablehnungen) #box #ha #update · L · `box-update.md` 10
- [ ] **B-005** Lautheit: Image neu bauen (NAS, zu Hause, Befehl in `docs/betrieb/lautheit.md` Abschnitt 6) und ersten Lauf prüfen: fremd getaggte neue Dateien werden neu getaggt (kein `-S`), eigene nicht noch einmal; gebaut b4a3a3f; CI Box grün (9d2c94b, 11.12.), Image darf gebaut werden #nas · S · `deploy/nas/lautheit.sh`, `docs/egm/lautheit/design_draft.md`
- [ ] **B-050** LS4 Schritt 9: „M1 von unten“ – Box ohne Strom auf etwa 60 % entladen, Schwelle bei etwa 80 % prüfen #box · M · `docs/egm/akku-grenze/abnahme_ls4.md`
- [ ] **B-051** P1A-B1: fast gleicher Ordnername „Ostwind“ auf dem NAS ansehen #nas · S · `docs/egm/start-polster/abnahme_p1a.md`
- [ ] **B-052** Online-Suche: Arten über „bitte ansehen“ durchsehen (Stichprobe 2 von 10 falsch) #ha · M · `docs/egm/online-suche/resolve.md` Runde 9
- [ ] **B-053** Seite in Safari am Mac prüfen (Formate), Upload 2 GiB vom Mac #ha · S · `docs/plan/messungen-ha-testpanel.md`
- [ ] **B-054** Mosquitto-Zugriffsliste am Broker einrichten (AW5-B1); Vorlagen liegen im Repo #ha #betrieb · M · `homeassistant/mosquitto/`, `docs/betrieb/mqtt-konten.md`
- [ ] **B-056** Tailscale-Zugriffsliste absichern (heute erreicht jedes Gerät alles; NAS-Konto nur lesend, Schlüssel je Box) #betrieb #nas · M · `deploy/tailscale/`, `docs/betrieb/tailscale-nas.md`
- [ ] **B-057** Pi-Probelauf ohne neue Hardware: 1.1 Startzeit, 1.2 Frühton, 5.1 Speicher, 5.3 journald, 6.1 Stromausfall, Herunterfahren-Befehl bestätigen #betrieb · M · `docs/betrieb/pi-probelauf.md`
- [ ] **B-058** Nach dem Einbau in die echte Box: Testwerte zurücknehmen (Lautstärke start/max/kopfhoerer, `leerlauf_abschalten`) #betrieb · S · `abnahme_aw5.md` Aufräumen

## In Arbeit (Claude)

- [ ] **B-214** T4-B1: Nach „Original ersetzt“ baut HA die Box-Kopie neu (11:05:33), nimmt sie aber nicht wieder in `kopien` auf; 25 min keine neue Auswahl-Revision (Design: Hinzufügen höchstens alle 15 min). Ursache suchen und beheben. 11.12.: im Test nicht reproduzierbar (Regressionstest da); braucht HA-Log 11:00 bis 11:30, Stand und `auswahl.json` #ha · M · `testtag_11-12.md` T4, `schneller-start.md` 4.4, 5.1
- [ ] **B-060** U1 gebaut (4539848), Review-Befunde CU1-1 bis 12 behoben (594ab12), CU2-7 und CR-R6 mit; CU1-13 (Vertragstext) mit B-209 behoben (bb7e51e) #box #update · L · `docs/egm/update/review_code_u1.md`
- [ ] **B-061** U2 gebaut (a28281b), Review 20 Befunde (keiner hoch), behoben 50efd12; offen CU2-3 (= B-208), CU2-7 (nach U1), CU2-14 (Vertrag: Ordner root-eigen), CU2-20 Rest erledigt (Handbuch, Probelauf auf den Releases-Aufbau; Karte bleibt offen wegen CU2-14). Dann Umstieg an Box 1 mit Tobias #update · L · `docs/egm/update/review_code_u2.md`
- [ ] **B-062** U3 gebaut (ee593c5), Review-Befunde behoben (99a8709, CU3-3 8ab7e5f); CU3-7 bis 10 behoben mit B-209 (bb7e51e) #ha #update · L · `docs/egm/update/review_code_u3.md`
- [ ] **B-064** Code-Reviews U1, U2, U3 fertig und behoben, auch die Vertragsfragen (B-209, bb7e51e) #update · M · –
- [ ] **B-065** Anleitung Ring und Hauptknopf (`docs/betrieb/ring-und-hauptknopf.md`) mit Tobias: Abschnitte 1 bis 3 (Ring) bestanden 11.12. (Breadboard, Chip Reihe 10–16, SPI an, `[led] treiber = "spi"` an Box 1, Sicherung `tobibox.toml.vor-ring`; weißes Lauflicht, beim Spielen grün atmend, nach 10 s Glühen; Pause bernstein, nach 10 s aus; Akku-Anzeige beim Abziehen grün, beim Anstecken blau). Offen: Abschnitt 4 Hauptknopf messen (B-096) #hardware · S · `docs/betrieb/ring-und-hauptknopf.md`

## Bereit (Claude kann bauen oder aufräumen)

- [ ] **B-233** Nach dem HA-Neustart (11.12., 20:33) zeigt die Geräte-Seite bei Box 1, die aus ist, „Zuletzt gesehen: heute um 20:35“. Prüfen, ob „zuletzt gesehen“ eine beim Abonnieren zugestellte, gespeicherte Nachricht als neu zählt (B-067 zählt sie für `online` bewusst nicht); erwartet wäre die Zeit, zu der Box 1 wirklich zuletzt gemeldet hat #ha · S · `homeassistant/custom_components/tobibox/mqtt.py`, Geräte-Karte
- [ ] **B-223** Ton während eines Hörspiels (Klinke): Hörspiel kurz pausieren, Ton spielen, dann an derselben Stelle weiter (Entscheidung Tobias 11.12., B-016). Erst prüfen, welche Töne heute während der Wiedergabe kommen und was bei `Device or resource busy` passiert; mit I²S später beides gleichzeitig (dmix) #box · M · `docs/betrieb/pi-probelauf.md` 2.3, `sounds.py`
- [ ] **B-230** Online-Suche Rest aus B-079: Eintrag zeigt nach Online-Cover kurz noch das alte Bild (Liste/Suche hält den alten `cover_stand`, bis neu geladen wird); ein Tipp, während ein Menü noch einblendet, geht ins Leere; „Beschreibung nach Cover-Übernahme weg“ (laut GO4-3 gewollt: Zurücknehmen nimmt alles der letzten Änderung zurück, Stand prüfen). Nur am echten Gerät/HA prüfbar #ha · S · `docs/egm/online-suche/resolve.md` 283–295
- [ ] **B-211** iPhone-Hotspot lässt die Box nach einer Trennung von mehr als einigen Sekunden nicht mehr herein (eingebucht, keine WPA-Anmeldung), bis der Hotspot neu startet. Ausgeschlossen 11.12.: Stromsparen, Treiber-Schalter `feature_disable=0x82000`, zufällige MAC, der Mac. Risiko fürs Auto (Tunnel). **Befund 11.12. nachmittags (Box 2 nach Neustart):** Es reicht, am iPhone die Seite *Einstellungen → Persönlicher Hotspot* offen zu lassen, dann kommt die Box herein, ohne Neustart des Hotspots. Also schläft der iPhone-Hotspot ohne verbundene Geräte; Box-seitig vermutlich nichts zu tun. Weiter: Hinweis für Eltern (Hotspot-Seite öffnen), Gegenprobe mit Android-Hotspot und anderem iPhone; iOS-Version notieren; ggf. Hinweis für Eltern #box #betrieb · M · `docs/egm/start-polster/testtag_11-12.md`
- [ ] **B-073** Messfirmware `lpcd_probe` und Messskripte M0 bis M9 vorbereiten #firmware #hardware · M · `docs/egm/ein-aus/design_draft.md`
- [ ] **B-074** E2-1 Firmware: power_fsm und Lauflicht nativ testbar (ohne Vertragsänderung) #firmware · L · `docs/egm/ein-aus/design_draft.md` E2-1
- [ ] **B-076** AW5-W2: echtes Häkchen „Auf Box“ in der Listenansicht, viele Einträge schnell abwählen #ha · M · `abnahme_aw5.md` W2; Chat 02.12.
- [ ] **B-077** A16: Papierkorb-Mitteilung für alle Benutzer sichtbar; `Medien.pruefen()` verliert währenddessen angelegte Serien – Stand prüfen, beheben #ha · M · `stueckliste-und-psp.md` 3.22
- [ ] **B-081** „2 Minuten warten nach einer Änderung“ – woher, und geht es kürzer? Stand prüfen #ha #box · S · Chat 16.11. **Befund 11.12.:** Die 2 Minuten kommen am ehesten aus dem Eingang (Dateien, die HA einsortiert): Ruhezeit 120 s, dazu Stille 30 s und Nachplan 60 s (`homeassistant/custom_components/tobibox/const.py` 84 bis 86, `eingang.py` 813 bis 820; Schutz vor halb kopierten Dateien, Vertrag W 11.1). Uploads vom Handy sind davon ausgenommen (`eingang.py` 816). Bei Zuordnungen und Konfiguration ist die Wartezeit kurz: HA bündelt Bibliotheksänderungen 5 s (`const.py` 521, `auswahl.py` 572), die Box wartet 2 s (`box/src/tobibox/app.py` 134), dann startet der Sync, wenn die Regel ihn erlaubt (Netz, Lader, Akku); sonst holt der Takt es nach (`intervall_s`, Vorgabe 3600 s, `box/src/tobibox/config.py` 109). Neue Folgen in `kopien` bündelt HA 15 min (`const.py` 418, `schneller-start.md` 5.1, P9). **Kürzen laut Design:** Die Eingang-Ruhe ist ein Vertragspunkt (Schutz); kürzer nur mit Vertragsänderung, für Eile gibt es „Jetzt prüfen“ mit `sofort` (nur Administratoren, `websocket_api.py` 765, `ha-oberflaeche.md` 823). Die 5 s und 2 s sind schon kurz. Die 15 min für `kopien` (P9) und die 60 s Abbruchruhe (`app.py` 136, B9) sind Entscheidungen; ändern nur mit Freigabe von Tobias. Nichts geändert.
- [ ] **B-082** Ansage kam auf Englisch („Warum English?“, 04.12.). **Stand (Code-Lesen 11.12.):** Die Box hat keine Sprachausgabe zur Laufzeit; sie spielt nur fertige WAV-Dateien (`box/sounds/` Melodien, `box/sounds/sprache/` gesprochen mit Piper, Stimme `de_DE-thorsten-medium`, alle Texte deutsch in `make_sprache.py` `TOENE`). Einen englischen Pfad gibt es nicht: Der Rückfall ohne `[toene] ordner` ist `box/sounds` bzw. `<stand>/sounds` (`stand.py` `standard_toene`, Melodien ohne Sprache); fehlt der Ordner oder eine Datei, bleibt die Box still (WARNING `ton datei_fehlt`, `sounds.py` `_brauchbar`), sie spricht nie anders. Die Beispielkonfiguration zeigt noch `/opt/tobibox/app/box/sounds/sprache`; `install.sh` kopiert sie nur bei Neuinstallation und schreibt die Zeile im selben Lauf auf `/opt/tobibox/current/sounds/sprache` um (Zeilen 335 bis 363, Tests `test_update.py` 965 bis 974), bei Fremdwert bleibt eine Warnung und ein TODO. Am Abend des 04.12. waren `unbekannt`, `gesperrt`, `fehlt` noch kurze Platzhalter ohne Sprache (Commit 0c2eef4, Piper fehlte am Mac), gesprochen erst am 05.12. (9f1ba51). **Nicht aus dem Code erklärbar.** Wahrscheinlichste Lesart: ein Platzhalter-Ton oder die Piper-Aussprache eines Wortes („Tobi Box“, „Tobie“) klang englisch. **Nächster Schritt:** Beim nächsten Mal Ton und Zeit notieren (Journal `ton`), dann die Datei aus `box/sounds/sprache/` anhören; ohne neuen Fall schließen #box · S · Chat 04.12.
- [ ] **B-220** B-083 Rest: Wechsel A→B→A während eines laufenden Abbruchs (A läuft, B gewünscht, Abbruch beginnt, A kommt zurück): Die Box startet am Ende richtig neu mit A, schickt der alten Ziel-Phase von A aber kurz `ende`/`ersetzt` vor dem neuen `laeuft` (Sitzung sieht für A kurz ein Ende, W1-Rückfall). Festgehalten im Test `test_wechsel_a_b_a_waehrend_des_abbruchs_startet_wieder_a`; beheben: bei Rückkehr zum Ziel der laufenden Anfrage kein `ende` für A, sondern das alte Ziel weiterführen #box · S · `box/src/tobibox/app.py` (`ziele`), `docs/egm/spielen-waehrend-sync/`
- [ ] **B-221** B-083 Rest: Ü3-B6 (kurze Pause nach Folge 1, Ziel-Phase holte noch): Vermutung: Warten am Ende (W1-S4), weil Folge 2 noch fehlte; im Journal der Zeit prüfen, im Code nicht entscheidbar (Beobachtung von Tobias, nicht störend) #box · S · `docs/egm/ohne-ueberraschung/abnahme_ue3.md` Ü3-B6
- [ ] **B-222** B-075 Rest: AW5-B11 (offene Seite „Geräte“ zeigt nach Neustart der Box minutenlang alten Auswahl-Stand). `emit_gebuendelt` ist gehärtet (Test `test_emit_gebuendelt.py`), die eigentliche Ursache blieb offen; nur nachgehen, wenn es wieder auftritt (HA-Protokoll um die Zeit, WebSocket-Ereignisse in den DevTools). Hängt vielleicht mit B-067 zusammen (`online`/`status` bleiben stehen) #ha · S · `docs/egm/auswahl-je-box/abnahme_aw5.md` B11
- [ ] **B-085** install.sh: `noatime` ist schon gebaut (Schritt 3, fstab; 11.12. geprüft). Offen nur Swap später starten oder durch zram ersetzen: braucht Messung am Pi (Startzeit, Speicher bei 512 MB), darum keine Änderung ohne Messwerte #box #hardware · S · `docs/betrieb/pi-installation.md`
- [ ] **B-086** Handbuch: Update per Knopf und Rückfall von Hand ergänzen (nach U4), Goldfisch-Befunde einarbeiten #plan · M · `docs/betrieb/handbuch.md`, `docs/egm/handbuch/review_goldfisch.md`
- [ ] **B-087** Doku-Abgleich: `lautheit.md`, `ha-seite-alltag.md`, `pi-installation.md`, READMEs, `uebergabe.md` (veraltet), alte Stufe-0-Notizen in den Verträgen #plan · S · Rohliste **Stand 11.12. (ed60c44):** Betriebsdateien und `uebergabe.md` korrigiert. **Nachtrag 11.12.:** `homeassistant/README.md` korrigiert (Einspielen über das HA-Terminal von GitHub statt Kopie, Handbuch Abschnitt 3; Unterseiten von Technik, Knopf „Update“ unter Technik › Boxen › Box). `README.md` und `ha-seite-alltag.md` gegen den heutigen Stand geprüft (Suche nach Einspiel-, Update- und Box-Begriffen), kein Befund. `box/README.md` und ein README in `firmware/` gibt es nicht. Offen: Stufe-0-Notizen in den Verträgen (`docs/protocol/`, `docs/data-model.md`), nur mit Freigabe von Tobias.
- [ ] **B-090** HA-Testumgebung: Pins auf 2026.11 nachziehen, sobald das Testpaket erscheint; Testpanel aufräumen #ha · S · `homeassistant/README.md`
- [ ] **B-092** Lautheit: Neu-Tagging fremder Tags (122 Dateien) und Bestandsbau danach Stand prüfen #nas · S · `docs/egm/lautheit/`
- [ ] **B-055** Zähler für Zeigerschreibungen (Schreibbudget) bauen, Methode entschieden (Tobias 11.12., B-015): Zähler in der Box, Tageszahl ins Journal und an HA #box · S · `box-software.md` Schreibbudget

## Hardware (Breadboard, Messen, Gehäuse)

- [ ] **B-234** `STROM_IN` am Leser anschließen und Firmware 1.1.0 (mit `caps` und `LADER`, nicht geflasht) auf den Leser bringen (Rest aus B-070): Teiler 100 kΩ / 150 kΩ von der USB-C-Eingangsspannung an GPIO 15 (vorläufiger Pin laut `design_draft.md` 5.6, am Exemplar prüfen), in `config.h` `#define STROM_IN_PIN 15` eintragen, flashen, an Box 1 Strom ein/aus prüfen (`LADER` im Journal, `idle` nutzt den Wert des Lesers). Vorab ohne Löten möglich: `STROM_IN_SCHEIN_WERT 1` in `config.h` (fester Wert, prüft nur den Box-Weg). **Frage an Tobias:** bleibt GPIO 15 für `STROM_IN`, wenn die Pinbelegung am Exemplar gezählt ist (B-071)? #hardware #firmware · S · `firmware/tobibox-reader/README.md`
- [ ] **B-095** LED-Ring am Pi über SPI0 (GPIO 10/11) und Pegelwandler: angeschlossen und `[led] treiber = "spi"` an Box 1 (11.12., B-065); offen nur Ringstrom messen (Multimeter) #hardware · S · 0131df6; `review.md` Messung 6
- [ ] **B-096** Hauptknopf parallel zu BTN: Spannung der BTN-Leitung messen, Teiler festlegen; HW5-Einstellungen am Gerät bestätigen #hardware · S · `docs/betrieb/pisugar-wecker.md`
- [ ] **B-097** Breadboard 3.2.1 Audiokette: MAX98357A, Overlay, Boot-Pop, Pegel, Kappung; `install.sh --ausgabe i2s` am Pi #hardware · M · PSP 3.2.1, `pi-probelauf.md` 2.4
- [ ] **B-098** Breadboard 3.2.2/3.2.3: Taster, Drehgeber, Prellen #hardware · M · PSP 3.2.3
- [ ] **B-099** Messungen M0 (Reichweite 5 V/3,3 V), M1 (Pad 10), M2 (BAT-Last), M7 (USB ohne VBUS), M8 (Ring-Weiche) → Tor T1, dann Verträge B1–B15 #hardware · L · `docs/egm/ein-aus/design_draft.md` 10.3
- [ ] **B-100** Messungen M3 (Ruhestrom), M4 (LPCD durch den Deckel), M9–M15, M-P1, M-P2 #hardware · L · `ein-aus/design_draft.md` 10.3
- [ ] **B-101** Ein/Aus Schritt 2: E2-0 Verträge, E2-2 Box, E2-3 Hardware-Firmware, E2-4 CUJ-Tests, E2-5 Gesamtprobelauf; PN5180-Firmware-Update-Werkzeug #firmware #box · L · `ein-aus/design_draft.md`
- [ ] **B-102** Deckel-Magnet-Nachtest (stört der Magnet Leser oder LPCD?) #hardware · S · `uebergabe.md`; HW3
- [ ] **B-103** Kopfhörerpfad 3.2.6 (PCM5102A, Buchse, Pegel-Deckel, Störgeräusche); danach Mono-Mischung am Kopfhörer abschalten (HW9) #hardware #box · M · PSP 3.2.6
- [ ] **B-104** Schaltplan und Träger-Platine (Regler, Spannungswächter, Sicherung, PhotoMOS, Lastschalter, Weiche, Teiler) mit Goldfisch-Review #hardware · L · `hardware-pruefung/resolve.md` HW2, HW7
- [ ] **B-105** 5-V-Schiene: Einbruch beim Start mit Ring und Bass, 1000 µF #hardware · S · `review.md` Messung 7
- [ ] **B-106** SuperMini durchmessen (Pads, Ruhestrom, D+ bei Pi aus) #hardware · S · `review.md` Messung 5
- [ ] **B-107** Strom und Laufzeit messen (Test 7) #hardware · M · USB-Tester B-024
- [ ] **B-108** Leser am Pi: Zeiten 3.2–3.6, Karenzzeit 3 s bei USB-Aussetzer, entsperrte Tonies am Pi bestätigen #hardware #firmware · M · `pi-probelauf.md` 3, `reader-v1.md`
- [ ] **B-109** Akku: Dauerlauf, Netzteil, Tiefstand-Warnung; Akku-Schwellen gegen echte Kurve; Lautstärke max_dB und Startlautstärke festlegen #hardware #betrieb · L · `pi-probelauf.md` 4, 8
- [ ] **B-110** Grober Verkabelungsplan der fertigen Box plus 3D-Skizze #hardware · M · Chat 27.11.
- [ ] **B-111** USB-C-Buchse im Boden messen, Maße ins Druckmuster #hardware · M · `ladestation/einkaufsliste_buchse.md`
- [ ] **B-112** Ladesockel: Abzugskraft, Stecktiefe, Kragenprobe, Messungen T1–T8 #hardware · M · `hardware/ladesockel/README.md`
- [ ] **B-113** Hüllrechnung, dann CAD Gehäuse (Antenne höchstens 1 mm Luft, Deckel höchstens 3 mm, Bedienfeld, Diffusor, Kammer, Buchse versenkt) #hardware · L · PSP 4.2
- [ ] **B-114** Gehäuse: Audiokammer, Wärme, Kindersicherheit, Kleinteile sichern, Druck und Iterationen, Sturztest #hardware · L · PSP 4.3–4.7
- [ ] **B-115** Wärme im geschlossenen Gehäuse messen (am Lader, großer Sync) #hardware · M · `review.md` Messung 12
- [ ] **B-116** Löten, Endmontage, Abnahme Box 1, Integrationstests PSP 8 #hardware · L · PSP 3.3, 3.4, 8
- [ ] **B-117** Box 2 bauen (Ladeschutz-Schwelle, Stand einspielen) #hardware · L · PSP 9.1; `abnahme_ls4.md` Schritt 10. **Stand 11.12.:** Pi OS (Bookworm 12.14, armv7l), I²C, pisugar-server, `install.sh` neuer Stand (Releases-Aufbau, 296 s, 32 MB), Leser (vorerst der von Box 1) erkannt und liest, Ladeschutz an (beim Start gesetzt), RTC von Hand gestellt (B-217), Tailscale mit `tag:box`, MQTT-Konto `box2`, `[netz]`/`[mqtt]`/`[sync]` von Box 1 übernommen, in HA eingetragen (Karte da), erster Sync über Hotspot läuft. Heim-WLAN als Profil `heim` (Vorrang 10, nie aufgeben). Lautstärke wie Box 1 (`start`, `max`, `kopfhoerer` 100, Testwerte). Erster Sync fertig, Testkarte spielt (11.12.). Offen: Ladeschutz-Schwelle (LS4 Schritt 10), eigener Leser, Ring
- [ ] **B-118** WLAN-Energiesparen messen (5.6.6) #hardware #betrieb · S · PSP 5.6.6

## Ideen

- [ ] **B-018** Bedienkonzept Kind und Identität je Kind (Aufwachton, Farbe, Startton) – geparkt (Tobias 11.12.) #idee · S · PSP 2.2.4, 2.4
- [ ] **B-011** Wartungsmodus (`leerlauf_abschalten`) in HA anzeigen? Geparkt (Tobias 11.12.); bräuchte Vertragsänderung #box #ha · S · `stueckliste-und-psp.md` Zeile Wartungsmodus 01.12.
- [ ] **B-012** Leser-Rückkanal Box → ESP32 (Poll-Intervall, Neustart) – geparkt (Tobias 11.12.): erst, wenn sich an der Hardware zeigt, dass der Leser hängen bleibt #box #firmware · S · `box-software.md` Offene Fragen
- [ ] **B-120** WLAN hinzufügen nur mit Handy und Box (eigenes Einrichtungs-WLAN nach Tastenfolge oder über den Handy-Hotspot; Bedienung ohne Bildschirm, Schutz, Passwörter nur auf der Box) #idee · L · Tobias 10.12.
- [ ] **B-121** Box meldet Temperatur an HA und schiebt den Sync bei Hitze auf #idee · M · Chat 02.12.
- [ ] **B-122** Playlists (Stufe C) #idee #ha · L · `ha-oberflaeche.md` 13
- [ ] **B-123** Empfehlungen auf der Startseite (z. B. lange nicht gehört) #idee #ha · S · `ha-oberflaeche.md`
- [ ] **B-124** Gehört je Tobie statt je Box #idee #ha · M · `ha-ui/resolve.md` Frage 9
- [ ] **B-125** Display an der Box #idee · M · `ha-oberflaeche.md`
- [ ] **B-126** Box-Kopie auch für FLAC/m4a #idee · M · `schneller-start.md` HA15
- [ ] **B-127** Fehlercodes in der Status-Karte zeigen #idee #ha · S · `ein-aus/design_draft.md` G14
- [ ] **B-128** Update vormerken „beim nächsten Andocken“ #idee #update · S · `ladestation/software_folgen.md` S6
- [ ] **B-129** Light-Sleep im Bereit-Zustand #idee · S · `ein-aus/resolve.md` R2
- [ ] **B-130** Karten: Motive, Druck, Laminierung, Sonderkarten, Aufbewahrung #idee · M · PSP 7.3–7.5
- [ ] **B-131** Bibliothek aufbauen, Oma-Karte über Sync-Ordner #idee #nas · S · PSP 7.1, 7.4.2
- [ ] **B-132** Betrieb später: Image klonen, Einführung bei den Kindern, SD-Backup, Akkutausch, Ersatzteile #idee #betrieb · M · PSP 6.5, 9
- [ ] **B-133** Projektsteuerung: Phasenplan, Aufbau- und Wartungsanleitung mit Fotos, Risikoliste #idee #plan · M · PSP 1.1–1.4

## Erledigt (seit 10.12.)

- [x] **B-071** Plan auf Rev. 3.24 nachgezogen (11.12.): Laufzeit (`stueckliste-und-psp.md` 1.5) rechnerisch neu, mit 80-%-Ladeschutz 6 bis 7 h Wiedergabe, mit LED-Ring beim Hören 4 bis 5 h (Annahmen in 1.5, ungemessen); Preise 1.1 bis 1.3 aus `bestellliste-charge1.md` und Stücklisten (Box 199 €, gesamt 536 € Richtwert ohne offene Ladestation; gestrichene Teile raus); Messung 3.1.3 nur Stand vermerkt: am Pi ist nichts gemessen, offen sind Strom und Laufzeit (B-107). `psp-baum.html` angeglichen
- [x] **B-070** Firmware 1.1.0: `HELLO` mit `caps=strom` und `LADER in=0|1` (Entprellung hoch 200 ms, weg 1000 ms; LADER nach jedem HELLO und PING vor der Figur, bei unfertigem Pegel verzögert), Referenz-Parser und Beispieldatei-Tests ohne Überspringen, neue Tests `test_strom`; Quelle `STROM_IN_PIN` oder Schein-Quelle `STROM_IN_SCHEIN_WERT` in `config.h`, ohne beide wie 1.0 (kein `caps`). Vertrag unverändert, keine Lücke gefunden. **Nicht geflasht;** Hardware und Flashen: B-234 · 9912de3
- [x] **B-091** Firmware-Altlasten angesehen: `tonie_test` bleibt laut `box-software.md` unverändert als Referenz (USB-Tastatur per `OUTPUT_AS_KEYBOARD 0` aus, stört nichts); HEARTBEAT „später“ war nur ein missverständlicher Kommentar in `protocol.h`, jetzt „nach HEARTBEAT_INTERVAL_MS“. Kein Vertrag berührt · 9912de3
- [x] **B-089** Ladestations-Entwurf auf Rev. 6 (11.12.): Auflage, Buchsen-Platine, Stecktiefe, A1/T1 und Abschnitt 6 bereinigt, T11 Wärme; Offenes in Abschnitt 9, README angeglichen. Code (SCAD auf Rev. 6) steht noch aus · b1892f7
- [x] **B-049** HA eingespielt auf den Stand der Marke `box-v0.2.0` (ad7d274) und neu gestartet (11.12., 20:31 bis 20:34, Ja von Tobias; über das HA-Terminal von GitHub, Sicherung `2026-12-11_2031.tgz`). Log ohne Fehler der Integration. Box 2 verbunden (Netz: home, das Profil `heim` greift), Detailseite zeigt „Version 0.0.0 (49983c5), Verfügbar: 0.2.0“ und den Knopf „Aktualisieren“. Damit sind B-066, B-067, B-068, B-079, U3 und CP2-10/CR10 in HA · ad7d274
- [x] **B-001** Erste Marke `box-v0.2.0` gesetzt und gepusht (11.12., Freigabe Tobias), auf ad7d274; CI Box grün (Box-Code seit 69b1ffe unverändert), CI Home Assistant grün. Schutzregel „Box-Marken schützen“ aktiv · ad7d274
- [x] **B-218** Mit B-001 geschlossen: neue Stände heißen jetzt `0.2.0-<Abstand>-g<Commit>`, an der Marke selbst `0.2.0`.
- [x] **B-067** HA führt `online` jetzt mit Wächter: HA merkt je Box die Zeit der letzten Nachricht (`online`, `status`, `event`, `unknown`, `ui`; Uhr von HA, damit Tests sie vorstellen können; gespeicherte, beim Abonnieren zugestellte Nachrichten zählen nicht, außer dem gespeicherten `online` = online: es beginnt die Frist). Alle 30 s prüft `MqttSchicht._waechter`: länger als 660 s (2 x `STATUS_ALLE_S` 300 s + 60 s Reserve, `BOX_STILLE_OFFLINE_S`) ohne Nachricht → `online` = `False`, einmal INFO mit den Sekunden. Danach gilt die Box wieder als online, sobald `online` = online kommt oder ein neuer `status` (Lebenszeichen); ein ausdrückliches `offline` (Will) hebt ein `status` allein nicht auf. Reißt HAs Broker-Verbindung ab (`_on_verbindung` mit `False`), steht `online` bei allen Boxen auf `None` („noch nie gemeldet“ in der Oberfläche, Seite unverändert: `texte.js` und Geräte-Karte kennen `null` und `false` schon). Keine Vertragsänderung. Tests: 12 neue in `test_mqtt.py`. **Nicht eingespielt.** Beim Einspielen prüfen: Box 1 aus (Strom weg), 11 Minuten warten, HA zeigt „offline“ #ha · S
- [x] **B-015** Entscheidung Tobias 11.12.: Schreibbudget misst ein Zähler in der Box (Bau B-055).
- [x] **B-007** Schon entschieden: R8 bis R11 (Tobias 10.11., `docs/egm/ein-aus/resolve.md` 3a), E10 und E13 von der Projektleitung wie Rev. 2, E3 durch den Ladeschutz überholt (Akku hält bei etwa 80 %). Geschlossen 11.12.
- [x] **B-010** Schon entschieden: T5 (Tobias 19.11., `docs/designs/online-suche.md` Abschnitt Eingabe), gebaut in `online_ki.py`. Geschlossen 11.12.
- [x] **B-231** Entscheidung Tobias 11.12.: so lassen, neutrale Beschriftung „von Hand gesetzt oder zurückgenommen“, keine Vertragsänderung.
- [x] **B-080** Entscheidung Tobias 11.12.: so lassen; zurück über die Zurück-Taste der Seite (Befund B-232).
- [x] **B-232** Mit B-080 geschlossen (Tobias 11.12.).
- [x] **B-016** Entscheidung Tobias 11.12.: Kommt während eines Hörspiels über die Klinke ein Ton, pausiert die Box das Hörspiel kurz und spielt danach weiter (Bau: B-223).
- [x] **B-072** `CLAUDE.md` „Aktueller Stand“ nachgezogen: Box-Update angenommen (10.12.), U1 bis U3 gebaut, U4 offen; Start mit Polster am 11.12. auf Box 1; Hinweis, dass das Backlog die einzige Quelle für Offenes ist · ed60c44
- [x] **B-088** Überholte EGM-Dateien gekennzeichnet: `start-am-lader` (Entwurf), Ladestation-Einkaufslisten (2), Vertragsentwurf-Kopien `altersfilter` und `online-suche`; nichts gelöscht · ed60c44
- [x] **B-066** Box-Karte (Technik › Boxen) zeigt während eines Syncs „Sync läuft, N %“ aus `status.sync.prozent` (0–100, Vertrag mqtt-v1 3.3); ohne Zahl „Sync läuft“, sonst wie bisher „Sync: ok“. `syncText` in `tobibox-panel.js`, 2 neue Tests. Nicht eingespielt · 52e1994
- [x] **B-068** Größe der Folge in MB in der Folgenzeile der Serienseite („2:19 · 14 Kapitel · 48 MB“, aus `groesse_bytes` des Folge-Objekts, mind. 1 MB). Kein Vertragsfeld neu. 1 neuer Test. Nicht eingespielt · 52e1994
- [x] **B-079** (Teil) Blatt „Was soll übernommen werden?“: Beschriftung „von Hand gesetzt oder zurückgenommen“; Menü „Das stimmt nicht“ bietet Administratoren „Online suchen“; Direktlink `/tobibox/serie/<id>` (auch `/tobibox/tobie/…`, `/tobibox/technik/…`) öffnet die Seite statt der Startseite (`pfadZuHash`). Rest siehe B-230, B-231. 3 neue Tests, `docs/betrieb/online-suche.md` angeglichen. Nicht eingespielt · 52e1994
- [x] **B-069** Ü3-B12 „pausiert bei „““ ohne Serie: behoben in d14b3dd (Satz `pausiert_ohne_serie`, Test `texte.test.mjs` „pausiert ohne Serie“, 37 grün); `pausiert` ohne Serie ist gewollt (Stillsein, Neustart mit liegendem Tobie) (11.12.)
- [x] **B-075** AW5-Reste geprüft (11.12.): B3 „nur Folge“ nur bei Teilzielen (1e82504, Test `test_auswahl.py` 1069); B4 Geschwister-Folgen als INFO `folge_weggelassen` statt WARNING (1e82504, `library.py`, Test `test_library.py`); B6 INFO `aufraeumen behalten` mit Grund (1e82504, Test `test_sync_auswahl.py` 433); B9 Abbruch nach 60 s Ruhe, am Pi bestätigt (5b4b8a9, eb7cf85, `abnahme_aw5.md` Schritt 11); B11 gehärtet, Ursache offen → B-222
- [x] **B-083** Rohliste geprüft (11.12.): W1-B1 `tobibox status` ohne Pfad behoben und am Pi bestätigt (`abnahme_ue3.md` Schritt 1, 05.12.); Vorladen nur bei Absicht (A-Rest 16.11., jsdom-Prüfung `audio-doppelt`); Hörkopie ERROR bei HTTPS-Abbruch: `audio.py` macht daraus still ein `ConnectionResetError` (47a7bd4, Tests `test_audio.py` 498 bis 549); Auto-Sync nach Einsortieren: jedes `serien_geaendert` rechnet die Auswahl neu (`hub.py` 394 bis 396), eine neue Revision startet `auswahl_neu` (Design `auswahl-je-box.md` 130, 342); offen: A→B→A → B-220, Ü3-B6 → B-221
- [x] **B-213** `stuecke_zaehlen MUSTER` trifft jetzt auch den Namen der Folge hinter `.box/`; `find` läuft nur noch in den `.box`-Ordnern (höchstens 3 Ebenen unter den Medien), nicht über alle Medien; Test `box/tests/deploy/test_test_helfer.py` (5 Fälle) · 665b246
- [x] **B-078** `test_tags_ogg_stehen_im_strom` wird übersprungen, wenn `ffmpeg` keinen `libvorbis`-Encoder hat (`braucht_libvorbis` in `homeassistant/tests/conftest.py`, Grund steht im Skip) · 665b246
- [x] **B-084** Trockenlauf-Test `install.sh --ausgabe i2s` (Schalter, Overlay in `config.txt` setzen, wiederholbar, Klinke nimmt es zurück) und Beispielkonfiguration gegen den Pinplan (Ring SPI0, GPIO 10/11 laut `ring-und-hauptknopf.md`): `box/tests/deploy/test_install_i2s.py` (12 Fälle). Echter Lauf von `install.sh` bleibt am Pi · 665b246
- [x] **B-217** Box stellt die PiSugar-RTC selbst: sobald die Zeit über NTP sicher ist, vergleicht sie die RTC mit der Systemzeit und schickt bei mehr als 5 s Abweichung (oder unbrauchbarer RTC) `rtc_pi2rtc`; höchstens einmal je Start, Fehler nur WARNING, Notbremse `[strom] rtc_stellen`; Log `power rtc gestellt`. 13 neue Tests. Am Pi noch zu bestätigen (nächster Start, `journalctl | grep "power rtc"`) · ec9033e · power.py
- [x] **B-216** Strom-Abfrage am PiSugar alle 2 s statt 10 s (Ring-Anzeige beim An-/Abstecken schneller; Tobias 11.12.) · power.py
- [x] **B-215** Ring-Grün reines Grün (0, 255, 0) statt (0, 255, 70), am Ring von Box 1 ausprobiert und gewählt (Tobias 11.12.) · led.py
- [x] **B-063** Ring/HW5 am Pi bestätigt (11.12., Box 1): SPI geöffnet 1 MHz, Lauflicht, grün atmend, Glühen nach 10 s · `docs/betrieb/ring-und-hauptknopf.md`
- [x] **B-209** Vertragsnachträge Update (Tobias 11.12.): `stand` (7.3), `wachter_ausgefallen`, `uptime_s` = System-Uptime, `boxen/list` fragt GitHub nur mit `update_pruefen` (CU3-7), Fehler `update_laeuft` (CU3-8), Marken ohne führende Nullen (CU3-9) · bb7e51e
- [x] **B-207** „Aktualisiert auf X“ bleibt bis zum nächsten Update: `aktualisiert_auf` und `aktualisiert_am` in `update_stand` (Tobias 11.12.) · bb7e51e
- [x] **B-008** core-interface Punkte 19, 20, 24 bestätigt wie gebaut (500 MB, Netz ok nur mit Broker, Position 0,1 s, MPD-Frist, Zurück im ersten Track) (Tobias 11.12.) · `docs/protocol/core-interface.md`
- [x] **B-017** Akku-Dauerlauf: eine lange Folge in Schleife (Tobias 11.12.) · `pi-probelauf.md` 4.2
- [x] **B-002** Auto-Power-On am PiSugar: **an** lassen, wie gebaut (Tobias 11.12.)
- [x] **B-006** Sync über den Hotspot: **lassen**, keine Router-Freigabe; Testtag 11.12. schnell (132 MB in gut 3 min) (Tobias 11.12.)
- [x] **B-009** Lücke ohne Netz, kein vorhandener Track mehr dahinter: **so lassen**, Box bleibt still an der Lücke und spielt mit Netz weiter (Tobias 11.12.)
- [x] **B-003** P4-B2 Sync-Abbruch beim Auflegen: entschieden **lassen** (Tobias 11.12.; T2: Abbruch 0,4 s, Start 4,3 s) · `testtag_11-12.md`
- [x] **B-040** Testtag: T0 Stand 511b192 (11.12.) · `testtag_11-12.md`
- [x] **B-041** Testtag: T1 bestanden, 1,2 s (11.12.) · `testtag_11-12.md`
- [x] **B-042** Testtag: T2 bestanden, 4,3 s bei halber Kopie (11.12.) · `testtag_11-12.md`
- [x] **B-043** Testtag: T3 bestanden, leises Stocken → B-212 (11.12.) · `testtag_11-12.md`
- [x] **B-210** WLAN-Wächter: Box bleibt nach `no-secrets` nie mehr für immer offline; nach Hotspot-Neustart von selbst zurück (bestätigt 11.12. 10:09 und 10:24, Handeinbau auf Box 1) · 99401a0
- [x] **B-208** Nur ein Rückfall sperrt eine Version (Vertrag a77dc2b, Box 758b8e7, HA 8ab7e5f) · 8ab7e5f
- [x] **B-200** FF-B1 entschieden: bleibt wie heute (Tobias 10.12.) · 5fb0781
- [x] **B-201** CP2-10 und CR10-1 bis CR10-6 (Box-Kopie ohne Serien-Sperre) gebaut, HA-Tests 2890 grün · a50a204
- [x] **B-202** Update: Design angenommen (Rev. 3), Verträge U0 · 99a18e7
- [x] **B-203** APA102-Treiber über SPI0 und HW5 PiSugar-Einstellungen beim Start · 0131df6
- [x] **B-204** P4-B1 sofort neu verbinden nach Netzwechsel, Review-Befunde behoben · 9681b12
- [x] **B-205** P4-B5c stilles Warten wird geweckt · 363b340
- [x] **B-206** P4-B3 Rückkehr ins Heim-WLAN: kein Fehler (Testmethode) · `abnahme_p4.md`
