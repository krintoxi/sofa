"""Kharrow's skill bar, its newer abilities, and attacking that goes on by itself, in a real browser.

1.1.145. Until then a weapon had two abilities on two small buttons, and nothing struck unless a button was pressed."""
import unittest

from tests import test_box_wyrd_menus as menus
from tests.test_box_speed import chrome

# a fight set out by hand (menus' own), the delver with an axe at level 12, everything ready
AXE = """window.axe = (lvl) => { const W = window.WY; W.level(lvl || 12); W.D.gear.weapon = W.makeItem("weapon", 2, lvl || 12, 2, "axe"); W.recalc(); W.S.crit = 0; W.G.shots.length = 0; const H = W.H; H.focus = 100; for (let i = 0; i < 4; i++) H.cds[i] = 0; H.act = null; H.want = ""; H.auto = false; H.keep = null; H.still = 0; H.dead = false; H.hp = W.S.hpMax; return H; };
  window.line = (n, gap) => { fight(n, 3); const W = window.WY, H = W.H; W.G.foes.forEach((f, i) => { f.x = H.x; f.z = H.z - 2 - i * (gap || 1.8); f.root = f.stun = 9; f.cd = 9; }); H.yaw = Math.PI; return W.G.foes.length; }; 1"""


@unittest.skipUnless(chrome(), "needs Chrome")
class WyrdSkills(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    open, until, floor, KEYS, FIGHT = menus.WyrdMenus.open, menus.WyrdMenus.until, menus.WyrdMenus.floor, menus.WyrdMenus.KEYS, menus.WyrdMenus.FIGHT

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
        self.assertEqual(self.p.value("WY.opts.auto"), 0)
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
        """the see-through things share one mesh, and what's past its end isn't drawn: with both abilities out among a full
        floor there's room to spare"""
        self.open("tv", full=True)
        self.p.value(self.KEYS)
        self.p.value("WY.go(7); 1")
        self.until("WY.W.kind !== 'town' && WY.G.foes.length > 5")
        self.p.value(self.FIGHT)
        self.p.value(AXE)
        n = self.p.value("""(async () => { WY.fxN(); let top = 0; for (const k of ["s3", "s4"]) { axe(); line(5); WY.hold(true); WY.press(k); for (let i = 0; i < 12; i++) { WY.sim(0.12); await new Promise(r => setTimeout(r, 90)); } top = Math.max(top, WY.fxN()); WY.hold(false); } return top; })()""")
        self.assertTrue(300 < n < 9000, n)
        self.assertEqual(self.p.value("WY.FXA.length"), 12)


if __name__ == "__main__":
    unittest.main()
