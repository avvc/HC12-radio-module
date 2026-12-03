/**
 * @file        DisplayIli9341.cpp
 * @brief       Version A display: CYD 2.8" ILI9341 320x240 on HSPI, backlight on IO21.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 *
 * @note        Some newer CYD boards ("CYD2USB") carry an ST7789 panel instead; they need
 *              Adafruit_ST7789 here (same pins).
 */
#include "../config/Config.h"

#if METER_TARGET_CYD

#include <Adafruit_ILI9341.h>
#include <SPI.h>

#include "Display.h"

namespace {
SPIClass tftSpi_(HSPI);
Adafruit_ILI9341 tft_(&tftSpi_, PIN_TFT_DC, PIN_TFT_CS, PIN_TFT_RST);
}  // namespace

bool Display::begin() {
    pinMode(PIN_TFT_BACKLIGHT, OUTPUT);
    digitalWrite(PIN_TFT_BACKLIGHT, HIGH);
    tftSpi_.begin(PIN_TFT_SCK, PIN_TFT_MISO, PIN_TFT_MOSI, PIN_TFT_CS);
    tft_.begin(TFT_SPI_HZ);
    tft_.setRotation(TFT_ROTATION);
    tft_.fillScreen(COLOR_BG);
    return true;
}

Adafruit_GFX& Display::gfx() { return tft_; }

#endif  // METER_TARGET_CYD
