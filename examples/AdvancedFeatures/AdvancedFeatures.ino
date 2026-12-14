// AdvancedFeatures.ino — HC12Link v4.0 Advanced Features Example
//
// Demonstrates:
//   - setTxDoneCallback() — async TX result notification
//   - startSendWithAckPriority() — high-priority sends
//   - sendNow() — fire-and-forget (no ACK)
//   - cancel() — abort pending TX and clear all queues
//   - busy() / txQueueFull() / txQueueCount() — queue inspection
//   - All configuration setters
//   - Full metrics readout
//   - Burst send scenario (fills TX queue)
//     (set HC12LINK_TX_QUEUE_SIZE 4 in src/HC12Link.h; default is 1)
//
// Hardware:
//   - Two Arduino boards with HC-12 modules
//   - Board A: ID=1 (sender, demonstrates all features)
//   - Board B: ID=2 (receiver, auto-ACKs)
//   - Serial monitor at 115200 baud
//
// Serial commands on Board A:
//   "1" — Send normal DATA with ACK
//   "2" — Send priority DATA with ACK
//   "3" — Send fire-and-forget (no ACK)
//   "4" — Burst send: fill TX queue with 4 messages
//   "5" — Cancel all pending TX
//   "6" — Print queue status
//   "7" — Print full metrics
//   "8" — Print current configuration

#include <SoftwareSerial.h>
#include <HC12Link.h>

#define MY_ID  1
#define PEER   2

SoftwareSerial hc12(2, 3);
HC12Link link(hc12, MY_ID);

uint8_t msgCounter = 0;

// ======================================================================
// TX Done Callback — called automatically when ACK arrives or TX fails
// ======================================================================
void onTxDone(HC12TxStatus status, uint8_t target, uint8_t seq) {
  Serial.print(F("[CB] TX to #")); Serial.print(target);
  Serial.print(F(" seq=")); Serial.print(seq);
  Serial.print(F(" → "));
  switch (status) {
    case HC12_TX_OK:   Serial.println(F("OK (ACK received)")); break;
    case HC12_TX_FAIL: Serial.println(F("FAIL (no ACK after retries)")); break;
    default:           Serial.println(F("???")); break;
  }
}

// ======================================================================
// Print queue status
// ======================================================================
void printQueueStatus() {
  Serial.println(F("=== Queue Status ==="));
  Serial.print(F("  TX busy:       ")); Serial.println(link.busy() ? F("YES") : F("no"));
  Serial.print(F("  TX status:     "));
  switch (link.getTxStatus()) {
    case HC12_TX_IDLE: Serial.println(F("IDLE")); break;
    case HC12_TX_WAIT: Serial.println(F("WAITING for ACK")); break;
    case HC12_TX_OK:   Serial.println(F("OK")); break;
    case HC12_TX_FAIL: Serial.println(F("FAIL")); break;
  }
  Serial.print(F("  TX queue:      ")); Serial.print(link.txQueueCount());
  Serial.print(F(" / ")); Serial.println(HC12LINK_TX_QUEUE_SIZE);
  Serial.print(F("  TX queue full: ")); Serial.println(link.txQueueFull() ? F("YES") : F("no"));
  Serial.print(F("  RX available:  ")); Serial.println(link.available() ? F("YES") : F("no"));
  Serial.println(F("===================="));
}

// ======================================================================
// Print full metrics
// ======================================================================
void printMetrics() {
  Serial.println(F("=== Metrics ==="));
  Serial.print(F("  RX OK:         ")); Serial.println(link.rxOk());
  Serial.print(F("  RX CRC errors: ")); Serial.println(link.rxCrcErr());
  Serial.print(F("  RX dropped:    ")); Serial.println(link.rxDrop());
  Serial.print(F("  RX duplicates: ")); Serial.println(link.rxDup());
  Serial.print(F("  TX OK (ACKed): ")); Serial.println(link.txOk());
  Serial.print(F("  TX sent total: ")); Serial.println(link.txSent());
  Serial.print(F("  TX retries:    ")); Serial.println(link.txRetry());
  Serial.print(F("  TX stale drop: ")); Serial.println(link.txStaleDrop());
  Serial.print(F("  TX relayed:    ")); Serial.println(link.txRelayed());
  Serial.println(F("================"));
}

// ======================================================================
// Print current configuration
// ======================================================================
void printConfig() {
  Serial.println(F("=== Configuration ==="));
  Serial.print(F("  My ID:            ")); Serial.println(link.myId());
  Serial.print(F("  MAX_PAYLOAD:      ")); Serial.println(HC12LINK_MAX_PAYLOAD);
  Serial.print(F("  TX_QUEUE_SIZE:    ")); Serial.println(HC12LINK_TX_QUEUE_SIZE);
  Serial.print(F("  INBOX_SIZE:       ")); Serial.println(HC12LINK_INBOX_SIZE);
  Serial.print(F("  ACK_QUEUE_SIZE:   ")); Serial.println(HC12LINK_ACK_QUEUE_SIZE);
  Serial.print(F("  ACK_BURST_LIMIT:  ")); Serial.println(HC12LINK_ACK_BURST_LIMIT);
  Serial.print(F("  DUP_HISTORY:      ")); Serial.println(HC12LINK_DUP_HISTORY_SIZE);
  Serial.print(F("  DUP_TTL_MS:       ")); Serial.println(HC12LINK_DUP_TTL_MS);
  Serial.print(F("  TX_QUEUE_TTL_MS:  ")); Serial.println(HC12LINK_TX_QUEUE_TTL_MS);
  Serial.print(F("  USE_FLUSH:        ")); Serial.println(HC12LINK_USE_FLUSH);
  Serial.print(F("  USE_CRC32:        ")); Serial.println(HC12LINK_USE_CRC32);
  Serial.print(F("  ADAPTIVE_CONG:    ")); Serial.println(HC12LINK_ADAPTIVE_CONGESTION);
  Serial.print(F("  TX_PRIORITY:      ")); Serial.println(HC12LINK_TX_PRIORITY);
  Serial.print(F("  TX_FAIRNESS:      ")); Serial.println(HC12LINK_TX_FAIRNESS);
  Serial.print(F("  SENDNOW_DEFERRED: ")); Serial.println(HC12LINK_SENDNOW_DEFERRED);
  Serial.print(F("  RELAY:            ")); Serial.println(HC12LINK_RELAY);
  Serial.print(F("  ENCRYPTION:       ")); Serial.println(HC12LINK_ENCRYPTION);
  Serial.print(F("  DYNAMIC_STEP:     ")); Serial.println(HC12LINK_DYNAMIC_STEP);
  Serial.println(F("====================="));
}

// ======================================================================
// Build a test message with incrementing counter
// ======================================================================
uint8_t buildMessage(uint8_t* buf, uint8_t maxLen) {
  msgCounter++;
  // Format: "MSG:<counter>"
  buf[0] = 'M'; buf[1] = 'S'; buf[2] = 'G'; buf[3] = ':';
  uint8_t len = 4;
  // Simple number-to-ascii (0-255)
  if (msgCounter >= 100) buf[len++] = '0' + (msgCounter / 100);
  if (msgCounter >= 10)  buf[len++] = '0' + ((msgCounter / 10) % 10);
  buf[len++] = '0' + (msgCounter % 10);
  return len;
}

void setup() {
  Serial.begin(115200);
  hc12.begin(9600);

  // Seed RNG
  link.seedRandom(analogRead(A0) ^ micros());

  // --- Full configuration demo ---
  link.setAutoAck(true);              // Enable automatic ACK responses
  link.setAckTimeoutMs(300);          // Wait 300ms for ACK before retry
  link.setMaxRetry(2);                // Max 2 retries (3 total attempts)
  link.setTxQuietMs(10);              // 10ms quiet-channel after RX/TX
  link.setJitterMs(2, 8);             // Random backoff 2-8ms before send
  link.setRxFrameTimeoutMs(200);      // 200ms max gap between frame bytes
  link.setDupTtlMs(10000);            // Duplicate detection window: 10 seconds
  link.setStatusReplyStepMs(15);      // 15ms per-node STATUS_REPLY slot

  // Register TX done callback
  link.setTxDoneCallback(onTxDone);

  Serial.println(F("=== HC12Link Advanced Features Demo ==="));
  Serial.print(F("ID: ")); Serial.println(MY_ID);
  Serial.println(F("Commands:"));
  Serial.println(F("  1 = Normal send with ACK"));
  Serial.println(F("  2 = Priority send with ACK"));
  Serial.println(F("  3 = Fire-and-forget (sendNow)"));
  Serial.println(F("  4 = Burst: fill TX queue"));
  Serial.println(F("  5 = Cancel all pending"));
  Serial.println(F("  6 = Queue status"));
  Serial.println(F("  7 = Metrics"));
  Serial.println(F("  8 = Configuration"));
  Serial.println();
  printConfig();
}

void loop() {
  link.poll();

  // --- Handle serial commands ---
  if (Serial.available()) {
    char c = Serial.read();
    if (c == '\r' || c == '\n') return;

    switch (c) {
      case '1': {
        // Normal send with ACK
        uint8_t buf[8];
        uint8_t len = buildMessage(buf, sizeof(buf));
        bool ok = link.startSendWithAck(PEER, HC12_MT_DATA, buf, len);
        Serial.print(F("[TX] Normal send: "));
        for (uint8_t i=0; i<len; i++) Serial.write(buf[i]);
        Serial.println(ok ? F(" → queued") : F(" → QUEUE FULL"));
        break;
      }

      case '2': {
        // Priority send — goes to front of TX queue
        uint8_t buf[8];
        uint8_t len = buildMessage(buf, sizeof(buf));
        bool ok = link.startSendWithAckPriority(PEER, HC12_MT_DATA, buf, len);
        Serial.print(F("[TX] Priority send: "));
        for (uint8_t i=0; i<len; i++) Serial.write(buf[i]);
        Serial.println(ok ? F(" → queued (PRIORITY)") : F(" → QUEUE FULL"));
        break;
      }

      case '3': {
        // Fire-and-forget — no ACK expected
        uint8_t buf[8];
        uint8_t len = buildMessage(buf, sizeof(buf));
        bool ok = link.sendNow(PEER, HC12_MT_DATA, buf, len);
        Serial.print(F("[TX] sendNow: "));
        for (uint8_t i=0; i<len; i++) Serial.write(buf[i]);
        Serial.println(ok ? F(" → sent immediately") : F(" → FAILED"));
        break;
      }

      case '4': {
        // Burst send — fill the entire TX queue
        Serial.println(F("[TX] Burst: sending 5 messages..."));
        for (uint8_t i = 0; i < 5; i++) {
          uint8_t buf[8];
          uint8_t len = buildMessage(buf, sizeof(buf));
          bool ok = link.startSendWithAck(PEER, HC12_MT_DATA, buf, len);
          Serial.print(F("  #")); Serial.print(i + 1); Serial.print(F(": "));
          for (uint8_t j=0; j<len; j++) Serial.write(buf[j]);
          Serial.println(ok ? F(" → queued") : F(" → FULL (dropped)"));
        }
        Serial.print(F("  Queue count: ")); Serial.println(link.txQueueCount());
        break;
      }

      case '5': {
        // Cancel all pending TX
        Serial.println(F("[TX] Cancelling all pending..."));
        link.cancel();
        Serial.println(F("  Done. All queues cleared."));
        printQueueStatus();
        break;
      }

      case '6':
        printQueueStatus();
        break;

      case '7':
        printMetrics();
        break;

      case '8':
        printConfig();
        break;

      default:
        Serial.println(F("Unknown command. Press 1-8."));
        break;
    }
  }

  // --- Print received frames ---
  if (link.available()) {
    HC12Frame fr;
    link.read(fr);
    Serial.print(F("[RX] From #")); Serial.print(fr.sender);
    Serial.print(F(" seq=")); Serial.print(fr.seq);
    Serial.print(F(" type=0x")); Serial.print(fr.type, HEX);
    Serial.print(F(" → \""));
    for (uint8_t i = 0; i < fr.len; i++) Serial.write(fr.payload[i]);
    Serial.println(F("\""));
  }
}
