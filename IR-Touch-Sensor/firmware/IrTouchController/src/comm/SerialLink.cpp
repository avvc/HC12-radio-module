/**
 * @file        SerialLink.cpp
 * @brief       Non-blocking USB-CDC line reader / writer.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#include "SerialLink.h"

#include <Adafruit_TinyUSB.h>
#include <Arduino.h>
#include <string.h>

namespace irt {

namespace {
constexpr char LINE_END = '\n';
constexpr char CARRIAGE = '\r';
}

void SerialLink::begin() { Serial.begin(CDC_BAUD); }

bool SerialLink::connected() const { return static_cast<bool>(Serial); }

const char *SerialLink::pollLine() {
    while (Serial.available() > 0) {
        const int c = Serial.read();
        if (c < 0) {
            break;
        }
        if (c == CARRIAGE) {
            continue;
        }
        if (c == LINE_END) {
            const bool bad = overflow_;
            rx_[rxLen_] = '\0';
            memcpy(line_, rx_, rxLen_ + 1);
            rxLen_ = 0;
            overflow_ = false;
            if (bad) {
                continue;               // drop over-long lines entirely
            }
            return line_;
        }
        if (rxLen_ + 1 < CMD_LINE_MAX) {
            rx_[rxLen_++] = static_cast<char>(c);
        } else {
            overflow_ = true;
        }
    }
    return nullptr;
}

bool SerialLink::sendLine(const char *line, size_t len) {
    if (!Serial || Serial.availableForWrite() < static_cast<int>(len + 1)) {
        return false;
    }
    Serial.write(reinterpret_cast<const uint8_t *>(line), len);
    Serial.write(static_cast<uint8_t>(LINE_END));
    return true;
}

void SerialLink::sendReply(const char *line, size_t len) {
    if (!Serial) {
        return;
    }
    Serial.write(reinterpret_cast<const uint8_t *>(line), len);
    Serial.write(static_cast<uint8_t>(LINE_END));
}

} // namespace irt
