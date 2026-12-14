# Schaltplan Träger-Platine: Design-Entwurf Rev. 1 (EGM Schritt 2)

*   **Datum:** 14.12.2026
*   **Status:** Rev. 1. Entscheidungen E1 bis E7 von Tobias (`docs/egm/schaltplan/entscheidungen_rev0.md`) sind eingearbeitet. Die Messungen M0 bis M8 sind offen. Nichts bestellt, nichts gezeichnet, keine KiCad-Datei.
*   **Neu in Rev. 1:** Der ESP32-S3 sitzt als **Modul** auf der Platine (E1). Steckplatz der SuperMini und Notplan R entfallen. Neuer Block B4 (Modul, Entkopplung, EN, Boot, USB, Antenne), neuer Pinplan (5.1), Recherche mit Quellen (Abschnitt 11).
*   **Auftrag:** `docs/egm/schaltplan/concepts_brief.md` (verbindlich). Backlog B-104 (Schaltplan), B-031 (fertigen lassen).
*   **Zeichen:** `[zu prüfen]` = Wert oder Aussage ist nicht belegt; Abschnitt 10 sammelt alle. `[LCSC suchen]` = Teilenummer nicht sicher bekannt.
    Herkunftszeichen der Quellen bleiben erhalten: `[Web]`, `[aus Kenntnis]`, `[gerechnet]`, `[Suchtreffer]`.
*   **Namen:** Im Code heißt ein Tobie `figur`. Hier: Tobie.
*   **Quellenregel dieses Entwurfs:** Der Ein/Aus-Entwurf (10.11., `docs/egm/ein-aus/design_draft.md`) ist die älteste Quelle.
    Spätere Entscheidungen gehen vor (HW1 bis HW9, P-HW1 bis P-HW8, Messungen, Bestellliste vom 14.12.).
    Jede Abweichung steht in Abschnitt 5.4 und 9.1.

---

## 1. Kurzfassung

1.  **Eine Träger-Platine** (HW2) trägt den Wächter: Sicherung, Spannungswächter, Regler 3,3 V, **ESP32-S3-Modul** (E1), Anschluss des PN5180,
    PhotoMOS für Pad 10, Eingang für den Hauptknopf, Teiler `STROM_IN` und `VBUS_SENSE`, 5-V-Stern mit PTC, Ring-Lastschalter, Weiche, Reset-Schalter Pi → EN,
    USB-C-Buchse für Programmieren und Pi-Verbindung.
    **Nicht auf der Platine:** Pi, PiSugar, MAX98357A, PCM5102A, PN5180-Modul, Ring.
2.  **Fest gezeichnet** (nicht von Messungen abhängig): Sicherung am BAT-Abgriff, Wächter-Schiene aus BAT, 5-V-Stern mit einem Massepunkt,
    PTC und Ring-Lastschalter, Weiche mit einem Auswahlsignal, PhotoMOS-Kontakt BAT → Pad 10, Teiler 100 kΩ / 150 kΩ, Reset Pi → EN.
3.  **Als Bestückungsoption gezeichnet:** Regler (Buck-Boost oder LDO), Wächter-Schwellen, TVDD (3,3 V fest oder Boost 5 V), USB-Schalter,
    Hall-Schalter (nur Platz), TVS und Entladewiderstand am Ladeeingang, Sicherungswert, Hauptknopf-Teiler.
4.  **Größte Änderung gegenüber dem Ein/Aus-Entwurf:** Der Hauptknopf liegt laut Entscheidung vom 01.12. (Weg B) parallel zu **BTN**, nicht zu Pad 10.
    Der ESP32 liest ihn als Weckquelle. Dafür nimmt der Entwurf **GPIO 16** (frei, weil der Hall-Schalter entfällt).
5.  **Ring am Pi:** SPI0 (GPIO 10 und 11), wie an Box 1 gebaut. GPIO 23/24 aus dem Ein/Aus-Entwurf entfallen.
    Die Weiche ersetzt den heutigen Pegelwandler (ein 74AHCT125).
6.  **Pins (E1):** Mit dem Modul sind alle GPIO 0 bis 21 als Pads herausgeführt. Der Engpass der SuperMini (Review H6) und der Notplan R entfallen.
    Gebraucht werden 15 Pins (Variante B) oder 16 (Variante A); GPIO 6 und 7 bleiben für Optionen frei.
7.  **Kopfhörer (E3):** eigene kleine Platine, nicht auf der Träger-Platine (Abschnitt 8).
8.  **Modul (Recherche, Abschnitt 11):** ESP32-S3-WROOM-1-N8, LCSC C2913198. Programmieren über die native USB-Schnittstelle (GPIO 19/20) an einer USB-C-Buchse mit offenem VBUS-Pin, Boot- und Reset-Taster auf der Platine.
9.  **Offen für Tobias:** Abschnitt 9.2.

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
        │        V33W ─┬─► ESP32-Modul 3V3        │        [Teiler 100k/150k] ─► STROM_IN (GPIO 15)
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
 ESP32-S3-WROOM-1-N8 (Modul U1)                          Gegenseite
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
 USB-C-Buchse J_USB    ◄── USB-Kabel (D+/D−/GND, VBUS-Pin offen) ──► Pi USB oder Mac   (3.4)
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

### 3.4 Block B4: ESP32-Modul, USB, Boot, Reset (E1, HW2, P-HW5, H13, H23)

Quellen und Messwerte: Abschnitt 11. Zeichen wie oben: `[Datenblatt]` = WROOM-1-Datenblatt v1.8, `[HDG]` = Espressif Hardware Design Guidelines (ESP32-S3).

*   **Modul U1: ESP32-S3-WROOM-1-N8** (8 MB Quad-Flash, **kein PSRAM**). LCSC **C2913198**, bei JLCPCB als Extended Part geführt, Bestückung nur im Standardverfahren (kein „Economic“) `[Web]`. Größe 18,0 × 25,5 × 3,1 mm, Pads 1,27 mm Rastermaß `[Datenblatt]`.
    **Warum dieses Modul:** (1) gleiche Chipfamilie wie die SuperMini, gleiche Firmware. (2) Ohne Octal-PSRAM sind GPIO 35 bis 37 frei; wir brauchen sie nicht, aber die Wahl „N8“ statt „N8R8“ vermeidet die Sperre. (3) Ohne PSRAM kein Mehrstrom im Schlaf (Datenblatt Tabelle 6-7, Fußnote: PSRAM-Strom kommt dazu, z. B. 40 µA bei 2 MB Quad im Light-sleep). (4) Alle GPIO 0 bis 21 liegen als Randpads, auch GPIO 19/20 (USB). (5) Pads am Rand, von Hand nachlötbar; beim MINI-1 liegen 65 Pads nur unten.
    **Alternativen:** `-N4` (4 MB, C2913197, etwas billiger). `MINI-1-N8` (C2913206, 15,4 × 20,5 mm, ebenfalls Extended, alle GPIO 0 bis 21 vorhanden, aber nur Pads unten). Beide bleiben im Rückfall. Flash 4 MB reicht, wenn das Wächter-Firmware-Image samt zweitem Slot passt `[zu prüfen]` (Größe des Images prüfen; 8 MB lässt Platz für OTA).
*   **Netze:** `V33W` → Pin 2 (3V3). GND: Pin 1, Pin 40 und EPAD (Pin 41). Das EPAD wird verlötet (bessere Wärme, Datenblatt Abschnitt 9: „nicht Pflicht“), Lötpaste nicht zu viel (Datenblatt).
*   **Entkopplung:** Direkt an Pin 2: C_M1 ≥ 10 µF und C_M2 100 nF `[HDG: „mindestens 10 µF am Stromeintritt“, 0,1 µF am Chip]`. Das Referenzschema des Moduls zeigt 22 µF und 100 nF `[Datenblatt Abschnitt 9, Zuordnung zu den Pins im Bild nicht lesbar]`. Vorschlag: 22 µF (X5R, 0805) plus 100 nF, zusätzlich C_OUT des Reglers (B2). Leiterbahn 3,3 V mindestens 25 mil (0,64 mm) `[HDG PCB-Layout]`.
*   **Strom:** Das Datenblatt verlangt eine Versorgung, die **mindestens 0,5 A** liefern kann (Tabelle 6-2, Zeile „Current delivered by external power supply“). Das gilt für den Funkbetrieb. Der Wächter nutzt kein WLAN/BLE; sein Spitzenstrom beim Booten ist **nicht** belegt `[zu prüfen]`, M2/M3 messen ihn mit. Der Regler (B2) und F1 (B1) sind dafür bisher nicht ausgelegt (150 mA Spitze, Review H17, F1 0,5 A bei TVDD B); die 0,5 A werden als Obergrenze der Annahme geführt, nicht als Anforderung `[zu prüfen]`, Frage an Tobias in 9.2.
*   **EN (Reset):** R_EN 10 kΩ von `V33W` nach EN, C_EN 1 µF von EN nach GND (RC-Verzögerung beim Einschalten) `[Datenblatt Abschnitt 9, HDG: „R = 10 kΩ, C = 1 µF üblich“]`. EN darf nie offen sein. Haltezeit tRST ≥ 50 µs, tSTBL ≥ 50 µs `[HDG]`.
    SW_RST (Taster nach GND) parallel zu C_EN. **Q2** (N-FET, SOT-23): Drain an EN, Source an GND, Gate über R_G1 1 kΩ vom Pi (GPIO 24), R_GD 100 kΩ Gate nach GND. Q2 entlädt C_EN und hält EN tief; Impuls vom Pi etwa 100 ms (`[zu prüfen]`: 3,3-V-Ansteuerung des gewählten FET). Damit gilt **RST-1** (V12 entschieden); der Weg „RST-2“ über den Regler entfällt.
*   **Boot (GPIO 0):** Intern schwacher Pull-up, Standard-Bootmodus ist SPI-Boot (Datenblatt Tabelle 4-1). HDG: „externer Pull-up am GPIO 0 empfohlen, keine großen Kondensatoren am Pin“. R_B0 10 kΩ nach `V33W` (Wert `[zu prüfen]`, die Quelle nennt keinen). SW_BOOT (Taster) von GPIO 0 nach GND.
    Von Hand in den Download-Modus: SW_BOOT halten, SW_RST drücken und loslassen, dann SW_BOOT loslassen.
    Weitere Strapping-Pins: GPIO 45 und 46 (intern Pull-down) und GPIO 3 (frei, kein Pull) bleiben **unbeschaltet**; GPIO 46 tief (Standard) und GPIO 0 hoch ergeben SPI-Boot `[Datenblatt Tabelle 4-1 und HDG]`.
*   **Programmierweg (Hauptweg): native USB.** GPIO 19 (D−, Pin 13) und GPIO 20 (D+, Pin 14) über je einen Serienwiderstand R_D 22 Ω (`[HDG: 22/33 Ω, Kondensatoren nach GND zunächst unbestückt]`) und ein ESD-Array (USBLC6-2-Klasse `[zu prüfen]`, die HDG nennt keinen Typ) an eine **USB-C-Buchse J_USB** (2.0, 6- oder 16-polig). CC1 und CC2 je 5,1 kΩ nach GND (R_CC, damit ein USB-C-Host die Verbindung erkennt, `[aus Kenntnis, zu prüfen]`).
    **Der VBUS-Pin der Buchse bleibt unverbunden.** Folge: Der Pi oder der Mac speisen die Schiene nicht (das Problem „zwei Regler auf einer Schiene“, H13, entfällt); `SJ_3V3` und das Spezialkabel ohne VBUS-Ader entfallen, ein **normales USB-Kabel** genügt. Zum Flashen am Mac muss `V33W` aus dem PiSugar oder einem Labornetzteil (TP_V33W, TP_GND) kommen. Diagramm 2.2.
    Leitungsführung: Differenzpaar 90 Ω ±10 %, gleich lang, geschlossene GND-Fläche darunter, wenige Vias `[HDG USB]`.
    **Programmierung im Gerät:** `esptool` vom Pi über das USB-Kabel zur Buchse. Ob der Auto-Reset in den Download-Modus über USB-Serial-JTAG ohne Taster klappt, ist `[zu prüfen]`; die HDG nennt Bedingungen, unter denen **kein** Auto-Download geht (USB-PHY von der Anwendung abgeschaltet oder anders belegt). Dann bleibt SW_BOOT/SW_RST oder der Q2-Reset durch den Pi plus gehaltenes GPIO 0 (Frage 9.2, Nr. 5).
*   **Zweiter Weg (Notweg): UART0.** Pad-Reihe J_PROG (DNP, 1,27-mm-Raster oder Federstifte): TXD0 (Pin 37, GPIO 43), RXD0 (Pin 36, GPIO 44), GPIO 0, EN, V33W, GND. In TXD0 ein Serienwiderstand 499 Ω gegen Oberwellen `[HDG]`. Brauchbar, wenn die USB-Seite nicht läuft (Download über UART0 ist der Standardweg im Datenblatt).
*   **D+ beim Start:** D+ schwankt beim Einschalten zwischen hoch und tief; für einen stabilen Anfangszustand empfiehlt die HDG einen **externen Pull-up** `[HDG]`. Auf der Platine nur als DNP-Platz. Er wäre ein Weg für Rückspeisung in den Pi (M7, V5); die Entscheidung folgt M7.
*   **USB-Weg Pi, Fall U0 (Standard, wenn M7 bestanden):** USB-Kabel Pi (USB-A) → USB-C-Buchse der Platine. Die Datenleitungen laufen direkt zum Modul.
*   **USB-Weg, Fall U1 (wenn M7 den Pull-up an D+ als Rückspeisung zeigt, P4):** USB-Schalter U8 (FSUSB42/TS3USB221-Klasse, Ein/Aus 5.2) **in** D+/D− zwischen Buchse und Modul, **auf der Platine**; das zweite Kabel und J_USB_PI/J_USB_ESP entfallen. Freigabe: vom Teiler `VBUS_SENSE` (Hardware) oder GPIO 7 (Software); Polarität `[zu prüfen]`. Zum Flashen am Mac (5-V-Stern aus) gibt es die Lötbrücke SJ_USBF („Schalter erzwungen an“). Vor einem Schalter: Pull-up per Register abschalten, solange `VBUS_SENSE` tief ist (Review H13 `[aus Kenntnis]`; M7 `usbpullup aus`).
*   **Antenne und Platz (Keepout):** Die PCB-Antenne liegt am schmalen Ende des Moduls. HDG: Antenne außerhalb der Platine, Speisepunkt nahe der Kante; kann sie nicht überstehen, die Platine **beidseitig und unter der Antenne ausschneiden**; das Modul nicht in die Mitte der Platine setzen und auf allen vier Seiten freistellen; reichlich Massefläche mit dichten Vias neben der Antenne; im Gehäuse mindestens **15 mm** Freiraum in alle Richtungen `[HDG PCB-Layout]`. Maße des Ausschnitts nur im Bild (Datenblatt Bild 11-1 „Antenna Area“; HDG Bild 26), **keine Zahl im Text** `[zu prüfen]` (im KiCad-Footprint der Herstellerbibliothek ablesen).
    **Der Wächter nutzt kein WLAN und kein BLE.** Ein verletzter Keepout stört deshalb die Funktion nicht, ist aber nicht die Vorgabe. Vorschlag: Modul an die Platinenkante, kein Kupfer und keine Bahn unter der Antenne, Ring, PN5180-Kabel und Netzteil-Leitungen nicht über der Antenne. Funkzulassung gilt nur für den Einbau nach Vorgabe `[zu prüfen]` (privater Gebrauch, Funk aus).
*   **Tiefschlaf (Datenblatt Tabelle 6-7):** Deep-sleep mit RTC-Speicher und RTC-Peripherie an: **typisch 8 µA**; nur RTC-Speicher: 7 µA; EN tief: 1 µA. Das ist der Chip (Modul) ohne Last. Wecken über EXT1 und gehaltene Ausgänge brauchen die RTC-Peripherie `[aus Kenntnis, zu prüfen]`. Nur GPIO im RTC-Bereich (GPIO 0 bis 21) lassen sich im Tiefschlaf steuern `[HDG]`.
*   **Glitches beim Einschalten:** Einige Pins zeigen beim Einschalten kurze Pegel (HDG, Tabelle „Power-Up Glitches on Pins“). Die Wirkung auf PAD10, RING_FET und die Weiche ist `[zu prüfen]` (Pull-downs R_P3, R_ON, R_SEL sind vorgesehen).
*   **Entfällt gegenüber Rev. 0:** Power-LED und WS2812 der SuperMini (R7), der Regler der SuperMini, `SJ_3V3`, J_ESP-Landemuster, Plan R, V12 „RST-2“, V13.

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
*   **Schutz am Ladeeingang (P-HW1, E6):** TVS (5 V) und 10 kΩ Entladewiderstand sitzen auf der **Buchsen-Platine** (E6, 14.12.), weil sie am Stecker sitzt, wo Hände und Ladegeräte dran kommen. Auf der Träger-Platine bleiben unbestückte Plätze (DNP) als Rückfall: D_TVS und R_DIS am Knoten `VBUS_IN`.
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
    **TVS 5 V und 10 kΩ Entladewiderstand sitzen hier (E6).** Auf der Träger-Platine bleiben DNP-Plätze (Abschnitt 3.7).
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
| V5 | USB | **U0:** Kabel direkt an J_USB, Schalter U8 unbestückt. **U1:** USB-Schalter U8 + Freigabe-Leitung (+ SJ_USBF) bestückt, alles auf der Platine | **U0**, wenn M7 Ja (Pi sieht den ESP32, in den Pi fließen < 10 µA, Pi-3,3-V-Schiene < 0,3 V, **auch bei schlafendem ESP32**). **U1**, wenn M7 Nein in dieser Richtung |
| V6 | Weiche | U7 74AHCT125 + Q1 + D1/D2 bestückt. **Alternative** bei M8 Nein: anderer Baustein mit hochohmigem Ausgang oder Umbau | **M8 = Ja** (60 min ohne Flackern oder Lesefehler; Umschalten ohne sichtbares Flackern über ein Bild; neutral = Ring dunkel; Ringstrom < 10 µA). Sonst Weiche umbauen |
| V7 | Ring-Schalter U6 | TPS22918-Klasse bestätigen. Kappenwerte CT/QOD nach M8. **Alternative** bei M8 Nein: P-MOSFET mit NPN (Bestellliste, Variante C) mit eigenem Footprint nicht eingeplant | **M8 = Ja** für den Ringstrom bei offenem Schalter < 10 µA |
| V8 | Hall J_HALL | J_HALL, Pull-up bestückt oder nicht | **M4 = Nein** (weniger als 10 von 10 Auflegen erkannt oder mehr als 3 Fehlweckungen je Tag) **und** M6 = Ja. Sonst unbestückt (HW3) |
| V9 | Sicherung F1 | 0,5 A bei TVDD B; größer bei A | **M2** (Spannungsabfall am PTC, Spitzenstrom) und V3. Wert nach der Last |
| V10 | Abgriff `STROM_IN`, TVS, R_DIS | Abgriff an der Buchse oder am Pad 8. TVS und 10 kΩ auf Buchsen-Platine (Vorschlag) oder auf der Träger-Platine (DNP-Plätze) | Review **„Messung 2“**, T8, M13: Rückspeisung an Pad 8 im Akkubetrieb, Abklingzeit, Leerlaufspannung. Sitz entscheidet Tobias (Ladestations-Entwurf Zeilen 179 bis 181) |
| V11 | Hauptknopf-Teiler R_H1/R_H2, R_H3 | Werte nach Messung. R_H3 + Pad zum Pi nur für den Rückfall | **B-096** (Pegel und Pull des BTN-Pads). R_H3 bestückt, wenn **M12** zeigt, dass `Hauptknopf(lang)` über `pisugar-server` nicht ankommt |
| V12 | Reset Q2 | **RST-1** (entschieden durch E1): Q2 zieht EN des Moduls nach GND. RST-2 entfällt | – |
| V13 | Modul-Variante | WROOM-1-N8 (Vorschlag), -N4 oder MINI-1-N8; gleiche GPIO-Nummern | Firmware-Image und Preis (9.2, Nr. 1 und 2). Footprint wird vor dem Layout gewählt |
| V14 | TVDD_EN, GPIO 5 | Nur bei A genutzt | wie V3 |
| V15 | USB-Schalter-Freigabe | Hardware (VBUS_SENSE) oder GPIO 7; SJ_USBF zum Flashen am Mac | nur bei U1 |
| V16 | Maße, Lochbild, Stecker-Lage | Platinengröße, Befestigung, Lage der Stecker | **CAD B-113**, T0 der Buchsen-Platine. Keine Layoutfreigabe vorher |

**Variantenkombinationen:** V3 (TVDD) hat die größte Wirkung auf die Teile (U4, F1, M2-Last). Eine Platine mit beiden Footprints (B und A) deckt beide Messausgänge ab; im Fall B bleibt U4 mit seinen Passiven unbestückt, der Platz ist verloren.

---

## 5. Pinplan

### 5.1 ESP32-S3-WROOM-1-N8, Pinplan mit allen Modul-Pins (E1)

Quelle der Modul-Pinnummern: Datenblatt WROOM-1 v1.8, Tabelle 3-1 (41 Pins). GPIO 0 bis 21 liegen alle als Randpads vor und sind RTC-fähig (nur diese lassen sich im Tiefschlaf steuern, `[HDG]`).
Die GPIO-Nummern bleiben wie in `config.example.h`, im Ein/Aus-Pinplan (5.6) und in `probe_pins.h`; **die Messungen M0 bis M8 gelten also weiter.**
Strapping-Pins GPIO 0, 3, 45, 46 werden nicht als Signal genutzt (außer GPIO 0 für BOOT).

| GPIO | Modul-Pin | Funktion | Art | Im Tiefschlaf | Quelle |
|---|---|---|---|---|---|
| 0 | 27 | `BOOT` (Taster nach GND, R_B0 10 kΩ nach V33W) | Strapping, Eingang | – | HDG, Datenblatt 4 |
| 1 | 39 | Ring-Daten (zweiter SPI-Host) → 330 Ω → U7 | Ausgang | gehalten low | Ein/Aus 5.6; `probe_pins.h` |
| 2 | 38 | Ring-Takt → 330 Ω → U7 | Ausgang | gehalten low | dort |
| 3 | 15 | offen (Strapping, JTAG-Quelle) | – | – | Datenblatt 4 |
| 4 | 4 | `RING_SEL` (hoch = ESP32 treibt den Ring), 100 kΩ nach GND | Ausgang | gehalten low | Ein/Aus 5.6 |
| 5 | 5 | `TVDD_EN` (nur Variante A); sonst frei (ADC Akku, optional H8) | Ausgang | gehalten low | Ein/Aus 5.3, 5.6 |
| 6 | 6 | Hall (nur Option V8, EXT0); sonst Testpad TP_G6 | Eingang | – | neu, HW3 |
| 7 | 7 | USB-Schalter-Freigabe (nur Option V15); sonst Testpad TP_G7 | Ausgang | – | neu |
| 8 | 12 | PN5180 RST | Ausgang | – | `config.example.h` |
| 9 | 17 | PN5180 BUSY | Eingang | – | dort |
| 10 | 18 | PN5180 NSS (FSPICS0) | Ausgang | – | dort |
| 11 | 19 | PN5180 MOSI (FSPID) | Ausgang | – | dort |
| 12 | 20 | PN5180 SCK (FSPICLK) | Ausgang | – | dort |
| 13 | 21 | PN5180 MISO (FSPIQ) | Eingang | – | dort |
| 14 | 22 | PN5180 IRQ (Weck, aktiv hoch, EXT1) | Eingang | Weckquelle | `probe_pins.h`; Ein/Aus 5.6 |
| 15 | 8 | `STROM_IN` (Teiler 100k/150k, Weck, EXT1) | Eingang | Weckquelle | dort |
| 16 | 9 | `HAUPT_IN` (Hauptknopf nach Weg B, Weck, EXT1) | Eingang | Weckquelle | K2/K3 |
| 17 | 10 | `VBUS_SENSE` (Teiler 100k/150k, Weck, EXT1) | Eingang | Weckquelle | `probe_pins.h` |
| 18 | 11 | `PAD10` (PhotoMOS-LED) | Ausgang | gehalten **low** | dort |
| 19 | 13 | USB D− (über 22 Ω, ESD) zur USB-C-Buchse | USB | – | HDG |
| 20 | 14 | USB D+ (über 22 Ω, ESD) zur USB-C-Buchse | USB | – | HDG |
| 21 | 23 | `RING_FET` (Freigabe von U6 über D1) | Ausgang | gehalten low | dort |
| 43 (TXD0) | 37 | J_PROG (Notweg UART0), 499 Ω in Reihe | – | – | HDG |
| 44 (RXD0) | 36 | J_PROG | – | – | HDG |
| 45, 46 | 26, 16 | unbeschaltet (Strapping, intern Pull-down) | – | – | Datenblatt 4 |
| 47, 48 | 24, 25 | frei, Testpads TP_G47, TP_G48 (kein RTC, nicht für Wecken oder Halten) | – | – | Datenblatt 3 |
| 35 bis 42 | 28 bis 35 | unbeschaltet (35 bis 37 frei, weil kein Octal-PSRAM; 39 bis 42 JTAG-Pins) | – | – | Datenblatt 3 |
| EN | 3 | R_EN/C_EN, SW_RST, Q2 vom Pi (GPIO 24) | Eingang | – | P-HW5 |
| 3V3 | 2 | `V33W` | Versorgung | – | – |
| GND | 1, 40, 41 | GND, EPAD verlötet | – | – | – |

*   **Wach-Maske (EXT1, `ANY_HIGH`):** GPIO 14, 15, 16, 17 sind alle aktiv hoch. Das entspricht Ein/Aus 4.4 und P-HW3.
    Ausnahme: Der Hall-Schalter (V8, GPIO 6) bräuchte EXT0.
*   **Zahl der Pins:** 15 Funktionen in Variante B (PN5180 7, Ring 4, Pad 10 1, Eingänge 3), 16 in Variante A (GPIO 5), dazu optional GPIO 6, 7. Reserve: GPIO 47, 48 und 38 bis 42.
*   **Gegenüber Rev. 0 unverändert:** alle Nummern der Funktionen. **Neu:** GPIO 0 (BOOT), 19/20 (USB-Buchse), 43/44 (Notweg). **Entfallen:** die Spalte „Lage am Board“, Plan R, GPIO 48 (LED der SuperMini).
*   **GPIO 15 und 16** tragen im Modul die Zweitfunktion 32-kHz-Quarz (XTAL_32K_P/N, Datenblatt Tabelle 3-1); ohne Quarz sind sie normale GPIO. **GPIO 17/18** haben UART1 als Zweitfunktion, nicht genutzt.
*   **Hinweis Strom im Schlaf:** An GPIO 15, 16, 17 hängen Teiler 100k/150k (5 V bzw. BAT); bei ausgeschaltetem `V33W` speisen sie über die Schutzdioden zurück (3.2). R_SER (DNP) liegt in Reihe.

### 5.2 Passt der Plan auf die Pins? (entfällt als Engpass)

Mit dem Modul stehen GPIO 0 bis 21 als Pads zur Verfügung (Datenblatt Tabelle 3-1). Rev. 0 hatte hier den größten Engpass (SuperMini: nur Randpins 1 bis 13, 43, 44 zugänglich; Review H6).
**Erledigt durch E1.** Der Notplan R (Pins nur am Rand, GPIO 3 und 43/44 als Nutzpins) entfällt ersatzlos. Die Risiken, die an Plan R hingen (Strapping-Pin GPIO 3, ROM-Ausgabe auf UART0), sind damit gegenstandslos.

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
*   **Widerspruch zur Konfiguration (gelöst, E5):** `pin_haupt = 26` in `tobibox.mac.example.toml` kollidiert mit dem Kopfhörer (GPIO 26). Entschieden: **GPIO 25** (Konfiguration beim Resolve nachziehen, nicht Teil dieses Dokuments).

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
| K9 | **TVS und 10 kΩ:** „Buchsen-Platine oder Träger-Platine“ war im Ladestations-Entwurf offen. | **Entschieden (E6):** auf der Buchsen-Platine; DNP-Plätze auf der Träger-Platine bleiben als Rückfall (3.7). | – |
| K10 | **GPIO 7/8/9 „frei“** in der Stückliste, mit SPI0 aber belegt. | Nicht benutzt (5.3). | Stückliste |
| K11 | **M7-Text:** Der Eintrag „Ideal-Diode-Rückfall (Plan)“ (Ein/Aus 10.3, M7; Review H25) verweist auf ein entferntes Teil. | Rückfall ist der USB-Schalter (U1, V5). | Ein/Aus-Entwurf |
| K12 | **Hall-Pin im Probe-Code:** `probe_pins.h` belegt weiter `PIN_HALL = 16`. | Messungen M0 bis M8 sind davon unberührt (M6 ist die einzige Hall-Messung). | `probe_pins.h` ist Firmware, nicht dieses Dokument |
| K13 | **Pinplan mit dem Modul:** `probe_pins.h` und `config.example.h` führen die Pins der SuperMini. | Nummern bleiben (5.1). Neu: GPIO 0 (BOOT), 19/20 (USB), 43/44 (Notweg), 45 bis 48 unbeschaltet. | `config.example.h`: Hinweis zum Modul (Firmware, nicht dieses Dokument) |
| K14 | **Programmierweg:** Ein/Aus 5.2 und P-HW5: USB-Kabel ohne VBUS-Ader in die USB-C-Buchse der SuperMini. | Eigene USB-C-Buchse auf der Platine, VBUS-Pin offen: normales Kabel genügt (3.4). | Ein/Aus 5.2, `m7.md`, Resolve nach Goldfisch-Review |

---

## 6. Steckverbinder der Platine

Stecker-Typen und Lage sind **offen** (CAD B-113). Hier nur die Belegung. Strombelastbare Stecker für 5 V (≥ 3 A) sind nötig; Typ `[zu prüfen]`.

| Stecker | Gegenseite | Pins (Reihenfolge Vorschlag) |
|---|---|---|
| **J_PS_PWR** | PiSugar Pad 11 und Pad 1 | 5V_STERN (Pad 11), 5V_STERN, GND_STERN (Pad 1), GND_STERN (zwei Adern je Pol, Stromreserve) |
| **J_PS_SIG** | PiSugar Pad 2, Pad 10, BTN-Pad | BAT_RAW (Pad 2), PAD10 (Pad 10), BTN (Pad 9 `[zu prüfen]`), GND |
| **U1** (Modul, aufgelötet) | ESP32-S3-WROOM-1-N8 | kein Stecker. Pads nach Herstellerfootprint, EPAD an GND. Antenne an der Platinenkante (3.4) |
| **J_USB** | USB-C-Buchse (Pi-Kabel, Mac-Kabel) | D+ (GPIO 20), D− (GPIO 19), GND, CC1/CC2 je 5,1 kΩ nach GND, **VBUS nicht verbunden** |
| **J_PROG** (DNP) | Notweg UART0 | V33W, GND, TXD0 (499 Ω), RXD0, GPIO 0, EN |
| **J_PN** | PN5180-Modul (Kabel) | +5V (PN_5V), +3.3V (V33W), GND, RST (8), NSS (10), MOSI (11), MISO (13), SCK (12), BUSY (9), IRQ (14); GPIO/AUX/REQ am Modul offen |
| **J_RING** | LuMini-Ring | 5V_RING, GND, DI, CI (Ring-und-Hauptknopf, Verdrahtung: 5V, GND, DI, CI) |
| **J_PI** | Pi-Header (Litzen) | RING_DI_PI (GPIO 10, Pin 19), RING_CI_PI (GPIO 11, Pin 23), RING_EN_PI (GPIO 23, Pin 16), ESP_RESET (GPIO 24, Pin 18), HAUPT_PI (GPIO 25, Pin 22, nur DNP-Rückfall), GND (zwei Adern, z. B. Pin 6 und 14 `[zu prüfen]`) |
| **J_K1** | Hauptknopf (Arcade, 27,1 mm) | zwei Adern, gleichwertig (K1 zwischen BAT_F und BTN) |
| **J_LADE** | Buchsen-Platine | VBUS_IN (Abgriff), GND |
| **J_AMP** | MAX98357A (Verstärker) | 5V_STERN, GND_STERN (1000 µF am Verstärker, nicht hier) |
| **J_DAC** | Kopfhörer-Platine / PCM5102A | 5V_STERN, GND_STERN |
| **J_HALL** (nur V8) | Hall-Schalter im Deckel | 3V3 (V33W), GND, OUT (GPIO 6) |
| **SW_BOOT, SW_RST** | Taster auf der Platine | GPIO 0 nach GND, EN nach GND (erreichbar nach dem Einbau, CAD) |
| TP (Messpunkte) | – | BAT_RAW, BAT_F, V33W, 5V_STERN, GND, RING_SEL; TP_G6, TP_G7, TP_G47, TP_G48 (Reserve) |

*   **Entfallen gegenüber Rev. 0:** J_ESP (SuperMini-Landemuster), J_USB_PI, J_USB_ESP (bei U1 sitzt der Schalter auf der Platine), J_BOOT/J_RST (jetzt Taster).
*   **Kopfhörer-Anschlüsse nicht hier:** Die Kopfhörer-Platine (Abschnitt 8) hängt über eine eigene Leitung am Pi-Header (I²S, GPIO 4/26, 3,3 V) und über J_DAC am 5-V-Stern.

---

## 7. Bauteilliste (BOM) je Träger-Platine

Mengen je Platine. **Zwei Platinen** (Box 1 und Box 2), dazu Reserve laut Brief offen. Bauform und Wert sind Vorschläge. Spalte „V“ nennt die Variante aus Abschnitt 4.
LCSC-Nummern: **nur das Modul ist belegt** (C2913198, Abschnitt 11). Alle anderen: **[LCSC suchen]**. „Basic“ = bevorzugter Fertigungsbestand beim Hersteller (nicht geprüft).

| Ref | Bauteil | Wert / Typ | Bauform | Menge | V | Bemerkung |
|---|---|---|---|---|---|---|
| **U1** | **ESP32-Modul** | **ESP32-S3-WROOM-1-N8**, LCSC **C2913198** (Alternativen N4 C2913197, MINI-1-N8 C2913206) | Modul 18,0 × 25,5 mm | 1 | – | Extended Part, nur Standardbestückung `[Web]`; Antenne an der Kante |
| C_M1 | Modul-Pufferkondensator | 22 µF (≥ 10 µF laut HDG), X5R | 0805 | 1 | – | direkt an Pin 2 |
| C_M2 | Modul-Abblockkondensator | 100 nF | 0603 | 1 | – | direkt an Pin 2 |
| R_EN | EN-Pull-up | 10 kΩ | 0603 | 1 | – | EN-RC `[Datenblatt]` |
| C_EN | EN-Kondensator | 1 µF | 0603 | 1 | – | EN-RC `[Datenblatt]` |
| R_B0 | GPIO-0-Pull-up | 10 kΩ `[zu prüfen]` | 0603 | 1 | – | `[HDG]` empfiehlt Pull-up |
| SW_BOOT, SW_RST | Taster | SMD-Taster, klein | SMD | 2 | – | GPIO 0 und EN nach GND; erreichbar nach Einbau |
| J_USB | USB-C-Buchse (nur USB 2.0) | 6- oder 16-polig `[zu prüfen]` | SMD/THT | 1 | – | VBUS nicht verbunden |
| R_CC1, R_CC2 | CC-Widerstände | 5,1 kΩ | 0603 | 2 | – | `[aus Kenntnis, zu prüfen]` |
| R_D1, R_D2 | Serienwiderstände D+/D− | 22 Ω (22/33 Ω laut HDG) | 0603 | 2 | – | nahe am Modul |
| U9 | ESD-Array USB | USBLC6-2-Klasse `[zu prüfen]` | SOT-23-6 | 1 | – | HDG nennt keinen Typ |
| R_PU_D | Pull-up D+ | `[zu prüfen]` | 0603 | 0 (DNP) | V5 | nur falls M7 es zulässt |
| J_PROG | Notweg UART0 | Pad-Reihe 1,27 mm, 6 Pins | – | 1 (DNP) | – | TXD0 mit R_TX0 |
| R_TX0 | Serienwiderstand TXD0 | 499 Ω `[HDG]` | 0603 | 1 (DNP) | – | |
| F1 | PTC-Sicherung | 0,5 A Halt (B) / größer (A) | SMD 1206 o. ä. | 1 | V9 | Innenwiderstand `[zu prüfen]`; Sitz E7 offen bis CAD |
| F2 | PTC-Sicherung | 1,1 A Halt | SMD 1812 o. ä. | 1 | – | Ring-Zweig; `[zu prüfen]` |
| U2 | Spannungswächter | S1 oder S2 | SOT-23 / SC70 | 1 | V2 | Typ offen |
| U3 | Regler 3,3 V | R-BB oder R-LDO | WSON 2,5 × 2,5 / SOT-23-5 | 1 | V1 | Typ offen; Auslegung 150 mA oder 0,5 A (9.2) |
| U4 | Boost 5 V mit Enable | TPS61xxx-Klasse | `[zu prüfen]` | 1 oder 0 | V3 (nur A) | Spule, Kondensatoren, Dioden je Datenblatt |
| U5 | PhotoMOS | AQY212EH-SMD / TLP175A-Klasse | SOP-4 | 1 | V4 | **nicht das gemessene Teil** (DIP-4) |
| U6 | Lastschalter | TPS22918DBVR | SOT-23-6 | 1 | V7 | Bestellliste Teil 6 |
| U7 | Weiche | SN74AHCT125 | SOIC-14 / TSSOP-14 | 1 | V6 | Bestellliste: DIP-14 aus Charge 1 (Messung) |
| U8 | USB-Schalter | FSUSB42/TS3USB221-Klasse | UQFN / MSOP | 0 oder 1 | V5 (nur U1) | Typ offen; sitzt in D+/D− auf der Platine |
| Q1 | N-FET Inverter | 2N7002-Klasse | SOT-23 | 1 | V6 | **nicht die 2N7000 (TO-92)** |
| Q2 | N-FET Reset | 2N7002-Klasse | SOT-23 | 1 | – | Drain an EN (RST-1) |
| D1, D2 | Schottky-Diode | klein, 30 V | SOD-323 | 2 | V6 | ODER der Ring-Freigabe |
| D_TVS | TVS 5 V | `[zu prüfen]` | SOD-323 / SMA | 0 (DNP) | V10 | **Rückfall-Platz; TVS sitzt auf der Buchsen-Platine (E6)** |
| R_DIS | 10 kΩ | | 0603 | 0 (DNP) | V10 | **Rückfall-Platz; 10 kΩ sitzt auf der Buchsen-Platine (E6)** |
| R_V1, R_VS1 | 100 kΩ 1 % | | 0603 | 2 | – | oben, VBUS_SENSE und STROM_IN |
| R_V2, R_VS2 | 150 kΩ 1 % | | 0603 | 2 | – | unten |
| C_V, C_VS | 10 nF | | 0603 | 2 | – | |
| R_H1, R_H2 | Teiler Hauptknopf | `[zu prüfen]` (Beispiel 100 kΩ / 220 kΩ) | 0603 | 2 | V11 | Werte nach B-096 |
| R_H3 | 10 kΩ | | 0603 | 0 oder 1 | V11 | DNP, Rückfall Pi (GPIO 25, E5) |
| R_P1 | 1 kΩ | | 0603 | 1 | V4 | BAT → PhotoMOS |
| R_P2 | 330 Ω | | 0603 | 1 | V4 | LED-Vorwiderstand |
| R_P3 | 100 kΩ | | 0603 | 1 | V4 | LED-Seite nach Masse |
| R_E1, R_E2 | 330 Ω | | 0603 | 2 | V6 | ESP32 → Gatter 1 und 2 |
| R_RDI, R_RCI | 10 kΩ | | 0603 | 2 | V6 | Ring-Eingänge nach Masse |
| R_PI1, R_PI2 | 10 kΩ | | 0603 | 2 | V6 | Pi-Gatter-Eingänge nach Masse |
| R_Q1 | 10 kΩ | | 0603 | 1 | V6 | Drain von Q1 nach 5V_RING |
| R_SEL, R_ON, R_GD | 100 kΩ (SEL, ON, Gate-Reset) | | 0603 | 3 | – | Pull-down |
| R_G1 | 1 kΩ | | 0603 | 1 | – | Gate Q2 |
| R_SER | Serienwiderstände ESP32-Pins der Teiler | `[zu prüfen]` | 0603 | 3 (DNP) | – | Rückspeisung, 3.2 |
| C_IN, C_OUT | ≥ 100 µF niedriger ESR | `[zu prüfen]` | 1210 / Polymer | 2 | V1 | |
| C_TVDD | ≥ 100 µF | `[zu prüfen]` | 1210 / Polymer | 1 | V3 | am Pin +5V |
| C_7 | 100 nF | | 0603 | 1 | V6 | VCC von U7 |
| C_x | Abblock-/Hilfskondensatoren je Chip | je Datenblatt | 0603 | ca. 8 | – | `[zu prüfen]` |
| SJ_TVDD | Lötbrücke 3-Pad | | – | 1 | V3 | |
| SJ_USBF | Lötbrücke „USB-Schalter erzwungen an“ | | – | 0 oder 1 | V5 (nur U1) | für Flashen am Mac |
| SJ_M1, SJ_M2 | Lötbrücke / 0 Ω | | 0603 | 2 | – | Messbrücken M3 |
| J_* | Stecker (Abschnitt 6) | `[zu prüfen]` | THT / SMD | ca. 8 | – | CAD offen |
| TP | Messpunkte | | – | 10 | – | inkl. TP_G6, TP_G7, TP_G47, TP_G48 |
| **Buchsen-Platine** | USB-C-Buchse + 2 × 5,1 kΩ + Lötflächen + **TVS 5 V + 10 kΩ (E6)** | B-028 | | 1 je Box | – | eigene Platine, Abschnitt 3.9 |

*   Entfallen gegenüber Rev. 0: SJ_3V3, J_ESP, J_USB_PI, J_USB_ESP, J_BOOT/J_RST (jetzt Taster), R_G2 (Gate-Reset ist R_GD).
*   Die Mengen für „0 oder 1“ hängen an V3, V5, V10, V11. Das Layout enthält alle Footprints; die Bestückungsliste für den Hersteller (BOM/CPL) wird erst nach Tor T1 und Review erstellt.
*   Teile **ohne Messung am gleichen Teil:** U5 (SMD), Q1 und Q2 (SMD statt 2N7000), U7 (SOIC statt DIP-14), D1, D2, F1, F2, C_IN/C_OUT. Das **Modul U1 hat keine Messung am Modul**: M0 bis M8 liefen an der SuperMini (9.4). Sie sind am Muster zu prüfen, nicht nur am Datenblatt.

---

## 8. Kopfhörer: eigene Platine (E3)

**Entschieden (E3, 14.12.):** Die Kopfhörer-Schaltung kommt auf eine **eigene kleine Platine** („Kopfhörer-Platine“, KH), nicht auf die Träger-Platine. Die Gründe stehen unten; die Schaltung selbst wird erst nach B-103 und B-014 festgelegt.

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

Erledigt durch E1 bis E7 (14.12.): SuperMini-Sitz, EN erreichbar, Steckplatz, Notplan R (E1); Werkzeug und Hersteller (E2); Kopfhörer eigene Platine (E3); Hauptknopf Weg B (E4); `pin_haupt` GPIO 25 (E5); TVS und 10 kΩ auf der Buchsen-Platine (E6).

1.  ~~Wie sitzt die SuperMini? EN erreichbar?~~ **Erledigt (E1):** Modul, alle Pins und EN frei.
2.  **Hauptknopf:** BTN-Pad, Pegel, Pull (B-096); Pi-GPIO ja oder nein (M12). (Weg B ist entschieden, E4.)
3.  **Sicherung (E7):** auf der Platine oder am Pad; offen bis CAD (Kabellänge zu Pad 2, B-113).
4.  ~~TVS und 10 kΩ~~ **Erledigt (E6):** Buchsen-Platine; DNP-Plätze auf der Träger-Platine bleiben (3.7).
5.  **Platinengröße, Stecker, Lochbild, Lage der Antenne und der Taster:** CAD (B-113); Buchsen-Platine nach T0.
6.  **Ring am Pi** ist SPI0; Ein/Aus-Text nachziehen (K1).
7.  **USB:** Fall U0 oder U1 nach M7. Auto-Download über USB ohne Taster `[zu prüfen]` (3.4).
8.  **Verstärker-Platine:** Welcher Typ (Pull-up 1 MΩ?) bestimmt R_MIX (Abschnitt 8).
9.  **Weiche und Hauptknopf:** BAT-Spannung zu 3,3-V-Eingängen: Schutzdioden und Rückspeisung (3.2).
10. **Versorgung des Moduls:** Datenblatt nennt 0,5 A; der Wächter braucht ohne Funk viel weniger. Auslegung von U3 und F1 (3.4, 3.1, 3.2, M2/M3).
11. **Antennen-Ausschnitt:** Maße aus dem Footprint, Lage an der Platinenkante (CAD).

### 9.2 Entscheidungen für Tobias (Stand Rev. 1)

Erledigt: E1 bis E7 (siehe `entscheidungen_rev0.md`; E7 bleibt offen bis CAD). Neu aus der Recherche:

1.  **Modul:** WROOM-1-N8 (C2913198, Vorschlag), WROOM-1-N4 (C2913197, billiger) oder MINI-1-N8 (C2913206, kleiner, Pads nur unten)?
2.  **Flash 4 MB oder 8 MB:** hängt an der Größe des Firmware-Images mit zweitem Slot (Firmware prüfen). Vorschlag: 8 MB.
3.  **USB-C-Buchse mit offenem VBUS-Pin** als Programmier- und Pi-Verbindung (statt Spezialkabel ohne VBUS-Ader): einverstanden? Beim Flashen am Mac muss dann `V33W` anderweitig gespeist werden (PiSugar oder Labornetzteil).
4.  **Boot- und Reset-Taster auf der Platine** (kleine SMD-Taster, nach dem Einbau erreichbar) oder nur Pads (J_PROG)? Vorschlag: Taster plus Notweg-Pads (DNP).
5.  **Download-Modus durch den Pi:** Soll der Pi GPIO 0 zusätzlich halten können (eine weitere Pi-Leitung), falls der Auto-Reset über USB nicht klappt? Vorschlag: erst am Muster messen.
6.  **Versorgung:** Soll U3 auf 0,5 A ausgelegt werden (Datenblattwert) oder auf den gemessenen Bedarf (M2/M3, Review H17: 150 mA Spitze)? Vorschlag: messen, dann entscheiden.

### 9.3 Was jede Messung am Plan ändert

Hinweis zu allen Messungen: Sie laufen an der **SuperMini** (siehe 9.4).

| Messung | Ändert |
|---|---|
| **M0** (Reichweite 3,3 V gegen 5 V) | V3: TVDD B oder A. Bei A: U4 und GPIO 5 bestückt, F1 größer, M2 mit der Last von A, M3 mit Wandler. Bei B: kein U4 |
| **M1** (Pad 10) | V4: U5, R_P1, R_P2, R_P3 (Werte), Impulsfolge. Bei Nein: kein U5 |
| **M2** (Pad 2 unter Last) | V1, V2, V9: Regler, Wächter-Schwellen, Sicherung. Bei Nein: eigene Zelle (Plan ändert sich grundsätzlich) |
| **M3** (Ruhestrom Aus) | V1: LDO oder Buck-Boost; Wandler dauernd an oder geschaltet. **Am Modul zu wiederholen** (9.4); die Abtrennung der LED der SuperMini (R7) entfällt |
| **M4** (LPCD durch den Deckel) | V8: Hall-Platz bestückt oder nicht |
| **M6** (Hall) | V8, nur wenn M4 Nein |
| **M7** (USB ohne VBUS) | V5: U0 oder U1 (USB-Schalter auf der Platine). Am Modul: D+ beim Start schwankt, Pull-up DNP (3.4) |
| **M8** (Ring, Weiche, Lastschalter) | V6, V7: Weiche bestätigen oder umbauen; Ringstrom bei offenem Schalter |
| **M9** (Einschalten bei Strom) | kein Platinenwert; Wartezeit der Firmware (2 bis 3 s, H19) |
| **M10** bis **M15** | keine Wirkung auf die Platine (Zeiten, Helligkeit, RTC) |
| **M11** (5-V-Einbruch) | Stern: Elko am Stern ja oder nein, Leiterbahnbreite |
| **M12** (Hauptknopf am Pi) | V11: R_H3 und GPIO 25 bestückt |
| **M13** (Strom am Eingang, schwache Quelle) | V10: Abgriff `STROM_IN`, 10 kΩ; TVS-Wert (auf der Buchsen-Platine) |
| **Review „Messung 2“, T8** | V10 (siehe M13) |
| **Review „Messung 5“** (SuperMini-Probe) | entfällt als Platinenfrage (Pads, EN erledigt durch E1); bleibt nur als Ruhestrom-Vergleich (9.4) |
| **B-096** (BTN-Pegel) | V11: Teilerwerte |
| **B-103 / B-014** (Buchse, Pegel) | Abschnitt 8: Kopfhörer-Schaltung, Teiler, R_MIX |
| **T0** (Buchse messen) | Buchsen-Platine: Maße, Schulter |
| **CAD B-113** | V16: Platinengröße, Stecker, Befestigung, Lage von Antenne und Tastern, Sicherung (E7) |

**Tor T1** (M1, M2, M7, M8 = Ja oder Rückfall steht): nach T1 werden nur Varianten gestrichen, dann Goldfisch-Review und Bestellung (Brief, Abschnitt 4).

### 9.4 Notiz: Messungen an der SuperMini, Verhalten am Modul

M0 bis M8 laufen an der ESP32-S3 SuperMini (E1: gleicher Chip, gleiche Firmware). Am Modul auf der Platine kann sich Folgendes anders verhalten:

*   **Pinnummern:** gleich (alle GPIO-Nummern der Messungen bleiben, 5.1). Die Wecklogik, die gehaltenen Ausgänge und `probe_pins.h` gelten unverändert.
*   **Ruhestrom (M3):** Am Modul fehlen Power-LED, WS2812 (GPIO 48) und der Regler der SuperMini. Der Ruhestrom sollte **niedriger** liegen als an der SuperMini; belegt ist das nicht. Referenz: Datenblatt 7 bis 8 µA im Deep-sleep (Tabelle 6-7, Chip allein). Die neue Platine bringt eigene Verbraucher (Wächter U2, Regler U3, Teiler, Pull-downs). Ein Ruhestrom-Wert **an der fertigen Platine** ersetzt den SuperMini-Wert `[zu prüfen]`.
*   **Rückspeisung über Teiler-Pins (3.2):** Auf der SuperMini hängt der 3V3-Pin am Board-Regler; am Modul gibt es nur `V33W`. Die Schutzdioden-Rückspeisung ist **am Modul neu zu messen** (R_SER).
*   **USB (M7):** An der SuperMini liegt der USB-Pull-up am Board-Netz; am Modul liegt er an `V33W`. Der Test „Pi sieht den ESP32, Rückspeisung < 10 µA“ bleibt gültig, ist aber am Muster zu wiederholen.
*   **Einschaltverhalten:** EN-RC (10 kΩ/1 µF) und Glitches beim Einschalten (HDG) sind in der SuperMini-Schaltung anders; Wirkung auf PAD10, RING_FET, RING_SEL beim Einschalten am Muster prüfen.
*   **Bootmodus und Programmieren:** Die SuperMini hat eigene Taster und eine USB-Schaltung; am Modul gelten 3.4 (Boot, EN, Auto-Download `[zu prüfen]`).
*   **Spitzenstrom beim Start:** an der SuperMini mit deren Regler gemessen; am Modul gilt nur die Last aus `V33W` (M2).

---
## 10. Liste „[zu prüfen]“

Alle Werte und Aussagen, die dieser Entwurf **nicht** aus einer Quelle der Repo-Dateien oder einem gelesenen Datenblatt belegt. Erledigtes ist durchgestrichen.

**Teile und Datenblattwerte**
1.  Typ von U2, U3, U4, U8 (kein Typ ist am Datenblatt geprüft).
2.  Hysterese von Supervisor-ICs der TPS3839-Klasse gegenüber 0,2 bis 0,3 V.
3.  TPS63900-Klasse: Ausgangsspannung 3,3 V einstellbar, Ausgangsstrom ≥ 150 mA (Modul-Datenblatt nennt 0,5 A, 3.4), EN-Pin.
4.  TPS7A02-Klasse: Dropout, Ausgangsstrom.
5.  TPS22918: Maximalstrom (Ring 0,6 A Dauer, PTC 1,1 A), Einschaltschwelle gegen die Dioden (Durchlassspannung), Pins CT und QOD, Verhalten ohne Last.
6.  AQY212EH: Datenblatt (LED-Strom, Sperrstrom); SMD-Gegenstück (Bezeichnung, Verfügbarkeit); LED-Spannung bei 3,3 V mit 330 Ω.
7.  74AHCT125: Eingänge ohne VCC mit 3,3 V (Rückspeisung), Ausgänge unbestromt hochohmig, VIH bei 3,3-V-Eingang, VCC aus `5V_RING`.
8.  2N7000/2N7002: Schwelle bei 3,3 V Gate; SMD-Gegenstück gegen die 2N7000 (TO-92); gilt auch für Q2 (Reset).
9.  TVS (jetzt auf der Buchsen-Platine): Typ, Leckstrom bei 5,1 V, Klemmspannung gegen die Absolutwerte des PiSugar-Eingangs.
10. PTC F1 und F2: SMD-Typ, Innenwiderstand, Auslösestrom und Haltestrom bei 60 °C im Gehäuse.
11. FSUSB42/TS3USB221-Klasse: Freigabe-Polarität, Versorgung 3,3 V, Rückwärtsleckstrom.
12. Kondensatoren ≥ 100 µF: Bauform und Gleichspannungsabsenkung; Abblock-Werte je Chip.
13. LCSC-Teilenummern aller Teile außer dem Modul (**Modul: C2913198, belegt**, Abschnitt 11), Basic-Part-Status; Lagerstand am Bestelltag.
14. VIH des Pi-GPIO und des ESP32-Eingangs bei 2,1 V (Hauptknopf-Teiler); Teilerwerte nach B-096.
15. Boot-Pulls der Pi-GPIOs (0 bis 8 hoch, 9 bis 27 tief) im BCM-Datenblatt; SPI0 belegt GPIO 7 und 8 beide.
16. BTN-Pad: Nummer (Pad 9?), Pegel, Pull-Widerstand, Strom beim Drücken (B-096); Pad 10 ebenso (M1).
17. PiSugar-Pads: Pad 1 GND, Pad 2 BAT, Pad 8 5-V-Eingang, Pad 11 5-V-Ausgang laut Review H11 und H2 (`[Web]`); die Lage auf der Platine und Lötbarkeit am Exemplar.

**ESP32-Modul (neu in Rev. 1)**
18. ~~SuperMini: Pinzahl, Lötflächen, EN, Lage der Taster~~ **Erledigt (E1).** Neu: Spitzenstrom des Moduls beim Booten ohne Funk (Datenblatt nennt 0,5 A Versorgung).
19. Auto-Reset in den Download-Modus über USB-Serial-JTAG (Flash über den Pi) und ob SW_BOOT nötig ist; Bedingungen laut HDG: USB-PHY darf nicht abgeschaltet oder umbelegt sein.
20. Rückspeisung in den ESP32 über die Teiler-Pins bei ausgeschaltetem V33W; Serienwiderstände.
21. Ob das PN5180-Modul einen Regler am Pin +3.3V hat (Review Messung 1); Kabellänge und Steckertyp.
22. PN5180-Ruhestrom, LPCD-Mittelwert (Ein/Aus 5.3 ff., M3).
23. Leiterbahnbreite 5-V-Stern, Platinengröße, Lochbild, Stecker (CAD).
24. Antennen-Ausschnitt: Maße (nur im Bild des Datenblatts, nicht im Text); Funkzulassung bei Funk aus.
25. Deep-sleep-Strom des Moduls auf der fertigen Platine (Datenblatt: 7 bis 8 µA typisch für den Chip); ob EXT1 und gehaltene Ausgänge die RTC-Peripherie (8 µA) brauchen.
26. Referenzschema des Moduls: C1 22 µF und C8 100 nF; Zuordnung zu Pins im Bild nicht lesbar. Wert von R_B0 (10 kΩ ist Vorschlag).
27. Glitches an Pins beim Einschalten (HDG, Tabelle „Power-Up Glitches on Pins“): Wirkung auf PAD10, RING_FET, RING_SEL.
28. USB-C-Buchse mit offenem VBUS: Erkennung durch Pi und Mac (CC-Widerstände 5,1 kΩ), ESD-Array-Typ, Typ der Buchse.
29. Flash-Größe 4 oder 8 MB: Größe des Wächter-Images mit OTA.
30. JLCPCB-Bestückung des Moduls: „Standard Only“ (kein Economic); Extended-Aufschlag je Teil; Lagerstand.

**Kopfhörer**
31. Kontakte der gekauften Buchse (welcher Kontakt schließt wann, ob vom Ton isoliert), Polarität.
32. R_MIX etwa 630 kΩ (H22 nennt das aus dem Datenblatt, nicht selbst nachgerechnet; 100 kΩ intern nach Masse ist `[aus Kenntnis]`).
33. Verstärker-Platine: Pull-up 1 MΩ nach 5 V (Adafruit) ja oder nein.
34. PCM5102A-Modul (Adafruit): XSMT auf high, Pegel, Pin-Belegung.
35. Pegelmessung am echten Kopfhörer (B-014).
36. `aktiv_niedrig` und GPIO-Nummer in `tobibox.pi.example.toml`.

**Aussagen aus anderen Dokumenten, nicht im Entwurf geprüft**
37. Sicherheitsrand: Ob 4,2 V am BTN-Pad ohne Teiler den ESP32 beschädigen würde (nein, Teiler vorgesehen; Pegel nicht gemessen).
38. Dass das PiSugar-Pad 2 Strom für den Wächter hergibt und hinter der Schutzschaltung liegt (M2).
39. Dass der Hauptknopf über BTN den Pi per `pisugar-server` erreicht (läuft, Entscheidung 01.12.) und dass der ESP32 die BTN-Leitung ohne Störung der PiSugar-Taste mitlesen kann.

---

## 11. Recherche zum ESP32-Modul (E1), Quellen

Stand 14.12.2026. Zeichen: `[Datenblatt]` aus dem PDF gelesen, `[HDG]` aus den Espressif Hardware Design Guidelines, `[Web]` aus Suchtreffern und Produktseiten (Preise und Lagerstände schwanken, am Bestelltag prüfen).

### 11.1 Modul

| Punkt | Befund | Quelle |
|---|---|---|
| Varianten WROOM-1 | N4, N8, N16, H4, N4R2, N8R2, N16R2 (Quad-Flash, Quad-PSRAM), **N4R8, N8R8, N16R8, N16R16VA** (Octal-PSRAM, **GPIO 35 bis 37 gesperrt**) | Datenblatt Tabelle 1-1 und Fußnote b zu Tabelle 3-1: https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf |
| Größe WROOM-1 | 18,0 × 25,5 × 3,1 mm, 41 Pins, Pads 1,5 × 0,9 mm, Raster 1,27 mm | dort, Tabelle 1-1 und Land Pattern Bild 11-1 |
| Größe MINI-1 | 15,4 × 20,5 × 2,4 mm, 65 Pins; nur N8 und N4R2; GPIO 0 bis 21 vorhanden (Tabelle 3-1) | Datenblatt MINI-1 v1.7: https://documentation.espressif.com/esp32-s3-mini-1_mini-1u_datasheet_en.pdf |
| Pins WROOM-1 | IO0 bis IO21, IO35 bis IO42, IO43/44 (TXD0/RXD0), IO45 bis IO48 als Randpads; GPIO 19/20 = USB D−/D+ (Pins 13, 14); EN = Pin 3; 3V3 = Pin 2 | Datenblatt Tabelle 3-1 |
| Versorgung | 3,0 bis 3,6 V (typ. 3,3 V); Strom der externen Versorgung **≥ 0,5 A** | Datenblatt Tabelle 6-2 |
| Tiefschlaf | Deep-sleep mit RTC-Speicher und RTC-Peripherie **8 µA** typ., nur RTC-Speicher 7 µA, EN tief 1 µA; Light-sleep 240 µA; PSRAM-Zuschlag z. B. 40 µA (2 MB Quad) bzw. 140 µA (8 MB Octal) im Light-sleep | Datenblatt Tabelle 6-7 |
| Strapping | GPIO 0 (schwacher Pull-up), GPIO 3 (frei), GPIO 45 und 46 (schwacher Pull-down) | Datenblatt Tabelle 4-1; HDG Schematic Checklist: https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html |
| LCSC / JLCPCB | **C2913198** ESP32-S3-WROOM-1-N8: JLCPCB „Extended“, SMD 25,5 × 18 mm, „PCBA Type: Standard Only“; Preis 1+ etwa 5,4 US-$ (Suchtreffer, schwankend: 4,8 bis 5,4), Lager mehrere Tausend laut Suchtreffern. **C2913197** N4: 1+ etwa 4,4 US-$, Lager etwa 1.400 laut Suchtreffer. **C2913206** MINI-1-N8: Extended, etwa 4,5 US-$, Lager etwa 2.400 laut Suchtreffer. Nicht beschafft: N8R8 (C2913201), N16R8 (C2913202) | https://www.lcsc.com/product-detail/C2913198.html , https://jlcpcb.com/partdetail/3198296-ESP32_S3_WROOM_1N8/C2913198 , https://www.lcsc.com/product-detail/C2913197.html , https://www.lcsc.com/product-detail/C2913206.html |

### 11.2 Programmierweg, EN und Boot

| Punkt | Befund | Quelle |
|---|---|---|
| Native USB | GPIO 19 = D−, GPIO 20 = D+; Serienwiderstände vorsehen (Anfangswert 22/33 Ω), Kondensatoren nach GND zunächst unbestückt; D+ schwankt beim Einschalten, für einen stabilen Anfangszustand externer Pull-up empfohlen; Differenzpaar 90 Ω ±10 %, geschlossene GND-Fläche, wenige Vias | HDG Schematic Checklist (siehe oben) und HDG-PDF Abschnitt 1.4.8 USB: https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/esp-hardware-design-guidelines-en-master-esp32s3.pdf |
| Kein ESD-Typ genannt | Die HDG nennt für USB keinen ESD-Baustein; ESD-Schutz ist nur für die Antenne empfohlen | HDG Schematic Checklist |
| Download über USB | Auto-Download entfällt, wenn die Anwendung den USB-PHY abschaltet, USB für andere Funktionen oder die USB-Pins für andere Peripherie (UART, LEDC) konfiguriert; dann zuerst Joint Download Boot per Strapping-Pin | HDG-PDF, Abschnitt Download Guidelines |
| Download-Modus | GPIO 0 tief beim Zurücksetzen (und GPIO 46 tief) = Joint Download Boot; danach GPIO 0 hoch oder offen lassen = SPI-Boot | HDG Schematic Checklist; HDG-PDF |
| UART-Download | UART0 = GPIO 43 (TX), 44 (RX) ist der Standard-Download- und Log-Port; 499 Ω in Reihe in TXD0 gegen Oberwellen | HDG Schematic Checklist |
| GPIO 0 | Externer Pull-up empfohlen, **keine großen Kondensatoren** am Pin (sonst Download-Modus) | HDG Schematic Checklist |
| EN | RC-Verzögerung beim Einschalten **R = 10 kΩ, C = 1 µF** üblich (an die Einschaltfolge anpassen); EN nie offen, Leitung kurz; tSTBL ≥ 50 µs, tRST ≥ 50 µs; bei langsamer oder unsauberer Versorgung ein Spannungswächter mit Schwelle um 3,0 V empfohlen | Datenblatt Abschnitt 9; HDG Schematic Checklist |

### 11.3 Antenne, Entkopplung, Layout

| Punkt | Befund | Quelle |
|---|---|---|
| Antenne | PCB-Antenne außerhalb der Platine, Speisepunkt nahe der Kante; sonst Platine beidseitig und darunter ausschneiden; Modul nicht in die Platinenmitte mit Freistellung auf vier Seiten; reichlich Massefläche und dichte Vias neben der Antenne; im Gehäuse mind. **15 mm** Freiraum in alle Richtungen; **keine Maßzahl für den Ausschnitt im Text** (nur Bilder) | HDG PCB Layout: https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html ; Datenblatt Abschnitt 11.2 |
| Entkopplung | mindestens 10 µF am Stromeintritt der Platine plus ESD-Diode; 0,1 µF an den digitalen Versorgungspins des Chips; Modul-Referenzschema: 22 µF und 100 nF (Zuordnung nicht lesbar) | HDG Schematic Checklist; Datenblatt Bild 9-1 |
| Leiterbahnbreite | 3,3-V-Hauptbahn mind. 25 mil, VDD3P3 mind. 20 mil, andere 10 mil | HDG PCB Layout |
| EPAD | Verlöten ist nicht Pflicht, verbessert die Wärmeabfuhr; zu viel Lötpaste kann die anderen Pads vom Board abheben | Datenblatt Abschnitt 9 |
| Spitzenstrom beim Booten | **Keine Angabe** für den Betrieb ohne Funk; nur 0,5 A Versorgungsvorgabe; JLCPCB-Seite nennt 355 mA Sendestrom (Funk) | Datenblatt Tabelle 6-2; https://jlcpcb.com/partdetail/3198296-ESP32_S3_WROOM_1N8/C2913198 |