# Bestellliste Messteile (M1 bis M9)

Stand 12.12.2026. Grundlage: `docs/betrieb/messungen/` (M0 bis M9), `docs/egm/ein-aus/design_draft.md` 5 und 10.3,
`docs/egm/hardware-pruefung/review.md`. Karten: B-024, B-026, B-032. Lieferung nach Österreich.
**Nichts ist bestellt und nichts liegt in einem Warenkorb.** Bestellen macht Tobias.

## Kurz

Zwei Varianten. **Tobias entscheidet.**

| Variante | Bestellungen | ca. € | Unterschied |
|---|---|---|---|
| **B (Vorschlag)** | Reichelt, Mouser, Amazon | 240 | USB-Tester FNB58 zeichnet ohne PC auf, Regler läuft bis 1,8 V herunter, M7 Enumeration ohne Löten |
| A | Reichelt, Mouser | 227 | eine Bestellung weniger, Tester UM120 (Aufzeichnung am Mac nicht belegt) |

- TME und AliExpress braucht es nicht. Berrybase nur beim billigsten USB-Tester (Teil 7).
- **Vor dem Bestellen:** Preise, Lagerstände und Verkäufer bei Mouser und Amazon prüfen (siehe „Was unsicher ist“).

## So sind die Preise zu lesen

- **Reichelt:** von den Shopseiten am 12.12., in Euro **mit** 20 % MwSt.
- **Mouser:** Mouser.at hat die automatische Abfrage nicht beantwortet. Preise und Lagerstände stammen aus
  Suchtreffern und Preisvergleichsseiten (OEMsTrade), ohne Datum. **„ca. US$“** = Währung steht dort nicht,
  sehr wahrscheinlich US-Dollar, ohne MwSt. Den PPK2-Preis in Euro zeigt ein Treffer von Mouser.fr (ohne MwSt.).
- **Amazon.de** (seit 12.12. als Lieferant dabei): hat die automatische Abfrage abgelehnt. **Alle Angaben stammen aus
  Suchtreffern**, ohne Datum. Statt Artikelnummer steht die **ASIN**. „Amazon“ oder „Marktplatz“ steht nur dort,
  wo ein Treffer es zeigt, sonst „Verkäufer offen“. Preise können für Österreich leicht abweichen.
- **Conrad:** hat die automatische Abfrage abgelehnt und ist nicht geprüft.

## Teile

### 1. µA-Messgerät (M2, M3, M6, M7, M8; B-026)

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M2, M3, M6, M7, M8 | Mouser | Nordic nRF-PPK2 Power Profiler Kit II | 949-NRF-PPK2 | 91,13 € netto (ca. US$ 97–103) | 1 | 489 Stück laut Mouser.fr-Treffer | [Mouser](https://www.mouser.fr/en/ProductDetail/Nordic-Semiconductor/nRF-PPK2?qs=hd1VzrDQEGilgnS3iQ3EVw%3D%3D) |

- Laut Nordic: 0,8 bis 5,0 V, bis 1 A, 100 000 Werte je Sekunde, die PC-App zeigt den Mittelwert (wie lang das Fenster sein kann, ist nicht belegt).
  Messkabel sind dabei, **das Micro-USB-Kabel nicht** (Datenkabel, ein vorhandenes reicht). Als Stromquelle über
  etwa 400 bis 500 mA braucht es ein zweites.
- **Nicht** in die 5-V-Zuleitung des Rings stecken, solange er leuchtet (bis 2,4 A). Bei M8 die 5-V-Quelle auf
  höchstens 5,0 V stellen. Im Akku-Zweig (M3) nur bei ausgeschaltetem Pi.
- **Amazon:** kein Angebot für den PPK2 und kein vergleichbares Messgerät gefunden (nur einfache Multimeter und
  USB-Tester, die µA nicht aufzeichnen).
- **Wenn Mouser nicht liefert:** dasselbe Gerät bei RS Components (zuletzt 99,89 € netto, Stand alt) oder TME.
  **Anderes Gerät:** Joulescope JS220 (DigiKey, etwa 840 € netto). Deutlich teurer, nur im Notfall.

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
| M6 | Mouser | TI DRV5032**FC**, omnipolar, **Open-Drain**, TO-92 | 595-DRV5032FCLPG | ca. US$ 0,42 | 3 | 1215 Stück | [Suche](https://www.mouser.at/c/?q=DRV5032FCLPG) |
| M6 (Vergleich) | Mouser | TI DRV5032**FB**, omnipolar, Push-Pull, TO-92 | 595-DRV5032FBLPG | ca. US$ 0,48 | 2 | 1459 Stück | [Suche](https://www.mouser.at/c/?q=DRV5032FBLPG) |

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
| M8 | Mouser | TI SN74AHCT157N, 4-fach 2:1, **DIP-16** | 595-SN74AHCT157N | ca. US$ 1,05 | 3 | 165 Stück | [Suche](https://www.mouser.at/c/?q=SN74AHCT157N) |

- Reichelt und Berrybase führen ihn nicht.
- Achtung: Beim Sperren (Freigabe aus) sind die Ausgänge des 157 **tief**, nicht hochohmig. Der Ring bleibt dunkel,
  `m8.md` nennt aber „hochohmig“. Beim Messen notieren.

### 6. Lastschalter TPS22918 und Adapter (M8 Teil 2)

| Messung | Lieferant | Artikel | Bestellnummer | Stückpreis | Menge | Lager / Lieferzeit | Link |
|---|---|---|---|---|---|---|---|
| M8 | Mouser | TI TPS22918DBVR, Lastschalter, SOT-23-6 | 595-TPS22918DBVR | ca. US$ 0,51 | 3 | 15137 Stück (ein anderer Treffer: nicht lagernd) | [Mouser](https://www.mouser.com/en/ProductDetail/Texas-Instruments/TPS22918DBVR?qs=f4l5qYp%2Fy%2B5F7w5ZAgmi7A%3D%3D) |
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
| M2 | Mouser | SparkFun Buck-Boost Converter (TPS63070), 3,3 V per Schalter, Eingang 3–16 V | 474-COM-15208 | ca. US$ 14,39 | 1 | 55 Stück | [Suche](https://www.mouser.at/c/?q=COM-15208) · [SparkFun](https://www.sparkfun.com/products/15208) |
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

## Zusammenfassung je Lieferant

### Reichelt.at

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

### Mouser.at

| Posten | netto |
|---|---|
| 1 × nRF-PPK2 | 91,13 € |
| 3 × SN74AHCT157N, 3 × TPS22918DBVR | ca. US$ 4,68 |
| 3 × DRV5032FCLPG, 2 × DRV5032FBLPG | ca. US$ 2,22 |
| 1 × COM-15208 | ca. US$ 14,39 |
| **Summe** | **ca. 110 € netto, ca. 133 bis 135 € mit 20 % MwSt.** |
| Versand | frei ab 75 € Warenwert, sonst 25 € (Stand Charge 1, 25.11.) |

Die Tabellen oben gelten für **Variante A**.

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

| Lieferant | Variante A | Variante B |
|---|---|---|
| Reichelt | 92 | 31 (ohne UM120) |
| Mouser | 135 | 117 (ohne COM-15208) |
| Amazon | – | 91 |
| **Summe ca. €** | **227** | **240** |

Mit UT658DUAL (Berrybase) statt UM120 kostet Variante A etwa 180 € plus Berrybase-Versand.

## Was unsicher ist

- **Mouser:** alle Nummern, Preise und Lagerstände stammen nicht von Mouser.at selbst. Die Dollar-Beträge sind
  grob in Euro gerechnet. Im Warenkorb prüfen, ob Nummer und Gehäuse stimmen (TO-92 = `LPG`, DIP = `N`).
- **Mouser-Versandgrenze:** von der Bestellung am 25.11. übernommen, nicht neu geprüft.
- **PPK2:** ob die App den Mittelwert über 1 h bildet (M3), steht nicht auf den gelesenen Nordic-Seiten.
- **SparkFun COM-15208:** Eingang 3–16 V und „3,3 V per Schalter“ nur aus einer Zusammenfassung der Herstellerseite.
  Ob Stiftleisten dabei sind, ist offen.
- **USB-A-Platinen:** Herausgeführt sind GND, D+, D−, VUSB. Das Rastermaß der Pins steht nicht auf den Seiten;
  für M7 notfalls Drähte direkt anlöten.
- **UM120:** Mac-Tauglichkeit der Software offen.
- **Amazon:** Preise, Verkäufer, Versand und technische Angaben nur aus Suchtreffern; die Seiten selbst nicht gelesen.
- **AQY212EH:** LED- und Sperrstrom nicht am Datenblatt selbst geprüft. M1 zeigt es.
- **Reichelt:** Lagerstände vom 12.12.; der RE 910 kommt erst ab 16.12.

## Außerdem nötig (vorausgesetzt, nicht auf der Liste)

Multimeter, Lötkolben mit feiner Spitze, Jumperkabel und Steckbrett (seit Charge 1 da), ein Micro-USB-Datenkabel
für den PPK2, ein USB-A-auf-USB-C-Datenkabel für den ESP32.
