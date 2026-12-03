/**
 * @file        InputButtons.cpp
 * @brief       Version B input: UP / DOWN (auto-repeat) and OK (short / long) buttons on
 *              the front panel, active low with pull-ups on the PCB.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "../config/Config.h"

#if METER_TARGET_C3

#include "../core/ButtonTracker.h"
#include "Input.h"

namespace {
ButtonTracker up_(ButtonTracker::Mode::Repeat);
ButtonTracker down_(ButtonTracker::Mode::Repeat);
ButtonTracker ok_(ButtonTracker::Mode::ShortLong);

bool pressed(int8_t pin) { return digitalRead(pin) == LOW; }
}  // namespace

bool Input::begin() {
    pinMode(PIN_BTN_UP, INPUT_PULLUP);
    pinMode(PIN_BTN_DOWN, INPUT_PULLUP);
    pinMode(PIN_BTN_OK, INPUT_PULLUP);
    return true;
}

InputEvent Input::poll(unsigned long nowMs) {
    // all three are sampled every time so no edge is missed
    const ButtonTracker::Event eu = up_.update(pressed(PIN_BTN_UP), nowMs);
    const ButtonTracker::Event ed = down_.update(pressed(PIN_BTN_DOWN), nowMs);
    const ButtonTracker::Event eo = ok_.update(pressed(PIN_BTN_OK), nowMs);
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

#endif  // METER_TARGET_C3
