// Native Tests des Lauflichts (lauflicht.h), Vergleich mit box/src/tobibox/led.py.
#include <unity.h>

#include "lauflicht.h"

using namespace tobibox;

void setUp() {}
void tearDown() {}

static size_t zaehle_hell(const Rgb* l) {
  size_t n = 0;
  for (size_t i = 0; i < RING_LEDS; ++i) n += (l[i].r || l[i].g || l[i].b);
  return n;
}

void test_kopf_laeuft_eine_runde_je_sekunde() {
  TEST_ASSERT_EQUAL(0, Lauflicht::kopf(0));
  TEST_ASSERT_EQUAL(0, Lauflicht::kopf(24));
  TEST_ASSERT_EQUAL(1, Lauflicht::kopf(25));
  TEST_ASSERT_EQUAL(20, Lauflicht::kopf(500));
  TEST_ASSERT_EQUAL(39, Lauflicht::kopf(999));
  TEST_ASSERT_EQUAL(0, Lauflicht::kopf(1000));
  TEST_ASSERT_EQUAL(20, Lauflicht::kopf(30500));
}

void test_bild_kopf_voll_schweif_klingt_ab() {
  Rgb l[RING_LEDS];
  Lauflicht::bild(500, l);  // Kopf auf 20
  TEST_ASSERT_EQUAL(KOMET_LAENGE, zaehle_hell(l));
  TEST_ASSERT_EQUAL_UINT8(255, l[20].r);
  TEST_ASSERT_EQUAL_UINT8(200, l[20].g);
  TEST_ASSERT_EQUAL_UINT8(120, l[20].b);
  TEST_ASSERT_EQUAL_UINT8(230, l[19].r);  // 255 * 0,9 = 229,5 -> 230
  TEST_ASSERT_EQUAL_UINT8(180, l[19].g);
  TEST_ASSERT_EQUAL_UINT8(108, l[19].b);
  TEST_ASSERT_EQUAL_UINT8(25, l[11].r);   // 255 * (1 - 9/10) = 25,49999 (wie Python)
  TEST_ASSERT_EQUAL_UINT8(0, l[10].r);
  TEST_ASSERT_EQUAL_UINT8(0, l[21].r);
  for (size_t i = 1; i < KOMET_LAENGE; ++i) TEST_ASSERT_TRUE(l[20 - i].r < l[20 - i + 1].r);
}

void test_schweif_umbruch_am_ringanfang() {
  Rgb l[RING_LEDS];
  Lauflicht::bild(50, l);  // Kopf auf 2
  TEST_ASSERT_EQUAL_UINT8(255, l[2].r);
  TEST_ASSERT_TRUE(l[39].r > 0);  // Schweif läuft über den Anfang
  TEST_ASSERT_TRUE(l[33].r > 0);  // Schweif reicht 9 LEDs zurück
  TEST_ASSERT_EQUAL_UINT8(0, l[32].r);
  TEST_ASSERT_EQUAL(KOMET_LAENGE, zaehle_hell(l));
}

void test_zeit_ueberlauf_ohne_absturz() {
  Rgb l[RING_LEDS];
  Lauflicht::bild(0xFFFFFFFFu, l);
  TEST_ASSERT_EQUAL(KOMET_LAENGE, zaehle_hell(l));
}

void test_rahmen_bei_deckel_25_prozent() {
  Rgb l[RING_LEDS];
  Lauflicht::bild(0, l);
  uint8_t buf[APA102_BYTES];
  TEST_ASSERT_EQUAL(APA102_BYTES, Lauflicht::apa102(l, 25.0f, buf, sizeof buf));
  TEST_ASSERT_EQUAL(167, APA102_BYTES);
  TEST_ASSERT_EQUAL(8, APA102_DECKEL);
  for (int i = 0; i < 4; ++i) TEST_ASSERT_EQUAL_HEX8(0x00, buf[i]);
  // Python: ziel = 7,75, hell = 8, skala = 0,96875; Kopf auf LED 0: B,G,R = 116, 194, 247
  TEST_ASSERT_EQUAL_HEX8(0xE8, buf[4]);
  TEST_ASSERT_EQUAL_UINT8(116, buf[5]);
  TEST_ASSERT_EQUAL_UINT8(194, buf[6]);
  TEST_ASSERT_EQUAL_UINT8(247, buf[7]);
  // Schwarze LEDs bleiben schwarz, Helligkeitsbits bleiben gesetzt
  TEST_ASSERT_EQUAL_HEX8(0xE8, buf[4 + 4 * 20]);
  TEST_ASSERT_EQUAL_UINT8(0, buf[5 + 4 * 20]);
  for (size_t i = 4 + 4 * RING_LEDS; i < APA102_BYTES; ++i) TEST_ASSERT_EQUAL_HEX8(0xFF, buf[i]);
}

void test_rahmen_klemmt_auf_deckel() {
  Rgb l[RING_LEDS];
  Lauflicht::bild(0, l);
  uint8_t a[APA102_BYTES], b[APA102_BYTES];
  Lauflicht::apa102(l, 25.0f, a, sizeof a);
  Lauflicht::apa102(l, 100.0f, b, sizeof b);
  TEST_ASSERT_EQUAL_MEMORY(a, b, APA102_BYTES);
}

void test_rahmen_gedimmt_5_prozent() {
  Rgb l[RING_LEDS];
  Lauflicht::bild(0, l);
  uint8_t buf[APA102_BYTES];
  Lauflicht::apa102(l, 5.0f, buf, sizeof buf);
  // ziel = 1,55, hell = 2, skala = 0,775: R 255 -> 198, G 200 -> 155, B 120 -> 93
  TEST_ASSERT_EQUAL_HEX8(0xE2, buf[4]);
  TEST_ASSERT_EQUAL_UINT8(93, buf[5]);
  TEST_ASSERT_EQUAL_UINT8(155, buf[6]);
  TEST_ASSERT_EQUAL_UINT8(198, buf[7]);
}

void test_rahmen_aus_bei_null_und_kleiner_puffer() {
  Rgb l[RING_LEDS];
  Lauflicht::bild(0, l);
  uint8_t buf[APA102_BYTES];
  Lauflicht::apa102(l, 0.0f, buf, sizeof buf);
  for (size_t i = 0; i < RING_LEDS; ++i) {
    TEST_ASSERT_EQUAL_HEX8(0xE0, buf[4 + 4 * i]);
    TEST_ASSERT_EQUAL_UINT8(0, buf[5 + 4 * i] | buf[6 + 4 * i] | buf[7 + 4 * i]);
  }
  TEST_ASSERT_EQUAL(0, Lauflicht::apa102(l, 25.0f, buf, APA102_BYTES - 1));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_kopf_laeuft_eine_runde_je_sekunde);
  RUN_TEST(test_bild_kopf_voll_schweif_klingt_ab);
  RUN_TEST(test_schweif_umbruch_am_ringanfang);
  RUN_TEST(test_zeit_ueberlauf_ohne_absturz);
  RUN_TEST(test_rahmen_bei_deckel_25_prozent);
  RUN_TEST(test_rahmen_klemmt_auf_deckel);
  RUN_TEST(test_rahmen_gedimmt_5_prozent);
  RUN_TEST(test_rahmen_aus_bei_null_und_kleiner_puffer);
  return UNITY_END();
}
