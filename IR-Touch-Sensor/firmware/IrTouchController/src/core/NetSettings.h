/**
 * @file        NetSettings.h
 * @brief       WiFi / web portal settings (Pico 2 W): mode, access point and
 *              station credentials, web login, mDNS host name.  Pure C++.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.2.0
 */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "../config/Config.h"

namespace irt {

struct NetSettings {
    uint32_t magic;
    uint16_t version;
    uint16_t size;
    uint8_t  mode;                       // NET_MODE_OFF / AP / STA
    uint8_t  reserved[3];
    char     apSsid[NET_SSID_MAX];
    char     apPass[NET_PASS_MAX];
    char     staSsid[NET_SSID_MAX];
    char     staPass[NET_PASS_MAX];
    char     webUser[NET_USER_MAX];
    char     webPass[NET_PASS_MAX];
    char     host[NET_HOST_MAX];
    char     factoryPass[NET_PASS_MAX];  // derived default, to warn while still in use
    uint16_t crc;
};

/** @brief Defaults derived from the chip unique ID (hex string). */
void netDefaults(NetSettings &n, const char *uniqueIdHex);
/** @brief Repairs NUL termination / ranges; returns true if nothing changed. */
bool netValidate(NetSettings &n);
uint16_t netCrc(const NetSettings &n);
/** @brief Sets one field ("mode", "apSsid", "apPass", "staSsid", "staPass", "webUser", "webPass", "host"). */
bool netSet(NetSettings &n, const char *key, const char *value, const char **error);
/** @brief JSON without any password (only whether defaults are still in use). */
size_t netToJson(const NetSettings &n, char *out, size_t cap);

} // namespace irt
