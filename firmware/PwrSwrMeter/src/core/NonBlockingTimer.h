/**
 * @file        NonBlockingTimer.h
 * @brief       millis()-based periodic timer, overflow safe (unsigned subtraction).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-03
 * @version     1.0.0
 */
#pragma once

#include <Arduino.h>

class NonBlockingTimer {
public:
    explicit NonBlockingTimer(unsigned long intervalMs);

    /**
     * @brief   True once per interval; restarts itself when it fires.
     * @param   nowMs   current millis()
     * @return  bool    true when the interval has elapsed
     */
    bool hasElapsed(unsigned long nowMs);

    void reset(unsigned long nowMs);                 // start a new interval now
    void setInterval(unsigned long intervalMs);      // change the period
    unsigned long interval() const { return intervalMs_; }

private:
    unsigned long intervalMs_;
    unsigned long lastMs_;
};
