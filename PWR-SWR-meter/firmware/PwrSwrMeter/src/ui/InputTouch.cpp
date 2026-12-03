/**
 * @file        InputTouch.cpp
 * @brief       Version A input: XPT2046 touch on the CYD. The bottom bar is split into
 *              three zones UP / DOWN / OK that behave exactly like the version B buttons.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "../config/Config.h"

#if METER_TARGET_CYD

#include <SPI.h>
#include <XPT2046_Touchscreen.h>

#include "../core/ButtonTracker.h"
#include "Input.h"

namespace {
constexpr uint8_t ZONE_UP = 0;
constexpr uint8_t ZONE_DOWN = 1;
constexpr uint8_t ZONE_OK = 2;
constexpr uint8_t ZONE_COUNT = 3;
constexpr int8_t ZONE_NONE = -1;

SPIClass touchSpi_(VSPI);
XPT2046_Touchscreen touch_(PIN_TOUCH_CS, PIN_TOUCH_IRQ);
ButtonTracker up_(ButtonTracker::Mode::Repeat);
ButtonTracker down_(ButtonTracker::Mode::Repeat);
ButtonTracker ok_(ButtonTracker::Mode::ShortLong);

/** @brief Returns the touch zone under the finger, or ZONE_NONE. */
int8_t touchedZone() {
    if (!touch_.touched()) {
        return ZONE_NONE;
    }
    const TS_Point p = touch_.getPoint();
    const long x = constrain(map(p.x, TOUCH_RAW_X_MIN, TOUCH_RAW_X_MAX, 0, SCREEN_WIDTH), 0, SCREEN_WIDTH - 1);
    const long y = constrain(map(p.y, TOUCH_RAW_Y_MIN, TOUCH_RAW_Y_MAX, 0, SCREEN_HEIGHT), 0, SCREEN_HEIGHT - 1);
    if (y < TOUCH_BAR_Y) {
        return ZONE_NONE;
    }
    return (int8_t)(x * ZONE_COUNT / SCREEN_WIDTH);
}
}  // namespace

bool Input::begin() {
    touchSpi_.begin(PIN_TOUCH_SCK, PIN_TOUCH_MISO, PIN_TOUCH_MOSI, PIN_TOUCH_CS);
    const bool ok = touch_.begin(touchSpi_);
    touch_.setRotation(TOUCH_ROTATION);
    return ok;
}

InputEvent Input::poll(unsigned long nowMs) {
    const int8_t zone = touchedZone();
    const ButtonTracker::Event eu = up_.update(zone == ZONE_UP, nowMs);
    const ButtonTracker::Event ed = down_.update(zone == ZONE_DOWN, nowMs);
    const ButtonTracker::Event eo = ok_.update(zone == ZONE_OK, nowMs);
    if (eo == ButtonTracker::Event::Short) {
        return InputEvent::Ok;
    }
    if (eo == ButtonTracker::Event::Long) {
        return InputEvent::OkLong;
    }
    if (eu != ButtonTracker::Event::None) {
        return InputEvent::Up;
    }
    if (ed != ButtonTracker::Event::None) {
        return InputEvent::Down;
    }
    return InputEvent::None;
}

#endif  // METER_TARGET_CYD
