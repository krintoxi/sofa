"""Kharrow's work: a delver who goes on to the next rock, tree or herb, who works while nobody plays and tells it once, who walks to a
place on the map, and who can salvage lesser finds as they pick them up."""
import time
import unittest

from tests import test_box_wyrd_menus as menus

# the page's clock can be put on (or back), a node of a kind stood by, and a while of play run with what was seen on the way
KIT = """window.realNow = Date.now.bind(Date); window.shift = 0; Date.now = () => realNow() + shift; window.gone = s => { WY.hold(false); WY.sim(0.6); shift += s * 1000; WY.sim(0.6); return WY.menu.at; };
window.empty = () => { const D = WY.D; for (const k of ["ore", "logs", "bars"]) for (let t = 0; t < 6; t++) D[k][t] = D.store[k][t] = 0; for (let t = 0; t < 6; t++) D.herbs[t] = D.fibre[t] = D.cloth[t] = 0; };
window.sum = a => a.reduce((n, q) => n + q, 0);
window.nodeOf = (kind, t) => { const H = WY.H; return WY.W.nodes.filter(n => n.kind === kind && n.on && !n.hidden && (t == null || n[kind] === t)).sort((a, b) => Math.hypot(a.x - H.x, a.z - H.z) - Math.hypot(b.x - H.x, b.z - H.z))[0]; };
window.workAt = (kind, t) => { const n = nodeOf(kind, t); if (!n) return null; WY.GO.way.length = 0; WY.GO.thing = WY.GO.far = WY.H.gather = null; WY.TOIL.on = false; WY.goto(n.x + 1.5, n.z + 0.6); WY.sim(0.05); WY.interact(n); return n; };
window.watch = (secs, each) => { for (let t = 0; t < secs; t += 0.5) { WY.sim(0.5); if (each && each(t) === false) return t; } return secs; }; 1"""


@unittest.skipUnless(menus.chrome(), "no Chrome here")
class WyrdWork(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until, middle, mouse, click = menus.WyrdMenus.until, menus.WyrdMenus.middle, menus.WyrdMenus.mouse, menus.WyrdMenus.click

    def ready(self, size="tv", full=False):
        menus.SIZES.setdefault("upright", (375, 667, 2, True)); menus.SIZES.setdefault("tablet", (1024, 768, 1, True))
        menus.WyrdMenus.open(self, size, full)
        self.assertEqual(self.p.value(KIT), 1)
        self.p.value("WY.hold(true); WY.save.opts.work = 1; WY.save.opts.junk = 0; empty(); 1")

    # ---- what so long away comes to
    def test_away_work_is_a_twentieth_of_the_pace_and_eight_hours_at_most(self):
        self.ready()
        r = self.p.value("""(() => { const R = WY.WR, o = { xp: R.TOTAL[30], tier: 1, tool: 2, embers: 0, heat: 0, stock: [0, 0, 0, 0, 0, 0] }, h = n => R.away("mine", n * 3600, o), each = R.swing(2) / R.chance(30, 1) + R.AWAY.gap.mine;
          return { eight: h(8).n, day: h(24).n, week: h(168).n, four: h(4).n, soon: R.away("mine", 299, o).n, same: JSON.stringify(h(8)) === JSON.stringify(h(8)), least: 8 * 3600 / 20 / each, xp: h(8).xp, made: h(8).made }; })()""")
        self.assertEqual((r["day"], r["week"], r["soon"], r["same"]), (r["eight"], r["eight"], 0, True), r)
        self.assertTrue(0 <= r["eight"] - r["least"] < r["least"] * 0.2, r)       # (a little more than at the level it began at: it's learned on the way)
        self.assertTrue(r["four"] <= r["eight"] / 2 + 1, r)
        self.assertEqual(r["xp"], r["eight"] * 18)
        self.assertEqual(r["made"], [0, r["eight"], 0, 0, 0, 0])

    def test_the_pace_away_is_taken_from_the_pace_there(self):
        """what the rules think a steady hand gathers is what the game's own delver does gather, near enough"""
        self.ready()
        for kind, job, bag in (("ore", "mine", "ore"), ("tree", "wood", "logs")):
            r = self.p.value("""(() => { const W = WY, D = W.D, R = W.WR; empty(); for (const k in D.sk) D.sk[k] = R.TOTAL[20]; D.tools.pick = D.tools.axe = 1; for (const k in D.gear) if (k !== "weapon") D.gear[k] = null; D.kin.pet = null; W.recalc(); W.luck(5); if (!workAt("%s", 0)) return null; W.G.foes.length = 0; watch(600, () => { W.G.foes.length = 0; });
              return [sum(D.%s) + sum(D.store.%s), 600 / (R.swing(1) / R.chance(21, 0) + R.AWAY.gap.%s)]; })()""" % (kind, bag, bag, job))
            self.assertTrue(0.7 < r[0] / r[1] < 1.4, (job, r))

    def test_away_work_never_takes_a_skill_to_its_top(self):
        self.ready()
        r = self.p.value("""(() => { const R = WY.WR, top = R.TOTAL[R.MAX], go = (job, xp, st) => R.away(job, 28800, { xp, tier: 5, tool: 5, can: true, embers: 500, heat: 0, stock: st || [0, 0, 0, 0, 0, 5000] }), out = [];
          for (const job of ["mine", "wood", "herb", "smith", "fire", "weave"]) for (const xp of [top - 40, top - 1, top, top - 3000]) { const a = go(job, xp); out.push(a.n > 0 && (xp >= top ? a.xp === 0 : xp + a.xp <= top - 1)); } return out; })()""")
        self.assertEqual(r, [True] * 24)

    def test_smelting_away_uses_what_there_is_and_no_more(self):
        self.ready()
        r = self.p.value("""(() => { const R = WY.WR, go = (stock, embers, heat, L) => { const a = R.away("smith", 28800, { xp: R.TOTAL[L], stock, embers, heat }); return [a.made, a.used, a.embers, a.heat]; };
          return [go([10, 4, 23, 0, 0, 0], 3, 2, 30), go([10, 0, 9, 0, 0, 0], 0, 0, 30), go([5, 5, 5, 5, 5, 5], 9, 0, 1), go([0, 0, 0, 0, 0, 0], 9, 0, 60)]; })()""")
        self.assertEqual(r[0], [[10, 4, 17, 0, 0, 0], [10, 4, 17, 0, 0, 0], 0, 0])     # (two bars' heat and three embers: seventeen of the silver)
        self.assertEqual(r[1], [[10, 0, 0, 0, 0, 0], [10, 0, 0, 0, 0, 0], 0, 0])
        self.assertEqual(r[2][0], [5, 0, 0, 0, 0, 0])
        self.assertEqual(r[3], [[0] * 6, [0] * 6, 9, 0])

    # ---- coming back
    def test_a_delver_from_before_this_gets_nothing_for_the_time_before_it(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, d = W.save.slots[0]; delete d.seen; delete d.toil; d.sk.mine = 5000; const was = JSON.stringify([d.sk, d.store, d.coin]); shift += 40 * 86400e3; W.play(0); W.hold(false); W.sim(2);
          return [JSON.stringify([d.sk, d.store, d.coin]) === was, W.menu.at, Math.abs(d.seen - Date.now()) < 5000, d.toil]; })()""")
        self.assertEqual(r, [True, None, True, {"at": {"mine": 0, "wood": 0, "herb": 0}, "did": "", "leave": "last"}])

    def test_what_was_done_away_is_given_and_told_once(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D; D.toil.did = "mine"; D.toil.at.mine = 0; D.sk.mine = W.WR.TOTAL[10]; const was = { coin: D.coin, thread: D.thread, bag: JSON.stringify(D.bag), gems: JSON.stringify(D.gems), lvl: D.level, xp: D.xp, kin: JSON.stringify(D.kin) }, at = gone(8 * 3600), said = document.getElementById("awaySaid").textContent, ore = D.store.ore[0], xp = D.sk.mine;
          const kept = JSON.parse(localStorage.getItem("wyrd")).slots[0].store.ore[0]; W.press("a"); W.sim(2); const again = W.menu.at;
          return { at, said, ore, xp: xp - W.WR.TOTAL[10], kept, again, only: ["coin", "thread", "level"].every(k => k === "level" ? D.level === was.lvl : D[k] === was[k]) && D.xp === was.xp && JSON.stringify(D.bag) === was.bag && JSON.stringify(D.gems) === was.gems && JSON.stringify(D.kin) === was.kin, more: D.store.ore[0] - ore }; })()""")
        self.assertEqual((r["at"], r["again"], r["only"], r["more"]), ("away", None, True, 0), r)
        self.assertGreater(r["ore"], 300)
        self.assertEqual((r["xp"], r["kept"]), (r["ore"] * 10, r["ore"]))
        for word in ("8 hours", "mining copper", str(r["ore"]), "from level 10 to"):
            self.assertIn(word, r["said"])

    def test_a_short_while_a_clock_put_back_and_a_menu_left_open_are_not_away(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, out = []; D.toil.did = "wood"; const n = () => sum(D.store.logs); out.push(gone(200), n()); out.push(gone(-86400), n()); W.sim(0.6); shift += 86400e3 + 60e3; W.sim(0.6); out.push(n()); W.menu.show("bag");
          for (let i = 0; i < 40; i++) { shift += 30000; W.sim(0.6); } out.push(n()); W.menu.hide(); W.press("b"); W.sim(1); out.push(W.menu.at, n()); D.toil.leave = "none"; out.push(gone(9 * 3600), n()); return out; })()""")
        self.assertEqual(r, [None, 0, None, 0, 0, 0, None, 0, None, 0])

    def test_each_delver_has_their_own_time_away_and_their_own_work(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, a = W.D; a.toil.did = "mine"; W.save.slots[1] = JSON.parse(JSON.stringify(a)); const b = W.save.slots[1]; b.name = "Second"; b.toil.leave = "wood"; b.seen = Date.now(); W.sim(0.6); shift += 3 * 3600e3; W.hold(false); W.sim(0.6); const one = [W.menu.at, sum(a.store.ore) > 0, sum(b.store.logs)]; W.press("a"); shift += 3 * 3600e3; W.play(1); W.sim(0.6);
          return [one, W.menu.at, sum(b.store.logs) > 0, document.getElementById("awaySaid").textContent.includes("Second spent 6 hours felling fir")]; })()""")
        self.assertEqual(r, [["away", True, 0], "away", True, True])

    def test_what_they_do_next_time_is_chosen_and_kept(self):
        self.ready()
        self.p.value("WY.hold(false); WY.D.logs[0] = 30; WY.D.toil.did = 'mine'; WY.menu.show('skills'); 1")
        for _ in range(2):
            self.p.value("WY.press('down'); 1")
        self.assertIn("mining copper", self.p.value("document.querySelector('#skills .on').textContent"))
        self.p.value("WY.press('a'); 1")
        self.assertEqual(self.p.value("WY.menu.at"), "leave")
        self.click("#leavelist .item:nth-child(6)")
        self.assertEqual(self.p.value("[WY.D.toil.leave, JSON.parse(localStorage.getItem('wyrd')).slots[0].toil.leave, document.querySelectorAll('#leavelist .mine').length]"), ["fire", "fire", 1])
        self.p.value("WY.press('b'); 1")
        self.assertEqual(self.p.value("[WY.menu.at, WY.menu.i]"), ["skills", 6])
        r = self.p.value("(() => { WY.press('b'); const e = WY.D.embers; const at = gone(3600); return [at, WY.D.logs[0], WY.D.embers - e]; })()")
        self.assertEqual(r, ["away", 0, 30])

    def test_the_question_about_new_settings_comes_first(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY; W.D.toil.did = "mine"; W.save.asked = ["auto"]; W.sim(0.6); shift += 7200e3; W.play(0); const a = W.menu.at; W.hold(false); W.sim(1); const b = W.menu.at; W.press("a"); W.sim(0.6); return [a, b, W.menu.at]; })()""")
        self.assertEqual(r, ["renewed", "renewed", "away"])

    def test_a_page_going_away_keeps_its_play_but_never_over_another_pages(self):
        """a second page left open with an older save would put it over the newer one as it closed"""
        self.ready()
        r = self.p.value("""(() => { const W = WY, now = () => JSON.parse(localStorage.getItem("wyrd")).slots[0].coin, out = []; W.D.coin = 111; W.sim(1); dispatchEvent(new Event("pagehide")); out.push(now()); W.D.coin = 222; W.keepNow(); out.push(now());
          const other = JSON.parse(localStorage.getItem("wyrd")); other.slots[0].coin = 987654; other.writes += 3; localStorage.setItem("wyrd", JSON.stringify(other)); W.sim(1); W.keepNow(); out.push(now()); return out; })()""")
        self.assertEqual(r, [111, 111, 987654])

    def test_an_old_page_opens_again_on_the_newer_save(self):
        """a page forgotten in a menu, brought back after another has been played: its old save mustn't go over the new one"""
        self.ready()
        self.p.value("""(() => { const W = WY; W.hold(false); W.D.toil.did = "mine"; W.keepNow(); W.sim(0.6); W.menu.show("pause"); const other = JSON.parse(localStorage.getItem("wyrd")); other.slots[0].coin = 987654; other.writes += 3; localStorage.setItem("wyrd", JSON.stringify(other)); shift += 7200e3; setTimeout(() => W.sim(0.6), 300); return 1; })()""")
        time.sleep(1.5)
        self.until("!window.realNow && !!(window.WY && WY.save && WY.save.slots[0])")
        self.assertEqual(self.p.value("[JSON.parse(localStorage.getItem('wyrd')).slots[0].coin, WY.save.slots[0].coin]"), [987654, 987654])

    def test_a_forgotten_title_never_writes_over_what_was_played_since(self):
        """whatever is pressed on it first: an option, or Continue"""
        for press in ("WY.menu.show('options'); WY.menu.focus(1); WY.press('right')", "WY.play(0)", "dispatchEvent(new Event('focus'))"):
            self.ready()
            self.p.value("WY.keepNow(); WY.sim(1); WY.keepNow(); 1")
            self.p.value("""(() => { const other = JSON.parse(localStorage.getItem("wyrd")); other.slots[0].coin = 987654; other.writes += 40; localStorage.setItem("wyrd", JSON.stringify(other)); setTimeout(() => { %s; }, 300); return 1; })()""" % press)
            time.sleep(1.5)
            self.until("!window.realNow && !!(window.WY && WY.save && WY.save.slots[0])")
            self.assertEqual(self.p.value("[JSON.parse(localStorage.getItem('wyrd')).slots[0].coin, WY.save.slots[0].coin]"), [987654, 987654], press)

    def test_a_save_that_cant_be_read_is_started_afresh(self):
        """cut short, or of another kind, with a count in it: a new delver is begun and kept, and the page doesn't open again and again"""
        for text in ('{"v":1,"writes":900,"slots":[{"na', '{"v":"x","writes":900,"slots":[]}'):
            self.ready()
            self.p.value("WY.TOIL.on = false; window.old = 1; Storage.prototype.setItem.call(localStorage, 'wyrd', %r); location.reload(); 1" % text)
            time.sleep(1.5)
            self.until("!window.old && !!(window.WY && WY.E && WY.E.ready && WY.W)")
            r = self.p.value("""(() => { window.same = 1; dispatchEvent(new Event("focus")); const name = WY.begin(); WY.sim(1); WY.keepNow(); const j = JSON.parse(localStorage.getItem("wyrd")); return [j.v, j.slots.filter(Boolean).length, j.slots[j.last].name === name, j.writes > 900]; })()""")
            self.assertEqual(r, [1, 1, True, True], text)
            time.sleep(1)
            self.assertEqual(self.p.value("window.same"), 1, text)

    def test_a_page_only_opened_writes_nothing(self):
        """a second tab at its title, or going back to it: the first one's play goes on, and neither opens again and again"""
        self.ready()
        r = self.p.value("""(async () => { const W = WY; W.sim(1); W.keepNow(); const was = localStorage.getItem("wyrd"), f = document.createElement("iframe"); f.src = location.pathname + "?second#test"; f.style.cssText = "position:fixed;left:0;top:0;width:640px;height:360px;opacity:.01;pointer-events:none"; document.body.appendChild(f);
          for (let i = 0; i < 200; i++) { await new Promise(r => setTimeout(r, 100)); if (f.contentWindow.WY && f.contentWindow.WY.E && f.contentWindow.WY.E.ready && f.contentWindow.WY.W) break; } await new Promise(r => setTimeout(r, 500)); const B = f.contentWindow, same = localStorage.getItem("wyrd") === was; B.mark = 1; window.mark = 1;
          W.D.coin = 4321; W.sim(1); W.keepNow(); const first = JSON.parse(localStorage.getItem("wyrd")).slots[0].coin; B.dispatchEvent(new B.Event("focus")); await new Promise(r => setTimeout(r, 2500));
          for (let i = 0; i < 100 && !(f.contentWindow.WY && f.contentWindow.WY.save && f.contentWindow.WY.E.ready); i++) await new Promise(r => setTimeout(r, 100)); const again = f.contentWindow.mark === undefined, sees = f.contentWindow.WY.save.slots[0].coin; dispatchEvent(new Event("focus")); await new Promise(r => setTimeout(r, 300)); return [same, first, again, sees, window.mark]; })()""")
        self.assertEqual(r, [True, 4321, True, 4321, 1])

    def test_hours_played_on_a_page_of_the_version_before_are_seen(self):
        """it puts no count of its own in the save: the text tells"""
        self.ready()
        self.p.value("""(() => { WY.keepNow(); const other = JSON.parse(localStorage.getItem("wyrd")); other.slots[0].coin = 987654; localStorage.setItem("wyrd", JSON.stringify(other)); setTimeout(() => WY.play(0), 300); return 1; })()""")
        time.sleep(1.5)
        self.until("!window.realNow && !!(window.WY && WY.save && WY.save.slots[0])")
        self.assertEqual(self.p.value("[JSON.parse(localStorage.getItem('wyrd')).slots[0].coin, WY.save.slots[0].coin]"), [987654, 987654])

    def test_a_page_whose_save_is_the_newest_goes_on(self):
        """an older version's save has no count, and a page written over by a stale one keeps its play"""
        self.ready()
        r = self.p.value("""(() => { const W = WY, now = () => JSON.parse(localStorage.getItem("wyrd")); const o = now(); delete o.writes; o.slots[0].coin = 5; localStorage.setItem("wyrd", JSON.stringify(o)); W.D.coin = 777; W.sim(1); W.keepNow(); dispatchEvent(new Event("focus")); const left = now().slots[0].coin; if (left !== 5) return left; watch(47); const a = now().slots[0].coin; localStorage.removeItem("wyrd"); watch(47); return [a, now().slots[0].coin, now().writes > 1]; })()""")
        self.assertEqual(r, [777, 777, True])

    def test_a_clock_that_starts_behind_and_is_put_right_gives_nothing_twice(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D; D.toil.did = "mine"; W.hold(false); W.sim(0.6); const n = () => D.store.ore[0], out = []; shift -= 5 * 3600e3; W.sim(0.6); W.sim(0.6); shift += 5 * 3600e3 + 60e3; W.sim(0.6); out.push(W.menu.at, n());
          shift -= 3600e3; W.sim(0.6); shift += 3 * 3600e3; W.sim(0.6); out.push(W.menu.at, n() > 50 && n() < 200); return out; })()""")
        self.assertEqual(r, [None, 0, "away", True])

    def test_hours_played_on_the_version_before_are_not_time_away(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D; D.toil.did = "mine"; W.sim(0.6); D.time += 3000; shift += 3600e3; W.play(0); W.hold(false); W.sim(1); return [W.menu.at, sum(D.store.ore)]; })()""")
        self.assertEqual(r, [None, 0])

    def test_the_best_weavers_have_their_fibre_too(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D; D.sk.weave = W.WR.TOTAL[W.WR.MAX]; D.toil.did = "herb"; D.toil.at.herb = 1; gone(8 * 3600); return [D.herbs[1] > 200, D.fibre[1] > 300, /fibre/.test(document.getElementById("awaySaid").textContent)]; })()""")
        self.assertEqual(r, [True, True, True])

    def test_more_time_away_is_added_to_the_telling_and_embers_are_owned_to(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, said = () => document.getElementById("awaySaid").textContent; D.toil.did = "mine"; const a = gone(3600), one = said(); shift += 3600e3; W.sim(0.6); const two = said(); W.press("a"); D.toil.leave = "smith"; D.sk.smith = W.WR.TOTAL[40]; D.store.ore = [0, 0, 50, 0, 0, 0]; D.embers = 30; D.heat = 0; gone(8 * 3600);
          return [a, /spent 1 hour mining/.test(one), /spent 2 hours mining/.test(two), D.embers, said().includes("10 embers went on the furnace")]; })()""")
        self.assertEqual(r, ["away", True, True, 20, True])

    def test_back_from_the_choice_of_work_the_pause_menu_is_still_behind(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, at = []; W.hold(false); W.menu.show("pause"); W.menu.show("skills"); W.menu.focus(6); W.press("a"); at.push(W.menu.at); W.press("b"); at.push(W.menu.at); W.press("b"); at.push(W.menu.at); return at; })()""")
        self.assertEqual(r, ["leave", "skills", "pause"])

    # ---- work that goes on
    def test_the_work_goes_on_from_rock_to_rock_and_the_pack_to_the_stash(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, seen = new Set(); let hauled = 0; const first = workAt("ore", 0); watch(240, () => { W.G.foes.length = 0; if (W.H.gather && W.H.gather.nd) seen.add(W.H.gather.nd); if (W.TOIL.haul === 1 || W.H.gather && W.H.gather.job === "send") hauled++; return W.TOIL.on; });   // (carried there, or sent along the thread if they've gone more than 100 m from it)
          return { on: W.TOIL.on, rocks: seen.size, kinds: [...seen].every(n => n.ore === 0), kept: D.store.ore[0], hauled, did: D.toil.did, says: W.TOIL.say }; })()""")
        self.assertTrue(r["on"] and r["kinds"] and r["rocks"] >= 4 and r["hauled"] and r["kept"] >= 40, r)
        self.assertEqual(r["did"], "mine")

    def test_the_way_to_the_stash_is_found_from_every_side(self):
        """from behind the Maw's mouth too, where straight on isn't a way"""
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, T = W.TOIL, st = W.W.nodes.find(n => n.kind === "stash"), bad = []; for (const k in D.sk) D.sk[k] = 90000; for (let a = 0; a < 16; a++) for (const R of [50, 78]) { let x, z, ok = false; for (let q = 0; q < 12 && !ok; q++) { x = Math.sin(a / 16 * 6.283) * (R + q); z = Math.cos(a / 16 * 6.283) * (R + q); ok = W.walkable(x, z); } if (!ok || Math.hypot(st.x - x, st.z - z) > 98) continue;
          W.goto(x, z); W.sim(0.3); W.G.foes.length = 0; T.on = true; T.k = "mine"; T.x = x; T.z = z; T.haul = 0; T.at = null; T.skip.length = 0; W.GO.way.length = 0; W.GO.thing = null; W.H.gather = null; empty(); D.ore[0] = W.packMax(); watch(40, () => { W.G.foes.length = 0; return T.on && D.ore[0] > 0; }); if (D.ore[0] > 0) bad.push([a, R, x | 0, z | 0, W.H.x | 0, W.H.z | 0]); } return bad; })()""")
        self.assertEqual(r, [])

    def test_far_from_brinkstead_the_load_is_sent_home_and_in_a_cave_the_work_ends(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, f = W.W.feats.filter(q => q.kind === "well")[2]; for (const k in D.sk) D.sk[k] = 90000; W.goto(f.x + 3, f.z + 6); W.sim(2); workAt("tree"); let sent = false, moved = 0; watch(200, () => { W.G.foes.length = 0; if (W.H.gather && W.H.gather.job === "send") sent = true; return !(sent && packed()); });
          function packed() { return W.packCount() === 0; } return [sent, sum(D.store.logs) >= 40, W.TOIL.on, Math.hypot(W.H.x, W.H.z) > 100]; })()""")
        self.assertEqual(r, [True, True, True, True])
        self.p.value("WY.press('b'); empty(); WY.hold(false); WY.toWorld('wild', 0, WY.cavePlace(1, 1)); 1")
        self.until("!!WY.W.place")
        r = self.p.value("""(() => { const W = WY; W.hold(true); W.G.foes.length = 0; if (!workAt("ore")) return null; watch(300, () => { W.G.foes.length = 0; return W.TOIL.on; }); return [W.TOIL.on, W.packCount() === W.packMax() || W.G.toasts.some(q => /No more rock|No way/.test(q.text)), sum(W.D.store.ore)]; })()""")
        self.assertEqual(r, [False, True, 0])

    def test_a_step_a_blow_or_the_setting_ends_it(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, out = []; W.G.foes.length = 0; for (const b of ["b", "x", "a"]) { workAt("ore", 0); watch(8); const was = W.TOIL.on; W.H.gather = null; W.H.act = null; W.press(b); out.push(was, W.TOIL.on && !W.H.gather); W.sim(1); }
          workAt("ore", 0); W.sim(1); dispatchEvent(new KeyboardEvent("keydown", { key: "w", bubbles: true })); W.sim(0.3); out.push(W.TOIL.on, !!W.H.gather); dispatchEvent(new KeyboardEvent("keyup", { key: "w", bubbles: true })); W.sim(0.2);
          W.save.opts.work = 0; const n = workAt("ore", 0); watch(25, () => n.on); watch(3); out.push(W.TOIL.on, n.on, !!W.H.gather); return out; })()""")
        self.assertEqual(r, [True, False, True, False, True, False, False, False, False, False, False])

    def test_no_work_goes_on_in_a_lair(self):
        self.ready()
        self.p.value("WY.hold(false); WY.go(2); 1")
        self.until("WY.W.kind === 'lair'")
        r = self.p.value("""(() => { const W = WY, H = W.H; W.hold(true); const nd = { kind: "ore", ore: 0, x: H.x + 1, z: H.z, y: 0, on: true, left: 9 }; W.interact(nd); const a = !!H.gather; H.gather = null; W.farTo(0, 0, "x"); W.TOIL.on = true; W.sim(0.1); return [a, W.TOIL.on, !!W.GO.far]; })()""")
        self.assertEqual(r[1:], [False, False])

    def test_a_foe_is_met_and_the_work_taken_up_again(self):
        self.ready()
        for how in (0, 1, 2):
            r = self.p.value("""(() => { const W = WY, D = W.D, H = W.H; W.save.opts.auto = %d; empty(); W.G.foes.length = 0; W.luck(9); workAt("tree", 0); watch(3); const f = W.spawn("spider", H.x + 5, H.z + 3, 6, false, false); f.st = "chase"; const falls = D.falls; let down = -1, back = -1;
              watch(60, t => { if (down < 0 && f.st === "dead") down = t; if (down >= 0 && H.gather) { back = t; return false; } }); W.press("b"); W.sim(1); return [down >= 0, back >= 0, D.falls - falls]; })()""" % how)
            self.assertEqual(r, [True, True, 0], how)

    def test_at_work_a_delver_isnt_idle_for_half_an_hour(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY; W.G.foes.length = 0; W.hold(false); workAt("ore", 0); W.sim(1); W.H.gather = null; W.idle(1000); return 1; })()""")
        self.assertEqual(r, 1)
        self.p.value("WY.idle(1000); 1")
        time.sleep(1.2)
        self.assertEqual(self.p.value("[WY.menu.at, WY.TOIL.on]"), [None, True])
        self.p.value("WY.idle(1900); 1")
        self.until("WY.menu.at === 'pause'", 8)

    def test_all_the_ore_is_smelted_at_one_press(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, nd = W.W.nodes.find(n => n.kind === "furnace"); D.sk.smith = W.WR.TOTAL[30]; D.store.ore = [6, 5, 4, 0, 0, 0]; D.embers = 0; D.heat = 0; W.goto(nd.x + 1.6, nd.z + 1.2); W.openShop("furnace"); const o = W.SHOP()[0].label; W.shopDo(0); watch(20); return [o, D.store.ore, D.bars]; })()""")
        self.assertEqual(r, ["Smelt all of it (15 ore)", [0, 0, 4, 0, 0, 0], [6, 5, 0, 0, 0, 0]])
        r = self.p.value("""(() => { const W = WY, D = W.D, nd = W.W.nodes.find(n => n.kind === "loom"); D.sk.weave = W.WR.TOTAL[14]; D.fibre = [7, 4, 6, 0, 0, 0]; W.goto(nd.x + 1.6, nd.z + 1.2); W.openShop("loom"); const o = W.SHOP()[0].label; W.shopDo(0); watch(12); return [o, D.fibre, D.cloth]; })()""")
        self.assertEqual(r, ["Weave all the fibre (5 cloth)", [1, 0, 6, 0, 0, 0], [3, 2, 0, 0, 0, 0]])

    # ---- a long way
    def test_a_place_on_the_map_is_walked_to(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, go = f => { W.menu.show("map"); const i = [...document.querySelectorAll("#maplist .item")].findIndex(e => e.textContent.includes(f)); W.menu.focus(i); W.press("x"); const at = W.menu.at, x = H.x, z = H.z; watch(150, () => { W.G.foes.length = 0; return !!W.GO.far; }); return [at, Math.round(Math.hypot(H.x - x, H.z - z)) > 150]; };
          const out = [go("Thornwater"), W.H.act]; W.goto(0, 8); W.farTo(200, 0, "there"); watch(5); out.push(!!W.GO.far); W.press("b"); W.sim(1); const x = H.x; watch(2); out.push(!!W.GO.far, Math.abs(H.x - x) < 0.5);
          W.farTo(200, 0, "there"); watch(3); const f = W.spawn("spider", H.x + 4, H.z, 5, false, false); f.st = "chase"; W.sim(0.1); out.push(!!W.GO.far); return out; })()""")
        self.assertEqual(r, [[None, True], None, True, False, True, False])

    def test_a_place_is_walked_to_from_the_middle_of_a_job(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, D = W.D, out = []; workAt("ore", 0); W.sim(1); W.farTo(150, 0, "there"); out.push(!!H.gather, W.TOIL.on); const x = H.x; watch(4, () => { W.G.foes.length = 0; }); out.push(H.x - x > 5);
          W.press("b"); W.sim(1); D.store.ore[0] = 200; const nd = W.W.nodes.find(n => n.kind === "furnace"); W.goto(nd.x + 1.6, nd.z + 1.2); W.openShop("furnace"); W.shopDo(0); W.sim(1); const was = H.gather && H.gather.job; W.farTo(150, 0, "there"); watch(60, () => { W.G.foes.length = 0; return !!W.GO.far; }); out.push(was, H.x > 140); return out; })()""")
        self.assertEqual(r, [False, False, True, "smelt", True])

    def test_the_rock_being_worked_can_be_pressed_again(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, out = []; W.G.foes.length = 0; workAt("ore", 0); W.sim(0.3); W.press("a"); out.push(W.TOIL.on, !!H.gather); W.press("enter"); out.push(W.TOIL.on, !!H.gather); W.press("x"); out.push(W.TOIL.on, !!H.gather);
          W.sim(2); empty(); W.TOIL.on = false; workAt("tree", 0); W.H.gather = { job: "send", t: 0, dur: 12, beat: 0 }; W.spawn("spider", H.x + 2, H.z, 5, false, false); W.press("a"); out.push(W.TOIL.on, !!H.gather, H.act !== null && H.act !== "walk"); return out; })()""")
        self.assertEqual(r, [True, True, True, True, False, False, False, False, True])

    def test_the_setting_ends_work_already_going_on(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY; workAt("ore", 0); W.sim(1); const was = W.TOIL.on; W.menu.show("options"); const L = [...document.querySelectorAll("#optlist .item")], i = L.findIndex(e => e.textContent.startsWith("Work")); W.menu.focus(i); W.press("right"); return [was, W.save.opts.work, W.TOIL.on]; })()""")
        self.assertEqual(r, [True, 0, False])

    def test_hurt_with_nobody_there_they_stop(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, H = W.H, f = W.W.feats.filter(q => q.kind === "well")[2]; for (const k in W.D.sk) W.D.sk[k] = 90000; W.goto(f.x + 3, f.z + 6); W.sim(2); W.G.foes.length = 0; workAt("tree"); W.sim(1); H.hp = W.S.hpMax * 0.3; H.gather = null; W.sim(1); const there = W.TOIL.on; H.gather = null; H.hp = W.S.hpMax * 0.3; W.GO.way.length = 0; W.GO.thing = null; W.idle(60); W.TOIL.t = 0; W.G.foes.length = 0; W.sim(0.2); return [there, W.TOIL.on, W.menu.at]; })()""")
        self.assertEqual(r, [True, False, "pause"])

    def test_only_what_is_gathered_is_sent_while_there_is_room(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D; workAt("ore", 0); D.logs[0] = 10; D.bars[1] = 3; D.ore[0] = 27; W.putBy(); const a = [D.logs[0], D.bars[1], D.ore[0], D.store.ore[0]]; D.logs[0] = 35; D.ore[0] = 2; W.putBy(); return [a, D.logs[0], D.bars[1], D.store.logs[0]]; })()""")
        self.assertEqual(r, [[10, 3, 0, 27], 0, 0, 35])

    def test_a_pack_over_full_takes_nothing_away(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D; for (const k in D.sk) D.sk[k] = W.WR.TOTAL[70]; W.save.opts.work = 0; const n = workAt("ore", 0); D.ore[1] = W.packMax() + 1; const x = D.sk.mine; watch(6); return [D.ore[0], D.ore[1] === W.packMax() + 1, D.sk.mine === x]; })()""")
        self.assertEqual(r, [0, True, True])

    # ---- lesser finds
    def test_lesser_finds_are_salvaged_only_if_asked_and_never_the_better_ones(self):
        self.ready()
        r = self.p.value("""(() => { const W = WY, D = W.D, H = W.H, G = W.G; const drop = (r, lvl, more) => { const it = Object.assign(W.makeItem("ring", 0, lvl, r), more || {}); D.bag.length = 0; const o = sum(D.ore); G.drops.length = 0; G.drops.push({ kind: "item", item: it, x: H.x, z: H.z, y: 0, t: 1 }); W.sim(0.1); return D.bag.length + ":" + (sum(D.ore) > o); };
          D.gear.ring = W.makeItem("ring", 3, 30, 3); W.recalc(); const out = []; for (const j of [0, 1, 2]) { W.save.opts.junk = j; out.push([drop(0, 2), drop(1, 2), drop(2, 2), drop(0, 2, { set: "seam" })].join(" ")); } D.gear.ring = null; W.recalc(); out.push(drop(0, 2)); return out; })()""")
        self.assertEqual(r, ["1:false 1:false 1:false 1:false", "0:true 1:false 1:false 1:false", "0:true 0:true 1:false 1:false", "1:false"])

    # ---- how it looks
    def test_the_new_screens_fit_every_size(self):
        for size in ("tv", "phone", "upright", "tablet"):
            self.ready(size)
            self.p.value("""(() => { const D = WY.D; D.name = "Maren"; D.toil.leave = "smith"; D.toil.did = "wood"; D.toil.at.wood = 3; for (const k in D.sk) D.sk[k] = WY.WR.TOTAL[60]; D.store.ore = [900, 800, 700, 600, 500, 0]; D.embers = 900; D.fibre = [60, 60, 60, 60, 60, 60]; D.store.logs = [99, 99, 99, 99, 99, 99]; gone(9 * 3600); return 1; })()""")
            for name in ("away", "leave", "skills", "options"):
                self.p.value("WY.menu.show('%s'); 1" % name)
                r = self.p.value("""(() => { const S = document.getElementById("%s"), v = document.getElementById("view").getBoundingClientRect(), hint = S.querySelector(".hint"), h = hint && getComputedStyle(hint).display !== "none" && hint.textContent.trim() ? (() => { const g = document.createRange(); g.selectNodeContents(hint); return g.getBoundingClientRect(); })() : null, bad = [];
                  for (const e of S.querySelectorAll(".item, .slab, .lintel")) { const r = e.getBoundingClientRect(); if (!r.width) continue; const list = e.closest(".menu"), rolls = list && list.scrollHeight > list.clientHeight + 1; if (r.left < v.left - 1 || r.right > v.right + 1) bad.push("wide " + e.className + " " + e.textContent.slice(0, 30)); if (rolls) continue; if (r.bottom > v.bottom + 1) bad.push("low " + e.className + " " + e.textContent.slice(0, 30)); if (h && r.bottom > h.top + 1 && r.top < h.bottom && r.left < h.right && r.right > h.left) bad.push("over the hint: " + e.className + " " + e.textContent.slice(0, 30)); }
                  const said = document.getElementById("awaySaid"); if ("%s" === "away" && said.scrollWidth > said.clientWidth + 1) bad.push("the telling is cut"); return bad; })()""" % (name, name))
                self.assertEqual(r, [], (size, name))


if __name__ == "__main__":
    unittest.main()
