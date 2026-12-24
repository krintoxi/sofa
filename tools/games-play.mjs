#!/usr/bin/env node
/* The play check: every page game played the ways a box's players play it, looking for what breaks.

     node tools/games-play.mjs                                  # every game, at a TV's size and a phone's
     node tools/games-play.mjs --games pair-up,sky-hop --sizes tv,phone,upright,tablet --secs 8 --out /tmp/play

   It serves the games from this checkout and starts a Chrome of its own (headless, its own profile, closed at the
   end). Each game, at each size, from a fresh page:
     tv       960 x 540 at twice (a 1080p TV): the keys for a while, pressed at random; then the phone controllers of
              Box 1.1.108 (pads called "Sofa phone controller N", as the box's own makes them), one, then three more
              joining while one holds a button; the second taken away mid-press and brought back, which has to be the
              same player again and hold nothing; Start, twice
     phone    844 x 390 at three times with a touch screen (a phone on its side), and upright and tablet: the game's
              own touch controls and taps, pressed and swiped at random
   The game is brought into play first (its #test hooks: a race started, a board dealt). What it kept is read the way
   the Games page reads it (games/shelf.js), then again after the page is opened afresh.

   Out: a line a game and size (errors, frames a second, players, the save before and after), a picture at each step
   in --out, and report.json there. It exits 1 when a game said an error. Frames a second here are this computer's,
   and only when it is quiet: never a Pi's (tools/games-bench.mjs stands in for one).

   A game left running (a TV nobody turned off), for as many minutes as asked:

     node tools/games-play.mjs --games gloamwell --mins 60                          # played at random for an hour
     node tools/games-play.mjs --mins 5 --as demo,title,pause,hidden                # every game, each way, 5 minutes each

     play     in play, keys and two controllers pressed at random (what's kept on the box grows here, if it does)
     demo     it plays itself (#demo; a key is pressed first, so there is sound)
     title    its title screen, left alone
     pause    in play, then Start, then left alone
     hidden   in play, then another page in front of it: its loop stops, and its sound has to as well; then back to
              it: both go on
   Some forty times a run the garbage is collected and what's left is read: script memory, page nodes, listeners, sound
   nodes, WebGL buffers and textures not given back and their bytes, bytes kept in localStorage, the memory of Chrome's page and
   GPU processes, and how much of a processor core the page used. The first fifth (two minutes at least, of a run of
   eight or more) is left out: a game is still being compiled and filling its pools. Something "grows" when its lowest
   reading in the last third is above its highest in the first third and the line through all of them adds more in an
   hour than GROWS allows below (a process's memory only in a run of eight minutes or more: it settles slowly). It exits 1 when something grows, a hidden page's sound runs on, or a page doesn't come
   back. A run says what happened in its own minutes, not in weeks.

   Needs node and Chrome, as the benches do. */
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawn, execFileSync } from "node:child_process";
import { guard, SIGNALS } from "./browser-guard.mjs";

const args = process.argv.slice(2);
if (args.includes("--help") || args.includes("-h")) { const me = fs.readFileSync(new URL(import.meta.url), "utf8"); console.log(me.slice(me.indexOf("/*") + 3, me.indexOf("*/")).replace(/^ {3}/gm, "")); process.exit(0); }
const opt = (n, d) => { const i = args.indexOf("--" + n); return i < 0 ? d : args[i + 1]; };
const ROOT = path.resolve(opt("root", "deploy/sofa-box"));
const OUT = path.resolve(opt("out", path.join(os.tmpdir(), "games-play")));
const GAMES = opt("games", JSON.parse(fs.readFileSync(path.join(ROOT, "games/games.json"))).games.map(g => g.id).join(",")).split(",");
const SIZES = opt("sizes", "tv,phone").split(",");
const SECS = +opt("secs", 12), MINS = +opt("mins", 0), AS = opt("as", "play").split(",");
fs.mkdirSync(OUT, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms));

function connect(ws) {
  return new Promise((ok, bad) => {
    const s = new WebSocket(ws); let id = 0; const wait = new Map(), on = [];
    s.onopen = () => ok({ send(m, p) { return new Promise((r, j) => { const i = ++id; wait.set(i, { r, j, m }); s.send(JSON.stringify({ id: i, method: m, params: p || {} })); }); }, on(cb) { on.push(cb); }, close() { s.close(); } });
    s.onerror = e => bad(new Error("ws"));
    s.onmessage = m => { const d = JSON.parse(m.data); if (d.id && wait.has(d.id)) { const w = wait.get(d.id); wait.delete(d.id); d.error ? w.j(new Error(w.m + JSON.stringify(d.error))) : w.r(d.result); } else for (const cb of on) cb(d); };
  });
}
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const net = [];
let only = null, left = 0;                           // (a long run's game: a random press on a link out of it, to the box's games check, goes nowhere)
const srv = http.createServer((req, res) => {
  if (req.url === "/favicon.ico") { res.writeHead(204); return res.end(); }
  if (only && req.headers["sec-fetch-dest"] === "document" && !req.url.startsWith("/games/" + only + "/")) { left++; res.writeHead(204); return res.end(); }
  let p = decodeURIComponent(req.url.split(/[?#]/)[0]); if (p.endsWith("/")) p += "index.html";
  const full = path.join(ROOT, path.normalize(p));
  fs.readFile(full, (err, data) => { if (err) { net.push("404 " + req.url); res.writeHead(404); return res.end(); } res.writeHead(200, { "Content-Type": TYPES[path.extname(full)] || "application/octet-stream", "Cache-Control": "no-store" }); res.end(data); });
});
await new Promise(r => srv.listen(0, "127.0.0.1", r));
const origin = "http://127.0.0.1:" + srv.address().port;
const profile = fs.mkdtempSync(path.join(os.tmpdir(), "play-"));
function findChrome() {
  const env = process.env.CHROME; if (env && fs.existsSync(env)) return env;
  for (const f of ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium"]) if (fs.existsSync(f)) return f;
  for (const dir of (process.env.PATH || "").split(path.delimiter)) for (const n of ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"]) { const f = path.join(dir, n); if (fs.existsSync(f)) return f; }
  throw new Error("no Chrome found: set CHROME to its program");
}
// (whatever ends it, Chrome and its profile go too)
let child = null;
function stop() { try { if (child) child.kill("SIGKILL"); } catch (e) { /* gone */ } for (let i = 0; i < 20; i++) { try { fs.rmSync(profile, { recursive: true, force: true }); break; } catch (e) { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 100); } } }
process.on("exit", stop);
for (const sig of SIGNALS) process.on(sig, () => process.exit(130));
child = spawn(findChrome(), ["--remote-debugging-port=0", "--user-data-dir=" + profile, "--no-first-run", "--headless=new", "--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", "--mute-audio", "--autoplay-policy=no-user-gesture-required", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--window-size=960,540", "about:blank"], { stdio: "ignore", env: Object.assign({}, process.env, { MAC_CHROMIUM_TMPDIR: profile }) });   // (Chrome's own leavings go in the profile, which is removed)
guard(child, profile);
let port = 0; for (let i = 0; i < 600 && !port; i++) { try { port = +fs.readFileSync(path.join(profile, "DevToolsActivePort"), "utf8").split("\n")[0]; } catch (e) {} await sleep(100); }

// the virtual gamepad, put into every page before its scripts
const HOOK = `(() => {
  const mk = i => { const B = []; for (let k = 0; k < 17; k++) B.push({ pressed: false, touched: false, value: 0 });
    return { id: "Sofa phone controller " + (i + 1) + " (STANDARD GAMEPAD Vendor: 045e Product: 028e)", index: i, connected: false, mapping: "standard", timestamp: 0, buttons: B, axes: [0, 0, 0, 0], vibrationActuator: { type: "dual-rumble", playEffect: () => Promise.resolve("complete"), reset: () => Promise.resolve("complete") } }; };
  const pads = [mk(0), mk(1), mk(2), mk(3)];
  navigator.getGamepads = () => pads.map(p => p.connected ? p : null);
  const ev = (t, p) => { try { const e = new Event(t); e.gamepad = p; dispatchEvent(e); } catch (x) {} };
  window.__vp = { pads, plug(i = 0) { pads[i].connected = true; ev("gamepadconnected", pads[i]); }, unplug(i) { pads[i].connected = false; ev("gamepaddisconnected", pads[i]); },
    set(i, v, n = 0) { const B = pads[n].buttons; B[i].pressed = !!v; B[i].value = v ? 1 : 0; pads[n].timestamp = performance.now(); }, axis(i, v, n = 0) { pads[n].axes[i] = v; pads[n].timestamp = performance.now(); } };
  window.__frames = 0; const tick = () => { window.__frames++; requestAnimationFrame(tick); }; requestAnimationFrame(tick);
  window.__errs = []; addEventListener("error", e => window.__errs.push(String(e.message)));
  // the sound contexts a page makes, and (for a long run) its WebGL buffers and textures not given back, with their bytes
  window.__acs = []; const AC = window.AudioContext; if (AC) window.AudioContext = class extends AC { constructor(...a) { super(...a); window.__acs.push(this); } };
  const gl = window.__gl = { buffers: 0, textures: 0, bytes: 0 };
  for (const C of LONG ? [window.WebGLRenderingContext, window.WebGL2RenderingContext] : []) {
    if (!C) continue; const P = C.prototype, size = (o, n) => { if (o) { gl.bytes += n - (o.__n || 0); o.__n = n; } };
    const wrap = (name, fn) => { const was = P[name]; P[name] = function (...a) { const r = was.apply(this, a); fn(this, a, r); return r; }; };
    wrap("createBuffer", () => gl.buffers++); wrap("createTexture", () => gl.textures++);
    wrap("deleteBuffer", (g, a) => { if (a[0] && !a[0].__gone) { gl.buffers--; size(a[0], 0); a[0].__gone = true; } });
    wrap("deleteTexture", (g, a) => { if (a[0] && !a[0].__gone) { gl.textures--; size(a[0], 0); a[0].__gone = true; } });
    let bound = {}, tex = null;
    wrap("bindBuffer", (g, a) => { bound[a[0]] = a[1]; }); wrap("bindTexture", (g, a) => { tex = a[1]; });
    wrap("bufferData", (g, a) => size(bound[a[0]], typeof a[1] === "number" ? a[1] : a[1] ? a[1].byteLength : 0));
    wrap("texImage2D", (g, a) => { if (a[1] === 0) size(tex, a.length > 6 ? a[3] * a[4] * 4 : a[5] ? (a[5].width || 0) * (a[5].height || 0) * 4 : 0); });
  }
})();`.replace("LONG", String(MINS > 0));

const ENTER = {
  tidewing: `TW.startRace(0); if (TW.go) TW.go();`, ironmaw: `IM.startLevel(0, false);`, wyrd: `WY.begin();`, halogen: `HG.startRace(0); HG.go();`,
  "cinder-knight": `CK.newJourney(0);`, "cosmic-cascade": `CC.startGame({ kind: 'endless' });`, "neon-brawler": `NB.start(0, [0]);`, "shadow-heist": `SH.startHeist(0);`,
  "rune-tactics": `RT.SAVE.camp = RT.newCamp(); RT.campBattle(0);`, "micro-drifters": `MD.startRace({ kind: 'quick', track: 'neon', laps: 3, tier: 1 });`, "void-drifter": `VD.start('vagrant', [{ pad: 0 }]);`, gloamwell: `GW.newGame(0);`,
  "pair-up": `PU.menu.hide(); PU.startGame({ kind: 'ladder', board: 1 });`, "sky-hop": `HOP.menu.hide(); HOP.newRun(7);`, "neon-dodge": `ND.menu.hide(); ND.newRun(7);`
};
// a game's page, fresh, at a size, with the hands that work it
async function open(game, size) {
  const tab = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json();
  const c = await connect(tab.webSocketDebuggerUrl); const errors = [];
  c.on(d => {
    if (d.method === "Runtime.exceptionThrown") errors.push(String((d.params.exceptionDetails.exception && d.params.exceptionDetails.exception.description) || d.params.exceptionDetails.text).split("\n").slice(0, 3).join(" | ").slice(0, 300));
    if (d.method === "Runtime.consoleAPICalled" && (d.params.type === "error" || d.params.type === "warning")) errors.push(d.params.type + ": " + d.params.args.map(a => a.value || a.description).join(" ").slice(0, 300));
    if (d.method === "Log.entryAdded" && d.params.entry.level === "error") errors.push("log: " + d.params.entry.text.slice(0, 200) + " " + (d.params.entry.url || ""));
  });
  await c.send("Page.enable"); await c.send("Runtime.enable"); await c.send("Log.enable");
  const phone = size !== "tv";
  const DIMS = { phone: [844, 390, 3, "landscapePrimary", 90], upright: [390, 844, 3, "portraitPrimary", 0], tablet: [1024, 768, 2, "landscapePrimary", 90] }[size];
  await c.send("Emulation.setDeviceMetricsOverride", phone ? { width: DIMS[0], height: DIMS[1], deviceScaleFactor: DIMS[2], mobile: true, screenOrientation: { type: DIMS[3], angle: DIMS[4] } } : { width: 960, height: 540, deviceScaleFactor: 2, mobile: false });
  const VW = phone ? DIMS[0] : 960, VH = phone ? DIMS[1] : 540;
  if (phone) { await c.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 }); await c.send("Emulation.setUserAgentOverride", { userAgent: "Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Mobile Safari/537.36", platform: "Linux armv8l" }); }
  await c.send("Page.addScriptToEvaluateOnNewDocument", { source: HOOK });
  await c.send("Storage.clearDataForOrigin", { origin, storageTypes: "all" });
  const ev = async e => { const r = await c.send("Runtime.evaluate", { expression: e, returnByValue: true, awaitPromise: true }); return r.exceptionDetails ? "EXC " + (r.exceptionDetails.exception && r.exceptionDetails.exception.description || r.exceptionDetails.text) : r.result.value; };
  const shot = async name => { try { const s = await c.send("Page.captureScreenshot", { format: "jpeg", quality: 60 }); fs.writeFileSync(path.join(OUT, `${game}-${size}-${name}.jpg`), Buffer.from(s.data, "base64")); } catch (e) {} };
  const key = async (k, hold = 90) => {
    const codes = { Enter: [13, "Enter"], " ": [32, "Space"], ArrowUp: [38, "ArrowUp"], ArrowDown: [40, "ArrowDown"], ArrowLeft: [37, "ArrowLeft"], ArrowRight: [39, "ArrowRight"], z: [90, "KeyZ"], x: [88, "KeyX"], c: [67, "KeyC"], w: [87, "KeyW"], a: [65, "KeyA"], s: [83, "KeyS"], d: [68, "KeyD"], Shift: [16, "ShiftLeft"], e: [69, "KeyE"], q: [81, "KeyQ"], f: [70, "KeyF"] };
    const [code, cd] = codes[k] || [0, k];
    await c.send("Input.dispatchKeyEvent", { type: "keyDown", key: k, code: cd, windowsVirtualKeyCode: code, text: k.length === 1 ? k : k === "Enter" ? "\r" : undefined });
    await sleep(hold);
    await c.send("Input.dispatchKeyEvent", { type: "keyUp", key: k, code: cd, windowsVirtualKeyCode: code });
  };
  const btn = async (i, hold = 90) => { await ev(`__vp.set(${i}, 1)`); await sleep(hold); await ev(`__vp.set(${i}, 0)`); await sleep(40); };
  const touch = async (x, y, hold = 90, dx = 0, dy = 0) => {
    await c.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x, y, id: 1 }] });
    for (let k = 1; k <= 4 && (dx || dy); k++) { await sleep(hold / 4); await c.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: x + dx * k / 4, y: y + dy * k / 4, id: 1 }] }); }
    if (!(dx || dy)) await sleep(hold);
    await c.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
  };
  const fps = async ms => { const a = await ev("__frames"); await sleep(ms); const b = await ev("__frames"); return Math.round((b - a) * 1000 / ms); };
  const go = async hash => {
    await c.send("Page.navigate", { url: `${origin}/games/${game}/${hash}` });
    await sleep(4000);
    for (let i = 0; i < 40; i++) { if (await ev("document.readyState === 'complete' && (!window.SofaStats || SofaStats.ready !== false)")) break; await sleep(500); }
    await sleep(800);
  };
  const enter = async () => {
    let r; if (ENTER[game]) { r = await ev(ENTER[game]); await sleep(2500); }
    else for (let i = 0; i < 3; i++) { await key("Enter"); await sleep(400); }
    return r;
  };
  const close = async () => { try { await fetch(`http://127.0.0.1:${port}/json/close/${tab.id}`); } catch (e) {} c.close(); };
  return { c, tab, errors, phone, VW, VH, ev, shot, key, btn, touch, fps, go, enter, close };
}
const rnd = n => Math.floor(Math.random() * n);
const KEYS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "z", "x", "c", "w", "a", "s", "d", "Shift", "e", "f", " "], PADB = [0, 1, 2, 3, 4, 5, 6, 7, 12, 13, 14, 15];
const report = [];
for (const game of MINS ? [] : GAMES) for (const size of SIZES) {
  const { errors, phone, VW, VH, ev, shot, key, btn, touch, fps, go, enter, close, c } = await open(game, size);
  const row = { game, size, errors, fps: {}, notes: [] };
  try {
    await go("#test");
    await shot("0-title");
    row.enter = await enter();
    await shot("1-in-play");
    if (!phone) {
      let end = Date.now() + SECS * 1000;
      while (Date.now() < end) await key(KEYS[rnd(KEYS.length)], 60 + rnd(300));
      row.fps.keys = await fps(1500);
      await shot("2-keys");
      // pads: one, then three more joining while one holds a button
      await ev("__vp.plug(0)"); await sleep(400);
      end = Date.now() + SECS * 1000; let joined = 1;
      while (Date.now() < end) {
        const n = rnd(joined), r = Math.random();
        if (joined < 4 && Math.random() < 0.08) { await ev(`__vp.set(0, 1, 0); __vp.plug(${joined})`); joined++; await sleep(200); await ev("__vp.set(0, 0, 0)"); }
        if (r < 0.55) { const b = PADB[rnd(PADB.length)]; await ev(`__vp.set(${b}, 1, ${n})`); await sleep(60 + rnd(250)); await ev(`__vp.set(${b}, 0, ${n})`); }
        else { await ev(`__vp.axis(0, ${(Math.random() * 2 - 1).toFixed(2)}, ${n}); __vp.axis(1, ${(Math.random() * 2 - 1).toFixed(2)}, ${n}); __vp.axis(2, ${(Math.random() * 2 - 1).toFixed(2)}, ${n})`); await sleep(150 + rnd(350)); }
      }
      for (let n = 0; n < 4; n++) await ev(`__vp.axis(0,0,${n}); __vp.axis(1,0,${n}); __vp.axis(2,0,${n})`);
      row.fps.pads = await fps(1500);
      // the second goes away with a trigger and the stick held, and comes back: the same player, holding nothing
      const second = () => ev("(() => { const q = SofaPad.players().find(q => q.pad === __vp.pads[1]); return JSON.stringify(q ? { n: q.n, holds: Object.keys(q.prev).filter(b => q.prev[b]) } : null); })()").then(JSON.parse);
      for (; joined < 4; joined++) { await ev(`__vp.plug(${joined})`); await sleep(150); }
      const before = await second();
      await ev("__vp.set(7, 1, 1); __vp.axis(0, 1, 1)"); await sleep(200);
      await ev("__vp.unplug(1)"); await sleep(1200); const away = await second();
      await ev("__vp.set(7, 0, 1); __vp.axis(0, 0, 1); __vp.plug(1)"); await sleep(400);
      const after = await second(); row.replug = { before, away, after };
      if (!before || away || !after || after.n !== before.n || after.holds.length) row.notes.push("pads: the second went away as " + JSON.stringify(before) + " and came back as " + JSON.stringify(after) + (away ? " (never seen to go)" : ""));
      row.players = await ev("JSON.stringify(SofaPad.players().map(p => p.n + ':' + (p.kind ? p.kind() : '') + ':' + (p.label ? p.label('a') : '')))");
      await shot("3-pads");
      await btn(9); await sleep(600); await shot("4-pause"); await btn(9); await sleep(300);
    } else {
      row.touchOn = await ev("window.SofaPad && SofaPad.touch ? SofaPad.touch.on : null");
      if (game === "pair-up") {                       // (its cards tapped pair by pair: a board played to its end)
        const at = await ev(`(() => { const r = document.getElementById('c').getBoundingClientRect(), m = {}; PU.GAME.cards.forEach(c => (m[c.f] = m[c.f] || []).push([r.left + c.hx * r.width / 480, r.top + c.hy * r.height / 270])); return Object.values(m); })()`);
        for (const pr of at) { for (const [x, y] of pr) { await touch(x, y, 60); await sleep(250); } await sleep(1100); }
        row.played = await ev("PU.GAME.pairs + ' of ' + PU.GAME.cards.length / 2 + ' pairs'");
      }
      const end = Date.now() + SECS * 1.5 * 1000;
      while (Date.now() < end) {
        const r = Math.random();
        if (r < 0.3) await touch(VW * 0.15 + rnd(80), VH * 0.7 + rnd(60), 300 + rnd(400), (Math.random() * 2 - 1) * 80, (Math.random() * 2 - 1) * 80);
        else if (r < 0.65) await touch(VW * 0.8 + rnd(Math.round(VW * 0.15)), VH * 0.55 + rnd(Math.round(VH * 0.4)), 80 + rnd(200));
        else await touch(rnd(VW), rnd(VH), 80);
        await sleep(80);
      }
      row.fps.touch = await fps(1500);
      await shot("2-touch");
    }
    // saves: what the game kept, read by the shelf; reload and read again
    const SHELF = `(async () => { if (!window.SofaShelf) await new Promise(r => { const s = document.createElement('script'); s.src = '../shelf.js'; s.onload = r; s.onerror = r; document.head.appendChild(s); }); return JSON.stringify({ keys: Object.keys(localStorage).map(k => k + ':' + localStorage.getItem(k).length), where: window.SofaShelf ? SofaShelf.where(${JSON.stringify(game)}, k => localStorage.getItem(k)) : 'no shelf' }); })()`;
    row.save1 = await ev(SHELF);
    await c.send("Page.navigate", { url: `${origin}/games/${game}/` }); await sleep(4000);
    row.save2 = await ev(SHELF);
    row.errs = await ev("JSON.stringify(window.__errs)");
    await shot("5-reloaded");
  } catch (e) { row.notes.push("driver: " + e.message); }
  report.push(row);
  console.log(JSON.stringify(row));
  await close();
}

// ---------------------------------------------------------------- a game left running, for MINS minutes, each way of AS
// what grows by more than this in an hour is said to grow (a page's script memory and a process's in MB, the rest counted)
const GROWS = { heapMB: 6, pageMB: 60, gpuMB: 60, nodes: 200, listeners: 20, sounds: 60, glBuffers: 40, glTextures: 20, glMB: 8, keptKB: 40 };
const browser = MINS ? await connect((await (await fetch(`http://127.0.0.1:${port}/json/version`)).json()).webSocketDebuggerUrl) : null;
const rss = pid => { try { return +execFileSync("ps", ["-o", "rss=", "-p", String(pid)], { encoding: "utf8" }) / 1024; } catch (e) { return 0; } };
const median = a => a.slice().sort((x, y) => x - y)[a.length >> 1];
async function longRun(game, as) {
  const P = await open(game, "tv"), { c, ev, key } = P, row = { game, as, mins: MINS, errors: P.errors, notes: [], samples: [] };
  let cover = null; only = game; left = 0;
  try {
    await c.send("Performance.enable"); await c.send("HeapProfiler.enable");
    await P.go(as === "demo" ? "#demo" : "#test"); await key("ArrowLeft");   // (a key: the sound may start)
    if (as === "play" || as === "pause" || as === "hidden") await P.enter();
    if (as === "play") await ev("__vp.plug(0); __vp.plug(1)");
    if (as === "pause") { await ev("__vp.plug(0)"); await sleep(400); await P.btn(9); await sleep(800); }
    if (as === "hidden") { await key("ArrowLeft"); await sleep(3000); if (!(await ev("__acs.some(a => a.state === 'running')"))) row.notes.push("driver: no sound to go quiet"); cover = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json(); await sleep(1500); if (!(await ev("document.hidden"))) row.notes.push("driver: the page isn't hidden"); }
    const pid = await ev("0").then(async () => { const all = (await browser.send("SystemInfo.getProcessInfo")).processInfo; return { all: all.filter(q => q.type === "renderer").map(q => q.id), gpu: (all.find(q => /gpu/i.test(q.type)) || {}).id }; });
    const t0 = Date.now(), every = Math.max(4000, MINS * 60000 / 40), skip = MINS >= 8 ? Math.max(120000, MINS * 12000) : MINS * 12000;
    let next = t0, cpuAt = null;
    while (Date.now() - t0 < MINS * 60000) {
      if (Date.now() >= next) {
        next += every;
        await c.send("HeapProfiler.collectGarbage"); await c.send("HeapProfiler.collectGarbage");
        const m = Object.fromEntries((await c.send("Performance.getMetrics")).metrics.map(x => [x.name, x.value]));
        const g = JSON.parse(await ev("JSON.stringify({ gl: __gl, ac: __acs.map(a => a.state), at: __acs.map(a => a.currentTime), kept: Object.keys(localStorage).reduce((n, k) => n + k.length + localStorage.getItem(k).length, 0), frames: __frames })"));
        // (the page's process: the one of Chrome's with the most memory; the cover page and the spare are small)
        const mem = pid.all.map(rss);
        const now = Date.now(), cpu = m.ProcessTime;
        row.samples.push({ min: +((now - t0) / 60000).toFixed(2), warm: now - t0 < skip, heapMB: +(m.JSHeapUsedSize / 1048576).toFixed(2), pageMB: Math.round(Math.max(...mem)), gpuMB: Math.round(rss(pid.gpu)), nodes: m.Nodes, listeners: m.JSEventListeners, sounds: m.AudioHandlers,
          glBuffers: g.gl.buffers, glTextures: g.gl.textures, glMB: +(g.gl.bytes / 1048576).toFixed(2), keptKB: +(g.kept / 1024).toFixed(1), sound: g.ac.join(","), soundAt: g.at[0] || 0, frames: g.frames,
          core: cpuAt ? Math.round((cpu - cpuAt[0]) * 100 / ((now - cpuAt[1]) / 1000)) : null });
        cpuAt = [cpu, now];
      }
      if (as === "play") {
        const r = Math.random(), n = rnd(2);
        if (r < 0.45) await key(r < 0.03 ? "Enter" : KEYS[rnd(KEYS.length)], 60 + rnd(250));
        else if (r < 0.75) { const b = r < 0.47 ? 9 : PADB[rnd(PADB.length)]; await ev(`__vp.set(${b}, 1, ${n})`); await sleep(60 + rnd(250)); await ev(`__vp.set(${b}, 0, ${n})`); }
        else { await ev(`__vp.axis(0, ${(Math.random() * 2 - 1).toFixed(2)}, ${n}); __vp.axis(1, ${(Math.random() * 2 - 1).toFixed(2)}, ${n})`); await sleep(100 + rnd(300)); }
      } else await sleep(500);
    }
    let back = null;
    if (cover) {                                      // and back to it: it draws and sounds again
      await fetch(`http://127.0.0.1:${port}/json/close/${cover.id}`); cover = null; await fetch(`http://127.0.0.1:${port}/json/activate/${P.tab.id}`); await sleep(1500);
      const look = () => ev("JSON.stringify([__frames, __acs.map(a => a.currentTime)[0] || 0, __acs.length])").then(JSON.parse), a = await look(); await sleep(1500); const b = await look();
      back = { frames: b[0] - a[0], sound: +(b[1] - a[1]).toFixed(1) };
      if (back.frames < 5) row.notes.push("back in front, it doesn't draw"); if (b[2] && back.sound < 0.5) row.notes.push("back in front, its sound stays off");
    }
    { const s = await c.send("Page.captureScreenshot", { format: "jpeg", quality: 60 }); fs.writeFileSync(path.join(OUT, `${game}-long-${as}.jpg`), Buffer.from(s.data, "base64")); }
    // what grew: the line through the readings after the start, and the last third against the first
    const S = row.samples.filter(x => !x.warm), third = Math.max(1, Math.floor(S.length / 3)); row.grows = []; row.ends = {};
    for (const k in GROWS) {
      const y = S.map(x => x[k]), x = S.map(q => q.min / 60), mx = x.reduce((a, b) => a + b, 0) / x.length, my = y.reduce((a, b) => a + b, 0) / y.length;
      const slope = x.reduce((a, b, i) => a + (b - mx) * (y[i] - my), 0) / (x.reduce((a, b) => a + (b - mx) ** 2, 0) || 1);
      row.ends[k] = [median(y.slice(0, third)), median(y.slice(-third)), +slope.toFixed(1)];
      if (slope > GROWS[k] && !(MINS < 8 && /^(page|gpu)MB$/.test(k)) && Math.min(...y.slice(-third)) > Math.max(...y.slice(0, third))) row.grows.push(k);
    }
    row.stayed = left; if (!(await ev(`location.pathname.startsWith("/games/${game}/")`))) row.notes.push("driver: it left the game");
    row.core = median(S.map(q => q.core)); row.sound = S[S.length - 1].sound;
    if (as === "hidden") { const a = S[0], b = S[S.length - 1]; if (b.soundAt - a.soundAt > 1) row.notes.push("hidden, and its sound runs on (" + Math.round(b.soundAt - a.soundAt) + " s of it)"); if (b.frames - a.frames > 5) row.notes.push("driver: hidden, but it draws"); }
  } catch (e) { row.notes.push("driver: " + e.message); }
  if (cover) try { await fetch(`http://127.0.0.1:${port}/json/close/${cover.id}`); } catch (e) {}
  await P.close();
  return row;
}
for (const game of MINS ? GAMES : []) for (const as of AS) {
  const r = await longRun(game, as); report.push(r);
  const e = r.ends || {}, two = (k, u) => e[k] ? `${k} ${e[k][0]} to ${e[k][1]}${u || ""}` : "";
  console.log(`${game}, ${as}, ${MINS} min: ` + Object.keys(GROWS).map(k => two(k)).filter(Boolean).join(", ") + `; ${r.core}% of a core, sound ${r.sound || "none"}` + (r.grows && r.grows.length ? "; GROWS: " + r.grows.map(k => k + " (" + e[k][2] + " an hour)").join(", ") : "") + (r.notes.length ? "; " + r.notes.join("; ") : "") + (r.errors.length ? "; errors: " + r.errors.slice(0, 3).join(" / ") : ""));
}
fs.writeFileSync(path.join(OUT, "report.json"), JSON.stringify({ report, net }, null, 1));
if (net.length) console.log("not found:", net.join(", "));
const bad = report.filter(r => r.errors.some(e => !/AudioContext encountered an error/.test(e)) || r.notes.length || (r.grows && r.grows.length));
console.log(bad.length ? "look at: " + bad.map(r => r.game + " (" + (r.size || r.as) + ")").join(", ") : "no errors");
process.exit(bad.length ? 1 : 0);
