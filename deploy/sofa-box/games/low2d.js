/* Low2D: the Sofa Box's 2D engine, for the box's own page games drawn in pixels (480×270, scaled up crisp). One file,
   offline, no libraries. It loads after ../pad.js and ../low3d.js and builds on Low3D: the box's hardware probe and
   processor test (probe, bench), Input (the controller first, every controller a player, the box's echo keys
   dropped), Synth (sound and music made as it plays), its Governor, #demo and window.SofaStats (for the games check)
   and #slow=N. What it adds is the 2D part, the same for every game on it:
     game()     the pixel canvas fitted to the TV at a whole-number scale; a fixed-step loop; a light and a full tier
                picked for the box (a Pi 3 starts light) and held steady by a governor that steps down before a
                stutter shows; screen shake and hit-stop; a fade; menus, options and saves in one look; #fps,
                #tier=light|full, #test
     TileMap    tile maps drawn once into chunks and copied after; moving a box through them (solid, one-way)
     art()      sprites from rows of characters; sheet() keeps mirrored and flashed copies, made once; turn() draws a
                card, a tile or a coin turning over
     Layer      backgrounds that scroll at their own pace, drawn once
     Particles  a fixed pool, drawn from a sheet of dots (nothing made while a game plays)
     Light      the dark with a hole cut for each light, coloured glows added on top, and bursts of light
     Shade      the world lit in colour: pools of light the shape of the walls round them, laid over it by multiplying
     Puffs      soft smoke, dust and steam that grow and thin out; Clouds: their shadows drifting over the ground
     pics       a game's small pictures from rows of characters, for a HUD with fewer words
     font       a pixel font with the controller's buttons in it; Label: a line drawn once and copied after
     Menu       screens of items worked with the controller (and the keys), drawn in the engine's look
     Store      saves and settings kept on the box (nothing kept in #demo)
   See ENGINE.md beside it. */
(function () {
"use strict";
if (window.Low2D) return;
const L3 = window.Low3D;
if (!L3) throw new Error("low2d.js needs ../low3d.js loaded first");
const U = L3.U, clamp = U.clamp;
const TOUCH = () => window.SofaPad && window.SofaPad.touch;   // (pad.js's touch controls, on a phone or a tablet)

function mk(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; }
function ctx(c) { const g = c && c.getContext ? c.getContext("2d") : null; if (g) g.imageSmoothingEnabled = false; return g; }

// ---------------------------------------------------------------- the looks, the pace, and keeping them steady
// The looks a game can have (it reads G.tier and decides what each one means for it):
//   light  the light map at a quarter of the screen's size, smoothed; a few coloured glows; fewer particles; the two
//          far background layers
//   full   the light map at half the size in dithered steps (the pixel look); every glow; all three layers; depth (a
//          block's side receding into the screen); a layer in front of the camera; reflections
//   rich   as full, with the light at the screen's own size, smooth; more particles and glows; more in the air
// each at 60 frames a second or a steady 30 (a frame on every other refresh, never one late: a steady 30 is better than
// an uneven 60). On its own a box goes rich 60, full 60, light 60, then full at a steady 30 (twice the time a frame is
// room for the full look), then light at 30, and never below 30. Options can hold the look, the pace or both.
const LOOKS = {
  light: { name: "light", light: 4, glows: 6, parts: 0.55, cap: 200, layers: 2, extras: 0, depth: 0, fore: 0, reflect: 0 },
  full: { name: "full", light: 2, glows: 40, parts: 1, cap: 480, layers: 3, extras: 1, depth: 1, fore: 1, reflect: 1 },
  rich: { name: "rich", light: 1, glows: 90, parts: 1.35, cap: 720, layers: 3, extras: 2, depth: 2, fore: 1, reflect: 1 }
};
const RANK = { light: 0, full: 1, rich: 2 };
const tier = (look, fps) => Object.assign({ fps }, LOOKS[look]);
// the ladder, low to high, for a look ("auto", "light", "full", "rich") and a pace ("auto", "60", "30")
function ladder(look, pace) {
  look = look || "auto"; pace = String(pace || "auto");
  if (look === "auto" && pace === "auto") return [tier("light", 30), tier("full", 30), tier("light", 60), tier("full", 60), tier("rich", 60)];
  if (look === "auto") return ["light", "full", "rich"].map(l => tier(l, +pace));
  if (pace === "auto") return [tier(look, 30), tier(look, 60)];
  return [tier(look, +pace)];
}
const TIERS = ladder("auto", "auto");
// the best rung with a look no richer than this one (the richest such look, then the faster pace)
function rungFor(lad, look) {
  let r = -1;
  for (let i = 0; i < lad.length; i++) {
    const k = RANK[lad[i].name]; if (k > RANK[look]) continue;
    if (r < 0 || k > RANK[lad[r].name] || (k === RANK[lad[r].name] && lad[i].fps > lad[r].fps)) r = i;
  }
  return r < 0 ? 0 : r;
}
// where a box starts on a ladder: {rung, top, why}. A Pi 3 (its GPU, or a 1 GB ARM board) starts light and climbs no
// higher at 60 (at a steady 30 it may have the full look); a slow processor (the test, as #slow makes it) starts light and
// may climb to full; a fast one with a GPU (a desktop, a Pi 5) starts rich; the rest start full and may climb.
function plan(p, b, slow, lad) {
  lad = lad || TIERS;
  const cpu = b && b.cpu != null ? Math.round(b.cpu * (slow || 1) * 10) / 10 : null, has60 = lad.some(t => t.fps === 60);
  let want = "full", top = "rich", why;
  if (p.family === "pi3" || (p.memory && p.memory <= 1 && /arm/.test(p.arch || ""))) { want = "light"; top = has60 ? "light" : "full"; why = p.family === "pi3" ? "a Pi 3" : "a small board (1 GB)"; }
  else if (cpu != null && cpu > 60) { want = "light"; top = "full"; why = "a slow processor (script " + cpu + " ms)"; }
  else if (cpu != null && cpu < 12 && p.webgl1 && !p.software) { want = "rich"; why = "a fast processor (script " + cpu + " ms) and a GPU"; }
  else why = cpu != null ? "room to spare (script " + cpu + " ms)" : "no test";
  const rung = rungFor(lad, want);
  return { rung, top: Math.max(rung, rungFor(lad, top)), why };
}
// Low3D's Governor, judging by the slow frames before they're late: the 90th percentile of the frame's own work in
// each 2 s window. Over 70% of the frame (or late frames, 6% of them): a rung down, before a stutter shows. Three
// calm windows (no late frames, under 35%): a rung up, but never back to one that failed twice.
function Governor(ladder, rung, top, change) {
  L3.Governor.call(this, ladder, rung, top, change);
  this.ring = new Float32Array(256); this.rn = 0; this.sorted = new Float32Array(256); this.fails = new Uint8Array(ladder.length); this.p90 = 0;
}
Governor.prototype = Object.create(L3.Governor.prototype);
Governor.prototype.constructor = Governor;
Governor.prototype.work = function (ms) {
  L3.Governor.prototype.work.call(this, ms);
  if (this.rn < 256 && performance.now() >= this.wait) this.ring[this.rn++] = ms;
};
Governor.prototype.reset = function (now) { L3.Governor.prototype.reset.call(this, now); this.rn = 0; };
Governor.prototype.hold = function (ms) { L3.Governor.prototype.hold.call(this, ms); this.rn = 0; };
Governor.prototype.judge = function (now, iv) {
  const n = this.n, lateK = n ? this.late / n : 0;
  let p90 = 0;
  if (this.rn) { const s = this.sorted.subarray(0, this.rn); s.set(this.ring.subarray(0, this.rn)); s.sort(); p90 = s[Math.min(this.rn - 1, Math.floor(this.rn * 0.9))]; }
  this.p90 = p90; this.win = now; this.n = 0; this.late = 0; this.workSum = 0; this.rn = 0;
  const busy = p90 > iv * 0.7, late = lateK > 0.06;
  // the letters' sharpness goes before the look: when frames are late and the game's own work isn't why (unless the look has
  // just been made richer: then that was why), or when there's no lighter look left. Calm for 20 s: a step of it back.
  this.easy = lateK === 0 && p90 < iv * 0.35 ? (this.easy || 0) + 1 : 0;
  if ((late && !busy && !this.quiet || (late || busy) && this.rung === 0) && this.ease && this.ease()) { this.calm = 0; this.hold(500); return; }
  if (this.easy >= 10 && this.uneased && this.uneased()) { this.easy = 0; this.hold(500); return; }
  if (this.lock) return;
  if ((lateK > 0.06 || busy) && this.rung > 0) {
    this.fails[this.rung]++;
    if (this.fails[this.rung] >= 2 || this.quiet) this.top = Math.min(this.top, this.rung - 1);   // (not up there again)
    this.set(this.rung - 1, busy ? "busy " + p90.toFixed(1) + " ms of " + Math.round(iv) : "late " + Math.round(lateK * 100) + "%", now);
    this.calm = 0; this.quiet = 0;
  } else if (lateK === 0 && p90 < iv * 0.35) {
    this.calm++; if (this.quiet) this.quiet--;
    if (this.calm >= 3 && this.rung < this.top && this.fails[this.rung + 1] < 2) { this.set(this.rung + 1, "room to spare", now); this.calm = 0; this.quiet = 2; }
  } else { this.calm = 0; if (this.quiet) this.quiet--; }
};

// ---------------------------------------------------------------- a game: the canvas, the tier, the loop, the input
// Low2D.game({ id, canvas, w, h, keys: {key: button}, on(b, how, who), update(dt), draw(g, G), paused(), tier(G, t),
//   ready(G), hidden(), joined(n), left(n), menu: {...Menu's options} }) → G. Keys and the controller's buttons share
// names: a b x y lb rb lt rt start select up down left right, and back (a remote's Back, Escape, Backspace).
const KB = 9;                                        // (where the keys' presses are kept, after the controllers')
const BASEKEYS = { Enter: "a", NumpadEnter: "a", Escape: "back", Backspace: "back", BrowserBack: "back", GoBack: "back",
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
  w: "up", W: "up", s: "down", S: "down", a: "left", A: "left", d: "right", D: "right" };   // (letters too: the arrows go quiet while a controller's in use, the box sends its own)
// (a device set to show less motion: a game nobody has set up yet starts with the shake off; Options turns it on)
const CALM = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
const DEFAULTS = { music: 6, sound: 8, rumble: 1, shake: CALM ? 0 : 2, fx: "auto", pace: "auto" };
const BOX = "sofa:box";                              // (what the box is and its test, shared by every game on the engine)
function game(o) {
  const H = location.hash || "", W = o.w || 480, HH = o.h || 270;
  const G = {
    o, w: W, h: HH, DT: 1 / 60, ready: false, frame: 0, time: 0, steps: 0,
    test: /(^|[#&-])test\b/.test(H), demo: /(^|[#&-])demo\b/.test(H), showFps: /(^|[#&-])fps\b/.test(H),
    slow: /slow=(\d+)/.test(H) ? Math.max(1, +H.match(/slow=(\d+)/)[1]) : 1,
    force: (H.match(/tier=(light|full|rich)/) || [])[1] || null, forcePace: (H.match(/pace=(30|60)/) || [])[1] || null,
    ox: 0, oy: 0, trauma: 0, stopT: 0, fadeK: 0, fadeV: 0, fadeFn: null, zoom: 1, zoomTo: 1, zoomK: 4, tilt: 0, tiltV: 0, zx: W / 2, zy: HH / 2, off: null,
    opts: Object.assign({}, DEFAULTS), probe: null, bench: null, plan: null, gov: null, ladder: TIERS, tier: TIERS[3], rung: 3,
    canvas: o.canvas, g: null, synth: new L3.Synth(), menu: null,
    ink: new Ink(), letters: (H.match(/letters=(smooth|pixel)/) || [])[1] || o.letters || null, most: 0   // (smooth letters: how sharp, asked for or not, the most pixels they may have)
  };
  const cv = o.canvas;
  cv.width = W; cv.height = HH;
  G.g = cv.getContext ? cv.getContext("2d", { alpha: false }) : null;
  if (G.g) { G.g.imageSmoothingEnabled = false; G.g.ink = G.ink; }
  // the TV: a whole-number scale when it fills enough of the screen (crisp, every pixel the same size); otherwise
  // (a 720p TV: 2.67) as big as fits, still drawn without smoothing
  // (the screen measured with the picture folded away first: a canvas still at its 480 pixels made a phone held upright
  // lay its page out wider than the phone, and the picture was then fitted to that and ran off the side)
  G.fit = () => {
    Object.assign(cv.style, { width: "0px", height: "0px" });
    const vv = window.visualViewport, de = document.documentElement, iw = Math.min(innerWidth, (de && de.clientWidth) || innerWidth, vv ? vv.width * (vv.scale || 1) : innerWidth);
    const d = devicePixelRatio || 1, sw = iw * d, sh = innerHeight * d, fit = Math.min(sw / W, sh / HH);
    let s = Math.floor(fit); if (s < 1 || s * HH < sh * 0.8 && s * W < sw * 0.8) s = fit;
    const w = W * s / d, h = HH * s / d;
    Object.assign(cv.style, { width: w + "px", height: h + "px", left: Math.round((iw - w) / 2) + "px", top: Math.round((innerHeight - h) / 2) + "px" });
    G.scale = s; G.resharp = true; if (G.menu) G.menu.dirty = true;
  };
  // the canvas's own size, for the letters: 480×270 with pixel letters, k times that with smooth ones. Set as a frame
  // starts (it wipes the canvas) and only when it changes.
  G.sharpen = () => {
    G.resharp = false; if (!G.g) return;
    const k = inkFor(G.scale || 1, W, HH, G.most), K = k || 1, w = Math.round(W * K), h = Math.round(HH * K), g = G.g;
    if (k) { const n = G.scale / k / (devicePixelRatio || 1); Object.assign(cv.style, { width: w * n + "px", height: h * n + "px" }); }   // (whole pixels of the screen to each of the canvas's)
    if (k === G.ink.k) return;
    G.ink.size(k); G.ink.n = 0; cv.width = w; cv.height = h;
    if (k && !G.off) { G.off = mk(W, HH); G.offG = ctx(G.off); }
    if (G.offG) { G.offG.ink = G.ink; G.ink.low = G.offG; }
    g.imageSmoothingEnabled = false; whole(g, K); if (G.menu) G.menu.dirty = true;
  };
  // how many pixels the letters may have: none on a Pi 3 or a small board (till one has been measured with them), nor
  // where the browser draws everything itself; fewer for a box that starts light
  G.lettering = (rung, eased) => {
    const p = G.probe, small = p.family === "pi3" || p.software || p.family === "none" || (p.memory && p.memory <= 1 && /arm/.test(p.arch || ""));
    const light = G.ladder[rung].name === "light" || small || (G.bench && G.bench.cpu * G.slow > 60);
    G.sharp = G.letters === "pixel" || (small && G.letters !== "smooth") ? [0] : light ? [1.2e6, 0.6e6, 0] : [3.4e6, 0.6e6, 0];
    G.eased = Math.min(eased, G.sharp.length - 1); G.most = G.sharp[G.eased]; G.resharp = true;
  };
  // a step less sharp (one that shows), and a step back: tried twice at the most
  let backs = 0;
  const step = d => {
    if (!G.sharp || G.force || G.forcePace) return false;
    let i = G.eased; const k = m => inkFor(G.scale || 1, W, HH, m), was = k(G.sharp[i]);
    do i += d; while (G.sharp[i] != null && k(G.sharp[i]) === was);
    if (G.sharp[i] == null) return false;
    G.eased = i; G.most = G.sharp[i]; G.resharp = true; G.remember(); return true;
  };
  // the box's tuning: what the browser is (Low3D's probe) and the processor test, once per box and browser for every game
  // on the engine (kept as "sofa:box"); each game keeps where its own governor settled
  const KEY = (o.id || "game") + ":tune2d";
  const load = k => { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch (e) { return null; } };
  const keep = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* it still plays */ } };
  let tune = load(KEY);
  G.look = () => G.force || G.opts.fx || "auto";
  G.pace = () => G.forcePace || G.opts.pace || "auto";
  // (a rung kept for a box is a number on the ladder as it was: sig says which, and it's used on no other)
  const sig = () => G.ladder.map(t => t.name + t.fps).join(" ");
  G.remember = () => { if (G.demo || G.force || G.forcePace) return; tune = { key: G.probe.key, ladder: G.look() + "/" + G.pace(), sig: sig(), rung: G.gov.rung, top: G.gov.top, eased: G.eased || 0 }; keep(KEY, tune); };
  G.setTier = (r, why) => {
    G.rung = r; G.tier = G.ladder[r];
    if (o.tier) o.tier(G, G.tier);
    if (why) G.remember();
  };
  G.governor = () => {                                // the ladder from Options (or #tier, #pace), where to start, how high
    const look = G.look(), pace = G.pace();
    G.ladder = L3.withForty(ladder(look, pace), G.bench && G.bench.hz); G.plan = plan(G.probe, G.bench, G.slow, G.ladder);   // (a rung at 40 where the screen shows 40 evenly: see Low3D's withForty)
    let start = G.plan.rung, top = G.plan.top, eased = 0;
    if (tune && tune.key === G.probe.key && tune.ladder === look + "/" + pace && tune.sig === sig() && tune.rung != null) { start = clamp(tune.rung, 0, G.ladder.length - 1); top = clamp(tune.top, start, G.ladder.length - 1); eased = tune.eased | 0; }
    G.gov = new Governor(G.ladder, start, top, (r, why) => G.setTier(r, why));
    if (G.bench && G.bench.hz) G.gov.ref = 1000 / G.bench.hz;
    if (G.ladder.length === 1) G.gov.lock = true;
    G.lettering(start, eased); G.gov.ease = () => step(1); G.gov.uneased = () => backs < 2 && G.eased > 0 && step(-1) && !!++backs;
    G.setTier(start, null);
    G.gov.hold(1500);
  };
  G.rows = () => [["What it is", G.probe ? G.probe.name : "–"], ["Test", G.bench ? "script " + G.bench.cpu + " ms" : "–"],
    ["Chose", G.plan ? G.ladder[G.plan.rung].name + " at " + G.ladder[G.plan.rung].fps + ": " + G.plan.why : "–"],
    ["Now", G.tier.name + ", " + G.tier.fps + " a second wanted, " + (G.gov ? G.gov.fps : 0) + " drawn"],
    ["Letters", G.ink.k ? "smooth, " + cv.width + " by " + cv.height : "pixels"],
    ["Changes", G.gov && G.gov.log.length ? G.gov.log.slice(-3).join(" · ") : "none yet"]];
  // #demo, for the games check: the game sets SofaStats.demo when it plays itself
  window.SofaStats = {
    get ready() { return G.ready; },
    get tier() { return G.ready ? "2D " + G.tier.name + ", " + G.tier.fps + " fps (rung " + G.rung + " of " + (G.ladder.length - 1) + ")" : null; },
    get fps() { return G.gov ? G.gov.fps : 0; },
    get workMs() { return G.gov ? Math.round(G.gov.workMs * 100) / 100 : 0; },
    demo: false
  };
  // shake (it grows with each knock and fades; Options: off, gentle, full), hit-stop (the world holds a moment), a fade
  G.shake = k => { const m = G.opts.shake === 0 ? 0 : G.opts.shake === 1 ? 0.5 : 1; if (m) G.trauma = Math.min(1, G.trauma + k * m); };
  G.stop = ms => { G.stopT = Math.max(G.stopT, Math.min(0.12, ms / 1000)); };
  G.fade = (fn, speed) => { if (G.fadeFn) return; G.fadeFn = fn || (() => {}); G.fadeV = speed || 4; };
  // the camera's moments: zoom(to, x, y, speed) leans in on a point (1: back to the whole view); tilt(a) knocks it
  // round a little (radians, springing back). Off with screen shake.
  G.zoomOn = (to, x, y, k) => { G.zoomTo = to; if (x != null) { G.zx = x; G.zy = y; } G.zoomK = k || 4; };
  G.tiltBy = a => { if (G.opts.shake) G.tiltV += a * (G.opts.shake === 1 ? 0.5 : 1); };
  G.rumble = (s, w, ms, who) => { if (!G.opts.rumble || G.demo) return; const p = who ? G.input.player(who) : window.SofaPad; if (p && p.rumble) p.rumble(s, w, ms); };
  G.options = (opts) => {                              // the engine's own options: volumes, rumble, shake, the look, the pace
    const was = G.opts.fx + "/" + G.opts.pace;
    Object.assign(G.opts, opts || {});
    G.synth.volume(G.opts.music / 10, G.opts.sound / 10);
    if (G.gov && G.opts.fx + "/" + G.opts.pace !== was) G.governor();
  };

  // input: Low3D's (the controller first, every controller a player, the box's echo keys dropped), with each press
  // kept a moment so a game reading the controller in its fixed steps never misses one (and can buffer a jump)
  // (when is the game's own clock: it stands still while a hit holds the world, so a press made in the middle of a blow is
  // as fresh when play goes on as when it was made)
  const presses = Array.from({ length: KB + 1 }, () => ({}));   // [who][button] = when (0: anyone; 1 to 8: that controller; KB: a key, the remote, the phone)
  const KEYMAP = Object.assign({}, BASEKEYS, o.keys || {});
  G.pressAt = presses; G.still = 0; G.clock = () => performance.now() - G.still;
  G.input = new L3.Input({
    keys: KEYMAP, top: () => G.menu ? G.menu.top() : 0,
    on(b, how, who) {
      G.synth.start();
      if (G.demo) return;                              // (the demo takes no controller: the games check is using it)
      const src = who > 0 && who < KB ? who : KB, press = how === "press";
      if (src < KB && how !== "release") made[b === "b" ? "back" : b] = performance.now();
      if (press) { before[src] = used[src]; used[src] = performance.now(); G.lead = src % KB; }
      if (G.menu && G.menu.at && G.menu.button(b, how, who)) return;   // (the menu's: the game behind it never hears of it)
      if (press) presses[0][b] = presses[src][b] = G.clock();
      if (o.on && o.on(b, how, who) === true && press) presses[0][b] = presses[src][b] = null;
    },
    joined: n => { if (o.joined) o.joined(n); }, left: n => { if (o.left) o.left(n); }
  });
  G.control = n => new Control(G, n || 0);
  // who's playing. G.sit([pads]): these have sat down (a controller's number, or 0 for the keys, the remote and the phone);
  // the title clears it. G.lead: who pressed (or tapped) last: who chose to play sits first. G.pair(): two to play at once
  // from a menu: [first, second or null]. G.joins(who, ms): A or Start from a controller that hasn't sat down: a new
  // player, or the one already playing with another thing in hand (they opened the game with the remote, then picked up the
  // controller)? They're new if someone else's hands have been on the game since they sat down. In play a wrong yes leaves a
  // player nobody moves, so there (ms given) it's also no if theirs were the last hands on it, or if the first plays by the
  // keys or a touch screen and hasn't for ms. It sits them down and gives the first player's own number; null: it's no one new. A game's on() that gives
  // true has used the press up: nobody's take() hears of it.
  const used = new Float64Array(KB + 1), before = new Float64Array(KB + 1);   // (when each last pressed since they sat down, and the time before that)
  const touching = n => G.here(n) && G.input.player(n).kind() === "touch";
  let took = false;                                   // (took: the seat went to a controller picked up along the way)
  G.seats = []; G.lead = 0;
  G.sit = pads => { if (!pads.length || !G.seats.length) { used.fill(0); before.fill(0); } G.seats = pads.slice(); took = false; for (const q of presses) for (const b in q) q[b] = null; };   // (a press made before they sat down is nobody's)
  G.lastOn = n => used[n || KB];                     // (when player n's hands were last on it; 0: never)
  G.here = n => n > 0 && G.input.player(n).connected();
  G.pads = () => { const out = []; for (let n = 1; n < KB; n++) if (G.here(n) && !touching(n)) out.push(n); return out; };   // (the controllers there are, a touch screen's own not counted)
  G.pair = () => {
    const P = G.pads(), a = G.lead > 0 ? G.lead : P.length > 1 ? P[0] : 0, b = P.find(n => n !== a);
    if (b != null) return [a, b];
    if (!(a > 0) || touching(a)) return [a, null];
    for (let n = 1; n < KB; n++) if (touching(n)) return [a, n];
    return [a, 0];
  };
  // hands on it now: a key, a button or a stick held
  const busy = k => { if (k === KB) { for (const b in G.input.k) if (G.input.k[b]) return true; return false; } const p = G.input.player(k), out = q => Math.abs(q.x) + Math.abs(q.y) > 0.2; for (const b in p.prev) if (p.prev[b]) return true; return out(p.stick()) || out(p.stick2()); };
  G.joins = (who, ms) => {
    const s = G.seats, now = performance.now(); if (!(who > 0 && who < KB) || (s.includes(who) && !took)) return null;
    if (s.length > 1) { s.push(who); return s[0]; }
    const seat = s[0] || 0, own = !took && G.here(seat) && !touching(seat);   // (own: a real controller sits there, and it's on)
    const there = k => !(ms && !busy(k) && (before[who] > used[k] || (now - used[k] > ms && !(own && k === seat))));
    let first = null;
    if (own && there(seat)) first = seat;
    else for (let k = 1, at = 0; k <= KB; k++) if (k !== who && (k === KB || G.here(k)) && used[k] > at && there(k)) { at = used[k]; first = k % KB; }
    if (first == null) { G.seats = [who]; took = true; return null; }
    G.seats = [first, who]; took = false; used[who] = before[who] = 0; return first;   // (a joining press isn't a hand on the game)
  };
  // the box sends its own arrows and Enter for whatever a controller does, so Low3D's Input drops those while one's in use.
  // With a player at the remote beside one on a controller that would leave the first unheard: then only the ones a
  // controller really made are dropped
  const tick = G.input.tick, made = {};
  G.input.tick = function (now) {
    if (G.seats.length < 2 || !G.seats.includes(0)) return tick.call(this, now);
    while (this.q.length && now - this.q[0].t > 60) {
      const e = this.q.shift(); let echo = made[e.act] > e.t - 300;
      for (let n = 1; n < KB && !echo; n++) if (G.here(n)) echo = G.input.player(n).held(e.act === "back" ? "b" : e.act);
      if (e.down && echo) continue;
      this.k[e.act] = e.down; this.o.on(e.act, e.down ? "press" : "release", 0);
    }
  };
  // an arrow let go while a controller's in use: the box's echo of the controller is dropped, but a key that's really
  // down comes up
  addEventListener("keyup", e => { const b = KEYMAP[e.key] || KEYMAP[e.code]; if (b && G.input.k[b]) G.input.k[b] = false; });
  // a press as if a button were pressed, for a fixed step's take() (a game's tap or swipe on a touch screen): for anyone,
  // or for who sits at that seat (0: the keys')
  G.press = (b, who) => { const at = G.clock(); presses[0][b] = at; for (let k = 1; k <= KB; k++) if (who == null || k === (who || KB)) presses[k][b] = at; };
  G.label = b => G.input.label(b, Object.assign({ a: "ENTER", b: "ESC", start: "P", back: "ESC" }, o.keyNames || {}));

  // the loop: fixed steps of 1/60 s (snapped to the frame when it's a whole number of them: no judder at 60 or 30
  // a second), hit-stop, the drawing, then the governor
  let last = 0, acc = 0, fpsAt = 0, fpsLabel = null;
  function frame(now) {
    requestAnimationFrame(frame);
    if (!G.ready) return;
    G.input.tick(now);
    if (!G.gov.tick(now)) return;
    const t0 = performance.now();
    let dt = (now - last) / 1000; last = now; if (!(dt > 0)) dt = 0; if (dt > 0.1) dt = 0.1;
    G.frame++;
    if (!(o.paused && o.paused())) {
      if (G.stopT > 0) { G.stopT -= dt; G.still += dt * 1000; }
      else {
        // (Low3D's wholeSteps: one step a frame on a screen that's 60 Hz or nearly, real time on the rest. This loop
        // used to drop up to 2.5 ms a frame to land on a whole step, which ran a game fast or slow on a screen
        // between 52 and 70 Hz.)
        const S = L3.wholeSteps(acc, dt, G.DT, 4); acc = S[1];
        for (let n = S[0]; n > 0; n--) { o.update(G.DT); G.time += G.DT; G.steps++; }
      }
    }
    if (G.trauma > 0) {
      G.trauma = Math.max(0, G.trauma - dt * 1.8);
      // (a small knock used to round away to nothing: now it's a pixel, for as long as it lasts)
      const t = G.trauma * G.trauma * 6, f = G.frame, px = w => Math.round(t * w) || (G.trauma > 0.03 && Math.abs(w) > 0.35 ? Math.sign(w) : 0);
      G.ox = px(Math.sin(f * 1.7 + 0.3) * Math.cos(f * 0.61)); G.oy = px(Math.sin(f * 1.31 + 1.1) * Math.cos(f * 0.47 + 0.5));
    } else { G.ox = 0; G.oy = 0; }
    if (G.zoom !== G.zoomTo) { G.zoom += (G.zoomTo - G.zoom) * Math.min(1, dt * G.zoomK); if (Math.abs(G.zoom - G.zoomTo) < 0.002) G.zoom = G.zoomTo; }
    if (G.tilt || G.tiltV) { G.tiltV -= G.tilt * 90 * dt; G.tiltV *= Math.max(0, 1 - 9 * dt); G.tilt += G.tiltV * dt; if (Math.abs(G.tilt) < 0.0005 && Math.abs(G.tiltV) < 0.002) { G.tilt = 0; G.tiltV = 0; } }
    if (G.g && G.resharp) G.sharpen();
    if (G.g) {
      const I = G.ink;
      if (I.k) {                                     // smooth letters: the world on its own canvas, copied up, then what was written in it
        const g = G.g, lean = G.zoom !== 1 || G.tilt;
        o.draw(G.offG, G);
        g.setTransform(I.k, 0, 0, I.k, 0, 0);
        if (lean) { g.save(); g.fillStyle = "#000"; g.fillRect(0, 0, W, HH); g.translate(G.zx, G.zy); g.rotate(G.tilt); g.scale(G.zoom, G.zoom); g.translate(-G.zx, -G.zy); g.drawImage(G.off, 0, 0); g.imageSmoothingEnabled = true; I.flush(g); g.restore(); }
        else { g.drawImage(G.off, 0, 0, cv.width / I.k, cv.height / I.k); I.flush(g); }
      } else if (G.zoom !== 1 || G.tilt) {                  // the world into its own picture, then through the camera's turn and lean
        if (!G.off) { G.off = mk(W, HH); G.offG = ctx(G.off); }
        o.draw(G.offG, G);
        const g = G.g; g.save(); g.fillStyle = "#000"; g.fillRect(0, 0, W, HH);
        g.translate(G.zx, G.zy); g.rotate(G.tilt); g.scale(G.zoom, G.zoom); g.translate(-G.zx, -G.zy);
        g.drawImage(G.off, 0, 0); g.restore();
      } else o.draw(G.g, G);
      if (o.hud) o.hud(G.g, G);
      const T = TOUCH();
      if (T && T.frame(!!(G.menu && G.menu.at) || !!(o.covered && o.covered()))) T.draw(G.touchPaint, W, HH);   // (a touch screen's controls; under a menu, or a screen of the game's own that's tapped, none)
      if (G.menu && G.menu.at) G.menu.draw(G.g);
      if (G.fadeV) {                                   // the fade: to black, the change, back
        G.fadeK += G.fadeV * dt;
        if (G.fadeV > 0 && G.fadeK >= 1) { G.fadeK = 1; G.fadeV = -G.fadeV; const f = G.fadeFn; G.fadeFn = null; if (f) f(); G.gov.hold(800); }
        else if (G.fadeV < 0 && G.fadeK <= 0) { G.fadeK = 0; G.fadeV = 0; }
      }
      if (G.fadeK > 0) { G.g.globalAlpha = Math.min(1, G.fadeK); G.g.fillStyle = "#000"; G.g.fillRect(0, 0, W, HH); G.g.globalAlpha = 1; }
      if (G.showFps) {
        if (!fpsLabel) fpsLabel = new Label(160);
        if (now - fpsAt > 500) { fpsAt = now; fpsLabel.set(G.gov.fps + " FPS " + G.tier.name.toUpperCase() + " " + G.tier.fps + " " + G.gov.workMs.toFixed(2) + " MS", 0); }
        fpsLabel.draw(G.g, W - fpsLabel.w - 2, 2);
      }
    }
    if (G.slow > 1) { const until = performance.now() + (performance.now() - t0) * (G.slow - 1); while (performance.now() < until) { /* #slow: as a slower processor would */ } }
    G.gov.work(performance.now() - t0);
    if (now - toldAt > 300000) { toldAt = now; G.tell(); }
  }
  // How it ran, in one line. On the box a page's console errors are what "Send a report" keeps of a page, so a game
  // says how it ran there: the only measure there is of a real Pi. Said every five minutes of play and when the game
  // is left (a page that's closed may not get its last word out); what's counted starts again each time.
  let toldAt = 0;
  G.ran = () => {
    const R = G.gov.ran;
    return (o.id || "game") + " ran: 2D " + G.tier.name + " rung " + G.rung + " of " + (G.ladder.length - 1) + " " + W + "x" + HH + ", " +
      (R.secs ? Math.round(R.frames / R.secs) : 0) + " fps over " + Math.round(R.secs) + " s (wanted " + G.tier.fps + ", lowest second " + (R.low > 1e8 ? "-" : R.low) + "), " +
      R.late + " of " + R.frames + " frames late, worst " + Math.round(R.worst) + " ms, work " + G.gov.workMs.toFixed(1) + " ms (most " + R.work.toFixed(0) + ")" +
      (G.gov.log.length ? "; " + G.gov.log.slice(-5).join(", ") : "") + "; " + ((G.probe && G.probe.renderer) || "no WebGL").slice(0, 60) + "; letters " + (G.ink.k ? cv.width + "x" + cv.height : "pixels");
  };
  G.tell = () => {
    if (!G.ready || !G.gov || G.demo || G.gov.ran.secs < 20 || !/^\/box\//.test(location.pathname)) return;
    console.error(G.ran());
    G.gov.ran = { frames: 0, late: 0, worst: 0, secs: 0, work: 0, low: 1e9 };
  };
  addEventListener("pagehide", () => G.tell());
  // a touch screen: the controls drawn in the picture, in the engine's letters; a tap on a menu works it, and the
  // rest go to the game's own tap(x, y, G) and swipe(dx, dy, x, y, G) (in the picture's pixels) where it has them;
  // covered() true: a screen of the game's own that's worked by tapping alone, with no controls over it
  const HEX = {}, hex = c => HEX[c] || (HEX[c] = U.hex(c));   // (a colour's name made once)
  G.touchPaint = {
    disc(x, y, r, c, a) { const g = G.g; g.globalAlpha = a; g.fillStyle = hex(c); g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill(); },
    ring(x, y, r, c, a) { const g = G.g; g.globalAlpha = a; g.strokeStyle = hex(c); g.lineWidth = Math.max(1, Math.round(r * 0.09)); g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.stroke(); },
    bar(x, y, w, h, c, a) { const g = G.g; g.globalAlpha = a; g.fillStyle = hex(c); g.fillRect(Math.round(x), Math.round(y), Math.max(1, Math.round(w)), Math.round(h)); },
    text(t, x, y, px, c, a) { const g = G.g, sc = Math.max(1, Math.round(px / 7)); g.globalAlpha = a; font.text(g, t, Math.round(x - font.width(t, sc) / 2), Math.round(y - 3.5 * sc), font.colour(hex(c)), sc); },
    end() { G.g.globalAlpha = 1; }
  };
  G.tapped = t => {
    if (!G.ready || G.demo) return false;
    const r = cv.getBoundingClientRect(), kx = W / r.width, ky = HH / r.height, x = (t.x - r.left) * kx, y = (t.y - r.top) * ky;
    if (t.mouse) G.lead = 0; else for (let n = 1; n < KB; n++) if (touching(n)) { G.lead = n; break; }
    if (G.menu && G.menu.at) return t.kind === "tap" ? G.menu.tap(x, y) : false;
    if (t.kind === "tap" && o.tap) return o.tap(x, y, G) !== false;
    if (t.kind === "swipe" && o.swipe) return o.swipe(t.dx * kx, t.dy * ky, x, y, G) !== false;
    return false;
  };
  // a mouse, on a computer: moved over a menu it chooses (its click is a tap, from pad.js: on a menu, or for the game's own tap)
  G.mouse = () => {
    const mine = e => e.pointerType === "mouse" && G.ready && !G.demo;
    addEventListener("pointermove", e => {
      if (!mine(e) || !(e.movementX || e.movementY)) return;
      const r = cv.getBoundingClientRect(), menu = G.menu && G.menu.at;
      cv.style.cursor = menu ? G.menu.hover((e.clientX - r.left) * W / r.width, (e.clientY - r.top) * HH / r.height) ? "pointer" : "default" : "";
    });
  };
  G.start = () => {
    G.fit(); addEventListener("resize", G.fit);
    if (TOUCH()) { TOUCH().attach(cv); TOUCH().onTap(G.tapped, { mouse: true }); }
    G.probe = L3.probe();
    const go = () => {
      G.governor();
      G.options(null);
      if (o.ready) o.ready(G);
      G.ready = true; last = performance.now(); toldAt = last; G.gov.hold(1500);
    };
    const box = load(BOX);
    if (box && box.key === G.probe.key && box.bench) { G.bench = box.bench; go(); }
    else L3.bench(null, r => { G.bench = r; if (!G.demo) keep(BOX, { key: G.probe.key, bench: r }); go(); });
    document.addEventListener("visibilitychange", () => { if (document.hidden && o.hidden) o.hidden(); });
    addEventListener("pointerdown", () => G.synth.start());
    G.mouse();
    requestAnimationFrame(frame);
    return G;
  };
  return G;
}

// where a pixel of the picture isn't a whole number of the canvas's (a 720p TV: 2.67), what's drawn straight onto it (a
// bar, an icon, a panel) goes on whole ones, as the screen used to do it: no soft edge, no line between two that touch
function whole(g, k) {
  delete g.fillRect; delete g.drawImage; if (k === Math.round(k)) return;
  const fill = g.fillRect, draw = g.drawImage, R = v => Math.round(v * k) / k;
  g.fillRect = function (x, y, w, h) { const a = R(x), b = R(y); fill.call(g, a, b, R(x + w) - a, R(y + h) - b); };
  g.drawImage = function (c, x, y, w, h, X, Y, W, H) {
    if (arguments.length > 5) { const a = R(X), b = R(Y); draw.call(g, c, x, y, w, h, a, b, R(X + W) - a, R(Y + H) - b); return; }
    if (w == null) { w = c.width; h = c.height; }
    const a = R(x), b = R(y); draw.call(g, c, a, b, R(x + w) - a, R(y + h) - b);
  };
}

// one player's controls: what a game reads in its fixed steps. n: a controller's number, or 0. Who hears what goes by who
// has sat down (G.sit): with one player, whatever's in their hand; with more, each their own controller, and the keys (and
// the remote and the phone) are 0's, or the first player's when nobody sits at 0. In a game that says nothing of who
// plays, 0 is anyone, and controller 1 hears the keys as well.
// x() and y(): the D-pad or the arrows, or the stick as far as it's pushed (all the way from three quarters), -1..1.
// stick2(): the right stick. take(b, ms): b was pressed in the last ms (120: a buffered jump) and not taken yet.
const REST = { x: 0, y: 0 };
function Control(G, n) { this.G = G; this.n = n; this.taken = {}; }
const lean = (v, from, full) => { const a = (Math.abs(v) - from) / (full - from); return a <= 0 ? 0 : Math.min(1, a) * Math.sign(v); };
Control.prototype = {
  any() { const s = this.G.seats; return s.length ? s.length === 1 : !this.n; },
  keys() { const s = this.G.seats; return this.any() || !this.n || (s.length ? s[0] === this.n && !s.includes(0) : this.n === 1); },
  pad() { return this.n ? this.G.input.player(this.n) : null; },
  hand() { return this.any() ? window.SofaPad : this.pad(); },                    // (the controller heard: whichever was used last, or theirs)
  held(b) { const p = this.hand(); return !!(p && p.held(b)) || (this.keys() && this.G.input.key(b)); },
  // the way between two buttons: the keys, or the D-pad itself (held() counts a stick pushed past half way as well)
  way(a, b) {
    const p = this.hand(), k = this.keys(), I = this.G.input;
    return (k && I.key(a)) || (p && p.button(a)) ? -1 : (k && I.key(b)) || (p && p.button(b)) ? 1 : 0;
  },
  stick() { const p = this.hand(); return p ? p.stick() : REST; },
  stick2() { const p = this.hand(); return p && p.stick2 ? p.stick2() : REST; },
  // (a phone steered by tilting it is all the way at 11 degrees, as it always was)
  full() { const p = this.hand(), T = p && p.kind && p.kind() === "touch" && window.SofaPad.touch; return T && T.tilting && T.tilting() && !T.stick ? 0.41 : 0.75; },
  x() { return this.way("left", "right") || lean(this.stick().x, 0.2, this.full()); },
  y() { return this.way("up", "down") || lean(this.stick().y, 0.3, this.full()); },
  take(b, ms) {
    const P = this.G.pressAt, n = this.n;
    let t = this.any() ? P[0][b] : n > 0 && n < KB ? P[n][b] : null;
    if (this.keys() && P[KB][b] != null && !(t > P[KB][b])) t = P[KB][b];
    if (t == null || this.taken[b] >= t || this.G.clock() - t > (ms || 120)) return false;
    this.taken[b] = t; return true;
  },
  // a tap on this player's own part of the picture, as their press
  press(b) { this.G.press(b, this.any() ? null : this.n); },
  rumble(s, w, ms) { if (this.any()) this.G.rumble(s, w, ms, 0); else if (this.n) this.G.rumble(s, w, ms, this.n); }
};

// ---------------------------------------------------------------- tile maps: drawn into chunks once, copied after
// TileMap(w, h, ts): t (a kind a tile), flags[kind] (SOLID, ONEWAY, HURT, and the game's own from 16 up), paint(g,
// tx, ty, kind, map, px, py) to draw a tile into a chunk at px py (it may look at its neighbours; up to a tile over
// its edges is kept). build() makes every chunk (at a level's start), draw(g, camX, camY) copies the ones in view
// (a changed tile's chunk is drawn again). move(body, dx, dy, drop) moves a box (x, y: the middle of its bottom
// edge; w, h) through the solid tiles, one-way tiles holding it from above unless it drops.
const SOLID = 1, ONEWAY = 2, HURT = 4;
const LEFT = 1, RIGHT = 2, UP = 4, DOWN = 8;
const CHUNKS = [], SILS = [];                          // (chunk canvases, kept from level to level)
function TileMap(w, h, ts) {
  this.w = w; this.h = h; this.ts = ts || 16; this.t = new Uint8Array(w * h); this.flags = new Uint8Array(256);
  this.CS = 16; this.cw = Math.ceil(w / this.CS); this.ch = Math.ceil(h / this.CS);
  this.chunks = new Array(this.cw * this.ch).fill(null); this.dirty = new Uint8Array(this.cw * this.ch).fill(1);
  this.paint = null; this.outside = 1; this.hitX = 0; this.hitY = 0;
}
TileMap.prototype = {
  at(x, y) { return x < 0 || y < 0 || x >= this.w || y >= this.h ? (y >= this.h ? 0 : this.outside) : this.t[y * this.w + x]; },
  flag(x, y) { return this.flags[this.at(x, y)]; },
  set(x, y, k) {
    if (x < 0 || y < 0 || x >= this.w || y >= this.h) return;
    this.t[y * this.w + x] = k;
    const done = this.done || (this.done = new Int32Array(4));
    let n = 0;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {   // (its neighbours are drawn by it too)
      const cx = Math.floor((x + dx) / this.CS), cy = Math.floor((y + dy) / this.CS);
      if (cx < 0 || cy < 0 || cx >= this.cw || cy >= this.ch) continue;
      const i = cy * this.cw + cx; let seen = false; for (let q = 0; q < n; q++) if (done[q] === i) seen = true;
      if (seen) continue; done[n++] = i;
      if (this.chunks[i] && !this.dirty[i]) this.repaint(i, x, y); else this.dirty[i] = 1;
    }
  },
  // the tiles round (x, y) drawn again where they are in chunk i: a few tiles, not the chunk (no stall when a wall breaks)
  repaint(i, x, y) {
    const c = this.chunks[i], g = ctx(c); if (!g) return;
    const ts = this.ts, cx = i % this.cw, cy = (i / this.cw) | 0, x0 = cx * this.CS, y0 = cy * this.CS;
    const rx = (x - 1 - x0) * ts, ry = (y - 1 - y0) * ts;
    g.save(); g.beginPath(); g.rect(rx, ry, 3 * ts, 3 * ts); g.clip(); g.clearRect(rx, ry, 3 * ts, 3 * ts);
    if (this.paint) for (let ty = y - 2; ty <= y + 2; ty++) for (let tx = x - 2; tx <= x + 2; tx++) {
      if (tx < 0 || ty < 0 || tx >= this.w || ty >= this.h) continue;
      const k = this.t[ty * this.w + tx]; if (k) this.paint(g, tx, ty, k, this, (tx - x0) * ts, (ty - y0) * ts);
    }
    g.restore();
    if (this.sils) for (const col in this.sils) if (this.sils[col][i]) this.sils[col][i].stale = true;
  },
  // depth: the blocks' far faces, each chunk's shape in one dark colour, drawn smaller towards the middle of the view (k:
  // how far back, 0.03 to 0.08), before the tiles themselves, so a platform shows its side as the camera passes it
  drawDepth(g, camX, camY, vw, vh, k, col) {
    const S = this.CS * this.ts, mx = vw / 2, my = vh / 2, s = 1 - k, size = Math.ceil(S * s) + 1;
    if (!this.sils) this.sils = {};
    const sils = this.sils[col] || (this.sils[col] = []);   // (one set of shapes a colour: made once, kept)
    const cx0 = Math.max(0, Math.floor((camX + mx - mx / s) / S)), cy0 = Math.max(0, Math.floor((camY + my - my / s) / S));
    const cx1 = Math.min(this.cw - 1, Math.floor((camX + mx + (vw - mx) / s) / S)), cy1 = Math.min(this.ch - 1, Math.floor((camY + my + (vh - my) / s) / S));
    for (let cy = cy0; cy <= cy1; cy++) for (let cx = cx0; cx <= cx1; cx++) {
      const i = cy * this.cw + cx;
      if (this.dirty[i] || !this.chunks[i]) this.make(i);
      let sl = sils[i];
      if (!sl || sl.stale) {
        if (!sl) sl = sils[i] = SILS.pop() || mk(S, S);
        const sg = ctx(sl); if (!sg) continue;
        sg.globalCompositeOperation = "source-over"; sg.clearRect(0, 0, S, S); sg.drawImage(this.chunks[i], 0, 0);
        sg.globalCompositeOperation = "source-in"; sg.fillStyle = col; sg.fillRect(0, 0, S, S); sg.globalCompositeOperation = "source-over";
        sl.stale = false;
      }
      g.drawImage(sl, Math.round((cx * S - camX - mx) * s + mx), Math.round((cy * S - camY - my) * s + my), size, size);
    }
  },
  solidAt(px, py) { return (this.flag(Math.floor(px / this.ts), Math.floor(py / this.ts)) & SOLID) !== 0; },
  make(i) {
    let c = this.chunks[i];
    const S = this.CS * this.ts;
    if (!c) { c = this.chunks[i] = CHUNKS.pop() || mk(S, S); }
    const g = ctx(c); if (!g) return;
    g.clearRect(0, 0, S, S);
    const cx = i % this.cw, cy = (i / this.cw) | 0, x0 = cx * this.CS, y0 = cy * this.CS;
    if (this.paint) for (let y = y0 - 1; y <= y0 + this.CS; y++) for (let x = x0 - 1; x <= x0 + this.CS; x++) {
      if (x < 0 || y < 0 || x >= this.w || y >= this.h) continue;
      const k = this.t[y * this.w + x]; if (k) this.paint(g, x, y, k, this, (x - x0) * this.ts, (y - y0) * this.ts);
    }
    this.dirty[i] = 0;
  },
  build() { for (let i = 0; i < this.chunks.length; i++) this.make(i); },
  draw(g, camX, camY, vw, vh) {
    const S = this.CS * this.ts; vw = vw || 480; vh = vh || 270;
    const cx0 = Math.max(0, Math.floor(camX / S)), cy0 = Math.max(0, Math.floor(camY / S));
    const cx1 = Math.min(this.cw - 1, Math.floor((camX + vw - 1) / S)), cy1 = Math.min(this.ch - 1, Math.floor((camY + vh - 1) / S));
    for (let cy = cy0; cy <= cy1; cy++) for (let cx = cx0; cx <= cx1; cx++) {
      const i = cy * this.cw + cx;
      if (this.dirty[i] || !this.chunks[i]) this.make(i);
      if (this.chunks[i]) g.drawImage(this.chunks[i], cx * S - camX, cy * S - camY);
    }
  },
  free() {
    for (const c of this.chunks) if (c && CHUNKS.length < 48) CHUNKS.push(c);
    if (this.sils) for (const col in this.sils) for (const c of this.sils[col]) if (c && SILS.length < 64) SILS.push(c);
    this.chunks.fill(null); this.dirty.fill(1); this.sils = null;
  },
  // what's under a box, or touching it: the first tile with one of the flags, as its index (or -1)
  touch(b, mask, grow) {
    const ts = this.ts, e = grow || 0;
    const x0 = Math.floor((b.x - b.w / 2 - e) / ts), x1 = Math.floor((b.x + b.w / 2 + e - 0.01) / ts);
    const y0 = Math.floor((b.y - b.h - e) / ts), y1 = Math.floor((b.y + e - 0.01) / ts);
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (this.flag(x, y) & mask) { this.hitX = x; this.hitY = y; return y * this.w + x; }
    return -1;
  },
  ground(b, drop) {                                   // standing on something (solid, or a one-way tile unless dropping)?
    const ts = this.ts, y = Math.floor((b.y + 0.5) / ts);
    if (Math.abs(b.y - y * ts) > 0.5) return false;
    const x0 = Math.floor((b.x - b.w / 2) / ts), x1 = Math.floor((b.x + b.w / 2 - 0.01) / ts);
    for (let x = x0; x <= x1; x++) { const f = this.flag(x, y); if (f & SOLID || (f & ONEWAY && !drop)) return true; }
    return false;
  },
  move(b, dx, dy, drop) {
    const ts = this.ts, hw = b.w / 2;
    let hit = 0;
    // across, in steps no longer than half a tile (a dash can't pass through a wall)
    let left = dx;
    while (left !== 0) {
      const s = Math.abs(left) > ts / 2 ? Math.sign(left) * ts / 2 : left; left -= s;
      const nx = b.x + s, y0 = Math.floor((b.y - b.h) / ts), y1 = Math.floor((b.y - 0.01) / ts);
      if (s > 0) {
        const col = Math.floor((nx + hw - 0.01) / ts); let block = false;
        for (let y = y0; y <= y1; y++) if (this.flag(col, y) & SOLID) { block = true; this.hitX = col; this.hitY = y; break; }
        if (block) { b.x = col * ts - hw; hit |= RIGHT; left = 0; } else b.x = nx;
      } else {
        const col = Math.floor((nx - hw) / ts); let block = false;
        for (let y = y0; y <= y1; y++) if (this.flag(col, y) & SOLID) { block = true; this.hitX = col; this.hitY = y; break; }
        if (block) { b.x = (col + 1) * ts + hw; hit |= LEFT; left = 0; } else b.x = nx;
      }
    }
    // up and down
    left = dy;
    while (left !== 0) {
      const s = Math.abs(left) > ts / 2 ? Math.sign(left) * ts / 2 : left; left -= s;
      const ny = b.y + s, x0 = Math.floor((b.x - hw) / ts), x1 = Math.floor((b.x + hw - 0.01) / ts);
      if (s > 0) {
        const row = Math.floor((ny - 0.01) / ts), top = row * ts; let block = false;
        if (b.y <= top + 0.01 || row !== Math.floor((b.y - 0.01) / ts)) {
          for (let x = x0; x <= x1; x++) { const f = this.flag(x, row); if (f & SOLID || (f & ONEWAY && !drop && b.y <= top + 0.01)) { block = true; this.hitX = x; this.hitY = row; break; } }
        }
        if (block) { b.y = top; hit |= DOWN; left = 0; } else b.y = ny;
      } else {
        const row = Math.floor((ny - b.h) / ts); let block = false;
        for (let x = x0; x <= x1; x++) if (this.flag(x, row) & SOLID) { block = true; this.hitX = x; this.hitY = row; break; }
        if (block) { b.y = (row + 1) * ts + b.h; hit |= UP; left = 0; } else b.y = ny;
      }
    }
    return hit;
  }
};

// ---------------------------------------------------------------- sprites: pixel art from rows of characters
// art(rows, pal): each character a colour from pal (".", " " clear), a canvas. sheet(frames, pal, {ax, ay}) keeps
// each frame facing right and left, and as a flash (white, or o.flash), with an anchor (feet in the middle by
// default). put(g, sheet, frame, x, y, face, flash) draws one at whole pixels.
function art(rows, pal) {
  let w = 0; for (const r of rows) w = Math.max(w, r.length);
  const c = mk(w, rows.length), g = ctx(c); if (!g) return c;
  let last = null;
  for (let y = 0; y < rows.length; y++) for (let x = 0; x < rows[y].length; x++) {
    const ch = rows[y][x]; if (ch === "." || ch === " ") continue;
    const col = pal[ch]; if (!col) continue;
    if (col !== last) { g.fillStyle = col; last = col; }
    g.fillRect(x, y, 1, 1);
  }
  return c;
}
function flip(src) { const c = mk(src.width, src.height), g = ctx(c); if (g) { g.translate(src.width, 0); g.scale(-1, 1); g.drawImage(src, 0, 0); } return c; }
// a card, a tile or a coin turning over: k from 0 (its back up) to 1 (its front up), drawn with its middle at cx cy,
// narrowed as it turns (whole columns: no smoothing) and lifted a little at the half-way; nothing made, two copies at
// most. lift: pixels it rises at the half-way (2); dim: a picture of the same size laid over the turning half to
// darken it (or null)
function turn(g, back, front, k, cx, cy, lift, dim) {
  k = k < 0 ? 0 : k > 1 ? 1 : k;
  const src = k < 0.5 ? back : front, w = src.width, h = src.height, s = Math.abs(Math.cos(k * Math.PI));
  const dw = Math.max(1, Math.round(w * s) & ~1 || 1), up = Math.round(Math.sin(k * Math.PI) * (lift == null ? 2 : lift));
  const x = Math.round(cx - dw / 2), y = Math.round(cy - h / 2) - up;
  g.drawImage(src, 0, 0, w, h, x, y, dw, h);
  if (dim && k > 0.02 && k < 0.98) { g.globalAlpha = 0.45 * (1 - s); g.drawImage(dim, 0, 0, w, h, x, y, dw, h); g.globalAlpha = 1; }
}
function silhouette(src, col) {
  const c = mk(src.width, src.height), g = ctx(c); if (!g) return c;
  g.drawImage(src, 0, 0); g.globalCompositeOperation = "source-in"; g.fillStyle = col || "#fff"; g.fillRect(0, 0, c.width, c.height); return c;
}
function outline(src, col) {                         // a 1-pixel edge round it (a sprite that must stand out)
  const c = mk(src.width + 2, src.height + 2), g = ctx(c); if (!g) return c;
  const s = silhouette(src, col || "#000");
  for (const [dx, dy] of [[0, 1], [2, 1], [1, 0], [1, 2]]) g.drawImage(s, dx, dy);
  g.drawImage(src, 1, 1); return c;
}
function sheet(frames, pal, o) {
  o = o || {};
  const r = frames.map(f => f.getContext ? f : art(f, pal));
  const s = { r, l: r.map(flip), fr: null, fl: null, w: r[0].width, h: r[0].height };
  s.fr = r.map(c => silhouette(c, o.flash || "#fff")); s.fl = s.fr.map(flip);
  s.ax = o.ax == null ? s.w >> 1 : o.ax; s.ay = o.ay == null ? s.h : o.ay;
  return s;
}
function put(g, s, f, x, y, face, flash) {
  f = f % s.r.length;
  const img = flash ? (face < 0 ? s.fl[f] : s.fr[f]) : (face < 0 ? s.l[f] : s.r[f]);
  g.drawImage(img, Math.round(x - (face < 0 ? s.w - s.ax : s.ax)), Math.round(y - s.ay));
}

// ---------------------------------------------------------------- backgrounds that scroll at their own pace
// Layer(w, h, paint(g, w, h), {k: how fast it moves with the camera across (0 far … 1 near), ky: and up and down, y})
// is drawn once into a strip w wide that repeats across; draw(g, camX, camY, vw) copies it into view.
function Layer(w, h, paint, o) {
  o = o || {};
  this.w = w; this.h = h; this.k = o.k == null ? 0.5 : o.k; this.ky = o.ky || 0; this.y = o.y || 0; this.c = mk(w, h);
  const g = ctx(this.c); if (g && paint) paint(g, w, h);
}
Layer.prototype.draw = function (g, camX, camY, vw) {
  vw = vw || 480;
  let x = -((camX * this.k) % this.w); if (x > 0) x -= this.w;
  x = Math.round(x); const y = Math.round(this.y - (camY || 0) * this.ky);
  for (; x < vw; x += this.w) g.drawImage(this.c, x, y);
};
// still water: the strip of the picture above y (h high) mirrored under it, faded, in slices that sway with t
function reflect(g, x, y, w, h, alpha, t) {
  const c = g.canvas, W = c.width, H = c.height;
  x = Math.max(0, Math.round(x)); w = Math.min(W - x, Math.round(w)); y = Math.round(y); h = Math.min(Math.round(h), y, H - y);
  if (w <= 0 || h <= 0) return;
  g.save(); g.globalAlpha = alpha;
  for (let r = 0; r < h; r += 4) {
    const sh = Math.min(4, h - r), dx = t == null ? 0 : Math.round(Math.sin(t * 2.2 + (y + r) * 0.45) * (1 + r / 12));
    g.drawImage(c, x, y - r - sh, w, sh, x + dx, y + r, w, sh);   // (each slice flipped as a whole: close enough, and cheap)
  }
  g.restore();
}
// a sky, top to bottom through the colours given (a picture, drawn once)
function gradient(w, h, stops) {
  const c = mk(w, h), g = ctx(c); if (!g) return c;
  const gr = g.createLinearGradient(0, 0, 0, h); stops.forEach((s, i) => gr.addColorStop(i / Math.max(1, stops.length - 1), s));
  g.fillStyle = gr; g.fillRect(0, 0, w, h); return c;
}

// ---------------------------------------------------------------- particles: a fixed pool, drawn from a sheet of dots
// dots(colours) makes the sheet once: each colour at four strengths and three sizes. Particles(max, dots): emit(x, y,
// n, {c: a colour's place or a list of them, v: speed, a: direction (radians), sp: spread, life, g: gravity, drag,
// s: size 1-3, up: added upward speed, bright: drawn over the dark}); step(dt); draw(g, camX, camY, bright).
// k (the share of each burst made) and cap (how many at once) follow the tier.
function dots(cols) {
  const c = mk(48, cols.length * 4), g = ctx(c);
  if (g) cols.forEach((col, i) => { g.fillStyle = col; [1, 0.72, 0.46, 0.22].forEach((a, k) => { g.globalAlpha = a; for (let s = 1; s <= 3; s++) g.fillRect(k * 12 + (s - 1) * 4, i * 4, s, s); }); g.globalAlpha = 1; });
  return { c, n: cols.length, cols };
}
function Particles(max, d) {
  this.max = max; this.cap = max; this.k = 1; this.dots = d; this.next = 0; this.alive = 0;
  const F = () => new Float32Array(max);
  this.x = F(); this.y = F(); this.vx = F(); this.vy = F(); this.life = F(); this.full = F(); this.gr = F(); this.drag = F();
  this.c = new Uint8Array(max); this.s = new Uint8Array(max); this.br = new Uint8Array(max);
}
Particles.prototype = {
  emit(x, y, n, o) {
    let m = n * this.k; m = Math.floor(m) + (Math.random() < m - Math.floor(m) ? 1 : 0);
    const cap = Math.min(this.cap, this.max), v = o.v == null ? 60 : o.v, a = o.a == null ? -Math.PI / 2 : o.a, sp = o.sp == null ? Math.PI * 2 : o.sp;
    for (let k = 0; k < m; k++) {
      if (this.next >= cap) this.next = 0;
      const i = this.next; this.next = (this.next + 1) % cap;
      const ang = a + (Math.random() - 0.5) * sp, spd = v * (0.45 + Math.random() * 0.55);
      this.x[i] = x + (o.r ? (Math.random() - 0.5) * o.r * 2 : 0); this.y[i] = y + (o.r ? (Math.random() - 0.5) * o.r : 0);
      this.vx[i] = Math.cos(ang) * spd; this.vy[i] = Math.sin(ang) * spd - (o.up || 0);
      const life = (o.life || 0.6) * (0.7 + Math.random() * 0.6); this.life[i] = life; this.full[i] = life;
      this.gr[i] = o.g == null ? 0 : o.g; this.drag[i] = o.drag || 0;
      const c = o.c == null ? 0 : typeof o.c === "number" ? o.c : o.c[(Math.random() * o.c.length) | 0];
      this.c[i] = c; this.s[i] = o.s || 1 + ((Math.random() * 2) | 0); this.br[i] = o.bright ? 1 : 0;
    }
  },
  step(dt) {
    let alive = 0;
    for (let i = 0; i < this.max; i++) {
      if (this.life[i] <= 0) continue;
      this.life[i] -= dt; if (this.life[i] <= 0) continue;
      alive++;
      this.vy[i] += this.gr[i] * dt;
      if (this.drag[i]) { const d = Math.max(0, 1 - this.drag[i] * dt); this.vx[i] *= d; this.vy[i] *= d; }
      this.x[i] += this.vx[i] * dt; this.y[i] += this.vy[i] * dt;
    }
    this.alive = alive;
  },
  clear() { this.life.fill(0); this.alive = 0; },
  draw(g, camX, camY, bright, vw, vh) {
    const D = this.dots.c, b = bright ? 1 : 0; vw = vw || 480; vh = vh || 270;
    for (let i = 0; i < this.max; i++) {
      if (this.life[i] <= 0 || this.br[i] !== b) continue;
      const x = Math.round(this.x[i] - camX), y = Math.round(this.y[i] - camY); if (x < -4 || y < -4 || x > vw || y > vh) continue;
      const f = this.life[i] / this.full[i], k = f > 0.6 ? 0 : f > 0.35 ? 1 : f > 0.15 ? 2 : 3, s = this.s[i];
      g.drawImage(D, k * 12 + (s - 1) * 4, this.c[i] * 4, s, s, x, y, s, s);
    }
  }
};

// ---------------------------------------------------------------- light: the dark, with holes cut for the lights
// Light(G): a small map of the dark (half the screen's size on the full tier, a quarter on light), filled each frame,
// a soft hole cut where each light is, then laid over the world; coloured glows are added on top of that. On the
// full tier the holes are in dithered steps and the map is drawn crisp (the pixel look); on light it's smoothed.
// begin(fill), cut(sx, sy, r, k) (screen pixels; k how strong), end(g); glows: glowOf(r, rgb, a) once, then
// glowBegin(g), glow(g, sx, sy, sprite, a) (as many as the tier allows a frame), glowEnd(g); pulse(x, y, r, life,
// glow) a burst of light in the world (pulses(camX, camY) cuts them, pulseGlows(g, camX, camY) adds their colour).
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
function holeOf(r, dither) {
  const s = r * 2, c = mk(s, s), g = ctx(c); if (!g) return c;
  const id = g.createImageData(s, s), u = new Uint32Array(id.data.buffer), r0 = r * 0.4;
  for (let y = 0; y < s; y++) for (let x = 0; x < s; x++) {
    const d = Math.sqrt((x + 0.5 - r) * (x + 0.5 - r) + (y + 0.5 - r) * (y + 0.5 - r));
    let a = d <= r0 ? 1 : d >= r ? 0 : 1 - (d - r0) / (r - r0); a = a * a * (3 - 2 * a);
    if (dither) { const q = a * 6, f = Math.floor(q); a = Math.min(6, f + ((q - f) * 16 > BAYER[(y & 3) * 4 + (x & 3)] + 0.5 ? 1 : 0)) / 6; }
    u[y * s + x] = ((Math.round(a * 255) << 24) | 0xffffff) >>> 0;
  }
  g.putImageData(id, 0, 0); return c;
}
function glowOf(r, rgb, maxA) {
  const s = r * 2, c = mk(s, s), g = ctx(c); if (!g) return c;
  const id = g.createImageData(s, s), u = new Uint32Array(id.data.buffer), base = (rgb[2] << 16 | rgb[1] << 8 | rgb[0]) >>> 0;
  for (let y = 0; y < s; y++) for (let x = 0; x < s; x++) {
    const d = Math.sqrt((x + 0.5 - r) * (x + 0.5 - r) + (y + 0.5 - r) * (y + 0.5 - r)) / r;
    let a = 1 - Math.min(1, d); a = a * a; const q = a * 5, f = Math.floor(q), lv = Math.min(5, f + ((q - f) * 16 > BAYER[(y & 3) * 4 + (x & 3)] + 0.5 ? 1 : 0));
    u[y * s + x] = ((Math.round(lv / 5 * maxA * 255) << 24) | base) >>> 0;
  }
  g.putImageData(id, 0, 0); return c;
}
function Light(G) {
  this.G = G; this.scale = 0; this.c = null; this.g = null; this.holes = []; this.fill = ""; this.used = 0; this.cutN = 0;
  this.P = []; for (let i = 0; i < 12; i++) this.P.push({ on: false, x: 0, y: 0, r: 0, t: 0, life: 1, glow: null });
  this.size(G.tier.light);
}
Light.prototype = {
  size(scale) {
    if (scale === this.scale && this.c) return;
    this.scale = scale; this.w = Math.ceil(this.G.w / scale); this.h = Math.ceil(this.G.h / scale);
    this.c = mk(this.w, this.h); this.g = ctx(this.c); this.holes = []; this.fill = ""; this.dither = scale <= 2;
    for (let r = 2; r <= 150 / scale; r += 2) this.hole(r);       // (made now, not mid-game)
  },
  hole(r) { r = Math.max(2, Math.min(76, Math.round(r / 2) * 2)); return this.holes[r] || (this.holes[r] = holeOf(r, this.dither)); },
  // fill: the dark's colour. A see-through fill lays over the last frame's map (the dark builds up where no light has
  // been, and a light that moves leaves a moment of glow behind); fresh: clear it first, so the dark is the fill's own
  begin(fill, fresh) {
    const g = this.g; if (!g) return;
    g.globalCompositeOperation = "source-over";
    if (fresh) g.clearRect(0, 0, this.w, this.h);
    if (fill !== this.fill) { g.fillStyle = fill; this.fill = fill; }
    g.fillRect(0, 0, this.w, this.h);
    g.globalCompositeOperation = "destination-out"; this.cutN = 0;
  },
  cut(sx, sy, r, k) {
    const g = this.g; if (!g) return;
    const s = this.scale, x = sx / s, y = sy / s, hr = r / s;
    if (x < -hr || y < -hr || x > this.w + hr || y > this.h + hr) return;
    const h = this.hole(hr);
    if (k != null && k < 1) g.globalAlpha = Math.max(0, k);
    g.drawImage(h, Math.round(x - h.width / 2), Math.round(y - h.height / 2));
    if (k != null && k < 1) g.globalAlpha = 1;
    this.cutN++;
  },
  end(g) {
    if (!this.g) return;
    this.g.globalCompositeOperation = "source-over";
    if (!this.dither) g.imageSmoothingEnabled = true;
    g.drawImage(this.c, 0, 0, this.w, this.h, 0, 0, this.w * this.scale, this.h * this.scale);
    g.imageSmoothingEnabled = false;
  },
  glowBegin(g) { g.globalCompositeOperation = "lighter"; this.used = 0; },
  glow(g, sx, sy, spr, a) {
    if (this.used >= this.G.tier.glows || !spr) return;
    const hw = spr.width >> 1, hh = spr.height >> 1;
    if (sx < -hw || sy < -hh || sx > this.G.w + hw || sy > this.G.h + hh) return;
    this.used++;
    if (a != null && a < 1) g.globalAlpha = Math.max(0, a);
    g.drawImage(spr, Math.round(sx - hw), Math.round(sy - hh));
    if (a != null && a < 1) g.globalAlpha = 1;
  },
  glowEnd(g) { g.globalCompositeOperation = "source-over"; g.globalAlpha = 1; },
  pulse(x, y, r, life, glow) {
    let q = null; for (const p of this.P) if (!p.on) { q = p; break; } if (!q) q = this.P[0];
    q.on = true; q.x = x; q.y = y; q.r = r; q.t = 0; q.life = life || 0.4; q.glow = glow || null;
  },
  step(dt) { for (const p of this.P) if (p.on && (p.t += dt) >= p.life) p.on = false; },
  pulses(camX, camY) { for (const p of this.P) if (p.on) this.cut(p.x - camX, p.y - camY, p.r * (0.4 + 0.6 * (1 - p.t / p.life)), 1); },
  pulseGlows(g, camX, camY) { for (const p of this.P) if (p.on && p.glow) this.glow(g, p.x - camX, p.y - camY, p.glow, 1 - p.t / p.life); },
  clear() { for (const p of this.P) p.on = false; }
};

// ---------------------------------------------------------------- shade: the world lit in colour, for the richer looks
// Where Light cuts holes in one dark, Shade is a picture of the light itself, at half the screen's size, and the world is
// multiplied by it: a warm lamp warms the floor under it, the dark can be blue, and a wall throws a shadow its own shape.
// What stands still is baked once by the game into a canvas of its own (at half size: bake(w, h, dark, paint)) and copied
// in; what moves is added each frame. fan(x, y, a, half, range, stop) is how far light gets from a point, as points round
// it (a: which way, half: how wide each side, Math.PI for all round; stop(x, y): true where it's stopped; past: how far
// into what stopped it, so a wall's face is lit). pool(g, x, y, pts, r, rgb, k) fills one with light fading out to r.
function fan(x, y, a, half, range, stop, past, n) {
  n = n || Math.max(8, Math.round(half * 40)); const pts = new Float32Array(n * 2 + 2), all = half >= Math.PI, st = 3; past = past || 0;
  for (let i = 0; i <= n; i++) {
    const t = a - half + 2 * half * i / n, c = Math.cos(t), s = Math.sin(t); let d = 0;
    while (d < range && !stop(x + c * (d + st), y + s * (d + st))) d += st;
    if (d < range) while (!stop(x + c * (d + 0.5), y + s * (d + 0.5))) d += 0.5;   // (to half a pixel: a flat wall's edge stays flat)
    d = Math.min(range, d < range ? d + past : d); pts[i * 2] = c * d; pts[i * 2 + 1] = s * d;
  }
  pts.all = all; return pts;
}
const FADES = new Map();
function fadeOf(g, r, rgb) {                         // (one gradient a size and a colour, moved to where it's wanted)
  const key = r + "," + rgb.join(); let f = FADES.get(key); if (f) return f;
  f = g.createRadialGradient(0, 0, 0, 0, 0, r); const c = "rgba(" + rgb.join() + ",";
  for (const [p, a] of [[0, 1], [0.15, 0.93], [0.35, 0.72], [0.55, 0.46], [0.75, 0.22], [0.9, 0.07], [1, 0]]) f.addColorStop(p, c + a + ")");
  if (FADES.size > 60) FADES.clear(); FADES.set(key, f); return f;
}
function pool(g, x, y, pts, r, rgb, k) {
  g.save(); g.translate(x, y); g.fillStyle = fadeOf(g, r, rgb); if (k != null) g.globalAlpha = Math.max(0, Math.min(1, k));
  g.beginPath(); if (pts) { if (!pts.all) g.moveTo(0, 0); else g.moveTo(pts[0], pts[1]); for (let i = pts.all ? 2 : 0; i < pts.length; i += 2) g.lineTo(pts[i], pts[i + 1]); } else g.arc(0, 0, r, 0, Math.PI * 2);
  g.closePath(); g.fill(); g.restore();
}
function Shade(G) { this.G = G; this.w = Math.ceil(G.w / 2) + 2; this.h = Math.ceil(G.h / 2) + 2; this.c = mk(this.w, this.h); this.g = ctx(this.c); }
Shade.prototype = {
  // a level's light that stands still, w × h of the world: the dark's colour, then what paint(g) adds (in world pixels)
  bake(c, w, h, dark, paint) {
    if (!c || c.width !== Math.ceil(w / 2) || c.height !== Math.ceil(h / 2)) c = mk(Math.ceil(w / 2), Math.ceil(h / 2));
    const g = ctx(c); if (!g) return c;
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = "source-over"; g.fillStyle = dark; g.fillRect(0, 0, c.width, c.height);
    g.setTransform(0.5, 0, 0, 0.5, 0, 0); g.globalCompositeOperation = "lighter"; paint(g); g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = "source-over"; return c;
  },
  // this frame's: the baked light under the camera, then what's drawn on the canvas it gives back (in world pixels)
  begin(base, camX, camY, dark) {
    const g = this.g; this.ox = camX & 1; this.oy = camY & 1;
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = "source-over"; g.fillStyle = dark; g.fillRect(0, 0, this.w, this.h);
    g.drawImage(base, -(camX >> 1), -(camY >> 1));
    g.setTransform(0.5, 0, 0, 0.5, -(camX >> 1), -(camY >> 1)); g.globalCompositeOperation = "lighter"; return g;
  },
  end(g) {                                           // over the world
    g.globalCompositeOperation = "multiply"; g.imageSmoothingEnabled = true;
    g.drawImage(this.c, -this.ox, -this.oy, this.w * 2, this.h * 2);
    g.imageSmoothingEnabled = false; g.globalCompositeOperation = "source-over";
  }
};
// ---------------------------------------------------------------- solids: things with height, turned any way and lit
// A ship, a rock, a machine seen from above: new Solid(parts, {mats, size, k, n, sun}) works out its height and what it's
// made of once, on a fine grid, then paints it at n angles with the light always from the same side, so that a ship going
// round shows a different flank to the sun. Work it ahead of time with step(ms) (about that long, true once it's all done)
// or step(ms, i) for one angle; turn(i) paints one at once. draw(g, a, x, y, alpha) puts it there facing a.
//   parts, in the thing's own units, x forward; the higher one shows where two meet:
//     {m, p: [[x, y]...], z, e, b, round}   a shape of material m: z high in the middle, e at its edge, rising over b units
//                                           in from it (round: as a dome does, not a slope); two: 1 the same again across y
//     {m, x, y, r, z, e, round}             a disc (ry: its other half-width)
//     {m, l: [[x, y], [x, y]...], w, z}     a line w wide laid over what's there (z: raised that much; under 0: a groove)
//     {f(x, y) -> [height, m] or null, box: [x0, y0, x1, y1]}   anything else
//   mats: [[dark ... light] colours, {glow: 1: its own light, always the last colour; shine: how much it glints; flat}]...
//   size: the picture's side in pixels; k: pixels to a unit; n: how many angles; sun: where the light is (radians, on the
//   screen; -2.3: the top left), high: how far up it stands; line: the outline's colour (bare: none); first, kept: only so
//   many of the angles, from that one (a ship that only sways)
const abgrOf = h => { const v = parseInt(h.slice(1), 16); return (0xff000000 | (v & 255) << 16 | (v >> 8 & 255) << 8 | v >> 16 & 255) >>> 0; };
function Solid(parts, o) {
  this.S = o.size; this.k = o.k || 1; this.n = o.n || 32; this.first = o.first || 0; this.left = o.kept || this.n; this.done = new Uint8Array(this.left); this.sun = o.sun == null ? -2.3 : o.sun; this.high = o.high || 0.75;
  this.mats = o.mats.map(m => ({ c: (Array.isArray(m[0]) ? m[0] : [m[0]]).map(abgrOf), glow: (m[1] || {}).glow || 0, shine: (m[1] || {}).shine || 0, flat: (m[1] || {}).flat || 0 })); this.line = abgrOf(o.line || "#06040c"); this.bare = !!o.bare;
  this.cols = Math.min(this.left, Math.floor(2048 / this.S) || 1); this.c = mk(this.S * this.cols, this.S * Math.ceil(this.left / this.cols)); this.g = ctx(this.c); this.hit = null; this.parts = o.parts || parts; this.H = null; this.o = o; this.w = null; this.at = -1;
}
const edgesOf = (L, f) => { const a = new Float64Array(L.length * 2); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; L.forEach((v, i) => { const x = v[0], y = f * v[1]; a[i * 2] = x; a[i * 2 + 1] = y; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }); return { a, x0, y0, x1, y1 }; };
function near2(x, y, a, shut) { let m = 1e18; const n = a.length; for (let i = shut ? 0 : 2; i < n; i += 2) { const j = (i || n) - 2, ax = a[j], ay = a[j + 1], dx = a[i] - ax, dy = a[i + 1] - ay; let t = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1); t = t < 0 ? 0 : t > 1 ? 1 : t; const u = x - ax - dx * t, v = y - ay - dy * t, d = u * u + v * v; if (d < m) m = d; } return m; }
function within(x, y, a) { let s = false; for (let i = 0, j = a.length - 2; i < a.length; j = i, i += 2) if ((a[i + 1] > y) !== (a[j + 1] > y) && x < (a[j] - a[i]) * (y - a[i + 1]) / (a[j + 1] - a[i + 1]) + a[i]) s = !s; return s; }
const riseOf = (P, d) => { const e = P.e == null ? P.z * 0.35 : P.e; if (!P.b) return P.z; let t = Math.min(1, d / P.b); if (P.round) t = Math.sqrt(1 - (1 - t) * (1 - t)); return e + (P.z - e) * t; };
Solid.prototype = {
  // the grid: how high it is at each point, and what's there; a rest after each row
  *shaping() {
    const R = this.S / 2 / this.k + 0.5, q = this.o.fine || (this.k >= 1.6 ? 3 : 4), N = Math.ceil(R * 2 * q), H = new Float32Array(N * N).fill(-1), M = new Uint8Array(N * N);
    for (const P of this.parts) for (let two = 0; two < (P.two ? 2 : 1); two++) {
      const f = two ? -1 : 1, O = P.p || P.l ? edgesOf(P.p || P.l, f) : null, w = (P.w || 0.5) / 2, ry = P.ry || P.r, cy = f * (P.y || 0), cx = P.x || 0, top = Math.max(P.z || 0, P.e || 0) + 1e-6, e = P.e == null ? P.z * 0.35 : P.e;
      const b = P.f ? P.box || [-R, -R, R, R] : P.l ? [O.x0 - w, O.y0 - w, O.x1 + w, O.y1 + w] : P.p ? [O.x0, O.y0, O.x1, O.y1] : [cx - P.r, cy - ry, cx + P.r, cy + ry];
      const i0 = Math.max(0, Math.floor((b[0] + R) * q)), j0 = Math.max(0, Math.floor((b[1] + R) * q)), i1 = Math.min(N - 1, Math.ceil((b[2] + R) * q)), j1 = Math.min(N - 1, Math.ceil((b[3] + R) * q));
      for (let j = j0; j <= j1; j++) {
        const y = (j + 0.5) / q - R;
        for (let i = i0; i <= i1; i++) {
          const at = j * N + i, x = (i + 0.5) / q - R; let h;
          if (P.f) { const v = P.f(x, y); if (v && v[0] > H[at]) { H[at] = v[0]; M[at] = v[1]; } continue; }
          if (P.l) { if (H[at] >= 0 && Math.sqrt(near2(x, y, O.a, false)) <= w) { H[at] = Math.max(0, H[at] + (P.z || 0)); if (P.m != null) M[at] = P.m; } continue; }
          if (H[at] > top) continue;
          if (P.p) { if (!within(x, y, O.a)) continue; h = riseOf(P, P.b ? Math.sqrt(near2(x, y, O.a, true)) : 0); }
          else { const u = (x - cx) / P.r, v = (y - cy) / ry, d = Math.sqrt(u * u + v * v); if (d > 1) continue; h = P.round ? e + (P.z - e) * Math.sqrt(1 - d * d) : P.b ? riseOf(P, (1 - d) * Math.min(P.r, ry)) : P.z; }
          if (h > H[at]) { H[at] = h; M[at] = P.m; }
        }
        yield;
      }
    }
    // how the ground slopes at each point, and how deep in a corner it lies
    const U = new Float32Array(N * N), V = new Float32Array(N * N), A = new Float32Array(N * N), s = Math.max(1, Math.round(q / this.k * 0.6)), w = Math.max(2, Math.round(q * 1.3 / Math.min(1.5, this.k))), ox = [], oy = []; for (let a = 0; a < 8; a++) { ox.push(Math.round(Math.cos(a * 0.785) * w)); oy.push(Math.round(Math.sin(a * 0.785) * w)); }
    const h = (i, j, z) => { const v = i < 0 || j < 0 || i >= N || j >= N ? -1 : H[j * N + i]; return v < 0 ? z - 0.8 : v; };
    for (let j = 0; j < N; j++) {
      for (let i = 0; i < N; i++) { const at = j * N + i, z = H[at]; if (z < 0) continue; U[at] = (h(i - s, j, z) - h(i + s, j, z)) * q / (2 * s); V[at] = (h(i, j - s, z) - h(i, j + s, z)) * q / (2 * s); let o = 0; for (let a = 0; a < 8; a++) { const d = h(i + ox[a], j + oy[a], z) - z; if (d > 0) o += d > 1.5 ? 1.5 : d; } A[at] = Math.min(0.5, o * 0.09); }
      yield;
    }
    this.N = N; this.q = q; this.R = R; this.M = M; this.U = U; this.V = V; this.A = A; this.H = H;
  },
  *painting(i) {
    if (!this.g) { this.done[i] = 1; this.left--; return; }
    if (!this.H) yield* this.shaping();
    const { S, k, N, q, R, H, M, U, V, A, mats } = this, id = this.g.createImageData(S, S), out = new Uint32Array(id.data.buffer), th = (i + this.first) / this.n * Math.PI * 2, co = Math.cos(th), si = Math.sin(th), cnt = new Uint8Array(mats.length), full = new Uint8Array(S * S);
    const lz = this.high, lr = Math.sqrt(Math.max(0, 1 - lz * lz)), lx = Math.cos(this.sun) * lr, ly = Math.sin(this.sun) * lr;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        let n = 0, nu = 0, nv = 0, ao = 0, m = 0, best = 0; cnt.fill(0);
        for (let s = 0; s < 4; s++) {
          const dx = (x + (s & 1 ? 0.75 : 0.25) - S / 2) / k, dy = (y + (s & 2 ? 0.75 : 0.25) - S / 2) / k, a = ((dx * co + dy * si + R) * q) | 0, b = ((-dx * si + dy * co + R) * q) | 0; if (a < 0 || b < 0 || a >= N || b >= N) continue;
          const at = b * N + a; if (H[at] < 0) continue; n++; nu += U[at]; nv += V[at]; ao += A[at]; const w = cnt[M[at]] += mats[M[at]].glow ? 2 : 1; if (w > best) { best = w; m = M[at]; }
        }
        if (n < 2) continue; nu /= n; nv /= n; ao /= n;
        const F = mats[m], C = F.c, o = y * S + x; full[o] = 1; if (F.glow) { out[o] = C[C.length - 1]; continue; }
        const sx = nu * co - nv * si, sy = nu * si + nv * co, l = Math.sqrt(sx * sx + sy * sy + 1), d = F.flat ? 0.62 : (sx * lx + sy * ly + lz) / l; let v = 0.12 + 0.8 * Math.max(0, d) - ao;
        if (F.shine) { const hz = (1 + lz) / 2, hx = lx / 2, hy = ly / 2, hl = Math.sqrt(hx * hx + hy * hy + hz * hz), sp = Math.max(0, (sx * hx + sy * hy + hz) / (l * hl)); v += F.shine * Math.pow(sp, 24) * (l > 1.12 ? 1 : 0.25); }
        const f = Math.max(0, Math.min(C.length - 0.01, v * C.length)), w = f | 0; out[o] = C[Math.min(C.length - 1, w + ((f - w) * 16 > 11 + BAYER[(y & 3) * 4 + (x & 3)] * 0.33 ? 1 : 0))];
      }
      yield;
    }
    if (!this.bare) for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const o = y * S + x; if (!full[o] && ((x && full[o - 1]) || (x < S - 1 && full[o + 1]) || (y && full[o - S]) || (y < S - 1 && full[o + S]))) out[o] = this.line; }
    this.g.putImageData(id, i % this.cols * S, Math.floor(i / this.cols) * S); this.done[i] = 1; if (!--this.left) this.H = this.M = this.U = this.V = this.A = null;   // (every angle's there: the grid can go)
  },
  step(ms, i) {
    const t = performance.now();
    do { if (i == null ? !this.left : this.done[i]) return true; if (!this.w) { this.at = i == null ? this.done.indexOf(0) : i; this.w = this.painting(this.at); } if (this.w.next().done) this.w = null; } while (performance.now() - t < ms);
    return i == null ? !this.left : !!this.done[i];
  },
  finish() { if (this.w) { while (!this.w.next().done); this.w = null; } },
  shape() { this.finish(); if (!this.H && this.left) for (const w = this.shaping(); !w.next().done;); },
  turn(i) { if (this.done[i]) return; this.finish(); if (!this.done[i]) for (const w = this.painting(i); !w.next().done;); },
  all() { for (let i = 0; this.left; i++) this.turn(i); return this; },
  frame(a) { const n = this.n; return Math.max(0, Math.min(this.done.length - 1, ((Math.round(a / (Math.PI * 2) * n) % n) + n) % n - this.first)); },
  draw(g, a, x, y, alpha) { const i = this.frame(a), S = this.S; if (!this.done[i]) this.turn(i); if (alpha != null) g.globalAlpha = alpha; g.drawImage(this.c, i % this.cols * S, Math.floor(i / this.cols) * S, S, S, Math.round(x - S / 2), Math.round(y - S / 2), S, S); if (alpha != null) g.globalAlpha = 1; }
};

// ---------------------------------------------------------------- puffs: smoke, dust and steam
// Puffs(max, colours): a fixed pool of soft clouds, drawn from discs made once. emit(x, y, {c, r, to, life, vx, vy, a,
// drag}): from r across to `to`, thinning out from a. As Particles, k and cap follow the look (tier(t)).
function Puffs(max, colours) {
  this.max = max; this.cap = max; this.k = 1; this.n = 0; this.at = 0; this.P = new Float32Array(max * 10); this.on = new Uint8Array(max);
  this.S = colours.map(h => { const v = parseInt(h.slice(1), 16), rgb = [v >> 16 & 255, v >> 8 & 255, v & 255], L = []; for (let r = 2; r <= 16; r += 2) L.push(softOf(r, rgb)); return L; });
}
function softOf(r, rgb) {
  const c = mk(r * 2, r * 2), g = ctx(c); if (!g) return c;
  const f = g.createRadialGradient(r, r, 0, r, r, r), s = "rgba(" + rgb.join() + ","; f.addColorStop(0, s + "1)"); f.addColorStop(0.5, s + "0.62)"); f.addColorStop(1, s + "0)");
  g.fillStyle = f; g.fillRect(0, 0, r * 2, r * 2); return c;
}
Puffs.prototype = {
  tier(t) { this.k = t.extras ? 1 : 0.5; this.cap = Math.min(this.max, t.extras ? this.max : this.max >> 1); },
  emit(x, y, o) {
    if (this.k < 1 && (this.skip = !this.skip)) return;
    const i = this.at % this.cap, q = i * 10, P = this.P; this.at = i + 1; this.on[i] = 1;
    P[q] = x; P[q + 1] = y; P[q + 2] = o.vx || 0; P[q + 3] = o.vy || 0; P[q + 4] = 0; P[q + 5] = o.life || 0.6; P[q + 6] = o.r || 2; P[q + 7] = o.to || 8; P[q + 8] = o.a == null ? 0.5 : o.a; P[q + 9] = o.c || 0;
  },
  step(dt) {
    const P = this.P, f = Math.exp(-2.5 * dt); let n = 0;
    for (let i = 0; i < this.max; i++) if (this.on[i]) { const q = i * 10; if ((P[q + 4] += dt) >= P[q + 5]) { this.on[i] = 0; continue; } P[q] += P[q + 2] * dt; P[q + 1] += P[q + 3] * dt; P[q + 2] *= f; P[q + 3] *= f; n++; }
    this.n = n;
  },
  clear() { this.on.fill(0); this.n = 0; },
  draw(g, cx, cy) {
    if (!this.n) return; const P = this.P, w = g.canvas.width + 16, h = g.canvas.height + 16;
    for (let i = 0; i < this.max; i++) if (this.on[i]) {
      const q = i * 10, x = P[q] - cx, y = P[q + 1] - cy; if (x < -16 || y < -16 || x > w || y > h) continue;
      const t = P[q + 4] / P[q + 5], r = P[q + 6] + (P[q + 7] - P[q + 6]) * Math.sqrt(t), s = this.S[P[q + 9]][Math.max(0, Math.min(7, Math.round(r / 2) - 1))];
      g.globalAlpha = P[q + 8] * (1 - t) * (1 - t); g.drawImage(s, Math.round(x - s.width / 2), Math.round(y - s.height / 2));
    }
    g.globalAlpha = 1;
  }
};
// Clouds(seed, cover): the shadows of clouds, a soft map that repeats without a seam; draw(g, x, y, css alpha) with the
// camera's place and the wind's in x and y
function Clouds(seed, cover) {
  const N = 128, c = this.c = mk(N, N), g = ctx(c); if (!g) return; const id = g.createImageData(N, N), r = U.rand(seed || 1), T = new Float32Array(1024); for (let i = 0; i < 1024; i++) T[i] = r();
  const at = (x, y, n, o) => { const f = N / n, u = x / f, v = y / f, a = Math.floor(u), b = Math.floor(v), p = u - a, q = v - b, s = p * p * (3 - 2 * p), t = q * q * (3 - 2 * q), V = (i, j) => T[(((j % n + n) % n) * 31 + ((i % n + n) % n) + o) & 1023]; return (V(a, b) * (1 - s) + V(a + 1, b) * s) * (1 - t) + (V(a, b + 1) * (1 - s) + V(a + 1, b + 1) * s) * t; };
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const v = at(x, y, 4, 0) * 0.6 + at(x, y, 8, 300) * 0.28 + at(x, y, 16, 600) * 0.12, a = Math.max(0, Math.min(1, (v - (1 - (cover || 0.45))) * 5)); id.data[(y * N + x) * 4 + 3] = a * 255; id.data[(y * N + x) * 4 + 2] = 30; id.data[(y * N + x) * 4] = 10; id.data[(y * N + x) * 4 + 1] = 12; }
  g.putImageData(id, 0, 0);
}
Clouds.prototype.draw = function (g, x, y, a) {
  const S = 768, w = g.canvas.width, h = g.canvas.height; x = Math.round(((x % S) + S) % S); y = Math.round(((y % S) + S) % S);
  g.globalAlpha = a; g.imageSmoothingEnabled = true;
  for (let v = -y; v < h; v += S) for (let u = -x; u < w; u += S) g.drawImage(this.c, u, v, S, S);
  g.imageSmoothingEnabled = false; g.globalAlpha = 1;
};
// pics({name: "rows of characters"}): a function that draws one, pic(g, name, x, y, colour, alpha, scale): c is the colour,
// w white, d darker, . nothing. Each is made once for each colour.
function pics(P) {
  const C = {};
  const f = (g, k, x, y, col, a, sc) => {
    const key = k + col; let c = C[key];
    if (!c) {
      const R = P[k].split(" "), v = parseInt(col.slice(1), 16), dark = "rgb(" + [v >> 16 & 255, v >> 8 & 255, v & 255].map(n => Math.round(n * 0.55)).join() + ")", K = { c: col, w: "#ffffff", d: dark };
      c = C[key] = mk(Math.max(...R.map(r => r.length)), R.length); const q = ctx(c); if (q) R.forEach((r, j) => { for (let i = 0; i < r.length; i++) if (K[r[i]]) { q.fillStyle = K[r[i]]; q.fillRect(i, j, 1, 1); } });
    }
    if (a != null) g.globalAlpha = a; if (sc > 1) g.drawImage(c, x, y, c.width * sc, c.height * sc); else g.drawImage(c, x, y); if (a != null) g.globalAlpha = 1;
    return c.width * (sc || 1);
  };
  return f;
}
// the picture's corners drawn in a little: made once (a: how dark), copied over the world
const CORNERS = {};
function corners(g, w, h, a) {
  const key = w + "," + h + "," + a; let c = CORNERS[key];
  if (!c) { c = CORNERS[key] = mk(w, h); const q = ctx(c), f = q.createRadialGradient(w / 2, h / 2, h * 0.42, w / 2, h / 2, w * 0.62); f.addColorStop(0, "rgba(4,3,12,0)"); f.addColorStop(1, "rgba(4,3,12," + a + ")"); q.fillStyle = f; q.fillRect(0, 0, w, h); }
  g.drawImage(c, 0, 0);
}

// ---------------------------------------------------------------- the pixel font (5×7), the controller's buttons in it
const GLYPHS = L3.GLYPHS, SPECIAL = L3.SPECIAL;   // (the letters are Low3D's: its own UI writes with them too)
// signs the letters lack, each as wide as the blank or the "?" written for it before, so no line moves: · × $ in a
// blank's three, – — ✓ → in a "?"'s five
const OWN = { 0xb7: 129, 0xd7: 130, 0x24: 131, 0x2013: 132, 0x2014: 132, 0x2713: 133, 0x2192: 134 };
const OWNROWS = { 129: [0, 0, 0, 4, 0, 0, 0], 130: [0, 0, 10, 4, 10, 0, 0], 131: [4, 14, 8, 14, 2, 14, 4], 132: [0, 0, 0, 31, 0, 0, 0], 133: [0, 1, 1, 2, 18, 12, 0], 134: [0, 4, 2, 31, 2, 4, 0] };
function Font() {
  this.GI = new Int16Array(256).fill(-1); this.rows = []; this.codes = []; this.css = [];
  for (const k in GLYPHS) { this.GI[k.charCodeAt(0)] = this.rows.length; this.rows.push(GLYPHS[k]); this.codes.push(k.charCodeAt(0)); }
  for (const c in OWNROWS) { this.GI[c] = this.rows.length; this.rows.push(OWNROWS[c]); this.codes.push(+c); }
  const n = this.rows.length; this.GX = new Uint8Array(n); this.GW = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    let lo = 5, hi = -1;
    for (let y = 0; y < 7; y++) for (let b = 0; b < 5; b++) if ((this.rows[i][y] >> (4 - b)) & 1) { lo = Math.min(lo, b); hi = Math.max(hi, b); }
    if (this.codes[i] > 128) { this.GX[i] = this.codes[i] < 132 ? 1 : 0; this.GW[i] = this.codes[i] < 132 ? 3 : 5; }
    else if (hi < 0) { this.GX[i] = 0; this.GW[i] = 3; } else { this.GX[i] = lo; this.GW[i] = hi - lo + 1; }
  }
  this.atlas = []; this.names = {};
  for (const c of ["#ece8f4", "#8c879c", "#ffd27a", "#e8463c", "#7ad8f0", "#8ed66a", "#ff9a3c", "#08060e"]) this.colour(c);
}
Font.prototype = {
  // a colour to write in: its place (the first eight are made at the start: white, grey, gold, red, ice, green, ember, ink)
  colour(css) {
    if (this.names[css] != null) return this.names[css];
    const n = this.rows.length, a = mk(n * 6, 7), g = ctx(a);
    if (g) { g.fillStyle = css; for (let i = 0; i < n; i++) for (let y = 0; y < 7; y++) for (let b = 0; b < 5; b++) if ((this.rows[i][y] >> (4 - b)) & 1) g.fillRect(i * 6 + b, y, 1, 1); }
    this.atlas.push(a); this.css.push(css); return (this.names[css] = this.atlas.length - 1);
  },
  code(s, i) { let c = s.charCodeAt(i); if (OWN[c]) return OWN[c]; if (c > 255) c = SPECIAL[c] || 63; if (c >= 97 && c <= 122) c -= 32; return c; },
  // (on the game's own picture the letters are smooth where there's room for them: see Ink. On any other canvas, pixels)
  text(g, s, x, y, col, sc) {
    sc = sc || 1; const I = g.ink; if (I instanceof Ink && I.k) return g === I.low ? I.note(s, x, y, col || 0, sc) : I.write(g, s, x, y, col || 0, sc);
    return this.pixels(g, s, x, y, col, sc);
  },
  pixels(g, s, x, y, col, sc) {
    sc = sc || 1; const at = this.atlas[col || 0];
    for (let i = 0; i < s.length; i++) {
      const c = this.code(s, i);
      if (c === 32) { x += 4 * sc; continue; }
      const k = this.GI[c]; if (k < 0) { x += 4 * sc; continue; }
      g.drawImage(at, k * 6 + this.GX[k], 0, this.GW[k], 7, x, y, this.GW[k] * sc, 7 * sc);
      x += (this.GW[k] + 1) * sc;
    }
    return x;
  },
  width(s, sc) {
    sc = sc || 1; let w = 0;
    for (let i = 0; i < s.length; i++) { const c = this.code(s, i), k = c === 32 ? -1 : this.GI[c]; w += (k < 0 ? 4 : this.GW[k] + 1) * sc; }
    return Math.max(0, w - sc);
  },
  // the biggest whole sc, sc at most, at which a line is no wider than room (1 at the least): as Low3D's UI.fit
  fit(s, sc, room) { s = String(s); sc = Math.max(1, Math.round(sc || 1)); while (sc > 1 && this.width(s, sc) > room) sc--; return sc; },
  shadow(g, s, x, y, col, sc) { sc = sc || 1; this.text(g, s, x + sc, y + sc, 7, sc); return this.text(g, s, x, y, col, sc); },
  center(g, s, cx, y, col, sc, shadow) { const x = Math.round(cx - this.width(s, sc) / 2); return shadow === false ? this.text(g, s, x, y, col, sc) : this.shadow(g, s, x, y, col, sc); },
  // words wrapped to a width: the lines
  wrap(s, maxW, sc) {
    const out = []; let line = "";
    for (const w of String(s).split(" ")) { const t = line ? line + " " + w : w; if (this.width(t, sc) > maxW && line) { out.push(line); line = w; } else line = t; }
    if (line) out.push(line); return out;
  }
};

// Smooth letters. The world is drawn at 480×270 as ever; what's written goes on the game's canvas at k of its pixels to
// one of the picture's, so a letter has k × k the detail. Each is drawn from strokes on the pixel font's own 5 × 7 grid,
// inside the box its pixels fill, and every width is still the pixel font's: a line is as long as it was. A letter is
// drawn once for each colour and size, onto a page, and copied after (the same number of copies as the pixel letters).
// Points are the middles of the font's pixels: 0..4 across, 0..6 down. "@x y r" is a dot; "#…" a shape filled.
const O_ = "M2 0C3.4 0 4 1.1 4 3C4 4.9 3.4 6 2 6C.6 6 0 4.9 0 3C0 1.1 .6 0 2 0Z";
const SIX = "M3.3 0C1.4 .5 0 2.1 0 4C0 5.2 .8 6 2 6C3.2 6 4 5.2 4 4.2C4 3.1 3.2 2.5 2.1 2.5C1 2.5 .2 3.1 0 4";
const NINE = "M.7 6C2.6 5.5 4 3.9 4 2C4 .8 3.2 0 2 0C.8 0 0 .8 0 1.8C0 2.9 .8 3.5 1.9 3.5C3 3.5 3.8 2.9 4 2";
const STROKES = {
  A: "M0 6L2 0L4 6M.75 4L3.25 4", B: "M0 0L2.2 0C3.3 0 3.8 .6 3.8 1.5C3.8 2.4 3.3 2.9 2.2 2.9L0 2.9M2.2 2.9C3.4 2.9 4 3.5 4 4.4C4 5.4 3.4 6 2.2 6L0 6L0 0",
  C: "M4 1.4C3.6 .5 2.9 0 2.1 0C.7 0 0 1.2 0 3C0 4.8 .7 6 2.1 6C2.9 6 3.6 5.5 4 4.6", D: "M0 0L1.5 0C3.2 0 4 1.2 4 3C4 4.8 3.2 6 1.5 6L0 6Z",
  E: "M4 0L0 0L0 6L4 6M0 3L3.2 3", F: "M4 0L0 0L0 6M0 3L3.2 3", G: "M3.9 1.3C3.5 .5 2.9 0 2.1 0C.7 0 0 1.2 0 3C0 4.8 .7 6 2.1 6C3.3 6 4 5.3 4 4.2L4 3.2L2.5 3.2",
  H: "M0 0L0 6M4 0L4 6M0 3L4 3", I: "M1 0L3 0M2 0L2 6M1 6L3 6", J: "M2 0L4 0M3 0L3 4.4C3 5.5 2.4 6 1.6 6C.7 6 .1 5.5 0 4.6",
  K: "M0 0L0 6M4 0L0 3.6M1.5 2.3L4 6", L: "M0 0L0 6L4 6", M: "M0 6L0 0L2 3.4L4 0L4 6", N: "M0 6L0 0L4 6L4 0", O: O_,
  P: "M0 6L0 0L2.3 0C3.5 0 4 .7 4 1.6C4 2.6 3.5 3.2 2.3 3.2L0 3.2", Q: O_ + "M2.5 4.2L4 6", R: "M0 6L0 0L2.3 0C3.5 0 4 .7 4 1.6C4 2.6 3.5 3.2 2.3 3.2L0 3.2M2.1 3.2L4 6",
  S: "M3.8 1C3.5 .3 2.9 0 2 0C.8 0 .1 .6 .1 1.5C.1 2.5 .9 2.8 2 3C3.2 3.2 4 3.5 4 4.5C4 5.4 3.2 6 2 6C1 6 .3 5.6 0 4.9", T: "M0 0L4 0M2 0L2 6",
  U: "M0 0L0 3.9C0 5.3 .7 6 2 6C3.3 6 4 5.3 4 3.9L4 0", V: "M0 0L2 6L4 0", W: "M0 0L.9 6L2 2.2L3.1 6L4 0", X: "M0 0L4 6M4 0L0 6", Y: "M0 0L2 3L4 0M2 3L2 6", Z: "M0 0L4 0L0 6L4 6",
  0: "M2 0C3.3 0 3.8 1.2 3.8 3C3.8 4.8 3.3 6 2 6C.7 6 .2 4.8 .2 3C.2 1.2 .7 0 2 0ZM1.5 3.8L2.5 2.2", 1: "M1 1L2 0L2 6M1 6L3 6",
  2: "M0 1.5C.1 .5 .9 0 2 0C3.2 0 4 .6 4 1.6C4 2.6 3.2 3.3 2.2 4.1L0 6L4 6", 3: "M0 0L4 0L2 2.4C3.3 2.4 4 3.1 4 4.2C4 5.4 3.2 6 2 6C.9 6 .2 5.6 0 4.7",
  4: "M3 6L3 0L0 4L4 4", 5: "M4 0L.3 0L.1 2.7C.7 2.2 1.3 2.1 2 2.1C3.3 2.1 4 2.9 4 4C4 5.3 3.2 6 1.9 6C.9 6 .2 5.6 0 4.8", 6: SIX, 7: "M0 0L4 0L1.6 6",
  8: "M2 2.9C1 2.9 .3 2.4 .3 1.5C.3 .6 1 0 2 0C3 0 3.7 .6 3.7 1.5C3.7 2.4 3 2.9 2 2.9C.8 2.9 0 3.5 0 4.5C0 5.4 .8 6 2 6C3.2 6 4 5.4 4 4.5C4 3.5 3.2 2.9 2 2.9Z", 9: NINE,
  ".": "@1.5 5.6 .8", ",": "@1.5 4.7 .75M2 4.9L1.2 6", ":": "@1.5 1.5 .8@1.5 4.5 .8", ";": "@1.5 1.5 .8@1.5 4.5 .75M2 4.7L1.2 6",
  "!": "M2 0L2 3.9@2 5.9 .55", "?": "M0 1.5C.1 .5 .9 0 2 0C3.2 0 4 .6 4 1.5C4 2.6 2 2.8 2 4.1@2 5.9 .6", "-": "M1 3L3 3", "+": "M2 1L2 5M0 3L4 3",
  "/": "M4 0L0 6", "(": "M3 0C1.7 1 1 2 1 3C1 4 1.7 5 3 6", ")": "M1 0C2.3 1 3 2 3 3C3 4 2.3 5 1 6", "'": "M2 0L1.3 1.9", '"': "M1 0L1 1M3 0L3 1",
  "%": "M4 0L0 6@.6 .6 .95@3.4 5.4 .95", "=": "M0 2L4 2M0 4L4 4", "<": "M3 0L0 3L3 6", ">": "M1 0L4 3L1 6", _: "M0 6L4 6", "*": "M2 1L2 5M0 2L4 4M4 2L0 4",
  "#": "M1 0L1 6M3 0L3 6M0 2L4 2M0 4L4 4", "&": "M4 6L.9 2.1C.2 1.2 .8 0 1.8 0C2.9 0 3.1 1.3 2.1 2L.9 2.9C-.1 3.8 0 6 1.7 6C2.9 6 3.7 5.1 4 3.8", "[": "M3 0L1 0L1 6L3 6", "]": "M1 0L3 0L3 6L1 6",
  "\x10": "M0 1L4 5M4 1L0 5", "\x11": "M2 1C3.3 1 4 1.8 4 3C4 4.2 3.3 5 2 5C.7 5 0 4.2 0 3C0 1.8 .7 1 2 1Z", "\x12": "M0 1L4 1L4 5L0 5Z", "\x13": "M2 1L4 5L0 5Z",
  "\x14": "#M3 0L0 3L3 6Z", "\x15": "#M1 0L4 3L1 6Z", "\x16": "#M2 5C.6 4 0 3 0 2.1C0 .9 1.5 .7 2 1.9C2.5 .7 4 .9 4 2.1C4 3 3.4 4 2 5Z",
  "\x17": "#M2 0L2.6 1.9L4 2L3 3.3L3.5 5L2 4.1L.5 5L1 3.3L0 2L1.4 1.9Z", "\x18": "@2 3 .5", "\x19": "M2 5L2 0M.2 2L2 0L3.8 2", "\x1a": "M2 1L2 6M.2 4L2 6L3.8 4",
  "\x1b": "#M1 1L3 1L3 5L1 5Z", "\x1c": "M1 1L3 1L3 5L1 5Z",
  "\x81": "@2 3 .6", "\x82": "M1 2L3 4M3 2L1 4", "\x83": "M3 1.6C2.7 1.1 1.1 .8 1.1 2C1.1 3.2 3 2.8 3 4C3 5.2 1.3 4.9 1 4.4M2 0L2 6", "\x84": "M0 3L4 3", "\x85": "M0 3.6L1.5 5L4 1", "\x86": "M0 3L4 3M2.2 1L4 3L2.2 5"
};
const THICK = 1.1, PAGE = 512, LINES = 128;          // (a stroke's width, in the font's pixels; a page of letters, a side; lines a frame inside the world)
function Ink() {
  this.k = 0; this.low = null;                       // (k 0: pixel letters; low: the world's own context, whose lines are written after it's been copied up)
  this.at = new Map(); this.pages = []; this.shelves = []; this.max = 3; this.used = 0; this.y = PAGE;
  this.n = 0; this.S = new Array(LINES).fill(""); this.N = new Float64Array(LINES * 5);
}
Ink.prototype = {
  size(k) { this.k = k; this.max = k > 2.7 ? 8 : 3; this.clear(); this.pages.length = 0; },
  clear() { this.at.clear(); this.shelves.length = 0; this.used = 0; this.y = PAGE; },
  // room for a letter w by h: along a shelf as high as it is, on a new shelf, on a new page; when they're all full, from the start
  room(w, h) {
    let f = this.shelves.find(q => q.h === h && q.x + w <= PAGE);
    if (!f) {
      if (this.y + h > PAGE) {
        if (this.used === this.max) this.clear();
        let p = this.pages[this.used]; if (!p) { const c = mk(PAGE, PAGE); p = { c, g: ctx(c) }; this.pages.push(p); } else if (p.g) p.g.clearRect(0, 0, PAGE, PAGE);
        this.used++; this.y = 0;
      }
      f = { p: this.pages[this.used - 1], x: 0, y: this.y, h }; this.y += h; this.shelves.push(f);
    }
    const r = { c: f.p.c, g: f.p.g, x: f.x, y: f.y, w, h, m: 0 }; f.x += w; return r;
  },
  letter(i, col, sc) {
    const key = i + 256 * (sc + 32 * col); let r = this.at.get(key); if (r) return r;
    const u = this.k * sc, m = Math.ceil(u * 0.15) + 1, w = Math.ceil(font.GW[i] * u) + 2 * m, h = Math.ceil(7 * u) + 2 * m;
    if (w > PAGE || h > PAGE) return null;
    r = this.room(w, h); r.m = m; this.at.set(key, r);
    const g = r.g; if (!g) return r;
    g.save(); g.translate(r.x + m, r.y + m); g.scale(u, u); g.translate(0.5 - font.GX[i], 0.5);
    g.strokeStyle = g.fillStyle = font.css[col]; g.lineCap = g.lineJoin = "round"; g.lineWidth = THICK;
    strokes(g, STROKES[String.fromCharCode(font.codes[i])]); g.restore();
    return r;
  },
  write(g, s, x, y, col, sc) {
    const k = this.k, Y = Math.round(y * k);
    for (let i = 0; i < s.length; i++) {
      const c = font.code(s, i), n = c === 32 ? -1 : font.GI[c]; if (n < 0) { x += 4 * sc; continue; }
      const r = this.letter(n, col, sc);
      if (r) g.drawImage(r.c, r.x, r.y, r.w, r.h, (Math.round(x * k) - r.m) / k, (Y - r.m) / k, r.w / k, r.h / k);
      else font.pixels(g, s[i], x, y, col, sc);
      x += (font.GW[n] + 1) * sc;
    }
    return x;
  },
  // a line written inside the world: kept till the world is up (more in a frame than there's room for: pixels)
  note(s, x, y, col, sc) {
    const n = this.n * 5; if (this.n >= LINES) return font.pixels(this.low, s, x, y, col, sc);
    this.S[this.n++] = s; this.N[n] = x; this.N[n + 1] = y; this.N[n + 2] = col; this.N[n + 3] = sc; this.N[n + 4] = this.low.globalAlpha;
    for (let i = 0; i < s.length; i++) { const c = font.code(s, i), q = c === 32 ? -1 : font.GI[c]; x += (q < 0 ? 4 : font.GW[q] + 1) * sc; }
    return x;
  },
  flush(g) {
    if (!this.n) return;
    const N = this.N; for (let i = 0; i < this.n; i++) { const n = i * 5; g.globalAlpha = N[n + 4]; this.write(g, this.S[i], N[n], N[n + 1], N[n + 2], N[n + 3]); }
    g.globalAlpha = 1; this.n = 0;
  }
};
// a letter's strokes, drawn with the context's pen
function strokes(g, d) {
  if (!d) return;
  const full = d[0] === "#"; g.beginPath(); let any = false; const dots = [];
  d.replace(/([MLCZ@])([^MLCZ@#]*)/g, (all, c, v) => {
    const a = v.trim().split(/\s+/).map(Number);
    if (c === "@") dots.push(a); else any = true;
    if (c === "M") g.moveTo(a[0], a[1]); else if (c === "L") g.lineTo(a[0], a[1]); else if (c === "C") g.bezierCurveTo(a[0], a[1], a[2], a[3], a[4], a[5]); else if (c === "Z") g.closePath();
  });
  if (any) { if (full) { g.fill(); g.lineWidth = 0.9; } g.stroke(); }
  for (const a of dots) { g.beginPath(); g.arc(a[0], a[1], a[2], 0, Math.PI * 2); g.fill(); }
}
// How many of the canvas's pixels one of the picture's gets, for letters (0: too few to be smooth, so pixels). S: the
// screen's pixels to one of the picture's. A whole number of the screen's go to each of the canvas's, and of the canvas's
// to each of the picture's where the screen's are whole, so the art is as even as it was; most: the canvas's pixels at most.
function inkFor(S, W, H, most) {
  for (let n = 1; n < 9; n++) { const k = S / n; if (k < 1.9) return 0; if (S === Math.round(S) && k !== Math.round(k)) continue; if (W * H * k * k <= most) return k; }
  return 0;
}
const font = new Font();
// a line of text drawn once into its own small canvas, and copied after (the HUD's numbers: drawn again only when
// they change)
function Label(w, h, sc) { this.sc = sc || 1; this.c = mk(w, h || 9 * this.sc); this.g = ctx(this.c); this.s = null; this.w = 0; this.h = this.c.height; }
Label.prototype = {
  set(s, col, shadow) {
    s = String(s); const key = s + "|" + col + "|" + shadow; if (key === this.s || !this.g) return; this.s = key;
    this.t = s; this.col = col || 0; this.flat = shadow === false; this.old = true;
    this.w = Math.min(this.c.width, font.width(s, this.sc) + this.sc);
  },
  draw(g, x, y) {
    if (!this.w) return;
    x = Math.round(x); y = Math.round(y);
    if (g.ink instanceof Ink && g.ink.k && font.width(this.t, this.sc) + this.sc <= this.c.width) { if (this.flat) font.text(g, this.t, x, y, this.col, this.sc); else font.shadow(g, this.t, x, y, this.col, this.sc); return; }
    if (this.old) {
      this.old = false; this.g.clearRect(0, 0, this.c.width, this.c.height);
      if (this.flat) font.text(this.g, this.t, 0, 0, this.col, this.sc); else font.shadow(this.g, this.t, 0, 0, this.col, this.sc);
    }
    g.drawImage(this.c, 0, 0, this.w, this.h, x, y, this.w, this.h);
  }
};
// a button as the player knows it (A, or ✕ on a PlayStation controller; the key's name with a keyboard), in a badge
function badge(g, G, b, x, y, col) {
  const s = G.label(b), w = font.width(s) + 5;
  g.fillStyle = "#2a2236"; g.fillRect(x + 1, y, w - 2, 9); g.fillRect(x, y + 1, w, 7);
  font.text(g, s, x + 3, y + 1, col == null ? 0 : col);
  return x + w + 2;
}

// ---------------------------------------------------------------- menus, in the engine's one look
// Menu(G, { top: the top screen's name (Back there is the box's: it leaves the game), screens: { name: { title, sub,
// items: [...] or (screen) → [...], back: "name" or function, hint, w } }, choose(item, screen), changed(k, v, item),
// accent }). An item: { t: "TEXT", act, sub (to its right), off (can't be chosen), k/vals/names (an option: ◀ ▶ change
// it, kept in values[k]) }. menu.show(name), hide(), at, top(), button(b, how), draw(g).
function Menu(G, o) {
  this.G = G; this.o = o; this.at = null; this.i = 0; this.topAt = 0; this.list = []; this.dirty = true;
  this.values = o.values || G.opts; this.c = mk(G.w, G.h); this.g = ctx(this.c); this.box = { x: 0, y: 0, w: 0, h: 0 }; this.t = 0;
  this.accent = o.accent || "#ff9a3c"; this.ai = font.colour(this.accent);
}
Menu.prototype = {
  show(name, i) {
    const S = this.o.screens[name]; if (!S) return;
    if (name === this.o.top && this.at !== name) this.topAt = performance.now();
    if (name === this.o.top && this.G.sit) this.G.sit([]);                   // (the title: nobody's sat down)
    this.at = name; this.fresh = true; this.list = typeof S.items === "function" ? S.items(S) : S.items || [];
    const T = TOUCH();
    if (T && T.can() && Array.isArray(S.items) && !this.list.some(it => it.k === "tilt")) {   // (a first touch after the menus were made)
      const at = this.list.findIndex(it => it.k === "pace"); if (at >= 0) this.list.splice(at + 1, 0, tiltItems()[0]);
    }
    if (T) for (const it of this.list) if (it.k === "tilt") this.values.tilt = T.wanted() ? 1 : 0;
    this.i = i != null ? i : S.start != null ? (typeof S.start === "function" ? S.start() : S.start) : 0;
    this.skip(1); this.dirty = true;
  },
  refresh() { if (!this.at) return; const S = this.o.screens[this.at]; if (typeof S.items === "function") this.list = S.items(S); this.i = clamp(this.i, 0, Math.max(0, this.list.length - 1)); this.dirty = true; },
  hide() { this.at = null; this.dirty = true; },
  top() { return this.at === this.o.top ? this.topAt : 0; },
  skip(d) { const n = this.list.length; for (let k = 0; k < n && this.list[this.i] && this.list[this.i].gap; k++) this.i = (this.i + d + n) % n; },
  move(d) {
    const n = this.list.length; if (!n) return;
    const was = this.i; this.i = (this.i + d + n) % n; this.skip(d);
    if (this.i !== was) { this.dirty = true; this.sound("move"); }
  },
  sound(n) { if (this.o.sound) this.o.sound(n); else this.G.synth.play(n); },
  button(b, how) {                                   // true when the menu took it
    if (!this.at) return false;
    if (how === "release") return true;
    if (how === "press") this.fresh = false; else if (this.fresh) return true;   // (still held from before it opened: Down that paused a game doesn't move on)
    const S = this.o.screens[this.at], it = this.list[this.i];
    if (b === "up") this.move(-1);
    else if (b === "down") this.move(1);
    else if (b === "left" || b === "right") { if (it && it.k) this.change(it, b === "left" ? -1 : 1); else if (S.row) this.move(b === "left" ? -1 : 1); }
    else if (how !== "press") return true;
    else if (b === "a" || b === "start") {
      if (!it || it.gap) return true;
      if (it.k && !it.act) { this.change(it, 1, true); return true; }
      if (it.off) { this.sound("no"); return true; }
      this.sound("ok"); this.o.choose(it, this.at);
    } else if (b === "b" || b === "back") this.back();
    else if (S.on) S.on(b, it);
    return true;
  },
  back() {
    const S = this.o.screens[this.at]; if (!S || !S.back) return;
    this.sound("move");
    if (typeof S.back === "function") S.back(); else this.show(S.back);
  },
  change(it, d, wrap) {
    const v = this.values, k = it.vals.indexOf(v[it.k]); let n = k + d;
    if (wrap) n = (n + it.vals.length) % it.vals.length; else n = clamp(n, 0, it.vals.length - 1);
    if (it.vals[n] === v[it.k]) return;
    v[it.k] = it.vals[n]; this.sound("move"); this.dirty = true;
    const T = TOUCH();
    if (it.k === "tilt" && T) T.tilt(!!v.tilt).then(ok => { if (!ok && v.tilt) { v.tilt = 0; this.dirty = true; } });   // (asked here: a tap, or a press)
    if (this.o.changed) this.o.changed(it.k, v[it.k], it);
  },
  valueText(it) {
    const x = this.values[it.k];
    if (it.names) return it.names[x] != null ? it.names[x] : String(x);
    if (typeof x === "number" && it.vals.length > 5) { const top = it.vals[it.vals.length - 1]; return "\x1b".repeat(x) + "\x1c".repeat(top - x); }   // (pips)
    return String(x);
  },
  // the panel: drawn into its own canvas when something on it changes, copied after
  render() {
    const g = this.g, G = this.G, S = this.o.screens[this.at]; if (!g) return;
    const T = TOUCH(), touch = !!(T && T.on);
    let w = S.w || 236; const items = this.list, extra = S.lines ? S.lines.length * 10 + 6 : 0;
    const title = S.title || "", sub = S.sub || "", hint = typeof S.hint === "function" ? S.hint() : S.hint;
    const subLines = sub ? font.wrap(sub, w - 24) : [];
    // (on a touch screen: rows 44 of the page's pixels high, a finger's size, or as near as the picture has room for; a
    // foot for a Back button of 30)
    const k = (G.scale || 1) / (window.devicePixelRatio || 1), finger = touch ? 44 / k : 0, foot = !touch ? 22 : S.back ? Math.round(clamp(30 / k, 22, 34)) : 6;
    const h0 = 14 + (title ? 20 : 0) + subLines.length * 10 + (subLines.length ? 4 : 0) + extra + foot;
    const high = n => Math.floor(clamp((G.h - 4 - (S.y != null ? S.y : 4) - h0) / Math.max(1, n), 12, Math.max(12, Math.ceil(finger))));
    // (too many for that one under another: two columns, where what they say fits)
    let rows = items.length, lh = high(rows); this.cols = 1;
    if (touch && lh * k < 36 && rows > 4 && items.every(it => !it.k && !it.gap)) {
      const two = 2 * (30 + Math.max(...items.map(it => font.width(it.t) + (it.sub != null ? 12 + font.width(String(it.sub)) : 0))));
      if (two <= G.w - 12) { w = Math.max(w, two); this.cols = 2; rows = Math.ceil(rows / 2); lh = high(rows); }
    }
    this.rows = rows; const h = h0 + rows * lh, cw = w / this.cols;
    this.lh = lh; this.touch = touch; this.backAt = null;
    const x = (G.w - w) >> 1, y = S.y != null ? Math.max(4, Math.min(S.y, G.h - 4 - h)) : Math.max(4, (G.h - h) >> 1);
    this.box = { x, y, w, h };
    // (its canvas: the panel's size, at the letters' sharpness)
    const K = (G.ink && G.ink.k) || 1, X = Math.floor(x * K), Y = Math.floor(y * K), cx = Math.ceil((x + w) * K) - X, ch = Math.ceil((y + h) * K) - Y;
    this.at0 = [X / K, Y / K, cx / K, ch / K]; g.ink = K > 1 ? G.ink : null; if (this.K !== K) { this.K = K; whole(g, K); }
    if (this.c.width !== cx || this.c.height !== ch) { this.c.width = cx; this.c.height = ch; g.imageSmoothingEnabled = false; } else { g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cx, ch); }
    g.setTransform(K, 0, 0, K, -X, -Y);
    g.fillStyle = "rgba(12,8,18,0.93)"; g.fillRect(x + 2, y, w - 4, h); g.fillRect(x, y + 2, w, h - 4); g.fillRect(x + 1, y + 1, w - 2, h - 2);
    g.fillStyle = "#3a2c44"; g.fillRect(x + 2, y, w - 4, 1); g.fillRect(x + 2, y + h - 1, w - 4, 1); g.fillRect(x, y + 2, 1, h - 4); g.fillRect(x + w - 1, y + 2, 1, h - 4);
    g.fillStyle = this.accent; g.fillRect(x + 2, y, 10, 1); g.fillRect(x, y + 2, 1, 8); g.fillRect(x + w - 12, y + h - 1, 10, 1); g.fillRect(x + w - 1, y + h - 10, 1, 8);
    let cy = y + 8;
    if (title) { font.center(g, title, G.w / 2, cy, this.ai, 2); cy += 20; }
    for (const l of subLines) { font.center(g, l, G.w / 2, cy, 1, 1, false); cy += 10; }
    if (subLines.length) cy += 4;
    if (S.lines) { for (const l of S.lines) { font.text(g, l[0], x + 14, cy, 1); if (l[1] != null) font.text(g, String(l[1]), x + w - 14 - font.width(String(l[1])), cy, l[2] == null ? 0 : l[2]); cy += 10; } cy += 6; }
    this.itemsY = cy;
    const left = x;
    items.forEach((it, k) => {
      const x = left + Math.floor(k / rows) * cw, w = cw;     // (its column's)
      const on = k === this.i && !it.gap, ty = cy + (k % rows) * lh;
      const dy = (lh - 12) >> 1;
      if (it.gap) { if (it.t) font.text(g, it.t, x + 14, ty + dy + 2, 1); return; }
      if (on) { g.fillStyle = "rgba(255,154,60,0.16)"; g.fillRect(x + 6, ty - 2, w - 12, lh - 1); g.fillStyle = this.accent; g.fillRect(x + 6, ty - 2, 2, lh - 1); }
      const col = it.off ? 1 : on ? 2 : 0;
      font.text(g, it.t, x + 14, ty + dy, col);
      if (it.k) { const v = "◀ " + this.valueText(it) + " ▶"; font.text(g, v, x + w - 14 - font.width(v), ty + dy, on ? 2 : 1); }
      else if (it.sub != null) { const s = String(it.sub); font.text(g, s, x + w - 14 - font.width(s), ty + dy, it.subCol != null ? it.subCol : on ? 0 : 1); }
    });
    // what the buttons do here
    let hx = x + 12; const hy = y + h - 14;
    const cur = items[this.i];
    if (touch) {                                     // (a touch screen: tap a row; ◀ BACK, or a tap outside, goes back)
      if (S.back) font.text(g, cur && cur.k ? "TAP ◀ ▶ TO CHANGE" : "TAP TO CHOOSE", hx, hy + 1, 1);
      if (S.back) { const bw = font.width("◀ BACK") + 14, bx = x + w - 6 - bw, bh = foot - 6, by = y + h - 4 - bh; g.fillStyle = "#2a2236"; g.fillRect(bx, by, bw, bh); font.text(g, "◀ BACK", bx + 7, by + ((bh - 7) >> 1), 2); this.backAt = { x: bx - 6, y: by - 2, w: bw + 14, h: Math.max(foot, Math.ceil(finger)) }; }
    } else if (cur && cur.k) { font.text(g, "◀ ▶", hx, hy + 1, 1); hx += font.width("◀ ▶") + 4; font.text(g, "CHANGE", hx, hy + 1, 1); hx += font.width("CHANGE") + 10; }
    else { hx = badge(g, G, "a", hx, hy, 2); font.text(g, "CHOOSE", hx, hy + 1, 1); hx += font.width("CHOOSE") + 10; }
    if (!touch && S.back) { const bx = hx; hx = badge(g, G, "b", hx, hy, 2); font.text(g, "BACK", hx, hy + 1, 1); hx += font.width("BACK") + 10; this.backAt = { x: bx - 4, y: hy - 5, w: hx - bx - 2, h: 18 }; }
    if (hint && !touch) font.text(g, hint, hx, hy + 1, 1);
    this.dirty = false; this.pad = G.input.pad();
  },
  draw(g) {
    if (!this.at) return;
    const T = TOUCH();
    if (this.dirty || this.pad !== this.G.input.pad() || this.touch !== !!(T && T.on)) this.render();
    const A = this.at0; g.drawImage(this.c, A[0], A[1], A[2], A[3]);
    // the marker: an ember that flickers beside the chosen item
    const it = this.list[this.i];
    if (it && !it.gap) { const f = !CALM && (this.G.frame >> 3) & 1, lh = this.lh || 12, two = this.cols > 1, ty = this.itemsY + (two ? this.i % this.rows : this.i) * lh + ((lh - 12) >> 1); g.fillStyle = f ? "#ffd27a" : "#ff9a3c"; g.fillRect(this.box.x + 9 + (two && this.i >= this.rows ? this.box.w / 2 : 0), ty + 2, 2, 3); }
  },
  // the row at x y (-1: none)
  rowAt(x, y) {
    const r = Math.floor((y - this.itemsY + 2) / (this.lh || 12)); if (!(this.cols > 1)) return r;
    return r < 0 || r >= this.rows ? -1 : r + (x > this.box.x + this.box.w / 2 ? this.rows : 0);
  },
  // a mouse at x y: the row under it is the one chosen; true over anything a click works
  hover(x, y) {
    if (!this.at) return false;
    const b = this.box, B = this.backAt; if (B && x >= B.x && x <= B.x + B.w && y >= B.y && y <= B.y + B.h) return true;
    if (x < b.x || x > b.x + b.w) return false;
    const k = this.rowAt(x, y), it = this.list[k]; if (!it || it.gap) return false;
    if (this.i !== k) { this.i = k; this.dirty = true; }
    return !it.off;
  },
  // a tap at x y (the picture's pixels): a row is chosen (the left half of an option's value goes back one, the rest on); ◀ BACK,
  // or a tap outside the panel, goes back
  tap(x, y) {
    if (!this.at) return false;
    const S = this.o.screens[this.at], b = this.box, B = this.backAt;
    if (B && x >= B.x && x <= B.x + B.w && y >= B.y && y <= B.y + B.h) { this.back(); return true; }
    if (x < b.x || x > b.x + b.w || y < b.y || y > b.y + b.h) { if (S.back) this.back(); return true; }
    const k = this.rowAt(x, y), it = this.list[k];
    if (!it || it.gap) return true;
    if (this.i !== k) { this.i = k; this.dirty = true; }
    if (it.k && !it.act) { const v = "◀ " + this.valueText(it) + " ▶", r = b.x + b.w - 14, vx = r - font.width(v); this.change(it, x >= vx - 6 && x < (vx + r) / 2 ? -1 : 1, true); return true; }
    if (it.off) { this.sound("no"); return true; }
    this.sound("ok"); this.o.choose(it, this.at);
    return true;
  }
};
// the options every game on the engine has, for a Menu screen's items: volumes, rumble, shake, effects
function optionItems(extra) {
  const ten = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
  return [
    { t: "MUSIC", k: "music", vals: ten }, { t: "SOUNDS", k: "sound", vals: ten },
    { t: "RUMBLE", k: "rumble", vals: [0, 1], names: { 0: "OFF", 1: "ON" } },
    { t: "SCREEN SHAKE", k: "shake", vals: [0, 1, 2], names: { 0: "OFF", 1: "GENTLE", 2: "FULL" } },
    { t: "LOOK", k: "fx", vals: ["auto", "rich", "full", "light"], names: { auto: "FOR THIS BOX", rich: "RICH", full: "FULL", light: "LIGHT" } },
    { t: "FRAMES", k: "pace", vals: ["auto", "60", "30"], names: { auto: "FOR THIS BOX", 60: "SMOOTHEST, 60", 30: "STEADY 30" } }
  ].concat(tiltItems(), extra || []);
}
// TILT, on a touch screen with a tilt sensor (pad.js keeps whether it's on, for each game)
function tiltItems() {
  const T = TOUCH();
  return T && T.can() ? [{ t: "TILT", k: "tilt", vals: [0, 1], names: { 0: "OFF", 1: "ON" } }] : [];
}

// ---------------------------------------------------------------- what's kept on the box
// Store(id, fresh): data (fresh() with what was saved laid over it, a level deep), save() (nothing in #demo), and
// wipe(). A game's own fields are its own; opts holds the engine's options.
function Store(id, fresh) {
  this.id = id; this.fresh = () => { const d = fresh(); if (CALM && d.opts && d.opts.shake) d.opts.shake = 0; return d; }; this.demo = /(^|[#&-])demo\b/.test(location.hash || "");
  let saved = null;
  if (!this.demo) { try { saved = JSON.parse(localStorage.getItem(id) || "null"); } catch (e) { saved = null; } }
  this.data = this.fresh();
  if (saved && typeof saved === "object") for (const k in saved) {
    const a = this.data[k], b = saved[k];
    this.data[k] = a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a) ? Object.assign(a, b) : b;
  }
}
Store.prototype = {
  save() { if (this.demo) return false; try { localStorage.setItem(this.id, JSON.stringify(this.data)); return true; } catch (e) { return false; } },
  wipe() { this.data = this.fresh(); this.save(); }
};

// a camera that follows: towards x y with some lag, a little ahead of where it's going, kept inside the world
function follow(cam, x, y, dt, o) {
  const k = 1 - Math.exp(-(o.k || 6) * dt), ky = 1 - Math.exp(-(o.ky || o.k || 6) * dt);
  cam.x += (x - cam.w / 2 - cam.x) * k; cam.y += (y - cam.h / 2 - cam.y) * ky;
  if (o.maxW) cam.x = clamp(cam.x, 0, Math.max(0, o.maxW - cam.w));
  if (o.maxH) cam.y = clamp(cam.y, 0, Math.max(0, o.maxH - cam.h));
}

// ---------------------------------------------------------------- pictures painted a pixel at a time
// A colour is one number, as the picture keeps it (hex("#rrggbb")); a ramp is a few of them, dark to light (hexes("0a1030
// 1a2a5e")), and tone(ramp, t, d) picks along it, dithered by d. fill(w, h, f) paints a canvas with f(x, y, d); board(w, h) is
// one to paint a few lines at a time: its pixels in .u, on the canvas .c once put(). They're only ever written, never read
// back, so a browser that hides canvases from a page (or keeps them on the graphics card) loses nothing.
const Paint = (() => {
  const hyp = Math.hypot, sets = new Map(), BAY = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map(v => (v + 0.5) / 16);
  const hex = h => { const v = parseInt(h.slice(1), 16); return (0xff000000 | (v & 255) << 16 | v & 0xff00 | v >> 16) >>> 0; };
  const hexes = s => { let r = sets.get(s); if (!r) sets.set(s, r = s.split(" ").map(h => hex("#" + h))); return r; };   // (each made once)
  const dither = (x, y) => BAY[(y & 3) * 4 + (x & 3)];
  const tone = (S, t, d) => S[Math.min(S.length - 1, Math.floor((t < 0 ? 0 : t > 1 ? 1 : t) * (S.length - 1) + d * 0.98))];
  const mix = (a, b, t) => { t = t < 0 ? 0 : t > 1 ? 1 : t; const r = a & 255, g = a >> 8 & 255, l = a >> 16 & 255; return (0xff000000 | (l + ((b >> 16 & 255) - l) * t) << 16 | (g + ((b >> 8 & 255) - g) * t) << 8 | r + ((b & 255) - r) * t) >>> 0; };
  const board = (w, h) => { const c = mk(w, h), g = ctx(c), id = g.createImageData(w, h); return { w, h, c, u: new Uint32Array(id.data.buffer), put() { g.putImageData(id, 0, 0); return c; } }; };
  const fill = (w, h, f) => { const B = board(w, h); let k = 0; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) B.u[k++] = f(x, y, dither(x, y)); return B.put(); };
  const NOISE = (() => { const r = U.rand(5), a = new Float32Array(4096); for (let i = 0; i < 4096; i++) a[i] = r(); return a; })();
  const spot = (x, y) => NOISE[((y & 63) << 6) | (x & 63)];
  const noise = (x, y) => { const X = Math.floor(x), Y = Math.floor(y); let u = x - X, v = y - Y; u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v); const a = spot(X, Y), b = spot(X + 1, Y), c = spot(X, Y + 1), d = spot(X + 1, Y + 1); return a + (b - a) * u + (c - a + (a - b - c + d) * u) * v; };
  const rnd = (i, j) => { let h = Math.imul(i, 374761393) + Math.imul(j, 668265263); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296; };   // (0 to 1, the same for the same two)
  // distances, under nought inside: an ellipse, and a line with a thickness at each end
  const ellipse = (x, y, cx, cy, rx, ry) => (hyp((x - cx) / rx, (y - cy) / ry) - 1) * Math.min(rx, ry);
  const line = (x, y, ax, ay, bx, by, ra, rb) => { const dx = bx - ax, dy = by - ay, t = clamp(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1); return hyp(x - ax - t * dx, y - ay - t * dy) - (ra + ((rb == null ? ra : rb) - ra) * t); };
  return { hex, hexes, dither, tone, mix, board, fill, spot, noise, rnd, ellipse, line };
})();

window.Low2D = { game, plan, ladder, rungFor, LOOKS, TIERS, Governor, Control, TileMap, SOLID, ONEWAY, HURT, LEFT, RIGHT, UP, DOWN, art, flip, turn, silhouette, outline,
  sheet, put, Layer, gradient, reflect, dots, Particles, Light, Shade, fan, pool, corners, Puffs, Clouds, Solid, pics, holeOf, glowOf, font, Font, Ink, inkFor, Label, badge, Menu, optionItems, Store, follow, Paint, mk, ctx,
  U, version: 1 };
})();
