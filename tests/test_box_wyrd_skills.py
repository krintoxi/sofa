"""Kharrow's skill bar, its newer abilities, and attacking that goes on by itself, in a real browser.

1.1.145. Until then a weapon had two abilities on two small buttons, and nothing struck unless a button was pressed.
1.1.146 gives the blade, the bow and the staff their third and their great one."""
import unittest

from tests import test_box_wyrd_menus as menus
from tests.test_box_speed import chrome

# a fight set out by hand (menus' own), the delver with an axe at level 12, everything ready
AXE = """window.axe = (lvl, kind) => { const W = window.WY; W.level(lvl || 12); W.D.gear.weapon = W.makeItem("weapon", 2, lvl || 12, 2, kind || "axe"); W.recalc(); W.S.crit = 0; W.G.shots.length = 0; const H = W.H; H.focus = 100; for (let i = 0; i < 4; i++) H.cds[i] = 0; H.act = null; H.want = ""; H.auto = false; H.keep = null; H.still = 0; H.dead = false; H.hp = W.S.hpMax; return H; };
  window.line = (n, gap) => { fight(n, 3); const W = window.WY, H = W.H; W.G.foes.forEach((f, i) => { f.x = H.x; f.z = H.z - 2 - i * (gap || 1.8); f.root = f.stun = 9; f.cd = 9; }); H.yaw = Math.PI; return W.G.foes.length; };
  /* foes set at places before the delver ([across, out], out being the way they face), held still; and what each has lost since, in blows */
  window.wield = (kind, at) => { const W = WY, H = axe(12, kind); for (const q of W.FXA) q.on = false; for (const q of W.MOTHS) q.on = false; H.cdB = 0; H.inv = 0; H.last = null; fight(at.length, 3); W.G.foes.forEach((f, i) => { f.x = H.x + at[i][0]; f.z = H.z - at[i][1]; f.root = f.stun = 0; f.slow = 0; f.st = "chase"; f.stun = 9; f.cd = 9; f.kx = f.kz = 0; f.hp = f.hpMax = 9999; f.poise = f.poiseMax = 9999; f.reel = 0; f.armour = 0; }); H.yaw = Math.PI; return H; };
  window.lost = () => WY.G.foes.map(f => +((9999 - f.hp) / WY.S.dmg).toFixed(2)); 1"""


@unittest.skipUnless(chrome(), "needs Chrome")
class WyrdSkills(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    open, until, floor, KEYS, FIGHT = menus.WyrdMenus.open, menus.WyrdMenus.until, menus.WyrdMenus.floor, menus.WyrdMenus.KEYS, menus.WyrdMenus.FIGHT

    def blows(self, lost, want, r):
        """what each foe has lost, in blows: any blow varies by a tenth either way"""
        self.assertEqual(len(lost), len(want), r)
        for v, w in zip(lost, want):
            self.assertAlmostEqual(v, w, delta=w * 0.13, msg=r)

    def ready(self, floor=7):
        self.open("tv")
        self.p.value(self.KEYS)
        self.floor(floor)
        self.p.value(AXE)
        self.p.value("openFloor()")

    def test_what_is_on_the_bar_comes_with_the_level(self):
        self.open("tv")
        self.p.value(self.KEYS)
        self.p.value(AXE)
        for kind in ("axe", "blade", "bow", "staff"):
            self.assertEqual(self.p.value("[1, 3, 8].map(l => { axe(l, '%s'); return [0, 1, 2, 3].filter(i => WY.artIn(i) && WY.artIn(i).pic && WY.artIn(i).name).length; })" % kind), [2, 3, 4], kind)
        for level, want in ((1, 2), (2, 2), (3, 3), (7, 3), (8, 4), (50, 4)):
            self.assertEqual(self.p.value("(() => { axe(%d); return [0, 1, 2, 3].filter(i => WY.artIn(i)).length; })()" % level), want, level)
        # not learned: its key does nothing, and costs nothing
        self.assertEqual(self.p.value("(() => { const H = axe(3); tap('4'); WY.sim(0.1); return [H.act, H.focus]; })()"), [None, 100])
        # every weapon has its first two, by the names the save, the poses and the tests know them by
        self.assertEqual(self.p.value("Object.values(WY.ABIL).filter(a => a.slot < 2).map(a => a.id).sort()"), ["Blink", "Cleave", "Frost Ring", "Lunge", "Snare", "Volley", "Warcry", "Whirl"])

    def test_a_row_of_stones_strikes_everyone_in_line_once(self):
        self.ready()
        r = self.p.value("""(() => { const H = axe(); line(5); const fs = WY.G.foes.slice(); fs[4].x += 6; const hp = fs.map(f => f.hp); tap("3"); const act = H.act, focus = H.focus; let when = 0;
          for (let i = 0; i < 60; i++) { WY.sim(1 / 60); if (!when && fs[0].hp < hp[0]) when = (i + 1) / 60; } const once = fs.map((f, i) => (hp[i] - f.hp) / WY.S.dmg); WY.sim(1.5);
          return { act, focus, when, once, after: fs.map((f, i) => (hp[i] - f.hp) / WY.S.dmg), cd: H.cds[2], fx: WY.FXA.filter(q => q.on).length }; })()""")
        self.assertEqual((r["act"], r["focus"]), ("Teeth", 65))
        self.assertAlmostEqual(r["when"], 0.32, delta=0.05)
        for k in range(4):
            self.assertTrue(1.7 < r["once"][k] < 4, r)
        self.assertEqual(r["once"][4], 0, r)                                  # one stood to the side
        self.assertEqual(r["once"], r["after"], r)
        self.assertTrue(5 < r["cd"] < 7, r)
        self.assertEqual(r["fx"], 0)                                          # and what it looked like is gone

    def test_the_great_one_falls_hardest_at_its_middle(self):
        self.ready()
        r = self.p.value("""(() => { const H = axe(); fight(3, 3); const [a, b, c] = WY.G.foes; [[0, -2.5], [2.5, -4], [0, -12]].forEach((p, i) => { const f = WY.G.foes[i]; f.x = H.x + p[0]; f.z = H.z + p[1]; f.root = f.stun = 9; f.cd = 9; }); H.yaw = Math.PI; a.reel = 3;
          tap("4"); WY.sim(0.7); const early = a.hp; WY.sim(0.4); return { early, mid: (9999 - a.hp) / WY.S.dmg, side: (9999 - b.hp) / WY.S.dmg, far: c.hp, act: H.act }; })()""")
        self.assertEqual((r["early"], r["far"], r["act"]), (9999, 9999, "Sun"))
        self.assertTrue(4.4 < r["mid"] < 5.6, r)                              # (never a sure blow, nor more on a foe that's reeling)
        self.assertTrue(2.6 < r["side"] < 3.4, r)

    def test_nine_strings_cut_and_hold_those_before_you(self):
        self.ready()
        r = self.p.value("""(() => { const H = wield("blade", [[0, 2], [2, 4], [-3, 3.5], [0, -2.5], [0, 8]]); const x = WY.G.foes.map(f => f.x); tap("3"); const act = H.act; WY.sim(0.3); const early = lost(); WY.sim(0.12); const root = WY.G.foes.map(f => f.root > 0.9); WY.sim(1); return { act, early, lost: lost(), root, back: H.castF }; })()""")
        self.assertEqual((r["act"], r["early"]), ("Strings", [0] * 5), r)
        for k in range(3):
            self.assertTrue(1.9 < r["lost"][k] < 2.5, r)
        self.assertEqual((r["lost"][3:], r["root"]), ([0, 0], [True, True, True, False, False]), r)   # (one behind, one too far)
        self.assertLessEqual(r["back"], 15, r)                                 # (of its focus, 15 at most comes back)

    def test_the_last_shear_cuts_deepest_down_its_middle(self):
        self.ready()
        r = self.p.value("""(() => { const H = wield("blade", [[0, 3], [0.4, 9], [4, 7], [0, -3], [-9, 3]]); WY.G.foes[0].reel = 5; tap("4"); const act = H.act; WY.sim(0.75); const early = lost(); WY.sim(0.5); return { act, early, lost: lost() }; })()""")
        self.assertEqual((r["act"], r["early"]), ("Shear", [0] * 5), r)
        for k, want in ((0, 5), (1, 5), (2, 3)):
            self.assertAlmostEqual(r["lost"][k], want, delta=want * 0.13, msg=r)   # (nor any more on one that's reeling)
        self.assertEqual(r["lost"][3:], [0, 0], r)

    def test_thistledown_leaps_back_and_slows_what_chased(self):
        self.ready()
        r = self.p.value("""(() => { const H = wield("bow", [[0, 1.5], [0, 7]]), z = H.z; tap("3"); const act = H.act, safe = H.inv > 0.25; WY.sim(0.15); const early = lost(); WY.sim(0.5); return { act, safe, early, back: H.z - z, lost: lost(), slow: WY.G.foes.map(f => f.slow > 2), yaw: Math.cos(H.yaw) }; })()""")
        self.assertEqual((r["act"], r["safe"], r["early"], r["slow"]), ("Thistle", True, [0, 0], [True, False]), r)
        self.assertTrue(3.8 < r["back"] < 5.6, r)
        self.assertTrue(1 < r["lost"][0] < 1.4 and r["lost"][1] == 0, r)
        self.assertLess(r["yaw"], -0.9, r)                                     # (eyes still on what it leapt from)
        # it can't be given up for its focus or a short wait: a dodge in the middle of it leaves the whole of its cooldown
        r = self.p.value("""(() => { const H = wield("bow", [[0, 1.5]]); tap("3"); WY.sim(0.1); H.cdB = 0; WY.dodge(); const a = H.act; WY.sim(0.3); H.cdB = 0; WY.dodge(); WY.sim(0.2); return [a, H.cds[2] > 8, lost()[0] > 1]; })()""")
        self.assertEqual(r, ["Thistle", True, True])
        # and by a TV's remote, where Down picks it, it's away from the foe and not the way the arrow points
        self.assertTrue(self.p.value("""(() => { WY.HAND.other = false; WY.HAND.remote = true; const H = wield("bow", [[0, -1.5]]); H.yaw = 0; const z = H.z; tap("MediaPlayPause"); tap("ArrowDown"); const a = H.act; WY.sim(0.6); WY.HAND.remote = false; return a === "Thistle" && H.z < z - 3.5; })()"""))

    def test_loomfall_comes_down_on_the_crowd_and_stays_put(self):
        self.ready()
        r = self.p.value("""(() => { const H = wield("bow", [[1, 9.5], [-1.5, 10.5], [2, 11], [0, 2.5]]); tap("4"); const act = H.act; WY.sim(0.3); const f = WY.G.foes[2]; f.x += 9; WY.sim(0.35); const early = lost(); WY.sim(0.4); return { act, early, lost: lost() }; })()""")
        self.assertEqual((r["act"], r["early"]), ("Loomfall", [0] * 4), r)
        self.blows(sorted(r["lost"]), [0, 0, 3, 5], r)
        self.assertEqual(r["lost"][2:], [0, 0], r)                             # (one that ran out from under it, one too near)

    def test_the_sea_draws_them_in(self):
        self.ready()
        r = self.p.value("""(() => { const H = wield("staff", [[0, 6], [5, 0], [0, 1.6], [0, 11]]); const d = () => WY.G.foes.map(f => Math.hypot(f.x - H.x, f.z - H.z)); const was = d(); tap("4"); const act = H.act; WY.sim(0.8); const early = lost(); WY.sim(0.9); return { act, early, lost: lost(), was, now: d(), slow: WY.G.foes.map(f => f.slow > 1) }; })()""")
        self.assertEqual((r["act"], r["early"]), ("Sea", [0] * 4), r)
        self.blows(r["lost"], [3, 3, 5, 0], r)
        for k in (0, 1):
            self.assertAlmostEqual(r["was"][k] - r["now"][k], 2.5, delta=0.7, msg=r)
        self.assertGreater(r["now"][2], 1, r)                                  # (never through the middle)
        self.assertEqual(r["slow"], [True, True, True, False], r)

    def test_moths_fly_at_what_comes_for_you(self):
        self.ready()
        r = self.p.value("""(() => { const H = wield("staff", [[0, 4], [3, 3], [-3, 3]]); WY.G.foes[1].st = "sleep"; WY.G.foes[2].st = "idle"; WY.G.foes[2].stun = 99; tap("3"); const act = H.act; for (let i = 0; i < 36; i++) { WY.G.foes[1].st = "sleep"; WY.sim(1 / 60); } const five = WY.MOTHS.filter(m => m.on).length; H.act = null; let still = 0, gave = 0; for (let i = 0; i < 300; i++) { WY.G.foes[1].st = "sleep"; H.focus = 50; WY.sim(1 / 60); gave = Math.max(gave, H.focus - 50); if (H.stop > 0) still++; } return { act, five, gave, lost: lost(), left: WY.MOTHS.filter(m => m.on).length, still }; })()""")
        self.assertEqual((r["act"], r["five"], r["left"], r["still"]), ("Moths", 5, 0, 0), r)
        self.assertAlmostEqual(r["lost"][0], 3, delta=0.45, msg=r)
        self.assertEqual(r["lost"][1:], [0, 0], r)                             # (asleep, or going about its business: let be)
        self.assertLess(r["gave"], 0.5, r)                                     # (a moth's hit gives no focus back)
        # with a menu open nothing goes on: neither they nor a thistle strike what stands still behind it
        self.assertEqual(self.p.value("(() => { const H = wield('staff', [[0, 4]]); tap('3'); WY.sim(0.4); WY.press('start'); const at = WY.menu.at, a = lost()[0], age = WY.MOTHS[0].age; WY.sim(4); const b = lost()[0], same = WY.MOTHS[0].age === age; WY.press('start'); WY.sim(3); return [!!at, a, b, same, lost()[0] > 2]; })()"), [True, 0, 0, True, True])
        self.assertEqual(self.p.value("(() => { const H = wield('bow', [[0, 1.5]]); tap('3'); WY.sim(0.1); WY.press('start'); WY.sim(1); const a = lost()[0]; WY.press('start'); WY.sim(0.4); return [a, lost()[0] > 1]; })()"), [0, True])
        # none near: they go out by themselves. Another weapon in hand, or another place: they're gone
        self.assertEqual(self.p.value("(() => { const H = wield('staff', [[0, 40]]); tap('3'); WY.sim(5); const a = WY.MOTHS.filter(m => m.on).length; WY.sim(4.5); return [a, WY.MOTHS.filter(m => m.on).length]; })()"), [5, 0])
        self.assertEqual(self.p.value("(() => { const H = wield('staff', [[0, 40]]); tap('3'); WY.sim(1); axe(12, 'bow'); WY.sim(0.1); return WY.MOTHS.filter(m => m.on).length; })()"), 0)
        self.p.value("(() => { const H = wield('staff', [[0, 40]]); tap('3'); WY.sim(1); WY.toWorld('town', 0); return 1; })()")
        self.until("WY.W.kind === 'town'")
        self.assertEqual(self.p.value("WY.MOTHS.filter(m => m.on).length"), 0)

    def test_powers_stand_through_all_of_them(self):
        """in a lair: none of the newer abilities moves, slows, holds or stuns a power, and the moths fly only at whom the
        delver's own hand struck last"""
        self.open("tv")
        self.p.value(self.KEYS)
        self.p.value("WY.go(2); 1")
        self.until("WY.W.kind === 'lair' && WY.G.boss")
        self.p.value(self.FIGHT)
        self.p.value(AXE)
        self.p.value("""window.power = (kind, gap) => { const W = WY, H = axe(12, kind), f = W.G.boss; W.G.foes.length = 0; W.G.foes.push(f); f.st = "idle"; f.t = 999; f.hp = f.hpMax = 1e6; f.poise = f.poiseMax = 1e6; f.reel = 0; f.slow = f.root = f.stun = f.kx = f.kz = 0; H.x = f.x; H.z = f.z + f.r + gap; H.yaw = Math.PI; H.last = null; return f; }; 1""")
        for kind, key, gap in (("axe", "3", 2), ("axe", "4", 2), ("blade", "3", 2), ("blade", "4", 2), ("bow", "3", 0.6), ("bow", "4", 6), ("staff", "4", 4)):
            r = self.p.value("(() => { const f = power('%s', %s); tap('%s'); const act = WY.H.act; let held = 0, hung = 0; for (let i = 0; i < 100; i++) { WY.sim(1 / 60); f.t = 999; WY.H.inv = 1; held = Math.max(held, f.slow, f.root, f.stun, f.reel, Math.abs(f.kx), Math.abs(f.kz)); if (f.stop > 0) hung++; } return [act, f.hp < 1e6, held, hung <= 8]; })()" % (kind, gap, key))
            self.assertTrue(r[0])
            self.assertEqual(r[1:], [True, 0, True], (kind, key, r))
        # one in the middle of its move goes through with it: at most a tenth of a second later than if nothing had struck it
        self.p.value("""window.moveTime = (kind, key) => { const f = power(kind, 3), H = WY.H; f.step = 0; f.t = 0; WY.sim(1 / 60); const began = f.st; if (key) WY.press(key); let n = 0; while (f.st === "move" && n < 600) { WY.sim(1 / 60); H.inv = 1; H.hp = WY.S.hpMax; n++; } return [began, n, f.step]; }; 1""")
        for kind, key in (("axe", "s4"), ("blade", "s3"), ("blade", "s4"), ("bow", "s4"), ("staff", "s4")):
            bare, struck = self.p.value("[moveTime('%s', ''), moveTime('%s', '%s')]" % (kind, kind, key))
            self.assertEqual((bare[0], struck[0], bare[2]), ("move", "move", struck[2]), (kind, key))
            self.assertLessEqual(struck[1] - bare[1], 8, (kind, key, bare, struck))
        # the moths: not at a power nobody has struck, nor at what it calls; then, a blow landed by hand, at that one alone
        r = self.p.value("""(() => { const f = power("staff", 4), W = WY, H = W.H, add = Object.assign({}, f, { boss: false, elite: false, st: "chase", stun: 99, cd: 99, x: H.x + 3, z: H.z, home: [H.x + 3, H.z], r: 0.6, hp: 1e6, hpMax: 1e6 }); W.G.foes.push(add);
          const go = sec => { for (let i = 0; i < sec * 60; i++) { W.sim(1 / 60); f.t = 999; add.stun = 99; H.inv = 1; H.focus = Math.max(H.focus, 50); } }, cast = () => { H.act = null; H.cds.fill(0); tap("3"); };
          cast(); go(3.5); const none = [f.hp, add.hp]; go(6); H.act = null; H.yaw = Math.PI; W.startAttack(); go(1); const hand = f.hp, near = add.hp; f.poise = 0.1; f.poiseT = 9; cast(); go(3.4); const after = [hand - f.hp, near - add.hp, f.reel]; go(6); const h2 = f.hp; cast(); go(3.5); return { none, hand, after, stale: h2 - f.hp }; })()""")
        self.assertEqual(r["none"], [1e6, 1e6], r)
        self.assertLess(r["hand"], 1e6, r)
        self.assertGreater(r["after"][0], 0, r)
        self.assertEqual(r["after"][1:], [0, 0], r)                            # (not at what stands beside it; and no moth breaks it)
        self.assertEqual(r["stale"], 0, r)                                     # (a hand that has left off long since leads them nowhere)

    def test_a_dodge_gives_it_up(self):
        self.ready()
        r = self.p.value("""(() => { const H = axe(); line(2); tap("4"); WY.sim(0.4); const on = WY.FXA.filter(q => q.on).length, had = H.focus; tap(" "); const act = H.act, spent = had < 50 && H.focus === had, off = WY.FXA.filter(q => q.on).length; WY.sim(1.5); return [on, act, off, WY.G.foes.every(f => f.hp === 9999), spent, H.cds[3] > 3 && H.cds[3] < 6]; })()""")
        self.assertEqual(r, [1, "roll", 0, True, True, True])
        # once it has struck, it's a blow like any other
        self.assertEqual(self.p.value("(() => { const H = axe(); line(2); tap('4'); WY.sim(1.1); tap(' '); WY.sim(0.1); return [H.act, WY.FXA.filter(q => q.on).length]; })()"), ["roll", 1])

    AUTO = """window.auto = (how) => { WY.opts.auto = how; const H = axe(); line(1); const f = WY.G.foes[0]; f.z = H.z - 2; H.hits = 0; return H; };
      window.swings = (sec) => { let n = 0, was = -1; const H = WY.H; for (let i = 0; i < sec * 60; i++) { WY.sim(1 / 60); H.hp = WY.S.hpMax; for (const f of WY.G.foes) { f.stun = f.root = 9; f.kx = f.kz = 0; }   /* (not knocked away) */ if (H.act === "atk" && H.at < was || H.act === "atk" && was < 0) n++; was = H.act === "atk" ? H.at : -1; } return n; }; 1"""

    def test_attacking_three_ways(self):
        self.ready()
        self.p.value(self.AUTO)
        self.assertEqual(self.p.value("(() => { auto(0); tap('j'); return swings(3); })()"), 1)
        self.assertEqual(self.p.value("(() => { auto(1); return swings(2); })()"), 0)              # nothing until you begin
        self.assertGreaterEqual(self.p.value("(() => { auto(1); tap('j'); return swings(3); })()"), 4)
        self.assertGreaterEqual(self.p.value("(() => { auto(2); return swings(3); })()"), 3)
        # one asleep or going about its business is left alone
        self.assertEqual(self.p.value("(() => { auto(2); WY.G.foes[0].st = 'sleep'; return swings(2); })()"), 0)
        # feet win; and an ability asked for in the middle of one of its blows comes at once
        self.assertEqual(self.p.value("(() => { const H = auto(1); tap('j'); swings(1); K('s', 1); const n = swings(1.2); K('s', 0); return n <= 1; })()"), True)
        self.assertEqual(self.p.value("(() => { const H = auto(2); for (let i = 0; i < 90 && !(H.act === 'atk' && H.at > 0.1 && !H.hit); i++) WY.sim(1 / 60); tap('3'); return H.act; })()"), "Teeth")
        # a finishing blow is the hand's, but at "By itself"
        self.assertEqual(self.p.value("""[1, 2].map(how => { const H = auto(how); tap('j'); WY.sim(0.1); WY.G.foes[0].reel = 9; let done = false; for (let i = 0; i < 150; i++) { WY.sim(1 / 60); WY.G.foes[0].reel = 9; if (H.act === "finish") done = true; } return done; })"""), [False, True])
        self.assertEqual(self.p.value("WY.opts.auto = 0"), 0)

    def test_a_power_is_fought_by_hand(self):
        self.open("tv")
        self.p.value(self.KEYS)
        self.p.value("WY.go(2); 1")
        self.until("WY.W.kind === 'lair' && WY.G.boss")
        self.p.value(self.FIGHT)
        self.p.value(AXE)
        self.p.value(self.AUTO)
        stand = "const f = WY.G.boss; WY.G.foes.length = 0; WY.G.foes.push(f); f.st = 'idle'; f.t = 999; f.hp = f.hpMax = 99999; f.poise = f.poiseMax = 9999; H.x = f.x; H.z = f.z + f.r + 2; H.yaw = Math.PI; H.auto = false; H.keep = null; H.act = null;"
        # by itself it never begins one
        self.assertEqual(self.p.value("(() => { const H = axe(); WY.opts.auto = 2; %s let n = 0; for (let i = 0; i < 180; i++) { WY.sim(1 / 60); f.t = 999; if (H.act === 'atk') n++; } return n; })()" % stand), 0)
        # begun by a press it stays on it, but a dodge ends it, a power that's reeling isn't finished, and it doesn't step after one that moves off
        r = self.p.value("""(() => { const H = axe(); WY.opts.auto = 2; %s tap("j"); let n = 0, fin = 0; for (let i = 0; i < 150; i++) { WY.sim(1 / 60); f.t = 999; f.reel = 9; H.inv = 1; if (H.act === "atk" && H.hit) n++; if (H.act === "finish") fin++; }
          const x = H.x, z = H.z; f.z -= 1.2; for (let i = 0; i < 60; i++) { WY.sim(1 / 60); f.t = 999; H.inv = 1; } const moved = Math.hypot(H.x - x, H.z - z); H.cdB = 0; H.act = null; WY.dodge(); WY.sim(0.6); f.z = H.z - f.r - 2; let after = 0; for (let i = 0; i < 120; i++) { WY.sim(1 / 60); f.t = 999; if (H.act === "atk") after++; } return { n, fin, moved, after }; })()""" % stand)
        self.assertGreater(r["n"], 10, r)
        self.assertEqual((r["fin"], r["after"]), (0, 0), r)
        self.assertLess(r["moved"], 0.2, r)
        self.p.value("WY.opts.auto = 0")

    def test_an_old_save_opens_with_its_abilities(self):
        self.open("tv")
        self.p.value("""(() => { WY.opts.auto = 1; WY.sim(0.1); WY.keepNow(); const j = JSON.parse(localStorage.getItem("wyrd")); for (const k of ["auto", "work", "junk"]) delete j.opts[k]; delete j.writes; localStorage.setItem("wyrd", JSON.stringify(j)); return 1; })()""")
        self.open("tv")
        self.assertEqual(self.p.value("[WY.opts.auto, WY.opts.work, WY.opts.junk]"), [1, 1, 0])
        # and the bar's keys are for the fight: in a menu they choose, salvage and let go of nothing
        self.p.value(self.KEYS)
        self.assertEqual(self.p.value("(() => { WY.menu.show('pause'); tap('1'); tap('4'); return WY.menu.at; })()"), "pause")

    def test_a_tvs_remote_fights(self):
        """arrows, OK, Back and Play, each press down and up in the same instant, as a TV sends them"""
        self.ready()
        self.p.call("Page.navigate", {"url": "about:blank"})
        self.ready()
        self.p.value("WY.HAND.other = false; WY.HAND.remote = false; 1")
        self.assertGreater(self.p.value("(() => { const H = axe(); WY.G.foes.length = 0; H.act = null; const x = H.x; tap('ArrowRight'); WY.sim(0.6); return H.x - x; })()"), 1)
        # Play, then an arrow: the ability at it, aimed at the foe and not the way the arrow points; and OK there is a dodge
        for key, act in (("ArrowLeft", "Cleave"), ("ArrowRight", "Warcry"), ("ArrowDown", "Teeth"), ("ArrowUp", "Sun")):
            r = self.p.value("(() => { const H = axe(); H.cdB = 0; tap('MediaPlayPause'); const open = WY.HAND.open > 0; tap('%s'); const a = H.act, w = WY.HAND.walkT; WY.sim(1.6); return [open, a, w > 0, WY.HAND.open > 0]; })()" % key)
            self.assertEqual(r, [True, act, False, False], key)
        self.assertEqual(self.p.value("(() => { const H = axe(); H.cdB = 0; tap('MediaPlayPause'); tap('Enter'); return H.act; })()"), "roll")
        self.assertEqual(self.p.value("(() => { const H = axe(); tap('MediaPlayPause'); tap('Escape'); return [WY.HAND.open > 0, WY.menu.at]; })()"), [False, None])

    def test_the_phones_buttons_are_the_abilities(self):
        self.open("phone")
        self.p.value(AXE)
        r = self.p.value("""(async () => { axe(); const f = { st: "chase" }; WY.H.cds[0] = 2; await new Promise(r => setTimeout(r, 1600)); const T = SofaPad.touch, out = {}; for (const c of T.ctl) out[c.i] = [c.label, c.was]; return { on: T.on, out, bar: WY.bar().on }; })()""")
        self.assertTrue(r["on"])
        self.assertFalse(r["bar"])
        for i in ("0", "1", "2", "3", "5"):
            self.assertEqual(r["out"][i][0], "", (i, r))                       # (a picture in place of its letter)
        self.assertTrue(r["out"]["6"][0] or r["out"]["6"][1], r)               # the mount keeps its word out of a fight

    def test_the_letters_never_come_back_over_the_pictures(self):
        """pad.js works out where its buttons go once a second, whenever it's asked and a second has gone. The game asks as it
        draws its pictures, the engine again as it draws the buttons: here the second is always up between the two, and what's
        drawn still has no letter over a picture"""
        self.open("phone")
        self.p.value(AXE)
        r = self.p.value("""(async () => { axe(); const T = SofaPad.touch, frame = T.frame, draw = T.draw, out = { drawn: 0, afresh: 0, letters: 0 }; let on = true, asked = 0;
          const early = () => { asked = 0; T.placedAt = performance.now() - 960; if (on) requestAnimationFrame(early); }; requestAnimationFrame(early);
          T.frame = c => { if (asked++) T.placedAt -= 60; return frame.call(T, c); };
          T.draw = (...a) => { out.drawn++; if (performance.now() - T.placedAt < 500) out.afresh++; if (T.ctl.some(c => [0, 1, 2, 3, 5].includes(c.i) && c.label)) out.letters++; return draw.apply(T, a); };
          for (let i = 0; i < 100 && out.drawn < 12; i++) await new Promise(r => setTimeout(r, 100)); on = false; T.frame = frame; T.draw = draw; return out; })()""")
        self.assertGreaterEqual(r["drawn"], 12, r)
        self.assertGreater(r["afresh"], 5, r)
        self.assertEqual(r["letters"], 0, r)

    def test_the_bar_is_clear_of_all_else(self):
        for size in ("tv", "small"):
            self.open(size)
            self.p.value(AXE)
            for dock in (False, True):
                r = self.p.value("(async () => { axe(); %s await new Promise(r => setTimeout(r, 400)); const b = WY.bar(); return b; })()" % ("WY.openDock('bag');" if dock else ""))
                self.assertTrue(r["on"], (size, dock))
                self.assertGreaterEqual(r["x0"], r["life"], (size, dock, r))
                self.assertLessEqual(r["x1"], r["right"], (size, dock, r))

    def test_what_is_drawn_has_room(self):
        self.room(True)

    def test_what_is_drawn_has_room_on_the_plain_look(self):
        self.room(3)

    def room(self, full):
        """the see-through things share one mesh, and what's past its end isn't drawn: with every weapon's abilities out among
        a full floor there's room to spare"""
        self.open("tv", full=full)
        self.p.value(self.KEYS)
        self.p.value("WY.go(7); 1")
        self.until("WY.W.kind !== 'town' && WY.G.foes.length > 5")
        self.p.value(self.FIGHT)
        self.p.value(AXE)
        r = self.p.value("""(async () => { const out = {}; WY.fxN(); WY.fxCut(); for (const [kind, keys] of [["axe", ["s3"]], ["axe", ["s4"]], ["blade", ["s3"]], ["blade", ["s4"]], ["bow", ["s3"]], ["bow", ["s4"]], ["staff", ["s3", "s4", "s1"]]]) { axe(12, kind); line(5); WY.hold(true);
            for (const k of keys) { WY.H.act = null; WY.H.focus = 100; WY.press(k); for (let i = 0; i < 13; i++) { WY.sim(k === "s3" && keys.length > 1 ? 0.05 : 0.12); await new Promise(r => setTimeout(r, 60)); } } out[kind + keys.join("")] = [WY.fxN(), WY.fxCut()]; WY.hold(false); WY.sim(2.5); await new Promise(r => setTimeout(r, 60)); WY.fxN(); WY.fxCut(); } return out; })()""")
        for k, (n, cut) in r.items():
            self.assertTrue(200 < n < 9000, r)
            self.assertEqual(cut, 0, r)                                        # (each has a share of it, and none runs out)
        self.assertEqual(self.p.value("WY.FXA.length"), 12)


if __name__ == "__main__":
    unittest.main()
