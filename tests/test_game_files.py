"""What Sofa gives a page game played in the Sofa app: its page, the engine, and the files a bigger game keeps beside its page
(packs/, .bin or .json: deploy/sofa-box/games/ENGINE.md, Packs). Asked of a running server, and once by the engine itself
in a browser: only from the game's own folder, only for somebody signed in, and to no page of another address."""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

from tests.test_box_speed import Page, chrome, free_port
from sofa import auth, store, web

MARSH = bytes(range(256)) * 40                      # (every byte there is: nothing on the way may read it as text)
PAGE = """<!doctype html><title>Stand-in</title><script src="../pad.js"></script><script src="../low3d.js"></script>"""


class GameFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="sofa-game-files-")
        cls.games = os.path.join(cls.dir, "games")
        os.makedirs(os.path.join(cls.games, "stand-in", "packs", "birds"))
        for name in ("low3d.js", "pad.js"):
            shutil.copy(os.path.join(web.GAMES_DIR, name), cls.games)
        for rel, data in {"stand-in/index.html": PAGE.encode(), "stand-in/packs/marsh.bin": MARSH, "stand-in/packs/birds/heron.bin": b"\0heron",
                          "stand-in/packs/words.json": b'{"heron":"garza"}', "stand-in/packs/run.sh": b"#!/bin/sh\n", "stand-in/packs/notes.txt": b"notes",
                          "stand-in/packs/old.bin.bak": b"old", "../beside.bin": b"not a game's"}.items():
            with open(os.path.join(cls.games, *rel.split("/")), "wb") as f:
                f.write(data)
        cls.patch = mock.patch.object(web, "GAMES_DIR", cls.games)
        cls.patch.start()
        cls.httpd = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        if not store.q1("SELECT 1 FROM users WHERE name = 'game-files'"):
            auth.create_user("game-files", "password123")
        req = urllib.request.Request(cls.base + "/api/login", json.dumps({"name": "game-files", "password": "password123"}).encode(),
                                     {"X-Sofa": "1", "Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=20) as r:
            cls.cookie = r.headers["Set-Cookie"].split(";")[0]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.patch.stop()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def ask(self, path, cookie=True, **headers):
        if cookie:
            headers["Cookie"] = self.cookie
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                    urllib.request.Request(self.base + path, headers=headers), timeout=20) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.headers, e.read()

    def test_a_game_s_own_files_come_as_they_are(self):
        code, headers, body = self.ask("/games/stand-in/packs/marsh.bin?v=3f9a", **{"Accept-Encoding": "gzip"})
        self.assertEqual((code, body == MARSH), (200, True))
        self.assertEqual((headers["Content-Type"], headers["Content-Length"], headers["Content-Encoding"]), ("application/octet-stream", str(len(MARSH)), None))
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.ask("/games/stand-in/packs/marsh.bin", **{"If-None-Match": headers["ETag"]})[0], 304)    # (asked again: not sent again)
        self.assertEqual(self.ask("/games/stand-in/packs/birds/heron.bin")[2], b"\0heron")
        self.assertEqual(json.loads(self.ask("/games/stand-in/packs/words.json")[2]), {"heron": "garza"})

    def test_nothing_else_there_and_nothing_outside(self):
        for path in ("packs/run.sh", "packs/notes.txt", "packs/old.bin.bak", "packs/none.bin", "packs/", "../../beside.bin", "packs/../../../beside.bin",
                     "..%2f..%2fbeside.bin", "%2e%2e/%2e%2e/beside.bin"):
            self.assertEqual(self.ask("/games/stand-in/" + path)[0], 404, path)
        self.assertEqual(self.ask("/games//" + os.path.join(self.dir, "beside.bin"))[0], 404)
        self.assertEqual(self.ask("/games/art/marsh.bin")[0], 404)                  # (the games' pictures: .jpg and nothing else)

    def test_only_for_somebody_signed_in_and_no_other_address_s_page(self):
        code, headers, body = self.ask("/games/stand-in/packs/marsh.bin", cookie=False)
        self.assertEqual((code, MARSH[:64] in body), (401, False))
        code, headers, body = self.ask("/games/stand-in/packs/marsh.bin", Origin="https://far.example")
        self.assertIsNone(headers["Access-Control-Allow-Origin"])                   # a page of another address can't read it

    @unittest.skipUnless(chrome(), "needs Chrome")
    def test_the_engine_fetches_them_in_a_browser(self):
        port, p = free_port(), None
        proc = subprocess.Popen([chrome(), "--headless=new", "--no-sandbox", "--no-first-run", "--disable-gpu", "--mute-audio", "--remote-debugging-port=%d" % port,
                                 "--user-data-dir=" + os.path.join(self.dir, "chrome"), "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            p = Page(port, "about:blank")
            p.call("Network.enable")
            name, value = self.cookie.split("=", 1)
            p.call("Network.setCookie", {"name": name, "value": value, "url": self.base})
            loaded = p.call("Page.navigate", {"url": self.base + "/games/stand-in/index.html"})
            self.assertNotIn("errorText", loaded)
            for _ in range(100):
                if p.value("document.readyState === 'complete' && !!(window.Low3D && Low3D.Packs)"):
                    break
                p.value("new Promise(r => setTimeout(r, 100))")
            got = p.value("""(async () => { const P = new Low3D.Packs({ files: { "marsh.bin": { v: "3f9a", bytes: 10240 }, "words.json": {}, "run.sh": {} } }), out = {};
              const [marsh, words] = await P.load("marsh.bin", "words.json"), b = new Uint8Array(marsh);
              out.marsh = [b.length, b.every((x, i) => x === i % 256)]; out.words = words.heron; out.progress = P.progress("marsh.bin");
              out.not = await P.load("run.sh").then(() => "came", e => e.message); return out; })()""")
            self.assertEqual(got, {"marsh": [10240, True], "words": "garza", "progress": 1, "not": "Packs: run.sh answered 404"})
        finally:
            if p:
                p.ws.sock.close()
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    unittest.main()
