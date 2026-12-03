/**
 * @file        AppTasks.h
 * @brief       Creates the FreeRTOS tasks: measurement (I2C, alarm), UI (display, input,
 *              settings save) and network (Wi-Fi AP + web UI). Each task is registered
 *              with the task watchdog.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

namespace AppTasks {

/** @brief Configures the watchdog and starts all tasks; returns false if one failed. */
bool start();

}  // namespace AppTasks
