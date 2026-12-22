# Bestellliste Messteile (M1 bis M9)

Stand 12.12.2026. Grundlage: `docs/betrieb/messungen/` (M0 bis M9), `docs/egm/ein-aus/design_draft.md` 5 und 10.3,
`docs/egm/hardware-pruefung/review.md`. Karten: B-024, B-026, B-032. Lieferung nach Österreich.
**Der Mouser-Korb ist bestellt und da (Tobias 22.12.).** Reichelt und DigiKey wurden nicht bestellt; Litze, Kleber und Magnete
laufen über Amazon (B-025, B-035). Inhalt und Entstehung (13. und 14.12.), siehe „Warenkörbe 13.12.“ und „Mouser-Warenkorb 14.12.“ unten.

## Kurz

**Gewählt: Variante C2, Originalchips und Regler (Tobias 13.12.).** PPK2 und USB-Tester sind aufgeschoben (12.12.).
Variante A, B und C bleiben als Reserve stehen.

| Variante | Bestellungen | ca. € | Unterschied |
|---|---|---|---|
| B (Reserve) | Reichelt, DigiKey, Amazon | 250 | USB-Tester FNB58 zeichnet ohne PC auf, Regler läuft bis 1,8 V herunter, M7 Enumeration ohne Löten |
| A (Reserve) | Reichelt, DigiKey | 235 | eine Bestellung weniger, Tester UM120 (Aufzeichnung am Mac nicht belegt) |
| C (Reserve) | nur Reichelt | 44 | nur Kleinteile mit Ersatz für drei Chips; ohne PPK2, USB-Tester und fertigen Regler |
| **C2 (gewählt)** | Reichelt, DigiKey | 82 | wie C, aber die Originalchips statt Ersatz und mit 3,3-V-Regler |

- Für A bis C braucht es TME und AliExpress nicht, Berrybase nur beim billigsten USB-Tester (Teil 7). Bei C2 lohnt
  ein Blick zu TME.
- **Für A, B und C2, DigiKey statt Mouser:** Der PPK2 von Adafruit (Mouser-Nr. 485-5048) wird nicht nach Österreich verkauft. DigiKey AT
  hat den Nordic-PPK2 lagernd, ohne Hinweis auf eine Beschränkung. Die übrigen Mouser-Teile gehen gleich mit.
- **Vor dem Bestellen:** Preise und Lagerstände prüfen (siehe „Was unsicher ist“).

## So sind die Preise zu lesen

- **Reichelt:** von den Shopseiten am 12.12., in Euro **mit** 20 % MwSt.
- **DigiKey AT:** von den Produktseiten am 12.12., in Euro; in den Tabellen **mit** 20 % MwSt. Die Seiten sind lang,
  Preise und Lagerstände wurden aus einer Zusammenfassung gelesen.
- **Mouser:** Mouser.at antwortet auf die automatische Abfrage nicht. Lieferbarkeit nach Österreich ist dort nicht
  prüfbar, darum steht kein Teil mehr bei Mouser.
- **Amazon.de** (seit 12.12. als Lieferant dabei): hat die automatische Abfrage abgelehnt. **Alle Angaben stammen aus
  Suchtreffern**, ohne Datum. Statt Artikelnummer steht die **ASIN**. „Amazon“ oder „Marktplatz“ steht nur dort,
  wo ein Treffer es zeigt, sonst „Verkäufer offen“. Preise können für Österreich leicht abweichen.
- **Conrad:** hat die automatische Abfrage abgelehnt und ist nicht geprüft.

## Teile

### 1. µA-Messgerät (M2, M3, M6, M7, M8; B-026)

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M2, M3, M6, M7, M8 | DigiKey | Nordic nRF-PPK2 Power Profiler Kit II | 1490-NRF-PPK2-ND | 118,32 € (98,60 € netto) | 1 | 921 Stück | [DigiKey](https://www.digikey.at/en/products/detail/nordic-semiconductor-asa/NRF-PPK2/13557476) |

Andere Quellen für dasselbe Gerät:

| Quelle | Ergebnis |
|---|---|
| Mouser, 949-NRF-PPK2 (Nordic) | Österreich nicht prüfbar. Ein Treffer von Mouser.fr: 91,13 € netto, 489 Stück |
| Mouser, 485-5048 (Adafruit 5048) | **wird nicht nach Österreich verkauft** (Tobias hat nachgesehen) |
| TME | 132,37 € mit MwSt. laut Treffer aus dem irischen Shop, Lagerstand widersprüchlich (0 bis 163) |
| Farnell AT | Seite nicht erreichbar |
| Reichelt | führt ihn nicht |
| Conrad, Amazon.de | per Suche kein Angebot gefunden |

- **Mac:** Die Power-Profiler-App gehört zu nRF Connect for Desktop, das es für macOS (Apple Silicon und Intel) gibt.
- Laut Nordic: 0,8 bis 5,0 V, bis 1 A, 100 000 Werte je Sekunde, die PC-App zeigt den Mittelwert (wie lang das Fenster sein kann, ist nicht belegt).
  Messkabel sind dabei, **das Micro-USB-Kabel nicht** (Datenkabel, ein vorhandenes reicht). Als Stromquelle über
  etwa 400 bis 500 mA braucht es ein zweites.
- **Nicht** in die 5-V-Zuleitung des Rings stecken, solange er leuchtet (bis 2,4 A). Bei M8 die 5-V-Quelle auf
  höchstens 5,0 V stellen. Im Akku-Zweig (M3) nur bei ausgeschaltetem Pi.
- **Amazon:** kein Angebot für den PPK2 und kein vergleichbares Messgerät gefunden (nur einfache Multimeter und
  USB-Tester, die µA nicht aufzeichnen).
- **Wenn DigiKey nicht liefert:** TME. **Anderes Gerät** mit Kurve am Mac: Joulescope JS220 (DigiKey, etwa 840 € netto).
  Deutlich teurer, nur im Notfall.

### 2. PhotoMOS-Relais (M1)

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M1 | Reichelt | Panasonic AQY212EH, MOSFET-Fotorelais, 60 V, 0,55 A, **DIP-4** | PAN AQY212EH | 2,02 € | 3 | ab Lager, 2–3 Werktage | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/mosfet-fotorel_5kv_60v_0_55a_dip4-375643) |

- DIP-4 passt direkt ins Steckbrett, kein Adapter.
- Passt zur Schaltung aus `m1.md`: LED-Strom mit 330 Ω an 3,3 V etwa 6 mA (Panasonic empfiehlt 5 bis 10 mA,
  zum Schalten nötig höchstens 3 mA), Sperrstrom höchstens 1 µA. Werte aus Panasonic-Angaben in Suchtreffern,
  das Datenblatt selbst war nicht lesbar.
- TLP175A führt Reichelt nicht.

### 3. Hall-Schalter (M6)

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M6 | DigiKey | TI DRV5032**FC**, omnipolar, **Open-Drain**, TO-92 | 296-DRV5032FCLPG-ND | 0,38 € | 3 | 954 Stück | [DigiKey](https://www.digikey.at/en/products/detail/texas-instruments/DRV5032FCLPG/12165239) |
| M6 (Vergleich) | DigiKey | TI DRV5032**FB**, omnipolar, Push-Pull, TO-92 | 296-DRV5032FBLPG-ND | 0,89 € | 2 | 640 Stück | [DigiKey](https://www.digikey.at/en/products/detail/texas-instruments/DRV5032FBLPG/12165120) |

- **FC statt FA/FB:** `m6.md` und die Messfirmware gehen von einem offenen Ausgang (aktiv tief) mit Pull-up aus.
  Das ist FC. FA und FB sind Push-Pull.
- **Warum FB als Vergleich:** Der Entwurf (5.6) nennt unter 1 µA, `m6.md` unter 5 µA. FC liegt bei typisch 1,6 µA,
  nur FB (typisch 0,69 µA, tastet seltener ab) liegt unter 1 µA. FB kann wegfallen, wenn 5 µA gelten.
- FC: Schaltschwelle typisch 3 mT, höchstens 4,8 mT, Strom typisch 1,6 µA (TI-Datenblatt). Das Ziel unter 5 µA passt.
- TO-92 geht direkt ins Steckbrett (Beine etwas spreizen). Kein Adapter.

### 4. USB ohne VBUS (M7)

Ein fertiges Kabel „nur Daten“ von USB-A auf USB-C habe ich bei Reichelt und Berrybase nicht gefunden. **Datenblocker sind
das Gegenteil** (Strom geht durch, Daten nicht), auch das Berrybase-Kabel mit Schalter (125539) überträgt keine Daten.
Lösung: zwei USB-A-Platinen, nur GND, D+ und D− verbinden, **VUSB offen lassen**.

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M7 | Reichelt | USB-A-Adapterboard **Stecker** (kommt in den Pi) | DEBO USB-A M | 1,36 € | 2 | begrenzte Stückzahl, 2–3 Werktage | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/entwicklerboards_-_usb_typ-a_adapterboard_stecker-376520) |
| M7 | Reichelt | USB-A-Adapterboard **Buchse** (dort steckt das Kabel zum ESP32) | DEBO USB-A F | 1,36 € | 2 | ab Lager, 2–3 Werktage | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/entwicklerboards_-_usb_typ-a_adapterboard_buchse-376517) |

- Kette: Pi → Stecker-Platine → drei Drähte → Buchsen-Platine → vorhandenes USB-A-auf-USB-C-Datenkabel → ESP32.
- Vorteil gegenüber einem zerschnittenen Kabel: Der Strom in D+ lässt sich dort direkt messen (`m7.md` Schritt 3).
- Drähte kurz halten. Vor dem Anstecken mit dem Multimeter prüfen, dass VUSB nicht durchgeht.
  Erkennt der Pi den ESP32 nicht, zur Gegenprobe den Behelf aus `m7.md` (Kabel aufschneiden).

**Fertig bei Amazon (Variante B):** ein „Power Blocker“ trennt nur die 5 V, D+, D− und GND gehen durch.

| Messung | Lieferant | Artikel | ASIN | Stückpreis | Menge | Verkäufer / Versand | Link |
|---|---|---|---|---|---|---|---|
| M7 | Amazon | PortaPow USB Power Blocker, USB-A-Stecker auf USB-A-Buchse, „Data Only, No Charging“ | B09J2DRXQN | 5,49 € (anderer Treffer 6,49 €) | 1 | Marktplatz: PortaPow; Versand und Lieferzeit nicht lesbar | [Amazon](https://www.amazon.de/-/en/PortaPow-USB-Power-Blocker-supply/dp/B09J2DRXQN) |

- **Nicht verwechseln:** „Data Blocker“ von PortaPow und anderen ist das Gegenteil und hier nutzlos.
- Käufer mit 3D-Druckern berichten teils von Verbindungsabbrüchen. Dann die Platinen oben nehmen.
- Den Strom in D+ (`m7.md` Schritt 3) misst man damit nicht. Dafür bleiben die zwei Platinen auf der Liste.

### 5. Weiche 74AHCT157 (M8 Teil 2)

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M8 | DigiKey | TI SN74AHCT157N, 4-fach 2:1, **DIP-16** | 296-33688-5-ND | 1,24 € | 3 | 1128 Stück | [DigiKey](https://www.digikey.at/en/products/detail/texas-instruments/SN74AHCT157N/1567089) |

- Reichelt und Berrybase führen ihn nicht.
- Achtung: Beim Sperren (Freigabe aus) sind die Ausgänge des 157 **tief**, nicht hochohmig. Der Ring bleibt dunkel,
  `m8.md` nennt aber „hochohmig“. Beim Messen notieren.

### 6. Lastschalter TPS22918 und Adapter (M8 Teil 2)

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M8 | DigiKey | TI TPS22918DBVR, Lastschalter, SOT-23-6, **Cut Tape** (kein Digi-Reel: 5,50 € Aufpreis) | 296-46278-1-ND | 0,65 € | 3 | 10346 Stück | [DigiKey](https://www.digikey.at/en/products/detail/texas-instruments/TPS22918DBVR/5994601) |
| M8 | Reichelt | Adapter SOT23-6 auf 2,54 mm | RE 910 | 2,27 € | 3 | **lieferbar ab 16.12.** | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/adapter_sot23-6_1_00_mm_pitch_rm_2_54_mm-167707) |
| alle mit Platinen | Reichelt | Stiftleiste 1×40, 2,54 mm, gerade | ECON SL40G1 | 0,76 € | 1 | ab Lager | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/stiftleiste_1_x_40_polig_gerade_rastermass_2_54_mm-404316) |

- **Ersatz bei Amazon**, falls der RE 910 sich verschiebt: Folpus SOT23-6-Adapter, 10 Stück, ASIN B0BF5SPXCS,
  4,89 €, Verkauf durch Amazon, Lieferzeit nicht lesbar, Stiftleisten nicht angegeben
  ([Amazon](https://www.amazon.de/Folpus-St%C3%BCck-Adapter-Sockel-Experimentierplatine-Rot/dp/B0BF5SPXCS)).
- 3,3 V vom ESP32 reicht als Einschaltsignal (ab 1 V), Sperrstrom typisch 0,5 µA (TI-Datenblatt).
- RE 910 ist mit 1,00 mm angegeben, das Gehäuse hat 0,95 mm. Bei je drei Beinen passt das.
- Das Löten des SOT-23-6 braucht eine feine Spitze. Darum 3 Stück.

### 7. USB-Tester (M9, Test 7; B-024)

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M9 (Variante A) | Reichelt | JOY-IT UM120, USB-A und USB-C als Ein- und Ausgang, 4–28 V, 0–7 A, Kurve am PC | JOY-IT UM120 | 60,50 € | 1 | ab Lager, 2–3 Werktage | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/usb-multimeter-361782) |
| M9 (**Variante B, Vorschlag**) | Amazon | FNIRSI FNB58, USB-A und USB-C, 4–28 V, 0–7 A, Kurve bis 9 h im Gerät | B0BS5H9K3F (**ASIN prüfen**) | 75,99 € (anderer Treffer 79,99 €) | 1 | Marktplatz: FNIRSI EU; Versand durch Amazon; Lieferzeit nicht lesbar | [Amazon](https://www.amazon.de/FNIRSI-USB-Tester-4-28V-LCD-Display-USB-C/dp/B0BS5H9K3F) |
| M9 (billiger) | Berrybase | UNI-T UT658DUAL, USB-A und USB-C, mit Kabel | UT658DUAL | 13,50 € | 1 | 15 Stück, 1–3 Tage | [Berrybase](https://www.berrybase.de/uni-t-ut658dual-usb-tester-mit-kabel-usb-a-usb-c) |

- **FNB58:** Nach den Angeboten zeichnet er Spannung und Strom bis 9 Stunden ohne PC auf. Das PC-Programm wird nur
  für Windows genannt. Unter dem Link gibt es Varianten mit und ohne Bluetooth: beim Kauf prüfen.
  Der Treffer mit 75,99 € nennt in den Produktdaten eine andere ASIN (B0G1T8HWX3).
- **Tobias entscheidet.** Der UM120 kommt mit der Reichelt-Bestellung und zeigt eine Spannungskurve am PC.
  **Ob die PC-Software auf dem Mac läuft, ist nicht belegt**, wie lange sie aufzeichnet auch nicht.
- Dazwischen: JOY-IT TC66C bei Reichelt (41,14 €, ab Lager, nur USB-C, Werte per Bluetooth an PC oder Handy).
  Ob er sich zwischen Netzteil und Box stecken lässt, steht dort nicht.
- Der UT658DUAL speichert nur Summen (10 Speicherplätze), keine Kurve. Für M9 und Test 7 (mAh bis leer) kann das
  reichen. Er ist eine zusätzliche Bestellung; der Versand von Berrybase nach Österreich war nicht lesbar.

### 8. Regler und Kleinteile (M1, M2, M6, M8)

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M2 | DigiKey | SparkFun Buck-Boost Converter (TPS63070), 3,3 V per Schalter, Eingang 3–16 V | 1568-15208-ND | ca. 15,86 € | 1 | 297 Stück | [Suche](https://www.digikey.at/en/products/result?keywords=COM-15208) · [SparkFun](https://www.sparkfun.com/products/15208) |
| M1, M9 | Reichelt | Widerstand 100 kΩ, 1 % | METALL 100K | 0,09 € | 10 | ab Lager | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/widerstand_metallschicht_100_kohm_0207_0_6_w_1_-11458) |
| M1, M9 | Reichelt | Widerstand 150 kΩ, 1 % | METALL 150K | 0,07 € | 10 | ab Lager | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/widerstand_metallschicht_150_kohm_0207_0_6_w_1_-11528) |
| M1, M8 | Reichelt | Widerstand 330 Ω, 1 % | METALL 330 | 0,07 € | 10 | ab Lager | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/widerstand_metallschicht_330_ohm_0207_0_6_w_1_-11733) |
| M6, M8 | Reichelt | Widerstand 10 kΩ, 1 % | METALL 10,0K | 0,035 € (ab 10) | 10 | ab Lager | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/widerstand_metallschicht_10_0_kohm_0207_0_6_w_1_-11449) |
| M1 (Schutz) | Reichelt | Widerstand 1 kΩ, 1 % | METALL 1,00K | 0,04 € (ab 10) | 10 | ab Lager | [Suche](https://www.reichelt.at/at/de/shop/suche/METALL%201,00K) |
| M1, M9 | Reichelt | Keramik-Kondensator 10 nF, 50 V, RM 2,5 | KERKO 10N | 0,08 € | 5 | ab Lager | [Suche](https://www.reichelt.at/at/de/shop/suche/KERKO%2010N) |
| M8 | Reichelt | Keramik-Kondensator 100 nF, RM 5 (Abblockung der Chips) | KERKO 100N | 0,04 € | 5 | ab Lager | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/keramik-kondensator_100_nf_-20_80_y5v_50_100_v_rm_5-9265) |
| M2 | Reichelt | Elko 100 µF, 25 V, low ESR, radial | RAD FC 100/25 | 0,30 € | 3 | ab Lager | [Suche](https://www.reichelt.at/at/de/shop/suche/RAD%20FC%20100%2F25) |
| M2 (Schutz) | Reichelt | Rückstellende Sicherung, Haltestrom 0,5 A, für Pad 2 | PFRA 050 | 0,39 € | 2 | ab Lager | [Suche](https://www.reichelt.at/at/de/shop/suche/PFRA%20050) |

**Regler bei Amazon (Variante B, statt COM-15208):**

| Messung | Lieferant | Artikel | ASIN | Stückpreis | Menge | Verkäufer / Versand | Link |
|---|---|---|---|---|---|---|---|
| M2 | Amazon | TPS63020 Buck-Boost-Modul, 3,3 V wählbar, Eingang 1,8–5,5 V | B0GY453813 | 7,37 € | 1 | Verkäufer offen (Marke Septoolshop); Lagerstand „In stock“, Lieferzeit nicht lesbar | [Amazon](https://www.amazon.de/Einstellbares-Buck-Boost-Konverter-Modul-automatischer-Gleichstrom-Spannungsregler-Alkaline-NiCd-NiMH-Lithium-Batterie/dp/B0GY453813) |

- Besser für M2: M2 prüft, ob Pad 2 über 3,0 V bleibt. Ein Modul, das erst ab 3 V arbeitet (COM-15208), kann dabei
  selbst aussteigen. Beim Kauf die 3,3-V-Ausführung prüfen (Wahl im Angebot oder Lötbrücke). Vor dem Anschließen die Ausgangsspannung mit dem Multimeter prüfen.

- **Regler:** `m2.md` nennt „Step-down“. Am Pad 2 liegen aber nur 3,0 bis 4,2 V an, darum ein Buck-Boost.
  Ein Step-down kann aus 3,0 V keine 3,3 V machen. 3,0 V ist die untere Grenze
  des COM-15208. Sein Eigenverbrauch ist nicht der des späteren Geräts, in M3 getrennt betrachten.
- **Sicherung und 1 kΩ** standen nicht in der Teilewunschliste. Sie kommen aus der Hardware-Prüfung H1 (Schutz am
  Akku-Abgriff, HW7) und kosten unter 1 €.
- Widerstände vielleicht schon im Sortiment S93 aus Charge 1 (dessen Werte sind nicht angegeben). Dann weglassen.
- SOT-23-Adapter: siehe Teil 6. Mehr braucht es nicht, alle anderen Teile sind zum Stecken.

## Variante C: nur Kleinteile (eine Bestellung bei Reichelt)

Ohne PPK2, USB-Tester und fertigen Regler. Das Multimeter ist vorhanden.

**Was dann nicht oder nur grob geht:**
- M3 (Ruhestrom) nur grob: Multimeter im mA-Bereich mit 1000-µF-Elko dahinter (`m3.md`). PPK2 nur nachkaufen, wenn der
  Wert über 2 mA liegt oder die Ablesungen stark springen. Die 3,3-V-Quelle für den Wächter fehlt in C (siehe C2).
- M2 erst, wenn ein Regler auf 3,3 V da ist.
- Ströme im µA-Bereich bei M6, M7, M8 nur so genau, wie es das Multimeter kann.
- M9 nur die Zeitmessung.
- M7 braucht trotzdem eine eigene 3,3-V-Quelle für den ESP32, weil VBUS offen ist (`m7.md`).

**Elko für M3:**

| Messung | Teil | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|
| M3 | Panasonic-Elko radial, 1000 µF, 16 V, Low ESR, RM 5,0 | RAD FC 1.000/16 | 0,79 € | 2 | ab Lager, 2–3 Werktage | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/elko_radial_1_0_mf_16_v_105_c_low_esr_aec-q200-84695) |

Aus Charge 1 gibt es schon 2 × 1000 µF 25 V (RAD FC 1.000/25, als Puffer am Verstärker gekauft). Sind die noch frei,
kann man die neuen weglassen.

**Ersatz für die drei Chips** (Reichelt führt DRV5032, 74AHCT157 und TPS22918 nicht):

| Messung | Statt | Ersatz | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M6 | DRV5032FC und FB | Infineon TLE4913, Hall, omnipolar, Open-Drain, 4 µA, **SC59 (SMD)** | TLE4913HTSA1 | 0,80 € | 3 | ab Lager | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/lowpower_hall_open-drain_2_4-5_5v_-40_85_c_sc59-428357) |
| M8 | 74AHCT157 | **SN74AHCT125N aus Charge 1** | – | 0 € | 1 | laut Charge 1 Reserve, bitte prüfen | – |
| M8 | TPS22918 | P-Kanal-MOSFET IRLML 6401, SOT-23 | IRLML 6401 | 0,85 € | 2 | ab Lager | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/mosfet_p-ch_-12v_-4_3a_0_05r_sot-23-108742) |
| M8 | dazu | NPN-Transistor BC 547C, TO-92 | BC 547C DIO | 0,03 € | 5 | ab Lager | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/bipolartransistor_npn_45v_0_1a_0_5w_to-92-219131) |
| M6, M8 | Adapter | SOT23-6 auf 2,54 mm, **6 statt 3 Stück** | RE 910 | 2,27 € | 6 | ab 16.12. | [Reichelt](https://www.reichelt.at/at/de/shop/produkt/adapter_sot23-6_1_00_mm_pitch_rm_2_54_mm-167707) |

**Abweichungen:**
- **TLE4913:** SMD statt TO-92, braucht Löten auf den Adapter (drei Beine auf die Felder 1, 3 und 5; dass das beim
  RE 910 passt, ist nicht geprüft). 4 µA liegt unter den 5 µA aus `m6.md` (der Shop sagt nicht, ob typisch oder
  höchstens), nicht unter 1 µA aus dem Entwurf. Schaltpunkt laut Shop ±5 mT, also eher unempfindlicher als FC.
  Ob der Ausgang bei Magnet auf tief geht, vor M6 mit `pins` prüfen.
- **Honeywell SM353LT nicht genommen** (bei Reichelt, unter 1 µA): kein Hall-Schalter, sondern magnetoresistiv. Er
  misst das Feld **parallel** zum Chip, der DRV5032 senkrecht dazu. Er müsste anders eingebaut werden, das Ergebnis
  von M6 wäre nicht übertragbar.
- **74AHCT125 statt 157** (Schaltung ist mein Vorschlag, nicht geprüft): Der Entwurf (3.4) lässt den Chip zu, mit
  Inverter (BC 547C, 10 kΩ an Basis und nach 5 V).
  Gatter 1 und 2 (ESP32) am invertierten GPIO 4, Gatter 3 und 4 (Pi) direkt an GPIO 4. Ohne Pi Gatter 3 und 4
  abschalten (/OE an 5 V), dann ist „neutral“ hochohmig wie in `m8.md`. Ist kein Chip mehr übrig:
  74HCT 125 bei Reichelt, 0,96 €, begrenzte Stückzahl ([Reichelt](https://www.reichelt.at/at/de/shop/produkt/vierfach-bus-puffergate_3-status-ausgaengen_4_5_5_5_v_dil--3314)).
- **MOSFET statt TPS22918** (Schaltung ist mein Vorschlag, nicht geprüft): Aufbau: GPIO 21 über 10 kΩ an die Basis, Kollektor ans Gate, 100 kΩ vom Gate nach
  5 V, Source an 5 V, Drain an den Ring. Hoch = an, wie in der Messfirmware. **Es ist nicht das Teil aus dem
  Entwurf (5.5):** kein Sanftanlauf, keine Entladung des Ausgangs. Der gemessene Ringstrom gilt nur für diesen
  Aufbau. Datenblatt nicht geprüft.

**Summe Variante C**

| Posten | € (mit MwSt.) |
|---|---|
| 3 × AQY212EH, 2 × DEBO USB-A M, 2 × DEBO USB-A F, 1 × Stiftleiste | 12,26 |
| Widerstände, Kondensatoren, 2 × PFRA 050 | 5,33 |
| 3 × TLE4913 | 2,40 |
| 2 × IRLML 6401, 5 × BC 547C | 1,85 |
| 6 × RE 910 | 13,62 |
| 2 × Elko RAD FC 1.000/16 | 1,58 |
| Versand | 6,95 |
| **Summe** | **43,99** |

## Variante C2: Originalchips und Regler (gewählt, Tobias 13.12.)

M6 und M8 Teil 2 sollen die Teile aus dem Entwurf prüfen. Mit den Ersatzteilen aus C (TLE4913, MOSFET, 74AHCT125)
ist das Ergebnis nicht übertragbar. C2 kauft deshalb die Originalchips, ohne die Ersatzteile und ohne den Inverter,
und dazu die 3,3-V-Quelle aus Pad 2 (M2, M3, M7). Die Zeilen mit Nummern und Links stehen oben in den Teilen 3, 5,
6 und 8.

| Lieferant | Posten | € (mit MwSt.) |
|---|---|---|
| Reichelt | 3 × AQY212EH, 1 × Stiftleiste (USB-Boards entfallen, siehe unten) | 6,81 |
| Reichelt | Widerstände, Kondensatoren, 2 × PFRA 050 | 5,33 |
| Reichelt | 3 × RE 910 (Adapter für den TPS22918) | 6,81 |
| Reichelt | 2 × Elko RAD FC 1.000/16 | 1,58 |
| Reichelt | Versand | 6,95 |
| DigiKey | 3 × SN74AHCT157N, 3 × TPS22918DBVR | 5,65 |
| DigiKey | 3 × DRV5032FCLPG, 2 × DRV5032FBLPG (TO-92, kein Adapter) | 2,93 |
| DigiKey | 1 × SparkFun COM-15208 (Regler) | 15,86 |
| DigiKey | Versand | 25,00 |
| | **Summe** (Reichelt 27,48, DigiKey 49,44) | **76,92** |

Kommen Chips und Regler erst später zusammen mit dem PPK2, ist der DigiKey-Versand frei.

**Warenkörbe 13.12.** (mit Tobias im Browser gefüllt, nicht bestellt):
- **DigiKey** (Tobias' Chrome): 3 × SN74AHCT157N, 3 × TPS22918DBVR (Cut Tape), 3 × DRV5032FCLPG, 2 × DRV5032FBLPG,
  1 × SparkFun 15208. 20,37 € ohne MwSt., Versand 25 €. Alles sofort lieferbar. DigiKey zeigt im Warenkorb Preise
  ohne MwSt.
- **Reichelt** (eingebauter Browser): alle Kleinteile wie oben, 12,59 € plus 6,95 € Versand.
  - **RE 910** ist erst ab 16.12. bestellbar (kein Warenkorb-Knopf). Ersatz gibt es weder bei Reichelt noch bei
    DigiKey (Adafruit 1230 dort erst 2027).
  - **DEBO USB-A M** ist ausverkauft. **M7 läuft deshalb mit einem aufgeschnittenen USB-Kabel** (Tobias 13.12.):
    rote Ader (5 V) getrennt und isoliert, grüne Ader (D+) aufgetrennt für das Multimeter, weiß (D−) und schwarz
    (Masse) durch. Die Boards DEBO USB-A M und F entfallen. Der PortaPow-Blocker reicht nicht, weil an D+ kein
    Messpunkt ist.

**Mouser-Warenkorb 14.12.** (Tobias' Chrome, gleiche Teile wie DigiKey, nicht bestellt): 3 × 595-SN74AHCT157N,
3 × 595-TPS22918DBVR (Cut-Tape), 3 × 595-DRV5032FCLPG, 2 × 595-DRV5032FBLPG, 1 × 474-COM-15208. Ware 19,42 €
(ohne MwSt.), alles „Versand sofort“. Versand: billigste Art mit Verzollung durch Mouser (DDP) ist FedEx Express
für 25 €; die übrigen Arten kosten 40 € oder laufen als Unfrei-Versand auf Kosten des Empfängers. Eine Option für 8 € gab es nicht.
Versandfrei erst ab 75 €. Mouser antwortet nur in Tobias' Chrome, nicht der automatischen Abfrage.
**Alles bei Mouser (Tobias 14.12.):** Der Reichelt-Korb wird nicht bestellt. Seine Teile liegen jetzt auch im
Mouser-Korb, damit kommt alles in einer Sendung und ohne Warten auf den RE 910. Gegenstücke:
3 × 769-AQY212EH; 3 × 474-BOB-00717 (SparkFun SOT23-auf-DIP, statt RE 910; beim Auspacken prüfen, dass er 6 Felder
hat); 1 × 710-61304011121 (Würth, Stiftleiste 1×40); je 10 × Yageo MFR-25FBF52 100K, 150K, 330R, 10K, 1K (0,25 W,
1 %); 5 × 80-C320C103K5R (10 nF); 5 × 80-C320C104K5R (100 nF, RM 2,54 statt 5); 2 × 667-EEU-FC1C102 (1000 µF 16 V);
3 × 667-EEU-FR1H101 (100 µF **50 V** low ESR, RM 3,5; 25-V-Ausführung nicht lagernd); 2 × 650-RXEF050 (PTC 0,5 A).
Ganzer Korb: 18 Zeilen, Ware 41,67 € (vermutlich ohne MwSt.), Versand 25 €, zusammen 66,67 €. Alles „Versand sofort“.
Zum Vergleich Reichelt und Mouser getrennt: etwa 80 € mit MwSt., also gleich viel, aber zwei Sendungen.

**Charge 2 mit in den Mouser-Korb (Tobias 14.12.: „möglichst alles für beide Boxen“):** Abgleich der Stückliste
mit Charge 1 durch einen Agenten. Dazu gelegt, was sicher nötig ist und nicht von Messungen oder CAD abhängt:
3 × 485-6250 (Adafruit PCM5102 I²S-DAC, B-022); 3 × 490-SJ1-3525NG-GR (Klinke 3,5 mm stereo, THT, 2 Schaltkontakte,
B-023); 5 × 512-2N7000D26Z (N-FET für SD_MODE, Variante „ein Kontakt plus N-FET“ aus Review H9); 3 × 358-SC0754
(Raspberry Pi 15 W USB-C Netzteil EU, schwarz, für die Sockel, B-030). Korb jetzt 22 Zeilen, Ware 81,43 € (vermutlich
ohne MwSt.), **Versand 0 €**.
Nicht bei Mouser oder nicht lagernd: Pi 3 A+ (Reserve), PN5180, ESP32-S3 SuperMini, Neodym-Magnete, NTAG215-Karten,
LED-Ring COM-14966 (Lager 0, die 2 aus Charge 1 kommen als Nachlieferung, B-021). Bewusst nicht im Korb: Teile der
Wächter-Elektronik für die Boxen (Platine wird bestückt geliefert, B-031/B-032), Gehäuse und Akustik (nach CAD),
USB-C-Bodenbuchse (Muster, B-028), gewinkeltes USB-C-Kabel (B-029, Richtung nach CAD).

**Abgleich mit der gemeinsamen Teileliste (14.12.):** Pi 3 A+, PN5180, ESP32-S3 und PiSugar sind je 2 × da (dazu
Pi 3 B+ als Notnagel), also keine Reserve nötig. Die LED-Ringe sind bestellt und kommen nach (Tobias). **SN74AHCT157N
aus dem Korb genommen:** Er kann seine Ausgänge nicht hochohmig schalten, M8 „neutral“ verlangt das. M8 nimmt einen der
2 freien SN74AHCT125N aus Charge 1, den Inverter für /OE macht ein 2N7000 mit 10 kΩ (beides im Korb). Korb jetzt
21 Zeilen, Ware 78,63 €, Versand weiter 0 €. Das dritte Netzteil bleibt drin: ohne es fiele der Korb unter 75 €.

**Verbrauch und Knopf mit in den Mouser-Korb (Tobias 14.12.):** microSD sind verbaut (2 da); Lötzinn hat Tobias.
Dazu gelegt: 3 × 179-SAK-014 (Same Sky Alu-Knopf 17 × 20 mm, 6 mm D-Achse, B-036; im CAD auf den KY-040 prüfen);
1 × 485-4559 (Schrumpfschlauch-Set, 280 Stück); 1 × 910-CQ4LF (Chip Quik Flussmittelstift, No-Clean);
1 × 485-571 (Adafruit Perma-Proto halbe Größe, 3 Stück). Korb damals 25 Zeilen, Ware 116,25 €, Versand 0 €.
**Nicht bei Mouser sinnvoll:** Litze rot/schwarz (nur 30-m-Rollen ab 53 €, Adafruit-Silikonlitze rot/schwarz
nicht lagernd), 2K-Epoxid (keines gefunden), Neodym-Magnete (keine). Diese drei bestellt Tobias zusammen bei Amazon
(B-025, B-035).

**Nach E13 und E14 (Tobias 14.12.):** Dazu gelegt: 2 × 650-RHEF100 (Littelfuse PTC 1,0 A Halt, bedrahtet, höchstens
0,43 Ω, 0,53 €), wie F1 auf der Platine. Heraus: 2 × 650-RXEF050 (PTC 0,5 A; zu nah am Strom des Wächters, mehr Abfall).
Das TI-Testboard 595-TPS63802EVM (62,22 €) lag kurz im Korb und ist wieder heraus (Tobias 14.12.: zu teuer). M2 fragt nach
Pad 2, nicht nach dem Regler; dafür reicht der COM-15208. Den TPS63802 prüfen wir an der ersten Platine.
Korb jetzt 25 Zeilen, Ware 109,44 € (vermutlich ohne MwSt.), Versand 0 €.
Netzteile: im Korb nur **2 × 358-SC0754**; ein drittes als Reserve ist unnötig (Tobias 14.12.). Der Korb bleibt sonst
so (Tobias 14.12.: keine weiteren Einsparungen, Reserven bleiben).

Amazon (14.12., Tobias' Bildschirmfotos): TPS63020-Modul B0GY453813 „Derzeit nicht verfügbar“; das andere Angebot „2 Stück
TPS63020, 3,3 V“ liefert nicht nach Österreich; die übrigen Treffer sind Nachbauten (XL63020), nur 5 V, nur Boost
oder erst im Jänner da. Darum bleibt der COM-15208 im Mouser-Korb (Grenze ab 3,0 V, siehe „Regler“ unten).
Auch geprüft (14.12.): Conrad hat nur den SN74HCT157N, sonst keines der Teile; Semaf (Wien) keines.

**Lieferzeit:** Reichelt 2–3 Werktage, der RE 910 erst ab 16.12. DigiKey: laut Lieferseite kommen die meisten Pakete
nach Österreich innerhalb von 48 Stunden an; die Zollabfertigung kann das verlängern.

**Regler:** Die Reichelt-Suche fand keinen fertigen Buck-Boost, der bei 3,0 V Eingang noch 3,3 V liefert (der DEBO
BUCKBOOST02 beginnt bei 5 V).
- Der COM-15208 arbeitet erst ab 3,0 V. Bei M2 (bleibt Pad 2 über 3,0 V?) kann er selbst aussteigen. Dass er dort
  200 mA liefert, ist nicht am Datenblatt geprüft.
- Besser wäre der Pololu S7V8F3 (ab 2,7 V). Bei DigiKey ist er aber ein „Marketplace“-Artikel (2183-2122-ND) mit
  eigenem Versand. Bei TME gibt es ihn offenbar (POLOLU-2122, siehe unten).

**Ist das der billigste Weg?** Es ist der billigste, bei dem alle drei Chips mit Nummer und Lagerstand belegt sind.
Nicht zu beziffern waren:
- **TME:** Versand nur 7,08 € (Landweg, 2–4 Arbeitstage). Den Regler zeigt ein Suchtreffer, die drei Chips ließen sich
  nicht finden. **Bitte von Hand nachsehen:** DRV5032FCLPG, DRV5032FBLPG, SN74AHCT157N, TPS22918DBVR, POLOLU-2122.
  Hat TME alles, spart das allein beim Versand etwa 18 €. Ob TME an Privatleute verkauft, stand nicht auf der Seite.
- **Mouser:** versandfrei meist erst ab 50 €, der Betrag darunter war nicht zu finden.
- **TI.com:** Versandkosten nach Österreich erst an der Kasse sichtbar.
- **LCSC:** Versandkosten nach Österreich nicht gefunden; seit Juli dazu EU-Pauschalzoll.
- **AliExpress:** Lieferzeit etwa 1 bis 7 Wochen (Angaben Dritter). TI warnt vor Fälschungen aus Marktplätzen, für eine
  Messung am Originalteil ungeeignet.

## Zusammenfassung je Lieferant

### Reichelt.at

Die Tabelle gilt für **Variante A**. Variante B ohne den UM120.

| Posten | € (mit MwSt.) |
|---|---|
| 3 × AQY212EH | 6,06 |
| 2 × DEBO USB-A M, 2 × DEBO USB-A F | 5,44 |
| 3 × RE 910, 1 × Stiftleiste | 7,57 |
| Widerstände (5 Werte je 10) | 3,05 |
| Kondensatoren (5 × 10 nF, 5 × 100 nF, 3 × 100 µF) | 1,50 |
| 2 × PFRA 050 | 0,78 |
| 1 × JOY-IT UM120 | 60,50 |
| **Waren** | **84,90** |
| Versand nach Österreich (DPD bis 10 kg) | 6,95 |
| **Summe** | **91,85** (ohne UM120: 31,35) |

### DigiKey AT

| Posten | € (mit MwSt.) |
|---|---|
| 1 × nRF-PPK2 | 118,32 |
| 3 × SN74AHCT157N, 3 × TPS22918DBVR | 5,65 |
| 3 × DRV5032FCLPG, 2 × DRV5032FBLPG | 2,93 |
| 1 × COM-15208 (nur Variante A) | 15,86 |
| **Summe Variante A** | **ca. 142,76** (Variante B ohne COM-15208: 126,90) |
| Versand nach Österreich | frei ab 75 €, sonst 25 € (laut DigiKey-Lieferseite) |

### Amazon.de (nur Variante B)

| Posten | € |
|---|---|
| FNIRSI FNB58 | 75,99 |
| PortaPow USB Power Blocker | 5,49 |
| TPS63020-Modul | 7,37 |
| **Waren** | **88,85** |
| Versand nach Österreich | frei ab 39 € (Zeitungsbericht); bei Marktplatzhändlern eventuell eigene Versandkosten |
| Paketabgabe Österreich (laut Medien seit 1.10.2026) | 2,40 je Bestellung |
| **Summe** | **ca. 91** |

### Gesamt

| Lieferant | Variante A (Reserve) | Variante B (Reserve) | Variante C (Reserve) | Variante C2 (gewählt) |
|---|---|---|---|---|
| Reichelt | 92 | 31 (ohne UM120) | 44 | 33 |
| DigiKey | 143 | 127 (ohne COM-15208) | – | 49 (mit Versand) |
| Amazon | – | 91 | – | – |
| **Summe ca. €** | **235** | **250** | **44** | **82** |

Mit UT658DUAL (Berrybase) statt UM120 kostet Variante A etwa 188 € plus Berrybase-Versand.

## Was unsicher ist

- **Mouser 485-5048** (PPK2 von Adafruit): „Mouser verkauft dieses Produkt nicht in Ihre Region“ und „Beschränkte
  Verfügbarkeit“ (Tobias auf mouser.at, 12.12.). Nicht nach Österreich lieferbar.
- **Übrige Mouser-Nummern** (nur Ausweich): 949-NRF-PPK2, 595-SN74AHCT157N, 595-TPS22918DBVR, 595-DRV5032FCLPG,
  595-DRV5032FBLPG, 474-COM-15208. **Ob Mouser sie nach Österreich verkauft, ist nicht geprüft**; bitte vor einer
  Mouser-Bestellung je Teil nachsehen. TI-, SparkFun- und Adafruit-Teile aus Charge 1 hat Mouser geliefert.
- **DigiKey:** Ob Zoll und Einfuhr im angezeigten Preis schon enthalten sind (Versand aus den USA) und ob Privatleute
  ohne Weiteres bestellen können, ist nicht geprüft. Im Warenkorb darf nichts als „Marketplace“ stehen (eigener
  Versand). Beim COM-15208 ist offen, ob der gelesene Preis netto ist (hier als netto gerechnet).
- **DigiKey-Versand und Abgaben (vor allem C2):** Lieferseite und Startseite von DigiKey AT nennen 25 € unter 75 €,
  Suchtreffer auf andere DigiKey-Seiten 18 € unter 50 € (dann C2 etwa 75 €). Es gilt die Kasse. Seit 1.7.2026 gibt es
  3 € EU-Pauschalzoll je Ware (BMF), seit 1.10. eine Paketabgabe bei großen Händlern. Ob DigiKey das im Preis
  trägt, ist offen.
- **PPK2:** ob die App den Mittelwert über 1 h bildet (M3), steht nicht auf den gelesenen Nordic-Seiten.
- **SparkFun COM-15208:** Eingang 3–16 V und „3,3 V per Schalter“ nur aus einer Zusammenfassung der Herstellerseite;
  DigiKey nennt beides nicht. Ob Stiftleisten dabei sind, ist offen.
- **USB-A-Platinen:** Herausgeführt sind GND, D+, D−, VUSB. Das Rastermaß der Pins steht nicht auf den Seiten;
  für M7 notfalls Drähte direkt anlöten.
- **UM120:** Mac-Tauglichkeit der Software offen.
- **Amazon:** Preise, Verkäufer, Versand und technische Angaben nur aus Suchtreffern; die Seiten selbst nicht gelesen.
- **Variante C:** Angaben zum TLE4913 und zum IRLML 6401 nur von den Shopseiten, die Datenblätter waren nicht
  lesbar. Der SM353LT-Hinweis (Feld parallel zum Chip) stammt aus Suchtreffern zum Honeywell-Datenblatt. Ob TME oder Amazon den
  TPS22918 billiger liefern, ließ sich nicht klären (kein Angebot oder keine Versandkosten gefunden).
- **AQY212EH:** LED- und Sperrstrom nicht am Datenblatt selbst geprüft. M1 zeigt es.
- **Reichelt:** Lagerstände vom 12.12.; der RE 910 kommt erst ab 16.12.

## Außerdem nötig (vorausgesetzt, nicht auf der Liste)

Multimeter, Lötkolben mit feiner Spitze, Jumperkabel und Steckbrett (seit Charge 1 da), ein Micro-USB-Datenkabel
für den PPK2, ein USB-A-auf-USB-C-Datenkabel für den ESP32.
