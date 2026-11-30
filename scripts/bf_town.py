"""Half-timbered houses, the market, town walls, townsfolk and the fluttering cloth they share."""
import math
import random

import bpy
from mathutils import Matrix, Vector, noise

import bf_arch as A
import bf_common as C
import bf_layout as L
import bf_nodes as N
import bf_props as P

UP = Vector((0, 0, 1))
PLASTERS = ("plaster_lime", "plaster_lime", "plaster_sand", "plaster_ochre", "plaster_rose", "plaster_white")
CHIMNEYS = []


# --- cloth ------------------------------------------------------------------

def cloth_attributes(me, n, free, wave, lift, ripple):
    free_v, wave_v, lift_v, rip_v = [], [], [], []
    for u, v in n:
        free_v.append(free(u, v))
        wave_v.append(wave(u, v))
        lift_v.extend(lift(u, v) if callable(lift) else lift)
        rip_v.extend(ripple(u, v) if callable(ripple) else ripple)
    C.set_point_attribute(me, "free", free_v)
    C.set_point_attribute(me, "wave", wave_v)
    for name, values in (("lift", lift_v), ("ripple", rip_v)):
        att = me.attributes.new(name, "FLOAT_VECTOR", "POINT")
        att.data.foreach_set("vector", values)


def add_flutter(ob, delay, rate):
    mod = ob.modifiers.new("wind", "NODES")
    mod.node_group = N.flutter_group()
    N.set_input(mod, "Delay", delay)
    N.set_input(mod, "Rate", rate)


def cloth_panel(coll, name, fn, nu, nv, mat, delay, free, wave, lift, ripple, rate=8.0, uv=(1.0, 1.0)):
    B = C.Builder(90)
    B.grid(fn, nu, nv, mat, uv_scale=uv)
    ob = B.object(name, coll)
    params = [(i / nu, j / nv) for i in range(nu + 1) for j in range(nv + 1)]
    cloth_attributes(ob.data, params, free, wave, lift, ripple)
    add_flutter(ob, delay, rate)
    return ob


def fleur(coll, M, name, at, size, delay=0.0, free=None, wave=None, lift=(0, 0, 0), ripple=(0, 0, 0), rate=8.0,
          base_v=0.4, mat=None):
    """A fleur-de-lis in gold, drawn point by point on a cloth surface `at(du, dv)`; dv grows downward."""
    petals = [
        [(0, -0.52), (0.1, -0.34), (0.13, -0.16), (0.05, 0.1), (-0.05, 0.1), (-0.13, -0.16), (-0.1, -0.34)],
        [(0.07, 0.1), (0.12, -0.1), (0.24, -0.24), (0.4, -0.22), (0.46, -0.04), (0.37, 0.06), (0.34, -0.07),
         (0.24, -0.08), (0.17, 0.1)],
        [(-0.07, 0.1), (-0.17, 0.1), (-0.24, -0.08), (-0.34, -0.07), (-0.37, 0.06), (-0.46, -0.04), (-0.4, -0.22),
         (-0.24, -0.24), (-0.12, -0.1)],
        [(-0.23, 0.12), (0.23, 0.12), (0.23, 0.22), (-0.23, 0.22)],
        [(-0.05, 0.24), (0.05, 0.24), (0.16, 0.42), (0.03, 0.36), (0, 0.5), (-0.03, 0.36), (-0.16, 0.42)],
    ]
    B = C.Builder(91)
    params = []
    for outline in petals:
        pts = [at(du * size, dv * size) for du, dv in outline]
        B.poly(pts, mat or M["team_gold"])
        params += [(du * size, base_v + dv * size * 0.6) for du, dv in outline]
    ob = B.object(name, coll)
    if free:
        cloth_attributes(ob.data, params, free, wave, lift, ripple)
        add_flutter(ob, delay, rate)
    return ob


def pennant(coll, M, name, top, length=2.4, width=0.55, pole=1.4, mat=None, delay=None):
    """A swallow-tailed pennon on a short pole; it hangs slack and streams out in the gust."""
    top = Vector(top)
    delay = L.GUST_DELAY["pennant"] if delay is None else delay
    B = C.Builder(92)
    B.cylinder(top, top + UP * pole, 0.035, M["oak_warm"], r1=0.025, seg=7)
    B.lathe(top + UP * pole, [(0.03, 0.0), (0.065, 0.07), (0.002, 0.2)], M["gilt"], seg=8)
    B.object(name + "_pole", coll)
    wind = Vector(L.WIND_DIR).normalized()
    side = UP.cross(wind).normalized()
    head = top + UP * (pole - 0.04)

    def fn(u, v):
        notch = 0.28 * max(0.0, u - 0.72) / 0.28 * (1 - abs(v - 0.5) * 2)
        along = length * (u - notch)
        w = width * (1 - 0.5 * u)
        droop = length * 0.38 * u ** 1.4
        return (head + wind * along * (1 - 0.12 * u) - UP * (width / 2 + (v - 0.5) * w + droop)
                + side * (0.05 * math.sin(u * 7 + v * 2) * u))

    cloth_panel(coll, name, fn, 30, 5, mat or M["team_blue"], delay,
                free=lambda u, v: u ** 0.8, wave=lambda u, v: u * 11.0 + v * 0.7,
                lift=lambda u, v: tuple(UP * (length * 0.30 * u ** 1.2) + wind * (length * 0.05 * u)),
                ripple=tuple(side * (0.24 * length / 2.4)), rate=10.5, uv=(length, width))


# --- houses -----------------------------------------------------------------

def _frame_floor(B, P_, face, width, z0, z1, M, rng, plaster, windows=True, jetty_joists=0.0):
    wood = M["timber_town"]
    mats = (wood, M["endgrain"])
    P_.poly([face.p(0, z0), face.p(width, z0), face.p(width, z1), face.p(0, z1)], plaster)
    A.timber(B, face, 0, z0 + 0.09, width, z0 + 0.09, 0.19, mats, depth=0.12, proud=0.07)
    A.timber(B, face, 0, z1 - 0.07, width, z1 - 0.07, 0.15, mats, depth=0.1, proud=0.06)
    bays = max(2, int(round(width / rng.uniform(0.9, 1.25))))
    xs = [0.07] + [width * i / bays for i in range(1, bays)] + [width - 0.07]
    for x in xs:
        A.timber(B, face, x, z0 + 0.15, x + rng.uniform(-0.03, 0.03), z1 - 0.12, 0.13, mats, depth=0.1)
    mid = z0 + (z1 - z0) * 0.45
    style = rng.randrange(3)
    for i in range(bays):
        a, b = xs[i] + 0.06, xs[i + 1] - 0.06
        end = i in (0, bays - 1)
        win = windows and (b - a) > 0.55 and not end and rng.random() < 0.75
        if win:
            A.timber(B, face, a, mid, b, mid, 0.1, mats)
            A.window(B, face, a + 0.1, b - 0.1, mid + 0.12, z1 - 0.28, M, rng, lead=False, frame=wood,
                     shutters=rng.random() < 0.5, depth=0.012,
                     glass=M["glass_warm"] if rng.random() < 0.22 else M["glass"])
        else:
            A.timber(B, face, a, mid, b, mid, 0.09, mats)
        low_hi = mid - 0.05
        if style == 0 or end:
            lo, hi = (a, b) if i < bays / 2 else (b, a)
            A.timber(B, face, lo, z0 + 0.18, hi, low_hi if not end else z1 - 0.14, 0.11, mats, proud=0.045)
        elif style == 1:
            A.timber(B, face, a, z0 + 0.18, b, low_hi, 0.09, mats, proud=0.045)
            A.timber(B, face, b, z0 + 0.18, a, low_hi, 0.09, mats, proud=0.04)
        else:
            A.timber(B, face, (a + b) / 2, z0 + 0.18, (a + b) / 2, low_hi, 0.09, mats, proud=0.045)
    if jetty_joists:
        x = 0.2
        while x < width - 0.1:
            B.beam(face.p(x, z0 - 0.08, -jetty_joists - 0.1), face.p(x, z0 - 0.08, 0.1), 0.12, 0.14, wood,
                   M["endgrain"])
            x += 0.42
        P_.poly([face.p(0, z0, -jetty_joists), face.p(width, z0, -jetty_joists), face.p(width, z0, 0),
                 face.p(0, z0, 0)], wood)


def house(coll, M, name, base, front, width, depth, floors, rng, gable_front=True, stone_ground=True,
          pitch=55, jetty=0.24, plaster=None, shop=False, chimney=True, smoke=False, foundation=2.5):
    """`base` is the middle of the footprint on the ground; `front` the outward direction of the front."""
    B, PL, R = C.Builder(rng.randrange(9999)), C.Builder(rng.randrange(9999)), C.Builder(rng.randrange(9999))
    base = Vector(base)
    n = Vector((front[0], front[1], 0)).normalized()
    u = UP.cross(n).normalized()
    plaster = M[plaster or rng.choice(PLASTERS)]
    wood = M["timber_town"]
    mats = (wood, M["endgrain"])
    ground_h, floor_h = 2.75, 2.35

    def faces(extra):
        f0 = base + n * (depth / 2 + extra) - u * width / 2
        f1 = base + n * (depth / 2 + extra) + u * width / 2
        b0 = base - n * depth / 2 - u * width / 2
        b1 = base - n * depth / 2 + u * width / 2
        d = depth + extra
        return {"front": (A.Face(f0, u, n), width), "right": (A.Face(f1, -n, u), d),
                "back": (A.Face(b1, -u, -n), width), "left": (A.Face(b0, n, -u), d)}

    # ground floor on its footing
    g = faces(0.0)
    mat = M["rubble_town"] if stone_ground else plaster
    for key, (face, w) in g.items():
        PL.poly([face.p(0, -foundation), face.p(w, -foundation), face.p(w, ground_h), face.p(0, ground_h)],
                M["rubble_town"])
        if not stone_ground:
            PL.poly([face.p(0, 0.55, 0.008), face.p(w, 0.55, 0.008), face.p(w, ground_h, 0.008),
                     face.p(0, ground_h, 0.008)], mat)
            for x in [0.08] + [w * i / 3 for i in (1, 2)] + [w - 0.08]:
                A.timber(B, face, x, 0.55, x, ground_h, 0.15, mats)
            A.timber(B, face, 0, 0.6, w, 0.6, 0.14, mats, proud=0.065)
        A.timber(B, face, 0, ground_h - 0.1, w, ground_h - 0.1, 0.2, mats, depth=0.14, proud=0.08)
    face, w = g["front"]
    door_x = rng.uniform(0.35, max(0.4, w * 0.3))
    A.panel(PL, face, door_x, door_x + 1.0, 0.0, 2.15, M["dark"], 0.012)
    A.plank_door(B, face, door_x + 0.04, door_x + 0.96, 0.02, 2.1, M, rng, open_angle=rng.choice((0.0, 0.0, 1.9)),
                 mat=M["door"])
    for x in (door_x - 0.02, door_x + 1.02):
        A.timber(B, face, x, 0.0, x, 2.28, 0.16, mats, proud=0.09)
    A.timber(B, face, door_x - 0.12, 2.24, door_x + 1.12, 2.24, 0.18, mats, proud=0.1)
    wx = door_x + 1.45
    if w - wx > 1.0:
        wide = min(w - wx - 0.3, 1.9 if shop else 1.0)
        A.panel(PL, face, wx, wx + wide, 0.95, 2.1, M["dark"], 0.012)
        if shop:
            A.timber(B, face, wx - 0.05, 2.14, wx + wide + 0.05, 2.14, 0.12, mats, proud=0.09)
            # drop shutter used as a counter, with wares
            B.beam(face.p(wx, 0.92, 0.28), face.p(wx + wide, 0.92, 0.28), 0.52, 0.06, wood, M["endgrain"])
            for k in range(int(wide / 0.28)):
                c = face.p(wx + 0.18 + k * 0.28, 1.0, 0.26)
                P.sweep(B, [c, c + face.u * 0.01 + UP * 0.1], 0.09, M[rng.choice(("pottery", "bread", "cabbage"))], seg=7)
        else:
            A.window(B, face, wx, wx + wide, 1.05, 2.05, M, rng, lead=False, frame=wood, depth=0.016,
                     glass=M["glass_warm"] if rng.random() < 0.3 else M["glass"])
    for key in ("right", "left", "back"):
        face, w = g[key]
        if rng.random() < 0.8:
            x = rng.uniform(0.4, w - 1.3)
            A.window(B, face, x, x + 0.75, 1.15, 2.05, M, rng, lead=False, frame=wood, shutters=False, depth=0.016)

    z = ground_h
    extra = 0.0
    for fl in range(floors - 1):
        extra += jetty
        f = faces(extra)
        for key, (face, w) in f.items():
            _frame_floor(B, PL, face, w, z, z + floor_h, M, rng, plaster,
                         jetty_joists=jetty if key == "front" else 0.0)
        z += floor_h

    # roof
    top = z
    t = math.tan(math.radians(pitch))
    over = 0.32
    d_total = depth + extra
    centre = base + n * (extra / 2)
    if gable_front:
        half, ridge_len, across, along = width / 2, d_total, u, n
    else:
        half, ridge_len, across, along = d_total / 2, width, n, u
    rise = half * t
    eave = half + over
    ze = top - over * t
    zr = top + rise
    length = eave / math.cos(math.radians(pitch))
    for sgn in (1, -1):
        up = -across * sgn * math.cos(math.radians(pitch)) + UP * math.sin(math.radians(pitch))
        a = centre + across * sgn * eave - along * (ridge_len / 2 + 0.28) + UP * ze
        b = centre + across * sgn * eave + along * (ridge_len / 2 + 0.28) + UP * ze
        a = Vector((a.x, a.y, base.z + ze))
        b = Vector((b.x, b.y, base.z + ze))
        if (b - a).cross(up).z < 0:
            a, b = b, a
        sl = A.Slope(a, b, up, length)
        A.tiled_courses(R, sl, M["slate_tex"], course=0.30, step=0.032)
        R.poly([sl.p(0, 0, -0.045), sl.p(0, length, -0.045), sl.p(sl.width, length, -0.045), sl.p(sl.width, 0, -0.045)],
               wood)
        for uu in (0.02, sl.width - 0.02):
            B.beam(sl.p(uu, -0.02, -0.04), sl.p(uu, length, -0.04), 0.08, 0.17, wood, M["endgrain"], up=sl.n)
        B.beam(sl.p(0, 0.02, -0.05), sl.p(sl.width, 0.02, -0.05), 0.06, 0.11, wood, M["endgrain"], up=sl.n)
    r0 = centre - along * (ridge_len / 2 + 0.28)
    r1 = centre + along * (ridge_len / 2 + 0.28)
    r0 = Vector((r0.x, r0.y, base.z + zr + 0.03))
    r1 = Vector((r1.x, r1.y, base.z + zr + 0.03))
    R.cylinder(r0, r1, 0.085, M["lead"], seg=8)
    for p in (r0, r1):
        A.finial(R, p, M, rng.uniform(0.55, 0.85))

    # gable ends
    f = faces(extra)
    keys = ("front", "back") if gable_front else ("right", "left")
    for key in keys:
        face, w = f[key]
        mid = w / 2
        PL.poly([face.p(0, top), face.p(w, top), face.p(mid, zr - 0.03)], plaster)
        A.timber(B, face, 0, top + 0.06, w, top + 0.06, 0.16, mats, depth=0.12, proud=0.075)
        for sx, x in ((1, 0.0), (-1, w)):
            A.timber(B, face, x + sx * 0.04, top + 0.04, mid, zr - 0.08, 0.14, mats, depth=0.1, proud=0.065)
        collar = top + rise * 0.55
        A.timber(B, face, mid - mid * 0.45, collar, mid + mid * 0.45, collar, 0.12, mats)
        A.timber(B, face, mid, collar, mid, zr - 0.15, 0.11, mats)
        for x in (mid - 0.42, mid + 0.42):
            A.timber(B, face, x, top + 0.1, x, collar, 0.1, mats)
        for sgn in (-1, 1):
            A.timber(B, face, mid + sgn * 0.45, top + 0.1, mid + sgn * mid * 0.72, top + rise * 0.24, 0.09, mats,
                     proud=0.045)
        if rise > 1.8 and key in ("front", "right"):
            A.window(B, face, mid - 0.3, mid + 0.3, top + 0.35, collar - 0.15, M, rng, lead=False, frame=wood,
                     shutters=False, depth=0.016, glass=M["glass_warm"] if rng.random() < 0.25 else M["glass"])
    # side walls need no infill above the wall plate when the ridge runs across them
    if not gable_front:
        face, w = f["front"]
        for k in range(1 if width < 5.5 else 2):
            x = w * (0.5 if width < 5.5 else (0.3 + 0.4 * k))
            _dormer(B, PL, R, face, x, top, t, M, rng, plaster)

    if chimney:
        side = rng.choice((-1, 1))
        c = centre + along * (ridge_len * 0.22 * side) + across * (half * 0.42 * rng.choice((-1, 1)))
        h0, h1 = top, zr + 0.55
        zc = base.z + (h0 + h1) / 2
        rot = Matrix((u, n, UP)).transposed()
        if rot.determinant() < 0:
            rot = Matrix((-u, n, UP)).transposed()
        B.box((c.x, c.y, zc), (0.55, 0.5, h1 - h0), M["rubble_town"], rot=rot, jitter=0.01)
        B.box((c.x, c.y, base.z + h1 + 0.05), (0.68, 0.62, 0.1), M["lime_block"], rot=rot, jitter=0.008)
        B.cylinder((c.x, c.y, base.z + h1 + 0.08), (c.x, c.y, base.z + h1 + 0.42), 0.14, M["pottery"], r1=0.11, seg=10,
                   cap=False)
        if smoke:
            CHIMNEYS.append((c.x, c.y, base.z + h1 + 0.48))

    for builder, suffix in ((B, "frame"), (PL, "walls"), (R, "roof")):
        builder.object(f"{name}_{suffix}", coll)


def _dormer(B, PL, R, face, x, eave_z, t, M, rng, plaster):
    wood = M["timber_town"]
    mats = (wood, M["endgrain"])
    w, h = 1.1, 1.15
    back = 0.32
    z0 = eave_z + back * t
    dface = A.Face(face.p(x - w / 2, 0, -back + 0.04), face.u, face.n)
    PL.poly([dface.p(0, z0), dface.p(w, z0), dface.p(w, z0 + h), dface.p(w / 2, z0 + h + 0.78), dface.p(0, z0 + h)],
            plaster)
    A.window(B, dface, 0.24, w - 0.24, z0 + 0.22, z0 + h - 0.1, M, rng, lead=False, frame=wood, shutters=False,
             depth=0.016, glass=M["glass_warm"] if rng.random() < 0.3 else M["glass"])
    for a in (0.05, w - 0.05):
        A.timber(B, dface, a, z0, a, z0 + h, 0.12, mats)
    A.timber(B, dface, 0, z0 + h, w, z0 + h, 0.1, mats)
    depth = (h + 0.8) / t + 0.1
    for a, nrm in ((0.0, -1), (w, 1)):
        quad = [dface.p(a, z0), dface.p(a, z0 + h), dface.p(a, z0 + h, -h / t)]
        PL.poly(quad if nrm > 0 else quad[::-1], plaster)
    peak = z0 + h + 0.82
    for sgn in (-1, 1):
        eu = w / 2 + sgn * (w / 2 + 0.14)
        ez = z0 + h - 0.05
        a = dface.p(eu, ez, 0.2)
        b = dface.p(eu, ez, -depth)
        ridge_pt = dface.p(w / 2, peak, 0.2)
        up = (ridge_pt - a)
        ln = up.length
        up.normalize()
        if (b - a).cross(up).z < 0:
            a, b = b, a
        sl = A.Slope(a, b, up, ln)
        A.tiled_courses(R, sl, M["slate_tex"], course=0.24, step=0.025)
        B.beam(dface.p(eu, ez, 0.2), ridge_pt, 0.07, 0.13, wood, M["endgrain"], up=face.n)
    A.finial(R, dface.p(w / 2, peak, 0.14), M, 0.42)


# --- market -----------------------------------------------------------------

def stall(coll, M, name, base, front, rng, awning, goods, sack_mesh=None, barrel=None):
    B = C.Builder(rng.randrange(9999))
    base = Vector(base)
    n = Vector((front[0], front[1], 0)).normalized()
    u = UP.cross(n).normalized()
    w, d = rng.uniform(2.3, 2.8), 1.35

    def p(a, b, z):
        return base + u * a + n * b + UP * z

    for a in (-w / 2, w / 2):
        B.beam(p(a, d / 2, -0.1), p(a, d / 2, 2.06), 0.09, 0.09, M["oak_warm"], M["endgrain"], up=n)
        B.beam(p(a, -d / 2, -0.1), p(a, -d / 2, 2.52), 0.09, 0.09, M["oak_warm"], M["endgrain"], up=n)
        B.beam(p(a, -d / 2, 2.5), p(a, d / 2 + 0.3, 2.05), 0.06, 0.07, M["oak_warm"], M["endgrain"])
    B.beam(p(-w / 2 - 0.08, d / 2, 2.04), p(w / 2 + 0.08, d / 2, 2.04), 0.07, 0.07, M["oak_warm"], M["endgrain"])
    B.beam(p(-w / 2 - 0.08, -d / 2, 2.5), p(w / 2 + 0.08, -d / 2, 2.5), 0.07, 0.07, M["oak_warm"], M["endgrain"])
    # counter
    for k in range(4):
        b = -0.12 + k * 0.17
        B.beam(p(-w / 2, b, 0.92), p(w / 2, b, 0.92), 0.16, 0.05, M["deck"], M["endgrain"])
    for a in (-w / 2 + 0.2, w / 2 - 0.2):
        for b in (-0.1, 0.36):
            B.beam(p(a, b, 0.0), p(a, b, 0.9), 0.07, 0.07, M["oak_warm"], M["endgrain"], up=n)
    B.poly([p(-w / 2, 0.45, 0.35), p(w / 2, 0.45, 0.35), p(w / 2, 0.45, 0.9), p(-w / 2, 0.45, 0.9)], M["deck"])

    def blob(c, r, mat, squash=1.0, seg=9):
        prof = [(max(0.004, r * math.sin(math.pi * k / 6)), -r * squash * math.cos(math.pi * k / 6)) for k in range(7)]
        B.lathe(c, prof, mat, seg=seg)

    x = -w / 2 + 0.22
    kind = 0
    while x < w / 2 - 0.18:
        item = goods[kind % len(goods)]
        kind += 1
        if item == "bread":
            for k in range(5):
                blob(p(x + rng.uniform(-0.1, 0.1), rng.uniform(0.0, 0.3), 1.0 + 0.07 * (k > 2)), 0.115, M["bread"], 0.62)
        elif item in ("apple", "cabbage"):
            B.lathe(p(x, 0.14, 0.945), [(0.17, 0.0), (0.22, 0.14), (0.2, 0.13)], M["oak_warm"], seg=12)
            r = 0.055 if item == "apple" else 0.11
            for k in range(22 if item == "apple" else 7):
                a_, d_ = rng.uniform(0, 6.3), math.sqrt(rng.random()) * 0.15
                blob(p(x + d_ * math.cos(a_), 0.14 + d_ * math.sin(a_), 1.06 + rng.random() * 0.07), r, M[item], 0.9, 7)
        else:
            for k in range(3):
                c = p(x + rng.uniform(-0.1, 0.1), rng.uniform(-0.05, 0.3), 0.945)
                s = rng.uniform(0.8, 1.25)
                B.lathe(c, [(0.04 * s, 0), (0.1 * s, 0.05 * s), (0.11 * s, 0.13 * s), (0.055 * s, 0.22 * s),
                            (0.07 * s, 0.26 * s)], M["pottery"], seg=10)
        x += 0.46
    B.object(name, coll)
    if sack_mesh:
        for k in range(rng.randint(1, 3)):
            q = p(-w / 2 - 0.35 - 0.1 * k, 0.1 + 0.42 * k, 0.0)
            P.place(coll, sack_mesh, f"{name}_sack{k}", q, (0, 0, rng.uniform(0, 6)), rng.uniform(0.8, 0.95))
    if barrel:
        P.place(coll, barrel, f"{name}_barrel", p(w / 2 + 0.42, 0.2, 0.0), (0, 0, rng.uniform(0, 6)), 0.85)

    def canvas(uu, v):
        a = (uu - 0.5) * (w + 0.3)
        b = -d / 2 - 0.05 + v * (d + 0.42)
        z = 2.56 - 0.50 * v - 0.11 * math.sin(math.pi * v) * (0.6 + 0.4 * abs(math.sin(math.pi * uu * 2))) + 0.015 * math.sin(uu * 23)
        return p(a, b, z)

    cloth_panel(coll, f"{name}_awning", canvas, 36, 14, M[awning], L.GUST_DELAY["market"],
                free=lambda uu, v: (math.sin(math.pi * uu) * 0.35 + 0.65) * math.sin(math.pi * min(1.0, v * 0.97)),
                wave=lambda uu, v: uu * 8.0 + v * 4.0, lift=(0, 0, 0.42), ripple=(0, 0, 0.115), rate=9.0, uv=(w + 0.3, 1.8))

    def valance(uu, v):
        top = canvas(uu, 1.0)
        scallop = 0.10 * abs(math.sin(uu * (w + 0.3) / 0.32 * math.pi))
        return top + UP * (-v * (0.24 + scallop)) + n * (0.012 * math.sin(uu * 31) * v)

    cloth_panel(coll, f"{name}_valance", valance, 48, 6, M[awning], L.GUST_DELAY["market"],
                free=lambda uu, v: v ** 1.2, wave=lambda uu, v: uu * 14.0,
                lift=tuple(n * 0.34 + UP * 0.24), ripple=tuple(n * 0.15), rate=11.0, uv=(w + 0.3, 0.3))


# --- townsfolk ---------------------------------------------------------------

def person(coll, M, name, rng, tunic, hood, load=False):
    """Returns (root, legs, arms). About 1.7 m tall, built to be seen from thirty metres and more."""
    root = C.empty(name, (0, 0, 0), coll, 0.2)
    B = C.Builder(rng.randrange(9999))
    B.lathe((0, 0, 0), [(0.25, 0.58), (0.19, 0.86), (0.165, 1.02), (0.235, 1.34), (0.23, 1.43), (0.075, 1.51)], tunic, seg=12)
    B.lathe((0, 0, 1.0), [(0.185, 0.0), (0.185, 0.05)], M["boat_trim"], seg=12)
    B.lathe((0, 0.01, 1.50), [(0.05, 0.0), (0.098, 0.07), (0.105, 0.15), (0.075, 0.215), (0.003, 0.235)], M["pottery"], seg=10)
    B.lathe((0, -0.015, 1.44), [(0.2, 0.0), (0.11, 0.1), (0.118, 0.22), (0.085, 0.29), (0.003, 0.31)], hood, seg=10,
            angle=math.radians(290), start=math.radians(125))
    if load:
        P.sweep(B, [(-0.05, -0.2, 1.28), (0.14, -0.14, 1.5), (0.22, 0.05, 1.58)], 0.13, M["sack"], seg=8)
    body = B.object(name + "_body", coll)
    for v in body.data.vertices:
        if v.co.z < 1.46:
            v.co.y *= 0.68
    body.parent = root
    legs, arms = [], []
    for side in (-1, 1):
        L_ = C.Builder(rng.randrange(9999))
        L_.cylinder((0, 0, 0), (0, 0.01, -0.72), 0.085, M["boat_trim"], r1=0.05, seg=8)
        L_.box((0, 0.05, -0.75), (0.1, 0.23, 0.09), M["dark"])
        o = L_.object(f"{name}_leg{side}", coll)
        o.parent = root
        o.location = (side * 0.1, 0, 0.78)
        legs.append(o)
        R_ = C.Builder(rng.randrange(9999))
        R_.cylinder((0, 0, 0), (side * 0.06, 0.02, -0.55), 0.065, tunic, r1=0.04, seg=8)
        R_.lathe((side * 0.065, 0.02, -0.61), [(0.004, 0), (0.035, 0.03), (0.004, 0.08)], M["pottery"], seg=6)
        o = R_.object(f"{name}_arm{side}", coll)
        o.parent = root
        o.location = (side * 0.205, 0, 1.36)
        arms.append(o)
    return root, legs, arms


def walk(root, legs, arms, a, b, speed, phase, carrying=False):
    a, b = Vector(a), Vector(b)
    d = b - a
    heading = math.atan2(-d.x, d.y)
    stride = 1.3
    for f in range(1, L.FRAMES + 1, 2):
        t = (f - 1) / L.FPS
        dist = speed * t
        s = min(1.0, dist / d.length)
        cyc = phase + 2 * math.pi * dist / stride
        root.location = a.lerp(b, s) + Vector((0, 0, 0.03 * abs(math.sin(cyc))))
        root.rotation_euler = (math.radians(-3), 0, heading)
        root.keyframe_insert("location", frame=f)
        root.keyframe_insert("rotation_euler", frame=f)
        for i, leg in enumerate(legs):
            leg.rotation_euler = (0.46 * math.sin(cyc + i * math.pi), 0, 0)
            leg.keyframe_insert("rotation_euler", frame=f)
        for i, arm in enumerate(arms):
            arm.rotation_euler = ((-0.33 * math.sin(cyc + i * math.pi)) if not (carrying and i == 1) else 0.55, 0, 0)
            arm.keyframe_insert("rotation_euler", frame=f)


def stand(root, arms, pos, heading, phase):
    root.location = pos
    root.rotation_euler = (0, 0, heading)
    for f in range(1, L.FRAMES + 1, 6):
        t = (f - 1) / L.FPS
        root.rotation_euler = (0, 0.02 * math.sin(t * 1.1 + phase), heading + 0.12 * math.sin(t * 0.7 + phase))
        root.keyframe_insert("rotation_euler", frame=f)
        for i, arm in enumerate(arms):
            arm.rotation_euler = (0.25 + 0.35 * max(0.0, math.sin(t * 1.9 + phase + i * 2)) * (i == 0), 0, 0)
            arm.keyframe_insert("rotation_euler", frame=f)


def cloak(M, name, color):
    m = M.get(name)
    if m:
        return m
    import bf_materials as BM
    M[name] = BM.cloth(name, color, translucent=0.05, weave_tile=0.3, haze=dict())
    return M[name]


def townsfolk(coll, M, rng):
    tunics = [cloak(M, f"tunic_{i}", c) for i, c in enumerate(
        ((0.085, 0.052, 0.030), (0.048, 0.062, 0.040), (0.130, 0.045, 0.025), (0.17, 0.125, 0.065), (0.042, 0.040, 0.046),
         (0.22, 0.20, 0.165)))]
    hoods = tunics[::-1]
    sx0, sx1, sy0, sy1, sz = L.SQUARE
    k = 0

    def new(load=False, tunic=None, hood=None):
        nonlocal k
        k += 1
        return person(coll, M, f"folk_{k:02d}", rng, tunic or rng.choice(tunics), hood or rng.choice(hoods), load)

    for x, y, head in ((19.4, 27.9, 0.4), (20.2, 28.4, 2.6), (23.4, 29.7, 3.3), (24.1, 29.2, 0.8), (18.2, 31.2, -1.4),
                       (25.4, 26.3, 2.0)):
        r, _, arms = new()
        stand(r, arms, (x, y, sz), head, rng.uniform(0, 6))
    for s0, s1, speed in ((0.16, 0.5, 0.9), (0.62, 0.3, 0.8), (0.78, 0.97, 0.7), (0.9, 0.6, 0.75), (0.44, 0.68, 0.65)):
        r, legs, arms = new(load=rng.random() < 0.5)
        (pa, t), (pb, _) = L.street_point(s0), L.street_point(s1)
        off = Vector((-t[1], t[0], 0)) * rng.uniform(-0.9, 0.9)
        walk(r, legs, arms, Vector(pa) + off, Vector(pb) + off, speed, rng.uniform(0, 6))
    import bf_bridge as BR
    for s0, s1, w, speed, load in ((6.0, 19.0, 0.5, 1.0, True), (20.0, 8.0, -0.6, 0.85, False), (13.0, 23.0, -0.2, 0.8, True)):
        r, legs, arms = new(load=load)
        a, b = BR.p(s0, w, BR.deck(s0)), BR.p(s1, w, BR.deck(s1))
        walk(r, legs, arms, a, b, speed, rng.uniform(0, 6), carrying=load)
        # follow the hump of the deck
        for f in range(1, L.FRAMES + 1, 2):
            t = (f - 1) / L.FPS
            s = s0 + math.copysign(min(abs(s1 - s0), speed * t), s1 - s0)
            pos = BR.p(s, w, BR.deck(s))
            r.location = pos
            r.keyframe_insert("location", frame=f)
    # two guards in French blue at the gate
    gx, gy, gz = L.GATE_POS
    for dx in (-1.75, 1.9):
        r, _, arms = new(tunic=M["team_blue"], hood=M["lead"])
        stand(r, arms, (gx + dx, gy - 2.3 - 0.3 * dx, gz), math.pi + 0.3, dx)
        B = C.Builder(3)
        B.cylinder((0.3, 0.1, 0.0), (0.3, 0.1, 2.35), 0.022, M["oak_warm"], seg=6)
        B.cylinder((0.3, 0.1, 2.35), (0.3, 0.1, 2.62), 0.045, M["iron"], r1=0.002, seg=6)
        spear = B.object("guard_spear", coll)
        spear.parent = r


# --- walls and layout -----------------------------------------------------------

def curtain(coll, M, name, a, b, z0, z1, thick=1.2, rng=None, merlon=0.8):
    B = C.Builder(5)
    rng = rng or random.Random(5)
    a, b = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0))
    d = (b - a)
    ln = d.length
    d.normalize()
    n = Vector((d.y, -d.x, 0))
    for side, nn in ((1, n), (-1, -n)):
        face = A.Face((a if side > 0 else b) + nn * thick / 2, d * side, nn)
        B.poly([face.p(0, z0), face.p(ln, z0), face.p(ln, z1), face.p(0, z1)], M["limestone"])
        B.beam(face.p(0, z1 - 0.45, 0.07), face.p(ln, z1 - 0.45, 0.07), 0.16, 0.14, M["lime_block"])
    B.poly([a + n * thick / 2 + UP * z1, b + n * thick / 2 + UP * z1, b - n * thick / 2 + UP * z1,
            a - n * thick / 2 + UP * z1], M["limestone"])
    s = 0.3
    rot = Matrix((d, -n, UP)).transposed()
    while s < ln - 0.5:
        for side in (1, -1):
            c = a + d * (s + merlon / 2) + n * side * (thick / 2 - 0.16)
            B.box((c.x, c.y, z1 + 0.42), (merlon, 0.32, 0.84), M["limestone"], rot=rot, jitter=0.012)
            B.box((c.x, c.y, z1 + 0.89), (merlon + 0.1, 0.42, 0.11), M["lime_block"], rot=rot, jitter=0.008)
        s += merlon + 0.65
    B.object(name, coll)


def market_and_streets(coll, M, rng):
    sacks = bpy.data.meshes.get("sack_stand_1")
    barrel = bpy.data.meshes.get("barrel_1")
    sx0, sx1, sy0, sy1, sz = L.SQUARE
    stalls = [((20.6, 23.9), (-0.25, -0.97), "awning_ochre", ("bread", "apple")),
              ((18.9, 29.2), (-0.15, -1.0), "awning_red", ("bread", "pottery")),
              ((22.2, 26.4), (-0.45, -0.9), "awning_blue", ("apple", "cabbage")),
              ((24.0, 30.3), (-0.65, -0.76), "awning_ochre", ("cabbage", "apple", "bread")),
              ((19.4, 33.4), (0.25, -0.97), "awning_green", ("pottery", "bread")),
              ((26.6, 27.2), (-0.8, -0.6), "awning_red", ("pottery", "cabbage"))]
    for i, ((x, y), front, awning, goods) in enumerate(stalls):
        stall(coll, M, f"stall_{i}", (x, y, sz), front, rng, awning, goods, sacks, barrel if i % 2 == 0 else None)
    # stalls and shop awnings climbing the street
    for i, (s, side, awning) in enumerate(((0.36, 1, "awning_ochre"), (0.47, -1, "awning_red"), (0.57, 1, "awning_blue"),
                                           (0.68, -1, "awning_green"), (0.76, 1, "awning_red"), (0.88, -1, "awning_ochre"),
                                           (0.9, 1, "awning_green"))):
        p, t = L.street_point(s)
        nl = Vector((-t[1], t[0], 0))
        pos = Vector(p) + nl * side * (L.STREET_W / 2 - 0.55)
        face_dir = -nl * side * 0.9 + Vector((-t[0], -t[1], 0)) * 0.45
        stall(coll, M, f"street_stall_{i}", pos, (face_dir.x, face_dir.y), rng, awning,
              ("bread", "apple", "pottery", "cabbage")[i % 3:], None, None)

    # cobbled square and street
    B = C.Builder(6)
    B.grid(lambda u, v: Vector((sx0 + (sx1 - sx0) * u, sy0 + (sy1 - sy0) * v, sz + 0.02)), 12, 12, M["cobble"],
           uv_scale=(sx1 - sx0, sy1 - sy0))
    n = 80
    total = sum(math.dist(a[:2], b[:2]) for a, b in zip(L.STREET, L.STREET[1:]))
    rows = []
    for i in range(n + 1):
        p, t = L.street_point(i / n)
        nl = Vector((-t[1], t[0], 0))
        rows.append((Vector(p), nl, total * i / n))
    half = L.STREET_W / 2 + 0.5
    for (pa, na, ua), (pb, nb, ub) in zip(rows, rows[1:]):
        quad = [pa - na * half + UP * 0.05, pb - nb * half + UP * 0.05, pb + nb * half + UP * 0.05,
                pa + na * half + UP * 0.05]
        B.add(quad, [[0, 1, 2, 3]], [[(ua, 0), (ub, 0), (ub, half * 2), (ua, half * 2)]], M["cobble"])
        # low wall on the river side with a coping
        for z0, z1, w, mat in ((-3.0, 0.55, 0.36, M["rubble_town"]), (0.55, 0.66, 0.46, M["lime_block"])):
            a = pa - na * (half + 0.15)
            b = pb - nb * (half + 0.15)
            if ua > 4.0:
                B.beam(a + UP * (z0 + z1) / 2, b + UP * (z0 + z1) / 2, w, z1 - z0, mat, jitter=0.012)
    B.object("street_paving", coll)

    # strings of small flags across the street
    for k, s in enumerate((0.42, 0.72)):
        p, t = L.street_point(s)
        nl = Vector((-t[1], t[0], 0))
        a, b = Vector(p) + nl * 3.1 + UP * 4.6, Vector(p) - nl * 3.1 + UP * 4.3
        R = C.Builder(7)
        line = P.sag(a, b, 0.5, 30)
        P.sweep(R, line, 0.012, M["rope"], seg=5)
        R.object(f"flag_string_{k}", coll)
        F = C.Builder(8)
        params = []
        wind = Vector(L.WIND_DIR).normalized()
        for i in range(2, 28, 2):
            q0, q1 = line[i], line[i + 1]
            tip = (q0 + q1) / 2 - UP * 0.46
            F.poly([q0, tip, q1], M["team_blue" if (i // 2) % 2 else "team_gold"])
            params += [(0.0, i), (1.0, i), (0.0, i)]
        ob = F.object(f"flags_{k}", coll)
        cloth_attributes(ob.data, params, lambda u, v: u, lambda u, v: v * 0.7, tuple(wind * 0.28 + UP * 0.16),
                         tuple(wind * 0.1))
        add_flutter(ob, L.GUST_DELAY["market"], 10.0)


def houses(coll, M, rng):
    sz = L.SQUARE[4]
    k = 0

    def put(base, front, w, d, floors, **kw):
        nonlocal k
        house(coll, M, f"house_{k:02d}", base, front, w, d, floors, rng, **kw)
        k += 1

    # north-west side of the climbing street: fronts toward the street (and the camera)
    for s, w, d, floors, gf, shop, smoke in ((0.34, 4.3, 4.6, 3, True, True, True), (0.465, 4.9, 4.4, 3, False, True, False),
                                              (0.60, 4.2, 4.8, 2, True, True, True), (0.725, 4.6, 4.2, 3, True, False, False),
                                              (0.85, 4.4, 4.0, 2, False, True, True)):
        p, t = L.street_point(s)
        nl = Vector((-t[1], t[0], 0))
        c = Vector(p) + nl * (L.STREET_W / 2 + d / 2 + 0.75)
        put(c, (-nl.x, -nl.y), w, d, floors, gable_front=gf, shop=shop, smoke=smoke)
    # south-east side, set back and lower so the street stays open
    for s, w, d, floors, gf in ((0.42, 4.4, 4.2, 2, False), (0.56, 4.0, 4.4, 2, True), (0.70, 4.6, 4.0, 2, False),
                                (0.84, 3.9, 4.0, 2, True)):
        p, t = L.street_point(s)
        nl = Vector((-t[1], t[0], 0))
        c = Vector(p) - nl * (L.STREET_W / 2 + d / 2 + 1.45)
        put(c, (nl.x, nl.y), w, d, floors, gable_front=gf, foundation=5.0, smoke=(s == 0.56))
    # a few more roofs stepping up the slope behind the river wall
    for x, y, w, d, floors in ((16.8, 59.5, 4.0, 3.8, 2), (19.8, 66.5, 4.4, 3.8, 1), (22.5, 57.5, 3.8, 3.6, 2)):
        put((x, y, terrain_z(x, y)), (-0.8, -0.6), w, d, floors, gable_front=(floors == 2), foundation=4.0,
            smoke=(x == 19.8))
    # round the market square
    put((18.8, 37.2, sz), (0.2, -1.0), 4.4, 4.4, 3, gable_front=True, shop=True, plaster="plaster_ochre", foundation=4.5)
    put((35.6, 29.4, sz), (-1.0, -0.15), 5.4, 4.0, 1, gable_front=False, shop=True, plaster="plaster_lime", smoke=True)
    put((36.4, 22.4, sz), (-1.0, -0.05), 4.8, 3.8, 1, gable_front=False, plaster="plaster_rose")
    put((33.5, 17.0, sz), (-1.0, 0.05), 4.4, 4.0, 2, gable_front=True, plaster="plaster_sand", smoke=True)
    # the river front on the right bank
    for x, y, w, d, floors, gf in ((24.5, 12.0, 5.6, 3.8, 1, False), (31.0, -1.0, 4.6, 3.8, 1, False),
                                   (31.5, 12.5, 4.4, 4.0, 1, True),
                                   (39.0, 16.0, 5.0, 4.8, 3, True), (38.5, 29.0, 5.6, 4.6, 2, False),
                                   (45.0, 40.0, 5.0, 4.6, 3, True), (41.0, 49.0, 4.8, 4.4, 2, True),
                                   (22.4, 46.0, 4.6, 4.2, 2, True), (20.6, 55.0, 5.0, 4.2, 2, False),
                                   (45.5, 54.0, 4.8, 4.4, 2, False), (36.0, 39.5, 4.4, 4.2, 2, True)):
        h = terrain_z(x, y)
        put((x, y, h), (-1.0, rng.uniform(-0.2, 0.1)), w, d, floors, gable_front=gf, foundation=3.5,
            smoke=(y in (12.0, 55.0)))
    # the left bank behind the mill
    for x, y, w, d, floors, gf, smoke in ((-17.5, 13.0, 5.0, 4.6, 2, True, True), (-20.5, 24.0, 5.6, 4.6, 2, False, False),
                                          (-14.5, 33.5, 4.6, 4.4, 3, True, True), (-25.0, 38.0, 5.2, 4.8, 2, True, False),
                                          (-22.0, 4.0, 5.4, 4.8, 2, False, False), (-27.0, 16.0, 4.8, 4.6, 3, True, False),
                                          (-16.0, 48.0, 5.0, 4.4, 2, False, False), (-31.0, 29.0, 4.8, 4.4, 2, True, True)):
        put((x, y, terrain_z(x, y)), (1.0, rng.uniform(-0.45, 0.0)), w, d, floors, gable_front=gf, smoke=smoke,
            foundation=2.0)


def terrain_z(x, y):
    import bf_landscape
    return bf_landscape.height(x, y)


def riverside(coll, M, rng):
    """Low things on the right bank below the market: garden walls, a net rack, stacked goods."""
    B = C.Builder(9)
    for a, b in (((17.6, -14.0), (17.9, 1.0)), ((17.9, 3.5), (18.2, 16.0)), ((17.9, 1.0), (23.5, 1.4)),
                 ((18.2, 16.0), (22.0, 16.4)), ((24.0, 1.4), (28.0, 6.0))):
        za, zb = terrain_z(*a), terrain_z(*b)
        pa, pb = Vector((a[0], a[1], za)), Vector((b[0], b[1], zb))
        B.beam(pa + UP * 0.3, pb + UP * 0.3, 0.36, 0.72, M["rubble_town"], jitter=0.02)
        B.beam(pa + UP * 0.71, pb + UP * 0.71, 0.46, 0.11, M["lime_block"], jitter=0.014)
    for k in range(5):
        y = -9.0 + k * 1.5
        z = terrain_z(16.4, y)
        B.beam((16.4, y, z), (16.4, y, z + 1.5), 0.09, 0.09, M["oak_warm"], M["endgrain"])
    for dz in (1.0, 1.45):
        B.beam((16.4, -9.2, terrain_z(16.4, -9) + dz), (16.4, -2.8, terrain_z(16.4, -3) + dz), 0.06, 0.07, M["oak_warm"],
               M["endgrain"])
    for x, y in ((19.5, 5.5), (20.3, 6.0), (19.9, 9.4)):
        P.crate(B, M, (x, y, terrain_z(x, y) + 0.3), (0.7, 0.6, 0.55), rng.uniform(0, 1.5), rng)
    for k in range(40):
        x, y = rng.uniform(18.8, 21.6), rng.uniform(-12.0, -2.0)
        c = Vector((x, y, terrain_z(x, y) + 0.12))
        P.sweep(B, [c, c + Vector((0.02, 0.0, 0.1))], 0.16, M["cabbage"], seg=7)
    # kitchen garden, woodpile, a path down to the water stairs and a standing cart
    for row in range(6):
        y = 4.6 + row * 0.62
        for k in range(15):
            x = 22.6 + k * 0.36 + rng.uniform(-0.05, 0.05)
            c = Vector((x, y, terrain_z(x, y)))
            B.box(c + UP * 0.03, (0.36, 0.34, 0.08), M["dark"], jitter=0.03)
            P.sweep(B, [c + UP * 0.07, c + UP * 0.19], rng.uniform(0.05, 0.12), M["cabbage"], seg=6)
    for row in range(5):
        for k in range(14 - row):
            y = -4.0 + k * 0.2 + row * 0.1
            z = terrain_z(30.2, y) + 0.1 + row * 0.17
            B.cylinder((28.8, y, z), (29.5, y + rng.uniform(-0.02, 0.02), z), 0.095, M["bark"], seg=7,
                       endmat=M["endgrain"])
    for k in range(44):
        a = Vector((18.2 + k * 0.28, 18.6 - 0.55 * math.sin(k * 0.17) - k * 0.33, 0))
        a.z = terrain_z(a.x, a.y) + 0.03
        B.box(a, (0.7, 0.55, 0.07), M["rubble_town"], rot=Matrix.Rotation(rng.uniform(-0.4, 0.4), 3, "Z"), jitter=0.07)
    cz = terrain_z(25.0, 0.0)
    for sx in (-1, 1):
        P.cart_wheel(B, M, (25.0 + sx * 0.7, 0.0, cz + 0.55), 0.0, 0.5, rng)
    B.box((25.0, 0.15, cz + 0.72), (1.15, 2.0, 0.08), M["deck"], jitter=0.008, endmat=M["endgrain"])
    for sx in (-1, 1):
        B.beam((25.0 + sx * 0.56, -0.8, cz + 0.98), (25.0 + sx * 0.56, 1.1, cz + 0.98), 0.07, 0.3, M["oak_warm"], M["endgrain"])
        B.beam((25.0 + sx * 0.4, 1.1, cz + 0.72), (25.0 + sx * 0.3, 2.5, cz + 0.35), 0.07, 0.08, M["oak_warm"], M["endgrain"])
    B.object("riverside_yards", coll)
    barrel = bpy.data.meshes.get("barrel_2")
    if barrel:
        for i, (x, y) in enumerate(((18.9, 12.8), (19.7, 13.2), (19.2, 13.8), (21.0, 4.2))):
            P.place(coll, barrel, f"yard_barrel_{i}", (x, y, terrain_z(x, y)), (0, 0, i * 1.3), 0.95)


def walls(coll, M, rng):
    import bf_castle
    # the river wall on the right bank above the bridge, and its tower
    pts = [(L.right_edge(y) + 0.9, y) for y in (35.5, 43.0, 50.0, 57.0, 64.0)]
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        curtain(coll, M, f"river_wall_{i}", a, b, -1.7, 5.7, 1.3, rng)
    bf_castle.round_tower(coll, M, "river_tower", (pts[0][0] + 0.2, 36.6), -1.7, 8.2, 2.1, rng, roof=4.8, pennant=True)
    bf_castle.round_tower(coll, M, "bend_tower", pts[-1], -1.7, 7.4, 1.9, rng, roof=4.0)
    # and the left bank: wall, gate-tower at the bridge foot
    pts = [(-6.4, 35.5), (-6.4, 43.0), (-6.6, 50.0), (-7.6, 58.0), (-10.5, 70.0)]
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        curtain(coll, M, f"left_wall_{i}", a, b, -1.7, 4.6, 1.2, rng)
    bf_castle.round_tower(coll, M, "bridge_tower", (-7.6, 35.2), -1.7, 8.6, 2.2, rng, roof=5.0, pennant=True)
    bf_castle.round_tower(coll, M, "far_left_tower", pts[-1], -1.7, 7.0, 1.9, rng, roof=3.8)


def build(M, parent):
    rng = random.Random(2468)
    CHIMNEYS.clear()
    coll = C.collection("Town", parent)
    houses(C.collection("Houses", coll), M, rng)
    market_and_streets(C.collection("Market", coll), M, rng)
    walls(C.collection("Town walls", coll), M, rng)
    riverside(C.collection("Riverside", coll), M, rng)
    townsfolk(C.collection("Townsfolk", coll), M, rng)
    return list(CHIMNEYS)
