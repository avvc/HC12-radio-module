/**
 * @file        IrTouchController.ino
 * @brief       IR touch frame controller (Raspberry Pi Pico 2 / Pico 2 W).
 *              Thin sketch: setup()/loop() (core 0) and setup1()/loop1() (core 1)
 *              are defined in src/app/Entry.cpp, which only forwards to App.
 *              Board: "Raspberry Pi Pico 2" or "Raspberry Pi Pico 2W"
 *              (arduino-pico core), Tools -> USB Stack: "Adafruit TinyUSB".
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 *
 * @note        Coding standard: no String, no delay(), all parameters in src/config.
 */
#include "src/app/App.h"
