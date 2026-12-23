"""What WYRD's halls are furnished with, made in Blender for the fuller look: chiselled rocks, ferns, coral, bones, caps
and spikes. Their colours are roles (the red says which); the game fills them in from the hall's own.

    blender -b --factory-startup -P tools/blender/wyrd_halls.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/wyrd_halls.json --into deploy/sofa-box/games/wyrd/index.html
"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from model_kit import Model, Vector


def part(crease=48, roles=4):
    m = Model(crease=crease); m.joint("j", None, (0, 0, 0)); m.role = [m.colour(i << 16) for i in range(roles)]; return m


def done(m):
    m.shape("idle0", {}); return m


def chisel(m, pts, bevel, pick):
    """The hull of some points with its edges worn round, into the model; pick(normal, middle) says a face's colour"""
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    got = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(9), verts=bm.verts, edges=bm.edges)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=bm.faces); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)
    bm.normal_update(); bm.verts.index_update(); at = {}
    mid = sum((v.co for v in bm.verts), Vector((0, 0, 0))) / len(bm.verts)
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y < 0.02 and f.normal.y < -0.8:                            # (what it stands on is never seen)
            continue
        ks = []
        for v in f.verts:
            if v.index not in at:
                at[v.index] = m.point(v.co, "j", 0.9 + 0.12 * min(1, max(0, v.co.y)))
            ks.append(at[v.index])
        m.tri(ks[0], ks[1], ks[2], m.role[pick(f.normal, c)], mid)
    bm.free()


def rock(seed):
    """A boulder a metre round and about a metre high, broken along flat faces, its corners worn; a smaller one against it"""
    r = random.Random(seed); m = part(46)
    pick = lambda n, c: 2 if n.y > 0.72 else 1 if (n.x * 0.7 + n.z * 0.4) > 0.25 else 0
    pts = []
    for k in range(9):                                                   # a foot broader than its shoulders, and a crown pushed to one side
        a = 2 * math.pi * (k + r.uniform(-0.25, 0.25)) / 9; pts.append((math.cos(a) * r.uniform(0.86, 1.04), 0.0, math.sin(a) * r.uniform(0.86, 1.04)))
        pts.append((math.cos(a + 0.2) * r.uniform(0.74, 0.98), r.uniform(0.35, 0.62), math.sin(a + 0.2) * r.uniform(0.74, 0.98)))
    ox, oz = r.uniform(-0.2, 0.2), r.uniform(-0.2, 0.2)
    for k in range(5):
        a = 2 * math.pi * (k + r.uniform(-0.3, 0.3)) / 5; pts.append((ox + math.cos(a) * r.uniform(0.32, 0.52), r.uniform(0.84, 1.02), oz + math.sin(a) * r.uniform(0.32, 0.52)))
    chisel(m, pts, 0.055, pick)
    a = r.uniform(0, 6.28); cx, cz = math.cos(a) * 0.95, math.sin(a) * 0.95; pts = []
    for k in range(6):
        b = 2 * math.pi * (k + r.uniform(-0.2, 0.2)) / 6; pts.append((cx + math.cos(b) * 0.34, 0, cz + math.sin(b) * 0.34)); pts.append((cx + math.cos(b + 0.4) * r.uniform(0.16, 0.27), r.uniform(0.26, 0.4), cz + math.sin(b + 0.4) * r.uniform(0.16, 0.27)))
    chisel(m, pts, 0.03, pick)
    return done(m)


def fern():
    """Seven fronds that rise, arch over and hang, each folded along its rib"""
    m = part(60)
    for k in range(7):
        a = 2 * math.pi * k / 7 + 0.2 * (k % 3); long = 0.95 - 0.13 * (k % 3); high = 0.62 + 0.12 * (k % 2); d = Vector((math.cos(a), 0, math.sin(a))); s = Vector((-math.sin(a), 0, math.cos(a)))
        root = m.point((0, 0.02, 0), "j", 0.45); rows = []
        for t, w, c in ((0.36, 0.13, 0.8), (0.72, 0.15, 1.05)):
            c0 = d * (long * t) + Vector((0, high * math.sin(t * 2.5), 0))
            rows.append([m.point(c0 + s * w - Vector((0, 0.05, 0)), "j", c * 0.92), m.point(c0 + Vector((0, 0.02, 0)), "j", c * 1.1), m.point(c0 - s * w - Vector((0, 0.05, 0)), "j", c * 0.92)])
        tip = m.point(d * long * 1.04 + Vector((0, high * math.sin(2.72), 0)), "j", 1.15); col = m.role[k % 2]
        for i, j in ((0, 1), (1, 2)):
            for tri in ((root, rows[0][i], rows[0][j]), (rows[0][i], rows[1][i], rows[1][j]), (rows[0][i], rows[1][j], rows[0][j]), (rows[1][i], tip, rows[1][j])):
                m.tri(*tri, col); m.tri(tri[0], tri[2], tri[1], col)
    return done(m)


def coral():
    """A stand of coral: four stems that lean out and fork, each fork's end swollen and pale"""
    m = part(66)
    for k in range(4):
        a = k * 1.7; h = 0.62 + 0.13 * k; o = Vector((math.cos(a) * 0.2, 0, math.sin(a) * 0.2)); d = Vector((math.cos(a), 0, math.sin(a)))
        neck = o + d * 0.1 + Vector((0, h * 0.55, 0))
        m.tube([o, o + d * 0.03 + Vector((0, h * 0.25, 0)), neck], [0.1, 0.066, 0.07], 5, m.role[0], "j", up=(0, 0, 1), tip=False, tail=False, paint=[0.6, 0.85, 1])
        for s in (-1, 1):
            e = Vector((math.cos(a + s * 1.1), 0, math.sin(a + s * 1.1))); top = neck + e * 0.16 + Vector((0, h * (0.42 + 0.1 * s), 0))
            m.tube([neck - Vector((0, 0.03, 0)), neck + e * 0.12 + Vector((0, h * 0.16, 0)), top, top + Vector((0, 0.05, 0))], [0.056, 0.045, 0.062, 0], 5, [m.role[0], m.role[1], m.role[1]], "j", up=(0, 0, 1), tip=False, tail=None, paint=[0.9, 1, 1.12, 1.15])
    return done(m)


def bones():
    """What was left of somebody: two long bones, three ribs standing out of the ground"""
    m = part(64)
    for x, z, a, l in ((-0.32, 0.12, 0.5, 0.62), (0.3, 0.3, 2.2, 0.5)):
        d = Vector((math.cos(a), 0, math.sin(a))); c = Vector((x, 0.05, z))
        m.tube([c - d * l * 0.56, c - d * l * 0.5, c - d * l * 0.36, c + d * l * 0.36, c + d * l * 0.5, c + d * l * 0.56], [0.03, 0.062, 0.032, 0.03, 0.06, 0.03], 5, m.role[0], "j", tip=None, tail=None)
    for k in range(3):
        x = -0.14 + k * 0.17; h = 0.44 - 0.07 * k
        m.tube([(x, -0.02, -0.3), (x + 0.02, h * 0.72, -0.34), (x + 0.03, h, -0.16), (x + 0.02, h * 0.82, 0.04)], [0.035, 0.034, 0.028, 0], 4, m.role[0], "j", up=(1, 0, 0), tip=False, tail=None, paint=[0.6, 0.9, 1.08, 1.12])
    return done(m)


def caps():
    """A tall cap on a leaning stem, its rim rolled under and its gills showing, and a young one by it"""
    m = part(58)
    for x, z, s, lean in ((0, 0, 1.0, 0.05), (0.3, 0.2, 0.46, 0.12)):
        P = lambda dx, y, dz=0: (x + dx * s, y * s, z + dz * s)
        m.tube([P(0, 0), P(lean * 0.4, 0.2), P(lean, 0.62), P(lean, 0.8)], [0.15 * s, 0.1 * s, 0.075 * s, 0.09 * s], 6, m.role[0], "j", up=(0, 0, 1), tip=False, tail=False, paint=[0.75, 0.95, 1, 0.7])
        m.tube([P(lean, 0.83), P(lean, 0.74), P(lean, 0.79), P(lean, 0.9), P(lean, 1.0), P(lean, 1.05)], [0.08 * s, 0.46 * s, 0.55 * s, 0.47 * s, 0.24 * s, 0], 10, [m.role[1], m.role[2], m.role[2], m.role[2], m.role[2]], "j", up=(0, 0, 1), tip=False, tail=None, paint=[0.5, 0.72, 0.95, 1.05, 1.12, 1.15])
    return done(m)


def spikes():
    """Three fangs of black glass, split along flat faces, the tallest leaning over the rest"""
    r = random.Random(11); m = part(30)
    for k in range(3):
        a = k * 2.2; h = 0.9 + 0.42 * k; o = Vector((math.cos(a) * 0.3, 0, math.sin(a) * 0.3)); lean = Vector((math.cos(a) * 0.16 * h, 0, math.sin(a) * 0.16 * h)); pts = []
        for y, w in ((0, 0.24), (0.42, 0.18), (0.75, 0.1)):
            for q in range(5):
                b = 2 * math.pi * (q + r.uniform(-0.2, 0.2)) / 5; pts.append(o + lean * y + Vector((math.cos(b) * w, h * y, math.sin(b) * w)))
        pts.append(o + lean + Vector((0, h, 0)))
        chisel(m, pts, 0.016, lambda n, c: 1 if n.x * 0.6 + n.y * 0.5 > 0.3 else 0)
    return done(m)


MAKE = {"hrock1": lambda: rock(3), "hrock2": lambda: rock(8), "hrock3": lambda: rock(21), "hfern": fern, "hcoral": coral, "hbones": bones, "hcaps": caps, "hspikes": spikes}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; out, names = args[0], args[1:] or list(MAKE)
    for name in names:
        MAKE[name]().save(os.path.join(os.path.abspath(out), name + ".json"))
