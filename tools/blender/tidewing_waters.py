"""What stands on Tidewing's waters, made in Blender: rocks, stacks, islands, ice, trees, ruins, a lighthouse, a hut, a
boat, the gates and the gulls.

    blender -b --factory-startup -P tools/blender/tidewing_waters.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/tidewing_waters.json --into deploy/sofa-box/games/tidewing/index.html

Colours are roles, by number in the red (ROLES), filled in from each water's own. Rocks and islands are made one across
(radius 1) and one high, and sized as they're set down; the rest are in metres. The water is at y = 0.
"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_kit import Model, Vector

TAU = 2 * math.pi
ROLES = ["rock0", "rock1", "rock2", "top", "grass", "grassdark", "sand", "wet", "trunk", "trunkdark", "leaf", "leafdark", "leaflight", "wall", "walldark", "roof", "roofdark", "lit", "white", "red", "metal", "buoya", "buoyb", "lamp", "banner", "weed", "weeddark"]
LIT = {"lit": 127, "lamp": 127}


def new(crease=30):
    m = Model(crease=crease); m.joint("j", None, (0, 0, 0)); m.role = {r: m.colour(i << 16, LIT.get(r, 0)) for i, r in enumerate(ROLES)}; return m


def done(m):
    m.shape("idle0", {}); return m


# ---------------------------------------------------------------- stone
def crag(m, rnd, levels, sides, cols, cap, at=(0, 0, 0), rough=0.13, lean=(0, 0), cracks=0.16, capup=0.03, dip=0.13):
    """Stone in its beds: levels (how high, how far out, how light), each a ring that keeps the same corners and clefts all
    the way up, so a face runs down it as rock does. cols: a colour a band (or several, by turns). cap: the top's"""
    a0 = rnd.random() * TAU; turn = [rnd.uniform(-0.3, 0.3) for _ in range(sides)]; out = [1 + rnd.uniform(-rough, rough) * 1.4 - (cracks if rnd.random() < 0.28 else 0) for _ in range(sides)]; rings = []
    top = max(l[0] for l in levels) or 1; b0 = rnd.random() * TAU; dx, dz = math.cos(b0) * dip * top, math.sin(b0) * dip * top   # (its beds lie tilted, as they were pushed up)
    for y, r, pt in levels:
        ring = []; t = max(0, y / top)
        for k in range(sides):
            a = a0 + TAU * (k + turn[k]) / sides; q = r * out[k] * (1 + rnd.uniform(-rough, rough) * 0.35)
            ring.append(m.point((at[0] + math.cos(a) * q + lean[0] * t * t, at[1] + y * (1 + rnd.uniform(-0.05, 0.05) * (1 if y > 0.05 else 0)) + (dx * math.cos(a) * q + dz * math.sin(a) * q) / max(0.2, levels[1][1]) * min(1, max(0, t * 3)), at[2] + math.sin(a) * q + lean[1] * t * t), "j", pt * rnd.uniform(0.93, 1.06)))
        rings.append(ring)
    for b in range(len(rings) - 1):
        c = cols[b % len(cols)]; mid = (at[0], at[1] + (levels[b][0] + levels[b + 1][0]) / 2, at[2])
        for k in range(sides):
            q = (k + 1) % sides; cc = c[(k * 5 + b) % len(c)] if isinstance(c, (list, tuple)) else c; m.quad(rings[b][k], rings[b][q], rings[b + 1][q], rings[b + 1][k], cc, mid)
    y = levels[-1][0]; hub = m.point((at[0] + lean[0] + rnd.uniform(-0.1, 0.1) * levels[-1][1], at[1] + y + capup, at[2] + lean[1] + rnd.uniform(-0.1, 0.1) * levels[-1][1]), "j", 1.04)
    for k in range(sides):
        m.tri(rings[-1][k], rings[-1][(k + 1) % sides], hub, cap, (at[0], at[1] + y - 2, at[2]))
    return rings


def rock(seed):
    """A low skerry: a shelf the sea has cut, a broken back above it, a lump or two fallen beside"""
    rnd = random.Random(seed); m = new(26); R = m.role; beds = [[R["wet"]], [R["rock0"], R["rock1"]], [R["rock1"], R["rock1"], R["rock2"]], [R["rock1"], R["rock2"]], [R["rock2"], R["rock1"]]]
    crag(m, rnd, [(-0.5, 1.05, 0.7), (0.06, 1.0, 0.8), (0.2, 0.9, 0.95), (0.24, 0.78, 1), (0.52, 0.7, 1), (0.58, 0.56, 1.02), (0.86, 0.42, 1.03)], 10, beds, R["top"], lean=(rnd.uniform(-0.16, 0.16), rnd.uniform(-0.16, 0.16)))
    for _ in range(2):
        a = rnd.random() * TAU; s = rnd.uniform(0.26, 0.4); crag(m, rnd, [(-0.5, s * 1.1, 0.7), (0.12, s, 0.9), (0.26 + s * 0.4, s * 0.55, 1)], 6, [[R["wet"], R["rock0"]], [R["rock1"], R["rock2"]]], R["rock2"], at=(math.cos(a) * 0.88, 0, math.sin(a) * 0.88))
    return done(m)


def stack(seed):
    """A sea stack: a foot worn thin, a column in beds, a green cap that overhangs"""
    rnd = random.Random(seed); m = new(26); R = m.role; b = [[R["wet"]], [R["rock0"], R["rock1"]], [R["rock1"], R["rock0"]], [R["rock2"], R["rock1"]], [R["rock1"], R["rock1"], R["rock0"]], [R["rock2"], R["rock1"]], [R["rock1"], R["rock2"]], [R["grassdark"], R["rock1"]]]
    ln = (rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3))
    crag(m, rnd, [(-0.2, 1.15, 0.65), (0.03, 1.02, 0.75), (0.09, 0.82, 0.8), (0.27, 0.78, 0.95), (0.3, 0.88, 1), (0.55, 0.8, 1), (0.58, 0.7, 0.96), (0.86, 0.66, 1), (0.94, 0.74, 1.02)], 9, b, R["grass"], lean=ln, cracks=0.22, capup=0.03)
    for k in range(2):
        a = rnd.random() * TAU; s = rnd.uniform(0.3, 0.46); crag(m, rnd, [(-0.2, s * 1.2, 0.65), (0.06, s, 0.85), (rnd.uniform(0.14, 0.3), s * 0.5, 1)], 6, [[R["wet"], R["rock0"]], [R["rock1"], R["rock0"]]], R["rock2"], at=(math.cos(a), 0, math.sin(a)))
    return done(m)


def columns(seed):
    """Basalt: six-sided columns packed like a comb, tallest at the middle, broken off at every height"""
    rnd = random.Random(seed); m = new(20); R = m.role; s = 0.27; spots = [(0, 0)]
    for ring in (1, 2, 3):
        for k in range(6 * ring):
            side, i = divmod(k, ring); a, b = TAU * side / 6, TAU * (side + 1) / 6; spots.append((s * 1.75 * (math.cos(a) * (ring - i) + math.cos(b) * i), s * 1.75 * (math.sin(a) * (ring - i) + math.sin(b) * i)))
    ox, oz = rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12)
    for x, z in spots:
        d = math.hypot(x + ox, z + oz)
        if d > 0.98 or (d > 0.7 and rnd.random() < 0.42):
            continue
        h = max(0.1, (1 - d ** 1.7 * 0.85) * rnd.uniform(0.74, 1.0)); r = s * 1.0; tilt = (rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03)); lo, hi = [], []
        for k in range(6):
            a = TAU * (k + 0.5) / 6; lo.append(m.point((x + math.cos(a) * r, -0.12, z + math.sin(a) * r), "j", 0.7)); hi.append(m.point((x + math.cos(a) * r + tilt[0], h + math.cos(a) * tilt[0] + rnd.uniform(-0.008, 0.008), z + math.sin(a) * r + tilt[1]), "j", 1.0))
        c = [R["rock0"], R["rock1"], R["rock1"], R["rock2"]][rnd.randrange(4)]
        for k in range(6):
            m.quad(lo[k], lo[(k + 1) % 6], hi[(k + 1) % 6], hi[k], c if k % 3 else R["rock1"], (x, h / 2, z))
        for k in range(1, 5):
            m.tri(hi[0], hi[k], hi[k + 1], R["top"] if h > 0.35 else R["rock2"], (x, -1, z))
    return done(m)


def berg(seed):
    """An iceberg: great cut faces, a blue foot, a peak to one side and a shoulder"""
    rnd = random.Random(seed); m = new(8); R = m.role; b = [[R["rock0"]], [R["rock0"], R["rock1"]], [R["rock1"], R["rock2"]], [R["rock2"], R["top"], R["rock1"]], [R["rock2"], R["top"]]]
    crag(m, rnd, [(-0.3, 1.02, 0.75), (0.04, 1.0, 0.85), (0.12, 0.92, 0.95), (0.34, 0.8, 1), (0.7, 0.42, 1.02), (1.0, 0.09, 1.04)], 8, b, R["top"], lean=(rnd.uniform(0.18, 0.34), rnd.uniform(-0.2, 0.2)), rough=0.24, cracks=0.2)
    a = rnd.random() * TAU; crag(m, rnd, [(-0.3, 0.6, 0.75), (0.2, 0.52, 0.95), (0.46, 0.3, 1), (0.56, 0.08, 1.02)], 6, b[1:], R["top"], at=(math.cos(a) * 0.52, 0, math.sin(a) * 0.52), rough=0.24)
    return done(m)


def floe(seed):
    """Drift ice, a metre of it: a broken plate, blue at the edge, a drift of snow along it"""
    rnd = random.Random(seed); m = new(18); R = m.role
    crag(m, rnd, [(-0.9, 0.95, 0.8), (0.16, 1.0, 0.92), (0.4, 0.95, 1)], 10, [[R["rock0"], R["rock1"]], [R["rock2"]]], R["top"], rough=0.17, cracks=0.2, capup=0.05, dip=0.05)
    crag(m, rnd, [(0.38, 0.4, 0.92), (0.62, 0.22, 1.0)], 7, [[R["top"], R["rock2"]]], R["top"], at=(rnd.uniform(-0.3, 0.3), 0, rnd.uniform(-0.3, 0.3)), rough=0.2, capup=0.08)
    return done(m)


# ---------------------------------------------------------------- islands (the sand at 1.04 to 1.12 out, as the game keeps you off them)
def beach(m, rnd, sides=16):
    R = m.role; a0 = rnd.random() * TAU; A = []
    for y, r, pt in ((-0.09, 1.16, 0.8), (0.0, 1.1, 0.9), (0.045, 0.98, 1.02), (0.07, 0.86, 1.0)):
        A.append([m.point((math.cos(a0 + TAU * k / sides) * r * (1 + 0.035 * math.sin(k * 2.3 + seed_(rnd, k)) + 0.02 * math.sin(k * 5.1)), y, math.sin(a0 + TAU * k / sides) * r * (1 + 0.035 * math.sin(k * 2.3) + 0.02 * math.sin(k * 5.1))), "j", pt) for k in range(sides)])
    for b in range(3):
        for k in range(sides):
            q = (k + 1) % sides; m.quad(A[b][k], A[b][q], A[b + 1][q], A[b + 1][k], R["wet"] if b == 0 else R["sand"], (0, -2, 0))


def seed_(rnd, k):
    return 0.0


def hill(m, rnd, levels, sides, cols, rough=0.07, at=(0, 0)):
    """Ground that rolls: each ring its own way out, no corners kept"""
    R = m.role; p1, p2 = rnd.random() * TAU, rnd.random() * TAU; G = []
    for i, (y, r, pt) in enumerate(levels):
        G.append([m.point((at[0] + math.cos(TAU * (k + 0.5 * (i % 2)) / sides) * r * (1 + rough * math.sin(3 * TAU * k / sides + p1) + rough * 0.6 * math.sin(5 * TAU * k / sides + p2 + i)), y * (1 + (0.12 * math.sin(2 * TAU * k / sides + p2) if y > 0.1 else 0)), at[1] + math.sin(TAU * (k + 0.5 * (i % 2)) / sides) * r * (1 + rough * math.sin(3 * TAU * k / sides + p1))), "j", pt * rnd.uniform(0.95, 1.05)) for k in range(sides)])
    for b in range(len(G) - 1):
        for k in range(sides):
            q = (k + 1) % sides; c = cols[min(b, len(cols) - 1)]; c = c[(k * 7 + b * 3) % len(c)] if isinstance(c, (list, tuple)) else c
            if b % 2 == 0: m.tri(G[b][k], G[b][q], G[b + 1][k], c, (at[0], -3, at[1])); m.tri(G[b][q], G[b + 1][q], G[b + 1][k], c, (at[0], -3, at[1]))
            else: m.tri(G[b][k], G[b][q], G[b + 1][q], c, (at[0], -3, at[1])); m.tri(G[b][k], G[b + 1][q], G[b + 1][k], c, (at[0], -3, at[1]))
    hub = m.point((at[0], levels[-1][0] + 0.02, at[1]), "j", 1.04); c = cols[-1]; c = c[0] if isinstance(c, (list, tuple)) else c
    for k in range(sides):
        m.tri(G[-1][k], G[-1][(k + 1) % sides], hub, c, (at[0], -3, at[1]))


def isle(seed):
    """A green island: a beach, a bank of turf, a round back to half its height, a cliff of its own rock on one side"""
    rnd = random.Random(seed); m = new(38); R = m.role; beach(m, rnd)
    hill(m, rnd, [(0.03, 0.93, 0.8), (0.16, 0.86, 0.95), (0.27, 0.74, 1), (0.4, 0.55, 1), (0.48, 0.32, 1.03)], 14, [[R["grassdark"], R["grassdark"], R["grass"]], [R["grass"], R["grassdark"]], R["grass"], [R["grass"], R["grass"], R["top"]], R["grass"]])
    a = rnd.random() * TAU; beds = [[R["wet"], R["rock0"]], [R["rock0"], R["rock1"]], [R["rock1"], R["rock2"]], [R["rock2"], R["rock1"]]]
    crag(m, rnd, [(-0.1, 0.4, 0.7), (0.1, 0.36, 0.85), (0.3, 0.33, 1), (0.34, 0.27, 1), (0.52, 0.24, 1.02)], 8, beds, R["grass"], at=(math.cos(a) * 0.66, 0, math.sin(a) * 0.66))
    for k in range(3):
        b = a + rnd.uniform(0.5, 1.2) * (1 if k % 2 else -1) * (1 + k * 0.4); s = rnd.uniform(0.09, 0.17); crag(m, rnd, [(-0.1, s * 1.1, 0.7), (0.07, s, 0.9), (0.09 + s * 0.7, s * 0.55, 1)], 6, [[R["wet"], R["rock0"]], [R["rock1"], R["rock2"]]], R["rock2"], at=(math.cos(b) * 0.97, 0, math.sin(b) * 0.97))
    return done(m)


def tor(seed):
    """A bare island: a beach round a hill of rock in beds, green where it can hold"""
    rnd = random.Random(seed); m = new(26); R = m.role; beach(m, rnd, 14); beds = [[R["rock0"], R["rock1"]], [R["rock1"], R["rock0"]], [R["grassdark"], R["rock1"], R["grass"]], [R["rock1"], R["rock2"]], [R["rock2"], R["grass"], R["rock1"]], [R["rock2"], R["rock1"]]]
    crag(m, rnd, [(-0.05, 0.96, 0.75), (0.1, 0.9, 0.9), (0.3, 0.84, 1), (0.35, 0.7, 1), (0.6, 0.6, 1), (0.66, 0.46, 1), (0.95, 0.24, 1.03)], 11, beds, R["top"], lean=(rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12)), rough=0.16)
    a = rnd.random() * TAU; crag(m, rnd, [(-0.05, 0.4, 0.75), (0.22, 0.35, 0.95), (0.42, 0.2, 1)], 7, beds, R["grass"], at=(math.cos(a) * 0.7, 0, math.sin(a) * 0.7))
    return done(m)


# ---------------------------------------------------------------- what grows
def palm(seed, tall):
    rnd = random.Random(seed); m = new(50); R = m.role; a = rnd.random() * TAU; bend = rnd.uniform(0.9, 1.7); D = Vector((math.cos(a), 0, math.sin(a)))
    P = [D * (bend * (t ** 1.8)) + Vector((0, -0.3 + (tall + 0.3) * t, 0)) for t in (0, 0.2, 0.45, 0.72, 1)]
    m.tube(P, [0.27, 0.17, 0.145, 0.12, 0.13], 6, lambda b, k: R["trunkdark"] if (b + k) % 3 == 0 else R["trunk"], "j", up=(0, 0, 1), tail=False, paint=[0.7, 0.9, 1, 0.95, 0.75])
    top = P[-1]; n = 9
    for k in range(3):
        b = a + TAU * k / 3; m.gem(top + Vector((math.cos(b) * 0.17, -0.12, math.sin(b) * 0.17)), 0.13, R["trunkdark"], "j")
    for k in range(n):                                  # a frond: a rib that arches over, its leaf folded down either side, cut to a point
        b = TAU * k / n + rnd.uniform(-0.2, 0.2); d = Vector((math.cos(b), 0, math.sin(b))); s = Vector((-d.z, 0, d.x)); L = rnd.uniform(1.9, 2.5); up = rnd.uniform(0.25, 0.85) if k % 3 else rnd.uniform(0.8, 1.1); rib, le, ri = [], [], []
        for t in (0.0, 0.3, 0.62, 1.0):
            c = top + d * (L * t * (1 - 0.12 * t)) + Vector((0, up * math.sin(t * 2.2) - 1.45 * t * t * L / 2.2, 0)); w = 0.36 * math.sin(math.pi * min(1, 0.16 + t * 0.86)) + 0.02
            rib.append(m.point(c, "j", 0.75 + 0.35 * t)); le.append(m.point(c + s * w + Vector((0, -w * 0.62, 0)), "j", 0.7 + 0.3 * t)); ri.append(m.point(c - s * w + Vector((0, -w * 0.62, 0)), "j", 0.7 + 0.3 * t))
        for i in range(3):
            for E, c in ((le, R["leaf"] if k % 2 else R["leaflight"]), (ri, R["leafdark"] if k % 2 else R["leaf"])):
                m.tri(rib[i], rib[i + 1], E[i + 1], c); m.tri(rib[i], E[i + 1], E[i], c); m.tri(rib[i], E[i + 1], rib[i + 1], R["leafdark"]); m.tri(rib[i], E[i], E[i + 1], R["leafdark"])
    return done(m)


def pine(seed, tall):
    """A shore pine, bent by the wind: a crooked trunk, flat pads of needles at its ends"""
    rnd = random.Random(seed); m = new(48); R = m.role; a = rnd.random() * TAU; D = Vector((math.cos(a), 0, math.sin(a)))
    P = [Vector((0, -0.3, 0)), D * 0.12 + Vector((0, tall * 0.3, 0)), D * 0.5 + Vector((0, tall * 0.58, 0)), D * 0.72 + Vector((0, tall * 0.9, 0))]
    m.tube(P, [0.24, 0.17, 0.12, 0.05], 6, lambda b, k: R["trunkdark"] if k % 3 == 0 else R["trunk"], "j", up=(0, 0, 1), tail=False, paint=[0.7, 0.9, 0.9, 0.8])
    pads = [(P[3], 1.0, 0.5), (P[2] + D * 0.95 + Vector((0, 0.24, 0)), 0.82, 0.36), (P[2] - D * 0.9 + Vector((0, 0.42, 0)), 0.76, 0.34), (P[1] + Vector((-D.z, 0, D.x)) * 0.95 + Vector((0, 0.5, 0)), 0.66, 0.3)]
    for i, (c, r, h) in enumerate(pads):
        if i: m.tube([P[2] if i < 3 else P[1], (P[2] if i < 3 else P[1]).lerp(c, 0.55) + Vector((0, 0.04, 0)), c], [0.075, 0.055, 0.03], 4, R["trunkdark"], "j", tail=False)
        n = 9; lo, mid = [], []
        for k in range(n):
            b = TAU * k / n; q = r * (1 + 0.22 * (1 if k % 2 else -1) * rnd.uniform(0.4, 1)); lo.append(m.point(c + Vector((math.cos(b) * q, -h * 0.25 - 0.1 * rnd.random(), math.sin(b) * q)), "j", 0.72)); mid.append(m.point(c + Vector((math.cos(b + 0.2) * q * 0.66, h * 0.4, math.sin(b + 0.2) * q * 0.66)), "j", 0.98))
        hi = m.point(c + Vector((0, h * 0.72, 0)), "j", 1.08); under = m.point(c + Vector((0, -h * 0.05, 0)), "j", 0.5)
        for k in range(n):
            q = (k + 1) % n; m.quad(lo[k], lo[q], mid[q], mid[k], R["leafdark"] if k % 3 == 0 else R["leaf"], c - Vector((0, 0.5, 0))); m.tri(mid[k], mid[q], hi, R["leaflight"] if k % 2 else R["leaf"], c - Vector((0, 1, 0))); m.tri(lo[k], lo[q], under, R["leafdark"], c + Vector((0, 1, 0)))
    return done(m)


def weed(seed):
    rnd = random.Random(seed); m = new(60); R = m.role
    for k in range(7):
        a = rnd.random() * TAU; d = rnd.uniform(0, 0.5); x, z = math.cos(a) * d, math.sin(a) * d; b = rnd.random() * TAU; s = Vector((math.cos(b), 0, math.sin(b))); lean = Vector((-s.z, 0, s.x)) * rnd.uniform(0.2, 0.7); h = rnd.uniform(0.7, 1.5); w = rnd.uniform(0.1, 0.17); q = []
        for t, ww in ((0, 1), (0.5, 0.9), (1, 0)):
            c = Vector((x, -0.4 + (h + 0.4) * t - 0.25 * t * t, z)) + lean * t * t
            q.append([m.point(c + s * w * ww, "j", 0.6 + 0.5 * t)] if ww == 0 else [m.point(c + s * w * ww, "j", 0.6 + 0.5 * t), m.point(c - s * w * ww, "j", 0.6 + 0.5 * t)])
        c = R["weed"] if k % 2 else R["weeddark"]; m.plate([q[0][0], q[0][1], q[1][1], q[1][0]], c); m.plate([q[1][0], q[1][1], q[2][0]], c)
    return done(m)


# ---------------------------------------------------------------- what people built
def block(m, x, y, z, w, h, d, c, top=None, on="j", yaw=0.0, pt=1.0, foot=0.8, taper=1.0):
    P = []; ca, sa = math.cos(yaw), math.sin(yaw)
    for yy, k, p in ((0, 1, foot * pt), (h, taper, pt)):
        for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            a, b = sx * w / 2 * k, sz * d / 2 * k; P.append(m.point((x + a * ca + b * sa, y + yy, z + b * ca - a * sa), on, p))
    o = (x, y + h / 2, z)
    for k in range(4):
        m.quad(P[k], P[(k + 1) % 4], P[4 + (k + 1) % 4], P[4 + k], c, o)
    m.quad(P[4], P[5], P[6], P[7], c if top is None else top, o); m.quad(P[0], P[1], P[2], P[3], c, o)


def lathe(m, x, z, rows, sides, cols, on="j"):
    """turned: (how high, how far out, how light) up an axis"""
    rings = [[m.point((x + math.cos(TAU * k / sides) * r, y, z + math.sin(TAU * k / sides) * r), on, p) for k in range(sides)] if r > 1e-6 else [m.point((x, y, z), on, p)] for y, r, p in rows]
    for b in range(len(rings) - 1):
        A, B = rings[b], rings[b + 1]; c = cols[min(b, len(cols) - 1)]; o = (x, (rows[b][0] + rows[b + 1][0]) / 2, z)
        if rows[b][0] == rows[b + 1][0]: o = (x, rows[b][0] - (5 if rows[b][1] > rows[b + 1][1] else -5), z)
        for k in range(sides):
            q = (k + 1) % sides
            if len(B) == 1: m.tri(A[k], A[q], B[0], c, o)
            elif len(A) == 1: m.tri(A[0], B[k], B[q], c, o)
            else: m.quad(A[k], A[q], B[q], B[k], c, o)


def lighthouse():
    m = new(40); R = m.role; r = lambda y: 1.75 - 0.075 * y; W, D = R["white"], R["red"]
    lathe(m, 0, 0, [(-1.2, 2.5, 0.7), (0.5, 2.4, 0.9), (0.5, 1.95, 0.95), (0.9, 1.9, 1)], 12, [R["rock1"], R["rock2"], R["rock2"]])
    lathe(m, 0, 0, [(0.9, r(0.9), 0.9), (3.4, r(3.4), 1), (5.9, r(5.9), 1), (8.4, r(8.4), 1), (10.2, r(10.2), 0.95)], 12, [W, D, W, D])
    lathe(m, 0, 0, [(10.2, 1.0, 0.8), (10.5, 1.55, 0.9), (10.68, 1.55, 1), (10.68, 0.8, 0.9)], 12, [R["metal"], R["metal"], R["metal"]])
    for k in range(8):
        a = TAU * k / 8; block(m, math.cos(a) * 1.46, 10.68, math.sin(a) * 1.46, 0.06, 0.62, 0.06, R["metal"])
    lathe(m, 0, 0, [(11.22, 1.5, 1), (11.3, 1.5, 1)], 12, [R["metal"]])
    lathe(m, 0, 0, [(10.68, 0.72, 1), (12.1, 0.72, 1)], 8, [R["lit"]])
    for k in range(4):
        a = TAU * (k + 0.5) / 4; block(m, math.cos(a) * 0.74, 10.68, math.sin(a) * 0.74, 0.1, 1.42, 0.1, R["metal"])
    lathe(m, 0, 0, [(12.1, 0.98, 0.8), (12.2, 0.98, 1), (12.75, 0.42, 1), (12.95, 0.12, 1), (13.5, 0, 1)], 12, [R["red"]])
    block(m, 0, 0.85, 1.72, 0.95, 1.7, 0.4, W, R["red"]); block(m, 0, 0.85, 1.9, 0.6, 1.35, 0.12, R["roofdark"])
    for y, a in ((4.4, 0.4), (6.9, 1.9), (4.6, 3.6)):
        d = Vector((math.cos(a), 0, math.sin(a))); block(m, d.x * r(y) * 0.97, y, d.z * r(y) * 0.97, 0.42, 0.62, 0.2, R["lit"], yaw=math.atan2(d.x, d.z))
    return done(m)


def hut():
    """A boathouse on stilts: planked walls, a steep roof with its boards, a lit window, a landing with a rail"""
    m = new(24); R = m.role
    for x in (-1.5, 1.5):
        for z in (-1.3, 0.2, 2.1):
            block(m, x, -2.2, z, 0.2, 2.6, 0.2, R["trunkdark"])
    block(m, 0, 0.32, 0.45, 3.7, 0.16, 4.1, R["walldark"], R["wall"])
    for k in range(6):
        block(m, -1.25 + k * 0.5, 0.48, -0.35, 0.46, 1.7, 2.2, R["wall"] if k % 2 else R["walldark"])
    for s in (1, -1):                                   # the roof: two slopes, laid in three courses, over its gables
        for k in range(3):
            a, b = k / 3, (k + 1) / 3; x0, x1 = s * (1.95 - 1.95 * a + 0.05), s * (1.95 - 1.95 * b); y0, y1 = 1.9 + 1.5 * a + 0.08, 1.9 + 1.5 * b
            P = [m.point((x, y, z), "j", p) for x, y, z, p in ((x0, y0, -1.75, 0.95), (x0, y0, 1.05, 0.95), (x1, y1 + 0.04, 1.05, 1.04), (x1, y1 + 0.04, -1.75, 1.04), (x0, y0 - 0.12, -1.75, 0.7), (x0, y0 - 0.12, 1.05, 0.7))]
            c = R["roof"] if k % 2 else R["roofdark"]; m.quad(P[0], P[1], P[2], P[3], c, (0, 0, 0)); m.quad(P[4], P[5], P[1], P[0], c, (0, 1.5, 0))
    for z, o in ((0.76, -5), (-1.46, 5)):
        a, b, c = m.point((-1.5, 2.15, z), "j"), m.point((1.5, 2.15, z), "j"), m.point((0, 3.3, z), "j"); m.tri(a, b, c, R["wall"], (0, 2.5, z + o))
    block(m, 0.62, 0.48, 0.77, 0.72, 1.35, 0.08, R["roofdark"]); block(m, -0.62, 1.0, 0.77, 0.66, 0.6, 0.08, R["lit"]); block(m, -1.53, 1.05, -0.3, 0.08, 0.55, 0.7, R["lit"]); block(m, 1.53, 1.05, -0.3, 0.08, 0.55, 0.7, R["lit"])
    block(m, 1.02, 2.0, -0.9, 0.34, 1.5, 0.34, R["rock1"], R["rock0"])
    for x in (-1.75, 1.75):
        for z in (1.3, 2.4): block(m, x, 0.48, z, 0.1, 0.75, 0.1, R["walldark"])
        block(m, x, 1.15, 1.85, 0.08, 0.08, 1.25, R["wall"])
    return done(m)


def boat():
    m = new(34); R = m.role; A = []
    for z, w, y in ((1.9, 0.04, 0.72), (1.25, 0.46, 0.56), (0.2, 0.72, 0.48), (-0.9, 0.66, 0.5), (-1.5, 0.5, 0.56)):
        A.append([m.point((-w, y, z), "j"), m.point((-w * 0.7, y - 0.34, z), "j", 0.85), m.point((0, y - 0.52, z), "j", 0.7), m.point((w * 0.7, y - 0.34, z), "j", 0.85), m.point((w, y, z), "j")])
    for b in range(4):
        for k in range(4):
            q = [A[b][k], A[b][k + 1], A[b + 1][k + 1], A[b + 1][k]]; m.quad(*q, R["red"] if k in (0, 3) else R["white"], (0, 0.8, (0.6 - b) * 0.8)); m.quad(*q, R["walldark"], (0, -4, 0))
    m.quad(A[4][0], A[4][1], A[4][3], A[4][4], R["red"], (0, 0.5, 0)); m.tri(A[4][1], A[4][2], A[4][3], R["red"], (0, 0.5, 0))
    for z, w in ((0.7, 1.05), (-0.5, 1.2)): block(m, 0, 0.36, z, w, 0.07, 0.26, R["wall"])
    return done(m)


def ruin(seed):
    """What's left of an arcade: round piers on square feet, an arch still whole, others fallen, a drum or two in the water"""
    rnd = random.Random(seed); m = new(30); R = m.role; s = 0.62; piers = [(-s, -0.34), (s, -0.34), (-s, 0.46), (s, 0.46), (0, 0.94), (0, -0.86)]; hs = [0.7, 0.7, rnd.uniform(0.3, 0.5), rnd.uniform(0.4, 0.66), rnd.uniform(0.14, 0.3), rnd.uniform(0.2, 0.56)]
    crag(m, rnd, [(-0.2, 1.02, 0.7), (0.03, 0.98, 0.85), (0.07, 0.92, 1)], 14, [[R["wet"], R["rock0"]], [R["rock1"]]], R["rock2"], rough=0.07, capup=0.0, dip=0)
    for (x, z), h in zip(piers, hs):
        block(m, x, 0.05, z, 0.32, 0.07, 0.32, R["rock1"], R["rock2"]); lathe(m, x, z, [(0.12, 0.125, 0.85), (0.15, 0.105, 0.95), (h - 0.06, 0.095, 1), (h - 0.05, 0.125, 0.95), (h, 0.135, 1), (h + (0.0 if h == 0.7 else rnd.uniform(0.0, 0.06)), 0, 1.02)], 8, [R["rock1"], R["rock2"], R["rock1"], R["rock2"], R["top"]])
    A = []                                              # the arch: a half ring of dressed stones between two piers, a course of wall above it
    n = 9; cx, cz, y0, r0, r1 = 0, -0.34, 0.7, s - 0.11, s + 0.12
    for k in range(n + 1):
        a = math.pi * k / n; c, sn = math.cos(a), math.sin(a) * 0.46; A.append([m.point((cx + c * r0, y0 + sn * r0, cz - 0.11), "j", 0.8), m.point((cx + c * r1, y0 + sn * r1 + 0.04, cz - 0.11), "j"), m.point((cx + c * r1, y0 + sn * r1 + 0.04, cz + 0.11), "j"), m.point((cx + c * r0, y0 + sn * r0, cz + 0.11), "j", 0.8)])
    for k in range(n):
        a = math.pi * (k + 0.5) / n; o = (cx + math.cos(a) * (r0 + r1) / 2, y0 + math.sin(a) * 0.46 * (r0 + r1) / 2, cz); c = R["rock2"] if k % 2 else R["rock1"]
        for q in range(4): m.quad(A[k][q], A[k][(q + 1) % 4], A[k + 1][(q + 1) % 4], A[k + 1][q], c, o)
    x = s + 0.02; block(m, x, 0.7, -0.34, 0.27, 0.3, 0.27, R["rock1"], R["grass"], taper=0.9); block(m, -x, 0.7, -0.34, 0.27, 0.2, 0.27, R["rock2"], R["top"], taper=0.9)
    for k in range(3):                                  # drums, fallen
        a = rnd.random() * TAU; d = rnd.uniform(0.45, 0.8); c = Vector((math.cos(a) * d, 0.12, math.sin(a) * d)); b = rnd.random() * TAU; e = Vector((math.cos(b), 0, math.sin(b))) * 0.12
        m.tube([c - e, c + e], [0.1, 0.1], 7, R["rock1"], "j", tip=R["rock2"], tail=R["rock2"])
    return done(m)


# ---------------------------------------------------------------- the gates: the box's own colours, seen from far off (made 10.5 to a side)
def pylon(m, d, w, tall):
    R = m.role; x = d * w
    lathe(m, x, 0, [(-0.9, 0.5, 0.7), (-0.35, 1.05, 0.8), (0.32, 1.12, 1), (0.5, 0.98, 1), (0.5, 0.62, 0.9), (1.25, 0.42, 1), (1.45, 0.2, 1)], 10, [R["buoyb"], R["buoya"], R["buoya"], R["buoyb"], R["buoyb"], R["buoya"]])
    P = [(x, 1.3, 0), (x + d * 0.34, 2.9, 0), (x + d * 0.36, 4.6, 0), (x + d * 0.02, 6.2, 0), (x - d * 0.95, tall, 0)]
    m.tube(P, [(0.17, 0.26), (0.15, 0.3), (0.14, 0.27), (0.12, 0.22), (0.05, 0.1)], 6, R["buoyb"], "j", up=(0, 0, 1))
    for z in (0.33, -0.33):                             # a strip of light up each face
        m.tube([(x + d * 0.1, 1.9, z * 0.9), (x + d * 0.35, 3.0, z), (x + d * 0.37, 4.6, z * 0.95), (x + d * 0.1, 5.9, z * 0.8)], [(0.07, 0.035)] * 4, 4, R["lamp"], "j", up=(0, 0, 1))
    m.gem((x - d * 1.0, tall + 0.06, 0), 0.24, R["lamp"], "j")


def gate():
    """Two buoys with a wing of a mast each, and a line of lamps slung between"""
    m = new(36); R = m.role; w = 10.5
    for d in (1, -1): pylon(m, d, w, 7.1)
    n = 8; Y = lambda x: 6.35 + 0.72 * (x / w) ** 2; m.tube([(x, Y(x), 0) for x in [w * 0.92 * (2 * k / n - 1) for k in range(n + 1)]], [0.035] * (n + 1), 3, R["buoyb"], "j", up=(0, 0, 1))
    for k in range(7):
        x = (k - 3) * 2.45; m.gem((x, Y(x) - 0.22, 0), 0.19 if k != 3 else 0.3, R["lamp"], "j", tall=0.8)
    for k in range(6):                                  # pennants
        x = (k - 2.5) * 2.45; y = Y(x) - 0.04; a = [m.point((x - 0.42, y, 0), "j"), m.point((x + 0.42, y, 0), "j"), m.point((x, y - 0.72, 0.08), "j", 1.06)]; m.plate(a, R["banner"] if k % 2 else R["buoya"])
    return done(m)


def startgate():
    """The line: higher, a banner of squares across it, lamps along its top"""
    m = new(36); R = m.role; w = 10.5
    for d in (1, -1):
        pylon(m, d, w, 8.6); m.tube([(d * (w + 0.25), 4.4, 0), (d * (w - 0.2), 7.0, 0), (d * (w - 1.5), 8.4, 0)], [0.2, 0.17, 0.12], 5, R["buoyb"], "j", up=(0, 0, 1))
    n = 14; T = lambda x: 8.7 - 0.5 * (x / w) ** 2; X = [9.4 * (2 * k / n - 1) for k in range(n + 1)]
    for z, o in ((0.09, -5), (-0.09, 5)):
        rows = [[m.point((x, T(x) - h, z), "j", p) for x in X] for h, p in ((0, 1.04), (0.62, 1), (1.24, 0.96))]
        for r in range(2):
            for k in range(n): m.quad(rows[r][k], rows[r][k + 1], rows[r + 1][k + 1], rows[r + 1][k], R["banner"] if (r + k) % 2 else R["buoyb"], (0, 7.5, o))
    m.tube([(x, T(x) + 0.1, 0) for x in X[::2]], [0.13] * 8, 5, R["buoya"], "j", up=(0, 0, 1))
    for k in range(8):
        x = X[k * 2]; m.gem((x, T(x) + 0.32, 0), 0.2, R["lamp"], "j")
    return done(m)


def gull():
    """A gull, its wings stood four ways"""
    m = new(40); R = m.role; m.joint("wL", "j", (0.08, 0, 0.05)); m.joint("tL", "wL", (0.48, 0.02, 0.05)); m.joint("wR", "j", (-0.08, 0, 0.05)); m.joint("tR", "wR", (-0.48, 0.02, 0.05))
    m.tube([(0, 0, 0.46), (0, 0.02, 0.34), (0, 0, 0.1), (0, 0, -0.22), (0, 0.01, -0.46)], [0, (0.06, 0.06), (0.1, 0.1), (0.07, 0.06), (0.09, 0.01)], 5, [R["red"], R["white"], R["white"], R["white"]], "j")
    for d, a, b in ((1, "wL", "tL"), (-1, "wR", "tR")):
        p = [m.point((d * 0.06, 0.03, 0.17), "j"), m.point((d * 0.06, 0.03, -0.1), "j"), m.point((d * 0.48, 0.04, -0.06), a), m.point((d * 0.48, 0.04, 0.17), a), m.point((d * 1.05, 0.03, -0.12), b)]
        m.plate([p[0], p[1], p[2], p[3]], R["metal"], R["white"]); m.plate([p[3], p[2], p[4]], R["buoyb"], R["metal"])
    Z = (0, 0, 1)
    for i, (u, t) in enumerate(((0.55, -0.35), (0.1, -0.1), (-0.4, 0.3), (0.0, 0.5))):
        m.shape("fly%d" % i, {"wL": {"turn": [(Z, u)]}, "tL": {"turn": [(Z, t)]}, "wR": {"turn": [(Z, -u)]}, "tR": {"turn": [(Z, -t)]}})
    return m


MAKE = {"rock1": lambda: rock(3), "rock2": lambda: rock(8), "rock3": lambda: rock(21), "stack1": lambda: stack(5), "stack2": lambda: stack(14), "columns1": lambda: columns(4), "columns2": lambda: columns(9), "berg1": lambda: berg(6), "berg2": lambda: berg(17),
        "floe1": lambda: floe(2), "floe2": lambda: floe(12), "isle1": lambda: isle(7), "isle2": lambda: isle(19), "tor1": lambda: tor(10), "tor2": lambda: tor(23), "palm1": lambda: palm(1, 3.6), "palm2": lambda: palm(6, 4.5), "pine1": lambda: pine(2, 2.9), "pine2": lambda: pine(9, 3.6),
        "weed1": lambda: weed(4), "weed2": lambda: weed(13), "lighthouse": lighthouse, "hut": hut, "boat": boat, "ruin1": lambda: ruin(3), "ruin2": lambda: ruin(15), "gate": gate, "startgate": startgate, "gull": gull}
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; out = a[0] if a else "."; names = a[1:] or list(MAKE)
    for n in names:
        MAKE[n]().save(os.path.join(out, n + ".json"), ground=n not in ("gate", "startgate", "gull"))
