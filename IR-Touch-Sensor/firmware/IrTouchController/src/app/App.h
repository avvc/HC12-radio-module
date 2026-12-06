/**
 * @file        App.h
 * @brief       Application orchestration.  Core 0: settings, touch pipeline
 *              (detector -> tracker -> HID), diagnostics protocol, status LED,
 *              watchdog.  Core 1: the optical scanner.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once

namespace irt {

void appSetup();    // core 0
void appLoop();     // core 0
void appSetup1();   // core 1
void appLoop1();    // core 1

} // namespace irt
