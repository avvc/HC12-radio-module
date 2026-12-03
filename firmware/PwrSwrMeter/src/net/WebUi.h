/**
 * @file        WebUi.h
 * @brief       Wi-Fi access point + small built-in HTTP server: live readings, settings,
 *              calibration, log viewer (with verbose toggle). Switched on / off from the
 *              menu or the page itself. Runs in the network task only.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 *
 * @note        Endpoints: /  /api/status  /api/log  /api/set?key=value
 *              /api/cal?band=0|1&ch=fwd|ref&pt=1|2&w=<watts>  /api/calreset  /api/peakreset
 */
#pragma once

#include <Arduino.h>

namespace WebUi {

void begin();

/**
 * @brief   Starts / stops the AP to follow the setting and serves one client step.
 * @param   nowMs   current millis()
 */
void service(unsigned long nowMs);

/** @brief One-line status for the display ("PWR-SWR-AB12 192.168.4.1" or "WiFi off"). */
void statusText(char* out, size_t outSize);

}  // namespace WebUi
