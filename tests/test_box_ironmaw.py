"""Ironmaw's pictures, made in code: its page and the engine as they are, run in node with a stand-in for the browser and
for the engine's own loop. (How it looks and how fast it is are tried in a browser; test_sofa_box.py plays it.)"""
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
const [games, hash, how] = [process.argv[2], process.argv[3], process.argv[5] || ""], noop = () => {};
// anything asked of the page's elements is answered with more of the same
const fake = () => { const p = new Proxy(function () { return p; }, { get: (o, k) => k === Symbol.toPrimitive ? () => "" : k === "children" || k === "childNodes" ? [] : k === "querySelectorAll" ? () => [] : k === "dataset" || k === "style" ? {} : k === "length" ? 0 : k === "offsetWidth" ? 100 : k === "classList" ? { add() {}, remove() {}, toggle() {}, contains: () => true } : k in o ? o[k] : noop, set: () => true }); return p; };
const els = {}, workers = [], errors = [];
class Worker { constructor(url) { if (how === "refused") throw new Error("no"); this.fails = how === "fails"; this.url = url; this.sent = []; workers.push(this); } postMessage(m) { this.sent.push(m); } terminate() { this.over = true; } }
const win = { console, performance, navigator: { getGamepads: () => [], userAgent: "node", hardwareConcurrency: 4 }, location: { hash, search: "" }, localStorage: { getItem: () => null, setItem() {} },
  addEventListener: noop, removeEventListener: noop, requestAnimationFrame: noop, setTimeout: noop, clearTimeout: noop, setInterval: noop, clearInterval: noop, innerWidth: 1280, innerHeight: 720, devicePixelRatio: 1,
  Blob: class { constructor(a) { this.text = a[0]; } }, URL: { createObjectURL: b => b.text, revokeObjectURL: noop },
  document: { hidden: false, body: fake(), documentElement: fake(), addEventListener: noop, createElement: fake, getElementById: id => els[id] || (els[id] = fake()), querySelector: () => null, querySelectorAll: () => [] } };
if (how !== "none") win.Worker = Worker;
win.window = win.self = win.globalThis = win; vm.createContext(win);
const page = path.join(games, "ironmaw", "index.html"), html = fs.readFileSync(page, "utf8");
const E = { test: true, plan: { rung: 8, helpers: 0, show: 360 }, screen: { w: 160, h: 90, cw: 160, ch: 90, u32: new Uint32Array(160 * 90), crisp: true }, gov: { hold: noop, fps: 60, rung: 8 }, slow: 1, threads: null, tell: noop, alpha: 1, vig: 0 };
let opts = null; E.start = () => opts.ready();
for (const m of html.matchAll(/<script(?:\s+src="([^"?]+)[^"]*")?[^>]*>([\s\S]*?)<\/script>/g)) {
  vm.runInContext(m[1] ? fs.readFileSync(path.join(path.dirname(page), m[1]), "utf8") : m[2], win, { filename: m[1] || "page" });
  if (m[1] && m[1].includes("low3d")) { E.ui = new win.Low3D.UI(); win.Low3D.game = o => { opts = o; return E; }; }
}
// a worker of its own: its text run with nothing about but what a worker has
const alone = text => { const box = vm.createContext({ performance, onmessage: null, postMessage: m => { box.back = m; } }); vm.runInContext(text, box); return job => { box.onmessage({ data: { id: 1, job, slow: 1 } }); return box.back.s; }; };
const out = new Function("IM", "E", "draw", "workers", "alone", "L3", fs.readFileSync(process.argv[4], "utf8"))(win.IM, E, n => { for (let i = 0; i < (n || 1); i++) opts.draw(i * 16); }, workers, alone, win.Low3D);
console.log(JSON.stringify(out)); process.exit(0);
"""


def look(case, body, hash_="#test", how=""):
    with tempfile.TemporaryDirectory() as d:
        run, what = os.path.join(d, "run.js"), os.path.join(d, "what.js")
        with open(run, "w", encoding="utf-8") as f:
            f.write(RUN_JS)
        with open(what, "w", encoding="utf-8") as f:
            f.write(body)
        r = subprocess.run([NODE, run, GAMES, hash_, what, how], capture_output=True, text=True, timeout=300)
        case.assertEqual(r.returncode, 0, r.stderr[-3000:])
        return json.loads(r.stdout.strip().splitlines()[-1])


@unittest.skipUnless(NODE, "node isn't here")
class IronmawsPictures(unittest.TestCase):
    def test_the_painter_needs_nothing_of_the_page(self):
        """The worker that paints beside the game gets the paints as text: run on its own it makes every surface, and
        every creature and weapon in every pose, the very same as the page would."""
        out = look(self, r"""
            const paint = alone(workers[0].url), S = IM.SHOP, bad = []; let n = 0;
            const same = job => { const a = paint(job), b = S.paint(job), eq = (p, q) => p === q || !!p && !!q && p.length === q.length && p.every((v, i) => v === q[i]); n++; if (!(a.px || a.r && a.k) || !["px", "r", "k"].every(k => eq(a[k], b[k])) || !["w", "h", "ax", "ay", "ppu"].every(k => a[k] === b[k]) || JSON.stringify(a.at) !== JSON.stringify(b.at)) bad.push(job.join(" ")); };
            for (const k in S.SURFACE) same(["big", k]);
            for (const k in S.BODIES) for (const [p, c] of [["walk", 4], ["idle", 2], ["wind", 2], ["attack", 2], ["pain", 1], ["die", 5]]) for (let i = 0; i < c; i++) same(["body", k, p, i, (n * 3) % 8, 0.5]);
            for (const g in S.HANDS) for (let i = 0; i < 4; i++) same(["gun", g, i, 0.5]);
            return { n, bad, kinds: Object.keys(S.BODIES).sort(), weapons: Object.keys(S.HANDS), all: Object.keys(IM.KINDS).concat("fighter").sort(), arms: IM.WEAPONS.map(w => w.id).sort() };""")
        self.assertEqual(out["bad"], [])
        self.assertGreater(out["n"], 200)
        self.assertEqual(out["kinds"], out["all"])
        self.assertEqual(sorted(out["weapons"]), out["arms"])

    def test_everything_is_painted_in_the_end(self):
        """With a worker (its pictures come back whenever they do), without one, where one can't be started and where one
        fails once it has: every picture is there in the end, the queue is empty, the worker is let go, and what a level can't do
        without is there from its first frame."""
        body = r"""
            const w = workers[workers.length - 1], paint = w && alone(w.url), left = () => IM.STUDIO.length + IM.FIRST.length;
            IM.startLevel(1, false); const kinds = [...new Set(IM.foes.map(f => f.k))], first = kinds.every(k => IM.SPR[k] && IM.SPR[k].done > 0); let most = 0, frames = 0;
            while ((left() || IM.PAINTER.out.size) && frames < 9000) { frames++; draw(); if (frames > 200) IM.toTitle && IM.state === "play" && IM.toTitle(); if (w && w.fails && w.sent.length && w.onerror) w.onerror({}); else if (w && !w.over && !w.fails) { most = Math.max(most, w.sent.length); while (w.sent.length) { const m = w.sent.shift(); w.onmessage({ data: { id: m.id, s: paint(m.job) } }); } } }
            return { first, frames, most, left: left(), over: w ? !!w.over : null, whole: Object.keys(IM.SHOP.BODIES).filter(k => !IM.SPR[k] || IM.SPR[k].done !== IM.SPR[k].all), on: IM.PAINTER.on };"""
        for how in ("", "none", "refused", "fails"):
            out = look(self, body, how=how)
            self.assertTrue(out["first"], (how, out))
            self.assertEqual((out["left"], out["whole"], out["on"]), (0, [], False), (how, out))
            self.assertLess(out["frames"], 9000)
            if not how:
                self.assertTrue(out["over"])
                self.assertLessEqual(out["most"], 2)

    def test_the_creatures_are_the_size_they_are_hit_at(self):
        """Each is drawn about as tall as the game takes it to be, stands on the ground, and lies low at the end; and the
        Coldheart's core, which takes little harm unless it's open, is plainly shut in every other pose, and seen open for as
        long as it can be hurt."""
        out = look(self, r"""
            const S = IM.SHOP, r = {}, glow = s => { let n = 0; for (const i of s.px) if (i >> 4 === 15) n++; return n / s.px.length; };
            for (const k in S.BODIES) { const s = S.paint(["body", k, "idle", 0, 0, 1]), d = S.paint(["body", k, "die", 4, 0, 1]); r[k] = { h: s.ay / s.ppu, foot: (s.h - s.ay) / s.ppu, want: k === "fighter" ? 0.8 : IM.KINDS[k].h, lies: d.ay / d.ppu, fly: !!(IM.KINDS[k] || {}).fly }; }
            // which picture the Coldheart is drawn with: open for as long as it can be hurt, whatever it's doing, and shut after
            IM.startLevel(8, false); const f = IM.foes.find(q => q.k === "coldheart"), P = IM.P, sprite = IM.ray.sprite, seen = {}; P.x = f.x - 3; P.y = f.y; P.a = 0; f.a = Math.PI; f.shown = -1e9;
            IM.PAINTER.stop(); for (let n = 0; n < 40; n++) IM.studio(1000);   // (all that this level needs)
            for (const st of ["chase", "pain", "idle"]) for (const open of [0, 1]) { f.st = st; f.t = 1; f.open = open; f.shown = -1e9; let s = null; IM.ray.sprite = function (a, x, y) { if (x === f.x && y === f.y && a.h > 40) s = a; return sprite.apply(this, arguments); }; draw(); IM.ray.sprite = sprite; seen[st + open] = s && glow(s) > 0.05 ? "open" : s ? "shut" : "not drawn"; }
            const cold = p => glow(S.paint(["body", "coldheart", p[0], p[1], 0, 1]));
            return { r, seen, open: Math.min(cold(["attack", 0]), cold(["attack", 1])), shut: Math.max(...[["walk", 4], ["idle", 2], ["wind", 2], ["pain", 1], ["die", 5]].flatMap(([p, n]) => Array.from({ length: n }, (_, i) => cold([p, i])))) };""")
        for k, r in out["r"].items():
            self.assertLess(r["foot"], 0.08, k)
            if not r["fly"]:
                self.assertTrue(0.88 < r["h"] / r["want"] < 1.13, (k, r))
            self.assertLess(r["lies"], 0.45 if r["want"] < 1 else r["want"] * 0.72, (k, r))
        self.assertGreater(out["open"], out["shut"] * 4 + 0.01, out)
        self.assertEqual(out["seen"], {st + str(n): ("shut", "open")[n] for st in ("chase", "pain", "idle") for n in (0, 1)})

    def test_a_great_one_thats_hit_lightens_and_never_goes_white(self):
        """A hit lights a creature up for a moment, three times a second at most. The small ones go white; a great one, which can
        fill the screen, keeps its own colours and its shape, only lighter."""
        out = look(self, r"""
            const r = {}; for (const [k, lv] of [["warden", 3], ["coldheart", 8], ["husk", 0]]) { IM.startLevel(lv, false); const f = IM.foes.find(q => q.k === k), P = IM.P, sprite = IM.ray.sprite; P.x = f.x - 3; P.y = f.y; P.a = 0; f.a = Math.PI; f.st = "chase"; f.t = 1; f.open = 0; f.shown = -1e9;
              const seen = on => { f.flashT = on ? 0.05 : 0; let s = null; IM.ray.sprite = function (a, x, y, z, L, full, flip, k, map) { if (x === f.x && y === f.y && a.h > 20 && a.ppu !== 80) s = [a.px, map && map.px]; return sprite.apply(this, arguments); }; draw(); IM.ray.sprite = sprite; return s; };
              const plain = seen(false), hit = seen(true), px = hit[0].filter(i => i), to = i => hit[1][i], ramps = a => new Set(a.map(i => i >> 4)).size, mean = a => a.reduce((n, i) => n + (i & 15), 0) / a.length, body = Array.from(px).filter(i => i >> 4 < 14);
              r[k] = { plain: !plain[1], kept: body.every(i => to(i) >> 4 === i >> 4), lighter: mean(body.map(to)) - mean(body), before: ramps(Array.from(px)), after: ramps(Array.from(px).map(to)), order: body.every(i => (i & 15) < 1 || (to(i) & 15) >= (to(i - 1) & 15)), shades: new Set(body.map(i => to(i) & 15)).size, fires: Array.from(px).filter(i => i >> 4 > 13).every(i => to(i) === i) }; }
            return r;""")
        for k in ("warden", "coldheart"):
            r = out[k]
            self.assertTrue(r["plain"] and r["kept"] and r["order"] and r["fires"], (k, r))
            self.assertEqual(r["before"], r["after"], (k, r))
            self.assertGreater(r["lighter"], 1.5, (k, r))
            self.assertGreaterEqual(r["shades"], 6, (k, r))
        self.assertEqual(out["husk"]["after"], 1, out["husk"])            # (all of it in the one white)

    def test_a_tall_hall_is_only_a_picture(self):
        """The great ones' halls are drawn higher than the rules know them: what the Coldheart sees, and what stops a shot, goes
        by the old height before a picture is drawn and after; and a picture that was drawn left nothing changed."""
        out = look(self, r"""
            const r = []; for (const k of [3, 8, 0]) { IM.startLevel(k, false); const m = IM.lv.m, rules = m.ceil, was = Array.from(rules), T = IM.ray.render; let drawn = 0;
              IM.ray.render = function (q) { drawn = Math.max(...Array.from(q.ceil).filter((c, i) => !q.solid[i] && c < 3)); return T.apply(this, arguments); }; draw(3); IM.ray.render = T;
              r.push({ k, same: m.ceil === rules && was.every((c, i) => c === rules[i]), halls: was.filter((c, i) => !m.solid[i] && c === 1.25).length, higher: Array.from(IM.lv.tall).filter((c, i) => c > was[i]).length, drawn }); }
            return r;""")
        self.assertTrue(all(r["same"] for r in out), out)
        for r in out[:2]:
            self.assertGreater(r["halls"], 100, r)
            self.assertGreater(r["higher"], 100, r)
            self.assertGreaterEqual(r["drawn"], 2, r)
        self.assertEqual(out[2]["higher"], 0)

    def test_every_cell_has_its_picture(self):
        """Every level and arena: each texture number on a wall, a floor, a ceiling, a step or a door has a picture
        (a wall's never a bare one), the numbers fit in the byte they're kept in, and a floor still sounds as what it is."""
        out = look(self, r"""
            const bad = [], most = []; let floors = 0;
            const check = name => { const m = IM.lv.m, T = IM.ray.tex, seen = new Set(), walls = new Set(); most.push(T.length);
              for (let i = 0; i < m.w * m.h; i++) { if (m.solid[i]) { seen.add(m.wtex[i]); walls.add(m.wtex[i]); continue; } seen.add(m.ftex[i]); seen.add(m.stex[i]); seen.add(m.utex[i]); if (m.ctex[i] !== 255) seen.add(m.ctex[i]); if (m.mask[i]) seen.add(m.mask[i]); if (IM.lv.ground[i] < 44) floors++; else bad.push(name + " floor"); }
              for (const t of seen) { const p = T[t]; if (!p) { bad.push(name + " " + t + " missing"); continue; } let s = 0, v = 0; for (const i of p.px) s += i & 15; s /= 4096; for (const i of p.px) v += ((i & 15) - s) ** 2; if (s < 0.5 || Math.sqrt(v / 4096) < (walls.has(t) ? 1.2 : 0.3)) bad.push(name + " " + t + " bare"); } };
            for (let k = 0; k < 9; k++) { IM.startLevel(k, false); check("level " + k); }
            // a step on each kind of floor, and what's heard of it
            const heard = {}, play = L3.Synth.prototype.play;
            for (const [k, kinds] of [[0, { grate: 11, ash: 22, tile: 24 }], [5, { snow: 26 }]]) { IM.startLevel(k, false); const lv = IM.lv, m = lv.m, P = IM.P; for (const n in kinds) { const i = lv.ground.findIndex((t, i) => t === kinds[n] && !m.solid[i] && !lv.wet[i]); heard[n] = i < 0 ? "none" : (P.x = i % m.w + 0.5, P.y = (i / m.w | 0) + 0.5, P.z = m.floor[i], P.vx = 1.5, P.vy = 0, P.step = -1, L3.Synth.prototype.play = s => { if (/^step/.test(s)) heard[n] = s; }, IM.stepPlayer(0.001), heard[n]); } }
            L3.Synth.prototype.play = play;
            for (let k = 0; k < IM.ARENA_LIST.length; k++) { IM.save().arena.map = k; IM.save().arena.mode = 0; IM.startArena(); check("arena " + k); }
            return { bad, most: Math.max(...most), floors, heard };""")
        self.assertEqual(out["bad"], [])
        self.assertEqual(out["heard"], {"grate": "stepGrate", "ash": "stepSoft", "snow": "stepSnow", "tile": "stepHard"})
        self.assertLess(out["most"], 254)                                # (255 is the sky)
        self.assertGreater(out["floors"], 1000)

    def test_dressing_is_never_in_the_way(self):
        """What hangs and lies about is only looked at: never where something is picked up or stood on for a reason, never
        tall on the floor, the same each time, and nothing of it is among what stops you or can be shot."""
        out = look(self, r"""
            const bad = [], n = []; const at = () => { const lv = IM.lv, m = lv.m, D = IM.dressing; n.push(D.length);
              for (const d of D) { const i = m.at(d.x, d.y), top = d.z + d.s.ay / d.s.ppu * (d.k || 1) - m.floor[i], foot = d.z - m.floor[i]; if (m.solid[i] || lv.hurt[i] || lv.doors.some(q => q.i === i) || lv.lifts.some(q => q.i === i) || lv.things.some(t => m.at(t.x, t.y) === i && !/[xtpvlSd]/.test(t.c)) || lv.pads[i] || lv.ringAt[i]) bad.push([d.x, d.y]); if (foot < 0.05 && top > 0.36) bad.push(["tall", top]); } };
            const again = []; for (let k = 0; k < 9; k++) { IM.startLevel(k, false); at(); const a = JSON.stringify(IM.dressing.map(d => [d.x, d.y, d.z])); IM.startLevel(k, false); again.push(a === JSON.stringify(IM.dressing.map(d => [d.x, d.y, d.z]))); if (IM.decor.length !== IM.lv.things.filter(t => /[xtpvlSd]/.test(t.c)).length) bad.push("in the way"); }
            for (let k = 0; k < IM.ARENA_LIST.length; k++) { IM.save().arena.map = k; IM.save().arena.mode = 0; IM.startArena(); at(); }
            return { bad, n, again };""")
        self.assertEqual(out["bad"], [])
        self.assertTrue(all(out["again"]))
        self.assertTrue(all(20 < n <= 220 for n in out["n"]), out["n"])

    def test_smooth_letters_but_never_on_a_pi(self):
        """What's written over the picture is smooth where a graphics chip draws it on 480 lines or more. A Raspberry Pi of
        any age, a machine with no graphics chip and a small picture keep the plain letters, and so their speed and memory."""
        out = look(self, r"""
            const wears = (family, ch, gl, software) => { E.probe = { family, software: !!software }; E.screen.ch = ch; E.screen.gl = gl; const a = IM.lettering(); return a ? a.caps && a.weight === 800 && /monospace$/.test(a.face) : false; };
            return { smooth: [wears("desktop", 1080, {}), wears("mobile", 720, {}), wears("desktop", 480, {})],
              plain: [wears("pi3", 360, {}), wears("pi4", 540, {}), wears("pi5", 1080, {}), wears("desktop", 360, {}), wears("desktop", 1080, null), wears("software", 1080, {}, true)] };""")
        self.assertEqual(out["smooth"], [True] * 3)
        self.assertEqual(out["plain"], [False] * 6)


if __name__ == "__main__":
    unittest.main()
