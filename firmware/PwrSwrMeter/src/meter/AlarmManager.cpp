/**
 * @file        AlarmManager.cpp
 * @brief       Alarm state machine (millis() debounce / hold / beep timing).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "AlarmManager.h"

#include "../config/Config.h"
#include "../core/Logger.h"

namespace {
bool active_ = false;
bool conditionPrev_ = false;
unsigned long conditionSinceMs_ = 0;
unsigned long conditionLastMs_ = 0;
bool beepOn_ = false;
unsigned long beepPhaseMs_ = 0;
}  // namespace

AlarmManager::Outputs AlarmManager::update(const Inputs& in, const SettingsData& s, unsigned long nowMs) {
    const bool highSwr = in.swrValid && in.fwdW >= s.minAlarmW && in.swr >= s.swrAlarm;
    const bool overPower = in.fwdW >= OVERPOWER_ALARM_W;
    const bool condition = highSwr || overPower;

    if (condition) {
        if (!conditionPrev_) {
            conditionSinceMs_ = nowMs;
        }
        conditionLastMs_ = nowMs;
    }
    conditionPrev_ = condition;

    if (!active_ && condition && (unsigned long)(nowMs - conditionSinceMs_) >= ALARM_DEBOUNCE_MS) {
        active_ = true;
        beepOn_ = true;
        beepPhaseMs_ = nowMs;
        Logger::log(LogLevel::Warn, "ALARM on: %s (SWR %.2f, FWD %.1f W)", overPower ? "over-power" : "high SWR",
                    in.swrValid ? in.swr : 0.0f, in.fwdW);
    } else if (active_ && !condition && (unsigned long)(nowMs - conditionLastMs_) >= ALARM_HOLD_MS) {
        active_ = false;
        Logger::log(LogLevel::Info, "ALARM off");
    }

    if (active_) {
        const unsigned long phaseLen = beepOn_ ? BUZZER_BEEP_ON_MS : BUZZER_BEEP_OFF_MS;
        if ((unsigned long)(nowMs - beepPhaseMs_) >= phaseLen) {
            beepOn_ = !beepOn_;
            beepPhaseMs_ = nowMs;
        }
    } else {
        beepOn_ = false;
    }

    Outputs out;
    out.active = active_;
    out.buzzer = active_ && s.buzzerEnabled && beepOn_;
    out.fault = active_ && s.faultEnabled;
    return out;
}

void AlarmManager::reset() {
    active_ = false;
    conditionPrev_ = false;
    beepOn_ = false;
}
