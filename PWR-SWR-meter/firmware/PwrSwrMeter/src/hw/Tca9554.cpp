/**
 * @file        Tca9554.cpp
 * @brief       TCA9554 register access (register map fixed by the chip).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "Tca9554.h"

namespace {
constexpr uint8_t REG_INPUT = 0x00;
constexpr uint8_t REG_OUTPUT = 0x01;
constexpr uint8_t REG_POLARITY = 0x02;
constexpr uint8_t REG_CONFIG = 0x03;
constexpr uint8_t POLARITY_NORMAL = 0x00;
}  // namespace

Tca9554::Tca9554() : wire_(nullptr), address_(0) {}

bool Tca9554::begin(TwoWire& wire, uint8_t address, uint8_t directionMask, uint8_t outputs) {
    wire_ = &wire;
    address_ = address;
    return writeRegister(REG_OUTPUT, outputs) && writeRegister(REG_POLARITY, POLARITY_NORMAL) &&
           writeRegister(REG_CONFIG, directionMask);
}

bool Tca9554::readInputs(uint8_t& value) {
    if (wire_ == nullptr) {
        return false;
    }
    wire_->beginTransmission(address_);
    wire_->write(REG_INPUT);
    if (wire_->endTransmission() != 0) {
        return false;
    }
    if (wire_->requestFrom(address_, (uint8_t)1) != 1) {
        return false;
    }
    value = (uint8_t)wire_->read();
    return true;
}

bool Tca9554::writeOutputs(uint8_t value) { return writeRegister(REG_OUTPUT, value); }

bool Tca9554::writeRegister(uint8_t reg, uint8_t value) {
    if (wire_ == nullptr) {
        return false;
    }
    wire_->beginTransmission(address_);
    wire_->write(reg);
    wire_->write(value);
    return wire_->endTransmission() == 0;
}
