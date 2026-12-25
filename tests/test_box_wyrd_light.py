"""Kharrow's open country on a strong computer: finer ground, a carpet of grass and soft shade, in a real browser.

The land is made in slices, so that no picture waits for it: what comes out has to be the same however it was cut. The
grass has to follow the shade of a tree that falls or grows again, keep off the roads, and be given back underground; and
on every other box the country has to be the plain one."""
import time
import unittest

from tests import test_box_wyrd_menus as menus
from tests.test_box_speed import chrome

TOOLS = """window.S = WY.stream(); window.g3 = WY.E.g3; window.print = m => { let h = 2166136261; const b = m.u8, n = m.n * 20; for (let i = 0; i < n; i++) h = Math.imul(h ^ b[i], 16777619); return m.n + ":" + (h >>> 0); };
  /* one place made again. tick: what each look at the clock adds, in milliseconds (0: it never runs out of time, so it's made whole; 9: a slice for every place it may stop); between: other work, as the game does some between two slices */
  window.again = (T, c, tick, between) => { let steps = 0, out = 0; const up = g3.upload, now = performance.now; let t = now.call(performance); g3.upload = m => { if (m === T.base) out = print(m); return up.call(g3, m); };
    performance.now = () => (t += tick); try { c.state = 0; WY.picture(); while (!T.work(g3, c, !tick)) { WY.picture(); steps++; if (between) between(steps); } } finally { delete performance.now; g3.upload = up; } return [out, steps]; };
  window.calm = () => { WY.growGrass(); const T = WY.grass(); return T && T.list.length; };
  window.blades = (T, c) => { again(T, c, 0); const m = T.base, a = []; for (let i = 0; i < m.n; i++) a.push([m.f[i * 5], m.f[i * 5 + 1], m.f[i * 5 + 2]]); return a; }; 1"""


@unittest.skipUnless(chrome(), "needs Chrome")
class WyrdLight(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until = menus.WyrdMenus.until

    def open(self, rung=8, family="desktop", more="", at=(-2, -157), plain=False):
        """the look belongs to a desktop's own graphics: the test says it is one, on a picture small enough for a processor"""
        self.p.call("Emulation.setDeviceMetricsOverride", {"width": 240, "height": 135, "deviceScaleFactor": 1, "mobile": False})
        self.p.call("Page.navigate", {"url": "http://127.0.0.1:%d/games/wyrd/index.html?%s#test&gl&rung=%d%s" % (self.server.server_port, time.time(), rung, more)})
        self.until("!!(window.WY && WY.E.ready && WY.W)")
        self.p.value("WY.E.probe.family = '%s'; WY.begin(); WY.menu.hide(); 1" % family)
        self.until("WY.W.kind === 'town'")
        self.p.value("WY.hold(true); WY.goto(%d, %d); 1" % at)
        self.p.value(TOOLS)
        self.assertEqual(self.p.value("[WY.E.mode, WY.lush()]"), ["gl", rung >= 7 and family == "desktop" and not more and not plain])

    def test_the_land_is_the_same_however_it_was_cut(self):
        """whole, in the game's slices, and in the smallest there can be, with grass being made in between"""
        self.open()
        r = self.p.value("""(() => { calm(); const T = WY.grass(), cell = T.at(WY.H.x, WY.H.z);
          const other = () => { if (cell.state === 4) cell.state = 0; T.work(g3, cell, false); };
          return S.list.filter(c => !c.blank && c.state === 4).slice(0, 6).map(c => [again(S, c, 0), again(S, c, 1), again(S, c, 9, other)]); })()""")
        self.assertEqual(len(r), 6)
        for whole, cut, fine in r:
            self.assertEqual((cut[0], fine[0]), (whole[0], whole[0]))
            self.assertEqual(whole[1], 0)
            self.assertGreater(cut[1], 25)                                    # (nowhere near one picture's work: a slice each)
            self.assertGreater(fine[1], 150)

    def test_the_grass_is_the_same_however_it_was_cut(self):
        self.open()
        r = self.p.value("""(() => { calm(); const T = WY.grass(), land = S.at(WY.H.x + 60, WY.H.z);
          const other = () => { if (land.state === 4) land.state = 0; S.work(g3, land, false); }, all = T.list.map(c => [again(T, c, 0), again(T, c, 1)]);
          const c = T.at(WY.H.x, WY.H.z); all.push([again(T, c, 0), again(T, c, 9, n => n > 3 && other())]); return all; })()""")
        self.assertEqual(len(r), 26)
        self.assertGreater(sum(1 for whole, cut in r if whole[0]), 12, "no grass to look at")
        for whole, cut in r:
            self.assertEqual(whole[0], cut[0])
            if whole[0]:
                self.assertGreater(cut[1], 15)

    def test_a_chunk_begun_again_halfway_is_whole(self):
        self.open()
        r = self.p.value("""(() => { calm(); const c = S.at(WY.H.x, WY.H.z), was = again(S, c, 0)[0]; c.state = 0; for (let i = 0; i < 3; i++) S.work(g3, c, false);
          return [was, again(S, c, 1)[0], c.data.it]; })()""")
        self.assertEqual(r[0], r[1])
        self.assertIsNone(r[2])                                               # (nothing of the making is kept)

    def test_the_box_changing_its_picture_halfway_leaves_no_holes(self):
        """the governor steps down, then up, while a piece of the land is being made: it's finished as it was begun, then made again"""
        self.open(7)
        r = self.p.value("""(() => { calm(); const c = S.at(WY.H.x, WY.H.z), lushWas = again(S, c, 0)[0], to = k => { WY.E.gov.set(k); return [WY.E.rung.h, WY.lush()]; };
          const half = k => { S.remake(WY.H.x, WY.H.z); for (let i = 0; i < 6; i++) S.update(g3, WY.H.x, WY.H.z); if (S.job !== c) throw new Error("not the one being made"); return to(k); };
          const looks = () => [...new Set(S.list.filter(q => !q.blank).map(q => q.data.lush))], out = { down: half(6) };
          calm(); out.plain = looks(); out.grass = WY.grass().list.length; out.plainIs = again(S, c, 0)[0]; out.rests = half(7); calm(); out.still = [looks(), WY.grass().list.length]; WY.rested(); to(6); calm(); out.up = half(7); calm(); out.lush = looks(); out.again = WY.grass().list.length; out.shades = S.list.every(q => q.blank || q.data.shades); out.same = again(S, c, 0)[0] === lushWas; out.verts = S.o.verts; return out; })()""")
        self.assertEqual(r["down"], [540, False])
        self.assertEqual((r["plain"], r["grass"]), ([False], 0))
        self.assertEqual((r["rests"], r["still"]), ([720, False], [[False], 0]))   # (back up, and doing without the look for a while)
        self.assertEqual(r["up"], [720, True])
        self.assertEqual((r["lush"], r["again"], r["shades"], r["same"], r["verts"]), ([True], 25, True, True, 5000))
        self.open(7, more="&lush=0")                                          # (and the plain one is the plain one: what stands there was settled at 720 lines)
        self.assertEqual(self.p.value("(() => { calm(); WY.E.gov.set(6); return again(S, S.at(WY.H.x, WY.H.z), 0)[0]; })()"), r["plainIs"])

    def test_a_box_that_cant_carry_the_look_stops_trying(self):
        """stepped down with it on: five minutes without it, one more try, and then none until the options are touched"""
        self.open(7)
        r = self.p.value("""(() => { calm(); const out = [], now = performance.now.bind(performance), step = k => { WY.E.gov.set(k); calm(); out.push([WY.E.rung.h, WY.lush()]); }; let on = 0; performance.now = () => now() + on;
          try { step(6); step(7); on = 299000; step(6); step(7); on = 320000; step(7); step(6); on = 9e8; step(7); WY.optionTo("deep", 1); step(7); } finally { delete performance.now; } return [out, WY.RESTS.n]; })()""")
        self.assertEqual(r, [[[540, False], [720, False], [540, False], [720, False], [720, True], [540, False], [720, False], [720, True]], 0])

    def test_a_runner_never_reaches_the_edge_of_the_made_land(self):
        """at 9 m/s, with the box stepping down and up again on the way: the land ahead comes before how the land behind looks"""
        self.open(7)
        r = self.p.value("""(() => { calm(); const now = performance.now; let t = now.call(performance), bad = [], n = 0; performance.now = () => (t += 0.4);
          try { for (let k = 0; k < 2400; k++) { if (k === 200) WY.E.gov.set(6); if (k === 1300) { WY.rested(); WY.E.gov.set(7); } WY.H.z += 9 / 60; WY.grow(); n++;
            for (const d of [0, 20, 32]) { const c = S.at(WY.H.x, WY.H.z + d); if (!c || !c.blank && !c.h) bad.push([k, d]); } } } finally { delete performance.now; }
          calm(); return [n, bad.slice(0, 4), [...new Set(S.list.filter(q => !q.blank).map(q => q.data.lush))], WY.grass().list.length]; })()""")
        self.assertEqual(r[:3], [2400, [], [True]])
        self.assertGreaterEqual(r[3], 25)

    def test_a_piece_waiting_as_the_options_change_isnt_forgotten(self):
        self.open()
        r = self.p.value("""(() => { calm(); S.remake(WY.H.x, WY.H.z); const c = S.at(WY.H.x, WY.H.z), was = c.again; WY.optionTo("grass", 1); const now = c.again; return [was, now, WY.grass().list.length > 0, calm()]; })()""")
        self.assertEqual(r, [True, False, True, 25])

    def test_a_phone_or_a_tablet_keeps_its_picture(self):
        """their chips can call themselves a computer's"""
        try:
            for agent, platform in (("Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X)", "iPhone"), ("Mozilla/5.0 (Linux; Android 16; SM-S931B)", "Linux armv8l"), ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)", "MacIntel")):
                self.p.call("Emulation.setUserAgentOverride", {"userAgent": agent, "platform": platform})
                self.p.call("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
                self.open(plain=True)
                self.assertEqual(self.p.value("(() => { calm(); return [S.at(WY.H.x, WY.H.z).data.shades, !!WY.grass()]; })()"), [None, False], agent)
        finally:
            self.p.call("Emulation.setTouchEmulationEnabled", {"enabled": False})
            self.p.call("Emulation.setUserAgentOverride", {"userAgent": ""})

    def test_grass_follows_a_tree_that_falls_and_grows_again(self):
        self.open()
        r = self.p.value("""(() => { calm(); const T = WY.grass(); let b = null, bd = 1e9;
          for (const c of S.list) for (const n of (c.data && c.data.nodes) || []) if (n.kind === "tree" && n.on && T.at(n.x, n.z)) { const d = Math.hypot(n.x - WY.H.x, n.z - WY.H.z); if (d < bd) { bd = d; b = n; } }
          const print1 = () => { const o = {}; const w = T.work; T.work = function (g, c, all) { const r = w.call(this, g, c, all); if (r) o[c.ix + " " + c.iz] = print(this.base); return r; }; let n = 0; while (WY.grow() && n++ < 60000); delete T.work; return o; };
          const all = () => { const o = {}; for (const c of T.list) o[c.ix + " " + c.iz] = again(T, c, 0)[0]; return o; };
          const up = all(), n = S.list.length; const other = S.list.find(c => c !== S.at(b.x, b.z) && !c.blank); S.remake((other.x0 + other.x1) / 2, (other.z0 + other.z1) / 2);
          b.on = false; b.spent = true; WY.nodeGone(b); const did = print1(), down = all(); b.on = true; b.spent = false; WY.nodeGone(b); const back = print1(), again_ = all();
          return { bd, up, did, down, back, again_ }; })()""")
        moved = {k for k in r["up"] if r["up"][k] != r["down"][k]}
        self.assertTrue(moved, "the tree threw no shade on any grass")
        self.assertLessEqual(moved, set(r["did"]))                            # (every cell its shade was on is made again…)
        self.assertLessEqual(len(r["did"]), 6)                                # (…and not the whole carpet)
        for k in r["did"]:
            self.assertEqual(r["did"][k], r["down"][k], "made before the ground was: the old shade's still in it")
        self.assertEqual(r["again_"], r["up"])
        self.assertLessEqual(moved, set(r["back"]))

    def test_nothing_grows_on_the_roads_the_square_or_in_the_water(self):
        """round the square, on the road out of it, and by a pool in the fen"""
        for i, at in enumerate(((14, 20), (120, 150), None)):
            self.open(at=at or (0, 60))
            if not at:
                self.p.value("""(() => { const w = WY.over(); let low = 9, at = null; for (let x = -330; x < 330; x += 3) for (let z = -330; z < 330; z += 3) if (w.region(x, z) === 2 && w.h(x, z) < low) { low = w.h(x, z); at = [x, z]; } WY.goto(...at); return low; })()""")
            r = self.p.value("""(() => { calm(); const T = WY.grass(), w = WY.over(), bad = []; let n = 0, wet = 0;
              for (const c of T.list) for (let x = c.x0; x < c.x1; x += 1) for (let z = c.z0; z < c.z1; z += 1) if (w.region(x, z) === 2 && w.on(x, z) < -0.2) wet++;
              for (const c of T.list) for (const q of blades(T, c)) { n++; const x = q[0], z = q[2]; if (Math.hypot(x, z - 4) < 13) bad.push("square"); if (Math.abs(q[1] - w.on(x, z)) > 1.2) bad.push("off the ground"); if (w.region(x, z) === 2 && w.on(x, z) < -0.2) bad.push("water");
                for (const r of w.roads) { const t = Math.max(0, Math.min(1, (x * r[0] + z * r[1]) / r[2])); if (Math.hypot(x - r[0] * t, z - r[1] * t) < 0.5) bad.push("road"); } }
              return [n, bad.slice(0, 5), wet]; })()""")
            self.assertGreater(r[0], 1000)
            self.assertEqual(r[1], [])
            if i == 2:
                self.assertGreater(r[2], 20, "no pool there")

    def test_underground_and_with_the_look_off_the_grass_is_given_back(self):
        self.open()
        self.assertEqual(self.p.value("calm()"), 25)
        r = self.p.value("(() => { const T = WY.grass(); WY.optionTo('deep', 0); return [WY.lush(), T.list.length, S.list.filter(c => c.data && c.data.shades).length]; })()")
        self.assertEqual(r, [False, 0, 0])
        self.p.value("WY.optionTo('deep', 1); 1")
        self.assertEqual(self.p.value("[WY.lush(), calm(), S.list.some(c => c.data && c.data.shades)]"), [True, 25, True])
        self.p.value("WY.hold(false); WY.go(3); 1")
        self.until("WY.W && !WY.W.over && WY.grass().list.length === 0")

    def test_the_world_is_the_same_one_without_it(self):
        ask = "(() => { S.fill(g3, WY.H.x, WY.H.z); return S.list.filter(c => !c.blank).sort((a, b) => a.ix - b.ix || a.iz - b.iz).map(c => [c.ix, c.iz, c.data.nodes.map(n => [n.kind, n.x, n.z, n.tree || 0]), c.data.blocks.map(b => [b.x, b.z, b.r]), c.data.deco.length]); })()"
        self.open()
        lush = self.p.value(ask)
        self.open(more="&lush=0")
        self.assertEqual(self.p.value(ask), lush)

    def test_other_boxes_keep_the_plain_country(self):
        """the same shapes, corner for corner, as with the look turned off"""
        ask = "(() => { calm(); const near = S.list.filter(c => !c.blank && Math.hypot((c.x0 + c.x1) / 2 - WY.H.x, (c.z0 + c.z1) / 2 - WY.H.z) < 45); return [WY.grass() ? WY.grass().list.length : 0, near.every(c => c.data.shades === null && !c.data.it), near.map(c => c.ix + ' ' + c.iz + ' ' + again(S, c, 9)[0]).sort()]; })()"
        for rung, family in ((4, "desktop"), (6, "desktop"), (8, "pi5")):
            self.open(rung, family)
            r = self.p.value(ask)
            self.assertEqual(r[:2], [0, True], (rung, family))
            self.assertGreater(len(r[2]), 3)
            self.open(rung, "desktop", more="&lush=0")
            self.assertEqual(self.p.value(ask)[2], r[2], (rung, family))


if __name__ == "__main__":
    unittest.main()
