/**
 * @file        PinConfig.h
 * @brief       GPIO assignment of the IR touch controller board (rev B).
 *              Matches kicad/controller: series resistors R1..R9 -> FFC J1.
 *              Identical on Raspberry Pi Pico 2 and Pico 2 W (the W uses
 *              GPIO23/24/25/29 internally - none of them is used here).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>

namespace irt {

// --- Emitter chain (TLC5916 constant-current shift registers) ---
constexpr uint8_t PIN_E_CLK = 2;     // GP2  -> FFC 13
constexpr uint8_t PIN_E_DAT = 3;     // GP3  -> FFC 14
constexpr uint8_t PIN_E_LAT = 4;     // GP4  -> FFC 12
constexpr uint8_t PIN_E_OE  = 5;     // GP5  -> FFC 11, active LOW, pulled high on the board

// --- Receiver chain (74LVC1G79 walking-zero board select + 74HC4051) ---
constexpr uint8_t PIN_R_CLK = 6;     // GP6  -> FFC 9
constexpr uint8_t PIN_R_DAT = 7;     // GP7  -> FFC 10
constexpr uint8_t PIN_S0    = 8;     // GP8  -> FFC 6
constexpr uint8_t PIN_S1    = 9;     // GP9  -> FFC 7
constexpr uint8_t PIN_S2    = 10;    // GP10 -> FFC 8

// --- Analog inputs ---
constexpr uint8_t PIN_ANA       = 26;   // GP26 / ADC0: buffered ANA bus (TLV9061)
constexpr uint8_t ADC_INPUT_ANA = 0;    // ADC channel of PIN_ANA
constexpr uint8_t PIN_V5_MON    = 27;   // GP27 / ADC1: +5V chain supply through 10k/10k
constexpr uint8_t ADC_INPUT_V5  = 1;

} // namespace irt
