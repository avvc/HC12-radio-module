/**
 * @file        NetworkConfig.h
 * @brief       WiFi / web portal parameters (Pico 2 W only).  No credentials
 *              are stored here: the default access-point and web passwords are
 *              derived from the chip's unique ID at first boot and can be read
 *              over USB ("NET" command) - change them from the web page.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace irt {

// --- Modes ---
constexpr uint8_t  NET_MODE_OFF = 0;
constexpr uint8_t  NET_MODE_AP  = 1;        // own access point (default)
constexpr uint8_t  NET_MODE_STA = 2;        // join an existing network, fall back to AP
constexpr uint8_t  DEFAULT_NET_MODE = NET_MODE_AP;

// --- Field sizes (incl. terminating NUL) ---
constexpr size_t   NET_SSID_MAX = 33;
constexpr size_t   NET_PASS_MAX = 64;
constexpr size_t   NET_USER_MAX = 17;
constexpr size_t   NET_HOST_MAX = 25;
constexpr size_t   NET_PASS_MIN = 8;        // WPA2 minimum

// --- Default name templates (suffix = last hex digits of the unique ID) ---
constexpr char     DEFAULT_AP_SSID_PREFIX[] = "IRTouch-";
constexpr char     DEFAULT_PASS_PREFIX[]    = "irt-";
constexpr char     DEFAULT_WEB_USER[]       = "admin";
constexpr char     DEFAULT_HOSTNAME[]       = "irtouch";
constexpr uint8_t  DEFAULT_SSID_SUFFIX_HEX  = 4;
constexpr uint8_t  DEFAULT_PASS_SUFFIX_HEX  = 10;

// --- Access point ---
constexpr int      AP_CHANNEL         = 6;
constexpr int      AP_MAX_CLIENTS     = 4;

// --- Station ---
constexpr uint32_t STA_CONNECT_TIMEOUT_MS = 15000;   // then fall back to the access point

// --- HTTP server ---
constexpr uint16_t HTTP_PORT              = 80;
constexpr size_t   HTTP_REQ_MAX           = 2048;    // request line + headers + body
constexpr size_t   HTTP_TX_MAX            = 6144;    // JSON responses (state with profiles)
constexpr size_t   HTTP_HEADER_MAX        = 512;
constexpr uint32_t HTTP_READ_TIMEOUT_MS   = 2000;
constexpr uint32_t HTTP_WRITE_TIMEOUT_MS  = 5000;
constexpr size_t   HTTP_WRITE_CHUNK       = 1024;    // bytes per loop() pass
constexpr char     HTTP_REALM[]           = "IR Touch Frame";

// --- Storage ---
constexpr int      NET_SETTINGS_ADDR      = 256;     // after Settings in the EEPROM area
constexpr uint32_t NET_SETTINGS_MAGIC     = 0x4952544EUL;   // "IRTN"
constexpr uint16_t NET_SETTINGS_VERSION   = 1;

} // namespace irt
