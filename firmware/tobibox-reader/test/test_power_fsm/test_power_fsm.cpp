// Native Tests der Ein/Aus-Zustandsmaschine (power_fsm.h), Design ein-aus 4.1 bis 4.4.
#include <unity.h>

#include "power_fsm.h"

using namespace tobibox;

void setUp() {}
void tearDown() {}

static const Lage LEER{};
static Lage tobie(uint32_t k) { return Lage{true, k, false}; }
static Lage magnet() { return Lage{false, 0, true}; }

// Schlafende Box, VBUS tief, Tobie darf wecken.
static PowerFsm schlaf(uint32_t t0 = 0, const Lage& bezug = LEER) {
  PowerFsm f;
  f.boot(false, bezug, t0);
  f.cfg(true);
  return f;
}

// Läuft: per Hauptknopf geweckt (VBUS hoch, kein Strom am Eingang), PING.
static PowerFsm laeuft(uint32_t& t) {
  PowerFsm f = schlaf();
  f.vbus(true, 0);
  t = 100;
  f.ping(t);
  return f;
}

// ---- Wecken ----

void test_lpcd_neue_kennung_weckt_mit_pad_und_lauflicht() {
  PowerFsm f = schlaf();
  Aktion a = f.lpcd_irq(1000);
  TEST_ASSERT_TRUE(a.lese_anfordern);
  TEST_ASSERT_EQUAL(PowerState::Pruefen, f.state());
  a = f.lesung(Lesung::mit(42), 1010);
  TEST_ASSERT_TRUE(a.lauflicht_an);
  TEST_ASSERT_FALSE(a.pad_puls);  // erst nach 10 ms Prüfung (4.3)
  TEST_ASSERT_EQUAL(PowerState::Wecken, f.state());
  TEST_ASSERT_EQUAL(WeckGrund::Tobie, f.grund());
  TEST_ASSERT_FALSE(f.tick(1019, LEER).pad_puls);
  TEST_ASSERT_TRUE(f.tick(1020, LEER).pad_puls);
  TEST_ASSERT_FALSE(f.tick(1021, LEER).pad_puls);  // höchstens ein Puls je Versuch
}

// G1: liegt derselbe Tobie seit dem Ausschalten, weckt er nie.
void test_g1_gleiche_kennung_weckt_nicht() {
  PowerFsm f = schlaf(0, tobie(42));
  f.lpcd_irq(1000);
  Aktion a = f.lesung(Lesung::mit(42), 1010);
  TEST_ASSERT_FALSE(a.lauflicht_an);
  TEST_ASSERT_TRUE(a.tiefschlaf);
  TEST_ASSERT_TRUE(a.neu_abgleichen);
  TEST_ASSERT_TRUE(a.irq_loeschen);
  TEST_ASSERT_EQUAL(PowerState::Schlaf, f.state());
}

// Abheben und neu Auflegen weckt: leer setzt den Bezug, dieselbe Kennung weckt danach.
void test_abheben_und_neu_auflegen_weckt() {
  PowerFsm f = schlaf(0, tobie(42));
  f.lpcd_irq(1000);
  TEST_ASSERT_TRUE(f.lesung(Lesung::leer(), 1010).tiefschlaf);
  TEST_ASSERT_FALSE(f.rtc().bezug.tobie);
  f.lpcd_irq(2000);
  TEST_ASSERT_TRUE(f.lesung(Lesung::mit(42), 2010).lauflicht_an);
  TEST_ASSERT_EQUAL(PowerState::Wecken, f.state());
}

void test_andere_kennung_weckt() {
  PowerFsm f = schlaf(0, tobie(42));
  f.lpcd_irq(1000);
  TEST_ASSERT_TRUE(f.lesung(Lesung::mit(43), 1010).lauflicht_an);
}

void test_ohne_cfg_tobie_weckt_lpcd_nicht() {
  PowerFsm f;
  f.boot(false, LEER, 0);  // cfg tobie bleibt 0
  Aktion a = f.lpcd_irq(1000);
  TEST_ASSERT_FALSE(a.lese_anfordern);
  TEST_ASSERT_TRUE(a.tiefschlaf);
  TEST_ASSERT_EQUAL(PowerState::Schlaf, f.state());
}

void test_ungueltige_lesungen_lpcd_noise_nach_drei_im_fenster() {
  PowerFsm f = schlaf();
  uint32_t t = 1000;
  for (int i = 0; i < 2; ++i) {
    f.lpcd_irq(t);
    Aktion a = f.lesung(Lesung::ungueltig(), t + 5);
    TEST_ASSERT_EQUAL(PowerFehler::Keiner, a.fehler);
    TEST_ASSERT_TRUE(a.neu_abgleichen);
    TEST_ASSERT_EQUAL(PowerState::Schlaf, f.state());
    t += 2000;
  }
  f.lpcd_irq(t);
  TEST_ASSERT_EQUAL(PowerFehler::LpcdNoise, f.lesung(Lesung::ungueltig(), t + 5).fehler);
  // danach beginnt das Zählen neu
  t += 2000;
  f.lpcd_irq(t);
  TEST_ASSERT_EQUAL(PowerFehler::Keiner, f.lesung(Lesung::ungueltig(), t + 5).fehler);
}

void test_ungueltige_lesungen_ausserhalb_fenster_zaehlen_nicht() {
  PowerFsm f = schlaf();
  uint32_t t = 1000;
  for (int i = 0; i < 4; ++i) {
    f.lpcd_irq(t);
    TEST_ASSERT_EQUAL(PowerFehler::Keiner, f.lesung(Lesung::ungueltig(), t).fehler);
    t += 6000;  // 12 s zwischen erster und dritter: Fenster abgelaufen
  }
}

void test_hall_magnet_weckt_ohne_lesung() {
  PowerFsm f = schlaf();
  Aktion a = f.hall(true, 1000);
  TEST_ASSERT_TRUE(a.lauflicht_an);
  TEST_ASSERT_EQUAL(WeckGrund::Magnet, f.grund());
  TEST_ASSERT_EQUAL(PowerState::Wecken, f.state());
}

void test_hall_magnet_weg_schaerft_auf_da_und_schlaeft_weiter() {
  PowerFsm f = schlaf(0, magnet());
  Aktion a = f.hall(false, 1000);
  TEST_ASSERT_FALSE(a.lauflicht_an);
  TEST_ASSERT_TRUE(a.tiefschlaf);
  TEST_ASSERT_EQUAL(HallScharf::Da, a.hall);
  TEST_ASSERT_FALSE(f.rtc().bezug.magnet);
  TEST_ASSERT_TRUE(f.hall(true, 2000).lauflicht_an);  // der nächste Magnet weckt
}

void test_boot_magnet_liegt_hall_scharf_auf_weg() {
  PowerFsm f;
  Aktion a = f.boot(false, magnet(), 0);
  TEST_ASSERT_EQUAL(HallScharf::Weg, a.hall);
}

void test_strom_steigt_weckt_und_pulst() {
  PowerFsm f = schlaf();
  Aktion a = f.strom(true, 500);
  TEST_ASSERT_TRUE(a.lauflicht_an);
  TEST_ASSERT_EQUAL(WeckGrund::Strom, f.grund());
  TEST_ASSERT_TRUE(f.tick(510, LEER).pad_puls);
}

void test_hauptknopf_vbus_hoch_weckt_ohne_pad() {
  PowerFsm f = schlaf();
  Aktion a = f.vbus(true, 500);
  TEST_ASSERT_TRUE(a.lauflicht_an);
  TEST_ASSERT_EQUAL(WeckGrund::Extern, f.grund());
  TEST_ASSERT_FALSE(f.tick(520, LEER).pad_puls);
}

void test_reset_mit_vbus_hoch_pulst_nie_und_kein_lauflicht() {
  PowerFsm f;
  Aktion a = f.boot(true, tobie(1), 0);
  TEST_ASSERT_FALSE(a.lauflicht_an);
  TEST_ASSERT_EQUAL(WeckGrund::Reset, f.grund());
  TEST_ASSERT_EQUAL(PowerState::Wecken, f.state());
  for (uint32_t t = 0; t < 5000; t += 10) TEST_ASSERT_FALSE(f.tick(t, LEER).pad_puls);
  TEST_ASSERT_TRUE(f.ping(5000).wake_melden);
  TEST_ASSERT_EQUAL(PowerState::Laeuft, f.state());
}

// ---- Pad-Regeln (4.3) ----

void test_pad_kein_puls_wenn_vbus_in_der_pruefzeit_hochkommt() {
  PowerFsm f = schlaf();
  f.strom(true, 0);
  f.vbus(true, 5);  // Pi läuft schon (z. B. Knopf gleichzeitig)
  TEST_ASSERT_FALSE(f.tick(10, LEER).pad_puls);
  TEST_ASSERT_FALSE(f.tick(50, LEER).pad_puls);
}

void test_pad_ohne_antwort_pad_pulse_und_zweiter_versuch_nach_10s() {
  PowerFsm f = schlaf();
  f.strom(true, 0);
  TEST_ASSERT_TRUE(f.tick(10, LEER).pad_puls);
  TEST_ASSERT_EQUAL(PowerFehler::Keiner, f.tick(2009, LEER).fehler);
  TEST_ASSERT_EQUAL(PowerFehler::PadPulse, f.tick(2010, LEER).fehler);
  TEST_ASSERT_EQUAL(PowerFehler::Keiner, f.tick(2020, LEER).fehler);  // nur einmal melden
  TEST_ASSERT_FALSE(f.tick(10009, LEER).pad_puls);
  f.tick(10010, LEER);  // plant den zweiten Versuch (10 s nach dem ersten Puls)
  TEST_ASSERT_TRUE(f.tick(10020, LEER).pad_puls);
  // kein dritter
  for (uint32_t t = 10030; t < 30000; t += 100) TEST_ASSERT_FALSE(f.tick(t, LEER).pad_puls);
}

void test_pad_zweiter_versuch_entfaellt_wenn_vbus_kam() {
  PowerFsm f = schlaf();
  f.strom(true, 0);
  f.tick(10, LEER);
  f.vbus(true, 1500);
  for (uint32_t t = 1500; t < 20000; t += 100) {
    Aktion a = f.tick(t, LEER);
    TEST_ASSERT_FALSE(a.pad_puls);
    TEST_ASSERT_EQUAL(PowerFehler::Keiner, a.fehler);
  }
}

// ---- Wecken, PING, Ring ----

void test_ping_wake_melden_einmal() {
  PowerFsm f = schlaf();
  f.vbus(true, 0);
  Aktion a = f.ping(2000);
  TEST_ASSERT_TRUE(a.wake_melden);
  TEST_ASSERT_EQUAL(PowerState::Laeuft, f.state());
  TEST_ASSERT_FALSE(f.ping(2200).wake_melden);
}

void test_kein_ping_30s_host_timeout_ohne_host() {
  PowerFsm f = schlaf();
  f.vbus(true, 0);
  TEST_ASSERT_EQUAL(PowerFehler::Keiner, f.tick(29999, LEER).fehler);
  Aktion a = f.tick(30000, LEER);
  TEST_ASSERT_EQUAL(PowerFehler::HostTimeout, a.fehler);
  TEST_ASSERT_TRUE(a.lauflicht_aus);
  TEST_ASSERT_TRUE(a.ring_neutral);
  TEST_ASSERT_EQUAL(PowerState::OhneHost, f.state());
  // OHNE_HOST: Tobie weckt nicht; VBUS weg (3 s) -> Schlaf
  TEST_ASSERT_FALSE(f.lpcd_irq(31000).lese_anfordern);
  f.vbus(false, 40000);
  TEST_ASSERT_EQUAL(PowerState::OhneHost, f.state());
  TEST_ASSERT_TRUE(f.tick(43000, LEER).tiefschlaf);
  TEST_ASSERT_EQUAL(PowerState::Schlaf, f.state());
}

// Pad wirkt nie (VBUS kommt nie): host_timeout, dann Schlaf. Liegt dabei noch Strom an,
// weckt Z04 erneut (neuer Versuch mit neuem Puls); offen: E10 (Zwangs-Aus).
void test_pad_ohne_je_vbus_endet_in_ohne_host_dann_schlaf() {
  PowerFsm f = schlaf();
  f.hall(true, 0);  // Magnet weckt, kein Strom am Eingang
  f.tick(10, LEER);
  TEST_ASSERT_EQUAL(PowerFehler::HostTimeout, f.tick(30000, LEER).fehler);
  TEST_ASSERT_EQUAL(PowerState::OhneHost, f.state());
  TEST_ASSERT_TRUE(f.tick(30001, LEER).tiefschlaf);  // VBUS seit 30 s tief
  TEST_ASSERT_EQUAL(PowerState::Schlaf, f.state());
}

void test_pad_ohne_je_vbus_mit_strom_weckt_erneut() {
  PowerFsm f = schlaf();
  f.strom(true, 0);
  f.tick(10, LEER);
  f.tick(30000, LEER);  // host_timeout
  Aktion a = f.tick(30001, LEER);
  TEST_ASSERT_TRUE(a.lauflicht_an);
  TEST_ASSERT_EQUAL(PowerState::Wecken, f.state());
  TEST_ASSERT_TRUE(f.tick(30011, LEER).pad_puls);
}

void test_ring_pi_beendet_lauflicht_und_antwortet() {
  PowerFsm f = schlaf();
  f.vbus(true, 0);
  f.ping(1000);
  Aktion a = f.ring_pi(true, 2000);
  TEST_ASSERT_TRUE(a.lauflicht_aus);
  TEST_ASSERT_TRUE(a.ring_pi_ok);
  TEST_ASSERT_EQUAL(RingZiel::Pi, a.ring);
  TEST_ASSERT_FALSE(f.lauflicht());
  a = f.ring_pi(false, 3000);
  TEST_ASSERT_FALSE(a.lauflicht_aus);  // schon aus
  TEST_ASSERT_EQUAL(RingZiel::Neutral, a.ring);
}

void test_kein_ring_pi_30s_lauflicht_aus_weiche_neutral() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  TEST_ASSERT_FALSE(f.tick(29999, LEER).lauflicht_aus);
  Aktion a = f.tick(30000, LEER);
  TEST_ASSERT_TRUE(a.lauflicht_aus);
  TEST_ASSERT_TRUE(a.ring_neutral);
  TEST_ASSERT_EQUAL(PowerState::Laeuft, f.state());
  TEST_ASSERT_FALSE(f.tick(30100, LEER).lauflicht_aus);
}

void test_vbus_weg_schaltet_ring_sofort_ab() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  Aktion a = f.vbus(false, 5000);
  TEST_ASSERT_TRUE(a.ring_neutral);
  TEST_ASSERT_EQUAL(PowerState::Laeuft, f.state());  // schlafen erst nach 3 s
}

// ---- Laeuft -> Abschalten -> Schlaf ----

void test_sleep_dann_vbus_3s_tief_schlaeft_mit_bezug() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  Aktion a = f.sleep(0, 3600, tobie(7), 10000);
  TEST_ASSERT_TRUE(a.ring_neutral);
  TEST_ASSERT_EQUAL(PowerState::Abschalten, f.state());
  TEST_ASSERT_TRUE(f.rtc().bezug.tobie);
  f.vbus(false, 12000);
  TEST_ASSERT_FALSE(f.tick(14999, tobie(7)).tiefschlaf);
  a = f.tick(15000, tobie(7));
  TEST_ASSERT_TRUE(a.tiefschlaf);
  TEST_ASSERT_TRUE(a.neu_abgleichen);
  TEST_ASSERT_TRUE(a.irq_loeschen);
  TEST_ASSERT_EQUAL(PowerState::Schlaf, f.state());
  // G1: derselbe Tobie weckt danach nicht
  f.lpcd_irq(20000);
  TEST_ASSERT_FALSE(f.lesung(Lesung::mit(7), 20010).lauflicht_an);
}

void test_vbus_prellen_startet_zaehler_neu() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.sleep(0, 0, LEER, 10000);
  f.vbus(false, 11000);
  f.vbus(true, 13000);
  f.vbus(false, 13500);
  TEST_ASSERT_FALSE(f.tick(16000, LEER).tiefschlaf);
  TEST_ASSERT_TRUE(f.tick(16500, LEER).tiefschlaf);
}

void test_sleep_ignoriert_ausserhalb_laeuft() {
  PowerFsm f = schlaf();
  TEST_ASSERT_EQUAL(PowerState::Schlaf, f.state());
  f.sleep(0, 0, LEER, 1000);
  TEST_ASSERT_EQUAL(PowerState::Schlaf, f.state());
}

// G4: Tobie wird während des Herunterfahrens gewechselt.
void test_g4_tobie_waehrend_abschalten_gewechselt_weckt_sofort() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.sleep(0, 0, tobie(7), 10000);
  f.vbus(false, 12000);
  Aktion a = f.tick(15000, tobie(8));
  TEST_ASSERT_FALSE(a.tiefschlaf);
  TEST_ASSERT_TRUE(a.lauflicht_an);
  TEST_ASSERT_EQUAL(WeckGrund::Tobie, f.grund());
  TEST_ASSERT_EQUAL(PowerState::Wecken, f.state());
  TEST_ASSERT_TRUE(f.tick(15010, tobie(8)).pad_puls);
}

void test_g4_tobie_aufgelegt_waehrend_abschalten_weckt() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.sleep(0, 0, LEER, 10000);
  f.vbus(false, 12000);
  TEST_ASSERT_TRUE(f.tick(15000, tobie(9)).lauflicht_an);
}

void test_g4_tobie_abgehoben_waehrend_abschalten_schlaeft() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.sleep(0, 0, tobie(7), 10000);
  f.vbus(false, 12000);
  Aktion a = f.tick(15000, LEER);
  TEST_ASSERT_TRUE(a.tiefschlaf);
  TEST_ASSERT_FALSE(f.rtc().bezug.tobie);
}

void test_g4_magnet_waehrend_abschalten_weckt() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.sleep(0, 0, LEER, 10000);
  f.vbus(false, 12000);
  TEST_ASSERT_TRUE(f.tick(15000, magnet()).lauflicht_an);
  TEST_ASSERT_EQUAL(WeckGrund::Magnet, f.grund());
}

void test_g4_ohne_cfg_tobie_kein_wecken_nach_tiefstand() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.cfg(false);  // Pi setzt tobie=0 vor dem Tiefstand-Aus (Z05)
  f.sleep(0, 0, LEER, 10000);
  f.vbus(false, 12000);
  Aktion a = f.tick(15000, tobie(9));
  TEST_ASSERT_TRUE(a.tiefschlaf);
}

// Z04: Strom kommt beim Herunterfahren.
void test_strom_liegt_beim_einschlafen_an_weckt_statt_schlafen() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.strom(true, 5000);  // keine steigende Flanke im Schlaf: Wert ist schon "bekannt hoch"
  f.sleep(0, 0, LEER, 10000);
  f.vbus(false, 12000);
  Aktion a = f.tick(15000, LEER);
  TEST_ASSERT_FALSE(a.tiefschlaf);
  TEST_ASSERT_TRUE(a.lauflicht_an);
  TEST_ASSERT_EQUAL(WeckGrund::Strom, f.grund());
  TEST_ASSERT_TRUE(f.tick(15010, LEER).pad_puls);
}

void test_sleep_aborted_nach_90s() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.sleep(0, 0, LEER, 10000);
  TEST_ASSERT_EQUAL(PowerFehler::Keiner, f.tick(99999, LEER).fehler);
  Aktion a = f.tick(100000, LEER);
  TEST_ASSERT_EQUAL(PowerFehler::SleepAborted, a.fehler);
  TEST_ASSERT_EQUAL(PowerState::Laeuft, f.state());
  // danach geht SLEEP wieder
  f.sleep(0, 0, LEER, 101000);
  TEST_ASSERT_EQUAL(PowerState::Abschalten, f.state());
}

void test_sleep_aborted_nicht_wenn_vbus_vorher_weg() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.sleep(0, 0, LEER, 10000);
  f.vbus(false, 40000);
  TEST_ASSERT_TRUE(f.tick(43000, LEER).tiefschlaf);
}

void test_harter_poweroff_ohne_sleep_schlaeft_nach_3s() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.vbus(false, 5000);
  TEST_ASSERT_FALSE(f.tick(7999, tobie(3)).tiefschlaf);
  Aktion a = f.tick(8000, tobie(3));
  TEST_ASSERT_TRUE(a.tiefschlaf);
  TEST_ASSERT_TRUE(f.rtc().bezug.tobie);  // Bezug := jetzt, kein Wecken (G1)
}

void test_vbus_weg_waehrend_wecken_schlaeft_erst_wenn_gesehen() {
  PowerFsm f = schlaf();
  f.hall(true, 0);
  // VBUS war nie hoch: 3 s tief reichen nicht für Schlaf (Pad-Puls läuft, Pi bootet noch)
  TEST_ASSERT_FALSE(f.tick(3500, LEER).tiefschlaf);
  f.vbus(true, 4000);
  f.vbus(false, 5000);
  TEST_ASSERT_TRUE(f.tick(8000, LEER).tiefschlaf);
  TEST_ASSERT_EQUAL(PowerState::Schlaf, f.state());
}

// ---- Lauflicht-Helligkeit (3.2) ----

void test_lauflicht_prozent_fenster() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.sleep(100, 1000, LEER, 10000);
  TEST_ASSERT_EQUAL_UINT8(RING_WECK_GEDIMMT, f.lauflicht_prozent(99, true));
  TEST_ASSERT_EQUAL_UINT8(RING_WECK_HELL, f.lauflicht_prozent(100, true));
  TEST_ASSERT_EQUAL_UINT8(RING_WECK_HELL, f.lauflicht_prozent(999, true));
  TEST_ASSERT_EQUAL_UINT8(RING_WECK_GEDIMMT, f.lauflicht_prozent(1000, true));
  TEST_ASSERT_EQUAL_UINT8(RING_WECK_GEDIMMT, f.lauflicht_prozent(500, false));  // Uhr unsicher
}

void test_lauflicht_prozent_ohne_angabe_gedimmt() {
  PowerFsm f;
  TEST_ASSERT_EQUAL_UINT8(RING_WECK_GEDIMMT, f.lauflicht_prozent(0, true));
}

void test_restore_nach_tiefschlaf_behaelt_bezug_und_hell() {
  uint32_t t;
  PowerFsm f = laeuft(t);
  f.sleep(0, 600, tobie(7), 10000);
  f.vbus(false, 12000);
  f.tick(15000, tobie(7));
  Rtc r = f.rtc();
  PowerFsm g;
  g.restore(r, false, 0);
  TEST_ASSERT_EQUAL(PowerState::Schlaf, g.state());
  g.lpcd_irq(100);
  TEST_ASSERT_FALSE(g.lesung(Lesung::mit(7), 110).lauflicht_an);
  TEST_ASSERT_EQUAL_UINT8(RING_WECK_HELL, g.lauflicht_prozent(10, true));
}

void test_zeit_ueberlauf_pad() {
  PowerFsm f = schlaf();
  f.strom(true, 0xFFFFFFF0u);
  TEST_ASSERT_FALSE(f.tick(0xFFFFFFF5u, LEER).pad_puls);
  TEST_ASSERT_TRUE(f.tick(0xFFFFFFFFu, LEER).pad_puls);  // 15 ms nach dem Wecken
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_lpcd_neue_kennung_weckt_mit_pad_und_lauflicht);
  RUN_TEST(test_g1_gleiche_kennung_weckt_nicht);
  RUN_TEST(test_abheben_und_neu_auflegen_weckt);
  RUN_TEST(test_andere_kennung_weckt);
  RUN_TEST(test_ohne_cfg_tobie_weckt_lpcd_nicht);
  RUN_TEST(test_ungueltige_lesungen_lpcd_noise_nach_drei_im_fenster);
  RUN_TEST(test_ungueltige_lesungen_ausserhalb_fenster_zaehlen_nicht);
  RUN_TEST(test_hall_magnet_weckt_ohne_lesung);
  RUN_TEST(test_hall_magnet_weg_schaerft_auf_da_und_schlaeft_weiter);
  RUN_TEST(test_boot_magnet_liegt_hall_scharf_auf_weg);
  RUN_TEST(test_strom_steigt_weckt_und_pulst);
  RUN_TEST(test_hauptknopf_vbus_hoch_weckt_ohne_pad);
  RUN_TEST(test_reset_mit_vbus_hoch_pulst_nie_und_kein_lauflicht);
  RUN_TEST(test_pad_kein_puls_wenn_vbus_in_der_pruefzeit_hochkommt);
  RUN_TEST(test_pad_ohne_antwort_pad_pulse_und_zweiter_versuch_nach_10s);
  RUN_TEST(test_pad_zweiter_versuch_entfaellt_wenn_vbus_kam);
  RUN_TEST(test_ping_wake_melden_einmal);
  RUN_TEST(test_kein_ping_30s_host_timeout_ohne_host);
  RUN_TEST(test_pad_ohne_je_vbus_endet_in_ohne_host_dann_schlaf);
  RUN_TEST(test_pad_ohne_je_vbus_mit_strom_weckt_erneut);
  RUN_TEST(test_ring_pi_beendet_lauflicht_und_antwortet);
  RUN_TEST(test_kein_ring_pi_30s_lauflicht_aus_weiche_neutral);
  RUN_TEST(test_vbus_weg_schaltet_ring_sofort_ab);
  RUN_TEST(test_sleep_dann_vbus_3s_tief_schlaeft_mit_bezug);
  RUN_TEST(test_vbus_prellen_startet_zaehler_neu);
  RUN_TEST(test_sleep_ignoriert_ausserhalb_laeuft);
  RUN_TEST(test_g4_tobie_waehrend_abschalten_gewechselt_weckt_sofort);
  RUN_TEST(test_g4_tobie_aufgelegt_waehrend_abschalten_weckt);
  RUN_TEST(test_g4_tobie_abgehoben_waehrend_abschalten_schlaeft);
  RUN_TEST(test_g4_magnet_waehrend_abschalten_weckt);
  RUN_TEST(test_g4_ohne_cfg_tobie_kein_wecken_nach_tiefstand);
  RUN_TEST(test_strom_liegt_beim_einschlafen_an_weckt_statt_schlafen);
  RUN_TEST(test_sleep_aborted_nach_90s);
  RUN_TEST(test_sleep_aborted_nicht_wenn_vbus_vorher_weg);
  RUN_TEST(test_harter_poweroff_ohne_sleep_schlaeft_nach_3s);
  RUN_TEST(test_vbus_weg_waehrend_wecken_schlaeft_erst_wenn_gesehen);
  RUN_TEST(test_lauflicht_prozent_fenster);
  RUN_TEST(test_lauflicht_prozent_ohne_angabe_gedimmt);
  RUN_TEST(test_restore_nach_tiefschlaf_behaelt_bezug_und_hell);
  RUN_TEST(test_zeit_ueberlauf_pad);
  return UNITY_END();
}
