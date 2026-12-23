"""Sofa Box OS 1.1.122: what was measured on the box's screens, kept.

On the TV: the app the remote is on has a ring in the full look too (the box's own icons take none, so their tile takes
it), nothing is written smaller than 23 px on a 1080p TV (.72rem), and an app that is on Home already keeps its
"On Home" label at full strength. Words in the ink sit on a fill that carries them at 4.5:1 or more: in Street a deeper
pink than the accent, which stays on the mark, the rings and the lines; the same in the box's Music and on the phone's
remote. On the phone: every button is 44 px or more each way, the two fields have names, the
controller's MOVE and LOOK can be read, and "reduce motion" stills what is drawn after an element as well."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from tests.test_box_speed import BOX, Page, chrome, free_port, get

FLOOR = 0.72                                              # rem: 23 px on a 1920-wide TV (1 rem is a sixtieth of its width)


def read(*parts):
    with open(os.path.join(BOX, *parts), encoding="utf-8") as f:
        return f.read()


def rule(css, selector):
    """What a rule says, by its selector as written (the first such rule)."""
    m = re.search(r"(?:^|[\s}])" + re.escape(selector) + r"\s*\{([^}]*)\}", css)
    if not m:
        raise AssertionError("no rule for " + selector)
    return m.group(1)


def contrast(a, b):
    """WCAG's contrast between two colours, each (r, g, b) in 0 to 255."""
    def lum(c):
        r, g, bl = ((v / 12.92) if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in (x / 255 for x in c))
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def colour(text):
    """#rgb, #rrggbb or rgb(r, g, b) as (r, g, b)."""
    text = text.strip()
    if text.startswith("#"):
        h = text[1:]
        h = "".join(c * 2 for c in h) if len(h) == 3 else h
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(int(float(v)) for v in re.findall(r"[\d.]+", text)[:3])


def px(body, prop):
    m = re.search(r"(?:^|[;\s])" + re.escape(prop) + r":\s*([\d.]+)px", body)
    return float(m.group(1)) if m else None


class HomeStyles(unittest.TestCase):
    def setUp(self):
        self.css = read("home", "home.css")

    def test_nothing_is_written_smaller_than_the_floor(self):
        sizes = [(float(m.group(1)), m.group(0)) for m in re.finditer(r"font-size:\s*(\d*\.?\d+)rem", self.css)]
        sizes += [(float(m.group(1)), m.group(0)) for m in re.finditer(r"font:[^;}/]*?[\s](\d*\.?\d+)rem", self.css)]
        self.assertGreater(len(sizes), 150)                                   # (they were found at all)
        small = sorted(s for s in sizes if s[0] < FLOOR)
        self.assertEqual(small, [])

    def test_nothing_in_the_page_itself_sets_a_smaller_size(self):
        js = read("home", "home.js")
        small = [m.group(0) for m in re.finditer(r"font-size:\s*(\d*\.?\d+)rem", js) if float(m.group(1)) < FLOOR]
        self.assertEqual(small, [])

    def test_the_boxs_own_icons_have_their_ring_round_the_tile(self):
        self.assertIn(".ic.drawn, .tile.app .ic.drawn, .tile.app.own .ic.drawn, #opening .op-ic.drawn { background: none !important; box-shadow: none !important;",
                      self.css)                                               # (why: these icons can take no ring of their own)
        m = re.search(r"html:not\(\.lite\) \.spt \.tile\.app\.spt-app\.f:has\(> \.ic\.drawn\)[^{]*\{([^}]*)\}", self.css)
        self.assertTrue(m)
        self.assertRegex(m.group(1), r"box-shadow: 0 0 0 \.18rem var\(--fg\)")

    def test_an_app_on_home_already_keeps_its_label_at_full_strength(self):
        self.assertNotRegex(self.css, r"\.tile\.app\.have\s*\{[^}]*opacity")   # (the whole tile at .78 took the label under 4.5:1)
        self.assertIn(".tile.app.have > :not(.badge) { opacity: .78; }", self.css)

    def test_reduce_motion_is_honoured(self):
        self.assertIn("@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }",
                      self.css)

    def test_words_in_the_ink_sit_on_the_fill(self):
        """White on Street's pink is 3.5:1, so what carries words is a deeper pink; the other themes' fill is their accent."""
        street = rule(self.css, ":root")
        ink, fill, accent = (colour(re.search(r"%s:\s*(#[0-9A-Fa-f]{3,6})" % name, street).group(1)) for name in ("--a-ink", "--fill", "--a"))
        self.assertGreaterEqual(contrast(ink, fill), 4.5)
        self.assertLess(contrast(ink, accent), 4.5)                           # (why there is a fill at all)
        for theme in ("terminal", "pirate", "sofa"):
            body = rule(self.css, '[data-theme="%s"]' % theme)
            self.assertIn("--fill: var(--a);", body, theme)                   # (or Street's pink would carry over)
            ink, accent = (colour(re.search(r"%s:\s*(#[0-9A-Fa-f]{3,6})" % name, body).group(1)) for name in ("--a-ink", "--a"))
            self.assertGreaterEqual(contrast(ink, accent), 4.5, theme)
        rules = [m.group(0) for m in re.finditer(r"[^{}]+\{[^{}]*color: var\(--a-ink\)[^{}]*\}", self.css)]
        self.assertGreaterEqual(len(rules), 16)
        for r in rules:
            self.assertNotRegex(r, r"background: var\(--a\)|var\(--a\) \d+%", r.strip()[:60])
            self.assertIn("var(--fill)", r, r.strip()[:60])


class MusicStyles(unittest.TestCase):
    """The box's Music app has Home's four themes and the same rule: words in the ink sit on the fill."""

    def setUp(self):
        self.css = read("music", "music.css")

    def test_words_in_the_ink_sit_on_the_fill(self):
        street = rule(self.css, ":root")
        ink, fill = (colour(re.search(r"%s:\s*(#[0-9A-Fa-f]{3,6})" % name, street).group(1)) for name in ("--a-ink", "--fill"))
        self.assertGreaterEqual(contrast(ink, fill), 4.5)
        self.assertEqual(fill, colour(re.search(r"--fill:\s*(#[0-9A-Fa-f]{6})", rule(read("home", "home.css"), ":root")).group(1)))   # Home's
        for theme in ("terminal", "pirate", "sofa"):
            self.assertIn("--fill: var(--a);", rule(self.css, '[data-theme="%s"]' % theme), theme)
        rules = [m.group(0) for m in re.finditer(r"[^{}]+\{[^{}]*color: var\(--a-ink\)[^{}]*\}", self.css)]
        self.assertGreaterEqual(len(rules), 2)
        for r in rules:
            self.assertNotIn("var(--a)", r, r.strip()[:60])
            self.assertIn("background: var(--fill)", r, r.strip()[:60])


class PhoneStyles(unittest.TestCase):
    def setUp(self):
        self.page = read("remote.html")

    def test_every_button_is_44_px_or_more(self):
        for selector, props in ((".power", ("width", "height")), (".gp-sm", ("width", "height")), (".gp-click", ("width", "height")),
                                (".gp-sh", ("height",)), (".gp-sh.t", ("height",)), (".tip button", ("min-width", "min-height")),
                                (".pw button", ("min-height",)), (".key", ("height",))):
            body = rule(self.page, selector)
            for prop in props:
                self.assertGreaterEqual(px(body, prop) or 0, 44, selector + " " + prop)
        report = rule(self.page, ".report")                                   # (a line of 13 px text: its padding makes the 44)
        self.assertGreaterEqual(13 * 1.4 + 2 * (px(report, "padding") or 0), 44)
        self.assertIn("margin: -10px auto;", report)                          # (and it takes a line's room, as before: a short phone has none to spare)
        self.assertIn("@media (max-height: 700px) { .key { height: 50px; } .bar .key { height: 44px; }", self.page)   # (a short phone: still 44)

    def test_white_words_sit_on_the_fill(self):
        root = rule(self.page, ":root")
        fill, hi, accent = (colour(re.search(r"%s:\s*(#[0-9A-Fa-f]{3,6})" % name, root).group(1)) for name in ("--fill", "--fill-hi", "--a"))
        white = (255, 255, 255)
        self.assertGreaterEqual(contrast(white, fill), 4.5)
        self.assertGreaterEqual(contrast(white, hi), 4.5)                     # (the Home key while it is held)
        self.assertLess(contrast(white, accent), 4.5)
        for selector in (".key.home", ".btn", ".pad.hit-ok .ok", ".music button.on"):
            body = rule(self.page, selector)
            self.assertIn("background: var(--fill);", body, selector)
            self.assertIn("color: #fff;", body, selector)
        self.assertIn("color: #fff;", rule(self.page, ".key.home small"))     # ("Home" at 12 px: no fainter than the key's own white)
        self.assertIn("background: var(--fill-hi);", rule(self.page, ".key.home.down, .key.home.hit"))
        self.assertIn("--c: var(--fill); color: #fff !important;", rule(self.page, ".gp-sh.on, .gp-sm.on, .gp-click.on"))
        self.assertNotRegex(self.page, r"background: var\(--a\); color: #fff")

    def test_the_fields_have_names(self):
        self.assertRegex(self.page, r'<input class="field code" id="code" aria-label="[^"]+"')
        self.assertRegex(self.page, r'<textarea id="typing" aria-label="[^"]+"')
        self.assertRegex(self.page, r'<input class="field" id="wkey"[^>]*aria-label="[^"]+"')
        for m in re.finditer(r"<button\b([^>]*)>(.*?)</button>", self.page, re.S):   # a button with a picture alone says what it is
            if not re.sub(r"<svg.*?</svg>|<[^>]+>|\s", "", m.group(2), flags=re.S) and "${" not in m.group(0):
                self.assertIn("aria-label=", m.group(1), m.group(0)[:120])

    def test_the_controllers_hints_can_be_read(self):
        m = re.search(r"\.gp-zone > \.hint \{[^}]*color: rgba\(255,255,255,(\.\d+)\)", self.page)
        self.assertGreaterEqual(float(m.group(1)), .45)                       # (.18 was 1.7:1 on the pad; .46 measures 4.6:1)

    def test_reduce_motion_stills_what_is_drawn_after_too(self):
        self.assertIn("@media (prefers-reduced-motion: reduce) { *, *::before, *::after { transition: none !important; animation: none !important; } }",
                      self.page)

    def test_text_is_not_written_under_11_px(self):
        small = [m.group(0) for m in re.finditer(r"font-size:\s*([\d.]+)px", self.page) if float(m.group(1)) < 11]
        small += [m.group(0) for m in re.finditer(r"font:[^;}/]*?\s([\d.]+)px", self.page) if float(m.group(1)) < 11]
        self.assertEqual(small, [])


SMALLEST = """(() => { let low = 1e9, who = ""; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = w.nextNode());) { const e = n.parentElement; if (!n.nodeValue.trim() || !e || !e.offsetParent || /^(SCRIPT|STYLE)$/.test(e.tagName)) continue;
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    const s = parseFloat(getComputedStyle(e).fontSize); if (s < low) { low = s; who = e.tagName + "." + e.className + ": " + n.nodeValue.trim().slice(0, 30); } }
  return JSON.stringify([low, who, parseFloat(getComputedStyle(document.documentElement).fontSize)]); })()"""
BUTTONS = """(() => JSON.stringify([...document.querySelectorAll("button, a[href], input, textarea")].filter(e => e.offsetParent && e.getBoundingClientRect().width > 0)
  .map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), e.id || e.className || e.textContent.trim()]; })))()"""


class OnTheScreen(unittest.TestCase):
    """The box's own pages in a real browser: Home at a TV's size, the phone page at a phone's."""

    @classmethod
    def setUpClass(cls):
        if not chrome():
            raise unittest.SkipTest("no Chrome or Chromium here")
        cls.dir = tempfile.mkdtemp()
        conf, run = os.path.join(cls.dir, "conf"), os.path.join(cls.dir, "run")
        os.makedirs(conf)
        os.makedirs(run)
        with open(os.path.join(conf, "settings.json"), "w") as f:
            json.dump({"server": None, "welcomed": True, "weather": "off", "boot_sound": "off"}, f)
        cls.port, cls.devtools, cls.phone_port = free_port(), free_port(), free_port()
        cls.base, cls.phone = "http://127.0.0.1:%d" % cls.port, "http://127.0.0.1:%d" % cls.phone_port
        cls.chrome = subprocess.Popen([chrome(), "--headless=new", "--no-sandbox", "--no-first-run", "--disable-gpu", "--window-size=1920,1080",
                                       "--remote-debugging-port=%d" % cls.devtools, "--user-data-dir=" + os.path.join(cls.dir, "profile"), "about:blank"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.agent = subprocess.Popen([sys.executable, os.path.join(BOX, "sofa-box-agent.py")], stderr=subprocess.DEVNULL,
                                     env=dict(os.environ, HOME=cls.dir, SOFA_BOX_CONF=conf, SOFA_BOX_PORT=str(cls.port), SOFA_BOX_SLOW="0",
                                              SOFA_BOX_DEVTOOLS="0", XDG_RUNTIME_DIR=run, SOFA_BOX_UINPUT="0", SOFA_BOX_ICONS="0",
                                              SOFA_BOX_HOTSPOT="0", SOFA_BOX_CERTS="0", SOFA_BOX_NEWEST="0", SOFA_BOX_CAPTIVE_PORT="0",
                                              SOFA_BOX_REMOTE_PORT=str(cls.phone_port)))
        for _ in range(300):
            try:
                get(cls.base + "/box/state", 2)
                break
            except OSError:
                time.sleep(0.2)
        cls.page = Page(cls.devtools, "about:blank")
        cls.page.call("Page.enable")

    @classmethod
    def tearDownClass(cls):
        cls.page.close()
        for p in (cls.agent, cls.chrome):
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def until(self, expression, seconds=15):
        end = time.time() + seconds
        while time.time() < end:
            v = self.page.value(expression)
            if v:
                return v
            time.sleep(0.1)
        self.fail("never: " + expression)

    def tv(self, hash_="#/"):
        p = self.page
        p.call("Emulation.setDeviceMetricsOverride", {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})
        p.call("Page.navigate", {"url": self.base + "/box/home?t=%f%s" % (time.time(), hash_)})
        self.until("!!document.querySelector('#view button')")
        time.sleep(1.2)                                   # (the opening, then the page as it stays)
        return p

    def test_1_the_app_the_remote_is_on_has_a_ring(self):
        p = self.tv()
        ring = "(t => t ? JSON.stringify([!!t.querySelector(':scope > .ic.drawn'), getComputedStyle(t).boxShadow, t.textContent.trim()]) : '')(document.querySelector('#view .spt .tile.app.spt-app.f'))"
        drawn, shadow, name = json.loads(self.until(ring))
        self.assertTrue(drawn, name)                                          # one of the box's own: a picture, no ring of its own
        self.assertEqual(p.value("getComputedStyle(document.querySelector('#view .spt .tile.app.spt-app.f .ic')).boxShadow"), "none")
        self.assertNotEqual(shadow, "none")
        self.assertIn("5.76px", shadow)                                       # .18rem on a 1920-wide TV: nearly three times a 2 px line
        p.press("ArrowRight", 39)
        _, there, other = json.loads(self.until(ring))
        self.assertNotEqual(other, name)
        self.assertNotEqual(there, "none")
        self.assertEqual(p.value("getComputedStyle([...document.querySelectorAll('#view .spt .tile.app.spt-app')].find(t => t.textContent.trim() === %s)).boxShadow"
                                 % json.dumps(name)), "none")                 # (and gone from the one it left)

    def test_2_the_smallest_writing_on_each_screen(self):
        for hash_ in ("#/", "#/store", "#/games", "#/browser", "#/files", "#/credits", "#/settings/box", "#/settings/help"):
            p = self.tv(hash_)
            low, who, rem = json.loads(p.value(SMALLEST))
            self.assertEqual(rem, 32, hash_)
            self.assertGreaterEqual(low, 23, "%s: %s" % (hash_, who))

    def test_4_words_on_the_fill_can_be_read_in_every_theme(self):
        p = self.tv("#/welcome")
        self.until("!!document.querySelector('#view .btn.primary')")
        look = ("(e => { const c = getComputedStyle(e); return JSON.stringify([c.backgroundColor, c.color,"
                " getComputedStyle(document.documentElement).getPropertyValue('--a').trim()]); })(document.querySelector('#view .btn.primary'))")
        for theme in ("street", "terminal", "pirate", "sofa"):
            p.value("document.documentElement.dataset.theme = %s; 0" % json.dumps(theme))
            want = "rgb(222, 26, 114)" if theme == "street" else None         # (a colour eases over: wait for it to arrive)
            self.until("(e => { const c = getComputedStyle(e), a = getComputedStyle(document.documentElement).getPropertyValue('--a').trim();"
                       " const t = document.createElement('i'); t.style.color = a; e.appendChild(t); const b = getComputedStyle(t).color; t.remove();"
                       " return c.backgroundColor === (%s || b); })(document.querySelector('#view .btn.primary'))" % json.dumps(want))
            fill, ink, accent = json.loads(p.value(look))
            self.assertGreaterEqual(contrast(colour(fill), colour(ink)), 4.5, "%s: %s on %s" % (theme, ink, fill))
            if theme == "street":
                self.assertEqual(colour(fill), (222, 26, 114))
                self.assertEqual(colour(accent), (255, 46, 136))              # the accent itself is as it was
            else:
                self.assertEqual(colour(fill), colour(accent), theme)        # the other themes: just as before

    def test_3_the_phones_buttons(self):
        p = self.page
        p.call("Emulation.setDeviceMetricsOverride", {"width": 375, "height": 812, "deviceScaleFactor": 2, "mobile": True})
        p.call("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
        try:
            code = json.loads(get(self.base + "/box/api/setup")[2])["remote"]["code"]
            p.call("Page.navigate", {"url": self.phone + "/r/" + code})
            self.until("!document.getElementById('tabs').hidden")

            def tab(name):
                x, y = json.loads(p.value("(r => JSON.stringify([r.left + r.width / 2, r.top + r.height / 2]))(document.querySelector('#tabs [data-tab=%s]').getBoundingClientRect())" % name))
                p.call("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
                p.call("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                self.until("!document.getElementById('tab-%s').hidden" % name)
                time.sleep(0.3)

            home = json.loads(p.value("(k => JSON.stringify([getComputedStyle(k).backgroundColor, getComputedStyle(k).color,"
                                      " getComputedStyle(k.querySelector('small')).color]))(document.querySelector('.key.home'))"))
            for ink in home[1:]:                                              # the Home key and the word under its picture
                self.assertGreaterEqual(contrast(colour(home[0]), colour(ink)), 4.5, home)
            seen = 0
            for name in ("remote", "type", "pad"):
                tab(name)
                if name == "remote":                                          # (the pieces that come and go: the Home Screen tip, a Wi-Fi's key)
                    p.value("document.getElementById('tip').hidden = false; document.getElementById('ask').hidden = false; 0")
                    time.sleep(0.5)                                           # (the key's card pops in: measured once it is still)
                for w, h, what in json.loads(p.value(BUTTONS)):
                    seen += 1
                    self.assertGreaterEqual(min(w, h), 44, "%s: %s is %d x %d" % (name, what, w, h))
                p.value("document.getElementById('tip').hidden = true; document.getElementById('ask').hidden = true; 0")
                self.assertEqual(p.value("document.documentElement.scrollWidth"), 375, name)   # nothing runs off the side
                if name == "pad":
                    p.value("document.getElementById('gpExit').click()")
            self.assertGreater(seen, 40)
            under = ("(t => JSON.stringify([...document.querySelectorAll('#tab-remote > *')].filter(e => e.offsetParent && e.getBoundingClientRect().bottom > t + .5)"
                     ".map(e => e.className || e.id)))(document.getElementById('tabs').getBoundingClientRect().top)")
            for w, h in ((375, 667), (360, 640), (320, 568)):                 # a short phone: nothing of the remote under the tabs
                p.call("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 2, "mobile": True})
                time.sleep(0.4)
                self.assertEqual(json.loads(p.value(under)), [], "%d x %d" % (w, h))
                self.assertGreaterEqual(p.value("Math.round(document.getElementById('reportBtn').getBoundingClientRect().height)"), 44)
        finally:
            p.call("Emulation.setTouchEmulationEnabled", {"enabled": False})
            p.call("Emulation.clearDeviceMetricsOverride")


if __name__ == "__main__":
    unittest.main()
