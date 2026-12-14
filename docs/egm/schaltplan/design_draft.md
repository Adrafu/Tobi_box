# Schaltplan Träger-Platine: Design-Entwurf Rev. 2 (EGM Schritt 2)

*   **Datum:** 14.12.2026
*   **Status:** Rev. 2. Alle 31 Befunde des Goldfisch-Reviews (`review.md`) sind nach `resolve.md` eingearbeitet (S25 war nur eine Bestätigung). Entscheidungen E1 bis E12 (`entscheidungen_rev0.md`) unverändert. Die Messungen M0 bis M8 sind offen. Nichts bestellt, nichts gezeichnet, keine KiCad-Datei.
*   **Neu in Rev. 2** (Grundlage `docs/egm/schaltplan/resolve.md`, Tabelle „Umsetzung“ in Abschnitt 12):
    *   Hauptknopf über **Pegelwandler** (N-FET) statt Teiler, Signal aktiv tief (S1, 3.6).
    *   Regler: **kein Typ unter 0,5 A**. TPS7A02 (200 mA) und TPS63900 (0,4 A) fallen aus V1 (S2, 3.2). Neue Kandidaten TPS63802 und TLV757P, am Datenblatt gelesen.
    *   **Rückspeisung bei totem V33W gerechnet**; R_SER 1 MΩ bestückt; gesteuerter Entlade-FET Q_BL (S3, 3.2).
    *   USB-C **16-polig** mit Daten, ESD-Array mit festgelegtem VBUS-Pin, Pi-Fälle für M7 (S4, S5, S9, 3.4).
    *   **Ruhestrom-Bilanz** als eigene Tabelle (S6, 3.14).
    *   Wächter: Messpunkt, Hysterese 0,30 V, Filter 50 ms; Einschaltstrom gerechnet (S7, S8, 3.2).
    *   Weiche mit **Totzeit** beim Umschalten, Serienwiderstände und Elko am Ring (S10, 3.8).
    *   **Verpolschutz**, ESD, kodierte Stecker (S11, 3.11); **Masse-Konzept** (S13, 3.12); **Mechanik** (S27, 3.13); **Testpunkte** (S28, 3.15).
    *   Neue Abschnitte 3.11 bis 3.15, 11.4 (Quellen Rev. 2) und 12 (Umsetzung der Review-Befunde).
*   **Auftrag:** `docs/egm/schaltplan/concepts_brief.md` (verbindlich). Backlog B-104 (Schaltplan), B-031 (fertigen lassen).
*   **Zeichen:** `[zu prüfen]` = Wert oder Aussage ist nicht belegt; Abschnitt 10 sammelt alle. `[LCSC suchen]` = Teilenummer nicht sicher bekannt.
    Herkunftszeichen der Quellen bleiben erhalten: `[Web]`, `[aus Kenntnis]`, `[gerechnet]`, `[Suchtreffer]`.
    Neu: `[DB]` = in Rev. 2 am Datenblatt (PDF-Text) gelesen, URL in Abschnitt 11.4.
*   **Namen:** Im Code heißt ein Tobie `figur`. Hier: Tobie.
*   **Quellenregel dieses Entwurfs:** Der Ein/Aus-Entwurf (10.11., `docs/egm/ein-aus/design_draft.md`) ist die älteste Quelle.
    Spätere Entscheidungen gehen vor (HW1 bis HW9, P-HW1 bis P-HW8, Messungen, Bestellliste vom 14.12.).
    Jede Abweichung steht in Abschnitt 5.4 und 9.1.

---

## 1. Kurzfassung

1.  **Eine Träger-Platine** (HW2) trägt den Wächter: Verpolschutz, Sicherung, Spannungswächter, Regler 3,3 V, **ESP32-S3-Modul** (E1), Anschluss des PN5180,
    PhotoMOS für Pad 10, Pegelwandler für den Hauptknopf, Teiler `STROM_IN` und `VBUS_SENSE`, 5-V-Stern mit PTC, Ring-Lastschalter, Weiche, Reset-Schalter Pi → EN,
    USB-C-Buchse für Programmieren und Pi-Verbindung.
    **Nicht auf der Platine:** Pi, PiSugar, MAX98357A, PCM5102A, PN5180-Modul, Ring.
2.  **Fest gezeichnet** (nicht von Messungen abhängig): Verpolschutz am BAT-Eingang, Sicherung, Wächter-Schiene aus BAT, Entlade-FET an V33W, 5-V-Stern mit zwei Masse-Zonen und einem Sternpunkt,
    PTC und Ring-Lastschalter, Weiche mit Totzeit, PhotoMOS-Kontakt BAT → Pad 10, Teiler 220 kΩ / 390 kΩ mit R_SER 1 MΩ, Reset Pi → EN, Hauptknopf-Pegelwandler.
3.  **Als Bestückungsoption gezeichnet:** Regler (Buck-Boost oder LDO, beide mindestens 0,5 A), Wächter-Schwellen, TVDD (3,3 V fest oder Boost 5 V),
    USB-Schalter, Hall-Schalter (nur Platz), TVS und Entladewiderstand am Ladeeingang, Sicherungswert, Strom-Begrenzer-Widerstand am Reglereingang.
4.  **Größte Änderung gegenüber dem Ein/Aus-Entwurf:** Der Hauptknopf liegt laut Entscheidung vom 01.12. (Weg B) parallel zu **BTN**, nicht zu Pad 10.
    Der ESP32 liest ihn als Weckquelle (GPIO 16). Seit Rev. 2 über einen N-FET: **aktiv tief**, Firmware weckt dafür mit Tief-Pegel (3.6).
5.  **Ring am Pi:** SPI0 (GPIO 10 und 11), wie an Box 1 gebaut. GPIO 23/24 aus dem Ein/Aus-Entwurf entfallen.
    Die Weiche ersetzt den heutigen Pegelwandler (ein 74AHCT125).
6.  **Pins (E1):** Mit dem Modul sind alle GPIO 0 bis 21 als Pads herausgeführt.
    Gebraucht werden 15 Pins (Variante B) oder 16 (Variante A); GPIO 6 und 7 bleiben für Optionen frei.
7.  **Kopfhörer (E3):** eigene kleine Platine, nicht auf der Träger-Platine (Abschnitt 8). Seine 3,3-V-Leitung vom Pi steht in Abschnitt 6.
8.  **Modul (Recherche, Abschnitt 11):** ESP32-S3-WROOM-1-N8, LCSC C2913198. Programmieren über die native USB-Schnittstelle (GPIO 19/20) an einer 16-poligen USB-C-Buchse, Boot- und Reset-Taster auf der Platine.
9.  **Ruhestrom Aus (3.14):** etwa 26 µA typ. und 38 µA max. ohne PN5180 (Variante TPS63802). Der PN5180 im Leerlauf-Betrieb (LPCD) dominiert danach.
10. **Offen für Tobias:** Abschnitt 9.2.

---

## 2. Blockbild

### 2.1 Stromwege

```
 PiSugar 3 Plus
 ┌───────────────────────────────────────────────────────────────────────────┐
 │ Pad 2 BAT (3,0..4,2 V)   Pad 11 5V-Ausgang   Pad 1 GND   Pad 8 5V-Eingang │
 └──────┬──────────────────────┬──────────────────┬──────────────▲──────────┘
        │ BAT_PAD              │                  │              │ (dicke Litze,
        ▼                      │                  │              │  Ladestrom NICHT
   [Q_RP P-FET Verpolschutz]   │                  │              │  über die Träger-
        │ BAT_RAW ─► [U2 Wächter misst hier, 50 ms Filter]       │  Platine)
        ▼                      │                  │         Buchsen-Platine
   [F1 Sicherung]              │                  │         (Buchse, 2×5,1 kΩ CC,
        │ BAT_F                │                  │          TVS/10 kΩ)
        ├─► [U3 Regler 3,3 V, EN = SUP_OK] ──► V33W               │ VBUS_IN (dünner Abgriff)
        │        V33W ─┬─► ESP32-Modul 3V3                        ▼
        │              ├─► PN5180 +3.3V               [Teiler 220k/390k + 1 MΩ] ─► STROM_IN (GPIO 15)
        │              ├─► (bei TVDD B auch PN5180 +5V)
        │              └─◄ [Q_BL Entlade-FET, an wenn SUP_OK tief]
        ├─► [U4 Boost 5 V mit Lasttrennung, EN = GPIO 5] ─► TVDD_5V ─► PN5180 +5V   (nur TVDD A)
        ├─► 1 kΩ ─► [U5 PhotoMOS-Kontakt] ─► Pad 10                (GPIO 18 schaltet)
        └─► Hauptknopf K1 ─► BTN-Pad (Pad 9 [zu prüfen]) ─► [Q3 Pegelwandler] ─► HAUPT_IN (GPIO 16, aktiv tief)

   5V_STERN (GND_PWR-Zone, Sternpunkt SP1 am Pad-1-Anschluss)
        ├─► Leitung zum Verstärker (1000 µF am Verstärker, nicht auf der Platine)
        ├─► Leitung zur Kopfhörer-Platine / PCM5102A
        ├─► [Teiler 220k/390k + 1 MΩ] ─► VBUS_SENSE (GPIO 17)
        └─► [F2 PTC 1,1 A] ─► [U6 Lastschalter] ─► 5V_RING ─► 220 µF ─► Ring
                                        └─► 5V_RING versorgt auch U7 (Weiche)
   Der Pi selbst hängt über die Federstifte des PiSugar am Header, nicht am Stern.
```

### 2.2 Signalwege

```
 ESP32-S3-WROOM-1-N8 (Modul U1)                          Gegenseite
 ──────────────────                                       ──────────
 GPIO 8,9,10,11,12,13  ◄── SPI + RST + BUSY ──►  PN5180 (RST, BUSY, NSS, MOSI, SCK, MISO); 33 Ω in NSS, MOSI, SCK
 GPIO 14 (IRQ, Weck)   ◄───────────────────────  PN5180 IRQ
 GPIO 1 / 2 (Ring-SPI) ─► 330 Ω ─► U7 Gatter 1/2 ┐
 Pi GPIO 10 / 11       ─► 1 kΩ ─► U7 Gatter 3/4  ├─► 47 Ω ─► Ring DI / CI  (10 kΩ nach GND_PWR)
 GPIO 4 (RING_SEL)     ─► Q1 Inverter ─► /OE 1,2 │      Standard (Pull-down): Pi treibt
                       ─► RC + Diode ──► /OE 3,4 ┘      (Totzeit beim Umschalten, 3.8)
 GPIO 21 (RING_FET)    ─► D1 ─┐
 Pi GPIO 23 (RING_EN_PI) ─► 1 kΩ ─► D2┴─► EN von U6 (47 kΩ nach GND)   Ring-Freigabe: ESP32 ODER Pi
 GPIO 18 (PAD10)       ─► 330 Ω ─► LED von U5 (100 kΩ nach GND)
 GPIO 17 (VBUS_SENSE)  ◄─ 1 MΩ ◄─ Teiler ◄─ 5V_STERN               Pi hat 5 V?
 GPIO 15 (STROM_IN)    ◄─ 1 MΩ ◄─ Teiler ◄─ VBUS_IN der Buchse      Strom am Eingang?
 GPIO 16 (HAUPT_IN)    ◄─ Q3 (Pull-up 100 kΩ an V33W) ◄─ BTN-Pad    Hauptknopf (Weckquelle, aktiv tief)
 GPIO 5  (TVDD_EN)     ─► EN von U4 (nur TVDD A)
 EN (Reset)            ◄─ Q2 ◄─ Pi GPIO 24 (ESP_RESET)            Harter Reset durch den Dienst
 USB-C-Buchse J_USB    ◄── USB-Kabel (D+/D−/GND; VBUS nur am ESD-Array) ──► Pi USB oder Mac   (3.4)
 Kopfhörer: Pi GPIO 4 (SD_MODE-Weg), Pi GPIO 26 (Stecker erkannt)   (Abschnitt 8, nicht auf dieser Platine)
```

---

## 3. Blöcke

Bauform: SMD für Bestückung beim Hersteller. Vorschlag JLCPCB (Brief, Abschnitt 4). Passive Teile 0603, wenn nicht anders genannt (Vorschlag, [zu prüfen] gegen den Bestand).
Für alle Teile gilt: LCSC-Nummer **[LCSC suchen]**, Basic Parts bevorzugen. Die Teile der Messungen sind **DIP, TO-92 oder THT** (Bestellliste). Jedes SMD-Gegenstück ist **nicht das gemessene Teil**.
Es braucht eine eigene Prüfung am Datenblatt (besonders 3,3-V-Ansteuerung, Sperrstrom) und, wo es geht, eine Stichprobe am ersten Muster.

### 3.1 Block B1: Eingang BAT, Verpolschutz, Sicherung, Messpunkte (HW7, H1, S11, S16, S17)

*   **Netze:** `BAT_PAD` (Stecker, PiSugar Pad 2), `BAT_RAW` (hinter Q_RP), `BAT_F` (hinter der Sicherung), `GND_LOG`, `GND_PWR` (3.12).
*   **Bauteile:**
    *   **Q_RP (neu, S11):** P-FET als Verpolschutz, Source zur Last, Drain zum Stecker, Gate an `GND_LOG`. Im Normalbetrieb leitet er über den Kanal (Gate-Source −3,0 bis −4,2 V). Bei verdrehtem Akkustecker sperrt die Body-Diode. Anforderung: Logic-Level-Typ, Vgs(th) höchstens −1,2 V `[aus Kenntnis, zu prüfen]`, Rds(on) ≤ 100 mΩ bei −2,5 V, Vgs-Maximum ≥ 8 V, Strom ≥ 2 A. Typ **[LCSC suchen]** (AO3401/Si2301-Klasse `[aus Kenntnis]`). Abfall bei 0,5 A: unter 0,05 V `[gerechnet]`. Leckstrom: nA-Bereich, in der Bilanz (3.14).
    *   **F1:** rückstellbare Sicherung (PTC), **Haltestrom 1,0 A bei Variante B, 1,5 A bei Variante A** (S16, Rechnung unten). SMD 1206/1210. Innenwiderstand für 1,0 A etwa 0,1 bis 0,2 Ω `[aus Kenntnis, zu prüfen am Typ]`; Typ **[LCSC suchen]**. Im Test sind PTC 0,5 A leaded (Bestellliste, Mouser 650-RXEF050) und gelten nicht für die Platine.
    *   Messbrücken SJ_M1 (BAT_F → Regler) und SJ_M2 (Regler → V33W): Lötbrücke oder 0 Ω, zum Auftrennen für M3 ohne Löten am Regler. **SJ_M1 darf auch mit 0,47 bis 1 Ω bestückt werden** (Begrenzung des Einschaltstoßes, 3.2).
    *   Messpunkte: Liste in 3.15.
*   **Rechnung F1 (S16):** Strom aus dem Akku bei 3,0 V Klemmenspannung (Regler-Wirkungsgrad 0,9 angenommen `[Annahme]`):
    *   Variante B: ESP32 aktiv 0,10 A `[Annahme, M2]` + PN5180 0,25 A (Herstellerangabe Maximum) = 0,35 A auf V33W. Eingang: 0,35 × 3,3 / (3,0 × 0,9) = **0,43 A** dauernd, Spitzen bis 0,5 A.
    *   Variante A: dazu Boost: 0,25 A × 5 V / (3,0 × 0,85) = 0,49 A, plus Rest 0,18 A = **0,67 A**, Pulse höher `[Annahme]`.
    *   Haltestrom sinkt bei 60 °C im Gehäuse um 20 bis 30 % `[aus Kenntnis]`. Gewählter Haltestrom H ≥ I / 0,7: B: 0,43 / 0,7 = 0,61 A → **1,0 A**; A: 0,67 / 0,7 = 0,96 A → **1,5 A**. Ein PTC löst erst bei etwa dem Doppelten des Haltestroms aus (Sekunden). Der Einschaltstoß von 2 bis 3 A für 0,25 ms (3.2) löst ihn nicht aus `[aus Kenntnis, zu prüfen]`.
    *   Der Schutz der Litze zu Pad 2 gilt nur bei Sicherung am Abgriff (E7, Entscheidung vor Layout, Tor L0 in 9.3).
*   **Begründung:** Sicherung am Pad 2, Leitung kurz und gesichert (Review H1, HW7). Läuft die Litze vom Pad zur Platine, ist dieses Stück ungeschützt. Zwei Wege: F1 auf der Platine mit Litze ≤ 5 cm (zugentlastet, Vorschlag) oder F1 als Teil direkt am Pad (dann Platzhalter-Brücke auf der Platine). **Entscheidung E7 vor Layout-Beginn** (S17, 9.2).
*   **Spannungsabfall:** Q_RP (< 0,05 V) plus PTC (≈ 0,1 V bei 0,5 A) = etwa 0,15 V zwischen Pad und `BAT_F`. In M2 mitmessen `[zu prüfen]`.

### 3.2 Block B2: Spannungswächter und Regler 3,3 V (HW7, P10, H1, S2, S3, S7, S8)

*   **Netze:** `BAT_RAW`, `BAT_F`, `V33W` (Schiene des Wächters), `SUP_OK` (Freigabe vom Wächter zum Regler), `SUP_BAD` (nur für Q_BL).
*   **U2 Spannungswächter (S7):**
    *   **Messpunkt: `BAT_RAW`** (vor F1, hinter Q_RP). U2 sieht damit nur den Einbruch durch den Akku-Innenwiderstand, nicht den durch den PTC. U2 wird auch aus `BAT_RAW` versorgt.
    *   Schwellen (HW7): **aus bei 3,20 V, an ab 3,50 V**, Hysterese 0,30 V.
    *   **Rechnung Hysterese:** Einbruch durch Dauerlast B: 0,43 A × Ri (0,3 Ω `[Vermutung]`, M2) = **0,13 V**; Faktor 2,3 unter der Hysterese ✓. Einbruch durch den Einschaltstoß (siehe unten): bis 0,7 V für 0,25 ms. Das filtert das RC-Glied weg (Rechnung unten). Wäre der Messpunkt hinter F1 (zusätzlich 0,15 Ω × 0,43 A = 0,06 V Dauer, 0,36 V Stoß), bliebe die Hysterese nur knapp ausreichend; darum vor F1.
    *   **Verzögerung (S7):** RC am Teilerknoten des Komparators. Teilerwiderstand gesamt ≥ 10 MΩ, Quellwiderstand am Knoten etwa 3 MΩ, C 15 nF → τ = 3 MΩ × 15 nF = **45 ms**. Wirkt auf Ein und Aus (Abschalten 45 ms später, unkritisch). Teilerstrom 4,2 V / 10 MΩ = 0,42 µA `[gerechnet]` (in 3.14).
    *   **Typ:** (S2) Nanopower-Komparator mit Referenz und Widerstandsnetz, Hysterese frei wählbar, Ausgang push-pull (High = `BAT_RAW`-Pegel), Versorgung ab 2,5 V, Iq ≤ 0,5 µA, **Typ offen `[zu prüfen]`**. (S1) Supervisor-IC mit fester Schwelle (TPS3839-Klasse): Hysterese klein `[zu prüfen]`, reicht vermutlich nicht für 0,30 V. Footprint für S2, S1 nur als Layoutwunsch.
*   **U3 Regler 3,3 V (S2).** Regel: **kein Regler unter 0,5 A** (Datenblatt-Forderung des Moduls, 3.4, Obergrenze der Spitze 0,43 A + Reserve).
    *   Datenblatt-Prüfung `[DB]`: **TPS7A02 liefert höchstens 200 mA** (nur 200 mA, Iq 25 nA): **gestrichen**. **TPS63900 liefert höchstens 0,4 A** („Output current VI ≥ 2,0 V, VO = 3,6 V: 0,4 A“; der Review nahm 0,9 A an, das stimmt nicht): **unter 0,5 A, aus V1 gestrichen** (Frage 9.2, Nr. 1).
    *   **R-BB (Empfehlung): TPS63802** (Buck-Boost, 2 A, Eingang 1,3 bis 5,5 V, Start ab 1,8 V, Iq 11 µA typ., **echte Lasttrennung** im Aus, Abschaltstrom typ. 45 nA, EN-Schwelle steigend 1,1 V, Ausgang einstellbar, VFB 0,5 V) `[DB]`. DFN 3 × 2 mm `[zu prüfen]`.
        *   Ausgang 3,30 V: R2 = 100 kΩ (Datenblatt: R2 höchstens 100 kΩ), R1 = R2 × (3,3 / 0,5 − 1) = **560 kΩ**, 1 %. Fehler durch Eingangsstrom IFB (100 nA max.): 100 nA × (560 kΩ ∥ 100 kΩ = 85 kΩ) = 8,5 mV (0,26 %) ✓. Teilerstrom 3,3 V / 660 kΩ = **5,0 µA** (in 3.14).
        *   Spule 0,47 µH (0,37 bis 0,57 µH effektiv), C_IN effektiv 4 bis 5 µF (Vorschlag 22 µF), C_OUT effektiv ≥ 7 µF bei VO > 2,3 V, **keine obere Grenze** `[DB]`. MODE = GND (Sparmodus, Iq 11 µA).
        *   Soft-Start: Stromgrenze steigt in 224 µs auf den Endwert, Verzögerung ab EN 321 µs `[DB]`.
    *   **R-LDO: TLV757P** (fest 3,3 V, **1 A**, Iq 25 µA typ. (31 µA max. bei 25 °C, 33 µA bei 85 °C), Dropout höchstens 425 mV bei 1 A, **aktive Ausgangs-Entladung**, C_OUT 1 bis **200 µF**, Startzeit 550 µs, Abschaltstrom ≤ 1 µA) `[DB]`. SOT-23-5.
        *   Folge: `V33W` = `BAT_F` − Dropout. Bei Abschaltung (3,20 V am `BAT_RAW`, `BAT_F` etwa 0,1 V tiefer) liegt V33W bei etwa 2,9 bis 3,0 V `[gerechnet, Dropout-Kurve nicht gelesen]`. Das ist knapp über der Modul-Untergrenze 3,0 V. TVDD B (PN5180-Sender an V33W) bekommt dann weniger Pegel; **M0 muss auch bei 3,0 V gelten** `[zu prüfen]`.
        *   C_OUT insgesamt (Regler + Modul + C_TVDD) 144 µF < 200 µF ✓.
    *   Beide Typen sind am Datenblatt gelesen, nicht am Muster gemessen. Entscheidung Buck-Boost oder LDO bleibt bei M2/M3 (E12).
*   **Rückspeisung bei totem `V33W` (S3, gerechnet):**
    *   Fall: Akku unter 3,2 V, U2 hat U3 abgeschaltet, Ladegerät wird eingesteckt, `VBUS_IN` = 5 V. Das ist der Normalfall nach Tiefentladung.
    *   Teiler `STROM_IN` (220 kΩ / 390 kΩ): Knotenspannung 5 V × 390 / 610 = **3,20 V**, Quellwiderstand 220 kΩ ∥ 390 kΩ = 141 kΩ. Über die Schutzdiode des ESP32-Pins (0,6 V) in die tote Schiene: ohne Serienwiderstand (3,20 − 0,6) / 141 kΩ = **18 µA**; mit **R_SER = 1 MΩ**: (3,20 − 0,6) / (141 kΩ + 1 MΩ) = **2,3 µA** je Pin. Beide Teiler (`STROM_IN`, `VBUS_SENSE`) zusammen **4,6 µA**.
    *   Ohne Entlastung würde `V33W` auf etwa **2,6 V** steigen (Schutzdiode 0,6 V unter dem Knoten) und den ESP32 und den PN5180 halb versorgen.
    *   **Abhilfe: Entlade-FET Q_BL.** N-FET, Drain über R_BL 1 kΩ an `V33W`, Source an `GND_LOG`, Gate an `SUP_BAD`. `SUP_BAD` = Drain von Q_INV (N-FET, Gate an `SUP_OK`) mit Pull-up 10 MΩ nach `BAT_RAW`. Ist `SUP_OK` hoch, leitet Q_INV, `SUP_BAD` ist tief, Q_BL sperrt. Ist `SUP_OK` tief, sperrt Q_INV, `SUP_BAD` geht über 10 MΩ auf `BAT_RAW`, Q_BL leitet und zieht `V33W` auf GND. `V33W` bleibt dann bei 4,6 µA × 1 kΩ = **5 mV** ✓. Kosten: Pull-up-Strom nur im Betrieb: 4,2 V / 10 MΩ = **0,42 µA** (3.14). Bei `BAT_RAW` unter etwa 2,5 V schaltet Q_BL nicht voll durch `[zu prüfen]`.
    *   Ohne Q_BL (Gegenprobe): Entladewiderstand 1 MΩ nach Review-Vorschlag hielte `V33W` bei 4,6 µA × 1 MΩ = 4,6 V, also auf der Dioden-Grenze 2,6 V. Ein Widerstand von 100 kΩ (0,46 V) kostete 33 µA im Betrieb. Darum der gesteuerte FET.
    *   **Hauptknopf:** über Q3 (3.6), kein Strompfad nach `V33W`. Auch bei dauernd gedrücktem K1 fließt nichts zurück.
    *   Q_BL entlädt `V33W` beim Abschalten schnell (R_BL 1 kΩ × 144 µF = 0,14 s). Beim LDO ist das zusätzlich die aktive Entladung des Reglers `[DB]`.
    *   **Neue Messung M3b** (9.3): „Ladegerät bei leerem Akku“, `V33W` mit Oszilloskop und µA-Messung.
*   **Einschaltstrom, C_OUT, Softstart (S8, gerechnet):**
    *   Kapazität an `V33W` (B): C_OUT Regler 22 µF + C_M1 22 µF + C_M2 0,1 µF + C_TVDD 100 µF = **144 µF** (nominal). Ladung Q = 144 µF × 3,3 V = **0,475 mC**.
    *   **TPS63802:** Stromgrenze erreicht den Endwert in 224 µs; Ausgangsstrom höchstens 2 A. Q / 2 A = 0,24 ms. Spitze **2 A am Ausgang**, am Eingang bei 3,0 V Klemme 2 × 3,3 / (3,0 × 0,85) = **2,6 A**, Dauer etwa 0,25 ms. Einbruch am Akku: 2,6 A × 0,3 Ω = **0,8 V** (`BAT_RAW`), am `BAT_F` zusätzlich 2,6 A × 0,15 Ω = 0,4 V. Eingang von U3 sinkt auf etwa 1,8 V, über der Abschaltschwelle (UVLO fallend 1,25 V) ✓. U2 filtert 0,25 ms gegen τ = 45 ms: Mittelwert 0,8 V × 0,25 / 45 = **5 mV** ✓. F1 löst bei 0,25 ms nicht aus `[aus Kenntnis]`.
    *   **TLV757P:** Startzeit 550 µs, gleichmäßiger Anstieg. Strom Q / 0,55 ms = **0,86 A** (Stromgrenze höher `[DB]`); Einbruch am Akku 0,26 V ✓.
    *   Ob der Stoß für PiSugar (läuft gerade der Pi?) schadet, ist `[zu prüfen]` in M2. Falls ja: **SJ_M1 mit 0,47 bis 1 Ω** bestücken und C_IN am Regler vergrößern, oder C_TVDD kleiner.
    *   **C_TVDD (100 µF) sitzt am Stecker J_PN**, nahe am Kabel zum PN5180 (S8), nicht am Regler. Nur **Keramik** (Leckstrom nA); Polymer- oder Elko-Typen hätten µA Leckstrom (in 3.14).
    *   EN-RC am Modul (10 kΩ / 1 µF) verzögert den Start des ESP32 um etwa 10 ms. V33W ist nach 1 ms stabil (TPS63802: 0,3 ms Verzögerung plus 0,25 ms Anstieg), also vor EN ✓ `[gerechnet]`.
*   **Begründung:** Review H1 (der Regler hat keine passende „Unterspannung“). Ein eigener Wächter mit Hysterese am Enable des Reglers. Danach weckt nur noch Strom am Eingang (HW7). Ruhestrom **mit** 20 µA Last messen, nicht im Leerlauf (Ein/Aus 5.1).
    Der Wächter schaltet bei 3,2 V ab; der ESP32 und der PN5180 müssen bis dahin laufen (PN5180 VDD ab 2,7 V `[Herstellerangabe, research.md P10]`).

### 3.3 Block B3: PN5180-Anschluss und TVDD (H-G1, M0, S12, S22, S23)

*   **Netze:** `V33W`, `TVDD_5V` (nur Variante A), `PN_5V` (Pin +5V des Moduls), `PN_IRQ`, SPI und Steuerleitungen.
*   **Bauteile:**
    *   J_PN: **14-poliger** Stecker für das PN5180-Kabel (S22). Das Modul „PN5180-NFC R1.1-170710“ hat 13 Pins (+5V, +3.3V, RST, NSS, MOSI, MISO, SCK, BUSY, GND, GPIO, IRQ, AUX, REQ; `design_draft.md` Ein/Aus 5.3, Zeilen 262 bis 266).
        Gebraucht werden zehn Signale. **Reihenfolge mit Masse zwischen den Signalen:** 1 `PN_5V`, 2 GND, 3 `V33W`, 4 RST, 5 GND, 6 NSS, 7 SCK, 8 GND, 9 MOSI, 10 MISO, 11 GND, 12 BUSY, 13 IRQ, 14 GND. Kabel **höchstens 15 cm**, Flachkabel mit den GND-Adern an diesen Stellen. Gegenstück am PN5180-Modul: Litzen oder Stiftleiste, Typ `[zu prüfen]`.
    *   **Serienwiderstände 33 Ω** in `NSS`, `SCK`, `MOSI`, direkt am ESP32-Modul (Quelle, dämpft Reflexionen bei SPI bis 10 MHz `[aus Kenntnis]`). MISO: kein Widerstand am Master; 33 Ω als DNP-Platz am Eingang des ESP32 `[zu prüfen]`.
    *   SJ_TVDD (Lötbrücke, 3-Pad): Stellung **B** = `V33W` an `PN_5V`. Stellung **A** = `TVDD_5V` an `PN_5V`.
    *   **U4 Boost-Wandler (nur Variante A) (S12):** Eingang `BAT_F` (3,0 bis 4,2 V), Ausgang 5 V, Enable von GPIO 5.
        **Auswahlkriterium (neu): Boost mit echter Lasttrennung („true shutdown“).** Ein Standard-Boost hat im Aus einen Durchgangspfad Eingang → Spule → Diode → Ausgang; `PN_5V` läge dann bei etwa `BAT` − 0,3 V und speiste den PN5180 über Pin +5V, auch im Aus. Ruhestrom abgeschaltet ≤ 1 µA. Kann kein Typ das, kommt **U4b** dazu: Lastschalter (TPS22918-Klasse, wie U6) hinter dem Boost, Enable ebenfalls GPIO 5. **Kein Typ benannt** (nicht am Datenblatt geprüft `[zu prüfen]`).
        Strom: PN5180 180 mA typisch, 250 mA maximal am +5V-Pin (Ein/Aus research.md, Tabelle 1.4, `[Herstellerangabe]`). Aus 3,0 V Akku wären das 0,49 A (3.1).
    *   **C_TVDD: 100 µF Keramik am Stecker J_PN, bestückt bei A und B** (S23): Die Pulse des PN5180 (bis 250 mA) brauchen den Puffer in beiden Fällen.
    *   Pull-down 100 kΩ am Enable von U4 (Standard „aus“).
*   **Varianten:** Abschnitt 4, Zeile V3. **Das Modul wird auf der Platine nicht durchgemessen.** Ob am +3.3V-Pin des Moduls ein Regler hängt, ist offen (Ein/Aus 5.3, Review Messung 1): `[zu prüfen]`.
*   **Begründung:** B = kein Wandler im Aus (Entscheidungsregel Tobias, Ein/Aus 5.3). A = volle Reichweite. Die Variante C (+5V aus Pi) ist verworfen (H-G1b).

### 3.4 Block B4: ESP32-Modul, USB, Boot, Reset (E1, HW2, P-HW5, H13, H23, S4, S5, S9, S14, S15, S29, S31)

Quellen und Messwerte: Abschnitte 11.1 bis 11.4. Zeichen wie oben: `[Datenblatt]` = WROOM-1-Datenblatt v1.8, `[HDG]` = Espressif Hardware Design Guidelines (ESP32-S3), `[DB]` = in Rev. 2 gelesen (11.4).

*   **Modul U1: ESP32-S3-WROOM-1-N8** (8 MB Quad-Flash, **kein PSRAM**). LCSC **C2913198**, bei JLCPCB als Extended Part geführt, Bestückung nur im Standardverfahren (kein „Economic“) `[Web]`. Größe 18,0 × 25,5 × 3,1 mm, Pads 1,27 mm Rastermaß `[Datenblatt]`.
    **Warum dieses Modul:** (1) gleiche Chipfamilie wie die SuperMini, gleiche Firmware. (2) Ohne Octal-PSRAM sind GPIO 35 bis 37 frei; wir brauchen sie nicht, aber die Wahl „N8“ statt „N8R8“ vermeidet die Sperre. (3) Ohne PSRAM kein Mehrstrom im Schlaf (Datenblatt Tabelle 6-7, Fußnote: PSRAM-Strom kommt dazu, z. B. 40 µA bei 2 MB Quad im Light-sleep). (4) Alle GPIO 0 bis 21 liegen als Randpads, auch GPIO 19/20 (USB). (5) Pads am Rand, von Hand nachlötbar; beim MINI-1 liegen 65 Pads nur unten.
    **Alternativen:** `-N4` (4 MB, C2913197, etwas billiger). `MINI-1-N8` (C2913206, 15,4 × 20,5 mm, ebenfalls Extended, alle GPIO 0 bis 21 vorhanden, aber nur Pads unten). Beide bleiben im Rückfall. Flash 4 MB reicht, wenn das Wächter-Firmware-Image samt zweitem Slot passt `[zu prüfen]` (8 MB lässt Platz für OTA).
*   **Netze:** `V33W` → Pin 2 (3V3). GND: Pin 1, Pin 40 und EPAD (Pin 41). Das EPAD wird verlötet (bessere Wärme, Datenblatt Abschnitt 9: „nicht Pflicht“), Lötpaste nicht zu viel (Datenblatt).
*   **Pegelgrenzen der Eingänge (S1, S18) `[DB]`:** Tabelle 5-4 des ESP32-S3-Datenblatts: **VIH mindestens 0,75 × VDD, VIL höchstens 0,25 × VDD**, Eingangsstrom IIH/IIL höchstens 50 nA, Obergrenze VIH VDD + 0,3 V. Bei VDD = 3,3 V: VIH ≥ 2,475 V, VIL ≤ 0,825 V; bei 3,6 V: VIH ≥ 2,70 V. Damit ist bestätigt: 2,06 V aus dem alten Teiler waren kein gültiges High.
*   **Entkopplung:** Direkt an Pin 2: C_M1 ≥ 10 µF und C_M2 100 nF `[HDG: „mindestens 10 µF am Stromeintritt“, 0,1 µF am Chip]`. Das Referenzschema des Moduls zeigt 22 µF und 100 nF `[Datenblatt Abschnitt 9, Zuordnung zu den Pins im Bild nicht lesbar]`. Vorschlag: 22 µF (X5R, 0805) plus 100 nF, zusätzlich C_OUT des Reglers (B2). Leiterbahn 3,3 V mindestens 25 mil (0,64 mm) `[HDG PCB-Layout]`.
*   **Strom:** Das Datenblatt verlangt eine Versorgung, die **mindestens 0,5 A** liefern kann (Tabelle 6-2, Zeile „Current delivered by external power supply“). Das gilt für den Funkbetrieb. Der Wächter nutzt kein WLAN/BLE; sein Spitzenstrom beim Booten ist **nicht** belegt `[zu prüfen]`, M2/M3 messen ihn mit. Entschieden nach `resolve.md`: **Regler mindestens 0,5 A** (3.2), F1 mit Reserve (3.1).
*   **EN (Reset):** R_EN 10 kΩ von `V33W` nach EN, C_EN 1 µF von EN nach GND (RC-Verzögerung beim Einschalten) `[Datenblatt Abschnitt 9, HDG: „R = 10 kΩ, C = 1 µF üblich“]`. EN darf nie offen sein. Haltezeit tRST ≥ 50 µs, tSTBL ≥ 50 µs `[HDG]`.
    SW_RST (Taster nach GND) parallel zu C_EN. **Q2** (N-FET Logic-Level, SOT-23): Drain an EN, Source an GND, Gate über R_G1 1 kΩ vom Pi (GPIO 24), R_GD 100 kΩ Gate nach GND. Q2 entlädt C_EN und hält EN tief; Impuls vom Pi etwa 100 ms. FET-Auswahl: Abschnitt 3.8 (Vgs(th) ≤ 1,5 V). Damit gilt **RST-1** (V12 entschieden); der Weg „RST-2“ über den Regler entfällt.
*   **Boot (GPIO 0):** Intern schwacher Pull-up, Standard-Bootmodus ist SPI-Boot (Datenblatt Tabelle 4-1). HDG: „externer Pull-up am GPIO 0 empfohlen, keine großen Kondensatoren am Pin“. R_B0 10 kΩ nach `V33W` (Wert `[zu prüfen]`, die Quelle nennt keinen). SW_BOOT (Taster) von GPIO 0 nach GND.
    Von Hand in den Download-Modus: SW_BOOT halten, SW_RST drücken und loslassen, dann SW_BOOT loslassen.
*   **Strapping-Pins (S14) `[DB]`:** GPIO 45 und 46 (intern Pull-down) bleiben **unbeschaltet**; GPIO 46 tief (Standard) und GPIO 0 hoch ergeben SPI-Boot `[Datenblatt Tabelle 4-1 und HDG]`.
    **GPIO 3** hat keinen internen Pull. Das Datenblatt (Tabelle 3-5, Abschnitt 3.4) sagt: Mit den Werkseinstellungen der eFuses (EFUSE_STRAP_JTAG_SEL = 0) wird GPIO 3 **ignoriert**; nur mit gesetzter eFuse muss der Pin von außen fest beschaltet sein. Entscheidung: **offen lassen**, dazu ein **unbestückter** Platz für 10 kΩ nach GND (R_J3, DNP) für den Fall, dass die eFuse je gesetzt wird. HDG-Checkliste: abgehakt.
*   **Programmierweg (Hauptweg): native USB (S4).** GPIO 19 (D−, Pin 13) und GPIO 20 (D+, Pin 14) über je einen Serienwiderstand R_D 22 Ω (`[HDG: 22/33 Ω, Kondensatoren nach GND zunächst unbestückt]`) und ein ESD-Array an eine **16-polige USB-C-Buchse J_USB** (nur USB 2.0).
    *   **Buchse festgelegt:** 16-polig, Vorschlag **LCSC C165948 (TYPE-C-31-M-12)**, SMD, 16 Kontakte, 5 A, mit Schirmpads `[Web, 11.4]`. Der Status Basic/Extended und die Pinbelegung am Hersteller-Datenblatt sind `[zu prüfen]` (die Quelle nennt für Teile dieser Klasse auch SBU-Pins und vier Schirmpads).
        6-polige Buchsen (VBUS, GND, CC1, CC2) haben **keine** Datenleitungen und scheiden hier aus. Die „SCCC 6-Pin“ aus B-028 gehört zur Buchsen-Platine (nur Strom, 3.9).
    *   **D+/D− zusammenlegen:** Die Buchse führt D+ doppelt (A6, B6) und D− doppelt (A7, B7). In der Buchse sind sie je Paar verbunden (USB-C-Aufbau `[Web, 11.4]`); auf der Platine werden A6 mit B6 und A7 mit B7 **mit möglichst kurzem Stich** verbunden, das Paar läuft danach als ein 90-Ω-Paar. SBU1/SBU2 bleiben offen.
    *   **CC1, CC2:** je 5,1 kΩ nach GND (R_CC, damit ein USB-C-Host die Verbindung erkennt; auch die Buchsen-Platine nutzt 5,1 kΩ, B-028 `[aus Kenntnis, zu prüfen]`).
    *   **Schirm:** über **1 MΩ ∥ 4,7 nF nach `GND_LOG`** (Entscheidung Rev. 2; vermeidet eine Masseschleife über Pi-Gehäuse oder Mac, leitet ESD ab). Lötbrücke SJ_SH (0 Ω, DNP) als Alternative „Schirm direkt an GND“ `[zu prüfen]`.
*   **ESD-Array U9 (S5):** **USBLC6-2SC6** (ST, SOT-23-6) `[DB]`: Leckstrom IRM höchstens **150 nA** bei 5,25 V (Pin gegen GND), Kapazität höchstens 3,5 pF je Leitung, Durchbruch 6 V min. (VBUS gegen GND), Klemmspannung 12 V bei 1 A. Das Array hat einen **VBUS-Pin (Pin 5)**.
    *   **Festlegung:** Pin 5 an das Netz **`VBUS_USB`** (VBUS-Pad der Buchse), **nicht** an `V33W`. `VBUS_USB` hängt sonst an nichts. Ergebnis: Das Array bekommt 5 V vom Host (Pi oder Mac) und klemmt D+/D− bei etwa 5,6 V. Es gibt **keinen** Strompfad von `VBUS_USB` zu `V33W`: Die Klemmdiode Leitung → VBUS ist in Sperrrichtung, solange VBUS höher ist als die Leitung.
    *   Ohne Kabel schwebt `VBUS_USB`; dann gilt: kein Strom (nur Kapazität). Ein Anschluss von Pin 5 an `V33W` entfällt, weil ein hoher Pi-Pegel auf D+ bei totem `V33W` über die Klemmdiode zurückspeisen würde.
    *   Leckstrom im Aus: ohne Kabel 0; mit Kabel höchstens 2 × 0,15 µA (3.14).
*   **Der VBUS-Pin der Buchse bleibt vom Wächter getrennt.** Folge: Der Pi oder der Mac speisen die Schiene nicht (das Problem „zwei Regler auf einer Schiene“, H13, entfällt); `SJ_3V3` und das Spezialkabel ohne VBUS-Ader entfallen, ein **normales USB-Kabel** genügt. Zum Flashen am Mac muss `V33W` aus dem PiSugar oder einem Labornetzteil (TP_V33W, TP_GND) kommen. Diagramm 2.2.
    Leitungsführung: Differenzpaar 90 Ω ±10 %, gleich lang, geschlossene GND-Fläche darunter, wenige Vias `[HDG USB]`.
*   **Anforderung an die Firmware (S9, S15):** Die Firmware nutzt **USB-Serial-JTAG** (das Standard-USB des S3), **nicht** den OTG-Modus (TinyUSB). Der OTG-Betrieb bräuchte ein VBUS-Valid-Signal `[aus Kenntnis]`; die Platine liefert keines. Außerdem schaltet die Firmware den **USB-PHY nie ab** und belegt GPIO 19/20 nie anders; sonst geht das Update im Gerät (esptool vom Pi, ohne Taster) nicht. Siehe 9.1 Nr. 7.
*   **Programmierung im Gerät:** `esptool` vom Pi über das USB-Kabel zur Buchse. Ob der Auto-Reset in den Download-Modus über USB-Serial-JTAG ohne Taster klappt, ist `[zu prüfen]`; die HDG nennt Bedingungen, unter denen **kein** Auto-Download geht (USB-PHY von der Anwendung abgeschaltet oder anders belegt). Dann bleibt SW_BOOT/SW_RST oder der Q2-Reset durch den Pi plus gehaltenes GPIO 0 (nur als DNP-Platz, E11).
*   **Zweiter Weg (Notweg): UART0.** Pad-Reihe J_PROG (DNP, 1,27-mm-Raster oder Federstifte): TXD0 (Pin 37, GPIO 43), RXD0 (Pin 36, GPIO 44), GPIO 0, EN, V33W, GND. In TXD0 ein Serienwiderstand 499 Ω gegen Oberwellen `[HDG]`. Brauchbar, wenn die USB-Seite nicht läuft (Download über UART0 ist der Standardweg im Datenblatt).
*   **D+ beim Start:** D+ schwankt beim Einschalten zwischen hoch und tief; für einen stabilen Anfangszustand empfiehlt die HDG einen **externen Pull-up** `[HDG]`. Auf der Platine nur als DNP-Platz. Er wäre ein Weg für Rückspeisung in den Pi (M7, V5); die Entscheidung folgt M7.
*   **USB-Weg Pi, Fall U0 (Standard, wenn M7 bestanden):** USB-Kabel Pi (USB-A) → USB-C-Buchse der Platine. Die Datenleitungen laufen direkt zum Modul.
    **Bedingung „V33W aus, Pi an, Kabel steckt“ (S9, gerechnet):** Der Pi zieht D+ und D− über 15 kΩ nach GND (Host-Pull-downs `[aus Kenntnis]`). Ein Pin auf 0 V speist über seine Schutzdiode nicht zurück (die Diode zu `V33W` leitet erst über `V33W` + 0,6 V). Der Pi treibt D+ erst hoch, wenn er ein Gerät sieht (Pull-up am Gerät, hier nicht vorhanden, solange der PHY aus ist). Erwartung: **kein Strom in `V33W`**. Das gilt es in M7 zu belegen (Fälle in 9.3).
*   **USB-Weg, Fall U1 (wenn M7 den Pull-up an D+ als Rückspeisung zeigt, P4):** USB-Schalter U8 (FSUSB42/TS3USB221-Klasse, Ein/Aus 5.2) **in** D+/D− zwischen Buchse und Modul, **auf der Platine**; das zweite Kabel und J_USB_PI/J_USB_ESP entfallen. Freigabe: vom Teiler `VBUS_SENSE` (Hardware) oder GPIO 7 (Software); Polarität `[zu prüfen]`.
    **Freigabe-Pin (S31):** Das Signal kommt aus dem Teiler `VBUS_SENSE` (3,2 V) **über 1 MΩ**; bei totem `V33W` (Schalter unbestromt) darf der Pin keinen Strom in die Versorgung ziehen. Bedingung an den Typ: Freigabe-Pin mit **Ioff/Fail-safe** (Strom bei VCC = 0 im nA-Bereich) `[Datenblatt zu prüfen vor Bestückung]`. Der Schalter verschlechtert die Signalintegrität (Durchlasskapazität, Via-Zahl); HDG verlangt 90 Ω ±10 % und wenige Vias; darum ist U1 nur Rückfall. Zum Flashen am Mac (5-V-Stern aus) gibt es die Lötbrücke SJ_USBF („Schalter erzwungen an“). Vor einem Schalter: Pull-up per Register abschalten, solange `VBUS_SENSE` tief ist (Review H13 `[aus Kenntnis]`; M7 `usbpullup aus`).
*   **Antenne und Platz (S29):** **Der Wächter nutzt kein WLAN und kein BLE; Funk ist aus. Eine Funkzulassung und eine Antennen-Freistellung sind keine Vorgabe.** Ein verletzter Keepout stört die Funktion nicht. Trotzdem als Vorschlag: Modul an die Platinenkante, kein Kupfer und keine Bahn unter der Antenne (HDG: Antenne außerhalb der Platine oder Platine unter der Antenne ausschneiden, Maße nur im Bild des Datenblatts, **keine Zahl im Text** `[zu prüfen]`, im KiCad-Footprint ablesen). Ring, PN5180-Kabel und Netzteil-Leitungen nicht über der Antenne. Der Zugang zu EN- und Boot-Taster liegt außerhalb dieser Zone.
*   **Tiefschlaf (Datenblatt Tabelle 6-7):** Deep-sleep mit RTC-Speicher und RTC-Peripherie an: **typisch 8 µA**; nur RTC-Speicher: 7 µA; EN tief: 1 µA. Das ist der Chip (Modul) ohne Last. Wecken über EXT1 und gehaltene Ausgänge brauchen die RTC-Peripherie `[aus Kenntnis, zu prüfen]`. Nur GPIO im RTC-Bereich (GPIO 0 bis 21) lassen sich im Tiefschlaf steuern `[HDG]`.
*   **Glitches beim Einschalten:** Einige Pins zeigen beim Einschalten kurze Pegel (HDG, Tabelle „Power-Up Glitches on Pins“). Die Wirkung auf PAD10, RING_FET und die Weiche ist `[zu prüfen]` (Pull-downs R_P3, R_ON, R_SEL sind vorgesehen).
*   **Entfällt gegenüber Rev. 0:** Power-LED und WS2812 der SuperMini (R7), der Regler der SuperMini, `SJ_3V3`, J_ESP-Landemuster, Plan R, V12 „RST-2“, V13.

### 3.5 Block B5: Pad-10-Schalter (H-G7, M1, S21)

*   **Netze:** `BAT_F` → R_P1 → Kontakt von U5 → `PAD10` (PiSugar Pad 10). GPIO 18 → R_P2 → LED von U5. 100 kΩ von der LED-Seite nach Masse.
*   **Bauteile:**
    *   U5 PhotoMOS-Relais. **Gemessenes Teil:** Panasonic AQY212EH, DIP-4 (Bestellliste, Teil 2; Mouser 769-AQY212EH). Die Werte (60 V, 0,55 A, LED-Strom 5 bis 10 mA empfohlen, zum Schalten höchstens 3 mA, Sperrstrom höchstens 1 µA) stammen aus **Suchtreffern**, das Datenblatt war nicht lesbar (Bestellliste, Zeilen 67 bis 77).
        **SMD-Gegenstück:** AQY212EH in einer SMD-Gehäuseform oder TLP175A-Klasse (Ein/Aus 5.4). Genaue Bezeichnung **[LCSC suchen]**, Basic/Extended-Status `[zu prüfen]` (SOP-4-PhotoMOS sind nach meinem Wissen eher Extended oder knapp `[Vermutung]`). **Nicht das gemessene Teil.**
        **Footprints (S21):** Auf der Platine liegen **zwei** Footprints für U5: SOP-4 (SMD, bevorzugt) und DIP-4 (THT, von Hand, Rückfall). Je eine bestückt, die Pads der LED und des Kontakts sind parallel geführt.
    *   **R_P2: 330 Ω.** LED-Strom `[gerechnet]`: I = (V33W − Vf) / R_P2 mit Vf ≈ 1,2 V `[Annahme, Datenblatt nicht gelesen]`: bei 3,3 V **6,4 mA**, bei 3,0 V (LDO-Fall) **5,5 mA**. Beides liegt im Bereich „5 bis 10 mA“; der Schaltbedarf „höchstens 3 mA“ ist mit Reserve erfüllt. GPIO-Treiber liefert bis 40 mA (Datenblatt Tabelle 5-4) ✓.
    *   R_P1: 1 kΩ im Pfad BAT → Kontakt → Pad 10 (Review H1). Ob 1 kΩ gegen die Anti-Mistouch-Schaltung des PiSugar reicht, ist M1 (offen).
    *   R_P3: 100 kΩ nach Masse an der LED-Seite (Ein/Aus 5.4, `m1.md`).
*   **Pull-Pegel von Pad 10, Strom beim Drücken, Verhalten bei Anti-Mistouch ab Werk:** unbekannt, M1. R_P1 und die Impulsfolge folgen aus M1. `[zu prüfen]`
*   **Sperrstrom des Kontakts** (höchstens 1 µA `[Suchtreffer]`) fließt von `BAT_F` über 1 kΩ in Pad 10; in der Bilanz mit 1 µA max. (3.14).
*   **GPIO 18 im Tiefschlaf:** gehalten auf **Low** (Ein/Aus 4.4c). R_P3 sichert „aus“, wenn der ESP32 stromlos ist.

### 3.6 Block B6: Hauptknopf (HW5, Weg B vom 01.12., P7, S1)

*   **Netze:** `BAT_F` → K1 (Arcade-Taster, verdrahtet, nicht auf der Platine) → `BTN` (PiSugar-Pad). `BTN` → **Pegelwandler Q3** → `HAUPT_IN` → GPIO 16.
    Optional (DNP): `HAUPT_IN` → R_H3 → `HAUPT_PI` → Pi GPIO 25 (Rückfall `pin_haupt`, HW5).
*   **Warum BTN und nicht Pad 10:** Entscheidung 01.12. Weg B (`docs/betrieb/pisugar-wecker.md`, Zeilen 96 bis 111): BTN meldet `single`/`double`/`long` an jeden offenen TCP-Client des `pisugar-server`; die Power-Taste meldet nichts. BTN schaltet einen ausgeschalteten PiSugar **nicht** ein.
    Darum liest der ESP32 diese Leitung als Weckquelle und drückt über U5 den Power-Taster. Das widerspricht dem älteren Ein/Aus-Text (Zeilen 200 bis 202, 292: „Hauptknopf unabhängig“, „Teiler an Pad 10“). **Konflikt K3, Abschnitt 5.4.**
*   **Warum kein Teiler (S1, gerechnet):** Pegel am BTN-Pad bei gedrücktem Taster ist BAT (3,0 bis 4,2 V, Pad-Tabelle Ein/Aus research.md Abschnitt 4.2, `[Herstellerangabe]`). Der ESP32 verlangt VIH ≥ 0,75 × VDD = **2,475 V** bei 3,3 V (bis 2,70 V bei 3,6 V) `[DB]`. Ein Teiler, der bei 3,0 V Akku 2,70 V liefert (Verhältnis 0,90), liefert bei 4,2 V am Pin 3,78 V, also über VDD + 0,3 V (3,6 V). Ein Fenster gibt es nicht. Der alte Teiler 100 kΩ / 220 kΩ lieferte 2,06 V bei 3,0 V (kein gültiges High). Das Problem ist die Methode, nicht die Werte.
*   **Pegelwandler Q3 (neu):**
    *   **Q3:** N-FET, Logic-Level (Vgs(th) höchstens 1,5 V, BSS138-Klasse `[aus Kenntnis, zu prüfen]`; die 2N7002 hat laut Datenblatt Vgs(th) 1,0 bis **2,5 V** `[DB]` und wäre bei 3,0 V Akku noch nutzbar, aber knapp).
    *   **R_HG 22 kΩ** in Reihe zum Gate (ESD, Strombegrenzung), **R_HD 1 MΩ** Gate nach `GND_LOG`. Gate-Spannung = BTN × 1 MΩ / 1,022 MΩ = **0,978 × BTN**. Bei BTN = 3,0 V: **2,93 V**; Reserve zu 2,5 V (2N7002 max.) 0,43 V, zu 1,5 V (BSS138 max.) 1,43 V ✓. Bei 4,2 V: 4,1 V (Gate-Maximum ±20 V ✓).
    *   **R_HP 100 kΩ** von `V33W` zum Drain (`HAUPT_IN`), **C_H 10 nF** Drain nach `GND_LOG` (Entprellen, ESD; τ = 1 ms).
    *   **Pegel:** Ruhe: Q3 sperrt, `HAUPT_IN` = `V33W` (VIH ✓ 100 %). Gedrückt: Q3 leitet, `HAUPT_IN` = 33 µA × Rds(on) (≤ 7,5 Ω `[DB 2N7002]`) ≈ **0,25 mV**, weit unter VIL (0,825 V) ✓.
    *   **Signal ist invertiert: aktiv tief.** Die Wecklogik (EXT1) muss für GPIO 16 auf **Tief-Pegel** wecken (statt `ANY_HIGH`). Die anderen Weckquellen (14, 15, 17) bleiben `ANY_HIGH`. Ob eine Firmware-Version beide Pegel in einer EXT1-Maske mischen kann (Pegel je Pin), ist `[zu prüfen]` (ESP-IDF-Version). **Rückfall:** GPIO 16 als **EXT0** (ein Pin, Tief-Pegel) und 14/15/17 als EXT1 `ANY_HIGH`. Folge für den Hall-Schalter (V8, GPIO 6, ebenfalls tief aktiv): er bräuchte dann EXT1 mit Tief-Pegel je Pin; offen `[zu prüfen]` (Firmware-Frage, Konflikt K15).
    *   **Strom:** Beim Drücken fließen 33 µA (R_HP) aus `V33W` und 4,2 µA (BTN über R_HD) aus dem Taster; nur während des Drucks. Im Ruhezustand 0 µA.
    *   **Bei totem `V33W`** und gedrücktem K1 (Akku leer, Dauerdruck): Q3 zieht den Drain gegen die tote Schiene, es fließt nichts in `V33W` (Fall S3 ausgeschlossen).
    *   **BTN-Ruhepegel** (offen, nach unten gezogen oder nach oben gezogen) ist B-096. Die Schaltung nimmt „offen oder tief“ an; bei hohem Ruhepegel müsste Q3 umgedreht werden `[zu prüfen]`.
*   **ESD (S11):** TVS D_ESD_BTN (5 V, unidirektional, klein) von `BTN` nach `GND_LOG` am Stecker J_K1; Leckstrom bei 4,2 V fließt nur beim Druck. Typ `[zu prüfen]`. Die K1-Ader am `BAT_F` hängt am Akku und braucht keine eigene TVS.
*   **Rückfall Pi-GPIO (HW5):** R_H3 und der Pad zum Pi-GPIO sind unbestückt. **Rechnung:** Läge R_H3 (10 kΩ) von `HAUPT_IN` an Pi GPIO 25 und wäre der Pi aus (Box im Aus, `V33W` an), flösse über die Schutzdiode des Pi (0,6 V) und R_HP + R_H3 ein Strom von (3,3 − 0,6) / (100 kΩ + 10 kΩ) = **24 µA** dauernd. Das passt nicht ins Aus-Budget. Der Pfad ist darum DNP; ein Pi-Rückfall braucht einen eigenen FET (Gate an `BTN`-Teiler, Drain nur zum Pi). Entscheidung nach **M12** `[zu prüfen]`.
*   **Soft-Poweroff und Anti-Mistouch** gehören dem Dienst (HW5), nicht der Platine.

### 3.7 Block B7: Messleitungen `STROM_IN` und `VBUS_SENSE` (P-HW1, H-G2, H2, H20, S3, S18)

*   **Teiler (neu in Rev. 2):** **R_V1 220 kΩ** (oben) / **R_V2 390 kΩ** (nach `GND_LOG`), 1 %, **10 nF** vom Knoten nach `GND_LOG`, danach **R_SER 1 MΩ** zum ESP32-Pin. Verhältnis 390 / 610 = **0,639**; Quellwiderstand 141 kΩ; τ = 141 kΩ × 10 nF = 1,4 ms.
    Der Teilerstrom bei 5 V beträgt 5 V / 610 kΩ = **8,2 µA**; er fließt nur, wenn `VBUS_IN` (Ladegerät) bzw. `5V_STERN` (Pi an) anliegt, **nicht im Aus** ohne Ladegerät.
*   **Pegelrechnung (S18), `[DB]` VIH ≥ 0,75 × VDD:**

| Quelle | Eingang | Pin-Spannung | VIH nötig (V33W 3,3 V / 3,6 V) | Reserve |
|---|---|---|---|---|
| `STROM_IN`, schwaches Netzteil | 4,40 V | 2,81 V | 2,475 / 2,70 V | 0,33 / 0,11 V ✓ |
| `STROM_IN`, PiSugar-Minimum | 4,50 V | 2,88 V | 2,475 / 2,70 V | 0,40 / 0,18 V ✓ |
| `VBUS_SENSE`, 5 V −5 % | 4,75 V | 3,04 V | 2,475 / 2,70 V | 0,57 / 0,34 V ✓ |
| Maximum 5,25 V | 5,25 V | 3,36 V | Grenze VDD + 0,3 V = 3,60 / 3,90 V (bei V33W = 3,0 V: 3,30 V) | ✓ (bei 3,0 V um 0,06 V drüber, ohne Strom wegen R_SER) |

    Schwelle für „Strom am Eingang“: 2,475 V / 0,639 = **3,9 V** am `VBUS_IN`; ein Ladegerät mit 4,4 V wird sicher erkannt. Eingangsstrom des Pins 50 nA × 1 MΩ = 50 mV am Pin (entspricht 0,08 V an `VBUS_IN`) ✓.
*   **`VBUS_SENSE`:** Eingang `5V_STERN`, an GPIO 17 (Ein/Aus 5.2). Ob 5 V am Pi liegen, liest sich so am Stern ab (der Stern liegt an Pad 11; der Pi hängt am gleichen Ausgang).
*   **`STROM_IN`:** an GPIO 15, **Eingang `VBUS_IN` von der Buchse** (J_LADE, 2 Pins: VBUS_IN, GND). Der Ladestrom läuft nicht über die Träger-Platine; die Buchsen-Platine geht mit dicker Litze direkt an Pad 8 und Pad 1 (Ladestations-Entwurf Abschnitt 4.5 und 5).
*   **Rückspeisung bei ausgeschaltetem `V33W` (S3):** Rechnung und Abhilfe (R_SER 1 MΩ, Q_BL) in 3.2.
*   **Schutz am Ladeeingang (P-HW1, E6):** TVS (5 V) und 10 kΩ Entladewiderstand sitzen auf der **Buchsen-Platine** (E6, 14.12.), weil sie am Stecker sitzt, wo Hände und Ladegeräte dran kommen. Auf der Träger-Platine bleiben unbestückte Plätze (DNP) als Rückfall: D_TVS und R_DIS am Knoten `VBUS_IN`.
    TVS-Typ und Rückspeise-/Leckstrom bei 5,1 V `[zu prüfen]` (die PiSugar-Doku nennt 4,5 bis 5,2 V am Eingang, Review H20 `[Web]`; ein TVS mit 5,0 V Arbeitsspannung kann dort schon leiten).
*   **Offene Messung (Review „Messung 2“, T8, M13):** Spannung am Pad 8 im Akkubetrieb (Rückspeisung), Abklingzeit nach Abziehen, Leerlaufspannung, schwache Quellen. Sie entscheidet, ob `STROM_IN` an Pad 8 oder an der Buchse abgegriffen wird, und ob R_DIS 10 kΩ genügt.
    Das Abklingen mit nur 250 kΩ kann Sekunden dauern `[Vermutung]` (Review H2). 10 kΩ an der Buchse verkürzt es auf unter eine Sekunde `[gerechnet, zu prüfen]`.

### 3.8 Block B8: 5-V-Stern, PTC, Ring-Lastschalter, Weiche (P-HW2, P-HW4, H7, H11, M8, S10, S19, S20)

*   **Netze:** `5V_STERN` (PiSugar Pad 11), `GND_PWR` (3.12), `5V_RING_RAW` (hinter dem PTC), `5V_RING` (hinter dem Lastschalter), `RING_DI`, `RING_CI`, `RING_SEL`, `OE_ESP_N`, `OE_PI_N`.
*   **Verteilung (P-HW4):** Verstärker, PCM5102A und Ring hängen sternförmig an `5V_STERN`, **nicht** am Pi-Header (Review H11, Zeilen 140 bis 145). Der Pi bekommt seine 5 V über die Federstifte des PiSugar.
    Strom auf der Platine: Verstärker bis etwa 0,7 A mit Spitzen über 1 A, Ring bis 1,1 A (PTC) `[gerechnet, Review H11]`. Leiterbahnbreite und Kupfer: 3.13. Der 1000-µF-Elko sitzt am Verstärker (Stückliste Zeile 309).
*   **Bauteile:**
    *   F2: PTC 1,1 A Haltestrom (Stückliste, Punkt 8 und Zeile 75 f.), SMD `[LCSC suchen]`. Die Box hat dafür schon einen bedrahteten PTC (Charge 1).
    *   U6 Lastschalter, **TPS22918-Klasse** (Ein/Aus 5.5; Bestellliste Teil 6: TPS22918DBVR, SOT-23-6). `[DB]` ON-Pin: **VIH mindestens 1,0 V, VIL höchstens 0,5 V**, Eingang bis 5,5 V; Abschaltstrom 0,5 µA typ., 4,5 µA max. bei 5 V; Ruhestrom im Betrieb 8,7 µA typ. (16 µA max.). Maximaler Dauerstrom 2 A. Das Teil der Messung ist das gleiche SMD-Teil auf einem Adapter. **Bestätigung in M8.**
        **CT-Wert (Anstiegszeit)** so wählen, dass der Einschaltstrom in den Elko am Ring begrenzt bleibt: I = C × V / t_r = 220 µF × 5 V / t_r ≤ 0,3 A → **t_r ≥ 3,7 ms**; CT-Wert und Anstiegszeit aus der Datenblatt-Tabelle `[zu prüfen]`. QOD (Ausgangsentladung) mit 1 kΩ `[zu prüfen]`.
        Strom: der Ring ist per Software auf 25 % gedeckelt (etwa 0,6 A, Ring-und-Hauptknopf); Vollweiß wäre 2,4 A (Ein/Aus 5.5). Dauerstrom von U6 (2 A) gegen den PTC (1,1 A): PTC bleibt die Grenze ✓.
    *   **C_RING (neu, S10): 220 µF** Polymer oder Elko (100 bis 470 µF laut Review) am Stecker J_RING, `5V_RING` nach `GND_PWR`; fängt den Einschaltstoß des Rings (bis 0,6 A) ab. Leckstrom unkritisch, da hinter U6 (im Aus ohne 5 V).
    *   **D1, D2 (S19): Silizium-Dioden (BAS16/1N4148-Klasse, SOD-323)** als ODER an `ON` von U6: D1 von GPIO 21 (ESP32), D2 von Pi GPIO 23 über **R_ENPI 1 kΩ** (Pi-Pin, Rückspeise-Begrenzung). **Pull-down R_ON 47 kΩ** an `ON` (Standard „aus“; Änderung gegen Rev. 1: 100 kΩ → 47 kΩ, wegen Diodenleck bei 60 °C).
        **Rechnung:** ON = V33W − 0,6 V (Si-Diode) = 2,7 V bei 3,3 V, 2,4 V bei 3,0 V; gefordert VIH ≥ **1,0 V** `[DB]` ✓ (Reserve 1,4 V). Leck der Si-Diode bei 3,3 V: höchstens nA-Bereich `[aus Kenntnis]` × 47 kΩ = < 1 mV ✓. Strom beim Treiben: 2,7 V / 47 kΩ = 57 µA, nur wenn der Ring an ist.
        **Begründung:** Freigabe „ESP32 oder Pi-GPIO“ (P-HW2), damit der Pi den Leser-Fehler (rot, langsam blinkend) auch zeigt, wenn der ESP32 hängt (Review H7 Punkt 2). Ein Pi-Boot-Glitch an GPIO 23 (nach dem Start Eingang mit Pull-down) hält ON tief.
    *   U7 **74AHCT125**: ein Chip mit vier Gattern, je Gatter ein /OE (aktiv low). Gatter 1 und 2: Eingang vom ESP32 (GPIO 1 = Daten, GPIO 2 = Takt) über je 330 Ω (Ein/Aus 3.4, Zeile 164). Gatter 3 und 4: Eingang vom Pi (GPIO 10 und 11) über je **1 kΩ** (R_PI_S, S11: begrenzt den Strom, falls der Pi hoch treibt, solange `5V_RING` aus ist). Ausgänge 1Y und 3Y zusammen, 2Y und 4Y zusammen; dahinter **R_DI, R_CI 47 Ω** in Reihe zu `RING_DI` und `RING_CI` (S10: dämpfen die Flanken, begrenzen Ströme bei einem Konflikt).
        Eingänge der Pi-Gatter 10 kΩ nach Masse (ein offener Eingang schwingt). Versorgung: **aus `5V_RING`** (hinter U6), 100 nF am VCC (Bestellliste: 100 nF). Masse von U7 an `GND_PWR` (3.12).
    *   **Q1 Inverter (S20):** N-FET **Logic-Level, Vgs(th) höchstens 1,5 V** (BSS138-Klasse `[aus Kenntnis, zu prüfen]`). Die **2N7002 reicht nicht als Standardwahl**: Vgs(th) 1,0 bis 2,5 V `[DB, Diodes DS11303]`; bei Gate 2,9 bis 3,3 V bleibt bei 2,5 V kaum Überschuss. Der Entwurf von Rev. 1 hatte das bei der „2N7000“ unscharf beschrieben. Gate = `RING_SEL` (GPIO 4) über R_QG 10 kΩ (nächster Absatz); Drain = `OE_ESP_N` mit R_Q1 10 kΩ nach `5V_RING`; Source an `GND_PWR`. 100 kΩ Pull-down R_SEL an `RING_SEL` (Standard: Pi treibt).
        Das ist die Schaltung der Bestellliste (Zeilen 316 bis 319: „Gatter 1 und 2 am invertierten GPIO 4, Gatter 3 und 4 direkt am GPIO 4“) **mit Totzeit** (nächster Absatz). 2N7000 mit 10 kΩ liegt im Korb; die Gatterfunktion ist **zu prüfen** (M8).
    *   **Totzeit beim Umschalten (S10, gerechnet):** Ohne Maßnahme überlappen beim Umschalten beide Treiber (Pi-Gatter schaltet sofort, ESP-Gatter nur über 10 kΩ Pull-up und die Eingangskapazität). Das kann einen Glitch an DI/CI und eine Fehlmusterung im Ring erzeugen. Lösung: **break-before-make mit RC-Gliedern**:
        *   `OE_PI_N` = `RING_SEL` über **R_OE 10 kΩ** mit **C_OE 3,3 nF** nach `GND_PWR`; parallel zu R_OE eine Si-Diode **D3** (Anode an `RING_SEL`, Kathode an `OE_PI_N`). Steigt `RING_SEL` (Pi sperren), geht `OE_PI_N` über D3 in etwa 1 µs hoch. Fällt `RING_SEL` (Pi freigeben), fällt `OE_PI_N` nur über R_OE: τ = 10 kΩ × 3,3 nF = 33 µs; Freigabe unter VIL (0,8 V) nach 33 µs × ln(3,3 / 0,8) = **47 µs**.
        *   Q1-Gate über **R_QG 10 kΩ** mit **C_QG 1 nF** nach `GND_PWR`: τ = 10 µs. Q1 leitet bei 1,5 V nach 10 µs × ln(3,3 / (3,3 − 1,5)) = **6 µs**; sperrt bei fallendem Pegel nach 10 µs × ln(3,3 / 1,5) = **8 µs**, danach steigt `OE_ESP_N` mit 10 kΩ × etwa 20 pF = 0,2 µs.
        *   **Totzeit:** Pi → ESP32: Pi gesperrt nach etwa 1 µs, ESP32 frei nach 6 µs: **5 µs**. ESP32 → Pi: ESP32 gesperrt nach etwa 9 µs, Pi frei nach 47 µs: **38 µs**. Beide mehr als die Schaltzeit des 74AHCT125 (etwa 10 ns `[aus Kenntnis]`). In der Totzeit sind beide Ausgänge hochohmig; die 10 kΩ ziehen DI/CI nach Masse. Ein APA102-Ring ignoriert 5 bis 40 µs ohne Takt `[aus Kenntnis, zu prüfen in M8]`.
        *   **Firmware (zusätzlich, verbindlich):** Ring erst auf dunkel (Ende des Bildes), dann `RING_SEL` umschalten.
    *   R_RDI, R_RCI: 10 kΩ nach `GND_PWR` an den Ring-Anschlüssen DI und CI (Ein/Aus 3.4).
*   **Verhalten (Entwurf nach P-HW2):**
    *   Ring aus (U6 offen): U7 ist unbestromt. Seine Ausgänge sind dann hochohmig, die 10 kΩ ziehen DI und CI nach Masse. Das ist „neutral“, ohne dritten Zustand.
        **Ob die AHCT125-Ausgänge unbestromt wirklich hochohmig sind und ob die Eingänge 3,3 V ohne VCC aushalten, ist `[zu prüfen]`** (Datenblatt; Rückspeisung über die Eingangsdioden, Review H7 Punkt 3). Die 1 kΩ in den Pi-Eingängen begrenzen den Strom auf höchstens (3,3 − 0,6) / 1 kΩ = 2,7 mA. Firmware-Anforderung: Der Pi sendet auf SPI0 nur, wenn der Ring an ist (Leerlauf-Pegel tief). M8 prüft Ringstrom und Flackern.
    *   Standard „Pi“: `RING_SEL` low. Der ESP32 setzt `RING_SEL` nur für das Lauflicht (GPIO 4 hoch = ESP32).
    *   Im Tiefschlaf: GPIO 4 und GPIO 21 gehalten auf low (Ein/Aus 4.4c). Ohne Strom am ESP32 ziehen die Pull-downs nach Masse.
    *   Kein Zustand lässt beide Quellen zugleich treiben (nie zwei Quellen, Ein/Aus 3.4); Totzeit beim Umschalten oben.
*   **Ersetzt den Pegelwandler vom Breadboard:** Der SN74AHCT125N auf Box 1 (Ring-und-Hauptknopf, Verdrahtung) wird durch U7 ersetzt. Die Pi-Gatter laufen dann hinter derselben Weiche.
*   **Zum Datenblatt:** Beim SN74AHCT157 sind gesperrte Ausgänge tief, nicht hochohmig (Bestellliste Zeile 126). Darum wurde der 157 aus dem Korb genommen (14.12.).
*   **Stern-Elko / Anlaufstoß:** Der Einschaltstoß mit 1000 µF am Verstärker und der Einbruch bei Pi-Start plus Ring plus Bass ist **M11** (Ein/Aus 10.3, Review Messung 7). Ob am Stern ein zusätzlicher Elko hilft, folgt daraus `[zu prüfen]`.

### 3.9 Block B9: Buchsen-Platine (eigene kleine Platine, P-HW6, HW2)

*   Gleiche Bestellung wie die Träger-Platine (Ladestations-Entwurf 4.5, Zeilen 168 bis 181).
*   **Inhalt:** USB-C-Buchse (Typ offen, B-028: Kandidaten Electrokit 41036209, SCCC 6-Pin SMD; **nur Strom, keine Datenleitungen nötig**, das ist die Ladebuchse, nicht J_USB), zwei Widerstände 5,1 kΩ an CC1 und CC2, Lötflächen für VBUS und GND (dicke Litze zum PiSugar), Abgriff `VBUS_IN` für J_LADE.
    **TVS 5 V und 10 kΩ Entladewiderstand sitzen hier (E6).** Auf der Träger-Platine bleiben DNP-Plätze (Abschnitt 3.7).
*   **Form:** breiter als der Buchsenraum, von innen eingesetzt, Schulter hält 8 bis 20 N (P-HW6). **Maße, Buchsentyp, Schulter offen** (T0, nach Messung der gekauften Buchse). Keine Layoutfreigabe vor T0.
*   Anschluss am PiSugar (Lötpads oder USB-C-Eingang) ist am Muster festzulegen (Ladestations-Entwurf Abschnitt 9, Punkt 3).

### 3.10 Block B10: Hall-Schalter (nur Platz, HW3)

*   Der Hall-Schalter **entfällt** (HW3). Als Absicherung bleibt ein **unbestückter** Anschluss J_HALL (3,3 V, GND, OUT) und ein Platz für einen Pull-up 10 kΩ (DNP), falls LPCD durch den Deckel nicht reicht (M4).
*   **Pin:** GPIO 6. Wecken mit Tief-Pegel (der Ausgang zieht bei Magnet nach **low**, Review H8). Äußerer Pull-up, nicht der interne. Seit Rev. 2 ist der Hauptknopf ebenfalls tief aktiv; zwei tief aktive Quellen brauchen entweder EXT1 mit Tief-Pegel je Pin oder EXT0 (nur ein Pin) `[zu prüfen]`, Konflikt K15. Der Hall-Schalter säße im Deckel, Leitungen radial von der Antenne weg (M6).
*   **Bestückt wenn:** M4 zeigt, dass LPCD den Tonie durch den Deckel nicht sicher erkennt, **und** M6 zeigt, dass der Hall-Schalter neben dem Magneten im Deckel nicht dauernd ausgelöst ist.
    Der Magnet im Deckel (HW3) hielte den Schalter dauernd ausgelöst; Reihenfolge laut H16 (erst Test 5b, dann M6).

### 3.11 Block B11: Schutz an den Leitungen nach außen (S11, neu in Rev. 2)

| Leitung | Schutz | Wo |
|---|---|---|
| BAT (Pad 2) | **Verpolschutz Q_RP** (P-FET), kodierter Stecker | 3.1 |
| K1 / `BTN` (Hand am Taster) | TVS D_ESD_BTN 5 V, R_HG 22 kΩ vor dem Gate | 3.6 |
| USB D+/D− | ESD-Array U9, 22 Ω in Reihe | 3.4 |
| `VBUS_IN`, `5V_STERN` Teiler | 1 MΩ R_SER, 220 kΩ im Teiler | 3.7 |
| Pi-Litzen (J_PI) | 1 kΩ in Reihe: `RING_DI_PI`, `RING_CI_PI`, `RING_EN_PI` (in 3.8); `ESP_RESET` 1 kΩ (R_G1); `HAUPT_PI` DNP | 3.4, 3.8 |
| PN5180-Kabel, Ring-Kabel | Kabel liegen **im Gehäuse, kurz (≤ 15 cm)**; 33 Ω in SPI-Leitungen, 47 Ω an DI/CI; **keine TVS** (kein Zugriff von außen) | 3.3, 3.8 |

*   **Stecker kodiert (Pflicht):** Alle Stecker J_PS_PWR, J_PS_SIG, J_PI, J_PN, J_RING, J_K1, J_LADE, J_AMP, J_DAC müssen **verpolsicher** sein (Kodierung oder Verriegelung) und sich **nicht untereinander vertauschen lassen** (verschiedene Pinzahl, Gehäuse oder Kodierung). Typ nach CAD (B-113). Ein verdrehter J_PS_SIG (BAT gegen GND) wäre sonst ein Totalausfall.
*   Strombelastbarkeit: J_PS_PWR und J_AMP/J_DAC mit ≥ 3 A je Pol-Paar.

### 3.12 Masse-Konzept (S13, neu in Rev. 2)

*   **Zwei Zonen auf der Platine:**
    *   **`GND_LOG`** (Logik und Messen): ESP32-Modul, PN5180 (Stecker J_PN), U2 und seine Teiler, U3 mit Kondensatoren, Teiler `STROM_IN`/`VBUS_SENSE`, Q3, Q_BL, Q2, U5, USB-Buchse (Schirm über 1 MΩ ∥ 4,7 nF), J_PI-Masse, Taster.
    *   **`GND_PWR`** (Last): Rücklauf von `5V_STERN`: J_AMP, J_DAC, J_RING mit C_RING, U6, F2, U7, Q1 und die 10-kΩ-Pull-downs am Ring.
*   **Sternpunkt SP1:** am Anschluss von **Pad 1** (J_PS_PWR-Masse-Pins). `GND_PWR` und `GND_LOG` laufen **nur dort** zusammen. Der Rückleiter der Last (bis 2 bis 3 A) geht direkt von J_AMP/J_RING zu SP1, ohne durch die Logik-Zone zu laufen. Der Akku-Rückleiter (Wächter, bis 0,5 A, Spitzen 2,6 A für 0,25 ms) läuft aus `GND_LOG` nach SP1.
*   **Teiler und Messungen** beziehen sich auf `GND_LOG`. Fehler durch die Zone-Verschiebung: 3 A × 5 mΩ = 15 mV `[gerechnet]` zwischen den Zonen; am Teiler 10 mV, gegen eine Reserve von 0,11 V (3.7) ✓.
*   **Signale zwischen den Zonen:** `RING_SEL`/GPIO 1/2/21 laufen von `GND_LOG` nach `GND_PWR`-Bauteilen (U7, Q1, D1). Der Bezugsunterschied ist mV; die Pegel liegen weit über den Schwellen ✓.
*   **Lochpads (3.13):** Masse-Pad an `GND_LOG`.

### 3.13 Mechanik (S27, neu in Rev. 2)

Anforderungen **vor Tor T1** (Maße nach CAD B-113):
*   **4 Befestigungslöcher M2,5** mit rundem Masse-Pad (Kupferring, an `GND_LOG`), Lage an den Ecken, Raster nach CAD. Schrauben-Material und Isolation `[zu prüfen]`.
*   **Platinenmaß:** Obergrenze **55 × 40 mm** als Arbeitsannahme (Modul 18 × 25,5 mm plus Stecker). Der endgültige Wert folgt aus der CAD-Zeichnung des Gehäuses (B-113) `[zu prüfen]`.
*   **Stecker an der Kante:** J_PS_PWR, J_PS_SIG, J_K1, J_USB (zugänglich von außen oder nach dem Öffnen), J_PI, J_PN, J_RING an Plattenkanten, Kabelabgang zur Seite, Kabel nicht über das Modul oder die Antenne.
*   **Zugentlastung** für Litzen (BAT, 5 V mit bis 3 A, K1, Pi): je Steckergruppe zwei Löcher für Kabelbinder oder ein Schlitz neben dem Stecker; Litzen nicht nur durch den Stecker gehalten. Die Litze zu Pad 2 ist, wenn F1 auf der Platine sitzt, **höchstens 5 cm** lang und zugentlastet.
*   **Kupfer:** 5-V-Bahn mit ≥ 3 A: bei 1 oz Außenlage und 10 K Erwärmung etwa 1,2 mm Breite oder Fläche `[gerechnet nach IPC-2221, zu prüfen]`; Entwurf: Fläche ≥ 2 mm. 3,3-V-Bahn ≥ 0,64 mm (HDG, 25 mil).
*   EN- und Boot-Taster und die USB-Buchse nach dem Einbau erreichbar (Antennenzone beachten, 3.4).

### 3.14 Ruhestrom-Bilanz „Aus“ (S6, neu in Rev. 2)

Zustand: Box aus, `V33W` an, ESP32 im Tiefschlaf mit RTC-Peripherie, `5V_STERN` stromlos (Pi aus), kein Ladegerät, K1 nicht gedrückt, kein USB-Kabel. Werte bei 25 °C, Akku 4,2 V (Pull-ups), `V33W` 3,3 V. Das **Ziel „wenige 10 µA“** gilt für die **Platine ohne PN5180**.

| # | Posten | typ. µA | max. µA | Quelle und Bemerkung |
|---|---|---|---|---|
| 1 | ESP32-Modul, Deep-sleep (RTC-Peripherie an) | 8 | 12 | Typ: Datenblatt WROOM Tabelle 6-7 `[Datenblatt]`; Maximum bei 40 °C: Annahme `[zu prüfen]` |
| 2 | U3 **TPS63802**, Ruhestrom (EN an, kein Schalten) | 11 | 15 | Typ `[DB]`; Maximum: Annahme, Datenblatt nennt nur typ. |
| 3 | Rückkopplungsteiler U3 (560 kΩ + 100 kΩ, 3,3 V) | 5,0 | 5,1 | gerechnet (3.2); 1-%-Widerstände |
| 4 | U2 Komparator + Referenz | 0,5 | 1,0 | Ziel an den Typ, **Typ offen** `[zu prüfen]` |
| 5 | U2-Teiler (≥ 10 MΩ gesamt) | 0,42 | 0,5 | 4,2 V / 10 MΩ gerechnet |
| 6 | Q_INV Pull-up 10 MΩ (nur wenn `SUP_OK` hoch) | 0,42 | 0,5 | gerechnet (3.2) |
| 7 | Sperrströme FETs (Q_RP, Q3, Q_BL, Q_INV, Q1, Q2) | 0,1 | 1,0 | nA-Bereich je FET `[aus Kenntnis]`; 2N7002: IDSS ≤ 1 µA bei 60 V `[DB]`, bei 3 V viel weniger |
| 8 | U5 PhotoMOS, Kontakt gesperrt | 0,01 | 1,0 | höchstens 1 µA `[Suchtreffer]` |
| 9 | ESD-Array U9 | 0 | 0,15 | ohne Kabel 0; mit Kabel ≤ 150 nA je Pin bei 5,25 V `[DB]`, bei 3,3 V weniger |
| 10 | D1, D2, R_ON (47 kΩ), Q2/R_GD | 0,02 | 0,1 | Si-Dioden, GPIO tief; `[gerechnet]` |
| 11 | Keramik-Kondensatoren (C_OUT, C_IN, C_M1, C_TVDD, C_OUT Ring ohne Spannung) | 0,5 | 2,0 | MLCC nA-Bereich; **Polymer/Elko hätten µA** `[aus Kenntnis]` |
| 12 | U6, U7, Ring, Verstärker | 0 | 0 | hinter `5V_STERN` (im Aus stromlos) |
| 13 | R_EN, R_B0, R_HP, R_SEL, R_GD usw. | 0 | 0 | Pull-ups an Pins mit Hoch-Pegel, Pull-downs an Pins mit Tief-Pegel: kein Strom |
| 14 | TVS auf der Buchsen-Platine (E6) | 0 | 0,5 | **nicht auf dieser Platine**; Leckstrom bei 4,5 bis 5,2 V am Ladeeingang `[zu prüfen]` |
| | **Summe Platine, Variante TPS63802** | **≈ 26** | **≈ 38** | Zeilen 1 bis 11 |

Weitere Zeilen je Variante und Zustand:

| Fall | typ. µA | max. µA | Änderung gegenüber der Summe |
|---|---|---|---|
| Regler **TLV757P** statt TPS63802 | 35 | 51 | Zeilen 2 und 3 ersetzt durch 25 µA typ. / 33 µA max. (85 °C) `[DB]`; kein Teiler |
| Regler **TPS63900** (0,4 A, ausgeschieden) | 10 | 19 | Zeilen 2 und 3 ersetzt durch 0,075 µA typ. / 1 µA max. `[DB]`, CFG-Widerstände `[zu prüfen]` |
| Variante TVDD A: **U4 Boost** | +1 | +1 | Abschaltstrom Typ `[zu prüfen]` |
| **PN5180 Power-down** (RST tief) | +10 | – | `[Herstellerangabe, research.md P10]` |
| **PN5180 Standby** | +15 | – | dort |
| **PN5180 im LPCD-Betrieb** | ≈ +300 | – | ESPuino-Entwicklerangabe, Messbedingung unbekannt `[research.md P12]` |
| Ladegerät steckt (nicht „Aus“) | +8 | – | Teiler `STROM_IN` 8,2 µA (3.7) |

*   **Ergebnis:** Die Platine ohne PN5180 braucht etwa **26 µA typisch (38 µA max.)** mit TPS63802, **35 µA typisch (51 µA max.)** mit TLV757P. Das erfüllt „wenige 10 µA“. Mit PN5180 im Power-down sind es etwa 36 µA typisch; **im LPCD-Betrieb dominiert der PN5180** (etwa 330 µA typisch insgesamt). Das Gesamtziel aus M3 („PiSugar + Wächter ≤ 3 mA“) ist in allen Fällen mit großer Reserve eingehalten `[gerechnet]`.
*   **Nicht enthalten:** der Ruhestrom des PiSugar (M3 misst ihn mit), Leckströme der Leiterplatte (Flussmittel, Feuchte: bei 3,3 V und 100 kΩ-Pfaden bis 1 µA denkbar `[Annahme]`).
*   **Messung:** M3 am **fertigen Muster** mit µA-Messgerät, über 1 h Mittel, auch kalt, mit und ohne PN5180 am Kabel. Der Messwert ersetzt diese Tabelle (9.4).

### 3.15 Testpunkte (S28, neu in Rev. 2)

Je Testpunkt ein Pad 1 mm; ein GND-Pad (`GND_LOG`) in der Nähe. Mess-Brücken (0-Ω-Platz) in den Stromwegen für Shunt-Messungen.

| Testpunkt | Netz | Messung |
|---|---|---|
| TP_BATPAD, TP_BATRAW, TP_BATF | `BAT_PAD`, `BAT_RAW`, `BAT_F` | M2 (Akku unter Last), M3 |
| TP_V33W | `V33W` | M2, M3, M3b, Einschaltstoß |
| TP_SUPOK | `SUP_OK` | Wächter, M2 (Hysterese, Filter) |
| TP_SUPBAD | `SUP_BAD` | M3b (Q_BL) |
| TP_EN | `EN` des ESP32 | Reset, M7, Einschaltverhalten |
| TP_PN5V | `PN_5V` (TVDD) | M0, Variante A/B |
| TP_5VSTERN, TP_5VRING | `5V_STERN`, `5V_RING` | M8, M11 |
| TP_PAD10 | `PAD10` | M1 |
| TP_BTN, TP_HAUPT | `BTN`, `HAUPT_IN` | B-096, M12 |
| TP_STROMIN, TP_VBUSS | Teilerknoten `STROM_IN`, `VBUS_SENSE` (vor R_SER) | M13, T8, M9 |
| TP_RINGSEL | `RING_SEL` | M8 |
| TP_VBUSUSB | `VBUS_USB` | M7 |
| TP_GND × 4 | zwei an `GND_LOG`, einer an `GND_PWR`, einer am Sternpunkt SP1 | alle |
| TP_G6, TP_G7, TP_G47, TP_G48 | Reserve-GPIO | – |
| SJ_M1, SJ_M2 | Brücken in `BAT_F` → U3 und U3 → `V33W` (Shunt-Platz) | M3 |
| SJ_M3 | Brücke in `BAT_RAW` → F1 (Shunt-Platz für Akku-Gesamtstrom) | M2 |

---

## 4. Variantentabelle (Bestückungsoptionen)

„Messung X = Ja/Nein“ nach dem Wortlaut in `docs/betrieb/messungen/`.

| # | Stelle | Option und Mechanismus | Bestückt wenn … |
|---|---|---|---|
| V1 | Regler U3 | **R-BB (Empfehlung): TPS63802** (2 A, Iq 11 µA + 5 µA Teiler, echte Lasttrennung). **R-LDO: TLV757P** (1 A, Iq 25 µA, Dropout ≤ 425 mV bei 1 A, aktive Entladung). **Gestrichen:** TPS7A02 (200 mA), TPS63900 (0,4 A), beide unter der Grenze 0,5 A (S2, `[DB]`). Beide Footprints (DFN und SOT-23-5) liegen auf der Platine, einer wird bestückt `[zu prüfen]`, ob sie sich teilen lassen | **M3 = Ja** (Summe PiSugar + Wächter ≤ 3 mA) **und** M2 zeigt Spannung über 3,0 V an `V33W` und M0 gilt bei 3,0 V: R-LDO (35 µA gegen 26 µA, einfacher, 2 Bauteile weniger). Sonst R-BB (volle 3,3 V bis zur Abschaltung). M2/M3 entscheiden (E12) |
| V2 | Wächter U2 | **S1** Supervisor-IC fest, **S2** Komparator mit Widerständen (Aus 3,20 V, Ein 3,50 V, Messpunkt `BAT_RAW`, Filter 45 ms). Schwellen durch Widerstandswerte (S2) oder Typ (S1) | **M2** (Verhalten von Pad 2 bei leerem Akku, Strom bei 3,0 V, Einbruch beim Zuschalten). Hysterese 0,30 V gilt, wenn der gemessene Einbruch am `BAT_RAW` unter 0,15 V bleibt; sonst Hysterese vergrößern. Ergibt M2, dass der PiSugar Pad 2 bei leerem Akku selbst abschaltet, bleibt der Wächter trotzdem (Review H1 Punkt 3) |
| V3 | TVDD | **B:** SJ_TVDD auf `V33W`, **U4 nicht bestückt, C_TVDD 100 µF bestückt**. **A:** SJ_TVDD auf `TVDD_5V`, U4 (mit Lasttrennung) + Spule/Kondensatoren + C_TVDD bestückt | **B**, wenn M0 Ja: 3,3 V reicht mit Reserve (mind. 5 mm) über Deckel + Chiphöhe für Tonie **und** NTAG. **A**, wenn M0 Nein. Dann F1 auf 1,5 A, M2 mit der Last von A (≥ 0,6 A in 10-ms-Pulsen) und M3 mit dem Wandler. Bei R-LDO gilt M0 bei 3,0 V |
| V4 | PhotoMOS U5 | **SMD-Gegenstück** (SOP-4) oder DIP-4 (THT) von Hand; beide Footprints auf der Platine. R_P1, R_P2, R_P3 nach M1 | **M1 = Ja** (ein Puls ≤ 500 ms oder „kurz, Pause, lang“ weckt 20 von 20). Werte von R_P2 aus dem gemessenen LED-Strom. M1 = Nein: U5, R_P1, R_P2, R_P3 unbestückt (ESP32 kann nicht wecken, Konzept ohne E2-3) |
| V5 | USB | **U0:** Kabel direkt an J_USB, Schalter U8 unbestückt. **U1:** USB-Schalter U8 + Freigabe-Leitung (+ SJ_USBF) bestückt, alles auf der Platine (Typ mit Ioff/Fail-safe am Freigabe-Pin) | **U0**, wenn M7 Ja (Pi sieht den ESP32, in den Pi fließen < 10 µA, Pi-3,3-V-Schiene < 0,3 V, **auch bei schlafendem ESP32 und bei totem `V33W`**). **U1**, wenn M7 Nein in dieser Richtung |
| V6 | Weiche | U7 74AHCT125 + Q1 + D1/D2 + RC-Totzeit (R_OE, C_OE, D3, R_QG, C_QG) bestückt. **Alternative** bei M8 Nein: anderer Baustein mit hochohmigem Ausgang oder Umbau | **M8 = Ja** (60 min ohne Flackern oder Lesefehler; Umschalten ohne sichtbares Flackern über ein Bild; neutral = Ring dunkel; Ringstrom < 10 µA). Sonst Weiche umbauen |
| V7 | Ring-Schalter U6 | TPS22918-Klasse bestätigen. Kappenwerte CT/QOD nach M8 (t_r ≥ 3,7 ms). **Alternative** bei M8 Nein: P-MOSFET mit NPN (Bestellliste, Variante C) mit eigenem Footprint nicht eingeplant | **M8 = Ja** für den Ringstrom bei offenem Schalter < 10 µA |
| V8 | Hall J_HALL | J_HALL, Pull-up bestückt oder nicht | **M4 = Nein** (weniger als 10 von 10 Auflegen erkannt oder mehr als 3 Fehlweckungen je Tag) **und** M6 = Ja. Sonst unbestückt (HW3) |
| V9 | Sicherung F1 | **1,0 A Halt bei B, 1,5 A bei A** (3.1, S16) | **M2** (Spannungsabfall am PTC, Spitzenstrom) und V3. Wert nach der Last, mit Abschlag 30 % bei 60 °C |
| V10 | Abgriff `STROM_IN`, TVS, R_DIS | Abgriff an der Buchse oder am Pad 8. TVS und 10 kΩ auf Buchsen-Platine (Vorschlag) oder auf der Träger-Platine (DNP-Plätze) | Review **„Messung 2“**, T8, M13: Rückspeisung an Pad 8 im Akkubetrieb, Abklingzeit, Leerlaufspannung. Sitz entscheidet Tobias (Ladestations-Entwurf Zeilen 179 bis 181) |
| V11 | Hauptknopf Q3 (fest), R_H3 | Q3-Pegelwandler fest bestückt (S1). Werte nur noch R_HG/R_HD/R_HP prüfen. **R_H3 + Pad zum Pi nur für den Rückfall, DNP** (24 µA Rückspeisung, 3.6) | **B-096** (BTN-Ruhepegel und Pull). R_H3 mit eigenem FET nur, wenn **M12** zeigt, dass `Hauptknopf(lang)` über `pisugar-server` nicht ankommt |
| V12 | Reset Q2 | **RST-1** (entschieden durch E1): Q2 zieht EN des Moduls nach GND. RST-2 entfällt | – |
| V13 | Modul-Variante | WROOM-1-N8 (Vorschlag), -N4 oder MINI-1-N8; gleiche GPIO-Nummern | Firmware-Image und Preis (9.2, Nr. 1 und 2). Footprint wird vor dem Layout gewählt |
| V14 | TVDD_EN, GPIO 5 | Nur bei A genutzt | wie V3 |
| V15 | USB-Schalter-Freigabe | Hardware (`VBUS_SENSE` über 1 MΩ) oder GPIO 7; SJ_USBF zum Flashen am Mac | nur bei U1 |
| V16 | Maße, Lochbild, Stecker-Lage | Platinengröße (Arbeitsannahme ≤ 55 × 40 mm), 4 × M2,5, Lage der Stecker an der Kante, Zugentlastung (3.13) | **CAD B-113**, T0 der Buchsen-Platine. Keine Layoutfreigabe vorher |
| V17 | Einschaltstoß-Begrenzer SJ_M1 | 0 Ω (Normalfall) oder 0,47 bis 1 Ω | **M2** zeigt, dass der Einschaltstoß (bis 2,6 A, 0,25 ms) den Akku oder den Pi stört (3.2) |
| V18 | Schirm der USB-Buchse | 1 MΩ ∥ 4,7 nF (Vorschlag) oder SJ_SH (0 Ω, direkt an GND) | M7 (Störungen, Masseschleife) |

**Variantenkombinationen:** V3 (TVDD) hat die größte Wirkung auf die Teile (U4, F1, M2-Last). Eine Platine mit beiden Footprints (B und A) deckt beide Messausgänge ab; im Fall B bleibt U4 mit seinen Passiven unbestückt, der Platz ist verloren. V1 (zwei Regler-Footprints) verdoppelt Platz und Fehlerquellen; Alternative: nur R-BB zeichnen, wenn M2/M3 vor dem Layout entschieden sind.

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
| 3 | 15 | offen (Strapping, JTAG-Quelle; Platz R_J3 DNP) | – | – | Datenblatt Tab. 3-5 `[DB]` |
| 4 | 4 | `RING_SEL` (hoch = ESP32 treibt den Ring), 100 kΩ nach GND | Ausgang | gehalten low | Ein/Aus 5.6 |
| 5 | 5 | `TVDD_EN` (nur Variante A); sonst frei (ADC Akku, optional H8) | Ausgang | gehalten low | Ein/Aus 5.3, 5.6 |
| 6 | 6 | Hall (nur Option V8, EXT0); sonst Testpad TP_G6 | Eingang | – | neu, HW3 |
| 7 | 7 | USB-Schalter-Freigabe (nur Option V15); sonst Testpad TP_G7 | Ausgang | – | neu |
| 8 | 12 | PN5180 RST | Ausgang | – | `config.example.h` |
| 9 | 17 | PN5180 BUSY | Eingang | – | dort |
| 10 | 18 | PN5180 NSS (FSPICS0), 33 Ω in Reihe | Ausgang | – | dort |
| 11 | 19 | PN5180 MOSI (FSPID), 33 Ω in Reihe | Ausgang | – | dort |
| 12 | 20 | PN5180 SCK (FSPICLK), 33 Ω in Reihe | Ausgang | – | dort |
| 13 | 21 | PN5180 MISO (FSPIQ) | Eingang | – | dort |
| 14 | 22 | PN5180 IRQ (Weck, aktiv hoch, EXT1) | Eingang | Weckquelle | `probe_pins.h`; Ein/Aus 5.6 |
| 15 | 8 | `STROM_IN` (Teiler 220k/390k, R_SER 1 MΩ, Weck, EXT1 `ANY_HIGH`) | Eingang | Weckquelle | dort |
| 16 | 9 | `HAUPT_IN` (Hauptknopf nach Weg B, Pegelwandler Q3, **aktiv tief**, Weck mit Tief-Pegel) | Eingang | Weckquelle | K2/K3 |
| 17 | 10 | `VBUS_SENSE` (Teiler 220k/390k, R_SER 1 MΩ, Weck, EXT1 `ANY_HIGH`) | Eingang | Weckquelle | `probe_pins.h` |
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


*   **Wach-Maske:** GPIO 14, 15, 17 sind aktiv hoch (EXT1 `ANY_HIGH`). **GPIO 16 (`HAUPT_IN`) ist seit Rev. 2 aktiv tief** (Q3, 3.6): Wecken mit Tief-Pegel, entweder EXT1 mit Pegel je Pin oder EXT0 `[zu prüfen]`, Konflikt K15. Das entspricht Ein/Aus 4.4 und P-HW3 nur noch für drei der vier Quellen.
    Ausnahme: Der Hall-Schalter (V8, GPIO 6) ist ebenfalls tief aktiv.
*   **Zahl der Pins:** 15 Funktionen in Variante B (PN5180 7, Ring 4, Pad 10 1, Eingänge 3), 16 in Variante A (GPIO 5), dazu optional GPIO 6, 7. Reserve: GPIO 47, 48 und 38 bis 42.
*   **Gegenüber Rev. 0 unverändert:** alle Nummern der Funktionen. **Neu:** GPIO 0 (BOOT), 19/20 (USB-Buchse), 43/44 (Notweg), 45 bis 48 unbeschaltet. **Rev. 2:** Pegel von GPIO 16 invertiert; R_SER in GPIO 15 und 17; 33 Ω in GPIO 10, 11, 12 (nahe am Modul).
*   **GPIO 15 und 16** tragen im Modul die Zweitfunktion 32-kHz-Quarz (XTAL_32K_P/N, Datenblatt Tabelle 3-1); ohne Quarz sind sie normale GPIO. **GPIO 17/18** haben UART1 als Zweitfunktion, nicht genutzt.
*   **Hinweis Strom im Schlaf (S3):** An GPIO 15 und 17 hängen Teiler 220 kΩ / 390 kΩ mit **R_SER 1 MΩ bestückt**. Bei ausgeschaltetem `V33W` entsteht trotzdem ein Rückstrom von 2,3 µA je Pin (3.2); der Entlade-FET Q_BL hält `V33W` dann bei 5 mV. GPIO 16 hängt am Drain von Q3 und speist nicht zurück.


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
| **Ring Daten (MOSI, SPI0) → 1 kΩ → Träger-Platine U7 Gatter 3** | **10** | **19** | **geändert** (vorher über den Pegelwandler am Breadboard) |
| **Ring Takt (SCLK, SPI0) → 1 kΩ → Träger-Platine U7 Gatter 4** | **11** | **23** | **geändert** |
| UART TX / RX (Debug) | 14 / 15 | 8 / 10 | wie gehabt, frei halten |
| Encoder A / B / Taster | 17 / 27 / 22 | 11 / 13 / 15 | wie gehabt |
| I²S BCLK / LRCLK / DOUT | 18 / 19 / 21 | 12 / 35 / 40 | wie gehabt (DAC parallel) |
| Kopfhörer: Stecker erkannt | 26 | 37 | wie gehabt |
| **Ring-Freigabe `RING_EN_PI` → D2 → U6** | **23** | **16** | **neu** |
| **Reset ESP32 `ESP_RESET` → Q2** | **24** | **18** | **neu** |
| **Hauptknopf `HAUPT_PI` (nur Rückfall V11, R_H3)** | **25** | **22** | **neu**, optional |
| GND zur Träger-Platine | – | zwei GND-Pins | neu |
| USB (ESP32): normales USB-Kabel (VBUS liegt nur am ESD-Array der Platine) an den USB-A-Port | – | USB-A | wie M7, Fälle in 9.3 |

*   **Pi 3,3 V** wird von der Träger-Platine **nicht** gebraucht (Weiche und Reset brauchen keinen). Die **Kopfhörer-Platine** braucht ihn (Kabel J_KH, Abschnitt 6).
*   **Boot-Pulls der Pi-Pins (`[aus Kenntnis, zu prüfen]` im BCM-Datenblatt):** GPIO 9 bis 27 haben beim Start Pull-down, GPIO 0 bis 8 Pull-up. GPIO 23, 24, 25 starten also tief. Ein Pin aus 0 bis 8 würde den Reset auslösen oder den Ring einschalten, wenn der Pi bootet. **Darum 23, 24, 25.** Zusätzlich 100 kΩ Pull-down am Gate von Q2 und 47 kΩ an `ON` von U6.
*   **„Frei“ in der Stückliste (Zeile 448): GPIO 7, 8, 9, 12, 13, 16, 23, 24, 25.** GPIO 7, 8, 9 sind mit eingeschaltetem SPI0 **nicht** frei (CE1, CE0, MISO gehören dem Treiber; `[zu prüfen]`: `spidev0.0`, ob `dtparam=spi=on` beide Chip-Selects belegt).
    Echt frei bleiben 12, 13, 16 (Platzhalter in der Beispielkonfiguration belegen 12/13 noch als Drehregler und 26 als `pin_haupt`, Review H18 Punkt 3).
*   **Widerspruch zur Konfiguration (gelöst, E5):** `pin_haupt = 26` in `tobibox.mac.example.toml` kollidiert mit dem Kopfhörer (GPIO 26). Entschieden: **GPIO 25** (Konfiguration beim Resolve nachziehen, nicht Teil dieses Dokuments).


### 5.4 Konflikte (offen benannt)

| # | Konflikt | Auflösung im Entwurf | Wer muss nachziehen |
|---|---|---|---|
| K1 | **Ring am Pi:** `ring-und-hauptknopf.md` und Stückliste 3.24 sagen **SPI0, GPIO 10/11** (an Box 1 gebaut, B-063). Ein/Aus 5.6 (Zeile 308) und 3.1 sagen **GPIO 23/24, Bit-Bang**. | Der Entwurf folgt **SPI0 (10/11)**, weil gebaut und bestätigt. 23/24 werden **neu belegt** (RING_EN_PI, ESP_RESET). | Ein/Aus-Entwurf Text 3.1 und 5.6 (Doku), nur Doku |
| K2 | **Hall-Pin:** GPIO 16 war Hall (Ein/Aus 5.6). Hall entfällt (HW3). | GPIO 16 nimmt `HAUPT_IN` (Hauptknopf, Weg B). Hall-Option rückt auf GPIO 6. | `probe_pins.h` (Firmware-Messproben) und `config.example.h` |
| K3 | **Hauptknopf:** Ein/Aus 4.3 und 5.6 (Zeilen 200 bis 202, 292) sagen „parallel zum Taster, unabhängig, Teiler an Pad 10“. Weg B vom 01.12. (`pisugar-wecker.md`, Zeilen 109 bis 111) sagt „parallel zu **BTN**, der ESP32 liest dieselbe Leitung als Weckquelle“. Review H10 und HW5 sagen „am Pi-GPIO nur über Teiler“. | **BTN** (Weg B), über den Pegelwandler Q3 zum ESP32 (GPIO 16, aktiv tief) **und** optional (DNP, nur mit eigenem FET) zum Pi (GPIO 25). Pad 10 bleibt allein beim PhotoMOS. **BTN ist als Pad-Nummer `[zu prüfen]`** (die Pad-Tabelle nennt Pad 9 „Sondertaste“; ob das die Leitung des BTN-Tasters ist, ist nicht belegt). | Ein/Aus-Entwurf 4.3/5.6; B-096 |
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
| K14 | **Programmierweg:** Ein/Aus 5.2 und P-HW5: USB-Kabel ohne VBUS-Ader in die USB-C-Buchse der SuperMini. | Eigene 16-polige USB-C-Buchse auf der Platine, VBUS nur am ESD-Array, nie an der Wächter-Schiene (K17): normales Kabel genügt (3.4). | Ein/Aus 5.2, `m7.md`, Resolve nach Goldfisch-Review |
| K15 | **Weck-Pegel (S1, neu in Rev. 2):** Ein/Aus 4.4, P-HW3 und Rev. 1: alle Weckquellen aktiv hoch, EXT1 `ANY_HIGH`. Der Pegelwandler Q3 macht den Hauptknopf (`HAUPT_IN`, GPIO 16) **aktiv tief**; der Hall-Schalter (GPIO 6) ist ebenfalls tief aktiv. | Q3 invertiert, weil ein nicht-invertierender Pegelwandler im Ruhezustand 33 µA aus `V33W` ziehen würde (ein zweiter FET mit Pull-up). Firmware weckt für GPIO 16 mit Tief-Pegel. | Firmware-Wecklogik (EXT1 mit Pegel je Pin oder EXT0 für GPIO 16, `[zu prüfen]` je ESP-IDF-Version); Ein/Aus 4.4/5.6; `probe_pins.h` (Hall) |
| K16 | **TPS63900-Strom:** `review.md` S2 nennt „max. 900 mA“. Das Datenblatt `[DB]` nennt **0,4 A** (VI ≥ 2,0 V). | Die Grenze „0,5 A“ aus `resolve.md` schließt den TPS63900 aus (3.2). | – (Hinweis an das Review) |
| K17 | **USB-C-Buchse mit „VBUS offen“ (E9) und 16-polig (S4, S5):** Das VBUS-Pad der Buchse hängt nun am VBUS-Pin des ESD-Arrays U9 (Netz `VBUS_USB`). | E9 gilt weiter: **`VBUS_USB` ist nicht mit `V33W` oder einer Versorgung verbunden.** Das Array nutzt die 5 V des Hosts nur zum Klemmen (3.4). | – |
| K18 | **Ruhestrom-Ziel:** „Wenige 10 µA“ (Review S6) gegenüber PN5180 im LPCD (≈ 300 µA) und dem Ziel M3 „Summe ≤ 3 mA“ (Ein/Aus Abschnitt 7). | Ziel „wenige 10 µA“ gilt für die **Platine ohne PN5180** (26 µA typ., 3.14). Das Gesamtziel (3 mA) hält mit Reserve. | M3 am fertigen Muster |

---

## 6. Steckverbinder der Platine

Stecker-Typen und Lage sind **offen** (CAD B-113). Hier nur die Belegung. Alle Stecker **verpolsicher und untereinander nicht vertauschbar** (3.11). Strombelastbare Stecker für 5 V (≥ 3 A) sind nötig; Typ `[zu prüfen]`. Stecker möglichst SMD (JLCPCB, 7).

| Stecker | Gegenseite | Pins (Reihenfolge Vorschlag) |
|---|---|---|
| **J_PS_PWR** | PiSugar Pad 11 und Pad 1 | 5V_STERN (Pad 11), 5V_STERN, GND_PWR (Pad 1), GND_PWR (zwei Adern je Pol, Stromreserve), am Sternpunkt SP1 |
| **J_PS_SIG** | PiSugar Pad 2, Pad 10, BTN-Pad | BAT_PAD (Pad 2, → Q_RP), PAD10 (Pad 10), BTN (Pad 9 `[zu prüfen]`), GND_LOG |
| **U1** (Modul, aufgelötet) | ESP32-S3-WROOM-1-N8 | kein Stecker. Pads nach Herstellerfootprint, EPAD an GND_LOG. Antenne an der Platinenkante (3.4) |
| **J_USB** | USB-C-Buchse, **16-polig** (Pi-Kabel, Mac-Kabel), Vorschlag LCSC C165948 | D+ (GPIO 20) aus A6 und B6 verbunden, D− (GPIO 19) aus A7 und B7 verbunden, GND, CC1/CC2 je 5,1 kΩ nach GND, **VBUS nur an Pin 5 des ESD-Arrays U9 (Netz `VBUS_USB`)**, SBU offen, Schirm über 1 MΩ ∥ 4,7 nF nach GND_LOG |
| **J_PROG** (DNP) | Notweg UART0 | V33W, GND_LOG, TXD0 (499 Ω), RXD0, GPIO 0, EN |
| **J_PN** (14-polig) | PN5180-Modul (Kabel ≤ 15 cm) | 1 +5V (PN_5V), 2 GND, 3 +3.3V (V33W), 4 RST (8), 5 GND, 6 NSS (10, 33 Ω), 7 SCK (12, 33 Ω), 8 GND, 9 MOSI (11, 33 Ω), 10 MISO (13), 11 GND, 12 BUSY (9), 13 IRQ (14), 14 GND; GPIO/AUX/REQ am Modul offen |
| **J_RING** | LuMini-Ring | 5V_RING (mit 220 µF), GND_PWR, DI (über 47 Ω), CI (über 47 Ω) (Ring-und-Hauptknopf, Verdrahtung: 5V, GND, DI, CI) |
| **J_PI** | Pi-Header (Litzen) | RING_DI_PI (GPIO 10, Pin 19), RING_CI_PI (GPIO 11, Pin 23), RING_EN_PI (GPIO 23, Pin 16), ESP_RESET (GPIO 24, Pin 18), HAUPT_PI (GPIO 25, Pin 22, nur DNP-Rückfall), GND_LOG (zwei Adern, z. B. Pin 6 und 14 `[zu prüfen]`) |
| **J_K1** | Hauptknopf (Arcade, 27,1 mm) | zwei Adern, gleichwertig (K1 zwischen BAT_F und BTN); TVS an der BTN-Ader |
| **J_LADE** | Buchsen-Platine | VBUS_IN (Abgriff), GND_LOG |
| **J_AMP** | MAX98357A (Verstärker) | 5V_STERN, GND_PWR (1000 µF am Verstärker, nicht hier) |
| **J_DAC** | Kopfhörer-Platine / PCM5102A | 5V_STERN, GND_PWR |
| **J_HALL** (nur V8) | Hall-Schalter im Deckel | 3V3 (V33W), GND_LOG, OUT (GPIO 6, tief aktiv) |
| **SW_BOOT, SW_RST** | Taster auf der Platine | GPIO 0 nach GND, EN nach GND (erreichbar nach dem Einbau, CAD) |
| TP (Messpunkte) | – | Liste und Messzweck in 3.15 |

**Kabel zur Kopfhörer-Platine (S26, ergänzt in Rev. 2): J_KH.** Der Stecker sitzt an der **Kopfhörer-Platine** (Abschnitt 8) und geht mit Litzen an den **Pi-Header**, **nicht** über die Träger-Platine. Dort ergibt sich die 3,3-V-Leitung vom Pi, die der Entwurf zuvor nicht aufführte. Die 5 V und die Masse der Kopfhörer-Platine kommen über J_DAC vom 5-V-Stern.

| Ader | Pi-Seite (Pin) | Bemerkung |
|---|---|---|
| 3,3 V Pi | Pin 1 | nur Pull-up für GPIO 26 und Logik des DAC-Moduls (wenige µA bis mA) `[zu prüfen]` |
| GND | Pin 6 oder 9 | eine GND-Ader je Takt-Leitung (3 GND) |
| I²S BCLK | GPIO 18, Pin 12 | 3,072 MHz bei 48 kHz × 64 `[gerechnet]` |
| I²S LRCLK | GPIO 19, Pin 35 | 48 kHz |
| I²S DOUT | GPIO 21, Pin 40 | |
| SD_MODE | GPIO 4, Pin 7 | über R_MIX (Abschnitt 8) |
| Stecker erkannt | GPIO 26, Pin 37 | |

Kabellänge für I²S **höchstens 20 cm**; GND-Ader neben jeder Takt-Leitung; verdrillt oder Flachkabel mit Masse zwischen den Signalen (Takt über 3 MHz).

*   **Entfallen gegenüber Rev. 0:** J_ESP (SuperMini-Landemuster), J_USB_PI, J_USB_ESP (bei U1 sitzt der Schalter auf der Platine), J_BOOT/J_RST (jetzt Taster).

---

## 7. Bauteilliste (BOM) je Träger-Platine

Mengen je Platine. **Zwei Platinen** (Box 1 und Box 2), dazu Reserve laut Brief offen. Bauform und Wert sind Vorschläge. Spalte „V“ nennt die Variante aus Abschnitt 4. Spalte **Kl.** (S30): **B** = Basic Part, **E** = Extended Part (Aufschlag je Teil, einmal je Bestellung), **H** = Hand (THT oder nicht bestückbar), jeweils `[Vermutung, am Bestelltag prüfen]`.
LCSC-Nummern: **nur Modul (C2913198) und USB-Buchse-Vorschlag (C165948) sind benannt.** Alle anderen: **[LCSC suchen]**.
**Mengen sind von Hand gegen Abschnitt 3 abgeglichen (S24); die Liste aus KiCad (Netzliste) ersetzt sie nach dem Schaltplan.**

| Ref | Bauteil | Wert / Typ | Bauform | Menge | V | Kl. | Bemerkung |
|---|---|---|---|---|---|---|---|
| **U1** | **ESP32-Modul** | **ESP32-S3-WROOM-1-N8**, LCSC **C2913198** (Alternativen N4 C2913197, MINI-1-N8 C2913206) | Modul 18,0 × 25,5 mm | 1 | – | E | Standardbestückung `[Web]`; Antenne an der Kante |
| C_M1 | Modul-Pufferkondensator | 22 µF (≥ 10 µF laut HDG), X5R | 0805 | 1 | – | E | direkt an Pin 2 |
| C_M2 | Modul-Abblockkondensator | 100 nF | 0603 | 1 | – | B | direkt an Pin 2 |
| R_EN | EN-Pull-up | 10 kΩ | 0603 | 1 | – | B | EN-RC `[Datenblatt]` |
| C_EN | EN-Kondensator | 1 µF | 0603 | 1 | – | B | EN-RC `[Datenblatt]` |
| R_B0 | GPIO-0-Pull-up | 10 kΩ `[zu prüfen]` | 0603 | 1 | – | B | `[HDG]` empfiehlt Pull-up |
| R_J3 | GPIO-3-Pull-down | 10 kΩ | 0603 | 0 (DNP) | – | B | nur bei gesetzter eFuse (3.4) |
| SW_BOOT, SW_RST | Taster | SMD-Taster, klein | SMD | 2 | – | E | GPIO 0 und EN nach GND; erreichbar nach Einbau |
| J_USB | USB-C-Buchse, **16-polig**, USB 2.0 | LCSC C165948 (TYPE-C-31-M-12) `[Web, zu prüfen]` | SMD | 1 | – | E | VBUS nur an U9 Pin 5; 4 Schirmpads |
| R_CC1, R_CC2 | CC-Widerstände | 5,1 kΩ | 0603 | 2 | – | B | `[aus Kenntnis, zu prüfen]` |
| R_D1, R_D2 | Serienwiderstände D+/D− | 22 Ω (22/33 Ω laut HDG) | 0603 | 2 | – | B | nahe am Modul |
| U9 | ESD-Array USB | **USBLC6-2SC6** (ST) `[DB]` | SOT-23-6 | 1 | – | E | Pin 5 an `VBUS_USB` |
| R_SH, C_SH | Schirm der Buchse | 1 MΩ, 4,7 nF (≥ 100 V) | 0603 | 1 + 1 | V18 | B | Schirm nach GND_LOG |
| SJ_SH | Lötbrücke Schirm direkt | 0 Ω | 0603 | 0 (DNP) | V18 | B | Alternative |
| R_PU_D | Pull-up D+ | `[zu prüfen]` | 0603 | 0 (DNP) | V5 | B | nur falls M7 es zulässt |
| J_PROG | Notweg UART0 | Pad-Reihe 1,27 mm, 6 Pins | – | 1 (DNP) | – | – | TXD0 mit R_TX0 |
| R_TX0 | Serienwiderstand TXD0 | 499 Ω `[HDG]` | 0603 | 1 (DNP) | – | B | |
| **Q_RP** | **Verpolschutz** | P-FET Logic-Level, Vgs(th) ≤ −1,2 V, ≥ 2 A (AO3401-Klasse `[aus Kenntnis]`) | SOT-23 | 1 | – | B/E | neu (S11) |
| F1 | PTC-Sicherung | **1,0 A Halt (B) / 1,5 A (A)** | SMD 1206/1210 | 1 | V9 | E | Innenwiderstand `[zu prüfen]`; Sitz E7 offen bis CAD |
| F2 | PTC-Sicherung | 1,1 A Halt | SMD 1812 o. ä. | 1 | – | E | Ring-Zweig; `[zu prüfen]` |
| U2 | Spannungswächter | S1 oder S2 (Komparator + Referenz, push-pull) | SOT-23 / SC70 | 1 | V2 | E | Typ offen, Iq ≤ 0,5 µA |
| R_U2A, R_U2B, R_U2H | Teiler und Hysterese von U2 | 3 bis 10 MΩ (Werte nach Typ, Summe ≥ 10 MΩ) | 0603 | 3 | V2 | B | gerechnet nach Typ `[zu prüfen]` |
| C_U2 | RC-Filter U2 | 15 nF | 0603 | 1 | V2 | B | τ = 45 ms |
| U3 | Regler 3,3 V | **R-BB: TPS63802** oder **R-LDO: TLV757P-3,3 V** | DFN / SOT-23-5 | 1 | V1 | E | beide Footprints, einer bestückt |
| L_U3 | Spule | 0,47 µH, Sättigung ≥ 4 A `[zu prüfen]` | 2016/2520 | 1 oder 0 | V1 | E | nur R-BB |
| R_FB1, R_FB2 | Rückkopplung U3 | 560 kΩ / 100 kΩ, 1 % | 0603 | 1 + 1 oder 0 | V1 | B | nur R-BB; V_OUT = 3,30 V |
| C_IN, C_OUT | Ein- und Ausgangskondensator U3 | je 22 µF (eff. ≥ 7 µF nach DC-Bias) | 0805 | 2 | V1 | E | Keramik, nahe U3 |
| U4 | Boost 5 V mit **Lasttrennung** | TPS61xxx-Klasse `[zu prüfen]` | `[zu prüfen]` | 1 oder 0 | V3 (nur A) | E | S12; Spule, Kondensatoren, Dioden je Datenblatt |
| U4b | Lastschalter hinter Boost | TPS22918-Klasse | SOT-23-6 | 0 oder 1 | V3 (nur A) | E | nur wenn U4 keine Lasttrennung hat |
| U5 | PhotoMOS | AQY212EH-SMD / TLP175A-Klasse **und** DIP-4-Footprint | SOP-4 / DIP-4 | 1 | V4 | E / H | **nicht das gemessene Teil**; zwei Footprints |
| U6 | Lastschalter | TPS22918DBVR | SOT-23-6 | 1 | V7 | E | Bestellliste Teil 6 |
| C_CT | Anstiegszeit U6 (CT) | `[zu prüfen]` (t_r ≥ 3,7 ms) | 0603 | 1 | V7 | B | |
| U7 | Weiche | SN74AHCT125 | SOIC-14 / TSSOP-14 | 1 | V6 | E | Bestellliste: DIP-14 aus Charge 1 (Messung) |
| U8 | USB-Schalter | FSUSB42/TS3USB221-Klasse (Ioff am Freigabe-Pin) | UQFN / MSOP | 0 oder 1 | V5 (nur U1) | E | Typ offen |
| Q1, Q2, Q3, Q_INV, Q_BL | N-FET Logic-Level | **Vgs(th) ≤ 1,5 V** (BSS138-Klasse `[aus Kenntnis]`), **nicht** 2N7002 als Standard | SOT-23 | 5 | V6 u. a. | B | Q1 Inverter Weiche, Q2 Reset, Q3 Hauptknopf, Q_INV, Q_BL Entladung |
| D1, D2, D3 | Si-Diode, klein | BAS16-Klasse | SOD-323 | 3 | V6 | B | D1, D2 ODER Ring-Freigabe; D3 Totzeit |
| D_ESD_BTN | TVS 5 V unidirektional | klein, Leck ≤ 1 µA bei 4,2 V `[zu prüfen]` | SOD-323 | 1 | – | E | an `BTN` (3.6) |
| D_TVS | TVS 5 V | `[zu prüfen]` | SOD-323 / SMA | 0 (DNP) | V10 | E | **Rückfall-Platz; TVS sitzt auf der Buchsen-Platine (E6)** |
| R_DIS | 10 kΩ | | 0603 | 0 (DNP) | V10 | B | **Rückfall-Platz; 10 kΩ sitzt auf der Buchsen-Platine (E6)** |
| R_V1, R_VS1 | Teiler oben | **220 kΩ 1 %** | 0603 | 2 | – | B | `VBUS_SENSE`, `STROM_IN` |
| R_V2, R_VS2 | Teiler unten | **390 kΩ 1 %** | 0603 | 2 | – | B | |
| C_V, C_VS | Filter | 10 nF | 0603 | 2 | – | B | |
| R_SER1, R_SER2 | Serienwiderstand Weck-Eingang | **1 MΩ, bestückt** | 0603 | 2 | – | B | GPIO 15, 17 (3.2) |
| R_HG, R_HD, R_HP | Pegelwandler Hauptknopf | 22 kΩ, 1 MΩ, 100 kΩ | 0603 | 1 + 1 + 1 | – | B | 3.6 |
| C_H | Filter `HAUPT_IN` | 10 nF | 0603 | 1 | – | B | |
| R_H3 | Pi-Rückfall | 10 kΩ (Rückspeisung 24 µA) | 0603 | 0 (DNP) | V11 | B | nicht ohne eigenen FET (3.6) |
| R_P1 | 1 kΩ | | 0603 | 1 | V4 | B | BAT → PhotoMOS |
| R_P2 | 330 Ω | | 0603 | 1 | V4 | B | LED-Vorwiderstand (6,4 mA bei 3,3 V) |
| R_P3 | 100 kΩ | | 0603 | 1 | V4 | B | LED-Seite nach Masse |
| R_E1, R_E2 | 330 Ω | | 0603 | 2 | V6 | B | ESP32 → Gatter 1 und 2 |
| R_PI_S1, R_PI_S2 | 1 kΩ | | 0603 | 2 | V6 | B | Pi → Gatter 3 und 4 |
| R_ENPI | 1 kΩ | | 0603 | 1 | – | B | Pi GPIO 23 → D2 |
| R_DI, R_CI | 47 Ω | | 0603 | 2 | V6 | B | Ring-Ausgang |
| R_RDI, R_RCI | 10 kΩ | | 0603 | 2 | V6 | B | Ring-Eingänge nach `GND_PWR` |
| R_PI1, R_PI2 | 10 kΩ | | 0603 | 2 | V6 | B | Pi-Gatter-Eingänge nach Masse |
| R_Q1 | 10 kΩ | | 0603 | 1 | V6 | B | Drain von Q1 nach 5V_RING |
| R_QG, C_QG | Gate-Verzögerung Q1 | 10 kΩ, 1 nF | 0603 | 1 + 1 | V6 | B | Totzeit (3.8) |
| R_OE, C_OE | Verzögerung `OE_PI_N` | 10 kΩ, 3,3 nF | 0603 | 1 + 1 | V6 | B | Totzeit (3.8) |
| R_SEL | 100 kΩ | | 0603 | 1 | – | B | Pull-down `RING_SEL` |
| R_ON | **47 kΩ** | | 0603 | 1 | – | B | Pull-down `ON` von U6 |
| R_GD | 100 kΩ | | 0603 | 1 | – | B | Gate-Reset Q2 |
| R_G1 | 1 kΩ | | 0603 | 1 | – | B | Gate Q2 |
| R_BL | 1 kΩ | | 0603 | 1 | – | B | Entlade-FET Q_BL |
| R_INV | 10 MΩ | | 0603 | 1 | – | B | Pull-up `SUP_BAD` (`[zu prüfen]` ob Basic) |
| R_N1, R_N2, R_N3 | 33 Ω | | 0603 | 3 | – | B | NSS, SCK, MOSI (S22) |
| R_N4 | 33 Ω | | 0603 | 0 (DNP) | – | B | MISO, Platz |
| C_TVDD | **100 µF Keramik**, **bestückt bei A und B** (S23) | 6,3 V | 1210 | 1 | V3 | E | am Stecker J_PN, nahe am Kabel; kein Polymer/Elko (Leck) |
| C_RING | 220 µF | Polymer/Elko, 6,3 V | `[zu prüfen]` | 1 | – | E | am J_RING (S10) |
| C_7 | 100 nF | | 0603 | 1 | V6 | B | VCC von U7 |
| C_x | Abblock-/Hilfskondensatoren je Chip | je Datenblatt | 0603 | ca. 10 | – | B | `[zu prüfen]` |
| SJ_TVDD | Lötbrücke 3-Pad | | – | 1 | V3 | – | |
| SJ_USBF | Lötbrücke „USB-Schalter erzwungen an“ | | – | 0 oder 1 | V5 (nur U1) | – | für Flashen am Mac |
| SJ_M1, SJ_M2, SJ_M3 | Lötbrücke / 0 Ω | SJ_M1 auch 0,47 bis 1 Ω | 0603 | 3 | V17 | B | Messbrücken M2/M3 |
| J_* | Stecker (Abschnitt 6): J_PS_PWR, J_PS_SIG, J_PN, J_RING, J_PI, J_K1, J_LADE, J_AMP, J_DAC (+ J_HALL, J_PROG DNP) | verpolsicher, kodiert `[zu prüfen]` | SMD bevorzugt | 9 (+2 DNP) | – | E / H | CAD offen; THT-Stecker von Hand |
| TP | Messpunkte (3.15) | | – | etwa 28 | – | – | inkl. TP_G6, TP_G7, TP_G47, TP_G48 |
| **Buchsen-Platine** | USB-C-Buchse + 2 × 5,1 kΩ + Lötflächen + **TVS 5 V + 10 kΩ (E6)** | B-028 | | 1 je Box | – | – | eigene Platine, Abschnitt 3.9 |

*   Entfallen gegenüber Rev. 0: SJ_3V3, J_ESP, J_USB_PI, J_USB_ESP, J_BOOT/J_RST (jetzt Taster), R_G2 (Gate-Reset ist R_GD).
*   **Neu in Rev. 2:** Q_RP, Q3, Q_INV, Q_BL, D3, D_ESD_BTN, R_HG/R_HD/R_HP/C_H, R_SER1/R_SER2 (bestückt), R_BL, R_INV, R_U2*, C_U2, R_FB1/R_FB2, L_U3, R_OE/C_OE/R_QG/C_QG, R_DI/R_CI, R_PI_S1/R_PI_S2, R_ENPI, R_N1 bis R_N4, R_SH/C_SH, R_J3, C_RING, C_CT, SJ_M3, U4b, zweiter Footprint U5. **Geändert:** Teiler 220 kΩ / 390 kΩ (vorher 100 kΩ / 150 kΩ), R_ON 47 kΩ, D1/D2 Si-Dioden statt Schottky, F1 1,0/1,5 A, C_TVDD bei A und B.
*   Die Mengen für „0 oder 1“ hängen an V1, V3, V5, V10, V11. Das Layout enthält alle Footprints; die Bestückungsliste für den Hersteller (BOM/CPL) wird erst nach Tor T1 und Review erstellt.
*   **Extended-Aufschlag (S30):** Etwa **15 Teile** sind Extended (U1, U2, U3, L_U3, U5, U6, U7, U9, J_USB, F1, F2, SW_BOOT/SW_RST, C_M1, C_IN/C_OUT, C_RING, C_TVDD, D_ESD_BTN, Stecker). Bei etwa 3 US-$ je Extended-Teil (einmalig je Bestellung `[Kenntnis, Review]`) sind das **grob 45 US-$**, die Stückzahl mildert das nicht. Maßnahmen: Stecker möglichst SMD, keine unnötigen Exoten, TPS22918 gegen einen Basic-Lastschalter prüfen `[zu prüfen]`, U4 und U4b entfallen bei Variante B.
*   Teile **ohne Messung am gleichen Teil:** U5 (SMD), Q1, Q2, Q3 (SMD statt 2N7000), U7 (SOIC statt DIP-14), D1, D2, F1, F2, C_IN/C_OUT. Das **Modul U1 hat keine Messung am Modul**: M0 bis M8 liefen an der SuperMini (9.4). Sie sind am Muster zu prüfen, nicht nur am Datenblatt.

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

Erledigt durch E1 bis E12 (14.12.): SuperMini-Sitz, EN erreichbar, Steckplatz, Notplan R (E1); Werkzeug und Hersteller (E2); Kopfhörer eigene Platine (E3); Hauptknopf Weg B (E4); `pin_haupt` GPIO 25 (E5); TVS und 10 kΩ auf der Buchsen-Platine (E6); Modul N8 (E8); USB-C mit Daten (E9); Boot-Taster (E10); GPIO 0 nur DNP (E11); Regler nach M2/M3 (E12).

1.  ~~Wie sitzt die SuperMini? EN erreichbar?~~ **Erledigt (E1):** Modul, alle Pins und EN frei.
2.  **Hauptknopf:** BTN-Pad, Ruhepegel, Pull (B-096); Pi-GPIO nur mit eigenem FET (3.6), Entscheidung nach M12. (Weg B ist entschieden, E4; Pegelwandler Q3 ist gezeichnet.)
3.  **Sicherung (E7):** auf der Platine oder am Pad; **vor Layout-Beginn zu entscheiden** (Tor L0, 9.3), nicht erst nach T1. Vorschlag in 9.2.
4.  ~~TVS und 10 kΩ~~ **Erledigt (E6):** Buchsen-Platine; DNP-Plätze auf der Träger-Platine bleiben (3.7).
5.  **Platinengröße, Stecker, Lochbild, Lage der Antenne und der Taster:** CAD (B-113); Buchsen-Platine nach T0. Anforderungen in 3.13.
6.  **Ring am Pi** ist SPI0; Ein/Aus-Text nachziehen (K1).
7.  **USB:** Fall U0 oder U1 nach M7 (drei Fälle, 9.3). **Anforderung an die Firmware:** USB-Serial-JTAG (nicht OTG), USB-PHY nie abschalten, GPIO 19/20 nie umbelegen; sonst geht das Update im Gerät ohne Taster nicht (S15). Auto-Download über USB `[zu prüfen]` (3.4).
8.  **Verstärker-Platine:** Welcher Typ (Pull-up 1 MΩ?) bestimmt R_MIX (Abschnitt 8).
9.  ~~Weiche und Hauptknopf: Rückspeisung~~ **Gerechnet (3.2):** R_SER 1 MΩ bestückt, Q_BL; **M3b** am Muster belegt es.
10. ~~Versorgung des Moduls: Auslegung U3 und F1~~ **Festgelegt (3.1, 3.2):** Regler mindestens 0,5 A (TPS63802 oder TLV757P), F1 1,0 A (B) / 1,5 A (A). Typwahl nach M2/M3 (E12).
11. **Antennen-Ausschnitt:** Funk aus, **keine Vorgabe**; Lage an der Kante (CAD).
12. **Wecklogik der Firmware (K15):** GPIO 16 und Hall tief aktiv; EXT1 mit Pegel je Pin oder EXT0 `[zu prüfen]`.
13. **Typ von U2** (Komparator mit Referenz, Iq ≤ 0,5 µA) und die Widerstandswerte der Hysterese.
14. **U4 (Variante A):** Boost mit echter Lasttrennung oder zusätzlicher Lastschalter U4b (S12).
15. **Pi-Seite des Hauptknopf-Rückfalls:** eigener FET nötig (24 µA Rückspeisung, 3.6).

### 9.2 Entscheidungen für Tobias (Stand Rev. 2)

Erledigt: E1 bis E7 und E8 bis E12 (`entscheidungen_rev0.md`, Tobias 14.12.); alle Vorschläge des Reviews (`resolve.md`, 14.12.). E7 bleibt offen bis vor dem Layout, E12 bis M2/M3.

Zwei echte Entscheidungen bleiben:

1.  **Regler: Grenze 0,5 A auch für den TPS63900?** Das Datenblatt gibt dem TPS63900 nur **0,4 A** (das Review nahm 0,9 A an). Er hätte 0,075 µA statt 11 µA Ruhestrom (Platine: 10 statt 26 µA typisch). Eine Lockerung der Regel „kein Regler unter 0,5 A“ würde nur dann tragen, wenn M2 den Spitzenstrom des Wächters beim Start unter etwa 0,3 A zeigt. **Empfehlung: Regel bleibt, TPS63802 als Standard, TLV757P als Alternative.** Der Gewinn von 16 µA ist klein gegen die ≈ 300 µA des PN5180 im LPCD.
2.  **E7: Sicherung F1 auf der Platine (Litze zu Pad 2 höchstens 5 cm, zugentlastet) oder am Pad?** Vorschlag: **auf der Platine** (SMD, bestückt, ein Teil weniger von Hand). Gegenargument: Die Litze zu Pad 2 bleibt dann ungeschützt, bis sie kurz genug ist. Wird vor Layout-Beginn gebraucht (S17).

### 9.3 Was jede Messung am Plan ändert

Hinweis zu allen Messungen: Sie laufen an der **SuperMini** (siehe 9.4).

| Messung | Ändert |
|---|---|
| **M0** (Reichweite 3,3 V gegen 5 V) | V3: TVDD B oder A. Bei A: U4 (mit Lasttrennung) und GPIO 5 bestückt, F1 1,5 A, M2 mit der Last von A, M3 mit Wandler. Bei B: kein U4. Bei R-LDO auch bei 3,0 V messen |
| **M1** (Pad 10) | V4: U5, R_P1, R_P2, R_P3 (Werte), Impulsfolge. Bei Nein: kein U5 |
| **M2** (Pad 2 unter Last) | V1, V2, V9, V17: Regler, Wächter-Schwellen und Hysterese (Einbruch am `BAT_RAW` unter 0,15 V?), Einschaltstoß 2,6 A und SJ_M1, Sicherung. Bei Nein: eigene Zelle (Plan ändert sich grundsätzlich) |
| **M3** (Ruhestrom Aus) | V1: LDO oder Buck-Boost; Wandler dauernd an oder geschaltet. **Am Muster zu wiederholen** (9.4); belegt die Tabelle 3.14 (Ziel: Platine ohne PN5180 unter 50 µA) |
| **M3b (neu)** | „Ladegerät bei leerem Akku“: Akku unter 3,2 V (Regler aus), Ladegerät einstecken, `V33W`, `SUP_BAD`, Strom in den Pins; Soll: `V33W` unter 0,1 V, kein Brownout-Schleife. Bestätigt R_SER und Q_BL (S3) |
| **M4** (LPCD durch den Deckel) | V8: Hall-Platz bestückt oder nicht |
| **M6** (Hall) | V8, nur wenn M4 Nein |
| **M7** (USB ohne VBUS) | V5: U0 oder U1. **Drei Fälle:** (a) `V33W` aus, Pi an, Kabel steckt; (b) ESP32 schläft (`V33W` an, PHY aus), Pi an; (c) Mac am Kabel, `V33W` aus dem Labornetzteil. Prüfen: Strom in `V33W` und in den Pi < 10 µA, Pi sieht den ESP32 nur bei (b) nicht, `VBUS_USB` nie an `V33W`. D+ beim Start schwankt, Pull-up DNP (3.4) |
| **M8** (Ring, Weiche, Lastschalter) | V6, V7: Weiche bestätigen oder umbauen; Ringstrom bei offenem Schalter; **Totzeit 5 und 38 µs** (Ring flackert nicht); CT/QOD |
| **M9** (Einschalten bei Strom) | kein Platinenwert; Wartezeit der Firmware (2 bis 3 s, H19) |
| **M10** bis **M15** | keine Wirkung auf die Platine (Zeiten, Helligkeit, RTC) |
| **M11** (5-V-Einbruch) | Stern: Elko am Stern ja oder nein, Leiterbahnbreite |
| **M12** (Hauptknopf am Pi) | V11: R_H3 mit eigenem FET und GPIO 25 bestückt |
| **M13** (Strom am Eingang, schwache Quelle) | V10: Abgriff `STROM_IN`, 10 kΩ; TVS-Wert (auf der Buchsen-Platine); Schwelle 3,9 V am `VBUS_IN` |
| **Review „Messung 2“, T8** | V10 (siehe M13) |
| **Review „Messung 5“** (SuperMini-Probe) | entfällt als Platinenfrage (Pads, EN erledigt durch E1); bleibt nur als Ruhestrom-Vergleich (9.4) |
| **B-096** (BTN-Pegel) | V11: Ruhepegel und Pull des BTN-Pads (Q3-Annahme „offen oder tief“) |
| **B-103 / B-014** (Buchse, Pegel) | Abschnitt 8: Kopfhörer-Schaltung, Teiler, R_MIX |
| **T0** (Buchse messen) | Buchsen-Platine: Maße, Schulter |
| **CAD B-113** | V16: Platinengröße, Stecker, Befestigung, Lage von Antenne und Tastern, Sicherung (E7) |

**Tor L0 (neu, vor Layout-Beginn):** E7 entschieden; Platinen-Obergrenze, Lochbild und Stecker-Typen festgelegt (3.13); Regler-Footprint (ein oder zwei, V1) entschieden. Ohne L0 kein Layout.
**Tor T1** (M1, M2, M7, M8 = Ja oder Rückfall steht, dazu M3b bestanden): nach T1 werden nur Varianten gestrichen, dann zweites Goldfisch-Review und Bestellung (Brief, Abschnitt 4).

### 9.4 Notiz: Messungen an der SuperMini, Verhalten am Modul

M0 bis M8 laufen an der ESP32-S3 SuperMini (E1: gleicher Chip, gleiche Firmware). Am Modul auf der Platine kann sich Folgendes anders verhalten:

*   **Pinnummern:** gleich (alle GPIO-Nummern der Messungen bleiben, 5.1). Die Wecklogik, die gehaltenen Ausgänge und `probe_pins.h` gelten unverändert.
*   **Ruhestrom (M3):** Am Modul fehlen Power-LED, WS2812 (GPIO 48) und der Regler der SuperMini. Der Ruhestrom sollte **niedriger** liegen als an der SuperMini; belegt ist das nicht. Referenz: Datenblatt 7 bis 8 µA im Deep-sleep (Tabelle 6-7, Chip allein). Die neue Platine bringt eigene Verbraucher (Wächter U2, Regler U3, Teiler, Pull-downs); die Summe steht in 3.14. Ein Ruhestrom-Wert **an der fertigen Platine** ersetzt den SuperMini-Wert `[zu prüfen]`.
*   **Rückspeisung über Teiler-Pins (3.2):** Auf der SuperMini hängt der 3V3-Pin am Board-Regler; am Modul gibt es nur `V33W`. Die Schutzdioden-Rückspeisung ist **am Modul neu zu messen** (R_SER 1 MΩ, Q_BL, M3b).
*   **USB (M7):** An der SuperMini liegt der USB-Pull-up am Board-Netz; am Modul liegt er an `V33W`. Der Test „Pi sieht den ESP32, Rückspeisung < 10 µA“ bleibt gültig, ist aber am Muster zu wiederholen.
*   **Einschaltverhalten:** EN-RC (10 kΩ/1 µF) und Glitches beim Einschalten (HDG) sind in der SuperMini-Schaltung anders; Wirkung auf PAD10, RING_FET, RING_SEL beim Einschalten am Muster prüfen.
*   **Bootmodus und Programmieren:** Die SuperMini hat eigene Taster und eine USB-Schaltung; am Modul gelten 3.4 (Boot, EN, Auto-Download `[zu prüfen]`).
*   **Spitzenstrom beim Start:** an der SuperMini mit deren Regler gemessen; am Modul gilt nur die Last aus `V33W` (M2).

---
## 10. Liste „[zu prüfen]“

Alle Werte und Aussagen, die dieser Entwurf **nicht** aus einer Quelle der Repo-Dateien oder einem gelesenen Datenblatt belegt. Erledigtes ist durchgestrichen. In Rev. 2 am Datenblatt gelesen (11.4): ESP32-S3 VIH/VIL, TPS7A02, TPS63900, TPS63802, TLV757P, TPS22918 (ON-Pin, Strom), 2N7002, USBLC6-2.

**Teile und Datenblattwerte**
1.  Typ von **U2** (Komparator + Referenz), **U4** (Boost mit Lasttrennung), **U8** (USB-Schalter). ~~Typ von U3~~ **Rev. 2:** TPS63802 oder TLV757P, am Datenblatt gelesen; offen bleiben nur Gehäuse (DFN-Maß), Lagerstand, Messung am Muster.
2.  Hysterese von Supervisor-ICs der TPS3839-Klasse gegenüber 0,30 V (V2, S1).
3.  ~~TPS63900-Klasse: Ausgangsstrom~~ **Erledigt:** 0,4 A `[DB]`, ausgeschieden.
4.  ~~TPS7A02-Klasse: Ausgangsstrom~~ **Erledigt:** 200 mA `[DB]`, ausgeschieden. Dropout offen, nicht mehr gebraucht.
5.  TPS22918: ~~Maximalstrom 2 A, Einschaltschwelle 1,0 V (VIH), Abschaltstrom 0,5/4,5 µA~~ `[DB]`. Offen: Anstiegszeit je CT, QOD-Beschaltung, Verhalten ohne Last, Anstiegszeit 3,7 ms erreichbar.
6.  AQY212EH: Datenblatt (LED-Strom, Sperrstrom, Vf); SMD-Gegenstück (Bezeichnung, Verfügbarkeit); LED-Strom bei 3,0 bis 3,3 V mit 330 Ω (gerechnet 5,5 bis 6,4 mA bei Vf 1,2 V `[Annahme]`).
7.  74AHCT125: Eingänge ohne VCC mit 3,3 V (Rückspeisung), Ausgänge unbestromt hochohmig, VIH bei 3,3-V-Eingang, VCC aus `5V_RING`, Schaltzeit gegen die Totzeit (5 µs).
8.  ~~2N7002: Schwelle~~ **Erledigt:** Vgs(th) 1,0 bis 2,5 V `[DB]`, **nicht** als Standard. Offen: BSS138-Klasse Vgs(th) ≤ 1,5 V und Typ des P-FET Q_RP (Vgs(th) ≤ −1,2 V) `[aus Kenntnis]`.
9.  TVS (Buchsen-Platine und D_ESD_BTN): Typ, Leckstrom bei 4,2 bis 5,1 V, Klemmspannung gegen die Absolutwerte des PiSugar-Eingangs.
10. PTC F1 und F2: SMD-Typ, Innenwiderstand, Auslösestrom und Haltestrom bei 60 °C; Verhalten bei 2,6 A für 0,25 ms.
11. FSUSB42/TS3USB221-Klasse (nur Variante U1): Freigabe-Polarität, Versorgung 3,3 V, Rückwärtsleckstrom, **Ioff am Freigabe-Pin**.
12. Kondensatoren ≥ 100 µF: Bauform, Gleichspannungsabsenkung, Leckstrom (Keramik nA, Polymer µA); Abblock-Werte je Chip; C_RING-Typ.
13. LCSC-Teilenummern aller Teile außer Modul (C2913198) und Buchsen-Vorschlag (C165948), Basic/Extended-Status; Lagerstand am Bestelltag.
14. ~~VIH des ESP32-Eingangs~~ **Erledigt:** 0,75 × VDD `[DB]`; der Hauptknopf-Teiler entfällt (Q3). VIH des Pi-GPIO ist nur für den DNP-Rückfall relevant.
15. Boot-Pulls der Pi-GPIOs (0 bis 8 hoch, 9 bis 27 tief) im BCM-Datenblatt; SPI0 belegt GPIO 7 und 8 beide.
16. BTN-Pad: Nummer (Pad 9?), Ruhepegel, Pull-Widerstand, Strom beim Drücken (B-096); Pad 10 ebenso (M1).
17. PiSugar-Pads: Pad 1 GND, Pad 2 BAT, Pad 8 5-V-Eingang, Pad 11 5-V-Ausgang laut Review H11 und H2 (`[Web]`); die Lage auf der Platine und Lötbarkeit am Exemplar.

**ESP32-Modul**
18. ~~SuperMini: Pinzahl, Lötflächen, EN, Lage der Taster~~ **Erledigt (E1).** Offen: Spitzenstrom des Moduls beim Booten ohne Funk (Datenblatt nennt 0,5 A Versorgung); bestimmt die Reserve des Reglers.
19. Auto-Reset in den Download-Modus über USB-Serial-JTAG (Flash über den Pi) und ob SW_BOOT nötig ist; Bedingungen laut HDG: USB-PHY darf nicht abgeschaltet oder umbelegt sein.
20. ~~Rückspeisung in den ESP32 über die Teiler-Pins bei ausgeschaltetem V33W~~ **Gerechnet (3.2):** 2,3 µA je Pin, R_SER 1 MΩ, Q_BL. Offen: Beleg am Muster (M3b); Q_BL bei `BAT_RAW` unter 2,5 V.
21. Ob das PN5180-Modul einen Regler am Pin +3.3V hat (Review Messung 1); Steckertyp.
22. PN5180-Ruhestrom, LPCD-Mittelwert (Ein/Aus 5.3 ff., M3).
23. Leiterbahnbreite 5-V-Stern (Rechnung 1,2 mm in 3.13), Platinengröße 55 × 40 mm als Annahme, Lochbild, Stecker (CAD).
24. Antennen-Ausschnitt: Maße (nur im Bild des Datenblatts, nicht im Text); Funk aus, keine Vorgabe.
25. Deep-sleep-Strom des Moduls auf der fertigen Platine (Datenblatt: 7 bis 8 µA typisch für den Chip; Maximum 12 µA ist Annahme); ob EXT1 und gehaltene Ausgänge die RTC-Peripherie (8 µA) brauchen.
26. Referenzschema des Moduls: C1 22 µF und C8 100 nF; Zuordnung zu Pins im Bild nicht lesbar. Wert von R_B0 (10 kΩ ist Vorschlag).
27. Glitches an Pins beim Einschalten (HDG, Tabelle „Power-Up Glitches on Pins“): Wirkung auf PAD10, RING_FET, RING_SEL.
28. USB-C-Buchse: Pinbelegung und Basic/Extended-Status des Vorschlags C165948 am Hersteller-Datenblatt (nur Händlerseite gelesen); Erkennung durch Pi und Mac mit 5,1 kΩ CC. ~~ESD-Array-Typ~~ **Rev. 2:** USBLC6-2SC6 `[DB]`; offen: Verhalten bei unbeschaltetem VBUS-Pin (das ST-Datenblatt sagt nichts; darum Pin 5 an `VBUS_USB`).
29. Flash-Größe 4 oder 8 MB: Größe des Wächter-Images mit OTA.
30. JLCPCB-Bestückung des Moduls: „Standard Only“ (kein Economic); Extended-Aufschlag je Teil (etwa 15 Teile, 3.14/7); Lagerstand.

**Neu in Rev. 2**
31. EXT1 mit Pegel je Pin oder EXT0 für GPIO 16 (ESP-IDF-Version, K15); Hall (V8) ebenfalls tief aktiv.
32. Akku-Innenwiderstand 0,3 Ω `[Vermutung]`, Einbruch beim Einschaltstoß (2,6 A, 0,25 ms), Einbruch am `BAT_RAW` unter 0,15 V (M2).
33. U2: Schwelle 3,20 V / 3,50 V, Filter 45 ms, Teiler 10 MΩ: Gesamtstrom 0,9 µA gegen die Bilanz.
34. TPS63802: Gehäuse (DFN) und Platzbedarf; Iq-Maximum (Datenblatt nennt nur 11 µA typ.); Spule und Kondensatoren (DC-Bias). TLV757P: Dropout-Kurve bei 0,35 A.
35. M0 bei 3,0 V `V33W` (R-LDO): PN5180-Sender mit weniger Pegel.
36. Totzeit-RC der Weiche (5 und 38 µs): APA102-Ring toleriert 5 bis 40 µs ohne Takt; AHCT125-Schaltzeit.
37. Q3: BTN-Ruhepegel „offen oder tief“ (B-096); BSS138-Klasse bei 3,0 V Akku.
38. R_H3-Rückfall: eigener FET, 24 µA Rückspeisung ohne ihn (M12).
39. Teilerwerte 220 kΩ / 390 kΩ: Toleranz 1 %, Schwelle 3,9 V am `VBUS_IN`; Basic-Status von 390 kΩ, 560 kΩ, 10 MΩ.
40. J_KH (Kopfhörer-Kabel): Länge ≤ 20 cm, 3,3-V-Strom der Pi-Leitung; Verhalten bei Takt 3,07 MHz.
41. Verpolschutz Q_RP: Typ, Vgs(th) bei 3,0 V, Rds(on); kodierte Stecker (Typ).
42. USB-Schirm 1 MΩ ∥ 4,7 nF gegen direkte Brücke (V18); Massenzonen und Fehler 15 mV (M7).
43. Platzbedarf von zwei Footprints für U3 und U5 (V1, V4).
44. Extended-Aufschlag: etwa 45 US-$ je Bestellung `[Vermutung]`; Maßnahmen in 7.

**Kopfhörer**
45. Kontakte der gekauften Buchse (welcher Kontakt schließt wann, ob vom Ton isoliert), Polarität.
46. R_MIX etwa 630 kΩ (H22 nennt das aus dem Datenblatt, nicht selbst nachgerechnet; 100 kΩ intern nach Masse ist `[aus Kenntnis]`).
47. Verstärker-Platine: Pull-up 1 MΩ nach 5 V (Adafruit) ja oder nein.
48. PCM5102A-Modul (Adafruit): XSMT auf high, Pegel, Pin-Belegung.
49. Pegelmessung am echten Kopfhörer (B-014).
50. `aktiv_niedrig` und GPIO-Nummer in `tobibox.pi.example.toml`.

**Aussagen aus anderen Dokumenten, nicht im Entwurf geprüft**
51. Sicherheitsrand: Ob 4,2 V am BTN-Pad den ESP32 beschädigen würde (nein, Q3 trennt; Pegel nicht gemessen).
52. Dass das PiSugar-Pad 2 Strom für den Wächter hergibt und hinter der Schutzschaltung liegt (M2).
53. Dass der Hauptknopf über BTN den Pi per `pisugar-server` erreicht (läuft, Entscheidung 01.12.) und dass der ESP32 die BTN-Leitung ohne Störung der PiSugar-Taste mitlesen kann (Q3-Gate: 1 MΩ gegen Masse, 22 kΩ in Reihe, vernachlässigbare Last).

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

### 11.4 Datenblatt-Prüfung für die als [Kenntnis] markierten Werte (Rev. 2, 14.12.2026)

Gelesen als PDF-Text (nicht am Muster gemessen). `[DB]` im Text verweist hierher.

| Punkt (Review) | Ergebnis | Quelle |
|---|---|---|
| **ESP32-S3 VIH/VIL (S1, S18)** | Tabelle 5-4 (3,3 V, 25 °C): **VIH min. 0,75 × VDD**, max. VDD + 0,3 V; **VIL max. 0,25 × VDD**, min. −0,3 V; IIH/IIL max. 50 nA; interner Pull-up/Pull-down 45 kΩ; IOH/IOL 40/28 mA. Damit bestätigt: 2,06 V sind kein gültiges High. | https://documentation.espressif.com/esp32-s3_datasheet_en.pdf (v2.2) |
| **ESP32-S3 GPIO 3 (S14)** | Tabelle 3-5: mit eFuse-Werkseinstellung (STRAP_JTAG_SEL = 0) wird GPIO 3 ignoriert; kein interner Pull; nur bei gesetzter eFuse muss der Pin extern fest beschaltet sein. | dort, Abschnitt 3.4 |
| **TPS7A02 (S2)** | „Nanopower IQ, 25-nA, **200-mA** LDO“; Eingang 1,5 bis 6,0 V; Dropout 270 mV max. bei 200 mA (3,3 V). **Bestätigt: nur 200 mA, ausgeschieden.** | https://www.ti.com/lit/ds/symlink/tps7a02.pdf |
| **TPS63900 (S2)** | Ausgangsstrom **0,4 A** (VI ≥ 2,0 V, VO 3,6 V); Iq 75 nA typ., 1 µA max.; Abschaltstrom 60 nA; empfohlen 22 µF am Ausgang, **keine obere Grenze** für C_OUT; kein aktives Entladen des Ausgangs; EN VIH 1,2 V. **Das Review nahm 0,9 A an; Datenblatt: 0,4 A. Unter der 0,5-A-Grenze, ausgeschieden.** | https://www.ti.com/lit/ds/symlink/tps63900.pdf |
| **TPS63802 (S2, neu)** | Buck-Boost **2 A** (VI ≥ 2,3 V, VO 3,3 V), Iq 11 µA typ., Abschaltstrom 45 nA typ. (600 nA max.), **echte Lasttrennung**, Start ab 1,8 V, VFB 0,5 V, R2 ≤ 100 kΩ, C_OUT effektiv ≥ 7 µF und **keine obere Grenze**, Soft-Start 224 µs (Stromgrenze), Verzögerung ab EN 321 µs, EN-Schwelle 1,1 V; kein aktives Entladen. | https://www.ti.com/lit/ds/symlink/tps63802.pdf |
| **TLV757P (S2, neu)** | LDO **1 A**, Iq 25 µA typ. (31 µA bei 25 °C max., 33 µA bei 85 °C), Dropout max. 425 mV bei 1 A (3,3 V), **aktive Entladung**, C_OUT 1 bis **200 µF**, Startzeit 550 µs, Abschaltstrom ≤ 1 µA. | https://www.ti.com/lit/ds/symlink/tlv757p.pdf |
| **2N7002 Vgs(th) (S20)** | **1,0 V min. bis 2,5 V max.** bei ID = 250 µA; Rds(on) 3,2 Ω (typ.) bis 7,5 Ω (max.) bei Vgs 5 V; IDSS höchstens 1 µA bei 60 V (25 °C). Als Standard für 3,0-V-Gate ungeeignet. | https://www.diodes.com/assets/Datasheets/ds11303.pdf |
| **USBLC6-2 (S5)** | VBUS-Pin vorhanden (Pin 5, Schutz der Versorgung); Leckstrom IRM höchstens **150 nA** bei 5,25 V; Kapazität I/O gegen GND höchstens 3,5 pF; Durchbruch VBUS–GND min. 6 V; Klemmspannung 12 V bei 1 A (8/20 µs). Zum unbeschalteten VBUS-Pin keine Angabe. | https://www.st.com/resource/en/datasheet/usblc6-2.pdf (DS4260 Rev 7) |
| **TPS22918 (S19)** | ON-Pin: **VIH min. 1,0 V**, **VIL max. 0,5 V** (VIN 1 bis 5,5 V); Ruhestrom 8,7 µA typ. (16 µA max.) bei 5 V; Abschaltstrom 0,5 µA typ., 4,5 µA max. bei 5 V; 2 A Dauerstrom; einstellbare Anstiegszeit (CT) und Ausgangsentladung (QOD). | https://www.ti.com/lit/ds/symlink/tps22918.pdf |
| **USB-C 16-polig (S4)** | 16-polige USB-C-Buchsen für USB 2.0 mit Strom existieren (Beispiel **LCSC C165948**, TYPE-C-31-M-12, 16 Kontakte, 5 A). In der Buchse sind A6/B6 (D+) und A7/B7 (D−) verbunden. Pinbelegung des Teils und Händler-Status **nicht am Hersteller-Datenblatt** gelesen: `[zu prüfen]`. 6-polige Buchsen ohne D+/D− bestätigt nicht gelesen, aber hier nicht gebraucht. | https://www.lcsc.com/product-detail/C165948.html ; https://en.wikipedia.org/wiki/USB-C |
| **Nicht belegt (bleibt `[zu prüfen]`)** | BSS138 Vgs(th) und P-FET-Typ für Q_RP; AQY212EH SMD; AHCT125 Ioff; U2- und U4-Typ; PTC-Innenwiderstand; IDF-Funktion „EXT1 je Pin“; Akku-Innenwiderstand. | – |

---

## 12. Umsetzung der Review-Befunde (Rev. 2)

Grundlage: `review.md` (S1 bis S31), `resolve.md` (alle Vorschläge angenommen). Nummer → was geändert wurde, wo.

| Nr. | Schwere | Was geändert wurde | Abschnitt |
|---|---|---|---|
| S1 | hoch | Hauptknopf-Teiler ersetzt durch **Pegelwandler Q3** (N-FET, Pull-up 100 kΩ an `V33W`), Gate über 22 kΩ / 1 MΩ; Rechnung für 3,0 und 4,2 V; Signal **aktiv tief**, Wecklogik GPIO 16 (EXT1 je Pin oder EXT0); ESP32 VIH/VIL am Datenblatt belegt; Pi-Rückfall DNP mit Rückspeise-Rechnung (24 µA) | 3.6, 5.1, 5.4 (K15), 4 (V11), 11.4 |
| S2 | hoch | Regel „kein Regler unter 0,5 A“; TPS7A02 (200 mA) und TPS63900 (0,4 A, Review irrte bei 0,9 A) gestrichen; neue Kandidaten **TPS63802** (2 A) und **TLV757P** (1 A) mit Werten aus dem Datenblatt; LDO-Dropout und M0 bei 3,0 V; F1 mit Reserve | 3.2, 4 (V1), 5.4 (K16), 9.2, 11.4 |
| S3 | hoch | **R_SER 1 MΩ bestückt** (statt DNP); Rückspeisung gerechnet (2,3 µA je Pin, ohne Abhilfe `V33W` bis 2,6 V); **Entlade-FET Q_BL** mit Q_INV (5 mV, 0,42 µA); neue Messung **M3b** | 3.2, 3.7, 5.1, 7, 9.3 |
| S4 | mittel | J_USB **16-polig** (Vorschlag LCSC C165948), D+/D− A6/B6 und A7/B7 zusammen, CC 5,1 kΩ, Schirm 1 MΩ ∥ 4,7 nF (Entscheidung); 6-polige Buchse nur für die Buchsen-Platine | 3.4, 3.9, 6, 7, 4 (V18) |
| S5 | mittel | USBLC6-2SC6 am Datenblatt gelesen (150 nA, 3,5 pF); **VBUS-Pin 5 des Arrays an `VBUS_USB`** (nicht an `V33W`); Leckstrom in der Bilanz | 3.4, 3.14, 5.4 (K17) |
| S6 | mittel | **Ruhestrom-Bilanz** als eigene Tabelle: Platine 26 µA typ., 38 µA max. (TPS63802); 35/51 (TLV757P); 10/19 (TPS63900); PN5180 getrennt; M3 am Muster | 3.14, 5.4 (K18), 9.3 |
| S7 | mittel | Messpunkt U2 **`BAT_RAW`** vor F1; Aus 3,20 V, Ein 3,50 V; Einbruch 0,13 V Dauer gegen 0,30 V Hysterese; **Filter 45 ms** (3 MΩ × 15 nF); Teiler ≥ 10 MΩ (0,42 µA) | 3.2, 4 (V2) |
| S8 | mittel | C_OUT-Grenzen am Datenblatt (TPS63802 ≥ 7 µF effektiv, offen nach oben; TLV757P ≤ 200 µF); Einschaltstoß gerechnet (144 µF, 0,475 mC, 2,6 A / 0,25 ms bzw. 0,86 A); C_TVDD am Stecker J_PN, nur Keramik; SJ_M1 als Begrenzer; EN-RC geprüft | 3.2, 4 (V17), 7 |
| S9 | mittel | M7 mit **drei Fällen** (V33W aus, ESP schläft, Mac); Rechnung Pi-Pull-downs; Firmware: **USB-Serial-JTAG statt OTG**, PHY nie abschalten | 3.4, 9.1 (Nr. 7), 9.3 |
| S10 | mittel | Weiche mit **Totzeit** (R_OE/C_OE/D3, R_QG/C_QG: 5 µs und 38 µs); 47 Ω an DI/CI; **220 µF** am J_RING; Pull-downs; Firmware-Reihenfolge „dunkel, dann umschalten“ | 3.8, 4 (V6), 7 |
| S11 | mittel | **Verpolschutz Q_RP** (P-FET) am BAT-Eingang; TVS an BTN; 1 kΩ an Pi-Litzen; **kodierte Stecker Pflicht**; Tabelle der Außenleitungen | 3.1, 3.6, 3.8, 3.11 |
| S12 | mittel | U4: **Auswahlkriterium „echte Lasttrennung“**, sonst Lastschalter U4b; Messung M3 mit U4 | 3.3, 7, 9.1 (Nr. 14) |
| S13 | mittel | **Zwei Masse-Zonen** (`GND_LOG`, `GND_PWR`), **Sternpunkt SP1** am Pad-1-Anschluss, Teiler an `GND_LOG`, Fehler 15 mV gerechnet | 3.12, 6 |
| S14 | niedrig | GPIO 3: Datenblatt Tabelle 3-5 (mit Werkseinstellung ignoriert); offen lassen, DNP-Platz R_J3 | 3.4, 5.1 |
| S15 | niedrig | Firmware-Pflicht (USB nie abschalten) in 9.1 Nr. 7 und 3.4 | 3.4, 9.1 |
| S16 | niedrig | F1: **1,0 A (B) / 1,5 A (A)**, Rechnung mit Abschlag 30 % bei 60 °C und Wirkungsgrad | 3.1, 4 (V9), 7 |
| S17 | niedrig | E7 **vor Layout-Beginn** (neues Tor L0); Vorschlag F1 auf der Platine, Litze ≤ 5 cm | 3.1, 9.1, 9.2, 9.3 |
| S18 | niedrig | Teiler **220 kΩ / 390 kΩ** (Verhältnis 0,639); Pegel-Tabelle für 4,4 bis 5,25 V; Schwelle 3,9 V am `VBUS_IN`; Teilerstrom 8,2 µA nur mit Ladegerät | 3.7 |
| S19 | niedrig | D1/D2 **Si-Dioden**; **R_ON 47 kΩ**; ON-Pegel 2,7 V gegen VIH 1,0 V `[DB]` | 3.8, 7 |
| S20 | niedrig | N-FET **Vgs(th) ≤ 1,5 V** (BSS138-Klasse); 2N7002 laut Datenblatt 1,0 bis 2,5 V, nicht als Standard | 3.8, 7, 11.4 |
| S21 | niedrig | U5: **zwei Footprints** (SOP-4 und DIP-4); LED-Strom 5,5 bis 6,4 mA gerechnet; SMD-Status `[zu prüfen]` | 3.5, 7 |
| S22 | niedrig | J_PN 14-polig mit **Masse zwischen den Signalen**; **33 Ω** in NSS, SCK, MOSI; Kabel ≤ 15 cm | 3.3, 6, 7 |
| S23 | niedrig | C_TVDD **bestückt bei A und B**; BOM und V3 nachgezogen | 3.3, 4 (V3), 7 |
| S24 | niedrig | BOM von Hand gegen Abschnitt 3 abgeglichen (neue Posten und Mengen), Neu/Geändert-Liste; endgültiger Abgleich aus KiCad | 7 |
| S25 | – | Bestätigung, keine Änderung (Pi-Pinbelegung stimmt) | 5.3 |
| S26 | mittel | **Kopfhörer-Kabel J_KH** mit 3,3 V vom Pi, I²S, GPIO 4, 26; 5 V über J_DAC; Kabellänge für I²S | 6, 5.3 |
| S27 | mittel | **Mechanik:** 4 × M2,5 mit Masse-Pad, Obergrenze 55 × 40 mm (Annahme), Stecker an der Kante, Zugentlastung, Kupfer 1,2 mm; als Tor L0 vor T1 | 3.13, 9.3 |
| S28 | niedrig | **Testpunkte** für alle Messungen (SUP_OK, EN, PN_5V, 5V_RING, PAD10, HAUPT_IN, STROM_IN, VBUS_SENSE usw.), vier GND-Punkte, Shunt-Brücken | 3.15, 6 |
| S29 | niedrig | Antenne: „Funk aus, keine Zulassungsfrage, Keepout keine Vorgabe“ festgeschrieben | 3.4, 9.1 |
| S30 | niedrig | BOM-Spalte **Basic/Extended/Hand**; Extended etwa 15 Teile, grob 45 US-$; SMD-Stecker; TPS22918 prüfen | 7 |
| S31 | niedrig | USB-Schalter U8: Freigabe über 1 MΩ; Typ mit **Ioff/Fail-safe**, Datenblatt-Check vor Bestückung | 3.4, 4 (V5) |

**Nachgezogene Listen:** Varianten (Abschnitt 4: V1, V2, V3, V4, V5, V6, V9, V11, V15, V16, neu V17, V18), Konflikte (5.4: neu K15 bis K18), Stecker (Abschnitt 6, inkl. J_KH), BOM (Abschnitt 7), „[zu prüfen]“ (Abschnitt 10, Punkte 31 bis 53 neu).
Dokumente mit dem alten Stand (Ein/Aus 4.4/5.5/5.6, `m8.md`, `probe_pins.h`, `config.example.h`) werden im Resolve nach dem zweiten Goldfisch-Review nachgezogen (Tor T1).
