/**
 * @file        Settings.cpp
 * @brief       Settings storage: static copy + mutex, NVS blob with magic / version / size.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "Settings.h"

#include <Preferences.h>
#include <math.h>

#include "../config/Config.h"
#include "../core/Logger.h"

namespace {

struct StoredBlob {
    uint32_t magic;
    uint16_t version;
    uint16_t size;
    SettingsData data;
};

SettingsData current_;
SemaphoreHandle_t mutex_ = nullptr;
volatile bool dirty_ = false;
unsigned long dirtySinceMs_ = 0;
Preferences prefs_;

bool lock() { return mutex_ != nullptr && xSemaphoreTake(mutex_, pdMS_TO_TICKS(SETTINGS_MUTEX_TIMEOUT_MS)) == pdTRUE; }
void unlock() { xSemaphoreGive(mutex_); }

float clampf(float v, float lo, float hi) {
    if (isnan(v)) {
        return lo;
    }
    return v < lo ? lo : (v > hi ? hi : v);
}

bool calValid(const ChannelCal& cal) {
    return !isnan(cal.slopeVPerDb) && !isnan(cal.interceptDbm) &&
           cal.slopeVPerDb >= CAL_SLOPE_MIN_V_PER_DB && cal.slopeVPerDb <= CAL_SLOPE_MAX_V_PER_DB &&
           cal.interceptDbm >= CAL_INTERCEPT_MIN_DBM && cal.interceptDbm <= CAL_INTERCEPT_MAX_DBM;
}

/** @brief Brings every field into its legal range; bad calibrations fall back to nominal. */
void sanitize(SettingsData& d) {
    d.swrAlarm = clampf(d.swrAlarm, SWR_ALARM_MIN, SWR_ALARM_MAX);
    d.minAlarmW = clampf(d.minAlarmW, ALARM_MIN_POWER_MIN_W, ALARM_MIN_POWER_MAX_W);
    if (d.bandMode >= BAND_MODE_COUNT) {
        d.bandMode = (uint8_t)BandMode::Auto;
    }
    for (uint8_t b = 0; b < BAND_COUNT; b++) {
        for (uint8_t c = 0; c < CHANNEL_COUNT; c++) {
            if (!calValid(d.cal[b].ch[c])) {
                Settings::defaultChannelCal((Band)b, d.cal[b].ch[c]);
            }
        }
    }
}

void load() {
    if (!prefs_.begin(NVS_NAMESPACE, true)) {
        Logger::log(LogLevel::Info, "settings: no NVS data yet, using defaults");
        return;
    }
    StoredBlob blob;
    const size_t len = prefs_.getBytesLength(NVS_KEY_SETTINGS);
    if (len == sizeof(blob) && prefs_.getBytes(NVS_KEY_SETTINGS, &blob, sizeof(blob)) == sizeof(blob) &&
        blob.magic == SETTINGS_MAGIC && blob.version == SETTINGS_FORMAT_VERSION &&
        blob.size == sizeof(SettingsData)) {
        sanitize(blob.data);
        current_ = blob.data;
        Logger::log(LogLevel::Info, "settings loaded from NVS");
    } else {
        Logger::log(LogLevel::Warn, "settings: NVS blob missing or old format, using defaults");
    }
    prefs_.end();
}

void save() {
    StoredBlob blob;
    blob.magic = SETTINGS_MAGIC;
    blob.version = SETTINGS_FORMAT_VERSION;
    blob.size = sizeof(SettingsData);
    if (!lock()) {
        return;   // try again on the next service() call
    }
    blob.data = current_;
    dirty_ = false;
    unlock();
    if (!prefs_.begin(NVS_NAMESPACE, false)) {
        Logger::log(LogLevel::Error, "settings: NVS open failed");
        return;
    }
    const size_t written = prefs_.putBytes(NVS_KEY_SETTINGS, &blob, sizeof(blob));
    prefs_.end();
    if (written == sizeof(blob)) {
        Logger::log(LogLevel::Info, "settings saved");
    } else {
        Logger::log(LogLevel::Error, "settings: NVS write failed");
    }
}

}  // namespace

void Settings::defaultChannelCal(Band band, ChannelCal& cal) {
    cal.slopeVPerDb = DET_SLOPE_V_PER_DB;
    cal.interceptDbm = (band == Band::Band2m) ? DEFAULT_INTERCEPT_DBM_2M : DEFAULT_INTERCEPT_DBM_70CM;
}

void Settings::defaults(SettingsData& d) {
    d.swrAlarm = SWR_ALARM_DEFAULT;
    d.minAlarmW = ALARM_MIN_POWER_DEFAULT_W;
    d.buzzerEnabled = BUZZER_DEFAULT_ENABLED;
    d.faultEnabled = FAULT_DEFAULT_ENABLED;
    d.peakHold = PEAK_HOLD_DEFAULT_ENABLED;
    d.wifiEnabled = WIFI_DEFAULT_ENABLED;
    d.verboseLog = VERBOSE_LOG_DEFAULT;
    d.bandMode = (uint8_t)BandMode::Auto;
    for (uint8_t b = 0; b < BAND_COUNT; b++) {
        for (uint8_t c = 0; c < CHANNEL_COUNT; c++) {
            defaultChannelCal((Band)b, d.cal[b].ch[c]);
        }
    }
}

void Settings::begin() {
    if (mutex_ == nullptr) {
        mutex_ = xSemaphoreCreateMutex();
    }
    defaults(current_);
    load();
    Logger::setVerbose(current_.verboseLog);
}

SettingsData Settings::get() {
    SettingsData copy;
    if (lock()) {
        copy = current_;
        unlock();
    } else {
        defaults(copy);   // never expected; keeps the caller on safe values
    }
    return copy;
}

void Settings::set(const SettingsData& data) {
    SettingsData d = data;
    sanitize(d);
    if (!lock()) {
        Logger::log(LogLevel::Error, "settings: busy, change dropped");
        return;
    }
    current_ = d;
    dirty_ = true;
    dirtySinceMs_ = millis();
    unlock();
    Logger::setVerbose(d.verboseLog);
}

void Settings::resetCalibration() {
    SettingsData d = get();
    for (uint8_t b = 0; b < BAND_COUNT; b++) {
        for (uint8_t c = 0; c < CHANNEL_COUNT; c++) {
            defaultChannelCal((Band)b, d.cal[b].ch[c]);
        }
    }
    set(d);
    Logger::log(LogLevel::Warn, "calibration reset to nominal values");
}

void Settings::service(unsigned long nowMs) {
    if (dirty_ && (unsigned long)(nowMs - dirtySinceMs_) >= SETTINGS_SAVE_DELAY_MS) {
        save();
    }
}
