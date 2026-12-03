/**
 * @file        Settings.h
 * @brief       User settings + calibration, shared between tasks (mutex) and stored in
 *              NVS. Writes to flash are batched: saved SETTINGS_SAVE_DELAY_MS after the
 *              last change, from the UI task only.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include "MeterTypes.h"

namespace Settings {

void begin();                                // defaults, then load from NVS
SettingsData get();                          // thread-safe copy

/**
 * @brief   Replaces the settings (values are range-checked) and schedules a save.
 */
void set(const SettingsData& data);

void defaults(SettingsData& data);           // factory values incl. nominal calibration
void defaultChannelCal(Band band, ChannelCal& cal);
void resetCalibration();                     // nominal calibration for both bands

/**
 * @brief   Performs the delayed NVS save; call regularly from one task.
 * @param   nowMs   current millis()
 */
void service(unsigned long nowMs);

}  // namespace Settings
