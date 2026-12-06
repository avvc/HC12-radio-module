/**
 * @file        UsbConfig.h
 * @brief       USB identity and HID multi-touch digitizer parameters.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>

namespace irt {

constexpr char     USB_MANUFACTURER_STR[]        = "avvc";
constexpr char     USB_PRODUCT_STR[]             = "IR Touch Frame";
constexpr uint8_t  HID_REPORT_ID_TOUCH       = 1;
constexpr uint8_t  HID_REPORT_ID_MAX_COUNT   = 2;
constexpr uint16_t HID_LOGICAL_MAX           = 32767;
constexpr uint8_t  HID_POLL_INTERVAL_MS      = 5;

// Physical size written into the HID descriptor (0.1 mm units).  Windows uses it
// only for scaling hints; the real mapping comes from the screen-area settings.
constexpr uint16_t HID_PHYSICAL_W_TENTH_MM   = 3370;   // 17" 5:4 = 337 x 270 mm
constexpr uint16_t HID_PHYSICAL_H_TENTH_MM   = 2700;

// Default screen area inside the frame (frame coordinates, mm)
constexpr float    DEFAULT_SCREEN_X_MM       = 0.0f;
constexpr float    DEFAULT_SCREEN_Y_MM       = 0.0f;
constexpr float    DEFAULT_SCREEN_W_MM       = 337.0f;
constexpr float    DEFAULT_SCREEN_H_MM       = 270.0f;

} // namespace irt
