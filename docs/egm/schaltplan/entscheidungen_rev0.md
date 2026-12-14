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

Folgen: Rev. 1 des Entwurfs (Pinplan neu mit dem Modul, Block ESP32 mit Programmierweg und Boot, Notplan R entfällt).
Die Dokumente mit dem alten Stand (Ein/Aus 5.5/5.6, `m8.md`, Stückliste GPIO 7/8/9, Beispielkonfiguration `pin_haupt`,
`probe_pins.h`) werden im Resolve nach dem Goldfisch-Review nachgezogen.
