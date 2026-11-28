"""A phone as a game controller for the Sofa box (the phone remote's Controller tab).

Each phone that opens the tab gets a controller of its own on the box: a virtual one (a HID device through /dev/uhid,
the way a Bluetooth controller arrives; /dev/uinput where that isn't open), laid out exactly as
a wired controller of the common kind (A B X Y, two bumpers, two triggers, two sticks, a D-pad, View, Menu and the
round Home button). Everything on the box takes it as it takes a real one: the controller daemon (sofa-box-input.py)
turns it into the remote's keys on Home and in Sofa, into a game's own controls where a game has them, and the
browser's games read it straight (the Gamepad API, the "standard" layout), as one more player.

The phone talks to the box over one WebSocket (/api/pad on the phone remote, at home only), so presses arrive in the
order they were made and nothing waits for an answer. It sends its whole state as a small JSON line whenever something
changes (a button at once, a stick at most once a frame), every quarter of a second while anything is held, and
every 15 seconds while nothing is (the connection stays open; a minute of silence ends it).

Nothing stays pressed: when the phone goes quiet for a second (the Wi-Fi dropped, the phone locked, the page went
away), its controller lets go of everything, long before Home held four seconds would start the TV's screen again. A
phone that comes back within a minute gets its controller back, with its number: the game keeps its player.
"""
import base64
import hashlib
import json
import os
import struct
import threading
import time

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"     # RFC 6455's, for the handshake
MAX = 4                     # phones as controllers at once
QUIET = 1.0                 # seconds without a word from the phone: everything let go
KEEP = 60.0                 # seconds a controller waits for its phone to come back before it goes
NAME = "Sofa phone controller"

# The page's buttons, numbered as the browser's standard gamepad numbers them
A, B, X, Y, LB, RB, LT, RT, VIEW, MENU, LS, RS, UP, DOWN, LEFT, RIGHT, HOME = range(17)
# what a wired controller of this layout sends for each (the kernel's xpad driver): the browser's mapping for it, and
# the daemon's, then read the phone's controller exactly as they read a real one
BTN_A, BTN_B, BTN_X, BTN_Y, BTN_TL, BTN_TR = 304, 305, 307, 308, 310, 311
BTN_SELECT, BTN_START, BTN_MODE, BTN_THUMBL, BTN_THUMBR = 314, 315, 316, 317, 318
KEYS = {A: BTN_A, B: BTN_B, X: BTN_X, Y: BTN_Y, LB: BTN_TL, RB: BTN_TR, VIEW: BTN_SELECT, MENU: BTN_START,
        HOME: BTN_MODE, LS: BTN_THUMBL, RS: BTN_THUMBR}
ABS_X, ABS_Y, ABS_Z, ABS_RX, ABS_RY, ABS_RZ, ABS_HAT0X, ABS_HAT0Y = 0, 1, 2, 3, 4, 5, 16, 17
EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
STICK = 32767
# (USB, and the vendor and product of that wired controller: how the browser knows the layout; the name is our own)
IDS = {"bustype": 0x03, "vendor": 0x045E, "product": 0x028E, "version": 0x0110}


def neutral():
    return {"b": 0, "a": (0, 0, 0, 0)}


def events(old, new):
    """The input events that take a controller from state `old` to `new` ({"b": buttons as bits, "a": the sticks,
    -100 to 100 each}): [(type, code, value)], without the closing sync."""
    out = []
    ob, nb = old["b"], new["b"]
    for i, code in KEYS.items():
        if (ob >> i & 1) != (nb >> i & 1):
            out.append((EV_KEY, code, nb >> i & 1))
    for i, code in ((LT, ABS_Z), (RT, ABS_RZ)):        # the triggers: all the way, or not at all
        if (ob >> i & 1) != (nb >> i & 1):
            out.append((EV_ABS, code, 255 if nb >> i & 1 else 0))
    for neg, pos, code in ((LEFT, RIGHT, ABS_HAT0X), (UP, DOWN, ABS_HAT0Y)):
        was = (ob >> pos & 1) - (ob >> neg & 1)
        now = (nb >> pos & 1) - (nb >> neg & 1)
        if was != now:
            out.append((EV_ABS, code, now))
    for k, code in enumerate((ABS_X, ABS_Y, ABS_RX, ABS_RY)):
        if old["a"][k] != new["a"][k]:
            out.append((EV_ABS, code, int(round(new["a"][k] * STICK / 100))))
    return out


def parse(text):
    """The phone's line, checked: {"b": int, "a": (lx, ly, rx, ry)}. Raises ValueError for anything else."""
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("not a state")
    b = data.get("b", 0)
    a = data.get("a", [0, 0, 0, 0])
    if not isinstance(b, int) or isinstance(b, bool) or not 0 <= b < 1 << 17:
        raise ValueError("buttons")
    if not isinstance(a, list) or len(a) != 4 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in a):
        raise ValueError("sticks")
    return {"b": b, "a": tuple(max(-100, min(100, int(round(v)))) for v in a)}


class StandIn:
    """Where there's no /dev/uinput (a preview on a Mac, the tests): the events are kept, not sent."""

    def __init__(self, name):
        self.name, self.events, self.closed = name, [], False

    def write(self, etype, code, value):
        self.events.append((etype, code, value))

    def syn(self):
        self.events.append((EV_SYN, 0, 0))

    def close(self):
        self.closed = True


class Uhid:
    """A controller as a HID device of its own (/dev/uhid), the way a Bluetooth one arrives. The browser groups a
    gamepad's device nodes by the device they hang from, and every uinput device hangs from the same place
    (/devices/virtual/input): with two phones on uinput it saw one, the last. A HID device has a parent of its own, so
    each phone is a player of its own in the box's games too. The kernel's generic HID driver turns the descriptor
    below into exactly the wired controller's buttons and axes (the same codes, in the same order)."""
    CREATE2, DESTROY, INPUT2 = 11, 1, 12
    SIZE = 4 + 4372                          # struct uhid_event: its type, and its biggest part (create2)
    BUTTONS = (BTN_A, BTN_B, BTN_X, BTN_Y, BTN_TL, BTN_TR, BTN_SELECT, BTN_START, BTN_MODE, BTN_THUMBL, BTN_THUMBR)
    # a gamepad: those eleven buttons (HID buttons 1 2 4 5 7 8 11-15, which the kernel numbers from BTN_A, so 3, 6, 9
    # and 10 are left out), a hat (the D-pad), four 16-bit stick axes (X Y Rx Ry) and two 8-bit triggers (Z Rz)
    DESCRIPTOR = bytes([0x05, 0x01, 0x09, 0x05, 0xA1, 0x01, 0x05, 0x09]
                       + sum(([0x09, u] for u in (1, 2, 4, 5, 7, 8, 11, 12, 13, 14, 15)), [])
                       + [0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x0B, 0x81, 0x02,
                          0x75, 0x05, 0x95, 0x01, 0x81, 0x03,
                          0x05, 0x01, 0x09, 0x39, 0x15, 0x00, 0x25, 0x07, 0x35, 0x00, 0x46, 0x3B, 0x01, 0x65, 0x14,
                          0x75, 0x04, 0x95, 0x01, 0x81, 0x42,
                          0x65, 0x00, 0x45, 0x00, 0x75, 0x04, 0x95, 0x01, 0x81, 0x03,
                          0x09, 0x30, 0x09, 0x31, 0x09, 0x33, 0x09, 0x34, 0x16, 0x00, 0x80, 0x26, 0xFF, 0x7F,
                          0x75, 0x10, 0x95, 0x04, 0x81, 0x02,
                          0x09, 0x32, 0x09, 0x35, 0x15, 0x00, 0x26, 0xFF, 0x00, 0x75, 0x08, 0x95, 0x02, 0x81, 0x02,
                          0xC0])
    HATS = {(0, -1): 0, (1, -1): 1, (1, 0): 2, (1, 1): 3, (0, 1): 4, (-1, 1): 5, (-1, 0): 6, (-1, -1): 7}

    def __init__(self, name, fd):
        self.name, self.fd, self.closed = name, fd, False
        self.keys, self.abs = set(), {}
        body = struct.pack("<128s64s64sHHIIII", name.encode()[:127], ("sofa-phone-pad/" + name.rsplit(" ", 1)[-1]).encode(), b"",
                           len(self.DESCRIPTOR), IDS["bustype"], IDS["vendor"], IDS["product"], IDS["version"], 0) + self.DESCRIPTOR
        os.write(fd, struct.pack("<I", self.CREATE2) + body.ljust(self.SIZE - 4, b"\0"))
        threading.Thread(target=self._drain, daemon=True, name="phone-pad-hid").start()

    def _drain(self):                        # (what the kernel says back: started, opened; nothing to do with it)
        while not self.closed:
            try:
                if not os.read(self.fd, self.SIZE):
                    return
            except OSError:
                return

    def report(self):
        buttons = sum(1 << i for i, code in enumerate(self.BUTTONS) if code in self.keys)
        hat = self.HATS.get((self.abs.get(ABS_HAT0X, 0), self.abs.get(ABS_HAT0Y, 0)), 8)
        return struct.pack("<HB4hBB", buttons, hat, *(max(-32768, min(32767, self.abs.get(c, 0))) for c in (ABS_X, ABS_Y, ABS_RX, ABS_RY)),
                           self.abs.get(ABS_Z, 0), self.abs.get(ABS_RZ, 0))

    def write(self, etype, code, value):
        if etype == EV_KEY:
            (self.keys.add if value else self.keys.discard)(code)
        elif etype == EV_ABS:
            self.abs[code] = value

    def syn(self):
        rep = self.report()
        os.write(self.fd, struct.pack("<IH", self.INPUT2, len(rep)) + rep.ljust(self.SIZE - 6, b"\0"))

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            os.write(self.fd, struct.pack("<I", self.DESTROY).ljust(self.SIZE, b"\0"))
        finally:
            os.close(self.fd)


def device(name):
    """A virtual controller laid out like the wired one (the same buttons and axes in the same order, so the browser's
    joystick numbering matches its mapping): a HID device (Uhid) where /dev/uhid opens, uinput where only that does
    (one phone at a time in the browser's games, then), or a StandIn."""
    if os.environ.get("SOFA_BOX_UINPUT") == "0":
        return StandIn(name)
    try:
        return Uhid(name, os.open(os.environ.get("SOFA_BOX_UHID") or "/dev/uhid", os.O_RDWR | os.O_CLOEXEC))
    except OSError:
        pass
    try:
        from evdev import AbsInfo, UInput, ecodes
        stick = AbsInfo(value=0, min=-32768, max=32767, fuzz=16, flat=128, resolution=0)
        trigger = AbsInfo(value=0, min=0, max=255, fuzz=0, flat=0, resolution=0)
        hat = AbsInfo(value=0, min=-1, max=1, fuzz=0, flat=0, resolution=0)
        return UInput({ecodes.EV_KEY: sorted(KEYS.values()),
                       ecodes.EV_ABS: [(ABS_X, stick), (ABS_Y, stick), (ABS_Z, trigger), (ABS_RX, stick), (ABS_RY, stick),
                                       (ABS_RZ, trigger), (ABS_HAT0X, hat), (ABS_HAT0Y, hat)]},
                      name=name, **IDS)
    except Exception:
        return StandIn(name)


class Pad:
    """One phone's controller: its number, its device, and what it holds now."""

    def __init__(self, n, dev):
        self.n, self.dev, self.state = n, dev, neutral()
        self.lock = threading.Lock()
        self.left = None            # when its phone went (None: there now)
        self.conn = 0               # which of its phone's connections is the live one
        self.heard = 0.0            # when its phone last said anything

    def set(self, new):
        with self.lock:
            out = events(self.state, new)
            for e in out:
                self.dev.write(*e)
            if out:
                self.dev.syn()
            self.state = new
            return len(out)

    def release(self):
        return self.set(neutral())


class Pads:
    """The phones' controllers, one per phone (by its sign-in), MAX at most, numbered 1 to MAX as they come."""

    def __init__(self, make=device, clock=time.monotonic):
        self.make, self.clock = make, clock
        self.by_phone, self.lock, self.serial, self.watching = {}, threading.Lock(), 0, False

    def heard(self, pad, state=None):
        pad.heard = self.clock()
        if state is not None:
            pad.set(state)

    def watch_once(self):
        """Phones gone quiet: their controllers let go of everything (they carry on when the phone does); controllers
        whose phone hasn't come back in KEEP seconds go. True while there are controllers to watch."""
        now = self.clock()
        with self.lock:
            quiet = [p for p in self.by_phone.values() if now - p.heard > QUIET and p.state != neutral()]
        for pad in quiet:
            pad.release()
        with self.lock:
            self._tidy()
            return bool(self.by_phone)

    def _watch(self):
        while True:
            time.sleep(0.2)
            with self.lock:
                if not self.by_phone:
                    self.watching = False
                    return
            self.watch_once()

    def take(self, phone):
        """The phone's controller (back again, or new), and its connection number; (None, why) when all are in use."""
        with self.lock:
            self._tidy()
            pad = self.by_phone.get(phone)
            if not pad:
                used = {p.n for p in self.by_phone.values()}
                free = [n for n in range(1, MAX + 1) if n not in used]
                if not free:
                    return None, "Four phones are controllers already."
                pad = self.by_phone[phone] = Pad(free[0], self.make("%s %d" % (NAME, free[0])))
            self.serial += 1
            pad.left, pad.conn, pad.heard = None, self.serial, self.clock()
            if not self.watching:
                self.watching = True
                threading.Thread(target=self._watch, daemon=True, name="phone-pads").start()
            return pad, pad.conn

    def gone(self, phone, conn):
        """That connection ended: let go of everything, and wait KEEP for the phone to come back."""
        with self.lock:
            pad = self.by_phone.get(phone)
            if not pad or pad.conn != conn:          # (a newer connection from the same phone has it now)
                return
            pad.left = self.clock()
        pad.release()

    def _tidy(self):
        now = self.clock()
        for phone, pad in list(self.by_phone.items()):
            if pad.left is not None and now - pad.left > KEEP:
                del self.by_phone[phone]
                pad.release()
                try:
                    pad.dev.close()
                except Exception:
                    pass

    def tidy(self):
        with self.lock:
            self._tidy()

    def now(self):
        with self.lock:
            return sorted((p.n for p in self.by_phone.values() if p.left is None))


# ---------------------------------------------------------------- the WebSocket (RFC 6455, the little of it needed)

def accept(key):
    return base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()


def frame(text, opcode=1):
    data = text.encode() if isinstance(text, str) else text
    n = len(data)
    head = struct.pack("!BB", 0x80 | opcode, n) if n < 126 else struct.pack("!BBH", 0x80 | opcode, 126, n)
    return head + data


def _exact(rfile, n):
    data = rfile.read(n)
    if data is None or len(data) < n:
        raise EOFError
    return data


def read(rfile):
    """The next message from the phone: (opcode, payload). A phone's frames are masked and small; anything over 4 KB
    or in pieces isn't one of ours."""
    b1, b2 = _exact(rfile, 2)
    opcode, masked, n = b1 & 0x0F, b2 & 0x80, b2 & 0x7F
    if not b1 & 0x80 or not masked:
        raise ValueError("unmasked or in pieces")
    if n == 126:
        n = struct.unpack("!H", _exact(rfile, 2))[0]
    elif n == 127:
        raise ValueError("too big")
    if n > 4096:
        raise ValueError("too big")
    mask = _exact(rfile, 4)
    data = bytes(c ^ mask[i % 4] for i, c in enumerate(_exact(rfile, n)))
    return opcode, data


def serve(pads, phone, rfile, wfile, sock, on_change=None):
    """One phone's connection, after the handshake, until it ends. The phone's controller gets each state as it
    comes, and lets go of everything when the connection ends (and after QUIET seconds of silence: Pads' watcher)."""
    pad, conn = pads.take(phone)
    if not pad:
        try:
            wfile.write(frame(json.dumps({"error": conn})))
            wfile.write(frame(struct.pack("!H", 1008), 8))
            wfile.flush()
        except OSError:
            pass
        return
    if on_change:
        on_change()
    try:
        wfile.write(frame(json.dumps({"n": pad.n})))
        wfile.flush()
        sock.settimeout(KEEP)                          # (silence is the watcher's: see Pads.watch_once)
        while True:
            opcode, data = read(rfile)
            if opcode == 8:                            # the phone closed it
                break
            if opcode == 9:                            # a ping: its pong
                wfile.write(frame(data, 10))
                wfile.flush()
                continue
            if opcode != 1:
                continue
            try:
                pads.heard(pad, parse(data.decode()))
            except (ValueError, UnicodeDecodeError):
                pads.heard(pad)                        # (one bad line: the next one counts)
    except (EOFError, OSError, ValueError):
        pass
    finally:
        pads.gone(phone, conn)
        if on_change:
            on_change()
