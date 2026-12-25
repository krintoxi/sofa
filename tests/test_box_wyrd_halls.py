"""Kharrow's halls and its first eight abilities on a strong computer, and its words without a graphics chip, in a real browser.

A hall furnished the fuller way has to be the same hall: its rocks, its ore, its foes, its chests. Nothing laid on a lair's
floor may stand up and hide a blow that's coming. An ability drawn in full has to do what it does when it's drawn plainly.
And every other box has to have the plain hall."""
import time
import unittest

from tests import test_box_wyrd_light as light, test_box_wyrd_menus as menus
from tests.test_box_speed import chrome

SAME = """(() => { const w = WY.W, r = n => Math.round(n * 1000) / 1000; return JSON.stringify([w.props.map(p => [p.name, r(p.x), r(p.z), r(p.s)]), w.deco.map(d => [d.kind, r(d.x), r(d.z), d.seed]),
  w.nodes.map(n => [n.kind, r(n.x), r(n.z)]), WY.G.foes.map(f => [r(f.home[0]), r(f.home[1]), f.lvl, f.elite]), w.blocks.list.map(b => [r(b.x), r(b.z), r(b.r)])]); })()"""


@unittest.skipUnless(chrome(), "needs Chrome")
class WyrdHalls(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until = menus.WyrdMenus.until
    open = light.WyrdLight.open

    def go(self, floor):
        self.p.value("WY.D.seed = 4242; WY.hold(false); WY.go(%d); 1" % floor)
        self.until("WY.W.fi === %d && WY.W.kind !== 'town'" % floor)
        self.p.value("WY.hold(true); WY.H.inv = 1e6; 1")

    def test_it_is_the_same_hall(self):
        seen = {}
        for more in ("", "&lush=0"):
            self.open(more=more)
            for floor in (0, 5, 9, 13, 15):
                self.go(floor)
                self.assertEqual(self.p.value("!!WY.den()"), not more)
                seen.setdefault(floor, []).append(self.p.value(SAME))
        for floor, (full, plain) in seen.items():
            self.assertEqual(full, plain, floor)

    def test_it_is_furnished_the_same_each_time(self):
        self.open()
        for floor in (3, 9, 16):
            self.go(floor)
            r = self.p.value("(() => { const a = WY.furnish(), b = WY.furnish(); return [print(a.m), print(b.m), print(a.g), print(b.g), a.m.n, a.den.lamps.length]; })()")
            self.assertEqual((r[0], r[2]), (r[1], r[3]))
            self.assertGreater(r[4], 20000)
            self.assertLess(r[4], 420000)                                     # (what a graphics chip is asked to hold)

    def test_nothing_stands_up_on_a_lairs_floor(self):
        """or it would hide the red that says where a blow is coming down"""
        self.open()
        for floor in (2, 5, 8, 11, 14, 17):
            self.go(floor)
            r = self.p.value("""(() => { const { m, g } = WY.furnish(), w = WY.W; let up = 0, n = 0; for (const q of [m, g]) for (let i = 0; i < q.n; i++) { const x = q.f[i * 5], z = q.f[i * 5 + 2]; if (w.edge(x, z) < 0.72) { n++; up = Math.max(up, q.f[i * 5 + 1] - w.land.on(x, z)); } }
              return [w.kind, n, up]; })()""")
            self.assertEqual(r[0], "lair")
            self.assertGreater(r[1], 100)
            self.assertLess(r[2], 0.36, floor)

    def test_the_things_worth_finding_are_clear(self):
        self.open()
        for floor in (0, 9):
            self.go(floor)
            near = self.p.value("""(() => { const { m } = WY.furnish(), N = WY.W.nodes.filter(n => /ore|herb|chest|shrine/.test(n.kind)); let bad = 0; for (let i = 0; i < m.n; i += 3) for (const n of N) if (Math.hypot(m.f[i * 5] - n.x, m.f[i * 5 + 2] - n.z) < 0.3 && m.f[i * 5 + 1] - n.y > 0.5) bad++; return bad; })()""")
            self.assertEqual(near, 0)

    def test_other_boxes_keep_the_plain_hall(self):
        for rung, family in ((8, "pi5"), (7, "pi5"), (6, "desktop"), (4, "pi3")):
            self.open(rung, family)
            self.go(3)
            self.p.value("WY.H.focus = 100; WY.press('s1'); WY.sim(0.3); 1")
            self.assertEqual(self.p.value("[!!WY.den(), WY.FXC.some(q => q.on)]"), [False, True])

    def test_what_a_hall_held_is_given_back(self):
        self.open()
        self.p.value("""(() => { const gl = g3.gl, mk = gl.createBuffer.bind(gl), rm = gl.deleteBuffer.bind(gl), live = window.live = new Set(); gl.createBuffer = () => { const b = mk(); live.add(b); return b; }; gl.deleteBuffer = b => { live.delete(b); rm(b); }; return 1; })()""")
        for floor in (0, 3):
            self.go(floor)
        first = self.p.value("live.size")
        for floor in (0, 3, 0, 3, 0, 3):
            self.go(floor)
        self.assertLessEqual(self.p.value("live.size"), first + 2)
        self.assertEqual(self.p.value("WY.FXC.length"), 8)

    def test_an_ability_does_the_same_drawn_either_way(self):
        """the same foes, the same place, the same luck: who is hurt, how much and how far they're thrown"""
        out = []
        for more in ("", "&lush=0"):
            self.open(more=more)
            self.go(0)
            out.append(self.p.value("""(() => { const all = {}; const spin = s => () => { s = Math.imul(s ^ (s >>> 15), 1 | s) + 0x6D2B79F5 | 0; return ((s ^ (s >>> 14)) >>> 0) / 4294967296; };
              const F = WY.G.foes.slice(0, 3); for (const [k, s] of [["blade", 1], ["blade", 2], ["axe", 1], ["axe", 2], ["bow", 1], ["bow", 2], ["staff", 1], ["staff", 2]]) {
                const H = WY.H, G = WY.G; for (const l of [G.shots, G.traps, G.rings, G.tele]) l.length = 0; for (const q of WY.FXC) q.on = false; WY.D.gear.weapon = WY.makeItem("weapon", 2, 12, 0, k); WY.D.gear.weapon.aff = []; WY.recalc(); G.foes.length = 0;
                F.forEach((f, i) => { Object.assign(f, { hpMax: 1e6, hp: 1e6, st: "idle", t: 9, stun: 9, x: H.x + [0, 1, -1][i], z: H.z - 2 - i * 0.4, kx: 0, kz: 0, slow: 0, root: 0, reel: 0, poise: 1e6, poiseMax: 1e6, stop: 0 }); G.foes.push(f); });
                H.act = null; H.stop = 0; H.focus = 100; H.cds.fill(0); H.yaw = Math.PI; H.hp = 1e5; const x0 = H.x, z0 = H.z; WY.press("s" + s); const act = H.act, dur = H.dur; WY.sim(1);
                all[k + s] = [act, dur, F.map(f => f.hp < 1e6), F.map(f => [Math.round((f.x - x0) * 20), Math.round((f.z - z0) * 20)]), F.map(f => f.slow > 0 || f.stun > 0), Math.round((H.x - x0) * 20), Math.round((H.z - z0) * 20), H.focus > 60]; H.x = H.ox = x0; H.z = H.oz = z0; }
              return all; })()"""))
        self.assertEqual(out[0], out[1])
        self.assertTrue(any(any(v[2]) for v in out[0].values()), "no one was hurt")

    def test_what_a_fallen_delver_was_about_to_strike_goes_out(self):
        """(and a dodge can't give up one of the first eight before it lands: it never could, so its picture stays too)"""
        self.open()
        self.go(0)
        r = self.p.value("""(() => { const H = WY.H, on = () => WY.FXC.filter(q => q.on).map(q => q.id).join(); WY.G.foes.length = 0; WY.D.gear.weapon = WY.makeItem("weapon", 2, 12, 3, "axe"); WY.recalc(); H.act = null; H.focus = 100; H.cds.fill(0);
          WY.press("s1"); WY.sim(0.1); const a = on(); WY.press("b"); WY.sim(0.02); const b = [H.act, on()]; H.inv = 0; WY.hurt(1e9); return [a, b, H.dead, on()]; })()""")
        self.assertEqual(r, ["Cleave", ["Cleave", "Cleave"], True, ""])

    def test_a_warning_is_drawn_whole_whatever_is_thrown(self):
        self.open()
        self.go(5)
        r = self.p.value("""(async () => { const G = WY.G, H = WY.H, frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))), n = async () => { WY.fxN(); await frame(); return WY.fxN(); };
          const red = () => { for (let i = 0; i < 9; i++) G.tele.push({ kind: "disc", x: H.x + i - 4, z: H.z - 3, r: 4, t: 0.5, dur: 1 }); }, all = on => { const A = ["Sun", "Shear", "Loomfall", "Sea", "Teeth", "Strings"]; WY.FXA.forEach((q, i) => Object.assign(q, { on, A: WY.ABIL[A[i % 6]], x: H.x, y: H.y, z: H.z, cx: H.x, cz: H.z, yaw: i, t: 1, at: 0.8, end: 9, struck: true })); };
          G.tele.length = 0; all(false); const bare = await n(); red(); const alone = await n() - bare; all(true); const both = await n(); G.tele.length = 0; const thrown = await n(); return [alone, both - thrown, thrown]; })()""")
        self.assertGreater(r[0], 1000)
        self.assertGreater(r[2], 12000)                                       # (more thrown than there used to be room for)
        self.assertGreater(r[1], r[0] * 0.8, r)

    def test_words_stay_on_the_picture_and_on_their_plates(self):
        """without a graphics chip letters come in whole sizes: what's drawn is measured, not what was asked for"""
        for what in ("flat", "gl&rung=2"):
            self.p.call("Emulation.setDeviceMetricsOverride", {"width": 960, "height": 540, "deviceScaleFactor": 1, "mobile": False})
            self.p.call("Page.navigate", {"url": "http://127.0.0.1:%d/games/wyrd/index.html?%s#test&%s" % (self.server.server_port, time.time(), what)})
            self.until("!!(window.WY && WY.E.ready && WY.W)")
            r = self.p.value("""(async () => { WY.begin(); WY.menu.hide(); const ui = WY.E.ui, said = [], was = ui.text; await new Promise(r => setTimeout(r, 600));
              ui.text = function (s, x, y, k, c, a, al, sh) { const w = this.L.width(String(s), Math.max(1, Math.round(k || 1))), l = x - w * (al || 0); said.push([String(s), Math.round(l), Math.round(l + w), Math.round(y), this.w]); return was.call(this, s, x, y, k, c, a, al, sh); };
              await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); ui.text = was; return said; })()""")
            self.assertTrue(any("herbalist" in s[0] for s in r), r)
            for s, left, right, y, w in r:
                self.assertTrue(left >= 0 and right <= w, (what, s, left, right, w))

    def test_the_demos_title_is_clear_of_the_purse(self):
        self.p.call("Emulation.setDeviceMetricsOverride", {"width": 960, "height": 540, "deviceScaleFactor": 1, "mobile": False})
        self.p.call("Page.navigate", {"url": "http://127.0.0.1:%d/games/wyrd/index.html?%s#test&demo&flat" % (self.server.server_port, time.time())})
        self.until("!!(window.WY && WY.E.ready && WY.W && WY.W.kind === 'wild')")
        r = self.p.value("""(async () => { const ui = WY.E.ui, said = [], was = ui.text; ui.text = function (s, x, y, k, c, a, al, sh) { const q = Math.max(1, Math.round(k || 1)), w = this.L.width(String(s), q); said.push([String(s), x - w * (al || 0), y, x - w * (al || 0) + w, y + 7 * q]); return was.call(this, s, x, y, k, c, a, al, sh); };
          await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); ui.text = was; return said; })()""")
        title = [s for s in r if "playing itself" in s[0]]
        self.assertTrue(title, r)
        for s in r:
            if s[0] != title[0][0]:
                self.assertFalse(s[1] < title[0][3] and s[3] > title[0][1] and s[2] < title[0][4] and s[4] > title[0][2], (title[0], s))


if __name__ == "__main__":
    unittest.main()
