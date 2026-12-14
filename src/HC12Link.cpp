// HC12Link.cpp — Implementation for HC12Link v4.0.0
// Author: Nikoloz Rukhadze
// See HC12Link.h for full changelog and configuration.

#include "HC12Link.h"

#define INC32(x) do{ if ((x) != 0xFFFFFFFFUL) (x)++; }while(0)

// ======================================================================
// Constructor
// ======================================================================

HC12Link::HC12Link(Stream& io, uint8_t myId) : _io(io), _myId(myId) {
  _inFrame=false; _esc=false; _rawLen=0;
  _rxOk=0; _rxBad=0; _rxDrop=0; _rxDup=0;
  _txOk=0; _txSent=0; _txRetry=0; _txStaleDrop=0; _txRelayed=0;
  _inboxHead=0; _inboxTail=0; _inboxCount=0;
  _hasPending=false; _txStat=HC12_TX_IDLE;
  _lastRxMs=0; _lastByteMs=0; _lastTxMs=0;
  _txDoneCb=nullptr;
  _txqHead=0; _txqTail=0; _txqCount=0;
  _ackqHead=0; _ackqTail=0; _ackqCount=0;
  _recentRetryCount=0; _recentRetryWindowStart=0;
  _seq = 1;  // v4: explicit init, no conditional

#if HC12LINK_SENDNOW_DEFERRED
  _snqHead=0; _snqTail=0; _snqCount=0;
#endif
#if HC12LINK_TX_FAIRNESS
  _lastTxTarget=0; _consecutiveToSame=0;
#endif
#if HC12LINK_ENCRYPTION
  _encKeyLen=0; memset(_encKey, 0, sizeof(_encKey));
#endif
#if HC12LINK_RELAY
  _relayCount=0; _relayCb=nullptr;
#endif

  _networkMonitoring=false; _deviceCount=0;
  _monitoringInterval=20000; _offlineTimeout=45000; _lastQueryMs=0;
  for (uint8_t i=0; i<HC12LINK_MAX_MONITOR_NODES; i++) {
    _deviceStatus[i]=false; _deviceLastSeen[i]=0;
  }
  _onlineCount=0;
  _hasPendingStatusReply=false; _statusReplyTarget=0; _statusReplyDue=0;
  for (uint8_t i=0; i<HC12LINK_DUP_HISTORY_SIZE; i++) {
    _dupHistory[i].sender=0; _dupHistory[i].seq=0; _dupHistory[i].timestamp=0;
  }
  _dupIdx=0;
}

// ======================================================================
// Network Monitoring (public)
// ======================================================================

void HC12Link::setNetworkMonitoring(bool enable) {
  _networkMonitoring = enable;
  if (_networkMonitoring) {
    _lastQueryMs=0; _onlineCount=0;
    for (uint8_t i=0; i<HC12LINK_MAX_MONITOR_NODES; i++) {
      _deviceStatus[i]=false; _deviceLastSeen[i]=0;
    }
  }
}

void HC12Link::setDeviceCount(uint8_t count) {
  _deviceCount = (count<=HC12LINK_MAX_MONITOR_NODES) ? count : HC12LINK_MAX_MONITOR_NODES;
}

bool HC12Link::isDeviceOnline(uint8_t deviceId) const {
  if (!_networkMonitoring || deviceId==0 || deviceId>_deviceCount
      || deviceId>HC12LINK_MAX_MONITOR_NODES) return false;
  return _deviceStatus[deviceId-1];
}

// ======================================================================
// CRC
// ======================================================================

uint16_t HC12Link::crc16(const uint8_t* data, uint8_t len, uint16_t seed) {
  uint16_t crc = seed;
  for (uint8_t i=0; i<len; i++) {
    crc ^= data[i];
    for (uint8_t b=0; b<8; b++) {
      if (crc & 1) { crc >>= 1; crc ^= 0xA001; }
      else crc >>= 1;
    }
  }
  return crc;
}

#if HC12LINK_USE_CRC32
uint32_t HC12Link::crc32(const uint8_t* data, uint8_t len) {
  uint32_t crc = 0xFFFFFFFFUL;
  for (uint8_t i=0; i<len; i++) {
    crc ^= data[i];
    for (uint8_t b=0; b<8; b++) {
      if (crc & 1) { crc >>= 1; crc ^= 0xEDB88320UL; }
      else crc >>= 1;
    }
  }
  return ~crc;
}
#endif

// ======================================================================
// Encryption
// ======================================================================

#if HC12LINK_ENCRYPTION
void HC12Link::setEncryptionKey(const uint8_t* key, uint8_t keyLen) {
  _encKeyLen = (keyLen > 16) ? 16 : keyLen;
  if (key && _encKeyLen > 0) memcpy(_encKey, key, _encKeyLen);
  else _encKeyLen = 0;
}

void HC12Link::xorCrypt(uint8_t* data, uint8_t len) const {
  if (_encKeyLen == 0) return;
  for (uint8_t i=0; i<len; i++) data[i] ^= _encKey[i % _encKeyLen];
}

// [FIX 2026-09-15, FIRMWARE AUDIT H7]: მარტივი, იაფი key-mixing -- key-ის
// ბაიტების XOR-folding 0xFFFF-ის დეფოლტ CRC seed-ში. არა კრიპტოგრაფიულად
// ძლიერი (არ არის HMAC), მაგრამ საკმარისი იმისთვის, რომ attacker-მა
// key-ის ცოდნის გარეშე ვეღარ გამოთვალოს ის ზუსტი CRC16, რასაც რეალური
// მიმღები ელოდება.
uint16_t HC12Link::keyedCrcSeed() const {
  if (_encKeyLen == 0) return 0xFFFF;
  uint16_t seed = 0xFFFF;
  for (uint8_t i=0; i<_encKeyLen; i++) {
    seed ^= ((uint16_t)_encKey[i]) << ((i & 1) ? 8 : 0);
  }
  return seed;
}
#endif

// ======================================================================
// Relay
// ======================================================================

#if HC12LINK_RELAY
bool HC12Link::addRelayRoute(uint8_t targetId, uint8_t nextHopId) {
  if (_relayCount >= HC12LINK_RELAY_TABLE_SIZE) return false;
  _relayTable[_relayCount].target = targetId;
  _relayTable[_relayCount].nextHop = nextHopId;
  _relayCount++;
  return true;
}

void HC12Link::clearRelayRoutes() { _relayCount = 0; }

bool HC12Link::tryRelay(const HC12Frame& fr) {
  // Don't relay broadcast or frames addressed to us
  if (fr.target == 0 || fr.target == _myId) return false;
  for (uint8_t i=0; i<_relayCount; i++) {
    if (_relayTable[i].target == fr.target) {
      // Forward: rewrite target to next hop, keep original sender
      HC12Frame relay = fr;
      relay.target = _relayTable[i].nextHop;
      // Notify callback before forwarding
      if (_relayCb) _relayCb(fr);
      sendFrame(relay);
      INC32(_txRelayed);
      return true;
    }
  }
  return false;
}
#endif

// ======================================================================
// Frame Packing / Escaping / Sending
// ======================================================================

uint8_t HC12Link::packRaw(const HC12Frame& fr, uint8_t* out, uint8_t max, uint16_t crcSeed) {
#if HC12LINK_USE_CRC32
  const uint8_t need = 6 + fr.len + 4;  // 4 bytes CRC32
#else
  const uint8_t need = 6 + fr.len + 2;  // 2 bytes CRC16
#endif
  if (need > max) return 0;
  uint8_t p = 0;
  out[p++]=fr.ver; out[p++]=fr.sender; out[p++]=fr.target;
  out[p++]=fr.type; out[p++]=fr.seq; out[p++]=fr.len;
  for (uint8_t i=0; i<fr.len; i++) out[p++] = fr.payload[i];

#if HC12LINK_USE_CRC32
  uint32_t c = crc32(out, p);
  out[p++]=(uint8_t)(c & 0xFF);
  out[p++]=(uint8_t)((c>>8) & 0xFF);
  out[p++]=(uint8_t)((c>>16) & 0xFF);
  out[p++]=(uint8_t)((c>>24) & 0xFF);
#else
  uint16_t c = crc16(out, p, crcSeed);
  out[p++]=(uint8_t)(c & 0xFF);
  out[p++]=(uint8_t)(c >> 8);
#endif
  return p;
}

static inline void writeEscapedByte(Stream& io, uint8_t b) {
  if (b==HC12_FLAG || b==HC12_ESC) { io.write(HC12_ESC); io.write((uint8_t)(b^0x20)); }
  else io.write(b);
}

void HC12Link::sendEscaped(const uint8_t* raw, uint8_t n) {
  _io.write(HC12_FLAG);
  for (uint8_t i=0; i<n; i++) writeEscapedByte(_io, raw[i]);
  _io.write(HC12_FLAG);
}

void HC12Link::sendFrame(const HC12Frame& fr) {
#if HC12LINK_ENCRYPTION
  // Encrypt payload copy (don't modify original)
  HC12Frame encrypted = fr;
  xorCrypt(encrypted.payload, encrypted.len);
  uint8_t raw[HC12LINK_RAW_MAX + 2];  // extra room for CRC32
  // [FIX 2026-09-15, FIRMWARE AUDIT H7]: keyed CRC seed -- იხ. keyedCrcSeed()-ის კომენტარი.
  const uint8_t n = packRaw(encrypted, raw, sizeof(raw), keyedCrcSeed());
#else
  uint8_t raw[HC12LINK_RAW_MAX + 2];
  const uint8_t n = packRaw(fr, raw, sizeof(raw));
#endif
  if (!n) return;
  sendEscaped(raw, n);
#if HC12LINK_USE_FLUSH
  _io.flush();
#endif
  _lastTxMs = millis();
  INC32(_txSent);
}

// ======================================================================
// Helpers
// ======================================================================

uint8_t HC12Link::nextSeq() { _seq++; if (_seq==0) _seq=1; return _seq; }

uint16_t HC12Link::rndBetween(uint8_t a, uint8_t b) {
  if (b<=a) return a;
  return (uint16_t)(a + (random() % (uint16_t)(b-a+1)));
}

uint16_t HC12Link::effectiveQuietMs() const {
#if HC12LINK_ADAPTIVE_CONGESTION
  if (_recentRetryCount >= 4) {
    uint16_t scaled = _txQuiet + (_recentRetryCount * 5);
    return (scaled > HC12LINK_CONGESTION_MAX_QUIET_MS)
           ? HC12LINK_CONGESTION_MAX_QUIET_MS : scaled;
  }
#endif
  return _txQuiet;
}

bool HC12Link::isChannelQuiet(uint32_t now) const {
  const uint16_t q = effectiveQuietMs();
  if (!q) return true;
  const uint32_t last = (_lastRxMs > _lastTxMs) ? _lastRxMs : _lastTxMs;
  return (int32_t)(now - (last + q)) >= 0;
}

// v4: Dynamic step scaling — smaller step for small networks, larger for big
uint8_t HC12Link::computeStepMs() const {
#if HC12LINK_DYNAMIC_STEP
  if (_deviceCount <= 16) return 20;
  if (_deviceCount <= 48) return 15;
  return 10;  // >48 nodes: tighter slots, faster cycle
#else
  return _statusReplyStepMs;
#endif
}

// ======================================================================
// sendNow
// ======================================================================

bool HC12Link::sendNow(uint8_t target, uint8_t type, const uint8_t* data, uint8_t len) {
  if (len > HC12LINK_MAX_PAYLOAD) return false;
  HC12Frame fr{};
  fr.sender=_myId; fr.target=target; fr.type=type; fr.seq=nextSeq(); fr.len=len;
  for (uint8_t i=0; i<len; i++) fr.payload[i] = data[i];
#if HC12LINK_SENDNOW_DEFERRED
  return snqEnqueue(fr);
#else
  sendFrame(fr);
  return true;
#endif
}

// [NEW 2026-10-29, V1 - სატესტო]: sendNow() სხვა (საკუთარი) გამგზავნის ID-ით.
// sender უნდა იყოს _myId ან setTestIdRange()-ის დიაპაზონში, თორემ უარი.
bool HC12Link::sendNowAs(uint8_t sender, uint8_t target, uint8_t type, const uint8_t* data, uint8_t len) {
  if (len > HC12LINK_MAX_PAYLOAD || !isMine(sender)) return false;
  HC12Frame fr{};
  fr.sender=sender; fr.target=target; fr.type=type; fr.seq=nextSeq(); fr.len=len;
  for (uint8_t i=0; i<len; i++) fr.payload[i] = data[i];
#if HC12LINK_SENDNOW_DEFERRED
  return snqEnqueue(fr);
#else
  sendFrame(fr);
  return true;
#endif
}

#if HC12LINK_SENDNOW_DEFERRED
bool HC12Link::snqEnqueue(const HC12Frame& fr) {
  if (_snqCount >= HC12LINK_SENDNOW_QUEUE_SIZE) return false;
  _sendNowQueue[_snqHead].frame = fr;
  _sendNowQueue[_snqHead].enqueuedAt = millis();
  _snqHead = (_snqHead+1) % HC12LINK_SENDNOW_QUEUE_SIZE;
  _snqCount++;
  return true;
}

void HC12Link::processSendNowQueue() {
  if (_snqCount == 0) return;
  const uint32_t now = millis();

  // v4: Purge stale entries first
#if HC12LINK_SENDNOW_TTL_MS > 0
  while (_snqCount > 0) {
    if ((uint32_t)(now - _sendNowQueue[_snqTail].enqueuedAt) >= HC12LINK_SENDNOW_TTL_MS) {
      _snqTail = (_snqTail+1) % HC12LINK_SENDNOW_QUEUE_SIZE;
      _snqCount--;
    } else break;
  }
#endif

  if (_snqCount == 0) return;
  if (!isChannelQuiet(now)) return;
  // Send one per poll cycle
  sendFrame(_sendNowQueue[_snqTail].frame);
  _snqTail = (_snqTail+1) % HC12LINK_SENDNOW_QUEUE_SIZE;
  _snqCount--;
}
#endif

// ======================================================================
// TX Queue
// ======================================================================

bool HC12Link::txqEnqueue(const HC12Frame& fr) {
  if (_txqCount >= HC12LINK_TX_QUEUE_SIZE) return false;
  _txQueue[_txqHead].frame = fr;
  _txQueue[_txqHead].enqueuedAt = millis();
  _txqHead = (_txqHead+1) % HC12LINK_TX_QUEUE_SIZE;
  _txqCount++;
  return true;
}

bool HC12Link::txqEnqueueFront(const HC12Frame& fr) {
  if (_txqCount >= HC12LINK_TX_QUEUE_SIZE) return false;
  _txqTail = (_txqTail + HC12LINK_TX_QUEUE_SIZE - 1) % HC12LINK_TX_QUEUE_SIZE;
  _txQueue[_txqTail].frame = fr;
  _txQueue[_txqTail].enqueuedAt = millis();
  _txqCount++;
  return true;
}

bool HC12Link::txqDequeue(HC12Frame& fr) {
  if (_txqCount==0) return false;
  fr = _txQueue[_txqTail].frame;
  _txqTail = (_txqTail+1) % HC12LINK_TX_QUEUE_SIZE;
  _txqCount--;
  return true;
}

void HC12Link::txqPurgeStale() {
#if HC12LINK_TX_QUEUE_TTL_MS > 0
  const uint32_t now = millis();
  while (_txqCount > 0) {
    if ((uint32_t)(now - _txQueue[_txqTail].enqueuedAt) >= HC12LINK_TX_QUEUE_TTL_MS) {
      _txqTail = (_txqTail+1) % HC12LINK_TX_QUEUE_SIZE;
      _txqCount--;
      INC32(_txStaleDrop);
    } else break;
  }
#endif
}

void HC12Link::txPromoteNext() {
  if (_hasPending) return;
  txqPurgeStale();

#if HC12LINK_TX_FAIRNESS
  // Fairness: if we've sent too many consecutive frames to the same target,
  // skip to next different target in queue
  if (_txqCount > 1 && _consecutiveToSame >= HC12LINK_FAIRNESS_MAX_CONSECUTIVE) {
    // Look for a different target
    for (uint8_t i=0; i<_txqCount; i++) {
      uint8_t idx = (_txqTail + i) % HC12LINK_TX_QUEUE_SIZE;
      if (_txQueue[idx].frame.target != _lastTxTarget) {
        // Swap to front
        if (i > 0) {
          TxQEntry tmp = _txQueue[idx];
          _txQueue[idx] = _txQueue[_txqTail];
          _txQueue[_txqTail] = tmp;
        }
        _consecutiveToSame = 0;
        break;
      }
    }
  }
#endif

  HC12Frame next{};
  if (!txqDequeue(next)) return;
  _pending = next; _retry=0; _txStat=HC12_TX_WAIT; _hasPending=true;
  _earliestSend = millis() + rndBetween(_jMin, _jMax);
  _deadline = 0;

#if HC12LINK_TX_FAIRNESS
  if (next.target == _lastTxTarget) _consecutiveToSame++;
  else { _lastTxTarget = next.target; _consecutiveToSame = 1; }
#endif
}

// ======================================================================
// startSendWithAck
// ======================================================================

bool HC12Link::startSendWithAck(uint8_t target, uint8_t type,
                                const uint8_t* data, uint8_t len) {
  if (len > HC12LINK_MAX_PAYLOAD) return false;
  HC12Frame fr{};
  fr.sender=_myId; fr.target=target; fr.type=type; fr.seq=nextSeq(); fr.len=len;
  for (uint8_t i=0; i<len; i++) fr.payload[i] = data[i];

  if (!_hasPending) {
    _pending=fr; _retry=0; _txStat=HC12_TX_WAIT; _hasPending=true;
    _earliestSend = millis() + rndBetween(_jMin, _jMax); _deadline=0;
#if HC12LINK_TX_FAIRNESS
    _lastTxTarget=target; _consecutiveToSame=1;
#endif
    return true;
  }
  return txqEnqueue(fr);
}

bool HC12Link::startSendWithAckPriority(uint8_t target, uint8_t type,
                                        const uint8_t* data, uint8_t len) {
  if (len > HC12LINK_MAX_PAYLOAD) return false;
  HC12Frame fr{};
  fr.sender=_myId; fr.target=target; fr.type=type; fr.seq=nextSeq(); fr.len=len;
  for (uint8_t i=0; i<len; i++) fr.payload[i] = data[i];

  if (!_hasPending) {
    _pending=fr; _retry=0; _txStat=HC12_TX_WAIT; _hasPending=true;
    _earliestSend = millis() + rndBetween(_jMin, _jMax); _deadline=0;
    return true;
  }
#if HC12LINK_TX_PRIORITY
  return txqEnqueueFront(fr);
#else
  return txqEnqueue(fr);
#endif
}

// v4: cancel() clears ALL queues
void HC12Link::cancel() {
  if (_hasPending) {
    _hasPending=false; _txStat=HC12_TX_FAIL;
    notifyTxDone(HC12_TX_FAIL);
  }
  _txqHead=0; _txqTail=0; _txqCount=0;
  _ackqHead=0; _ackqTail=0; _ackqCount=0;
#if HC12LINK_SENDNOW_DEFERRED
  _snqHead=0; _snqTail=0; _snqCount=0;
#endif
}

// ======================================================================
// ACK Queue — with coalescing and burst limit
// ======================================================================

void HC12Link::ackqEnqueue(const HC12Frame& ack, uint32_t due) {
  // v4: Coalescing checks target + seq + type (not just target+seq)
  for (uint8_t i=0; i<_ackqCount; i++) {
    uint8_t idx = (_ackqTail + i) % HC12LINK_ACK_QUEUE_SIZE;
    if (_ackQueue[idx].frame.target == ack.target &&
        _ackQueue[idx].frame.seq    == ack.seq &&
        _ackQueue[idx].frame.type   == ack.type) {
      return;  // Already queued — coalesce
    }
  }
  if (_ackqCount >= HC12LINK_ACK_QUEUE_SIZE) {
    _ackqTail = (_ackqTail+1) % HC12LINK_ACK_QUEUE_SIZE;
    _ackqCount--;
  }
  _ackQueue[_ackqHead].frame = ack;
  _ackQueue[_ackqHead].due = due;
  _ackqHead = (_ackqHead+1) % HC12LINK_ACK_QUEUE_SIZE;
  _ackqCount++;
}

// v4: Burst-limited — max HC12LINK_ACK_BURST_LIMIT per poll
void HC12Link::processAckQueue() {
  if (_ackqCount == 0) return;
  const uint32_t now = millis();
  uint8_t sent = 0;
  while (_ackqCount > 0 && sent < HC12LINK_ACK_BURST_LIMIT) {
    AckQEntry& entry = _ackQueue[_ackqTail];
    if ((int32_t)(now - entry.due) >= 0) {
      sendFrame(entry.frame);
      _ackqTail = (_ackqTail+1) % HC12LINK_ACK_QUEUE_SIZE;
      _ackqCount--;
      sent++;
    } else break;
  }
}

// ======================================================================
// Duplicate Detection
// ======================================================================

bool HC12Link::isDuplicate(uint8_t sender, uint8_t seq) {
  const uint32_t now = millis();
  for (uint8_t i=0; i<HC12LINK_DUP_HISTORY_SIZE; i++) {
    if (_dupHistory[i].sender==sender && _dupHistory[i].seq==seq
        && _dupHistory[i].timestamp!=0) {
      if ((uint32_t)(now - _dupHistory[i].timestamp) < _dupTtlMs) return true;
      _dupHistory[i].timestamp = 0;
    }
  }
  return false;
}

void HC12Link::recordReceived(uint8_t sender, uint8_t seq) {
  _dupHistory[_dupIdx] = { sender, seq, millis() };
  _dupIdx = (_dupIdx+1) % HC12LINK_DUP_HISTORY_SIZE;
}

// ======================================================================
// Callbacks / Inbox
// ======================================================================

void HC12Link::notifyTxDone(HC12TxStatus status) {
  if (_txDoneCb) _txDoneCb(status, _pending.target, _pending.seq);
}

void HC12Link::inboxPush(const HC12Frame& fr) {
  if (_inboxCount >= HC12LINK_INBOX_SIZE) {
    _inboxTail = (_inboxTail+1) % HC12LINK_INBOX_SIZE;
    _inboxCount--; INC32(_rxDrop);
  }
  _inbox[_inboxHead] = fr;
  _inboxHead = (_inboxHead+1) % HC12LINK_INBOX_SIZE;
  _inboxCount++;
}

// ======================================================================
// poll()
// ======================================================================

void HC12Link::poll() {
  while (_io.available()) rxByte((uint8_t)_io.read());
  rxCheckFrameTimeout();
  processAckQueue();

  if (_hasPendingStatusReply) {
    const uint32_t now = millis();
    if ((int32_t)(now - _statusReplyDue) >= 0 && !_hasPending) {
      if (isChannelQuiet(now)) {
        sendStatusReply(_statusReplyTarget);
        _hasPendingStatusReply = false;
      }
    }
  }

  txEngine();
  if (!_hasPending && _txqCount > 0) txPromoteNext();

#if HC12LINK_SENDNOW_DEFERRED
  processSendNowQueue();
#endif

#if HC12LINK_ADAPTIVE_CONGESTION
  {
    const uint32_t now = millis();
    if ((uint32_t)(now - _recentRetryWindowStart) >= 2000) {
      _recentRetryCount = (_recentRetryCount > 2) ? (_recentRetryCount - 2) : 0;
      _recentRetryWindowStart = now;
    }
  }
#endif

  if (_networkMonitoring && _deviceCount > 0) {
    uint32_t now = millis();
    if (_lastQueryMs==0 || (uint32_t)(now - _lastQueryMs) >= _monitoringInterval) {
      sendStatusQuery(); _lastQueryMs = now;
    }
    updateOfflineStates();
  }
}

// ======================================================================
// RX
// ======================================================================

bool HC12Link::read(HC12Frame& out) {
  if (_inboxCount==0) return false;
  out = _inbox[_inboxTail];
  _inboxTail = (_inboxTail+1) % HC12LINK_INBOX_SIZE;
  _inboxCount--;
  return true;
}

void HC12Link::rxByte(uint8_t b) {
  _lastByteMs = millis();
  if (b==HC12_FLAG) {
    if (_inFrame && _rawLen>0) {
      HC12Frame out{};
      if (tryAssemble(out)) handleRx(out);
    }
    _inFrame=true; _esc=false; _rawLen=0;
    return;
  }
  if (!_inFrame) return;
  if (_esc) { b^=0x20; _esc=false; }
  else if (b==HC12_ESC) { _esc=true; return; }
  if (_rawLen < sizeof(_raw)) _raw[_rawLen++]=b;
  else { _inFrame=false; _esc=false; _rawLen=0; INC32(_rxDrop); }
}

void HC12Link::rxCheckFrameTimeout() {
  if (_inFrame && _lastByteMs!=0) {
    if ((uint32_t)(millis() - _lastByteMs) > _rxFrameTimeoutMs) {
      _inFrame=false; _esc=false; _rawLen=0;
    }
  }
}

bool HC12Link::tryAssemble(HC12Frame& out) {
#if HC12LINK_USE_CRC32
  if (_rawLen < 10) { _inFrame=false; _esc=false; _rawLen=0; return false; }
  const uint8_t bodyLen = _rawLen - 4;
  const uint32_t got = (uint32_t)_raw[bodyLen]
                     | ((uint32_t)_raw[bodyLen+1]<<8)
                     | ((uint32_t)_raw[bodyLen+2]<<16)
                     | ((uint32_t)_raw[bodyLen+3]<<24);
  const uint32_t calc = crc32(_raw, bodyLen);
#else
  if (_rawLen < 8) { _inFrame=false; _esc=false; _rawLen=0; return false; }
  const uint8_t bodyLen = _rawLen - 2;
  const uint16_t got  = (uint16_t)_raw[bodyLen] | ((uint16_t)_raw[bodyLen+1]<<8);
  // [FIX 2026-09-15, FIRMWARE AUDIT H7]: keyed CRC seed -- must match sendFrame()'s.
#if HC12LINK_ENCRYPTION
  const uint16_t calc = crc16(_raw, bodyLen, keyedCrcSeed());
#else
  const uint16_t calc = crc16(_raw, bodyLen);
#endif
#endif
  _inFrame=false; _esc=false; _rawLen=0;
  if (got != calc) { INC32(_rxBad); return false; }

  uint8_t p=0;
  out.ver=_raw[p++]; out.sender=_raw[p++]; out.target=_raw[p++];
  out.type=_raw[p++]; out.seq=_raw[p++]; out.len=_raw[p++];
  if (out.ver!=HC12_VER)              { INC32(_rxDrop); return false; }
  if (out.len>HC12LINK_MAX_PAYLOAD)   { INC32(_rxDrop); return false; }
  if ((uint16_t)(6+out.len)!=bodyLen) { INC32(_rxDrop); return false; }
  for (uint8_t i=0; i<out.len; i++) out.payload[i]=_raw[p++];
  out.crc = (uint16_t)(got & 0xFFFF);

#if HC12LINK_ENCRYPTION
  // Decrypt payload in place
  xorCrypt(out.payload, out.len);
#endif
  return true;
}

// ======================================================================
// handleRx
// ======================================================================

void HC12Link::handleRx(const HC12Frame& fr) {
  _lastRxMs = millis();

  // 1) ACK match
  if (_hasPending && fr.type==HC12_MT_ACK && fr.target==_myId
      && fr.sender==_pending.target && fr.seq==_pending.seq) {
    _txStat=HC12_TX_OK; _hasPending=false;
    INC32(_txOk); notifyTxDone(HC12_TX_OK);
    return;
  }

  // 2) STATUS_REPLY (master)
  if (_networkMonitoring && fr.type==HC12_MT_STATUS_REPLY) {
    processStatusReply(fr); return;
  }

  // 3) STATUS_QUERY (node) — backward compatible range filtering
  if (_networkMonitoring && fr.type==HC12_MT_STATUS_QUERY
      && (fr.target==0 || fr.target==_myId)) {
    if (fr.len==2) {
      if (_myId < fr.payload[0] || _myId > fr.payload[1]) return;
    }
    scheduleStatusReply(fr.sender); return;
  }

  // 4) noteAlive
  if (_networkMonitoring && fr.sender>=1 && fr.sender<=_deviceCount)
    noteAlive(fr.sender, millis());

  // 5) Address filter ([V1 2026-10-29]: isMine() - _myId ან სატესტო დიაპაზონი)
  if (!(isMine(fr.target) || fr.target==0)) {
#if HC12LINK_RELAY
    tryRelay(fr);
#endif
    return;
  }

  // 6) Auto-ACK
  if (_autoAck && fr.type!=HC12_MT_ACK && isMine(fr.target))
    scheduleAutoAck(fr);

  // 7) Duplicate detection
  if (fr.type!=HC12_MT_ACK) {
    if (isDuplicate(fr.sender, fr.seq)) { INC32(_rxDup); return; }
    recordReceived(fr.sender, fr.seq);
  }

  // 8) Inbox
  if (fr.type==HC12_MT_ACK) return;
  inboxPush(fr); INC32(_rxOk);
}

// ======================================================================
// Scheduled Auto-ACK
// ======================================================================

void HC12Link::scheduleAutoAck(const HC12Frame& fr) {
  if (fr.type==HC12_MT_STATUS_REPLY || fr.type==HC12_MT_STATUS_QUERY) return;
  if (fr.target==0) return;
  HC12Frame ack{};
  // [V1 2026-10-29]: ACK იმ ID-ით, რომელსაც მიმართეს (ნამდვილ მოწყობილობაზე = _myId)
  ack.sender=fr.target; ack.target=fr.sender;
  ack.type=HC12_MT_ACK; ack.seq=fr.seq; ack.len=0;
  ackqEnqueue(ack, millis() + rndBetween(2, 8));
}

// ======================================================================
// TX Engine
// ======================================================================

void HC12Link::txEngine() {
  if (!_hasPending) return;
  const uint32_t now = millis();

  if (_deadline==0) {
    if ((int32_t)(now - _earliestSend) < 0) return;
    if (_retry==0) { if (!isChannelQuiet(now)) return; }
    else {
      const uint16_t q = effectiveQuietMs();
      if (q && (int32_t)(now - (_lastRxMs + q)) < 0) return;
    }
    sendFrame(_pending);
    uint16_t eff = _ackTimeout;
    if (_retry>0) { uint8_t s=_retry; if(s>2)s=2; eff=_ackTimeout<<s; }
    _deadline = now + eff;
    return;
  }

  if (_txStat==HC12_TX_WAIT && (int32_t)(now - _deadline) >= 0) {
    if (_retry < _maxRetry) {
      _retry++; INC32(_txRetry);
#if HC12LINK_ADAPTIVE_CONGESTION
      if (_recentRetryCount < 255) _recentRetryCount++;
#endif
      const uint16_t j = rndBetween(_jMin, _jMax) * ((uint16_t)_retry + 1);
      _earliestSend = now + j; _deadline = 0;
    } else {
      _txStat=HC12_TX_FAIL; _hasPending=false;
      notifyTxDone(HC12_TX_FAIL);
    }
  }
}

// ======================================================================
// Network Monitoring
// ======================================================================

void HC12Link::startStatusQuery() {
  if (!_networkMonitoring || _deviceCount==0) return;
  sendStatusQuery(); _lastQueryMs=millis();
}

void HC12Link::sendStatusQuery() {
  HC12Frame q{}; q.sender=_myId; q.target=0;
  q.type=HC12_MT_STATUS_QUERY; q.seq=nextSeq(); q.len=0;
  sendFrame(q);
}

void HC12Link::sendStatusQueryRange(uint8_t fromId, uint8_t toId) {
  if (!_networkMonitoring) return;
  HC12Frame q{}; q.sender=_myId; q.target=0;
  q.type=HC12_MT_STATUS_QUERY; q.seq=nextSeq();
  q.len=2; q.payload[0]=fromId; q.payload[1]=toId;
  sendFrame(q);
}

void HC12Link::processStatusReply(const HC12Frame& fr) {
  if (!_networkMonitoring || fr.type!=HC12_MT_STATUS_REPLY) return;
  if (fr.sender<1 || fr.sender>_deviceCount || fr.sender>HC12LINK_MAX_MONITOR_NODES) return;
  noteAlive(fr.sender, millis());
}

void HC12Link::sendStatusReply(uint8_t requesterId) {
  HC12Frame r{}; r.sender=_myId; r.target=requesterId;
  r.type=HC12_MT_STATUS_REPLY; r.seq=nextSeq();
  r.len=1; r.payload[0]=1;
  sendFrame(r);
}

// v4: Dynamic step scaling + epoch salt
void HC12Link::scheduleStatusReply(uint8_t requesterId) {
  if (requesterId==_myId || _hasPendingStatusReply) return;
  const uint32_t now = millis();
  const uint8_t step = computeStepMs();
  const uint8_t epochSalt = (uint8_t)(now & 0x0F);
  const uint16_t offset = 5 + (uint16_t)(_myId-1)*step
                         + rndBetween(0, step-1) + epochSalt;
  _statusReplyTarget=requesterId;
  _statusReplyDue=now+offset;
  _hasPendingStatusReply=true;
}

void HC12Link::updateOfflineStates() {
  if (!_networkMonitoring || _deviceCount==0 || _offlineTimeout==0) return;
  const uint32_t now = millis();
  const uint8_t m = (_deviceCount<=HC12LINK_MAX_MONITOR_NODES)
                    ? _deviceCount : HC12LINK_MAX_MONITOR_NODES;
  for (uint8_t id=1; id<=m; id++) {
    uint8_t idx=id-1;
    if (_deviceStatus[idx] && _deviceLastSeen[idx]!=0
        && (uint32_t)(now-_deviceLastSeen[idx])>_offlineTimeout) {
      _deviceStatus[idx]=false;
      if (_onlineCount>0) _onlineCount--;
    }
  }
}

void HC12Link::noteAlive(uint8_t deviceId, uint32_t now) {
  if (!_networkMonitoring || deviceId==0 || deviceId>_deviceCount
      || deviceId>HC12LINK_MAX_MONITOR_NODES) return;
  uint8_t idx=deviceId-1;
  if (!_deviceStatus[idx]) {
    _deviceStatus[idx]=true;
    if (_onlineCount<_deviceCount) _onlineCount++;
  }
  _deviceLastSeen[idx]=now;
}
