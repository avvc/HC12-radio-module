/**
 * @file        WebUi.cpp
 * @brief       Access point control and a minimal non-blocking HTTP/1.0 server built on
 *              WiFiServer / WiFiClient with fixed char buffers (no String, no heap use by
 *              this module). One client at a time; requests are GET only.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "WebUi.h"

#include <WiFi.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "../config/Config.h"
#include "../core/Logger.h"
#include "../meter/CalWizard.h"
#include "../meter/MeterEngine.h"
#include "../meter/Settings.h"
#include "WebPage.h"

namespace {

constexpr size_t LOG_BUFFER_SIZE = (size_t)LOG_LINE_COUNT * LOG_LINE_LEN + 1;
constexpr size_t HEADER_BUFFER_SIZE = 160;
constexpr size_t PATH_MAX_LEN = 32;
constexpr int HTTP_OK = 200;
constexpr int HTTP_NOT_FOUND = 404;
constexpr int HTTP_BAD_METHOD = 405;

WiFiServer server_(HTTP_PORT);
WiFiClient client_;
bool apActive_ = false;
bool clientActive_ = false;
unsigned long clientStartMs_ = 0;
char request_[HTTP_REQUEST_BUFFER_SIZE];
size_t requestLen_ = 0;
char ssid_[WIFI_SSID_MAX_LEN] = "";
char ip_[16] = "";
char json_[HTTP_JSON_BUFFER_SIZE];
char log_[LOG_BUFFER_SIZE];
portMUX_TYPE textMux_ = portMUX_INITIALIZER_UNLOCKED;

// ------------------------------------------------------------------ AP control
void startAp() {
    uint8_t mac[6] = {0};
    WiFi.mode(WIFI_AP);
    WiFi.softAPmacAddress(mac);
    char ssid[WIFI_SSID_MAX_LEN];
    snprintf(ssid, sizeof(ssid), "%s%02X%02X", WIFI_AP_SSID_PREFIX, mac[4], mac[5]);
    if (!WiFi.softAP(ssid, WIFI_AP_PASSWORD, WIFI_AP_CHANNEL, 0, WIFI_AP_MAX_CLIENTS)) {
        Logger::log(LogLevel::Error, "WiFi AP start failed");
        WiFi.mode(WIFI_OFF);
        return;
    }
    server_.begin();
    const IPAddress ip = WiFi.softAPIP();
    portENTER_CRITICAL(&textMux_);
    strncpy(ssid_, ssid, sizeof(ssid_) - 1);
    ssid_[sizeof(ssid_) - 1] = '\0';
    snprintf(ip_, sizeof(ip_), "%u.%u.%u.%u", ip[0], ip[1], ip[2], ip[3]);
    portEXIT_CRITICAL(&textMux_);
    apActive_ = true;
    Logger::log(LogLevel::Info, "WiFi AP '%s' up, open http://%u.%u.%u.%u/", ssid, ip[0], ip[1], ip[2], ip[3]);
}

void stopAp() {
    if (clientActive_) {
        client_.stop();
        clientActive_ = false;
    }
    server_.stop();
    WiFi.softAPdisconnect(true);
    WiFi.mode(WIFI_OFF);
    apActive_ = false;
    portENTER_CRITICAL(&textMux_);
    ssid_[0] = '\0';
    ip_[0] = '\0';
    portEXIT_CRITICAL(&textMux_);
    Logger::log(LogLevel::Info, "WiFi AP off");
}

// ------------------------------------------------------------------ HTTP helpers
void writeAll(const char* data, size_t len) {
    size_t sent = 0;
    while (sent < len && client_.connected()) {
        const size_t chunk = (len - sent) > HTTP_WRITE_CHUNK ? HTTP_WRITE_CHUNK : (len - sent);
        const size_t n = client_.write((const uint8_t*)data + sent, chunk);
        if (n == 0) {
            break;   // socket buffer full / closed: give up, the browser retries
        }
        sent += n;
    }
}

void respond(int code, const char* contentType, const char* body, size_t len) {
    char header[HEADER_BUFFER_SIZE];
    const char* reason = code == HTTP_OK ? "OK" : (code == HTTP_NOT_FOUND ? "Not Found" : "Method Not Allowed");
    const int n = snprintf(header, sizeof(header),
                           "HTTP/1.0 %d %s\r\nContent-Type: %s\r\nContent-Length: %u\r\n"
                           "Cache-Control: no-store\r\nConnection: close\r\n\r\n",
                           code, reason, contentType, (unsigned)len);
    if (n > 0) {
        writeAll(header, (size_t)n);
    }
    writeAll(body, len);
}

void respondJson(const char* body) { respond(HTTP_OK, "application/json", body, strlen(body)); }

int hexValue(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

/**
 * @brief   Finds key=value in a query string (not modified) and URL-decodes the value.
 * @return  bool    true if the key is present
 */
bool queryParam(const char* query, const char* key, char* out, size_t outSize) {
    if (query == nullptr || outSize == 0) {
        return false;
    }
    const size_t keyLen = strlen(key);
    const char* p = query;
    while (*p) {
        const char* end = strchr(p, '&');
        if (end == nullptr) {
            end = p + strlen(p);
        }
        if ((size_t)(end - p) > keyLen && strncmp(p, key, keyLen) == 0 && p[keyLen] == '=') {
            size_t o = 0;
            for (const char* v = p + keyLen + 1; v < end && o + 1 < outSize; v++) {
                if (*v == '+') {
                    out[o++] = ' ';
                } else if (*v == '%' && v + 2 < end && hexValue(v[1]) >= 0 && hexValue(v[2]) >= 0) {
                    out[o++] = (char)(hexValue(v[1]) * 16 + hexValue(v[2]));
                    v += 2;
                } else {
                    out[o++] = *v;
                }
            }
            out[o] = '\0';
            return true;
        }
        p = (*end == '&') ? end + 1 : end;
    }
    return false;
}

bool paramFloat(const char* query, const char* key, float& value) {
    char buf[HTTP_PARAM_MAX_LEN];
    if (!queryParam(query, key, buf, sizeof(buf))) {
        return false;
    }
    char* end = nullptr;
    const float v = strtof(buf, &end);
    if (end == buf || isnan(v)) {
        return false;
    }
    value = v;
    return true;
}

bool paramBool(const char* query, const char* key, bool& value) {
    float v = 0.0f;
    if (!paramFloat(query, key, v)) {
        return false;
    }
    value = v != 0.0f;
    return true;
}

// ------------------------------------------------------------------ endpoints
void sendStatus() {
    const MeterSnapshot m = MeterEngine::snapshot();
    const SettingsData s = Settings::get();
    snprintf(json_, sizeof(json_),
             "{\"fw\":\"%s\",\"target\":\"%s\",\"fwd\":%.3f,\"ref\":%.3f,\"peak\":%.3f,\"swr\":%.3f,"
             "\"swrValid\":%s,\"fwdDbm\":%.2f,\"refDbm\":%.2f,\"fwdV\":%.4f,\"refV\":%.4f,\"trimV\":%.4f,"
             "\"vin\":%.2f,\"band\":\"%s\",\"bandValid\":%s,\"hw\":%s,\"fwAlarm\":%s,\"hwAlarmSwr\":%.2f,"
             "\"adc\":%s,\"io\":%s,\"uptime\":%lu,"
             "\"set\":{\"swr\":%.1f,\"minw\":%.1f,\"buzz\":%u,\"fault\":%u,\"peak\":%u,\"wifi\":%u,"
             "\"verbose\":%u,\"band\":%u}}",
             FIRMWARE_VERSION, TARGET_NAME, m.fwdW, m.refW, m.peakW, m.swr, m.swrValid ? "true" : "false",
             m.fwdW > 0.0f ? m.fwdDbm : 0.0f, m.refW > 0.0f ? m.refDbm : 0.0f, m.fwdV, m.refV, m.trimV, m.vin,
             m.band == Band::Band2m ? "2 m" : "70 cm", m.bandValid ? "true" : "false", m.hwAlarm ? "true" : "false",
             m.fwAlarm ? "true" : "false", m.hwAlarmSwr, m.adcOk ? "true" : "false", m.ioOk ? "true" : "false",
             (unsigned long)(millis() / 1000UL), s.swrAlarm, s.minAlarmW, (unsigned)s.buzzerEnabled,
             (unsigned)s.faultEnabled, (unsigned)s.peakHold, (unsigned)s.wifiEnabled, (unsigned)s.verboseLog,
             (unsigned)s.bandMode);
    respondJson(json_);
}

void handleSet(const char* query) {
    SettingsData s = Settings::get();
    float f = 0.0f;
    bool b = false;
    if (paramFloat(query, "swr", f)) s.swrAlarm = f;
    if (paramFloat(query, "minw", f)) s.minAlarmW = f;
    if (paramFloat(query, "band", f)) s.bandMode = (uint8_t)f;
    if (paramBool(query, "buzz", b)) s.buzzerEnabled = b;
    if (paramBool(query, "fault", b)) s.faultEnabled = b;
    if (paramBool(query, "peak", b)) s.peakHold = b;
    if (paramBool(query, "verbose", b)) s.verboseLog = b;
    if (paramBool(query, "wifi", b)) s.wifiEnabled = b;
    Settings::set(s);
    Logger::log(LogLevel::Info, "web: settings changed");
    sendStatus();
}

void handleCal(const char* query) {
    float band = -1.0f;
    float point = 0.0f;
    float watts = 0.0f;
    char ch[HTTP_PARAM_MAX_LEN] = "";
    char err[UI_TEXT_MAX] = "";
    if (!paramFloat(query, "band", band) || !paramFloat(query, "pt", point) || !paramFloat(query, "w", watts) ||
        !queryParam(query, "ch", ch, sizeof(ch)) || (band != 0.0f && band != 1.0f) ||
        (point != 1.0f && point != 2.0f) || (strcmp(ch, "fwd") != 0 && strcmp(ch, "ref") != 0)) {
        respondJson("{\"ok\":false,\"err\":\"bad parameters\"}");
        return;
    }
    const Band b = band == 0.0f ? Band::Band2m : Band::Band70cm;
    const Channel c = strcmp(ch, "fwd") == 0 ? Channel::Fwd : Channel::Ref;
    const MeterSnapshot m = MeterEngine::snapshot();
    const float volts = c == Channel::Fwd ? m.fwdV : m.refV;
    if (!m.adcOk || !CalWizard::capture(b, c, (uint8_t)(point - 1.0f), watts, volts)) {
        respondJson("{\"ok\":false,\"err\":\"capture failed (ADC error or power out of range)\"}");
        return;
    }
    if (point == 1.0f) {
        respondJson("{\"ok\":true}");
        return;
    }
    ChannelCal cal;
    if (!CalWizard::computeAndStore(b, c, cal, err, sizeof(err))) {
        for (char* p = err; *p; p++) {
            if (*p == '"' || *p == '\\') *p = '\'';
        }
        snprintf(json_, sizeof(json_), "{\"ok\":false,\"err\":\"%s\"}", err);
    } else {
        snprintf(json_, sizeof(json_), "{\"ok\":true,\"slope\":%.5f,\"icpt\":%.2f}", cal.slopeVPerDb, cal.interceptDbm);
    }
    respondJson(json_);
}

/** @brief Parses "GET /path?query HTTP/1.x" in place and dispatches. */
void handleRequest() {
    if (strncmp(request_, "GET ", 4) != 0) {
        respond(HTTP_BAD_METHOD, "text/plain", "GET only", strlen("GET only"));
        return;
    }
    char* target = request_ + 4;
    char* space = strchr(target, ' ');
    if (space != nullptr) {
        *space = '\0';
    }
    char* query = strchr(target, '?');
    if (query != nullptr) {
        *query++ = '\0';
    }
    char path[PATH_MAX_LEN];
    snprintf(path, sizeof(path), "%.*s", (int)(sizeof(path) - 1), target);
    Logger::log(LogLevel::Debug, "web: GET %s", path);

    if (strcmp(path, "/") == 0) {
        respond(HTTP_OK, "text/html; charset=utf-8", WEB_PAGE_HTML, strlen_P(WEB_PAGE_HTML));
    } else if (strcmp(path, "/api/status") == 0) {
        sendStatus();
    } else if (strcmp(path, "/api/log") == 0) {
        const size_t n = Logger::copyAll(log_, sizeof(log_));
        respond(HTTP_OK, "text/plain; charset=utf-8", log_, n);
    } else if (strcmp(path, "/api/set") == 0) {
        handleSet(query);
    } else if (strcmp(path, "/api/cal") == 0) {
        handleCal(query);
    } else if (strcmp(path, "/api/calreset") == 0) {
        Settings::resetCalibration();
        respondJson("{\"ok\":true}");
    } else if (strcmp(path, "/api/peakreset") == 0) {
        MeterEngine::requestPeakReset();
        respondJson("{\"ok\":true}");
    } else {
        respond(HTTP_NOT_FOUND, "text/plain", "not found", strlen("not found"));
    }
}

WiFiClient acceptClient() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    return server_.accept();
#else
    return server_.available();
#endif
}

void serveClient(unsigned long nowMs) {
    if (!clientActive_) {
        WiFiClient c = acceptClient();
        if (!c) {
            return;
        }
        client_ = c;
        clientActive_ = true;
        clientStartMs_ = nowMs;
        requestLen_ = 0;
        request_[0] = '\0';
    }
    while (client_.available() > 0 && requestLen_ + 1 < sizeof(request_)) {
        request_[requestLen_++] = (char)client_.read();
    }
    request_[requestLen_] = '\0';
    const bool complete = strstr(request_, "\r\n\r\n") != nullptr || requestLen_ + 1 >= sizeof(request_);
    if (complete) {
        handleRequest();
    } else if (client_.connected() && (unsigned long)(nowMs - clientStartMs_) < HTTP_CLIENT_TIMEOUT_MS) {
        return;   // wait for the rest of the request on the next call
    }
    client_.stop();
    clientActive_ = false;
}

}  // namespace

void WebUi::begin() { WiFi.mode(WIFI_OFF); }

void WebUi::service(unsigned long nowMs) {
    const bool wanted = Settings::get().wifiEnabled;
    if (wanted && !apActive_) {
        startAp();
    } else if (!wanted && apActive_) {
        stopAp();
    }
    if (apActive_) {
        serveClient(nowMs);
    }
}

void WebUi::statusText(char* out, size_t outSize) {
    portENTER_CRITICAL(&textMux_);
    if (ssid_[0] != '\0') {
        snprintf(out, outSize, "%s %s", ssid_, ip_);
    } else {
        snprintf(out, outSize, "WiFi off");
    }
    portEXIT_CRITICAL(&textMux_);
}
