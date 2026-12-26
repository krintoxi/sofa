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


# what a box with the plain look draws, in corners: two floors as they're built (and a number for all their shapes and
# colours), then each effect on its own. PLAIN has what 1.1.155 drew, before halls could be made the fuller way: a change
# meant for the plain look changes these too
DRAWN = """(async () => { const g3 = WY.E.g3, up = g3.upload, dn = Date.now; const out = []; WY.D.seed = 4242; WY.cam(0, 0);   // (from the high eye: a low one sees more of a hall's foes at once)
  for (const fi of [0, 9]) { let n = 0, h = 2166136261; Date.now = () => 1e12; g3.upload = (m, dyn) => { if (!dyn) { for (let i = 0; i < m.n * 20; i++) h = Math.imul(h ^ m.u8[i], 16777619); n += m.n; } return up.call(g3, m, dyn); }; WY.hold(false); WY.go(fi);
    const t0 = performance.now(); while (!(WY.W.fi === fi && WY.W.kind !== "town") && performance.now() - t0 < 20000) await new Promise(r => setTimeout(r, 30)); WY.hold(true); g3.upload = up; Date.now = dn; out.push(n, h >>> 0); }
  const G = WY.G, H = WY.H, frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))), n = async () => { WY.fxN(); await frame(); return WY.fxN(); }; const foe = G.foes[0]; for (const l of [G.foes, G.drops, G.shots, G.traps, G.rings, G.tele]) l.length = 0;
  H.act = null; H.target = null; WY.W.nodes.forEach(q => { q.x += 1e4; }); const x = H.x, z = H.z, y = H.y, got = {}, bare = await n(), one = async (k, on, off) => { on(); got[k] = await n() - bare; off(); };
  for (const a of ["Whirl", "Lunge"]) await one(a, () => { H.act = a; H.dur = 1; H.at = 0.5; }, () => { H.act = null; });
  await one("ring", () => G.rings.push({ x, z, r: 1, grow: 3, t: 0.2, life: 0.5, col: 0xffffff }), () => { G.rings.length = 0; }); await one("trap", () => G.traps.push({ x, z, armed: 0, t: 5, life: 9 }), () => { G.traps.length = 0; });
  for (const kind of ["arrow", "fire"]) await one(kind, () => G.shots.push({ x, y: y + 1, z, yaw: 0, kind, from: "hero", col: 0xffffff }), () => { G.shots.length = 0; });
  await one("blaze", () => WY.W.nodes.push({ kind: "fire", on: true, x: x + 9, y, z, tier: 0, burn: 60, flare: 0 }), () => { WY.W.nodes.pop(); });
  for (const id of ["Whirl", "Frost Ring"]) await one("cast " + id, () => { Object.assign(WY.FXC[0], { on: true, id, x, y, z, x1: x, z1: z, yaw: 0, t: 0.3, at: 0.2, end: 1 }); }, () => { WY.FXC[0].on = false; });
  G.foes.push(Object.assign(foe, { x: x + 1, z: z - 2, y, st: "idle", windT: 0.6, t: 0.3, yaw: 0, seen: true, elite: false, reel: 0 })); const idle = await n(); foe.st = "wind"; got.coming = await n() - idle; G.foes.length = 0;
  return [out, got]; })()"""
PLAIN = {"pi5": [124593, 1349804142, 183273, 426393550], "pi3": [58419, 2898671765, 87153, 440238214]}
EFFECTS = {"Whirl": 216, "Lunge": 12, "ring": 144, "trap": 84, "arrow": 6, "fire": 24, "blaze": 78, "cast Whirl": 0, "cast Frost Ring": 0, "coming": 216}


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
        """nothing is laid on an ore, a herb, a chest, the gate or where the delver comes in"""
        self.open()
        for floor in (0, 6, 9, 15):
            self.go(floor)
            r = self.p.value("""(() => { const w = WY.W, L = WY.furnish().den.laid, near = (x, z) => Math.min(...L.map(q => Math.hypot(q[1] - x, q[2] - z))); return [L.length, Math.min(...w.nodes.filter(n => n.kind !== "gate").map(n => near(n.x, n.z))), Math.min(...w.nodes.filter(n => n.kind === "gate").map(n => near(n.x, n.z)), 99), near(w.start.x, w.start.z)]; })()""")
            self.assertGreater(r[0], 200)
            self.assertGreaterEqual(r[1], 1.1, floor)
            self.assertGreaterEqual(r[2], 3, floor)
            self.assertGreaterEqual(r[3], 2, floor)

    def test_no_one_walks_through_stone(self):
        """a spire has nothing round it to stop a delver, so its foot stands past where a delver can go"""
        self.open()
        for floor in (0, 2, 9):
            self.go(floor)
            r = self.p.value("""(() => { const { m } = WY.furnish(), w = WY.W; let n = 0; for (let i = 0; i < m.n; i++) { const x = m.f[i * 5], z = m.f[i * 5 + 2]; if (w.edge(x, z) < 0.95 && m.f[i * 5 + 1] - w.land.on(x, z) > 1.6) n++; } return n; })()""")
            self.assertEqual(r, 0, floor)

    def test_small_lights_neither_blink_nor_go_missing(self):
        """in the hall with the most candles: the same lamps while the delver stands, and room for every flame"""
        self.open()
        self.go(6)
        r = self.p.value("""(async () => { const H = WY.H, w = WY.W, frame = () => new Promise(r => requestAnimationFrame(r)); let gone = 0, least = 99, room = 1e9; for (let p = 0; p < 5; p++) { const a = p * 1.3; H.x = H.ox = Math.cos(a) * w.rx * 0.13 * (p + 1); H.z = H.oz = Math.sin(a) * w.rz * 0.13 * (p + 1); let was = null;
            for (let f = 0; f < 10; f++) { WY.G.t += 0.11; await frame(); await frame(); if (f < 2) continue; const L = WY.looks(), now = new Map(L.map(q => [q[0].toFixed(1) + "," + q[1].toFixed(1), q[2]])); least = Math.min(least, L.length); if (was) for (const [k, v] of was) if (!now.has(k) && v > 0.05) gone++; was = now; const q = WY.airN(); room = Math.min(room, q[1] - q[0]); } }
          return [gone, least, room, WY.den().flames.length]; })()""")
        self.assertEqual(r[0], 0)
        self.assertGreaterEqual(r[1], 3)
        self.assertGreater(r[2], 700)
        self.assertGreater(r[3], 100)

    def test_walking_never_switches_a_light_off(self):
        """a step at a time across a hall: each lamp comes up and goes down, none jumps"""
        self.open()
        for floor in (6, 9, 8):
            self.go(floor)
            r = self.p.value("""(() => { const H = WY.H; WY.G.foes.length = 0; let was = null, jump = 0, steps = 0, seen = new Set(); const t = WY.G.t;
              for (let s = 0; s < 150; s++) { const d = s / 150; H.x = H.ox = 9 + s * 0.1; H.z = H.oz = Math.sin(s * 0.04) * 3; WY.G.t = t; const now = new Map(); for (const [x, z, v] of WY.looks()) if (Math.hypot(x - H.x, z - H.z) > 0.8) { now.set(x.toFixed(2) + "," + z.toFixed(2), v); seen.add(x.toFixed(2) + "," + z.toFixed(2)); }
                if (was) for (const k of new Set([...was.keys(), ...now.keys()])) jump = Math.max(jump, Math.abs((was.get(k) || 0) - (now.get(k) || 0))); was = now; steps++; } return [jump, seen.size]; })()""")
            self.assertLess(r[0], 0.15, (floor, r))
            self.assertGreater(r[1], 5, (floor, r))

    def test_every_spire_stands_on_the_ground(self):
        """on the slope of the wall too: its foot is under the ground all the way round"""
        self.open()
        for floor in (0, 12):
            self.go(floor)
            r = self.p.value("""(() => { const { m, den } = WY.furnish(), L = WY.W.land; let up = -9; for (const [a, b] of den.spires) { let low = 1e9; for (let i = a; i < b; i++) low = Math.min(low, m.f[i * 5 + 1]); for (let i = a; i < b; i++) if (m.f[i * 5 + 1] < low + 0.2) up = Math.max(up, m.f[i * 5 + 1] - L.on(m.f[i * 5], m.f[i * 5 + 2])); } return [den.spires.length, up]; })()""")
            self.assertGreater(r[0], 20)
            self.assertLess(r[1], 0.05, floor)

    def test_other_boxes_keep_the_plain_hall(self):
        """shape for shape and effect for effect what the game drew before there was another way"""
        for rung, family in ((8, "pi5"), (6, "desktop"), (4, "pi3")):
            self.open(rung, family)
            out, got = self.p.value(DRAWN)
            self.assertEqual(self.p.value("!!WY.den()"), False)
            self.assertEqual(out, PLAIN["pi3" if rung < 6 else "pi5"], (rung, family))
            self.assertEqual(got, EFFECTS, (rung, family))

    def test_the_box_stepping_down_in_a_hall(self):
        """the plain effects are back at once, the fuller look rests, and the next hall is a plain one in its own colours"""
        self.open(7, more="&lush=0")
        self.go(9)
        plain = self.p.value("WY.under()")
        self.open(7)
        self.go(3)
        self.assertEqual(self.p.value("[!!WY.den(), WY.lush()]"), [True, True])
        self.assertNotEqual(self.p.value("WY.under()"), plain)
        self.p.value("WY.sim(0.1); WY.E.gov.set(6); WY.sim(0.1); 1")
        self.assertEqual(self.p.value("[!!WY.den(), WY.lush()]"), [True, False])
        self.assertEqual(self.p.value("""(async () => { const G = WY.G, H = WY.H, frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))), n = async () => { WY.fxN(); await frame(); return WY.fxN(); }; for (const l of [G.foes, G.shots, G.rings, G.traps, G.tele]) l.length = 0; H.act = null; H.target = null; const bare = await n(); H.act = "Whirl"; H.dur = 1; H.at = 0.5; return await n() - bare; })()"""), 216)
        self.p.value("WY.H.act = null; WY.E.gov.set(7); WY.sim(0.1); 1")
        self.assertFalse(self.p.value("WY.lush()"), "it doesn't come and go with every fight")
        self.go(9)
        self.assertEqual(self.p.value("[!!WY.den(), WY.under()]"), [False, plain])

    def test_what_a_hall_held_is_given_back(self):
        self.open()
        self.p.value("""(() => { const gl = g3.gl, mk = gl.createBuffer.bind(gl), rm = gl.deleteBuffer.bind(gl), live = window.live = new Set(); gl.createBuffer = () => { const b = mk(); live.add(b); return b; }; gl.deleteBuffer = b => { live.delete(b); rm(b); }; return 1; })()""")
        for floor in (0, 3, 0, 3):                                           # (twice round first: a body seen for the first time, wherever it's met, is kept to be used again)
            self.go(floor)
        first = self.p.value("live.size")
        for floor in (0, 3, 0, 3, 0, 3):
            self.go(floor)
        self.assertLessEqual(self.p.value("live.size"), first + 2)
        self.assertEqual(self.p.value("WY.FXC.length"), 8)

    def test_an_ability_does_the_same_drawn_either_way(self):
        """the same foes, the same place, the same luck: how much each is hurt, how far they're thrown, how long they're held"""
        out = []
        for more in ("", "&lush=0"):
            self.open(more=more)
            self.p.value("window.dn_ = Date.now; Date.now = () => 1e12; 1")
            self.go(0)
            out.append(self.p.value("""(() => { Date.now = dn_; const all = {}, F = WY.G.foes.slice(0, 3), n = v => Math.round((v || 0) * 1000);
              for (const [k, s] of [["blade", 1], ["blade", 2], ["axe", 1], ["axe", 2], ["bow", 1], ["bow", 2], ["staff", 1], ["staff", 2]]) {
                const H = WY.H, G = WY.G; for (const l of [G.shots, G.traps, G.rings, G.tele]) l.length = 0; for (const q of WY.FXC) q.on = false; WY.luck(77); WY.D.gear.weapon = WY.makeItem("weapon", 2, 12, 0, k); WY.D.gear.weapon.aff = []; WY.recalc(); G.foes.length = 0;
                F.forEach((f, i) => { Object.assign(f, { hpMax: 1e6, hp: 1e6, st: "idle", t: 9, stun: 2.5, x: H.x + [0, 1, -1][i], z: H.z - 2 - i * 0.4, kx: 0, kz: 0, slow: 0, root: 0, reel: 0, poise: 1e6, poiseMax: 1e6, stop: 0 }); G.foes.push(f); });
                H.act = null; H.stop = 0; H.focus = 100; H.cds.fill(0); H.yaw = Math.PI; H.hp = 1e5; const x0 = H.x, z0 = H.z; WY.luck(78); WY.press("s" + s); const act = H.act, dur = H.dur; WY.sim(1);
                all[k + s] = [act, dur, F.map(f => n(1e6 - f.hp)), F.map(f => [n(f.x - x0), n(f.z - z0)]), F.map(f => [n(f.stun), n(f.slow), n(f.root)]), n(H.x - x0), n(H.z - z0), n(H.focus), H.cds.map(n)]; H.x = H.ox = x0; H.z = H.oz = z0; }
              return all; })()"""))
        self.assertEqual(out[0], out[1])
        hurt = [k for k, v in out[0].items() if any(v[2])]
        self.assertGreaterEqual(len(hurt), 5, out[0])
        self.assertGreater(len({tuple(map(tuple, v[4])) for v in out[0].values()}), 2, "holding and slowing told apart")

    def test_a_lunge_that_lands_at_its_end_leaves_nothing_behind(self):
        """the blow's hang outlives the lunge: its picture mustn't stay for it"""
        self.open()
        self.go(0)
        r = self.p.value("""(() => { const H = WY.H; WY.G.foes.length = 0; H.act = null; Object.assign(WY.FXC[0], { on: true, id: "Lunge", x: H.x, y: H.y, z: H.z, x1: H.x + 2, z1: H.z, yaw: 1, t: 0.3, at: 0.2, end: 0.8 }); H.stop = 0.08; WY.sim(0.8); return WY.FXC[0].on; })()""")
        self.assertFalse(r)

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

    def test_a_foes_own_blow_shows_over_an_ability(self):
        """the red before an ordinary foe strikes is drawn after what the delver throws, so nothing of it is covered"""
        self.open()
        self.go(0)
        r = self.p.value("""(async () => { const G = WY.G, H = WY.H, g3 = WY.E.g3, up = g3.update, frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); const f = G.foes[0]; G.foes.length = 0; G.foes.push(f); Object.assign(f, { x: H.x, z: H.z - 1.5, y: H.y, st: "wind", windT: 0.6, t: 0.3, yaw: 0, seen: true });
          Object.assign(WY.FXC[0], { on: true, id: "Frost Ring", x: H.x, y: H.y, z: H.z, x1: H.x, z1: H.z, yaw: 0, t: 0.4, at: 0.2, end: 1.4 }); let seen = null;
          g3.update = (h, m) => { if (m.cap === 24000) { let red = -1; for (let i = 0; i < m.n; i++) { const o = i * 20 + 16; if (m.u8[o] === 255 && m.u8[o + 1] === 58 && m.u8[o + 2] === 74) red = i; } seen = [red, m.n]; } return up.call(g3, h, m); }; await frame(); g3.update = up;
          return seen; })()""")
        self.assertIsNotNone(r)
        self.assertGreater(r[0], r[1] * 0.6, r)

    def test_words_stay_on_the_picture_and_on_their_plates(self):
        """without a graphics chip letters come in whole sizes: what's drawn is measured, not what was asked for, against the
        plate, the disc or the picture under it (the place's own heading has no plate, and may pass over a label's)"""
        for what in ("flat", "gl&rung=2", "gl&rung=0"):
            self.p.call("Emulation.setDeviceMetricsOverride", {"width": 960, "height": 540, "deviceScaleFactor": 1, "mobile": False})
            self.p.call("Page.navigate", {"url": "http://127.0.0.1:%d/games/wyrd/index.html?%s#test&%s" % (self.server.server_port, time.time(), what)})
            self.until("!!(window.WY && WY.E.ready && WY.W)")
            r = self.p.value("""(async () => { WY.begin(); WY.menu.hide(); const ui = WY.E.ui, said = [], T = ui.text, P = ui.panel, D = ui.disc; await new Promise(r => setTimeout(r, 600)); const nd = WY.W.nodes.filter(n => n.label).sort((a, b) => Math.hypot(a.x, a.z) - Math.hypot(b.x, b.z))[0]; { WY.H.x = WY.H.ox = nd.x; WY.H.z = WY.H.oz = nd.z + 1.3; }
              await new Promise(r => setTimeout(r, 200)); let under = [];
              ui.panel = function (x, y, w, h, ...o) { under.push([x, y, x + w, y + h]); return P.call(this, x, y, w, h, ...o); }; ui.disc = function (x, y, r, ...o) { under.push([x - r, y - r, x + r, y + r]); return D.call(this, x, y, r, ...o); };
              ui.text = function (s, x, y, k, c, a, al, sh) { const q = Math.max(1, Math.round(k || 1)), w = this.L.width(String(s), q), l = x - w * (al || 0), cx = l + w / 2, cy = y + 3.5 * q, on = under.filter(b => cx > b[0] && cx < b[2] && cy > b[1] && cy < b[3]).pop(); said.push([String(s), l, l + w, y, y + 7 * q, this.w, String(s).includes("The Maw waits") ? null : on || null]); return T.call(this, s, x, y, k, c, a, al, sh); };
              await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); ui.text = T; ui.panel = P; ui.disc = D; return said; })()""")
            self.assertTrue(any("herbalist" in s[0] for s in r), r)
            keys = [s for s in r if s[0] in ("Q", "1", "2", "Space")]
            self.assertGreaterEqual(len(keys), 4, r)
            for s, left, right, top, foot, w, on in r:
                self.assertTrue(left >= -0.5 and right <= w + 0.5, (what, s, left, right, w))
                if on:
                    self.assertTrue(left >= on[0] - 0.6 and right <= on[2] + 0.6 and top >= on[1] - 0.6 and foot <= on[3] + 0.6, (what, s, left, right, top, foot, on))
            for s in keys:
                self.assertIsNotNone(s[6], (what, s))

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
