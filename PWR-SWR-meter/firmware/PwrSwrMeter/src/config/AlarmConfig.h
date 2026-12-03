/**
 * @file        AlarmConfig.h
 * @brief       Firmware SWR alarm defaults and limits. The hardware alarm (LM339 + RV301)
 *              works independently; these settings only drive the firmware alarm path.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <stdint.h>

constexpr float SWR_ALARM_DEFAULT = 2.5f;
constexpr float SWR_ALARM_MIN = 1.3f;
constexpr float SWR_ALARM_MAX = 5.0f;
constexpr float SWR_ALARM_STEP = 0.1f;

constexpr float ALARM_MIN_POWER_DEFAULT_W = 1.0f;   // no alarm below this forward power
constexpr float ALARM_MIN_POWER_MIN_W = 0.2f;
constexpr float ALARM_MIN_POWER_MAX_W = 10.0f;
constexpr float ALARM_MIN_POWER_STEP_W = 0.1f;

constexpr float OVERPOWER_ALARM_W = 55.0f;          // forward power above the board rating

constexpr uint32_t ALARM_DEBOUNCE_MS = 250UL;       // condition must last this long
constexpr uint32_t ALARM_HOLD_MS = 2000UL;          // alarm stays on after the condition clears
constexpr uint32_t BUZZER_BEEP_ON_MS = 180UL;
constexpr uint32_t BUZZER_BEEP_OFF_MS = 120UL;

constexpr bool BUZZER_DEFAULT_ENABLED = true;
constexpr bool FAULT_DEFAULT_ENABLED = true;
constexpr bool PEAK_HOLD_DEFAULT_ENABLED = true;
