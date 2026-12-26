"""Kharrow's twists: two ways to take each of the sixteen abilities, or it stays as it comes. Free to change when nothing is
after the delver, opened by level, kept in the save. A delver with none fights as before, and none is a stronger thing to do
to a power than the ability it takes the place of."""
import json
import unittest

from tests import test_box_wyrd_menus as menus

# a delver in the open with foes set round them that stand and take it; cast(id, twist) gives what came of it
CAST = """(() => { const W = WY; W.hold(true); W.AI.on = false;
  window.crowd = (hp, n) => { const G = W.G, H = W.H; G.foes.length = 0; G.traps.length = 0; G.tele.length = 0; W.twistsOff(); for (const q of W.FXA) q.on = false; H.x = 60; H.z = 60; H.yaw = Math.PI; H.act = null; H.want = ""; H.focus = 100; H.cds.fill(0); H.hp = W.S.hpMax; H.inv = 1e6; H.edge = 0; H.buff.cry = 0;
    for (let i = 0; i < (n || 8); i++) { const a = (i - 3) * 0.4, r = 2.6 + (i % 3) * 1.3; W.spawn(["skeleton", "drowned", "imp"][i % 3], H.x + Math.sin(a) * r, H.z - Math.cos(a) * r, 30, false, false); const f = G.foes[G.foes.length - 1]; f.st = "chase"; f.hp = f.hpMax = hp || 1e6; f.cd = 99; f.poise = f.poiseMax = 1e6; } };
  window.arm = (id, k) => { const A = W.ABIL[id]; if (W.S.kind !== A.kind) W.D.gear.weapon = W.makeItem("weapon", 4, 30, 2, A.kind); W.D.twist = k ? { [id]: k } : {}; W.recalc(); return W.artIn(A.slot); };
  window.cast = (id, k, secs, hp) => { const A = arm(id, k); crowd(hp); W.luck(7); W.press("s" + (A.slot + 1)); const act = W.H.act, way = W.H.art ? W.H.art.twist | 0 : (W.artNow() || {}).twist | 0; W.sim(secs || 3.2); const F = W.G.foes; return { act, way, name: A.tname || A.name, hits: F.filter(f => f.hp < f.hpMax).length, dealt: F.reduce((n, f) => n + (f.hpMax - f.hp) / W.S.dmg, 0), dead: F.filter(f => f.st === "dead").length, after: W.H.act, errs: 0 }; };
  return 1; })()"""


@unittest.skipUnless(menus.chrome(), "no Chrome here")
class WyrdTwists(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until = menus.WyrdMenus.until
    middle = menus.WyrdMenus.middle
    mouse = menus.WyrdMenus.mouse
    click = menus.WyrdMenus.click

    def open(self, size="tv", more=""):
        menus.WyrdMenus.open(self, size)
        self.p.value("window.bad = []; window.said = f => { try { return f(); } catch (e) { return String(e.stack); } }; addEventListener('error', e => bad.push(e.message)); 1")
        self.assertEqual(self.p.value(CAST), 1)

    def test_every_ability_has_two_and_each_does_something(self):
        """all thirty-two cast at foes standing about, on the plain look, a picture drawn as they go"""
        self.open()
        t = self.p.value("Object.keys(WY.ABIL).map(id => [id, (WY.TWISTS[id] || []).slice(1).map(t => [t.tname, t.about, t.id, t.slot])])")
        self.assertEqual(len(t), 16)
        names = [w[0] for _, two in t for w in two]
        self.assertEqual(len(set(names)), 32)
        quiet = {("Warcry", 1), ("Warcry", 2), ("Blink", 2), ("Moths", 2)}     # (they strike nobody)
        for id_, two in t:
            for k in (1, 2):
                with self.subTest(ability=id_, twist=k):
                    self.assertEqual(two[k - 1][2], id_)
                    self.assertTrue(two[k - 1][1].endswith("."))
                    r = self.p.value("(() => { const r = cast(%s, %d, 0.5); for (let i = 0; i < 9; i++) { WY.drawNow(); WY.sim(0.3); } const F = WY.G.foes; r.hits = F.filter(f => f.hp < f.hpMax).length; r.moved = Math.hypot(WY.H.x - 60, WY.H.z - 60); r.after = WY.H.act; return r; })()" % (json.dumps(id_), k))
                    self.assertEqual(r["act"], id_)
                    self.assertEqual((r["name"], r["way"]), (two[k - 1][0], k))
                    self.assertIn(r["after"], (None, "", "walk"))
                    if (id_, k) in quiet:
                        self.assertEqual(r["hits"], 0)
                    else:
                        self.assertGreater(r["hits"], 0, r)
        self.assertEqual(self.p.value("bad"), [])

    def test_each_is_unlike_the_plain_way(self):
        """the same foes, dice and moment: what's left of them, where they are, how they're held and where the delver is differ from the plain ability's, and the plain one's are its own each time"""
        self.open()
        after = """(() => { cast(%s, %d, 2.2); const r = v => Math.round(v * 20) / 20, H = WY.H; return JSON.stringify([WY.G.foes.map(f => [r((f.hpMax - f.hp) / WY.S.dmg), r(f.x), r(f.z), r(f.root), r(f.slow), r(f.stun)]), r(H.x), r(H.z), r(H.edge), H.cryArm, H.buff.cry > 0 ? H.cryK : 0, WY.G.traps.length, WY.MOTHS.filter(m => m.on).length, WY.artState(1)]); })()"""
        for id_ in self.p.value("Object.keys(WY.ABIL)"):
            with self.subTest(ability=id_):
                self.p.value("arm(%s, 0); WY.S.crit = 0; 1" % json.dumps(id_))
                ways = [self.p.value(after % (json.dumps(id_), k)) for k in (0, 1, 2)]
                self.assertEqual(len(set(ways)), 3)

    def test_the_plain_ones_are_what_they_were(self):
        """what each does to a foe before it, its cost and its wait, as numbers written down here"""
        self.open()
        r = self.p.value("""Object.keys(WY.ABIL).map(id => { const A = arm(id, 0); return [id, A.cost, A.cd, A.mult || 0, A.side || 0, A.poise || 0, A.root || 0, A.slow || 0, A.twist | 0]; })""")
        self.assertEqual(r, [["Whirl", 30, 3.5, 0, 0, 0, 0, 0, 0], ["Lunge", 25, 3, 0, 0, 0, 0, 0, 0], ["Strings", 35, 8, 2.2, 0, 1.5, 1.2, 0, 0], ["Shear", 60, 40, 5, 3, 2, 0, 0, 0], ["Cleave", 30, 3.5, 0, 0, 0, 0, 0, 0], ["Warcry", 40, 12, 0, 0, 0, 0, 0, 0], ["Teeth", 35, 8, 2, 0, 2, 0, 0, 0], ["Sun", 60, 40, 5, 3, 2, 0, 0, 0],
                             ["Volley", 35, 4, 0, 0, 0, 0, 0, 0], ["Snare", 25, 8, 0, 0, 0, 0, 0, 0], ["Thistle", 30, 9, 1.2, 0, 1, 0, 3, 0], ["Loomfall", 60, 40, 5, 3, 2, 0, 0, 0], ["Frost Ring", 40, 5, 0, 0, 0, 0, 0, 0], ["Blink", 20, 3, 0, 0, 0, 0, 0, 0], ["Moths", 40, 10, 0.6, 0, 0.3, 0, 0, 0], ["Sea", 60, 40, 5, 3, 2, 0, 3, 0]])
        r = self.p.value("""["Whirl", "Lunge", "Cleave", "Volley", "Snare", "Frost Ring", "Warcry"].map(id => { arm(id, 0); WY.S.crit = 0; let sum = 0, stag = 0; for (let s = 1; s < 13; s++) { crowd(0, 1); const f = WY.G.foes[0], H = WY.H; f.x = H.x; f.z = H.z - (id === "Volley" ? 9 : 2.4); f.stun = 9; WY.luck(s); WY.press("s" + (WY.ABIL[id].slot + 1)); let low = 1e6; for (let i = 0; i < 9; i++) { WY.sim(0.1); low = Math.min(low, f.poise); } sum += (f.hpMax - f.hp) / WY.S.dmg; stag += 1e6 - low; } return [id, sum / 12, stag / 12, WY.H.buff.cry > 0 ? WY.H.cryK : 0]; })""")
        want = {"Whirl": 1.7, "Lunge": 1.9, "Cleave": 2.3, "Volley": 0.77, "Snare": 1.6, "Frost Ring": 1.4, "Warcry": 0}
        for id_, dealt, stag, cry in r:
            with self.subTest(ability=id_):
                self.assertAlmostEqual(dealt, want[id_], delta=0.08 * max(1, want[id_]), msg=r)
                self.assertAlmostEqual(stag, want[id_], delta=0.03, msg=r)     # (a plain blow staggers by what it's worth)
                self.assertEqual(cry, 1.4 if id_ == "Warcry" else 0)

    def test_none_staggers_a_power_more_than_the_plain_way(self):
        """every one that strikes, at a power standing before the delver: what's taken from its footing in all"""
        self.open()
        far = {"Volley": 7, "Snare": 2.2, "Thistle": 1.6, "Loomfall": 7}
        for id_ in self.p.value("Object.keys(WY.ABIL)"):
            if id_ in ("Warcry", "Blink", "Moths"):                            # (they never touch it, or fly by themselves, which breaks no power)
                continue
            took = self.p.value("""[0, 1, 2].map(k => { const A = arm(%s, k); WY.S.crit = 0; crowd(0, 1); const f = WY.G.foes[0], H = WY.H; f.boss = true; f.x = H.x; f.z = H.z - %s; f.stun = 0; f.hp = f.hpMax = 1e8; f.st = "chase"; WY.luck(5); H.focus = 100; let all = 0, was = f.poise = f.poiseMax = 1e6; const go = secs => { for (let i = 0; i < secs * 20; i++) { f.x = 60; f.z = 60 - %s; f.kx = f.kz = 0; f.st = "sit"; WY.sim(0.05); if (f.poise < was) all += was - f.poise; was = f.poise; } }; WY.press("s" + (A.slot + 1)); go(0.8); if (WY.artState(A.slot) === "again") WY.press("s" + (A.slot + 1)); go(2.4); return +all.toFixed(2); })""" % (json.dumps(id_), far.get(id_, 2.2), far.get(id_, 2.2)))
            with self.subTest(ability=id_, took=took):
                self.assertGreater(took[0], 0.5)
                self.assertLessEqual(max(took[1:]), took[0] + 0.35)            # (Side by Side's middle three can all find a wide one)

    def test_they_open_by_level_and_wait_for_quiet(self):
        self.open()
        r = self.p.value("""(() => { const W = WY, out = []; WY.G.foes.length = 0; arm("Whirl", 0); W.D.twist = { Whirl: 1, Lunge: 2, Strings: 1, Shear: 2 };
          for (const l of [4, 5, 9, 10, 14, 17, 18]) { W.D.level = l; W.recalc(); out.push([l, W.S.arts.map(a => a.twist | 0).join("")]); } W.D.level = 34; W.recalc();
          W.D.twist = { Whirl: 7, Nothing: 1 }; W.recalc(); out.push(["odd", W.S.arts.map(a => a.id + (a.twist | 0)).join()]); W.H.act = null; out.push(["calm", W.calm()]); crowd(); out.push(["not", W.calm()]); W.G.foes.length = 0; return out; })()""")
        self.assertEqual(r, [[4, "0000"], [5, "1000"], [9, "1000"], [10, "1200"], [14, "1210"], [17, "1210"], [18, "1212"], ["odd", "Whirl0,Lunge0,Strings0,Shear0"], ["calm", True], ["not", False]])

    def test_a_second_press(self):
        """Out and Back: the same button within two seconds, for nothing, and not after; Blink Twice the same. One key, so a remote can do it"""
        self.open()
        r = self.p.value("""(() => { const W = WY, H = W.H, out = {}; for (const [id, slot] of [["Lunge", 1], ["Blink", 1]]) { arm(id, id === "Lunge" ? 1 : 2); crowd(); W.G.foes.length = 0; W.press("s2"); W.sim(0.1); const far = () => Math.hypot(H.x - 60, H.z - 60); W.sim(0.65); const a = far(), f0 = H.focus, how = W.artState(slot); W.press("s2"); W.sim(0.6); const b = far(), paid = f0 - H.focus, then = W.artState(slot), cd = H.cds[slot];
            crowd(); W.G.foes.length = 0; W.press("s2"); W.sim(3); out[id] = { a, b, how, paid, then, late: W.artState(slot), cd }; } return out; })()""")
        self.assertGreater(r["Lunge"]["a"], 4)
        self.assertLess(r["Lunge"]["b"], 1)                                    # (back where it began)
        self.assertGreater(r["Blink"]["b"], r["Blink"]["a"] + 5)               # (a step more)
        for id_ in ("Lunge", "Blink"):
            self.assertEqual(r[id_]["how"], "again", id_)
            self.assertLessEqual(r[id_]["paid"], 0, id_)
            self.assertNotEqual(r[id_]["then"], "again", id_)
            self.assertNotEqual(r[id_]["late"], "again", id_)

    def test_with_attacking_that_goes_on_by_itself(self):
        """the second press breaks an automatic blow, as any ability does; and a sure blow a twist has earned goes to the next blow, whoever began it"""
        self.open()
        r = self.p.value("""(() => { const W = WY, H = W.H, out = []; arm("Lunge", 1); crowd(0, 1); H.x = 60; H.z = 60; W.press("s2"); W.sim(0.7); W.G.foes[0].x = H.x; W.G.foes[0].z = H.z - 2; out.push(W.artState(1)); W.startAttack(false, W.G.foes[0]); out.push(H.act, H.autoSwing); W.press("s2"); out.push(H.act, H.art && H.art.id);
          for (const own of [true, false]) { arm("Lunge", 2); crowd(0, 1); W.press("s2"); W.sim(0.5); if (!own) { H.owed = false; } H.act = null; W.startAttack(false, W.G.foes[0]); out.push(H.sure); }
          { arm("Lunge", 2); crowd(0, 1); W.press("s2"); W.sim(0.5); const f = W.G.foes[0], kind = W.W.kind; W.W.kind = "lair"; W.G.boss = f; f.boss = true; f.st = "sit"; for (const auto of [f, undefined]) { H.act = null; W.startAttack(false, auto); out.push(H.sure); } W.W.kind = kind; W.G.boss = null; } H.act = null; return out; })()""")
        # (in a lair it isn't an automatic blow's to spend: it waits for the delver's own)
        self.assertEqual(r, ["again", "atk", True, "Lunge", "Lunge", True, False, False, True])

    def test_an_arrow_meets_each_foe_once(self):
        """Side by Side goes through everyone in its way: two that stand in each other are struck once by each arrow, not again every moment"""
        self.open()
        r = self.p.value("""(() => { arm("Volley", 1); WY.S.crit = 0; crowd(0, 3); const H = WY.H; WY.G.foes.forEach((f, i) => { f.x = H.x + (i - 1) * 0.3; f.z = H.z - 6; f.r = 1.4; f.root = 9; }); const F = WY.G.foes.slice(); WY.press("s1"); WY.sim(1.4); return F.map(f => (f.hpMax - f.hp) / WY.S.dmg); })()""")   # (those three: the land may put others about)
        for v in r:
            self.assertGreater(v, 0.4)
            self.assertLess(v, 5 * 0.5 * 1.12, r)

    def test_a_longer_reach_is_not_for_lairs(self):
        """Draw In cuts a foe four metres off; while a power wakes, it and its helpers only from where a plain Whirl would"""
        self.open()
        r = self.p.value("""[[4.2, false], [4.2, true], [2.6, true]].map(([d, up]) => { const W = WY, H = W.H, kind = W.W.kind; arm("Whirl", 2); crowd(0, 2); const [f, b] = W.G.foes; f.r = 0.5; f.st = b.st = "sit"; f.x = H.x; f.z = H.z - d; b.x = H.x + 12; b.z = H.z; if (up) { W.W.kind = "lair"; W.G.boss = b; b.boss = true; b.reel = 99; } W.press("s1"); W.sim(0.5); W.W.kind = kind; W.G.boss = null; return f.hp < f.hpMax; })""")
        self.assertEqual(r, [True, False, True])

    def test_a_power_is_spared_what_belongs_to_the_field(self):
        """before a power that's awake: no life back from Last Sheaf, no quicker shears from Cut Short, moths that guard and never hunt; one nobody has struck isn't hurt by what goes off by itself"""
        self.open()
        r = self.p.value("""said(() => { const W = WY, H = W.H, out = {}; const go = (id, k, boss) => { arm(id, k); crowd(W.S.dmg * 0.4); if (boss) { const b = W.spawn("skeleton", 60, 50, 30, false, true); b.boss = true; b.st = "idle"; b.reel = 99; b.hp = b.hpMax = 1e7; W.G.boss = b; W.W.kind = "lair"; } H.hp = W.S.hpMax * 0.3; W.luck(3); const A = W.artIn(W.ABIL[id].slot); W.press("s" + (A.slot + 1)); W.sim(1.35); const v = [H.hp / W.S.hpMax, H.cds[A.slot]]; W.G.boss = null; W.W.kind = "town"; W.G.foes.length = 0; return v; };
          out.sheaf = [go("Cleave", 2, false)[0], go("Cleave", 2, true)[0]]; out.shears = [go("Shear", 2, false)[1], go("Shear", 2, true)[1]];
          arm("Moths", 2); crowd(); W.press("s3"); W.sim(2); const live = W.MOTHS.filter(m => m.on).length; H.inv = 0; H.hp = W.S.hpMax; out.moths = [live]; return out; })""")
        self.assertIsInstance(r, dict, r)
        self.assertGreater(r["sheaf"][0], 0.33)
        self.assertLess(r["sheaf"][1], r["sheaf"][0] - 0.02)
        self.assertLess(r["shears"][0], r["shears"][1] - 5)
        self.assertEqual(r["moths"], [3])
        r = self.p.value("""said(() => { const W = WY, H = W.H, out = {}; const power = () => { crowd(0, 1); const f = W.G.foes[0]; f.boss = true; f.st = "sit"; f.reel = 99; f.hp = f.hpMax = 1e6; f.x = H.x + 1; f.z = H.z; return f; };
          arm("Sun", 1); let f = power(); W.patch("fire", H.x, H.z, 0, 5, 0, 0, 5, 0.25, 0, 0xffe6a0); W.sim(2); const spared = f.hpMax - f.hp; f.handT = W.G.t; W.sim(1.4); out.fire = [spared, f.hpMax - f.hp > 0]; W.twistsOff();
          const blow = moths => { arm("Moths", 2); crowd(0, 1); W.G.foes.length = 0; for (const m of W.MOTHS) m.on = false; if (moths) { W.press("s3"); W.sim(1.2); } H.inv = 0; H.act = null; H.buff.guard = H.buff.cry = 0; H.hp = W.S.hpMax; W.luck(9); const h0 = H.hp; W.hurt(40); return [h0 - H.hp, W.MOTHS.filter(m => m.on && m.st === 0).length]; }; out.blow = [blow(false), blow(true)]; H.inv = 1e6; return out; })""")
        self.assertIsInstance(r, dict, r)
        self.assertEqual(r["fire"], [0, True])
        self.assertAlmostEqual(r["blow"][1][0] / r["blow"][0][0], 0.75, delta=0.06)
        self.assertEqual(r["blow"][1][1], 2)                                   # (one of the three is spent on it)

    def test_nothing_is_left_behind(self):
        """fires, thorns and blows still to come go with the weapon that left them, with a fall and with the place"""
        self.open()
        r = self.p.value("""(() => { const W = WY, on = () => W.PATCHES.filter(p => p.on).length + W.FXA.filter(q => q.on && q.A.second).length, out = []; cast("Sun", 1, 1.4); out.push(on()); arm("Whirl", 0); out.push(on()); cast("Sea", 1, 1.0); out.push(on()); W.twistsOff(); out.push(on()); cast("Sun", 1, 1.4); W.G.foes.length = 0; W.sim(7); out.push(on(), W.PATCHES.length, W.FXA.length); return out; })()""")
        self.assertGreater(r[0], 0)
        self.assertEqual(r[1], 0)
        self.assertGreater(r[2], 0)
        self.assertEqual(r[3:], [0, 0, 6, 12])
        r = self.p.value("""said(() => { const W = WY, H = W.H, on = () => W.PATCHES.filter(p => p.on).length + W.FXA.filter(q => q.on && (q.A.second || q.A.stay)).length, out = []; cast("Teeth", 2, 1.0); out.push(on()); H.inv = 0; H.act = null; W.hurt(1e9); out.push(H.dead, on()); return out; })""")
        self.assertIsInstance(r, list, r)
        self.assertGreater(r[0], 1)                                            # (the stones, and the ground they grind)
        self.assertEqual(r[1:], [True, 0])
        self.open()
        self.p.value("cast('Loomfall', 2, 0.4); cast('Lunge', 1, 0.7); WY.patch('fire', 60, 60, 0, 5, 0, 0, 5, 0.25, 0, 0xffe6a0); WY.hold(false); WY.go(0); 1")
        self.until("WY.W.kind !== 'town' && WY.W.fi === 0", 30)
        self.assertEqual(self.p.value("[WY.PATCHES.filter(p => p.on).length, WY.H.again.t, WY.FXA.filter(q => q.to && q.to.length).length]"), [0, 0, 0])

    def test_the_screen_by_keys_a_mouse_and_a_finger(self):
        for size in ("tv", "phone"):
            self.open(size)
            self.p.value("WY.G.foes.length = 0; arm('Whirl', 0); WY.H.act = null; WY.D.twSaw = 0; WY.D.level = 12; WY.recalc(); WY.menu.show('pause'); 1")
            self.assertIn("new", self.p.value("document.querySelector('#pause [data-do=arts]').textContent"))
            self.p.value("document.querySelector('#pause [data-do=arts]') && WY.menu.focus([...document.querySelectorAll('#pause .item')].findIndex(e => e.dataset.do === 'arts')); WY.menu.button('a', 'press'); 1")
            self.assertEqual(self.p.value("[WY.menu.at, WY.menu.items().length, WY.D.twSaw]"), ["arts", 13, 2])
            self.p.value("for (const b of ['down', 'right', 'right', 'a']) WY.menu.button(b, 'press'); 1")
            self.assertEqual(self.p.value("[WY.D.twist, WY.S.arts[1].tname, WY.menu.i, document.querySelectorAll('#arts .mine').length]"), [{"Lunge": 2}, "Pin", 5, 4])
            self.p.value("for (const b of ['down', 'a']) WY.menu.button(b, 'press'); 1")
            self.assertEqual(self.p.value("[WY.D.twist, document.getElementById('artabout').textContent]"), [{"Lunge": 2}, "That opens at level 14."])
            self.p.value("for (const b of ['up', 'left', 'left', 'a']) WY.menu.button(b, 'press'); 1")
            self.assertEqual(self.p.value("WY.D.twist"), {})
            if size == "tv":
                self.click("#artlist [data-i='1']")
            else:
                x, y = self.middle("#artlist [data-i='1']")
                self.p.call("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
                self.p.call("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            self.until("WY.D.twist.Whirl === 1", 5)
            for _ in range(4):                                                 # each weapon's, and round to this one again
                self.p.value("WY.menu.focus(12); WY.menu.button('a', 'press'); 1")
                off = self.p.value("(() => { const v = document.getElementById('view').getBoundingClientRect(); return [...document.querySelectorAll('#arts .tw, #artabout, #arts .ab')].filter(e => e.scrollWidth > e.clientWidth + 2 || e.scrollHeight > e.clientHeight + 2 || e.getBoundingClientRect().right > v.right + 1).map(e => e.textContent); })()")
                self.assertEqual(off, [], size)
            self.assertIn("Blade", self.p.value("document.getElementById('artKind').textContent"))
            self.p.value("WY.menu.button('b', 'press'); 1")
            self.assertEqual(self.p.value("WY.menu.at"), "pause")
        self.assertEqual(self.p.value("bad"), [])

    def test_every_card_and_its_words_fit(self):
        """each card of each weapon, chosen in turn: its words inside it, and what's said of it inside its slab, on a TV, a phone either way up and a tablet"""
        menus.SIZES.setdefault("upright", (375, 667, 2, True)); menus.SIZES.setdefault("tablet", (1024, 768, 1, True))
        for size in ("tv", "phone", "upright", "tablet"):
            self.open(size)
            r = self.p.value("""(async () => { const out = [], box = e => e.getBoundingClientRect(), words = e => { const R = document.createRange(); R.selectNodeContents(e); return R.getBoundingClientRect(); }, v = box(document.getElementById("view")); let n = 0, most = 0; const kinds = new Set();
              for (const id of ["Whirl", "Cleave", "Volley", "Frost Ring"]) { arm(id, 0); WY.G.foes.length = 0; WY.H.act = null; WY.menu.hide(); WY.menu.show("pause"); WY.menu.focus([...document.querySelectorAll("#pause .item")].findIndex(e => e.dataset.do === "arts")); WY.menu.button("a", "press"); kinds.add(document.querySelector("#arts .ab").textContent); const items = WY.menu.items();
                for (let i = 0; i < items.length; i++) { WY.menu.focus(i); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); for (const a of document.getAnimations()) a.finish(); WY.sim(0.02); n++; const e = WY.menu.items()[i], q = box(e), w = words(e), s = document.getElementById("artabout"), S = box(s), T = words(s), name = id + " " + i + " " + e.textContent.slice(0, 24); most = Math.max(most, T.height / S.height);
                  if (w.left < q.left - 1 || w.right > q.right + 1 || w.top < q.top - 1 || w.bottom > q.bottom + 1) out.push("card: " + name);
                  if (T.width && (T.top < S.top - 1 || T.bottom > S.bottom + 1 || T.left < S.left - 1 || T.right > S.right + 1)) out.push("slab: " + name + " " + [T.top - S.top, S.bottom - T.bottom].map(Math.round));
                  if (S.bottom > v.bottom + 1 || S.top < v.top || q.bottom > S.top + 1 && q.top < S.top - 1) out.push("place: " + name); } } return { n, out, most, kinds: kinds.size }; })()""")
            self.assertGreaterEqual(r["n"], 48, size)
            self.assertEqual(r["kinds"], 4, size)
            self.assertGreater(r["most"], 0.2, size)                           # (there were words to measure)
            self.assertEqual(r["out"], [], size)

    def test_a_save_keeps_them_and_an_older_one_opens(self):
        """as written down in the browser, and read again by a page opened anew"""
        self.open()
        key = self.p.value("""(() => { WY.G.foes.length = 0; arm("Whirl", 0); WY.D.level = 30; WY.setTwist("Whirl", 2); return Object.keys(localStorage).find(k => (localStorage.getItem(k) || "").includes('"twist":{"Whirl":2}')); })()""")
        self.assertTrue(key)
        again = "WY.play(0); WY.G && 1"
        self.p.call("Page.navigate", {"url": "about:blank"})
        url = "http://127.0.0.1:%d/games/wyrd/index.html?again#test" % self.server.server_port
        for old in (False, True):
            self.p.call("Page.navigate", {"url": url})
            self.until("!!(window.WY && WY.E.ready && WY.W)")
            if old:                                                            # (a save from before there were any)
                self.p.value("(() => { const k = %s, v = JSON.parse(localStorage.getItem(k)); for (const s of v.slots) if (s) { delete s.twist; delete s.twSaw; } localStorage.setItem(k, JSON.stringify(v)); window.WY = null; return 1; })()" % json.dumps(key))
                self.p.call("Page.navigate", {"url": url.replace("again", "older")})
                self.until("!!(window.WY && WY.E.ready && WY.W)")
            self.p.value(again)
            self.until("WY.D && WY.D.level === 30", 10)
            self.assertEqual(self.p.value("[WY.D.twist, WY.S.arts[0].tname || WY.S.arts[0].name]"), [{}, "Whirl"] if old else [{"Whirl": 2}, "Draw In"])


if __name__ == "__main__":
    unittest.main()
