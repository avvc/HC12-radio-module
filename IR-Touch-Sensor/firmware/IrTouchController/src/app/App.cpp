/**
 * @file        App.cpp
 * @brief       Glue between scanner, touch pipeline, USB HID, settings and the
 *              diagnostics protocol.  The same command executor serves the
 *              USB-CDC link (WebSerial page) and the WiFi web portal (Pico 2 W).
 *
 *              Protocol (one command per line, replies are one JSON line):
 *                PING | INFO | GET | SET <key> <value> | SAVE | LOAD | DEFAULTS
 *                CAL | STREAM <0..3> | LED <step|-1> | HELP
 *                NET | NETSET <key> <value> | NETSAVE | NETRESET | REBOOT
 *              Stream lines: {"t":"touch",...}, {"t":"cand",...},
 *                            {"t":"prof","ax":0,"from":0,"a":[...]},
 *                            {"t":"beam","ax":0,"p":12,"a":[...]}
 *
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.2.0
 *
 * @note        No String, no delay(), static buffers only.
 */
#include "App.h"
#include "../config/Config.h"
#include "../comm/SerialLink.h"
#include "../core/Settings.h"
#include "../core/NetSettings.h"
#include "../core/SettingsStore.h"
#include "../net/WebPortal.h"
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
NetSettings    g_net;
WebPortal      g_web;
Contact        g_lastContacts[MAX_CONTACTS];
uint8_t        g_lastContactCount = 0;
bool           g_rebootPending = false;
uint32_t       g_rebootAtMs = 0;

/** Bounded output buffer used by the command executor and the stream builders. */
struct Out {
    char  *buf;
    size_t cap;
    size_t len;
};

/** @brief Appends formatted text; output is truncated (never overflows) when full. */
void put(Out &o, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
void put(Out &o, const char *fmt, ...) {
    if (o.cap == 0 || o.len + 1 >= o.cap) {
        return;
    }
    va_list ap;
    va_start(ap, fmt);
    const int n = vsnprintf(o.buf + o.len, o.cap - o.len, fmt, ap);
    va_end(ap);
    if (n < 0) {
        return;
    }
    const size_t end = o.len + static_cast<size_t>(n);
    o.len = (end >= o.cap) ? o.cap - 1 : end;
}

void replyOk(Out &o) { put(o, "{\"t\":\"ok\"}"); }

void replyErr(Out &o, const char *msg) { put(o, "{\"t\":\"err\",\"msg\":\"%s\"}", msg); }

/** @brief Copies a JSON object produced by a *ToJson() helper into @p o. */
void putRaw(Out &o, const char *text, size_t n) {
    if (o.len + n + 1 > o.cap) {
        n = (o.cap > o.len + 1) ? o.cap - o.len - 1 : 0;
    }
    memcpy(o.buf + o.len, text, n);
    o.len += n;
    o.buf[o.len] = '\0';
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

void putInfo(Out &o) {
    put(o,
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
    o.len = (o.len > 0) ? o.len - 1 : 0;           // drop the closing brace, add the network status
    char net[HTTP_HEADER_MAX / 2];
    const size_t nn = g_web.statusJson(net, sizeof(net));
    put(o, ",\"wifi\":%u,\"net\":", WebPortal::available() ? 1 : 0);
    putRaw(o, net, nn);
    put(o, "}");
}

void putHelp(Out &o) {
    put(o, "{\"t\":\"help\",\"cmd\":[\"PING\",\"INFO\",\"GET\",\"SET <key> <value>\",\"SAVE\",\"LOAD\","
           "\"DEFAULTS\",\"CAL\",\"STREAM <0-3>\",\"LED <step|-1>\",\"NET\",\"NETSET <key> <value>\","
           "\"NETSAVE\",\"NETRESET\",\"REBOOT\",\"HELP\"]}");
}

void putSettings(Out &o) {
    char tmp[TX_LINE_MAX];
    const size_t n = settingsToJson(g_cfg, tmp, sizeof(tmp));
    putRaw(o, tmp, n);
}

/** @brief WiFi settings without passwords; over USB (physical access) also the factory password. */
void putNet(Out &o, bool fromWeb) {
    char tmp[TX_LINE_MAX];
    const size_t n = netToJson(g_net, tmp, sizeof(tmp));
    putRaw(o, tmp, n);
    if (!fromWeb && o.len > 0) {
        o.len -= 1;                                   // reopen the object
        put(o, ",\"factoryPass\":\"%s\"}", g_net.factoryPass);
    }
}

/** @brief Executes one protocol line (from USB or the web) and writes the JSON reply into @p o. */
void executeCommand(char *line, Out &o, bool fromWeb) {
    char *save = nullptr;
    const char *cmd = strtok_r(line, " ", &save);
    if (cmd == nullptr) {
        replyErr(o, "empty command");
        return;
    }
    if (!strcasecmp(cmd, "PING")) {
        put(o, "{\"t\":\"pong\"}");
    } else if (!strcasecmp(cmd, "INFO")) {
        putInfo(o);
    } else if (!strcasecmp(cmd, "GET")) {
        putSettings(o);
    } else if (!strcasecmp(cmd, "SET")) {
        const char *key = strtok_r(nullptr, " ", &save);
        const char *val = strtok_r(nullptr, " ", &save);
        if (key == nullptr || val == nullptr) {
            replyErr(o, "usage: SET <key> <value>");
            return;
        }
        const uint8_t bx = g_cfg.boards[AXIS_X], by = g_cfg.boards[AXIS_Y];
        const float pitch = g_cfg.pitchMm;
        const uint8_t obl = g_cfg.oblique, ef = g_cfg.eChainFirstAxis, rf = g_cfg.rChainFirstAxis;
        const uint8_t rev = g_cfg.reverseMask;
        if (!settingsSet(g_cfg, key, val)) {
            replyErr(o, "unknown key or bad value");
            return;
        }
        const bool geo = bx != g_cfg.boards[AXIS_X] || by != g_cfg.boards[AXIS_Y] || pitch != g_cfg.pitchMm ||
                         obl != g_cfg.oblique || ef != g_cfg.eChainFirstAxis || rf != g_cfg.rChainFirstAxis ||
                         rev != g_cfg.reverseMask;
        applySettings(geo);
        putSettings(o);
    } else if (!strcasecmp(cmd, "SAVE")) {
        if (g_store.save(g_cfg)) replyOk(o); else replyErr(o, "flash write failed");
    } else if (!strcasecmp(cmd, "LOAD")) {
        g_store.load(g_cfg);
        applySettings(true);
        putSettings(o);
    } else if (!strcasecmp(cmd, "DEFAULTS")) {
        settingsDefaults(g_cfg);
        applySettings(true);
        putSettings(o);
    } else if (!strcasecmp(cmd, "CAL")) {
        g_det.beginCalibration(CAL_FRAMES);
        replyOk(o);
    } else if (!strcasecmp(cmd, "STREAM")) {
        if (fromWeb) {
            replyErr(o, "STREAM is for the USB link; the web page polls /api/state");
            return;
        }
        const char *v = strtok_r(nullptr, " ", &save);
        const long m = (v != nullptr) ? strtol(v, nullptr, 10) : STREAM_OFF;
        g_stream = (m >= STREAM_OFF && m <= STREAM_FULL) ? static_cast<uint8_t>(m) : STREAM_OFF;
        replyOk(o);
    } else if (!strcasecmp(cmd, "LED")) {
        const char *v = strtok_r(nullptr, " ", &save);
        const long idx = (v != nullptr) ? strtol(v, nullptr, 10) : -1;
        if (idx >= static_cast<long>(g_geo.emitterCount())) {
            replyErr(o, "step out of range");
            return;
        }
        g_scanner.requestLedTest(static_cast<int32_t>(idx < -1 ? -1 : idx));
        replyOk(o);
    } else if (!strcasecmp(cmd, "NET")) {
        putNet(o, fromWeb);
    } else if (!strcasecmp(cmd, "NETSET")) {
        const char *key = strtok_r(nullptr, " ", &save);
        const char *val = strtok_r(nullptr, "", &save);       // rest of the line (SSIDs may contain spaces)
        if (key == nullptr) {
            replyErr(o, "usage: NETSET <key> <value>");
            return;
        }
        const char *err = nullptr;
        if (!netSet(g_net, key, val ? val : "", &err)) {
            replyErr(o, err);
            return;
        }
        putNet(o, fromWeb);
    } else if (!strcasecmp(cmd, "NETSAVE")) {
        if (g_store.saveNet(g_net)) replyOk(o); else replyErr(o, "flash write failed");
    } else if (!strcasecmp(cmd, "NETRESET")) {
        if (fromWeb) {
            replyErr(o, "factory WiFi reset is allowed over USB only");
            return;
        }
        g_store.netFactory(g_net);
        if (g_store.saveNet(g_net)) {
            put(o, "{\"t\":\"netreset\",\"apSsid\":\"%s\",\"pass\":\"%s\",\"webUser\":\"%s\"}",
                g_net.apSsid, g_net.factoryPass, g_net.webUser);
        } else {
            replyErr(o, "flash write failed");
        }
    } else if (!strcasecmp(cmd, "REBOOT")) {
        g_rebootPending = true;                 // after the reply has been delivered
        g_rebootAtMs = millis();
        replyOk(o);
    } else if (!strcasecmp(cmd, "HELP")) {
        putHelp(o);
    } else {
        replyErr(o, "unknown command, try HELP");
    }
}

void putTouches(Out &o, const Contact *cs, uint8_t n) {
    put(o, "{\"t\":\"touch\",\"seq\":%lu,\"c\":[", static_cast<unsigned long>(g_frame.seq));
    for (uint8_t i = 0; i < n; ++i) {
        put(o, "%s[%u,%u,%.1f,%.1f]", i ? "," : "", cs[i].id, cs[i].tip ? 1 : 0,
            static_cast<double>(cs[i].xMm), static_cast<double>(cs[i].yMm));
    }
    put(o, "]}");
}

void putCandidates(Out &o) {
    put(o, "{\"t\":\"cand\"");
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        const AxisCandidate *c = nullptr;
        const uint8_t n = g_det.candidates(a, &c);
        put(o, ",\"%c\":[", a == AXIS_X ? 'x' : 'y');
        for (uint8_t i = 0; i < n; ++i) {
            put(o, "%s[%.1f,%.1f,%.2f]", i ? "," : "", static_cast<double>(c[i].coord),
                static_cast<double>(c[i].size), static_cast<double>(c[i].peak));
        }
        put(o, "]");
    }
    put(o, "}");
}

/** @brief Straight-beam attenuation (percent, -1 = dead beam) of one axis, positions [from, to). */
void putProfile(Out &o, uint8_t axis, uint16_t from, uint16_t to) {
    for (uint16_t i = from; i < to; ++i) {
        const float v = g_det.attenuation(axis, i, 0);
        put(o, "%s%d", i == from ? "" : ",", v < 0 ? -1 : static_cast<int>(v * ATT_PERCENT));
    }
}

void sendStreamLine(Out &o) { g_link.sendLine(o.buf, o.len); }

void streamTouches(const Contact *cs, uint8_t n) {
    Out o{g_tx, sizeof(g_tx), 0};
    putTouches(o, cs, n);
    sendStreamLine(o);
}

void streamCandidates() {
    Out o{g_tx, sizeof(g_tx), 0};
    putCandidates(o);
    sendStreamLine(o);
}

void streamProfiles() {
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        const uint16_t n = g_geo.positions(a);
        for (uint16_t from = 0; from < n; from = static_cast<uint16_t>(from + PROFILE_CHUNK)) {
            Out o{g_tx, sizeof(g_tx), 0};
            put(o, "{\"t\":\"prof\",\"ax\":%u,\"from\":%u,\"a\":[", a, from);
            const uint16_t to = (from + PROFILE_CHUNK < n) ? static_cast<uint16_t>(from + PROFILE_CHUNK) : n;
            putProfile(o, a, from, to);
            put(o, "]}");
            if (!g_link.sendLine(o.buf, o.len)) {
                return;
            }
        }
    }
}

void streamBeams() {
    const int8_t k = static_cast<int8_t>(g_geo.oblique());
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        for (uint16_t pos = 0; pos < g_geo.positions(a); ++pos) {
            Out o{g_tx, sizeof(g_tx), 0};
            put(o, "{\"t\":\"beam\",\"ax\":%u,\"p\":%u,\"a\":[", a, pos);
            for (int8_t d = -k; d <= k; ++d) {
                const float v = g_det.attenuation(a, pos, d);
                put(o, "%s%d", d == -k ? "" : ",", v < 0 ? -1 : static_cast<int>(v * ATT_PERCENT));
            }
            put(o, "],\"ref\":%u}", g_det.reference(a, pos, 0));
            if (!g_link.sendLine(o.buf, o.len)) {
                return;
            }
        }
    }
}

/** @brief Web portal: one command from an authenticated browser. */
size_t webCommand(char *line, char *out, size_t cap) {
    Out o{out, cap, 0};
    out[0] = '\0';
    executeCommand(line, o, true);
    return o.len;
}

/** @brief Web portal: live state = touches, candidates and both straight-beam profiles. */
size_t webState(char *out, size_t cap) {
    Out o{out, cap, 0};
    out[0] = '\0';
    put(o, "{\"t\":\"state\",\"touch\":");
    putTouches(o, g_lastContacts, g_lastContactCount);
    put(o, ",\"cand\":");
    putCandidates(o);
    put(o, ",\"prof\":[[");
    putProfile(o, AXIS_X, 0, g_geo.positions(AXIS_X));
    put(o, "],[");
    putProfile(o, AXIS_Y, 0, g_geo.positions(AXIS_Y));
    put(o, "]],\"pitch\":%.2f,\"fps\":%.1f,\"cal\":%u}", static_cast<double>(g_cfg.pitchMm),
        static_cast<double>(g_scanner.framesPerSecondX10()) / 10.0, g_det.calibrated() ? 1 : 0);
    if (o.len + 1 >= o.cap) {                         // truncated: say so instead of sending broken JSON
        o.len = 0;
        put(o, "{\"t\":\"err\",\"msg\":\"state too large\"}");
    }
    return o.len;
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
    g_store.loadNet(g_net);
    g_web.begin(g_net, webCommand, webState);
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
        Out o{g_tx, sizeof(g_tx), 0};
        g_tx[0] = '\0';
        executeCommand(buf, o, false);
        g_link.sendReply(o.buf, o.len);
    }
    g_web.poll();
    if (g_rebootPending && static_cast<uint32_t>(now - g_rebootAtMs) >= REBOOT_DELAY_MS) {
        rp2040.reboot();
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
        memcpy(g_lastContacts, contacts, sizeof(Contact) * nc);
        g_lastContactCount = nc;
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
        g_lastContactCount = 0;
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
