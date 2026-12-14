// BasicSendReceive.ino — HC12Link v4.0 minimal example
//
// Node A (ID=1): Sends "Hello" to Node B every 3 seconds with ACK.
// Node B (ID=2): Receives, auto-ACKs, and prints to Serial.
//
// Change MY_ID to 1 or 2 for each board.

#include <SoftwareSerial.h>
#include <HC12Link.h>

#define MY_ID  1
#define PEER   2

SoftwareSerial hc12(2, 3);
HC12Link link(hc12, MY_ID);

uint32_t lastSendMs = 0;

void setup() {
  Serial.begin(115200);
  hc12.begin(9600);
  link.seedRandom(analogRead(A0) ^ micros());
  link.setAutoAck(true);
  link.setAckTimeoutMs(300);
  link.setMaxRetry(2);
  link.setTxQuietMs(10);
  Serial.print(F("HC12Link v4.0 — ID="));
  Serial.println(MY_ID);
}

void loop() {
  link.poll();

#if MY_ID == 1
  if (!link.busy() && (millis() - lastSendMs) >= 3000) {
    uint8_t msg[] = "Hello";
    if (link.startSendWithAck(PEER, HC12_MT_DATA, msg, 5)) {
      Serial.println(F("Sent, waiting ACK..."));
      lastSendMs = millis();
    }
  }
  HC12TxStatus st = link.getTxStatus();
  if (st == HC12_TX_OK)   Serial.println(F("ACK OK"));
  if (st == HC12_TX_FAIL) Serial.println(F("ACK FAIL"));
#endif

  if (link.available()) {
    HC12Frame fr;
    link.read(fr);
    Serial.print(F("From #")); Serial.print(fr.sender);
    Serial.print(F(": "));
    for (uint8_t i=0; i<fr.len; i++) Serial.write(fr.payload[i]);
    Serial.println();
  }
}
