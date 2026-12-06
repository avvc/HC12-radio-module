/**
 * @file        FrameData.h
 * @brief       One complete optical scan: ambient ("dark") level of every
 *              receiver and the lit level of every beam (emitter p ->
 *              receiver p + d, d = -MAX_OBLIQUE .. +MAX_OBLIQUE).
 *              Receivers are common-emitter: more light = LOWER ADC value,
 *              so the beam signal is dark - lit.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>
#include "../config/Config.h"

namespace irt {

constexpr uint16_t BEAM_INVALID = 0xFFFF;   // beam not measured (outside the frame)

struct FrameData {
    uint32_t seq;
    uint32_t scanUs;                                                  // duration of the scan
    uint16_t dark[AXIS_COUNT][MAX_POSITIONS_PER_AXIS];                // receiver, LEDs off
    uint16_t lit[AXIS_COUNT][MAX_POSITIONS_PER_AXIS][BEAMS_PER_EMITTER]; // [emitter pos][d + MAX_OBLIQUE]
};

/** @brief Beam signal (counts of light) or 0 if the beam is invalid / dark. */
inline uint16_t beamSignal(const FrameData &f, uint8_t axis, uint16_t ePos, int8_t d, uint16_t rPos) {
    const uint16_t lit = f.lit[axis][ePos][d + MAX_OBLIQUE];
    if (lit == BEAM_INVALID) {
        return 0;
    }
    const uint16_t dk = f.dark[axis][rPos];
    return (dk > lit) ? static_cast<uint16_t>(dk - lit) : 0;
}

} // namespace irt
