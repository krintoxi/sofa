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
          for (const [name, c] of [["person", S.GAIT], ...Object.entries(S.GAITS)]) { if (c.float) continue; for (const v of [0.6, 0.9, 2, 3.4, 5.4, 7.5]) for (const way of [0, Math.PI, Math.PI / 2, -0.8]) {
            const q = {}, P = {}, foot = [0, 0, 0]; let x = 0, z = 0, slip = 0, was = [null, null], knee = 0, bad = 0, low = 9, held = 0, sum = 0; G.t = t0;
            for (let i = 0; i < 150; i++) { G.t += 1 / 60; x += Math.sin(way) * v / 60; z += Math.cos(way) * v / 60; const g = S.going(q, x, z, 0, 1, c.len); S.stepPose(P, g, c, { chest: [0, 0, 0] }, null); S.RIG.pose(P, 1, 1); if (i < 60) continue;
              for (const k in P) for (const n of [].concat(P[k])) if (!isFinite(n)) bad++; knee = Math.max(knee, P.shinR[0], P.shinL[0]);
              for (let s = 0; s < 2; s++) { S.RIG.where(s ? "footL" : "footR", foot); const p = (g.ph + s * 0.5) % 1, X = foot[0] + x, Z = foot[2] + z, down = p < S.dutyAt(g.v, c) * 0.55; low = Math.min(low, foot[1]);
                if (down && was[s]) { const d = Math.hypot(X - was[s][0], Z - was[s][1]) * 60 / v; slip = Math.max(slip, d); sum += d; held++; } was[s] = down ? [X, Z] : null; } }
            out.push([name, v, +way.toFixed(1), +slip.toFixed(3), +knee.toFixed(3), bad, +low.toFixed(3), held, +(sum / held).toFixed(3)]); } } G.t = t0; return out; })()""")
        self.assertGreater(len(r), 200)
        for q in r:
            with self.subTest(gait=q[0], speed=q[1], way=q[2]):
                self.assertEqual(q[5], 0)
                self.assertLessEqual(q[4], 0.001)
                self.assertGreater(q[6], -0.02)                                # (never through the ground)
                self.assertGreater(q[7], 10)
                self.assertLess(q[8], 0.13 if q[0] == "person" else 0.26, q)   # (of the speed it goes at, on the whole: a Drowned One drags a leg)
                self.assertLess(q[3], 0.45 if q[0] == "person" else 0.65, q)   # (at the worst moment: as the heel comes down)

    def test_play_is_the_same_with_it_and_without(self):
        """the same luck, foes, delver and blade (a new one's is rolled), step for step, with a picture drawn after each: walking up to them, fighting, rolling"""
        out = []
        for off in ("true", "false"):
            self.open(at=(-2, -190))
            self.p.value("WY.growGrass(); 1")
            out.append(self.p.value("""(() => { WY.STRIDES.off = %s; const H = WY.H, st = new Set(), acts = new Set(), r = []; WY.D.seed = 7; WY.D.gear.weapon.p = 7; WY.recalc(); H.inv = 1e6; H.yaw = 0; H.walkT = 0; WY.G.foes.length = 0; WY.luck(99);
              for (const [i, k] of ["skeleton", "drowned", "spider", "imp", "wraith", "golem"].entries()) { const f = WY.spawn(k, H.x - 5 + i * 2, H.z - 5 - (i & 1) * 2, 5, i === 3, false); f.yaw = 0; f.side = i & 1 ? 1 : -1; }
              const F = WY.G.foes.slice(); let g = 0;
              for (let k = 0; k < 90; k++) { WY.AI.on = k < 8; WY.AI.walk = k < 8 ? [0.1, -1] : null; if (k > 8 && k %% 4 === 0) WY.startAttack && WY.startAttack(); if (k === 50) WY.dodge(); WY.sim(0.1); WY.picture(); WY.drawNow(); if (F.some(f => f.go)) g++; acts.add(H.act);
                r.push([Math.round(H.x * 1000), Math.round(H.z * 1000), Math.round(H.yaw * 1000), H.act, Math.round(H.walkT * 1000), F.map(f => { st.add(f.st); return [f.def.name, Math.round(f.x * 1000), Math.round(f.z * 1000), Math.round(f.yaw * 1000), Math.round(f.hp), f.st, Math.round(f.ph * 1000)]; })]); }
              return [g, [...st].sort(), [...acts].map(String).sort(), JSON.stringify(r)]; })()""" % off))
        self.assertEqual(out[0][0], 0)
        self.assertGreater(out[1][0], 60)
        for seen in ("chase", "wind"):
            self.assertIn(seen, out[0][1])
        self.assertGreater(len(out[0][2]), 2, out[0][2])
        self.assertEqual(out[0][3], out[1][3])

    BODIES = """(() => { WY.STRIDES.off = %s; const H = WY.H, S = WY.strides; WY.G.foes.length = 0; WY.G.t = 50; H.walkT = 0; Object.assign(WY.IDLE, { t: 50, still: 0, name: "", k: 0, next: 5, dice: 7, guard: 0, weary: 0, sit: 0, turn: 0, breath: 0 }); WY.AI.on = true; WY.AI.walk = [0, 0]; for (let k = 0; k < 8; k++) { WY.sim(0.1); WY.picture(); WY.drawNow(); }
      WY.luck(5); const F = ["skeleton", "drowned", "spider"].map((k, i) => { const f = WY.spawn(k, H.x + Math.sin(i * 2.1) * 4, H.z + Math.cos(i * 2.1) * 4, 5, false, false); f.yaw = 0; f.walkT = 0; f.ph = 0; f.side = 1; return f; }); WY.AI.walk = [0, -1];
      let h = 2166136261, n = 0, foes = 0; const g3 = WY.E.g3, up = g3.update; g3.update = (a, m, ...r) => { const hero = S.body() && a === S.body().mh, foe = F.some(f => f.bodyRef && (f.bodyRef.mh === a || (f.bodyRef.pool || []).includes(a)));
        if (hero || foe) { for (let i = 0; i < m.n * 20; i++) h = Math.imul(h ^ m.u8[i], 16777619); n += m.n; if (foe) foes++; } return up.call(g3, a, m, ...r); };
      const go = S.hero.go && S.hero.go.t; for (let k = 0; k < 12; k++) { WY.sim(0.1); WY.picture(); WY.drawNow(); } g3.update = up;
      return [n, h >>> 0, F.map(f => [Math.round(f.x * 1000), Math.round(f.z * 1000)]), foes, (S.hero.go && S.hero.go.t) !== go, F.some(f => f.go)]; })()"""

    def test_other_boxes_draw_what_they_drew(self):
        """the delver and three foes, as they're moved, corner for corner; and a strong computer's do differ, so this would tell"""
        for rung, family, strong in ((8, "pi5", False), (7, "pi5", False), (6, "desktop", False), (4, "pi3", False), (8, "desktop", True)):
            with self.subTest(rung=rung, family=family):
                seen = []
                for off in ("true", "false"):
                    self.open(rung, family)
                    self.drawn()                                               # (the camera there with the delver first, or no foe is in view)
                    seen.append(self.p.value(self.BODIES % off))
                self.assertGreater(seen[0][0], 1000)
                self.assertGreater(seen[0][3], 11, seen)
                self.assertEqual(seen[0][2], seen[1][2])
                self.assertEqual(seen[0][4:], [False, False])
                if strong:
                    self.assertNotEqual(seen[0][1], seen[1][1])
                    self.assertEqual(seen[1][4:], [True, True])
                else:
                    self.assertEqual(seen[0], seen[1])

    def test_a_picture_with_no_step_in_it_changes_nothing(self):
        """nor does drawing one twice, as the fuller look does for the sun's picture of what moves"""
        self.open()
        r = self.p.value("""(() => { WY.AI.on = true; WY.AI.walk = [0, 1]; for (let i = 0; i < 20; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); } const s = () => JSON.stringify([WY.strides.hero.go, WY.G.foes.map(f => f.go && f.go.ph)]), a = s(); for (let i = 0; i < 9; i++) { WY.picture(); WY.drawNow(); } return [a === s(), WY.strides.hero.go.v]; })()""")
        self.assertTrue(r[0])
        self.assertGreater(r[1], 4)
        self.assertLess(self.p.value("JSON.stringify(WY.strides.hero.go).length"), 700)   # (a few numbers, and no more hung on every foe)

    def test_no_jump_from_one_picture_to_the_next(self):
        """standing, off at a run, round about, a blow struck in the middle of a turn, and to a stop: nothing leaps, as it's placed in the world"""
        self.open()
        r = self.p.value("""(() => { const S = WY.strides, H = WY.H, at = [0, 0, 0], M = new Float32Array(16), N = ["head", "handR", "handL", "footR", "footL", "shinR", "shinL"]; let was = null, rate = null, chest = null; const worst = [0, ""], stop = [0, 0], tilt = [0, 0], lean = []; WY.G.foes.length = 0;
          let bank = null; for (let i = 0; i < 260; i++) { const d = i < 20 ? null : i < 80 ? [0, 1] : i < 110 ? [1, 0] : i < 160 ? [-1, 0.2] : null; if (i === 113) { WY.AI.on = false; WY.startAttack(); } WY.AI.on = !!d; WY.AI.walk = d; WY.sim(1 / 60); WY.picture(); WY.drawNow(); const b = S.body().skin; if (!b) continue;
            const free = !H.act || H.act === "walk", now = N.map(n => { S.RIG.where(n, at); return at.slice(); }), g = S.hero.go;
            if (was && free) now.forEach((p, k) => { const l = Math.hypot(p[0] - was[k][0], p[1] - was[k][1], p[2] - was[k][2]); if (l > worst[0]) { worst[0] = l; worst[1] = N[k] + " " + i; } });
            if (was && i > 175) { const l = Math.hypot(now[0][0] - was[0][0], now[0][1] - was[0][1], now[0][2] - was[0][2]); if (l > stop[0]) { stop[0] = l; stop[1] = i; } }
            if (bank != null) { const l = Math.abs(g.tilt - bank); if (l > tilt[0]) { tilt[0] = l; tilt[1] = i; } } bank = g.tilt; lean.push(Math.abs(bank)); was = now; }
          return [worst, stop, tilt, Math.max(...lean), lean[lean.length - 1]]; })()""")
        self.assertGreater(r[0][0], 0.02)
        self.assertLess(r[0][0], 0.3, r)                                       # (a runner's foot coming through goes about 0.2 in a sixtieth)
        self.assertLess(r[1][0], 0.03, r)                                      # (its head, once it's stopping: no jerk at the very end)
        self.assertGreater(r[3], 0.05, r)                                      # (it did lean, into the turn)
        self.assertLess(r[2][0], 0.05, r)                                      # (and is brought upright for the blow, not snapped)
        self.assertLess(r[4], 0.01, r)

    def test_steps_go_on_in_a_new_place(self):
        """its clock starts from nothing there: whoever fought for ten minutes before a gate still walks beyond it"""
        self.open()
        self.p.value("WY.G.foes.length = 0; WY.G.t = 600; WY.startAttack(); for (let i = 0; i < 60; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); } WY.hold(false); WY.go(0); 1")
        self.until("WY.W.kind !== 'town' && WY.den()", 40)
        self.p.value("WY.hold(true); 1")
        r = self.p.value("""(() => { const S = WY.strides, at = [0, 0, 0]; WY.H.inv = 1e6; WY.G.foes.length = 0; let lo = 9, hi = -9; WY.AI.on = true; WY.AI.walk = [0, 1]; for (let i = 0; i < 60; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); if (S.hero.go.v < 2) continue; S.RIG.where("footR", at); lo = Math.min(lo, at[2]); hi = Math.max(hi, at[2]); } return [WY.G.t < 60, lo, hi]; })()""")
        self.assertTrue(r[0])
        self.assertGreater(r[2] - r[1], 0.6, r)
        # and what they ride: nothing it was easing from in the last place is held to
        r = self.p.value("(() => { const R = WY.strides.ridden; R.shows = { fam: 'walk', a: 'idle0', c: 'idle0', k: 0, pa: 'idle0', pc: 'idle0', pk: 0, t0: 590, ease: 0.1 }; R.showsIn = null; WY.D.kin.ride = 'strider'; WY.H.ride = true; for (let i = 0; i < 6; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); } const t = R.shows && R.shows.t0; WY.H.ride = false; WY.D.kin.ride = null; return [t, WY.G.t]; })()")
        self.assertIsNotNone(r[0])
        self.assertLessEqual(r[0], r[1])

    def test_a_mastery_bow_is_held_ready(self):
        """as an ordinary bow is: upright, and still, however fast its owner runs"""
        self.open()
        r = self.p.value("""(() => { const S = WY.strides, st = WY.heroBody().style, at = [0, 0, 0], out = [], from = [WY.H.x, WY.H.z]; WY.G.foes.length = 0; for (const relic of [null, { look: "signal", kind: "bow", col: 0x4ae8ff, size: 1 }]) { const a = []; st.relic = relic; WY.goto(...from); WY.AI.on = true; WY.AI.walk = [0, 1];
            for (let i = 0; i < 40; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); if (i > 20 && S.hero.go.v > 5) { S.RIG.where("handL", at); a.push(at[1]); } } out.push([Math.min(...a), Math.max(...a), a.length]); } st.relic = null; return out; })()""")
        self.assertGreater(min(r[0][2], r[1][2]), 15, r)
        self.assertGreater(r[0][1] - r[0][0], 0.15, r)                          # (an empty hand swings)
        self.assertLess(r[1][1] - r[1][0], 0.12, r)

    def test_a_mastery_weapons_lights_go_on_moving(self):
        """as they do where its body is drawn a mesh a pose"""
        self.open()
        r = self.p.value("""(() => { const S = WY.strides, st = WY.heroBody().style, g3 = WY.E.g3, up = g3.update, seen = [], n = []; WY.G.foes.length = 0; WY.AI.on = false; const b = WY.heroBody();
          for (const kind of ["blade", "axe", "bow", "staff"]) { st.relic = { look: "signal", kind, col: 0x4ae8ff, size: 1 }; if (b.mh) g3.free(b.mh); b.skin = b.lit = b.mh = null; WY.sim(1 / 30); WY.picture(); WY.drawNow(); n.push([b.skin.mesh.n, b.lit.mesh.n, b.skin.mesh.cap - b.lit.mesh.cap]); }
          g3.update = function (a, m, ...q) { const b = S.body(); if (b && a === b.mh) seen.push(m === b.lit.mesh ? 1 : 0); return up.call(this, a, m, ...q); }; for (let i = 0; i < 30; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); } g3.update = up; g3.free(b.mh); st.relic = null; b.skin = b.lit = b.mh = null; return [seen, n]; })()""")
        self.assertEqual(set(r[0]), {0, 1}, r)
        self.assertGreater(sum(1 for a, b in zip(r[0], r[0][1:]) if a != b), 3, r)
        for plain, lit, room in r[1]:                                          # (the two fit the same room on the card)
            self.assertEqual((plain, room), (lit, 0), r[1])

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
        """moved with the body and not a mesh a pose; no more room on the card however long it's worn, and it's given back when looks change"""
        self.open()
        r = self.p.value("""(() => { const S = WY.strides, g3 = WY.E.g3, D = WY.D, up = g3.upload, fr = g3.free; let made = 0; const held = new Set(); g3.upload = function (m, ...a) { const h = up.call(this, m, ...a), b = S.body(); if (b && b.wornM === m) { held.add(h); made++; } return h; }; g3.free = function (h) { held.delete(h); return fr.call(this, h); };   // (the mantles' own: the country makes and frees its own as it's walked)
          const wear = m => { D.gear.mantle = { k: "mantle", m, n: "a mantle", a: [], p: 0, r: 4, lvl: 75, tier: 5 }; WY.recalc(); }, go = n => { for (let i = 0; i < n; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); } };
          WY.G.foes.length = 0; WY.AI.on = false; wear("mine"); go(30); const b = S.body(); if (!b.style.mantle) return ["no mantle"];
          const still = S.cloak.s; WY.AI.on = true; WY.AI.walk = [0, 1]; go(20); const m0 = made; go(60); const more = made - m0, run = S.cloak.s, tris = b.wornM.n, baked = Object.keys(b.h).length, fine = !!b.wornH && Array.from(b.an.now).every(isFinite);
          const at = []; for (let k = 0; k < 18; k++) { wear(["mine", "smith", "wood", "fire", "weave", "summon"][k % 6]); go(3); at.push(held.size); } g3.upload = up; g3.free = fr; return ["ok", still, run, tris, baked, fine, more, at, made]; })()""")
        self.assertEqual(r[0], "ok", r)
        self.assertGreater(r[2], r[1] + 0.2)
        self.assertGreater(r[3], 100)
        self.assertEqual(r[4:6], [0, True])
        self.assertEqual(r[6], 0, r)                                           # (sixty pictures, no new meshes of it)
        self.assertGreaterEqual(r[8], 6, r)
        self.assertLessEqual(max(r[7]), 6, r)                                  # (six looks round and round: the last few kept, the rest given back)
        self.assertEqual(max(r[7][12:]), max(r[7][6:12]), r)


if __name__ == "__main__":
    unittest.main()
