# Schaltplan Träger-Platine: Design-Entwurf Rev. 0 (EGM Schritt 2)

*   **Datum:** 14.12.2026
*   **Status:** Entwurf mit Varianten. Die Messungen M0 bis M8 sind offen. Nichts bestellt, nichts gezeichnet, keine KiCad-Datei.
*   **Auftrag:** `docs/egm/schaltplan/concepts_brief.md` (verbindlich). Backlog B-104 (Schaltplan), B-031 (fertigen lassen).
*   **Zeichen:** `[zu prüfen]` = Wert oder Aussage ist nicht belegt; Abschnitt 10 sammelt alle. `[LCSC suchen]` = Teilenummer nicht sicher bekannt.
    Herkunftszeichen der Quellen bleiben erhalten: `[Web]`, `[aus Kenntnis]`, `[gerechnet]`, `[Suchtreffer]`.
*   **Namen:** Im Code heißt ein Tobie `figur`. Hier: Tobie.
*   **Quellenregel dieses Entwurfs:** Der Ein/Aus-Entwurf (10.11., `docs/egm/ein-aus/design_draft.md`) ist die älteste Quelle.
    Spätere Entscheidungen gehen vor (HW1 bis HW9, P-HW1 bis P-HW8, Messungen, Bestellliste vom 14.12.).
    Jede Abweichung steht in Abschnitt 5.4 und 9.1.

---

## 1. Kurzfassung

1.  **Eine Träger-Platine** (HW2) trägt den Wächter: Sicherung, Spannungswächter, Regler 3,3 V, Steckplatz der SuperMini, Anschluss des PN5180,
    PhotoMOS für Pad 10, Eingang für den Hauptknopf, Teiler `STROM_IN` und `VBUS_SENSE`, 5-V-Stern mit PTC, Ring-Lastschalter, Weiche, Reset-Schalter Pi → EN.
    **Nicht auf der Platine:** Pi, PiSugar, MAX98357A, PCM5102A, PN5180-Modul, Ring.
2.  **Fest gezeichnet** (nicht von Messungen abhängig): Sicherung am BAT-Abgriff, Wächter-Schiene aus BAT, 5-V-Stern mit einem Massepunkt,
    PTC und Ring-Lastschalter, Weiche mit einem Auswahlsignal, PhotoMOS-Kontakt BAT → Pad 10, Teiler 100 kΩ / 150 kΩ, Reset Pi → EN.
3.  **Als Bestückungsoption gezeichnet:** Regler (Buck-Boost oder LDO), Wächter-Schwellen, TVDD (3,3 V fest oder Boost 5 V), USB-Schalter,
    Hall-Schalter (nur Platz), TVS und Entladewiderstand am Ladeeingang, Sicherungswert, Hauptknopf-Teiler.
4.  **Größte Änderung gegenüber dem Ein/Aus-Entwurf:** Der Hauptknopf liegt laut Entscheidung vom 01.12. (Weg B) parallel zu **BTN**, nicht zu Pad 10.
    Der ESP32 liest ihn als Weckquelle. Dafür nimmt der Entwurf **GPIO 16** (frei, weil der Hall-Schalter entfällt).
5.  **Ring am Pi:** SPI0 (GPIO 10 und 11), wie an Box 1 gebaut. GPIO 23/24 aus dem Ein/Aus-Entwurf entfallen.
    Die Weiche ersetzt den heutigen Pegelwandler (ein 74AHCT125).
6.  **Größtes Risiko:** Die SuperMini-Pins 14 bis 18 und 21 liegen nur als Lötflächen auf der Unterseite (Review H6). Der Entwurf braucht 16 Pins. Mit den Randpins allein
    (1 bis 13, 43, 44) geht es nicht auf (Abschnitt 5.2). Wie die SuperMini auf der Platine sitzt, entscheidet sich am Exemplar.
7.  **Kopfhörer:** Vorschlag eigene kleine Platine, nicht auf der Träger-Platine (Abschnitt 8).
8.  **Für Tobias zu entscheiden:** Abschnitt 9.2.

---

## 2. Blockbild

### 2.1 Stromwege

```
 PiSugar 3 Plus
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ Pad 2 BAT (3,0..4,2 V)   Pad 11 5V-Ausgang   Pad 1 GND   Pad 8 5V-Eingang │
 └──────┬──────────────────────┬──────────────────┬──────────────▲──────────┘
        │                      │                  │              │ (dicke Litze,
        │                      │                  │              │  Ladestrom NICHT
        ▼                      │                  │              │  über die Träger-
   [F1 Sicherung]              │                  │              │  Platine)
        │ BAT_F                │                  │         Buchsen-Platine
        ├─► [U2 Spannungswächter] ─EN─┐           │         (Buchse, 2×5,1 kΩ CC,
        │      (aus 3,2..3,3 V,       │           │          Option TVS/10 kΩ)
        │       an ab 3,5 V)          ▼           │              │ VBUS_IN (dünner Abgriff)
        ├─► [U3 Regler 3,3 V] ──► V33W            │              ▼
        │        V33W ─┬─► SuperMini 3V3          │        [Teiler 100k/150k] ─► STROM_IN (GPIO 15)
        │              ├─► PN5180 +3.3V           │
        │              └─► (bei TVDD B auch PN5180 +5V)
        ├─► [U4 Boost 5 V, EN = GPIO 5] ─► TVDD_5V ─► PN5180 +5V   (nur TVDD A)
        ├─► 1 kΩ ─► [U5 PhotoMOS-Kontakt] ─► Pad 10                (GPIO 18 schaltet)
        └─► Hauptknopf K1 ─► BTN-Pad (Pad 9 [zu prüfen])          (Abschnitt 3.6)

   5V_STERN (ein Massepunkt GND_STERN)
        ├─► Leitung zum Verstärker (1000 µF am Verstärker, nicht auf der Platine)
        ├─► Leitung zur Kopfhörer-Platine / PCM5102A
        ├─► [Teiler 100k/150k] ─► VBUS_SENSE (GPIO 17)
        └─► [F2 PTC 1,1 A] ─► [U6 Lastschalter] ─► 5V_RING ─► Ring
                                        └─► 5V_RING versorgt auch U7 (Weiche)
   Der Pi selbst hängt über die Federstifte des PiSugar am Header, nicht am Stern.
```

### 2.2 Signalwege

```
 ESP32-S3 SuperMini                                       Gegenseite
 ──────────────────                                       ──────────
 GPIO 8,9,10,11,12,13  ◄── SPI + RST + BUSY ──►  PN5180 (RST, BUSY, NSS, MOSI, SCK, MISO)
 GPIO 14 (IRQ, Weck)   ◄───────────────────────  PN5180 IRQ
 GPIO 1 / 2 (Ring-SPI) ─► 330 Ω ─► U7 Gatter 1/2 ┐
 Pi GPIO 10 / 11       ─────────► U7 Gatter 3/4  ├─► Ring DI / CI  (10 kΩ nach GND am Ring-Anschluss)
 GPIO 4 (RING_SEL)     ─► Q1 Inverter ─► /OE 1,2 │      Standard (Pull-down): Pi treibt
                       ─────────────────► /OE 3,4┘
 GPIO 21 (RING_FET)    ─► D1 ─┐
 Pi GPIO 23 (RING_EN_PI) ─► D2┴─► EN von U6 (100 kΩ nach GND)       Ring-Freigabe: ESP32 ODER Pi
 GPIO 18 (PAD10)       ─► 330 Ω ─► LED von U5 (100 kΩ nach GND)
 GPIO 17 (VBUS_SENSE)  ◄─ Teiler ◄─ 5V_STERN                      Pi hat 5 V?
 GPIO 15 (STROM_IN)    ◄─ Teiler ◄─ VBUS_IN der Buchse            Strom am Eingang?
 GPIO 16 (HAUPT_IN)    ◄─ Teiler ◄─ BTN-Pad                       Hauptknopf (Weckquelle)
 GPIO 5  (TVDD_EN)     ─► EN von U4 (nur TVDD A)
 EN (Reset)            ◄─ Q2 ◄─ Pi GPIO 24 (ESP_RESET)            Harter Reset durch den Dienst
 USB-C der SuperMini   ◄── Kabel D+/D−/GND, ohne VBUS ──► Pi USB    (Abschnitt 3.4)
 Kopfhörer: Pi GPIO 4 (SD_MODE-Weg), Pi GPIO 26 (Stecker erkannt)   (Abschnitt 8, nicht auf dieser Platine)
```

---

## 3. Blöcke

Bauform: SMD für Bestückung beim Hersteller. Vorschlag JLCPCB (Brief, Abschnitt 4). Passive Teile 0603, wenn nicht anders genannt (Vorschlag, [zu prüfen] gegen den Bestand).
Für alle Teile gilt: LCSC-Nummer **[LCSC suchen]**, Basic Parts bevorzugen. Die Teile der Messungen sind **DIP, TO-92 oder THT** (Bestellliste). Jedes SMD-Gegenstück ist **nicht das gemessene Teil**.
Es braucht eine eigene Prüfung am Datenblatt (besonders 3,3-V-Ansteuerung, Sperrstrom) und, wo es geht, eine Stichprobe am ersten Muster.

### 3.1 Block B1: Eingang BAT, Sicherung, Messpunkte (HW7, H1)

*   **Netze:** `BAT_RAW` (PiSugar Pad 2), `BAT_F` (hinter der Sicherung), `GND_STERN`.
*   **Bauteile:**
    *   F1: rückstellbare Sicherung (PTC), Wert **abhängig von M0 und M2**: 0,5 A Haltestrom bei TVDD B, größer bei TVDD A (Spitzen 0,3 bis 0,5 A plus ESP32, Review H17 `[gerechnet]`). SMD, [LCSC suchen]. Im Test sind PTC 0,5 A leaded (Bestellliste, Mouser 650-RXEF050).
    *   Messbrücken SJ_M1 (BAT_F → Regler) und SJ_M2 (Regler → V33W): Lötbrücke oder 0 Ω, zum Auftrennen für M3 ohne Löten am Regler.
    *   Messpunkte TP: BAT_RAW, BAT_F, V33W, GND, 5V_STERN.
*   **Begründung:** Sicherung am Pad 2, Leitung kurz und gesichert (Review H1, `review.md` Zeilen 71 bis 82; HW7). Die Sicherung gehört an den Abgriff.
    Läuft die Litze vom Pad zur Platine, ist dieses Stück ungeschützt. Zwei Wege: F1 auf der Platine mit kurzer Litze (≤ [zu prüfen] cm, zugentlastet), oder F1 als Teil direkt am Pad (dann Platzhalter-Brücke auf der Platine). **Entscheidung nach CAD (B-113).**
*   **Spannungsabfall:** Ein PTC hat Innenwiderstand. Bei 150 mA und 3,0 V Akku zählt jedes Zehntel Volt. `[zu prüfen]` am gewählten Typ, in M2 mitmessen.

### 3.2 Block B2: Spannungswächter und Regler 3,3 V (HW7, P10, H1)

*   **Netze:** `BAT_F`, `V33W` (Schiene des Wächters), `SUP_OK` (Freigabe-Leitung vom Wächter zum Regler).
*   **Bauteile:**
    *   U2 Spannungswächter: schaltet `SUP_OK` bei etwa 3,2 bis 3,3 V ab, ab etwa 3,5 V wieder an (HW7). Ruhestrom unter 1 µA wäre das Ziel (Review H1, `[aus Kenntnis]`).
        **Zwei Wege, Typ offen:** (S1) Supervisor-IC der TPS3839-Klasse. Feste Schwelle, die Hysterese ist dort klein (`[zu prüfen]` je Datenblatt) und reicht vermutlich nicht für 0,2 bis 0,3 V.
        (S2) Nanopower-Komparator mit Referenz und Widerstandsnetz, Hysterese frei wählbar. **Kein Typ benannt**, weil keiner am Datenblatt geprüft ist. Footprint für S2, S1 als Alternativ-Bestückung ist ein Layoutwunsch, kein Beschluss.
    *   U3 Regler 3,3 V. **Variante R-BB:** Buck-Boost TPS63900-Klasse. Quelle für Eingang 1,8 bis 5,5 V, UVLO ca. 1,75 V, WSON 2,5 × 2,5 mm: `review.md` Zeilen 71 bis 82 (H1, `[Web]`). Ausgangsspannung, Strom (≥ 150 mA Spitze) und EN-Pin `[zu prüfen]`.
        **Variante R-LDO:** LDO TPS7A02-Klasse (Review H1 `[aus Kenntnis]`), fest 3,3 V, Dropout `[zu prüfen]`. Bei Akku unter etwa 3,5 V fällt V33W dann unter 3,3 V.
        Der Wächter schaltet bei 3,2 bis 3,3 V ohnehin ab; der ESP32 und der PN5180 müssen bis dahin laufen (PN5180 VDD ab 2,7 V `[Herstellerangabe, research.md P10]`).
    *   C_IN, C_OUT: ≥ 100 µF niedriger ESR am Reglerausgang (Ein/Aus 5.1, Zeilen 249 bis 254). Bauform (Keramik 1206/1210 oder Polymer) `[zu prüfen]`, Gleichspannungsabsenkung beachten.
    *   Dazu die üblichen Keramik-Kondensatoren (Datenblatt-Werte `[zu prüfen]`).
*   **Begründung:** Review H1 (der Regler hat keine passende „Unterspannung“). Ein eigener Wächter mit Hysterese am Enable des Reglers.
    Danach weckt nur noch Strom am Eingang (HW7). Ruhestrom **mit** 20 µA Last messen, nicht im Leerlauf (Ein/Aus 5.1).
*   **Nebenwirkung `[zu prüfen]`:** Die Teiler `VBUS_SENSE`, `STROM_IN` und der Hauptknopf-Teiler speisen bei ausgeschaltetem V33W über die Schutzdioden der ESP32-Pins zurück in die Schiene (bis etwa 40 µA bei 5 V `[gerechnet]`: 3,0 V minus 0,6 V über ca. 60 kΩ). Das kann den ESP32 halb versorgen. Abhilfe: Serienwiderstand je Pin (Platz vorsehen), am Muster prüfen.

### 3.3 Block B3: PN5180-Anschluss und TVDD (H-G1, M0)

*   **Netze:** `V33W`, `TVDD_5V` (nur Variante A), `PN_5V` (Pin +5V des Moduls), `PN_IRQ`, SPI und Steuerleitungen.
*   **Bauteile:**
    *   J_PN: Stecker für das PN5180-Kabel. Das Modul „PN5180-NFC R1.1-170710“ hat 13 Pins (+5V, +3.3V, RST, NSS, MOSI, MISO, SCK, BUSY, GND, GPIO, IRQ, AUX, REQ; `design_draft.md` Ein/Aus 5.3, Zeilen 262 bis 266).
        Gebraucht werden zehn: +5V, +3.3V, GND, RST, NSS, MOSI, MISO, SCK, BUSY, IRQ. GPIO, AUX, REQ bleiben offen. Steckertyp, Länge, Masse zwischen den Signalen `[zu prüfen]` (CAD).
    *   SJ_TVDD (Lötbrücke, 3-Pad): Stellung **B** = `V33W` an `PN_5V`. Stellung **A** = `TVDD_5V` an `PN_5V`.
    *   U4 Boost-Wandler (nur Variante A): Eingang `BAT_F` (3,0 bis 4,2 V), Ausgang 5 V, Enable von GPIO 5, Ruhestrom abgeschaltet < 1 µA gewünscht, TPS61xxx-Klasse mit Enable (Ein/Aus 5.3). **Kein Typ benannt.**
        Strom: PN5180 180 mA typisch, 250 mA maximal am +5V-Pin (Ein/Aus research.md, Tabelle 1.4, `[Herstellerangabe]`). Aus 3,0 V Akku wären das 0,3 bis 0,5 A (Review H17 `[gerechnet]`).
    *   C_TVDD: ≥ 100 µF am Pin +5V des PN5180 (Ein/Aus 5.3).
    *   Pull-down 100 kΩ am Enable von U4 (Standard „aus“).
*   **Varianten:** Abschnitt 4, Zeile V3. **Das Modul wird auf der Platine nicht durchgemessen.** Ob am +3.3V-Pin des Moduls ein Regler hängt, ist offen (Ein/Aus 5.3, Review Messung 1): `[zu prüfen]`.
*   **Begründung:** B = kein Wandler im Aus (Entscheidungsregel Tobias, Ein/Aus 5.3). A = volle Reichweite. Die Variante C (+5V aus Pi) ist verworfen (H-G1b).

### 3.4 Block B4: SuperMini, USB, Reset (HW2, P-HW5, H13, H23)

*   **Netze:** `V33W` → Pin 3V3 der SuperMini. Pin 5V der SuperMini bleibt **unverbunden**. USB D+/D−/GND läuft über die USB-C-Buchse der SuperMini. EN der SuperMini → Q2.
*   **Bauteile:**
    *   J_ESP: Landemuster für die SuperMini. **Zwei Befestigungen sind denkbar:** (a) Stiftleisten oder Buchsenleisten am Rand (Pins 1 bis 13, 43, 44, 5V, GND, 3V3), plus (b) Lötflächen für die Unterseite (GPIO 14 bis 18, 21) mit kurzen Drähten oder flächigem Auflöten.
        HW2 sagt: „Damit sind auch die Unterseiten-Pads sauber erreichbar“, gemeint ist das flächige Auflöten (Review H6, Weg 3). **Ob die SuperMini dafür gemacht ist (Lötaugen, Rastermaß, Pinzahl, Maße), ist am Exemplar zu prüfen.** `[zu prüfen]`
    *   Q2: N-FET (SOT-23) zieht EN nach Masse. Gate über 1 kΩ vom Pi (GPIO 24), 100 kΩ Gate nach Masse. `[zu prüfen]`: 3,3-V-Ansteuerung, und ob EN der SuperMini überhaupt auf einem Pad liegt (Review nennt am Rand nur 5V, GND, 3V3, TX, RX, GPIO 1 bis 13).
        **Falls EN nicht erreichbar ist (Variante RST-2):** Q2 zieht stattdessen `SUP_OK` oder EN des Reglers nach Masse und schaltet die ganze Wächter-Schiene für etwa 100 ms aus. Das ist ein echter Aus-Ein-Zyklus (H23), setzt aber auch den PN5180 und den RTC-Speicher zurück.
    *   SJ_3V3 (Lötbrücke): trennt `V33W` vom Pin 3V3, **für das Flashen mit einem normalen USB-Kabel** (zwei Regler auf einer Schiene, H13). Siebdruck: „nur Kabel ohne VBUS“.
*   **USB-Weg, Fall U0 (Standard, wenn M7 bestanden):** Ein USB-A-Stecker-Kabel **ohne VBUS-Ader** (Pi) → USB-C-Buchse der SuperMini. Die Träger-Platine ist nicht im Datenweg. Das entspricht dem Aufbau von M7 (aufgeschnittenes Kabel, `m7.md`).
*   **USB-Weg, Fall U1 (wenn M7 den Pull-up an D+ als Rückspeisung zeigt, P4):** Ein USB-Schalter (FSUSB42/TS3USB221-Klasse, Ein/Aus 5.2) muss **in** D+/D−.
    Dafür müssen D+/D− über die Platine laufen: J_USB_PI (GND, D+, D−, VBUS bleibt offen) → Schalter → J_USB_ESP (GND, D+, D−) → kleines Kabel mit USB-C-Stecker in die SuperMini.
    **Ob die SuperMini GPIO 19/20 als Lötflächen herausführt** (dann ginge es ohne zweites Kabel), ist `[zu prüfen]`; die Quellen nennen sie nicht (Review H6: nur Randpins und Unterseite 14 bis 18, 21).
    Freigabe des Schalters: vom Teiler `VBUS_SENSE` (Hardware, kein ESP32-Pin) oder von GPIO 7 (Software). Polarität des Freigabe-Eingangs `[zu prüfen]` (Datenblatt).
    Vor einem Schalter: Pull-up per Register abschalten, solange `VBUS_SENSE` tief ist (Review H13 `[aus Kenntnis]`). Das ist Firmware und wird in M7 versucht (`usbpullup aus`).
*   **Flash-Weg (P-HW5, festgeschrieben für diesen Entwurf):**
    1.  Im Gerät: über den Pi (USB-Kabel ohne VBUS, `esptool` vom Pi). Der Pi kann den ESP32 über Q2 zurücksetzen, wenn er hängt. Ob das Auto-Reset für Download-Modus über USB-Serial-JTAG ohne BOOT-Taste reicht, ist `[zu prüfen]`.
    2.  Am Mac mit normalem Kabel (mit VBUS): **nur mit offener SJ_3V3** und ohne Strom am BAT-Pad. Sonst arbeiten die Regler der SuperMini und der Platine gegeneinander (Ein/Aus 5.3, Review H13).
    3.  Die BOOT- und RESET-Taster der SuperMini müssen nach dem Einbau erreichbar sein, oder J_BOOT (2 Pins, GPIO 0 nach Masse) und J_RST (2 Pins, EN nach Masse) als Stiftleiste auf der Platine. `[zu prüfen]` (CAD, Lage der Taster).
*   **R7 (SuperMini-Verbrauch):** Power-LED und WS2812 (GPIO 48) werden vor dem Einbau abgelötet, wenn M3 es verlangt (Ein/Aus 5.1). Auf der Platine nichts zu tun.

### 3.5 Block B5: Pad-10-Schalter (H-G7, M1)

*   **Netze:** `BAT_F` → R_P1 → Kontakt von U5 → `PAD10` (PiSugar Pad 10). GPIO 18 → R_P2 → LED von U5. 100 kΩ von der LED-Seite nach Masse.
*   **Bauteile:**
    *   U5 PhotoMOS-Relais. **Gemessenes Teil:** Panasonic AQY212EH, DIP-4 (Bestellliste, Teil 2; Mouser 769-AQY212EH). Die Werte (60 V, 0,55 A, LED-Strom 5 bis 10 mA empfohlen, zum Schalten höchstens 3 mA, Sperrstrom höchstens 1 µA) stammen aus **Suchtreffern**, das Datenblatt war nicht lesbar (Bestellliste, Zeilen 67 bis 77).
        **SMD-Gegenstück:** AQY212EH in einer SMD-Gehäuseform oder TLP175A-Klasse (Ein/Aus 5.4). Genaue Bezeichnung **[LCSC suchen]**, `[zu prüfen]`. **Nicht das gemessene Teil.**
        Notlösung, falls nichts Passendes beim Hersteller lagert: DIP-4 als THT-Teil von Hand (Tobias).
    *   R_P2: 330 Ω (M1 nennt „etwa 330 Ω“; bei 3,3 V etwa 6 mA, Bestellliste Zeile 74). R_P1: 1 kΩ im Pfad BAT → Kontakt → Pad 10 (Review H1).
    *   R_P3: 100 kΩ nach Masse an der LED-Seite (Ein/Aus 5.4, `m1.md`).
*   **Pull-Pegel von Pad 10, Strom beim Drücken, Verhalten bei Anti-Mistouch ab Werk:** unbekannt, M1. R_P1 und die Impulsfolge folgen aus M1. `[zu prüfen]`
*   **GPIO 18 im Tiefschlaf:** gehalten auf **Low** (Ein/Aus 4.4c). R_P3 sichert „aus“, wenn der ESP32 stromlos ist.

### 3.6 Block B6: Hauptknopf (HW5, Weg B vom 01.12., P7)

*   **Netze:** `BAT_F` → K1 (Arcade-Taster, verdrahtet, nicht auf der Platine) → `BTN` (PiSugar-Pad). `BTN` → R_H1 (oben) / R_H2 (unten nach Masse) → `HAUPT_IN` → GPIO 16.
    Optional (DNP): `HAUPT_IN` → R_H3 (10 kΩ) → `HAUPT_PI` → Pi GPIO 25 (Rückfall `pin_haupt`, HW5).
*   **Warum BTN und nicht Pad 10:** Entscheidung 01.12. Weg B (`docs/betrieb/pisugar-wecker.md`, Zeilen 96 bis 111): BTN meldet `single`/`double`/`long` an jeden offenen TCP-Client des `pisugar-server`; die Power-Taste meldet nichts. BTN schaltet einen ausgeschalteten PiSugar **nicht** ein.
    Darum liest der ESP32 diese Leitung als Weckquelle und drückt über U5 den Power-Taster. Das widerspricht dem älteren Ein/Aus-Text (Zeilen 200 bis 202, 292: „Hauptknopf unabhängig“, „Teiler an Pad 10“). **Konflikt K3, Abschnitt 5.4.**
*   **Teiler:** Pegel am BTN-Pad bei gedrücktem Taster ist BAT (3,0 bis 4,2 V, Pad-Tabelle Ein/Aus research.md Abschnitt 4.2, `[Herstellerangabe]`). Der Pi-GPIO verträgt höchstens 3,3 V, daher Teiler (Review H10).
    Review nennt als Beispiel 100 kΩ / 220 kΩ (Review H10, Zeilen 130 bis 138). Das ergibt bei 4,2 V rund 2,9 V und bei 3,0 V rund 2,1 V `[gerechnet]`. Ob 2,1 V für den ESP32-Eingang und den Pi-GPIO reicht, ist `[zu prüfen]` (VIH je Datenblatt).
    **Werte bleiben offen**, bis B-096 den Pegel und den Pull am BTN-Pad gemessen hat.
*   **Wecken:** BTN hoch bei Druck → `EXT1 ANY_HIGH` passt (Hauptknopf drücken = Pegel hoch). GPIO 16 ist RTC-fähig.
*   **Rückfall Pi-GPIO (HW5):** R_H3 und der Pad zum Pi-GPIO sind unbestückt. Ist der Pi unbestromt und der Knopf gedrückt, speist der Teiler über die Schutzdiode in den Pi (Review H10 Punkt 1). Der Serienwiderstand begrenzt das. `[zu prüfen]`
*   **Soft-Poweroff und Anti-Mistouch** gehören dem Dienst (HW5), nicht der Platine.

### 3.7 Block B7: Messleitungen `STROM_IN` und `VBUS_SENSE` (P-HW1, H-G2, H2, H20)

*   **`VBUS_SENSE`:** Teiler R_V1 = 100 kΩ (oben, `5V_STERN`) / R_V2 = 150 kΩ (nach Masse), 10 nF nach Masse, an GPIO 17 (Ein/Aus 5.2, Zeilen 258). 3,0 V bei 5 V, 3,15 V bei 5,25 V. Ob 5 V am Pi liegen, liest sich so am Stern ab (der Stern liegt an Pad 11; der Pi hängt am gleichen Ausgang).
*   **`STROM_IN`:** gleicher Teiler 100 kΩ / 150 kΩ mit 10 nF an GPIO 15, **Eingang `VBUS_IN` von der Buchse** (J_LADE, 2 Pins: VBUS_IN, GND). Der Ladestrom läuft nicht über die Träger-Platine; die Buchsen-Platine geht mit dicker Litze direkt an Pad 8 und Pad 1 (Ladestations-Entwurf Abschnitt 4.5 und 5).
*   **Schutz am Ladeeingang (P-HW1):** TVS (5 V) und 10 kΩ Entladewiderstand. **Sitz offen, Entscheidung Tobias** (Ladestations-Entwurf Zeilen 179 bis 181). Vorschlag: auf der **Buchsen-Platine**, weil sie am Stecker sitzt, wo Hände und Ladegeräte dran kommen. Auf der Träger-Platine bleiben unbestückte Plätze (DNP): D_TVS und R_DIS am Knoten `VBUS_IN`.
    TVS-Typ und Rückspeise-/Leckstrom bei 5,1 V `[zu prüfen]` (die PiSugar-Doku nennt 4,5 bis 5,2 V am Eingang, Review H20 `[Web]`; ein TVS mit 5,0 V Arbeitsspannung kann dort schon leiten).
*   **Offene Messung (Review „Messung 2“, T8, M13):** Spannung am Pad 8 im Akkubetrieb (Rückspeisung), Abklingzeit nach Abziehen, Leerlaufspannung, schwache Quellen. Sie entscheidet, ob `STROM_IN` an Pad 8 oder an der Buchse abgegriffen wird, und ob R_DIS 10 kΩ genügt.
    Das Abklingen mit nur 250 kΩ kann Sekunden dauern `[Vermutung]` (Review H2). 10 kΩ an der Buchse verkürzt es auf unter eine Sekunde `[gerechnet, zu prüfen]`.

### 3.8 Block B8: 5-V-Stern, PTC, Ring-Lastschalter, Weiche (P-HW2, P-HW4, H7, H11, M8)

*   **Netze:** `5V_STERN` (PiSugar Pad 11), `GND_STERN` (Pad 1, **ein** Massepunkt auf der Platine), `5V_RING_RAW` (hinter dem PTC), `5V_RING` (hinter dem Lastschalter), `RING_DI`, `RING_CI`, `RING_SEL`, `OE_ESP_N`, `OE_PI_N`.
*   **Verteilung (P-HW4):** Verstärker, PCM5102A und Ring hängen sternförmig an `5V_STERN`, **nicht** am Pi-Header (Review H11, Zeilen 140 bis 145). Der Pi bekommt seine 5 V über die Federstifte des PiSugar.
    Strom auf der Platine: Verstärker bis etwa 0,7 A mit Spitzen über 1 A, Ring bis 1,1 A (PTC) `[gerechnet, Review H11]`. Leiterbahnbreite und Kupfer danach (Entwurf: ≥ 2 A auf der 5-V-Bahn `[zu prüfen]`). Der 1000-µF-Elko sitzt am Verstärker (Stückliste Zeile 309).
*   **Bauteile:**
    *   F2: PTC 1,1 A Haltestrom (Stückliste, Punkt 8 und Zeile 75 f.), SMD `[LCSC suchen]`. Die Box hat dafür schon einen bedrahteten PTC (Charge 1).
    *   U6 Lastschalter, **TPS22918-Klasse** (Ein/Aus 5.5; Bestellliste Teil 6: TPS22918DBVR, SOT-23-6, Sperrstrom typisch 0,5 µA, Einschaltsignal ab 1 V, `[TI-Datenblatt laut Bestellliste]`). Das Teil der Messung ist das gleiche SMD-Teil auf einem Adapter. **Bestätigung in M8.** Kappenwerte CT und der Anschluss QOD (Ausgangsentladung) `[zu prüfen]`.
        Strom: der Ring ist per Software auf 25 % gedeckelt (etwa 0,6 A, Ring-und-Hauptknopf); Vollweiß wäre 2,4 A (Ein/Aus 5.5). Dauerstrom von U6 gegen den PTC `[zu prüfen]`.
    *   D1, D2: Dioden (Schottky, klein) als ODER an `ON` von U6: D1 von GPIO 21 (ESP32), D2 von Pi GPIO 23. 100 kΩ nach Masse an `ON` (Standard „aus“). Durchlassspannung gegen die Einschaltschwelle von U6 `[zu prüfen]`.
        **Begründung:** Freigabe „ESP32 oder Pi-GPIO“ (P-HW2), damit der Pi den Leser-Fehler (rot, langsam blinkend) auch zeigt, wenn der ESP32 hängt (Review H7 Punkt 2).
    *   U7 **74AHCT125**: ein Chip mit vier Gattern, je Gatter ein /OE (aktiv low). Gatter 1 und 2: Eingang vom ESP32 (GPIO 1 = Daten, GPIO 2 = Takt) über je 330 Ω (Ein/Aus 3.4, Zeile 164). Gatter 3 und 4: Eingang vom Pi (GPIO 10 und 11). Ausgänge 1Y und 3Y zusammen auf `RING_DI`, 2Y und 4Y zusammen auf `RING_CI`.
        Eingänge der Pi-Gatter 10 kΩ nach Masse (ein offener Eingang schwingt). Versorgung: **aus `5V_RING`** (hinter U6), 100 nF am VCC (Bestellliste: 100 nF).
    *   Q1 Inverter (2N7000-Klasse als SMD, SOT-23, z. B. 2N7002-Klasse): Gate = `RING_SEL` (GPIO 4), Drain = `OE_ESP_N` mit 10 kΩ nach `5V_RING`. Die Pi-Gatter: `OE_PI_N` = `RING_SEL` direkt. 100 kΩ Pull-down an `RING_SEL` (Standard: Pi treibt).
        Das ist die Schaltung der Bestellliste (Zeilen 316 bis 319: „Gatter 1 und 2 am invertierten GPIO 4, Gatter 3 und 4 direkt am GPIO 4“). 2N7000 mit 10 kΩ liegt im Korb; die Gatterfunktion ist **zu prüfen** (M8).
        **3,3-V-Gate:** Die 2N7000 hat eine Schwelle bis 3 V `[aus Kenntnis, zu prüfen]`. Bei 0,5 mA Last (10 kΩ an 5 V) genügt wenig. Das SMD-Gegenstück **ist nicht das gemessene Teil**; ein Typ mit niedriger Schwelle ist vorzuziehen. `[zu prüfen]`
    *   R_RDI, R_RCI: 10 kΩ nach Masse an den Ring-Anschlüssen DI und CI (Ein/Aus 3.4).
*   **Verhalten (Entwurf nach P-HW2):**
    *   Ring aus (U6 offen): U7 ist unbestromt. Seine Ausgänge sind dann hochohmig, die 10 kΩ ziehen DI und CI nach Masse. Das ist „neutral“, ohne dritten Zustand.
        **Ob die AHCT125-Ausgänge unbestromt wirklich hochohmig sind und ob die Eingänge 3,3 V ohne VCC aushalten, ist `[zu prüfen]`** (Datenblatt; Rückspeisung über die Eingangsdioden, Review H7 Punkt 3). M8 prüft Ringstrom und Flackern.
    *   Standard „Pi“: `RING_SEL` low. Der ESP32 setzt `RING_SEL` nur für das Lauflicht (GPIO 4 hoch = ESP32).
    *   Im Tiefschlaf: GPIO 4 und GPIO 21 gehalten auf low (Ein/Aus 4.4c). Ohne Strom am ESP32 ziehen die 100-kΩ-Widerstände nach Masse.
    *   Kein Zustand lässt beide Quellen zugleich treiben (nie zwei Quellen, Ein/Aus 3.4).
*   **Ersetzt den Pegelwandler vom Breadboard:** Der SN74AHCT125N auf Box 1 (Ring-und-Hauptknopf, Verdrahtung) wird durch U7 ersetzt. Die Pi-Gatter laufen dann hinter derselben Weiche.
*   **Zum Datenblatt:** Beim SN74AHCT157 sind gesperrte Ausgänge tief, nicht hochohmig (Bestellliste Zeile 126). Darum wurde der 157 aus dem Korb genommen (14.12.).
*   **Stern-Elko / Anlaufstoß:** Der Einschaltstoß mit 1000 µF am Verstärker und der Einbruch bei Pi-Start plus Ring plus Bass ist **M11** (Ein/Aus 10.3, Review Messung 7). Ob am Stern ein zusätzlicher Elko hilft, folgt daraus `[zu prüfen]`.

### 3.9 Block B9: Buchsen-Platine (eigene kleine Platine, P-HW6, HW2)

*   Gleiche Bestellung wie die Träger-Platine (Ladestations-Entwurf 4.5, Zeilen 168 bis 181).
*   **Inhalt:** USB-C-Buchse (Typ offen, B-028: Kandidaten Electrokit 41036209, SCCC 6-Pin SMD), zwei Widerstände 5,1 kΩ an CC1 und CC2, Lötflächen für VBUS und GND (dicke Litze zum PiSugar), Abgriff `VBUS_IN` für J_LADE.
    Option (DNP-Plätze): TVS 5 V und 10 kΩ Entladewiderstand (Abschnitt 3.7).
*   **Form:** breiter als der Buchsenraum, von innen eingesetzt, Schulter hält 8 bis 20 N (P-HW6). **Maße, Buchsentyp, Schulter offen** (T0, nach Messung der gekauften Buchse). Keine Layoutfreigabe vor T0.
*   Anschluss am PiSugar (Lötpads oder USB-C-Eingang) ist am Muster festzulegen (Ladestations-Entwurf Abschnitt 9, Punkt 3).

### 3.10 Block B10: Hall-Schalter (nur Platz, HW3)

*   Der Hall-Schalter **entfällt** (HW3). Als Absicherung bleibt ein **unbestückter** Anschluss J_HALL (3,3 V, GND, OUT) und ein Platz für einen Pull-up 10 kΩ (DNP), falls LPCD durch den Deckel nicht reicht (M4).
*   **Pin:** GPIO 6. Wecken nur mit EXT0 (Review H8: der Ausgang zieht bei Magnet nach **low**, EXT1 `ANY_HIGH` weckt dann nicht). Äußerer Pull-up, nicht der interne. Der Hall-Schalter säße im Deckel, Leitungen radial von der Antenne weg (M6).
*   **Bestückt wenn:** M4 zeigt, dass LPCD den Tonie durch den Deckel nicht sicher erkennt, **und** M6 zeigt, dass der Hall-Schalter neben dem Magneten im Deckel nicht dauernd ausgelöst ist.
    Der Magnet im Deckel (HW3) hielte den Schalter dauernd ausgelöst; Reihenfolge laut H16 (erst Test 5b, dann M6).

---

## 4. Variantentabelle (Bestückungsoptionen)

„Messung X = Ja/Nein“ nach dem Wortlaut in `docs/betrieb/messungen/`.

| # | Stelle | Option und Mechanismus | Bestückt wenn … |
|---|---|---|---|
| V1 | Regler U3 | **R-BB:** Buck-Boost TPS63900-Klasse (Footprint WSON 2,5 × 2,5 mm). **R-LDO:** LDO TPS7A02-Klasse (SOT-23-5 o. ä.). Beide Footprints auf der Platine, jeweils eine bestückt. `[zu prüfen]` ob sich zwei Footprints platzsparend teilen lassen | **M3 = Ja** (Summe PiSugar + Wächter ≤ 3 mA) **und** M2 zeigt Spannung über 3,0 V: dann R-LDO, wenn sein Ruhestrom mit 20 µA Last kleiner ist und der Dropout bis 3,3 V Abschaltung stört nicht. Sonst R-BB. M3 entscheidet über den Ruhestrom |
| V2 | Wächter U2 | **S1** Supervisor-IC fest, **S2** Komparator mit Widerständen. Schwellen durch Widerstandswerte (S2) oder Typ (S1) | **M2** (Verhalten von Pad 2 bei leerem Akku, Strom bei 3,0 V). Ziel: aus 3,2 bis 3,3 V, an ab 3,5 V (HW7). Ergibt M2, dass der PiSugar Pad 2 bei leerem Akku selbst abschaltet, bleibt der Wächter trotzdem (Review H1 Punkt 3) |
| V3 | TVDD | **B:** SJ_TVDD auf `V33W`, U4 und C_TVDD-Anteil nicht bestückt. **A:** SJ_TVDD auf `TVDD_5V`, U4 + Spulen/Kondensatoren bestückt | **B**, wenn M0 Ja: 3,3 V reicht mit Reserve (mind. 5 mm) über Deckel + Chiphöhe für Tonie **und** NTAG. **A**, wenn M0 Nein. Dann auch F1 größer, M2 mit der Last von A (≥ 0,6 A in 10-ms-Pulsen) und M3 mit dem Wandler |
| V4 | PhotoMOS U5 | **SMD-Gegenstück** oder DIP-4 (THT) von Hand. R_P1, R_P2, R_P3 nach M1 | **M1 = Ja** (ein Puls ≤ 500 ms oder „kurz, Pause, lang“ weckt 20 von 20). Werte von R_P2 aus dem gemessenen LED-Strom. M1 = Nein: U5, R_P1, R_P2, R_P3 unbestückt (ESP32 kann nicht wecken, Konzept ohne E2-3) |
| V5 | USB | **U0:** nur Kabel ohne VBUS, J_USB_* und Schalter unbestückt. **U1:** USB-Schalter + J_USB_PI + J_USB_ESP + Freigabe-Leitung bestückt | **U0**, wenn M7 Ja (Pi sieht den ESP32, in den Pi fließen < 10 µA, Pi-3,3-V-Schiene < 0,3 V, **auch bei schlafendem ESP32**). **U1**, wenn M7 Nein in dieser Richtung |
| V6 | Weiche | U7 74AHCT125 + Q1 + D1/D2 bestückt. **Alternative** bei M8 Nein: anderer Baustein mit hochohmigem Ausgang oder Umbau | **M8 = Ja** (60 min ohne Flackern oder Lesefehler; Umschalten ohne sichtbares Flackern über ein Bild; neutral = Ring dunkel; Ringstrom < 10 µA). Sonst Weiche umbauen |
| V7 | Ring-Schalter U6 | TPS22918-Klasse bestätigen. Kappenwerte CT/QOD nach M8. **Alternative** bei M8 Nein: P-MOSFET mit NPN (Bestellliste, Variante C) mit eigenem Footprint nicht eingeplant | **M8 = Ja** für den Ringstrom bei offenem Schalter < 10 µA |
| V8 | Hall J_HALL | J_HALL, Pull-up bestückt oder nicht | **M4 = Nein** (weniger als 10 von 10 Auflegen erkannt oder mehr als 3 Fehlweckungen je Tag) **und** M6 = Ja. Sonst unbestückt (HW3) |
| V9 | Sicherung F1 | 0,5 A bei TVDD B; größer bei A | **M2** (Spannungsabfall am PTC, Spitzenstrom) und V3. Wert nach der Last |
| V10 | Abgriff `STROM_IN`, TVS, R_DIS | Abgriff an der Buchse oder am Pad 8. TVS und 10 kΩ auf Buchsen-Platine (Vorschlag) oder auf der Träger-Platine (DNP-Plätze) | Review **„Messung 2“**, T8, M13: Rückspeisung an Pad 8 im Akkubetrieb, Abklingzeit, Leerlaufspannung. Sitz entscheidet Tobias (Ladestations-Entwurf Zeilen 179 bis 181) |
| V11 | Hauptknopf-Teiler R_H1/R_H2, R_H3 | Werte nach Messung. R_H3 + Pad zum Pi nur für den Rückfall | **B-096** (Pegel und Pull des BTN-Pads). R_H3 bestückt, wenn **M12** zeigt, dass `Hauptknopf(lang)` über `pisugar-server` nicht ankommt |
| V12 | Reset Q2 | **RST-1:** EN der SuperMini. **RST-2:** Regler-/Wächter-EN | RST-1, wenn EN der SuperMini auf einem Pad liegt. Sonst RST-2 (`[zu prüfen]` am Exemplar, SuperMini-Probe) |
| V13 | SuperMini-Landeplatz | Randpins + Unterseiten-Lötflächen **oder** flächig. Pinzahl des Landemusters nach Exemplar | Am Exemplar (Review Messung 5: welche Pads gibt es wirklich) |
| V14 | TVDD_EN, GPIO 5 | Nur bei A genutzt | wie V3 |
| V15 | USB-Schalter-Freigabe | Hardware (VBUS_SENSE) oder GPIO 7 | nur bei U1 |
| V16 | Maße, Lochbild, Stecker-Lage | Platinengröße, Befestigung, Lage der Stecker | **CAD B-113**, T0 der Buchsen-Platine. Keine Layoutfreigabe vorher |

**Variantenkombinationen:** V3 (TVDD) hat die größte Wirkung auf die Teile (U4, F1, M2-Last). Eine Platine mit beiden Footprints (B und A) deckt beide Messausgänge ab; im Fall B bleibt U4 mit seinen Passiven unbestückt, der Platz ist verloren.

---

## 5. Pinplan

### 5.1 ESP32 (SuperMini), Hauptplan (mit den Unterseiten-Lötflächen)

Strapping und Reservierte werden gemieden: GPIO 0, 3, 45, 46 (Strapping; GPIO 3 bleibt offen), 19/20 (USB), 43/44 (UART0, hier nur in Plan R), 48 (LED der SuperMini) (Ein/Aus 5.6, Zeilen 293 bis 294).
Wecken aus dem Tiefschlaf nur über RTC-Pins (GPIO 0 bis 21); gehaltene Ausgänge ebenfalls.

| GPIO | Funktion | Art | Lage am Board | Quelle |
|---|---|---|---|---|
| 1 | Ring-Daten (zweiter SPI-Host) → 330 Ω → U7 | Ausgang, im Schlaf gehalten low | Rand | Ein/Aus 5.6; `probe_pins.h` |
| 2 | Ring-Takt → 330 Ω → U7 | Ausgang, gehalten low | Rand | dort |
| 4 | `RING_SEL` (hoch = ESP32 treibt den Ring) | Ausgang, gehalten low, 100 kΩ Pull-down | Rand | dort |
| 5 | `TVDD_EN` (nur Variante A); sonst frei (ADC Akku, optional, H8) | Ausgang, gehalten low | Rand | Ein/Aus 5.3, 5.6 |
| 6 | Hall (nur Option V8, EXT0) | Eingang | Rand | **neu**, Hall entfällt (HW3) |
| 7 | USB-Schalter-Freigabe (nur Option V15) | Ausgang | Rand | **neu** |
| 8 | PN5180 RST | Ausgang | Rand | `config.example.h` |
| 9 | PN5180 BUSY | Eingang | Rand | dort |
| 10 | PN5180 NSS (FSPI) | Ausgang | Rand | dort |
| 11 | PN5180 MOSI (FSPI) | Ausgang | Rand | dort |
| 12 | PN5180 SCK (FSPI) | Ausgang | Rand | dort |
| 13 | PN5180 MISO (FSPI) | Eingang | Rand | dort |
| 14 | PN5180 IRQ (Weck, aktiv hoch, EXT1) | Eingang | **Unterseite** | `probe_pins.h`; Ein/Aus 5.6 |
| 15 | `STROM_IN` (Teiler 100k/150k, Weck, EXT1) | Eingang | **Unterseite** | dort |
| 16 | `HAUPT_IN` (Hauptknopf, Weck, EXT1) | Eingang | **Unterseite** | **neu** (vorher Hall) |
| 17 | `VBUS_SENSE` (Teiler 100k/150k, Weck, EXT1) | Eingang | **Unterseite** | `probe_pins.h` |
| 18 | `PAD10` (PhotoMOS-LED) | Ausgang, gehalten **low** | **Unterseite** | dort |
| 21 | `RING_FET` (Freigabe von U6 über D1) | Ausgang, gehalten low | **Unterseite** | dort |
| 3 | offen | – | Rand | Strapping |
| 0, 45, 46 | gemieden | – | – | Strapping |
| 19, 20 | USB-Buchse der SuperMini | – | nur an der USB-C-Buchse `[zu prüfen]` | Review H6 |
| 43, 44 | frei (UART0); nur in Plan R für den Ring | – | Rand | Review H6 |
| 48 | LED der SuperMini | – | – | Ein/Aus 5.6 |
| EN | Reset von Q2 | Eingang | `[zu prüfen]` | P-HW5 |

*   **Wach-Maske (EXT1, `ANY_HIGH`):** GPIO 14, 15, 16, 17 sind alle aktiv hoch. Das entspricht Ein/Aus 4.4 (Maske und Pegel) und P-HW3 (EXT1 reicht, weil der Hall-Schalter entfällt).
    Ausnahme: Der Hall-Schalter in V8 bräuchte EXT0.
*   **Zahl der Pins:** Die Funktionen ohne Optionen sind 14 (Variante B) oder 15 (Variante A, mit GPIO 5), dazu optional GPIO 6 und 7. `probe_pins.h` belegt genau diese Pins für die Messungen M0 bis M8; die Messungen gelten also für diesen Plan.

### 5.2 Passt der Plan auf die Randpins allein? (Review H6)

Randpins der SuperMini nach Review H6 (`[Web]`): 5V, GND, 3V3, TX (43), RX (44), GPIO 1 bis 13. Ohne das Strapping-GPIO 3 sind es **14 nutzbare Pins**.
Gebraucht: PN5180 7 (RST, BUSY, NSS, MOSI, SCK, MISO, IRQ), Ring 4 (Daten, Takt, SEL, FET), Pad 10 1, Eingänge 3 (STROM_IN, VBUS_SENSE, HAUPT_IN) = **15 ohne TVDD_EN, 16 mit**.

| Fall | Bedarf | Randpins ohne GPIO 3 | Randpins mit GPIO 3 |
|---|---|---|---|
| TVDD B, ohne Optionen | 15 | 14: **fehlt 1** | 15: **geht auf, ohne Reserve** |
| TVDD A | 16 | 14: fehlt 2 | 15: fehlt 1 |
| mit Option Hall und/oder USB-Schalter | 16 bis 17 | fehlt | fehlt |

**Folge:** Mit den Randpins allein geht nur Variante B, ohne Option, und nur mit GPIO 3 als Nutzpin (ein Strapping-Pin). Zusätzlich müssen alle Weck-Eingänge (IRQ, STROM_IN, VBUS_SENSE, HAUPT_IN) und die gehaltenen Ausgänge (Pad 10, RING_FET, RING_SEL) auf RTC-Pins (GPIO 1 bis 13 sind RTC-fähig, 43/44 nicht).
Ring-Daten und -Takt dürfen auf 43/44 (nicht RTC, aber im Schlaf neutral durch die Weiche).
**Das spricht für das flächige Auflöten (HW2) und die Unterseiten-Pads.** Plan R (nur Rand, nur Variante B) ist ein **Notplan**, keine zweite Platine.

**Plan R (Notplan), wenn Unterseiten-Lötflächen nicht tauglich:**
IRQ → 4, STROM_IN → 5, VBUS_SENSE → 6, HAUPT_IN → 7, PAD10 → 1, RING_FET → 2, RING_SEL → 3 (Strapping, Pull-down, `[zu prüfen]`), Ring-Daten → 43, Ring-Takt → 44; PN5180 auf 8 bis 13 unverändert.
Das ändert Firmware (`probe_pins.h`, `config`), den Bestückungsplan und die Leiterplatte; **die Messungen M0 bis M8 wurden mit dem Hauptplan gemacht**. Risiko bei 43/44: Die ROM-Ausgabe auf UART0 kann beim Start auf Takt und Daten laufen. Der Ring ist dann stromlos, ein Fehlstart ist unsichtbar. `[zu prüfen]`

### 5.3 Pi-Seite

Quelle: Stückliste Teil 2 (Zeilen 422 bis 449, Stand 3.24), `ring-und-hauptknopf.md`, Review H18.

| Funktion | GPIO | Pin | Stand |
|---|---|---|---|
| PiSugar 5 V / GND (Federstifte) | – | 2, 4, 6, 9 | wie gehabt |
| PiSugar I²C SDA / SCL | 2 / 3 | 3 / 5 | wie gehabt |
| Verstärker SD_MODE | 4 | 7 | wie gehabt; mit HW9 mit großem Widerstand (Abschnitt 8) |
| Taste Vor / Zurück | 5 / 6 | 29 / 31 | wie gehabt |
| **Ring Daten (MOSI, SPI0) → Träger-Platine U7 Gatter 3** | **10** | **19** | **geändert** (vorher über den Pegelwandler am Breadboard) |
| **Ring Takt (SCLK, SPI0) → Träger-Platine U7 Gatter 4** | **11** | **23** | **geändert** |
| UART TX / RX (Debug) | 14 / 15 | 8 / 10 | wie gehabt, frei halten |
| Encoder A / B / Taster | 17 / 27 / 22 | 11 / 13 / 15 | wie gehabt |
| I²S BCLK / LRCLK / DOUT | 18 / 19 / 21 | 12 / 35 / 40 | wie gehabt (DAC parallel) |
| Kopfhörer: Stecker erkannt | 26 | 37 | wie gehabt |
| **Ring-Freigabe `RING_EN_PI` → D2 → U6** | **23** | **16** | **neu** |
| **Reset ESP32 `ESP_RESET` → Q2** | **24** | **18** | **neu** |
| **Hauptknopf `HAUPT_PI` (nur Rückfall V11, R_H3)** | **25** | **22** | **neu**, optional |
| GND zur Träger-Platine | – | zwei GND-Pins | neu |
| USB (ESP32): 3 Adern ohne VBUS an den USB-A-Port | – | USB-A | wie M7 |

*   **Pi 3,3 V** wird von der Träger-Platine **nicht** gebraucht (Weiche und Reset brauchen keinen).
*   **Boot-Pulls der Pi-Pins (`[aus Kenntnis, zu prüfen]` im BCM-Datenblatt):** GPIO 9 bis 27 haben beim Start Pull-down, GPIO 0 bis 8 Pull-up. GPIO 23, 24, 25 starten also tief. Ein Pin aus 0 bis 8 würde den Reset auslösen oder den Ring einschalten, wenn der Pi bootet. **Darum 23, 24, 25.** Zusätzlich 100 kΩ Pull-down am Gate von Q2 und an `ON` von U6.
*   **„Frei“ in der Stückliste (Zeile 448): GPIO 7, 8, 9, 12, 13, 16, 23, 24, 25.** GPIO 7, 8, 9 sind mit eingeschaltetem SPI0 **nicht** frei (CE1, CE0, MISO gehören dem Treiber; `[zu prüfen]`: `spidev0.0`, ob `dtparam=spi=on` beide Chip-Selects belegt).
    Echt frei bleiben 12, 13, 16 (Platzhalter in der Beispielkonfiguration belegen 12/13 noch als Drehregler und 26 als `pin_haupt`, Review H18 Punkt 3).
*   **Offener Widerspruch zur Konfiguration:** `pin_haupt = 26` in `tobibox.mac.example.toml` kollidiert mit dem Kopfhörer (GPIO 26). Hier gelöst: **GPIO 25** (Konfiguration nachziehen, nicht Teil dieses Dokuments).

### 5.4 Konflikte (offen benannt)

| # | Konflikt | Auflösung im Entwurf | Wer muss nachziehen |
|---|---|---|---|
| K1 | **Ring am Pi:** `ring-und-hauptknopf.md` und Stückliste 3.24 sagen **SPI0, GPIO 10/11** (an Box 1 gebaut, B-063). Ein/Aus 5.6 (Zeile 308) und 3.1 sagen **GPIO 23/24, Bit-Bang**. | Der Entwurf folgt **SPI0 (10/11)**, weil gebaut und bestätigt. 23/24 werden **neu belegt** (RING_EN_PI, ESP_RESET). | Ein/Aus-Entwurf Text 3.1 und 5.6 (Doku), nur Doku |
| K2 | **Hall-Pin:** GPIO 16 war Hall (Ein/Aus 5.6). Hall entfällt (HW3). | GPIO 16 nimmt `HAUPT_IN` (Hauptknopf, Weg B). Hall-Option rückt auf GPIO 6. | `probe_pins.h` (Firmware-Messproben) und `config.example.h` |
| K3 | **Hauptknopf:** Ein/Aus 4.3 und 5.6 (Zeilen 200 bis 202, 292) sagen „parallel zum Taster, unabhängig, Teiler an Pad 10“. Weg B vom 01.12. (`pisugar-wecker.md`, Zeilen 109 bis 111) sagt „parallel zu **BTN**, der ESP32 liest dieselbe Leitung als Weckquelle“. Review H10 und HW5 sagen „am Pi-GPIO nur über Teiler“. | **BTN** (Weg B), mit Teiler zum ESP32 (GPIO 16) **und** optional zum Pi (GPIO 25). Pad 10 bleibt allein beim PhotoMOS. **BTN ist als Pad-Nummer `[zu prüfen]`** (die Pad-Tabelle nennt Pad 9 „Sondertaste“; ob das die Leitung des BTN-Tasters ist, ist nicht belegt). | Ein/Aus-Entwurf 4.3/5.6; B-096 |
| K4 | **Weiche:** Ein/Aus 3.4 nennt drei Zustände (ESP32, Pi, neutral) und den 74AHCT157 als Möglichkeit. P-HW2 und Bestellliste (14.12.): Weiche aus der geschalteten Ring-Schiene, Vorgabe „Pi“, ein Signal, 74AHCT125 + 2N7000. | **P-HW2 und Bestellliste** (Abschnitt 3.8). M8-Text nennt „74AHCT125/157-Klasse“ und „hochohmig“. Stimmt für den 125. | M8-Anleitung `m8.md` (Hinweis auf 157 streichen) |
| K5 | **Ring-Schalter:** Ein/Aus 5.5 sagt Freigabe vom ESP32 allein. P-HW2: „ESP32 oder Pi-GPIO“. | Dioden-ODER D1/D2 (3.8). | Ein/Aus-Entwurf 5.5 |
| K6 | **GPIO 5:** Ein/Aus 5.6 reserviert GPIO 5 für „Enable Wandler oder ADC“. | Enable-Pin nur bei A; ADC nur bei B und nur optional (H8). | – |
| K7 | **SD_MODE:** PSP 3.2.6 und Punkt 28 sehen 1 kΩ zwischen GPIO 4 und SD_MODE vor. HW9 verlangt einen **großen** Widerstand (L+R)/2 (H22). | HW9 (Abschnitt 8). | Stückliste PSP 3.2.6 |
| K8 | **Mono vs. Stereo:** Stückliste Punkt 5 und „Mono ist Absicht“ widersprechen HW9 (Stereo am Kopfhörer). | HW9 gilt. Die Software-Mono-Mischung entfällt (HW9). | Stückliste (Teil der Bereinigung H25) |
| K9 | **TVS und 10 kΩ:** „Buchsen-Platine oder Träger-Platine“ ist im Ladestations-Entwurf offen. | Vorschlag Buchsen-Platine, DNP-Plätze auf der Träger-Platine (3.7). | Entscheidung Tobias |
| K10 | **GPIO 7/8/9 „frei“** in der Stückliste, mit SPI0 aber belegt. | Nicht benutzt (5.3). | Stückliste |
| K11 | **M7-Text:** Der Eintrag „Ideal-Diode-Rückfall (Plan)“ (Ein/Aus 10.3, M7; Review H25) verweist auf ein entferntes Teil. | Rückfall ist der USB-Schalter (U1, V5). | Ein/Aus-Entwurf |
| K12 | **Hall-Pin im Probe-Code:** `probe_pins.h` belegt weiter `PIN_HALL = 16`. | Messungen M0 bis M8 sind davon unberührt (M6 ist die einzige Hall-Messung). | `probe_pins.h` ist Firmware, nicht dieses Dokument |

---

## 6. Steckverbinder der Platine

Stecker-Typen und Lage sind **offen** (CAD B-113). Hier nur die Belegung. Strombelastbare Stecker für 5 V (≥ 3 A) sind nötig; Typ `[zu prüfen]`.

| Stecker | Gegenseite | Pins (Reihenfolge Vorschlag) |
|---|---|---|
| **J_PS_PWR** | PiSugar Pad 11 und Pad 1 | 5V_STERN (Pad 11), 5V_STERN, GND_STERN (Pad 1), GND_STERN (zwei Adern je Pol, Stromreserve) |
| **J_PS_SIG** | PiSugar Pad 2, Pad 10, BTN-Pad | BAT_RAW (Pad 2), PAD10 (Pad 10), BTN (Pad 9 `[zu prüfen]`), GND |
| **J_ESP** (Landemuster) | ESP32-S3 SuperMini | Rand: 3V3, GND, 5V (unverbunden), GPIO 1 bis 13, 43, 44. Unterseite: GPIO 14, 15, 16, 17, 18, 21. EN `[zu prüfen]`. Maße am Exemplar |
| **J_PN** | PN5180-Modul (Kabel) | +5V (PN_5V), +3.3V (V33W), GND, RST (8), NSS (10), MOSI (11), MISO (13), SCK (12), BUSY (9), IRQ (14); GPIO/AUX/REQ am Modul offen |
| **J_RING** | LuMini-Ring | 5V_RING, GND, DI, CI (Ring-und-Hauptknopf, Verdrahtung: 5V, GND, DI, CI) |
| **J_PI** | Pi-Header (Litzen) | RING_DI_PI (GPIO 10, Pin 19), RING_CI_PI (GPIO 11, Pin 23), RING_EN_PI (GPIO 23, Pin 16), ESP_RESET (GPIO 24, Pin 18), HAUPT_PI (GPIO 25, Pin 22, nur DNP-Rückfall), GND (zwei Adern, z. B. Pin 6 und 14 `[zu prüfen]`) |
| **J_USB_PI** (nur U1) | Pi USB-A | GND, D+, D−, VBUS **offen** |
| **J_USB_ESP** (nur U1) | SuperMini USB-C | GND, D+, D−, VBUS **offen** |
| **J_K1** | Hauptknopf (Arcade, 27,1 mm) | zwei Adern, gleichwertig (K1 zwischen BAT_F und BTN) |
| **J_LADE** | Buchsen-Platine | VBUS_IN (Abgriff), GND |
| **J_AMP** | MAX98357A (Verstärker) | 5V_STERN, GND_STERN (1000 µF am Verstärker, nicht hier) |
| **J_DAC** | Kopfhörer-Platine / PCM5102A | 5V_STERN, GND_STERN |
| **J_HALL** (nur V8) | Hall-Schalter im Deckel | 3V3 (V33W), GND, OUT (GPIO 6) |
| **J_BOOT / J_RST** | Taster / Brücke | GPIO 0 nach GND, EN nach GND (`[zu prüfen]`) |
| TP (Messpunkte) | – | BAT_RAW, BAT_F, V33W, 5V_STERN, GND, RING_SEL |

*   **Kopfhörer-Anschlüsse nicht hier:** Die Kopfhörer-Platine (Abschnitt 8) hängt über eine eigene Leitung am Pi-Header (I²S, GPIO 4/26, 3,3 V) und über J_DAC am 5-V-Stern.

---

## 7. Bauteilliste (BOM) je Träger-Platine

Mengen je Platine. **Zwei Platinen** (Box 1 und Box 2), dazu Reserve laut Brief offen. Bauform und Wert sind Vorschläge. Spalte „V“ nennt die Variante aus Abschnitt 4.
Alle LCSC-Nummern: **[LCSC suchen]**. „Basic“ = bevorzugter Fertigungsbestand beim Hersteller (nicht geprüft).

| Ref | Bauteil | Wert / Typ | Bauform | Menge | V | Bemerkung |
|---|---|---|---|---|---|---|
| F1 | PTC-Sicherung | 0,5 A Halt (B) / größer (A) | SMD 1206 o. ä. | 1 | V9 | Innenwiderstand `[zu prüfen]` |
| F2 | PTC-Sicherung | 1,1 A Halt | SMD 1812 o. ä. | 1 | – | Ring-Zweig; `[zu prüfen]` |
| U2 | Spannungswächter | S1 oder S2 | SOT-23 / SC70 | 1 | V2 | Typ offen |
| U3 | Regler 3,3 V | R-BB oder R-LDO | WSON 2,5 × 2,5 / SOT-23-5 | 1 | V1 | Typ offen |
| U4 | Boost 5 V mit Enable | TPS61xxx-Klasse | `[zu prüfen]` | 1 oder 0 | V3 (nur A) | Spule, Kondensatoren, Dioden je Datenblatt |
| U5 | PhotoMOS | AQY212EH-SMD / TLP175A-Klasse | SOP-4 | 1 | V4 | **nicht das gemessene Teil** (DIP-4) |
| U6 | Lastschalter | TPS22918DBVR | SOT-23-6 | 1 | V7 | Bestellliste Teil 6 |
| U7 | Weiche | SN74AHCT125 | SOIC-14 / TSSOP-14 | 1 | V6 | Bestellliste: DIP-14 aus Charge 1 (Messung) |
| U8 | USB-Schalter | FSUSB42/TS3USB221-Klasse | UQFN / MSOP | 0 oder 1 | V5 (nur U1) | Typ offen |
| Q1 | N-FET Inverter | 2N7002-Klasse | SOT-23 | 1 | V6 | **nicht die 2N7000 (TO-92)** |
| Q2 | N-FET Reset | 2N7002-Klasse | SOT-23 | 1 | V12 | |
| D1, D2 | Schottky-Diode | klein, 30 V | SOD-323 | 2 | V6 | ODER der Ring-Freigabe |
| D_TVS | TVS 5 V | `[zu prüfen]` | SOD-323 / SMA | 0 oder 1 | V10 | DNP-Platz |
| R_DIS | 10 kΩ | | 0603 | 0 oder 1 | V10 | DNP-Platz |
| R_V1, R_VS1 | 100 kΩ 1 % | | 0603 | 2 | – | oben, VBUS_SENSE und STROM_IN |
| R_V2, R_VS2 | 150 kΩ 1 % | | 0603 | 2 | – | unten |
| C_V, C_VS | 10 nF | | 0603 | 2 | – | |
| R_H1, R_H2 | Teiler Hauptknopf | `[zu prüfen]` (Beispiel 100 kΩ / 220 kΩ) | 0603 | 2 | V11 | Werte nach B-096 |
| R_H3 | 10 kΩ | | 0603 | 0 oder 1 | V11 | DNP, Rückfall Pi |
| R_P1 | 1 kΩ | | 0603 | 1 | V4 | BAT → PhotoMOS |
| R_P2 | 330 Ω | | 0603 | 1 | V4 | LED-Vorwiderstand |
| R_P3 | 100 kΩ | | 0603 | 1 | V4 | LED-Seite nach Masse |
| R_E1, R_E2 | 330 Ω | | 0603 | 2 | V6 | ESP32 → Gatter 1 und 2 |
| R_RDI, R_RCI | 10 kΩ | | 0603 | 2 | V6 | Ring-Eingänge nach Masse |
| R_PI1, R_PI2 | 10 kΩ | | 0603 | 2 | V6 | Pi-Gatter-Eingänge nach Masse |
| R_Q1 | 10 kΩ | | 0603 | 1 | V6 | Drain von Q1 nach 5V_RING |
| R_SEL, R_ON, R_G2, R_GD | 100 kΩ (SEL, ON, Gate-Reset) | | 0603 | 3 | – | Pull-down |
| R_G1 | 1 kΩ | | 0603 | 1 | V12 | Gate Q2 |
| R_SER | Serienwiderstände ESP32-Pins der Teiler | `[zu prüfen]` | 0603 | 3 (DNP) | – | Rückspeisung, 3.2 |
| C_IN, C_OUT | ≥ 100 µF niedriger ESR | `[zu prüfen]` | 1210 / Polymer | 2 | V1 | |
| C_TVDD | ≥ 100 µF | `[zu prüfen]` | 1210 / Polymer | 1 | V3 | am Pin +5V |
| C_7 | 100 nF | | 0603 | 1 | V6 | VCC von U7 |
| C_x | Abblock-/Hilfskondensatoren je Chip | je Datenblatt | 0603 | ca. 8 | – | `[zu prüfen]` |
| SJ_TVDD | Lötbrücke 3-Pad | | – | 1 | V3 | |
| SJ_3V3 | Lötbrücke | | – | 1 | – | Flash-Weg |
| SJ_M1, SJ_M2 | Lötbrücke / 0 Ω | | 0603 | 2 | – | Messbrücken M3 |
| J_* | Stecker (Abschnitt 6) | `[zu prüfen]` | THT / SMD | ca. 8 | – | CAD offen |
| TP | Messpunkte | | – | 6 | – | |
| **Buchsen-Platine** | USB-C-Buchse + 2 × 5,1 kΩ + Lötflächen | B-028 | | 1 je Box | – | eigene Platine, Abschnitt 3.9 |

*   Die Mengen für „0 oder 1“ hängen an V3, V5, V10, V11. Das Layout enthält alle Footprints; die Bestückungsliste für den Hersteller (BOM/CPL) wird erst nach Tor T1 und Review erstellt.
*   Teile **ohne Messung am gleichen Teil:** U5 (SMD), Q1 und Q2 (SMD statt 2N7000), U7 (SOIC statt DIP-14), D1, D2, F1, F2, C_IN/C_OUT. Sie sind am Muster zu prüfen, nicht nur am Datenblatt.

---

## 8. Kopfhörer: Vorschlag eigene Platine

**Vorschlag:** Die Kopfhörer-Schaltung kommt auf eine **eigene kleine Platine** („Kopfhörer-Platine“, KH), nicht auf die Träger-Platine.

**Gründe:**
1.  **Zeit und Entscheidungen:** Die Träger-Platine hängt an M0 bis M8. Der Kopfhörer hängt an B-103 und B-014 (Buchse durchmessen, Pegel am echten Kopfhörer, Störgeräusche). B-014 ist „später, wenn die Kopfhörer-Erkennung am Breadboard dran ist“ (Backlog). Eine Platine für beides würde die Bestellung der Träger-Platine bremsen.
2.  **Buchse an der Gehäusewand:** Die Buchse sitzt an der Außenwand, die Träger-Platine dort, wo PiSugar und SuperMini liegen. Mit KH-Platine direkt an der Buchse sind die Tonleitungen kurz (Buchse und DAC nah beieinander).
3.  **Störungen (Review H21):** Leser (Strompulse bis 250 mA alle 200 ms), Ring und Boost sind laute Nachbarn. Die Träger-Platine bündelt genau diese. Ein DAC-Modul mit analogem Ausgang gehört nicht daneben.
4.  **Anpassbar:** Ungeklärt ist, welche Kontakte die gekaufte Buchse hat (Review H9: „am gekauften Teil prüfen“). Die KH-Platine kann als Perma-Proto (halbe Größe, ist im Mouser-Korb, Bestellliste Zeilen 321 bis 324) oder Handaufbau starten und erst nach B-103 als Platine kommen. Die Träger-Platine bleibt davon unberührt.
5.  **Gegenargument:** eine Platine mehr, ein Kabel mehr (ca. 8 Adern). Dafür keine Variantenwahl auf der Träger-Platine.

**Inhalt der Kopfhörer-Platine (Vorschlag, alle Werte `[zu prüfen]`):**
*   Buchse: Klinke 3,5 mm stereo THT, zwei Schaltkontakte (Mouser 490-SJ1-3525NG-GR, Bestellliste Zeile 307).
*   Platz für das PCM5102A-Modul (Adafruit PCM5102 I²S-DAC, 485-6250, Bestellliste), parallel an BCLK, LRCLK, DATA (GPIO 18, 19, 21), SCK auf GND (PSP Punkt 27). **XSMT auf high** (Review H9, `[Web]`).
*   **Pegel-Teiler** an den Tonleitungen (fester Hardware-Deckel, PSP Zeilen 385 bis 389), Werte nach Pegelmessung mit dem echten Kopfhörer (B-014).
*   **SD_MODE und Stecker-Meldung getrennt** (Review H9 Punkt 3). **Zwei Zeichnungen, je nach Buchse (B-103):**
    *   **Fall KH-1 (zwei vom Ton isolierte Schaltkontakte, wenn die Buchse sie hat):** Kontakt 1 nach SD_MODE (zieht beim Einstecken nach Masse), Kontakt 2 zu GPIO 26 (mit Pull-up auf 3,3 V des Pi).
    *   **Fall KH-2 (ein Kontakt plus N-FET, Review H9; 5 × 2N7000 im Mouser-Korb für Messung):** Der Kontakt (muss vom Ton isoliert sein, sonst nicht verwendbar `[zu prüfen]`) schaltet über ein Gate (Pull-down 100 kΩ) einen N-FET Q_SD, der SD_MODE nach Masse zieht, und meldet zugleich „Stecker drin“ an GPIO 26. Die Polarität („Kontakt schließt bei Stecker“ oder „öffnet bei Stecker“) ist **offen**, bis die Buchse durchgemessen ist.
        `aktiv_niedrig = true` in `tobibox.mac.example.toml` gilt nur, wenn der Pin bei Stecker tief ist. Hier ist ein Gate-Signal eher hoch bei Stecker. Die Konfiguration ist dann zu ändern (nicht in diesem Dokument).
        Bei einem **Bruch der Leitung** soll die Schaltung zu „Kopfhörer-Grenze gilt“ führen (Entscheidung P, Stückliste 3.17: nicht lesbar = Grenze).
*   **SD_MODE-Widerstand für (L+R)/2 (HW9, K7):** R_MIX zwischen GPIO 4 und SD_MODE. Rechnung aus dem Datenblatt-Fenster (SD_MODE 0,16 bis 0,77 V = Stereo-Mischung): bei 3,3 V Pegel und 100 kΩ intern nach Masse (`[aus Kenntnis, zu prüfen]`) etwa 630 kΩ, nach Review H22 (`[Web, Formel aus dem Datenblatt]`).
    **Vorsicht (H22):** Hat die Verstärker-Platine (Adafruit-Breakout) einen **1-MΩ-Pull-up nach 5 V**, schaltet der Verstärker mit dem großen Widerstand nicht mehr ab (`[gerechnet]` in H22). Dann entweder diesen Pull-up auf der Platine entfernen oder eine andere Stufe. **Welche Verstärker-Platine verbaut ist, ist offen.**
    Die Schaltung wird erst nach dem Durchmessen der Buchse (B-103) festgelegt.
*   **Gesamte Schaltung unter Dienstausfall:** Der N-FET hält den Verstärker stumm, auch wenn der Dienst abgestürzt ist (Stückliste 8.3.6, Review H9).

---

## 9. Offene Punkte und was jede Messung ändert

### 9.1 Offene Punkte (ohne Messung zu klären)

1.  **Wie sitzt die SuperMini?** Randpins reichen nicht (5.2). Flächiges Auflöten oder Drähte an der Unterseite: Exemplar prüfen (Review Messung 5).
2.  **EN der SuperMini erreichbar?** Entscheidet V12 (RST-1 oder RST-2).
3.  **Hauptknopf:** BTN-Pad, Pegel, Pull (B-096); Pi-GPIO ja oder nein (M12).
4.  **Sicherung:** auf der Platine oder am Pad (CAD).
5.  **TVS und 10 kΩ:** Buchsen-Platine oder Träger-Platine.
6.  **Platinengröße, Stecker, Lochbild:** CAD (B-113); Buchsen-Platine nach T0.
7.  **Ring am Pi** ist SPI0; Ein/Aus-Text nachziehen (K1).
8.  **USB:** Fall U0 oder U1 nach M7; ob GPIO 19/20 auf der SuperMini als Lötflächen liegen.
9.  **Verstärker-Platine:** Welcher Typ (Pull-up 1 MΩ?) bestimmt R_MIX (Abschnitt 8).
10. **Weiche und Hauptknopf:** BAT-Spannung zu 3,3-V-Eingängen: Schutzdioden und Rückspeisung (3.2).

### 9.2 Entscheidungen für Tobias

1.  KiCad und JLCPCB mit Bestückung (Brief, Frage 1).
2.  Kopfhörer: eigene Platine (Vorschlag, Abschnitt 8) oder auf die Träger-Platine (Brief, Frage 2).
3.  **Hauptknopf: BTN (Weg B) oder Pad 10** (K3). Der Entwurf folgt Weg B.
4.  SuperMini: flächig auflöten, Notplan R oder anderes Board (5.2).
5.  TVS und Entladewiderstand: Buchsen-Platine oder Träger-Platine (K9).
6.  Sicherung: auf der Platine oder am Pad.
7.  GPIO 25 für `pin_haupt` statt 26 (5.3).

### 9.3 Was jede Messung am Plan ändert

| Messung | Ändert |
|---|---|
| **M0** (Reichweite 3,3 V gegen 5 V) | V3: TVDD B oder A. Bei A: U4 und GPIO 5 bestückt, F1 größer, M2 mit der Last von A, M3 mit Wandler. Bei B: kein U4 |
| **M1** (Pad 10) | V4: U5, R_P1, R_P2, R_P3 (Werte), Impulsfolge. Bei Nein: kein U5 |
| **M2** (Pad 2 unter Last) | V1, V2, V9: Regler, Wächter-Schwellen, Sicherung. Bei Nein: eigene Zelle (Plan ändert sich grundsätzlich) |
| **M3** (Ruhestrom Aus) | V1: LDO oder Buck-Boost; R7 (LED der SuperMini abtrennen); Wandler dauernd an oder geschaltet |
| **M4** (LPCD durch den Deckel) | V8: Hall-Platz bestückt oder nicht |
| **M6** (Hall) | V8, nur wenn M4 Nein |
| **M7** (USB ohne VBUS) | V5: U0 oder U1 (USB-Schalter) |
| **M8** (Ring, Weiche, Lastschalter) | V6, V7: Weiche bestätigen oder umbauen; Ringstrom bei offenem Schalter |
| **M9** (Einschalten bei Strom) | kein Platinenwert; Wartezeit der Firmware (2 bis 3 s, H19) |
| **M10** bis **M15** | keine Wirkung auf die Platine (Zeiten, Helligkeit, RTC) |
| **M11** (5-V-Einbruch) | Stern: Elko am Stern ja oder nein, Leiterbahnbreite |
| **M12** (Hauptknopf am Pi) | V11: R_H3 und GPIO 25 bestückt |
| **M13** (Strom am Eingang, schwache Quelle) | V10: Abgriff `STROM_IN`, 10 kΩ, TVS |
| **Review „Messung 2“, T8** | V10 (siehe M13) |
| **Review „Messung 5“** (SuperMini) | V12, V13: Pads, EN, Ruhestrom |
| **B-096** (BTN-Pegel) | V11: Teilerwerte |
| **B-103 / B-014** (Buchse, Pegel) | Abschnitt 8: Kopfhörer-Schaltung, Teiler, R_MIX |
| **T0** (Buchse messen) | Buchsen-Platine: Maße, Schulter |
| **CAD B-113** | V16: Platinengröße, Stecker, Befestigung |

**Tor T1** (M1, M2, M7, M8 = Ja oder Rückfall steht): nach T1 werden nur Varianten gestrichen, dann Goldfisch-Review und Bestellung (Brief, Abschnitt 4).

---

## 10. Liste „[zu prüfen]“

Alle Werte und Aussagen, die dieser Entwurf **nicht** aus einer Quelle der Repo-Dateien oder einem gelesenen Datenblatt belegt.

**Teile und Datenblattwerte**
1.  Typ von U2, U3, U4, U8 (kein Typ ist am Datenblatt geprüft).
2.  Hysterese von Supervisor-ICs der TPS3839-Klasse gegenüber 0,2 bis 0,3 V.
3.  TPS63900-Klasse: Ausgangsspannung 3,3 V einstellbar, Ausgangsstrom ≥ 150 mA, EN-Pin.
4.  TPS7A02-Klasse: Dropout, Ausgangsstrom.
5.  TPS22918: Maximalstrom (Ring 0,6 A Dauer, PTC 1,1 A), Einschaltschwelle gegen die Dioden (Durchlassspannung), Pins CT und QOD, Verhalten ohne Last.
6.  AQY212EH: Datenblatt (LED-Strom, Sperrstrom); SMD-Gegenstück (Bezeichnung, Verfügbarkeit); LED-Spannung bei 3,3 V mit 330 Ω.
7.  74AHCT125: Eingänge ohne VCC mit 3,3 V (Rückspeisung), Ausgänge unbestromt hochohmig, VIH bei 3,3-V-Eingang, VCC aus `5V_RING`.
8.  2N7000/2N7002: Schwelle bei 3,3 V Gate; SMD-Gegenstück gegen die 2N7000 (TO-92).
9.  TVS: Typ, Leckstrom bei 5,1 V, Klemmspannung gegen die Absolutwerte des PiSugar-Eingangs.
10. PTC F1 und F2: SMD-Typ, Innenwiderstand, Auslösestrom und Haltestrom bei 60 °C im Gehäuse.
11. FSUSB42/TS3USB221-Klasse: Freigabe-Polarität, Versorgung 3,3 V, Rückwärtsleckstrom.
12. Kondensatoren ≥ 100 µF: Bauform und Gleichspannungsabsenkung; Abblock-Werte je Chip.
13. LCSC-Teilenummern (alle), Basic-Part-Status.
14. VIH des Pi-GPIO und des ESP32-Eingangs bei 2,1 V (Hauptknopf-Teiler); Teilerwerte nach B-096.
15. Boot-Pulls der Pi-GPIOs (0 bis 8 hoch, 9 bis 27 tief) im BCM-Datenblatt; SPI0 belegt GPIO 7 und 8 beide.
16. BTN-Pad: Nummer (Pad 9?), Pegel, Pull-Widerstand, Strom beim Drücken (B-096); Pad 10 ebenso (M1).
17. PiSugar-Pads: Pad 1 GND, Pad 2 BAT, Pad 8 5-V-Eingang, Pad 11 5-V-Ausgang laut Review H11 und H2 (`[Web]`); die Lage auf der Platine und Lötbarkeit am Exemplar.

**Mechanik und Exemplar**
18. SuperMini: Pinzahl und Rastermaß des Landemusters, Lötflächen der Unterseite (GPIO 14 bis 18, 21), Maße; ob GPIO 19/20 als Fläche erreichbar sind; ob EN erreichbar ist; Lage der BOOT- und RESET-Taster.
19. Auto-Reset in den Download-Modus über USB-Serial-JTAG (Flash über den Pi) und ob BOOT nötig ist.
20. Rückspeisung in den ESP32 über die Teiler-Pins bei ausgeschaltetem V33W; Serienwiderstände.
21. Ob das PN5180-Modul einen Regler am Pin +3.3V hat (Review Messung 1); Kabellänge und Steckertyp.
22. PN5180-Ruhestrom, LPCD-Mittelwert (Ein/Aus 5.3 ff., M3).
23. Leiterbahnbreite 5-V-Stern, Platinengröße, Lochbild, Stecker (CAD).

**Kopfhörer**
24. Kontakte der gekauften Buchse (welcher Kontakt schließt wann, ob vom Ton isoliert), Polarität.
25. R_MIX etwa 630 kΩ (H22 nennt das aus dem Datenblatt, nicht selbst nachgerechnet; 100 kΩ intern nach Masse ist `[aus Kenntnis]`).
26. Verstärker-Platine: Pull-up 1 MΩ nach 5 V (Adafruit) ja oder nein.
27. PCM5102A-Modul (Adafruit): XSMT auf high, Pegel, Pin-Belegung.
28. Pegelmessung am echten Kopfhörer (B-014).
29. `aktiv_niedrig` und GPIO-Nummer in `tobibox.pi.example.toml`.

**Aussagen aus anderen Dokumenten, nicht im Entwurf geprüft**
30. Sicherheitsrand: Ob 4,2 V am BTN-Pad ohne Teiler den ESP32 beschädigen würde (nein, Teiler vorgesehen; Pegel nicht gemessen).
31. Dass das PiSugar-Pad 2 Strom für den Wächter hergibt und hinter der Schutzschaltung liegt (M2).
32. Dass der Hauptknopf über BTN den Pi per `pisugar-server` erreicht (läuft, Entscheidung 01.12.) und dass der ESP32 die BTN-Leitung ohne Störung der PiSugar-Taste mitlesen kann.
