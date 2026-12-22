# Messungen M0 bis M9 am Breadboard (Messfirmware `lpcd_probe`)

Grundlage: `docs/egm/ein-aus/design_draft.md` Abschnitt 10.3 (Ja/Nein-Kriterien, Tor T1)
und `docs/egm/hardware-pruefung/review.md` (Ergänzungen H8, H16, H17, H19). Firmware, Befehle,
Sicherheitsregeln, Protokollvorlage: `firmware/lpcd_probe/README.md`. Karte: B-073.

Wir gehen jede Messung **gemeinsam im Chat** durch, ein Schritt nach dem anderen
(Regel in `CLAUDE.md`). Die Dateien hier sind die Grundlage dazu.

**Tor T1:** M1, M2, M7, M8 = Ja (oder der Rückfall steht), dann werden die Vertragsstellen B1 bis B15 eingefroren.
Die Tobie-Weckwege hängen an M0, M4 und M6. **M0 kommt vor allen anderen.**

| Messung | Anleitung | Stand |
|---|---|---|
| M0 Reichweite, TVDD 5 V oder 3,3 V | [m0.md](m0.md) | bereit (keine Bestellung nötig) |
| M1 Pad 10 | [m1.md](m1.md) | nach M0; Teile da (22.12., PhotoMOS AQY212EH) |
| M2 Pad 2 (BAT) unter Last | [m2.md](m2.md) | nach M0; Strom mit dem Multimeter (PPK2 B-026 aufgeschoben) |
| M3 Ruhestrom Aus | [m3.md](m3.md) | Multimeter mit Puffer-Elko (B-243), Gegenprobe über die Akku-Anzeige |
| M4 LPCD durch den Deckel | [m4.md](m4.md) | bereit, wenn PN5180-Firmware 4.0 oder neuer; 24-h-Teil mit Akku |
| M6 Hall-Schalter | [m6.md](m6.md) | Teile da (22.12.); erst nach Test 5b |
| M7 USB ohne VBUS | [m7.md](m7.md) | bereit mit aufgeschnittenem USB-Kabel (Tobias 13.12.); Strom mit dem Multimeter |
| M8 Ring, zweiter SPI-Host | [m8.md](m8.md) | Teil 1 bereit (Ring da); Teil 2: Teile da (22.12.), Lastschalter zuerst auf den Adapter löten |
| M9 Einschalten bei Strom | [m9.md](m9.md) | Zeitmessung bereit; ohne USB-Tester (B-024 aufgeschoben) |
| M5 | gibt es in der Messliste nicht | |

## Gemeinsamer Anfang

1. Mac: `~/.platformio/penv/bin/pio run -d firmware/lpcd_probe -t upload` (ESP32 per USB am Mac,
   SuperMini wie bei `tobibox-reader`).
2. Protokoll starten: `~/.platformio/penv/bin/python firmware/lpcd_probe/tools/mitschreiben.py M0`
   (Messung anpassen). Es zeigt `# lpcd_probe bereit` und die Zeile `INFO;...`.
3. `INFO;chip_antwortet=1` und die PN5180-Firmware notieren. Fehlt „chip_antwortet“: Verdrahtung
   (RST 8, BUSY 9, NSS 10, MOSI 11, SCK 12, MISO 13, wie `firmware/tobibox-reader/include/config.example.h`;
   IRQ des PN5180 an GPIO 14 ist ein **neuer Draht**).
4. Am Ende jeder Sitzung: `wiederherstellen`, dann `tobibox-reader` wieder flashen.

Ergebnisse als Tabelle in dieses Verzeichnis oder in `docs/egm/ein-aus/` (Datei `messung_mN.md`,
ohne Rohprotokoll, ohne Gerätenamen), Backlog nachziehen.
