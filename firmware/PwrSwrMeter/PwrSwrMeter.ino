/**
 * @file        PwrSwrMeter.ino
 * @brief       PWR/SWR meter 144/430 MHz, 50 W - firmware entry point. Thin orchestrator:
 *              starts serial, logger and settings, then hands over to the FreeRTOS tasks
 *              (src/app/AppTasks.cpp). Builds for both versions:
 *              - "ESP32C3 Dev Module": version B (SuperMini + ST7735 + buttons)
 *              - "ESP32 Dev Module":   version A (CYD with touch)
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 *
 * @note        No String class, no delay(): see the project coding standards.
 */
#include "src/app/AppTasks.h"
#include "src/config/Config.h"
#include "src/core/Logger.h"
#include "src/meter/Settings.h"

void setup() {
    Serial.begin(SERIAL_BAUD_RATE);
    Logger::begin();
    Logger::log(LogLevel::Info, "%s fw %s on %s", FIRMWARE_NAME, FIRMWARE_VERSION, TARGET_NAME);
    Settings::begin();
    AppTasks::start();
}

void loop() {
    // all work runs in the FreeRTOS tasks; the Arduino loop task is not needed
    vTaskDelete(nullptr);
}
