// Lauflicht des ESP32 beim Wecken (Design 3.1, 3.2): weißer Kopf mit abklingendem
// Schweif auf dem APA102-Ring (40 LEDs). Reine Logik, keine Arduino-Typen.
// Bild und Bytes folgen box/src/tobibox/led.py (`_aufwachen`, `Ring.apa102_rahmen`),
// damit das Lauflicht beim Übergang vom ESP32 zum Pi gleich aussieht.
// Es läuft, bis der Pi übernimmt (kein Zeitlimit hier; das setzt power_fsm).
#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>

#include "power_timing.h"

namespace tobibox {

constexpr size_t RING_LEDS = 40;
constexpr size_t KOMET_LAENGE = 10;       // LEDs im Schweif
constexpr uint32_t KOMET_UMLAUF_MS = 1000;  // eine Runde (wie led.py: 1 s je Runde)
constexpr uint8_t APA102_MAX = 31;        // 5 Bit globale Helligkeit
// Größte globale Stufe unter dem Deckel: ceil(31 * 25 / 100) = 8.
constexpr uint8_t APA102_DECKEL = static_cast<uint8_t>((APA102_MAX * RING_DECKEL_PROZENT + 99) / 100);
// Startrahmen 4 Byte, je LED 4 Byte, Endrahmen RING_LEDS / 16 + 1 Byte.
constexpr size_t APA102_BYTES = 4 + 4 * RING_LEDS + (RING_LEDS / 16 + 1);

struct Rgb {
  uint8_t r = 0, g = 0, b = 0;
};
constexpr Rgb WARMWEISS{255, 200, 120};

class Lauflicht {
 public:
  // Index des Kopfes zur Zeit t_ms seit dem Start.
  static size_t kopf(uint32_t t_ms) {
    return static_cast<size_t>((static_cast<uint64_t>(t_ms) * RING_LEDS / KOMET_UMLAUF_MS) % RING_LEDS);
  }

  // Farben (ohne Helligkeit, die kommt beim Rahmen dazu).
  static void bild(uint32_t t_ms, Rgb out[RING_LEDS]) {
    for (size_t i = 0; i < RING_LEDS; ++i) out[i] = Rgb{};
    const size_t k = kopf(t_ms);
    for (size_t i = 0; i < KOMET_LAENGE; ++i) {
      const double f = 1.0 - static_cast<double>(i) / static_cast<double>(KOMET_LAENGE);
      out[(k + RING_LEDS - i) % RING_LEDS] =
          Rgb{skaliere(WARMWEISS.r, f), skaliere(WARMWEISS.g, f), skaliere(WARMWEISS.b, f)};
    }
  }

  // Bytes für den Ring. prozent wird auf den Deckel geklemmt (RING_DECKEL_PROZENT).
  // buf muss APA102_BYTES fassen; Rückgabe: geschriebene Bytes (0, wenn cap zu klein).
  static size_t apa102(const Rgb leds[RING_LEDS], float prozent, uint8_t* buf, size_t cap) {
    if (cap < APA102_BYTES) return 0;
    if (!(prozent > 0.0f)) prozent = 0.0f;
    if (prozent > RING_DECKEL_PROZENT) prozent = RING_DECKEL_PROZENT;
    const float ziel = prozent / 100.0f * APA102_MAX;
    uint8_t hell = 0;
    float skala = 0.0f;
    if (ziel > 0.0f) {
      // kleinste globale Stufe, die den Zielwert noch erreicht; den Rest übernehmen die Farbwerte
      hell = static_cast<uint8_t>(std::ceil(static_cast<double>(ziel) - 1e-6));
      if (hell < 1) hell = 1;
      if (hell > APA102_DECKEL) hell = APA102_DECKEL;
      skala = ziel / static_cast<float>(hell);
    }
    size_t n = 0;
    for (int i = 0; i < 4; ++i) buf[n++] = 0x00;
    for (size_t i = 0; i < RING_LEDS; ++i) {
      buf[n++] = static_cast<uint8_t>(0xE0 | hell);
      const uint8_t c[3] = {leds[i].b, leds[i].g, leds[i].r};
      for (uint8_t v : c) buf[n++] = (hell && v > 0) ? kanal(v, skala) : 0;
    }
    for (size_t i = 0; i < RING_LEDS / 16 + 1; ++i) buf[n++] = 0xFF;
    return n;
  }

 private:
  // Rundung wie Python round (zur geraden Zahl), damit Bild und led.py übereinstimmen.
  static uint8_t skaliere(uint8_t c, double f) { return static_cast<uint8_t>(std::nearbyint(c * f)); }
  static uint8_t kanal(uint8_t v, float skala) {
    long x = std::lround(static_cast<double>(v) * skala);  // Python rundet dies mit round(); Abweichung nur bei exakt .5
    if (x < 1) x = 1;
    if (x > 255) x = 255;
    return static_cast<uint8_t>(x);
  }
};

}  // namespace tobibox
