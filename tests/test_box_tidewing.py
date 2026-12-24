"""Tidewing since 1.1.142, in a real browser: what the controls do with a press that comes a moment early, what a knock does,
the sea with height (the same waves for what floats as for what's drawn), the plain look a Pi 3 keeps, menus that can be
read from a sofa and in the hand, and what a long evening leaves behind let go."""
import functools
import http.server
import json
import shutil
import subprocess
import tempfile
import threading
import time
import unittest

from tests.test_box_speed import BOX, Page, chrome, free_port

SIZES = {"tv": (960, 540, 2, False), "phone": (667, 375, 2, True), "small": (320, 180, 1, False)}
OLD = {"v": 1, "best": {"wren": {"place": 1, "time": 81.2}}, "open": 8, "cups": {"tide": 1}, "trial": {}, "ghost": {}, "craft": ["swift", "wren"],
       "opts": {"picture": "auto", "music": 6, "sound": 8, "camera": 0, "throttle": 0, "pixels": 1, "shake": 1}}   # (as 1.1.141 left one)
# the screen that's up: its smallest word, the chosen row's contrast, what runs off the view or lies over the hints
LOOK = """(() => { const scr = document.querySelector("#view > .screen:not(.hidden)"), V = document.getElementById("view").getBoundingClientRect(), rgb = c => c.match(/[\\d.]+/g).map(Number);
  const lum = c => { const f = c.slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  let small = 99, what = "", off = []; const hint = scr.querySelector(".hint"), H = hint && hint.getBoundingClientRect();
  for (const el of scr.querySelectorAll("*")) { const r = el.getBoundingClientRect(); if (!r.width || el.closest("svg")) continue;
    if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue; const px = parseFloat(getComputedStyle(el).fontSize), t = el.textContent.trim().slice(0, 24); if (px < small) { small = px; what = t; }
    if (r.left < V.left - 1 || r.right > V.right + 1 || r.top < V.top - 1 || r.bottom > V.bottom + 1) off.push("off the view: " + t);
    if (H && H.width && !hint.contains(el) && r.bottom > H.top + 1 && r.top < H.bottom && r.right > H.left && r.left < H.right) off.push("over the hints: " + t); }
  const on = scr.querySelector(".item.on:not(.card)"); let low = 99; if (on) { const a = lum(rgb(getComputedStyle(on).backgroundColor)), b = lum(rgb(getComputedStyle(on).color)); low = (Math.max(a, b) + .05) / (Math.min(a, b) + .05); }
  return { small, what, low, off }; })()"""


@unittest.skipUnless(chrome(), "needs Chrome")
class Tidewing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=BOX))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.dir, cls.port = tempfile.mkdtemp(), free_port()
        cls.chrome = subprocess.Popen([chrome(), "--headless=new", "--no-sandbox", "--no-first-run", "--disable-dev-shm-usage", "--remote-debugging-port=%d" % cls.port, "--user-data-dir=" + cls.dir,
                                       "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--mute-audio", "--window-size=960,540", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.p = Page(cls.port, "about:blank")
        cls.p.call("Page.enable")

    @classmethod
    def tearDownClass(cls):
        cls.p.close()
        cls.chrome.terminate()
        cls.chrome.wait(10)
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def until(self, what, secs=60):
        for _ in range(int(secs * 10)):
            if self.p.value(what):
                return
            time.sleep(0.1)
        self.fail("never: " + what)

    def open(self, size="small", look="&gl&rung=3", save=None):
        """look: which picture, asked for outright (a machine with no graphics card would draw flat by itself)"""
        w, h, scale, touch = SIZES[size]
        self.p.call("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": scale, "mobile": touch})
        self.p.call("Emulation.setTouchEmulationEnabled", {"enabled": touch, "maxTouchPoints": 5 if touch else 1})
        at = "http://127.0.0.1:%d/games/tidewing/" % self.server.server_port
        self.p.call("Page.navigate", {"url": at + "app.webmanifest"})
        self.until("location.pathname.endsWith('app.webmanifest')")
        self.p.value("localStorage.clear(); %s 1" % ("localStorage.setItem('tidewing', %s);" % json.dumps(json.dumps(save)) if save else ""))
        self.p.call("Page.navigate", {"url": at + "index.html?%s#test%s" % (time.time(), look)})
        self.until("!!(window.TW && TW.E.ready && TW.world && TW.state === 'attract')")
        self.p.value("window.errs = []; addEventListener('error', e => errs.push(String(e.message))); 1")

    def race(self, course=0):
        self.p.value("TW.race = 'single'; TW.startRace(%d); TW.go(); 1" % course)

    def key(self, k, down):
        self.p.call("Input.dispatchKeyEvent", dict({"type": "keyDown" if down else "keyUp", "key": k}, **({"text": k} if down and len(k) == 1 else {})))

    # ---- the controls
    def test_a_carve_pressed_a_moment_early_is_a_carve(self):
        self.open()
        self.race()
        self.key("ArrowUp", True)
        self.until("TW.you.speed > 25", 30)
        self.p.value("window.braked = 0; window.carved = 0; (function look() { braked = Math.max(braked, TW.you.braking); carved = Math.max(carved, TW.you.carve); requestAnimationFrame(look); })(); 1")
        self.key("z", True)
        self.key("ArrowRight", True)
        self.until("carved === 1", 10)
        self.assertEqual(self.p.value("braked"), 0)
        before = self.p.value("(() => { window.kicked = 0; (function look() { kicked = Math.max(kicked, TW.you.kickT); requestAnimationFrame(look); })(); return TW.you.kickT; })()")
        self.assertLessEqual(before, 0)
        self.until("TW.you.carveT > 0.7", 20)
        self.key("z", False)                                                 # let go of, it gives back a push
        self.until("kicked > 0.2", 10)
        self.key("ArrowRight", False)
        self.key("z", True)                                                  # and with no turn coming, it's the brake
        self.until("braked === 1", 10)
        self.key("z", False)
        self.key("ArrowUp", False)
        self.assertEqual(self.p.value("errs"), [])

    def test_a_tap_of_the_boost_is_a_burst(self):
        self.open()
        self.race()
        self.key("ArrowUp", True)
        self.until("TW.you.speed > 20", 30)
        self.p.value("TW.you.boost = 1; window.most = 0; (function look() { if (TW.you.boosting) most = Math.max(most, TW.you.tapT); requestAnimationFrame(look); })(); 1")
        self.key("x", True)
        time.sleep(0.05)
        self.key("x", False)
        self.until("most > 0.1", 10)
        self.until("!TW.you.boosting", 10)
        self.assertGreater(self.p.value("TW.you.boost"), 0.3)                # (a tap spends a tap's worth)
        self.key("ArrowUp", False)

    def test_throttle_on_the_last_lamp_is_a_flying_start(self):
        self.open()
        for early, flies in ((False, True), (True, False)):                  # pressed as it goes; held since the lamps began
            self.p.value("TW.race = 'single'; TW.startRace(0); 1")
            if early:
                self.key("ArrowUp", True)
            self.until("TW.state === 'countdown'", 30)
            if not early:
                self.p.value("window.lamps = 0; 1")
                self.until("TW.countT > 2.75 || TW.state === 'race'", 20)
                self.key("ArrowUp", True)
            self.until("TW.state === 'race' && TW.raceT > 0.3", 20)
            self.assertEqual(self.p.value("TW.players[0].away"), flies)
            self.key("ArrowUp", False)

    def test_a_knock_is_felt_and_can_be_turned_off(self):
        ram = """(() => { const o = TW.world.islands[0], r = TW.you; r.x = o.x - o.r - 4; r.z = o.z; r.yaw = Math.PI / 2; r.vx = 34; r.vz = 0; r.bumpT = 0; window.felt = 0; window.hit = 0; window.rolled = 0; window.fast = 0;
            SofaPad.rumble = () => { felt++; }; (function look() { hit = Math.max(hit, r.hitT); rolled = Math.max(rolled, Math.abs(r.wob), Math.abs(r.dip)); requestAnimationFrame(look); })(); return 1; })()"""
        for shake in (1, 0):
            self.open(save=dict(OLD, opts=dict(OLD["opts"], shake=shake)))
            self.race(1)
            time.sleep(0.2)
            self.p.value(ram)
            self.until("hit > 0.2", 15)
            self.until("rolled > 0.03", 10)
            self.assertEqual(self.p.value("felt > 0"), bool(shake))
            self.until("TW.you.hitT <= 0 && Math.abs(TW.you.dip) < 0.05", 15)   # and it settles
            self.assertEqual(self.p.value("errs"), [])

    # ---- the picture
    def test_the_plain_look_stays_plain(self):
        self.open(look="&gl&rung=3")
        self.race(1)
        time.sleep(1)
        rich, top, ocean, tris, calls = self.p.value("[TW.G.rich, TW.G.top, !!TW.g3.P.ocean, TW.g3.tris, TW.g3.calls]")
        self.assertEqual([rich, top, ocean], [False, False, False])
        self.assertLess(tris, 7000)                                          # (what a Pi 3 draws: as before)
        self.assertLess(calls, 32)
        self.assertEqual(self.p.value("errs"), [])

    def test_the_fuller_look_is_made_of_the_models(self):
        self.open(look="&gl&rung=6")
        for c in (0, 8):
            self.race(c)
            time.sleep(1.5)
            self.assertEqual(self.p.value("[TW.E.mode, TW.G.rich, TW.G.bodies.length]"), ["gl", True, 4])
            self.assertLess(self.p.value("TW.g3.tris"), 60000)
        self.assertEqual(self.p.value("errs"), [])

    def test_flat_still_races(self):
        self.open(look="&flat")
        self.race(9)
        self.until("TW.racers.filter(r => r.ai && r.speed > 10).length > 1", 30)
        self.assertEqual(self.p.value("[TW.E.mode, errs]"), ["flat", []])

    def test_the_seas_sheet_has_no_holes_and_its_relief_no_edges(self):
        self.open()
        area, odd, n = self.p.value("""(() => { const m = Low3D.Kit.ocean(), f = m.f; let a = 0, odd = 0; for (let i = 0; i < m.n; i += 3) { const p = k => [f[(i + k) * 5], f[(i + k) * 5 + 2]], [A, B, C] = [p(0), p(1), p(2)];
            a += Math.abs((B[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (B[1] - A[1])) / 2; } for (let i = 0; i < m.n; i++) if (m.i8[i * 20 + 12] || m.i8[i * 20 + 14]) odd++; return [a, odd, m.n]; })()""")
        self.assertAlmostEqual(area / 8000 ** 2, 1, places=5)                # all of it once: nothing missing, nothing twice
        self.assertGreater(odd, 200)                                         # and points that sit on a coarser side know it
        self.assertLess(n / 3, 40000)
        flat, clipped, jump = self.p.value("""(() => { const [px, n] = Low3D.Kit.swell(256, 7).data; let same = 0, clip = 0, jump = 0; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const o = (y * n + x) * 4, r = (y * n + (x + 1) % n) * 4;
            if (px[o] === px[r] && px[o + 1] === px[r + 1] && px[o + 2] === px[r + 2]) same++; if (px[o] % 255 === 0 || px[o + 1] % 255 === 0) clip++; jump = Math.max(jump, Math.abs(px[o + 2] - px[r + 2])); } return [same / n / n, clip / n / n, jump]; })()""")
        self.assertLess(flat, 0.05)
        self.assertLess(clipped, 0.02)
        self.assertLess(jump, 60)                                            # (and it meets itself all round)

    def test_what_floats_rides_the_waves_that_are_drawn(self):
        self.open()
        deep, shore, most = self.p.value("""(() => { const S = new Low3D.Swell([[0.09, 0, 1.1, 0.4], [0, 0.07, -0.9, 0.3]], [], { bed: (x, z) => x < 0 ? 1 : 0 }); let d = 0, s = 0;
            for (let i = 0; i < 400; i++) { d = Math.max(d, Math.abs(S.at(i * 3.1, i * 7.7, i * 0.21))); s = Math.max(s, Math.abs(S.at(-i * 3.1 - 1, i * 7.7, i * 0.21))); } return [d, s, S.most]; })()""")
        self.assertAlmostEqual(most, 0.7, places=5)
        self.assertGreater(deep, 0.6)
        self.assertLess(shore, 0.11)                                         # calm where it's shallow

    # ---- the menus, and what's kept
    def test_an_old_save_opens_as_it_was(self):
        self.open(save=OLD)
        got = self.p.value("(() => { const s = TW.save(); return [s.best.wren.time, s.open, s.cups.tide, s.craft[0], s.opts.shake]; })()")
        self.assertEqual(got, [81.2, 8, 1, "swift", 1])

    def test_every_word_can_be_read_and_has_its_place(self):
        for size, least in (("tv", 11), ("phone", 11.5)):
            self.open(size, save=OLD)
            for screen in ("title", "cups", "courses", "craft", "options", "pause"):
                self.p.value("TW.menu.show('%s'); 1" % screen)
                time.sleep(0.25)
                look = self.p.value(LOOK)
                with self.subTest(size=size, screen=screen):
                    self.assertGreaterEqual(look["small"], least, look["what"])
                    self.assertGreater(look["low"], 4.5)
                    self.assertEqual(look["off"], [])

    def test_every_waters_card_has_its_own_colours(self):
        self.open("tv", save=OLD)
        self.p.value("TW.menu.show('cups'); TW.menu.show('courses'); 1")
        ids, missing = self.p.value("""(() => { const all = [...document.querySelectorAll("#cards [id], #cupcards [id]")].map(e => e.id), miss = [...document.querySelectorAll("#cards [fill^='url'], #cupcards [fill^='url']")]
            .filter(e => { const d = document.getElementById(e.getAttribute("fill").slice(5, -1)); return !d || d.closest(".card") !== e.closest(".card"); }).length; return [all.length - new Set(all).size, miss]; })()""")
        self.assertEqual([ids, missing], [0, 0])                             # (one that borrows a hidden card's is drawn black)

    def test_what_a_long_evening_leaves_is_let_go(self):
        self.open(look="&gl&rung=6")
        self.p.value("""(() => { const gl = TW.g3.gl; window.held = { b: 0, t: 0 }; for (const [n, k] of [["Buffer", "b"], ["Texture", "t"]]) { const c = gl["create" + n].bind(gl), d = gl["delete" + n].bind(gl);
            gl["create" + n] = () => { held[k]++; return c(); }; gl["delete" + n] = x => { if (x) held[k]--; d(x); }; } return 1; })()""")
        seen = []
        for lap in range(4):
            for c in (0, 1):
                self.race(c)
                time.sleep(0.5)
            seen.append(self.p.value("[held.b, held.t]"))
        self.assertEqual(seen[1], seen[3])                                   # (the same two waters, again and again: no more kept each time)


if __name__ == "__main__":
    unittest.main()
