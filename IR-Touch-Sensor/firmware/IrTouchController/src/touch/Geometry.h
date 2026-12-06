/**
 * @file        Geometry.h
 * @brief       Frame geometry derived from Settings: number of positions per
 *              axis, position coordinates in mm, beam lengths and the mapping
 *              between chain indices (emitters / receivers on the FFC chain)
 *              and frame positions.  Pure C++.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 *
 * @note        Axis X: emitters on the top edge, receivers on the bottom edge,
 *              position p at x = (p + 0.5) * pitch.  Axis Y: emitters left,
 *              receivers right, position p at y = (p + 0.5) * pitch.
 *              Frame origin = top-left corner of the active optics.
 */
#pragma once
#include <stdint.h>
#include "../config/Config.h"
#include "../core/Settings.h"

namespace irt {

struct ChainSlot {
    uint8_t  axis;
    uint16_t pos;
};

class Geometry {
public:
    /** @brief Rebuilds every table from @p s (call after settings change). */
    void build(const Settings &s);

    uint16_t positions(uint8_t axis) const { return n_[axis]; }
    float    pitch() const { return pitch_; }
    /** @brief Coordinate (mm) of position @p p along @p axis. */
    float    posMm(uint16_t p) const { return (static_cast<float>(p) + 0.5f) * pitch_; }
    /** @brief Length of the beams of @p axis (distance emitter row -> receiver row). */
    float    beamLength(uint8_t axis) const { return n_[axis ^ 1] * pitch_; }
    /** @brief Size of the frame along @p axis (mm). */
    float    extent(uint8_t axis) const { return n_[axis] * pitch_; }

    uint16_t emitterCount() const { return n_[AXIS_X] + n_[AXIS_Y]; }
    uint16_t receiverCount() const { return n_[AXIS_X] + n_[AXIS_Y]; }
    /** @brief Frame position of emitter number @p i on the chain. */
    ChainSlot emitterSlot(uint16_t i) const { return eSlot_[i]; }
    /** @brief Chain index of the receiver at (@p axis, @p pos). */
    uint16_t receiverIndex(uint8_t axis, uint16_t pos) const { return rIndex_[axis][pos]; }
    uint8_t  oblique() const { return oblique_; }

private:
    void mapSide(uint8_t axis, bool reverse, uint16_t base, bool emitter);

    uint16_t  n_[AXIS_COUNT] = {0, 0};
    float     pitch_ = DEFAULT_PITCH_MM;
    uint8_t   oblique_ = 0;
    ChainSlot eSlot_[AXIS_COUNT * MAX_POSITIONS_PER_AXIS];
    uint16_t  rIndex_[AXIS_COUNT][MAX_POSITIONS_PER_AXIS];
};

} // namespace irt
