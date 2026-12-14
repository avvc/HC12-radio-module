# HC12Link

**Reliable, non-blocking communication library for HC-12 wireless modules (Arduino / ESP / STM32).**

HC12Link provides a production-grade communication protocol for multi-node HC-12 networks with automatic acknowledgement, retry logic, duplicate detection, network monitoring, optional encryption, relay forwarding, and adaptive congestion control — all without `delay()` or dynamic memory allocation.

## Features

| Feature | Description |
|---------|-------------|
| **HDLC Framing** | `0x7E/0x7D` byte-stuffing with CRC16 or optional CRC32 |
| **ACK/Retry** | Exponential backoff with adaptive congestion |
| **TX Queue** | Ring buffer with priority insert and age purge |
| **RX Inbox** | Ring buffer (burst-safe) |
| **ACK Queue** | Coalescing + burst-limited (max 2/poll) |
| **Duplicate Detection** | Time-window based, seq rollover safe |
| **Network Monitoring** | ONLINE/OFFLINE tracking, segmented queries |
| **Quiet-Channel** | RX + TX airtime aware carrier sense |
| **Adaptive Congestion** | Quiet window auto-widens under retry pressure |
| **TX Fairness** | Optional scheduler prevents target starvation |
| **XOR Encryption** | Payload obfuscation + key-derived CRC seed |
| **Route Relay** | Optional mesh-style frame forwarding |
| **CRC32** | Optional stronger integrity check |
| **Dynamic Step** | Auto-scales STATUS_REPLY slots by network size |

## Installation

1. **Code → Download ZIP** on this page.
2. Arduino IDE: **Sketch → Include Library → Add .ZIP Library…** and select the ZIP.
3. Examples appear under **File → Examples → HC12Link**.

## Quick Start

```cpp
#include <SoftwareSerial.h>
#include <HC12Link.h>

SoftwareSerial hc12(2, 3);
HC12Link link(hc12, 1);  // Node ID = 1

void setup() {
  hc12.begin(9600);
  link.setAutoAck(true);
  link.setAckTimeoutMs(300);
  link.setMaxRetry(2);
}

uint32_t lastSendMs = 0;

void loop() {
  link.poll();

  // Send with ACK every 2 s (non-blocking)
  if (!link.busy() && (millis() - lastSendMs) >= 2000) {
    uint8_t data[] = {0x01, 0x02};
    if (link.startSendWithAck(2, HC12_MT_DATA, data, 2)) lastSendMs = millis();
  }

  // Receive
  if (link.available()) {
    HC12Frame fr;
    link.read(fr);
  }
}
```

## Configuration

All options are compile-time macros. **Change them in `src/HC12Link.h`** (or as global build flags, e.g. PlatformIO `build_flags = -DHC12LINK_RELAY=1`).

> **Do not `#define` them in your sketch.** The Arduino IDE compiles `HC12Link.cpp` separately, so a sketch-level `#define` gives the sketch and the library two different class layouts (One Definition Rule violation: link errors or memory corruption).

> **RAM-reduced defaults.** Queue and monitoring sizes are reduced for an 8 KB Arduino Mega project that uses only `sendNow()` / `poll()` / `read()`. For network monitoring, larger networks or the TX queue, raise them in `src/HC12Link.h` (values in brackets are the original v4.0.0 defaults).

| Macro | Default | Description |
|-------|---------|-------------|
| `HC12LINK_MAX_PAYLOAD` | 32 | Max payload bytes |
| `HC12LINK_MAX_MONITOR_NODES` | 2 (48) | Max monitored nodes |
| `HC12LINK_DUP_HISTORY_SIZE` | 4 (32) | Duplicate detection depth |
| `HC12LINK_DUP_TTL_MS` | 10000 | Duplicate entry TTL |
| `HC12LINK_TX_QUEUE_SIZE` | 1 (4) | TX queue depth |
| `HC12LINK_INBOX_SIZE` | 2 (4) | RX inbox depth |
| `HC12LINK_ACK_QUEUE_SIZE` | 2 (4) | ACK queue depth |
| `HC12LINK_ACK_BURST_LIMIT` | 2 | Max ACKs per poll() |
| `HC12LINK_TX_QUEUE_TTL_MS` | 5000 | TX entry max age |
| `HC12LINK_USE_FLUSH` | 0 | UART flush (0=off) |
| `HC12LINK_SENDNOW_DEFERRED` | 0 | Deferred sendNow queue |
| `HC12LINK_SENDNOW_TTL_MS` | 3000 | Deferred entry max age |
| `HC12LINK_TX_PRIORITY` | 0 | Priority TX queue |
| `HC12LINK_ADAPTIVE_CONGESTION` | 1 | Adaptive quiet window |
| `HC12LINK_USE_CRC32` | 0 | CRC32 instead of CRC16 |
| `HC12LINK_ENCRYPTION` | 1 | XOR encryption |
| `HC12LINK_RELAY` | 0 | Route relay forwarding |
| `HC12LINK_TX_FAIRNESS` | 0 | TX fairness scheduler |
| `HC12LINK_DYNAMIC_STEP` | 1 | Auto-scale STATUS slots |

## Network Monitoring

```cpp
link.setNetworkMonitoring(true);
link.setDeviceCount(48);

if (link.isDeviceOnline(5)) { /* alive */ }

// Segmented query (only nodes 1-16)
link.sendStatusQueryRange(1, 16);
```

## Optional Features

### Encryption

Enabled by default (`HC12LINK_ENCRYPTION 1`). Without a key, frames are sent in clear exactly as before.

```cpp
uint8_t key[] = {0xDE, 0xAD, 0xBE, 0xEF};
link.setEncryptionKey(key, 4);   // same key on every node
```

When a key is set, the CRC16 start value is also derived from it, so frames from a node without the key are rejected as CRC errors. All nodes must use the same key.

> **Note:** XOR encryption is obfuscation, not cryptographic security. It stops casual sniffing and injection, but not a known-plaintext attack.

### Route Relay
Set `HC12LINK_RELAY 1` in `src/HC12Link.h`, then:
```cpp
link.addRelayRoute(10, 5);  // Frames for node 10 forwarded via node 5
```

### CRC32
Set `HC12LINK_USE_CRC32 1` in `src/HC12Link.h`. All nodes must use the same CRC mode.

### Test mode: one node, several IDs
For bench tests with a single HC-12 (e.g. simulating several devices):
```cpp
link.setTestIdRange(10, 19);                       // also accept frames for IDs 10..19 (auto-ACK with that ID)
link.sendNowAs(12, 1, HC12_MT_DATA, data, len);    // send as ID 12
```
Real devices don't call these; with no range set, behaviour is unchanged.

## Metrics

```cpp
link.rxOk();        // Received OK
link.rxCrcErr();    // CRC errors
link.rxDrop();      // Buffer overflows
link.rxDup();       // Duplicates
link.txOk();        // ACK-confirmed sends
link.txSent();      // Total frames sent
link.txRetry();     // Retries
link.txStaleDrop(); // Purged stale TX entries
link.txRelayed();   // Relayed frames
```

## Scaling Guide

| Nodes | `MAX_MONITOR_NODES` | `DUP_HISTORY_SIZE` | Dynamic Step |
|-------|--------------------|--------------------|-------------|
| 16 | 16 | 16 | 20ms |
| 48 | 48 | 32 | 15ms |
| 96+ | 96 | 48 | 10ms |

## Examples

| Example | Shows |
|---|---|
| `BasicSendReceive` | Send with ACK, receive, auto-ACK |
| `NetworkMonitoring` | ONLINE/OFFLINE tracking, segmented status queries (raise `HC12LINK_MAX_MONITOR_NODES`) |
| `AdvancedFeatures` | TX callback, priority queue, metrics (raise `HC12LINK_TX_QUEUE_SIZE`) |
| `EncryptionRelay` | Encryption and relay over 3 nodes (needs `HC12LINK_RELAY 1`) |

## License

MIT — see [LICENSE](LICENSE).

## Author

Nikoloz Rukhadze
