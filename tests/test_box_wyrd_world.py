"""Kharrow's country: the way home by the thread."""
import time
import unittest

from tests import test_box_wyrd_menus as menus

# far out in the open, with nothing after the delver; and the menu's or the map's line about the thread
KIT = """window.out = (x, z) => { const W = WY, H = W.H; W.hold(true); W.goto(x == null ? 120 : x, z == null ? 60 : z); W.sim(0.1); W.G.foes.length = 0; H.act = H.gather = H.deed = null; H.hp = W.S.hpMax; return W.homeFar(); };
window.line = sel => { const e = [...document.querySelectorAll(sel + " .item")].find(q => q.textContent.includes("Follow the thread home")); return e ? e.textContent + (e.classList.contains("off") ? " (off)" : "") : null; };
window.told = () => WY.G.toasts.map(q => q.text || q.s || q.t || JSON.stringify(q)).join(" | "); 1"""


@unittest.skipUnless(menus.chrome(), "no Chrome here")
class WyrdWorld(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until, middle, mouse, click = menus.WyrdMenus.until, menus.WyrdMenus.middle, menus.WyrdMenus.mouse, menus.WyrdMenus.click

    def ready(self, size="tv", full=False):
        menus.WyrdMenus.open(self, size, full)
        self.assertEqual(self.p.value(KIT), 1)
        self.p.value("WY.hold(true); WY.menu.hide(); 1")

    def key(self, key, code):
        for kind in ("keyDown", "keyUp"):
            self.p.call("Input.dispatchKeyEvent", {"type": kind, "key": key, "windowsVirtualKeyCode": code})

    # ---- the way home
    def test_h_takes_the_delver_home_and_then_the_thread_is_slack(self):
        self.ready()
        self.assertTrue(self.p.value("out()"))
        self.key("h", 72)
        r = self.p.value("(() => { const W = WY, job = W.H.gather && W.H.gather.job; W.sim(5); const still = [W.H.x, W.H.z, W.D.home, W.homeFar()]; W.sim(2.5); return { job, still, at: [W.H.x, W.H.z], kind: W.W.kind, wait: W.D.home, all: W.HOME.wait }; })()")
        self.assertEqual((r["job"], r["still"][2], r["still"][3], r["kind"]), ("home", 0, True, "town"), r)
        self.assertLess(r["at"][0] ** 2 + (r["at"][1] - 4) ** 2, 100, r)
        self.assertTrue(r["all"] - 3 < r["wait"] <= r["all"], r)
        kept = self.p.value("(() => { WY.keepNow(); const s = WY.save; return s.slots[s.last].home; })()")
        self.assertGreater(kept, r["all"] - 5)
        # and not again till it's drawn tight: played, or away
        r = self.p.value("(() => { const W = WY; out(); W.goHome(); const no = W.H.gather; W.D.home = 2; W.sim(3); const left = W.D.home; W.goHome(); return [no, left, W.H.gather && W.H.gather.job]; })()")
        self.assertEqual(r, [None, 0, "home"])
        r = self.p.value("(() => { const W = WY, now = Date.now.bind(Date); let on = 0; Date.now = () => now() + on; W.sim(0.6); W.D.home = 1200; on = 900 * 1000; W.sim(0.6); const a = W.D.home; on += 3600 * 1000; W.sim(0.6); Date.now = now; return [a, W.D.home]; })()")
        self.assertTrue(295 < r[0] < 301, r)
        self.assertEqual(r[1], 0)

    def test_moving_or_a_blow_breaks_it_off_and_costs_nothing(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, on = () => H.gather && H.gather.job; const got = [];
          out(); W.goHome(); W.sim(3); got.push(on()); H.inv = 0; W.hurt(1, null); got.push(on(), W.D.home); W.sim(5); got.push(W.homeFar());
          out(); W.goHome(); W.sim(3); got.push(on()); W.press("space"); W.sim(0.1); got.push(on(), W.D.home); W.sim(5); got.push(W.homeFar()); return got; })()""")
        self.assertEqual(r, ["home", None, 0, True, "home", None, 0, True])

    def test_not_from_by_the_town_nor_under_the_ground_nor_from_a_fight(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, on = () => H.gather && H.gather.job, got = [];
          out(20, 30); W.goHome(); got.push(on());
          out(); const f = W.spawn("spider", H.x + 6, H.z, 1, false, false); f.st = "chase"; W.goHome(); got.push(W.calm(), on()); W.G.foes.length = 0; W.goHome(); got.push(on()); return got; })()""")
        self.assertEqual(r, [None, False, None, "home"])
        self.p.value("WY.H.gather = null; WY.go(0); 1")
        self.p.value("WY.sim(1); 1")
        self.assertEqual(self.p.value("(() => { WY.G.foes.length = 0; WY.goHome(); WY.menu.show('pause'); return [WY.W.kind, WY.H.gather, line('#pausemenu'), document.querySelector('#pausemenu').textContent.includes('Back to Brinkstead')]; })()"), ["wild", None, None, True])

    def test_it_is_offered_beside_the_play_in_the_menu_and_on_the_map(self):
        self.ready()
        shown = "WY.AT.k.slice(0, WY.AT.n).includes('home')"
        self.assertTrue(self.p.value("out()"))
        self.until(shown)
        r = self.p.value("(() => { const A = WY.AT, i = A.k.slice(0, A.n).indexOf('home'), [w, h] = WY.E.size(), v = document.querySelector('#view').getBoundingClientRect(); return i < 0 ? null : [v.left + A.x[i] / w * v.width, v.top + A.y / h * v.height]; })()")
        self.assertTrue(r)
        self.assertEqual(self.p.value("WY.hudAt(%f, %f)" % tuple(r)), "home")
        self.assertIn("ready", self.p.value("WY.menu.show('pause'); line('#pausemenu')"))
        self.assertIn("ready", self.p.value("WY.menu.show('map'); line('#maplist')"))
        i = self.p.value("[...document.querySelectorAll('#maplist .item')].findIndex(q => q.textContent.includes('Follow the thread'))")
        self.assertEqual(self.p.value("(() => { WY.menu.focus(%d); WY.press('a'); return [WY.menu.at, WY.H.gather && WY.H.gather.job, WY.CHART.mark]; })()" % i), [None, "home", None])
        # used, it says how long; by Brinkstead there's nothing to say
        self.p.value("WY.H.gather = null; WY.D.home = 700; 1")
        self.until("!" + shown)
        self.assertEqual(self.p.value("WY.menu.show('pause'); line('#pausemenu')"), "Follow the thread homein 12 minutes (off)")
        self.assertEqual(self.p.value("(() => { [...document.querySelectorAll('#pausemenu .item')].find(q => q.textContent.includes('Follow')).click(); return [WY.menu.at, WY.H.gather]; })()"), ["pause", None])
        self.assertEqual(self.p.value("(() => { WY.menu.hide(); WY.D.home = 0; out(10, 20); WY.menu.show('pause'); const a = line('#pausemenu'); WY.menu.show('map'); const b = line('#maplist'); WY.menu.hide(); return [a, b]; })()"), [None, None])
        time.sleep(0.3)
        self.assertFalse(self.p.value(shown))

    def test_an_old_save_has_the_thread_ready(self):
        self.ready()
        self.assertEqual(self.p.value("(() => { const s = WY.save, d = s.slots[s.last]; delete d.home; WY.play(s.last); return WY.D.home; })()"), 0)


if __name__ == "__main__":
    unittest.main()
