/**
 * @file        Entry.cpp
 * @brief       Arduino entry points for both RP2350 cores (forwarders only).
 *              Kept out of the .ino so the Arduino builder does not have to
 *              generate prototypes for them.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#include <Arduino.h>
#include "App.h"

void setup() { irt::appSetup(); }

void loop() { irt::appLoop(); }

void setup1() { irt::appSetup1(); }

void loop1() { irt::appLoop1(); }
