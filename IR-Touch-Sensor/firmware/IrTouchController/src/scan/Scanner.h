/**
 * @file        Scanner.h
 * @brief       Core-1 optical scan engine.  A non-blocking state machine,
 *              stepped from loop1(), that measures the ambient level of every
 *              receiver and then walks one LED along the emitter chain,
 *              sampling the straight and oblique beams of each LED.  Finished
 *              frames are double-buffered and handed to core 0 under a mutex.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>
#include "../config/Config.h"
#include "../core/Settings.h"
#include "../hw/ChainDriver.h"
#include "../touch/FrameData.h"
#include "../touch/Geometry.h"

namespace irt {

class Scanner {
public:
    /** @brief Core 1: hardware init.  Call from setup1(). */
    void begin();
    /** @brief Core 1: advances the state machine; call continuously from loop1(). */
    void step();

    /** @brief Core 0: new settings, applied at the start of the next frame. */
    void requestSettings(const Settings &s);
    /** @brief Core 0: diagnostics - keep emitter chain index @p index lit (-1 = normal scan). */
    void requestLedTest(int32_t index);
    /**
     * @brief   Core 0: copies the newest frame if it is newer than @p lastSeq.
     * @return  true if @p out was filled
     */
    bool fetch(FrameData &out, uint32_t lastSeq);

    // Core 0 readable status
    float    supplyVolts() const { return supplyV_; }
    uint32_t framesPerSecondX10() const { return fpsX10_; }
    uint32_t lastScanUs() const { return lastScanUs_; }

private:
    enum class State : uint8_t {
        StartFrame, DarkSelect, DarkWait, EmitterLoad, LedWait, BeamSelect, BeamWait,
        LedCool, EmitterDone, Publish, LedTest
    };
    void applyPendingSettings();
    bool nextBeam();
    void finishFrame();

    ChainDriver drv_;
    Geometry    geo_;
    Settings    cfg_;
    State       state_ = State::StartFrame;

    // scan position
    uint8_t  darkAxis_ = 0;
    uint16_t darkPos_ = 0;
    uint16_t eStep_ = 0;
    uint8_t  eAxis_ = 0;
    uint16_t ePos_ = 0;
    int8_t   beamD_ = 0;
    uint32_t tMark_ = 0;
    uint32_t ledOnAt_ = 0;
    uint32_t frameStartUs_ = 0;
    uint32_t framesInSecond_ = 0;
    uint32_t secondStartMs_ = 0;
    uint8_t  darkCountdown_ = 0;
    uint32_t supplyCheckMs_ = 0;

    // cross-core
    volatile bool     settingsPending_ = false;
    volatile int32_t  ledTestRequest_ = -1;
    int32_t           ledTestActive_ = -1;
    volatile float    supplyV_ = 0.0f;
    volatile uint32_t fpsX10_ = 0;
    volatile uint32_t lastScanUs_ = 0;
    Settings          pending_;
    uint32_t          seq_ = 0;
    uint8_t           back_ = 0;
};

} // namespace irt
