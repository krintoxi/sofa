"""Void Drifter's rules and drawings, and the engine's solid shapes its ships are made with, run in node: the page and the
engine's files as they are, on a canvas that takes every call and keeps only the pixels put on it. (How it looks and how
fast it is are tried in a browser.)"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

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
  base.putImageData = (id, x, y) => { calls.n++; const u = c.u || (c.u = new Uint32Array(c.width * c.height)), s = new Uint32Array(id.data.buffer); for (let j = 0; j < id.height; j++) for (let i = 0; i < id.width; i++) u[(y + j) * c.width + x + i] = s[j * id.width + i]; };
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
win.ImageData = ImageData;
win.window = win.self = win.globalThis = win; vm.createContext(win);
const page = path.join(games, "void-drifter", "index.html"), html = fs.readFileSync(page, "utf8");
for (const m of html.matchAll(/<script(?:\s+src="([^"?]+)[^"]*")?[^>]*>([\s\S]*?)<\/script>/g)) vm.runInContext(m[1] ? fs.readFileSync(path.join(path.dirname(page), m[1]), "utf8") : m[2], win, { filename: m[1] || "void-drifter" });
const step = (n = 1, dt = 1 / 60) => { for (let i = 0; i < n; i++) { now += dt * 1000; const q = raf; raf = []; for (const f of q) f(now); } };
const key = (code, down) => { for (const f of on[down ? "keydown" : "keyup"] || []) f({ code, key: code, preventDefault() {}, repeat: false }); };
const tap = (code, n = 2) => { key(code, true); step(n); key(code, false); };
step(3);
const out = new Function("VD", "L2", "step", "key", "tap", "store", "calls", "canvas", "pads", body)(win.VD, win.Low2D, step, key, tap, store, calls, ids.c, win.pads);
console.log(JSON.stringify(out)); process.exit(0);
"""


def play(case, body, hash_="#test", saves=None, how=""):
    with tempfile.TemporaryDirectory() as d:
        run, what = os.path.join(d, "run.js"), os.path.join(d, "what.js")
        with open(run, "w", encoding="utf-8") as f:
            f.write(RUN_JS)
        with open(what, "w", encoding="utf-8") as f:
            f.write(body)
        r = subprocess.run([NODE, run, GAMES, hash_, what, json.dumps(saves or {}), how], capture_output=True, text=True, timeout=300)
        case.assertEqual(r.returncode, 0, r.stderr[-3000:])
        return json.loads(r.stdout.strip().splitlines()[-1])


@unittest.skipUnless(NODE, "needs node")
class Solids(unittest.TestCase):
    """Low2D's Solid: a thing with height, painted at every angle under one light."""
    SHIP = """const mats = [[["#101820", "#304050", "#6080a0", "#c0d8f0"]], [["#402010", "#ff9030"], { glow: 1 }]];
        const parts = [{ m: 0, p: [[9, 0], [-6, -6], [-6, 6]], z: 3, e: 0.5, b: 4, round: 1 }, { m: 1, x: -5, y: 2, r: 1.2, z: 4, two: 1 }, { m: 0, l: [[-4, 0], [6, 0]], w: 0.8, z: -1 }];
        const make = o => new L2.Solid(parts, Object.assign({ mats, size: 24, k: 1, n: 16 }, o)); const look = s => { let h = 0; for (const v of s.c.u) h = (Math.imul(h, 31) + v) | 0; return h; };"""

    def test_a_step_at_a_time_comes_out_the_same(self):
        got = play(self, self.SHIP + """const a = make().all(), b = make(); let n = 0; while (!b.step(0)) n++; const c = make(); c.step(0); c.turn(5); while (!c.step(0, 2)); const some = c.left; c.all();
            return { same: look(a) === look(b), mixed: look(a) === look(c), n, some, left: [a.left, b.left, c.left], let_go: a.H === null && b.H === null && c.H === null, again: b.step(1) };""")
        self.assertTrue(got["same"] and got["mixed"] and got["let_go"] and got["again"], got)
        self.assertGreater(got["n"], 100)                     # (small steps: a slow box never waits for a whole sheet)
        self.assertEqual(got["left"], [0, 0, 0])
        self.assertLess(got["some"], 16)

    def test_the_light_stays_where_it_is(self):
        """Whichever way it's turned, the side towards the light (the top left) is the brighter one."""
        got = play(self, self.SHIP + """const s = new L2.Solid([{ m: 0, r: 9, z: 6, e: 0, round: 1 }], { mats, size: 24, n: 8 }).all(), out = [];
            for (let i = 0; i < 8; i++) { let a = 0, b = 0; for (let y = 0; y < 24; y++) for (let x = 0; x < 24; x++) { const v = s.c.u[y * s.c.width + i * 24 + x] >> 8 & 255; if (x + y < 20) a += v; if (x + y > 26) b += v; } out.push([a, b]); } return out;""")
        self.assertEqual(len(got), 8)
        for near, far in got:
            self.assertGreater(near, far * 1.5)

    def test_a_sheet_is_never_wider_than_a_small_chip_takes(self):
        got = play(self, self.SHIP + """const s = make({ size: 96, k: 4, n: 32 }), at = []; s.turn(25); s.draw({ drawImage(...a) { at.push(a.slice(1)); } }, 25 / 32 * Math.PI * 2, 50, 60); return { w: s.c.width, h: s.c.height, cols: s.cols, at: at[0] };""")
        self.assertEqual(got, {"w": 2016, "h": 192, "cols": 21, "at": [4 * 96, 96, 96, 96, 2, 12, 96, 96]})

    def test_a_ship_that_only_sways_keeps_a_few_angles(self):
        got = play(self, self.SHIP + """const a = make({ n: 32 }).all(), b = make({ n: 32, first: 22, kept: 5 }).all(); let same = 0, some = 0;
            for (let i = 0; i < 5; i++) for (let y = 0; y < 24; y++) for (let x = 0; x < 24; x++) { const v = b.c.u[y * b.c.width + i * 24 + x]; if (v) some++; if (v === a.c.u[y * a.c.width + (22 + i) * 24 + x]) same++; }
            return { w: b.c.width, same, some, at: [20, 22, 24, 26, 30].map(i => b.frame(i / 32 * Math.PI * 2)) };""")
        self.assertEqual((got["w"], got["same"], got["at"]), (120, 5 * 24 * 24, [0, 0, 2, 4, 4]))
        self.assertGreater(got["some"], 200)


@unittest.skipUnless(NODE, "needs node")
class VoidDrifter(unittest.TestCase):
    def test_every_screen_zone_and_boss_runs_in_both_looks(self):
        """The title and its pages, the hangar, the map, each event, the shop, both endings, a fight, a field and a boss in
        each zone, one ship and two: drawn in the plain look and the richest without an error."""
        for look in ("light", "rich"):
            got = play(self, """const seen = []; const on = (n, k) => { step(k || 6); seen.push(n + ":" + VD.mode); }; for (const m of ["options", "how", "records", "title"]) { VD.menu.show(m); on(m); }
                VD.openHangar(); on("hangar", 30); for (const id in VD.SHIPS) VD.SAVE.ships[id] = 1; VD.openHangar(); on("hangar", 30);
                for (const two of [0, 1]) for (const z of [0, 1, 2, 3]) for (const type of ["fight", "mine", "boss"]) {
                  VD.start(Object.keys(VD.SHIPS)[z], [{ pad: 0, bot: true }].concat(two ? [{ pad: 1, bot: true, ship: Object.keys(VD.SHIPS)[z] }] : [])); VD.RUN.zone = z; VD.RUN.weapons = Object.keys(VD.WEAPONS).map(id => ({ id, lvl: 2 })); VD.RUN.mods = ["shield", "drone", "magnet"]; VD.fitStats(); for (const p of VD.PL) p.hull = p.max = 9000;
                  VD.fly(type); for (let i = 0; i < 12; i++) { for (const p of VD.PL) p.wi = i % 6; if (i === 6) VD.bomb(VD.PL[0]); on("", 25); } if (VD.BOSS) { VD.damageThing(VD.BOSS, VD.BOSS.hp * 0.7); on("hurt", 40); VD.damageThing(VD.BOSS, 1e6); } on(type + z, 60); }
                VD.start("vagrant", [{ pad: 0 }]); VD.RUN.col = VD.RUN.row = 0; VD.openMap(); on("map", 30); for (const e of VD.EVENTS) { VD.EVT = Object.assign({}, e); VD.mode = "event"; on(e.id, 40); VD.eventChoice(e.opts[0][1]); on(e.id); } VD.RUN.ore = 500; VD.openShop(); on("shop", 30);
                for (const won of [false, true]) { VD.start("vagrant", [{ pad: 0 }, { pad: 1, ship: "wasp" }]); VD.RUN.zone = won ? 3 : 1; VD.fly("fight"); VD.RUN.won = won; VD.runOver(won); on("over", 120); } return { n: seen.length, last: seen.slice(-3), look: VD.G.tier.name };""", "#test&tier=" + look)
            self.assertEqual((got["look"], got["last"]), (look, ["shop:shop", "over:over", "over:over"]))

    def test_a_sector_waits_for_its_pictures(self):
        """On a slow box a sector chosen before what it needs is painted waits on the map, moving, and starts by itself with
        nothing it needs left to paint; what isn't needed yet is painted later."""
        got = play(self, """const left = []; step(3); const title = VD.undone(); VD.start("vagrant", [{ pad: 0 }]); VD.openMap(); VD.RUN.map[0].forEach(s => s.type = "fight"); step(2); VD.goNode(0); left.push(VD.undone()); const from = VD.mode; let n = 0; const covered = VD.SCREENS.covers();
            while (VD.mode !== "play" && n < 20000) { step(1); n++; if (n % 50 === 0) left.push(VD.undone()); } return { title, from, n, left, mode: VD.mode, now: VD.undone(), foes: VD.SEC.waves.flat().every(k => !VD.SHEETS["f" + k].left), later: VD.EASEL.length };""", how="slow")
        self.assertGreater(got["title"], 0)
        self.assertEqual((got["from"], got["mode"], got["now"], got["foes"]), ("fading", "play", 0, True))
        self.assertGreater(got["n"], 30)
        self.assertGreater(got["later"], 0)
        self.assertEqual(got["left"], sorted(got["left"], reverse=True))

    def test_painting_ahead_is_not_a_slow_box(self):
        """Frames filled with painting on purpose never count against the box: on the title, in the hangar, on the map and
        in the wait before a sector the look stays where it was."""
        got = play(self, """const at = []; const now = () => at.push([VD.mode, VD.G.gov.rung]); now(); step(300); now(); VD.openHangar(); step(200); now(); VD.start("vagrant", [{ pad: 0 }]); VD.openMap(); VD.RUN.map[0].forEach(s => s.type = "fight"); step(5); VD.goNode(0);
            let n = 0; while (VD.mode !== "play" && n++ < 20000) step(1); now(); return { at, n };""", hash_="#test", how="slow")
        self.assertGreater(got["n"], 30)
        self.assertEqual({r for _, r in got["at"]}, {got["at"][0][1]}, got["at"])

    def test_leaving_the_hangar_waits_for_no_picture(self):
        """A ship launched before the hangar's own big pictures are painted: the page draws what it has and paints nothing on
        the spot (each would be a good part of a second on a slow box)."""
        got = play(self, """VD.openHangar(); step(2); VD.EASEL.length = 0; const left = () => ["hvagrant", "lwasp", "lbulwark", "lspectre"].map(k => VD.SHEETS[k].left); const a = left(); VD.mode = "fading"; step(3); return [a, left()];""", how="slow")
        self.assertGreater(min(got[0]), 0)
        self.assertEqual(got[0], got[1])

    def test_a_fight_starts_with_its_bomb_and_a_second_ship_on_the_way(self):
        """However quickly a first sector is chosen, the bomb and the dash are painted when it starts, the other big blasts come
        next, and the ship a second pilot would bring is in the queue before anyone asks."""
        got = play(self, """VD.start("vagrant", [{ pad: 0 }]); VD.openMap(); VD.RUN.map[0].forEach(s => s.type = "fight"); step(2); VD.goNode(0); let n = 0; while (VD.mode !== "play" && n++ < 20000) step(1); const some = k => { const u = VD.FX.P[k].c.u; return !!u && u.some(v => v); };
            return { bomb: some("nova"), dash: some("whoosh"), next: VD.EASEL[0] && VD.EASEL[0].name, second: VD.EASEL.some(e => e.name === "ship 1") || !VD.SHEETS.vagrant1.left };""", how="slow")
        self.assertEqual(got, {"bomb": True, "dash": True, "next": "blasts", "second": True})

    def test_the_rules_never_ask_how_it_looks(self):
        """The same dice give the same battle in the plain look and the richest: nothing the picture does reaches the game."""
        body = """const f = v => Math.round(v * 1e6), out = []; for (const [z, type] of [[0, "fight"], [1, "mine"], [2, "boss"], [3, "boss"]]) { VD.dice(z + 5); VD.start("spectre", [{ pad: 0, bot: true }, { pad: 1, bot: true, ship: "wasp" }]); VD.RUN.zone = z; VD.RUN.weapons = [{ id: "flak", lvl: 2 }, { id: "missile", lvl: 1 }];
              for (const p of VD.PL) p.hull = p.max = 5000; VD.fly(type); VD.bomb(VD.PL[0]); VD.sim(25); out.push([VD.mode, VD.RUN.score, VD.RUN.ore, VD.RO.length, VD.PL.map(p => [f(p.x), f(p.y), f(p.hull)]), VD.BOSS && f(VD.BOSS.hp)]); } return out;"""
        plain, rich = (play(self, body, "#test&tier=" + k) for k in ("light", "rich"))
        self.assertEqual(plain, rich)
        self.assertGreater(plain[0][1], 0)

    def test_what_is_kept_on_the_box_is_as_it_was(self):
        old = {"v": 2, "best": 4310, "deepest": 2, "runs": 7, "wins": 0, "ships": {"vagrant": 1, "wasp": 1, "bulwark": 1, "spectre": 0}, "opts": {"music": 3, "sound": 8, "rumble": 1, "shake": 1, "fx": "auto", "pace": "auto"}, "lastShip": "wasp"}
        got = play(self, """return { save: VD.SAVE, now: JSON.parse(store["void-drifter"] || "null") };""", saves={"void-drifter": json.dumps(old)})
        self.assertEqual({k: got["save"][k] for k in old}, old)


if __name__ == "__main__":
    unittest.main()
