// NetworkMonitoring.ino — HC12Link v4.0 Network Monitoring Example
//
// Demonstrates:
//   - Base station setup with 48-node monitoring
//     (set HC12LINK_MAX_MONITOR_NODES 48 in src/HC12Link.h; default is 2)
//   - Automatic ONLINE/OFFLINE detection
//   - Periodic STATUS_QUERY (broadcast)
//   - Segmented STATUS_QUERY (query specific node ranges)
//   - getOnlineCount() / isDeviceOnline() usage
//   - Metrics reporting (rxOk, txRetry, txStaleDrop, etc.)
//
// Hardware:
//   - Arduino Nano/Uno as base station (ID=250)
//   - HC-12 module on pins D2(RX), D3(TX)
//   - Serial monitor at 115200 baud
//
// Serial commands:
//   "S"     — Print full status (all nodes ONLINE/OFFLINE)
//   "M"     — Print metrics (RX/TX counters)
//   "Q"     — Manual broadcast STATUS_QUERY
//   "R1:16" — Segmented query: only nodes 1-16 respond
//   "R17:32"— Segmented query: only nodes 17-32 respond

#include <SoftwareSerial.h>
#include <HC12Link.h>

// --- Configuration ---
#define BASE_ID           250       // Base station ID (must not overlap with nodes)
#define NODE_COUNT        48        // Total nodes in network (1..48)
#define MONITOR_INTERVAL  20000     // STATUS_QUERY every 20 seconds
#define OFFLINE_TIMEOUT   45000     // Node considered offline after 45s silence
#define METRICS_INTERVAL  30000     // Print metrics every 30 seconds

SoftwareSerial hc12(2, 3);         // RX=D2, TX=D3
HC12Link link(hc12, BASE_ID);

// --- State ---
bool prevOnline[NODE_COUNT + 1] = { false };  // Index 0 unused, nodes 1..48
uint32_t lastMetricsMs = 0;

// --- Print all node statuses ---
void printFullStatus() {
  Serial.println(F("=== Network Status ==="));
  Serial.print(F("Online: "));
  Serial.print(link.getOnlineCount());
  Serial.print(F(" / "));
  Serial.println(link.getTotalDevices());

  for (uint8_t id = 1; id <= NODE_COUNT; id++) {
    bool on = link.isDeviceOnline(id);
    Serial.print(F("  Node #"));
    if (id < 10) Serial.print(' ');   // Alignment
    Serial.print(id);
    Serial.print(F(": "));
    Serial.println(on ? F("ONLINE") : F("offline"));
  }
  Serial.println(F("======================"));
}

// --- Print metrics ---
void printMetrics() {
  Serial.println(F("=== Metrics ==="));
  Serial.print(F("  RX OK:       ")); Serial.println(link.rxOk());
  Serial.print(F("  RX CRC Err:  ")); Serial.println(link.rxCrcErr());
  Serial.print(F("  RX Dropped:  ")); Serial.println(link.rxDrop());
  Serial.print(F("  RX Dup:      ")); Serial.println(link.rxDup());
  Serial.print(F("  TX OK:       ")); Serial.println(link.txOk());
  Serial.print(F("  TX Sent:     ")); Serial.println(link.txSent());
  Serial.print(F("  TX Retry:    ")); Serial.println(link.txRetry());
  Serial.print(F("  TX Stale:    ")); Serial.println(link.txStaleDrop());
  Serial.print(F("  TX Relayed:  ")); Serial.println(link.txRelayed());
  Serial.println(F("================"));
}

// --- Parse "R<from>:<to>" command ---
bool parseRangeCommand(const char* cmd, uint8_t& from, uint8_t& to) {
  if (cmd[0] != 'R' && cmd[0] != 'r') return false;
  const char* colon = strchr(cmd + 1, ':');
  if (!colon) return false;
  from = (uint8_t)atoi(cmd + 1);
  to   = (uint8_t)atoi(colon + 1);
  return (from >= 1 && to >= from && to <= 254);
}

// --- Serial command handler ---
void handleSerialCommand() {
  static char buf[16];
  static uint8_t bufLen = 0;

  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r' || c == '\n') {
      if (bufLen > 0) {
        buf[bufLen] = '\0';

        if (buf[0] == 'S' || buf[0] == 's') {
          printFullStatus();
        }
        else if (buf[0] == 'M' || buf[0] == 'm') {
          printMetrics();
        }
        else if (buf[0] == 'Q' || buf[0] == 'q') {
          Serial.println(F("Sending broadcast STATUS_QUERY..."));
          link.startStatusQuery();
        }
        else {
          uint8_t from, to;
          if (parseRangeCommand(buf, from, to)) {
            Serial.print(F("Segmented query: nodes "));
            Serial.print(from); Serial.print(F("-")); Serial.println(to);
            link.sendStatusQueryRange(from, to);
          } else {
            Serial.println(F("Commands: S=status, M=metrics, Q=query, R<from>:<to>=range"));
          }
        }
        bufLen = 0;
      }
    } else {
      if (bufLen < sizeof(buf) - 1) buf[bufLen++] = c;
    }
  }
}

void setup() {
  Serial.begin(115200);
  hc12.begin(9600);

  // Seed RNG from floating analog pin
  link.seedRandom(analogRead(A0) ^ micros());

  // Core config
  link.setAutoAck(true);
  link.setAckTimeoutMs(300);
  link.setMaxRetry(2);
  link.setTxQuietMs(10);

  // Network monitoring config
  link.setNetworkMonitoring(true);
  link.setDeviceCount(NODE_COUNT);
  link.setMonitoringInterval(MONITOR_INTERVAL);
  link.setOfflineTimeout(OFFLINE_TIMEOUT);

  // Kick off first STATUS_QUERY immediately
  link.startStatusQuery();

  Serial.println(F("=== HC12Link Base Station ==="));
  Serial.print(F("ID: ")); Serial.println(BASE_ID);
  Serial.print(F("Monitoring: ")); Serial.print(NODE_COUNT); Serial.println(F(" nodes"));
  Serial.println(F("Commands: S=status, M=metrics, Q=query, R<from>:<to>=range"));
}

void loop() {
  link.poll();

  // --- Detect ONLINE/OFFLINE changes ---
  for (uint8_t id = 1; id <= NODE_COUNT; id++) {
    bool on = link.isDeviceOnline(id);
    if (on != prevOnline[id]) {
      prevOnline[id] = on;
      Serial.print(F("[NET] Node #")); Serial.print(id);
      Serial.println(on ? F(" → ONLINE") : F(" → OFFLINE"));
    }
  }

  // --- Process incoming data frames (if any node sends data to base) ---
  if (link.available()) {
    HC12Frame fr;
    link.read(fr);
    Serial.print(F("[RX] From #")); Serial.print(fr.sender);
    Serial.print(F(" type=0x")); Serial.print(fr.type, HEX);
    Serial.print(F(" len=")); Serial.print(fr.len);
    Serial.print(F(" data="));
    for (uint8_t i = 0; i < fr.len; i++) {
      if (fr.payload[i] >= 0x20 && fr.payload[i] <= 0x7E)
        Serial.write(fr.payload[i]);
      else {
        Serial.print(F("[0x")); Serial.print(fr.payload[i], HEX); Serial.print(']');
      }
    }
    Serial.println();
  }

  // --- Periodic metrics ---
  if ((millis() - lastMetricsMs) >= METRICS_INTERVAL) {
    lastMetricsMs = millis();
    Serial.print(F("[INFO] Online: "));
    Serial.print(link.getOnlineCount());
    Serial.print('/');
    Serial.print(link.getTotalDevices());
    Serial.print(F("  rxOk=")); Serial.print(link.rxOk());
    Serial.print(F("  txRetry=")); Serial.println(link.txRetry());
  }

  // --- Serial commands ---
  handleSerialCommand();
}
