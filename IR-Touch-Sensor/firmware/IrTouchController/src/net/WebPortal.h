/**
 * @file        WebPortal.h
 * @brief       WiFi web interface for the Pico 2 W: access point or station
 *              (with fallback to the access point), mDNS name, and a small
 *              non-blocking HTTP/1.1 server protected by HTTP Digest
 *              authentication (the password never crosses the network).
 *              Routes:  GET /            -> the web tool (gzip)
 *                       GET /api/state   -> live data (touches, candidates, profiles)
 *                       POST /api/cmd    -> one protocol command, JSON reply
 *              On boards without WiFi every call is a no-op.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.2.0
 */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "../core/NetSettings.h"

namespace irt {

/** Executes a command line (untrusted source) and writes the JSON reply; returns its length. */
typedef size_t (*WebCommandFn)(char *line, char *out, size_t cap);
/** Writes the live-state JSON; returns its length. */
typedef size_t (*WebStateFn)(char *out, size_t cap);

class WebPortal {
public:
    void begin(const NetSettings &n, WebCommandFn cmd, WebStateFn state);
    /** @brief Non-blocking service routine; call every loop(). */
    void poll();
    /** @brief Short status for INFO: {"mode":"ap","ip":"192.168.42.1","host":"irtouch"} */
    size_t statusJson(char *out, size_t cap) const;
    static bool available();
};

} // namespace irt
