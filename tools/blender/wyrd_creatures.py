"""Kharrow's creatures, made in Blender.

    blender -b --factory-startup -P tools/blender/wyrd_creatures.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/wyrd_creatures.json --into deploy/sofa-box/games/wyrd/index.html

Each has the shapes the game asks for by name: idle0 and idle1 (a breath), walk0 … walk3 (a stride, or a beat of the
wings), wind (gathering a blow), strike, hurt and dead.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_kit import Model, Vector

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def spider():
    """Low and wide: a ridged back marked with three threads of light, eight legs that arch over it"""
    m = Model(crease=62)
    shell, back, band, leg, knee, mark, eye, fang = (m.colour(0x6a5580), m.colour(0x7d6696), m.colour(0xa08cb8), m.colour(0x54465f),
                                                    m.colour(0x9d8aae), m.colour(0xc79bff, 127), m.colour(0xffb04a, 127), m.colour(0xe6d8c4))
    m.joint("body", None, (0, 0.44, 0.05)); m.joint("tail", "body", (0, 0.46, -0.1)); m.joint("head", "body", (0, 0.42, 0.26))
    for s in (-1, 1):
        m.joint(f"fang{s}", "head", (s * 0.06, 0.38, 0.4))
    # the front half, its brow over the eyes
    m.tube([(0, 0.45, -0.16), (0, 0.47, -0.02), (0, 0.46, 0.18), (0, 0.43, 0.34), (0, 0.39, 0.43)],
           [(0.08, 0.07), (0.2, 0.13), (0.23, 0.15), (0.17, 0.12), (0.09, 0.06)], 8, lambda b, k: back if k in (1, 2) else shell,
           ["body", "body", "body", "head", "head"], turn=math.pi / 8, tail=False)
    # the back half: high, a ridge down it, narrowing to the spinner
    m.tube([(0, 0.46, -0.1), (0, 0.54, -0.24), (0, 0.62, -0.46), (0, 0.58, -0.7), (0, 0.48, -0.86), (0, 0.42, -0.94)],
           [(0.07, 0.06), (0.25, 0.2), (0.34, 0.27), (0.27, 0.22), (0.11, 0.1), 0], 8, lambda b, k: band if k == 2 and b < 4 else back if k in (1, 3) else shell,
           ["body", {"body": 0.3, "tail": 0.7}, "tail", "tail", "tail", "tail"], turn=-math.pi / 8 + math.pi / 4 - math.pi / 8, tail=False)
    for z, y, r in ((-0.3, 0.8, 0.055), (-0.48, 0.885, 0.07), (-0.67, 0.81, 0.055)):
        m.gem((0, y, z), r, mark, "tail", tall=0.6, wide=0.62)
    for s in (-1, 1):
        m.gem((s * 0.075, 0.475, 0.41), 0.042, eye, "head"); m.gem((s * 0.15, 0.49, 0.33), 0.028, eye, "head")
        m.tube([(s * 0.06, 0.39, 0.4), (s * 0.075, 0.31, 0.48), (s * 0.045, 0.2, 0.46)], [0.045, 0.036, 0], 4, [shell, fang], f"fang{s}", tail=False)
    # four legs a side: out and up to a knee above the body, then down to a point
    LEGS = []
    for s in (-1, 1):
        for i, (z0, yaw, out, high) in enumerate(((0.24, 0.98, 0.98, 0.8), (0.1, 0.34, 0.9, 0.84), (-0.03, -0.3, 0.88, 0.82), (-0.13, -0.92, 1.02, 0.8))):
            way = Vector((math.cos(yaw) * s, 0, math.sin(yaw))); hip = Vector((s * 0.16, 0.44, z0)); top = hip + way * out * 0.4; top.y = high; foot = hip + way * out * 0.86; foot.y = 0
            a, b = f"thigh{s}{i}", f"shin{s}{i}"; m.joint(a, "body", hip); m.joint(b, a, top)
            bend = top.lerp(foot, 0.18) + way * 0.05
            m.tube([hip, hip.lerp(top, 0.6) + Vector((0, 0.06, 0)), top, bend, foot], [0.04, 0.064, 0.046, 0.052, 0], 4, [leg, leg, knee, leg], [a, a, {a: 0.5, b: 0.5}, b, b], turn=math.pi / 4, tail=False, paint=[0.85, 1, 1.08, 1, 0.75])
            LEGS.append((s, i, a, b, way.cross(Vector(Y))))

    def pose(legs, **more):                                            # legs(side, which) → (swing, lift, how far the knee opens)
        p = dict(more)
        for s, i, a, b, k in LEGS:
            swing, lift, open_ = legs(s, i); p[a] = {"turn": [(k, lift), (Y, swing * -s)]}; p[b] = {"turn": [(k, open_)]}
        return p

    def stride(at):                                                    # two sets of four, one down and going back while the other is carried forward
        def f(s, i):
            ph = at + (0.5 if (i + (s > 0)) % 2 else 0); c = math.cos(ph * 2 * math.pi); up = max(0, -math.sin(ph * 2 * math.pi))
            return (0.3 * c, 0.34 * up, -0.2 * up)
        return f
    m.shape("idle0", pose(lambda s, i: (0, 0, 0)))
    m.shape("idle1", pose(lambda s, i: (0, 0.05, -0.05), body={"move": (0, -0.035, 0)}, tail={"turn": [(X, 0.07)], "size": 1.04}))
    for n in range(4):
        m.shape(f"walk{n}", pose(stride(n / 4), body={"move": (0, 0.02 * (n % 2), 0), "turn": [(Z, 0.05 * (1 - n if n % 2 == 0 else 0))]}, tail={"turn": [(Y, 0.1 * (n - 1 if n % 2 == 0 else 0)), (X, -0.04 * (n % 2))]}))
    front = lambda i: i == 0
    m.shape("wind", pose(lambda s, i: (-0.25, 0.95, 0.5) if front(i) else (0.1, 0.3, -0.12) if i == 1 else (0, -0.18, 0.12), body={"turn": [(X, -0.42)], "move": (0, 0.05, -0.12)}, tail={"turn": [(X, 0.5)]},
                         **{f"fang{s}": {"turn": [(X, -0.7), (Z, s * 0.35)]} for s in (-1, 1)}))
    m.shape("strike", pose(lambda s, i: (0.3, 0.1, 0.62) if front(i) else (-0.25, 0.05, 0), body={"turn": [(X, 0.26)], "move": (0, 0.0, 0.26)}, tail={"turn": [(X, -0.36)]}, head={"turn": [(X, 0.12)]},
                           **{f"fang{s}": {"turn": [(X, 0.3), (Z, s * -0.2)]} for s in (-1, 1)}))
    m.shape("hurt", pose(lambda s, i: (0.12 * (i - 1.5), 0.2, 0.18), body={"move": (0, -0.14, -0.08), "turn": [(X, -0.12), (Z, 0.12)]}, tail={"turn": [(X, 0.24)]}))
    m.shape("dead", pose(lambda s, i: (0.2 * (1.5 - i), 0.5, -1.75), body={"move": (0, -0.1, 0)}, tail={"turn": [(X, 0.3)]}))
    return m


def bat():
    """A small body slung between wide wings, veins of light in them; ears bigger than its face"""
    m = Model(crease=58)
    fur, pale, skin, bone, vein, eye, fang = (m.colour(0x6b5886), m.colour(0x9a86b4), m.colour(0x7d4f8c), m.colour(0x53426a), m.colour(0x9fffc8, 127), m.colour(0xffd86a, 127), m.colour(0xefe6d2))
    glowing = m.colour(0xc07cc8)                                       # (their undersides, where the light comes through)
    m.joint("body", None, (0, 0.5, 0)); m.joint("head", "body", (0, 0.6, 0.14))
    for s in (-1, 1):
        m.joint(f"ear{s}", "head", (s * 0.08, 0.76, 0.18)); m.joint(f"wing{s}", "body", (s * 0.11, 0.58, 0.0)); m.joint(f"hand{s}", f"wing{s}", (s * 0.56, 0.8, 0.06))
    m.tube([(0, 0.3, -0.2), (0, 0.38, -0.12), (0, 0.49, 0.0), (0, 0.6, 0.1), (0, 0.64, 0.16)], [0, (0.09, 0.08), (0.15, 0.14), (0.13, 0.13), (0.08, 0.08)], 6,
           lambda b, k: pale if k in (4, 5, 3) and b in (1, 2) else fur, "body", turn=math.pi / 6, tip=False)
    m.tube([(0, 0.64, 0.05), (0, 0.67, 0.13), (0, 0.66, 0.25), (0, 0.62, 0.34), (0, 0.6, 0.38)], [(0.08, 0.08), (0.14, 0.13), (0.125, 0.11), (0.06, 0.05), 0], 6, [fur, fur, pale, bone], "head", turn=math.pi / 6)
    for s in (-1, 1):
        m.gem((s * 0.075, 0.7, 0.28), 0.032, eye, "head")
        e = [m.point((s * 0.03, 0.75, 0.17), "head"), m.point((s * 0.13, 0.71, 0.13), "head"), m.point((s * 0.2, 1.0, 0.08), f"ear{s}")]; q = m.point((s * 0.1, 0.77, 0.1), "head", 0.8)
        m.tri(e[0], e[1], e[2], pale, (s * 0.1, 0.8, 0)); m.tri(e[0], q, e[2], fur, (s * 0.12, 0.8, 0.3)); m.tri(q, e[1], e[2], fur, (s * 0.12, 0.8, 0.3))
        t = [m.point((s * 0.015, 0.6, 0.33), "head"), m.point((s * 0.045, 0.61, 0.32), "head"), m.point((s * 0.03, 0.53, 0.335), "head")]; m.plate(t, fang)
        a, b = f"wing{s}", f"hand{s}"; sh, wr = Vector((s * 0.11, 0.58, 0.0)), Vector((s * 0.56, 0.8, 0.06))
        m.tube([sh, sh.lerp(wr, 0.5) + Vector((0, 0.03, 0.02)), wr, (s * 0.88, 0.8, 0.0), (s * 1.18, 0.64, -0.12)], [0.032, 0.036, 0.034, 0.02, 0], 3, bone, [a, a, {a: 0.5, b: 0.5}, b, b], tail=False)
        # the skin: a fan from the wrist to three fingers' ends, hollow between them, then in to the body
        W = m.point(wr, {a: 0.5, b: 0.5}); T1 = m.point((s * 1.18, 0.64, -0.12), b, 0.85); H1 = m.point((s * 0.98, 0.52, -0.17), b, 0.95); T2 = m.point((s * 0.95, 0.27, -0.3), b, 0.8)
        H2 = m.point((s * 0.74, 0.42, -0.24), b, 0.95); T3 = m.point((s * 0.58, 0.18, -0.32), {a: 0.5, b: 0.5}, 0.8); H3 = m.point((s * 0.34, 0.36, -0.22), a, 0.95); T4 = m.point((s * 0.1, 0.34, -0.14), "body", 0.8); S0 = m.point(sh, a, 0.9)
        m.plate([W, T1, H1, T2, H2, T3], skin, glowing); m.plate([W, T3, H3, S0], skin, glowing); m.plate([S0, H3, T4], skin, glowing)
        for end, on, back in ((T2, b, 0.8), (T3, {a: 0.5, b: 0.5}, 0.8)):   # a vein of light down each finger, on both faces
            E = m.points[end]; v = E - wr; side = Vector((v.y, -v.x, 0)).normalized() * 0.014; n = v.cross(side).normalized() * 0.008
            for f in (1, -1):
                g = [m.point(wr + v * 0.06 + n * f, on), m.point(wr + v * 0.45 + side + n * f, on), m.point(wr + v * back + n * f, on), m.point(wr + v * 0.45 - side + n * f, on)]
                m.quad(*g, vein, wr + v * 0.45 - n * f * 4)

    def pose(beat, fold=0.0, **more):                                  # beat: the wings up (1) or down (-1); fold: the far half's lag behind the near
        p = dict(more)
        for s in (-1, 1):
            p[f"wing{s}"] = {"turn": [(Z, s * 0.62 * beat)]}; p[f"hand{s}"] = {"turn": [(Z, s * fold), (Y, s * 0.12 * abs(fold))]}
        return p
    m.shape("idle0", pose(0.25)); m.shape("idle1", pose(-0.35, 0.3, body={"move": (0, 0.03, 0)}))
    for n, (beat, fold, y) in enumerate(((1.0, -0.15, -0.05), (0.1, 0.55, 0.02), (-1.0, 0.15, 0.06), (0.0, -0.75, 0.0))):
        m.shape(f"walk{n}", pose(beat, fold, body={"move": (0, y, 0), "turn": [(X, 0.12)]}, head={"turn": [(X, -0.12)]}))
    ears = lambda a: {f"ear{s}": {"turn": [(X, a)]} for s in (-1, 1)}
    m.shape("wind", pose(1.35, -0.5, body={"turn": [(X, -0.5)], "move": (0, 0.08, -0.12)}, head={"turn": [(X, 0.35)]}, **ears(-0.5)))
    m.shape("strike", pose(0.75, 0.9, body={"turn": [(X, 0.55)], "move": (0, -0.06, 0.2)}, head={"turn": [(X, -0.45)]}, **ears(-0.7)))
    m.shape("hurt", pose(-0.6, -0.9, body={"turn": [(X, -0.35), (Z, 0.3)], "move": (0, -0.05, -0.1)}, **ears(0.5)))
    m.shape("dead", pose(-1.15, 1.5, body={"turn": [(X, 0.3)], "move": (0, -0.22, 0)}, **ears(0.6)))
    return m


def shroom():
    """A squat walker under a cap too big for it: gills lit from below, moss on its feet, light in its spots"""
    m = Model(crease=60)
    cap, rim, gill, stalk, foot, spot, eye, mouth = (m.colour(0x9a62c4), m.colour(0xc795e4), m.colour(0xf3dcc0), m.colour(0xeadfca), m.colour(0x9c8a74), m.colour(0xfff0b8, 127), m.colour(0x2a1e24), m.colour(0x8a5a52))
    m.joint("body", None, (0, 0.16, 0)); m.joint("cap", "body", (0, 0.52, 0))
    for s in (-1, 1):
        m.joint(f"leg{s}", None, (s * 0.09, 0.18, 0)); m.joint(f"arm{s}", "body", (s * 0.16, 0.36, 0.02))
    U = (0, 0, 1)
    m.tube([(0, 0.1, 0), (0, 0.17, 0), (0, 0.32, 0.01), (0, 0.46, 0), (0, 0.6, 0)], [(0.12, 0.11), (0.18, 0.165), (0.17, 0.16), (0.12, 0.115), (0.11, 0.105)], 8, stalk,
           ["body", "body", "body", {"body": 0.5, "cap": 0.5}, "cap"], turn=math.pi / 8, up=U, tip=False, paint=[0.8, 1, 1, 0.95, 0.8])
    m.tube([(0, 0.6, 0), (0, 0.565, 0), (0, 0.5, 0.0), (0, 0.575, 0)], [0.1, 0.2, 0.36, 0.405], 9, [gill, gill, rim], "cap", up=U, tip=False, tail=False, paint=[0.85, 1.05, 1.1, 1])
    m.tube([(0, 0.575, 0), (0, 0.72, -0.01), (0, 0.86, -0.02), (0, 0.95, -0.035), (0, 0.98, -0.04)], [0.405, 0.385, 0.27, 0.12, 0], 9, [cap, cap, cap, rim], "cap", up=U, tail=False)
    for a, h, r in ((1.25, 0.76, 0.075), (2.5, 0.72, 0.055), (4.0, 0.79, 0.08), (5.4, 0.72, 0.065), (0.2, 0.86, 0.055), (3.1, 0.87, 0.045)):
        k = 0.405 - 0.55 * max(0, h - 0.66); m.gem((math.cos(a) * k * 0.93, h, math.sin(a) * k * 0.93 - 0.015), r, spot, "cap", tall=0.8)
    for s in (-1, 1):
        m.gem((s * 0.07, 0.35, 0.155), 0.03, eye, "body", tall=1.5)
        m.tube([(s * 0.09, 0.2, 0), (s * 0.095, 0.07, 0.01), (s * 0.1, 0.0, 0.045)], [0.06, 0.075, (0.085, 0.06)], 5, [stalk, foot], f"leg{s}", up=U, tail=False, paint=[0.8, 1, 0.9])
        m.tube([(s * 0.15, 0.37, 0.02), (s * 0.25, 0.3, 0.05), (s * 0.29, 0.22, 0.08), (s * 0.29, 0.17, 0.1)], [0.035, 0.045, 0.05, 0], 4, [stalk, stalk, foot], f"arm{s}", tail=False)
    q = [m.point((-0.035, 0.27, 0.166), "body"), m.point((0.035, 0.27, 0.166), "body"), m.point((0.0, 0.245, 0.17), "body")]; m.tri(q[0], q[1], q[2], mouth, (0, 0.27, 0))

    def pose(l, r, arms=0.0, **more):                                  # each foot: (forward, up); arms: raised by
        p = dict(more)
        for s, (z, y) in ((-1, r), (1, l)):
            p[f"leg{s}"] = {"move": (0, y, z), "turn": [(X, -y * 3 - z * 0.8)]}; p[f"arm{s}"] = {"turn": [(Z, s * arms), (X, -z * 3)]}
        return p
    O = (0, 0)
    m.shape("idle0", pose(O, O)); m.shape("idle1", pose(O, O, 0.12, body={"size": (1.05, 0.95, 1.05)}, cap={"size": (1.03, 0.97, 1.03)}))
    for n, (l, r, tip, up) in enumerate((((0.1, 0.0), (-0.1, 0.0), 0, 0), ((0.0, 0.0), (0.02, 0.09), 0.17, 0.035), ((-0.1, 0.0), (0.1, 0.0), 0, 0), ((0.02, 0.09), (0.0, 0.0), -0.17, 0.035))):
        m.shape(f"walk{n}", pose(l, r, 0.25, body={"turn": [(Z, -tip), (X, 0.08)], "move": (0, up, 0)}, cap={"turn": [(Z, tip * 1.5)], "move": (0, -0.02 if n % 2 == 0 else 0.015, 0)}))
    m.shape("wind", pose((0.04, 0), (-0.06, 0), 1.5, body={"turn": [(X, -0.34)], "size": (1.06, 0.9, 1.06), "move": (0, 0, -0.06)}, cap={"turn": [(X, -0.3)], "size": (1.1, 0.94, 1.1)}))
    m.shape("strike", pose((-0.12, 0), (0.14, 0.03), -0.5, body={"turn": [(X, 0.6)], "size": (0.95, 1.1, 0.95), "move": (0, 0.02, 0.1)}, cap={"turn": [(X, 0.5)], "size": (0.95, 1.08, 0.95)}))
    m.shape("hurt", pose((0.06, 0.02), (-0.08, 0), 0.9, body={"turn": [(X, -0.24), (Z, 0.14)], "size": (1.1, 0.86, 1.1)}, cap={"turn": [(X, 0.22), (Z, -0.2)]}))
    m.shape("dead", pose((0.08, 0.02), (0.05, 0.05), -0.4, body={"size": (1.12, 0.78, 1.12), "move": (0, -0.03, 0)}, cap={"turn": [(X, 0.55)], "move": (0, -0.08, 0.06), "size": (1.08, 0.86, 1.08)}))
    return m


def eel():
    """Long and low in the mud: a fin down its back, a line of light along each side, all mouth at the front"""
    m = Model(crease=64)
    back, belly, side, fin, light, eye, tooth, gum = (m.colour(0x2f6a70), m.colour(0xa8c4a8), m.colour(0x4a8c8a), m.colour(0x3e7f94), m.colour(0x6ae8ff, 127), m.colour(0xff6a5a, 127), m.colour(0xefe6d2), m.colour(0x8a3e4e))
    zs = [1.42, 1.0, 0.5, -0.05, -0.6, -1.15, -1.7, -2.2]; ys = [0.5, 0.4, 0.3, 0.28, 0.27, 0.25, 0.23, 0.2]; r = [(0.21, 0.2), (0.25, 0.25), (0.28, 0.28), (0.275, 0.27), (0.245, 0.24), (0.2, 0.2), (0.12, 0.15), 0]
    m.joint("s2", None, (0, 0.3, 0.2)); m.joint("s1", "s2", (0, 0.36, 0.75)); m.joint("head", "s1", (0, 0.46, 1.25)); m.joint("jaw", "head", (0, 0.42, 1.36))
    for i, z in enumerate((-0.3, -0.85, -1.4, -1.9)):
        m.joint(f"s{i + 3}", f"s{i + 2}", (0, 0.27, z))
    on = ["head", {"s1": 0.6, "head": 0.4}, {"s1": 0.5, "s2": 0.5}, "s2", {"s3": 0.8, "s2": 0.2}, {"s4": 0.8, "s3": 0.2}, {"s5": 0.8, "s4": 0.2}, "s6"]
    P = [(0, y, z) for y, z in zip(ys, zs)]
    m.tube(P, r, 8, lambda b, k: back if k in (1, 2) else belly if k in (5, 6) else side, on, turn=0, tip=False, tail=False)
    # the head: a broad flat snout over a jaw that opens, teeth in both
    m.tube([(0, 0.49, 1.3), (0, 0.53, 1.62), (0, 0.51, 1.86), (0, 0.48, 2.0)], [(0.222, 0.212), (0.25, 0.14), (0.19, 0.09), (0.09, 0.05)], 8, lambda b, k: back if k in (1, 2, 0, 3) else gum, "head", tail=False)
    m.tube([(0, 0.4, 1.36), (0, 0.37, 1.6), (0, 0.375, 1.82), (0, 0.39, 1.93)], [(0.18, 0.08), (0.2, 0.07), (0.14, 0.05), (0.06, 0.03)], 6, lambda b, k: gum if k in (0, 1, 2) else belly, "jaw", tail=False)
    for s in (-1, 1):
        m.gem((s * 0.17, 0.62, 1.66), 0.05, eye, "head")
        for z, x, j, y, d in ((1.9, 0.11, "head", 0.46, -0.11), (1.74, 0.17, "head", 0.45, -0.09), (1.84, 0.1, "jaw", 0.41, 0.1)):
            t = [m.point((s * x, y, z + 0.03), j), m.point((s * x, y, z - 0.035), j), m.point((s * (x - 0.01), y + d, z + 0.01), j)]; m.plate(t, tooth)
        # a frill behind the head, and the light along the side
        f = [m.point((s * 0.2, 0.52, 1.3), "head"), m.point((s * 0.52, 0.72, 1.12), {"head": 0.6, "s1": 0.4}), m.point((s * 0.56, 0.46, 1.04), {"head": 0.6, "s1": 0.4}), m.point((s * 0.44, 0.24, 1.1), {"head": 0.6, "s1": 0.4}), m.point((s * 0.19, 0.36, 1.3), "head")]; m.plate(f, fin)
        for i in (1, 2, 3, 4, 5):                                      # (short dashes just off the skin, a segment each)
            a, b = Vector(P[i]), Vector(P[i + 1]); w0, w1 = r[i][0], r[i + 1][0]; y = 0.05
            q = [m.point(a.lerp(b, u) + Vector((s * ((w0 + (w1 - w0) * u) * 0.99 + 0.012), y + dy, 0)), {k: v for k, v in on[i + (u > 0.5)].items()} if isinstance(on[i + (u > 0.5)], dict) else on[i + (u > 0.5)]) for u, dy in ((0.18, 0), (0.5, 0.032), (0.82, 0), (0.5, -0.032))]
            m.quad(*q, light, a.lerp(b, 0.5))
    top = [m.point((0, ys[i] + (r[i][1] if i < 7 else 0) * 0.95, zs[i]), on[i], 0.9) for i in range(1, 8)]
    tall = [0.16, 0.24, 0.22, 0.2, 0.2, 0.26, 0.1]; tips = [m.point((0, ys[i + 1] + (r[i + 1][1] if i < 6 else 0) + tall[i], zs[i + 1] - 0.16), on[i + 1], 1.1) for i in range(7)]
    for i in range(6):
        m.plate([top[i], tips[i], tips[i + 1], top[i + 1]], fin)
    low = m.point((0, 0.06, -2.36), "s6", 1.1); m.plate([top[6], tips[6], low], fin)

    def pose(ph, amp, head=0.0, jaw=0.12, **more):                     # a wave that runs down it from the head
        w = lambda i: amp * math.sin(ph * 2 * math.pi - i * 1.15)
        p = {"s2": {"turn": [(Y, w(2) * 0.5)], "move": (0.22 * amp * math.sin(ph * 2 * math.pi - 1.6), 0, 0)}, "s1": {"turn": [(Y, w(1) * 0.7)]}, "head": {"turn": [(Y, -w(1) * 0.9), (X, head)]}, "jaw": {"turn": [(X, jaw)]}}
        for i in range(3, 7):
            p[f"s{i}"] = {"turn": [(Y, w(i) * 1.1)]}
        for k, v in more.items():
            q = p.setdefault(k, {}); q["turn"] = q.get("turn", []) + v.get("turn", []); q.update({a: b for a, b in v.items() if a != "turn"})
        return p
    m.shape("idle0", pose(0.0, 0.3)); m.shape("idle1", pose(0.12, 0.34, 0.04, 0.2))
    for n in range(4):
        m.shape(f"walk{n}", pose(n / 4, 0.52, 0.0, 0.1))
    m.shape("wind", pose(0.05, 0.62, 0.5, 0.75, s1={"turn": [(X, -0.55)]}, s2={"turn": [(X, -0.16)], "move": (0, 0.06, -0.3)}))
    m.shape("strike", pose(0.55, 0.16, -0.12, 0.28, s1={"turn": [(X, 0.14)]}, s2={"move": (0, 0.02, 0.5)}))
    m.shape("hurt", pose(0.4, 0.7, -0.35, 0.6, s1={"turn": [(X, -0.2)]}, s2={"move": (0, 0, -0.15)}))
    m.shape("dead", pose(0.3, 0.5, 0.1, 0.55, s1={"turn": [(X, 0.12)]}, s2={"move": (0, -0.02, 0)}))
    return m


def jelly():
    """A bell of pale water with a lamp in it, drifting on a skirt of threads"""
    m = Model(crease=66)
    bell, pale, frill, lamp, thread, tipc, under = (m.colour(0x3f8fb8), m.colour(0x57a6c8), m.colour(0xa8dce4), m.colour(0x6ae8ff, 127), m.colour(0x7ac4e4), m.colour(0xc8a0ff, 127), m.colour(0x3a78a8))
    U = (0, 0, 1); m.joint("bell", None, (0, 0.85, 0)); m.joint("rim", "bell", (0, 0.72, 0)); m.joint("arms", "bell", (0, 0.78, 0)); m.joint("arms2", "arms", (0, 0.45, 0))
    TH = 6
    for i in range(TH):
        a = i / TH * 2 * math.pi + 0.26; d = (math.cos(a), 0, math.sin(a)); m.joint(f"t{i}", "rim", (d[0] * 0.38, 0.7, d[2] * 0.38)); m.joint(f"u{i}", f"t{i}", (d[0] * 0.42, 0.42, d[2] * 0.42))
    m.tube([(0, 0.7, 0), (0, 0.84, 0), (0, 1.02, 0), (0, 1.17, 0), (0, 1.24, 0)], [0.5, 0.48, 0.37, 0.19, 0], 10, lambda b, k: pale if (k % 2 == 0 and b < 3) else bell, ["rim", {"rim": 0.4, "bell": 0.6}, "bell", "bell", "bell"], up=U, tail=False, paint=[1.0, 1.0, 1.05, 1.1, 1.15])
    m.tube([(0, 0.7, 0), (0, 0.76, 0), (0, 0.86, 0)], [0.5, 0.36, 0], 10, [frill, under], ["rim", {"rim": 0.5, "bell": 0.5}, "bell"], up=U, tail=False, paint=[1.0, 0.8, 0.7])
    m.gem((0, 0.7, 0), 0.13, lamp, "arms", tall=1.5)
    for i in range(10):                                                # the skirt's scallops, hanging from the rim
        a, b, c = (i / 10 * 2 * math.pi, (i + 1) / 10 * 2 * math.pi, (i + 0.5) / 10 * 2 * math.pi); f = lambda q, R, y, p: m.point((math.cos(q) * R, y, math.sin(q) * R), "rim", p)
        m.plate([f(a, 0.5, 0.7, 1), f(b, 0.5, 0.7, 1), f(c, 0.53, 0.58, 1.12)], frill)
    for i in range(TH):
        a = i / TH * 2 * math.pi + 0.26; d = Vector((math.cos(a), 0, math.sin(a))); at = lambda R, y: (d.x * R, y, d.z * R)
        m.tube([at(0.4, 0.72), at(0.43, 0.42), at(0.38, 0.12), at(0.42, 0.0)], [0.022, 0.03, 0.026, 0], 3, [thread, thread, tipc], [f"t{i}", {f"t{i}": 0.5, f"u{i}": 0.5}, f"u{i}", f"u{i}"], up=U, tail=False, paint=[0.85, 1, 1.1, 1])
    for i in range(3):                                                 # three ribbons in the middle, twisting down
        a = i / 3 * 2 * math.pi; c = lambda q, R, y, j: m.point((math.cos(q) * R, y, math.sin(q) * R), j)
        p0, p1, p2, p3, p4 = c(a, 0.1, 0.68, "arms"), c(a + 1.0, 0.13, 0.68, "arms"), c(a + 1.5, 0.16, 0.42, "arms2"), c(a + 0.5, 0.09, 0.4, "arms2"), c(a + 1.3, 0.12, 0.16, "arms2"); m.plate([p0, p1, p2, p3], pale, frill); m.plate([p3, p2, p4], frill, pale)

    def pose(open_, trail, lean=(0, 0), **more):                       # open_: the rim wide (1) or drawn in (-1); trail: how far the threads swing out
        p = {"rim": {"size": (1 + 0.14 * open_, 1, 1 + 0.14 * open_), "move": (0, 0.05 * open_, 0)}, "bell": {"size": (1 + 0.05 * open_, 1 - 0.1 * open_, 1 + 0.05 * open_)}}
        for i in range(TH):
            a = i / TH * 2 * math.pi + 0.26; k = Vector((math.cos(a), 0, math.sin(a))).cross(Vector(Y)); g = trail[0] if isinstance(trail, tuple) else trail; h = trail[1] if isinstance(trail, tuple) else -trail * 0.8
            p[f"t{i}"] = {"turn": [(k, g), (X, lean[0])]}; p[f"u{i}"] = {"turn": [(k, h), (X, lean[1])]}
        p["arms"] = {"turn": [(X, lean[0] * 0.6)]}; p["arms2"] = {"turn": [(X, lean[1] * 0.6)]}
        for q, v in more.items():
            p.setdefault(q, {}).update(v)
        return p
    m.shape("idle0", pose(0, 0)); m.shape("idle1", pose(-0.9, (-0.12, 0.3)))
    for n, (o, t) in enumerate(((1.0, (0.2, -0.1)), (0.1, (0.3, -0.45)), (-1.3, (-0.1, 0.1)), (-0.2, (-0.2, 0.45)))):
        m.shape(f"walk{n}", pose(o, t, (0.22, 0.25)))
    m.shape("wind", pose(1.7, (0.75, -1.5), (0.0, 0.0), arms={"move": (0, 0.05, 0), "size": 1.35}))
    m.shape("strike", pose(-1.9, (0.1, 0.1), (-1.0, -0.5), bell={"turn": [(X, -0.5)], "size": (0.9, 1.2, 0.9)}))
    m.shape("hurt", pose(-0.8, (0.5, 0.4), (0.4, 0.2), bell={"turn": [(X, -0.3), (Z, 0.25)], "size": (1.1, 0.8, 1.1)}))
    m.shape("dead", pose(1.4, (0.9, 0.6), (0, 0), bell={"size": (1.2, 0.45, 1.2), "move": (0, -0.45, 0)}))
    return m


def ball(m, at, r, sides, rows, col, on, squash=1.0, frm=0.0, to=math.pi, paint=None):
    """a round thing facing z, from its front (frm 0) to its back (to pi): rows bands of sides faces"""
    c = Vector(at); path, size = [], []
    for i in range(rows + 1):
        a = frm + (to - frm) * i / rows; q = r * math.sin(a); path.append(c + Vector((0, 0, r * math.cos(a)))); size.append(0 if q < 1e-3 else (q, q * squash))
    return m.tube(path, size, sides, col, on, tip=False, tail=False, paint=paint)


def eye():
    """A great eye between two lids of old bone, cracked roots trailing under it"""
    m = Model(crease=58)
    white, iris, pupil, lid, rim, root, vein = (m.colour(0xe8ddca), m.colour(0xffa04a, 127), m.colour(0x1c0a18), m.colour(0x7a6c66), m.colour(0xb8a48c), m.colour(0x6a4a50), m.colour(0xb4585a))
    c = (0, 0.56, 0); m.joint("ball", None, c); m.joint("up", "ball", (0, 0.56, -0.12)); m.joint("low", "ball", (0, 0.56, -0.12))
    ball(m, c, 0.33, 12, 7, lambda b, k: iris if b == 1 else pupil if b == 0 else vein if b == 3 and k % 4 == 0 else white, "ball", frm=0.0)
    for s, j in ((1, "up"), (-1, "low")):                               # each lid: half a shell round the ball, ridged, thick at its edge
        n, rows = 8, []
        for i in range(5):
            a = math.radians(8 + 172 * i / 4); r = 0.375
            rows.append([m.point((-math.cos(math.pi * k / n) * r * math.sin(a) * 1.04, 0.56 + s * (0.02 + math.sin(math.pi * k / n) * r * math.sin(a) * (1.06 if k % 2 else 1.0)), math.cos(a) * r), j, 0.95 + 0.1 * (k % 2)) for k in range(n + 1)])
        # (bands run from the brow over the front to the back)
        for i in range(1, 4):
            for k in range(n):
                m.quad(rows[i][k], rows[i][k + 1], rows[i + 1][k + 1], rows[i + 1][k], lid, c)
        edge = [m.point(Vector(m.points[p]) * 1.0 + Vector((0, -s * 0.03, 0.05)), j, 1.1) for p in rows[1]]
        for k in range(n):
            m.quad(rows[1][k], rows[1][k + 1], edge[k + 1], edge[k], rim, (0, 0.56, -0.4))
        for k in (2, 4, 6):                                             # thorns on the brow
            b = Vector(m.points[rows[2][k]]); out = (b - Vector(c)).normalized(); m.tube([b, b + out * (0.17 if s > 0 else 0.1) + Vector((0, 0, -0.05))], [0.035, 0], 4, rim, j, tail=False)
    R = []
    for k in range(5):
        a = math.radians(200 + 35 * k + 0.0); x, z = math.cos(a) * 0.14, -0.12 + math.sin(a) * 0.1; j1, j2 = f"r{k}", f"q{k}"; m.joint(j1, "ball", (x, 0.3, z)); m.joint(j2, j1, (x * 1.3, 0.12, z - 0.04)); R.append((j1, j2))
        long = 0.34 + 0.07 * (k % 2); m.tube([(x, 0.34, z), (x * 1.3, 0.14, z - 0.04), (x * 1.1, 0.3 - long, z - 0.12)], [0.045, 0.028, 0], 4, [root, vein], [j1, {j1: 0.5, j2: 0.5}, j2], up=X, tail=False)

    def pose(ph, lids, tilt=0.0, move=(0, 0, 0), size=1.0, swing=0.22):
        p = {"ball": {"turn": [(X, tilt)], "move": move, "size": size}, "up": {"turn": [(X, -lids)]}, "low": {"turn": [(X, lids * 0.8)]}}
        for k, (a, b) in enumerate(R):
            w = math.sin(ph * 2 * math.pi + k * 1.3); p[a] = {"turn": [(X, swing * w), (Z, swing * 0.5 * math.cos(ph * 2 * math.pi + k))]}; p[b] = {"turn": [(X, swing * 1.4 * math.sin(ph * 2 * math.pi + k * 1.3 - 0.9))]}
        return p
    m.shape("idle0", pose(0, 0.0)); m.shape("idle1", pose(0.5, -0.12, move=(0, 0.05, 0)))
    for n in range(4):
        m.shape(f"walk{n}", pose(n / 4, -0.05 + 0.08 * (n % 2), 0.12, (0, 0.05 * math.sin(n * math.pi / 2), 0)))
    m.shape("wind", pose(0.2, -0.42, -0.3, (0, 0.06, -0.14), 1.05, 0.4)); m.shape("strike", pose(0.7, 0.4, 0.2, (0, 0, 0.2), 1.08, 0.5))
    m.shape("hurt", pose(0.4, -0.5, -0.45, (0, -0.04, -0.12))); m.shape("dead", pose(0.1, -0.55, 0.9, (0, 0.0, 0), swing=0.3))
    return m


def orb():
    """A light in a cage of dark petals, that open when it means to strike; streamers under it"""
    m = Model(crease=60)
    core, heart, petal, edge, stem, trail = (m.colour(0xc77eff, 127), m.colour(0xf2dcff, 127), m.colour(0x4a3864), m.colour(0x8d72b4), m.colour(0x37294c), m.colour(0x9a6ad8, 60))
    c = Vector((0, 0.56, 0)); m.joint("core", None, c); m.joint("cage", "core", c)
    ball(m, c, 0.2, 8, 5, lambda b, k: heart if b < 2 else core, "core", frm=0.0)
    P, T = [], []
    for k in range(5):
        a = 2 * math.pi * (k + 0.25) / 5; d = Vector((math.cos(a), 0, math.sin(a))); s = Vector((-math.sin(a), 0, math.cos(a))); j = f"p{k}"; m.joint(j, "cage", c + d * 0.08 + Vector((0, -0.25, 0))); P.append((j, d.cross(Vector(Y))))
        rows = []
        for out, y, w in ((0.07, -0.27, 0.05), (0.3, -0.14, 0.14), (0.38, 0.08, 0.15), (0.29, 0.28, 0.08)):
            mid = c + d * out + Vector((0, y, 0)); rows.append([m.point(mid + s * w - d * 0.05, j, 0.95), m.point(mid + d * 0.02, j, 1.1), m.point(mid - s * w - d * 0.05, j, 0.95)])
        tip = m.point(c + d * 0.1 + Vector((0, 0.43, 0)), j, 1.15)
        for i in range(3):
            for q in (0, 1):
                m.quad(rows[i][q], rows[i][q + 1], rows[i + 1][q + 1], rows[i + 1][q], petal if i < 2 else edge, c); m.quad(rows[i][q + 1], rows[i][q], rows[i + 1][q], rows[i + 1][q + 1], edge, c + d * 3)
        for q in (0, 1):
            m.tri(rows[3][q], rows[3][q + 1], tip, edge, c); m.tri(rows[3][q + 1], rows[3][q], tip, edge, c + d * 3)
    m.tube([c + Vector((0, -0.2, 0)), c + Vector((0, -0.3, 0)), c + Vector((0, -0.4, 0))], [0.09, 0.1, 0], 6, stem, "cage", up=Z, tail=False)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5; d = Vector((math.cos(a), 0, math.sin(a))) * 0.05; j1, j2 = f"t{k}", f"u{k}"; at = c + d + Vector((0, -0.34, 0)); m.joint(j1, "cage", at); m.joint(j2, j1, at + d + Vector((0, -0.14, -0.02))); T.append((j1, j2))
        m.tube([at, at + d + Vector((0, -0.14, -0.02)), at + d * 2 + Vector((0, -0.24 - 0.05 * k, -0.1))], [0.03, 0.022, 0], 4, [edge, trail], [j1, {j1: 0.5, j2: 0.5}, j2], up=X, tail=False)

    def pose(ph, open_, spin=0.0, tilt=0.0, move=(0, 0, 0), light=1.0):
        p = {"core": {"turn": [(X, tilt)], "move": move}, "cage": {"turn": [(Y, spin)]}}
        for j, k in P:
            p[j] = {"turn": [(k, -open_)]}
        for i, (a, b) in enumerate(T):
            w = math.sin(ph * 2 * math.pi + i * 2.1); p[a] = {"turn": [(X, 0.3 * w)]}; p[b] = {"turn": [(X, 0.4 * math.sin(ph * 2 * math.pi + i * 2.1 - 1))]}
        return p
    turn = 2 * math.pi / 5
    m.shape("idle0", pose(0, 0.0)); m.shape("idle1", pose(0.5, 0.1, move=(0, 0.05, 0)))
    for n in range(4):                                                  # (a fifth of a turn each beat: the next petal is then where this one was)
        m.shape(f"walk{n}", pose(n / 4, 0.05 + 0.05 * math.sin(n * math.pi / 2), 0.12 * math.sin(n * math.pi / 2), 0.14, (0, 0.05 * math.cos(n * math.pi / 2), 0)))
    m.shape("wind", pose(0.2, -0.24, turn * 0.6, -0.2, (0, 0.05, -0.1))); m.shape("strike", pose(0.6, 0.85, -0.2, 0.25, (0, 0, 0.18)))
    m.shape("hurt", pose(0.4, 0.3, 0.3, -0.5, (0, -0.05, -0.1))); m.shape("dead", pose(0.1, 1.25, 0.4, 0.5, (0, 0.04, 0)))
    return m


def drone():
    """A brass kettle of a thing hung in a turning cog, one hot lens in front, two pincers under it"""
    m = Model(crease=40)
    brass, dark, cog, lens, vent, claw = (m.colour(0xa87a4a), m.colour(0x4c4038), m.colour(0x8d97a4), m.colour(0xffb27a, 127), m.colour(0xff6a2a, 127), m.colour(0xc8b08a))
    c = Vector((0, 0.42, 0)); m.joint("body", None, c); m.joint("cog", "body", c)
    m.tube([c + Vector((0, -0.24, 0)), c + Vector((0, -0.18, 0)), c + Vector((0, -0.02, 0)), c + Vector((0, 0.1, 0)), c + Vector((0, 0.2, 0)), c + Vector((0, 0.24, 0))], [0.08, 0.17, 0.24, 0.23, 0.13, 0.05], 10, lambda b, k: dark if b in (0, 4) else vent if b == 1 and k in (0, 5) else brass, "body", up=Z, tip=None, tail=None)
    m.tube([c + Vector((0, 0.02, 0.18)), c + Vector((0, 0.02, 0.27)), c + Vector((0, 0.02, 0.29))], [0.11, 0.1, 0.075], 8, dark, "body", tip=lens, tail=False)
    m.tube([c + Vector((0, 0.23, 0)), c + Vector((0, 0.34, 0)), c + Vector((0, 0.38, 0))], [0.025, 0.02, 0.045], 5, [dark, brass], "body", up=Z, tail=False)
    n = 10; top, low = [], []                                            # the cog: a ring with ten teeth
    for q in range(n * 4):
        a = 2 * math.pi * q / (n * 4); r = 0.46 if q % 4 in (1, 2) else 0.39; top.append(m.point(c + Vector((math.cos(a) * r, 0.035, math.sin(a) * r)), "cog", 1.05)); low.append(m.point(c + Vector((math.cos(a) * r, -0.035, math.sin(a) * r)), "cog", 0.85))
    it, il = [], []
    for q in range(n * 2):
        a = 2 * math.pi * q / (n * 2); it.append(m.point(c + Vector((math.cos(a) * 0.31, 0.035, math.sin(a) * 0.31)), "cog", 0.95)); il.append(m.point(c + Vector((math.cos(a) * 0.31, -0.035, math.sin(a) * 0.31)), "cog", 0.75))
    for q in range(n * 4):
        w = (q + 1) % (n * 4); a = 2 * math.pi * (q + 0.5) / (n * 4); mid = c + Vector((math.cos(a) * 0.36, 0, math.sin(a) * 0.36)); m.quad(top[q], top[w], low[w], low[q], cog, mid)
        i0, i1 = q // 2, ((q + 1) // 2) % (n * 2); m.tri(top[q], top[w], it[i0], cog, mid - Vector((0, 1, 0)))
        if i1 != i0:
            m.tri(it[i0], it[i1], top[w], cog, mid - Vector((0, 1, 0)))
    for q in range(n * 2):
        w = (q + 1) % (n * 2); a = 2 * math.pi * (q + 0.5) / (n * 2); m.quad(it[q], it[w], il[w], il[q], cog, c + Vector((math.cos(a) * 0.36, 0, math.sin(a) * 0.36)))
    for s in (-1, 1):
        a, b = f"arm{s}", f"nip{s}"; hip = c + Vector((s * 0.13, -0.16, 0.08)); el = hip + Vector((s * 0.1, -0.13, 0.02)); m.joint(a, "body", hip); m.joint(b, a, el)
        m.tube([hip, el], [0.035, 0.028], 5, dark, a, up=Z); m.gem(el, 0.042, claw, a)
        for t in (-1, 1):
            m.tube([el, el + Vector((t * 0.055, -0.06, 0.1)), el + Vector((t * 0.012, -0.1, 0.2))], [0.024, 0.026, 0], 4, claw, b, up=X, tail=False)

    def pose(teeth, arms=0.0, nip=0.0, tilt=0.0, roll=0.0, move=(0, 0, 0)):
        p = {"body": {"turn": [(X, tilt), (Z, roll)], "move": move}, "cog": {"turn": [(Y, 2 * math.pi / n * teeth)]}}
        for s in (-1, 1):
            p[f"arm{s}"] = {"turn": [(X, arms), (Z, s * 0.1)]}; p[f"nip{s}"] = {"turn": [(X, nip)]}
        return p
    m.shape("idle0", pose(0)); m.shape("idle1", pose(0.5, 0.1, -0.1, move=(0, 0.03, 0)))
    for k in range(4):                                                  # (a tooth's quarter each: it comes round to where it was)
        m.shape(f"walk{k}", pose(k / 4, 0.3, -0.2, 0.16, 0.05 * math.sin(k * math.pi / 2), (0, 0.02 * math.cos(k * math.pi / 2), 0)))
    m.shape("wind", pose(0.5, 0.5, -0.6, -0.3, 0, (0, 0.06, -0.12))); m.shape("strike", pose(0.9, -0.9, 0.3, 0.25, 0, (0, -0.02, 0.18)))
    m.shape("hurt", pose(0.4, 0.5, 0.4, -0.3, 0.45, (0, -0.04, -0.08))); m.shape("dead", pose(0.2, 0.9, 0.8, 0.5, 0.9, (0, -0.2, 0)))
    return m


def salamander():
    """Broad and low, a furnace in its throat: plates down its back with fire between them, a tail as long as itself"""
    m = Model(crease=58)
    hide, plate, belly, fire, claw, eyes, gum = (m.colour(0x5e4038), m.colour(0x7d574a), m.colour(0xb07a54), m.colour(0xff9c47, 127), m.colour(0xd8c8a8), m.colour(0xffd27a, 127), m.colour(0xff6a2a, 90))
    m.joint("body", None, (0, 0.34, -0.05)); m.joint("chest", "body", (0, 0.36, 0.25)); m.joint("head", "chest", (0, 0.4, 0.62)); m.joint("jaw", "head", (0, 0.34, 0.7))
    m.joint("t1", "body", (0, 0.32, -0.45)); m.joint("t2", "t1", (0, 0.24, -0.82)); m.joint("t3", "t2", (0, 0.15, -1.16))
    zs = [0.72, 0.45, 0.1, -0.25, -0.55, -0.85, -1.15, -1.5]; ys = [0.4, 0.38, 0.35, 0.33, 0.28, 0.21, 0.14, 0.1]; r = [(0.15, 0.12), (0.26, 0.19), (0.31, 0.22), (0.27, 0.19), (0.18, 0.15), (0.12, 0.11), (0.07, 0.07), 0]
    on = [{"chest": 0.5, "head": 0.5}, "chest", {"body": 0.7, "chest": 0.3}, "body", {"body": 0.4, "t1": 0.6}, {"t1": 0.5, "t2": 0.5}, {"t2": 0.5, "t3": 0.5}, "t3"]
    m.tube([(0, y, z) for y, z in zip(ys, zs)], r, 8, lambda b, k: plate if k in (1, 2) else belly if k in (5, 6) else hide, on, tip=False, tail=False)
    m.tube([(0, 0.41, 0.66), (0, 0.45, 0.82), (0, 0.42, 1.02), (0, 0.38, 1.16)], [(0.15, 0.09), (0.21, 0.11), (0.17, 0.075), (0.08, 0.035)], 8, lambda b, k: plate if k in (1, 2) else gum if k in (5, 6) else hide, "head", tail=False)
    m.tube([(0, 0.33, 0.7), (0, 0.315, 0.86), (0, 0.32, 1.02), (0, 0.335, 1.12)], [(0.14, 0.05), (0.18, 0.05), (0.14, 0.04), (0.06, 0.02)], 8, lambda b, k: gum if k in (1, 2) else belly, "jaw", tail=False)
    for s in (-1, 1):
        m.gem((s * 0.15, 0.525, 0.86), 0.042, eyes, "head"); m.tube([(s * 0.15, 0.5, 0.76), (s * 0.23, 0.65, 0.5)], [0.052, 0], 4, claw, "head", tail=False)
        for z, x in ((1.08, 0.07), (0.98, 0.13)):
            t = [m.point((s * x, 0.375, z + 0.025), "head"), m.point((s * x, 0.375, z - 0.025), "head"), m.point((s * x, 0.3, z), "head")]; m.plate(t, claw)
    for i, (z, h) in enumerate(((0.38, 0.15), (0.12, 0.2), (-0.14, 0.18), (-0.4, 0.14), (-0.68, 0.1), (-0.96, 0.07))):    # its plates stand up, fire at the foot of each
        k = min(range(7), key=lambda q: abs(zs[q] - z)); y = ys[k] + r[k][1] * 0.9; j = on[k]
        m.tube([(0, y - 0.02, z + 0.03), (0, y + h, z - 0.12)], [(0.04, 0.1), 0], 4, plate, j, up=X, tail=False, paint=[0.9, 1.15])
        for s in (-1, 1):
            q = [m.point((s * r[k][0] * a, ys[k] + r[k][1] * b + 0.012, z + dz), j) for a, b, dz in ((0.3, 0.97, 0.05), (0.62, 0.8, 0.02), (0.62, 0.8, -0.03), (0.3, 0.97, -0.03))]; m.quad(*q, fire, (0, ys[k], z))
    LEGS = []
    for s in (-1, 1):
        for i, (z, j, yaw) in enumerate(((0.38, "chest", 0.35), (-0.3, "body", -0.35))):
            way = Vector((math.cos(yaw) * s, 0, math.sin(yaw))); hip = Vector((s * 0.2, 0.34, z)); knee = hip + way * 0.26 + Vector((0, 0.03, 0)); foot = hip + way * 0.4; foot.y = 0.04; a, b = f"leg{s}{i}", f"foot{s}{i}"
            m.joint(a, j, hip); m.joint(b, a, knee); m.tube([hip, knee, foot], [0.09, 0.066, 0.045], 6, hide, [a, {a: 0.5, b: 0.5}, b], tail=False)
            side = way.cross(Vector(Y))
            for t in (-1, 0, 1):
                m.tube([foot, foot + way * 0.17 + side * 0.1 * t + Vector((0, -0.035, 0))], [0.034, 0], 4, claw, b, tail=False)
            LEGS.append((s, i, a, b, side))

    def pose(ph, stride=0.0, bend=0.0, head=0.0, jaw=0.06, squat=0.0, tail=None, **more):
        w = math.sin(ph * 2 * math.pi); p = {"body": {"move": (0, -squat, 0), "turn": [(Y, bend * w)]}, "chest": {"turn": [(Y, -bend * 1.6 * w)]}, "head": {"turn": [(Y, bend * 0.8 * w), (X, head)]}, "jaw": {"turn": [(X, jaw)]}}
        for k, j in enumerate(("t1", "t2", "t3")):
            p[j] = {"turn": [(Y, (0.12 + bend) * 1.3 * math.sin(ph * 2 * math.pi - 0.8 * (k + 1))), (X, tail or 0)]}
        for s, i, a, b, side in LEGS:
            q = ph + (0.5 if (i + (s > 0)) % 2 else 0); c = math.cos(q * 2 * math.pi); up = max(0, -math.sin(q * 2 * math.pi)) if stride else 0
            p[a] = {"turn": [(side, 0.35 * up + squat * 1.2), (Y, -s * stride * c)]}; p[b] = {"turn": [(side, -0.2 * up - squat * 1.2)]}
        for k, v in more.items():
            p.setdefault(k, {}); p[k] = {**p[k], **v}
        return p
    m.shape("idle0", pose(0)); m.shape("idle1", pose(0.5, squat=0.025, jaw=0.14))
    for n in range(4):
        m.shape(f"walk{n}", pose(n / 4, 0.42, 0.14))
    m.shape("wind", pose(0.2, head=-0.45, jaw=0.5, squat=0.07, chest={"turn": [(X, -0.28)], "move": (0, 0.03, -0.08)})); m.shape("strike", pose(0.7, head=0.12, jaw=0.62, chest={"turn": [(X, 0.12)], "move": (0, 0, 0.22)}, tail=0.12))
    m.shape("hurt", pose(0.3, bend=0.3, head=-0.3, jaw=0.3, squat=0.05)); m.shape("dead", pose(0.2, bend=0.1, head=0.35, jaw=0.5, squat=0.16))
    return m


def grub():
    """A pale soft thing in six rolls, frilled with gills that glow at the tips, a hard little head"""
    m = Model(crease=70)
    skin, fold, head, gill, tipc, jaw = (m.colour(0xc8bca8), m.colour(0x9c8c80), m.colour(0x5a3e3a), m.colour(0xa86a8a), m.colour(0x94edff, 127), m.colour(0xe0cba0))
    N = 6; zs = [0.36 - 0.155 * i for i in range(N + 1)]; J = []
    for i in range(N):
        j = f"b{i}"; m.joint(j, None if i == 0 else f"b{i - 1}", (0, 0.13, zs[i] + 0.02)); J.append(j)
    path, size, on = [], [], []
    for i in range(N):
        w = [0.17, 0.215, 0.235, 0.225, 0.19, 0.135][i]
        for dz, k in ((0.0, 0.84), (-0.075, 1.0)):
            path.append((0, 0.02 + w * k * 0.72, zs[i] + dz)); size.append((w * k, w * k * 0.76)); on.append(J[i])
    path.append((0, 0.08, zs[N] - 0.03)); size.append(0); on.append(J[-1])
    m.tube(path, size, 9, lambda b, k: fold if b % 2 else skin, on, turn=0.17, tip=False, tail=False, paint=[0.85 if i % 2 == 0 else 1.05 for i in range(len(path))])
    m.tube([(0, 0.15, 0.32), (0, 0.16, 0.42), (0, 0.14, 0.52), (0, 0.13, 0.56)], [(0.13, 0.1), (0.14, 0.11), (0.1, 0.08), 0], 8, head, "b0", tail=False)
    for s in (-1, 1):
        m.gem((s * 0.085, 0.2, 0.485), 0.026, tipc, "b0"); j = f"m{s}"; m.joint(j, "b0", (s * 0.06, 0.1, 0.5)); m.tube([(s * 0.07, 0.1, 0.5), (s * 0.1, 0.085, 0.58), (s * 0.03, 0.08, 0.64)], [0.026, 0.022, 0], 4, jaw, j, tail=False)
        for i in range(1, 5):
            j = f"g{s}{i}"; w = [0, 0.2, 0.22, 0.21, 0.17][i]; at = Vector((s * w * 0.72, 0.2 + w * 0.32, zs[i] - 0.06)); m.joint(j, f"b{i}", at)
            for f in (-1, 0, 1):
                e = at + Vector((s * (0.16 - 0.03 * abs(f)), 0.13 - 0.02 * abs(f), f * 0.075 - 0.03)); q = [m.point(at + Vector((0, 0, f * 0.03 + 0.02)), j, 0.8), m.point(at + Vector((0, 0, f * 0.03 - 0.02)), j, 0.8), m.point(e, j, 1.1)]; m.plate(q, gill)
                if f == 0:
                    m.gem(e, 0.024, tipc, j)

    def pose(ph, amp, rear=0.0, bite=0.0, curl=0.0, gills=0.0):         # a wave of rising rolls, from the tail to the head
        p = {}
        for i, j in enumerate(J):
            a = ph * 2 * math.pi + i * 1.05; d = amp * math.cos(a) - amp * math.cos(a - 1.05) * 0.0
            t = [(X, -rear if i == 0 else rear * 0.7 if i == 1 else rear * 0.3 if i == 2 else 0)]; t.append((Y, curl)); p[j] = {"move": (0, 0, 0) if i else (0, max(0, amp * math.sin(a)) + rear * 0.12, 0), "turn": t}
            if i:
                p[j]["turn"].append((X, amp * 3.4 * math.cos(a)))
        for s in (-1, 1):
            p[f"m{s}"] = {"turn": [(Y, s * bite)]}
            for i in range(1, 5):
                p[f"g{s}{i}"] = {"turn": [(Z, s * (gills + 0.16 * math.sin(ph * 2 * math.pi + i)))]}
        return p
    m.shape("idle0", pose(0, 0.0)); m.shape("idle1", pose(0.5, 0.012, gills=0.15))
    for n in range(4):
        m.shape(f"walk{n}", pose(n / 4, 0.055))
    m.shape("wind", pose(0.2, 0.0, 0.75, 0.5, gills=0.5)); m.shape("strike", pose(0.6, 0.0, -0.22, -0.3, gills=-0.3)); m.shape("hurt", pose(0.4, 0.02, 0.2, 0.3, 0.3, -0.4)); m.shape("dead", pose(0.1, 0.0, -0.1, 0.4, 0.42, -0.8))
    return m


def worm():
    """Up out of the ash: a neck of hard rings, a mouth that opens in four, teeth all the way round, heat inside"""
    m = Model(crease=52)
    ring, soft, dark, tooth, hot = (m.colour(0x7a4a4a), m.colour(0xb06a62), m.colour(0x3c2a2c), m.colour(0xe8d8bc), m.colour(0xff7a3a, 127))
    P = [Vector(p) for p in ((0, -0.04, -0.3), (0, 0.2, -0.27), (0, 0.42, -0.2), (0, 0.6, -0.08), (0, 0.72, 0.08), (0, 0.78, 0.24))]; W = [0.27, 0.235, 0.21, 0.195, 0.19, 0.2]
    for i in range(5):
        m.joint(f"n{i}", None if i == 0 else f"n{i - 1}", P[i])
    path, size, on, col = [], [], [], []
    for i in range(5):
        a, b = P[i], P[i + 1]; w0, w1 = W[i], W[i + 1]
        for t, k in ((0.0, 0.84), (0.16, 1.08), (0.74, 0.98)):
            path.append(a.lerp(b, t)); size.append((w0 + (w1 - w0) * t) * k); on.append(f"n{i}"); col.append((soft, ring, dark)[len(path) % 3 - 1])
    path.append(P[5]); size.append(W[5] * 0.86); on.append("n4")
    m.tube(path, size, 10, lambda b, k: (ring if b % 3 != 2 else dark) if k in (0, 1, 2, 3, 4, 9) or b % 3 == 0 else soft, on, tip=hot, tail=False, paint=[0.8 if i % 3 == 0 else 1.05 for i in range(len(path))])
    for i in range(1, 5):                                              # a thorn at the back of each ring
        a = P[i]; way = (P[min(5, i + 1)] - P[i - 1]).normalized(); back = way.cross(Vector(X)).normalized(); back = back if back.z < 0 or back.y > 0 else -back; b = a + back * W[i] * 0.95 + way * 0.05
        m.tube([b - way * 0.05, b + back * 0.06, b + back * 0.13 - way * 0.05], [0.05, 0.03, 0], 4, [ring, tooth], f"n{i}", tail=False)
    way = (P[5] - P[4]).normalized(); up = way.cross(Vector(X)).normalized(); L = []
    for k in range(4):                                                  # the mouth's four leaves
        a = math.pi / 4 + k * math.pi / 2; d = Vector(X) * math.cos(a) + up * math.sin(a); s = Vector(X) * -math.sin(a) + up * math.cos(a); j = f"leaf{k}"; at = P[5] + d * 0.15; m.joint(j, "n4", at); L.append((j, d.cross(way)))
        rows = [[m.point(P[5] + way * z + d * o + s * w * q, j, c) for q in (-1, 0, 1)] for z, o, w, c in ((-0.02, 0.17, 0.14, 0.9), (0.13, 0.19, 0.12, 1.05))]; rows[0][1] = m.point(P[5] - way * 0.02 + d * 0.205, j, 0.95); rows[1][1] = m.point(P[5] + way * 0.13 + d * 0.225, j, 1.1); tip = m.point(P[5] + way * 0.3 + d * 0.06, j, 1.15); c0 = P[5] + way * 0.1
        for q in (0, 1):
            m.quad(rows[0][q], rows[0][q + 1], rows[1][q + 1], rows[1][q], ring, c0); m.quad(rows[0][q + 1], rows[0][q], rows[1][q], rows[1][q + 1], hot, c0 + d * 3); m.tri(rows[1][q], rows[1][q + 1], tip, dark, c0); m.tri(rows[1][q + 1], rows[1][q], tip, soft, c0 + d * 3)
        for q in (-1, 1):
            b = P[5] + way * 0.13 + d * 0.17 + s * 0.1 * q; t = [m.point(b + way * 0.03, j), m.point(b - way * 0.03, j), m.point(b - d * 0.1 + way * 0.01, j, 1.1)]; m.plate(t, tooth)

    def pose(ph, sway=0.05, lean=0.0, open_=0.0, sink=0.0, whip=0.0):
        p = {}
        for i in range(5):
            p[f"n{i}"] = {"turn": [(X, lean * (0.5 if i == 0 else 1) + whip * (i - 2) * 0.5), (Z, sway * math.sin(ph * 2 * math.pi - i * 0.8))]}
        p["n0"]["move"] = (0, -sink, 0)
        for j, k in L:
            p[j] = {"turn": [(k, -open_)]}
        return p
    m.shape("idle0", pose(0)); m.shape("idle1", pose(0.5, 0.05, 0.03, 0.12))
    for n in range(4):
        m.shape(f"walk{n}", pose(n / 4, 0.16, 0.06 + 0.05 * math.sin(n * math.pi / 2), 0.05, 0.05 + 0.05 * math.cos(n * math.pi / 2)))
    m.shape("wind", pose(0.2, 0.0, -0.2, 0.75, 0.04, 0.12)); m.shape("strike", pose(0.6, 0.0, 0.27, 0.2, 0.0, -0.05)); m.shape("hurt", pose(0.35, 0.22, -0.14, 0.4)); m.shape("dead", pose(0.15, 0.12, 0.42, 0.6, 0.12))
    return m


MAKE = {"spider": spider, "bat": bat, "shroom": shroom, "eel": eel, "jelly": jelly, "eye": eye, "orb": orb, "drone": drone, "salamander": salamander, "grub": grub, "worm": worm}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        MAKE[name]().save(os.path.join(os.path.abspath(out), name + ".json"))
