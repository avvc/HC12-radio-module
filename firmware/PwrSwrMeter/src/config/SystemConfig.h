/**
 * @file        SystemConfig.h
 * @brief       FreeRTOS tasks (cores, priorities, stacks, periods), watchdog, logging and
 *              settings storage constants.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 *
 * @note        The ESP32 (CYD) has two cores: measurement + UI on core 1, Wi-Fi/web on core 0
 *              (next to the Wi-Fi stack). The ESP32-C3 has a single core: all tasks on core 0.
 */
#pragma once

#include <Arduino.h>
#include "TargetConfig.h"

constexpr unsigned long SERIAL_BAUD_RATE = 115200UL;

// --- Tasks ---
#if METER_TARGET_C3
constexpr BaseType_t CORE_MEASURE = 0;
constexpr BaseType_t CORE_UI = 0;
constexpr BaseType_t CORE_NET = 0;
#else
constexpr BaseType_t CORE_MEASURE = 1;
constexpr BaseType_t CORE_UI = 1;
constexpr BaseType_t CORE_NET = 0;
#endif
constexpr UBaseType_t PRIO_MEASURE = 4;
constexpr UBaseType_t PRIO_UI = 2;
constexpr UBaseType_t PRIO_NET = 1;
constexpr uint32_t STACK_MEASURE = 4096;
constexpr uint32_t STACK_UI = 6144;
constexpr uint32_t STACK_NET = 8192;
constexpr uint32_t PERIOD_MEASURE_MS = 1;    // ADC state machine poll (yield to the scheduler)
constexpr uint32_t PERIOD_UI_MS = 10;
constexpr uint32_t PERIOD_NET_MS = 5;

// --- Watchdog ---
constexpr uint32_t WDT_TIMEOUT_MS = 5000UL;

// --- Log ring buffer (serial + web UI) ---
constexpr uint8_t LOG_LINE_COUNT = 48;
constexpr uint8_t LOG_LINE_LEN = 96;
constexpr uint32_t LOG_MUTEX_TIMEOUT_MS = 5UL;
constexpr bool VERBOSE_LOG_DEFAULT = false;
constexpr uint32_t DEBUG_LOG_INTERVAL_MS = 1000UL;   // measurement trace rate when verbose

// --- Settings in NVS ---
constexpr const char* NVS_NAMESPACE = "pwrswr";
constexpr const char* NVS_KEY_SETTINGS = "cfg";
constexpr uint32_t SETTINGS_MAGIC = 0x50535752UL;   // "PSWR"
constexpr uint16_t SETTINGS_FORMAT_VERSION = 1;
constexpr uint32_t SETTINGS_SAVE_DELAY_MS = 3000UL; // batch edits: fewer flash writes
constexpr uint32_t SETTINGS_MUTEX_TIMEOUT_MS = 20UL;
