// Zeitkonstanten und Grenzen der Ein/Aus-Logik (power_fsm.h, lauflicht.h).
// Quelle: docs/egm/ein-aus/design_draft.md, Abschnitt 3.2 und 4.1 bis 4.5.
// Bewusst NICHT in timing.h: Die Namen dort sind an reader-v1.md Abschnitt 10
// gebunden; diese hier kommen erst mit den Verträgen E2-0 (Schritt 2) hinein.
// Mit [Schätzung] markierte Werte stehen unter Vorbehalt der Messungen M1 bis M15.
#pragma once

#include <cstdint>

// VBUS (5 V des Pi) muss so lange tief sein, bevor der ESP32 schläft; Prellen startet neu.
constexpr uint32_t VBUS_WEG_ENTPRELL_MS = 3000;
// Nach SLEEP: so lange darf VBUS noch hoch sein, dann ERR sleep_aborted.
constexpr uint32_t SLEEP_WARTEN_S = 90;
// Lauflicht beim Wecken endet spätestens so lange nach dem Wecken; ohne PING: host_timeout.
constexpr uint32_t WECK_LAUFLICHT_MAX_S = 30;

// Pad 10 (4.3): VBUS wird unmittelbar vor und so lange nach der Lesung geprüft.
constexpr uint32_t PAD_PRUEF_NACH_MS = 10;
// Kommt so lange nach dem Puls kein 5 V: ERR pad_pulse.
constexpr uint32_t PAD_ANTWORT_MS = 2000;
// Zweiter Versuch frühestens so lange nach dem ersten Puls; mehr als zwei Pulse je Wecken gibt es nicht.
constexpr uint32_t PAD_WIEDERHOLUNG_MS = 10000;
constexpr uint8_t PAD_PULSE_MAX = 2;

// Hand und Metall (ungültige Lesung nach LPCD): so viele in diesem Fenster, dann ERR lpcd_noise.
constexpr uint8_t LPCD_FALSCH_MAX = 3;
// [Schätzung] Auslegung von "3 in 10 s": Fenster 10 s, Zähler beginnt mit der ersten ungültigen Lesung.
constexpr uint32_t LPCD_FALSCH_FENSTER_MS = 10000;

// Ring (3.2): Deckel gilt auch im ESP32, Lauflicht tags / nachts.
constexpr uint8_t RING_DECKEL_PROZENT = 25;
constexpr uint8_t RING_WECK_HELL = 25;
constexpr uint8_t RING_WECK_GEDIMMT = 5;  // [Schätzung], Wert nach Messung M14
