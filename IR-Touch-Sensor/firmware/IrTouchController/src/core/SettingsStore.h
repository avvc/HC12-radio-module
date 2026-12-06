/**
 * @file        SettingsStore.h
 * @brief       Persists Settings and NetSettings in flash (arduino-pico EEPROM emulation)
 *              with magic / version / size / CRC checks.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include "NetSettings.h"
#include "Settings.h"

namespace irt {

class SettingsStore {
public:
    void begin();
    /** @brief Loads stored settings; falls back to defaults if missing or corrupt. Returns true if loaded. */
    bool load(Settings &s);
    /** @brief Validates and writes @p s to flash. */
    bool save(Settings &s);
    /** @brief Loads WiFi settings; defaults derived from the chip ID if missing. */
    bool loadNet(NetSettings &n);
    bool saveNet(NetSettings &n);
    /** @brief Factory WiFi settings for this chip. */
    void netFactory(NetSettings &n);
};

} // namespace irt
