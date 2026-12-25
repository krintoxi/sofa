"""Gloamwell's rules and drawings, run in node with nothing drawn: its page and the engine's files as they are, on a
canvas that takes every call and draws none of it. (How it looks and how fast it is are tried in a browser.)"""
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
const [games, hash, body, saves] = [process.argv[2], process.argv[3], fs.readFileSync(process.argv[4], "utf8"), JSON.parse(process.argv[5] || "{}")];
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
const win = { console, performance: { now: () => now }, navigator: { getGamepads: () => [], userAgent: "node", hardwareConcurrency: 4 }, location: { hash, pathname: "/play/", search: "", href: "http://localhost/" }, screen: { width: 960, height: 540 }, innerWidth: 960, innerHeight: 540, devicePixelRatio: 1,
  localStorage: { getItem: k => k in store ? store[k] : null, setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; } }, addEventListener: listen, removeEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }),
  requestAnimationFrame: f => raf.push(f), cancelAnimationFrame() {}, setTimeout: f => { f(); return 0; }, clearTimeout() {}, setInterval: () => 0, clearInterval() {}, getComputedStyle: () => ({}),
  document: { hidden: false, createElement: el, getElementById: i => ids[i] || (ids[i] = new Canvas(480, 270)), addEventListener: listen, querySelector: () => null, querySelectorAll: () => [], head: el(), body: el(), documentElement: Object.assign(el(), { clientWidth: 960, clientHeight: 540 }) } };
win.window = win.self = win.globalThis = win; vm.createContext(win);
const page = path.join(games, "gloamwell", "index.html"), html = fs.readFileSync(page, "utf8");
for (const m of html.matchAll(/<script(?:\s+src="([^"?]+)[^"]*")?[^>]*>([\s\S]*?)<\/script>/g)) vm.runInContext(m[1] ? fs.readFileSync(path.join(path.dirname(page), m[1]), "utf8") : m[2], win, { filename: m[1] || "gloamwell" });
const step = (n = 1, dt = 1 / 60) => { for (let i = 0; i < n; i++) { now += dt * 1000; const q = raf; raf = []; for (const f of q) f(now); } };
const key = (code, down) => { for (const f of on[down ? "keydown" : "keyup"] || []) f({ code, key: code, preventDefault() {}, repeat: false }); };
const tap = (code, n = 2) => { key(code, true); step(n); key(code, false); };
step(3);
const out = new Function("GW", "step", "key", "tap", "store", "calls", "canvas", body)(win.GW, step, key, tap, store, calls, ids.c);
console.log(JSON.stringify(out)); process.exit(0);
"""


@unittest.skipUnless(NODE, "needs node")
class Gloamwell(unittest.TestCase):
    def play(self, body, hash_="#test", saves=None):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (("run.js", RUN_JS), ("body.js", body)):
                with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                    f.write(text)
            r = subprocess.run([NODE, os.path.join(d, "run.js"), GAMES, hash_, os.path.join(d, "body.js"), json.dumps(saves or {})], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return json.loads(r.stdout.strip().splitlines()[-1])

    ALONE = "GW.newGame(CLS); GW.goFloorOmen(2, -1); step(90); const P = GW.P; for (const m of GW.MON) m.on = false; P.hp = P.mhp = 1e6;"
    DUMMY = "const foe = () => { const m = GW.spawnMon(4, P.x + 16, P.y, false); m.hp = m.mhp = 1e6; m.awake = true; m.stun = 1e9; return m; };"

    def test_a_press_in_a_roll_or_between_blows_is_answered(self):
        """A blow asked for while a roll is on comes as the roll ends, and one asked for a moment before the arm is
        free comes when it is; a press long before is let go."""
        got = self.play((self.ALONE + self.DUMMY).replace("CLS", "0") + """
            const near = () => { const m = foe(); return m; }; const m = near();
            tap("KeyK"); const rolling = P.dashT > 0; step(3); tap("KeyJ"); let n = 0; while (P.swing <= 0 && n < 30) { step(1); n++; } const afterRoll = P.swing > 0, stillRolling = P.dashT > 0;
            step(60); tap("KeyJ"); step(1); P.atkCD = 0.15; P.swing = 0; tap("KeyJ"); n = 0; while (P.swing <= 0 && n < 14) { step(1); n++; } const kept = P.swing > 0;
            step(60); P.atkCD = 0.9; P.swing = 0; tap("KeyJ"); step(70); const old = P.swing > 0;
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

    def test_every_floor_and_menu_runs_in_the_plain_and_the_richest_look(self):
        body = """for (let c = 0; c < 3; c++) { GW.newGame(c); step(20); }
            for (let z = 0; z < 6; z++) { GW.goFloorOmen(2 + z * 4, -1); step(20); const P = GW.P; P.hp = P.mhp = 1e6; GW.MT.forEach((m, i) => { const o = GW.spawnMon(i, P.x + 20, P.y, i % 3 === 0); if (o) o.awake = true; }); key("KeyJ", true); for (const k of ["KeyU", "KeyI", "KeyO", "KeyK", "KeyR"]) tap(k, 25); key("KeyJ", false); step(60); }
            for (const k in GW.M) { GW.goTown(); step(4); GW.setMode(GW.M[k]); step(8); GW.setMode(GW.M.M_PLAY); step(2); }
            return { mode: GW.mode, w: canvas.width, fx: GW.FXQ };"""
        self.assertEqual(self.play(body, "#test&letters=pixel&fx=2"), {"mode": 3, "w": 480, "fx": 2})
        self.assertEqual(self.play(body, "#test&letters=smooth&fx=3"), {"mode": 3, "w": 960, "fx": 3})

    def test_a_plain_box_keeps_its_plain_picture(self):
        """Where the engine finds no GPU it knows (as here) the canvas stays 480 by 270 and the richest look is never tried."""
        self.assertEqual(self.play("GW.newGame(0); step(1200); return { w: canvas.width, fx: GW.FXQ, top: GW.FXM };"), {"w": 480, "fx": 2, "top": 2})

    def test_saves_are_as_they_were(self):
        """A save from before is read whole and written with the same parts."""
        got = self.play("""GW.newGame(1); GW.P.gold = 777; GW.P.name = "ODA"; GW.save(); const a = JSON.parse(store["gloamwell-slot-0"]); GW.readSlots(); GW.playSlot(0); step(5); GW.save(); const b = JSON.parse(store["gloamwell-slot-0"]);
            return { v: a.v, keys: Object.keys(a).sort().join() === Object.keys(b).sort().join(), extra: Object.keys(a).filter(k => /combo|blow|kept|lun|castT/.test(k)), gold: b.gold, name: b.name };""")
        self.assertEqual(got, {"v": 2, "keys": True, "extra": [], "gold": 777, "name": "ODA"})


if __name__ == "__main__":
    unittest.main()
