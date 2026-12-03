/**
 * @file        Menu.cpp
 * @brief       UI state machine implementation.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "Menu.h"

#include <math.h>

#include "../core/Logger.h"
#include "../meter/CalWizard.h"
#include "../meter/MeterEngine.h"
#include "../meter/Settings.h"

namespace {

UiState ui_ = {};
unsigned long lastInputMs_ = 0;

const char* const ITEM_LABELS[(uint8_t)MenuItem::Count] = {
    "SWR alarm", "Alarm min P", "Buzzer",     "FAULT out",  "Peak hold",  "Band",      "WiFi / web", "Verbose log",
    "Cal 2m FWD", "Cal 2m REF", "Cal 70 FWD", "Cal 70 REF", "Reset cal",  "Info",      "Exit"};

void touch() { ui_.revision++; }

void goTo(Screen s) {
    ui_.screen = s;
    ui_.message[0] = '\0';
    touch();
}

float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

/** @brief Calibration power step: finer below CAL_POWER_COARSE_FROM_W. */
float calStep(float watts) { return watts < CAL_POWER_COARSE_FROM_W ? CAL_POWER_STEP_FINE_W : CAL_POWER_STEP_COARSE_W; }

void startCal(Band band, Channel channel) {
    ui_.calBand = band;
    ui_.calChannel = channel;
    ui_.calPoint = 0;
    ui_.calWatts = CAL_POWER_DEFAULT_LOW_W;
    CalWizard::clear(band, channel);
    goTo(Screen::Cal);
}

void scrollToSelection() {
    if (ui_.menuIndex < ui_.menuTop) {
        ui_.menuTop = ui_.menuIndex;
    } else if (ui_.menuIndex >= ui_.menuTop + MENU_VISIBLE_ROWS) {
        ui_.menuTop = (uint8_t)(ui_.menuIndex - MENU_VISIBLE_ROWS + 1);
    }
}

/** @brief OK on a menu row: toggles apply at once, numbers open the editor, etc. */
void activateItem() {
    SettingsData s = Settings::get();
    switch ((MenuItem)ui_.menuIndex) {
        case MenuItem::SwrAlarm:
            ui_.editValue = s.swrAlarm;
            goTo(Screen::Edit);
            return;
        case MenuItem::MinAlarmPower:
            ui_.editValue = s.minAlarmW;
            goTo(Screen::Edit);
            return;
        case MenuItem::Buzzer: s.buzzerEnabled = !s.buzzerEnabled; break;
        case MenuItem::Fault: s.faultEnabled = !s.faultEnabled; break;
        case MenuItem::PeakHold: s.peakHold = !s.peakHold; break;
        case MenuItem::BandSelect: s.bandMode = (uint8_t)((s.bandMode + 1) % BAND_MODE_COUNT); break;
        case MenuItem::Wifi: s.wifiEnabled = !s.wifiEnabled; break;
        case MenuItem::VerboseLog: s.verboseLog = !s.verboseLog; break;
        case MenuItem::Cal2mFwd: startCal(Band::Band2m, Channel::Fwd); return;
        case MenuItem::Cal2mRef: startCal(Band::Band2m, Channel::Ref); return;
        case MenuItem::Cal70Fwd: startCal(Band::Band70cm, Channel::Fwd); return;
        case MenuItem::Cal70Ref: startCal(Band::Band70cm, Channel::Ref); return;
        case MenuItem::ResetCal: goTo(Screen::Confirm); return;
        case MenuItem::Info: goTo(Screen::Info); return;
        default: goTo(Screen::Main); return;
    }
    Settings::set(s);
    touch();
}

void handleEdit(InputEvent ev) {
    const bool isSwr = (MenuItem)ui_.menuIndex == MenuItem::SwrAlarm;
    const float step = isSwr ? SWR_ALARM_STEP : ALARM_MIN_POWER_STEP_W;
    const float lo = isSwr ? SWR_ALARM_MIN : ALARM_MIN_POWER_MIN_W;
    const float hi = isSwr ? SWR_ALARM_MAX : ALARM_MIN_POWER_MAX_W;
    if (ev == InputEvent::Up || ev == InputEvent::Down) {
        ui_.editValue = clampf(ui_.editValue + (ev == InputEvent::Up ? step : -step), lo, hi);
        touch();
    } else if (ev == InputEvent::Ok) {
        SettingsData s = Settings::get();
        if (isSwr) {
            s.swrAlarm = ui_.editValue;
        } else {
            s.minAlarmW = ui_.editValue;
        }
        Settings::set(s);
        goTo(Screen::Menu);
    } else if (ev == InputEvent::OkLong) {
        goTo(Screen::Menu);
    }
}

void handleCal(InputEvent ev, const MeterSnapshot& snap) {
    if (ev == InputEvent::Up || ev == InputEvent::Down) {
        const float step = calStep(ui_.calWatts);
        ui_.calWatts = clampf(ui_.calWatts + (ev == InputEvent::Up ? step : -step), CAL_MIN_POWER_W, CAL_MAX_POWER_W);
        touch();
    } else if (ev == InputEvent::OkLong) {
        CalWizard::clear(ui_.calBand, ui_.calChannel);
        goTo(Screen::Menu);
    } else if (ev == InputEvent::Ok) {
        const float volts = ui_.calChannel == Channel::Fwd ? snap.fwdV : snap.refV;
        if (!snap.adcOk || !CalWizard::capture(ui_.calBand, ui_.calChannel, ui_.calPoint, ui_.calWatts, volts)) {
            snprintf(ui_.message, sizeof(ui_.message), "capture failed");
            touch();
            return;
        }
        if (ui_.calPoint == 0) {
            ui_.calPoint = 1;
            ui_.calWatts = CAL_POWER_DEFAULT_HIGH_W;
            ui_.message[0] = '\0';
            touch();
            return;
        }
        ui_.calOk = CalWizard::compute(ui_.calBand, ui_.calChannel, ui_.calResult, ui_.message, sizeof(ui_.message));
        ui_.screen = Screen::CalResult;
        touch();
    }
}

void handleCalResult(InputEvent ev) {
    if (ev == InputEvent::Ok && ui_.calOk) {
        ChannelCal stored;
        if (CalWizard::computeAndStore(ui_.calBand, ui_.calChannel, stored, ui_.message, sizeof(ui_.message))) {
            goTo(Screen::Menu);
        } else {
            ui_.calOk = false;
            touch();
        }
    } else if (ev == InputEvent::OkLong || (ev == InputEvent::Ok && !ui_.calOk)) {
        CalWizard::clear(ui_.calBand, ui_.calChannel);
        goTo(Screen::Menu);
    }
}

}  // namespace

void Menu::begin() {
    ui_ = {};
    ui_.screen = Screen::Main;
    ui_.calWatts = CAL_POWER_DEFAULT_LOW_W;
    lastInputMs_ = millis();
}

void Menu::handle(InputEvent ev, const MeterSnapshot& snap, unsigned long nowMs) {
    if (ev == InputEvent::None) {
        if (ui_.screen != Screen::Main && ui_.screen != Screen::Cal &&
            (unsigned long)(nowMs - lastInputMs_) >= MENU_IDLE_TIMEOUT_MS) {
            goTo(Screen::Main);
        }
        return;
    }
    lastInputMs_ = nowMs;

    switch (ui_.screen) {
        case Screen::Main:
            if (ev == InputEvent::Ok) {
                ui_.menuIndex = 0;
                ui_.menuTop = 0;
                goTo(Screen::Menu);
            } else if (ev == InputEvent::Up) {
                ui_.showDbm = !ui_.showDbm;
                touch();
            } else if (ev == InputEvent::Down) {
                MeterEngine::requestPeakReset();
            }
            break;

        case Screen::Menu: {
            const uint8_t n = itemCount();
            if (ev == InputEvent::Up) {
                ui_.menuIndex = (uint8_t)((ui_.menuIndex + n - 1) % n);
                scrollToSelection();
                touch();
            } else if (ev == InputEvent::Down) {
                ui_.menuIndex = (uint8_t)((ui_.menuIndex + 1) % n);
                scrollToSelection();
                touch();
            } else if (ev == InputEvent::Ok) {
                activateItem();
            } else if (ev == InputEvent::OkLong) {
                goTo(Screen::Main);
            }
            break;
        }

        case Screen::Edit: handleEdit(ev); break;
        case Screen::Cal: handleCal(ev, snap); break;
        case Screen::CalResult: handleCalResult(ev); break;

        case Screen::Confirm:
            if (ev == InputEvent::Ok) {
                Settings::resetCalibration();
            }
            goTo(Screen::Menu);
            break;

        case Screen::Info: goTo(Screen::Menu); break;
    }
}

const UiState& Menu::state() { return ui_; }

uint8_t Menu::itemCount() { return (uint8_t)MenuItem::Count; }

void Menu::itemLabel(uint8_t index, char* out, size_t outSize) {
    snprintf(out, outSize, "%s", index < itemCount() ? ITEM_LABELS[index] : "?");
}

void Menu::itemValue(uint8_t index, const SettingsData& s, char* out, size_t outSize) {
    const char* onOff[2] = {"OFF", "ON"};
    const char* bandModes[BAND_MODE_COUNT] = {"AUTO", "2m", "70cm"};
    switch ((MenuItem)index) {
        case MenuItem::SwrAlarm: snprintf(out, outSize, "%.1f", s.swrAlarm); break;
        case MenuItem::MinAlarmPower: snprintf(out, outSize, "%.1fW", s.minAlarmW); break;
        case MenuItem::Buzzer: snprintf(out, outSize, "%s", onOff[s.buzzerEnabled]); break;
        case MenuItem::Fault: snprintf(out, outSize, "%s", onOff[s.faultEnabled]); break;
        case MenuItem::PeakHold: snprintf(out, outSize, "%s", onOff[s.peakHold]); break;
        case MenuItem::BandSelect: snprintf(out, outSize, "%s", bandModes[s.bandMode % BAND_MODE_COUNT]); break;
        case MenuItem::Wifi: snprintf(out, outSize, "%s", onOff[s.wifiEnabled]); break;
        case MenuItem::VerboseLog: snprintf(out, outSize, "%s", onOff[s.verboseLog]); break;
        default: snprintf(out, outSize, "%s", index == (uint8_t)MenuItem::Exit ? "" : ">"); break;
    }
}
