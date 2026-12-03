/**
 * @file        PowerCalc.h
 * @brief       Pure RF math: detector volts -> dBm -> watts, SWR from powers / return loss.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include "MeterTypes.h"

namespace PowerCalc {

/**
 * @brief   Detector voltage to line power with a channel calibration.
 * @return  float   power in dBm
 */
float voltsToDbm(float volts, const ChannelCal& cal);

float dbmToWatts(float dbm);   // 10^((dBm - 30) / 10)
float wattsToDbm(float watts); // 10 log10(W) + 30

/**
 * @brief   SWR from forward and reflected power, |gamma| clamped to GAMMA_MAX.
 * @return  float   SWR >= 1
 */
float swrFromPowers(float fwdW, float refW);

/**
 * @brief   SWR from a return loss in dB (used for the RV301 hardware alarm level).
 */
float swrFromReturnLossDb(float returnLossDb);

}  // namespace PowerCalc
