/**
 * @file        touch_sim.cpp
 * @brief       Desktop simulation of the touch pipeline (Geometry, TouchDetector,
 *              TouchTracker): synthesises optical frames for virtual fingers and
 *              checks position error and ghost rejection.  Not part of the firmware.
 *              Build: g++ -std=c++17 -O2 -I../IrTouchController/src touch_sim.cpp
 *                     ../IrTouchController/src/core/Settings.cpp ../IrTouchController/src/touch/[all].cpp
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#include "core/Settings.h"
#include "touch/Geometry.h"
#include "touch/TouchDetector.h"
#include "touch/TouchTracker.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <initializer_list>

using namespace irt;

namespace {

constexpr uint16_t SIM_DARK = 3200;        // receiver level with LEDs off (counts)
constexpr uint16_t SIM_LIGHT = 900;        // light of a clear beam (counts)
constexpr float    SIM_BEAM_WIDTH_MM = 2.0f;

struct Finger { float x, y, r; };

/** @brief Shadow 0..1 of a finger on the segment (x1,y1)-(x2,y2). */
float shadow(const Finger &f, float x1, float y1, float x2, float y2) {
    const float dx = x2 - x1, dy = y2 - y1;
    const float len2 = dx * dx + dy * dy;
    float t = ((f.x - x1) * dx + (f.y - y1) * dy) / len2;
    t = t < 0 ? 0 : (t > 1 ? 1 : t);
    const float px = x1 + t * dx - f.x, py = y1 + t * dy - f.y;
    const float dist = sqrtf(px * px + py * py);
    float s = (f.r - dist) / SIM_BEAM_WIDTH_MM + 0.5f;
    return s < 0 ? 0 : (s > 1 ? 1 : s);
}

void synth(FrameData &fr, const Geometry &g, const Finger *fs, int nf, unsigned seed) {
    srand(seed);
    for (uint8_t a = 0; a < AXIS_COUNT; ++a) {
        const int n = g.positions(a);
        for (int p = 0; p < MAX_POSITIONS_PER_AXIS; ++p) {
            fr.dark[a][p] = SIM_DARK + (rand() % 7) - 3;
            for (int b = 0; b < BEAMS_PER_EMITTER; ++b) fr.lit[a][p][b] = BEAM_INVALID;
        }
        for (int p = 0; p < n; ++p) {
            for (int d = -g.oblique(); d <= g.oblique(); ++d) {
                const int q = p + d;
                if (q < 0 || q >= n) continue;
                const float e = g.posMm(p), rr = g.posMm(q), L = g.beamLength(a);
                float block = 0;
                for (int k = 0; k < nf; ++k) {
                    float s = (a == AXIS_X) ? shadow(fs[k], e, 0, rr, L) : shadow(fs[k], 0, e, L, rr);
                    block = fmaxf(block, s);
                }
                const float light = SIM_LIGHT * (0.8f + 0.4f * ((p * 37 + q * 11) % 10) / 10.0f);
                fr.lit[a][p][d + MAX_OBLIQUE] =
                    static_cast<uint16_t>(fr.dark[a][q] - light * (1 - block) + (rand() % 9) - 4);
            }
        }
    }
}

int runCase(const char *name, const Finger *fs, int nf, Geometry &g, Settings &s,
            TouchDetector &det, int expect, float tolMm) {
    FrameData *fr = new FrameData;
    TouchPoint pts[MAX_CONTACTS];
    synth(*fr, g, fs, nf, 7);
    const uint8_t n = det.process(*fr, g, s, pts, MAX_CONTACTS);
    int bad = (n != expect);
    printf("%-34s found %u (expect %d)", name, n, expect);
    for (int k = 0; k < nf && !bad; ++k) {
        float best = 1e9f;
        for (int j = 0; j < n; ++j) best = fminf(best, hypotf(pts[j].x - fs[k].x, pts[j].y - fs[k].y));
        printf("  err%d=%.2fmm", k, best);
        if (best > tolMm) bad = 1;
    }
    printf("  %s\n", bad ? "FAIL" : "ok");
    delete fr;
    return bad;
}

} // namespace

int main() {
    static Settings s;
    static Geometry g;
    static TouchDetector det;
    static TouchTracker trk;
    int fails = 0;
    for (float pitch : {5.0f, 10.0f}) {
        settingsDefaults(s);
        s.pitchMm = pitch;
        s.boards[AXIS_X] = (pitch == 5.0f) ? 9 : 5;
        s.boards[AXIS_Y] = (pitch == 5.0f) ? 7 : 4;
        settingsValidate(s);
        g.build(s);
        det.reset();
        printf("== pitch %.0f mm, %u x %u positions, oblique +-%u\n", pitch, g.positions(0), g.positions(1), g.oblique());
        FrameData *fr = new FrameData;
        TouchPoint pts[MAX_CONTACTS];
        for (int i = 0; i < CAL_FRAMES; ++i) { synth(*fr, g, nullptr, 0, 100 + i); det.process(*fr, g, s, pts, MAX_CONTACTS); }
        delete fr;
        const float W = g.extent(0), H = g.extent(1);
        const float tol = (pitch == 5.0f) ? 2.0f : 3.0f;
        Finger one[] = {{W * 0.37f, H * 0.61f, 5.0f}};
        fails += runCase("1 finger", one, 1, g, s, det, 1, tol);
        Finger off[] = {{W * 0.52f + pitch * 0.3f, H * 0.25f + pitch * 0.2f, 5.0f}};
        fails += runCase("1 finger between positions", off, 1, g, s, det, 1, tol);
        Finger two[] = {{W * 0.25f, H * 0.30f, 5.0f}, {W * 0.70f, H * 0.72f, 5.0f}};
        fails += runCase("2 fingers diagonal (ghost test)", two, 2, g, s, det, 2, tol);
        Finger two2[] = {{W * 0.25f, H * 0.72f, 5.0f}, {W * 0.70f, H * 0.30f, 5.0f}};
        fails += runCase("2 fingers other diagonal", two2, 2, g, s, det, 2, tol);
        Finger three[] = {{W * 0.2f, H * 0.2f, 5.0f}, {W * 0.5f, H * 0.8f, 5.0f}, {W * 0.8f, H * 0.5f, 5.0f}};
        fails += runCase("3 fingers", three, 3, g, s, det, 3, tol);
        fails += runCase("no touch", nullptr, 0, g, s, det, 0, tol);
        // tracker: drag one finger
        trk.reset();
        Contact cs[MAX_CONTACTS];
        int ids = -1, idChanges = 0, reported = 0;
        for (int step = 0; step < 20; ++step) {
            Finger f[] = {{W * 0.2f + step * 3.0f, H * 0.5f, 5.0f}};
            FrameData *fr2 = new FrameData;
            synth(*fr2, g, f, 1, 300 + step);
            const uint8_t n = det.process(*fr2, g, s, pts, MAX_CONTACTS);
            const uint8_t nc = trk.update(pts, n, s, cs);
            for (int k = 0; k < nc; ++k) if (cs[k].tip) { ++reported; if (ids >= 0 && cs[k].id != ids) ++idChanges; ids = cs[k].id; }
            delete fr2;
        }
        const bool ok = reported >= 18 && idChanges == 0;
        printf("%-34s reported %d frames, id changes %d  %s\n", "tracker drag", reported, idChanges, ok ? "ok" : "FAIL");
        fails += !ok;
    }
    printf(fails ? "\n%d FAILED\n" : "\nALL OK\n", fails);
    return fails ? 1 : 0;
}
