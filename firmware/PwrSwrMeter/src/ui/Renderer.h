/**
 * @file        Renderer.h
 * @brief       Draws every screen through Adafruit_GFX (same code for ST7735 and ILI9341;
 *              sizes come from UiConfig.h). Flicker-free: text is drawn with a background
 *              colour and padded to a fixed width; full clears only on screen changes.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include "../meter/MeterTypes.h"
#include "Menu.h"

namespace Renderer {

void begin();

/**
 * @brief   Redraws what changed.
 * @param   ui        UI state from Menu
 * @param   snap      latest measurement
 * @param   settings  current settings
 * @param   netInfo   one-line Wi-Fi status ("PWR-SWR-AB12 192.168.4.1" / "WiFi off")
 * @param   nowMs     current millis() (blinking)
 */
void draw(const UiState& ui, const MeterSnapshot& snap, const SettingsData& settings, const char* netInfo,
          unsigned long nowMs);

}  // namespace Renderer
