/**
 * @file        PinConfig.h
 * @brief       GPIO assignments for both targets. Version B pins follow the meter PCB
 *              (A401 ESP32-C3 SuperMini); version A pins follow the CYD board itself.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <stdint.h>
#include "TargetConfig.h"

#if METER_TARGET_C3
// --- I2C to ADS1115 + TCA9554 (on the meter PCB) ---
constexpr int8_t PIN_I2C_SDA = 1;
constexpr int8_t PIN_I2C_SCL = 0;
// --- ST7735 on J401 (write-only SPI, backlight hard-wired to 3V3 through 22 ohm) ---
constexpr int8_t PIN_TFT_SCK = 4;
constexpr int8_t PIN_TFT_MISO = -1;
constexpr int8_t PIN_TFT_MOSI = 6;
constexpr int8_t PIN_TFT_CS = 7;
constexpr int8_t PIN_TFT_DC = 10;
constexpr int8_t PIN_TFT_RST = 5;
// --- Front panel buttons (to GND, 10k pull-ups + 10 nF on the PCB) ---
constexpr int8_t PIN_BTN_UP = 2;
constexpr int8_t PIN_BTN_DOWN = 8;
constexpr int8_t PIN_BTN_OK = 9;    // also BOOT: hold while powering up = download mode
#else
// --- I2C to the meter PCB through CYD connector CN1 (IO22 / IO27) ---
constexpr int8_t PIN_I2C_SDA = 27;
constexpr int8_t PIN_I2C_SCL = 22;
// --- ILI9341 on the CYD (HSPI) ---
constexpr int8_t PIN_TFT_SCK = 14;
constexpr int8_t PIN_TFT_MISO = 12;
constexpr int8_t PIN_TFT_MOSI = 13;
constexpr int8_t PIN_TFT_CS = 15;
constexpr int8_t PIN_TFT_DC = 2;
constexpr int8_t PIN_TFT_RST = -1;
constexpr int8_t PIN_TFT_BACKLIGHT = 21;
// --- XPT2046 touch on the CYD (VSPI) ---
constexpr int8_t PIN_TOUCH_SCK = 25;
constexpr int8_t PIN_TOUCH_MISO = 39;
constexpr int8_t PIN_TOUCH_MOSI = 32;
constexpr int8_t PIN_TOUCH_CS = 33;
constexpr int8_t PIN_TOUCH_IRQ = 36;
#endif
