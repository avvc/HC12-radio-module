/**
 * @file        ChainDriver.h
 * @brief       Low-level access to the segment chains on the FFC bus:
 *              - emitter chain: TLC5916 shift registers, one LED walked along
 *                the chain one clock per step (E_CLK/E_DAT/E_LAT, ~E_OE pulse);
 *              - receiver chain: one 74LVC1G79 per receiver board carrying a
 *                walking ZERO (Q = 0 enables that board's 74HC4051), S0..S2
 *                pick the phototransistor, ADC0 reads the buffered ANA bus.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 *
 * @note        Only core 1 (the scanner) may call this driver.
 */
#pragma once
#include <stdint.h>

namespace irt {

class ChainDriver {
public:
    /** @brief Configures GPIO and ADC, LEDs off, all receiver boards deselected. */
    void begin();
    /** @brief Sets the chain lengths (boards on the emitter / receiver chain). */
    void setBoards(uint16_t emitterBoards, uint16_t receiverBoards);

    /** @brief Loads a single '1' at walking step 0 (first LED of the chain) and latches it. */
    void emitterFirst();
    /** @brief Moves the lit bit one LED further along the chain and latches it. */
    void emitterNext();
    /** @brief Clears every emitter register (no LED selected). */
    void emitterClear();
    /** @brief Chain index (board * 8 + D-position) of walking step @p step. */
    uint16_t emitterIndexOfStep(uint16_t step) const;
    /** @brief Walks to an arbitrary step (diagnostics); slow - reloads the chain. */
    void emitterGoto(uint16_t step);

    void ledOn();
    void ledOff();

    /** @brief Routes receiver @p chainIndex (board * 8 + Q-position) onto ANA. */
    void selectReceiver(uint16_t chainIndex);
    /** @brief Disconnects every receiver board from ANA. */
    void deselectReceivers();

    /** @brief Averaged 12-bit conversion of the ANA bus. */
    uint16_t readAna();
    /** @brief +5V chain supply in volts (ADC1 through the 1:2 divider). */
    float readSupply();

private:
    void pulse(uint8_t pin);
    void edgeWait() const;

    uint16_t eBoards_ = 0;
    uint16_t rBoards_ = 0;
    int32_t  rSelected_ = -1;   // board currently holding the walking zero
};

} // namespace irt
