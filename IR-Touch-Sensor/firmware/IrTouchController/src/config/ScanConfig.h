/**
 * @file        ScanConfig.h
 * @brief       Frame geometry limits and defaults, chain wiring order and
 *              ADC parameters.  Runtime values live in Settings; these are
 *              compile-time limits and factory defaults.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 *
 * @note        Default frame = 17" 5:4 monitor with 5 mm boards:
 *              9 boards along X (top emitters / bottom receivers),
 *              7 boards along Y (left emitters / right receivers).
 */
#pragma once
#include <stdint.h>

namespace irt {

// --- Hardware limits ---
constexpr uint8_t  POSITIONS_PER_BOARD    = 8;
constexpr uint8_t  MAX_BOARDS_PER_AXIS    = 48;                     // 85" with 5 mm boards
constexpr uint16_t MAX_POSITIONS_PER_AXIS = MAX_BOARDS_PER_AXIS * POSITIONS_PER_BOARD;
constexpr uint8_t  AXIS_COUNT             = 2;                      // 0 = X, 1 = Y
constexpr uint8_t  MAX_OBLIQUE            = 4;                      // beams to +-4 neighbours
constexpr uint8_t  BEAMS_PER_EMITTER      = 2 * MAX_OBLIQUE + 1;

// --- Factory defaults ---
constexpr uint8_t  DEFAULT_BOARDS_X       = 9;
constexpr uint8_t  DEFAULT_BOARDS_Y       = 7;
constexpr float    DEFAULT_PITCH_MM       = 5.0f;
constexpr float    PITCH_MM_MIN           = 2.0f;
constexpr float    PITCH_MM_MAX           = 20.0f;
constexpr uint8_t  DEFAULT_OBLIQUE        = 3;

// --- Chain order (one FFC chain around the frame, controller bottom-left) ---
// Emitter chain: left side (Y, bottom -> top) then top side (X, left -> right).
// Receiver chain: right side (Y, top -> bottom) then bottom side (X, right -> left).
// Frame coordinates: origin top-left, X to the right, Y downwards.
constexpr uint8_t  AXIS_X = 0;
constexpr uint8_t  AXIS_Y = 1;
constexpr uint8_t  DEFAULT_E_CHAIN_FIRST_AXIS = AXIS_Y;
constexpr uint8_t  DEFAULT_R_CHAIN_FIRST_AXIS = AXIS_Y;
// Reverse bits: chain index runs against the frame coordinate on that side.
constexpr uint8_t  REV_EX = 0x01;
constexpr uint8_t  REV_EY = 0x02;
constexpr uint8_t  REV_RX = 0x04;
constexpr uint8_t  REV_RY = 0x08;
constexpr uint8_t  DEFAULT_REVERSE_MASK = REV_EY | REV_RX;

// TLC5916 shift direction: true = SDI enters at OUT0 and moves towards OUT7 -> SDO.
// Verify at bring-up with the "LED <n>" serial command (camera / phone).
constexpr bool     TLC_SHIFT_INTO_OUT0 = true;

// --- ADC ---
constexpr uint8_t  ADC_SAMPLES_PER_READ = 2;        // averaged conversions per beam
constexpr uint16_t ADC_FULL_SCALE       = 4095;
constexpr uint16_t MIN_REFERENCE_SIGNAL = 60;       // counts; weaker beams are marked dead
constexpr float    V5_DIVIDER_RATIO     = 2.0f;     // R13/R14 = 10k/10k
constexpr float    ADC_VREF_V           = 3.3f;

} // namespace irt
