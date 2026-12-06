/**
 * @file        HidTouchscreen.h
 * @brief       USB HID multi-touch digitizer ("Touch Screen", usage 0x0D/0x04)
 *              in parallel reporting mode: MAX_CONTACTS finger collections per
 *              report + contact count, and a feature report with the maximum
 *              contact count.  Works driver-less on Windows, Linux, Android
 *              and ChromeOS.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>
#include "../touch/TouchTracker.h"

namespace irt {

class HidTouchscreen {
public:
    /** @brief Registers the HID interface; re-enumerates if USB is already up. */
    void begin();
    /** @brief Housekeeping (delayed re-attach); call every loop(). */
    void poll();
    /** @brief Sends one report with @p n contacts (n may be 0 = nothing touched). */
    bool send(const Contact *contacts, uint8_t n);
    bool mounted() const;

private:
    bool     reattachPending_ = false;
    uint32_t detachedAtMs_ = 0;
    bool     lastWasEmpty_ = true;
};

} // namespace irt
