"""Sacks, barrels, crates, rope, carts and other working clutter."""
import math
import random

import bpy
from mathutils import Matrix, Vector, noise

import bf_common as C


def sweep(B, points, radius, mat, seg=6, radii=None, smooth=True, cap=True):
    """A tube through `points` with a stable frame."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    if n < 2:
        return
    tangents = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
    ref = tangents[0].orthogonal().normalized()
    rings = []
    for i in range(n):
        t = tangents[i]
        ref = (ref - t * ref.dot(t)).normalized()
        side = t.cross(ref)
        r = radii[i] if radii else radius
        rings.append([pts[i] + ref * math.cos(2 * math.pi * k / seg) * r + side * math.sin(2 * math.pi * k / seg) * r
                      for k in range(seg)])
    run = 0.0
    for i in range(n - 1):
        step = (pts[i + 1] - pts[i]).length
        for k in range(seg):
            m = (k + 1) % seg
            B.add([rings[i][k], rings[i][m], rings[i + 1][m], rings[i + 1][k]], [[0, 1, 2, 3]],
                  [[(run, k / seg), (run, (k + 1) / seg), (run + step, (k + 1) / seg), (run + step, k / seg)]],
                  mat, smooth)
        run += step
    if cap:
        B.add(rings[0][::-1], [list(range(seg))], [[(0, 0)] * seg], mat)
        B.add(rings[-1], [list(range(seg))], [[(0, 0)] * seg], mat)


def resample(points, step):
    pts = [Vector(p) for p in points]
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, int((b - a).length / step))
        out += [a.lerp(b, (i + 1) / n) for i in range(n)]
    return out


def catmull(points, per=8):
    p = [Vector(v) for v in points]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        for k in range(per):
            t = k / per
            a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
            out.append(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (-a + 3 * b - 3 * c + d) * t * t * t))
    out.append(p[-2])
    return out


def sag(a, b, drop, n=24):
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i / n) + Vector((0, 0, -drop * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]


def twisted_rope(B, path, radius, mat, pitch=None):
    """Three laid strands. Returns, per added vertex, its fraction along the rope."""
    pitch = pitch or radius * 11
    pts = resample(path, pitch / 9)
    n = len(pts)
    lengths = [0.0]
    for a, b in zip(pts, pts[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    total = lengths[-1] or 1.0
    fractions = []
    seg = 6
    ref = (pts[1] - pts[0]).orthogonal().normalized()
    frames = []
    for i in range(n):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        ref = (ref - t * ref.dot(t)).normalized()
        frames.append((ref.copy(), t.cross(ref)))
    for s in range(3):
        strand = []
        for i in range(n):
            a = 2 * math.pi * (lengths[i] / pitch + s / 3)
            u, v = frames[i]
            strand.append(pts[i] + (u * math.cos(a) + v * math.sin(a)) * radius * 0.55)
        before = len(B.verts)
        sweep(B, strand, radius * 0.58, mat, seg=seg, cap=False)
        added = len(B.verts) - before
        for k in range(added):
            quad = k // 4
            i = min(quad // seg, n - 2)
            corner = k % 4
            fractions.append(lengths[i + (1 if corner >= 2 else 0)] / total)
    return fractions


def coil(B, center, mat, radius=0.28, rope=0.022, turns=5, rng=None):
    c = Vector(center)
    rng = rng or random.Random(3)
    pts = []
    n = turns * 28
    for i in range(n + 1):
        a = 2 * math.pi * i / 28
        k = i / n
        r = radius * (1 - 0.32 * ((i // 28) % 2) * 0.6) * (1 + 0.05 * math.sin(a * 3 + i * 0.11))
        pts.append(c + Vector((r * math.cos(a), r * math.sin(a), rope + k * rope * 4.2 + 0.006 * math.sin(a * 2 + i))))
    pts += [pts[-1] + Vector((0.16, 0.1, -rope * 3)), pts[-1] + Vector((0.34, 0.2, -rope * 4.5))]
    sweep(B, pts, rope, mat, seg=6)


def _sack_profile(t):
    """Radius factor from base (0) to the open ears (1)."""
    keys = [(0.0, 0.62), (0.05, 0.93), (0.18, 1.07), (0.40, 1.0), (0.62, 0.94), (0.76, 0.76), (0.84, 0.34),
            (0.87, 0.2), (0.91, 0.3), (1.0, 0.46)]
    for (a, ra), (b, rb) in zip(keys, keys[1:]):
        if a <= t <= b:
            f = (t - a) / (b - a)
            return ra + (rb - ra) * f
    return keys[-1][1]


def sack_mesh(name, M, seed, height=0.86, radius=0.27, slump=0.0):
    B = C.Builder(seed)
    rng = random.Random(seed)
    nu, nv = 40, 34
    off = Vector((seed * 3.1, seed * 1.7, seed * 0.9))
    lean = Vector((rng.uniform(-0.07, 0.07), rng.uniform(-0.07, 0.07), 0))

    def surf(u, t):
        a = u * 2 * math.pi
        r = radius * _sack_profile(t)
        # squarer in plan than a circle, with creases that deepen toward the neck
        sq = 1.0 + 0.09 * math.cos(2 * a) + 0.05 * math.cos(4 * a + 1.3)
        fold = math.sin(a * 11 + 3 * noise.noise(Vector((a, t * 3, seed)))) * 0.085 * max(0, t - 0.6) * 2.6
        p = Vector((math.cos(a) * r * sq * 1.08, math.sin(a) * r * sq * 0.9, t * height))
        lump = noise.fractal(p * 6.5 + off, 1.0, 2.1, 3) * 0.028
        crease = noise.noise(Vector((a * 2.2, t * 15, seed))) * 0.014
        k = 1 + fold + (lump + crease) / max(radius, 0.05)
        p.x *= k
        p.y *= k
        if t > 0.9:
            p.z += 0.045 * math.sin(a * 2 + seed) * (t - 0.9) * 10
        p += lean * (t * t)
        p.z -= slump * t * t * height * 0.25
        return p

    B.grid(surf, nu, nv, M["sack"], uv_scale=(2 * math.pi * radius, height))
    base = [surf(i / nu, 0.0) for i in range(nu)]
    B.poly(base[::-1], M["sack"])
    inner = [surf(i / nu, 0.99) * 1.0 + Vector((0, 0, -0.05)) for i in range(nu)]
    top = [surf(i / nu, 1.0) for i in range(nu)]
    for i in range(nu):
        j = (i + 1) % nu
        B.poly([top[i], top[j], inner[j], inner[i]], M["sack"])
    B.poly(inner, M["sack"])
    # twine round the neck
    for k, dz in enumerate((0.862, 0.874, 0.886)):
        ring = [surf(i / 40, dz) for i in range(41)]
        centre = sum(ring[:40], Vector()) / 40
        ring = [centre + (p - centre) * 1.06 for p in ring]
        sweep(B, ring, 0.0085, M["rope"], seg=5, cap=False)
    knot = surf(0.12, 0.874)
    sweep(B, catmull([knot, knot + Vector((0.05, 0.02, -0.03)), knot + Vector((0.07, 0.03, -0.14))], 6), 0.007,
          M["rope"], seg=5)
    return B.mesh(name)


def barrel_mesh(name, M, seed, height=0.94, radius=0.33):
    B = C.Builder(seed)
    rng = random.Random(seed)
    staves = 20

    def r_at(t):
        return radius * (0.86 + 0.16 * math.sin(math.pi * t) ** 0.85)

    nt = 10
    for s in range(staves):
        a0 = 2 * math.pi * s / staves + 0.006
        a1 = 2 * math.pi * (s + 1) / staves - 0.006
        top = height + rng.uniform(-0.006, 0.006)
        row = rng.randrange(4)
        off = rng.uniform(0, 9)
        am = (a0 + a1) / 2
        prev = None
        for i in range(nt + 1):
            t = i / nt
            r = r_at(t) * (1 + rng.uniform(-0.004, 0.004))
            z = t * top
            ring = [Vector((r * math.cos(a), r * math.sin(a), z)) for a in (a0, am, a1)]
            if prev:
                for k in range(2):
                    v0, v1 = (row + 0.05 + 0.45 * k) / 4, (row + 0.05 + 0.45 * (k + 1)) / 4
                    B.add([prev[k], prev[k + 1], ring[k + 1], ring[k]], [[0, 1, 2, 3]],
                          [[(off + z - top / nt, v0), (off + z - top / nt, v1), (off + z, v1), (off + z, v0)]],
                          M["oak_warm"])
            prev = ring
        r = r_at(1.0)
        rim = [Vector((r * math.cos(a), r * math.sin(a), top)) for a in (a0, a1)]
        rin = [Vector(((r - 0.035) * math.cos(a), (r - 0.035) * math.sin(a), top)) for a in (a0, a1)]
        B.poly([rim[0], rim[1], rin[1], rin[0]], M["endgrain"])
        B.poly([rin[0], rin[1], Vector((rin[1].x, rin[1].y, top - 0.06)), Vector((rin[0].x, rin[0].y, top - 0.06))],
               M["oak_warm"])
    # head boards set inside the chime
    r_head = r_at(1.0) - 0.034
    z = height - 0.058
    xs = [-r_head, -r_head * 0.45, 0.02, r_head * 0.5, r_head]
    for xa, xb in zip(xs, xs[1:]):
        pts = []
        for x in [xa + (xb - xa) * i / 6 for i in range(7)]:
            pts.append((x, -math.sqrt(max(0, r_head ** 2 - x * x))))
        for x in [xb - (xb - xa) * i / 6 for i in range(7)]:
            pts.append((x, math.sqrt(max(0, r_head ** 2 - x * x))))
        dz = rng.uniform(-0.002, 0.002)
        row = rng.randrange(4)
        B.poly([(x, y, z + dz) for x, y in pts], M["oak_wheel"],
               uv=[(y, (row + 0.05 + 0.9 * (x - xa) / (xb - xa)) / 4) for x, y in pts])
    for t, w in ((0.06, 0.05), (0.2, 0.034), (0.8, 0.034), (0.94, 0.05)):
        za, zb = t * height - w / 2, t * height + w / 2
        ra, rb = r_at(za / height) + 0.007, r_at(zb / height) + 0.007
        B.lathe((0, 0, 0), [(ra - 0.006, za), (ra, za), (rb, zb), (rb - 0.006, zb)], M["iron"], seg=40, smooth=False)
        for k in range(3):
            a = 0.4 + 2.2 * k
            p = Vector((math.cos(a) * ra, math.sin(a) * ra, (za + zb) / 2))
            B.cylinder(p, p + Vector((math.cos(a), math.sin(a), 0)) * 0.008, 0.008, M["iron"], seg=6)
    return B.mesh(name)


def place(coll, mesh, name, loc, rot=(0, 0, 0), scale=1.0):
    o = bpy.data.objects.new(name, mesh)
    o.location = loc
    o.rotation_euler = rot
    o.scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    return C.link(o, coll)


def crate(B, M, center, size, yaw, rng):
    c = Vector(center)
    sx, sy, sz = size
    rot = Matrix.Rotation(yaw, 3, "Z")
    wood = M["oak_warm"]
    for side in (-1, 1):
        for k in range(3):
            z = c.z - sz / 2 + (k + 0.5) * sz / 3
            B.box(c + rot @ Vector((0, side * (sy / 2 - 0.012), z - c.z)), (sx, 0.022, sz / 3 - 0.018), wood,
                  rot=rot, jitter=0.002)
            B.box(c + rot @ Vector((side * (sx / 2 - 0.012), 0, z - c.z)), (0.022, sy - 0.05, sz / 3 - 0.018), wood,
                  rot=rot, jitter=0.002)
    for dx in (-1, 1):
        for dy in (-1, 1):
            B.box(c + rot @ Vector((dx * (sx / 2 - 0.02), dy * (sy / 2 - 0.02), 0)), (0.055, 0.055, sz + 0.012), wood,
                  rot=rot, jitter=0.002, endmat=M["endgrain"])
    for k in range(4):
        B.box(c + rot @ Vector(((k + 0.5) * sx / 4 - sx / 2, 0, sz / 2)), (sx / 4 - 0.012, sy + 0.01, 0.022), wood,
              rot=rot, jitter=0.003, endmat=M["endgrain"])


def cart_wheel(B, M, center, axis_yaw, radius, rng):
    c = Vector(center)
    rot = Matrix.Rotation(axis_yaw, 3, "Z")
    n = 14
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p0 = c + rot @ Vector((0, math.sin(a0) * radius, math.cos(a0) * radius))
        p1 = c + rot @ Vector((0, math.sin(a1) * radius, math.cos(a1) * radius))
        B.beam(p0, p1, 0.06, 0.07, M["oak_wheel"], M["endgrain"], up=rot @ Vector((1, 0, 0)))
        B.beam(c + rot @ Vector((0, math.sin(a0) * (radius + 0.04), math.cos(a0) * (radius + 0.04))),
               c + rot @ Vector((0, math.sin(a1) * (radius + 0.04), math.cos(a1) * (radius + 0.04))), 0.055, 0.016,
               M["iron"], up=rot @ Vector((1, 0, 0)))
    for k in range(8):
        a = 2 * math.pi * k / 8 + 0.2
        B.beam(c, c + rot @ Vector((0, math.sin(a) * radius, math.cos(a) * radius)), 0.05, 0.035, M["oak_warm"],
               up=rot @ Vector((1, 0, 0)))
    B.cylinder(c - rot @ Vector((0.07, 0, 0)), c + rot @ Vector((0.07, 0, 0)), 0.075, M["oak_wheel"], seg=10,
               endmat=M["endgrain"])
    B.cylinder(c - rot @ Vector((0.085, 0, 0)), c + rot @ Vector((0.085, 0, 0)), 0.026, M["iron"], seg=8)


def lantern(B, M, top, size=0.3):
    t = Vector(top)
    s = size
    c = t - Vector((0, 0, s * 0.75))
    B.lathe(c, [(s * 0.34, s * 0.3), (s * 0.4, s * 0.34), (s * 0.04, s * 0.66)], M["iron"], seg=8, smooth=False)
    B.lathe(c, [(s * 0.34, -s * 0.34), (s * 0.34, -s * 0.28), (s * 0.02, -s * 0.28)], M["iron"], seg=8, smooth=False)
    B.lathe(c, [(s * 0.25, -s * 0.28), (s * 0.27, s * 0.3)], M["glass_warm"], seg=8, smooth=False)
    for k in range(8):
        a = 2 * math.pi * k / 8
        p = c + Vector((math.cos(a) * s * 0.28, math.sin(a) * s * 0.28, 0))
        B.beam(p + Vector((0, 0, -s * 0.3)), p + Vector((0, 0, s * 0.32)), 0.012, 0.012, M["iron"])
    sweep(B, [c + Vector((0, 0, s * 0.66)), t], 0.008, M["iron"], seg=5)
