// Tobi Box – lpcd_probe: Pins. Eingecheckt (keine Geheimnisse), anders als
// tobibox-reader/include/config.h. Werte wie Pinplan in
// docs/egm/ein-aus/design_draft.md Abschnitt 5.6. Jeden Pin kann man mit
// -DPIN_xxx=nn in platformio.ini (build_flags) ueberschreiben.
// Nach dem Zaehlen der Pads an der echten SuperMini anpassen.
#pragma once

// PN5180 (wie firmware/tobibox-reader/include/config.example.h)
#ifndef PIN_SCK
#define PIN_SCK 12
#endif
#ifndef PIN_MISO
#define PIN_MISO 13
#endif
#ifndef PIN_MOSI
#define PIN_MOSI 11
#endif
#ifndef PIN_NSS
#define PIN_NSS 10
#endif
#ifndef PIN_BUSY
#define PIN_BUSY 9
#endif
#ifndef PIN_RST
#define PIN_RST 8
#endif

// Neue Drähte (Pinplan 5.6). Alle RTC-faehig (GPIO 0 bis 21).
#ifndef PIN_IRQ
#define PIN_IRQ 14        // PN5180-IRQ, aktiv hoch -> EXT1 ANY_HIGH
#endif
#ifndef PIN_STROM_IN
#define PIN_STROM_IN 15   // Teiler von der USB-C-Eingangsspannung
#endif
#ifndef PIN_HALL
#define PIN_HALL 16       // Hall-Schalter (DRV5032: Ausgang tief bei Magnet)
#endif
#ifndef PIN_VBUS
#define PIN_VBUS 17       // VBUS_SENSE (Teiler 100k/150k von den Pi-5-V)
#endif
#ifndef PIN_PAD10
#define PIN_PAD10 18      // PhotoMOS-Steuerung (hoch = Kontakt BAT-Pad10 zu), M1
#endif
#ifndef PIN_RING_FET
#define PIN_RING_FET 21   // Ring-Lastschalter (hoch = an), M8
#endif
#ifndef PIN_RING_SEL
#define PIN_RING_SEL 4    // Weiche: hoch = ESP32 treibt den Ring, M8
#endif
#ifndef PIN_RING_DATA
#define PIN_RING_DATA 1   // APA102 Daten (zweiter SPI-Host)
#endif
#ifndef PIN_RING_CLK
#define PIN_RING_CLK 2    // APA102 Takt
#endif

// Hall: aktiver Pegel (DRV5032 zieht bei Magnet nach tief) und interner Pull-up.
// Am Breadboard reicht der interne Pull-up; im Aufbau gilt ein aeusserer (Review H8).
#ifndef HALL_AKTIV
#define HALL_AKTIV 0
#endif
#ifndef HALL_PULLUP_INTERN
#define HALL_PULLUP_INTERN 1
#endif

#ifndef RING_ANZAHL
#define RING_ANZAHL 40    // APA102-LEDs im Ring (box/src/tobibox/led.py: ANZAHL)
#endif
