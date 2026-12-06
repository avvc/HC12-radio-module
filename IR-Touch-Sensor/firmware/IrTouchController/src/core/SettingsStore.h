/**
 * @file        SettingsStore.h
 * @brief       Persists Settings in flash (arduino-pico EEPROM emulation)
 *              with magic / version / size / CRC checks.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include "Settings.h"

namespace irt {

class SettingsStore {
public:
    void begin();
    /** @brief Loads stored settings; falls back to defaults if missing or corrupt. Returns true if loaded. */
    bool load(Settings &s);
    /** @brief Validates and writes @p s to flash. */
    bool save(Settings &s);
};

} // namespace irt
