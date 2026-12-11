#!/usr/bin/env node
/* The play check: every page game played the ways a box's players play it, looking for what breaks.

     node tools/games-play.mjs                                  # every game, at a TV's size and a phone's
     node tools/games-play.mjs --games pair-up,sky-hop --sizes tv,phone,upright,tablet --secs 8 --out /tmp/play

   It serves the games from this checkout and starts a Chrome of its own (headless, its own profile, closed at the
   end). Each game, at each size, from a fresh page:
     tv       960 x 540 at twice (a 1080p TV): the keys for a while, pressed at random; then the phone controllers of
              Box 1.1.108 (pads called "Sofa phone controller N", as the box's own makes them), one, then three more
              joining while one holds a button, and one taken away mid-press and brought back; Start, twice
     phone    844 x 390 at three times with a touch screen (a phone on its side), and upright and tablet: the game's
              own touch controls and taps, pressed and swiped at random
   The game is brought into play first (its #test hooks: a race started, a board dealt). What it kept is read the way
   the Games page reads it (games/shelf.js), then again after the page is opened afresh.

   Out: a line a game and size (errors, frames a second, players, the save before and after), a picture at each step
   in --out, and report.json there. It exits 1 when a game said an error. Frames a second here are this computer's,
   and only when it is quiet: never a Pi's (tools/games-bench.mjs stands in for one).

   Needs node and Chrome, as the benches do. */
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";

const args = process.argv.slice(2);
if (args.includes("--help") || args.includes("-h")) { const me = fs.readFileSync(new URL(import.meta.url), "utf8"); console.log(me.slice(me.indexOf("/*") + 3, me.indexOf("*/")).replace(/^ {3}/gm, "")); process.exit(0); }
const opt = (n, d) => { const i = args.indexOf("--" + n); return i < 0 ? d : args[i + 1]; };
const ROOT = path.resolve(opt("root", "deploy/sofa-box"));
const OUT = path.resolve(opt("out", path.join(os.tmpdir(), "games-play")));
const GAMES = opt("games", JSON.parse(fs.readFileSync(path.join(ROOT, "games/games.json"))).games.map(g => g.id).join(",")).split(",");
const SIZES = opt("sizes", "tv,phone").split(",");
const SECS = +opt("secs", 12);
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
const srv = http.createServer((req, res) => {
  if (req.url === "/favicon.ico") { res.writeHead(204); return res.end(); }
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
const child = spawn(findChrome(), ["--remote-debugging-port=0", "--user-data-dir=" + profile, "--no-first-run", "--headless=new", "--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist", "--mute-audio", "--autoplay-policy=no-user-gesture-required", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--window-size=960,540", "about:blank"], { stdio: "ignore" });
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
})();`;

const ENTER = {
  tidewing: `TW.startRace(0); if (TW.go) TW.go();`, ironmaw: `IM.startLevel(0, false);`, wyrd: `WY.begin();`, halogen: `HG.startRace(0); HG.go();`,
  "cinder-knight": `CK.newJourney(0);`, "cosmic-cascade": `CC.startGame({ kind: 'endless' });`, "neon-brawler": `NB.start(0, [0]);`, "shadow-heist": `SH.startHeist(0);`,
  "rune-tactics": `RT.SAVE.camp = RT.newCamp(); RT.campBattle(0);`, "micro-drifters": `MD.startRace({ kind: 'quick', track: 'neon', laps: 3, tier: 1 });`, "void-drifter": `VD.start('vagrant', [{ pad: 0 }]);`, gloamwell: `GW.newGame(0);`,
  "pair-up": `PU.menu.hide(); PU.startGame({ kind: 'ladder', board: 1 });`
};
const report = [];
for (const game of GAMES) for (const size of SIZES) {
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
  const W = phone ? 390 : 960, H = phone ? 844 : 540;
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
  const rnd = (n) => Math.floor(Math.random() * n);
  const row = { game, size, errors, fps: {}, notes: [] };
  try {
    await c.send("Page.navigate", { url: `${origin}/games/${game}/#test` });
    await sleep(4000);
    for (let i = 0; i < 40; i++) { if (await ev("document.readyState === 'complete' && (!window.SofaStats || SofaStats.ready !== false)")) break; await sleep(500); }
    await sleep(800);
    await shot("0-title");
    if (ENTER[game]) { row.enter = await ev(ENTER[game]); await sleep(2500); }
    else for (let i = 0; i < 3; i++) { await key("Enter"); await sleep(400); }
    await shot("1-in-play");
    if (!phone) {
      const K = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "z", "x", "c", "w", "a", "s", "d", "Shift", "e", "f", " "];
      let end = Date.now() + SECS * 1000;
      while (Date.now() < end) await key(K[rnd(K.length)], 60 + rnd(300));
      row.fps.keys = await fps(1500);
      await shot("2-keys");
      // pads: one, then three more joining while one holds a button; one goes away mid-hold and comes back
      await ev("__vp.plug(0)"); await sleep(400);
      end = Date.now() + SECS * 1000; let joined = 1, dropped = false;
      while (Date.now() < end) {
        const n = rnd(joined), r = Math.random();
        if (joined < 4 && Math.random() < 0.08) { await ev(`__vp.set(0, 1, 0); __vp.plug(${joined})`); joined++; await sleep(200); await ev("__vp.set(0, 0, 0)"); }
        if (!dropped && joined >= 3 && Math.random() < 0.1) { await ev("__vp.set(7, 1, 1); __vp.axis(0, 1, 1)"); await sleep(150); await ev("__vp.unplug(1)"); await sleep(1500); row.afterDrop = await ev("JSON.stringify(SofaPad.players().map(p => [p.n, p.connected ? p.connected() : null]))"); await ev("__vp.set(7, 0, 1); __vp.axis(0, 0, 1); __vp.plug(1)"); dropped = true; }
        if (r < 0.55) { const b = [0, 1, 2, 3, 4, 5, 6, 7, 12, 13, 14, 15][rnd(12)]; await ev(`__vp.set(${b}, 1, ${n})`); await sleep(60 + rnd(250)); await ev(`__vp.set(${b}, 0, ${n})`); }
        else { await ev(`__vp.axis(0, ${(Math.random() * 2 - 1).toFixed(2)}, ${n}); __vp.axis(1, ${(Math.random() * 2 - 1).toFixed(2)}, ${n}); __vp.axis(2, ${(Math.random() * 2 - 1).toFixed(2)}, ${n})`); await sleep(150 + rnd(350)); }
      }
      for (let n = 0; n < 4; n++) await ev(`__vp.axis(0,0,${n}); __vp.axis(1,0,${n}); __vp.axis(2,0,${n})`);
      row.fps.pads = await fps(1500);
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
  try { await fetch(`http://127.0.0.1:${port}/json/close/${tab.id}`); } catch (e) {}
  c.close();
}
fs.writeFileSync(path.join(OUT, "report.json"), JSON.stringify({ report, net }, null, 1));
if (net.length) console.log("not found:", net.join(", "));
const bad = report.filter(r => r.errors.some(e => !/AudioContext encountered an error/.test(e)) || r.notes.length);
console.log(bad.length ? "errors in: " + bad.map(r => r.game + " (" + r.size + ")").join(", ") : "no errors");
child.kill(); srv.close();
process.exit(bad.length ? 1 : 0);
