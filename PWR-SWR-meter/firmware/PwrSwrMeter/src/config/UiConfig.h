/**
 * @file        UiConfig.h
 * @brief       Display, layout, colour, button and touch settings for both targets.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <stdint.h>
#include "TargetConfig.h"

// --- Colours (RGB565) ---
constexpr uint16_t COLOR_BG = 0x0000;
constexpr uint16_t COLOR_TEXT = 0xFFFF;
constexpr uint16_t COLOR_DIM = 0x7BEF;
constexpr uint16_t COLOR_LABEL = 0x07FF;     // cyan
constexpr uint16_t COLOR_GOOD = 0x07E0;      // green
constexpr uint16_t COLOR_WARN = 0xFFE0;      // yellow
constexpr uint16_t COLOR_BAD = 0xF800;       // red
constexpr uint16_t COLOR_BAR_BG = 0x2104;
constexpr uint16_t COLOR_PEAK = 0xFD20;      // orange
constexpr uint16_t COLOR_SELECT_BG = 0x001F; // blue
constexpr uint16_t COLOR_BUTTON = 0x39E7;

// --- Timing ---
constexpr uint32_t DISPLAY_REFRESH_MS = 125UL;
constexpr uint32_t MENU_IDLE_TIMEOUT_MS = 30000UL;   // back to the main screen
constexpr uint32_t BUTTON_DEBOUNCE_MS = 30UL;
constexpr uint32_t BUTTON_LONG_PRESS_MS = 800UL;
constexpr uint32_t BUTTON_REPEAT_DELAY_MS = 500UL;
constexpr uint32_t BUTTON_REPEAT_RATE_MS = 120UL;
constexpr uint32_t ALARM_BLINK_MS = 300UL;

// --- Value bars ---
constexpr float SWR_BAR_MAX = 3.0f;
constexpr float SWR_GOOD_LIMIT = 1.5f;

// --- Calibration wizard power steps ---
constexpr float CAL_POWER_DEFAULT_LOW_W = 5.0f;
constexpr float CAL_POWER_DEFAULT_HIGH_W = 40.0f;
constexpr float CAL_POWER_STEP_FINE_W = 0.5f;     // below CAL_POWER_COARSE_FROM_W
constexpr float CAL_POWER_STEP_COARSE_W = 1.0f;
constexpr float CAL_POWER_COARSE_FROM_W = 10.0f;

// --- Text buffers ---
constexpr uint8_t UI_TEXT_MAX = 40;

#if METER_TARGET_C3
// ST7735 1.8" 160x128, landscape. 0x00 GREENTAB, 0x01 REDTAB, 0x02 BLACKTAB:
// try another tab if colours are inverted or the picture is shifted.
constexpr uint8_t ST7735_INIT_TAB = 0x02;
constexpr uint32_t TFT_SPI_HZ = 27000000UL;
constexpr uint8_t TFT_ROTATION = 1;
constexpr uint8_t UI_SCALE = 1;          // text size multiplier
constexpr int16_t Y_TOPBAR = 0;
constexpr int16_t Y_FWD = 13;
constexpr int16_t Y_REF = 33;
constexpr int16_t Y_SWR = 53;
constexpr int16_t Y_SWR_BAR = 74;
constexpr int16_t Y_PWR_BAR = 86;
constexpr int16_t BAR_HEIGHT = 8;
constexpr int16_t Y_INFO = 100;
constexpr int16_t Y_HINT = 118;
constexpr int16_t X_VALUE = 30;
constexpr int16_t MENU_ROW_HEIGHT = 10;
constexpr uint8_t MENU_VISIBLE_ROWS = 10;
constexpr bool UI_HAS_TOUCH_BAR = false;
constexpr int16_t TOUCH_BAR_Y = 0;
constexpr int16_t TOUCH_BAR_HEIGHT = 0;
#else
// CYD 2.8" ILI9341 320x240, landscape
constexpr uint32_t TFT_SPI_HZ = 40000000UL;
constexpr uint8_t TFT_ROTATION = 1;
constexpr uint8_t UI_SCALE = 2;
constexpr int16_t Y_TOPBAR = 2;
constexpr int16_t Y_FWD = 24;
constexpr int16_t Y_REF = 62;
constexpr int16_t Y_SWR = 100;
constexpr int16_t Y_SWR_BAR = 140;
constexpr int16_t Y_PWR_BAR = 160;
constexpr int16_t BAR_HEIGHT = 14;
constexpr int16_t Y_INFO = 182;
constexpr int16_t Y_HINT = 0;
constexpr int16_t X_VALUE = 60;
constexpr int16_t MENU_ROW_HEIGHT = 20;
constexpr uint8_t MENU_VISIBLE_ROWS = 9;
constexpr bool UI_HAS_TOUCH_BAR = true;
constexpr int16_t TOUCH_BAR_Y = 204;
constexpr int16_t TOUCH_BAR_HEIGHT = 36;
// XPT2046 raw range -> screen (rotate the panel / swap if touches land in the wrong place)
constexpr uint8_t TOUCH_ROTATION = 1;
constexpr int16_t TOUCH_RAW_X_MIN = 300;
constexpr int16_t TOUCH_RAW_X_MAX = 3800;
constexpr int16_t TOUCH_RAW_Y_MIN = 300;
constexpr int16_t TOUCH_RAW_Y_MAX = 3800;
constexpr int16_t SCREEN_WIDTH = 320;
constexpr int16_t SCREEN_HEIGHT = 240;
#endif
