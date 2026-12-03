/**
 * @file        Renderer.cpp
 * @brief       Screen drawing for the main view, menu, editor, calibration and info.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "Renderer.h"

#include <math.h>

#include "../config/Config.h"
#include "Display.h"

namespace {

constexpr int16_t CHAR_W = 6;    // classic GFX font cell at text size 1
constexpr int16_t CHAR_H = 8;
constexpr uint8_t S = UI_SCALE;
constexpr uint8_t SIZE_SMALL = S;
constexpr uint8_t SIZE_BIG = 2 * S;
constexpr uint8_t SIZE_HUGE = 3 * S;

Screen lastScreen_ = Screen::Info;
uint32_t lastRevision_ = 0xFFFFFFFFUL;
bool firstFrame_ = true;

Adafruit_GFX& g() { return Display::gfx(); }
int16_t cols(uint8_t size) { return (int16_t)(g().width() / (CHAR_W * size)); }

/** @brief Draws text with a solid background (overwrites the previous value, no flicker). */
void text(int16_t x, int16_t y, uint8_t size, uint16_t fg, const char* s) {
    g().setTextSize(size);
    g().setTextColor(fg, COLOR_BG);
    g().setCursor(x, y);
    g().print(s);
}

/** @brief Same as text() but padded with spaces to a fixed number of characters. */
void field(int16_t x, int16_t y, uint8_t size, uint16_t fg, int width, const char* s) {
    char buf[UI_TEXT_MAX];
    snprintf(buf, sizeof(buf), "%-*.*s", width, width, s);
    text(x, y, size, fg, buf);
}

void formatPower(char* out, size_t n, float watts, float dbm, bool showDbm) {
    if (showDbm) {
        if (watts <= 0.0f) {
            snprintf(out, n, "  ---dBm");
        } else {
            snprintf(out, n, "%5.1fdBm", dbm);
        }
    } else if (watts < 10.0f) {
        snprintf(out, n, "%5.2f W", watts);
    } else {
        snprintf(out, n, "%5.1f W", watts);
    }
}

uint16_t swrColor(float swr, float alarm) {
    if (swr < SWR_GOOD_LIMIT) {
        return COLOR_GOOD;
    }
    return swr < alarm ? COLOR_WARN : COLOR_BAD;
}

/** @brief Horizontal bar 0..1 with an optional marker (fraction < 0: none). */
void bar(int16_t y, float frac, uint16_t color, float marker, uint16_t markerColor) {
    const int16_t w = g().width();
    frac = frac < 0.0f ? 0.0f : (frac > 1.0f ? 1.0f : frac);
    const int16_t filled = (int16_t)(frac * w);
    g().fillRect(0, y, filled, BAR_HEIGHT, color);
    g().fillRect(filled, y, w - filled, BAR_HEIGHT, COLOR_BAR_BG);
    if (marker >= 0.0f && marker <= 1.0f) {
        const int16_t mx = (int16_t)(marker * (w - 1));
        g().drawFastVLine(mx, y, BAR_HEIGHT, markerColor);
        if (mx + 1 < w) {
            g().drawFastVLine(mx + 1, y, BAR_HEIGHT, markerColor);
        }
    }
}

/** @brief Static parts of the bottom area: hint line (buttons) or the touch bar (CYD). */
void drawControls(const char* up, const char* down, const char* ok) {
    if (UI_HAS_TOUCH_BAR) {
        const int16_t w = g().width() / 3;
        const char* labels[3] = {up, down, ok};
        for (int16_t i = 0; i < 3; i++) {
            g().fillRoundRect(i * w + 2, TOUCH_BAR_Y + 2, w - 4, TOUCH_BAR_HEIGHT - 4, 6, COLOR_BUTTON);
            g().setTextSize(SIZE_SMALL);
            g().setTextColor(COLOR_TEXT);
            const int16_t tw = (int16_t)strlen(labels[i]) * CHAR_W * SIZE_SMALL;
            g().setCursor(i * w + (w - tw) / 2, TOUCH_BAR_Y + (TOUCH_BAR_HEIGHT - CHAR_H * SIZE_SMALL) / 2);
            g().print(labels[i]);
        }
    } else {
        char buf[UI_TEXT_MAX];
        snprintf(buf, sizeof(buf), "^%s v%s OK:%s", up, down, ok);
        field(0, Y_HINT, SIZE_SMALL, COLOR_DIM, cols(SIZE_SMALL), buf);
    }
}

// ------------------------------------------------------------------ main screen
void drawMainStatic() {
    const int16_t labelDy = (CHAR_H * SIZE_BIG - CHAR_H * SIZE_SMALL) / 2;
    text(0, Y_FWD + labelDy, SIZE_SMALL, COLOR_LABEL, "FWD");
    text(0, Y_REF + labelDy, SIZE_SMALL, COLOR_LABEL, "REF");
    text(0, Y_SWR + labelDy, SIZE_SMALL, COLOR_LABEL, "SWR");
    drawControls("W/dBm", "PK rst", "menu");
}

void drawMain(const UiState& ui, const MeterSnapshot& m, const SettingsData& s, unsigned long nowMs) {
    char buf[UI_TEXT_MAX];
    const int16_t cw = CHAR_W * SIZE_SMALL;

    // top bar: band, supply, alarms
    if (m.bandValid || s.bandMode != (uint8_t)BandMode::Auto) {
        field(0, Y_TOPBAR, SIZE_SMALL, COLOR_WARN, 5, m.band == Band::Band2m ? "2m" : "70cm");
    } else {
        field(0, Y_TOPBAR, SIZE_SMALL, COLOR_DIM, 5, m.band == Band::Band2m ? "2m?" : "70cm?");
    }
    snprintf(buf, sizeof(buf), "%4.1fV", m.vin);
    field(6 * cw, Y_TOPBAR, SIZE_SMALL, COLOR_TEXT, 6, buf);
    field(12 * cw, Y_TOPBAR, SIZE_SMALL, COLOR_LABEL, 5, s.wifiEnabled ? "WiFi" : "");
    const bool blink = ((nowMs / ALARM_BLINK_MS) % 2) == 0;
    if (!m.adcOk || !m.ioOk) {
        field(17 * cw, Y_TOPBAR, SIZE_SMALL, COLOR_BAD, 9, !m.adcOk ? "ADC ERR" : "IO ERR");
    } else if (m.hwAlarm || m.fwAlarm) {
        field(17 * cw, Y_TOPBAR, SIZE_SMALL, blink ? COLOR_BAD : COLOR_BG, 9, m.hwAlarm ? "HW ALARM" : "ALARM");
    } else {
        field(17 * cw, Y_TOPBAR, SIZE_SMALL, COLOR_GOOD, 9, "OK");
    }

    // values
    formatPower(buf, sizeof(buf), m.fwdW, m.fwdDbm, ui.showDbm);
    field(X_VALUE, Y_FWD, SIZE_BIG, COLOR_TEXT, 8, buf);
    formatPower(buf, sizeof(buf), m.refW, m.refDbm, ui.showDbm);
    field(X_VALUE, Y_REF, SIZE_BIG, COLOR_TEXT, 8, buf);
    uint16_t sc = COLOR_DIM;
    if (m.swrValid) {
        if (m.swr >= SWR_MAX_VALUE) {
            snprintf(buf, sizeof(buf), " >%.0f", SWR_MAX_VALUE);
        } else {
            snprintf(buf, sizeof(buf), "%5.2f", m.swr);
        }
        sc = swrColor(m.swr, s.swrAlarm);
    } else {
        snprintf(buf, sizeof(buf), " --.--");
    }
    field(X_VALUE, Y_SWR, SIZE_BIG, sc, 8, buf);

    // bars: SWR 1..SWR_BAR_MAX with the alarm level, power 0..full scale with the peak
    const float swrFrac = m.swrValid ? (m.swr - 1.0f) / (SWR_BAR_MAX - 1.0f) : 0.0f;
    const float alarmFrac = (s.swrAlarm - 1.0f) / (SWR_BAR_MAX - 1.0f);
    bar(Y_SWR_BAR, swrFrac, sc, alarmFrac, COLOR_TEXT);
    const float peakFrac = s.peakHold ? m.peakW / POWER_FULL_SCALE_W : -1.0f;
    bar(Y_PWR_BAR, m.fwdW / POWER_FULL_SCALE_W, COLOR_GOOD, peakFrac, COLOR_PEAK);

    // info line: peak and hardware alarm level (RV301)
    if (s.peakHold) {
        snprintf(buf, sizeof(buf), "PK %5.1fW  HW %.1f FW %.1f", m.peakW, m.hwAlarmSwr, s.swrAlarm);
    } else {
        snprintf(buf, sizeof(buf), "HW alarm %.1f  FW %.1f", m.hwAlarmSwr, s.swrAlarm);
    }
    field(0, Y_INFO, SIZE_SMALL, COLOR_DIM, cols(SIZE_SMALL), buf);
}

// ------------------------------------------------------------------ menu
void drawMenu(const UiState& ui, const SettingsData& s) {
    char label[UI_TEXT_MAX];
    char value[UI_TEXT_MAX];
    char row[UI_TEXT_MAX];
    const int16_t width = cols(SIZE_SMALL);
    text(0, 0, SIZE_SMALL, COLOR_LABEL, "MENU   ^v move  OK select");
    for (uint8_t r = 0; r < MENU_VISIBLE_ROWS; r++) {
        const uint8_t idx = (uint8_t)(ui.menuTop + r);
        const int16_t y = (int16_t)((r + 1) * MENU_ROW_HEIGHT);
        if (idx >= Menu::itemCount()) {
            g().fillRect(0, y, g().width(), MENU_ROW_HEIGHT, COLOR_BG);
            continue;
        }
        Menu::itemLabel(idx, label, sizeof(label));
        Menu::itemValue(idx, s, value, sizeof(value));
        const int valueWidth = (int)strlen(value);
        const int labelWidth = width - valueWidth - 2;   // row = space + label + value, fits the line
        snprintf(row, sizeof(row), " %-*.*s%.*s", labelWidth, labelWidth, label, (int)(sizeof(row) - 2 - labelWidth),
                 value);
        const bool sel = idx == ui.menuIndex;
        g().fillRect(0, y, g().width(), MENU_ROW_HEIGHT, sel ? COLOR_SELECT_BG : COLOR_BG);
        g().setTextSize(SIZE_SMALL);
        g().setTextColor(COLOR_TEXT, sel ? COLOR_SELECT_BG : COLOR_BG);
        g().setCursor(0, y + (MENU_ROW_HEIGHT - CHAR_H * SIZE_SMALL) / 2);
        g().print(row);
    }
}

// ------------------------------------------------------------------ editor / wizard / info
void drawEdit(const UiState& ui) {
    char buf[UI_TEXT_MAX];
    Menu::itemLabel(ui.menuIndex, buf, sizeof(buf));
    text(0, 0, SIZE_BIG, COLOR_LABEL, buf);
    if ((MenuItem)ui.menuIndex == MenuItem::SwrAlarm) {
        snprintf(buf, sizeof(buf), "%.1f", ui.editValue);
    } else {
        snprintf(buf, sizeof(buf), "%.1f W", ui.editValue);
    }
    field(0, 3 * CHAR_H * SIZE_SMALL, SIZE_HUGE, COLOR_TEXT, 7, buf);
    text(0, 8 * CHAR_H * SIZE_SMALL, SIZE_SMALL, COLOR_DIM, "OK save, hold OK cancel");
}

void drawCal(const UiState& ui, const MeterSnapshot& m) {
    char buf[UI_TEXT_MAX];
    const int16_t lh = CHAR_H * SIZE_SMALL + 2;
    snprintf(buf, sizeof(buf), "CAL %s %s  point %u/2", ui.calBand == Band::Band2m ? "2m" : "70cm",
             ui.calChannel == Channel::Fwd ? "FWD" : "REF", (unsigned)(ui.calPoint + 1));
    field(0, 0, SIZE_SMALL, COLOR_LABEL, cols(SIZE_SMALL), buf);
    field(0, lh, SIZE_SMALL, COLOR_WARN, cols(SIZE_SMALL),
          ui.calChannel == Channel::Ref ? "Radio->ANT, 50 ohm->TX" : "Radio->TX, 50 ohm->ANT");
    field(0, 2 * lh, SIZE_SMALL, COLOR_TEXT, cols(SIZE_SMALL), "TX now, set real power:");
    snprintf(buf, sizeof(buf), "%.1f W", ui.calWatts);
    field(0, 3 * lh + 2, SIZE_BIG, COLOR_TEXT, 8, buf);
    const float v = ui.calChannel == Channel::Fwd ? m.fwdV : m.refV;
    snprintf(buf, sizeof(buf), "detector %.3f V", v);
    field(0, 3 * lh + 4 + CHAR_H * SIZE_BIG, SIZE_SMALL, v < DETECTOR_FLOOR_V ? COLOR_BAD : COLOR_GOOD,
          cols(SIZE_SMALL), buf);
    const bool mismatch = m.bandValid && m.band != ui.calBand;
    field(0, 5 * lh + CHAR_H * SIZE_BIG, SIZE_SMALL, COLOR_BAD, cols(SIZE_SMALL),
          ui.message[0] ? ui.message : (mismatch ? "wrong band on the air!" : ""));
    drawControls("+P", "-P", "capture");
}

void drawCalResult(const UiState& ui) {
    char buf[UI_TEXT_MAX];
    const int16_t lh = CHAR_H * SIZE_SMALL + 4;
    text(0, 0, SIZE_SMALL, COLOR_LABEL, "CALIBRATION RESULT");
    if (ui.calOk) {
        snprintf(buf, sizeof(buf), "slope %.4f V/dB", ui.calResult.slopeVPerDb);
        text(0, 2 * lh, SIZE_SMALL, COLOR_TEXT, buf);
        snprintf(buf, sizeof(buf), "intercept %.1f dBm", ui.calResult.interceptDbm);
        text(0, 3 * lh, SIZE_SMALL, COLOR_TEXT, buf);
        text(0, 5 * lh, SIZE_SMALL, COLOR_GOOD, "OK save, hold OK discard");
    } else {
        text(0, 2 * lh, SIZE_SMALL, COLOR_BAD, "FAILED:");
        text(0, 3 * lh, SIZE_SMALL, COLOR_BAD, ui.message);
        text(0, 5 * lh, SIZE_SMALL, COLOR_DIM, "OK back");
    }
}

void drawConfirm() {
    const int16_t lh = CHAR_H * SIZE_SMALL + 4;
    text(0, 0, SIZE_SMALL, COLOR_LABEL, "RESET CALIBRATION?");
    text(0, 2 * lh, SIZE_SMALL, COLOR_TEXT, "Both bands back to the");
    text(0, 3 * lh, SIZE_SMALL, COLOR_TEXT, "nominal (designed) values.");
    text(0, 5 * lh, SIZE_SMALL, COLOR_WARN, "OK = reset, other = keep");
}

void drawInfo(const MeterSnapshot& m, const char* netInfo, unsigned long nowMs) {
    char buf[UI_TEXT_MAX];
    const int16_t lh = CHAR_H * SIZE_SMALL + 3;
    text(0, 0, SIZE_SMALL, COLOR_LABEL, FIRMWARE_NAME);
    snprintf(buf, sizeof(buf), "fw %s", FIRMWARE_VERSION);
    text(0, lh, SIZE_SMALL, COLOR_TEXT, buf);
    text(0, 2 * lh, SIZE_SMALL, COLOR_TEXT, TARGET_NAME);
    field(0, 3 * lh, SIZE_SMALL, COLOR_TEXT, cols(SIZE_SMALL), netInfo);
    snprintf(buf, sizeof(buf), "ADC %s  IO %s", m.adcOk ? "ok" : "ERR", m.ioOk ? "ok" : "ERR");
    field(0, 4 * lh, SIZE_SMALL, m.adcOk && m.ioOk ? COLOR_GOOD : COLOR_BAD, cols(SIZE_SMALL), buf);
    snprintf(buf, sizeof(buf), "up %lu s", (unsigned long)(nowMs / 1000UL));
    field(0, 5 * lh, SIZE_SMALL, COLOR_TEXT, cols(SIZE_SMALL), buf);
    text(0, 7 * lh, SIZE_SMALL, COLOR_DIM, "any key: back");
}

}  // namespace

void Renderer::begin() {
    firstFrame_ = true;
    g().setTextWrap(false);
}

void Renderer::draw(const UiState& ui, const MeterSnapshot& snap, const SettingsData& settings, const char* netInfo,
                    unsigned long nowMs) {
    const bool screenChanged = firstFrame_ || ui.screen != lastScreen_;
    const bool stateChanged = screenChanged || ui.revision != lastRevision_;
    if (screenChanged) {
        g().fillScreen(COLOR_BG);
        if (ui.screen == Screen::Main) {
            drawMainStatic();
        }
    }
    switch (ui.screen) {
        case Screen::Main: drawMain(ui, snap, settings, nowMs); break;   // live values every frame
        case Screen::Menu:
            if (stateChanged) {
                drawMenu(ui, settings);
            }
            break;
        case Screen::Edit:
            if (stateChanged) {
                drawEdit(ui);
            }
            break;
        case Screen::Cal: drawCal(ui, snap); break;                       // live detector voltage
        case Screen::CalResult:
            if (stateChanged) {
                drawCalResult(ui);
            }
            break;
        case Screen::Confirm:
            if (stateChanged) {
                drawConfirm();
            }
            break;
        case Screen::Info: drawInfo(snap, netInfo, nowMs); break;
    }
    firstFrame_ = false;
    lastScreen_ = ui.screen;
    lastRevision_ = ui.revision;
}
