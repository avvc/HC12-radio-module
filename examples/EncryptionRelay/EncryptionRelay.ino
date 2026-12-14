// EncryptionRelay.ino — HC12Link v4.0 Encryption & Relay Example
//
// Demonstrates:
//   - XOR encryption (HC12LINK_ENCRYPTION=1)
//   - Route relay / mesh forwarding (HC12LINK_RELAY=1)
//   - Relay callback for logging forwarded frames
//
// Network topology:
//   Node 1 ←→ Node 2 (relay) ←→ Node 3
//   Node 1 cannot directly reach Node 3.
//   Node 2 relays frames between them.
//
// All three nodes share the same encryption key.
//
// Flash this sketch on all three boards with different MY_ID values.
//
// IMPORTANT: set these in src/HC12Link.h (or as global build flags), NOT
// with #define in this sketch. The Arduino IDE compiles HC12Link.cpp
// separately, so a #define here would give the sketch and the library two
// different class layouts (One Definition Rule violation, link error).
//   #define HC12LINK_ENCRYPTION 1   (default in HC12Link.h)
//   #define HC12LINK_RELAY 1        (default is 0 - change it in HC12Link.h)

#include <SoftwareSerial.h>
#include <HC12Link.h>

#if !HC12LINK_ENCRYPTION || !HC12LINK_RELAY
#error "EncryptionRelay: set HC12LINK_ENCRYPTION 1 and HC12LINK_RELAY 1 in src/HC12Link.h"
#endif

// --- Change per board ---
#define MY_ID  2    // 1=endpoint A, 2=relay node, 3=endpoint B

SoftwareSerial hc12(2, 3);
HC12Link link(hc12, MY_ID);

// Shared encryption key — must be identical on all nodes
const uint8_t ENC_KEY[] = { 0xCA, 0xFE, 0xBA, 0xBE, 0xDE, 0xAD };
const uint8_t ENC_KEY_LEN = sizeof(ENC_KEY);

uint32_t lastSendMs = 0;

// --- Relay callback: log forwarded frames ---
void onRelay(const HC12Frame& fr) {
  Serial.print(F("[RELAY] Forwarding: sender=#"));
  Serial.print(fr.sender);
  Serial.print(F(" → target=#"));
  Serial.print(fr.target);
  Serial.print(F(" seq="));
  Serial.print(fr.seq);
  Serial.print(F(" len="));
  Serial.println(fr.len);
}

void setup() {
  Serial.begin(115200);
  hc12.begin(9600);
  link.seedRandom(analogRead(A0) ^ micros());

  // Core config
  link.setAutoAck(true);
  link.setAckTimeoutMs(300);
  link.setMaxRetry(2);
  link.setTxQuietMs(10);

  // Encryption — all nodes must use the same key
  link.setEncryptionKey(ENC_KEY, ENC_KEY_LEN);
  Serial.println(F("[ENC] Encryption enabled"));

  // Relay — only Node 2 needs routes, but all nodes need the macro
  // so they can decrypt relayed frames correctly
#if MY_ID == 2
  // Node 2 is the relay: forward frames between Node 1 and Node 3
  link.addRelayRoute(1, 1);   // Frames addressed to Node 1 → send to Node 1
  link.addRelayRoute(3, 3);   // Frames addressed to Node 3 → send to Node 3
  link.setRelayCallback(onRelay);
  Serial.println(F("[RELAY] Relay node: routes 1↔3"));
#endif

  Serial.print(F("[BOOT] HC12Link EncryptionRelay — ID="));
  Serial.println(MY_ID);
}

void loop() {
  link.poll();

  // --- Endpoint A (Node 1): send to Node 3 every 5 seconds ---
#if MY_ID == 1
  if (!link.busy() && (millis() - lastSendMs) >= 5000) {
    uint8_t msg[] = "Hi Node3!";
    if (link.startSendWithAck(3, HC12_MT_DATA, msg, 9)) {
      Serial.println(F("[TX] Sent encrypted 'Hi Node3!' via relay"));
      lastSendMs = millis();
    }
  }
  HC12TxStatus st = link.getTxStatus();
  if (st == HC12_TX_OK)   Serial.println(F("[TX] ACK from Node 3!"));
  if (st == HC12_TX_FAIL) Serial.println(F("[TX] FAIL — Node 3 unreachable"));
#endif

  // --- Endpoint B (Node 3): send reply to Node 1 ---
#if MY_ID == 3
  // Reply handled in RX section below
#endif

  // --- All nodes: print received frames ---
  if (link.available()) {
    HC12Frame fr;
    link.read(fr);
    Serial.print(F("[RX] From #")); Serial.print(fr.sender);
    Serial.print(F(": \""));
    for (uint8_t i = 0; i < fr.len; i++) Serial.write(fr.payload[i]);
    Serial.println(F("\""));

    // Node 3 sends reply back to Node 1
#if MY_ID == 3
    if (fr.sender == 1) {
      uint8_t reply[] = "Hello Node1!";
      link.sendNow(1, HC12_MT_DATA, reply, 12);
      Serial.println(F("[TX] Reply sent to Node 1"));
    }
#endif
  }
}
