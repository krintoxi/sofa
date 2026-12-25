"""Kharrow's bodies in motion on the fuller look of a strong computer: steps worked out from the ground a body covers (a foot
that's down stays where it is), a walk that grows into a run, a mantle that streams, bodies dim in the shade. Looks alone:
play is step for step the same with it and without, and every other box draws what it drew."""
import json
import unittest

from tests import test_box_wyrd_menus as menus
from tests import test_box_wyrd_sky as sky


@unittest.skipUnless(menus.chrome(), "no Chrome here")
class WyrdStrides(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until = menus.WyrdMenus.until
    open = sky.WyrdSky.open
    drawn = sky.WyrdSky.drawn

    def test_a_foot_that_is_down_stays_where_it_is(self):
        """every gait, from a stroll to a sprint, ahead, back and sideways: how far a foot on the ground slips in a step, for the body's size; its knees bend the right way; nothing is ever not a number"""
        self.open()
        r = self.p.value("""(() => { const S = WY.strides, G = WY.G, t0 = G.t, out = [];
          for (const [name, c] of [["person", S.GAIT], ...Object.entries(S.GAITS)]) { if (c.float) continue; for (const v of [0.9, 2, 3.4, 5.4, 7.5]) for (const way of [0, Math.PI, Math.PI / 2, -0.8]) {
            const q = {}, P = {}, foot = [0, 0, 0]; let x = 0, z = 0, slip = 0, was = [null, null], knee = 0, bad = 0, low = 9, held = 0, sum = 0; G.t = t0;
            for (let i = 0; i < 150; i++) { G.t += 1 / 60; x += Math.sin(way) * v / 60; z += Math.cos(way) * v / 60; const g = S.going(q, x, z, 0, 1, c.len); S.stepPose(P, g, c, { chest: [0, 0, 0] }, null); S.RIG.pose(P, 1, 1); if (i < 60) continue;
              for (const k in P) for (const n of [].concat(P[k])) if (!isFinite(n)) bad++; knee = Math.max(knee, P.shinR[0], P.shinL[0]);
              for (let s = 0; s < 2; s++) { S.RIG.where(s ? "footL" : "footR", foot); const p = (g.ph + s * 0.5) % 1, X = foot[0] + x, Z = foot[2] + z, down = p < S.dutyAt(g.v, c) * 0.55; low = Math.min(low, foot[1]);
                if (down && was[s]) { const d = Math.hypot(X - was[s][0], Z - was[s][1]) * 60 / v; slip = Math.max(slip, d); sum += d; held++; } was[s] = down ? [X, Z] : null; } }
            out.push([name, v, +way.toFixed(1), +slip.toFixed(3), +knee.toFixed(3), bad, +low.toFixed(3), held, +(sum / held).toFixed(3)]); } } G.t = t0; return out; })()""")
        self.assertGreater(len(r), 150)
        for q in r:
            with self.subTest(gait=q[0], speed=q[1], way=q[2]):
                self.assertEqual(q[5], 0)
                self.assertLessEqual(q[4], 0.001)
                self.assertGreater(q[6], -0.02)                                # (never through the ground)
                self.assertGreater(q[7], 10)
                self.assertLess(q[8], 0.13 if q[0] == "person" else 0.26, q)   # (of the speed it goes at, on the whole: a Drowned One drags a leg)
                self.assertLess(q[3], 0.45 if q[0] == "person" else 0.65, q)   # (at the worst moment: as the heel comes down)

    def test_play_is_the_same_with_it_and_without(self):
        """the same luck, foes and delver, step for step, with a picture drawn after each"""
        out = []
        for off in ("true", "false"):
            self.open(at=(-2, -190))
            self.p.value("WY.growGrass(); 1")
            out.append(self.p.value("""(() => { WY.STRIDES.off = %s; WY.D.seed = 7; WY.H.inv = 1e6; for (const f of WY.G.foes) { f.yaw = 0; f.t = 0; f.walkT = 0; } WY.luck(99); const r = []; let near = 0;
              for (let k = 0; k < 60; k++) { WY.AI.on = k < 20; WY.AI.walk = k < 20 ? [0.3, -1] : null; if (k > 20 && !(k %% 5)) WY.press("a"); WY.sim(0.1); WY.picture(); WY.drawNow(); near += WY.G.foes.filter(f => f.st !== "idle").length;
                r.push([Math.round(WY.H.x * 1000), Math.round(WY.H.z * 1000), WY.H.act, Math.round(WY.H.walkT * 1000), WY.G.foes.map(f => [f.def.name, Math.round(f.x * 1000), Math.round(f.z * 1000), Math.round(f.hp), f.st, Math.round(f.ph * 1000)])]); }
              return [!!WY.strides.hero.go, near, JSON.stringify(r)]; })()""" % off))
        self.assertTrue(out[1][0])
        self.assertGreater(out[0][1], 0)
        self.assertEqual(out[0][2], out[1][2])

    def test_other_boxes_draw_what_they_drew(self):
        """the delver and the foes, as they're moved, corner for corner"""
        for rung, family in ((8, "pi5"), (7, "pi5"), (6, "desktop"), (4, "pi3")):
            with self.subTest(rung=rung, family=family):
                seen = []
                for off in ("true", "false"):
                    self.open(rung, family)
                    seen.append(self.p.value("""(() => { WY.STRIDES.off = %s; WY.G.foes.length = 0; WY.luck(5); const H = WY.H; WY.G.t = 50; H.walkT = 0; for (const [i, k] of ["skeleton", "drowned", "spider"].entries()) { const f = WY.spawn(k, H.x - 2 + i * 2, H.z - 4, 5, false, false); f.st = "chase"; f.yaw = 0; f.walkT = 0; f.side = 1; }
                      let h = 2166136261, n = 0; const g3 = WY.E.g3, up = g3.update; g3.update = (a, m, ...r) => { if (m.u8 && m.n < 40000) { for (let i = 0; i < m.n * 20; i++) h = Math.imul(h ^ m.u8[i], 16777619); n += m.n; } return up.call(g3, a, m, ...r); };
                      WY.AI.on = true; WY.AI.walk = [0, -1]; for (let k = 0; k < 6; k++) { WY.sim(0.1); WY.picture(); WY.drawNow(); } g3.update = up; return [n, h >>> 0, !!WY.strides.hero.go, WY.G.foes.some(f => f.go)]; })()""" % off))
                self.assertGreater(seen[0][0], 1000)
                self.assertEqual(seen[0], seen[1])
                self.assertEqual(seen[1][2:], [False, False])

    def test_a_picture_with_no_step_in_it_changes_nothing(self):
        """nor does drawing one twice, as the fuller look does for the sun's picture of what moves"""
        self.open()
        r = self.p.value("""(() => { WY.AI.on = true; WY.AI.walk = [0, 1]; for (let i = 0; i < 20; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); } const s = () => JSON.stringify([WY.strides.hero.go, WY.G.foes.map(f => f.go && f.go.ph)], (k, v) => k === "w" ? 0 : v), a = s(); for (let i = 0; i < 9; i++) { WY.picture(); WY.drawNow(); } return [a === s(), WY.strides.hero.go.v]; })()""")
        self.assertTrue(r[0])
        self.assertGreater(r[1], 4)

    def test_no_jump_from_one_picture_to_the_next(self):
        """standing, off at a run, round about and to a stop: no joint leaps"""
        self.open()
        r = self.p.value("""(() => { const S = WY.strides, at = [0, 0, 0], N = ["head", "handR", "handL", "footR", "footL", "shinR", "shinL"]; let was = null, worst = [0, ""]; WY.G.foes.length = 0;
          for (let i = 0; i < 200; i++) { const d = i < 20 ? null : i < 80 ? [0, 1] : i < 110 ? [1, 0] : i < 140 ? [-1, 0.2] : null; WY.AI.on = !!d; WY.AI.walk = d; WY.sim(1 / 60); WY.picture(); WY.drawNow(); const b = S.body().skin; if (!b) continue;
            const now = N.map(n => { S.RIG.where(n, at); return at.slice(); }); if (was) now.forEach((p, k) => { const l = Math.hypot(p[0] - was[k][0], p[1] - was[k][1], p[2] - was[k][2]); if (l > worst[0]) worst = [l, N[k] + " " + i]; }); was = now; }
          return worst; })()""")
        self.assertGreater(r[0], 0.02)
        self.assertLess(r[0], 0.3, r)                                          # (a runner's foot coming through goes about 0.2 in a sixtieth)

    def test_bodies_are_dim_in_the_shade(self):
        self.open(at=(-7, 24))
        self.p.value("WY.growGrass(); 1")
        r = self.p.value("""(() => { const S = WY.strides; let dark = null, light = null; for (let x = -40; x <= 40; x += 1.5) for (let z = -10; z <= 60; z += 1.5) { const s = S.shadeAt(x, z); if (s > 0.95 && !dark) dark = [x, z]; if (s === 0 && !light) light = [x, z]; }
          const g = () => ({ shade: -1 }); return [S.shade(g(), ...dark), S.shade(g(), ...light), S.shade(g(), ...dark, true), S.shade(null, ...dark)]; })()""")
        self.assertLess(max(r[0]), 0.75)
        self.assertGreater(min(r[0]), 0.5)
        self.assertEqual(r[1], [1, 1, 1])
        self.assertGreater(min(r[2]), 0.8)                                     # (a foe about to strike is never lost in it)
        self.assertEqual(r[3], [1, 1, 1])

    def test_a_mantle_streams_and_is_given_back(self):
        """moved with the body and not a mesh a pose; and its room on the card goes when the look does"""
        self.open()
        r = self.p.value("""(() => { const S = WY.strides; WY.G.foes.length = 0; WY.D.gear.mantle = { k: "mantle", m: "mine", n: "a mantle", a: [], p: 0, r: 4, lvl: 75, tier: 5 }; WY.recalc(); WY.picture(); WY.sim(1 / 30); WY.drawNow(); const b = S.body(); if (!b.style.mantle) return ["no mantle", JSON.stringify(b.style.mantle || null), Object.keys(WY.D.gear)];
          const still = S.cloak.s; WY.AI.on = true; WY.AI.walk = [0, 1]; for (let i = 0; i < 60; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); } const run = S.cloak.s, tris = b.wornM.n, baked = Object.keys(b.h).length; return ["ok", still, run, tris, baked, !!b.wornH, b.an.now && Array.from(b.an.now).every(isFinite)]; })()""")
        self.assertEqual(r[0], "ok", r)
        self.assertGreater(r[2], r[1] + 0.2)
        self.assertGreater(r[3], 100)
        self.assertEqual(r[4], 0)
        self.assertEqual(r[5:], [True, True])


if __name__ == "__main__":
    unittest.main()
