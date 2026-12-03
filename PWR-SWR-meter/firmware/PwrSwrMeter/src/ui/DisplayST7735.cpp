/**
 * @file        DisplayST7735.cpp
 * @brief       Version B display: 1.8" ST7735 160x128 on J401 (write-only SPI).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "../config/Config.h"

#if METER_TARGET_C3

#include <Adafruit_ST7735.h>
#include <SPI.h>

#include "Display.h"

namespace {
Adafruit_ST7735 tft_(&SPI, PIN_TFT_CS, PIN_TFT_DC, PIN_TFT_RST);
}

bool Display::begin() {
    SPI.begin(PIN_TFT_SCK, PIN_TFT_MISO, PIN_TFT_MOSI, PIN_TFT_CS);
    tft_.initR(ST7735_INIT_TAB);
    tft_.setSPISpeed(TFT_SPI_HZ);
    tft_.setRotation(TFT_ROTATION);
    tft_.fillScreen(COLOR_BG);
    return true;
}

Adafruit_GFX& Display::gfx() { return tft_; }

#endif  // METER_TARGET_C3
