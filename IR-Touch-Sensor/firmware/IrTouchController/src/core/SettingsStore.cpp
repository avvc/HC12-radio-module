/**
 * @file        SettingsStore.cpp
 * @brief       EEPROM-emulation backed settings persistence.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#include "SettingsStore.h"
#include "../config/Config.h"

#include <Arduino.h>
#include <EEPROM.h>

namespace irt {

static_assert(sizeof(Settings) <= static_cast<size_t>(NET_SETTINGS_ADDR), "Settings overlap NetSettings");
static_assert(NET_SETTINGS_ADDR + sizeof(NetSettings) <= EEPROM_SIZE_BYTES, "NetSettings do not fit the EEPROM area");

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

void SettingsStore::netFactory(NetSettings &n) { netDefaults(n, rp2040.getChipID()); }

bool SettingsStore::loadNet(NetSettings &n) {
    EEPROM.get(NET_SETTINGS_ADDR, n);
    const bool ok = n.magic == NET_SETTINGS_MAGIC && n.version == NET_SETTINGS_VERSION &&
                    n.size == sizeof(NetSettings) && n.crc == netCrc(n);
    if (!ok) {
        netFactory(n);
        return false;
    }
    netValidate(n);
    return true;
}

bool SettingsStore::saveNet(NetSettings &n) {
    netValidate(n);
    EEPROM.put(NET_SETTINGS_ADDR, n);
    return EEPROM.commit();
}

bool SettingsStore::save(Settings &s) {
    settingsValidate(s);
    EEPROM.put(SETTINGS_ADDR, s);
    return EEPROM.commit();
}

} // namespace irt
