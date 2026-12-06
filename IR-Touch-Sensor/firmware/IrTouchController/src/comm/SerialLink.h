/**
 * @file        SerialLink.h
 * @brief       Non-blocking line I/O over the USB-CDC serial port, used by the
 *              browser diagnostics tool (WebSerial).  Reads byte by byte into a
 *              fixed buffer; writes whole lines only when the TX FIFO has room
 *              (frames are dropped instead of stalling the touch pipeline).
 * @author      Nikoloz Rukhadze
 * @date        2026-12-06
 * @version     0.1.0
 */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "../config/Config.h"

namespace irt {

class SerialLink {
public:
    void begin();
    /** @brief Collects input; returns a complete, NUL-terminated line or nullptr. */
    const char *pollLine();
    /** @brief Sends @p line + "\n" if it fits the TX FIFO; returns false if dropped. */
    bool sendLine(const char *line, size_t len);
    /** @brief Sends a command reply (short; waits only while the host drains the FIFO). */
    void sendReply(const char *line, size_t len);
    bool connected() const;

private:
    char   rx_[CMD_LINE_MAX];
    size_t rxLen_ = 0;
    bool   overflow_ = false;
    char   line_[CMD_LINE_MAX];
};

} // namespace irt
