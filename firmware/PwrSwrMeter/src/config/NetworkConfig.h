/**
 * @file        NetworkConfig.h
 * @brief       Wi-Fi access point and built-in web UI settings.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 *
 * @note        Change WIFI_AP_PASSWORD before use (min 8 characters). Wi-Fi is off by default
 *              and is switched on from the menu (or kept on once enabled: it is saved).
 */
#pragma once

#include <stdint.h>
#include <stddef.h>

constexpr const char* WIFI_AP_SSID_PREFIX = "PWR-SWR-";   // + last 2 MAC bytes
constexpr const char* WIFI_AP_PASSWORD = "swrmeter50";
constexpr uint8_t WIFI_AP_CHANNEL = 6;
constexpr uint8_t WIFI_AP_MAX_CLIENTS = 2;
constexpr bool WIFI_DEFAULT_ENABLED = false;
constexpr size_t WIFI_SSID_MAX_LEN = 33;

constexpr uint16_t HTTP_PORT = 80;
constexpr size_t HTTP_REQUEST_BUFFER_SIZE = 768;
constexpr size_t HTTP_JSON_BUFFER_SIZE = 1024;
constexpr size_t HTTP_PARAM_MAX_LEN = 24;
constexpr size_t HTTP_WRITE_CHUNK = 1024;
constexpr uint32_t HTTP_CLIENT_TIMEOUT_MS = 1500UL;
