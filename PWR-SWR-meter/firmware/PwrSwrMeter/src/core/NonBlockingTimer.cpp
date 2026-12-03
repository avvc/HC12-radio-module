/**
 * @file        NonBlockingTimer.cpp
 * @brief       millis()-based periodic timer implementation.
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#include "NonBlockingTimer.h"

NonBlockingTimer::NonBlockingTimer(unsigned long intervalMs) : intervalMs_(intervalMs), lastMs_(0) {}

bool NonBlockingTimer::hasElapsed(unsigned long nowMs) {
    if ((unsigned long)(nowMs - lastMs_) >= intervalMs_) {
        lastMs_ = nowMs;
        return true;
    }
    return false;
}

void NonBlockingTimer::reset(unsigned long nowMs) { lastMs_ = nowMs; }

void NonBlockingTimer::setInterval(unsigned long intervalMs) { intervalMs_ = intervalMs; }
