"""The web app in a browser, at the sizes people use it: the header on one line from a tablet held upright to a wide
screen, an admin's episode rows, and a video the Fire TV app's own player couldn't play going on in the page from where
it stopped."""
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest

from tests import LIBRARY, video
from sofa import auth, store, web
from sofa.library import LIBRARY as LIB
from tests.test_box_speed import Page, chrome, free_port

# Inside the Fire TV app (no Sofa Box): the app's own player, which records what it was asked to play.
TV_APP = """window.__played = [];
window.SofaNative = { play: s => { window.__played.push(JSON.parse(s)); }, caps: () => "{}", status: () => "{}", servers: () => "[]",
                      appVersion: () => "0", control: () => "", choose: () => "" };"""


def ffmpeg():
    return shutil.which("ffmpeg")


class InABrowser(unittest.TestCase):
    STUB = ""

    @classmethod
    def setUpClass(cls):
        if cls is InABrowser:
            raise unittest.SkipTest("the ones below")
        if not chrome():
            raise unittest.SkipTest("no Chrome or Chromium here")
        cls.httpd = web.Server(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.sofa = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        for name, admin in (("layout-admin", True), ("layout-viewer", False)):
            if not store.q1("SELECT 1 FROM users WHERE name = ?", name):
                auth.create_user(name, "password123", admin=admin)
        cls.dir = tempfile.mkdtemp(prefix="sofa-layout-")
        cls.devtools = free_port()
        cls.chrome = subprocess.Popen([chrome(), "--headless=new", "--no-sandbox", "--no-first-run", "--disable-gpu", "--mute-audio",
                                       "--autoplay-policy=no-user-gesture-required", "--disable-renderer-backgrounding",
                                       "--disable-background-timer-throttling", "--window-size=1280,800",
                                       "--remote-debugging-port=%d" % cls.devtools, "--user-data-dir=" + os.path.join(cls.dir, "profile"),
                                       "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.page = Page(cls.devtools, "about:blank")
        cls.page.call("Page.enable")
        if cls.STUB:
            cls.page.call("Page.addScriptToEvaluateOnNewDocument", {"source": cls.STUB})

    @classmethod
    def tearDownClass(cls):
        cls.page.close()
        cls.chrome.terminate()
        try:
            cls.chrome.wait(10)
        except subprocess.TimeoutExpired:
            cls.chrome.kill()
        shutil.rmtree(cls.dir, ignore_errors=True)
        cls.httpd.shutdown()

    def size(self, width, height=900):
        self.page.call("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.3)

    def open(self, where, who="layout-admin", lang="en", width=1280):
        p = self.page
        self.size(width)
        p.call("Page.navigate", {"url": self.sofa + "/client/manifest.webmanifest"})
        time.sleep(0.4)
        p.value("fetch('/api/logout',{method:'POST',headers:{'X-Sofa':'1','Content-Type':'application/json'},body:'{}'}).then(()=>1,()=>0)")
        self.assertEqual(p.value("fetch('/api/login',{method:'POST',headers:{'X-Sofa':'1','Content-Type':'application/json'},"
                                 "body:JSON.stringify({name:%s,password:'password123'})}).then(r=>r.status)" % json.dumps(who)), 200)
        p.value("localStorage.clear(); sessionStorage.setItem('sofaPicked','1'); localStorage.setItem('sofa.tv','false');"
                "localStorage.setItem('sofa.lang', %s); localStorage.setItem('sofa.installAsk', Date.now()); 1" % json.dumps(json.dumps(lang)))
        p.call("Page.navigate", {"url": self.sofa + "/?t=%f%s" % (time.time(), where)})
        self.until("document.querySelector('#view h1, #view .hero') && !document.querySelector('#nav').hidden")
        return p

    def until(self, expression, timeout=30):
        end = time.time() + timeout
        while time.time() < end:
            if self.page.value(expression):
                return
            time.sleep(0.15)
        self.fail("never true: %s (at %s: %s)" % (expression, self.page.value("location.hash"),
                                                 self.page.value("document.querySelector('#view').innerText.slice(0, 200)")))


HEADER = """(() => {
  const W = innerWidth, bar = document.querySelector('#bar'), nav = document.querySelector('#nav'), nr = nav.getBoundingClientRect();
  const shown = el => el.getBoundingClientRect().width > 0 && getComputedStyle(el).display !== 'none';
  const past = [...bar.querySelectorAll('a, button, input')].filter(shown).filter(el => el.getBoundingClientRect().right > W + 0.5)
    .map(el => (el.getAttribute('aria-label') || el.textContent || '').trim());
  const items = [...nav.querySelectorAll('a')].filter(a => !a.hidden);
  const inSight = items.filter(shown).filter(a => { const r = a.getBoundingClientRect(); return r.left >= nr.left - 0.5 && r.right <= nr.right + 0.5; });
  const more = nav.querySelector('.nav-more');
  return { past, out: items.filter(a => !inSight.includes(a) && a !== more).map(a => a.textContent.trim()), more: inSight.includes(more),
           search: [...document.querySelectorAll('#searchBox input, #searchBtn')].some(shown), fit: bar.dataset.fit || '',
           tall: Math.round(bar.getBoundingClientRect().height) };
})()"""


class TheHeader(InABrowser):
    """Until 1.5.53 the header didn't fit most screens. From 761 to 1180 px (a tablet held upright, a small laptop) the
    sections scrolled sideways with no bar to show it: at 768 px Home alone was in sight. From 1181 px to past 1500, an
    admin's Sign out and Theme were past the right edge (and a viewer's Sign out up to 1340); in Spanish, the profile
    button too. Now it folds a step at a time, and only as far as it must."""

    def check(self, who, lang, widths):
        self.open("#/movies", who=who, lang=lang)
        for w in widths:
            self.size(w)
            end = time.time() + 8                                     # (folded on the next frame after a resize)
            h = self.page.value(HEADER)
            while (h["past"] or h["out"] and not h["more"]) and time.time() < end:
                time.sleep(0.2)
                h = self.page.value(HEADER)
            with self.subTest(who=who, lang=lang, width=w):
                self.assertEqual(h["past"], [], "past the right edge")
                # every section either in sight or under More, never in a strip that scrolls with no bar
                if h["out"]:
                    self.assertTrue(h["more"], "%s out of sight with no More" % h["out"])
                self.assertTrue(h["search"])
                self.assertLess(h["tall"], 90)                        # (one line)
        return h

    def test_an_admin_from_a_tablet_to_a_wide_screen(self):
        self.check("layout-admin", "en", (768, 820, 941, 1024, 1180, 1181, 1280, 1366, 1440, 1536))

    def test_in_spanish(self):
        self.check("layout-admin", "es", (768, 1024, 1280, 1366))

    def test_a_viewer(self):
        self.check("layout-viewer", "en", (768, 1280))

    def test_nothing_folds_on_a_wide_screen(self):
        h = self.check("layout-admin", "en", (1920,))
        self.assertEqual((h["fit"], h["out"], h["more"]), ("", [], False))

    def test_on_a_tablet_more_is_lit_for_its_own_pages(self):
        self.open("#/live", width=800)
        self.until("document.querySelector('#bar').dataset.fit === '3'")
        self.assertTrue(self.page.value("document.querySelector('#nav .nav-more').classList.contains('lit')"))
        self.page.value("location.hash = '#/movies'; 1")
        self.until("!document.querySelector('#nav .nav-more').classList.contains('lit')")


class AnAdminsEpisodeRows(InABrowser):
    """An admin's episode row has Manage beside the watched tick. The row was a grid of three columns for four parts,
    so Manage fell to a line of its own under the picture, and every row was taller for it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for e in (1, 2, 3):
            video(os.path.join(LIBRARY, "Shows", "Layout Lane", "Season 1", "Layout Lane - S01E0%d.mp4" % e))
        LIB.scan("tests")

    def test_manage_sits_beside_the_tick(self):
        for width in (1280, 375):
            self.open("#/shows", width=width)
            self.until("[...document.querySelectorAll('a[href^=\"#/show/\"]')].some(a => /layout lane/i.test(a.textContent))")
            self.page.value("location.hash = [...document.querySelectorAll('a[href^=\"#/show/\"]')]"
                            ".find(a => /layout lane/i.test(a.textContent)).getAttribute('href'); 1")
            self.until("document.querySelectorAll('.episode [data-manage]').length === 3")
            rows = self.page.value("""[...document.querySelectorAll('.episode')].map(row => {
              const r = e => { const x = (e ? row.querySelector(e) : row).getBoundingClientRect(); return { left: x.left, right: x.right, top: x.top, bottom: x.bottom, height: x.height }; };
              return { thumb: r('.ep-thumb'), tick: r('[data-watched]'), manage: r('[data-manage]'), row: r('') };
            })""")
            for row in rows:
                with self.subTest(width=width):
                    self.assertGreaterEqual(row["manage"]["left"], row["thumb"]["right"])      # not under the picture
                    self.assertLessEqual(row["manage"]["bottom"], row["row"]["bottom"])
                    self.assertLess(row["manage"]["top"], row["thumb"]["bottom"])             # no line of its own


@unittest.skipUnless(ffmpeg(), "no ffmpeg here")
class TheTvAppsPlayerCouldntPlayIt(InABrowser):
    """Inside the Fire TV app, Android's player plays a video; when it can't, the page's own player takes over. It used
    to say "The box's player couldn't start this" (there's no box), and to start from where the video had begun, not
    from where Android's player stopped."""
    STUB = TV_APP

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        folder = os.path.join(LIBRARY, "Movies", "Handover Film (2001)")
        os.makedirs(folder, exist_ok=True)
        cls.film = os.path.join(folder, "Handover Film (2001).mp4")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=5:duration=120",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=120", "-c:v", "libx264", "-preset", "ultrafast",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", cls.film], check=True, timeout=180)
        LIB.scan("tests")

    def test_it_goes_on_in_the_page_from_where_it_stopped(self):
        p = self.open("#/movies")
        self.until("[...document.querySelectorAll('a[href^=\"#/movie/\"]')].some(a => /handover/i.test(a.textContent))")
        p.value("location.hash = [...document.querySelectorAll('a[href^=\"#/movie/\"]')]"
                ".find(a => /handover/i.test(a.textContent)).getAttribute('href'); 1")
        self.until("!!document.querySelector('#view .actions [data-play]')")
        p.value("document.querySelector('#view .actions [data-play]').click(); 1")
        self.until("window.__played.length === 1")
        self.assertEqual(p.value("document.querySelector('#player').hidden"), True)     # (Android's player has it)
        # Android's player stopped a minute in: it can't decode the picture
        p.value("window.sofaNativeDone({ item: window.__played[0].item, failed: true, error: \"this device can't decode it\", t: 60, d: 120 }); 1")
        self.until("!document.querySelector('#player').hidden && document.querySelector('#player video').currentTime > 0", timeout=40)
        self.assertGreater(p.value("document.querySelector('#player video').currentTime"), 55)
        toast = p.value("[...document.querySelectorAll('.toast')].map(t => t.textContent).join(' ')")
        self.assertIn("This TV's player couldn't play this (this device can't decode it)", toast)
        self.assertNotIn("box", toast)
        p.value("document.querySelector('#player [data-act=close]').click(); 1")


if __name__ == "__main__":
    unittest.main()
