// Native Tests der Entprellung von STROM_IN (strom.h).
#include <unity.h>

#include "strom.h"

using namespace tobibox;

void setUp() {}
void tearDown() {}

void test_unknown_until_stable_high() {
  StromDebouncer d;
  d.begin(true, 1000);
  TEST_ASSERT_FALSE(d.known());
  TEST_ASSERT_FALSE(d.update(true, 1199));
  TEST_ASSERT_TRUE(d.update(true, 1200));
  TEST_ASSERT_TRUE(d.known());
  TEST_ASSERT_TRUE(d.value());
  TEST_ASSERT_FALSE(d.update(true, 9000));  // keine Wiederholung
}

void test_unknown_until_stable_low() {
  StromDebouncer d;
  d.begin(false, 0);
  TEST_ASSERT_FALSE(d.update(false, 999));
  TEST_ASSERT_TRUE(d.update(false, 1000));
  TEST_ASSERT_TRUE(d.known());
  TEST_ASSERT_FALSE(d.value());
}

void test_glitch_restarts_timer() {
  StromDebouncer d;
  d.begin(true, 0);
  TEST_ASSERT_FALSE(d.update(true, 150));
  TEST_ASSERT_FALSE(d.update(false, 160));  // Wackler
  TEST_ASSERT_FALSE(d.update(true, 170));
  TEST_ASSERT_FALSE(d.update(true, 369));   // 199 ms seit dem letzten Wechsel
  TEST_ASSERT_TRUE(d.update(true, 370));
}

void test_known_value_ignores_short_dips_and_changes_after_hold() {
  StromDebouncer d;
  d.force(true);
  TEST_ASSERT_FALSE(d.update(false, 100));
  TEST_ASSERT_FALSE(d.update(false, 1099));
  TEST_ASSERT_FALSE(d.update(true, 1100));  // zurueck: Wert bleibt 1
  TEST_ASSERT_TRUE(d.value());
  TEST_ASSERT_FALSE(d.update(false, 2000));
  TEST_ASSERT_TRUE(d.update(false, 3000));
  TEST_ASSERT_FALSE(d.value());
}

void test_clock_wraparound() {
  StromDebouncer d;
  d.begin(true, 0xFFFFFF00u);
  TEST_ASSERT_FALSE(d.update(true, 0xFFFFFFC0u));
  TEST_ASSERT_TRUE(d.update(true, 0x000000C8u));  // 200 ms nach Beginn
}

int main(int, char**) {
  UNITY_BEGIN();
  RUN_TEST(test_unknown_until_stable_high);
  RUN_TEST(test_unknown_until_stable_low);
  RUN_TEST(test_glitch_restarts_timer);
  RUN_TEST(test_known_value_ignores_short_dips_and_changes_after_hold);
  RUN_TEST(test_clock_wraparound);
  return UNITY_END();
}
