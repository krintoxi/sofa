"""A request turned down before its body was read: the answer always gets to whoever asked. A small body that comes late
is read and dropped, and the connection stays; one that never comes, or comes a byte at a time, can't hold a thread for
long; with a big or chunked one the connection ends gently, never with a reset (which can cost the other end the answer).
Files sent to the Inbox end properly too, taken or not."""
import http.client
import os
import socket
import ssl
import threading
import time
import unittest
from unittest import mock

import tests  # noqa: F401  (sets Sofa up for the tests)
from sofa import auth, config, demo, store, tls, uploads, web

BIG = 3 * 2**20


class Refused(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        if not store.q1("SELECT 1 FROM users WHERE name = 'refused-admin'"):
            auth.create_user("refused-admin", "password123", admin=True)
        uid = store.q1("SELECT id FROM users WHERE name = 'refused-admin'")["id"]
        cls.token = auth.start_session(uid, "127.0.0.1", "tests")

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        self.waits(BODY_WAIT=1, LINGER=2, LINGER_IDLE=1)
        self.sock = self.connect()

    def waits(self, **seconds):
        p = mock.patch.multiple(web.Handler, **seconds)
        p.start()
        self.addCleanup(p.stop)

    def connect(self):
        s = socket.create_connection(self.httpd.server_address, timeout=15)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.addCleanup(s.close)
        return s

    def head(self, line, *headers, sock=None):
        (sock or self.sock).sendall("\r\n".join((line + " HTTP/1.1", "Host: sofa.test") + headers + ("", "")).encode())

    def answer(self, sock=None):
        """(status, headers, what it says) of the next answer on the connection."""
        r = http.client.HTTPResponse(sock or self.sock)
        r.begin()
        return r.status, r.headers, r.read()

    def ended(self, sock=None):
        """The connection ends as it should: nothing more, and no reset."""
        self.assertEqual((sock or self.sock).recv(100), b"")

    def still_open(self):
        self.head("GET /api/info")
        status, _, said = self.answer()
        self.assertEqual(status, 200, said)
        self.assertIn(b'"sofa"', said)

    def test_the_answer_waits_to_be_read(self):
        """All of it was sent before Sofa answered, and the answer is read a moment later: it's still there."""
        self.head("POST /api/login", "Content-Length: 40", "Connection: close")
        self.sock.sendall(b"x" * 40)
        time.sleep(0.5)
        status, _, said = self.answer()
        self.assertEqual(status, 400)
        self.assertIn(b"X-Sofa", said)
        self.ended()

    # ---- the public demo, which closes the connection of everything it refuses, and says so

    def on_the_demo(self):
        config.update({"demo": True})
        demo.forget_limits()
        self.addCleanup(demo.forget_limits)
        self.addCleanup(config.update, {"demo": False})

    def test_the_demo_says_that_it_closes(self):
        self.on_the_demo()
        for allowed, want in ((True, 404), (False, 429)):
            for method, body in (("POST", b"x" * 40), ("GET", b"")):
                with self.subTest(want, method=method), mock.patch.object(demo, "allow", return_value=allowed):
                    s = self.connect()
                    self.head(method + " /api/login", "X-Sofa: 1", "Content-Length: %d" % len(body), sock=s)
                    time.sleep(0.2)
                    s.sendall(body)
                    status, headers, said = self.answer(s)
                    self.assertEqual((status, headers.get_all("Connection")), (want, ["close"]), said)
                    self.ended(s)

    def test_the_demo_takes_in_little(self):
        """A body without end, sent to the demo: the answer is there, and Sofa soon lets go."""
        self.on_the_demo()
        t = time.monotonic()
        self.head("POST /api/admin/upload?name=a.mp4", "X-Sofa: 1", "Content-Length: %d" % 2**40)
        status, headers, said = self.answer()
        self.assertEqual((status, headers.get_all("Connection")), (404, ["close"]), said)
        sent = 0
        with self.assertRaises(OSError):                                # (cut off: there's no end to wait for)
            while time.monotonic() - t < 10:
                self.sock.sendall(b"x" * 65536)
                sent += 65536
        self.assertLess(sent, 64 * 2**20)                               # (what Sofa takes, and what the system holds)
        self.assertLess(time.monotonic() - t, 5)

    # ---- small bodies

    def test_a_late_body_is_dropped_and_the_connection_stays(self):
        self.head("POST /api/login", "Content-Length: 40")               # (no X-Sofa header: turned down)
        time.sleep(0.3)
        self.sock.sendall(b"x" * 15)
        time.sleep(0.2)
        self.sock.sendall(b"x" * 25)
        status, headers, said = self.answer()
        self.assertEqual((status, headers["Connection"]), (400, None), said)
        self.still_open()                                               # the body isn't taken for the next request

    def test_a_body_that_never_comes_holds_nothing_for_long(self):
        t = time.monotonic()
        self.head("POST /api/login", "Content-Length: 40")
        status, headers, said = self.answer()
        self.assertEqual((status, headers["Connection"]), (400, "close"), said)
        self.assertIn(b"X-Sofa", said)
        self.assertLess(time.monotonic() - t, 2.5)
        self.ended()
        for _ in range(60):                                             # its thread and its place are given back
            if not self.httpd._per:
                break
            time.sleep(0.1)
        self.assertEqual(self.httpd._per, {})
        self.assertLess(time.monotonic() - t, 5)

    def test_a_body_that_drips_in_holds_nothing_for_long(self):
        t = time.monotonic()
        self.head("POST /api/login", "Content-Length: 60000")
        stop = threading.Event()

        def drip():
            while not stop.wait(0.1):
                try:
                    self.sock.sendall(b"x")
                except OSError:
                    return
        dripping = threading.Thread(target=drip, daemon=True)
        dripping.start()
        try:
            status, headers, said = self.answer()
            self.assertEqual((status, headers["Connection"]), (400, "close"), said)
            self.assertLess(time.monotonic() - t, 2.5)                  # (the wait is for the whole body, not each byte)
            self.ended()
        finally:
            stop.set()
            dripping.join()

    def test_turned_away_at_the_gate(self):
        with mock.patch.object(web.Handler, "network", return_value="internet"):
            self.head("POST /api/login", "X-Sofa: 1", "Content-Length: 40")
            time.sleep(0.2)
            self.sock.sendall(b"x" * 40)
            self.assertEqual(self.answer()[0], 403)
        self.still_open()

    def test_methods_sofa_has_no_use_for(self):
        self.head("PUT /api/info", "Content-Length: 40")
        time.sleep(0.2)
        self.sock.sendall(b"x" * 40)
        self.assertEqual(self.answer()[0], 501)
        self.ended()

    def test_a_body_with_a_get(self):
        self.head("GET /api/info", "Content-Length: 40")
        time.sleep(0.2)
        self.sock.sendall(b"x" * 40)
        self.assertEqual(self.answer()[0], 200)
        self.still_open()

    def test_a_length_that_isnt_one(self):
        for size in ("lots", "-5"):
            with self.subTest(size):
                s = self.connect()
                self.head("POST /api/login", "X-Sofa: 1", "Content-Length: " + size, sock=s)
                status, headers, said = self.answer(s)
                self.assertEqual((status, headers["Connection"]), (400, "close"), said)
                self.ended(s)

    # ---- big ones, and ones that don't say how big

    def refused_while_sending(self, status, *head, sock=None):
        """Turned down at once, with the body still being sent: all of it can be, and then the answer is read."""
        s = sock or self.sock
        self.head(*head, sock=s)
        time.sleep(0.3)                                                 # (answered by now, and closing)
        for _ in range(BIG // 65536):
            s.sendall(b"x" * 65536)
        got, headers, said = self.answer(s)
        self.assertEqual((got, headers["Connection"]), (status, "close"), said)
        self.ended(s)
        return said

    def test_a_big_body(self):
        self.refused_while_sending(400, "POST /api/login", "X-Sofa: 1", "Content-Length: %d" % BIG)

    def test_a_chunked_body(self):
        self.refused_while_sending(400, "POST /api/login", "Transfer-Encoding: chunked")

    def test_a_big_body_over_https(self):
        config.update({"https": "self", "https_port": 0})
        try:
            self.assertIsNotNone(tls.context())
            srv = tls._make_server()
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                raw = socket.create_connection(("127.0.0.1", srv.server_address[1]), timeout=15)
                with ssl._create_unverified_context().wrap_socket(raw) as s:
                    self.head("POST /api/login", "X-Sofa: 1", "Content-Length: %d" % BIG, sock=s)
                    time.sleep(0.3)
                    for _ in range(BIG // 65536):
                        s.sendall(b"x" * 65536)
                    status, headers, said = self.answer(s)
                    self.assertEqual((status, headers["Connection"]), (400, "close"), said)
            finally:
                srv.shutdown()
                srv.server_close()
        finally:
            config.update({"https": "off", "https_port": 8443})

    # ---- files sent to the Inbox

    def upload(self, name, size, token=True):
        return ("POST /api/admin/upload?name=" + name, "X-Sofa: 1", "Content-Length: %d" % size) + (
            ("Authorization: Bearer " + self.token,) if token else ())

    def test_a_file_that_is_taken(self):
        self.waits(BODY_WAIT=10)
        inbox = config.path("inbox")
        for name, size in (("refused-small.srt", 500), ("refused-big.srt", BIG)):
            with self.subTest(name):
                self.addCleanup(lambda p=os.path.join(inbox, name): os.path.exists(p) and os.remove(p))
                t = time.monotonic()
                self.head(*self.upload(name, size))
                time.sleep(0.2)
                self.sock.sendall(b"y" * size)
                status, headers, said = self.answer()
                self.assertEqual((status, headers["Connection"]), (200, None), said)
                self.assertLess(time.monotonic() - t, 5)                # (no wait for bytes that were read already)
                self.assertEqual(os.path.getsize(os.path.join(inbox, name)), size)
                self.still_open()
        self.assertEqual(uploads.status(), [])

    def test_a_file_that_isnt_taken(self):
        said = self.refused_while_sending(400, *self.upload("refused.exe", BIG))
        self.assertIn(b"isn't one of those", said)
        self.refused_while_sending(401, *self.upload("refused.srt", BIG, token=False), sock=self.connect())
        self.assertEqual(uploads.status(), [])

    def test_a_file_that_stops_halfway(self):
        self.head(*self.upload("refused-half.srt", 5000))
        self.sock.sendall(b"y" * 2000)
        self.sock.shutdown(socket.SHUT_WR)
        t = time.monotonic()
        status, _, said = self.answer()
        self.assertEqual(status, 500, said)
        self.ended()
        self.assertLess(time.monotonic() - t, 2.5)
        self.assertEqual(uploads.status(), [])
        self.assertFalse(os.path.exists(os.path.join(config.path("inbox"), "refused-half.srt")))


if __name__ == "__main__":
    unittest.main()
