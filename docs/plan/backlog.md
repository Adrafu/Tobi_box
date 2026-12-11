---
kanban-plugin: basic
---

## Tobias: entscheiden

- [ ] **B-001** Erste Marke `box-v0.2.0` freigeben, sobald U1 bis U3 gebaut und getestet sind #box #update · S · `docs/designs/box-update.md` 2
- [ ] **B-002** Auto-Power-On am PiSugar: an (Plan 3.18 R8, so gebaut) oder aus? Umschaltbar über `[strom] auto_power_on` #box #hardware · S · Commit 0131df6; Messung M9
- [ ] **B-003** P4-B2: Abbruch des Syncs `konfig_neu` kostet 3,7 s vor dem Ziel-Sync – bauen oder lassen? #box · S · `docs/egm/start-polster/abnahme_p4.md`
- [ ] **B-004** Töne: Platzhalter anhören, Liste und Klang festlegen (Melodie `luecke`, Ton `lader`, ggf. eigene Aufnahmen) #box · M · `docs/betrieb/toene-liste.md`, `box-software.md` Offene Fragen
- [ ] **B-005** Lautheit: sollen künftige Dateien mit fremden Lautheits-Tags neu getaggt werden? #nas · S · `docs/egm/lautheit/design_draft.md` (Offen)
- [ ] **B-006** Sync über den Hotspot langsam (Tailscale über fernes Relais): direkter Weg per Freigabe am Heim-Router? #nas · S · `docs/egm/auswahl-je-box/abnahme_aw5.md` B2
- [ ] **B-007** Ein/Aus: PL-Vorschläge E3, E4, E9, E10, E13, E14 bestätigen (Akku am Sockel, Neustart am Sockel, 10-min-Frist, 120-s-Abschaltung, Startziel, Frühton) #firmware #box · S · `docs/egm/ein-aus/resolve.md`
- [ ] **B-008** Vertragsfragen core-interface Punkte 19, 20, 24 (Speicher-Mindestfrei 500 MB, Position abgerundet, Zurück in den ersten 3 s) – Stand prüfen, sonst bestätigen #box · S · `docs/protocol/core-interface.md` Offene Punkte
- [ ] **B-009** Lücke im Design: hinter einem fehlenden Track liegt kein vorhandener mehr (Box bleibt bei Lücke L1) – so lassen? #box · S · `box/src/tobibox/session.py` (Kommentar „offen“)
- [ ] **B-010** Online-Suche: zusätzliche Felder in der Claude-Eingabe (einzeltitel, folgen_gesamt, folgen_gezeigt) in den Vertrag aufnehmen? #ha · S · `stueckliste-und-psp.md` Zeile OS
- [ ] **B-011** Wartungsmodus (`leerlauf_abschalten`) in HA anzeigen? Bräuchte Vertragsänderung #box #ha · S · `stueckliste-und-psp.md` Zeile Wartungsmodus 01.12.
- [ ] **B-012** Leser-Rückkanal Box → ESP32 (Poll-Intervall, Neustart) – brauchen wir ihn? #box #firmware · S · `box-software.md` Offene Fragen
- [ ] **B-013** Taster gefallen nicht: Modell und Farben auswählen #hardware · S · Chat 25.11.; `bestellliste-charge1.md`
- [ ] **B-014** Kopfhörer-Modell für die Pegelmessung festlegen #hardware · S · `docs/egm/hardware-pruefung/review.md` Frage 10
- [ ] **B-015** Schreibbudget (höchstens 320 Zeigerschreibungen je Tag): Messmethode festlegen; danach Zähler bauen (B-055) #box · S · `docs/betrieb/pi-probelauf.md` 7.1
- [ ] **B-016** Pi-Probelauf 2.3: Soll für „Hörspiel und Ton gleichzeitig“ festlegen #box · S · `docs/betrieb/pi-probelauf.md` 2.3
- [ ] **B-017** Akku-Dauerlauf: was läuft „in Schleife“ (eine lange Folge oder Neustart je Folge)? #box · S · `docs/betrieb/pi-probelauf.md` 4.2
- [ ] **B-018** Bedienkonzept Kind und Identität je Kind (Aufwachton, Farbe, Startton) – noch gewünscht? #idee · S · PSP 2.2.4, 2.4

- [ ] **B-207** Update in HA: „Aktualisiert auf X“ dauerhaft zeigen? Braucht ein neues Feld `aktualisiert_auf` im Vertrag (heute nur, solange die Seite offen war) #ha #update · S · Bericht U3

- [ ] **B-209** Kleine Vertragsnachträge zum Update (Ja nötig): neuer Prüfpunkt `stand` (läuft die erwartete Version?) in `data-model.md` 7.3; neuer Fehlercode `wachter_ausgefallen` (Dienst-Notbremse, wenn der Wächter ausfällt); Klartext zu `uptime_s` (CU1-13); CU3-7 bis 10 (HA-Kleinigkeiten mit Vertragsbezug) #update · S · `docs/egm/update/review_code_u1.md`, `review_code_u3.md`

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

- [ ] **B-040** Testtag T0: Box auf festen Stand `511b192` bringen (nicht den neuesten: U2-Umstieg erst nach Review), Helfer laden #box · S · `docs/egm/start-polster/testtag_11-12.md`
- [ ] **B-041** Testtag T1 (P4-B1): nach Netzwechsel sofort mit HA verbunden, Soll höchstens etwa 5 s #box · S · `testtag_11-12.md` T1
- [ ] **B-042** Testtag T2 (P4-B5): halbe Kopie spielt von selbst weiter (B5c); Startzeit messen, Ursache B5a/b finden, Ziel unter 30 s #box · M · `testtag_11-12.md` T2, `analyse_p4_b4_b5.md`
- [ ] **B-043** Testtag T3 (S3 Schritt 7): Übergänge in Box-Kopien anhören #box · S · `testtag_11-12.md` T3
- [ ] **B-044** Testtag T4 (S3 Schritt 10): Original ersetzen, HA baut neu #box #ha · S · `testtag_11-12.md` T4
- [ ] **B-045** P4-B3 gegenprüfen: Rückkehr ins Heim-WLAN von selbst (zweimal beobachtet, dass es nicht klappte) #box · S · Chat 10.12.; `abnahme_p4.md`
- [ ] **B-046** F3b: Dauer des Bestandsbaus der Box-Kopien am Ende des Laufs nachprüfen #ha · S · `abnahme_p4.md` Schritt 11
- [ ] **B-047** F-U1: an Box 1 messen, wie lange und wie groß ein Stand wird (Klon, pip, RAM-Spitze) #box #update · M · `box-update.md` 9
- [ ] **B-048** U4: Abnahme Box-Update an Box 1 (Umstieg, Update, kaputte Marke, kill -9, Strom weg, Netz weg, Ablehnungen) #box #ha #update · L · `box-update.md` 10
- [ ] **B-049** HA einspielen: Stand mit CP2-10 und CR10 (a50a204) und HA-Neustart mit deinem Ja #ha · S · `docs/egm/start-polster/review_code_cp2_10.md`
- [ ] **B-050** LS4 Schritt 9: „M1 von unten“ – Box ohne Strom auf etwa 60 % entladen, Schwelle bei etwa 80 % prüfen #box · M · `docs/egm/akku-grenze/abnahme_ls4.md`
- [ ] **B-051** P1A-B1: fast gleicher Ordnername „Ostwind“ auf dem NAS ansehen #nas · S · `docs/egm/start-polster/abnahme_p1a.md`
- [ ] **B-052** Online-Suche: Arten über „bitte ansehen“ durchsehen (Stichprobe 2 von 10 falsch) #ha · M · `docs/egm/online-suche/resolve.md` Runde 9
- [ ] **B-053** Seite in Safari am Mac prüfen (Formate), Upload 2 GiB vom Mac #ha · S · `docs/plan/messungen-ha-testpanel.md`
- [ ] **B-054** Mosquitto-Zugriffsliste am Broker einrichten (AW5-B1); Vorlagen liegen im Repo #ha #betrieb · M · `homeassistant/mosquitto/`, `docs/betrieb/mqtt-konten.md`
- [ ] **B-056** Tailscale-Zugriffsliste absichern (heute erreicht jedes Gerät alles; NAS-Konto nur lesend, Schlüssel je Box) #betrieb #nas · M · `deploy/tailscale/`, `docs/betrieb/tailscale-nas.md`
- [ ] **B-057** Pi-Probelauf ohne neue Hardware: 1.1 Startzeit, 1.2 Frühton, 5.1 Speicher, 5.3 journald, 6.1 Stromausfall, Herunterfahren-Befehl bestätigen #betrieb · M · `docs/betrieb/pi-probelauf.md`
- [ ] **B-058** Nach dem Einbau in die echte Box: Testwerte zurücknehmen (Lautstärke start/max/kopfhoerer, `leerlauf_abschalten`) #betrieb · S · `abnahme_aw5.md` Aufräumen

## In Arbeit (Claude)

- [ ] **B-060** U1 gebaut (4539848), Review-Befunde CU1-1 bis 12 behoben (594ab12), CU2-7 und CR-R6 mit; offen CU1-13 (Vertragstext) → B-209 #box #update · L · `docs/egm/update/review_code_u1.md`
- [ ] **B-061** U2 gebaut (a28281b), Review 20 Befunde (keiner hoch), behoben 50efd12; offen CU2-3 (= B-208), CU2-7 (nach U1), CU2-14 (Vertrag: Ordner root-eigen), CU2-20 Rest (Handbuch, Probelauf nachziehen). Dann Umstieg an Box 1 mit Tobias #update · L · `docs/egm/update/review_code_u2.md`
- [ ] **B-062** U3 gebaut (ee593c5), Review-Befunde behoben (99a8709, CU3-3 8ab7e5f); CU3-7 bis 10 brauchen Vertrag → B-209 #ha #update · L · `docs/egm/update/review_code_u3.md`
- [ ] **B-063** Ring/HW5: alle Befunde behoben (7a30995, CR-R6 594ab12); am Pi mit B-065 bestätigen #box · S · `docs/egm/hardware-pruefung/review_code_ring_hw5.md`
- [ ] **B-064** Code-Reviews U1, U2, U3 fertig und behoben bis auf Vertragsfragen (B-209) #update · M · –
- [ ] **B-065** Anleitung Ring und Hauptknopf geschrieben (`docs/betrieb/ring-und-hauptknopf.md`); mit Tobias durchgehen #hardware · S · `docs/betrieb/ring-und-hauptknopf.md`

## Bereit (Claude kann bauen oder aufräumen)

- [ ] **B-213** Test-Helfer: `stuecke_zaehlen MUSTER` findet nur den Serienordner (`*MUSTER*/.box/*`), nicht den Namen der Folge; Muster auch hinter `.box/` zulassen und `find` nicht über alle Medien alle 2 s laufen lassen (11.12., T2) #box #test · S · `box/tools/test_helfer.sh`
- [ ] **B-212** T3-B1: Am Abschnitts-Schnitt einer Box-Kopie (Madagascar, Stück 1→2) ein ganz leises Stocken, keine Lücke. Prüfen, ob es am Schnitt (MP3-Rahmen, Encoder-Verzögerung) oder an MPD liegt; mit `tracks`-Schnitten vergleichen (dort sauber) #box #ha · S · `docs/egm/start-polster/testtag_11-12.md`
- [ ] **B-211** iPhone-Hotspot lässt die Box nach einer Trennung von mehr als einigen Sekunden nicht mehr herein (eingebucht, keine WPA-Anmeldung), bis der Hotspot neu startet. Ausgeschlossen 11.12.: Stromsparen, Treiber-Schalter `feature_disable=0x82000`, zufällige MAC, der Mac. Risiko fürs Auto (Tunnel). Weiter: Gegenprobe mit Android-Hotspot und anderem iPhone; iOS-Version notieren; ggf. Hinweis für Eltern #box #betrieb · M · `docs/egm/start-polster/testtag_11-12.md`
- [ ] **B-066** S3-B12: Seite Technik zeigt „Sync läuft, N %“ statt „Sync: ok“ (auch für unterwegs am iPhone) #ha · S · `docs/egm/schneller-start/abnahme_s3.md`
- [ ] **B-067** HA zeigt „online“, obwohl die Box nicht erreichbar ist – Ursache suchen #ha · S · Chat 10.12.
- [ ] **B-068** Größe der Folge (MB) in HA zeigen #ha · S · Chat 07.12.
- [ ] **B-069** Ü3-B12: „pausiert bei „““ ohne Serie – Stand prüfen, sonst beheben #ha · S · `docs/egm/ohne-ueberraschung/abnahme_ue3.md`
- [ ] **B-070** Firmware: HELLO mit `caps` und `LADER` senden (Box-Seite fertig; Vorarbeit mit Schein-Quelle) #firmware · M · `docs/egm/ein-aus/design_draft.md` E1-6
- [ ] **B-071** Plan nachziehen auf Rev. 3.24: Stand ab 02.12., HW1–HW9, Pinplan (Ring auf SPI0 GPIO 10/11, RC522 streichen), Stückliste (Entfallenes streichen), Laufzeit, Preis; `psp-baum.html` ebenso #plan · M · `stand_software_vor_hardware_10-12.md` A15
- [ ] **B-072** `CLAUDE.md` „Aktueller Stand“ nachziehen (Box-Update angenommen, Start mit Polster eingespielt, Backlog als Quelle) #plan · S · `CLAUDE.md`
- [ ] **B-073** Messfirmware `lpcd_probe` und Messskripte M0 bis M9 vorbereiten #firmware #hardware · M · `docs/egm/ein-aus/design_draft.md`
- [ ] **B-074** E2-1 Firmware: power_fsm und Lauflicht nativ testbar (ohne Vertragsänderung) #firmware · L · `docs/egm/ein-aus/design_draft.md` E2-1
- [ ] **B-075** AW5-Reste Stand prüfen und beheben: B3 Plakette, B4 Warnungen je Geschwister-Folge, B6 INFO-Zeile, B9, B11 alter Auswahl-Stand nach Neustart #ha #box · S · `docs/egm/auswahl-je-box/abnahme_aw5.md`
- [ ] **B-076** AW5-W2: echtes Häkchen „Auf Box“ in der Listenansicht, viele Einträge schnell abwählen #ha · M · `abnahme_aw5.md` W2; Chat 02.12.
- [ ] **B-077** A16: Papierkorb-Mitteilung für alle Benutzer sichtbar; `Medien.pruefen()` verliert währenddessen angelegte Serien – Stand prüfen, beheben #ha · M · `stueckliste-und-psp.md` 3.22
- [ ] **B-078** Test `test_tags_ogg_stehen_im_strom` überspringen, wenn ffmpeg ohne libvorbis #ha · S · –
- [ ] **B-079** Online-Suche Kleinigkeiten (Beschriftung „von Hand gesetzt“, Menü ohne „Online suchen“, Direktlink, kurz altes Bild, Beschreibung nach Cover-Übernahme weg) #ha · S · `docs/egm/online-suche/resolve.md` 283–295
- [ ] **B-080** Wischen „zurück“ öffnet in HA die Seitenleiste #ha · S · Chat 16.11.
- [ ] **B-081** „2 Minuten warten nach einer Änderung“ – woher, und geht es kürzer? Stand prüfen #ha #box · S · Chat 16.11.
- [ ] **B-082** Ansage kam auf Englisch („Warum English?“) – Ursache prüfen #box · S · Chat 04.12.
- [ ] **B-083** Stand prüfen und schließen, falls erledigt: W1-B1 (`tobibox status` Pfad), Ü3-B6 (Pause nach Folge 1), Wechsel A→B→A, Vorladen beim Scrollen, Hörkopie ERROR bei HTTPS-Abbruch, Auto-Sync nach Einsortieren #box #ha · S · Rohliste
- [ ] **B-084** Trockenlauf-Test `install.sh --ausgabe i2s` und Test Beispielkonfiguration gegen Pinplan #box · S · `stand_software_vor_hardware_10-12.md` B
- [ ] **B-085** install.sh: noatime, Swap später oder zram – Stand prüfen #box · S · `docs/betrieb/pi-installation.md`
- [ ] **B-086** Handbuch: Update per Knopf und Rückfall von Hand ergänzen (nach U4), Goldfisch-Befunde einarbeiten #plan · M · `docs/betrieb/handbuch.md`, `docs/egm/handbuch/review_goldfisch.md`
- [ ] **B-087** Doku-Abgleich: `lautheit.md`, `ha-seite-alltag.md`, `pi-installation.md`, READMEs, `uebergabe.md` (veraltet), alte Stufe-0-Notizen in den Verträgen #plan · S · Rohliste
- [ ] **B-088** Alte EGM-Ordner als überholt kennzeichnen (start-am-lader, ladestation Einkaufslisten, Vertragsentwürfe-Kopien) #plan · S · Rohliste
- [ ] **B-089** Ladestations-Entwurf auf Rev. 6 bringen (H26, Buchsen-Platine, Stecktiefe, Auflage) #hardware #plan · M · `hardware-pruefung/resolve.md` P-HW6
- [ ] **B-090** HA-Testumgebung: Pins auf 2026.11 nachziehen, sobald das Testpaket erscheint; Testpanel aufräumen #ha · S · `homeassistant/README.md`
- [ ] **B-091** Firmware-Altlasten: `tonie_test` USB-Tastatur, HEARTBEAT „später“ #firmware · S · `firmware/`
- [ ] **B-092** Lautheit: Neu-Tagging fremder Tags (122 Dateien) und Bestandsbau danach Stand prüfen #nas · S · `docs/egm/lautheit/`
- [ ] **B-055** Zähler für Zeigerschreibungen (Schreibbudget) bauen, sobald die Methode feststeht (B-015) #box · S · `box-software.md` Schreibbudget

## Hardware (Breadboard, Messen, Gehäuse)

- [ ] **B-095** LED-Ring am Pi über SPI0 (GPIO 10/11) und Pegelwandler anschließen, `[led] treiber = "spi"`, Ringstrom messen #hardware · S · 0131df6; `review.md` Messung 6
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
- [ ] **B-117** Box 2 bauen (Ladeschutz-Schwelle, Stand einspielen) #hardware · L · PSP 9.1; `abnahme_ls4.md` Schritt 10
- [ ] **B-118** WLAN-Energiesparen messen (5.6.6) #hardware #betrieb · S · PSP 5.6.6

## Ideen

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

- [x] **B-210** WLAN-Wächter: Box bleibt nach `no-secrets` nie mehr für immer offline; nach Hotspot-Neustart von selbst zurück (bestätigt 11.12. 10:09 und 10:24, Handeinbau auf Box 1) · 99401a0
- [x] **B-208** Nur ein Rückfall sperrt eine Version (Vertrag a77dc2b, Box 758b8e7, HA 8ab7e5f) · 8ab7e5f
- [x] **B-200** FF-B1 entschieden: bleibt wie heute (Tobias 10.12.) · 5fb0781
- [x] **B-201** CP2-10 und CR10-1 bis CR10-6 (Box-Kopie ohne Serien-Sperre) gebaut, HA-Tests 2890 grün · a50a204
- [x] **B-202** Update: Design angenommen (Rev. 3), Verträge U0 · 99a18e7
- [x] **B-203** APA102-Treiber über SPI0 und HW5 PiSugar-Einstellungen beim Start · 0131df6
- [x] **B-204** P4-B1 sofort neu verbinden nach Netzwechsel, Review-Befunde behoben · 9681b12
- [x] **B-205** P4-B5c stilles Warten wird geweckt · 363b340
- [x] **B-206** P4-B3 Rückkehr ins Heim-WLAN: kein Fehler (Testmethode) · `abnahme_p4.md`
