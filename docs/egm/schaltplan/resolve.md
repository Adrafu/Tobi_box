# Schaltplan Träger-Platine: Resolve zum Goldfisch-Review (14.12.)

Grundlage: `review.md` (31 Befunde S1 bis S31 zu Rev. 1). Tobias hat am 14.12. alle Vorschläge des Reviews angenommen
(„Ja, alle annehmen“). Jeder Befund wird in Rev. 2 so umgesetzt, wie die Spalte „Vorschlag“ in `review.md` sagt.

## Was das im Kern heißt

| Befund | Schwere | Festlegung für Rev. 2 |
|---|---|---|
| S1 | hoch | Hauptknopf an GPIO 16 über **Pegelwandler** (N-FET, Pull-up an V33W) statt Teiler. |
| S2 | hoch | Kein Regler unter 0,5 A. LDO-Weg nur mit einem Typ ≥ 0,5 A; Wahl Buck-Boost oder LDO bleibt bei M2/M3 (E12). |
| S3 | hoch | Serienwiderstände (≥ 100 kΩ) vor allen Weck-Eingängen **bestückt**, Rückspeisung bei ausgeschaltetem V33W gerechnet und belegt. |
| S4, S5, S9, S31 | mittel/niedrig | USB-C 16-polig mit Daten; VBUS-Pin des ESD-Arrays festgelegt; Pi-Pull-downs bei ausgeschaltetem ESP32 bewertet; USB-Schalter-Freigabe gegen tote Versorgung geschützt. |
| S6 | mittel | Vollständige Ruhestrom-Bilanz im Zustand Aus (alle Verbraucher, Ziel wenige 10 µA). |
| S7, S8, S16 | mittel/niedrig | Hysterese und Einbruch beim Zuschalten gerechnet; Ausgangskapazität und Einschaltstrom begrenzt; F1 mit Reserve. |
| S10 | mittel | Weiche ohne Treiberkonflikt beim Umschalten (Totzeit oder getrennte Ansteuerung), Pull-downs an DI/CI. |
| S11 | mittel | Verpolschutz am BAT-Eingang, ESD an den Leitungen nach außen, kodierte Stecker. |
| S12 | mittel | Boost für TVDD A mit echter Lasttrennung im Aus. |
| S13 | mittel | Massekonzept: Last-Masse und Mess-/Wächter-Masse getrennt geführt, Sternpunkt festgelegt. |
| S26 | mittel | 3,3-V-Leitung zur Kopfhörer-Platine in Steckern und Abschnitt 6. |
| S27 | mittel | Befestigung (4 × M2,5 mit Masse-Pad), Platinenmaß-Obergrenze, Stecker an der Kante, Zugentlastung als Anforderung vor T1. |
| S17 | niedrig | Sicherungsort (E7) vor Layout-Beginn entscheiden, nicht erst nach T1. |
| S14, S15, S18 bis S24, S28 bis S30 | niedrig | Wie im Review vorgeschlagen (Strapping GPIO 3, Download-Ablauf, `STROM_IN`-Schwelle, Dioden-ODER, Logiklevel-FET, PhotoMOS-Bauform, PN5180-Kabel mit Serienwiderständen, BOM-Abgleich, Testpunkte, Antennenhinweis, Extended-Teile). |
| S25 | – | Bestätigung, keine Änderung. |

Was nicht geändert wird: die Entscheidungen E1 bis E12 (`entscheidungen_rev0.md`).

Danach: Rev. 2; nach Tor T1 Varianten streichen, zweites Goldfisch-Review, dann KiCad.
