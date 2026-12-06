/**
 * @file        Geometry.cpp
 * @brief       Builds the chain <-> position tables for the configured frame.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#include "Geometry.h"

namespace irt {

void Geometry::mapSide(uint8_t axis, bool reverse, uint16_t base, bool emitter) {
    const uint16_t n = n_[axis];
    for (uint16_t k = 0; k < n; ++k) {
        const uint16_t pos = reverse ? static_cast<uint16_t>(n - 1 - k) : k;
        if (emitter) {
            eSlot_[base + k].axis = axis;
            eSlot_[base + k].pos  = pos;
        } else {
            rIndex_[axis][pos] = static_cast<uint16_t>(base + k);
        }
    }
}

void Geometry::build(const Settings &s) {
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        n_[a] = static_cast<uint16_t>(s.boards[a]) * POSITIONS_PER_BOARD;
    }
    pitch_   = s.pitchMm;
    oblique_ = s.oblique;

    const uint8_t e0 = s.eChainFirstAxis;
    const uint8_t e1 = e0 ^ 1;
    const uint8_t r0 = s.rChainFirstAxis;
    const uint8_t r1 = r0 ^ 1;
    const uint8_t revE[AXIS_COUNT] = {static_cast<uint8_t>(s.reverseMask & REV_EX),
                                      static_cast<uint8_t>(s.reverseMask & REV_EY)};
    const uint8_t revR[AXIS_COUNT] = {static_cast<uint8_t>(s.reverseMask & REV_RX),
                                      static_cast<uint8_t>(s.reverseMask & REV_RY)};
    mapSide(e0, revE[e0] != 0, 0, true);
    mapSide(e1, revE[e1] != 0, n_[e0], true);
    mapSide(r0, revR[r0] != 0, 0, false);
    mapSide(r1, revR[r1] != 0, n_[r0], false);
}

} // namespace irt
