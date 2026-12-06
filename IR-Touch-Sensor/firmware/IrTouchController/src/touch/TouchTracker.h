/**
 * @file        TouchTracker.h
 * @brief       Gives every finger a stable contact ID across frames, smooths
 *              positions, debounces touch-down / lift-off and converts frame
 *              millimetres to HID logical coordinates.  Pure C++.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>
#include "../config/Config.h"
#include "../core/Settings.h"
#include "TouchDetector.h"

namespace irt {

struct Contact {
    uint8_t  id;
    bool     tip;      // false = this is the lift-off report
    float    xMm;
    float    yMm;
    uint16_t x;        // HID logical 0..HID_LOGICAL_MAX
    uint16_t y;
};

class TouchTracker {
public:
    void reset();
    /**
     * @brief   Feeds the touch points of one frame.
     * @return  contacts to report this frame (active ones + one lift-off report each)
     */
    uint8_t update(const TouchPoint *pts, uint8_t n, const Settings &s, Contact *out);
    /** @brief Lifts every reported contact (stale frames / fail-safe). */
    uint8_t liftAll(Contact *out);

private:
    struct Slot {
        bool    used;
        bool    reported;
        uint8_t id;
        uint8_t down;
        uint8_t miss;
        float   x;
        float   y;
        uint16_t hx;     // last HID coordinates (used by the lift-off report)
        uint16_t hy;
    };
    void toHid(const Settings &s, Contact &c) const;

    Slot    slot_[MAX_CONTACTS];
    uint8_t nextId_ = 0;
};

} // namespace irt
