"""Kharrow's menus in old bronze, in a real browser: every heading is cast, the thread is always round what's chosen, and the
longest words and the fullest lists there can be stay inside their pieces, on a TV and in the hand.

The pieces are cast once by tools/wyrd-bronze.mjs and carried in the page."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

from tests import test_box_wyrd_menus as menus
from tests.test_box_speed import BOX, chrome

PAGE = os.path.join(BOX, "games", "wyrd", "index.html")
TOOL = os.path.join(os.path.dirname(os.path.dirname(BOX)), "tools", "wyrd-bronze.mjs")
SCREENS = ["WY.menu.show('%s')" % s for s in ("title", "slots", "create", "self", "pause", "bag", "skills", "options", "graphics", "box", "fallen", "ending")]
SHOPS = ["WY.openShop('%s')" % s for s in ("loom", "smith", "stash", "kin", "herbalist", "furnace")]
WAYS = ["WY.openWay(%s)" % s for s in ("null", "{ kind: 'well', id: 1, reg: 1, x: 0, y: 0, z: 0 }", "{ kind: 'portal', id: 0, x: 0, y: 0, z: 0 }")]
TOOLS = """window.box = e => { const r = e.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height, x: r.left + r.width / 2, y: r.top + r.height / 2 }; };
  window.up = () => document.querySelector("#view > .screen:not(.hidden)"); window.calm = () => { for (const a of document.getAnimations()) a.finish(); WY.tie(); for (const a of document.getAnimations()) a.finish(); };
  /* where the thread is, against the chosen thing: how far its foot is from the row's middle (or a round thing's top), in rows */
  window.held = () => { calm(); const s = up(), on = s.querySelector(".item.on"), w = document.querySelector(".wound"), t = document.querySelector(".strand"), o = box(on), W = box(w), T = box(t), round = on.matches(".slot, .sk"), card = on.matches(".card");
    return { in: s.contains(w) && s.contains(t), across: T.x > o.l && T.x < o.r, foot: (T.b - (round || card ? o.t : o.y)) / o.h, wound: round ? getComputedStyle(w).visibility === "hidden" : getComputedStyle(w).visibility !== "hidden" && Math.abs(W.x - T.x) < 1.5, long: T.h }; };
  /* what runs out of its piece: a row's words past the row, a slab's words past the slab */
  window.spills = () => { calm(); const s = up(), out = [], v = box(document.getElementById("view"));
    for (const e of s.querySelectorAll(".item:not(.slot), .lintel, .held, .cast")) { const q = box(e); if (!q.w) continue; if (e.matches(".item")) { const R = document.createRange(); R.selectNodeContents(e); let was = null; for (const n of [R, ...e.children]) { const w = box(n); if (!w.w || n.matches && n.matches(".bigring")) continue; if (w.l < q.l - 1 || w.r > q.r + 1 || w.b > q.b + 1) out.push("past its row: " + e.textContent.slice(0, 60)); if (n !== R && !e.matches(".card, .sk")) { if (was && w.l < was - 1) out.push("words over words: " + e.textContent.slice(0, 60)); was = w.r; } } } if (q.l < v.l - 1 || q.r > v.r + 1) out.push("off " + e.className + e.textContent.slice(0, 40)); }
    for (const e of s.querySelectorAll(".lintel")) { const h = e.querySelector("h2"), k = e.querySelector(".held"), L = box(e), H = box(h); if (H.w > L.w * 0.94) out.push("heading " + h.getAttribute("aria-label")); if (k && box(k).w && box(k).l < H.r - 1 && box(k).r > H.l) out.push("held over " + h.getAttribute("aria-label"));
      const b = s.querySelector(":scope > .sofa-tbar"); if (b && b.style.display !== "none" && H.w && box(b).r > H.l) out.push("back over " + h.getAttribute("aria-label")); }
    return out; }; 1"""


@unittest.skipUnless(chrome(), "needs Chrome")
class WyrdBronze(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until, start = menus.WyrdMenus.until, menus.WyrdMenus.open

    def open(self, size, **more):
        """the menus' own sizes, and two more: a phone held upright, a touch tablet"""
        menus.SIZES.setdefault("upright", (375, 667, 2, True)); menus.SIZES.setdefault("tablet", (1024, 768, 1, True))
        self.start(size, **more)
        self.p.value(TOOLS)

    def test_every_piece_is_in_the_page_and_opens(self):
        self.open("tv")
        r = self.p.value("""(async () => { const css = document.getElementById("bronze").textContent, all = [...css.matchAll(/url\\((data:image\\/webp;base64,[^)]+)\\)/g)].map(m => m[1]), bad = [];
          for (const u of all) { const i = new Image(); i.src = u; try { await i.decode(); if (!i.width) bad.push(u.slice(0, 60)); } catch (e) { bad.push(u.slice(0, 60)); } } return { n: all.length, bad, size: css.length }; })()""")
        self.assertEqual((r["n"], r["bad"]), (28, []))
        self.assertLess(r["size"], 400000)                                    # (it's in every copy of the page)

    def test_every_heading_is_cast(self):
        self.open("tv")
        for show in SCREENS + SHOPS + WAYS:
            r = self.p.value("(() => { %s; calm(); const h = up().querySelector('.lintel h2'); return h ? [h.getAttribute('aria-label'), h.className, [...h.querySelectorAll('i:not(.gap)')].map(i => box(i).w > 3 && getComputedStyle(i).backgroundImage !== 'none')] : null; })()" % show)
            if "title" in show:
                self.assertIsNone(r)
                continue
            self.assertTrue(r[0], show)
            self.assertEqual(r[1], "cast", r)
            self.assertEqual(r[2], [True] * len(re.sub("[ ]", "", r[0])), r)
        # each well has a name of its own, and so has each page of the ending; every one can be cast, and fits its beam
        names = self.p.value("WY.WELLS.concat(WY.ENDING.map(e => e[0]))")
        self.assertGreater(len(names), 12)
        self.p.value("WY.openWay(null); 1")
        for n in names:
            self.assertEqual(self.p.value("(() => { const h = document.getElementById('wayTitle'); WY.castWord(h, %r); return [h.className, spills()]; })()" % n), ["cast", []], n)
        # one with a sign that was never cast is written, not lost
        self.assertEqual(self.p.value("(() => { const h = document.getElementById('wayTitle'); WY.castWord(h, 'Depth 3'); return [h.className, h.textContent]; })()"), ["", "Depth 3"])

    def test_the_thread_is_round_whats_chosen(self):
        for size in ("tv", "phone"):
            self.open(size)
            for show in SCREENS + SHOPS + WAYS:
                self.p.value(show + "; 1")
                n = self.p.value("WY.menu.items().length")
                for i in sorted({0, 1, n // 2, n - 1} & set(range(n))):
                    self.p.value("WY.menu.focus(%d); WY.sim(0.1); 1" % i)
                    r = self.p.value("held()")
                    self.assertTrue(r["in"] and r["across"] and r["wound"], (size, show, i, r))
                    self.assertAlmostEqual(r["foot"], 0, delta=0.2, msg=(size, show, i, r))

    def test_the_thread_lets_go_of_a_row_scrolled_away(self):
        self.open("tv")
        self.p.value("WY.openShop('loom'); WY.menu.focus(0); WY.sim(0.1); 1")
        self.assertTrue(self.p.value("held()")["wound"])
        self.p.value("(async () => { const l = document.getElementById('shoplist'); l.scrollTop = 9999; await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); calm(); return 1; })()")
        r = self.p.value("(() => { const l = box(document.getElementById('shoplist')), t = box(document.querySelector('.strand')); return [getComputedStyle(document.querySelector('.wound')).visibility, t.b >= l.t - 2 && t.b <= l.b + 2]; })()")
        self.assertEqual(r, ["hidden", True])

    def test_the_fullest_lists_stay_in_their_pieces(self):
        for size in ("tv", "phone", "upright", "tablet"):
            self.open(size)
            self.p.value("""(() => { const W = WY, D = W.D; D.logs = [9, 9, 9, 9, 9, 9]; D.ore = [60, 40, 20, 9, 9, 9]; D.bars = [30, 30, 30, 30, 30, 30]; D.store = D.store || {}; D.coin = 1234567; D.thread = 9876; D.gems = D.gems.map(() => 3); D.herbs = [9, 9, 9, 9, 9, 9]; D.embers = 99;
              for (const c of W.WR.KIN) { D.kin.have.push(c.id); D.kin[c.kind === "pet" ? "pet" : "ride"] = c.id; } for (const k in D.sk) D.sk[k] = W.WR.TOTAL[60]; W.recalc(); return 1; })()""")
            out = {show: self.p.value("(() => { %s; return spills(); })()" % show) for show in SCREENS + SHOPS + WAYS}
            self.assertEqual({k: v for k, v in out.items() if v}, {}, size)
            # down on a floor there's a way home too, and a TV's remote has rows for what it has no button for: the longest pause there is
            self.p.value("WY.HAND.remote = %s; WY.menu.show('pause'); WY.press('start'); WY.go(7); 1" % json.dumps(size == "tv"))   # (closed as a player closes it: the play goes on)
            self.until("WY.W.kind !== 'town'")
            r = self.p.value("(() => { WY.menu.show('pause'); calm(); const n = WY.menu.items(); return { n: n.length, spills: spills(), last: box(n[n.length - 1]).b, hint: box(document.getElementById('pauseHint')).t, foot: box(document.getElementById('view')).b, least: Math.min(...n.map(e => box(e).h)) }; })()")
            self.assertEqual(r["spills"], [], r)
            self.assertIn(r["n"], (12,) if size == "tv" else (9, 11), r)      # (eleven with a foe about, whose fight has a thumb's two buttons)
            if size == "tv":
                self.assertLess(r["last"], r["hint"], r)

    def test_a_pieces_card_has_room_for_all_it_says(self):
        self.open("tv")
        # every kind and rarity, with all a piece can have on it: knots, a lining, a temper, a set
        r = self.p.value("""(() => { const W = WY, D = W.D, bad = []; let n = 0;
          for (const s of ["weapon", "helm", "chest", "gloves", "boots", "ring", "charm"]) for (let k = 0; k < 6; k++) for (let q = 0; q < 5; q++) { const a = W.makeItem(s, 5, 48, q, s === "weapon" ? "staff" : null), it = q === 3 && W.makeSetPiece(a) || a; it.kn = [-1, 4]; it.ln = s === "weapon" ? 0 : 6; it.up = 5; D.bag.length = 0; D.bag.push(it);
            W.menu.show("bag"); W.menu.focus(0); W.sim(0.05); const e = document.getElementById("bagabout"); n++; if (e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1) bad.push([s, q, e.scrollHeight - e.clientHeight, e.textContent.slice(0, 60)]); }
          const st = document.getElementById("herostats"); return { n, bad, stats: st.scrollHeight - st.clientHeight }; })()""")
        self.assertEqual((r["n"], r["bad"]), (210, []))
        self.assertLessEqual(r["stats"], 1)
        # and each skill's slab, at every step of what it says
        r = self.p.value("""(() => { const W = WY, bad = []; for (const L of [1, 14, 40, 62, 74, 75]) { for (const k in W.D.sk) W.D.sk[k] = W.WR.TOTAL[L]; W.menu.show("skills"); for (let i = 0; i < 6; i++) { W.menu.focus(i); W.sim(0.05); const e = document.getElementById("skillabout"); if (e.scrollHeight > e.clientHeight + 1) bad.push([L, i, e.scrollHeight - e.clientHeight]); } } return bad; })()""")
        self.assertEqual(r, [])

    def test_the_card_counts_what_is_set_in_a_piece_too(self):
        """what a piece rolled, the gems in it and its lining are one sum, and what's worn is weighed the same way"""
        self.open("tv")
        r = self.p.value("""(() => { const W = WY, D = W.D, mk = (a, kn, ln, p) => Object.assign(W.makeItem("chest", 2, 20, 2), { a, kn, ln, p, up: 0, set: null, m: null }); const say = (worn, held) => { D.gear.chest = worn; D.bag.length = 0; D.bag.push(held); W.menu.show("bag"); W.menu.focus(0); W.sim(0.05);
            const e = document.getElementById("bagabout"); return [[...e.querySelectorAll(".ln")].map(l => (l.querySelector("b") || { textContent: "" }).textContent.trim()), (e.querySelector(".was .worse") || { textContent: "" }).textContent]; };
          const might = W.WR.GEMS.findIndex(g => g.power === "might") * 3; return { a: say(mk([["vigor", 20]], [might + 1], 3, 10), mk([["vigor", 25]], [], 0, 12)), b: say(mk([["might", 5]], [might], 0, 10), mk([["might", 7]], [], 0, 10)), c: say(mk([], [], 0, 10), mk([["guard", 4]], [might], 0, 10)), none: say(null, mk([["guard", 4]], [], 0, 10)) }; })()""")
        self.assertEqual(r["a"], [["\u25b2 2", "\u25bc 10"], "You'd lose +9% damage"])       # 25 life against 20 and a lining's 15; the gem goes
        self.assertEqual(r["b"], [["", "\u25bc 2%"], ""])                                   # 7 against 5 and a gem's 4
        self.assertEqual(r["c"], [["", "\u25b2 4", "\u25b2 4%"], ""])                       # a power that's only in the gem says so there
        self.assertEqual(r["none"][0], ["", ""])

    def test_a_coloured_row_is_ink_once_its_chosen(self):
        """a well's rows and a gate's have a colour of their own; chosen, they're ink on the bronze, and what's short stays marked"""
        self.open("tv")
        for show in WAYS[1:] + ["WY.openShop('loom')"]:
            r = self.p.value("(() => { WY.D.gates = [0, 1, 2]; %s; const on = WY.menu.items().map((e, i) => { WY.menu.focus(i); return [e.classList.contains('off'), getComputedStyle(e).color]; }); return on; })()" % show)
            self.assertTrue(r)
            for off, col in r:
                self.assertEqual(col, "rgb(244, 234, 210)" if off else "rgb(20, 16, 11)", show)
        r = self.p.value("(() => { WY.D.bars = [0, 0, 0, 0, 0, 0]; WY.D.store.bars = [0, 0, 0, 0, 0, 0]; WY.openShop('smith'); WY.menu.focus(0); return getComputedStyle(document.querySelector('#shoplist .on .lack')).color; })()")
        self.assertEqual(r, "rgb(255, 154, 122)")

    def test_the_docks_card_has_room_too(self):
        self.open("tv")
        r = self.p.value("""(() => { const W = WY, D = W.D, bad = []; for (const s of ["weapon", "helm", "chest", "gloves", "boots", "ring", "charm"]) { const it = W.makeItem(s, 3, 40, 3, s === "weapon" ? "blade" : null); it.kn = [-1, 4]; it.n = "Prospector's Silverstring Recurve of the Mountain"; D.bag.length = 0; D.bag.push(it); W.openDock("bag"); W.sim(0.3);
            const e = document.getElementById("dockcard"), d = box(document.getElementById("dock")), v = box(document.getElementById("view")); if (e.scrollHeight > e.clientHeight + 1 || d.b > v.b) bad.push([s, e.scrollHeight, e.clientHeight, d.b]); W.closeDock(); } return bad; })()""")
        self.assertEqual(r, [])

    def test_a_powers_life_is_clear_of_yours_under_the_thumbs(self):
        for size in ("phone", "tablet", "tv"):
            self.open(size)
            self.p.value("WY.menu.hide(); WY.go(2); 1")
            self.until("!!WY.boss()")
            self.p.value("WY.boss().st = 'idle'; WY.H.inv = 99; WY.hold(true); 1")
            self.until("WY.bar().boss[2] > 0", 10)
            r = self.p.value("(() => { const b = WY.bar(); return { boss: [...b.boss], own: b.own, w: WY.E.size()[0] }; })()")
            self.assertTrue(0 < r["boss"][0] < r["boss"][2] < r["w"], (size, r))
            if size != "tv":                                                  # (on a TV yours is at the foot of the picture)
                self.assertGreater(r["boss"][0], r["own"], (size, r))
            self.p.value("WY.hold(false); 1")

    def test_a_shop_says_what_a_thing_takes_and_what_there_is(self):
        self.open("tv")
        r = self.p.value("""(() => { const W = WY, D = W.D; D.bars = [8, 0, 0, 0, 0, 0]; D.store.bars = [0, 0, 0, 0, 0, 0]; D.coin = 25; W.openShop("smith"); W.menu.focus(1); const card = () => [...document.querySelectorAll("#shopnow .ln")].map(e => e.textContent + (e.querySelector(".worse") ? " short" : "")), a = card();
          W.shopDo(1); const b = card(); return { a, b, coin: D.coin, bars: D.bars[0], held: document.getElementById("shopHeld").textContent }; })()""")
        self.assertEqual(r["a"], ["3 copper barshave 8", "20have 25"])
        self.assertEqual((r["coin"], r["bars"], r["held"]), (5, 5, "540"))
        self.assertEqual(r["b"], ["3 copper barshave 5", "20have 5 short"])          # (made one: what's left is said at once)

    def test_a_worn_piece_is_marked_and_beads_say_how_rare(self):
        self.open("tv")
        r = self.p.value("""(() => { const W = WY; W.menu.show("bag"); W.sim(0.05); const it = W.D.bag[W.menu.i]; return { mark: [...document.querySelectorAll("#worn .cmp")].map(e => e.className.includes("worn-" + it.k)), beads: [...document.querySelectorAll("#baggrid .slot.pic")].every((e, i) => +e.dataset.r === W.D.bag[i].r && getComputedStyle(e).backgroundImage !== "none") }; })()""")
        self.assertEqual(r, {"mark": [True], "beads": True})

    def test_a_menu_costs_no_drawing_once_its_up(self):
        """a menu that covers the picture stops the game drawing, and nothing in it moves by itself"""
        self.open("tv")
        self.p.value("WY.menu.show('bag'); 1")
        self.until("document.getAnimations().filter(a => a.playState === 'running').length === 0", 5)
        n = self.p.value("(async () => { let n = 0; const o = new MutationObserver(l => n += l.length); o.observe(document.getElementById('view'), { subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'style'] }); await new Promise(r => setTimeout(r, 1500)); o.disconnect(); return n; })()")
        self.assertEqual(n, 0)


class WyrdBronzeTool(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node") and shutil.which("cwebp"), "needs node and cwebp")
    def test_the_tool_makes_what_the_page_has(self):
        """the pieces in the page are what the tool casts: cast again into a copy, the rules are the same ones in the same order (a
        picture's own bytes are the packer's, and another version of it may pack them otherwise)"""
        with tempfile.TemporaryDirectory() as d:
            for f in ("tools", "deploy/sofa-box/games/wyrd"):
                os.makedirs(os.path.join(d, f))
            shutil.copy(TOOL, os.path.join(d, "tools")); shutil.copy(PAGE, os.path.join(d, "deploy/sofa-box/games/wyrd"))
            subprocess.run(["node", os.path.join(d, "tools", "wyrd-bronze.mjs")], check=True, capture_output=True, timeout=120)
            rules = []
            for p in (PAGE, os.path.join(d, "deploy/sofa-box/games/wyrd/index.html")):
                with open(p, encoding="utf-8") as f:
                    html = f.read()
                css = html[html.index('<style id="bronze">'):]
                rules.append(re.sub(r"base64,[^)]+", "", css[:css.index("</style>")]))
            self.assertEqual(rules[0], rules[1])


if __name__ == "__main__":
    unittest.main()
