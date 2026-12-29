#!/usr/bin/env node
/* Kharrow left running: does anything it holds keep growing?

     node tools/wyrd-soak.mjs                              # 6 rounds of play, over two hours of the game's own time, in about a minute
     node tools/wyrd-soak.mjs --rounds 30 --json /tmp/soak.json
     node tools/wyrd-soak.mjs --root ../sofa-main/deploy/sofa-box     # another checkout: before and after
     node tools/wyrd-soak.mjs --look 0                     # the light look of the 3D game (else its fullest, held); --flat is the 2D one
     node tools/wyrd-soak.mjs --real 1                     # a minute of the clock, the game playing itself (#demo); 45 for a long one
     node tools/wyrd-soak.mjs --real 15 --at walk          # …or out in the open country, round and round through its regions (set down further on where something stops it)
     node tools/wyrd-soak.mjs --real 1 --at pause --rest   # …or left on a menu (title, pause), as it is once nobody's touched it

   It serves the games from this checkout and starts a Chrome of its own (headless, its own profile, closed and removed
   at the end). In rounds, a delver lives the whole game over and over with the game's clock run fast (its own steps,
   WY.sim, with real frames drawn between them): the trades in the open world, a walk through several regions, floors
   of the Maw, a cave, the Hollow, new gear every few minutes, the shops, a full bag, finds left lying, falls. After
   each round the garbage is collected and what's left is counted:
     heap       the script's memory still held (MB)
     gpu        WebGL buffers and textures alive, and the bytes in the buffers (MB; most: at any moment so far)
     page       elements and listeners in the page
     lists      what the game itself keeps: things lying on the ground, foes, nodes, bodies, rocks remembered as spent
     save       the save's size (KB)
   A round is the same work each time, so what grows from round to round is kept for nothing. The last lines set the
   second half against the first: it exits 1 if the heap, the GPU's bytes, the page or a list still climbs.

   The numbers are this computer's Chrome, not a Pi's: a leak is a leak on both; how long it takes to hurt is not. */
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { guard, SIGNALS } from "./browser-guard.mjs";

const args = process.argv.slice(2), HERE = path.dirname(fileURLToPath(import.meta.url));
const opt = (n, d) => { const i = args.indexOf("--" + n); return i < 0 ? d : args[i + 1]; };
if (args.includes("--help") || args.includes("-h")) { console.log(fs.readFileSync(fileURLToPath(import.meta.url), "utf8").split("*/")[0].replace(/^#!.*\n\/\* ?/, "")); process.exit(0); }
const ROOT = path.resolve(opt("root", path.join(HERE, "..", "deploy", "sofa-box"))), ROUNDS = +opt("rounds", 6), REAL = +opt("real", 0), AT = opt("at", "play"), JSON_OUT = opt("json", ""), LOOK = +opt("look", 1), FLAT = args.includes("--flat");
const sleep = ms => new Promise(r => setTimeout(r, ms));
function connect(ws) {
  return new Promise((ok, bad) => {
    const s = new WebSocket(ws); let id = 0; const wait = new Map(), on = [];
    s.onopen = () => ok({ send(m, p) { return new Promise((r, j) => { const i = ++id; wait.set(i, { r, j, m }); s.send(JSON.stringify({ id: i, method: m, params: p || {} })); }); }, on(cb) { on.push(cb); }, close() { s.close(); } });
    s.onerror = () => bad(new Error("ws"));
    s.onmessage = m => { const d = JSON.parse(m.data); if (d.id && wait.has(d.id)) { const w = wait.get(d.id); wait.delete(d.id); d.error ? w.j(new Error(w.m + JSON.stringify(d.error))) : w.r(d.result); } else for (const cb of on) cb(d); };
  });
}
function findChrome() {
  const env = process.env.CHROME; if (env && fs.existsSync(env)) return env;
  for (const f of ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium"]) if (fs.existsSync(f)) return f;
  for (const dir of (process.env.PATH || "").split(path.delimiter)) for (const n of ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"]) { const f = path.join(dir, n); if (fs.existsSync(f)) return f; }
  throw new Error("no Chrome found: set CHROME to its program");
}
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const srv = http.createServer((req, res) => {
  const full = path.join(ROOT, path.normalize(decodeURIComponent(req.url.split(/[?#]/)[0])).replace(/\/$/, "/index.html"));
  fs.readFile(full, (err, data) => { if (err) { res.writeHead(404); return res.end(); } res.writeHead(200, { "Content-Type": TYPES[path.extname(full)] || "application/octet-stream", "Cache-Control": "no-store" }); res.end(data); });
});
await new Promise(r => srv.listen(0, "127.0.0.1", r));
const origin = "http://127.0.0.1:" + srv.address().port, profile = fs.mkdtempSync(path.join(os.tmpdir(), "soak-"));
const child = spawn(findChrome(), ["--remote-debugging-port=0", "--user-data-dir=" + profile, "--no-first-run", "--headless=new", ...(process.platform === "darwin" ? ["--use-angle=metal"] : []), "--enable-gpu", "--ignore-gpu-blocklist", "--mute-audio",
  "--autoplay-policy=no-user-gesture-required", "--js-flags=--expose-gc", "--window-size=960,540", "about:blank"], { stdio: "ignore" });
guard(child, profile);
let done = false;
const end = async code => { if (done) return; done = true; child.kill(); srv.close(); await sleep(600); try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 300 }); } catch (e) { /* the system clears it */ } process.exit(code); };
for (const s of SIGNALS) process.on(s, () => end(130));

// what's alive on the GPU, counted from before the page's own scripts
const HOOK = `(() => {
  const S = window.__gpu = { buffers: 0, bytes: 0, most: 0, textures: 0, vaos: 0 }, size = new WeakMap(), get = HTMLCanvasElement.prototype.getContext, seen = new WeakSet();
  HTMLCanvasElement.prototype.getContext = function (type, a) { const gl = get.call(this, type, a); if (!gl || !/webgl/i.test(type) || seen.has(gl)) return gl; seen.add(gl);
    const o = {}; for (const n of ["createBuffer", "deleteBuffer", "bindBuffer", "bufferData", "createTexture", "deleteTexture"]) o[n] = gl[n].bind(gl);
    const at = {};
    gl.createBuffer = () => { const b = o.createBuffer(); if (b) { S.buffers++; size.set(b, 0); } return b; };
    gl.deleteBuffer = b => { if (b && size.has(b)) { S.buffers--; S.bytes -= size.get(b); size.delete(b); } o.deleteBuffer(b); };
    gl.bindBuffer = (t, b) => { at[t] = b; o.bindBuffer(t, b); };
    gl.bufferData = (t, d, u) => { const b = at[t], n = d == null ? 0 : typeof d === "number" ? d : d.byteLength; if (b && size.has(b)) { S.bytes += n - size.get(b); size.set(b, n); if (S.bytes > S.most) S.most = S.bytes; } o.bufferData(t, d, u); };
    gl.createTexture = () => { S.textures++; return o.createTexture(); }; gl.deleteTexture = t => { if (t) S.textures--; o.deleteTexture(t); };
    return gl; };
  window.__errs = []; addEventListener("error", e => { if (window.__errs.length < 20) window.__errs.push(String(e.message)); });
})();`;
// a round: everything a delver does in an evening. Every step runs a little of the game's clock and lets a frame be drawn
const ROUND = `async (n) => {
  const WY = window.WY, frame = () => new Promise(r => requestAnimationFrame(r)), D = () => WY.D;
  const back = () => WY.play(0);                       // (the save opened again, as a delver come back to: every menu closes)
  const until = async f => { for (let i = 0; i < 600 && !f(); i++) await frame(); };
  const run = async secs => { for (let t = 0; t < secs; t += 5) { if (WY.H.dead) { back(); await until(() => WY.W.kind === "town" && !WY.H.dead); WY.H.hp = WY.S.hpMax; } WY.H.hp = Math.max(WY.H.hp, WY.S.hpMax * 0.5); WY.sim(5); await frame(); } };
  const place = async (go, ok) => { go(); await until(ok); await frame(); await frame(); };
  const kinds = ["blade", "axe", "bow", "staff"], slots = ["weapon", "helm", "chest", "gloves", "boots", "ring", "charm"];
  const dress = i => { for (const s of slots) { const r = (n + i) % 5, it = WY.makeItem(s, (n * 3 + i) % 6, 20 + i, r, s === "weapon" ? kinds[(n + i) % 4] : null); D().gear[s] = r === 3 ? WY.makeSetPiece(it) || it : it; }
    // two looks in three with a mastery mantle, a weapon to go with it in one of those: they're moved with the body
    const k = ["smith", "wood", "fire", "mine", "summon", "weave"][n % 6], kind = { smith: "blade", wood: "bow", fire: "staff", mine: "axe", summon: "blade", weave: "staff" }[k]; D().gear.mantle = n % 3 ? { k: "mantle", m: k, n: "a mantle", a: [], p: 0, r: 4, lvl: 75, tier: 5 } : null;
    if (n % 3 === 1) { const w = WY.makeItem("weapon", 5, 75, 4, kind); w.m = k; D().gear.weapon = w; }
    if (WY.TWISTS) { D().twist = {}; Object.keys(WY.TWISTS).forEach((id, j) => { const t = (n + i + j) % 3; if (t) D().twist[id] = t; }); } WY.recalc(); };   // (each ability plain, one way, then the other)
  WY.AI.on = true;
  // the trades, in the open world
  await place(() => WY.town(), () => WY.W.kind === "town");
  for (const job of ["wood", "mine"]) { WY.AI.job = job; await run(240); } WY.AI.job = null;
  // a long walk across the regions, out and back, with gear changed on the way
  for (const [x, z] of [[1, 0.2], [-0.3, 1], [-1, -0.3], [0.4, -1]]) { WY.goto(x * 60, z * 60); WY.AI.walk = [x * 0.98, z * 0.98]; dress(Math.abs(x * 10) | 0); await run(90); } WY.AI.walk = null;
  // finds dropped where a full bag leaves them
  await place(() => WY.town(), () => WY.W.kind === "town");
  while (D().bag.length < 30) D().bag.push(WY.makeItem("ring", 1, 12, 1));
  for (let i = 0; i < 25; i++) { WY.goto(80 + i * 6, 40); WY.G.drops.push({ kind: "item", item: WY.makeItem("helm", 2, 20, 2), x: WY.H.x, z: WY.H.z, y: 0, t: 0 }); await run(2); }
  // the anvil and the Loom, with nowhere to put what's made
  WY.goto(-12, -2); D().bars = [99, 99, 99, 99, 99, 99]; D().coin = 90000; D().thread = 900; WY.openShop("smith");
  for (let i = 0; i < 12; i++) { WY.shopDo(i % 7); await frame(); }
  WY.openShop("loom"); for (let i = 0; i < 8; i++) { WY.shopDo(i % 3); await frame(); } back(); await until(() => WY.W.kind === "town");
  D().bag.length = 0;
  // three floors, a cave, a hall of the Hollow
  for (const f of [(n * 3) % 18, (n * 3 + 1) % 18, (n * 3 + 2) % 18]) { await place(() => WY.go(f), () => WY.W.kind !== "town" && WY.W.fi === f); dress(f); await run(80); }
  await place(() => WY.toWorld("wild", 0, WY.cavePlace(n % 5 + 1, 1 + n % 3)), () => WY.W.place); await run(60);
  await place(() => WY.toWorld("wild", 0, WY.hollowPlace(1 + n % 2)), () => WY.W.place && WY.W.place.type !== "cave"); await run(60);
  WY.celebrate(["mine", "smith", "wood", "fire", "summon"][n % 5]); await run(12);
  await place(() => WY.town(), () => WY.W.kind === "town"); D().bag.length = 0; await run(20);
  return WY.D.time;
}`;
// the look held for the whole soak, whatever else the machine is doing: a busy one would step down to the light look, and
// the soak would never see the full one's bodies, trees and houses
const HOLD = `(() => { const v = WY.E.gov, k = v.ladder.map(r => r.look || 0).lastIndexOf(${LOOK}); if (k < 0) throw new Error("no such look"); v.set(k); v.lock = true; if (WY.sky) WY.sky('live'); })(); `;   // (and the hours and the weather going by, as in play)
const LISTS = `(() => { const WY = window.WY, G = WY.G || {}, over = WY.over && WY.over(), b = WY.bodies ? WY.bodies() : {};
  const n = a => a ? (a.size == null ? a.length : a.size) : 0; let save = 0; try { for (let i = 0; i < localStorage.length; i++) save += localStorage.key(i).length + localStorage.getItem(localStorage.key(i)).length; } catch (e) { /* none */ }
  return { rung: WY.E.mode === "gl" ? "3D look " + (WY.E.rung.look || 0) + (WY.lush && WY.lush() ? " with grass, " + (WY.grass() ? WY.grass().list.length : 0) + " cells" : "") + (WY.strides && WY.strides.hero.go && WY.strides.hero.go.t >= 0 ? ", steps worked out" : "") : "2D", drops: n(G.drops), foes: n(G.foes), nodes: n(WY.W && WY.W.nodes), blocks: WY.W && WY.W.blocks ? n(WY.W.blocks.list) : 0, nums: n(G.nums), flying: n(G.shots) + n(G.rings) + n(G.traps) + (WY.MOTHS || []).filter(m => m.on).length, toasts: n(G.toasts), spent: over ? n(over.spent) : 0, stash: n(WY.D && WY.D.stash), bodies: b.bodies || 0, baked: (b.gl || 0) + (b.sprites || 0), save, time: WY.D ? Math.round(WY.D.time) : 0, errs: window.__errs.slice() }; })()`;
try {
  let port = 0; for (let i = 0; i < 600 && !port; i++) { try { port = +fs.readFileSync(path.join(profile, "DevToolsActivePort"), "utf8").split("\n")[0]; } catch (e) { /* not yet */ } await sleep(100); }
  const tab = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json(), c = await connect(tab.webSocketDebuggerUrl);
  for (const d of ["Page", "Runtime", "HeapProfiler", "Performance"]) await c.send(d + ".enable");
  await c.send("Emulation.setDeviceMetricsOverride", { width: 960, height: 540, deviceScaleFactor: 1, mobile: false });
  await c.send("Page.addScriptToEvaluateOnNewDocument", { source: HOOK });
  const ev = async e => { const r = await c.send("Runtime.evaluate", { expression: e, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(String((r.exceptionDetails.exception && r.exceptionDetails.exception.description) || r.exceptionDetails.text)); return r.result.value; };
  await c.send("Page.navigate", { url: origin + "/games/wyrd/index.html#test" + (REAL && AT === "play" ? "&demo" : "") });
  for (let i = 0; ; i++) { await sleep(300); let ok = false; try { ok = await ev("!!(window.WY && WY.E.ready && WY.W)"); } catch (e) { /* loading */ } if (ok) break; if (i > 200) throw new Error("the game didn't start"); }
  const rows = [];
  const look = async label => {
    for (let i = 0; i < 3; i++) { await c.send("HeapProfiler.collectGarbage"); await sleep(120); }
    const h = await c.send("Runtime.getHeapUsage"), m = Object.fromEntries((await c.send("Performance.getMetrics")).metrics.map(x => [x.name, x.value])), g = await ev("window.__gpu"), l = await ev(LISTS);
    const r = { label, heap: h.usedSize / 1048576, backing: (h.backingStorageSize || 0) / 1048576, gpu: g.bytes / 1048576, most: g.most / 1048576, buffers: g.buffers, loose: 0, textures: g.textures, elements: m.Nodes, listeners: m.JSEventListeners, ...l }; r.loose = r.buffers - (FLAT ? 0 : r.baked); rows.push(r);   // (loose: buffers that aren't a kept body's pose; those come and go with who's about)
    console.log(`${String(label).padEnd(9)} ${r.rung}  heap ${r.heap.toFixed(1).padStart(6)} + ${r.backing.toFixed(1).padStart(5)} MB  gpu ${r.gpu.toFixed(1).padStart(5)} MB (most ${r.most.toFixed(0)}) in ${r.buffers} buffers, ${r.textures} textures  page ${r.elements} / ${r.listeners}  ` +
      `drops ${r.drops} foes ${r.foes} nodes ${r.nodes} blocks ${r.blocks} spent ${r.spent} bodies ${r.bodies} (${r.baked}) stash ${r.stash} save ${(r.save / 1024).toFixed(1)} KB  played ${(r.time / 60).toFixed(0)} min` + (r.errs.length ? "  ERRORS " + r.errs.slice(0, 2).join(" | ") : ""));
    return r; };
  if (REAL) {
    // left on its own by the clock: ten looks over the while, each with how busy the page's thread was since the last.
    // --rest: the menu as it is once nobody's touched it for a good while (it should be doing next to nothing)
    if (AT === "pause") await ev("WY.begin(); WY.menu.show('pause'); 1");
    if (AT === "walk") await ev("WY.begin(); WY.menu.hide(); WY.level(30); " + HOLD + "WY.goto(150, 0); WY.AI.on = true; WY.AI.walk = [0, 1]; setInterval(() => { const H = WY.H, r = Math.hypot(H.x, H.z) || 1, R = 150 + 60 * Math.sin(performance.now() / 90000), k = Math.max(-0.6, Math.min(0.6, (R - r) / 20)); let x = -H.z / r + H.x / r * k, z = H.x / r + H.z / r * k; const l = Math.hypot(x, z); WY.AI.walk = [x / l, z / l]; WY.H.hp = WY.S.hpMax; if (WY.H.dead) WY.play(0); const d = window.__at ? Math.hypot(H.x - __at[0], H.z - __at[1]) : 9; window.__went = (window.__went || 0) + (d < 9 ? d : 0); window.__held = d < 0.5 ? (window.__held || 0) + 1 : 0; if (window.__held > 3) { const g = Math.atan2(H.z, H.x) + 0.08; WY.goto(Math.cos(g) * R, Math.sin(g) * R); window.__held = 0; } window.__at = [H.x, H.z]; }, 500); 1");
    if (args.includes("--rest")) await ev("WY.idle ? WY.idle(700) : 0");
    const cpu = async () => (await c.send("Performance.getMetrics")).metrics.find(m => m.name === "TaskDuration").value, N = Math.max(4, Math.min(10, Math.round(REAL * 4))), every = REAL * 60000 / N;
    await sleep(3000); await look("start"); let c0 = await cpu(), at = Date.now();
    for (let k = 1; k <= N; k++) { await sleep(every); const c1 = await cpu(), now = Date.now(), busy = 100 * (c1 - c0) / ((now - at) / 1000); const r = await look((k * every / 60000).toFixed(1) + " min"); r.busy = busy; console.log(`          the page's thread busy ${busy.toFixed(1)}% of the time${AT === "walk" ? ", " + Math.round(await ev("window.__went")) + " m walked" : ""}`); c0 = await cpu(); at = Date.now(); }
  } else {
    await ev("WY.begin(); WY.level(30); " + (FLAT ? "WY.E.force = 'flat'; WY.E.renderer(false); " : HOLD) + "WY.D.time = 0; window.__round = " + ROUND + "; 1");
    for (let n = 0; n < ROUNDS; n++) { await ev(`window.__round(${n})`); await look("round " + (n + 1)); }
  }
  // the second half against the first: medians, so one round's odd moment isn't a trend. (In 2D each foe about has its
  // pictures, a canvas each: they come and go with who's met, some hundreds either way.)
  const med = a => { const s = a.slice().sort((x, y) => x - y); return s[s.length >> 1]; }, w = rows.slice(Math.min(3, rows.length >> 2)), half = w.length >> 1, grew = [];
  const LIMIT = { heap: 1.5, backing: 2, gpu: 1.5, loose: rows.some(r => / [1-9]\d* cells/.test(r.rung)) ? 16 : 6, textures: 1, elements: FLAT ? 400 : 60, listeners: 4, drops: 12, foes: 40, nodes: 40, blocks: 40, bodies: 6, stash: 4, save: 2048 };
  for (const k of Object.keys(LIMIT)) { const a = med(w.slice(0, half).map(r => r[k])), b = med(w.slice(half).map(r => r[k])), up = b - a; if (up > LIMIT[k]) grew.push(`${k} ${a.toFixed(1)} to ${b.toFixed(1)}`); }
  const errs = rows[rows.length - 1].errs;
  console.log(grew.length ? "still growing: " + grew.join(", ") : "nothing grows from the first half to the second"); if (errs.length) console.log("errors: " + errs.join(" | "));
  if (JSON_OUT) fs.writeFileSync(JSON_OUT, JSON.stringify({ root: ROOT, at: new Date().toISOString(), rows, grew }, null, 1));
  await end(grew.length || errs.length ? 1 : 0);
} catch (e) { console.error(e.stack || String(e)); await end(2); }
