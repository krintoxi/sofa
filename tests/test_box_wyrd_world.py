"""Kharrow's country: the way home by the thread, and the land drawn on to the horizon where a computer can carry it."""
import time
import unittest

from tests import test_box_wyrd_menus as menus

# the wells, the gates and the Thornhollow, as they stood before the landmarks came
WAS = [["well0", 9, 15], ["portal0", -9, 15], ["portal1", -73, -223], ["well1", -64, -219], ["well2", -20, -298], ["portal2", 190, -138], ["well3", 199, -134], ["well4", 308, -105], ["hollow-1", 181, -252], ["portal3", 190, 138], ["well5", 199, 142], ["well6", 195, 260], ["portal4", -73, 224], ["well7", -64, 228], ["well8", -187, 266], ["portal5", -249, -35], ["well9", -240, -31], ["well10", -311, -96]]

# far out in the open, with nothing after the delver; and the menu's or the map's line about the thread
KIT = """window.out = (x, z) => { const W = WY, H = W.H; W.hold(true); W.goto(x == null ? 120 : x, z == null ? 60 : z); W.sim(0.1); W.G.foes.length = 0; H.act = H.gather = H.deed = null; H.hp = W.S.hpMax; return W.homeFar(); };
window.line = sel => { const e = [...document.querySelectorAll(sel + " .item")].find(q => q.textContent.includes("Follow the thread home")); return e ? e.textContent + (e.classList.contains("off") ? " (off)" : "") : null; };
window.told = () => WY.G.toasts.map(q => q.text || q.s || q.t || JSON.stringify(q)).join(" | "); 1"""


@unittest.skipUnless(menus.chrome(), "no Chrome here")
class WyrdWorld(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until, middle, mouse, click = menus.WyrdMenus.until, menus.WyrdMenus.middle, menus.WyrdMenus.mouse, menus.WyrdMenus.click

    def ready(self, size="tv", full=False):
        menus.WyrdMenus.open(self, size, full)
        self.assertEqual(self.p.value(KIT), 1)
        self.p.value("WY.hold(true); WY.menu.hide(); 1")

    def key(self, key, code):
        for kind in ("keyDown", "keyUp"):
            self.p.call("Input.dispatchKeyEvent", {"type": kind, "key": key, "windowsVirtualKeyCode": code})

    # ---- the way home
    def test_h_takes_the_delver_home_and_then_the_thread_is_slack(self):
        self.ready()
        self.assertTrue(self.p.value("out()"))
        self.key("h", 72)
        r = self.p.value("(() => { const W = WY, job = W.H.gather && W.H.gather.job; W.sim(5); const still = [W.H.x, W.H.z, W.D.home, W.homeFar()]; W.sim(2.5); return { job, still, at: [W.H.x, W.H.z], kind: W.W.kind, wait: W.D.home, all: W.HOME.wait }; })()")
        self.assertEqual((r["job"], r["still"][2], r["still"][3], r["kind"]), ("home", 0, True, "town"), r)
        self.assertLess(r["at"][0] ** 2 + (r["at"][1] - 4) ** 2, 100, r)
        self.assertTrue(r["all"] - 3 < r["wait"] <= r["all"], r)
        kept = self.p.value("(() => { WY.keepNow(); const s = WY.save; return s.slots[s.last].home; })()")
        self.assertGreater(kept, r["all"] - 5)
        # and not again till it's drawn tight: played, or away
        r = self.p.value("(() => { const W = WY; out(); W.goHome(); const no = W.H.gather; W.D.home = 2; W.sim(3); const left = W.D.home; W.goHome(); return [no, left, W.H.gather && W.H.gather.job]; })()")
        self.assertEqual(r, [None, 0, "home"])
        r = self.p.value("(() => { const W = WY, now = Date.now.bind(Date); let on = 0; Date.now = () => now() + on; W.sim(0.6); W.D.home = 1200; on = 900 * 1000; W.sim(0.6); const a = W.D.home; on += 3600 * 1000; W.sim(0.6); Date.now = now; return [a, W.D.home]; })()")
        self.assertTrue(295 < r[0] < 301, r)
        self.assertEqual(r[1], 0)

    def test_moving_or_a_blow_breaks_it_off_and_costs_nothing(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, on = () => H.gather && H.gather.job; const got = [];
          out(); W.goHome(); W.sim(3); got.push(on()); H.inv = 0; W.hurt(1, null); got.push(on(), W.D.home); W.sim(5); got.push(W.homeFar());
          out(); W.goHome(); W.sim(3); got.push(on()); W.press("space"); W.sim(0.1); got.push(on(), W.D.home); W.sim(5); got.push(W.homeFar()); return got; })()""")
        self.assertEqual(r, ["home", None, 0, True, "home", None, 0, True])

    def test_not_from_by_the_town_nor_under_the_ground_nor_from_a_fight(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, on = () => H.gather && H.gather.job, got = [];
          out(20, 30); W.goHome(); got.push(on());
          out(); const f = W.spawn("spider", H.x + 6, H.z, 1, false, false); f.st = "chase"; W.goHome(); got.push(W.calm(), on()); W.G.foes.length = 0; W.goHome(); got.push(on()); return got; })()""")
        self.assertEqual(r, [None, False, None, "home"])
        self.p.value("WY.H.gather = null; WY.go(0); 1")
        self.p.value("WY.sim(1); 1")
        self.assertEqual(self.p.value("(() => { WY.G.foes.length = 0; WY.goHome(); WY.menu.show('pause'); return [WY.W.kind, WY.H.gather, line('#pausemenu'), document.querySelector('#pausemenu').textContent.includes('Back to Brinkstead')]; })()"), ["wild", None, None, True])

    def test_it_is_offered_beside_the_play_in_the_menu_and_on_the_map(self):
        self.ready()
        shown = "WY.AT.k.slice(0, WY.AT.n).includes('home')"
        self.assertTrue(self.p.value("out()"))
        self.until(shown)
        r = self.p.value("(() => { const A = WY.AT, i = A.k.slice(0, A.n).indexOf('home'), [w, h] = WY.E.size(), v = document.querySelector('#view').getBoundingClientRect(); return i < 0 ? null : [v.left + A.x[i] / w * v.width, v.top + A.y / h * v.height]; })()")
        self.assertTrue(r)
        self.assertEqual(self.p.value("WY.hudAt(%f, %f)" % tuple(r)), "home")
        self.assertIn("ready", self.p.value("WY.menu.show('pause'); line('#pausemenu')"))
        self.assertIn("ready", self.p.value("WY.menu.show('map'); line('#maplist')"))
        i = self.p.value("[...document.querySelectorAll('#maplist .item')].findIndex(q => q.textContent.includes('Follow the thread'))")
        self.assertEqual(self.p.value("(() => { WY.menu.focus(%d); WY.press('a'); return [WY.menu.at, WY.H.gather && WY.H.gather.job, WY.CHART.mark]; })()" % i), [None, "home", None])
        # used, it says how long; by Brinkstead there's nothing to say
        self.p.value("WY.H.gather = null; WY.D.home = 700; 1")
        self.until("!" + shown)
        self.assertEqual(self.p.value("WY.menu.show('pause'); line('#pausemenu')"), "Follow the thread homein 12 minutes (off)")
        self.assertEqual(self.p.value("(() => { [...document.querySelectorAll('#pausemenu .item')].find(q => q.textContent.includes('Follow')).click(); return [WY.menu.at, WY.H.gather]; })()"), ["pause", None])
        self.assertEqual(self.p.value("(() => { WY.menu.hide(); WY.D.home = 0; out(10, 20); WY.menu.show('pause'); const a = line('#pausemenu'); WY.menu.show('map'); const b = line('#maplist'); WY.menu.hide(); return [a, b]; })()"), [None, None])
        time.sleep(0.3)
        self.assertFalse(self.p.value(shown))

    def test_an_old_save_has_the_thread_ready(self):
        self.ready()
        self.assertEqual(self.p.value("(() => { const s = WY.save, d = s.slots[s.last]; delete d.home; WY.play(s.last); return WY.D.home; })()"), 0)

    # ---- the great landmarks
    def test_each_region_has_its_landmark_clear_of_everything_else_and_can_be_walked_to(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, L = W.W.feats.filter(q => q.kind === "great"), out = []; for (const q of L) { const near = Math.min(...W.W.feats.filter(f => f !== q).map(f => Math.hypot(f.x - q.x, f.z - q.z))); W.goto(q.x, q.z + 14); W.sim(0.2); W.G.foes.length = 0; W.GO.way.length = 0; W.pointGo ? 0 : 0; W.H.hp = W.S.hpMax; const n = W.nodeAt(q); for (let i = 0; i < 200 && Math.hypot(W.H.x - q.x, W.H.z - q.z) > 2.2; i++) { W.G.foes.length = 0; if (i % 40 === 0) W.farTo(q.x, q.z, q.label); W.sim(0.1); } out.push([q.reg === W.W.region(q.x, q.z), near > 30, Math.hypot(W.H.x - q.x, W.H.z - q.z) < 5]); } return out; })()""".replace("W.pointGo ? 0 : 0; ", "").replace("const n = W.nodeAt(q); ", ""))
        self.assertEqual(r, [[True, True, True]] * 5)

    def test_nothing_that_was_there_has_moved_for_them(self):
        """the wells, the gates and the Thornhollow where they were before there were landmarks: the walk to them, and what's round them, is known"""
        self.ready()
        r = self.p.value("WY.W.feats.filter(q => q.kind === 'well' || q.kind === 'portal' || q.kind === 'hollow').map(q => [q.kind + q.id, Math.round(q.x), Math.round(q.z)])")
        self.assertEqual(r, WAS)

    def test_the_first_time_there_pays_and_a_rest_there_waits_ten_minutes(self):
        """the wait is the delver's own, runs wherever they are, and is saved with them"""
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, H = W.H, q = W.W.feats.find(f => f.kind === "great" && f.id === 3), at = [], rest = () => { H.hp = 5; H.buff = {}; W.interact(q); return [D.coin, H.hp === W.S.hpMax, H.buff.haste || 0]; }; W.goto(q.x, q.z + 1); W.sim(0.1); W.G.foes.length = 0; D.coin = 0;
          at.push(rest(), rest()); W.keepNow(); const kept = W.save.slots[W.save.last].great[3]; at.push(kept > D.time + 590 && kept <= D.time + 601); D.time += 601; at.push(rest()); D.great = {}; D.coin = 0; at.push(rest()); D.great = { 3: 1 }; at.push(rest()); return at; })()""")
        self.assertEqual(r, [[196, True, 60], [196, False, 0], True, [196, True, 60], [196, True, 60], [196, True, 60]])

    def test_whoever_is_behind_a_landmark_or_a_tower_is_seen_through_it(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, q = W.W.feats.find(f => f.kind === "great" && f.id === 5), p = W.W.places.find(f => f.v === 0), at = (x, z) => { W.H.x = x; W.H.z = z; return W.hidden(); }; W.W.nodes.length = 0; W.hold(true); W.cam(0, 0); return [at(q.x + 9, q.z - 12), at(q.x + 9, q.z), at(q.x, q.z - 12), at(p.x, p.z - 5), at(p.x, p.z + 5)]; })()""")
        self.assertEqual(r, [True, False, False, True, False])

    # ---- the small places
    def test_six_small_places_to_a_region_apart_from_one_another_and_from_the_camps(self):
        self.ready()
        r = self.p.value("""(() => { const w = WY.W, P = w.places, gap = (p, L) => Math.min(...L.filter(q => q !== p).map(q => Math.hypot(q.x - p.x, q.z - p.z)));
          return [P.length, new Set(P.map(p => p.id)).size, [1, 2, 3, 4, 5].every(k => P.filter(p => p.land === k && w.region(p.x, p.z) === k).length === 6), P.every(p => gap(p, P) >= 30 && gap(p, w.feats) >= 30), new Set(WY.PLACES.flat().filter(Boolean)).size]; })()""")
        self.assertEqual(r, [30, 30, True, True, 30])

    def test_a_small_place_is_found_once_and_all_six_pay_more(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, P = W.W.places.filter(p => p.land === 1), at = [], go = p => { W.goto(p.x + 5, p.z + 5); W.sim(0.05); W.G.foes.length = 0; }; W.hold(true); D.coin = 0; D.found = 0; go(P[0]); at.push(D.coin, W.foundIn(1)); go(P[0]); at.push(D.coin); for (const p of P.slice(1)) go(p); at.push(D.coin, W.foundIn(1), W.foundIn(2));
          W.keepNow(); at.push(W.save.slots[W.save.last].found); return at; })()""")
        self.assertEqual(r, [22, 1, 22, 220, 6, 0, 63])

    def test_the_title_and_the_demo_find_nothing(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, p = W.W.places[0]; W.hold(true); D.coin = 0; D.found = 0; W.E.demo = true; W.goto(p.x + 5, p.z + 5); W.sim(0.05); const a = [D.coin, D.found]; W.E.demo = false; W.G.foes.length = 0; W.sim(0.05); return [...a, D.found]; })()""")
        self.assertEqual(r, [0, 0, 1])

    def test_a_landmark_and_a_small_place_are_light_to_draw(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, n = f => { const m = new W.Mesh(64), g = new W.Mesh(64); f(m, g); return Math.round((m.n + g.n) / 3); }; return [[1, 2, 3, 4, 5].map(k => n((m, g) => W.greatMesh(m, g, 0, 0, 0, k, 1))), W.W.places.map(p => n((m, g) => W.placeMesh(m, g, p, 0)))]; })()""")
        self.assertLessEqual(max(r[0]), 2600, r)
        self.assertLessEqual(max(r[1]), 1100, r)

    def test_nothing_is_sown_on_a_landmark_or_a_small_place(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, bad = []; for (const p of [...W.W.places, ...W.W.feats.filter(q => q.kind === "great")]) { W.goto(p.x + 3, p.z + 8); W.sim(0.2); W.G.foes.length = 0; const d = p.kind === "great" ? 19 : 6.5, z = p.kind === "great" ? p.z - 6 : p.z; for (const n of W.W.nodes) if ((n.kind === "tree" || n.kind === "ore") && Math.hypot(n.x - p.x, n.z - z) < d) bad.push([p.kind, p.id, n.kind]); } return bad; })()""")
        self.assertEqual(r, [])

    # ---- the map, uncovered as they walk
    def test_the_map_uncovers_as_they_walk_and_is_kept(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, S = W.SEEN, sum = () => S.on.reduce((a, b) => a + b, 0), q = W.W.feats.find(f => f.kind === "great" && f.id === 4), listed = () => { W.menu.show("map"); const y = W.CHART.list.some(e => e.name === W.GREATS[4].name); W.menu.hide(); return y; }; W.seenOpen();
          const at = [W.hasSeen(0, 0), W.hasSeen(q.x, q.z), listed()], a = sum(); out(q.x, q.z); W.sim(0.1); at.push(sum() > a, W.hasSeen(q.x, q.z), listed(), W.D.land.length); const kept = [...S.on].join(""); W.keepNow(); S.of = null; W.seenOpen(); at.push([...S.on].join("") === kept); return at; })()""")
        self.assertEqual(r, [True, False, False, True, True, True, 113, True])

    def test_a_delver_from_before_has_seen_what_they_had_got_to(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, f = k => W.W.feats.find(q => q.kind === "portal" && q.id === k); delete W.D.land; W.D.gates = [0]; W.D.wells = { 6: 2 }; W.D.well = 0; W.interact(Object.assign(f(2), { on: true })); W.menu.hide(); delete W.D.land; W.SEEN.of = null; W.seenOpen(); const a = f(2), b = f(4), c = W.W.feats.find(q => q.kind === "well" && q.id === 6); return [W.D.gates, W.hasSeen(a.x, a.z), W.hasSeen(a.x / 2, a.z / 2), W.hasSeen(b.x, b.z), W.hasSeen(c.x, c.z)]; })()""")
        self.assertEqual(r, [[0, 2], True, True, False, True])

    def test_unseen_country_is_paper(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, c = document.getElementById("mapc"), at = () => { W.menu.show("map"); W.mapDraw(); const g = c.getContext("2d"), n = c.width, half = W.W.size * 0.46, X = x => Math.round((x + half) / (half * 2) * n), p = (x, z) => { const d = g.getImageData(X(x) - 20, X(z) - 20, 40, 40).data, s = new Set(); for (let i = 0; i < d.length; i += 16) s.add(d[i] >> 3); return s.size; }; const r = [p(-60, -60), p(215, 215)]; W.menu.hide(); return r; }; W.seenOpen(); const a = at(); W.SEEN.on.fill(1); W.SEEN.made++; const b = at(); return [a, b]; })()""")
        self.assertLessEqual(r[0][1], 3, r)
        self.assertGreater(r[1][1], r[0][1], r)

    # ---- the far country
    def strong(self):
        """the fullest look, as on a strong computer (a machine with no graphics chip is told it's one), the far country all made"""
        self.ready(full=8)
        self.p.value("WY.E.probe.family = 'desktop'; WY.E.gov.lock = true; WY.optionChanged('deep'); WY.hold(true); 1")
        self.p.value("""window.made = () => { const F = WY.FARC; for (let i = 0; i < 4000; i++) { WY.farMake(60); if (F.w && !F.todo.length && !F.it) break; } return [F.map.size, F.todo.length, !!F.it]; }; 1""")
        self.assertTrue(self.p.value("WY.farOn()"))
        self.assertEqual(self.p.value("made()"), [676, 0, False])

    def test_the_land_goes_on_to_the_horizon_and_no_chunk_is_drawn_twice(self):
        self.strong()
        r = self.p.value("""(() => { const W = WY, g3 = W.E.g3, still = g3.still, far = new Map([...W.FARC.map].filter(q => q[1]).map(q => [q[1], q[0]])), out = []; W.view("orbit");
          for (const [x, z] of [[0, 30], [140, 60], [-60, -200]]) { W.goto(x, z); W.sim(0.2); W.G.foes.length = 0; W.growGrass(); W.cam(1, 0.5); for (let i = 0; i < 40; i++) W.updateCam(1 / 30); const seen = []; g3.still = function (h) { if (far.has(h)) seen.push(far.get(h)); return still.call(this, h); }; W.drawNow(); g3.still = still;
            out.push([seen.length, seen.filter(k => { const c = W.stream().map.get(k); return c && c.h; }).length]); } return out; })()""")
        for far, twice in r:
            self.assertGreater(far, 20, r)
            self.assertEqual(twice, 0, r)

    def test_the_same_trees_stand_there_when_you_come_to_them(self):
        self.strong()
        r = self.p.value("""(() => { const W = WY, k = q => q.x.toFixed(2) + "," + q.z.toFixed(2) + "," + q.tree + "," + q.seed; let same = 0, all = 0, far = 0;
          for (const [x, z] of [[-165, 135], [165, 75], [-195, -105], [75, -225], [15, 255]]) { const ix = Math.floor(x / 30), iz = Math.floor(z / 30), was = W.farSown(ix, iz).trees.map(k); W.goto(x, z); W.sim(0.1); W.growGrass(); const c = W.stream().at(x, z), now = new Set(c.data.nodes.filter(q => q.kind === "tree").map(k)); far += was.length; all += now.size; same += was.filter(q => now.has(q)).length; }
          return [same, all, far]; })()""")
        self.assertGreater(r[1], 15, r)
        self.assertEqual(r, [r[0]] * 3)

    def test_it_is_given_back_when_it_is_not_wanted(self):
        self.strong()
        r = self.p.value("""(() => { const W = WY, g3 = W.E.g3, free = g3.free; let gone = 0; g3.free = function (h) { gone++; return free.call(this, h); }; const had = [...W.FARC.map.values()].filter(Boolean).length;
          W.opts.sight = 0; W.optionChanged("sight"); W.sim(0.1); const near = [W.farOn(), W.FARC.map.size, gone >= had]; g3.free = free; W.opts.sight = 1; W.optionChanged("sight"); made(); return [near, W.FARC.map.size]; })()""")
        self.assertEqual(r, [[False, 0, True], 676])
        # under the ground it's kept for the way back, and not drawn
        self.assertEqual(self.p.value("(() => { WY.go(0); WY.sim(1); WY.FARC.drawn = -1; WY.drawNow(); return [WY.W.kind, WY.farOn(), WY.FARC.drawn, WY.FARC.map.size]; })()"), ["wild", False, -1, 676])

    def test_a_plain_picture_has_none_of_it(self):
        self.ready(full=3)
        self.assertEqual(self.p.value("(() => { WY.sim(1); WY.drawNow(); return [WY.E.mode, WY.farOn(), WY.FARC.map.size, WY.FARC.todo.length]; })()"), ["gl", False, 0, 0])


if __name__ == "__main__":
    unittest.main()
