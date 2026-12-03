/**
 * @file        Logger.h
 * @brief       Thread-safe logger: every line goes to Serial and into a fixed-size ring
 *              buffer that the web UI shows. Debug lines only when verbose logging is on.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <Arduino.h>

enum class LogLevel : uint8_t { Error, Warn, Info, Debug };

namespace Logger {

void begin();                    // create the mutex (call once, before the tasks start)
void setVerbose(bool enabled);   // Debug lines on / off
bool isVerbose();

/**
 * @brief   printf-style log line with uptime and level tag.
 * @param   level   severity; Debug is dropped unless verbose
 * @param   fmt     printf format
 */
void log(LogLevel level, const char* fmt, ...) __attribute__((format(printf, 2, 3)));

/**
 * @brief   Copies the buffered lines, oldest first, one per line.
 * @param   out       destination buffer
 * @param   outSize   its size (always 0-terminated)
 * @return  size_t    number of characters written
 */
size_t copyAll(char* out, size_t outSize);

}  // namespace Logger
