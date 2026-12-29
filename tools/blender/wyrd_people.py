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


def fingers(sd, grip):
    """the delver's hand, its fingers their own: closed round a haft that runs forward through (0, -0.09, 0), or hanging open.
    sd 1: the right (its back to -x), -1: the left"""
    m = part(58); R = m.role; X = lambda p: (p[0] * sd, p[1], p[2])
    m.tube([X(p) for p in ([(0, 0.024, 0), (0, -0.014, 0), (-0.007, -0.032, 0.002), (-0.02, -0.062, 0.0), (-0.027, -0.086, -0.001)] if grip else [(0, 0.024, 0), (0, -0.014, 0), (-0.003, -0.034, 0.002), (-0.006, -0.066, 0.001), (-0.004, -0.092, 0.0)])],
           [(0.022, 0.026), (0.0268, 0.0315), (0.029, 0.046), (0.02, 0.053), (0.013, 0.05)] if grip else [(0.022, 0.026), (0.0268, 0.0315), (0.027, 0.045), (0.022, 0.051), (0.015, 0.049)], 8, R["skin"], "j", paint=[0.8, 0.86, 0.98, 1.04, 1.0], up=U)
    for i, (z, long, r) in enumerate(((0.0385, 0.94, 0.0132), (0.0132, 1.0, 0.0138), (-0.0128, 0.96, 0.0132), (-0.0378, 0.8, 0.0116))):   # (the first finger to the front)
        if grip:                                                       # over the knuckles, under the haft and up to the palm again
            k = 0.9 + 0.1 * long; P = [(-0.022, -0.078, z), (-0.0385, -0.1, z), (-0.026, -0.13 * k, z * 0.98), (0.008, -0.1355 * k, z * 0.96), (0.033, -0.113, z * 0.95), (0.0325, -0.09, z * 0.95)]
            S = [r * 1.02, r * 1.1, r * 1.04, r, r * 0.95, r * 0.6]; T = [1, 1.12, 1.05, 0.96, 0.92, 0.9]
        else:                                                          # hanging, a little bent, each a little more than the one before
            b = 0.006 + 0.005 * i; P = [(-0.005, -0.08, z * 0.97), (-0.006, -0.108, z * 1.04), (-0.002 + b * 0.5, -0.108 - 0.03 * long, z * 1.05), (0.004 + b * 1.4, -0.108 - 0.054 * long, z * 1.02), (0.01 + b * 2, -0.108 - 0.068 * long, z)]
            S = [r * 0.98, r * 1.06, r, r * 0.92, r * 0.55]; T = [1, 1.1, 1.02, 1, 0.98]
        m.tube([X(p) for p in P], S, 6, R["skin"], "j", paint=T, up=U, tail=False)
    if grip:
        m.tube([X(p) for p in [(0.004, -0.022, 0.034), (0.026, -0.046, 0.05), (0.043, -0.074, 0.044), (0.049, -0.096, 0.026), (0.0475, -0.107, 0.012)]], [0.015, 0.0165, 0.0148, 0.0135, 0.008], 6, R["skin"], "j", paint=[0.95, 1, 1.06, 1.06, 1], up=(0, 1, 0), tail=False)
    else:
        m.tube([X(p) for p in [(0.002, -0.022, 0.034), (0.012, -0.05, 0.056), (0.018, -0.078, 0.064), (0.02, -0.1, 0.062)]], [0.015, 0.0155, 0.0135, 0.0075], 6, R["skin"], "j", paint=[0.95, 1.02, 1.05, 1.03], up=(0, 1, 0), tail=False)
    return done(m)


def pack():
    """The delver's pack on the trunk's joint: a soft bag that bellies at the foot, its flap buckled over it, a pocket, a roll of bedding strapped on top.
    Roles: cloth the leather, clothdark its shade, clothlight the flap, legs the bedding, belt the straps, metal the buckles"""
    m = part(50); R = m.role; q = math.pi / 10
    m.tube([(0, 0.06, -0.2), (0, 0.09, -0.21), (0, 0.18, -0.215), (0, 0.3, -0.205), (0, 0.385, -0.19), (0, 0.4, -0.185)], [(0.09, 0.05), (0.135, 0.078), (0.142, 0.084), (0.13, 0.07), (0.11, 0.05), (0.08, 0.03)], 10, lambda b, k: R["clothdark"] if b == 0 else R["cloth"], "j", up=U, turn=q, paint=[0.8, 0.95, 1.02, 1, 0.95, 0.9])
    lid = [(0.108, 0.41, -0.135), (0.128, 0.405, -0.2), (0.134, 0.37, -0.262), (0.132, 0.3, -0.292), (0.118, 0.225, -0.306), (0.07, 0.19, -0.31)]   # the flap, over the top and down the back of it
    row = [[m.point((x * k, y - abs(k) ** 3 * 0.012, z + abs(k) ** 2.2 * 0.05), "j", 1.06 - 0.1 * abs(k)) for k in (-1, -0.6, 0, 0.6, 1)] for x, y, z in lid]
    for a, b in zip(row, row[1:]):
        for i in range(4):
            m.quad(a[i], a[i + 1], b[i + 1], b[i], R["clothlight"], (0, 0.28, -0.2))
    for s in (-1, 1):                                                  # two straps down it, each with its buckle
        m.tube([(s * 0.058, 0.36, -0.271), (s * 0.058, 0.25, -0.309), (s * 0.058, 0.17, -0.306)], [(0.011, 0.005)] * 3, 4, R["belt"], "j", up=U, turn=math.pi / 4)
        m.tube([(s * 0.058, 0.232, -0.314), (s * 0.058, 0.206, -0.316)], [(0.018, 0.006)] * 2, 4, R["metal"], "j", up=U, turn=math.pi / 4)
    m.tube([(0, 0.155, -0.29), (0, 0.095, -0.302)], [(0.07, 0.022), (0.078, 0.026)], 8, R["cloth"], "j", up=U, turn=math.pi / 8, paint=[1, 0.95])
    X = [-0.215, -0.205, -0.12, -0.11, 0.0, 0.11, 0.12, 0.205, 0.215]; W = [0.05, 0.062, 0.064, 0.057, 0.066, 0.057, 0.064, 0.062, 0.05]
    m.tube([(x, 0.468 - 0.35 * x * x, -0.215) for x in X], W, 9, lambda b, k: R["belt"] if b in (2, 5) else R["legs"], "j", up=(0, 1, 0), paint=[0.8, 1, 1.04, 0.95, 1.05, 0.95, 1.04, 1, 0.8], tip=R["clothdark"], tail=R["clothdark"])
    return done(m)


def breast():
    """The delver's own breastplate: a chest that swells to a keel down its middle, a waist of three laps, a gorget with its edge turned over"""
    m = part(38); R = m.role; n = 14
    rows = [(-0.05, 0.176, 0.128, 0), (0.0, 0.189, 0.14, 0), (0.004, 0.179, 0.132, 0), (0.06, 0.191, 0.146, 0), (0.064, 0.183, 0.139, 0), (0.15, 0.205, 0.16, 0.006), (0.24, 0.235, 0.182, 0.014), (0.33, 0.25, 0.186, 0.014), (0.41, 0.242, 0.162, 0.008), (0.462, 0.196, 0.134, 0), (0.482, 0.165, 0.12, 0)]
    paint = [0.85, 1.06, 0.82, 1.06, 0.82, 0.97, 1.05, 1.1, 1.06, 1.04, 1.1]; ring = []
    for (y, w, d, keel), t in zip(rows, paint):
        ring.append([m.point((math.sin(a) * w, y, math.cos(a) * d + (keel if k == 0 else 0)), "j", t + (0.06 if k == 0 and keel else 0)) for k, a in enumerate(2 * math.pi * k / n for k in range(n))])
    for b in range(len(ring) - 1):
        for k in range(n):
            q = (k + 1) % n; c = R["trim"] if b == 9 else R["platedark"] if b in (1, 3) else R["platelight"] if b in (5, 6, 7) and k in (0, n - 1) else R["plate"]
            m.quad(ring[b][k], ring[b][q], ring[b + 1][q], ring[b + 1][k], c, (0, (rows[b][0] + rows[b + 1][0]) / 2, 0))
    rings(m, [(0.465, 0.128, 0.12), (0.535, 0.12, 0.116, 0, 0.004), (0.546, 0.122, 0.118, 0, 0.004), (0.546, 0.102, 0.099, 0, 0.004), (0.48, 0.087, 0.086)], 12, [R["plate"], R["trim"], R["trim"], R["platedark"]], paint=[0.82, 1.06, 1.12, 1, 0.6], tail=False, tip=False)
    return done(m)


def cape():
    """A cloak from both shoulders to the calf, in folds that open toward the hem. cloth the outside, clothdark the lining, trim the edge"""
    m = part(70); R = m.role; U_, V = 13, 8; g = []
    for j in range(V):
        v = j / (V - 1); y = 0.485 - 0.98 * v ** 1.06; row = []
        for i in range(U_):
            u = i / (U_ - 1) * 2 - 1; a = u * (1.02 - 0.2 * v); wide = 0.225 + 0.125 * v; fold = math.cos(u * math.pi * 3) * (0.006 + 0.03 * v)
            row.append(((math.sin(a) * wide * 1.12), y - 0.02 * v * math.cos(u * math.pi * 3) - 0.055 * (abs(u) ** 2.4) * (1 - v), -(math.cos(a) * (0.135 + 0.15 * v) + 0.03 + fold), 1.0 + 0.1 * math.cos(u * math.pi * 3) * (0.3 + v)))
        g.append(row)
    A = [[m.point(p[:3], "j", p[3]) for p in r] for r in g]; B = [[m.point((p[0], p[1], p[2] + 0.006), "j", 0.8) for p in r] for r in g]
    for j in range(V - 1):
        for i in range(U_ - 1):
            c = R["trim"] if j == V - 2 else R["cloth"]; far = Vector((0, g[j][i][1], 4.0))
            m.quad(A[j][i], A[j][i + 1], A[j + 1][i + 1], A[j + 1][i], c, far); m.quad(B[j][i], B[j][i + 1], B[j + 1][i + 1], B[j + 1][i], R["clothdark"], (0, g[j][i][1], -4.0))
    return done(m)


MAKE = {"pbreast": breast, "ppack": pack, "pcape": cape, "phgripr": lambda: fingers(1, True), "phgripl": lambda: fingers(-1, True), "phopenr": lambda: fingers(1, False), "phopenl": lambda: fingers(-1, False), "btrunk": trunk, "bskirt": skirt, "barm": arm, "bfore": fore, "bthigh": thigh, "bshin": shin, "bfoot": foot, "bhand": hand, "sclaw": claw, "sribs": ribs, "spelvis": pelvis, "sskull": skull,
        "supper": lambda: longbone(0.3, 0.024), "slower": lambda: longbone(0.27, 0.021), "sthigh": lambda: longbone(0.44, 0.029), "sshin": lambda: longbone(0.43, 0.026)}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        MAKE[name]().save(os.path.join(os.path.abspath(out), name + ".json"), ground=False)
