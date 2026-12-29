"""Kharrow's delver from near to, made in Blender: five faces, eight cuts of hair and four beards, for the character screen and a
strong computer's play. (The plainer head everyone else has is wyrd_heads.py's: these keep to its skull, so every helm fits both.)

    blender -b --factory-startup -P tools/blender/wyrd_faces.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/wyrd_faces.json --into deploy/sofa-box/games/wyrd/index.html

Colours are the roles of wyrd_people.py. A face is one surface wrapped on the skull and pushed in and out where a face is: a brow,
sockets, a nose and its wings, lips, a chin, cheekbones, a jaw. How much of each is what makes one face not another (KIND).
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_kit import Vector
from wyrd_heads import SKULL, at
from wyrd_people import U, done, part, rings

TAU, F = 2 * math.pi, math.pi / 2
#            jaw: how wide low down; brow, nose (long, broad), lips, chin, cheek (bone), hollow, eye: how open, brows: how thick, tilt
KIND = [dict(jaw=1.0, brow=1.0, nose=1.0, broad=1.0, lips=1.0, chin=1.0, bone=1.0, hollow=0.7, eye=1.0, brows=1.0, tilt=0.0, size=1.0),
        dict(jaw=0.88, brow=0.85, nose=1.18, broad=0.82, lips=0.8, chin=1.15, bone=1.6, hollow=1.5, eye=0.86, brows=0.85, tilt=0.35, size=0.97),
        dict(jaw=1.13, brow=1.6, nose=1.02, broad=1.45, lips=1.2, chin=1.3, bone=0.8, hollow=0.2, eye=0.84, brows=1.35, tilt=-0.1, size=0.96),
        dict(jaw=0.95, brow=0.35, nose=0.78, broad=0.95, lips=1.35, chin=0.65, bone=0.9, hollow=-0.35, eye=1.18, brows=0.72, tilt=0.15, size=1.1),
        dict(jaw=1.03, brow=1.35, nose=1.12, broad=1.18, lips=0.72, chin=1.1, bone=1.35, hollow=1.9, eye=0.72, brows=1.15, tilt=-0.3, size=0.95)]
G = lambda v, m, s: math.exp(-((v - m) / s) ** 2)
EX, EY, ER = 0.0565, 0.1525, 0.0255                                    # an eye: how far to the side, how high, how round


def push(K, x, y):
    """how far forward the face comes at x, y, past the plain skull"""
    ax = abs(x); d = 0.0
    d += 0.0088 * K["brow"] * G(y, 0.1935 + 0.05 * (ax - 0.05) * K["tilt"], 0.0145) * (1 - 0.35 * G(ax, 0, 0.016)) * (1 if ax < 0.085 else max(0, 1 - (ax - 0.085) / 0.04))
    d -= 0.0185 * G(ax, EX, 0.0335) * G(y, EY, 0.025)
    if 0.074 < y < 0.205:                                              # the nose: from between the brows, straight down, its tip a little up
        tip = 0.1055; h = (0.0095 + (y - 0.2) / (tip - 0.2) * 0.0305 * K["nose"]) if y > tip else (0.04 * K["nose"]) * max(0, 1 - ((tip - y) / 0.0235) ** 2); h *= min(1, (0.205 - y) / 0.018)
        w = 0.0115 + 0.0105 * K["broad"] * max(0, min(1, (0.165 - y) / 0.055)); d += h * math.exp(-(x / w) ** 2 * 1.05)
        d += 0.0125 * K["broad"] * G(ax, 0.0215 * (0.6 + 0.4 * K["broad"]), 0.0095) * G(y, 0.0985, 0.0105)
    m = max(0, 1 - (ax / 0.05) ** 2); L = K["lips"]
    d += 0.0085 * (0.5 + 0.5 * L) * G(y, 0.0655 + 0.002 * G(ax, 0.012, 0.01), 0.0075) * m + 0.0105 * (0.45 + 0.55 * L) * G(y, 0.0465, 0.0085) * m * (0.8 + 0.2 * m)
    d -= 0.0058 * G(y, 0.0565 + 0.0025 * (ax / 0.045) ** 2, 0.0038) * (1 if ax < 0.047 else 0); d -= 0.0045 * G(ax, 0.05, 0.009) * G(y, 0.0575, 0.012); d -= 0.0055 * G(y, 0.0315, 0.0078) * G(ax, 0, 0.034)
    d += 0.0125 * K["chin"] * G(y, 0.007, 0.0185) * G(ax, 0, 0.033)
    d += 0.0078 * K["bone"] * G(ax, 0.092, 0.027) * G(y, 0.1195, 0.0215); d -= 0.0078 * K["hollow"] * G(ax, 0.082, 0.026) * G(y, 0.0665, 0.0265); d -= 0.003 * G(ax, 0.043 + (0.1 - y) * 0.35, 0.008) * (1 if 0.06 < y < 0.105 else 0)
    return d


def place(K, y, a, out=0.0):
    """a place on this face: the skull there, its jaw as broad as the face's is, pushed out"""
    p = at(y, a, out); low = max(0.0, min(1.0, (0.125 - y) / 0.09)); p.x *= 1 + (K["jaw"] * 1.13 - 1) * low - 0.035 * G(y, 0.23, 0.05)
    if math.sin(a) > 0:
        p.z += push(K, p.x, y) * min(1, math.sin(a) * 1.5)
    return p


def front(K, x, y, out=0.0):
    """the same, asked for by how far to the side"""
    lo, hi = 0.0, F
    for _ in range(18):
        a = (lo + hi) / 2
        if place(K, y, a).x > abs(x):
            lo = a
        else:
            hi = a
    p = place(K, y, (lo + hi) / 2, out); return Vector((math.copysign(p.x, x) if x else 0.0, p.y, p.z))


def face(kind):
    K = KIND[kind]; m = part(80); R = m.role
    C = [0, 0.055, 0.11, 0.165, 0.225, 0.29, 0.355, 0.42, 0.49, 0.57, 0.66, 0.78, 0.95, 1.2, 1.55, 2.0, 2.55]; cols = [-c for c in C[:0:-1]] + C + [math.pi]
    Y = [-0.028, -0.012, 0.004, 0.019, 0.031, 0.04, 0.0475, 0.0545, 0.0585, 0.065, 0.072, 0.0815, 0.09, 0.0975, 0.1065, 0.118, 0.131, 0.143, 0.154, 0.166, 0.178, 0.189, 0.2, 0.216, 0.245, 0.285, 0.318]
    paint = lambda p, y: (1.1 + 0.05 * G(abs(p.x), 0.09, 0.03) * G(y, 0.115, 0.02) - 0.16 * G(abs(p.x), EX, 0.03) * G(y, EY + 0.012, 0.016) - 0.1 * G(y, 0.0325, 0.006) * G(p.x, 0, 0.03) - 0.05 * (1 if y < 0.02 else 0)) if p.z > 0 else 1.0
    g = [[m.point(p, "j", paint(p, y)) for p in (place(K, y, F - c) for c in cols)] for y in Y]; n = len(cols)
    for i in range(len(Y) - 1):
        for k in range(n):
            q = (k + 1) % n; m.quad(g[i][k], g[i][q], g[i + 1][q], g[i + 1][k], R["skin"], (0, max(0.03, min(0.25, Y[i])), -0.02))
    top = m.point((0, 0.332, -0.01), "j", 1.0); low = m.point((0, -0.04, 0.04), "j", 0.72)
    for k in range(n):
        q = (k + 1) % n; m.tri(g[-1][k], g[-1][q], top, R["skin"], (0, 0.1, 0)); m.tri(g[0][k], g[0][q], low, R["skindark"], (0, 0.14, 0))
    rings(m, [(-0.09, 0.064, 0.064, 0, -0.012), (-0.03, 0.056, 0.058, 0, -0.005), (0.03, 0.057, 0.059, 0, 0.0)], 12, R["skin"], tip=False, tail=False, paint=[0.95, 0.88, 0.75])
    lips(m, K)
    for s in (-1, 1):                                                  # the nostrils, a shadow each
        c = front(K, s * 0.0125 * (0.6 + 0.4 * K["broad"]), 0.0905, 0.0012); q = [m.point(c + Vector((s * dx, dy, dz)), "j", 0.5) for dx, dy, dz in ((-0.0055, 0.0, 0.003), (0.0055, 0.0015, -0.0005), (0.0025, 0.0045, 0.0015))]; m.tri(*q, R["skindark"], (0, 0.14, 0.05))
        eye(m, K, s); ear(m, s)
    if kind == 4:                                                      # an old cut, from over the brow down across the cheek
        P = [(0.044, 0.222), (0.053, 0.2), (0.0585, 0.182), (0.069, 0.126), (0.0735, 0.108), (0.0765, 0.088)]
        for a, b in ((P[0], P[1]), (P[1], P[2]), (P[3], P[4]), (P[4], P[5])):
            w = 0.0024; v = [m.point(front(K, x + dx, y, 0.0016), "j", 1.25) for (x, y), dx in ((a, -w), (a, w), (b, w), (b, -w))]; m.quad(*v, R["skin"], (0, 0.14, 0))
    return done(m)


def lips(m, K):
    """laid over the mouth: an upper lip with its bow, a fuller lower one, a dark line where they meet"""
    R = m.role; X = [-0.0435, -0.034, -0.0225, -0.0115, 0.0, 0.0115, 0.0225, 0.034, 0.0435]; L = 0.55 + 0.45 * K["lips"]
    bow = [0.0, 0.0052, 0.0098, 0.0122, 0.0102, 0.0122, 0.0098, 0.0052, 0.0]; low = [0.0, 0.0068, 0.0112, 0.0135, 0.0142, 0.0135, 0.0112, 0.0068, 0.0]; mid = lambda x: 0.0565 + 1.35 * x * x
    row = lambda f, o, p: [m.point(front(K, x, f(i, x), o * (0.35 if i in (0, 8) else 1)), "j", p) for i, x in enumerate(X)]
    top, up, line, line2, dn, bot = row(lambda i, x: mid(x) + bow[i] * L, 0.0006, 0.98), row(lambda i, x: mid(x) + bow[i] * L * 0.5, 0.0022, 1.0), row(lambda i, x: mid(x) + 0.0007, 0.0012, 0.62), row(lambda i, x: mid(x) - 0.0007, 0.0012, 0.62), row(lambda i, x: mid(x) - low[i] * L * 0.45, 0.003, 1.14), row(lambda i, x: mid(x) - low[i] * L, 0.0006, 0.95)
    for a, b, c in ((top, up, "lip"), (up, line, "lip"), (line, line2, "skindark"), (line2, dn, "lip"), (dn, bot, "lip")):
        for k in range(8):
            m.quad(a[k], a[k + 1], b[k + 1], b[k], R[c], (0, 0.055, 0))


def eye(m, K, s):
    """an eye that is round, its iris a dish set in it, lids over it that shut to a line of lashes, and a brow"""
    R = m.role; r = ER * K["size"]; z = front(K, EX, EY).z; c = Vector((s * EX, EY, z - r * 0.5)); look = 0.05 * s                      # (set a little apart, as eyes are)
    ball = lambda az, el, k=1.0: c + Vector((math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el))) * (r * k)
    AZ = [-1.25, -0.8, -0.4, 0.0, 0.4, 0.8, 1.25]; EL = [-0.75, -0.38, 0.0, 0.38, 0.75]
    g = [[m.point(ball(a, e), "j", 1.12 - 0.1 * abs(a) - (0.22 if e > 0.3 else 0)) for a in AZ] for e in EL]
    for i in range(4):
        for k in range(6):
            m.quad(g[i][k], g[i][k + 1], g[i + 1][k + 1], g[i + 1][k], R["white"], c)
    disc = lambda rad, k, n, col, p, dx=0.0, dy=0.0: [m.tri(mid, w[i], w[(i + 1) % n], col, c) for mid, w in [(m.point(ball(look + dx, dy, k + 0.004), "j", p[0]), [m.point(ball(look + dx + math.cos(TAU * j / n) * rad, dy + math.sin(TAU * j / n) * rad, k), "j", p[1] if math.sin(TAU * j / n) < 0.3 else p[1] * 0.72) for j in range(n)])] for i in range(n)]
    disc(0.43, 1.02, 10, R["iris"], (1.0, 1.05)); disc(0.2, 1.045, 8, R["hairdark"], (0.25, 0.25)); disc(0.085, 1.07, 5, R["white"], (1.25, 1.25), 0.15, 0.17)
    o = K["eye"]; t = K["tilt"] * 0.16
    up = lambda a: (0.36 * o + 0.1) * (1 - 0.42 * (a / 1.2) ** 2) + t * s * a; dn = lambda a: -(0.3 * o + 0.08) * (1 - 0.5 * (a / 1.2) ** 2) + t * s * a
    for edge, far, side in ((up, 1.35, 1), (dn, -1.2, -1)):
        A = [-1.3, -0.95, -0.6, -0.25, 0.1, 0.45, 0.85, 1.3]; row = []
        for f, k, p in ((0.0, 1.075, 0.95 if side > 0 else 1.08), (0.28, 1.16, 1.12), (0.62, 1.14, 1.0), (1.0, 1.02, 0.9)):
            row.append([m.point(ball(a, edge(a) + (far - edge(a)) * f, k), "j", p) for a in A])
        for i in range(3):
            for k in range(7):
                m.quad(row[i][k], row[i][k + 1], row[i + 1][k + 1], row[i + 1][k], R["skin"], c)
        inner = [m.point(ball(a, edge(a) - side * 0.02, 1.0), "j", 0.5) for a in A]
        for k in range(7):
            m.quad(inner[k], inner[k + 1], row[0][k + 1], row[0][k], R["hairdark"] if side > 0 else R["skindark"], c + Vector((0, side * r * 0.9, 0)))
        if side > 0:                                                   # lashes: a dark line that runs out past the corner
            for k in range(7):
                a, b = A[k], A[k + 1]; w0, w1 = 0.07 + 0.05 * max(0, s * a), 0.07 + 0.05 * max(0, s * b); q = [m.point(ball(x, edge(x) + dy, 1.092), "j", 0.6) for x, dy in ((a, -0.03), (b, -0.03), (b, w1), (a, w0))]; m.quad(*q, R["hairdark"], c)
    B = [(0.02, 0.1905, 0.0075), (0.04, 0.199, 0.0088), (0.062, 0.2045, 0.0082), (0.085, 0.203, 0.0062), (0.107, 0.1935, 0.0025)]; h = K["brows"]; lo, hi, md = [], [], []
    for x, y, w in B:
        y += (x - 0.05) * K["tilt"] * 0.16; lo.append(m.point(front(K, s * x, y - w * h * 0.62, 0.0014), "j", 0.9)); md.append(m.point(front(K, s * x, y, 0.0062), "j", 1.05)); hi.append(m.point(front(K, s * x, y + w * h * 0.62, 0.0014), "j", 1.0))
    for k in range(4):
        m.quad(lo[k], lo[k + 1], md[k + 1], md[k], R["hair"], (0, 0.15, 0)); m.quad(md[k], md[k + 1], hi[k + 1], hi[k], R["hairdark"], (0, 0.15, 0))
    m.tri(lo[0], md[0], hi[0], R["hairdark"], (s * 0.1, 0.19, 0.1))


def ear(m, s):
    R = m.role; c = Vector((s * 0.148, 0.137, -0.012)); P = [(0.0, -0.006, 0.02), (0.008, 0.022, 0.021), (0.018, 0.043, 0.006), (0.024, 0.043, -0.016), (0.024, 0.018, -0.03), (0.017, -0.012, -0.023), (0.007, -0.034, -0.004), (0.0, -0.026, 0.012)]
    V = [c + Vector((s * x * 0.92, y * 0.84, z * 0.86)) for x, y, z in P]; m.tube(V + [V[0]], [0.0054, 0.0054, 0.0058, 0.0062, 0.006, 0.0058, 0.0074, 0.0058, 0.0054], 5, R["skin"], "j", up=(s, 0, 0), tip=False, tail=False, paint=[1.0, 1.05, 1.1, 1.1, 1.05, 1.0, 1.05, 1.0, 1.0])
    mid = m.point(c + Vector((s * 0.008, 0.005, -0.003)), "j", 0.72); q = [m.point(v, "j", 0.9) for v in V]
    for k in range(8):
        m.tri(q[k], q[(k + 1) % 8], mid, R["skin"], c + Vector((-s * 0.1, 0, 0))); m.tri(q[k], q[(k + 1) % 8], mid, R["skindark"], c + Vector((s * 0.1, 0, 0.1)))


# ---------------------------------------------------------------- hair: a cap close to the skull, and locks laid over it, each a ribbon with a back to it
def scalp(m, low, out=0.009, n=22, col=None):
    R = m.role; rows = [(low, 0.001), (lambda a: low(a) + 0.022, out), (lambda a: max(low(a) + 0.05, 0.19), out + 0.003), (lambda a: max(low(a) + 0.066, 0.25), out + 0.005), (lambda a: 0.298, out + 0.006)]; g = []
    for i, (y, o) in enumerate(rows):
        g.append([m.point(at(y(a), a, o), "j", [0.78, 0.92, 1.0, 1.04, 1.06][i] * (1.04 if k % 2 else 0.97)) for k, a in ((k, TAU * k / n) for k in range(n))])
    for i in range(4):
        for k in range(n):
            q = (k + 1) % n; m.quad(g[i][k], g[i][q], g[i + 1][q], g[i + 1][k], R["hairdark"] if i == 0 or col else R["hair"], (0, 0.14, 0))
    t = m.point((0, 0.332 + out + 0.004, -0.012), "j", 1.06)
    for k in range(n):
        m.tri(g[4][k], g[4][(k + 1) % n], t, R["hairdark"] if col else R["hair"], (0, 0.1, 0))


LINE = lambda a: 0.247 if math.sin(a) > 0.72 else 0.247 - (0.72 - math.sin(a)) / 0.3 * 0.04 if math.sin(a) > 0.42 else 0.207 - (0.42 - math.sin(a)) / 0.32 * 0.085 if math.sin(a) > 0.1 else 0.182 if math.sin(a) > -0.22 else 0.182 - min(1, (-0.22 - math.sin(a)) / 0.3) * 0.15   # (round the brow, down to the temple, over the ear, low at the nape)


def lock(m, path, w, thick=0.42, k=0, lift=0.0):
    """a lock of hair along a path: broad where it lies, coming to a point, a ridge along it"""
    R = m.role; P = [Vector(p) for p in path]; n = len(P); L, M, H = [], [], []
    for i, p in enumerate(P):
        way = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized(); o = p - Vector((0, 0.13, -0.012)); o = (o - way * o.dot(way)).normalized(); side = way.cross(o); f = i / (n - 1); b = w * (0.62 + 0.55 * math.sin(min(1, f * 1.25) * math.pi * 0.72)) * (1 if f < 0.7 else max(0.0, (1 - f) / 0.3) ** 0.8)
        pt = 0.86 + 0.24 * f; L.append(m.point(p - side * b - o * b * 0.25, "j", pt * 0.88)); M.append(m.point(p + o * (b * thick + lift), "j", pt * 1.12)); H.append(m.point(p + side * b - o * b * 0.25, "j", pt * 0.94))
    a, b = (R["hair"], R["hairdark"]) if k % 3 else (R["hair"], R["hair"])
    for i in range(n - 1):
        c = (P[i] + P[i + 1]) / 2; o = (c - Vector((0, 0.13, -0.012))).normalized() * 0.05
        m.quad(L[i], L[i + 1], M[i + 1], M[i], a, c - o); m.quad(M[i], M[i + 1], H[i + 1], H[i], b, c - o); m.quad(H[i], H[i + 1], L[i + 1], L[i], R["hairdark"], c + o)


HEART = Vector((0, 0.15, -0.01))


def shell(way, out=0.0):
    """the skull's surface along a way out from its middle, and out past it"""
    d = Vector(way).normalized(); lo, hi = 0.05, 0.4
    for _ in range(20):
        r = (lo + hi) / 2; p = HEART + d * r
        if p.y >= 0.332:
            hi = r; continue
        q = at(p.y, math.atan2(p.z, p.x)); inside = math.hypot(p.x, p.z) < math.hypot(q.x, q.z)
        lo, hi = (r, hi) if inside else (lo, r)
    return HEART + d * ((lo + hi) / 2 + out)


def comb(A, B, n=4, out=0.012, bow=0.006, sway=0.0, frm=0.002, to=None):
    """a path over the skull from where A is to where B is, the short way round, lying close"""
    a, b = (Vector(A) - HEART).normalized(), (Vector(B) - HEART).normalized(); side = a.cross(b); P = []
    for i in range(n):
        f = i / (n - 1); d = a.lerp(b, f) + side * (sway * math.sin(math.pi * f)); P.append(shell(d, (frm if i == 0 else out) + bow * math.sin(math.pi * f)))
    if to is not None:
        P[-1] = Vector(to)
    return P


def over(a0, y0, a1, y1, n=4, out=0.012, end=None, bow=0.012):
    """a path along the skull from one place on it to another"""
    P = [at(y0 + (y1 - y0) * i / (n - 1), a0 + (a1 - a0) * i / (n - 1), out + bow * math.sin(math.pi * i / (n - 1))) for i in range(n)]
    if end:
        P[-1] = P[-1] + Vector(end)
    return P


def crown(a, r, y=0.332, out=0.012):
    return Vector((math.cos(a) * r, y + out - r * r * 2.6, math.sin(a) * r - 0.012))


def cut0():
    """Cropped: short all round, brushed forward and across from the crown, a broken edge over the brow"""
    m = part(75); scalp(m, LINE, 0.012); W = Vector((0.03, 0.34, -0.055)); E = [0.0, 0.012, -0.006, 0.016, 0.004, 0.02, -0.002, 0.01, 0.018, 0.0, 0.012]
    for i in range(11):
        a = F + 0.92 - i * 0.185; p = at(0.236 + E[i] * 0.8 + 0.006 * abs(i - 5), a - 0.12, 0.012); q = at(0.29, a + 0.1, 0.0); lock(m, comb(W + Vector((math.cos(a) * 0.03, -0.01, math.sin(a) * 0.05)), q, 3, 0.02) + [at(0.262, a, 0.022), p], 0.0225 + 0.004 * (i % 3), 0.36, i)
    for s in (-1, 1):
        for i in range(6):
            a = F - s * (1.02 + i * 0.24); lock(m, comb(at(0.305, a + s * 0.25), at(LINE(a) + 0.012 * (i % 2), a), 4, 0.014), 0.0245, 0.32, i + 1)
    for i in range(9):
        a = -F + (i - 4) * 0.27; lock(m, comb(at(0.315, a), at(0.19 - 0.012 * (i % 2), a + 0.05), 3, 0.018), 0.028, 0.32, i); lock(m, comb(at(0.215, a + 0.13), at(0.075 + 0.022 * abs(i - 4) * 0.55, a + 0.13), 3, 0.014), 0.026, 0.32, i + 1)
    return done(m)


def back(m, knot=(0, 0.225, -0.172), out=0.012, w=0.026):
    """hair combed back off the face, close over the head, to a knot behind"""
    K = Vector(knot); n = 17
    for i in range(n):
        u = i / (n - 1) * 2 - 1; a = F + u * 1.5; lock(m, comb(at(LINE(a) + 0.002, a), K, 6, out + 0.004 * (i % 2), 0.007, to=K), w, 0.3, i)
    for i in range(9):
        a = -F + (i - 4) * 0.38; lock(m, comb(at(LINE(a) + 0.002, a), K, 4, out, 0.004, to=K + Vector((0, -0.012, 0))), w * 0.95, 0.3, i + 1)


def cut1():
    """Drawn back to be tied behind, a lock loose at each temple"""
    m = part(75); scalp(m, LINE, 0.007); back(m)
    for s in (-1, 1):
        lock(m, [(s * 0.1, 0.268, 0.11), (s * 0.142, 0.215, 0.118), (s * 0.15, 0.13, 0.108), (s * 0.134, 0.052, 0.1)], 0.0125, k=1)
    return done(m)


def cut3():
    """Shaggy: thick locks every way, a fringe falling over the brow"""
    m = part(72); scalp(m, LINE, 0.014); j = 0
    for ring, (y0, y1, o, n, w) in enumerate(((0.318, 0.262, 0.03, 9, 0.029), (0.275, 0.185, 0.04, 12, 0.029), (0.205, 0.095, 0.036, 13, 0.027), (0.13, 0.015, 0.024, 9, 0.025))):
        for i in range(n):
            a = (TAU * (i + 0.5 * (ring % 2)) / n + 0.2) if ring < 3 else (-F + (i - (n - 1) / 2) * 0.27); s = math.sin(a); j += 1
            if ring and s > (0.62 if ring == 1 else 0.22):
                continue
            w1 = 0.16 * (1 if i % 2 else -1); e = at(y1 - 0.02 * (i % 2), a + w1, o); lock(m, [at(y0, a, 0.004), at((y0 + y1) / 2 + 0.012, a + w1 * 0.35, o * 0.95), e + Vector((math.cos(a) * 0.012, -0.004, math.sin(a) * 0.012))], w, 0.5, j)
    for i in range(9):
        a = F + (i - 4) * 0.215 + 0.04; lock(m, [crown(a, 0.05, out=0.02), at(0.296, a + 0.05, 0.03), at(0.252, a - 0.03, 0.036), at(0.2 - 0.016 * (i % 2) + 0.004 * abs(i - 4), a - 0.1, 0.022)], 0.0225, 0.5, i)
    return done(m)


def cut4():
    """Long: parted a little to the side, drawn off the face, falling past the shoulders behind"""
    m = part(76); scalp(m, LINE, 0.011)
    for s in (-1, 1):
        for i in range(9):
            t = i / 8; a = F - s * (0.86 + 1.86 * t); z = math.sin(a); fall = -0.19 + 0.06 * max(0, z); p0 = Vector((0.03, 0.34, 0.085 - 0.185 * t)); r = 0.0275
            q = at(0.215, a, 0.02); P = comb(p0, q, 4, 0.022 + 0.004 * (i % 2), 0.006); d = Vector((q.x, 0, q.z)); lock(m, P + [Vector((d.x * 1.08, 0.12, d.z * 1.06)), Vector((d.x * 1.09, 0.02, d.z * 1.05)), Vector((d.x * 0.98, -0.08, d.z * 1.02)), Vector((d.x * 0.8, fall - 0.025 * (i % 2), d.z * 0.96))], r, 0.32, i)
    for i in range(5):
        a = -F + (i - 2) * 0.3; q = at(0.215, a, 0.024); lock(m, comb((0.01, 0.338, -0.09), q, 3, 0.026) + [Vector((q.x * 1.05, 0.1, q.z * 1.04)), Vector((q.x, -0.02, q.z * 1.02)), Vector((q.x * 0.8, -0.21 - 0.02 * (i % 2), q.z * 0.95))], 0.034, 0.3, i)
    return done(m)


def cut5():
    """Shorn at the sides, the rest swept up into a knot on the crown"""
    m = part(75); R = m.role; low = lambda a: max(LINE(a), 0.085); n = 22; g = [[m.point(at(y(a), a, o), "j", p) for a in (TAU * k / n for k in range(n))] for y, o, p in ((low, 0.0035, 0.8), (lambda a: low(a) + 0.03, 0.0075, 0.9), (lambda a: max(low(a) + 0.045, 0.19), 0.0095, 0.95), (lambda a: max(low(a) + 0.06, 0.262), 0.0085, 0.95), (lambda a: 0.305, 0.006, 0.95))]
    for i in range(4):
        for k in range(n):
            q = (k + 1) % n; m.quad(g[i][k], g[i][q], g[i + 1][q], g[i + 1][k], R["hairdark"], (0, 0.14, 0))
    K = Vector((0, 0.372, -0.075))
    for i in range(18):
        a = TAU * i / 18; y = 0.25 if math.sin(a) > 0.5 else 0.262; lock(m, comb(at(y, a), K, 5, 0.013 + 0.003 * (i % 2), 0.004, to=K), 0.026, 0.3, i)
    m.tube([K - Vector((0, 0.012, 0)), K + Vector((0, 0.004, 0)), K + Vector((0, 0.018, -0.002))], [0.026, 0.0285, 0.026], 8, R["trim"], "j", up=U, tip=False, tail=False)
    for i in range(9):
        a = TAU * i / 9; d = Vector((math.cos(a), 0, math.sin(a))); lock(m, [K + Vector((0, 0.012, 0)) + d * 0.01, K + Vector((0, 0.036, -0.004)) + d * 0.034, K + Vector((0, 0.066, -0.008)) + d * 0.03, K + Vector((0, 0.074, -0.01)) - d * 0.01], 0.0185, 0.5, i)
    return done(m)


def cut6():
    """Curls: close and thick, each a small round turned on itself"""
    m = part(70); R = m.role; scalp(m, LINE, 0.016); j = 0
    for y, n in ((0.326, 5), (0.3, 10), (0.262, 13), (0.218, 14), (0.172, 13), (0.126, 12), (0.08, 10), (0.045, 8)):
        j += 1
        for i in range(n):
            a = TAU * (i + (j % 2) * 0.5) / n + 0.13 * j; s = math.sin(a)
            if y < LINE(a) + 0.004:
                continue
            c = at(y + 0.007 * math.sin(i * 2.4 + j), a, 0.012); w = (c - HEART).normalized(); u = w.cross(Vector((0, 1, 0))).normalized(); v = w.cross(u); r = 0.0325 + 0.0045 * math.sin(i * 3.1 + j); t = i * 1.7 + j; hi = 0.021 + 0.004 * math.sin(i * 1.3)
            base = [m.point(c + (u * math.cos(t + q * TAU / 6) + v * math.sin(t + q * TAU / 6)) * r - w * 0.006, "j", 0.66) for q in range(6)]; mid = [m.point(c + (u * math.cos(t + q * TAU / 6 + 0.35) + v * math.sin(t + q * TAU / 6 + 0.35)) * r * 0.66 + w * hi * 0.72, "j", 1.0 if q % 2 else 0.9) for q in range(6)]; top = m.point(c + w * hi + u * 0.004, "j", 1.2)
            for q in range(6):
                k = (q + 1) % 6; m.quad(base[q], base[k], mid[k], mid[q], R["hairdark"] if q % 3 == 0 else R["hair"], c - w * 0.02); m.tri(mid[q], mid[k], top, R["hair"], c - w * 0.02)
    return done(m)


# ---------------------------------------------------------------- beards: fitted to the skull's jaw, not to one face's
def jaw(m, up, lowest, out, n=16, reach=1.42, dark=False):
    """short hair over the jaw, from a line on the cheek down under the chin, a gap for the mouth"""
    R = m.role; g = []
    for f, o in ((0.0, 0.001), (0.35, out), (0.75, out * 1.15), (1.0, out * 0.9)):
        g.append([m.point(at(max(-0.028, up(u) + (lowest(u) - up(u)) * f), F + u * reach, o + (0.0125 if abs(u) < 0.22 else 0.004) * (1 if f > 0.1 else 0.5)), "j", 0.9 + 0.14 * f + 0.05 * (k % 2)) for k, u in ((k, k / n * 2 - 1) for k in range(n + 1))])
    for i in range(3):
        for k in range(n):
            m.quad(g[i][k], g[i][k + 1], g[i + 1][k + 1], g[i + 1][k], R["hairdark"] if dark or i == 0 else R["hair"], (0, 0.14, 0))
    return g


CHEEK = lambda u: 0.034 if abs(u) < 0.2 else 0.034 + (abs(u) - 0.2) / 0.2 * 0.036 if abs(u) < 0.4 else 0.07 + (abs(u) - 0.4) / 0.6 * 0.085


def lipcomb(m, w=0.0105, long=0.05, drop=0.022, n=2):
    for s in (-1, 1):
        for i in range(n):
            lock(m, [(s * 0.004, 0.0835 - 0.005 * i, 0.1735 - 0.004 * i), (s * long * 0.5, 0.0825 - 0.006 * i, 0.1705 - 0.004 * i), (s * long, 0.069 - 0.006 * i, 0.157 - 0.003 * i), (s * (long + 0.008), 0.069 - drop - 0.006 * i, 0.149 - 0.003 * i)], w, 0.6, i + 1)


def beard1():
    """A few days' growth: the jaw and the lip darkened"""
    m = part(80); jaw(m, CHEEK, lambda u: -0.024, 0.0022, dark=True); lipcomb(m, 0.0062, 0.042, 0.012, 1); return done(m)


def beard2():
    """Moustaches and a point on the chin"""
    m = part(72); lipcomb(m, 0.0098, 0.05, 0.026)
    for i in range(7):
        u = i - 3; lock(m, [(u * 0.009, 0.03 - abs(u) * 0.003, 0.166 - abs(u) * 0.003), (u * 0.0105, -0.004, 0.176 - abs(u) * 0.004), (u * 0.007, -0.042, 0.168 - abs(u) * 0.004), (u * 0.002, -0.086 + abs(u) * 0.01, 0.154)], 0.0115, 0.55, i)
    return done(m)


def beard3():
    """Full: over the cheeks and down to the breast, combed in locks"""
    m = part(72); jaw(m, CHEEK, lambda u: -0.026, 0.011); lipcomb(m, 0.0118, 0.056, 0.03)
    for i in range(13):
        u = (i - 6) / 6; a = F + u * 1.2; y = CHEEK(u * 0.85) - 0.012; p = at(max(0.0, y), a, 0.016); v = abs(u); e = Vector((p.x * (0.5 + 0.24 * v), -0.115 + 0.092 * v ** 1.6, p.z * (0.9 - 0.12 * v))); j = at(max(0.004, p.y * 0.42), a - u * 0.05, 0.02); lock(m, [p, j, j.lerp(e, 0.55) + Vector((0, 0, 0.012 * (1 - v))), e], 0.0275, 0.34, i)
    for i in range(5):
        u = i - 2; lock(m, [(u * 0.013, 0.028, 0.168 - abs(u) * 0.004), (u * 0.015, -0.03, 0.18 - abs(u) * 0.005), (u * 0.011, -0.085, 0.166 - abs(u) * 0.004), (u * 0.004, -0.128 + abs(u) * 0.012, 0.146)], 0.0165, 0.5, i + 1)
    return done(m)


def beard4():
    """Full, and plaited: two braids from the chin, tied at the ends"""
    m = part(70); R = m.role; jaw(m, CHEEK, lambda u: -0.026, 0.011); lipcomb(m, 0.0118, 0.058, 0.042)
    for i in range(9):
        u = (i - 4) / 4; a = F + u * 1.05; p = at(max(0.002, CHEEK(u * 0.85) - 0.012), a, 0.016); s = -1 if u > 0 else 1; j = at(max(0.004, p.y * 0.42), a - u * 0.1, 0.02); lock(m, [p, j, Vector((j.x * 0.6 + s * 0.008, -0.03, j.z * 0.98)), (s * 0.026, -0.052, 0.156)], 0.0265, 0.34, i)
    for s in (-1, 1):
        for q in (0, 1):
            m.tube([(s * 0.027 + math.cos(k * 1.25 + q * math.pi) * 0.0085, -0.045 - 0.0145 * k, 0.157 + math.sin(k * 1.25 + q * math.pi) * 0.0075 - 0.0014 * k) for k in range(8)], [0.0115, 0.0125, 0.012, 0.0115, 0.011, 0.0105, 0.0095, 0.008], 5, R["hair"] if q else R["hairdark"], "j", up=U, paint=[0.95, 1, 1.05] * 2 + [1, 1])
        m.tube([(s * 0.027, -0.142, 0.147), (s * 0.027, -0.158, 0.146)], [0.0125, 0.0125], 7, R["trim"], "j", up=U); m.tube([(s * 0.027, -0.156, 0.146), (s * 0.027, -0.178, 0.145)], [0.0098, 0.0], 5, R["hair"], "j", up=U)
    return done(m)


MAKE = {**{"hface%d" % i: (lambda i=i: face(i)) for i in range(5)}, "hcut0": cut0, "hcut1": cut1, "hcut3": cut3, "hcut4": cut4, "hcut5": cut5, "hcut6": cut6, "hbeard1": beard1, "hbeard2": beard2, "hbeard3": beard3, "hbeard4": beard4}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        M = MAKE[name](); keep = M.shaded; M.shaded = lambda P, ground=True, keep=keep, soft=0.4 if name.startswith("hface") else 0.5: keep(P, ground, deep=soft)   # (a face is lit more kindly than a boot)
        M.save(os.path.join(os.path.abspath(out), name + ".json"), ground=False)
