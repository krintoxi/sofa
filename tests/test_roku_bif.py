"""The Roku's seek-bar pictures (/media/<id>/trick.bif: sofa/trickplay.py) and the key that opens them and the subtitles
for a player that fetches them without the channel's sign-in (sofa/sidekeys.py).

The pictures are cut from a real video whose brightness climbs steadily, so each one says when it was taken."""
import gc
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

from tests import LIBRARY
from sofa import auth, media, sidekeys, store, trickplay, web
from sofa.library import LIBRARY as LIB
from tests.test_roku_channel import CAPS, Roku, esc

SECONDS = 700                       # 70 pictures: more than one sheet's 64


def read_bif(data):
    """[(milliseconds, JPEG)] as Roku's description of the format has it (developer.roku.com, "Trick mode")."""
    assert data[:8] == bytes((0x89, 0x42, 0x49, 0x46, 0x0D, 0x0A, 0x1A, 0x0A))
    version, count, unit = struct.unpack("<III", data[8:20])
    assert version == 0 and data[20:64] == bytes(44)
    index = [struct.unpack("<II", data[64 + 8 * i:72 + 8 * i]) for i in range(count + 1)]
    assert index[-1] == (0xFFFFFFFF, len(data))
    assert index[0][1] == 64 + 8 * (count + 1)
    return [(index[i][0] * unit, data[index[i][1]:index[i + 1][1]]) for i in range(count)]


def brightness(jpegs):
    """Each picture's, 0 to 255 (JPEGs one after another)."""
    return subprocess.run([media.tool("ffmpeg"), "-loglevel", "error", "-f", "mjpeg", "-i", "-", "-vf", "scale=1:1", "-pix_fmt", "gray",
                           "-f", "rawvideo", "-"], input=jpegs, capture_output=True, timeout=60).stdout


@unittest.skipUnless(media.tool("ffmpeg"), "needs ffmpeg")
class SeekBar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.film = os.path.join(LIBRARY, "Movies", "Roku Bif Film (2001)", "Roku Bif Film (2001).mp4")
        os.makedirs(os.path.dirname(cls.film), exist_ok=True)
        frames = b"".join(bytes([30 + n * 200 // SECONDS]) * (160 * 90) for n in range(SECONDS))      # one a second
        subprocess.run([media.tool("ffmpeg"), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "160x90",
                        "-r", "1", "-i", "-", "-pix_fmt", "yuv420p", "-g", "5", "-preset", "ultrafast", cls.film],
                       input=frames, check=True, timeout=120)
        with open(os.path.splitext(cls.film)[0] + ".en.srt", "w", encoding="utf-8") as f:
            f.write("1\n00:00:01,000 --> 00:00:02,000\nHello\n")
        LIB.scan("tests")
        cls.httpd = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        if not store.q1("SELECT 1 FROM users WHERE name = 'bif-viewer'"):
            auth.create_user("bif-viewer", "password123")
        cls.user = store.q1("SELECT id FROM users WHERE name = 'bif-viewer'")["id"]
        cls.cache = trickplay.CACHE
        trickplay.CACHE = tempfile.mkdtemp()
        same = lambda path: os.path.normcase(os.path.normpath(path))        # Windows writes the same path with other slashes
        cls.item = next(i for i in LIB.items.values() if same(i["path"]) == same(cls.film))
        assert trickplay.make(cls.item)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(trickplay.CACHE, ignore_errors=True)
        trickplay.CACHE = cls.cache
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def setUp(self):
        self.token = auth.start_session(self.user, "127.0.0.1", "Roku")
        self.tv = Roku(self.base, self.token)

    def fetch(self, path, headers=None):
        """As Roku's player does it: no sign-in, no X-Sofa."""
        try:
            with self.tv.opener.open(urllib.request.Request(self.base + path, headers=headers or {}), timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

    def plan(self, more="keys=1&"):
        status, plan = self.tv.call("GET", "/api/play/%s?%s%s" % (esc(self.item["id"]), more, CAPS))
        self.assertEqual(status, 200)
        return plan

    def side(self, what, key, more=""):
        return "/media/%s/%s?%sk=%s" % (esc(self.item["id"]), what, more, key)

    def test_the_pictures_are_in_order_and_on_time(self):
        plan = self.plan()
        self.assertTrue(plan["scrub"] and plan["key"])
        status, data = self.fetch(self.side("trick.bif", plan["key"]))
        self.assertEqual(status, 200)
        pictures = read_bif(data)
        self.assertEqual([at for at, _ in pictures], [i * 10000 for i in range(70)])     # (no empty places from sheet two)
        film = brightness(subprocess.run([media.tool("ffmpeg"), "-loglevel", "error", "-i", self.film, "-vf", "fps=1/10,scale=320:180:out_range=full",
                                          "-c:v", "mjpeg", "-f", "image2pipe", "-"], capture_output=True, timeout=60).stdout)
        mine = brightness(b"".join(p for _, p in pictures))
        self.assertEqual((len(film), len(mine)), (70, 70))
        self.assertGreater(film[68] - film[1], 150)     # (it does climb: a picture in the wrong place would show)
        self.assertLess(max(abs(a - b) for a, b in zip(film, mine)), 6, (list(film), list(mine)))

    def test_a_converted_stream_that_starts_partway(self):
        """Its first picture is the one nearest where the stream starts."""
        key = self.plan()["key"]
        whole = read_bif(self.fetch(self.side("trick.bif", key))[1])
        part = read_bif(self.fetch(self.side("trick.bif", key, "offset=298.6&"))[1])
        self.assertEqual([p for _, p in part], [p for _, p in whole[30:]])
        self.assertEqual([at for at, _ in part], [i * 10000 for i in range(40)])
        for odd in ("nan", "inf", "-5", "x", "99999999"):
            status, data = self.fetch(self.side("trick.bif", key, "offset=%s&" % odd))
            self.assertEqual(status, 200, odd)
            self.assertTrue(read_bif(data), odd)

    def test_a_part_of_the_file(self):
        """Roku's player may read the index first: ranges work."""
        key = self.plan()["key"]
        data = self.fetch(self.side("trick.bif", key))[1]
        self.assertEqual(self.fetch(self.side("trick.bif", key), {"Range": "bytes=0-63"}), (206, data[:64]))

    def test_the_key_opens_the_subtitles_too(self):
        plan = self.plan()
        subs = plan["subtitles"][0]["url"]
        self.assertNotIn("?", subs)                     # (sideUrl adds to it; an older channel uses it as it is)
        self.assertEqual(self.fetch(subs)[0], 401)
        status, text = self.fetch(subs + "?k=" + plan["key"])
        self.assertEqual(status, 200)
        self.assertIn(b"Hello", text)

    def test_the_key_opens_nothing_else(self):
        key = self.plan()["key"]
        for what in ("file", "ahead", "stream", "trick.json", "trick/0.jpg", "preview.mp4"):
            self.assertEqual(self.fetch(self.side(what, key))[0], 401, what)
        for path in ("/api/library", "/api/progress", "/api/play/" + esc(self.item["id"])):
            self.assertEqual(self.fetch(path + "?k=" + key)[0], 401, path)
        self.assertEqual(self.fetch("/media/m%%3Aanother/trick.bif?k=%s" % key)[0], 401)
        self.assertEqual(self.fetch(self.side("trick.bif", "wrong"))[0], 401)
        self.assertEqual(self.fetch(self.side("trick.bif", ""))[0], 401)

    def test_only_at_home(self):
        key = self.plan()["key"]
        with mock.patch.object(web.Handler, "network", return_value="internet"):
            self.assertNotEqual(self.fetch(self.side("trick.bif", key))[0], 200)

    def test_signed_out_or_too_old_it_opens_nothing(self):
        key = self.plan()["key"]
        with mock.patch.object(sidekeys.time, "time", return_value=time.time() + sidekeys.LIFETIME + 5):
            self.assertIsNone(sidekeys.token_for(key, self.item["id"]))
        self.assertEqual(self.fetch(self.side("trick.bif", key))[0], 200)
        self.assertEqual(self.tv.call("POST", "/api/logout", {})[0], 200)
        self.assertEqual(self.fetch(self.side("trick.bif", key))[0], 401)

    def test_only_an_app_that_asks_gets_a_key(self):
        plan = self.plan("")
        self.assertNotIn("key", plan)
        self.assertNotIn("scrub", plan)

    def test_no_pictures_yet(self):
        """Not made yet (or switched off): the channel is told so, and Sofa makes them next."""
        with mock.patch.object(trickplay, "meta", return_value=None), mock.patch.object(trickplay, "want") as want:
            plan = self.plan()
            self.assertIs(plan["scrub"], False)
            want.assert_called()
            self.assertEqual(self.fetch(self.side("trick.bif", plan["key"]))[0], 404)


class Bounds(unittest.TestCase):
    """What's kept, over weeks: the last few hundred keys and the last few files."""

    @unittest.skipUnless(os.path.isdir("/dev/fd"), "counts open files")
    def test_a_visit_leaves_nothing_open(self):
        """Each connection opens the database; it's closed with the connection, not when Python next tidies up."""
        httpd = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        tv = Roku("http://127.0.0.1:%d" % httpd.server_address[1], "nobody")
        gc.collect()
        gc.disable()
        try:
            tv.call("GET", "/api/library")
            before = len(os.listdir("/dev/fd"))
            for _ in range(40):
                self.assertEqual(tv.call("GET", "/api/library")[0], 401)       # (looks the sign-in up)
            for _ in range(50):                      # (the last visit's thread is still going home)
                if len(os.listdir("/dev/fd")) <= before + 4:
                    break
                time.sleep(0.1)
            self.assertLessEqual(len(os.listdir("/dev/fd")), before + 4)
        finally:
            gc.enable()
            httpd.shutdown()
            httpd.server_close()

    def test_keys(self):
        with mock.patch.object(sidekeys, "_keys", type(sidekeys._keys)()):
            made = [sidekeys.make("token", "m:%d" % i) for i in range(sidekeys.MOST + 50)]
            self.assertEqual(len(sidekeys._keys), sidekeys.MOST)
            self.assertIsNone(sidekeys.token_for(made[0], "m:0"))
            self.assertEqual(sidekeys.token_for(made[-1], "m:%d" % (sidekeys.MOST + 49)), "token")
            with mock.patch.object(sidekeys.time, "time", return_value=time.time() + sidekeys.LIFETIME + 5):
                sidekeys.make("token", "m:new")
            self.assertEqual(len(sidekeys._keys), 1)

    def test_files(self):
        with tempfile.TemporaryDirectory() as cache, mock.patch.object(trickplay, "CACHE", cache):
            for i in range(trickplay.BIF_KEPT + 5):
                os.makedirs(os.path.join(cache, "%020d" % i))
                p = os.path.join(cache, "%020d" % i, "roku.bif")
                open(p, "w").close()
                os.utime(p, (1000 + i, 1000 + i))
                open(os.path.join(cache, "%020d" % i, "sheet000.jpg"), "w").close()
            trickplay._drop_old_bifs()
            left = sorted(d for d in os.listdir(cache) if os.path.exists(os.path.join(cache, d, "roku.bif")))
            self.assertEqual(left, ["%020d" % i for i in range(5, trickplay.BIF_KEPT + 5)])
            self.assertEqual(len([d for d in os.listdir(cache) if os.path.exists(os.path.join(cache, d, "sheet000.jpg"))]),
                             trickplay.BIF_KEPT + 5)            # (the sheets stay: they're the web app's)


if __name__ == "__main__":
    unittest.main()
