/**
 * @file        Ads1115.h
 * @brief       Minimal non-blocking ADS1115 driver: start a single-shot conversion, poll
 *              for completion later, read the result in volts. No waiting inside.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <Arduino.h>
#include <Wire.h>

class Ads1115 {
public:
    Ads1115();

    /**
     * @brief   Binds the driver to a bus/address and probes the chip.
     * @return  bool    true if the chip answered
     */
    bool begin(TwoWire& wire, uint8_t address);

    /**
     * @brief   Starts one single-ended conversion.
     * @param   channel   AIN0..AIN3
     * @param   pgaCode   config bits 11:9 (full scale range)
     * @param   rateCode  config bits 7:5 (data rate)
     * @return  bool      false on an I2C error
     */
    bool startSingleShot(uint8_t channel, uint8_t pgaCode, uint8_t rateCode);

    /**
     * @brief   Checks the OS bit: has the conversion started last finished?
     * @param   ready   out: true when the result can be read
     * @return  bool    false on an I2C error
     */
    bool isReady(bool& ready);

    /**
     * @brief   Reads the last result and converts it with the PGA used to start it.
     * @param   volts   out: input voltage
     * @return  bool    false on an I2C error
     */
    bool readVolts(float& volts);

private:
    bool writeRegister(uint8_t reg, uint16_t value);
    bool readRegister(uint8_t reg, uint16_t& value);
    static float fullScaleVolts(uint8_t pgaCode);

    TwoWire* wire_;
    uint8_t address_;
    uint8_t pgaCode_;
};
