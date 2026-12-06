/**
 * @file        NetSettings.cpp
 * @brief       Defaults, validation, CRC and key/value editing of NetSettings.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.2.0
 */
#include "NetSettings.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace irt {

namespace {

/** @brief Copies at most cap-1 chars and terminates. */
void copyField(char *dst, size_t cap, const char *src) {
    strncpy(dst, src, cap - 1);
    dst[cap - 1] = '\0';
}

/** @brief Last @p count characters of @p hex (or all of it if shorter). */
const char *tail(const char *hex, size_t count) {
    const size_t len = strlen(hex);
    return (len > count) ? hex + (len - count) : hex;
}

bool printableNoQuotes(const char *s) {
    for (; *s; ++s) {
        if (*s < ' ' || *s == '"' || *s == '\\' || *s > '~') {
            return false;
        }
    }
    return true;
}

} // namespace

void netDefaults(NetSettings &n, const char *uniqueIdHex) {
    memset(&n, 0, sizeof(n));
    n.magic   = NET_SETTINGS_MAGIC;
    n.version = NET_SETTINGS_VERSION;
    n.size    = sizeof(NetSettings);
    n.mode    = DEFAULT_NET_MODE;
    snprintf(n.apSsid, sizeof(n.apSsid), "%s%s", DEFAULT_AP_SSID_PREFIX, tail(uniqueIdHex, DEFAULT_SSID_SUFFIX_HEX));
    snprintf(n.factoryPass, sizeof(n.factoryPass), "%s%s", DEFAULT_PASS_PREFIX,
             tail(uniqueIdHex, DEFAULT_PASS_SUFFIX_HEX));
    copyField(n.apPass, sizeof(n.apPass), n.factoryPass);
    copyField(n.webUser, sizeof(n.webUser), DEFAULT_WEB_USER);
    copyField(n.webPass, sizeof(n.webPass), n.factoryPass);
    copyField(n.host, sizeof(n.host), DEFAULT_HOSTNAME);
    n.crc = netCrc(n);
}

bool netValidate(NetSettings &n) {
    bool ok = true;
    char *fields[] = {n.apSsid, n.apPass, n.staSsid, n.staPass, n.webUser, n.webPass, n.host, n.factoryPass};
    const size_t caps[] = {sizeof(n.apSsid), sizeof(n.apPass), sizeof(n.staSsid), sizeof(n.staPass),
                           sizeof(n.webUser), sizeof(n.webPass), sizeof(n.host), sizeof(n.factoryPass)};
    for (size_t i = 0; i < sizeof(caps) / sizeof(caps[0]); ++i) {
        if (memchr(fields[i], '\0', caps[i]) == nullptr) {
            fields[i][caps[i] - 1] = '\0';
            ok = false;
        }
    }
    if (n.mode > NET_MODE_STA) {
        n.mode = DEFAULT_NET_MODE;
        ok = false;
    }
    if (strlen(n.apPass) < NET_PASS_MIN) {
        copyField(n.apPass, sizeof(n.apPass), n.factoryPass);
        ok = false;
    }
    n.magic = NET_SETTINGS_MAGIC;
    n.version = NET_SETTINGS_VERSION;
    n.size = sizeof(NetSettings);
    n.crc = netCrc(n);
    return ok;
}

uint16_t netCrc(const NetSettings &n) {
    const uint8_t *p = reinterpret_cast<const uint8_t *>(&n);
    const size_t len = offsetof(NetSettings, crc);
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < len; ++i) {
        crc ^= static_cast<uint16_t>(p[i]) << 8;
        for (uint8_t b = 0; b < 8; ++b) {
            crc = (crc & 0x8000) ? static_cast<uint16_t>((crc << 1) ^ 0x1021) : static_cast<uint16_t>(crc << 1);
        }
    }
    return crc;
}

bool netSet(NetSettings &n, const char *key, const char *value, const char **error) {
    *error = "bad value";
    if (!printableNoQuotes(value)) {
        *error = "printable ASCII only, no quotes or backslash";
        return false;
    }
    const size_t len = strlen(value);
    if (!strcmp(key, "mode")) {
        char *end = nullptr;
        const long m = strtol(value, &end, 10);
        if (end == value || *end != '\0' || m < NET_MODE_OFF || m > NET_MODE_STA) return false;
        n.mode = static_cast<uint8_t>(m);
    } else if (!strcmp(key, "apSsid")) {
        if (len == 0 || len >= sizeof(n.apSsid)) return false;
        copyField(n.apSsid, sizeof(n.apSsid), value);
    } else if (!strcmp(key, "apPass")) {
        if (len < NET_PASS_MIN || len >= sizeof(n.apPass)) { *error = "8..63 characters"; return false; }
        copyField(n.apPass, sizeof(n.apPass), value);
    } else if (!strcmp(key, "staSsid")) {
        if (len >= sizeof(n.staSsid)) return false;
        copyField(n.staSsid, sizeof(n.staSsid), value);
    } else if (!strcmp(key, "staPass")) {
        if (len >= sizeof(n.staPass)) return false;
        copyField(n.staPass, sizeof(n.staPass), value);
    } else if (!strcmp(key, "webUser")) {
        if (len == 0 || len >= sizeof(n.webUser) || strchr(value, ':')) return false;
        copyField(n.webUser, sizeof(n.webUser), value);
    } else if (!strcmp(key, "webPass")) {
        if (len < NET_PASS_MIN || len >= sizeof(n.webPass)) { *error = "8..63 characters"; return false; }
        copyField(n.webPass, sizeof(n.webPass), value);
    } else if (!strcmp(key, "host")) {
        if (len == 0 || len >= sizeof(n.host)) return false;
        for (const char *c = value; *c; ++c) {
            const bool okc = (*c >= 'a' && *c <= 'z') || (*c >= '0' && *c <= '9') || *c == '-';
            if (!okc) { *error = "host: a-z 0-9 -"; return false; }
        }
        copyField(n.host, sizeof(n.host), value);
    } else {
        *error = "unknown key";
        return false;
    }
    n.crc = netCrc(n);
    return true;
}

size_t netToJson(const NetSettings &n, char *out, size_t cap) {
    const int r = snprintf(out, cap,
        "{\"t\":\"net\",\"mode\":%u,\"apSsid\":\"%s\",\"staSsid\":\"%s\",\"webUser\":\"%s\",\"host\":\"%s\","
        "\"apPassDefault\":%u,\"webPassDefault\":%u,\"staPassSet\":%u}",
        n.mode, n.apSsid, n.staSsid, n.webUser, n.host,
        strcmp(n.apPass, n.factoryPass) == 0 ? 1 : 0, strcmp(n.webPass, n.factoryPass) == 0 ? 1 : 0,
        n.staPass[0] ? 1 : 0);
    return (r < 0) ? 0 : ((size_t)r >= cap ? cap - 1 : (size_t)r);
}

} // namespace irt
