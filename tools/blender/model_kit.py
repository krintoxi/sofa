"""What our Blender scripts share: a body made of tubes and plates on joints, stood in its shapes, shaded where light
doesn't reach, and written out for tools/low3d-models.py. Runs inside Blender (see wyrd_creatures.py).

Everything is in the game's own space: x to the right, y up, z the way the creature faces, the ground at y = 0.
"""
import json, math, os
import bpy                                                            # (Blender's Python: `blender -b -P script.py`)
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


class Model:
    def __init__(self, crease=42):
        self.crease = crease
        self.points, self.on, self.paint, self.tris = [], [], [], []    # each point: where, {joint: how much}, how light it's painted
        self.colours, self.joints, self.order = [], {}, []
        self.shapes = {}

    # ---- joints: a name, what it hangs from, and the point it turns about
    def joint(self, name, parent, at):
        self.joints[name] = (parent, Vector(at)); self.order.append(name)

    def colour(self, rgb, glow=0):
        c = (rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255, glow)
        if c not in self.colours:
            self.colours.append(c)
        return self.colours.index(c)

    def point(self, at, on, paint=1.0):
        self.points.append(Vector(at)); self.on.append(on if isinstance(on, dict) else {on: 1.0}); self.paint.append(paint)
        return len(self.points) - 1

    def tri(self, a, b, c, col, out=None):
        """out: a point inside; the face is turned to face away from it"""
        if len({a, b, c}) < 3:
            return
        A, B, C = self.points[a], self.points[b], self.points[c]
        n = (B - A).cross(C - A)
        if n.length < 1e-9:
            return
        if out is not None and n.dot((A + B + C) / 3 - Vector(out)) < 0:
            b, c = c, b
        self.tris.append([a, b, c, col])

    def quad(self, a, b, c, d, col, out=None):
        self.tri(a, b, c, col, out); self.tri(a, c, d, col, out)

    def plate(self, ps, col, back=None):
        """a thin sheet seen from both sides (a wing, a frill): ps is points already made, round its edge"""
        for i in range(1, len(ps) - 1):
            self.tri(ps[0], ps[i], ps[i + 1], col); self.tri(ps[0], ps[i + 1], ps[i], col if back is None else back)

    def tube(self, path, size, sides, col, on, paint=None, turn=0.0, up=(0, 1, 0), tip=None, tail=None):
        """A skin round a path. size: each ring's half width, or (half width, half height); a ring of size 0 is one
        point. on: each ring's joints. col: one colour, one a band, or a function of (band, side). tip and tail: close
        the end with this colour (None: the first one's)."""
        P = [Vector(p) for p in path]; n = len(P); rings = []; up = Vector(up)
        for i, p in enumerate(P):
            way = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
            side = way.cross(up)
            side = Vector((1, 0, 0)) if side.length < 1e-4 else side.normalized()
            top = side.cross(way).normalized()
            s = size[i]; w, h = (s, s) if not isinstance(s, tuple) else s
            j = on[i] if isinstance(on, list) else on; pt = 1.0 if paint is None else paint[i]
            if w <= 1e-6 and h <= 1e-6:
                rings.append([self.point(p, j, pt)]); continue
            rings.append([self.point(p + side * math.cos(turn + 2 * math.pi * k / sides) * w + top * math.sin(turn + 2 * math.pi * k / sides) * h, j, pt) for k in range(sides)])
        shade = lambda b, k: col(b, k) if callable(col) else col[min(b, len(col) - 1)] if isinstance(col, list) else col
        for b in range(n - 1):
            A, B = rings[b], rings[b + 1]; mid = (P[b] + P[b + 1]) / 2
            for k in range(sides):
                q = (k + 1) % sides; c = shade(b, k)
                if len(A) == 1 and len(B) == 1:
                    continue
                if len(A) == 1:
                    self.tri(A[0], B[k], B[q], c, mid)
                elif len(B) == 1:
                    self.tri(A[k], A[q], B[0], c, mid)
                else:
                    self.quad(A[k], A[q], B[q], B[k], c, mid)
        for ring, at, inside, c in ((rings[0], 0, P[min(1, n - 1)], tail), (rings[-1], n - 1, P[max(0, n - 2)], tip)):
            if len(ring) > 1 and c is not False:
                for k in range(1, sides - 1):
                    self.tri(ring[0], ring[k], ring[k + 1], shade(0 if at == 0 else n - 2, 0) if c is None else c, inside)
        return rings

    def gem(self, at, r, col, on, tall=1.0, wide=1.0):
        """a small cut stone, or an eye: eight faces"""
        c = Vector(at); q = [Vector((r * wide, 0, 0)), Vector((0, 0, r)), Vector((-r * wide, 0, 0)), Vector((0, 0, -r))]
        ring = [self.point(c + v, on) for v in q]; hi = self.point(c + Vector((0, r * tall, 0)), on); lo = self.point(c - Vector((0, r * tall, 0)), on)
        for k in range(4):
            self.tri(ring[k], ring[(k + 1) % 4], hi, col, c); self.tri(ring[k], ring[(k + 1) % 4], lo, col, c)

    # ---- shapes: how each joint is turned (and moved, and sized) from how it was built
    def stood(self, pose):
        """pose: {joint: {"turn": [(axis, angle), …], "move": (x, y, z), "size": s or (x, y, z)}} → where each point is"""
        M = {}
        for name in self.order:
            parent, at = self.joints[name]; p = pose.get(name, {}); R = Matrix.Identity(4)
            for axis, angle in p.get("turn", []):
                R = Matrix.Rotation(angle, 4, Vector(axis)) @ R
            s = p.get("size", 1.0); s = (s, s, s) if not isinstance(s, tuple) else s
            own = Matrix.Translation(at + Vector(p.get("move", (0, 0, 0)))) @ R @ Matrix.Diagonal((*s, 1.0)) @ Matrix.Translation(-at)
            M[name] = M[parent] @ own if parent else own
        out = []
        for v, on in zip(self.points, self.on):
            q = Vector((0, 0, 0)); total = sum(on.values())
            for j, w in on.items():
                q += (M[j] @ v) * (w / total)
            out.append(q)
        return out

    def shape(self, name, pose):
        self.shapes[name] = self.stood(pose)

    # ---- shade: how much of the sky each point sees, past the rest of the body and the ground under it
    def shaded(self, P, ground=True, deep=0.62, rays=220):
        size = max((max(p[k] for p in P) - min(p[k] for p in P)) for k in range(3))
        faces = [t[:3] for t in self.tris]; verts = [tuple(p) for p in P]
        if ground:
            y, far = min(p.y for p in P) - 0.002, size * 3; n = len(verts)
            verts += [(-far, y, -far), (far, y, -far), (far, y, far), (-far, y, far)]; faces = faces + [[n, n + 2, n + 1], [n, n + 3, n + 2]]
        tree = BVHTree.FromPolygons(verts, faces); N = [Vector((0, 0, 0)) for _ in P]; seen = set()
        for a, b, c, _ in self.tris:
            if tuple(sorted((a, b, c))) in seen:                       # (a thin sheet's other side)
                continue
            seen.add(tuple(sorted((a, b, c)))); f = (P[b] - P[a]).cross(P[c] - P[a])
            for k in (a, b, c):
                N[k] += f
        out = []
        for i, p in enumerate(P):
            n = N[i].normalized() if N[i].length > 1e-9 else Vector((0, 1, 0))
            hit = 0
            for r in range(rays):                                      # (evenly over the half of the sky it faces, the same each time)
                z = 1 - (r + 0.5) / rays; a = r * 2.399963; q = math.sqrt(1 - z * z); d = Vector((math.cos(a) * q, math.sin(a) * q, z))
                d = n.to_track_quat("Z", "Y") @ d
                h = tree.ray_cast(p + n * size * 0.004, d, size * 0.7)
                if h[0] is not None:
                    hit += (1 - h[3] / (size * 0.7)) * z * 2
            open_ = 1 - min(1, hit / rays)
            out.append(self.paint[i] * (1 - deep * (1 - open_) ** 0.8) * (1.0 + 0.09 * n.y))
        return out

    def save(self, path, ground=True):
        first = next(iter(self.shapes)); P = self.shapes[first]
        data = {"first": first, "crease": self.crease, "colours": self.colours, "points": [list(p) for p in P], "shade": self.shaded(P, ground), "tris": self.tris,
                "shapes": {k: [list(p) for p in v] for k, v in self.shapes.items() if k != first}}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f)
        lo = [round(min(p[k] for p in P), 2) for k in range(3)]; hi = [round(max(p[k] for p in P), 2) for k in range(3)]
        print(f"MADE {os.path.basename(path)}: {len(self.tris)} triangles, {len(P)} points, {len(self.shapes)} shapes, from {lo} to {hi}, shade {min(data['shade']):.2f} to {max(data['shade']):.2f}")
