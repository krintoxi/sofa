/* Low3D: the Sofa Box game engine, for the box's own page games. One file, offline, no libraries, loaded like pad.js
   (<script src="../pad.js"></script><script src="../low3d.js"></script>); each game is one page on top of it.
   Made to stay smooth on a Raspberry Pi 3 (1 GB) and to look better on a Pi 4 or 5: it finds out what the browser has,
   tests it once (~2 s), starts on a quality rung to match and keeps the frame rate steady by stepping rungs while the
   game plays. 3D is WebGL 1 at a small size the browser scales up, flat-shaded meshes made in code, one draw call each,
   nothing made new while a game plays. With no WebGL, or a software one, the same world is drawn in 2D: a mode-7
   ground, the sky, and sprites baked once from the same meshes. See ENGINE.md beside it for how to make a game.

   Hardware:  probe(), bench(), plan(), LADDER, Governor, rows() and line() (what was found, to show)
   Drawing:   GL (lit and glowing meshes, a sea, a sky), Flat (the 2D renderer), Mesh (building meshes), bake() (mesh to
              sprite), Kit (trees, rocks, buildings, buoys, shadows, far hills), Chunks (a world's still things), M4,
              Rig (bodies: a skeleton and poses as numbers, each pose baked into one mesh, or one body moved between
              poses: bind(), mix(), Skin)
   Moving:    Path (smooth lines to race or ride along), Trail (wakes, light trails), Particles, camera(), chase(), orbit(),
              Follow (above and behind one on foot, the player moving it up and down and round)
   The rest:  game() (the screen, tuning, the loop), begin() (a frame in either renderer), Input (controller first, the
              box's echo keys handled), Menu (screens worked with a controller), Synth (effects, a music sequencer,
              drones), U (small tools) */
(function () {
"use strict";
if (window.Low3D) return;
const TAU = Math.PI * 2;

// ---------------------------------------------------------------- what the browser gives
const NAMES = { pi3: "Raspberry Pi 3 class (VideoCore IV)", pi4: "Raspberry Pi 4 class (VideoCore VI)", pi5: "Raspberry Pi 5 class (VideoCore VII)",
  software: "software (no GPU)", none: "no WebGL", mobile: "a mobile GPU", desktop: "a desktop GPU" };
function family(r) {
  r = String(r || "").toLowerCase();
  if (!r.trim()) return "none";
  if (/swiftshader|llvmpipe|softpipe|lavapipe|software|basic render/.test(r)) return "software";
  if (/\bvc4\b|videocore iv|v3d 2\./.test(r)) return "pi3";
  if (/v3d 4\.|videocore vi\b/.test(r)) return "pi4";
  if (/v3d [7-9]\.|videocore vii/.test(r)) return "pi5";
  if (/mali|adreno|powervr|vivante|lima|panfrost|etnaviv|tegra/.test(r)) return "mobile";
  return "desktop";
}
function drop(g) { try { const l = g && g.getExtension("WEBGL_lose_context"); if (l) l.loseContext(); } catch (e) { /* gone already */ } }
function probe() {
  const ua = navigator.userAgent || "";
  const p = { webgl1: false, webgl2: false, renderer: "", vendor: "", masked: "", version: "", glsl: "", maxTex: 0, derivatives: false,
    vao: false, highp: false, caveat: false, software: false, family: "none", cores: navigator.hardwareConcurrency || 0,
    memory: navigator.deviceMemory || 0, ua, chrome: (ua.match(/Chrom(?:e|ium)\/(\d+)/) || [])[1] || "",
    arch: !/linux|android|cros/i.test(ua) ? "" : /aarch64|arm64/i.test(ua) ? "arm64" : /armv\d|\barm\b/i.test(ua) ? "arm" : /x86_64|x64/i.test(ua) ? "x86-64" : "",
    dpr: devicePixelRatio || 1, screen: screen.width + "×" + screen.height, view: innerWidth + "×" + innerHeight };
  try { const g2 = document.createElement("canvas").getContext("webgl2"); p.webgl2 = !!g2; drop(g2); } catch (e) { /* none */ }
  let gl = null;
  try {
    gl = document.createElement("canvas").getContext("webgl", { failIfMajorPerformanceCaveat: true });
    if (!gl) {                                       // only with a "major performance caveat": Chromium's software WebGL
      const c = document.createElement("canvas");
      gl = c.getContext("webgl") || c.getContext("experimental-webgl");
      p.caveat = !!gl;
    }
  } catch (e) { gl = null; }
  if (gl) {
    p.webgl1 = true;
    const dbg = gl.getExtension("WEBGL_debug_renderer_info");
    p.masked = String(gl.getParameter(gl.RENDERER) || "");
    p.renderer = String((dbg && gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL)) || p.masked);
    p.vendor = String((dbg && gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL)) || gl.getParameter(gl.VENDOR) || "");
    p.version = String(gl.getParameter(gl.VERSION) || ""); p.glsl = String(gl.getParameter(gl.SHADING_LANGUAGE_VERSION) || "");
    p.maxTex = gl.getParameter(gl.MAX_TEXTURE_SIZE) || 0;
    p.derivatives = !!gl.getExtension("OES_standard_derivatives");
    p.vao = !!gl.getExtension("OES_vertex_array_object");
    const hp = gl.getShaderPrecisionFormat(gl.FRAGMENT_SHADER, gl.HIGH_FLOAT);
    p.highp = !!(hp && hp.precision > 0);
    drop(gl);
  }
  p.family = p.webgl1 ? family(p.renderer + " " + p.vendor) : "none";
  p.software = p.family === "software" || p.caveat;
  if (p.software) p.family = "software";
  p.name = NAMES[p.family];
  p.key = [p.family, p.renderer, p.chrome, p.cores, p.memory].join("|");   // what a saved tuning belongs to
  return p;
}

// ---------------------------------------------------------------- matrices (column-major, in place)
const M4 = {
  ident(o) { o.fill(0); o[0] = o[5] = o[10] = o[15] = 1; return o; },
  persp(o, fovy, aspect, near, far) {
    const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
    o.fill(0); o[0] = f / aspect; o[5] = f; o[10] = (far + near) * nf; o[11] = -1; o[14] = 2 * far * near * nf; return o;
  },
  ortho(o, l, r, b, t, n, f) {                       // a box seen square on (the sun's view, for shadows)
    o.fill(0); o[0] = 2 / (r - l); o[5] = 2 / (t - b); o[10] = -2 / (f - n); o[12] = -(r + l) / (r - l); o[13] = -(t + b) / (t - b); o[14] = -(f + n) / (f - n); o[15] = 1; return o;
  },
  look(o, ex, ey, ez, tx, ty, tz, ux, uy, uz) {
    let zx = ex - tx, zy = ey - ty, zz = ez - tz, l = 1 / (Math.sqrt(zx * zx + zy * zy + zz * zz) || 1); zx *= l; zy *= l; zz *= l;
    let xx = uy * zz - uz * zy, xy = uz * zx - ux * zz, xz = ux * zy - uy * zx; l = 1 / (Math.sqrt(xx * xx + xy * xy + xz * xz) || 1); xx *= l; xy *= l; xz *= l;
    const yx = zy * xz - zz * xy, yy = zz * xx - zx * xz, yz = zx * xy - zy * xx;
    o[0] = xx; o[1] = yx; o[2] = zx; o[3] = 0; o[4] = xy; o[5] = yy; o[6] = zy; o[7] = 0; o[8] = xz; o[9] = yz; o[10] = zz; o[11] = 0;
    o[12] = -(xx * ex + xy * ey + xz * ez); o[13] = -(yx * ex + yy * ey + yz * ez); o[14] = -(zx * ex + zy * ey + zz * ez); o[15] = 1; return o;
  },
  mul(o, a, b) {                                     // o = a × b (o may be a or b)
    let a0, a1, a2, a3;
    for (let i = 0; i < 4; i++) {
      const b0 = b[i * 4], b1 = b[i * 4 + 1], b2 = b[i * 4 + 2], b3 = b[i * 4 + 3];
      a0 = a[0] * b0 + a[4] * b1 + a[8] * b2 + a[12] * b3; a1 = a[1] * b0 + a[5] * b1 + a[9] * b2 + a[13] * b3;
      a2 = a[2] * b0 + a[6] * b1 + a[10] * b2 + a[14] * b3; a3 = a[3] * b0 + a[7] * b1 + a[11] * b2 + a[15] * b3;
      o[i * 4] = a0; o[i * 4 + 1] = a1; o[i * 4 + 2] = a2; o[i * 4 + 3] = a3;
    }
    return o;
  },
  // turned by yaw (about y: 0 faces +z), then pitch (nose down), then roll; sized s; at x y z
  model(o, x, y, z, yaw, pitch, roll, s) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), cr = Math.cos(roll), sr = Math.sin(roll);
    o[0] = (cy * cr + sy * sp * sr) * s; o[1] = cp * sr * s; o[2] = (-sy * cr + cy * sp * sr) * s; o[3] = 0;
    o[4] = (-cy * sr + sy * sp * cr) * s; o[5] = cp * cr * s; o[6] = (sy * sr + cy * sp * cr) * s; o[7] = 0;
    o[8] = sy * cp * s; o[9] = -sp * s; o[10] = cy * cp * s; o[11] = 0;
    o[12] = x; o[13] = y; o[14] = z; o[15] = 1; return o;
  },
  planes(o, m) {                                     // the view's six planes (for culling), each a b c d, unit length
    for (let i = 0; i < 6; i++) {
      const r = i >> 1, s = i & 1 ? -1 : 1;
      let a = m[3] + s * m[r], b = m[7] + s * m[4 + r], c = m[11] + s * m[8 + r], d = m[15] + s * m[12 + r];
      const l = 1 / (Math.sqrt(a * a + b * b + c * c) || 1); o[i * 4] = a * l; o[i * 4 + 1] = b * l; o[i * 4 + 2] = c * l; o[i * 4 + 3] = d * l;
    }
    return o;
  },
  sees(p, x, y, z, r) {                              // a sphere in the view?
    for (let i = 0; i < 24; i += 4) if (p[i] * x + p[i + 1] * y + p[i + 2] * z + p[i + 3] < -r) return false;
    return true;
  }
};

// ---------------------------------------------------------------- meshes, made in code
// Each vertex: position (3 floats), normal (3 bytes), color (4 bytes, the last see-through): 20 bytes.
function Mesh(cap) {
  this.cap = cap || 1024; this.n = 0;
  this.buf = new ArrayBuffer(this.cap * 20); this.f = new Float32Array(this.buf); this.i8 = new Int8Array(this.buf); this.u8 = new Uint8Array(this.buf);
  this.t = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0];   // where the next part goes: a 3×3 (turn and size) and a move
  this.jit = 0; this.seed = 1; this.alpha = 255; this.glow = 0;   // (glow: what's built from now on is its own light, 0 to 127)
  this.s = new Float32Array(3);                      // (the next vertex's place, for v())
}
Mesh.prototype = {
  room(k) {
    if (this.n + k <= this.cap) return;
    while (this.n + k > this.cap) this.cap *= 2;
    const b = new ArrayBuffer(this.cap * 20); new Uint8Array(b).set(this.u8);
    this.buf = b; this.f = new Float32Array(b); this.i8 = new Int8Array(b); this.u8 = new Uint8Array(b); this.vw = null; this.vw0 = null;
  },
  // parts from now on: sized (sx sy sz), turned (yaw about y, then pitch about x: π/2 lays what's built up y along +z,
  // then roll about z), moved to x y z
  at(x, y, z, yaw, sx, sy, sz, pitch, roll) {
    yaw = yaw || 0; sx = sx == null ? 1 : sx; sy = sy == null ? sx : sy; sz = sz == null ? sx : sz;
    const cy = Math.cos(yaw), sy_ = Math.sin(yaw), cp = Math.cos(pitch || 0), sp = Math.sin(pitch || 0), cr = Math.cos(roll || 0), sr = Math.sin(roll || 0), t = this.t;
    t[0] = (cy * cr + sy_ * sp * sr) * sx; t[1] = cp * sr * sx; t[2] = (-sy_ * cr + cy * sp * sr) * sx;
    t[3] = (-cy * sr + sy_ * sp * cr) * sy; t[4] = cp * cr * sy; t[5] = (sy_ * sr + cy * sp * cr) * sy;
    t[6] = sy_ * cp * sz; t[7] = -sp * sz; t[8] = cy * cp * sz;
    t[9] = x || 0; t[10] = y || 0; t[11] = z || 0; return this;
  },
  rnd() { let a = this.seed = (this.seed + 0x6D2B79F5) | 0; a = Math.imul(a ^ (a >>> 15), 1 | a); a = (a + Math.imul(a ^ (a >>> 7), 61 | a)) ^ a; return ((a ^ (a >>> 14)) >>> 0) / 4294967296; },
  // (e, the vertex's last spare byte, 0 to 127: in a world with its light baked in, how much it's its own light; among
  // see-through things (GL.fx), how much it's light added rather than paint laid over)
  put(x, y, z, nx, ny, nz, r, g, b, a, e) {
    const i = this.n++, f = i * 5, o = i * 20;
    this.f[f] = x; this.f[f + 1] = y; this.f[f + 2] = z;
    this.i8[o + 12] = Math.round(nx * 127); this.i8[o + 13] = Math.round(ny * 127); this.i8[o + 14] = Math.round(nz * 127); this.i8[o + 15] = e || 0;
    this.u8[o + 16] = r; this.u8[o + 17] = g; this.u8[o + 18] = b; this.u8[o + 19] = a;
  },
  // The same without garbage, for meshes built again every frame. A call that's handed numbers with fractions has
  // each of them made anew on the heap (V8 boxes them), unless it happens to be inlined: at 60 frames a second and a
  // thousand vertices that is megabytes a second for the collector, and its pauses are the stutters on a Pi 3. So:
  // the place into m.s (m.s[0] = x; m.s[1] = y; m.s[2] = z: stores into a typed array make nothing), then v() with
  // whole numbers only.
  v(r, g, b, a, e) {
    const i = this.n++, f = i * 5, o = i * 20, s = this.s;
    this.f[f] = s[0]; this.f[f + 1] = s[1]; this.f[f + 2] = s[2]; this.i8[o + 13] = 127; this.i8[o + 15] = e;
    this.u8[o + 16] = r; this.u8[o + 17] = g; this.u8[o + 18] = b; this.u8[o + 19] = a;
  },
  // a triangle (its corners in the part's own space), lit flat; with an "outside" point it faces away from that point
  tri(ax, ay, az, bx, by, bz, cx, cy, cz, col, ox, oy, oz) {
    const t = this.t;
    const Ax = t[0] * ax + t[3] * ay + t[6] * az + t[9], Ay = t[1] * ax + t[4] * ay + t[7] * az + t[10], Az = t[2] * ax + t[5] * ay + t[8] * az + t[11];
    let Bx = t[0] * bx + t[3] * by + t[6] * bz + t[9], By = t[1] * bx + t[4] * by + t[7] * bz + t[10], Bz = t[2] * bx + t[5] * by + t[8] * bz + t[11];
    let Cx = t[0] * cx + t[3] * cy + t[6] * cz + t[9], Cy = t[1] * cx + t[4] * cy + t[7] * cz + t[10], Cz = t[2] * cx + t[5] * cy + t[8] * cz + t[11];
    let ux = Bx - Ax, uy = By - Ay, uz = Bz - Az, vx = Cx - Ax, vy = Cy - Ay, vz = Cz - Az;
    let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const l = Math.hypot(nx, ny, nz); if (l < 1e-9) return this;
    nx /= l; ny /= l; nz /= l;
    if (ox != null) {
      const Ox = t[0] * ox + t[3] * oy + t[6] * oz + t[9], Oy = t[1] * ox + t[4] * oy + t[7] * oz + t[10], Oz = t[2] * ox + t[5] * oy + t[8] * oz + t[11];
      if (nx * ((Ax + Bx + Cx) / 3 - Ox) + ny * ((Ay + By + Cy) / 3 - Oy) + nz * ((Az + Bz + Cz) / 3 - Oz) < 0) {
        nx = -nx; ny = -ny; nz = -nz;
        let q = Bx; Bx = Cx; Cx = q; q = By; By = Cy; Cy = q; q = Bz; Bz = Cz; Cz = q;
      }
    }
    let r = (col >> 16) & 255, g = (col >> 8) & 255, b = col & 255;
    if (this.jit) { const k = 1 + (this.rnd() * 2 - 1) * this.jit; r = Math.min(255, r * k) | 0; g = Math.min(255, g * k) | 0; b = Math.min(255, b * k) | 0; }
    this.room(3);
    const e = this.glow || 0;
    this.put(Ax, Ay, Az, nx, ny, nz, r, g, b, this.alpha, e); this.put(Bx, By, Bz, nx, ny, nz, r, g, b, this.alpha, e); this.put(Cx, Cy, Cz, nx, ny, nz, r, g, b, this.alpha, e);
    return this;
  },
  quad(ax, ay, az, bx, by, bz, cx, cy, cz, dx, dy, dz, col, ox, oy, oz) {
    this.tri(ax, ay, az, bx, by, bz, cx, cy, cz, col, ox, oy, oz);
    return this.tri(ax, ay, az, cx, cy, cz, dx, dy, dz, col, ox, oy, oz);
  },
  both(ax, ay, az, bx, by, bz, cx, cy, cz, col) {     // seen from both sides (a flag, a blade of weed)
    this.tri(ax, ay, az, bx, by, bz, cx, cy, cz, col);
    return this.tri(ax, ay, az, cx, cy, cz, bx, by, bz, col);
  },
  box(x, y, z, w, h, d, col, top) {
    const x0 = x - w / 2, x1 = x + w / 2, y0 = y, y1 = y + h, z0 = z - d / 2, z1 = z + d / 2, cy = y + h / 2;
    this.quad(x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1, col, x, cy, z); this.quad(x1, y0, z0, x0, y0, z0, x0, y1, z0, x1, y1, z0, col, x, cy, z);
    this.quad(x1, y0, z1, x1, y0, z0, x1, y1, z0, x1, y1, z1, col, x, cy, z); this.quad(x0, y0, z0, x0, y0, z1, x0, y1, z1, x0, y1, z0, col, x, cy, z);
    this.quad(x0, y1, z1, x1, y1, z1, x1, y1, z0, x0, y1, z0, top == null ? col : top, x, cy, z);
    return this.quad(x0, y0, z0, x1, y0, z0, x1, y0, z1, x0, y0, z1, col, x, cy, z);
  },
  // rings of points up a stack: rings [[radius, y], ...], n sides, each band its own color; a cap on top (when it narrows to a
  // point it's a cone); jit: how uneven each point is (a rock), from the mesh's seed
  stack(rings, n, cols, capCol, jit, rot) {
    rot = rot || 0; jit = jit || 0;
    const pts = [];
    for (let k = 0; k < rings.length; k++) {
      const ring = [];
      for (let i = 0; i < n; i++) {
        const a = rot + i / n * TAU, r = rings[k][0] * (1 + (jit ? (this.rnd() * 2 - 1) * jit : 0)), y = rings[k][1] + (jit && k ? (this.rnd() * 2 - 1) * jit * rings[k][0] * 0.4 : 0);
        ring.push([Math.cos(a) * r, y, Math.sin(a) * r]);
      }
      pts.push(ring);
    }
    for (let k = 0; k + 1 < pts.length; k++) {
      const A = pts[k], B = pts[k + 1], my = (rings[k][1] + rings[k + 1][1]) / 2, col = Array.isArray(cols) ? cols[Math.min(k, cols.length - 1)] : cols;
      for (let i = 0; i < n; i++) {
        const j = (i + 1) % n;
        if (rings[k + 1][0] === 0) this.tri(A[i][0], A[i][1], A[i][2], A[j][0], A[j][1], A[j][2], B[i][0], B[i][1], B[i][2], col, 0, my, 0);
        else this.quad(A[i][0], A[i][1], A[i][2], A[j][0], A[j][1], A[j][2], B[j][0], B[j][1], B[j][2], B[i][0], B[i][1], B[i][2], col, 0, my, 0);
      }
    }
    const T = pts[pts.length - 1], tr = rings[rings.length - 1];
    if (capCol != null && tr[0] > 0) {
      let cx = 0, cy = 0, cz = 0;
      for (const p of T) { cx += p[0]; cy += p[1]; cz += p[2]; }
      cx /= n; cy /= n; cz /= n;
      for (let i = 0; i < n; i++) { const j = (i + 1) % n; this.tri(T[i][0], T[i][1], T[i][2], T[j][0], T[j][1], T[j][2], cx, cy, cz, capCol, cx, cy - 1, cz); }
    }
    return this;
  },
  ico(r, col) {                                      // a small gem (an octahedron)
    const P = [[r, 0, 0], [-r, 0, 0], [0, r * 1.3, 0], [0, -r * 1.3, 0], [0, 0, r], [0, 0, -r]];
    const F = [[0, 2, 4], [4, 2, 1], [1, 2, 5], [5, 2, 0], [4, 3, 0], [1, 3, 4], [5, 3, 1], [0, 3, 5]];
    for (const f of F) this.tri(P[f[0]][0], P[f[0]][1], P[f[0]][2], P[f[1]][0], P[f[1]][1], P[f[1]][2], P[f[2]][0], P[f[2]][1], P[f[2]][2], col, 0, 0, 0);
    return this;
  },
  // A low ball (an ellipsoid): its middle x y z and its half-sizes rx ry rz in the part's own space, built through
  // this.t as tri() builds (it never moves the frame: a body bound with Rig.bind keeps it on its joint). n sides round
  // and n/2 bands from pole to pole, rounded down and 3 at the least: 2n(bands - 1) triangles (n 4: 16, 5: 20, 6: 24,
  // 7: 28, 8: 48). smooth: each corner faces out from the middle as the ball's own surface does there (the ellipsoid's
  // normal carried exactly through the part's turn and size, uneven sizes too), so a head or a hand shades round under
  // a soft light; flat otherwise, each face as tri() lights it. jit, glow and alpha as tri() takes them.
  ball(x, y, z, rx, ry, rz, col, n, smooth) { return ballOn(this, x, y, z, rx, 0, 0, 0, ry, 0, 0, 0, rz, col, n, smooth); },
  disc(r, n, y, col) {                               // flat, facing up
    for (let i = 0; i < n; i++) {
      const a = i / n * TAU, b = (i + 1) / n * TAU;
      this.tri(0, y, 0, Math.cos(a) * r, y, Math.sin(a) * r, Math.cos(b) * r, y, Math.sin(b) * r, col, 0, y - 1, 0);
    }
    return this;
  },
  // the triangles as plain arrays (for baking sprites): [ax, ay, az, bx, by, bz, cx, cy, cz, nx, ny, nz, r, g, b, a] each
  tris() {
    const out = [];
    for (let i = 0; i + 2 < this.n; i += 3) {
      const t = [];
      for (let k = 0; k < 3; k++) t.push(this.f[(i + k) * 5], this.f[(i + k) * 5 + 1], this.f[(i + k) * 5 + 2]);
      const o = i * 20;
      t.push(this.i8[o + 12] / 127, this.i8[o + 13] / 127, this.i8[o + 14] / 127, this.u8[o + 16], this.u8[o + 17], this.u8[o + 18], this.u8[o + 19]);
      out.push(t);
    }
    return out;
  },
  bounds() {                                         // a sphere round it: x y z r
    if (!this.n) return [0, 0, 0, 0];
    let x0 = Infinity, y0 = Infinity, z0 = Infinity, x1 = -Infinity, y1 = -Infinity, z1 = -Infinity;
    for (let i = 0; i < this.n; i++) {
      const x = this.f[i * 5], y = this.f[i * 5 + 1], z = this.f[i * 5 + 2];
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; if (z < z0) z0 = z; if (z > z1) z1 = z;
    }
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, cz = (z0 + z1) / 2;
    let r = 0;
    for (let i = 0; i < this.n; i++) { const dx = this.f[i * 5] - cx, dy = this.f[i * 5 + 1] - cy, dz = this.f[i * 5 + 2] - cz, d = dx * dx + dy * dy + dz * dz; if (d > r) r = d; }   // (no Math.hypot: it makes memory each call, and a streamed world's chunks are measured as they come)
    return [cx, cy, cz, Math.sqrt(r)];
  }
};
// A ball on three half-axes (a b c, any three that aren't flat: a ball turned or leaning in the part's own space, as a
// thumb or a curled finger is), its middle at x y z; b runs pole to pole. Mesh.ball is this with the axes square to
// the part's. Built through m.t alone. Its corners: the unit ball's (s), carried by K (the axes through m.t, as
// columns); their facing: K's cofactors times s (the inverse-transpose, but for its length), turned round when K
// mirrors, then made unit length. Each face is wound to face out from the middle, as tri() winds it.
const BALL = { p: new Float64Array(64 * 6) };
function ballOn(m, x, y, z, ax, ay, az, bx, by, bz, cx, cy, cz, col, n, smooth) {
  n = Math.max(3, n | 0 || 6);
  const bands = Math.max(3, n >> 1), nv = 2 + n * (bands - 1), t = m.t;
  if (BALL.p.length < nv * 6) BALL.p = new Float64Array(nv * 6);
  const P = BALL.p;
  // K: the three axes through the part's turn and size, then the middle
  const k0 = t[0] * ax + t[3] * ay + t[6] * az, k1 = t[1] * ax + t[4] * ay + t[7] * az, k2 = t[2] * ax + t[5] * ay + t[8] * az;
  const k3 = t[0] * bx + t[3] * by + t[6] * bz, k4 = t[1] * bx + t[4] * by + t[7] * bz, k5 = t[2] * bx + t[5] * by + t[8] * bz;
  const k6 = t[0] * cx + t[3] * cy + t[6] * cz, k7 = t[1] * cx + t[4] * cy + t[7] * cz, k8 = t[2] * cx + t[5] * cy + t[8] * cz;
  const ox = t[0] * x + t[3] * y + t[6] * z + t[9], oy = t[1] * x + t[4] * y + t[7] * z + t[10], oz = t[2] * x + t[5] * y + t[8] * z + t[11];
  // the cofactors (b × c, c × a, a × b), each a column; turned round if K mirrors
  let n0 = k4 * k8 - k5 * k7, n1 = k5 * k6 - k3 * k8, n2 = k3 * k7 - k4 * k6;
  let n3 = k7 * k2 - k8 * k1, n4 = k8 * k0 - k6 * k2, n5 = k6 * k1 - k7 * k0;
  let n6 = k1 * k5 - k2 * k4, n7 = k2 * k3 - k0 * k5, n8 = k0 * k4 - k1 * k3;
  if (k0 * n0 + k1 * n1 + k2 * n2 < 0) { n0 = -n0; n1 = -n1; n2 = -n2; n3 = -n3; n4 = -n4; n5 = -n5; n6 = -n6; n7 = -n7; n8 = -n8; }
  const corner = (i, su, sv, sw) => {
    const q = i * 6; P[q] = ox + k0 * su + k3 * sv + k6 * sw; P[q + 1] = oy + k1 * su + k4 * sv + k7 * sw; P[q + 2] = oz + k2 * su + k5 * sv + k8 * sw;
    const a = n0 * su + n3 * sv + n6 * sw, b = n1 * su + n4 * sv + n7 * sw, c = n2 * su + n5 * sv + n8 * sw, l = Math.sqrt(a * a + b * b + c * c) || 1;
    P[q + 3] = a / l; P[q + 4] = b / l; P[q + 5] = c / l;
  };
  corner(0, 0, 1, 0); corner(nv - 1, 0, -1, 0);
  for (let k = 1; k < bands; k++) {
    const th = k / bands * Math.PI, st = Math.sin(th), ct = Math.cos(th);
    for (let i = 0; i < n; i++) { const ph = i / n * TAU; corner(1 + (k - 1) * n + i, st * Math.cos(ph), ct, st * Math.sin(ph)); }
  }
  const R = (col >> 16) & 255, G = (col >> 8) & 255, Bc = col & 255, e = m.glow || 0;
  const face = (i0, i1, i2) => {
    let A = i0 * 6, B = i1 * 6, C = i2 * 6;
    const ux = P[B] - P[A], uy = P[B + 1] - P[A + 1], uz = P[B + 2] - P[A + 2], vx = P[C] - P[A], vy = P[C + 1] - P[A + 1], vz = P[C + 2] - P[A + 2];
    let fx = uy * vz - uz * vy, fy = uz * vx - ux * vz, fz = ux * vy - uy * vx;
    if (fx * (P[A] + P[B] + P[C] - 3 * ox) + fy * (P[A + 1] + P[B + 1] + P[C + 1] - 3 * oy) + fz * (P[A + 2] + P[B + 2] + P[C + 2] - 3 * oz) < 0) { const q = B; B = C; C = q; fx = -fx; fy = -fy; fz = -fz; }
    const l = Math.sqrt(fx * fx + fy * fy + fz * fz) || 1; fx /= l; fy /= l; fz /= l;
    let r = R, g = G, b = Bc;
    if (m.jit) { const j = 1 + (m.rnd() * 2 - 1) * m.jit; r = Math.min(255, r * j) | 0; g = Math.min(255, g * j) | 0; b = Math.min(255, b * j) | 0; }
    m.room(3);
    const put = q => m.put(P[q], P[q + 1], P[q + 2], smooth ? P[q + 3] : fx, smooth ? P[q + 4] : fy, smooth ? P[q + 5] : fz, r, g, b, m.alpha, e);
    put(A); put(B); put(C);
  };
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n;
    face(0, 1 + i, 1 + j);
    for (let k = 1; k + 1 < bands; k++) { const a = 1 + (k - 1) * n, c = a + n; face(a + i, a + j, c + j); face(a + i, c + j, c + i); }
    face(nv - 1, 1 + (bands - 2) * n + j, 1 + (bands - 2) * n + i);
  }
  return m;
}

// ---------------------------------------------------------------- the WebGL 1 renderer
const LIT_VS = `
attribute vec3 aPos; attribute vec3 aNor; attribute vec4 aCol;
uniform mat4 uVP; uniform mat4 uM; uniform vec3 uSun; uniform vec3 uSunCol; uniform vec3 uAmb; uniform vec3 uGround;
uniform vec3 uEye; uniform vec2 uFog; uniform vec4 uTint; uniform vec2 uWrap;
varying vec3 vCol; varying float vFog;
void main() {
  vec4 w = uM * vec4(aPos, 1.0);
  vec3 n = normalize((uM * vec4(aNor, 0.0)).xyz);
  float d = max((dot(n, uSun) + uWrap.x) * uWrap.y, 0.0);
  vec3 c = aCol.rgb * uTint.rgb;
  vCol = mix(c * (mix(uGround, uAmb, 0.5 + 0.5 * n.y) + uSunCol * d), c, uTint.a);
  vFog = clamp((length(w.xyz - uEye) - uFog.x) / (uFog.y - uFog.x), 0.0, 1.0);
  gl_Position = uVP * w;
}`;
const LIT_FS = `
precision mediump float;
uniform vec3 uFogCol; varying vec3 vCol; varying float vFog;
void main() { gl_FragColor = vec4(mix(vCol, uFogCol, vFog), 1.0); }`;
const GLOW_VS = `
attribute vec3 aPos; attribute vec4 aCol;
uniform mat4 uVP; uniform mat4 uM; uniform vec3 uEye; uniform vec2 uFog; uniform vec4 uTint; uniform float uPoint;
varying vec4 vCol;
void main() {
  vec4 w = uM * vec4(aPos, 1.0);
  float f = clamp((length(w.xyz - uEye) - uFog.x) / (uFog.y - uFog.x), 0.0, 1.0);
  vCol = vec4(aCol.rgb * uTint.rgb, aCol.a * uTint.a * (1.0 - f));
  gl_Position = uVP * w;
  gl_PointSize = uPoint / max(gl_Position.w, 0.5);
}`;
const GLOW_FS = `
precision mediump float;
uniform float uRound; varying vec4 vCol;
void main() {
  float a = vCol.a;
  if (uRound > 0.5) { vec2 d = gl_PointCoord - 0.5; float r = dot(d, d) * 4.0; if (r > 1.0) discard; a *= 1.0 - r * r; }
  gl_FragColor = vec4(vCol.rgb, a);
}`;
// the sea: the course's own picture laid on the water (shallows, weed, pads drawn in it), lit by the sun; with WAVES, the
// water rises and falls and each facet catches the light (flat, from the screen's derivatives)
const SEA_VS = `
attribute vec3 aPos;
uniform mat4 uVP; uniform vec3 uEye; uniform vec4 uMap; uniform float uTime; uniform float uWave;
varying vec2 vUV; varying vec3 vRel;
void main() {
  vec3 p = aPos;
#ifdef WAVES
  vec2 e = (p.xz - uMap.xy) * uMap.zw;             // (calm at the picture's edge, where the flat sea carries on)
  float edge = clamp(min(min(e.x, 1.0 - e.x), min(e.y, 1.0 - e.y)) * 12.0, 0.0, 1.0);
  p.y += (sin(p.x * 0.09 + uTime * 1.1) * 0.55 + sin(p.z * 0.071 - uTime * 0.9) * 0.45 + sin((p.x - p.z) * 0.043 + uTime * 0.6) * 0.5) * uWave * edge;
#endif
  vUV = (p.xz - uMap.xy) * uMap.zw;
  vRel = p - uEye;
  gl_Position = uVP * vec4(p, 1.0);
}`;
const SEA_FS = `
#ifdef WAVES
#extension GL_OES_standard_derivatives : enable
#endif
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uTex; uniform vec3 uFogCol; uniform vec2 uFog; uniform vec3 uSun; uniform vec3 uSunCol; uniform vec3 uAmb; uniform vec3 uSkyCol;
varying vec2 vUV; varying vec3 vRel;
void main() {
  vec3 c = texture2D(uTex, vUV).rgb;
  float dist = length(vRel);
#ifdef WAVES
  vec3 n = normalize(cross(dFdx(vRel), dFdy(vRel)));
  if (n.y < 0.0) n = -n;
  vec3 v = -vRel / dist;
  float fr = pow(1.0 - max(dot(n, v), 0.0), 3.0);
  float sp = pow(max(dot(reflect(-uSun, n), v), 0.0), 120.0);
  c = mix(c * mix(vec3(1.0), uAmb + uSunCol * max(dot(n, uSun), 0.0), 0.5), uSkyCol, fr * 0.45) + uSunCol * sp * 0.45;
#else
  c = c * mix(vec3(1.0), uAmb + uSunCol * max(uSun.y, 0.0), 0.35);   // (the sea's picture is painted as it should look: lit gently)
#endif
  gl_FragColor = vec4(mix(c, uFogCol, clamp((dist - uFog.x) / (uFog.y - uFog.x), 0.0, 1.0)), 1.0);
}`;
const SKY_VS = `
attribute vec2 aXY;
uniform vec3 uF; uniform vec3 uR; uniform vec3 uU;
varying vec3 vDir;
void main() { vDir = uF + uR * aXY.x + uU * aXY.y; gl_Position = vec4(aXY, 1.0, 1.0); }`;
const SKY_FS = `
precision mediump float;
uniform vec3 uTop; uniform vec3 uHorizon; uniform vec3 uSun; uniform vec3 uSunCol; uniform vec3 uFogCol;
varying vec3 vDir;
void main() {
  vec3 d = normalize(vDir);
  vec3 c = mix(uHorizon, uTop, smoothstep(0.0, 0.55, d.y));
  c = mix(uFogCol, c, smoothstep(-0.02, 0.12, d.y));
#ifdef SUN
  float s = max(dot(d, uSun), 0.0);
  c += uSunCol * (pow(s, 600.0) * 1.2 + pow(s, 12.0) * 0.22);
#endif
  gl_FragColor = vec4(c, 1.0);
}`;

// ---- the second way to draw a world, made for a Pi 3's GPU (VC4) and better on the rest. What costs a VC4 time is
// vertices worked on (twice each: once to sort them into tiles, once to draw), fragments with long shaders, draw calls
// (each a trip through the browser's GPU process) and, most of all, every pixel the browser lays over the canvas at
// the TV's full size. So: a still world's light is worked out once, as it's built, and kept in its colours
// (Mesh.light): its shader only moves and fogs. The sky is one painted picture on a dome. The water is one sheet with
// the world's picture, ripples and glints on it, see-through at a glancing angle so that what's drawn under it shows:
// the world drawn again upside down (mirror images, as old consoles did floors). Every see-through thing goes into one
// mesh (fx) and everything written on the screen into another (UI), each drawn with one call.
// The deep look (GL.deep), for machines with room to spare: what the plain shaders work out a corner, worked out a pixel.
// Stone, earth and rock get their relief from tiling pictures (Kit.relief: which way each point leans, its height, its
// stain) laid on the world from above and from the sides; the light baked into the world is turned by that relief; up to
// eight lamps light what's near them; and what's worn smooth has a shine where a lamp or the sun meets the eye.
const DEEP_FS = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#endif
uniform vec3 uEye; uniform vec3 uSun; uniform vec3 uSunCol; uniform vec3 uAmb; uniform vec3 uGround; uniform vec2 uWrap;
uniform vec4 uDeep;                                  // a pattern's share of a metre, how deep the relief, how strong the stain, how much shine
uniform vec4 uLampAt[8]; uniform vec3 uLampCol[8]; uniform float uLamps;
uniform sampler2D uCloudTex; uniform vec4 uCloud;    // the clouds' shadows: how far they've drifted, their share of a metre, how dark (0: none)
varying vec3 vP; varying vec4 vN;
// how much of the light gets by the clouds here: they lie along the sun's way, so a shadow goes up a wall as it goes over the ground
float cloudsOver(vec3 p) {
  if (uCloud.w <= 0.0) return 1.0; vec2 q = (p.xz - uSun.xz * (p.y / max(uSun.y, 0.2))) * uCloud.z + uCloud.xy;
  return 1.0 - uCloud.w * smoothstep(0.42, 0.68, texture2D(uCloudTex, q).r * 0.72 + texture2D(uCloudTex, q * 3.0 + 0.37).r * 0.28);
}
vec3 lightOn(vec3 n) { return mix(uGround, uAmb, 0.5 + 0.5 * n.y) + uSunCol * max((dot(n, uSun) + uWrap.x) * uWrap.y, 0.0); }
vec3 lampsOn(vec3 p, vec3 n, vec3 e, vec3 own, float shine) {
  vec3 sum = vec3(0.0);
  for (int i = 0; i < 8; i++) {
    if (float(i) >= uLamps) break;
    vec3 l = uLampAt[i].xyz - p; float d2 = dot(l, l), k = max(1.0 - d2 * uLampAt[i].w, 0.0); if (k <= 0.0) continue;
    l *= inversesqrt(max(d2, 0.0001)); float s = max(dot(n, normalize(l + e)), 0.0); s *= s; s *= s; s *= s; s *= s;
    sum += uLampCol[i] * (k * k) * (own * max(dot(n, l) * 0.85 + 0.15, 0.0) + shine * s);
  }
  return sum;
}`;
const STILL_VS = `
attribute vec3 aPos; attribute vec4 aNor; attribute vec4 aCol;
uniform mat4 uVP; uniform vec3 uEye; uniform vec2 uAir; uniform vec3 uFogCol; uniform vec3 uFogSun; uniform vec3 uSun; uniform vec3 uShine; uniform float uFlip; uniform float uCap;
#ifdef WIND
uniform vec3 uWind;                                  // time, how far a thing that gives way is pushed (metres), how fast the gusts come
#endif
#ifdef SHADE
uniform mat4 uLVP;                                   // the sun's view of the movers (GL.shadows)
varying vec3 vLS; varying float vOff;
#endif
#ifdef DEEP
varying vec3 vP; varying vec4 vN; varying float vOwn;
#endif
varying vec3 vCol; varying vec4 vFog;
void main() {
  vec3 p = aPos;
#ifdef DEEP
  vP = aPos; vOwn = aNor.w; vN = vec4(aNor.xyz, (1.0 - aNor.w) * step(0.986, aCol.a) * (1.0 + step(0.99, aCol.a) * step(aCol.a, 0.9945)));   // (w: does it have relief? 0 not: grass, or a light of its own; 1 the ground's; 2 dressed stone's, Mesh.STONE)
#endif
#ifdef WIND
  float give = (1.0 - aCol.a) * step(aCol.a, 0.986) * uWind.y;   // (a vertex's alpha: 252/255 and over stand still, less gives way: Mesh.sway, Mesh.LAID)
  p.x += give * sin(uWind.x * uWind.z + aPos.x * 0.35 + aPos.z * 0.27);
  p.z += give * 0.6 * sin(uWind.x * uWind.z * 0.77 + aPos.x * 0.21 - aPos.z * 0.4);
#endif
#ifdef SHADE
  vLS = (uLVP * vec4(p, 1.0)).xyz * 0.5 + 0.5;
  vOff = max(step(0.986, aCol.a) * step(aCol.a, 0.99), step(0.5, aNor.w));   // (a laid shadow, Mesh.LAID, is in shadow already; a light of its own isn't darkened)
#endif
  p.y = mix(p.y, -max(p.y, 0.0), uFlip);             // (its mirror image: what's above the water, under it)
  vec3 rel = p - uEye; float d = length(rel);
  float s = max(dot(rel, uSun) / d, 0.0);
  vFog = vec4(mix(uFogCol, uFogSun, s * s * s), clamp((d - uAir.x) * uAir.y, 0.0, 1.0));   // the air's colour that way, and how much of it
  vCol = mix(min(aCol.rgb * uShine, vec3(uCap)), aCol.rgb, aNor.w);   // (what's lit, held under uCap: see GL.hold; what's a light of its own, as it is)
  gl_Position = uVP * vec4(p, 1.0);
}`;
const STILL_FS = `
precision mediump float;
varying vec3 vCol; varying vec4 vFog;
#ifdef SHADE
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#endif
uniform sampler2D uShadeTex; uniform vec4 uShadeK;  // how dark (0.58), a pixel of the picture (1 / its side), the bias, how much (the sun's height fades it)
varying vec3 vLS; varying float vOff;
float sunOn(vec2 uv) { vec4 c = texture2D(uShadeTex, uv); return step(vLS.z - uShadeK.z, dot(c.rg, vec2(1.0, 1.0 / 255.0))); }
#endif
#ifdef DEEP
uniform sampler2D uTopTex; uniform sampler2D uSideTex; varying float vOwn;
#endif
void main() {
  vec3 c = vCol;
#ifdef DEEP
  vec3 n = normalize(vN.xyz), e_ = normalize(uEye - vP); float sky_ = cloudsOver(vP);
  if (vN.w > 0.5) {
    vec3 w = abs(n); w = w * w * w * w; w /= w.x + w.y + w.z; vec3 q = vP * uDeep.x;
    float st = step(1.5, vN.w);
    vec4 a = mix(texture2D(uTopTex, q.xz), texture2D(uSideTex, q.xz * 1.7 + 0.2), st), b = texture2D(uSideTex, q.xy), d = texture2D(uSideTex, q.zy), wide = texture2D(uTopTex, q.xz * 0.137 + 0.31);
    vec4 m = a * w.y + b * w.z + d * w.x; vec2 ta = a.rg - 0.5, tb = b.rg - 0.5, td = d.rg - 0.5;
    float near = 1.0 - 0.75 * vFog.a;                 // (far off, the relief is let go: it would only shimmer)
    vec3 bump = vec3(ta.x, 0.0, ta.y) * w.y + vec3(tb.x, tb.y, 0.0) * w.z + vec3(0.0, td.y, td.x) * w.x, n2 = normalize(n - bump * uDeep.y * near * (1.0 - 0.45 * st));
    vec3 l0 = lightOn(n), own = c / max(l0, vec3(0.16));
    c *= clamp(lightOn(n2) / max(l0, vec3(0.05)), 0.35, 2.2) * sky_;
    c *= 1.0 + ((m.a - 0.5) * 1.3 + (wide.a - 0.5) * 0.9) * uDeep.z; c *= mix(1.0, 0.62 + 0.62 * m.b, near * min(1.0, uDeep.y));   // (stained; and dark in the cracks)
    vec3 h = normalize(uSun + e_); float s = max(dot(n2, h), 0.0); s = pow(s, 24.0) * uDeep.w * m.b;
    c += uSunCol * (s * 0.35 * sky_) + lampsOn(vP, n2, e_, min(own, vec3(1.2)) * (0.55 + 0.6 * m.b), uDeep.w * m.b);
  } else c = c * mix(sky_, 1.0, vOwn) + lampsOn(vP, n, e_, min(c / max(lightOn(n), vec3(0.2)), vec3(1.0)), 0.0) * (1.0 - vOwn);
#endif
#ifdef SHADE
  vec2 e = min(vLS.xy, 1.0 - vLS.xy);
  if (vOff < 0.5 && min(e.x, e.y) > 0.0) {
    float t = uShadeK.y; vec2 q = vLS.xy / t - 0.5, f = fract(q), b = (floor(q) + 0.5) * t;   // (four looks, blended by where between them: a soft edge, not steps)
    float s = mix(mix(sunOn(b), sunOn(b + vec2(t, 0.0)), f.x), mix(sunOn(b + vec2(0.0, t)), sunOn(b + vec2(t, t)), f.x), f.y);
    c *= mix(1.0, uShadeK.x, (1.0 - s) * uShadeK.w * clamp(min(e.x, e.y) * 14.0, 0.0, 1.0));   // (fading out at the picture's edge)
  }
#endif
  gl_FragColor = vec4(mix(c, vFog.rgb, vFog.a), 1.0);
}`;
// the movers seen from the sun: how far each pixel of them is, kept in two bytes (GL.shadows)
const CAST_VS = `
attribute vec3 aPos;
uniform mat4 uLVP; uniform mat4 uM;
void main() { gl_Position = uLVP * (uM * vec4(aPos, 1.0)); }`;
const CAST_FS = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
void main() { vec2 e = fract(vec2(1.0, 255.0) * gl_FragCoord.z); e.x -= e.y / 255.0; gl_FragColor = vec4(e, 0.0, 1.0); }`;
// things that move (lit as they turn), with the same air as the still world and a mirror image of their own
const MOVE_VS = `
attribute vec3 aPos; attribute vec4 aNor; attribute vec4 aCol;
uniform mat4 uVP; uniform mat4 uM; uniform vec3 uSun; uniform vec3 uSunCol; uniform vec3 uAmb; uniform vec3 uGround;
uniform vec3 uEye; uniform vec2 uAir; uniform vec3 uFogCol; uniform vec3 uFogSun; uniform vec4 uTint; uniform float uFlip; uniform float uRim; uniform float uCap; uniform vec2 uWrap;
varying vec3 vCol; varying vec4 vFog;
#ifdef DEEP
varying vec3 vP; varying vec4 vN; varying float vRim;
#endif
void main() {
  vec4 w = uM * vec4(aPos, 1.0);
  vec3 n = normalize((uM * vec4(aNor.xyz, 0.0)).xyz);
  vec3 rel = w.xyz - uEye; float d = length(rel);
  float rim = 1.0 + dot(n, rel) / d; rim = clamp(rim, 0.0, 1.0); rim *= rim;   // its edge catches the sky's light
  vec3 c = aCol.rgb * uTint.rgb;
  vec3 lit = c * (mix(uGround, uAmb, 0.5 + 0.5 * n.y) + uSunCol * max((dot(n, uSun) + uWrap.x) * uWrap.y, 0.0)) + uAmb * (rim * uRim);
  vCol = mix(min(lit, vec3(uCap)), c, max(uTint.a, aNor.w));
#ifdef DEEP
  vCol = c; vP = w.xyz; vN = vec4(n, max(uTint.a, aNor.w)); vRim = uRim;
#endif
  w.y = mix(w.y, -w.y, uFlip);
  rel = w.xyz - uEye; d = length(rel);
  float s = max(dot(rel, uSun) / d, 0.0);
  vFog = vec4(mix(uFogCol, uFogSun, s * s * s), clamp((d - uAir.x) * uAir.y, 0.0, 1.0));
  gl_Position = uVP * w;
}`;
// (and a pixel at a time, on the deep look: round where the body is round, a lamp's light on the side that faces it)
const MOVE_FS = `
uniform float uCap; varying vec3 vCol; varying vec4 vFog; varying float vRim;
void main() {
  vec3 n = normalize(vN.xyz), e = normalize(uEye - vP), h = normalize(uSun + e); float rim = clamp(1.0 - dot(n, e), 0.0, 1.0), s = pow(max(dot(n, h), 0.0), 20.0);
  vec3 lit = vCol * lightOn(n) * cloudsOver(vP) + uAmb * (rim * rim * vRim) + uSunCol * s * 0.12 + lampsOn(vP, n, e, vCol, 0.1);
  gl_FragColor = vec4(mix(mix(min(lit, vec3(uCap)), vCol, vN.w), vFog.rgb, vFog.a), 1.0);
}`;
// The same two for a body that stands between two of its shapes (GL.body): both are given, and how far it is from one to
// the other. Made from the text above, which the rest go on using as it is.
function between(vs) {
  return vs.replace("attribute vec3 aPos;", "attribute vec3 aPos; attribute vec3 aPos2; uniform float uMix;").replace("vec4(aPos, 1.0)", "vec4(mix(aPos, aPos2, uMix), 1.0)")
    .replace("attribute vec4 aNor;", "attribute vec4 aNor; attribute vec3 aNor2;").replace("vec4(aNor.xyz, 0.0)", "vec4(facing(), 0.0)")
    .replace("void main() {", vs.includes("aNor") ? "vec3 facing() { vec3 n = mix(aNor.xyz, aNor2, uMix); return dot(n, n) < 0.0001 ? aNor.xyz : n; }   // (turned right over, half way there: it faces nowhere)\nvoid main() {" : "void main() {");
}
// And for a body in a coat (GL.wear): its colour is read from a picture, a pixel at a time. The corner sends the light that
// falls on it, its shade in it (vCol), the sky's light on its edge and the most any of it may be (vEdge), and what isn't lit:
// the tint, and how much is its own light (vOwn). The pixel does with them what MOVE_VS does for a painted body: a picture of
// one colour looks as that paint does (but where a light shade would take the paint past white: paint stops there, a coat doesn't;
// and under hold() on the plain look, which stops paint a corner at a time and a coat a pixel at a time: a little lighter at that edge).
function coated(vs) {
  return between(vs).replace("attribute vec4 aCol;", "attribute vec4 aCol; attribute vec2 aCoat; varying vec2 vCoat;\n#ifndef DEEP\nvarying vec4 vEdge; varying vec4 vOwn;\n#endif")
    .replace("vec3 c = aCol.rgb * uTint.rgb;", "vec3 c = uTint.rgb * (aCol.a * 1.275); vCoat = aCoat;")   // (the shade a corner: 200 is as painted)
    .replace("vCol = mix(min(lit, vec3(uCap)), c, max(uTint.a, aNor.w));", "\n#ifndef DEEP\n  vEdge = vec4(uAmb * (rim * uRim), uCap); vCol = lit - vEdge.rgb; vOwn = vec4(c, max(uTint.a, aNor.w));\n#endif");
}
const COAT_IN = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
varying highp vec2 vCoat;                            // (mediump is too coarse to find a place in a big picture)
#else
varying vec2 vCoat;
#endif
uniform sampler2D uCoat;`;
const COAT_FS = `
precision mediump float;` + COAT_IN + `
varying vec3 vCol; varying vec4 vEdge; varying vec4 vOwn; varying vec4 vFog;
void main() {
  vec3 t = texture2D(uCoat, vCoat).rgb;
  gl_FragColor = vec4(mix(mix(min(t * vCol + vEdge.rgb, vec3(vEdge.a)), t * vOwn.rgb, vOwn.a), vFog.rgb, vFog.a), 1.0);
}`;
const COATDEEP_FS = COAT_IN + MOVE_FS.replace(/vCol/g, "own").replace("varying vec3 own;", "varying vec3 vCol;").replace("void main() {", "void main() {\n  vec3 own = vCol * texture2D(uCoat, vCoat).rgb;");
// the sky: a picture on a dome round the eye (its place on the picture in each vertex's colour: red across, green down)
const DOME_VS = `
attribute vec3 aPos; attribute vec4 aCol;
uniform mat4 uSkyVP; uniform float uFlip; uniform float uTurn;
varying vec2 vUV;
void main() {
  vec3 p = aPos; p.y = mix(p.y, -p.y, uFlip);
  vUV = vec2(aCol.x + uTurn, aCol.y);
  gl_Position = (uSkyVP * vec4(p, 1.0)).xyww;
}`;
const DOME_FS = `
precision mediump float;
uniform sampler2D uTex; uniform vec3 uShine; varying vec2 vUV;
void main() { gl_FragColor = vec4(texture2D(uTex, vUV).rgb * uShine, 1.0); }`;
// the water. Its colour from the world's picture (uTex: shallows, weed, shadows; its alpha: how near the shore), two
// layers of ripples that drift across each other (uDet: red and green), glints where they cross, most towards the sun's
// mirror image, foam that comes in to the shore in bands, and the air. Its alpha is how much of it hides what's under:
// little at a glancing angle (the sky and the mirror images show), more looking down.
// RICH (a Pi 4 and up): the ripples bend what's under and the glints are sharper.
const WATER_VS = `
attribute vec3 aPos;
uniform mat4 uVP; uniform vec3 uEye; uniform vec4 uMap; uniform vec4 uDrift; uniform vec2 uGrain;
varying vec2 vUV; varying vec3 vRel; varying vec4 vW;
void main() {
  vUV = (aPos.xz - uMap.xy) * uMap.zw;
  vRel = aPos - uEye;
  vW = vec4(aPos.xz * uGrain.x + uDrift.xy, aPos.zx * uGrain.y + uDrift.zw);
  gl_Position = uVP * vec4(aPos, 1.0);
}`;
const WATER_FS = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uTex; uniform sampler2D uDet;
uniform vec3 uFogCol; uniform vec3 uFogSun; uniform vec2 uAir; uniform vec3 uSun; uniform vec3 uGlint; uniform vec3 uFoam; uniform vec4 uK; uniform float uTime; uniform vec3 uShine;
varying vec2 vUV; varying vec3 vRel; varying vec4 vW;
void main() {
  float d = length(vRel);
  vec3 v = vRel / d;
  vec3 r1 = texture2D(uDet, vW.xy).rgb; float r2 = texture2D(uDet, vW.zw).g;
  float n = (r1.r + r2) * (0.35 + 1.3 * r1.b);                         // the nets of light: either one's lines, coming and going with the swells
#ifdef RICH
  vec4 m = texture2D(uTex, vUV + (n - 0.3) * 0.0016);
#else
  vec4 m = texture2D(uTex, vUV);
#endif
  float s = max(v.x * uSun.x - v.y * uSun.y + v.z * uSun.z, 0.0);     // towards the sun's mirror image
  s *= s; s *= s; float s8 = s * s;
  float g = n * (uK.z + s8 * 1.1 + s * 0.2) + r1.r * r2 * 0.6;         // brightest in the sun's path, and where two lines cross
  float fo = clamp((fract(m.a * 2.5 - uTime * 0.35 + r1.b * 0.5) - 0.62) * 8.0, 0.0, 1.0) * m.a + clamp((m.a - 0.86) * 9.0, 0.0, 1.0);
  vec3 c = m.rgb * uShine * (0.82 + 0.36 * r1.b) + uGlint * g;
  c = mix(c, uFoam, min(fo * uK.w, 1.0));
  float fr = 1.0 + v.y; fr *= fr;                                      // 0 looking down, 1 along the water
  float f = clamp((d - uAir.x) * uAir.y, 0.0, 1.0);
  float sf = max(dot(v, uSun), 0.0);
  c = mix(c, mix(uFogCol, uFogSun, sf * sf * sf), f);
  float a = 1.0 - (uK.x + uK.y * fr) * (1.0 - f * 0.6);
  gl_FragColor = vec4(c, max(a, min(1.0, max(g * 0.8, fo * uK.w))));
}`;
// every see-through thing, in one mesh: each vertex's alpha is how much of it there is, its spare byte whether it's
// light added (flames, lamps, sparks, glowing wakes) or paint laid over (shadows, foam, rain); it thins with the air
const FX_VS = `
attribute vec3 aPos; attribute vec4 aNor; attribute vec4 aCol;
uniform mat4 uVP; uniform vec3 uEye; uniform vec2 uAir; uniform float uPoint;
varying vec4 vCol;
void main() {
  float a = aCol.a * (1.0 - clamp((length(aPos - uEye) - uAir.x) * uAir.y, 0.0, 1.0));
  vCol = vec4(aCol.rgb * a, a * (1.0 - aNor.w));
  gl_Position = uVP * vec4(aPos, 1.0);
  gl_PointSize = uPoint / max(gl_Position.w, 0.5);
}`;
const FX_FS = `
precision mediump float;
varying vec4 vCol;
void main() {
#ifdef DOTS
  vec2 d = gl_PointCoord - 0.5; gl_FragColor = vCol * clamp(1.0 - dot(d, d) * 4.0, 0.0, 1.0);
#else
  gl_FragColor = vCol;
#endif
}`;
// what's bright in the picture, spread as light over it (GL.bloom: for GPUs with room to spare, never a Pi 3's): the
// picture so far is copied, what's bright in it kept at a quarter of the size, blurred across and down, and added back
const BLOOM_VS = `
attribute vec2 aXY; varying vec2 vUV;
void main() { vUV = aXY * 0.5 + 0.5; gl_Position = vec4(aXY, 0.0, 1.0); }`;
const BRIGHT_FS = `
precision mediump float;
uniform sampler2D uTex; uniform vec2 uPx; uniform vec2 uCut; uniform vec2 uPure; varying vec2 vUV;
void main() {
  vec3 c = (texture2D(uTex, vUV + uPx * vec2(-1.0, -1.0)).rgb + texture2D(uTex, vUV + uPx * vec2(1.0, -1.0)).rgb + texture2D(uTex, vUV + uPx * vec2(-1.0, 1.0)).rgb + texture2D(uTex, vUV + uPx * vec2(1.0, 1.0)).rgb) * 0.25;
  float v = max(c.r, max(c.g, c.b));                 // (how bright by its strongest colour: a pure pink or green glows as a white would)
  float pure = (v - min(c.r, min(c.g, c.b))) / max(v, 0.001);   // (and how pure a colour: skin and pale stone in the sun are bright, but they aren't lights)
  gl_FragColor = vec4(c * smoothstep(uCut.x, uCut.y, v) * smoothstep(uPure.x, uPure.y, pure), 1.0);
}`;
const BLUR_FS = `
precision mediump float;
uniform sampler2D uTex; uniform vec2 uPx; varying vec2 vUV;
void main() {
  vec3 c = texture2D(uTex, vUV).rgb * 0.227 + (texture2D(uTex, vUV + uPx * 1.385).rgb + texture2D(uTex, vUV - uPx * 1.385).rgb) * 0.316
    + (texture2D(uTex, vUV + uPx * 3.231).rgb + texture2D(uTex, vUV - uPx * 3.231).rgb) * 0.070;
  gl_FragColor = vec4(c, 1.0);
}`;
const GRADE_FS = `
precision mediump float;
uniform sampler2D uTex; uniform vec4 uGrade; uniform vec3 uWarm; uniform vec3 uCool; varying vec2 vUV;
void main() {
  vec3 c = texture2D(uTex, vUV).rgb * uGrade.x;
  float l = dot(c, vec3(0.299, 0.587, 0.114));
  c = mix(vec3(l), c, uGrade.z);                                       // richer, or paler
  c = clamp(c, 0.0, 1.0); c = mix(c, c * c * (3.0 - 2.0 * c), uGrade.y);   // an S: the darks darker, the lights lighter
  c *= mix(uCool, uWarm, smoothstep(0.12, 0.7, l));                    // the darks one way, the lights the other
  vec2 d = vUV - 0.5; c *= 1.0 - uGrade.w * dot(d, d) * 2.0;           // darker towards the corners
  gl_FragColor = vec4(c, 1.0);
}`;
const GLOWADD_FS = `
precision mediump float;
uniform sampler2D uTex; uniform float uPower; varying vec2 vUV;
void main() { gl_FragColor = vec4(texture2D(uTex, vUV).rgb * uPower, 1.0); }`;
// what's written on the screen: quads from one picture (letters, shapes), in the picture's own pixels
const UI_VS = `
attribute vec2 aXY; attribute vec2 aUV; attribute vec4 aCol;
uniform vec4 uView;
varying vec2 vUV; varying vec4 vCol;
void main() { vUV = aUV; vCol = aCol; gl_Position = vec4(aXY.x * uView.x + uView.z, aXY.y * uView.y + uView.w, 0.0, 1.0); }`;
const UI_FS = `
precision mediump float;
uniform sampler2D uTex; varying vec2 vUV; varying vec4 vCol;
void main() { float a = texture2D(uTex, vUV).a * vCol.a; gl_FragColor = vec4(vCol.rgb * a, a); }`;
// and with coloured pictures among it: a corner whose v is below nought is cut from the pictures' sheet instead (its
// colours are kept multiplied by how solid they are). Only for a list that has one: letters alone cost what they did
const UIPICS_FS = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uTex, uPics; varying vec2 vUV; varying vec4 vCol;
void main() {
  float a = texture2D(uTex, vUV).a * vCol.a; vec4 p = texture2D(uPics, vec2(vUV.x, -vUV.y)) * vCol.a;
  gl_FragColor = vUV.y < -0.001 ? p : vec4(vCol.rgb * a, a);
}`;

function GL(canvas, opts) {
  opts = opts || {};
  const gl = canvas.getContext("webgl", { antialias: !!opts.antialias, alpha: false, depth: true, stencil: false, premultipliedAlpha: false,
    preserveDrawingBuffer: false, powerPreference: "high-performance" });
  if (!gl) throw new Error("no WebGL");
  this.gl = gl; this.canvas = canvas;
  this.vao = gl.getExtension("OES_vertex_array_object");
  this.derivatives = !!gl.getExtension("OES_standard_derivatives");
  const mk = (vs, fs, defs) => this.program(defs + vs, defs + fs);
  this.P = { lit: mk(LIT_VS, LIT_FS, ""), glow: mk(GLOW_VS, GLOW_FS, ""), sky: mk(SKY_VS, SKY_FS, "") };
  // the rest when first wanted (each takes a moment to make on a Pi 3): null when this GPU can't
  this.make = { sea: () => mk(SEA_VS, SEA_FS, ""), skySun: () => mk(SKY_VS, SKY_FS, "#define SUN\n"),
    seaWave: () => this.derivatives ? mk(SEA_VS, SEA_FS, "#define WAVES\n") : null,
    ...(() => { const o = {}, D = "#define DEEP\n", dk = (name, defs) => { o[name] = () => this.program(D + defs + STILL_VS, D + defs + "precision mediump float;\n" + DEEP_FS + STILL_FS); };   // (the deep look's own: made only when a game asks for it)
      dk("stillDeep", ""); dk("stillWindDeep", "#define WIND\n"); dk("stillShadeDeep", "#define SHADE\n"); dk("stillWindShadeDeep", "#define WIND\n#define SHADE\n");
      o.moveDeep = () => this.program(D + MOVE_VS, D + "precision mediump float;\n" + DEEP_FS + MOVE_FS);
      o.moveTwoDeep = () => this.program(D + between(MOVE_VS), D + "precision mediump float;\n" + DEEP_FS + MOVE_FS);
      o.coatDeep = () => this.program(D + coated(MOVE_VS), D + "precision mediump float;\n" + DEEP_FS + COATDEEP_FS); return o; })(),
    coat: () => mk(coated(MOVE_VS), COAT_FS, ""),
    moveTwo: () => mk(between(MOVE_VS), STILL_FS, ""), castTwo: () => mk(between(CAST_VS), CAST_FS, ""),
    still: () => mk(STILL_VS, STILL_FS, ""), stillWind: () => mk(STILL_VS, STILL_FS, "#define WIND\n"),
    stillShade: () => mk(STILL_VS, STILL_FS, "#define SHADE\n"), stillWindShade: () => mk(STILL_VS, STILL_FS, "#define WIND\n#define SHADE\n"), cast: () => mk(CAST_VS, CAST_FS, ""), move: () => mk(MOVE_VS, STILL_FS, ""), dome: () => mk(DOME_VS, DOME_FS, ""),
    water: () => mk(WATER_VS, WATER_FS, ""), waterRich: () => mk(WATER_VS, WATER_FS, "#define RICH\n"),
    fx: () => mk(FX_VS, FX_FS, ""), fxDots: () => mk(FX_VS, FX_FS, "#define DOTS\n"), ui: () => mk(UI_VS, UI_FS, ""), uiPics: () => mk(UI_VS, UIPICS_FS, ""),
    bright: () => mk(BLOOM_VS, BRIGHT_FS, ""), blur: () => mk(BLOOM_VS, BLUR_FS, ""), glowAdd: () => mk(BLOOM_VS, GLOWADD_FS, ""), grade: () => mk(BLOOM_VS, GRADE_FS, "") };
  this.flip = 0; this.skyVP = new Float32Array(16); this.tint = new Float32Array([1, 1, 1]);
  this.vp = new Float32Array(16); this.view = new Float32Array(16); this.proj = new Float32Array(16); this.m = new Float32Array(16);
  this.planes = new Float32Array(24); this.eye = new Float32Array(3);
  this.frame = 0; this.cur = null; this.curBuf = null; this.calls = 0; this.tris = 0;
  this.L = { sun: new Float32Array([0.4, 0.8, 0.3]), sunCol: new Float32Array([1, 0.95, 0.85]), amb: new Float32Array([0.42, 0.47, 0.55]),
    ground: new Float32Array([0.25, 0.22, 0.2]), fogCol: new Float32Array([0.7, 0.8, 0.9]), fog: new Float32Array([60, 200]),
    top: new Float32Array([0.25, 0.45, 0.8]), horizon: new Float32Array([0.7, 0.8, 0.9]), fogSun: new Float32Array([0.7, 0.8, 0.9]), wrap: 0 };
  const q = new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]);
  this.quad = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.quad); gl.bufferData(gl.ARRAY_BUFFER, q, gl.STATIC_DRAW);
  gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
}
GL.prototype = {
  prog(name) {                                       // a program, made the first time it's asked for
    if (!(name in this.P)) { try { this.P[name] = this.make[name](); } catch (e) { this.P[name] = null; } }
    return this.P[name];
  },
  can(what) { return what === "waves" ? !!this.prog("seaWave") : what === "sun" ? !!this.prog("skySun") : what === "coat" ? this.coats() : false; },
  // the programs a game will use, made now, while it loads: the first use of one in the middle of a game is a pause
  // (a Pi 3 takes a good while over a shader)
  warm(names) { for (const n of names) this.prog(n); return this; },
  program(vs, fs) {
    const gl = this.gl;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const p = gl.createProgram(), v = sh(gl.VERTEX_SHADER, vs), f = sh(gl.FRAGMENT_SHADER, fs);
    gl.attachShader(p, v); gl.attachShader(p, f);
    gl.bindAttribLocation(p, 0, "aPos"); gl.bindAttribLocation(p, 0, "aXY"); gl.bindAttribLocation(p, 1, "aNor"); gl.bindAttribLocation(p, 1, "aUV"); gl.bindAttribLocation(p, 2, "aCol");
    if (vs.includes("aPos2")) { gl.bindAttribLocation(p, 3, "aPos2"); gl.bindAttribLocation(p, 4, "aNor2"); }
    if (vs.includes("aCoat")) gl.bindAttribLocation(p, 5, "aCoat");
    gl.linkProgram(p);
    // (one question to the GPU, not three: each waits for its answer; the shaders' own complaints only when it failed)
    if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(gl.getShaderInfoLog(v) || gl.getShaderInfoLog(f) || gl.getProgramInfoLog(p) || "link");
    const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); }
    const xy = gl.getAttribLocation(p, "aXY");
    return { p, u, frame: -1, xy };
  },
  // a mesh on the GPU, with a sphere round it for culling; dynamic: room for verts, sent again each frame with update()
  upload(mesh, dynamic) {
    const gl = this.gl, buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    if (dynamic) gl.bufferData(gl.ARRAY_BUFFER, mesh.cap * 20, gl.DYNAMIC_DRAW);
    else gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(mesh.buf, 0, mesh.n * 20), gl.STATIC_DRAW);
    this.curBuf = null;
    const b = mesh.bounds(), h = { buf, n: mesh.n, x: b[0], y: b[1], z: b[2], r: b[3], vao: null, two: null };
    if (this.vao) { h.vao = this.vao.createVertexArrayOES(); this.vao.bindVertexArrayOES(h.vao); this.attribs(buf); this.vao.bindVertexArrayOES(null); }
    return h;
  },
  update(h, mesh) {                                  // a dynamic mesh's verts, again (no new memory: a view of its bytes is kept for each 256 vertices it may hold)
    const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, h.buf); this.curBuf = null;
    if (mesh.n) {
      const k = (mesh.n + 255) >> 8, vw = mesh.vw || (mesh.vw = []);
      gl.bufferSubData(gl.ARRAY_BUFFER, 0, vw[k] || (vw[k] = new Uint8Array(mesh.buf, 0, Math.min(mesh.cap, k << 8) * 20)));
    }
    h.n = mesh.n;
  },
  free(h) { if (!h) return; if (h.two) { this.freeBody(h); return; } this.gl.deleteBuffer(h.buf); if (h.vao && this.vao) this.vao.deleteVertexArrayOES(h.vao); },
  attribs(buf) {
    const gl = this.gl;
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 4, gl.BYTE, true, 20, 12);   // (the normal, and the vertex's spare byte)
    gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 4, gl.UNSIGNED_BYTE, true, 20, 16);
  },
  bind(h) {
    if (h.two && (h.pa !== h.a || h.pb !== h.b)) this.point(h);
    if (this.curBuf === h) return;
    if (h.vao) this.vao.bindVertexArrayOES(h.vao);
    else { if (this.vao) this.vao.bindVertexArrayOES(null); if (h.two) this.attribsTwo(h); else this.attribs(h.buf); }
    this.curBuf = h;
  },
  // ---- a body that goes from shape to shape (a Model with shapes), sent once: after that a frame says only which two
  // shapes it stands between and how far, and the GPU does the sums. For movements that go straight from one pair of
  // shapes to the next; easing out of the movement before takes four shapes at once: Model.moving() and update().
  //   body(model, o)       a handle for moved() and caster(), or null when this GPU can't (then moving() is the way).
  //                        o {tint(colour, glow), fine: as Model.into's; only: [the names of the shapes it needs];
  //                        paint(mesh): colours of the game's own, put on its first shape: a Mesh whose corners run in
  //                        the triangles' order (with fine, four triangles for each; a model that's lit flat has no finer look)}
  //   body(h)              another of the same, standing its own way: it shares what was sent
  //   stand(h, a, b, k)    from now on it stands k (0 to 1) of the way from shape a to shape b. Sends nothing
  //   sendShape(h)         a shape goes to the GPU when it's first drawn, which takes a moment. This sends the next one
  //                        that hasn't gone, and says if there are more: while loading, while (g3.sendShape(h)) {}
  //   free(h)              the last one let go of lets go of what was sent
  // What's sent (h.two): the colours, 4 bytes a corner, then each shape, 16 bytes a corner: place, facing, own light.
  // A body that wears a picture (its model packed with places on one: Model.coords):
  //   wear(h, coat)        from now on moved() draws it in the coat's picture: {colour: a picture (GL.picture)}. null: in its own
  //                        paint again. True when it will be: a GPU that can't, a model with no places, or a picture that's no
  //                        use leaves it painted. The coat is this handle's: another of the same body may wear another
  //   unpicture(t)         lets go of a picture: whoever still wears it is drawn in their paint
  // The places on the picture are sent once too, 4 bytes a corner, in a buffer of their own (h.two.pic).
  body(model, o) {
    if (!model || (!model.two && !model.top) || !this.prog("moveTwo")) return null;
    const s = model.two || this.bodyOf(model, o || {}), V = this.vao; s.count++;
    const h = { buf: s.buf, n: s.n, x: s.x, y: s.y, z: s.z, r: s.r, vao: null, two: s, a: 0, b: 0, k: 0, pa: 0, pb: 0, coat: model.two && model.coat || null };
    if (V) { h.vao = V.createVertexArrayOES(); V.bindVertexArrayOES(h.vao); this.attribsTwo(h); this.gl.enableVertexAttribArray(3); this.gl.enableVertexAttribArray(4); if (s.pic) this.gl.enableVertexAttribArray(5); V.bindVertexArrayOES(null); }
    this.curBuf = null; return h;
  },
  coats() {                                          // whether this GPU can (a player that draws for us says 0 until it can)
    if (this.coatOk == null) this.coatOk = this.gl.getParameter(this.gl.MAX_VARYING_VECTORS) >= 8 && !!this.prog("moveTwo") && !!this.prog("coat"); return this.coatOk;
  },
  wear(h, coat) {
    if (!h || !h.two) return false; const t = coat && coat.colour;
    h.coat = t && !t.gone && h.two.pic && this.coats() && this.wearable(t) ? coat : null; return !!h.coat;
  },
  wearable(t) {                                      // (a picture kept at smaller sizes is black unless its sides are powers of two; so is one too big)
    const w = t.w, h = t.h; if (w == null) return true;   // (one not made here: taken as it is)
    if (this.maxTex == null) this.maxTex = this.gl.getParameter(this.gl.MAX_TEXTURE_SIZE) || 2048;
    return w > 0 && h > 0 && w <= this.maxTex && h <= this.maxTex && (!t.mip || !(w & w - 1) && !(h & h - 1));
  },
  sized(t, i, mip) {                                 // (what wearable() asks: an <img>'s own size, not the one it's shown at; none while it's still loading)
    if (t) { t.w = i.naturalWidth == null ? i.width : i.naturalWidth; t.h = i.naturalHeight == null ? i.height : i.naturalHeight; t.mip = !!mip; } return t;
  },
  unpicture(t) { if (t && !t.gone) { t.gone = true; this.gl.deleteTexture(t); } },
  stand(h, a, b, k) {
    const s = h && h.two; if (!s) return h;
    const i = s.at.get(a), j = s.at.get(b); h.a = i === undefined ? 0 : i; h.b = j === undefined ? 0 : j; h.k = k > 0 ? k < 1 ? k : 1 : 0; return h;
  },
  sendShape(h) {
    const s = h && h.two; if (!s || !s.left) return false;
    this.shapeOf(s, s.sent.indexOf(0)); return s.left > 0;
  },
  bodyOf(M, o) {                                     // what the handles of one body share
    const fine = !!(o.fine && M.k), top = M.top(fine), ix = top.ix, n = ix.length, names = [...new Set((o.only || M.names).filter(q => M.has(q)))]; if (!names.length) names.push(M.names[0]);
    const s = { buf: null, pic: null, n, names, at: new Map(names.map((q, i) => [q, i])), sent: new Uint8Array(names.length), left: names.length, count: 0, x: 0, y: 0, z: 0, r: 0, model: M, fine, ix, own: null, room: new ArrayBuffer(n * 16) };
    const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; let far = 0;   // (the sphere holds every shape it may stand in)
    for (const q of names) { const P = M.shapes[q]; for (let i = 0; i < P.length; i++) { const c = i % 3; if (P[i] < lo[c]) lo[c] = P[i]; if (P[i] > hi[c]) hi[c] = P[i]; } }
    s.x = (lo[0] + hi[0]) / 2; s.y = (lo[1] + hi[1]) / 2; s.z = (lo[2] + hi[2]) / 2;
    for (const q of names) { const P = M.shapes[q]; for (let i = 0; i < P.length; i += 3) { const x = P[i] - s.x, y = P[i + 1] - s.y, z = P[i + 2] - s.z; far = Math.max(far, x * x + y * y + z * z); } }
    s.r = Math.sqrt(far) * (fine ? 1.05 : 1);         // (fine: its round parts stand out a little between the points)
    const m = new Mesh(n), g = this.setOf(s, 0), col = M.cols.map(c => o.tint ? o.tint(c[0], c[1]) : c[0]), C = new Uint8Array(n * 4);
    for (let i = 0; i < n; i++) {
      const u = ix[i] * 3, ci = top.col[i / 3 | 0], c = col[ci], own = M.cols[ci][1], k = own || !M.k ? 1 : M.shadeOf(top, ix[i]);   // (lit flat: as painted, as into() has it)
      m.put(g.p[u], g.p[u + 1], g.p[u + 2], g.q[u], g.q[u + 1], g.q[u + 2], Math.min(255, (c >> 16 & 255) * k) | 0, Math.min(255, (c >> 8 & 255) * k) | 0, Math.min(255, (c & 255) * k) | 0, 255, own);
    }
    if (o.paint) o.paint(m);
    for (let i = 0; i < n; i++) { const a = i * 20 + 15; for (let k = 0; k < 4; k++) C[i * 4 + k] = m.u8[a + 1 + k]; if (m.i8[a]) (s.own || (s.own = new Int8Array(n)))[i] = m.i8[a]; }
    if (M.uv) {                                      // (its shade goes where a painted body has 255, which nothing else reads: under a picture it's still wanted)
      for (let i = 0; i < n; i++) C[i * 4 + 3] = m.i8[i * 20 + 15] || !M.k ? 200 : Math.min(255, Math.round(M.shadeOf(top, ix[i]) * 200));
      this.coords(s, new Uint8Array(M.coords(fine).buffer));
    }
    this.part(s, 0, C, n * (4 + 16 * names.length)); this.shapeOf(s, 0, g); return s;
  },
  setOf(s, i) {                                      // a shape's points and facings (Model.set), not kept for this alone
    const M = s.model, key = s.names[i] + (s.fine ? "+" : ""), had = key in M.sets, g = M.set(s.names[i], s.fine); if (!had) delete M.sets[key]; return g;
  },
  shapeOf(s, i, made) {                              // a shape made and sent
    const g = made || this.setOf(s, i), f = new Float32Array(s.room), b = new Int8Array(s.room), ix = s.ix, own = s.own;
    for (let c = 0; c < s.n; c++) {
      const u = ix[c] * 3, o = c * 4, e = c * 16 + 12;
      f[o] = g.p[u]; f[o + 1] = g.p[u + 1]; f[o + 2] = g.p[u + 2]; b[e] = Math.round(g.q[u] * 127); b[e + 1] = Math.round(g.q[u + 1] * 127); b[e + 2] = Math.round(g.q[u + 2] * 127); b[e + 3] = own ? own[c] : 0;
    }
    this.part(s, s.n * (4 + 16 * i), new Uint8Array(s.room), s.n * (4 + 16 * s.names.length)); s.sent[i] = 1;
    if (!--s.left) s.model = s.ix = s.own = s.room = null;   // (all gone: only the GPU keeps them)
  },
  part(s, at, bytes, whole) {                        // a piece of a body to the GPU (whole: how many bytes it'll be in all)
    const gl = this.gl, first = !s.buf; if (first) s.buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, s.buf); if (first) gl.bufferData(gl.ARRAY_BUFFER, whole, gl.STATIC_DRAW); gl.bufferSubData(gl.ARRAY_BUFFER, at, bytes);
  },
  coords(s, bytes) {                                 // its corners' places on a picture to the GPU: u, v, 0 to 65535 each
    const gl = this.gl; s.pic = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, s.pic); gl.bufferData(gl.ARRAY_BUFFER, bytes, gl.STATIC_DRAW);
  },
  unpart(s) { this.gl.deleteBuffer(s.buf); if (s.pic) this.gl.deleteBuffer(s.pic); s.pic = s.buf = s.model = s.ix = s.own = s.room = null; s.left = 0; },
  freeBody(h) {
    const s = h.two; if (h.vao) this.vao.deleteVertexArrayOES(h.vao); if (this.curBuf === h) this.curBuf = null;
    h.two = h.vao = h.buf = h.coat = null; h.n = 0; if (!--s.count) this.unpart(s);
  },
  attribsTwo(h) {
    const gl = this.gl, pic = h.two.pic; if (pic) { gl.bindBuffer(gl.ARRAY_BUFFER, pic); gl.vertexAttribPointer(5, 2, gl.UNSIGNED_SHORT, true, 4, 0); }
    gl.bindBuffer(gl.ARRAY_BUFFER, h.buf);
    gl.enableVertexAttribArray(0); gl.enableVertexAttribArray(1); gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 4, gl.UNSIGNED_BYTE, true, 4, 0); this.aim(h);
  },
  aim(h) {                                           // its places and facings: from the two shapes it stands between (its buffer bound)
    const gl = this.gl, n = h.n, a = n * (4 + 16 * h.a), b = n * (4 + 16 * h.b);
    gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 16, a); gl.vertexAttribPointer(1, 4, gl.BYTE, true, 16, a + 12);
    gl.vertexAttribPointer(3, 3, gl.FLOAT, false, 16, b); gl.vertexAttribPointer(4, 3, gl.BYTE, true, 16, b + 12);
  },
  point(h) {                                         // two other shapes than it was last drawn with
    const gl = this.gl, s = h.two; if (!s.sent[h.a]) this.shapeOf(s, h.a); if (!s.sent[h.b]) this.shapeOf(s, h.b);
    if (h.vao) { this.vao.bindVertexArrayOES(h.vao); gl.bindBuffer(gl.ARRAY_BUFFER, h.buf); this.aim(h); this.curBuf = h; } else this.curBuf = null;
    h.pa = h.a; h.pb = h.b;
  },
  drawTwo(h, u, t) {                                 // (t: the picture it wears. With no vertex arrays, the second shape's two places, and the picture's, are on for this draw alone: nothing else sets them)
    const gl = this.gl; this.bind(h); gl.uniform1f(u.uMix, h.k);
    if (t) { gl.activeTexture(gl.TEXTURE5); gl.bindTexture(gl.TEXTURE_2D, t); gl.activeTexture(gl.TEXTURE0); }
    if (!h.vao) { gl.enableVertexAttribArray(3); gl.enableVertexAttribArray(4); if (t) gl.enableVertexAttribArray(5); }
    gl.drawArrays(gl.TRIANGLES, 0, h.n);
    if (!h.vao) { gl.disableVertexAttribArray(3); gl.disableVertexAttribArray(4); if (t) gl.disableVertexAttribArray(5); }
  },
  texture(canvasOrImage, mip) {                      // a picture (a power of two on each side when mip)
    const gl = this.gl, t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, canvasOrImage);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    if (mip) { gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_NEAREST); }
    else gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    return this.sized(t, canvasOrImage, mip);
  },
  // a frame: the camera (eye, target), the field of view (radians, up and down), near and far; clears the screen, or only
  // rect: [x, y, w, h] of it from its top left, in pixels (one view of a split screen: begin() each view in turn)
  begin(ex, ey, ez, tx, ty, tz, fov, near, far, roll, rect) {
    const gl = this.gl, W = this.canvas.width, H = this.canvas.height;
    const x = rect ? rect[0] : 0, y = rect ? rect[1] : 0, w = rect ? rect[2] : W, h = rect ? rect[3] : H;
    gl.viewport(x, H - y - h, w, h); this.vh = h;
    if (rect) { gl.enable(gl.SCISSOR_TEST); gl.scissor(x, H - y - h, w, h); } else gl.disable(gl.SCISSOR_TEST);
    const L = this.L; gl.clearColor(L.fogCol[0], L.fogCol[1], L.fogCol[2], 1);
    gl.depthMask(true); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);   // (tiled GPUs, the Pi's: clearing is what's quick)
    const r = roll || 0;
    const th = Math.atan2(tx - ex, tz - ez);         // (roll: the camera's up leans to the screen's right)
    M4.look(this.view, ex, ey, ez, tx, ty, tz, -Math.sin(r) * Math.cos(th), Math.cos(r), Math.sin(r) * Math.sin(th));
    M4.persp(this.proj, fov, w / h, near, far);
    M4.mul(this.vp, this.proj, this.view);
    M4.planes(this.planes, this.vp);
    this.eye[0] = ex; this.eye[1] = ey; this.eye[2] = ez; this.fov = fov; this.aspect = w / h;
    const sv = this.skyVP, v = this.view;              // the sky's: the same view, turned but never moved
    for (let i = 0; i < 16; i++) sv[i] = v[i]; sv[12] = sv[13] = sv[14] = 0; M4.mul(sv, this.proj, sv);
    if (this.flip) { this.flip = 0; gl.frontFace(gl.CCW); }
    this.frame++; this.cur = null; this.curBuf = null; if (this.sh) this.sh.open = false; if (!rect || !rect[1]) { this.calls = 0; this.tris = 0; }
  },
  sees(x, y, z, r) { return M4.sees(this.planes, x, y, z, r); },
  use(P) {
    const gl = this.gl;
    if (this.cur !== P) { gl.useProgram(P.p); this.cur = P; }
    if (P.frame === this.frame) return P.u;
    P.frame = this.frame;
    const u = P.u, L = this.L;
    if (u.uVP) gl.uniformMatrix4fv(u.uVP, false, this.vp);
    if (u.uEye) gl.uniform3fv(u.uEye, this.eye);
    if (u.uFog) gl.uniform2fv(u.uFog, L.fog);
    if (u.uAir) gl.uniform2f(u.uAir, L.fog[0], 1 / Math.max(1, L.fog[1] - L.fog[0]));
    if (u.uFogSun) gl.uniform3fv(u.uFogSun, L.fogSun);
    if (u.uSkyVP) gl.uniformMatrix4fv(u.uSkyVP, false, this.skyVP);
    if (u.uFlip) gl.uniform1f(u.uFlip, this.flip);
    if (u.uShine) gl.uniform3fv(u.uShine, this.tint);
    if (u.uCap) gl.uniform1f(u.uCap, this.held || 8);
    if (u.uWind) gl.uniform3f(u.uWind, this.windT || 0, this.windy || 0, this.windG || 1.6);
    if (u.uLVP) { const S = this.sh; gl.uniformMatrix4fv(u.uLVP, false, S.lvp); gl.uniform4f(u.uShadeK, S.dark, 1 / S.size, S.bias, S.k); gl.uniform1i(u.uShadeTex, 2); }
    if (u.uLamps) { const d = this.dp, l = d.lamps; gl.uniform1f(u.uLamps, l ? l.n : 0); if (l && l.n) { gl.uniform4fv(u["uLampAt[0]"], l.at); gl.uniform3fv(u["uLampCol[0]"], l.col); }
      if (u.uDeep) gl.uniform4fv(u.uDeep, d.k); if (u.uTopTex) gl.uniform1i(u.uTopTex, 3); if (u.uSideTex) gl.uniform1i(u.uSideTex, 4); if (u.uCloud) gl.uniform4fv(u.uCloud, d.c); if (u.uCloudTex) gl.uniform1i(u.uCloudTex, 6); }
    if (u.uCoat) gl.uniform1i(u.uCoat, 5);
    if (u.uFogCol) gl.uniform3fv(u.uFogCol, L.fogCol);
    if (u.uSun) gl.uniform3fv(u.uSun, L.sun);
    if (u.uSunCol) gl.uniform3fv(u.uSunCol, L.sunCol);
    if (u.uWrap) gl.uniform2f(u.uWrap, L.wrap, 1 / (1 + L.wrap));
    if (u.uAmb) gl.uniform3fv(u.uAmb, L.amb);
    if (u.uGround) gl.uniform3fv(u.uGround, L.ground);
    if (u.uSkyCol) gl.uniform3fv(u.uSkyCol, L.horizon);
    if (u.uTop) gl.uniform3fv(u.uTop, L.top);
    if (u.uHorizon) gl.uniform3fv(u.uHorizon, L.horizon);
    return u;
  },
  // a mesh, lit: m its place (a matrix, or null where it was made), tint r g b, glow: 0 lit by the sun … 1 its own colors
  lit(h, m, r, g, b, glow) {
    if (!h || !h.n) return;
    const gl = this.gl, u = this.use(this.P.lit);
    gl.uniformMatrix4fv(u.uM, false, m || IDENT);
    gl.uniform4f(u.uTint, r == null ? 1 : r, g == null ? 1 : g, b == null ? 1 : b, glow || 0);
    this.bind(h); gl.drawArrays(gl.TRIANGLES, 0, h.n); this.calls++; this.tris += h.n / 3;
  },
  // see-through: blend "add" (light: lanterns, sparks) or "mix" (shadows, wakes); points: a size, as particles
  glow(h, m, r, g, b, a, blend, points) {
    if (!h || !h.n || h.two) return;
    const gl = this.gl, u = this.use(this.P.glow);
    gl.enable(gl.BLEND); gl.depthMask(false);
    if (blend === "add") gl.blendFunc(gl.SRC_ALPHA, gl.ONE); else gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.uniformMatrix4fv(u.uM, false, m || IDENT);
    gl.uniform4f(u.uTint, r, g, b, a);
    gl.uniform1f(u.uPoint, points ? points * (this.vh || this.canvas.height) / 2 / Math.tan(this.fov / 2) : 1);
    gl.uniform1f(u.uRound, points ? 1 : 0);
    this.bind(h);
    gl.drawArrays(points ? gl.POINTS : gl.TRIANGLES, 0, h.n); this.calls++;
    gl.disable(gl.BLEND); gl.depthMask(true);
  },
  // the sea, the course's picture on it: x0 z0 where the picture starts, size how far it reaches (it carries on past it)
  sea(h, tex, x0, z0, size, t, wave) {
    if (!h || !h.n) return;
    const gl = this.gl, P = (wave > 0 && this.prog("seaWave")) || this.prog("sea"), u = this.use(P);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(u.uTex, 0);
    gl.uniform4f(u.uMap, x0, z0, 1 / size, 1 / size);
    if (u.uTime) gl.uniform1f(u.uTime, t);
    if (u.uWave) gl.uniform1f(u.uWave, wave || 0);
    this.bind(h); gl.drawArrays(gl.TRIANGLES, 0, h.n); this.calls++; this.tris += h.n / 3;
  },
  // the sky, last: only where nothing else was drawn (sun: its glow, which costs a little more)
  sky(sun) {
    const gl = this.gl, P = (sun && this.prog("skySun")) || this.P.sky, u = this.use(P), v = this.view;
    const ty = Math.tan(this.fov / 2), tx = ty * this.aspect;
    gl.uniform3f(u.uF, -v[2], -v[6], -v[10]);
    gl.uniform3f(u.uR, v[0] * tx, v[4] * tx, v[8] * tx);
    gl.uniform3f(u.uU, v[1] * ty, v[5] * ty, v[9] * ty);
    if (this.vao) this.vao.bindVertexArrayOES(null);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad); this.curBuf = null;
    gl.disableVertexAttribArray(1); gl.disableVertexAttribArray(2);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 8, 0);
    gl.depthMask(false); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.depthMask(true); this.calls++;
  },
  // ---- the second way (see the shaders above)
  // a picture with choices: o {mip, repeat, nearest, alpha: a second canvas whose red becomes the picture's alpha (any
  // size: it's stretched to fit), data: [Uint8Array (r g b a), width, height] in place of a canvas}
  picture(canvas, o) {
    o = o || {};
    const gl = this.gl, t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    if (o.data) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, o.data[1], o.data[2], 0, gl.RGBA, gl.UNSIGNED_BYTE, o.data[0]);
    else if (o.alpha) {
      const w = canvas.width, h = canvas.height, px = canvas.getContext("2d").getImageData(0, 0, w, h).data;
      const c = document.createElement("canvas"); c.width = w; c.height = h;
      const g = c.getContext("2d", { willReadFrequently: true }); g.imageSmoothingEnabled = true; g.drawImage(o.alpha, 0, 0, w, h);
      const a = g.getImageData(0, 0, w, h).data;
      for (let i = 0; i < px.length; i += 4) px[i + 3] = a[i];
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(px.buffer));
    } else gl.texImage2D(gl.TEXTURE_2D, 0, o.rgba ? gl.RGBA : gl.RGB, o.rgba ? gl.RGBA : gl.RGB, gl.UNSIGNED_BYTE, canvas);
    const wrap = o.repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE;
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, o.repeat || o.round ? gl.REPEAT : gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrap);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, o.nearest ? gl.NEAREST : gl.LINEAR);
    if (o.mip) { gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_NEAREST); }
    else gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, o.nearest ? gl.NEAREST : gl.LINEAR);
    return this.sized(t, o.data ? { width: o.data[1], height: o.data[2] } : canvas, o.mip || o.repeat || o.round);
  },
  // from now on (until off, or the next begin): mirror images, under the water. Draw the dome, the still world and the
  // moving things again after it, then the water over them.
  mirror(on) {
    const gl = this.gl; this.flip = on ? 1 : 0; gl.frontFace(on ? gl.CW : gl.CCW);
    this.frame++;                                    // (every program hears of it at its next use)
  },
  // the whole frame brighter or tinted (lightning, a flash): r g b times the still world, the sky and the water
  shine(r, g, b) { const t = this.tint; if (t[0] !== r || t[1] !== g || t[2] !== b) { t[0] = r; t[1] = g; t[2] = b; this.frame++; } },
  // a still mesh with its light baked in (Mesh.light, Chunks.upload with a light): moved by nothing, only fogged
  still(h) {
    if (!h || !h.n || h.two) return;
    const gl = this.gl, sh = this.sh && this.sh.on, dp = this.dp && this.prog("still" + (this.windy ? "Wind" : "") + (sh ? "Shade" : "") + "Deep");
    this.use(dp || sh && (this.windy ? this.prog("stillWindShade") : this.prog("stillShade")) || this.windy && this.prog("stillWind") || this.prog("still"));
    this.bind(h); gl.drawArrays(gl.TRIANGLES, 0, h.n); this.calls++; this.tris += h.n / 3;
  },
  // a thing that moves: m its place, tint r g b, glow 0 lit … 1 its own colours, rim: how much its edges catch the sky
  moved(h, m, r, g, b, glow, rim) {
    if (!h || !h.n) return;
    const gl = this.gl, c = h.coat, t = c && c.colour && !c.colour.gone ? c.colour : null;
    const u = this.use(t ? this.dp && this.prog("coatDeep") || this.prog("coat") : h.two ? this.dp && this.prog("moveTwoDeep") || this.prog("moveTwo") : this.dp && this.prog("moveDeep") || this.prog("move"));
    gl.uniformMatrix4fv(u.uM, false, m || IDENT);
    gl.uniform4f(u.uTint, r == null ? 1 : r, g == null ? 1 : g, b == null ? 1 : b, glow || 0);
    gl.uniform1f(u.uRim, rim || 0);
    if (h.two) this.drawTwo(h, u, t); else { this.bind(h); gl.drawArrays(gl.TRIANGLES, 0, h.n); } this.calls++; this.tris += h.n / 3;
  },
  // the sky: a picture (Kit.sky paints one) on a dome round the eye, drawn first; turn: how far round it has drifted (0 to 1)
  // from now on (until off): what's drawn is seen through whatever is in front of it (someone behind a tree, drawn
  // again in one colour so they're not lost)
  through(on) { const gl = this.gl; if (on) gl.disable(gl.DEPTH_TEST); else gl.enable(gl.DEPTH_TEST); },
  // from now on (until hold(0)): what's lit is held under k of full brightness, and what's a light of its own is left
  // as it is. With a glow pass that starts at k (bloom's `from`), only the lights glow: never skin, pale stone or
  // leaves that happen to be in full sun. A game that asks for bloom asks for this in the same breath.
  hold(k) { const c = k > 0 ? k : 8; if (c !== this.held) { this.held = c; this.frame++; } },
  // Shadows of what moves, thrown on the still world by the sun (for the upper rungs; the still world's own are laid on
  // the ground as it's built: Kit.cast). Each frame, before begin(): shadows(o) starts a picture of the movers seen from
  // the sun, caster(h, m) puts one in it (a mesh and its place, as moved() takes them), shadowsDone() ends it, and the
  // still world drawn after darkens where they stand between it and the sun: never what's laid in shadow already
  // (Mesh.LAID) or a light of its own, and never the movers themselves. o {sun: towards it (the world's), cap: how far a
  // metre of height may throw (1.15: a low sun's shadows kept short, as Kit.cast's are), x, y, z: the middle of what's
  // covered, reach: how far it covers each way (metres), size: the picture's side in pixels (1024), dark: how dark
  // (0.58, Kit.cast's)}. The shadows fade as the sun goes down (its height from 0.1 to 0). shadows(null): none from now
  // on. False when this GPU can't.
  shadows(o) {
    const gl = this.gl;
    if (!o) { if (this.sh) this.sh.on = false; this.frame++; return false; }
    const P = this.prog("cast"); if (!P) return false;
    const size = o.size || 1024; let S = this.sh;
    if (!S || S.size !== size) {
      if (S) { gl.deleteTexture(S.tex); gl.deleteFramebuffer(S.fbo); gl.deleteRenderbuffer(S.rb); }
      const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, size, size, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
      const f = gl.createFramebuffer(), rb = gl.createRenderbuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
      gl.bindRenderbuffer(gl.RENDERBUFFER, rb); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, size, size); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb);
      const ok = gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE; gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      S = this.sh = { size, tex: t, fbo: f, rb, ok, on: false, lvp: new Float32Array(16), v: new Float32Array(16), p: new Float32Array(16), dark: 0.58, bias: 0, k: 1, open: false, told: false };
    }
    S.open = false; if (!S.ok) return false;
    // the sun's way, raised where it's low (the same way round), so no metre of height throws further than cap
    const sun = o.sun || this.L.sun, cap = o.cap || 1.15, hl = Math.hypot(sun[0], sun[2]) || 1e-6, sl = Math.hypot(sun[0], sun[1], sun[2]) || 1;
    let dx = sun[0], dy = sun[1], dz = sun[2]; if (hl / Math.max(1e-6, dy) > cap) { dy = hl / cap; } const dl = Math.hypot(dx, dy, dz); dx /= dl; dy /= dl; dz /= dl;
    const R = o.reach || 24, D = 80, tx = o.x || 0, ty = o.y || 0, tz = o.z || 0, px = 2 * R / size;
    const cx = Math.round(tx / px) * px, cz = Math.round(tz / px) * px;   // (whole pixels: the shadows don't crawl as the middle moves)
    M4.look(S.v, cx + dx * D, ty + dy * D, cz + dz * D, cx, ty, cz, 0, 1, 0); M4.ortho(S.p, -R, R, -R, R, D - 40, D + 40); M4.mul(S.lvp, S.p, S.v);
    S.dark = o.dark == null ? 0.58 : o.dark; S.bias = 0.06 / 80; S.k = Math.max(0, Math.min(1, sun[1] / sl / 0.1)); S.on = false; S.n = 0;
    gl.bindFramebuffer(gl.FRAMEBUFFER, S.fbo); gl.viewport(0, 0, size, size); gl.disable(gl.SCISSOR_TEST);
    gl.clearColor(1, 1, 1, 1); gl.depthMask(true); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.disable(gl.CULL_FACE);
    gl.useProgram(P.p); this.cur = P; gl.uniformMatrix4fv(P.u.uLVP, false, S.lvp);
    S.open = true; S.told = false; return true;
  },
  caster(h, m) {
    const S = this.sh; if (!h || !h.n || !S || !S.open) return;
    const gl = this.gl, two = h.two, P = two ? this.prog("castTwo") : this.P.cast; if (!P) return;
    if (this.cur !== P) { gl.useProgram(P.p); this.cur = P; }
    if (two && !S.told) { gl.uniformMatrix4fv(P.u.uLVP, false, S.lvp); S.told = true; }   // (shadows() told the other)
    gl.uniformMatrix4fv(P.u.uM, false, m || IDENT);
    if (two) this.drawTwo(h, P.u); else { this.bind(h); gl.drawArrays(gl.TRIANGLES, 0, h.n); } S.n++;
  },
  shadowsDone() {
    const gl = this.gl, S = this.sh; if (!S) return; S.open = false;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.enable(gl.CULL_FACE); this.cur = null;
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, S.tex); gl.activeTexture(gl.TEXTURE0);
    S.on = S.n > 0 && S.k > 0; this.frame++;
  },
  // The deep look, from now on (until deep(null)): the still world and what moves are lit a pixel at a time (see DEEP_FS).
  // o {top, side: the relief of level ground and of what stands (GL.relief), tile: how many metres a pattern covers (3),
  // relief: how deep it looks (1.2), stain: how much its colour varies (0.35), shine: how smooth it's worn (0.25),
  // lamps: a Lamps, clouds: {tex: GL.picture(null, Kit.clouds()), x, z: how far they've drifted (shares of the picture), size:
  // how many metres it covers (90), dark: 0 to 1}: their shadows, going over all of it but what's a light of its own}. For a GPU with room to spare: a pixel costs several times what it does without. Call it each frame
  // before the world is drawn. False when this GPU can't (then everything is drawn as it was).
  deep(o) {
    const gl = this.gl; if (!o) { if (this.dp) { this.dp = null; this.frame++; } return false; }
    if (!this.prog("stillDeep") || !this.prog("moveDeep")) { this.dp = null; return false; }
    const d = this.dpK || (this.dpK = { k: new Float32Array(4), c: new Float32Array(4), lamps: null }), k = d.k, C = o.clouds, c = d.c; this.dp = d; d.lamps = o.lamps || null;
    k[0] = 1 / (o.tile || 3); k[1] = o.relief == null ? 1.2 : o.relief; k[2] = o.stain == null ? 0.35 : o.stain; k[3] = o.shine == null ? 0.25 : o.shine;
    c[3] = C && C.tex && C.dark > 0 ? Math.min(1, C.dark) : 0; if (c[3]) { c[0] = C.x % 1 || 0; c[1] = C.z % 1 || 0; c[2] = 1 / (C.size || 90); gl.activeTexture(gl.TEXTURE6); gl.bindTexture(gl.TEXTURE_2D, C.tex); }
    gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, o.top); gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D, o.side || o.top); gl.activeTexture(gl.TEXTURE0);
    this.frame++; return true;
  },
  // a relief (Kit.relief(kind)) as a picture for deep(): it tiles, and is looked at edge on, so it's kept at every size
  relief(kind, n) {
    const gl = this.gl, R = Kit.relief(kind, n), t = this.picture(null, { data: [R, Math.sqrt(R.length / 4), Math.sqrt(R.length / 4)], mip: true, repeat: true });
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); const x = gl.getExtension("EXT_texture_filter_anisotropic"); if (x) gl.texParameterf(gl.TEXTURE_2D, x.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(8, gl.getParameter(x.MAX_TEXTURE_MAX_ANISOTROPY_EXT))); return t;
  },
  // from now on (until wind(0)): the still world's grass and crowns move. t: the time (seconds); reach: how far the
  // lightest thing is pushed (metres; 0.12 is a breeze); gusts: how fast they come (1.6). Only what was built to give
  // way moves (Mesh.sway); everything else is drawn by the same shader as before. For the upper rungs: it's one more
  // sum for every vertex, and a Pi 3 works on each vertex twice.
  wind(t, reach, gusts) { this.windT = t || 0; this.windy = reach > 0 ? reach : 0; this.windG = gusts || 1.6; },
  // The whole picture so far, graded: o {gain (1: as it is), curve (0 to 1: how much of an S, darks darker and lights
  // lighter), colour (1: as it is; more is richer), warm and cool ([r, g, b] the lights and the darks are multiplied
  // by), edge (how much darker the corners: 0 none)}. One copy of the picture and one pass over it: for the upper
  // rungs, after bloom() and before anything written on the screen.
  grade(o) {
    o = o || {};
    const gl = this.gl, W = this.canvas.width, H = this.canvas.height, P = this.prog("grade"); if (!P) return false;
    let G = this.gr;
    if (!G || G.W !== W || G.H !== H) {
      if (G) gl.deleteTexture(G.tex);
      const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      G = this.gr = { W, H, tex: t };
    }
    if (this.vao) this.vao.bindVertexArrayOES(null); this.curBuf = null;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad); gl.disableVertexAttribArray(1); gl.disableVertexAttribArray(2); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 8, 0);
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST); gl.depthMask(false); gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, G.tex); gl.copyTexImage2D(gl.TEXTURE_2D, 0, gl.RGB, 0, 0, W, H, 0);
    gl.viewport(0, 0, W, H); gl.useProgram(P.p); this.cur = P; gl.uniform1i(P.u.uTex, 0);
    gl.uniform4f(P.u.uGrade, o.gain == null ? 1 : o.gain, o.curve || 0, o.colour == null ? 1 : o.colour, o.edge || 0);
    const wm = o.warm || [1, 1, 1], cl = o.cool || [1, 1, 1]; gl.uniform3f(P.u.uWarm, wm[0], wm[1], wm[2]); gl.uniform3f(P.u.uCool, cl[0], cl[1], cl[2]);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); this.calls++;
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.depthMask(true);
    return true;
  },
  dome(tex, turn) {
    const gl = this.gl, u = this.use(this.prog("dome"));
    if (!this.domeH) this.domeH = this.upload(Kit.dome());
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(u.uTex, 0);
    gl.uniform1f(u.uTurn, turn || 0);
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.depthMask(false);
    this.bind(this.domeH); gl.drawArrays(gl.TRIANGLES, 0, this.domeH.n); this.calls++; this.tris += this.domeH.n / 3;
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.depthMask(true);
  },
  // the water: h its sheet, tex the world's picture (x0 z0 its corner, size its side), det the ripples (Kit.ripples), t
  // the time; o {glint, foam: colours, see: how much shows through looking down, and more along the water (seeMore),
  // lines: how bright the ripples' lines are away from the sun, foamK, grain: [fine, broad] ripples a world unit,
  // drift: how fast they move, rich}
  water(h, tex, det, x0, z0, size, t, o) {
    if (!h || !h.n) return;
    o = o || {};
    const gl = this.gl, P = (o.rich && this.prog("waterRich")) || this.prog("water"), u = this.use(P), L = this.L;
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, det); gl.uniform1i(u.uDet, 1);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(u.uTex, 0);
    gl.uniform4f(u.uMap, x0, z0, 1 / size, 1 / size);
    const g1 = o.grain ? o.grain[0] : 0.13, g2 = o.grain ? o.grain[1] : 0.061, dr = o.drift == null ? 1 : o.drift;
    gl.uniform2f(u.uGrain, g1, g2);
    gl.uniform4f(u.uDrift, (t * 0.06 * dr) % 1, (t * 0.021 * dr) % 1, (-t * 0.017 * dr) % 1, (t * 0.034 * dr) % 1);
    gl.uniform1f(u.uTime, t % 1000);
    const c3 = (loc, c, d) => { const v = c == null ? d : c; gl.uniform3f(loc, ((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255); };
    c3(u.uGlint, o.glint, 0xffffff); c3(u.uFoam, o.foam, 0xffffff);
    gl.uniform4f(u.uK, this.seeUnder ? (o.see == null ? 0.1 : o.see) : 0, this.seeUnder ? (o.seeMore == null ? 0.62 : o.seeMore) : 0, o.lines == null ? 0.14 : o.lines, o.foamK == null ? 0.8 : o.foamK);
    if (this.seeUnder) { gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); }
    this.bind(h); gl.drawArrays(gl.TRIANGLES, 0, h.n); this.calls++; this.tris += h.n / 3;
    if (this.seeUnder) gl.disable(gl.BLEND);
  },
  // every see-through thing at once: a dynamic mesh (handle h, sent again here), its vertices' alpha how much, their
  // spare byte 127 for light added, 0 for paint; from, n: only part of it; points: a size, drawn as round-ish dots
  fx(h, mesh, points, from, n) {
    if (!h || h.two) return;
    if (mesh) this.update(h, mesh);
    if (!h.n) return;
    const gl = this.gl, u = this.use(this.prog(points ? "fxDots" : "fx"));
    gl.uniform1f(u.uPoint, points ? points * (this.vh || this.canvas.height) / 2 / Math.tan(this.fov / 2) : 1);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
    this.bind(h); gl.drawArrays(points ? gl.POINTS : gl.TRIANGLES, from || 0, n == null ? h.n : n); this.calls++;
    gl.disable(gl.BLEND); gl.depthMask(true);
  },
  // What's bright in the picture drawn so far, spread as light over it: lamps, fires, what's lit by itself. Call it after
  // the world and its see-through things, before what's written on the picture (the engine draws that after the game's
  // draw(), so it stays crisp). o {from, to: how bright a thing must be to begin to glow, and to glow fully (0.62, 0.95: by
  // its strongest colour; with hold(k) before the world is drawn, from k up is only the lights), pure: [from, to] how
  // pure a colour it must be too (none: any; [0.3, 0.55] leaves a pale sky alone), power: how much is added (0.8), size: the spread's own picture as a share of the canvas (0.25),
  // wide: a second, broader spread at this share of the power (0: none)}. Four draw calls, three small pictures and a copy
  // of the canvas: for a GPU with room to spare (a game asks for it on its upper rungs only). False when this GPU can't.
  bloom(o) {
    o = o || {};
    const gl = this.gl, W = this.canvas.width, H = this.canvas.height, k = o.size || 0.25, w = Math.max(8, Math.round(W * k)), h = Math.max(8, Math.round(H * k));
    const P1 = this.prog("bright"), P2 = this.prog("blur"), P3 = this.prog("glowAdd"); if (!P1 || !P2 || !P3) return false;
    let B = this.bl;
    if (!B || B.W !== W || B.H !== H || B.w !== w || B.h !== h) {
      if (B) { gl.deleteTexture(B.full); for (const t of [B.a, B.b]) { gl.deleteTexture(t.tex); gl.deleteFramebuffer(t.fbo); } }
      const tex = () => { const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR); return t; };
      const small = () => { const t = tex(); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); const f = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, f);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); return { tex: t, fbo: f }; };
      B = this.bl = { W, H, w, h, full: tex(), a: small(), b: small(), ok: true };
      B.ok = gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE; gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }
    if (!B.ok) return false;
    if (this.vao) this.vao.bindVertexArrayOES(null); this.curBuf = null;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad); gl.disableVertexAttribArray(1); gl.disableVertexAttribArray(2); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 8, 0);
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST); gl.depthMask(false); gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, B.full); gl.copyTexImage2D(gl.TEXTURE_2D, 0, gl.RGB, 0, 0, W, H, 0);
    const pass = (P, to, from, px, py) => { gl.bindFramebuffer(gl.FRAMEBUFFER, to); gl.useProgram(P.p); this.cur = P; gl.bindTexture(gl.TEXTURE_2D, from); gl.uniform1i(P.u.uTex, 0); if (P.u.uPx) gl.uniform2f(P.u.uPx, px, py); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); this.calls++; };
    gl.viewport(0, 0, w, h);
    gl.useProgram(P1.p); gl.uniform2f(P1.u.uCut, o.from == null ? 0.62 : o.from, o.to == null ? 0.95 : o.to); gl.uniform2f(P1.u.uPure, o.pure ? o.pure[0] : -1, o.pure ? o.pure[1] : 0);
    pass(P1, B.a.fbo, B.full, 1 / W, 1 / H); pass(P2, B.b.fbo, B.a.tex, 1 / w, 0); pass(P2, B.a.fbo, B.b.tex, 0, 1 / h);
    gl.viewport(0, 0, W, H); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    gl.useProgram(P3.p); gl.uniform1f(P3.u.uPower, o.power == null ? 0.8 : o.power); pass(P3, null, B.a.tex, 0, 0);
    if (o.wide) { gl.disable(gl.BLEND); gl.viewport(0, 0, w, h); pass(P2, B.b.fbo, B.a.tex, 2.2 / w, 0); pass(P2, B.a.fbo, B.b.tex, 0, 2.2 / h);
      gl.viewport(0, 0, W, H); gl.enable(gl.BLEND); gl.useProgram(P3.p); gl.uniform1f(P3.u.uPower, (o.power == null ? 0.8 : o.power) * o.wide); pass(P3, null, B.a.tex, 0, 0); }
    gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.depthMask(true);
    return true;
  },
  // light and air: hex colors ("#rrggbb" or 0xrrggbb) and the sun's direction (towards it)
  light(o) {
    const L = this.L, set = (a, c) => { if (c == null) return; const v = typeof c === "string" ? parseInt(c.slice(1), 16) : c; a[0] = (v >> 16 & 255) / 255; a[1] = (v >> 8 & 255) / 255; a[2] = (v & 255) / 255; };
    set(L.sunCol, o.sunCol); set(L.amb, o.amb); set(L.ground, o.ground); set(L.fogCol, o.fog); set(L.top, o.top); set(L.horizon, o.horizon);
    if (o.fogSun != null) { set(L.fogSun, o.fogSun); this.ownFogSun = true; } else if (o.fog != null && !this.ownFogSun) set(L.fogSun, o.fog);   // (the air towards the sun: its own colour when given)
    if (o.sun) { const l = Math.hypot(o.sun[0], o.sun[1], o.sun[2]); L.sun[0] = o.sun[0] / l; L.sun[1] = o.sun[1] / l; L.sun[2] = o.sun[2] / l; }
    if (o.near != null) L.fog[0] = o.near;
    if (o.far != null) L.fog[1] = o.far;
    if (o.wrap != null) L.wrap = Math.max(0, Math.min(1, o.wrap));   // (things that move and turn: the sun reaching round them, as Mesh.light's wrap)
    this.frame++;                                    // (sent again on next use)
  }
};
const IDENT = M4.ident(new Float32Array(16));

// The lamps a deep picture is lit by: the eight that matter most where the eye looks. Each frame: from(x, y, z), then
// add() for whatever gives light (x y z, how far it reaches, its colour, how strong: 1 a lamp), nothing made new.
function Lamps() { this.n = 0; this.at = new Float32Array(32); this.col = new Float32Array(24); this.w = new Float32Array(8); this.o = new Float32Array(3); }
Lamps.prototype = {
  from(x, y, z) { this.n = 0; this.o[0] = x; this.o[1] = y; this.o[2] = z; return this; },
  add(x, y, z, reach, col, k) {
    const dx = x - this.o[0], dy = y - this.o[1], dz = z - this.o[2], d = Math.sqrt(dx * dx + dy * dy + dz * dz); k = k == null ? 1 : k; if (k <= 0) return;
    const w = k * reach / (4 + d); let i = this.n; if (i === 8) { i = 0; for (let j = 1; j < 8; j++) if (this.w[j] < this.w[i]) i = j; if (this.w[i] >= w) return; } else this.n++;
    this.w[i] = w; this.at[i * 4] = x; this.at[i * 4 + 1] = y; this.at[i * 4 + 2] = z; this.at[i * 4 + 3] = 1 / (reach * reach);
    this.col[i * 3] = (col >> 16 & 255) / 255 * k; this.col[i * 3 + 1] = (col >> 8 & 255) / 255 * k; this.col[i * 3 + 2] = (col & 255) / 255 * k;
  }
};

// ---------------------------------------------------------------- the 2D renderer: mode-7 ground, sky, sprites
const LE = new Uint8Array(new Uint32Array([1]).buffer)[0] === 1;
function px(r, g, b) { return LE ? (0xff000000 | (b << 16) | (g << 8) | r) >>> 0 : ((r << 24) | (g << 16) | (b << 8) | 0xff) >>> 0; }
function hexRGB(c) { const v = typeof c === "string" ? parseInt(c.slice(1), 16) : c; return [(v >> 16) & 255, (v >> 8) & 255, v & 255]; }
function Flat(canvas) {
  this.canvas = canvas;
  this.ctx = canvas.getContext("2d", { alpha: false });
  this.levels = null; this.queue = []; this.qn = 0;
  this.sky = { top: [60, 110, 200], horizon: [180, 205, 230], fog: [180, 205, 230], hill: [120, 140, 160], hills: null };
  this.fogNear = 60; this.fogFar = 200; this.outside = px(20, 60, 100);
}
Flat.prototype = {
  size(w, h) {
    if (this.w === w && this.h === h) return;
    this.canvas.width = this.w = w; this.canvas.height = this.h = h;
    this.img = this.ctx.createImageData(w, h); this.u32 = new Uint32Array(this.img.data.buffer);
    this.ctx.imageSmoothingEnabled = false;
  },
  // where the next frame goes: the whole picture (null), or [x, y, w, h] of it (one view of a split screen: view(), then
  // draw(), sprites and flush() for each view in turn)
  view(rect) { this.rect = rect || null; },
  // the ground: a picture (canvas) of the world from above, x0 z0 its corner, size its side in world units (a power of
  // two in pixels); smaller copies are made for far away (no shimmer)
  ground(canvas, x0, z0, size, outside) {
    const levels = [];
    let c = canvas;
    while (c.width >= 16) {
      const d = c.getContext("2d").getImageData(0, 0, c.width, c.height);
      levels.push({ u: new Uint32Array(d.data.buffer.slice(0)), n: c.width, shift: Math.round(Math.log2(c.width)), k: c.width / size });
      if (c.width <= 64) break;
      const s = document.createElement("canvas"); s.width = s.height = c.width >> 1;
      const g = s.getContext("2d"); g.imageSmoothingEnabled = true; g.drawImage(c, 0, 0, s.width, s.height); c = s;
    }
    this.levels = levels; this.x0 = x0; this.z0 = z0; this.gsize = size;
    if (outside != null) { const o = hexRGB(outside); this.outside = px(o[0], o[1], o[2]); }
  },
  air(o) {                                           // the sky's colors, fog, far hills ([heights by angle], color)
    if (o.top) this.sky.top = hexRGB(o.top);
    if (o.horizon) this.sky.horizon = hexRGB(o.horizon);
    if (o.fog) this.sky.fog = hexRGB(o.fog);
    if (o.hill) this.sky.hill = hexRGB(o.hill);
    if (o.hills) this.sky.hills = o.hills;
    if (o.near != null) this.fogNear = o.near;
    if (o.far != null) this.fogFar = o.far;
  },
  // draws the sky and the ground for a camera at x y(height) z, turned yaw (0 faces +z), pitched down by pitch, with a
  // field of view fov (radians, up and down)
  draw(cx, cy, cz, yaw, pitch, fov) {
    const W = this.w, r = this.rect, ox = r ? r[0] : 0, oy = r ? r[1] : 0, w = r ? r[2] : W, h = r ? r[3] : this.h, u = this.u32, L = this.levels;
    const f = h / 2 / Math.tan(fov / 2), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const fx = Math.sin(yaw), fz = Math.cos(yaw), rx = -Math.cos(yaw), rz = Math.sin(yaw);
    this.cam = { x: cx, y: cy, z: cz, fx, fz, rx, rz, f, cp, sp, hz: h / 2 - f * Math.tan(pitch), yaw, ox, oy, vw: w, vh: h };
    const sky = this.sky, fogC = sky.fog, fogPx = px(fogC[0], fogC[1], fogC[2]);
    const near = this.fogNear, far = this.fogFar;
    const horizon = Math.max(0, Math.min(h, Math.ceil(this.cam.hz)));
    for (let y = 0; y < horizon; y++) {              // the sky: a color a row
      const v = (h / 2 - y - 0.5) / f, dy = (v * cp - sp) / Math.hypot(1, v), t = Math.min(1, Math.max(0, dy / 0.55));
      const k = t * t * (3 - 2 * t), hz = Math.min(1, Math.max(0, (dy + 0.02) / 0.14));
      const r = (fogC[0] + ((sky.horizon[0] + (sky.top[0] - sky.horizon[0]) * k) - fogC[0]) * hz) | 0;
      const g = (fogC[1] + ((sky.horizon[1] + (sky.top[1] - sky.horizon[1]) * k) - fogC[1]) * hz) | 0;
      const b = (fogC[2] + ((sky.horizon[2] + (sky.top[2] - sky.horizon[2]) * k) - fogC[2]) * hz) | 0;
      u.fill(px(r, g, b), (oy + y) * W + ox, (oy + y) * W + ox + w);
    }
    if (sky.hills && horizon > 0) {                  // far hills, by the angle they're at
      const H = sky.hills, n = H.length, hc = sky.hill, hp = px(hc[0], hc[1], hc[2]);
      for (let x = 0; x < w; x++) {
        const a = yaw - Math.atan((x + 0.5 - w / 2) / f);
        let i = Math.floor(((a / TAU) % 1 + 1) % 1 * n);
        const e = H[i];                                // its height: an angle above the horizon
        const top = Math.max(0, Math.floor(h / 2 - f * Math.tan(pitch + e)));
        for (let y = top; y < horizon; y++) u[(oy + y) * W + ox + x] = hp;
      }
    }
    if (!L) { for (let y = horizon; y < h; y++) u.fill(fogPx, (oy + y) * W + ox, (oy + y) * W + ox + w); this.put(); return; }
    const x0 = this.x0, z0 = this.z0, out = this.outside, fr = fogC[0], fg = fogC[1], fb = fogC[2];
    for (let y = horizon; y < h; y++) {              // the ground: each row a line across the world
      const v = (h / 2 - y - 0.5) / f, den = sp - cp * v;
      if (den <= 1e-5) { u.fill(fogPx, (oy + y) * W + ox, (oy + y) * W + ox + w); continue; }
      const t = cy / den, D = t * (cp + sp * v), step = t / f;
      const fog = D <= near ? 0 : D >= far ? 256 : ((D - near) / (far - near) * 256) | 0;
      let i = (oy + y) * W + ox;
      if (fog >= 256) { u.fill(fogPx, i, i + w); continue; }
      let lv = 0; const tpp = step * L[0].k;
      while (lv + 1 < L.length && tpp > (2 << lv)) lv++;
      const Lv = L[lv], tex = Lv.u, n = Lv.n, sh = Lv.shift, k = Lv.k;
      let wx = (cx + fx * D + rx * step * (0.5 - w / 2) - x0) * k, wz = (cz + fz * D + rz * step * (0.5 - w / 2) - z0) * k;
      const sx = rx * step * k, sz = rz * step * k, end = i + w;
      if (fog === 0) {
        for (; i < end; i++, wx += sx, wz += sz) {
          const tx = wx | 0, tz = wz | 0;
          u[i] = (tx >>> 0) < n && (tz >>> 0) < n ? tex[(tz << sh) + tx] : out;
        }
      } else {
        const g1 = 256 - fog, ar = fr * fog, ag = fg * fog, ab = fb * fog;
        for (; i < end; i++, wx += sx, wz += sz) {
          const tx = wx | 0, tz = wz | 0, c = (tx >>> 0) < n && (tz >>> 0) < n ? tex[(tz << sh) + tx] : out;
          u[i] = LE ? (0xff000000 | ((((c >> 16 & 255) * g1 + ab) >> 8) << 16) | ((((c >> 8 & 255) * g1 + ag) >> 8) << 8) | (((c & 255) * g1 + ar) >> 8)) >>> 0
                    : c;
        }
      }
    }
    this.put();
    this.qn = 0;
  },
  put() { const c = this.cam; if (this.rect) this.ctx.putImageData(this.img, 0, 0, c.ox, c.oy, c.vw, c.vh); else this.ctx.putImageData(this.img, 0, 0); },
  // where a point in the world falls on the screen: [x, y, scale (pixels a world unit), depth], or null behind
  project(x, y, z, o) {
    const c = this.cam, dx = x - c.x, dy = y - c.y, dz = z - c.z;
    const hd = dx * c.fx + dz * c.fz, lat = dx * c.rx + dz * c.rz;
    const d = hd * c.cp - dy * c.sp, up = hd * c.sp + dy * c.cp;
    if (d < 0.5) return null;
    o[0] = c.ox + c.vw / 2 + lat * c.f / d; o[1] = c.oy + c.vh / 2 - up * c.f / d; o[2] = c.f / d; o[3] = d;
    return o;
  },
  // a sprite to draw this frame (all drawn far to near by flush()): s from bake(), standing at x y z, size: world units a pixel of it
  sprite(s, x, y, z, scale, alpha) {
    const P = this._p || (this._p = new Float32Array(4));
    if (!this.project(x, y, z, P) || P[3] > this.fogFar) return;
    const k = P[2] * scale, w = s.c.width * k, hh = s.c.height * k, left = P[0] - s.ax * k;
    const c = this.cam; if (left + w < c.ox || left > c.ox + c.vw || w < 0.6 || P[1] - s.ay * k > c.oy + c.vh) return;
    if (this.qn >= this.queue.length) this.queue.push({ s: null, x: 0, y: 0, k: 0, d: 0, a: 1, poly: null, col: "" });
    const q = this.queue[this.qn++];
    q.s = s; q.x = left; q.y = P[1] - s.ay * k; q.w = w; q.h = hh; q.d = P[3]; q.poly = null;
    const fog = P[3] <= this.fogNear ? 0 : Math.min(1, (P[3] - this.fogNear) / (this.fogFar - this.fogNear));
    q.a = (alpha == null ? 1 : alpha) * (1 - fog * fog);
  },
  // a flat four-cornered shape between world points (a banner): corners as 12 numbers
  poly(pts, col, alpha) {
    const P = this._p || (this._p = new Float32Array(4));
    if (this.qn >= this.queue.length) this.queue.push({ s: null, x: 0, y: 0, k: 0, d: 0, a: 1, poly: null, col: "" });
    const q = this.queue[this.qn];
    if (!q.poly) q.poly = new Float32Array(8);
    let d = 0;
    for (let i = 0; i < 4; i++) { if (!this.project(pts[i * 3], pts[i * 3 + 1], pts[i * 3 + 2], P)) return; q.poly[i * 2] = P[0]; q.poly[i * 2 + 1] = P[1]; d += P[3] / 4; }
    if (d > this.fogFar) return;
    this.qn++; q.s = null; q.d = d; q.col = col;
    const fog = d <= this.fogNear ? 0 : Math.min(1, (d - this.fogNear) / (this.fogFar - this.fogNear));
    q.a = (alpha == null ? 1 : alpha) * (1 - fog * fog);
  },
  flush() {
    const q = this.queue, n = this.qn, ctx = this.ctx, c = this.cam;
    if (this.rect && c) { ctx.save(); ctx.beginPath(); ctx.rect(c.ox, c.oy, c.vw, c.vh); ctx.clip(); }
    for (let i = 1; i < n; i++) {                    // far to near (an insertion sort: nearly sorted from frame to frame)
      const e = q[i]; let j = i - 1;
      while (j >= 0 && q[j].d < e.d) { q[j + 1] = q[j]; j--; }
      q[j + 1] = e;
    }
    for (let i = 0; i < n; i++) {
      const e = q[i];
      ctx.globalAlpha = e.a;
      if (e.s) ctx.drawImage(e.s.c, e.x, e.y, e.w, e.h);
      else if (e.poly) {
        const p = e.poly; ctx.fillStyle = e.col; ctx.beginPath();
        ctx.moveTo(p[0], p[1]); ctx.lineTo(p[2], p[3]); ctx.lineTo(p[4], p[5]); ctx.lineTo(p[6], p[7]); ctx.closePath(); ctx.fill();
      }
    }
    ctx.globalAlpha = 1;
    if (this.rect && c) ctx.restore();
    this.qn = 0;
  }
};

// a mesh drawn once into a small canvas, lit the same way as the 3D renderer: seen from yaw (0: from behind, looking
// along +z), a little from above (pitch), ppu pixels a world unit; light {sun, sunCol, amb, ground} as numbers 0..1, the sun
// as seen by the viewer (x right, y up, z away), so every sprite of a turning thing is lit alike
function bake(mesh, o) {
  o = o || {};
  const yaw = o.yaw || 0, pitch = o.pitch == null ? 0.2 : o.pitch, roll = o.roll || 0, ppu = o.ppu || 8;
  const L = o.light || { sun: [-0.45, 0.8, -0.4], sunCol: [1, 0.95, 0.85], amb: [0.42, 0.47, 0.55], ground: [0.25, 0.22, 0.2] };
  const sl = Math.hypot(L.sun[0], L.sun[1], L.sun[2]), sun = [L.sun[0] / sl, L.sun[1] / sl, L.sun[2] / sl];
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), cr = Math.cos(roll), sr = Math.sin(roll);
  // the object turned by -yaw (the viewer goes round it), its roll; then seen from slightly above
  const view = (x, y, z, out) => {
    let X = x * cr - y * sr, Y = x * sr + y * cr, Z = z;     // roll about z (its own nose)
    const x1 = X * cy - Z * sy, z1 = X * sy + Z * cy; X = x1; Z = z1;
    const y2 = Y * cp + Z * sp, z2 = Z * cp - Y * sp;      // (seen from above: the top is nearer)
    out[0] = -X; out[1] = y2; out[2] = z2; return out;   // (x flipped: +x is on the viewer's left)
  };
  const tris = mesh.tris(), P = [];
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  const a = [0, 0, 0];
  for (const t of tris) {
    const q = [];
    for (let k = 0; k < 3; k++) { view(t[k * 3], t[k * 3 + 1], t[k * 3 + 2], a); q.push(a[0], a[1], a[2]); x0 = Math.min(x0, a[0]); x1 = Math.max(x1, a[0]); y0 = Math.min(y0, a[1]); y1 = Math.max(y1, a[1]); }
    // the face's normal, turned the same way: does it face the viewer (towards -z)?
    let nx = t[9], ny = t[10], nz = t[11];
    const X = nx * cr - ny * sr, Y = nx * sr + ny * cr, Z = nz, xx = X * cy - Z * sy, zz = X * sy + Z * cy;
    const vx = -xx, vy = Y * cp + zz * sp, vz = zz * cp - Y * sp, emis = t[15] === 254;
    if (vz > 0.02 && (t[15] === 255 || emis)) continue;   // (turned away)
    const d = Math.max(0, vx * sun[0] + vy * sun[1] + vz * sun[2]), hemi = 0.5 + 0.5 * vy;
    const lr = L.ground[0] + (L.amb[0] - L.ground[0]) * hemi + L.sunCol[0] * d, lg = L.ground[1] + (L.amb[1] - L.ground[1]) * hemi + L.sunCol[1] * d,
      lb = L.ground[2] + (L.amb[2] - L.ground[2]) * hemi + L.sunCol[2] * d;
    const glow = o.glow || 0;
    // (a face made with alpha 254 glows: drawn in its own colour, unlit, so Palette.sprite keeps it full-bright)
    const r = emis ? t[12] : Math.min(255, t[12] * (lr + (1 - lr) * glow)) | 0, g = emis ? t[13] : Math.min(255, t[13] * (lg + (1 - lg) * glow)) | 0, b = emis ? t[14] : Math.min(255, t[14] * (lb + (1 - lb) * glow)) | 0;
    P.push({ q, d: (q[2] + q[5] + q[8]) / 3, col: "rgb(" + r + "," + g + "," + b + ")", a: emis ? 1 : t[15] / 255 });
  }
  P.sort((p, q) => q.d - p.d);
  const W = Math.max(1, Math.ceil((x1 - x0) * ppu) + 2), H = Math.max(1, Math.ceil((y1 - y0) * ppu) + 2);
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const g = c.getContext("2d"); g.lineJoin = "round"; g.lineWidth = 0.6;
  for (const p of P) {
    const q = p.q; g.globalAlpha = p.a; g.fillStyle = g.strokeStyle = p.col; g.beginPath();
    g.moveTo((q[0] - x0) * ppu + 1, (y1 - q[1]) * ppu + 1); g.lineTo((q[3] - x0) * ppu + 1, (y1 - q[4]) * ppu + 1); g.lineTo((q[6] - x0) * ppu + 1, (y1 - q[7]) * ppu + 1);
    g.closePath(); g.fill(); if (p.a === 1) g.stroke();
  }
  return { c, ax: (0 - x0) * ppu + 1, ay: (y1 - 0) * ppu + 1, ppu };
}

// ---------------------------------------------------------------- the quality rungs, and keeping the frame rate steady
// A game's graphics presets (picture() → "low" | "medium" | "high" | "ultra"): the rung each holds, on the 3D ladder's
// eight (the 2D ladder's and a game's own are scaled to theirs). "auto" (the box finds its own) is the default;
// "light" and "rich" are the older pair, kept for saves that hold them.
const PRESETS = { low: 4, medium: 6, high: 7, ultra: 8 };
// gl: h the height drawn (the width follows the screen; shown a whole number of times as big, crisp), far the draw
// distance, fps what to hold, look (0 light: a Pi 3's; 1 full: a Pi 4's and up), mirror (0 none, 1 the near world and
// what moves, 2 the sky too: what shows in the water), detail (more small things, nearer than far), wakes, and the
// first way's waves and sun. Every rung holds 60 but the lowest two: pixels are given up before frames, and when even
// the smallest picture runs late it's the frames at a good size (rung 1), then at the smallest. flat: the 2D renderer's.
const LADDER = {
  gl: [
    { h: 216, far: 420, fps: 30, look: 0, mirror: 0, waves: 0, sun: 0, detail: 0.4, wakes: 2 },
    { h: 360, far: 560, fps: 30, look: 0, mirror: 1, waves: 0, sun: 0, detail: 0.6, wakes: 3 },
    { h: 216, far: 420, fps: 60, look: 0, mirror: 0, waves: 0, sun: 0, detail: 0.4, wakes: 2 },
    { h: 270, far: 480, fps: 60, look: 0, mirror: 1, waves: 0, sun: 0, detail: 0.5, wakes: 3 },
    { h: 360, far: 560, fps: 60, look: 0, mirror: 2, waves: 0, sun: 1, detail: 0.6, wakes: 4 },
    { h: 540, far: 640, fps: 60, look: 0, mirror: 2, waves: 0, sun: 1, detail: 0.75, wakes: 4 },
    { h: 540, far: 760, fps: 60, look: 1, mirror: 2, waves: 1, sun: 1, detail: 0.9, wakes: 4 },
    { h: 720, far: 900, fps: 60, look: 1, mirror: 2, waves: 1, sun: 1, detail: 1, wakes: 4 },
    { h: 1080, far: 1100, fps: 60, look: 1, mirror: 2, waves: 1, sun: 1, detail: 1, wakes: 4 }
  ],
  flat: [
    { h: 112, far: 150, fps: 30, detail: 0.4 },
    { h: 135, far: 170, fps: 30, detail: 0.5 },
    { h: 160, far: 190, fps: 30, detail: 0.6 },
    { h: 160, far: 200, fps: 60, detail: 0.7 },
    { h: 200, far: 240, fps: 60, detail: 0.85 },
    { h: 240, far: 280, fps: 60, detail: 1 }
  ]
};

// where to start, from what the browser is and the test: {mode, rung, top (the highest it may climb to), why}
function plan(p, b) {
  b = b || {};
  const flatTop = LADDER.flat.length - 1, glTop = LADDER.gl.length - 1;
  const flatStart = () => b.cpu == null ? 1 : b.cpu < 20 ? 4 : b.cpu < 45 ? 3 : b.cpu < 90 ? 2 : b.cpu < 160 ? 1 : 0;
  const strong = (b.draws || 0) >= 128 && (b.fill || 0) >= 8;
  if (!p.webgl1) return { mode: "flat", rung: flatStart(), top: flatTop, why: "no WebGL in this browser" };
  if (p.software && !strong) return { mode: "flat", rung: flatStart(), top: flatTop, why: "WebGL here is software (" + (p.renderer || "no GPU") + ")" };
  let rung, top, why;
  // A Pi keeps to its own kind's rungs whatever the test says (the test can't see what the browser spends putting the
  // page together at the TV's size, which is most of a Pi 3's frame): the light look for a Pi 3, the full one from a
  // Pi 4. The test can only say "less". The governor finds the rest while the game plays.
  const pi = p.family === "pi3" || p.family === "pi4" || p.family === "pi5";
  if (p.family === "pi3") { rung = 4; top = 5; why = "a Pi 3's GPU"; }
  else if (p.family === "pi4") { rung = 6; top = 7; why = "a Pi 4's GPU"; }
  else if (p.family === "pi5") { rung = 7; top = glTop; why = "a Pi 5's GPU"; }
  else if (p.software) { rung = 3; top = 5; why = "fast software WebGL"; }
  else { rung = 6; top = glTop; why = p.family === "mobile" ? "a mobile GPU" : "a desktop GPU"; }
  if (b.draws != null) {                             // the test says more than the name
    const d = b.draws, f = b.fill;
    if (d < 8 || f < 0.5) { rung = Math.min(rung, 2); why += ", slow in the test"; }
    else if (d < 24 || f < 1.5) { rung = Math.min(rung, 3); why += ", modest in the test"; }
    else if (!pi && d >= 512 && f >= 16) { rung = Math.max(rung, 8); top = glTop; why += ", strong in the test"; }
    else if (!pi && d >= 256 && f >= 8) { rung = Math.max(rung, 7); top = glTop; why += ", good in the test"; }
  }
  return { mode: "gl", rung: Math.min(rung, top), top, why };
}

// a ~2 s test. First the screen's own rate (frames with nothing in them). With a renderer: draw calls of a small rock
// (196 triangles) a frame that hold 60 fps, doubling; then screens of see-through fill (at 640×360) a frame that hold
// 60 fps. Always: the time for a fixed bit of JavaScript (cpu, ms). done({cpu, draws, fill, hz, ms})
function bench(g3, done, onStep) {
  const r = { cpu: 0, draws: null, fill: null, hz: 60, ms: 0 }, t0 = performance.now();
  { // the processor: a fixed loop of float maths and array work
    const a = new Float32Array(4096); let s = 0;
    const s0 = performance.now();
    for (let k = 0; k < 600; k++) for (let i = 0; i < 4096; i++) { a[i] = a[i] * 0.999 + Math.sqrt(i + k) * 0.001; s += a[i]; }
    r.cpu = Math.round((performance.now() - s0) * 10) / 10; r.sum = s;
  }
  if (!g3) { r.ms = Math.round(performance.now() - t0); return setTimeout(() => done(r), 0); }
  const gl = g3.gl, cv = g3.canvas, ow = cv.width, oh = cv.height;
  gl.disable(gl.SCISSOR_TEST);                       // (a split screen's last view may have left it on)
  const rock = new Mesh(); rock.seed = 7; rock.jit = 0.06;
  rock.stack([[1, 0], [0.9, 0.6], [0.55, 1.1], [0.2, 1.4]], 14, [0x8a8076, 0x9a9086, 0xaaa096], 0xb8b0a6, 0.12);
  const R = g3.upload(rock), M = new Float32Array(16);
  const sheet = new Mesh(); sheet.alpha = 26;            // (in the screen's own space: it covers all of it)
  sheet.quad(-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0, 0xffffff, 0, 0, -1);
  const S = g3.upload(sheet);
  g3.light({ fog: 0x9ab0c8, near: 400, far: 900, top: 0x5080c0, horizon: 0x9ab0c8 });
  let phase = -1, load = 0, last = 0, deltas = [], ok = 0;
  const STEP = 8;
  function scene() {
    g3.begin(0, 6, -22, 0, 0, 0, 1.0, 1, 200);
    if (phase === 0) for (let i = 0; i < load; i++) {
      const a = i * 2.399, d = 3 + Math.sqrt(i) * 1.6;
      M4.model(M, Math.cos(a) * d, 0, Math.sin(a) * d, i, 0, 0, 1); g3.lit(R, M, 1, 1, 1, 0);
    }
    if (phase === 1) { M4.ident(g3.vp); for (let i = 0; i < load; i++) g3.glow(S, IDENT, 1, 1, 1, 1, "mix"); }
    else g3.sky(false);
  }
  function next(holds) {
    if (onStep) onStep(phase, load, holds);
    const spent = performance.now() - t0;
    if (phase === -1) { phase = 0; load = 8; return; }
    if (holds) ok = load;
    if (holds && load < (phase === 0 ? 1024 : 64) && spent < (phase === 0 ? 1300 : 2400)) { load *= 2; return; }
    if (phase === 0) { r.draws = ok; phase = 1; load = 1; ok = 0; cv.width = 640; cv.height = 360; return; }
    r.fill = ok || 0.25; phase = 2;
  }
  function tick(now) {
    if (last) {
      const d = now - last; deltas.push(d);
      if (d > 150 && phase >= 0) { deltas = []; next(false); }   // (far too slow: no need to wait for more)
    }
    last = now;
    if (deltas.length >= STEP) {                       // a step: did it hold 60 fps?
      const s = deltas.slice(2).sort((a, b) => a - b), med = s[s.length >> 1];
      deltas = [];
      if (phase === -1) r.hz = Math.max(24, Math.min(240, Math.round(1000 / med)));
      next(med < Math.max(18.5, 1150 / r.hz));
    }
    if (phase === 2) return finish();
    scene(); requestAnimationFrame(tick);
  }
  function finish() {
    g3.free(R); g3.free(S); cv.width = ow; cv.height = oh;
    r.ms = Math.round(performance.now() - t0); done(r);
  }
  cv.width = 320; cv.height = 180;
  requestAnimationFrame(tick);
}

// keeps the frame rate steady. tick(now) on every animation frame says whether to draw this one (30 fps: every other one);
// after drawing, work(ms) says how long the game took. Late frames (half a frame or more) for a tenth of two seconds: a
// rung down; none at all for six seconds, with time to spare: a rung up (but never back to one that ran late).
function Governor(ladder, rung, top, change) {
  this.ladder = ladder; this.rung = rung; this.top = top == null ? ladder.length - 1 : top; this.change = change || null;
  this.last = 0; this.win = 0; this.n = 0; this.late = 0; this.workSum = 0; this.calm = 0; this.quiet = 0; this.wait = 0;
  this.fps = 0; this.shown = 0; this.frames = 0; this.fpsAt = 0; this.lock = false; this.log = [];
  this.workMs = 0;                                   // the game's work a frame drawn, smoothed (ms)
  this.ref = 1000 / 60; this.prev = 0; this.per = 1; this.perFps = 0;   // the screen's own refresh (ms), learned from every one, and refreshes a frame (see tick)
  this.ran = { frames: 0, late: 0, worst: 0, secs: 0, work: 0, low: 1e9 };   // how it ran since it started (or since ran was read): for a report
}
Governor.prototype = {
  get cur() { return this.ladder[this.rung]; },
  // Called on every refresh of the screen. A frame is drawn every so many refreshes: the fewest that cover the rung's
  // interval, less a little slack (as it always was: 4 ms, or 45% of a refresh on a fast screen), held once chosen
  // until the screen's beat clearly changes. So a rung's frames are the same number of refreshes apart, every one: 60
  // a second on a 60 Hz screen one refresh each, 30 two, on a 120 Hz screen 40 three. The refresh is learned from
  // every one. (The slack was a fixed 4 ms with nothing held: a refresh a little late could tip a frame into the
  // refresh before on a fast screen, so 240 Hz went three refreshes, four, three.)
  tick(now) {
    if (this.prev) { const g = now - this.prev; if (g > this.ref * 0.2 && g < this.ref * 1.6) this.ref += (g - this.ref) * 0.05; }
    this.prev = now;
    const iv = 1000 / this.ladder[this.rung].fps, x = (iv - Math.min(4, this.ref * 0.45)) / this.ref;
    if (this.perFps !== iv) { this.per = Math.max(1, Math.ceil(x)); this.perFps = iv; }
    else if (x > this.per + 0.08 || x < this.per - 1.08) this.per = Math.max(1, Math.ceil(x));
    if (this.last && now - this.last < (this.per - 0.5) * this.ref) return false;
    const gap = this.last ? now - this.last : iv;
    this.last = now;
    this.frames++;
    if (now - this.fpsAt >= 1000) { this.fps = Math.round(this.frames * 1000 / (now - this.fpsAt)); this.frames = 0; if (this.fpsAt && now >= this.wait && this.fps < this.ran.low) this.ran.low = this.fps; this.fpsAt = now; }
    if (document.hidden || gap > 400) { this.reset(now); return true; }   // (back from elsewhere: not the game's doing)
    if (now >= this.wait) { const R = this.ran; R.frames++; R.secs += gap / 1000; if (gap > iv + this.ref / 2) R.late++; if (gap > R.worst) R.worst = gap; }   // (late: a refresh or more after its time; a steady 30 isn't late)
    if (now < this.wait) return true;
    if (!this.win) this.win = now;
    this.n++; if (gap > iv * 1.5) this.late++;
    if (now - this.win >= 2000) this.judge(now, iv);
    return true;
  },
  work(ms) { this.workSum += ms; this.workMs += (ms - this.workMs) * 0.05; if (ms > this.ran.work) this.ran.work = ms; },
  miss(k) { if (performance.now() >= this.wait) this.late += k; },   // frames drawn late elsewhere (a Ray game's helpers, still busy)
  reset(now) { this.win = 0; this.n = 0; this.late = 0; this.workSum = 0; this.wait = now + 800; },
  hold(ms) { this.wait = performance.now() + (ms || 1500); this.win = 0; this.n = 0; this.late = 0; this.workSum = 0; },
  judge(now, iv) {
    const lateK = this.n ? this.late / this.n : 0, work = this.n ? this.workSum / this.n : 0;
    this.win = now; this.n = 0; this.late = 0; this.workSum = 0;
    if (this.lock) return;
    if (lateK > 0.1 && this.rung > 0) {
      if (this.quiet) this.top = Math.min(this.top, this.rung - 1);   // it ran late just after going up: not again
      let to = this.rung - 1, why = "late " + Math.round(lateK * 100) + "%";
      if (work > iv * 0.8) {                         // the game's own work fills the frame: a smaller picture won't help,
        const fps = this.ladder[this.rung].fps;      // fewer frames will (the best rung below at a lower rate)
        for (let r = this.rung - 1; r >= 0; r--) if (this.ladder[r].fps < fps) { to = r; why += ", busy " + work.toFixed(0) + " ms"; break; }
      }
      this.set(to, why, now);
      this.calm = 0; this.quiet = 0;
    } else if (lateK === 0 && work < iv * 0.5) {
      this.calm++;
      if (this.quiet) this.quiet--;
      if (this.calm >= 3 && this.rung < this.top) { this.set(this.rung + 1, "room to spare", now); this.calm = 0; this.quiet = 2; }
    } else { this.calm = 0; if (this.quiet) this.quiet--; }
  },
  set(r, why, now) {
    r = Math.max(0, Math.min(this.ladder.length - 1, r));
    if (r === this.rung) return;
    now = now == null ? performance.now() : now;
    this.log.push(Math.round(now / 100) / 10 + "s " + this.rung + "→" + r + " (" + why + ")");
    if (this.log.length > 12) this.log.shift();
    this.rung = r; this.wait = now + 1200;
    if (this.change) this.change(r, why);
  }
};

// what was found, as rows to show ([label, value]) and as one line to read out or photograph
function rows(p, b, pl) {
  b = b || {};
  return [
    ["GPU", p.renderer || "–"], ["Made by", p.vendor || "–"], ["What it is", p.name + (p.caveat ? " (the browser calls it slow)" : "")],
    ["WebGL", (p.webgl1 ? "1 yes" : "1 no") + " · " + (p.webgl2 ? "2 yes" : "2 no") + (p.webgl1 ? " · max texture " + p.maxTex + (p.derivatives ? " · derivatives" : "") + (p.highp ? " · highp" : "") : "")],
    ["Processor", (p.cores || "?") + " cores · " + (p.memory ? p.memory + " GB (as the browser rounds it)" : "memory not said") + (p.arch ? " · " + p.arch : "") + (p.chrome ? " · Chromium " + p.chrome : "")],
    ["Test", b.ms ? (b.draws != null ? b.draws + " draws and " + b.fill + " screens of fill at 60 fps · " : p.webgl1 && !p.software ? "" : "no GPU to test · ") + "script " + b.cpu + " ms · screen " + b.hz + " Hz · " + (b.ms / 1000).toFixed(1) + " s" : "not run yet"],
    ["Chose", pl ? (pl.mode === "gl" ? "3D" : pl.mode === "ray" ? "drawn by the processor" : "2D") + ", rung " + pl.rung + " of " + (LADDER[pl.mode].length - 1) + " (up to " + pl.top + "): " + pl.why : "–"]
  ];
}
function line(p, b, pl) {
  b = b || {};
  return [p.renderer || "no WebGL", "WebGL1 " + (p.webgl1 ? "yes" : "no") + " WebGL2 " + (p.webgl2 ? "yes" : "no") + (p.software ? " software" : ""),
    (p.cores || "?") + " cores " + (p.memory || "?") + " GB", "draws " + (b.draws == null ? "–" : b.draws) + " fill " + (b.fill == null ? "–" : b.fill),
    "cpu " + b.cpu + " ms " + b.hz + " Hz", pl ? (pl.mode === "gl" ? "3D" : pl.mode === "ray" ? "ray" : "2D") + " rung " + pl.rung + "/" + pl.top : ""].join(" | ");
}

// ================================================================ the engine's other parts: what every game here needs
// (a game is one page: its own content and rules on top of these; each part is used by Tidewing, the first one)

// ---------------------------------------------------------------- small tools
const U = {
  TAU, clamp: (v, a, b) => v < a ? a : v > b ? b : v, lerp: (a, b, t) => a + (b - a) * t,
  wrap(a) { a = (a + Math.PI) % TAU; if (a < 0) a += TAU; return a - Math.PI; },   // an angle in -π..π
  rand(a) {                                          // a seeded random (the same world from the same seed)
    return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  },
  hex: c => "#" + (c >>> 0).toString(16).padStart(6, "0"),
  rgb01: c => [((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255],
  shade: (c, k) => (Math.min(255, ((c >> 16) & 255) * k) << 16) | (Math.min(255, ((c >> 8) & 255) * k) << 8) | Math.min(255, (c & 255) * k),
  mix: (a, b, t) => (Math.round(((a >> 16) & 255) + ((((b >> 16) & 255) - ((a >> 16) & 255)) * t)) << 16) |
    (Math.round(((a >> 8) & 255) + ((((b >> 8) & 255) - ((a >> 8) & 255)) * t)) << 8) | Math.round((a & 255) + (((b & 255) - (a & 255)) * t)),
  esc: s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]),
  time: t => !isFinite(t) || t >= 1e8 ? "–" : Math.floor(t / 60) + ":" + (t % 60).toFixed(1).padStart(4, "0"),
  ord: n => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : n % 10 === 1 ? "st" : n % 10 === 2 ? "nd" : n % 10 === 3 ? "rd" : "th")
};
// turns everything built so far about a pivot (ox oy oz): yaw, then pitch (nose down), then roll; normals too. With
// meshes for parts joined after, that's a body that leans, falls or lies down (parts that move together)
Mesh.prototype.turn = function (yaw, pitch, roll, ox, oy, oz) {
  ox = ox || 0; oy = oy || 0; oz = oz || 0;
  const M = M4.model(new Float32Array(16), 0, 0, 0, yaw || 0, pitch || 0, roll || 0, 1), f = this.f, i8 = this.i8;
  for (let i = 0; i < this.n; i++) {
    const x = f[i * 5] - ox, y = f[i * 5 + 1] - oy, z = f[i * 5 + 2] - oz, o = i * 20;
    f[i * 5] = M[0] * x + M[4] * y + M[8] * z + ox; f[i * 5 + 1] = M[1] * x + M[5] * y + M[9] * z + oy; f[i * 5 + 2] = M[2] * x + M[6] * y + M[10] * z + oz;
    const nx = i8[o + 12], ny = i8[o + 13], nz = i8[o + 14];
    i8[o + 12] = Math.round(M[0] * nx + M[4] * ny + M[8] * nz); i8[o + 13] = Math.round(M[1] * nx + M[5] * ny + M[9] * nz); i8[o + 14] = Math.round(M[2] * nx + M[6] * ny + M[10] * nz);
  }
  return this;
};
// Its light worked out now and kept in its colours, for a still world drawn with GL.still (nothing to work out a frame
// but where each vertex is): L {sun: towards it, sunCol, amb, ground} as GL.light takes them; o {shade(x, y, z) → how
// much of the sun reaches there (0 in shadow … 1), sky(x, y, z, ny) → how much of the sky's light (1: all of it; less
// in a hollow or at the foot of something)}. Vertices that are their own light (glow, or alpha 254) are left as they are.
Mesh.prototype.light = function (L, o) {
  o = o || {};
  const f = this.f, i8 = this.i8, u8 = this.u8, sun = L.sun, sl = Math.hypot(sun[0], sun[1], sun[2]) || 1, sx = sun[0] / sl, sy = sun[1] / sl, sz = sun[2] / sl;
  const sc = hexRGB(L.sunCol), am = hexRGB(L.amb), gr = hexRGB(L.ground);
  // A painted look, all of it worked out here as the mesh is lit (no new draw, no new shader, the same on every rung):
  // wrap (0..1) lets the sun reach round a shape, so its shade is soft rather than cut; mottle (0..0.3) varies each
  // corner's light a little by where it is, like brushwork, and the same place always the same (corners that meet
  // match, so a surface goes smoothly light to dark); warmth (0..1) leans that variation from cool (bluer) to warm;
  // facet (0..0.4) gives each flat face a tone of its own, as a painter lays a stroke on each plane of a rock or a wall
  // (by the face's plane, so a quad's two triangles agree): most on what stands up, little on level ground.
  const wr = L.wrap || 0, mo = L.mottle || 0, wm = L.warmth || 0, fa = L.facet || 0;
  for (let i = this.lit || 0; i < this.n; i++) {
    const q = i * 20;
    if (u8[q + 19] === 254) { i8[q + 15] = 127; u8[q + 19] = 255; continue; }
    if (i8[q + 15] > 0) continue;
    const nx = i8[q + 12] / 127, ny = i8[q + 13] / 127, nz = i8[q + 14] / 127, x = f[i * 5], y = f[i * 5 + 1], z = f[i * 5 + 2];
    let d = nx * sx + ny * sy + nz * sz; if (wr) d = (d + wr) / (1 + wr); if (d < 0) d = 0;
    if (d > 0 && o.shade) d *= o.shade(x + nx * 0.6, y + ny * 0.6 + 0.2, z + nz * 0.6);
    const k = 0.5 + 0.5 * ny, a = o.sky ? o.sky(x, y, z, ny) : 1;
    let r = u8[q + 16] * (((gr[0] + (am[0] - gr[0]) * k) * a + sc[0] * d) / 255), g = u8[q + 17] * (((gr[1] + (am[1] - gr[1]) * k) * a + sc[1] * d) / 255), b = u8[q + 18] * (((gr[2] + (am[2] - gr[2]) * k) * a + sc[2] * d) / 255);
    if (mo) {
      let h = Math.imul(Math.round(x * 1.7) | 0, 73856093) ^ Math.imul(Math.round(y * 1.7) | 0, 19349663) ^ Math.imul(Math.round(z * 1.7) | 0, 83492791);
      h = Math.imul(h ^ (h >>> 13), 1274126177); const v = ((h >>> 8) & 255) / 127.5 - 1, t = ((h >>> 16) & 255) / 255;   // (-1..1 how light, 0..1 which way its hue leans)
      const lk = 1 + v * mo, hk = (t - 0.5 + (wm - 0.5) * 0.6) * mo * 0.6;
      r *= lk * (1 + hk); g *= lk; b *= lk * (1 - hk);
    }
    if (fa) {
      const pd = nx * x + ny * y + nz * z;
      let h = Math.imul(Math.round(nx * 6) + 7, 73856093) ^ Math.imul(Math.round(ny * 6) + 7, 19349663) ^ Math.imul(Math.round(nz * 6) + 7, 83492791) ^ Math.imul(Math.round(pd * 2) | 0, 2654435761);
      h = Math.imul(h ^ (h >>> 15), 2246822519); h ^= h >>> 13;
      const v = ((h >>> 8) & 255) / 127.5 - 1, t = ((h >>> 16) & 255) / 255, up = 1 - ny * ny * 0.8;   // (level ground: a fifth as much)
      const lk = 1 + v * fa * up, hk = (t - 0.5 + (wm - 0.5) * 0.6) * fa * up * 0.5;
      r *= lk * (1 + hk); g *= lk; b *= lk * (1 - hk);
    }
    u8[q + 16] = r > 255 ? 255 : r; u8[q + 17] = g > 255 ? 255 : g; u8[q + 18] = b > 255 ? 255 : b;
  }
  this.lit = this.n;                                 // (what's built after this is lit by the next call)
  return this;
};
// A thing made once, set down many times: src's triangles (built about its own middle, standing on y = 0) copied into
// this mesh at x y z, turned by yaw, sized s (sy: up and down, if different), its colours times shade (1: as they are).
// It's the engine's way to have many trees and rocks: no vertex is worked out again and nothing is built twice, and
// what's stamped into a chunk is still drawn with the chunk's one call (a Pi 3's GPU has no instanced drawing; where
// there is one, a draw call for each kind of thing would still cost it more than this does).
Mesh.prototype.stamp = function (src, x, y, z, yaw, s, sy, shade) {
  const n = src.n; if (!n) return this;
  this.room(n);
  const c = Math.cos(yaw || 0), sn = Math.sin(yaw || 0), k = s == null ? 1 : s, ky = sy == null ? k : sy, sh = shade == null ? 1 : shade;
  const f = this.f, sf = src.f, i8 = this.i8, s8 = src.i8, u8 = this.u8, su = src.u8, base = this.n;
  for (let i = 0; i < n; i++) {
    const a = i * 5, b = (base + i) * 5, o = i * 20, q = (base + i) * 20, px = sf[a], pz = sf[a + 2], nx = s8[o + 12], nz = s8[o + 14];
    f[b] = x + (px * c + pz * sn) * k; f[b + 1] = y + sf[a + 1] * ky; f[b + 2] = z + (pz * c - px * sn) * k;
    i8[q + 12] = Math.round(nx * c + nz * sn); i8[q + 13] = s8[o + 13]; i8[q + 14] = Math.round(nz * c - nx * sn); i8[q + 15] = s8[o + 15];
    if (sh === 1 || s8[o + 15] > 0) { u8[q + 16] = su[o + 16]; u8[q + 17] = su[o + 17]; u8[q + 18] = su[o + 18]; }
    else { const r = su[o + 16] * sh, g = su[o + 17] * sh, bl = su[o + 18] * sh; u8[q + 16] = r > 255 ? 255 : r; u8[q + 17] = g > 255 ? 255 : g; u8[q + 18] = bl > 255 ? 255 : bl; }
    u8[q + 19] = su[o + 19];
  }
  this.n += n; return this;
};
// Which of this mesh's vertices give way to the wind (GL.wind), by their height: none at y0 and below, most at y1 and
// above (k of full, 0 to 1). It's kept in each vertex's alpha, which a still mesh doesn't otherwise use; for a thing
// built about its own middle (a tuft, a crown), before it's stamped into the world.
Mesh.prototype.sway = function (y0, y1, k) {
  const f = this.f, u8 = this.u8, span = Math.max(1e-6, y1 - y0);
  for (let v = 0; v < this.n; v++) { const t = Math.max(0, Math.min(1, (f[v * 5 + 1] - y0) / span)); const a = 255 - Math.round(t * (k == null ? 1 : k) * 255); u8[v * 20 + 19] = a > 251 && a < 255 ? 251 : a; }   // (252 to 254 are taken: see Mesh.LAID)
  return this;
};
// A still mesh's vertex alpha, all it means: 255 stands still; 254 is its own light (Mesh.light turns it into glow);
// 253 (Mesh.STONE) is dressed stone in a deep picture (GL.deep: paving on grass has stone's relief, not the grass's); 252 (Mesh.LAID) is a shadow laid on the ground (Kit.cast), and stands still; 251 and less
// give way to the wind, the less the more (Mesh.sway). The wind's shader moves nothing at 252 and over.
Mesh.LAID = 252; Mesh.STONE = 253;
// Every face of this mesh lit as if it faced one way (up, by default): for grass and leaves, whose blades face every
// way and would be lit bright and black by turns. Before its light is worked out.
Mesh.prototype.facing = function (nx, ny, nz) {
  const i8 = this.i8, l = Math.hypot(nx || 0, ny == null ? 1 : ny, nz || 0) || 1, x = Math.round((nx || 0) / l * 127), y = Math.round((ny == null ? 1 : ny) / l * 127), z = Math.round((nz || 0) / l * 127);
  for (let v = 0; v < this.n; v++) { i8[v * 20 + 12] = x; i8[v * 20 + 13] = y; i8[v * 20 + 14] = z; }
  return this;
};
Mesh.prototype.reset = function () { this.n = 0; this.lit = 0; this.glow = 0; this.alpha = 255; this.jit = 0; return this.at(0, 0, 0); };   // (empty again, its memory kept: to build the next thing in)
// another mesh's vertices added as they are (glowing: each its own light from now on)
Mesh.prototype.add = function (src, glowing) {
  const n = src.n; if (!n) return this;
  this.room(n); this.u8.set(src.vw0 && src.vw0.length === n * 20 ? src.vw0 : (src.vw0 = new Uint8Array(src.buf, 0, n * 20)), this.n * 20);
  if (glowing) for (let i = this.n; i < this.n + n; i++) this.i8[i * 20 + 15] = 127;
  this.n += n; return this;
};
Mesh.join = function (list) {                      // several meshes as one
  const out = new Mesh(list.reduce((a, m) => a + m.n, 0) + 3);
  for (const m of list) { out.room(m.n); out.u8.set(new Uint8Array(m.buf, 0, m.n * 20), out.n * 20); out.n += m.n; }
  return out;
};

// ---------------------------------------------------------------- bodies: a skeleton, poses as numbers, a pose at a time
// No skinning: a body is parts on a skeleton. A pose's joints are worked out once (pose()), each part is built where its
// joint puts it (at(), or attach() for a thing held or worn), and the whole pose goes into one mesh: one draw call a body
// and nothing to work out a frame but its matrix. A transform here is 12 numbers, as a Mesh keeps its own (m.t): the
// three axes (columns, sized), then where.
// joints: [name, parent (its number; -1 the root), x, y, z (where in the parent), kind]. kind "spine": it stands up from
// its parent, and swinging it forward leans it forward; "arm" and "leg": set out from the middle by a broad body (bulk,
// and its square root for legs); anything else hangs down, and swinging it forward raises it. A name ending in R is the
// right side: its roll and turn are the left's mirrored, so one pose's numbers read the same on both sides.
function rot12(o, yaw, pitch, roll, sx, sy, sz) {
  const cy = Math.cos(yaw), sy_ = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), cr = Math.cos(roll), sr = Math.sin(roll);
  sy = sy == null ? sx : sy; sz = sz == null ? sx : sz;
  o[0] = (cy * cr + sy_ * sp * sr) * sx; o[1] = cp * sr * sx; o[2] = (-sy_ * cr + cy * sp * sr) * sx;
  o[3] = (-cy * sr + sy_ * sp * cr) * sy; o[4] = cp * cr * sy; o[5] = (sy_ * sr + cy * sp * cr) * sy;
  o[6] = sy_ * cp * sz; o[7] = -sp * sz; o[8] = cy * cp * sz; o[9] = o[10] = o[11] = 0; return o;
}
const T12_TMP = new Float32Array(12);
function mul12(o, a, b) {                            // o = a, then b's frame inside it
  const r = T12_TMP;
  for (let j = 0; j < 3; j++) for (let i = 0; i < 3; i++) r[j * 3 + i] = a[i] * b[j * 3] + a[3 + i] * b[j * 3 + 1] + a[6 + i] * b[j * 3 + 2];
  for (let i = 0; i < 3; i++) r[9 + i] = a[i] * b[9] + a[3 + i] * b[10] + a[6 + i] * b[11] + a[9 + i];
  for (let i = 0; i < 12; i++) o[i] = r[i];
  return o;
}
function Rig(joints) {
  this.joints = joints || Rig.HUMAN; this.n = this.joints.length; this.index = {};
  this.W = []; for (let i = 0; i < this.n; i++) { this.index[this.joints[i][0]] = i; this.W.push(new Float32Array(12)); }
  this.L = new Float32Array(12); this.P = new Float32Array(12);
}
// a person's: hips, chest and head; each arm in three (upper, fore, hand) and each leg (thigh, shin, foot). About 1.9 tall
Rig.HUMAN = [
  ["hips", -1, 0, 0.95, 0], ["chest", 0, 0, 0.1, 0, "spine"], ["head", 1, 0, 0.52, 0, "spine"],
  ["armR", 1, -0.21, 0.44, 0, "arm"], ["foreR", 3, 0, -0.3, 0], ["handR", 4, 0, -0.27, 0],
  ["armL", 1, 0.21, 0.44, 0, "arm"], ["foreL", 6, 0, -0.3, 0], ["handL", 7, 0, -0.27, 0],
  ["legR", 0, -0.1, -0.03, 0, "leg"], ["shinR", 9, 0, -0.44, 0], ["footR", 10, 0, -0.43, 0],
  ["legL", 0, 0.1, -0.03, 0, "leg"], ["shinL", 12, 0, -0.44, 0], ["footL", 13, 0, -0.43, 0]
];
Rig.prototype = {
  // a pose's joints: P {joint: [swing forward, roll out, turn], …, y: the root lower by this, lean: the whole body tipped
  // forward}; joints not named stay as built. s: the body's size; bulk: how broad (1 as built)
  pose(P, s, bulk) {
    const J = this.joints, W = this.W, L = this.L; s = s || 1; bulk = bulk || 1;
    for (let i = 0; i < this.n; i++) {
      const j = J[i], name = j[0], parent = j[1], kind = j[5], a = P[name] || null;
      if (parent < 0) {
        rot12(W[i], 0, P.lean || 0, 0, s); W[i][9] = j[2] * s; W[i][10] = (j[3] + (P.y || 0)) * s; W[i][11] = j[4] * s;
        if (P.lean) W[i][10] -= Math.abs(Math.sin(P.lean)) * 0.1 * s;
        continue;
      }
      const side = name.endsWith("R") ? -1 : 1, up = kind === "spine", wide = kind === "arm" ? bulk : kind === "leg" ? Math.sqrt(bulk) : 1;
      rot12(L, a ? a[2] * (up ? 1 : side) : 0, a ? (up ? a[0] : -a[0]) : 0, a ? a[1] * side : 0, 1);
      L[9] = j[2] * wide; L[10] = j[3]; L[11] = j[4];
      mul12(W[i], W[parent], L);
    }
    return this;
  },
  joint(j) { return typeof j === "number" ? j : this.index[j]; },
  // what's built next in m goes where joint j is, turned and sized with it (m.at(0, 0, 0) after, for the rest)
  at(m, j) {
    const B = this.binding;
    if (B && B.m === m) { const t = m.t; t[0] = t[4] = t[8] = 1; t[1] = t[2] = t[3] = t[5] = t[6] = t[7] = t[9] = t[10] = t[11] = 0; B.marks.push(m.n, this.joint(j)); return m; }
    const w = this.W[this.joint(j)], t = m.t; for (let i = 0; i < 12; i++) t[i] = w[i]; return m;
  },
  // a thing held or worn: x y z in joint j's frame, turned (yaw, pitch, roll) and sized (s) there
  attach(m, j, x, y, z, yaw, pitch, roll, s) {
    const L = this.L; rot12(L, yaw || 0, pitch || 0, roll || 0, s == null ? 1 : s); L[9] = x || 0; L[10] = y || 0; L[11] = z || 0;
    const B = this.binding;
    if (B && B.m === m) { const t = m.t; for (let i = 0; i < 12; i++) t[i] = L[i]; B.marks.push(m.n, this.joint(j)); return m; }
    mul12(this.P, this.W[this.joint(j)], L); const t = m.t; for (let i = 0; i < 12; i++) t[i] = this.P[i];
    return m;
  },
  // where joint j is in this pose (in the body's own space, standing on y = 0): out [x, y, z]
  where(j, out) { const w = this.W[this.joint(j)]; out[0] = w[9]; out[1] = w[10]; out[2] = w[11]; return out; },
  // A body built once and moved after, instead of a mesh baked for each pose: fn(m) builds it as for a pose (pose(),
  // then at() and attach() for each part), and each vertex is kept with its joint and its place in that joint's own
  // frame; what's built with no joint (after m.at()) stays where it was built. Returns a Skin: skin.mesh is the body,
  // skin.pose() moves it to the rig's pose as it stands now (after pose(P), or pose(Rig.mix(…))), in place. cap: the
  // most vertices (2048).
  bind(fn, cap) {
    const m = new Mesh(cap || 2048), marks = [], at = m.at;
    m.at = function () { marks.push(this.n, -1); return at.apply(this, arguments); };   // (built with no joint)
    this.binding = { m, marks };
    try { fn(m); } finally { this.binding = null; delete m.at; }
    return new Skin(this, m, marks);
  },
  // the same pose the other way round: left and right swapped, the spine's roll and turn the other way
  mirror(P) {
    const out = {};
    for (const k in P) {
      const v = P[k];
      if (!Array.isArray(v)) { out[k] = v; continue; }
      const o = k.endsWith("R") ? k.slice(0, -1) + "L" : k.endsWith("L") ? k.slice(0, -1) + "R" : k;
      const i = this.index[k], spine = i == null || this.joints[i][1] < 0 || this.joints[i][5] === "spine";
      out[o] = spine && o === k ? [v[0], v[1] ? -v[1] : 0, v[2] ? -v[2] : 0] : v.slice();
    }
    return out;
  }
};
// A pose between two, t of the way from A to B (0: A, 1: B), into out (made the first time, then kept and used again:
// nothing new each frame). A joint only one of them names is mixed with none (as built), and one that out had before
// and neither names now goes back to none. Numbers (y, lean) mix the same way.
Rig.mix = function (A, B, t, out) {
  out = out || {};
  for (const k in out) if (!(k in A) && !(k in B)) { const o = out[k]; if (typeof o === "number") out[k] = 0; else if (o && o.length === 3) o[0] = o[1] = o[2] = 0; }
  for (const k in A) mixOne(out, k, A[k], B[k], t);
  for (const k in B) if (!(k in A)) mixOne(out, k, undefined, B[k], t);
  return out;
};
function mixOne(out, k, a, b, t) {
  if ((a && a.length === 3) || (b && b.length === 3)) {
    const o = out[k] && out[k].length === 3 ? out[k] : (out[k] = [0, 0, 0]);
    for (let i = 0; i < 3; i++) { const x = a ? a[i] : 0; o[i] = x + ((b ? b[i] : 0) - x) * t; }
  } else if (typeof a === "number" || typeof b === "number") { const x = a || 0; out[k] = x + ((b || 0) - x) * t; }
}
// A body bound to a rig (Rig.bind): each vertex's joint, its place and its facing in that joint's frame
function Skin(rig, m, marks) {
  const n = m.n; this.rig = rig; this.mesh = m; this.n = n;
  this.joint = new Int8Array(n); this.p = new Float32Array(n * 3); this.q = new Int8Array(n * 3);
  for (let v = 0, k = 0, j = -1; v < n; v++) {
    while (k < marks.length && marks[k] <= v) { j = marks[k + 1]; k += 2; }
    this.joint[v] = j; this.p[v * 3] = m.f[v * 5]; this.p[v * 3 + 1] = m.f[v * 5 + 1]; this.p[v * 3 + 2] = m.f[v * 5 + 2];
    this.q[v * 3] = m.i8[v * 20 + 12]; this.q[v * 3 + 1] = m.i8[v * 20 + 13]; this.q[v * 3 + 2] = m.i8[v * 20 + 14];
  }
}
Skin.prototype.pose = function () {
  const W = this.rig.W, n = this.n, f = this.mesh.f, i8 = this.mesh.i8, p = this.p, q = this.q, J = this.joint;
  for (let v = 0; v < n; v++) {
    const j = J[v]; if (j < 0) continue;
    const w = W[j], x = p[v * 3], y = p[v * 3 + 1], z = p[v * 3 + 2], o = v * 5;
    f[o] = w[0] * x + w[3] * y + w[6] * z + w[9]; f[o + 1] = w[1] * x + w[4] * y + w[7] * z + w[10]; f[o + 2] = w[2] * x + w[5] * y + w[8] * z + w[11];
    const a = q[v * 3], b = q[v * 3 + 1], c = q[v * 3 + 2], s = 1 / (Math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]) || 1), e = v * 20;
    const nx = Math.round((w[0] * a + w[3] * b + w[6] * c) * s), ny = Math.round((w[1] * a + w[4] * b + w[7] * c) * s), nz = Math.round((w[2] * a + w[5] * b + w[8] * c) * s);
    i8[e + 12] = nx > 127 ? 127 : nx < -127 ? -127 : nx; i8[e + 13] = ny > 127 ? 127 : ny < -127 ? -127 : ny; i8[e + 14] = nz > 127 ? 127 : nz < -127 ? -127 : nz;   // (a byte: 128 would wrap round)
  }
  return this.mesh;
};
// A body in motion, without a jump in it. to(T, fam, now, ease) is the pose to show now: T as it is, or on its way there
// from whatever showed before, when what it does (fam, a word) has just changed; ease: how long that takes, seconds.
// clip(keys, poses, p) is a timed movement: keys [[when (0 to 1), the pose's name, how it's come to]…], p how far through;
// how: 0 (or left out) evenly eased, 1 thrown (fast, then slowing: a blow), 2 gathered (slow, then fast)
function Moves() { this.fam = ""; this.t0 = -1; this.ease = 0.12; this.P = {}; this.from = {}; this.shown = {}; this.mix = {}; }
Moves.prototype = {
  to(T, fam, now, ease) {
    if (fam !== this.fam) { if (this.fam) { Rig.mix(this.shown, this.shown, 0, this.from); this.t0 = now; } this.fam = fam; this.ease = ease || 0.12; }
    const e = this.t0 < 0 ? 1 : Math.max(0, Math.min(1, (now - this.t0) / this.ease)), P = e < 1 ? Rig.mix(this.from, T, e * e * (3 - 2 * e), this.mix) : T;
    Rig.mix(P, P, 0, this.shown); return P;
  },
  clip(keys, poses, p) {
    let i = 0; while (i < keys.length - 2 && p >= keys[i + 1][0]) i++;
    const a = keys[i], b = keys[i + 1] || a, q = b === a ? 0 : Math.max(0, Math.min(1, (p - a[0]) / (b[0] - a[0] || 1))), h = b[2];
    return Rig.mix(poses[a[1]], poses[b[1]], h === 1 ? 1 - (1 - q) * (1 - q) * (1 - q) : h === 2 ? q * q : q * q * (3 - 2 * q), this.P);
  },
  reset() { this.fam = ""; this.t0 = -1; }
};
// the clips in a set of poses, by name: walk0 … walk3 is "walk", in that order; a pose with no number is a clip of one
Rig.clips = function (poses) {
  const out = {};
  for (const name of Object.keys(poses)) { const m = /^(.*?)(\d+)$/.exec(name), c = m ? m[1] : name; (out[c] || (out[c] = [])).push(name); }
  for (const c in out) out[c].sort((a, b) => (+(/\d+$/.exec(a) || [0])[0]) - (+(/\d+$/.exec(b) || [0])[0]));
  return out;
};

// ---------------------------------------------------------------- models made elsewhere: shapes with joins, shade and movement
// What tools/low3d-models.py packs (made in Blender, or any glTF in flat colours), unpacked once and put into meshes like
// anything built in code. Two kinds of data: the first is points, triangles and a colour each, lit flat. The second also
// has a shade a point (what lies in a hollow is darker: worked out when it was made, so it costs nothing to draw), an
// angle (k, degrees: where two faces meet more gently than that they shade as one round surface, sharper stays an
// edge), and shapes: the same points stood otherwise (a stride, a blow), by name.
//   into(m, { shape, tint, fine })  one shape into m, through its transform as it stands (m.at). tint(colour, glow) →
//                                   colour. fine: four triangles for each, the round parts truly rounder (a stronger
//                                   machine's look, from the same data; edges stay where they were and nothing gaps)
//   moving({ tint, fine })          a body that goes from shape to shape: .mesh (upload it as a mesh that changes) and
//                                   .show(a, b, k), k of the way from shape a to shape b, in place, nothing made new
//                                   (and four more numbers to ease out of the movement before it: see show)
// A machine that would rather not move points each frame uploads a mesh a shape and draws the one for the moment.
function Model(def) {
  const s = atob(def.d), b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i);
  const dv = new DataView(b.buffer), nv = dv.getUint16(0, true), nt = dv.getUint16(2, true), bx = def.box, two = def.v === 2, wide = two ? 65535 : 255;
  const P = new Float32Array(nv * 3), T = new Uint16Array(nt * 3), C = new Uint8Array(nt); let o = 4;
  for (let i = 0; i < nv * 3; i++, o += two ? 2 : 1) P[i] = bx[i % 3] + (two ? dv.getUint16(o, true) : b[o]) / wide * bx[3 + i % 3];
  this.S = two ? b.slice(o, o += nv) : null;
  const small = two && nv <= 256;
  for (let t = 0; t < nt; t++) { for (let k = 0; k < 3; k++, o += small ? 1 : 2) T[t * 3 + k] = small ? b[o] : dv.getUint16(o, true); C[t] = b[o++]; }
  this.P = P; this.T = T; this.C = C; this.cols = def.c.map(c => [(c[0] << 16) | (c[1] << 8) | c[2], c[3]]); this.k = two ? def.k || 0 : 0;
  this.x0 = bx[0]; this.y0 = bx[1]; this.z0 = bx[2]; this.w = bx[3]; this.h = bx[4]; this.d = bx[5];
  this.names = two && def.s || ["idle0"]; this.shapes = { [this.names[0]]: P };
  for (let n = 1; n < this.names.length; n++) { const sc = dv.getFloat32(o, true) / 127, Q = this.shapes[this.names[n]] = new Float32Array(nv * 3); o += 4; for (let i = 0; i < nv * 3; i++) Q[i] = P[i] + dv.getInt8(o++) * sc; }
  // (its corners' places on a picture, when it was packed with them: each point's, then a bit a corner: set where the picture has a
  // seam and this corner has a place of its own, which follow. Points aren't split there: the light runs on over a seam)
  this.uv = null; if (def.uv === 1) {
    const U = this.uv = new Uint16Array(nt * 6), at = o, bits = at + nv * 4; let own = bits + (nt * 3 + 7 >> 3);
    for (let i = 0; i < nt * 3; i++) { let q = at + T[i] * 4; if (b[bits + (i >> 3)] >> (i & 7) & 1) { q = own; own += 4; } U[i * 2] = dv.getUint16(q, true); U[i * 2 + 1] = dv.getUint16(q + 2, true); }
  }
  this.tops = [null, null]; this.sets = {};
}
const FOURS = [0, 3, 5, 3, 1, 4, 5, 4, 2, 3, 4, 5];   // (one triangle's four, as top(true) lays them: its corners are 0 1 2, their middles 3 4 5)
Model.prototype = {
  has(shape) { return shape in this.shapes; },
  // How its corners share points, from the first shape: round a point, faces that meet more gently than k are one
  // surface, with one facing. ix: each corner's shared point; pv: the model's point each is; fine: and the middles of
  // the edges (ma, mb: between which two; mc: 1 where the surface goes on over the edge, so the middle may bulge)
  top(fine) {
    const at = fine ? 1 : 0; if (this.tops[at]) return this.tops[at];
    const T = this.T, n = T.length, nt = n / 3, F = facesOf(this.P, T), cos = Math.cos(this.k * Math.PI / 180), up = new Int32Array(n), root = i => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; }, seen = new Map();
    for (let i = 0; i < n; i++) up[i] = i;
    for (let t = 0; t < nt; t++) for (let k = 0; k < 3; k++) {
      const ca = t * 3 + k, cb = t * 3 + (k + 1) % 3, a = T[ca], b = T[cb], key = Math.min(a, b) * 65536 + Math.max(a, b), e = seen.get(key), one = a < b ? [ca, cb, t] : [cb, ca, t];
      if (!e) { seen.set(key, [one]); continue; }
      for (const q of e) { const u = q[2] * 3, v = t * 3; if (F[u] * F[v] + F[u + 1] * F[v + 1] + F[u + 2] * F[v + 2] >= cos) { up[root(q[0])] = root(one[0]); up[root(q[1])] = root(one[1]); } }
      e.push(one);
    }
    const num = new Map(), pv = [], ix = new (n > 65535 ? Uint32Array : Uint16Array)(n); for (let i = 0; i < n; i++) { const r = root(i); let u = num.get(r); if (u == null) { num.set(r, u = pv.length); pv.push(T[i]); } ix[i] = u; }
    const plain = this.tops[0] || (this.tops[0] = { ix, pv, col: this.C, ma: [], mb: [], mc: [], nu: pv.length }); if (!fine) return plain;
    // (an edge the surface goes on over is the same two shared points from both sides; a sharp one isn't, and its middle stays on the line, so both sides still meet)
    const uses = new Map(), ma = [], mb = [], mc = [], mid = new Map(), ix2 = new (n * 4 > 65535 ? Uint32Array : Uint16Array)(n * 4), col = new Uint8Array(nt * 4), id = (a, b) => Math.min(a, b) * 4194304 + Math.max(a, b);   // (a body of many thousands of triangles has more shared points than 16 bits count)
    for (let t = 0; t < nt; t++) for (let k = 0; k < 3; k++) { const e = id(ix[t * 3 + k], ix[t * 3 + (k + 1) % 3]); uses.set(e, (uses.get(e) || 0) + 1); }
    const half = (a, b) => { const e = id(a, b); let m = mid.get(e); if (m == null) { mid.set(e, m = pv.length + ma.length); ma.push(a); mb.push(b); mc.push(uses.get(e) === 2 ? 1 : 0); } return m; };
    for (let t = 0; t < nt; t++) { const a = ix[t * 3], b = ix[t * 3 + 1], c = ix[t * 3 + 2], d = half(a, b), e = half(b, c), f = half(c, a); ix2.set([a, d, f, d, b, e, f, e, c, d, e, f], t * 12); col.fill(this.C[t], t * 4, t * 4 + 4); }
    return (this.tops[1] = { ix: ix2, pv, col, ma, mb, mc, nu: pv.length + ma.length });
  },
  // its corners' places on a picture (u, v: 0 to 65535, v down from the first row), in the order top() has them; null without any.
  // fine: a middle's is halfway along its own triangle's edge, so the two sides of a seam keep their own
  coords(fine) {
    const U = this.uv; if (!U || !fine) return U; const out = new Uint16Array(U.length * 4), p = new Uint16Array(12); let o = 0;
    for (let i = 0; i < U.length; i += 6) {
      for (let k = 0; k < 3; k++) for (let j = 0; j < 2; j++) { p[k * 2 + j] = U[i + k * 2 + j]; p[6 + k * 2 + j] = U[i + k * 2 + j] + U[i + (k + 1) % 3 * 2 + j] >> 1; }
      for (const k of FOURS) { out[o++] = p[k * 2]; out[o++] = p[k * 2 + 1]; }
    }
    return out;
  },
  // one shape's shared points: where (p) and which way they face (q). Kept once worked out
  set(shape, fine) {
    if (!(shape in this.shapes)) shape = this.names[0];
    const key = shape + (fine ? "+" : ""); let g = this.sets[key]; if (g) return g;
    const top = this.top(fine), P = this.shapes[shape], T = this.T, ix = this.top(false).ix, F = facesOf(P, T, true), nb = top.pv.length, p = new Float32Array(top.nu * 3), q = new Float32Array(top.nu * 3);
    for (let i = 0; i < nb; i++) for (let k = 0; k < 3; k++) p[i * 3 + k] = P[top.pv[i] * 3 + k];
    for (let i = 0; i < ix.length; i++) { const u = ix[i] * 3, t = (i / 3 | 0) * 3; q[u] += F[t]; q[u + 1] += F[t + 1]; q[u + 2] += F[t + 2]; }   // (a bigger face counts for more)
    const unit = u => { const l = Math.sqrt(q[u] * q[u] + q[u + 1] * q[u + 1] + q[u + 2] * q[u + 2]) || 1; q[u] /= l; q[u + 1] /= l; q[u + 2] /= l; };
    for (let i = 0; i < nb; i++) unit(i * 3);
    for (let i = 0; i < top.ma.length; i++) {
      const a = top.ma[i] * 3, b = top.mb[i] * 3, u = (nb + i) * 3; let da = 0, db = 0;
      for (let k = 0; k < 3; k++) { const h = (p[b + k] - p[a + k]) / 2; da += h * q[a + k]; db -= h * q[b + k]; }   // (how far the middle stands off each end's plane)
      for (let k = 0; k < 3; k++) { p[u + k] = (p[a + k] + p[b + k]) / 2 - (top.mc[i] ? 0.375 * (da * q[a + k] + db * q[b + k]) : 0); q[u + k] = q[a + k] + q[b + k]; }
      unit(u);
    }
    return (this.sets[key] = { p, q });
  },
  into(m, o) {
    o = o || {}; const g0 = m.glow, tint = o.tint, shape = o.shape && o.shape in this.shapes ? o.shape : this.names[0];
    if (!this.k) {                                    // (lit flat: triangle by triangle, as things built in code are)
      const P = this.shapes[shape], T = this.T;
      for (let t = 0, n = T.length / 3; t < n; t++) { const a = T[t * 3] * 3, b = T[t * 3 + 1] * 3, c = T[t * 3 + 2] * 3, cc = this.cols[this.C[t]]; m.glow = cc[1]; m.tri(P[a], P[a + 1], P[a + 2], P[b], P[b + 1], P[b + 2], P[c], P[c + 1], P[c + 2], tint ? tint(cc[0], cc[1]) : cc[0]); }
      m.glow = g0; return m;
    }
    const top = this.top(o.fine), g = this.set(shape, o.fine), t = m.t, ix = top.ix, col = this.cols.map(c => tint ? tint(c[0], c[1]) : c[0]);
    const n0 = t[4] * t[8] - t[5] * t[7], n1 = t[5] * t[6] - t[3] * t[8], n2 = t[3] * t[7] - t[4] * t[6], n3 = t[7] * t[2] - t[8] * t[1], n4 = t[8] * t[0] - t[6] * t[2], n5 = t[6] * t[1] - t[7] * t[0], n6 = t[1] * t[5] - t[2] * t[4], n7 = t[2] * t[3] - t[0] * t[5], n8 = t[0] * t[4] - t[1] * t[3];   // (facings go through the cofactors, so an uneven size keeps them true)
    m.room(ix.length);
    for (let i = 0; i < ix.length; i++) {
      const u = ix[i] * 3, x = g.p[u], y = g.p[u + 1], z = g.p[u + 2], a = g.q[u], b = g.q[u + 1], c = g.q[u + 2], ci = top.col[i / 3 | 0], cc = col[ci], k = this.cols[ci][1] ? 1 : this.shadeOf(top, ix[i]);
      const nx = n0 * a + n3 * b + n6 * c, ny = n1 * a + n4 * b + n7 * c, nz = n2 * a + n5 * b + n8 * c, l = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1;
      m.put(t[0] * x + t[3] * y + t[6] * z + t[9], t[1] * x + t[4] * y + t[7] * z + t[10], t[2] * x + t[5] * y + t[8] * z + t[11], nx / l, ny / l, nz / l,
        Math.min(255, (cc >> 16 & 255) * k) | 0, Math.min(255, (cc >> 8 & 255) * k) | 0, Math.min(255, (cc & 255) * k) | 0, m.alpha, this.cols[ci][1] || g0);
    }
    return m;
  },
  shadeOf(top, u) { const S = this.S, nb = top.pv.length; if (!S) return 1; return u < nb ? S[top.pv[u]] / 200 : (S[top.pv[top.ma[u - nb]]] + S[top.pv[top.mb[u - nb]]]) / 400; },   // (200: as painted)
  moving(o) { return new Moving(this, o || {}); }
};
function facesOf(P, T, whole) {                      // each triangle's facing, unit length (whole: as long as twice its area)
  const F = new Float32Array(T.length);
  for (let i = 0; i < T.length; i += 3) {
    const a = T[i] * 3, b = T[i + 1] * 3, c = T[i + 2] * 3, ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
    const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx, l = whole ? 1 : Math.sqrt(x * x + y * y + z * z) || 1; F[i] = x / l; F[i + 1] = y / l; F[i + 2] = z / l;
  }
  return F;
}
function Moving(model, o) {
  this.model = model; this.fine = !!o.fine; const m = this.mesh = new Mesh(model.top(this.fine).ix.length); model.into(m, { tint: o.tint, fine: this.fine });
  this.ix = model.top(this.fine).ix; this.W = new Float32Array(model.top(this.fine).nu * 3); this.N = new Int8Array(this.W.length);
}
// (c, d, j and e: what showed before, j of the way from c to d, and how much of it is left, 1 to 0: a change of movement eased)
const MOVE4 = [null, null, null, null], MOVEK = new Float32Array(4);
Moving.prototype.show = function (a, b, k, c, d, j, e) {
  const W = this.W, N = this.N, ix = this.ix, f = this.mesh.f, i8 = this.mesh.i8, M_ = this.model, n = W.length; let used = 0; k = k || 0; e = c ? e || 0 : 0;
  const w0 = (1 - k) * (1 - e), w1 = k * (1 - e), w2 = e ? (1 - j) * e : 0, w3 = e ? j * e : 0;
  if (w0 > 0.001) { MOVE4[used] = M_.set(a, this.fine); MOVEK[used++] = w0; } if (w1 > 0.001) { MOVE4[used] = M_.set(b, this.fine); MOVEK[used++] = w1; }
  if (w2 > 0.001) { MOVE4[used] = M_.set(c, this.fine); MOVEK[used++] = w2; } if (w3 > 0.001) { MOVE4[used] = M_.set(d, this.fine); MOVEK[used++] = w3; }
  for (let i = 0; i < n; i += 3) {
    let px = 0, py = 0, pz = 0, x = 0, y = 0, z = 0;
    for (let s = 0; s < used; s++) { const p = MOVE4[s].p, q = MOVE4[s].q, v = MOVEK[s]; px += p[i] * v; py += p[i + 1] * v; pz += p[i + 2] * v; x += q[i] * v; y += q[i + 1] * v; z += q[i + 2] * v; }
    const l = 127 / (Math.sqrt(x * x + y * y + z * z) || 1); W[i] = px; W[i + 1] = py; W[i + 2] = pz; N[i] = x * l; N[i + 1] = y * l; N[i + 2] = z * l;
  }
  for (let i = 0, n = ix.length; i < n; i++) { const u = ix[i] * 3, o = i * 5, e = i * 20 + 12; f[o] = W[u]; f[o + 1] = W[u + 1]; f[o + 2] = W[u + 2]; i8[e] = N[u]; i8[e + 1] = N[u + 1]; i8[e + 2] = N[u + 2]; }
  return this.mesh;
};

// ---------------------------------------------------------------- a kit of low-poly things, put into a mesh where it's
// placed (m.at() first, or the x y z given): trees, rocks, buildings, buoys, a soft round shadow
const Kit = {
  palm(m, x, y, z, s, trunk, leaf) {
    m.at(x, y, z, m.rnd() * TAU, s);
    m.stack([[0.35, 0], [0.25, 5]], 5, trunk, null);
    for (let k = 0; k < 6; k++) { const b = k / 6 * TAU; m.both(0, 5, 0, Math.cos(b) * 3.2, 4.0, Math.sin(b) * 3.2, Math.cos(b + 0.4) * 2.4, 4.6, Math.sin(b + 0.4) * 2.4, leaf); }
  },
  pine(m, x, y, z, s, trunk, leaf) {
    m.at(x, y, z, m.rnd() * TAU, s);
    m.stack([[0.3, 0], [0.25, 1.5]], 5, trunk, null);
    m.stack([[2.2, 1.4], [0, 4.6]], 7, leaf); m.stack([[1.6, 3.4], [0, 6.4]], 7, shadeK(leaf, 1.1));
  },
  // A tree grown by rules: a trunk that leans and narrows out of its roots, boughs off it, and a crown made of parts
  // (clumps of leaves, tiers of boughs, caps), each darker underneath and lighter on top, so under a flat light it
  // still reads as round. The same seed grows the same tree. Leaves go into m; what's its own light (fruit) into glow
  // (may be null). o: { seed, detail (0: a trunk and a crown in one piece, the fewest triangles; 1; 2: more boughs
  // and clumps), crown ("round": clumps round the top of the trunk; "tiers": a fir's skirts; "tall": clumps up the
  // trunk; "caps": flat clumps at the ends of crooked boughs; "bare": boughs alone), h (where the crown starts), r
  // (the trunk at its foot), cr (the crown's radius), ch (its height), lean (how far its top stands off its foot),
  // trunk, marks (a second bark colour in bands: a birch), leaf (one colour, or [under, middle, top]), hang (strands
  // under each clump, their colour), fruit: { col, n, size, gem } }. Sizes are metres, times s.
  // Returns its crown as Kit.cast wants it thrown: [radius, from, narrowing to (of the radius), at, tip].
  tree(m, glow, x, y, z, yaw, s, o) {
    o = o || {}; yaw = yaw || 0; s = s == null ? 1 : s;
    const det = o.detail == null ? 1 : o.detail, rnd = U.rand((o.seed || 1) * 7919 + 13), kind = o.crown || "round";
    const h = o.h == null ? 2.6 : o.h, r = o.r == null ? 0.26 : o.r, cr = o.cr == null ? 1.6 : o.cr, ch = o.ch == null ? 2.8 : o.ch, top = h + ch;
    const bark = o.trunk == null ? 0x4a3426 : o.trunk, l1 = o.leaf == null ? 0x3a6a3a : o.leaf, lf = Array.isArray(l1) ? l1 : [U.shade(l1, 0.7), l1, U.shade(l1, 1.2)];
    const lean = o.lean || 0, la = rnd() * TAU, lx = Math.cos(la) * lean, lz = Math.sin(la) * lean, jit0 = m.jit;
    const at = (yy, out) => { const t = yy / top; out[0] = lx * t * t; out[1] = yy; out[2] = lz * t * t; return out; };   // the trunk's middle at a height
    const clumps = [];
    m.at(x, y, z, yaw, s);
    // a tube through points P ([x, y, z] each), R its radius at each, n sides; star: every other corner of its first
    // ring that much further out (roots); closed to a point where a radius is 0
    const tube = (P, R, n, col, star) => {
      let prev = null;
      for (let k = 0; k < P.length; k++) {
        const a = P[Math.max(0, k - 1)], b = P[Math.min(P.length - 1, k + 1)], c = P[k];
        let dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2]; const dl = Math.hypot(dx, dy, dz) || 1; dx /= dl; dy /= dl; dz /= dl;
        let ux = dy, uy = -dx, uz = 0; if (Math.abs(dy) > 0.9) { ux = 1 - dx * dx; uy = -dx * dy; uz = -dx * dz; }   // (across it: level for a bough, toward +x for what stands)
        const ul = Math.hypot(ux, uy, uz) || 1; ux /= ul; uy /= ul; uz /= ul;
        const vx = dy * uz - dz * uy, vy = dz * ux - dx * uz, vz = dx * uy - dy * ux, ring = [];
        for (let i = 0; i < n; i++) { const g = i / n * TAU, rr = R[k] * (star && k === 0 && (i & 1) ? 1 + star : 1), cs = Math.cos(g) * rr, sn = Math.sin(g) * rr; ring.push([c[0] + ux * cs + vx * sn, c[1] + uy * cs + vy * sn, c[2] + uz * cs + vz * sn]); }
        if (prev) {
          const q = P[k - 1], ox = (q[0] + c[0]) / 2, oy = (q[1] + c[1]) / 2, oz = (q[2] + c[2]) / 2;
          for (let i = 0; i < n; i++) { const j = (i + 1) % n, A = prev[i], B = prev[j], C = ring[j], D = ring[i];
            if (R[k] === 0) m.tri(A[0], A[1], A[2], B[0], B[1], B[2], c[0], c[1], c[2], col, ox, oy, oz);
            else m.quad(A[0], A[1], A[2], B[0], B[1], B[2], C[0], C[1], C[2], D[0], D[1], D[2], col, ox, oy, oz); }
        }
        prev = ring;
      }
    };
    // a clump of leaves round c: rx wide, ry tall, n sides; k: how bright (the low ones darker). Dark under, a band of
    // facets, lighter to its top; its corners uneven
    const puff = (c, rx, ry, n, k) => {
      const A = [], B = [], a0 = rnd() * TAU, yb = c[1] - ry * 0.42, ya = c[1] - ry * 0.16, ym = c[1] + ry * 0.3, yt = c[1] + ry * 0.62;
      for (let i = 0; i < n; i++) {
        const g = a0 + i / n * TAU, ra = rx * (0.86 + rnd() * 0.28), rb = rx * 0.62 * (0.85 + rnd() * 0.3), g2 = g + TAU / n / 2;
        A.push([c[0] + Math.cos(g) * ra, ya + (rnd() - 0.5) * ry * 0.16, c[2] + Math.sin(g) * ra]); B.push([c[0] + Math.cos(g2) * rb, ym + (rnd() - 0.5) * ry * 0.14, c[2] + Math.sin(g2) * rb]);
      }
      const tx = c[0] + (rnd() - 0.5) * rx * 0.3, tz = c[2] + (rnd() - 0.5) * rx * 0.3, under = U.shade(lf[0], k * 0.86), lo = U.shade(lf[0], k), mid = U.shade(lf[1], k), hi = U.shade(lf[2], k), cap = U.shade(lf[2], k * 1.08);
      for (let i = 0; i < n; i++) { const j = (i + 1) % n, a = A[i], b = A[j], p = B[i], q = B[j];
        m.tri(a[0], a[1], a[2], b[0], b[1], b[2], c[0], yb, c[2], under, c[0], c[1], c[2]);
        m.tri(a[0], a[1], a[2], b[0], b[1], b[2], p[0], p[1], p[2], i & 1 ? lo : mid, c[0], c[1], c[2]);
        m.tri(p[0], p[1], p[2], b[0], b[1], b[2], q[0], q[1], q[2], mid, c[0], c[1], c[2]);
        m.tri(p[0], p[1], p[2], q[0], q[1], q[2], tx, yt, tz, i & 1 ? hi : cap, c[0], c[1], c[2]); }
      clumps.push([c[0], c[1], c[2], rx, ry]);
    };
    const C = [0, 0, 0], D = [0, 0, 0], sides = det > 1 ? 8 : det ? 6 : 5;
    // the trunk: out of its roots, up into the crown
    const tt = kind === "tiers" ? top - ch * 0.12 : kind === "bare" ? top * 0.82 : h + ch * (kind === "tall" ? 0.8 : 0.3), P = [], R = [];
    if (det) { P.push([0, -0.25, 0]); R.push(r * 1.25); P.push(at(0.34, [0, 0, 0])); R.push(r); } else { P.push([0, -0.2, 0]); R.push(r); }
    const segs = det > 1 ? 4 : det ? 3 : 1;
    for (let k = 1; k <= segs; k++) { const yy = 0.34 + (tt - 0.34) * k / segs; P.push(at(yy, [0, 0, 0])); R.push(k === segs ? (kind === "bare" || kind === "tiers" ? 0 : r * 0.34) : r * (1 - 0.5 * k / segs)); }
    m.jit = 0.07; tube(P, R, sides, bark, det ? 0.55 : 0);
    if (o.marks != null) for (let k = 0, n = 2 + det; k < n; k++) { const yy = h * (0.25 + 0.6 * k / n) + rnd() * 0.2, w = r * (2.05 - yy / top); at(yy, C); m.box(C[0], yy, C[2], w, 0.07 + rnd() * 0.05, w, o.marks); }
    // a bough from the trunk at a height out to a point; thick: its radius where it leaves
    const bough = (y0, e, thick) => { at(y0, C); tube([[C[0], C[1], C[2]], [(C[0] + e[0]) / 2, (C[1] + e[1]) / 2 + 0.12, (C[2] + e[2]) / 2], e], [thick, thick * 0.7, thick * 0.3], det > 1 ? 4 : 3, U.shade(bark, 0.9)); };
    m.jit = 0.05;
    if (kind === "tiers") {                              // a fir: skirts of boughs, each over the one below
      const T = det > 1 ? 5 : det ? 4 : 2, n = det > 1 ? 9 : det ? 7 : 6, span = top - h;
      for (let k = 0; k < T; k++) {
        const y0 = h + span * 0.84 * k / T, rk = cr * (1 - 0.74 * k / T), ya = k === T - 1 ? top : y0 + span / T * 1.75, kb = 0.84 + 0.26 * k / Math.max(1, T - 1), a0 = rnd() * TAU, ring = [];
        at(y0, C); at(ya, D);
        for (let i = 0; i < n; i++) { const g = a0 + i / n * TAU, rr = rk * (det && (i & 1) ? 0.74 : 1) * (0.92 + rnd() * 0.16); ring.push([C[0] + Math.cos(g) * rr, y0 - rr * (det ? 0.16 : 0.05) + (rnd() - 0.5) * 0.1, C[2] + Math.sin(g) * rr]); }
        for (let i = 0; i < n; i++) { const j = (i + 1) % n, a = ring[i], b = ring[j];
          m.tri(a[0], a[1], a[2], b[0], b[1], b[2], D[0], D[1], D[2], U.shade(i & 1 ? lf[1] : lf[2], kb), C[0], y0 + 0.2, C[2]);
          if (det) m.tri(a[0], a[1], a[2], b[0], b[1], b[2], C[0], y0 + rk * 0.22, C[2], U.shade(lf[0], kb * 0.8), D[0], D[1], D[2]); }
        clumps.push([C[0], y0 + span / T * 0.4, C[2], rk, span / T]);
      }
    } else if (kind === "bare") {                        // boughs alone, forked at the higher details
      for (let k = 0, n = 3 + det; k < n; k++) { const g = rnd() * TAU, y0 = h * 0.7 + (top * 0.8 - h * 0.7) * k / n, d = cr * (0.55 + rnd() * 0.45), e = [Math.cos(g) * d + lx * 0.6, y0 + ch * (0.25 + rnd() * 0.3), Math.sin(g) * d + lz * 0.6];
        bough(y0, e, r * 0.42);
        if (det > 1) tube([[e[0] * 0.6, (y0 + e[1]) / 2 + 0.1, e[2] * 0.6], [e[0] * 0.75 + Math.sin(g) * 0.5, e[1] + 0.35, e[2] * 0.75 - Math.cos(g) * 0.5]], [r * 0.2, r * 0.07], 3, U.shade(bark, 0.9)); }
    } else if (!det) {                                   // one clump for a crown
      at(h + ch * 0.42, C); puff([C[0], C[1], C[2]], cr * 0.96, ch * 0.98, 7, 1);
    } else if (kind === "tall") {                        // clumps up the trunk, smaller as they go
      const n = det > 1 ? 7 : 5;
      for (let k = 0; k < n; k++) { const t = k / (n - 1), yy = h + ch * (0.12 + 0.72 * t), g = k * 2.4 + la, d = k === n - 1 ? 0 : cr * 0.42 * (1 - t * 0.6), rx = cr * (0.62 - 0.3 * t);
        at(yy, C); const e = [C[0] + Math.cos(g) * d, yy, C[2] + Math.sin(g) * d];
        if (d && det > 1) bough(yy - 0.5, [e[0], e[1] - 0.1, e[2]], r * 0.3);
        puff(e, rx, ch / n * 2.1, det > 1 ? 6 : 5, 0.86 + 0.24 * t); }
    } else if (kind === "caps") {                        // flat clumps at the ends of boughs, at their own heights
      const n = det > 1 ? 4 : 3;
      for (let k = 0; k < n; k++) { const g = k * TAU / n + la + rnd() * 0.5, d = k === n - 1 ? cr * 0.1 : cr * (0.42 + rnd() * 0.18), yy = h + ch * (0.2 + 0.62 * k / (n - 1));
        at(yy, C); const e = [C[0] + Math.cos(g) * d, yy, C[2] + Math.sin(g) * d], rx = cr * (0.56 - 0.06 * k);
        bough(Math.max(0.6, yy - 0.9), [e[0], e[1] - 0.15, e[2]], r * 0.5); puff(e, rx, rx * 0.95, det > 1 ? 7 : 6, 0.88 + 0.2 * k / (n - 1)); }
    } else {                                             // round: a ring of clumps under one at the top
      const n = det > 1 ? 6 : 4, a0 = rnd() * TAU;
      for (let k = 0; k < n; k++) { const g = a0 + k / n * TAU + (rnd() - 0.5) * 0.4, d = cr * (0.46 + rnd() * 0.1), yy = h + ch * (0.24 + rnd() * 0.14);
        at(yy, C); const e = [C[0] + Math.cos(g) * d, yy, C[2] + Math.sin(g) * d];
        bough(h * (0.72 + rnd() * 0.2), [e[0] * 0.8 + C[0] * 0.2, e[1] - 0.2, e[2] * 0.8 + C[2] * 0.2], r * 0.45);
        puff(e, cr * (0.5 + rnd() * 0.08), ch * 0.5, det > 1 ? 7 : 6, 0.84 + rnd() * 0.1); }
      if (det > 1) for (let k = 0; k < 3; k++) { const g = a0 + (k + 0.5) / 3 * TAU, d = cr * 0.3, yy = h + ch * 0.56; at(yy, C); puff([C[0] + Math.cos(g) * d, yy, C[2] + Math.sin(g) * d], cr * 0.44, ch * 0.42, 6, 1); }
      at(h + ch * (det > 1 ? 0.76 : 0.66), C); puff([C[0], C[1], C[2]], cr * (det > 1 ? 0.5 : 0.62), ch * (det > 1 ? 0.44 : 0.6), det > 1 ? 7 : 6, 1.08);
    }
    m.jit = jit0;
    if (o.hang != null && det) for (const c of clumps) for (let q = 0, n = det > 1 ? 4 : 3; q < n; q++) { const g = q * TAU / n + c[0] * 3, len = 0.35 + rnd() * 0.4; m.box(c[0] + Math.cos(g) * c[3] * 0.7, c[1] - c[4] * 0.2 - len, c[2] + Math.sin(g) * c[3] * 0.7, 0.06, len, 0.06, o.hang); }
    if (glow && o.fruit && clumps.length) {              // its own light, on the outside of the clumps
      const f = o.fruit, cy = Math.cos(yaw), sy = Math.sin(yaw), sz = f.size || 0.2;
      for (let k = 0, n = f.n == null ? 5 : f.n; k < n; k++) { const c = clumps[k % clumps.length], g = k * 2.4 + la, px = c[0] + Math.cos(g) * c[3] * 0.92, py = c[1] + (rnd() - 0.35) * c[4] * 0.3, pz = c[2] + Math.sin(g) * c[3] * 0.92;
        glow.at(x + (cy * px + sy * pz) * s, y + py * s, z + (-sy * px + cy * pz) * s, g, s);
        if (f.gem) glow.ico(sz, Array.isArray(f.col) ? f.col[k % f.col.length] : f.col); else glow.box(0, -sz / 2, 0, sz, sz, sz, Array.isArray(f.col) ? f.col[k % f.col.length] : f.col); }
    }
    return [cr, h, 0.55, h + ch * 0.6, top];
  },
  // trees to start from (Kit.tree's o): Object.assign({}, Kit.TREES.oak, { seed, detail, leaf… })
  TREES: {
    fir: { crown: "tiers", h: 1.5, r: 0.26, cr: 1.6, ch: 5.6, trunk: 0x4a3426, leaf: 0x2e5a3a },
    birch: { crown: "tall", h: 2.4, r: 0.17, cr: 1.3, ch: 3.4, lean: 0.35, trunk: 0xe0dccc, marks: 0x2a2a2e, leaf: 0x8fae46 },
    oak: { crown: "round", h: 2.3, r: 0.3, cr: 2.0, ch: 3.2, trunk: 0x5a3a2a, leaf: 0x4a8a3a },
    crooked: { crown: "caps", h: 1.9, r: 0.3, cr: 1.9, ch: 2.6, lean: 0.9, trunk: 0x2a2026, leaf: 0x4a2a5a },
    dead: { crown: "bare", h: 1.8, r: 0.26, cr: 1.6, ch: 2.4, lean: 0.3, trunk: 0x6a6258 }
  },
  // a rock or crag: radius r, height h, colors low to high (3), its top; uneven by the mesh's seed
  rock(m, x, z, r, h, cols, top, rough) {
    m.at(x, 0, z, m.rnd() * TAU);
    m.stack([[r, -1], [r * 0.9, h * 0.35], [r * 0.6, h * 0.75], [r * 0.25, h]], 7, cols, top, rough == null ? 0.18 : rough);
  },
  columns(m, x, z, r, h, cols, top, rnd) {           // basalt: hexagonal columns of different heights
    const n = 5 + ((rnd() * 5) | 0);
    for (let i = 0; i < n; i++) {
      const a = rnd() * TAU, d = rnd() * r * 0.7, cr = r * (0.22 + rnd() * 0.18), ch = h * (0.35 + rnd() * 0.65);
      m.at(x + Math.cos(a) * d, 0, z + Math.sin(a) * d, rnd());
      m.stack([[cr, -1], [cr, ch]], 6, cols[i % cols.length], top);
    }
  },
  hut(m, x, y, z, yaw, wall, roof, lamps, light) {
    m.at(x, y, z, yaw); m.box(0, 0, 0, 5, 3, 4, wall);
    m.quad(-2.8, 3, 2.2, 2.8, 3, 2.2, 2.8, 5, 0, -2.8, 5, 0, roof, 0, 0, 0); m.quad(2.8, 3, -2.2, -2.8, 3, -2.2, -2.8, 5, 0, 2.8, 5, 0, roof, 0, 0, 0);
    m.tri(2.5, 3, 2.0, 2.5, 3, -2.0, 2.5, 5, 0, shadeK(wall, 0.85), 0, 3, 0); m.tri(-2.5, 3, 2.0, -2.5, 3, -2.0, -2.5, 5, 0, shadeK(wall, 0.85), 0, 3, 0);
    if (lamps) { lamps.at(x, y, z, yaw); lamps.box(0.8, 1.2, 2.02, 1, 0.9, 0.05, light || 0xffd890); }
  },
  // A house with a timber frame, for a village seen from above and from the south: a stone foot, plastered walls with
  // their beams, a door with its step, shuttered windows that are lit (into `glow`), a roof of shingles in bands with
  // eaves and a ridge, gables with their boards, a chimney. Its back wall (north, -z) is left plain: that eye never
  // sees it. o: { seed, detail (0 the fewest triangles: no beams; 1; 2 with flower boxes and a lantern), doorAt (-1, 0,
  // 1), plaster, timber, stone, roof: [two shades], door, shutter, light, walls ("frame": plaster in a timber frame;
  // "logs": logs laid one on another, their ends crossing at the corners; "stone": courses of dressed stone, quoins at
  // the corners; "planks": boards standing side by side, bound with straps), stilts (how high it stands on posts over
  // wet ground, with a deck before the door and steps down) }. 5 by 4.2 m, its eaves at 3.1 and its ridge at 5.2, times
  // s. Returns where its chimney ends, in the world: [x, y, z] (for smoke).
  house(m, glow, x, y, z, yaw, s, o) {
    o = o || {};
    const hw = 2.5, hd = 2.1, y0 = 0.55, y1 = 3.1, yr = 5.2, det = o.detail == null ? 2 : o.detail, seed = o.seed || 0, e = 0.035, t = 0.17, zf = hd;
    const pl = o.plaster || 0xb8a88c, tb = o.timber || 0x3a2a20, st = o.stone || 0x6a6860, rf = o.roof || [0x6a332c, 0x582a26], dr = o.door || 0x5a3a26, sh = o.shutter || 0x2f5a52, li = o.light || 0xffc870;
    const da = o.doorAt == null ? seed % 3 - 1 : o.doorAt, dxp = da * 1.15, wins = da === 0 ? [-1.72, 1.72] : da < 0 ? [0.42, 1.74] : [-1.74, -0.42], dark = 0x1c1410;
    const walls = o.walls || "frame", lift = o.stilts || 0, hsh = k => Math.abs(Math.sin(k * 12.9898 + seed * 0.37) * 43758.5453) % 1;
    if (lift) {                                        // on posts: a deck before the door, steps down to the ground
      m.at(x, y, z, yaw, s); m.seed = 71 + seed;
      for (const px of [-hw + 0.25, 0, hw - 0.25]) for (const pz of [-hd + 0.25, hd - 0.25]) m.box(px, -0.6, pz, 0.26, lift + 0.6, 0.26, shadeK(tb, 0.9), tb);
      for (const px of [-hw + 0.3, hw - 0.3]) m.box(px, -0.6, hd + 1.05, 0.2, lift + 0.6, 0.2, shadeK(tb, 0.9), tb);
      m.box(0, lift - 0.14, 0.55, hw * 2 + 0.5, 0.14, hd * 2 + 1.1, shadeK(st, 0.92), st);
      const n = Math.max(2, Math.ceil(lift / 0.3)), z0 = hd + 1.1;
      for (let k = 0; k < n; k++) m.box(dxp, lift - (k + 1) * lift / n - 0.07, z0 + k * 0.3 + 0.15, 1.0, 0.08, 0.3, shadeK(st, k & 1 ? 0.95 : 1.05), shadeK(st, 1.12));
    }
    m.at(x, y + lift * s, z, yaw, s); m.seed = 77 + seed; if (glow) glow.at(x, y + lift * s, z, yaw, s);
    // a rectangle on the front wall (out: how far in front of it), one on a side wall, and a slanted beam on the front
    const F = (x0, ya, x1, yb, col, out) => m.quad(x0, ya, zf + out, x1, ya, zf + out, x1, yb, zf + out, x0, yb, zf + out, col, 0, 1.5, 0);
    const Sd = (sd, z0, ya, z1, yb, col, out) => m.quad(sd * (hw + out), ya, z0, sd * (hw + out), ya, z1, sd * (hw + out), yb, z1, sd * (hw + out), yb, z0, col, 0, 1.5, 0);
    const brace = (xa, ya, xb, yb) => m.quad(xa, ya, zf + e, xa + t, ya, zf + e, xb + t, yb, zf + e, xb, yb, zf + e, tb, 0, 1.5, 0);
    // the foot and the walls
    m.jit = 0.07; m.box(0, -0.6, 0, hw * 2 + 0.2, y0 + 0.6, hd * 2 + 0.2, st, shadeK(st, 1.12));
    if (det) for (let k = 0; k < 6; k++) { const xa = -hw + k * 0.84 + (k & 1) * 0.1; F(xa, k & 1 ? 0.02 : 0.1, xa + 0.62, k & 1 ? 0.3 : 0.48, shadeK(st, k % 3 ? 0.84 : 1.16), 0.1 + e); }
    m.jit = 0; F(-hw, y0, hw, y1, pl, 0); Sd(-1, -hd, y0, hd, y1, pl, 0); Sd(1, -hd, y0, hd, y1, pl, 0); m.quad(-hw, y0, -hd, hw, y0, -hd, hw, y1, -hd, -hw, y1, -hd, shadeK(pl, 0.9), 0, 1.5, 0);   // (four walls, and nothing under the roof to show through it)
    if (det && walls === "logs") {                       // logs, one on another, a little out from the wall; their ends cross at the corners
      const n = 8, hh = (y1 - y0) / n;
      for (let k = 0; k < n; k++) { const ya = y0 + k * hh, yb = ya + hh - 0.04, c = shadeK(tb, k & 1 ? 1.08 : 0.92);
        F(-hw - 0.14, ya, hw + 0.14, yb, c, e * 0.5); for (const sd of [-1, 1]) Sd(sd, -hd, ya, hd + 0.14, yb, c, e * 0.5);
        for (const sd of [-1, 1]) F(sd * (hw + 0.07) - 0.11, ya + 0.01, sd * (hw + 0.07) + 0.11, yb - 0.01, shadeK(tb, 1.3), 0.15); }   // (each log's end, at the front corners)
    } else if (det && walls === "stone") {               // courses of dressed stone, some proud of the rest; quoins at the corners
      for (let k = 0; k < 7; k++) { const ya = y0 + 0.04 + k * 0.36, off = k & 1 ? 0.42 : 0;
        for (let i = 0; i < 7; i++) { const xa = -hw - 0.42 + off + i * 0.84, h_ = hsh(k * 7 + i); if (h_ > (det > 1 ? 0.42 : 0.3)) continue;
          F(Math.max(-hw, xa + 0.04), ya, Math.min(hw, xa + 0.8), ya + 0.32, shadeK(pl, 0.86 + h_ * 0.3), e * 0.5); }
        for (const sd of [-1, 1]) { if (hsh(k * 3 + sd) < 0.55) Sd(sd, -hd + off + 0.3, ya, -hd + off + 1.1, ya + 0.32, shadeK(pl, 0.9 + hsh(k + sd) * 0.2), e * 0.5);
          F(sd > 0 ? hw - (k & 1 ? 0.5 : 0.3) : -hw, ya, sd > 0 ? hw : -hw + (k & 1 ? 0.5 : 0.3), ya + 0.32, shadeK(st, 1.1), e); } }
    } else if (det && walls === "planks") {              // boards side by side, gaps dark between them, two straps of iron across
      for (let i = 0; i < 10; i++) { const xa = -hw + i * 0.5; F(xa + 0.025, y0, xa + 0.475, y1, shadeK(pl, 0.88 + hsh(i) * 0.24), e * 0.5); }
      for (const sd of [-1, 1]) for (let i = 0; i < 8; i++) { const za = -hd + i * 0.525; Sd(sd, za + 0.025, y0, za + 0.5, y1, shadeK(pl, 0.88 + hsh(i + 20 * sd) * 0.24), e * 0.5); }
      F(-hw, 0.95, hw, 1.05, shadeK(tb, 0.8), e); F(-hw, y1 - 0.3, hw, y1 - 0.2, shadeK(tb, 0.8), e);
      F(-hw, y0, -hw + t, y1, tb, e); F(hw - t, y0, hw, y1, tb, e);
    } else if (det) {                                   // the frame: sills, plates, posts, a rail under the windows, braces at the corners
      F(-hw, y0, hw, y0 + t, tb, e); F(-hw, y1 - t, hw, y1, tb, e); F(-hw, y0, -hw + t, y1, tb, e); F(hw - t, y0, hw, y1, tb, e);
      F(-hw, 1.14, dxp - 0.62, 1.14 + t * 0.8, tb, e); F(dxp + 0.62, 1.14, hw, 1.14 + t * 0.8, tb, e);
      F(dxp - 0.62 - t, y0, dxp - 0.62, y1, tb, e); F(dxp + 0.62, y0, dxp + 0.62 + t, y1, tb, e);
      if (da >= 0) brace(-hw + t, y0 + t, -hw + t + 0.62, 1.14); if (da <= 0) brace(hw - 2 * t, y0 + t, hw - 2 * t - 0.62, 1.14);
      for (const sd of [-1, 1]) {
        Sd(sd, -hd, y0, hd, y0 + t, tb, e); Sd(sd, -hd, y1 - t, hd, y1, tb, e); Sd(sd, hd - t, y0, hd, y1, tb, e); Sd(sd, -hd, y0, -hd + t, y1, tb, e); Sd(sd, -hd, 1.75, hd, 1.75 + t * 0.8, tb, e);
        Sd(sd, -0.5, 1.98, 0.5, 2.82, tb, e * 2);
        if (glow) glow.quad(sd * (hw + e * 3), 2.08, -0.36, sd * (hw + e * 3), 2.08, 0.36, sd * (hw + e * 3), 2.72, 0.36, sd * (hw + e * 3), 2.72, -0.36, li, 0, 1.5, 0);
        Sd(sd, -0.03, 2.08, 0.03, 2.72, tb, e * 4);
      }
    }
    // the door: its opening, three planks, a lintel, a handle, and a step of stone
    F(dxp - 0.52, y0, dxp + 0.52, 2.5, dark, e);
    for (let k = 0; k < 3; k++) F(dxp - 0.46 + k * 0.31, y0 + 0.02, dxp - 0.46 + k * 0.31 + 0.29, 2.43, shadeK(dr, k === 1 ? 1.12 : 0.94), e * 2);
    F(dxp - 0.62 - (det ? t : 0), 2.5, dxp + 0.62 + (det ? t : 0), 2.5 + t, tb, e * 2); m.box(dxp + 0.3, 1.46, zf + 0.08, 0.07, 0.07, 0.06, 0xb8b0a0);
    m.box(dxp, -0.4, zf + 0.46, 1.5, 0.66, 0.6, shadeK(st, 1.08), shadeK(st, 1.22));
    for (const wx of wins) {                            // a window: its frame, its light, its bars, a sill, shutters, flowers
      F(wx - 0.5, 1.3, wx + 0.5, 2.36, tb, e * 2);
      if (glow) glow.quad(wx - 0.38, 1.42, zf + e * 3, wx + 0.38, 1.42, zf + e * 3, wx + 0.38, 2.24, zf + e * 3, wx - 0.38, 2.24, zf + e * 3, li, 0, 1.5, 0);
      else F(wx - 0.38, 1.42, wx + 0.38, 2.24, li, e * 3);
      F(wx - 0.03, 1.42, wx + 0.03, 2.24, tb, e * 4); F(wx - 0.38, 1.8, wx + 0.38, 1.86, tb, e * 4);
      m.box(wx, 1.2, zf + 0.09, 1.12, 0.09, 0.18, shadeK(pl, 1.12));
      if (det) { F(wx - 0.84, 1.3, wx - 0.52, 2.36, sh, e * 3); F(wx + 0.52, 1.3, wx + 0.84, 2.36, sh, e * 3); F(wx - 0.8, 1.8, wx - 0.56, 1.86, shadeK(sh, 0.7), e * 4); F(wx + 0.56, 1.8, wx + 0.8, 1.86, shadeK(sh, 0.7), e * 4); }
      if (det > 1) { m.box(wx, 0.98, zf + 0.16, 0.92, 0.2, 0.22, 0x4a3426); for (let k = 0; k < 4; k++) m.box(wx - 0.33 + k * 0.22, 1.16, zf + 0.16, 0.13, 0.13, 0.13, [0xd84a6a, 0xe8e0d0, 0xd86a9a, 0x7ad06a][(k + seed) % 4]); }
    }
    if (det > 1) { m.box(dxp + (da > 0 ? -0.95 : 0.95), 2.02, zf + 0.14, 0.05, 0.05, 0.28, tb); if (glow) glow.box(dxp + (da > 0 ? -0.95 : 0.95), 1.8, zf + 0.24, 0.15, 0.22, 0.15, li); }
    // the roof: shingles in bands up each slope, each band's foot lifted over the one below; a ridge; the gables, their boards
    const gx = hw + 0.3, ze = hd + 0.38, ye = y1 - 0.1, n = det ? 4 : 2;
    m.jit = 0.055;
    for (const sd of [1, -1]) for (let k = 0; k < n; k++) {
      const a = k / n, b = Math.min(1, (k + 1) / n + 0.07), za = sd * ze * (1 - a), zb = sd * ze * (1 - b), ya = ye + (yr - ye) * a + 0.08, yb = ye + (yr - ye) * b, c = rf[k & 1];   // (each band runs on a little under the next, so nothing shows between them)
      m.quad(-gx, ya, za, 0, ya, za, 0, yb, zb, -gx, yb, zb, c, 0, 1.5, 0); m.quad(0, ya, za, gx, ya, za, gx, yb, zb, 0, yb, zb, c, 0, 1.5, 0);
    }
    m.jit = 0; m.box(0, yr - 0.03, 0, gx * 2 + 0.12, 0.15, 0.32, shadeK(rf[1], 0.78));
    for (const sd of [-1, 1]) {
      m.tri(sd * hw, y1, hd, sd * hw, y1, -hd, sd * hw, yr - 0.08, 0, shadeK(pl, 0.9), 0, 3, 0);
      if (det) { for (const sz of [-1, 1]) m.quad(sd * gx, ye + 0.08, sz * ze, sd * gx, yr + 0.08, 0, sd * gx, yr - 0.16, 0, sd * gx, ye - 0.16, sz * ze, tb, 0, 3, 0);
        Sd(sd, -0.09, y1, 0.09, yr - 0.3, tb, e); Sd(sd, -1.1, 3.72, 1.1, 3.72 + t * 0.8, tb, e); }
    }
    // the chimney, up the back slope: stone, a cap, its dark mouth
    const cxm = da > 0 ? -1.35 : 1.35, czm = -0.75, top = yr + 0.8;
    m.jit = 0.07; m.box(cxm, 3.4, czm, 0.62, top - 3.4, 0.62, st); m.jit = 0; m.box(cxm, top, czm, 0.82, 0.13, 0.82, shadeK(st, 0.8)); m.box(cxm, top + 0.13, czm, 0.42, 0.04, 0.42, 0x16120f);
    const c = Math.cos(yaw || 0), sn = Math.sin(yaw || 0);
    return [x + (cxm * c + czm * sn) * s, y + (top + 0.2 + lift) * s, z + (-cxm * sn + czm * c) * s];
  },
  lighthouse(m, x, y, z, lamps) {
    m.at(x, y, z); m.stack([[2.6, 0], [2.2, 6], [1.9, 12], [1.7, 16]], 8, [0xf2efe8, 0xd84a3e, 0xf2efe8], 0x3a3a44);
    m.at(x, y + 16, z); m.stack([[1.5, 0], [1.5, 1.6]], 8, 0xffe9a8, null); m.stack([[1.9, 1.6], [0, 3.2]], 8, 0x3a3a44);
    if (lamps) { lamps.at(x, y + 16, z); lamps.stack([[1.2, 0.1], [1.2, 1.5]], 8, 0xfff0b0, 0xfff0b0); }
  },
  buoy(m, x, z, a, b, lamps, light) {                // a striped float with a pole (a lamp on top at night)
    m.at(x, 0, z);
    m.stack([[0.95, -0.6], [0.95, 0.5], [0.85, 1.2], [0.6, 1.9], [0.2, 2.6]], 8, [a, b, a, b], null);
    m.box(0, 2.4, 0, 0.22, 4.4, 0.22, 0x4a4f58);
    if (lamps && light) { lamps.at(x, 0, z); lamps.box(0, 6.7, 0, 0.6, 0.6, 0.6, light); }
  },
  shadow(sx, sz) {                                   // a flat oval to draw dark and see-through under something
    const m = new Mesh(64); m.at(0, 0, 0, 0, sx || 1, 1, sz || sx || 1); m.disc(1, 12, 0.05, 0x000000); return m;
  },
  // A flat shape laid just over the ground and lit with it: a shadow, a pool of lamplight, light spilled from a window.
  // Nothing see-through and nothing to blend, so a Pi draws it as it draws the ground, and it's made once, as the
  // world is. pts: its outline in the world, [x, z, x, z, …] (the hull of them is laid); ground(x, z): the ground's
  // height there; col(x, z): its colour there (the ground's own, darker or warmer); lift: how far over the ground
  // (0.05). In two rings round its middle, so that it follows ground that isn't flat; `fan`: one ring, a third of the
  // triangles, for a small shape (a lamp's shadow, a barrel's). `norm(x, z, out)`, for ground shaded smooth (Land.soft:
  // pass land.norm): each corner takes the ground's own normal there and its own col(x, z), so the shape is lit as the
  // ground under it is and can fade into it (col paler or nearer the ground's own towards the edge).
  lay(m, pts, ground, col, lift, fan, norm) {
    const P = [], H = [], cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    for (let i = 0; i + 1 < pts.length; i += 2) P.push([pts[i], pts[i + 1]]);
    P.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    for (const p of P) { while (H.length >= 2 && cross(H[H.length - 2], H[H.length - 1], p) <= 0) H.pop(); H.push(p); }
    for (let i = P.length - 2, lo = H.length + 1; i >= 0; i--) { const p = P[i]; while (H.length >= lo && cross(H[H.length - 2], H[H.length - 1], p) <= 0) H.pop(); H.push(p); }
    H.pop(); if (H.length < 3) return m;
    let cx = 0, cz = 0; for (const p of H) { cx += p[0]; cz += p[1]; } cx /= H.length; cz /= H.length;
    lift = lift || 0.05; m.at(0, 0, 0);
    const y = (x, z) => ground(x, z) + lift, cy = y(cx, cz);
    if (norm) {                                      // one colour and one normal a corner (each worked out once), wound to face up
      const k = H.length, nv = Kit.nv || (Kit.nv = [0, 1, 0]), e = m.glow || 0, V = [];   // V: the middle, then each corner's half-way point, then the corners
      const prep = (x, z) => { const c = col(x, z); norm(x, z, nv); V.push(x, y(x, z), z, nv[0], nv[1], nv[2], (c >> 16) & 255, (c >> 8) & 255, c & 255); };
      prep(cx, cz);
      if (!fan) for (let i = 0; i < k; i++) prep((H[i][0] + cx) / 2, (H[i][1] + cz) / 2);
      for (let i = 0; i < k; i++) prep(H[i][0], H[i][1]);
      const pt = q => { q *= 9; m.put(V[q], V[q + 1], V[q + 2], V[q + 3], V[q + 4], V[q + 5], V[q + 6], V[q + 7], V[q + 8], m.alpha, e); };
      const tri = (a, b, c) => { m.room(3); pt(a); const A = a * 9, B = b * 9, C = c * 9; if ((V[B + 2] - V[A + 2]) * (V[C] - V[A]) - (V[B] - V[A]) * (V[C + 2] - V[A + 2]) > 0) { pt(b); pt(c); } else { pt(c); pt(b); } };
      const rim = fan ? 1 : 1 + k;
      for (let i = 0; i < k; i++) {
        const j = (i + 1) % k;
        if (fan) { tri(0, rim + i, rim + j); continue; }
        tri(0, 1 + i, 1 + j); tri(1 + i, rim + i, rim + j); tri(1 + i, rim + j, 1 + j);
      }
      return m;
    }
    for (let i = 0; i < H.length; i++) {
      const a = H[i], b = H[(i + 1) % H.length], ax = (a[0] + cx) / 2, az = (a[1] + cz) / 2, bx = (b[0] + cx) / 2, bz = (b[1] + cz) / 2;
      if (fan) { m.tri(cx, cy, cz, a[0], y(a[0], a[1]), a[1], b[0], y(b[0], b[1]), b[1], col((cx + a[0] + b[0]) / 3, (cz + a[1] + b[1]) / 3), cx, cy - 9, cz); continue; }
      m.tri(cx, cy, cz, ax, y(ax, az), az, bx, y(bx, bz), bz, col((cx + ax + bx) / 3, (cz + az + bz) / 3), cx, cy - 9, cz);
      m.quad(ax, y(ax, az), az, a[0], y(a[0], a[1]), a[1], b[0], y(b[0], b[1]), b[1], bx, y(bx, bz), bz, col((ax + a[0] + b[0] + bx) / 4, (az + a[1] + b[1] + bz) / 4), cx, cy - 9, cz);
    }
    return m;
  },
  // The shadow a thing throws, laid on the ground (`lay`). pts: the thing's outline in the world, [x, z, height, …]
  // (its foot, its eaves, its top: any points that stick out); (dx, dz): how far a metre of height throws. Its vertices
  // carry Mesh.LAID in their alpha, so a renderer that throws the shadows of what moves knows this ground is in shadow
  // already (one shadow over another is no darker).
  cast(m, pts, dx, dz, ground, col, lift, fan, norm) {
    const P = []; for (let i = 0; i + 2 < pts.length; i += 3) P.push(pts[i] + dx * pts[i + 2], pts[i + 1] + dz * pts[i + 2]);
    const a = m.alpha; m.alpha = Mesh.LAID; Kit.lay(m, P, ground, col, lift, fan, norm); m.alpha = a;
    return m;
  },
  // Small things for a yard: a barrel, a crate, a pile of logs with their ends showing, a bench. Each stands at x y z,
  // turned by yaw, s times its size; the pile and the bench are long across x and are seen from +z.
  barrel(m, x, y, z, s, wood, hoop) {
    wood = wood || 0x6a4a2e; hoop = hoop || 0x2a2622; m.at(x, y, z, 0.4, s || 1);
    m.stack([[0.34, 0], [0.43, 0.3], [0.43, 0.62], [0.34, 0.92]], 7, [shadeK(wood, 0.9), wood, shadeK(wood, 1.08)], shadeK(wood, 0.62));
    m.stack([[0.445, 0.2], [0.445, 0.27]], 7, hoop, null); m.stack([[0.445, 0.65], [0.445, 0.72]], 7, hoop, null);
  },
  crate(m, x, y, z, yaw, s, wood) {
    wood = wood || 0x7a5a36; const k = shadeK(wood, 0.66); m.at(x, y, z, yaw, s || 1); m.box(0, 0, 0, 0.8, 0.7, 0.8, wood, shadeK(wood, 1.12));
    for (const sd of [-1, 1]) { m.quad(sd * 0.3, 0.02, 0.405, sd * 0.4, 0.02, 0.405, sd * 0.4, 0.68, 0.405, sd * 0.3, 0.68, 0.405, k, 0, 0.3, 0); m.quad(0.405, 0.02, sd * 0.3, 0.405, 0.02, sd * 0.4, 0.405, 0.68, sd * 0.4, 0.405, 0.68, sd * 0.3, k, 0, 0.3, 0); }
    m.quad(-0.4, 0.705, 0.08, 0.4, 0.705, 0.08, 0.4, 0.705, -0.08, -0.4, 0.705, -0.08, k, 0, 0, 0);
  },
  woodpile(m, x, y, z, yaw, s, bark, cut) {
    bark = bark || 0x4a3426; cut = cut || 0xc8a878; m.at(x, y, z, yaw, s || 1); m.box(0, 0, 0, 1.7, 0.86, 0.6, bark, shadeK(bark, 1.15));
    for (let j = 0; j < 3; j++) for (let i = 0; i < 6 - (j & 1); i++) { const cx = -0.7 + i * 0.28 + (j & 1) * 0.14, cy = 0.15 + j * 0.27, r = 0.105;
      m.quad(cx - r, cy - r, 0.305, cx + r, cy - r, 0.305, cx + r, cy + r, 0.305, cx - r, cy + r, 0.305, (i + j) % 3 ? cut : shadeK(cut, 0.84), 0, 0.4, 0); }
    for (let i = 0; i < 4; i++) { m.at(x, y, z, yaw, s || 1); m.box(-0.55 + i * 0.36, 0.86, 0, 0.26, 0.2, 0.62, shadeK(bark, i & 1 ? 1.1 : 0.92)); }
  },
  bench(m, x, y, z, yaw, s, wood) {
    wood = wood || 0x6a4a2e; m.at(x, y, z, yaw, s || 1); m.box(0, 0.42, 0, 1.5, 0.08, 0.42, wood, shadeK(wood, 1.15));
    for (const sd of [-1, 1]) m.box(sd * 0.6, 0, 0, 0.1, 0.42, 0.36, shadeK(wood, 0.8));
  },
  hills(list, color) {                               // far hills or mountains round the world: [{a (angle), d, r, h, seed}]
    const m = new Mesh(4096);
    for (const hl of list) {
      m.seed = hl.seed; m.jit = 0.08;
      m.at(Math.sin(hl.a) * hl.d, 0, Math.cos(hl.a) * hl.d, hl.a);
      m.stack([[hl.r, -2], [hl.r * 0.6, hl.h * 0.6], [hl.r * 0.2, hl.h]], 7, [color, shadeK(color, 1.08)], shadeK(color, 1.15), 0.25);
    }
    return m;
  },
  // the same hills as the 2D sky draws them: a height (an angle above the horizon) for each of n directions
  skyline(list, n) {
    const out = new Float32Array(n || 720);
    for (const hl of list) {
      const half = Math.atan(hl.r / hl.d), e = Math.atan(hl.h / hl.d);
      for (let i = 0; i < out.length; i++) {
        const d = Math.abs(U.wrap(i / out.length * TAU - hl.a)) / half;
        if (d < 1) out[i] = Math.max(out[i], e * (1 - d * d) * (0.85 + 0.15 * Math.sin(i * 0.7 + hl.seed)));
      }
    }
    return out;
  },
  // the sky's dome (GL.dome): rings from straight up down to just under the horizon; each vertex's colour says where
  // on the sky's picture it is (red: round, green: down). More of the picture is given to the sky near the horizon.
  dome() {
    const m = new Mesh(24 * 8 * 6), N = 24, R = 100, V = [0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1], pt = [];
    for (let k = 0; k < V.length; k++) {
      const e = Math.PI / 2 * (1 - V[k]) * (1 - V[k]), ring = [];
      for (let i = 0; i <= N; i++) { const a = i / N * TAU; ring.push([Math.sin(a) * Math.cos(e) * R, Math.sin(e) * R, Math.cos(a) * Math.cos(e) * R, Math.round(i / N * 255), Math.round(V[k] * 255)]); }
      pt.push(ring);
    }
    const put = p => m.put(p[0], p[1], p[2], 0, -1, 0, p[3], p[4], 0, 255);
    for (let k = 0; k + 1 < pt.length; k++) for (let i = 0; i < N; i++) {
      const a = pt[k][i], b = pt[k][i + 1], c = pt[k + 1][i + 1], d = pt[k + 1][i];
      put(a); put(d); put(c); put(a); put(c); put(b);
    }
    return m;
  },
  // where a height in the sky (radians up from the horizon) falls on the sky's picture, 0 its top … 1 the horizon
  skyV(e) { return 1 - Math.sqrt(Math.max(0, e) / (Math.PI / 2)); },
  // a sky painted once, for the dome: o {w, h (512 × 256), top, mid, horizon, haze (colours, top to bottom), sun: {az,
  // el (radians), size (radians across), col, glow (colour of the light round it), halo: how wide that is, bars: a low
  // sun cut by dark bars}, clouds: {n, col, lit (their sunward side), lo, hi (radians), len}, stars (how many), ridges:
  // [{h (radians), col, rough, seed}] far mountains, nearest last, seed}
  sky(o) {
    const W = o.w || 512, H = o.h || 256, c = document.createElement("canvas"); c.width = W; c.height = H;
    const g = c.getContext("2d"), rnd = U.rand(o.seed || 7), V = Kit.skyV, hex = U.hex;
    const gr = g.createLinearGradient(0, 0, 0, H);
    gr.addColorStop(0, hex(o.top)); gr.addColorStop(V(0.55), hex(U.mix(o.top, o.mid == null ? o.horizon : o.mid, 0.55)));
    gr.addColorStop(V(0.2), hex(o.mid == null ? U.mix(o.top, o.horizon, 0.7) : o.mid)); gr.addColorStop(V(0.045), hex(o.horizon)); gr.addColorStop(1, hex(o.haze == null ? o.horizon : o.haze));
    g.fillStyle = gr; g.fillRect(0, 0, W, H);
    for (let i = 0; i < (o.stars || 0); i++) {         // stars: more of them high up
      const e = 0.12 + rnd() * rnd() * 1.3, b = 0.35 + rnd() * 0.65;
      g.fillStyle = "rgba(" + (215 + rnd() * 40 | 0) + "," + (225 + rnd() * 30 | 0) + ",255," + b.toFixed(2) + ")"; g.fillRect(rnd() * W | 0, V(e) * H | 0, rnd() < 0.12 ? 2 : 1, 1);
    }
    const S = o.sun;
    const oval = (az, el, r, fill) => {                // a round thing in the sky, as the picture has to hold it; twice where it crosses the picture's edge
      const x = ((az / TAU) % 1 + 1) % 1 * W, y0 = V(el + r) * H, y1 = V(el - r) * H, rx = r / TAU * W / Math.max(0.3, Math.cos(el)), ry = (y1 - y0) / 2;
      for (const dx of [0, -W, W]) { if (x + dx + rx < 0 || x + dx - rx > W) continue; fill(x + dx, (y0 + y1) / 2, rx, Math.max(0.5, ry)); }
    };
    if (S) {
      const halo = (r, col, a) => oval(S.az, S.el, r, (x, y, rx, ry) => {
        g.save(); g.translate(x, y); g.scale(1, ry / rx);
        const rg = g.createRadialGradient(0, 0, 0, 0, 0, rx); rg.addColorStop(0, col + a); rg.addColorStop(0.35, col + "55"); rg.addColorStop(1, col + "00");
        g.fillStyle = rg; g.fillRect(-rx, -rx, rx * 2, rx * 2); g.restore();
      });
      halo((S.halo || 0.9), hex(S.glow == null ? S.col : S.glow), "aa");
      halo((S.size || 0.1) * 2.2, hex(S.col), "ff");
    }
    const C = o.clouds;
    if (C) for (let i = 0; i < C.n; i++) {             // clouds: long thin ones low down, each a few soft ovals, their sunward ends lit
      const el = (C.lo || 0.03) + rnd() * rnd() * ((C.hi || 0.7) - (C.lo || 0.03)), az = rnd() * TAU, len = (C.len || 0.5) * (0.4 + rnd()) * (1.4 - el), th = 0.012 + rnd() * 0.03 + el * 0.05;
      const near = S ? Math.max(0, Math.cos(az - S.az)) : 0, col = U.mix(C.col, C.lit == null ? C.col : C.lit, near * near * (0.5 + rnd() * 0.5));
      for (let k = 0; k < 5; k++) {
        const a2 = az + (k - 2) * len * 0.22 + (rnd() - 0.5) * len * 0.2, e2 = el + (rnd() - 0.5) * th, r = len * (0.2 + rnd() * 0.25);
        const x = ((a2 / TAU) % 1 + 1) % 1 * W, y = V(e2) * H, rx = r / TAU * W, ry = Math.max(1, (V(e2 - th) - V(e2 + th)) * H * (0.5 + rnd() * 0.5));
        for (const dx of [0, -W, W]) {
          if (x + dx + rx < 0 || x + dx - rx > W) continue;
          g.save(); g.translate(x + dx, y); g.scale(1, ry / rx);
          const rg = g.createRadialGradient(0, 0, 0, 0, 0, rx); rg.addColorStop(0, hex(col) + (C.a || "d0")); rg.addColorStop(0.6, hex(col) + "70"); rg.addColorStop(1, hex(col) + "00");
          g.fillStyle = rg; g.fillRect(-rx, -rx, rx * 2, rx * 2); g.restore();
        }
      }
    }
    if (S) {                                           // the sun (or moon) itself, over its light and the clouds behind it: row by row, so it's round on the dome
      const r = (S.size || 0.1) / 2, c0 = hexRGB(S.col), c1 = hexRGB(S.low == null ? S.col : S.low), x0 = ((S.az / TAU) % 1 + 1) % 1 * W;
      const bars = S.bars ? hex(S.bars === true ? o.horizon : S.bars) : null;
      for (let y = Math.floor(V(S.el + r) * H); y < H; y++) {
        const e = Math.PI / 2 * (1 - (y + 0.5) / H) * (1 - (y + 0.5) / H), de = e - S.el; if (Math.abs(de) >= r) { if (de < 0) break; continue; }
        const hw = Math.sqrt(r * r - de * de) / Math.max(0.3, Math.cos(e)) / TAU * W, t = (r - de) / (2 * r);   // t: 0 its top … 1 its foot
        const bar = bars && t > 0.4 && ((t - 0.4) * 9.5) % 1 < 0.2 + (t - 0.4) * 0.5;
        g.fillStyle = bar ? bars : "rgb(" + (c0[0] + (c1[0] - c0[0]) * t | 0) + "," + (c0[1] + (c1[1] - c0[1]) * t | 0) + "," + (c0[2] + (c1[2] - c0[2]) * t | 0) + ")";
        for (const dx of [0, -W, W]) if (x0 + dx + hw > 0 && x0 + dx - hw < W) g.fillRect(x0 + dx - hw, y, hw * 2, 1);
      }
    }
    for (const r of o.ridges || []) {                  // far mountains: a line of heights round the horizon, the same at both edges
      const rr = U.rand(r.seed || 3), P = 64, a1 = [], a2 = [], a3 = [];
      for (let i = 0; i < P; i++) { a1.push(rr()); a2.push(rr()); a3.push(rr()); }
      const at = (arr, t, n) => { const x = ((t % 1) + 1) % 1 * n, i = x | 0, fz = x - i, sm = fz * fz * (3 - 2 * fz); return arr[i % n] + (arr[(i + 1) % n] - arr[i % n]) * sm; };
      g.fillStyle = hex(r.col); g.beginPath(); g.moveTo(0, H);
      for (let x = 0; x <= W; x += 2) {
        const t = x / W, hgt = r.h * (0.25 + 0.75 * (at(a1, t, 7) * 0.55 + at(a2, t, 19) * 0.3 + at(a3, t, 53) * 0.15 * (r.rough == null ? 1 : r.rough)));
        g.lineTo(x, V(hgt) * H);
      }
      g.lineTo(W, H); g.closePath(); g.fill();
    }
    if (o.haze != null) { const hz = g.createLinearGradient(0, V(0.05) * H, 0, H); hz.addColorStop(0, hex(o.haze) + "00"); hz.addColorStop(1, hex(o.haze) + (o.hazeA || "e0")); g.fillStyle = hz; g.fillRect(0, V(0.05) * H, W, H); }
    // a little grain, so the long fades show no bands: a small tile of light and dark specks laid over all of it (the
    // browser's own fill: a loop over half a million pixels here is a tenth of a second on a Pi 3)
    const t = document.createElement("canvas"); t.width = t.height = 64;
    const tg = t.getContext("2d"), td = tg.createImageData(64, 64), tp = td.data;
    for (let i = 0; i < tp.length; i += 4) { const v = rnd() < 0.5 ? 0 : 255; tp[i] = tp[i + 1] = tp[i + 2] = v; tp[i + 3] = rnd() * 9; }
    tg.putImageData(td, 0, 0); g.fillStyle = g.createPattern(t, "repeat"); g.fillRect(0, 0, W, H);
    return c;
  },
  // ripples for the water (GL.water's det): n × n and the same at every edge. Red and green: two nets of thin bright
  // lines (the edges between cells scattered over the picture: light on a ruffled surface, as cartoons draw it), drawn
  // over each other and drifting apart; blue: broad soft swells. Returns what GL.picture takes: {data: [bytes, n, n]…}
  // clouds from under, for GL.deep's shadows: soft, tiling, thick where it's bright. Returns what GL.picture takes
  clouds(n, seed) {
    n = n || 128; const rnd = U.rand(seed || 19), B = new Uint8Array(n * n * 4), T = [3, 6, 12, 24].map(k => new Float32Array(k * k).map(() => rnd())); let lo = 9, hi = -9; const F = new Float32Array(n * n);
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let s = 0, w = 0.5; for (const A of T) { const k = Math.sqrt(A.length), u = x / n * k, v = y / n * k, i = u | 0, j = v | 0, a = u - i, b = v - j, p = a * a * (3 - 2 * a), q = b * b * (3 - 2 * b), i1 = (i + 1) % k, j1 = (j + 1) % k;
      s += w * ((A[j * k + i] * (1 - p) + A[j * k + i1] * p) * (1 - q) + (A[j1 * k + i] * (1 - p) + A[j1 * k + i1] * p) * q); w *= 0.5; } F[y * n + x] = s; lo = Math.min(lo, s); hi = Math.max(hi, s); }
    for (let i = 0; i < F.length; i++) { B[i * 4] = B[i * 4 + 1] = B[i * 4 + 2] = Math.round((F[i] - lo) / (hi - lo) * 255); B[i * 4 + 3] = 255; }
    return { data: [B, n, n], mip: true, repeat: true };
  },
  // a tiling relief for GL.deep, made here from numbers: red and green which way each point leans, blue how high it
  // stands (dark in the cracks), alpha its stain. kind: "flags" (worn paving, no two stones alike), "rock" (broken faces
  // and ledges), "earth" (trodden soil with pebbles in it), "turf" (tussocks)
  relief(kind, n, seed) {
    n = n || 512; const rnd = U.rand(seed || { flags: 3, rock: 11, earth: 23, turf: 41 }[kind] || 5), H = new Float32Array(n * n), S = new Float32Array(n * n), px = new Uint8Array(n * n * 4), TB = {};
    const noise = (k, u, v) => {                      // soft noise of k by k, tiling
      const a = TB[k] || (TB[k] = new Float32Array(k * k).map(() => rnd())), x = u * k, y = v * k, i = x | 0, j = y | 0, tx = x - i, ty = y - j, sx = tx * tx * (3 - 2 * tx), sy = ty * ty * (3 - 2 * ty), i0 = i % k, j0 = j % k, i1 = (i + 1) % k, j1 = (j + 1) % k;
      const p = a[j0 * k + i0], q = a[j0 * k + i1], r = a[j1 * k + i0], t = a[j1 * k + i1]; return p + (q - p) * sx + (r - p) * sy + (p - q - r + t) * sx * sy;
    };
    const fbm = (k, u, v, oct) => { let s = 0, w = 0.5, t = 0; for (let o = 0; o < oct; o++, k *= 2, w *= 0.5) { s += noise(k, u, v) * w; t += w; } return s / t; };
    const cells = C => { const P = new Float32Array(C * C * 3); for (let i = 0; i < P.length; i++) P[i] = rnd(); return { C, P }; }, out = [0, 0, 0];
    const cell = (K, u, v, loose) => {                // the nearest stone: how far its middle, how far its edge, its own number
      const C = K.C, x = u * C, y = v * C, ci = Math.floor(x), cj = Math.floor(y); let f1 = 9, f2 = 9, id = 0;
      for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) { const q = (((cj + dj) % C + C) % C * C + ((ci + di) % C + C) % C) * 3, a = ci + di + 0.5 + (K.P[q] - 0.5) * loose - x, b = cj + dj + 0.5 + (K.P[q + 1] - 0.5) * loose - y, d = Math.sqrt(a * a + b * b); if (d < f1) { f2 = f1; f1 = d; id = K.P[q + 2]; } else if (d < f2) f2 = d; }
      out[0] = f1; out[1] = f2 - f1; out[2] = id; return out;
    };
    const A = cells(5), B = cells(9), C_ = cells(17), step = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const i = y * n + x, u0 = x / n, v0 = y / n, u = (u0 + (noise(6, u0, v0) - 0.5) * 0.05 + 1) % 1, v = (v0 + (noise(7, u0, v0) - 0.5) * 0.05 + 1) % 1, fine = fbm(24, u0, v0, 4); let h, s;
      if (kind === "flags") { const c = cell(A, u, v, 0.72), e = step(0.02, 0.13, c[1]), id = c[2]; const chip = step(0.62, 0.8, fbm(10, u0, v0, 3)); h = e * (0.62 + id * 0.24 + ((u0 * 5 % 1) * (id - 0.5) + (v0 * 5 % 1) * (0.5 - id)) * 0.1) + fine * 0.16 - chip * 0.14 * e; s = 0.3 + id * 0.4 + (fine - 0.5) * 0.5 - (1 - e) * 0.22; }
      else if (kind === "rock") { const c = cell(B, u, v, 1), f = c[1], id = c[2], ledge = Math.abs(fbm(5, u0, v0, 4) * 6 % 1 - 0.5) * 2; h = 0.25 + id * 0.3 + Math.min(1, f * 1.6) * 0.2 + ledge * 0.16 + fine * 0.3; s = 0.32 + id * 0.24 + ledge * 0.14 + (fine - 0.5) * 0.5; }
      else if (kind === "turf") { const c = cell(C_, u, v, 1), t = 1 - Math.min(1, c[0] * 1.25), bl = noise(96, u0, v0); h = 0.22 + t * 0.34 + bl * 0.3 + fine * 0.2; s = 0.34 + t * 0.2 + (bl - 0.5) * 0.32 + (fbm(4, u0, v0, 3) - 0.5) * 0.5; }
      else { const c = cell(C_, u, v, 1), peb = c[2] > 0.66 ? 1 - Math.min(1, c[0] / (0.18 + c[2] * 0.2)) : 0, d = Math.sqrt(Math.max(0, peb)); h = 0.3 + fbm(8, u0, v0, 5) * 0.42 + d * 0.26; s = 0.4 + (fbm(5, u0, v0, 4) - 0.5) * 0.8 + d * 0.16; }
      H[i] = h; S[i] = s;
    }
    let hm = 0; for (let i = 0; i < H.length; i++) hm += H[i]; hm /= H.length;   // (every kind as light as the next, on the whole: its middle height is drawn at 0.6)
    const K = n / 34, b8 = v => v < 0 ? 0 : v > 255 ? 255 : v | 0; let lo = 9, hi = -9, sm = 0; for (let i = 0; i < H.length; i++) { if (H[i] < lo) lo = H[i]; if (H[i] > hi) hi = H[i]; sm += S[i]; } sm /= S.length; const lift = Math.log(0.6) / Math.log(Math.max(0.05, Math.min(0.95, (hm - lo) / (hi - lo))));
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const i = y * n + x, o = i * 4, gx = H[y * n + (x + 1) % n] - H[y * n + (x + n - 1) % n], gy = H[(y + 1) % n * n + x] - H[(y + n - 1) % n * n + x];
      px[o] = b8(128 + gx * K * 127 * 0.5); px[o + 1] = b8(128 + gy * K * 127 * 0.5); px[o + 2] = b8(Math.pow((H[i] - lo) / (hi - lo), lift) * 255); px[o + 3] = b8((S[i] - sm + 0.5) * 255);
    }
    return px;
  },
  ripples(n, seed) {
    n = n || 128; const rnd = U.rand(seed || 5), px = new Uint8Array(n * n * 4);
    const cells = (C) => { const p = new Float32Array(C * C * 2); for (let i = 0; i < p.length; i++) p[i] = rnd(); return { C, p }; };
    const net = (K, u, v, thin) => {                  // 1 on the line between the two nearest points, falling off either side
      const C = K.C, x = u * C, y = v * C, ci = Math.floor(x), cj = Math.floor(y); let f1 = 9, f2 = 9;
      for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
        const i = ((ci + di) % C + C) % C, j = ((cj + dj) % C + C) % C, q = (j * C + i) * 2;
        const d = Math.hypot(ci + di + K.p[q] - x, cj + dj + K.p[q + 1] - y);
        if (d < f1) { f2 = f1; f1 = d; } else if (d < f2) f2 = d;
      }
      const e = 1 - (f2 - f1) / thin; return e <= 0 ? 0 : e * e;
    };
    const A = cells(7), B = cells(5), S1 = new Float32Array(16).map(() => rnd()), S2 = new Float32Array(64).map(() => rnd());
    const soft = (a, k, x, y) => {
      const fx = x * k, fy = y * k, i = fx | 0, j = fy | 0, tx = fx - i, ty = fy - j, sx = tx * tx * (3 - 2 * tx), sy = ty * ty * (3 - 2 * ty), i1 = (i + 1) % k, j1 = (j + 1) % k;
      const p = a[j * k + i], q = a[j * k + i1], r = a[j1 * k + i], t = a[j1 * k + i1];
      return p + (q - p) * sx + (r - p) * sy + (p - q - r + t) * sx * sy;
    };
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const u = x / n, v = y / n, o = (y * n + x) * 4;
      px[o] = Math.min(255, net(A, u, v, 0.2) * 255) | 0; px[o + 1] = Math.min(255, net(B, v, u, 0.16) * 255) | 0;
      px[o + 2] = (soft(S1, 4, u, v) * 0.65 + soft(S2, 8, u, v) * 0.35) * 255 | 0; px[o + 3] = 255;
    }
    return { data: [px, n, n], repeat: true, mip: true };
  },
  blob(w, h, col) {                                  // a soft round spot (a 2D sprite): shadows, foam, glows
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    const g = c.getContext("2d"), gr = g.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
    gr.addColorStop(0, col); gr.addColorStop(1, "rgba(0,0,0,0)");
    g.setTransform(1, 0, 0, h / w, 0, 0); g.fillStyle = gr; g.fillRect(0, 0, w, w);
    return { c, ax: w / 2, ay: h / 2, ppu: 1 };
  }
};
function shadeK(c, k) { return U.shade(c, k); }

// ---------------------------------------------------------------- a body's hands and face. Both build where the frame
// already stands (rig.at(m, joint), or rig.attach) and never call m.at(), so a body bound with Rig.bind keeps every
// vertex on its joint and moves as the body baked in that pose stands.
// A hand: a mitten and a thumb, hanging down -y from the wrist at 0 0 0, about 0.13 long at s 1, shaded round.
// col: the hand's (or the glove's); o: { side: 1 the right hand (its palm toward +x, the body's middle; the thumb at the
// front), -1 the left; grip: the fingers curled round a haft along z through 0 -0.09 0 (where a thing held is put:
// rig.attach(m, hand, 0, -0.09, …)); cuff: a gauntlet's cuff over the wrist in that colour; wide: broader across (a
// heavy body's bulk); flat: lit flat, not round }. 36 triangles (the mitten 20, the thumb 16), 46 with a cuff, open
// or gripping: so a body's poses all build the same count.
Kit.hand = function (m, s, col, o) {
  o = o || {}; s = s == null ? 1 : s;
  const sd = o.side === -1 ? -1 : 1, w = (o.wide || 1) * s, sm = !o.flat;
  if (o.grip) {                                       // a fist round the haft, the knuckles out; the thumb over the haft's front
    ballOn(m, -0.004 * sd * w, -0.082 * s, 0, 0.04 * w, 0, 0, 0, 0.058 * s, 0, 0, 0, 0.05 * w, col, 5, sm);
    ballOn(m, 0.012 * sd * w, -0.096 * s, 0.04 * w, 0, 0.014 * s, 0, -0.03 * sd * w, -0.006 * s, 0, 0, 0, 0.015 * w, col, 4, sm);
  } else {                                            // open: the palm toward the middle, the thumb down the front edge
    ballOn(m, 0, -0.066 * s, 0, 0.027 * w, 0, 0, 0, 0.066 * s, 0, 0, 0, 0.046 * w, col, 5, sm);
    ballOn(m, 0.013 * sd * w, -0.052 * s, 0.036 * w, 0.015 * w, 0, 0, 0.003 * sd * w, -0.029 * s, 0.017 * w, 0, 0.007 * s, 0.012 * w, col, 4, sm);
  }
  if (o.cuff != null) m.stack([[0.056 * w, -0.03 * s], [0.07 * w, 0.06 * s]], 5, o.cuff, null);
  return m;
};
// A face on a head: eyes (a white and a dark pupil), brows, a nose, and if asked a mouth, a moustache and a beard, laid
// on a round head of radius r whose middle is at 0 y z, facing +z (rig.attach(m, "head", 0, h, 0) first, h where the
// skull's middle stands over the neck; or o.y). Each piece stands a little proud of the skull, the pupils proud of the
// whites. o: { r (0.15), y, z (where the middle is: 0), d (how far forward the face stands, of r: 1), skin (the nose's,
// shaded), eyes (the pupils' colour), white, glow (a colour: eyes that are their own light, for foes: no whites, and no
// brows unless brow is given), white (false: no whites, a dark rounded eye with a glint, o.glint its colour), brow
// (null: none), nk (the nose's size: 1), mouth, tache (a moustache: its colour, or false for none with a beard), beard
// (its colour: a beard, with a moustache of the same unless tache says) }. Triangles: eyes 8 (glowing 4, with no whites
// 10), brows 8, nose 3: 19; a mouth 2, a moustache 4, a beard 4; 29 at the most (31 with no whites).
Kit.face = function (m, o) {
  o = o || {};
  const r = o.r || 0.15, y0 = o.y || 0, z0 = o.z || 0, d = o.d || 1, glow = o.glow != null;
  const at = (u, v, lift) => [u * r, y0 + v * r, z0 + (Math.sqrt(Math.max(0, 1 - u * u - v * v)) * d + lift) * r];
  const tri = (a, b, c, col, out) => m.tri(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2], col, 0, out == null ? y0 : out, z0);
  const quad = (a, b, c, e, col, out) => { tri(a, b, c, col, out); tri(a, c, e, col, out); };
  for (const sd of [-1, 1]) {
    const u = 0.36 * sd, v = 0.1;
    if (glow) {                                       // a slanted slit, its own light: lower at the inner corner
      const g0 = m.glow; m.glow = 127;
      quad(at(u - 0.16 * sd, v - 0.02, 0.06), at(u, v - 0.07, 0.06), at(u + 0.15 * sd, v + 0.05, 0.06), at(u, v + 0.05, 0.06), o.glow);
      m.glow = g0;
    } else if (o.white === false) {                  // no whites: a dark eye a little taller than wide, rounded, with a glint
      const e = o.eyes == null ? 0x1a1414 : o.eyes, P = [at(u, v + 0.11, 0.06), at(u + 0.075, v + 0.05, 0.06), at(u + 0.075, v - 0.05, 0.06), at(u, v - 0.1, 0.06), at(u - 0.075, v - 0.05, 0.06), at(u - 0.075, v + 0.05, 0.06)];
      for (let i = 1; i < 5; i++) tri(P[0], P[i], P[i + 1], e);
      tri(at(u + 0.012, v + 0.075, 0.09), at(u + 0.05, v + 0.035, 0.09), at(u + 0.012, v + 0.02, 0.09), o.glint == null ? 0xf4efe6 : o.glint);
    } else {
      quad(at(u - 0.17, v, 0.05), at(u, v - 0.08, 0.05), at(u + 0.17, v, 0.05), at(u, v + 0.1, 0.05), o.white == null ? 0xeee6da : o.white);
      quad(at(u - 0.065, v, 0.1), at(u, v - 0.07, 0.1), at(u + 0.065, v, 0.1), at(u, v + 0.075, 0.1), o.eyes == null ? 0x1a1414 : o.eyes);
    }
    const brow = o.brow === undefined ? (glow ? null : 0x3a2a20) : o.brow;
    if (brow != null) {                               // a ridge: its face and its top (a scowl when the eyes glow)
      const vi = glow ? 0.2 : 0.27, vo = glow ? 0.33 : 0.3, ui = 0.12 * sd, uo = 0.58 * sd, below = y0 + 0.05 * r;
      const a = at(ui, vi, 0.09), b = at(uo, vo, 0.06), c = at(uo, vo + 0.07, 0.06), e = at(ui, vi + 0.07, 0.09);
      quad(a, b, c, e, brow, below); quad(e, c, at(uo, vo + 0.17, 0), at(ui, vi + 0.17, 0), U.shade(brow, 1.2), below);
    }
  }
  const nose = o.nose != null ? o.nose : U.shade(o.skin == null ? 0xd8a888 : o.skin, 0.9);
  const nk = o.nk || 1, top = at(0, 0.14 - 0.08 * (1 - nk), 0), tip = at(0, -0.12 * nk, 0.26 * nk), nl = at(-0.13 * nk, -0.2 * nk, 0.02), nr = at(0.13 * nk, -0.2 * nk, 0.02);
  tri(top, nl, tip, nose); tri(top, tip, nr, nose); tri(nl, nr, tip, U.shade(nose, 0.8));
  if (o.mouth != null) quad(at(-0.17, -0.43, 0.03), at(0.17, -0.43, 0.03), at(0.15, -0.48, 0.03), at(-0.15, -0.48, 0.03), o.mouth);
  const tache = o.tache === false ? null : o.tache != null ? o.tache : o.beard;
  if (tache != null) for (const sd of [-1, 1]) quad(at(0.02 * sd, -0.25, 0.12), at(0.3 * sd, -0.33, 0.06), at(0.34 * sd, -0.52, 0.05), at(0.04 * sd, -0.37, 0.1), tache);
  if (o.beard != null) {                              // from the jaw to a point under the chin
    const J = [at(-0.78, -0.05, 0.03), at(-0.5, -0.42, 0.04), at(0, -0.56, 0.05), at(0.5, -0.42, 0.04), at(0.78, -0.05, 0.03)], T = [0, y0 - 1.15 * r, z0 + 0.6 * r * d];
    for (let i = 0; i < 4; i++) tri(J[i], J[i + 1], T, i & 1 ? o.beard : U.shade(o.beard, 0.9));
  }
  return m;
};

// ---------------------------------------------------------------- a path: a closed (or open) smooth line through points,
// sampled every step; where things race, patrol, ride or fly along
function Path(pts, o) {
  o = o || {}; const step = o.step || 2, closed = o.closed !== false, n = pts.length;
  const xs = [], zs = [];
  const last = closed ? n : n - 1;
  this.knots = [];                                   // the sample each point falls on
  for (let i = 0; i < last; i++) {
    this.knots.push(xs.length);
    const p0 = pts[closed ? (i - 1 + n) % n : Math.max(0, i - 1)], p1 = pts[i], p2 = pts[closed ? (i + 1) % n : i + 1], p3 = pts[closed ? (i + 2) % n : Math.min(n - 1, i + 2)];
    const k = Math.max(4, Math.ceil(Math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / step));
    for (let j = 0; j < k; j++) {
      const t = j / k, t2 = t * t, t3 = t2 * t;
      const f = (a, b, c, d) => 0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3);
      xs.push(f(p0[0], p1[0], p2[0], p3[0])); zs.push(f(p0[1], p1[1], p2[1], p3[1]));
    }
  }
  if (!closed) { this.knots.push(xs.length); xs.push(pts[n - 1][0]); zs.push(pts[n - 1][1]); }
  const N = xs.length;
  this.closed = closed; this.n = N; this.x = new Float32Array(xs); this.z = new Float32Array(zs);
  this.s = new Float32Array(N + 1); this.tx = new Float32Array(N); this.tz = new Float32Array(N); this.curve = new Float32Array(N);
  for (let i = 0; i < N; i++) { const j = closed ? (i + 1) % N : Math.min(N - 1, i + 1); this.s[i + 1] = this.s[i] + Math.hypot(xs[j] - xs[i], zs[j] - zs[i]); }
  this.len = this.s[closed ? N : N - 1];
  for (let i = 0; i < N; i++) {
    const a = closed ? (i - 1 + N) % N : Math.max(0, i - 1), b = closed ? (i + 1) % N : Math.min(N - 1, i + 1);
    const dx = xs[b] - xs[a], dz = zs[b] - zs[a], l = Math.hypot(dx, dz) || 1; this.tx[i] = dx / l; this.tz[i] = dz / l;
  }
  for (let i = 0; i < N; i++) {                      // how sharply it bends just ahead (things on it slow for it)
    let c = 0;
    for (let k = 1; k <= 12; k++) { const a = (i + k - 1) % N, b = (i + k) % N; c += Math.abs(U.wrap(Math.atan2(this.tx[b], this.tz[b]) - Math.atan2(this.tx[a], this.tz[a]))); }
    this.curve[i] = c;
  }
}
Path.prototype = {
  at(s, out) {                                       // at a distance s along it: out = [x, z, tx, tz, sample]
    const L = this.len; s = this.closed ? ((s % L) + L) % L : U.clamp(s, 0, L);
    let lo = 0, hi = this.n;
    while (lo + 1 < hi) { const m = (lo + hi) >> 1; if (this.s[m] <= s) lo = m; else hi = m; }
    const i = lo, j = (i + 1) % this.n, t = (s - this.s[i]) / ((this.s[i + 1] - this.s[i]) || 1);
    out[0] = this.x[i] + (this.x[j] - this.x[i]) * t; out[1] = this.z[i] + (this.z[j] - this.z[i]) * t;
    let tx = this.tx[i] + (this.tx[j] - this.tx[i]) * t, tz = this.tz[i] + (this.tz[j] - this.tz[i]) * t; const l = Math.sqrt(tx * tx + tz * tz) || 1;
    out[2] = tx / l; out[3] = tz / l; out[4] = i;
    return out;
  },
  side(s, off, out) { this.at(s, out); const x = out[0] - out[3] * off, z = out[1] + out[2] * off; out[0] = x; out[1] = z; return out; },   // off: to the left
  near(x, z, hint, win) {                            // the nearest sample (near hint when given: quicker, and stays on its part)
    let best = 1e18, bi = 0;
    if (hint == null) { for (let i = 0; i < this.n; i++) { const d = (this.x[i] - x) ** 2 + (this.z[i] - z) ** 2; if (d < best) { best = d; bi = i; } } }
    else for (let k = -(win || 40); k <= (win || 40); k++) {
      const i = this.closed ? (hint + k + this.n) % this.n : U.clamp(hint + k, 0, this.n - 1), d = (this.x[i] - x) ** 2 + (this.z[i] - z) ** 2;
      if (d < best) { best = d; bi = i; }
    }
    this.dist = Math.sqrt(best);
    return bi;
  },
  delta(from, to) {                                  // how far along from one sample to another (the short way round)
    let d = this.s[to] - this.s[from];
    if (this.closed) { if (d > this.len / 2) d -= this.len; else if (d < -this.len / 2) d += this.len; }
    return d;
  },
  bounds(pad) { let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9; for (let i = 0; i < this.n; i++) { x0 = Math.min(x0, this.x[i]); x1 = Math.max(x1, this.x[i]); z0 = Math.min(z0, this.z[i]); z1 = Math.max(z1, this.z[i]); } pad = pad || 0; return [x0 - pad, z0 - pad, x1 + pad, z1 + pad]; }
};

// ---------------------------------------------------------------- a world's still things, in square chunks: one mesh a
// chunk for each layer ("base", "detail": small things, drawn nearer; "glow": lit by themselves), culled and drawn
// nearest first
function Chunks(size, cell) {
  this.size = size; this.cell = cell || 128; this.nc = Math.ceil(size / this.cell); this.half = size / 2;
  this.cells = new Array(this.nc * this.nc); this.list = []; this.order = []; this.g3 = null;
}
Chunks.prototype = {
  mesh(x, z, layer) {                                // the mesh to build into for something at x z
    const nc = this.nc, ix = U.clamp(Math.floor((x + this.half) / this.cell), 0, nc - 1), iz = U.clamp(Math.floor((z + this.half) / this.cell), 0, nc - 1);
    const c = this.cells[iz * nc + ix] || (this.cells[iz * nc + ix] = { base: new Mesh(512), detail: new Mesh(256), glow: new Mesh(64) });
    return c[layer || "base"];
  },
  each(fn) { for (const c of this.cells) if (c) fn(c); },
  // bake: {light, shade, sky} (Mesh.light's): the world's light worked out now and kept in its colours, its glowing
  // things put in with the rest (one mesh a chunk, and its small things), drawn with GL.still
  upload(g3, bake) {
    this.free(); this.g3 = g3; this.baked = !!bake;
    for (const c of this.cells) {
      if (!c) continue;
      if (bake) {
        c.base.light(bake.light, bake); c.detail.light(bake.light, bake);
        if (c.glow.n) { for (let i = 0; i < c.glow.n; i++) c.glow.i8[i * 20 + 15] = 127; c.base = Mesh.join([c.base, c.glow]); c.base.lit = c.base.n; c.glow = new Mesh(8); }
      }
      const h = { base: c.base.n ? g3.upload(c.base) : null, detail: c.detail.n ? g3.upload(c.detail) : null, glow: c.glow.n ? g3.upload(c.glow) : null, d: 0 };
      const b = h.base || h.detail || h.glow; if (!b) continue;
      h.x = b.x; h.y = b.y; h.z = b.z; h.r = Math.max(b.r, (h.detail || b).r, (h.glow || b).r) + 4;
      this.list.push(h);
    }
    return this;
  },
  // the chunks in view and within far, nearest first (an insertion sort: the order hardly changes frame to frame)
  draw(g3, ex, ez, far, detailK) {
    const o = this.order; let k = 0;
    for (let i = 0; i < this.list.length; i++) { const c = this.list[i]; c.d = Math.sqrt((c.x - ex) * (c.x - ex) + (c.z - ez) * (c.z - ez)) - c.r; if (c.d < far && g3.sees(c.x, c.y, c.z, c.r)) o[k++] = c; }
    for (let i = 1; i < k; i++) { const e = o[i]; let j = i - 1; while (j >= 0 && o[j].d > e.d) { o[j + 1] = o[j]; j--; } o[j + 1] = e; }
    for (let i = 0; i < k; i++) {
      const c = o[i];
      if (this.baked) { g3.still(c.base); if (c.detail && c.d < far * (detailK == null ? 1 : detailK)) g3.still(c.detail); continue; }
      g3.lit(c.base, null, 1, 1, 1, 0);
      if (c.detail && c.d < far * (detailK == null ? 1 : detailK)) g3.lit(c.detail, null, 1, 1, 1, 0);
      if (c.glow) g3.lit(c.glow, null, 1, 1, 1, 1);
    }
    return k;
  },
  free() { if (this.g3) for (const c of this.list) { this.g3.free(c.base); this.g3.free(c.detail); this.g3.free(c.glow); } this.list.length = 0; this.order.length = 0; }
};

// ---------------------------------------------------------------- a world too big to hold at once (Stream): its still
// things in square chunks that are made as the eye comes near and given back as it leaves, so the memory used is the
// neighbourhood's, never the world's. A chunk is one mesh with its light baked in (GL.still: one call), built in the two
// meshes the stream keeps for all of them, a step a frame, so that no frame carries a whole chunk's making.
// o: { cell: a chunk's side; near: chunks kept each way from the eye's (2: a 5 × 5 block); keep: how many more before
//   one is given back (1);
//   open(c): a chunk comes into being (c.ix, c.iz, c.x0, c.z0, c.x1, c.z1; c.data is the game's to fill: what stands
//     there, what's in the way), close(c): it goes;
//   build(c, base, glow, step) → true when its meshes are built (step 0, 1, …: a part at a time; glow: what lights itself);
//   light, shade, sky: Mesh.light's (the sun and the sky's share), verts: vertices lit a frame (1600) }
// update(g3, x, z): each frame, one step of whatever is being made (the nearest chunk missing, or one that changed);
// fill(g3, x, z): everything near made now (as a world is entered, behind its fade); draw(g3, x, z, far): what's in
// view, nearest first, returns how many; remake(x, z): the chunk there is built again (a tree felled, a rock mined),
// its old mesh drawn until the new one is ready; at(x, z): the chunk there, if it's open; free(): all of it given back.
function Stream(o) {
  this.o = o; this.cell = o.cell || 32; this.near = o.near == null ? 2 : o.near; this.keep = o.keep == null ? 1 : o.keep;
  this.map = new Map(); this.list = []; this.order = []; this.job = null; this.base = new Mesh(4096); this.glow = new Mesh(512);
  this.g3 = null; this.cx = 1e9; this.cz = 1e9; this.made = 0; this.steps = 0; this.dirty = [];
}
Stream.prototype = {
  key(ix, iz) { return (iz + 2048) * 4096 + ix + 2048; },
  at(x, z) { return this.map.get(this.key(Math.floor(x / this.cell), Math.floor(z / this.cell))) || null; },
  chunk(ix, iz, blank) {
    const c = { ix, iz, x0: ix * this.cell, z0: iz * this.cell, x1: (ix + 1) * this.cell, z1: (iz + 1) * this.cell, h: null, state: 0, step: 0, d: 0, x: 0, y: 0, z: 0, r: 0, data: null, again: false };
    this.map.set(this.key(ix, iz), c); this.list.push(c);
    if (blank) { c.state = 4; c.blank = true; } else if (this.o.open) this.o.open(c);
    return c;
  },
  // one step of the chunk being made: its building (the game's, a part a call), its light (some vertices a call), then
  // onto the GPU. True when that chunk is done.
  work(g3, c, all) {
    const o = this.o, base = this.base, glow = this.glow;
    if (c.state === 0) { base.reset(); glow.reset(); c.state = 1; c.step = 0; }
    do {
      if (c.state === 1) { if (o.build(c, base, glow, c.step++)) c.state = 2; }
      else if (c.state === 2) {
        if (o.light) { const n = base.n, upto = all ? n : Math.min(n, (base.lit || 0) + (o.verts || 1600)); base.n = upto; base.light(o.light, o); base.n = n; if (upto < n) continue; }
        base.add(glow, true); c.state = 3;
      } else {
        const old = c.h; c.h = base.n ? g3.upload(base) : null; if (old) g3.free(old);
        if (c.h) { c.x = c.h.x; c.y = c.h.y; c.z = c.h.z; c.r = c.h.r + 2; }
        c.state = 4; this.made++; this.steps++;
        return true;
      }
      this.steps++;
    } while (all);
    return false;
  },
  next(ix, iz) {                                     // what to make next: a chunk that changed, else the nearest one missing
    while (this.dirty.length) { const c = this.dirty.shift(); if (this.map.get(this.key(c.ix, c.iz)) === c) { c.again = false; c.state = 0; return c; } }
    const n = this.near;
    for (;;) {
      let best = null, bd = 1e9, bx = 0, bz = 0;
      for (let dz = -n; dz <= n; dz++) for (let dx = -n; dx <= n; dx++) {
        const c = this.map.get(this.key(ix + dx, iz + dz)); if (c && c.state === 4) continue;
        const d = dx * dx + dz * dz; if (d < bd) { bd = d; best = c || null; bx = ix + dx; bz = iz + dz; }
      }
      if (bd > 1e8) return null;
      if (best) return best;
      if (this.o.has && !this.o.has(bx, bz)) { this.chunk(bx, bz, true); continue; }   // (outside the world: nothing to make there)
      return this.chunk(bx, bz);
    }
  },
  update(g3, x, z) {
    this.g3 = g3;
    const ix = Math.floor(x / this.cell), iz = Math.floor(z / this.cell);
    if (!this.job) { if (ix !== this.cx || iz !== this.cz || this.dirty.length || this.more) { this.job = this.next(ix, iz); this.more = !!this.job; } }
    if (this.job && this.work(g3, this.job, false)) this.job = null;
    if (ix !== this.cx || iz !== this.cz) {            // moved on a chunk: what's far behind is given back
      this.cx = ix; this.cz = iz; this.more = true;
      const far = this.near + this.keep;
      for (let i = this.list.length - 1; i >= 0; i--) { const c = this.list[i]; if (Math.abs(c.ix - ix) > far || Math.abs(c.iz - iz) > far) this.drop(i); }
    }
  },
  drop(i) {
    const c = this.list[i]; if (this.job === c) this.job = null;
    if (c.h && this.g3) this.g3.free(c.h); c.h = null;
    if (this.o.close && !c.blank) this.o.close(c);
    this.map.delete(this.key(c.ix, c.iz)); this.list[i] = this.list[this.list.length - 1]; this.list.pop();
  },
  fill(g3, x, z) {
    this.g3 = g3; const ix = Math.floor(x / this.cell), iz = Math.floor(z / this.cell);
    if (this.job) { this.work(g3, this.job, true); this.job = null; }
    for (let c = this.next(ix, iz), n = 0; n < 400; c = this.next(ix, iz), n++) { if (c) this.work(g3, c, true); else if (!this.pending(ix, iz)) break; }
    this.cx = ix; this.cz = iz; this.more = false;
    const far = this.near + this.keep;
    for (let i = this.list.length - 1; i >= 0; i--) { const c = this.list[i]; if (Math.abs(c.ix - ix) > far || Math.abs(c.iz - iz) > far) this.drop(i); }
  },
  pending(ix, iz) { const n = this.near; for (let dz = -n; dz <= n; dz++) for (let dx = -n; dx <= n; dx++) { const c = this.map.get(this.key(ix + dx, iz + dz)); if (!c || c.state !== 4) return true; } return this.dirty.length > 0; },
  remake(x, z) { const c = this.at(x, z); if (c && !c.again && !c.blank) { c.again = true; this.dirty.push(c); } },
  draw(g3, ex, ez, far) {
    const o = this.order; let k = 0;
    for (let i = 0; i < this.list.length; i++) { const c = this.list[i]; if (!c.h) continue; c.d = Math.sqrt((c.x - ex) * (c.x - ex) + (c.z - ez) * (c.z - ez)) - c.r; if (c.d < far && g3.sees(c.x, c.y, c.z, c.r)) o[k++] = c; }
    for (let i = 1; i < k; i++) { const e = o[i]; let j = i - 1; while (j >= 0 && o[j].d > e.d) { o[j + 1] = o[j]; j--; } o[j + 1] = e; }
    for (let i = 0; i < k; i++) g3.still(o[i].h);
    return k;
  },
  // the GPU's side given back (the picture is being made anew: another renderer, a lost context): the chunks stay open
  // and are built again as update() or fill() comes to them
  unload() { for (const c of this.list) { if (c.h && this.g3) this.g3.free(c.h); c.h = null; c.state = 0; } this.job = null; this.dirty.length = 0; this.cx = 1e9; this.more = true; },
  free() { for (let i = this.list.length - 1; i >= 0; i--) this.drop(i); this.job = null; this.dirty.length = 0; this.cx = 1e9; }
};

// ---------------------------------------------------------------- land: ground with height over a square world (coasts,
// islands, hills, a gorge's walls), a height at each corner of an n × n grid. The GPU draws it as chunks of flat-lit
// triangles where it's near or above the water; the 2D renderer has it painted into the ground's picture, shaded by
// its slopes, with its banks stood up where it leaves the water (banks()); anything can ask its height (to float, or to
// bump into the shore).
function Land(size, n, base) {
  this.size = size; this.n = n; this.N = n + 1; this.cell = size / n; this.half = size / 2; this.jit = 0.04;
  this.h = new Float32Array(this.N * this.N).fill(base == null ? -4 : base);
}
Land.prototype = {
  fill(fn) {                                         // fn(x, z, now) → the height at each corner
    const N = this.N, c = this.cell, h = this.h;
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const k = j * N + i; h[k] = fn(-this.half + i * c, -this.half + j * c, h[k]); }
    return this;
  },
  at(x, z) {                                         // the height at x z, smoothly between the corners (past the edge: the edge's)
    const n = this.n, N = this.N, h = this.h;
    let fx = (x + this.half) / this.cell, fz = (z + this.half) / this.cell;
    fx = fx < 0 ? 0 : fx > n ? n : fx; fz = fz < 0 ? 0 : fz > n ? n : fz;
    let i = fx | 0, j = fz | 0; if (i >= n) i = n - 1; if (j >= n) j = n - 1;
    const tx = fx - i, tz = fz - j, k = j * N + i, a = h[k], b = h[k + 1], c = h[k + N], d = h[k + N + 1];
    return a + (b - a) * tx + (c - a) * tz + (a - b - c + d) * tx * tz;
  },
  slope(x, z, out) {                                 // which way it rises at x z: out = [rise a unit along x, along z]
    const e = this.cell * 0.5;
    out[0] = (this.at(x + e, z) - this.at(x - e, z)) / (2 * e); out[1] = (this.at(x, z + e) - this.at(x, z - e)) / (2 * e);
    return out;
  },
  // each cell's two triangles (split along the diagonal that follows the ground): corners, and a colour from
  // col(height, steepness: 0 flat … 1 a wall, x, z); fn(ax, ay, az, bx, by, bz, cx, cy, cz, col, nx, ny, nz) for every
  // cell with a corner above water - under (the shore carries on under the sea)
  each(col, water, under, fn) {
    const N = this.N, h = this.h, c = this.cell, lo = (water || 0) - (under == null ? 2 : under);
    const tri = (ax, ay, az, bx, by, bz, cx, cy, cz) => {
      const ux = bx - ax, uy = by - ay, uz = bz - az, vx = cx - ax, vy = cy - ay, vz = cz - az;
      let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const l = Math.hypot(nx, ny, nz) || 1;
      nx /= l; ny /= l; nz /= l; if (ny < 0) { nx = -nx; ny = -ny; nz = -nz; }
      fn(ax, ay, az, bx, by, bz, cx, cy, cz, col((ay + by + cy) / 3, 1 - ny, (ax + bx + cx) / 3, (az + bz + cz) / 3), nx, ny, nz);
    };
    for (let j = 0; j < this.n; j++) for (let i = 0; i < this.n; i++) {
      const k = j * N + i, a = h[k], b = h[k + 1], d = h[k + N], e = h[k + N + 1];
      if (a < lo && b < lo && d < lo && e < lo) continue;
      const x0 = -this.half + i * c, z0 = -this.half + j * c, x1 = x0 + c, z1 = z0 + c;
      if (Math.abs(a - e) <= Math.abs(b - d)) { tri(x0, a, z0, x1, b, z0, x1, e, z1); tri(x0, a, z0, x1, e, z1, x0, d, z1); }
      else { tri(x0, a, z0, x1, b, z0, x0, d, z1); tri(x1, b, z0, x1, e, z1, x0, d, z1); }
    }
  },
  // The triangles of the cells i0 … i1 - 1 across and j0 … j1 - 1 down, into one mesh (a chunk of a world too big to
  // build whole: see Stream), coloured by col(height, steepness, x, z) as each() does. cellOf(x) is the cell a place is in.
  // o.soft: shaded smooth (soft()), {steep, jit} or true.
  part(m, i0, j0, i1, j1, col, o) {
    const N = this.N, h = this.h, c = this.cell, jit = m.jit; m.at(0, 0, 0); m.jit = this.jit;
    i0 = Math.max(0, i0); j0 = Math.max(0, j0); i1 = Math.min(this.n, i1); j1 = Math.min(this.n, j1);
    if (o && o.soft && i1 > i0 && j1 > j0) { this.soft(m, i0, j0, i1, j1, col, o.soft === true ? {} : o.soft); m.jit = jit; return m; }
    for (let j = j0; j < j1; j++) for (let i = i0; i < i1; i++) {
      const k = j * N + i, a = h[k], b = h[k + 1], d = h[k + N], e = h[k + N + 1], x0 = -this.half + i * c, z0 = -this.half + j * c, x1 = x0 + c, z1 = z0 + c;
      if (Math.abs(a - e) <= Math.abs(b - d)) { this.tri1(m, x0, a, z0, x1, b, z0, x1, e, z1, col); this.tri1(m, x0, a, z0, x1, e, z1, x0, d, z1, col); }
      else { this.tri1(m, x0, a, z0, x1, b, z0, x0, d, z1, col); this.tri1(m, x1, b, z0, x1, e, z1, x0, d, z1, col); }
    }
    m.jit = jit; return m;
  },
  // The same triangles as part()'s, the same corners in the same places (on() is still the ground as drawn, and there
  // are no more of them), shaded smooth: each corner has its own normal, from the heights round it, and its own colour,
  // col() at the corner made a little uneven by where it is. The light then rolls across the ground instead of breaking
  // at every triangle, and two chunks that share a corner give it the same light and colour. A triangle steeper than
  // o.steep (0.5: as steep as col()'s rock) keeps its flat face: a cliff stays cut. Costs nothing a frame; to build,
  // one col() a corner instead of one a triangle (fewer).
  soft(m, i0, j0, i1, j1, col, o) {
    const N = this.N, n = this.n, h = this.h, c = this.cell, half = this.half, W = i1 - i0 + 1, K = W * (j1 - j0 + 1);
    const jit = o.jit == null ? this.jit : o.jit, steep = o.steep == null ? 0.5 : o.steep, g0 = m.glow;
    if (!this.sc || this.sc.length < K * 6) { this.sc = new Float32Array(K * 6); this.sg = new Uint8Array(K); }
    const S = this.sc, G = this.sg;
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const k = j * N + i, q = (j - j0) * W + (i - i0), x = -half + i * c, z = -half + j * c;
      const dx = (h[i < n ? k + 1 : k] - h[i > 0 ? k - 1 : k]) / (c * ((i < n) + (i > 0))), dz = (h[j < n ? k + N : k] - h[j > 0 ? k - N : k]) / (c * ((j < n) + (j > 0)));
      const l = Math.sqrt(dx * dx + 1 + dz * dz), ny = 1 / l, cc = col(h[k], 1 - ny, x, z);
      let a = Math.imul(i + 7919, 73856093) ^ Math.imul(j + 104729, 19349663); a = Math.imul(a ^ (a >>> 13), 0x5bd1e995); a ^= a >>> 15;
      const kk = 1 + (((a >>> 0) / 4294967296) * 2 - 1) * jit;
      S[q * 6] = -dx / l; S[q * 6 + 1] = ny; S[q * 6 + 2] = -dz / l;
      S[q * 6 + 3] = Math.min(255, ((cc >> 16) & 255) * kk); S[q * 6 + 4] = Math.min(255, ((cc >> 8) & 255) * kk); S[q * 6 + 5] = Math.min(255, (cc & 255) * kk);
      G[q] = m.glow || 0;                            // (col() may say a corner is a light of its own: WYRD's fen pools)
    }
    const put = (i, j) => { const q = (j - j0) * W + (i - i0), s = q * 6; m.put(-half + i * c, h[j * N + i], -half + j * c, S[s], S[s + 1], S[s + 2], S[s + 3] | 0, S[s + 4] | 0, S[s + 5] | 0, m.alpha, G[q]); };
    const tri = (ai, aj, bi, bj, ci, cj) => {
      const ax = ai * c, ay = h[aj * N + ai], az = aj * c, ux = bi * c - ax, uy = h[bj * N + bi] - ay, uz = bj * c - az, vx = ci * c - ax, vy = h[cj * N + ci] - ay, vz = cj * c - az;
      let ny = uz * vx - ux * vz; const nx = uy * vz - uz * vy, nz = ux * vy - uy * vx, len = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1;
      if (1 - Math.abs(ny) / len > steep) {          // a cliff: flat, as part() makes it
        m.jit = this.jit; this.tri1(m, -half + ai * c, ay, -half + aj * c, -half + bi * c, h[bj * N + bi], -half + bj * c, -half + ci * c, h[cj * N + ci], -half + cj * c, col); return;
      }
      m.room(3); put(ai, aj);
      if (ny > 0) { put(bi, bj); put(ci, cj); } else { put(ci, cj); put(bi, bj); }   // (wound to face up, as tri() winds it)
    };
    for (let j = j0; j < j1; j++) for (let i = i0; i < i1; i++) {
      const k = j * N + i, a = h[k], b = h[k + 1], d = h[k + N], e = h[k + N + 1];
      if (Math.abs(a - e) <= Math.abs(b - d)) { tri(i, j, i + 1, j, i + 1, j + 1); tri(i, j, i + 1, j + 1, i, j + 1); }
      else { tri(i, j, i + 1, j, i, j + 1); tri(i + 1, j, i + 1, j + 1, i, j + 1); }
    }
    m.glow = g0; return m;
  },
  tri1(m, ax, ay, az, bx, by, bz, cx, cy, cz, col) {
    const ux = bx - ax, uy = by - ay, uz = bz - az, vx = cx - ax, vy = cy - ay, vz = cz - az;
    let ny = uz * vx - ux * vz; const nx = uy * vz - uz * vy, nz = ux * vy - uy * vx, l = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1; ny = Math.abs(ny) / l;
    const mx = (ax + bx + cx) / 3, mz = (az + bz + cz) / 3;
    m.tri(ax, ay, az, bx, by, bz, cx, cy, cz, col((ay + by + cy) / 3, 1 - ny, mx, mz), mx, Math.min(ay, by, cy) - 10, mz);
  },
  cellOf(x) { return Math.floor((x + this.half) / this.cell); },
  // The ground's height at x z as it's drawn: on the cell's own two triangles. (`at` is smooth between the corners and
  // can lie a hand over or under them.) For what's laid on the ground: a shadow, a flagstone, a pool of light.
  on(x, z) {
    const c = this.cell, n = this.n, N = this.N, h = this.h, fx = (x + this.half) / c, fz = (z + this.half) / c;
    const i = Math.max(0, Math.min(n - 1, Math.floor(fx))), j = Math.max(0, Math.min(n - 1, Math.floor(fz))), u = Math.max(0, Math.min(1, fx - i)), v = Math.max(0, Math.min(1, fz - j));
    const k = j * N + i, a = h[k], b = h[k + 1], d = h[k + N], e = h[k + N + 1];
    if (Math.abs(a - e) <= Math.abs(b - d)) return u >= v ? a + (b - a) * u + (e - b) * v : a + (e - d) * u + (d - a) * v;
    return u + v <= 1 ? a + (b - a) * u + (d - a) * v : e + (d - e) * (1 - u) + (b - e) * (1 - v);
  },
  // The ground's normal at x z as soft() shades it: each corner's own (from the heights round it), blended between the
  // corners. Into out [x, y, z]. For what's laid on soft ground, to be lit as the ground under it is (Kit.lay's norm).
  norm(x, z, out) {
    const c = this.cell, n = this.n, N = this.N, h = this.h, fx = (x + this.half) / c, fz = (z + this.half) / c;
    const i = Math.max(0, Math.min(n - 1, Math.floor(fx))), j = Math.max(0, Math.min(n - 1, Math.floor(fz))), u = Math.max(0, Math.min(1, fx - i)), v = Math.max(0, Math.min(1, fz - j));
    let nx = 0, nz = 0;
    for (let q = 0; q < 4; q++) {
      const ii = i + (q & 1), jj = j + (q >> 1), k = jj * N + ii, w = ((q & 1) ? u : 1 - u) * ((q >> 1) ? v : 1 - v);
      nx += w * (h[ii < n ? k + 1 : k] - h[ii > 0 ? k - 1 : k]) / (c * ((ii < n) + (ii > 0)));
      nz += w * (h[jj < n ? k + N : k] - h[jj > 0 ? k - N : k]) / (c * ((jj < n) + (jj > 0)));
    }
    const l = Math.sqrt(nx * nx + 1 + nz * nz); out[0] = -nx / l; out[1] = 1 / l; out[2] = -nz / l;
    return out;
  },
  // The cells of high ground with no drop near them: a plateau behind its cliffs, the top of a tableland. From low down
  // (on the water, on a road below) nothing of them shows but a far rise now and then, yet they can be most of a land's
  // triangles. o {above: only ground higher than this (6), drop: how much lower anything within `near` cells may be (4,
  // 3)}. Returns a mark for each cell (n × n).
  inner(o) {
    o = o || {}; const n = this.n, N = this.N, h = this.h, above = o.above == null ? 6 : o.above, drop = o.drop == null ? 4 : o.drop, R = o.near || 3;
    const v = new Uint8Array(N * N);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const hh = h[j * N + i]; if (hh < above) continue;
      let ok = 1;
      for (let dj = -R; dj <= R && ok; dj++) for (let di = -R; di <= R; di++) { const x = i + di, z = j + dj; if (x < 0 || z < 0 || x > n || z > n) continue; if (h[z * N + x] < hh - drop) { ok = 0; break; } }
      v[j * N + i] = ok;
    }
    const out = new Uint8Array(n * n);
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) out[j * n + i] = v[j * N + i] & v[j * N + i + 1] & v[(j + 1) * N + i] & v[(j + 1) * N + i + 1];
    return out;
  },
  // its triangles into chunks (Chunks: one mesh a chunk, layer "base" unless said), faceted like everything else.
  // o {coarse: a mark for each cell (inner()): where a whole square of 8, 6, 4 or 3 cells a side is marked, the square
  // is two big triangles with a skirt round them (to hide where they don't quite meet the finer ground) in place of
  // 128, 72, 32 or 18;
  // under: how far below the water a cell's highest corner may be and still be built (2; less where the water hides
  // what's under it anyway, or shows it: a bed of shallows built as triangles is most of a map's)}
  mesh(chunks, col, water, layer, o) {
    const mark = o && o.coarse, n = this.n, N = this.N, h = this.h, c = this.cell, done = mark ? new Uint8Array(n * n) : null;
    const tri = (ax, ay, az, bx, by, bz, cx, cy, cz, k) => {
      const m = chunks.mesh((ax + bx + cx) / 3, (az + bz + cz) / 3, layer), jit = m.jit;
      m.at(0, 0, 0); m.jit = this.jit;
      m.tri(ax, ay, az, bx, by, bz, cx, cy, cz, k, (ax + bx + cx) / 3, Math.min(ay, by, cy) - 10, (az + bz + cz) / 3);
      m.jit = jit;
    };
    if (mark) {
      // the biggest squares of marked cells, wherever they fall (8, 6, 4, then 3 cells a side); a side shared whole with
      // a square of the same size needs no skirt (the two meet along one straight edge)
      const blk = new Int32Array(n * n).fill(-1), list = [];
      for (const B of [8, 6, 4, 3]) for (let j = 0; j + B <= n; j++) for (let i = 0; i + B <= n; i++) {
        let all = 1; for (let dj = 0; dj < B && all; dj++) for (let di = 0; di < B; di++) if (!mark[(j + dj) * n + i + di] || done[(j + dj) * n + i + di]) { all = 0; break; }
        if (!all) continue;
        for (let dj = 0; dj < B; dj++) for (let di = 0; di < B; di++) { done[(j + dj) * n + i + di] = 1; blk[(j + dj) * n + i + di] = list.length; }
        list.push([i, j, B]);
      }
      const same = (i, j, B, ci, cj, along) => { if (ci < 0 || cj < 0 || ci >= n || cj >= n) return false; const q = blk[cj * n + ci]; if (q < 0) return false; const L = list[q]; return L[2] === B && (along ? L[0] === i : L[1] === j); };
      for (const [i, j, B] of list) {
        const x0 = -this.half + i * c, z0 = -this.half + j * c, x1 = x0 + B * c, z1 = z0 + B * c;
        const a = h[j * N + i], b = h[j * N + i + B], d = h[(j + B) * N + i], e = h[(j + B) * N + i + B], k = col((a + b + d + e) / 4, 0, (x0 + x1) / 2, (z0 + z1) / 2), sk = B * 0.8;
        tri(x0, a, z0, x1, b, z0, x1, e, z1, k); tri(x0, a, z0, x1, e, z1, x0, d, z1, k);
        if (!same(i, j, B, i, j - 1, true)) { tri(x0, a, z0, x0, a - sk, z0, x1, b - sk, z0, k); tri(x0, a, z0, x1, b - sk, z0, x1, b, z0, k); }
        if (!same(i, j, B, i + B, j, false)) { tri(x1, b, z0, x1, b - sk, z0, x1, e - sk, z1, k); tri(x1, b, z0, x1, e - sk, z1, x1, e, z1, k); }
        if (!same(i, j, B, i, j + B, true)) { tri(x1, e, z1, x1, e - sk, z1, x0, d - sk, z1, k); tri(x1, e, z1, x0, d - sk, z1, x0, d, z1, k); }
        if (!same(i, j, B, i - 1, j, false)) { tri(x0, d, z1, x0, d - sk, z1, x0, a - sk, z0, k); tri(x0, d, z1, x0, a - sk, z0, x0, a, z0, k); }
      }
    }
    const under = o && o.under != null ? o.under : 2, lo = (water || 0) - under;
    this.each(col, water, under, (ax, ay, az, bx, by, bz, cx, cy, cz, k) => {
      if (o && o.under != null && ay < lo && by < lo && cy < lo) return;   // (a cell's other half, wholly under the water)
      if (done) { const i = Math.min(n - 1, Math.floor(((ax + bx + cx) / 3 + this.half) / c)), j = Math.min(n - 1, Math.floor(((az + bz + cz) / 3 + this.half) / c)); if (done[j * n + i]) return; }
      tri(ax, ay, az, bx, by, bz, cx, cy, cz, k);
    });
    return this;
  },
  // painted into a picture of the world from above (g: its 2D context, k: its pixels a world unit, its 0 0 at the world's
  // corner): ground above the water in its colours, lit on its slopes by sun (towards it: [x, y, z]); under the water
  // a wash of shallow ("#rrggbb" or 0xrrggbb) that fades out by `depth` down. noGround: the shallows alone (where the
  // GPU draws the ground itself)
  paint(g, k, col, sun, water, shallow, depth, noGround) {
    const W = g.canvas.width, H = g.canvas.height, img = g.getImageData(0, 0, W, H), d8 = img.data, w = water || 0, dp = depth || 4;
    const sl = Math.hypot(sun[0], sun[1], sun[2]), s0 = sun[0] / sl, s1 = sun[1] / sl, s2 = sun[2] / sl, sh = hexRGB(shallow);
    // the ground: each triangle filled (a pixel's centre inside it), lit as the GPU would light it
    if (!noGround) this.each(col, w, 0, (ax, ay, az, bx, by, bz, cx, cy, cz, c, nx, ny, nz) => {
      if (ay < w && by < w && cy < w) return;
      const L = 0.62 + 0.5 * Math.max(0, nx * s0 + ny * s1 + nz * s2), r = Math.min(255, ((c >> 16) & 255) * L) | 0, gg = Math.min(255, ((c >> 8) & 255) * L) | 0, b = Math.min(255, (c & 255) * L) | 0;
      const X0 = Math.max(0, Math.floor((Math.min(ax, bx, cx) + this.half) * k)), X1 = Math.min(W - 1, Math.ceil((Math.max(ax, bx, cx) + this.half) * k));
      const Z0 = Math.max(0, Math.floor((Math.min(az, bz, cz) + this.half) * k)), Z1 = Math.min(H - 1, Math.ceil((Math.max(az, bz, cz) + this.half) * k));
      const den = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz) || 1;
      for (let pz = Z0; pz <= Z1; pz++) for (let px_ = X0; px_ <= X1; px_++) {
        const x = (px_ + 0.5) / k - this.half, z = (pz + 0.5) / k - this.half;
        const l1 = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / den, l2 = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / den, l3 = 1 - l1 - l2;
        if (l1 < -1e-6 || l2 < -1e-6 || l3 < -1e-6) continue;
        const o = (pz * W + px_) * 4;
        if (l1 * ay + l2 * by + l3 * cy < w) continue;   // (this pixel's under the water: the wash, below)
        d8[o] = r; d8[o + 1] = gg; d8[o + 2] = b;
      }
    });
    // the shallows: pixel by pixel from the height under each, in the cells that have some (not open water, nor dry land)
    const N = this.N, h = this.h, cp = this.cell * k;
    for (let j = 0; j < this.n; j++) for (let i = 0; i < this.n; i++) {
      const q = j * N + i, a0 = h[q], b0 = h[q + 1], c0 = h[q + N], d0 = h[q + N + 1];
      if (Math.max(a0, b0, c0, d0) < w - dp || Math.min(a0, b0, c0, d0) >= w) continue;
      const X0 = Math.max(0, Math.floor(i * cp)), X1 = Math.min(W, Math.ceil((i + 1) * cp)), Z0 = Math.max(0, Math.floor(j * cp)), Z1 = Math.min(H, Math.ceil((j + 1) * cp));
      for (let pz = Z0; pz < Z1; pz++) for (let px_ = X0; px_ < X1; px_++) {
        const hh = this.at((px_ + 0.5) / k - this.half, (pz + 0.5) / k - this.half);
        if (hh >= w || hh < w - dp) continue;
        const a = (1 - (w - hh) / dp) * 0.8, o = (pz * W + px_) * 4;
        d8[o] += (sh[0] - d8[o]) * a; d8[o + 1] += (sh[1] - d8[o + 1]) * a; d8[o + 2] += (sh[2] - d8[o + 2]) * a;
      }
    }
    g.putImageData(img, 0, 0);
  },
  // where it leaves the water, stood up for the 2D renderer: a list of banks, each from two points on the waterline up to
  // the ground a cell inland ({ax, az, bx, bz, ah, bh, x2..: the tops, nx nz: facing out, col}), found on the grid
  banks(col, water) {
    const N = this.N, h = this.h, c = this.cell, w = water || 0, out = [], P = [];
    const cut = (x0, z0, h0, x1, z1, h1) => { const t = (w - h0) / (h1 - h0); P.push(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t); };
    for (let j = 0; j < this.n; j++) for (let i = 0; i < this.n; i++) {
      const k = j * N + i, a = h[k], b = h[k + 1], d = h[k + N], e = h[k + N + 1];
      const up = (a >= w) + (b >= w) + (d >= w) + (e >= w); if (up === 0 || up === 4) continue;
      const x0 = -this.half + i * c, z0 = -this.half + j * c, x1 = x0 + c, z1 = z0 + c;
      P.length = 0;                                    // where the waterline crosses the cell's sides (marching squares)
      if ((a >= w) !== (b >= w)) cut(x0, z0, a, x1, z0, b);
      if ((b >= w) !== (e >= w)) cut(x1, z0, b, x1, z1, e);
      if ((e >= w) !== (d >= w)) cut(x1, z1, e, x0, z1, d);
      if ((d >= w) !== (a >= w)) cut(x0, z1, d, x0, z0, a);
      for (let q = 0; q + 3 < P.length; q += 4) {
        const ax = P[q], az = P[q + 1], bx = P[q + 2], bz = P[q + 3], mx = (ax + bx) / 2, mz = (az + bz) / 2;
        let nx = -(bz - az), nz = bx - ax; const l = Math.hypot(nx, nz) || 1; nx /= l; nz /= l;
        if (this.at(mx + nx * c * 0.5, mz + nz * c * 0.5) > this.at(mx - nx * c * 0.5, mz - nz * c * 0.5)) { nx = -nx; nz = -nz; }   // (facing the water)
        const ix = -nx * c, iz = -nz * c, ah = Math.max(0.4, this.at(ax + ix, az + iz)), bh = Math.max(0.4, this.at(bx + ix, bz + iz));
        out.push({ ax, az, bx, bz, ah, bh, tx: ix, tz: iz, x: mx, z: mz, nx, nz, col: col((ah + bh) / 2, Math.min(1, Math.max(ah, bh) / c / 1.5), mx, mz) });
      }
    }
    return out;
  }
};

// ---------------------------------------------------------------- trails behind moving things (wakes, light trails, tyre
// marks): a point every so often; drawn as a ribbon (3D) or spots (2D)
function Trail(n, every) { this.max = n || 22; this.every = every || 0.06; this.p = new Float32Array(this.max * 3); this.n = 0; this.t = 0; }
Trail.prototype = {
  step(dt, x, z, strength) {
    this.t -= dt; if (this.t > 0) return;
    this.t = this.every; const p = this.p, n = Math.min(this.n + 1, this.max);
    for (let k = n - 1; k > 0; k--) { p[k * 3] = p[k * 3 - 3]; p[k * 3 + 1] = p[k * 3 - 2]; p[k * 3 + 2] = p[k * 3 - 1]; }
    p[0] = x; p[1] = z; p[2] = strength; this.n = n;
  },
  clear() { this.n = 0; },
  // into a mesh (a dynamic one, drawn with glow()): flat on the ground at y, widening w0 + i·dw, alpha from strength
  ribbon(m, y, col, w0, dw, alpha, add) {            // (add: 127 when it's light, for GL.fx)
    const p = this.p, r = (col >> 16) & 255, g = (col >> 8) & 255, b = col & 255, e = add || 0, S = m.s; S[1] = y;
    for (let i = 0; i + 1 < this.n; i++) {
      const ax = p[i * 3], az = p[i * 3 + 1], bx = p[i * 3 + 3], bz = p[i * 3 + 4];
      let dx = bx - ax, dz = bz - az; const l = Math.sqrt(dx * dx + dz * dz) || 1; dx /= l; dz /= l;
      const wa = w0 + i * dw, wb = w0 + (i + 1) * dw;
      const aa = U.clamp((1 - i / this.max) * p[i * 3 + 2] * alpha, 0, 255) | 0, ab = U.clamp((1 - (i + 1) / this.max) * p[i * 3 + 5] * alpha, 0, 255) | 0;
      if (m.n + 6 > m.cap) return;
      S[0] = ax - dz * wa; S[2] = az + dx * wa; m.v(r, g, b, aa, e); S[0] = bx - dz * wb; S[2] = bz + dx * wb; m.v(r, g, b, ab, e); S[0] = bx + dz * wb; S[2] = bz - dx * wb; m.v(r, g, b, ab, e);
      S[0] = ax - dz * wa; S[2] = az + dx * wa; m.v(r, g, b, aa, e); S[0] = bx + dz * wb; S[2] = bz - dx * wb; m.v(r, g, b, ab, e); S[0] = ax + dz * wa; S[2] = az - dx * wa; m.v(r, g, b, aa, e);
    }
  },
  // a wake on water, into a mesh for GL.fx: two arms that spread (bright at their outer edge, fading inwards) and the
  // churned water between them just behind; w0 + i·dw each arm's distance out, alpha from strength, add: 127 for light
  wake(m, y, col, w0, dw, alpha, add) {
    const p = this.p, r = (col >> 16) & 255, g = (col >> 8) & 255, b = col & 255, e = add || 0, N = this.max, S = m.s; S[1] = y;
    for (let i = 0; i + 1 < this.n; i++) {
      if (m.n + 18 > m.cap) return;
      const ax = p[i * 3], az = p[i * 3 + 1], bx = p[i * 3 + 3], bz = p[i * 3 + 4];
      let dx = bx - ax, dz = bz - az; const l = Math.sqrt(dx * dx + dz * dz) || 1; dx /= l; dz /= l;
      const wa = w0 + i * dw, wb = w0 + (i + 1) * dw, ia = wa * 0.45, ib = wb * 0.45, fa = 1 - i / N, fb = 1 - (i + 1) / N;
      const aa = U.clamp(fa * fa * p[i * 3 + 2] * alpha, 0, 255) | 0, ab = U.clamp(fb * fb * p[i * 3 + 5] * alpha, 0, 255) | 0, ca = i < 7 ? aa * (1 - i / 7) * 0.55 | 0 : 0, cb = i < 6 ? ab * (1 - (i + 1) / 7) * 0.55 | 0 : 0;
      for (let sd = -1; sd <= 1; sd += 2) {              // each arm: its outer edge, and in to nothing
        const ox = -dz * sd, oz = dx * sd;
        S[0] = ax + ox * wa; S[2] = az + oz * wa; m.v(r, g, b, aa, e); S[0] = bx + ox * wb; S[2] = bz + oz * wb; m.v(r, g, b, ab, e); S[0] = bx + ox * ib; S[2] = bz + oz * ib; m.v(r, g, b, 0, e);
        S[0] = ax + ox * wa; S[2] = az + oz * wa; m.v(r, g, b, aa, e); S[0] = bx + ox * ib; S[2] = bz + oz * ib; m.v(r, g, b, 0, e); S[0] = ax + ox * ia; S[2] = az + oz * ia; m.v(r, g, b, 0, e);
      }
      if (ca) {                                          // the churn down the middle
        const cw = 0.35 + i * 0.04;
        S[0] = ax - dz * cw; S[2] = az + dx * cw; m.v(r, g, b, ca, e); S[0] = bx - dz * cw; S[2] = bz + dx * cw; m.v(r, g, b, cb, e); S[0] = bx + dz * cw; S[2] = bz - dx * cw; m.v(r, g, b, cb, e);
        S[0] = ax - dz * cw; S[2] = az + dx * cw; m.v(r, g, b, ca, e); S[0] = bx + dz * cw; S[2] = bz - dx * cw; m.v(r, g, b, cb, e); S[0] = ax + dz * cw; S[2] = az - dx * cw; m.v(r, g, b, ca, e);
      }
    }
  },
  spots(flat, sprite, y, s0, ds, alpha, stride) {    // in 2D: soft spots along it
    for (let k = 1; k < this.n; k += stride || 2) {
      const a = (1 - k / this.max) * this.p[k * 3 + 2] * alpha; if (a < 0.05) continue;
      flat.sprite(sprite, this.p[k * 3], y, this.p[k * 3 + 1], s0 + k * ds, Math.min(1, a));
    }
  }
};

// ---------------------------------------------------------------- particles: a fixed pool (spray, sparks, dust, smoke)
function Particles(n) {
  this.max = n || 64; const F = () => new Float32Array(this.max);
  this.x = F(); this.y = F(); this.z = F(); this.vx = F(); this.vy = F(); this.vz = F(); this.life = F(); this.next = 0;
}
Particles.prototype = {
  emit(x, y, z, count, power, up) {
    for (let k = 0; k < count; k++) {
      const i = this.next++ % this.max, a = Math.random() * TAU, p = (0.4 + Math.random()) * power;
      this.x[i] = x; this.y[i] = y; this.z[i] = z; this.vx[i] = Math.cos(a) * p; this.vz[i] = Math.sin(a) * p;
      this.vy[i] = (up == null ? 2 : up) + Math.random() * 3 * power / 6; this.life[i] = 0.5 + Math.random() * 0.4;
    }
  },
  step(dt, gravity, floor) {
    for (let i = 0; i < this.max; i++) if (this.life[i] > 0) {
      this.life[i] -= dt; this.vy[i] -= (gravity == null ? 14 : gravity) * dt;
      this.x[i] += this.vx[i] * dt; this.y[i] += this.vy[i] * dt; this.z[i] += this.vz[i] * dt;
      if (this.y[i] < (floor || 0)) this.life[i] = 0;
    }
  },
  clear() { this.life.fill(0); },
  points(m, col) {                                   // into a dynamic mesh, drawn with glow(…, points)
    m.n = 0; const r = (col >> 16) & 255, g = (col >> 8) & 255, b = col & 255;
    const S = m.s;
    for (let i = 0; i < this.max; i++) if (this.life[i] > 0 && m.n < m.cap) { S[0] = this.x[i]; S[1] = this.y[i]; S[2] = this.z[i]; m.v(r, g, b, U.clamp(this.life[i] * 320, 0, 255) | 0, 0); }
  },
  sprites(flat, sprite, scale) { for (let i = 0; i < this.max; i++) if (this.life[i] > 0) flat.sprite(sprite, this.x[i], this.y[i], this.z[i], scale, Math.min(1, this.life[i] * 1.6)); }
};

// ---------------------------------------------------------------- what's written on the picture: a game's numbers, bars and
// maps, drawn in the game's own canvas. On a Pi 3 anything the page lays over the canvas (text, a bar, a see-through
// panel) is put together again by the browser at the TV's full size every frame, and that costs more than the game's
// whole picture; this costs one draw call. Letters are the 5×7 pixel font (Low2D's), in whole pixels, so they stay
// crisp at any size. Build a list (begin … end) when what's shown changes; the engine draws the list every frame, in
// either renderer.
const GLYPHS = {
  A: [14, 17, 17, 31, 17, 17, 17], B: [30, 17, 17, 30, 17, 17, 30], C: [14, 17, 16, 16, 16, 17, 14], D: [28, 18, 17, 17, 17, 18, 28],
  E: [31, 16, 16, 30, 16, 16, 31], F: [31, 16, 16, 30, 16, 16, 16], G: [14, 17, 16, 23, 17, 17, 15], H: [17, 17, 17, 31, 17, 17, 17],
  I: [14, 4, 4, 4, 4, 4, 14], J: [7, 2, 2, 2, 2, 18, 12], K: [17, 18, 20, 24, 20, 18, 17], L: [16, 16, 16, 16, 16, 16, 31],
  M: [17, 27, 21, 21, 17, 17, 17], N: [17, 17, 25, 21, 19, 17, 17], O: [14, 17, 17, 17, 17, 17, 14], P: [30, 17, 17, 30, 16, 16, 16],
  Q: [14, 17, 17, 17, 21, 18, 13], R: [30, 17, 17, 30, 20, 18, 17], S: [15, 16, 16, 14, 1, 1, 30], T: [31, 4, 4, 4, 4, 4, 4],
  U: [17, 17, 17, 17, 17, 17, 14], V: [17, 17, 17, 17, 17, 10, 4], W: [17, 17, 17, 21, 21, 21, 10], X: [17, 17, 10, 4, 10, 17, 17],
  Y: [17, 17, 10, 4, 4, 4, 4], Z: [31, 1, 2, 4, 8, 16, 31],
  "0": [14, 17, 19, 21, 25, 17, 14], "1": [4, 12, 4, 4, 4, 4, 14], "2": [14, 17, 1, 2, 4, 8, 31], "3": [31, 2, 4, 2, 1, 17, 14],
  "4": [2, 6, 10, 18, 31, 2, 2], "5": [31, 16, 30, 1, 1, 17, 14], "6": [6, 8, 16, 30, 17, 17, 14], "7": [31, 1, 2, 4, 8, 8, 8],
  "8": [14, 17, 17, 14, 17, 17, 14], "9": [14, 17, 17, 15, 1, 2, 12],
  ".": [0, 0, 0, 0, 0, 12, 12], ",": [0, 0, 0, 0, 12, 4, 8], ":": [0, 12, 12, 0, 12, 12, 0], ";": [0, 12, 12, 0, 12, 4, 8],
  "!": [4, 4, 4, 4, 4, 0, 4], "?": [14, 17, 1, 2, 4, 0, 4], "-": [0, 0, 0, 14, 0, 0, 0], "+": [0, 4, 4, 31, 4, 4, 0],
  "/": [1, 1, 2, 4, 8, 16, 16], "(": [2, 4, 8, 8, 8, 4, 2], ")": [8, 4, 2, 2, 2, 4, 8], "'": [4, 4, 8, 0, 0, 0, 0],
  '"': [10, 10, 0, 0, 0, 0, 0], "%": [25, 25, 2, 4, 8, 19, 19], "=": [0, 0, 31, 0, 31, 0, 0], "<": [2, 4, 8, 16, 8, 4, 2],
  ">": [8, 4, 2, 1, 2, 4, 8], "_": [0, 0, 0, 0, 0, 0, 31], "*": [0, 4, 21, 14, 21, 4, 0], "#": [10, 10, 31, 10, 31, 10, 10],
  "&": [12, 18, 20, 8, 21, 18, 13], "[": [14, 8, 8, 8, 8, 8, 14], "]": [14, 2, 2, 2, 2, 2, 14],
  "\x10": [0, 17, 10, 4, 10, 17, 0], "\x11": [0, 14, 17, 17, 17, 14, 0], "\x12": [0, 31, 17, 17, 17, 31, 0], "\x13": [0, 4, 4, 10, 10, 31, 0],   // ✕ ○ □ △
  "\x14": [2, 6, 14, 30, 14, 6, 2], "\x15": [8, 12, 14, 15, 14, 12, 8], "\x16": [0, 10, 31, 31, 14, 4, 0], "\x17": [4, 4, 31, 14, 10, 17, 0],   // ◀ ▶ ♥ ★
  "\x18": [0, 0, 0, 4, 0, 0, 0], "\x19": [4, 14, 31, 4, 4, 4, 0], "\x1a": [0, 4, 4, 4, 31, 14, 4],                                            // · ↑ ↓
  "\x1b": [0, 14, 14, 14, 14, 14, 0], "\x1c": [0, 14, 10, 10, 10, 14, 0]                                                                       // pips, full and empty
};
const SPECIAL = { 0x2715: 16, 0x25cb: 17, 0x25a1: 18, 0x25b3: 19, 0x25c0: 20, 0x25b6: 21, 0x2665: 22, 0x2605: 23, 0xb7: 24, 0x2191: 25, 0x2193: 26, 0xd7: 16 };
// The letters of the other languages written in ours (all of Latin-1, and Œ and …), apart from GLYPHS, which Low2D and
// the games' icons read. A mark (á, ñ, ü) stands two rows above the line and its letter gives up its top row for the gap
// between them, so a line's height and every plain letter stay as they are. As with the plain ones, small letters are
// written as capitals.
const UNDER = { A: [14, 17, 17, 31, 17, 17], E: [31, 16, 30, 16, 16, 31], I: [14, 4, 4, 4, 4, 14], O: [14, 17, 17, 17, 17, 14], U: [17, 17, 17, 17, 17, 14], N: [17, 25, 21, 19, 17, 17], Y: [17, 10, 4, 4, 4, 4] };
const OVER = { "\u0300": [8, 4], "\u0301": [2, 4], "\u0302": [4, 10], "\u0303": [13, 22], "\u0308": [0, 10], "\u030a": [4, 10] };   // ` ´ ^ ~ ¨ °
const MARKED = {                                     // code: [rows above the line, its rows]
  0xa1: [0, 4, 0, 4, 4, 4, 4, 4], 0xbf: [0, 4, 0, 4, 8, 16, 17, 14], 0xc7: [0, 14, 17, 16, 16, 16, 17, 14, 4, 8],                              // ¡ ¿ Ç
  0xc6: [0, 15, 20, 20, 31, 20, 20, 23], 0xd8: [0, 13, 18, 21, 21, 21, 9, 22], 0xdf: [0, 14, 17, 18, 22, 17, 17, 22], 0xd0: [0, 14, 9, 9, 29, 9, 9, 14], 0xde: [0, 16, 30, 17, 17, 30, 16, 16],   // Æ Ø ß Ð Þ
  0xab: [0, 0, 5, 10, 20, 10, 5, 0], 0xbb: [0, 0, 20, 10, 5, 10, 20, 0], 0xaa: [0, 6, 10, 6, 0, 14, 0, 0], 0xba: [0, 4, 10, 4, 0, 14, 0, 0], 0xb0: [0, 4, 10, 4, 0, 0, 0, 0],               // « » ª º °
  0x85: [0, 0, 0, 0, 0, 0, 0, 21], 0x8c: [0, 15, 20, 20, 23, 20, 20, 15]                                                                     // … Œ (the codes they're kept under)
};
for (let c = 0xc0; c < 0xde; c++) { const d = String.fromCharCode(c).normalize("NFD"); if (OVER[d[1]] && UNDER[d[0]]) MARKED[c] = [2].concat(OVER[d[1]], 0, UNDER[d[0]]); }
MARKED[0xc5] = [2, 4, 10, 4].concat(UNDER.A);              // (Å: its ring closes on the letter; with the gap it would be Â)
MARKED[0xff] = [2].concat(OVER["\u0308"], 0, UNDER.Y);   // (ÿ: the only one whose capital isn't among them)
const MORE = { 0x2026: 0x85, 0x152: 0x8c, 0x153: 0x8c, 0x178: 0xff, 0x2018: 39, 0x2019: 39, 0x201c: 34, 0x201d: 34, 0x201e: 34, 0x2013: 45, 0x2014: 45 };   // (kept under another code, or written as the plain sign)
function Letters() {
  this.GI = new Int16Array(256).fill(-1); this.rows = [];
  for (const k in GLYPHS) { this.GI[k.charCodeAt(0)] = this.rows.length; this.rows.push(GLYPHS[k]); }
  this.plain = this.rows.length; const up = [];
  for (const c in MARKED) { this.GI[c] = this.rows.length; up[this.rows.length] = MARKED[c][0]; this.rows.push(MARKED[c].slice(1)); }
  for (let c = 0xe0; c < 0xff; c++) if (c !== 0xf7) this.GI[c] = this.GI[c - 32];
  const n = this.rows.length; this.GX = new Uint8Array(n); this.GW = new Uint8Array(n);
  this.GU = new Uint8Array(n); this.GV = new Uint8Array(n); this.GT = new Uint8Array(n); this.GH = new Uint8Array(n);   // where each is on the sheet, its rows above the line, its rows in all
  for (let i = 0; i < n; i++) {
    const j = i - this.plain; this.GT[i] = up[i] || 0; this.GH[i] = this.rows[i].length;
    this.GU[i] = (j < 0 ? i : j) % UI_COLS * 6; this.GV[i] = j < 0 ? ((i / UI_COLS) | 0) * 8 : 17 + ((j / UI_COLS) | 0) * 11;
    let lo = 5, hi = -1;
    for (let y = 0; y < this.rows[i].length; y++) for (let b = 0; b < 5; b++) if ((this.rows[i][y] >> (4 - b)) & 1) { lo = Math.min(lo, b); hi = Math.max(hi, b); }
    if (hi < 0) { this.GX[i] = 0; this.GW[i] = 3; } else { this.GX[i] = lo; this.GW[i] = hi - lo + 1; }
  }
}
Letters.prototype = {
  code(s, i) { let c = s.charCodeAt(i); if (c > 255) c = SPECIAL[c] || MORE[c] || 63; if (c >= 97 && c <= 122) c -= 32; return c; },
  width(s, k) {
    k = k || 1; let w = 0;
    for (let i = 0; i < s.length; i++) { const c = this.code(s, i), g = c === 32 ? -1 : this.GI[c]; w += (g < 0 ? 4 : this.GW[g] + 1) * k; }
    return Math.max(0, w - k);
  }
};
let LETTERS = null;
// Smooth letters, for a game that wants a face of its own instead of the pixels: every letter drawn once from a font the
// page has (or any it falls back to) onto the same sheet as the shapes, so writing is still one draw call. k means what
// it does for the pixels (capitals 7 k high, now any k, not only whole ones), so a game's sums stay the same.
// (Under 480 lines a small letter is a smudge however it's drawn: there the pixels write, as they do without it.) Small
// letters are small, and figures are all as wide as each other, so a number that counts doesn't shiver.
// The other languages' letters (á ñ ¿ ç, all of Latin-1) have a second sheet's worth of room under the first: it's only
// made when one of them is first written (or at the start, with `marks`), so a game in English keeps the small sheet.
const SOFT_W = 512, SOFT_H = 256, SOFT_EM = 30;
const SOFT_SIGN = { 16: "x", 17: "o", 18: "q", 19: "t", 20: "l", 21: "r", 22: "h", 23: "s", 24: ".", 25: "u", 26: "d", 27: "p", 28: "o" };   // (the pixel font's own signs, drawn as shapes)
function SoftLetters(o) {
  this.face = o.face || "system-ui, sans-serif"; this.weight = o.weight || 700; this.caps = !!o.caps;   // (caps: small letters are written as capitals, as the pixels write them)
  const g = document.createElement("canvas").getContext("2d");
  for (let em = SOFT_EM; !this.lay(g, em) && em > 12; em--) { /* a wide face, a little smaller, till every letter has its place */ }
}
SoftLetters.prototype = {
  lay(g, em) {                                       // every letter's place on the sheet at this size; false if they don't all fit
    this.font = this.weight + " " + em + "px " + this.face; g.font = this.font; this.line = Math.ceil(em * 38 / 30); this.base = Math.round(em * 28 / 30);
    this.at = new Int16Array(256).fill(-1); this.list = [];
    const cap = g.measureText("H").actualBoundingBoxAscent || em * 0.7; this.unit = cap / 7; this.cap = cap;   // (the sheet's pixels to a k)
    this.space = g.measureText(" ").width / this.unit;
    const chars = []; for (let c = 33; c < 127; c++) chars.push(c); for (const c in SOFT_SIGN) chars.push(+c);
    let digit = 0; for (let c = 48; c < 58; c++) digit = Math.max(digit, g.measureText(String.fromCharCode(c)).width);
    let x = 258, y = 0;                              // (the right half of the top, then the whole width under the shapes)
    for (const c of chars) {
      const sign = c < 32, adv = sign ? cap * (c === 24 ? 0.45 : 1.12) : c > 47 && c < 58 ? digit : g.measureText(String.fromCharCode(c)).width, w = Math.ceil(adv) + 4;
      if (x + w > SOFT_W) { y += this.line; if (y < 130 && y + this.line > 129) y = 130; x = y < 130 ? 258 : 2; }
      if (y + this.line > SOFT_H) return false;
      this.at[c] = this.list.length; this.list.push({ c, u: x, v: y, w, adv: adv / this.unit, pad: !sign && c > 47 && c < 58 ? (digit - g.measureText(String.fromCharCode(c)).width) / 2 : 0, up: 0, s: sign ? "" : String.fromCharCode(c) }); x += w + 1;
    }
    { const adv = g.measureText("\u2026").width, w = Math.ceil(adv) + 4; if (x + w > SOFT_W) { x = 2; y += this.line; }   // (… is written in English too: up here, if there's room)
      if (y + this.line <= SOFT_H) { this.at[0x85] = this.list.length; this.list.push({ c: 0x85, u: x, v: y, w, adv: adv / this.unit, pad: 0, up: 0, s: "\u2026" }); } }
    this.up = Math.ceil(em * 0.2); x = 2; y = SOFT_H + 2;   // (a capital's mark stands higher than any plain letter)
    const more = Object.keys(MARKED).map(Number).filter(c => this.at[c] < 0); for (let c = 0xe0; c < 0xff; c++) if (this.at[c] < 0 && c !== 0xf7) more.push(c); more.push(0x9c, 0x9f);
    for (const c of more) {
      const s = c === 0x85 ? "\u2026" : c === 0x8c ? "\u0152" : c === 0x9c ? "\u0153" : c === 0x9f ? "\u0178" : String.fromCharCode(c), adv = g.measureText(s).width, w = Math.ceil(adv) + 4;
      if (x + w > SOFT_W) { x = 2; y += this.line + this.up; } if (y + this.line + this.up > SOFT_H * 2) break;
      this.at[c] = this.list.length; this.list.push({ c, u: x, v: y, w, adv: adv / this.unit, pad: 0, up: this.up, s }); x += w + 1;
    }
    if (this.caps) for (let c = 97; c < 255; c++) if (c < 123 || c > 223 && c !== 247) this.at[c] = this.at[c - 32];
    return true;
  },
  code(s, i) { const c = s.charCodeAt(i); return SPECIAL[c] || c < 256 && c || (c === 0x153 ? 0x9c : c === 0x178 ? 0x9f : MORE[c] || 63); },
  width(s, k) { let w = 0; for (let i = 0; i < s.length; i++) { const n = this.at[this.code(s, i)]; w += n < 0 ? this.space : this.list[n].adv; } return w * (k || 1); },
  ink(g, tall) {                                     // (tall: the marked ones too)
    g.font = this.font; g.textBaseline = "alphabetic"; g.fillStyle = g.strokeStyle = "#fff"; g.lineCap = g.lineJoin = "round";
    for (const q of this.list) {
      if (q.up && !tall) continue;
      if (q.c > 31) { g.fillText(q.s, q.u + 2 + q.pad, q.v + q.up + this.base); continue; }
      const h = this.cap, r = h * 0.42, x = q.u + q.w / 2, y = q.v + this.base - h / 2, sg = SOFT_SIGN[q.c]; g.lineWidth = h * 0.15; g.beginPath();
      if (sg === "x") { g.moveTo(x - r, y - r); g.lineTo(x + r, y + r); g.moveTo(x + r, y - r); g.lineTo(x - r, y + r); g.stroke(); }
      else if (sg === "o") { g.arc(x, y, r, 0, TAU); g.stroke(); } else if (sg === "p") { g.arc(x, y, r, 0, TAU); g.fill(); } else if (sg === ".") { g.arc(x, y, h * 0.1, 0, TAU); g.fill(); }
      else if (sg === "q") g.strokeRect(x - r, y - r, r * 2, r * 2);
      else if (sg === "t") { g.moveTo(x, y - r); g.lineTo(x + r, y + r * 0.8); g.lineTo(x - r, y + r * 0.8); g.closePath(); g.stroke(); }
      else if (sg === "l" || sg === "r") { const d = sg === "l" ? -1 : 1; g.moveTo(x - d * r * 0.6, y - r); g.lineTo(x + d * r * 0.8, y); g.lineTo(x - d * r * 0.6, y + r); g.closePath(); g.fill(); }
      else if (sg === "u" || sg === "d") { const d = sg === "u" ? -1 : 1; g.moveTo(x, y - d * r); g.lineTo(x, y + d * r); g.moveTo(x - r * 0.7, y + d * r * 0.25); g.lineTo(x, y + d * r); g.lineTo(x + r * 0.7, y + d * r * 0.25); g.stroke(); }
      else if (sg === "h") { g.moveTo(x, y + r); g.bezierCurveTo(x - r * 2, y - r * 0.2, x - r * 0.9, y - r * 1.6, x, y - r * 0.45); g.bezierCurveTo(x + r * 0.9, y - r * 1.6, x + r * 2, y - r * 0.2, x, y + r); g.fill(); }
      else { for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5, d = i & 1 ? r * 0.45 : r * 1.1; g[i ? "lineTo" : "moveTo"](x + Math.sin(a) * d, y - Math.cos(a) * d); } g.fill(); }
    }
  }
};
// Pictures: coloured ones for what's written on the screen (an icon, a portrait, a card's face), kept together on one
// sheet beside the letters', so a HUD full of them is still one draw call. new Pictures({size: the sheet's side, a power
// of two (512), pixel: true: hard-edged when it's drawn larger (pixel art)}); a game's own is ui.pictures(o).
//   add(name, picture, w, h): a canvas or a loaded image onto the sheet, w × h there (left out: its own size; keep it
//     near the size it's shown at). The same name again at the same size takes the old one's place; at another it may move,
//     so build the list again. false: it isn't loaded, or it's broken (an older one of its name stays), or there's no
//     room (an older one is gone: drop some and add it again)
//   drop(name), clear(), has(name), size(name): [w, h] or null
// Each add is a piece of work (a copy, and that piece sent to the graphics chip): behind a fade, or one a frame. What a
// list shows must stay on the sheet as long as the list does.
const PIC_EDGE = 4;                                  // (each one's edge goes on this far round it, so nothing beside it shows through when it's drawn small)
function Pictures(o) {
  o = o || {}; this.side = o.size || 512; this.pixel = !!o.pixel; this.c = document.createElement("canvas"); this.c.width = this.c.height = this.side;
  this.g = this.c.getContext("2d", { willReadFrequently: true }); this.at = new Map(); this.free = []; this.shelves = []; this.y = this.side >> 6; this.ver = 0; this.news = [];
}
Pictures.prototype = {
  has(name) { return this.at.has(name); },
  size(name) { const p = this.at.get(name); return p ? [p.w, p.h] : null; },
  place(W, H) {                                      // room for W × H: a place given back, on a shelf with others about as high, or a new shelf
    let best = -1; for (let i = 0; i < this.free.length; i++) { const f = this.free[i]; if (f.W >= W && f.H >= H && (best < 0 || f.W * f.H < this.free[best].W * this.free[best].H)) best = i; }
    const had = best >= 0 ? this.free[best] : null, take = () => this.free.splice(best, 1)[0]; if (had && had.W * had.H <= W * H * 2) return take();
    let on = null; for (const f of this.shelves) if (f.H >= H && f.H <= H * 1.3 && f.x + W <= this.side && (!on || f.H < on.H)) on = f;
    if (!on && W <= this.side) { const i = this.shelves.findIndex(f => !f.x && f.H >= H); if (i >= 0) { const f = this.shelves[i]; on = { x: 0, y: f.y, H }; f.y += H; f.H -= H; this.shelves.splice(i, f.H ? 0 : 1, on); } }   // (cut from an empty one)
    if (!on) { if (W > this.side || this.y + H > this.side) return had && take(); on = { x: 0, y: this.y, H }; this.y += H; this.shelves.push(on); }
    const r = { X: on.x, Y: on.y, W, H: on.H }; on.x += W; return r;
  },
  add(name, pic, w, h) {
    const E = PIC_EDGE, g = this.g, w0 = "naturalWidth" in pic ? pic.naturalWidth : pic.width, h0 = "naturalHeight" in pic ? pic.naturalHeight : pic.height;
    if (!(w0 > 0 && h0 > 0)) return false; w = Math.max(1, Math.round(w || w0)); h = Math.max(1, Math.round(h || h0));
    const W = w + E * 2, T = h + E * 2, old = this.at.get(name);
    let r = old && old.r.W >= W && old.r.H >= T && ((old.w === w && old.h === h) || old.r.W * old.r.H <= W * T * 2) ? old.r : null;
    if (!r) { this.drop(name); r = this.place(W, T); } if (!r) return false;
    const x = r.X + E, y = r.Y + E, c = this.c; g.clearRect(r.X, r.Y, r.W, r.H); g.imageSmoothingEnabled = !this.pixel; g.imageSmoothingQuality = "high"; g.drawImage(pic, x, y, w, h);
    g.imageSmoothingEnabled = false; g.drawImage(c, x, y, w, 1, x, r.Y, w, E); g.drawImage(c, x, y + h - 1, w, 1, x, y + h, w, E);
    const H = h + E * 2; g.drawImage(c, x, r.Y, 1, H, r.X, r.Y, E, H); g.drawImage(c, x + w - 1, r.Y, 1, H, x + w, r.Y, E, H);
    this.at.set(name, { x, y, w, h, r }); this.ver++; this.news.push(r); if (this.news.length > 64) this.news.splice(0, 32); return true;
  },
  drop(name) {                                       // (a shelf nobody is on any more joins the empty one before it, so sizes can change over a long game)
    const p = this.at.get(name); if (!p) return false; this.at.delete(name); if (!this.at.size) { this.clear(); return true; }
    this.free.push(p.r); const live = new Set(); for (const q of this.at.values()) live.add(q.r.Y); if (live.has(p.r.Y)) return true;
    this.free = this.free.filter(f => live.has(f.Y)); const S = [];
    for (const f of this.shelves) { const l = S[S.length - 1]; if (!live.has(f.y)) { f.x = 0; if (l && !l.x) { l.H += f.H; continue; } } S.push(f); }
    if (!S[S.length - 1].x) this.y = S.pop().y; this.shelves = S; return true;
  },
  clear() { this.at.clear(); this.free.length = this.shelves.length = 0; this.y = this.side >> 6; }   // (a strip left clear at the top: a smoothed edge of the letters' first row reads a little above it)
};
const UI_COLS = 42, UI_W = 256, UI_H = 128;        // the picture the letters and shapes are cut from: 6 × 8 cells, then shapes
// o: {face, weight, marks}: smooth letters from that font (see SoftLetters; marks: with the accents from the start);
// without it, the pixels
function UI(o) {
  if (!LETTERS) LETTERS = new Letters();
  this.look = o && o.face ? o : null; this.soft = null; this.sw = this.look ? SOFT_W : UI_W; this.tall = !!(this.look && o.marks); this.sh = this.look ? this.tall ? SOFT_H * 2 : SOFT_H : UI_H;
  this.L = LETTERS; this.cap = 512; this.q = new Float32Array(this.cap * 16); this.n = 0; this.w = 320; this.h = 180;
  this.mesh = null; this.handle = null; this.tex = null; this.dirty = false; this.g3 = null; this.tints = new Map(); this.shot = 0; this.atlas = null;
  this.pics = null; this.shown = 0; this.ptex = null; this.pg3 = null; this.pver = -1;   // (the pictures' sheet; whether the list has any; the sheet on the graphics chip, and which of its changes it has)
}
UI.prototype = {
  sheet() {                                          // the letters and a few shapes, white: made once
    if (this.atlas) return this.atlas;
    const fine = this.look && this.gl ? 2 : 1, c = document.createElement("canvas"); c.width = this.sw * fine; c.height = this.sh * fine;   // (smooth: twice as fine for a graphics chip)
    const g = c.getContext("2d"), L = this.L; g.scale(fine, fine); g.fillStyle = "#fff";
    if (this.look) this.letters().ink(g, this.tall);
    for (let i = 0; i < L.rows.length; i++) for (let y = 0; y < L.GH[i]; y++) for (let b = 0; b < 5; b++) if ((L.rows[i][y] >> (4 - b)) & 1) g.fillRect(L.GU[i] + b, L.GV[i] + y, 1, 1);
    g.fillRect(0, 40, 8, 8);                           // a block (bars, lines)
    g.beginPath(); g.arc(20, 48, 7.5, 0, TAU); g.fill();   // a disc, 16 across at 12 40
    g.beginPath(); g.moveTo(32, 55); g.lineTo(40, 41); g.lineTo(48, 55); g.lineTo(40, 51); g.closePath(); g.fill();   // an arrowhead, 16 across at 32 40
    g.beginPath(); g.arc(32, 96, 31.5, 0, TAU); g.fill();   // a big disc and a ring, 64 across at 0 64 and 64 64 (a touch screen's buttons)
    g.strokeStyle = "#fff"; g.lineWidth = 4; g.beginPath(); g.arc(96, 96, 29.5, 0, TAU); g.stroke();
    const f = g.createLinearGradient(0, 64, 0, 128); f.addColorStop(0, "rgba(255,255,255,0)"); f.addColorStop(1, "#fff"); g.fillStyle = f; g.fillRect(130, 64, 8, 64);   // a fade, nothing at the top (fade())
    const o = g.createRadialGradient(176, 96, 0, 176, 96, 31); o.addColorStop(0, "#fff"); o.addColorStop(0.5, "rgba(255,255,255,.4)"); o.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = o; g.fillRect(144, 64, 64, 64);   // and a glow (halo())
    return (this.atlas = c);
  },
  letters() { return this.soft || (this.soft = new SoftLetters(this.look)); },
  // other lettering from now on (o as for UI; null: the pixels, on their own small sheet), for a game that only knows
  // what it's running on once it has started. What's in the list was laid out in the old one: build it again
  wear(o) {
    o = o && o.face ? o : null; if (o === this.look) return; this.look = o; this.sw = o ? SOFT_W : UI_W; this.tall = !!(o && o.marks); this.sh = o ? this.tall ? SOFT_H * 2 : SOFT_H : UI_H;
    this.fine = false; this.n = this.base = 0; this.again();
  },
  // the sheet made again (the page's font has come), and made taller (the first letter with a mark on it)
  grow() { const L = this.soft; this.tall = true; this.sh = SOFT_H * 2; this.again(); this.soft = L; },
  again() { this.soft = this.atlas = null; this.tints.clear(); if (this.g3 && this.g3.gl && this.tex) { this.g3.gl.deleteTexture(this.tex); this.g3.gl.deleteBuffer(this.buf); } this.g3 = null; this.dirty = true; },
  begin(w, h) { this.fine = !!this.look && h >= 480; this.n = 0; this.base = 0; this.shown = 0; this.w = w; this.h = h; return this; },
  // what's in the list so far stays (a map's lines, a panel): rewind() goes back to here, to build the rest again
  hold() { this.base = this.n; this.kept = this.shown; return this; },
  rewind() { this.n = this.base || 0; this.shown = this.base ? this.kept : 0; return this; },
  room() { if (this.n < this.cap) return; this.cap *= 2; const q = new Float32Array(this.cap * 16); q.set(this.q); this.q = q; },
  // any four corners (clockwise from the top left), cut from the sheet at u v (in its pixels), a colour and how solid
  quad(x0, y0, x1, y1, x2, y2, x3, y3, u0, v0, u1, v1, col, a) {
    this.room(); const q = this.q, o = this.n++ * 16;
    q[o] = x0; q[o + 1] = y0; q[o + 2] = x1; q[o + 3] = y1; q[o + 4] = x2; q[o + 5] = y2; q[o + 6] = x3; q[o + 7] = y3;
    q[o + 8] = u0; q[o + 9] = v0; q[o + 10] = u1; q[o + 11] = v1; q[o + 12] = col; q[o + 13] = a == null ? 1 : a; q[o + 14] = 0; q[o + 15] = 0;
  },
  rect(x, y, w, h, col, a) { this.quad(x, y, x + w, y, x + w, y + h, x, y + h, 2, 42, 6, 46, col, a); },
  frame(x, y, w, h, t, col, a) { this.rect(x, y, w, t, col, a); this.rect(x, y + h - t, w, t, col, a); this.rect(x, y + t, t, h - t * 2, col, a); this.rect(x + w - t, y + t, t, h - t * 2, col, a); },
  line(x0, y0, x1, y1, t, col, a) {                  // t thick
    let dx = x1 - x0, dy = y1 - y0; const l = Math.sqrt(dx * dx + dy * dy) || 1; dx = dx / l * t / 2; dy = dy / l * t / 2;
    this.quad(x0 - dy, y0 + dx, x1 - dy, y1 + dx, x1 + dy, y1 - dx, x0 + dy, y0 - dx, 2, 42, 6, 46, col, a);
  },
  disc(x, y, r, col, a) { if (r > 8) this.quad(x - r, y - r, x + r, y - r, x + r, y + r, x - r, y + r, 0, 64, 64, 128, col, a); else this.quad(x - r, y - r, x + r, y - r, x + r, y + r, x - r, y + r, 12, 40, 28, 56, col, a); },
  ring(x, y, r, col, a) { this.quad(x - r, y - r, x + r, y - r, x + r, y + r, x - r, y + r, 64, 64, 128, 128, col, a); },
  halo(x, y, r, col, a) { this.quad(x - r, y - r, x + r, y - r, x + r, y + r, x - r, y + r, 144, 64, 208, 128, col, a); },
  // a block that fades away to one side: up (0: solid at its foot), down (1), left (2: solid at its right), right (3)
  fade(x, y, w, h, col, a, way) {
    const X = x + w, Y = y + h;
    if (!way) this.quad(x, y, X, y, X, Y, x, Y, 132, 65, 136, 127, col, a); else if (way === 1) this.quad(X, Y, x, Y, x, y, X, y, 132, 65, 136, 127, col, a);
    else if (way === 2) this.quad(x, Y, x, y, X, y, X, Y, 132, 65, 136, 127, col, a); else this.quad(X, y, X, Y, x, Y, x, y, 132, 65, 136, 127, col, a);
  },
  // a block with round corners, r at each
  panel(x, y, w, h, r, col, a) {
    x = Math.round(x); y = Math.round(y); w = Math.round(w); h = Math.round(h); r = Math.min(Math.round(r), w >> 1, h >> 1); if (w <= 0 || h <= 0) return;
    if (r < 1) { this.rect(x, y, w, h, col, a); return; }
    const X = x + w, Y = y + h, l = x + r, R = X - r, t = y + r, b = Y - r;
    this.quad(x, y, l, y, l, t, x, t, 0.5, 64.5, 32, 96, col, a); this.quad(R, y, X, y, X, t, R, t, 32, 64.5, 63.5, 96, col, a);
    this.quad(R, b, X, b, X, Y, R, Y, 32, 96, 63.5, 127.5, col, a); this.quad(x, b, l, b, l, Y, x, Y, 0.5, 96, 32, 127.5, col, a);
    if (R > l) { this.rect(l, y, R - l, r, col, a); this.rect(l, b, R - l, r, col, a); }
    if (b > t) this.rect(x, t, w, b - t, col, a);
  },
  // part of a ring, r0 to r1 from its middle, from one angle to another (0: straight up, clockwise)
  dial(x, y, r0, r1, from, to, col, a) {
    const n = Math.ceil(Math.abs(to - from) / 0.2); if (n < 1) return; const st = (to - from) / n;
    let s0 = Math.sin(from), c0 = -Math.cos(from);
    for (let i = 1; i <= n; i++) { const s1 = Math.sin(from + st * i), c1 = -Math.cos(from + st * i); this.quad(x + s0 * r1, y + c0 * r1, x + s1 * r1, y + c1 * r1, x + s1 * r0, y + c1 * r0, x + s0 * r0, y + c0 * r0, 2, 42, 6, 46, col, a); s0 = s1; c0 = c1; }
  },
  arrow(x, y, r, turn, col, a) {                     // an arrowhead pointing up, turned clockwise by turn
    const c = Math.cos(turn), s = Math.sin(turn);
    this.quad(x + (s - c) * r, y - (s + c) * r, x + (c + s) * r, y + (s - c) * r, x + (c - s) * r, y + (s + c) * r, x - (c + s) * r, y + (c - s) * r, 32, 40, 48, 56, col, a);
  },
  // coloured pictures: pictures(o) is this list's sheet of them (made the first time; see Pictures), and pic() draws one
  // of them at x y, w × h (left out: as big as it is there), a: how solid, flip: the other way round. false: it isn't there
  pictures(o) { return this.pics || (this.pics = new Pictures(o)); },
  pic(name, x, y, w, h, a, flip) {
    const p = this.pics && this.pics.at.get(name); if (!p) return false; if (w == null) w = p.w; if (h == null) h = p.h;
    const X = x + w, Y = y + h; this.quad(x, y, X, y, X, Y, x, Y, flip ? p.x + p.w : p.x, p.y, flip ? p.x : p.x + p.w, p.y + p.h, 0xffffff, a); this.q[this.n * 16 - 2] = 1; this.shown = 1; return true;
  },
  // the pictures' sheet on the graphics chip: made whole the first time, then only what's new
  send(g3) {
    const gl = g3.gl, P = this.pics; gl.activeTexture(gl.TEXTURE1);
    if (this.pg3 !== g3 || !this.ptex) { this.pg3 = g3; this.ptex = gl.createTexture(); this.pver = -1; }
    gl.bindTexture(gl.TEXTURE_2D, this.ptex);
    if (this.pver !== P.ver) {
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); const n = P.ver - this.pver;
      if (this.pver < 0 || n > P.news.length) {
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, P.c);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, P.pixel ? gl.NEAREST : gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_NEAREST);
      } else for (let i = P.news.length - n; i < P.news.length; i++) { const r = P.news[i]; gl.texSubImage2D(gl.TEXTURE_2D, 0, r.X, r.Y, gl.RGBA, gl.UNSIGNED_BYTE, P.g.getImageData(r.X, r.Y, r.W, r.H)); }
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.generateMipmap(gl.TEXTURE_2D); this.pver = P.ver;
    }
    gl.activeTexture(gl.TEXTURE0);
  },
  width(s, k) { return this.fine ? this.letters().width(String(s), k) : this.L.width(String(s), Math.max(1, Math.round(k || 1))); },   // (as text() draws it: pixel letters are a whole size)
  // the biggest whole k, k at most, at which a line is no wider than room (1 at the least): a line that's crisp on a
  // wide picture and still on the screen on a narrower one (a 4:3 tablet, a TV's 720 lines)
  fit(s, k, room) { s = String(s); if (this.fine) { const w = this.width(s, k); return w > room ? k * room / w : k; } k = Math.max(1, Math.round(k || 1)); while (k > 1 && this.L.width(s, k) > room) k--; return k; },
  // a text broken into lines no wider than room, between words (a word wider than that is cut), and wherever it has a \n:
  // wrap() gives the lines, breaks() where each starts and ends in the text (start, end, start, end …)
  wrap(s, k, room) { s = String(s); const b = this.breaks(s, k, room), out = []; for (let i = 0; i < b.length; i += 2) out.push(s.slice(b[i], b[i + 1])); return out; },
  breaks(s, k, room) {
    const L = this.fine ? this.letters() : this.L, out = [], gap = this.fine ? 0 : 1; k = this.fine ? k || 1 : Math.max(1, Math.round(k || 1)); room = room / k + gap;
    let from = 0, sp = -1, w = 0; const cut = e => { while (e > from && s.charCodeAt(e - 1) === 32) e--; out.push(from, e); };   // (no spaces at a line's end)
    for (let i = 0; i <= s.length; i++) {
      const c = i < s.length ? s.charCodeAt(i) : 10;
      if (c === 10) { cut(i); from = i + 1; sp = -1; w = 0; continue; }
      if (c === 32) sp = i;
      const n = L.code(s, i), a = this.fine ? (L.at[n] < 0 ? L.space : L.list[L.at[n]].adv) : c === 32 || L.GI[n] < 0 ? 4 : L.GW[L.GI[n]] + 1;
      if (w + a > room + 1e-6 && i > from && c !== 32) {
        if (sp > from) { cut(sp); from = sp + 1; } else { cut(i); from = i; }
        i = from - 1; sp = -1; w = 0; continue;           // (the new line measured from its start)
      }
      w += a;
    }
    return out;
  },
  // a line of text, its top left at x y, each of the font's pixels k of the picture's (a whole number); align: 0 from
  // x, 0.5 centred on it, 1 ending at it; shade: a dark copy behind (a colour)
  text(s, x, y, k, col, a, align, shade) {
    s = String(s); if (this.fine) return this.write(s, x, y, k || 1, col, a == null ? 1 : a, align, shade);
    k = Math.max(1, Math.round(k || 1)); const L = this.L;
    x = Math.round(align ? x - L.width(s, k) * align : x); y = Math.round(y);
    if (shade != null) this.text(s, x + Math.max(1, k >> 1), y + Math.max(1, k >> 1), k, shade, a);
    const al = a == null ? 1 : a;
    for (let i = 0; i < s.length; i++) {
      const c = L.code(s, i);
      if (c === 32) { x += 4 * k; continue; }
      const gi = L.GI[c]; if (gi < 0) { x += 4 * k; continue; }
      const u = L.GU[gi] + L.GX[gi], v = L.GV[gi], w = L.GW[gi], h = L.GH[gi], top = y - L.GT[gi] * k, foot = top + h * k;
      this.room(); const q = this.q, o = this.n++ * 16;   // (written here, not through quad(): a call would make each number anew)
      q[o] = x; q[o + 1] = top; q[o + 2] = x + w * k; q[o + 3] = top; q[o + 4] = x + w * k; q[o + 5] = foot; q[o + 6] = x; q[o + 7] = foot;
      q[o + 8] = u; q[o + 9] = v; q[o + 10] = u + w; q[o + 11] = v + h; q[o + 12] = col; q[o + 13] = al; q[o + 14] = 0; q[o + 15] = 0;
      x += (w + 1) * k;
    }
    return x;
  },
  write(s, x, y, k, col, a, align, shade) {          // (text(), in smooth letters)
    const L = this.letters(), u = k / L.unit, top = (L.base - L.cap) * u, tall = (L.line - 1) * u; if (align) x -= L.width(s, k) * align;
    x = Math.round(x); y = Math.round(y);
    if (shade != null) this.write(s, x + Math.max(1, Math.round(k * 0.45)), y + Math.max(1, Math.round(k * 0.55)), k, shade, a * 0.8);
    for (let i = 0; i < s.length; i++) {
      const n = L.at[L.code(s, i)]; if (n < 0) { x += L.space * k; continue; }
      const g = L.list[n], x0 = x - 2 * u, x1 = x0 + g.w * u, y0 = y - top - g.up * u, y1 = y0 + tall + g.up * u; if (g.up && !this.tall) this.grow(); this.room(); const q = this.q, o = this.n++ * 16;
      q[o] = x0; q[o + 1] = y0; q[o + 2] = x1; q[o + 3] = y0; q[o + 4] = x1; q[o + 5] = y1; q[o + 6] = x0; q[o + 7] = y1;
      q[o + 8] = g.u; q[o + 9] = g.v; q[o + 10] = g.u + g.w; q[o + 11] = g.v + g.up + L.line - 1; q[o + 12] = col; q[o + 13] = a; q[o + 14] = 0; q[o + 15] = 0;
      x += g.adv * k;
    }
    return x;
  },
  end() { this.dirty = true; },
  // drawn: with WebGL one call (the list is sent again only when it changed), else through a 2D context
  show(g3, ctx) {
    if (!this.n) return;
    if (g3) {
      const gl = g3.gl;
      if (this.g3 !== g3) { this.g3 = g3; this.gl = true; this.atlas = null; this.tints.clear(); this.tex = g3.picture(this.sheet(), this.look ? { rgba: true, mip: true } : { rgba: true, nearest: true }); if (g3.lean) this.atlas = null; this.buf = gl.createBuffer(); this.dirty = true; this.sent = 0; }
      const P = this.pics, fresh = P && P.ver && (this.pg3 !== g3 || this.pver !== P.ver), can = (this.shown || fresh) && g3.prog("uiPics"), pp = this.shown && can;   // (new pictures are sent when they're added, shown yet or not)
      const u = g3.use(pp || g3.prog("ui")); if (can) this.send(g3);
      if (g3.vao) g3.vao.bindVertexArrayOES(null);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.buf); g3.curBuf = null;
      if (this.dirty) {
        const need = this.n * 6 * 20;
        if (!this.vb || this.vb.byteLength < need) { this.vb = new ArrayBuffer(this.cap * 6 * 20); this.vf = new Float32Array(this.vb); this.vu = new Uint8Array(this.vb); this.sent = 0; }
        const f = this.vf, b8 = this.vu, q = this.q, ORD = UI.ORD;
        for (let i = 0; i < this.n; i++) {
          const o = i * 16, col = q[o + 12], pic = q[o + 14] === 1, a = pic && !pp ? 0 : Math.max(0, Math.min(255, q[o + 13] * 255)) | 0, W = pic ? this.pics.side : this.sw, H = pic ? -W : this.sh, r = (col >> 16) & 255, gg = (col >> 8) & 255, bb = col & 255;
          for (let k = 0; k < 6; k++) {
            const c = ORD[k], vi = (i * 6 + k) * 5, bi = (i * 6 + k) * 20;
            f[vi] = q[o + c * 2]; f[vi + 1] = q[o + c * 2 + 1];
            f[vi + 2] = (c === 0 || c === 3 ? q[o + 8] : q[o + 10]) / W; f[vi + 3] = (c < 2 ? q[o + 9] : q[o + 11]) / H;
            b8[bi + 16] = r; b8[bi + 17] = gg; b8[bi + 18] = bb; b8[bi + 19] = a;
          }
        }
        if (this.sent < need) { gl.bufferData(gl.ARRAY_BUFFER, this.vb.byteLength, gl.DYNAMIC_DRAW); this.sent = this.vb.byteLength; }
        gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.view && this.view.buffer === this.vb && this.view.length === need ? this.view : (this.view = new Uint8Array(this.vb, 0, need)));
        this.dirty = false;
      }
      gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 20, 0);
      gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 20, 8);
      gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 4, gl.UNSIGNED_BYTE, true, 20, 16);
      gl.viewport(0, 0, g3.canvas.width, g3.canvas.height); gl.disable(gl.SCISSOR_TEST);
      gl.uniform4f(u.uView, 2 / this.w, -2 / this.h, -1, 1);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.uniform1i(u.uTex, 0); if (pp) gl.uniform1i(u.uPics, 1);
      gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.drawArrays(gl.TRIANGLES, 0, this.n * 6); g3.calls++;
      gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE);
      return;
    }
    if (!ctx) return;
    if (this.gl) { this.gl = false; this.atlas = null; this.tints.clear(); }
    this.shot++; const q = this.q, sx = ctx.canvas.width / this.w, sy = ctx.canvas.height / this.h;
    ctx.save(); ctx.setTransform(sx, 0, 0, sy, 0, 0); ctx.imageSmoothingEnabled = !!this.fine;
    for (let i = 0; i < this.n; i++) {
      const o = i * 16, col = q[o + 12], a = q[o + 13];
      ctx.globalAlpha = Math.max(0, Math.min(1, a));
      const flat = q[o + 1] === q[o + 3] && q[o] === q[o + 6] && q[o + 2] === q[o + 4];
      if (q[o + 14] === 1) {                             // a coloured picture (the other way round: turned about its middle)
        const P = this.pics, w = q[o + 2] - q[o], back = q[o + 10] < q[o + 8], u0 = back ? q[o + 10] : q[o + 8]; ctx.imageSmoothingEnabled = !P.pixel;
        if (back) { ctx.save(); ctx.translate(q[o] * 2 + w, 0); ctx.scale(-1, 1); }
        ctx.drawImage(P.c, u0, q[o + 9], Math.abs(q[o + 10] - q[o + 8]), q[o + 11] - q[o + 9], q[o], q[o + 1], w, q[o + 5] - q[o + 1]);
        if (back) ctx.restore(); ctx.imageSmoothingEnabled = !!this.fine;
      } else if (q[o + 8] === 2 && q[o + 9] === 42) {    // a block: a rectangle, or any four corners
        ctx.fillStyle = U.hex(col);
        if (flat) ctx.fillRect(q[o], q[o + 1], q[o + 2] - q[o], q[o + 5] - q[o + 1]);
        else { ctx.beginPath(); ctx.moveTo(q[o], q[o + 1]); ctx.lineTo(q[o + 2], q[o + 3]); ctx.lineTo(q[o + 4], q[o + 5]); ctx.lineTo(q[o + 6], q[o + 7]); ctx.closePath(); ctx.fill(); }
      } else if (flat) ctx.drawImage(this.tinted(col), q[o + 8], q[o + 9], q[o + 10] - q[o + 8], q[o + 11] - q[o + 9], q[o], q[o + 1], q[o + 2] - q[o], q[o + 5] - q[o + 1]);
      else {                                           // a turned shape (an arrow): the sheet's piece, turned with it
        const w = Math.hypot(q[o + 2] - q[o], q[o + 3] - q[o + 1]), h = Math.hypot(q[o + 6] - q[o], q[o + 7] - q[o + 1]);
        ctx.save(); ctx.translate(q[o], q[o + 1]); ctx.rotate(Math.atan2(q[o + 3] - q[o + 1], q[o + 2] - q[o]));
        ctx.drawImage(this.tinted(col), q[o + 8], q[o + 9], q[o + 10] - q[o + 8], q[o + 11] - q[o + 9], 0, 0, w, h); ctx.restore();
      }
    }
    ctx.restore(); while (this.tints.size > this.most() && this.unused()) {}
  },
  // (2D) the sheet in a colour, kept: as many as 20 MB holds, 40 at most, and up to twice that while pictures use them all.
  // The one unused the longest goes first, never one this picture or the last has used. (With more colours than were
  // kept, all were made again each frame.)
  most() { return Math.min(40, 20e6 / (this.sw * this.sh * 4) | 0); },
  unused() {                                         // lets that one go, and hands its canvas back; null when all are in use
    let old = null, at = this.shot - 1; for (const [k, v] of this.tints) if (v.at < at) { at = v.at; old = k; }
    if (old === null) return null; const c = this.tints.get(old).c; this.tints.delete(old); return c;
  },
  tinted(col) {
    const T = this.tints; let t = T.get(col), c = null;
    if (!t) {
      const most = this.most(); if (T.size >= most) c = this.unused();
      if (T.size >= most * 2) T.clear();
      if (!c) { c = document.createElement("canvas"); c.width = this.sw; c.height = this.sh; }   // (one that's gone is painted over)
      const g = c.getContext("2d"); g.globalCompositeOperation = "copy"; g.drawImage(this.sheet(), 0, 0); g.globalCompositeOperation = "source-in"; g.fillStyle = U.hex(col); g.fillRect(0, 0, this.sw, this.sh);
      T.set(col, t = { c, at: 0 });
    }
    t.at = this.shot; return t.c;
  }
};
UI.ORD = [0, 1, 2, 0, 2, 3];
// a touch screen's controls (pad.js's SofaPad.touch) drawn into a UI list: added after the game's own writing on the
// frames they show, and taken off again after (the game's list is as it left it)
function touchPaint(ui) {
  return {
    disc(x, y, r, c, a) { ui.quad(x - r, y - r, x + r, y - r, x + r, y + r, x - r, y + r, 0, 64, 64, 128, c, a); },
    ring(x, y, r, c, a) { ui.quad(x - r, y - r, x + r, y - r, x + r, y + r, x - r, y + r, 64, 64, 128, 128, c, a); },
    bar(x, y, w, h, c, a) { ui.rect(x, y, w, h, c, a); },
    text(s, x, y, px, c, a) { const k = Math.max(1, Math.round(px / 7)); ui.text(s, x, y - 3.5 * k, k, c, a, 0.5); }
  };
}
const TOUCH = () => window.SofaPad && window.SofaPad.touch;
function touchOn(E, covered) {
  const T = TOUCH(); if (!T || !T.frame(covered)) return -1;
  const ui = E.ui, n = ui.n;
  T.draw(E.touchPaint || (E.touchPaint = touchPaint(ui)), ui.w, ui.h); ui.dirty = true;
  return n;
}
function touchOff(E, n) { if (n >= 0) { E.ui.n = n; E.ui.dirty = true; } }
// the Tilt option for a game's options screen, where a touch screen and a tilt sensor are (else null)
function tiltOption(name) { const T = TOUCH(); return T && T.can() ? { k: "tilt", name: name || "Tilt", vals: [0, 1], names: { 0: "Off", 1: "On" } } : null; }

// ---------------------------------------------------------------- a moment worth marking: paper thrown in the air, and
// lines that stack up on the picture. Both go into the game's own writing (UI), so they are part of its one draw call and
// nothing of the page lies over the picture; both are a fixed pool, and a frame of either makes no garbage.
// Confetti(n): n pieces at most. Everything is in the picture's own pixels (so sizes and speeds are scaled by the game,
// with its text's size): burst(x, y, count, power, cols, size, spread) throws count pieces up from x y in a fan (spread
// radians either side of straight up, π: all round), rain(w, count, cols, size) lets them fall from above the picture
// all along its width; step(dt, gravity) moves them and returns how many are still in the air; draw(ui) writes them.
// A piece turns as it falls, and tumbles: its other side is a darker shade.
function Confetti(n) {
  this.max = n || 160; const F = () => new Float32Array(this.max);
  this.x = F(); this.y = F(); this.vx = F(); this.vy = F(); this.a = F(); this.va = F(); this.f = F(); this.vf = F(); this.life = F(); this.sz = F();
  this.col = new Uint32Array(this.max); this.dark = new Uint32Array(this.max); this.next = 0; this.live = 0;
}
Confetti.prototype = {
  one(x, y, vx, vy, col, size, life) {
    const i = this.next++ % this.max;
    this.x[i] = x; this.y[i] = y; this.vx[i] = vx; this.vy[i] = vy; this.a[i] = Math.random() * TAU; this.va[i] = (Math.random() * 2 - 1) * 7;
    this.f[i] = Math.random() * TAU; this.vf[i] = 5 + Math.random() * 9; this.life[i] = life; this.sz[i] = size * (0.7 + Math.random() * 0.6);
    this.col[i] = col; this.dark[i] = U.shade(col, 0.62);
  },
  burst(x, y, count, power, cols, size, spread) {
    const sp = spread == null ? 0.9 : spread;
    for (let k = 0; k < count; k++) { const a = (Math.random() * 2 - 1) * sp, p = power * (0.35 + Math.random() * 0.75); this.one(x, y, Math.sin(a) * p, -Math.cos(a) * p, cols[(Math.random() * cols.length) | 0], size || 6, 2.2 + Math.random() * 1.6); }
    this.live = this.max;
  },
  rain(w, count, cols, size) {
    for (let k = 0; k < count; k++) this.one(Math.random() * w, -(size || 6) * (1 + Math.random() * 30), (Math.random() * 2 - 1) * w * 0.04, w * (0.05 + Math.random() * 0.1), cols[(Math.random() * cols.length) | 0], size || 6, 3.5 + Math.random() * 2.5);
    this.live = this.max;
  },
  step(dt, gravity) {
    if (!this.live) return 0;
    const g = gravity == null ? 600 : gravity, drag = Math.exp(-1.6 * dt); let n = 0;
    for (let i = 0; i < this.max; i++) {
      if (this.life[i] <= 0) continue;
      this.life[i] -= dt; this.vy[i] = (this.vy[i] + g * dt) * drag; this.vx[i] = this.vx[i] * drag + Math.sin(this.f[i]) * g * 0.02 * dt;
      this.x[i] += this.vx[i] * dt; this.y[i] += this.vy[i] * dt; this.a[i] += this.va[i] * dt; this.f[i] += this.vf[i] * dt; n++;
    }
    return (this.live = n);
  },
  clear() { this.life.fill(0); this.live = 0; },
  draw(ui) {
    if (!this.live) return;
    for (let i = 0; i < this.max; i++) {
      const life = this.life[i]; if (life <= 0) continue;
      const flip = Math.cos(this.f[i]), L = this.sz[i] * 0.5, Wd = this.sz[i] * (0.08 + 0.3 * Math.abs(flip)), c = Math.cos(this.a[i]), s = Math.sin(this.a[i]), x = this.x[i], y = this.y[i];
      const ax = c * L, ay = s * L, bx = -s * Wd, by = c * Wd;
      ui.room(); const q = ui.q, o = ui.n++ * 16;        // (written here: a call with fractions would make each of them anew)
      q[o] = x - ax - bx; q[o + 1] = y - ay - by; q[o + 2] = x + ax - bx; q[o + 3] = y + ay - by; q[o + 4] = x + ax + bx; q[o + 5] = y + ay + by; q[o + 6] = x - ax + bx; q[o + 7] = y - ay + by;
      q[o + 8] = 2; q[o + 9] = 42; q[o + 10] = 6; q[o + 11] = 46; q[o + 12] = flip < 0 ? this.dark[i] : this.col[i]; q[o + 13] = life < 0.5 ? life * 2 : 1; q[o + 14] = 0; q[o + 15] = 0;
    }
  }
};
// Banners: lines that come in one after another and stack down from the top of the picture, stay a while, and go. Each
// {title (large, in its colour), text (under it), col, hold: seconds it stays (7), emblem: an Emblem drawn at its left
// in that colour}. push(o) adds one after those already
// on their way (a third of a second apart, or `gap`); step(dt); draw(ui, w, h, k, top): k is the text's size (font pixels
// to picture pixels, a whole number), top where the stack starts (a share of the height, 0.1). on(i, o): called as each
// comes in (for its sound). What it writes is big and dark-backed on purpose: it has to read from a sofa.
function Banners(o) { this.list = []; this.gap = (o && o.gap) || 0.34; this.on = (o && o.on) || null; this.wait = 0; this.count = 0; }
Banners.prototype = {
  push(o) { this.list.push({ title: String(o.title || ""), text: String(o.text || ""), col: o.col == null ? 0xefe6d2 : o.col, hold: o.hold || 7, t: -this.wait, said: false, n: this.count++, em: o.emblem || null }); this.wait += this.gap; return this; },
  get busy() { return this.list.length > 0; },
  clear() { this.list.length = 0; this.wait = 0; },
  step(dt) {
    if (this.wait > 0) this.wait = Math.max(0, this.wait - dt);
    for (let i = this.list.length - 1; i >= 0; i--) {
      const b = this.list[i]; b.t += dt;
      if (b.t >= 0 && !b.said) { b.said = true; if (this.on) this.on(b.n, b); }
      if (b.t > b.hold + 0.4) this.list.splice(i, 1);
    }
  },
  draw(ui, w, h, k, top) {
    let y = Math.round(h * (top == null ? 0.1 : top));
    for (let i = 0; i < this.list.length; i++) {
      const b = this.list[i]; if (b.t < 0) continue;
      const kt = k * 2, tw = b.title ? ui.width(b.title, kt) : 0, xw = b.text ? ui.width(b.text, k) : 0, pad = 5 * k;
      const bh = (b.title ? 7 * kt + 3 * k : 0) + (b.text ? 7 * k + 3 * k : 0) + 3 * k, er = b.em ? Math.round((bh - 6 * k) / 2) : 0, ex = er ? er * 2 + pad : 0;
      const bw = Math.max(tw, xw) + pad * 2 + 3 * k + ex, inK = b.t < 0.22 ? b.t / 0.22 : 1, outK = b.t > b.hold ? Math.max(0, 1 - (b.t - b.hold) / 0.4) : 1, a = outK * (0.25 + 0.75 * inK);
      const x = Math.round((w - bw) / 2 + (1 - inK) * (1 - inK) * w * 0.3 - (1 - outK) * w * 0.12);
      if (ui.look) { ui.panel(x, y, bw, bh, 5 * k, 0x0b0d10, 0.84 * a); if (b.em) ui.halo(x + 3 * k + pad + er, y + bh / 2, er * 2, b.col, 0.3 * a); }
      else { ui.rect(x, y, bw, bh, 0x0b0d10, 0.9 * a); ui.rect(x, y, 3 * k, bh, b.col, a); ui.rect(x + 3 * k, y + bh - k, bw - 3 * k, k, b.col, 0.5 * a); }
      let ty = y + 3 * k;
      if (b.em) b.em.draw(ui, x + 3 * k + pad + er, y + bh / 2, er, b.col, a);
      if (b.title) { ui.text(b.title, x + 3 * k + pad + ex, ty, kt, b.col, a); ty += 7 * kt + 3 * k; }
      if (b.text) ui.text(b.text, x + 3 * k + pad + ex, ty, k, 0xefe6d2, a);
      if (b.t < 0.3) ui.panel(x, y, bw, bh, ui.look ? 5 * k : 0, 0xffffff, (1 - b.t / 0.3) * 0.55);       // (it lands with a flash)
      y += Math.round((bh + 2 * k) * Math.min(1, inK * 1.4));
    }
  }
};

// Speech: a text box. It breaks what's said into lines, shows them a few at a time, letter by letter, and waits for a
// press between one boxful and the next. new Speech({rows: lines at a time (3), cps: letters a second (45; 0: all at
// once), rest: a full stop's wait in seconds (0.2; half that at a comma), on(c): a letter has come (its sound; at most
// one a step), arrow: false: none drawn (lines that go on by themselves)}).
//   say(text): a new one (\n: a new line); step(dt): true when there's something new to draw
//   press(): "all" (the rest of this boxful shown at once), "next" (the next boxful), "done" (it was the last: closed)
//     or "" (nothing said)
//   draw(ui, x, y, w, k, col, a, shade): its letters from x y in a width of w, k as for text() (whole, for the pixels; the
//     lines stop 8 k short of w, where the arrow is); height(k): how high the
//     lines are, together. Lines are broken again when w, k or the lettering changes, and it goes on from the same letter
//   open, full (this boxful is all there), page, pages (known once it has been drawn)
function Speech(o) {
  o = o || {}; this.rows = o.rows || 3; this.cps = o.cps == null ? 45 : o.cps; this.rest = o.rest == null ? 0.2 : o.rest; this.on = o.on || null; this.arrow = o.arrow !== false;
  this.s = ""; this.cut = []; this.cutAt = []; this.close();   // (cut: the lines shown, kept so a frame makes no strings)
}
Speech.prototype = {
  say(s) { this.close(); this.s = String(s).normalize("NFC").replace(/\s+$/, ""); this.cutAt.length = 0; this.open = true; return this; },
  close() { this.open = this.full = false; this.seen = this.from = this.page = this.pages = this.t = this.blink = 0; this.b = this.soft = null; },
  height(k) { return (this.rows * 11 - 4) * k; },
  end() { return this.b[Math.min(this.b.length, (this.page + 1) * this.rows * 2) - 1]; },
  lay(ui, w, k) {
    const soft = ui.fine ? ui.letters() : null; if (this.b && w === this.lw && k === this.lk && soft === this.soft) return;
    this.lw = w; this.lk = k; this.soft = soft; this.b = ui.breaks(this.s, k, this.arrow ? w - 8 * k : w); this.pages = Math.max(1, Math.ceil(this.b.length / 2 / this.rows));
    const on = this.full || this.seen > this.from ? this.seen - 1 : this.seen; let i = 0; while (i + 2 < this.b.length && this.b[i + 2] <= on) i += 2;   // (the boxful the last letter shown is on)
    this.page = Math.floor(i / 2 / this.rows); this.from = this.b[this.page * this.rows * 2]; if (!this.cps) this.seen = this.end(); this.full = this.seen >= this.end();
  },
  step(dt) {
    if (!this.open || !this.b) return this.open;
    if (this.full) { const was = this.blink % 1 < 0.5; this.blink += dt; return was !== this.blink % 1 < 0.5; }
    const end = this.end(), from = this.seen; let said = 0; this.t += dt;
    while (this.seen < end) {
      const c = this.seen ? this.s.charCodeAt(this.seen - 1) : 32, n = this.s.charCodeAt(this.seen), stop = n === 32 || n === 10;
      const wait = !this.cps ? 0 : 1 / this.cps + (!stop ? 0 : c === 46 || c === 33 || c === 63 || c === 0x2026 ? this.rest : c === 44 || c === 58 || c === 59 ? this.rest / 2 : 0);
      if (this.t < wait) break; this.t -= wait; this.seen++; if (!stop) said = n;
    }
    if (this.seen >= end) { this.full = true; this.t = 0; this.blink = 0; }
    if (said && this.on) this.on(String.fromCharCode(said));
    return this.seen !== from;
  },
  press() {
    if (!this.open || !this.b) return "";
    if (!this.full) { this.seen = this.end(); this.full = true; this.t = this.blink = 0; return "all"; }
    if (this.page + 1 < this.pages) { this.page++; this.seen = this.from = this.b[this.page * this.rows * 2]; this.t = 0; this.full = false; if (!this.cps) { this.seen = this.end(); this.full = true; } return "next"; }
    this.close(); return "done";
  },
  draw(ui, x, y, w, k, col, a, shade) {
    if (!this.open) return; if (!ui.fine) k = Math.max(1, Math.round(k)); this.lay(ui, w, k);
    for (let i = this.page * this.rows * 2, n = 0; n < this.rows && i < this.b.length; i += 2, n++) {
      const from = this.b[i], to = Math.min(this.b[i + 1], this.seen); if (to <= from) continue;
      if (this.cutAt[n] !== from * 65536 + to) { this.cut[n] = this.s.slice(from, to); this.cutAt[n] = from * 65536 + to; }
      ui.text(this.cut[n], x, y + n * 11 * k, k, col, a, 0, shade);
    }
    if (this.arrow && this.full && this.blink % 1 < 0.5) ui.arrow(x + w - 3 * k, y + this.height(k) - 3 * k, 3 * k, this.page + 1 < this.pages ? Math.PI : Math.PI / 2, col, a);   // (down: there's more; right: that was all)
  }
};

// Emblem: one flat mark (a skill's, a clan's, a rank's) kept as pieces on a square from -1 to 1 (x right, y up), so the
// same shape goes on a body's cloth, on the HUD and in a menu, and is sharp at any size. new Emblem(parts, hot): each
// part its corners in order round it, three or four of them ([x0, y0, x1, y1, x2, y2] or with x3, y3), none bent
// inwards; `hot`: parts drawn over those in a second colour (the heart of a flame, a spark).
//   draw(ui, x, y, r, col, a, hi): on the HUD, centred on x y, r from there to an edge (hi: the second colour)
//   onto(mesh, place, col, hi, ox, oy, oz): on a mesh. place(x, y, out, hot) says where each point lies (so it follows
//     a cloth, a shield, a wall; hot is 1 for the parts over the others, to lift them clear), and it faces away from
//     o. It is lit as the mesh's glow says.
//   svg(col, hi): the same as an <svg class="emblem"> (text, for a menu's innerHTML: give it a size with CSS)
function Emblem(parts, hot) {
  const pack = list => { const n = list ? list.length : 0, q = new Float32Array(n * 8); for (let i = 0; i < n; i++) for (let k = 0; k < 8; k++) q[i * 8 + k] = list[i][k < list[i].length ? k : k - 2]; return q; };
  this.a = pack(parts); this.b = pack(hot); this.p = new Float32Array(12); this.t = [0, 0, 0];
}
Emblem.prototype = {
  draw(ui, x, y, r, col, a, hi) {
    const al = a == null ? 1 : a;
    for (let pass = 0; pass < 2; pass++) {
      const q = pass ? this.b : this.a, c = pass ? (hi == null ? U.mix(col, 0xffffff, 0.6) : hi) : col;
      for (let o = 0; o < q.length; o += 8) {          // (written straight into the list, as text() does)
        ui.room(); const u = ui.q, i = ui.n++ * 16;
        u[i] = x + q[o] * r; u[i + 1] = y - q[o + 1] * r; u[i + 2] = x + q[o + 2] * r; u[i + 3] = y - q[o + 3] * r; u[i + 4] = x + q[o + 4] * r; u[i + 5] = y - q[o + 5] * r; u[i + 6] = x + q[o + 6] * r; u[i + 7] = y - q[o + 7] * r;
        u[i + 8] = 2; u[i + 9] = 42; u[i + 10] = 6; u[i + 11] = 46; u[i + 12] = c; u[i + 13] = al; u[i + 14] = 0; u[i + 15] = 0;
      }
    }
    return this;
  },
  onto(m, place, col, hi, ox, oy, oz) {
    const p = this.p, t = this.t;
    for (let pass = 0; pass < 2; pass++) {
      const q = pass ? this.b : this.a, c = pass ? (hi == null ? U.mix(col, 0xffffff, 0.6) : hi) : col;
      for (let o = 0; o < q.length; o += 8) {
        for (let k = 0; k < 4; k++) { place(q[o + k * 2], q[o + k * 2 + 1], t, pass); p[k * 3] = t[0]; p[k * 3 + 1] = t[1]; p[k * 3 + 2] = t[2]; }
        m.tri(p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8], c, ox, oy, oz);
        if (q[o + 6] !== q[o + 4] || q[o + 7] !== q[o + 5]) m.tri(p[0], p[1], p[2], p[6], p[7], p[8], p[9], p[10], p[11], c, ox, oy, oz);
      }
    }
    return this;
  },
  svg(col, hi) {
    const n = v => Math.round(v * 1000) / 1000;
    // (every part the same way round, or two that overlap would cut a hole in each other)
    const path = q => { let d = ""; for (let o = 0; o < q.length; o += 8) { let area = 0; for (let k = 0; k < 4; k++) { const j = (k + 1) % 4; area += q[o + k * 2] * q[o + j * 2 + 1] - q[o + j * 2] * q[o + k * 2 + 1]; }
      d += "M" + n(q[o]) + " " + n(-q[o + 1]); for (let i = 1; i < 4; i++) { const k = area < 0 ? i : 4 - i; d += "L" + n(q[o + k * 2]) + " " + n(-q[o + k * 2 + 1]); } d += "Z"; } return d; };
    return `<svg class="emblem" viewBox="-1 -1 2 2" aria-hidden="true"><path fill="${U.hex(col)}" d="${path(this.a)}"/>` + (this.b.length ? `<path fill="${U.hex(hi == null ? U.mix(col, 0xffffff, 0.6) : hi)}" d="${path(this.b)}"/>` : "") + "</svg>";
  }
};

// ---------------------------------------------------------------- cameras: a camera is {x y z, tx ty tz (looked at), yaw,
// fov (up and down, radians), roll}; both renderers draw from it
function camera() { return { x: 0, y: 8, z: -20, tx: 0, ty: 0, tz: 0, yaw: 0, fov: 0.78, roll: 0 }; }
// behind something that has x z yaw (and yr, its turning speed): dist behind, height up, looking ahead; snap: no lag
function chase(cam, t, dt, dist, height, ahead, snap) {
  const want = t.yaw + U.clamp((t.yr || 0) * 0.18, -0.3, 0.3);
  cam.yaw += U.wrap(want - cam.yaw) * (snap ? 1 : 1 - Math.exp(-5.5 * dt));
  const fx = Math.sin(cam.yaw), fz = Math.cos(cam.yaw), k = snap ? 1 : 1 - Math.exp(-14 * dt);
  cam.x += (t.x - fx * dist - cam.x) * k; cam.z += (t.z - fz * dist - cam.z) * k; cam.y = height + (t.y || 0) * 0.5;
  cam.tx = t.x + fx * ahead; cam.tz = t.z + fz * ahead; cam.ty = 1.2 + (t.y || 0) * 0.5;
}
function orbit(cam, cx, cz, radius, height, angle, tx, tz) {
  cam.x = cx + Math.sin(angle) * radius; cam.z = cz + Math.cos(angle) * radius; cam.y = height;
  cam.tx = tx == null ? cx : tx; cam.tz = tz == null ? cz : tz; cam.ty = 0; cam.roll = 0;
  cam.yaw = Math.atan2(cam.tx - cam.x, cam.tz - cam.z);
}
// Above and behind one thing on foot, and the player may move it: up and down between eyes, and round. o {eyes: rows
// of [up, back, aim up, aim ahead, fov, near] from the thing's feet, highest first (near: what's nearer the eye than
// this is cut away, so a tree beside it can't fill the view; 0.5 for nothing), h: where between them to start (0 the
// first … 1 the last), turn: how far round (0: the eye to the +z side, looking towards -z), ease (8: how quickly it
// catches the thing up), snap (12: farther than this, as after a jump, and it's there at once), turnRate (2.4: radians
// a second, pushed all the way), liftRate (0.9: of the way from first to last eye a second), glide (2.5: the same, for
// to())}. steer(dt, x, y): a stick's push (x right: the view turns right; y up: lower, more of the sky); to(h): glide
// to a height; follow(cam, x, y, z, dt, ground): cam set from the thing's feet (fov and near too; ground(x, z), when
// given, keeps a lower eye 1.4 over a rise behind); move(x, z, out): a push on the screen as a way on the ground, [x, z]
// (up: away from the eye, however far it's turned). Nothing made as it runs.
//
// How it goes round is its mode (o.mode, or set(mode) later):
//   "fixed"   as above and as it always was: the push is the turning speed, at once, and nothing else moves the eye.
//   "orbit"   the eye circles the thing and stays where it's left: it never swings by itself.
//   "action"  the eye sits behind the thing: turned by hand it stays a moment (rest), then, while the thing walks, it
//             eases round behind the way it's heading (heading(yaw, speed) each frame says which way and how fast,
//             0 … 1; back, 0.6: how quickly, gently on purpose: a push is a way from the eye, so a sideways walk bends into a
//             wide circle as the eye comes round, and a quicker eye makes it a tight one). Walking straight at the eye
//             doesn't swing it. hold(true) (a button held, or the mouse) is free
//             look: nothing eases back until it's let go.
// In orbit and action the turning has weight: a push is first cleared of a stick's play (dead, 0.1, taken off the
// whole push, and a little of one axis off the other: a sideways push with some up in it doesn't lift the eye), then
// curved (curve, 1.4: small pushes finer), and the turning speed runs up to it and back down by time (accel, 14 a
// second), worked out exactly for the frame's length, so it's the same turn at 30 frames a second as at 60. look(dx,
// dy) turns it by an amount instead (radians round; of the way between the eyes): a mouse or a finger dragged.
// zoom(d) brings the eye nearer or farther along its own line (steps of an eighth, within zooms, [0.6, 1.5], eased).
// And the eye is pulled in along its line when something is between it and the thing: ground (the ground given to
// follow()) or o.blocked(x, y, z) → true inside a wall; in at once, out again slowly. near comes in with it, so the
// thing itself is never cut away. eye[0], eye[1] and eye[5] are the eye as pulled and zoomed, and k how much (1: not).
// mouse(ok) listens for a mouse on the page (none for a finger: the touch controls are the right stick): dragged with
// a button held it looks round, the wheel zooms; ok() says when (not in a menu). Nothing made as it runs.
const FOLLOW_STEPS = 6;
function Follow(o) {
  o = o || {}; this.eyes = o.eyes || [[13, 10, 1, 1, 0.66, 0.5]]; this.h = U.clamp(o.h || 0, 0, 1); this.turn = o.turn || 0; this.goal = null;
  this.ease = o.ease || 8; this.snap = o.snap || 12; this.turnRate = o.turnRate || 2.4; this.liftRate = o.liftRate || 0.9; this.glide = o.glide || 2.5;
  this.eye = new Float32Array(6); this.fx = null; this.fy = 0; this.fz = 0;
  this.mode = o.mode || "fixed"; this.dead = o.dead == null ? 0.1 : o.dead; this.curve = o.curve || 1.4; this.accel = o.accel || 14;
  this.rest = o.rest == null ? 0.8 : o.rest; this.back = o.back || 0.6; this.zooms = o.zooms || [0.6, 1.5]; this.blocked = o.blocked || null;
  this.px = 0; this.py = 0; this.tv = 0; this.lv = 0; this.idle = 99; this.free = false; this.drag = false; this.hy = 0; this.go = 0;
  this.zoomTo = 1; this.zoomNow = 1; this.pull = 1; this.k = 1;
}
Follow.prototype = {
  at(h) {
    const E = this.eyes, n = E.length - 1, e = this.eye;
    if (!n) { for (let j = 0; j < 6; j++) e[j] = E[0][j]; return e; }
    const k = U.clamp(h, 0, 1) * n, i = Math.min(n - 1, Math.floor(k)), f = k - i, a = E[i], b = E[i + 1];
    for (let j = 0; j < 6; j++) e[j] = a[j] + (b[j] - a[j]) * f;
    return e;
  },
  set(mode) { this.mode = mode; this.tv = this.lv = this.px = this.py = 0; this.idle = 99; this.free = this.drag = false; if (mode === "fixed") { this.zoomTo = this.zoomNow = this.pull = this.k = 1; } return this; },
  steer(dt, x, y) {
    if (this.mode === "fixed") {
      if (x) this.turn = (this.turn - x * this.turnRate * dt) % TAU;
      if (y) { this.h = U.clamp(this.h - y * this.liftRate * dt, 0, 1); this.goal = null; }
      return;
    }
    const d = this.dead, ax = Math.abs(x), ay = Math.abs(y);
    let qx = Math.max(0, ax - d - ay * 0.35), qy = Math.max(0, ay - d - ax * 0.35);
    qx = Math.pow(Math.min(1, qx / (1 - d)), this.curve); qy = Math.pow(Math.min(1, qy / (1 - d)), this.curve);
    this.px = x < 0 ? -qx : qx; this.py = y < 0 ? -qy : qy;      // (the push, kept for follow(): it runs the speeds up to it)
  },
  look(dx, dy) {
    if (dx) this.turn = (this.turn - dx) % TAU;
    if (dy) { this.h = U.clamp(this.h - dy, 0, 1); this.goal = null; }
    this.idle = 0;
  },
  zoom(d) { this.zoomTo = U.clamp(this.zoomTo * (d > 0 ? 1.125 : 1 / 1.125), this.zooms[0], this.zooms[1]); },
  hold(on) { this.free = !!on; },
  heading(yaw, speed) { this.hy = yaw; this.go = speed > 1 ? 1 : speed > 0 ? speed : 0; },
  behind(yaw) { this.turn = (yaw + Math.PI) % TAU; this.tv = 0; this.idle = 99; return this; },
  to(h) { this.goal = U.clamp(h, 0, 1); },
  follow(cam, x, y, z, dt, ground) {
    dt = dt || 0.016;
    const live = this.mode !== "fixed";
    if (live) {
      // the turning and lifting speeds run up to the push by time: exactly, for a push held through the frame
      const f = Math.exp(-this.accel * dt), wt = -this.px * this.turnRate, wl = -this.py * this.liftRate, g = (1 - f) / this.accel;
      const dturn = wt * dt + (this.tv - wt) * g, dl = wl * dt + (this.lv - wl) * g;
      this.tv = wt + (this.tv - wt) * f; this.lv = wl + (this.lv - wl) * f;
      if (this.px || this.py || this.free || this.drag) this.idle = 0; else this.idle += dt;
      if (Math.abs(this.tv) < 1e-4 && !wt) this.tv = 0; else this.turn = (this.turn + dturn) % TAU;
      if (Math.abs(this.lv) < 1e-4 && !wl) this.lv = 0; else { this.h = U.clamp(this.h + dl, 0, 1); if (this.py) this.goal = null; if (this.h <= 0 || this.h >= 1) this.lv = 0; }
      this.px = this.py = 0;                           // (a push lasts the frame it was given in)
      if (this.mode === "action" && this.go > 0.05 && this.idle > this.rest) {
        // round behind the way it's heading: quickest when that's across the view, not at all straight at the eye
        const off = Math.sin(this.hy + Math.PI - this.turn), into = U.clamp((this.idle - this.rest) * 2, 0, 1);
        this.turn = (this.turn + off * (1 - Math.exp(-this.back * this.go * into * dt))) % TAU;
      }
      this.zoomNow += (this.zoomTo - this.zoomNow) * (1 - Math.exp(-10 * dt));
      if (Math.abs(this.zoomTo - this.zoomNow) < 0.002) this.zoomNow = this.zoomTo;
    }
    if (this.goal != null) { const d = this.goal - this.h; this.h += U.clamp(d, -this.glide * dt, this.glide * dt); if (Math.abs(d) < 0.002) { this.h = this.goal; this.goal = null; } }
    if (this.fx == null || Math.abs(this.fx - x) > this.snap || Math.abs(this.fz - z) > this.snap) { this.fx = x; this.fy = y; this.fz = z; }
    else { const k = 1 - Math.exp(-this.ease * dt); this.fx += (x - this.fx) * k; this.fy += (y - this.fy) * k; this.fz += (z - this.fz) * k; }
    const e = this.at(this.h), bx = Math.sin(this.turn), bz = Math.cos(this.turn);
    if (live) {
      // is anything between the thing's chest and the eye? walked out along the line: the eye stops short of it
      const cy = 1.2, up = e[0] - cy, back = e[1] * this.zoomNow, rise = up * this.zoomNow;
      let clear = 1;
      for (let i = 1; i <= FOLLOW_STEPS; i++) {
        const t = i / FOLLOW_STEPS;
        if (!this.shut(ground, bx, bz, back, cy, rise, t)) continue;
        let lo = (i - 1) / FOLLOW_STEPS, hi = t;         // (and where between the last clear step and this one: halved three times)
        for (let j = 0; j < 3; j++) { const m = (lo + hi) / 2; if (this.shut(ground, bx, bz, back, cy, rise, m)) hi = m; else lo = m; }
        clear = Math.max(0.2, lo); break;
      }
      this.pull += (clear - this.pull) * (clear < this.pull ? 1 - Math.exp(-22 * dt) : 1 - Math.exp(-2.5 * dt));
      if (clear === 1 && this.pull > 0.998) this.pull = 1;   // (all the way out: exactly, so k is 1 again)
      const k = this.k = this.zoomNow * this.pull;
      e[0] = cy + up * k; e[1] = e[1] * k; e[5] = Math.max(0.5, e[5] * Math.min(1, k));
    }
    cam.tx = this.fx - bx * e[3]; cam.tz = this.fz - bz * e[3]; cam.ty = this.fy + e[2];
    cam.x = this.fx + bx * e[1]; cam.z = this.fz + bz * e[1]; cam.y = this.fy + e[0];
    if (ground && (this.h > 0 || live)) cam.y = Math.max(cam.y, ground(cam.x, cam.z) + (live ? 0.6 : 1.4));
    cam.fov = e[4]; cam.near = e[5]; cam.roll = 0; cam.yaw = Math.PI + this.turn;
    return cam;
  },
  shut(ground, bx, bz, back, cy, rise, t) {            // (is the line's point t of the way out under the ground or in a wall?)
    const sx = this.fx + bx * back * t, sz = this.fz + bz * back * t, sy = this.fy + cy + rise * t;
    return (ground && sy < ground(sx, sz) + 0.35) || (this.blocked && this.blocked(sx, sy, sz)) || false;
  },
  move(x, z, out) { const c = Math.cos(this.turn), s = Math.sin(this.turn); out = out || [0, 0]; out[0] = x * c + z * s; out[1] = -x * s + z * c; return out; },
  mouse(ok) {
    if (this.moused) return this; this.moused = true;
    let lx = 0, ly = 0;
    const on = () => this.mode !== "fixed" && (!ok || ok()), up = e => { if (e.pointerType === "touch") return; this.drag = false; };
    addEventListener("pointerdown", e => { if (e.pointerType === "touch" || !on()) return; this.drag = true; lx = e.clientX; ly = e.clientY; });
    addEventListener("pointermove", e => {
      if (!this.drag || e.pointerType === "touch") return;
      if (!e.buttons || !on()) { this.drag = false; return; }
      const span = Math.max(320, innerHeight);          // (the picture's height dragged across: most of the way round)
      this.look((e.clientX - lx) / span * 3.5, (e.clientY - ly) / span * 1.6); lx = e.clientX; ly = e.clientY;
    });
    addEventListener("pointerup", up); addEventListener("pointercancel", up); addEventListener("blur", () => { this.drag = false; });
    addEventListener("wheel", e => { if (e.deltaY && on()) this.zoom(e.deltaY); }, { passive: true });
    addEventListener("contextmenu", e => { if (on()) e.preventDefault(); });
    return this;
  }
};
// ---------------------------------------------------------------- playing by pointing: what's under the pointer, a way there
// For a game played with a mouse (click to walk, click to act, a menu on the right button), the same in GL and in 2D:
// Pick works from the game's own project(x, y, z, w, h, out) (a world point on the picture), so it needs nothing of the
// camera or the renderer. Pick.ground finds the ground under a point of the picture by Newton's method on the picture's x
// and y (five or six steps; a step is two projections and the ground's height); Pick.thing finds which of a list of
// things the point is on. Nothing is made as they run but what they return in out.
const PICKP = new Float64Array(3), PICKQ = new Float64Array(3);
const Pick = {
  // ground(x, z) → its height there; sx sy on a picture w × h; x0 z0 where to start (the player). out [x, z], or null
  // when the point is past the horizon or further than far (60 m) from x0 z0.
  ground(project, ground, sx, sy, w, h, x0, z0, out, far) {
    const F = far || 60, P = PICKP, Q = PICKQ; let x = x0, z = z0;
    for (let k = 0; k < 14; k++) {
      if (!project(x, ground(x, z), z, w, h, P)) return null;
      const ex = sx - P[0], ey = sy - P[1];
      if (ex * ex + ey * ey < 0.25) break;
      const e = 0.05 + Math.min(1, Math.abs(x - x0) + Math.abs(z - z0)) * 0.05;
      if (!project(x + e, ground(x + e, z), z, w, h, Q)) return null;
      const a = (Q[0] - P[0]) / e, c = (Q[1] - P[1]) / e;
      if (!project(x, ground(x, z + e), z + e, w, h, Q)) return null;
      const b = (Q[0] - P[0]) / e, d = (Q[1] - P[1]) / e, det = a * d - b * c;
      if (Math.abs(det) < 1e-9) return null;
      let dx = (d * ex - b * ey) / det, dz = (a * ey - c * ex) / det; const l = Math.sqrt(dx * dx + dz * dz);
      if (l > 12) { dx *= 12 / l; dz *= 12 / l; }        // (no leap past a hill: a step at a time)
      x += dx; z += dz;
      if (Math.abs(x - x0) > F || Math.abs(z - z0) > F) return null;
    }
    out[0] = x; out[1] = z; return out;
  },
  // which of list (each {x, y?, z}; tall(t): its height, 1.6 when left out; base(t): where it stands, t.y when left out) the point sx sy is on: the one whose middle
  // is nearest: within its drawn height up and down and half that across (a lamp is thin), or at least near pixels (20)
  // of it; ok(t) to skip some. null: none. (A thing
  // right at the eye is drawn huge, off the picture: no more than a quarter of the picture's height counts, or it would
  // be "near" every point.)
  thing(project, list, sx, sy, w, h, o) {
    o = o || {}; const near = o.near || 20, P = PICKP, Q = PICKQ; let best = null, bk = 1;
    for (let i = 0; i < list.length; i++) {
      const t = list[i]; if (o.ok && !o.ok(t)) continue;
      const tall = o.tall ? o.tall(t) : 1.6, y = o.base ? o.base(t) : t.y || 0;
      if (!project(t.x, y + tall * 0.5, t.z, w, h, P) || !project(t.x, y + tall, t.z, w, h, Q)) continue;
      const r = Math.min(Math.max(near, Math.abs(Q[1] - P[1]) * 1.15), h * 0.25), rx = Math.max(near, r * 0.5), dx = (sx - P[0]) / rx, dy = (sy - P[1]) / r, k = Math.sqrt(dx * dx + dy * dy);
      if (k < bk) { bk = k; best = t; }
    }
    return best;
  }
};
// A way over open ground from one point to another round what's in the way: walk(x, z) says whether a point can be
// stood on. A grid of cell metres (0.5) within reach metres (40) of the start, searched nearest-first toward the goal
// (A*: steps across and corner to corner), then pulled straight: only the corners a straight line can't cut are kept.
// Returns [[x, z], …] ending at the goal (a goal that can't be stood on, in a wall or in water: the first point short of
// it, on the line back to the start, that can be), or as near it as can be reached; [] when there's no way. Its arrays are made
// once and kept; the way returned is new (a click's worth, never a frame's).
function Route(o) {
  o = o || {}; this.cell = o.cell || 0.5; this.reach = o.reach || 40;
  this.n = Math.ceil(this.reach * 2 / this.cell) + 1; const N = this.n * this.n;
  this.g = new Float32Array(N); this.from = new Int32Array(N); this.seen = new Uint32Array(N); this.shut = new Uint32Array(N); this.mark = 0;
  this.heap = new Int32Array(N); this.hf = new Float32Array(N);
}
Route.prototype = {
  find(walk, x0, z0, x1, z1) {
    const c = this.cell, n = this.n, R = this.reach, ox = x0 - R, oz = z0 - R, g = this.g, from = this.from, seen = this.seen, shut = this.shut, heap = this.heap, hf = this.hf;
    const mark = ++this.mark, at = (i, j) => j * n + i;
    if (!walk(x1, z1)) {                              // (a goal in a wall or in water: the nearest point short of it that can be stood on, on the way to it)
      const dx = x0 - x1, dz = z0 - z1, l = Math.sqrt(dx * dx + dz * dz), st = c * 0.5, ox = x0 - this.reach, oz = z0 - this.reach;
      for (let d = st; d < l; d += st) {
        const px = x1 + dx * d / l, pz = z1 + dz * d / l;
        if (walk(px, pz) && walk(ox + Math.round((px - ox) / c) * c, oz + Math.round((pz - oz) / c) * c)) { x1 = px; z1 = pz; break; }   // (its cell too)
      }
    }
    let gi = Math.round((x1 - ox) / c), gj = Math.round((z1 - oz) / c);
    gi = U.clamp(gi, 0, n - 1); gj = U.clamp(gj, 0, n - 1);
    const si = Math.round((x0 - ox) / c), sj = Math.round((z0 - oz) / c), s = at(si, sj), goal = at(gi, gj);
    const est = (i, j) => { const dx = Math.abs(i - gi), dz = Math.abs(j - gj); return (dx + dz + (1.4142 - 2) * Math.min(dx, dz)) * c; };
    let hn = 0;
    const push = (k, f) => { let i = hn++; while (i > 0) { const p = (i - 1) >> 1; if (hf[p] <= f) break; heap[i] = heap[p]; hf[i] = hf[p]; i = p; } heap[i] = k; hf[i] = f; };
    const pop = () => { const top = heap[0], k = heap[--hn], f = hf[hn]; let i = 0; for (;;) { let m = i * 2 + 1; if (m >= hn) break; if (m + 1 < hn && hf[m + 1] < hf[m]) m++; if (hf[m] >= f) break; heap[i] = heap[m]; hf[i] = hf[m]; i = m; } heap[i] = k; hf[i] = f; return top; };
    seen[s] = mark; g[s] = 0; from[s] = -1; push(s, est(si, sj));
    let best = s, bestH = est(si, sj), steps = 0;
    while (hn && steps++ < 30000) {
      const k = pop(); if (shut[k] === mark) continue; shut[k] = mark;
      const i = k % n, j = (k / n) | 0, h = est(i, j);
      if (h < bestH) { bestH = h; best = k; }
      if (k === goal) break;
      for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
        if (!di && !dj) continue; const ni = i + di, nj = j + dj; if (ni < 0 || nj < 0 || ni >= n || nj >= n) continue;
        const m = at(ni, nj); if (shut[m] === mark) continue;
        const wx = ox + ni * c, wz = oz + nj * c;
        if (!walk(wx, wz)) { shut[m] = mark; continue; }
        if (di && dj && (!walk(ox + (i + di) * c, oz + j * c) || !walk(ox + i * c, oz + (j + dj) * c))) continue;   // (no corner cut past a wall)
        const ng = g[k] + (di && dj ? 1.4142 : 1) * c;
        if (seen[m] === mark && ng >= g[m]) continue;
        seen[m] = mark; g[m] = ng; from[m] = k; push(m, ng + est(ni, nj));
      }
    }
    const end = shut[goal] === mark ? goal : best, cells = [];
    for (let k = end; k >= 0; k = from[k]) cells.push(k);
    cells.reverse();
    if (cells.length < 2 && end === s) return [];
    const way = [], pt = k => [ox + (k % n) * c, oz + ((k / n) | 0) * c];
    let ax = x0, az = z0;
    for (let q = 1; q < cells.length; q++) {          // (pulled straight: a corner is kept only where the line from the last kept one can't reach the next cell)
      const nx = pt(cells[q]);
      if (q + 1 < cells.length) { const nn = pt(cells[q + 1]); if (this.clear(walk, ax, az, nn[0], nn[1])) continue; }
      way.push(nx); ax = nx[0]; az = nx[1];
    }
    if (end === goal && way.length) way[way.length - 1] = [x1, z1];
    return way;
  },
  clear(walk, ax, az, bx, bz) {                       // (can a straight walk from a to b be made? looked at every half cell)
    const dx = bx - ax, dz = bz - az, l = Math.sqrt(dx * dx + dz * dz), k = Math.ceil(l / (this.cell * 0.5));
    for (let i = 1; i <= k; i++) if (!walk(ax + dx * i / k, az + dz * i / k)) return false;
    return true;
  }
};
// A click told from a drag, for a game that plays by pointing: on(button, x, y, e) when a button goes down and comes up
// within slop pixels (6) of where it went down and within hold ms (450); button 0 the left, 2 the right. A drag is the
// camera's (Follow.mouse) and is left alone. ok() says when (not in a menu). The right button's own menu is kept off.
// Touch is left to the game's drawn controls (pad.js), unless touch: true, when a tap that misses them is a left click
// (on(0, x, y, {pointerType: "touch"})) and a hold (still for half a second) the right button. hover(x, y) is told where a mouse rests over el, at most every `every` ms (100),
// again every `again` ms while it rests there (the world moving under a still mouse: 0, never), and hover(null) when it
// leaves (el, or the page when el is the window, or the window losing the keyboard) or a button goes down (what's
// under it shown: a name, a cursor).
function Pointer(o) {
  this.on = o.on; this.ok = o.ok || null; this.slop = o.slop || 6; this.hold = o.hold || 450; this.x = 0; this.y = 0; this.t = 0; this.b = -1;
  const el = o.el || window;
  if (o.touch) { const T = TOUCH(); if (T) T.onTap(t => {   // (a tap: the left button; a hold: the right, for what can be done there)
    if ((t.kind !== "tap" && t.kind !== "hold") || (this.ok && !this.ok())) return false;
    this.on(t.kind === "hold" ? 2 : 0, t.x, t.y, { pointerType: "touch" }); return true; }, { hold: true }); }
  if (o.hover) {
    const every = o.every || 100, again = o.again || 0; let last = 0, hx = 0, hy = 0, due = 0, inside = false;
    const tell = () => { if (due) clearTimeout(due); due = 0; last = performance.now(); o.hover(hx, hy); if (again && inside) due = setTimeout(tell, again); };
    el.addEventListener("pointermove", e => { if (e.pointerType === "touch" || e.buttons) return; hx = e.clientX; hy = e.clientY; inside = true;
      const t = performance.now(); if (t - last >= every) tell(); else if (!due || again) { if (due) clearTimeout(due); due = setTimeout(tell, every - (t - last)); } });
    const gone = () => { inside = false; if (due) { clearTimeout(due); due = 0; } o.hover(null); };
    (el === window ? document.documentElement : el).addEventListener("pointerleave", gone); if (el === window) addEventListener("blur", gone);
    el.addEventListener("pointerdown", e => { if (e.pointerType !== "touch") gone(); });
  }
  el.addEventListener("pointerdown", e => { if (e.pointerType === "touch" || (this.ok && !this.ok())) { this.b = -1; return; } this.b = e.button; this.x = e.clientX; this.y = e.clientY; this.t = performance.now(); });
  el.addEventListener("pointerup", e => {
    if (e.pointerType === "touch" || e.button !== this.b) return; const b = this.b; this.b = -1;
    if (this.ok && !this.ok()) return;
    if (Math.abs(e.clientX - this.x) > this.slop || Math.abs(e.clientY - this.y) > this.slop || performance.now() - this.t > this.hold) return;
    this.on(b, e.clientX, e.clientY, e);
  });
  el.addEventListener("contextmenu", e => { if (!this.ok || this.ok()) e.preventDefault(); });
}
// A small menu at the pointer (the right button's): items [{name, act}], shown over the picture at x y (the page's
// pixels) in the parent element, its look the game's own (className, "pop" by default). Picks by click; Escape, a click
// elsewhere or close() shuts it. One for a game, kept: show() fills it anew.
function Popup(parent, className) {
  this.el = document.createElement("div"); this.el.className = className || "pop"; this.el.hidden = true; this.items = [];
  this.el.addEventListener("pointerup", e => { const d = e.target.closest("[data-i]"); if (!d) return; e.stopPropagation(); const it = this.items[+d.dataset.i]; this.close(); if (it && it.act) it.act(); });
  this.el.addEventListener("pointerdown", e => e.stopPropagation());
  this.el.addEventListener("contextmenu", e => e.preventDefault());
  addEventListener("pointerdown", e => { if (!this.el.hidden && !this.el.contains(e.target)) this.close(); }, true);
  addEventListener("keydown", e => { if (e.key === "Escape" && !this.el.hidden) { this.close(); e.stopPropagation(); } }, true);
  parent.appendChild(this.el);
}
Popup.prototype = {
  get open() { return !this.el.hidden; },
  show(x, y, items, title) {
    this.items = items; const r = this.el.parentNode.getBoundingClientRect();
    this.el.innerHTML = (title ? '<div class="pt">' + U.esc(title) + "</div>" : "") + items.map((it, i) => '<div class="pi" data-i="' + i + '">' + U.esc(it.name) + "</div>").join("");
    this.el.hidden = false;
    const w = this.el.offsetWidth, h = this.el.offsetHeight;
    this.el.style.left = U.clamp(x - r.left - w / 2, 4, r.width - w - 4) + "px"; this.el.style.top = U.clamp(y - r.top + 6, 4, r.height - h - 4) + "px";
    return this;
  },
  close() { this.el.hidden = true; this.items = []; }
};
// draw a frame of either renderer from a camera (GL: begin() with the same view the 2D one gets)
function viewOf(cam) {
  const dx = cam.tx - cam.x, dz = cam.tz - cam.z, hd = Math.sqrt(dx * dx + dz * dz) || 1;
  return { yaw: Math.atan2(dx, dz), pitch: Math.atan2(cam.y - cam.ty, hd) };
}

// ---------------------------------------------------------------- input: the controller first (pad.js), the keyboard too
// The box turns a controller's buttons into keys as well (arrows, Enter, Back…, for its menus): while a controller is
// there, such a key waits a moment and is dropped when the controller itself was just pressed (so nothing happens
// twice); a remote's or the phone's keys still come through. Back (B, or a remote's Back) on the game's top screen is
// left to the box: it leaves the game. o: { keys: {key: action}, on(action, how, who), top() → ms since the top screen
// showed, or 0, joined(n), left(n) }. who: the player whose controller it was (1, 2, …: pad.js numbers them as they
// come), or 0 for a key (the keyboard, a remote, the phone). joined(n) and left(n): a controller became player n, or
// player n's went away. input.player(n) reads player n's controller alone; the rest of Input is everyone's at once.
const ECHO = /^(Arrow|Enter$|NumpadEnter$|Escape$|Backspace$|BrowserBack$|GoBack$|Media|\/$)/;
const BACKS = /^(Escape|Backspace|BrowserBack|GoBack)$/;
const NOPAD = { n: 0, on() {}, held: () => false, button: () => false, stick: () => ({ x: 0, y: 0 }), stick2: () => ({ x: 0, y: 0 }), trigger: () => 0,
  rumble() {}, active: () => false, connected: () => false, kind: () => null, label: b => b };   // (no pad.js: nobody)
function Input(o) {
  this.o = o; this.k = {}; this.q = []; this.lastPad = -1e9;
  const pad = window.SofaPad;
  if (pad) pad.on((b, how, p) => { if (b === "connected") { if (o.connected) o.connected(); return; } this.lastPad = performance.now(); o.on(b, how, p && p.n || 1); });
  if (pad && pad.players) { pad.on("joined", p => { if (o.joined) o.joined(p.n); }); pad.on("left", p => { if (o.left) o.left(p.n); }); }
  addEventListener("keydown", e => {
    const back = BACKS.test(e.key) || e.code === "BrowserBack", top = o.top ? o.top() : 0;
    if (back && top && performance.now() - top > 500) return;      // the box's: out of the game
    const act = o.keys[e.key] || o.keys[e.code];
    if (act || back) e.preventDefault();
    if (!act) return;
    if (pad && (pad.real ? pad.real() : pad.connected()) && ECHO.test(e.key)) { if (!e.repeat) this.q.push({ act, t: performance.now(), down: true }); return; }
    this.k[act] = true; o.on(act, e.repeat ? "repeat" : "press", 0);
  });
  addEventListener("keyup", e => {
    const act = o.keys[e.key] || o.keys[e.code]; if (!act) return;
    if (pad && (pad.real ? pad.real() : pad.connected()) && ECHO.test(e.key)) { this.q.push({ act, t: performance.now(), down: false }); return; }
    this.k[act] = false; o.on(act, "release", 0);
  });
  addEventListener("blur", () => { for (const a in this.k) this.k[a] = false; });
}
Input.prototype = {
  tick(now) {
    while (this.q.length && now - this.q[0].t > 60) {
      const e = this.q.shift();
      if (this.lastPad > e.t - 300 || (window.SofaPad && window.SofaPad.active())) continue;   // the controller's own echo
      this.k[e.act] = e.down; this.o.on(e.act, e.down ? "press" : "release", 0);
    }
  },
  // player n's own controller (pad.js's player: held, button, stick, stick2, trigger, rumble, label, kind, active,
  // connected), the same object for good; players(): the numbers of those who have joined so far
  player(n) { const pad = window.SofaPad; return pad && pad.player ? pad.player(n) : NOPAD; },
  players() { const pad = window.SofaPad; return pad && pad.players ? pad.players().map(p => p.n) : []; },
  held(a) { return (window.SofaPad && window.SofaPad.held(a)) || !!this.k[a]; },
  key(a) { return !!this.k[a]; },
  stick() { return window.SofaPad ? window.SofaPad.stick() : { x: 0, y: 0 }; },
  pad() { return !!(window.SofaPad && window.SofaPad.connected()); },
  // a button's name as the player knows it: the controller's (A, or ✕ on a PlayStation one), or the key's
  label(a, keyNames) { return this.pad() ? window.SofaPad.label(a) : (keyNames || {})[a] || a; },
  kbd(a, keyNames) { return "<kbd>" + U.esc(this.label(a, keyNames)) + "</kbd>"; }
};

// ---------------------------------------------------------------- menus: screens of .item elements, worked with the
// arrows, A to choose and B for back. o: { screens: { name: { grid: columns, row: true (left and right), back:
// "screen" or function, enter(el), options: [{k, name, vals, names}] with values (an object) and changed(k, v), tilt:
// "Tilt to steer" (that option added on a touch screen with a tilt sensor), touch: [["x", "Salvage"]] (a touch
// screen's buttons for what's pressed on this screen besides choosing: beside ◀ Back) } },
// top: the top screen's name, choose(el, act, screen), sound(name) }
// On a touch screen an item is tapped (an option's ◀ half goes back a value, the rest on), and a screen with a way
// back has a Back button at its top left.
let MENU = null;                                     // (the menu showing now: the touch controls aren't drawn under it)
function Menu(o) {
  this.o = o; this.at = null; this.i = 0; this.topAt = 0;
  const T = TOUCH(); if (T) T.onTap(t => this.tap(t));
  this.pointer();
}
Menu.prototype = {
  // a mouse: the item under it is the one chosen (once it moves: a list that scrolls or is made again under a still
  // mouse keeps the keys' choice), and a click chooses it as a tap does. A finger drawn along a list longer than its
  // box (overflow-y: auto) scrolls it: the page's own scrolling is off on a touch screen (pad.js).
  pointer() {
    let at = null, list = null, y = 0;
    const here = t => { const el = this.at && t && t.closest ? this.el(this.at) : null; return !!el && el.contains(t); };
    addEventListener("pointerdown", e => {
      const on = here(e.target); at = on && e.pointerType === "mouse" && e.button === 0 ? this.at : null; list = null; y = e.clientY;
      if (on && e.pointerType === "touch") for (let n = e.target; n && n.nodeType === 1 && !list; n = n.parentElement) if (n.scrollHeight > n.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(n).overflowY)) list = n;
    });
    addEventListener("pointermove", e => {
      if (e.pointerType === "touch") { if (list) { list.scrollTop += y - e.clientY; y = e.clientY; } return; }
      if (!(e.movementX || e.movementY) || !here(e.target)) return;
      const el = e.target.closest(".item"), i = el ? this.items().indexOf(el) : -1; if (i >= 0 && i !== this.i) this.focus(i);
    });
    addEventListener("pointerup", e => { const was = at; at = list = null; if (was && was === this.at && e.pointerType === "mouse" && e.button === 0) this.tap({ kind: "tap", x: e.clientX, y: e.clientY, target: e.target }); });
    addEventListener("pointercancel", () => { at = list = null; });
  },
  el(name) { return (this.o.screens[name] || {}).el || document.getElementById(name); },
  items() { return this.at ? Array.from(this.el(this.at).querySelectorAll(".item")) : []; },
  show(name, keep) {
    for (const n in this.o.screens) { const e = this.el(n); if (e) e.classList.toggle("hidden", n !== name); }
    if (name === this.o.top && this.at !== name) this.topAt = performance.now();
    this.at = name; MENU = this; if (!keep) this.i = 0;
    const S = this.o.screens[name];
    this.chip(name, S);
    if (S.enter) { const i = S.enter(this.el(name)); if (typeof i === "number" && !keep) this.i = i; }
    if (S.options && S.tilt && !S.options.some(o => o.k === "tilt")) { const t = tiltOption(S.tilt); if (t) S.options.push(t); }   // (a touch screen with a tilt sensor)
    if (S.options) this.renderOptions();
    this.focus(this.i);
  },
  hide() { for (const n in this.o.screens) { const e = this.el(n); if (e) e.classList.add("hidden"); } this.at = null; if (MENU === this) MENU = null; },
  chip(name, S) {                                    // (touch) ◀ Back on a screen with a way back, and its own buttons
    const T = TOUCH(); if (!T || !(T.on || this.chips)) return;   // (no touch screen, none made: nothing to do)
    const el = this.el(name); if (!el) return;
    let c = el.querySelector(":scope > .sofa-tbar");
    if (!(T.on && (S.back || S.touch))) { if (c) c.style.display = "none"; return; }
    if (!c) {
      c = document.createElement("div"); c.className = "sofa-tbar"; this.chips = true;
      for (const [b, t] of (S.back ? [["back", "◀ Back"]] : []).concat(S.touch || [])) { const e = document.createElement("div"); e.className = "sofa-tbtn"; e.dataset.b = b; e.textContent = t; c.appendChild(e); }
      el.appendChild(c);
    }
    c.style.display = "";
  },
  tap(t) {                                           // (touch) true when the tap was on this menu
    if (!this.at || t.kind !== "tap" || !t.target || !t.target.closest) return false;
    const el = this.el(this.at); if (!el || !el.contains(t.target)) return false;
    const tb = t.target.closest(".sofa-tbtn");
    if (tb) { if (tb.dataset.b === "back") this.back(); else TOUCH().press(tb.dataset.b); return true; }
    const item = t.target.closest(".item"), it = this.items(), i = item ? it.indexOf(item) : -1;
    if (i < 0) return true;
    const S = this.o.screens[this.at];
    this.focus(i);
    if (S.options && !item.dataset.do) { const b = item.querySelector("b"), r = b && b.getBoundingClientRect(); this.change(i, r && t.x < r.left + r.width / 2 ? -1 : 1, true); return true; }
    if (this.o.sound) this.o.sound("ok");
    this.o.choose(item, item.dataset.do, this.at);
    return true;
  },
  top() { return this.at === this.o.top ? this.topAt : 0; },
  focus(i) {
    const it = this.items(); if (!it.length) return;
    this.i = U.clamp(i, 0, it.length - 1);
    it.forEach((e, k) => e.classList.toggle("on", k === this.i));
  },
  move(d) { const before = this.i; this.focus(this.i + d); if (this.i !== before && this.o.sound) this.o.sound("move"); },
  button(b, how) {                                  // true when the menu took it
    if (!this.at) return false;
    const S = this.o.screens[this.at], cols = S.grid || 1, it = this.items();
    if (b === "up") { if (!S.row) this.move(-cols); }
    else if (b === "down") { if (!S.row) this.move(cols); }
    else if (b === "left" || b === "right") {
      const d = b === "left" ? -1 : 1;
      if (S.options) this.change(this.i, d); else if (S.grid || S.row) this.move(d);
    } else if (how !== "press") return true;
    else if (b === "a" || b === "start") {
      const el = it[this.i]; if (!el) return true;
      if (S.options && !el.dataset.do) this.change(this.i, 1);
      else { if (this.o.sound) this.o.sound("ok"); this.o.choose(el, el.dataset.do, this.at); }
    } else if (b === "b" || b === "back") this.back();
    return true;
  },
  back() {
    const S = this.o.screens[this.at]; if (!S || !S.back) return;
    if (this.o.sound) this.o.sound("move");
    if (typeof S.back === "function") S.back(); else this.show(S.back);
  },
  renderOptions() {
    const S = this.o.screens[this.at], v = S.values, T = TOUCH();
    if (T) for (const o of S.options) if (o.k === "tilt") v.tilt = T.wanted() ? 1 : 0;
    const list = S.list || this.el(this.at).querySelector(".menu");
    list.innerHTML = S.options.map(o => {
      const x = v[o.k], name = o.names ? o.names[x] : typeof x === "number" && o.vals.length > 5 ? "▮".repeat(x) + "▯".repeat(o.vals[o.vals.length - 1] - x) : x;
      return `<div class="item row"><span>${U.esc(o.name)}</span><b>◀ ${U.esc(name)} ▶</b></div>`;
    }).join("") + (S.extra || "");
    this.focus(this.i);
  },
  change(i, d, wrap) {
    const S = this.o.screens[this.at], o = S.options[i]; if (!o) return;
    const k = o.vals.indexOf(S.values[o.k]), n = o.vals.length, v = o.vals[wrap ? (k + d + n) % n : U.clamp(k + d, 0, n - 1)];
    if (v === S.values[o.k]) return;
    S.values[o.k] = v; if (this.o.sound) this.o.sound("move");
    const T = TOUCH(), at = this.at;
    if (o.k === "tilt" && T) T.tilt(!!v).then(ok => { if (!ok && S.values.tilt) { S.values.tilt = 0; if (this.at === at) this.renderOptions(); } });   // (asked here: it's a tap)
    if (S.changed) S.changed(o.k, v);
    this.renderOptions();
  }
};

// ---------------------------------------------------------------- packs: a game's own files, fetched while it plays (a
// region's creatures, a chapter's words), so not everything has to be in the page or in memory at once. Only files in the
// game's own folder, on the address the page came from: no other address can be named, and one that sends us elsewhere is
// refused. This is the only place the engine asks for a file; a game's page doesn't ask for any itself.
//   new Packs({base: the folder beside the page ("packs/"), keep: how many stay open (6), files: {name: {v, bytes}} (left
//     out: any name; v goes on the address, so a web cache can't give an old one; bytes: its size, for progress), most: the
//     largest taken (16 MB), open(bytes, name): what it becomes, or a promise of it (left out: a .json read, anything else its bytes),
//     close(value, name): gives back what that made (models on the graphics chip, pictures on a sheet)})
//   load(name, …): a promise of them all, open, in that order (they go to the front of the queue); it fails with the first
//     that can't be had, and the next load tries again
//   soon(name, …): fetched when there's time (one that failed, not again for half a minute); get(name): it, if it's open now, else null (and counted as used)
//   progress(name, …): 0 to 1; hold(name), release(name): never let go of while it's held (what's on the screen)
//   drop(name), clear()
// Past `keep`, the one used longest ago that nobody holds is closed. They open one at a time, never two in one go.
const PACK_NAME = /^(?:[a-z0-9_-]+\/)*[a-z0-9_-]+(?:\.[a-z0-9_-]+)*$/i, PACK_AT_ONCE = 2, PACK_WAIT = [400, 1500];
function Packs(o) {
  o = o || {}; this.base = o.base == null ? "packs/" : o.base; this.keep = o.keep || 6; this.files = o.files || null; this.most = o.most || 16777216; this.stall = o.stall || 20000;
  if (this.base && !PACK_NAME.test(this.base.replace(/\/$/, "") || "/")) throw new Error("Packs: a folder beside the page, not " + this.base);
  this.make = o.open || null; this.unmake = o.close || null; this.at = new Map(); this.failed = new Map(); this.queue = []; this.busy = 0; this.clock = 0; this.line = Promise.resolve();
}
Packs.prototype = {
  address(name) {
    const f = this.files && Object.prototype.hasOwnProperty.call(this.files, name) ? this.files[name] : null;
    if (typeof name !== "string" || !PACK_NAME.test(name) || (this.files && !f)) throw new Error("Packs: no such file, " + name);
    return this.base.replace(/([^/])$/, "$1/") + name + (f && f.v != null ? "?v=" + encodeURIComponent(f.v) : "");
  },
  want(name, first) {
    let p = this.at.get(name); if (p) { p.used = ++this.clock; if (first && p.state === "waiting") { this.queue.splice(this.queue.indexOf(p), 1); this.queue.unshift(p); } return p; }
    p = { name, url: this.address(name), state: "waiting", used: ++this.clock, held: 0, asked: 0, got: 0, all: (this.files && this.files[name].bytes) || 0, value: null, stop: null };
    p.done = new Promise((yes, no) => { p.yes = yes; p.no = no; }); p.done.catch(() => {});   // (nobody waiting for it: no complaint)
    this.failed.delete(name); this.at.set(name, p); if (first) this.queue.unshift(p); else this.queue.push(p); return p;
  },
  load(...names) {                                     // (what's asked for together is there together, even more than `keep`, till something else opens)
    let list; try { for (const n of names) this.address(n); list = names.slice().reverse().map(n => this.want(n, true)).reverse(); } catch (e) { return Promise.reject(e); }
    for (const p of list) p.asked++; const free = () => { for (const p of list) p.asked--; }, all = Promise.all(list.map(p => p.done)); all.then(free, free); this.next(); return all;
  },
  soon(...names) { for (const n of names) if (!(performance.now() - this.failed.get(n) < 30000)) this.want(n, false); this.next(); return this; },
  get(name) { const p = this.at.get(name); if (!p || p.state !== "open") return null; p.used = ++this.clock; return p.value; },
  progress(...names) { let t = 0; for (const n of names) { const p = this.at.get(n); t += !p ? 0 : p.state === "open" ? 1 : p.all ? Math.min(0.99, p.got / p.all) : 0; } return names.length ? t / names.length : 1; },
  hold(name) { const p = this.at.get(name); if (p) p.held++; return !!p; },
  release(name) { const p = this.at.get(name); if (p && p.held) { p.held--; this.tidy(); } },
  next() {
    while (this.busy < PACK_AT_ONCE && this.queue.length) {
      const p = this.queue.shift(); this.busy++; p.state = "coming";
      this.bring(p, 0).then(bytes => { this.busy--; this.next(); this.line = this.line.then(() => new Promise(go => setTimeout(() => { let w; try { w = this.open(p, bytes); } finally { go(w); } }, 0))); }, e => { this.busy--; this.fail(p, e); this.next(); });
    }
  },
  open(p, bytes) {
    if (this.at.get(p.name) !== p) return;             // (let go of while it was on its way)
    let v; try { v = this.make ? this.make(bytes, p.name) : /\.json$/i.test(p.name) ? JSON.parse(new TextDecoder().decode(bytes)) : bytes; } catch (e) { this.fail(p, e); return; }
    return v && typeof v.then === "function" ? v.then(x => this.opened(p, x), e => this.fail(p, e)) : this.opened(p, v);
  },
  opened(p, v) {
    if (this.at.get(p.name) !== p) { this.shut(v, p.name); return; }
    p.value = v; p.state = "open"; p.used = ++this.clock; p.yes(v); this.tidy(p);
  },
  shut(v, name) {                                      // (a close() that goes wrong says so, and stops nothing else)
    if (this.unmake) try { this.unmake(v, name); } catch (e) { setTimeout(() => { throw e; }, 0); }
  },
  fail(p, e) { if (this.at.get(p.name) === p) { this.at.delete(p.name); this.failed.set(p.name, performance.now()); } p.state = "gone"; p.no(e); },
  async bring(p, n) {                                  // its bytes; tried again after a moment when the line or the server failed, not when it isn't there
    const stop = p.stop = typeof AbortController === "function" ? new AbortController() : null; let timer = 0, late = false, cut = null; const quiet = new Promise((_, no) => { cut = no; }); quiet.catch(() => {});
    const alive = () => { clearTimeout(timer); timer = setTimeout(() => { late = true; if (stop) stop.abort(); cut(new Error("late")); }, this.stall); };
    try {
      alive(); const r = await Promise.race([quiet, fetch(p.url, { mode: "same-origin", credentials: "same-origin", redirect: "error", signal: stop ? stop.signal : undefined })]);
      if (!r.ok) throw Object.assign(new Error("Packs: " + p.name + " answered " + r.status), { final: r.status >= 400 && r.status < 500 && r.status !== 408 && r.status !== 429 });
      const big = () => Object.assign(new Error("Packs: " + p.name + " is too big"), { final: true });
      if (!p.all) p.all = +(r.headers && r.headers.get("Content-Length")) || 0; if (p.all > this.most) throw big();
      if (!r.body || !r.body.getReader) { const b = await Promise.race([quiet, r.arrayBuffer()]); if (b.byteLength > this.most) throw big(); p.got = b.byteLength; return b; }
      const rd = r.body.getReader(), parts = []; p.got = 0;
      for (;;) { const { done, value } = await Promise.race([quiet, rd.read()]); if (done) break; alive(); p.got += value.length; if (p.got > this.most) throw big(); parts.push(value); }
      const out = new Uint8Array(p.got); let at = 0; for (const c of parts) { out.set(c, at); at += c.length; } return out.buffer;
    } catch (e) {
      if (stop) stop.abort(); if (p.state === "gone" || e.final || n >= PACK_WAIT.length) throw late ? new Error("Packs: " + p.name + " stopped coming") : e;
      clearTimeout(timer); await new Promise(go => setTimeout(go, PACK_WAIT[n])); if (p.state === "gone") throw e; return this.bring(p, n + 1);
    } finally { clearTimeout(timer); }
  },
  tidy(but) {                                          // (never the one that has only just opened)
    let open = 0; for (const p of this.at.values()) if (p.state === "open") open++;
    while (open > this.keep) { let old = null; for (const p of this.at.values()) if (p.state === "open" && !p.held && !p.asked && p !== but && (!old || p.used < old.used)) old = p; if (!old) return; this.drop(old.name); open--; }
  },
  drop(name) {
    const p = this.at.get(name); if (!p) return false; this.at.delete(name); const was = p.state, v = p.value; p.state = "gone"; p.value = null;
    if (was === "open") { this.shut(v, name); return true; }
    if (was === "waiting") this.queue.splice(this.queue.indexOf(p), 1); else if (p.stop) p.stop.abort();
    p.no(new Error("Packs: " + name + " was let go")); return true;
  },
  clear() { for (const n of [...this.at.keys()]) this.drop(n); }
};

// ---------------------------------------------------------------- what's carried and what's worn (Slots): slots in a
// grid, the places a thing is worn beside them. It makes the elements of a Menu screen (each slot of the grid an .item),
// so the arrows, A and B, a remote's keys and a tap all work it as they work any menu; the game says what a slot shows,
// and its Menu's choose() what choosing one does.
// o: { grid, worn: the two elements; size: slots in the grid; act: a slot's data-do ("slot"); items(): what's carried, in
//   order; places: [[key, label], …] and wearing(key): what's worn there; show(item, worn) → { title, kind, col, mark,
//   emblem: an Emblem drawn in the slot, in col; pips: small dots in the slot's lower left corner, each a colour or
//   { col, hollow } (hollow: a ring, as an empty setting) } }
// A slot is <div class="slot item" data-do data-i>, an empty one also "empty"; what's worn is "slot worn-<key>". Pips
// are <span class="pips"> with their place and size in their own style (em: they go with the slot's lettering), so a
// page needs no CSS for them; a slot with pips is also position: relative, for their corner. No pips: as it always was.
function Slots(o) { this.o = o; }
Slots.prototype = {
  cell(it, i, place) {
    const o = this.o, tag = place == null ? ` item" data-do="${o.act || "slot"}" data-i="${i}` : ` worn-${U.esc(place[0])}`;
    if (!it) return `<div class="slot empty${tag}"><span class="k">${place ? U.esc(place[1]) : ""}</span></div>`;
    const s = o.show(it, !!place), pips = s.pips && s.pips.length ? Slots.pips(s.pips) : "";
    const style = s.col != null ? ` style="color:${U.hex(s.col)}${pips ? ";position:relative" : ""}"` : pips ? ` style="position:relative"` : "";
    if (s.icon) return `<div class="slot pic${tag}"${style} aria-label="${U.esc(s.title)}">${s.icon.svg(s.col == null ? 0xefe6d2 : s.col)}${s.mark ? `<span class="up">${U.esc(s.mark)}</span>` : ""}${pips}</div>`;   // (icon: a picture in place of the words)
    return `<div class="slot${tag}"${style}><span class="k">${U.esc(s.kind || "")}</span>${U.esc(s.title)}${s.mark ? `<span class="up">${U.esc(s.mark)}</span>` : ""}${s.emblem ? s.emblem.svg(s.col == null ? 0xefe6d2 : s.col) : ""}${pips}</div>`;
  },
  render() {
    const o = this.o, items = o.items(), cells = [];
    for (let i = 0; i < o.size; i++) cells.push(this.cell(items[i] || null, i, null));
    o.grid.innerHTML = cells.join("");
    if (o.worn) o.worn.innerHTML = o.places.map(p => this.cell(o.wearing(p[0]), -1, p)).join("");
    return this;
  }
};
// the pips' markup: a colour is a number (0xrrggbb), or a word or #hex as CSS has them; anything else is the slot's own
Slots.pips = function (list) {
  const css = c => typeof c === "number" ? U.hex(c) : typeof c === "string" && /^(#[0-9a-fA-F]{3,8}|[a-zA-Z]+)$/.test(c) ? c : "currentColor";
  return `<span class="pips" style="position:absolute;left:.45em;bottom:.4em;display:flex;gap:.25em;pointer-events:none">` + list.map(p => {
    const c = U.esc(css(p != null && typeof p === "object" ? p.col : p)), hollow = p != null && typeof p === "object" && p.hollow;
    return `<i style="width:.6em;height:.6em;border-radius:50%;box-sizing:border-box;${hollow ? "border:.14em solid " + c : "background:" + c}"></i>`;
  }).join("") + `</span>`;
};

// ---------------------------------------------------------------- sound, made as it plays (WebAudio): notes and noise,
// named effects (define your own), a music sequencer that writes a tune from a seed, and drones (engines, wind)
function Synth() { this.ac = null; this.fx = Object.assign({}, FX); this.seq = null; this.vol = { music: 0.6, sound: 0.8 }; this.cur = null; this.routes = []; }
const FX = {
  move: (s, t) => s.note(t, 880, 0.05, "sine", 0.06),
  ok: (s, t) => { s.note(t, 660, 0.1, "sine", 0.1); s.note(t + 0.05, 990, 0.14, "sine", 0.1); },
  no: (s, t) => { s.note(t, 330, 0.3, "square", 0.08, null, 0.01, 1200); s.note(t + 0.12, 262, 0.4, "square", 0.08, null, 0.01, 1200); },
  beep: (s, t) => s.note(t, 660, 0.18, "square", 0.08, null, 0.005, 2000),
  go: (s, t) => s.note(t, 1320, 0.45, "square", 0.09, null, 0.005, 2600),
  chime: (s, t) => { s.note(t, 988, 0.25, "sine", 0.18); s.note(t + 0.07, 1319, 0.35, "sine", 0.16); },
  pickup: (s, t) => s.note(t, 1760 + Math.random() * 200, 0.18, "sine", 0.12),
  fanfare: (s, t) => [784, 988, 1175, 1568].forEach((f, i) => s.note(t + i * 0.08, f, 0.4, "triangle", 0.16)),
  win: (s, t) => [523, 659, 784, 1047, 1319].forEach((f, i) => s.note(t + i * 0.11, f, 0.6, "triangle", 0.15)),
  whoosh: (s, t) => s.noise(t, 0.6, 0.3, 700, 0.7),
  bump: (s, t) => { s.noise(t, 0.25, 0.5, 220, 1.2); s.note(t, 70, 0.25, "sine", 0.4); },
  splash: (s, t) => s.noise(t, 0.35, 0.25, 900, 0.6),
  hit: (s, t) => { s.noise(t, 0.12, 0.4, 1800, 1); s.note(t, 180, 0.12, "square", 0.12, null, 0.002, 900); },
  jump: (s, t) => s.note(t, 300, 0.2, "square", 0.08, null, 0.005, 2400)
};
Synth.prototype = {
  start() {
    if (this.ac) { if (this.ac.state !== "running" && !document.hidden) this.wake(); return; }
    const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
    try { this.ac = new AC(); } catch (e) { return; }
    const ac = this.ac;
    this.master = ac.createGain(); this.master.gain.value = 0.8; this.master.connect(ac.destination);
    this.musicBus = ac.createGain(); this.musicBus.connect(this.master); this.sfxBus = ac.createGain(); this.sfxBus.connect(this.master);
    this.echo = ac.createDelay(1); this.echo.delayTime.value = 0.33; const fb = ac.createGain(); fb.gain.value = 0.28; const wet = ac.createGain(); wet.gain.value = 0.3;
    this.echo.connect(fb); fb.connect(this.echo); this.echo.connect(wet); wet.connect(this.musicBus);
    this.noiseBuf = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const d = this.noiseBuf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    this.volume(this.vol.music, this.vol.sound);
    // a page nobody sees (another tab, a phone locked or put away) goes quiet: its loop has stopped, but a tune's timer
    // and an engine's drone would play on, and a sound context left running keeps a processor awake
    // (held to by tools/games-play.mjs --mins 1 --as hidden)
    document.addEventListener("visibilitychange", () => { if (document.hidden) { if (ac.state === "running") ac.suspend().catch(() => {}); } else this.wake(); });
  },
  wake() { const r = this.ac.resume(); if (r && r.catch) r.catch(() => {}); },   // (refused until a press: start() asks again)
  volume(music, sound) {                             // 0..1 each
    this.vol.music = music; this.vol.sound = sound;
    if (!this.ac) return;
    this.musicBus.gain.value = Math.pow(music, 1.5) * 0.55; this.sfxBus.gain.value = Math.pow(sound, 1.5) * 0.9;
  },
  note(t, freq, dur, type, vol, dest, attack, cutoff) {
    if (!this.ac) return null;
    const ac = this.ac, o = ac.createOscillator(), g = ac.createGain();
    o.type = type; o.frequency.value = freq;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + (attack || 0.008)); g.gain.exponentialRampToValueAtTime(0.0008, t + dur);
    if (cutoff) { const f = ac.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = cutoff; o.connect(f); f.connect(g); } else o.connect(g);
    g.connect(dest || this.cur || this.sfxBus); o.start(t); o.stop(t + dur + 0.05);
    return g;
  },
  noise(t, dur, vol, freq, q, dest) {
    if (!this.ac) return;
    const ac = this.ac, s = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain();
    s.buffer = this.noiseBuf; f.type = "bandpass"; f.frequency.value = freq; f.Q.value = q || 1;
    g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0008, t + dur);
    s.connect(f); f.connect(g); g.connect(dest || this.cur || this.sfxBus); s.start(t, Math.random() * 0.5); s.stop(t + dur + 0.05);
  },
  define(name, fn) { this.fx[name] = fn; },
  // an effect; pan (-1 left .. 1 right) and gain (0..1) place it: a sound from where it happens. Nothing's made for it:
  // 9 pans × 5 loudnesses, each a gain and a panner made the first time it's wanted.
  play(name, pan, gain) {
    if (!this.ac || !this.fx[name]) return;
    if (pan == null && gain == null) { this.fx[name](this, this.ac.currentTime + 0.01); return; }
    const gi = Math.round(U.clamp(gain == null ? 1 : gain, 0, 1) * 5); if (!gi) return;      // (too far off to hear)
    this.cur = this.route(U.clamp(pan || 0, -1, 1), gi);
    try { this.fx[name](this, this.ac.currentTime + 0.01); } finally { this.cur = null; }
  },
  route(pan, gi) {
    const pi = Math.round((pan + 1) * 4), key = pi * 8 + gi;
    let r = this.routes[key];
    if (!r) {
      const ac = this.ac; r = ac.createGain(); r.gain.value = Math.pow(gi / 5, 1.4);
      if (ac.createStereoPanner) { const p = ac.createStereoPanner(); p.pan.value = pi / 4 - 1; r.connect(p); p.connect(this.sfxBus); } else r.connect(this.sfxBus);
      this.routes[key] = r;
    }
    return r;
  },
  // a tune written from a seed and played on: { seed, root (MIDI note), tempo, calm (no drums, slower), prog (chords
  // as semitones over the root, a bar each), lead: a melody from the seed after the first bars }
  song(o) {
    this.stopSong(); if (!this.ac) return;
    const ac = this.ac, mb = this.musicBus, s = this, rnd = U.rand((o.seed || 1) * 101 + (o.calm ? 7 : 0));
    const root = o.root || 50, beat = 60 / (o.calm ? Math.min(o.tempo || 100, 84) : (o.tempo || 100));
    const PROGS = [[0, 9, 5, 7], [0, 5, 9, 7], [9, 5, 0, 7], [0, 7, 9, 5], [2, 7, 0, 5]];
    const prog = o.prog || PROGS[(o.seed || 0) % PROGS.length], scale = [0, 2, 4, 7, 9], mtof = m => 440 * Math.pow(2, (m - 69) / 12);
    const lead = []; let li = 2;
    for (let i = 0; i < 16; i++) { li = U.clamp(li + ((rnd() * 5) | 0) - 2, 0, 9); lead.push(rnd() < 0.28 ? -1 : li); }
    let step = 0, next = ac.currentTime + 0.1;
    this.seq = setInterval(() => {
      while (next < ac.currentTime + 0.25) {
        const bar = (step >> 3) & 3, s8 = step & 7, ch = prog[bar], t = next;
        const third = ch === 9 || ch === 2 || ch === 4 ? 3 : 4, tones = [ch, ch + third, ch + 7, ch + 12];
        if (s8 === 0 || s8 === 4 || (!o.calm && s8 === 6)) s.note(t, mtof(root - 12 + ch), beat * (s8 === 6 ? 0.9 : 1.8), "triangle", 0.32, mb, 0.01);
        if (!o.calm || s8 % 2 === 0) { const n = s.note(t, mtof(root + 12 + tones[(step + bar) % 4]), beat * 0.9, "square", 0.05, mb, 0.004, 1600); if (n) n.connect(s.echo); }
        if (s8 === 0) for (const k of [0, third, 7]) s.note(t, mtof(root + ch + k), beat * 7.5, "sawtooth", 0.022, mb, beat * 1.5, 900);
        if (!o.calm && o.lead !== false && step >= 32) { const L = lead[step % 16]; if (L >= 0 && s8 % 2 === 0) s.note(t, mtof(root + 24 + scale[L % 5] + (L >= 5 ? 12 : 0)), beat * 0.85, "triangle", 0.09, mb, 0.01); }
        if (!o.calm && o.drums !== false) {
          if (s8 === 0 || s8 === 4) { const k = ac.createOscillator(), g = ac.createGain(); k.frequency.setValueAtTime(110, t); k.frequency.exponentialRampToValueAtTime(40, t + 0.18);
            g.gain.setValueAtTime(0.5, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.22); k.connect(g); g.connect(mb); k.start(t); k.stop(t + 0.25); }
          if (s8 % 2 === 1) s.noise(t, 0.05, 0.08, 8000, 0.8, mb);
        }
        step++; next += beat / 2;
      }
    }, 60);
  },
  stopSong() { if (this.seq) { clearInterval(this.seq); this.seq = null; } },
  // a sound that goes on (an engine, the wind): kind "saw" (two detuned saws through a lowpass) or "noise" (filtered);
  // set(pitch Hz, brightness Hz, volume) as it changes (values only: nothing new made while it plays); stop()
  drone(kind) {
    if (!this.ac) return null;
    const ac = this.ac, f = ac.createBiquadFilter(), g = ac.createGain(), src = [];
    g.gain.value = 0; f.connect(g); g.connect(this.sfxBus);
    if (kind === "noise") { const s = ac.createBufferSource(); s.buffer = this.noiseBuf; s.loop = true; f.type = "bandpass"; f.Q.value = 0.6; s.connect(f); s.start(); src.push(s); }
    else { f.type = "lowpass"; for (const dt of [0, 9]) { const o = ac.createOscillator(); o.type = "sawtooth"; o.detune.value = dt; o.connect(f); o.start(); src.push(o); } }
    return {
      set(pitch, bright, vol) {
        const t = ac.currentTime;
        if (kind !== "noise") for (const o of src) o.frequency.setTargetAtTime(pitch, t, 0.06);
        f.frequency.setTargetAtTime(bright, t, 0.08); g.gain.setTargetAtTime(vol, t, 0.08);
      },
      stop() { g.gain.setTargetAtTime(0, ac.currentTime, 0.05); setTimeout(() => { for (const s of src) { try { s.stop(); } catch (e) { /* stopped */ } } }, 300); }
    };
  }
};

// ---------------------------------------------------------------- a game: its screen, tuned to the box, and its loop
// Low3D.game({ id, view, gl, flat, fps, loading: {el, bar, text}, aspect, picture() → "auto" | "light" | "rich" | "flat",
//   input, ready(E), prepare(E) (build what the mode needs: after a level loads, and when the mode changes),
//   rung(E, r), update(dt) (60 times a second), draw(now, dt) (each frame drawn), paused(), missed() (frames drawn late
//   elsewhere, as a Ray's helpers say) and helperWork() (their time a frame, ms) })
// a height for the picture that goes into the screen's a whole number of times, the nearest to the one wanted: [height,
// how many times] (1080 wanting 360: 360, 3; wanting 540 on a 720 screen: 720, 1)
// How many fixed steps a frame takes: [steps, what's carried].
// A frame whose own length is a whole number of steps, to within 1.5%, takes exactly that many and carries nothing: a
// screen that is 60 Hz or nearly (59.94 on a TV, 59.79 on a 1366 × 768 panel, 60.02, 60.32) runs on its own beat, one
// step a frame, at most 1.5% off real time, which nobody sees. (Carrying the difference instead is right to the
// second, and takes two steps in one frame, or none, every few seconds: a skip you do see.) What such a frame finds
// carried from frames that weren't on the beat (a clock that wobbles a tenth of a millisecond puts one out now and
// then) it lets go a twentieth of a step at a time: left alone, that would wander until a frame took two steps or
// none; dropped all at once, a 75 or 90 Hz screen would run slow after every hitch that happened to land on the beat.
// Any other frame's time is carried, never dropped: what it is short of a whole number of steps, or over it, goes to
// the next (acc, in seconds; it may run a little under nought), so a game runs at real time on a 50, 72, 75 or 144 Hz
// screen. There a frame that comes within a quarter of a step of a whole number takes that many, so a clock that
// wobbles gives no frame with none and then one with two.
// most: the most one frame may take; a longer pause isn't caught up on.
const STEPS = [0, 0];
function wholeSteps(acc, dt, DT, most) {
  const f = dt / DT, w = Math.round(f);
  if (w >= 1 && w < most && Math.abs(f - w) < 0.015 * w) {            // on the screen's own beat
    const ease = 0.05 * DT;
    STEPS[0] = w; STEPS[1] = acc > ease ? acc - ease : acc < -ease ? acc + ease : 0; return STEPS;
  }
  acc += dt;
  const s = acc / DT, r = Math.round(s);
  let n = Math.abs(s - r) < 0.25 ? r : Math.floor(s);
  if (n < 0) n = 0;
  if (n >= most) { n = most; acc = 0; } else acc -= n * DT;
  STEPS[0] = n; STEPS[1] = acc; return STEPS;
}
// 40 frames a second is even only where the screen's rate is a multiple of 40 (80, 120, 160, 240 Hz: each frame
// stays the same number of refreshes, three on a 120 Hz screen); on a 60 Hz one its frames would stay one refresh and
// then two, which looks worse than a steady 30. So a ladder gets a rung at 40, between its 30s and its 60s (the best
// 30's picture, at 40), only on such a screen: hz is the screen's rate, as the test measured it.
function fortyOn(hz) { const k = (hz || 0) / 40; return k >= 1.95 && Math.abs(k - Math.round(k)) * 40 < 1.2; }
function withForty(lad, hz) {
  if (!fortyOn(hz)) return lad;
  let at = -1, has60 = false;
  for (let i = 0; i < lad.length; i++) { if (lad[i].fps === 40) return lad; if (lad[i].fps === 30) at = i; if (lad[i].fps === 60) has60 = true; }
  if (at < 0 || !has60) return lad;                  // (a rate held: no 30 or no 60 to go between)
  const out = lad.slice(); out.splice(at + 1, 0, Object.assign({}, lad[at], { fps: 40 })); out.forty = at + 1;
  return out;
}
// A ladder as one line (each rung's size and rate). A rung kept for a box is a number on the ladder as it was then, and
// means nothing on another: what's kept carries this, and is used only on the ladder it was kept on.
function ladderSig(lad) { let s = ""; for (let i = 0; i < lad.length; i++) s += (i ? " " : "") + (lad[i].h || lad[i].name) + "@" + lad[i].fps; return s; }
function wholeSize(dev, want) { const div = Math.max(1, Math.round(dev / Math.max(1, want))); return [Math.round(dev / div), div]; }
const GLOPTS = p => ({ antialias: p.family === "desktop" || p.family === "pi5" });   // (smoothed edges where there's room: never a Pi 3 or 4)
// kind: "ray" for a game drawn a pixel at a time (Ray): the CPU test alone picks its rung (LADDER.ray), E.screen is
// its picture (E.screen.u32), shown through WebGL where the GPU is real (picture() "plain": never), resized(E) when
// the picture's size changes.
// In the address: #fps shows the rate and the rung, #flat or #gl picks the renderer, #rung=N holds a rung, #test is for checks.
function game(o) {
  const H = location.hash || "";
  const E = {
    o, mode: "flat", g3: null, flat: null, gov: null, rung: null, probe: null, bench: null, plan: null, ready: false, broken: false,
    test: /test/.test(H), showFps: /fps/.test(H), force: /flat|2d/.test(H) ? "flat" : /\bgl\b|3d/.test(H) ? "gl" : null,
    forceRung: /rung=(\d+)/.test(H) ? +H.match(/rung=(\d+)/)[1] : null, aspect: o.aspect || 16 / 9, vw: 960, vh: 540, DT: 1 / 60,
    // for checks: #slow=N makes every frame's work take N times as long (a slower processor, as a Pi's is), #threads=N
    // holds the helpers that draw a Ray game's picture (0: the page draws it all)
    slow: /slow=(\d+)/.test(H) ? Math.max(1, +H.match(/slow=(\d+)/)[1]) : 1, threads: /threads=(\d+)/.test(H) ? +H.match(/threads=(\d+)/)[1] : null
  };
  // #demo: the game plays by itself (an attract mode that saves nothing and takes no controller), for the games
  // check (probe/), which reads window.SofaStats: whether it's ready and playing itself, the rung, the frame rate drawn
  E.demo = /demo/.test(H);
  E.ui = new UI(o.lettering); if (o.lettering && document.fonts && document.fonts.load) document.fonts.load((o.lettering.weight || 700) + " 30px " + o.lettering.face).then(() => E.ui.again(), () => { /* the page's next face */ });
  E.alpha = 0; E.div = 1;
  window.SofaStats = {
    get ready() { return E.ready; },
    get tier() { return E.ready && E.gov ? (E.mode === "gl" ? "3D" : E.mode === "ray" ? "ray" : "2D") + " rung " + E.gov.rung + " of " + (E.gov.ladder.length - 1) : null; },
    get fps() { return E.gov ? E.gov.fps : 0; },
    get workMs() { return E.gov ? Math.round(E.gov.workMs * 100) / 100 : 0; },
    demo: false                                      // (the game sets it while its #demo plays)
  };
  const KEY = (o.id || "game") + ":tune";
  let tune = null;
  try { tune = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) { tune = null; }
  E.keep = (t) => { tune = t; try { localStorage.setItem(KEY, JSON.stringify(t)); } catch (e) { /* the game still runs */ } };
  E.fit = () => {                                     // the game's box: the screen's shape, as big as fits
    const a = E.aspect, s = Math.min(innerWidth / a, innerHeight), w = Math.round(s * a), h = Math.round(s);
    Object.assign(o.view.style, { width: w + "px", height: h + "px", left: ((innerWidth - w) >> 1) + "px", top: ((innerHeight - h) >> 1) + "px" });
    o.view.style.setProperty("--u", (h / 100) + "px"); E.vw = w; E.vh = h;
    E.resize();
  };
  // the picture's size. 3D: the screen's own height divided by a whole number (the nearest to the rung's height), so
  // every pixel of it is shown as a square of the screen's, crisp; when it's the screen's own size, smooth
  const SZ = [0, 0];
  E.size = () => {
    const dev = Math.round(E.vh * (devicePixelRatio || 1));
    let h = E.mode === "ray" ? E.rung.h : Math.min(E.rung.h, dev);
    if (E.mode !== "ray" && o.crisp !== false) { const s = wholeSize(dev, h); h = s[0]; E.div = s[1]; }
    SZ[0] = Math.round(h * E.aspect); SZ[1] = h; return SZ;
  };
  E.resize = () => {
    if (!E.rung) return;
    const [w, h] = E.size();
    if (E.mode === "ray") {
      // its canvas: the screen's height divided by a whole number, the nearest to what the box shows (plan.show) that
      // holds the picture
      const dev = Math.round(E.vh * (devicePixelRatio || 1));
      let div = Math.max(1, Math.round(dev / Math.max(h, E.plan.show || 360))); while (div > 1 && Math.round(dev / div) < h) div--;
      const ch = Math.max(h, Math.round(dev / div)); E.div = div;
      if (E.screen && E.screen.size(w, h, Math.round(ch * E.aspect), ch) && o.resized) o.resized(E);
    }
    else if (E.mode === "gl" && E.g3) {
      if (o.gl.width !== w || o.gl.height !== h) { o.gl.width = w; o.gl.height = h; }
      if (o.crisp !== false) o.gl.style.imageRendering = E.div > 1 && !(o.smooth && o.smooth()) ? "pixelated" : "auto";
    }
    else if (E.flat) { E.flat.size(w, h); if (o.crisp !== false) o.flat.style.imageRendering = E.div > 1 && !(o.smooth && o.smooth()) ? "pixelated" : "auto"; }
    if (o.resized && E.mode !== "ray") o.resized(E);
  };
  E.lad = LADDER.flat; E.ladder = () => E.gov ? E.gov.ladder : E.lad;   // (the ladder in use: a ray game's may be the player's own)
  E.glows = () => !(o.tune && o.tune().glow === 0);      // (a ray game's glow: the player may turn it off)
  E.choice = () => {
    const p = o.picture ? o.picture() : "auto";
    if (E.broken) return "flat";
    if (E.force) return E.force;
    if (p === "flat") return "flat";
    if (p === "light" || p === "rich" || PRESETS[p]) return E.probe.webgl1 && !E.probe.software ? "gl" : E.plan.mode;
    return E.plan.mode;
  };
  E.renderer = (first) => {                          // the renderer, the rung to start on and the governor
    if (o.kind === "ray") {
      const p = o.picture ? o.picture() : "auto", fx = E.plan.fx && p !== "plain" && !E.broken;
      if (!E.screen || E.screen.fx !== fx) { E.screen = new Screen(o.flat, o.gl, fx); E.screen.fx = fx; E.screen.w = 0; }
      E.mode = "ray";
    }
    const want = o.kind === "ray" ? "ray" : E.choice();
    if (want !== "ray") {
      if (want === "gl" && !E.g3) { try { E.g3 = new GL(o.gl, GLOPTS(E.probe)); } catch (e) { E.g3 = null; } }
      E.mode = want === "gl" && E.g3 ? "gl" : "flat";
      if (E.mode === "flat" && !E.flat) E.flat = new Flat(o.flat);
      o.gl.classList.toggle("hidden", E.mode !== "gl"); o.flat.classList.toggle("hidden", E.mode !== "flat");
    }
    // tune() (a ray game's): what the player holds: { lines (the picture's height), fps (30 or 60), glow (0: never) }, 0
    // or left out for what the box finds by itself. A size or a rate held makes a ladder of its own (heldRay).
    const T = o.kind === "ray" && o.tune ? o.tune() : null, own = T && E.forceRung == null ? heldRay(T.lines || 0, T.fps || 0) : null;
    E.held = !!own;
    // (the ladder in use: with a rung at 40 where this screen shows 40 evenly; the plan's rungs are the plain ladder's)
    const base = own || LADDER[E.mode], lad = withForty(base, E.bench && E.bench.hz), p = o.picture ? o.picture() : "auto";
    let start = E.mode === E.plan.mode ? E.plan.rung : E.mode === "gl" ? 1 : 2, top = E.mode === E.plan.mode ? E.plan.top : base.length - 1;
    if (own) {                                       // the size it would have started on (or the one held), at the best rate held
      const want = T.lines || LADDER.ray[U.clamp(start, 0, LADDER.ray.length - 1)].h, most = T.lines || LADDER.ray[U.clamp(top, 0, LADDER.ray.length - 1)].h;
      start = top = 0;
      for (let i = 0; i < lad.length; i++) { if (lad[i].h <= want) start = i; if (lad[i].h <= most) top = i; }
    } else {
      if (p === "light") { start = Math.min(start, E.mode === "ray" ? 2 : 1); top = Math.min(top, E.mode === "ray" ? 4 : 2); }
      if (p === "rich") { start = Math.max(start, E.mode === "ray" ? 6 : 4); top = base.length - 1; }
      if (PRESETS[p]) { start = top = Math.round(PRESETS[p] / 8 * (base.length - 1)); }   // (a preset: held there; the governor still steps down if a frame runs late)
      if (lad.forty != null) { if (start >= lad.forty) start++; if (top >= lad.forty) top++; }
      // (where this game's governor settled on this box: a rung kept on another ladder, an older version's or another
      // screen's, is not this one's)
      if (tune && tune.key === E.probe.key && tune.mode === E.mode && tune.lad === ladderSig(lad) && tune.rung != null && p === "auto") { start = tune.rung; top = Math.min(top, tune.top); }
    }
    if (E.forceRung != null) start = top = E.forceRung;
    start = U.clamp(start, 0, lad.length - 1); top = U.clamp(Math.max(top, start), 0, lad.length - 1);
    E.lad = lad;
    E.gov = new Governor(lad, start, top, (r, why) => { E.rung = lad[r]; E.resize(); if (o.rung) o.rung(E, E.rung); E.remember(); });
    if (E.bench && E.bench.hz) E.gov.ref = 1000 / E.bench.hz;   // (the screen's refresh as the test found it, until the governor learns it)
    if (E.forceRung != null) E.gov.lock = true;
    E.rung = lad[start]; E.resize();
    if (!first && o.prepare) o.prepare(E);
    if (o.rung) o.rung(E, E.rung);
  };
  E.remember = () => { if ((o.picture ? o.picture() : "auto") === "auto" && E.forceRung == null && !E.held) E.keep({ key: E.probe.key, bench: E.bench, mode: E.mode, rung: E.gov.rung, top: E.gov.top, lad: ladderSig(E.lad) }); };
  E.setPicture = () => { E.keep({ key: E.probe.key, bench: E.bench }); E.renderer(false); };
  E.test3d = (done, step) => {                       // the ~2 s test (software GL is left out: the 2D sea is quicker there)
    let g = null;
    if (E.probe.webgl1 && !E.probe.software && E.force !== "flat" && o.kind !== "ray") { try { g = E.g3 || new GL(o.gl, GLOPTS(E.probe)); E.g3 = g; } catch (e) { g = null; } }
    o.gl.classList.toggle("hidden", !g);
    if (o.loading) o.loading.el.classList.add("see");
    bench(g, r => { E.bench = r; o.gl.classList.add("hidden"); if (o.loading) o.loading.el.classList.remove("see"); done(r); }, step);
  };
  const planOf = () => {
    const b = E.slow > 1 && E.bench ? Object.assign({}, E.bench, { cpu: E.bench.cpu * E.slow }) : E.bench;
    if (o.kind !== "ray") return plan(E.probe, b);
    const pl = planRay(E.probe, b); if (E.threads != null) pl.helpers = E.threads;
    return pl;
  };
  E.retest = (done) => E.test3d(() => { E.plan = planOf(); E.keep({ key: E.probe.key, bench: E.bench }); E.renderer(false); if (done) done(); });
  E.rows = () => {                                   // "This box": what it is, what was chosen, what it's doing now
    const [w, h] = E.size(), R = E.rung, G3 = E.g3;
    const now = E.mode === "ray"
      ? ["Now", "drawn by the processor, rung " + E.gov.rung + " (top " + E.gov.top + (E.held ? ", held in the options" : "") + "): " + w + "×" + h + ", " + R.fps + " fps wanted, " + E.gov.fps + " drawn" +
        (E.screen ? ", shown on " + E.screen.cw + "×" + E.screen.ch + (E.screen.gl ? " through WebGL" + (R.glow && E.glows() ? " with glow" : "") : " in 2D") : "")]
      : null;
    return rows(E.probe, E.bench, E.plan).concat([
      now || ["Now", (E.mode === "gl" ? "3D" : "2D") + ", rung " + E.gov.rung + " (top " + E.gov.top + "): " + w + "×" + h + ", " + R.fps + " fps wanted, " + E.gov.fps + " drawn" +
        (E.mode === "gl" ? ", draw distance " + R.far + " m" + (R.waves && G3 && G3.can("waves") ? ", waves" : "") : "")],
      ["Changes", E.gov.log.length ? E.gov.log.slice(-4).join(" · ") : "none yet"],
      ["Screen", E.probe.screen + " · page " + innerWidth + "×" + innerHeight + " at " + (devicePixelRatio || 1) + "×"],
      ["In one line", line(E.probe, E.bench, E.plan)]
    ]);
  };
  // How it ran, in one line. On the box a page's console errors are kept for "Send a report" (nothing else of a game
  // reaches one), so a game that's left there says how it ran: the only measure there is of a real Pi.
  E.ran = () => {
    const R = E.gov.ran, [w, h] = E.size();
    return (o.id || "game") + " ran: " + (E.mode === "gl" ? "3D" : E.mode === "ray" ? "ray" : "2D") + " rung " + E.gov.rung + " (top " + E.gov.top + ") " + w + "x" + h + ", " +
      (R.secs ? Math.round(R.frames / R.secs) : 0) + " fps over " + Math.round(R.secs) + " s (wanted " + E.rung.fps + ", lowest second " + (R.low > 1e8 ? "-" : R.low) + "), " + R.late + " of " + R.frames + " frames late, worst " + Math.round(R.worst) +
      " ms, work " + E.gov.workMs.toFixed(1) + " ms (most " + R.work.toFixed(0) + ")" + (E.mode === "gl" && E.g3 ? ", " + E.g3.calls + " draws " + Math.round(E.g3.tris) + " tris" : "") +
      (E.gov.log.length ? "; " + E.gov.log.slice(-5).join(", ") : "") + "; " + (E.probe.renderer || "no WebGL").slice(0, 60);
  };
  // said when the game is left, and when the game calls tell() (at the end of a race or a level: a page that's closed
  // may not get its last word out): once in five minutes at most, and what's counted starts again
  let toldAt = -1e9;
  E.tell = (last) => {
    if (!E.ready || !E.gov || E.demo || E.gov.ran.secs < 20 || !/^\/box\//.test(location.pathname)) return;
    if (!last && performance.now() - toldAt < 300000) return;
    toldAt = performance.now(); console.error(E.ran());
    E.gov.ran = { frames: 0, late: 0, worst: 0, secs: 0, work: 0, low: 1e9 };
  };
  addEventListener("pagehide", () => E.tell(true));
  E.lost = (err) => {                                // the GPU went away: carry on in 2D
    console.warn("WebGL failed; drawing in 2D", err);
    if (o.kind === "ray") { E.broken = true; E.plan = Object.assign({}, E.plan, { fx: false }); E.renderer(false); return; }
    E.g3 = null; E.broken = true; E.plan = Object.assign({}, E.plan, { mode: "flat", rung: 2, top: LADDER.flat.length - 1, why: "WebGL stopped" });
    E.renderer(false);
  };
  o.gl.addEventListener("webglcontextlost", e => { e.preventDefault(); if (E.mode === "gl" || (E.screen && E.screen.gl)) E.lost(new Error("context lost")); });
  // the loop: input, then (when the governor says this frame is drawn) the fixed steps, then the drawing
  let last = 0, acc = 0, fpsAt = 0;
  function frame(now) {
    requestAnimationFrame(frame);
    if (!E.ready) return;
    if (o.input) o.input.tick(now);
    if (!E.gov.tick(now)) return;
    const t0 = performance.now();
    let dt = (now - last) / 1000; last = now; if (dt > 0.25) dt = 0.25;
    // (the steps this frame takes: see wholeSteps. One a frame on a screen that's 60 Hz or nearly; real time on the rest.)
    if (!(o.paused && o.paused())) { const S = wholeSteps(acc, dt, E.DT, 6); acc = S[1]; for (let n = S[0]; n > 0; n--) o.update(E.DT); }
    E.alpha = acc > 0 ? acc / E.DT : 0;                 // (how far into the next step: for a game that draws between steps)
    // (a draw that returns false drew nothing: the last picture stays, and the governor isn't asked to judge frames
    // with no work in them: it would climb to the top rung under a menu and find it too much when play goes on)
    // (a touch screen's controls, where one is in use, are added to the UI's list on the frames they show)
    let drew = true;
    if (E.mode === "gl") { try { drew = o.draw(now, dt) !== false; if (drew) { const tn = touchOn(E, !!(MENU && MENU.at)); if (E.ui.n) E.ui.show(E.g3); touchOff(E, tn); } } catch (e) { E.lost(e); } }
    else if ((drew = o.draw(now, dt) !== false)) {
      const tn = touchOn(E, !!(MENU && MENU.at));
      if (E.mode === "ray") { if (E.screen) { E.screen.present(E.glows() ? E.rung.glow : 0, E.vig); if (E.ui.n) E.screen.show(E.ui); } }
      else if (E.ui.n && E.flat) E.ui.show(null, E.flat.ctx);
      touchOff(E, tn);
    }
    if (!drew) { const T = TOUCH(); if (T) T.frame(true); }
    if (!drew) E.gov.hold(400);
    if (E.slow > 1) { const until = performance.now() + (performance.now() - t0) * (E.slow - 1); while (performance.now() < until) { /* #slow: as a slower processor would */ } }
    if (o.missed) { const k = o.missed(); if (k) E.gov.miss(k); }
    E.gov.work(Math.max(performance.now() - t0, o.helperWork ? o.helperWork() : 0));
    E.workNow = performance.now() - t0;
    if (E.showFps && o.fps && now - fpsAt > 500) {
      fpsAt = now; const [w, h] = E.size();
      o.fps.textContent = E.gov.fps + " fps · " + (E.mode === "gl" ? "3D" : E.mode === "ray" ? "ray" : "2D") + " rung " + E.gov.rung + " · " + w + "×" + h +
        (E.mode === "gl" ? " · " + E.g3.calls + " draws " + Math.round(E.g3.tris) + " tris" : "") + "\nwork " + E.workNow.toFixed(1) + " ms";
    }
  }
  E.start = () => {                                  // what this box is, the test (once per box and browser), then ready
    E.fit(); addEventListener("resize", E.fit);
    if (TOUCH()) TOUCH().attach(o.view);
    E.probe = probe();
    const go = () => {
      E.plan = planOf();
      E.renderer(true);
      if (o.loading && o.loading.text) o.loading.text.textContent = "Getting ready…";
      setTimeout(() => {
        if (o.ready) o.ready(E);
        if (o.prepare) o.prepare(E);
        if (!tune || tune.key !== E.probe.key || !tune.bench) E.remember();
        if (o.loading) o.loading.el.classList.add("hidden");
        if (E.showFps && o.fps) o.fps.classList.remove("hidden");
        E.ready = true; last = performance.now(); E.gov.hold(1500);
      }, 30);
    };
    if (tune && tune.key === E.probe.key && tune.bench) { E.bench = tune.bench; go(); }
    else {
      if (o.loading && o.loading.text) o.loading.text.textContent = "Tuning to this box…";
      setTimeout(() => E.test3d(go, (phase, load) => { if (o.loading && o.loading.bar) o.loading.bar.style.width = Math.min(95, 20 + (phase + 1) * 30 + Math.log2(load + 1) * 3) + "%"; }), 50);
    }
    requestAnimationFrame(frame);
    return E;
  };
  return E;
}

// one frame of a world from a camera in either renderer: GL begin() (the caller draws its things after), or the 2D
// ground and sky (the caller adds sprites, then flat.flush())
function begin(E, cam, near, far, rect) {               // (rect: one view of a split screen, [x, y, w, h] in pixels)
  if (E.mode === "gl") { E.g3.begin(cam.x, cam.y, cam.z, cam.tx, cam.ty, cam.tz, cam.fov, near || 0.6, far || 2600, cam.roll, rect); return; }
  const v = viewOf(cam); E.flat.view(rect); E.flat.draw(cam.x, cam.y, cam.z, v.yaw, v.pitch, cam.fov);
}

// ================================================================ Ray: a software renderer for worlds on a grid
// Rooms and corridors with floors and ceilings at any height (steps, ledges, pits, sky), doors and lifts (a cell's
// ceiling or floor that moves), textures and sprites, drawn a pixel at a time into one picture: the same on every
// box, GPU or not (a Pi 3 draws it at 320×180). Light is Doom-like: each cell its own level, fading with distance,
// and a palette of 16 ramps of 16 shades with colormaps, so shading a pixel is a single look-up. A cell's light can
// have a colour (lava orange, ice blue: a colormap of its own), walls and floors keep the marks left on them (a copy
// of their texture with the mark in it), and some cells are walls you see through (grates, railings, bars, windows).
// Where the processor has cores to spare, helpers (web workers) each draw a strip of the picture at the same time.

// ---------------------------------------------------------------- the palette: index = ramp·16 + shade; 0 is see-through
function Palette(ramps, glow) {
  this.rgb = new Uint8Array(768); this.full = new Uint8Array(256); this.cube = new Int16Array(32768).fill(-1); this.ver = 0; this.tintRGB = [[1, 1, 1]];
  for (let r = 0; r < 16; r++) {
    const base = ramps[r] || [128, 128, 128];
    for (let s = 0; s < 16; s++) {
      const k = 0.08 + (s / 15) * 1.22, i = r * 16 + s;
      for (let c = 0; c < 3; c++) { let v = base[c] * Math.min(k, 1); if (k > 1) v += (255 - v) * (k - 1) * 0.85; this.rgb[i * 3 + c] = Math.max(0, Math.min(255, Math.round(v))); }
      if (glow && glow.indexOf(r) >= 0) this.full[i] = 1;
    }
  }
  this.maps(0x000000, 0);
}

Palette.prototype = {
  color(i) { return (this.rgb[i * 3] << 16) | (this.rgb[i * 3 + 1] << 8) | this.rgb[i * 3 + 2]; },   // an index as 0xrrggbb
  near(r, g, b) {                                    // the nearest colour's index (never 0, the see-through one)
    const key = ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3);
    let v = this.cube[key];
    if (v >= 0) return v;
    let best = 1e9; v = 1;
    for (let i = 1; i < 256; i++) {
      if (this.full[i]) continue;                      // (glowing colours only where they're meant: Tex, emissive faces)
      const dr = this.rgb[i * 3] - r, dg = this.rgb[i * 3 + 1] - g, db = this.rgb[i * 3 + 2] - b, d = dr * dr * 3 + dg * dg * 4 + db * db * 2;
      if (d < best) { best = d; v = i; }
    }
    return (this.cube[key] = v);
  },
  // coloured light: each tint ([r, g, b], 1 = as it is) gets a colormap of its own, after plain light (tint 0). A cell's
  // tint (RayMap.tint, or .dtint for a frame) picks it. Call maps() after.
  tints(list) { this.tintRGB = [[1, 1, 1]].concat(list || []); },
  // 32 light levels × 256 colours for each tint, packed for the picture (cmap[tint · 8192 + light · 256 + colour]); dark
  // fades towards fog (a colour) as much as haze says. Glowing colours stay as they are in every light and tint.
  maps(fog, haze) {
    const fr = (fog >> 16) & 255, fg = (fog >> 8) & 255, fb = fog & 255, T = this.tintRGB, n = T.length * 8192;
    const cm = this.cmap && this.cmap.length === n ? this.cmap : (this.cmap = new Uint32Array(n));
    for (let t = 0; t < T.length; t++) {
      const kr = T[t][0], kg = T[t][1], kb = T[t][2], base = t * 8192;
      for (let L = 0; L < 32; L++) {
        const b = Math.pow(L / 31, 1.15), h = (1 - b) * haze;
        for (let i = 0; i < 256; i++) {
          let r = this.rgb[i * 3], g = this.rgb[i * 3 + 1], bl = this.rgb[i * 3 + 2];
          if (!this.full[i]) { r = r * b * kr + fr * h; g = g * b * kg + fg * h; bl = bl * b * kb + fb * h; }
          cm[base + L * 256 + i] = LE ? (0xff000000 | (Math.min(255, bl) << 16) | (Math.min(255, g) << 8) | Math.min(255, r)) >>> 0 : 0;
        }
      }
    }
    this.fogPx = LE ? (0xff000000 | (fb * haze) << 16 | (fg * haze) << 8 | (fr * haze)) >>> 0 : 0;
    this.ver++;
    return cm;
  },
  // a sprite's colours swapped: every shade of each ramp in `from` drawn as the same shade of its ramp in `to`
  // ({px: 256 indices}, for Ray.sprite's last argument): one set of sprites in many team colours
  remap(from, to) { const px = new Uint8Array(256); for (let i = 0; i < 256; i++) { const k = from.indexOf(i >> 4); px[i] = k >= 0 ? (to[k] << 4) | (i & 15) : i; } return { px }; },
  // a picture (a canvas, or bake()'s sprite) as palette indices, columns first: what Ray draws
  sprite(src) {
    const c = src.c || src, w = c.width, h = c.height, d = c.getContext("2d").getImageData(0, 0, w, h).data, px = new Uint8Array(w * h);
    if (!this.glowAt) { this.glowAt = new Map(); for (let i = 1; i < 256; i++) if (this.full[i]) this.glowAt.set((this.rgb[i * 3] << 16) | (this.rgb[i * 3 + 1] << 8) | this.rgb[i * 3 + 2], i); }
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const o = (y * w + x) * 4;
      if (d[o + 3] > 110) { const g = this.glowAt.get((d[o] << 16) | (d[o + 1] << 8) | d[o + 2]); px[x * h + y] = g || this.near(d[o], d[o + 1], d[o + 2]); }
    }
    return { w, h, px, ax: src.ax != null ? src.ax : w / 2, ay: src.ay != null ? src.ay : h, ppu: src.ppu || 32 };
  }
};

// ---------------------------------------------------------------- textures, made in code: 64×64 palette indices, columns first
const Tex = {
  make(fn, size) {                                    // fn(u, v) → a palette index, u and v from 0 to size-1
    size = size || 64; const px = new Uint8Array(size * size);
    for (let u = 0; u < size; u++) for (let v = 0; v < size; v++) px[u * size + v] = fn(u, v) || 1;
    return { w: size, h: size, px };
  },
  // a see-through texture (a grate, bars, a railing, a window): 0 where you see past it
  mask(fn, size) {
    size = size || 64; const px = new Uint8Array(size * size);
    for (let u = 0; u < size; u++) for (let v = 0; v < size; v++) px[u * size + v] = fn(u, v) || 0;
    return { w: size, h: size, px };
  },
  // smooth noise that wraps every period (seamless tiles), 0..1
  noise(seed) {
    const r = U.rand(seed), g = new Float32Array(256 * 256); for (let i = 0; i < g.length; i++) g[i] = r();
    const at = (x, y, p) => g[((y % p + p) % p) * 256 + ((x % p + p) % p)];
    return function (x, y, p) {
      p = p || 8; const xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi, sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
      const a = at(xi, yi, p), b = at(xi + 1, yi, p), c = at(xi, yi + 1, p), d = at(xi + 1, yi + 1, p);
      return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
    };
  },
  fbm(n, x, y, p, oct) { let s = 0, a = 0.5, t = 0; for (let o = 0; o < (oct || 3); o++) { s += n(x, y, p) * a; t += a; x *= 2; y *= 2; p *= 2; a *= 0.5; } return s / t; },
  shade(ramp, k) { return ramp * 16 + Math.max(1, Math.min(15, Math.round(k * 15))); }   // a ramp's shade from 0..1
};

// ---------------------------------------------------------------- a world on a grid
// Per cell: solid, wtex (a wall's texture), floor and ceiling heights with their textures (ftex, ctex; ctex 255: sky),
// stex (a step's face), utex (a ceiling's lip, a door), light (0..31) and dyn (light added for a frame), tint (the
// light's colour, a Palette tint) and dtint (a tint for a frame), mask (a wall you see through: a texture made with
// Tex.mask, in a cell nothing walks through), seen (an automap); wdec and fdec: the marks on a wall's four faces and
// on a floor (Marks keeps them).
function RayMap(w, h) {
  const n = w * h;
  this.w = w; this.h = h;
  this.solid = new Uint8Array(n); this.wtex = new Uint8Array(n); this.stex = new Uint8Array(n); this.utex = new Uint8Array(n);
  this.ftex = new Uint8Array(n); this.ctex = new Uint8Array(n);
  this.floor = new Float32Array(n); this.ceil = new Float32Array(n).fill(1);
  this.light = new Uint8Array(n).fill(24); this.dyn = new Uint8Array(n); this.seen = new Uint8Array(n);
  this.tint = new Uint8Array(n); this.dtint = new Uint8Array(n); this.mask = new Uint8Array(n);
  this.wdec = new Uint16Array(n * 4); this.fdec = new Uint16Array(n);
  this.flowD = new Int16Array(n); this.q = new Int32Array(n);
  this.hitI = -1; this.hitFace = -1;
}
RayMap.SKY = 255;
RayMap.prototype = {
  at(x, y) { return (y | 0) * this.w + (x | 0); },
  inside(x, y) { return x >= 0 && y >= 0 && x < this.w && y < this.h; },
  // can a body (radius r, standing at height z, stepping up to step, needing room) be at x y?
  open(x, y, r, z, step, room) {
    const x0 = Math.floor(x - r), x1 = Math.floor(x + r), y0 = Math.floor(y - r), y1 = Math.floor(y + r);
    for (let cy = y0; cy <= y1; cy++) for (let cx = x0; cx <= x1; cx++) {
      if (cx < 0 || cy < 0 || cx >= this.w || cy >= this.h) return false;
      const i = cy * this.w + cx;
      if (this.solid[i] || (this.mask[i] && z < this.floor[i] + 1) || this.floor[i] > z + step || this.ceil[i] - Math.max(this.floor[i], z) < room) return false;
    }
    return true;
  },
  floorAt(x, y, r) {                                 // the highest floor under a body
    const x0 = Math.floor(x - r), x1 = Math.floor(x + r), y0 = Math.floor(y - r), y1 = Math.floor(y + r);
    let f = -1e9;
    for (let cy = y0; cy <= y1; cy++) for (let cx = x0; cx <= x1; cx++) { const i = cy * this.w + cx; if (!this.solid[i] && this.floor[i] > f) f = this.floor[i]; }
    return f;
  },
  // moves a body {x, y, z} by dx dy, sliding along walls; true when it moved all the way
  move(b, dx, dy, r, step, room) {
    let ok = true;
    if (this.open(b.x + dx, b.y, r, b.z, step, room)) b.x += dx; else ok = false;
    if (this.open(b.x, b.y + dy, r, b.z, step, room)) b.y += dy; else ok = false;
    return ok;
  },
  // a straight line from one point to another (z the heights): the share of the way it gets before something stops it
  // (1: clear). What stopped it: hitI (a cell, or -1) and hitFace (0 its west face, 1 east, 2 north, 3 south). Walls you
  // see through let it pass.
  trace(x0, y0, z0, x1, y1, z1) {
    const dx = x1 - x0, dy = y1 - y0;
    let mx = Math.floor(x0), my = Math.floor(y0);
    const ex = Math.floor(x1), ey = Math.floor(y1), sx = dx < 0 ? -1 : 1, sy = dy < 0 ? -1 : 1;
    const tdx = dx === 0 ? 1e30 : Math.abs(1 / dx), tdy = dy === 0 ? 1e30 : Math.abs(1 / dy);
    let tx = dx === 0 ? 1e30 : (dx < 0 ? x0 - mx : mx + 1 - x0) * tdx, ty = dy === 0 ? 1e30 : (dy < 0 ? y0 - my : my + 1 - y0) * tdy;
    this.hitI = -1; this.hitFace = -1;
    for (let k = 0; k < 200; k++) {
      if (mx === ex && my === ey) return 1;
      let t, face;
      if (tx < ty) { t = tx; tx += tdx; mx += sx; face = sx > 0 ? 0 : 1; } else { t = ty; ty += tdy; my += sy; face = sy > 0 ? 2 : 3; }
      if (t >= 1) return 1;
      if (!this.inside(mx, my)) { this.hitFace = face; return t; }
      const i = my * this.w + mx, z = z0 + (z1 - z0) * t;
      if (this.solid[i] || z < this.floor[i] || z > this.ceil[i]) { this.hitI = i; this.hitFace = face; return t; }
    }
    return 1;
  },
  see(x0, y0, z0, x1, y1, z1) { return this.trace(x0, y0, z0, x1, y1, z1) >= 0.999; },
  // how many steps from every cell to x y, for things that walk (step: the highest step up; room: headroom; through:
  // cells they get past whatever (doors they open); avoid: cells they'd rather not cross (fire), crossed only when
  // there's no other way); -1: no way
  flow(x, y, step, room, through, avoid) {
    const d = this.flowD, q = this.q, w = this.w, n = this.w * this.h;
    d.fill(-1); let head = 0, tail = 0;
    const s = this.at(x, y); if (s < 0 || s >= n) return d;
    d[s] = 0; q[tail++] = s;
    while (head < tail) {
      const i = q[head++], cx = i % w, cy = (i / w) | 0, fz = this.floor[i];
      for (let k = 0; k < 4; k++) {
        const nx = cx + (k === 0 ? 1 : k === 1 ? -1 : 0), ny = cy + (k === 2 ? 1 : k === 3 ? -1 : 0);
        if (nx < 0 || ny < 0 || nx >= w || ny >= this.h) continue;
        const j = ny * w + nx;
        if (d[j] >= 0 || this.solid[j] || this.mask[j] || (this.ceil[j] - this.floor[j] < room && !(through && through[j]))) continue;
        if (fz > this.floor[j] + step || this.floor[j] > fz + step) continue;      // (both ways: they walk to you)
        if (avoid && avoid[j]) { d[j] = d[i] + 24; q[tail++] = j; continue; }   // (the long way round, unless there's none)
        d[j] = d[i] + 1; q[tail++] = j;
      }
    }
    return d;
  }
};

// ---------------------------------------------------------------- the drawing itself
// RAYCORE makes the code that draws: the same on the page and in the helpers (its source starts them), so it uses
// nothing from outside itself. A Core draws columns x0..x1 of a picture w×h into buf (x1 - x0 wide).
function RAYCORE() {
  "use strict";
  function Core() {
    this.w = 0; this.h = 0; this.x0 = 0; this.x1 = 0; this.sw = 0; this.buf = null; this.depth = null; this.rowInv = null;
    this.tex = []; this.sky = null; this.dtex = [null]; this.cm = null; this.full = null; this.fogPx = 0;
    this.dim = 2.4; this.minL = 0; this.maxD = 40; this.queue = []; this.qn = 0; this.track = null; this.map = null; this.cam = null;
    this.mD = new Float32Array(6); this.mI = new Int32Array(6); this.mU = new Int32Array(6); this.mS = new Int32Array(6); this.mT = new Int32Array(6); this.mB = new Int32Array(6);
    this.far = 1;                                    // how soon a texture goes over to its smaller selves (0: never)
  }
  Core.prototype = {
    // A texture's smaller selves. Far off, many of a texture's texels fall in one pixel of the picture, and which of
    // them is drawn changes with every step you take: floors and ceilings crawl, and a small picture is mostly far
    // off. Each smaller self is the texture in blocks of 2, 4, 8 and 16 texels of one colour: the palette's nearest to
    // the block's own (as fully lit), from the ramps the block has; a block that's a quarter light or more stays a
    // light. They're kept at the texture's own size, so the drawing is the same and costs the same. Made the first
    // time a texture is seen far off (here and in each helper).
    smaller(t) {
      const px = t.px, CM = this.cm, full = this.full, m = [px];
      if (px.length !== 4096 || !CM) return [px, px, px, px, px];
      const has = new Uint8Array(16);
      for (let L = 1; L <= 4; L++) {
        const b = 1 << L, out = new Uint8Array(4096);
        for (let u = 0; u < 64; u += b) for (let v = 0; v < 64; v += b) {
          let r = 0, g = 0, bl = 0, n = 0, lr = 0, lg = 0, lb = 0, ln = 0; has.fill(0);
          for (let du = 0; du < b; du++) for (let dv = 0; dv < b; dv++) {
            const idx = px[(u + du) * 64 + v + dv]; if (!idx) continue;
            const c = CM[7936 | idx];
            if (full[idx]) { lr += c & 255; lg += (c >> 8) & 255; lb += (c >> 16) & 255; ln++; has[idx >> 4] |= 2; }
            else { r += c & 255; g += (c >> 8) & 255; bl += (c >> 16) & 255; n++; has[idx >> 4] |= 1; }
          }
          let best = 0;
          if (n + ln) {
            const lit = ln * 4 >= b * b || !n, k = lit ? ln : n, bit = lit ? 2 : 1, tr = (lit ? lr : r) / k, tg = (lit ? lg : g) / k, tb = (lit ? lb : bl) / k;
            let bd = 1e9;
            for (let ramp = 0; ramp < 16; ramp++) {
              if (!(has[ramp] & bit)) continue;
              for (let sh = ramp ? 0 : 1; sh < 16; sh++) {
                const idx = ramp * 16 + sh; if (!!full[idx] !== lit) continue;
                const c = CM[7936 | idx], dr = (c & 255) - tr, dg = ((c >> 8) & 255) - tg, db = ((c >> 16) & 255) - tb, d = dr * dr + dg * dg + db * db;
                if (d < bd) { bd = d; best = idx; }
              }
            }
          }
          for (let du = 0; du < b; du++) for (let dv = 0; dv < b; dv++) out[(u + du) * 64 + v + dv] = best;
        }
        m.push(out);
      }
      return (t.m = m);
    },
    // the texture to draw with where one pixel of the picture is st of its texels
    lod(t, st) { return st < 2 ? t.px : (t.m || this.smaller(t))[st >= 16 ? 4 : st >= 8 ? 3 : st >= 4 ? 2 : 1]; },
    size(w, h, x0, x1, buf) {
      this.w = w; this.h = h; this.x0 = x0; this.x1 = x1; this.sw = x1 - x0;
      this.buf = buf || new Uint32Array(this.sw * h); this.depth = new Float32Array(this.sw * h); this.rowInv = new Float32Array(h);
    },
    // where the camera is, without drawing (what sprite() and project() need)
    view(m, cam) {
      const t = Math.tan(cam.fov / 2);
      this.map = m; this.cam = cam; this.f = (this.w / 2) / t; this.hz = this.h / 2 + cam.pitch * this.h; this.dirX = Math.cos(cam.a); this.dirY = Math.sin(cam.a); this.qn = 0;
    },
    // the world from a camera {x, y, z (eye height), a (facing), pitch (looking up: a share of the height), fov (across)}
    render(m, cam) {
      this.view(m, cam);
      const w = this.w, h = this.h, x0 = this.x0, x1 = this.x1, sw = this.sw, buf = this.buf, dep = this.depth, CM = this.cm, tex = this.tex, sky = this.sky, dtex = this.dtex, W = m.w, H = m.h;
      const solid = m.solid, wtex = m.wtex, stex = m.stex, utex = m.utex, ftex = m.ftex, ctex = m.ctex, flo = m.floor, cei = m.ceil, lig = m.light, dyn = m.dyn, seen = m.seen;
      const tint = m.tint, dtint = m.dtint, wdec = m.wdec, fdec = m.fdec, mask = m.mask, track = this.track;
      const dirX = this.dirX, dirY = this.dirY, t = Math.tan(cam.fov / 2), plX = -dirY * t, plY = dirX * t;
      const f = this.f, hz = this.hz, px = cam.x, py = cam.y, ez = cam.z, dim = this.dim, rowInv = this.rowInv;
      const fogPx = this.fogPx, maxD = this.maxD || 40, mL = this.minL, MK = 64 / f * this.far, MF = MK * 1.5;   // (texels a pixel, a cell away: on a wall, on a floor)
      for (let y = 0; y < h; y++) { const d = y + 0.5 - hz; rowInv[y] = Math.abs(d) < 1e-3 ? 1e3 : 1 / d; }
      const R = (b) => b < 0 ? 0 : b > h ? h : Math.ceil(b - 0.5);
      // a wall's column at d1, from zTop down to zBot (made once a frame: it reads the column's state below)
      let xo = 0, d1 = 0, top = 0, bot = h, u = 0, Lw = 0, vs = 0, cb = 0;
      const wall = (T, zTop, zBot) => {
        const yA = Math.max(R(hz - (zTop - ez) * f / d1), top), yB = Math.min(R(hz - (zBot - ez) * f / d1), bot);
        if (yA >= yB) return;
        let s = (Lw - d1 * dim) | 0; s = s < mL ? mL : s > 31 ? 31 : s; s = cb | (s << 8);
        let v = (-(ez + (hz - (yA + 0.5)) * d1 / f)) * 64 + 65536;
        const step = vs, uu = u;
        for (let y = yA, o = yA * sw + xo; y < yB; y++, v += step, o += sw) { buf[o] = CM[s | T[uu | ((v | 0) & 63)]]; dep[o] = d1; }
      };
      const mD = this.mD, mI = this.mI, mU = this.mU, mS = this.mS, mT = this.mT, mB = this.mB, MM = mD.length;
      const skyW = sky ? sky.w : 1, skyH = sky ? sky.h : 1, skyK = sky ? skyH / (h * 0.62) : 0, TAU = Math.PI * 2;
      for (let x = x0; x < x1; x++) {
        xo = x - x0;
        const camX = 2 * (x + 0.5) / w - 1, rdx = dirX + plX * camX, rdy = dirY + plY * camX;
        let mx = Math.floor(px), my = Math.floor(py);
        const ddx = rdx === 0 ? 1e30 : Math.abs(1 / rdx), ddy = rdy === 0 ? 1e30 : Math.abs(1 / rdy), stX = rdx < 0 ? -1 : 1, stY = rdy < 0 ? -1 : 1;
        let sdx = rdx < 0 ? (px - mx) * ddx : (mx + 1 - px) * ddx, sdy = rdy < 0 ? (py - my) * ddy : (my + 1 - py) * ddy;
        let ci = my * W + mx, d0 = 0, mn = 0; top = 0; bot = h;
        let skyU = -1;
        for (let guard = 0; guard < 128 && top < bot; guard++) {
          let side;
          if (sdx < sdy) { d1 = sdx; sdx += ddx; mx += stX; side = 0; } else { d1 = sdy; sdy += ddy; my += stY; side = 1; }
          if (d1 > maxD) d1 = maxD;
          const cF = flo[ci], cC = cei[ci], Lc = lig[ci] + dyn[ci];
          cb = (dtint[ci] || tint[ci]) << 13;
          if (!seen[ci]) { seen[ci] = 1; if (track) track.push(ci); }
          // this cell's floor, d0 to d1 (its marks, if it has them)
          if (ez > cF) {
            const yA = Math.max(R(hz - (cF - ez) * f / d1), top), yB = Math.min(d0 > 0 ? R(hz - (cF - ez) * f / d0) : h, bot), k = (ez - cF) * f, fd = fdec[ci], T = fd ? dtex[fd].px : this.lod(tex[ftex[ci]], (d0 + d1) * 0.5 * MF);
            for (let y = yA, o = yA * sw + xo; y < yB; y++, o += sw) {
              const d = k * rowInv[y];
              let s = (Lc - d * dim) | 0; s = s < mL ? mL : s > 31 ? 31 : s;
              buf[o] = CM[cb | (s << 8) | T[((((px + rdx * d) * 64) & 63) << 6) | (((py + rdy * d) * 64) & 63)]]; dep[o] = d;
            }
            if (yA < yB && yB > 0) bot = Math.min(bot, yA);
          }
          // its ceiling (or the sky)
          if (ez < cC) {
            const yA = Math.max(d0 > 0 ? R(hz - (cC - ez) * f / d0) : 0, top), yB = Math.min(R(hz - (cC - ez) * f / d1), bot);
            if (ctex[ci] === 255 && sky) {
              if (skyU < 0) { let a = (cam.a + Math.atan(camX * t)) / TAU; a -= Math.floor(a); skyU = ((a * skyW) | 0) * skyH; }
              const S = sky.px;
              for (let y = yA, o = yA * sw + xo; y < yB; y++, o += sw) { let v = (skyH - 1 + (y + 0.5 - hz) * skyK) | 0; v = v < 0 ? 0 : v >= skyH ? skyH - 1 : v; buf[o] = CM[7936 | S[skyU + v]]; dep[o] = 1e9; }
            } else {
              const k = (ez - cC) * f, T = this.lod(tex[ctex[ci]], (d0 + d1) * 0.5 * MF);
              for (let y = yA, o = yA * sw + xo; y < yB; y++, o += sw) {
                const d = k * rowInv[y];
                let s = (Lc - d * dim) | 0; s = s < mL ? mL : s > 31 ? 31 : s;
                buf[o] = CM[cb | (s << 8) | T[((((px + rdx * d) * 64) & 63) << 6) | (((py + rdy * d) * 64) & 63)]]; dep[o] = d;
              }
            }
            if (yA < yB) top = Math.max(top, yB);
          }
          if (d1 >= maxD || mx < 0 || my < 0 || mx >= W || my >= H) break;
          const ni = my * W + mx;
          // where the ray meets the next cell's edge, across the wall's face
          let wx = side === 0 ? py + d1 * rdy : px + d1 * rdx; wx -= Math.floor(wx);
          if ((side === 0 && rdx > 0) || (side === 1 && rdy < 0)) wx = 1 - wx;
          u = ((wx * 64) | 0) << 6; Lw = Lc - (side ? 2 : 0); vs = 64 * d1 / f;
          if (solid[ni]) {
            const dc = wdec[ni * 4 + (side === 0 ? (stX > 0 ? 0 : 1) : (stY > 0 ? 2 : 3))];
            wall(dc ? dtex[dc].px : this.lod(tex[wtex[ni]], d1 * MK), cC, cF);
            if (!seen[ni]) { seen[ni] = 1; if (track) track.push(ni); }
            top = bot; break;
          }
          if (mask[ni] && mn < MM) {                   // a wall you see through: drawn over the rest of this column, after
            let s = (Lw - d1 * dim) | 0; s = s < mL ? mL : s > 31 ? 31 : s;
            mD[mn] = d1; mI[mn] = ni; mU[mn] = u; mS[mn] = cb | (s << 8); mT[mn] = top; mB[mn] = bot; mn++;
          }
          const nF = flo[ni], nC = cei[ni];
          if (nF > cF) { wall(this.lod(tex[stex[ni]], d1 * MK), nF, cF); bot = Math.min(bot, R(hz - (nF - ez) * f / d1)); }
          else bot = Math.min(bot, R(hz - (cF - ez) * f / d1));
          if (nC < cC) { wall(this.lod(tex[utex[ni]], d1 * MK), cC, nC); top = Math.max(top, R(hz - (nC - ez) * f / d1)); }
          else top = Math.max(top, R(hz - (cC - ez) * f / d1));
          ci = ni; d0 = d1;
        }
        for (let y = top, o = top * sw + xo; y < bot; y++, o += sw) { buf[o] = fogPx; dep[o] = 1e9; }   // (nothing there: far fog)
        // the walls you see through, the far ones first: one texture tall, standing on their cell's floor
        for (let k = mn - 1; k >= 0; k--) {
          const d = mD[k], ni = mI[k], T = tex[mask[ni]].px, uu = mU[k], s = mS[k], fz = flo[ni];
          const yA = Math.max(R(hz - (Math.min(cei[ni], fz + 1) - ez) * f / d), mT[k]), yB = Math.min(R(hz - (fz - ez) * f / d), mB[k]);
          if (yA >= yB) continue;
          const step = 64 * d / f; let v = (fz + 1 - ez - (hz - (yA + 0.5)) * d / f) * 64;
          for (let y = yA, o = yA * sw + xo; y < yB; y++, v += step, o += sw) { const idx = T[uu | ((v | 0) & 63)]; if (idx) { buf[o] = CM[s | idx]; dep[o] = d; } }
        }
      }
    },
    // the light's colour where a thing stands (its cell's tint), as a colormap offset
    tintAt(x, y) { const m = this.map; if (!m || x < 0 || y < 0 || x >= m.w || y >= m.h) return 0; const i = (y | 0) * m.w + (x | 0); return (m.dtint[i] || m.tint[i]) << 13; },
    // a sprite standing at x y (its foot at height z), light 0..31 (full: drawn as it is), flip: mirrored, scale, rm: its
    // colours swapped (256 indices: one set of sprites in many team colours)
    sprite(s, x, y, z, light, full, flip, scale, rm) {
      const c = this.cam, dx = x - c.x, dy = y - c.y, d = dx * this.dirX + dy * this.dirY;
      if (d < 0.15 || d > (this.maxD || 40)) return;
      if (this.qn >= this.queue.length) this.queue.push({});
      const q = this.queue[this.qn++];
      q.s = s; q.d = d; q.lat = dx * -this.dirY + dy * this.dirX; q.z = z; q.light = light; q.full = full; q.flip = flip; q.k = scale || 1; q.dot = 0;
      q.cb = full ? 0 : this.tintAt(x, y); q.x = x; q.y = y; q.rm = rm || null;
    },
    dot(x, y, z, idx, size, full) {                  // a speck (spark, blood, smoke): a small square, world size
      const c = this.cam, dx = x - c.x, dy = y - c.y, d = dx * this.dirX + dy * this.dirY;
      if (d < 0.3 || d > 24) return;                 // (none right at the eye: they'd fill the screen)
      if (this.qn >= this.queue.length) this.queue.push({});
      const q = this.queue[this.qn++];
      q.s = null; q.d = d; q.lat = dx * -this.dirY + dy * this.dirX; q.z = z; q.idx = idx; q.size = size; q.full = full; q.dot = 1; q.light = 24;
      q.cb = full ? 0 : this.tintAt(x, y); q.x = x; q.y = y;
    },
    // a list of specks at once, each {x, y, z} (and its own idx, size, full where they're not given here): the same as
    // dot() for each, without a number handed over for each (which is a number made on the heap, for every speck)
    dots(list, idx, size, full) {
      const c = this.cam, own = idx == null, m = this.map, W = m ? m.w : 0, H = m ? m.h : 0;
      for (let i = 0; i < list.length; i++) {
        const p = list[i], dx = p.x - c.x, dy = p.y - c.y, d = dx * this.dirX + dy * this.dirY;
        if (d < 0.3 || d > 24) continue;
        if (this.qn >= this.queue.length) this.queue.push({});
        const q = this.queue[this.qn++], f = own ? p.full : full, cx = p.x | 0, cy = p.y | 0;
        q.s = null; q.d = d; q.lat = dx * -this.dirY + dy * this.dirX; q.z = p.z; q.idx = own ? p.idx : idx; q.size = own ? p.size : size; q.full = f; q.dot = 1; q.light = 24;
        q.cb = f || p.x < 0 || p.y < 0 || cx >= W || cy >= H ? 0 : (m.dtint[cy * W + cx] || m.tint[cy * W + cx]) << 13;   // (its cell's tint, as tintAt says: worked out here, with no number handed over)
        q.x = p.x; q.y = p.y;
      }
    },
    flush() {                                         // the sprites, far to near, behind what's nearer
      const Q = this.queue, n = this.qn, w = this.w, h = this.h, x0 = this.x0, x1 = this.x1, sw = this.sw, buf = this.buf, dep = this.depth, CM = this.cm;
      const f = this.f, hz = this.hz, ez = this.cam.z, dim = this.dim, full = this.full, mL = this.minL, dotMax = Math.max(2, Math.round(h / 45));
      for (let i = 1; i < n; i++) { const e = Q[i]; let j = i - 1; while (j >= 0 && Q[j].d < e.d) { Q[j + 1] = Q[j]; j--; } Q[j + 1] = e; }
      for (let i = 0; i < n; i++) {
        const q = Q[i], d = q.d, sx = w / 2 + q.lat * f / d;
        if (q.dot) {
          const sz = Math.min(dotMax, Math.max(1, q.size * f / d) | 0), cy = hz - (q.z - ez) * f / d, X0 = (sx - sz / 2) | 0, Y0 = (cy - sz / 2) | 0;
          let s = (24 - d * dim) | 0; s = q.full ? 31 : s < 0 ? 0 : s > 31 ? 31 : s;
          const col = CM[q.cb | (s << 8) | q.idx];
          for (let y = Math.max(0, Y0); y < Math.min(h, Y0 + sz); y++) for (let x = Math.max(x0, X0); x < Math.min(x1, X0 + sz); x++) { const o = y * sw + x - x0; if (dep[o] > d) buf[o] = col; }
          continue;
        }
        const s = q.s; if (!s) continue;
        const k = f / d / s.ppu * q.k, swd = s.w * k, sh = s.h * k;
        const left = sx - s.ax * k, topY = hz - (q.z - ez) * f / d - s.ay * k;
        const X0 = Math.max(x0, Math.ceil(left - 0.5)), X1 = Math.min(x1, Math.ceil(left + swd - 0.5)), Y0 = Math.max(0, Math.ceil(topY - 0.5)), Y1 = Math.min(h, Math.ceil(topY + sh - 0.5));
        if (X0 >= X1 || Y0 >= Y1) continue;
        let L = (q.light - d * dim) | 0; L = L < mL ? mL : L > 31 ? 31 : L; const Ls = q.cb | (L << 8);
        const P = s.px, H = s.h, inv = 1 / k, rm = q.rm ? q.rm.px || q.rm : null;
        for (let x = X0; x < X1; x++) {
          let uu = ((x + 0.5 - left) * inv) | 0; if (uu >= s.w) uu = s.w - 1; if (q.flip) uu = s.w - 1 - uu;
          const col = uu * H;
          let v = (Y0 + 0.5 - topY) * inv;
          for (let y = Y0, o = Y0 * sw + x - x0; y < Y1; y++, v += inv, o += sw) {
            if (dep[o] <= d) continue;
            let idx = P[col + (v | 0)]; if (!idx) continue; if (rm) idx = rm[idx];
            buf[o] = CM[(q.full || full[idx] ? 7936 : Ls) | idx];
          }
        }
      }
      this.qn = 0;
    }
  };
  return Core;
}
const RayCore = RAYCORE();

// a helper's side: it keeps its own copy of the textures, the sprites and the map (sent once, then what changed), and
// draws its strip of each frame it's sent, handing the picture back
function RAYHELPER(Core) {
  const core = new Core(), store = [];
  let m = null; const seenNew = []; core.track = seenNew;
  onmessage = (e) => {
    const d = e.data;
    // (a texture's smaller selves are made as it arrives, while a level loads, not the first time it's seen far off)
    if (d.k === "pal") { core.cm = d.cm; core.full = d.full; core.fogPx = d.fogPx; for (const t of store) if (t && !t.m && t.px && t.px.length === 4096) core.smaller(t); return; }
    if (d.k === "tex") { store[d.id] = d.t; if (core.cm && d.t.px && d.t.px.length === 4096) core.smaller(d.t); return; }
    if (d.k === "map") { m = d.m; core.dtex = [null]; return; }
    if (d.k === "dtex") { core.dtex[d.slot] = { px: d.px }; return; }
    if (d.k !== "frame" || !m) return;
    const t0 = performance.now(), c = d.ch;
    for (let k = 0; k < c.i.length; k++) { const i = c.i[k]; m.floor[i] = c.floor[k]; m.ceil[i] = c.ceil[k]; m.light[i] = c.light[k]; m.dyn[i] = c.dyn[k]; m.tint[i] = c.tint[k]; m.dtint[i] = c.dtint[k]; }
    for (let k = 0; k < d.wd.length; k += 2) m.wdec[d.wd[k]] = d.wd[k + 1];
    for (let k = 0; k < d.fd.length; k += 2) m.fdec[d.fd[k]] = d.fd[k + 1];
    core.tex.length = d.tex.length; for (let k = 0; k < d.tex.length; k++) core.tex[k] = store[d.tex[k]];
    core.sky = d.sky >= 0 ? store[d.sky] : null; core.dim = d.dim; core.minL = d.minL; core.maxD = d.maxD; core.far = d.far;
    const need = (d.x1 - d.x0) * d.h;
    if (core.w !== d.w || core.h !== d.h || core.x0 !== d.x0 || core.x1 !== d.x1) core.size(d.w, d.h, d.x0, d.x1, null);
    core.buf = d.buf && d.buf.byteLength === need * 4 ? new Uint32Array(d.buf) : new Uint32Array(need);
    seenNew.length = 0;
    core.render(m, d.cam);
    const q = d.q;
    for (let k = 0; k < d.qn; k++) {
      const o = k * 9;
      if (q[o] < 0) core.dot(q[o + 1], q[o + 2], q[o + 3], q[o + 4], q[o + 5], q[o + 6]);
      else core.sprite(store[q[o]], q[o + 1], q[o + 2], q[o + 3], q[o + 4], q[o + 5], q[o + 6], q[o + 7], q[o + 8] ? store[q[o + 8]] : null);
    }
    core.flush();
    const ms = performance.now() - t0;
    if (d.slow > 1) { const until = performance.now() + ms * (d.slow - 1); while (performance.now() < until) { /* a slower processor, for checks */ } }
    postMessage({ k: "strip", id: d.id, x0: d.x0, buf: core.buf.buffer, seen: seenNew.length ? Int32Array.from(seenNew) : null, ms: performance.now() - t0 }, [core.buf.buffer]);
  };
}

// ---------------------------------------------------------------- the helpers, from the page's side
// n web workers, each drawing a strip of every frame. Two frames can be on their way at once, so the helpers never wait
// on the page; the newest finished world is what the page shows (the game's blits, a weapon in hand, go on top of it
// each frame): a frame or two behind, so the page's own work and the drawing overlap.
// (A strip's memory is handed to its helper and back each frame. Drawing into memory shared with the page instead, where
// a page may have it, was tried and measured: the page's collector came round no less often, so it isn't here.)
let helperURL = null;
const NONE32 = new Int32Array(0), NOLIST = [];
const NOCELLS = { i: NONE32, floor: new Float32Array(0), ceil: new Float32Array(0), light: new Uint8Array(0), dyn: new Uint8Array(0), tint: new Uint8Array(0), dtint: new Uint8Array(0) };
function Helpers(n, onFail) {
  if (!helperURL) helperURL = URL.createObjectURL(new Blob(["\"use strict\";\nconst Core = (" + RAYCORE.toString() + ")();\n(" + RAYHELPER.toString() + ")(Core);\n"], { type: "text/javascript" }));
  this.n = n; this.list = []; this.id = 0; this.done = 0; this.frames = new Map(); this.world = null; this.w = 0; this.h = 0; this.palVer = -1; this.map = null; this.shadow = null;
  this.ids = new WeakMap(); this.nextId = 1; this.ms = 0; this.fresh = 0; this.dead = false; this.onFail = onFail; this.depth = 2; this.qs = [];
  for (let i = 0; i < n; i++) {
    const wk = new Worker(helperURL);
    wk.onmessage = e => this.back(i, e.data);
    wk.onerror = () => this.fail();
    this.list.push({ wk, free: [], ms: 0 });
  }
}
Helpers.prototype = {
  get busy() { return this.frames.size; },
  fail() { if (this.dead) return; this.dead = true; this.stop(); if (this.onFail) this.onFail(); },
  stop() { for (const h of this.list) { try { h.wk.terminate(); } catch (e) { /* gone */ } } this.list = []; },
  post(msg, transfer) { for (const h of this.list) h.wk.postMessage(msg, transfer || []); },
  idOf(t) {                                          // a texture's or sprite's number: sent to the helpers the first time
    if (!t || typeof t !== "object") return 0;
    let id = this.ids.get(t);
    if (!id) { id = this.nextId++; this.ids.set(t, id); this.post({ k: "tex", id, t: { w: t.w, h: t.h, px: t.px || t, ax: t.ax, ay: t.ay, ppu: t.ppu } }); }
    return id;
  },
  prime(list) { for (const t of list) this.idOf(t); },   // send these now (a level's sprites), not when first drawn
  // one frame: send what changed, the camera and the sprites; false when two are already on their way
  send(ray, m, cam, core, slow) {
    if (this.frames.size >= this.depth || this.dead || !this.list.length) return false;
    const pal = ray.pal, n = m.w * m.h;
    if (pal.ver !== this.palVer) { this.palVer = pal.ver; this.post({ k: "pal", cm: pal.cmap, full: pal.full, fogPx: pal.fogPx }); }
    if (m !== this.map) {
      this.map = m; const keep = ["solid", "wtex", "stex", "utex", "ftex", "ctex", "floor", "ceil", "light", "dyn", "seen", "tint", "dtint", "mask", "wdec", "fdec"], copy = { w: m.w, h: m.h };
      for (const k of keep) copy[k] = m[k].slice();
      this.post({ k: "map", m: copy });
      this.shadow = { floor: m.floor.slice(), ceil: m.ceil.slice(), light: m.light.slice(), dyn: m.dyn.slice(), tint: m.tint.slice(), dtint: m.dtint.slice(), wdec: m.wdec.slice(), fdec: m.fdec.slice() };
      this.markVer = []; this.moved = -1;
    }
    const mk = ray.marks;
    if (mk && mk.map === m) for (let s = 1; s < mk.tex.length; s++) if ((this.markVer[s] || 0) !== mk.ver[s]) { this.markVer[s] = mk.ver[s]; this.post({ k: "dtex", slot: s, px: mk.tex[s].px.slice() }); }
    // the cells that changed (doors, lifts, lights)
    // (Nothing here is made anew each frame where it can be helped: a message's arrays are copied as it's sent, so the
    // same ones go again; most frames no cell has changed and no mark has moved.)
    const S = this.shadow;
    if (!this.chI || this.chI.length < n) this.chI = new Int32Array(n);
    const ch = this.chI; let k = 0;
    for (let i = 0; i < n; i++) {
      if (m.floor[i] !== S.floor[i] || m.ceil[i] !== S.ceil[i] || m.light[i] !== S.light[i] || m.dyn[i] !== S.dyn[i] || m.tint[i] !== S.tint[i] || m.dtint[i] !== S.dtint[i]) {
        ch[k++] = i; S.floor[i] = m.floor[i]; S.ceil[i] = m.ceil[i]; S.light[i] = m.light[i]; S.dyn[i] = m.dyn[i]; S.tint[i] = m.tint[i]; S.dtint[i] = m.dtint[i];
      }
    }
    let C = NOCELLS;
    if (k) {
      C = { i: ch.slice(0, k), floor: new Float32Array(k), ceil: new Float32Array(k), light: new Uint8Array(k), dyn: new Uint8Array(k), tint: new Uint8Array(k), dtint: new Uint8Array(k) };
      for (let j = 0; j < k; j++) { const i = ch[j]; C.floor[j] = m.floor[i]; C.ceil[j] = m.ceil[i]; C.light[j] = m.light[i]; C.dyn[j] = m.dyn[i]; C.tint[j] = m.tint[i]; C.dtint[j] = m.dtint[i]; }
    }
    let wd = NONE32, fd = NONE32; const sw = S.wdec, sf = S.fdec;      // (the marks moved onto faces and floors since the last frame)
    if (mk && mk.map === m && this.moved !== mk.moved) {
      this.moved = mk.moved; const a = [], b = [];
      for (let i = 0; i < m.wdec.length; i++) if (m.wdec[i] !== sw[i]) { sw[i] = m.wdec[i]; a.push(i, sw[i]); }
      for (let i = 0; i < n; i++) if (m.fdec[i] !== sf[i]) { sf[i] = m.fdec[i]; b.push(i, sf[i]); }
      if (a.length) wd = new Int32Array(a); if (b.length) fd = new Int32Array(b);
    }
    if (!this.texIds || this.texIds.length !== ray.tex.length) this.texIds = new Int32Array(ray.tex.length);
    const tex = this.texIds; for (let j = 0; j < ray.tex.length; j++) tex[j] = ray.tex[j] ? this.idOf(ray.tex[j]) : 0;
    const sky = ray.sky ? this.idOf(ray.sky) : -1;
    // the sprites and specks, as numbers (in a list kept for each size of list: 16, 32, 64… of them)
    const qn = core.qn; let cap = 16, slot = 0; while (cap < qn) { cap *= 2; slot++; }
    const q = this.qs[slot] || (this.qs[slot] = new Float64Array(cap * 9));
    for (let j = 0; j < qn; j++) {
      const e = core.queue[j], o = j * 9;
      if (e.dot) { q[o] = -1; q[o + 1] = e.x; q[o + 2] = e.y; q[o + 3] = e.z; q[o + 4] = e.idx; q[o + 5] = e.size; q[o + 6] = e.full ? 1 : 0; }
      else { q[o] = this.idOf(e.s); q[o + 1] = e.x; q[o + 2] = e.y; q[o + 3] = e.z; q[o + 4] = e.light; q[o + 5] = e.full ? 1 : 0; q[o + 6] = e.flip ? 1 : 0; q[o + 7] = e.k; q[o + 8] = e.rm ? this.idOf(e.rm) : 0; }
    }
    core.qn = 0;
    const w = ray.w, h = ray.h, cv = { x: cam.x, y: cam.y, z: cam.z, a: cam.a, pitch: cam.pitch, fov: cam.fov }, id = ++this.id, L = this.list.length;
    this.frames.set(id, { left: L, w, h, strips: [], ms: 0 });
    for (let j = 0; j < L; j++) {
      const hp = this.list[j], x0 = Math.round(w * j / L), x1 = Math.round(w * (j + 1) / L), need = (x1 - x0) * h * 4;
      let buf = null; while (hp.free.length) { const b0 = hp.free.pop(); if (b0.byteLength === need) { buf = b0; break; } }
      hp.wk.postMessage({ k: "frame", id, x0, x1, w, h, buf, cam: cv, ch: C, wd, fd, tex, sky, dim: ray.dim, minL: ray.minL, maxD: ray.maxD, far: ray.far, q, qn, slow: slow || 1 }, buf ? [buf] : NOLIST);
    }
    return true;
  },
  back(i, d) {                                       // a strip, drawn
    const hp = this.list[i]; if (!hp) return;
    hp.ms = d.ms;
    if (this.map && d.seen) for (let k = 0; k < d.seen.length; k++) this.map.seen[d.seen[k]] = 1;
    const f = this.frames.get(d.id);
    if (!f) { hp.free.push(d.buf); return; }
    f.strips.push({ i, x0: d.x0, buf: d.buf });
    if (hp.ms > f.ms) f.ms = hp.ms;
    if (--f.left > 0) return;
    // all of them: the picture, put together (unless it's a size the screen no longer is)
    this.frames.delete(d.id);
    const w = f.w, h = f.h;
    if (w === this.w && h === this.h && d.id > this.done) {
      if (!this.world || this.world.length !== w * h) this.world = new Uint32Array(w * h);
      const world = this.world, strips = f.strips;      // (a pixel at a time: a view of each row would be 540 new things a frame)
      for (let j = 0; j < strips.length; j++) {
        const src = new Uint32Array(strips[j].buf), sw = (src.length / h) | 0, x0 = strips[j].x0;
        for (let y = 0, o = 0; y < h; y++) { const d = y * w + x0; for (let x = 0; x < sw; x++) world[d + x] = src[o++]; }
      }
      this.done = d.id; this.fresh++;
    }
    for (let j = 0; j < f.strips.length; j++) { const s = f.strips[j]; this.list[s.i].free.push(s.buf); }
    const ms = f.ms;
    this.ms = this.ms ? this.ms + (ms - this.ms) * 0.15 : ms;           // (smoothed: one slow strip isn't a slow box)
  },
  size(w, h) { this.w = w; this.h = h; this.world = null; this.ms = 0; for (const hp of this.list) hp.free.length = 0; }
};

// ---------------------------------------------------------------- marks that stay (rivet holes, scorch, blood, oil)
// stamped into a copy of the wall's face or the floor's texture, so drawing them costs nothing; a pool of copies (max),
// the oldest given back when it's full. A stamp: {r: its radius in texels (64 a cell), kind: "hole" (dark, a rim),
// "scorch" (darker, fading out), "splat" (a colour: ramp), "stain" (a colour, faint), "frost" (a white star, ramp at its edges)}
function Marks(ray, m, max) {
  this.ray = ray; this.map = m; this.max = Math.max(4, max || 96); this.tex = [null]; this.key = [0]; this.order = []; this.byKey = new Map();
  this.ver = [0]; this.moved = 0; this.seed = 1;     // (ver: each copy's changes, moved: copies put on or taken off faces; for the helpers)
  ray.marks = this;
}
Marks.prototype = {
  // the slot for a wall face (key i·4 + face + 1) or a floor (key -(i + 1)), copied from its texture the first time
  slot(key, base) {
    let s = this.byKey.get(key);
    if (s) return s;
    if (this.tex.length <= this.max) { s = this.tex.length; this.tex.push({ px: new Uint8Array(4096) }); this.key.push(0); this.ver.push(0); }
    else { s = this.order.shift(); this.unhook(this.key[s]); }
    this.tex[s].px.set(base.px.length === 4096 ? base.px : new Uint8Array(4096).fill(1));
    this.key[s] = key; this.byKey.set(key, s); this.order.push(s); this.hook(key, s);
    return s;
  },
  hook(key, s) { const m = this.map; if (key > 0) m.wdec[key - 1] = s; else m.fdec[-key - 1] = s; this.moved++; },
  unhook(key) { if (!key) return; this.byKey.delete(key); this.hook(key, 0); },
  rnd() { this.seed = (this.seed * 16807) % 2147483647; return this.seed / 2147483647; },
  // one stamp into a texture's pixels, centred on texel (u, v); col: true when the texture's columns run up a wall
  stamp(px, u, v, st, wrapV) {
    const r = st.r, full = this.ray.pal.full, R2 = r * r, ramp = st.ramp == null ? 12 : st.ramp;
    for (let du = -Math.ceil(r); du <= r; du++) for (let dv = -Math.ceil(r); dv <= r; dv++) {
      const d2 = du * du + dv * dv; if (d2 > R2) continue;
      let uu = u + du, vv = v + dv; if (uu < 0 || uu > 63) continue;
      if (vv < 0 || vv > 63) { if (!wrapV) continue; vv &= 63; }
      const o = uu * 64 + vv, idx = px[o], k = Math.sqrt(d2) / Math.max(1, r), sh = idx & 15, rp = idx >> 4;
      if (full[idx] && st.kind !== "scorch") continue;
      if (st.kind === "hole") px[o] = k < 0.55 ? rp * 16 + 1 : k < 0.85 ? rp * 16 + Math.max(1, sh - 4) : rp * 16 + Math.min(15, sh + 2);
      else if (st.kind === "scorch") { if (this.rnd() < 1.15 - k) px[o] = (full[idx] ? 12 : rp) * 16 + Math.max(1, Math.round(sh * (0.25 + k * 0.7))); }
      else if (st.kind === "splat") { if (this.rnd() < (1 - k * k) * 0.95) px[o] = ramp * 16 + Math.max(1, Math.min(15, 4 + ((this.rnd() * 5) | 0) - (k > 0.7 ? 2 : 0))); }
      else if (st.kind === "stain") { if (this.rnd() < (1 - k) * 0.7) px[o] = ramp * 16 + Math.max(1, Math.min(sh, 3 + ((this.rnd() * 3) | 0))); }
      else if (st.kind === "frost") { const a = Math.atan2(dv, du) * 3, star = 0.55 + 0.45 * Math.abs(Math.cos(a)); if (this.rnd() < (1 - k / star) * 1.2) px[o] = (this.rnd() < 0.35 ? ramp : 0) * 16 + 11 + ((this.rnd() * 5) | 0); }
    }
  },
  // a mark on the face of wall cell i (face as RayMap.trace says), where the line hit it at x y z
  wall(i, face, x, y, z, st) {
    const m = this.map; if (i < 0 || face < 0 || !m.solid[i]) return;
    const base = this.ray.tex[m.wtex[i]]; if (!base) return;
    let a = face < 2 ? y : x; a -= Math.floor(a); if (face === 0 || face === 3) a = 1 - a;
    const s = this.slot(i * 4 + face + 1, base), u = Math.min(63, (a * 64) | 0), v = ((Math.floor(-z * 64) % 64) + 64) % 64;
    this.stamp(this.tex[s].px, u, v, st, true); this.touch(s);
  },
  // a mark on the floor, centred at x y: into every cell it reaches
  floor(x, y, st) {
    const m = this.map, rc = st.r / 64;
    for (let cy = Math.floor(y - rc); cy <= Math.floor(y + rc); cy++) for (let cx = Math.floor(x - rc); cx <= Math.floor(x + rc); cx++) {
      if (cx < 0 || cy < 0 || cx >= m.w || cy >= m.h) continue;
      const i = cy * m.w + cx; if (m.solid[i] || m.mask[i]) continue;
      const base = this.ray.tex[m.ftex[i]]; if (!base) continue;
      const s = this.slot(-(i + 1), base);
      this.stamp(this.tex[s].px, Math.round((x - cx) * 64), Math.round((y - cy) * 64), st, false); this.touch(s);
    }
  },
  touch(s) { this.ver[s]++; }
};

// ---------------------------------------------------------------- the renderer, from the game's side
const NOMARKS = [null];
function Ray(pal) {
  this.pal = pal; this.tex = []; this.sky = null; this.dim = 2.4; this.minL = 0; this.maxD = 40; this.w = 0; this.h = 0;   // (minL: the darkest a lit thing gets)
  this.far = 1;                                      // (how soon textures go over to their smaller selves: see RayCore.smaller; 0: never)
  this.core = new RayCore(); this.helpers = null; this.marks = null; this.slow = 1; this.drew = 0; this.missed = 0;
}
Ray.prototype = {
  size(w, h, buf) {
    this.w = w; this.h = h; this.buf = buf;
    this.core.size(w, h, 0, w, buf); this.depth = this.core.depth; this.rowInv = this.core.rowInv;
    if (this.helpers) this.helpers.size(w, h);
  },
  // helpers: n web workers each drawing a strip of the picture (0: all on the page). Where they can't start, the page draws.
  threads(n) {
    if (this.helpers) { this.helpers.stop(); this.helpers = null; }
    if (!n || typeof Worker === "undefined" || typeof Blob === "undefined") return 0;
    try { this.helpers = new Helpers(n, () => { this.helpers = null; }); this.helpers.size(this.w, this.h); } catch (e) { this.helpers = null; }
    return this.helpers ? n : 0;
  },
  get threaded() { return !!(this.helpers && !this.helpers.dead); },
  takeMissed() { const k = this.missed; this.missed = 0; return k; },   // frames the helpers couldn't take (for the governor)
  prime(list) { if (this.threaded) this.helpers.prime(list); },        // textures and sprites to the helpers now, not when first drawn
  get helperMs() { return this.threaded ? this.helpers.ms : 0; },
  sync() {
    const c = this.core, p = this.pal;
    c.tex = this.tex; c.sky = this.sky; c.dim = this.dim; c.minL = this.minL; c.maxD = this.maxD; c.cm = p.cmap; c.full = p.full; c.fogPx = p.fogPx; c.far = this.far;
    c.dtex = this.marks && this.marks.map === this.m ? this.marks.tex : NOMARKS;
  },
  // the world from a camera {x, y, z (eye height), a (facing), pitch (looking up: a share of the height), fov (across)}
  render(m, cam) {
    this.m = m; this.sync();
    if (this.threaded) { this.core.view(m, cam); this.cam = cam; return; }
    this.core.render(m, cam); this.cam = cam;
  },
  sprite(s, x, y, z, light, full, flip, scale, rm) { this.core.sprite(s, x, y, z, light, full, flip, scale, rm); },
  dot(x, y, z, idx, size, full) { this.core.dot(x, y, z, idx, size, full); },
  dots(list, idx, size, full) { this.core.dots(list, idx, size, full); },   // (a list of {x, y, z} specks at once: see RayCore.dots)
  // the sprites; with helpers, this frame goes to them and the newest one they've finished is put in the picture
  flush() {
    if (this.threaded) {
      const H = this.helpers;
      if (!H.send(this, this.m, this.core.cam, this.core, this.slow)) { this.missed++; this.core.qn = 0; }
      if (H.world && H.world.length === this.buf.length) this.buf.set(H.world);
      this.drew = H.fresh;
      return;
    }
    this.core.flush(); this.drew++;
  },
  // a sprite on the screen itself (a weapon in hand): its bottom middle at sx sy, scale screen pixels a sprite pixel
  blit(s, sx, sy, scale, light) {
    const w = this.w, h = this.h, buf = this.buf, cm = this.pal.cmap, full = this.pal.full, P = s.px, H = s.h;
    const left = sx - s.w * scale / 2, topY = sy - s.h * scale, inv = 1 / scale, Ls = Math.max(0, Math.min(31, light | 0)) << 8;
    const x0 = Math.max(0, Math.ceil(left - 0.5)), x1 = Math.min(w, Math.ceil(left + s.w * scale - 0.5)), y0 = Math.max(0, Math.ceil(topY - 0.5)), y1 = Math.min(h, Math.ceil(topY + s.h * scale - 0.5));
    for (let x = x0; x < x1; x++) {
      const col = Math.min(s.w - 1, ((x + 0.5 - left) * inv) | 0) * H;
      let v = (y0 + 0.5 - topY) * inv;
      for (let y = y0; y < y1; y++, v += inv) { const idx = P[col + Math.min(H - 1, v | 0)]; if (idx) buf[y * w + x] = cm[(full[idx] ? 31 << 8 : Ls) | idx]; }
    }
  },
  // this picture into a bigger one (a split screen's view): its top left at x y of dst, dw wide
  paste(dst, dw, x, y) { const w = this.w, b = this.buf; for (let r = 0; r < this.h; r++) dst.set(b.subarray(r * w, r * w + w), (y + r) * dw + x); },
  // where a world point is on the screen: [x, y, distance], or null behind
  project(x, y, z, out) {
    const c = this.core, cam = c.cam, dx = x - cam.x, dy = y - cam.y, d = dx * c.dirX + dy * c.dirY;
    if (d < 0.1) return null;
    out[0] = this.w / 2 + (dx * -c.dirY + dy * c.dirX) * c.f / d; out[1] = c.hz - (z - cam.z) * c.f / d; out[2] = d;
    return out;
  }
};
// how many helpers a box gets: none on one or two cores; on four (every Pi), two, leaving the page and the browser theirs
function helpersFor(p) { const c = (p && p.cores) || navigator.hardwareConcurrency || 1; return c >= 4 ? Math.min(3, c - 2) : 0; }

// ---------------------------------------------------------------- the screen: a picture made a pixel at a time, shown
// scaled up; through WebGL where the GPU is real (smooth or crisp scaling, a soft glow round bright things, a little
// vignette: on a Pi 4 or 5), else straight onto a 2D canvas
const POST_VS = `attribute vec2 aXY; varying vec2 vUV; void main() { vUV = vec2(aXY.x * 0.5 + 0.5, 0.5 - aXY.y * 0.5); gl_Position = vec4(aXY, 0.0, 1.0); }`;
// Each pixel of the picture is a crisp block at any size, a whole number of times as big or not: inside a block the
// picture's own pixel, and at its edges one pixel of the canvas going over to the next (uSharp: how many times as big,
// and how much of a block is its inside; 1 and 0: smooth all through). One look at the picture a pixel; GLOW: four more.
const POST_FS = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uT; uniform vec4 uSize; uniform vec4 uSharp; uniform float uVig; varying vec2 vUV;
#ifdef GLOW
uniform float uGlow;
#endif
void main() {
  vec2 p = vUV * uSize.xy, d = fract(p) - 0.5;
  vec2 uv = (floor(p) + (d - clamp(d, -uSharp.zw, uSharp.zw)) * uSharp.xy + 0.5) * uSize.zw;
  vec3 c = texture2D(uT, uv).rgb;
#ifdef GLOW
  vec3 b = texture2D(uT, uv + vec2(uSize.z * 1.5, 0.0)).rgb + texture2D(uT, uv - vec2(uSize.z * 1.5, 0.0)).rgb
         + texture2D(uT, uv + vec2(0.0, uSize.w * 1.5)).rgb + texture2D(uT, uv - vec2(0.0, uSize.w * 1.5)).rgb;
  c += max(b * 0.25 - 0.6, 0.0) * uGlow * 1.8;
#endif
  vec2 q = vUV - 0.5; c *= 1.0 - uVig * dot(q, q) * 1.6;
  gl_FragColor = vec4(c, 1.0);
}`;
// The picture is w × h; the canvas it's shown on is cw × ch, a size of its own: the screen's divided by a whole number
// (so the browser shows it crisp for nothing), and big enough for what's written over the picture (UI) to be read. A
// small picture costs the processor less; the canvas costs the GPU one look at the picture a pixel.
function Screen(c2d, cgl, useGL) {
  this.c2d = c2d; this.cgl = cgl; this.gl = null; this.w = 0; this.h = 0; this.cw = 0; this.ch = 0; this.crisp = true; this.P = {}; this.cur = null; this.mine = false;
  if (useGL) {
    try {
      const gl = cgl.getContext("webgl", { antialias: false, alpha: false, depth: false, preserveDrawingBuffer: false });
      if (!gl) throw new Error("no WebGL");
      this.gl = gl;
      if (!this.prog("plain")) throw new Error("no shader");
      this.quad = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.quad); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
      this.tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.tex);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      // what a UI needs of a renderer, to draw its list here (see UI.show)
      const S = this;
      this.g3 = { gl, canvas: cgl, vao: null, calls: 0, curBuf: null, lean: true, prog: name => S.prog(name), use(P) { if (S.cur !== P) { gl.useProgram(P.p); S.cur = P; } return P.u; },
        picture(c, o) {                                  // (o.mip: smooth, made smaller too, for smooth letters; else every dot of it hard-edged. Smooth ones are white, so only how solid each dot is is kept: a quarter of the room)
          const t = gl.createTexture(); const mip = !!(o && o.mip), as = mip ? gl.ALPHA : gl.RGBA; gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, as, as, gl.UNSIGNED_BYTE, c);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
          if (mip) gl.generateMipmap(gl.TEXTURE_2D);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, mip ? gl.LINEAR : gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_NEAREST : gl.NEAREST);
          return t;
        } };
    } catch (e) { this.gl = null; }
  }
  cgl.classList.toggle("hidden", !this.gl); c2d.classList.toggle("hidden", !!this.gl);
  if (!this.gl) { this.ctx = c2d.getContext("2d", { alpha: false }); this.tmp = document.createElement("canvas"); this.tctx = this.tmp.getContext("2d", { alpha: false }); }
}
Screen.prototype = {
  prog(name) {                                       // a program, made the first time it's wanted (null: this GPU can't)
    if (!(name in this.P)) {
      try { this.P[name] = name === "ui" || name === "uiPics" ? GL.prototype.program.call(this, UI_VS, name === "ui" ? UI_FS : UIPICS_FS) : GL.prototype.program.call(this, POST_VS, (name === "glow" ? "#define GLOW\n" : "") + POST_FS); }
      catch (e) { this.P[name] = null; }
    }
    return this.P[name];
  },
  // the picture's size (what the game draws into: u32, one number a pixel) and the canvas's (left out: the picture's)
  size(w, h, cw, ch) {
    cw = cw || w; ch = ch || h;
    if (w === this.w && h === this.h && cw === this.cw && ch === this.ch) return false;
    const pic = w !== this.w || h !== this.h;
    this.w = w; this.h = h; this.cw = cw; this.ch = ch;
    if (pic) { this.img = new ImageData(w, h); this.u8 = new Uint8Array(this.img.data.buffer); this.u32 = new Uint32Array(this.img.data.buffer); }
    if (this.gl) {
      const gl = this.gl; this.cgl.width = cw; this.cgl.height = ch; this.mine = false;
      if (pic) { gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null); }
    } else { this.c2d.width = cw; this.c2d.height = ch; this.tmp.width = w; this.tmp.height = h; }
    return pic;
  },
  filter() { /* (crisp or smooth is this.crisp, read each time the picture is shown) */ },
  present(glow, vig) {
    if (this.gl) {
      const gl = this.gl, P = (glow && this.prog("glow")) || this.prog("plain"), u = P.u, w = this.w, h = this.h;
      if (this.cur !== P) { gl.useProgram(P.p); this.cur = P; P.set = false; }
      if (!this.mine) {                               // (a UI was drawn here since: put back what it changed)
        gl.bindBuffer(gl.ARRAY_BUFFER, this.quad); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 8, 0);
        gl.disableVertexAttribArray(1); gl.disableVertexAttribArray(2);
        gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.viewport(0, 0, this.cw, this.ch);
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex); this.mine = true;
      }
      gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, this.u8);
      const sx = this.crisp ? Math.max(1, this.cw / w) : 1, sy = this.crisp ? Math.max(1, this.ch / h) : 1;
      if (!P.set || P.w !== w || P.h !== h || P.sx !== sx || P.sy !== sy) {
        P.set = true; P.w = w; P.h = h; P.sx = sx; P.sy = sy;
        gl.uniform4f(u.uSize, w, h, 1 / w, 1 / h); gl.uniform4f(u.uSharp, sx, sy, 0.5 - 0.5 / sx, 0.5 - 0.5 / sy);
      }
      if (u.uGlow) gl.uniform1f(u.uGlow, glow || 0);
      gl.uniform1f(u.uVig, vig == null ? 0.35 : vig);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    } else if (this.cw === this.w && this.ch === this.h) this.ctx.putImageData(this.img, 0, 0);
    else { this.tctx.putImageData(this.img, 0, 0); this.ctx.imageSmoothingEnabled = !this.crisp; this.ctx.drawImage(this.tmp, 0, 0, this.cw, this.ch); }
  },
  // what's written over the picture (a UI's list, in the canvas's own pixels), after present()
  show(ui) { if (this.gl) { this.mine = false; ui.show(this.g3); } else ui.show(null, this.ctx); }
};
// the rungs for a software-drawn game: the picture's height (16:9), frames a second, the WebGL glow (where there's a
// GPU). Every rung holds 60 but the lowest two: pixels are given up before frames, in small steps (the picture needn't
// go into the screen a whole number of times: see Screen), and when the smallest runs late, the frames.
LADDER.ray = [
  { h: 108, fps: 30, glow: 0 }, { h: 135, fps: 30, glow: 0 },
  { h: 108, fps: 60, glow: 0 }, { h: 120, fps: 60, glow: 0 }, { h: 135, fps: 60, glow: 0 }, { h: 150, fps: 60, glow: 0 }, { h: 180, fps: 60, glow: 0 },
  { h: 216, fps: 60, glow: 1 }, { h: 270, fps: 60, glow: 1 }, { h: 360, fps: 60, glow: 1 }
];
// a ladder for a game whose player holds the picture's size (lines), its frame rate (fps), or both (0: not held): the
// size at 30 and at 60, or every size at the rate held; null when nothing is held
function heldRay(lines, fps) {
  if (!lines && !fps) return null;
  const sizes = [], lad = [];
  if (lines) sizes.push(lines); else for (const r of LADDER.ray) if (sizes.indexOf(r.h) < 0) sizes.push(r.h);
  sizes.sort((a, b) => a - b);
  for (const f of fps ? [fps] : [30, 60]) for (const h of sizes) lad.push({ h, fps: f, glow: h >= 216 ? 1 : 0 });
  return lad;
}
// where a software-drawn game starts: from the script test (the CPU does the drawing). show: the canvas's height (the
// picture is shown on it, with what's written over it): 360 lines on a Pi 3, which is all its GPU is asked for
function planRay(p, b) {
  const cpu = b && b.cpu != null ? b.cpu : 100, top = LADDER.ray.length - 1, help = helpersFor(p), eff = help >= 2 ? cpu / 1.7 : cpu;
  let rung = eff < 12 ? 9 : eff < 30 ? 8 : eff < 60 ? 7 : eff < 110 ? 6 : eff < 180 ? 4 : 2, cap = top;   // (helpers: the picture drawn on other cores too)
  if (p.family === "pi3") { rung = Math.min(rung, 4); cap = 6; }
  const fx = p.webgl1 && !p.software;
  return { mode: "ray", rung, top: Math.min(cap, rung + 2), fx, helpers: help, show: !fx || p.family === "pi3" ? 360 : p.family === "pi4" ? 540 : 1080,
    why: "the processor draws it (script " + cpu + " ms" + (help ? ", " + help + " helpers on other cores" : "") + ")" + (fx ? "; the GPU adds the glow" : "") };
}

// ================================================================ streets: roads laid on the ground, a city's pieces, cars
// What a game on roads needs, each usable by itself: Kit.strip (a ribbon laid on the ground, as Kit.lay lays a patch),
// Roads (a network of lines through junctions: where they run, how high, what's near a place, the way from one
// junction to another, their surface a chunk at a time), Path.pace (how fast a line can be taken), Kit.tower, Kit.lamp
// and Kit.car (a city's still things and what drives in it, from recipes), Car (how a car moves: grip, slides, gears),
// and a Trail that keeps each point's height (marks on a hill). Halogen (halogen/) is built on them.

// A ribbon laid just over the ground along a line: Kit.lay's contract, for what's long (a road, a lane's line, a kerb,
// a path). pts: the line [x, z, x, z, …]; a and b: its two edges, as steps to the left of the line (a road 12 m wide:
// 6 and -6; a line down its middle: 0.12 and -0.12); ground(x, z), col(x, z), lift and norm(x, z, out) as lay takes
// them (no norm: lit as flat ground); ways: the line's way at each point [x, z, …] when the caller knows it (two
// strips that meet then share an edge). Two triangles a step, each corner on the ground with its own colour.
const STRIP = { v: new Float32Array(18 * 64) };
Kit.strip = function (m, pts, a, b, ground, col, lift, norm, ways) {
  const n = pts.length >> 1; if (n < 2) return m;
  if (STRIP.v.length < n * 18) STRIP.v = new Float32Array(n * 18 * 2);
  const V = STRIP.v, nv = Kit.nv || (Kit.nv = [0, 1, 0]), e = m.glow || 0, al = m.alpha; lift = lift == null ? 0.05 : lift;
  for (let i = 0; i < n; i++) {
    const x = pts[i * 2], z = pts[i * 2 + 1], p = i ? i - 1 : 0, q = i < n - 1 ? i + 1 : i;
    let tx = ways ? ways[i * 2] : pts[q * 2] - pts[p * 2], tz = ways ? ways[i * 2 + 1] : pts[q * 2 + 1] - pts[p * 2 + 1]; const l = Math.sqrt(tx * tx + tz * tz) || 1; tx /= l; tz /= l;
    for (let s = 0; s < 2; s++) {
      const off = s ? b : a, px = x + tz * off, pz = z - tx * off, c = col(px, pz), o = (i * 2 + s) * 9;
      if (norm) norm(px, pz, nv); else { nv[0] = 0; nv[1] = 1; nv[2] = 0; }
      V[o] = px; V[o + 1] = ground(px, pz) + lift; V[o + 2] = pz; V[o + 3] = nv[0]; V[o + 4] = nv[1]; V[o + 5] = nv[2]; V[o + 6] = (c >> 16) & 255; V[o + 7] = (c >> 8) & 255; V[o + 8] = c & 255;
    }
  }
  const pt = k => { k *= 9; m.put(V[k], V[k + 1], V[k + 2], V[k + 3], V[k + 4], V[k + 5], V[k + 6], V[k + 7], V[k + 8], al, e); };
  const tri = (A, B, C) => { const i = A * 9, j = B * 9, k = C * 9; pt(A); if ((V[j + 2] - V[i + 2]) * (V[k] - V[i]) - (V[j] - V[i]) * (V[k + 2] - V[i + 2]) > 0) { pt(B); pt(C); } else { pt(C); pt(B); } };
  m.room((n - 1) * 6);
  for (let i = 0; i + 1 < n; i++) { const k = i * 2; tri(k, k + 2, k + 3); tri(k, k + 3, k + 1); }
  return m;
};

// How fast a line can be taken, a speed for each of its samples: no faster than `top`, slow enough for each bend
// (sideways no harder than `lat`, m/s²) and soon enough to have braked for it (`brake`, m/s²). What races along the
// line reads it where it is. Returns a Float32Array (P.n).
Path.prototype.pace = function (top, lat, brake) {
  const n = this.n, v = new Float32Array(n), closed = this.closed;
  for (let i = 0; i < n; i++) {
    const a = closed ? (i - 2 + n) % n : Math.max(0, i - 2), b = closed ? (i + 2) % n : Math.min(n - 1, i + 2);
    const turn = Math.abs(U.wrap(Math.atan2(this.tx[b], this.tz[b]) - Math.atan2(this.tx[a], this.tz[a]))), ds = Math.abs(this.s[b] - this.s[a]) || (closed ? this.len : 1);
    const k = turn / (closed && ds > this.len / 2 ? this.len - ds : ds);
    v[i] = k > 1e-5 ? Math.min(top, Math.sqrt(lat / k)) : top;
  }
  for (let pass = 0; pass < (closed ? 2 : 1); pass++) for (let i = n - 2; i >= (closed ? -1 : 0); i--) {
    const j = (i + n) % n, k = (j + 1) % n, ds = k ? this.s[k] - this.s[j] : this.len - this.s[j], m = Math.sqrt(v[k] * v[k] + 2 * brake * Math.max(0.01, ds));
    if (v[j] > m) v[j] = m;
  }
  return v;
};

// A point's height kept with it, for marks and lights left on ground that isn't flat (Trail.step and ribbon keep one
// height for the whole trail: a wake on water). stepY(dt, x, y, z, strength), then ribbonY(mesh, lift, …) as ribbon.
Trail.prototype.stepY = function (dt, x, y, z, strength) {
  this.t -= dt; if (this.t > 0) return;
  if (!this.h) this.h = new Float32Array(this.max);
  this.t = this.every; const p = this.p, h = this.h, n = Math.min(this.n + 1, this.max);
  for (let k = n - 1; k > 0; k--) { p[k * 3] = p[k * 3 - 3]; p[k * 3 + 1] = p[k * 3 - 2]; p[k * 3 + 2] = p[k * 3 - 1]; h[k] = h[k - 1]; }
  p[0] = x; p[1] = z; p[2] = strength; h[0] = y; this.n = n;
};
Trail.prototype.ribbonY = function (m, lift, col, w0, dw, alpha, add) {
  const p = this.p, h = this.h, r = (col >> 16) & 255, g = (col >> 8) & 255, b = col & 255, e = add || 0, S = m.s; if (!h) return;
  for (let i = 0; i + 1 < this.n; i++) {
    const ax = p[i * 3], az = p[i * 3 + 1], bx = p[i * 3 + 3], bz = p[i * 3 + 4], ay = h[i] + lift, by = h[i + 1] + lift;
    let dx = bx - ax, dz = bz - az; const l = Math.sqrt(dx * dx + dz * dz) || 1; dx /= l; dz /= l;
    if (l > 30) continue;                              // (a jump from one place to another: not a mark between them)
    const wa = w0 + i * dw, wb = w0 + (i + 1) * dw;
    const aa = U.clamp((1 - i / this.max) * p[i * 3 + 2] * alpha, 0, 255) | 0, ab = U.clamp((1 - (i + 1) / this.max) * p[i * 3 + 5] * alpha, 0, 255) | 0;
    if (m.n + 6 > m.cap) return;
    S[0] = ax - dz * wa; S[1] = ay; S[2] = az + dx * wa; m.v(r, g, b, aa, e); S[0] = bx - dz * wb; S[1] = by; S[2] = bz + dx * wb; m.v(r, g, b, ab, e); S[0] = bx + dz * wb; S[2] = bz - dx * wb; m.v(r, g, b, ab, e);
    S[0] = ax - dz * wa; S[1] = ay; S[2] = az + dx * wa; m.v(r, g, b, aa, e); S[0] = bx + dz * wb; S[1] = by; S[2] = bz - dx * wb; m.v(r, g, b, ab, e); S[0] = ax + dz * wa; S[1] = ay; S[2] = az - dx * wa; m.v(r, g, b, aa, e);
  }
};

// ---------------------------------------------------------------- roads: lines through junctions
// o { nodes: [[x, z], …] the junctions (and a line's bends); lines: [{ pts: [node, node, …], half: half the road's
//   width (6), closed, kind }]: each a smooth line through its nodes, two lines that share a node cross there;
//   height(x, z): the land's (a junction takes it, and a line runs from one junction's height to the next, level for a
//   moment at each: `ease` 0 (flat through every junction, as a hill city's streets) … 1 (straight through)); step:
//   metres a sample (4) }
// near(x, z, out) → the nearest road: out [line, sample, how far from its middle, step to the left of it, its height
//   there, its way (x, z), half its width, the nearest junction (or -1) and how far]; false when none is within reach
// on(x, z) → on a road's surface (a line's width, or a junction's pad); height(x, z) → the road's own there
// grade(land, o) → the land brought to the roads: level across each (and `side` beyond: a pavement), back to its own
//   over `blend`; lay(mesh, x0, z0, x1, z1, o) → the surface in that square: asphalt strips, junction pads, lines
// find(a, b) → the junctions from a to b, the short way; route(nodes, o) → a Path along the roads through them
// paint(g, k, ox, oz, o) → drawn into a picture from above (a map)
function Roads(o) {
  this.o = o; this.step = o.step || 4; this.ease = o.ease == null ? 0.3 : o.ease;
  const hgt = o.height || (() => 0);
  this.nodes = o.nodes.map((p, i) => ({ i, x: p[0], z: p[1], y: 0, r: 0, at: [], to: [] }));
  this.lines = [];
  let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
  for (const nd of this.nodes) {                     // a junction's height: the land's about it
    let s = 0; for (let k = 0; k < 5; k++) { const a = k * TAU / 4; s += hgt(nd.x + (k < 4 ? Math.cos(a) * 12 : 0), nd.z + (k < 4 ? Math.sin(a) * 12 : 0)); }
    nd.y = s / 5; x0 = Math.min(x0, nd.x); z0 = Math.min(z0, nd.z); x1 = Math.max(x1, nd.x); z1 = Math.max(z1, nd.z);
  }
  for (let li = 0; li < o.lines.length; li++) {
    const L = o.lines[li], ids = L.pts, closed = !!L.closed, P = new Path(ids.map(i => [this.nodes[i].x, this.nodes[i].z]), { closed, step: this.step });
    const line = { i: li, P, half: L.half || 6, kind: L.kind || "street", closed, nodes: ids, hs: new Float32Array(P.n), name: L.name || "" };
    const n = ids.length, Y = k => this.nodes[ids[closed ? ((k % n) + n) % n : U.clamp(k, 0, n - 1)]].y;
    for (let k = 0; k < (closed ? n : n - 1); k++) {  // from each junction's height to the next: a cubic, its slope at the junctions `ease` of the land's
      const q0 = P.knots[k], q1 = k + 1 < P.knots.length ? P.knots[k + 1] : P.n, y1 = Y(k), y2 = Y(k + 1), m1 = (Y(k + 1) - Y(k - 1)) / 2 * this.ease, m2 = (Y(k + 2) - Y(k)) / 2 * this.ease;
      for (let q = q0; q < q1; q++) { const t = (q - q0) / (q1 - q0), t2 = t * t, t3 = t2 * t; line.hs[q] = (2 * t3 - 3 * t2 + 1) * y1 + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * y2 + (t3 - t2) * m2; }
    }
    if (!closed) line.hs[P.n - 1] = Y(n - 1);
    for (let k = 0; k < n; k++) { const nd = this.nodes[ids[k]]; nd.at.push([li, k]); nd.r = Math.max(nd.r, line.half); }
    for (let k = 0; k + 1 < n + (closed ? 1 : 0); k++) {   // who's joined to whom, and how far by road
      const a = ids[k], b = ids[(k + 1) % n], sa = P.s[P.knots[k]], sb = k + 1 < P.knots.length ? P.s[P.knots[k + 1]] : P.len, d = Math.abs(sb - sa);
      this.nodes[a].to.push([b, d, li, k, 1]); this.nodes[b].to.push([a, d, li, k, -1]);
    }
    this.lines.push(line);
  }
  for (const nd of this.nodes) nd.pad = nd.at.length > 1 ? nd.r * 1.3 : 0;   // (where lines cross: a pad round the junction)
  // every sample in a grid of squares, to find what's near a place without looking at every road
  const G = this.G = o.grid || 32, pad = 64; this.gx = Math.floor((x0 - pad) / G); this.gz = Math.floor((z0 - pad) / G);
  this.gw = Math.ceil((x1 + pad) / G) - this.gx + 1; this.gh = Math.ceil((z1 + pad) / G) - this.gz + 1;
  const count = new Int32Array(this.gw * this.gh + 1), cellOf = (x, z) => (Math.floor(z / G) - this.gz) * this.gw + Math.floor(x / G) - this.gx;
  for (const L of this.lines) for (let q = 0; q < L.P.n; q++) count[cellOf(L.P.x[q], L.P.z[q]) + 1]++;
  for (let i = 0; i < count.length - 1; i++) count[i + 1] += count[i];
  this.cs = count; this.ce = new Int32Array(count[count.length - 1]); const fill = new Int32Array(this.gw * this.gh);
  for (const L of this.lines) for (let q = 0; q < L.P.n; q++) { const c = cellOf(L.P.x[q], L.P.z[q]); this.ce[count[c] + fill[c]++] = L.i * 65536 + q; }
  this.out = new Float32Array(10);
}
Roads.prototype = {
  near(x, z, out, reach) {
    out = out || this.out;
    const G = this.G, gi = Math.floor(x / G) - this.gx, gj = Math.floor(z / G) - this.gz, R = reach == null ? 1 : Math.ceil(reach / G);
    let best = 1e18, bl = -1, bq = 0;
    for (let j = gj - R; j <= gj + R; j++) { if (j < 0 || j >= this.gh) continue; for (let i = gi - R; i <= gi + R; i++) { if (i < 0 || i >= this.gw) continue;
      const c = j * this.gw + i;
      for (let k = this.cs[c]; k < this.cs[c + 1]; k++) { const e = this.ce[k], L = this.lines[e >> 16], q = e & 65535, dx = L.P.x[q] - x, dz = L.P.z[q] - z, d = dx * dx + dz * dz - L.half * L.half * 0.25; if (d < best) { best = d; bl = e >> 16; bq = q; } }   // (a wide road counts as a little nearer)
    } }
    if (bl < 0) return false;
    const L = this.lines[bl], P = L.P, n = P.n;
    // onto the line itself: the nearer of the two pieces that meet at that sample
    let d2 = 1e18, off = 0, y = 0, tx = 0, tz = 0;
    for (let s = -1; s <= 0; s++) {
      let a = bq + s, b = a + 1; if (L.closed) { a = (a + n) % n; b = (b + n) % n; } else if (a < 0 || b >= n) continue;
      const ax = P.x[a], az = P.z[a], ex = P.x[b] - ax, ez = P.z[b] - az, l2 = ex * ex + ez * ez || 1, t = U.clamp(((x - ax) * ex + (z - az) * ez) / l2, 0, 1);
      const px = ax + ex * t - x, pz = az + ez * t - z, d = px * px + pz * pz;
      if (d < d2) { d2 = d; const l = Math.sqrt(l2); tx = ex / l; tz = ez / l; off = -(px * tz - pz * tx); y = L.hs[a] + (L.hs[b] - L.hs[a]) * t; }
    }
    out[0] = bl; out[1] = bq; out[2] = Math.sqrt(d2); out[3] = off; out[4] = y; out[5] = tx; out[6] = tz; out[7] = L.half;
    let nn = -1, nd2 = 1e18;                         // the junction it's nearest (the line's own: the one before or after)
    for (let k = 0; k < L.nodes.length; k++) { const nd = this.nodes[L.nodes[k]], dx = nd.x - x, dz = nd.z - z, d = dx * dx + dz * dz; if (d < nd2) { nd2 = d; nn = nd.i; } }
    out[8] = nn; out[9] = Math.sqrt(nd2);
    return true;
  },
  on(x, z) { const o = this.out; if (!this.near(x, z, o)) return false; return o[2] <= o[7] || (o[8] >= 0 && o[9] <= this.nodes[o[8]].pad); },
  height(x, z) { const o = this.out; return this.near(x, z, o) ? o[4] : 0; },
  grade(land, g) {
    g = g || {}; const side = g.side == null ? 3 : g.side, blend = g.blend || 10, o = new Float32Array(10), N = land.N, c = land.cell, h = land.h;
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const x = -land.half + i * c, z = -land.half + j * c; if (!this.near(x, z, o)) continue;
      const d = Math.max(0, o[2] - o[7] - side - c * 0.5); if (d >= blend) continue;   // (half a cell more: the corner beside the road is the road's too)
      const t = d / blend, k = t * t * (3 - 2 * t); h[j * N + i] = o[4] + (h[j * N + i] - o[4]) * k;
    }
    return this;
  },
  // o { ground(x, z), norm, lift (0.1), col(x, z, line) the asphalt's, pad: a junction's colour (the asphalt's),
  //   mark: the centre line's colour (0: none) and markLift, dash: [painted, gap] metres ([3, 6]); edge: a colour for a
  //   thin line along each side (0: none); walk: { w, col(x, z) } a pavement each side (none) }
  lay(m, x0, z0, x1, z1, o) {
    const lift = o.lift == null ? 0.1 : o.lift, R = Roads.run || (Roads.run = []), T = Roads.ways || (Roads.ways = []), D = Roads.dash || (Roads.dash = [0, 0, 0, 0, 0]);
    for (let li = 0; li < this.lines.length; li++) {
      const L = this.lines[li], P = L.P, n = P.n, last = L.closed ? n : n - 1, col = (x, z) => o.col(x, z, L);
      const flush = () => {
        if (R.length >= 4) {
          Kit.strip(m, R, L.half, -L.half, o.ground, col, lift, o.norm, T);
          if (o.walk) { const w = o.walk; Kit.strip(m, R, L.half + w.w, L.half, o.ground, w.col, lift + 0.04, o.norm, T); Kit.strip(m, R, -L.half, -L.half - w.w, o.ground, w.col, lift + 0.04, o.norm, T); }
          if (o.edge) { const ec = () => o.edge; Kit.strip(m, R, L.half - 0.35, L.half - 0.55, o.ground, ec, lift + 0.05, o.norm, T); Kit.strip(m, R, -L.half + 0.55, -L.half + 0.35, o.ground, ec, lift + 0.05, o.norm, T); }
        }
        R.length = 0; T.length = 0;
      };
      for (let q = 0; q < last; q += 2) {              // every other sample (8 m at a step of 4), each piece where its middle is
        const b = Math.min(last, q + 2) % n, mx = (P.x[q] + P.x[b]) / 2, mz = (P.z[q] + P.z[b]) / 2;
        if (mx < x0 || mx >= x1 || mz < z0 || mz >= z1) { flush(); continue; }
        if (!R.length) { R.push(P.x[q], P.z[q]); T.push(P.tx[q], P.tz[q]); }
        R.push(P.x[b], P.z[b]); T.push(P.tx[b], P.tz[b]);
      }
      flush();
      if (o.mark) {                                    // the line down the middle: a dash every so often, none across a junction
        const dash = o.dash || [3, 6], per = dash[0] + dash[1], mc = () => o.mark, w = L.half > 7 ? 0.16 : 0.12;
        for (let s = per * 0.5; s + dash[0] < P.len; s += per) {
          P.at(s + dash[0] / 2, D); const mx = D[0], mz = D[1]; if (mx < x0 || mx >= x1 || mz < z0 || mz >= z1) continue;
          let clear = true; for (let k = 0; k < L.nodes.length && clear; k++) { const nd = this.nodes[L.nodes[k]]; if (nd.pad && (nd.x - mx) * (nd.x - mx) + (nd.z - mz) * (nd.z - mz) < (nd.pad + 3) * (nd.pad + 3)) clear = false; }
          if (!clear) continue;
          const tx = D[2], tz = D[3]; D[0] = mx - tx * dash[0] / 2; D[1] = mz - tz * dash[0] / 2; D[2] = mx + tx * dash[0] / 2; D[3] = mz + tz * dash[0] / 2;
          Kit.strip(m, D, w, -w, o.ground, mc, o.markLift == null ? lift + 0.06 : o.markLift, o.norm);
        }
      }
    }
    const padCol = o.pad || ((x, z) => o.col(x, z, null)), Q = [];
    for (const nd of this.nodes) {                     // a pad where roads cross
      if (!nd.pad || nd.x < x0 || nd.x >= x1 || nd.z < z0 || nd.z >= z1) continue;
      Q.length = 0; for (let k = 0; k < 8; k++) { const a = (k + 0.5) / 8 * TAU; Q.push(nd.x + Math.cos(a) * nd.pad * 1.08, nd.z + Math.sin(a) * nd.pad * 1.08); }
      Kit.lay(m, Q, o.ground, padCol, lift + 0.02, false, o.norm);
    }
    return m;
  },
  // the junctions from a to b by the shortest roads ([a, …, b]; [] when there's no way)
  find(a, b) {
    const n = this.nodes.length, dist = new Float64Array(n).fill(1e18), prev = new Int32Array(n).fill(-1), done = new Uint8Array(n);
    dist[a] = 0;
    for (;;) {
      let u = -1, best = 1e18; for (let i = 0; i < n; i++) if (!done[i] && dist[i] < best) { best = dist[i]; u = i; }
      if (u < 0 || u === b) break;
      done[u] = 1;
      for (const e of this.nodes[u].to) if (dist[u] + e[1] < dist[e[0]]) { dist[e[0]] = dist[u] + e[1]; prev[e[0]] = u; }
    }
    if (a !== b && prev[b] < 0) return [];
    const out = []; for (let u = b; u >= 0; u = prev[u]) out.unshift(u);
    return out;
  },
  link(a, b) { for (const e of this.nodes[a].to) if (e[0] === b) return e; return null; },   // the road from a to its neighbour b: [b, metres, line, knot, +1 | -1]
  // A line along the roads through these junctions (each next to the one before; find() gives such a list), for a
  // race, a patrol or a way shown on a map: a Path of its own, cutting each corner a little as a driver would. o {
  // closed, step (3), every: metres between its points along a road (14), cut: how far from a turn's junction it leaves
  // the road's middle (12) }. Returns the Path, with .nodes (the junctions) and .nodeAt[k]: the sample nearest junction k.
  route(ids, o) {
    o = o || {}; const every = o.every || 14, cut = o.cut == null ? 12 : o.cut, closed = !!o.closed, pts = [], T = [0, 0, 0, 0, 0], n = ids.length;
    const span = k => this.link(ids[k], ids[(k + 1) % n]);
    for (let k = 0; k < (closed ? n : n - 1); k++) {
      const e = span(k); if (!e) throw new Error("no road from junction " + ids[k] + " to " + ids[(k + 1) % n]);
      const L = this.lines[e[2]], P = L.P, s0 = P.s[P.knots[e[3]]], s1 = e[3] + 1 < P.knots.length ? P.s[P.knots[e[3] + 1]] : P.len;
      const from = e[4] > 0 ? s0 : s1, to = e[4] > 0 ? s1 : s0, len = Math.abs(to - from), dir = to > from ? 1 : -1;
      const prev = closed || k > 0 ? span((k - 1 + n) % n) : null, next = closed || k + 2 < n ? span((k + 1) % n) : null;
      const turnIn = prev && prev[2] !== e[2], turnOut = next && next[2] !== e[2];
      // the junction itself when the way goes straight on (or starts there); a turn leaves it out and rounds the corner
      if (!turnIn) { P.at(from, T); pts.push([T[0], T[1]]); }
      const a = turnIn ? Math.min(cut, len * 0.3) : every, b = len - (turnOut ? Math.min(cut, len * 0.3) : every * 0.5);
      const steps = Math.max(1, Math.round((b - a) / every));
      for (let i = 0; i <= steps; i++) { P.at(from + dir * (a + (b - a) * i / steps), T); pts.push([T[0], T[1]]); }
    }
    if (!closed) { const nd = this.nodes[ids[n - 1]]; pts.push([nd.x, nd.z]); }
    const R = new Path(pts, { closed, step: o.step || 3 });
    R.nodes = ids.slice(); R.nodeAt = ids.map(i => R.near(this.nodes[i].x, this.nodes[i].z));
    return R;
  },
  paint(g, k, ox, oz, o) {
    o = o || {}; g.lineCap = "round"; g.lineJoin = "round";
    for (let pass = 0; pass < 2; pass++) for (const L of this.lines) {
      const P = L.P; g.beginPath();
      for (let q = 0; q < P.n; q += 2) { const x = (P.x[q] - ox) * k, z = (P.z[q] - oz) * k; if (q) g.lineTo(x, z); else g.moveTo(x, z); }
      if (L.closed) g.closePath(); else g.lineTo((P.x[P.n - 1] - ox) * k, (P.z[P.n - 1] - oz) * k);
      if (!pass) { g.strokeStyle = o.edge || "#55585e"; g.lineWidth = Math.max(1, (L.half * 2 + (o.side == null ? 6 : o.side)) * k); }
      else { g.strokeStyle = o.col || "#24262b"; g.lineWidth = Math.max(1, L.half * 2 * k); }
      g.stroke();
    }
    if (o.mark) for (const L of this.lines) {
      const P = L.P; g.beginPath(); g.setLineDash([3 * k, 6 * k]); g.strokeStyle = o.mark; g.lineWidth = Math.max(0.6, 0.3 * k);
      for (let q = 0; q < P.n; q += 2) { const x = (P.x[q] - ox) * k, z = (P.z[q] - oz) * k; if (q) g.lineTo(x, z); else g.moveTo(x, z); }
      g.stroke(); g.setLineDash([]);
    }
  }
};
// A city's streets as a net: ni × nj junctions `pitch` apart about the middle, each pushed up to `warp` metres off its
// place (smoothly: a street bends, it doesn't zigzag), one line along each row and each column. keep(x, z, i, j):
// false leaves a junction out (water, a park), and a line breaks there. wide(i, j, along): half a road's width for a
// row (along 0) or a column (1). Returns { nodes, lines, id(i, j) → the junction's number or -1 } for `new Roads`.
Roads.net = function (o) {
  const ni = o.ni, nj = o.nj, pitch = o.pitch || 120, warp = o.warp == null ? 24 : o.warp, rnd = U.rand(o.seed || 1), nodes = [], lines = [], id = new Int32Array(ni * nj).fill(-1);
  const gx = [], gz = []; for (let k = 0; k < 64; k++) { gx.push(rnd() * 2 - 1); gz.push(rnd() * 2 - 1); }
  const soft = (g, u, v) => { const i = Math.floor(u), j = Math.floor(v), fu = u - i, fv = v - j, a = fu * fu * (3 - 2 * fu), b = fv * fv * (3 - 2 * fv), at = (p, q) => g[((p & 7) + (q & 7) * 8) & 63];
    return at(i, j) + (at(i + 1, j) - at(i, j)) * a + (at(i, j + 1) - at(i, j)) * b + (at(i, j) - at(i + 1, j) - at(i, j + 1) + at(i + 1, j + 1)) * a * b; };
  for (let j = 0; j < nj; j++) for (let i = 0; i < ni; i++) {
    const x = (i - (ni - 1) / 2) * pitch + soft(gx, i * 0.45, j * 0.45) * warp, z = (j - (nj - 1) / 2) * pitch + soft(gz, i * 0.45 + 3.3, j * 0.45 + 1.7) * warp;
    if (o.keep && !o.keep(x, z, i, j)) continue;
    id[j * ni + i] = nodes.length; nodes.push([x, z]);
  }
  const run = (pts, half, kind, name) => { if (pts.length > 1) lines.push({ pts: pts.slice(), half, kind, name }); pts.length = 0; };
  const wide = o.wide || (() => 6), pts = [];
  for (let j = 0; j < nj; j++) { const h = wide(0, j, 0); for (let i = 0; i < ni; i++) { const k = id[j * ni + i]; if (k < 0) run(pts, h, h > 7 ? "avenue" : "street", "r" + j); else pts.push(k); } run(pts, h, h > 7 ? "avenue" : "street", "r" + j); }
  for (let i = 0; i < ni; i++) { const h = wide(i, 0, 1); for (let j = 0; j < nj; j++) { const k = id[j * ni + i]; if (k < 0) run(pts, h, h > 7 ? "avenue" : "street", "c" + i); else pts.push(k); } run(pts, h, h > 7 ? "avenue" : "street", "c" + i); }
  return { nodes, lines, ni, nj, id: (i, j) => i < 0 || j < 0 || i >= ni || j >= nj ? -1 : id[j * ni + i] };
};

// ---------------------------------------------------------------- a city's still things
// A building: w wide (across x), d deep, h high, standing at x y z turned by yaw, its front to +z. Walls and a roof
// into m, what's lit into glow: windows, a shop front, a sign, a light on a tall roof. o { seed, wall, trim, glass (a
// dark window), lit: [colours of lit windows], sign: a colour (0: none), floor: metres a storey (3.4), foot: how far
// its walls go on under y (1: over ground that isn't level), detail: 0 a few bands of light a wall (some 40
// triangles), 1 each storey its own band in pieces (some 150), 2 windows one by one on the two lowest storeys too,
// kind: "block" | "tower" (set back near the top) | "shed" (low and wide, a pitched roof, few lights) }.
Kit.tower = function (m, glow, x, y, z, yaw, w, d, h, o) {
  o = o || {}; const r = U.rand((o.seed || 1) * 7919 + 13), det = o.detail || 0, wall = o.wall == null ? 0x2a2c34 : o.wall, trim = o.trim == null ? shadeK(wall, 0.7) : o.trim, glass = o.glass == null ? 0x0e1016 : o.glass;
  const lit = o.lit || [0xffd9a0, 0xffe9c8, 0xbfe6ff], fl = o.floor || 3.4, foot = o.foot == null ? 1 : o.foot, kind = o.kind || "block", hw = w / 2, hd = d / 2;
  m.at(x, y, z, yaw, 1); glow.at(x, y, z, yaw, 1); const g0 = glow.glow; glow.glow = 127;
  const side = (mm, f, u0, y0, u1, y1, col, out) => {  // a flat piece on wall f (0 front +z, 1 right -x, 2 back, 3 left +x), from u0 y0 to u1 y1 across it, `out` proud of it
    const W = f & 1 ? hd : hw, D = (f & 1 ? hw : hd) + (out || 0), a = u0 * W, b = u1 * W;
    if (f === 0) mm.quad(a, y0, D, b, y0, D, b, y1, D, a, y1, D, col, 0, (y0 + y1) / 2, 0);
    else if (f === 2) mm.quad(-a, y0, -D, -b, y0, -D, -b, y1, -D, -a, y1, -D, col, 0, (y0 + y1) / 2, 0);
    else if (f === 1) mm.quad(-D, y0, a, -D, y0, b, -D, y1, b, -D, y1, a, col, 0, (y0 + y1) / 2, 0);
    else mm.quad(D, y0, -a, D, y0, -b, D, y1, -b, D, y1, -a, col, 0, (y0 + y1) / 2, 0);
  };
  if (kind === "shed") {
    const e = h * 0.72; for (let f = 0; f < 4; f++) side(m, f, -1, -foot, 1, e, f & 1 ? wall : shadeK(wall, 0.92));
    m.quad(-hw, e, hd, hw, e, hd, hw, h, 0, -hw, h, 0, trim, 0, 0, 0); m.quad(hw, e, -hd, -hw, e, -hd, -hw, h, 0, hw, h, 0, shadeK(trim, 0.85), 0, 0, 0);
    m.tri(-hw, e, hd, -hw, h, 0, -hw, e, -hd, wall, 0, e, 0); m.tri(hw, e, hd, hw, e, -hd, hw, h, 0, wall, 0, e, 0);
    side(m, 0, -0.5, 0, 0.1, e * 0.7, glass, 0.03);                             // a big door, and a lamp over it
    side(glow, 0, -0.26, e * 0.76, -0.14, e * 0.76 + 0.3, lit[0], 0.05);
    if (det > 0) for (let k = 0; k < 3; k++) { const on = r() < 0.5; side(on ? glow : m, 0, 0.3 + k * 0.2, e * 0.55, 0.42 + k * 0.2, e * 0.7, on ? lit[(r() * lit.length) | 0] : glass, 0.03); }
    glow.glow = g0; m.at(0, 0, 0); glow.at(0, 0, 0); return m;
  }
  const top = kind === "tower" && h > 30 ? h * (0.72 + r() * 0.12) : h, n = Math.max(1, Math.floor((top - 1.2) / fl));
  for (let f = 0; f < 4; f++) side(m, f, -1, -foot, 1, top, f & 1 ? shadeK(wall, 0.9) : wall);
  m.quad(-hw, top, hd, hw, top, hd, hw, top, -hd, -hw, top, -hd, trim, 0, top - 1, 0);
  if (top < h) {                                       // a tower's upper part, set back
    const k = 0.62, t = h; m.at(x, y, z, yaw, k, 1, k);
    for (let f = 0; f < 4; f++) side(m, f, -1, top, 1, t, f & 1 ? shadeK(wall, 0.9) : wall);
    m.quad(-hw, t, hd, hw, t, hd, hw, t, -hd, -hw, t, -hd, trim, 0, t - 1, 0);
    glow.at(x, y, z, yaw, k, 1, k); for (let f = 0; f < 4; f++) for (let s = 0, ns = Math.max(1, Math.floor((t - top) / fl / (det ? 1 : 2))); s < ns; s++) if (r() < 0.6) { const y0 = top + (s + 0.3) * (t - top) / ns; side(glow, f, -0.8, y0, 0.8, y0 + 1.3, lit[(r() * lit.length) | 0], 0.04); }
    m.at(x, y, z, yaw, 1); glow.at(x, y, z, yaw, 1);
  }
  if (det > 0 && top >= h) { const p = 0.5; for (let f = 0; f < 4; f++) side(m, f, -1, top, 1, top + p, shadeK(wall, 0.8)); if (r() < 0.6) m.box((r() - 0.5) * hw, top, (r() - 0.5) * hd, 2.4, 1.6, 2.4, shadeK(trim, 1.2)); }
  // the ground floor on the street: a shop front's glass, lit or dark, and a sign over it
  const shop = o.shop == null ? r() < 0.6 : o.shop, g1 = Math.min(3.2, top * 0.6);
  if (shop) { const on = r() < 0.75; side(on ? glow : m, 0, -0.84, 0.5, 0.84, g1 - 0.4, on ? shadeK(lit[(r() * lit.length) | 0], 0.8) : glass, 0.04);
    if (o.sign) { const sw = 0.25 + r() * 0.4, sx = (r() * 2 - 1) * (0.8 - sw); side(glow, 0, sx - sw, g1 - 0.25, sx + sw, g1 + 0.55, o.sign, 0.12); } }
  // lit windows. A storey is a band across a wall: all of it (detail 0: a few a wall, the rest left dark), or in pieces
  const first = shop ? 1 : 0;
  for (let f = 0; f < 4; f++) {
    const W = f & 1 ? d : w, cols = Math.max(1, Math.round(W / 4.5));
    if (!det) {
      const want = Math.min(n - first, 2 + ((r() * 3) | 0) + (n > 8 ? 2 : 0));
      for (let k = 0; k < want; k++) { const s = first + ((r() * (n - first)) | 0), u0 = r() < 0.5 ? -0.86 : -0.86 + r() * 0.8, u1 = Math.min(0.86, u0 + 0.5 + r() * 1.2), y0 = 1 + s * fl + fl * 0.3;
        side(glow, f, u0, y0, u1, y0 + fl * 0.45, lit[(r() * lit.length) | 0], 0.04); }
      continue;
    }
    for (let s = first; s < n; s++) {
      const y0 = 1 + s * fl + fl * 0.28, y1 = y0 + fl * 0.5, each = det > 1 && s < first + 2;
      if (each) { for (let c = 0; c < cols; c++) { const u0 = -0.88 + c * 1.76 / cols + 0.06, u1 = u0 + 1.76 / cols - 0.12, on = r() < 0.5; side(on ? glow : m, f, u0, y0, u1, y1, on ? lit[(r() * lit.length) | 0] : glass, 0.04); } continue; }
      let u = -0.88; while (u < 0.86) {                // pieces of light and dark along the storey
        const len = Math.min(0.88 - u, (1 + ((r() * 3) | 0)) * 1.76 / cols), on = r() < 0.42;
        side(on ? glow : m, f, u + 0.03, y0, u + len - 0.03, y1, on ? lit[(r() * lit.length) | 0] : glass, 0.04); u += len;
      }
    }
  }
  if (h > 44) { glow.at(x, y, z, yaw, 1); glow.box(0, h + 2.2, 0, 0.5, 0.5, 0.5, 0xff3a3a); m.box(0, h, 0, 0.18, 2.2, 0.18, 0x30323a); }   // a mast and its red light
  glow.glow = g0; m.at(0, 0, 0); glow.at(0, 0, 0);
  return m;
};
// A street lamp at x y z, its arm reaching `reach` to its own +z (turn it to the road with yaw); post and arm into m,
// the lamp itself lit. o { h (7), reach (2.4), post, light }. Returns where the light is: [x, y, z].
Kit.lamp = function (m, x, y, z, yaw, o) {
  o = o || {}; const h = o.h || 7, reach = o.reach == null ? 2.4 : o.reach, post = o.post == null ? 0x30323a : o.post, light = o.light == null ? 0xffd9a0 : o.light, g0 = m.glow;
  m.at(x, y, z, yaw, 1); m.stack([[0.13, -0.3], [0.09, h]], 4, post, null);
  m.box(0, h - 0.1, reach / 2, 0.12, 0.12, reach, post);
  m.glow = 127; m.box(0, h - 0.28, reach - 0.3, 0.42, 0.16, 0.8, light); m.glow = g0;
  m.at(0, 0, 0);
  return [x + Math.sin(yaw) * reach, y + h - 0.3, z + Math.cos(yaw) * reach];
};
// A car from a recipe, about its own middle, standing on y = 0 and facing +z (its left is +x). o { len (4.3), wide
// (1.8), high (1.3): its roof; hood, deck: how much of its length is bonnet and boot (0.3, 0.16); belt: the body's
// height under the windows (0.78); nose, tail: how high its ends are of that (0.8, 0.9); roof: the cabin's width at the
// top of the body's (0.76); clear: off the ground (0.2); wheel: its radius (0.33); base: between the axles of its
// length (0.6); body, trim, glass, tyre, rim: colours; wing: a spoiler's height over the boot (0: none); scoop: one
// on the bonnet; lights: [front, rear] colours (lit by themselves) }. Some 200 triangles.
Kit.car = function (m, o) {
  o = o || {}; const L = o.len || 4.3, W = o.wide || 1.8, H = o.high || 1.3, hood = o.hood == null ? 0.3 : o.hood, deck = o.deck == null ? 0.16 : o.deck, belt = o.belt || 0.78;
  const nose = (o.nose == null ? 0.8 : o.nose) * belt, tail = (o.tail == null ? 0.9 : o.tail) * belt, rk = o.roof == null ? 0.76 : o.roof, cl = o.clear == null ? 0.2 : o.clear, wr = o.wheel || 0.33;
  const body = o.body == null ? 0xd0d4dc : o.body, trim = o.trim == null ? 0x15161a : o.trim, glass = o.glass == null ? 0x0c1018 : o.glass, tyre = o.tyre == null ? 0x0c0c0e : o.tyre, rim = o.rim == null ? 0x8a8e96 : o.rim;
  const lights = o.lights || [0xfff2d0, 0xff2a2a], hw = W / 2, z0 = -L / 2, z1 = L / 2, g0 = m.glow, dark = shadeK(body, 0.72);
  m.at(0, 0, 0);
  // the body: sections from tail to nose, each [z, half its width, its top], sides and top between each pair
  const zc1 = z1 - L * hood, zc0 = z0 + L * deck, S = [[z0, hw * 0.9, tail * 0.92], [z0 + 0.22, hw, tail], [zc0, hw, belt], [zc1, hw, belt], [z1 - 0.35, hw * 0.97, nose], [z1, hw * 0.86, nose * 0.82]];
  for (let k = 0; k + 1 < S.length; k++) {
    const a = S[k], b = S[k + 1], cy = (a[2] + b[2]) / 2;
    m.quad(a[1], cl, a[0], b[1], cl, b[0], b[1], b[2], b[0], a[1], a[2], a[0], body, 0, cy, (a[0] + b[0]) / 2);
    m.quad(-a[1], cl, a[0], -a[1], a[2], a[0], -b[1], b[2], b[0], -b[1], cl, b[0], body, 0, cy, (a[0] + b[0]) / 2);
    m.quad(-a[1], a[2], a[0], a[1], a[2], a[0], b[1], b[2], b[0], -b[1], b[2], b[0], shadeK(body, 1.08), 0, 0, (a[0] + b[0]) / 2);
  }
  const A = S[0], B = S[S.length - 1];
  m.quad(-A[1], cl, A[0], A[1], cl, A[0], A[1], A[2], A[0], -A[1], A[2], A[0], dark, 0, 0.5, 0);          // tail and nose
  m.quad(B[1], cl, B[0], -B[1], cl, B[0], -B[1], B[2], B[0], B[1], B[2], B[0], shadeK(body, 0.9), 0, 0.5, 0);
  m.quad(-hw * 0.9, cl, z0, hw * 0.9, cl, z0, hw * 0.86, cl, z1, -hw * 0.86, cl, z1, trim, 0, 1, 0);       // its underside
  for (const sd of [-1, 1]) m.quad(sd * (hw + 0.015), cl, zc0 - 0.3, sd * (hw + 0.015), cl, zc1 + 0.3, sd * (hw + 0.015), cl + 0.13, zc1 + 0.3, sd * (hw + 0.015), cl + 0.13, zc0 - 0.3, trim, 0, cl, 0);   // sills
  m.quad(-A[1], cl, A[0] - 0.012, A[1], cl, A[0] - 0.012, A[1], cl + 0.17, A[0] - 0.012, -A[1], cl + 0.17, A[0] - 0.012, trim, 0, 0.5, 0);   // bumpers, a grille, a plate
  m.quad(B[1], cl, B[0] + 0.012, -B[1], cl, B[0] + 0.012, -B[1], cl + 0.15, B[0] + 0.012, B[1], cl + 0.15, B[0] + 0.012, trim, 0, 0.5, 0);
  m.quad(B[1] * 0.5, nose * 0.5, B[0] + 0.014, -B[1] * 0.5, nose * 0.5, B[0] + 0.014, -B[1] * 0.5, nose * 0.76, B[0] + 0.014, B[1] * 0.5, nose * 0.76, B[0] + 0.014, trim, 0, 0.5, 0);
  m.quad(-0.26, tail * 0.42, A[0] - 0.014, 0.26, tail * 0.42, A[0] - 0.014, 0.26, tail * 0.58, A[0] - 0.014, -0.26, tail * 0.58, A[0] - 0.014, 0xd8d4c8, 0, 0.5, 0);
  // the cabin: glass all round under a roof
  const rw = hw * rk, r0 = zc0 + (H - belt) * (o.rake0 == null ? 0.9 : o.rake0), r1 = zc1 - (H - belt) * (o.rake1 == null ? 1.25 : o.rake1), bw = hw * 0.96;
  m.quad(-rw, H, r0, rw, H, r0, rw, H, r1, -rw, H, r1, shadeK(body, 1.05), 0, 0, 0);
  m.quad(-bw, belt, zc1, bw, belt, zc1, rw, H, r1, -rw, H, r1, glass, 0, 0, (zc0 + zc1) / 2);                 // (the screen)
  m.quad(bw, belt, zc0, -bw, belt, zc0, -rw, H, r0, rw, H, r0, glass, 0, 0, (zc0 + zc1) / 2);
  m.quad(bw, belt, zc0, bw, belt, zc1, rw, H, r1, rw, H, r0, shadeK(glass, 1.6), 0, belt, 0); m.quad(-bw, belt, zc1, -bw, belt, zc0, -rw, H, r0, -rw, H, r1, glass, 0, belt, 0);
  if (o.wing) { const y = tail + o.wing; m.box(0, y, z0 + 0.28, W * 0.94, 0.07, 0.4, trim); m.box(hw * 0.7, tail, z0 + 0.3, 0.07, o.wing, 0.24, trim); m.box(-hw * 0.7, tail, z0 + 0.3, 0.07, o.wing, 0.24, trim); }
  if (o.scoop) m.box(0, belt - 0.02, zc1 + L * hood * 0.35, W * 0.3, 0.13, L * hood * 0.4, trim);
  // its lights: lit by themselves
  m.glow = 127;
  for (const sd of [-1, 1]) {
    m.quad(sd * hw * 0.82 - 0.2, nose * 0.52, z1 + 0.01, sd * hw * 0.82 + 0.2, nose * 0.52, z1 + 0.01, sd * hw * 0.82 + 0.2, nose * 0.78, z1 + 0.01, sd * hw * 0.82 - 0.2, nose * 0.78, z1 + 0.01, lights[0], 0, 0.5, 0);
    m.quad(sd * hw * 0.8 - 0.24, tail * 0.6, z0 - 0.01, sd * hw * 0.8 + 0.24, tail * 0.6, z0 - 0.01, sd * hw * 0.8 + 0.24, tail * 0.84, z0 - 0.01, sd * hw * 0.8 - 0.24, tail * 0.84, z0 - 0.01, lights[1], 0, 0.5, 0);
  }
  m.glow = g0;
  // wheels: a dark arch on the body's side, the tyre and its rim
  const base = (o.base || 0.6) * L, zm = (o.shift || 0.02) * L, ww = 0.24;
  for (const sd of [-1, 1]) for (const zz of [zm - base / 2, zm + base / 2]) {
    const ax = sd * (hw + 0.012);
    m.at(0, 0, 0); m.quad(ax, cl, zz - wr * 1.25, ax, cl, zz + wr * 1.25, ax, wr * 2.25, zz + wr * 1.05, ax, wr * 2.25, zz - wr * 1.05, trim, 0, wr, zz);
    m.at(sd * (hw - ww / 2 + 0.03), wr, zz, 0, 1, 1, 1, 0, -sd * Math.PI / 2);
    m.stack([[wr, -ww / 2], [wr, ww / 2]], 8, tyre, null); m.disc(wr, 8, ww / 2, tyre); m.disc(wr * 0.6, 6, ww / 2 + 0.012, rim);
  }
  m.at(0, 0, 0);
  return m;
};

// ---------------------------------------------------------------- a car: how it moves
// Two axles, each with a tyre's grip: what it can hold sideways rises with how far it's slipping, peaks, then falls a
// little (the car slides, and can be held sliding). The engine pulls through gears; the weight goes forward under the
// brakes and back under power; the handbrake takes the back axle's grip. A car is its spec: every number below is one
// a game sets to give a car its own feel.
// spec { mass (1300 kg), len: between the axles (2.6), front: the share of its weight on the front axle (0.52),
//   grip (1.1: sideways, in g), slide (0.82: of that, once it's sliding), peak (0.14: the slip, radians, where grip peaks),
//   power (kW at the wheels, 180), top (m/s it reaches, 62), gears (5), launch (0.95: g it can put down from rest),
//   drive: -1 the back wheels … 0 all four … 1 the front, loose (0.6: at full power the driven axle holds half that much less sideways),
//   brake (1.15 g), hand (0.42: the back axle's grip with the handbrake on), turn (0.6: the front wheels' furthest,
//   radians), turnAt (22: the speed where they turn half as far), quick (7: how fast they follow the stick),
//   assist (0.45: how far they turn into a slide by themselves), calm (1.6: what steadies a spin), drag: worked out
//   from top, nitro (0.45: more pull while it's on), roll (0.012) }
// step(dt, c, w): c { steer -1 left … 1 right, gas 0 … 1, brake 0 … 1, hand: true or false, nitro } and w, the world:
//   { ground(x, z) → the height there, grip(x, z) → 1 on a road, less off it (drag rises as it falls) }.
// Reads: x y z, yaw (0 faces +z; turning left raises it), vx vz, yr, speed (along itself, m/s; negative backwards),
// slip (how far its way differs from where it points, radians), slipR (the back axle's), skid 0 … 1 (tyres past their
// grip: for marks, smoke and sound), gear (0 reverse, 1 …), rev 0 … 1, air (seconds off the ground), pitch, lean,
// wheel (the front wheels' turn), nos (how much is left, 0 … 1), hit (how hard it last touched down).
function Car(spec) {
  const s = this.spec = Object.assign({ mass: 1300, len: 2.6, front: 0.52, grip: 1.1, slide: 0.82, peak: 0.14, power: 180, top: 62, gears: 5, launch: 0.95, drive: -1, loose: 0.6, brake: 1.15,
    hand: 0.42, turn: 0.6, turnAt: 22, quick: 7, assist: 0.45, calm: 1.6, nitro: 0.45, roll: 0.012, wide: 1.6 }, spec || {});
  // the gears: each ends at a share of the top speed; the engine's pull in a gear is its power over that gear's speed
  this.ends = []; for (let g = 1; g <= s.gears; g++) this.ends.push(s.top * 1.04 * Math.pow(g / s.gears, 0.82));
  s.dragK = (s.power * 1000 * Car.pull(s.top / this.ends[s.gears - 1]) / s.top - s.roll * s.mass * 9.81) / (s.top * s.top);   // (so it runs out of pull at `top`)
  this.reset(0, 0, 0, 0);
}
Car.pull = f => f < 0.25 ? 0.72 + f * 0.8 : f < 0.8 ? 0.92 + (f - 0.25) * 0.145 : Math.max(0.2, 1 - (f - 0.8) * (f - 0.8) * 9);   // an engine's pull through its revs (0 … 1 of them)
Car.tyre = (s, slide) => s < 1 ? s * (2 - s) : 1 - (1 - slide) * Math.min(1, (s - 1) * 0.5);   // what a tyre holds, by its slip over the slip at its peak
Car.prototype = {
  reset(x, y, z, yaw) {
    this.x = x; this.y = y; this.z = z; this.yaw = yaw; this.vx = 0; this.vz = 0; this.vy = 0; this.yr = 0; this.speed = 0; this.slip = 0; this.slipR = 0; this.skid = 0;
    this.gear = 1; this.rev = 0; this.shiftT = 0; this.air = 0; this.pitch = 0; this.lean = 0; this.wheel = 0; this.nos = 1; this.hit = 0; this.gy = y; this.ax = 0; this.rv = 0; this.onGrip = 1; this.burn = 0; this.lat = 0;
    return this;
  },
  step(dt, c, w) {
    const s = this.spec, g = 9.81, m = s.mass, L = s.len, a = L * (1 - s.front), b = L * s.front, Iz = m * L * L * 0.32;
    const sub = 2, h = dt / sub; let skid = 0;
    // the ground under its four corners: its height, and which way it leans and tips
    const fx0 = Math.sin(this.yaw), fz0 = Math.cos(this.yaw), hw = s.wide / 2;
    const yf = w.ground(this.x + fx0 * a, this.z + fz0 * a), yb = w.ground(this.x - fx0 * b, this.z - fz0 * b), yl = w.ground(this.x + fz0 * hw, this.z - fx0 * hw), yr = w.ground(this.x - fz0 * hw, this.z + fx0 * hw);
    const gy = (yf + yb + yl + yr) / 4, slope = (yf - yb) / L, mu0 = w.grip ? w.grip(this.x, this.z) : 1;
    // up and down: on the ground it follows it; where the ground falls away faster than a thing falls, it's in the air
    // (a hand's height off it still counts as on it: the ground is flat pieces, and each edge would be a hop)
    const want = (gy - this.y) / dt, fall = this.vy - g * dt;
    if (want < fall - 0.02) { this.vy = fall; this.y += fall * dt; }
    else { if (this.air > 0.12) this.hit = Math.max(0, want - fall); this.vy = U.clamp(want, -30, 30); this.y = gy; }
    const grounded = this.y - gy < 0.07;
    this.air = grounded ? 0 : this.air + dt; if (grounded && this.hit > 0) this.hit = Math.max(0, this.hit - 20 * dt);
    this.onGrip = mu0;
    // the stick to the front wheels: less far the faster it goes, quicker back to straight than out
    const sp = Math.abs(this.speed), far = s.turn / (1 + (sp / s.turnAt) * (sp / s.turnAt)), goal = -U.clamp(c.steer, -1, 1) * far;
    this.wheel += (goal - this.wheel) * (1 - Math.exp(-(Math.abs(goal) < Math.abs(this.wheel) ? s.quick * 1.6 : s.quick) * dt));
    for (let k = 0; k < sub; k++) {
      const fx = Math.sin(this.yaw), fz = Math.cos(this.yaw);
      const u = this.vx * fx + this.vz * fz, v = this.vx * fz - this.vz * fx;   // along itself, and to its left
      const au = Math.abs(u), lowK = U.clamp(au / 5, 0, 1);
      // the engine through its gears (reverse: one short gear), nitro, brakes; the brake held at a stand backs it up
      const gas = U.clamp(c.gas, 0, 1), brk = U.clamp(c.brake, 0, 1), rev = this.gear === 0;
      let pull = 0, stop = 0;
      if (rev) { if (gas > 0.05 && u > -0.5) this.gear = 1; else { pull = -brk * s.launch * m * g * 0.55 * (u > -9 ? 1 : 0); stop = gas * s.brake * m * g; } }
      else {
        if (brk > 0.05 && u < 0.6 && gas < 0.05) { this.gear = 0; }
        else {
          const end = this.ends[this.gear - 1], f = U.clamp(au / end, 0, 1.05);
          if (this.shiftT > 0) this.shiftT -= h;
          else if (f > 0.965 && this.gear < s.gears) { this.gear++; this.shiftT = 0.14; }
          else if (this.gear > 1 && au < this.ends[this.gear - 2] * 0.74) { this.gear--; this.shiftT = 0.08; }
          const nit = c.nitro && this.nos > 0 && gas > 0.2 ? 1 : 0; this.burn = nit; if (nit) this.nos = Math.max(0, this.nos - h / 5.5);
          if (this.shiftT <= 0) pull = gas * Math.min(s.launch * m * g * (s.drive === 0 ? 1.25 : 1), s.power * 1000 * Car.pull(f) / Math.max(end * 0.55, au)) * (1 + nit * s.nitro) * (f > 1.02 ? 0 : 1);
          stop = brk * s.brake * m * g;
          this.rev = this.rev + ((this.shiftT > 0 ? 0.45 : Math.max(0.12, Math.min(1, f) * (0.35 + 0.65 * Math.max(gas, 0.3)))) - this.rev) * (1 - Math.exp(-14 * h));
        }
      }
      if (rev) this.rev += (0.2 + 0.5 * U.clamp(au / 9, 0, 1) - this.rev) * (1 - Math.exp(-10 * h));
      if (!grounded) { pull = 0; stop = 0; }
      const mu = s.grip * mu0 * (1 + au * 0.0016), hand = c.hand && grounded ? 1 : 0;
      let Fx = pull - Math.sign(u) * Math.min(Math.abs(u) / h * m, stop + (hand ? 0.5 * m * g * mu0 : 0));
      Fx -= u * au * s.dragK + Math.sign(u) * Math.min(au / h * m, s.roll * m * g * (1 + (1 - mu0) * 25)) + m * g * slope * (grounded ? 1 : 0);
      const ax = Fx / m; this.ax += (ax - this.ax) * 0.2;
      // each axle's load (the weight shifts with what the car is doing) and what it's asked for along the road
      const shift = U.clamp(this.ax / g * 0.16, -0.14, 0.14), Nf = m * g * (b / L - shift), Nr = m * g * (a / L + shift);
      const dr = s.drive, useF = (Math.abs(pull) * (dr > 0 ? 1 : dr === 0 ? 0.4 : 0) + stop * 0.3) / (mu * Nf + 1), useR = Math.abs(pull) * (dr < 0 ? 1 : dr === 0 ? 0.6 : 0) / (mu * Nr + 1) + stop * 0.25 / (mu * Nr + 1);
      const kf = 1 - Math.min(1, useF * useF) * s.loose * 0.5, kr = (1 - Math.min(1, useR * useR) * s.loose * 0.5) * (hand ? s.hand : 1);
      // the slip of each axle: its way over the ground against where its wheels point; the front ones turn into a slide a little by themselves
      const den = Math.max(au, 4), beta = Math.atan2(v, den), turn = this.wheel + U.clamp(beta * s.assist * lowK, -0.3, 0.3);
      const sf = Math.atan2(v + a * this.yr, den) - turn * (u < -0.5 ? -1 : 1), sr = Math.atan2(v - b * this.yr, den);
      let Ff = 0, Fr = 0;
      if (grounded) {
        Ff = -Math.sign(sf) * Car.tyre(Math.abs(sf) / s.peak, s.slide) * mu * Nf * kf; Fr = -Math.sign(sr) * Car.tyre(Math.abs(sr) / s.peak, s.slide) * mu * Nr * kr;
        const over = Math.max(Math.abs(sr) / s.peak - 1, (Math.abs(sf) / s.peak - 1) * 0.6, hand && au > 6 ? 0.5 : 0); if (over > skid) skid = over;
      }
      const ay = (Ff * Math.cos(turn) + Fr) / m; this.lat = ay;
      // (written in the world's frame, so its turning needs no terms of its own)
      this.vx += (fx * ax + fz * ay) * h; this.vz += (fz * ax - fx * ay) * h;
      this.yr += ((a * Ff * Math.cos(turn) - b * Fr) / Iz - this.yr * s.calm * (grounded ? 1 : 0.2)) * h;
      // slow, a car goes where its wheels point: no slide to speak of, and it turns by its wheels
      if (grounded && au < 5) { const k = 1 - lowK, nu = this.vx * fx + this.vz * fz, nv = (this.vx * fz - this.vz * fx) * Math.exp(-12 * k * h); this.vx = fx * nu + fz * nv; this.vz = fz * nu - fx * nv; this.yr += (nu * Math.tan(this.wheel) / L - this.yr) * k * Math.min(1, 14 * h); }
      this.yaw = U.wrap(this.yaw + this.yr * h); this.x += this.vx * h; this.z += this.vz * h;
      this.slipR = sr;
    }
    const fx = Math.sin(this.yaw), fz = Math.cos(this.yaw), u = this.vx * fx + this.vz * fz, v = this.vx * fz - this.vz * fx;
    this.speed = u; this.slip = Math.abs(u) > 3 ? Math.atan2(v, Math.abs(u)) : 0; this.skid += (U.clamp(skid, 0, 1) * U.clamp(Math.abs(u) / 8 + Math.abs(v) / 4, 0, 1) - this.skid) * (1 - Math.exp(-12 * dt));
    if (!this.burn && this.nos < 1) this.nos = Math.min(1, this.nos + dt * (0.035 + this.skid * 0.14 + (this.air > 0.3 ? 0.2 : 0)));
    // how it sits: nose up on a rise and under power, leaning out of a turn
    this.pitch += (-Math.atan(slope) - U.clamp(this.ax * 0.006, -0.05, 0.05) - (grounded ? 0 : U.clamp(this.vy * 0.012, -0.2, 0.2)) - this.pitch) * (1 - Math.exp(-9 * dt));
    this.lean += (Math.atan((yr - yl) / s.wide) * -1 + U.clamp(this.lat * 0.0052, -0.085, 0.085) - this.lean) * (1 - Math.exp(-8 * dt));
    this.gy = gy;
    return this;
  }
};

window.Low3D = { probe, family, NAMES, bench, plan, rows, line, LADDER, Governor, PRESETS, GL, Mesh, Flat, bake, M4, px, hexRGB, Rig, Skin, Moves, Model, Lamps,
  Roads, Car,
  U, Kit, Path, Pick, Route, Pointer, Popup, Chunks, Land, Trail, Particles, camera, chase, orbit, Follow, viewOf, begin, Input, Menu, Synth, game,
  Palette, Tex, RayMap, Ray, Marks, Screen, planRay, heldRay, helpersFor, wholeSteps, ladderSig, fortyOn, withForty, UI, Pictures, Packs, Letters, GLYPHS, SPECIAL, wholeSize, Confetti, Banners, Speech, Emblem, Stream, Slots, touchPaint, tiltOption, version: 5 };
})();
