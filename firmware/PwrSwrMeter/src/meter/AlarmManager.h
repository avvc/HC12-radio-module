/**
 * @file        AlarmManager.h
 * @brief       Firmware alarm: high SWR (above the minimum power) or over-power, with
 *              debounce and hold time; produces the buzzer beep pattern and FAULT request.
 *              The hardware alarm (LM339) is OR-ed with these outputs on the PCB.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include "MeterTypes.h"

namespace AlarmManager {

struct Inputs {
    float swr;
    bool swrValid;
    float fwdW;
};

struct Outputs {
    bool active;   // firmware alarm state (for display / web)
    bool buzzer;   // drive BUZ_FW now (beep pattern)
    bool fault;    // drive FAULT_FW
};

/**
 * @brief   Runs the alarm state machine once per measurement cycle.
 * @param   in        latest measurement
 * @param   settings  current user settings
 * @param   nowMs     current millis()
 * @return  Outputs   what the I/O expander outputs should be
 */
Outputs update(const Inputs& in, const SettingsData& settings, unsigned long nowMs);

/** @brief Forces the alarm off (used when the measurement is not trustworthy). */
void reset();

}  // namespace AlarmManager
