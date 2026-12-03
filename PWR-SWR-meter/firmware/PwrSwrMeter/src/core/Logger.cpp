/**
 * @file        Logger.cpp
 * @brief       Ring-buffer logger implementation (static storage, FreeRTOS mutex).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "Logger.h"

#include <stdarg.h>
#include <string.h>

#include "../config/Config.h"

namespace {

char lines_[LOG_LINE_COUNT][LOG_LINE_LEN];
uint8_t head_ = 0;     // next slot to write
uint8_t count_ = 0;    // lines stored
SemaphoreHandle_t mutex_ = nullptr;
volatile bool verbose_ = VERBOSE_LOG_DEFAULT;

const char* levelTag(LogLevel level) {
    switch (level) {
        case LogLevel::Error: return "ERR";
        case LogLevel::Warn: return "WRN";
        case LogLevel::Info: return "INF";
        default: return "DBG";
    }
}

}  // namespace

void Logger::begin() {
    if (mutex_ == nullptr) {
        mutex_ = xSemaphoreCreateMutex();
    }
}

void Logger::setVerbose(bool enabled) { verbose_ = enabled; }

bool Logger::isVerbose() { return verbose_; }

void Logger::log(LogLevel level, const char* fmt, ...) {
    if (level == LogLevel::Debug && !verbose_) {
        return;
    }
    char line[LOG_LINE_LEN];
    int n = snprintf(line, sizeof(line), "%8lu %s ", (unsigned long)millis(), levelTag(level));
    if (n < 0) {
        return;
    }
    if ((size_t)n >= sizeof(line)) {
        n = sizeof(line) - 1;
    }
    va_list args;
    va_start(args, fmt);
    vsnprintf(line + n, sizeof(line) - (size_t)n, fmt, args);
    va_end(args);

    Serial.println(line);

    if (mutex_ != nullptr && xSemaphoreTake(mutex_, pdMS_TO_TICKS(LOG_MUTEX_TIMEOUT_MS)) == pdTRUE) {
        strncpy(lines_[head_], line, LOG_LINE_LEN - 1);
        lines_[head_][LOG_LINE_LEN - 1] = '\0';
        head_ = (uint8_t)((head_ + 1) % LOG_LINE_COUNT);
        if (count_ < LOG_LINE_COUNT) {
            count_++;
        }
        xSemaphoreGive(mutex_);
    }
}

size_t Logger::copyAll(char* out, size_t outSize) {
    if (out == nullptr || outSize == 0) {
        return 0;
    }
    out[0] = '\0';
    size_t used = 0;
    if (mutex_ == nullptr || xSemaphoreTake(mutex_, pdMS_TO_TICKS(LOG_MUTEX_TIMEOUT_MS)) != pdTRUE) {
        return 0;
    }
    uint8_t idx = (uint8_t)((head_ + LOG_LINE_COUNT - count_) % LOG_LINE_COUNT);
    for (uint8_t i = 0; i < count_; i++) {
        const size_t len = strlen(lines_[idx]);
        if (used + len + 2 > outSize) {
            break;
        }
        memcpy(out + used, lines_[idx], len);
        used += len;
        out[used++] = '\n';
        idx = (uint8_t)((idx + 1) % LOG_LINE_COUNT);
    }
    out[used] = '\0';
    xSemaphoreGive(mutex_);
    return used;
}
