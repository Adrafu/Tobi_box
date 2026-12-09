# Bestellliste Charge 1 — Pi-Probelauf und Breadboard (bestellt 25.11.)

Stand 25.11.2026 · Grundlage: Plan Rev. 3.23 (Stückliste 1.1/1.2, PSP 1.2.1),
Hardware-Prüfung 3.21 · ersetzt die Liste vom 07.11.

Zweck: alles für den Pi-Probelauf und den Breadboard-Aufbau (3.2), damit danach
das CAD starten kann. **Nur ein Satz** (Muster). Lieferung nach Österreich,
möglichst wenig Gesamtkosten.

Schon vorhanden: 2× PN5180, 2× ESP32-S3 SuperMini, **1× Raspberry Pi 3 Model B+**
(bei Tobias daheim, bisher mit HiFiBerry; für den Probelauf kommt der HiFiBerry
ab, an I²S hängt dann der MAX98357A).

Preise: Recherche vom 24. und 25.11. auf den Shopseiten, brutto. Mit „ungeprüft“
markierte Werte bitte im Warenkorb nachsehen. Die Versandkosten von Mouser
stehen erst im Warenkorb fest.

## Wichtig: Der Pi 3 A+ ist zurzeit nicht lieferbar

Berrybase, Reichelt und Welectron sind ausverkauft, Kiwi (NL) erwartet Nachschub
erst am 26.03.2027, Tinytronics führt ihn nicht mehr, Pimoroni nur Vorbestellung
ohne Termin.

**Entscheidung 24.11.:** Für Probelauf und Breadboard nimmt Tobias seinen
vorhandenen **Pi 3 Model B+**, es wird kein Pi gekauft. Gleicher Chip, gleiches SD-Image, gleiche
Micro-USB-Versorgung; der PiSugar 3 Plus ist laut Hersteller für den 3B+
gemacht. Nachteile: größer (85 × 56 statt 65 × 56 mm) und braucht durch LAN
und USB-Hub etwas mehr Strom. Die fertigen Boxen bekommen weiter den **Pi 3 A+**
(Entscheidung Tobias 24.11.). **Bestellt 27.11.:** 2× bei Conrad
(Bestell-Nr. 1886407, je 31,99 €, Versand frei), Lieferung laut Conrad erst im
April 2027.

Nicht sinnvoll: Pi Zero 2 W (für den Zero gibt es keinen PiSugar mit 5000 mAh,
nur 1200 mAh, rund 3 h Laufzeit) und Pi 4 (teurer, mehr Strom).

## Shop 1: Reichelt.at (Hauptbestellung)

Wunsch Tobias (25.11.): möglichst viel bei Reichelt. Warenkorb von Tobias vom
25.11. (Referenz im Warenkorb), Preise brutto inkl. 20 % MwSt., alles ab Lager.
Teile mit 2 Stück sind gleich für Box 2 dabei.

| # | Teil | Bestellcode | Stk | € | Wofür |
|---|---|---|---|---|---|
| 1 | Visaton FRS 8, 4 Ω | VIS FRS 8-4 | 2 | 27,45 | Lautsprecher |
| 2 | Drehgeber KY-040 | DEBO ENCODER | 2 | 4,34 | Lautstärke |
| 3 | PTC-Sicherung 1,1 A | PTC FUSB110F | 2 | 1,79 | 5-V-Pfad Ring |
| 4 | Sortiment LEDs und Widerstände | S93 | 1 | 5,03 | Teiler Hauptknopf, SD_MODE |
| 5 | Kühlkörper-Set für den Pi | RPI COOL BK | 2 | 2,32 | Pi |
| 6 | Elko 1000 µF 25 V | RAD FC 1.000/25 | 2 | 1,15 | Puffer am Verstärker |
| 7 | Steckbrett-Set 830 Kontakte | BREADBOARD SET1 | 1 | 7,46 | Breadboard |
| 8 | NTAG215-Aufkleber, 10 Stk. | BERRYBASE 125451 | 3 | 14,97 | Testkarten |
| 9 | Micro-Arcade-Taster weiß, Ø 27,1 mm | ARC BUTTON MC WH | 2 | 3,73 | Taster |
| 10 | Micro-Arcade-Taster gelb, Ø 27,1 mm | ARC BUTTON MC YE | 2 | 3,73 | Taster |
| 11 | Micro-Arcade-Taster grün, Ø 27,1 mm | ARC BUTTON MC GN | 2 | 3,83 | Taster |
| 12 | Offizielles Pi-Netzteil 5,1 V / 2,5 A Micro-USB | RPI PS 12.5EU WT | 1 | 7,92 | Pi ohne PiSugar |

**Summe Tobi-Box-Teile 83,72 € plus 6,95 € Versand = 90,67 €** (Warenkorb
Tobias, 25.11., zweite Fassung).

Hat Tobias schon (25.11.): microSD-Karten und Jumperkabel.

**Taster:** Tobias hat sich doch für die Micro-Arcade-Taster entschieden, in
drei Farben je 2 Stück (je Box einer pro Farbe für Haupt, Vor, Zurück).

## Shop 2: Mouser.at

Den Ring kauft Tobias bei Mouser (25.11.), dazu die Teile, die Reichelt nicht
hat. Mit Reserve bestellt, damit der Warenwert über 75 € liegt und der Versand
(sonst 25 € FedEx) entfällt. Preise aus dem Warenkorb, **netto**, 20 % MwSt.
kommen an der Kasse dazu. Lieferung DDP (verzollt).

| # | Teil | Mouser-Nr. | Stk | € netto | Wofür |
|---|---|---|---|---|---|
| 13 | SparkFun LuMini LED Ring 2″, 40× APA102-2020, **COM-14966** | 474-COM-14966 | 3 | 53,94 | LED-Ring Box 1, Box 2, Reserve |
| 14 | Adafruit MAX98357A I²S-Verstärker-Modul (Adafruit 3006) | 485-3006 | 4 | 21,12 | Ton, 2 Reserve |
| 15 | SN74AHCT125N (DIP-14) | 595-SN74AHCT125N | 4 | 3,48 | Pegelwandler, 2 Reserve |

**Summe 78,54 € netto, ca. 94 € mit MwSt., ohne Versand.** Nur ein Ring war
sofort lieferbar, die anderen kommen nach.

Achtung: `700-MAX98357AETE+T` ist der blanke Chip (SMD, 3 × 3 mm, nicht
stornierbar), nicht das Modul.

## Shop 3: Tinytronics (NL)

| # | Teil | Stk | € | Wofür |
|---|---|---|---|---|
| 17 | PiSugar 3 Plus, 5000 mAh | 2 | 102,00 | Box 1 (Laufzeitmessung) und Box 2 |

Versand nach Österreich 11,50 € (ohne NL-Steuer, eventuell bis 13,92 €), einmal
für beide. **Summe ca. 114–116 €.** Lieferzeit laut Quellen bis 2–4 Wochen.
Den zweiten Akku bei etwa 50 % Ladung kühl lagern (Entscheidung Tobias 24.11.).
Reichelt führt den PiSugar nicht.

## Gesamt

| Shop | ca. € |
|---|---|
| Reichelt.at | 90,67 (mit Versand) |
| Mouser.at | ca. 94 (mit MwSt., ohne Versand) |
| Tinytronics (2 PiSugar) | 114–116 |
| **Summe** | **ca. 300 €** (davon ca. 30 € Reserve und Teile für Box 2) |

Berrybase entfällt damit ganz.

**Bestellt von Tobias am 25.11.:** Reichelt, Mouser (mit Reserve) und Tinytronics.

## Lieferstand (09.12., aus der Teileliste)

- **Reichelt:** alles da (1 bis 12).
- **Mouser:** MAX98357A 4 von 4, SN74AHCT125N 4 von 4, **LED-Ring 1 von 3** (2 kommen nach).
- **Tinytronics:** PiSugar 3 Plus 2 von 2 (einer am Pi 3 A+ von Box 1).
- **Raspberry Pi 3 A+:** beide da, von LToys (Tobias, 09.12.). Die Conrad-Bestellung (Lieferung April 2027) ist damit überflüssig; Stornierung offen.
- Charge 2 (Magnete, USB-Tester, PCM5102A, Klinkenbuchse) weiter nicht bestellt.

## Nicht bei Reichelt, später oder anders

- **Neodym-Magnete 10 × 3 mm** (Nachtest Deckel-Magnet): Reichelt hat keine.
  Ein vorhandener kleiner Neodym-Magnet reicht für den Test; sonst mit Charge 2.
- **USB-Tester** (Test 7, Strom und Laufzeit): Reichelt hat keinen passenden.
  Optional, z. B. UNI-T UT658A bei Berrybase (8,90 €) mit Charge 2.

## Bewusst noch nicht

- **PCM5102A-DAC und Klinkenbuchse mit Schaltkontakten** (Kopfhörerpfad 3.2.6):
  der DAC ist zurzeit nirgends lieferbar gefunden, die Buchse hängt daran.
  Kommt mit Charge 2.
- Ideal-Dioden, USB-C-Buchse, Dock-Teile (nach Breadboard und Ladestation Rev. 6).
- Gehäusematerial (nach CAD).

## Hinweise

- Ein **USB-C-auf-USB-A-Datenkabel** (ESP32-S3 an den Pi) ist nicht auf der
  Liste; ein vorhandenes reicht, wenn es Daten überträgt.
- Hat der Mac keinen SD-Schlitz, braucht es einen USB-SD-Kartenleser.
- ~~Der PiSugar kommt erst nach dem ersten Probelauf mit Netzteil auf den Pi.~~
  Geändert 01.12. (Tobias): Probelauf gleich mit dem Pi 3 A+ auf dem PiSugar.
