/**
 * @file        MeterEngine.cpp
 * @brief       ADC sequencing, signal processing and alarm output handling.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "MeterEngine.h"

#include <Wire.h>
#include <math.h>

#include "../config/Config.h"
#include "../core/Logger.h"
#include "../hw/Ads1115.h"
#include "../hw/Tca9554.h"
#include "AlarmManager.h"
#include "PowerCalc.h"
#include "Settings.h"

namespace {

enum class Phase : uint8_t { Probe, Start, Wait, Read, Compute };

struct ChannelPlan {
    uint8_t channel;
    uint8_t pga;
};
constexpr ChannelPlan PLAN[ADC_CHANNEL_COUNT] = {
    {ADC_CH_FWD, ADC_PGA_FWD}, {ADC_CH_REF, ADC_PGA_REF}, {ADC_CH_TRIM, ADC_PGA_TRIM}, {ADC_CH_VIN, ADC_PGA_VIN}};

Ads1115 ads_;
Tca9554 io_;
Phase phase_ = Phase::Probe;
uint8_t planIndex_ = 0;
unsigned long startUs_ = 0;
unsigned long lastProbeMs_ = 0;
bool probedOnce_ = false;

float raw_[ADC_CHANNEL_COUNT] = {};
float filtered_[ADC_CHANNEL_COUNT] = {};
bool filterPrimed_ = false;

bool adcOk_ = false;
bool ioOk_ = false;
uint8_t outputs_ = IO_OUTPUTS_SAFE;
Band lastBand_ = Band::Band2m;
float peakW_ = 0.0f;
unsigned long peakMs_ = 0;
volatile bool peakResetRequest_ = false;
unsigned long lastIoProbeMs_ = 0;
unsigned long lastDebugMs_ = 0;

MeterSnapshot snap_ = {};
portMUX_TYPE snapMux_ = portMUX_INITIALIZER_UNLOCKED;

/** @brief Probes / re-initialises both chips. Outputs start in the safe state. */
bool probeChips() {
    adcOk_ = ads_.begin(Wire, ADS1115_I2C_ADDR);
    ioOk_ = io_.begin(Wire, TCA9554_I2C_ADDR, IO_DIRECTION_MASK, IO_OUTPUTS_SAFE);
    outputs_ = IO_OUTPUTS_SAFE;
    if (!adcOk_) {
        Logger::log(LogLevel::Error, "ADS1115 not found at 0x%02X", ADS1115_I2C_ADDR);
    }
    if (!ioOk_) {
        Logger::log(LogLevel::Error, "TCA9554 not found at 0x%02X", TCA9554_I2C_ADDR);
    }
    return adcOk_ && ioOk_;
}

void writeOutputs(uint8_t value) {
    if (!ioOk_ || value == outputs_) {
        return;
    }
    if (io_.writeOutputs(value)) {
        outputs_ = value;
    } else {
        ioOk_ = false;
        Logger::log(LogLevel::Error, "TCA9554 write failed");
    }
}

/** @brief Band from the forced setting, or from the comparator when the signal is strong enough. */
Band decideBand(const SettingsData& s, bool inputsValid, uint8_t inputs, float fwdV, bool& valid) {
    if (s.bandMode == (uint8_t)BandMode::Force2m) {
        valid = true;
        return Band::Band2m;
    }
    if (s.bandMode == (uint8_t)BandMode::Force70cm) {
        valid = true;
        return Band::Band70cm;
    }
    if (inputsValid && fwdV >= BAND_VALID_MIN_V) {
        const Band b = (inputs & (1u << IO_BIT_BAND)) ? Band::Band70cm : Band::Band2m;
        if (b != lastBand_) {
            Logger::log(LogLevel::Info, "band: %s", b == Band::Band2m ? "2 m" : "70 cm");
        }
        lastBand_ = b;
        valid = true;
        return b;
    }
    valid = false;
    return lastBand_;
}

float channelWatts(float volts, const ChannelCal& cal) {
    if (volts < DETECTOR_FLOOR_V) {
        return 0.0f;
    }
    return PowerCalc::dbmToWatts(PowerCalc::voltsToDbm(volts, cal));
}

/** @brief One full ADC cycle is done: compute everything, drive the outputs, publish. */
void computeCycle(unsigned long nowMs) {
    if (!filterPrimed_) {
        for (uint8_t i = 0; i < ADC_CHANNEL_COUNT; i++) {
            filtered_[i] = raw_[i];
        }
        filterPrimed_ = true;
    } else {
        for (uint8_t i = 0; i < ADC_CHANNEL_COUNT; i++) {
            filtered_[i] += FILTER_ALPHA * (raw_[i] - filtered_[i]);
        }
    }

    if (!ioOk_ && (unsigned long)(nowMs - lastIoProbeMs_) >= ADC_RETRY_INTERVAL_MS) {
        lastIoProbeMs_ = nowMs;
        ioOk_ = io_.begin(Wire, TCA9554_I2C_ADDR, IO_DIRECTION_MASK, IO_OUTPUTS_SAFE);
        outputs_ = IO_OUTPUTS_SAFE;
        if (ioOk_) {
            Logger::log(LogLevel::Info, "TCA9554 back online");
        }
    }

    uint8_t inputs = 0;
    bool inputsValid = false;
    if (ioOk_) {
        inputsValid = io_.readInputs(inputs);
        if (!inputsValid) {
            ioOk_ = false;
            Logger::log(LogLevel::Error, "TCA9554 read failed");
        }
    }

    const SettingsData s = Settings::get();
    MeterSnapshot m = {};
    m.fwdV = filtered_[ADC_CH_FWD];
    m.refV = filtered_[ADC_CH_REF];
    m.trimV = filtered_[ADC_CH_TRIM];
    m.vin = filtered_[ADC_CH_VIN] * VIN_DIVIDER_RATIO;
    m.band = decideBand(s, inputsValid, inputs, m.fwdV, m.bandValid);

    const BandCal& cal = s.cal[(uint8_t)m.band];
    const ChannelCal& fwdCal = cal.ch[(uint8_t)Channel::Fwd];
    const ChannelCal& refCal = cal.ch[(uint8_t)Channel::Ref];
    m.fwdDbm = PowerCalc::voltsToDbm(m.fwdV, fwdCal);
    m.refDbm = PowerCalc::voltsToDbm(m.refV, refCal);
    m.fwdW = channelWatts(m.fwdV, fwdCal);
    m.refW = channelWatts(m.refV, refCal);
    m.swrValid = m.fwdW >= SWR_MIN_FWD_W;
    m.swr = m.swrValid ? PowerCalc::swrFromPowers(m.fwdW, m.refW) : 0.0f;

    // the LM339 compares FWD - REF (volts) with TRIM: return loss = TRIM / slope
    const float slope = 0.5f * (fwdCal.slopeVPerDb + refCal.slopeVPerDb);
    m.hwAlarmSwr = PowerCalc::swrFromReturnLossDb(m.trimV / slope);
    m.hwAlarm = inputsValid && (inputs & (1u << IO_BIT_HW_ALARM));

    if (peakResetRequest_) {
        peakResetRequest_ = false;
        peakW_ = 0.0f;
    }
    if (m.fwdW >= peakW_ || (unsigned long)(nowMs - peakMs_) >= PEAK_HOLD_MS) {
        peakW_ = m.fwdW;
        peakMs_ = nowMs;
    }
    m.peakW = peakW_;

    AlarmManager::Outputs alarm = {false, false, false};
    if (adcOk_) {
        const AlarmManager::Inputs ai = {m.swr, m.swrValid, m.fwdW};
        alarm = AlarmManager::update(ai, s, nowMs);
    } else {
        AlarmManager::reset();   // no trustworthy data: the hardware alarm still protects
    }
    m.fwAlarm = alarm.active;
    uint8_t out = IO_OUTPUTS_SAFE;
    if (alarm.buzzer) {
        out |= (uint8_t)(1u << IO_BIT_BUZ_FW);
    }
    if (alarm.fault) {
        out |= (uint8_t)(1u << IO_BIT_FAULT_FW);
    }
    writeOutputs(out);

    m.adcOk = adcOk_;
    m.ioOk = ioOk_;
    m.updatedMs = nowMs;
    portENTER_CRITICAL(&snapMux_);
    snap_ = m;
    portEXIT_CRITICAL(&snapMux_);

    if (Logger::isVerbose() && (unsigned long)(nowMs - lastDebugMs_) >= DEBUG_LOG_INTERVAL_MS) {
        lastDebugMs_ = nowMs;
        Logger::log(LogLevel::Debug, "F %.3fV %.2fW R %.3fV %.2fW SWR %.2f T %.3fV VIN %.1f", m.fwdV, m.fwdW, m.refV,
                m.refW, m.swr, m.trimV, m.vin);
    }
}

void publishError(unsigned long nowMs) {
    portENTER_CRITICAL(&snapMux_);
    snap_.adcOk = adcOk_;
    snap_.ioOk = ioOk_;
    snap_.fwAlarm = false;
    snap_.updatedMs = nowMs;
    portEXIT_CRITICAL(&snapMux_);
}

}  // namespace

bool MeterEngine::begin() {
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, I2C_CLOCK_HZ);
    Wire.setTimeOut(I2C_TIMEOUT_MS);
    lastProbeMs_ = millis();
    probedOnce_ = true;
    const bool ok = probeChips();
    phase_ = adcOk_ ? Phase::Start : Phase::Probe;
    Logger::log(LogLevel::Info, "measurement %s", ok ? "ready" : "degraded (check the I2C wiring)");
    return ok;
}

void MeterEngine::service(unsigned long nowMs) {
    switch (phase_) {
        case Phase::Probe:
            if (!probedOnce_ || (unsigned long)(nowMs - lastProbeMs_) >= ADC_RETRY_INTERVAL_MS) {
                lastProbeMs_ = nowMs;
                probedOnce_ = true;
                if (probeChips()) {
                    Logger::log(LogLevel::Info, "I2C chips back online");
                }
                phase_ = adcOk_ ? Phase::Start : Phase::Probe;
                if (!adcOk_) {
                    publishError(nowMs);
                }
            }
            break;

        case Phase::Start:
            if (ads_.startSingleShot(PLAN[planIndex_].channel, PLAN[planIndex_].pga, ADS_DATA_RATE_CODE)) {
                startUs_ = micros();
                phase_ = Phase::Wait;
            } else {
                adcOk_ = false;
                writeOutputs(IO_OUTPUTS_SAFE);
                phase_ = Phase::Probe;
            }
            break;

        case Phase::Wait: {
            const unsigned long elapsed = (unsigned long)(micros() - startUs_);
            if (elapsed < ADS_CONVERSION_TIME_US) {
                break;
            }
            bool ready = false;
            if (!ads_.isReady(ready)) {
                adcOk_ = false;
                phase_ = Phase::Probe;
            } else if (ready) {
                phase_ = Phase::Read;
            } else if (elapsed >= ADS_CONVERSION_TIMEOUT_US) {
                Logger::log(LogLevel::Warn, "ADS1115 conversion timeout");
                phase_ = Phase::Start;   // retry the same channel
            }
            break;
        }

        case Phase::Read: {
            float v = 0.0f;
            if (!ads_.readVolts(v)) {
                adcOk_ = false;
                phase_ = Phase::Probe;
                break;
            }
            raw_[PLAN[planIndex_].channel] = v;
            planIndex_++;
            if (planIndex_ >= ADC_CHANNEL_COUNT) {
                planIndex_ = 0;
                phase_ = Phase::Compute;
            } else {
                phase_ = Phase::Start;
            }
            break;
        }

        case Phase::Compute:
            computeCycle(nowMs);
            phase_ = Phase::Start;
            break;
    }
    if (phase_ == Phase::Probe && !adcOk_) {
        planIndex_ = 0;
    }
}

MeterSnapshot MeterEngine::snapshot() {
    MeterSnapshot copy;
    portENTER_CRITICAL(&snapMux_);
    copy = snap_;
    portEXIT_CRITICAL(&snapMux_);
    return copy;
}

void MeterEngine::requestPeakReset() { peakResetRequest_ = true; }
