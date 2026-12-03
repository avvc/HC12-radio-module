/**
 * @file        Tca9554.h
 * @brief       Minimal TCA9554 8-bit I/O expander driver (inputs read, outputs written).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <Arduino.h>
#include <Wire.h>

class Tca9554 {
public:
    Tca9554();

    /**
     * @brief   Sets the output latch first, then the direction (no glitch on the outputs).
     * @param   directionMask   1 = input, 0 = output
     * @param   outputs         initial output levels
     * @return  bool            false on an I2C error
     */
    bool begin(TwoWire& wire, uint8_t address, uint8_t directionMask, uint8_t outputs);

    bool readInputs(uint8_t& value);    // input port register
    bool writeOutputs(uint8_t value);   // output port register

private:
    bool writeRegister(uint8_t reg, uint8_t value);

    TwoWire* wire_;
    uint8_t address_;
};
