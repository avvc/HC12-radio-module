/**
 * @file        Settings.h
 * @brief       Runtime-adjustable settings (frame geometry, optical timing,
 *              detection thresholds, screen mapping) with factory defaults,
 *              range validation and CRC.  Pure C++ - no Arduino dependency,
 *              so the same code runs in the desktop simulation test.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>
#include <stddef.h>

namespace irt {

struct Settings {
    uint32_t magic;
    uint16_t version;
    uint16_t size;

    // --- Frame geometry / wiring ---
    uint8_t  boards[2];          // boards per axis (X, Y); same count of emitters and receivers
    uint8_t  oblique;            // oblique beams +-K (0 = straight only)
    uint8_t  eChainFirstAxis;    // which emitter side is first on the chain
    uint8_t  rChainFirstAxis;    // which receiver side is first after the emitters
    uint8_t  reverseMask;        // REV_EX | REV_EY | REV_RX | REV_RY
    float    pitchMm;

    // --- Optical timing ---
    uint16_t ledSettleUs;
    uint16_t muxSettleUs;
    uint16_t ledMaxOnUs;

    // --- Detection ---
    float    touchOn;
    float    touchOff;
    float    ghostMinScore;

    // --- Screen area inside the frame (frame coordinates, mm) ---
    float    screenXmm;
    float    screenYmm;
    float    screenWmm;
    float    screenHmm;
    uint8_t  swapXY;
    uint8_t  invertX;
    uint8_t  invertY;
    uint8_t  reserved;

    uint16_t crc;
};

/** @brief Fills @p s with factory defaults (17" 5:4, 5 mm boards). */
void settingsDefaults(Settings &s);

/** @brief Clamps every field into its legal range; returns true if nothing had to change. */
bool settingsValidate(Settings &s);

/** @brief CRC-16/CCITT over the structure without the crc field. */
uint16_t settingsCrc(const Settings &s);

/** @brief Applies "key value" from the serial protocol; returns false for unknown key / bad value. */
bool settingsSet(Settings &s, const char *key, const char *value);

/** @brief Writes all settings as one JSON object into @p out; returns bytes written. */
size_t settingsToJson(const Settings &s, char *out, size_t cap);

} // namespace irt
