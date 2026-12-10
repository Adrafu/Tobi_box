# Stand Software vor Hardware (10.12.2026)

Zweck: Prüfen, ob die Regel „Hardware erst erweitern, wenn alle Software-Themen nur noch an fehlender Hardware hängen“ schon greift. Nur gelesen, nichts geändert. Größen (klein, mittel, groß) sind Schätzungen der Auswertung, nicht Beschlüsse.

Quellen: `docs/plan/stueckliste-und-psp.md`, `docs/plan/psp-baum.html`, `CLAUDE.md` (Aktueller Stand), `docs/egm/*/resolve.md` und `abnahme_*.md`, `docs/designs/box-software.md`, Code unter `box/`, `firmware/`, `deploy/`.

Hinweis zum Plan: `stueckliste-und-psp.md` steht auf Rev. 3.23 (23.11.); die Tabelle „Entscheidungen“ reicht bis 01.12. Die Stände vom 02. bis 10.12. stehen nur in `CLAUDE.md` und in den EGM-Ordnern. Der Plan ist also hinter dem Stand (siehe A15).

## Teil A: Offene Software-Arbeit, die nicht an Hardware hängt

Spalten: Vertrag = müsste ein Vertrag (`docs/protocol/`, `docs/data-model.md`) geändert werden. Entsch. = muss der Projektinhaber etwas entscheiden.

### A-I. Größere, nie gebaute Arbeitspakete

| Nr | Punkt | Quelle | Was fehlt | Größe | Vertrag | Entsch. |
|---|---|---|---|---|---|---|
| A1 | **Box-Update aus HA** (ersetzt AP 3.8 alt) | `docs/egm/update/design_draft.md:129-149` (Abschnitte 8 bis 11); Entwurf Rev. 3 vom 10.12., Entscheidungen 11.1 bis 11.3 mit „ja“ | Nichts gebaut: kein `update.py`, kein Wächter, kein `deploy/build_release.sh`. Pakete: F-U1 (Messung Zeit/Platz an Box 1), U0 Verträge, U1 Box, U2 System (`update.sh`, Wächter, `install.sh`, `SYSTEM_REV`), U3 HA, U4 Abnahme an Box 1. Design liegt noch nicht in `docs/designs/` | groß | **ja**: `mqtt-v1.md`, `core-interface.md`, `data-model.md`, `ha-websocket-v1.md`, `box-software.md` (design_draft:129-135) | Freigabe der Verträge (U0); Annahme als Design; Freigabe der ersten Marke `box-v0.2.0` |
| A2 | **AP 3.11 Integration Stufe 3b** (Update-Ereignisse im Kern, `tobibox status`, CUJ 10) | `docs/designs/box-software.md:3074`; `UpdateStarten` wird bis dahin abgelehnt (`box-software.md:603`) | `test_cuj10_update.py` fehlt; geht in A1/U1 auf (Update-Prüfung, Sperren je Zustand) | in A1 | ja (wie A1) | nein |
| A3 | **AP 3.10 CI-Erweiterung** | `box-software.md:3062`; `.github/workflows/ci-box.yml` (kein `minisign`, kein `build_release`) | Alte Fassung (Signatur) ist durch Variante B überholt; neu gebraucht: CI-Regel „Änderung unter `deploy/pi/` ohne neue `SYSTEM_REV` ist rot“ und Rückwärtstest der Zustandsformate (design_draft:§2, U2) | klein | nein | nein |
| A4 | **AP 3.8 alt / Schlüsselpaar `minisign`** | `box-software.md:3011, 3016`; Update-Entwurf Entscheidung 8 (keine Signatur) | Nur Plan und Design nachziehen: Signatur, Schlüsselpaar, `releases/` auf dem NAS entfallen | klein | ja (Teil von U0) | nein |
| A5 | **AP 3.12 Betriebshandbuch** | `box-software.md:3090`; `docs/betrieb/handbuch.md` ist vorhanden (letzter Commit 001587e), `docs/egm/handbuch/review_goldfisch.md` | Ob alle Befunde des Goldfisch-Reviews eingearbeitet sind, wurde nicht geprüft. Nach A1 fehlt der Abschnitt „Update per Knopf, Rückfall von Hand“ | klein | nein | nein |

AP 3.9 (Lautheit) ist erledigt: `deploy/nas/` existiert, alle Dateien auf Box 1 getaggt, Pegel-Test bestanden (CLAUDE.md, `docs/egm/luecke-ohne-netz/abnahme_n3.md:23`).

### A-II. Offene Abnahmeschritte und Befunde an Box 1 (vorhandene Hardware)

Der Testtag 11.12. (`docs/egm/start-polster/testtag_11-12.md`) deckt T1 bis T4 ab.

| Nr | Punkt | Quelle | Was fehlt | Größe | Vertrag | Entsch. |
|---|---|---|---|---|---|---|
| A6 | P4-B5a/b Startzeit bei halber Kopie (Ziel unter 30 s); P4-B5c ist gebaut (363b340) | `abnahme_p4.md:33`; `testtag_11-12.md` T2; `analyse_p4_b4_b5.md` | Messlauf am Gerät: zeigt, ob Kandidat K-1 oder K-2 zutrifft. Bei Verfehlen: neuer Bau | mittel (Messung klein, Bau unklar) | nein | nein |
| A7 | P4-B1 Bestätigung: sofort mit HA verbinden nach Netzwechsel (c790954) | `abnahme_p4.md:29`; `testtag_11-12.md` T1 | Bestätigung über den Hotspot (Soll höchstens etwa 5 s) | klein | nein (mqtt-v1 schon angepasst, e6fd222) | nein |
| A8 | Schneller Start, Schritt 7 „Übergänge anhören“ und Schritt 10 „Original ersetzen“ | `docs/egm/schneller-start/abnahme_s3.md:28, 31`; `testtag_11-12.md` T3, T4 | Anhören (Schnitt im Track, Track-Wechsel, Kapitel) und Test mit geänderter Änderungszeit. Danach ist S3 abgenommen | klein | nein | nein |
| A9 | P4-B2: Abbruch des Syncs `konfig_neu` kostet 3,7 s vor dem Ziel-Sync | `abnahme_p4.md:30` | „beobachten“, kein Bau beschlossen | klein | nein | ja (bauen oder lassen) |
| A10 | S3-B12: Technik-Karte zeigt „Sync: ok“, während ein Sync läuft | `abnahme_s3.md:48` | Anzeige: bei `zustand = laeuft` „Sync läuft“ mit Prozent (`tobibox-panel.js`) | klein | nein | nein (Vorschlag steht) |
| A11 | Ü3-B12: HA zeigt „pausiert bei „“.“ ohne Serie | `docs/egm/ohne-ueberraschung/abnahme_ue3.md:64` | Satz ohne Serie in `texte.js`; prüfen, warum die Box ohne Serie `pausiert` statt `bereit` meldet | klein | nein | teils (im Befund abgeschnitten, Rest nicht geprüft) |
| A12 | AW5-Befunde, niedrig: B1 (Broker ohne Zugriffsliste), B3 (Plakette „nur Folge“), B4 (WARNING bei Geschwister-Folgen), B6 (INFO-Zeile „behalten“), W2 (echtes Häkchen in der Liste) | `docs/egm/auswahl-je-box/abnahme_aw5.md:53, 55, 56, 58, 74` | Je kleine Korrekturen; B1 ist Sicherheit (ACL-Vorlagen liegen in `homeassistant/mosquitto/`, ob am Gerät eingerichtet, nicht geprüft) | klein je Punkt | nein (B1: Betrieb `mqtt-konten.md`) | B1 und W2: ja |
| A13 | P4-B4: Fehler beim Abspielen überschreibt das Lesezeichen | `abnahme_p4.md:32`; `analyse_p4_b4_b5.md:211` | **Entschieden: bleibt wie heute** (Folge beginnt von vorn). Nur zur Vollständigkeit | – | – | erledigt |
| A14 | LS4 Schritt 9 „M1 von unten“ | `docs/egm/akku-grenze/abnahme_ls4.md:34` | Messung mit entladenem Akku an Box 1. Software fertig, nur Messung offen (später) | klein, aber zeitaufwendig | nein | nein |

### A-III. HA-Seite und Backend

| Nr | Punkt | Quelle | Was fehlt | Größe | Vertrag | Entsch. |
|---|---|---|---|---|---|---|
| A15 | Plan nachziehen: `stueckliste-und-psp.md` (Rev. 3.23) kennt Stände nach dem 01.12. nicht; Abschnitte 3.2.4, 3.2.5 und Teil 2 (Pinplan) sind laut P-HW8 zu bereinigen (Pololu, Pogo, Reeds entfallen) | `docs/egm/hardware-pruefung/resolve.md:34` (P-HW8, „Nächste Schritte“ 1); `stueckliste-und-psp.md:521-523`, `:405-440` | Revision 3.24 mit den Designs seit 02.12. und den Entscheidungen HW1 bis HW9 (Entscheidungen von 3.21 stehen im Kopf, die Stückliste noch nicht bereinigt); `psp-baum.html` ebenso | klein bis mittel (Doku, Haiku) | nein | nein |
| A16 | Offene Reste der HA-Oberfläche aus der Zeile 3.22: (1) Papierkorb-Mitteilung für alle Benutzer sichtbar, (2) Befund `Medien.pruefen()` ersetzt den Zwischenspeicher und verliert währenddessen angelegte Serien, (3) pytest `test_ffprobe.py::test_tags_ogg_stehen_im_strom` rot am Mac (Umgebung, `libvorbis`) | `stueckliste-und-psp.md:31` (3.22-Eintrag, „Offen für Tobias“ und „Befund (Python, offen)“) | Ob (1) und (2) inzwischen behoben sind, wurde nicht geprüft; (2) war als „mit dem nächsten Neustart“ vorgesehen | klein bis mittel | (1) nein | (1) ja |
| A17 | Online-Suche: kleine Beobachtungen ohne Entscheidung (Beschriftung „von Hand gesetzt“, Menü ohne „Online suchen“ bei „bitte kurz ansehen“, Tipp ins Leere, Direktlink auf Serie öffnet Startseite) | `docs/egm/online-suche/resolve.md:283-289` | Kleine Seitenkorrekturen | klein | nein | nein |

Nicht aufgeführt: alle Befunde, die in den Resolve- und Abnahmedateien als „behoben“ stehen. Nicht gelesen wurden die Reviews (`review_*.md`) im Einzelnen; die Aussage „keine weiteren offenen Befunde“ gilt nur für das Gelesene.

## Teil B: Software für die Hardware-Erweiterung

Gelesen: `box/src/tobibox/` (led, controls, ausgang, power, headphones, sim, ladeschutz, reader), `deploy/pi/install.sh`, `firmware/tobibox-reader/src`, `docs/betrieb/pi-installation.md`, `pi-probelauf.md`, `pisugar-wecker.md`, `docs/egm/ein-aus/design_draft.md`, `docs/egm/hardware-pruefung/resolve.md`.

| Hardware-Teil | Schon gebaut und ohne Hardware getestet | Was fehlt | Vorbaubar ohne Hardware? |
|---|---|---|---|
| **LED-Ring (APA102)** | `led.py` (733 Zeilen): alle Zustände (läuft, Pause, Akku, Laden, Lernmodus, Gute Nacht, stumm, still, lädt …), Helligkeitsdeckel 25 %, `Ring.apa102_rahmen()` liefert die Bytes; `test_led.py`, `test_cuj18_led_ring.py`; Browser-Simulation (`gui/`) und Terminalzeile. HW1 (Glühen nach 10 s) gebaut | **Kein Treiber, der die Bytes an den Ring schreibt**: im Repo steht weder `spidev` noch Bit-Bang (nur Hinweis `led.py:5`). Offen: SPI0 (GPIO 10/11) oder Bit-Bang (Review `hardware-pruefung/review.md:225-229`, P-HW8 „Ring am Pi auf SPI0 prüfen“); Konfiguration `[led]` für Ring; SPI einschalten im `install.sh` | **Ja**: Treiber-Schnittstelle mit Attrappe (erfasst Rahmen), `spidev`-Variante mit Fake-Gerät, Rahmentests gegen `apa102_rahmen`, Config-Schlüssel und `install.sh`-Schritt (`raspi-config nonint do_spi 0`). Entscheidung SPI0 vs. Bit-Bang nötig |
| **Taster, Drehgeber** | `controls.py`: `Bedienung` (kurz, lang 1,5 s, Raster) und `GpioTreiber` über gpiozero (Attrappe in Tests); `test_controls.py`, `test_cuj19_tasten.py`; Simulation `tobibox sim key` | Echte Pins nur als Beispielwerte in `[tasten]`; Pinplan Teil 2 des Plans ist veraltet (P-HW8); an echten Pins ungeprüft (Prellen, `bounce_time`) | **Teilweise**: Test „Beispielkonfiguration stimmt mit dem bereinigten Pinplan überein“; Pinplan bereinigen (A15). Prellen nur am Gerät |
| **Hauptknopf / PiSugar-Taste** | `power.py`: Abonnieren des Tastenstroms (`[strom] taste_pisugar`), kurz und lang an den Kern; am Pi am 01.12. bestätigt (BTN meldet `single`/`double`/`long`, `pisugar-wecker.md:94-98`); `test_power.py`. Ladeschutz LS gebaut und abgenommen | **HW5** (Entscheidung 11.11.): Der Dienst soll PiSugar-Einstellungen (Anti-Mistouch aus, Auto-Power-On, Taste einschalten) bei jedem Start prüfen und setzen; im Code nicht gefunden (nur `set_battery_input_protect`). Spannung der BTN-Leitung für den parallelen Arcade-Knopf offen (`pisugar-wecker.md:107-109`) | **Ja** für HW5 (gegen den vorhandenen Fake/Sim-Treiber in `power.py`); Spannung nur am Breadboard |
| **I²S-Verstärker statt Klinke** | `install.sh --ausgabe i2s` (Overlay `max98357a`, `asound.ausgang-i2s.conf`, mit dmix), Rückweg zur Klinke; Doku `pi-installation.md:30, 106-112`; Konfigurationstest `box/tests/unit/test_deploy_configs.py` (Umfang für i2s nicht nachgeprüft) | Am Pi **ungeprüft** (`pi-installation.md:112`; `pi-probelauf.md:145-153` „verschoben bis der MAX98357A am Breadboard hängt“). Boot-Pop, Pegel (`max_dB` nach Gehör), Lautsprecher-Kappung: nur am Gerät. HW9: Stereo am Kopfhörer, **keine** Software-Mischung nötig (es gibt im Code auch keine) | **Wenig**: Trockenlauf von `install.sh --ausgabe i2s` gegen ein Wurzelverzeichnis-Attrappe; sonst Hardware |
| **Kopfhörer-Kontakt** | `headphones.py` (gpiozero, Rückfall `gpioget`), Kopfhörer-Grenze, Entscheidung P (Kontakt unlesbar = Grenze gilt); `test_headphones.py`, `test_cuj17_kopfhoerer.py` | Hardware (PCM5102A, Klinkenbuchse) in Charge 2, nicht bestellt; Schaltung SD_MODE/Meldung GPIO 26 im Schaltplan offen (HW9) | Nein, Software ist fertig |
| **Leser im Gehäuse (ESP32-S3 + PN5180)** | Firmware `tobibox-reader` 1.0.0: Entprellung, Klassifizierung, Protokoll, Tonie-Entsperrung; native Tests `pio test -e native` (4 Testordner) in `ci-firmware.yml`; Box `reader.py` mit `HELLO caps` und `LADER` (Ein/Aus Schritt 1, E1), `fake_reader.py` (`power on|off`), `test_cuj13_leser_ausfall.py`, `test_cuj25_andocken.py` | **Firmware sendet weder `caps` noch `LADER`** (`protocol.cpp:40` nur vier HELLO-Felder), ohne `STROM_IN`-Pin nicht sinnvoll. **Schritt 2 (E2-0 bis E2-4) nicht begonnen**: `WAKE`, `SLEEP`, `CFG`, `RING_PI`, `power_fsm`, Lauflicht-Engine, LPCD, Weiche, Pad 10. Verträge B1 bis B15 erst nach Tor T1 (Messungen M1, M2, M7, M8). Messfirmware `lpcd_probe` (design_draft:503) fehlt in `firmware/` | **Teilweise**: `lpcd_probe` und die Messskripte für M0 bis M9 (Sonnet liefert sie, Messung macht der Projektinhaber); E2-1 (`power_fsm` und Lauflicht-Engine nativ testbar, Host-Programm mit stdin/stdout) als Vorarbeit **ohne Vertragsänderung** machbar; Firmware-Seite von `caps` und `LADER` als Schein-Quelle (`#define`) |
| **Strom-Wächter (ESP32 weckt, Weiche, Spannungswächter)** | Entwurf `docs/egm/ein-aus/design_draft.md` Rev. 2, Hardware-Prüfung HW1 bis HW9 entschieden | Alles am Breadboard zu messen (M0 bis M9), danach Schaltplan und Träger-Platine (HW2) | Nein (Messungen), nur die Vorarbeiten oben |

Zusammenfassung B: Gebaut und ohne Hardware geprüft sind die Logik von Ring, Tasten, Kopfhörer, PiSugar-Taste und die Installation für I²S. Es fehlt (1) der APA102-Treiber für den Pi, (2) HW5 (PiSugar-Einstellungen bei jedem Start), (3) die Firmware-Seite von `caps`/`LADER` und alle Pakete E2, (4) die Messfirmware `lpcd_probe`.

## Teil C: Hardware-Schritte und Teilestand

### C-I. Reihenfolge laut Plan

Quellen: `stueckliste-und-psp.md:509-531` (PSP 3), `:693-707` (kritischer Pfad), `docs/egm/ein-aus/design_draft.md:492-528` (E2 und Messliste), `docs/egm/hardware-pruefung/resolve.md:34-37`, `docs/betrieb/pi-probelauf.md`.

| Schritt | Inhalt | Stand |
|---|---|---|
| 0 | Pi 3 A+ auf PiSugar 3 Plus: Start vom Akku, I²C, `pisugar-server`, RTC (3.1.1) | erledigt am 01.12. (`stueckliste-und-psp.md`, Tabelle) |
| 1 | Pi-Probelauf mit Klinke (AP P.2) | läuft; Box 1 im Betrieb, Leser am Pi angesteckt |
| 2 | Breadboard 3.2.1: Audiokette MAX98357A, Overlay, Boot-Pop | offen (Teile da) |
| 3 | 3.2.3 Taster, Drehgeber, Ring über Pegelwandler 74AHCT125 | offen (Teile da bis auf 2 Ringe, die nachkommen) |
| 4 | 3.2.4 Hauptknopf parallel zu BTN; Spannung der Leitung messen | offen |
| 5 | Messreihe M0 bis M9 (zuerst M0: Reichweite 5 V gegen 3,3 V), Deckel-Magnet-Nachtest (HW3, Test 5b magnetisch), Strom/Laufzeit (3.1.3, Test 7 ohne USB-Tester) | offen |
| 6 | Tor T1 (M1, M2, M7, M8 = Ja), dann Verträge B1 bis B15 und Pakete E2-0 bis E2-4 | wartet auf 5 |
| 7 | Schaltplan, Träger-Platine vom Hersteller (HW2), Kopfhörerpfad 3.2.6 (PCM5102A, Buchse), Power-Path 3.2.5 (Ideal-Dioden, USB-C) | wartet auf 5; Teile Charge 2 |
| 8 | CAD (4.2) ab „3.2 läuft auf dem Breadboard“ (`:707`), Deckel höchstens 3 mm über der Antenne; Ladesockel Rev. 6 (4.4) | wartet auf 5 bis 7 |
| 9 | Box 1 bauen, Abnahme (8.5), Box 2 bauen (9.1); LS4 Schritt 10 (Ladeschutz an Box 2) | später |

### C-II. Teile laut Bestellliste (Stand 09.12., `docs/plan/bestellliste-charge1.md:108-129`)

| Teil | Stand |
|---|---|
| Reichelt (Lautsprecher, Drehgeber, PTC-Sicherung, LED/Widerstände, Kühlkörper, Elko 1000 µF, Steckbrett, NTAG215, Micro-Arcade-Taster in drei Farben, Pi-Netzteil) | alles da |
| Mouser: MAX98357A-Modul (4), SN74AHCT125N (4) | da |
| Mouser: LuMini-Ring COM-14966 | 1 von 3 da, 2 kommen nach (ein Ring reicht für Box 1) |
| PiSugar 3 Plus | 2 von 2 da |
| Raspberry Pi 3 A+ | 2 von 2 da; Conrad-Bestellung (April 2027) bleibt zu stornieren |
| Charge 2 (nicht bestellt): Neodym-Magnete 10 × 3 mm, USB-Tester, PCM5102A, Klinkenbuchse mit Schaltkontakten | fehlt |
| Später: Ideal-Dioden, USB-C-Buchse, Dock-Teile, Gehäusematerial | fehlt (nach Breadboard und CAD) |
| Träger-Platine (HW2) | erst nach Messungen und Schaltplan |

Folgerung: Für die Schritte 2 bis 5 ist alles Nötige da; Charge 2 braucht erst Schritt 5 bis 7.

## Zusammenfassung (Wertung)

Die Regel ist noch nicht erfüllt. Die fünf wichtigsten offenen Punkte aus A:

1. A1 Box-Update aus HA (Entwurf Rev. 3, nichts gebaut, Verträge brauchen ein Ja); schließt A2, A3, A4 ein und ersetzt AP 3.8, 3.10, 3.11.
2. A6, A7, A8: offene Abnahmen an Box 1 (Startzeit bei halber Kopie, Hotspot-Wechsel, Übergänge, Original ersetzen); Testtag 11.12. deckt sie ab.
3. A15 Plan nachziehen (Rev. 3.24, Pinplan und Stückliste bereinigen, `psp-baum.html`).
4. A12 und A16 kleinere Befunde (Broker-Zugriffsliste, `Medien.pruefen()`-Befund, Papierkorb-Mitteilung); Stand teils ungeprüft.
5. A10, A11, A17 kleine Anzeigefehler in der HA-Seite.

Lücken aus B: (1) kein APA102-Treiber für den Pi (Entscheidung SPI0 oder Bit-Bang offen), (2) HW5 PiSugar-Einstellungen bei jedem Start nicht gebaut, (3) Firmware sendet `caps`/`LADER` nicht und E2-0 bis E2-4 sind nicht begonnen (Verträge erst nach Tor T1), (4) Messfirmware `lpcd_probe` und Messskripte M0 bis M9 fehlen, (5) I²S am Pi ungeprüft.
