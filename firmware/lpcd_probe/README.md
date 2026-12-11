# lpcd_probe: Messfirmware für die Breadboard-Messungen

Kleine eigene Firmware (ESP32-S3 SuperMini + PN5180), nur zum Messen (Karte B-073,
Messliste M0 bis M15 in `docs/egm/ein-aus/design_draft.md` 10.3). Sie gehört nicht ins
Gerät. `firmware/tobibox-reader/` bleibt unverändert; nach den Messungen wird dieser
Leser wieder geflasht.

- Bauen: `~/.platformio/penv/bin/pio run -d firmware/lpcd_probe` (keine `config.h`
  nötig; Pins in `include/probe_pins.h`, jeder Pin per `-D` überschreibbar).
- Flashen: `~/.platformio/penv/bin/pio run -d firmware/lpcd_probe -t upload`.
- Protokoll mitschreiben: `~/.platformio/penv/bin/python firmware/lpcd_probe/tools/mitschreiben.py M0`
  (Zeitstempel, Datei unter `~/Tobi_box_messungen/`, Befehle tippen; verbindet sich nach dem Tiefschlaf neu).
  Alternativ `pio device monitor` (mit `-f time -f log2file`).
- Befehle: `hilfe`. Ausgabe: Zeilen `SCHLUESSEL;wert;...` (Semikolon) und `# Text`. Eigenes
  Format, nicht reader-v1.
- Messanleitungen je Messung: `docs/betrieb/messungen/`.

Gebaut, nicht geflasht, nichts am Gerät geprüft (Stand der Karte B-073).

## Was die Firmware kann

| Befehl | Messung | Zweck |
|---|---|---|
| `info`, `reg`, `set`, `wiederherstellen` | alle | PN5180-Versionen (LPCD braucht Firmware 4.0 oder neuer), LPCD-Werte, Register, Schwellen ändern. EEPROM wird nur bei Abweichung beschrieben, Originalwerte merkt die Firmware beim ersten Start |
| `scan`, `auflege`, `feld` | M0, M2 | Trefferquote je Höhe; Auflegeversuche (10 von 10); Feld dauernd an (Last) |
| `lpcd`, `schwelle`, `schlaf`, `autostart`, `log`, `zaehler` | M3, M4, M6 | LPCD wach mit Lesung; Schwellen-Leiter; Tiefschlaf-Dauerlauf mit Ereignisliste im RTC-Speicher (IRQ per EXT1, Hall per EXT0 laut Review H8) |
| `pins` | M1, M6, M9 | Eingänge mit Zeitstempel (Zeit Strom bis 5 V, Hall-Pegel) |
| `puls`, `serie`, `kurzlang` | M1 | Pad-10-Puls über den PhotoMOS, Zeit bis VBUS hoch |
| `ring`, `neutral` | M8 | APA102-Ring über zweiten SPI-Host, PN5180 liest gleichzeitig |
| `usbpullup` | M7 | Versuch: D+-Pull-up per Register (nur wach) |

## Sicherheit am Aufbau (gilt für alle Messungen)

- **Nie** einen GPIO direkt an Pad 10 oder BAT des PiSugar legen. Pad 10 nur über den
  PhotoMOS (M1).
- **Nie** gleichzeitig ein USB-Kabel mit VBUS am ESP32 und eine externe 3,3-V-Speisung
  am 3V3-Pin (zwei Regler gegeneinander, Entwurf 5.3). Bei Messungen mit externer
  Speisung nur ein Kabel ohne VBUS-Ader oder gar kein USB; die Befehle kommen dann vorher
  per USB, der Dauerlauf läuft mit `autostart an` ohne Mac.
- Vor jeder Änderung an der Verdrahtung Strom weg. PN5180-Logik nur 3,3 V; der +5V-Pin
  darf 5 V (TVDD), aber nie 5 V an einen GPIO.
- Messung zu Ende: `wiederherstellen` (stellt die PN5180-Werte her), dann
  `firmware/tobibox-reader` wieder flashen.

## Messprotokoll (Vorlage, je Messung eine Tabelle)

```
Messung: M_  Datum:   Aufbau (Spannung am +5V / +3.3V, Kabel, Deckel ja/nein):
PN5180-Firmware:   Probe-Stand (git):   Parameter (thr/fon/cnt):
| Nr | Bedingung | Ergebnis | Notiz |
Ergebnis: bestanden / nicht bestanden (Kriterium aus 10.3 wörtlich) / offen
```

## Reihenfolge und Abhängigkeiten

1. **M0 zuerst** (`m0.md`): entscheidet Variante A oder B (TVDD).
2. M1, M2, M7, M8 (Tor T1; M2 erst nach der Variantenwahl mit der Last dieser Variante, Review H17).
3. M3, M4 (24 h), M6 (erst nach Test 5b, Review H16), M9.

| Messung | Datei | Braucht Bestelltes? |
|---|---|---|
| M0 Reichweite | `m0.md` | nein |
| M1 Pad 10 | `m1.md` | PhotoMOS (B-032, Einzelteile): **wartet auf Bestellung** |
| M2 Pad 2 unter Last | `m2.md` | nein für Spannung mit Multimeter; Strom-Spitzen mit µA-/Strommesser (B-026): teilweise **wartet auf Bestellung** |
| M3 Ruhestrom | `m3.md` | µA-Messgerät (B-026): **wartet auf Bestellung** |
| M4 LPCD durch den Deckel | `m4.md` | nein (24 h mit Akku und Dauerlauf); PN5180 mit Firmware 4.0 oder neuer |
| M6 Hall | `m6.md` | Hall-Schalter (B-032): **wartet auf Bestellung** |
| M7 USB ohne VBUS | `m7.md` | USB-Kabel ohne VBUS (B-032), µA-Messgerät (B-026): **wartet auf Bestellung** |
| M8 Ring | `m8.md` | Ring ist da (B-021: einer reicht); Weiche und Lastschalter (B-032): teilweise **wartet auf Bestellung** |
| M9 Strom, Ladegrenze | `m9.md` | USB-Tester (B-024) hilfreich: **wartet auf Bestellung** |
| M5 | gibt es in der Liste nicht (M4 springt auf M6) | |
| M10 bis M15 | nicht Teil dieser Karte | |
