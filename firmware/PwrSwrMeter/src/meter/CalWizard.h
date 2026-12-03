/**
 * @file        CalWizard.h
 * @brief       Two-point power calibration of one detector channel on one band. The two
 *              captured (watts, volts) points give the slope and intercept of the model
 *              V = slope * (P_dBm - intercept). Used by both the menu and the web UI.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 *
 * @note        REF channel: swap the TX and ANT connectors, then the reflected-power detector
 *              sees the transmitter power and is calibrated the same way as FWD.
 */
#pragma once

#include "MeterTypes.h"

namespace CalWizard {

constexpr uint8_t POINT_COUNT = 2;

/**
 * @brief   Stores one calibration point.
 * @param   point   0 or 1
 * @param   watts   known line power (from a reference wattmeter / the radio)
 * @param   volts   detector voltage measured at that power
 * @return  bool    false if an argument is out of range
 */
bool capture(Band band, Channel channel, uint8_t point, float watts, float volts);

/**
 * @brief   Computes the calibration from both points of a band/channel.
 * @param   out       resulting calibration (only valid when true is returned)
 * @param   err       error text for the user when false is returned
 * @return  bool      true if both points exist and the result is plausible
 */
bool compute(Band band, Channel channel, ChannelCal& out, char* err, size_t errSize);

/**
 * @brief   compute() and, if it succeeds, writes the result into the settings.
 */
bool computeAndStore(Band band, Channel channel, ChannelCal& out, char* err, size_t errSize);

void clear(Band band, Channel channel);   // forget the captured points

}  // namespace CalWizard
