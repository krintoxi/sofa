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


if __name__ == "__main__":
    unittest.main()
