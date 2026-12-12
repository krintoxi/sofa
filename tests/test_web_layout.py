"""The web app in a browser, at the sizes people use it: the header on one line from a tablet held upright to a wide
screen, an admin's episode rows, a video the Fire TV app's own player couldn't play going on in the page from where
it stopped, and Movies and Shows on a phone with their posters in sight."""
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


# Movies and Shows on a phone: where the first poster starts, a word on two lines, a control past the screen's edge.
PHONE = """(() => {
  const shown = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
  const lines = e => { const tops = new Set(); for (const n of e.childNodes) if (n.nodeType === 3 && n.textContent.trim()) {
    const r = document.createRange(); r.selectNodeContents(n); [...r.getClientRects()].forEach(x => x.width > 1 && tops.add(Math.round(x.top / 6))); } return tops.size; };
  const card = document.querySelector('#view .grid > *');
  return {
    poster: card ? Math.round(card.getBoundingClientRect().top + scrollY) : null,
    wraps: [...document.querySelectorAll('#view .sorter button, #view .filter-tools button, #view .page-head .btn')].filter(b => shown(b) && lines(b) > 1).map(b => b.textContent.trim()),
    past: [...document.querySelectorAll('#view .page-head *, #view .filter-tools *')].filter(e => shown(e) && !e.closest('.genre-chips')
      && (e.getBoundingClientRect().right > innerWidth + 0.5 || e.getBoundingClientRect().left < -0.5)).map(e => (e.textContent || e.id).trim()),
    tools: shown(document.querySelector('[data-tools]')),
    headSort: shown(document.querySelector('.page-head .sorter')),
    seen: shown(document.querySelector('[data-seen]')),
    surpriseWords: document.querySelector('[data-surprise]').getBoundingClientRect().width > 80,      // (its words, not only its icon)
    open: document.querySelector('.filter-tools').classList.contains('open'),
    expanded: (document.querySelector('[data-tools]') || { getAttribute: () => null }).getAttribute('aria-expanded'),
    badge: (document.querySelector('.tools-n') || {}).textContent || '',
    focus: document.activeElement ? document.activeElement.outerHTML.slice(0, 60) : '',
  };
})()"""


def phone_library():
    """Films and a show with genres (more than a phone's row holds) and two audio languages, named in the files."""
    for name, genres, lang in (("Phone Row Film (2002)", ("Drama", "Comedy"), "Spanish"), ("Pocket Film (2004)", ("Drama", "Mystery"), "English"),
                               ("Far Row Film (2006)", ("Western", "Science Fiction", "Documentary", "War"), "English")):
        folder = os.path.join(LIBRARY, "Movies", name)
        video(os.path.join(folder, "%s [%s].mp4" % (name, lang)))
        with open(os.path.join(folder, "movie.nfo"), "w") as f:
            f.write("<movie>%s</movie>" % "".join("<genre>%s</genre>" % g for g in genres))
    video(os.path.join(LIBRARY, "Shows", "Phone Row Show", "Season 1", "Phone Row Show - S01E01.mp4"))
    with open(os.path.join(LIBRARY, "Shows", "Phone Row Show", "tvshow.nfo"), "w") as f:
        f.write("<tvshow><genre>Drama</genre><genre>Comedy</genre></tvshow>")
    LIB.scan("tests")


class MoviesAndShowsOnAPhone(InABrowser):
    """On a phone, Movies and Shows put a row each for the sort, Surprise me and the box, what you've watched and the
    audio under the genres, and words on two lines in them: at 375 x 667 the first poster started 525 px down, and on a
    320 px phone none was in sight. Now the box, Surprise me and "Sort and filter" share a row, and the rest opens
    under it; a bigger screen, TV mode and a Sofa Box are as they were."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        phone_library()

    def at(self, where, width, lang="en", height=667):
        self.open(where, who="layout-viewer", lang=lang, width=width)
        self.size(width, height)
        self.until("!!document.querySelector('#view .grid > *') && !!document.querySelector('.genre-chips') && !!document.querySelector('.filter-tools')")
        time.sleep(0.3)
        return self.page.value(PHONE)

    def click(self, selector):
        """Clicks the one in sight (the sort is drawn twice), and waits for the redraw."""
        self.page.value("[...document.querySelectorAll(%s)].find(b => b.getClientRects().length).click(); 1" % json.dumps(selector))
        time.sleep(0.3)
        return self.page.value(PHONE)

    def test_the_posters_start_in_the_first_screen(self):
        for where in ("#/movies", "#/shows"):
            for width, lang in ((320, "en"), (375, "en"), (414, "en"), (320, "es"), (375, "es")):
                m = self.at(where, width, lang)
                with self.subTest(where=where, width=width, lang=lang):
                    self.assertLess(m["poster"], 320)          # (was 470 to 546; the header and the genres are above it)
                    self.assertEqual(m["wraps"], [])
                    self.assertEqual(m["past"], [])
                    self.assertEqual((m["tools"], m["headSort"], m["seen"], m["surpriseWords"]), (True, False, False, False))

    def test_sort_and_filter_opens_and_stays_open_while_you_choose(self):
        for where, sort in (("#/movies", '[data-msort="year"]'), ("#/shows", '[data-sort="added"]')):
            with self.subTest(where=where):
                m = self.at(where, 375)
                self.assertEqual((m["open"], m["expanded"], m["badge"]), (False, "false", ""))
                m = self.click("[data-tools]")
                self.assertEqual((m["open"], m["expanded"], m["seen"]), (True, "true", True))
                self.assertIn("data-tools", m["focus"])
                self.assertEqual(m["wraps"], [])
                self.assertEqual(m["past"], [])
                m = self.click(sort)                                   # (a redraw: it stays open, the choice keeps the focus)
                self.assertTrue(m["open"])
                self.assertIn(sort[1:-1].split("=")[0], m["focus"])
                self.assertTrue(self.page.value("[...document.querySelectorAll(%s)].find(b => b.getClientRects().length).getAttribute('aria-pressed') === 'true'" % json.dumps(sort)))
                m = self.click('[data-seen="done"]')                   # nothing's watched here: nothing matches
                m = self.click("[data-tools]")
                self.assertEqual((m["open"], m["badge"]), (False, "1"))   # shut, and what's chosen still shows
                self.assertTrue(self.page.value("!!document.querySelector('.no-match [data-clear-filters]')"))
                m = self.click("[data-clear-filters]")
                self.assertEqual(m["badge"], "")
                self.assertIsNotNone(m["poster"])
                self.click("[data-tools]")
                self.click(sort.replace("year", "name").replace("added", "name"))

    def test_the_chosen_genre_is_in_sight_in_its_row(self):
        self.at("#/movies", 320)
        last = self.page.value("[...document.querySelectorAll('.genre-chips .chip')].pop().getAttribute('href')")
        self.page.value("location.hash = %s; 1" % json.dumps(last))
        self.until("document.querySelector('.genre-chips [aria-current=\"true\"]').getAttribute('href') === %s" % json.dumps(last))
        time.sleep(0.3)
        row = self.page.value("""(() => { const row = document.querySelector('.genre-chips'), on = row.querySelector('[aria-current="true"]');
          const r = row.getBoundingClientRect(), c = on.getBoundingClientRect();
          return { more: row.scrollWidth > row.clientWidth + 20, inside: c.left >= r.left - 0.5 && c.right <= r.right + 0.5 }; })()""")
        self.assertTrue(row["more"])                                   # (a row longer than the phone: it was off the edge)
        self.assertTrue(row["inside"])

    def test_a_bigger_screen_is_as_it_was(self):
        for width in (761, 1280):
            m = self.at("#/movies", width)
            with self.subTest(width=width):
                self.assertEqual((m["tools"], m["headSort"], m["seen"], m["surpriseWords"]), (False, True, True, True))

    def test_tv_mode_is_as_it_was(self):
        self.open("#/movies", who="layout-viewer", width=700)
        self.page.value("localStorage.setItem('sofa.tv', 'true'); location.reload(); 1")
        self.until("document.documentElement.classList.contains('tv') && !!document.querySelector('#view .grid > *')")
        m = self.page.value(PHONE)
        self.assertEqual((m["tools"], m["headSort"], m["seen"]), (False, True, True))



class ASofaBoxIsAsItWas(InABrowser):
    """A Sofa Box keeps Movies' sort and filters as they were, whatever its screen's width (the phone rules skip it)."""
    STUB = "window.SofaBox = {};"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        phone_library()

    def test_at_a_phones_width(self):
        self.open("#/movies", who="layout-viewer", width=700)
        self.until("document.documentElement.classList.contains('box') && !!document.querySelector('#view .grid > *') && !!document.querySelector('.filter-tools')")
        m = self.page.value(PHONE)
        self.assertEqual((m["tools"], m["headSort"], m["seen"], m["surpriseWords"]), (False, True, True, True))



class ASearchThatFindsNothing(InABrowser):
    """A search that found nothing said "0 results for ..." and, under it, "Nothing matches"; and the list under the
    header's box offered "See all results" for nothing, a page that said the same. Now it's said once, and the link is
    there only when there's something to see."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        phone_library()

    def counts(self):
        return self.page.value("[...document.querySelectorAll('.search-page .count')].map(p => p.textContent.trim())")

    def test_the_search_page_says_it_once(self):
        for width in (375, 1280):
            with self.subTest(width=width):
                self.open("#/search/zzzz", width=width)
                self.until("!!document.querySelector('.search-page .count')")
                self.assertEqual(self.counts(), ['Nothing matches "zzzz". Try fewer letters, or one word of the name.'])
                self.page.value("location.hash = '#/search/pocket'; 1")
                self.until("!!document.querySelector('.search-page .grid')")
                self.assertEqual(self.counts(), ['1 result for "pocket"'])

    def test_the_list_under_the_box_has_no_link_to_nothing(self):
        p = self.open("#/movies", width=1280)
        type_in = "(q => { q.focus(); q.value = %s; q.dispatchEvent(new Event('input', { bubbles: true })); return 1; })(document.querySelector('#q'))"
        p.value(type_in % json.dumps("zzzz"))
        self.until("!document.querySelector('.suggest').hidden && !!document.querySelector('.suggest .sg-none')")
        self.assertFalse(p.value("!!document.querySelector('.suggest .sg-all')"))
        p.value(type_in % json.dumps("pocket"))
        self.until("!!document.querySelector('.suggest .sg-item')")
        self.assertTrue(p.value("!!document.querySelector('.suggest .sg-all')"))


if __name__ == "__main__":
    unittest.main()
