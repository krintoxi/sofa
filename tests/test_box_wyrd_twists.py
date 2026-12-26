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
  window.cast = (id, k, secs, hp) => { const A = arm(id, k); crowd(hp); W.luck(7); W.press("s" + (A.slot + 1)); const act = W.H.act; W.sim(secs || 3.2); const F = W.G.foes; return { act, name: A.tname || A.name, hits: F.filter(f => f.hp < f.hpMax).length, dealt: F.reduce((n, f) => n + (f.hpMax - f.hp) / W.S.dmg, 0), dead: F.filter(f => f.st === "dead").length, after: W.H.act, errs: 0 }; };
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
        self.p.value("window.bad = []; addEventListener('error', e => bad.push(e.message)); 1")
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
                    self.assertIn(r["after"], (None, "", "walk"))
                    if (id_, k) in quiet:
                        self.assertEqual(r["hits"], 0)
                    else:
                        self.assertGreater(r["hits"], 0, r)
        self.assertEqual(self.p.value("bad"), [])

    def test_none_staggers_more_than_what_it_takes_the_place_of(self):
        """and a blow that comes by itself, or a shape of its own, is never a sure one"""
        self.open()
        for id_, k in (("Whirl", 1), ("Whirl", 2), ("Lunge", 2), ("Strings", 1), ("Strings", 2), ("Shear", 1), ("Shear", 2), ("Cleave", 1), ("Cleave", 2), ("Teeth", 1), ("Teeth", 2), ("Sun", 1), ("Sun", 2), ("Loomfall", 1), ("Loomfall", 2), ("Frost Ring", 1), ("Frost Ring", 2), ("Sea", 1), ("Sea", 2)):
            with self.subTest(ability=id_, twist=k):
                took = [self.p.value("(() => { arm(%s, %d); let most = 0; for (let s = 1; s < 5; s++) { crowd(); WY.S.crit = 0; const p = WY.G.foes.map(f => f.poise = f.poiseMax = 90); WY.luck(s); const A = WY.artIn(WY.ABIL[%s].slot); WY.press('s' + (A.slot + 1)); let low = 90; for (let i = 0; i < 30; i++) { WY.sim(0.1); for (const f of WY.G.foes) low = Math.min(low, f.poise); } most = Math.max(most, 90 - low); } return most; })()" % (json.dumps(id_), j, json.dumps(id_))) for j in (0, k)]
                self.assertLessEqual(took[1], took[0] * 1.35 + 0.15, took)     # (a critical blow counts for 1.3)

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

    def test_a_power_is_spared_what_belongs_to_the_field(self):
        """before a power that's awake: no life back from Last Sheaf, no quicker shears from Cut Short, moths that guard and never hunt; one nobody has struck isn't hurt by what goes off by itself"""
        self.open()
        r = self.p.value("""(() => { const W = WY, H = W.H, out = {}; const go = (id, k, boss) => { arm(id, k); crowd(W.S.dmg * 0.4); if (boss) { const b = W.spawn("skeleton", 60, 50, 30, false, true); b.boss = true; b.st = "idle"; b.hp = b.hpMax = 1e7; W.G.boss = b; } else W.G.boss = null; H.hp = W.S.hpMax * 0.3; W.luck(3); const A = W.artIn(W.ABIL[id].slot); W.press("s" + (A.slot + 1)); W.sim(1.35); const v = [H.hp / W.S.hpMax, H.cds[A.slot]]; W.G.boss = null; W.G.foes.length = 0; return v; };
          out.sheaf = [go("Cleave", 2, false)[0], go("Cleave", 2, true)[0]]; out.shears = [go("Shear", 2, false)[1], go("Shear", 2, true)[1]];
          arm("Moths", 2); crowd(); W.press("s3"); W.sim(2); const live = W.MOTHS.filter(m => m.on).length; H.inv = 0; H.hp = W.S.hpMax; out.moths = [live]; return out; })()""")
        self.assertGreater(r["sheaf"][0], 0.33)
        self.assertLess(r["sheaf"][1], r["sheaf"][0] - 0.02)
        self.assertLess(r["shears"][0], r["shears"][1] - 5)
        self.assertEqual(r["moths"], [3])

    def test_nothing_is_left_behind(self):
        """fires, thorns and blows still to come go with the weapon that left them, with a fall and with the place"""
        self.open()
        r = self.p.value("""(() => { const W = WY, on = () => W.PATCHES.filter(p => p.on).length + W.FXA.filter(q => q.on && q.A.second).length, out = []; cast("Sun", 1, 1.4); out.push(on()); arm("Whirl", 0); out.push(on()); cast("Sea", 1, 1.0); out.push(on()); W.twistsOff(); out.push(on()); cast("Sun", 1, 1.4); W.G.foes.length = 0; W.sim(7); out.push(on(), W.PATCHES.length, W.FXA.length); return out; })()""")
        self.assertGreater(r[0], 0)
        self.assertEqual(r[1], 0)
        self.assertGreater(r[2], 0)
        self.assertEqual(r[3:], [0, 0, 6, 12])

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

    def test_a_save_keeps_them_and_an_older_one_opens(self):
        self.open()
        r = self.p.value("""(() => { const W = WY; W.G.foes.length = 0; arm("Whirl", 0); W.setTwist("Whirl", 2); const kept = JSON.stringify(W.D.twist); W.play(0); const again = JSON.stringify(W.D.twist), use = W.S.arts[0].tname; delete W.D.twist; delete W.D.twSaw; W.play(0); return [kept, again, use, W.D.twist, W.D.twSaw, W.S.arts[0].id, W.S.arts[0].twist | 0]; })()""")
        self.assertEqual(r, ['{"Whirl":2}', '{"Whirl":2}', "Draw In", {}, 0, "Whirl", 0])


if __name__ == "__main__":
    unittest.main()
