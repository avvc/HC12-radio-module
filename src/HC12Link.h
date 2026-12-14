// HC12Link.h — Reliable communication library for HC-12 wireless modules
// Author: Nikoloz Rukhadze
// Version: 4.0.0
// License: MIT
//
// Features:
//   - HDLC-style 0x7E/0x7D framing with byte-stuffing
//   - CRC16 (Modbus) or optional CRC32 integrity check
//   - ACK/Retry with exponential backoff and adaptive congestion
//   - Priority TX queue with age-based purge
//   - ACK coalescing queue with per-poll burst limit
//   - Quiet-Channel (RX + TX airtime aware)
//   - Network device monitoring (ONLINE/OFFLINE)
//   - Time-window duplicate detection (seq rollover safe)
//   - RX inbox ring buffer, sendNow deferred queue
//   - Route relay / mesh forwarding (optional)
//   - Optional XOR encryption
//   - TX fairness scheduler
//   - Segmented STATUS_QUERY, dynamic step scaling
//
// Backward Compatibility:
//   All public v3.x method signatures preserved.
//   New features are opt-in via compile-time macros.
//
// Changelog (v4.0.0):
//   - FIX: cancel() now clears sendNow deferred queue
//   - FIX: ACK coalescing compares target+seq+type (not just target+seq)
//   - FIX: Explicit _seq=1 in constructor (cleaner init)
//   - FIX: processAckQueue() burst limit (max 2 per poll, prevents TX starvation)
//   - FIX: sendNow deferred queue age timeout (prevents starvation)
//   - FIX: Dynamic step scaling for STATUS_REPLY (large networks)
//   - ADD: Route relay / mesh forwarding (HC12LINK_RELAY)
//   - ADD: XOR encryption (HC12LINK_ENCRYPTION)
//   - ADD: CRC32 option (HC12LINK_USE_CRC32)
//   - ADD: TX fairness scheduler (HC12LINK_TX_FAIRNESS)

#pragma once
#include <Arduino.h>

// ======================================================================
// Compile-time Configuration
// ======================================================================

#ifndef HC12LINK_MAX_PAYLOAD
#define HC12LINK_MAX_PAYLOAD  32
#endif

#ifndef HC12LINK_RAW_MAX
#define HC12LINK_RAW_MAX      (6 + HC12LINK_MAX_PAYLOAD + 4)  // +4 covers both CRC16 and CRC32
#endif

// ⚠ RAM-ტუნინგი HX711_Scales_Mega_08082026 პროექტისთვის (Arduino Mega, 8KB SRAM):
// ეს 5 default მნიშვნელობა შემცირებულია upstream v4.0.0-ის ორიგინალიდან
// (48/32/4/4/4-დან), რადგან ეს პროექტი queue/monitoring ფუნქციებს არ იყენებს
// (მხოლოდ sendNow()/poll()/read() fire-and-forget). აქ (და არა project-ის
// config header-ში #define override-ით) იცვლება განზრახ — override სხვა
// ფაილიდან One Definition Rule-ს დაარღვევდა, რადგან HC12Link.cpp თავად ამ
// მნიშვნელობებს ვერ დაინახავდა და default ზომით აიკომპილირებოდა, პროექტის
// სხვა ფაილები კი override-ით — ორი შეუთავსებელი ბინარული class layout.
// თუ სხვა პროექტში გინდა ამ ბიბლიოთეკის ხელახლა გამოყენება მეტი
// queue/monitoring რესურსით, უბრალოდ დააბრუნე upstream default-ები აქ.
#ifndef HC12LINK_MAX_MONITOR_NODES
#define HC12LINK_MAX_MONITOR_NODES 2   // upstream default: 48 (setNetworkMonitoring() არ გვაქვს გამოძახებული)
#endif

#ifndef HC12LINK_DUP_HISTORY_SIZE
#define HC12LINK_DUP_HISTORY_SIZE 4    // upstream default: 32 (დუბლიკატების დეტექცია აქტიურად არ გვჭირდება)
#endif

#ifndef HC12LINK_DUP_TTL_MS
#define HC12LINK_DUP_TTL_MS  10000
#endif

#ifndef HC12LINK_TX_QUEUE_SIZE
#define HC12LINK_TX_QUEUE_SIZE 1       // upstream default: 4 (startSendWithAck/priority queue არ გვაქვს)
#endif

#ifndef HC12LINK_INBOX_SIZE
#define HC12LINK_INBOX_SIZE 2          // upstream default: 4 (ერთდროულად ≤1 ჩარჩოს ვამუშავებთ)
#endif

#ifndef HC12LINK_ACK_QUEUE_SIZE
#define HC12LINK_ACK_QUEUE_SIZE 2      // upstream default: 4 (autoAck-ისთვის საკმარისია)
#endif

#ifndef HC12LINK_USE_FLUSH
#define HC12LINK_USE_FLUSH 0
#endif

#ifndef HC12LINK_TX_QUEUE_TTL_MS
#define HC12LINK_TX_QUEUE_TTL_MS 5000
#endif

// sendNow() deferred queue (0=immediate, 1=queued with quiet-channel)
#ifndef HC12LINK_SENDNOW_DEFERRED
#define HC12LINK_SENDNOW_DEFERRED 0
#endif

#ifndef HC12LINK_SENDNOW_QUEUE_SIZE
#define HC12LINK_SENDNOW_QUEUE_SIZE 4
#endif

// v4: sendNow deferred entry max age (ms). 0=no limit.
#ifndef HC12LINK_SENDNOW_TTL_MS
#define HC12LINK_SENDNOW_TTL_MS 3000
#endif

// Priority TX queue (0=single FIFO, 1=2-level priority)
#ifndef HC12LINK_TX_PRIORITY
#define HC12LINK_TX_PRIORITY 0
#endif

// Adaptive congestion backoff (0=disabled, 1=enabled)
#ifndef HC12LINK_ADAPTIVE_CONGESTION
#define HC12LINK_ADAPTIVE_CONGESTION 1
#endif

#ifndef HC12LINK_CONGESTION_MAX_QUIET_MS
#define HC12LINK_CONGESTION_MAX_QUIET_MS 50
#endif

// v4: Max ACKs sent per single poll() call (prevents TX starvation)
#ifndef HC12LINK_ACK_BURST_LIMIT
#define HC12LINK_ACK_BURST_LIMIT 2
#endif

// v4: CRC32 instead of CRC16 (0=CRC16, 1=CRC32)
// CRC32 adds 2 extra bytes per frame but stronger error detection
#ifndef HC12LINK_USE_CRC32
#define HC12LINK_USE_CRC32 0
#endif

// v4: Route relay / mesh forwarding (0=disabled, 1=enabled)
// When enabled, frames not addressed to this node can be relayed
// if target is in the relay table.
#ifndef HC12LINK_RELAY
#define HC12LINK_RELAY 0
#endif

#ifndef HC12LINK_RELAY_TABLE_SIZE
#define HC12LINK_RELAY_TABLE_SIZE 8
#endif

// v4: XOR encryption (0=disabled, 1=enabled)
// Simple but effective against casual sniffing. Set key at runtime.
// [FIX 2026-08-17]: default flipped 0->1 -- HC-12 packets previously had zero
// authentication/encryption (CRC16 only, no secret), meaning any HC-12
// transceiver on the same channel could inject frames that would be treated
// as legitimate (e.g. typed as keyboard input by the Leonardo master, or
// accepted as scale weight data). This must stay defined at the library
// level (not overridden per-sketch via a project config header included
// only by some translation units) -- HC12Link.cpp's own compilation unit
// would otherwise see a different value than callers, causing an ODR
// mismatch in the class layout (same class documented pitfall as
// HC12LINK_INBOX_SIZE in HX711ScaleUserConfig.h). Both paired sketches
// (HX711_Scales_Mega_08082026 and HC12_Base_Leonardo_B0) must call
// setEncryptionKey() with the SAME key at startup for the link to work.
#ifndef HC12LINK_ENCRYPTION
#define HC12LINK_ENCRYPTION 1
#endif

// v4: TX fairness scheduler (0=disabled, 1=enabled)
// Limits consecutive sends to same target, ensuring all targets get airtime
#ifndef HC12LINK_TX_FAIRNESS
#define HC12LINK_TX_FAIRNESS 0
#endif

#ifndef HC12LINK_FAIRNESS_MAX_CONSECUTIVE
#define HC12LINK_FAIRNESS_MAX_CONSECUTIVE 3
#endif

// v4: Dynamic step scaling for STATUS_REPLY
// 0 = fixed stepMs, 1 = auto-scale based on _deviceCount
#ifndef HC12LINK_DYNAMIC_STEP
#define HC12LINK_DYNAMIC_STEP 1
#endif

// ======================================================================
// Protocol constants
// ======================================================================

constexpr uint8_t HC12_FLAG = 0x7E;
constexpr uint8_t HC12_ESC  = 0x7D;
constexpr uint8_t HC12_VER  = 0x01;

enum HC12MsgType : uint8_t {
  HC12_MT_DATA         = 0x01,
  HC12_MT_ACK          = 0x02,
  HC12_MT_PING         = 0x10,
  HC12_MT_PONG         = 0x11,
  HC12_MT_STATUS_QUERY = 0x12,
  HC12_MT_STATUS_REPLY = 0x13
};

struct HC12Frame {
  uint8_t  ver    = HC12_VER;
  uint8_t  sender = 0;
  uint8_t  target = 0;
  uint8_t  type   = 0;
  uint8_t  seq    = 0;
  uint8_t  len    = 0;
  uint8_t  payload[HC12LINK_MAX_PAYLOAD];
  uint16_t crc    = 0;
};

enum HC12TxStatus : uint8_t {
  HC12_TX_IDLE = 0,
  HC12_TX_WAIT,
  HC12_TX_OK,
  HC12_TX_FAIL
};

typedef void (*HC12TxDoneCallback)(HC12TxStatus status, uint8_t target, uint8_t seq);

// v4: Relay callback — called when a frame needs forwarding
typedef void (*HC12RelayCallback)(const HC12Frame& fr);

// ======================================================================
// HC12Link class
// ======================================================================

class HC12Link {
public:
  HC12Link(Stream& io, uint8_t myId);

  // --- Configuration ---
  void setAckTimeoutMs(uint16_t ms)     { _ackTimeout = ms; }
  void setMaxRetry(uint8_t n)           { _maxRetry = n; }
  void setJitterMs(uint8_t jmin, uint8_t jmax) { _jMin=jmin; _jMax=jmax; }
  void setAutoAck(bool on)              { _autoAck = on; }
  void setTxQuietMs(uint16_t ms)        { _txQuiet = ms; }
  void seedRandom(uint32_t s)           { randomSeed(s); }
  void setTxDoneCallback(HC12TxDoneCallback cb) { _txDoneCb = cb; }
  void setStatusReplyStepMs(uint8_t ms) { _statusReplyStepMs = ms; }
  void setRxFrameTimeoutMs(uint16_t ms) { _rxFrameTimeoutMs = ms; }
  void setDupTtlMs(uint16_t ms)         { _dupTtlMs = ms; }

  // [NEW 2026-10-29, რადიოს გეგმა V1 - მხოლოდ სატესტოდ]: ერთი კვანძი რამდენიმე
  // ID-ად - ვირტუალური სასწორის (HC12_Virtual_Scale_Mega_B0) sketch-ისთვის, რომ ერთი HC-12-ით
  // 10 სასწორის ოფლაინ რეჟიმი (წონის რიგრიგობითი გამოკითხვა) შემოწმდეს.
  // setTestIdRange(lo, hi)-ის შემდეგ კვანძი იღებს ჩარჩოს, რომლის მიმღებია
  // _myId ან lo..hi, და auto-ACK-ს იმ ID-ით აბრუნებს, რომელსაც მიმართეს;
  // sendNowAs()-ით პასუხი სასურველი გამგზავნის ID-ით იგზავნება.
  // ნამდვილი მოწყობილობები (სასწორი, Leonardo, დონგლი) ამას არ იძახებენ -
  // იქ _testIdHi == 0 და ქცევა უცვლელია. ჩასართავი დროშა განზრახ არ აქვს:
  // ფუნქცია ყოველთვის კომპილირდება, რომ ტესტები ცვლილების გარეშე გაეშვას.
  // ზღვარი: ერთი კვანძი ორ ჩარჩოს ერთდროულად ვერ გადასცემს - კოლიზიის
  // ტესტებს ორი ფიზიკური კვანძი სჭირდება.
  void setTestIdRange(uint8_t lo, uint8_t hi) { _testIdLo = lo; _testIdHi = (hi >= lo) ? hi : 0; }
  bool sendNowAs(uint8_t sender, uint8_t target, uint8_t type,
                 const uint8_t* data, uint8_t len);

#if HC12LINK_ENCRYPTION
  /// Set XOR encryption key. Key is cycled over payload bytes.
  /// Pass nullptr or len=0 to disable.
  void setEncryptionKey(const uint8_t* key, uint8_t keyLen);
#endif

#if HC12LINK_RELAY
  /// Register a relay route: frames for targetId are forwarded via nextHopId
  bool addRelayRoute(uint8_t targetId, uint8_t nextHopId);
  void clearRelayRoutes();
  void setRelayCallback(HC12RelayCallback cb) { _relayCb = cb; }
#endif

  // --- Core API ---
  void poll();
  bool available() const { return _inboxCount > 0; }
  bool read(HC12Frame& out);

  bool startSendWithAck(uint8_t target, uint8_t type,
                        const uint8_t* data, uint8_t len);
  bool startSendWithAckPriority(uint8_t target, uint8_t type,
                                const uint8_t* data, uint8_t len);
  bool sendNow(uint8_t target, uint8_t type,
               const uint8_t* data, uint8_t len);

  uint8_t nextSeq();
  HC12TxStatus getTxStatus() const { return _txStat; }
  bool busy() const { return _hasPending; }
  void cancel();

  bool    txQueueFull()  const { return _txqCount >= HC12LINK_TX_QUEUE_SIZE; }
  uint8_t txQueueCount() const { return _txqCount; }

  // --- Metrics ---
  uint32_t rxOk()        const { return _rxOk; }
  uint32_t rxCrcErr()    const { return _rxBad; }
  uint32_t rxDrop()      const { return _rxDrop; }
  uint32_t rxDup()       const { return _rxDup; }
  uint32_t txOk()        const { return _txOk; }
  uint32_t txSent()      const { return _txSent; }
  uint32_t txRetry()     const { return _txRetry; }
  uint32_t txStaleDrop() const { return _txStaleDrop; }
  uint32_t txRelayed()   const { return _txRelayed; }

  uint8_t myId() const { return _myId; }

  // --- Network Monitoring ---
  void setNetworkMonitoring(bool enable);
  void setDeviceCount(uint8_t count);
  void setMonitoringInterval(uint32_t intervalMs) { _monitoringInterval=intervalMs; }
  void setOfflineTimeout(uint32_t timeoutMs)      { _offlineTimeout=timeoutMs; }
  bool    isDeviceOnline(uint8_t deviceId) const;
  uint8_t getOnlineCount()  const { return _onlineCount; }
  uint8_t getTotalDevices() const { return _deviceCount; }
  void startStatusQuery();
  void sendStatusQueryRange(uint8_t fromId, uint8_t toId);

private:
  Stream&       _io;
  const uint8_t _myId;

  // [NEW 2026-10-29, V1 - სატესტო]: დამატებითი ID-ების დიაპაზონი (0 = გამორთულია)
  uint8_t _testIdLo=0, _testIdHi=0;
  bool isMine(uint8_t id) const {
    return id == _myId || (_testIdHi != 0 && id >= _testIdLo && id <= _testIdHi);
  }

  // RX state machine
  bool     _inFrame=false, _esc=false;
  uint8_t  _raw[HC12LINK_RAW_MAX];
  uint8_t  _rawLen=0;
  uint32_t _lastRxMs=0, _lastByteMs=0, _lastTxMs=0;

  // RX inbox ring buffer
  HC12Frame _inbox[HC12LINK_INBOX_SIZE];
  uint8_t   _inboxHead=0, _inboxTail=0, _inboxCount=0;

  // TX active slot
  HC12Frame    _pending{};
  bool         _hasPending=false;
  HC12TxStatus _txStat=HC12_TX_IDLE;
  uint8_t      _retry=0;
  uint32_t     _deadline=0, _earliestSend=0;

  // TX queue
  struct TxQEntry { HC12Frame frame; uint32_t enqueuedAt; };
  TxQEntry _txQueue[HC12LINK_TX_QUEUE_SIZE];
  uint8_t  _txqHead=0, _txqTail=0, _txqCount=0;
  bool txqEnqueue(const HC12Frame& fr);
  bool txqEnqueueFront(const HC12Frame& fr);
  bool txqDequeue(HC12Frame& fr);
  void txPromoteNext();
  void txqPurgeStale();

  // ACK outbound queue
  struct AckQEntry { HC12Frame frame; uint32_t due; };
  AckQEntry _ackQueue[HC12LINK_ACK_QUEUE_SIZE];
  uint8_t   _ackqHead=0, _ackqTail=0, _ackqCount=0;
  void ackqEnqueue(const HC12Frame& ack, uint32_t due);
  void processAckQueue();

  // sendNow deferred queue
#if HC12LINK_SENDNOW_DEFERRED
  struct SnqEntry { HC12Frame frame; uint32_t enqueuedAt; };
  SnqEntry _sendNowQueue[HC12LINK_SENDNOW_QUEUE_SIZE];
  uint8_t  _snqHead=0, _snqTail=0, _snqCount=0;
  bool snqEnqueue(const HC12Frame& fr);
  void processSendNowQueue();
#endif

  // Config
  uint16_t _ackTimeout=300;
  uint8_t  _maxRetry=2;
  uint8_t  _jMin=2, _jMax=8;
  bool     _autoAck=true;
  uint16_t _txQuiet=0;
  uint8_t  _seq=1;
  uint8_t  _statusReplyStepMs=15;
  uint16_t _rxFrameTimeoutMs=200;
  uint16_t _dupTtlMs=HC12LINK_DUP_TTL_MS;

  HC12TxDoneCallback _txDoneCb=nullptr;

  // Adaptive congestion
  uint8_t  _recentRetryCount=0;
  uint32_t _recentRetryWindowStart=0;

  // Metrics
  uint32_t _rxOk=0, _rxBad=0, _rxDrop=0, _rxDup=0;
  uint32_t _txOk=0, _txSent=0, _txRetry=0, _txStaleDrop=0, _txRelayed=0;

  // TX fairness
#if HC12LINK_TX_FAIRNESS
  uint8_t  _lastTxTarget=0;
  uint8_t  _consecutiveToSame=0;
#endif

  // Duplicate detection
  struct DupEntry { uint8_t sender; uint8_t seq; uint32_t timestamp; };
  DupEntry _dupHistory[HC12LINK_DUP_HISTORY_SIZE];
  uint8_t  _dupIdx=0;

  // Encryption
#if HC12LINK_ENCRYPTION
  uint8_t _encKey[16];
  uint8_t _encKeyLen=0;
  void xorCrypt(uint8_t* data, uint8_t len) const;
#endif

  // Relay
#if HC12LINK_RELAY
  struct RelayEntry { uint8_t target; uint8_t nextHop; };
  RelayEntry _relayTable[HC12LINK_RELAY_TABLE_SIZE];
  uint8_t    _relayCount=0;
  HC12RelayCallback _relayCb=nullptr;
  bool tryRelay(const HC12Frame& fr);
#endif

  // Network monitoring
  bool     _networkMonitoring=false;
  uint8_t  _deviceCount=0;
  uint32_t _monitoringInterval=20000, _offlineTimeout=45000, _lastQueryMs=0;
  bool     _deviceStatus[HC12LINK_MAX_MONITOR_NODES]   = {false};
  uint32_t _deviceLastSeen[HC12LINK_MAX_MONITOR_NODES] = {0};
  uint8_t  _onlineCount=0;
  void noteAlive(uint8_t deviceId, uint32_t now);
  bool     _hasPendingStatusReply=false;
  uint8_t  _statusReplyTarget=0;
  uint32_t _statusReplyDue=0;
  void updateOfflineStates();
  void scheduleStatusReply(uint8_t requesterId);

  // Internal
  // [FIX 2026-09-15, FIRMWARE AUDIT H7]: `seed` პარამეტრი (default 0xFFFF,
  // ძველი ქცევის იდენტური) საშუალებას იძლევა CRC16 "keyed" გავხადოთ --
  // ჩვეულებრივი CRC16 არ არის keyed MAC (ვინც არ უნდა იცოდეს key,
  // შეუძლია ვალიდური checksum-ის გამოთვლა ნებისმიერი მისი მიერ
  // შერჩეული ბაიტებისთვის). `keyedCrcSeed()`-ით წარმოებული seed-ის
  // გამოყენებით, attacker-ს, რომელსაც encryption key არ აქვს, ვეღარ
  // შეუძლია ზუსტად გამოიცნოს, რა checksum-ს ელოდება რეალური მიმღები --
  // მსუბუქი გამკაცრება, არა სრული keyed MAC (HMAC), მაგრამ ნულოვანი
  // დამატებითი ბაიტი/CPU-ხარჯი და უკუთავსებადი ნებისმიერ სხვა
  // ჰიპოთეტურ გამომძახებელთან (default seed-ით).
  static uint16_t crc16(const uint8_t* data, uint8_t len, uint16_t seed = 0xFFFF);
#if HC12LINK_USE_CRC32
  static uint32_t crc32(const uint8_t* data, uint8_t len);
#endif
  static uint8_t packRaw(const HC12Frame& fr, uint8_t* out, uint8_t max, uint16_t crcSeed = 0xFFFF);
#if HC12LINK_ENCRYPTION
  // [FIX 2026-09-15, FIRMWARE AUDIT H7]: encryption key-იდან წარმოებული
  // CRC16 საწყისი მნიშვნელობა (seed) -- იხ. crc16()-ის კომენტარი ზემოთ.
  // key-ის არარსებობისას (_encKeyLen==0) აბრუნებს ჩვეულებრივ 0xFFFF-ს,
  // ანუ ქცევა უცვლელია, თუ ვინმემ encryption საერთოდ არ ჩართო.
  uint16_t keyedCrcSeed() const;
#endif
  void sendEscaped(const uint8_t* raw, uint8_t n);
  void sendFrame(const HC12Frame& fr);
  void rxByte(uint8_t b);
  void rxCheckFrameTimeout();
  bool tryAssemble(HC12Frame& out);
  void handleRx(const HC12Frame& fr);
  void scheduleAutoAck(const HC12Frame& fr);
  bool isDuplicate(uint8_t sender, uint8_t seq);
  void recordReceived(uint8_t sender, uint8_t seq);
  void txEngine();
  void notifyTxDone(HC12TxStatus status);
  static uint16_t rndBetween(uint8_t a, uint8_t b);
  bool isChannelQuiet(uint32_t now) const;
  uint16_t effectiveQuietMs() const;
  uint8_t computeStepMs() const;  // v4: dynamic step
  void sendStatusQuery();
  void processStatusReply(const HC12Frame& fr);
  void sendStatusReply(uint8_t requesterId);
  void inboxPush(const HC12Frame& fr);
};
