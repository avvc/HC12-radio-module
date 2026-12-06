/**
 * @file        HidTouchscreen.cpp
 * @brief       HID report descriptor, report packing and USB plumbing
 *              (Adafruit TinyUSB stack of the arduino-pico core).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#include "HidTouchscreen.h"
#include "../config/Config.h"

#include <Adafruit_TinyUSB.h>
#include <Arduino.h>
#include <string.h>

namespace irt {

namespace {

constexpr uint8_t lo8(uint16_t v) { return static_cast<uint8_t>(v & 0xFF); }
constexpr uint8_t hi8(uint16_t v) { return static_cast<uint8_t>(v >> 8); }

// One finger: tip switch, padding, contact id, X, Y (physical units 0.1 mm)
#define IRT_FINGER                                                                   \
    0x05, 0x0D, 0x09, 0x22, 0xA1, 0x02,                                              \
    0x55, 0x00, 0x65, 0x00, 0x35, 0x00, 0x45, 0x00,                                  \
    0x09, 0x42, 0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x01, 0x81, 0x02,          \
    0x75, 0x07, 0x95, 0x01, 0x81, 0x03,                                              \
    0x09, 0x51, 0x25, 0x7F, 0x75, 0x08, 0x95, 0x01, 0x81, 0x02,                      \
    0x05, 0x01, 0x26, lo8(HID_LOGICAL_MAX), hi8(HID_LOGICAL_MAX), 0x75, 0x10,        \
    0x55, 0x0E, 0x65, 0x11,                                                          \
    0x46, lo8(HID_PHYSICAL_W_TENTH_MM), hi8(HID_PHYSICAL_W_TENTH_MM), 0x09, 0x30, 0x81, 0x02, \
    0x46, lo8(HID_PHYSICAL_H_TENTH_MM), hi8(HID_PHYSICAL_H_TENTH_MM), 0x09, 0x31, 0x81, 0x02, \
    0xC0

static_assert(MAX_CONTACTS == 5, "HID descriptor lists 5 finger collections - update IRT_FINGER count");

const uint8_t REPORT_DESCRIPTOR[] = {
    0x05, 0x0D,                    // Usage Page (Digitizers)
    0x09, 0x04,                    // Usage (Touch Screen)
    0xA1, 0x01,                    // Collection (Application)
    0x85, HID_REPORT_ID_TOUCH,
    IRT_FINGER, IRT_FINGER, IRT_FINGER, IRT_FINGER, IRT_FINGER,
    0x05, 0x0D,
    0x55, 0x00, 0x65, 0x00, 0x35, 0x00, 0x45, 0x00,
    0x09, 0x54,                    // Contact Count
    0x15, 0x00, 0x25, MAX_CONTACTS, 0x75, 0x08, 0x95, 0x01, 0x81, 0x02,
    0x85, HID_REPORT_ID_MAX_COUNT,
    0x09, 0x55,                    // Contact Count Maximum (feature)
    0x25, MAX_CONTACTS, 0xB1, 0x02,
    0xC0
};

struct __attribute__((packed)) FingerReport {
    uint8_t  tip;
    uint8_t  id;
    uint16_t x;
    uint16_t y;
};
struct __attribute__((packed)) TouchReport {
    FingerReport finger[MAX_CONTACTS];
    uint8_t      count;
};

Adafruit_USBD_HID g_hid;

/** @brief Feature report: maximum number of simultaneous contacts. */
uint16_t onGetReport(uint8_t reportId, hid_report_type_t type, uint8_t *buffer, uint16_t reqlen) {
    if (reportId == HID_REPORT_ID_MAX_COUNT && type == HID_REPORT_TYPE_FEATURE && reqlen >= 1) {
        buffer[0] = MAX_CONTACTS;
        return 1;
    }
    return 0;
}

void onSetReport(uint8_t, hid_report_type_t, uint8_t const *, uint16_t) {}

} // namespace

void HidTouchscreen::begin() {
    TinyUSBDevice.setManufacturerDescriptor(USB_MANUFACTURER_STR);
    TinyUSBDevice.setProductDescriptor(USB_PRODUCT_STR);
    g_hid.setReportDescriptor(REPORT_DESCRIPTOR, sizeof(REPORT_DESCRIPTOR));
    g_hid.setPollInterval(HID_POLL_INTERVAL_MS);
    g_hid.setReportCallback(onGetReport, onSetReport);
    g_hid.begin();
    if (TinyUSBDevice.mounted()) {
        TinyUSBDevice.detach();
        detachedAtMs_ = millis();
        reattachPending_ = true;
    }
}

void HidTouchscreen::poll() {
    if (reattachPending_ && static_cast<uint32_t>(millis() - detachedAtMs_) >= USB_REATTACH_MS) {
        TinyUSBDevice.attach();
        reattachPending_ = false;
    }
}

bool HidTouchscreen::mounted() const { return TinyUSBDevice.mounted(); }

bool HidTouchscreen::send(const Contact *contacts, uint8_t n) {
    if (n == 0 && lastWasEmpty_) {
        return true;                       // nothing new to tell the host
    }
    if (!TinyUSBDevice.mounted() || !g_hid.ready()) {
        return false;
    }
    TouchReport rep;
    memset(&rep, 0, sizeof(rep));
    if (n > MAX_CONTACTS) {
        n = MAX_CONTACTS;
    }
    for (uint8_t i = 0; i < n; ++i) {
        rep.finger[i].tip = contacts[i].tip ? 1 : 0;
        rep.finger[i].id  = contacts[i].id;
        rep.finger[i].x   = contacts[i].x;
        rep.finger[i].y   = contacts[i].y;
    }
    rep.count = n;
    const bool ok = g_hid.sendReport(HID_REPORT_ID_TOUCH, &rep, sizeof(rep));
    if (ok) {
        lastWasEmpty_ = (n == 0);
    }
    return ok;
}

} // namespace irt
