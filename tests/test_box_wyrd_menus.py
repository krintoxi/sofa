"""Kharrow's menus and its long run, in a real browser: a mouse and a finger work them as a controller does, every word can
be read from a sofa and in the hand, and what a long evening leaves behind is let go.

1.1.127 adds the fight (foes that take turns, a dodge at the moment, a finishing blow) and the dock beside the play.
1.1.125 adds the way it plays: real keys, and what they do at once, a moment too soon, and in a menu.

1.1.124. Until then a mouse did nothing in the menus of a game played by pointing and clicking, a finger couldn't scroll
a long shop, a chosen row in a colour of its own was written in that colour on the light, and a phone's rows were 22 px."""
import functools
import http.server
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest

from tests.test_box_speed import BOX, Page, chrome, free_port

SIZES = {"tv": (960, 540, 2, False), "phone": (667, 375, 2, True), "small": (240, 135, 1, False)}
BAG = """(() => { const W = window.WY, D = W.D, kinds = ["weapon", "helm", "chest", "gloves", "boots", "ring", "charm"]; D.bag.length = 0;
  for (let i = 0; i < 24; i++) { const s = kinds[i % 7], it = W.makeItem(s, i % 6, 20 + i, i % 5, s === "weapon" ? "blade" : null); D.bag.push(i % 5 === 3 ? W.makeSetPiece(it) || it : it); }
  for (const s of kinds) D.gear[s] = W.makeItem(s, 3, 30, 2, s === "weapon" ? "blade" : null);
  D.sk.weave = W.WR.TOTAL[62]; D.fibre = [8, 6, 4, 0, 2, 0]; D.cloth = [9, 5, 3, 4, 2, 0]; D.ore = [6, 4, 2, 0, 0, 0]; D.thread = 40; D.coin = 2400; W.recalc(); return 1; })()"""
# every word on the screen that's up: the smallest, the chosen row's contrast with what's under it, the lowest row
LOOK = """(() => { const scr = document.querySelector("#view > .screen:not(.hidden)"), rgb = c => c.match(/[\\d.]+/g).map(Number);
  const lum = c => { const f = c.slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  let small = 99, what = "", low = 99, row = 999;
  for (const el of scr.querySelectorAll("*")) { const r = el.getBoundingClientRect(); if (!r.width) continue; const cs = getComputedStyle(el);
    if ([...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) { const px = parseFloat(cs.fontSize); if (px < small) { small = px; what = el.className + ": " + el.textContent.slice(0, 30); } }
    if (el.matches(".item:not(.slot):not(.card)")) row = Math.min(row, r.height); }
  const on = scr.querySelector(".item.on:not(.slot):not(.card)");
  if (on) { const bg = lum(rgb(getComputedStyle(on).backgroundColor)); for (const el of [on, ...on.querySelectorAll("span:not(.xp)")]) { const f = lum(rgb(getComputedStyle(el).color)); low = Math.min(low, (Math.max(f, bg) + .05) / (Math.min(f, bg) + .05)); } }
  return { small, what, low, row, sideways: document.documentElement.scrollWidth > innerWidth }; })()"""


@unittest.skipUnless(chrome(), "needs Chrome")
class WyrdMenus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=BOX))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.dir, cls.port = tempfile.mkdtemp(), free_port()
        cls.chrome = subprocess.Popen([chrome(), "--headless=new", "--no-sandbox", "--no-first-run", "--disable-dev-shm-usage", "--remote-debugging-port=%d" % cls.port, "--user-data-dir=" + cls.dir,
                                       "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--mute-audio", "--window-size=960,540", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.p = Page(cls.port, "about:blank")
        cls.p.call("Page.enable")

    @classmethod
    def tearDownClass(cls):
        cls.p.close()
        cls.chrome.terminate()
        cls.chrome.wait(10)
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def until(self, what, secs=60):
        for _ in range(int(secs * 5)):
            if self.p.value(what):
                return
            time.sleep(0.2)
        self.fail("never: " + what)

    def open(self, size, full=False):
        """full: the 3D way on its fuller look, asked for outright. Where there's no graphics card (GitHub's machines) the game draws
        flat by itself, and has no such bodies; it can still be made to draw them, on a picture small enough for a processor.
        A number: that rung, whatever its look."""
        w, h, scale, touch = SIZES[size]
        self.p.call("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": scale, "mobile": touch})
        self.p.call("Emulation.setTouchEmulationEnabled", {"enabled": touch, "maxTouchPoints": 5 if touch else 1})
        self.p.call("Page.navigate", {"url": "http://127.0.0.1:%d/games/wyrd/index.html?%s#test%s" % (self.server.server_port, time.time(), "&gl&rung=%d" % (6 if full is True else full) if full else "")})
        self.until("!!(window.WY && WY.E.ready && WY.W)")
        if full is True:
            self.assertEqual(self.p.value("[WY.E.mode, WY.E.rung.look, !!WY.E.g3]"), ["gl", 1, True])
        self.p.value("WY.begin()")
        self.until("WY.W.kind === 'town' && !document.querySelector('#view > .screen:not(.hidden)')")
        self.p.value("WY.level(34); 1")
        self.assertEqual(self.p.value(BAG), 1)

    def middle(self, sel):
        return self.p.value("(() => { const r = document.querySelector(%r).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()" % sel)

    def mouse(self, kind, at, **more):
        self.p.call("Input.dispatchMouseEvent", dict({"type": kind, "x": at[0], "y": at[1]}, **more))

    def click(self, sel):
        at = self.middle(sel)
        self.mouse("mouseMoved", [at[0] - 9, at[1]])
        self.mouse("mouseMoved", at)
        self.mouse("mousePressed", at, button="left", buttons=1, clickCount=1)
        self.mouse("mouseReleased", at, button="left", clickCount=1)

    def test_a_mouse_works_the_menus(self):
        self.open("tv")
        self.p.value("WY.menu.show('pause'); 1")
        at = self.middle("#pause [data-do=skills]")
        self.mouse("mouseMoved", [at[0] - 9, at[1]])
        self.mouse("mouseMoved", at)
        self.assertEqual(self.p.value("document.querySelector('#pause .on').dataset.do"), "skills")     # the one under it is chosen
        self.click("#pause [data-do=skills]")
        self.assertEqual(self.p.value("WY.menu.at"), "skills")
        self.click("#skillsHint [data-b=b]")                                 # …and the hint's Back is a button
        self.assertEqual(self.p.value("WY.menu.at"), "pause")
        self.click("#pause [data-do=resume]")
        self.assertFalse(self.p.value("WY.menu.at"))
        self.p.value("WY.openShop('loom'); 1")
        self.assertGreater(self.p.value("(() => { const l = document.getElementById('shoplist'); return l.scrollHeight - l.clientHeight; })()"), 100)
        self.mouse("mouseWheel", self.middle("#shoplist"), deltaX=0, deltaY=400)
        self.until("document.getElementById('shoplist').scrollTop > 50", 5)

    def test_a_finger_scrolls_a_long_shop_and_taps_a_row(self):
        self.open("phone")
        self.p.value("WY.openShop('loom'); 1")
        self.assertTrue(self.p.value("document.getElementById('view').classList.contains('hand')"))
        x, y = self.middle("#shoplist")
        first = self.p.value("[WY.menu.i, WY.D.cloth.join()]")
        self.p.call("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y + 60}]})
        for i in range(1, 9):
            self.p.call("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y + 60 - i * 15}]})
        self.p.call("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        self.assertGreater(self.p.value("document.getElementById('shoplist').scrollTop"), 60)
        self.assertEqual(self.p.value("[WY.menu.i, WY.D.cloth.join()]"), first)   # (drawn along, not tapped: nothing chosen)
        self.p.value("WY.menu.show('pause'); 1")
        x, y = self.middle("#pause [data-do=skills]")
        self.p.call("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        self.p.call("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        self.until("WY.menu.at === 'skills'", 5)

    def test_every_word_can_be_read(self):
        shops = ["loom", "smith", "stash", "kin", "herbalist", "furnace"]
        screens = ["WY.menu.show('%s')" % s for s in ("title", "slots", "create", "self", "pause", "bag", "arts", "skills", "options", "graphics", "box", "fallen", "ending")] + ["WY.openShop('%s')" % s for s in shops]
        for size, least, row in (("tv", 11.5, 0), ("phone", 10, 43.9)):      # (the TV's page is drawn at twice: 23 px; the bag's thirty slots are the phone's 10)
            self.open(size)
            for show in screens:
                self.p.value(show + "; 1")
                m = self.p.value(LOOK)
                self.assertGreaterEqual(m["small"], least, (size, show, m["what"]))
                self.assertGreaterEqual(m["low"], 4.5, (size, show))
                self.assertGreaterEqual(m["row"], row, (size, show))
                self.assertFalse(m["sideways"], (size, show))
            self.p.value("WY.menu.show('bag'); 1")
            off = self.p.value("(() => { const v = document.getElementById('view').getBoundingClientRect(); return [...document.querySelectorAll('#bag .slot, #bag .about')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.left < v.left + 4 || r.right > v.right - 4 || r.bottom > v.bottom); }).length; })()")
            self.assertEqual(off, 0, size)                                   # the whole bag is on the screen, clear of its edges

    # a key pressed and let go in the page, and the game stepped on in the same breath: no timing to be unlucky with
    KEYS = """window.K = (k, d) => window.dispatchEvent(new KeyboardEvent(d ? "keydown" : "keyup", { key: k, bubbles: true, cancelable: true }));
      window.tap = k => { K(k, 1); K(k, 0); }; window.still = () => { const H = WY.H; H.x = 0; H.z = 9; H.act = null; H.want = ""; H.cdB = H.cdX = H.cdY = 0; H.focus = 100; H.comboT = 0; WY.sim(0.5); return H; }; 1"""

    def test_every_smooth_letter_and_sign_is_on_the_sheet(self):
        """the last signs (a dot between two names, the arrows) once fell off the foot of the sheet and weren't drawn"""
        self.open("tv")
        r = self.p.value("""(() => { const E = WY.E, out = [];
          for (const face of [E.ui.look.face, "Courier New, monospace", "Arial Black, Verdana, sans-serif"]) { const ui = new window.Low3D.UI({ face, weight: 700 }), L = ui.letters(), line = L.line || 38;
            const look = list => { const c = ui.sheet(), g = c.getContext("2d"), fine = c.width / ui.sw, bad = [];
              for (const q of list) { const h = line + q.up, d = g.getImageData(q.u * fine, q.v * fine, q.w * fine, h * fine).data; let ink = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 60) ink++;
                if (!ink || q.v + h > ui.sh || q.u + q.w > ui.sw || L.list.some(p => p !== q && p.u < q.u + q.w && q.u < p.u + p.w && p.v < q.v + h && q.v < p.v + line + p.up) || q.u < 256 && q.v < 128) bad.push(q.c); }
              return bad; };
            const plain = L.list.filter(q => !q.up && q.c !== 0x85), small = look(plain), low = ui.sh; ui.grow(); out.push({ face, n: plain.length, bad: small, low, all: L.list.length, worse: look(L.list), high: ui.sh }); }
          return out; })()""")
        self.assertEqual(3, len(r))
        for f in r:
            self.assertEqual(107, f["n"], f)
            self.assertEqual([], f["bad"], f)
            self.assertEqual((180, []), (f["all"], f["worse"]), f)           # (and the accents, under them, once one is written)
            self.assertEqual((256, 512), (f["low"], f["high"]), f)

    def test_the_space_bar_dodges_in_play_and_chooses_in_a_menu(self):
        self.open("tv")
        self.p.value(self.KEYS)
        # standing: a hop back from what's faced, still facing it. Moving: a roll that way, and out of it at a run
        back = self.p.value("(() => { const H = still(); H.yaw = Math.PI; const z = H.z; tap(' '); const a = H.act; WY.sim(0.6); return [a, H.z - z, H.yaw, H.act]; })()")
        self.assertEqual((back[0], back[3]), ("roll", None))
        self.assertGreater(back[1], 1.5)
        self.assertAlmostEqual(back[2], 3.14159, 3)
        roll = self.p.value("(() => { const H = still(), x = H.x; K('d', 1); WY.sim(0.2); tap(' '); WY.sim(0.45); const a = H.x; WY.sim(0.1); const b = H.x; K('d', 0); return [a - x, b - a]; })()")
        self.assertGreater(roll[0], 4)
        self.assertGreater(roll[1], 0.4)
        # out of a swing at any moment of it, and kept if it comes a moment too soon
        self.assertEqual(self.p.value("(() => { const H = still(); WY.startAttack(); WY.sim(H.dur * 0.6); const a = H.act; tap(' '); return [a, H.act]; })()"), ["atk", "roll"])
        self.assertEqual(self.p.value("(() => { const H = still(); H.cdB = 0.2; tap(' '); const a = H.act; WY.sim(0.25); return [a, H.act]; })()"), [None, "roll"])
        # in a menu it says yes; it said back, and threw a player out of what they were choosing
        self.assertEqual(self.p.value("(() => { WY.menu.show('pause'); WY.menu.focus(3); tap(' '); return WY.menu.at; })()"), "arts")

    def test_blows_follow_on_and_land(self):
        self.open("tv")
        self.p.value(self.KEYS)
        # three presses, each a little early: one way, back the other, and the heavy one
        self.assertEqual(self.p.value("""(() => { const H = still(), seen = []; let last = -1; for (let i = 0; i < 80; i++) { if (i === 0) WY.startAttack(); else if (H.act === "atk" && H.combo < 2 && !H.want && H.dur - H.at < 0.1) tap("j");
          WY.sim(1 / 60); const k = H.act === "atk" ? H.combo : -1; if (k !== last) { last = k; if (k >= 0) seen.push(k); } } return seen; })()"""), [0, 1, 2])
        # a skill asked for mid-swing comes as soon as the blow has landed; the feet aren't rooted
        self.assertEqual(self.p.value("(() => { const H = still(); WY.startAttack(); WY.sim(0.1); tap('k'); for (let i = 0; i < 40 && H.act !== 'Whirl'; i++) WY.sim(1 / 60); return H.act; })()"), "Whirl")
        self.assertGreater(self.p.value("(() => { const H = still(), x = H.x; K('d', 1); WY.startAttack(); WY.sim(0.3); K('d', 0); return H.x - x; })()"), 0.4)
        # what's hit hangs on the blow a moment, and so does the delver
        self.p.value("WY.go(1); 1")
        self.until("WY.W.kind !== 'town' && WY.G.foes.length > 0")
        hit = self.p.value("""(() => { const H = WY.H, f = WY.G.foes.find(f => f.st !== "dead" && !f.boss && !f.fly); WY.G.foes.length = 0; WY.G.foes.push(f); f.hp = f.hpMax = 9999; H.x = f.x; H.z = f.z + 1.5; H.act = null; WY.startAttack();
          let held = 0, both = 0; for (let i = 0; i < 40; i++) { WY.sim(1 / 60); if (H.stop > 0) held++; if (H.stop > 0 && f.stop > 0) both++; } return [f.hp < 9999, held, both]; })()""")
        self.assertTrue(hit[0])
        self.assertTrue(1 <= hit[2] and hit[1] <= 8, hit)

    # a fight set out by hand: `n` foes that strike, `r` paces off all round, the rest of the floor's gone
    FIGHT = """window.fight = (n, r) => { const W = window.WY, H = W.H, G = W.G, fs = G.foes.filter(f => !f.boss && !f.elite && f.def.act === "melee").slice(0, n); G.foes.length = 0; G.slow = 0; H.act = null; H.hp = W.S.hpMax; H.cdB = H.inv = H.edge = H.fresh = 0; H.want = "";
      fs.forEach((f, i) => { const a = i / n * 6.283; f.x = H.x + Math.sin(a) * r; f.z = H.z + Math.cos(a) * r; f.st = "chase"; f.cd = 0; f.hp = f.hpMax = 9999; f.poise = f.poiseMax = 99; f.reel = f.stun = f.more = 0; f.home = [f.x, f.z]; G.foes.push(f); }); return fs.length; };
      window.openFloor = () => { const W = window.WY.W, H = window.WY.H, o = [0, 0], free = (x, z) => W.inside(x, z) && (W.blocks.push(x, z, 0.6, o), Math.hypot(o[0] - x, o[1] - z) < 0.01);
        for (let r = 0; r < 40; r += 2) for (let k = 0; k < 12; k++) { const x = H.x + Math.cos(k / 12 * 6.283) * r, z = H.z + Math.sin(k / 12 * 6.283) * r; let ok = free(x, z); for (let q = 0; ok && q < 16; q++) ok = free(x + Math.cos(q / 8 * 6.283) * (q < 8 ? 2.2 : 4.4), z + Math.sin(q / 8 * 6.283) * (q < 8 ? 2.2 : 4.4)); if (ok) { H.x = H.ox = x; H.z = H.oz = z; return true; } } return false; }; 1"""

    def floor(self, n):
        self.p.value("WY.go(%d); 1" % n)
        self.until("WY.W.kind !== 'town' && WY.W.fi === %d && WY.G.foes.length > 5" % n)
        self.p.value(self.FIGHT)

    def test_foes_take_turns_and_a_blow_can_be_walked_out_of(self):
        self.open("tv")
        self.floor(7)
        # six round the delver: never more than two strike at once, and every one of them has its turn
        most, struck = self.p.value("""(() => { if (fight(6, 3) < 6) return [9, 0]; const G = WY.G, had = new Set(); let most = 0; for (let i = 0; i < 1200; i++) { WY.H.hp = WY.S.hpMax; WY.sim(1 / 60);
          const now = G.foes.filter(f => f.st === "wind" || f.st === "strike"); most = Math.max(most, now.length); now.forEach(f => had.add(f)); } return [most, had.size]; })()""")
        self.assertEqual(most, 2)
        self.assertEqual(struck, 6)
        # one alone: stood in, its blow lands; walked round behind it as it comes, it doesn't
        # (on open floor: put past the hall's wall, the delver would be slid back in front of it)
        self.assertTrue(self.p.value("openFloor()"))
        blow = """(() => { fight(1, 2); const f = WY.G.foes[0], H = WY.H; for (let i = 0; i < 300 && !(f.st === "wind" && f.t < 0.12); i++) WY.sim(1 / 60); H.hp = WY.S.hpMax; H.inv = 0; if (%s) { H.x = f.x - Math.sin(f.yaw) * 1.6; H.z = f.z - Math.cos(f.yaw) * 1.6; }
          for (let i = 0; i < 60 && f.st !== "chase"; i++) WY.sim(1 / 60); return H.hp < WY.S.hpMax; })()"""
        self.assertEqual([self.p.value(blow % "false"), self.p.value(blow % "true")], [True, False])

    def test_a_dodge_at_the_moment_and_what_comes_of_it(self):
        self.open("tv")
        self.p.value("WY.opts.auto = 0; 1")                                  # (each blow asked for: with it going on by itself, see test_box_wyrd_hands)
        self.floor(7)
        # facing it (so it's a hop back, not one past it), gone as the blow would have landed: a breath of slow time, a sure next blow; and a strike straight out of the dodge
        slip = self.p.value("""(() => { fight(1, 2); const f = WY.G.foes[0], H = WY.H, G = WY.G; H.cdB = 0; for (let i = 0; i < 300 && !(f.st === "wind" && f.t < 0.03); i++) WY.sim(1 / 60); H.inv = 0; H.yaw = Math.atan2(f.x - H.x, f.z - H.z); WY.dodge(); for (let i = 0; i < 16 && !(G.slow > 0); i++) WY.sim(1 / 60);
          const slow = G.slow, sure = H.edge > 0, whole = H.hp === WY.S.hpMax; WY.sim(0.12); WY.press("a"); WY.sim(1 / 60); return [slow > 0, sure, whole, H.act, H.combo, H.sure]; })()""")
        self.assertEqual(slip, [True, True, True, "atk", 3, True])
        # whichever way it goes: back out of reach before the blow comes down, to a side, or past it
        ways = self.p.value("""[0, 1, 2, 3, 4, 5, 6, 7].map(k => { fight(1, 2); const f = WY.G.foes[0], H = WY.H, G = WY.G; H.cdB = 0; for (let i = 0; i < 300 && !(f.st === "wind" && f.t < 0.03); i++) WY.sim(1 / 60); H.inv = 0; H.yaw = Math.atan2(f.x - H.x, f.z - H.z) + k * Math.PI / 4; WY.dodge(); for (let i = 0; i < 16 && !(G.slow > 0); i++) WY.sim(1 / 60); return G.slow > 0; })""")
        self.assertEqual(ways, [True] * 8)
        # too soon, it's only a dodge
        self.assertFalse(self.p.value("(() => { fight(1, 6); WY.dodge(); WY.sim(0.5); return WY.G.slow > 0; })()"))

    def test_one_that_has_had_enough_reels_and_can_be_finished(self):
        self.open("tv")
        self.floor(7)
        out = self.p.value("""(() => { fight(3, 2); const f = WY.G.foes[0], H = WY.H; for (const g of WY.G.foes) g.cd = 99; f.poise = 0.1; H.yaw = Math.atan2(f.x - H.x, f.z - H.z); WY.startAttack(); for (let i = 0; i < 40 && !(f.reel > 0); i++) WY.sim(1 / 60); const reel = f.reel > 0, before = f.hp;
          for (let i = 0; i < 60 && H.act; i++) WY.sim(1 / 60); WY.startAttack(); const act = H.act; WY.sim(0.5); return [reel, act, f.reel > 0, (before - f.hp) / WY.S.dmg]; })()""")
        self.assertEqual(out[:3], [True, "finish", False])
        self.assertGreater(out[3], 2.4)                                      # (three blows' worth, less what a swing varies by)

    def test_a_powers_body_comes_down_when_its_warning_does(self):
        """Every lair's power, on the fuller look, through a move it warns of: drawn back until it lands, then down (or off at a run, for the
        Devourer, whose one blow is a charge); it falls when
        it's beaten; and no error in the graphics all the while."""
        self.open("small", full=True)
        for fi in (2, 5, 8, 11, 14, 17):
            out = self.p.value("""(async () => { const W = WY, frame = () => new Promise(r => requestAnimationFrame(r)); W.go(%d); for (let i = 0; i < 600 && !(W.W.fi === %d && W.G && W.G.foes.some(f => f.boss)); i++) await frame();
              const b = W.G.foes.find(f => f.boss), H = W.H, says = () => b.shows ? b.shows.fam : b.moves ? b.moves.fam : null; H.x = b.x; H.z = b.z + 5; W.S.hpMax = H.hp = 1e7; H.inv = 1e9; let back = 0, late = 0, down = 0, seen = "", moves = new Set();
              for (let i = 0; i < 1500 && !(back > 5 && down > 2); i++) { await frame(); H.hp = 1e7; if (b.st !== "move" || !(b.blow > 0.3) || b.move === "dive" || b.move === "charge" && !b.shows) continue; moves.add(b.move); const s = String(says()); seen = s; if (b.t < b.blow - 0.05) { if (/^back/.test(s)) back++; } else if (b.t > b.blow + 0.05) { if (/^down/.test(s) || b.move === "charge" && /^walk/.test(s)) down++; else if (/^back/.test(s)) late++; } }
              W.kill(b); for (let i = 0; i < 40; i++) await frame(); return { key: b.key, back, down, late, seen, dead: String(says()), moves: [...moves], gl: W.E.g3 ? W.E.g3.gl.getError() : -1 }; })()""" % (fi, fi))
            self.assertGreater(out["back"], 5, out)
            self.assertGreater(out["down"], 2, out)
            self.assertEqual([out["late"], out["dead"], out["gl"]], [0, "dead", 0], out)

    def test_a_power_thats_hit_goes_on_fighting(self):
        """A blow between a power's moves doesn't stop it: it starts move after move, struck all the while; its body keeps the
        warning's time though blows hold it; and a body made for one look isn't kept for the other."""
        self.open("small", full=True)
        for fi in (2, 5, 14):
            out = self.p.value("""(async () => { const W = WY, frame = () => new Promise(r => requestAnimationFrame(r)); W.go(%d); for (let i = 0; i < 600 && !(W.W.fi === %d && W.G && W.G.foes.some(f => f.boss)); i++) await frame();
              const b = W.G.foes.find(f => f.boss), H = W.H, begun = []; H.x = b.x; H.z = b.z + 3; W.S.hpMax = H.hp = 1e7; b.hp = b.hpMax = 1e8; W.sim(0.1); let was = b.step, hits = 0, off = 0, mine = null;
              for (let i = 0; i < 1500; i++) { H.hp = 1e7; if (i %% 24 === 0) { H.x = b.x; H.z = b.z + 2.6; H.act = null; const hp = b.hp; W.startAttack(); } const hp = b.hp; W.sim(1 / 60); if (b.hp < hp) hits++; if (b.step !== was) { was = b.step; begun.push(b.move); mine = W.G.tele.find(t => t.owner === b && t.kind !== "wave" && !(t.kind === "cone" && t.r < 5) && t.t < 0.03); }   // (not a swipe begun the same moment)
                const te = b.st === "move" && b.move !== "charge" && b.move !== "dive" && b.blow > 0 && mine; if (te && !te.done) off = Math.max(off, Math.abs(te.t - (b.t + b.lag) - (te.dur - b.blow))); }
              const heavy = b.bodyRef; await frame(); await frame(); const had = !!b.bodyRef, g = W.E.gov, at = g.rung, light = g.ladder.map(r => r.look || 0).lastIndexOf(0), full = g.ladder.map(r => r.look || 0).lastIndexOf(1), look = () => b.bodyRef.style ? !!b.bodyRef.style.fine : b.bodyRef.fine, looks = [];
              g.lock = true; for (const k of [full, light, full]) { g.set(k); for (let i = 0; i < 6; i++) await frame(); looks.push(look()); }
              return { key: b.key, st: b.st, hits, begun, off: +off.toFixed(3), had, looks }; })()""" % (fi, fi))
            self.assertGreater(out["hits"], 15, out)
            self.assertGreater(len(out["begun"]), 4, out)
            self.assertLess(out["off"], 0.05, out)
            self.assertEqual([out["had"], out["looks"]], [True, [True, False, True]], out)

    def test_a_charges_warning_lies_on_the_ground(self):
        """The strip a charge warns with follows the floor's rises and dips, all its length and width, in every lair that has one;
        and a power that's beaten while it's under the floor comes up to fall."""
        self.open("tv")
        for fi in (2, 11, 17):
            out = self.p.value("""(async () => { const W = WY, frame = () => new Promise(r => requestAnimationFrame(r)); W.go(%d); for (let i = 0; i < 600 && !(W.W.fi === %d && W.G && W.G.foes.some(f => f.boss)); i++) await frame();
              const b = W.G.foes.find(f => f.boss), on = W.W.on || W.W.h, at = [], m = { s: [0, 0, 0], n: 0, cap: 6000, v() { at.push([...m.s]); m.n++; } }; W.fxStrip(m, b.x, b.z, 0.7, 2.6, 0, 12, 255, 58, 74, 90, 0);
              const over = at.map(p => p[1] - on(p[0], p[2])), rise = at.map(p => p[1]), fx = Math.sin(0.7), fz = Math.cos(0.7), along = at.map(p => (p[0] - b.x) * fx + (p[2] - b.z) * fz), side = at.map(p => Math.abs((p[0] - b.x) * fz - (p[2] - b.z) * fx));
              let up = 0; for (let i = 0; i < at.length; i += 3) { const [p, q, r] = at.slice(i, i + 3); if ((q[2] - p[2]) * (r[0] - p[0]) - (q[0] - p[0]) * (r[2] - p[2]) > 0) up++; }
              W.H.inv = 1e9; b.st = "move"; b.move = "dive"; b.sink = 0.9; W.kill(b); W.sim(1); return { n: m.n, up, least: Math.min(...over), most: Math.max(...over), from: Math.min(...along), to: Math.max(...along), side: Math.max(...side), sink: b.sink, st: b.st }; })()""" % (fi, fi))
            self.assertGreater(out["n"], 100, out)
            self.assertEqual(out["up"] * 3, out["n"], out)     # every triangle faces up: one that doesn't isn't drawn
            self.assertAlmostEqual(out["least"], 0.09, 3, out)
            self.assertAlmostEqual(out["most"], 0.09, 3, out)
            self.assertEqual([round(out["from"], 3), round(out["to"], 3), round(out["side"], 3), out["sink"], out["st"]], [0, 12, 1.3, 0, "dead"], out)

    def test_the_dock_opens_beside_the_play(self):
        self.open("tv")
        self.p.value(BAG)
        self.p.value(self.KEYS)
        shown = "!document.getElementById('dock').classList.contains('hidden')"
        on = "[...document.querySelectorAll('#dockgrid .slot')].findIndex(e => e.classList.contains('on'))"
        self.p.value("still(); tap('i'); 1")
        self.assertEqual([self.p.value(shown), self.p.value("WY.menu.at")], [True, None])
        # the play goes on: the letters walk and strike, the arrows choose
        self.assertGreater(self.p.value("(() => { const H = still(), x = H.x; K('d', 1); WY.sim(0.3); K('d', 0); return H.x - x; })()"), 0.8)
        self.assertEqual(self.p.value("(() => { const H = still(), x = H.x; tap('ArrowRight'); tap('ArrowDown'); WY.sim(0.1); return [%s, H.x - x]; })()" % on), [7, 0])
        self.assertEqual(self.p.value("(() => { const H = still(); tap('j'); return H.act; })()"), "atk")
        # Enter wears what's chosen; Delete salvages, and a rare thing is asked about first
        self.assertTrue(self.p.value("(() => { const it = WY.D.bag[7]; tap('Enter'); return WY.D.gear[it.k] === it; })()"))
        self.assertEqual(self.p.value("(() => { const D = WY.D, r = D.bag.findIndex(i => i.r >= 2 && !i.m), n = D.bag.length; WY.DOCK.i = r; tap('Delete'); const asked = D.bag.length === n; tap('Delete'); return [asked, D.bag.length === n - 1]; })()"), [True, True])
        # what's found shows while it's open; each page has something to read; Esc shuts it, and nothing else
        self.assertTrue(self.p.value("(() => { const c = () => document.querySelectorAll('#dockgrid .slot:not(.empty)').length, n = c(); WY.D.bag.push(WY.makeItem('ring', 2, 20, 4)); WY.sim(0.6); return c() === n + 1; })()"))
        for page in ("gear", "skills", "kin"):
            self.assertTrue(self.p.value("(() => { WY.openDock('%s'); return document.getElementById('dockcard').textContent.length > 8; })()" % page), page)
        self.assertEqual(self.p.value("(() => { tap('Escape'); return [%s, WY.menu.at]; })()" % shown), [False, None])
        # a menu, or a fall, takes it away
        self.assertFalse(self.p.value("(() => { WY.openDock('bag'); WY.menu.show('pause'); WY.sim(0.1); return %s; })()" % shown))

    def test_the_dock_in_the_hand(self):
        self.open("phone")
        self.p.value(BAG)
        self.until("document.getElementById('view').classList.contains('hand')", 10)
        out = self.p.value("""(() => { WY.openDock("bag"); for (const a of document.getElementById("dock").getAnimations()) a.finish(); const d = document.getElementById("dock").getBoundingClientRect(), v = document.getElementById("view").getBoundingClientRect(); let low = 99, small = 99;
          for (const e of document.querySelectorAll("#dock .slot, #dock .dt, #dock .do:not(.no)")) { const r = e.getBoundingClientRect(); low = Math.min(low, r.width, r.height); }
          for (const e of document.querySelectorAll("#dockcard, #dockcard *")) small = Math.min(small, parseFloat(getComputedStyle(e).fontSize)); return [low, small, d.left >= v.left && d.right <= v.right && d.bottom <= v.bottom + 1, d.left, d.right, d.bottom, v.left, v.right, v.bottom]; })()""")   # (once it has slid in)
        self.assertGreaterEqual(out[0], 44)
        self.assertGreaterEqual(out[1], 11.9)
        self.assertTrue(out[2], out)

    def test_left_alone_it_rests_and_any_button_wakes_it(self):
        self.open("tv")
        self.p.value("WY.menu.hide(); WY.play(0); 1")
        self.until("WY.W.kind === 'town'")
        self.p.value("WY.idle(301); 1")                                      # a delver nobody has moved for five minutes: the pause menu
        self.until("WY.menu.at === 'pause'", 10)
        self.until("WY.resting()", 10)
        self.p.value("window.t0 = WY.G.t; 1")
        time.sleep(1.0)
        self.assertEqual(self.p.value("WY.G.t - t0"), 0)                     # …where nothing moves for no one
        self.p.press("ArrowDown", 40)
        self.assertFalse(self.p.value("WY.resting()"))
        self.assertGreater(self.p.value("WY.G.t - t0"), 0)
        self.p.value("WY.idle(700); 1")
        self.assertTrue(self.p.value("WY.resting()"))
        self.mouse("mouseMoved", [300, 300])
        self.mouse("mouseMoved", [320, 300])
        self.assertFalse(self.p.value("WY.resting()"))

    def test_what_a_long_evening_leaves_is_let_go(self):
        self.open("tv")
        out = self.p.value("""(() => { const W = WY, D = W.D, put = (r, x, t) => W.G.drops.push({ kind: "item", item: W.makeItem("helm", 1, 10, r), x, z: 0, y: 0, t }); W.play(0); const G = W.G; G.drops.length = 0; const hx = W.H.x;
          put(1, hx + 300, 700); put(4, hx + 300, 700); put(1, hx + 300, 10); put(1, hx + 5, 700); W.sim(21); const far = G.drops.map(d => [d.item.r, Math.round(d.x - hx)]);
          for (let i = 0; i < 200; i++) put(1, hx + 300, 0); W.sim(21); const many = G.drops.length;
          D.bag.length = 0; while (D.bag.length < 30) D.bag.push(W.makeItem("ring", 1, 12, 1)); D.stash = []; while (D.stash.length < 40) D.stash.push(W.makeItem("ring", 1, 12, 1));
          D.bars = [99, 99, 99, 99, 99, 99]; D.coin = 90000; W.openShop("smith"); const bars = D.bars.join(); for (let i = 0; i < 5; i++) W.shopDo(i);
          return { far, many, stash: D.stash.length, same: D.bars.join() === bars }; })()""")
        self.assertEqual(sorted(r for r, _ in out["far"]), [1, 1, 4])        # the old far one went: not the new, the near or the Legendary
        self.assertLessEqual(out["many"], 80)
        self.assertEqual([out["stash"], out["same"]], [40, True])            # nowhere to put it: not made, and nothing spent

    def test_a_save_from_before_the_name_opens(self):
        """1.1.141 called the game Kharrow. What it keeps is still kept under "wyrd", where players' delvers are: one put there
        as the page before it did is on the title, opens as it was, and is kept there again."""
        self.open("tv")
        self.p.value("WY.D.name = 'Oldhand'; WY.play(0); 1")
        byname = """const BYNAME = (k, v) => v && typeof v === "object" && !Array.isArray(v) ? Object.keys(v).sort().reduce((o, q) => (o[q] = v[q], o), {}) : v;"""       # (what's in it, whatever order a piece's parts were written in)
        self.p.value("""(() => { """ + byname + """const s = JSON.parse(localStorage.getItem("wyrd")); s.opts.music = 2; s.opts.pixels = 0; const d = s.slots[0];
          window.__was = JSON.stringify([d.name, d.level, d.coin, d.thread, d.bag, d.gear, d.sk, d.cloth, d.gates, d.well], BYNAME);
          sessionStorage.setItem("was", window.__was); localStorage.setItem("wyrd", JSON.stringify(s)); return 1; })()""")
        self.p.call("Page.navigate", {"url": "http://127.0.0.1:%d/games/wyrd/index.html?%s#test" % (self.server.server_port, time.time())})
        self.until("!!(window.WY && WY.E.ready && WY.W) && sessionStorage.getItem('was')")
        self.assertEqual(self.p.value("[document.title, document.querySelector('h1.logo').textContent]"), ["Kharrow", "Kharrow"])
        self.until("!!document.querySelector('[data-do=continue]')")
        self.assertEqual(self.p.value("document.querySelector('[data-do=continue]').textContent"), "ContinueOldhand, level 34")
        self.until("document.querySelector('[data-do=continue]').getBoundingClientRect().height > 0")
        self.click("[data-do=continue]")
        self.until("WY.D && WY.D.name === 'Oldhand' && !document.querySelector('#view > .screen:not(.hidden)')")
        out = self.p.value("""(() => { """ + byname + """const d = WY.D, s = JSON.parse(localStorage.getItem("wyrd"));
          return { same: JSON.stringify([d.name, d.level, d.coin, d.thread, d.bag, d.gear, d.sk, d.cloth, d.gates, d.well], BYNAME) === sessionStorage.getItem("was"),
            opts: [s.opts.music, s.opts.pixels], kept: s.slots[0].name, keys: Object.keys(localStorage).filter(k => /kharrow/i.test(k)) }; })()""")
        self.assertEqual(out, {"same": True, "opts": [2, 0], "kept": "Oldhand", "keys": []})
        self.p.value("localStorage.removeItem('wyrd'); 1")


if __name__ == "__main__":
    unittest.main()
