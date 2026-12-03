/**
 * @file        Input.h
 * @brief       User input abstraction: three buttons (version B) or three touch zones on
 *              the bottom bar of the CYD screen (version A) give the same events.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <Arduino.h>

enum class InputEvent : uint8_t { None, Up, Down, Ok, OkLong };

namespace Input {

bool begin();

/**
 * @brief   Samples the buttons / touch panel once; never waits.
 * @param   nowMs       current millis()
 * @return  InputEvent  None when nothing happened
 */
InputEvent poll(unsigned long nowMs);

}  // namespace Input
