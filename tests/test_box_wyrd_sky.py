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
        self.p.value("WY.E.probe.family = '%s'; WY.begin(); WY.menu.hide(); 1" % family)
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
        r = self.p.value("(() => { const N = WY.skyNow(), s = WY.W.st; return [N.tint, N.sun === s.sunCol, N.amb === s.amb, N.low === s.low, N.pics, N.dark, N.rain, N.mist < 0.01]; })()")
        self.assertEqual(r, [[1, 1, 1], True, True, True, [1, 0, 0], 0, 0, True])

    def test_nothing_jumps(self):
        """a day second by second, sunrise to sunrise and on, whatever the weather does"""
        self.open()
        r = self.p.value("""(() => { let worst = [0, 0], dim = 9, bright = 0, out = 0, kinds = new Set(), was = null;
          for (const seed of [7, 4242, 990017]) { was = null; WY.level(20); for (let T = 0; T < 3400; T++) { const q = WY.skyAt(T, seed), l = q.tint[0] * 0.3 + q.tint[1] * 0.55 + q.tint[2] * 0.15;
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
        """the same luck and the same foes, step for step, at noon and in the rain at night"""
        out = []
        for hour in ("WY.sky(null)", "WY.sky(0.86, 'rain')", "WY.sky(0.1, 'mist')"):
            self.open(at=(-2, -190))
            self.p.value("WY.D.seed = 7; %s; WY.luck(99); 1" % hour)
            out.append(self.p.value("""(() => { WY.H.inv = 1e6; const r = []; for (let k = 0; k < 8; k++) { WY.goto(-2 + k * 6, -190); WY.sim(1); r.push([WY.G.foes.length, WY.G.foes.map(f => [f.kind || f.def.name, Math.round(f.x * 1000), Math.round(f.z * 1000), f.hp, f.st])]); } return JSON.stringify(r); })()"""))
        self.assertGreater(len(out[0]), 60)
        self.assertEqual(out[0], out[1])
        self.assertEqual(out[0], out[2])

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
        fx = self.p.value("(() => { WY.fxCut(); return WY.fxCut(); })()")
        self.assertEqual(fx, 0)

    def test_it_thins_when_a_blow_is_coming(self):
        self.open()
        self.p.value("WY.sky(0.36, 'rain'); 1")
        self.until("WY.skyNow().on && WY.airN() && WY.airN()[0] > 300")
        most = "(() => { const m = WY.airMesh(); let a = 0; for (let i = 0; i < m.n; i++) a += m.u8[i * 20 + 19]; return a / m.n; })()"
        plain = self.p.value(most)
        self.p.value("WY.G.tele.push({ kind: 'disc', x: WY.H.x, z: WY.H.z, r: 2, dur: 60, t: 1, dmg: 0 }); 1")
        self.drawn()
        self.assertLess(self.p.value(most), plain * 0.62)

    def test_a_delver_from_before_there_were_hours(self):
        """an old save has no word on it, and opens with it on"""
        self.open()
        self.assertEqual(self.p.value("(() => { const k = Object.keys(localStorage).find(k => (localStorage[k] || '').includes('\\"slots\\"')); if (!k) return 'no save'; const j = JSON.parse(localStorage[k]); delete j.opts.sky; localStorage[k] = JSON.stringify(j); return 1; })()"), 1)
        self.p.call("Page.reload", {})
        self.until("!!(window.WY && WY.E.ready && WY.W)")
        self.assertEqual(self.p.value("WY.opts.sky"), 1)


if __name__ == "__main__":
    unittest.main()
