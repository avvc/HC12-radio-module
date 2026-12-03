/**
 * @file        MeterEngine.h
 * @brief       Measurement task logic: ADS1115 round-robin state machine (FWD, REF, TRIM,
 *              VIN), filtering, band detection, power / SWR, alarm outputs on the TCA9554.
 *              Owns the I2C bus: call begin() and service() from the measurement task only.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include "MeterTypes.h"

namespace MeterEngine {

bool begin();                   // I2C + both chips; false if a chip is missing (keeps retrying)

/**
 * @brief   Advances the ADC state machine; never waits. Call every ~1 ms.
 * @param   nowMs   current millis()
 */
void service(unsigned long nowMs);

MeterSnapshot snapshot();       // thread-safe copy of the latest values
void requestPeakReset();        // from any task

}  // namespace MeterEngine
