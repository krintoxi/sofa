"""Kharrow's people, made in Blender a part at a time: each stands on one of the skeleton's joints (Low3D's Rig.HUMAN) and is
built about it, so the game puts the parts together, colours them from what's worn and moves them.

    blender -b --factory-startup -P tools/blender/wyrd_people.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/wyrd_people.json --into deploy/sofa-box/games/wyrd/index.html

A part's colours are roles, not colours: the red says which (see ROLE; the game has the same list, in the same order: `wear` in buildBody).
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_kit import Model, Vector

ROLE = ["cloth", "clothdark", "clothlight", "skin", "legs", "boots", "boottop", "belt", "metal", "bone", "bonedark",
        "lit", "hair", "hairdark", "white", "iris", "lip", "skindark", "helm", "helmdark", "trim", "plate", "platedark", "platelight"]
LIT = {"lit": 127}                                                    # (its own light, whatever colour it's given)
U = (0, 0, 1)


def part(crease=52):
    m = Model(crease=crease); m.joint("j", None, (0, 0, 0)); m.role = {r: m.colour(i << 16, LIT.get(r, 0)) for i, r in enumerate(ROLE)}; return m


def rings(m, rows, sides, col, turn=0.0, paint=None, tip=False, tail=False):
    """rows: (y, half width, half depth, x, z) from the top down or the bottom up"""
    rows = [tuple(r) + (0.0,) * (5 - len(r)) for r in rows]
    return m.tube([(x, y, z) for y, _, _, x, z in rows], [(w, d) for _, w, d, _, _ in rows], sides, col, "j", paint=paint, turn=turn, up=U, tip=tip, tail=tail)


def done(m):
    m.shape("idle0", {}); return m


def trunk():
    """A chest broad at the shoulders and narrow at the waist, a tunic drawn over it: a seam down the front, a fold at each side"""
    m = part(56); R = m.role; n = 12
    front = lambda b, k: R["clothdark"] if k in (2, 3) and b < 4 else R["clothlight"] if b == 4 else R["cloth"]
    rings(m, [(-0.04, 0.158, 0.112), (0.08, 0.166, 0.118, 0, 0.004), (0.22, 0.2, 0.14, 0, 0.012), (0.345, 0.232, 0.148, 0, 0.01), (0.435, 0.226, 0.124, 0, 0), (0.492, 0.104, 0.09, 0, -0.004)], n, front, turn=0,
          paint=[0.82, 0.92, 1.0, 1.05, 1.04, 0.95], tip=None)
    # a collar standing a little off the neck
    rings(m, [(0.478, 0.098, 0.09), (0.525, 0.088, 0.082), (0.515, 0.066, 0.062)], 10, [R["clothlight"], R["clothdark"]], paint=[0.9, 1.05, 0.7])
    return done(m)


def skirt():
    """The belt, and the tunic's skirt under it: it stands off the hips, longer behind, slit at the sides"""
    m = part(50); R = m.role; n = 12
    rings(m, [(0.05, 0.17, 0.122), (0.055, 0.178, 0.13), (0.118, 0.176, 0.128), (0.123, 0.166, 0.12)], n, R["belt"], paint=[0.8, 1, 1.05, 0.9])
    top = [m.point((math.cos(a) * 0.17, 0.06, math.sin(a) * 0.124), "j", 0.72) for a in [2 * math.pi * k / n for k in range(n)]]
    mid = [m.point((math.cos(a) * (0.2 + 0.006 * (k % 2)), -0.08, math.sin(a) * (0.152 + 0.01 * (k % 2))), "j", 1.0 if k % 2 else 0.86) for k, a in enumerate([2 * math.pi * k / n for k in range(n)])]
    low = [m.point((math.cos(a) * (0.226 + 0.012 * (k % 2)), -0.215 - (0.03 if math.sin(a) < -0.2 else 0) - 0.014 * (k % 2), math.sin(a) * (0.178 + 0.014 * (k % 2))), "j", 1.06 if k % 2 else 0.9) for k, a in enumerate([2 * math.pi * k / n for k in range(n)])]
    for k in range(n):
        q = (k + 1) % n
        m.quad(top[k], top[q], mid[q], mid[k], R["cloth"], (0, 0, 0)); m.quad(mid[k], mid[q], low[q], low[k], R["cloth"], (0, -0.1, 0))
        m.quad(low[q], low[k], mid[k], mid[q], R["clothdark"], (math.cos(2 * math.pi * (k + 0.5) / n) * 3, -0.1, math.sin(2 * math.pi * (k + 0.5) / n) * 3))   # (its inside)
    b = [m.point(p, "j", 1.1) for p in ((-0.036, 0.045, 0.136), (0.036, 0.045, 0.136), (0.036, 0.13, 0.134), (-0.036, 0.13, 0.134))]; m.quad(*b, R["metal"], (0, 0.09, 0))
    return done(m)


def arm():
    """A sleeve full at the shoulder, drawn in above the elbow and rolled"""
    m = part(56); R = m.role
    rings(m, [(0.05, 0.03, 0.036, 0, 0), (0.026, 0.06, 0.07), (-0.04, 0.074, 0.084), (-0.13, 0.07, 0.077), (-0.22, 0.056, 0.06), (-0.232, 0.066, 0.07), (-0.272, 0.064, 0.068), (-0.285, 0.05, 0.052)], 8,
          lambda b, k: R["clothlight"] if b in (4, 5, 6) else R["cloth"], turn=math.pi / 8, paint=[1.05, 1.05, 1, 0.95, 0.82, 1, 1, 0.75], tail=None)
    return done(m)


def fore():
    """A forearm: full under the elbow, narrow at the wrist"""
    m = part(60); R = m.role
    rings(m, [(0.04, 0.044, 0.046), (-0.03, 0.054, 0.056), (-0.1, 0.053, 0.056, 0, 0.004), (-0.2, 0.04, 0.043), (-0.275, 0.033, 0.038)], 8, R["skin"], turn=math.pi / 8, paint=[0.8, 0.95, 1.05, 1, 0.9])
    return done(m)


def thigh():
    m = part(60); R = m.role
    rings(m, [(0.05, 0.078, 0.086), (-0.08, 0.09, 0.098, 0, 0.004), (-0.24, 0.075, 0.084, 0, 0.004), (-0.36, 0.062, 0.068), (-0.45, 0.058, 0.064, 0, 0.004)], 8, R["legs"], turn=math.pi / 8, paint=[0.7, 0.88, 1, 1, 1])
    return done(m)


def shin():
    """The knee, and a tall boot with its top turned down"""
    m = part(56); R = m.role
    rings(m, [(0.045, 0.05, 0.056, 0, 0.004), (0.0, 0.06, 0.068, 0, 0.008), (-0.09, 0.056, 0.064, 0, -0.004)], 8, R["legs"], turn=math.pi / 8, paint=[1, 1.06, 0.8])
    rings(m, [(-0.07, 0.066, 0.076, 0, -0.004), (-0.066, 0.077, 0.087, 0, -0.004), (-0.135, 0.074, 0.086, 0, -0.006), (-0.14, 0.062, 0.074, 0, -0.006)], 8, R["boottop"], turn=math.pi / 8, paint=[0.75, 1.08, 1, 0.75])
    rings(m, [(-0.13, 0.062, 0.076, 0, -0.008), (-0.24, 0.06, 0.074, 0, -0.012), (-0.35, 0.05, 0.058), (-0.44, 0.054, 0.062, 0, 0.004)], 8, R["boots"], turn=math.pi / 8, paint=[0.82, 1.02, 0.95, 0.9])
    return done(m)


def foot():
    """A boot's foot: a heel, a rise over the arch, a round toe, a sole a shade darker"""
    m = part(58); R = m.role
    m.tube([(0, -0.02, -0.085), (0, -0.02, -0.05), (0, -0.015, 0.02), (0, -0.032, 0.1), (0, -0.045, 0.165), (0, -0.05, 0.195)], [(0.034, 0.036), (0.054, 0.052), (0.056, 0.056), (0.062, 0.042), (0.05, 0.028), 0], 8,
           lambda b, k: R["belt"] if k in (5, 6) else R["boots"], "j", turn=0, tail=None, paint=[0.95, 1, 1, 1.05, 1.08, 1])
    return done(m)


def hand():
    """A closed hand: a palm, four fingers curled as one with their knuckles, a thumb across them"""
    m = part(54); R = m.role
    rings(m, [(0.02, 0.03, 0.034), (-0.03, 0.036, 0.046, 0, 0.002), (-0.075, 0.038, 0.05, 0, 0.004), (-0.112, 0.03, 0.04, 0, 0.004)], 7, R["skin"], paint=[0.85, 1, 1.08, 0.95], turn=math.pi / 7, tail=None)
    for s in (-1, 1):
        m.tube([(s * 0.03, -0.035, 0.03), (s * 0.02, -0.062, 0.058), (0, -0.082, 0.058)], [0.015, 0.017, 0.013], 4, R["skin"], "j", up=(1, 0, 0), tip=False, tail=None, paint=[0.9, 1.08, 1])
    return done(m)


def claw():
    """A hand of bones: a wrist, three fingers bent round, a thumb"""
    m = part(64); R = m.role
    m.tube([(0, 0.01, 0), (0, -0.045, 0.002)], [(0.026, 0.02), (0.036, 0.024)], 5, R["bone"], "j", up=U)
    for x, z in ((-0.026, 0.0), (0.0, 0.006), (0.026, 0.0), (0.03, -0.02)):
        k = 0.7 if z < 0 else 1; m.tube([(x, -0.04, z), (x * 1.25, -0.04 - 0.05 * k, z + 0.012), (x * 1.1, -0.04 - 0.074 * k, z + 0.042 * k)], [0.009, 0.01, 0.005], 4, R["bone"], "j", up=(1, 0, 0), tip=False, tail=None)
    return done(m)


def ribs():
    """What's left of a chest: a spine, four pairs of ribs that curve round to a breastbone, the shoulders' blades"""
    m = part(64); R = m.role
    m.tube([(0, -0.06, -0.03), (0, 0.12, -0.075), (0, 0.32, -0.08), (0, 0.52, -0.01)], [0.034, 0.036, 0.036, 0.03], 5, R["bonedark"], "j", up=U, tip=False, tail=False)
    m.tube([(0, 0.16, 0.115), (0, 0.4, 0.105)], [(0.022, 0.012), (0.034, 0.014)], 4, R["bone"], "j", up=U, turn=math.pi / 4)
    for s in (-1, 1):
        for i, (y, w, d) in enumerate(((0.12, 0.13, 0.1), (0.21, 0.162, 0.118), (0.3, 0.172, 0.12), (0.385, 0.15, 0.105))):
            m.tube([(s * 0.02, y + 0.05, -0.085), (s * w * 0.8, y + 0.045, -0.07), (s * w, y, 0.02), (s * w * 0.62, y - 0.035, d), (s * 0.02, y - 0.01 + 0.02 * (i > 1), d + 0.004)], [(0.013, 0.02), (0.015, 0.022), (0.015, 0.022), (0.013, 0.02), (0.01, 0.016)], 4, R["bone"], "j", tip=False, tail=False, paint=[0.7, 0.9, 1.05, 1.1, 1])
        m.tube([(0, 0.45, 0.07), (s * 0.12, 0.47, 0.05), (s * 0.215, 0.455, 0.0)], [0.014, 0.017, 0.02], 4, R["bone"], "j")
        a = [m.point(p, "j", c) for p, c in (((s * 0.06, 0.42, -0.1), 1), ((s * 0.19, 0.45, -0.07), 1.05), ((s * 0.08, 0.22, -0.115), 0.85))]; m.plate(a, R["bone"])
    return done(m)


def pelvis():
    m = part(60); R = m.role
    m.tube([(0, 0.13, -0.03), (0, -0.02, -0.05)], [0.034, 0.045], 5, R["bonedark"], "j", up=U)
    for s in (-1, 1):
        m.tube([(s * 0.03, 0.0, -0.06), (s * 0.13, 0.06, -0.02), (s * 0.155, 0.02, 0.05), (s * 0.08, -0.08, 0.06), (s * 0.015, -0.1, 0.06)], [0.03, (0.03, 0.05), (0.026, 0.045), 0.026, 0.02], 5, R["bone"], "j", tail=None)
        rag = [m.point(p, "j", c) for p, c in (((s * 0.02, 0.05, 0.08), 0.9), ((s * 0.17, 0.05, 0.055), 0.9), ((s * 0.185, -0.16, 0.075), 1.05), ((s * 0.1, -0.3, 0.1), 1.1), ((s * 0.03, -0.2, 0.105), 1))]; m.plate(rag, R["cloth"], R["clothdark"])
        rag = [m.point(p, "j", c) for p, c in (((s * 0.01, 0.05, -0.09), 0.9), ((s * 0.17, 0.05, -0.05), 0.9), ((s * 0.19, -0.2, -0.08), 1.05), ((s * 0.09, -0.34, -0.13), 1.1), ((s * 0.01, -0.22, -0.13), 1))]; m.plate(rag, R["clothdark"], R["cloth"])
    return done(m)


def longbone(length, r):
    m = part(64); R = m.role
    rings(m, [(0.03, r * 0.9, r * 0.9), (0.0, r * 1.6, r * 1.45), (-0.05, r * 0.8, r * 0.8), (-length * 0.55, r * 0.68, r * 0.7), (-length + 0.05, r * 0.85, r * 0.85), (-length, r * 1.5, r * 1.3), (-length - 0.025, r * 0.8, r * 0.8)], 6, R["bone"], paint=[0.95, 1.05, 0.88, 0.95, 0.9, 1.05, 0.9], tip=None, tail=None)
    return done(m)


def skull():
    """A skull: a high crown, a brow over deep sockets, cheekbones, a jaw hung a little open with teeth in it"""
    m = part(50); R = m.role
    m.tube([(0, 0.17, -0.155), (0, 0.18, -0.12), (0, 0.19, -0.02), (0, 0.185, 0.07), (0, 0.17, 0.118)], [(0.04, 0.04), (0.11, 0.1), (0.142, 0.13), (0.125, 0.112), (0.09, 0.066)], 10, R["bone"], "j", tail=None, paint=[0.92, 1, 1.08, 1.05, 0.9], turn=math.pi / 10)
    for s in (-1, 1):                                                  # sockets: hollows, dark inside; the cheekbone under each
        c = Vector((s * 0.052, 0.165, 0.128)); ring = [m.point(c + Vector((math.cos(a) * 0.034, math.sin(a) * 0.03, -abs(math.cos(a)) * 0.012 * 1)), "j", 0.5) for a in [2 * math.pi * k / 6 for k in range(6)]]; mid = m.point(c + Vector((0, 0, -0.012)), "j", 0.25)
        for k in range(6):
            m.tri(ring[k], ring[(k + 1) % 6], mid, R["bonedark"], c + Vector((0, 0, -0.5)))
        m.tube([(s * 0.02, 0.125, 0.135), (s * 0.075, 0.115, 0.112), (s * 0.122, 0.13, 0.03)], [(0.014, 0.014), (0.02, 0.018), (0.012, 0.016)], 4, R["bone"], "j")
        m.tube([(s * 0.108, 0.13, 0.0), (s * 0.1, 0.045, 0.02), (s * 0.055, 0.012, 0.105), (0, 0.01, 0.125)], [(0.01, 0.024), (0.014, 0.026), (0.014, 0.022), (0.012, 0.022)], 4, R["bone"], "j", tip=False)
    m.tube([(0, 0.14, 0.13), (0, 0.075, 0.135)], [(0.05, 0.02), (0.045, 0.016)], 6, R["bone"], "j", up=U)
    for x in (-0.03, -0.01, 0.01, 0.03):
        t = [m.point((x - 0.008, 0.08, 0.152 - abs(x) * 0.2), "j", 1.1), m.point((x + 0.008, 0.08, 0.152 - abs(x) * 0.2), "j", 1.1), m.point((x, 0.052, 0.15 - abs(x) * 0.2), "j", 1.1)]; m.tri(t[0], t[1], t[2], R["bone"], (0, 0.07, 0))
    nose = [m.point(p, "j", 0.3) for p in ((-0.014, 0.118, 0.1535), (0.014, 0.118, 0.1535), (0, 0.15, 0.1525))]; m.tri(*nose, R["bonedark"], (0, 0.12, 0))
    return done(m)


MAKE = {"btrunk": trunk, "bskirt": skirt, "barm": arm, "bfore": fore, "bthigh": thigh, "bshin": shin, "bfoot": foot, "bhand": hand, "sclaw": claw, "sribs": ribs, "spelvis": pelvis, "sskull": skull,
        "supper": lambda: longbone(0.3, 0.024), "slower": lambda: longbone(0.27, 0.021), "sthigh": lambda: longbone(0.44, 0.029), "sshin": lambda: longbone(0.43, 0.026)}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        MAKE[name]().save(os.path.join(os.path.abspath(out), name + ".json"), ground=False)
