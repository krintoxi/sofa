"""Kharrow in the player's hands: the settings a game starts with (and a player's own kept when they changed), the arrows of a
TV's remote, a fire offered where the delver stands, what the bar shows pressed with a mouse, and nothing written over them."""
import json
import time
import unittest
from unittest import mock

from tests import test_box_wyrd_menus as menus

KEYS = """window.tap = k => { for (const type of ["keydown", "keyup"]) (document.activeElement || document.body).dispatchEvent(new KeyboardEvent(type, { key: k, bubbles: true })); }; 1"""
# where the delver is drawn: their feet, their head and their sides, in the bar's own measure
STANDS = """window.stands = () => { const W = WY, H = W.H, [w, h] = W.E.size(), at = (x, y, z) => { const o = [0, 0, 0]; return W.project(x, y, z, w, h, o) ? [o[0], o[1]] : null; }; const f = at(H.x, H.y, H.z), t = at(H.x, H.y + 1.75, H.z), k = Math.abs(f[1] - t[1]) * 0.28;
  return [Math.min(f[0], t[0]) - k, t[1], Math.max(f[0], t[0]) + k, f[1]]; }; window.over = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]; 1"""


@unittest.skipUnless(menus.chrome(), "no Chrome here")
class WyrdHands(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until = menus.WyrdMenus.until
    middle = menus.WyrdMenus.middle
    mouse = menus.WyrdMenus.mouse
    click = menus.WyrdMenus.click
    FIGHT = menus.WyrdMenus.FIGHT

    def page(self, opts=None, **more):
        """the game opened on a save of an older version's shape: opts as it kept them (None: no save at all)"""
        self.p.call("Emulation.setDeviceMetricsOverride", {"width": 960, "height": 540, "deviceScaleFactor": 1, "mobile": False})
        self.p.call("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 1})
        url = "http://127.0.0.1:%d/games/wyrd/index.html?%s#test&gl&rung=2" % (self.server.server_port, time.time())
        self.p.call("Page.navigate", {"url": url})
        self.until("!!(window.WY && WY.E.ready && WY.W)")
        if opts is None:
            self.p.value("localStorage.removeItem('wyrd'); 1")
        else:
            self.p.value("WY.begin(); WY.menu.hide(); 1")
            self.p.value("(() => { const s = JSON.parse(localStorage.wyrd); delete s.set; delete s.asked; s.opts = %s; Object.assign(s, %s); localStorage.wyrd = JSON.stringify(s); return 1; })()" % (json.dumps(opts), json.dumps(more)))
        self.again()

    def again(self):
        self.p.call("Page.navigate", {"url": "http://127.0.0.1:%d/games/wyrd/index.html?%s#test&gl&rung=2" % (self.server.server_port, time.time())})
        self.until("!!(window.WY && WY.E.ready && WY.W)")
        self.assertEqual(self.p.value(KEYS), 1)

    def set_(self):
        return self.p.value("[WY.opts.cam, WY.opts.view, WY.opts.auto]")

    def test_a_new_game_starts_with_them(self):
        self.page()
        self.assertEqual(self.set_(), ["auto", "orbit", 1])
        self.p.value("WY.begin(); 1")
        self.assertNotEqual(self.p.value("WY.menu.at"), "renewed")                 # nobody new is told what's new
        self.assertEqual(self.p.value("JSON.parse(localStorage.wyrd).set"), 2)

    def test_the_eye_suits_the_box(self):
        """low, but high for the plain look of a Pi 3 or 4, where the open country from low down is up to twice the drawing"""
        self.page()
        r = self.p.value("(() => { const was = WY.E.probe.family, o = {}; for (const f of ['desktop', 'mobile', 'pi5', 'pi4', 'pi3', 'software']) { WY.E.probe.family = f; o[f] = WY.eyeSet(); } WY.E.probe.family = 'pi4'; WY.opts.cam = 2; o.chosen = WY.eyeSet(); WY.opts.cam = 'auto'; WY.E.probe.family = was; return o; })()")
        self.assertEqual(r, {"desktop": 1, "mobile": 1, "pi5": 1, "pi4": 0, "pi3": 0, "software": 0, "chosen": 1})

    def test_an_old_save_moves_on_and_is_asked_once(self):
        self.page({"cam": 0, "view": "action", "auto": 0, "music": 3})
        self.assertEqual(self.set_(), ["auto", "orbit", 1])
        self.assertEqual(self.p.value("WY.opts.music"), 3)
        self.p.value("WY.play(0); 1")
        self.until("WY.menu.at === 'renewed'")
        self.until("document.querySelector('#renewed .item.on').getBoundingClientRect().height > 0")
        self.p.value("tap('Enter'); 1")                                            # (Keep these)
        self.assertEqual(self.p.value("[WY.menu.at, JSON.parse(localStorage.wyrd).asked === undefined]"), [None, True])
        self.again()
        self.assertEqual(self.set_(), ["auto", "orbit", 1])
        self.p.value("WY.play(0); 1")
        self.assertIsNone(self.p.value("WY.menu.at"))

    def test_put_mine_back_puts_them_back_for_good(self):
        self.page({"cam": 0, "view": "action", "auto": 0})
        self.p.value("WY.play(0); 1")
        self.until("WY.menu.at === 'renewed'")
        self.p.value("tap('ArrowRight'); tap('Enter'); 1")
        self.assertEqual(self.set_(), [0, "action", 0])
        self.again()
        self.assertEqual(self.set_(), [0, "action", 0])
        self.p.value("WY.play(0); 1")
        self.assertIsNone(self.p.value("WY.menu.at"))

    def test_what_a_player_chose_is_kept(self):
        self.page({"cam": 1, "view": "orbit", "auto": 2})
        self.assertEqual(self.set_(), [1, "orbit", 2])
        self.p.value("WY.play(0); 1")
        self.assertIsNone(self.p.value("WY.menu.at"))                              # nothing moved: nothing to ask
        self.page({"cam": 2, "view": "action", "auto": 0})
        self.assertEqual(self.set_(), [2, "orbit", 1])
        self.p.value("WY.play(0); 1")
        self.until("WY.menu.at === 'renewed'")
        self.assertNotIn("camera", self.p.value("document.querySelector('#renewedText').textContent"))
        self.p.value("WY.menu.focus(1); tap('Enter'); 1")
        self.assertEqual(self.set_(), [2, "action", 0])

    def test_a_save_from_before_any_options_opens(self):
        self.page({})
        self.assertEqual(self.set_(), ["auto", "orbit", 1])

    def walk(self, key):
        return self.p.value("(() => { WY.hold(true); const H = WY.H, x = H.x, z = H.z; H.act = null; WY.G.foes.length = 0; tap(%s); WY.sim(0.6); return Math.hypot(H.x - x, H.z - z); })()" % json.dumps(key))

    def test_arrows_walk_until_a_hand_walks_some_other_way(self):
        """a remote's, and whoever's that walks with them; a hand that walks with the letters or a click has them turn the view"""
        self.page()
        self.p.value("WY.begin(); WY.menu.hide(); WY.goto(0, 20); 1")
        self.assertEqual(self.p.value("[WY.opts.view, WY.HAND.walks]"), ["orbit", False])
        self.assertGreater(self.walk("ArrowRight"), 1)
        self.until("WY.CAM.mode === 'action'")                                    # (a remote can't turn the view: it follows)
        # the space bar isn't a way of walking: the arrows, held, still are
        self.p.value("tap(' '); WY.sim(1); 1")
        r = self.p.value("(() => { const H = WY.H, x = H.x; const ev = t => document.body.dispatchEvent(new KeyboardEvent(t, { key: 'ArrowRight', bubbles: true })); ev('keydown'); WY.sim(0.5); ev('keyup'); return Math.abs(H.x - x); })()")
        self.assertGreater(r, 1)
        self.p.value("tap('w'); WY.sim(1.5); 1")
        self.until("WY.CAM.mode === 'orbit'")
        r = self.p.value("(async () => { WY.hold(false); const H = WY.H, x = H.x, z = H.z, t = WY.CAM.turn; const ev = k => document.body.dispatchEvent(new KeyboardEvent(k, { key: 'ArrowRight', bubbles: true })); ev('keydown'); await new Promise(r => setTimeout(r, 700)); ev('keyup'); return [Math.hypot(H.x - x, H.z - z), Math.abs(WY.CAM.turn - t)]; })()")
        self.assertLess(r[0], 0.01)
        self.assertGreater(r[1], 0.05)

    READY = """(() => { const W = WY; W.HAND.other = true; W.HAND.remote = false; W.begin(); W.menu.hide(); W.D.logs = [6, 0, 0, 0, 0, 0]; W.D.kin.have = ["stalker"]; W.D.kin.ride = "stalker"; W.goto(-7, 40); W.hold(true); W.G.foes.length = 0; W.sim(1.2); return [W.HEARTH.on, W.H.gather]; })()"""

    def test_a_fire_is_offered_and_a_mouse_can_light_it(self):
        self.page()
        self.assertEqual(self.p.value(self.READY), [True, None])
        self.until("WY.AT.on && WY.AT.n === 2")                                    # drawn: the offer, and the two at the bar's end
        at = self.p.value("(() => { const [w, h] = WY.E.size(), v = document.querySelector('#view').getBoundingClientRect(), F = WY.AT.fire, to = (x, y) => [v.left + x / w * v.width, v.top + y / h * v.height]; return [to((F[0] + F[2]) / 2, (F[1] + F[3]) / 2), to(WY.AT.x[1], WY.AT.y)]; })()")
        self.assertEqual(self.p.value("[WY.hudAt(%f, %f), WY.hudAt(%f, %f), WY.hudAt(480, 200)]" % (*at[0], *at[1])), ["fire", "ride", ""])
        self.mouse("mouseMoved", at[0])
        self.assertEqual(self.p.value("(() => { const t = document.querySelector('.tip'); return t && !t.hidden && t.textContent; })()"), "light a fire")
        self.mouse("mousePressed", at[0], button="left", clickCount=1)
        self.mouse("mouseReleased", at[0], button="left", clickCount=1)
        self.assertEqual(self.p.value("WY.H.gather && WY.H.gather.job"), "light")
        self.assertEqual(self.p.value("(() => { WY.sim(1.6); const n = WY.D.logs[0]; WY.sim(1.5); return [n, WY.HEARTH.on, WY.W.nodes.some(q => q.kind === 'fire' && q.on)]; })()"), [5, False, True])   # (one's burning: not offered again)

    def test_a_fire_is_offered_only_with_a_reason(self):
        self.page()
        self.p.value(self.READY)
        self.assertEqual(self.p.value("""(() => { const W = WY, H = W.H, out = [], look = () => { W.HEARTH.still = W.HEARTH.t = 0; W.sim(1.2); return W.HEARTH.on; };
          W.D.sk.fire = 500; out.push(look()); H.hp = W.S.hpMax * 0.4; out.push(look()); W.D.logs = [0, 0, 0, 0, 0, 0]; out.push(look()); W.D.logs = [0, 0, 0, 0, 0, 3]; out.push(look());
          W.D.logs = [6, 0, 0, 0, 0, 0]; W.spawn("skeleton", H.x + 6, H.z, 1, false, false); const f = W.G.foes[0]; f.st = "chase"; f.stun = 99; H.inv = 1e6; H.hp = W.S.hpMax * 0.4; out.push(look()); return out; })()"""),
            [False, True, False, False, False])                                   # well and warm; hurt; no logs; logs beyond them; a foe after them

    def test_a_remotes_ok_takes_the_offer_and_its_menu_has_them(self):
        self.page()
        self.p.value(self.READY)
        self.assertEqual(self.p.value("(() => { WY.HAND.other = false; tap('Enter'); return [WY.HAND.remote, WY.H.gather && WY.H.gather.job]; })()"), [True, "light"])
        rows = "(() => { WY.menu.show('pause'); const r = [...document.querySelectorAll('#pause .item')].map(e => e.dataset.do); WY.menu.hide(); return r; })()"
        self.assertTrue({"fire", "ride", "drink"} <= set(self.p.value(rows)))      # (arrows, OK and Back have no other way to a draught)
        n = self.p.value("(() => { WY.hold(true); WY.H.gather = null; WY.H.act = null; WY.H.cdD = 0; WY.H.hp = 5; WY.D.draughts = 3; WY.menu.show('pause'); WY.menu.focus([...document.querySelectorAll('#pause .item')].findIndex(e => e.dataset.do === 'drink')); tap('Enter'); return [WY.D.draughts, WY.H.heal > 0, WY.menu.at]; })()")
        self.assertEqual(n, [2, True, None])
        self.p.value("WY.HAND.remote = false; 1")
        self.assertFalse({"fire", "ride", "drink"} & set(self.p.value(rows)))               # (every other hand has a button for them)

    def test_a_remote_is_known_again_after_a_click_and_never_for_a_controller(self):
        self.page()
        self.p.value(self.READY)
        self.mouse("mousePressed", [480, 120], button="right", clickCount=1)
        self.mouse("mouseReleased", [480, 120], button="right", clickCount=1)
        self.p.value("tap('Escape'); WY.menu.hide(); 1")
        self.assertEqual(self.p.value("[WY.HAND.other, WY.HAND.remote]"), [True, False])
        self.assertGreater(self.walk("ArrowRight"), 1)
        self.assertEqual(self.p.value("[WY.HAND.other, WY.HAND.remote]"), [False, True])
        self.assertEqual(self.p.value("[WY.keyLabel('a'), WY.remoteNow()]"), ["OK", True])
        self.assertFalse(self.p.value("(() => { const was = WY.hand.pad; WY.hand.pad = () => true; const r = WY.remoteNow(); WY.hand.pad = was; return r; })()"))

    def test_a_dodge_breaks_a_blow_that_goes_on_by_itself(self):
        """attacking goes on by itself from the start now: a dodge as a blow would land still slows the world, whichever way it goes, out of the middle of a swing"""
        menus.WyrdMenus.open(self, "tv")
        menus.WyrdMenus.floor(self, 7)
        r = self.p.value("""(() => { WY.opts.auto = 1; const o = []; for (let k = 0; k < 8; k++) { fight(1, 2); const f = WY.G.foes[0], H = WY.H, G = WY.G; H.auto = false; H.keep = null; WY.press("a"); H.cdB = 0; for (let i = 0; i < 300 && !(f.st === "wind" && f.t < 0.03); i++) WY.sim(1 / 60);
          const act = H.act; H.inv = 0; H.yaw = Math.atan2(f.x - H.x, f.z - H.z) + k * Math.PI / 4; WY.dodge(); for (let i = 0; i < 16 && !(G.slow > 0); i++) WY.sim(1 / 60); o.push([act, G.slow > 0]); } return o; })()""")
        self.assertEqual([slow for _, slow in r], [True] * 8)
        self.assertGreater(sum(act == "atk" for act, _ in r), 4)                   # (now and then it falls between two swings)

    def test_nothing_is_written_over_the_delver(self):
        """at every size and height of the eye, with the dock open and shut: the skill's plate and the offer of a fire are clear of them, and at the height a game starts with so is the bar"""
        for size in ("tv", "wide", "phone", "upright"):
            with mock.patch.dict(menus.SIZES, {"wide": (1280, 720, 1, False), "phone": (844, 390, 2, True), "upright": (390, 844, 2, True)}):
                menus.WyrdMenus.open(self, size, 2)
            self.p.value(KEYS)
            self.p.value(STANDS)
            self.p.value("WY.menu.hide(); WY.D.logs = [6, 0, 0, 0, 0, 0]; WY.D.kin.have = ['stalker']; WY.D.kin.ride = 'stalker'; WY.level(30); WY.goto(-7, 40); WY.G.foes.length = 0; 1")
            for h in (0, 0.5, 1):
                for dock in (False, True):
                    with self.subTest(size=size, height=h, dock=dock):
                        r = self.p.value("""(async () => { const W = WY; W.cam(%s, 0); W.dockOpen(%s); W.gainSkill("wood", 5, W.H.x, W.H.y + 2, W.H.z); await new Promise(r => setTimeout(r, 1300)); const me = stands(), B = W.bar(), [w, h] = W.E.size(), T = W.TRKP;
                          return { me, plate: over(me, T), in: T[0] >= 0 && T[2] <= w && T[3] <= h, fire: W.AT.on && over(me, W.AT.fire), bar: B.on && me[3] > B.y - B.top, hearth: W.HEARTH.on }; })()""" % (h, json.dumps(dock)))
                        self.assertEqual([r["plate"], r["in"], r["fire"]], [False, True, False], r)
                        if h == 1:
                            self.assertFalse(r["bar"], r)


if __name__ == "__main__":
    unittest.main()
