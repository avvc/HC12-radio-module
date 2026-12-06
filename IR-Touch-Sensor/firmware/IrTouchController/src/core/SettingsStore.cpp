/**
 * @file        SettingsStore.cpp
 * @brief       EEPROM-emulation backed settings persistence.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#include "SettingsStore.h"
#include "../config/Config.h"

#include <EEPROM.h>

namespace irt {

static_assert(sizeof(Settings) <= EEPROM_SIZE_BYTES, "Settings do not fit the EEPROM area");

void SettingsStore::begin() { EEPROM.begin(EEPROM_SIZE_BYTES); }

bool SettingsStore::load(Settings &s) {
    EEPROM.get(SETTINGS_ADDR, s);
    const bool ok = s.magic == SETTINGS_MAGIC && s.version == SETTINGS_VERSION &&
                    s.size == sizeof(Settings) && s.crc == settingsCrc(s);
    if (!ok) {
        settingsDefaults(s);
        return false;
    }
    settingsValidate(s);
    return true;
}

bool SettingsStore::save(Settings &s) {
    settingsValidate(s);
    EEPROM.put(SETTINGS_ADDR, s);
    return EEPROM.commit();
}

} // namespace irt
