"""Reusable medieval building parts: stone courses, timber framing, windows, slate roofs."""
import math
import random

from mathutils import Matrix, Vector

UP = Vector((0, 0, 1))


class Face:
    """A wall plane: `o` bottom-left corner, `u` along the wall, `n` outward."""

    def __init__(self, o, u, n):
        self.o, self.u, self.n = Vector(o), Vector(u).normalized(), Vector(n).normalized()

    def p(self, u, z, d=0.0):
        return self.o + self.u * u + UP * z + self.n * d

    def rot(self):
        """Columns: along wall, outward, up."""
        return Matrix((self.u, self.n, UP)).transposed()


def rects_around(width, height, openings, u0=0.0, z0=0.0):
    """Rectangles covering a wall minus its openings [(u0, u1, z0, z1)]."""
    us = sorted({u0, width, *[v for o in openings for v in o[:2] if u0 < v < width]})
    zs = sorted({z0, height, *[v for o in openings for v in o[2:] if z0 < v < height]})
    for a, b in zip(us, us[1:]):
        for c, d in zip(zs, zs[1:]):
            mu, mz = (a + b) / 2, (c + d) / 2
            if not any(o[0] < mu < o[1] and o[2] < mz < o[3] for o in openings):
                yield a, b, c, d


def panel(B, face, a, b, c, d, mat, depth=0.0):
    B.poly([face.p(a, c, depth), face.p(b, c, depth), face.p(b, d, depth), face.p(a, d, depth)], mat)


def chipped_block(B, face, a, b, c, d, proud, mat, rng, chip=0.022, back=0.10):
    """One squared stone: dressed face with worn arrises and a few knocks."""
    nu = max(2, min(5, int((b - a) / 0.14)))
    nv = max(2, min(4, int((d - c) / 0.11)))
    tilt_u, tilt_v = rng.uniform(-0.012, 0.012), rng.uniform(-0.012, 0.012)
    pts = []
    for i in range(nu + 1):
        col = []
        for j in range(nv + 1):
            fu, fv = i / nu, j / nv
            u = a + (b - a) * fu + rng.uniform(-chip, chip) * 0.6
            z = c + (d - c) * fv + rng.uniform(-chip, chip) * 0.6
            edge = (i in (0, nu)) + (j in (0, nv))
            depth = proud + (fu - 0.5) * tilt_u * 2 + (fv - 0.5) * tilt_v * 2 + rng.uniform(-chip, chip) * 0.55
            if edge:
                depth -= chip * (0.9 if edge == 1 else 1.8) * rng.uniform(0.5, 1.5)
                inset = chip * 0.55 * (edge - 0.3)
                u += inset if i == 0 else (-inset if i == nu else 0)
                z += inset if j == 0 else (-inset if j == nv else 0)
            col.append(face.p(u, z, depth))
        pts.append(col)
    off = (rng.uniform(0, 30), rng.uniform(0, 30))
    for i in range(nu):
        for j in range(nv):
            quad = [pts[i][j], pts[i + 1][j], pts[i + 1][j + 1], pts[i][j + 1]]
            uv = [((a + (b - a) * x / nu) + off[0], (c + (d - c) * y / nv) + off[1])
                  for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            B.add(quad, [[0, 1, 2, 3]], [uv], mat)
    ring = ([pts[i][0] for i in range(nu)] + [pts[nu][j] for j in range(nv)]
            + [pts[i][nv] for i in range(nu, 0, -1)] + [pts[0][j] for j in range(nv, 0, -1)])
    deep = [p - face.n * back for p in ring]
    for k in range(len(ring)):
        m = (k + 1) % len(ring)
        B.poly([ring[m], ring[k], deep[k], deep[m]], mat)


def stone_courses(B, face, width, z0, z1, mat, rng, openings=(), proud=0.045, course=(0.19, 0.32),
                  length=(0.26, 0.74), chip=0.022, joint=0.018, quoins=(False, False), quoin_mat=None):
    """Running courses of individual stones over a mortar core (draw the core separately)."""
    z = z0
    k = 0
    while z < z1 - 0.06:
        h = min(rng.uniform(*course), z1 - z)
        if z1 - (z + h) < course[0] * 0.7:
            h = z1 - z
        u = 0.0
        spans = []
        left_q = quoins[0] and (0.62 if k % 2 == 0 else 0.36)
        right_q = quoins[1] and (0.36 if k % 2 == 0 else 0.62)
        if left_q:
            spans.append((0.0, left_q, True))
            u = left_q
        end = width - (right_q or 0)
        while u < end - 0.08:
            w = rng.uniform(*length)
            if end - (u + w) < length[0] * 0.7:
                w = end - u
            spans.append((u, min(u + w, end), False))
            u += w
        if right_q:
            spans.append((width - right_q, width, True))
        for a, b, is_q in spans:
            pieces = [(a, b)]
            for o in openings:
                if o[2] < z + h - 0.03 and o[3] > z + 0.03:
                    nxt = []
                    for p0, p1 in pieces:
                        if o[1] <= p0 or o[0] >= p1:
                            nxt.append((p0, p1))
                            continue
                        if o[0] > p0:
                            nxt.append((p0, o[0]))
                        if o[1] < p1:
                            nxt.append((o[1], p1))
                    pieces = nxt
            for p0, p1 in pieces:
                if p1 - p0 < 0.09:
                    continue
                B.tone = rng.random()
                chipped_block(B, face, p0 + joint / 2, p1 - joint / 2, z + joint / 2, z + h - joint / 2,
                              proud + (0.025 if is_q else rng.uniform(-0.016, 0.016)),
                              (quoin_mat or mat) if is_q else mat, rng, chip)
        z += h
        k += 1
    B.tone = 0.5


def timber(B, face, u0, z0, u1, z1, width, mats, depth=0.09, proud=0.05):
    """A framing member lying in the wall plane."""
    mat, end = mats
    B.beam(face.p(u0, z0, proud - depth / 2), face.p(u1, z1, proud - depth / 2), width, depth, mat, end,
           up=face.n, jitter=0.006)


def peg(B, face, u, z, mat, proud=0.05):
    B.cylinder(face.p(u, z, proud - 0.01), face.p(u, z, proud + 0.018), 0.018, mat, seg=7, smooth=False)


def window(B, face, a, b, c, d, M, rng, lead=True, shutters=True, sill=True, depth=-0.06, glass=None,
           frame=None):
    frame = frame or M["oak_frame"]
    glass = glass or M["glass"]
    panel(B, face, a, b, c, d, glass, depth)
    mats = (frame, M["endgrain"])
    for u0, z0, u1, z1 in ((a, c, b, c), (a, d, b, d)):
        timber(B, face, u0 - 0.06, z0, u1 + 0.06, z1, 0.08, mats, depth=0.12, proud=0.075)
    for u in (a, b):
        timber(B, face, u, c, u, d, 0.07, mats, depth=0.11, proud=0.065)
    mid = (a + b) / 2
    timber(B, face, mid, c, mid, d, 0.045, mats, depth=0.05, proud=0.0)
    if lead:
        step = 0.13
        h = d - c
        for half in ((a, mid), (mid, b)):
            w = half[1] - half[0]
            k = -h
            while k < w:
                for sgn in (1, -1):
                    s0, s1 = max(0.0, -k), min(h, w - k)
                    if s1 - s0 > 0.03:
                        p0u, p1u = k + s0, k + s1
                        if sgn < 0:
                            p0u, p1u = w - p0u, w - p1u
                        B.beam(face.p(half[0] + p0u, c + s0, depth + 0.006), face.p(half[0] + p1u, c + s1, depth + 0.006),
                               0.012, 0.008, M["lead"], up=face.n, jitter=0.0)
                k += step
    if sill:
        B.beam(face.p(a - 0.1, c - 0.07, 0.07), face.p(b + 0.1, c - 0.07, 0.07), 0.07, 0.16, frame,
               M["endgrain"], up=face.n)
    if shutters:
        w = (b - a) / 2
        for hinge, sgn in ((a - 0.05, -1), (b + 0.05, 1)):
            ang = rng.uniform(0.12, 0.5)
            out = face.n * math.sin(ang) + face.u * (sgn * math.cos(ang))
            base = face.p(hinge, 0, 0.08)
            n_planks = 3
            for i in range(n_planks):
                s = (i + 0.5) / n_planks * w
                centre = base + out * s
                x = out.normalized()
                y = UP.cross(x).normalized()
                rot = Matrix((x, y, UP)).transposed()
                B.box(centre + UP * (c + d) / 2, (w / n_planks - 0.008, 0.035, d - c), frame, rot=rot, jitter=0.003)
            for z in (c + 0.14, d - 0.14):
                p0 = base + UP * z + out * 0.02
                p1 = base + UP * z + out * (w - 0.02)
                B.beam(p0, p1, 0.05, 0.055, M["iron"], up=UP)


def plank_door(B, face, a, b, c, d, M, rng, open_angle=0.0, hinge="left", mat=None, arched=False):
    """Vertical planks with iron straps; hung on one jamb and swung `open_angle` radians outward."""
    mat = mat or M["door"]
    w = b - a
    hu = a if hinge == "left" else b
    sgn = 1 if hinge == "left" else -1
    x = (face.u * (sgn * math.cos(open_angle)) + face.n * math.sin(open_angle)).normalized()
    y = UP.cross(x).normalized()
    if y.dot(face.n) < 0:
        y = -y
    rot = Matrix((x, y, UP)).transposed()
    base = face.p(hu, 0, 0.02)
    n = max(3, int(w / 0.19))
    for i in range(n):
        s = (i + 0.5) / n * w
        top = d
        if arched:
            rise = w / 2
            xx = s - w / 2
            top = d - rise + math.sqrt(max(0.0, rise * rise - xx * xx))
        B.box(base + x * s + UP * ((c + top) / 2), (w / n - 0.006, 0.065, top - c - 0.01), mat, rot=rot,
              jitter=0.004)
    for z in (c + 0.28, (c + d) / 2, d - (w / 2 if arched else 0.28)):
        B.box(base + x * (w * 0.46) + y * 0.04 + UP * z, (w * 0.86, 0.016, 0.07), M["iron"], rot=rot)
        for k in range(5):
            s = 0.08 + k * w * 0.19
            B.cylinder(base + x * s + y * 0.045 + UP * z, base + x * s + y * 0.062 + UP * z, 0.016, M["iron"], seg=6)
    B.cylinder(base + x * (w * 0.82) + y * 0.06 + UP * (c + 1.05), base + x * (w * 0.82) + y * 0.09 + UP * (c + 1.05),
               0.045, M["iron"], seg=10)


class Slope:
    """One roof plane: `a` -> `b` along the eave, `up` unit vector up the slope."""

    def __init__(self, a, b, up, length):
        self.a = Vector(a)
        self.u = (Vector(b) - self.a)
        self.width = self.u.length
        self.u.normalize()
        self.up = Vector(up).normalized()
        self.length = length
        n = self.u.cross(self.up).normalized()
        self.n = n if n.z >= 0 else -n

    def p(self, u, s, h=0.0):
        return self.a + self.u * u + self.up * s + self.n * h


def slates(B, slope, mat, rng, exposure=0.17, width=0.24, thick=0.016, clip=None):
    """Individually laid slates. `clip(u, s)` returns False where something else sits."""
    rows = int(slope.length / exposure) + 1
    for r in range(rows):
        s0 = r * exposure - 0.02
        s1 = min(slope.length, s0 + exposure * 1.7)
        if s0 >= slope.length - 0.03:
            break
        u = -rng.uniform(0, width * 0.8) if r % 2 else 0.0
        sag = 0.01 * math.sin(r * 1.7)
        while u < slope.width - 0.02:
            w = width * rng.uniform(0.72, 1.3)
            a, b = max(0.0, u), min(slope.width, u + w - 0.006)
            u += w
            if b - a < 0.05 or (clip and not clip((a + b) / 2, (s0 + exposure / 2))):
                continue
            drop = rng.uniform(-0.016, 0.02)
            lift = thick + rng.uniform(0, 0.013) + (0.02 if rng.random() < 0.015 else 0.0)
            skew = rng.uniform(-0.008, 0.008)
            h_lo, h_hi = lift + sag + 0.012, 0.008 + sag
            c = [slope.p(a, s0 + drop + skew, h_lo), slope.p(b, s0 + drop - skew, h_lo),
                 slope.p(b, s1, h_hi), slope.p(a, s1, h_hi)]
            # a few slates lose a corner
            if rng.random() < 0.09:
                c[0] = c[0] + slope.u * rng.uniform(0.03, 0.08)
                c[1] = c[1] + slope.up * rng.uniform(0.01, 0.04)
            B.tone = rng.random()
            off = (rng.uniform(0, 9), rng.uniform(0, 9))
            B.add(c, [[0, 1, 2, 3]], [[(off[0], off[1]), (off[0] + b - a, off[1]), (off[0] + b - a, off[1] + s1 - s0),
                                       (off[0], off[1] + s1 - s0)]], mat)
            under = [p - slope.n * thick for p in c]
            B.poly([under[0], under[1], c[1], c[0]], mat)
            B.poly([under[1], under[2], c[2], c[1]], mat)
            B.poly([under[3], under[0], c[0], c[3]], mat)
    B.tone = 0.5


def tiled_courses(B, slope, mat, course=0.36, step=0.035, clip_top=0.0):
    """Cheaper roof for distant buildings: stepped courses carrying the slate texture."""
    n = max(2, int(math.ceil(slope.length / course)))
    c = slope.length / n
    for r in range(n):
        s0, s1 = r * c, (r + 1) * c
        lo = [slope.p(0, s0, step), slope.p(slope.width, s0, step)]
        hi = [slope.p(0, s1, 0.004), slope.p(slope.width, s1, 0.004)]
        B.add([lo[0], lo[1], hi[1], hi[0]], [[0, 1, 2, 3]],
              [[(0, s0), (slope.width, s0), (slope.width, s1), (0, s1)]], mat)
        B.poly([slope.p(0, s0, -0.01), slope.p(slope.width, s0, -0.01), lo[1], lo[0]], mat)


def finial(B, base, M, height=0.9, mat=None):
    base = Vector(base)
    mat = mat or M["lead"]
    prof = [(0.09, 0.0), (0.045, 0.12), (0.03, 0.3), (0.085, 0.38), (0.028, 0.47), (0.016, height * 0.8),
            (0.05, height * 0.86), (0.002, height)]
    B.lathe(base, prof, mat, seg=10)


def cone_roof(B, center, radius, height, mat, rng, courses=None, flare=0.18):
    """Slated conical turret cap with a flared eave."""
    c = Vector(center)
    n = courses or max(8, int(height / 0.34))
    seg = max(24, int(radius * 18))

    def rad(t):
        return radius * (1 - t) * (1 + flare * max(0.0, 1 - t * 4)) + 0.02

    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        lift = 0.045
        prof = [(rad(t0) + lift, t0 * height), (rad(t1) + 0.003, t1 * height)]
        B.tone = rng.random()
        B.lathe(c, prof, mat, seg=seg, smooth=False, start=rng.uniform(0, 1))
        B.lathe(c, [(rad(t0) - 0.01, t0 * height), (rad(t0) + lift, t0 * height)], mat, seg=seg, smooth=False)
    B.tone = 0.5
