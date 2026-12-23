"""Kharrow's heads, made in Blender: a face, four cuts of hair, a beard, a hood, and a helm for each tier of armour. Each
stands on the skeleton's head joint, its colours roles, as the rest of a person is (wyrd_people.py).

    blender -b --factory-startup -P tools/blender/wyrd_heads.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/wyrd_heads.json --into deploy/sofa-box/games/wyrd/index.html

A head is about 0.33 tall and a little larger than life, so a face reads from the play's own distance.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_kit import Model, Vector
from wyrd_people import U, done, part, rings

TAU = 2 * math.pi
# the skull, from the chin up: (y, half width, how far forward, how far back). The hair and the helms are fitted round it
SKULL = [(-0.03, 0.05, 0.115, 0.02), (0.0, 0.088, 0.142, 0.055), (0.05, 0.122, 0.152, 0.1), (0.11, 0.145, 0.153, 0.135), (0.17, 0.155, 0.152, 0.152), (0.23, 0.15, 0.142, 0.15), (0.285, 0.12, 0.108, 0.125), (0.32, 0.068, 0.056, 0.076), (0.332, 0, 0, 0)]


def at(y, a, out=0.0):
    """where the skull is at a height, looking along angle a (0 its left, a quarter turn the face), out beyond it"""
    i = 0
    while i < len(SKULL) - 2 and SKULL[i + 1][0] < y:
        i += 1
    p, q = SKULL[i], SKULL[i + 1]; k = max(0, min(1, (y - p[0]) / (q[0] - p[0]))); w, f, b = (p[j] + (q[j] - p[j]) * k for j in (1, 2, 3))
    s = math.sin(a); return Vector((math.cos(a) * (w + out), y, s * ((f if s > 0 else b) + out)))


def skin(m, rows, n, col, paint=None, frm=0.0, to=TAU, close=True, top=None):
    """a surface wrapped on the skull: rows of (y, out) from the bottom up; frm..to: how much of the way round"""
    G = []; whole = close and to - frm > TAU - 1e-6
    for i, (y, out) in enumerate(rows):
        G.append([m.point(at(y(a) if callable(y) else y, a, out), "j", 1.0 if paint is None else paint(i, k) if callable(paint) else paint[i]) for k, a in ((k, frm + (to - frm) * k / n) for k in range(n if whole else n + 1))])
    for i in range(len(G) - 1):
        for k in range(n):
            q = (k + 1) % n if whole else k + 1; m.quad(G[i][k], G[i][q], G[i + 1][q], G[i + 1][k], col(i, k) if callable(col) else col, (0, 0.14, 0))
    if top is not None:
        t = m.point(top[0], "j", 1.05)
        for k in range(n):
            m.tri(G[-1][k], G[-1][(k + 1) % n if whole else k + 1], t, top[1], (0, 0.1, 0))
    return G


def face():
    """The head itself: a jaw, cheeks, a nose with a bridge, eyes set under brows, a mouth, ears, a neck"""
    m = part(58); R = m.role; n = 14; F = math.pi / 2
    G = [[m.point(at(y, TAU * k / n + F), "j", p) for k in range(n)] for (y, *_), p in zip(SKULL[:-1], (0.98, 1.08, 1.16, 1.2, 1.16, 1.14, 1.12, 1.1))]; top = m.point((0, 0.332, -0.01), "j", 1.05)
    for i in range(len(G) - 1):
        for k in range(n):
            q = (k + 1) % n; m.quad(G[i][k], G[i][q], G[i + 1][q], G[i + 1][k], R["skin"], (0, 0.14, 0))
    for k in range(n):
        m.tri(G[-1][k], G[-1][(k + 1) % n], top, R["skin"], (0, 0.1, 0)); 
    chin = m.point((0, -0.04, 0.045), "j", 0.72)
    for k in range(n):
        m.tri(G[0][k], G[0][(k + 1) % n], chin, R["skindark"], (0, 0.14, 0))
    rings(m, [(-0.09, 0.062, 0.062, 0, -0.012), (-0.03, 0.055, 0.057, 0, -0.005), (0.03, 0.056, 0.058, 0, 0.0)], 8, R["skin"], tip=False, tail=False, paint=[0.8, 0.74, 0.62])
    # the nose: a bridge, a tip, its wings
    nb, nt, nl, nr, nu = (m.point(p, "j", c) for p, c in (((0, 0.178, 0.15), 1.0), ((0, 0.108, 0.186), 1.02), ((-0.026, 0.098, 0.15), 0.9), ((0.026, 0.098, 0.15), 0.9), ((0, 0.092, 0.166), 0.72)))
    m.tri(nb, nl, nt, R["skin"], (0.05, 0.12, 0.1)); m.tri(nb, nr, nt, R["skin"], (-0.05, 0.12, 0.1)); m.tri(nl, nu, nt, R["skindark"], (0, 0.2, 0.1)); m.tri(nr, nu, nt, R["skindark"], (0, 0.2, 0.1))
    for s in (-1, 1):
        on = lambda x, y, out: (lambda a: at(y, a, out))(F - s * math.asin(min(0.99, x / 0.15)))   # a place on the face: how far to this side
        e = [m.point(on(x, y, 0.004), "j", c) for x, y, c in ((0.03, 0.146, 0.85), (0.058, 0.13, 1.0), (0.09, 0.144, 0.9), (0.084, 0.17, 0.7), (0.04, 0.17, 0.7))]; m.tri(e[0], e[1], e[2], R["white"], (0, 0.15, 0)); m.quad(e[0], e[2], e[3], e[4], R["white"], (0, 0.15, 0))
        i = [m.point(on(x, y, 0.0075), "j") for x, y in ((0.047, 0.152), (0.06, 0.134), (0.074, 0.152), (0.06, 0.17))]; m.quad(*i, R["iris"], (0, 0.15, 0))
        i = [m.point(on(x, y, 0.0095), "j") for x, y in ((0.054, 0.152), (0.0605, 0.143), (0.067, 0.152), (0.0605, 0.161))]; m.quad(*i, R["hairdark"], (0, 0.15, 0))
        lid = [m.point(on(x, y, o), "j", c) for x, y, o, c in ((0.026, 0.166, 0.006, 0.8), (0.06, 0.178, 0.012, 0.95), (0.098, 0.164, 0.006, 0.8), (0.062, 0.166, 0.014, 0.7))]; m.tri(lid[0], lid[3], lid[1], R["skindark"], (0, 0.15, 0)); m.tri(lid[3], lid[2], lid[1], R["skindark"], (0, 0.15, 0))
        b = [m.point(on(x, y, o), "j", c) for x, y, o, c in ((0.018, 0.186, 0.012, 0.95), (0.06, 0.2, 0.014, 1.05), (0.108, 0.186, 0.008, 1.0), (0.062, 0.215, 0.008, 1.0), (0.022, 0.204, 0.007, 1.0))]; m.quad(b[0], b[1], b[3], b[4], R["hair"], (0, 0.15, 0)); m.tri(b[1], b[2], b[3], R["hair"], (0, 0.15, 0))
        # an ear
        c = Vector((s * 0.15, 0.14, -0.012)); r = [m.point(c + Vector((s * x, y, z)), "j", 1.05) for x, y, z in ((0.0, 0.045, 0.018), (0.024, 0.052, -0.012), (0.026, 0.01, -0.024), (0.008, -0.036, 0.0), (0.0, -0.03, 0.018))]
        mid = m.point(c + Vector((s * 0.006, 0.006, 0.004)), "j", 0.62)
        for k in range(5):
            m.tri(r[k], r[(k + 1) % 5], mid, R["skin"], c + Vector((-s * 0.02, 0, -0.06))); m.tri(r[k], r[(k + 1) % 5], mid, R["skindark"], c + Vector((s * 0.02, 0, 0.1)))
    lp = lambda x, y, o, c: m.point(at(y, F - math.asin(x / 0.14), o), "j", c)
    a, b, c, d = lp(-0.04, 0.055, 0.003, 0.95), lp(0, 0.063, 0.009, 1.0), lp(0.04, 0.055, 0.003, 0.95), lp(0, 0.046, 0.009, 1.08); m.tri(a, b, d, R["lip"], (0, 0.05, 0)); m.tri(b, c, d, R["lip"], (0, 0.05, 0))
    return done(m)


def locks(m, L, w, col, sides=4):
    """locks of hair: each a path that tapers to a point, broad and flat against the head"""
    for i, (path, k) in enumerate(L):
        P = [Vector(p) for p in path]; n = len(P); o = (P[n // 2] - Vector((0, 0.15, -0.01))).normalized()
        m.tube(P, [(w * k * (0.75 if j == 0 else 1.0 if j < n - 1 else 0), w * k * 0.42) if j < n - 1 else 0 for j in range(n)], sides, col[i % len(col)], "j", up=tuple(o), tail=False, paint=[0.86] + [1.0] * (n - 2) + [1.14])


HAIRLINE = lambda a: 0.245 if math.sin(a) > 0.75 else 0.215 if math.sin(a) > 0.45 else 0.15 if math.sin(a) > 0.05 else 0.09 if math.sin(a) > -0.4 else 0.03   # (how low hair grows, round the head)


def cap(m, R, low=HAIRLINE, puff=0.016, n=16):
    return skin(m, [(low, 0.004), (lambda a: low(a) + 0.03, puff), (lambda a: max(low(a) + 0.06, 0.2), puff + 0.003), (lambda a: max(low(a) + 0.075, 0.26), puff + 0.004), (0.3, puff + 0.006)], n, lambda i, k: R["hairdark"] if i == 0 else R["hair"],
                paint=lambda i, k: [0.7, 0.95, 1.0, 1.05, 1.1][i] * (1.05 if k % 2 else 0.95), top=((0, 0.332 + puff, -0.012), R["hair"]))


def hair0():
    """Cropped: close to the head, brushed forward, a ragged edge over the brow"""
    m = part(52); R = m.role; cap(m, R)
    L = []
    for i in range(7):
        x = -0.09 + 0.03 * i; L.append(([(x * 0.7, 0.325 - abs(x) * 0.5, 0.05), (x * 0.95, 0.29 - abs(x) * 0.35, 0.128 - abs(x) * 0.3), (x * 1.08 + 0.008, 0.235 + 0.012 * (i % 2) - abs(x) * 0.12, 0.158 - abs(x) * 0.42)], 1.0 if i % 2 else 0.85))
    for s in (-1, 1):
        L.append(([(s * 0.13, 0.25, 0.03), (s * 0.166, 0.19, 0.045), (s * 0.158, 0.125, 0.05)], 0.8))
    locks(m, L, 0.03, [R["hair"], R["hairdark"]]); return done(m)


def hair1():
    """Drawn back over the head to be tied behind, a lock loose at each temple (the tail and the braid are apart: tail1, tail2)"""
    m = part(54); R = m.role; cap(m, R, puff=0.014)
    L = [([(x * 0.75, 0.262, 0.112 - abs(x) * 0.2), (x * 1.0, 0.33, 0.04), (x * 0.9, 0.33, -0.06), (x * 0.35, 0.25, -0.16)], 1.0) for x in (-0.12, -0.075, -0.025, 0.025, 0.075, 0.12)]
    L += [([(s * 0.11, 0.255, 0.1), (s * 0.158, 0.19, 0.105), (s * 0.15, 0.1, 0.112), (s * 0.136, 0.03, 0.1)], 0.55) for s in (-1, 1)]; locks(m, L, 0.03, [R["hair"], R["hairdark"], R["hair"]]); return done(m)


def tail1():
    """A tail of hair, from the tie it hangs by (0, 0, 0)"""
    m = part(54); R = m.role
    m.tube([(0, 0.0, 0.035), (0, 0.004, 0.01), (0, 0.0, -0.015)], [0.034, 0.04, 0.034], 7, R["trim"], "j", tip=False, tail=False)
    m.tube([(0, 0.0, 0.005), (0, -0.005, -0.04), (0, -0.08, -0.072), (0, -0.17, -0.066), (0, -0.25, -0.05), (0, -0.31, -0.044)], [0.026, (0.034, 0.042), (0.034, 0.05), (0.03, 0.044), (0.02, 0.028), 0], 7, lambda b, k: R["hairdark"] if k % 3 == 0 else R["hair"], "j", up=(1, 0, 0), tail=False, paint=[0.8, 1, 1.05, 1.0, 1.05, 1.12])
    return done(m)


def tail2():
    """A braid: strands laid over one another left and right, tied near its end"""
    m = part(50); R = m.role; n = 7
    for k in range(n):
        y = -0.012 - 0.038 * k; z = -0.028 - 0.02 * math.sin(k / n * math.pi); w = 0.036 * (1 - 0.055 * k)
        for s in ((-1, 1) if k % 2 else (1, -1)):
            m.tube([(s * w * 0.95, y + 0.022, z + 0.004), (s * w * 0.72, y - 0.012, z - 0.012), (-s * w * 0.12, y - 0.044, z - 0.004)], [(0.012, 0.012), (0.024, 0.02), (0.008, 0.01)], 5, R["hair"] if s > 0 else R["hairdark"], "j", tip=None, tail=None, paint=[0.82, 1.06, 0.8])
    y = -0.012 - 0.038 * n; m.tube([(0, y + 0.012, -0.028), (0, y - 0.014, -0.028)], [0.022, 0.022], 6, R["trim"], "j", up=U, tip=False, tail=False); m.tube([(0, y - 0.005, -0.028), (0, y - 0.03, -0.03), (0, y - 0.075, -0.028)], [0.016, 0.022, 0], 5, R["hair"], "j", up=U, tail=False)
    return done(m)


def hairlow():
    """What shows of any hair under a cap or a helm: the back of it and the sides"""
    m = part(52); R = m.role; F = math.pi / 2
    skin(m, [(lambda a: HAIRLINE(a) - 0.012, 0.014), (lambda a: HAIRLINE(a) + 0.02, 0.026), (0.235, 0.022)], 14, lambda i, k: R["hair"] if (k + i) % 2 else R["hairdark"], frm=F + 0.62, to=F + TAU - 0.62, close=False, paint=[0.95, 1.0, 0.75]); return done(m)


def horns():
    """An imp's: two horns that curl back, long ears"""
    m = part(50); R = m.role
    for s in (-1, 1):
        m.tube([(s * 0.07, 0.29, 0.06), (s * 0.115, 0.38, 0.05), (s * 0.145, 0.46, -0.01), (s * 0.13, 0.5, -0.09)], [0.034, 0.03, 0.02, 0], 6, [R["bonedark"], R["belt"], R["belt"]], "j", tail=False, paint=[0.85, 1, 1.1, 1.2])
        e = [m.point((s * x, y, z), "j", c) for x, y, z, c in ((0.14, 0.17, 0.02, 0.85), (0.22, 0.235, -0.02, 1.0), (0.32, 0.27, -0.06, 1.12), (0.2, 0.15, -0.03, 1.0), (0.145, 0.105, 0.0, 0.85))]; m.plate(e, R["skin"], R["skindark"])
    return done(m)


def hair3():
    """Shaggy: thick tufts every way, a fringe falling over the brow"""
    m = part(50); R = m.role; cap(m, R, puff=0.024); L = []
    for ring, (y0, y1, r1, n, k) in enumerate(((0.315, 0.29, 0.152, 7, 1.7), (0.25, 0.17, 0.196, 9, 1.75), (0.17, 0.05, 0.196, 9, 1.7))):
        for i in range(n):
            a = TAU * (i + 0.5 * (ring % 2)) / n + 0.2; s = math.sin(a)
            if s > 0.55 and ring:
                continue
            if s > 0.3 and ring == 2:
                continue
            p = at(y0, a, 0.0); e = Vector((math.cos(a) * r1, y1 - 0.02 * (i % 2), s * r1 - 0.012)); mid = p.lerp(e, 0.5) + Vector((math.cos(a) * 0.022, 0.014, s * 0.022)); L.append(([p * 0.94, mid, e + Vector((math.cos(a + 0.9) * 0.02, 0, math.sin(a + 0.9) * 0.02))], k))
    for i in range(6):
        x = -0.1 + 0.04 * i; L.append(([(x * 0.5, 0.33, 0.03), (x * 0.95, 0.312 - abs(x) * 0.3, 0.14 - abs(x) * 0.25), (x * 1.15 + 0.014, 0.222 - 0.014 * (i % 2), 0.176 - abs(x) * 0.5)], 1.05))
    locks(m, L, 0.036, [R["hair"], R["hairdark"], R["hair"]]); return done(m)


def beard():
    """Full, combed to a blunt point, moustaches over it"""
    m = part(50); R = m.role; F = math.pi / 2
    G = skin(m, [(lambda a: 0.125 - 0.075 * max(0, math.sin(a)) ** 6, 0.005), (lambda a: 0.075 - 0.045 * max(0, math.sin(a)) ** 4, 0.022), (0.0, 0.03)], 12, lambda i, k: R["hair"], frm=F - 1.45, to=F + 1.45, close=False, paint=lambda i, k: [0.85, 1.0, 1.0][i] * (1.04 if k % 2 else 0.93))
    tip = m.point((0, -0.13, 0.13), "j", 1.12); row = [m.point((G[2] and m.points[G[2][k]].x * 0.72, -0.07 - 0.012 * (k % 2), m.points[G[2][k]].z * 0.9 + 0.012), "j", 1.04 if k % 2 else 0.9) for k in range(13)]
    for k in range(12):
        m.quad(G[2][k], G[2][k + 1], row[k + 1], row[k], R["hair"], (0, 0.02, 0)); m.tri(row[k], row[k + 1], tip, R["hairdark"] if k % 3 == 0 else R["hair"], (0, -0.04, 0.0))
    locks(m, [([(s * 0.006, 0.083, 0.168), (s * 0.045, 0.074, 0.168), (s * 0.082, 0.032, 0.142)], 0.62) for s in (-1, 1)], 0.026, [R["hairdark"]]); return done(m)


# ---------------------------------------------------------------- what's worn on it, a shape for each tier
def helm0():
    """Leather: a cap in four pieces, stitched, flaps over the ears"""
    m = part(48); R = m.role; low = lambda a: 0.235 if math.sin(a) > 0.4 else 0.2 if math.sin(a) > 0 else 0.13
    skin(m, [(low, 0.012), (lambda a: low(a) + 0.006, 0.03), (lambda a: low(a) + 0.034, 0.03), (lambda a: low(a) + 0.036, 0.02), (0.288, 0.03), (0.32, 0.036)], 16, lambda i, k: R["trim"] if i < 3 else R["helm"] if (k // 4) % 2 else R["helmdark"], paint=[0.7, 1.02, 1.06, 0.88, 1.05, 1.06], top=((0, 0.364, -0.012), R["helm"]))
    m.gem((0, 0.364, -0.012), 0.02, R["trim"], "j", tall=0.7)
    for s in (-1, 1):
        p = [m.point((s * x, y, z), "j", c) for x, y, z, c in ((0.166, 0.22, 0.05, 0.9), (0.172, 0.22, -0.05, 0.9), (0.168, 0.08, -0.035, 1.0), (0.15, 0.035, 0.01, 1.1), (0.158, 0.09, 0.05, 1.0))]; m.plate(p, R["helmdark"])
    return done(m)


def helm1():
    """Iron: a round cap, a band with rivets, a bar down over the nose"""
    m = part(46); R = m.role; low = lambda a: 0.218 if math.sin(a) > 0.3 else 0.17
    skin(m, [(low, 0.014), (lambda a: low(a) + 0.004, 0.032), (lambda a: low(a) + 0.042, 0.034), (lambda a: low(a) + 0.044, 0.024), (0.288, 0.036), (0.32, 0.044)], 14, lambda i, k: R["trim"] if i < 3 else R["helm"], paint=[0.7, 1.0, 1.08, 0.85, 1.05, 1.08], top=((0, 0.376, -0.01), R["helm"]))
    for k in range(9):
        a = TAU * k / 9 + 0.35; m.gem(at(low(a) + 0.022, a, 0.036), 0.011, R["metal"], "j")
    m.tube([(0, 0.255, 0.186), (0, 0.18, 0.194), (0, 0.1, 0.206)], [(0.03, 0.01), (0.02, 0.011), (0.026, 0.011)], 4, R["trim"], "j", up=U, tip=None, tail=None)
    return done(m)


def visor(m, R, n=14, cheek=True, peak=0.38, face=0.95):
    """the dome and its neck guard, open at the face; cheek pieces that come forward"""
    low = lambda a: 0.215 if math.sin(a) > 0.55 else 0.19 if math.sin(a) > 0.1 else 0.17; F = math.pi / 2
    skin(m, [(low, 0.014), (lambda a: low(a) + 0.004, 0.034), (lambda a: low(a) + 0.036, 0.036), (lambda a: low(a) + 0.038, 0.027), (0.285, 0.041), (0.32, 0.05)], n, lambda i, k: R["trim"] if i < 3 else R["helm"], paint=[0.7, 1.0, 1.08, 0.85, 1.04, 1.08], top=((0, peak, -0.02), R["helm"]))
    skin(m, [(-0.05, 0.075), (-0.045, 0.082), (0.04, 0.05), (0.18, 0.028)], 10, lambda i, k: R["trim"] if i == 0 else R["helm"], frm=F + 0.35 + face, to=F + TAU - 0.35 - face, close=False, paint=[0.9, 1.1, 0.95, 0.85])
    if cheek:
        for s in (-1, 1):
            p = [m.point((s * x, y, z), "j", c) for x, y, z, c in ((0.18, 0.2, 0.05, 0.9), (0.183, 0.1, -0.015, 0.95), (0.15, -0.02, 0.05, 1.0), (0.1, -0.035, 0.135, 1.1), (0.128, 0.07, 0.142, 1.08), (0.16, 0.18, 0.112, 1.0))]; m.plate(p, R["helm"], R["helmdark"])


def helm2():
    m = part(44); R = m.role; visor(m, R)
    m.tube([(0, 0.21, -0.19), (0, 0.325, -0.14), (0, 0.378, -0.012), (0, 0.33, 0.115), (0, 0.25, 0.186)], [(0.012, 0.014), (0.016, 0.022), (0.016, 0.026), (0.016, 0.022), (0.02, 0.014)], 4, R["trim"], "j", up=(1, 0, 0), tip=None, tail=None, paint=[0.9, 1, 1.1, 1.05, 1]); return done(m)


def helm3():
    """Mithril, or what passes for it: the dome, and a crest of cut plates from brow to nape"""
    m = part(42); R = m.role; visor(m, R)
    for i in range(6):
        a = 0.95 + i * 0.36; c = Vector((0, 0.2 + math.sin(a) * 0.19, 0.02 + math.cos(a) * 0.185 - 0.03)); o = Vector((0, math.sin(a), math.cos(a))); t = Vector((0, math.cos(a), -math.sin(a))); h = 0.08 + 0.055 * math.sin((i + 0.7) / 6 * math.pi)
        for s in (-1, 1):
            p = [m.point(c - t * 0.036, "j", 0.8), m.point(c + t * 0.036 + Vector((s * 0.014, 0, 0)), "j", 0.85), m.point(c + t * 0.05 + o * h * 0.9 + Vector((s * 0.004, 0, 0)), "j", 1.1), m.point(c + t * 0.012 + o * h, "j", 1.14)]; m.quad(*p, R["trim"], (-s * 9, 0.3, 0))
    return done(m)


def helm4():
    """The dome with a pair of wings swept back from the temples, three feathers of metal each"""
    m = part(42); R = m.role; visor(m, R, peak=0.38)
    for s in (-1, 1):
        for i, (dy, dz, L) in enumerate(((0.3, -0.17, 1.0), (0.18, -0.24, 0.98), (0.07, -0.25, 0.82))):
            a = Vector((s * 0.186, 0.235 - 0.035 * i, 0.055 - 0.035 * i)); e = a + Vector((s * (0.07 + 0.02 * i), dy, dz)) * L; w = Vector((0, -0.036, -0.036)); mid = a.lerp(e, 0.5) + Vector((s * 0.026, 0, 0)); p = [m.point(a, "j", 0.85), m.point(mid - w * 0.8, "j", 1.02), m.point(e, "j", 1.15), m.point(mid + w, "j", 0.92)]; m.plate(p, R["trim"], R["helmdark"])
        m.gem((s * 0.192, 0.225, 0.05), 0.024, R["trim"], "j")
    return done(m)


def helm5():
    """Closed: a keel of a face plate, a slit, breaths cut in it, a plume from the crown"""
    m = part(42); R = m.role; F = math.pi / 2
    skin(m, [(-0.05, 0.05), (-0.045, 0.058), (0.03, 0.04), (0.17, 0.036), (0.24, 0.042), (0.245, 0.034), (0.29, 0.043), (0.32, 0.052)], 16, lambda i, k: R["trim"] if i in (0, 4) else R["helm"], paint=[0.75, 1.05, 0.98, 1.0, 1.08, 0.88, 1.04, 1.08], top=((0, 0.382, -0.012), R["helm"]))
    for s in (-1, 1):
        P = [(0, 0.16, 0.236), (s * 0.115, 0.152, 0.176), (s * 0.18, 0.15, 0.06), (s * 0.158, 0.02, 0.05), (s * 0.09, -0.045, 0.158), (0, -0.075, 0.21)]; q = [m.point(p, "j", c) for p, c in zip(P, (1.14, 1.03, 0.9, 0.9, 1.0, 1.0))]; m.quad(q[0], q[1], q[4], q[5], R["helm"], (0, 0.05, 0)); m.quad(q[1], q[2], q[3], q[4], R["helmdark"], (0, 0.05, 0))
        sl = [m.point(p, "j", 0.12) for p in ((0, 0.164, 0.206), (s * 0.125, 0.156, 0.166), (s * 0.128, 0.186, 0.162), (0, 0.194, 0.2))]; m.quad(*sl, R["helmdark"], (0, 0.15, 0))
        b = [m.point(p, "j", c) for p, c in (((0, 0.2, 0.232), 1.1), ((s * 0.13, 0.19, 0.18), 1.05), ((s * 0.19, 0.2, 0.05), 1.0), ((s * 0.186, 0.24, 0.05), 1.0), ((s * 0.125, 0.24, 0.168), 1.05), ((0, 0.25, 0.206), 1.08))]; m.quad(b[0], b[1], b[4], b[5], R["trim"], (0, 0.15, 0)); m.quad(b[1], b[2], b[3], b[4], R["trim"], (0, 0.15, 0))
        for i in range(3):
            x = 0.028 + 0.026 * i; v = [m.point((s * (x + dx), y - 0.1 * x, 0.226 - x * 0.52), "j", 0.2) for dx, y in ((0, 0.03), (0.011, 0.03), (0.011, 0.1), (0, 0.1))]; m.quad(*v, R["helmdark"], (0, 0.05, 0))
    m.tube([(0, 0.365, 0.0), (0, 0.42, -0.03)], [0.03, 0.024], 6, R["trim"], "j", tip=False, tail=False)
    for x, k in ((-0.02, 0.92), (0.02, 0.92), (0, 1.0)):
        m.tube([(x * 0.4, 0.41, -0.02), (x, 0.51 * k + 0.02, -0.1), (x * 1.6, 0.47 * k, -0.24 * k), (x * 2, 0.32 * k, -0.35 * k), (x * 2, 0.16, -0.37 * k)], [0.018, (0.046, 0.036), (0.054, 0.04), (0.04, 0.032), 0], 5, R["trim"], "j", up=(1, 0, 0), tail=False, paint=[0.75, 0.95, 1.05, 1.08, 1.15])
    return done(m)


def hood():
    """A cowl drawn up over the head: deep round the face, a fold at the neck, the point of it fallen back"""
    m = part(56); R = m.role; F = math.pi / 2; N = 12; A = [F + 0.98 + (TAU - 1.96) * k / N for k in range(N + 1)]
    rows = [(-0.12, 0.075), (-0.03, 0.05), (0.08, 0.05), (0.19, 0.054), (0.265, 0.056), (0.315, 0.05)]; G = []
    for i, (y, o) in enumerate(rows):
        G.append([m.point(at(max(0.02, y), a, o * (1 + 0.1 * (k % 2) * (i < 2))) + Vector((0, min(0, y - 0.02), 0.02 if k in (0, N) else 0)), "j", [0.95, 0.82, 0.95, 1.0, 1.04, 1.08][i] * (1.05 if k % 2 else 0.95)) for k, a in enumerate(A)])
    for i in range(5):
        for k in range(N):
            m.quad(G[i][k], G[i][k + 1], G[i + 1][k + 1], G[i + 1][k], R["cloth"], (0, 0.12, -0.01)); m.quad(G[i][k], G[i][k + 1], G[i + 1][k + 1], G[i + 1][k], R["clothdark"], (math.cos((A[k] + A[k + 1]) / 2) * 9, 0.12, math.sin((A[k] + A[k + 1]) / 2) * 9))
    # over the crown, its peak forward at the brow; the point behind
    peak = [m.point(p, "j", c) for p, c in (((0, 0.352, 0.13), 1.12), ((0, 0.4, 0.04), 1.1), ((0, 0.405, -0.07), 1.05))]; E = [G[5][0]] + G[5][1:N] + [G[5][N]]
    for k in range(N):
        t = 0 if k in (0, N - 1) else 1 if k in (1, 2, N - 3, N - 2) else 2; m.tri(E[k], E[k + 1], peak[t], R["cloth"], (0, 0.2, 0))
    for a, b, k in ((0, 1, 1), (1, 2, 3)):
        m.tri(peak[a], peak[b], E[k], R["cloth"], (0, 0.2, 0)); m.tri(peak[a], peak[b], E[N - k], R["cloth"], (0, 0.2, 0))
    m.tube([(0, 0.34, -0.12), (0, 0.33, -0.21), (0, 0.24, -0.27), (0, 0.13, -0.275)], [(0.1, 0.07), (0.072, 0.052), (0.04, 0.03), 0], 7, R["cloth"], "j", tail=False, paint=[0.95, 1, 1.05, 1.1])
    rim = [G[i][0] for i in range(1, 6)] + [peak[0]] + [G[i][N] for i in range(5, 0, -1)]   # (its edge, turned back: lighter)
    for a, b in zip(rim, rim[1:]):
        p, q = m.points[a], m.points[b]; o = lambda v: m.point(v + Vector((v.x * 0.09, 0.012, 0.02)), "j", 1.1); m.quad(a, b, o(q), o(p), R["clothlight"], (0, 0.15, -9))
    return done(m)


MAKE = {"face": face, "hair0": hair0, "hair1": hair1, "hair3": hair3, "tail1": tail1, "tail2": tail2, "hairlow": hairlow, "horns": horns, "beard": beard, "helm0": helm0, "helm1": helm1, "helm2": helm2, "helm3": helm3, "helm4": helm4, "helm5": helm5, "hood": hood}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        MAKE[name]().save(os.path.join(os.path.abspath(out), name + ".json"), ground=False)
