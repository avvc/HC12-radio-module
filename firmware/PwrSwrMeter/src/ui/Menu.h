/**
 * @file        Menu.h
 * @brief       UI state machine (main screen, settings menu, value editor, calibration
 *              wizard, confirmations, info). Pure logic: drawing is done by Renderer.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include "../config/Config.h"
#include "../meter/MeterTypes.h"
#include "Input.h"

enum class Screen : uint8_t { Main, Menu, Edit, Cal, CalResult, Confirm, Info };

enum class MenuItem : uint8_t {
    SwrAlarm,
    MinAlarmPower,
    Buzzer,
    Fault,
    PeakHold,
    BandSelect,
    Wifi,
    VerboseLog,
    Cal2mFwd,
    Cal2mRef,
    Cal70Fwd,
    Cal70Ref,
    ResetCal,
    Info,
    Exit,
    Count
};

struct UiState {
    Screen screen;
    uint8_t menuIndex;
    uint8_t menuTop;          // first visible menu row
    float editValue;          // value being edited (Edit screen)
    Band calBand;
    Channel calChannel;
    uint8_t calPoint;         // 0 or 1
    float calWatts;           // power the user says is applied
    bool calOk;               // CalResult: computation succeeded
    ChannelCal calResult;
    bool showDbm;             // main screen: dBm instead of watts
    char message[UI_TEXT_MAX];
    uint32_t revision;        // bumps on every state change (renderer redraw trigger)
};

namespace Menu {

void begin();

/**
 * @brief   Applies one input event to the UI state.
 * @param   ev      input event (None: only the idle timeout is checked)
 * @param   snap    latest measurement (calibration captures use it)
 * @param   nowMs   current millis()
 */
void handle(InputEvent ev, const MeterSnapshot& snap, unsigned long nowMs);

const UiState& state();

uint8_t itemCount();
void itemLabel(uint8_t index, char* out, size_t outSize);
void itemValue(uint8_t index, const SettingsData& s, char* out, size_t outSize);

}  // namespace Menu
