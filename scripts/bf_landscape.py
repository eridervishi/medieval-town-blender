"""Terrain, embankments, far hills, trees, willows, grass, reeds and rooks."""
import math
import random

import bpy
from mathutils import Matrix, Vector, noise

import bf_common as C
import bf_layout as L
import bf_nodes as N
import bf_props as P

UP = Vector((0, 0, 1))


def _fbm(x, y, s, seed=0.0):
    return noise.fractal(Vector((x * s, y * s, seed)), 1.0, 2.0, 4)


def _street_nearest(x, y):
    best = (1e9, 0.0)
    for a, b in zip(L.STREET, L.STREET[1:]):
        ax, ay, bx, by = a[0], a[1], b[0], b[1]
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        d = math.hypot(x - ax - dx * t, y - ay - dy * t)
        if d < best[0]:
            best = (d, a[2] + (b[2] - a[2]) * t)
    return best


def height(x, y):
    xl, xr = L.left_edge(y), L.right_edge(y)
    if xl < x < xr and y < 146:
        return L.BED_Z
    n = _fbm(x, y, 0.07, 0.4)
    if y >= 146 and x < xr:
        d = max(0.0, xl - x)
        h = 0.92 + L.smooth(146, 150, y) * 0.6 + L.smooth(10, 80, d) * 3.4 + n * 0.5
    elif x <= xl:
        d = xl - x
        h = 0.92 + L.smooth(1.5, 9.0, d) * 0.35 + L.smooth(10, 80, d) * 3.4 + n * L.smooth(2, 18, d) * 0.7
        if x > -15.0 and -4 < y < 13:
            h = min(h, 0.86)
    else:
        d = x - xr
        if y < 22:
            h = 1.75 + L.smooth(2, 22, d) * 1.2
        else:
            h = 1.75 + L.smooth(22, 28, y) * 0.8 + L.smooth(4, 45, d) * 2.4
        h += n * L.smooth(4, 20, d) * 0.6
        rr = math.hypot((x - 39.0) / 1.18, y - 70.0)
        h = max(h, 2.5 + (L.PLATEAU_Z - 0.05 - 2.5) * L.smooth(40.0, 17.0, rr))
        sd, sz = _street_nearest(x, y)
        if sd < 8.0:
            w = L.smooth(8.0, 3.4, sd)
            h = h * (1 - w) + (sz - 0.08) * w
        sx0, sx1, sy0, sy1, qz = L.SQUARE
        out = math.hypot(max(sx0 - 3 - x, 0, x - sx1 - 1), max(sy0 - 1 - y, 0, y - sy1 - 1))
        if out < 3.0:
            w = L.smooth(3.0, 0.0, out)
            h = h * (1 - w) + (qz - 0.05) * w
    if 66.0 < y < 146:
        # beyond the town walls the banks shelve into the water instead of dropping like a quay
        d = (xl - x) if x <= xl else (x - xr)
        shelf = L.smooth(66.0, 76.0, y)
        h = h * (1 - shelf) + (-0.35 + (h + 0.35) * L.smooth(0.0, 4.5, d)) * shelf
    far = math.hypot(x, y - 10)
    if far > 105:
        ridge = 4.5 + 8.0 * max(0.0, _fbm(x, y, 0.005, 2.2) + 0.35)
        valley = 1.0 - 0.55 * math.exp(-((x + 2) / 55.0) ** 2) * (1 - L.smooth(190, 330, y))
        h += L.smooth(105, 270, far) * ridge * valley
        h += L.smooth(300, 520, far) * 11.0 * max(0.0, 0.4 + _fbm(x, y, 0.0035, 9.0))
    return h


def _grid_mesh(name, xs, ys, mat, coll, skip=None, lower=0.0):
    verts = [(x, y, height(x, y) - lower) for y in ys for x in xs]
    nx = len(xs)
    faces = []
    for j in range(len(ys) - 1):
        for i in range(nx - 1):
            if skip and skip(xs[i], xs[i + 1], ys[j], ys[j + 1]):
                continue
            k = j * nx + i
            faces.append((k, k + 1, k + nx + 1, k + nx))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    ob = bpy.data.objects.new(name, me)
    return C.link(ob, coll)


def terrain(coll, M):
    def axis(lo, hi, step):
        n = int(round((hi - lo) / step))
        return [lo + (hi - lo) * i / n for i in range(n + 1)]

    _grid_mesh("terrain_near", axis(-70, 80, 0.7), axis(-70, 162, 0.7), M["terrain"], coll)
    _grid_mesh("terrain_far", axis(-700, 700, 7.0), axis(-280, 820, 7.0), M["far_land"], coll,
               skip=lambda a, b, c, d: a >= -63 and b <= 73 and c >= -63 and d <= 155, lower=0.12)
    B = C.Builder(1)
    B.poly([(-60, -80, L.BED_Z - 0.05), (60, -80, L.BED_Z - 0.05), (60, 160, L.BED_Z - 0.05), (-60, 160, L.BED_Z - 0.05)],
           M["riverbed"])
    B.object("riverbed", coll)


def embankments(coll, M, rng):
    B = C.Builder(2)

    def wall(x, y0, y1, top, facing, thick=0.5):
        y = y0
        while y < y1 - 0.01:
            y2 = min(y1, y + 2.0)
            xa, xb = L.left_edge(y) if facing > 0 else L.right_edge(y), L.left_edge(y2) if facing > 0 else L.right_edge(y2)
            f = [(xa, y, L.BED_Z), (xb, y2, L.BED_Z), (xb, y2, top), (xa, y, top)]
            uv = [(y, L.BED_Z), (y2, L.BED_Z), (y2, top), (y, top)]
            if facing < 0:
                f, uv = f[::-1], uv[::-1]
            B.add(f, [[0, 1, 2, 3]], [uv], M["rubble"])
            s = y
            while s < y2 - 0.05:
                s2 = min(y2, s + rng.uniform(0.55, 1.1))
                xx = L.left_edge(s) if facing > 0 else L.right_edge(s)
                xx2 = L.left_edge(s2) if facing > 0 else L.right_edge(s2)
                B.tone = rng.random()
                B.beam((xx - facing * (thick / 2 - 0.08), s + 0.01, top + 0.05 + rng.uniform(-0.012, 0.012)),
                       (xx2 - facing * (thick / 2 - 0.08), s2 - 0.01, top + 0.05), thick, 0.17, M["stone_block"],
                       jitter=0.02)
                s = s2
            y = y2

    wall(-5.0, -46.0, -0.45, 0.96, 1)
    wall(-5.0, 9.25, 31.0, 0.98, 1)
    wall(15.0, -60.0, 22.0, 1.8, -1)
    wall(15.0, 22.0, 34.0, 2.62, -1)
    # water stairs by the square
    for k in range(8):
        B.box((14.55, 18.4 + k * 0.42, 0.12 + k * 0.23), (0.95, 0.46, 0.34 + k * 0.01), M["stone_block"], jitter=0.015)
    B.object("embankments", coll)
    hull = bpy.data.objects.get("wherry_hull")
    if hull:
        for i, (x, y, yaw, s) in enumerate(((13.7, 6.5, 0.05, 0.85), (13.6, -7.5, 3.2, 0.92), (13.9, 17.0, 3.1, 0.7))):
            o = bpy.data.objects.new(f"moored_punt_{i}", hull.data)
            o.location = (x, y, -0.02)
            o.rotation_euler = (0, 0, yaw)
            o.scale = (s, s, s * 0.9)
            C.link(o, coll)
    barrel = bpy.data.meshes.get("barrel_0")
    sack = bpy.data.meshes.get("sack_stand_2")
    if barrel and sack:
        for i, (x, y) in enumerate(((15.8, 7.4), (16.2, 8.1), (15.9, 14.3), (16.6, 21.4), (15.7, -3.0))):
            P.place(coll, barrel if i % 2 == 0 else sack, f"bank_goods_{i}", (x, y, height(x, y)), (0, 0, i), 0.95)


# --- foliage ----------------------------------------------------------------

def _leaf(B, p, n, size, mat, rng):
    t = n.orthogonal().normalized()
    b = n.cross(t)
    a = rng.uniform(0, 6.28)
    t, b = t * math.cos(a) + b * math.sin(a), b * math.cos(a) - t * math.sin(a)
    pts = [p - t * size, p - t * size * 0.35 + b * size * 0.52, p + t * size * 0.55 + b * size * 0.40,
           p + t * size * 1.15, p + t * size * 0.55 - b * size * 0.40, p - t * size * 0.35 - b * size * 0.52]
    B.poly(pts, mat)


def clump_collection(name, mat, rng, count=4, radius=0.62, leaves=250, leaf=0.085, flat=0.75):
    coll = bpy.data.collections.new(name)          # deliberately not linked into the scene
    for k in range(count):
        B = C.Builder(rng.randrange(9999))
        sprigs = [Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
                  * radius * rng.uniform(0.35, 1.0) for _ in range(22)]
        for s in sprigs:
            s.z *= flat
        for i in range(leaves):
            c = rng.choice(sprigs)
            p = c + Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 0.7))) * radius * 0.13
            n = (p.normalized() * 0.5 + UP * rng.uniform(0.2, 1.0)
                 + Vector((rng.gauss(0, 0.5), rng.gauss(0, 0.5), 0))).normalized()
            B.tone = min(1.0, max(0.0, 0.5 + p.z / radius * 0.4 + rng.uniform(-0.3, 0.3)))
            _leaf(B, p, n, leaf * rng.uniform(0.7, 1.3), mat, rng)
        for s in sprigs[:12]:
            B.beam(Vector((0, 0, -0.1)), s * 0.85, 0.016, 0.016, mat)
        me = B.mesh(f"{name}_{k}")
        ob = bpy.data.objects.new(f"{name}_{k}", me)
        coll.objects.link(ob)
    return coll


def instancer(coll, name, items, clumps, delay):
    """items: (position, euler, size, pick, bend, phase)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(i[0]) for i in items], [], [])
    att = me.attributes.new("rot", "FLOAT_VECTOR", "POINT")
    att.data.foreach_set("vector", [c for i in items for c in i[1]])
    C.set_point_attribute(me, "size", [i[2] for i in items])
    pick = me.attributes.new("pick", "INT", "POINT")
    pick.data.foreach_set("value", [i[3] for i in items])
    C.set_point_attribute(me, "bend", [i[4] for i in items])
    C.set_point_attribute(me, "phase", [i[5] for i in items])
    ob = bpy.data.objects.new(name, me)
    C.link(ob, coll)
    mod = ob.modifiers.new("leaves", "NODES")
    mod.node_group = N.foliage_group()
    N.set_input(mod, "Clumps", clumps)
    N.set_input(mod, "Delay", delay)
    return ob


def crown_points(centre, rx, rz, count, size, picks, rng, base_z, top_z):
    items = []
    c = Vector(centre)
    while len(items) < count:
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        r = rng.uniform(0.45, 1.0) ** 0.5
        lobes = 1.0 + 0.28 * noise.noise(d * 2.1 + Vector((c.x, c.y, 0)))
        p = c + Vector((d.x * rx, d.y * rx, d.z * rz)) * r * lobes
        bend = max(0.0, min(1.0, (p.z - base_z) / max(0.1, top_z - base_z)))
        items.append((p, (rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), rng.uniform(0, 6.28)),
                      size * rng.uniform(0.75, 1.3), rng.randrange(picks), bend, rng.uniform(0, 6.28)))
    return items


def trunk(B, M, base, h, r, rng, branches=6, spread=2.0):
    base = Vector(base)
    lean = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0))
    pts = [base - UP * 0.2, base + lean * 0.3 + UP * h * 0.3, base + lean * 0.8 + UP * h * 0.62, base + lean + UP * h * 0.85]
    path = P.catmull(pts, 7)
    radii = [r * (1.25 if i == 0 else 1.0) * (1 - 0.75 * i / (len(path) - 1)) for i in range(len(path))]
    P.sweep(B, path, r, M["bark"], seg=10, radii=radii)
    for k in range(branches):
        t = rng.uniform(0.35, 0.82)
        start = path[int(t * (len(path) - 1))]
        a = 2 * math.pi * k / branches + rng.uniform(-0.4, 0.4)
        end = start + Vector((math.cos(a) * spread, math.sin(a) * spread, rng.uniform(0.3, 1.1) * spread))
        mid = start.lerp(end, 0.5) + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0.0, 0.4)))
        br = P.catmull([start, mid, end], 6)
        P.sweep(B, br, r * 0.3, M["bark"], seg=6,
                radii=[r * 0.34 * (1 - 0.8 * i / (len(br) - 1)) for i in range(len(br))])


def willow(coll, M, base, h, rng, name):
    B = C.Builder(rng.randrange(9999))
    trunk(B, M, base, h * 0.8, 0.3, rng, branches=7, spread=1.7)
    B.object(name + "_trunk", coll)
    W = C.Builder(rng.randrange(9999))
    base = Vector(base)
    bend, phase = [], []
    radius = h * 0.42
    for s in range(330):
        a = rng.uniform(0, 6.28)
        d = math.sqrt(rng.random())
        top = base + Vector((math.cos(a) * radius * d, math.sin(a) * radius * d, h * (0.98 - 0.30 * d * d) + rng.uniform(-0.4, 0.3)))
        drop = rng.uniform(0.35, 0.62) * h * (0.55 + 0.45 * d)
        drop = min(drop, top.z - max(0.15, height(top.x, top.y) + 0.1) if height(top.x, top.y) > 0 else top.z - 0.25)
        out = Vector((math.cos(a), math.sin(a), 0)) * rng.uniform(0.15, 0.55)
        ph = rng.uniform(0, 6.28)
        n_leaf = int(drop / 0.085)
        for i in range(n_leaf):
            f = i / max(1, n_leaf - 1)
            p = top + out * math.sin(f * math.pi / 2) - UP * drop * f ** 1.15 + Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), 0))
            nrm = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 0.4))).normalized()
            t = (-UP + nrm * 0.45).normalized()
            side = t.cross(nrm).normalized()
            sz = rng.uniform(0.07, 0.11)
            W.tone = min(1.0, max(0.0, rng.random() * 0.6 + 0.4 * (1 - f)))
            before = len(W.verts)
            W.poly([p, p + t * sz * 0.5 + side * sz * 0.14, p + t * sz * 1.15, p + t * sz * 0.5 - side * sz * 0.14],
                   M["leaf_willow"])
            added = len(W.verts) - before
            bend += [f ** 1.4] * added
            phase += [ph + f * 2.0] * added
    ob = W.object(name, coll)
    C.set_point_attribute(ob.data, "bend", bend)
    C.set_point_attribute(ob.data, "phase", phase)
    mod = ob.modifiers.new("sway", "NODES")
    mod.node_group = N.sway_group()
    N.set_input(mod, "Delay", L.GUST_DELAY["foliage"] + rng.uniform(-0.1, 0.25))
    N.set_input(mod, "Amount", 0.55)


def trees(coll, M, rng):
    oak = clump_collection("clumps_oak", M["leaf_oak"], rng)
    dark = clump_collection("clumps_dark", M["leaf_dark"], rng, count=3, radius=0.6, leaves=210, leaf=0.095, flat=1.1)
    T = C.Builder(3)
    k = 0

    def broadleaf(x, y, h, r, clumps=None, per=None, branches=7):
        nonlocal k
        z = height(x, y)
        if z < 0:
            z = 0.9
        trunk(T, M, (x, y, z), h * 0.78, 0.09 + h * 0.022, rng, branches=branches, spread=r * 0.72)
        dist = math.hypot(x - 6, y + 20)
        size = 1.0 if dist < 55 else 1.35
        count = per or int(r * r * (13 if dist < 55 else 7))
        items = crown_points((x, y, z + h - r * 0.82), r * 0.92, r * 0.82, count, size * min(1.15, r / 2.2),
                             len((clumps or oak).objects), rng, z, z + h)
        instancer(coll, f"tree_crown_{k:03d}", items, clumps or oak, L.GUST_DELAY["foliage"] + rng.uniform(-0.15, 0.3)
                  + (0.25 if y > 40 else 0.0))
        k += 1

    def poplar(x, y, h):
        nonlocal k
        z = height(x, y)
        trunk(T, M, (x, y, z), h * 0.7, 0.16, rng, branches=3, spread=0.5)
        items = crown_points((x, y, z + h * 0.57), h * 0.115, h * 0.43, int(h * 8), 0.85, len(dark.objects), rng, z, z + h)
        instancer(coll, f"poplar_{k:03d}", items, dark, L.GUST_DELAY["foliage"] + 0.3)
        k += 1

    # left bank: behind the mill and along the wall
    for x, y, h, r in ((-14.5, -9.0, 8.5, 3.0), (-19.0, -2.0, 9.5, 3.4), (-15.0, 7.0, 8.0, 2.7), (-13.0, 20.5, 7.0, 2.4),
                       (-23.0, 11.0, 9.0, 3.2), (-11.0, 41.5, 7.5, 2.6), (-18.5, 43.0, 9.0, 3.1), (-27.0, 30.0, 10.0, 3.6),
                       (-35.0, 12.0, 11.0, 4.0), (-24.0, 52.0, 9.5, 3.4), (-17.0, 61.0, 8.5, 3.0), (-33.0, 45.0, 10.5, 3.8),
                       (-40.0, 28.0, 11.0, 4.0), (-30.0, -8.0, 10.0, 3.6), (-15.0, 74.0, 8.0, 3.0), (-26.0, 68.0, 10.0, 3.5),
                       (-44.0, 58.0, 11.0, 4.1), (-13.0, 88.0, 8.5, 3.1)):
        broadleaf(x, y, h, r)
    # right bank: gardens and the castle slopes
    for x, y, h, r in ((30.5, 19.5, 4.6, 1.6), (28.5, 10.0, 4.5, 1.7), (28.5, 1.5, 3.8, 1.4), (27.0, -6.0, 3.4, 1.3),
                       (34.0, 21.5, 6.0, 2.2), (43.0, 24.0, 8.5, 3.0), (40.0, 36.0, 6.5, 2.4), (48.0, 33.0, 8.0, 3.0),
                       (37.5, 47.0, 5.0, 1.9), (47.0, 47.0, 6.5, 2.5), (53.0, 46.0, 8.5, 3.2), (56.0, 62.0, 8.0, 3.0),
                       (17.5, 41.5, 4.8, 1.7), (16.5, 50.5, 5.2, 1.8), (18.0, 62.0, 6.0, 2.2), (14.0, 70.0, 6.5, 2.4),
                       (21.0, 74.0, 7.0, 2.6), (60.0, 80.0, 9.0, 3.4), (50.0, 90.0, 8.5, 3.2), (24.0, 92.0, 8.0, 3.0),
                       (33.0, 98.0, 8.5, 3.1), (55.0, 20.0, 9.5, 3.5), (50.0, 6.0, 9.0, 3.3), (33.0, 7.5, 3.6, 1.4), (22.5, -2.5, 2.9, 1.15), (24.8, -7.0, 3.1, 1.2), (21.8, -9.8, 2.7, 1.1),
                       (26.8, -1.8, 3.0, 1.15), (29.5, -9.5, 3.3, 1.3), (37.0, 3.0, 4.2, 1.6), (36.0, -9.0, 4.4, 1.7),
                       (62.0, 36.0, 9.5, 3.6), (66.0, 55.0, 10.0, 3.8)):
        broadleaf(x, y, h, r)
    # the slope below the castle, above the river wall
    placed = tries = 0
    while placed < 30 and tries < 3000:          # behind the lower river wall
        tries += 1
        y = rng.uniform(37, 55)
        x = rng.uniform(L.right_edge(y) + 2.4, L.right_edge(y) + 9.0)
        if _street_nearest(x, y)[0] < 5.6:
            continue
        placed += 1
        broadleaf(x, y, rng.uniform(4.0, 5.8), rng.uniform(1.6, 2.3), per=rng.randint(34, 50), branches=3)
    placed = tries = 0
    while placed < 92 and tries < 6000:
        tries += 1
        y = rng.uniform(46, 100)
        x = rng.uniform(L.right_edge(y) + 2.2, L.right_edge(y) + 20.0)
        if _street_nearest(x, y)[0] < 5.0 or math.hypot((x - 38) / 1.2, y - 70) < 13.5 or x > 31:
            continue
        placed += 1
        broadleaf(x, y, rng.uniform(3.6, 6.6), rng.uniform(1.5, 2.6), per=rng.randint(30, 48), branches=3)
    # the far meadows by the river
    for _ in range(46):
        y = rng.uniform(86, 190)
        x = rng.choice((rng.uniform(-60, -16), rng.uniform(8, 36), rng.uniform(55, 100)))
        if L.left_edge(y) - 1.5 < x < L.right_edge(y) + 1.5:
            continue
        broadleaf(x, y, rng.uniform(6, 10), rng.uniform(2.4, 3.8), per=rng.randint(30, 50), branches=3)
    for x, y, h in ((-9.5, 80.0, 12.0), (-9.8, 85.0, 13.5), (-10.5, 91.0, 11.5), (9.5, 96.0, 12.5), (10.0, 103.0, 13.0),
                    (11.0, 110.0, 11.0), (-20.0, 120.0, 12.0)):
        poplar(x, y, h)
    T.object("tree_trunks", coll)
    # willows leaning to the water
    willow(coll, M, (-7.2, 17.0, 0.95), 6.0, rng, "willow_quay")
    willow(coll, M, (-7.0, -16.0, 0.95), 6.4, rng, "willow_upstream")
    willow(coll, M, (17.2, -18.0, 1.8), 6.0, rng, "willow_right")
    willow(coll, M, (-8.0, 25.5, 1.0), 5.2, rng, "willow_bridge")
    # shrubs
    items = []
    for _ in range(420):
        side = rng.random()
        if side < 0.45:
            x, y = rng.uniform(-16, -6), rng.uniform(-40, 75)
            if -13 < x and -3 < y < 12.5:
                continue
        elif side < 0.8:
            y = rng.uniform(-40, 22)
            x = rng.uniform(16.2, 19.5)
        else:
            x, y = rng.uniform(26, 54), rng.uniform(36, 66)
            if _street_nearest(x, y)[0] < 5.5 or math.hypot(x - 38, y - 70) < 15:
                continue
        z = height(x, y)
        if z < 0.3:
            continue
        s = rng.uniform(0.35, 0.8)
        items.append((Vector((x, y, z + s * 0.35)), (0, 0, rng.uniform(0, 6.28)), s, rng.randrange(len(oak.objects)), 0.04,
                      rng.uniform(0, 6.28)))
    # leafy growth trailing into the water along the inside of the bend, near enough to need real leaves
    for _ in range(900):
        y = rng.uniform(66, 124)
        x = L.right_edge(y) + rng.uniform(-0.9, 2.6)
        s = rng.uniform(1.0, 2.5)
        items.append((Vector((x, y, rng.uniform(-0.1, 0.35) * s + max(0.0, x - L.right_edge(y)) * 0.35)),
                      (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 6.28)), s,
                      rng.randrange(len(oak.objects)), 0.03, rng.uniform(0, 6.28)))
    for _ in range(700):                       # and up the slope behind them
        y = rng.uniform(64, 104)
        x = L.right_edge(y) + rng.uniform(1.5, 10.0)
        if x > 3.0 and y < 76:
            x = rng.uniform(L.right_edge(y) + 1.0, 3.0)
        s = rng.uniform(1.4, 3.0)
        items.append((Vector((x, y, height(x, y) + 0.3 * s)), (rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0, 6.28)),
                      s, rng.randrange(len(oak.objects)), 0.02, rng.uniform(0, 6.28)))
    instancer(coll, "shrubs", items, oak, L.GUST_DELAY["foliage"])


def grass(coll, M, rng):
    def tufts(name, mat, count, blades, hmin, hmax, width, spread):
        c = bpy.data.collections.new(name)
        for k in range(count):
            B = C.Builder(rng.randrange(9999))
            for _ in range(blades):
                base = Vector((rng.gauss(0, spread), rng.gauss(0, spread), 0))
                h = rng.uniform(hmin, hmax)
                lean = Vector((rng.gauss(0, 0.28), rng.gauss(0, 0.28), 0)) * h
                side = Vector((rng.gauss(0, 1), rng.gauss(0, 1), 0)).normalized() * width
                mid = base + lean * 0.35 + UP * h * 0.62
                tip = base + lean + UP * h * rng.uniform(0.82, 1.0)
                B.tone = rng.random()
                B.poly([base - side, base + side, mid + side * 0.7, mid - side * 0.7], mat)
                B.poly([mid - side * 0.7, mid + side * 0.7, tip], mat)
            c.objects.link(bpy.data.objects.new(f"{name}_{k}", B.mesh(f"{name}_{k}")))
        return c

    short = tufts("tufts_grass", M["grass"], 4, 34, 0.12, 0.34, 0.008, 0.07)
    reeds = tufts("tufts_reed", M["reed"], 4, 26, 0.65, 1.35, 0.012, 0.12)

    def scatter(region, n, clumps, smin, smax, name, bend):
        items = []
        for _ in range(n):
            x, y = region(rng)
            z = height(x, y)
            if z < 0.1:
                z = -0.08
            items.append((Vector((x, y, z - 0.02)), (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), rng.uniform(0, 6.28)),
                          rng.uniform(smin, smax), rng.randrange(len(clumps.objects)), bend, rng.uniform(0, 6.28)))
        instancer(coll, name, items, clumps, L.GUST_DELAY["foliage"] - 0.4)

    def left(r):
        while True:
            x, y = -5.0 - abs(r.gauss(0, 2.6)) - 0.35, r.uniform(-45, 31)
            if not (x > -12.2 and -1.8 < y < 11.0):
                return x, y

    scatter(left, 2600, short, 0.7, 1.5, "grass_left", 0.01)
    scatter(lambda r: (15.5 + abs(r.gauss(0, 2.8)), r.uniform(-45, 22)), 1500, short, 0.7, 1.5, "grass_right", 0.01)

    def slopes(r):
        while True:
            x, y = r.uniform(18, 58), r.uniform(34, 74)
            if _street_nearest(x, y)[0] > 3.6 and x > L.right_edge(y) + 1:
                return x, y

    scatter(slopes, 1800, short, 1.0, 2.0, "grass_slopes", 0.01)
    scatter(lambda r: (r.uniform(17.6, 40.0), r.uniform(-16.0, 15.0)), 3400, short, 0.6, 1.4, "grass_yards", 0.008)

    def waterside(r):
        pick = r.random()
        if pick < 0.5:
            y = r.choice((r.uniform(-40, -9), r.uniform(13.5, 30)))
            return -4.72 + abs(r.gauss(0, 0.16)), y
        if pick < 0.85:
            return 14.75 - abs(r.gauss(0, 0.18)), r.choice((r.uniform(-45, -12), r.uniform(23, 24.5), r.uniform(10.5, 13.0)))
        y = r.uniform(76, 130)
        return (L.left_edge(y) + 0.4 if r.random() < 0.5 else L.right_edge(y) - 0.4), y

    scatter(waterside, 330, reeds, 0.6, 1.1, "reeds", 0.015)
    scatter(lambda r: (-5.05 - abs(r.gauss(0, 0.45)), r.uniform(33.5, 66.0)), 260, reeds, 0.45, 0.95, "reeds_under_wall", 0.012)
    scatter(lambda r: (-5.2 - abs(r.gauss(0, 0.6)), r.uniform(33.5, 66.0)), 700, short, 1.0, 2.2, "grass_under_wall", 0.01)


def far_forest(coll, M, rng):
    c = bpy.data.collections.new("far_trees")
    for k in range(5):
        B = C.Builder(100 + k)
        for lump in range(rng.randint(9, 13)):
            cx, cy = rng.gauss(0, 0.9), rng.gauss(0, 0.9)
            cz = rng.uniform(1.2, 3.9) - 0.12 * (cx * cx + cy * cy)
            r = rng.uniform(0.6, 1.15)
            prof = [(max(0.02, r * math.sin(math.pi * i / 5)), -r * math.cos(math.pi * i / 5)) for i in range(6)]
            B.lathe((cx, cy, cz), prof, M["far_tree"], seg=7)
        me = B.mesh(f"far_tree_{k}")
        for v in me.vertices:
            v.co += Vector((noise.noise(v.co * 2.3), noise.noise(v.co * 2.3 + Vector((5, 0, 0))),
                            noise.noise(v.co * 2.3 + Vector((0, 7, 0))))) * 0.45
        c.objects.link(bpy.data.objects.new(f"far_tree_{k}", me))
    items = []

    def plant(x, y, smin, smax):
        items.append((Vector((x, y, max(height(x, y), 0.1) - 0.5)), (0, 0, rng.uniform(0, 6.28)), rng.uniform(smin, smax),
                      rng.randrange(5), 0.0, 0.0))

    tries = 0
    while len(items) < 26000 and tries < 400000:
        tries += 1
        r = rng.uniform(100, 640) if rng.random() < 0.7 else rng.uniform(100, 300)
        a = rng.uniform(-1.9, 1.9)
        x, y = r * math.sin(a), 10 + r * math.cos(a)
        forest = _fbm(x, y, 0.011, 7.7) + 0.3 * _fbm(x, y, 0.05, 1.1)
        if forest < -0.06:
            continue
        if L.left_edge(y) - 3 < x < L.right_edge(y) + 3 and y < 230:
            continue
        plant(x, y, 0.5, 1.05)
    for _ in range(900):
        y = rng.uniform(62, 150)
        side = rng.random() < 0.5
        x = (L.left_edge(y) - rng.uniform(0.3, 6.0)) if side else (L.right_edge(y) + rng.uniform(0.3, 6.0))
        if side and y < 72:
            continue
        plant(x, y, 0.3, 0.8)
    for _ in range(900):                       # wooded inside of the bend, right down to the water
        y = rng.uniform(66, 140)
        plant(L.right_edge(y) + rng.uniform(-0.4, 13.0), y, 0.4, 0.95)
    for _ in range(420):                       # the closing wood: the river turns out of sight behind it
        y = rng.uniform(116, 150)
        plant(rng.uniform(L.left_edge(y) - 4.0, L.right_edge(y) + 4.0), y, 0.7, 1.4)
    for _ in range(260):                       # and the wood beyond
        plant(rng.uniform(-34, 14), rng.uniform(144, 172), 0.7, 1.35)
    # wooded river banks and slopes closing the view beyond the bend
    n = 0
    while n < 2600:
        y = rng.uniform(88, 175)
        x = rng.uniform(-85, 75)
        edge = min(abs(x - L.left_edge(y)), abs(x - L.right_edge(y)))
        if L.left_edge(y) - 1.5 < x < L.right_edge(y) + 1.5:
            continue
        if edge > 14 and _fbm(x, y, 0.04, 3.3) < 0.05:
            continue
        plant(x, y, 0.55, 1.1)
        n += 1
    instancer(coll, "far_forest", items, c, 0.0)


def rooks(coll, M, rng):
    """A few birds wheeling by the bell tower."""
    body = C.Builder(5)
    body.lathe((0, 0, 0), [(0.004, -0.2), (0.07, -0.05), (0.06, 0.1), (0.004, 0.24)], M["dark"], seg=6)
    body_me = body.mesh("rook_body")
    body_me.transform(Matrix.Rotation(math.radians(-90), 4, "X"))
    wing = C.Builder(6)
    wing.poly([(0, 0.09, 0), (0.28, 0.05, 0), (0.55, -0.07, 0), (0.3, -0.09, 0), (0, -0.1, 0)], M["dark"])
    wing_me = wing.mesh("rook_wing")
    cx, cy = L.KEEP_CENTRE
    for i in range(7):
        root = C.empty(f"rook_{i}", (0, 0, 0), coll, 0.2)
        b = bpy.data.objects.new(f"rook_{i}_body", body_me)
        C.link(b, coll)
        b.parent = root
        wings = []
        for side in (-1, 1):
            w = bpy.data.objects.new(f"rook_{i}_wing{side}", wing_me)
            C.link(w, coll)
            w.parent = root
            w.scale = (side, 1, 1)
            wings.append((w, side))
        rad = rng.uniform(5, 13)
        zc = L.PLATEAU_Z + rng.uniform(17, 25)
        a0, sp = rng.uniform(0, 6.28), rng.uniform(0.35, 0.6)
        off = Vector((rng.uniform(-8, 2), rng.uniform(-6, 4), 0))
        ph = rng.uniform(0, 6.28)
        size = rng.uniform(0.9, 1.15)
        root.scale = (size, size, size)
        for f in range(1, L.FRAMES + 1, 2):
            t = (f - 1) / L.FPS
            a = a0 + sp * t
            root.location = (cx + off.x + rad * math.cos(a), cy + off.y + rad * 0.6 * math.sin(a), zc + 0.7 * math.sin(a * 2 + ph))
            root.rotation_euler = (0, -0.3, math.atan2(0.6 * math.cos(a), -math.sin(a)) - math.pi / 2)
            root.keyframe_insert("location", frame=f)
            root.keyframe_insert("rotation_euler", frame=f)
            glide = 0.5 + 0.5 * math.sin(t * 1.3 + ph)
            flap = math.sin(t * 17 + ph) * (0.25 + 0.55 * max(0.0, glide - 0.25))
            for w, side in wings:
                w.rotation_euler = (0, -side * flap, 0)
                w.keyframe_insert("rotation_euler", frame=f)


def build(M, parent):
    rng = random.Random(8642)
    coll = C.collection("Landscape", parent)
    terrain(coll, M)
    embankments(coll, M, rng)
    trees(coll, M, rng)
    grass(coll, M, rng)
    far_forest(coll, M, rng)
    rooks(coll, M, rng)
    return []
