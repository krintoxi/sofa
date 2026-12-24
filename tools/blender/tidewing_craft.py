"""Tidewing's four skimmers, made in Blender: a hull, a rider, two floats on arms, a tail wing and a jet or two.

    blender -b --factory-startup -P tools/blender/tidewing_craft.py -- OUT_DIR [name …]
    python3 tools/low3d-models.py OUT_DIR tools/blender/tidewing_craft.json --into deploy/sofa-box/games/tidewing/index.html

Colours are roles, by number in the red (ROLES); the game fills them in from each racer's own. Each skimmer has seven
shapes, eased between as it moves: idle0; left and right (leaning into a turn: a float up, a float down, the tail's flaps
over, the rider with it); go (the boost: the rider flat, the wing down, the jet open); air (off a crest: the floats hang,
the rider up); hit (a knock); brake. Sizes are the game's own, in metres: +z is ahead, the water is at y = 0.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model_kit import Model, Vector

TAU = 2 * math.pi
ROLES = ["paint", "paintdark", "paintlight", "trim", "trimdark", "belly", "glass", "metal", "metaldark", "suit", "suitdark", "helmet", "visor", "jet", "lamp"]
LIT = {"jet": 127, "lamp": 127}


class Craft(Model):
    def __init__(self, crease=34):
        super().__init__(crease=crease)
        self.role = {r: self.colour(i << 16, LIT.get(r, 0)) for i, r in enumerate(ROLES)}

    def loft(self, secs, n, col, on="hull", box=0.72, nose=None, tail=None):
        """A skin through sections across the way it goes: (z, middle x, middle y, half width, up, down, how light).
        box: 1 round, less squarer. col(band, angle 0 … 1 from its right side, over the top)"""
        rings = []
        for z, x, y, w, up, dn, pt in secs:
            ring = []
            for k in range(n):
                a = TAU * (k + 0.5) / n; c, s = math.cos(a), math.sin(a)
                px = math.copysign(abs(c) ** box, c) * w; py = math.copysign(abs(s) ** box, s) * (up if s > 0 else dn)
                ring.append(self.point((x + px, y + py, z), on, pt * (0.8 if s < -0.3 else 1.0)))
            rings.append(ring)
        for b in range(len(rings) - 1):
            mid = Vector(((secs[b][1] + secs[b + 1][1]) / 2, (secs[b][2] + secs[b + 1][2]) / 2, (secs[b][0] + secs[b + 1][0]) / 2))
            for k in range(n):
                q = (k + 1) % n; self.quad(rings[b][k], rings[b][q], rings[b + 1][q], rings[b + 1][k], col(b, (k + 1) / n), mid)
        for ring, sec, c, d in ((rings[0], secs[0], nose, -0.3), (rings[-1], secs[-1], tail, 0.3)):
            if c is None:
                continue
            hub = self.point((sec[1], sec[2], sec[0]), on, sec[6])
            for k in range(n):
                self.tri(ring[k], ring[(k + 1) % n], hub, c, (sec[1], sec[2], sec[0] + d))
        return rings

    def foil(self, spans, col, on, tipcol=None, under=None):
        """A wing: spans of (x, y, z of its front, z of its back, how thick, joint or None)"""
        rows = []
        for sp in spans:
            x, y, zf, zb, t = sp[:5]; j = sp[5] if len(sp) > 5 else on; zm = zf + (zb - zf) * 0.34
            rows.append([self.point((x, y, zf), j, 1.05), self.point((x, y + t * 0.6, zm), j, 1.0), self.point((x, y + t * 0.05, zb), j, 0.95), self.point((x, y - t * 0.4, zm), j, 0.72)])
        for b in range(len(rows) - 1):
            A, B = rows[b], rows[b + 1]; mid = sum((self.points[i] for i in A + B), Vector((0, 0, 0))) / 8; c = col[min(b, len(col) - 1)] if isinstance(col, list) else col
            for k in range(4):
                self.quad(A[k], A[(k + 1) % 4], B[(k + 1) % 4], B[k], c if k < 2 else (under if under is not None else c), mid)
        for row, other in ((rows[0], rows[1]), (rows[-1], rows[-2])):
            mid = sum((self.points[i] for i in other), Vector((0, 0, 0))) / 4; c = tipcol if tipcol is not None else (col[0] if isinstance(col, list) else col)
            self.quad(row[0], row[1], row[2], row[3], c, mid)
        return rows

    def fin(self, base, top, thick, col, on, tip=None):
        """An upright fin: base (x, y, z front, z back), top the same"""
        rows = []
        for (x, y, zf, zb), t in ((base, thick), (top, thick * 0.5)):
            zm = zf + (zb - zf) * 0.35; rows.append([self.point((x, y, zf), on, 1.05), self.point((x + t, y, zm), on), self.point((x, y, zb), on), self.point((x - t, y, zm), on)])
        mid = sum((self.points[i] for r in rows for i in r), Vector((0, 0, 0))) / 8
        for k in range(4):
            self.quad(rows[0][k], rows[0][(k + 1) % 4], rows[1][(k + 1) % 4], rows[1][k], col, mid)
        self.quad(*rows[1], col if tip is None else tip, mid)

    def pod(self, at, r, long, on, sides=8):
        """A jet: a ring of dark metal, its throat alight"""
        R = self.role; x, y, z = at
        self.tube([(x, y, z + long), (x, y, z + long * 0.45), (x, y, z), (x, y, z - r * 0.12)], [r * 0.8, r * 1.06, r, r * 0.86], sides, [R["metaldark"], R["metal"], R["metaldark"]], on, up=(0, 1, 0), tip=False, tail=R["metaldark"], paint=[0.8, 1, 0.95, 0.8])
        ring = [self.point((x + math.cos(TAU * k / sides) * r * 0.8, y + math.sin(TAU * k / sides) * r * 0.8, z - r * 0.02), on) for k in range(sides)]; hub = self.point((x, y, z + r * 0.35), on)
        for k in range(sides):
            self.tri(ring[k], ring[(k + 1) % sides], hub, R["jet"], (x, y, z + 2))

    def rider(self, at, s=1.0):
        """Someone lying forward on the bars: boots back, a pack, a round helmet with its visor"""
        R = self.role; x, y, z = at; P = lambda a, b, c: (x + a * s, y + b * s, z + c * s)
        self.tube([P(0, 0.0, -0.5), P(0, 0.13, -0.3), P(0, 0.34, 0.02), P(0, 0.42, 0.24), P(0, 0.44, 0.33)], [(0.13 * s, 0.1 * s), (0.2 * s, 0.17 * s), (0.225 * s, 0.17 * s), (0.17 * s, 0.13 * s), (0.08 * s, 0.07 * s)], 8,
                  lambda b, k: R["suitdark"] if b == 0 or k in (4, 5, 6) and b < 2 else R["suit"], "rider", paint=[0.7, 0.9, 1, 1, 0.9])
        self.loft([(z + 0.16 * s, x, y + 0.52 * s, 0.1 * s, 0.06 * s, 0.1 * s, 1), (z - 0.05 * s, x, y + 0.47 * s, 0.125 * s, 0.1 * s, 0.14 * s, 1), (z - 0.27 * s, x, y + 0.27 * s, 0.1 * s, 0.09 * s, 0.1 * s, 0.9)], 6, lambda b, k: R["paintlight"], "rider", nose=R["paintlight"], tail=R["lamp"])
        c = Vector(P(0, 0.62, 0.42)); r = 0.175 * s; rings = []
        for lat in (-0.75, -0.2, 0.35, 0.8):
            q = math.sqrt(1 - lat * lat); rings.append([self.point(c + Vector((math.sin(TAU * k / 8) * q * r, lat * r * 1.06, math.cos(TAU * k / 8) * q * r * 1.14)), "rider") for k in range(8)])
        lo = self.point(c - Vector((0, r, 0)), "rider", 0.7); hi = self.point(c + Vector((0, r * 1.06, 0)), "rider", 1.05)
        for k in range(8):
            q = (k + 1) % 8; front = k in (7, 0)
            self.tri(rings[0][k], rings[0][q], lo, R["suitdark"], c); self.quad(rings[0][k], rings[0][q], rings[1][q], rings[1][k], R["helmet"], c)
            self.quad(rings[1][k], rings[1][q], rings[2][q], rings[2][k], R["visor"] if front or k in (1, 6) else R["helmet"], c); self.quad(rings[2][k], rings[2][q], rings[3][q], rings[3][k], R["paint"] if k in (3, 4, 7, 0) else R["helmet"], c); self.tri(rings[3][k], rings[3][q], hi, R["paint"] if k in (3, 4, 7, 0) else R["helmet"], c)
        for d in (1, -1):
            self.tube([P(0.19 * d, 0.38, 0.16), P(0.33 * d, 0.2, 0.3), P(0.24 * d, 0.13, 0.62)], [0.075 * s, 0.062 * s, 0.05 * s], 5, [R["suit"], R["suitdark"]], "rider", paint=[1, 0.95, 0.9])
            self.tube([P(0.12 * d, 0.05, -0.36), P(0.25 * d, 0.02, -0.05), P(0.25 * d, -0.1, -0.5)], [0.1 * s, 0.085 * s, 0.06 * s], 5, [R["suit"], R["suitdark"]], "rider", paint=[0.8, 0.95, 0.8])


def frame(m, L, arm):
    """The joints: the hull; the wing, its flaps; each arm with its float; the rider; the jet"""
    m.joint("hull", None, (0, 0.3, 0)); m.joint("wing", "hull", (0, 1.0, -1.35 * L)); m.joint("flapL", "wing", (0.6, 1.55, -1.62 * L)); m.joint("flapR", "wing", (-0.6, 1.55, -1.62 * L))
    m.joint("armL", "hull", (0.5, 0.55, -0.2)); m.joint("armR", "hull", (-0.5, 0.55, -0.2)); m.joint("rider", "hull", (0, 0.72, -0.35 * L)); m.joint("jet", "hull", (0, 0.5, -1.5 * L)); m.arm = arm


def arms(m, x, y, L, zs, long, fat, sweep=0.0):
    """Two floats, slim as a bird's foot, each on arms that bow over the water; a small foil under each"""
    R = m.role
    for d, j in ((1, "armL"), (-1, "armR")):
        for z in zs:
            m.foil([(d * 0.45, 0.6, z + 0.2, z - 0.16, 0.13, "hull"), (d * (0.45 + (x - 0.45) * 0.55), 0.74, z + 0.13 - sweep * 0.5, z - 0.13 - sweep * 0.5, 0.1), (d * x, y + 0.16, z + 0.12 - sweep, z - 0.12 - sweep, 0.09)], [R["paintdark"], R["paint"]], j, under=R["metaldark"])
        z0 = sum(zs) / len(zs) - sweep
        secs = [(z0 + long, d * x, y + 0.12, 0.012, 0.012, 0.012, 1), (z0 + long * 0.72, d * x, y + 0.03, fat * 0.55, fat * 0.6, fat * 0.7, 1), (z0 + long * 0.25, d * x, y, fat, fat * 0.95, fat * 1.25, 1), (z0 - long * 0.45, d * x, y, fat * 0.95, fat * 0.9, fat * 1.2, 1), (z0 - long * 0.92, d * x, y + 0.05, fat * 0.5, fat * 0.6, fat * 0.7, 0.9)]
        m.loft(secs, 8, lambda b, a: R["trimdark"] if a > 0.55 and a < 0.98 else R["paint"] if b == 1 and a < 0.51 else R["trim"], j, box=0.8, tail=R["lamp"])
        m.fin((d * x, y + fat * 0.6, z0 - long * 0.5, z0 - long * 0.92), (d * (x + 0.06), y + fat * 0.6 + 0.26, z0 - long * 0.74, z0 - long * 1.02), 0.035, R["paint"], j)


def stood(m, lean=0.26, wing=0.0):
    """The seven shapes, from the joints"""
    Z, X = (0, 0, 1), (1, 0, 0); T = lambda *t: {"turn": list(t)}
    m.shape("idle0", {})
    for name, d in (("left", 1), ("right", -1)):       # (left: over towards +x)
        m.shape(name, {"rider": {"turn": [(Z, -0.42 * d), (X, 0.06)], "move": (0.1 * d, -0.02, 0)}, "armL": T((Z, 0.17 * d)), "armR": T((Z, 0.17 * d)), "flapL": T((X, 0.5 * d)), "flapR": T((X, -0.5 * d)), "wing": T((Z, -0.07 * d))})
    m.shape("go", {"rider": {"turn": [(X, 0.24)], "move": (0, -0.1, 0.04)}, "wing": {"turn": [(X, 0.13)], "move": (0, -0.12, -0.08)}, "armL": T((Z, -0.06)), "armR": T((Z, 0.06)), "jet": {"size": (1.16, 1.16, 1.1)}, "flapL": T((X, 0.2)), "flapR": T((X, 0.2))})
    m.shape("air", {"rider": {"turn": [(X, -0.3)], "move": (0, 0.12, -0.03)}, "armL": T((Z, -0.2)), "armR": T((Z, 0.2)), "flapL": T((X, -0.4)), "flapR": T((X, -0.4)), "wing": {"move": (0, 0.05, 0)}})
    m.shape("hit", {"rider": {"turn": [(X, 0.5)], "move": (0, -0.02, 0.14)}, "armL": T((Z, 0.24)), "armR": T((Z, -0.24)), "wing": T((X, -0.16)), "flapL": T((X, 0.3)), "flapR": T((X, -0.3))})
    m.shape("brake", {"rider": {"turn": [(X, -0.42)], "move": (0, 0.04, -0.1)}, "flapL": T((X, -1.05)), "flapR": T((X, -1.05)), "wing": T((X, -0.1)), "armL": T((Z, 0.05)), "armR": T((Z, -0.05))})


def hullcol(m, stripe):
    """The paint: a light back with a stripe down it, darker sides, a band of trim along the waterline, a dark belly"""
    R = m.role

    def col(b, a):
        a = a % 1.0
        if 0.53 < a < 0.97: return R["belly"]
        if a <= 0.1 or 0.42 <= a <= 0.53 or a >= 0.97: return R["trim"] if b >= 1 else R["paint"]
        if 0.2 < a < 0.33: return R["trim"] if b in stripe else R["paintlight"]
        return R["paint"]
    return col


def cowl(m, z, y, w, h, L):
    """What the rider sits behind: a low screen of dark glass, and the seat's hump behind with its intakes"""
    R = m.role
    m.loft([(z + 0.72 * L, 0, y - 0.02, 0.03, 0.02, 0.05, 1), (z + 0.36 * L, 0, y, w * 0.72, h * 0.62, 0.1, 1), (z + 0.08 * L, 0, y, w, h, 0.12, 1)], 8, lambda b, a: R["glass"] if a <= 0.5 or a > 0.98 else R["paintdark"], "hull", box=0.95, tail=R["metaldark"])


def hump(m, z0, z1, y, w, h):
    R = m.role
    m.loft([(z0, 0, y, w * 0.72, h * 0.5, 0.15, 0.9), (z0 - (z0 - z1) * 0.32, 0, y, w, h, 0.2, 1), (z1, 0, y - 0.06, w * 0.55, h * 0.5, 0.15, 0.95)], 8, lambda b, a: R["paintlight"] if 0.18 < a < 0.33 else R["paint"], "hull", box=0.85, nose=R["metaldark"], tail=R["metaldark"])


# ---------------------------------------------------------------- the four: each a bird's way of being built
def wren():
    """Small and round, its tail cocked: a hoop of a wing on two short fins"""
    m = Craft(); R = m.role; L = 1.0; frame(m, L, 1.22)
    m.loft([(2.72, 0, 0.5, 0.05, 0.03, 0.05, 1), (2.2, 0, 0.5, 0.3, 0.13, 0.16, 1), (1.35, 0, 0.52, 0.58, 0.24, 0.24, 1), (0.35, 0, 0.55, 0.78, 0.28, 0.29, 1), (-0.8, 0, 0.56, 0.8, 0.27, 0.28, 1), (-1.55, 0, 0.56, 0.6, 0.22, 0.2, 0.95)], 12, hullcol(m, (1, 2)), box=0.82, nose=R["trim"], tail=R["metaldark"])
    cowl(m, 0.3, 0.76, 0.4, 0.34, L); m.rider((0, 0.78, -0.18)); hump(m, -0.62, -1.5, 0.76, 0.34, 0.3)
    arms(m, 1.24, 0.26, L, (0.62, -0.85), 1.5, 0.2)
    m.pod((0, 0.52, -1.82), 0.3, 0.5, "jet"); [m.pod((d * 0.42, 0.44, -1.66), 0.13, 0.26, "jet", 6) for d in (1, -1)]
    for d, f in ((1, "flapL"), (-1, "flapR")):
        m.fin((d * 0.44, 0.74, -0.85, -1.62), (d * 0.62, 1.5, -1.32, -1.86), 0.05, R["trim"], "wing")
        m.foil([(0, 1.66, -1.18, -1.6, 0.1), (d * 0.62, 1.6, -1.22, -1.62, 0.1), (d * 1.12, 1.42, -1.36, -1.66, 0.08), (d * 1.32, 1.12, -1.5, -1.74, 0.06)], [R["paint"], R["paint"], R["trim"]], "wing", tipcol=R["lamp"], under=R["paintdark"])
        m.foil([(d * 0.1, 1.645, -1.62, -1.86, 0.06), (d * 0.62, 1.59, -1.64, -1.88, 0.06), (d * 1.04, 1.44, -1.68, -1.88, 0.05)], R["paintlight"], f, under=R["paintdark"])
    stood(m); return m


def swift():
    """A crescent: wings swept back like a scythe, a forked tail, hardly any hull"""
    m = Craft(); R = m.role; L = 0.86; frame(m, L, 1.12)
    m.loft([(2.12, 0, 0.5, 0.04, 0.03, 0.04, 1), (1.7, 0, 0.5, 0.24, 0.12, 0.14, 1), (1.0, 0, 0.52, 0.46, 0.22, 0.22, 1), (0.2, 0, 0.55, 0.62, 0.26, 0.27, 1), (-0.7, 0, 0.56, 0.58, 0.25, 0.25, 1), (-1.34, 0, 0.57, 0.38, 0.19, 0.18, 0.95)], 12, hullcol(m, (2, 3, 4)), box=0.86, nose=R["trim"], tail=R["metaldark"])
    cowl(m, 0.24, 0.75, 0.36, 0.3, L); m.rider((0, 0.75, -0.2), 0.96); hump(m, -0.6, -1.3, 0.74, 0.27, 0.26)
    arms(m, 1.12, 0.26, L, (0.42,), 1.25, 0.16, sweep=0.55)
    m.pod((0, 0.54, -1.6), 0.27, 0.46, "jet")
    for d, f in ((1, "flapL"), (-1, "flapR")):
        m.fin((d * 0.2, 0.74, -0.75, -1.4), (d * 0.3, 1.36, -1.06, -1.5), 0.045, R["trim"], "wing")
        m.foil([(0, 1.5, -0.86, -1.42, 0.1), (d * 0.5, 1.5, -0.98, -1.5, 0.1), (d * 1.05, 1.47, -1.28, -1.72, 0.08), (d * 1.5, 1.4, -1.7, -2.02, 0.05), (d * 1.78, 1.34, -2.14, -2.26, 0.03)], [R["paint"], R["paint"], R["paintdark"], R["trim"]], "wing", tipcol=R["lamp"], under=R["paintdark"])
        m.foil([(d * 0.32, 1.485, -1.48, -1.68, 0.05), (d * 1.0, 1.465, -1.72, -1.9, 0.05)], R["paintlight"], f, under=R["paintdark"])
        m.foil([(d * 0.24, 0.6, -1.1, -1.4, 0.07), (d * 0.46, 0.66, -1.5, -1.78, 0.05), (d * 0.6, 0.7, -1.94, -2.06, 0.03)], R["trim"], "hull", tipcol=R["trim"])
    stood(m); return m


def gannet():
    """A dagger: a long beak of a nose, narrow wings with dark tips, everything drawn out"""
    m = Craft(); R = m.role; L = 1.22; frame(m, L, 1.08)
    m.loft([(3.72, 0, 0.46, 0.025, 0.02, 0.03, 1), (2.9, 0, 0.48, 0.15, 0.09, 0.11, 1), (1.9, 0, 0.51, 0.36, 0.19, 0.2, 1), (0.6, 0, 0.55, 0.62, 0.26, 0.27, 1), (-0.9, 0, 0.56, 0.68, 0.26, 0.27, 1), (-1.92, 0, 0.56, 0.46, 0.2, 0.19, 0.95)], 12, hullcol(m, (0, 1, 2)), box=0.86, nose=R["metal"], tail=R["metaldark"])
    cowl(m, 0.22, 0.76, 0.37, 0.32, L); m.rider((0, 0.77, -0.3)); hump(m, -0.75, -1.85, 0.75, 0.3, 0.3)
    arms(m, 1.1, 0.26, L, (0.75, -1.0), 1.95, 0.165)
    m.pod((0, 0.53, -2.2), 0.32, 0.62, "jet")
    m.fin((0, 0.86, -0.9, -1.95), (0, 1.72, -1.78, -2.3), 0.06, R["trim"], "wing", tip=R["lamp"])
    for d, f in ((1, "flapL"), (-1, "flapR")):
        m.foil([(0, 1.5, -1.5, -1.98, 0.1), (d * 0.6, 1.49, -1.62, -2.02, 0.09), (d * 1.02, 1.46, -1.76, -2.08, 0.07), (d * 1.38, 1.4, -1.96, -2.14, 0.04)], [R["paint"], R["paint"], R["trimdark"]], "wing", tipcol=R["lamp"], under=R["paintdark"])
        m.foil([(d * 0.12, 1.49, -2.0, -2.2, 0.05), (d * 0.95, 1.46, -2.08, -2.26, 0.05)], R["paintlight"], f, under=R["paintdark"])
        m.foil([(d * 0.3, 0.62, 1.7, 1.35, 0.06), (d * 0.78, 0.58, 1.36, 1.18, 0.03)], R["trim"], "hull", tipcol=R["trim"])
    stood(m); return m


def albatross():
    """Broad and heavy under a very long straight wing, two fins, two jets"""
    m = Craft(); R = m.role; L = 1.12; frame(m, L, 1.52)
    m.loft([(3.0, 0, 0.5, 0.08, 0.05, 0.07, 1), (2.45, 0, 0.5, 0.42, 0.17, 0.2, 1), (1.5, 0, 0.53, 0.78, 0.27, 0.28, 1), (0.3, 0, 0.56, 0.98, 0.32, 0.32, 1), (-0.95, 0, 0.58, 1.0, 0.31, 0.31, 1), (-1.78, 0, 0.58, 0.8, 0.26, 0.24, 0.95)], 12, hullcol(m, (1, 2, 3)), box=0.76, nose=R["trim"], tail=R["metaldark"])
    cowl(m, 0.34, 0.82, 0.46, 0.36, L); m.rider((0, 0.84, -0.2), 1.06); hump(m, -0.7, -1.7, 0.82, 0.42, 0.32)
    arms(m, 1.52, 0.27, L, (0.72, -0.95), 1.68, 0.235)
    [m.pod((d * 0.46, 0.56, -2.02), 0.27, 0.56, "jet") for d in (1, -1)]
    for d, f in ((1, "flapL"), (-1, "flapR")):
        m.fin((d * 0.62, 0.82, -0.95, -1.8), (d * 0.7, 1.86, -1.5, -2.06), 0.055, R["trim"], "wing", tip=R["lamp"])
        m.foil([(0, 1.6, -1.36, -1.8, 0.12), (d * 0.7, 1.6, -1.38, -1.82, 0.12), (d * 1.4, 1.58, -1.5, -1.86, 0.09), (d * 1.95, 1.5, -1.68, -1.94, 0.06), (d * 2.2, 1.42, -1.86, -2.02, 0.03)], [R["paint"], R["paint"], R["paintdark"], R["trimdark"]], "wing", tipcol=R["lamp"], under=R["paintdark"])
        m.foil([(d * 0.8, 1.59, -1.86, -2.08, 0.06), (d * 1.75, 1.53, -1.94, -2.12, 0.05)], R["paintlight"], f, under=R["paintdark"])
    stood(m); return m


MAKE = {"wren": wren, "swift": swift, "gannet": gannet, "albatross": albatross}
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; out = a[0] if a else "."; names = a[1:] or list(MAKE)
    for n in names:
        MAKE[n]().save(os.path.join(out, n + ".json"), ground=False)
