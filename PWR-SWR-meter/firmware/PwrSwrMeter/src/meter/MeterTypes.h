/**
 * @file        MeterTypes.h
 * @brief       Shared data types: bands, calibration, settings and the measurement snapshot.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <Arduino.h>

enum class Band : uint8_t { Band2m = 0, Band70cm = 1 };
constexpr uint8_t BAND_COUNT = 2;

enum class Channel : uint8_t { Fwd = 0, Ref = 1 };
constexpr uint8_t CHANNEL_COUNT = 2;

enum class BandMode : uint8_t { Auto = 0, Force2m = 1, Force70cm = 2 };
constexpr uint8_t BAND_MODE_COUNT = 3;

// detector model of one channel: P[dBm] = V / slope + intercept
struct ChannelCal {
    float slopeVPerDb;
    float interceptDbm;
};

struct BandCal {
    ChannelCal ch[CHANNEL_COUNT];   // [Fwd], [Ref]
};

struct SettingsData {
    float swrAlarm;          // firmware alarm level
    float minAlarmW;         // no firmware alarm below this forward power
    bool buzzerEnabled;      // firmware may sound the buzzer
    bool faultEnabled;       // firmware may assert FAULT / red LED
    bool peakHold;           // show peak (PEP-like) forward power
    bool wifiEnabled;        // access point + web UI
    bool verboseLog;         // Debug lines in the log
    uint8_t bandMode;        // BandMode
    BandCal cal[BAND_COUNT];
};

struct MeterSnapshot {
    float fwdV;              // filtered detector volts
    float refV;
    float trimV;             // RV301 hardware alarm level
    float vin;               // supply voltage
    float fwdDbm;
    float refDbm;
    float fwdW;
    float refW;
    float peakW;
    float swr;               // valid only when swrValid
    float hwAlarmSwr;        // RV301 setting expressed as SWR
    Band band;
    bool bandValid;          // band read from the detector (enough power) or forced
    bool swrValid;
    bool hwAlarm;            // LM339 hardware alarm (TCA9554 P1)
    bool fwAlarm;            // firmware alarm
    bool adcOk;
    bool ioOk;
    uint32_t updatedMs;
};
