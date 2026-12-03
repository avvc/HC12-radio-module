/**
 * @file        Display.h
 * @brief       Display abstraction: both panels are used through Adafruit_GFX, so the
 *              renderer is shared; only the driver set-up differs per target.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <Adafruit_GFX.h>

namespace Display {

bool begin();            // SPI + panel init, clears the screen
Adafruit_GFX& gfx();     // drawing surface (valid after begin)

}  // namespace Display
