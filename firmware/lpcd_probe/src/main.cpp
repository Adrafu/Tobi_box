// Tobi Box – lpcd_probe: Messfirmware fuer die Breadboard-Messungen M0 bis M9
// (docs/egm/ein-aus/design_draft.md, Abschnitt 10.3; Anleitung je Messung in
// docs/betrieb/messungen/). NUR zum Messen, nie im Geraet. Eigenes Ausgabeformat
// (Zeilen "SCHLUESSEL;wert;..." und "# Text"), NICHT reader-v1.
//
// Bedienung: USB-Seriell, 115200, Befehle mit Enter ("hilfe"). Jede Zeile,
// die mit "# " beginnt, ist Text fuer Menschen; alle anderen sind Messzeilen
// (Semikolon, fuer das Protokoll/Tabellen).
//
// Schreibt in den PN5180-EEPROM nur LPCD-Werte (0x36 bis 0x38) und nur, wenn
// sie abweichen. Die Originalwerte merkt sich die Firmware beim ersten Start
// ("wiederherstellen" schreibt sie zurueck).
#include <Arduino.h>
#include <PN5180ISO14443.h>
#include <PN5180ISO15693.h>
#include <Preferences.h>
#include <SPI.h>
#include <driver/gpio.h>
#include <driver/rtc_io.h>
#include <esp_sleep.h>
#include <sys/time.h>
#include <time.h>

#include "probe_pins.h"

#if __has_include("soc/usb_serial_jtag_struct.h")
#include "soc/usb_serial_jtag_struct.h"
#define HAT_USB_JTAG 1
#endif

// ------------------------------------------------------------------ Objekte
static PN5180ISO14443 n14(PIN_NSS, PIN_BUSY, PIN_RST);
static PN5180ISO15693 n15(PIN_NSS, PIN_BUSY, PIN_RST);
static Preferences prefs;

// LPCD-Parameter (aus NVS; Standardwerte beim ersten Start)
static uint8_t pFon = 0xF0;    // EEPROM 0x36: Feld-an-Zeit = 62 us + 8 us * Wert
static uint8_t pThr = 0x08;    // EEPROM 0x37: Schwelle (03..08 sehr empfindlich, 40..50 robust)
static uint8_t pMode = 0x01;   // EEPROM 0x38: 1 = Selbstabgleich bei jedem Scharfmachen
static uint16_t pCnt = 300;    // Wecktakt in ms (LPCD_INTERVAL_MS im Entwurf), 0..0xA82

// Zustand ueber den Tiefschlaf hinweg (RTC-Speicher; weg bei Stromverlust)
constexpr int RING_N = 32;
struct Ereignis {
  uint32_t t;      // Sekunden seit Messbeginn (Systemuhr, bleibt im Tiefschlaf)
  uint32_t ref;    // Register 0x26 beim Ereignis
  uint8_t art;     // 1 LPCD+Lesung, 2 LPCD ohne Lesung, 3 Hall, 4 Herzschlag, 5 sonst
  uint8_t les;     // 0 leer, 1 ntag, 2 slix, 3 slix privat
  uint8_t pegel;   // Hall-Pegel beim Wecken
  uint8_t uid4[4];
};
RTC_DATA_ATTR static struct {
  uint32_t magic;
  uint32_t boots;
  uint32_t nLpcd, nOk, nLeer, nHall, nHb, nSonst;
  uint32_t pos;
  uint8_t soak;       // 1 = nach dem Wecken wieder schlafen (autonomer Dauerlauf)
  uint8_t hbMin;      // Herzschlag-Wecken in Minuten (0 = aus)
  Ereignis ev[RING_N];
} R;
constexpr uint32_t RMAGIC = 0x4C504344;  // "LPCD"

// ------------------------------------------------------------------ Hilfen
static uint32_t jetztS() { return (uint32_t)time(nullptr); }

static bool abbruch() {  // true, sobald ein Zeichen vom Mac kommt (und leert den Puffer)
  if (!Serial.available()) return false;
  while (Serial.available()) Serial.read();
  return true;
}

static bool warte(uint32_t ms) {  // wartet; true wenn abgebrochen
  const uint32_t t0 = millis();
  while (millis() - t0 < ms) {
    if (abbruch()) return true;
    delay(5);
  }
  return false;
}

static void hex(char* out, const uint8_t* b, int n) {
  for (int i = 0; i < n; i++) sprintf(out + 2 * i, "%02X", b[i]);
  out[2 * n] = 0;
}

static bool hatHost() { return (bool)Serial; }

// ------------------------------------------------------------------ PN5180
static uint8_t eeLese(uint8_t a) {
  uint8_t v = 0xFF;
  n14.readEEprom(a, &v, 1);
  return v;
}
static void eeSchreibeWennAnders(uint8_t a, uint8_t v) {
  if (eeLese(a) != v) n14.writeEEprom(a, &v, 1);
}

static bool chipOk(uint8_t* fwMajor = nullptr, uint8_t* fwMinor = nullptr) {
  n14.reset();
  uint8_t p[2] = {0xFF, 0xFF}, f[2] = {0xFF, 0xFF};
  n14.readEEprom(PRODUCT_VERSION, p, 2);
  n14.readEEprom(FIRMWARE_VERSION, f, 2);
  if (fwMajor) *fwMajor = f[1];
  if (fwMinor) *fwMinor = f[0];
  return p[1] != 0xFF && p[1] != 0x00;
}

// Eine Lesung wie der Wecker sie braucht: 14443A (NTAG) und 15693 (SLIX2, auch Privacy).
// Rueckgabe: 0 leer, 1 ntag, 2 slix, 3 slix privat. uid (bis 10 Byte) und n gefuellt.
static uint8_t lesung(uint8_t* uid, int* n) {
  *n = 0;
  n14.reset();
  n14.setupRF();
  if (n14.isCardPresent()) {
    uint8_t l = n14.readCardSerial(uid);
    if (l > 0) {
      *n = l;
      n14.setRF_off();
      return 1;
    }
  }
  n15.reset();
  n15.setupRF();
  n15.clearIRQStatus(0xffffffff);
  uint8_t u[8] = {0};
  if (n15.getInventory(u) == ISO15693_EC_OK) {
    for (int i = 0; i < 8; i++) uid[i] = u[7 - i];
    *n = 8;
    n15.setRF_off();
    return 2;
  }
  uint8_t rnd[2] = {0};
  const bool da = n15.getRandomNumber(rnd) == ISO15693_EC_OK;
  n15.setRF_off();
  return da ? 3 : 0;
}

static const char* lesName(uint8_t l) {
  static const char* n[] = {"leer", "ntag", "slix", "slix-privat"};
  return l < 4 ? n[l] : "?";
}

static void speichereParameter() {
  prefs.putUChar("fon", pFon);
  prefs.putUChar("thr", pThr);
  prefs.putUChar("mode", pMode);
  prefs.putUShort("cnt", pCnt);
}

// Scharf machen: Chip zuruecksetzen (wichtig fuer LPCD), EEPROM-Werte setzen, LPCD starten.
static bool scharf() {
  n14.reset();
  eeSchreibeWennAnders(LPCD_FIELD_ON_TIME, pFon);
  eeSchreibeWennAnders(LPCD_THRESHOLD, pThr);
  eeSchreibeWennAnders(LPCD_REFVAL_GPO_CONTROL, pMode);
  return n14.switchToLPCD(pCnt);
}

// Ein LPCD-Ereignis (IRQ-Pin hoch): Status und Referenzwert lesen, loeschen,
// Chip zuruecksetzen, eine Lesung, zaehlen, in den RTC-Ring und ausgeben.
static void ereignis(uint8_t art, uint8_t pegel, const char* zusatz) {
  Ereignis e = {};
  e.t = jetztS();
  e.art = art;
  e.pegel = pegel;
  uint32_t irq = 0, ref = 0;
  if (art == 1 || art == 2) {
    irq = n14.getIRQStatus();
    n14.readRegister(AGC_REF_CONFIG, &ref);
    n14.clearIRQStatus(0xffffffff);
    uint8_t uid[10] = {0};
    int n = 0;
    e.les = lesung(uid, &n);
    for (int i = 0; i < 4 && i < n; i++) e.uid4[i] = uid[i];
    e.art = e.les ? 1 : 2;
    R.nLpcd++;
    if (e.les) R.nOk++; else R.nLeer++;
  } else if (art == 3) {
    R.nHall++;
  } else if (art == 4) {
    R.nHb++;
  } else {
    R.nSonst++;
  }
  e.ref = ref;
  R.ev[R.pos % RING_N] = e;
  R.pos++;
  if (hatHost()) {
    char u[12] = "";
    hex(u, e.uid4, 4);
    Serial.printf("EREIGNIS;%lu;t_s=%lu;art=%u;irq=0x%05lX;ref26=0x%08lX;lesung=%s;uid4=%s;hall=%u%s%s\n",
                  (unsigned long)R.pos, (unsigned long)e.t, e.art, (unsigned long)irq,
                  (unsigned long)ref, lesName(e.les), u, e.pegel, zusatz[0] ? ";" : "", zusatz);
  }
}

static void zaehlerZeile() {
  Serial.printf("ZAEHLER;boots=%lu;lpcd=%lu;mit_lesung=%lu;ohne_lesung=%lu;hall=%lu;herzschlag=%lu;sonst=%lu;thr=0x%02X;fon=0x%02X;mode=%u;cnt_ms=%u\n",
                (unsigned long)R.boots, (unsigned long)R.nLpcd, (unsigned long)R.nOk,
                (unsigned long)R.nLeer, (unsigned long)R.nHall, (unsigned long)R.nHb,
                (unsigned long)R.nSonst, pThr, pFon, pMode, pCnt);
}

// ------------------------------------------------------------------ Tiefschlaf
static void schlafen() {
  if (!scharf()) {
    Serial.println("# FEHLER: switchToLPCD fehlgeschlagen");
    return;
  }
  Serial.printf("# SCHLAF (thr=0x%02X fon=0x%02X cnt=%u ms). Der USB-Anschluss geht aus; Auswerten mit 'log' nach dem Wiederverbinden.\n",
                pThr, pFon, pCnt);
  Serial.flush();
  delay(50);
  // Wecken: IRQ ueber EXT1 (nur ANY_HIGH moeglich), Hall ueber EXT0 (Review H8),
  // Pegel = Gegenteil des jetzigen, damit jeder Wechsel weckt (Magnet kommt oder geht).
  esp_sleep_enable_ext1_wakeup_io(1ULL << PIN_IRQ, ESP_EXT1_WAKEUP_ANY_HIGH);
  rtc_gpio_pulldown_en((gpio_num_t)PIN_IRQ);
  rtc_gpio_pullup_dis((gpio_num_t)PIN_IRQ);
  const int hallJetzt = digitalRead(PIN_HALL);
  rtc_gpio_init((gpio_num_t)PIN_HALL);
  rtc_gpio_set_direction((gpio_num_t)PIN_HALL, RTC_GPIO_MODE_INPUT_ONLY);
#if HALL_PULLUP_INTERN
  rtc_gpio_pullup_en((gpio_num_t)PIN_HALL);
  rtc_gpio_pulldown_dis((gpio_num_t)PIN_HALL);
#else
  rtc_gpio_pullup_dis((gpio_num_t)PIN_HALL);
  rtc_gpio_pulldown_dis((gpio_num_t)PIN_HALL);
#endif
  esp_sleep_enable_ext0_wakeup((gpio_num_t)PIN_HALL, hallJetzt ? 0 : 1);
  if (R.hbMin) esp_sleep_enable_timer_wakeup((uint64_t)R.hbMin * 60ULL * 1000000ULL);
  // Ausgaenge halten (sonst schwimmen NSS, RST und die Schalter im Schlaf)
  digitalWrite(PIN_PAD10, LOW);
  digitalWrite(PIN_RING_FET, LOW);
  digitalWrite(PIN_RING_SEL, LOW);
  const int hold[] = {PIN_NSS, PIN_RST, PIN_PAD10, PIN_RING_FET, PIN_RING_SEL};
  for (int p : hold) gpio_hold_en((gpio_num_t)p);
  gpio_deep_sleep_hold_en();
  esp_deep_sleep_start();
}

static void nachDemWecken() {
  gpio_deep_sleep_hold_dis();
  const int hold[] = {PIN_NSS, PIN_RST, PIN_PAD10, PIN_RING_FET, PIN_RING_SEL};
  for (int p : hold) gpio_hold_dis((gpio_num_t)p);
  rtc_gpio_deinit((gpio_num_t)PIN_HALL);
}

// ------------------------------------------------------------------ Befehle
static void hilfe() {
  Serial.println(
      "# lpcd_probe Befehle (Anleitung: docs/betrieb/messungen/README.md)\n"
      "# info                         Versionen (PN5180), LPCD-Werte, Pegel der Eingaenge\n"
      "# set thr|fon|mode|cnt <wert>  LPCD-Parameter (Zahl oder 0xHEX); cnt in ms\n"
      "# wiederherstellen             PN5180-EEPROM-Werte vom ersten Start zurueckschreiben\n"
      "# reg <hex>                    PN5180-Register lesen (z. B. reg 26)\n"
      "# scan <s>                     M0: Tobie lesen, Trefferquote (ntag / slix / privat)\n"
      "# auflege <n>                  M0: n Auflegeversuche, je Versuch Zeit bis zur Erkennung\n"
      "# feld <s>                     Feld dauernd an (Last fuer M2; Reichweite fuer M0)\n"
      "# lpcd [min]                   M4 wach: LPCD scharf, jedes Ereignis mit Lesung (Abbruch: Taste)\n"
      "# schwelle <von> <bis> <schritt> <s>  Schwellen-Leiter: je Wert s Sekunden scharf, ja/nein\n"
      "# schlaf [hb_min]             M3/M4/M6: Tiefschlaf-Dauerlauf (autonom, Zaehler im RTC-Speicher)\n"
      "# autostart an|aus             Dauerlauf nach Stromanschluss selbst starten (Akku ohne Mac)\n"
      "# log | zaehler | loeschen     Ereignisse nach dem Schlaf ansehen / Zaehler ansehen / loeschen\n"
      "# pins <s>                     Eingaenge (IRQ, STROM_IN, Hall, VBUS) mit Zeitstempel beobachten\n"
      "# puls <ms>                    M1: Pad-10-Puls (nur ueber PhotoMOS!), misst Zeit bis VBUS hoch\n"
      "# serie <ms> <n> <pause_s>     M1: n Pulse, wartet vor jedem auf VBUS tief (Pi aus)\n"
      "# kurzlang <kurz> <pause> <lang>  M1: kurz, Pause, lang in ms\n"
      "# ring <min>                   M8: APA102-Ring ueber zweiten SPI-Host + PN5180 gleichzeitig lesen\n"
      "# neutral                      Ring-Weiche und -Schalter aus, Datenleitungen hochohmig\n"
      "# usbpullup an|aus             M7 (Versuch): D+-Pull-up des ESP32 per Register (nur wach)\n");
}

static void info() {
  uint8_t ma = 0, mi = 0;
  const bool ok = chipOk(&ma, &mi);
  uint8_t p[2] = {0xFF, 0xFF}, e[2] = {0xFF, 0xFF}, irqc = 0xFF;
  n14.readEEprom(PRODUCT_VERSION, p, 2);
  n14.readEEprom(EEPROM_VERSION, e, 2);
  n14.readEEprom(IRQ_PIN_CONFIG, &irqc, 1);
  Serial.printf("INFO;chip_antwortet=%u;produkt=%u.%u;firmware=%u.%u;eeprom=%u.%u;irq_cfg=%u\n", ok, p[1], p[0],
                ma, mi, e[1], e[0], irqc);
  if (!ok) Serial.println("# FEHLER: PN5180 antwortet nicht (Verdrahtung, 3,3 V, RST/BUSY).");
  else if (ma < 4) Serial.println("# ACHTUNG: PN5180-Firmware < 4.0: LPCD geht nicht sicher. M4 wartet auf das PN5180-Update (E2-3).");
  Serial.printf("LPCD_EEPROM;fon=0x%02X;thr=0x%02X;mode=0x%02X\n", eeLese(LPCD_FIELD_ON_TIME),
                eeLese(LPCD_THRESHOLD), eeLese(LPCD_REFVAL_GPO_CONTROL));
  Serial.printf("LPCD_PARAMETER;fon=0x%02X;thr=0x%02X;mode=%u;cnt_ms=%u\n", pFon, pThr, pMode, pCnt);
  Serial.printf("PEGEL;irq=%d;strom_in=%d;hall=%d;vbus=%d;pad10=%d\n", digitalRead(PIN_IRQ),
                digitalRead(PIN_STROM_IN), digitalRead(PIN_HALL), digitalRead(PIN_VBUS), digitalRead(PIN_PAD10));
}

static void cmdSet(const char* name, long v) {
  if (!strcmp(name, "thr") && v >= 0 && v <= 255) pThr = v;
  else if (!strcmp(name, "fon") && v >= 0 && v <= 255) pFon = v;
  else if (!strcmp(name, "mode") && (v == 0 || v == 1)) pMode = v;
  else if (!strcmp(name, "cnt") && v >= 0 && v <= 0xA82) pCnt = v;
  else {
    Serial.println("# FEHLER: set thr|fon|mode|cnt <wert> (cnt 0..2690 ms, mode 0/1, sonst 0..255)");
    return;
  }
  speichereParameter();
  Serial.printf("LPCD_PARAMETER;fon=0x%02X;thr=0x%02X;mode=%u;cnt_ms=%u\n", pFon, pThr, pMode, pCnt);
}

static void cmdScan(int sek) {
  if (sek < 1) sek = 5;
  uint32_t n = 0, c[4] = {0};
  const uint32_t t0 = millis();
  uint32_t letzte = t0;
  Serial.println("# scan: Tobie jetzt in der gewuenschten Hoehe halten (Taste = Abbruch)");
  while (millis() - t0 < (uint32_t)sek * 1000UL) {
    if (abbruch()) break;
    uint8_t uid[10];
    int ln;
    const uint8_t l = lesung(uid, &ln);
    n++;
    c[l]++;
    if (millis() - letzte >= 1000) {
      letzte = millis();
      Serial.printf("SCAN;t_ms=%lu;lesungen=%lu;ntag=%lu;slix=%lu;slix_privat=%lu;leer=%lu\n",
                    (unsigned long)(millis() - t0), (unsigned long)n, (unsigned long)c[1],
                    (unsigned long)c[2], (unsigned long)c[3], (unsigned long)c[0]);
    }
  }
  Serial.printf("SCAN_ENDE;lesungen=%lu;ntag=%lu;slix=%lu;slix_privat=%lu;leer=%lu;quote_erkannt_pct=%lu\n",
                (unsigned long)n, (unsigned long)c[1], (unsigned long)c[2], (unsigned long)c[3],
                (unsigned long)c[0], n ? (unsigned long)(100UL * (n - c[0]) / n) : 0UL);
}

static void cmdAuflege(int versuche) {
  if (versuche < 1) versuche = 10;
  int ok = 0;
  for (int i = 1; i <= versuche; i++) {
    Serial.printf("# Versuch %d von %d: Tobie ENTFERNEN (leer abwarten)...\n", i, versuche);
    uint32_t leerSeit = 0;
    while (true) {  // erst warten, bis 1 s lang nichts gelesen wird
      uint8_t uid[10];
      int ln;
      if (lesung(uid, &ln) == 0) {
        if (!leerSeit) leerSeit = millis();
        if (millis() - leerSeit > 1000) break;
      } else {
        leerSeit = 0;
      }
      if (abbruch()) { Serial.println("# abgebrochen"); return; }
    }
    Serial.printf("# Versuch %d: JETZT in der Messhoehe auflegen/herablassen\n", i);
    const uint32_t t0 = millis();
    bool erkannt = false;
    uint8_t art = 0;
    while (millis() - t0 < 15000) {
      uint8_t uid[10];
      int ln;
      art = lesung(uid, &ln);
      if (art) { erkannt = true; break; }
      if (abbruch()) { Serial.println("# abgebrochen"); return; }
    }
    if (erkannt) ok++;
    Serial.printf("AUFLEGE;versuch=%d;erkannt=%d;art=%s;ms=%lu\n", i, erkannt, lesName(art),
                  (unsigned long)(millis() - t0));
  }
  Serial.printf("AUFLEGE_ENDE;erkannt=%d;von=%d\n", ok, versuche);
}

static void cmdFeld(int sek) {
  if (sek < 1) sek = 10;
  n14.reset();
  n14.setupRF();
  Serial.printf("FELD;an;s=%d (Taste = Abbruch). Jetzt Strom/Spannung messen.\n", sek);
  warte((uint32_t)sek * 1000UL);
  n14.setRF_off();
  Serial.println("FELD;aus");
}

// LPCD wach: jedes IRQ ist ein Ereignis. min=0: bis Taste.
static void cmdLpcd(int minuten) {
  if (!scharf()) { Serial.println("# FEHLER: switchToLPCD fehlgeschlagen"); return; }
  Serial.printf("# LPCD scharf (thr=0x%02X fon=0x%02X cnt=%u ms). Jetzt Tobie auflegen / abheben. Taste = Ende.\n", pThr, pFon, pCnt);
  const uint32_t t0 = millis();
  uint32_t lastZ = t0;
  while (!(minuten > 0 && millis() - t0 > (uint32_t)minuten * 60000UL)) {
    if (abbruch()) break;
    if (digitalRead(PIN_IRQ) == HIGH) {
      ereignis(1, digitalRead(PIN_HALL), "");
      if (!scharf()) { Serial.println("# FEHLER: neu scharf machen fehlgeschlagen"); break; }
    }
    if (millis() - lastZ > 600000UL) { lastZ = millis(); zaehlerZeile(); }
    delay(2);
  }
  zaehlerZeile();
  n14.reset();
}

// Schwellen-Leiter: je Schwelle scharf machen, s Sekunden warten, ob das IRQ kommt.
static void cmdSchwelle(int von, int bis, int schritt, int sek) {
  if (schritt < 1 || sek < 1 || von < 0 || bis > 255 || von > bis) {
    Serial.println("# FEHLER: schwelle <von> <bis> <schritt> <sek>  (Beispiel: schwelle 4 40 4 6)");
    return;
  }
  Serial.println("# Schwellen-Leiter: Tobie in fester Hoehe NACH 'BEREIT' bringen, nach jedem Ergebnis wieder entfernen. Taste = Abbruch.");
  for (int t = von; t <= bis; t += schritt) {
    pThr = t;
    if (!scharf()) { Serial.println("# FEHLER: switchToLPCD"); return; }
    Serial.printf("BEREIT;thr=0x%02X;thr_dez=%d;fon=0x%02X;cnt_ms=%u\n", pThr, t, pFon, pCnt);
    const uint32_t t0 = millis();
    bool irq = false;
    while (millis() - t0 < (uint32_t)sek * 1000UL) {
      if (digitalRead(PIN_IRQ) == HIGH) { irq = true; break; }
      if (abbruch()) { speichereParameter(); n14.reset(); return; }
      delay(2);
    }
    uint32_t ref = 0;
    const uint32_t irqSt = irq ? n14.getIRQStatus() : 0;
    if (irq) n14.readRegister(AGC_REF_CONFIG, &ref);
    Serial.printf("SCHWELLE;thr=0x%02X;thr_dez=%d;ausgeloest=%d;nach_ms=%lu;irq=0x%05lX;ref26=0x%08lX\n", pThr, t, irq,
                  (unsigned long)(millis() - t0), (unsigned long)irqSt, (unsigned long)ref);
    n14.clearIRQStatus(0xffffffff);
    n14.reset();
    Serial.println("# Tobie jetzt entfernen; weiter in 4 s");
    if (warte(4000)) break;
  }
  speichereParameter();
  n14.reset();
}

static void cmdPins(int sek) {
  if (sek < 1) sek = 30;
  pinMode(PIN_IRQ, INPUT);
  pinMode(PIN_STROM_IN, INPUT);
  pinMode(PIN_VBUS, INPUT);
#if HALL_PULLUP_INTERN
  pinMode(PIN_HALL, INPUT_PULLUP);
#else
  pinMode(PIN_HALL, INPUT);
#endif
  const int pins[4] = {PIN_IRQ, PIN_STROM_IN, PIN_HALL, PIN_VBUS};
  const char* name[4] = {"irq", "strom_in", "hall", "vbus"};
  int alt[4];
  for (int i = 0; i < 4; i++) alt[i] = digitalRead(pins[i]);
  Serial.printf("PINS;t_ms=0;irq=%d;strom_in=%d;hall=%d;vbus=%d\n", alt[0], alt[1], alt[2], alt[3]);
  const uint32_t t0 = millis();
  while (millis() - t0 < (uint32_t)sek * 1000UL) {
    if (abbruch()) break;
    for (int i = 0; i < 4; i++) {
      const int v = digitalRead(pins[i]);
      if (v != alt[i]) {
        Serial.printf("PINS;t_ms=%lu;%s=%d\n", (unsigned long)(millis() - t0), name[i], v);
        alt[i] = v;
      }
    }
    delay(1);
  }
  Serial.println("PINS;ende");
}

// Einen Puls geben und die Zeit bis VBUS hoch messen. Rueckgabe: ms bis VBUS hoch oder -1.
static int puls(uint32_t ms) {
  const int vorher = digitalRead(PIN_VBUS);
  const uint32_t t0 = millis();
  digitalWrite(PIN_PAD10, HIGH);
  int ergebnis = -1;
  while (millis() - t0 < ms) {
    if (ergebnis < 0 && digitalRead(PIN_VBUS)) ergebnis = (int)(millis() - t0);
    delayMicroseconds(200);
  }
  digitalWrite(PIN_PAD10, LOW);
  while (ergebnis < 0 && millis() - t0 < 8000) {
    if (digitalRead(PIN_VBUS)) ergebnis = (int)(millis() - t0);
    delay(1);
  }
  Serial.printf("PULS;ms=%lu;vbus_vorher=%d;vbus_hoch_nach_ms=%d\n", (unsigned long)ms, vorher, ergebnis);
  return ergebnis;
}

static void cmdSerie(uint32_t ms, int n, int pauseS) {
  if (n < 1) n = 20;
  if (pauseS < 1) pauseS = 5;
  int ok = 0;
  for (int i = 1; i <= n; i++) {
    Serial.printf("# Puls %d von %d: warte bis VBUS tief (Pi AUS, Taste = Abbruch)\n", i, n);
    uint32_t tief = 0;
    while (true) {
      if (!digitalRead(PIN_VBUS)) {
        if (!tief) tief = millis();
        if (millis() - tief > 3000) break;
      } else {
        tief = 0;
      }
      if (abbruch()) { Serial.println("# abgebrochen"); return; }
      delay(5);
    }
    if (warte((uint32_t)pauseS * 1000UL)) return;
    if (puls(ms) >= 0) ok++;
  }
  Serial.printf("SERIE_ENDE;puls_ms=%lu;eingeschaltet=%d;von=%d\n", (unsigned long)ms, ok, n);
}

static void cmdKurzLang(uint32_t kurz, uint32_t pause, uint32_t lang) {
  const uint32_t t0 = millis();
  digitalWrite(PIN_PAD10, HIGH);
  delay(kurz);
  digitalWrite(PIN_PAD10, LOW);
  delay(pause);
  digitalWrite(PIN_PAD10, HIGH);
  int e = -1;
  const uint32_t t1 = millis();
  while (millis() - t1 < lang) {
    if (e < 0 && digitalRead(PIN_VBUS)) e = (int)(millis() - t0);
    delay(1);
  }
  digitalWrite(PIN_PAD10, LOW);
  while (e < 0 && millis() - t0 < 8000) {
    if (digitalRead(PIN_VBUS)) e = (int)(millis() - t0);
    delay(1);
  }
  Serial.printf("KURZLANG;kurz=%lu;pause=%lu;lang=%lu;vbus_hoch_nach_ms=%d\n", (unsigned long)kurz,
                (unsigned long)pause, (unsigned long)lang, e);
}

// ------------------------------------------------------------------ Ring (M8)
static SPIClass ringSpi(HSPI);
static bool ringSpiAn = false;

static void ringBild(int kopf, uint8_t hell) {
  static uint8_t buf[4 + RING_ANZAHL * 4 + (RING_ANZAHL + 15) / 16 + 4];
  int p = 0;
  for (int i = 0; i < 4; i++) buf[p++] = 0;
  for (int i = 0; i < RING_ANZAHL; i++) {
    const int d = (kopf - i + RING_ANZAHL) % RING_ANZAHL;  // Schweif hinter dem Kopf
    const uint8_t h = d < 8 ? (uint8_t)(hell >> d) : 0;
    buf[p++] = 0xE0 | (h ? 3 : 0);
    buf[p++] = h; buf[p++] = h; buf[p++] = h;
  }
  const int ende = (RING_ANZAHL + 15) / 16 + 4;
  for (int i = 0; i < ende; i++) buf[p++] = 0xFF;
  ringSpi.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
  ringSpi.transferBytes(buf, nullptr, p);
  ringSpi.endTransaction();
}

static void neutral() {
  if (ringSpiAn) { ringSpi.end(); ringSpiAn = false; }
  digitalWrite(PIN_RING_SEL, LOW);
  digitalWrite(PIN_RING_FET, LOW);
  pinMode(PIN_RING_DATA, INPUT);
  pinMode(PIN_RING_CLK, INPUT);
  Serial.println("NEUTRAL;ring_fet=0;ring_sel=0;daten_clk=hochohmig");
}

static void cmdRing(int minuten) {
  if (minuten < 1) minuten = 1;
  digitalWrite(PIN_RING_FET, HIGH);
  digitalWrite(PIN_RING_SEL, HIGH);
  delay(5);  // erst Schalter, nach 5 ms Daten (Entwurf 5.5)
  ringSpi.begin(PIN_RING_CLK, -1, PIN_RING_DATA, -1);
  ringSpiAn = true;
  Serial.printf("# Ring laeuft %d min: weisses Lauflicht, parallel liest der PN5180 (Taste = Ende). Flackern am Ring selbst beobachten und notieren.\n", minuten);
  uint32_t n = 0, c[4] = {0}, chipFehler = 0;
  const uint32_t t0 = millis();
  uint32_t letzteMinute = t0, naechstePruefung = t0 + 10000;
  int kopf = 0;
  while (millis() - t0 < (uint32_t)minuten * 60000UL) {
    if (abbruch()) break;
    ringBild(kopf, 40);
    kopf = (kopf + 1) % RING_ANZAHL;
    uint8_t uid[10];
    int ln;
    c[lesung(uid, &ln)]++;
    n++;
    ringBild(kopf, 40);
    kopf = (kopf + 1) % RING_ANZAHL;
    if (millis() > naechstePruefung) {
      naechstePruefung += 10000;
      if (!chipOk()) chipFehler++;
    }
    if (millis() - letzteMinute >= 60000UL) {
      letzteMinute = millis();
      Serial.printf("RING;t_min=%lu;lesungen=%lu;ntag=%lu;slix=%lu;privat=%lu;leer=%lu;chip_fehler=%lu\n",
                    (unsigned long)((millis() - t0) / 60000UL), (unsigned long)n, (unsigned long)c[1],
                    (unsigned long)c[2], (unsigned long)c[3], (unsigned long)c[0], (unsigned long)chipFehler);
    }
    delay(40);
  }
  Serial.printf("RING_ENDE;lesungen=%lu;chip_fehler=%lu\n", (unsigned long)n, (unsigned long)chipFehler);
  neutral();
}

static void cmdUsbPullup(bool an) {
#ifdef HAT_USB_JTAG
  USB_SERIAL_JTAG.conf0.pad_pull_override = 1;
  USB_SERIAL_JTAG.conf0.dp_pullup = an ? 1 : 0;
  Serial.printf("USBPULLUP;dp_pullup=%d (Versuch; bei 'aus' trennt der Mac den ESP32. Zurueck: Stecker ziehen/Reset)\n", an);
#else
  (void)an;
  Serial.println("# usbpullup: Register-Header nicht vorhanden (Versuch entfaellt)");
#endif
}

static void cmdLog() {
  const uint32_t n = R.pos < RING_N ? R.pos : RING_N;
  Serial.printf("# letzte %lu von %lu Ereignissen (alt zuerst)\n", (unsigned long)n, (unsigned long)R.pos);
  for (uint32_t i = 0; i < n; i++) {
    const Ereignis& e = R.ev[(R.pos - n + i) % RING_N];
    char u[12];
    hex(u, e.uid4, 4);
    Serial.printf("LOG;nr=%lu;t_s=%lu;art=%u;ref26=0x%08lX;lesung=%s;uid4=%s;hall=%u\n",
                  (unsigned long)(R.pos - n + i + 1), (unsigned long)e.t, e.art, (unsigned long)e.ref,
                  lesName(e.les), u, e.pegel);
  }
  zaehlerZeile();
}

// ------------------------------------------------------------------ Befehlszeile
static void befehl(char* z) {
  char a[16] = "", b[16] = "";
  long x = 0, y = 0, w = 0, v = 0;
  const int n = sscanf(z, "%15s %15s", a, b);
  if (n < 1) return;
  auto zahl = [](const char* s) { return strtol(s, nullptr, 0); };
  // Zahlen hinter dem Befehlswort
  char* rest = z;
  while (*rest && *rest != ' ') rest++;
  const int m = sscanf(rest, "%ld %ld %ld %ld", &x, &y, &w, &v);

  if (!strcmp(a, "hilfe") || !strcmp(a, "help") || !strcmp(a, "?")) hilfe();
  else if (!strcmp(a, "info")) info();
  else if (!strcmp(a, "set") && n == 2) {
    const char* p = rest;
    while (*p == ' ') p++;
    while (*p && *p != ' ') p++;  // Name ueberspringen
    cmdSet(b, zahl(p));
  } else if (!strcmp(a, "wiederherstellen")) {
    pFon = prefs.getUChar("o_fon", pFon);
    pThr = prefs.getUChar("o_thr", pThr);
    pMode = prefs.getUChar("o_mode", pMode);
    n14.reset();
    eeSchreibeWennAnders(LPCD_FIELD_ON_TIME, pFon);
    eeSchreibeWennAnders(LPCD_THRESHOLD, pThr);
    eeSchreibeWennAnders(LPCD_REFVAL_GPO_CONTROL, pMode);
    speichereParameter();
    Serial.printf("# EEPROM wiederhergestellt: fon=0x%02X thr=0x%02X mode=%u\n", pFon, pThr, pMode);
  } else if (!strcmp(a, "reg") && n == 2) {
    uint32_t val = 0;
    n14.readRegister((uint8_t)strtol(b, nullptr, 16), &val);
    Serial.printf("REG;0x%02lX=0x%08lX\n", strtol(b, nullptr, 16), (unsigned long)val);
  } else if (!strcmp(a, "scan")) cmdScan(m >= 1 ? x : 5);
  else if (!strcmp(a, "auflege")) cmdAuflege(m >= 1 ? x : 10);
  else if (!strcmp(a, "feld")) cmdFeld(m >= 1 ? x : 10);
  else if (!strcmp(a, "lpcd")) cmdLpcd(m >= 1 ? x : 0);
  else if (!strcmp(a, "schwelle") && m >= 4) cmdSchwelle(x, y, w, v);
  else if (!strcmp(a, "schlaf")) {
    R.soak = 1;
    R.hbMin = m >= 1 ? x : 0;
    schlafen();
  } else if (!strcmp(a, "autostart") && n == 2) {
    prefs.putUChar("auto", !strcmp(b, "an") ? 1 : 0);
    Serial.printf("# autostart=%s (nach Stromanschluss laeuft 'schlaf' nach 10 s selbst, Taste in dem Fenster bricht ab)\n", b);
  } else if (!strcmp(a, "log")) cmdLog();
  else if (!strcmp(a, "zaehler")) zaehlerZeile();
  else if (!strcmp(a, "loeschen")) {
    memset(&R, 0, sizeof R);
    R.magic = RMAGIC;
    Serial.println("# Zaehler und Ereignisse geloescht");
  } else if (!strcmp(a, "pins")) cmdPins(m >= 1 ? x : 30);
  else if (!strcmp(a, "puls") && m >= 1) puls(x);
  else if (!strcmp(a, "serie") && m >= 1) cmdSerie(x, m >= 2 ? y : 20, m >= 3 ? w : 5);
  else if (!strcmp(a, "kurzlang") && m >= 3) cmdKurzLang(x, y, w);
  else if (!strcmp(a, "ring")) cmdRing(m >= 1 ? x : 1);
  else if (!strcmp(a, "neutral")) neutral();
  else if (!strcmp(a, "usbpullup") && n == 2) cmdUsbPullup(!strcmp(b, "an"));
  else Serial.println("# unbekannt oder Argumente fehlen: 'hilfe'");
}

// ------------------------------------------------------------------ Start
void setup() {
  const esp_sleep_wakeup_cause_t grund = esp_sleep_get_wakeup_cause();
  nachDemWecken();
  pinMode(PIN_PAD10, OUTPUT);
  digitalWrite(PIN_PAD10, LOW);  // PhotoMOS aus, bevor irgendetwas anderes passiert
  pinMode(PIN_RING_FET, OUTPUT);
  digitalWrite(PIN_RING_FET, LOW);
  pinMode(PIN_RING_SEL, OUTPUT);
  digitalWrite(PIN_RING_SEL, LOW);
  pinMode(PIN_IRQ, INPUT);
  pinMode(PIN_STROM_IN, INPUT);
  pinMode(PIN_VBUS, INPUT);
#if HALL_PULLUP_INTERN
  pinMode(PIN_HALL, INPUT_PULLUP);
#else
  pinMode(PIN_HALL, INPUT);
#endif
  Serial.begin(115200);
  prefs.begin("probe", false);
  if (R.magic != RMAGIC) {
    memset(&R, 0, sizeof R);
    R.magic = RMAGIC;
  }
  pFon = prefs.getUChar("fon", pFon);
  pThr = prefs.getUChar("thr", pThr);
  pMode = prefs.getUChar("mode", pMode);
  pCnt = prefs.getUShort("cnt", pCnt);
  R.boots++;

  n14.begin(PIN_SCK, PIN_MISO, PIN_MOSI, PIN_NSS);
  n15.begin(PIN_SCK, PIN_MISO, PIN_MOSI, PIN_NSS);
  const bool chip = chipOk();
  if (chip && !prefs.isKey("o_thr")) {  // Originalwerte einmalig merken
    prefs.putUChar("o_fon", eeLese(LPCD_FIELD_ON_TIME));
    prefs.putUChar("o_thr", eeLese(LPCD_THRESHOLD));
    prefs.putUChar("o_mode", eeLese(LPCD_REFVAL_GPO_CONTROL));
  }

  const bool wecken = grund == ESP_SLEEP_WAKEUP_EXT1 || grund == ESP_SLEEP_WAKEUP_EXT0 || grund == ESP_SLEEP_WAKEUP_TIMER;
  if (wecken && R.soak) {
    // Autonomer Dauerlauf: Ereignis eintragen, Fenster fuer den Mac, wieder schlafen.
    uint8_t art = 5;
    if (grund == ESP_SLEEP_WAKEUP_EXT1) art = 1;
    else if (grund == ESP_SLEEP_WAKEUP_EXT0) art = 3;
    else if (grund == ESP_SLEEP_WAKEUP_TIMER) art = 4;
    if (chip) ereignis(art, digitalRead(PIN_HALL), "");
    else ereignis(5, digitalRead(PIN_HALL), "chip_antwortet_nicht");
    if (hatHost()) Serial.println("# Dauerlauf: Taste in 4 s = Dauerlauf beenden");
    delay(1500);  // USB-CDC braucht einen Moment nach dem Wecken
    if (!warte(4000)) {
      schlafen();
    }
    R.soak = 0;
    Serial.println("# Dauerlauf beendet (Befehlszeile)");
  } else if (grund == ESP_SLEEP_WAKEUP_UNDEFINED && prefs.getUChar("auto", 0)) {
    delay(1500);
    Serial.println("# autostart: Dauerlauf beginnt in 10 s (Taste = abbrechen)");
    if (!warte(10000)) {
      R.soak = 1;
      schlafen();
    }
  }
  Serial.println("# lpcd_probe bereit ('hilfe'). Nur zum Messen; nach der Messung tobibox-reader wieder flashen.");
  info();
}

void loop() {
  static char zeile[80];
  static size_t len = 0;
  while (Serial.available()) {
    const int c = Serial.read();
    if (c == '\r' || c == '\n') {
      if (len) {
        zeile[len] = 0;
        len = 0;
        befehl(zeile);
      }
    } else if (len < sizeof zeile - 1) {
      zeile[len++] = (char)c;
    }
  }
  delay(2);
}
