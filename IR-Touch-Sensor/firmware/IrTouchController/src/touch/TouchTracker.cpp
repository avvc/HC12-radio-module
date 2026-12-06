/**
 * @file        TouchTracker.cpp
 * @brief       Nearest-neighbour contact tracking, debouncing and HID mapping.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#include "TouchTracker.h"

#include <math.h>
#include <string.h>

namespace irt {

void TouchTracker::reset() {
    memset(slot_, 0, sizeof(slot_));
    nextId_ = 0;
}

void TouchTracker::toHid(const Settings &s, Contact &c) const {
    float u = (c.xMm - s.screenXmm) / s.screenWmm;
    float v = (c.yMm - s.screenYmm) / s.screenHmm;
    if (s.swapXY) {
        const float t = u;
        u = v;
        v = t;
    }
    if (s.invertX) u = 1.0f - u;
    if (s.invertY) v = 1.0f - v;
    if (u < 0.0f) u = 0.0f;
    if (u > 1.0f) u = 1.0f;
    if (v < 0.0f) v = 0.0f;
    if (v > 1.0f) v = 1.0f;
    c.x = static_cast<uint16_t>(lroundf(u * HID_LOGICAL_MAX));
    c.y = static_cast<uint16_t>(lroundf(v * HID_LOGICAL_MAX));
}

uint8_t TouchTracker::update(const TouchPoint *pts, uint8_t n, const Settings &s, Contact *out) {
    bool matched[MAX_CONTACTS] = {false};
    bool usedPt[MAX_CONTACTS] = {false};
    if (n > MAX_CONTACTS) {
        n = MAX_CONTACTS;
    }
    // greedy nearest-neighbour matching, closest pairs first
    for (uint8_t round = 0; round < MAX_CONTACTS; ++round) {
        float best = TRACK_MAX_JUMP_MM;
        int8_t bs = -1;
        int8_t bp = -1;
        for (uint8_t i = 0; i < MAX_CONTACTS; ++i) {
            if (!slot_[i].used || matched[i]) continue;
            for (uint8_t j = 0; j < n; ++j) {
                if (usedPt[j]) continue;
                const float d = hypotf(pts[j].x - slot_[i].x, pts[j].y - slot_[i].y);
                if (d < best) {
                    best = d;
                    bs = static_cast<int8_t>(i);
                    bp = static_cast<int8_t>(j);
                }
            }
        }
        if (bs < 0) break;
        Slot &sl = slot_[bs];
        sl.x += TRACK_SMOOTHING * (pts[bp].x - sl.x);
        sl.y += TRACK_SMOOTHING * (pts[bp].y - sl.y);
        sl.miss = 0;
        if (sl.down < TOUCH_DOWN_FRAMES) ++sl.down;
        matched[bs] = true;
        usedPt[bp] = true;
    }
    // new fingers
    for (uint8_t j = 0; j < n; ++j) {
        if (usedPt[j]) continue;
        for (uint8_t i = 0; i < MAX_CONTACTS; ++i) {
            if (slot_[i].used) continue;
            Slot &sl = slot_[i];
            sl.used = true;
            sl.reported = false;
            sl.id = nextId_;
            nextId_ = static_cast<uint8_t>((nextId_ + 1) % CONTACT_ID_MODULO);
            sl.down = 1;
            sl.miss = 0;
            sl.x = pts[j].x;
            sl.y = pts[j].y;
            matched[i] = true;
            break;
        }
    }
    // build the report list
    uint8_t count = 0;
    for (uint8_t i = 0; i < MAX_CONTACTS; ++i) {
        Slot &sl = slot_[i];
        if (!sl.used) continue;
        if (!matched[i]) {
            if (++sl.miss >= TOUCH_UP_FRAMES) {
                if (sl.reported) {
                    Contact &c = out[count++];
                    c.id = sl.id; c.tip = false; c.xMm = sl.x; c.yMm = sl.y;
                    c.x = sl.hx;
                    c.y = sl.hy;
                }
                sl.used = false;
                continue;
            }
        }
        if (sl.down >= TOUCH_DOWN_FRAMES) {
            sl.reported = true;
        }
        if (sl.reported) {
            Contact &c = out[count++];
            c.id = sl.id; c.tip = true; c.xMm = sl.x; c.yMm = sl.y;
            toHid(s, c);
            sl.hx = c.x;
            sl.hy = c.y;
        }
    }
    return count;
}

uint8_t TouchTracker::liftAll(Contact *out) {
    uint8_t count = 0;
    for (uint8_t i = 0; i < MAX_CONTACTS; ++i) {
        Slot &sl = slot_[i];
        if (sl.used && sl.reported) {
            Contact &c = out[count++];
            c.id = sl.id;
            c.tip = false;
            c.xMm = sl.x;
            c.yMm = sl.y;
            c.x = sl.hx;
            c.y = sl.hy;
        }
        sl.used = false;
    }
    return count;
}

} // namespace irt
