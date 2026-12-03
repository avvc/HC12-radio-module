/**
 * @file        ButtonTracker.h
 * @brief       Debounce + press / auto-repeat / long-press logic for one button. Fed with
 *              the raw "pressed" state, so it serves both GPIO buttons and touch zones.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <Arduino.h>

class ButtonTracker {
public:
    enum class Mode : uint8_t {
        Repeat,      // Press on the press edge, then Repeat while held (UP / DOWN)
        ShortLong    // Short on release, or Long once when held (OK)
    };
    enum class Event : uint8_t { None, Press, Repeat, Short, Long };

    explicit ButtonTracker(Mode mode);

    /**
     * @brief   Feeds one raw sample and returns the resulting event, if any.
     * @param   rawPressed  current raw state (true = pressed)
     * @param   nowMs       current millis()
     * @return  Event       None most of the time
     */
    Event update(bool rawPressed, unsigned long nowMs);

private:
    Mode mode_;
    bool stable_;
    bool lastRaw_;
    bool longFired_;
    unsigned long rawChangeMs_;
    unsigned long pressMs_;
    unsigned long lastRepeatMs_;
};
