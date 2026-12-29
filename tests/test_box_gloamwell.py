"""Gloamwell's rules and drawings, run in node with nothing drawn: its page and the engine's files as they are, on a
canvas that takes every call and draws none of it. (How it looks and how fast it is are tried in a browser.)"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

# a save written by Gloamwell as it was before it was made over (Sofa Box OS 1.1.159), with something in every part
OLD_SAVE = json.loads(r"""{"v":2,"cls":1,"lvl":9,"xp":0,"gold":777,"deepest":7,"bosses":1,"won":false,"belt":[5,2,1],
"sel":0,"eq":[{"s":0,"b":3,"l":1,"r":0,"n":"RUSTED ROD","lo":4,"hi":7,"a":0,"x":[],
"v":14,"o":3,"u":0},{"s":1,"b":0,"l":1,"r":0,"n":"PATCHED COAT","lo":0,"hi":0,"a":4,"x":[],
"v":14,"o":3,"u":0},null,null,null],
"pack":[{"s":1,"b":1,"l":5,"r":2,"n":"KEEN HAUBERK OF RESOLVE","lo":0,"hi":0,"a":17,"x":[[3,3],[14,5]],
"v":171,"o":2,"u":0,"so":2,"gm":[-1,-1]},{"s":4,"b":1,"l":5,"r":1,"n":"THORNED BRASS SIGNET","lo":0,"hi":0,"a":0,"x":[[13,8],[6,1.5]],
"v":84,"o":4,"u":0}],
"stash":[{"s":0,"b":3,"l":6,"r":3,"n":"ODRIN'S ROD","lo":18,"hi":27,"a":0,"x":[[8,8],[11,7],[13,9]],
"v":440,"o":1,"u":0,"so":1,"gm":[-1],
"p":5}],
"tal":[1,0,0,0,0,0,0,0,0,0,0,0],
"quests":[{"t":6,"k":0,"n":1,"c":0,"done":false,"g":151,"x":15,"rar":2,"what":"","who":"ISAUT","id":1},{"t":3,"k":0,"n":2,"c":0,"done":false,"g":53,"x":8,"rar":2,"what":"","who":"BRAM","id":2},{"t":5,"k":1,"n":1,"c":0,"done":false,"g":50,"x":8,"rar":2,"what":"CORVEL'S CELLAR KEY","who":"CORVEL","id":3}],
"qn":3,"time":0,"kills":0,"at":1700000000000,"name":"ODA","look":{"skin":2,"hair":1,"hairC":4,"mark":0,"cloth":1},"origin":0,"sxp":[0,0,0,0],
"mats":{"w":[0,0,0,0,0,0],
"o":[0,0,0,0,0,0],
"b":[0,0,0,0,0,0]},"axe":0,"pick":0,"hunt":null,"marks":0,"streak":0,"mounts":[0,2],
"mount":2,"gems":[0,0,0,0,1,0,0,0,0,0,0,3,0,0,0],
"fams":[1],
"fam":1}""")

GAMES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "deploy", "sofa-box", "games")
NODE = shutil.which("node")

RUN_JS = r"""
const fs = require("fs"), path = require("path"), vm = require("vm");
const [games, hash, body, saves, how] = [process.argv[2], process.argv[3], fs.readFileSync(process.argv[4], "utf8"), JSON.parse(process.argv[5] || "{}"), process.argv[6] || ""];
let now = 1000, raf = []; const on = {}, store = saves, ids = {}, calls = { n: 0 };
const nothing = () => { calls.n++; };
function context(c) {
  const g = { canvas: c, globalAlpha: 1, createImageData: (w, h) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }), getImageData: (x, y, w, h) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4).fill(255) }),
    createRadialGradient: () => ({ addColorStop() {} }), createLinearGradient: () => ({ addColorStop() {} }), measureText: () => ({ width: 1 }) };
  const base = {}; for (const k of ["fillRect", "clearRect", "strokeRect", "putImageData", "fill", "stroke", "beginPath", "closePath", "moveTo", "lineTo", "arc", "ellipse", "rect", "quadraticCurveTo", "bezierCurveTo", "clip", "save", "restore",
    "translate", "scale", "rotate", "transform", "setTransform", "setLineDash", "fillText"]) base[k] = nothing;
  base.drawImage = im => { calls.n++; if (!im || !(im.width > 0) || !(im.height > 0)) throw new Error("drawImage of nothing"); };
  return Object.assign(Object.create(base), g);
}
class Canvas { constructor(w, h) { this.width = w || 300; this.height = h || 150; this.style = {}; } getContext(k) { return k === "2d" ? this.g || (this.g = context(this)) : null; } getBoundingClientRect() { return { left: 0, top: 0, width: 960, height: 540 }; } addEventListener() {} setAttribute() {} remove() {} }
const el = t => t === "canvas" ? new Canvas() : { style: {}, classList: { add() {}, remove() {}, toggle() {} }, appendChild() {}, addEventListener() {}, setAttribute() {}, remove() {}, querySelector: () => null };
const listen = (t, f) => (on[t] = on[t] || []).push(f);
const win = { console, performance: { now: () => how === "slow" ? (now += 5) : now }, pads: [], navigator: { getGamepads: () => win.pads, userAgent: "node", hardwareConcurrency: 4 }, location: { hash, pathname: "/play/", search: "", href: "http://localhost/" }, screen: { width: 960, height: 540 }, innerWidth: 960, innerHeight: 540, devicePixelRatio: 1,
  localStorage: { getItem: k => k in store ? store[k] : null, setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } }, addEventListener: listen, removeEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }),
  requestAnimationFrame: f => raf.push(f), cancelAnimationFrame() {}, setTimeout: f => { f(); return 0; }, clearTimeout() {}, setInterval: () => 0, clearInterval() {}, getComputedStyle: () => ({}),
  document: { hidden: false, createElement: el, getElementById: i => ids[i] || (ids[i] = new Canvas(480, 270)), addEventListener: listen, querySelector: () => null, querySelectorAll: () => [], head: el(), body: el(), documentElement: Object.assign(el(), { clientWidth: 960, clientHeight: 540 }) } };
class ImageData { constructor(d, w, h) { if (d.length !== w * h * 4) throw new Error("ImageData's size"); this.data = d; this.width = w; this.height = h; } }
// a helper on another core: its script alone in a world of its own (nothing of the page's), answering between frames
const helpers = []; class Helper { constructor(url) { if (how === "no blob" && !/^data:/.test(url)) { setTimeout(() => this.onerror({}), 0); helpers.push(this); return; } if (how === "no helper") throw new Error("not allowed"); const src = /^data:/.test(url) ? decodeURIComponent(url.slice(url.indexOf(",") + 1)) : win.blobs[url];
  this.box = []; this.w = { postMessage: d => this.box.push(d) }; vm.createContext(this.w); vm.runInContext(src, this.w); this.todo = []; helpers.push(this); } postMessage(d) { this.todo.push(JSON.parse(JSON.stringify(d))); } terminate() { this.dead = true; }
  turn() { if (this.dead) return; if (!this.w) return this.onerror({}); const box = this.box; this.box = []; for (const d of box) if (this.onmessage) this.onmessage({ data: d }); for (const d of this.todo.splice(0, 1)) this.w.onmessage({ data: d }); } }
Object.assign(win, { ImageData, blobs: {}, Blob: class { constructor(p) { this.text = p.join(""); } }, URL: { createObjectURL: b => { const u = "blob:" + Object.keys(win.blobs).length; win.blobs[u] = b.text; return u; }, revokeObjectURL() {} } }); if (how && how !== "slow") win.Worker = Helper;
win.window = win.self = win.globalThis = win; vm.createContext(win);
const page = path.join(games, "gloamwell", "index.html"), html = fs.readFileSync(page, "utf8");
for (const m of html.matchAll(/<script(?:\s+src="([^"?]+)[^"]*")?[^>]*>([\s\S]*?)<\/script>/g)) vm.runInContext(m[1] ? fs.readFileSync(path.join(path.dirname(page), m[1]), "utf8") : m[2], win, { filename: m[1] || "gloamwell" });
const step = (n = 1, dt = 1 / 60) => { for (let i = 0; i < n; i++) { now += dt * 1000; const q = raf; raf = []; for (const f of q) f(now); for (const h of helpers) h.turn(); } };
const key = (code, down) => { for (const f of on[down ? "keydown" : "keyup"] || []) f({ code, key: code, preventDefault() {}, repeat: false }); };
const tap = (code, n = 2) => { key(code, true); step(n); key(code, false); };
step(3);
const out = new Function("GW", "step", "key", "tap", "store", "calls", "canvas", "pads", body)(win.GW, step, key, tap, store, calls, ids.c, win.pads);
console.log(JSON.stringify(out)); process.exit(0);
"""


@unittest.skipUnless(NODE, "needs node")
class Gloamwell(unittest.TestCase):
    def play(self, body, hash_="#test", saves=None, how=""):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (("run.js", RUN_JS), ("body.js", body)):
                with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                    f.write(text)
            r = subprocess.run([NODE, os.path.join(d, "run.js"), GAMES, hash_, os.path.join(d, "body.js"), json.dumps(saves or {}), how], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return json.loads(r.stdout.strip().splitlines()[-1])

    # a floor made afresh, with nobody on it and nothing in reach of the hand: beside a tree or a vein the same button
    # works at that instead of striking, and about one floor in sixty begins beside one
    ALONE = "GW.newGame(CLS); GW.goFloorOmen(2, -1); step(90); const P = GW.P; for (const m of GW.MON) m.on = false; for (const i of GW.INT) i.off = true; P.hp = P.mhp = 1e6;"
    DUMMY = "const foe = () => { const m = GW.spawnMon(4, P.x + 16, P.y, false); m.hp = m.mhp = 1e6; m.awake = true; m.stun = 1e9; return m; };"

    def test_a_press_in_a_roll_or_between_blows_is_answered(self):
        """A blow asked for while a roll is on comes as the roll ends, and one asked for a moment before the arm is
        free comes when it is; a press long before is let go."""
        got = self.play((self.ALONE + self.DUMMY).replace("CLS", "0") + """
            const near = () => { const m = foe(); return m; }; const m = near();
            tap("KeyK"); const rolling = P.dashT > 0; step(3); tap("KeyJ"); let n = 0; while (P.swing <= 0 && n < 30) { step(1); n++; } const afterRoll = P.swing > 0, stillRolling = P.dashT > 0;
            step(60); tap("KeyJ"); step(1); P.atkCD = 0.15; P.swing = 0; tap("KeyJ"); n = 0; while (P.swing <= 0 && n < 14) { step(1); n++; } const kept = P.swing > 0;
            step(60); P.atkCD = 0.9; P.swing = 0; tap("KeyJ"); let old = false; for (let i = 0; i < 70; i++) { step(1); old = old || P.swing > 0; }
            return { rolling, afterRoll, stillRolling, kept, old };""")
        self.assertEqual(got, {"rolling": True, "afterRoll": True, "stillRolling": False, "kept": True, "old": False})

    def test_a_roll_cuts_a_blow_short(self):
        got = self.play(self.ALONE.replace("CLS", "0") + """tap("KeyJ"); const s = P.swing > 0; P.dodgeCD = 0; tap("KeyK", 1); return { s, swing: P.swing > 0, roll: P.dashT > 0 };""")
        self.assertEqual(got, {"s": True, "swing": False, "roll": True})

    def test_three_blows_make_one_round(self):
        """Held down, the blows go one, two, three and round again (the remote and a phone have only the one button);
        the third is the heaviest, and the three together take as long as three alike."""
        got = self.play((self.ALONE + self.DUMMY).replace("CLS", "2") + """
            const m = foe(); P.crit = 0; P.lo = P.hi = 100; const seen = [], hurt = [], at = []; key("KeyJ", true); let t = 0, was = P.atkCD;
            for (let i = 0; i < 400 && seen.length < 6; i++) { m.x = P.x + 16; m.y = P.y; m.vx = m.vy = 0; const h = m.hp; step(1); if (m.hp < h) { seen.push(P.blow); hurt.push(h - m.hp); at.push(P.atkCD); } } key("KeyJ", false);
            return { seen, hurt, at };""")
        self.assertEqual(got["seen"], [0, 1, 2, 0, 1, 2])
        h, c = got["hurt"], got["at"]
        self.assertGreater(h[2], h[0] * 1.3)
        self.assertGreater(c[2], c[0] * 1.2)
        self.assertAlmostEqual((c[0] + c[1] + c[2]) / 3 / c[0], 1 / 0.92, delta=0.06)

    def test_the_third_blow_stops_a_light_foe_once(self):
        """It breaks off what a light creature was about to do, and then not again for a while; a brute goes on."""
        got = self.play(self.ALONE.replace("CLS", "0") + """
            const go = t => { const m = GW.spawnMon(t, P.x + 14, P.y, false); m.hp = m.mhp = 1e6; m.awake = true; const r = []; for (let k = 0; k < 2; k++) { step(30); m.x = P.x + 14; m.y = P.y; m.stun = 0; m.st = 1; m.stT = 5; P.combo = 2; P.comboT = 1; P.atkCD = 0; P.ang = 0; P.fx = 1; P.fy = 0; tap("KeyJ", 1); r.push(m.st); } m.on = false; return r; };
            return { ghoul: go(1), brute: go(4) };""")
        self.assertEqual(got, {"ghoul": [0, 1], "brute": [1, 1]})

    def test_a_blade_reaches_what_it_is_seen_to_touch(self):
        """A broad creature is struck at the edge of its picture, not only near its middle; no creature is harder to reach."""
        got = self.play(self.ALONE.replace("CLS", "0") + """
            const far = t => { let best = 0; for (let d = 10; d < 60; d++) { const m = GW.spawnMon(t, P.x + d, P.y, false); m.hp = m.mhp = 1e6; m.stun = 9; P.combo = 0; P.comboT = 0; P.atkCD = 0; P.swing = 0; P.ang = 0; P.fx = 1; P.fy = 0; const x = P.x; tap("KeyJ", 1); if (m.hp < 1e6) best = d; m.on = false; step(3); P.x = x; } return best; };
            return { brute: far(4), ghoul: far(1), reach: P.reach, r: [GW.MT[4].r, GW.MT[1].r] };""")
        self.assertGreaterEqual(got["brute"], got["reach"] + got["r"][0] + 7)
        self.assertGreaterEqual(got["ghoul"], got["reach"] + got["r"][1])

    def test_every_creature_has_a_drawing_that_fits(self):
        """Every creature, guardian, person, familiar and mount is a drawing of the game's own in twelve poses, both ways
        it can face, inside its box."""
        got = self.play("""const F = GW.FIGS, bad = [], few = []; let n = 0;
            for (const k in F.FIG) { const D = F.FIG[k], w = D.big ? 112 : 64, h = D.big ? 92 : 52; for (const f of [1, -1]) for (const p of F.POSES.slice(0, 12)) { const Q = new F.Pen(w, h, w / 2, h - 8); Q.clear(f); D.draw(Q, F.jt(p)); n++; let c = 0; for (let i = 0; i < Q.R.length; i++) if (Q.R[i]) { c++; const x = i % w, y = i / w | 0; if (!x || !y || x === w - 1 || y === h - 1) { bad.push(k + " " + p + " " + f); break; } } if (c < 20 && c) few.push(k + " " + p); if (!c) few.push(k + " " + p); } }
            const want = GW.MT.filter(m => m.spr !== "urn" && m.spr !== "chest").map(m => m.spr).concat(GW.BOSSES.map(b => b.spr), GW.BOSSES.map(b => b.spr + "3"), GW.FAMS.map(f => f.spr), ["elder", "chandler", "smith", "huntress", "mound"]);
            return { bad, few, missing: want.filter(k => !GW.S[k] || !GW.S[k].fig), mounts: GW.MOUNTS.map((m, i) => !!F.FIG["mount" + i]), n };""")
        self.assertEqual((got["bad"], got["few"], got["missing"]), ([], [], []))
        self.assertTrue(all(got["mounts"]))
        self.assertGreater(got["n"], 700)

    FLOORS = """for (let z = 0; z < 6; z++) { GW.newGame(z % 3); GW.goFloorOmen(2 + z * 4, -1); step(20); const P = GW.P; P.hp = P.mhp = 1e6; GW.MT.forEach((m, i) => { const o = GW.spawnMon(i, P.x + 20, P.y, i % 3 === 0); if (o) o.awake = true; }); key("KeyJ", true); for (const k of ["KeyU", "KeyI", "KeyO", "KeyK", "KeyR"]) tap(k, 25); key("KeyJ", false); step(60); }
            for (let b = 0; b < 6; b++) { GW.goFloorOmen(4 + b * 4, -1); step(5); const P = GW.P; P.hp = P.mhp = 1e6; P.x = GW.ARENA.cx; P.y = GW.ARENA.y1 - 30; GW.computeFOV(); step(60); GW.endIntro(); step(60); GW.bossHP(0.2); step(150); }"""
    MENUS = """GW.newGame(0); let seen = 0; for (const k in GW.M) { GW.goTown(); step(4); GW.gainFam(1, true); GW.P.mounts = [0, 1, 2, 3, 4, 5, 6, 7]; if (k === "M_TALK") GW.talk(["A WORD"], "MARROW"); else { if (k === "M_CREATE" || k === "M_NAME") GW.startCreator(); if (k === "M_SLOTS" || k === "M_JOIN") GW.readSlots(); GW.setMode(GW.M[k]); } step(8); seen++; GW.setMode(GW.M.M_PLAY); step(2); }"""
    END = "return { mode: GW.mode, w: canvas.width, fx: GW.FXQ };"

    def test_every_zone_and_guardian_runs_plain(self):
        self.assertEqual(self.play(self.FLOORS + self.END, "#test&letters=pixel&fx=2"), {"mode": 3, "w": 480, "fx": 2})

    def test_every_zone_and_guardian_runs_in_the_richest_look(self):
        self.assertEqual(self.play(self.FLOORS + self.END, "#test&letters=smooth&fx=3"), {"mode": 3, "w": 960, "fx": 3})

    def test_every_screen_runs_in_both_looks(self):
        self.assertEqual(self.play(self.MENUS + "return seen;", "#test&letters=pixel&fx=2"), 21)
        self.assertEqual(self.play(self.MENUS + "return seen;", "#test&letters=smooth&fx=3"), 21)

    def test_pictures_are_made_by_a_helper_and_nothing_wanted_is_lost(self):
        """With a helper, a floor's creatures and the next guardian are made while you play, none of it in the game's own
        time; a browser that won't take the helper one way is asked the other, and one that won't at all still has them all."""
        body = """GW.newGame(0); GW.goFloorOmen(4, -1); const mk = GW.FIGS.FIG.bossMire.draw; let here = 0; GW.FIGS.FIG.bossMire.draw = function (...a) { here++; return mk.apply(this, a); };
            const set = GW.S.bossMire, made = () => { let n = 0; for (let p = 0; p < 12; p++) for (let l = 0; l < 2; l++) if (set.pics[(p * 2 + l) * 12]) n++; return n; }; const first = made() < 6; step(900);
            const c = set.pic(7, 1, 0); return { on: GW.HAND.on, first, all: made(), here, right: c.at === 30 };"""
        self.assertEqual(self.play(body, how="helper"), {"on": True, "first": True, "all": 24, "here": 0, "right": True})
        self.assertEqual(self.play(body, how="no blob"), {"on": True, "first": True, "all": 24, "here": 0, "right": True})
        got = self.play(body, how="no helper")
        self.assertEqual((got["on"], got["all"], got["right"]), (False, 24, True))

    def test_pictures_do_not_pile_up(self):
        """Down through all six zones and round again, with champions: what's kept levels off, well under what there is."""
        got = self.play("""const kept = () => { let px = 0; for (const k in GW.S) { const s = GW.S[k]; if (s && s.fig) for (const i in s.pics) px += s.pics[i].width * s.pics[i].height; } return px * 4 / 1048576; }; const most = [];
            GW.newGame(0); for (let r = 0; r < 3; r++) { let top = 0; for (let d = 1; d <= 24; d++) { GW.goFloorOmen(d, -1); GW.P.hp = GW.P.mhp = 1e9; for (let k = 0; k < 4; k++) { const m = GW.spawnMon(GW.MON.find(o => o.on && o.boss < 0 && o.spr.fig && o.mhp > 1).t, GW.P.x + 20, GW.P.y, false); if (m && m.spr.fig) GW.makeChampion(m); } for (const s of Object.values(GW.S)) if (s && s.fig && s.pics.length) for (let p = 0; p < 12; p++) for (const l of [0, 1]) for (const c of [0, 1, 2, 3]) s.pic(p, l, c); step(2); top = Math.max(top, kept()); } most.push(top); } return most;""")
        self.assertLess(max(got), 40, got)
        self.assertLess(got[2], got[1] * 1.15 + 0.5, got)

    def test_a_helper_draws_just_what_the_page_would(self):
        got = self.play("""step(5); let same = 0, all = 0; const px = [], D = GW.FIGS; GW.newGame(2); GW.goFloorOmen(2, -1); const keep = GW.S.ghoul.keep, seen = {}; Object.getPrototypeOf(GW.S.ghoul).keep = function (at, q) { seen[(this.who.length > 2 ? this.who : "hero") + this.rage + at] = q.u.join(); return keep.call(this, at, q); };
            step(400); const S = GW.S.ghoul, by = seen["ghoulfalse" + 28]; S.pics = []; S.sure(7, 0, 0); return { there: !!by, same: by === seen["ghoulfalse" + 28] };""", how="helper")
        self.assertEqual(got, {"there": True, "same": True})

    def test_without_the_helper_a_fight_does_not_stop_and_a_warning_is_never_late(self):
        """No worker, the plain look, in the middle of play: a pose not drawn yet is shown as one like it, then drawn, one
        picture each half second at most; a wind-up is drawn the moment it's wanted."""
        got = self.play(self.ALONE.replace("CLS", "0") + """
            step(200); const s = GW.S.ghoul, at = (p, l) => (p * 2 + l) * 2; s.drop(); s.sure(0, 0, 0); s.sure(0, 1, 0);
            const wind = s.pic(6, 0, 0).at === at(6, 0), like = [3, 8, 9].map(p => s.pic(p, 0, 0).at !== at(p, 0)); let made = 0, most = 0, n = 0;
            const proto = Object.getPrototypeOf(s), keep = proto.keep; proto.keep = function (a, q) { made++; return keep.call(this, a, q); };
            while (n < 240 && [3, 8, 9].some(p => s.pic(p, 0, 0).at !== at(p, 0))) { made = 0; step(1); n++; most = Math.max(most, made); }
            return { helper: GW.HAND.on, wind, like, most, late: n / 60 };""")
        late = got.pop("late")
        self.assertEqual(got, {"helper": False, "wind": True, "like": [True, True, True], "most": 1})
        self.assertGreater(late, 0.9)
        self.assertLess(late, 2.2)

    def test_a_guardian_does_not_strobe(self):
        """A small creature goes white for the moment it's hit; a guardian, a quarter of the screen high and hit many times
        a second, only lightens."""
        got = self.play("""let how = 0; const proto = Object.getPrototypeOf(GW.S.ghoul), tint = proto.tint; proto.tint = function (p, col, flat) { how = +col.split(",")[3].slice(0, -1); return tint.call(this, p, col, flat); };
            const white = k => { GW.S[k].drop(); GW.S[k].sure(0, 0, 0); how = 0; GW.S[k].pic(0, 0, 1); return how; }; return { small: white("ghoul"), big: GW.BOSSES.flatMap(b => [white(b.spr), white(b.spr + "3")]) };""")
        self.assertGreater(got["small"], 0.7, got)
        self.assertEqual(len(got["big"]), 12)
        self.assertGreater(min(got["big"]), 0.1, got)
        self.assertLess(max(got["big"]), 0.4, got)

    def test_nobody_waits_for_the_title_or_the_village(self):
        """Both are painted a few rows at a time: the menu works while its picture is still being made, a game begun before
        the village is done finds it finished, and floors made in between are as they would have been."""
        got = self.play("""const tiles = () => { let s = 0; for (let y = 0; y < 26; y++) for (let x = 0; x < 40; x++) s = (s * 31 + GW.tile(x, y)) % 1000003; return s; };
            const early = [GW.mode, GW.painted()]; tap("ArrowDown"); const still = GW.painted()[0]; GW.newGame(0); const begun = [GW.painted(), GW.PL[0].x, GW.PL[0].y, tiles()]; step(60); GW.goFloorOmen(3, -1); step(30); GW.goTown(); return { early, still, begun, after: [GW.PL[0].x, GW.PL[0].y, tiles()] };""", how="slow")
        self.assertEqual(got["early"], [0, [False, False]])
        self.assertFalse(got["still"])
        self.assertEqual(got["begun"][0], [True, True])
        self.assertEqual(got["begun"][3], got["after"][2])

    def test_a_plain_box_keeps_its_plain_picture(self):
        """Where the engine finds no GPU it knows (as here) the canvas stays 480 by 270 and the richest look is never tried."""
        self.assertEqual(self.play("GW.newGame(0); step(1200); return { w: canvas.width, fx: GW.FXQ, top: GW.FXM };"), {"w": 480, "fx": 2, "top": 2})

    def test_saves_are_as_they_were(self):
        """A save from before the game was made over is read and written again with nothing lost, added or changed."""
        got = self.play("""GW.playSlot(0); GW.save(); return JSON.parse(store["gloamwell-slot-0"]);""", saves={"gloamwell-slot-0": json.dumps(OLD_SAVE)})
        for s in (got, was := json.loads(json.dumps(OLD_SAVE))):
            s.pop("at"), s.pop("time")
        self.assertEqual(got, was)

    def test_the_first_player_keeps_the_controls_when_a_second_thinks_better_of_it(self):
        got = self.play(self.ALONE.replace("CLS", "0") + """
            const pad = i => ({ id: "Xbox (STANDARD GAMEPAD)", index: i, connected: true, mapping: "standard", timestamp: 0, axes: [0, 0, 0, 0], buttons: Array.from({ length: 17 }, () => ({ pressed: false, touched: false, value: 0 })) });
            const press = (i, b, n = 3) => { const B = pads[i].buttons[b]; B.pressed = true; B.value = 1; step(n); B.pressed = false; B.value = 0; step(3); };
            pads.push(pad(0), pad(1)); step(2); press(0, 5); press(1, 9); const asked = GW.mode; press(1, 1); const x = P.x + P.y; pads[0].axes[0] = 1; step(12); pads[0].axes[0] = 0; pads[0].axes[1] = 1; step(12); return { asked, mode: GW.mode, moved: Math.abs(P.x + P.y - x) > 3 };""")
        self.assertEqual(got, {"asked": 20, "mode": 3, "moved": True})

    def test_the_flask_chosen_in_a_roll_is_the_one_drunk(self):
        got = self.play(self.ALONE.replace("CLS", "0") + """P.belt = [3, 3, 3]; P.sel = 0; P.hp = 50; P.mhp = 100; P.mp = 1; tap("KeyK", 1); tap("KeyE", 1); tap("KeyR", 1); step(30); return { sel: P.sel, belt: P.belt };""")
        self.assertEqual(got, {"sel": 1, "belt": [3, 2, 3]})

    def test_a_picture_too_big_for_the_chip_is_made_smaller_before_the_light_goes(self):
        """On a computer allowed the sharp picture, late frames cost it pixels first, then the light, and only then half the frames."""
        got = self.play("""GW.newGame(0); GW.goFloorOmen(2, -1); GW.P.hp = GW.P.mhp = 1e6; GW.allow(3.4e6); const seen = [canvas.width + ":" + GW.FXQ + ":" + GW.half]; for (let i = 0; i < 160; i++) { step(6, 1 / 20); const n = canvas.width + ":" + GW.FXQ + ":" + GW.half; if (n !== seen[seen.length - 1]) seen.push(n); } return seen;""")
        self.assertEqual(got[0].split(":")[0], "960")
        self.assertEqual(got[-1], "480:0:true")
        self.assertLess([g.split(":")[0] for g in got].index("480"), [g.split(":")[1] for g in got].index("1"))


if __name__ == "__main__":
    unittest.main()
