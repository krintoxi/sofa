"""Kharrow's weapons, made in Blender: six of each kind, one a metal (copper, iron, silver, cobalt, starsteel, ashsteel), each a
shape of its own and not the last one in another colour.

    blender -b --factory-startup -P tools/blender/wyrd_arms.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/wyrd_arms.json --into deploy/sofa-box/games/wyrd/index.html

Each stands upright on its grip: the hand closes at the origin, the haft runs along y, and z is the way the knuckles face (a
blade's leading edge, a bow's far side). Colours are roles, filled in by the game (`armCols`), in the order of ROLE.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_kit import Model, Vector

ROLE = ["metal", "metaldark", "metallight", "edge", "trim", "trimdark", "grip", "gripdark", "wood", "wooddark", "lit", "gem", "string", "bone"]
LIT = {"lit": 127, "gem": 70}
UP = (0, 0, 1)
TAU = 2 * math.pi


def arm(crease=40):
    m = Model(crease=crease); m.joint("j", None, (0, 0, 0)); m.role = {r: m.colour(i << 16, LIT.get(r, 0)) for i, r in enumerate(ROLE)}; return m


def done(m):
    m.shape("idle0", {}); return m


def rod(m, rows, col, sides=8, x=0.0, tip=None, tail=None, paint=None):
    """rows: (y, radius) or (y, half x, half z) or (y, half x, half z, z)"""
    P = [(x, r[0], r[3] if len(r) > 3 else 0) for r in rows]; S = [(r[1], r[2] if len(r) > 2 else r[1]) for r in rows]
    return m.tube(P, S, sides, col, "j", up=UP, turn=math.pi / sides, tip=tip, tail=tail, paint=paint)


def grip(m, lo, hi, r=0.0165, turns=6, flat=1.12):
    """a grip bound in cord: it swells at each turn"""
    R = m.role; rows, paint = [], []
    for i in range(turns * 2 + 1):
        rows.append((lo + (hi - lo) * i / (turns * 2), r * (1.0 if i % 2 else 0.86), r * flat * (1.0 if i % 2 else 0.86))); paint.append(1.08 if i % 2 else 0.72)
    rod(m, rows, lambda b, k: R["grip"] if (b // 2) % 2 else R["gripdark"], 8, paint=paint)


def blade(m, rows, core="metaldark", tip=True, x=0.0, back="metal"):
    """rows: (y, front z, back z, half thickness, half the hollow down its middle, where that middle is). The last is its point"""
    R = m.role; rings = []
    for i, r in enumerate(rows):
        y, f, b, t = r[:4]; c = r[4] if len(r) > 4 else 0.0; mid = r[5] if len(r) > 5 else (f + b) / 2
        if tip and i == len(rows) - 1:
            rings.append([m.point((x, y, f), "j", 1.12)]); continue
        bf, bb = mid + (f - mid) * 0.52, mid + (b - mid) * 0.52; cf, cb = min(mid + c, bf - 0.001), max(mid - c, bb + 0.001); d = 0.45 if c else 1.12
        side = [(0, f, 1.14), (t, bf, 0.98), (t * d, cf, 0.8 if c else 1.05), (t * d, cb, 0.8 if c else 1.05), (t, bb, 0.94), (0, b, 1.1)]
        rings.append([m.point((x + s * px, y, pz), "j", p) for s in (1, -1) for px, pz, p in (side if s > 0 else side[::-1][1:-1])])
    n = 10; cols = [R["edge"], R["metal"], R[core], R[back], R["edge"], R["edge"], R[back], R[core], R["metal"], R["edge"]]
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]; mid = (x, (rows[i][0] + rows[i + 1][0]) / 2, (rows[i][1] + rows[i][2]) / 2)
        for k in range(n):
            q = (k + 1) % n
            if len(B) == 1:
                m.tri(A[k], A[q], B[0], cols[k], mid)
            else:
                m.quad(A[k], A[q], B[q], B[k], cols[k], mid)
    for k in range(1, n - 1):
        m.tri(rings[0][0], rings[0][k], rings[0][k + 1], R["metaldark"], (x, rows[1][0], 0))


def head(m, inner, edge, t, col="metal", rim="edge", bevel=0.72):
    """an axe's head, seen from the side: inner and edge are the same number of (z, y) down it, from the haft out to what cuts"""
    R = m.role; L = {s: [] for s in (1, -1)}; E = []
    for (iz, iy), (ez, ey) in zip(inner, edge):
        bz, by = iz + (ez - iz) * bevel, iy + (ey - iy) * bevel; e = m.point((0, ey, ez), "j", 1.15); E.append(e)
        for s in (1, -1):
            L[s].append((m.point((s * t, iy, iz), "j", 0.82), m.point((s * t * 0.62, by, bz), "j", 1.04), m.point((s * t * 0.6, by, bz), "j", 1.0), e))
    n = len(E)
    for s in (1, -1):
        for i in range(n - 1):
            a, b = L[s][i], L[s][i + 1]; far = (-s, 0, 0); mid = m.points[a[0]] * 0.5 + m.points[b[1]] * 0.5; inside = mid + Vector(far)
            m.quad(a[0], a[1], b[1], b[0], R[col], inside); m.quad(a[2], a[3], b[3], b[2], R[rim], inside)
    for i, up in ((0, 1), (n - 1, -1)):                                # its top and its foot
        a, b = L[1][i], L[-1][i]; c = m.points[a[1]] - Vector((0, up, 0)); m.quad(a[0], a[1], b[1], b[0], R["metaldark"], c); m.tri(a[1], a[3], b[1], R["metallight"], c)
    a, b = L[1], L[-1]; z = m.points[a[0][0]].z; way = 1 if edge[0][0] > inner[0][0] else -1
    for i in range(n - 1):
        m.quad(a[i][0], a[i + 1][0], b[i + 1][0], b[i][0], R["metaldark"], (0, (inner[i][1] + inner[i + 1][1]) / 2, z + way))


def horn(m, path, size, col, sides=6, tip=None, paint=None, tail=None):
    return m.tube(path, size, sides, m.role[col] if isinstance(col, str) else col, "j", up=(1, 0, 0), tip=tip, tail=tail, paint=paint)


def guard(m, y, long, drop, r, col="trim", ends=1.0, back=None):
    """arms out along z from the grip's top, dropping (toward the point) or curving back toward the hand"""
    b = long if back is None else back
    horn(m, [(0, y + drop, long), (0, y + drop * 0.42, long * 0.62), (0, y, 0.0), (0, y + drop * 0.42, -b * 0.62), (0, y + drop, -b)],
         [(r * 0.72 * ends, r * 0.9 * ends), (r * 0.82, r * 0.82), (r * 1.5, r * 1.2), (r * 0.82, r * 0.82), (r * 0.72 * ends, r * 0.9 * ends)], col, 6, paint=[1.1, 1.0, 0.92, 1.0, 1.1])


# ---------------------------------------------------------------- blades
def blade0():
    """copper: a short hanger with a belly to it, a bent bar for a guard, a ring at the end of the grip"""
    m = arm(); R = m.role; grip(m, -0.095, 0.07, 0.0165, 5)
    guard(m, 0.078, 0.062, -0.012, 0.0105, "metaldark", back=0.05)
    ring = [(0, -0.128 + math.sin(a) * 0.026, math.cos(a) * 0.026) for a in [TAU * k / 8 + math.pi / 2 for k in range(9)]]; horn(m, ring, [0.0075] * 9, "trim", 5, tip=False, tail=False)
    blade(m, [(0.08, 0.03, -0.022, 0.0085), (0.2, 0.032, -0.024, 0.008), (0.36, 0.042, -0.024, 0.0075), (0.5, 0.05, -0.018, 0.0065), (0.6, 0.043, -0.006, 0.005), (0.69, 0.006, 0, 0)], back="metaldark")
    return done(m)


def blade1():
    """iron: a leaf, narrow over the guard, broad, and long in the point; a crescent guard, a wheel pommel"""
    m = arm(); R = m.role; grip(m, -0.09, 0.07, 0.016, 6)
    guard(m, 0.08, 0.088, 0.03, 0.011, "trim"); rod(m, [(-0.137, 0.008, 0.012), (-0.132, 0.013, 0.026), (-0.112, 0.016, 0.03), (-0.093, 0.013, 0.026), (-0.088, 0.008, 0.012)], R["trim"], 10)
    blade(m, [(0.085, 0.034, -0.034, 0.01, 0.0075), (0.17, 0.027, -0.027, 0.0095, 0.0075), (0.34, 0.036, -0.036, 0.009, 0.0085), (0.52, 0.049, -0.049, 0.008, 0.008), (0.64, 0.041, -0.041, 0.0065, 0.003), (0.75, 0.021, -0.021, 0.005), (0.83, 0, 0, 0)])
    return done(m)


def blade2():
    """silver: a knight's long sword, straight and even, a deep hollow down half of it, a guard with a turned end, a faceted pommel"""
    m = arm(); R = m.role; grip(m, -0.1, 0.066, 0.0158, 7); rod(m, [(0.064, 0.019, 0.022), (0.078, 0.021, 0.026)], R["trimdark"], 8)
    guard(m, 0.088, 0.128, 0.012, 0.0105, "trim", 1.35); m.gem((0, -0.13, 0), 0.026, R["trim"], "j", 1.1); rod(m, [(-0.108, 0.013), (-0.1, 0.018)], R["trimdark"], 8)
    blade(m, [(0.092, 0.04, -0.04, 0.0115, 0.011), (0.14, 0.038, -0.038, 0.011, 0.011), (0.5, 0.034, -0.034, 0.0095, 0.009), (0.6, 0.0325, -0.0325, 0.009, 0.002), (0.82, 0.028, -0.028, 0.007), (0.9, 0.017, -0.017, 0.0055), (0.96, 0, 0, 0)])
    return done(m)


def blade3():
    """cobalt: a war sword that spreads toward its end, two fangs over the guard, wings for a guard with a stone between them"""
    m = arm(); R = m.role; grip(m, -0.105, 0.066, 0.0162, 7)
    for s in (1, -1):
        horn(m, [(0, 0.075, 0.0), (0, 0.086, s * 0.055), (0, 0.075, s * 0.105), (0, 0.108, s * 0.155)], [(0.017, 0.02), (0.0125, 0.017), (0.0095, 0.016), 0.0], "trim", 6, paint=[0.9, 1, 1.06, 1.15])
        horn(m, [(0, 0.09, s * 0.03), (0, 0.15, s * 0.062), (0, 0.212, s * 0.066)], [(0.0085, 0.014), (0.007, 0.012), 0.0], "metallight", 5)
    for s in (1, -1):
        m.gem((s * 0.016, 0.092, 0), 0.0155, R["gem"], "j", 1.35)
    rod(m, [(-0.158, 0.0), (-0.142, 0.017, 0.021), (-0.12, 0.021, 0.026), (-0.103, 0.014, 0.017)], R["trim"], 6)
    blade(m, [(0.09, 0.04, -0.04, 0.0125, 0.012), (0.2, 0.036, -0.036, 0.0115, 0.012), (0.46, 0.043, -0.043, 0.0105, 0.012), (0.7, 0.055, -0.055, 0.0095, 0.01), (0.82, 0.058, -0.058, 0.008, 0.002), (0.92, 0.036, -0.036, 0.006), (1.02, 0, 0, 0)])
    return done(m)


def blade4():
    """starsteel: a blade cut like a stone, stepped at each edge, a line of light down it; a crescent of trim holds it"""
    m = arm(26); R = m.role; grip(m, -0.11, 0.068, 0.0165, 7)
    horn(m, [(0, 0.15, 0.118), (0, 0.098, 0.106), (0, 0.072, 0.055), (0, 0.068, 0.0), (0, 0.072, -0.055), (0, 0.098, -0.106), (0, 0.15, -0.118)], [0.0, (0.0095, 0.015), (0.012, 0.019), (0.02, 0.02), (0.012, 0.019), (0.0095, 0.015), 0.0], "trim", 6, paint=[1.15, 1.08, 1, 0.9, 1, 1.08, 1.15])
    m.gem((0, -0.142, 0), 0.0245, R["gem"], "j", 1.5); rod(m, [(-0.122, 0.021), (-0.106, 0.0165)], R["trim"], 6)
    blade(m, [(0.08, 0.036, -0.036, 0.013, 0.007), (0.19, 0.046, -0.046, 0.0125, 0.007), (0.205, 0.058, -0.05, 0.0125, 0.007), (0.44, 0.05, -0.044, 0.0115, 0.007), (0.455, 0.044, -0.054, 0.0115, 0.007), (0.7, 0.04, -0.046, 0.01, 0.006), (0.715, 0.052, -0.038, 0.01, 0.006), (0.88, 0.037, -0.03, 0.008, 0.002), (1.08, 0, 0, 0)], core="lit")
    return done(m)


def blade5():
    """ashsteel: a great blade parted down the middle, a thread of fire strung in the gap; horns for a guard"""
    m = arm(30); R = m.role; grip(m, -0.15, 0.066, 0.0172, 9)
    for s in (1, -1):
        horn(m, [(0, 0.075, 0.0), (0, 0.09, s * 0.07), (0, 0.075, s * 0.135), (0, 0.022, s * 0.172), (0, -0.02, s * 0.168)], [(0.023, 0.024), (0.0165, 0.022), (0.0135, 0.018), (0.009, 0.013), 0.0], "trim", 6, paint=[0.85, 1, 1.05, 1.1, 1.15])
        f = 1 if s > 0 else 0.92                                       # each half: its outer edge cuts, its inner one stands off the thread
        blade(m, [(0.085, s * 0.06, s * 0.012, 0.0135), (0.24, s * 0.058, s * 0.013, 0.013), (0.27, s * 0.078, s * 0.014, 0.013), (0.6, s * 0.068, s * 0.014, 0.0115), (0.86, s * 0.074, s * 0.013, 0.0095), (1.0 * f, s * 0.052, s * 0.012, 0.0075), (1.2 * f, s * 0.018, 0, 0)])
    rod(m, [(0.08, 0.0055), (0.3, 0.0045), (0.62, 0.005), (0.9, 0.004), (1.04, 0.0)], R["lit"], 5)
    for y in (0.34, 0.6, 0.84):                                        # stitched across, three times
        horn(m, [(0, y - 0.018, 0.024), (0, y, 0.0), (0, y + 0.018, -0.024)], [0.0065, 0.0075, 0.0065], "trim", 5)
    m.gem((0, -0.182, 0), 0.028, R["gem"], "j", 1.35); rod(m, [(-0.165, 0.024), (-0.148, 0.018)], R["trim"], 6)
    return done(m)


# ---------------------------------------------------------------- axes: the hand low on the haft, the head up it
def haft(m, lo, hi, r=0.0165, bands=(), wood="wood", wrap=True):
    R = m.role; n = 6; rows = [(lo + (hi - lo) * i / n, r * (1.12 if i == 0 else 0.92 if i in (2, 3) else 1), r * (1.3 if i == 0 else 1.12)) for i in range(n + 1)]
    rod(m, rows, lambda b, k: R[wood] if k % 3 else R["wooddark"], 8, paint=[1, 0.98, 1.05, 1.02, 0.98, 1, 0.9])
    if wrap:
        grip(m, -0.07, 0.07, r * 1.18, 5)
    for y in bands:
        rod(m, [(y - 0.012, r * 1.14, r * 1.28), (y - 0.009, r * 1.34, r * 1.46), (y + 0.009, r * 1.34, r * 1.46), (y + 0.012, r * 1.14, r * 1.28)], R["trim"], 8)


def axe0():
    """copper: a plain felling head bound on with hide"""
    m = arm(); R = m.role; haft(m, -0.17, 0.66, 0.0165)
    head(m, [(0.01, 0.62), (0.012, 0.585), (0.012, 0.55), (0.01, 0.515)], [(0.15, 0.665), (0.172, 0.6), (0.168, 0.53), (0.14, 0.455)], 0.019)
    rod(m, [(0.5, 0.021, 0.023), (0.51, 0.026, 0.03), (0.625, 0.026, 0.03), (0.635, 0.021, 0.023)], R["gripdark"], 8); return done(m)


def axe1():
    """iron: a bearded axe, its beard hooked down the haft, a hammer at its back"""
    m = arm(); R = m.role; haft(m, -0.19, 0.7, 0.0165, (0.46,))
    head(m, [(0.012, 0.655), (0.014, 0.62), (0.014, 0.585), (0.014, 0.555), (0.05, 0.535)], [(0.165, 0.705), (0.196, 0.63), (0.198, 0.55), (0.186, 0.47), (0.15, 0.4)], 0.02)
    m.tube([(0, 0.605, -0.01), (0, 0.605, -0.055), (0, 0.605, -0.06), (0, 0.605, -0.092)], [(0.018, 0.024), (0.018, 0.022), (0.025, 0.031), (0.025, 0.031)], 6, [R["metal"], R["metaldark"], R["metal"]], "j", turn=math.pi / 6)
    rod(m, [(0.545, 0.022, 0.026), (0.552, 0.026, 0.03), (0.66, 0.026, 0.03), (0.667, 0.022, 0.026)], R["metaldark"], 8); return done(m)


def axe2():
    """silver: a broad crescent on two arms, a spike behind it"""
    m = arm(); R = m.role; haft(m, -0.2, 0.76, 0.0168, (0.44, 0.735)); a = [-1.0, -0.62, -0.2, 0.2, 0.62, 1.0]
    head(m, [(0.02, 0.6 - 0.052 * k) for k in a], [(0.08 + 0.13 * math.cos(k * 1.08), 0.6 - 0.185 * math.sin(k * 1.2)) for k in a], 0.0195)
    horn(m, [(0, 0.6, -0.012), (0, 0.604, -0.07), (0, 0.578, -0.158)], [(0.019, 0.032), (0.0125, 0.021), 0.0], "metal", 6)
    rod(m, [(0.53, 0.022, 0.026), (0.54, 0.027, 0.031), (0.66, 0.027, 0.031), (0.67, 0.022, 0.026)], R["trimdark"], 8)
    for s in (1, -1):
        m.gem((s * 0.022, 0.6, 0.0), 0.0165, R["trim"], "j", 1.2)
    return done(m)


def axe3():
    """cobalt: two heads, the back one smaller, a stone where they meet, a spike over them"""
    m = arm(); R = m.role; haft(m, -0.22, 0.76, 0.0172, (0.42, 0.49)); a = [-1.0, -0.6, -0.2, 0.2, 0.6, 1.0]
    for s, k in ((1, 1.0), (-1, 0.74)):
        head(m, [(s * 0.02, 0.64 - 0.05 * q) for q in a], [(s * (0.06 + 0.16 * k * math.cos(q * 0.95)), 0.64 + 0.012 - 0.2 * k * math.sin(q * 1.15) - 0.016 * abs(q)) for q in a], 0.02)
    rod(m, [(0.56, 0.023, 0.027), (0.575, 0.03, 0.034), (0.705, 0.03, 0.034), (0.72, 0.023, 0.027)], R["trim"], 6)
    horn(m, [(0, 0.72, 0), (0, 0.78, 0), (0, 0.89, 0)], [(0.017, 0.019), (0.013, 0.016), 0.0], "metallight", 4)
    for s in (1, -1):
        m.gem((s * 0.027, 0.64, 0), 0.02, R["gem"], "j", 1.25)
    return done(m)


def axe4():
    """starsteel: a long axe held by its middle: a stepped head cut like a stone, a hook behind it, a spear over them"""
    m = arm(28); R = m.role; haft(m, -0.62, 1.0, 0.0178, (-0.58, 0.34, 0.74))
    head(m, [(0.018, 0.985), (0.02, 0.955), (0.02, 0.92), (0.02, 0.885), (0.02, 0.85)], [(0.12, 1.1), (0.205, 1.0), (0.18, 0.925), (0.215, 0.87), (0.11, 0.735)], 0.021, bevel=0.66)
    horn(m, [(0, 0.93, -0.012), (0, 0.945, -0.085), (0, 0.9, -0.16), (0, 0.83, -0.185)], [(0.019, 0.034), (0.0135, 0.025), (0.009, 0.016), 0.0], "metal", 5)
    blade(m, [(1.02, 0.018, -0.018, 0.012, 0.005), (1.08, 0.034, -0.034, 0.0115, 0.005), (1.18, 0.024, -0.024, 0.009, 0.004), (1.34, 0, 0, 0)], core="lit")
    rod(m, [(0.8, 0.024, 0.027), (0.815, 0.031, 0.034), (1.015, 0.031, 0.034), (1.03, 0.022, 0.026)], R["trim"], 6)
    for s in (1, -1):
        m.gem((s * 0.03, 0.918, 0), 0.0195, R["gem"], "j", 1.6)
    horn(m, [(0, -0.62, 0), (0, -0.7, 0)], [0.02, 0.0], "trim", 6)
    return done(m)


def axe5():
    """ashsteel: a great crescent, parted, with fire strung between its halves; a torn wing at its back"""
    m = arm(32); R = m.role; haft(m, -0.28, 0.82, 0.0185, (0.4, 0.47)); a = [-1.0, -0.62, -0.22]
    for s in (1, -1):
        head(m, [(0.022, 0.67 - s * 0.062 * (0.3 + abs(q)) * 1.0) for q in a][::s], [(0.055 + 0.245 * math.cos(q * 1.12) + 0.01, 0.67 + s * 0.29 * math.sin(abs(q) * 1.1)) for q in a][::s], 0.0215)
    horn(m, [(0, 0.67, 0.02), (0, 0.67, 0.13), (0, 0.67, 0.245)], [(0.0085, 0.013), (0.0065, 0.01), 0.0], "lit", 5)
    for dy, long in ((0.06, 0.2), (0.0, 0.16), (-0.055, 0.11)):
        horn(m, [(0, 0.67 + dy * 0.7, -0.015), (0, 0.675 + dy * 1.3, -long * 0.6), (0, 0.65 + dy * 2.2, -long)], [(0.016, 0.024), (0.01, 0.018), 0.0], "metal", 5)
    rod(m, [(0.54, 0.024, 0.028), (0.56, 0.034, 0.038), (0.78, 0.034, 0.038), (0.8, 0.024, 0.028)], R["trim"], 6); horn(m, [(0, 0.8, 0), (0, 0.86, 0.006), (0, 0.95, 0.03)], [(0.02, 0.022), (0.013, 0.016), 0.0], "trim", 5)
    for s in (1, -1):
        m.gem((s * 0.034, 0.67, 0), 0.0225, R["gem"], "j", 1.4)
    m.gem((0, -0.3, 0), 0.026, R["trim"], "j", 1.3)
    return done(m)


# ---------------------------------------------------------------- bows: the far side is +z, the string behind the hand
def limb(m, s, path, size, col, paint=None, sides=6):
    return m.tube([(0, s * y, z) for y, z in path], size, sides, col, "j", up=(1, 0, 0), turn=math.pi / 6, paint=paint)


def string(m, y, z, back, lit=False):
    m.tube([(0, y, z), (0, 0.0, back), (0, -y, z)], [0.0028 if not lit else 0.0042] * 3, 4, m.role["lit" if lit else "string"], "j", up=(1, 0, 0))


def bow0():
    """copper: a stave of yew, thick at the hand, bound at its ends"""
    m = arm(60); R = m.role; grip(m, -0.055, 0.055, 0.019, 5)
    for s in (1, -1):
        limb(m, s, [(0.03, 0.002), (0.2, -0.004), (0.42, -0.04), (0.6, -0.105), (0.68, -0.15)], [(0.017, 0.02), (0.0165, 0.018), (0.013, 0.0145), (0.0095, 0.0105), (0.006, 0.007)], lambda b, k: R["wood"] if k in (0, 1, 2) else R["wooddark"])
        limb(m, s, [(0.6, -0.105), (0.64, -0.126)], [0.0125, 0.0105], R["metal"])
    string(m, 0.665, -0.143, -0.143); return done(m)


def bow1():
    """iron: its ends turned forward, plates of iron over the hand"""
    m = arm(56); R = m.role; grip(m, -0.055, 0.055, 0.0185, 5)
    for s in (1, -1):
        limb(m, s, [(0.04, 0.004), (0.2, 0.012), (0.4, -0.03), (0.56, -0.115), (0.65, -0.155), (0.72, -0.14)], [(0.017, 0.021), (0.0205, 0.0145), (0.0185, 0.012), (0.0145, 0.0105), (0.0105, 0.01), (0.0045, 0.006)], lambda b, k: R["wood"] if b < 3 else R["metal"])
        limb(m, s, [(0.055, 0.012), (0.075, 0.018), (0.17, 0.022), (0.19, 0.012)], [(0.016, 0.018), (0.0225, 0.0215), (0.0225, 0.0165), (0.018, 0.0135)], R["metal"])
    string(m, 0.655, -0.16, -0.16); return done(m)


def bow2():
    """silver: long thin limbs in a double curve, horn at the hand, silver at the tips and down the back"""
    m = arm(56); R = m.role; grip(m, -0.06, 0.06, 0.0178, 6)
    for s in (1, -1):
        limb(m, s, [(0.05, 0.002), (0.16, 0.03), (0.32, 0.028), (0.5, -0.05), (0.64, -0.145), (0.74, -0.172), (0.81, -0.135)], [(0.0165, 0.02), (0.0195, 0.0145), (0.0185, 0.012), (0.0165, 0.0105), (0.013, 0.0095), (0.0095, 0.009), 0.0], lambda b, k: R["metal"] if b > 3 or k in (4, 5) else R["bone"] if b == 0 else R["wood"])
        limb(m, s, [(0.062, 0.0), (0.066, 0.002), (0.082, 0.006), (0.088, 0.01)], [(0.018, 0.021), (0.0235, 0.0255), (0.0235, 0.0245), (0.019, 0.02)], R["trim"], sides=8)
    string(m, 0.735, -0.18, -0.18); return done(m)


def bow3():
    """cobalt: limbs plated like a wing, each plate over the next, a stone over the hand"""
    m = arm(40); R = m.role; grip(m, -0.06, 0.06, 0.018, 6)
    for s in (1, -1):
        way = [(0.05, 0.004), (0.17, 0.045), (0.34, 0.04), (0.52, -0.045), (0.66, -0.145), (0.76, -0.17), (0.84, -0.125)]
        limb(m, s, way, [(0.017, 0.021), (0.0185, 0.0165), (0.017, 0.0135), (0.0145, 0.0115), (0.0115, 0.0105), (0.009, 0.0085), 0.0], R["metaldark"])
        for i, (y, z, dy, dz) in enumerate(((0.1, 0.034, 0.17, 0.05), (0.24, 0.052, 0.17, 0.012), (0.38, 0.032, 0.17, -0.036), (0.52, -0.034, 0.14, -0.06))):
            limb(m, s, [(y, z - 0.006), (y + dy * 0.45, z + dz * 0.45 + 0.022), (y + dy, z + dz + 0.03)], [(0.014, 0.012), (0.0225 - i * 0.002, 0.0115), 0.0], R["metal"] if i % 2 == 0 else R["metallight"], sides=5, paint=[0.8, 1, 1.15])
        limb(m, s, [(0.06, 0.0), (0.066, 0.004), (0.092, 0.014), (0.1, 0.018)], [(0.018, 0.021), (0.025, 0.027), (0.025, 0.026), (0.019, 0.021)], R["trim"], sides=8)
    m.gem((0, 0, 0.03), 0.0165, R["gem"], "j", 1.5); string(m, 0.755, -0.178, -0.178); return done(m)


def bow4():
    """starsteel: blades for limbs, cut like a stone, light in the seam of each"""
    m = arm(26); R = m.role; grip(m, -0.062, 0.062, 0.018, 6)
    for s in (1, -1):
        way = [(0.055, 0.004), (0.16, 0.06), (0.3, 0.07), (0.48, 0.005), (0.64, -0.11), (0.78, -0.165), (0.9, -0.12)]
        limb(m, s, way, [(0.0175, 0.021), (0.016, 0.031), (0.0145, 0.026), (0.0125, 0.027), (0.0105, 0.018), (0.008, 0.017), 0.0], lambda b, k: R["metallight"] if k in (0, 3) else R["metal"] if b % 2 else R["metaldark"], sides=6)
        limb(m, s, [(y, z + 0.0) for y, z in way[1:5]], [(0.0178, 0.0045), (0.0162, 0.0045), (0.0142, 0.004), (0.0118, 0.003)], R["lit"], sides=4)
        limb(m, s, [(0.066, 0.0), (0.072, 0.006), (0.1, 0.022), (0.11, 0.028)], [(0.019, 0.022), (0.026, 0.03), (0.0255, 0.031), (0.018, 0.024)], R["trim"], sides=6)
    m.gem((0, 0, 0.03), 0.0185, R["gem"], "j", 1.7); string(m, 0.775, -0.172, -0.172, True); return done(m)


def bow5():
    """ashsteel: two great horns, ridged, ember in the cracks, and a string of fire"""
    m = arm(40); R = m.role; grip(m, -0.065, 0.065, 0.019, 6)
    for s in (1, -1):
        n = 11; way = []; size = []
        for i in range(n):
            t = i / (n - 1); y = 0.055 + 0.84 * t - 0.03 * t * t; z = 0.004 + 0.115 * math.sin(t * math.pi * 1.02) - 0.23 * t ** 2.1 + (0.13 * (t - 0.82) * 2.6 if t > 0.82 else 0); way.append((y, z)); k = (1 - t) ** 0.75 * (1.0 if i % 2 else 0.86); size.append((0.0265 * k, 0.029 * k) if i < n - 1 else 0.0)
        limb(m, s, way, size, lambda b, k: R["lit"] if b in (3, 5, 7) and k in (1, 4) else R["metal"] if b % 2 else R["metaldark"], sides=6)
        for i, long in ((2, 0.075), (4, 0.06), (6, 0.045)):
            y, z = way[i]; horn(m, [(0, s * y, z + 0.012), (0, s * (y + 0.028), z + 0.012 + long * 0.55), (0, s * (y + 0.075), z + 0.012 + long)], [(0.0115, 0.015), (0.0075, 0.01), 0.0], "trim", 5)
        limb(m, s, [(0.068, 0.0), (0.075, 0.004), (0.105, 0.016), (0.113, 0.02)], [(0.02, 0.023), (0.029, 0.032), (0.0285, 0.032), (0.021, 0.024)], R["trim"], sides=6)
    m.gem((0, 0, 0.032), 0.02, R["gem"], "j", 1.6); string(m, 0.8, way[9][1] - 0.012, way[9][1] - 0.012, True); return done(m)


# ---------------------------------------------------------------- staves: held by the middle, the head up
def staff0():
    """copper: a branch with its fork left on, a river stone tied into it"""
    m = arm(60); R = m.role
    m.tube([(0.006, -0.86, 0.004), (-0.006, -0.5, -0.006), (0.004, -0.1, 0.0), (0.0, 0.1, 0.0), (-0.008, 0.4, 0.008), (0.006, 0.62, -0.008), (0.0, 0.74, 0.0)], [0.013, 0.0165, 0.018, 0.018, 0.0175, 0.0195, 0.022], 7, lambda b, k: R["wood"] if k % 2 else R["wooddark"], "j", up=UP)
    grip(m, -0.085, 0.085, 0.0205, 6)
    for s, q in ((1, 1.0), (-1, 0.82)):
        m.tube([(0, 0.72, 0), (s * 0.05, 0.8, 0.012), (s * 0.062 * q, 0.9 * (0.97 + 0.03 * q), 0.0), (s * 0.02, 0.98 * q + 0.02, -0.012)], [0.018, 0.015, 0.0115, 0.0], 6, R["wood"], "j", up=UP)
    m.gem((0, 0.835, 0), 0.034, R["gem"], "j", 1.25); rod(m, [(0.68, 0.021), (0.69, 0.0255), (0.735, 0.0265), (0.745, 0.022)], R["gripdark"], 7); return done(m)


def shaft(m, lo, hi, r=0.0165, bands=()):
    R = m.role; rod(m, [(lo, r * 0.8), (lo + 0.06, r), (-0.1, r * 1.06), (0.1, r * 1.06), (hi - 0.05, r), (hi, r * 1.1)], lambda b, k: R["wood"] if k % 2 else R["wooddark"], 8); grip(m, -0.085, 0.085, r * 1.2, 6)
    rod(m, [(lo - 0.05, 0.0), (lo - 0.01, r * 1.05), (lo + 0.05, r * 1.15), (lo + 0.055, r)], R["metal"], 8)
    for y in bands:
        rod(m, [(y - 0.014, r * 1.05), (y - 0.01, r * 1.38), (y + 0.01, r * 1.38), (y + 0.014, r * 1.05)], R["trim"], 8)


def staff1():
    """iron: a shepherd's crook, a lantern of light hung in it"""
    m = arm(56); R = m.role; shaft(m, -0.86, 0.72, 0.0165, (0.3, 0.7))
    P = [(0, 0.72, 0), (0, 0.84, -0.012)] + [(0, 0.905 + math.sin(a) * 0.078, 0.062 - math.cos(a) * 0.078) for a in [0.15 + 0.62 * k for k in range(7)]]
    m.tube(P, [0.0165, 0.0155] + [0.0145, 0.0138, 0.013, 0.012, 0.011, 0.0095, 0.0]  , 6, R["metal"], "j", up=(1, 0, 0)); m.gem((0, 0.89, 0.062), 0.027, R["lit"], "j", 1.35); return done(m)


def staff2():
    """silver: a hoop, a stone held in it by three fine arms"""
    m = arm(52); R = m.role; shaft(m, -0.88, 0.7, 0.0162, (-0.4, 0.34, 0.69)); c, r = 0.86, 0.105
    ring = [(0, c - math.cos(a) * r, math.sin(a) * r) for a in [TAU * k / 14 for k in range(15)]]; m.tube(ring, [(0.013, 0.0095)] * 15, 5, R["metal"], "j", up=(1, 0, 0), tip=False, tail=False)
    for a in (0, TAU / 3, 2 * TAU / 3):
        horn(m, [(0, c - math.cos(a) * r, math.sin(a) * r), (0, c - math.cos(a) * 0.035, math.sin(a) * 0.035)], [0.0075, 0.004], "trim", 5)
        if a:
            horn(m, [(0, c - math.cos(a) * r, math.sin(a) * r), (0, c - math.cos(a) * (r + 0.055), math.sin(a) * (r + 0.055))], [(0.009, 0.012), 0.0], "trim", 5)
    m.gem((0, c, 0), 0.038, R["lit"], "j", 1.25); return done(m)


def staff3():
    """cobalt: a crescent, horns up, a star between them, a banner's ribbon of plate under it"""
    m = arm(44); R = m.role; shaft(m, -0.9, 0.72, 0.017, (-0.45, 0.3, 0.38))
    for s in (1, -1):
        horn(m, [(0, 0.72, 0.0), (0, 0.745, s * 0.07), (0, 0.82, s * 0.128), (0, 0.93, s * 0.125), (0, 1.03, s * 0.07)], [(0.02, 0.024), (0.0155, 0.027), (0.0125, 0.023), (0.0095, 0.015), 0.0], "metal", 6, paint=[0.85, 1, 1.05, 1.1, 1.15])
        horn(m, [(0, 0.69, s * 0.012), (0, 0.66, s * 0.055), (0, 0.585, s * 0.075)], [(0.0125, 0.016), (0.0085, 0.013), 0.0], "trim", 5)
    rod(m, [(0.665, 0.02), (0.68, 0.028), (0.74, 0.028), (0.76, 0.018)], R["trim"], 6); m.gem((0, 0.88, 0), 0.043, R["lit"], "j", 1.55)
    for s in (1, -1):
        m.gem((s * 0.024, 0.71, 0), 0.0135, R["gem"], "j", 1.3)
    return done(m)


def staff4():
    """starsteel: a cluster of long stones growing out of a claw of trim"""
    m = arm(24); R = m.role; shaft(m, -0.92, 0.7, 0.0175, (-0.5, 0.28, 0.36))
    for k, (dx, dz, h, r) in enumerate(((0, 0, 0.4, 0.034), (0.034, 0.018, 0.25, 0.021), (-0.032, 0.026, 0.29, 0.022), (0.006, -0.042, 0.22, 0.02), (-0.02, -0.03, 0.17, 0.016))):
        m.tube([(dx * 0.4, 0.72, dz * 0.4), (dx * 1.35, 0.72 + h * 0.55, dz * 1.35), (dx * 1.75, 0.72 + h, dz * 1.75)], [r * 0.7, r, 0.0], 5, lambda b, q, k=k: R["lit"] if (q + k) % 5 == 0 else R["gem"] if (q + k) % 2 else R["metallight"], "j", up=UP)
    for a in range(4):
        t = TAU * (a + 0.5) / 4; c, z = math.cos(t), math.sin(t); m.tube([(c * 0.012, 0.66, z * 0.012), (c * 0.058, 0.74, z * 0.058), (c * 0.066, 0.82, z * 0.066), (c * 0.042, 0.9, z * 0.042)], [(0.0125, 0.0125), (0.0105, 0.013), (0.008, 0.01), 0.0], 5, R["trim"], "j", up=UP)
    return done(m)


def staff5():
    """ashsteel: a loom's spindle, burning: two horns twined about it and threads of fire drawn between them"""
    m = arm(40); R = m.role; shaft(m, -0.95, 0.66, 0.0185, (-0.55, 0.26, 0.34, 0.42)); n = 10
    for s in (0, math.pi):
        P = []; S = []
        for i in range(n):
            t = i / (n - 1); r = 0.018 + 0.088 * math.sin(min(1, t * 1.15) * math.pi * 0.86) ** 0.9; a = s + t * 2.6; P.append((math.cos(a) * r, 0.64 + 0.46 * t, math.sin(a) * r)); S.append((0.0195 * (1 - t) ** 0.7 + 0.002) if i < n - 1 else 0.0)
        m.tube(P, S, 6, lambda b, k: R["metal"] if b % 2 else R["metaldark"], "j", up=UP)
    rod(m, [(0.62, 0.02), (0.64, 0.03), (0.7, 0.033), (0.73, 0.02)], R["trim"], 6)
    rod(m, [(0.71, 0.007), (0.8, 0.026), (0.87, 0.036), (0.95, 0.022), (1.06, 0.0)], R["lit"], 6)
    for i, y in enumerate((0.78, 0.86, 0.94)):
        t = (y - 0.64) / 0.46; r = 0.018 + 0.088 * math.sin(min(1, t * 1.15) * math.pi * 0.86) ** 0.9; a = t * 2.6; m.tube([(math.cos(a) * r, y, math.sin(a) * r), (0, y + 0.006, 0), (-math.cos(a) * r, y, -math.sin(a) * r)], [0.0035] * 3, 4, R["lit"], "j", up=UP)
    return done(m)


MAKE = {"w" + k + str(i): globals()[k + str(i)] for k in ("blade", "axe", "bow", "staff") for i in range(6)}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        MAKE[name]().save(os.path.join(os.path.abspath(out), name + ".json"), ground=False)
