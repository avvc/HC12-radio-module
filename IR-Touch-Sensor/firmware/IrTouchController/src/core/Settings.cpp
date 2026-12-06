/**
 * @file        Settings.cpp
 * @brief       Defaults, validation, CRC, key/value parsing and JSON export of
 *              the runtime settings.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 *
 * @note        No String class, no dynamic memory.
 */
#include "Settings.h"
#include "../config/Config.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace irt {

namespace {

template <typename T>
T clampValue(T v, T lo, T hi, bool &changed) {
    if (v < lo) { changed = true; return lo; }
    if (v > hi) { changed = true; return hi; }
    return v;
}

/** @brief Parses a float; returns false if @p txt is not a complete number. */
bool parseFloat(const char *txt, float &out) {
    char *end = nullptr;
    const double v = strtod(txt, &end);
    if (end == txt || *end != '\0') {
        return false;
    }
    out = static_cast<float>(v);
    return true;
}

/** @brief Parses a non-negative integer; returns false on garbage. */
bool parseUint(const char *txt, uint32_t &out) {
    char *end = nullptr;
    const unsigned long v = strtoul(txt, &end, 0);
    if (end == txt || *end != '\0') {
        return false;
    }
    out = static_cast<uint32_t>(v);
    return true;
}

} // namespace

void settingsDefaults(Settings &s) {
    memset(&s, 0, sizeof(s));
    s.magic           = SETTINGS_MAGIC;
    s.version         = SETTINGS_VERSION;
    s.size            = sizeof(Settings);
    s.boards[AXIS_X]  = DEFAULT_BOARDS_X;
    s.boards[AXIS_Y]  = DEFAULT_BOARDS_Y;
    s.oblique         = DEFAULT_OBLIQUE;
    s.eChainFirstAxis = DEFAULT_E_CHAIN_FIRST_AXIS;
    s.rChainFirstAxis = DEFAULT_R_CHAIN_FIRST_AXIS;
    s.reverseMask     = DEFAULT_REVERSE_MASK;
    s.pitchMm         = DEFAULT_PITCH_MM;
    s.ledSettleUs     = DEFAULT_LED_SETTLE_US;
    s.muxSettleUs     = DEFAULT_MUX_SETTLE_US;
    s.ledMaxOnUs      = DEFAULT_LED_MAX_ON_US;
    s.touchOn         = DEFAULT_TOUCH_ON;
    s.touchOff        = DEFAULT_TOUCH_OFF;
    s.ghostMinScore   = DEFAULT_GHOST_MIN_SCORE;
    s.screenXmm       = DEFAULT_SCREEN_X_MM;
    s.screenYmm       = DEFAULT_SCREEN_Y_MM;
    s.screenWmm       = DEFAULT_SCREEN_W_MM;
    s.screenHmm       = DEFAULT_SCREEN_H_MM;
    s.crc             = settingsCrc(s);
}

bool settingsValidate(Settings &s) {
    bool changed = false;
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        s.boards[a] = clampValue<uint8_t>(s.boards[a], 1, MAX_BOARDS_PER_AXIS, changed);
    }
    s.oblique         = clampValue<uint8_t>(s.oblique, 0, MAX_OBLIQUE, changed);
    s.eChainFirstAxis = clampValue<uint8_t>(s.eChainFirstAxis, AXIS_X, AXIS_Y, changed);
    s.rChainFirstAxis = clampValue<uint8_t>(s.rChainFirstAxis, AXIS_X, AXIS_Y, changed);
    s.reverseMask    &= (REV_EX | REV_EY | REV_RX | REV_RY);
    s.pitchMm         = clampValue<float>(s.pitchMm, PITCH_MM_MIN, PITCH_MM_MAX, changed);
    s.ledSettleUs     = clampValue<uint16_t>(s.ledSettleUs, LED_SETTLE_US_MIN, LED_SETTLE_US_MAX, changed);
    s.muxSettleUs     = clampValue<uint16_t>(s.muxSettleUs, MUX_SETTLE_US_MIN, MUX_SETTLE_US_MAX, changed);
    s.ledMaxOnUs      = clampValue<uint16_t>(s.ledMaxOnUs, s.ledSettleUs, LED_SETTLE_US_MAX, changed);
    s.touchOn         = clampValue<float>(s.touchOn, ATTENUATION_MIN, ATTENUATION_MAX, changed);
    s.touchOff        = clampValue<float>(s.touchOff, ATTENUATION_MIN, s.touchOn, changed);
    s.ghostMinScore   = clampValue<float>(s.ghostMinScore, ATTENUATION_MIN, ATTENUATION_MAX, changed);
    if (s.screenWmm <= 0.0f) { s.screenWmm = DEFAULT_SCREEN_W_MM; changed = true; }
    if (s.screenHmm <= 0.0f) { s.screenHmm = DEFAULT_SCREEN_H_MM; changed = true; }
    s.swapXY  = s.swapXY  ? 1 : 0;
    s.invertX = s.invertX ? 1 : 0;
    s.invertY = s.invertY ? 1 : 0;
    s.magic   = SETTINGS_MAGIC;
    s.version = SETTINGS_VERSION;
    s.size    = sizeof(Settings);
    s.crc     = settingsCrc(s);
    return !changed;
}

uint16_t settingsCrc(const Settings &s) {
    const uint8_t *p = reinterpret_cast<const uint8_t *>(&s);
    const size_t n = offsetof(Settings, crc);
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < n; ++i) {
        crc ^= static_cast<uint16_t>(p[i]) << 8;
        for (uint8_t b = 0; b < 8; ++b) {
            crc = (crc & 0x8000) ? static_cast<uint16_t>((crc << 1) ^ 0x1021) : static_cast<uint16_t>(crc << 1);
        }
    }
    return crc;
}

bool settingsSet(Settings &s, const char *key, const char *value) {
    float f = 0.0f;
    uint32_t u = 0;
    bool ok = true;
    if      (!strcmp(key, "boardsX"))  { ok = parseUint(value, u); if (ok) s.boards[AXIS_X] = static_cast<uint8_t>(u); }
    else if (!strcmp(key, "boardsY"))  { ok = parseUint(value, u); if (ok) s.boards[AXIS_Y] = static_cast<uint8_t>(u); }
    else if (!strcmp(key, "oblique"))  { ok = parseUint(value, u); if (ok) s.oblique = static_cast<uint8_t>(u); }
    else if (!strcmp(key, "eFirst"))   { ok = parseUint(value, u); if (ok) s.eChainFirstAxis = static_cast<uint8_t>(u); }
    else if (!strcmp(key, "rFirst"))   { ok = parseUint(value, u); if (ok) s.rChainFirstAxis = static_cast<uint8_t>(u); }
    else if (!strcmp(key, "reverse"))  { ok = parseUint(value, u); if (ok) s.reverseMask = static_cast<uint8_t>(u); }
    else if (!strcmp(key, "pitch"))    { ok = parseFloat(value, f); if (ok) s.pitchMm = f; }
    else if (!strcmp(key, "ledUs"))    { ok = parseUint(value, u); if (ok) s.ledSettleUs = static_cast<uint16_t>(u); }
    else if (!strcmp(key, "muxUs"))    { ok = parseUint(value, u); if (ok) s.muxSettleUs = static_cast<uint16_t>(u); }
    else if (!strcmp(key, "ledMaxUs")) { ok = parseUint(value, u); if (ok) s.ledMaxOnUs = static_cast<uint16_t>(u); }
    else if (!strcmp(key, "touchOn"))  { ok = parseFloat(value, f); if (ok) s.touchOn = f; }
    else if (!strcmp(key, "touchOff")) { ok = parseFloat(value, f); if (ok) s.touchOff = f; }
    else if (!strcmp(key, "ghost"))    { ok = parseFloat(value, f); if (ok) s.ghostMinScore = f; }
    else if (!strcmp(key, "scrX"))     { ok = parseFloat(value, f); if (ok) s.screenXmm = f; }
    else if (!strcmp(key, "scrY"))     { ok = parseFloat(value, f); if (ok) s.screenYmm = f; }
    else if (!strcmp(key, "scrW"))     { ok = parseFloat(value, f); if (ok) s.screenWmm = f; }
    else if (!strcmp(key, "scrH"))     { ok = parseFloat(value, f); if (ok) s.screenHmm = f; }
    else if (!strcmp(key, "swapXY"))   { ok = parseUint(value, u); if (ok) s.swapXY = static_cast<uint8_t>(u); }
    else if (!strcmp(key, "invertX"))  { ok = parseUint(value, u); if (ok) s.invertX = static_cast<uint8_t>(u); }
    else if (!strcmp(key, "invertY"))  { ok = parseUint(value, u); if (ok) s.invertY = static_cast<uint8_t>(u); }
    else { return false; }
    if (ok) {
        settingsValidate(s);
    }
    return ok;
}

size_t settingsToJson(const Settings &s, char *out, size_t cap) {
    const int n = snprintf(out, cap,
        "{\"t\":\"cfg\",\"boardsX\":%u,\"boardsY\":%u,\"oblique\":%u,\"eFirst\":%u,\"rFirst\":%u,"
        "\"reverse\":%u,\"pitch\":%.2f,\"ledUs\":%u,\"muxUs\":%u,\"ledMaxUs\":%u,"
        "\"touchOn\":%.3f,\"touchOff\":%.3f,\"ghost\":%.3f,"
        "\"scrX\":%.1f,\"scrY\":%.1f,\"scrW\":%.1f,\"scrH\":%.1f,"
        "\"swapXY\":%u,\"invertX\":%u,\"invertY\":%u}",
        s.boards[AXIS_X], s.boards[AXIS_Y], s.oblique, s.eChainFirstAxis, s.rChainFirstAxis,
        s.reverseMask, static_cast<double>(s.pitchMm), s.ledSettleUs, s.muxSettleUs, s.ledMaxOnUs,
        static_cast<double>(s.touchOn), static_cast<double>(s.touchOff), static_cast<double>(s.ghostMinScore),
        static_cast<double>(s.screenXmm), static_cast<double>(s.screenYmm),
        static_cast<double>(s.screenWmm), static_cast<double>(s.screenHmm),
        s.swapXY, s.invertX, s.invertY);
    return (n < 0) ? 0 : ((size_t)n >= cap ? cap - 1 : (size_t)n);
}

} // namespace irt
