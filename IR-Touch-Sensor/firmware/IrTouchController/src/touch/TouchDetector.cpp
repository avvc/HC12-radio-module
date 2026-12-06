/**
 * @file        TouchDetector.cpp
 * @brief       Attenuation, run detection, centroid and ghost-free pairing.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 *
 * @note        Static buffers only; ~100 kB of RAM for the 48-board limit.
 */
#include "TouchDetector.h"

#include <math.h>
#include <string.h>

namespace irt {

void TouchDetector::reset() {
    memset(ref_, 0, sizeof(ref_));
    memset(att_, 0, sizeof(att_));
    calibrated_ = false;
    beginCalibration(CAL_FRAMES);
}

void TouchDetector::beginCalibration(uint8_t frames) {
    memset(calSum_, 0, sizeof(calSum_));
    calLeft_  = frames;
    calTotal_ = frames;
}

void TouchDetector::computeAttenuation(const FrameData &f, const Geometry &g) {
    dead_ = 0;
    const int8_t k = static_cast<int8_t>(g.oblique());
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        const int32_t n = g.positions(a);
        for (int32_t p = 0; p < n; ++p) {
            for (int8_t d = -MAX_OBLIQUE; d <= MAX_OBLIQUE; ++d) {
                float &out = att_[a][p][d + MAX_OBLIQUE];
                const int32_t q = p + d;
                if (d < -k || d > k || q < 0 || q >= n) {
                    out = -1.0f;
                    continue;
                }
                const uint16_t ref = ref_[a][p][d + MAX_OBLIQUE];
                if (ref < MIN_REFERENCE_SIGNAL) {
                    out = -1.0f;
                    if (d == 0) {
                        ++dead_;
                    }
                    continue;
                }
                const float sig = beamSignal(f, a, static_cast<uint16_t>(p), d, static_cast<uint16_t>(q));
                float v = 1.0f - sig / static_cast<float>(ref);
                if (v < ATTENUATION_MIN) v = ATTENUATION_MIN;
                if (v > ATTENUATION_MAX) v = ATTENUATION_MAX;
                out = v;
            }
        }
    }
}

uint8_t TouchDetector::findRuns(uint8_t axis, const Geometry &g, const Settings &s) {
    const uint16_t n = g.positions(axis);
    uint8_t count = 0;
    uint16_t p = 0;
    while (p < n && count < MAX_CANDIDATES_PER_AXIS) {
        const float a = att_[axis][p][MAX_OBLIQUE];
        if (a < s.touchOn) {
            ++p;
            continue;
        }
        // grow the run backwards/forwards while above the release threshold
        uint16_t lo = p;
        while (lo > 0 && att_[axis][lo - 1][MAX_OBLIQUE] >= s.touchOff) {
            --lo;
        }
        uint16_t hi = p;
        while (hi + 1 < n && att_[axis][hi + 1][MAX_OBLIQUE] >= s.touchOff) {
            ++hi;
        }
        float wsum = 0.0f;
        float psum = 0.0f;
        float peak = 0.0f;
        // include one neighbour on each side: its partial shadow refines the centroid
        const uint16_t from = (lo > 0) ? static_cast<uint16_t>(lo - 1) : lo;
        const uint16_t to   = (hi + 1 < n) ? static_cast<uint16_t>(hi + 1) : hi;
        for (uint16_t i = from; i <= to; ++i) {
            const float w = att_[axis][i][MAX_OBLIQUE];
            if (w <= 0.0f) {
                continue;
            }
            wsum += w;
            psum += w * static_cast<float>(i);
            if (w > peak) {
                peak = w;
            }
        }
        if (wsum > 0.0f) {
            AxisCandidate &c = cand_[axis][count++];
            c.coord = g.posMm(0) + (psum / wsum) * g.pitch();
            c.size  = static_cast<float>(hi - lo + 1) * g.pitch();
            c.peak  = peak;
        }
        p = static_cast<uint16_t>(hi + 1);
    }
    return count;
}

float TouchDetector::obliqueEvidence(uint8_t axis, float along, float depth, float radius,
                                     const Geometry &g) const {
    const int8_t k = static_cast<int8_t>(g.oblique());
    if (k == 0) {
        return -1.0f;
    }
    const float len = g.beamLength(axis);
    if (len <= 0.0f) {
        return -1.0f;
    }
    const float frac = depth / len;
    const int32_t n = g.positions(axis);
    const int32_t centre = static_cast<int32_t>(along / g.pitch());
    const int32_t span = k + static_cast<int32_t>(radius / g.pitch()) + 2;
    float sum = 0.0f;
    float wsum = 0.0f;
    for (int32_t p = centre - span; p <= centre + span; ++p) {
        if (p < 0 || p >= n) {
            continue;
        }
        for (int8_t d = -k; d <= k; ++d) {
            if (d == 0) {
                continue;
            }
            const float a = att_[axis][p][d + MAX_OBLIQUE];
            if (a < 0.0f) {
                continue;
            }
            const float e = g.posMm(static_cast<uint16_t>(p));
            const float r = e + static_cast<float>(d) * g.pitch();
            const float atDepth = e + (r - e) * frac;
            const float dist = fabsf(atDepth - along);
            if (dist > radius) {
                continue;
            }
            const float w = 1.0f - dist / radius;    // beams through the centre count most
            sum += w * a;
            wsum += w;
        }
    }
    return (wsum > 0.0f) ? (sum / wsum) : -1.0f;
}

/**
 * @brief   Sub-pitch refinement: every beam (straight and oblique) crosses the
 *          touch depth at its own coordinate, so together they sample the axis
 *          much finer than the LED pitch.  Attenuation-weighted mean of those
 *          crossing coordinates inside +-window.
 */
float TouchDetector::refine(uint8_t axis, float along, float depth, float window, const Geometry &g) const {
    const float len = g.beamLength(axis);
    const float frac = (len > 0.0f) ? depth / len : 0.0f;
    const int8_t k = static_cast<int8_t>(g.oblique());
    const int32_t n = g.positions(axis);
    const int32_t centre = static_cast<int32_t>(along / g.pitch());
    const int32_t span = k + static_cast<int32_t>(window / g.pitch()) + 2;
    float sum = 0.0f;
    float wsum = 0.0f;
    for (int32_t p = centre - span; p <= centre + span; ++p) {
        if (p < 0 || p >= n) {
            continue;
        }
        for (int8_t d = -k; d <= k; ++d) {
            const float a = att_[axis][p][d + MAX_OBLIQUE];
            if (a <= 0.0f) {
                continue;
            }
            const float e = g.posMm(static_cast<uint16_t>(p));
            const float at = e + static_cast<float>(d) * g.pitch() * frac;
            if (fabsf(at - along) > window) {
                continue;
            }
            sum += a * at;
            wsum += a;
        }
    }
    return (wsum > 0.0f) ? (sum / wsum) : along;
}

void TouchDetector::adaptBaseline(const FrameData &f, const Geometry &g) {
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        const int32_t n = g.positions(a);
        for (int32_t p = 0; p < n; ++p) {
            for (int8_t d = -MAX_OBLIQUE; d <= MAX_OBLIQUE; ++d) {
                const float at = att_[a][p][d + MAX_OBLIQUE];
                if (at < 0.0f || at > BASELINE_ADAPT_MAX_ATT) {
                    continue;
                }
                uint16_t &ref = ref_[a][p][d + MAX_OBLIQUE];
                const int32_t sig = beamSignal(f, a, static_cast<uint16_t>(p), d, static_cast<uint16_t>(p + d));
                const int32_t delta = (sig - static_cast<int32_t>(ref)) / (1 << BASELINE_ADAPT_SHIFT);
                ref = static_cast<uint16_t>(static_cast<int32_t>(ref) + delta);
            }
        }
    }
}

uint8_t TouchDetector::process(const FrameData &f, const Geometry &g, const Settings &s,
                               TouchPoint *out, uint8_t maxOut) {
    nCand_[AXIS_X] = 0;
    nCand_[AXIS_Y] = 0;

    // --- calibration: average the beam signals of the next frames ---
    if (calLeft_ > 0) {
        for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
            const int32_t n = g.positions(a);
            for (int32_t p = 0; p < n; ++p) {
                for (int8_t d = -MAX_OBLIQUE; d <= MAX_OBLIQUE; ++d) {
                    const int32_t q = p + d;
                    if (q < 0 || q >= n) {
                        continue;
                    }
                    calSum_[a][p][d + MAX_OBLIQUE] +=
                        beamSignal(f, a, static_cast<uint16_t>(p), d, static_cast<uint16_t>(q));
                }
            }
        }
        if (--calLeft_ == 0) {
            for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
                for (uint16_t p = 0; p < MAX_POSITIONS_PER_AXIS; ++p) {
                    for (uint8_t b = 0; b < BEAMS_PER_EMITTER; ++b) {
                        ref_[a][p][b] = static_cast<uint16_t>(calSum_[a][p][b] / calTotal_);
                    }
                }
            }
            calibrated_ = true;
        }
        return 0;
    }
    if (!calibrated_) {
        return 0;
    }

    computeAttenuation(f, g);
    nCand_[AXIS_X] = findRuns(AXIS_X, g, s);
    nCand_[AXIS_Y] = findRuns(AXIS_Y, g, s);
    if (nCand_[AXIS_X] == 0 || nCand_[AXIS_Y] == 0) {
        adaptBaseline(f, g);
        return 0;
    }

    // --- pair X and Y candidates; oblique beams decide which pairs are real ---
    struct Pair { uint8_t i; uint8_t j; float score; };
    Pair pairs[MAX_CANDIDATES_PER_AXIS * MAX_CANDIDATES_PER_AXIS];
    uint8_t np = 0;
    for (uint8_t i = 0; i < nCand_[AXIS_X]; ++i) {
        for (uint8_t j = 0; j < nCand_[AXIS_Y]; ++j) {
            const AxisCandidate &cx = cand_[AXIS_X][i];
            const AxisCandidate &cy = cand_[AXIS_Y][j];
            const float rx = fmaxf(GHOST_RADIUS_MIN_MM, 0.5f * cx.size);
            const float ry = fmaxf(GHOST_RADIUS_MIN_MM, 0.5f * cy.size);
            // X beams run top -> bottom: depth = y.  Y beams run left -> right: depth = x.
            const float ex = obliqueEvidence(AXIS_X, cx.coord, cy.coord, rx, g);
            const float ey = obliqueEvidence(AXIS_Y, cy.coord, cx.coord, ry, g);
            float score;
            if (ex < 0.0f && ey < 0.0f) {
                score = 1.0f;                  // no oblique beams: cannot disambiguate
            } else if (ex < 0.0f) {
                score = ey;
            } else if (ey < 0.0f) {
                score = ex;
            } else {
                score = 0.5f * (ex + ey);
            }
            pairs[np].i = i;
            pairs[np].j = j;
            pairs[np].score = score;
            ++np;
        }
    }
    // sort by score, best first (n <= 64: insertion sort)
    for (uint8_t a = 1; a < np; ++a) {
        const Pair key = pairs[a];
        int8_t b = static_cast<int8_t>(a - 1);
        while (b >= 0 && pairs[b].score < key.score) {
            pairs[b + 1] = pairs[b];
            --b;
        }
        pairs[b + 1] = key;
    }
    bool usedX[MAX_CANDIDATES_PER_AXIS] = {false};
    bool usedY[MAX_CANDIDATES_PER_AXIS] = {false};
    bool taken[MAX_CANDIDATES_PER_AXIS * MAX_CANDIDATES_PER_AXIS] = {false};
    uint8_t count = 0;
    // pass 1: each candidate once; pass 2: allow sharing (two fingers on one line)
    for (uint8_t pass = 0; pass < 2 && count < maxOut; ++pass) {
        for (uint8_t k = 0; k < np && count < maxOut; ++k) {
            const Pair &pr = pairs[k];
            if (taken[k] || pr.score < s.ghostMinScore) {
                continue;
            }
            const bool free = (pass == 0) ? (!usedX[pr.i] && !usedY[pr.j]) : (!usedX[pr.i] || !usedY[pr.j]);
            if (!free) {
                continue;
            }
            taken[k] = true;
            usedX[pr.i] = true;
            usedY[pr.j] = true;
            TouchPoint &t = out[count++];
            const AxisCandidate &cx = cand_[AXIS_X][pr.i];
            const AxisCandidate &cy = cand_[AXIS_Y][pr.j];
            const float wx = 0.5f * cx.size + g.pitch();
            const float wy = 0.5f * cy.size + g.pitch();
            t.x = refine(AXIS_X, cx.coord, cy.coord, wx, g);
            t.y = refine(AXIS_Y, cy.coord, t.x, wy, g);
            t.x = refine(AXIS_X, t.x, t.y, wx, g);
            t.size = fmaxf(cand_[AXIS_X][pr.i].size, cand_[AXIS_Y][pr.j].size);
            t.score = pr.score;
        }
    }
    return count;
}

} // namespace irt
