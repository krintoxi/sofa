"""Kharrow's delver, cared for: weapons with a shape for each metal, held as they're held; what a delver has earned, worn; faces and
hair to choose from near to; how they stand and what they do when left alone; and the screen that shows it. A strong computer's:
a Pi keeps the body, the weapons and the stillness it had."""
import json
import unittest

from tests import test_box_wyrd_menus as menus

KIT = """window.strong = on => { WY.E.probe.family = on ? "desktop" : "pi5"; WY.recalc(); return WY.heroBody(true); };
window.arm = (kind, tier, r, up) => { const it = WY.makeItem("weapon", tier, 40, r == null ? 2 : r, kind); it.up = up | 0; WY.D.gear.weapon = it; WY.recalc(); return WY.heroBody(true); };
window.tris = () => { const b = WY.heroBody(false); return b.skin ? b.skin.mesh.n / 3 : 0; }; 1"""


@unittest.skipUnless(menus.chrome(), "no Chrome here")
class WyrdDelver(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until = menus.WyrdMenus.until
    mouse = menus.WyrdMenus.mouse

    def ready(self, level=34, rung=8, small=False):
        """small: a little picture, for what's drawn many times over: a machine with no graphics chip (GitHub's) draws every corner of it itself"""
        menus.WyrdMenus.open(self, "tv", rung)
        if small:
            self.p.call("Emulation.setDeviceMetricsOverride", {"width": 256, "height": 144, "deviceScaleFactor": 1, "mobile": False})
            self.until("WY.E.size()[1] <= 200")
            self.p.value("WY.hold(true); 1")
        self.p.value("WY.E.gov.lock = true; WY.menu.hide(); WY.level(%d); WY.goto(3, 30); 1" % level)
        self.assertEqual(self.p.value(KIT), 1)

    def tearDown(self):
        self.assertEqual(self.p.value("WY.E.g3 ? WY.E.g3.gl.getError() : 0"), 0)

    def test_each_weapon_has_a_shape_of_its_own_and_a_pi_keeps_what_it_had(self):
        self.ready(small=True)
        self.p.value("strong(true); 1")
        seen = [self.p.value("(() => { const b = arm('%s', %d); WY.G.t += 0.1; WY.drawNow(); return ['%s', %d, b.style.arm && b.style.arm.n, tris()]; })()" % (k, t, k, t)) for k in ("blade", "axe", "bow", "staff") for t in range(6)]
        self.assertEqual(len({s[2] for s in seen}), 24, seen)
        for s in seen:
            self.assertTrue(4000 < s[3] < 13000, s)
        # a mark on it for each temper, and nothing more than that
        n = self.p.value("[0, 1, 5].map(up => { arm('blade', 3, 2, up); WY.G.t += 0.1; WY.drawNow(); return tris(); })")
        self.assertEqual([n[1] - n[0], n[2] - n[0]], [4, 20])
        pi = self.p.value("(() => { strong(false); const s = arm('blade', 3, 2, 5).style; return [s.arm, s.deeds, s.near, s.suit]; })()")
        self.assertEqual(pi, [None, None, None, 0])

    def test_what_is_earned_is_worn_and_an_older_delver_has_it_too(self):
        self.ready()
        r = self.p.value("""(() => { const D = WY.D, T = WY.WR.TOTAL; strong(true); D.cleared = [1, 0, 1]; D.hollow = 0; D.sk = { mine: T[50], smith: T[20], wood: T[19], fire: 0, weave: 0, summon: 0 }; delete D.look.face; delete D.look.beard;
          const a = WY.deeds(D); D.cleared = { 5: 1 }; D.hollow = 2; const b = WY.deeds(D); return [a.l, a.c, a.b, b.l, WY.heroBody(true).style.near]; })()""")
        self.assertEqual(r, [5, "210000", 3, 96, [0, 0]])
        # looked at again only when something is won: a little xp makes no new body of them
        self.assertTrue(self.p.value("(() => { const k = () => JSON.stringify(WY.delverStyle(WY.D)), a = k(); WY.D.sk.mine += 1; WY.D.xp += 1; WY.D.kills++; return a === k(); })()"))
        # the first time a lair is won they're told what they have of it, and it's on them; not the second
        r = self.p.value("""(() => { const W = WY, D = W.D, G = W.G; D.cleared = {}; D.hollow = 0; const win = () => { G.toasts.length = 0; const f = W.spawn("spider", W.H.x + 6, W.H.z + 6, 5, false, false), x = W.W.exit; f.boss = true; W.W.exit = x || { hidden: true, sealed: true }; W.killFoe(f);
          return [G.toasts.some(t => /at your belt/.test(t.text)), W.heroBody(false).style.deeds.l]; }; return [win(), win()]; })()""")
        self.assertEqual([r[0][0], r[1][0]], [True, False])
        self.assertGreater(r[0][1], 0)

    def test_they_stand_as_themselves_and_a_step_ends_whatever_they_were_at(self):
        self.ready()
        # each thing they do is whole: every key names the same joints, from the start to the end
        self.assertEqual(self.p.value("Object.keys(WY.MOMENTS).filter(n => { const K = WY.MOMENTS[n].keys, j = Object.keys(K[0][1]).sort().join(); return K[0][0] !== 0 || K[K.length - 1][0] !== 1 || K.some((k, i) => Object.keys(k[1]).sort().join() !== j || i && k[0] < K[i - 1][0]); })"), [])
        r = self.p.value("""(() => { const W = WY, I = W.IDLE; strong(true); arm("blade", 2); W.G.foes.length = 0; const st = W.heroBody(false).style, kept = JSON.stringify([W.H.x, W.H.z, W.H.hp, W.D.xp, W.D.coin]), dice = Math.random; let rolled = 0, did = new Set(), worst = 0, was = null; Math.random = () => { rolled++; return dice(); };
          const go = (n, moving) => { for (let i = 0; i < n; i++) { W.G.t += 1 / 30; const P = W.idlePose(st, !!moving); if (I.name) did.add(I.name); const now = {}; for (const k in P) if (k !== "handR" && P[k].length === 3) now[k] = P[k].slice(); if (was) for (const k in now) for (let a = 0; a < 3; a++) worst = Math.max(worst, Math.abs(now[k][a] - (was[k] ? was[k][a] : 0))); was = now; } };
          go(30 * 48); const early = I.sit; go(30 * 12); const sat = I.sit; go(20, true); Math.random = dice; return { did: did.size, early, sat, up: I.sit, still: I.still, name: I.name, rolled, worst, same: kept === JSON.stringify([W.H.x, W.H.z, W.H.hp, W.D.xp, W.D.coin]) }; })()""")
        self.assertGreaterEqual(r["did"], 3, r)
        self.assertLess(r["early"], 0.02, r)
        self.assertGreater(r["sat"], 0.95, r)
        self.assertLess(r["up"], 0.05, r)
        self.assertEqual([r["still"], r["rolled"], r["same"]], [0, 0, True], r)     # (none of the game's own luck is spent on it)
        self.assertLess(r["worst"], 0.5, r)      # (nothing jumps from one picture to the next, getting up in a hurry at 30 a second the quickest of it; the wrist, that spins a blade, apart)
        # on guard with something after them, bowed when nearly done for
        r = self.p.value("""(() => { const W = WY, I = W.IDLE, st = W.heroBody(false).style, go = () => { for (let i = 0; i < 60; i++) { W.G.t += 1 / 30; W.idlePose(st, false); } }; W.H.hp = 5; go(); const w = I.weary; W.H.hp = W.S.hpMax; const f = W.spawn("spider", W.H.x + 3, W.H.z, 5, false, false); f.st = "chase"; go(); const g = I.guard; W.G.foes.length = 0; go(); return [w, g, I.guard]; })()""")
        self.assertTrue(r[0] > 0.9 and r[1] > 0.9 and r[2] < 0.1, r)

    def test_the_screen_brings_the_eye_to_them_and_a_choice_is_kept(self):
        self.ready(rung=6)
        r = self.p.value("""(() => { const W = WY, M = W.menu; strong(true); W.H.yaw = 1; M.show("pause"); M.focus(M.items().findIndex(e => e.dataset.do === "self")); M.button("a", "press"); return [M.at, M.items().length]; })()""")
        self.assertEqual(r, ["self", 8])
        self.until("WY.CLOSE.k === 1 && WY.CLOSE.near > 0.8")                    # (in to the face, for what's on it)
        r = self.p.value("""(() => { const W = WY, M = W.menu; M.focus(3); M.button("right", "press"); M.focus(4); M.button("right", "press"); M.button("right", "press"); const L = W.D.look, kept = JSON.stringify(W.save.slots).includes('"beard":2'); M.focus(5); return [L.beard, kept]; })()""")
        self.assertEqual(r, [2, True])
        self.until("WY.CLOSE.near < 0.2")                                       # (and back, for the whole of them)
        self.assertEqual(self.p.value("(() => { WY.menu.button('b', 'press'); return WY.menu.at; })()"), "pause")
        self.until("WY.CLOSE.k === 0")
        self.assertAlmostEqual(self.p.value("WY.H.yaw"), 1, places=5)           # (turned back as they were)
        # the helm put by shows the hair, and what it does stays; a Pi isn't offered what it can't show
        r = self.p.value("""(() => { const W = WY; W.D.gear.helm = W.makeItem("helm", 3, 34, 2); W.recalc(); const def = JSON.stringify(W.S), a = W.heroBody(true).style.head; W.D.look.hide = 1; W.recalc(); const b = W.heroBody(true).style.head, same = def === JSON.stringify(W.S); strong(false); W.menu.show("self"); const n = [...document.querySelectorAll("#self .item span")].map(e => e.textContent); W.menu.hide(); return [a, b, same, n]; })()""")
        self.assertEqual(r[:3], ["helmet", "hair", True])
        self.assertTrue("Hair" in r[3] and "Face" not in r[3] and "Beard" not in r[3], r)

    def test_every_weapon_is_carried_at_each_setting(self):
        """where a strong computer draws less, nobody's gait is measured: they're held, walked with and swung there too, and it stays 3D"""
        for rung in (6, 7, 8):                                                  # (below these is the plain look, and the plain body)
            with self.subTest(rung=rung):
                self.ready(rung=rung, small=True)
                self.p.value("strong(true); WY.G.foes.length = 0; 1")
                r = [self.p.value("""(() => { const W = WY, out = [], go = n => { for (let i = 0; i < n; i++) { W.sim(1 / 30); W.picture(); W.drawNow(); } };
                  for (const k of ["%s"]) { W.goto(3, 30); arm(k, 3); W.AI.on = true; W.AI.walk = [0, 0]; go(6); W.IDLE.still = 60; W.IDLE.sit = 1; W.startAttack(); go(2); const sat = W.IDLE.sit; go(12); W.AI.walk = [0, 1]; go(12); W.AI.walk = [0, 0]; go(6); out.push([k, sat, W.E.mode, !!W.E.g3]); } W.AI.on = false; return out[0]; })()""" % k) for k in ("blade", "axe", "bow", "staff")]
                self.assertEqual(r, [[k, 0, "gl", True] for k in ("blade", "axe", "bow", "staff")])
                # through a gate, where the clock starts again: they stand and breathe there, not held in the stride they came in on
                self.p.value("WY.G.t = 400; WY.AI.on = true; WY.AI.walk = [0, 1]; for (let i = 0; i < 9; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); } WY.AI.walk = [0, 0]; WY.sim(1 / 30); WY.picture(); WY.drawNow(); WY.AI.on = false; WY.hold(false); WY.go(0); 1")
                self.until("WY.W.kind !== 'town'")
                r = self.p.value("""(() => { WY.hold(true); WY.G.foes.length = 0; const at = [0, 0, 0], S = WY.strides, go = n => { for (let i = 0; i < n; i++) { WY.sim(1 / 30); WY.picture(); WY.drawNow(); } }; go(30); const seen = []; for (let i = 0; i < 4; i++) { go(12); S.RIG.where("handL", at); seen.push(at[0] + at[1] + at[2]); } return [WY.G.t < 60, Math.max(...seen) - Math.min(...seen)]; })()""")
                self.assertTrue(r[0] and r[1] > 0.0005, r)

    def test_trying_on_hundreds_of_looks_keeps_none_of_them(self):
        """each look is a mesh of its own on the graphics chip: the last few are kept, and the rest given back"""
        self.ready(small=True)
        self.p.value("strong(true); window.bufs = 0; { const gl = WY.E.g3.gl, mk = gl.createBuffer, rm = gl.deleteBuffer; gl.createBuffer = function () { bufs++; return mk.call(gl); }; gl.deleteBuffer = function (b) { if (b) bufs--; return rm.call(gl, b); }; } 1")
        r = [self.p.value("(() => { for (let i = %d; i < %d; i++) { Object.assign(WY.D.look, { face: i %% 5, cut: i %% 8, beard: (i >> 1) %% 5, hair: i %% 8, skin: i %% 6 }); WY.recalc(); WY.heroBody(true); WY.G.t += 0.05; WY.drawNow(); } return bufs; })()" % (q, q + 20)) for q in range(0, 300, 20)]
        self.assertLessEqual(max(r[3:]) - min(r[3:]), 12, r)

    def test_turning_them_with_a_mouse_presses_nothing(self):
        self.ready(rung=6)
        self.p.value("strong(true); WY.menu.show('self'); 1")
        self.until("WY.CLOSE.k === 1")
        look = self.p.value("JSON.stringify([WY.D.look, WY.menu.at, WY.menu.i])")
        for over in ("#selflist .item:nth-child(4) b", "#selfHint [data-b]"):
            with self.subTest(over=over):
                at, before = self.p.value("(() => { const r = document.querySelector(%r).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()" % over), self.p.value("WY.CLOSE.turn")
                x = self.p.value("innerWidth * 0.8")
                self.mouse("mousePressed", (x, 200), button="left", buttons=1, clickCount=1)
                for k in (0.3, 0.7, 1):
                    self.mouse("mouseMoved", (x + (at[0] - x) * k, 200 + (at[1] - 200) * k), button="left", buttons=1)
                self.mouse("mouseReleased", at, button="left", buttons=0, clickCount=1)
                self.assertNotEqual(self.p.value("WY.CLOSE.turn"), before)
                self.assertEqual(self.p.value("JSON.stringify([WY.D.look, WY.menu.at, WY.menu.i])"), look)
        # and a press that is one still is
        at = self.p.value("(() => { const r = document.querySelector('#selflist .item:nth-child(4) b').getBoundingClientRect(); return [r.left + r.width * 0.9, r.top + r.height / 2]; })()")
        self.mouse("mousePressed", at, button="left", buttons=1, clickCount=1)
        self.mouse("mouseReleased", at, button="left", buttons=0, clickCount=1)
        self.assertNotEqual(self.p.value("JSON.stringify([WY.D.look, WY.menu.at, WY.menu.i])"), look)

    def test_a_plainer_picture_has_the_nearest_hair_and_the_body_follows_the_picture(self):
        self.ready(rung=4, small=True)
        n = self.p.value("(() => { for (const k in WY.D.gear) if (k !== 'weapon') WY.D.gear[k] = null; WY.hold(true); return [0, 1, 2, 3, 4, 5, 6, 7].map(c => { WY.D.look.cut = c; WY.recalc(); WY.heroBody(true); WY.G.t += 0.1; WY.drawNow(); return tris(); }); })()")
        self.assertEqual(n[4:7], [n[1], n[0], n[3]], n)                         # long, topknot, curls: tied back, cropped, shaggy
        self.assertLess(n[7], min(n[:7]), n)                                    # (and bare is bare)
        # the picture stepping down and up again changes what they are, by itself
        self.ready()
        r = self.p.value("""(() => { strong(true); WY.hold(true); const E = WY.E, f = () => WY.heroBody(false).style.fine, was = E.gov.rung, to = r => { E.rung = E.lad[r]; E.resize(); E.gov.rung = r; WY.applyRung(); return f(); }; return [f(), to(4), to(was)]; })()""")
        self.assertEqual(r, [2, 0, 2])

    def test_every_face_cut_and_beard_is_there(self):
        self.ready(small=True)
        r = self.p.value("""(() => { strong(true); for (const k of ["helm", "chest", "gloves", "boots", "charm"]) WY.D.gear[k] = null; WY.hold(true); const n = L => { Object.assign(WY.D.look, { face: 0, cut: 7, beard: 0, hide: 0 }, L); WY.recalc(); WY.heroBody(true); WY.G.t += 0.1; WY.drawNow(); return tris(); }, bare = n({});
          return { cuts: [0, 1, 2, 3, 4, 5, 6].map(c => n({ cut: c }) - bare), beards: [1, 2, 3, 4].map(b => n({ beard: b }) - bare), faces: [1, 2, 3, 4].map(f => n({ face: f }) - bare) }; })()""")
        self.assertTrue(all(c > 400 for c in r["cuts"]) and all(b > 50 for b in r["beards"]), r)
        self.assertEqual(r["faces"][:3], [0, 0, 0], json.dumps(r))


if __name__ == "__main__":
    unittest.main()
