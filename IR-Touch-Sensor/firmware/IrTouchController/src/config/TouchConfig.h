/**
 * @file        TouchConfig.h
 * @brief       Touch detection, ghost rejection and tracking parameters.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>

namespace irt {

constexpr uint8_t MAX_CONTACTS            = 5;      // also sizes the HID report
constexpr uint8_t MAX_CANDIDATES_PER_AXIS = 8;

// Attenuation thresholds (0 = beam clear, 1 = fully blocked); runtime-adjustable
constexpr float DEFAULT_TOUCH_ON          = 0.40f;  // run starts
constexpr float DEFAULT_TOUCH_OFF         = 0.25f;  // run continues (hysteresis)
constexpr float DEFAULT_GHOST_MIN_SCORE   = 0.30f;  // oblique-beam evidence for an X/Y pair
constexpr float GHOST_RADIUS_MIN_MM       = 3.0f;   // oblique beam must pass this close
constexpr float ATTENUATION_MIN           = 0.0f;
constexpr float ATTENUATION_MAX           = 1.0f;

// Reference (no-touch) tracking: ref += (signal - ref) / 2^SHIFT while nothing is touched
constexpr uint8_t BASELINE_ADAPT_SHIFT    = 6;
constexpr float   BASELINE_ADAPT_MAX_ATT  = 0.10f;  // only adapt beams this clear

// Tracking
constexpr float   TRACK_MAX_JUMP_MM       = 40.0f;
constexpr float   TRACK_SMOOTHING         = 0.5f;   // 1 = no smoothing
constexpr uint8_t TOUCH_DOWN_FRAMES       = 2;      // frames before a contact is reported
constexpr uint8_t TOUCH_UP_FRAMES         = 3;      // missed frames before it is lifted
constexpr uint8_t CONTACT_ID_MODULO       = 128;    // HID contact identifiers cycle 0..127

} // namespace irt
