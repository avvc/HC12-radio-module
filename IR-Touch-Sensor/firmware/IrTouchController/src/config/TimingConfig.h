/**
 * @file        TimingConfig.h
 * @brief       All timing constants: optical settle times, chain clocking,
 *              watchdog, streaming and housekeeping intervals.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stdint.h>

namespace irt {

// --- Optical timing (defaults; runtime-adjustable through Settings) ---
constexpr uint16_t DEFAULT_LED_SETTLE_US  = 40;   // LED on -> phototransistor settled (common emitter, 10k)
constexpr uint16_t DEFAULT_MUX_SETTLE_US  = 4;    // mux / board switch -> ANA bus settled
constexpr uint16_t DEFAULT_LED_MAX_ON_US  = 100;  // VSMB2943: IFM 200 mA allowed for tp <= 100 us
constexpr uint16_t LED_SETTLE_US_MIN      = 5;
constexpr uint16_t LED_SETTLE_US_MAX      = 500;
constexpr uint16_t MUX_SETTLE_US_MIN      = 1;
constexpr uint16_t MUX_SETTLE_US_MAX      = 100;

// --- Chain bit-banging ---
// Half clock period as NOP-loop iterations (>= 3 cycles each at 150 MHz:
// 12 -> >= 240 ns, i.e. <= ~2 MHz chain clock).
// TLC5916: tw(CLK) >= 20 ns, tw(LE) >= 20 ns; long FFC chains need slow, clean edges.
constexpr uint32_t CHAIN_HALF_PERIOD_LOOPS = 12;

// --- Frames / calibration ---
constexpr uint8_t  DARK_SCAN_EVERY_N_FRAMES = 1;    // ambient (LEDs off) reference refresh
constexpr uint8_t  CAL_FRAMES               = 16;   // frames averaged by the CAL command
constexpr uint32_t FRAME_STALE_MS           = 250;  // no new frame -> lift all contacts

// --- System ---
constexpr uint32_t WATCHDOG_TIMEOUT_MS      = 2000;
constexpr uint32_t STATUS_LED_BLINK_MS      = 500;
constexpr uint32_t V5_MONITOR_INTERVAL_MS   = 1000;
constexpr uint32_t STREAM_MIN_INTERVAL_MS   = 20;   // serial diagnostics rate limit
constexpr uint32_t REBOOT_DELAY_MS          = 300;  // REBOOT: let the reply reach the host first
constexpr uint32_t BOOT_GRACE_MS            = 3000; // watchdog fed unconditionally after boot
constexpr uint32_t USB_REATTACH_MS          = 10;   // gap so the host notices re-enumeration
constexpr uint32_t LED_TEST_HALF_PERIOD_US  = 1000; // LED test: 1 ms on / 1 ms off (50 % duty)

} // namespace irt
