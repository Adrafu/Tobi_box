# Schaltplan Träger-Platine: Concepts Brief (EGM Schritt 1)

*   **Datum:** 14.12.2026
*   **Auftrag (Tobias 14.12.):** Schaltplan-Entwurf jetzt anfangen, nicht erst nach den Messungen. Sichere Teile fest
    zeichnen, offene Stellen als Varianten. Nach Tor T1 (M0 bis M8) nur noch Varianten streichen, Goldfisch-Review,
    dann bestellen (B-104, B-031). Gewinn etwa eine Woche.
*   **Backlog:** B-104 (Schaltplan und Träger-Platine), B-031 (fertigen lassen).

## 1. Problem

Die Wächter-Elektronik (ESP32-S3 SuperMini als Wächter im Tiefschlaf, PN5180, Pad-10-Schalter, Ring-Schalter, Weiche,
Teiler) läuft heute nur auf dem Steckbrett. In die Box kommt laut **HW2** eine kleine **Träger-Platine, vom Hersteller
bestückt**. Dazu die **Buchsen-Platine** im Boden (Ladestation, P-HW6). Es gibt noch keinen Schaltplan.

## 2. Was verbindlich ist

| Quelle | Inhalt für den Schaltplan |
|---|---|
| `docs/egm/hardware-pruefung/resolve.md` HW2 | Träger-Platine bestückt: Regler, Spannungswächter, Sicherung, PhotoMOS Pad 10, Lastschalter Ring, Weiche, Teiler, Steckplatz SuperMini, PN5180-Kabel |
| ebd. HW3 | **Magnet im Deckel, Hall-Schalter entfällt.** Weckt nur LPCD. Hall höchstens als unbestückte Option (siehe 4.) |
| ebd. HW5 | Hauptknopf am Pi-GPIO nur über Teiler |
| ebd. HW7 | Spannungswächter schaltet den Wächter bei ca. 3,2 bis 3,3 V ab, wieder an ab ca. 3,5 V; Sicherung am BAT-Abgriff |
| ebd. HW9 | Kopfhörer stereo; Buchse, SD_MODE, Meldung an GPIO 26 im Schaltplan lösen |
| ebd. P-HW1 | `STROM_IN`: Entladewiderstand ca. 10 kΩ und TVS an der Buchse |
| ebd. P-HW2 | Weiche aus der geschalteten Ring-Schiene versorgt, Vorgabe „Pi“, ESP32 übersteuert nur beim Lauflicht; Freigabe Ring-Schalter „ESP32 oder Pi-GPIO“ |
| ebd. P-HW4 | Verstärker, DAC und Ring sternförmig am 5-V-Ausgang des PiSugar, ein Massepunkt |
| ebd. P-HW5 | Reset-Leitung Pi → EN des ESP32 auf der Träger-Platine; Flash-Weg festschreiben |
| `docs/egm/ein-aus/design_draft.md` Abschnitt 5 | Versorgung aus BAT (5.1), USB ohne VBUS und `VBUS_SENSE` (5.2), TVDD Varianten A/B (5.3), PhotoMOS (5.4), Lastschalter (5.5), Pinplan (5.6) |
| `docs/betrieb/ring-und-hauptknopf.md`, Backlog B-065/B-095 | Ring am Pi heute über **SPI0 (GPIO 10/11)** und 74AHCT125 (11.12.). Der Pinplan im Ein/Aus-Entwurf nennt noch GPIO 23/24: im Entwurf abgleichen |
| `docs/plan/bestellliste-messteile.md` | Messteile vom 14.12. (TPS22918, AQY212EH, 74AHCT125 aus Charge 1 mit 2N7000 als Inverter, 2N7000 für SD_MODE) |

## 3. Was offen ist und an welcher Messung es hängt

| Stelle | Varianten | entscheidet |
|---|---|---|
| Regler 3,3 V aus BAT | Buck-Boost (TPS63900-Klasse) oder LDO mit kleinem Ruhestrom (TPS7A02-Klasse) | M2, M3 |
| Spannungswächter | Typ und Schwellen (3,2 bis 3,3 V aus, 3,5 V an) | M2 |
| TVDD PN5180 | B: 3,3 V fest; A: Boost auf 5 V mit Enable (GPIO 5) | M0 |
| Pad-10-Schalter | PhotoMOS-Typ (AQY212EH oder SMD-Gegenstück), Vorwiderstand, Pull | M1 |
| USB D+/D− | Brücke oder USB-Schalter (FSUSB42/TS3USB221-Klasse) | M7 |
| Weiche | 74AHCT125 mit Inverter oder anderer Baustein mit hochohmigem Ausgang | M8 |
| Ring-Schalter | TPS22918 bestätigen | M8 |
| Hall-Schalter | entfällt (HW3); höchstens unbestückter Platz, falls LPCD durch den Deckel nicht reicht | M4 |
| Kopfhörer | Buchse mit einem Kontakt plus N-FET oder zwei isolierte Kontakte; Pegel-Teiler | B-103, B-014 |
| Maße, Stecker-Lage | Platinengröße, Lochbild, Lage der Steckverbinder | CAD B-113, Ladesockel T0 |

## 4. Vorgaben der Projektleitung für den Entwurf

*   **Werkzeug:** KiCad. **Hersteller:** Vorschlag JLCPCB mit Bestückung (Teile möglichst aus dem LCSC-Bestand,
    „Basic Parts“ bevorzugt). Tobias kann das noch ändern.
*   **Erst Text, dann KiCad.** Der Entwurf ist zuerst ein Dokument (`design_draft.md`): Blockbild, Netze je Block,
    Bauteilliste mit Werten, Bauform und Varianten-Spalte (bestückt / nicht bestückt), Steckverbinder mit Pinbelegung,
    Pinplan ESP32 und Pi. KiCad-Dateien erst nach Tor T1 und Review.
*   **Varianten als Bestückungsoptionen** (DNP, Lötbrücken), wo das geht, damit eine Platine mehrere Messausgänge abdeckt.
*   **Was nicht auf die Platine kommt:** Pi, PiSugar, MAX98357A, PCM5102A-Modul, PN5180-Modul, Ring. Sie werden
    gesteckt oder verkabelt. Ob Kopfhörer-Schaltung (Klinke, N-FET) auf die Träger-Platine oder eine eigene kleine
    Platine kommt, schlägt der Entwurf vor.
*   **Nichts erfinden:** Wo ein Datenblattwert fehlt, „[zu prüfen]“ schreiben und die Quelle nennen.

## 5. Ergebnis von Schritt 2

`docs/egm/schaltplan/design_draft.md`, danach Goldfisch-Review (Bericht im selben Ordner), Resolve mit Tobias.

## 6. Offene Fragen an Tobias (ändern den Entwurf nicht grundsätzlich)

1.  KiCad und JLCPCB mit Bestückung: einverstanden?
2.  Kopfhörer-Schaltung auf die Träger-Platine oder eigene kleine Platine an der Buchse?
