// Entprellung von STROM_IN (Strom am Eingang der Box) nach reader-v1, Abschnitt 10.
// Reine Logik ohne Arduino-Typen; Zeit als uint32_t in ms.
#pragma once

#include <cstdint>

#include "timing.h"

namespace tobibox {

// Der entprellte Wert ist zuerst unbekannt. Er wird bekannt (und danach geändert),
// wenn der rohe Pegel lange genug unverändert anliegt: hoch STROM_ENTPRELL_HOCH_MS,
// tief STROM_ENTPRELL_WEG_MS. Jeder Pegelwechsel startet die Zeit neu.
class StromDebouncer {
 public:
  StromDebouncer(uint32_t hoch_ms = STROM_ENTPRELL_HOCH_MS, uint32_t weg_ms = STROM_ENTPRELL_WEG_MS)
      : hoch_ms_(hoch_ms), weg_ms_(weg_ms) {}

  // Erster Messwert; der entprellte Wert bleibt unbekannt.
  void begin(bool raw, uint32_t now_ms) {
    raw_ = raw;
    since_ = now_ms;
    known_ = false;
    value_ = false;
  }

  // Neuer Messwert. true, wenn der entprellte Wert dadurch bekannt wurde oder wechselte.
  bool update(bool raw, uint32_t now_ms) {
    if (raw != raw_) {
      raw_ = raw;
      since_ = now_ms;
    }
    if (known_ && value_ == raw_) return false;
    const uint32_t need = raw_ ? hoch_ms_ : weg_ms_;
    if (static_cast<uint32_t>(now_ms - since_) < need) return false;
    value_ = raw_;
    known_ = true;
    return true;
  }

  bool known() const { return known_; }
  bool value() const { return value_; }

  // Nur für Tests: Wert als bekannt vorgeben.
  void force(bool in) {
    known_ = true;
    value_ = in;
    raw_ = in;
  }

 private:
  uint32_t hoch_ms_, weg_ms_;
  bool raw_ = false;
  uint32_t since_ = 0;
  bool known_ = false;
  bool value_ = false;
};

}  // namespace tobibox
