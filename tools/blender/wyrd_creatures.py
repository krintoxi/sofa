"""WYRD's creatures, made in Blender.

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
    m = Model(crease=48)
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


MAKE = {"spider": spider}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        MAKE[name]().save(os.path.join(os.path.abspath(out), name + ".json"))
