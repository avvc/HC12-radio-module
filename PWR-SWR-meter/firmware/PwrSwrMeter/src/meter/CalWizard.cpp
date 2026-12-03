/**
 * @file        CalWizard.cpp
 * @brief       Two-point calibration math and point storage (critical section protected).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "CalWizard.h"

#include <math.h>

#include "../config/Config.h"
#include "../core/Logger.h"
#include "PowerCalc.h"
#include "Settings.h"

namespace {

struct CalPoint {
    float watts;
    float volts;
    bool valid;
};

CalPoint points_[BAND_COUNT][CHANNEL_COUNT][CalWizard::POINT_COUNT] = {};
portMUX_TYPE mux_ = portMUX_INITIALIZER_UNLOCKED;

const char* bandName(Band b) { return b == Band::Band2m ? "2m" : "70cm"; }
const char* channelName(Channel c) { return c == Channel::Fwd ? "FWD" : "REF"; }

}  // namespace

bool CalWizard::capture(Band band, Channel channel, uint8_t point, float watts, float volts) {
    if ((uint8_t)band >= BAND_COUNT || (uint8_t)channel >= CHANNEL_COUNT || point >= POINT_COUNT ||
        isnan(watts) || isnan(volts) || watts < CAL_MIN_POWER_W || watts > CAL_MAX_POWER_W) {
        return false;
    }
    portENTER_CRITICAL(&mux_);
    points_[(uint8_t)band][(uint8_t)channel][point] = {watts, volts, true};
    portEXIT_CRITICAL(&mux_);
    Logger::log(LogLevel::Info, "cal %s %s point %u: %.2f W -> %.4f V", bandName(band), channelName(channel),
                (unsigned)(point + 1), watts, volts);
    return true;
}

bool CalWizard::compute(Band band, Channel channel, ChannelCal& out, char* err, size_t errSize) {
    if ((uint8_t)band >= BAND_COUNT || (uint8_t)channel >= CHANNEL_COUNT) {
        snprintf(err, errSize, "bad band/channel");
        return false;
    }
    CalPoint p[POINT_COUNT];
    portENTER_CRITICAL(&mux_);
    for (uint8_t i = 0; i < POINT_COUNT; i++) {
        p[i] = points_[(uint8_t)band][(uint8_t)channel][i];
    }
    portEXIT_CRITICAL(&mux_);
    if (!p[0].valid || !p[1].valid) {
        snprintf(err, errSize, "capture both points first");
        return false;
    }
    const float d0 = PowerCalc::wattsToDbm(p[0].watts);
    const float d1 = PowerCalc::wattsToDbm(p[1].watts);
    if (fabsf(d1 - d0) < CAL_MIN_POINT_SPACING_DB) {
        snprintf(err, errSize, "powers too close (need %.0f dB)", CAL_MIN_POINT_SPACING_DB);
        return false;
    }
    if (p[0].volts < DETECTOR_FLOOR_V || p[1].volts < DETECTOR_FLOOR_V) {
        snprintf(err, errSize, "no signal at the detector");
        return false;
    }
    ChannelCal cal;
    cal.slopeVPerDb = (p[1].volts - p[0].volts) / (d1 - d0);
    if (cal.slopeVPerDb < CAL_SLOPE_MIN_V_PER_DB || cal.slopeVPerDb > CAL_SLOPE_MAX_V_PER_DB) {
        snprintf(err, errSize, "slope %.4f V/dB implausible", cal.slopeVPerDb);
        return false;
    }
    cal.interceptDbm = d0 - p[0].volts / cal.slopeVPerDb;
    if (cal.interceptDbm < CAL_INTERCEPT_MIN_DBM || cal.interceptDbm > CAL_INTERCEPT_MAX_DBM) {
        snprintf(err, errSize, "intercept %.1f dBm implausible", cal.interceptDbm);
        return false;
    }
    out = cal;
    if (errSize > 0) {
        err[0] = '\0';
    }
    return true;
}

bool CalWizard::computeAndStore(Band band, Channel channel, ChannelCal& out, char* err, size_t errSize) {
    if (!compute(band, channel, out, err, errSize)) {
        Logger::log(LogLevel::Warn, "cal %s %s failed: %s", bandName(band), channelName(channel), err);
        return false;
    }
    SettingsData s = Settings::get();
    s.cal[(uint8_t)band].ch[(uint8_t)channel] = out;
    Settings::set(s);
    clear(band, channel);
    Logger::log(LogLevel::Info, "cal %s %s stored: slope %.4f V/dB, intercept %.2f dBm", bandName(band),
                channelName(channel), out.slopeVPerDb, out.interceptDbm);
    return true;
}

void CalWizard::clear(Band band, Channel channel) {
    if ((uint8_t)band >= BAND_COUNT || (uint8_t)channel >= CHANNEL_COUNT) {
        return;
    }
    portENTER_CRITICAL(&mux_);
    for (uint8_t i = 0; i < POINT_COUNT; i++) {
        points_[(uint8_t)band][(uint8_t)channel][i].valid = false;
    }
    portEXIT_CRITICAL(&mux_);
}
