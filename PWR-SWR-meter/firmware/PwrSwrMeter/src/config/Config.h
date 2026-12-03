/**
 * @file        Config.h
 * @brief       Central configuration entry point: include this file, never the individual
 *              config headers, from the logic modules.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include "TargetConfig.h"
#include "PinConfig.h"
#include "MeasureConfig.h"
#include "AlarmConfig.h"
#include "NetworkConfig.h"
#include "UiConfig.h"
#include "SystemConfig.h"

#define FIRMWARE_VERSION "1.0.0"
constexpr const char* FIRMWARE_NAME = "PWR/SWR meter 144/430";
