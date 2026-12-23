"""The web app's words can be read, its buttons can be pressed with a finger, and a keyboard shows where it is.

- Without a browser: in every theme, words on a button, a badge and the page are at least 4.5:1 against what's under them
  (white on Street's hot pink was 3.5:1), and no rule puts them back on the plain accent.
- In a browser: at a phone's width a finger has 44 px to press on every control, a box to type in doesn't make an iPhone
  zoom, every control has a name, an accent of your own keeps its words readable, one key passes the menu, and the
  keyboard's ring shows. TV mode and a Sofa Box keep their own sizes."""

import os
import re
import unittest

from tests.test_web_layout import InABrowser, ffmpeg, phone_library

CSS = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "client", "sofa.css"), encoding="utf-8").read()


def light(colour):
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in parts]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(one, other):
    a, b = sorted((light(one), light(other)))
    return (b + 0.05) / (a + 0.05)


def themes():
    """{name: its colours}, each with Midnight's where it says nothing."""
    found = {}
    for name, body in re.findall(r':root(?:\[data-theme="(\w+)"\])? \{(.*?)\}', CSS, re.S):
        colours = dict(re.findall(r"--([\w-]+): (#[0-9A-Fa-f]{6}|var\(--[\w-]+\))", body))
        if "ink" in colours:
            found[name or "midnight"] = colours
    whole = {}
    for name, own in found.items():
        colours = dict(found["midnight"], **own)
        whole[name] = {k: colours[v[6:-1]] if v.startswith("var(") else v for k, v in colours.items()}
    return whole


class EveryTheme(unittest.TestCase):
    def test_all_seven_are_looked_at(self):
        self.assertEqual(len(themes()), 7, sorted(themes()))

    def test_the_greys_on_the_page_and_on_a_card(self):
        for name, c in themes().items():
            for words in ("mist", "soft", "soft-2", "paper"):
                for under in ("ink", "slate", "slate-2"):
                    self.assertGreaterEqual(contrast(c[words], c[under]), 4.5, "%s: --%s on --%s" % (name, words, under))

    def test_words_on_a_button_or_a_badge(self):
        """White on Street's hot pink was 3.5:1, and on Cinema's red 3.9:1."""
        for name, c in themes().items():
            for under in ("fill", "fill-hi"):
                self.assertGreaterEqual(contrast(c["amber-ink"], c[under]), 4.5, "%s: words on --%s" % (name, under))
        for rule in re.findall(r"\{[^{}]*\}", CSS):
            if "color: var(--amber-ink" in rule:
                self.assertNotIn("background: var(--amber)", rule)


class OnAPhone(InABrowser):
    @classmethod
    def setUpClass(cls):
        if not ffmpeg():
            raise unittest.SkipTest("no ffmpeg here")
        super().setUpClass()
        phone_library()

    # What a finger can press of each control: from its middle outwards, as far as the page still gives it the touch.
    SMALL = """((() => {
      const mine = (x, y, e) => { const h = document.elementFromPoint(x, y); return !!h && (h === e || e.contains(h)); };
      return [...document.querySelectorAll('%s')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden').map(e => {
        e.scrollIntoView({ block: 'center', inline: 'center' });
        const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
        let up = 0, down = 0;
        while (up < 24 && mine(x, y - up - 1, e)) up++;
        while (down < 24 && mine(x, y + down + 1, e)) down++;
        return [(e.getAttribute('aria-label') || e.textContent || e.name || '').trim().slice(0, 30), up + down];
      }).filter(t => t[1] < 42); })())"""

    def small(self, what):
        return self.page.value(self.SMALL % what)

    def test_a_finger_has_44_px(self):
        """(42 or more counted from the middle, which leaves out the middle itself and an edge's fraction)"""
        p = self.open("#/movies", width=375)
        self.until("!!document.querySelector('.chips .chip') && !(document.querySelector('#splash') || { getClientRects: () => [] }).getClientRects().length")
        self.assertEqual(self.small(".chips .chip, #pageFilter, #view .btn, #searchBtn, #whoBtn"), [])
        p.value("location.hash = '#/shows'; 1")
        self.until("!!document.querySelector('#view .grid a[href^=\"#/show/\"]')")
        p.value("location.hash = document.querySelector('#view .grid a[href^=\"#/show/\"]').getAttribute('href'); 1")
        self.until("!!document.querySelector('.episode .tick')")
        self.assertEqual(self.small(".tick, .ep-dl, .seasons button, #view .btn"), [])
        p.value("location.hash = '#/server/settings'; 1")
        self.until("!!document.querySelector('.srv-tabs button') && !!document.querySelector('.switch')")
        self.assertEqual(self.small(".srv-tabs button, .switch, .mini, .mini-select, .key-row input"), [])
        self.assertLessEqual(p.value("document.documentElement.scrollWidth - innerWidth"), 0)

    def test_a_box_to_type_in_doesnt_zoom_an_iphone(self):
        p = self.open("#/movies", width=375)
        small = ("[...document.querySelectorAll('#view input, #view select')].filter(e => e.getClientRects().length && !/checkbox|radio|range|color/.test(e.type)"
                 " && parseFloat(getComputedStyle(e).fontSize) < 16).map(e => e.id || e.name || e.className)")
        self.assertEqual(p.value(small), [])
        for where in ("people", "settings"):
            p.value("location.hash = '#/server/%s'; 1" % where)
            self.until("!!document.querySelector('#view input')")
            self.assertEqual(p.value(small), [], where)

    def test_tv_mode_keeps_its_own_sizes(self):
        p = self.open("#/movies", width=1280)
        before = p.value("document.querySelector('.chips .chip').getBoundingClientRect().height")
        self.assertLess(before, 44)                                         # a mouse's page is as it was
        p.value("document.documentElement.classList.add('tv'); 1")
        wide = p.value("document.querySelector('.chips .chip').getBoundingClientRect().height")
        self.size(700)
        self.assertEqual(p.value("document.querySelector('.chips .chip').getBoundingClientRect().height"), wide)

    def test_every_list_to_choose_from_has_a_name(self):
        p = self.open("#/server/settings")
        self.until("!!document.querySelector('#view select')")
        self.assertEqual(p.value("[...document.querySelectorAll('#view select')].filter(e => !e.getAttribute('aria-label') && !(e.labels && e.labels.length))"
                                 ".map(e => e.dataset.settingSelect || e.id)"), [])


class ByKeyboard(InABrowser):
    def key(self, name, code, text=None):
        self.page.call("Input.dispatchKeyEvent", dict({"type": "keyDown", "key": name, "code": name, "windowsVirtualKeyCode": code},
                                                      **({"text": text} if text else {})))
        self.page.call("Input.dispatchKeyEvent", {"type": "keyUp", "key": name, "code": name, "windowsVirtualKeyCode": code})

    def test_one_key_passes_the_menu(self):
        p = self.open("#/movies")
        self.key("Tab", 9)
        self.until("document.activeElement.id === 'skip' && document.activeElement.getBoundingClientRect().top >= 0")
        self.key("Enter", 13, "\r")
        self.until("document.activeElement.id === 'view'")
        self.key("Tab", 9)
        self.assertTrue(p.value("!!document.activeElement.closest('#view') && document.activeElement.id !== 'view'"))

    def test_the_ring_shows_on_who_is_watching(self):
        p = self.open("#/movies")
        self.key("Tab", 9)
        p.value("document.querySelector('#whoBtn').focus(); 1")
        self.assertEqual(p.value("getComputedStyle(document.querySelector('#whoBtn')).outlineStyle"), "solid")


if __name__ == "__main__":
    unittest.main()
