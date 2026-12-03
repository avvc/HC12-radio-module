/**
 * @file        Ads1115.cpp
 * @brief       ADS1115 register access (datasheet SBAS444). Register map and bit fields
 *              are fixed by the chip, so they live here and not in the config.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "Ads1115.h"

namespace {
constexpr uint8_t REG_CONVERSION = 0x00;
constexpr uint8_t REG_CONFIG = 0x01;
constexpr uint16_t CFG_OS_START = 0x8000;       // write: start / read: 1 = idle (done)
constexpr uint16_t CFG_MUX_SINGLE_AIN0 = 0x4000;
constexpr uint8_t CFG_MUX_SHIFT = 12;
constexpr uint8_t CFG_PGA_SHIFT = 9;
constexpr uint16_t CFG_MODE_SINGLE = 0x0100;
constexpr uint8_t CFG_DR_SHIFT = 5;
constexpr uint16_t CFG_COMP_DISABLE = 0x0003;
constexpr float ADC_HALF_SCALE_COUNTS = 32768.0f;
}  // namespace

Ads1115::Ads1115() : wire_(nullptr), address_(0), pgaCode_(0) {}

bool Ads1115::begin(TwoWire& wire, uint8_t address) {
    wire_ = &wire;
    address_ = address;
    uint16_t cfg = 0;
    return readRegister(REG_CONFIG, cfg);
}

bool Ads1115::startSingleShot(uint8_t channel, uint8_t pgaCode, uint8_t rateCode) {
    pgaCode_ = pgaCode;
    const uint16_t cfg = CFG_OS_START | (uint16_t)(CFG_MUX_SINGLE_AIN0 | ((uint16_t)(channel & 0x03) << CFG_MUX_SHIFT)) |
                         (uint16_t)((pgaCode & 0x07) << CFG_PGA_SHIFT) | CFG_MODE_SINGLE |
                         (uint16_t)((rateCode & 0x07) << CFG_DR_SHIFT) | CFG_COMP_DISABLE;
    return writeRegister(REG_CONFIG, cfg);
}

bool Ads1115::isReady(bool& ready) {
    uint16_t cfg = 0;
    if (!readRegister(REG_CONFIG, cfg)) {
        return false;
    }
    ready = (cfg & CFG_OS_START) != 0;
    return true;
}

bool Ads1115::readVolts(float& volts) {
    uint16_t raw = 0;
    if (!readRegister(REG_CONVERSION, raw)) {
        return false;
    }
    volts = (float)(int16_t)raw * fullScaleVolts(pgaCode_) / ADC_HALF_SCALE_COUNTS;
    return true;
}

bool Ads1115::writeRegister(uint8_t reg, uint16_t value) {
    if (wire_ == nullptr) {
        return false;
    }
    wire_->beginTransmission(address_);
    wire_->write(reg);
    wire_->write((uint8_t)(value >> 8));
    wire_->write((uint8_t)(value & 0xFF));
    return wire_->endTransmission() == 0;
}

bool Ads1115::readRegister(uint8_t reg, uint16_t& value) {
    if (wire_ == nullptr) {
        return false;
    }
    wire_->beginTransmission(address_);
    wire_->write(reg);
    if (wire_->endTransmission() != 0) {
        return false;
    }
    if (wire_->requestFrom(address_, (uint8_t)2) != 2) {
        return false;
    }
    const uint8_t hi = (uint8_t)wire_->read();
    const uint8_t lo = (uint8_t)wire_->read();
    value = (uint16_t)((hi << 8) | lo);
    return true;
}

float Ads1115::fullScaleVolts(uint8_t pgaCode) {
    switch (pgaCode) {
        case 0: return 6.144f;
        case 1: return 4.096f;
        case 2: return 2.048f;
        case 3: return 1.024f;
        case 4: return 0.512f;
        default: return 0.256f;
    }
}
