/**
 * @file        ButtonTracker.cpp
 * @brief       Non-blocking button state machine (millis() debounce, repeat, long press).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "ButtonTracker.h"

#include "../config/Config.h"

ButtonTracker::ButtonTracker(Mode mode)
    : mode_(mode), stable_(false), lastRaw_(false), longFired_(false),
      rawChangeMs_(0), pressMs_(0), lastRepeatMs_(0) {}

ButtonTracker::Event ButtonTracker::update(bool rawPressed, unsigned long nowMs) {
    if (rawPressed != lastRaw_) {
        lastRaw_ = rawPressed;
        rawChangeMs_ = nowMs;
    }
    // debounce: accept a new state only after it has been stable long enough
    if (rawPressed != stable_ && (unsigned long)(nowMs - rawChangeMs_) >= BUTTON_DEBOUNCE_MS) {
        stable_ = rawPressed;
        if (stable_) {
            pressMs_ = nowMs;
            lastRepeatMs_ = nowMs;
            longFired_ = false;
            if (mode_ == Mode::Repeat) {
                return Event::Press;
            }
        } else if (mode_ == Mode::ShortLong && !longFired_) {
            return Event::Short;
        }
        return Event::None;
    }
    if (!stable_) {
        return Event::None;
    }
    if (mode_ == Mode::Repeat) {
        if ((unsigned long)(nowMs - pressMs_) >= BUTTON_REPEAT_DELAY_MS &&
            (unsigned long)(nowMs - lastRepeatMs_) >= BUTTON_REPEAT_RATE_MS) {
            lastRepeatMs_ = nowMs;
            return Event::Repeat;
        }
    } else if (!longFired_ && (unsigned long)(nowMs - pressMs_) >= BUTTON_LONG_PRESS_MS) {
        longFired_ = true;
        return Event::Long;
    }
    return Event::None;
}
