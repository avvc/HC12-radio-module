/**
 * @file        ProtocolConfig.h
 * @brief       USB-CDC diagnostics protocol limits and settings storage layout.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace irt {

// --- Serial (USB CDC) protocol ---
constexpr unsigned long CDC_BAUD       = 115200UL; // ignored by USB CDC, required by the API
constexpr size_t   CMD_LINE_MAX        = 160;    // one command line (NETSET carries a password)
constexpr size_t   TX_LINE_MAX         = 2048;   // one JSON line (profiles are chunked)
constexpr uint16_t PROFILE_CHUNK       = 128;    // positions per "prof" line
constexpr uint8_t  STREAM_OFF          = 0;
constexpr uint8_t  STREAM_TOUCH        = 1;      // touches only
constexpr uint8_t  STREAM_PROFILE      = 2;      // + straight-beam attenuation per axis
constexpr uint8_t  STREAM_FULL         = 3;      // + oblique beams (heavy)

// --- Settings storage (EEPROM emulation in flash) ---
constexpr size_t   EEPROM_SIZE_BYTES   = 1024;   // Settings @0, NetSettings @256
constexpr int      SETTINGS_ADDR       = 0;
constexpr uint32_t SETTINGS_MAGIC      = 0x49525446UL;   // "IRTF"
constexpr uint16_t SETTINGS_VERSION    = 1;

} // namespace irt
