"""Kharrow's delver on a computer with a graphics chip of its own: fingers, whole suits of plate, a pack and a cloak shaped in
Blender, and mastery gear as fine as the rest. A Pi keeps the body it had."""
import unittest

from tests import test_box_wyrd_menus as menus

DRESS = """window.dress = (family, tier, mastery) => { const W = WY, D = W.D; W.E.probe.family = family; for (const k of ["helm", "chest", "gloves", "boots", "charm"]) D.gear[k] = tier < 0 ? null : W.makeItem(k, tier, 40, 4); D.gear.mantle = null; D.gear.weapon = W.makeItem("weapon", Math.max(0, tier), 40, 2, "blade");
  if (mastery) { const mine = k => D.bag.concat(D.stash).find(i => i.m === "wood" && i.k === k); if (!mine("mantle")) W.master("wood"); D.gear.mantle = mine("mantle"); D.gear.weapon = mine("weapon"); }
  W.recalc(); W.heroBody(false); for (let i = 0; i < 4; i++) { W.sim(1 / 30); W.picture(); W.drawNow(); } const b = W.heroBody(false); return { tris: b.skin ? b.skin.mesh.n / 3 : 0, baked: Object.keys(b.h).length, fine: b.style.fine, suit: b.style.suit, mantle: !!b.wornH }; }; 1"""


@unittest.skipUnless(menus.chrome(), "no Chrome here")
class WyrdSuit(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until = menus.WyrdMenus.until

    def test_a_strong_computer_has_the_whole_suit_and_a_pi_what_it_had(self):
        menus.WyrdMenus.open(self, "tv", 8)
        self.p.value("WY.E.gov.lock = true; WY.begin(); WY.menu.hide(); WY.level(45); WY.goto(3, 30); WY.hold(true); 1")
        self.assertEqual(self.p.value(DRESS), 1)
        for tier in range(-1, 6):
            with self.subTest(tier=tier):
                strong, pi = (self.p.value("dress('%s', %d)" % (f, tier)) for f in ("desktop", "pi5"))
                self.assertEqual([strong["suit"], pi["suit"], strong["fine"], pi["fine"]], [1, 0, 2, 2])
                self.assertGreater(strong["tris"], pi["tris"] + 400)
                self.assertLessEqual(strong["tris"], 10500)                   # (a face, hair and a weapon of their own: no slower to draw than the 5,600 before them)
                self.assertLessEqual(pi["tris"], 6200)
        # mastery gear: moved as every other body is, not a stiff mesh a pose; and no coarser under it
        strong, pi = (self.p.value("dress('%s', 5, true)" % f) for f in ("desktop", "pi5"))
        self.assertEqual([strong["fine"], strong["baked"], strong["mantle"]], [2, 0, True])
        self.assertTrue(5000 < strong["tris"] <= 8000, strong)
        self.assertEqual(pi["fine"], 1)
        self.assertEqual(self.p.value("WY.E.g3.gl.getError()"), 0)


if __name__ == "__main__":
    unittest.main()
