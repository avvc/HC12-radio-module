/**
 * @file        MeasureConfig.h
 * @brief       Measurement chain constants: I2C devices, ADC channels and ranges, the
 *              AD8307 detector model and the nominal (uncalibrated) coupler numbers.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 *
 * @note        Detector model: V = slope * (P_line_dBm - intercept_dBm). The defaults come
 *              from the PCB design: AD8307 25 mV/dB, intercept -84 dBm, 6 dB pad, printed
 *              coupler about -37 dB at 145 MHz and -27 dB at 435 MHz. Calibrate per band.
 */
#pragma once

#include <stdint.h>

// --- I2C bus ---
constexpr uint8_t ADS1115_I2C_ADDR = 0x48;
constexpr uint8_t TCA9554_I2C_ADDR = 0x20;
constexpr uint32_t I2C_CLOCK_HZ = 400000UL;
constexpr uint16_t I2C_TIMEOUT_MS = 20;

// --- ADS1115 channels (single ended) ---
constexpr uint8_t ADC_CH_FWD = 0;     // forward detector, 0.3-2.5 V
constexpr uint8_t ADC_CH_REF = 1;     // reflected detector, 0.3-2.5 V
constexpr uint8_t ADC_CH_TRIM = 2;    // RV301 hardware alarm level, 0-0.58 V
constexpr uint8_t ADC_CH_VIN = 3;     // supply / 11
constexpr uint8_t ADC_CHANNEL_COUNT = 4;

// --- ADS1115 PGA codes (config register bits 11:9) ---
constexpr uint8_t ADS_PGA_4V096 = 1;
constexpr uint8_t ADS_PGA_1V024 = 3;
constexpr uint8_t ADC_PGA_FWD = ADS_PGA_4V096;
constexpr uint8_t ADC_PGA_REF = ADS_PGA_4V096;
constexpr uint8_t ADC_PGA_TRIM = ADS_PGA_1V024;
constexpr uint8_t ADC_PGA_VIN = ADS_PGA_4V096;
// data rate code (bits 7:5): 0b110 = 475 SPS -> ~2.1 ms per conversion
constexpr uint8_t ADS_DATA_RATE_CODE = 0x06;
constexpr uint32_t ADS_CONVERSION_TIME_US = 2300UL;   // first look for the result after this
constexpr uint32_t ADS_CONVERSION_TIMEOUT_US = 20000UL;
constexpr uint32_t ADC_RETRY_INTERVAL_MS = 1000UL;   // re-probe a missing ADC / IO expander

// --- TCA9554 bits ---
constexpr uint8_t IO_BIT_BAND = 0;       // input: 1 = 70 cm, 0 = 2 m (LM339 #3)
constexpr uint8_t IO_BIT_HW_ALARM = 1;   // input: 1 = hardware SWR alarm active
constexpr uint8_t IO_BIT_BUZ_FW = 2;     // output: buzzer (OR-ed with the hardware alarm)
constexpr uint8_t IO_BIT_FAULT_FW = 3;   // output: FAULT open drain + red LED
constexpr uint8_t IO_DIRECTION_MASK = 0xF3;   // 1 = input: P2/P3 outputs, the rest inputs
constexpr uint8_t IO_OUTPUTS_SAFE = 0x00;      // outputs off at start and on errors

// --- Detector model defaults (per band) ---
constexpr float DET_SLOPE_V_PER_DB = 0.025f;
constexpr float DEFAULT_INTERCEPT_DBM_2M = -41.0f;    // 37 dB coupling + 6 dB pad - 84 dBm
constexpr float DEFAULT_INTERCEPT_DBM_70CM = -51.0f;  // 27 dB coupling + 6 dB pad - 84 dBm
constexpr float CAL_SLOPE_MIN_V_PER_DB = 0.015f;      // sanity limits for a calibration
constexpr float CAL_SLOPE_MAX_V_PER_DB = 0.035f;
constexpr float CAL_INTERCEPT_MIN_DBM = -90.0f;
constexpr float CAL_INTERCEPT_MAX_DBM = -10.0f;
constexpr float CAL_MIN_POINT_SPACING_DB = 6.0f;      // the two calibration powers >= 4x apart
constexpr float CAL_MIN_POWER_W = 0.5f;
constexpr float CAL_MAX_POWER_W = 60.0f;

// --- Signal processing ---
constexpr float DETECTOR_FLOOR_V = 0.45f;     // below this the detector sees only noise -> 0 W
// FWD volts above which the band comparator output is trusted: ~0.3 W on 70 cm (the band tap
// needs that), which is ~3 W on 2 m. Below it the last band is kept (or force the band in the menu).
constexpr float BAND_VALID_MIN_V = 1.9f;
constexpr float VIN_DIVIDER_RATIO = 11.0f;    // 100k / 10k on the PCB
constexpr float FILTER_ALPHA = 0.35f;         // IIR smoothing per ADC cycle (~10 ms)
constexpr float SWR_MIN_FWD_W = 0.5f;         // below this SWR is not shown
constexpr float SWR_MAX_VALUE = 99.0f;
constexpr float GAMMA_MAX = 0.98f;            // clamp |reflection coefficient|
constexpr float POWER_FULL_SCALE_W = 50.0f;   // bar graph full scale
constexpr uint32_t PEAK_HOLD_MS = 1500UL;
