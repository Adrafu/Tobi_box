# Schaltplan Träger-Platine: Entscheidungen zu Rev. 0 (14.12.)

Grundlage: `design_draft.md` Rev. 0, Abschnitt 9.2. Tobias hat am 14.12. alle Vorschläge der Projektleitung angenommen
(„Ja, alles wie von dir vorgeschlagen“).

| # | Frage (9.2) | Entscheidung |
|---|---|---|
| E1 | Wie sitzt der ESP32 auf der Platine? (SuperMini hat zu wenige Randpins, 5.2) | **ESP32-S3 als Modul direkt auf der Träger-Platine** (WROOM- oder MINI-Klasse), vom Hersteller bestückt. Keine Steck-SuperMini. Gleicher Chip, gleiche Firmware; alle Pins, EN und USB frei, keine Power-LED, kein fremder Regler. Die Messungen M0 bis M8 laufen weiter an der SuperMini. Zu prüfen in Rev. 1: Bestückung bei JLCPCB, Programmierweg (USB oder Pads), Ruhestrom des Moduls, Antennenfreiraum. |
| E2 | Werkzeug und Hersteller | **KiCad, JLCPCB mit Bestückung**, Teile möglichst aus dem LCSC-Bestand. |
| E3 | Kopfhörer-Schaltung | **Eigene kleine Platine** an der Buchse (Vorschlag Abschnitt 8). |
| E4 | Hauptknopf | **Weg B bestätigt:** parallel zu BTN, ESP32 liest ihn als Weckquelle. |
| E5 | `pin_haupt` | **GPIO 25** statt 26 (26 bleibt für die Kopfhörer-Meldung). |
| E6 | TVS und 10 kΩ am Ladeeingang (K9) | **Auf der Buchsen-Platine**; unbestückte Plätze auf der Träger-Platine als Rückfall. |
| E7 | Sicherung am Pad oder auf der Platine | Kein Vorschlag in Rev. 0; bleibt offen bis zum CAD (Kabellänge zu Pad 2, B-113). |

## Entscheidungen zu Rev. 1 (14.12.)

Tobias hat alle Vorschläge zu Abschnitt 9.2 von Rev. 1 angenommen („Ja, alle so“).

| # | Frage | Entscheidung |
|---|---|---|
| E8 | Modul und Flash | **ESP32-S3-WROOM-1-N8** (LCSC C2913198), 8 MB Flash, kein PSRAM. |
| E9 | USB-C-Buchse mit offenem VBUS-Pin | **Ja.** Programmier- und Pi-Verbindung über ein normales Kabel; die Wächter-Schiene kommt immer vom Akku. |
| E10 | Boot und Reset | **SMD-Taster auf der Platine**, dazu Notweg-Pads UART0 (DNP). |
| E11 | Pi hält GPIO 0 (Download-Modus) | **Nur unbestückter Platz** (Transistor und Pi-Leitung DNP). Nützlich für ein späteres Leser-Update ohne Öffnen; heute nicht Teil des Box-Updates. |
| E12 | Regler U3: 0,5 A oder Bedarf | **Nach M2/M3 entscheiden.** Bis dahin Footprint für die größere Bauform vorsehen. |

Folgen: Rev. 1 des Entwurfs (Pinplan neu mit dem Modul, Block ESP32 mit Programmierweg und Boot, Notplan R entfällt).
Die Dokumente mit dem alten Stand (Ein/Aus 5.5/5.6, `m8.md`, Stückliste GPIO 7/8/9, Beispielkonfiguration `pin_haupt`,
`probe_pins.h`) werden im Resolve nach dem Goldfisch-Review nachgezogen.

## Entscheidungen zu Rev. 2 (14.12.)

Tobias hat beide Vorschläge zu Abschnitt 9.2 von Rev. 2 angenommen („Ja, beide so“).

| # | Frage | Entscheidung |
|---|---|---|
| E13 | Regler: Grenze 0,5 A auch für den TPS63900 (Datenblatt 0,4 A)? | **Regel bleibt: kein Regler unter 0,5 A.** Standard ist der **TPS63802** (Buck-Boost, 2 A), Alternative TLV757P (1 A). Der TPS63900 fällt weg; seine 16 µA Ersparnis sind klein gegen etwa 300 µA des PN5180 im LPCD. Die Wahl zwischen TPS63802 und TLV757P fällt weiter nach M2/M3 (E12). |
| E14 | E7: Sicherung F1 auf der Platine oder am Pad? | **Auf der Platine** (SMD, bestückt). Die Litze von Pad 2 zur Platine ist **höchstens 5 cm** lang und zugentlastet. Wert 1,0 A (Variante B) oder 1,5 A (Variante A). E7 ist damit entschieden. |

Folgen: Entwurf 9.2 ohne offene Frage. Das Tor L0 (Mechanik) muss die 5 cm von Pad 2 zur Platine einhalten.
