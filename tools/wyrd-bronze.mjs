#!/usr/bin/env node
/* Kharrow's menus are old bronze out of the ground: this casts the pieces and packs them in the page.

     node tools/wyrd-bronze.mjs                      # casts them all and writes them into games/wyrd/index.html
     node tools/wyrd-bronze.mjs --sheet /tmp/b       # …and leaves each piece there as a picture, to look at

   Each piece is made of flat shapes laid one on another, as the skill bar in the game is, with its five tones, a chamfer
   lit from up and left, the facets of a hammer, and the green of the ground low down. It's slow work, so it's done here
   once and never on a player's box: the page carries the pictures (WebP, by cwebp), in a <style id="bronze"> of their own
   that nothing else is written in. Sizes are in u, a hundredth of the picture's height, 10.8 dots each (a 1080-line TV).
   How a piece is used (its size, what of it stretches) is in the page's own style. */
import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import zlib from "node:zlib"; import { execFileSync } from "node:child_process"; import { fileURLToPath } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url)), PAGE = path.join(HERE, "../deploy/sofa-box/games/wyrd/index.html");
const SHEET = process.argv.indexOf("--sheet") > 0 ? process.argv[process.argv.indexOf("--sheet") + 1] : null;
const TAU = Math.PI * 2, PI = Math.PI, clamp = (v, a, b) => v < a ? a : v > b ? b : v, K = 10.8;

// ---------------------------------------------------------------- the caster
const hash0 = (i, j, s) => { let n = Math.imul(i, 374761393) + Math.imul(j, 668265263) + Math.imul(s | 0, 1274126177) | 0; n = Math.imul(n ^ n >>> 13, 1274126177); return ((n ^ n >>> 16) >>> 0) / 4294967296; };
const TAB = new Float32Array(16384); for (let i = 0; i < 16384; i++) TAB[i] = hash0(i, i >> 5, 7);
const hash = (i, j, s) => TAB[(Math.imul(i, 7919) + Math.imul(j, 1181) + Math.imul(s, 3407)) & 16383];
const vn = (x, y, s) => { const i = Math.floor(x), j = Math.floor(y); let a = x - i, b = y - j; a = a * a * (3 - 2 * a); b = b * b * (3 - 2 * b); const p = hash(i, j, s), q = hash(i + 1, j, s), r = hash(i, j + 1, s), t = hash(i + 1, j + 1, s); return p + (q - p) * a + (r - p) * b + (p - q - r + t) * a * b; };
const CELL = [0, 0];                                   // (the nearest cell's own number, and how near its edge)
function cell(x, y, s) { const i = Math.floor(x), j = Math.floor(y); let d1 = 9, d2 = 9, id = 0; for (let b = -1; b < 2; b++) for (let a = -1; a < 2; a++) { const p = i + a, q = j + b, dx = p + hash(p, q, s) - x, dy = q + hash(p, q, s + 7) - y, d = dx * dx + dy * dy; if (d < d1) { d2 = d1; d1 = d; id = hash(p, q, s + 3); } else if (d < d2) d2 = d; } CELL[0] = id; CELL[1] = Math.sqrt(d2) - Math.sqrt(d1); return id; }
const RAMP = [[23, 15, 8], [74, 47, 24], [125, 83, 43], [217, 168, 96], [240, 220, 176]], RGB = [0, 0, 0], hexRGB = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
function tone(t) { t = clamp(t, 0, 1) * 4; const i = Math.min(3, t | 0), f = t - i, a = RAMP[i], b = RAMP[i + 1]; RGB[0] = a[0] + (b[0] - a[0]) * f; RGB[1] = a[1] + (b[1] - a[1]) * f; RGB[2] = a[2] + (b[2] - a[2]) * f; }
// s: the shape; t: its tone (0 dark to 1 pale, or a function of the place); c: a flat colour in place of bronze; a: how solid;
// b, g: the chamfer's width and how strongly it's lit; f, fs: facets, their strength and size; v: green of the ground; soft: a blurred edge
function cast(w, h, ops, k) {
  const W = Math.max(1, Math.round(w * k)), H = Math.max(1, Math.round(h * k)), A = new Float32Array(W * H * 4), e = 0.05;
  for (const o of ops) {
    const s = o.s, B = o.box || [0, 0, w, h], x0 = Math.max(0, Math.floor(B[0] * k)), y0 = Math.max(0, Math.floor(B[1] * k)), x1 = Math.min(W, Math.ceil(B[2] * k)), y1 = Math.min(H, Math.ceil(B[3] * k)), C = o.c ? hexRGB(o.c) : null, al = o.a == null ? 1 : o.a, sf = o.soft || 1 / k;
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
      const u = (x + 0.5) / k, v = (y + 0.5) / k, d = s(u, v); let q = d / sf + 0.5; if (!(q > 0)) continue; if (q > 1) q = 1; if (o.soft) q = q * q * (3 - 2 * q);
      let sh = 0; if (o.b && d < o.b) sh = (o.g || 0.3) * (0.5 * (s(u + e, v) - d) + 0.86 * (s(u, v + e) - d)) / e;
      if (o.f) sh += (cell(u / (o.fs || 2.4), v / (o.fs || 2.4), 5) - 0.5) * o.f;
      if (C) { const m = clamp(Math.abs(sh), 0, 1), z = sh > 0 ? 255 : 10; RGB[0] = C[0] + (z - C[0]) * m; RGB[1] = C[1] + (z - C[1]) * m; RGB[2] = C[2] + (z - C[2]) * m; }
      else { const t = (typeof o.t === "function" ? o.t(u, v) : o.t) + sh; tone(t); const g = o.v ? (typeof o.v === "function" ? o.v(u, v) : o.v) : 0;
        if (g > 0) { const m = g * clamp((vn(u * 0.42, v * 0.6, 11) * 0.65 + vn(u * 1.5, v * 1.5, 12) * 0.35 - 0.5) * 5, 0, 1), l = 0.42 + t * 0.9; RGB[0] += (72 * l - RGB[0]) * m; RGB[1] += (128 * l - RGB[1]) * m; RGB[2] += (108 * l - RGB[2]) * m; } }
      q *= al; const i = (y * W + x) * 4, r = 1 - q; A[i] = A[i] * r + RGB[0] * q; A[i + 1] = A[i + 1] * r + RGB[1] * q; A[i + 2] = A[i + 2] * r + RGB[2] * q; A[i + 3] = A[i + 3] * r + q;
    }
  }
  const D = Buffer.alloc(W * H * 4);
  for (let i = 0; i < A.length; i += 4) { const a = A[i + 3]; if (!a) continue; for (let c = 0; c < 3; c++) D[i + c] = clamp(Math.round(A[i + c] / a), 0, 255); D[i + 3] = Math.round(a * 255); }
  return { W, H, D };
}
// shapes
const disc = (cx, cy, r) => (x, y) => r - Math.hypot(x - cx, y - cy);
const box = (cx, cy, hw, hh) => (x, y) => Math.min(hw - Math.abs(x - cx), hh - Math.abs(y - cy));
const rough = (x, y) => (vn(x * 0.4, y * 0.4, 21) - 0.5) * 0.09;
// a strip: a cast bar whose ends splay and whose corners reach out, as old ingots' do
const strip = (cx, cy, hw, hh, fl, cr) => (x, y) => { const X = Math.min(1, Math.abs(x - cx) / hw), Y = Math.abs(y - cy), p = X * X * X * X, q = Math.min(1, Y / hh); const d = Math.min(hh + fl * p * p * p - Y, hw - cr * (1 - q * q) - Math.abs(x - cx)); return d > 1.2 || d < -2 ? d : d + rough(x, y); };
const link = (cx, cy, rx, ry) => (x, y) => { const dy = Math.max(0, Math.abs(y - cy) - (ry - rx)); return rx - Math.hypot(x - cx, dy); };
const less = (a, b) => (x, y) => Math.min(a(x, y), -b(x, y));
const grow = (s, n) => (x, y) => s(x, y) + n, shift = (s, dx, dy) => (x, y) => s(x - dx, y - dy);
const around = (x, y, r) => [x - r, y - r, x + r, y + r], BLACK = "#0a0705";
// a boss with a stone in it: the bar's own end, disc on disc
function boss(x, y, r, col, dull) { const b = around(x, y, r * 1.4); return [
  { s: disc(x, y + r * 0.2, r * 1.1), c: BLACK, a: 0.45, soft: 0.6, box: b }, { s: disc(x, y, r), t: 0, box: b }, { s: disc(x - r * 0.04, y - r * 0.05, r * 0.85), t: dull ? 0.5 : 0.78, box: b }, { s: disc(x + r * 0.06, y + r * 0.08, r * 0.79), t: dull ? 0.24 : 0.48, box: b }, { s: disc(x, y, r * 0.46), c: "#0b0910", box: b }, { s: disc(x, y, r * 0.32), c: col, b: r * 0.32, g: 0.36, box: b }]; }
const rivet = (x, y, r, t) => [{ s: disc(x, y, r * 1.45), t: 0, box: around(x, y, r * 2) }, { s: disc(x, y, r), t, b: r * 0.8, g: 0.3, box: around(x, y, r * 2) }];
// a row's strip, 3 u of air at its sides and 1 over and under it: dull, bright (chosen), or chosen and not to be had
function rowOps(w, h, how) {
  const cx = w / 2, cy = h / 2, hw = w / 2 - 3, hh = h / 2 - 1.35, S = strip(cx, cy, hw, hh, 0.35, 0.7), lit = how === "lit", off = how === "off", o = [];
  o.push({ s: shift(grow(S, 0.5), 0, 0.55), c: BLACK, a: 0.55, soft: 0.9 }, { s: grow(S, 0.34), t: 0 });
  if (lit) o.push({ s: S, t: 0.7, b: 0.5, g: 0.3, f: 0.04, fs: 3 }, { s: (x, y) => Math.min(S(x, y) - 0.5, cy + hh * 0.3 - y), t: 0.79, f: 0.06, fs: 3 });
  else o.push({ s: S, t: off ? 0.88 : 0.4, b: 0.34, g: off ? 0.2 : 0.3, v: off ? 0 : 0.5 }, { s: grow(S, off ? -0.5 : -0.42), t: 0 }, { s: grow(S, off ? -0.66 : -0.6), c: off ? "#33241a" : "#1b130d", f: 0.05, fs: 3 }, { s: box(cx, cy + hh - 0.86, hw - 1.6, 0.09), t: 0.34, a: 0.7 });
  if (lit || off) { const r = Math.min(2.75, hh * 0.86);
    if (lit) o.push({ s: box(cx, cy - hh + 0.78, hw - 5, 0.17), t: 1, a: 0.85 }); }
  return o;
}
// a heavy beam, for a heading: the skill bar's, with its light along the top and its notches
function beamOps(w, h, col, quiet, bossR) {
  const cx = w / 2, cy = h / 2, hw = w / 2 - 3.4, hh = h / 2 - 1.5, wet = (x, y) => 0.75 * clamp((y - cy) / hh * 0.9 + Math.pow(Math.abs(x - cx) / hw, 6) * 0.5, 0, 1), S = strip(cx, cy, hw, hh, 0.3, 0.5), o = [{ s: shift(grow(S, 0.5), 0, 0.7), c: BLACK, a: 0.55, soft: 1.1 }, { s: grow(S, 0.36), t: 0 }, { s: S, t: 0.26, b: 0.5, g: 0.24, f: 0.05, fs: 3.4, v: wet }, { s: strip(cx, cy - hh * 0.12, hw - 0.7, hh * 0.72, 0, 0.3), t: quiet ? 0.36 : 0.48, f: 0.08, fs: 3.4, v: wet }, { s: box(cx, cy - hh * 0.8, hw - 2.6, 0.17), t: 0.78, a: 0.9 }];
  for (let i = 0; i < 3; i++) for (const e of [-1, 1]) { const x = cx + e * (hw - (bossR || 2.6) - 0.9 - i * 1.3); o.push({ s: box(x, cy + 0.2, 0.22, hh * 0.42), t: 0, a: 0.62, box: around(x, cy, hh) }); }
  for (const e of [-1, 1]) o.push(...boss(cx + e * hw, cy, bossR || 2.6, col)); return o;
}
// a setting for a thing, as the bar's sockets are: R, the well's radius; rim, its enamel; n beads on the collar tell how rare it is
function socketOps(w, R, rim, n, bright, m) {
  m = m || 1; const c = w / 2, o = [{ s: disc(c, c + 0.35 * m, R + 1.05 * m), c: BLACK, a: 0.5, soft: 0.8 }, { s: disc(c, c, R + 0.86 * m), t: 0 }, { s: disc(c - 0.09 * m, c - 0.13 * m, R + 0.6 * m), t: bright ? 1 : 0.75 }, { s: disc(c + 0.11 * m, c + 0.15 * m, R + 0.56 * m), t: bright ? 0.6 : 0.25 }, { s: disc(c, c, R + 0.4 * m), t: bright ? 0.88 : 0.5, f: 0.14, fs: 1.9, v: bright ? 0 : 0.35 }, { s: disc(c, c, R + 0.04), c: "#0b0910" }];
  if (rim) o.push({ s: disc(c, c, R - 0.12), c: rim, f: 0.1, fs: 1.7 }, { s: disc(c, c, R - (bright ? 0.2 : 0.64)), c: bright ? rim : "#0b0910", b: bright ? 0.5 : 0, g: 0.35 });
  if (bright) o.push({ s: less(disc(c, c, R - 0.5), disc(c, c, R - 0.8)), c: "#0b0910" });
  for (let i = 0; i < n; i++) { const a = (-0.62 + (i - (n - 1) / 2) * 0.36), x = c + Math.sin(a) * (R + 0.42), y = c - Math.cos(a) * (R + 0.42); o.push({ s: disc(x, y, 0.72), t: 0, box: around(x, y, 1) }, { s: disc(x, y, 0.5), t: 0.97, b: 0.4, g: 0.28, box: around(x, y, 1) }); }
  return o;
}
// what holds nothing: a hollow pressed in the ground, its lower lip catching the light
const hollowOps = (w, R) => { const c = w / 2; return [{ s: disc(c + 0.1, c + 0.16, R + 0.14), c: "#6a5238", a: 0.6 }, { s: disc(c, c, R), c: "#0b0807", a: 0.86 }, { s: disc(c + 0.3, c + 0.6, R - 0.75), c: "#1d1611", a: 0.75, soft: 0.8 }]; };
// a ring closed by a stone, at its foot or its head
function ringOps(cx, cy, r, hw, o2) {
  const o = o2 || {}, S = (x, y) => hw - Math.abs(Math.hypot(x - cx, y - cy) - r) + rough(x, y) * 0.4, q = [{ s: shift(grow(S, 0.5), 0, 0.5), c: BLACK, a: 0.5, soft: 0.9 }, { s: grow(S, 0.32), t: 0 }, { s: S, t: o.t == null ? 0.52 : o.t, b: hw * 0.62, g: 0.34, f: 0.1, fs: 2.4, v: o.v == null ? 0.4 : o.v }];
  if (o.end) q.push(...boss(cx, cy + (o.top ? -r : r), o.end, o.col));
  return q;
}
// a slab's frame, for a border-image: corners in 6 of its 24, a rod between them, slate within
function frameOps(lit) {
  const N = 24, m = x => Math.min(x, N - x), rod = (x, y) => { const a = Math.min(m(x), m(y)); return 0.36 - Math.abs(a - 1.3); }, plate = (x, y) => { const X = m(x), Y = m(y); return Math.min(X - 0.45, Y - 0.45, Math.hypot(X - 7, Y - 7) - 6.55, 5.9 - X, 5.9 - Y); };
  const o = [{ s: box(12, 12, 10.8, 10.8), c: "#14100d", a: 0.86 }, { s: grow(rod, 0.3), t: 0 }, { s: rod, t: lit ? 0.8 : 0.42, b: 0.3, g: 0.22 }, { s: grow(plate, 0.34), t: 0 }, { s: plate, t: lit ? 0.8 : 0.44, b: 0.45, g: 0.26, f: 0.1, fs: 2, v: 0.5 }];
  for (const x of [1.36, N - 1.36]) for (const y of [1.36, N - 1.36]) o.push(...rivet(x, y, 0.42, 0.74)); return o;
}
// the one who's gone: a stain in the ground with a pale edge, and what they wore lying on it
function graveOps() {
  const cap = (x0, y0, x1, y1, r0, r1) => (x, y) => { const dx = x1 - x0, dy = y1 - y0, t = clamp(((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy), 0, 1); return r0 + (r1 - r0) * t - Math.hypot(x - x0 - dx * t, y - y0 - dy * t); };
  const P = [disc(18, 7, 6.3), cap(18, 12, 18, 16, 2.6, 3), cap(18, 18.6, 18, 32, 6.4, 4.6), cap(12.6, 15.8, 23.4, 15.8, 2.9, 2.9), cap(11.8, 16, 7.4, 28, 2.4, 1.8), cap(7.4, 28, 8.4, 37, 1.8, 1.5), cap(24.2, 16, 28.6, 28, 2.4, 1.8), cap(28.6, 28, 27.4, 37, 1.8, 1.5), cap(15.4, 33, 12.8, 52, 2.9, 1.8), cap(20.6, 33, 23.2, 52, 2.9, 1.8)];
  const S = (x, y) => { let d = -9; for (const p of P) { const q = p(x, y); if (q > d) d = q; } return d + (vn(x * 0.5, y * 0.5, 31) - 0.5) * 0.9; };
  return [{ s: grow(S, 1.2), c: "#0a0706", a: 0.5, soft: 3.4 }, { s: S, c: "#33281e", a: 0.8, soft: 1.4 }, { s: (x, y) => 0.24 - Math.abs(S(x, y)) + (vn(x * 1.6, y * 1.6, 33) - 0.62) * 0.7, c: "#a08a68", a: 0.34, soft: 0.6 }];
}

// ---------------------------------------------------------------- our own capitals: cut as bars that thicken to their ends, a unit
// high. S: a bar from a point to a point; C: a bent one, its middle, radius and two angles (clockwise, from the right)
const S = (x0, y0, x1, y1, w) => { const dx = x1 - x0, dy = y1 - y0, L = Math.hypot(dx, dy); w = w || 0.095; return (x, y) => { const t = ((x - x0) * dx + (y - y0) * dy) / L, p = Math.abs((x - x0) * dy - (y - y0) * dx) / L, q = clamp(2 * t / L - 1, -1, 1), z = q * q; return Math.min(w * (0.84 + 0.36 * z * z) - p, t, L - t); }; };
const C = (cx, cy, r, a0, a1, w) => { w = w || 0.092; a0 *= PI / 180; a1 *= PI / 180; return (x, y) => { const dx = x - cx, dy = y - cy, R = Math.hypot(dx, dy); let a = Math.atan2(dy, dx); while (a < a0) a += TAU; while (a - TAU >= a0) a -= TAU; const d = w - Math.abs(R - r); if (a1 - a0 > 6.2) return d; if (a <= a1) return Math.min(d, (a - a0) * R, (a1 - a) * R); return Math.min(d, -Math.min(a - a1, a0 + TAU - a) * R); }; };
const V = x => S(x, 0, x, 1, 0.1), bowl = (y0, y1, x, w) => { const r = (y1 - y0) / 2, m = y0 + r; w = w || 0.088; return [(a, b) => Math.min(w - Math.abs((a < x ? Math.abs(b - m) : Math.hypot(a - x, b - m)) - r), a - 0.1)]; };
const GLYPH = {
  J: [0.56, [S(0.46, 0, 0.46, 0.66, 0.1), C(0.27, 0.68, 0.225, 0, 165, 0.09)]], Q: [1.02, [C(0.49, 0.5, 0.405, 0, 360, 0.095), S(0.55, 0.6, 0.98, 1.08, 0.085)]], Z: [0.7, [S(0.02, 0.09, 0.68, 0.09, 0.085), S(0.64, 0, 0.06, 1, 0.085), S(0.02, 0.91, 0.7, 0.91, 0.085)]], "'": [0.2, [S(0.1, 0, 0.1, 0.32, 0.09)]],
  A: [0.84, [S(0.44, -0.08, 0.05, 1.08), S(0.4, -0.08, 0.79, 1.08), S(0.2, 0.69, 0.64, 0.69, 0.07)]], B: [0.68, [V(0.1), ...bowl(0.088, 0.47, 0.33), ...bowl(0.47, 0.912, 0.36)]], C: [0.8, [C(0.5, 0.5, 0.41, 48, 312)]],
  D: [0.78, [V(0.1), ...bowl(0.088, 0.912, 0.27)]], E: [0.6, [V(0.1), S(0.1, 0.09, 0.57, 0.09, 0.085), S(0.1, 0.49, 0.48, 0.49, 0.075), S(0.1, 0.91, 0.59, 0.91, 0.085)]],
  F: [0.58, [V(0.1), S(0.1, 0.09, 0.57, 0.09, 0.085), S(0.1, 0.5, 0.48, 0.5, 0.075)]], G: [0.88, [C(0.5, 0.5, 0.41, 34, 312), S(0.79, 0.52, 0.79, 0.86, 0.085), S(0.52, 0.57, 0.86, 0.57, 0.075)]],
  H: [0.78, [V(0.1), V(0.68), S(0.1, 0.48, 0.68, 0.48, 0.075)]], I: [0.2, [V(0.1)]], K: [0.8, [V(0.1), S(0.77, -0.08, 0.1, 0.66), S(0.3, 0.36, 0.78, 1.08)]], L: [0.57, [V(0.1), S(0.1, 0.91, 0.56, 0.91, 0.085)]],
  M: [0.98, [V(0.1), V(0.88), S(0.06, -0.08, 0.52, 0.8, 0.08), S(0.92, -0.08, 0.46, 0.8, 0.08)]], N: [0.8, [V(0.1), V(0.7), S(0.05, -0.06, 0.75, 1.06, 0.085)]], O: [0.98, [C(0.49, 0.5, 0.405, 0, 360, 0.095)]],
  P: [0.68, [V(0.1), ...bowl(0.088, 0.54, 0.36)]], R: [0.78, [V(0.1), ...bowl(0.088, 0.52, 0.36), S(0.36, 0.5, 0.75, 1.08)]], S: [0.62, [C(0.31, 0.292, 0.205, 74, 338, 0.088), C(0.31, 0.703, 0.21, -106, 152, 0.088)]],
  T: [0.72, [V(0.36), S(0, 0.09, 0.72, 0.09, 0.085)]], U: [0.74, [(a, b) => (b < 0.63 ? 0.092 + 0.02 * Math.pow(1 - b / 0.63, 4) : 0.092) - Math.abs((b < 0.63 ? Math.abs(a - 0.37) : Math.hypot(a - 0.37, b - 0.63)) - 0.272)]], V: [0.8, [S(0.04, -0.08, 0.43, 1.08), S(0.76, -0.08, 0.37, 1.08)]],
  W: [1.2, [S(0.03, -0.08, 0.36, 1.08, 0.088), S(0.3, 1.08, 0.61, -0.08, 0.08), S(0.59, -0.08, 0.9, 1.08, 0.08), S(1.17, -0.08, 0.84, 1.08, 0.088)]], X: [0.8, [S(0.05, -0.08, 0.75, 1.08), S(0.75, -0.08, 0.05, 1.08)]], Y: [0.78, [S(0.04, -0.08, 0.42, 0.6), S(0.74, -0.08, 0.36, 0.6), S(0.39, 0.46, 0.39, 1)]]
};
const glyph = (list, x0, y0, H) => (x, y) => { const a = (x - x0) / H, b = (y - y0) / H; let d = -9; for (const s of list) { const q = s(a, b); if (q > d) d = q; } return Math.min(d, b, 1 - b) * H; };
function setWord(text, H, gap) { let x = 0; const out = []; for (const ch of text) { if (ch === " ") { x += H * 0.42; continue; } const g = GLYPH[ch]; out.push({ ch, x, w: g[0] * H }); x += g[0] * H + gap * H; } out.w = x - gap * H; return out; }
function wordOps(text, H, px, py, gap, tn, green) {
  const ops = [[], [], []], word = setWord(text, H, gap);
  for (const q of word) { const s = glyph(GLYPH[q.ch][1], px + q.x, py, H), B = [px + q.x - 1.4, py - 1.4, px + q.x + q.w + 1.4, py + H + 1.6]; ops[0].push({ s: shift(grow(s, 0.45), 0, H * 0.05), c: BLACK, a: 0.6, soft: 0.7, box: B }); ops[1].push({ s: grow(s, Math.min(0.36, H * 0.045)), t: 0, box: B }); ops[2].push({ s, t: tn, b: H * 0.045, g: 0.26, f: 0.07, fs: H * 0.2, v: green || 0, box: B }); }
  return { ops: ops[0].concat(ops[1], ops[2]), word };
}

// ---------------------------------------------------------------- the pieces, and the rule each is packed in
const STONE = "#9a5cff", PIECES = [];
const piece = (name, w, h, ops, rule, o = {}) => PIECES.push({ name, w, h, ops, rule, k: K * (o.k || 1), q: o.q || 82 });
const src = u => `{ border-image-source: ${u}; }`, back = u => `{ background-image: ${u}; }`;
// a row's strip: dull, chosen, chosen and not to be had; its stone and its rivet
const ROW = ".item:not(.slot):not(.card):not(.sk)";
piece("row", 40, 9.2, rowOps(40, 9.2, "dull"), u => ROW + " " + src(u));
piece("lit", 40, 9.2, rowOps(40, 9.2, "lit"), u => ROW + ".on, .sk.on .cap " + src(u));
piece("litoff", 40, 9.2, rowOps(40, 9.2, "off"), u => ROW + ".on.off " + src(u));
const NOTCH = [7.1, 8.1].map(x => ({ s: box(x, 3.6, 0.2, 1.5), t: 0, a: 0.6 }));
piece("boss", 9, 7, [...NOTCH, ...boss(3.5, 3.4, 2.75, STONE)], u => ROW + ".on::before, " + ROW + ".on::after " + back(u));
piece("dullboss", 9, 7, boss(3.5, 3.4, 2.75, "#4a3a5c", true), u => ROW + ".on.off::before, " + ROW + ".on.off::after " + back(u));
piece("rivet", 2, 2, rivet(1, 1, 0.46, 0.55), u => ROW + "::before, " + ROW + "::after " + back(u));
// a heading's beam, a slab's frame, a chosen slab's, and a link of chain
piece("beam", 72, 11, beamOps(72, 11, STONE, true, 2.9), u => ".beam, #skills .menu::before " + src(u));
piece("frame", 24, 24, frameOps(), u => ".slab, #dock, .card " + src(u));
piece("framelit", 24, 24, frameOps(true), u => ".card.on " + src(u));
piece("link", 2.4, 3.3, (() => { const o = link(1.2, 1.65, 0.98, 1.9), i = link(1.2, 1.65, 0.42, 1.34); return [{ s: less(grow(o, 0.18), grow(i, 0.1)), t: 0 }, { s: less(o, grow(i, 0.08)), t: 0.5, b: 0.3, g: 0.34 }]; })(), u => ".chain " + back(u));
// settings: a collar with a bead for each step of rarity, dull and rubbed bright; and the hollow where nothing lies
piece("hollow", 10.8, 10.8, hollowOps(10.8, 4.5), u => ".slot " + back(u));
for (let n = 0; n < 5; n++) piece("set" + n, 10.8, 10.8, socketOps(10.8, 4.35, "", n, false), u => `.slot.pic[data-r="${n}"] ` + back(u));
for (let n = 0; n < 5; n++) piece("lit" + n, 10.8, 10.8, socketOps(10.8, 4.35, "", n, true), u => `.slot.pic.on[data-r="${n}"] ` + back(u));
piece("ring", 20, 20, socketOps(20, 7.1, "", 0, false, 1.9), u => ".bigring " + back(u));
piece("ringlit", 20, 20, socketOps(20, 7.1, "", 0, true, 2.1).slice(0, 6), u => ".sk.on .bigring " + back(u));
piece("grave", 36, 56, graveOps(), u => "#worn " + back(u), { k: 0.5, q: 60 });
// the thread, wound three times round what's chosen and hanging a little below it
piece("wound", 6, 10, (() => {
  const o = [], turn = (x0, y0, x1, y1, r) => { const s = (x, y) => { const dx = x1 - x0, dy = y1 - y0, t = clamp(((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy), 0, 1); return r - Math.hypot(x - x0 - dx * t, y - y0 - dy * t); };
    o.push({ s: shift(grow(s, 0.3), 0.12, 0.2), c: BLACK, a: 0.5, soft: 0.4 }, { s: grow(s, 0.16), c: "#1d0b38" }, { s, c: STONE, b: r, g: 0.5 }, { s: shift(grow(s, -r * 0.62), -r * 0.24, -r * 0.1), c: "#e6d4ff", a: 0.9 }); };
  turn(3.0, 0, 3.0, 1.1, 0.3); for (let i = 0; i < 3; i++) turn(1.5 + i * 1.05, 8.3, 2.15 + i * 1.05, 1.05, 0.42); turn(4.1, 8.2, 4.45, 9.6, 0.24); return o; })(), u => ".wound " + back(u));
// the letters of a heading, a cap's height each side to side (the page cuts them out: see .cast), and the game's name
const CAP = 5.7, PAD = 1.1, LET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ'";
{ const ops = [[], [], []]; let x = 0; const at = [], n = v => Math.round(v * 1000) / 1000;
  for (const ch of LET) { const g = GLYPH[ch], w = g[0] * CAP, s = glyph(g[1], x + PAD, PAD, CAP), B = [x, 0, x + w + PAD * 2, CAP + PAD * 2];
    ops[0].push({ s: shift(grow(s, 0.45), 0, CAP * 0.05), c: BLACK, a: 0.6, soft: 0.7, box: B }); ops[1].push({ s: grow(s, Math.min(0.36, CAP * 0.045)), t: 0, box: B }); ops[2].push({ s, t: 0.9, b: CAP * 0.045, g: 0.26, f: 0.07, fs: CAP * 0.2, box: B });
    at.push([ch, x, w]); x += w + PAD * 2; }
  const W = Math.ceil(x), H = CAP + PAD * 2;             // (in em: an em is a capital's height)
  piece("letters", W, H, ops.flat(), u => `.cast i ${back(u).replace(" }", ` background-size: ${n(W / CAP)}em ${n(H / CAP)}em; height: ${n(H / CAP)}em; margin: ${n(-PAD / CAP)}em ${n(0.13 - PAD / CAP)}em ${n(-PAD / CAP)}em ${n(-PAD / CAP)}em; }`)}\n` +
    at.map(([ch, x0, w]) => `.cast .l${ch === "'" ? "_" : ch} { width: ${n((w + PAD * 2) / CAP)}em; background-position: ${n(-x0 / CAP)}em 0; }`).join(" ")); }
{ const H = 12.9, px = 3, py = 4, up = (x, y) => clamp(1.5 - 1.75 * ((y - py) / H) + (vn(x * 0.32, y * 0.5, 41) - 0.5) * 0.9, 0, 1), tn = (x, y) => 0.5 + 0.38 * up(x, y), gr = (x, y) => 0.85 * (1 - up(x, y));
  const a = wordOps("KHARR", H, px, py, 0.1, tn, gr), R = H * 0.445, ox = px + a.word.w + H * 0.1 + R + 1.35, oy = py + H / 2, wx = ox + R + 1.35 + H * 0.08, b = wordOps("W", H, wx, py, 0, tn, gr), w = Math.ceil(wx + b.word.w + 3);
  console.log(`the name: ${w} x ${H + 9} u, its thread from ${(ox / w * 100).toFixed(2)}% across, ${((oy + R + 2) / (H + 9) * 100).toFixed(2)}% down`);
  piece("name", w, H + 9, a.ops.concat(b.ops, ringOps(ox, oy, R, 1.35, { t: tn, v: gr, end: 2.3, col: STONE })), u => "h1.logo " + back(u), { q: 78 }); }
function earth() {                                     // slate and dug earth, under a menu that covers the picture
  const W = 640, H = 360, D = Buffer.alloc(W * H * 4);
  for (let y = 0, i = 0; y < H; y++) for (let x = 0; x < W; x++, i += 4) { const u = x / 3.6, v = y / 3.6, wx = (vn(u * 0.12, v * 0.12, 1) - 0.5) * 6, wy = (vn(u * 0.12, v * 0.12, 2) - 0.5) * 6, id = cell((u + wx) / 13, (v + wy) / 9, 9), seam = clamp(CELL[1] * 9, 0, 1), n = vn(u * 0.9, v * 0.9, 3) * 0.6 + vn(u * 2.7, v * 2.7, 4) * 0.4, dx = x / W - 0.5, dy = y / H - 0.42, l = (0.62 + id * 0.22 + (n - 0.5) * 0.42) * (0.6 + 0.4 * seam) * clamp(1.16 - 1.5 * (dx * dx + dy * dy), 0.3, 1.2);
    D[i] = 44 * l; D[i + 1] = 36 * l; D[i + 2] = 29 * l; D[i + 3] = 255; }
  return { W, H, D };
}
PIECES.push({ name: "earth", pic: earth, q: 46, rule: u => ".screen.solid, #loading " + back(u) });

// ---------------------------------------------------------------- packed
function png({ W, H, D }) {
  const T = new Int32Array(256).map((_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n; }), crc = b => { let c = -1; for (const x of b) c = T[(c ^ x) & 255] ^ c >>> 8; return ~c >>> 0; };
  const chunk = (t, d) => { const b = Buffer.concat([Buffer.from(t), d]), o = Buffer.alloc(b.length + 8); o.writeUInt32BE(d.length, 0); b.copy(o, 4); o.writeUInt32BE(crc(b), b.length + 4); return o; };
  const h = Buffer.alloc(13); h.writeUInt32BE(W, 0); h.writeUInt32BE(H, 4); h[8] = 8; h[9] = 6; const raw = Buffer.alloc((W * 4 + 1) * H); for (let y = 0; y < H; y++) D.copy(raw, y * (W * 4 + 1) + 1, y * W * 4, (y + 1) * W * 4);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", h), chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "bronze-")), css = []; let dots = 0, bytes = 0;
try {
  if (SHEET) fs.mkdirSync(SHEET, { recursive: true });
  for (const p of PIECES) {
    const pic = p.pic ? p.pic() : cast(p.w, p.h, p.ops, p.k), a = path.join(tmp, p.name + ".png"), b = path.join(tmp, p.name + ".webp"); fs.writeFileSync(a, png(pic)); if (SHEET) fs.copyFileSync(a, path.join(SHEET, p.name + ".png"));
    execFileSync("cwebp", ["-quiet", "-m", "6", "-q", String(p.q), "-alpha_q", "90", a, "-o", b]); const d = fs.readFileSync(b); dots += pic.W * pic.H; bytes += d.length;
    console.log(p.name.padEnd(9), pic.W + "x" + pic.H, d.length); css.push("  " + p.rule(`url(data:image/webp;base64,${d.toString("base64")})`).replace(/\n/g, "\n  "));
  }
} finally { fs.rmSync(tmp, { recursive: true, force: true }); }
const html = fs.readFileSync(PAGE, "utf8"), from = html.indexOf('<style id="bronze">'), to = html.indexOf("</style>", from);
const block = '<style id="bronze">\n  /* the bronze, cast by tools/wyrd-bronze.mjs: changed there, never here */\n' + css.join("\n") + "\n";
if (from < 0) throw new Error("the page has no <style id=\"bronze\"> to put them in");
fs.writeFileSync(PAGE, html.slice(0, from) + block + html.slice(to)); console.log(PIECES.length + " pieces, " + (dots / 1e6).toFixed(2) + " M dots, " + Math.round(bytes / 1024) + " KB");
