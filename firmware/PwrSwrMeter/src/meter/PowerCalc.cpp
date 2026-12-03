/**
 * @file        PowerCalc.cpp
 * @brief       RF math implementation.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "PowerCalc.h"

#include <math.h>

#include "../config/Config.h"

namespace {
constexpr float DBM_TO_DBW = 30.0f;
constexpr float DB_POWER = 10.0f;
constexpr float DB_VOLTAGE = 20.0f;
}  // namespace

float PowerCalc::voltsToDbm(float volts, const ChannelCal& cal) {
    return volts / cal.slopeVPerDb + cal.interceptDbm;
}

float PowerCalc::dbmToWatts(float dbm) { return powf(10.0f, (dbm - DBM_TO_DBW) / DB_POWER); }

float PowerCalc::wattsToDbm(float watts) { return DB_POWER * log10f(watts) + DBM_TO_DBW; }

float PowerCalc::swrFromPowers(float fwdW, float refW) {
    if (fwdW <= 0.0f) {
        return 1.0f;
    }
    float gamma = sqrtf(fmaxf(refW, 0.0f) / fwdW);
    gamma = fminf(gamma, GAMMA_MAX);
    return fminf((1.0f + gamma) / (1.0f - gamma), SWR_MAX_VALUE);
}

float PowerCalc::swrFromReturnLossDb(float returnLossDb) {
    float gamma = powf(10.0f, -fmaxf(returnLossDb, 0.0f) / DB_VOLTAGE);
    gamma = fminf(gamma, GAMMA_MAX);
    return fminf((1.0f + gamma) / (1.0f - gamma), SWR_MAX_VALUE);
}
