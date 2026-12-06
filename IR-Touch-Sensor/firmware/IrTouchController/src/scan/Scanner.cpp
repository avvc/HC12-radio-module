/**
 * @file        Scanner.cpp
 * @brief       Non-blocking scan state machine (core 1) and frame hand-off.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 *
 * @note        Timing uses micros()/millis() with unsigned (overflow-safe)
 *              differences; no delay(), no dynamic memory.
 */
#include "Scanner.h"

#include <Arduino.h>
#include <string.h>
#include "hardware/gpio.h"
#include "pico/mutex.h"

namespace irt {

namespace {
FrameData g_frames[2];          // [back_] is filled by core 1, the other one is published
auto_init_mutex(g_frameMutex);  // guards the published buffer, seq_ and pending settings
constexpr uint32_t MS_PER_SECOND = 1000UL;
constexpr uint32_t FPS_SCALE = 10UL;

inline bool elapsedUs(uint32_t since, uint32_t us) {
    return static_cast<uint32_t>(micros() - since) >= us;
}
}

void Scanner::begin() {
    drv_.begin();
    settingsDefaults(cfg_);
    geo_.build(cfg_);
    drv_.setBoards(cfg_.boards[AXIS_X] + cfg_.boards[AXIS_Y], cfg_.boards[AXIS_X] + cfg_.boards[AXIS_Y]);
    secondStartMs_ = millis();
    supplyCheckMs_ = millis();
    state_ = State::StartFrame;
}

void Scanner::requestSettings(const Settings &s) {
    mutex_enter_blocking(&g_frameMutex);
    pending_ = s;
    settingsPending_ = true;
    mutex_exit(&g_frameMutex);
}

void Scanner::requestLedTest(int32_t index) { ledTestRequest_ = index; }

void Scanner::applyPendingSettings() {
    if (!settingsPending_) {
        return;
    }
    mutex_enter_blocking(&g_frameMutex);
    cfg_ = pending_;
    settingsPending_ = false;
    mutex_exit(&g_frameMutex);
    geo_.build(cfg_);
    const uint16_t boards = cfg_.boards[AXIS_X] + cfg_.boards[AXIS_Y];
    drv_.setBoards(boards, boards);
}

bool Scanner::fetch(FrameData &out, uint32_t lastSeq) {
    bool fresh = false;
    mutex_enter_blocking(&g_frameMutex);
    const FrameData &pub = g_frames[back_ ^ 1];
    if (seq_ != lastSeq && pub.seq == seq_) {
        memcpy(&out, &pub, sizeof(FrameData));
        fresh = true;
    }
    mutex_exit(&g_frameMutex);
    return fresh;
}

/** @brief Advances beamD_ to the next valid beam of the current LED; false when done. */
bool Scanner::nextBeam() {
    const int8_t k = static_cast<int8_t>(geo_.oblique());
    const int32_t n = geo_.positions(eAxis_);
    while (++beamD_ <= k) {
        const int32_t q = static_cast<int32_t>(ePos_) + beamD_;
        if (q >= 0 && q < n) {
            return true;
        }
    }
    return false;
}

void Scanner::finishFrame() {
    FrameData &f = g_frames[back_];
    f.scanUs = static_cast<uint32_t>(micros() - frameStartUs_);
    lastScanUs_ = f.scanUs;
    mutex_enter_blocking(&g_frameMutex);
    f.seq = ++seq_;
    back_ ^= 1;
    mutex_exit(&g_frameMutex);
    ++framesInSecond_;
    const uint32_t now = millis();
    if (static_cast<uint32_t>(now - secondStartMs_) >= MS_PER_SECOND) {
        fpsX10_ = framesInSecond_ * FPS_SCALE * MS_PER_SECOND / static_cast<uint32_t>(now - secondStartMs_);
        framesInSecond_ = 0;
        secondStartMs_ = now;
    }
}

void Scanner::step() {
    FrameData &f = g_frames[back_];
    switch (state_) {
    case State::StartFrame: {
        applyPendingSettings();
        if (ledTestRequest_ >= 0) {
            ledTestActive_ = ledTestRequest_;
            drv_.emitterGoto(static_cast<uint16_t>(ledTestActive_));
            tMark_ = micros();
            state_ = State::LedTest;
            break;
        }
        if (static_cast<uint32_t>(millis() - supplyCheckMs_) >= V5_MONITOR_INTERVAL_MS) {
            supplyV_ = drv_.readSupply();
            supplyCheckMs_ = millis();
        }
        frameStartUs_ = micros();
        for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
            for (uint16_t p = 0; p < MAX_POSITIONS_PER_AXIS; ++p) {
                for (uint8_t b = 0; b < BEAMS_PER_EMITTER; ++b) {
                    f.lit[a][p][b] = BEAM_INVALID;
                }
            }
        }
        if (darkCountdown_ == 0) {
            darkAxis_ = 0;
            darkPos_ = 0;
            state_ = State::DarkSelect;
        } else {
            // keep the previous ambient levels
            memcpy(f.dark, g_frames[back_ ^ 1].dark, sizeof(f.dark));
            state_ = State::EmitterLoad;
            eStep_ = 0;
        }
        darkCountdown_ = (darkCountdown_ == 0) ? static_cast<uint8_t>(DARK_SCAN_EVERY_N_FRAMES - 1)
                                               : static_cast<uint8_t>(darkCountdown_ - 1);
        break;
    }
    case State::DarkSelect:
        drv_.selectReceiver(geo_.receiverIndex(darkAxis_, darkPos_));
        tMark_ = micros();
        state_ = State::DarkWait;
        break;
    case State::DarkWait:
        if (!elapsedUs(tMark_, cfg_.muxSettleUs)) {
            break;
        }
        f.dark[darkAxis_][darkPos_] = drv_.readAna();
        if (++darkPos_ >= geo_.positions(darkAxis_)) {
            darkPos_ = 0;
            if (++darkAxis_ >= AXIS_COUNT) {
                eStep_ = 0;
                state_ = State::EmitterLoad;
                break;
            }
        }
        state_ = State::DarkSelect;
        break;
    case State::EmitterLoad: {
        if (eStep_ >= geo_.emitterCount()) {
            state_ = State::Publish;
            break;
        }
        if (eStep_ == 0) {
            drv_.emitterFirst();
        } else {
            drv_.emitterNext();
        }
        const ChainSlot slot = geo_.emitterSlot(drv_.emitterIndexOfStep(eStep_));
        eAxis_ = slot.axis;
        ePos_  = slot.pos;
        beamD_ = static_cast<int8_t>(-static_cast<int8_t>(geo_.oblique()) - 1);
        if (!nextBeam()) {
            state_ = State::EmitterDone;
            break;
        }
        // select the first receiver before the LED turns on: both settle together
        drv_.selectReceiver(geo_.receiverIndex(eAxis_, static_cast<uint16_t>(ePos_ + beamD_)));
        drv_.ledOn();
        ledOnAt_ = micros();
        state_ = State::LedWait;
        break;
    }
    case State::LedWait:
        if (!elapsedUs(ledOnAt_, cfg_.ledSettleUs)) {
            break;
        }
        f.lit[eAxis_][ePos_][beamD_ + MAX_OBLIQUE] = drv_.readAna();
        state_ = State::BeamSelect;
        break;
    case State::BeamSelect:
        if (!nextBeam()) {
            drv_.ledOff();
            state_ = State::EmitterDone;
            break;
        }
        if (static_cast<uint32_t>(micros() - ledOnAt_) + cfg_.muxSettleUs > cfg_.ledMaxOnUs) {
            // pulse would exceed the LED limit: rest, then light again for the remaining beams
            drv_.ledOff();
            --beamD_;
            tMark_ = micros();
            state_ = State::LedCool;
            break;
        }
        drv_.selectReceiver(geo_.receiverIndex(eAxis_, static_cast<uint16_t>(ePos_ + beamD_)));
        tMark_ = micros();
        state_ = State::BeamWait;
        break;
    case State::BeamWait:
        if (!elapsedUs(tMark_, cfg_.muxSettleUs)) {
            break;
        }
        f.lit[eAxis_][ePos_][beamD_ + MAX_OBLIQUE] = drv_.readAna();
        state_ = State::BeamSelect;
        break;
    case State::LedCool:
        if (!elapsedUs(tMark_, cfg_.ledMaxOnUs)) {    // >= 50 % off time
            break;
        }
        if (!nextBeam()) {
            state_ = State::EmitterDone;
            break;
        }
        drv_.selectReceiver(geo_.receiverIndex(eAxis_, static_cast<uint16_t>(ePos_ + beamD_)));
        drv_.ledOn();
        ledOnAt_ = micros();
        state_ = State::LedWait;
        break;
    case State::EmitterDone:
        ++eStep_;
        state_ = State::EmitterLoad;
        break;
    case State::Publish:
        drv_.ledOff();
        drv_.emitterClear();
        finishFrame();
        state_ = State::StartFrame;
        break;
    case State::LedTest:
        if (ledTestRequest_ != ledTestActive_) {
            drv_.ledOff();
            drv_.emitterClear();
            ledTestActive_ = -1;
            state_ = State::StartFrame;
            break;
        }
        if (elapsedUs(tMark_, LED_TEST_HALF_PERIOD_US)) {
            tMark_ = micros();
            if (gpio_get_out_level(PIN_E_OE)) {
                drv_.ledOn();
            } else {
                drv_.ledOff();
            }
        }
        break;
    }
}

} // namespace irt
