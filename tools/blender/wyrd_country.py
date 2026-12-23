"""Kharrow's open country, made in Blender: its six kinds of tree, two of each, and its houses, a kind for each people.

    blender -b --factory-startup -P tools/blender/wyrd_country.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/wyrd_country.json --into deploy/sofa-box/games/wyrd/index.html

Colours are roles, by number in the red (see TREE and HOUSE); the game fills them in: a tree's from its kind, a house's
from its region. What's lit (berries, windows) is its own light. Sizes are the game's own, in metres.
"""
import json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_kit import Model, Vector

TAU = 2 * math.pi
TREE = ["bark", "barkdark", "leafdark", "leaf", "leaflight", "mark", "lit", "hang"]
HOUSE = ["wall", "walldark", "walllight", "beam", "beamlight", "stone", "stonedark", "stonelight", "roof", "roofdark", "rooflight", "door", "shutter", "lit", "metal", "dark", "leaf", "flower"]


def part(roles, crease):
    m = Model(crease=crease); m.joint("j", None, (0, 0, 0)); m.role = {r: m.colour(i << 16, 127 if r == "lit" else 0) for i, r in enumerate(roles)}; m.clumps = []; return m


def done(m):
    m.shape("idle0", {}); return m


# ---------------------------------------------------------------- trees
def trunk(m, rnd, P, r, sides=8, roots=5, col=None):
    """a trunk through P (radius r at each), out of the ground on roots that run along it"""
    R = m.role; m.tube(P, r, sides, col or (lambda b, k: R["barkdark"] if (k * 3 + b) % 5 == 0 else R["bark"]), "j", up=(0, 0, 1), tip=None, tail=False, paint=[0.72] + [0.95 + 0.1 * (i % 2) for i in range(len(P) - 1)])
    a0 = rnd.random() * TAU
    for k in range(roots):
        a = a0 + TAU * k / roots + rnd.uniform(-0.25, 0.25); d = Vector((math.cos(a), 0, math.sin(a))); q = Vector(P[0]); L = r[0] * rnd.uniform(1.9, 2.7)
        m.tube([(q.x + d.x * r[0] * 0.35, 0.5 * r[0] + 0.24, q.z + d.z * r[0] * 0.35), (q.x + d.x * L * 0.52, 0.08, q.z + d.z * L * 0.52), (q.x + d.x * L, -0.1, q.z + d.z * L)], [r[0] * 0.5, r[0] * 0.38, 0], 5, R["bark"], "j", tail=False, paint=[0.9, 0.95, 0.7])


def bough(m, a, b, r, lift=0.12, sides=5):
    a, b = Vector(a), Vector(b); m.tube([a, a.lerp(b, 0.5) + Vector((0, lift, 0)), b], [r, r * 0.68, r * 0.28], sides, m.role["barkdark"], "j", tail=False, tip=None, paint=[0.85, 1, 0.9])


def puff(m, rnd, c, rx, ry, light=1.0, n=7, leaves=34, lean=0.08):
    """a mass of leaves: a soft lump, and over all of it leaves laid like shingles, each over the one below, their points
    lifting off it; dark beneath, light on top"""
    R = m.role; c = Vector(c); a0 = rnd.random() * TAU; G = []; m.clumps.append([round(v, 2) for v in (*c, rx, ry)])
    for h, w, p in ((-0.5, 0.72, 0.62), (0.1, 0.97, 0.85), (0.62, 0.7, 1.0)):
        G.append([m.point(c + Vector((math.cos(a0 + TAU * k / n) * rx * w * rnd.uniform(1 - lean, 1 + lean), ry * h, math.sin(a0 + TAU * k / n) * rx * w * rnd.uniform(1 - lean, 1 + lean))), "j", p * light) for k in range(n)])
    lo = m.point(c + Vector((0, -ry * 0.62, 0)), "j", 0.5 * light); hi = m.point(c + Vector((0, ry * 0.92, 0)), "j", 1.04 * light)
    for k in range(n):
        q = (k + 1) % n; m.tri(G[0][k], G[0][q], lo, R["leafdark"], c); m.quad(G[0][k], G[0][q], G[1][q], G[1][k], R["leafdark"], c); m.quad(G[1][k], G[1][q], G[2][q], G[2][k], R["leaf"], c); m.tri(G[2][k], G[2][q], hi, R["leaf"], c)
    for k in range(leaves):
        y = 0.985 - 1.5 * (k + 0.5) / leaves; a = a0 + k * 2.399963 + rnd.uniform(-0.15, 0.15); w = math.sqrt(max(0.02, 1 - y * y)); nrm = Vector((math.cos(a) * w, y, math.sin(a) * w)); p = c + Vector((nrm.x * rx, nrm.y * ry * (0.92 if y > 0 else 0.8), nrm.z * rx))
        d = Vector((math.cos(a) * max(0.25, y), -w, math.sin(a) * max(0.25, y))).normalized(); s = nrm.cross(d).normalized(); t = rnd.uniform(-0.55, 0.55); d, s = d * math.cos(t) + s * math.sin(t), s * math.cos(t) - d * math.sin(t); L = rx * rnd.uniform(0.5, 0.68); W = rx * rnd.uniform(0.145, 0.2); g = light * rnd.uniform(0.9, 1.08) * (0.86 + 0.2 * (y + 0.52) / 1.5)
        q = [m.point(p - d * L * 0.42 + nrm * rx * 0.02, "j", 0.8 * g), m.point(p + d * L * 0.12 + s * W + nrm * rx * 0.03, "j", 0.98 * g), m.point(p + d * L * 0.62 + nrm * rx * 0.11, "j", 1.08 * g), m.point(p + d * L * 0.12 - s * W + nrm * rx * 0.03, "j", 0.98 * g)]
        col = R["leaflight"] if y > 0.45 and k % 3 else R["leafdark"] if y < -0.2 or k % 7 == 0 else R["leaf"]; m.tri(q[0], q[1], q[2], col, c - nrm * rx * 3); m.tri(q[0], q[2], q[3], col, c - nrm * rx * 3)


def berries(m, rnd, spots, r, gem=False):
    for c in spots:
        c = Vector(c)
        if gem:
            m.gem(c, r, m.role["lit"], "j", tall=1.7)
        else:
            for k in range(3):
                m.gem(c + Vector((rnd.uniform(-1, 1), rnd.uniform(-0.8, 0.8), rnd.uniform(-1, 1))) * r * 1.2, r, m.role["lit"], "j")


def fir(seed):
    """Skirts of boughs, each drooping over the one below and ragged at its hem"""
    m = part(TREE, 40); R = m.role; rnd = random.Random(seed); top = 7.3 if seed % 2 else 6.8; trunk(m, rnd, [(0, -0.2, 0), (0, 0.5, 0), (0.03, 2.4, 0), (0, top * 0.8, 0)], [0.32, 0.25, 0.2, 0.05], 7, 5)
    tiers = 6
    for t in range(tiers):
        u = t / (tiers - 1); y = 1.75 + (top - 2.6) * u ** 0.94; r = 1.52 * (1 - u) ** 0.9 + 0.34; n = 11 if t < 3 else 9 if t < 5 else 7; h = 1.5 - 0.3 * u; a0 = rnd.random() * TAU; k0 = 0.86 + 0.24 * u
        apex = m.point((rnd.uniform(-0.04, 0.04), min(top, y + h), rnd.uniform(-0.04, 0.04)), "j", 1.08 * k0); lo = m.point((0, y + h * 0.3, 0), "j", 0.5)
        mid, hem, gap = [], [], []
        for k in range(n):
            a = a0 + TAU * k / n; q = rnd.uniform(0.86, 1.1); b = a + TAU / n / 2
            mid.append(m.point((math.cos(a) * r * 0.55 * q, y + h * 0.42, math.sin(a) * r * 0.55 * q), "j", 1.0 * k0)); hem.append(m.point((math.cos(a) * r * q, y - 0.12 + rnd.uniform(-0.12, 0.06), math.sin(a) * r * q), "j", 1.14 * k0)); gap.append(m.point((math.cos(b) * r * 0.66, y + 0.14, math.sin(b) * r * 0.66), "j", 0.8 * k0))
        for k in range(n):
            q = (k + 1) % n; far = (0, y + h * 0.2, 0); m.tri(mid[k], mid[q], apex, R["leaflight"] if k % 3 == 0 and t > 1 else R["leaf"], far); m.tri(mid[k], gap[k], mid[q], R["leaf"], far); m.tri(mid[k], hem[k], gap[k], R["leaflight"] if k % 2 else R["leaf"], far); m.tri(mid[q], gap[k], hem[q], R["leaf"], far)
            m.tri(hem[k], gap[k], lo, R["leafdark"], (0, y + 9, 0)); m.tri(gap[k], hem[q], lo, R["leafdark"], (0, y + 9, 0))
    return done(m)


def birch(seed):
    """Slender and pale, scarred with dark, its leaves in light sprays"""
    m = part(TREE, 72); R = m.role; rnd = random.Random(seed); s = 1 if seed % 2 else -1; P = [(0, -0.2, 0), (0.02 * s, 0.6, 0), (0.12 * s, 2.0, 0.04), (0.2 * s, 3.5, 0.0), (0.16 * s, 4.9, 0.05)]
    trunk(m, rnd, P, [0.21, 0.165, 0.14, 0.1, 0.04], 7, 4, lambda b, k: R["bark"])
    for k in range(9):                                                 # its scars
        u = rnd.uniform(0.2, 2.9); i = min(3, int(u)); c = Vector(P[i]).lerp(Vector(P[i + 1]), u - i); r = [0.21, 0.165, 0.14, 0.1, 0.04]; w = (r[i] + (r[i + 1] - r[i]) * (u - i)) * 1.03; a = rnd.random() * TAU; g = 0.5
        q = [m.point(c + Vector((math.cos(a + d * g) * w, y, math.sin(a + d * g) * w)), "j") for d, y in ((-1, -0.012), (0, -0.05), (1, -0.02), (1, 0.03), (0, 0.045), (-1, 0.03))]
        for t in range(1, 5):
            m.tri(q[0], q[t], q[t + 1], R["mark"], c)
    for x, y, z, r in ((0.55, 3.2, 0.3, 0.62), (-0.55, 3.55, -0.2, 0.64), (0.35, 4.1, -0.45, 0.6), (-0.35, 4.25, 0.45, 0.6), (0.2, 4.95, 0.0, 0.62)):
        x *= s; bough(m, (0.13 * s, y - 0.55, 0.0), (x * 0.8, y - 0.1, z * 0.8), 0.045); puff(m, rnd, (x, y, z), r, r * 0.86, 0.95 + (y - 3) * 0.05, 6, 22)
        for k in range(3):                                             # (sprays that hang)
            a = rnd.random() * TAU; p = Vector((x + math.cos(a) * r * 0.8, y - r * 0.2, z + math.sin(a) * r * 0.8)); d = Vector((-math.sin(a), 0, math.cos(a))) * 0.075; q = [m.point(p - d, "j", 0.9), m.point(p + d, "j", 0.9), m.point(p + Vector((math.cos(a) * 0.12, -0.55, math.sin(a) * 0.12)), "j", 1.12)]; m.plate(q, R["leaf"], R["leafdark"])
    return done(m)


def broad(seed, h, top, cr, r, spots, fork=True, fruit=None, gem=False, fr=0.09):
    """a round crowned tree: a trunk that forks into boughs, a mass of leaves on each"""
    m = part(TREE, 72); rnd = random.Random(seed); trunk(m, rnd, [(0, -0.2, 0), (0.02, 0.55, 0.0), (rnd.uniform(-0.08, 0.08), h * 0.62, rnd.uniform(-0.08, 0.08)), (0, h + 0.3, 0)], [r * 1.25, r, r * 0.8, r * 0.55], 8, 6)
    F = []
    for i, (a, d, y, w) in enumerate(spots):
        a += rnd.uniform(-0.2, 0.2); c = (math.cos(a) * d * cr, y, math.sin(a) * d * cr); bough(m, (0, h * 0.78 if d > 0.2 else h, 0), (c[0] * 0.85, c[1] - w * 0.3, c[2] * 0.85), r * (0.42 if d > 0.2 else 0.5), 0.1); puff(m, rnd, c, w, w * 0.82, 0.92 + 0.12 * (y - h) / max(0.5, top - h))
        if fruit and i % 2 == 0 or fruit and i == 1:
            for k in range(fruit):
                g = a + rnd.uniform(-0.9, 0.9); F.append((c[0] + math.cos(g) * w * 0.98, c[1] + rnd.uniform(-0.25, 0.4) * w, c[2] + math.sin(g) * w * 0.98))
    berries(m, rnd, F, fr, gem); return done(m)


def rowan(seed):
    o = 0.4 if seed % 2 else 1.3; return broad(seed, 2.5, 5.0, 1.65, 0.24, [(o, 0.52, 3.15, 0.86), (o + 1.35, 0.55, 3.45, 0.84), (o + 2.6, 0.52, 3.2, 0.88), (o + 3.8, 0.56, 3.6, 0.82), (o + 5.0, 0.5, 3.3, 0.86), (o + 0.8, 0.16, 4.3, 0.95)], fruit=2)


def ironbark(seed):
    o = 0.0 if seed % 2 else 0.8; m = broad(seed, 3.4, 7.0, 2.0, 0.46, [(o, 0.54, 4.3, 1.08), (o + 1.3, 0.56, 4.8, 1.04), (o + 2.55, 0.54, 4.4, 1.1), (o + 3.8, 0.56, 5.0, 1.02), (o + 5.05, 0.54, 4.6, 1.06), (o + 0.6, 0.2, 5.9, 1.16), (o + 3.4, 0.24, 5.7, 1.05)])
    rnd = random.Random(seed + 5)                                      # its bark in long plates, standing off it like iron
    for k in range(9):
        a = TAU * k / 9 + rnd.uniform(-0.15, 0.15); d = Vector((math.cos(a), 0, math.sin(a))); s = Vector((-d.z, 0, d.x)); y0 = rnd.uniform(0.3, 1.0); y1 = y0 + rnd.uniform(1.0, 1.7); w = rnd.uniform(0.07, 0.12)
        q = [m.point(d * (0.46 - 0.05 * y) * o_ + s * x + Vector((0, y, 0)), "j", c) for y, x, o_, c in ((y0, -w, 1.0, 0.85), (y0 - 0.12, 0, 1.17, 1.05), (y0, w, 1.0, 0.85), (y1, w * 0.7, 1.02, 0.95), (y1 + 0.12, 0, 1.1, 1.15), (y1, -w * 0.7, 1.02, 0.95))]
        for t in range(1, 5):
            m.tri(q[0], q[t], q[t + 1], m.role["mark"] if k % 3 == 0 else m.role["barkdark"], (0, (y0 + y1) / 2, 0))
    m.shapes.clear(); return done(m)


def wyrdwood(seed):
    """Pale, split in two from low down, its two halves wound about each other; its fruit are lights"""
    m = part(TREE, 72); rnd = random.Random(seed); t = 1 if seed % 2 else -1
    trunk(m, rnd, [(0, -0.2, 0), (0.0, 0.6, 0), (0.0, 1.1, 0)], [0.44, 0.34, 0.3], 8, 6)
    for s in (-1, 1):
        P = [(0.0, 0.8, 0.0)] + [(math.cos(s * 1.57 + t * u * 2.6) * (0.16 + 0.3 * u), 1.0 + u * 2.4, math.sin(s * 1.57 + t * u * 2.6) * (0.16 + 0.3 * u)) for u in (0.15, 0.4, 0.65, 0.85, 1.0)]
        m.tube(P, [0.2, 0.2, 0.17, 0.14, 0.11, 0.07], 7, lambda b, k: m.role["barkdark"] if k == 0 else m.role["bark"], "j", up=(0, 0, 1), tail=False, tip=None, paint=[0.8, 0.95, 1, 1.05, 1.05, 1])
    F = []
    for i, (a, d, y, w) in enumerate(((0.3, 0.95, 3.35, 0.86), (1.55, 1.0, 3.8, 0.82), (2.8, 0.95, 3.3, 0.88), (4.05, 1.0, 3.75, 0.84), (5.3, 0.9, 3.5, 0.82), (1.0, 0.35, 4.75, 0.95), (4.2, 0.4, 5.05, 0.8))):
        a += rnd.uniform(-0.2, 0.2); c = (math.cos(a) * d, y, math.sin(a) * d); bough(m, (c[0] * 0.3, 2.6 if d > 0.5 else 3.2, c[2] * 0.3), (c[0] * 0.85, y - 0.25, c[2] * 0.85), 0.085); puff(m, rnd, c, w, w * 0.84, 0.92 + 0.07 * (y - 3), 7, 26)
        g = a + rnd.uniform(-0.6, 0.6); F.append((c[0] + math.cos(g) * w * 0.95, y - w * 0.62, c[2] + math.sin(g) * w * 0.95)); F.append((c[0] + math.cos(g + 1.3) * w * 0.99, y + w * 0.1, c[2] + math.sin(g + 1.3) * w * 0.99))
    berries(m, rnd, F, 0.1, True); return done(m)


def blackthorn(seed):
    """Bent and black, its crown in shelves, beard hanging from under them, thorns on the bare wood"""
    m = part(TREE, 72); R = m.role; rnd = random.Random(seed); s = 1 if seed % 2 else -1
    P = [(0, -0.2, 0), (0.12 * s, 0.5, 0.05), (0.42 * s, 1.15, -0.05), (0.3 * s, 1.9, 0.1), (0.75 * s, 2.65, 0.0)]; trunk(m, rnd, P, [0.34, 0.27, 0.21, 0.17, 0.08], 7, 6)
    for (x, y, z, w), j in zip(((1.15, 2.75, 0.1, 0.95), (-0.65, 2.6, 0.3, 0.95), (0.2, 3.35, -0.5, 1.0), (0.35, 3.0, 0.85, 0.8)), (4, 3, 3, 3)):
        x *= s; bough(m, P[j], (x * 0.9, y - 0.14, z * 0.9), 0.1, 0.16); puff(m, rnd, (x, y, z), w, w * 0.4, 0.95, 8, 26, 0.16)
        for k in range(5):
            a = TAU * (k + rnd.random() * 0.5) / 5; p = Vector((x + math.cos(a) * w * 0.7, y - w * 0.14, z + math.sin(a) * w * 0.7)); d = Vector((-math.sin(a), 0, math.cos(a))) * 0.05; q = [m.point(p - d, "j", 0.75), m.point(p + d, "j", 0.75), m.point(p + Vector((0, -rnd.uniform(0.4, 0.8), 0)), "j", 1.1)]; m.plate(q, R["hang"])
    for k in range(9):
        i = 1 + k % 3; c = Vector(P[i]).lerp(Vector(P[i + 1]), rnd.random()); a = rnd.random() * TAU; d = Vector((math.cos(a), 0.4, math.sin(a))); m.tube([c + d * 0.12, c + d * 0.42], [0.032, 0], 4, R["barkdark"], "j", tail=False)
    return done(m)


# ---------------------------------------------------------------- houses: 5 broad, 4.2 deep, the door in front (z), the ridge along x
HW, HD, Y0, Y1, YR = 2.5, 2.1, 0.5, 3.0, 5.2


def block(m, x, y, z, w, h, d, col, top=None, pt=(0.9, 1.05), bevel=0.0):
    """a box standing on y, its upper edges cut back a little"""
    lo = [m.point((x + sx * w / 2, y, z + sz * d / 2), "j", pt[0]) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; up = [m.point((x + sx * w / 2, y + h - bevel, z + sz * d / 2), "j", pt[1]) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; c = (x, y + h / 2, z)
    for k in range(4):
        m.quad(lo[k], lo[(k + 1) % 4], up[(k + 1) % 4], up[k], col, c)
    cap = up
    if bevel:
        cap = [m.point((x + sx * (w / 2 - bevel), y + h, z + sz * (d / 2 - bevel)), "j", pt[1] * 1.06) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k in range(4):
            m.quad(up[k], up[(k + 1) % 4], cap[(k + 1) % 4], cap[k], col if top is None else top, c)
    m.quad(*cap, col if top is None else top, c)


def timber(m, a, b, w, d, col):
    """a beam from a to b, squared, a little proud"""
    m.tube([a, b], [(w / 2 * 1.414, d / 2 * 1.414)] * 2, 4, col, "j", turn=math.pi / 4, up=(0, 0, 1) if abs(Vector(b).x - Vector(a).x) + abs(Vector(b).y - Vector(a).y) > 0.1 else (0, 1, 0), tip=None, tail=None)


def foot(m, rnd, y=Y0):
    """the footing: stones of many sizes set in two rows"""
    R = m.role; block(m, 0, -0.6, 0, HW * 2 + 0.02, y + 0.6, HD * 2 + 0.02, R["stonedark"], R["stonelight"])
    for side, L in ((0, HW * 2), (1, HD * 2), (2, HD * 2), (3, HW * 2)):
        for row in range(2):
            x = -L / 2 - 0.05
            while x < L / 2 - 0.1:
                w = min(rnd.uniform(0.55, 1.0), L / 2 + 0.05 - x); h = y / 2; c = x + w / 2; t = rnd.uniform(0.1, 0.2)
                p = {0: (c, HD + 0.01), 3: (c, -HD - 0.01), 1: (HW + 0.01, c), 2: (-HW - 0.01, c)}[side]; q = (w - 0.04, t) if side in (0, 3) else (t, w - 0.04)
                block(m, p[0], row * h - 0.04 * (row == 0), p[1], q[0], h - 0.03, q[1], R["stone"] if rnd.random() < 0.6 else R["stonelight"], None, (0.86, 1.08)); x += w


def walls(m, col, y0=Y0, y1=Y1, yr=YR):
    c = (0, 1.6, 0)
    for z in (1, -1):
        q = [m.point((x, y, z * HD), "j", p) for x, y, p in ((-HW, y0, 0.86), (0, y0, 0.86), (HW, y0, 0.86), (HW, y1, 0.92), (0, y1, 0.92), (-HW, y1, 0.92))]; mid = [m.point((x, (y0 + y1) / 2, z * HD), "j", 0.94) for x in (-HW, 0, HW)]
        for a, b, cc, d in ((q[0], q[1], mid[1], mid[0]), (q[1], q[2], mid[2], mid[1]), (mid[0], mid[1], q[4], q[5]), (mid[1], mid[2], q[3], q[4])):
            m.quad(a, b, cc, d, col, c)
    for s in (-1, 1):
        g = [m.point((s * HW, y, z), "j", p) for y, z, p in ((y0, -HD, 0.86), (y0, HD, 0.86), (y1, HD, 1.0), (yr - 0.12, 0, 0.8), (y1, -HD, 1.0))]; m.quad(g[0], g[1], g[2], g[4], col, c); m.tri(g[2], g[3], g[4], col, c)


def roof(m, rnd, cols, y1=Y1, yr=YR, over=0.42, gable=0.34, rows=7, sag=0.09, thatch=False):
    """shingles in rows, laid from the eaves up, each row's foot over the one below; or thatch, thick and round"""
    R = m.role; gx = HW + gable; ze = HD + over; ye = y1 - 0.16; dip = lambda x: -sag * (1 - (x / gx) ** 2); T = [0.02]
    for s in (1, -1):
        for k in range(rows):
            a, b = k / rows, min(1, (k + 1) / rows + 0.045); n = 5 if thatch else 9; x = -gx; t = 0.17 if thatch else 0.085; j = rnd.uniform(0.6, 1) if k % 2 else 0.3
            while x < gx - 0.02:
                w = min(gx * 2 / n * (rnd.uniform(0.8, 1.2) if x > -gx else j), gx - x); w = gx - x if gx - x - w < 0.14 else w; e = 0.0 if thatch else rnd.uniform(-0.035, 0.035); za, ya = s * ze * (1 - a) , ye + (yr - ye) * a; zb, yb = s * ze * (1 - b), ye + (yr - ye) * b; x1 = x + w - (0 if thatch else 0.016)
                P = lambda xx, z, y, d, p: m.point((xx, y + d + dip(xx), z), "j", p); f = rnd.uniform(0.93, 1.07)
                u = [P(x, za + s * e, ya - e * 0.8, t, 1.1 * f), P(x1, za + s * e, ya - e * 0.8, t, 1.1 * f), P(x1, zb, yb, 0.02, 0.84 * f), P(x, zb, yb, 0.02, 0.84 * f)]; v = [P(x, za + s * e * 1.0, ya - e * 0.8, -0.015, 0.6), P(x1, za + s * e, ya - e * 0.8, -0.015, 0.6)]; c = cols[0] if (r_ := rnd.random()) < 0.56 else cols[1] if r_ < 0.82 else cols[2]
                m.quad(*u, c, (0, -9, 0)); m.quad(u[0], u[1], v[1], v[0], cols[1], (0, 1, 0)); x += w
        under = [m.point((x, y + dip(x) - 0.03, z), "j", 0.62) for x, y, z in ((-gx, ye, s * ze), (gx, ye, s * ze), (gx, yr - 0.06, 0), (-gx, yr - 0.06, 0))]; m.quad(*under, R["beam"], (0, 99, 0))
    for k in range(7):                                                 # the ridge, in caps
        x = -gx + gx * 2 * (k + 0.5) / 7; w = gx * 2 / 7 + 0.03; q = [m.point((x + sx * w / 2, yr + dip(x + sx * w / 2) + y, z), "j", p) for sx in (-1, 1) for y, z, p in ((-0.07, 0.2, 0.9), (0.12, 0.0, 1.12), (-0.07, -0.2, 0.9))]; c = cols[1] if k % 2 else cols[0]
        m.quad(q[0], q[1], q[4], q[3], c, (x, yr - 1, 0)); m.quad(q[1], q[2], q[5], q[4], c, (x, yr - 1, 0)); m.tri(q[0], q[1], q[2], cols[1], (x + 1, yr, 0)); m.tri(q[3], q[4], q[5], cols[1], (x - 1, yr, 0))
    for sx in (-1, 1):                                                 # the boards at its ends, crossed at the top
        for s in (-1, 1):
            a = Vector((sx * (gx + 0.01), ye - 0.02, s * ze)); b = Vector((sx * (gx + 0.01), yr + 0.02, 0)); d = (b - a).normalized(); timber(m, a - d * 0.05, b + d * (0.24 if s > 0 else 0.0), 0.2, 0.09, R["beamlight"])


def door(m, x, y=Y0, z=HD, arch=False, steps=True):
    R = m.role; w, h = 0.52, 1.86
    d = [m.point((x + sx * w, y + yy, z + 0.02), "j", 0.5) for sx, yy in ((-1, 0), (1, 0), (1, h), (-1, h))]; m.quad(*d, R["dark"], (x, y, z - 9))
    for k in range(4):
        block(m, x - w + 0.13 + k * 0.26, y + 0.02, z + 0.02, 0.24, h - 0.05 + (0.12 * (1 - abs(k - 1.5) / 1.5) if arch else 0), 0.07, R["door"], None, (0.86, 1.04 if k % 2 else 0.94))
    for yy in (0.42, 1.42):
        block(m, x, y + yy, z + 0.062, w * 1.7, 0.09, 0.035, R["metal"], None, (0.8, 0.9))
    m.gem((x + 0.33, y + 0.98, z + 0.09), 0.05, R["metal"], "j")
    for s in (-1, 1):
        timber(m, (x + s * (w + 0.09), y - 0.02, z + 0.05), (x + s * (w + 0.09), y + h + 0.08, z + 0.05), 0.18, 0.18, R["beam"])
    timber(m, (x - w - 0.3, y + h + 0.12, z + 0.07), (x + w + 0.3, y + h + 0.12, z + 0.07), 0.2, 0.24, R["beamlight"])
    if steps:
        block(m, x, -0.3, z + 0.66, 1.7, 0.45, 0.62, R["stone"], R["stonelight"], bevel=0.05); block(m, x, -0.3, z + 0.32, 1.4, y + 0.28, 0.5, R["stone"], R["stonelight"], bevel=0.05)


def window(m, x, y, z=HD, w=0.4, h=0.46, side=0, box=True, shut=True, off=0.0):
    """side 0: in the front wall; 1, -1: in the wall at that end (x is then how far along it)"""
    R = m.role; F = (lambda u, v, o: (x + u, v, z + o)) if side == 0 else (lambda u, v, o: (side * (HW + off + o), v, x + u)); far = F(0, y, -9)
    quad = lambda u0, v0, u1, v1, o, c, p=1.0: m.quad(*[m.point(F(u, v, o), "j", p) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], c, far)
    quad(x - x - w, y - h, w, y + h, 0.02, R["lit"])
    def bar(u0, v0, u1, v1, o, c, p=1.0):                              # (a bar with its sides)
        a = [m.point(F(u, v, o), "j", p * 1.06) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]; b = [m.point(F(u, v, 0), "j", p * 0.7) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]; m.quad(*a, c, far); mid = F((u0 + u1) / 2, (v0 + v1) / 2, 0)
        for k in range(4):
            m.quad(a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k], c, mid)
    bar(-w - 0.1, y - h, -w, y + h, 0.09, R["beam"]); bar(w, y - h, w + 0.1, y + h, 0.09, R["beam"]); bar(-w - 0.14, y + h, w + 0.14, y + h + 0.12, 0.13, R["beamlight"]); bar(-w - 0.16, y - h - 0.1, w + 0.16, y - h, 0.18, R["beamlight"]); bar(-0.025, y - h, 0.025, y + h, 0.055, R["beam"]); bar(-w, y - 0.025, w, y + 0.025, 0.055, R["beam"])
    if shut:
        for s in (-1, 1):
            a, b = (w + 0.12, w + 0.46) if s > 0 else (-w - 0.46, -w - 0.12); bar(a, y - h, b, y + h, 0.075, R["shutter"], 1.0)
            for v in (-0.26, 0.26):
                quad(a + 0.03, y + v - 0.03, b - 0.03, y + v + 0.03, 0.085, R["dark"], 0.9)
    if box:
        bar(-w - 0.02, y - h - 0.3, w + 0.02, y - h - 0.1, 0.3, R["beam"], 0.95)
        for k in range(4):
            u = -w + 0.08 + k * (2 * w - 0.16) / 3; c = Vector(F(u, y - h - 0.03 + 0.035 * (k % 2), 0.19)); m.gem(c, 0.1, R["leaf"], "j", tall=0.85); m.gem(c + Vector((0, 0.085, 0)) + (Vector(F(0, 0, 0.05)) - Vector(F(0, 0, 0))), 0.055, R["flower"], "j")


def chimney(m, rnd, x=1.35, z=-0.8, top=6.05):
    R = m.role; block(m, x, 3.0, z, 0.62, top - 3.0, 0.62, R["stone"], None, (0.8, 1.0))
    for k in range(7):
        y = 3.9 + (k // 2) * 0.5 + 0.1 * (k % 2); s = (1, 0) if k % 4 == 0 else (0, 1) if k % 4 == 1 else (-1, 0) if k % 4 == 2 else (0, -1); block(m, x + s[0] * 0.3 + rnd.uniform(-0.1, 0.1) * abs(s[1]), y, z + s[1] * 0.3 + rnd.uniform(-0.1, 0.1) * abs(s[0]), 0.1 if s[0] else 0.32, 0.2, 0.1 if s[1] else 0.32, R["stonelight"] if k % 3 else R["stonedark"])
    block(m, x, top, z, 0.84, 0.14, 0.84, R["stonedark"], R["stonelight"], bevel=0.04); block(m, x, top + 0.14, z, 0.36, 0.26, 0.36, R["stone"], R["dark"], bevel=0.0)


def lantern(m, x, z=HD, y=2.35):
    R = m.role; timber(m, (x, y + 0.24, z), (x, y + 0.24, z + 0.36), 0.06, 0.06, R["beam"]); m.gem((x, y, z + 0.32), 0.1, R["lit"], "j", tall=1.25); block(m, x, y + 0.11, z + 0.32, 0.2, 0.06, 0.2, R["metal"]); block(m, x, y - 0.17, z + 0.32, 0.16, 0.05, 0.16, R["metal"])


def cottage(kind):
    """Brinkstead's: plaster in a frame of timber. 0 the plain one, 1 with a room in its roof, 2 with a porch before its door"""
    m = part(HOUSE, 30); R = m.role; rnd = random.Random(40 + kind); foot(m, rnd); walls(m, R["wall"]); dx = (-1.05, 0.0, 1.1)[kind]; z = HD + 0.03
    for x in (-HW + 0.09, HW - 0.09):
        for s in (-1, 1):
            timber(m, (x, Y0, s * z), (x, Y1, s * z), 0.22, 0.16, R["beam"])
    for s in (-1, 1):
        timber(m, (-HW - 0.06, Y0 + 0.09, s * z), (HW + 0.06, Y0 + 0.09, s * z), 0.2, 0.17, R["beam"]); timber(m, (-HW - 0.12, Y1 - 0.08, s * (z + 0.02)), (HW + 0.12, Y1 - 0.08, s * (z + 0.02)), 0.22, 0.2, R["beamlight"])
        for sz in (-1, 1):
            timber(m, (s * (HW + 0.03), Y0, sz * (HD - 0.09)), (s * (HW + 0.03), Y1, sz * (HD - 0.09)), 0.16, 0.22, R["beam"]); timber(m, (s * (HW + 0.03), Y1 + 0.02, sz * 0.9), (s * (HW + 0.03), YR - 0.75, sz * 0.32), 0.14, 0.15, R["beam"])
        timber(m, (s * (HW + 0.03), Y0 + 0.09, -HD), (s * (HW + 0.03), Y0 + 0.09, HD), 0.16, 0.2, R["beam"]); timber(m, (s * (HW + 0.05), Y1 - 0.02, -HD - 0.1), (s * (HW + 0.05), Y1 - 0.02, HD + 0.1), 0.2, 0.22, R["beamlight"]); timber(m, (s * (HW + 0.03), Y1, 0), (s * (HW + 0.03), YR - 0.3, 0), 0.14, 0.18, R["beam"])
        window(m, 0.0, 1.95, side=s, box=False, shut=True)
    W = {0: (0.55, 1.75), 1: (-1.62, 1.62), 2: (-1.6, -0.35)}[kind]
    for i, x in enumerate(W):
        window(m, x, 1.9, w=0.36, shut=kind != 0 and kind != 2 or i == 1 and kind == 0 or i == 0 and kind == 2)
    for x0, x1 in {0: ((-HW + 0.2, -HW + 0.68),), 1: ((-HW + 0.2, -HW + 0.62), (HW - 0.2, HW - 0.62)), 2: ((HW - 0.2, HW - 0.6),)}[kind]:
        timber(m, (x0, Y1 - 0.2, z), (x1 if kind != 1 else x0 + (0.34 if x0 < 0 else -0.34), Y0 + 0.2, z), 0.14, 0.13, R["beam"])
    door(m, dx, arch=kind == 1); lantern(m, dx + (0.86 if dx <= 0 else -0.86)); roof(m, rnd, [R["roof"], R["roofdark"], R["rooflight"]]); chimney(m, rnd)
    if kind == 1:                                                      # a window up in the roof, under a gable of its own
        c = (0, 3.9, 1.0); g = [m.point(p, "j", q) for p, q in (((-0.62, 3.45, 2.0), 0.9), ((0.62, 3.45, 2.0), 0.9), ((0.62, 4.25, 2.0), 1.0), ((0, 4.85, 2.0), 0.9), ((-0.62, 4.25, 2.0), 1.0))]; m.quad(g[0], g[1], g[2], g[4], R["wall"], c); m.tri(g[2], g[3], g[4], R["wall"], c)
        for s in (-1, 1):
            w = [m.point(p, "j", 0.85) for p in ((s * 0.62, 3.45, 2.0), (s * 0.62, 4.25, 2.0), (s * 0.62, 4.25, 0.9))]; m.tri(*w, R["walldark"], c); r = [m.point(p, "j", q) for p, q in (((s * 0.86, 4.02, 2.2), 1.08), ((0, 5.0, 2.2), 1.1), ((0, 5.0, 0.2), 0.9), ((s * 0.86, 4.02, 1.0), 0.9))]; m.quad(*r, R["roof"], c); r2 = [m.point(Vector(p) - Vector((0, 0.1, 0)), "j", 0.6) for p in ((s * 0.86, 4.02, 2.2), (0, 5.0, 2.2))]; m.quad(r[0], r[1], r2[1], r2[0], R["beamlight"], (0, 4.3, 0))
            timber(m, (s * 0.56, 3.4, 2.02), (s * 0.56, 4.28, 2.02), 0.12, 0.12, R["beam"])
        window(m, 0, 3.95, z=2.0, w=0.3, h=0.3, box=False, shut=False)
    if kind == 2:                                                      # two posts and a lean-to over the step
        for s in (-1, 1):
            timber(m, (dx + s * 0.82, 0.0, HD + 1.1), (dx + s * 0.82, 2.62, HD + 1.1), 0.15, 0.15, R["beam"]); timber(m, (dx + s * 0.82, 2.1, HD + 1.1), (dx + s * 0.4, 2.6, HD + 1.1), 0.1, 0.1, R["beam"])
        for k in range(3):
            a, b = k / 3, (k + 1) / 3 + 0.04; P = [(-1.1, a, 0.09), (1.1, a, 0.09), (1.1, b, 0.02), (-1.1, b, 0.02)]; q = [m.point((dx + x, 2.62 + 0.62 * u + o, HD + 1.42 - 1.42 * min(1, u)), "j", 1.1 if o > 0.05 else 0.88) for x, u, o in P]; m.quad(*q, [R["roof"], R["rooflight"], R["roofdark"]][k], (dx, 0, HD)); v = [m.point((dx + x, 2.6 + 0.62 * a, HD + 1.42 - 1.42 * a), "j", 0.6) for x in (-1.1, 1.1)]; m.quad(q[0], q[1], v[1], v[0], R["roofdark"], (dx, 2.7, 0))
    return done(m)


def logs():
    """The forest's: round logs crossed at the corners, a roof of turf with grass growing on it"""
    m = part(HOUSE, 40); R = m.role; rnd = random.Random(61); foot(m, rnd, 0.42); walls(m, R["beam"], 0.4)
    n = 8
    for k in range(n):
        r = 0.168; y = 0.58 + k * 0.315; c = R["beamlight"] if k % 3 == 1 else R["beam"]; e = 0.26 + 0.06 * rnd.random()
        for s in (-1, 1):
            m.tube([(-HW - e, y, s * HD), (HW + e, y, s * HD)], [r, r], 6, c, "j", tip=R["walllight"], tail=R["walllight"], paint=[1.0, 1.0], turn=math.pi / 6)
            if y < 2.95:
                m.tube([(s * HW, y + 0.157, -HD - e), (s * HW, y + 0.157, HD + e)], [r, r], 6, c, "j", tip=R["walllight"], tail=R["walllight"], turn=math.pi / 6)
    for s in (-1, 1):                                                  # the gable, in boards
        for k in range(7):
            z = -1.62 + k * 0.54; h = (YR - 0.25 - Y1) * (1 - abs(z) / HD); block(m, s * (HW + 0.02), Y1 + 0.02, z, 0.09, max(0.12, h), 0.5, R["walldark"] if k % 2 else R["wall"], None, (0.9, 0.95))
        window(m, 0.0, 1.9, side=s, box=False, shut=False, off=0.15)
    door(m, -0.95, 0.42, HD + 0.16); window(m, 1.05, 1.85, z=HD + 0.13, w=0.46, box=True); lantern(m, -0.05, HD + 0.14); roof(m, rnd, [R["roof"], R["roofdark"], R["rooflight"]], rows=5, sag=0.16, thatch=True, over=0.55, gable=0.42); chimney(m, rnd)
    for k in range(34):                                                # (grass on it)
        s = 1 if k % 3 else -1; u = rnd.uniform(0.05, 0.9); x = rnd.uniform(-HW - 0.2, HW + 0.2); c = Vector((x, Y1 - 0.16 + (YR - Y1 + 0.16) * u + 0.09 - 0.16 * (1 - (x / 2.92) ** 2), s * 2.65 * (1 - u))); w = Vector((0.07, 0, 0.02)); m.plate([m.point(c - w, "j", 0.9), m.point(c + w, "j", 0.9), m.point(c + Vector((rnd.uniform(-0.08, 0.08), rnd.uniform(0.18, 0.32), s * 0.08)), "j", 1.2)], R["leaf"])
    return done(m)


def stilts():
    """The marsh's: boards on posts over the wet, a deck and steps before it, a roof of reeds"""
    m = part(HOUSE, 32); R = m.role; rnd = random.Random(73); lift = 1.5
    for x in (-HW + 0.2, 0, HW - 0.2):
        for z in (-HD + 0.2, HD - 0.2, HD + 1.0):
            m.tube([(x + rnd.uniform(-0.06, 0.06), -0.6, z), (x, lift, z)], [0.15, 0.13], 6, R["beam"], "j", up=(0, 0, 1), tip=False, tail=False, paint=[0.75, 1])
    for x0 in (-HW + 0.2, 0.0):
        timber(m, (x0, 0.35, HD + 1.0), (x0 + HW - 0.2, 1.3, HD + 1.0), 0.09, 0.09, R["beam"])
    for k in range(9):
        z = -HD - 0.15 + k * 0.6; block(m, rnd.uniform(-0.04, 0.04), lift - 0.12, z + 0.2, HW * 2 + 0.5, 0.13, 0.56, R["stone"] if k % 2 else R["stonelight"], None, (0.75, 1.05))
    d = Vector((0, lift, 0)); base = len(m.points); walls(m, R["walldark"], 0.0, 2.55, 4.75)
    for s in (-1, 1):
        for k in range(10):
            block(m, -HW + 0.25 + k * 0.5, 0.0, s * (HD + 0.03), 0.46, 2.55, 0.07, R["wall"] if k % 3 else R["walllight"], None, (0.84 + 0.1 * rnd.random(), 1.0))
        for k in range(8):
            z = -HD + 0.26 + k * 0.525; block(m, s * (HW + 0.03), 0.0, z, 0.07, 2.55 + max(0, (4.55 - 2.55) * (1 - abs(z) / HD) - 0.1), 0.48, R["wall"] if k % 2 else R["walllight"], None, (0.84, 0.96))
        for sz in (-1, 1):
            timber(m, (s * (HW + 0.02), 0, sz * (HD + 0.02)), (s * (HW + 0.02), 2.6, sz * (HD + 0.02)), 0.22, 0.22, R["beam"])
        window(m, 0.0, 1.35, side=s, box=False, off=0.06)
    door(m, 1.0, 0.0, HD + 0.06, steps=False); window(m, -0.95, 1.4, z=HD + 0.06, w=0.5, box=False); lantern(m, 0.12, HD + 0.06, 1.95)
    roof(m, rnd, [R["roof"], R["roofdark"], R["rooflight"]], 2.55, 4.75, rows=5, sag=0.14, thatch=True, over=0.62, gable=0.45); chimney(m, rnd, -1.35, -0.8, 5.6 - 0.0)
    for p in m.points[base:]:
        p += d
    for k in range(5):                                                 # the steps, a rail, nets hung to dry
        block(m, 1.0, lift - 0.12 - (k + 1) * 0.29, HD + 1.42 + k * 0.28, 1.1, 0.08, 0.3, R["stone"], R["stonelight"])
    for x0, x1 in ((-HW - 0.1, 0.35),):
        timber(m, (x0, lift + 0.85, HD + 1.05), (x1, lift + 0.85, HD + 1.05), 0.08, 0.08, R["beamlight"])
        for k in range(4):
            x = x0 + (x1 - x0) * k / 3; timber(m, (x, lift, HD + 1.05), (x, lift + 0.9, HD + 1.05), 0.09, 0.09, R["beam"])
    return done(m)


def stone(kind):
    """0 the high ground's: dressed stone, slates, a low wing; 1 the Greywyrd's: the same people's work, taller, a crooked spire of a roof"""
    m = part(HOUSE, 30); R = m.role; rnd = random.Random(85 + kind); yr = YR if kind == 0 else 5.75; foot(m, rnd); walls(m, R["walldark"], Y0, Y1, yr)
    for side, L in ((0, HW * 2), (1, HD * 2), (2, HD * 2), (3, HW * 2)):
        for row in range(5):
            y = Y0 + row * (Y1 - Y0) / 5; x = -L / 2 + (0.0 if row % 2 else -0.02); h = (Y1 - Y0) / 5
            while x < L / 2 - 0.06:
                w = min(rnd.uniform(0.75, 1.3), L / 2 - x); w = L / 2 - x if L / 2 - x - w < 0.36 else w; c = x + w / 2; end = x < -L / 2 + 0.05 or x + w > L / 2 - 0.05; t = 0.14 if end else rnd.uniform(0.05, 0.11)
                p = {0: (c, HD), 3: (c, -HD), 1: (HW, c), 2: (-HW, c)}[side]; q = (w - 0.035, t) if side in (0, 3) else (t, w - 0.035)
                block(m, p[0], y + 0.015, p[1], q[0], h - 0.03, q[1], R["stonelight"] if end else R["wall"] if rnd.random() < 0.65 else R["walllight"], None, (0.9, 1.04)); x += w
    dx = 0.0 if kind else 1.05; door(m, dx, arch=True)
    for x in ((-1.55, 1.55) if kind else (-1.55, -0.3)):
        window(m, x, 1.85, z=HD + 0.07, w=0.33, h=0.5, box=False, shut=kind == 0 and x < -1)
    for s in (-1, 1):
        window(m, 0.0, 1.9, side=s, w=0.34, box=False, shut=False, off=0.07); window(m, 0.0, 3.6, side=s, w=0.2, h=0.26, box=False, shut=False)
    lantern(m, dx - 0.88, HD + 0.04); roof(m, rnd, [R["roof"], R["roofdark"], R["rooflight"]], Y1, yr, rows=8, sag=0.04 if kind == 0 else 0.0, over=0.36, gable=0.26); chimney(m, rnd, 1.35, -0.8, 6.05 + (0.4 if kind else 0))
    if kind:                                                           # a finial at each end of the ridge, and lights set in the stone
        for s in (-1, 1):
            m.tube([(s * (HW + 0.2), yr, 0), (s * (HW + 0.24), yr + 0.42, 0.03), (s * (HW + 0.12), yr + 0.8, -0.03)], [0.1, 0.06, 0], 5, R["beamlight"], "j", up=(0, 0, 1), tail=False); m.gem((s * (HW + 0.24), yr + 0.45, 0.03), 0.12, R["lit"], "j", tall=1.5)
    return done(m)


def kiln():
    """The burnt land's: boards charred against the fire, iron over them, a forge's hood for a chimney"""
    m = part(HOUSE, 30); R = m.role; rnd = random.Random(97); foot(m, rnd, 0.62); walls(m, R["walldark"], 0.6)
    for s in (-1, 1):
        for k in range(9):
            block(m, -HW + 0.28 + k * 0.555, 0.6, s * (HD + 0.03), 0.52, Y1 - 0.6, 0.08, R["wall"] if k % 3 else R["walllight"], None, (0.8, 0.95 + 0.1 * rnd.random()))
        for k in range(8):
            z = -HD + 0.26 + k * 0.525; block(m, s * (HW + 0.03), 0.6, z, 0.08, Y1 - 0.6 + max(0, (YR - 0.35 - Y1) * (1 - abs(z) / HD) - 0.1), 0.49, R["wall"] if k % 2 else R["walllight"], None, (0.8, 0.95))
        for y in (1.0, 2.66):                                          # iron straps, bolted
            timber(m, (-HW - 0.1, y, s * (HD + 0.09)), (HW + 0.1, y, s * (HD + 0.09)), 0.13, 0.05, R["metal"]); timber(m, (s * (HW + 0.09), y, -HD - 0.1), (s * (HW + 0.09), y, HD + 0.1), 0.13, 0.05, R["metal"])
            for k in range(4):
                m.gem((-HW + 0.5 + k * 1.33, y, s * (HD + 0.12)), 0.045, R["stonelight"], "j")
        for sz in (-1, 1):
            timber(m, (s * HW, 0.5, sz * HD), (s * HW, Y1 + 0.06, sz * HD), 0.32, 0.32, R["beam"])
        window(m, 0.0, 1.85, side=s, w=0.34, h=0.36, box=False, shut=True, off=0.08)
    door(m, 0.0, 0.62, HD + 0.06); window(m, -1.55, 1.85, z=HD + 0.08, w=0.34, h=0.36, box=False); window(m, 1.55, 1.85, z=HD + 0.08, w=0.34, h=0.36, box=False); lantern(m, 0.88, HD + 0.08)
    roof(m, rnd, [R["roof"], R["roofdark"], R["rooflight"]], rows=5, sag=0.0, over=0.4, gable=0.3)
    m.tube([(1.35, 3.2, -0.8), (1.35, 5.4, -0.8), (1.35, 5.5, -0.8), (1.35, 5.95, -0.8), (1.35, 6.2, -0.8), (1.35, 6.25, -0.8)], [0.52, 0.42, 0.5, 0.3, 0.3, 0.38], 8, [R["stone"], R["metal"], R["metal"], R["metal"], R["metal"]], "j", up=(0, 0, 1), tail=False, tip=R["dark"], paint=[0.8, 1, 1.1, 1, 1, 1.1])
    return done(m)


MAKE = {"wfir1": lambda: fir(1), "wfir2": lambda: fir(2), "wbirch1": lambda: birch(1), "wbirch2": lambda: birch(2), "wrowan1": lambda: rowan(1), "wrowan2": lambda: rowan(2), "wblack1": lambda: blackthorn(1), "wblack2": lambda: blackthorn(2),
        "wiron1": lambda: ironbark(1), "wiron2": lambda: ironbark(2), "wwyrd1": lambda: wyrdwood(1), "wwyrd2": lambda: wyrdwood(2),
        "hcot0": lambda: cottage(0), "hcot1": lambda: cottage(1), "hcot2": lambda: cottage(2), "hlogs": logs, "hstilts": stilts, "hstone0": lambda: stone(0), "hstone1": lambda: stone(1), "hkiln": kiln}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        m = MAKE[name](); m.save(os.path.join(os.path.abspath(out), name + ".json"), ground=True)
        if m.clumps:
            print("CLUMPS", name, json.dumps(m.clumps, separators=(",", ":")))   # (where its leaves are, for the shadow it throws: CLUMPS in the game)
