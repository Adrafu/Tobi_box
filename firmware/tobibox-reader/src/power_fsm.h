// Ein/Aus-Zustandsmaschine des ESP32 (Design docs/egm/ein-aus/design_draft.md 4.1 bis 4.4).
// Reine Logik ohne Arduino-Typen; Zeit als uint32_t in ms. Die Hardware-Schicht (E2-3)
// füttert die Eingänge und führt die Aktionen aus; hier gibt es keine Pins, keine
// Zeilen des Leser-Protokolls und keinen Tiefschlaf-Aufruf.
//
// Aufruf: Ereignisse (vbus, strom, lpcd_irq, hall, lesung, ping, sleep, cfg, ring_pi)
// und regelmäßig tick(). Jeder Aufruf gibt die auszuführenden Aktionen zurück.
// Nach dem Tiefschlaf startet die Firmware neu: dann restore(Rtc) und das Weckereignis.
#pragma once

#include <cstdint>

#include "power_timing.h"

namespace tobibox {

enum class PowerState : uint8_t { Schlaf, Pruefen, Wecken, Laeuft, Abschalten, OhneHost };

// Grund des Weckens (WAKE reason=...).
enum class WeckGrund : uint8_t { Keiner, Tobie, Magnet, Strom, Extern, Reset };

// Lage der Dinge auf dem Leser (4.2): kein Tobie / Tobie mit Kennung, Magnet da / weg.
struct Lage {
  bool tobie = false;
  uint32_t kennung = 0;  // nur bei tobie; Hash oder Kürzel der UID
  bool magnet = false;
  bool operator==(const Lage& o) const {
    return tobie == o.tobie && (!tobie || kennung == o.kennung) && magnet == o.magnet;
  }
  bool operator!=(const Lage& o) const { return !(*this == o); }
};

// Eine Lesung nach LPCD-Meldung.
struct Lesung {
  enum class Art : uint8_t { Leer, Kennung, Ungueltig };
  Art art = Art::Leer;
  uint32_t kennung = 0;
  static Lesung leer() { return {Art::Leer, 0}; }
  static Lesung mit(uint32_t k) { return {Art::Kennung, k}; }
  static Lesung ungueltig() { return {Art::Ungueltig, 0}; }
};

enum class PowerFehler : uint8_t { Keiner, SleepAborted, HostTimeout, LpcdNoise, PadPulse };
enum class HallScharf : uint8_t { Unveraendert, Da, Weg };  // worauf der Hall-Pin scharf gemacht wird
enum class RingZiel : uint8_t { Unveraendert, Pi, Neutral };

// Was die Hardware-Schicht nach einem Aufruf tun soll. Standard: nichts.
struct Aktion {
  bool lauflicht_an = false;     // MOSFET an, nach 5 ms Lauflicht (H-G8)
  bool lauflicht_aus = false;    // Lauflicht beenden (nach dem laufenden Bild)
  bool ring_neutral = false;     // sofort: Weiche neutral, MOSFET aus (VBUS weg, Aus, Timeout)
  RingZiel ring = RingZiel::Unveraendert;  // Antwort auf RING_PI: Pi = Weiche auf Pi; Neutral = neutral, MOSFET nach Verzögerung aus
  bool ring_pi_ok = false;       // RING_PI_OK senden (an = ring == Pi)
  bool pad_puls = false;         // Pad 10 pulsen (Dauer und Form: Hardware, M1)
  bool lese_anfordern = false;   // PN5180 starten, eine Lesung machen, lesung() aufrufen
  bool neu_abgleichen = false;   // LPCD neu abgleichen (H-G1d)
  bool irq_loeschen = false;     // PN5180-IRQ löschen und scharf machen (4.4a)
  HallScharf hall = HallScharf::Unveraendert;
  bool tiefschlaf = false;       // jetzt in den Tiefschlaf (nach neu_abgleichen und irq_loeschen)
  bool wake_melden = false;      // WAKE reason=grund ring=ring_lauflicht senden (einmal je Wecken)
  PowerFehler fehler = PowerFehler::Keiner;
};

// Was im RTC-Speicher überlebt (4.2, 3.2).
struct Rtc {
  Lage bezug;
  bool cfg_tobie = false;
  bool hell_gueltig = false;
  uint32_t hell_ab_s = 0, hell_bis_s = 0;
};

class PowerFsm {
 public:
  // Kaltstart oder Reset (kein Tiefschlaf-Wecken). VBUS hoch: der Pi läuft schon, nie pulsen
  // (WAKE reason=reset); sonst Schlaf mit Bezug = jetzt.
  Aktion boot(bool vbus_hoch, const Lage& jetzt, uint32_t now) {
    Aktion a;
    vbus_ = vbus_hoch;
    vbus_seit_ = now;
    rtc_.bezug = jetzt;
    if (vbus_hoch) return wecken(WeckGrund::Reset, now, a);
    state_ = PowerState::Schlaf;
    a.neu_abgleichen = a.irq_loeschen = true;
    a.hall = jetzt.magnet ? HallScharf::Weg : HallScharf::Da;
    return a;
  }

  // Start nach Tiefschlaf: RTC-Speicher zurückholen; Zustand Schlaf, danach das Weckereignis aufrufen.
  void restore(const Rtc& r, bool vbus_hoch, uint32_t now) {
    rtc_ = r;
    vbus_ = vbus_hoch;
    vbus_seit_ = now;
    state_ = PowerState::Schlaf;
  }

  // ---- Eingänge ----

  // VBUS (5 V des Pi) hat den Pegel gewechselt (Interrupt; entprellt wird hier).
  Aktion vbus(bool hoch, uint32_t now) {
    Aktion a;
    if (hoch == vbus_) return a;
    vbus_ = hoch;
    vbus_seit_ = now;
    if (hoch) {
      vbus_gesehen_ = true;
      if (state_ == PowerState::Schlaf) return wecken(WeckGrund::Extern, now, a);  // Hauptknopf
    } else if (vbus_gesehen_ && (state_ == PowerState::Wecken || state_ == PowerState::Laeuft ||
                                 state_ == PowerState::Abschalten)) {
      a.ring_neutral = true;  // harter Poweroff: sofort, nicht im Takt (3.3 Punkt 7)
      lauflicht_ = false;
    }
    return a;
  }

  // STROM_IN, entprellter Wert (strom.h). Steigende Flanke im Schlaf weckt (Z03).
  Aktion strom(bool in, uint32_t now) {
    Aktion a;
    const bool steigt = in && !(strom_bekannt_ && strom_);
    strom_ = in;
    strom_bekannt_ = true;
    if (steigt && state_ == PowerState::Schlaf) return wecken(WeckGrund::Strom, now, a);
    return a;
  }

  // CFG tobie=0|1: darf ein Tobie/Magnet im Schlaf wecken.
  void cfg(bool tobie) { rtc_.cfg_tobie = tobie; }

  // LPCD-Meldung im Schlaf (4.2): eine Lesung anfordern.
  Aktion lpcd_irq(uint32_t now) {
    (void)now;
    Aktion a;
    if (state_ != PowerState::Schlaf) return a;
    if (!rtc_.cfg_tobie) {  // Tiefstand oder noch kein CFG: nicht wecken, Meldung quittieren
      a.neu_abgleichen = a.irq_loeschen = a.tiefschlaf = true;
      return a;
    }
    state_ = PowerState::Pruefen;
    a.lese_anfordern = true;
    return a;
  }

  // Ergebnis der Lesung nach lpcd_irq().
  Aktion lesung(const Lesung& l, uint32_t now) {
    Aktion a;
    if (state_ != PowerState::Pruefen) return a;
    switch (l.art) {
      case Lesung::Art::Leer:
        rtc_.bezug.tobie = false;
        rtc_.bezug.kennung = 0;
        return zurueck_in_schlaf(a);
      case Lesung::Art::Kennung:
        falsch_zahl_ = 0;
        if (rtc_.bezug.tobie && rtc_.bezug.kennung == l.kennung) return zurueck_in_schlaf(a);  // Drift
        rtc_.bezug.tobie = true;
        rtc_.bezug.kennung = l.kennung;
        return wecken(WeckGrund::Tobie, now, a);
      case Lesung::Art::Ungueltig:
        if (falsch_zahl_ == 0 || static_cast<uint32_t>(now - falsch_seit_) > LPCD_FALSCH_FENSTER_MS) {
          falsch_zahl_ = 0;
          falsch_seit_ = now;
        }
        if (++falsch_zahl_ >= LPCD_FALSCH_MAX) {
          falsch_zahl_ = 0;
          a.fehler = PowerFehler::LpcdNoise;
        }
        return zurueck_in_schlaf(a);
    }
    return a;
  }

  // Hall-Schalter im Schlaf (4.2): Pin war scharf auf diese Änderung. Weckt ohne Lesung.
  Aktion hall(bool magnet_da, uint32_t now) {
    Aktion a;
    if (state_ != PowerState::Schlaf) return a;
    const bool neu = magnet_da && !rtc_.bezug.magnet;
    rtc_.bezug.magnet = magnet_da;
    a.hall = magnet_da ? HallScharf::Weg : HallScharf::Da;
    if (neu && rtc_.cfg_tobie) return wecken(WeckGrund::Magnet, now, a);
    a.neu_abgleichen = a.irq_loeschen = a.tiefschlaf = true;  // Kurzwach, weiterschlafen
    return a;
  }

  // Erstes PING nach dem Wecken: der Dienst läuft. Meldet WAKE.
  Aktion ping(uint32_t now) {
    (void)now;
    Aktion a;
    if (state_ != PowerState::Wecken) return a;
    state_ = PowerState::Laeuft;
    a.wake_melden = true;
    return a;
  }

  // RING_PI an=0|1: Übergabe. Lauflicht endet, Antwort RING_PI_OK.
  Aktion ring_pi(bool an, uint32_t now) {
    (void)now;
    Aktion a;
    if (state_ != PowerState::Laeuft && state_ != PowerState::Wecken) return a;
    if (lauflicht_) a.lauflicht_aus = true;
    lauflicht_ = false;
    a.ring = an ? RingZiel::Pi : RingZiel::Neutral;
    a.ring_pi_ok = true;
    return a;
  }

  // SLEEP hell_ab hell_bis: der Pi fährt herunter. jetzt = gemessene Lage (Bezug, 4.2).
  Aktion sleep(uint32_t hell_ab_s, uint32_t hell_bis_s, const Lage& jetzt, uint32_t now) {
    Aktion a;
    if (state_ != PowerState::Laeuft) return a;
    rtc_.hell_gueltig = true;
    rtc_.hell_ab_s = hell_ab_s;
    rtc_.hell_bis_s = hell_bis_s;
    rtc_.bezug = jetzt;
    state_ = PowerState::Abschalten;
    abschalten_ms_ = now;
    a.ring_neutral = true;  // Ring aus
    if (lauflicht_) a.lauflicht_aus = true;
    lauflicht_ = false;
    return a;
  }

  // Regelmäßig aufrufen. jetzt = aktuell gemessene Lage (für G4 und den Bezug vor dem Schlaf).
  Aktion tick(uint32_t now, const Lage& jetzt) {
    Aktion a;
    switch (state_) {
      case PowerState::Schlaf:
      case PowerState::Pruefen:
        break;
      case PowerState::Wecken:
        pad_tick(now, a);
        if (vbus_gesehen_ && vbus_tief_stabil(now)) return einschlafen(jetzt, now, a, false);
        if (static_cast<uint32_t>(now - wecken_ms_) >= WECK_LAUFLICHT_MAX_S * 1000UL) {
          state_ = PowerState::OhneHost;
          lauflicht_ = false;
          a.lauflicht_aus = a.ring_neutral = true;
          a.fehler = PowerFehler::HostTimeout;
        }
        break;
      case PowerState::Laeuft:
        if (lauflicht_ && static_cast<uint32_t>(now - wecken_ms_) >= WECK_LAUFLICHT_MAX_S * 1000UL) {
          lauflicht_ = false;  // kein RING_PI: Lauflicht aus, Weiche neutral, MOSFET aus
          a.lauflicht_aus = a.ring_neutral = true;
        }
        if (vbus_tief_stabil(now)) return einschlafen(jetzt, now, a, false);
        break;
      case PowerState::Abschalten:
        if (vbus_tief_stabil(now)) return einschlafen(jetzt, now, a, true);
        if (static_cast<uint32_t>(now - abschalten_ms_) >= SLEEP_WARTEN_S * 1000UL) {
          state_ = PowerState::Laeuft;  // der Pi ist nicht heruntergefahren
          a.fehler = PowerFehler::SleepAborted;
        }
        break;
      case PowerState::OhneHost:
        if (vbus_tief_stabil(now)) return einschlafen(jetzt, now, a, false);
        break;
    }
    return a;
  }

  // ---- Abfragen ----
  PowerState state() const { return state_; }
  WeckGrund grund() const { return grund_; }
  bool lauflicht() const { return lauflicht_; }
  bool vbus_hoch() const { return vbus_; }
  const Rtc& rtc() const { return rtc_; }

  // Helligkeit des Lauflichts in Prozent (3.2): hell nur im Fenster [hell_ab, hell_bis) Sekunden
  // nach dem SLEEP, sonst gedimmt. Ohne gültige Angabe oder bei unsicherer Uhr: gedimmt.
  uint8_t lauflicht_prozent(uint32_t sek_seit_sleep, bool uhr_sicher) const {
    if (!uhr_sicher || !rtc_.hell_gueltig) return RING_WECK_GEDIMMT;
    const bool hell = sek_seit_sleep >= rtc_.hell_ab_s && sek_seit_sleep < rtc_.hell_bis_s;
    return hell ? RING_WECK_HELL : RING_WECK_GEDIMMT;
  }

 private:
  bool vbus_tief_stabil(uint32_t now) const {
    return !vbus_ && static_cast<uint32_t>(now - vbus_seit_) >= VBUS_WEG_ENTPRELL_MS;
  }

  Aktion zurueck_in_schlaf(Aktion a) {
    state_ = PowerState::Schlaf;
    a.neu_abgleichen = a.irq_loeschen = a.tiefschlaf = true;
    return a;
  }

  // Wecken (Z01 bis Z04). Pad 10 nur, wenn die 5 V sicher fehlen (4.3).
  Aktion wecken(WeckGrund g, uint32_t now, Aktion a) {
    state_ = PowerState::Wecken;
    grund_ = g;
    wecken_ms_ = now;
    vbus_gesehen_ = vbus_;
    pulse_zahl_ = 0;
    pad_antwort_geprueft_ = false;
    pad_geplant_ = !vbus_ && g != WeckGrund::Extern && g != WeckGrund::Reset;
    pad_pruef_ms_ = now + PAD_PRUEF_NACH_MS;
    falsch_zahl_ = 0;
    lauflicht_ = (g != WeckGrund::Reset);  // nach einem Reset läuft der Pi schon: kein Lauflicht
    a.lauflicht_an = lauflicht_;
    return a;
  }

  void pad_tick(uint32_t now, Aktion& a) {
    if (pad_geplant_ && static_cast<int32_t>(now - pad_pruef_ms_) >= 0) {
      pad_geplant_ = false;
      if (!vbus_ && !vbus_gesehen_) {  // VBUS war vor und nach der Lesung tief
        a.pad_puls = true;
        ++pulse_zahl_;
        puls_ms_ = now;
        pad_antwort_geprueft_ = false;
      }
      return;
    }
    if (pulse_zahl_ > 0 && !vbus_gesehen_ && !pad_antwort_geprueft_ &&
        static_cast<uint32_t>(now - puls_ms_) >= PAD_ANTWORT_MS) {
      pad_antwort_geprueft_ = true;
      a.fehler = PowerFehler::PadPulse;
    }
    // Zweiter Versuch: nur nach 10 s, VBUS weiter tief, höchstens PAD_PULSE_MAX Pulse je Wecken.
    if (pulse_zahl_ > 0 && pulse_zahl_ < PAD_PULSE_MAX && !vbus_gesehen_ && !pad_geplant_ &&
        static_cast<uint32_t>(now - puls_ms_) >= PAD_WIEDERHOLUNG_MS) {
      pad_geplant_ = true;
      pad_pruef_ms_ = now + PAD_PRUEF_NACH_MS;
    }
  }

  // Einschlafen (Ende von Abschalten, harter Poweroff, OhneHost). Strom da → nicht schlafen (Z04);
  // nach Abschalten: Lage anders als beim SLEEP und jetzt liegt ein Tobie / Magnet → wecken (G4).
  Aktion einschlafen(const Lage& jetzt, uint32_t now, Aktion a, bool vergleichen) {
    lauflicht_ = false;
    if (strom_bekannt_ && strom_) return wecken(WeckGrund::Strom, now, a);
    if (vergleichen && rtc_.cfg_tobie) {
      const bool tobie_neu = jetzt.tobie && (!rtc_.bezug.tobie || rtc_.bezug.kennung != jetzt.kennung);
      const bool magnet_neu = jetzt.magnet && !rtc_.bezug.magnet;
      if (tobie_neu || magnet_neu) {
        rtc_.bezug = jetzt;
        return wecken(tobie_neu ? WeckGrund::Tobie : WeckGrund::Magnet, now, a);
      }
    }
    rtc_.bezug = jetzt;  // unmittelbar vor dem Schlaf neu messen (4.2)
    a.ring_neutral = true;
    state_ = PowerState::Schlaf;
    a.neu_abgleichen = a.irq_loeschen = a.tiefschlaf = true;
    a.hall = jetzt.magnet ? HallScharf::Weg : HallScharf::Da;
    return a;
  }

  PowerState state_ = PowerState::Schlaf;
  WeckGrund grund_ = WeckGrund::Keiner;
  Rtc rtc_;
  bool vbus_ = false;
  uint32_t vbus_seit_ = 0;
  bool vbus_gesehen_ = false;  // seit diesem Wecken war VBUS hoch
  bool strom_ = false, strom_bekannt_ = false;
  bool lauflicht_ = false;
  uint32_t wecken_ms_ = 0, abschalten_ms_ = 0;
  bool pad_geplant_ = false, pad_antwort_geprueft_ = false;
  uint32_t pad_pruef_ms_ = 0, puls_ms_ = 0;
  uint8_t pulse_zahl_ = 0;
  uint8_t falsch_zahl_ = 0;
  uint32_t falsch_seit_ = 0;
};

}  // namespace tobibox
