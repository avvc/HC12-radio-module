/**
 * @file        WebPortal.cpp
 * @brief       WiFi bring-up, mDNS and a String-free, non-blocking HTTP server
 *              with Digest (MD5, qop=auth) authentication.  One client at a
 *              time; reading and writing advance a little on every poll() so
 *              the touch pipeline on the same core is never stalled.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.2.0
 */
#include "WebPortal.h"
#include "../config/Config.h"

#include <Arduino.h>
#include <stdio.h>
#include <string.h>

#if defined(ARDUINO_RASPBERRY_PI_PICO_2W) || defined(ARDUINO_RASPBERRY_PI_PICO_W)
#define IRT_HAS_WIFI 1
#include <LEAmDNS.h>
#include <MD5Builder.h>
#include <WiFi.h>
#include "WebPage.h"
#else
#define IRT_HAS_WIFI 0
#endif

namespace irt {

#if IRT_HAS_WIFI

namespace {

enum class NetState : uint8_t { Off, Connecting, Station, AccessPoint };
enum class HttpState : uint8_t { Idle, Reading, Writing };

constexpr size_t MD5_HEX_LEN = 32;
constexpr size_t NONCE_WORDS = 4;
constexpr size_t AUTH_FIELD_MAX = 96;

NetSettings  g_net;
WebCommandFn g_cmd = nullptr;
WebStateFn   g_state = nullptr;
NetState     g_netState = NetState::Off;
uint32_t     g_staStartMs = 0;
bool         g_servicesUp = false;

WiFiServer   g_server(HTTP_PORT);
WiFiClient   g_client;
HttpState    g_http = HttpState::Idle;
uint32_t     g_httpStartMs = 0;
char         g_req[HTTP_REQ_MAX];
size_t       g_reqLen = 0;
char         g_hdr[HTTP_HEADER_MAX];
size_t       g_hdrLen = 0;
size_t       g_hdrSent = 0;
char         g_tx[HTTP_TX_MAX];
const uint8_t *g_body = nullptr;
size_t       g_bodyLen = 0;
size_t       g_bodySent = 0;
char         g_nonce[NONCE_WORDS * 8 + 1];
char         g_ha1[MD5_HEX_LEN + 1];

/** @brief MD5 of a NUL-terminated string as 32 lowercase hex chars. */
void md5Hex(const char *text, char *out) {
    MD5Builder md5;
    md5.begin();
    md5.add(reinterpret_cast<const uint8_t *>(text), static_cast<uint16_t>(strlen(text)));
    md5.calculate();
    md5.getChars(out);
    out[MD5_HEX_LEN] = '\0';
}

/** @brief Extracts key="value" or key=value from a Digest header into @p out. */
bool authField(const char *hdr, const char *key, char *out, size_t cap) {
    const size_t klen = strlen(key);
    for (const char *p = hdr; (p = strstr(p, key)) != nullptr; p += klen) {
        const bool startOk = (p == hdr) || p[-1] == ' ' || p[-1] == ',';
        if (!startOk || p[klen] != '=') {
            continue;
        }
        const char *v = p + klen + 1;
        const bool quoted = (*v == '"');
        if (quoted) {
            ++v;
        }
        size_t n = 0;
        while (v[n] && n + 1 < cap && (quoted ? v[n] != '"' : (v[n] != ',' && v[n] != ' ' && v[n] != '\r'))) {
            out[n] = v[n];
            ++n;
        }
        out[n] = '\0';
        return true;
    }
    return false;
}

/** @brief Constant-time comparison of two 32-char hex digests. */
bool sameDigest(const char *a, const char *b) {
    uint8_t diff = 0;
    for (size_t i = 0; i < MD5_HEX_LEN; ++i) {
        diff |= static_cast<uint8_t>(a[i] ^ b[i]);
    }
    return diff == 0 && strlen(a) == MD5_HEX_LEN && strlen(b) == MD5_HEX_LEN;
}

/** @brief Verifies the Authorization header of the current request. */
bool authorised(const char *method, const char *auth) {
    if (auth == nullptr || strncmp(auth, "Digest ", 7) != 0) {
        return false;
    }
    char user[AUTH_FIELD_MAX], nonce[AUTH_FIELD_MAX], uri[AUTH_FIELD_MAX], resp[AUTH_FIELD_MAX];
    char qop[AUTH_FIELD_MAX], nc[AUTH_FIELD_MAX], cnonce[AUTH_FIELD_MAX];
    if (!authField(auth, "username", user, sizeof(user)) || !authField(auth, "nonce", nonce, sizeof(nonce)) ||
        !authField(auth, "uri", uri, sizeof(uri)) || !authField(auth, "response", resp, sizeof(resp)) ||
        !authField(auth, "qop", qop, sizeof(qop)) || !authField(auth, "nc", nc, sizeof(nc)) ||
        !authField(auth, "cnonce", cnonce, sizeof(cnonce))) {
        return false;
    }
    if (strcmp(user, g_net.webUser) != 0 || strcmp(nonce, g_nonce) != 0 || strcmp(qop, "auth") != 0) {
        return false;
    }
    char buf[6 * AUTH_FIELD_MAX];                // fits every field below at its maximum length
    char ha2[MD5_HEX_LEN + 1];
    char expect[MD5_HEX_LEN + 1];
    snprintf(buf, sizeof(buf), "%.7s:%s", method, uri);
    md5Hex(buf, ha2);
    snprintf(buf, sizeof(buf), "%s:%s:%s:%s:%s:%s", g_ha1, nonce, nc, cnonce, qop, ha2);
    md5Hex(buf, expect);
    return sameDigest(expect, resp);
}

void startServices() {
    g_server.begin();
    MDNS.begin(g_net.host);
    MDNS.addService("http", "tcp", HTTP_PORT);
    g_servicesUp = true;
}

void startAccessPoint() {
    WiFi.disconnect();
    WiFi.mode(WIFI_AP);
    WiFi.softAP(g_net.apSsid, g_net.apPass, AP_CHANNEL, 0, AP_MAX_CLIENTS);
    g_netState = NetState::AccessPoint;
    if (!g_servicesUp) {
        startServices();
    }
}

/** @brief Prepares a response; @p body may point to g_tx or to the flash page. */
void respond(int code, const char *status, const char *type, const uint8_t *body, size_t len,
             const char *extraHeaders) {
    const int n = snprintf(g_hdr, sizeof(g_hdr),
                           "HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %u\r\n"
                           "Connection: close\r\nCache-Control: no-store\r\n%s\r\n",
                           code, status, type, static_cast<unsigned>(len), extraHeaders);
    g_hdrLen = (n < 0) ? 0 : ((size_t)n >= sizeof(g_hdr) ? sizeof(g_hdr) - 1 : (size_t)n);
    g_hdrSent = 0;
    g_body = body;
    g_bodyLen = len;
    g_bodySent = 0;
    g_http = HttpState::Writing;
    g_httpStartMs = millis();
}

void respondText(int code, const char *status, const char *text) {
    const size_t n = strlen(text) < sizeof(g_tx) ? strlen(text) : sizeof(g_tx) - 1;
    memcpy(g_tx, text, n);
    respond(code, status, "application/json", reinterpret_cast<const uint8_t *>(g_tx), n, "");
}

void respondUnauthorised() {
    char extra[HTTP_HEADER_MAX / 2];
    snprintf(extra, sizeof(extra),
             "WWW-Authenticate: Digest realm=\"%s\", qop=\"auth\", algorithm=MD5, nonce=\"%s\"\r\n",
             HTTP_REALM, g_nonce);
    const char *msg = "{\"t\":\"err\",\"msg\":\"login required\"}";
    memcpy(g_tx, msg, strlen(msg));
    respond(401, "Unauthorized", "application/json", reinterpret_cast<const uint8_t *>(g_tx), strlen(msg), extra);
}

/** @brief Returns a pointer to the value of header @p name (case-insensitive) or nullptr. */
char *findHeader(char *headers, const char *name) {
    const size_t nl = strlen(name);
    for (char *line = headers; line && *line; ) {
        char *eol = strstr(line, "\r\n");
        if (eol == nullptr) {
            break;
        }
        *eol = '\0';
        if (strncasecmp(line, name, nl) == 0 && line[nl] == ':') {
            char *v = line + nl + 1;
            while (*v == ' ') ++v;
            return v;
        }
        *eol = '\r';
        line = eol + 2;
    }
    return nullptr;
}

/** @brief Parses the complete request in g_req and prepares the response. */
void handleRequest(size_t headerEnd, size_t contentLen) {
    g_req[headerEnd] = '\0';                  // headers end here ("\r\n\r\n" at headerEnd)
    char *body = g_req + headerEnd + 4;
    body[contentLen] = '\0';

    char *sp1 = strchr(g_req, ' ');
    char *sp2 = sp1 ? strchr(sp1 + 1, ' ') : nullptr;
    char *eol = strstr(g_req, "\r\n");
    if (!sp1 || !sp2 || !eol) {
        respondText(400, "Bad Request", "{\"t\":\"err\",\"msg\":\"bad request\"}");
        return;
    }
    *sp1 = '\0';
    *sp2 = '\0';
    const char *method = g_req;
    char *path = sp1 + 1;
    char *headers = eol + 2;
    char *query = strchr(path, '?');

    static char hdrCopy[HTTP_REQ_MAX];
    strncpy(hdrCopy, headers, sizeof(hdrCopy) - 1);
    hdrCopy[sizeof(hdrCopy) - 1] = '\0';
    const char *auth = findHeader(hdrCopy, "Authorization");

    if (!authorised(method, auth)) {
        respondUnauthorised();
        return;
    }
    if (query) {
        *query = '\0';
    }
    if (!strcmp(method, "GET") && (!strcmp(path, "/") || !strcmp(path, "/index.html"))) {
        respond(200, "OK", "text/html; charset=utf-8", WEB_PAGE_GZ, sizeof(WEB_PAGE_GZ),
                "Content-Encoding: gzip\r\n");
    } else if (!strcmp(method, "GET") && !strcmp(path, "/api/state")) {
        const size_t n = g_state ? g_state(g_tx, sizeof(g_tx)) : 0;
        respond(200, "OK", "application/json", reinterpret_cast<const uint8_t *>(g_tx), n, "");
    } else if (!strcmp(method, "POST") && !strcmp(path, "/api/cmd")) {
        char line[CMD_LINE_MAX];
        size_t n = contentLen < sizeof(line) - 1 ? contentLen : sizeof(line) - 1;
        memcpy(line, body, n);
        line[n] = '\0';
        char *nl = strpbrk(line, "\r\n");
        if (nl) *nl = '\0';
        n = g_cmd ? g_cmd(line, g_tx, sizeof(g_tx)) : 0;
        respond(200, "OK", "application/json", reinterpret_cast<const uint8_t *>(g_tx), n, "");
    } else {
        respondText(404, "Not Found", "{\"t\":\"err\",\"msg\":\"not found\"}");
    }
}

void closeClient() {
    g_client.stop();
    g_http = HttpState::Idle;
}

void pollHttp() {
    switch (g_http) {
    case HttpState::Idle:
        g_client = g_server.accept();
        if (g_client) {
            g_client.setNoDelay(true);
            g_reqLen = 0;
            g_httpStartMs = millis();
            g_http = HttpState::Reading;
        }
        break;
    case HttpState::Reading: {
        while (g_client.available() > 0 && g_reqLen + 1 < sizeof(g_req)) {
            g_req[g_reqLen++] = static_cast<char>(g_client.read());
        }
        g_req[g_reqLen] = '\0';
        char *end = strstr(g_req, "\r\n\r\n");
        if (end != nullptr) {
            const size_t headerEnd = static_cast<size_t>(end - g_req);
            size_t contentLen = 0;
            static char tmp[HTTP_REQ_MAX];
            memcpy(tmp, g_req, headerEnd + 2);
            tmp[headerEnd + 2] = '\0';
            const char *cl = findHeader(strstr(tmp, "\r\n") ? strstr(tmp, "\r\n") + 2 : tmp, "Content-Length");
            if (cl) {
                contentLen = static_cast<size_t>(strtoul(cl, nullptr, 10));
            }
            if (headerEnd + 4 + contentLen + 1 > sizeof(g_req)) {
                respondText(413, "Payload Too Large", "{\"t\":\"err\",\"msg\":\"too large\"}");
                break;
            }
            if (g_reqLen >= headerEnd + 4 + contentLen) {
                handleRequest(headerEnd, contentLen);
                break;
            }
        } else if (g_reqLen + 1 >= sizeof(g_req)) {
            respondText(431, "Request Header Fields Too Large", "{\"t\":\"err\",\"msg\":\"headers too large\"}");
            break;
        }
        if (!g_client.connected() || static_cast<uint32_t>(millis() - g_httpStartMs) >= HTTP_READ_TIMEOUT_MS) {
            closeClient();
        }
        break;
    }
    case HttpState::Writing: {
        if (!g_client.connected() || static_cast<uint32_t>(millis() - g_httpStartMs) >= HTTP_WRITE_TIMEOUT_MS) {
            closeClient();
            break;
        }
        int room = g_client.availableForWrite();
        if (room <= 0) {
            break;
        }
        size_t budget = static_cast<size_t>(room) < HTTP_WRITE_CHUNK ? static_cast<size_t>(room) : HTTP_WRITE_CHUNK;
        if (g_hdrSent < g_hdrLen) {
            const size_t n = (g_hdrLen - g_hdrSent) < budget ? (g_hdrLen - g_hdrSent) : budget;
            g_hdrSent += g_client.write(reinterpret_cast<const uint8_t *>(g_hdr) + g_hdrSent, n);
            budget -= n;
        }
        if (g_hdrSent >= g_hdrLen && budget > 0 && g_bodySent < g_bodyLen) {
            const size_t n = (g_bodyLen - g_bodySent) < budget ? (g_bodyLen - g_bodySent) : budget;
            g_bodySent += g_client.write(g_body + g_bodySent, n);
        }
        if (g_hdrSent >= g_hdrLen && g_bodySent >= g_bodyLen) {
            g_client.flush();
            closeClient();
        }
        break;
    }
    }
}

} // namespace

bool WebPortal::available() { return true; }

void WebPortal::begin(const NetSettings &n, WebCommandFn cmd, WebStateFn state) {
    g_net = n;
    g_cmd = cmd;
    g_state = state;
    for (size_t i = 0; i < NONCE_WORDS; ++i) {
        snprintf(g_nonce + i * 8, 9, "%08lx", static_cast<unsigned long>(rp2040.hwrand32()));
    }
    char buf[NET_USER_MAX + sizeof(HTTP_REALM) + NET_PASS_MAX + 4];
    snprintf(buf, sizeof(buf), "%s:%s:%s", g_net.webUser, HTTP_REALM, g_net.webPass);
    md5Hex(buf, g_ha1);
    memset(buf, 0, sizeof(buf));

    WiFi.setHostname(g_net.host);
    if (g_net.mode == NET_MODE_STA && g_net.staSsid[0] != '\0') {
        WiFi.mode(WIFI_STA);
        WiFi.beginNoBlock(g_net.staSsid, g_net.staPass[0] ? g_net.staPass : nullptr);
        g_staStartMs = millis();
        g_netState = NetState::Connecting;
    } else if (g_net.mode != NET_MODE_OFF) {
        startAccessPoint();
    }
}

void WebPortal::poll() {
    switch (g_netState) {
    case NetState::Off:
        return;
    case NetState::Connecting:
        if (WiFi.status() == WL_CONNECTED) {
            g_netState = NetState::Station;
            startServices();
        } else if (static_cast<uint32_t>(millis() - g_staStartMs) >= STA_CONNECT_TIMEOUT_MS) {
            startAccessPoint();           // fallback so the device stays reachable
        }
        return;
    case NetState::Station:
    case NetState::AccessPoint:
        MDNS.update();
        pollHttp();
        return;
    }
}

size_t WebPortal::statusJson(char *out, size_t cap) const {
    const char *mode = "off";
    IPAddress ip(0, 0, 0, 0);
    switch (g_netState) {
    case NetState::Connecting:  mode = "connecting"; break;
    case NetState::Station:     mode = "sta"; ip = WiFi.localIP(); break;
    case NetState::AccessPoint: mode = "ap"; ip = WiFi.softAPIP(); break;
    default: break;
    }
    const int n = snprintf(out, cap, "{\"mode\":\"%s\",\"ip\":\"%u.%u.%u.%u\",\"host\":\"%s.local\",\"ssid\":\"%s\"}",
                           mode, ip[0], ip[1], ip[2], ip[3], g_net.host,
                           g_netState == NetState::AccessPoint ? g_net.apSsid : g_net.staSsid);
    return (n < 0) ? 0 : ((size_t)n >= cap ? cap - 1 : (size_t)n);
}

#else  // ---------------------------------------------------- boards without WiFi

bool WebPortal::available() { return false; }
void WebPortal::begin(const NetSettings &, WebCommandFn, WebStateFn) {}
void WebPortal::poll() {}
size_t WebPortal::statusJson(char *out, size_t cap) const {
    const int n = snprintf(out, cap, "{\"mode\":\"none\"}");
    return (n < 0) ? 0 : (size_t)n;
}

#endif

} // namespace irt
