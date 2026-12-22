"""Caseys_Tundra_Lights: BLE transport, first-owner provisioning, authentication.

MicroPython ESP32-S3 1.19.x, using the basic bluetooth.BLE API.
No pairing/bonding/encryption required by this development implementation.
IMPORTANT: Unencrypted first provisioning can be intercepted or hijacked.
A BLE name, UUID, or app header CANNOT prove which Android app connected.
Only proof of the per-controller owner secret authorizes commands.

Ownership:
- Missing ble_owner.json: unprovisioned. Android must explicitly request
  provisioning and send a randomly generated 32-byte key as 64 hex digits.
- Existing valid file: locked. HMAC-SHA256 challenge/response per connection.
- Corrupt file: locked (NOT open for provisioning).
- Authenticated 'release_owner' removes ownership and disconnects.
- Recovery: delete ble_owner.json in Thonny and reboot.

Transport (ATT MTU 23 compatible):
Android RX writes: [final:1 byte][JSON UTF-8 bytes, max 19].
ESP TX notify: [seq:1 byte][final:1 byte][JSON UTF-8, max 18].
One outstanding request at a time. Android must subscribe to notifications,
assemble all chunks, and wait for a response before sending another request.
No file upload, GPIO, flash settings save, or effect switching in BLE IRQ.

Use BLEManager.process() once per controller frame. Controller consumes commands
with pop_command(), executes them in its normal loop, and calls respond().
Provisioning/auth/release are handled inside BLEManager, outside the IRQ.
"""
import bluetooth
import binascii
import hashlib
import json
import os
import time


class BLEManager:
    DEVICE_ID = 'Caseys_Tundra_Lights'
    OWNER_FILE = 'ble_owner.json'
    SERVICE_UUID = bluetooth.UUID('c70f1000-1a5b-4e77-9f3d-7b6e21c84001')
    RX_UUID = bluetooth.UUID('c70f1001-1a5b-4e77-9f3d-7b6e21c84001')
    TX_UUID = bluetooth.UUID('c70f1002-1a5b-4e77-9f3d-7b6e21c84001')
    IRQ_CONNECT = 1
    IRQ_DISCONNECT = 2
    IRQ_WRITE = 3
    WRITE = 0x0008
    NOTIFY = 0x0010
    RX_CHUNK = 19
    TX_CHUNK = 18
    MAX_REQUEST = 512
    MAX_RESPONSE = 4096
    MAX_PACKETS = 30
    AUTH_FAILURE_LIMIT = 5
    LOCKOUT_MS = 60000
    CHALLENGE_MS = 30000
    RX_TIMEOUT_MS = 5000

    def __init__(self, settings, owner_file=OWNER_FILE):
        self.settings = settings
        self.device_name = self.settings.get("device_name","Tundra LED")
        self.owner_file = owner_file
        self.owner_key = None
        self.owner_state = 'unprovisioned'
        self._load_owner()
        self.ble = bluetooth.BLE()
        self.ble.active(True)
        self.ble.config(gap_name=self.device_name)
        self.ble.config(rxbuf=1024)
        services = ((self.SERVICE_UUID, ((self.RX_UUID, self.WRITE),
                                         (self.TX_UUID, self.NOTIFY))),)
        ((self.rx_handle, self.tx_handle),) = self.ble.gatts_register_services(services)
        self.ble.gatts_set_buffer(self.rx_handle, 64)
        self.conn = None
        self.authorized = False
        self.challenge = None
        self.challenge_time = None
        self.failed_attempts = 0
        self.lockout_until = None
        self.rx_packets = []
        self.rx_buffer = bytearray()
        self.rx_started = None
        self.commands = []
        self.pending = None
        self.tx_offset = 0
        self.tx_seq = 0
        self.disconnect_after_response = False
        self.ble.irq(self._irq)
        self._advertise()

    def _load_owner(self):
        try:
            with open(self.owner_file, 'r') as f:
                obj = json.load(f)
            if obj.get('version') != 1 or obj.get('device_id') != self.DEVICE_ID:
                raise ValueError('owner record mismatch')
            key = binascii.unhexlify(obj['key'])
            if len(key) != 32:
                raise ValueError('invalid owner key length')
            self.owner_key = key
            self.owner_state = 'provisioned'
        except OSError as exc:
            # Only a genuinely absent file opens provisioning.
            try:
                os.stat(self.owner_file)
            except OSError as stat_exc:
                if getattr(stat_exc, 'errno', None) == 2:
                    self.owner_state = 'unprovisioned'
                    return
            self.owner_state = 'locked_error'
            print('BLE ownership file error:', exc)
        except (ValueError, KeyError, TypeError) as exc:
            self.owner_state = 'locked_error'
            print('BLE owner record invalid:', exc)

    def _save_owner(self, key):
        # Write temp file first; do not erase an existing owner record.
        temp = self.owner_file + '.tmp'
        try:
            with open(temp, 'w') as f:
                json.dump({'version': 1, 'device_id': self.DEVICE_ID,
                           'key': binascii.hexlify(key).decode()}, f)
            os.rename(temp, self.owner_file)
            self.owner_key = key
            self.owner_state = 'provisioned'
            return True
        except OSError as exc:
            print('BLE owner save failed:', exc)
            return False

    def _advertise(self):
        # ------------------
        # BLE Advertising
        # ------------------
        # Bluetooth advertisements have limited space.
        # Keep the advertised name short enough to fit.

        name = self.device_name.encode("utf-8")

        # Legacy BLE advertising allows 31 bytes.
        # Reserve 3 bytes for flags and 2 for the name header.
        name = name[:26]

        payload = (
            b'\x02\x01\x06'
            + bytes((len(name) + 1, 0x09))
            + name
        )

        self.ble.gap_advertise(
            250000,
            adv_data=payload
        )

    def _irq(self, event, data):
        if event == self.IRQ_CONNECT:
            if self.conn is not None:
                # One owner session at a time.
                try:
                    self.ble.gap_disconnect(data[0])
                except OSError:
                    pass
                return
            self.conn = data[0]
            self.authorized = False
            self.challenge = None
            self.rx_packets = []
            self.rx_buffer = bytearray()
            self.commands = []
        elif event == self.IRQ_DISCONNECT:
            if data[0] == self.conn:
                self.conn = None
                self.authorized = False
                self.challenge = None
                self.rx_packets = []
                self.rx_buffer = bytearray()
                self.commands = []
                self.pending = None
                self.disconnect_after_response = False
                self._advertise()
        elif event == self.IRQ_WRITE and self.conn == data[0] and data[1] == self.rx_handle:
            if len(self.rx_packets) < self.MAX_PACKETS:
                self.rx_packets.append(bytes(self.ble.gatts_read(self.rx_handle)))
            else:
                # A flood cannot grow memory without bound.
                self.rx_packets = []
                self.rx_buffer = bytearray()

    @staticmethod
    def _hmac(key, msg):
        if len(key) > 64:
            key = hashlib.sha256(key).digest()
        key = key + b'\x00' * (64 - len(key))
        inner = bytes((x ^ 0x36) for x in key)
        outer = bytes((x ^ 0x5c) for x in key)
        return hashlib.sha256(outer + hashlib.sha256(inner + msg).digest()).digest()

    def _locked_out(self):
        return (self.lockout_until is not None and
                time.ticks_diff(time.ticks_ms(), self.lockout_until) < 0)

    def _fail_auth(self):
        self.authorized = False
        self.failed_attempts += 1
        if self.failed_attempts >= self.AUTH_FAILURE_LIMIT:
            self.lockout_until = time.ticks_add(time.ticks_ms(), self.LOCKOUT_MS)
        self.respond(False, error='authentication_failed', message='Nah bro, nice try!')

    def respond(self, ok, data=None, error=None, message=None):
        """One JSON response, chunked over notifications. No simultaneous replies."""
        if self.pending is not None:
            return False
        obj = {'ok': bool(ok)}
        if data is not None:
            obj['data'] = data
        if error is not None:
            obj['error'] = error
        if message is not None:
            obj['message'] = message
        payload = json.dumps(obj).encode()
        if len(payload) > self.MAX_RESPONSE:
            payload = b'{"ok":false,"error":"response_too_large"}'
        self.pending = payload
        self.tx_offset = 0
        self.tx_seq = 0
        return True

    def _dispatch(self, req):
        if not isinstance(req, dict):
            return self.respond(False, error='invalid_request')
        cmd = req.get('cmd')
        if cmd == 'get_device_info':
            return self.respond(True, {'device_id': self.DEVICE_ID,
                                       'device_name': self.device_name, 
                                       'provisioning': self.owner_state,
                                       'protocol': 1})
        if self._locked_out():
            return self.respond(False, error='temporarily_locked')
        if cmd == 'provision':
            if self.owner_state != 'unprovisioned':
                return self.respond(False, error='already_provisioned_or_locked')
            raw = req.get('key', '')
            if type(raw) is not str or len(raw) != 64:
                return self._fail_auth()
            try:
                key = binascii.unhexlify(raw)
            except (ValueError, TypeError):
                return self._fail_auth()
            if len(key) != 32 or key == b'\x00' * 32:
                return self._fail_auth()
            if not self._save_owner(key):
                return self.respond(False, error='provision_write_failed')
            self.authorized = False
            self.challenge = None
            return self.respond(True, {'provisioned': True,
                                       'device_id': self.DEVICE_ID})
        if cmd == 'challenge':
            if self.owner_state != 'provisioned':
                return self.respond(False, error='not_provisioned')
            self.authorized = False
            self.challenge = os.urandom(16)
            self.challenge_time = time.ticks_ms()
            return self.respond(True, {'nonce': binascii.hexlify(self.challenge).decode()})
        if cmd == 'authenticate':
            if (self.owner_state != 'provisioned' or self.challenge is None or
                time.ticks_diff(time.ticks_ms(), self.challenge_time) > self.CHALLENGE_MS):
                return self._fail_auth()
            proof = req.get('proof', '')
            expected = binascii.hexlify(self._hmac(self.owner_key, self.challenge)).decode()
            self.challenge = None  # Single-use challenge; blocks replay.
            if type(proof) is not str or len(proof) != 64:
                return self._fail_auth()
            mismatch = 0
            for a, b in zip(proof.lower(), expected):
                mismatch |= ord(a) ^ ord(b)
            if mismatch:
                return self._fail_auth()
            self.authorized = True
            self.failed_attempts = 0
            return self.respond(True, {'authenticated': True})
        if not self.authorized:
            return self.respond(False, error='authentication_required')
        if cmd == 'release_owner':
            # Owner-only. Ack before disconnect; app should discard its key
            # only after this successful response.
            try:
                os.remove(self.owner_file)
            except OSError:
                return self.respond(False, error='release_failed')
            self.owner_key = None
            self.owner_state = 'unprovisioned'
            self.authorized = False
            self.challenge = None
            self.disconnect_after_response = True
            return self.respond(True, {'released': True})
        # BLE transport does NOT execute controller actions. The main loop
        # dequeues this request and routes it to TruckController.
        if len(self.commands) >= 2:
            return self.respond(False, error='command_queue_full')
        self.commands.append(req)
        return True

    def pop_command(self):
        """Controller consumes at most one authorized command per frame."""
        if self.commands:
            return self.commands.pop(0)
        return None

    def process(self):
        """Run once per frame, outside BLE IRQ. One RX and one TX chunk max."""
        if self.conn is None:
            return
        now = time.ticks_ms()
        if self.rx_buffer and self.rx_started is not None and time.ticks_diff(now, self.rx_started) > self.RX_TIMEOUT_MS:
            self.rx_buffer = bytearray()
            self.rx_started = None
        if self.pending is None and not self.commands and self.rx_packets:
            packet = self.rx_packets.pop(0)
            if len(packet) < 1 or len(packet) > 20 or packet[0] not in (0, 1):
                self.rx_buffer = bytearray()
                self.respond(False, error='invalid_packet')
            elif len(self.rx_buffer) + len(packet) - 1 > self.MAX_REQUEST:
                self.rx_buffer = bytearray()
                self.respond(False, error='request_too_large')
            else:
                if not self.rx_buffer:
                    self.rx_started = now
                self.rx_buffer.extend(packet[1:])
                if packet[0]:
                    try:
                        req = json.loads(self.rx_buffer.decode())
                        self._dispatch(req)
                    except (ValueError, UnicodeError):
                        self.respond(False, error='invalid_json')
                    except Exception as exc:
                        print('BLE request error:', exc)
                        self.respond(False, error='command_failed')
                    self.rx_buffer = bytearray()
                    self.rx_started = None
        if self.pending is not None:
            part = self.pending[self.tx_offset:self.tx_offset+self.TX_CHUNK]
            last = int(self.tx_offset + len(part) >= len(self.pending))
            try:
                self.ble.gatts_notify(self.conn, self.tx_handle,
                                      bytes((self.tx_seq & 255, last)) + part)
            except OSError:
                return
            self.tx_offset += len(part)
            self.tx_seq += 1
            if last:
                self.pending = None
                if self.disconnect_after_response:
                    self.disconnect_after_response = False
                    try:
                        self.ble.gap_disconnect(self.conn)
                    except OSError:
                        pass

    def close(self):
        self.ble.gap_advertise(None)
        self.ble.active(False)

