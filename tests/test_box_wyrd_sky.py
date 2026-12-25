"""Kharrow's hours and weather on a strong computer, in a real browser.

They're looks and nothing else: play has to be the same with them and without. The land is lit once, at noon, so the hour
is laid over it: it may never jump, go too dark to see a warning by, or stay behind in a cave or on a box without it."""
import time
import unittest

from tests import test_box_wyrd_menus as menus
from tests.test_box_speed import chrome


@unittest.skipUnless(chrome(), "needs Chrome")
class WyrdSky(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until = menus.WyrdMenus.until

    def open(self, rung=8, family="desktop", more="", at=(-2, -157)):
        """the look belongs to a desktop's own graphics: the test says it is one, on a picture small enough for a processor"""
        self.p.call("Emulation.setDeviceMetricsOverride", {"width": 240, "height": 135, "deviceScaleFactor": 1, "mobile": False})
        self.p.call("Page.navigate", {"url": "http://127.0.0.1:%d/games/wyrd/index.html?%s#test&gl&rung=%d%s" % (self.server.server_port, time.time(), rung, more)})
        self.until("!!(window.WY && WY.E.ready && WY.W)")
        self.p.value("WY.E.probe.family = '%s'; WY.opts.sky = 1; WY.opts.sight = 1; WY.begin(); WY.menu.hide(); 1" % family)
        self.until("WY.W.kind === 'town'")
        self.p.value("WY.hold(true); WY.goto(%d, %d); 1" % at)

    def drawn(self, n=2):
        """that many pictures more"""
        f = self.p.value("WY.E.g3.frame")
        self.until("WY.E.g3.frame > %d" % (f + n * 12), 20)

    def test_noon_on_a_fair_day_is_the_country_as_it_was(self):
        self.open()
        self.assertFalse(self.p.value("WY.sky().on"))                          # (a test that asks for no hour gets none)
        self.p.value("WY.sky(0.36, 'clear'); 1")
        self.until("WY.skyNow().on")
        # every region: the light and the air's colour are what they were; all that's added is the mist that always lies there
        own = {}
        for x, z in ((-7, 20), (-2, -157), (150, 0), (0, 150), (-150, 0), (0, -300), (0, 300), (300, 0), (-300, 0)):
            self.p.value("WY.goto(%d, %d); WY.sky(0.36, 'clear'); 1" % (x, z))
            self.drawn(1)
            r = self.p.value("(() => { const N = WY.skyNow(), s = WY.W.st, A = WY.airNow(); return [[N.tint, N.sun === s.sunCol, N.amb === s.amb, N.low === s.low, N.pics, N.dark, N.rain], N.mist, N.fog, A.fog, N.far / A.far, WY.W.region(WY.H.x, WY.H.z)]; })()")
            self.assertEqual(r[0], [[1, 1, 1], True, True, True, [1, 0, 0], 0, 0])
            own[r[5]] = r[1]
            self.assertAlmostEqual(r[4], 1 - 0.34 * r[1], places=3)
            if r[1] < 0.001:
                self.assertEqual(r[2], r[3])
            else:                                                              # (the mist's own grey, no more of it than there is mist)
                for s in (16, 8, 0):
                    self.assertLessEqual(abs((r[2] >> s & 255) - (r[3] >> s & 255)), 2 + 255 * 0.3 * r[1])
        self.assertIn(0, [round(v, 3) for v in own.values()], own)
        self.assertGreaterEqual(len(own), 4, own)

    def test_nothing_jumps(self):
        """a day second by second, sunrise to sunrise and on, whatever the weather does"""
        self.open()
        r = self.p.value("""(() => { let worst = [0, 0], dim = 9, bright = 0, out = 0, kinds = new Set(), was = null;
          for (const seed of [7, 4242, 990017]) { was = null; WY.level(1); for (let T = 0; T < 3400; T++) { if (T === 200) WY.level(4); const q = WY.skyAt(T, seed), l = q.tint[0] * 0.3 + q.tint[1] * 0.55 + q.tint[2] * 0.15;
            if (was) { for (let j = 0; j < 3; j++) worst[0] = Math.max(worst[0], Math.abs(q.tint[j] - was.tint[j])); for (const k of ["rain", "mist", "grey", "dark"]) worst[1] = Math.max(worst[1], Math.abs(q[k] - was[k])); }
            for (const k of ["rain", "mist", "grey", "dark"]) if (!(q[k] >= 0 && q[k] <= 1)) out++; dim = Math.min(dim, l); bright = Math.max(bright, ...q.tint); kinds.add(q.rain > 0.5 ? "rain" : q.mist > 0.6 ? "mist" : q.grey > 0.6 ? "grey" : "fair"); was = q; } }
          return { worst, dim, bright, out, kinds: [...kinds].sort() }; })()""")
        self.assertEqual(r["out"], 0)
        self.assertLess(r["worst"][0], 0.09)
        self.assertLess(r["worst"][1], 0.09)
        self.assertGreater(r["dim"], 0.24)                                     # (the darkest there is: rain at midnight)
        self.assertLess(r["bright"], 1.1)
        self.assertEqual(r["kinds"], ["fair", "grey", "mist", "rain"])

    def test_play_is_the_same_with_it_and_without(self):
        """the same luck and the same foes, step for step, with a picture drawn after each: at noon, in the rain at night, in the mist"""
        out = []
        for hour in ("null", "0.86, 'rain'", "0.1, 'mist'"):
            self.open(at=(-2, -190))
            self.p.value("WY.growGrass(); 1")                                  # (all the land made first: it's made by the clock, and its foes with it)
            out.append(self.p.value("""(() => { WY.D.seed = 7; WY.sky(%s); WY.H.inv = 1e6; for (const f of WY.G.foes) { f.yaw = 0; f.t = 0; f.walkT = 0; } WY.luck(99); let on = 0; const r = [];
              for (let k = 0; k < 40; k++) { WY.sim(0.2); WY.picture(); WY.drawNow(); on += WY.skyNow().on ? 1 : 0; r.push(WY.G.foes.map(f => [f.def.name, Math.round(f.x * 1000), Math.round(f.z * 1000), f.hp, f.st])); } return [on, r[0].length, JSON.stringify(r)]; })()""" % hour))
        self.assertEqual([o[0] for o in out], [0, 40, 40])
        self.assertGreater(out[0][1], 2)
        self.assertEqual(out[0][2], out[1][2])
        self.assertEqual(out[0][2], out[2][2])

    def test_other_boxes_and_the_option_have_none_of_it(self):
        for rung, family, more in ((8, "pi5", ""), (6, "desktop", ""), (4, "pi3", ""), (8, "desktop", "&sky=0"), (8, "desktop", "&lush=0")):
            with self.subTest(rung=rung, family=family, more=more):
                self.open(rung, family, more)
                self.p.value("WY.sky(0.86, 'rain'); 1")
                self.drawn()
                self.assertEqual(self.p.value("[WY.skyNow().on, WY.airN(), WY.SKYPICS.p.filter(Boolean).length, Array.from(WY.E.g3.tint)]"), [False, None, 0, [1, 1, 1]])

    def test_switched_off_the_light_is_given_back(self):
        self.open()
        self.drawn()
        light = "JSON.stringify([WY.E.g3.L.sunCol, WY.E.g3.L.amb, WY.E.g3.L.ground, WY.E.g3.L.fogCol, WY.E.g3.L.fogSun, WY.E.g3.L.fog, WY.E.g3.tint].map(a => Array.from(a)))"
        was = self.p.value(light)
        self.p.value("WY.sky(0.86, 'rain'); 1")
        self.until("WY.skyNow().on && WY.skyNow().dark === 1")
        self.assertNotEqual(self.p.value(light), was)
        self.p.value("WY.optionTo('sky', 0); 1")
        self.until("!WY.skyNow().on")
        self.drawn()
        self.assertEqual(self.p.value(light), was)

    def test_a_cave_has_no_hour(self):
        self.open()
        self.p.value("WY.sky(0.86, 'rain'); 1")
        self.until("WY.skyNow().on")
        self.p.value("WY.hold(false); WY.go(0); 1")
        self.until("WY.W.kind !== 'town' && WY.den()", 40)
        self.p.value("WY.hold(true); 1")
        self.drawn()
        night = self.p.value("[WY.skyNow().on, Array.from(WY.E.g3.tint), Array.from(WY.E.g3.L.sunCol)]")
        self.assertEqual(night[:2], [False, [1, 1, 1]])
        self.p.value("WY.sky(null); WY.hold(false); WY.town(); 1")
        self.until("WY.W.kind === 'town'", 40)
        self.p.value("WY.go(0); 1")
        self.until("WY.W.kind !== 'town' && WY.den()", 40)
        self.p.value("WY.hold(true); 1")
        self.drawn()
        self.assertEqual(self.p.value("Array.from(WY.E.g3.L.sunCol)"), night[2])

    def test_the_skies_are_painted_once(self):
        """going in and out of the ground makes no more of them"""
        self.open()
        self.p.value("WY.sky(0.67, 'grey'); window.made = 0; const p = WY.E.g3.picture; WY.E.g3.picture = function (...a) { if (a[1] && a[1].round) made++; return p.apply(this, a); }; WY.hold(false); 1")
        self.until("WY.skyNow().on")
        for i in range(2):
            self.p.value("WY.go(0); 1")
            self.until("WY.W.kind !== 'town'", 40)
            self.p.value("WY.town(); 1")
            self.until("WY.W.kind === 'town' && WY.skyNow().on", 40)
        self.assertLessEqual(self.p.value("made"), 3 + 2)                      # (the three kept, and noon's own each time, as before)
        self.assertEqual(self.p.value("WY.SKYPICS.p.filter(Boolean).length"), 3)

    def test_whatever_falls_there_is_room_for_it_and_for_the_warnings(self):
        self.open()
        for at, p, kind in (((-2, -157), 0.86, "rain"), ((-2, -157), 0.36, "rain"), ((-2, -157), 0.05, "mist"), ("fen", 0.02, "rain"), ("cinder", 0.36, "rain")):
            with self.subTest(at=at, kind=kind):
                if isinstance(at, str):
                    self.p.value("""(() => { const k = { fen: 2, cinder: 4 }['%s']; for (let r = 40; r < 900; r += 10) for (let a = 0; a < 6.28; a += 0.15) { const x = Math.sin(a) * r, z = Math.cos(a) * r; if ([[0, 0], [25, 0], [-25, 0], [0, 25], [0, -25]].every(d => WY.W.region(x + d[0], z + d[1]) === k)) { WY.goto(x, z); return 1; } } })()""" % at)
                self.p.value("WY.sky(%s, '%s'); 1" % (p, kind))
                self.until("WY.skyNow().on && WY.airN() && WY.airN()[0] > 300")
                self.drawn()
                n, cap = self.p.value("WY.airN()")
                self.assertLess(n, cap - 200, "some of it is cut")
                fx = self.p.value("""(() => { WY.G.tele.length = 0; for (let k = 0; k < 6; k++) WY.G.tele.push({ kind: 'disc', x: WY.H.x + k, z: WY.H.z - k, r: 3, dur: 60, t: 30, dmg: 0 });
                  WY.fxCut(); WY.fxN(); for (let k = 0; k < 3; k++) { WY.picture(); WY.drawNow(); } WY.G.tele.length = 0; return [WY.fxN(), WY.fxCut()]; })()""")
                self.assertGreater(fx[0], 900, "no warnings to look at")
                self.assertEqual(fx[1], 0)

    def test_clouds_shadows_cross_the_land(self):
        """in the engine's deep look: every one of its programs still builds, a cloud darkens, it drifts with no seam, and none asked for is none"""
        self.open()
        self.p.value("WY.sky(0.36, 'clear'); WY.growGrass(); 1")
        self.until("WY.skyNow().on")
        r = self.p.value("""(() => { const g = WY.E.g3, gl = g.gl, out = {}; out.built = ["stillDeep", "stillWindDeep", "stillShadeDeep", "stillWindShadeDeep", "moveDeep", "moveTwoDeep", "coatDeep", "coat"].filter(n => !g.prog(n));
          const see = C => { WY.clouds(C); WY.picture(); WY.drawNow(); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, b = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, b); return b; };
          const diff = (a, b) => { let d = 0; for (let i = 0; i < a.length; i += 4) d += Math.abs(a[i + 1] - b[i + 1]); return d / (a.length / 4); }, sum = a => { let d = 0; for (let i = 0; i < a.length; i += 4) d += a[i + 1]; return d / (a.length / 4); };
          const none = see({ dark: 0 }), again = see({ dark: 0, x: 0.4 }), on = see({ dark: 0.5, x: 0.2, z: 0.1 }), whole = see({ dark: 0.5, x: 3.2, z: 7.1 }), moved = see({ dark: 0.5, x: 0.5, z: 0.1 }); WY.clouds(null);
          out.same = diff(none, again); out.darker = sum(none) - sum(on); out.seam = diff(on, whole); out.moves = diff(on, moved); return out; })()""")
        self.assertEqual(r["built"], [])
        self.assertLess(r["same"], 0.02)
        self.assertGreater(r["darker"], 1.5)
        self.assertLess(r["seam"], 0.05)
        self.assertGreater(r["moves"], 1)

    def test_it_thins_when_a_blow_is_coming(self):
        """an ordinary foe's, which is what there is in the open country; and it comes back when that's over"""
        self.open(at=(-2, -190))
        self.p.value("WY.growGrass(); WY.hold(false); WY.sim(0.2); WY.hold(true); WY.sky(0.36, 'rain'); 1")
        most = """(() => { const f = WY.G.foes[0]; if (!f) return null; f.seen = true; f.x = WY.H.x + 2; f.z = WY.H.z; f.st = %s; WY.G.t += 1; for (let i = 0; i < 3; i++) { WY.G.t += 0.25; WY.picture(); WY.drawNow(); }
          const m = WY.airMesh(); let a = 0; for (let i = 0; i < m.n; i++) a += m.u8[i * 20 + 19]; return [WY.skyNow().on, a / m.n]; })()"""
        plain, coming, after = (self.p.value(most % st) for st in ("'idle'", "'wind'", "'idle'"))
        self.assertTrue(plain[0])
        self.assertLess(coming[1], plain[1] * 0.62)
        self.assertGreater(after[1], plain[1] * 0.8)

    def test_a_warning_reads_through_the_air(self):
        """the air may close in with the weather, never on the delver and what's near them"""
        self.open()
        for sight in (0, 1, 2):
            for p, kind in ((0.86, "rain"), (0.02, "mist")):
                near = self.p.value("(() => { WY.opts.sight = %d; WY.sky(null); WY.picture(); WY.drawNow(); const a = WY.E.g3.L.fog[0]; WY.sky(%s, '%s'); WY.skyNow().clime[1] = 0.42; WY.picture(); WY.drawNow(); return [a, WY.E.g3.L.fog[0], WY.E.g3.L.fog[1]]; })()" % (sight, p, kind))
                self.assertGreaterEqual(near[1] + 0.01, min(near[0], 25))
                self.assertGreater(near[2] - near[1], 20)

    def test_a_picture_with_no_step_in_it_hurries_nothing(self):
        """on a 75 or 144 Hz screen some pictures come between two steps: the wet ground doesn't dry in one of them"""
        self.open()
        r = self.p.value("""(() => { WY.sky(0.36, 'rain'); WY.picture(); WY.drawNow(); const wet = WY.skyNow().wet; WY.skyNow().pin.kind = 'clear'; for (let i = 0; i < 5; i++) WY.drawNow(); const still = WY.skyNow().wet;
          WY.G.t += 200; for (let i = 0; i < 700; i++) { WY.G.t += 0.25; if (i % 100 === 0) WY.drawNow(); } return [wet, still, WY.skyNow().rain]; })()""")
        self.assertEqual(r, [1, r[1], 0])
        self.assertGreater(r[1], 0.99)

    def test_the_rain_is_heard_only_where_it_falls(self):
        self.open()
        self.p.value("WY.sound(); WY.hold(false); WY.sky(0.36, 'rain'); 1")
        self.until("WY.rainVol() > 0.03")
        self.p.value("WY.menu.show('pause'); 1")
        self.until("WY.rainVol() === 0")
        self.p.value("WY.menu.hide(); 1")
        self.until("WY.rainVol() > 0.03")
        self.p.value("WY.go(0); 1")
        self.until("WY.rainVol() === 0", 40)

    def test_a_delver_from_before_there_were_hours(self):
        """an old save has no word on it, and opens with it on"""
        self.open()
        self.assertEqual(self.p.value("""(() => { const k = Object.keys(localStorage).find(k => localStorage[k].includes('"slots"')); if (!k) return 'no save'; const j = JSON.parse(localStorage[k]); delete j.opts.sky; localStorage[k] = JSON.stringify(j); window.before = 1; return 1; })()"""), 1)
        self.p.call("Page.reload", {})
        self.until("!!(!window.before && window.WY && WY.E.ready && WY.W)")
        self.assertEqual(self.p.value("WY.opts.sky"), 1)


if __name__ == "__main__":
    unittest.main()
