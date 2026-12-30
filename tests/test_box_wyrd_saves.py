"""Kharrow's save, read: rebuilt piece by piece, so a damaged one or one made by hand can't break the page or put anything
in it; an older one opens; a newer game's is left as it is; and one that can't be read is put by, never written over."""
import json
import os
import re
import shutil
import subprocess
import time
import unittest

from tests import test_box_wyrd_menus as menus

BAD = '<img src=x onerror="window.PWNED=1">'
# a delver with everything a save can hold
FULL = {
    "name": "Oldhand", "look": {"build": 2, "skin": 5, "hair": 7, "cut": 3, "cloth": 4, "face": 2, "beard": 4, "hide": 1}, "kind": "axe", "level": 50, "xp": 12, "coin": 90210, "thread": 44,
    "ore": [9, 8, 7, 6, 5, 4], "herbs": [1, 2, 3, 4, 5, 6], "draughts": 5,
    "bag": [{"id": 71, "k": "weapon", "kind": "bow", "tier": 5, "lvl": 61, "r": 4, "up": 5, "p": 141, "a": [["haste", 21.4], ["keen", 9]], "n": "Tidecaller", "kn": [14, -1], "tied": 1, "forged": 1},
            {"id": 72, "k": "gloves", "kind": None, "tier": 4, "lvl": 40, "r": 3, "up": 2, "p": 20, "a": [["haste", 14], ["keen", 9], ["might", 20]], "n": "Thornwalker's Grasp", "set": "thorn", "kn": [3], "ln": 6}],
    "stash": [{"id": 73, "k": "ring", "kind": None, "tier": 0, "lvl": 3, "r": 1, "up": 0, "p": 0, "a": [["fortune", 4.5]], "n": "Lucky Copper Ring"}],
    "gear": {"weapon": {"id": 74, "k": "weapon", "kind": "axe", "tier": 5, "lvl": 58, "r": 3, "up": 0, "p": 120, "a": [["might", 40]], "n": "Lodebreaker", "m": "mine"}, "helm": None, "chest": None, "gloves": None, "boots": None,
             "ring": None, "charm": None, "mantle": {"id": 75, "k": "mantle", "kind": None, "tier": 5, "lvl": 58, "r": 4, "up": 0, "p": 30, "a": [["vigor", 60]], "n": "Veinwarden's Mantle", "m": "mine"}},
    "floor": 4, "deepest": 31, "cleared": [1, 1, 1, 1, 1, 1], "kills": 4021, "falls": 12, "time": 180321.4166, "ended": True, "endless": 14, "seed": 812345678, "made": 1790000000000,
    "sk": {"mine": 298131, "smith": 5, "wood": 6, "fire": 7, "weave": 8, "summon": 9}, "bars": [1, 0, 0, 0, 0, 2], "logs": [3, 0, 0, 0, 0, 1], "embers": 6, "heat": 2, "glow": 411.25, "home": 299.5,
    "store": {"ore": [400, 0, 0, 0, 0, 1], "bars": [2, 0, 0, 0, 0, 1], "logs": [7, 0, 0, 0, 0, 1]}, "tools": {"pick": 5, "axe": 4, "pack": 6}, "fibre": [1, 2, 3, 4, 5, 6], "cloth": [6, 5, 4, 3, 2, 1],
    "kin": {"have": ["glowbat", "strider"], "found": ["packgrub"], "pet": "glowbat", "ride": "strider", "seek": {"tinker": 14}, "at": {"tinker": 90}}, "mastered": ["mine"], "best": {"p": 141, "lvl": 61, "tier": 5},
    "gems": list(range(15)), "well": 10, "wells": {"1": 3, "10": 2}, "gates": [0, 1, 5], "hollow": 2, "great": {"1": 1200, "5": 900}, "found": 0x3fffffff, "land": "0aZ-_" * 22 + "012", "twist": {"Whirl": 1, "Frost Ring": 2}, "twSaw": 4,
    "seen": 1798600000000, "seenAt": 180300.25, "toil": {"at": {"mine": 5, "wood": 2, "herb": 0}, "did": "mine", "leave": "weave"},
}
SORTED = """window.canon = v => JSON.stringify(v, (k, x) => x && typeof x === "object" && !Array.isArray(x) ? Object.keys(x).sort().reduce((o, q) => (o[q] = x[q], o), {}) : x); 1"""


def save(*slots, **more):
    return json.dumps(dict({"v": 1, "slots": (list(slots) + [None] * 3)[:3], "last": 0, "set": 2, "opts": {}, "writes": 7}, **more))


@unittest.skipUnless(shutil.which("node"), "needs node")
class WyrdSaveRules(unittest.TestCase):
    """The reader alone, in node."""
    def rules(self, script):
        with open(os.path.join(menus.BOX, "games", "wyrd", "index.html"), encoding="utf-8") as f:
            block = re.search(r"<script>\n(/\* Kharrow's skilling rules.*?)</script>", f.read(), re.S)
        r = subprocess.run(["node", "-"], input="const module = { exports: {} };\n%s\nconst R = module.exports, FULL = JSON.parse(%s), BAD = %s, out = {};\n%s\nconsole.log(JSON.stringify(out));" % (block.group(1), json.dumps(json.dumps(FULL)), json.dumps(BAD), script),
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return json.loads(r.stdout)

    def test_a_delver_with_everything_comes_through_as_they_were(self):
        self.maxDiff = None
        out = self.rules("out.d = R.readDelver(FULL); out.s = R.readSave(JSON.stringify({ v: 1, slots: [null, FULL, null], last: 1, set: 2, opts: { music: 3, cam: 0, view: 'action' }, writes: 9, asked: ['cam'] }));")
        self.assertEqual(out["d"], FULL)
        self.assertEqual(out["s"], {"save": {"v": 1, "slots": [None, FULL, None], "last": 1, "set": 2, "opts": {"music": 3, "cam": 0, "view": "action"}, "asked": ["cam"]}, "why": ""})

    def test_whatever_is_put_in_any_part_of_it(self):
        """Every part of the full delver changed in turn for each of these: always read, always a whole delver, nothing of the
        markup left, and read again it's the same."""
        out = self.rules(r"""
const bads = [BAD, "", -1, 1.5, 1e308, -1e308, null, true, [], {}, [BAD], { a: BAD }, [[BAD, BAD]], JSON.parse('{"__proto__":{"x":1},"constructor":1,"toJSON":1,"length":9}'), "x".repeat(1e5), Array(5000).fill(1)];
const paths = []; (function walk(o, at) { for (const k of Object.keys(o)) { paths.push(at.concat(k)); if (o[k] && typeof o[k] === "object") walk(o[k], at.concat(k)); } })(FULL, []);
const plain = Object.keys(FULL).filter(k => typeof FULL[k] === "number"); out.wrong = []; out.n = 0;
const tell = (why, p, b) => { if (out.wrong.length < 12) out.wrong.push([why, p.join("."), String(JSON.stringify(b)).slice(0, 60)]); };
for (const p of paths) for (const b of bads) {
  const d = JSON.parse(JSON.stringify(FULL)); let o = d; for (const k of p.slice(0, -1)) o = o[k]; o[p[p.length - 1]] = b; out.n++;
  let r; try { r = R.readDelver(d); } catch (e) { tell("threw " + e.message, p, b); continue; }
  const t = JSON.stringify(r);
  if (/[<>&=]/.test(t)) tell("markup", p, b);
  if (t.length > 40000) tell("long", p, b);
  if (JSON.stringify(R.readDelver(r)) !== t) tell("not the same twice", p, b);
  for (const k of plain) if (k in r && !Number.isFinite(r[k])) tell("no number: " + k, p, b);
  for (const k of ["ore", "herbs", "cleared"]) if (r[k].length !== 6 || !r[k].every(Number.isFinite)) tell(k, p, b);
  for (const it of r.bag.concat(r.stash, Object.values(r.gear))) if (it && !(it.a.every(q => R.POWERS.includes(q[0]) && Number.isFinite(q[1])) && [it.id, it.tier, it.lvl, it.r, it.up, it.p].every(Number.isFinite) && it.n && (it.kn || []).every(g => g >= -1 && g < 15))) tell("a piece", p, b);
  if (({}).x !== undefined) { tell("the prototype", p, b); break; }
}""")
        self.assertGreater(out["n"], 2500)
        self.assertEqual(out["wrong"], [])

    def test_a_long_list_takes_no_longer_than_its_length(self):
        """Rubbish, then one good value over and over, in each list of a save: read at once (it's read each time the page opens)."""
        out = self.rules(r"""
const long = v => Array(150000).fill("").concat(Array(150000).fill(v)), d = Object.assign({}, FULL, { gates: long(0), mastered: long("mine"), kin: { have: long("glowbat"), found: long("strider") }, bag: long(FULL.bag[0]), land: "0".repeat(1e6) });
const t = JSON.stringify({ v: 1, slots: [d, d, d], asked: long("cam") }), at = Date.now(), r = R.readSave(t); out.ms = Date.now() - at; const o = r.save.slots[2]; out.got = [o.gates, o.mastered, o.kin.have, o.kin.found, r.save.asked];""")
        self.assertEqual(out["got"], [[0], ["mine"], ["glowbat"], ["strider"], ["cam"]])
        self.assertLess(out["ms"], 5000)

    def test_the_most_of_everything_still_adds_up(self):
        """Counts past all sense are brought down to one the sums can carry: work done while away never takes any away."""
        out = self.rules(r"""
const most = Array(6).fill(1e300); out.bad = [];
for (const k of ["mine", "wood", "herb", "smith", "fire", "weave"]) for (const t of [0, 3, 5]) {
  const d = R.readDelver(Object.assign({}, FULL, { embers: 1e300, heat: 1e300, glow: 1e300, ore: most, logs: most, fibre: most, cloth: most, bars: most, store: { ore: most, bars: most, logs: most }, sk: { mine: 250000, smith: 250000, wood: 250000, fire: 250000, weave: 250000, summon: 0 }, toil: { at: { mine: t, wood: t, herb: t }, did: k, leave: k } }));
  if (!(d.embers < 2 ** 31 && d.store.ore.every(n => n < 1e9))) out.bad.push(["count", k]);
  const both = q => d[q].map((n, i) => n + d.store[q][i]), stock = k === "smith" ? both("ore") : k === "fire" ? both("logs") : d.fibre;
  const a = R.away(k, 28800, { xp: d.sk[{ herb: "weave" }[k] || k], tier: t, stock, embers: d.embers, heat: d.heat, tool: 5, can: true });
  if (!(a.n > 0 && a.xp >= 0 && a.embers >= 0 && a.heat >= 0 && a.made.concat(a.used).every(n => n >= 0))) out.bad.push([k, t, a]);
}""")
        self.assertEqual(out["bad"], [])

    def test_what_each_kind_of_text_is(self):
        out = self.rules(r"""
const S = (v, slots) => JSON.stringify({ v, slots, last: 0 }), why = t => { const r = R.readSave(t); return [r.why, !!r.save]; };
out.none = [why(null), why("null")]; out.newer = [why(S(2, [FULL])), why(S(9, "?"))];
out.lost = [why(""), why("{"), why("[]"), why("7"), why('"x"'), why("{}"), why(S(0, [])), why(S("1", []))]; out.part = [why(S(1, ["what", FULL])), why(S(1, null)), why(S(1, [[]]))];
out.kept = R.readSave(S(1, ["what", FULL])).save.slots.map(d => d && d.name); out.ok = why(S(1, [FULL]));""")
        self.assertEqual(out["none"], [["none", False]] * 2)
        self.assertEqual(out["newer"], [["newer", False]] * 2)
        self.assertEqual(out["lost"], [["lost", False]] * 8)
        self.assertEqual(out["part"], [["lost", True]] * 3)
        self.assertEqual((out["kept"], out["ok"]), ([None, "Oldhand", None], ["", True]))


@unittest.skipUnless(menus.chrome(), "needs Chrome")
class WyrdSaves(unittest.TestCase):
    setUpClass = classmethod(menus.WyrdMenus.setUpClass.__func__)
    tearDownClass = classmethod(menus.WyrdMenus.tearDownClass.__func__)
    until = menus.WyrdMenus.until

    def with_save(self, text, room=True):
        """The game opened on this text as its save (room False: a browser with no room to keep anything more)."""
        base = "http://127.0.0.1:%d/games/wyrd/" % self.server.server_port
        self.p.call("Emulation.setDeviceMetricsOverride", {"width": 960, "height": 540, "deviceScaleFactor": 1, "mobile": False})
        self.p.call("Page.navigate", {"url": base + "app.webmanifest?%s" % time.time()})
        self.until("location.pathname.endsWith('webmanifest') && document.readyState === 'complete'")
        self.p.value("localStorage.clear(); %s; 1" % ("localStorage.setItem('wyrd', %s)" % json.dumps(text) if text is not None else ""))
        full = "" if room else "Storage.prototype.setItem = () => { throw new Error('full'); };"
        first = self.p.call("Page.addScriptToEvaluateOnNewDocument", {"source": "window.OOPS = []; addEventListener('error', e => { if (e.message) OOPS.push(e.message); }); addEventListener('unhandledrejection', e => OOPS.push(String(e.reason)));" + full})
        self.p.call("Page.navigate", {"url": base + "index.html?%s#test" % time.time()})
        self.until("!!(window.WY && WY.E.ready && WY.W) && WY.menu.at === 'title'")
        self.p.call("Page.removeScriptToEvaluateOnNewDocument", {"identifier": first.get("result", first)["identifier"]})
        self.p.value(SORTED)

    def stored(self):
        return self.p.value("localStorage.getItem('wyrd')")

    note = "(() => { const e = document.getElementById('titleNote'), r = e.getBoundingClientRect(), h = document.getElementById('titleHint').getBoundingClientRect(); return e.classList.contains('hidden') ? '' : r.height > 0 && r.bottom < h.top ? e.textContent : 'covered'; })()"

    def test_what_the_game_keeps_its_own_reader_gives_back(self):
        """Everything the game itself writes is known to the reader: a new thing kept and not told to it fails here."""
        self.with_save(save(FULL))
        r = self.p.value("""(() => { const W = WY; W.play(0); W.hold(true); W.sim(2); W.seenKeep(); W.keepNow(); const t = localStorage.getItem("wyrd"), raw = JSON.parse(t), got = W.WR.readSave(t); delete raw.writes;
          const a = raw.slots[0], b = got.save.slots[0], odd = Object.keys(a).filter(k => canon(a[k]) !== canon(b[k])).map(k => [k, canon(a[k]).slice(0, 200), canon(b[k] === undefined ? null : b[k]).slice(0, 200)]);
          return { why: got.why, odd, same: canon(raw) === canon(got.save), top: Object.keys(raw).sort() }; })()""")
        self.assertEqual((r["why"], r["odd"]), ("", []))
        self.assertTrue(r["same"], r["top"])
        # a new delver's too, and what's made and found for them of every kind
        r = self.p.value("""(() => { const W = WY; W.save.slots[1] = null; W.begin(); W.hold(true); const D = W.D, odd = [];
          for (const s of ["weapon", "helm", "chest", "gloves", "boots", "ring", "charm"]) for (let r = 0; r < 5; r++) for (let t = 0; t < 6; t++) for (const kind of s === "weapon" ? ["blade", "axe", "bow", "staff"] : [null]) {
            const it = W.makeItem(s, t, 1 + t * 9, r, kind); for (const q of r > 1 && r < 4 ? [it, W.makeSetPiece(JSON.parse(JSON.stringify(it)))] : [it]) if (canon(W.WR.readItem(q)) !== canon(q)) odd.push(q); }
          W.sim(1); W.keepNow(); const raw = JSON.parse(localStorage.getItem("wyrd")).slots[0]; return { odd: odd.slice(0, 3), same: canon(raw) === canon(W.WR.readDelver(raw)), keys: Object.keys(raw).filter(k => canon(raw[k]) !== canon(W.WR.readDelver(raw)[k])) }; })()""")
        self.assertEqual(r, {"odd": [], "same": True, "keys": []})

    def test_the_reader_knows_every_choice_the_game_offers(self):
        self.with_save(None)
        r = self.p.value("""(() => { const S = WY.menu.o.screens, R = WY.WR, odd = [], js = v => JSON.stringify(v.slice().sort());
          for (const k of ["options", "graphics"]) for (const o of S[k].options) { const had = (R.SAVE_OPTS[o.k] || []).filter(v => v !== "light" && v !== "rich"); if (js(had) !== js(o.vals)) odd.push(o.k); }
          for (const k in WY.opts) if (!R.SAVE_OPTS[k] || !R.SAVE_OPTS[k].includes(WY.opts[k])) odd.push("first " + k);
          for (const o of S.create.options.concat(S.self.options)) if (o.k in R.SAVE_LOOK && js(o.vals) !== js([...Array(R.SAVE_LOOK[o.k]).keys()])) odd.push(o.k); return odd; })()""")
        self.assertEqual(r, [])

    def test_a_save_made_to_do_harm_does_nothing(self):
        """Markup in every word and number there is, or numbers past all sense: every screen is gone through with each, and played."""
        def every(v, word, number):
            if isinstance(v, dict):
                return {k: every(x, word, number) for k, x in v.items()}
            if isinstance(v, list):
                return [every(x, word, number) for x in v]
            return word(v) if isinstance(v, str) else v if v is None or isinstance(v, bool) else number
        kept = {"k", "kind", "m", "set"}                                     # (so its pieces are still pieces, and are drawn)

        def pieces(v, key=None):
            if isinstance(v, dict):
                return {k: pieces(x, k) for k, x in v.items()}
            if isinstance(v, list):
                return [pieces(x, "a" if key == "a" else None) for x in v]
            return v if key in kept or key == "a" and isinstance(v, str) else BAD if v is not None else None
        worst = [pieces(FULL), every(FULL, lambda s: s, 1e300), every(FULL, lambda s: BAD, -7.5)]
        self.with_save(save(*worst, opts={k: BAD for k in ("picture", "music", "sound", "cam", "view", "play", "junk", "auto")}, asked=[BAD, "cam"], last=0))
        shown = 0
        for i in range(3):
            self.p.value("WY.menu.show('title'); WY.menu.show('slots'); WY.play(%d); WY.hold(true); WY.sim(1); 1" % i)
            for show in ["WY.menu.show('%s')" % s for s in ("title", "slots", "create", "self", "pause", "bag", "arts", "skills", "map", "options", "graphics", "box", "fallen", "ending")] + ["WY.openShop('%s')" % s for s in ("loom", "smith", "stash", "kin", "herbalist", "furnace")]:
                self.p.value(show + "; 1")
                shown += self.p.value("document.querySelector('#view > .screen:not(.hidden)').textContent.length > 5 ? 1 : 0")
            self.p.value("WY.menu.hide(); WY.dockOpen(true); WY.sim(1); WY.drawNow(); WY.dockOpen(false); WY.keepNow(); 1")
        time.sleep(0.5)
        r = self.p.value("({ pwned: window.PWNED || 0, oops: OOPS, img: document.querySelectorAll('img[onerror]').length, left: /[<>&=]/.test(localStorage.getItem('wyrd')) })")
        self.assertEqual(r, {"pwned": 0, "oops": [], "img": 0, "left": False})
        self.assertGreater(shown, 50)

    def test_a_delver_from_the_first_version_opens(self):
        """One kept before the skills, the kin, the wells and the rest: what they had is theirs, and what came since is filled in."""
        first = {k: FULL[k] for k in ("name", "kind", "level", "xp", "coin", "thread", "ore", "herbs", "draughts", "stash", "floor", "deepest", "cleared", "kills", "falls", "time", "ended", "endless", "seed", "made")}
        first["look"] = {"build": 1, "skin": 0, "hair": 1, "cloth": 0}
        first["bag"] = [{k: v for k, v in FULL["bag"][0].items() if k not in ("kn", "tied", "forged")}]
        first["gear"] = {k: None for k in ("helm", "chest", "gloves", "boots", "ring", "charm")}
        first["gear"]["weapon"] = {"id": 5, "k": "weapon", "kind": "axe", "tier": 1, "lvl": 5, "r": 1, "up": 1, "p": 14, "a": [["might", 6]], "n": "Brutal Iron Axe"}
        self.with_save(json.dumps({"v": 1, "slots": [None, first, None], "last": 1, "opts": {"picture": "rich", "music": 2, "sound": 3}}))
        r = self.p.value("""(() => { const W = WY; W.play(1); W.hold(true); W.sim(1); const D = W.D; return { was: [D.name, D.level, D.coin, D.bag[0].n, D.gear.weapon.n, D.gear.mantle, D.draughts], cut: D.look.cut >= 0 && D.look.cut < 4, sk: Object.keys(D.sk).length, best: D.best.p, gates: D.gates,
          opts: [W.opts.picture, W.opts.music, W.opts.sound], asked: W.menu.at }; })()""")
        self.assertEqual(r, {"was": ["Oldhand", 50, 90210, "Tidecaller", "Brutal Iron Axe", None, 5], "cut": True, "sk": 6, "best": 141, "gates": [0], "opts": ["high", 2, 3], "asked": "renewed"})
        self.assertEqual(self.p.value("OOPS"), [])

    PLAYED = """(() => { const W = WY; W.opts.music = 1; W.optionChanged("music"); W.begin(); W.hold(true); W.sim(45); W.keepNow(); dispatchEvent(new Event("pagehide")); W.menu.show("slots"); W.menu.focus(0); W.menu.button("x", "press"); W.menu.button("x", "press"); W.menu.show("title"); return 1; })()"""

    def test_a_newer_games_save_is_left_as_it_is(self):
        newer = json.dumps({"v": 2, "slots": [dict(FULL, songs=[1, 2]), None, None], "last": 0, "set": 3, "opts": {"music": 4}, "writes": 41})
        self.with_save(newer)
        self.assertIn("saved by a newer Kharrow", self.p.value(self.note))
        self.assertEqual(self.p.value(self.PLAYED), 1)
        self.assertEqual(self.stored(), newer)
        self.assertEqual(self.p.value("Object.keys(localStorage).filter(k => k.startsWith('wyrd-'))"), [])

    def test_one_that_cant_be_read_is_put_by_before_anything_is_written(self):
        for text in ('{"v":1,"slots":[{"name":"Hal', save("what", FULL)):
            self.with_save(text)
            self.assertIn("put by on this device", self.p.value(self.note))
            self.p.value(self.PLAYED)
            self.assertEqual(self.p.value("localStorage.getItem('wyrd-putby')"), text)
            self.assertNotEqual(self.stored(), text)
            self.assertEqual(json.loads(self.stored())["v"], 1)
        self.assertEqual(json.loads(self.stored())["slots"][1]["name"], "Oldhand")   # (the one beside it is still played)

    def test_with_no_room_to_put_it_by_it_stays_where_it_is(self):
        self.with_save('{"v":1,"slots":[{"name":"Hal', room=False)
        self.assertIn("no room to put it by", self.p.value(self.note))
        self.p.value(self.PLAYED)
        self.assertEqual(self.stored(), '{"v":1,"slots":[{"name":"Hal')
        text = save("what", FULL, last=1, opts={"music": 2})                 # part of it can be: those delvers are there to play
        self.with_save(text, room=False)
        self.assertIn("Part of the save here can't be read, and there's no room", self.p.value(self.note))
        self.assertEqual(self.p.value("[WY.save.slots.map(d => d && d.name), WY.opts.music]"), [[None, "Oldhand", None], 2])
        self.p.value("WY.play(1); WY.hold(true); WY.sim(1); WY.keepNow(); 1")
        self.assertEqual(self.stored(), text)

    def test_one_that_comes_while_the_game_is_open_is_not_written_over(self):
        """Put there by a sync, a copy put back or another tab, whatever its count of writings: the page opens again on it."""
        for text, says in ((json.dumps({"v": 2, "slots": [FULL, None, None], "writes": 3}), "newer Kharrow"), (json.dumps({"v": 2, "slots": [FULL, None, None]}), "newer Kharrow"), ('{"v":1,"slots":[{"name":"Hal', "put by on this device")):
            self.with_save(save(FULL, writes=500))
            self.p.value("WY.play(0); WY.hold(true); WY.sim(1); window.still = 1; localStorage.setItem('wyrd', %s); WY.optionChanged('music'); 1" % json.dumps(text))
            self.until("!window.still && !!(window.WY && WY.E.ready && WY.W) && WY.menu.at === 'title'")
            self.assertIn(says, self.p.value(self.note))
            self.assertEqual(self.stored(), text)

    def test_nothing_is_said_when_all_is_well(self):
        for text in (None, save(FULL)):
            self.with_save(text)
            self.assertEqual(self.p.value(self.note), "")
            self.assertEqual(self.p.value("OOPS"), [])


if __name__ == "__main__":
    unittest.main()
