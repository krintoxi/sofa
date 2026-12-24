"""The box's agent passing on what Sofa answers: each answer ends where it should, on a connection the browser keeps.

Sofa tells a browser that has a file already so (304, since Sofa 1.5.61), and nothing may come after those headers. The
agent sent the "0" that ends a chunked answer after them, and the browser took it for the start of its next answer: now
and then Sofa's own script didn't arrive, and the page stayed on its opening screen. Here a stand-in Sofa, the box's real
agent, and one connection read byte by byte."""
import shutil
import socket
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.test_box_handoff import free_port, load

SCRIPT = b"the script, " * 400


class Sofa(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/client/app.js" and self.headers.get("If-None-Match") == '"now"':
            self.send_response(304)
            self.send_header("ETag", '"now"')
            return self.end_headers()
        if self.path == "/nothing":
            self.send_response(204)
            return self.end_headers()
        self.send_response(200)
        if self.path == "/as-it-comes":                      # (no length said: it ends when the connection does)
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
        else:
            self.send_header("Content-Length", str(len(SCRIPT)))
            self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(SCRIPT)

    do_HEAD = do_GET


class EachAnswerEndsWhereItShould(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sofa = ThreadingHTTPServer(("127.0.0.1", 0), Sofa)
        cls.port = free_port()
        cls.dir = tempfile.mkdtemp()
        cls.agent = load("sofa-box-agent", SOFA_BOX_CONF=cls.dir, SOFA_BOX_PORT=str(cls.port), SOFA_BOX_DEVTOOLS="0",
                         SOFA_BOX_CAPTIVE_PORT="0", SOFA_BOX_UINPUT="0", SOFA_BOX_ICONS="0")
        cls.agent.state["chosen"] = "http://127.0.0.1:%d" % cls.sofa.server_address[1]
        cls.box = cls.agent.Server(("127.0.0.1", cls.port), cls.agent.Handler)
        for httpd in (cls.sofa, cls.box):
            httpd.daemon_threads = True
            threading.Thread(target=httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for httpd in (cls.box, cls.sofa):
            httpd.shutdown()
            httpd.server_close()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def setUp(self):
        self.s = socket.create_connection(("127.0.0.1", self.port), 10)
        self.addCleanup(self.s.close)

    def ask(self, method, path, more=""):
        """The answer's status and headers, and what else has come on the connection by a moment later."""
        self.s.sendall(("%s %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n%s\r\n" % (method, path, self.port, more)).encode())
        got = b""
        while b"\r\n\r\n" not in got:
            piece = self.s.recv(65536)
            self.assertTrue(piece, "the connection closed after %r" % got[:200])
            got += piece
        head, rest = got.split(b"\r\n\r\n", 1)
        self.s.settimeout(0.3)
        try:
            while True:
                piece = self.s.recv(65536)
                if not piece:
                    break
                rest += piece
        except socket.timeout:
            pass
        self.s.settimeout(10)
        lines = head.decode("latin-1").split("\r\n")
        return int(lines[0].split()[1]), {k.lower(): v for k, v in (line.split(": ", 1) for line in lines[1:])}, rest

    def test_nothing_comes_after_already_have_it(self):
        for method, path, more, status in (("GET", "/client/app.js", 'If-None-Match: "now"\r\n', 304), ("GET", "/nothing", "", 204),
                                           ("HEAD", "/client/app.js", "", 200), ("HEAD", "/as-it-comes", "", 200)):
            with self.subTest(method + " " + path):
                got, headers, rest = self.ask(method, path, more)
                self.assertEqual((got, rest), (status, b""))
                self.assertNotIn("transfer-encoding", headers)
                got, headers, rest = self.ask("GET", "/client/app.js")           # the next one, on the same connection
                self.assertEqual((got, rest), (200, SCRIPT))

    def test_a_whole_answer_is_passed_on_whole(self):
        got, headers, rest = self.ask("GET", "/client/app.js")
        self.assertEqual((got, headers["content-length"], rest), (200, str(len(SCRIPT)), SCRIPT))
        got, headers, rest = self.ask("GET", "/as-it-comes")                     # no length from Sofa: in pieces, with their end
        self.assertEqual((got, headers["transfer-encoding"]), (200, "chunked"))
        self.assertTrue(rest.endswith(b"\r\n0\r\n\r\n"))


if __name__ == "__main__":
    unittest.main()
