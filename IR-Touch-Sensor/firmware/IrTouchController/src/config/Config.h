/**
 * @file        Config.h
 * @brief       Central configuration entry: firmware version + all themed
 *              configuration headers.  Logic files include only this file.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once

#include "PinConfig.h"
#include "TimingConfig.h"
#include "ScanConfig.h"
#include "TouchConfig.h"
#include "UsbConfig.h"
#include "ProtocolConfig.h"
#include "NetworkConfig.h"

#define FIRMWARE_VERSION "0.2.0"
