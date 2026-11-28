"""Sofa Box OS 1.1.108: a phone as a game controller (the phone remote's Controller tab, deploy/sofa-box/boxpad.py).

What the box makes of a phone's presses (the events a wired controller of the usual layout sends), one controller per
phone and four at most, nothing left held when a phone goes quiet or away, the socket's door (a paired phone, at home,
from the remote's own page), and the page itself in a browser driven by touch. What only a box can show (the browser
there reading it as a standard gamepad, the controller daemon taking it) was tried on a Debian 13 stand-in, not here."""
import base64
import importlib.util
import json
import os
import shutil
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOX = os.path.join(HERE, "deploy", "sofa-box")
sys.path.insert(0, BOX)
import boxpad  # noqa: E402
from tests.test_box_setup_remote import load_agent  # noqa: E402

EV_KEY, EV_ABS = 1, 3


def bits(*buttons):
    return sum(1 << b for b in buttons)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class WhatTheBoxSends(unittest.TestCase):
    def test_each_button_is_the_wired_controllers(self):
        out = boxpad.events(boxpad.neutral(), {"b": bits(boxpad.A, boxpad.Y, boxpad.HOME, boxpad.VIEW), "a": (0, 0, 0, 0)})
        self.assertEqual(sorted(out), sorted([(EV_KEY, 304, 1), (EV_KEY, 308, 1), (EV_KEY, 316, 1), (EV_KEY, 314, 1)]))

    def test_triggers_are_axes_all_the_way(self):
        out = boxpad.events(boxpad.neutral(), {"b": bits(boxpad.LT, boxpad.RT), "a": (0, 0, 0, 0)})
        self.assertEqual(sorted(out), [(EV_ABS, 2, 255), (EV_ABS, 5, 255)])

    def test_the_dpad_is_the_hat_and_opposites_cancel(self):
        self.assertEqual(boxpad.events(boxpad.neutral(), {"b": bits(boxpad.UP, boxpad.LEFT), "a": (0, 0, 0, 0)}),
                         [(EV_ABS, 16, -1), (EV_ABS, 17, -1)])
        self.assertEqual(boxpad.events(boxpad.neutral(), {"b": bits(boxpad.LEFT, boxpad.RIGHT), "a": (0, 0, 0, 0)}), [])

    def test_sticks_scale_to_the_full_range_and_only_what_moved_is_sent(self):
        held = {"b": 0, "a": (100, -100, 0, 50)}
        self.assertEqual(boxpad.events(boxpad.neutral(), held), [(EV_ABS, 0, 32767), (EV_ABS, 1, -32767), (EV_ABS, 4, 16384)])
        self.assertEqual(boxpad.events(held, held), [])

    def test_only_a_controllers_state_is_taken(self):
        self.assertEqual(boxpad.parse('{"b": 1, "a": [250, -3.4, 0, 0]}'), {"b": 1, "a": (100, -3, 0, 0)})
        for bad in ('[1]', '{"b": -1}', '{"b": 1e9}', '{"b": true}', '{"a": [1, 2]}', '{"a": ["x", 0, 0, 0]}', 'nope'):
            with self.assertRaises(ValueError, msg=bad):
                boxpad.parse(bad)


class TheHidDevice(unittest.TestCase):
    """Each phone is a HID device of its own (/dev/uhid): with uinput, the browser on a Debian 13 stand-in saw one of
    two phones (it groups a gamepad's nodes by the device they hang from, the same for every uinput device). Here, what
    goes to the kernel; there, that both phones were players of their own in Gloamwell and Neon Brawler."""

    def setUp(self):
        self.r, w = os.pipe()
        self.dev = boxpad.Uhid("Sofa phone controller 2", w)

    def tearDown(self):
        os.close(self.r)

    def event(self):
        data = b""
        while len(data) < boxpad.Uhid.SIZE:
            data += os.read(self.r, boxpad.Uhid.SIZE - len(data))
        return data

    def test_it_says_what_it_is(self):
        ev = self.event()
        kind, name = struct.unpack_from("<I128s", ev)
        self.assertEqual((kind, name.rstrip(b"\0")), (boxpad.Uhid.CREATE2, b"Sofa phone controller 2"))
        size, bus, vendor, product = struct.unpack_from("<HHII", ev, 4 + 256)
        self.assertEqual((bus, vendor, product), (3, 0x045E, 0x028E))
        self.assertEqual(ev[4 + 256 + 20:4 + 256 + 20 + size], boxpad.Uhid.DESCRIPTOR)

    def test_a_state_is_one_report(self):
        self.event()
        pad = boxpad.Pad(2, self.dev)
        pad.set({"b": bits(boxpad.A, boxpad.Y, boxpad.HOME, boxpad.RT, boxpad.UP, boxpad.RIGHT), "a": (100, -50, 0, 25)})
        ev = self.event()
        kind, size = struct.unpack_from("<IH", ev)
        self.assertEqual((kind, size), (boxpad.Uhid.INPUT2, 13))
        buttons, hat, lx, ly, rx, ry, lt, rt = struct.unpack_from("<HB4hBB", ev, 6)
        self.assertEqual(buttons, 1 << 0 | 1 << 3 | 1 << 8)          # A, Y, Home (in BUTTONS' order)
        self.assertEqual(hat, 1)                                     # up and right
        self.assertEqual((lx, ly, rx, ry, lt, rt), (32767, -16384, 0, 8192, 0, 255))
        pad.release()
        self.assertEqual(struct.unpack_from("<HB4hBB", self.event(), 6), (0, 8, 0, 0, 0, 0, 0, 0))

    def test_where_uhid_isnt_open_uinput_or_a_stand_in(self):
        old = os.environ.get("SOFA_BOX_UHID")
        os.environ["SOFA_BOX_UHID"] = os.path.join(tempfile.gettempdir(), "no-such-uhid")
        try:
            self.assertNotIsInstance(boxpad.device("Sofa phone controller 1"), boxpad.Uhid)
        finally:
            os.environ.pop("SOFA_BOX_UHID") if old is None else os.environ.__setitem__("SOFA_BOX_UHID", old)


class OnePerPhone(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.pads = boxpad.Pads(make=boxpad.StandIn, clock=self.clock)

    def test_numbered_as_they_come_and_four_at_most(self):
        got = [self.pads.take("phone%d" % i)[0].n for i in range(4)]
        self.assertEqual(got, [1, 2, 3, 4])
        pad, why = self.pads.take("phone5")
        self.assertIsNone(pad)
        self.assertIn("Four phones", why)
        self.assertEqual(self.pads.take("phone1")[0].n, 2)          # (the same phone again: its own, not a new one)

    def test_a_phone_back_within_a_minute_keeps_its_controller_and_number(self):
        pad, conn = self.pads.take("a")
        self.pads.take("b")
        pad.set({"b": bits(boxpad.A), "a": (40, 0, 0, 0)})
        self.pads.gone("a", conn)
        self.assertEqual(pad.state, boxpad.neutral())               # let go of at once
        self.clock.t += 30
        again, _ = self.pads.take("a")
        self.assertIs(again, pad)
        self.assertFalse(pad.dev.closed)

    def test_a_phone_that_stays_away_gives_its_controller_up(self):
        pad, conn = self.pads.take("a")
        self.pads.gone("a", conn)
        self.clock.t += boxpad.KEEP + 1
        self.pads.tidy()
        self.assertTrue(pad.dev.closed)
        self.assertEqual(self.pads.take("c")[0].n, 1)               # its number is free again

    def test_an_old_connection_ending_leaves_the_new_one_alone(self):
        pad, old = self.pads.take("a")
        _, new = self.pads.take("a")                                # (the phone came back before the old one timed out)
        pad.set({"b": bits(boxpad.B), "a": (0, 0, 0, 0)})
        self.pads.gone("a", old)
        self.assertEqual(pad.state["b"], bits(boxpad.B))
        self.assertIsNone(pad.left)

    def test_a_quiet_phone_holds_nothing(self):
        """Home held when the Wi-Fi drops: four seconds of it would start the TV's screen again (sofa-box-input.py's
        RESCUE_HOLD). A second of silence lets go of everything."""
        pad, _ = self.pads.take("a")
        self.pads.heard(pad, {"b": bits(boxpad.HOME), "a": (0, 0, 0, 0)})
        self.clock.t += 0.5
        self.pads.watch_once()
        self.assertEqual(pad.state["b"], bits(boxpad.HOME))
        self.clock.t += boxpad.QUIET
        self.pads.watch_once()
        self.assertEqual(pad.state, boxpad.neutral())
        self.assertEqual(pad.dev.events[-2:], [(EV_KEY, 316, 0), (0, 0, 0)])
        self.assertLess(boxpad.QUIET, 4.0)


def ws_connect(port, cookie, origin=True, headers=None):
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    key = base64.b64encode(os.urandom(16)).decode()
    h = {"Host": "127.0.0.1:%d" % port, "Upgrade": "websocket", "Connection": "Upgrade", "Sec-WebSocket-Key": key,
         "Sec-WebSocket-Version": "13", "Cookie": "sofa_remote=" + cookie}
    if origin:
        h["Origin"] = origin if isinstance(origin, str) else "http://127.0.0.1:%d" % port
    h.update(headers or {})
    s.sendall(("GET /api/pad HTTP/1.1\r\n" + "".join("%s: %s\r\n" % kv for kv in h.items()) + "\r\n").encode())
    head = b""
    while b"\r\n\r\n" not in head:
        got = s.recv(1)
        if not got:
            break
        head += got
    status = int(head.split(b" ", 2)[1]) if head else 0
    if status == 101:
        assert boxpad.accept(key).encode() in head
    return s, status


def ws_send(s, text, opcode=1):
    data, mask = text.encode(), os.urandom(4)
    s.sendall(struct.pack("!BB", 0x80 | opcode, 0x80 | len(data)) + mask + bytes(c ^ mask[i % 4] for i, c in enumerate(data)))


def ws_read(s):
    b1, n = s.recv(2)
    n &= 0x7F
    data = b""
    while len(data) < n:
        data += s.recv(n - len(data))
    return b1 & 0x0F, data


class TheSocket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conf = tempfile.mkdtemp()
        cls.agent = load_agent(cls.conf)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.conf, ignore_errors=True)

    def setUp(self):
        a = self.agent
        self.real = a.phone, a.phone_pads
        a.phone = a.PhoneRemote()
        self.tokens = ["%02d" % i * 24 for i in range(1, 7)]
        a.write_durably(a.phone.path, json.dumps({t: {"name": "test", "at": 1} for t in self.tokens}), 0o600)
        a.phone_pads = boxpad.Pads(make=boxpad.StandIn)
        self.srv = a.Server(("127.0.0.1", 0), a.RemoteHandler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.port = self.srv.server_address[1]

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.agent.phone, self.agent.phone_pads = self.real

    def until(self, test, seconds=3):
        end = time.time() + seconds
        while time.time() < end:
            if test():
                return True
            time.sleep(0.01)
        return False

    def test_presses_arrive_in_order_and_a_dropped_phone_lets_go(self):
        s, status = ws_connect(self.port, self.tokens[0])
        self.assertEqual(status, 101)
        self.assertEqual(json.loads(ws_read(s)[1]), {"n": 1})
        pad = self.agent.phone_pads.by_phone[self.agent.phone.key_for(self.tokens[0])]
        for b in (bits(boxpad.A), 0, bits(boxpad.B), bits(boxpad.B, boxpad.HOME)):
            ws_send(s, json.dumps({"b": b, "a": [0, 0, 0, 0]}))
        self.assertTrue(self.until(lambda: pad.state["b"] == bits(boxpad.B, boxpad.HOME)))
        keys = [e for e in pad.dev.events if e[0] == EV_KEY]
        self.assertEqual(keys, [(EV_KEY, 304, 1), (EV_KEY, 304, 0), (EV_KEY, 305, 1), (EV_KEY, 316, 1)])
        s.close()                                                   # the Wi-Fi went, Home and B held
        self.assertTrue(self.until(lambda: pad.state == boxpad.neutral()))
        self.assertEqual(sorted(e for e in pad.dev.events[-3:] if e[0] == EV_KEY), [(EV_KEY, 305, 0), (EV_KEY, 316, 0)])

    def test_a_ping_is_answered_and_junk_is_ignored(self):
        s, _ = ws_connect(self.port, self.tokens[0])
        ws_read(s)
        ws_send(s, "not json")
        ws_send(s, "hi", opcode=9)
        self.assertEqual(ws_read(s), (10, b"hi"))
        ws_send(s, json.dumps({"b": bits(boxpad.X), "a": [0, 0, 0, 0]}))
        pad = next(iter(self.agent.phone_pads.by_phone.values()))
        self.assertTrue(self.until(lambda: pad.state["b"] == bits(boxpad.X)))
        s.close()

    def test_the_door(self):
        self.assertEqual(ws_connect(self.port, "ff" * 24)[1], 401)                                  # not paired
        self.assertEqual(ws_connect(self.port, self.tokens[0], origin="http://evil.example")[1], 403)   # another site's page
        self.assertEqual(ws_connect(self.port, self.tokens[0], origin=False)[1], 403)
        self.assertEqual(ws_connect(self.port, self.tokens[0], headers={"Upgrade": "h2c"})[1], 400)
        # through the relay (from anywhere): at home only, as the remote's other paths can't be either
        self.assertEqual(ws_connect(self.port, self.tokens[0], headers={"X-Sofa-Relay": "1"})[1], 403)
        self.assertEqual(self.agent.phone_pads.by_phone, {})

    def test_through_the_relay_the_page_is_told_where_the_controller_is(self):
        """The TV's QR code opens the remote through the relay (the default): the controller's socket can't go that
        way, so the page gets the remote's address at home, with the phone's own link to sign it in there."""
        import http.client
        a, real = self.agent, self.agent.local_address
        a.local_address = lambda: "192.168.1.50"
        try:
            def state(relayed):
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
                c.request("GET", "/api/state", headers=dict({"Cookie": "sofa_remote=" + self.tokens[0]}, **({"X-Sofa-Relay": "1"} if relayed else {})))
                return json.loads(c.getresponse().read())
            key = a.phone.key_for(self.tokens[0])
            self.assertEqual(state(True)["pad_home"], "http://192.168.1.50:%d/?k=%s#pad" % (a.PhoneRemote.PORT, key))
            self.assertIsNone(state(False)["pad_home"])
        finally:
            a.local_address = real

    def test_a_fifth_phone_is_told_why(self):
        socks = []
        for t in self.tokens[:4]:
            s, status = ws_connect(self.port, t)
            self.assertEqual(status, 101)
            socks.append(s)
            ws_read(s)
        s, status = ws_connect(self.port, self.tokens[4])
        self.assertEqual(status, 101)
        self.assertIn("Four phones", json.loads(ws_read(s)[1])["error"])
        self.assertEqual(ws_read(s)[0], 8)                          # and the box closes it
        for x in socks + [s]:
            x.close()


class InThePage(unittest.TestCase):
    """The Controller tab in a browser held sideways, by touch: A, a thumb rolled from A to B, the left stick, the
    D-pad, and everything let go when the page is hidden."""

    @classmethod
    def setUpClass(cls):
        from tests.test_box_speed import chrome
        if not chrome():
            raise unittest.SkipTest("no Chrome or Chromium here")
        cls.conf = tempfile.mkdtemp()
        cls.agent = load_agent(cls.conf)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.conf, ignore_errors=True)

    def setUp(self):
        import subprocess
        from tests.test_box_speed import Page, chrome, free_port
        a = self.agent
        self.real = a.phone, a.phone_pads
        a.phone = a.PhoneRemote()
        self.token = "cd" * 24
        a.write_durably(a.phone.path, json.dumps({self.token: {"name": "test", "at": 1}}), 0o600)
        a.phone_pads = boxpad.Pads(make=boxpad.StandIn)
        self.srv = a.Server(("127.0.0.1", 0), a.RemoteHandler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = "http://127.0.0.1:%d" % self.srv.server_address[1]
        self.dir = tempfile.mkdtemp(prefix="sofa-pad-")
        port = free_port()
        self.chrome = subprocess.Popen([chrome(), "--headless=new", "--no-sandbox", "--no-first-run", "--disable-gpu", "--mute-audio",
                                        "--remote-debugging-port=%d" % port, "--user-data-dir=" + os.path.join(self.dir, "p"), "about:blank"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.page = p = Page(port, "about:blank")
        p.call("Page.enable")
        p.call("Network.enable")
        p.call("Emulation.setDeviceMetricsOverride", {"width": 844, "height": 390, "deviceScaleFactor": 1, "mobile": True,
                                                       "screenOrientation": {"type": "landscapePrimary", "angle": 90}})
        p.call("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
        p.call("Network.setCookie", {"name": "sofa_remote", "value": self.token, "url": self.base})
        p.call("Page.navigate", {"url": self.base + "/"})
        self.until("!document.getElementById('tabs').hidden")
        p.value("document.querySelector('#tabs [data-tab=pad]').click(); 1")
        self.until("document.getElementById('gpWho').textContent === 'P1'")
        self.pad = next(iter(a.phone_pads.by_phone.values()))

    def tearDown(self):
        self.page.close()
        self.chrome.terminate()
        self.chrome.wait(10)
        shutil.rmtree(self.dir, ignore_errors=True)
        self.srv.shutdown()
        self.srv.server_close()
        self.agent.phone, self.agent.phone_pads = self.real

    def until(self, expression, timeout=10):
        end = time.time() + timeout
        while time.time() < end:
            if self.page.value(expression):
                return
            time.sleep(0.05)
        self.fail("never true: " + expression)

    def wait(self, test, timeout=3):
        end = time.time() + timeout
        while time.time() < end:
            if test():
                return True
            time.sleep(0.005)
        return False

    def at(self, selector):
        return self.page.value("(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector(%s).getBoundingClientRect())"
                               % json.dumps(selector))

    def touch(self, kind, points):
        self.page.call("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in points]})

    def test_the_controller_fills_the_screen(self):
        self.assertTrue(self.page.value("document.body.classList.contains('padmode') && document.getElementById('tabs').offsetParent === null"))
        r = self.page.value("[...document.querySelectorAll('#tab-pad [data-b]')].map(b => { const r = b.getBoundingClientRect();"
                            " return r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight && r.width >= 38; }).every(Boolean)")
        self.assertTrue(r, "every button on the screen and big enough for a thumb")

    def test_a_press_reaches_the_box_at_once(self):
        x, y = self.at("#gpFace [data-b='0']")
        t = time.perf_counter()
        self.touch("touchStart", [(0, (x, y))])
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == bits(boxpad.A)))
        took = time.perf_counter() - t
        bx, by = self.at("#gpFace [data-b='1']")
        self.touch("touchMove", [(0, (bx, by))])                     # rolled over to B
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == bits(boxpad.B)))
        self.touch("touchEnd", [])
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == 0))
        self.assertLess(took, 0.25, "on this computer's own loopback; Wi-Fi adds its own")

    def test_the_stick_and_two_thumbs_at_once(self):
        sx, sy = self.at("#gpStick")
        ax, ay = self.at("#gpFace [data-b='0']")
        self.touch("touchStart", [(0, (sx, sy))])
        self.touch("touchMove", [(0, (sx + 80, sy))])                # past the rim: all the way right
        self.touch("touchStart", [(0, (sx + 80, sy)), (1, (ax, ay))])
        self.assertTrue(self.wait(lambda: self.pad.state["a"][0] == 100 and self.pad.state["b"] == bits(boxpad.A)))
        self.touch("touchMove", [(0, (sx + 60, sy - 30)), (1, (ax, ay))])
        self.assertTrue(self.wait(lambda: self.pad.state["a"][1] < -40))
        self.touch("touchEnd", [])
        self.assertTrue(self.wait(lambda: self.pad.state == boxpad.neutral()))

    def test_the_dpad(self):
        self.page.value("document.getElementById('gpMode').click(); 1")
        sx, sy = self.at("#gpStick")
        self.touch("touchStart", [(0, (sx, sy - 50))])
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == bits(boxpad.UP)))
        self.touch("touchMove", [(0, (sx + 50, sy - 50))])           # up and right, as a thumb rocks
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == bits(boxpad.UP, boxpad.RIGHT)))
        self.touch("touchEnd", [])
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == 0))
        self.page.value("document.getElementById('gpMode').click(); 1")

    def test_quiet_when_idle_and_talking_while_held(self):
        """Held, the phone says so four times a second (a box that hears nothing for a second lets go); idle, it doesn't
        keep a Pi 3's agent busy."""
        heard, real = [], self.agent.phone_pads.heard
        self.agent.phone_pads.heard = lambda pad, state=None: (heard.append(time.time()), real(pad, state))
        time.sleep(1.2)
        self.assertLessEqual(len(heard), 1)
        x, y = self.at("#gpFace [data-b='0']")
        self.touch("touchStart", [(0, (x, y))])
        del heard[:]
        time.sleep(1.2)
        self.assertGreaterEqual(len(heard), 3)
        self.assertEqual(self.pad.state["b"], bits(boxpad.A))
        self.touch("touchEnd", [])

    def test_through_the_relay_it_offers_the_home_address(self):
        self.page.value("window.SofaPhonePad.close(); window.SofaPhonePad.home('http://192.168.1.50:8092/?k=abc#pad');"
                        " window.SofaPhonePad.open(); 1")
        self.assertTrue(self.page.value("!document.getElementById('gpAway').hidden"))
        self.assertEqual(self.page.value("document.getElementById('gpGo').href"), "http://192.168.1.50:8092/?k=abc#pad")
        self.assertTrue(self.wait(lambda: self.pad.left is not None))        # no socket open meanwhile
        self.page.value("window.SofaPhonePad.close(); window.SofaPhonePad.home(null); 1")

    def test_the_home_link_opens_straight_into_the_controller(self):
        """What the relay's button opens: the remote at home, signed in by the phone's own link, on the Controller."""
        key = self.agent.phone.key_for(self.token)
        self.page.call("Network.clearBrowserCookies")
        self.page.call("Page.navigate", {"url": self.base + "/?k=%s#pad" % key})
        self.until("document.getElementById('gpWho').textContent === 'P1' && document.body.classList.contains('padmode')")

    def test_hidden_holds_nothing(self):
        x, y = self.at("#gpFace [data-b='0']")
        self.touch("touchStart", [(0, (x, y))])
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == bits(boxpad.A)))
        self.page.value("Object.defineProperty(document, 'hidden', {value: true, configurable: true});"
                        " document.dispatchEvent(new Event('visibilitychange')); 1")
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == 0))

    def test_back_to_the_remote_lets_go_and_closes(self):
        x, y = self.at("#gpFace [data-b='0']")
        self.touch("touchStart", [(0, (x, y))])
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == bits(boxpad.A)))
        self.page.value("window.SofaPhonePad.close(); document.querySelector('#tabs [data-tab=remote]').click(); 1")
        self.assertTrue(self.wait(lambda: self.pad.state["b"] == 0 and self.pad.left is not None))
        self.assertFalse(self.page.value("document.body.classList.contains('padmode')"))


if __name__ == "__main__":
    unittest.main()
