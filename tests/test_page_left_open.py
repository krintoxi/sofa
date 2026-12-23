"""The web app over a day and over weeks: a page load isn't sent what the browser already has, a page nobody sees stops
asking, the banner's clips rest when nobody's there, and a channel left on keeps only the last of what was watched."""
import gzip
import http.client
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from tests import LIBRARY, video
from sofa import config, live, web
from sofa.library import LIBRARY as LIB
from tests.test_web_layout import InABrowser, ffmpeg


class TheAppsOwnFiles(unittest.TestCase):
    """Every page load asks for the app's files again, so an update shows at once. All of them were sent again too,
    changed or not, and gzipped again each time."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="sofa-own-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.words = b"/* the app */ " * 1000
        self.write("app.js", self.words)
        os.makedirs(os.path.join(self.dir, "vendor"))
        self.write(os.path.join("vendor", "hls.min.js"), self.words)
        for p in (mock.patch.object(web, "CLIENT_DIR", self.dir), mock.patch.dict(web._kept, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        self.httpd = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def write(self, name, data, at=1_700_000_000):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(data)
        os.utime(path, (at, at))

    def ask(self, path, method="GET", **headers):
        c = http.client.HTTPConnection(*self.httpd.server_address[:2], timeout=10)
        self.addCleanup(c.close)
        c.request(method, path, headers={k.replace("_", "-"): v for k, v in headers.items()})
        r = c.getresponse()
        return r.status, r.headers, r.read()

    def test_a_file_the_browser_has_is_not_sent_again(self):
        status, head, body = self.ask("/client/app.js", Accept_Encoding="gzip")
        self.assertEqual((status, head["Content-Encoding"], head["Cache-Control"]), (200, "gzip", "no-cache"))
        self.assertEqual(gzip.decompress(body), self.words)
        status, again, body = self.ask("/client/app.js", Accept_Encoding="gzip", If_None_Match='"other", ' + head["ETag"])
        self.assertEqual((status, body, again["ETag"], again["Cache-Control"]), (304, b"", head["ETag"], "no-cache"))
        self.assertEqual(again["X-Frame-Options"], "SAMEORIGIN")

    def test_without_gzip_it_is_sent_as_it_is(self):
        status, head, body = self.ask("/client/app.js")
        self.assertEqual((status, head["Content-Encoding"], body), (200, None, self.words))
        self.assertEqual(int(self.ask("/client/app.js", method="HEAD")[1]["Content-Length"]), len(self.words))

    def test_a_changed_file_is_sent_at_once(self):
        tag = self.ask("/client/app.js")[1]["ETag"]
        new = self.words.replace(b"app", b"APP")                  # (as long as it was)
        self.write("app.js", new, at=1_700_000_100)
        status, head, body = self.ask("/client/app.js", If_None_Match=tag)
        self.assertEqual((status, body), (200, new))
        self.assertNotEqual(head["ETag"], tag)

    def test_an_update_that_keeps_the_files_date_is_seen_after_the_restart(self):
        tag = self.ask("/client/app.js")[1]["ETag"]
        self.write("app.js", self.words.replace(b"app", b"APP"))  # the same length, the same date
        web._kept.clear()                                         # (an update starts Sofa again)
        self.assertEqual(self.ask("/client/app.js", If_None_Match=tag)[0], 200)

    def test_bundled_libraries_are_still_kept_a_week(self):
        self.assertEqual(self.ask("/client/vendor/hls.min.js")[1]["Cache-Control"], "private, max-age=604800")

    def test_what_is_kept_in_memory_has_a_limit(self):
        with mock.patch.object(web, "KEPT_FILES", 5):
            for i in range(40):
                self.write("f%d.js" % i, self.words + b"%d" % i)
                self.assertEqual(self.ask("/client/f%d.js" % i)[0], 200)
                self.assertLessEqual(len(web._kept), 5)
        with mock.patch.object(web, "KEPT_BYTES", 10):
            self.ask("/client/app.js")
            self.assertLessEqual(len(web._kept), 1)


# The page's clock can be put forward (__later), its minute is a fifth of a second, and it can be told nobody sees it.
CLOCK = """(() => { const now = Date.now, every = window.setInterval, ask = window.fetch;
  window.__later = 0; Date.now = () => now() + window.__later;
  window.setInterval = (f, ms, ...a) => every(f, ms === 60000 ? 200 : ms, ...a);
  window.__asked = 0; window.fetch = (u, o) => { if (String(u).includes("/api/library?since=")) window.__asked++; return ask(u, o); };
  window.__hidden = false; Object.defineProperty(document, "hidden", { get: () => window.__hidden });
  window.__clips = 0; new MutationObserver(l => l.forEach(m => m.addedNodes.forEach(n => { if (n.classList && n.classList.contains("hero-clip")) window.__clips++; })))
    .observe(document, { subtree: true, childList: true }); })()"""


class NobodyThere(InABrowser):
    STUB = CLOCK

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        video(os.path.join(LIBRARY, "Movies", "Left Open (2003)", "Left Open (2003).mp4"))
        LIB.scan("tests")

    def test_a_page_nobody_sees_stops_asking_and_looks_when_it_is_back(self):
        p = self.open("#/mylist")
        self.until("window.__asked >= 2")                                        # in front: once a minute
        p.value("window.__hidden = true; 1")
        time.sleep(0.5)
        before = p.value("window.__asked")
        time.sleep(2)                                                            # (ten minutes, by its clock)
        self.assertEqual(p.value("window.__asked"), before)
        # back in front: at once, not a minute later (counted before the page's own minute can come round)
        self.assertEqual(p.value("(() => { const n = window.__asked; window.__later = 600000; window.__hidden = false;"
                                 "document.dispatchEvent(new Event('visibilitychange')); return window.__asked - n; })()"), 1)

    def test_the_banners_clips_rest_when_nobody_is_there(self):
        p = self.open("#/mylist")
        p.value("window.__later = 11 * 60000; location.hash = '#/'; 1")
        self.until("!!document.querySelector('.hero .slide.on[data-clip]')")
        time.sleep(4)                                                            # (a clip starts 2.6 s after its title comes on)
        self.assertEqual(p.value("window.__clips"), 0)
        p.value("location.hash = '#/mylist'; 1")
        self.until("!document.querySelector('.hero')")
        p.value("window.dispatchEvent(new Event('pointermove')); location.hash = '#/'; 1")      # someone's back
        self.until("window.__clips === 1", timeout=15)


@unittest.skipUnless(ffmpeg(), "no ffmpeg here")
class OneVideoAfterAnother(InABrowser):
    """Each video opened left a listener on the player for as long as the page was open."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        film = os.path.join(LIBRARY, "Movies", "Again Film (2004)", "Again Film (2004).mp4")
        os.makedirs(os.path.dirname(film), exist_ok=True)
        subprocess.run([ffmpeg(), "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=5:duration=60", "-c:v", "libx264",
                        "-preset", "ultrafast", "-pix_fmt", "yuv420p", film], check=True, timeout=60)
        LIB.scan("tests")

    def listeners(self):
        self.page.call("HeapProfiler.collectGarbage")
        time.sleep(0.3)
        self.page.call("HeapProfiler.collectGarbage")
        got = self.page.call("Performance.getMetrics")
        return next(m["value"] for m in got["metrics"] if m["name"] == "JSEventListeners")

    def test_nothing_is_left_on_the_player(self):
        p = self.open("#/movies")
        p.call("Performance.enable")
        link = "[...document.querySelectorAll('a[href^=\"#/movie/\"]')].find(a => /again film/i.test(a.textContent))"
        self.until("!!" + link)
        p.value("location.hash = %s.getAttribute('href'); 1" % link)
        counts = []
        for i in range(8):
            self.until("document.querySelector('#player').hidden && !!document.querySelector('#view .actions [data-play]')")
            if i in (2, 7):
                time.sleep(1)
                counts.append(self.listeners())
            p.value("document.querySelector('#view .actions [data-play]').click(); 1")
            self.until("!document.querySelector('#player').hidden && document.querySelector('#player video').currentTime > 0")
            p.value("document.querySelector('#player [data-act=close]').click(); 1")
        self.assertLessEqual(counts[1], counts[0] + 1)                           # (5 more videos: it was 5 more listeners)


class Feed(BaseHTTPRequestHandler):
    """A channel that keeps all it has sent in its list, ten times as fast as real life."""
    folder, start, base = "", 0.0, ""

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/list.m3u":
            data, kind = ("#EXTM3U\n#EXTINF:-1 group-title=\"News\",Left On\n%s/on/index.m3u8\n" % Feed.base).encode(), "audio/x-mpegurl"
        elif self.path.endswith("index.m3u8"):
            Feed.start = Feed.start or time.time()
            n = min(150, 8 + int((time.time() - Feed.start) * 10 / 2))
            data, kind = ("#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n#EXT-X-MEDIA-SEQUENCE:0\n" +
                          "".join("#EXTINF:2.0,\ns%03d.ts\n" % i for i in range(n))).encode(), "application/vnd.apple.mpegurl"
        else:
            with open(os.path.join(Feed.folder, os.path.basename(self.path)), "rb") as f:
                data, kind = f.read(), "video/mp2t"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@unittest.skipUnless(ffmpeg(), "no ffmpeg here")
class AChannelLeftOn(InABrowser):
    """The player's library keeps everything watched unless it's told not to: a channel left on filled as much memory as
    the browser would give it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Feed.folder = os.path.join(cls.dir, "feed")
        os.makedirs(Feed.folder)
        subprocess.run([ffmpeg(), "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=5:duration=300", "-c:v", "libx264",
                        "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-g", "10", "-f", "hls", "-hls_time", "2", "-hls_list_size", "0",
                        "-hls_segment_filename", os.path.join(Feed.folder, "s%03d.ts"), os.path.join(Feed.folder, "all.m3u8")], check=True, timeout=120)
        cls.feed = ThreadingHTTPServer(("127.0.0.1", 0), Feed)
        Feed.base = "http://127.0.0.1:%d" % cls.feed.server_address[1]
        threading.Thread(target=cls.feed.serve_forever, daemon=True).start()
        cls.before = {k: config.get(k) for k in ("offline", "live_playlists", "live_check", "archive_channels", "retro_eras")}
        config.update({"offline": False, "live_check": False, "archive_channels": False, "retro_eras": False,
                       "live_playlists": [{"name": "Left on", "url": Feed.base + "/list.m3u"}]})
        live.refresh(force=True)

    @classmethod
    def tearDownClass(cls):
        config.update(cls.before)
        live.refresh()
        cls.feed.shutdown()
        super().tearDownClass()

    def test_only_the_last_of_it_is_kept(self):
        channel = next(c["id"] for c in live.all_channels() if c["name"] == "Left On")
        for tv, behind in ((False, 90), (True, 30)):
            with self.subTest(tv=tv):
                Feed.start = 0.0
                p = self.open("#/live")
                p.value("localStorage.setItem('sofa.tv', '%s'); localStorage.setItem('sofa.liveLook', '\"list\"'); location.reload(); 1" % json.dumps(tv))
                self.until("document.readyState === 'complete' && document.documentElement.classList.contains('tv') === %s && "
                           "!!document.querySelector('[data-live=%s]')" % (json.dumps(tv), json.dumps(channel)))
                p.value("document.querySelector('[data-live=%s]').click(); 1" % json.dumps(channel))
                self.until("document.querySelector('#player video').currentTime > 0")
                played = "(v => { v.playbackRate = 10; v.play().catch(() => {}); return v.currentTime - v.buffered.start(0); })(document.querySelector('#player video'))"
                began = p.value("document.querySelector('#player video').currentTime")
                self.until("(v => { v.playbackRate = 10; return v.currentTime > %f; })(document.querySelector('#player video'))" % (began + behind + 60), timeout=60)
                kept = p.value(played)
                self.assertLess(kept, behind + 25)                               # (cleared a part at a time)
                self.assertGreater(kept, behind - 15)                            # ...and ← still has somewhere to go
                p.value("document.querySelector('#player [data-act=close]').click(); 1")


if __name__ == "__main__":
    unittest.main()
