"""Kharrow's powers in the lairs, made in Blender: the Wyrm and the Devourer whole, with their shapes; the others as parts on
the skeleton's joints, as its people are (wyrd_people.py: the same roles, the same joints).

    blender -b --factory-startup -P tools/blender/wyrd_keepers.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/wyrd_keepers.json --into deploy/sofa-box/games/wyrd/index.html
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_kit import Model, Vector
from wyrd_people import U, done, part, rings

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
TAU = 2 * math.pi


def grounded(m):
    """nothing of it under the floor: what would be lies on it"""
    for k, P in m.shapes.items():
        for q in P:
            q.y = max(q.y, 0.004) if k != "idle0" else q.y
    return m


# ---------------------------------------------------------------- the Devourer (and the Ironback, which is ridden)
def beetle():
    """As tall as its horn: a shield over its shoulders, two wing cases over a back full of spores, jaws like sickles"""
    m = Model(crease=46)
    shell, ridge, dark, joint, under, spore, eyes, horn = (m.colour(0x3f4f46), m.colour(0x63786a), m.colour(0x28302c), m.colour(0x77806c), m.colour(0x566048), m.colour(0xacff71, 127), m.colour(0xe4ff8a, 127), m.colour(0xe0dcc6))
    m.joint("body", None, (0, 0.36, -0.05)); m.joint("front", "body", (0, 0.42, 0.12)); m.joint("head", "front", (0, 0.42, 0.42))
    for s in (-1, 1):
        m.joint(f"case{s}", "body", (s * 0.1, 0.66, 0.06)); m.joint(f"jaw{s}", "head", (s * 0.09, 0.35, 0.58))
    # underneath: a soft back in rolls, the spores on it seen when the cases open
    zs = [0.16, 0.06, -0.08, -0.24, -0.4, -0.55, -0.68]
    m.tube([(0, 0.4 - 0.02 * i, z) for i, z in enumerate(zs)], [(0.2, 0.2), (0.27, 0.24), (0.3, 0.26), (0.31, 0.26), (0.28, 0.23), (0.19, 0.17), 0], 10, lambda b, k: under if k in (1, 2, 3, 4) else dark, "body", tail=False,
           paint=[0.7, 0.9, 1, 1.05, 1, 1, 1])
    for i, (x, z, r) in enumerate(((0.0, -0.08, 0.06), (0.12, -0.16, 0.075), (-0.12, -0.18, 0.07), (0.02, -0.29, 0.085), (0.14, -0.36, 0.06), (-0.12, -0.38, 0.07), (0.0, -0.48, 0.055))):
        m.gem((x, 0.4 + 0.235 * math.cos(x * 2.6) - 0.0 - max(0, -z - 0.3) * 0.25, z), r, spore, "body", tall=0.8)
    # the wing cases: each half a dome, ribbed, its rim dark; thin, so their insides show when they lift
    W = [0.2, 0.315, 0.365, 0.375, 0.35, 0.27, 0.1]; H = [0.27, 0.355, 0.385, 0.38, 0.33, 0.235, 0.08]; V = [0, 0.26, 0.52, 0.8, 1.1, 1.42, 1.72]
    for s in (-1, 1):
        j = f"case{s}"; G = []; I = []
        for i in range(7):
            z = 0.1 - 0.83 * i / 6; row, inn = [], []
            for q, v in enumerate(V):
                lift = 0.012 if q in (1, 3) else 0.0                   # (two ribs run its length)
                at = lambda k: (s * (0.008 + (W[i] + lift) * k * math.sin(v)), 0.37 + (H[i] + lift) * k * math.cos(v), z)
                row.append(m.point(at(1.0), j, 1.1 if q in (1, 3) else 0.92 if q in (0, 6) else 1.0)); inn.append(m.point(at(0.94), j, 0.7))
            G.append(row); I.append(inn)
        for i in range(6):
            for q in range(6):
                c = dark if q == 5 or i == 5 else ridge if q == 0 or (q in (1, 2) and i in (0,)) else shell
                m.quad(G[i][q], G[i][q + 1], G[i + 1][q + 1], G[i + 1][q], c, (0, 0.3, 0.1 - 0.83 * (i + 0.5) / 6)); far = (s * 9 * math.sin(V[q]), 0.3 + 9 * math.cos(V[q]), -0.3); m.quad(I[i][q], I[i][q + 1], I[i + 1][q + 1], I[i + 1][q], under, far)
        for q in range(6):                                             # (their edges, front and back)
            m.quad(G[0][q], G[0][q + 1], I[0][q + 1], I[0][q], dark, (0, 0.4, -0.5))
        for i in range(6):
            m.quad(G[i][6], G[i + 1][6], I[i + 1][6], I[i][6], dark, (0, 2, -0.3)); m.quad(G[i][0], G[i + 1][0], I[i + 1][0], I[i][0], dark, (s * 2, 0.6, -0.3))
        for i, v, r in ((2, 0.66, 0.04), (3, 0.95, 0.034), (4, 0.62, 0.03)):   # marks of light through the shell
            z = 0.1 - 0.83 * (i + 0.45) / 6; m.gem((s * (W[i] + 0.004) * math.sin(v), 0.37 + (H[i] + 0.004) * math.cos(v), z), r, spore, j, tall=0.55, wide=0.7)
    # the shield over the shoulders: broad, with a flared rim and three points
    m.tube([(0, 0.46, 0.05), (0, 0.48, 0.12), (0, 0.47, 0.26), (0, 0.44, 0.39), (0, 0.42, 0.44)], [(0.27, 0.27), (0.33, 0.29), (0.31, 0.24), (0.22, 0.17), (0.17, 0.13)], 12, lambda b, k: ridge if b == 0 or k in (2, 3) else dark if k in (7, 8, 9, 10) else shell, "front",
           tail=None, tip=None, paint=[1.05, 1.08, 1.0, 0.95, 0.85])
    for x, y, z, tip in ((-0.24, 0.62, 0.2, (-0.36, 0.74, 0.3)), (0.24, 0.62, 0.2, (0.36, 0.74, 0.3)), (0, 0.72, 0.2, (0, 0.86, 0.28))):
        m.tube([(x * 0.9, y - 0.03, z - 0.02), ((x + tip[0]) / 2, (y + tip[1]) / 2, z + 0.03), tip], [(0.055, 0.06), 0.035, 0], 5, [ridge, horn], "front", tail=False, paint=[0.85, 1, 1.1])
    # the head low between them: a plated brow, four eyes, the long horn forked at its tip
    m.tube([(0, 0.4, 0.38), (0, 0.41, 0.48), (0, 0.39, 0.58), (0, 0.36, 0.65)], [(0.15, 0.11), (0.17, 0.115), (0.14, 0.09), (0.07, 0.05)], 8, lambda b, k: ridge if k in (1, 2) else dark if k in (5, 6) else shell, "head", tail=False)
    m.tube([(0, 0.46, 0.5), (0, 0.55, 0.62), (0, 0.68, 0.72), (0, 0.82, 0.76), (0, 0.9, 0.755)], [(0.075, 0.07), 0.056, 0.044, 0.036, (0.03, 0.026)], 6, [shell, ridge, horn, horn], "head", tail=False, tip=None, paint=[0.85, 0.95, 1, 1.05, 1.1])
    for s in (-1, 1):
        m.tube([(s * 0.01, 0.87, 0.755), (s * 0.055, 0.94, 0.76), (s * 0.085, 1.0, 0.79)], [0.028, 0.02, 0], 5, horn, "head", tail=False)
        m.gem((s * 0.13, 0.43, 0.56), 0.034, eyes, "head"); m.gem((s * 0.155, 0.405, 0.49), 0.024, eyes, "head")
        # a jaw: out, round and in to a point, a tooth on its inner side
        m.tube([(s * 0.08, 0.355, 0.56), (s * 0.19, 0.33, 0.66), (s * 0.2, 0.31, 0.8), (s * 0.1, 0.3, 0.92), (s * 0.02, 0.295, 0.95)], [(0.05, 0.045), (0.052, 0.04), (0.042, 0.034), (0.026, 0.022), 0], 6, [dark, horn, horn, horn], f"jaw{s}", tail=False, paint=[0.8, 0.95, 1, 1.05, 1.1])
        m.tube([(s * 0.17, 0.315, 0.79), (s * 0.085, 0.31, 0.8)], [(0.03, 0.024), 0], 4, horn, f"jaw{s}", tail=False)
        m.tube([(s * 0.1, 0.45, 0.58), (s * 0.22, 0.53, 0.7), (s * 0.34, 0.5, 0.84)], [0.016, 0.012, 0.006], 4, joint, "head", tail=False)   # (feelers)
    LEGS = []
    for s in (-1, 1):
        for i, (z0, yaw, j) in enumerate(((0.26, 0.85, "front"), (0.0, 0.05, "body"), (-0.26, -0.7, "body"))):
            way = Vector((math.cos(yaw) * s, 0, math.sin(yaw))); hip = Vector((s * 0.2, 0.33, z0)); knee = hip + way * 0.24 + Vector((0, 0.15, 0)); foot = hip + way * 0.42; foot.y = 0.02
            a, b = f"thigh{s}{i}", f"shin{s}{i}"; m.joint(a, j, hip); m.joint(b, a, knee)
            m.tube([hip, hip.lerp(knee, 0.55) + Vector((0, 0.03, 0)), knee], [0.05, (0.062, 0.07), 0.04], 6, [shell, ridge], a, tail=False, tip=None, paint=[0.8, 1, 1.08])
            m.tube([knee, knee.lerp(foot, 0.35) + way * 0.03, foot, foot + way * 0.09 + Vector((0, -0.02, 0))], [0.038, 0.05, 0.026, 0], 6, [ridge, dark, joint], b, tail=False)
            m.tube([knee.lerp(foot, 0.3) + way * 0.03, knee.lerp(foot, 0.35) + way * 0.13 + Vector((0, 0.05, 0))], [0.03, 0], 4, horn, b, tail=False)   # (a spur)
            LEGS.append((s, i, a, b, way.cross(Vector(Y))))

    def pose(legs, case=0.0, jaw=0.1, head=0.0, **more):               # legs(side, which) → (swing, lift, how far the knee opens)
        p = {f"jaw{s}": {"turn": [(Y, s * jaw)]} for s in (-1, 1)}; p["head"] = {"turn": [(X, head)]}
        for s in (-1, 1):
            p[f"case{s}"] = {"turn": [(X, case * 0.62), (Z, s * case * 0.5), (Y, -s * case * 0.6)]}
        for s, i, a, b, k in LEGS:
            swing, lift, open_ = legs(s, i); p[a] = {"turn": [(k, lift), (Y, swing * -s)]}; p[b] = {"turn": [(k, open_)]}
        for k, v in more.items():
            q = p.setdefault(k, {}); q["turn"] = q.get("turn", []) + v.get("turn", []); q.update({a: b for a, b in v.items() if a != "turn"})
        return p

    def stride(at):                                                    # three down, three carried forward
        def f(s, i):
            ph = at + (0.5 if (i + (s > 0)) % 2 else 0); return (0.34 * math.cos(ph * TAU), 0.3 * max(0, -math.sin(ph * TAU)), -0.16 * max(0, -math.sin(ph * TAU)))
        return f
    still = lambda s, i: (0, 0, 0)
    m.shape("idle0", pose(still)); m.shape("idle1", pose(lambda s, i: (0, 0.04, -0.04), 0.05, 0.22, 0.05, body={"move": (0, -0.018, 0)}))
    for n in range(4):
        m.shape(f"walk{n}", pose(stride(n / 4), 0.02, 0.14, 0.04 * (n % 2), body={"move": (0, 0.014 * (n % 2), 0), "turn": [(Z, 0.045 * (1 - n if n % 2 == 0 else 0))]}))
    rear = lambda s, i: ((0.1, 0.5, -0.5) if i == 0 else (0.0, 0.14, -0.05) if i == 1 else (0.1, 0.24, -0.2))
    m.shape("wind", pose(rear, 0.12, 0.55, -0.25, body={"turn": [(X, -0.34)], "move": (0, 0.07, -0.1)}, front={"turn": [(X, -0.16)]}))
    m.shape("strike", pose(lambda s, i: (0.2 if i == 0 else -0.2, -0.05, 0.08), 0.0, -0.32, 0.3, body={"turn": [(X, 0.14)], "move": (0, -0.03, 0.17)}, front={"turn": [(X, 0.1)]}))
    m.shape("open", pose(lambda s, i: (0, 0.1, -0.08), 1.0, 0.4, 0.18, body={"turn": [(X, 0.1)], "move": (0, -0.04, 0)}))
    m.shape("hurt", pose(lambda s, i: (0.15 * s, 0.12, -0.1), 0.35, 0.45, -0.2, body={"turn": [(Z, 0.12), (X, -0.1)], "move": (0, -0.03, -0.06)}))
    m.shape("dead", pose(lambda s, i: (0.25 * (1 - i), 0.62, -1.0), 0.55, 0.5, 0.42, body={"turn": [(Z, 0.2), (X, 0.05)], "move": (0, -0.2, 0)}))
    return grounded(m)


# ---------------------------------------------------------------- the Drowned Wyrm
def wyrm():
    """Out of its own coils it stands up like a wave: a pale plated throat, fins down its back, a crowned head"""
    m = Model(crease=58)
    back, side, belly, fin, light, eyes, bone, gum = (m.colour(0x2c5560), m.colour(0x4d7f86), m.colour(0xb9c2a6), m.colour(0x3b8ea2), m.colour(0x75e9ff, 127), m.colour(0xffd86a, 127), m.colour(0xe6e0cc), m.colour(0x98475a))
    m.joint("base", None, (0, 0.06, 0))
    for i in range(6):
        m.joint(f"c{i}", "base", (0, 0.05, 0))
    N = [(0, 0.0, -0.17), (0, 0.15, -0.195), (0, 0.3, -0.215), (0, 0.44, -0.2), (0, 0.57, -0.145), (0, 0.69, -0.07), (0, 0.79, 0.005), (0, 0.85, 0.07)]
    for i, k in enumerate((1, 3, 4, 5)):
        m.joint(f"n{i}", "base" if i == 0 else f"n{i - 1}", N[k])
    m.joint("head", "n3", (0, 0.84, 0.05)); m.joint("jaw", "head", (0, 0.81, 0.11))
    # the coils: one great turn on the ground and a little more, drawing in under the neck, the tail's fin at the end
    K = 15; P, r, on = [], [], []
    for k in range(K):
        u = k / (K - 1); a = -math.pi / 2 - 0.5 - (1 - u) * TAU * 1.2; q = 0.335 - 0.16 * max(0, u - 0.62) / 0.38 - 0.05 * max(0, 0.2 - u) / 0.2
        th = 0.086 * min(1, (u + 0.02) / 0.42) ** 0.8; P.append((math.cos(a) * q, th * 0.92 + 0.075 * max(0, u - 0.74) / 0.26, math.sin(a) * q * 0.92)); r.append((th, th * 0.95) if k else 0); on.append(f"c{min(5, int(u * 6))}")
    m.tube(P, r, 9, lambda b, k: back if k in (1, 2, 3) else belly if k in (6, 7) else side, on, turn=0.17, tip=False, tail=False)
    for k in range(1, K - 2, 1):                                       # a low fin along the coils
        a, b = Vector(P[k]), Vector(P[k + 1]); h = 0.05 if k % 2 else 0.03
        q = [m.point(a + Vector((0, (r[k][1] if r[k] else 0) * 0.93, 0)), on[k], 0.9), m.point(b + Vector((0, r[k + 1][1] * 0.93, 0)), on[k + 1], 0.9), m.point(b + Vector((0, r[k + 1][1] + h, 0)), on[k + 1], 1.15)]; m.plate(q, fin)
    t = Vector(P[0]); way = (t - Vector(P[1])).normalized(); q = [m.point(Vector(P[1]), "c0", 0.9), m.point(t + way * 0.1 + Vector((0, 0.13, 0)), "c0", 1.15), m.point(t + way * 0.05 + Vector((0, 0.03, 0)), "c0"), m.point(t + way * 0.13 + Vector((0, -0.01, 0)), "c0", 1.15)]; m.plate(q, fin)
    # the neck: plated pale in front, dark behind
    R = [(0.09, 0.09), (0.1, 0.098), (0.097, 0.095), (0.09, 0.088), (0.08, 0.079), (0.07, 0.069), (0.061, 0.06), (0.056, 0.055)]
    J = ["base", {"base": 0.5, "n0": 0.5}, "n0", {"n0": 0.5, "n1": 0.5}, {"n1": 0.5, "n2": 0.5}, {"n2": 0.5, "n3": 0.5}, "n3", {"n3": 0.4, "head": 0.6}]
    m.tube(N, R, 10, lambda b, k: belly if k in (1, 2, 3) else back if k in (6, 7, 8) else side, J, up=U, tip=False, tail=False, paint=[0.75, 0.9, 1, 1, 1, 1.03, 1.05, 1])
    for i in range(1, 7):                                              # its plates: each a lip over the next, across the throat
        for f in (0.3, 0.8):
            if i == 6 and f > 0.5:
                continue
            c = Vector(N[i]).lerp(Vector(N[i + 1]), f); w = R[i][0] + (R[i + 1][0] - R[i][0]) * f; d = (Vector(N[i + 1]) - Vector(N[i])).normalized(); out = Vector((1, 0, 0)).cross(d); on_ = J[i] if f < 0.5 else J[i + 1]
            a = [m.point(c + out * w * 1.0 * math.cos(g) + Vector((w * math.sin(g), 0, 0)) + d * 0.03, on_, 0.75) for g in (-0.8, 0, 0.8)]; b = [m.point(c + out * (w * 1.13) * math.cos(g) + Vector((w * 1.1 * math.sin(g), 0, 0)) - d * (0.012 if g else 0.022), on_, 1.1) for g in (-0.8, 0, 0.8)]
            for g in (0, 1):
                m.quad(a[g], a[g + 1], b[g + 1], b[g], belly, c)
    # fins down its back, webbed, taller to the middle; lights down both sides
    def spine(i, f):
        c = Vector(N[i]).lerp(Vector(N[min(7, i + 1)]), f); w = R[i][1] + (R[min(7, i + 1)][1] - R[i][1]) * f; d = (Vector(N[min(7, i + 1)]) - Vector(N[max(0, i if i < 7 else 6)])).normalized(); return c, w, Vector((1, 0, 0)).cross(d) * -1, d
    tops, roots = [], []
    for i, f, h in ((1, 0.2, 0.05), (2, 0.0, 0.085), (2, 0.6, 0.11), (3, 0.2, 0.125), (3, 0.8, 0.125), (4, 0.4, 0.115), (5, 0.0, 0.1), (5, 0.6, 0.085), (6, 0.2, 0.07)):
        c, w, o, d = spine(i, f); j = J[i] if f < 0.5 else J[i + 1]; roots.append(m.point(c + o * w * 0.93, j, 0.85)); tops.append((m.point(c + o * (w + h) + d * 0.035, j, 1.15), m.point(c + o * (w + h * 0.55) + d * 0.06, j, 0.95)))
        for s in (-1, 1):
            if i in (2, 3, 4, 5):
                m.gem(c + Vector((s * w * 0.93, 0, 0)) + o * w * 0.3, 0.0135, light, j, wide=0.8)
    for i in range(len(roots) - 1):
        m.plate([roots[i], tops[i][0], tops[i][1], roots[i + 1]], fin)
    # the head: a long wedge under a crown of swept horns, a jaw that drops, webs at its cheeks
    m.tube([(0, 0.835, 0.03), (0, 0.865, 0.09), (0, 0.868, 0.17), (0, 0.848, 0.27), (0, 0.83, 0.35), (0, 0.818, 0.39)], [(0.058, 0.055), (0.084, 0.062), (0.08, 0.055), (0.055, 0.036), (0.046, 0.028), (0.022, 0.014)], 10,
           lambda b, k: back if k in (2, 3) else gum if k in (6, 7, 8) and b > 0 else side, "head", tail=False, turn=0)
    m.tube([(0, 0.812, 0.09), (0, 0.795, 0.17), (0, 0.79, 0.27), (0, 0.795, 0.345), (0, 0.8, 0.372)], [(0.066, 0.026), (0.062, 0.026), (0.044, 0.02), (0.034, 0.016), (0.014, 0.008)], 8, lambda b, k: gum if k in (1, 2) else belly, "jaw", tail=False)
    for s in (-1, 1):
        m.gem((s * 0.066, 0.885, 0.185), 0.018, eyes, "head"); m.tube([(s * 0.035, 0.915, 0.21), (s * 0.075, 0.913, 0.165), (s * 0.085, 0.905, 0.1)], [0.01, 0.017, 0.012], 4, back, "head", tail=False)   # (a brow over each)
        for a, b, c, w in (((0.045, 0.905, 0.1), (0.085, 0.965, 0.03), (0.1, 1.0, -0.07), 0.021), ((0.07, 0.875, 0.08), (0.125, 0.905, 0.01), (0.155, 0.905, -0.07), 0.017)):
            m.tube([(s * a[0], a[1], a[2]), (s * b[0], b[1], b[2]), (s * c[0], c[1], c[2])], [w, w * 0.7, 0], 5, bone, "head", tail=False, paint=[0.8, 1, 1.12])
        web = [m.point((s * 0.075, 0.855, 0.1), "head", 0.8), m.point((s * 0.17, 0.89, 0.0), "head", 1.12), m.point((s * 0.15, 0.835, -0.005), "head", 0.95), m.point((s * 0.165, 0.79, 0.02), "head", 1.12), m.point((s * 0.115, 0.765, 0.045), "head", 0.95), m.point((s * 0.062, 0.8, 0.1), "head", 0.8)]; m.plate(web, fin)
        for z, x, d, j, y in ((0.375, 0.022, 0.034, "head", 0.808), (0.335, 0.04, 0.045, "head", 0.808), (0.29, 0.046, 0.03, "head", 0.815), (0.24, 0.055, 0.026, "head", 0.82), (0.35, 0.026, -0.036, "jaw", 0.806), (0.3, 0.036, -0.028, "jaw", 0.806)):
            m.plate([m.point((s * x, y, z + 0.011), j), m.point((s * x, y, z - 0.011), j), m.point((s * x * 0.95, y - d, z + 0.002), j)], bone)
        m.tube([(s * 0.036, 0.825, 0.36), (s * 0.085, 0.8, 0.385), (s * 0.11, 0.74, 0.36)], [0.007, 0.006, 0], 4, fin, "head", tail=False)   # (barbels)

    def pose(neck=(0, 0, 0, 0), sway=(0, 0, 0, 0), head=0.0, jaw=0.08, ph=0.0, roll=0.02, flat=1.0, base=(0, 0, 0), turn=0.0, tilt=0.0):
        p = {"base": {"move": base, "turn": [(Y, turn)]}, "head": {"turn": [(X, head), (Y, -sum(sway) * 0.5)]}, "jaw": {"turn": [(X, jaw)]}}
        for i in range(4):
            p[f"n{i}"] = {"turn": [(Z, sway[i] * 0.6 + tilt * (1 if i == 0 else 0)), (X, neck[i]), (Y, sway[i] * 0.4)]}
        for i in range(6):                                             # a wave that runs round the coils
            a = ph * TAU - i * 1.1; g = (i - 0.5) / 6 * TAU; p[f"c{i}"] = {"move": (math.cos(g) * roll * 0.6 * math.cos(a), max(0, roll * math.sin(a)) * (1 if i < 5 else 0.3), math.sin(g) * roll * 0.6 * math.cos(a)), "size": (1.0, flat, 1.0)}
        return p
    m.shape("idle0", pose()); m.shape("idle1", pose((0.05, -0.05, 0.07, 0.0), (0.06, 0.07, 0.05, 0.0), 0.02, 0.2, 0.35))
    for n in range(4):
        a = n / 4 * TAU; w = lambda i: 0.17 * math.sin(a - i * 0.9); m.shape(f"walk{n}", pose((0.16, 0.03, -0.05, 0.03), tuple(w(i) for i in range(4)), 0.0, 0.12, n / 4, 0.05))
    m.shape("wind", pose((-0.42, -0.24, 0.34, 0.4), (0, 0, 0, 0), 0.08, 0.72, 0.1)); m.shape("strike", pose((0.72, 0.5, 0.18, -0.3), (0, 0, 0, 0), -0.72, 0.5, 0.6, 0.03, base=(0, 0, 0.04)))
    m.shape("spit", pose((0.2, 0.12, -0.05, -0.02), (0, 0, 0, 0), -0.12, 0.85, 0.3)); m.shape("sweep0", pose((0.75, 0.42, 0.1, -0.2), (0.35, 0.3, 0.3, 0.2), -0.5, 0.25, 0.2, turn=-1.5)); m.shape("sweep1", pose((0.82, 0.45, 0.1, -0.2), (-0.35, -0.3, -0.3, -0.2), -0.5, 0.3, 0.7, turn=1.5))
    m.shape("dive", pose((0.5, 0.75, 0.75, 0.55), (0, 0, 0, 0), 0.45, 0.06, 0.4, 0.06)); m.shape("hurt", pose((-0.25, -0.15, 0.1, 0.0), (0.2, 0.26, 0.2, 0.1), -0.25, 0.65, 0.5, 0.04))
    m.shape("dead", pose((0.98, 0.42, 0.14, -0.06), (0.2, 0.24, 0.12, 0.05), 0.02, 0.5, 0.0, 0.0, 0.8))
    return grounded(m)


# ---------------------------------------------------------------- the Furnace Golem and the Rust Colossus: a machine of
# riveted plate round a fire, each part built as broad as a golem is (bulk 1.7); the game widens it for the Colossus
def studs(m, at, n, col, r=0.016):
    for k in range(n):
        m.gem(at(k / max(1, n - 1)), r, col, "j", tall=0.8)


def gtrunk():
    """A boiler for a chest: three belts of plate, a grate in front with the fire behind it, a collar of iron"""
    m = part(38); R = m.role; n = 12
    rings(m, [(-0.1, 0.19, 0.17), (-0.02, 0.235, 0.2), (0.02, 0.265, 0.225), (0.09, 0.29, 0.245), (0.1, 0.275, 0.232), (0.3, 0.35, 0.28), (0.31, 0.368, 0.296), (0.38, 0.372, 0.298), (0.39, 0.352, 0.28), (0.49, 0.31, 0.24), (0.56, 0.2, 0.17), (0.575, 0.15, 0.14)], n,
          [R["clothdark"], R["clothdark"], R["platelight"], R["platelight"], R["plate"], R["platelight"], R["platelight"], R["platelight"], R["plate"], R["plate"], R["platedark"]], turn=math.pi / 12, tail=None, tip=R["platedark"], paint=[0.75, 0.9, 1, 1.03, 0.85, 1, 1.05, 1.05, 0.9, 1.05, 0.95, 0.8])
    # the grate: a frame standing out, the fire, four bars
    fr = [(-0.15, 0.11), (0.15, 0.11), (0.17, 0.2), (0.12, 0.31), (-0.12, 0.31), (-0.17, 0.2)]; z0 = lambda y: 0.262 + (y - 0.1) * 0.2
    c = (0, 0.2, -1); out = [m.point((x * 1.16, 0.205 + (y - 0.205) * 1.2, z0(y) + 0.0), "j", 0.9) for x, y in fr]; lip = [m.point((x * 1.12, 0.205 + (y - 0.205) * 1.16, z0(y) + 0.045), "j", 1.12) for x, y in fr]; inn = [m.point((x, y, z0(y) + 0.045), "j", 1.05) for x, y in fr]; deep = [m.point((x * 0.97, y, z0(y) + 0.012), "j", 0.9) for x, y in fr]
    for k in range(6):
        q = (k + 1) % 6; far = (fr[k][0] + fr[q][0], (fr[k][1] + fr[q][1]) - 0.41, 0)
        m.quad(out[k], out[q], lip[q], lip[k], R["platedark"], (0, 0.2, 0.28)); m.quad(lip[k], lip[q], inn[q], inn[k], R["platelight"], c); m.quad(inn[k], inn[q], deep[q], deep[k], R["platedark"], (far[0] * 9, 0.2 + far[1] * 9, 0.28))
    for k in range(1, 5):
        m.tri(deep[0], deep[k], deep[k + 1], R["lit"], c)
    for x in (-0.09, -0.03, 0.03, 0.09):
        m.tube([(x, 0.1, z0(0.1) + 0.034), (x, 0.32, z0(0.32) + 0.034)], [0.011, 0.011], 4, R["platedark"], "j", up=U, tip=False, tail=False)
    for s in (-1, 1):                                                  # seams with fire in them, round the sides and behind; the rivets of the belts
        for g in (0.5, 1.35):
            a = [(math.cos(-g) * s, math.sin(-g))]; ca, sa = math.cos(0.15 - g * 0.6), math.sin(0.15 - g * 0.6); q = [m.point((s * ca * w, y, sa * d), "j") for y, w, d in ((0.14, 0.302, 0.253), (0.27, 0.352, 0.284))]; q += [m.point((s * math.cos(0.22 - g * 0.6) * w, y, math.sin(0.22 - g * 0.6) * d), "j") for y, w, d in ((0.26, 0.348, 0.282), (0.16, 0.306, 0.256))]; m.quad(*q, R["lit"], (0, 0.2, 0))
    ring = lambda y, w, d, a0, a1: (lambda u: (math.cos(a0 + (a1 - a0) * u) * w, y, math.sin(a0 + (a1 - a0) * u) * d))
    studs(m, ring(0.345, 0.372, 0.3, 0.35, math.pi - 0.35), 7, R["metal"]); studs(m, ring(0.055, 0.279, 0.236, 0.25, math.pi - 0.25), 5, R["metal"], 0.013)
    return done(m)


def gpipes():
    """On its back and shoulders: two chimneys with a glow in their mouths, a valve wheel, two great caps over the arms"""
    m = part(40); R = m.role
    for s in (-1, 1):
        m.tube([(s * 0.15, 0.2, -0.24), (s * 0.16, 0.42, -0.31), (s * 0.175, 0.72, -0.32), (s * 0.175, 0.78, -0.32), (s * 0.175, 0.785, -0.32), (s * 0.175, 0.86, -0.32), (s * 0.175, 0.865, -0.32), (s * 0.175, 0.8, -0.32)], [0.062, 0.068, 0.062, 0.062, 0.084, 0.084, 0.06, 0.058], 8,
               [R["platedark"], R["plate"], R["plate"], R["platelight"], R["platelight"], R["platelight"], R["platedark"]], "j", up=U, tail=False, tip=R["lit"], paint=[0.8, 0.95, 1, 1, 1.1, 1.1, 1, 0.9])
        # the cap over an arm: a low dome of plate, its edge turned out, cracked with fire
        c = Vector((s * 0.37, 0.4, 0)); out = Vector((s * 0.75, 0.66, 0)).normalized(); side = Vector((0, 0, 1)); along = out.cross(side)
        rows = [(-0.09, 0.185), (-0.085, 0.205), (-0.05, 0.2), (-0.045, 0.18), (0.04, 0.145), (0.095, 0.07)]
        G = [[m.point(c + out * h + (side * math.cos(TAU * k / 9) * 1.08 + along * math.sin(TAU * k / 9)) * w, "j", [0.8, 1.05, 1.1, 0.85, 1.05, 1.1][i]) for k in range(9)] for i, (h, w) in enumerate(rows)]
        for i in range(5):
            for k in range(9):
                q = (k + 1) % 9; m.quad(G[i][k], G[i][q], G[i + 1][q], G[i + 1][k], R["platelight"] if i < 3 else R["plate"], c - out * 0.3)
        top = m.point(c + out * 0.115, "j", 1.1)
        for k in range(9):
            m.tri(G[5][k], G[5][(k + 1) % 9], top, R["platelight"], c - out * 0.3)
        for k in (0, 2, 4, 6, 8):
            a = TAU * (k + 0.5) / 9; m.gem(c + out * -0.066 + (side * math.cos(a) * 1.08 + along * math.sin(a)) * 0.2, 0.015, R["metal"], "j")
        q = [m.point(c + out * h + (side * z + along * x) * 1.0, "j") for h, z, x in ((0.028, 0.15, -0.02), (0.073, 0.105, 0.0), (0.105, 0.06, 0.028), (0.052, 0.13, 0.012))]; m.quad(*q, R["lit"], c - out * 0.3)
    return done(m)


def ghips():
    m = part(40); R = m.role
    rings(m, [(-0.13, 0.13, 0.13), (-0.08, 0.2, 0.17), (0.03, 0.225, 0.185), (0.035, 0.245, 0.2), (0.1, 0.24, 0.198), (0.105, 0.2, 0.17)], 10, [R["clothdark"], R["clothdark"], R["platelight"], R["platelight"], R["platedark"]], tail=None, paint=[0.7, 0.9, 1, 1.05, 1.1, 0.8], turn=math.pi / 10)
    for x, w in ((-0.14, 0.062), (0.0, 0.07), (0.14, 0.062)):          # hanging plates, before and behind
        for z in (1, -1):
            a = [m.point((x + sx * w, y, z * d), "j", pt) for sx, y, d, pt in ((-1, 0.03, 0.205, 0.95), (1, 0.03, 0.205, 0.95), (0.92, -0.17, 0.25, 1.05), (0, -0.21, 0.262, 1.1), (-0.92, -0.17, 0.25, 1.05))]; m.plate(a, R["plate"], R["platedark"])
    return done(m)


def ghead():
    """A low iron head sunk between the shoulders: a heavy brow, a slit of fire, a jaw like a shovel"""
    m = part(36); R = m.role
    m.tube([(0, 0.1, -0.19), (0, 0.11, -0.16), (0, 0.13, -0.02), (0, 0.12, 0.13), (0, 0.11, 0.155)], [(0.12, 0.1), (0.165, 0.14), (0.19, 0.155), (0.165, 0.13), (0.14, 0.1)], 8, lambda b, k: R["platelight"] if k in (1, 2) else R["plate"], "j", turn=math.pi / 8, tail=None, tip=R["platedark"], paint=[0.9, 1, 1.05, 1, 0.8])
    m.tube([(-0.17, 0.2, 0.09), (-0.1, 0.205, 0.175), (0.1, 0.205, 0.175), (0.17, 0.2, 0.09)], [(0.03, 0.034), (0.036, 0.04), (0.036, 0.04), (0.03, 0.034)], 6, R["platelight"], "j", tip=None, tail=None, paint=[0.95, 1.08, 1.08, 0.95])
    for s in (-1, 1):                                                  # the eyes: two slits; the grille of its mouth; bolts at the hinges
        q = [m.point((s * x, y, z), "j") for x, y, z in ((0.026, 0.126, 0.196), (0.115, 0.134, 0.182), (0.118, 0.166, 0.184), (0.026, 0.158, 0.2))]; m.quad(*q, R["lit"], (0, 0.15, 0)); m.gem((s * 0.19, 0.06, 0.03), 0.034, R["metal"], "j")
    m.tube([(0, 0.035, 0.0), (0, 0.025, 0.12), (0, 0.03, 0.2), (0, 0.045, 0.225)], [(0.17, 0.05), (0.165, 0.058), (0.13, 0.05), (0.11, 0.03)], 8, R["platedark"], "j", turn=math.pi / 8, tail=None)
    for x in (-0.075, -0.025, 0.025, 0.075):
        m.tube([(x, 0.05, 0.215), (x, 0.108, 0.186)], [0.012, 0.012], 4, R["platelight"], "j", up=U, tip=None, tail=False)
    return done(m)


def garm():
    m = part(40); R = m.role
    rings(m, [(0.04, 0.05, 0.05), (0.0, 0.085, 0.085), (-0.09, 0.09, 0.09), (-0.1, 0.066, 0.066), (-0.21, 0.062, 0.062), (-0.215, 0.09, 0.09), (-0.3, 0.09, 0.092), (-0.33, 0.05, 0.05)], 8, [R["platedark"], R["plate"], R["platedark"], R["metal"], R["platedark"], R["platelight"], R["platedark"]], turn=math.pi / 8, paint=[0.8, 1, 1, 0.75, 0.9, 1, 1.05, 0.8], tail=None)
    return done(m)


def gfore():
    """A forearm heavier than the arm above it: a sleeve of plate flared at the wrist, fire along its seam"""
    m = part(40); R = m.role
    rings(m, [(0.04, 0.05, 0.055), (0.0, 0.09, 0.098), (-0.06, 0.11, 0.12), (-0.065, 0.122, 0.132), (-0.1, 0.124, 0.134), (-0.105, 0.112, 0.122), (-0.25, 0.132, 0.142), (-0.256, 0.146, 0.156), (-0.295, 0.146, 0.156), (-0.3, 0.1, 0.11)], 10,
          [R["platedark"], R["plate"], R["platelight"], R["platelight"], R["platelight"], R["plate"], R["platelight"], R["platelight"], R["platedark"]], turn=math.pi / 10, paint=[0.8, 0.9, 1, 1, 1.05, 0.85, 1, 1.05, 1.08, 0.8], tail=None)
    for s in (-1, 1):
        q = [m.point((s * w, y, z), "j") for w, y, z in ((0.117, -0.125, 0.02), (0.129, -0.225, 0.03), (0.131, -0.235, -0.005), (0.119, -0.135, -0.012))]; m.quad(*q, R["lit"], (0, -0.18, 0))
    return done(m)


def ghand():
    """A fist like an anvil: a block of a palm, three thick fingers bent in, a thumb"""
    m = part(38); R = m.role
    rings(m, [(0.02, 0.07, 0.08), (-0.02, 0.1, 0.115), (-0.12, 0.105, 0.125), (-0.15, 0.085, 0.105)], 8, [R["platedark"], R["plate"], R["platedark"]], turn=math.pi / 8, tail=None, paint=[0.8, 1, 1.03, 0.9])
    for z in (-0.075, 0.0, 0.075):
        m.tube([(0.0, -0.12, z), (0.0, -0.21, z * 1.12), (0.0, -0.265, z * 1.0)], [(0.05, 0.034), (0.056, 0.036), (0.034, 0.028)], 6, [R["platelight"], R["plate"]], "j", up=U, tail=False, tip=None, paint=[0.9, 1.08, 1])
    m.tube([(0, -0.03, 0.11), (0.0, -0.1, 0.17), (0.0, -0.18, 0.15)], [0.036, 0.042, 0.026], 6, R["plate"], "j", up=(1, 0, 0), tail=False, tip=None)
    return done(m)


def gthigh():
    m = part(40); R = m.role
    rings(m, [(0.05, 0.08, 0.1), (-0.05, 0.105, 0.13), (-0.25, 0.108, 0.13), (-0.26, 0.086, 0.1), (-0.4, 0.08, 0.092), (-0.45, 0.07, 0.08)], 8, [R["platedark"], R["plate"], R["platelight"], R["platedark"], R["platedark"]], turn=math.pi / 8, paint=[0.7, 0.95, 1.05, 0.75, 0.9, 0.8])
    return done(m)


def gshin():
    m = part(40); R = m.role
    m.gem((0, 0.0, 0.09), 0.05, R["platelight"], "j")
    rings(m, [(0.05, 0.075, 0.09), (0.0, 0.1, 0.115, 0, 0.004), (-0.08, 0.095, 0.11), (-0.085, 0.112, 0.128), (-0.13, 0.114, 0.13), (-0.34, 0.135, 0.152), (-0.345, 0.146, 0.164), (-0.4, 0.148, 0.166), (-0.42, 0.11, 0.13)], 8,
          [R["platedark"], R["plate"], R["platelight"], R["platelight"], R["plate"], R["platelight"], R["platelight"], R["platedark"]], turn=math.pi / 8, paint=[0.8, 1, 0.85, 1, 1.03, 0.95, 1, 1.05, 0.8])
    return done(m)


def gfoot():
    m = part(38); R = m.role
    m.tube([(0, -0.01, -0.14), (0, -0.01, -0.12), (0, -0.005, 0.02), (0, -0.03, 0.14), (0, -0.042, 0.2)], [(0.1, 0.05), (0.13, 0.062), (0.14, 0.068), (0.145, 0.044), (0.12, 0.03)], 8, lambda b, k: R["platedark"] if k in (4, 5, 6, 7) else R["plate"], "j", turn=math.pi / 8, tail=None, tip=None, paint=[0.9, 1, 1, 1.05, 1.05])
    for x in (-0.075, 0.0, 0.075):
        m.tube([(x, -0.04, 0.18), (x, -0.05, 0.25)], [(0.034, 0.026), (0.022, 0.016)], 5, R["platelight"], "j", tail=False, tip=None)
    return done(m)


# ---------------------------------------------------------------- the armoured ones (the Warden, the Sovereign, the ash knights)
def kchest():
    """A breastplate over the trunk: a ridge down it, a gorget at the neck, three plates low on the belly"""
    m = part(40); R = m.role; n = 12
    rings(m, [(-0.05, 0.172, 0.13), (0.0, 0.186, 0.142), (0.005, 0.176, 0.134), (0.07, 0.19, 0.148), (0.075, 0.182, 0.14), (0.16, 0.208, 0.166), (0.3, 0.246, 0.186, 0, 0.004), (0.4, 0.246, 0.166), (0.47, 0.18, 0.13), (0.485, 0.14, 0.12)], n,
          lambda b, k: R["trim"] if b == 8 else R["platedark"] if b in (1, 3) else R["platelight"] if k in (2, 3) and b > 4 else R["plate"], tail=False, tip=False, turn=0, paint=[0.85, 1.05, 0.85, 1.05, 0.85, 0.98, 1.05, 1.08, 1.0, 1.05])
    m.tube([(0, 0.13, 0.166), (0, 0.29, 0.204), (0, 0.42, 0.176)], [(0.016, 0.012), (0.022, 0.016), (0.012, 0.01)], 4, R["trim"], "j", up=U, tip=None, tail=None)
    rings(m, [(0.47, 0.125, 0.118), (0.545, 0.118, 0.115, 0, 0.004), (0.55, 0.1, 0.098, 0, 0.004), (0.48, 0.085, 0.085)], 10, [R["plate"], R["trim"], R["platedark"]], paint=[0.8, 1.08, 1.1, 0.6], tail=False, tip=False)
    return done(m)


def kpads():
    """Two shoulders of three plates each, one over the next, a spike of a ridge on the uppermost"""
    m = part(40); R = m.role
    for s in (-1, 1):
        for i, (dx, y, w, d, tilt) in enumerate(((0.045, 0.3, 0.1, 0.125, 1.0), (0.02, 0.36, 0.115, 0.14, 0.85), (-0.02, 0.41, 0.128, 0.15, 0.65))):
            c = Vector((s * (0.235 + dx), y, 0)); out = Vector((s * math.sin(tilt), math.cos(tilt), 0)); al = Vector((s * math.cos(tilt), -math.sin(tilt), 0)); G = []
            for h, k, pt in ((-0.03, 1.0, 0.85), (-0.022, 1.05, 1.1), (0.0, 1.0, 1.0), (0.05, 0.62, 1.05)):
                G.append([m.point(c + out * h + al * math.cos(TAU * q / 8 + 0.39) * w * k + Vector((0, 0, math.sin(TAU * q / 8 + 0.39) * d * k)), "j", pt) for q in range(8)])
            top = m.point(c + out * 0.072, "j", 1.1)
            for b in range(3):
                for q in range(8):
                    e = (q + 1) % 8; m.quad(G[b][q], G[b][e], G[b + 1][e], G[b + 1][q], R["trim"] if b < 2 else R["plate"], c - out * 0.4)
            for q in range(8):
                m.tri(G[3][q], G[3][(q + 1) % 8], top, R["platelight"], c - out * 0.4)
        m.tube([(s * 0.2, 0.47, 0.07), (s * 0.235, 0.555, 0.0), (s * 0.2, 0.47, -0.08)], [(0.012, 0.02), (0.014, 0.036), (0.012, 0.02)], 4, R["platelight"], "j", tip=None, tail=None, paint=[0.9, 1.1, 0.9])
    return done(m)


def kvamb():
    """On a forearm: a sleeve of plate, its elbow winged"""
    m = part(40); R = m.role
    rings(m, [(0.05, 0.05, 0.054), (0.02, 0.072, 0.078), (-0.04, 0.07, 0.076), (-0.05, 0.062, 0.068), (-0.22, 0.054, 0.06), (-0.225, 0.066, 0.072), (-0.265, 0.07, 0.078), (-0.27, 0.05, 0.055)], 8, [R["platelight"], R["platelight"], R["platedark"], R["plate"], R["trim"], R["trim"], R["platedark"]], turn=math.pi / 8, tail=None, paint=[1, 1.05, 1, 0.85, 1, 1, 1.08, 0.8])
    a = [m.point(p, "j", c) for p, c in (((0.0, 0.04, -0.075), 0.9), ((0.0, 0.06, -0.15), 1.12), ((0.0, -0.04, -0.075), 0.9))]; m.plate(a, R["platelight"])
    return done(m)


def kgreave():
    """On a shin: a plate from the knee to the ankle, a point standing over the knee"""
    m = part(40); R = m.role
    m.tube([(0, -0.05, 0.075), (0, 0.02, 0.098), (0, 0.085, 0.092)], [(0.05, 0.02), (0.066, 0.032), 0], 6, [R["platelight"], R["trim"]], "j", up=U, tail=None, paint=[0.9, 1.05, 1.12])
    rings(m, [(-0.03, 0.072, 0.082), (-0.06, 0.08, 0.092), (-0.18, 0.082, 0.098, 0, -0.006), (-0.36, 0.066, 0.078), (-0.365, 0.076, 0.088), (-0.41, 0.078, 0.092, 0, 0.004), (-0.415, 0.06, 0.066)], 8, lambda b, k: R["trim"] if b in (3, 4) else R["platelight"] if k in (1, 2) else R["plate"], turn=0, paint=[0.8, 1.02, 1.05, 0.95, 1, 1.08, 0.8], tip=False, tail=False)
    return done(m)


def kfauld():
    """Under the belt: two rows of plates like a bell, and a cloth hung between the legs, torn at its foot"""
    m = part(42); R = m.role; n = 10
    rings(m, [(0.05, 0.176, 0.13), (0.06, 0.19, 0.142), (0.125, 0.186, 0.138), (0.13, 0.17, 0.124)], n, R["belt"], paint=[0.8, 1, 1.08, 0.9], tip=False, tail=False)
    for y0, y1, w0, w1 in ((0.07, -0.06, 0.18, 0.222), (-0.04, -0.17, 0.205, 0.252)):
        rings(m, [(y0, w0, w0 * 0.75), (y1, w1, w1 * 0.76), (y1 - 0.006, w1 * 0.94, w1 * 0.7)], n, [R["plate"], R["trim"]], paint=[0.8, 1.06, 0.7], turn=math.pi / n, tip=False, tail=False)
    for z, y1, k in ((1, -0.5, 1.0), (-1, -0.58, 1.1)):
        a = [m.point((x * k, y, z * d), "j", c) for x, y, d, c in ((-0.075, 0.05, 0.15, 0.85), (0.075, 0.05, 0.15, 0.85), (0.088, -0.25, 0.21, 1.02), (0.07, y1 + 0.05, 0.225, 1.1), (0.03, y1 + 0.1, 0.225, 1.05), (0.0, y1 - 0.02, 0.23, 1.12), (-0.045, y1 + 0.07, 0.225, 1.05), (-0.08, y1 + 0.02, 0.225, 1.1), (-0.088, -0.25, 0.21, 1.02))]; m.plate(a, R["cloth"], R["clothdark"])
    return done(m)


def helm_shell(m, R, eye=True):
    """A closed helm: a skull drawn to a ridge, a face plate with a slit and breaths, a guard down the neck"""
    m.tube([(0, 0.17, -0.185), (0, 0.18, -0.15), (0, 0.19, -0.02), (0, 0.175, 0.1), (0, 0.16, 0.16)], [(0.05, 0.06), (0.135, 0.125), (0.178, 0.165), (0.155, 0.15), (0.105, 0.12)], 10, lambda b, k: R["helm"], "j", tail=None, tip=R["helmdark"], turn=math.pi / 10 * 0, paint=[0.9, 1, 1.05, 1.02, 0.95])
    m.tube([(0, 0.1, -0.17), (0, 0.33, -0.12), (0, 0.375, 0.0), (0, 0.31, 0.13)], [(0.012, 0.02), (0.016, 0.026), (0.018, 0.03), (0.012, 0.02)], 4, R["trim"], "j", up=(1, 0, 0), tip=None, tail=None, paint=[0.9, 1, 1.12, 1])
    for s in (-1, 1):                                                  # each side of the face plate, meeting in a keel; the slit over it
        P = {"a": (0.0, 0.16, 0.215), "b": (s * 0.1, 0.15, 0.17), "c": (s * 0.165, 0.155, 0.05), "d": (s * 0.15, 0.03, 0.03), "e": (s * 0.085, -0.02, 0.13), "f": (0.0, -0.045, 0.185)}
        q = {k: m.point(v, "j", {"a": 1.12, "f": 0.95}.get(k, 1.0)) for k, v in P.items()}; c = (0, 0.08, 0)
        m.quad(q["a"], q["b"], q["e"], q["f"], R["helmdark"], c); m.quad(q["b"], q["c"], q["d"], q["e"], R["helm"], c)
        sl = [m.point(p, "j") for p in ((s * 0.012, 0.165, 0.2), (s * 0.1, 0.158, 0.168), (s * 0.108, 0.187, 0.16), (s * 0.012, 0.192, 0.192))]; m.quad(*sl, R["lit"] if eye else R["helmdark"], c)
        br = [m.point(p, "j", 1.1) for p in ((0, 0.2, 0.222), (s * 0.115, 0.188, 0.18), (s * 0.175, 0.19, 0.05), (s * 0.172, 0.235, 0.05), (s * 0.105, 0.245, 0.165), (0, 0.255, 0.2))]; m.quad(br[0], br[1], br[4], br[5], R["trim"], c); m.quad(br[1], br[2], br[3], br[4], R["trim"], c)
        for y in (0.05, 0.085):
            v = [m.point((s * x, y + dy, z), "j", 0.35) for x, dy, z in ((0.03, 0, 0.192), (0.062, 0.004, 0.17), (0.062, 0.016, 0.172), (0.03, 0.012, 0.194))]; m.quad(*v, R["helmdark"], c)
    rings(m, [(0.1, 0.165, 0.16, 0, -0.02), (0.02, 0.17, 0.165, 0, -0.025), (-0.05, 0.195, 0.185, 0, -0.035), (-0.055, 0.17, 0.16, 0, -0.035)], 10, lambda b, k: R["helm"] if k in (4, 5, 6, 7, 8, 9) else R["helmdark"], tip=False, tail=False, paint=[0.85, 0.95, 1.08, 0.6])


def khelm():
    """The Warden's, and the ash knights': closed, with two horns of iron swept back"""
    m = part(40); R = m.role; helm_shell(m, R)
    for s in (-1, 1):
        m.tube([(s * 0.14, 0.24, 0.02), (s * 0.22, 0.3, -0.02), (s * 0.27, 0.4, -0.09), (s * 0.265, 0.52, -0.15)], [0.036, 0.032, 0.022, 0], 6, [R["helmdark"], R["trim"], R["trim"]], "j", tail=False, paint=[0.8, 0.95, 1.05, 1.12])
    return done(m)


def kcrown():
    """The Sovereign's: the helm, and out of it a crown of seven burnt points with fire between them"""
    m = part(40); R = m.role; helm_shell(m, R)
    rings(m, [(0.235, 0.182, 0.178, 0, 0.0), (0.24, 0.198, 0.194), (0.285, 0.196, 0.192), (0.29, 0.172, 0.17)], 14, R["trim"], paint=[0.8, 1, 1.1, 0.8], tip=False, tail=False)
    for k in range(9):
        a = math.pi / 2 + (k - 4) * 0.62; h = 0.3 - 0.045 * abs(k - 4) * (0.75 if k % 2 else 1); c = Vector((math.cos(a) * 0.187, 0.27, math.sin(a) * 0.183)); o = Vector((math.cos(a), 0, math.sin(a)))
        m.tube([c, c + o * 0.03 + Vector((0, h * 0.55, -0.01)), c + o * 0.012 + Vector((0, h, -0.05))], [(0.034, 0.018), (0.022, 0.014), 0], 4, [R["helmdark"], R["trim"]], "j", up=tuple(o), tail=False, paint=[0.8, 1, 1.15])
        if k < 8:
            b = a + 0.31; m.gem((math.cos(b) * 0.198, 0.3, math.sin(b) * 0.194), 0.017, R["lit"], "j", tall=1.7)
    return done(m)


def kwings():
    """Wings of ash: a burnt arm of bone, nine long feathers a side in two rows, the ends of them alight"""
    m = part(44); R = m.role
    for s in (-1, 1):
        B = [(s * 0.07, 0.36, -0.16), (s * 0.34, 0.66, -0.3), (s * 0.72, 0.86, -0.34), (s * 1.02, 0.8, -0.3)]
        m.tube(B, [0.045, 0.04, 0.03, 0.014], 5, R["helmdark"], "j", tail=None, tip=None, paint=[0.8, 1, 1.08, 1.1])
        path = lambda u: Vector(B[int(min(2.999, u * 3))]).lerp(Vector(B[int(min(2.999, u * 3)) + 1]), u * 3 - int(min(2.999, u * 3)))
        for row, n, L0, L1, z in ((0, 9, 0.62, 1.02, 0.0), (1, 6, 0.34, 0.52, 0.03)):
            for k in range(n):
                u = 0.12 + 0.88 * k / (n - 1); r = path(u) + Vector((0, 0, z)); a = -1.75 + u * 1.75; L = L0 + (L1 - L0) * math.sin(min(1, u * 1.1) * 1.75) ** 2
                d = Vector((math.cos(a) * s, math.sin(a), -0.16 - 0.1 * (1 - u))).normalized(); w = Vector((-math.sin(a) * s, math.cos(a), 0)) * (0.058 if row == 0 else 0.05); f = 1.1 if k % 2 else 0.9
                p = [m.point(r - w * 0.4, "j", 0.7 * f), m.point(r + w * 0.4, "j", 0.7 * f), m.point(r + d * L * 0.55 + w, "j", f), m.point(r + d * L * 0.86 + w * 0.55, "j", 1.1 * f), m.point(r + d * L * 0.86 - w * 0.75, "j", 1.1 * f), m.point(r + d * L * 0.5 - w, "j", f)]
                m.plate(p, R["platedark"] if row == 0 else R["plate"], R["platedark"])
                if row == 0:
                    e = [m.point(r + d * L * 0.86 + w * 0.55, "j"), m.point(r + d * L * 1.0 - w * 0.05, "j"), m.point(r + d * L * 0.86 - w * 0.75, "j")]; m.plate(e, R["lit"])
    return done(m)


def bcrown():
    """The Bone Tyrant's crown, on a skull: a band of old iron, long points of bone leaning out, one broken"""
    m = part(44); R = m.role
    rings(m, [(0.225, 0.146, 0.142, 0, -0.02), (0.23, 0.16, 0.156, 0, -0.02), (0.28, 0.164, 0.16, 0, -0.022), (0.285, 0.14, 0.137, 0, -0.022)], 12, R["trim"], paint=[0.8, 1, 1.1, 0.7], tip=False, tail=False)
    for k in range(8):
        a = math.pi / 2 + k * TAU / 8; h = [0.27, 0.19, 0.24, 0.17, 0.25, 0.09, 0.23, 0.2][k]; o = Vector((math.cos(a), 0, math.sin(a))); c = Vector((o.x * 0.152, 0.265, o.z * 0.148 - 0.02))
        m.tube([c, c + o * 0.045 + Vector((0, h * 0.55, 0)), c + o * 0.05 + Vector((0, h, 0))], [(0.03, 0.02), (0.022, 0.016), 0 if k != 5 else 0.014], 5, R["bone"], "j", up=tuple(o), tail=False, tip=None, paint=[0.8, 1, 1.12])
    m.gem((0, 0.255, 0.146), 0.027, R["lit"], "j", tall=1.25)
    return done(m)


def krags():
    """What the dead kings wear: a mantle of fur and rag over the ribs, a long torn cloak behind"""
    m = part(50); R = m.role; n = 11
    rings(m, [(0.52, 0.1, 0.09), (0.5, 0.17, 0.13), (0.43, 0.27, 0.165), (0.36, 0.3, 0.17), (0.35, 0.26, 0.15)], n, lambda b, k: R["clothlight"] if (k + b) % 2 else R["cloth"], tip=False, tail=False, paint=[0.8, 1.05, 1.08, 1, 0.6])
    for k in range(n):                                                 # (its edge in tufts)
        a = TAU * k / n; b = a + TAU / n * 0.9; p = [m.point((math.cos(q) * 0.298, 0.365, math.sin(q) * 0.168), "j", 0.95) for q in (a, b)]; t = m.point((math.cos((a + b) / 2) * 0.33, 0.27 - 0.03 * (k % 2), math.sin((a + b) / 2) * 0.19), "j", 1.12); m.plate([p[0], p[1], t], R["clothlight"] if k % 2 else R["cloth"])
    G = []
    for i in range(5):                                                 # the cloak, in folds, longer at some of its points
        v = i / 4; row = []
        for k in range(8):
            u = k / 7 - 0.5; fold = 0.025 * (1 if k % 2 else -1) * (0.4 + v); y = 0.42 - 1.05 * v - (0.12 * v * [0.2, 1, 0.1, 0.8, 0.35, 1, 0, 0.7][k] if i == 4 else 0); row.append(m.point((u * (0.42 + 0.34 * v), y, -0.15 - 0.17 * v - 0.05 * math.cos(u * 3) + fold), "j", (1.08 if k % 2 else 0.84)))
        G.append(row)
    for i in range(4):
        for k in range(7):
            m.quad(G[i][k], G[i][k + 1], G[i + 1][k + 1], G[i + 1][k], R["cloth"], (0, 0, 5)); m.quad(G[i][k], G[i][k + 1], G[i + 1][k + 1], G[i + 1][k], R["clothdark"], (0, 0, -9))
    return done(m)


def tcrown():
    """The Thorn King's: briars wound twice round a skull and grown up into antlers, three blooms alight in them"""
    m = part(46); R = m.role
    for turn, y, r in ((0.0, 0.235, 0.15), (0.35, 0.265, 0.146)):
        q = [(math.cos(turn + TAU * k / 10) * r, y + 0.016 * math.sin(k * 2.1), math.sin(turn + TAU * k / 10) * r * 0.98 - 0.02) for k in range(11)]; m.tube(q, [0.017] * 11, 5, R["belt"], "j", tip=False, tail=False)
        for k in range(10):
            a = turn + TAU * (k + 0.5) / 10; o = Vector((math.cos(a), 0.45 if k % 2 else -0.15, math.sin(a))); c = Vector((math.cos(a) * r, y, math.sin(a) * r - 0.02)); m.tube([c, c + o * 0.055], [0.011, 0], 3, R["bonedark"], "j", tail=False)
    for s in (-1, 1):
        A = [Vector((s * 0.1, 0.25, -0.02)), Vector((s * 0.2, 0.4, -0.04)), Vector((s * 0.3, 0.52, -0.02)), Vector((s * 0.32, 0.7, 0.04))]
        m.tube(A, [0.028, 0.023, 0.018, 0], 5, [R["belt"], R["belt"], R["bonedark"]], "j", tail=False, paint=[0.8, 1, 1.05, 1.12])
        for i, d in ((1, (s * 0.02, 0.17, 0.09)), (2, (s * 0.15, 0.09, -0.04)), (1, (s * 0.15, 0.04, -0.06))):
            m.tube([A[i], A[i] + Vector(d) * 0.6 + Vector((0, 0.01, 0)), A[i] + Vector(d)], [0.017, 0.013, 0], 4, R["bonedark"], "j", tail=False)
    for c in ((0, 0.27, 0.14), (-0.21, 0.43, -0.02), (0.31, 0.55, -0.01)):   # (a bloom: five petals round a light)
        c = Vector(c); m.gem(c + Vector((0, 0, 0.02)), 0.018, R["lit"], "j")
        for k in range(5):
            a = TAU * k / 5; p = [m.point(c, "j", 0.7), m.point(c + Vector((math.cos(a - 0.45) * 0.045, math.sin(a - 0.45) * 0.045, 0.016)), "j", 1), m.point(c + Vector((math.cos(a) * 0.066, math.sin(a) * 0.066, 0.004)), "j", 1.12), m.point(c + Vector((math.cos(a + 0.45) * 0.045, math.sin(a + 0.45) * 0.045, 0.016)), "j", 1)]; m.plate(p, R["trim"])
    return done(m)


def kbriar():
    """Briars grown through a chest of ribs and over the shoulders, thorned, a bloom at the heart"""
    m = part(48); R = m.role
    for s, ph in ((1, 0.0), (-1, 1.9)):
        q = []
        for k in range(12):
            u = k / 11; a = ph + s * u * TAU * 1.35; w = 0.15 + 0.07 * math.sin(u * math.pi); q.append((math.cos(a) * w * 1.06, -0.08 + u * 0.52, math.sin(a) * w * 0.86 - 0.01))
        q.append((q[-1][0] * 1.5, 0.5, q[-1][2] - 0.02)); m.tube(q, [0.012] + [0.021] * 11 + [0], 5, R["belt"], "j", tip=False, tail=None)
        for k in range(1, 12):
            c = Vector(q[k]); o = Vector((c.x, 0.05 if k % 2 else -0.05, c.z)).normalized(); m.tube([c, c + o * 0.066], [0.013, 0], 3, R["bonedark"], "j", tail=False)
    for x, y, z, r in ((0.0, 0.27, 0.15, 0.07), (0.2, 0.44, 0.06, 0.05), (-0.19, 0.42, 0.07, 0.045)):
        c = Vector((x, y, z)); m.gem(c + Vector((0, 0, 0.022)), r * 0.32, R["lit"], "j")
        for k in range(6):
            a = TAU * k / 6; p = [m.point(c, "j", 0.65)] + [m.point(c + Vector((math.cos(a + g) * r * e, math.sin(a + g) * r * e, 0.02 * f)), "j", h) for g, e, f, h in ((-0.45, 0.72, 1, 1), (0, 1.05, 0.3, 1.12), (0.45, 0.72, 1, 1))]; m.plate(p, R["trim"])
    return done(m)


WHOLE = {"beetle": beetle, "wyrm": wyrm}
MAKE = {**WHOLE, "gtrunk": gtrunk, "gpipes": gpipes, "ghips": ghips, "ghead": ghead, "garm": garm, "gfore": gfore, "ghand": ghand, "gthigh": gthigh, "gshin": gshin, "gfoot": gfoot,
        "kchest": kchest, "kpads": kpads, "kvamb": kvamb, "kgreave": kgreave, "kfauld": kfauld, "khelm": khelm, "kcrown": kcrown, "kwings": kwings, "bcrown": bcrown, "krags": krags, "tcrown": tcrown, "kbriar": kbriar}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        MAKE[name]().save(os.path.join(os.path.abspath(out), name + ".json"), ground=name in WHOLE)
