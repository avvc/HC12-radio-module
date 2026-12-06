/**
 * @file        App.cpp
 * @brief       Glue between scanner, touch pipeline, USB HID, settings and the
 *              USB-CDC diagnostics protocol.
 *
 *              Protocol (one command per line, replies are one JSON line):
 *                PING | INFO | GET | SET <key> <value> | SAVE | LOAD | DEFAULTS
 *                CAL | STREAM <0..3> | LED <step|-1> | HELP
 *              Stream lines: {"t":"touch",...}, {"t":"cand",...},
 *                            {"t":"prof","ax":0,"from":0,"a":[...]},
 *                            {"t":"beam","ax":0,"p":12,"a":[...]}
 *
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 *
 * @note        No String, no delay(), static buffers only.
 */
#include "App.h"
#include "../config/Config.h"
#include "../comm/SerialLink.h"
#include "../core/Settings.h"
#include "../core/SettingsStore.h"
#include "../scan/Scanner.h"
#include "../touch/Geometry.h"
#include "../touch/TouchDetector.h"
#include "../touch/TouchTracker.h"
#include "../usb/HidTouchscreen.h"

#include <Arduino.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

namespace irt {

namespace {

constexpr uint8_t  ATT_PERCENT = 100;
constexpr uint32_t LED_FAST_MS = STATUS_LED_BLINK_MS / 4;

Scanner        g_scanner;
SettingsStore  g_store;
SerialLink     g_link;
HidTouchscreen g_hid;
Settings       g_cfg;
Geometry       g_geo;
TouchDetector  g_det;
TouchTracker   g_trk;
FrameData      g_frame;
uint32_t       g_lastSeq = 0;
uint32_t       g_lastFrameMs = 0;
uint32_t       g_lastStreamMs = 0;
uint32_t       g_ledToggleMs = 0;
bool           g_ledState = false;
uint8_t        g_stream = STREAM_OFF;
uint8_t        g_touchCount = 0;
volatile bool  g_core1Ready = false;
char           g_tx[TX_LINE_MAX];

/** @brief Appends formatted text to g_tx at @p pos; returns the new length (bounded). */
size_t append(size_t pos, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
size_t append(size_t pos, const char *fmt, ...) {
    if (pos >= sizeof(g_tx)) {
        return pos;
    }
    va_list ap;
    va_start(ap, fmt);
    const int n = vsnprintf(g_tx + pos, sizeof(g_tx) - pos, fmt, ap);
    va_end(ap);
    if (n < 0) {
        return pos;
    }
    const size_t end = pos + static_cast<size_t>(n);
    return (end >= sizeof(g_tx)) ? sizeof(g_tx) - 1 : end;
}

void reply(const char *json) { g_link.sendReply(json, strlen(json)); }

void replyOk() { reply("{\"t\":\"ok\"}"); }

void replyErr(const char *msg) {
    const size_t n = append(0, "{\"t\":\"err\",\"msg\":\"%s\"}", msg);
    g_link.sendReply(g_tx, n);
}

/** @brief Pushes the current settings to every consumer and restarts calibration if the frame changed. */
void applySettings(bool geometryChanged) {
    g_geo.build(g_cfg);
    g_scanner.requestSettings(g_cfg);
    if (geometryChanged) {
        g_det.reset();
        g_trk.reset();
    }
}

void sendInfo() {
    const size_t n = append(0,
        "{\"t\":\"info\",\"fw\":\"%s\",\"board\":\"%s\",\"emitters\":%u,\"receivers\":%u,"
        "\"fps\":%.1f,\"scanUs\":%lu,\"v5\":%.2f,\"cal\":%u,\"calibrating\":%u,\"dead\":%u,"
        "\"touches\":%u,\"usb\":%u}",
        FIRMWARE_VERSION,
#if defined(ARDUINO_RASPBERRY_PI_PICO_2W)
        "Pico 2 W",
#else
        "Pico 2",
#endif
        g_geo.emitterCount(), g_geo.receiverCount(),
        static_cast<double>(g_scanner.framesPerSecondX10()) / 10.0,
        static_cast<unsigned long>(g_scanner.lastScanUs()),
        static_cast<double>(g_scanner.supplyVolts()),
        g_det.calibrated() ? 1 : 0, g_det.calibrating() ? 1 : 0, g_det.deadBeams(),
        g_touchCount, g_hid.mounted() ? 1 : 0);
    g_link.sendReply(g_tx, n);
}

void sendHelp() {
    reply("{\"t\":\"help\",\"cmd\":[\"PING\",\"INFO\",\"GET\",\"SET <key> <value>\",\"SAVE\",\"LOAD\","
          "\"DEFAULTS\",\"CAL\",\"STREAM <0-3>\",\"LED <step|-1>\",\"HELP\"]}");
}

/** @brief Executes one protocol line. */
void handleCommand(char *line) {
    char *save = nullptr;
    const char *cmd = strtok_r(line, " ", &save);
    if (cmd == nullptr) {
        return;
    }
    if (!strcasecmp(cmd, "PING")) {
        reply("{\"t\":\"pong\"}");
    } else if (!strcasecmp(cmd, "INFO")) {
        sendInfo();
    } else if (!strcasecmp(cmd, "GET")) {
        const size_t n = settingsToJson(g_cfg, g_tx, sizeof(g_tx));
        g_link.sendReply(g_tx, n);
    } else if (!strcasecmp(cmd, "SET")) {
        const char *key = strtok_r(nullptr, " ", &save);
        const char *val = strtok_r(nullptr, " ", &save);
        if (key == nullptr || val == nullptr) {
            replyErr("usage: SET <key> <value>");
            return;
        }
        const uint8_t bx = g_cfg.boards[AXIS_X], by = g_cfg.boards[AXIS_Y];
        const float pitch = g_cfg.pitchMm;
        const uint8_t obl = g_cfg.oblique, ef = g_cfg.eChainFirstAxis, rf = g_cfg.rChainFirstAxis;
        const uint8_t rev = g_cfg.reverseMask;
        if (!settingsSet(g_cfg, key, val)) {
            replyErr("unknown key or bad value");
            return;
        }
        const bool geo = bx != g_cfg.boards[AXIS_X] || by != g_cfg.boards[AXIS_Y] || pitch != g_cfg.pitchMm ||
                         obl != g_cfg.oblique || ef != g_cfg.eChainFirstAxis || rf != g_cfg.rChainFirstAxis ||
                         rev != g_cfg.reverseMask;
        applySettings(geo);
        const size_t n = settingsToJson(g_cfg, g_tx, sizeof(g_tx));
        g_link.sendReply(g_tx, n);
    } else if (!strcasecmp(cmd, "SAVE")) {
        if (g_store.save(g_cfg)) replyOk(); else replyErr("flash write failed");
    } else if (!strcasecmp(cmd, "LOAD")) {
        g_store.load(g_cfg);
        applySettings(true);
        replyOk();
    } else if (!strcasecmp(cmd, "DEFAULTS")) {
        settingsDefaults(g_cfg);
        applySettings(true);
        replyOk();
    } else if (!strcasecmp(cmd, "CAL")) {
        g_det.beginCalibration(CAL_FRAMES);
        replyOk();
    } else if (!strcasecmp(cmd, "STREAM")) {
        const char *v = strtok_r(nullptr, " ", &save);
        const long m = (v != nullptr) ? strtol(v, nullptr, 10) : STREAM_OFF;
        g_stream = (m >= STREAM_OFF && m <= STREAM_FULL) ? static_cast<uint8_t>(m) : STREAM_OFF;
        replyOk();
    } else if (!strcasecmp(cmd, "LED")) {
        const char *v = strtok_r(nullptr, " ", &save);
        const long idx = (v != nullptr) ? strtol(v, nullptr, 10) : -1;
        if (idx >= static_cast<long>(g_geo.emitterCount())) {
            replyErr("step out of range");
            return;
        }
        g_scanner.requestLedTest(static_cast<int32_t>(idx));
        replyOk();
    } else if (!strcasecmp(cmd, "HELP")) {
        sendHelp();
    } else {
        replyErr("unknown command, try HELP");
    }
}

void streamTouches(const Contact *cs, uint8_t n) {
    size_t p = append(0, "{\"t\":\"touch\",\"seq\":%lu,\"c\":[", static_cast<unsigned long>(g_frame.seq));
    for (uint8_t i = 0; i < n; ++i) {
        p = append(p, "%s[%u,%u,%.1f,%.1f]", i ? "," : "", cs[i].id, cs[i].tip ? 1 : 0,
                   static_cast<double>(cs[i].xMm), static_cast<double>(cs[i].yMm));
    }
    p = append(p, "]}");
    g_link.sendLine(g_tx, p);
}

void streamCandidates() {
    size_t p = append(0, "{\"t\":\"cand\"");
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        const AxisCandidate *c = nullptr;
        const uint8_t n = g_det.candidates(a, &c);
        p = append(p, ",\"%c\":[", a == AXIS_X ? 'x' : 'y');
        for (uint8_t i = 0; i < n; ++i) {
            p = append(p, "%s[%.1f,%.1f,%.2f]", i ? "," : "", static_cast<double>(c[i].coord),
                       static_cast<double>(c[i].size), static_cast<double>(c[i].peak));
        }
        p = append(p, "]");
    }
    p = append(p, "}");
    g_link.sendLine(g_tx, p);
}

void streamProfiles() {
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        const uint16_t n = g_geo.positions(a);
        for (uint16_t from = 0; from < n; from = static_cast<uint16_t>(from + PROFILE_CHUNK)) {
            size_t p = append(0, "{\"t\":\"prof\",\"ax\":%u,\"from\":%u,\"a\":[", a, from);
            for (uint16_t i = from; i < n && i < from + PROFILE_CHUNK; ++i) {
                const float v = g_det.attenuation(a, i, 0);
                p = append(p, "%s%d", i == from ? "" : ",", v < 0 ? -1 : static_cast<int>(v * ATT_PERCENT));
            }
            p = append(p, "]}");
            if (!g_link.sendLine(g_tx, p)) {
                return;
            }
        }
    }
}

void streamBeams() {
    const int8_t k = static_cast<int8_t>(g_geo.oblique());
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        for (uint16_t pos = 0; pos < g_geo.positions(a); ++pos) {
            size_t p = append(0, "{\"t\":\"beam\",\"ax\":%u,\"p\":%u,\"a\":[", a, pos);
            for (int8_t d = -k; d <= k; ++d) {
                const float v = g_det.attenuation(a, pos, d);
                p = append(p, "%s%d", d == -k ? "" : ",", v < 0 ? -1 : static_cast<int>(v * ATT_PERCENT));
            }
            p = append(p, "],\"ref\":%u}", g_det.reference(a, pos, 0));
            if (!g_link.sendLine(g_tx, p)) {
                return;
            }
        }
    }
}

void updateStatusLed(uint32_t now) {
    // fast blink: calibrating / no frames, slow blink: idle, steady on: touched
    if (g_touchCount > 0) {
        if (!g_ledState) {
            g_ledState = true;
            digitalWrite(LED_BUILTIN, HIGH);
        }
        return;
    }
    const uint32_t period = (g_det.calibrated() && !g_det.calibrating()) ? STATUS_LED_BLINK_MS : LED_FAST_MS;
    if (static_cast<uint32_t>(now - g_ledToggleMs) >= period) {
        g_ledToggleMs = now;
        g_ledState = !g_ledState;
        digitalWrite(LED_BUILTIN, g_ledState ? HIGH : LOW);
    }
}

} // namespace

void appSetup() {
    pinMode(LED_BUILTIN, OUTPUT);
    g_store.begin();
    g_store.load(g_cfg);
    g_geo.build(g_cfg);
    g_det.reset();
    g_trk.reset();
    g_hid.begin();
    g_link.begin();
    g_scanner.requestSettings(g_cfg);
    rp2040.wdt_begin(WATCHDOG_TIMEOUT_MS);
    g_lastFrameMs = millis();
}

void appLoop() {
    const uint32_t now = millis();
    g_hid.poll();

    const char *line = g_link.pollLine();
    if (line != nullptr) {
        char buf[CMD_LINE_MAX];
        strncpy(buf, line, sizeof(buf) - 1);
        buf[sizeof(buf) - 1] = '\0';
        handleCommand(buf);
    }

    Contact contacts[MAX_CONTACTS];
    if (g_scanner.fetch(g_frame, g_lastSeq)) {
        g_lastSeq = g_frame.seq;
        g_lastFrameMs = now;
        TouchPoint pts[MAX_CONTACTS];
        const uint8_t n = g_det.process(g_frame, g_geo, g_cfg, pts, MAX_CONTACTS);
        const uint8_t nc = g_trk.update(pts, n, g_cfg, contacts);
        g_touchCount = 0;
        for (uint8_t i = 0; i < nc; ++i) {
            if (contacts[i].tip) ++g_touchCount;
        }
        g_hid.send(contacts, nc);
        if (g_stream != STREAM_OFF && static_cast<uint32_t>(now - g_lastStreamMs) >= STREAM_MIN_INTERVAL_MS) {
            g_lastStreamMs = now;
            streamTouches(contacts, nc);
            if (g_stream >= STREAM_PROFILE) {
                streamCandidates();
                streamProfiles();
            }
            if (g_stream >= STREAM_FULL) {
                streamBeams();
            }
        }
    } else if (static_cast<uint32_t>(now - g_lastFrameMs) >= FRAME_STALE_MS) {
        // fail-safe: no optical data -> no fingers on the screen
        const uint8_t nc = g_trk.liftAll(contacts);
        g_touchCount = 0;
        g_hid.send(contacts, nc);
    }

    updateStatusLed(now);
    // feed the watchdog only while core 1 keeps producing frames (or during boot)
    if (now < BOOT_GRACE_MS || static_cast<uint32_t>(now - g_lastFrameMs) < WATCHDOG_TIMEOUT_MS / 2) {
        rp2040.wdt_reset();
    }
}

void appSetup1() {
    g_scanner.begin();
    g_core1Ready = true;
}

void appLoop1() { g_scanner.step(); }

} // namespace irt
