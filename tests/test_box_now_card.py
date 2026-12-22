"""Sofa Box OS 1.1.120: the mini player over the browser, Sofa, an app and the box's games in the browser.

The owner asked for a small mini player that keeps playing over Home, the browser and games. Since 1.1.70 the music
carried on and Home and the phone had its buttons, but over anything else there was a line of words for a new track,
and the remote's Play/Pause went to the page in front alone (the box runs Chromium with its own handling of those
keys off). Now a card with the cover, the track and its buttons comes up over the page for a new track, the remote's
music keys reach the music when the page in front leaves them be, and the Sofa bar opens the card with keys.

Run with SOFA_SHOTS=<folder> for pictures, and SOFA_SOAK_MIN=<minutes> for the long run that reads memory."""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.test_box_apps_close import BOX, boxos, load, read, silence
from tests.test_box_speed import chrome, free_port


# ------------------------------------------------------------------ without a browser: what the agent decides
class StandInBrowser:
    """The agent's browser, as far as the mini player asks it."""

    def __init__(self, now, own=False, front="t-page", url="https://example.com/a-page"):
        self.now, self.own, self.front, self.url = now, own, front, url
        self.pressed, self.cards, self.said = [], [], []

    def connected(self):
        return True

    def front_app(self):
        return "browser"

    def front_url(self):
        return self.url

    def now_playing(self):
        return dict(self.now) if self.now else None

    def own_player(self, target=None):
        return self.own

    def music(self, target, act):
        self.pressed.append((target, act))
        if act in ("play", "pause"):
            self.now["playing"] = act == "play"
        elif act == "nexttrack":
            self.now["title"] = "Two"
        return True

    def now_card(self, now, **how):
        self.cards.append((now and {k: now.get(k) for k in ("title", "playing")}, how))
        return True

    def hud(self, text, level=None):
        self.said.append(text)


class TheAgentDecides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.agent = load("sofa-box-agent", SOFA_BOX_CONF=cls.dir, SOFA_BOX_DEVTOOLS="0", SOFA_BOX_CAPTIVE_PORT="0", SOFA_BOX_UINPUT="0")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def with_browser(self, b):
        a = self.agent
        old = (a.browser, a.playing, dict(a._now), dict(a.asleep), a.time.sleep)
        a.browser, a.playing, a.time.sleep = b, lambda: False, lambda s: None
        a._now.update(at=-1e9, value=None, said=None)

        def back():
            a.browser, a.playing, a.time.sleep = old[0], old[1], old[4]
            a._now.clear()
            a._now.update(old[2])
            a.asleep.clear()
            a.asleep.update(old[3])
        self.addCleanup(back)
        return a

    def music(self, **more):
        return dict({"target": "t-music", "app": "edge-music", "title": "One", "artist": "Someone", "playing": True, "front": False,
                     "started": 1, "said": True, "can": ["play", "pause", "nexttrack", "previoustrack"]}, **more)

    def test_a_music_key_the_page_left_alone_is_for_the_music_behind_it(self):
        b = StandInBrowser(self.music())
        a = self.with_browser(b)
        self.assertEqual(a.media_key("toggle", "t-page"), "pause")              # playing: Play/Pause pauses
        self.assertEqual(a.media_key("toggle", "t-page"), "play")               # ...and plays again
        self.assertEqual(a.media_key("nexttrack", "t-page"), "nexttrack")
        self.assertEqual(b.pressed, [("t-music", "pause"), ("t-music", "play"), ("t-music", "nexttrack")])
        # each press is answered by the card, saying what was pressed and how the music is now
        self.assertEqual([(c[0], c[1].get("did"), c[1].get("secs")) for c in b.cards],
                         [({"title": "One", "playing": False}, "pause", 4), ({"title": "One", "playing": True}, "play", 4),
                          ({"title": "Two", "playing": True}, "nexttrack", 4)])
        self.assertTrue(all(c[1]["look"] == "deck" and c[1]["keys"] is False for c in b.cards))
        self.assertEqual(a._now["said"], ("edge-music", "Two", "Someone"))      # (the watch doesn't say the new track again)
        a.now_line()
        self.assertEqual(len(b.cards), 3)

    def test_never_a_page_that_is_a_player_itself_or_the_one_playing(self):
        b = StandInBrowser(self.music(), own=True)                              # a video in front: the key is the page's
        a = self.with_browser(b)
        self.assertIsNone(a.media_key("toggle", "t-page"))
        b = StandInBrowser(self.music(front=True))                              # the music app itself in front
        a = self.with_browser(b)
        self.assertIsNone(a.media_key("toggle", "t-music"))
        b = StandInBrowser(None)                                                # nothing has played
        a = self.with_browser(b)
        self.assertIsNone(a.media_key("toggle", "t-page"))
        b = StandInBrowser(self.music())
        a = self.with_browser(b)
        a.playing = lambda: True                                                # a video in the box's player
        self.assertIsNone(a.media_key("toggle", "t-page"))
        a.playing = lambda: False
        a.asleep["on"] = True                                                   # the box rests
        self.assertIsNone(a.media_key("toggle", "t-page"))
        a.asleep["on"] = False
        self.assertIsNone(a.media_key("louder", "t-page"))                      # not a button of the mini player
        self.assertEqual((b.pressed, b.cards), ([], []))

    def test_an_app_with_no_next_gets_no_press_and_the_card_shows_what_it_has(self):
        b = StandInBrowser(self.music(can=["play", "pause"]))
        a = self.with_browser(b)
        self.assertIsNone(a.media_key("nexttrack", "t-page"))
        self.assertEqual(b.pressed, [])
        self.assertEqual(len(b.cards), 1)

    def test_what_a_page_asks(self):
        b = StandInBrowser(self.music())
        a = self.with_browser(b)
        a.page_message({"a": "media", "k": "toggle"}, "t-other", {})            # a page that isn't in front: not heard
        self.assertEqual(b.pressed, [])
        a.page_message({"a": "media", "k": "toggle"}, "t-page", {})
        self.assertEqual(b.pressed, [("t-music", "pause")])
        a.page_message({"a": "now"}, "t-page", {})                              # the bar opened: only whether something plays
        self.assertEqual(b.cards[-1][1].get("quiet"), True)
        a.page_message({"a": "now", "keys": True}, "t-page", {})                # the bar's button: the card, with the remote
        self.assertEqual((b.cards[-1][1].get("keys"), b.cards[-1][1].get("secs")), (True, 8))
        a.page_message({"a": "music", "act": "nexttrack", "keys": True, "turn": 3}, "t-page", {})
        self.assertEqual(b.pressed[-1], ("t-music", "nexttrack"))
        self.assertEqual((b.cards[-1][1].get("keys"), b.cards[-1][1].get("did")), (True, "nexttrack"))
        self.assertEqual(b.cards[-1][1].get("turn"), 3)                         # (the page knows which turn the press was in)
        a.page_message({"a": "music", "act": "nexttrack", "keys": True, "turn": "x"}, "t-page", {})
        self.assertNotIn("turn", b.cards[-1][1])                                # (only a number goes back into a page)
        b.own = True                                                            # (with the card's keys, a player page is no bar)
        a.page_message({"a": "music", "act": "toggle", "keys": True}, "t-page", {})
        self.assertEqual(b.pressed[-1], ("t-music", "play"))                    # (paused by the first press above)

    def test_in_one_of_the_boxs_games_the_keys_are_the_games(self):
        """The controller daemon sends a controller's X as Play/Pause and its bumpers as Rewind and Fast Forward, in a
        game too. There they're a jump or a dash, not the music's."""
        b = StandInBrowser(self.music(), url="http://127.0.0.1:8090/box/games/tidewing/index.html")
        a = self.with_browser(b)
        for k in ("toggle", "nexttrack", "previoustrack"):
            self.assertIsNone(a.media_key(k, "t-page"))
        self.assertEqual((b.pressed, b.cards), ([], []))
        self.assertEqual(a.media_key("toggle", "t-page", keys=True), "pause")   # (the bar's card, opened on purpose: still works)

    def test_the_look_follows_homes_icons(self):
        a = self.agent
        old, env = a.settings, os.environ.pop("SOFA_BOX_NOW_LOOK", None)
        try:
            for style, look in (("glossy", "deck"), ("original", "deck"), ("sticker", "tape"), ("drawn", "tape"),
                                ("phosphor", "signal"), ("pixel", "signal"), (None, "deck")):
                a.settings = lambda style=style: {"icon_style": style}
                self.assertEqual(a.now_look(), look, style)
            os.environ["SOFA_BOX_NOW_LOOK"] = "tape"
            self.assertEqual(a.now_look(), "tape")
        finally:
            a.settings = old
            os.environ.pop("SOFA_BOX_NOW_LOOK", None)
            if env is not None:
                os.environ["SOFA_BOX_NOW_LOOK"] = env

    def test_a_page_that_cant_draw_it_gets_the_words(self):
        b = StandInBrowser(self.music())
        b.now_card = lambda now, **how: False
        a = self.with_browser(b)
        a.now_line()
        self.assertEqual(b.said, ["\u266a One \u00b7 Someone"])


class TheBrowserSide(unittest.TestCase):
    """boxos.Browser.now_card with a stand-in DevTools: where the card is drawn, and what goes into the page."""

    def browser(self, fail=()):
        b = boxos.Browser.__new__(boxos.Browser)
        b.tabs = {"h": {"app": "home", "session": "s-h"}, "p": {"app": "browser", "session": "s-p", "world": 7}}
        b.front, b.calls = "p", []

        def call(method, params=None, session=None, timeout=10):
            b.calls.append((method, dict(params or {}), session))
            if method == "Page.createIsolatedWorld":
                return {"executionContextId": 9}
            if method == "Runtime.evaluate" and params.get("contextId") in fail:
                raise OSError("Cannot find context with specified id")
            return {"result": {"value": True}}
        b.call = call
        return b

    def test_drawn_in_the_boxs_own_world_of_the_page_in_front(self):
        b = self.browser()
        now = {"name": "Edge Music", "title": "One", "artist": "Someone", "playing": True, "can": ["play"], "t": 3, "d": 200,
               "color": "#FF2E88", "art": "https://music.example/640.jpg", "art_small": "https://music.example/320.jpg",
               "target": "t", "app": "edge-music", "album": "x"}
        self.assertTrue(b.now_card(now, secs=4, look="tape"))
        (method, params, session), = b.calls
        self.assertEqual((method, params["contextId"], session), ("Runtime.evaluate", 7, "s-p"))
        self.assertTrue(params["expression"].startswith("!!(window.__sofaBoxNow && window.__sofaBoxNow("))
        card = json.loads(params["expression"].split("__sofaBoxNow(", 1)[1].rsplit(", {", 1)[0])
        self.assertEqual(card, {"name": "Edge Music", "title": "One", "artist": "Someone", "playing": True, "can": ["play"], "t": 3,
                                "d": 200, "color": "#FF2E88", "art": "https://music.example/320.jpg"})   # the small cover; no ids
        b.calls.clear()
        self.assertTrue(b.now_card(dict(now, art_small="javascript:alert(1)"), secs=4))
        self.assertIn('"art": null', b.calls[0][1]["expression"])

    def test_not_on_home_and_a_page_that_moved_on_is_asked_for_its_new_world(self):
        b = self.browser()
        b.front = "h"
        self.assertFalse(b.now_card({"title": "One"}))
        self.assertEqual(b.calls, [])
        b = self.browser(fail=(7,))
        self.assertTrue(b.now_card({"title": "One"}))
        self.assertEqual([c[0] for c in b.calls], ["Runtime.evaluate", "Page.createIsolatedWorld", "Runtime.evaluate"])
        self.assertEqual(b.tabs["p"]["world"], 9)
        b = self.browser(fail=(7, 9))
        self.assertFalse(b.now_card({"title": "One"}))
        self.assertNotIn("world", b.tabs["p"])

    def test_the_pages_world_is_noted_as_the_browser_makes_it(self):
        b = self.browser()
        b.notes = []
        b._event({"method": "Runtime.executionContextCreated", "sessionId": "s-p",
                  "params": {"context": {"id": 31, "name": "sofabox", "auxData": {"frameId": "p", "isDefault": False}}}})
        self.assertEqual(b.tabs["p"]["world"], 31)
        b._event({"method": "Runtime.executionContextCreated", "sessionId": "s-p",          # a frame inside the page: not it
                  "params": {"context": {"id": 32, "name": "sofabox", "auxData": {"frameId": "inner", "isDefault": False}}}})
        b._event({"method": "Runtime.executionContextCreated", "sessionId": "s-p",          # the page's own world: not it
                  "params": {"context": {"id": 33, "name": "", "auxData": {"frameId": "p", "isDefault": True}}}})
        self.assertEqual(b.tabs["p"]["world"], 31)

    def test_the_app_that_plays_isnt_the_one_closed_to_make_room(self):
        b = boxos.Browser.__new__(boxos.Browser)
        b.tabs = {"h": {"app": "home", "session": "s-h", "used": 0}}
        for n in range(boxos.MAX_APP_TABS):
            b.tabs["t%d" % n] = {"app": "app%d" % n, "session": "s%d" % n, "used": 10 + n}
        closed, playing = [], {"s0"}
        b.heard = lambda tab, timeout=3: tab["session"] in playing
        b.close = lambda t: (closed.append(t), b.tabs.pop(t))
        b._make_room()
        self.assertEqual(closed, ["t1"])                                        # t0 is the oldest, and it's playing music
        playing.clear()
        b.tabs["t9"] = {"app": "app9", "session": "s9", "used": 99}
        b._make_room()
        self.assertEqual(closed, ["t1", "t0"])                                  # it stopped: it goes like any other
        b.tabs["ta"] = {"app": "appa", "session": "sa", "used": 100}
        playing.update(tab["session"] for tab in b.tabs.values())
        b._make_room()                                                          # all of them playing: the oldest, as before
        self.assertEqual(closed, ["t1", "t0", "t2"])

    def test_paused_music_is_kept_while_its_app_sleeps_and_play_wakes_it(self):
        b = boxos.Browser.__new__(boxos.Browser)
        b.tabs = {"h": {"app": "home", "session": "s-h", "used": 0}, "p": {"app": "browser", "session": "s-p", "used": 2},
                  "m": {"app": "edge-music", "session": "s-m", "used": 1, "pressed": time.time()},   # paused with the remote
                  "v": {"app": "youtube", "session": "s-v", "used": 0}}                               # paused in its own page
        b.front, b.calls = "p", []
        said = {"started": 3, "said": True, "playing": False, "title": "One", "artist": "Someone", "can": ["play", "nexttrack"]}

        def call(method, params=None, session=None, timeout=10):
            params = params or {}
            b.calls.append((method, params.get("state"), session))
            if method == "Runtime.evaluate":
                if session not in ("s-m", "s-v"):
                    return {"result": {"value": "null"}}
                return {"result": {"value": json.dumps(said) if params["expression"] == boxos.NOW_JS else True}}
            return {}
        b.call = call
        b.heard = lambda tab, timeout=3: False
        with mock.patch.object(boxos.time, "sleep"):
            b.settle("p")                                                       # a page came in front: the paused app sleeps
        self.assertTrue(b.tabs["m"]["frozen"] and b.tabs["v"]["frozen"])
        self.assertIsNone(b.tabs["v"]["now"])                                   # (not the mini player's: forgotten, as before)
        b.calls.clear()
        now = b.now_playing()
        self.assertEqual((now["target"], now["title"], now["playing"], now["front"]), ("m", "One", False, False))
        self.assertNotIn(("Runtime.evaluate", None, "s-m"), b.calls)            # (asleep, it isn't asked: what it said is kept)
        self.assertTrue(b.music("m", "play"))
        self.assertEqual(b.calls[-2:], [("Page.setWebLifecycleState", "active", "s-m"), ("Runtime.evaluate", None, "s-m")])
        self.assertFalse(b.tabs["m"]["frozen"])
        b.tabs["m"].update(frozen=True, now=None)                               # an app that played nothing, asleep: not music
        self.assertIsNone(b.now_playing())
        b.tabs["m"].update(frozen=False, pressed=time.time())
        b.rest()                                                                # a game takes the box: kept the same way
        self.assertEqual((b.tabs["m"]["frozen"], b.tabs["m"]["now"]["title"]), (True, "One"))

    def test_paused_from_the_mini_player_it_isnt_closed_with_the_rest_at_once(self):
        b = boxos.Browser.__new__(boxos.Browser)
        b.tabs = {"h": {"app": "home", "session": "s-h"}, "p": {"app": "browser", "session": "s-p"},
                  "m": {"app": "edge-music", "session": "s-m", "left": 1000.0},
                  "o": {"app": "other", "session": "s-o", "left": 1000.0}}
        b.front, b.gave_back, closed = "p", [], []
        b.call = lambda method, params=None, session=None, timeout=10: {"result": {"value": True}}
        b.heard = lambda tab, timeout=3: False
        b.close = lambda t: (closed.append(t), b.tabs.pop(t))
        with mock.patch.object(boxos.time, "time", return_value=5000.0):
            b.music("m", "pause")                                               # Pause on the remote, the music an hour behind
        b.tidy(30, now=5010.0, wait=0)
        self.assertEqual(closed, ["o"])                                         # the app nobody pressed goes after its half minute
        b.tidy(30, now=5000.0 + boxos.MUSIC_KEPT - 1, wait=0)
        self.assertEqual(closed, ["o"])                                         # the paused music: still there, a press away
        b.tidy(30, now=5000.0 + boxos.MUSIC_KEPT + 1, wait=0)
        self.assertEqual(closed, ["o", "m"])                                    # ...for ten minutes
        b.tabs["m"] = {"app": "edge-music", "session": "s-m", "left": 1000.0, "pressed": 5000.0}
        b.tidy(0, now=5010.0, wait=0)                                           # memory is short: it goes like the rest
        self.assertEqual(closed, ["o", "m", "m"])

    def test_the_script_keeps_to_the_tv_rules(self):
        src = read("home", "inject.js")
        card = src.split("// ---- the mini player:", 1)[1].split("// ---- a video you can hear", 1)[0]
        self.assertNotIn("innerHTML", card)                                     # (text set as text: a title is never markup)
        self.assertNotIn("setInterval", card)                                   # nothing runs while the card is away
        self.assertNotIn("requestAnimationFrame", card)
        self.assertIn("transition: opacity .22s, transform .22s", card)         # only what the graphics chip moves
        self.assertNotIn("backdrop-filter", card)
        self.assertIn(".card.lite { transition: none;", card)
        self.assertNotRegex(card, r"#F4B740|gold|amber")


# ------------------------------------------------------------------ in a real browser, with the box's agent
COVER = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
         '<stop offset="0" stop-color="#2b0a3d"/><stop offset=".55" stop-color="#FF2E88"/><stop offset="1" stop-color="#ff9a5a"/>'
         '</linearGradient></defs><rect width="200" height="200" fill="url(#g)"/><circle cx="140" cy="62" r="26" fill="#fff3d6"/>'
         '<path d="M0 150 L40 120 L70 140 L110 100 L150 135 L200 110 V200 H0Z" fill="#12061c"/></svg>')

MUSIC = """<!doctype html><meta charset=utf-8><title>Stand-in music</title><body style="background:#111;color:#eee">
<p>music</p><script>
const tracks = [["Stand-in track one", "Stand-in artist"], ["Stand-in track two", "Stand-in artist"], ["Stand-in track three", "Another stand-in"]];
let i = 0; window.log = []; window.asked = [];
const a = new Audio("%s"); a.loop = true; window.player = a;
function show() { navigator.mediaSession.metadata = new MediaMetadata({ title: tracks[i][0], artist: tracks[i][1], artwork: [
  { src: location.origin + "/cover.svg?w=320&n=" + i, sizes: "320x320" }, { src: location.origin + "/cover.svg?w=640&n=" + i, sizes: "640x640" }] }); }
navigator.mediaSession.setActionHandler("play", () => { log.push("play"); a.play(); });
navigator.mediaSession.setActionHandler("pause", () => { log.push("pause"); a.pause(); });
navigator.mediaSession.setActionHandler("nexttrack", () => { log.push("next"); i = (i + 1) %% tracks.length; show(); });
navigator.mediaSession.setActionHandler("previoustrack", () => { log.push("previous"); i = (i + tracks.length - 1) %% tracks.length; show(); });
window.skip = () => { i = (i + 1) %% tracks.length; show(); };
show(); a.play();
</script>"""

ARTICLE = """<!doctype html><meta charset=utf-8><title>Slow roast pork shoulder</title>
<style>body { margin: 0; background: #f4f1ea; color: #16161a; font: 400 28px/1.5 Georgia, serif; } main { max-width: 1100px; padding: 90px 160px; }
h1 { font: 800 68px/1.05 system-ui, sans-serif; margin: 0 0 .5em; } p { margin: 0 0 1em; color: #333; } a { color: #a3154f; }</style>
<main><h1>Slow roast pork shoulder, the long way</h1><p>Start the night before. Salt the shoulder all over, a tablespoon for
every two pounds, and leave it uncovered in the fridge so the skin dries out.</p><p>Next day, bring it to room temperature
while the oven heats to 275. Rub it with garlic, oregano, cumin and the juice of two sour oranges. Roast it fat side up for
six hours, basting every hour with what's in the pan.</p><p>When the bone slides out clean, it's done. Rest it half an hour
before you pull it. <a href="#more">More like this</a></p></main><script>window.keys = [];
addEventListener("keydown", e => keys.push(e.key));</script>"""

# a game that plays with the remote's music keys, as Gloamwell does (it takes them on the window, after the box's script)
GAME = """<!doctype html><meta charset=utf-8><title>A game</title><body style="margin:0;background:#07070c;color:#7CFF9B;font:700 40px monospace">
<p style="padding:80px">GAME</p><script>window.took = [];
addEventListener("keydown", e => { if (/^Media/.test(e.key)) { e.preventDefault(); took.push(e.key); } });</script>"""

# One of the box's own games, by its address: it reads the controller itself and leaves the keys alone.
BOX_GAME = """<!doctype html><meta charset=utf-8><title>A box game</title><body style="margin:0;background:#07070c;color:#7CFF9B;font:700 40px monospace">
<p style="padding:80px">BOX GAME</p><script>window.got = []; addEventListener("keydown", e => { got.push(e.key); });</script>"""

STRICT = """<!doctype html><meta charset=utf-8><title>A careful site</title><h1>A site with a strict content policy</h1>
<p>No inline styles, no pictures from anywhere else.</p>"""

VIDEO = """<!doctype html><meta charset=utf-8><title>A video</title><video id=v autoplay loop src="%s"></video>
<script>window.keys = []; addEventListener("keydown", e => { keys.push(e.key); if (e.key === "MediaPlayPause") { if (v.paused) v.play(); else v.pause(); } });</script>"""


class Pages(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        kind, headers = "text/html; charset=utf-8", {}
        path = self.path.split("?")[0]
        if path == "/cover.svg":
            kind, body = "image/svg+xml", COVER
        elif path == "/music":
            body = MUSIC % silence(8)
        elif path == "/game":
            body = GAME
        elif path == "/box/games/stand-in/index.html":
            body = BOX_GAME
        elif path == "/strict":
            body, headers = STRICT, {"Content-Security-Policy": "default-src 'self'"}
        elif path == "/video":
            body = VIDEO % silence(8)
        else:
            body = ARTICLE
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)


class Tab:
    """One page of the browser, asked over its own DevTools address (beside the agent's)."""

    def __init__(self, url):
        self.ws, self.n = boxos.WebSocket(url), 0
        for domain in ("DOM", "CSS", "Page", "Runtime"):
            self.call(domain + ".enable")

    def call(self, method, params=None):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params or {}}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                if m.get("error"):
                    raise OSError(m["error"].get("message"))
                return m.get("result", {})

    def value(self, expression, threw=None):
        got = self.call("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if got.get("exceptionDetails") and threw is None:                         # (a page that isn't the one meant: said, not None)
            e = got["exceptionDetails"]
            raise AssertionError("%s threw in %s: %s" % (expression, self.value("location.href", ""), (e.get("exception") or {}).get("description") or e.get("text")))
        return threw if got.get("exceptionDetails") else got["result"].get("value")

    def key(self, key, code=0):
        for kind in ("rawKeyDown", "keyUp"):
            self.call("Input.dispatchKeyEvent", {"type": kind, "key": key, "code": key, "windowsVirtualKeyCode": code,
                                                 "nativeVirtualKeyCode": code})

    def card(self):
        """The mini player's card as the page has it (its shadow tree is closed to the page: DevTools sees through).
        None when it was never drawn."""
        root = self.call("DOM.getDocument", {"depth": -1, "pierce": True})["root"]

        def find(node, name):
            if node.get("localName") == name:
                return node
            for child in (node.get("children") or []) + (node.get("shadowRoots") or []):
                got = find(child, name)
                if got:
                    return got
            return None

        def attrs(node):
            a = node.get("attributes") or []
            return dict(zip(a[::2], a[1::2]))

        def text(node):
            return "".join(text(c) for c in node.get("children") or []) if node.get("nodeType") != 3 else node.get("nodeValue", "")

        host = find(root, "sofa-box-now")
        if not host:
            return None
        card = find(host, "div")
        out = {"class": attrs(card).get("class", "").split(), "look": attrs(card).get("data-look"), "node": card["nodeId"],
               "nodes": sum(1 for _ in self.walk(host))}
        for name, tag in (("app", "small"), ("title", "b"), ("artist", "em"), ("time", "s")):
            out[name] = text(find(card, tag))
        hint = [c for c in card["children"] if attrs(c).get("class") == "hint"]
        out["hint"] = text(hint[0]) if hint else ""
        img = find(card, "img")
        out["cover"] = attrs(img).get("src") if img else None
        keys = [c for c in card["children"] if attrs(c).get("class") == "keys"][0]
        out["buttons"] = [(attrs(find(g, "path"))["d"], attrs(g).get("class", ""), attrs(g).get("style", "")) for g in keys["children"]]
        bar = find(card, "i")
        out["bar"] = attrs(bar).get("style", "")
        return out

    def bar(self):
        """The Sofa bar's buttons that can be reached, in order (its shadow tree is closed too)."""
        root = self.call("DOM.getDocument", {"depth": -1, "pierce": True})["root"]
        host = next((n for n in self.walk(root) if n.get("localName") == "sofa-box-bar"), None)
        out = []
        for n in self.walk(host) if host else ():
            a = dict(zip((n.get("attributes") or [])[::2], (n.get("attributes") or [])[1::2]))
            if n.get("localName") in ("button", "input") and "hidden" not in a:
                out.append(a.get("data-a"))
        return out

    def walk(self, node):
        yield node
        for child in (node.get("children") or []) + (node.get("shadowRoots") or []):
            yield from self.walk(child)

    def style(self, node, *names):
        got = {p["name"]: p["value"] for p in self.call("CSS.getComputedStyleForNode", {"nodeId": node})["computedStyle"]}
        return tuple(got.get(n) for n in names)

    def shot(self, folder, name):
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, name), "wb") as f:
            f.write(base64.b64decode(self.call("Page.captureScreenshot", {"format": "png"})["data"]))

    def close(self):
        self.ws.close()


PAUSE, PLAY = "M7 5h4v14H7zM13 5h4v14h-4z", "M7 4.5v15l12-7.5z"


class OverAPage(unittest.TestCase):
    """The box's agent, a stand-in music app playing behind, and a page in front, in a real browser."""
    LOOK = "deck"

    @classmethod
    def setUpClass(cls):
        if not chrome():
            raise unittest.SkipTest("no Chrome or Chromium here")
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Pages)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        port = cls.srv.server_address[1]
        cls.music, cls.site = "http://localhost:%d/music" % port, "http://127.0.0.1:%d" % port   # (two sites: two origins)
        cls.dir = tempfile.mkdtemp()
        conf, run = os.path.join(cls.dir, "conf"), os.path.join(cls.dir, "run")
        os.makedirs(conf)
        os.makedirs(run)
        with open(os.path.join(conf, "settings.json"), "w") as f:
            json.dump({"server": None, "welcomed": True, "weather": "off", "boot_sound": "off", "performance": "full"}, f)
        cls.port, cls.devtools = free_port(), free_port()
        cls.base = "http://127.0.0.1:%d" % cls.port
        cls.chrome = subprocess.Popen([chrome(), "--headless=new", "--no-sandbox", "--no-first-run", "--disable-gpu", "--window-size=1920,1080",
                                       "--autoplay-policy=no-user-gesture-required", "--remote-debugging-port=%d" % cls.devtools,
                                       "--disable-features=HardwareMediaKeyHandling",        # as the box starts it (sofa-box)
                                       "--user-data-dir=" + os.path.join(cls.dir, "profile"), cls.base + "/box/home"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.agent = subprocess.Popen([sys.executable, os.path.join(BOX, "sofa-box-agent.py")], stderr=subprocess.DEVNULL,
                                     env=dict(os.environ, HOME=cls.dir, SOFA_BOX_CONF=conf, SOFA_BOX_PORT=str(cls.port),
                                              SOFA_BOX_DEVTOOLS=str(cls.devtools), XDG_RUNTIME_DIR=run, SOFA_BOX_UINPUT="0",
                                              SOFA_BOX_ICONS="0", SOFA_BOX_HOTSPOT="0", SOFA_BOX_CERTS="0", SOFA_BOX_NEWEST="0",
                                              SOFA_BOX_CAPTIVE_PORT="0", SOFA_BOX_LEAVE_AFTER="0", SOFA_BOX_NOW_LOOK=cls.LOOK,
                                              SOFA_BOX_REMOTE_PORT=str(free_port())))
        cls.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(300):
            try:
                if cls.ask("/box/api/apps")["devtools"]:
                    break
            except OSError:
                pass
            time.sleep(0.2)
        cls.tabs = {}
        cls.ask("/box/api/open", {"url": cls.music})
        cls.m = cls.tab("/music")
        cls.wait(cls.m, "window.log && !player.paused && player.currentTime > 0")

    @classmethod
    def tearDownClass(cls):
        for t in cls.tabs.values():
            try:
                t.close()
            except OSError:
                pass
        cls.agent.terminate()
        cls.chrome.terminate()
        for p in (cls.agent, cls.chrome):
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        cls.srv.shutdown()
        shutil.rmtree(cls.dir, ignore_errors=True)

    @classmethod
    def ask(cls, path, body=None):
        req = urllib.request.Request(cls.base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "X-Sofa-Box": "1"})
        with cls.opener.open(req, timeout=30) as r:
            return json.loads(r.read())

    @classmethod
    def listed(cls, part):
        with cls.opener.open("http://127.0.0.1:%d/json/list" % cls.devtools, timeout=10) as r:
            return {p["id"]: p for p in json.loads(r.read()) if p["type"] == "page" and p["url"].split("?")[0].endswith(part)}

    @classmethod
    def tab(cls, part, but=()):
        """The page whose address ends so (not one of `but`: the ones that were there already)."""
        for _ in range(150):
            new = [p for i, p in cls.listed(part).items() if i not in but]
            if new:
                t = Tab(new[0]["webSocketDebuggerUrl"])
                t.id = new[0]["id"]
                cls.tabs[t.id] = t
                return t
            time.sleep(0.1)
        raise AssertionError("no page at %s" % part)

    @classmethod
    def wait(cls, tab, expression, timeout=20):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if tab.value(expression, False):
                    return True
            except (OSError, KeyError, ValueError):
                pass
            time.sleep(0.1)
        raise AssertionError("never true: %s" % expression)

    def open(self, path):
        """A page in front of the music, as the Browser opens one (a new tab each time; closed when the test is over)."""
        shown = "document.readyState === 'complete' && !document.hidden"
        for last in (False, False, True):
            before = set(self.listed(path))
            self.ask("/box/api/open", {"url": self.site + path})
            tab = self.tab(path, before)
            try:
                self.wait(tab, shown, timeout=20 if last else 8)
            except AssertionError:
                # Seen once on a Linux runner: the page opened in front and the browser kept it down as hidden. What
                # the box knew of its pages then goes into the log, and the page is opened again.
                print("a page opened hidden (%s): %s" % (tab.value("document.visibilityState + ' ' + document.readyState", "?"),
                                                         json.dumps(self.ask("/box/api/apps").get("running"))), file=sys.stderr, flush=True)
                self.shut(tab)
                if last:
                    raise
                continue
            self.addCleanup(self.shut, tab)
            return tab

    def shut(self, tab):
        try:
            tab.close()
            self.ask("/box/api/close", {"target": tab.id})
        except OSError:
            pass
        self.tabs.pop(tab.id, None)

    def card(self, tab, want, timeout=12):
        """The card once it says what's wanted (a function of the card)."""
        end, c = time.time() + timeout, None
        while time.time() < end:
            c = tab.card()
            if c and want(c):
                return c
            time.sleep(0.15)
        self.fail("the card never came to that: %s" % c)

    def music_is(self, playing=True):
        """The music as these tests start: playing, the track whatever it is."""
        if bool(self.m.value("!player.paused")) != playing:
            self.ask("/box/api/music", {"act": "play" if playing else "pause"})  # (as Home's mini player does: woken if asleep)
            self.wait(self.m, "player.paused === %s" % ("false" if playing else "true"))

    def shot(self, tab, name):
        if os.environ.get("SOFA_SHOTS"):
            time.sleep(0.4)                                                       # (the card has finished coming in)
            tab.shot(os.environ["SOFA_SHOTS"], "%s-%s.png" % (name, self.LOOK))

    def test_1_a_new_track_is_a_card_over_the_page(self):
        page = self.open("/article")
        self.assertIsNone(page.card())                                            # nothing of it in a page until there's music to say
        self.m.value("(skip(), 1)")
        title = self.m.value("navigator.mediaSession.metadata.title")
        c = self.card(page, lambda c: "on" in c["class"] and c["title"] == title)  # (the agent looks every five seconds)
        self.assertEqual((c["app"], c["artist"], c["look"]), ("Browser", self.m.value("navigator.mediaSession.metadata.artist"), self.LOOK))
        self.assertRegex(c["cover"], r"/cover\.svg\?w=320&n=\d$")                 # the small cover, not the 640 one
        self.assertEqual([b[0] for b in c["buttons"]], ["M6 5h2v14H6zM20 5v14L9 12z", PAUSE, "M16 5h2v14h-2zM4 5v14l11-7z"])
        self.assertRegex(c["time"], r"^0:0\d / 0:08$")
        self.assertRegex(c["bar"], r"width: \d+(\.\d)?%")
        self.assertNotIn("with-keys", c["class"])                                 # it takes nothing from the remote
        self.assertEqual(page.style(c["node"], "position", "pointer-events"), ("fixed", "none"))
        self.wait(page, "true")
        time.sleep(0.4)
        self.assertEqual(page.style(c["node"], "opacity"), ("1",))
        self.shot(page, "over-a-web-page")
        page.key("ArrowDown", 40)                                                 # the page still has the remote
        self.assertEqual(page.value("keys.join()"), "ArrowDown")
        self.card(page, lambda c: "on" not in c["class"], timeout=8)              # gone by itself after four seconds
        c = self.card(page, lambda c: c["cover"] is None, timeout=4)              # ...and its cover with it
        self.assertEqual(page.style(c["node"], "opacity"), ("0",))

    def test_2_the_remotes_music_keys_reach_the_music_behind(self):
        page = self.open("/article")
        self.music_is(True)
        self.m.value("(log.length = 0, 1)")
        page.key("MediaPlayPause", 179)
        self.wait(self.m, "log.join() === 'pause' && player.paused")
        c = self.card(page, lambda c: "on" in c["class"] and c["app"] == "Paused \u00b7 Browser")
        self.assertEqual(c["buttons"][1][:2], (PLAY, "did"))                      # (the button to press next, lit as pressed)
        self.shot(page, "paused-from-the-remote")
        page.key("MediaPlayPause", 179)
        self.wait(self.m, "log.join() === 'pause,play' && !player.paused")
        self.card(page, lambda c: c["app"] == "Browser" and c["buttons"][1][:2] == (PAUSE, "did"))
        before = self.m.value("navigator.mediaSession.metadata.title")
        page.key("MediaTrackNext", 176)
        self.wait(self.m, "log.join() === 'pause,play,next'")
        c = self.card(page, lambda c: c["title"] != before and c["buttons"][2][1] == "did")
        self.assertEqual(c["title"], self.m.value("navigator.mediaSession.metadata.title"))
        page.key("MediaRewind", 0)                                                # a Fire TV remote: Rewind is Previous
        self.wait(self.m, "log.join() === 'pause,play,next,previous'")
        self.card(page, lambda c: c["title"] == before)
        self.assertTrue(self.m.value("document.hidden"))                          # the music app stayed behind

    def test_3_a_game_that_plays_with_those_keys_keeps_them(self):
        page = self.open("/game")
        self.music_is(True)
        self.m.value("(log.length = 0, 1)")
        page.key("MediaPlayPause", 179)
        page.key("MediaTrackNext", 176)
        self.wait(page, "took.join() === 'MediaPlayPause,MediaTrackNext'")
        time.sleep(1.5)
        self.assertEqual(self.m.value("log.join()"), "")                          # the music wasn't touched
        self.assertFalse(self.m.value("player.paused"))
        self.m.value("(skip(), 1)")                                               # a new track is still said over the game
        title = self.m.value("navigator.mediaSession.metadata.title")
        self.card(page, lambda c: "on" in c["class"] and c["title"] == title)
        self.shot(page, "over-a-game")
        own = self.open("/box/games/stand-in/index.html")                         # one of the box's own games, played with a
        own.key("MediaPlayPause", 179)                                            # controller: its X and bumpers come as these
        own.key("MediaFastForward", 0)                                            # keys, and the game leaves them alone
        self.wait(own, "got.join() === 'MediaPlayPause,MediaFastForward'")
        time.sleep(1.5)
        self.assertEqual(self.m.value("log.join()"), "")                          # the music wasn't touched
        self.assertFalse(self.m.value("player.paused"))

    def test_8_a_page_with_a_video_of_its_own_keeps_them(self):
        self.music_is(True)
        page = self.open("/video")
        self.wait(self.m, "player.paused")                                        # a video you can hear: the music pauses (1.1.70)
        self.m.value("(log.length = 0, 1)")
        page.key("MediaPlayPause", 179)                                           # the page pauses its video...
        self.wait(page, "v.paused")
        time.sleep(1.5)
        self.assertEqual(self.m.value("log.join()"), "")                          # ...and the music doesn't start up behind it
        self.assertTrue(self.m.value("player.paused"))
        page.value("(v.pause(), v.currentTime = 0, 1)")                           # back at its start and paused, as a video is
        self.wait(page, "v.paused && v.currentTime === 0")                        # that was stopped in its first moment
        page.key("MediaTrackNext", 176)                                           # (a key this page does nothing with)
        time.sleep(1.5)
        self.assertEqual(self.m.value("log.join()"), "")                          # still this page's: it has played
        self.assertEqual(page.value("keys.join()"), "MediaPlayPause,MediaTrackNext")
        # (last on purpose: the music it paused goes to sleep behind the page, as any app that isn't playing does)

    def test_4_paused_and_asleep_behind_another_page_play_still_finds_it(self):
        page = self.open("/article")
        self.music_is(True)
        page.key("MediaPlayPause", 179)
        self.wait(self.m, "player.paused")
        other = self.open("/article")                                             # another page in front: what isn't playing sleeps

        def asleep():
            return [r["frozen"] for r in self.ask("/box/api/apps")["running"] if r["url"].endswith("/music")]
        for _ in range(80):
            if asleep() == [True]:
                break
            time.sleep(0.1)
        self.assertEqual(asleep(), [True])
        other.key("MediaPlayPause", 179)                                          # Play on the remote
        self.wait(self.m, "!player.paused")
        self.card(other, lambda c: "on" in c["class"] and c["app"] == "Browser" and c["buttons"][1][:2] == (PAUSE, "did"))
        self.assertEqual(asleep(), [False])

    def test_5_the_bar_opens_it_with_the_remote(self):
        page = self.open("/article")
        self.music_is(True)
        self.m.value("(log.length = 0, 1)")
        page.value("(keys.length = 0, 1)")
        page.key("F2", 113)                                                       # Menu: the Sofa bar
        for _ in range(60):                                                       # (the agent says there's music: the bar's button)
            if page.bar()[:2] == ["home", "music"]:
                break
            time.sleep(0.1)
        self.assertEqual(page.bar()[:3], ["home", "music", "back"])
        page.key("ArrowRight", 39)                                                # Home, then what's playing
        page.key("Enter", 13)
        c = self.card(page, lambda c: "with-keys" in c["class"] and "on" in c["class"])
        self.assertIn("OK pause", c["hint"])
        self.assertIn("Back closes", c["hint"])
        self.shot(page, "with-the-remote")
        before = c["title"]
        page.key("ArrowRight", 39)
        self.wait(self.m, "log.join() === 'next'")
        c = self.card(page, lambda c: c["title"] != before and "with-keys" in c["class"])
        page.key("Enter", 13)
        self.wait(self.m, "log.join() === 'next,pause'")
        c = self.card(page, lambda c: c["app"] == "Paused \u00b7 Browser" and "OK play" in c["hint"])
        page.key("Enter", 13)                                                     # (and on again: left paused, the app would go to sleep)
        self.wait(self.m, "log.join() === 'next,pause,play'")
        self.card(page, lambda c: c["app"] == "Browser" and "OK pause" in c["hint"])
        self.m.value("(skip(), 1)")                                               # a track ends while the card has the remote:
        title = self.m.value("navigator.mediaSession.metadata.title")             # the agent says the new one (no keys asked)...
        c = self.card(page, lambda c: c["title"] == title, timeout=9)
        self.assertIn("with-keys", c["class"])                                    # ...and the card still has the remote
        page.key("ArrowLeft", 37)
        self.wait(self.m, "log.join() === 'next,pause,play,previous'")
        page.key("Escape", 27)                                                    # Back: the card gives the remote back at once
        self.card(page, lambda c: "with-keys" not in c["class"], timeout=2)
        time.sleep(0.8)                                                           # (the answer to that last press lands: shown,
        self.assertNotIn("with-keys", page.card()["class"])                       # and the remote stays with the page)
        page.key("ArrowRight", 39)
        time.sleep(0.6)
        self.assertEqual(self.m.value("log.join()"), "next,pause,play,previous")
        self.assertEqual(page.value("keys.join()"), "ArrowRight")                 # (not one of the card's presses reached the page)

    def test_6_a_site_with_a_strict_content_policy(self):
        self.music_is(True)
        page = self.open("/strict")
        self.m.value("(skip(), 1)")
        title = self.m.value("navigator.mediaSession.metadata.title")
        c = self.card(page, lambda c: "on" in c["class"] and c["title"] == title)
        position, background, width = page.style(c["node"], "position", "background-color", "width")
        self.assertEqual(position, "fixed")                                       # the card's own sheet wasn't stripped
        self.assertNotIn(background, ("rgba(0, 0, 0, 0)", "transparent"))
        self.assertLess(float(width[:-2]), 700)
        self.card(page, lambda c: "on" in c["class"] and c["cover"] is None, timeout=3)   # the site refuses the cover: the note stands in
        self.shot(page, "strict-site-no-cover")

    def test_7_forty_cards_leave_no_more_behind_than_one(self):
        page = self.open("/article")
        self.music_is(True)

        def reading():
            for _ in range(3):                                                    # (a node let go is counted until it's swept)
                page.call("HeapProfiler.collectGarbage")
                time.sleep(0.2)
            m = {x["name"]: x["value"] for x in page.call("Performance.getMetrics")["metrics"]}
            return m["Nodes"], m["JSEventListeners"]
        page.call("Performance.enable")
        page.key("MediaTrackNext", 176)
        self.card(page, lambda c: "on" in c["class"])
        first, one = page.card()["nodes"], reading()
        for n in range(40):
            page.key("MediaTrackNext" if n % 3 else "MediaPlayPause", 176 if n % 3 else 179)
            time.sleep(0.45)
        self.card(page, lambda c: "on" not in c["class"] and c["cover"] is None, timeout=12)
        after = reading()
        self.assertEqual(page.card()["nodes"], first - 1)                         # the same card (less the cover that went with it)
        self.assertLessEqual(after[0], one[0])
        self.assertLessEqual(after[1], one[1])
        self.assertEqual(page.value("document.querySelectorAll('sofa-box-now').length"), 1)

    @unittest.skipUnless(os.environ.get("SOFA_SOAK_MIN"), "the long run: SOFA_SOAK_MIN=<minutes>")
    def test_9_a_long_evening_of_it_holds_no_more_than_it_started_with(self):
        """Tracks change, the remote's keys are pressed and the bar opens the card, for SOFA_SOAK_MIN minutes. Read
        each minute (after a sweep): the page's nodes, listeners and script memory, the music app's the same, the
        agent's memory and the whole browser's. A reading on this computer, not on a Pi."""
        minutes = float(os.environ["SOFA_SOAK_MIN"])
        page = self.open("/article")
        self.music_is(True)
        for tab in (page, self.m):
            tab.call("Performance.enable")

        def rss(pids):
            out = subprocess.run(["ps", "-o", "rss=", "-p", ",".join(map(str, pids))], capture_output=True, text=True).stdout
            return sum(int(x) for x in out.split()) / 1024.0

        def family(pid):
            rows = [r.split() for r in subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines()]
            found, more = {pid}, True
            while more:
                new = {int(a) for a, b in rows if int(b) in found} - found
                found, more = found | new, bool(new)
            return found

        def reading():
            row = []
            for tab in (page, self.m):
                for _ in range(3):
                    tab.call("HeapProfiler.collectGarbage")
                    time.sleep(0.2)
                m = {x["name"]: x["value"] for x in tab.call("Performance.getMetrics")["metrics"]}
                row += [int(m["Nodes"]), int(m["JSEventListeners"]), round(m["JSHeapUsedSize"] / 1048576.0, 2)]
            return row + [round(rss([self.agent.pid]), 1), round(rss(family(self.chrome.pid)), 1), threading.active_count()]
        head = "min  page: nodes listeners heapMB | music: nodes listeners heapMB | agent MB | browser MB"
        rows, n, cards = [], 0, 0

        def with_the_bar():                                                       # the bar, the card with the remote, and away
            page.key("F2", 113)
            time.sleep(0.5)
            page.key("ArrowRight", 39)
            page.key("Enter", 13)
            time.sleep(0.8)
            page.key("ArrowRight", 39)
            time.sleep(0.8)
            page.key("Escape", 27)                                                # (once: a second Back would be the page's)

        def at_rest():                                                            # the card away and its cover let go
            self.music_is(True)
            self.card(page, lambda c: "on" not in c["class"] and c["cover"] is None, timeout=20)
            return reading()
        page.key("MediaTrackNext", 176)                                           # (everything made once: the card, its sheet,
        self.card(page, lambda c: "on" in c["class"])                             # the cover, the Sofa bar)
        with_the_bar()
        rows.append(["rest"] + at_rest())
        start = time.time()
        while time.time() - start < minutes * 60:
            n += 1
            if n % 25 == 0:
                with_the_bar()
            elif n % 10 == 0:                                                     # paused and on again
                page.key("MediaPlayPause", 179)
                time.sleep(0.8)
                page.key("MediaPlayPause", 179)
            elif n % 2:
                page.key("MediaTrackNext", 176)                                   # a press of the remote
            else:
                self.m.value("(skip(), 1)")                                       # a track that ended: the agent's own look says it
            cards += 1
            time.sleep(1.6)
            if time.time() - start >= len(rows) * 60:
                rows.append([len(rows)] + reading())                              # (in the middle of it: the card may be up)
        rows.append(["rest"] + at_rest())
        said = [head] + ["%4s  %5d %5d %7.2f | %5d %5d %7.2f | %6.1f | %7.1f" % tuple(r[:9]) for r in rows]
        said.append("%d presses and track changes in %.0f minutes" % (cards, minutes))
        print("\n" + "\n".join(said), file=sys.stderr, flush=True)
        if os.environ.get("SOFA_SOAK_OUT"):
            with open(os.environ["SOFA_SOAK_OUT"], "w") as f:
                f.write("\n".join(said) + "\n")
        first, last = rows[0], rows[-1]
        self.assertLessEqual(last[1], first[1])                                   # the page: no more nodes...
        self.assertLessEqual(last[2], first[2])                                   # ...or listeners than after the first card
        self.assertLess(last[3] - first[3], 1.0)                                  # its script memory: under 1 MB more
        self.assertLess(last[7] - min(r[7] for r in rows[1:]), 6.0)               # the agent, once warm: under 6 MB more
        self.assertEqual(page.value("document.querySelectorAll('sofa-box-now').length"), 1)


class OverAPageAsTape(OverAPage):
    """The same in the Tape look (Home's Sticker and Drawn icons): one picture's worth, and the card still works."""
    LOOK = "tape"

    def test_1_a_new_track_is_a_card_over_the_page(self):
        page = self.open("/article")
        self.m.value("(skip(), 1)")
        title = self.m.value("navigator.mediaSession.metadata.title")
        c = self.card(page, lambda c: "on" in c["class"] and c["title"] == title)
        self.assertEqual(c["look"], "tape")
        time.sleep(0.4)
        self.assertEqual(page.style(c["node"], "background-color", "text-transform")[0], "rgb(239, 233, 220)")
        self.shot(page, "over-a-web-page")

    test_2_the_remotes_music_keys_reach_the_music_behind = None
    test_4_paused_and_asleep_behind_another_page_play_still_finds_it = None
    test_8_a_page_with_a_video_of_its_own_keeps_them = None
    test_5_the_bar_opens_it_with_the_remote = None
    test_6_a_site_with_a_strict_content_policy = None
    test_7_forty_cards_leave_no_more_behind_than_one = None
    test_9_a_long_evening_of_it_holds_no_more_than_it_started_with = None


class OverAPageAsSignal(OverAPageAsTape):
    LOOK = "signal"

    def test_1_a_new_track_is_a_card_over_the_page(self):
        page = self.open("/article")
        self.m.value("(skip(), 1)")
        title = self.m.value("navigator.mediaSession.metadata.title")
        c = self.card(page, lambda c: "on" in c["class"] and c["title"] == title)
        self.assertEqual(c["look"], "signal")
        time.sleep(0.4)
        self.assertEqual(page.style(c["node"], "color")[0], "rgb(124, 255, 155)")
        self.shot(page, "over-a-web-page")


if __name__ == "__main__":
    unittest.main()
