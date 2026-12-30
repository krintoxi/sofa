"""Kharrow's fights and its book: a blow heard by what it lands on, warnings on the ground no smaller than what strikes, a picture of
each thing itself, and the bag, abilities, skills, map and delver as the pages of one book."""
import unittest

from tests import test_box_wyrd_menus as menus

KIT = """window.tap = k => { for (const type of ["keydown", "keyup"]) dispatchEvent(new KeyboardEvent(type, { key: k, bubbles: true })); };
window.box = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
/* a mesh that only remembers where its corners went */
window.paper = () => { const m = { s: [0, 0, 0], n: 0, cap: 1e9, at: [], v(r, g, b, a) { m.at.push([m.s[0], m.s[2], r, g, b, a]); m.n++; } }; return m; }; 1"""


@unittest.skipUnless(menus.chrome(), "no Chrome here")
class WyrdFights(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until, middle, mouse, click = menus.WyrdMenus.until, menus.WyrdMenus.middle, menus.WyrdMenus.mouse, menus.WyrdMenus.click

    def ready(self, size="tv", full=False):
        menus.SIZES.setdefault("upright", (375, 667, 2, True)); menus.SIZES.setdefault("tablet", (1024, 768, 1, True))
        menus.WyrdMenus.open(self, size, full)
        self.assertEqual(self.p.value(KIT), 1)

    # ---- blows
    def test_a_blow_sounds_of_what_it_lands_on_and_a_crowd_makes_one_sound(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, G = W.G, out = {}; W.hold(true); W.goto(3, 30); const at = (k, n) => { G.foes.length = 0; for (let i = 0; i < n; i++) { const f = W.spawn(k, H.x + (i - n / 2) * 0.4, H.z + 1.4, 30, false, false); f.hp = f.hpMax = 1e6; f.st = "chase"; } };
          const blow = (k, n) => { at(k, n); H.act = null; H.cdA = 0; H.yaw = 0; W.press("a"); let got = []; for (let i = 0; i < 60 && !got.length; i++) { W.heard(true); W.sim(1 / 60); got = W.heard(false).filter(s => /^(b|m)-/.test(s)); } return got; };
          for (const [k, n] of [["spider", 1], ["skeleton", 1], ["golem", 1], ["wraith", 1], ["bat", 6]]) out[k] = blow(k, n); return out; })()""")
        for k, of in (("spider", "shell"), ("skeleton", "bone"), ("golem", "iron"), ("wraith", "air"), ("bat", "flesh")):
            self.assertEqual(r[k][:2], ["b-blade", "m-" + of], r)
        self.assertEqual(len(r["bat"]), 2, r)                                 # (six struck in one step: heard once)

    def test_every_sound_asked_for_is_one_the_game_has(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, fx = W.synth.fx, want = []; for (const k of ["blade", "axe", "bow", "staff"]) want.push("b-" + k); for (const o of ["flesh", "shell", "bone", "iron", "pulp", "air"]) want.push("m-" + o, "d-" + o);
          want.push("w-blade", "w-axe", "grip", "keen", "rear", "gather", "boom", "loose"); const of = [...Object.values(W.FOES || {}), ...Object.values(W.BOSSES || {})].filter(f => !f.of).map(f => f.name); return [want.filter(n => !fx[n]), of]; })()""")
        self.assertEqual(r, [[], []])

    def test_a_foe_drawing_back_is_heard_but_not_with_a_power_up(self):
        self.ready()
        go = """(() => { const W = WY, H = W.H; W.hold(true); H.inv = 1e6; const f = W.spawn("skeleton", H.x + 1, H.z + 1, 30, false, false); f.hp = f.hpMax = 1e6; W.heard(true); W.sim(4); return W.heard(false).filter(s => s === "rear").length; })()"""
        self.p.value("WY.goto(3, 30); WY.G.foes.length = 0; 1")
        self.assertGreater(self.p.value(go), 0)
        self.p.value("WY.hold(false); WY.go(2); 1")
        self.until("WY.W.fi === 2 && !!WY.boss()")
        self.p.value("(() => { WY.hold(true); const b = WY.boss(); b.st = 'idle'; b.cd = 1; WY.H.inv = 1e6; WY.sim(0.5); return 1; })()")
        self.assertEqual(self.p.value(go), 0)

    def test_a_blow_shakes_the_controller_that_is_played_with_and_nothing_else(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, G = W.G, P = window.SofaPad, was = [P.rumble, P.kind], out = []; let n = 0, kind = "xbox"; P.rumble = () => { n++; }; P.kind = () => kind; W.hold(true); W.goto(3, 30);
          const blow = inHand => { n = 0; G.foes.length = 0; const f = W.spawn("golem", H.x, H.z + 1.4, 30, false, false); f.hp = f.hpMax = 1e6; H.act = null; H.cdA = 0; H.yaw = 0; H.inv = 1e6; W.press("a"); W.HAND.pad = inHand; W.sim(0.6); return n; };
          out.push(blow(true) > 0); W.save.opts.rumble = 0; out.push(blow(true)); W.save.opts.rumble = 1; out.push(blow(false)); kind = "touch"; out.push(blow(true)); [P.rumble, P.kind] = was; return out; })()""")
        self.assertEqual(r, [True, 0, 0, 0])

    def test_sounds_a_browser_holds_back_dont_pile_up(self):
        """held back till a key or a click, they'd all wait for ever: hours of them, then all at once"""
        self.ready()
        r = self.p.value("""(() => { const W = WY, S = W.synth, was = [S.ac, S.play], out = []; let n = 0; S.play = () => { n++; }; for (const state of ["suspended", "running", "suspended"]) { S.ac = { state }; n = 0; for (let i = 0; i < 50; i++) { W.sfxAt("hit", W.H.x, W.H.z); W.menu.show("bag"); W.menu.focus(i % 5); W.menu.back(); } out.push(n); } [S.ac, S.play] = was; return out; })()""")
        self.assertLessEqual(r[0], 3)
        self.assertGreaterEqual(r[1], 50)
        self.assertLessEqual(r[2], 3)

    def test_a_real_key_wakes_the_sound(self):
        self.ready()
        self.p.value("WY.hold(false); WY.press('a'); 1")                      # (asked for with no key pressed: the browser may hold it back)
        self.until("!!WY.synth.ac")
        before = self.p.value("[WY.synth.ac.state, !!(navigator.userActivation && navigator.userActivation.hasBeenActive)]")
        for kind in ("rawKeyDown", "keyUp"):
            self.p.call("Input.dispatchKeyEvent", {"type": kind, "key": "j", "code": "KeyJ", "windowsVirtualKeyCode": 74})
        self.until("WY.synth.ac.state === 'running'", 20)
        n = self.p.value("(() => { const S = WY.synth, was = S.play; let n = 0; S.play = () => { n++; }; for (let i = 0; i < 20; i++) WY.sfxAt('hit', WY.H.x, WY.H.z); S.play = was; return n; })()")
        self.assertEqual(n, 20, before)

    # ---- warnings
    def test_a_warning_is_as_big_as_what_strikes(self):
        self.ready()
        # a lesser foe's: the arc it can hit in, 0.95 either side of where it faces
        r = self.p.value("""(() => { const W = WY, m = paper(); W.hold(true); W.goto(3, 30); const f = W.spawn("skeleton", W.H.x, W.H.z + 5, 30, false, false); f.yaw = 0; f.st = "wind"; f.windT = 0.5; f.t = 0.25; W.fxComing(m, f, 0);
          return [m.n, Math.max(...m.at.map(q => Math.abs(Math.atan2(q[0] - f.x, q[1] - f.z)))), m.at.every(q => q[2] === 255 && q[3] < 90)]; })()""")
        self.assertEqual(r[0], 216)                                           # (as many corners as ever: a Pi draws these too)
        self.assertAlmostEqual(r[1], 0.95, 2)
        self.assertTrue(r[2])
        # a power's charge: it strikes within its own size and 1.2, so whoever's edge is out of the red is out of its way
        self.p.value("WY.hold(false); WY.go(2); 1")
        self.until("WY.W.fi === 2 && !!WY.boss()")
        r = self.p.value("""(() => { const W = WY, H = W.H, b = W.boss(), m = paper(); W.hold(true); W.runPath(m, 0, 0, 0, b, 10, 0.5, 90); const wide = Math.max(...m.at.map(q => q[0])), far = Math.max(...m.at.map(q => q[1]));
          return [wide + H.r - (b.r + 1.2), far + H.r - (10 + b.r + 1.2)]; })()""")
        for q in r:
            self.assertAlmostEqual(q, 0, 2)

    def test_the_flat_picture_shows_the_shape_of_a_warning(self):
        self.ready()
        self.p.value("WY.hold(false); WY.go(8); 1")
        self.until("WY.W.fi === 8 && !!WY.boss()")
        r = self.p.value("""(() => { const W = WY, G = W.G, H = W.H, b = W.boss(); if (W.E.mode !== "flat") return null; W.hold(true); G.foes.length = 0; G.tele.length = 0; const P = [0, 0, 0], cv = W.E.flat.canvas || W.E.flat.ctx.canvas, c = cv.getContext("2d");
          const red = (x, z) => { W.updateCam(1 / 60); W.drawNow(); W.E.flat.project(x, W.W.h(x, z), z, P); const a = c.getImageData(P[0] | 0, P[1] | 0, 1, 1).data; return a[0] - (a[1] + a[2]) / 2; };
          const a0 = [red(H.x + 3, H.z - 2), red(H.x - 3, H.z - 2)]; G.tele.push({ kind: "cone", x: H.x, z: H.z - 2, r: 6, ang: Math.PI / 2, arc: 1.2, t: 0.2, dur: 1, dmg: 1, owner: b }); return a0.concat([red(H.x + 3, H.z - 2), red(H.x - 3, H.z - 2)]); })()""")
        if r is None:
            self.skipTest("this machine draws it in 3D")
        self.assertGreater(r[2] - r[0], 30, r)                                # (red where it will strike…)
        self.assertLess(abs(r[3] - r[1]), 12, r)                              # (…and not behind it)

    def test_a_charge_is_red_from_its_first_moment_till_it_runs(self):
        """a blow on a power stops its clock a moment, not its warning's: the ground must not go dark between the two"""
        self.ready()
        self.p.value("WY.hold(false); WY.go(2); 1")
        self.until("WY.W.fi === 2 && !!WY.boss()")
        r = self.p.value("""(() => { const W = WY, G = W.G, H = W.H, b = W.boss(); if (W.E.mode !== "flat") return null; W.hold(true); G.foes.length = 0; G.foes.push(b); G.tele.length = 0; b.x = H.x; b.z = H.z - 6; H.inv = 1e6; b.st = "idle"; b.t = 0; b.cd = 0; b.step = b.def.moves.indexOf("charge"); const P = [0, 0, 0], cv = W.E.flat.canvas || W.E.flat.ctx.canvas, c = cv.getContext("2d");
          for (let i = 0; i < 90 && !(b.st === "move" && b.move === "charge"); i++) W.sim(1 / 60); if (b.move !== "charge") return "no charge"; H.x += 4.5; let dark = 0, n = 0, back = 0; const red = l => { const x = b.x + Math.sin(b.cy) * l, z = b.z + Math.cos(b.cy) * l; W.E.flat.project(x, W.W.h(x, z), z, P); const a = c.getImageData(P[0] | 0, P[1] | 0, 1, 1).data; return a[0] - (a[1] + a[2]) / 2; };
          while (b.t < b.wait && n < 200) { H.x = b.x + 5; if (n === 20 || n === 34) b.stop = 0.1; W.sim(1 / 60); W.updateCam(1 / 60); n++; if (b.t < b.wait) { b.st = "idle"; W.drawNow(); const bare = [red(2.4), red(-1.1)]; b.st = "move"; W.drawNow(); if (red(2.4) - bare[0] < 25) dark++; if (red(-1.1) - bare[1] < 25) back++; } } return [n > 50, dark, back]; })()""")
        if r is None:
            self.skipTest("this machine draws it in 3D")
        self.assertEqual(r[:2], [True, 0], r)

    def test_a_warning_that_goes_on_past_the_eye_is_still_red(self):
        """one corner of it behind the eye, and the flat picture left the whole of it out: a long charge, a wide disc, a ring, a fan"""
        self.ready()
        self.p.value("WY.hold(false); WY.go(2); 1")
        self.until("WY.W.fi === 2 && !!WY.boss()")
        r = self.p.value("""(() => { const W = WY, G = W.G, H = W.H, b = W.boss(); if (W.E.mode !== "flat") return null; W.hold(true); G.foes.length = 0; G.tele.length = 0; const P = [0, 0, 0], cv = W.E.flat.canvas || W.E.flat.ctx.canvas, c = cv.getContext("2d"), out = {};
          const red = (x, z) => { W.updateCam(1 / 60); W.drawNow(); W.E.flat.project(x, W.W.h(x, z), z, P); const a = c.getImageData(P[0] | 0, P[1] | 0, 1, 1).data; return a[0] - (a[1] + a[2]) / 2; }, seen = (x, z) => !!W.E.flat.project(x, W.W.h(x, z), z, P);
          b.x = H.x - 4; b.z = H.z - 6; b.st = "move"; b.move = "charge"; b.cy = 0; b.wait = 0.85; b.t = 0.4; for (const len of [10, 40]) { b.len = len; out["charge" + len] = [red(b.x, b.z + 2.4), seen(b.x, b.z + len)]; } b.st = "idle"; b.move = "";
          const x = H.x + 3, z = H.z - 2, bare = red(x, z), o = { x, z: H.z - 6, t: 0.3, dur: 1, dmg: 1, owner: b }; for (const far of [0, 1]) for (const [k, q] of [["disc", { r: far ? 40 : 6 }], ["ring", { r: 2, r2: far ? 40 : 6 }], ["cone", { r: far ? 40 : 6, ang: 0, arc: 1 }]]) { G.tele.length = 0; G.tele.push(Object.assign({ kind: k }, o, q)); out[k + far] = [red(x, z) - bare, seen(x, o.z + (far ? 40 : 6))]; } return out; })()""")
        if r is None:
            self.skipTest("this machine draws it in 3D")
        for k in ("charge40", "disc1", "ring1", "cone1"):
            self.assertFalse(r[k][1], (k, r))                                 # (its far side is behind the eye…)
        for k, q in r.items():
            self.assertGreater(q[0], 25, (k, r))                              # (…and it's as red as one that isn't)

    def test_a_charge_that_ends_in_the_rock_is_red_all_the_way(self):
        """past a room's wall the ground climbs above the eye: the flat picture's warning went up with it, and folded over itself"""
        self.ready()
        self.p.value("WY.hold(false); WY.go(2); 1")
        self.until("WY.W.fi === 2 && !!WY.boss()")
        r = self.p.value("""(() => { const W = WY, G = W.G, H = W.H, w = W.W, b = W.boss(); if (W.E.mode !== "flat") return null; W.hold(true); G.foes.length = 0; G.foes.push(b); G.tele.length = 0; const P = [0, 0, 0], cv = W.E.flat.canvas || W.E.flat.ctx.canvas, c = cv.getContext("2d");
          const z0 = H.z, h = w.h, y = h(H.x, H.z); b.x = H.x; b.z = z0 - 6; b.cy = 0; b.move = "charge"; b.wait = 0.85; b.t = 0.02; w.h = (x, z) => z < z0 + 1.5 ? y : y + Math.min(15, (z - z0 - 1.5) ** 2 * 0.16); H.y = y;
          const red = l => { W.E.flat.project(b.x, y, b.z + l, P); const a = c.getImageData(P[0] | 0, P[1] | 0, 1, 1).data; return a[0] - (a[1] + a[2]) / 2; }, bad = []; let n = 0;
          H.z = z0 + 2; H.y = y; for (let i = 0; i < 40; i++) W.updateCam(1 / 30);
          for (let len = 12; len < 18; len += 0.1) { b.len = len; b.st = "idle"; W.drawNow(); const bare = [red(-1.1), red(2.4), red(4)]; b.st = "move"; W.drawNow(); const now = [red(-1.1), red(2.4), red(4)]; n++; if (now.some((v, i) => v - bare[i] < 25)) bad.push([+len.toFixed(1), now, bare]); }
          w.h = h; return { n, bad: bad.length, first: bad.slice(0, 2) }; })()""")
        if r is None:
            self.skipTest("this machine draws it in 3D")
        self.assertGreater(r["n"], 50)
        self.assertEqual(r["bad"], 0, r)

    def test_on_a_hillside_a_warning_lies_on_the_slope(self):
        """the open country climbs 4 m in a warning's reach: the flat picture's warning goes up it, not into the hill"""
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, w = W.W; if (W.E.mode !== "flat") return null; W.hold(true); const P = [0, 0, 0], h = w.h; H.y = h(H.x, H.z); let worst = 0, n = 0;
          for (let i = 0; i < 40; i++) W.updateCam(1 / 30); w.h = (x, z) => H.y + Math.max(0, H.z - z) * 0.3; for (let d = 0.5; d < 13.5; d += 0.5) { const at = W.flatAt(H.x, H.z - d); if (!at) continue; n++; W.E.flat.project(H.x, w.h(H.x, H.z - d), H.z - d, P); worst = Math.max(worst, Math.abs(at[0] - P[0]), Math.abs(at[1] - P[1])); } w.h = h; return [!!w.over, n > 20, worst]; })()""")
        if r is None:
            self.skipTest("this machine draws it in 3D")
        self.assertEqual(r, [True, True, 0])

    def test_with_a_wall_at_their_back_the_delver_is_still_in_the_picture(self):
        """the eye is brought in close there: their feet stay above the row of skills, and what's before them is seen"""
        self.ready()
        if self.p.value("WY.E.mode") != "gl":
            self.skipTest("this machine draws it in 2D, where the eye stays where it is")
        self.p.value("WY.save.opts.view = 'orbit'; WY.hold(false); WY.go(2); 1")
        self.until("WY.W.fi === 2 && !!WY.boss()")
        r = self.p.value("""(() => { const W = WY, H = W.H, w = W.W, e = W.eye, C = W.CAM, out = []; W.hold(true); W.G.foes.length = 0; const x0 = H.x, z0 = H.z - 7;
          const at = (x, y, z) => { const d = [x - e.x, y - e.y, z - e.z], f = [e.tx - e.x, e.ty - e.y, e.tz - e.z], l = Math.hypot(...f), h = Math.hypot(f[0], f[2]) / l; for (let i = 0; i < 3; i++) f[i] /= l; const u = [-f[0] * f[1] / h, h, -f[2] * f[1] / h], dot = v => d[0] * v[0] + d[1] * v[1] + d[2] * v[2]; return dot(f) < 0.3 ? 9 : 0.5 - dot(u) / dot(f) / Math.tan(e.fov / 2) / 2; };
          for (const h of [1, 0.5]) for (let k = 0; k < 12; k++) { const a = k * Math.PI / 6, sx = Math.sin(a), sz = Math.cos(a); let x = x0, z = z0, n = 0; if (!w.inside(x, z, 0.06)) continue; while (w.inside(x + sx * 0.4, z + sz * 0.4, 0.06) && n++ < 60) { x += sx * 0.4; z += sz * 0.4; }
            H.x = x; H.z = z; H.y = w.h(x, z); W.cam(h, a); for (let i = 0; i < 80; i++) W.updateCam(1 / 30); if (Math.abs(Math.hypot(e.x - C.fx, e.z - C.fz) - C.eye[1]) + Math.abs(e.y - C.fy - C.eye[0]) > 0.7) out.air = 1; out.push([C.pull, at(x, H.y + 0.1, z), at(x, H.y + 1.75, z), at(x - sx * 9, H.y + 3.3, z - sz * 9)]); }
          // turned from the wall in a moment, the eye comes down to its line and never drops
          const a = Math.atan2(H.x - x0, H.z - z0); let worst = 0, o = null; W.cam(1, a); for (let i = 0; i < 120; i++) W.updateCam(1 / 60); for (let i = 0; i < 90; i++) { if (i < 9) W.cam(1, a + (i + 1) * 0.3); W.updateCam(1 / 60); if (o != null && i > 9) worst = Math.max(worst, o - e.y); o = e.y; }
          return { at: out, air: !!out.air, worst }; })()""")
        self.assertFalse(r["air"], "the air underground is measured from where the eye isn't")
        self.assertLess(r["worst"], 0.4)
        r = r["at"]
        self.assertGreater(len(r), 12)
        self.assertLess(min(q[0] for q in r), 0.5, "no wall was near enough to try it")
        self.assertLess(max(q[1] for q in r), 0.92, r)
        self.assertGreater(min(q[2] for q in r), 0.03, r)
        self.assertGreater(min(q[3] for q in r), 0.07, r)                          # (a power nine paces off: its head under its name)

    # ---- pictures
    def test_each_thing_has_a_picture_of_itself(self):
        self.ready()
        r = self.p.value("""(async () => { const W = WY, D = W.D, all = []; for (const k of ["blade", "axe", "bow", "staff"]) for (let t = 0; t < 6; t++) all.push(W.itemPic({ k: "weapon", kind: k, tier: t, r: 0 })); for (const k of ["helm", "chest", "gloves", "boots", "ring", "charm"]) for (let t = 0; t < 6; t++) all.push(W.itemPic({ k, tier: t, r: 0 }));
          for (const s of ["ore", "bars", "logs", "cloth"]) for (let t = 0; t < 6; t++) all.push(W.stuffPic(s, t)); for (const c of W.WR.KIN) all.push(W.stuffPic("kin", c.id)); for (const s of ["flask", "pack"]) all.push(W.stuffPic(s));
          const cv = document.createElement("canvas"), g = cv.getContext("2d", { willReadFrequently: true }), bad = []; cv.width = cv.height = 52; for (const p of all) { if (!p.src) W.bakePic(p); const i = new Image(); i.src = p.src; await i.decode(); g.clearRect(0, 0, 52, 52); g.drawImage(i, 0, 0, 52, 52); const a = g.getImageData(0, 0, 52, 52).data; let n = 0, lit = 0; for (let k = 3; k < a.length; k += 4) if (a[k] > 60) { n++; if (a[k - 3] + a[k - 2] + a[k - 1] > 90) lit++; } if (n < 100 || lit < n * 0.3) bad.push([p.key, n, lit]); }
          return [all.length, new Set(all.map(p => p.src)).size, bad]; })()""")
        self.assertEqual(r[2], [])
        self.assertEqual(r[1], r[0], r)

    def test_the_bag_fills_with_pictures_and_they_never_pile_up(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D; W.hold(false); D.bag.length = 0; for (let i = 0; i < 30; i++) D.bag.push(W.makeItem(["weapon", "helm", "chest", "gloves", "boots", "ring", "charm"][i % 7], i % 6, 20, i % 5)); W.menu.show("bag"); return document.querySelectorAll("#baggrid img.emblem").length; })()""")
        self.assertEqual(r, 30)
        self.assertEqual(self.p.value("getComputedStyle(document.querySelector('#baggrid img.emblem')).pointerEvents"), "none")   # (a press on it is the slot's, never the start of a drag)
        self.until("[...document.querySelectorAll('#baggrid img.emblem')].every(i => i.src.length > 500)", 20)
        r = self.p.value("(() => { const W = WY, R = W.WR.SETS; for (let i = 0; i < 6; i++) for (let r = 0; r < 5; r++) for (const k of ['ring', 'charm', 'helm', 'boots', 'gloves', 'chest']) for (const kind of ['blade', 'axe']) { W.bakePic(W.itemPic({ k, tier: i, r })); W.bakePic(W.itemPic({ k: 'weapon', kind, tier: i, r })); } return [W.PICS.size, [...W.PICS.values()].filter(p => p.src).length]; })()")
        self.assertLessEqual(r[0], 220, r)

    # ---- the book
    def test_the_book_turns_its_pages_by_every_hand(self):
        self.ready()
        at = "WY.menu.at"
        self.p.value("tap('b'); 1")                                          # (B opens it, at the bag)
        self.assertEqual(self.p.value(at), "bag")
        seen = [self.p.value("(() => { tap('PageDown'); return WY.menu.at; })()") for _ in range(5)]
        self.assertEqual(seen, ["arts", "skills", "map", "self", "bag"])
        self.assertEqual(self.p.value("(() => { tap('PageUp'); return WY.menu.at; })()"), "self")
        self.assertEqual(self.p.value("(() => { tap('Escape'); return [WY.menu.at, document.getElementById('book').classList.contains('hidden')]; })()"), [None, True])
        self.assertEqual(self.p.value("(() => { tap('m'); const a = WY.menu.at; tap('m'); return [a, WY.menu.at]; })()"), ["map", None])
        # from the pause menu it goes back there, whatever page was turned to
        self.assertEqual(self.p.value("(() => { WY.press('start'); WY.menu.focus(WY.menu.items().findIndex(e => e.dataset.do === 'skills')); WY.menu.button('a', 'press'); tap('MediaFastForward'); const a = WY.menu.at; tap('Escape'); return [a, WY.menu.at]; })()"), ["map", "pause"])
        # arrows alone: up from the top row to the tabs, along them, and down again
        r = self.p.value("(() => { WY.menu.show('bag'); WY.menu.focus(8); const h = () => document.getElementById('book').classList.contains('held'), o = []; for (const k of ['ArrowUp', 'ArrowUp', 'ArrowRight', 'ArrowRight', 'ArrowDown', 'ArrowRight']) { tap(k); o.push([WY.menu.at, h(), WY.menu.i]); } return o; })()")
        self.assertEqual(r, [["bag", False, 2], ["bag", True, 2], ["arts", True, 0], ["skills", True, 0], ["skills", False, 0], ["skills", False, 1]])
        self.click("#book [data-tab=map]")
        self.assertEqual(self.p.value(at), "map")

    def test_with_the_tabs_held_nothing_on_the_page_is_done(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, h = () => document.getElementById("book").classList.contains("held"), lit = () => document.querySelectorAll("#bag .item.on").length, out = []; W.menu.show("bag"); W.menu.focus(2); const n = D.bag.length; tap("ArrowUp"); tap("k"); out.push([h(), D.bag.length - n, lit()]);
          W.menu.focus(9); out.push([h(), lit(), W.menu.i]); tap("k"); out.push(D.bag.length - n); return out; })()""")
        self.assertEqual(r, [[True, 0, 0], [False, 1, 9], -1])                # (a pointer on a piece lets go of the tabs: then it's the piece's turn)
        # Abilities opens on the weapon in the hand, whatever was looked at last
        r = self.p.value("""(() => { const W = WY; W.menu.show("arts"); W.menu.focus(12); W.menu.button("a", "press"); const other = document.getElementById("artKind").textContent; tap("b"); W.hold(true); tap("b"); return [other, W.menu.at, document.getElementById("artKind").textContent]; })()""")
        self.assertEqual(r, ["Axe", "arts", "Blade, in your hand"])

    def test_the_tabs_lie_clear_of_the_page_on_every_screen(self):
        for size in ("tv", "phone", "upright", "tablet"):
            self.ready(size)
            for page in ("bag", "arts", "skills", "map", "self"):
                r = self.p.value("""(() => { WY.menu.show("%s"); const S = document.getElementById("%s"), T = box(document.getElementById("book")), v = box(document.getElementById("view")), hit = [], clear = e => { const b = box(e); if (b[2] > b[0] && b[0] < T[2] - 1 && b[2] > T[0] + 1 && b[1] < T[3] - 1 && b[3] > T[1] + 1) hit.push(e.id || e.className); };
                  for (const e of S.querySelectorAll(".item, h2, .held, .sofa-tbtn, .slab")) clear(e); return [hit, T[0] >= v[0] && T[2] <= v[2] + 1 && T[1] >= v[1], document.querySelectorAll("#book .dt.on").length]; })()""" % (page, page))
                self.assertEqual(r, [[], True, 1], (size, page))

    def test_the_map_names_its_places_and_points_the_way_to_one(self):
        self.ready()
        self.p.value("WY.goto(-60, 90); WY.D.gates.push(2); 1")
        r = self.p.value("""(() => { const W = WY; W.menu.show("map"); const L = W.CHART.list, d = L.map(q => Math.hypot(q.x - W.H.x, q.z - W.H.z)), rows = document.querySelectorAll("#maplist .item").length; W.menu.focus(3); W.menu.button("a", "press"); const m = W.CHART.mark; return [L.length, rows, d.every((x, i) => !i || x >= d[i - 1]), m.x === L[3].x && m.z === L[3].z, L.some(q => q.say === "it knows you")]; })()""")
        self.assertEqual(r, [19, 19, True, True, True])                       # (Brinkstead and the way home to it, the Maw, ten wells, five gates and the Thornhollow)
        # it's drawn: the land's colours, not one flat one
        self.assertGreater(self.p.value("(() => { WY.mapDraw(); const c = document.getElementById('mapc'), a = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, s = new Set(); for (let i = 0; i < a.length; i += 4 * 997) s.add((a[i] >> 4) * 256 + (a[i + 1] >> 4) * 16 + (a[i + 2] >> 4)); return s.size; })()"), 25)
        # there: it points no more; and a floor has a map of its own
        self.p.value("(() => { WY.menu.back(); WY.menu.at && WY.menu.back(); const m = WY.CHART.mark; WY.goto(m.x + 1, m.z + 4); return 1; })()")
        self.until("!WY.CHART.mark", 10)
        was = self.p.value("WY.CHART.at")
        self.p.value("WY.go(4); 1")
        self.until("WY.W.fi === 4 && WY.W.kind !== 'town'")
        self.assertNotEqual(self.p.value("(() => { WY.menu.show('map'); return WY.CHART.at; })()"), was)
        self.assertIn("Waystone to Brinkstead", self.p.value("WY.CHART.list.map(q => q.name)"))

    def test_a_mark_is_one_delvers_own(self):
        self.ready()
        self.p.value("(() => { const W = WY; W.menu.show('map'); W.menu.focus(5); W.menu.button('a', 'press'); W.menu.back(); return 1; })()")
        self.assertTrue(self.p.value("!!WY.CHART.mark"))
        self.p.value("WY.begin()")
        self.assertIsNone(self.p.value("WY.CHART.mark"))


if __name__ == "__main__":
    unittest.main()
