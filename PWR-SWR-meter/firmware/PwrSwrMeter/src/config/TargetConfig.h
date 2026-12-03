/**
 * @file        TargetConfig.h
 * @brief       Build target selection. The same sources build both meter versions:
 *              - version B: ESP32-C3 SuperMini on the meter PCB + ST7735 1.8" + 3 buttons
 *              - version A: CYD (ESP32-2432S028, ILI9341 2.8" + XPT2046 touch), I2C over J404
 *              The target follows the board chosen in the IDE / arduino-cli (no manual switch).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <Arduino.h>

#if defined(CONFIG_IDF_TARGET_ESP32C3)
#define METER_TARGET_C3 1
#define METER_TARGET_CYD 0
#elif defined(CONFIG_IDF_TARGET_ESP32)
#define METER_TARGET_C3 0
#define METER_TARGET_CYD 1
#else
#error "Unsupported board: select 'ESP32C3 Dev Module' (version B) or 'ESP32 Dev Module' (CYD, version A)"
#endif

constexpr const char* TARGET_NAME = METER_TARGET_C3 ? "ESP32-C3 + ST7735" : "CYD ESP32 + ILI9341";
