/**
 * @file        TouchDetector.h
 * @brief       Turns one optical frame into touch points (frame mm):
 *              per-beam attenuation against a no-touch reference, run
 *              detection with hysteresis on the straight beams of each axis,
 *              sub-pitch centroid, and X/Y pairing with oblique-beam evidence
 *              to reject "ghost" points in multi-touch.  Pure C++.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>
#include "../config/Config.h"
#include "../core/Settings.h"
#include "FrameData.h"
#include "Geometry.h"

namespace irt {

struct TouchPoint {
    float x;        // frame mm
    float y;        // frame mm
    float size;     // mm (larger of the two axes)
    float score;    // pairing evidence 0..1
};

struct AxisCandidate {
    float coord;    // mm
    float size;     // mm
    float peak;     // max attenuation in the run
};

class TouchDetector {
public:
    /** @brief Clears references and schedules an automatic calibration. */
    void reset();
    /** @brief Captures a fresh no-touch reference over the next @p frames frames. */
    void beginCalibration(uint8_t frames);
    bool calibrating() const { return calLeft_ > 0; }
    bool calibrated() const { return calibrated_; }

    /**
     * @brief   Processes one frame.
     * @return  number of touch points written to @p out (<= @p maxOut)
     */
    uint8_t process(const FrameData &f, const Geometry &g, const Settings &s,
                    TouchPoint *out, uint8_t maxOut);

    /** @brief Attenuation 0..1 of beam (axis, emitter pos, d); negative = dead beam. */
    float attenuation(uint8_t axis, uint16_t pos, int8_t d) const {
        return att_[axis][pos][d + MAX_OBLIQUE];
    }
    uint16_t reference(uint8_t axis, uint16_t pos, int8_t d) const {
        return ref_[axis][pos][d + MAX_OBLIQUE];
    }
    uint8_t candidates(uint8_t axis, const AxisCandidate **list) const {
        *list = cand_[axis];
        return nCand_[axis];
    }
    uint16_t deadBeams() const { return dead_; }

private:
    void computeAttenuation(const FrameData &f, const Geometry &g);
    uint8_t findRuns(uint8_t axis, const Geometry &g, const Settings &s);
    float obliqueEvidence(uint8_t axis, float along, float depth, float radius, const Geometry &g) const;
    float refine(uint8_t axis, float along, float depth, float window, const Geometry &g) const;
    void adaptBaseline(const FrameData &f, const Geometry &g);

    uint16_t ref_[AXIS_COUNT][MAX_POSITIONS_PER_AXIS][BEAMS_PER_EMITTER];
    float    att_[AXIS_COUNT][MAX_POSITIONS_PER_AXIS][BEAMS_PER_EMITTER];
    uint32_t calSum_[AXIS_COUNT][MAX_POSITIONS_PER_AXIS][BEAMS_PER_EMITTER];
    AxisCandidate cand_[AXIS_COUNT][MAX_CANDIDATES_PER_AXIS];
    uint8_t  nCand_[AXIS_COUNT] = {0, 0};
    uint8_t  calLeft_ = 0;
    uint8_t  calTotal_ = 0;
    bool     calibrated_ = false;
    uint16_t dead_ = 0;
};

} // namespace irt
