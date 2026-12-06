/**
 * @file        ChainDriver.cpp
 * @brief       Bit-banged chain clocking, LED gating, mux selection and ADC.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 *
 * @note        edgeWait() is a few-hundred-nanosecond NOP loop that shapes
 *              the chain clock for long FFC lines; it is a signal-timing
 *              element, not a program delay.  Everything slower uses the
 *              micros()-based state machine of the scanner.
 */
#include "ChainDriver.h"
#include "../config/Config.h"

#include <Arduino.h>
#include "hardware/adc.h"
#include "hardware/gpio.h"

namespace irt {

namespace {
constexpr uint8_t OUTPUT_PINS[] = {PIN_E_CLK, PIN_E_DAT, PIN_E_LAT, PIN_E_OE,
                                   PIN_R_CLK, PIN_R_DAT, PIN_S0, PIN_S1, PIN_S2};
constexpr uint8_t MUX_MASK_S0 = 0x01;
constexpr uint8_t MUX_MASK_S1 = 0x02;
constexpr uint8_t MUX_MASK_S2 = 0x04;
}

void ChainDriver::edgeWait() const {
    for (uint32_t i = 0; i < CHAIN_HALF_PERIOD_LOOPS; ++i) {
        __asm volatile("nop");
    }
}

void ChainDriver::pulse(uint8_t pin) {
    edgeWait();
    gpio_put(pin, true);
    edgeWait();
    gpio_put(pin, false);
}

void ChainDriver::begin() {
    for (uint8_t pin : OUTPUT_PINS) {
        gpio_init(pin);
        gpio_set_dir(pin, GPIO_OUT);
        gpio_put(pin, false);
    }
    gpio_put(PIN_E_OE, true);           // LEDs off (active low)
    adc_init();
    adc_gpio_init(PIN_ANA);
    adc_gpio_init(PIN_V5_MON);
    adc_select_input(ADC_INPUT_ANA);
}

void ChainDriver::setBoards(uint16_t emitterBoards, uint16_t receiverBoards) {
    eBoards_ = emitterBoards;
    rBoards_ = receiverBoards;
    emitterClear();
    deselectReceivers();
}

uint16_t ChainDriver::emitterIndexOfStep(uint16_t step) const {
    const uint16_t board = step / POSITIONS_PER_BOARD;
    const uint16_t bit   = step % POSITIONS_PER_BOARD;
    const uint16_t out   = TLC_SHIFT_INTO_OUT0 ? bit : static_cast<uint16_t>(POSITIONS_PER_BOARD - 1 - bit);
    return static_cast<uint16_t>(board * POSITIONS_PER_BOARD + out);
}

void ChainDriver::emitterClear() {
    gpio_put(PIN_E_DAT, false);
    const uint32_t bits = static_cast<uint32_t>(eBoards_) * POSITIONS_PER_BOARD;
    for (uint32_t i = 0; i < bits; ++i) {
        pulse(PIN_E_CLK);
    }
    pulse(PIN_E_LAT);
}

void ChainDriver::emitterFirst() {
    // The last bit shifted in sits at step 0; everything before it must be zero.
    emitterClear();
    gpio_put(PIN_E_DAT, true);
    pulse(PIN_E_CLK);
    gpio_put(PIN_E_DAT, false);
    pulse(PIN_E_LAT);
}

void ChainDriver::emitterNext() {
    gpio_put(PIN_E_DAT, false);
    pulse(PIN_E_CLK);
    pulse(PIN_E_LAT);
}

void ChainDriver::emitterGoto(uint16_t step) {
    emitterFirst();
    for (uint16_t i = 0; i < step; ++i) {
        gpio_put(PIN_E_DAT, false);
        pulse(PIN_E_CLK);
    }
    pulse(PIN_E_LAT);
}

void ChainDriver::ledOn()  { gpio_put(PIN_E_OE, false); }
void ChainDriver::ledOff() { gpio_put(PIN_E_OE, true); }

void ChainDriver::deselectReceivers() {
    gpio_put(PIN_R_DAT, true);
    for (uint16_t i = 0; i < rBoards_; ++i) {
        pulse(PIN_R_CLK);
    }
    rSelected_ = -1;
}

void ChainDriver::selectReceiver(uint16_t chainIndex) {
    const int32_t board = chainIndex / POSITIONS_PER_BOARD;
    const uint8_t ch    = static_cast<uint8_t>(chainIndex % POSITIONS_PER_BOARD);
    if (board != rSelected_) {
        // The first bit shifted travels furthest: feed the farthest board first.
        for (int32_t k = static_cast<int32_t>(rBoards_) - 1; k >= 0; --k) {
            gpio_put(PIN_R_DAT, k != board);
            pulse(PIN_R_CLK);
        }
        gpio_put(PIN_R_DAT, true);
        rSelected_ = board;
    }
    gpio_put(PIN_S0, (ch & MUX_MASK_S0) != 0);
    gpio_put(PIN_S1, (ch & MUX_MASK_S1) != 0);
    gpio_put(PIN_S2, (ch & MUX_MASK_S2) != 0);
}

uint16_t ChainDriver::readAna() {
    uint32_t sum = 0;
    for (uint8_t i = 0; i < ADC_SAMPLES_PER_READ; ++i) {
        sum += adc_read();
    }
    return static_cast<uint16_t>(sum / ADC_SAMPLES_PER_READ);
}

float ChainDriver::readSupply() {
    adc_select_input(ADC_INPUT_V5);
    const uint16_t raw = adc_read();
    adc_select_input(ADC_INPUT_ANA);
    return static_cast<float>(raw) * ADC_VREF_V / ADC_FULL_SCALE * V5_DIVIDER_RATIO;
}

} // namespace irt
