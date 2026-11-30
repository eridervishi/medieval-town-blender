"""Limestone gatehouse, round towers, curtain walls and the bell tower."""
import math
import random

import bpy
from mathutils import Matrix, Vector

import bf_arch as A
import bf_common as C
import bf_layout as L
import bf_props as P
import bf_town as T

UP = Vector((0, 0, 1))


def round_tower(coll, M, name, xy, z0, z1, radius, rng, roof=4.4, pennant=False, banner=False, slits=True):
    x, y = xy
    B, R = C.Builder(rng.randrange(9999)), C.Builder(rng.randrange(9999))
    seg = 40
    batter = radius * 1.14
    B.lathe((x, y, 0), [(batter, z0), (radius * 1.03, z0 + (z1 - z0) * 0.3), (radius, z1)], M["limestone"], seg=seg)
    for z in (z0 + (z1 - z0) * 0.42, z0 + (z1 - z0) * 0.7):
        B.lathe((x, y, 0), [(radius * 1.0, z), (radius * 1.06, z + 0.05), (radius * 1.06, z + 0.17),
                            (radius * 0.98, z + 0.2)], M["lime_block"], seg=seg, smooth=False)
    # machicolation: stepped corbels carrying a projecting parapet
    n = int(radius * 9)
    for k in range(n):
        a = 2 * math.pi * k / n
        rad = Vector((math.cos(a), math.sin(a), 0))
        tang = Vector((-math.sin(a), math.cos(a), 0))
        rot = Matrix((tang, rad, UP)).transposed()
        if rot.determinant() < 0:
            rot = Matrix((-tang, rad, UP)).transposed()
        for step, (dz, out) in enumerate(((-0.62, 0.07), (-0.4, 0.17), (-0.18, 0.28))):
            c = Vector((x, y, z1 + dz)) + rad * (radius + out / 2 - 0.03)
            B.box(c, (0.24, out + 0.08, 0.22), M["lime_block"], rot=rot, jitter=0.008)
    outer = radius + 0.3
    B.lathe((x, y, 0), [(radius, z1 - 0.1), (outer, z1 - 0.06), (outer, z1 + 0.55), (outer - 0.3, z1 + 0.55),
                        (outer - 0.3, z1)], M["limestone"], seg=seg, smooth=False)
    m = max(8, int(radius * 5.2))
    for k in range(m):
        a0 = 2 * math.pi * (k + 0.2) / m
        span = 2 * math.pi * 0.55 / m
        B.lathe((x, y, 0), [(outer, z1 + 0.55), (outer, z1 + 1.1), (outer + 0.04, z1 + 1.12), (outer + 0.04, z1 + 1.2),
                            (outer - 0.32, z1 + 1.2), (outer - 0.3, z1 + 0.55)], M["limestone"], seg=4, smooth=False,
                angle=span, start=a0)
    # drum and cone
    drum = radius * 0.93
    B.lathe((x, y, 0), [(drum, z1), (drum, z1 + 1.55)], M["limestone"], seg=seg)
    A.cone_roof(R, (x, y, z1 + 1.5), drum + 0.3, roof, M["slate_town"], rng)
    A.finial(R, (x, y, z1 + 1.45 + roof), M, 1.0, M["gilt"])
    # openings: arrow slits down the shaft, small windows under the eaves
    if slits:
        cam_a = math.atan2(-31 - y, 9 - x)
        for k, (da, z) in enumerate(((-0.45, 0.35), (0.35, 0.55), (-0.1, 0.8))):
            a = cam_a + da
            zz = z0 + (z1 - z0) * z
            if zz < 1.0:
                continue
            rr = radius * (1.03 if z < 0.3 else 1.0)
            c = Vector((x + math.cos(a) * rr, y + math.sin(a) * rr, zz))
            rad = Vector((math.cos(a), math.sin(a), 0))
            tang = Vector((-math.sin(a), math.cos(a), 0))
            face = A.Face(c - tang * 0.07 + rad * 0.015, tang, rad)
            if face.u.cross(UP).dot(rad) < 0:
                face = A.Face(c + tang * 0.07 + rad * 0.015, -tang, rad)
            A.panel(B, face, 0, 0.14, 0, 0.9, M["dark"], 0.012)
            for u in (-0.09, 0.23):
                B.beam(face.p(u, -0.05, 0.0), face.p(u, 0.97, 0.0), 0.1, 0.1, M["lime_block"], up=face.n)
            B.beam(face.p(-0.14, 1.0, 0.0), face.p(0.28, 1.0, 0.0), 0.12, 0.12, M["lime_block"], up=face.n)
        for da in (-0.55, 0.15, 0.8):
            a = cam_a + da
            rad = Vector((math.cos(a), math.sin(a), 0))
            tang = Vector((-math.sin(a), math.cos(a), 0))
            face = A.Face(Vector((x, y, z1 + 0.55)) + rad * (drum + 0.02) - tang * 0.2, tang, rad)
            if face.u.cross(UP).dot(rad) < 0:
                face = A.Face(Vector((x, y, z1 + 0.55)) + rad * (drum + 0.02) + tang * 0.2, -tang, rad)
            A.panel(B, face, 0, 0.4, 0, 0.7, M["glass_warm"] if rng.random() < 0.4 else M["glass"], 0.014)
            B.beam(face.p(0.2, 0, 0.03), face.p(0.2, 0.7, 0.03), 0.04, 0.04, M["timber_town"], up=face.n)
    B.object(name + "_stone", coll)
    R.object(name + "_roof", coll)
    if pennant:
        T.pennant(coll, M, name + "_pennant", (x, y, z1 + 2.3 + roof), length=3.2, width=0.8, pole=1.9,
                  delay=L.GUST_DELAY["pennant"] + rng.uniform(0, 0.35))


def arched_wall(B, face, width, z0, z1, door_a, door_b, spring, mat, segments=18):
    """A wall face with a round-headed opening."""
    mid, r = (door_a + door_b) / 2, (door_b - door_a) / 2
    for a, b in ((0.0, door_a), (door_b, width)):
        B.poly([face.p(a, z0), face.p(b, z0), face.p(b, z1), face.p(a, z1)], mat)
    for i in range(segments):
        u0 = door_a + (door_b - door_a) * i / segments
        u1 = door_a + (door_b - door_a) * (i + 1) / segments
        h0 = spring + math.sqrt(max(0.0, r * r - (u0 - mid) ** 2))
        h1 = spring + math.sqrt(max(0.0, r * r - (u1 - mid) ** 2))
        B.poly([face.p(u0, h0), face.p(u1, h1), face.p(u1, z1), face.p(u0, z1)], mat)


def gatehouse(coll, M, rng):
    gx, gy, gz = L.GATE_POS
    street_end, tangent = L.street_point(1.0)
    n = Vector((-tangent[0], -tangent[1], 0)).normalized()
    u = UP.cross(n).normalized()
    centre = Vector((gx, gy, 0))
    width, depth, height = 4.6, 2.8, 8.6
    B, R = C.Builder(61), C.Builder(62)
    front = A.Face(centre + n * depth / 2 - u * width / 2, u, n)
    back = A.Face(centre - n * depth / 2 + u * width / 2, -u, -n)
    door_a, door_b, spring = 1.0, 3.6, gz + 2.6
    for face in (front, back):
        arched_wall(B, face, width, gz - 3.0, gz + height, door_a, door_b, spring, M["limestone"])
    # passage: jambs, vault and dim floor
    r = (door_b - door_a) / 2
    for uu, s in ((door_a, 1), (door_b, -1)):
        q = [front.p(uu, gz), front.p(uu, spring), front.p(uu, spring, -depth), front.p(uu, gz, -depth)]
        B.poly(q if s > 0 else q[::-1], M["rubble_town"])
    for i in range(14):
        t0, t1 = math.pi * i / 14, math.pi * (i + 1) / 14
        a = (door_a + r - r * math.cos(t0), spring + r * math.sin(t0))
        b = (door_a + r - r * math.cos(t1), spring + r * math.sin(t1))
        B.poly([front.p(a[0], a[1]), front.p(b[0], b[1]), front.p(b[0], b[1], -depth), front.p(a[0], a[1], -depth)],
               M["rubble_town"])
    # voussoirs round the arch
    for i in range(15):
        t0, t1 = math.pi * (i + 0.03) / 15, math.pi * (i + 0.97) / 15
        pts = []
        for t, grow in ((t0, 0), (t1, 0), (t1, 0.42), (t0, 0.42)):
            pts.append((door_a + r - (r + grow) * math.cos(t), spring + (r + grow) * math.sin(t)))
        fr = [front.p(a, z, 0.1) for a, z in pts]
        bk = [front.p(a, z, -0.05) for a, z in pts]
        B.poly(fr, M["lime_block"])
        for k in range(4):
            m = (k + 1) % 4
            B.poly([fr[m], fr[k], bk[k], bk[m]], M["lime_block"])
    for uu in (door_a - 0.22, door_b + 0.22):
        z = gz
        k = 0
        while z < spring - 0.05:
            h = min(0.42, spring - z)
            w = 0.46 if k % 2 == 0 else 0.34
            B.beam(front.p(uu, z + 0.01, 0.07), front.p(uu, z + h - 0.01, 0.07), w, 0.14, M["lime_block"], up=n)
            z += h
            k += 1
    # raised portcullis and the doors folded back inside
    k = door_a + 0.14
    while k < door_b - 0.08:
        top = spring + math.sqrt(max(0.0, r * r - (k - door_a - r) ** 2))
        B.beam(front.p(k, gz + 2.55, -0.45), front.p(k, top, -0.45), 0.075, 0.075, M["iron"], up=n)
        B.cylinder(front.p(k, gz + 2.55, -0.45), front.p(k, gz + 2.35, -0.45), 0.045, M["iron"], r1=0.003, seg=6)
        k += 0.32
    for z in (gz + 2.8, gz + 3.15, gz + 3.5):
        B.beam(front.p(door_a, z, -0.45), front.p(door_b, z, -0.45), 0.07, 0.07, M["iron"], up=n)
    for hu, ang, hinge in ((door_a, -1.35, "left"), (door_b, -1.35, "right")):
        face = A.Face(front.p(0, 0, -0.9), u, n)
        a, b = (door_a + 0.02, door_a + r) if hinge == "left" else (door_a + r, door_b - 0.02)
        A.plank_door(B, face, a, b, gz + 0.05, spring + r * 0.5, M, rng, open_angle=ang, hinge=hinge, mat=M["door"])
    A.panel(B, back, width - door_b, width - door_a, gz, gz + 1.9, M["glass_warm"], -0.3)
    # sides, top, string courses
    for face, w in ((A.Face(front.p(width, 0), -n, u), depth), (A.Face(back.p(width, 0), n, -u), depth)):
        B.poly([face.p(0, gz - 3.0), face.p(w, gz - 3.0), face.p(w, gz + height), face.p(0, gz + height)],
               M["limestone"])
    for z in (gz + 4.55, gz + height - 0.1):
        for face in (front, back):
            B.beam(face.p(0, z, 0.09), face.p(width, z, 0.09), 0.2, 0.18, M["lime_block"], up=face.n)
    k = 0.25
    while k < width:
        for dz, out in ((-0.5, 0.1), (-0.3, 0.22), (-0.1, 0.34)):
            B.beam(front.p(k, gz + height + dz, 0.0), front.p(k, gz + height + dz, out), 0.24, 0.2, M["lime_block"])
        k += 0.5
    B.beam(front.p(-0.05, gz + height + 0.3, 0.32), front.p(width + 0.05, gz + height + 0.3, 0.32), 0.28, 0.62,
           M["limestone"], up=UP)
    k = 0.25
    while k < width - 0.2:
        c = front.p(k + 0.2, gz + height + 0.88, 0.32)
        rot = Matrix((u, n, UP)).transposed()
        B.box(c, (0.48, 0.3, 0.56), M["limestone"], rot=rot, jitter=0.01)
        B.box(c + UP * 0.33, (0.56, 0.38, 0.1), M["lime_block"], rot=rot, jitter=0.008)
        k += 0.88
    # windows
    for a in (1.15, 2.95):
        A.panel(B, front, a, a + 0.5, gz + 5.6, gz + 6.7, M["glass_warm"] if a > 2 else M["glass"], 0.015)
        for uu in (a - 0.06, a + 0.25, a + 0.56):
            B.beam(front.p(uu, gz + 5.55, 0.05), front.p(uu, gz + 6.75, 0.05), 0.09 if uu != a + 0.25 else 0.06, 0.1,
                   M["lime_block"], up=n)
        for z in (gz + 5.52, gz + 6.78):
            B.beam(front.p(a - 0.12, z, 0.08), front.p(a + 0.62, z, 0.08), 0.12, 0.14, M["lime_block"], up=n)
    # steep roof with a pointed stone gable (pignon)
    ridge_z = gz + height + 4.3
    eave_z = gz + height + 0.5
    half = width / 2 - 0.35
    ln = math.hypot(half, ridge_z - eave_z)
    for sgn in (1, -1):
        a = centre + u * sgn * half - n * (depth / 2) + UP * eave_z
        b = centre + u * sgn * half + n * (depth / 2 - 0.1) + UP * eave_z
        up = (centre + UP * ridge_z - (centre + u * sgn * half + UP * eave_z)).normalized()
        if (b - a).cross(up).z < 0:
            a, b = b, a
        sl = A.Slope(a, b, up, ln)
        A.tiled_courses(R, sl, M["slate_tex"], course=0.3, step=0.03)
    for sgn, f_ in ((1, front), (-1, back)):
        c0 = centre + n * sgn * (depth / 2 - 0.08)
        face = A.Face(c0 - u * sgn * half, u * sgn, n * sgn)
        B.poly([face.p(0, eave_z), face.p(2 * half, eave_z), face.p(half, ridge_z)], M["limestone"])
        for x0, x1 in ((0, half), (2 * half, half)):
            B.beam(face.p(x0, eave_z, 0.06), face.p(x1, ridge_z + 0.05, 0.06), 0.2, 0.22, M["lime_block"], up=face.n)
        A.finial(R, face.p(half, ridge_z, 0.0), M, 1.1, M["gilt"])
    R.cylinder(centre - n * depth / 2 + UP * (ridge_z + 0.03), centre + n * depth / 2 + UP * (ridge_z + 0.03), 0.09,
               M["lead"], seg=8)
    B.object("gatehouse_stone", coll)
    R.object("gatehouse_roof", coll)

    # towers either side
    for sgn in (-1, 1):
        c = centre + u * sgn * (width / 2 + 1.7) + n * 0.45
        round_tower(coll, M, f"gate_tower_{'l' if sgn < 0 else 'r'}", (c.x, c.y), gz - 3.5, gz + 10.2, 2.05, rng,
                    roof=5.2, pennant=True)
    # the great banner above the arch: French blue with the lily
    top = gz + 8.0
    rod = C.Builder(63)
    rod.cylinder(front.p(width / 2 - 0.95, top, 0.5), front.p(width / 2 + 0.95, top, 0.5), 0.045, M["oak_warm"], seg=8)
    for s in (-0.95, 0.95):
        rod.cylinder(front.p(width / 2 + s, top, 0.0), front.p(width / 2 + s, top, 0.52), 0.03, M["iron"], seg=6)
    rod.object("gate_banner_rod", coll)

    def banner(a, v):
        z = top - 0.04 - v * 3.2 + (v ** 8) * 0.55 * (1 - abs(a - 0.5) * 2)
        return front.p(width / 2 + (a - 0.5) * 1.7, z, 0.5 + 0.03 * math.sin(a * 10) * v)

    sway = dict(free=lambda a, v: v ** 1.4, wave=lambda a, v: v * 5.5 + a * 2.0,
                lift=tuple(n * 0.22 + Vector((0.18, 0.1, 0.05))), ripple=tuple(n * 0.10), rate=7.0)
    T.cloth_panel(coll, "gate_banner", banner, 16, 30, M["team_blue"], L.GUST_DELAY["pennant"], uv=(1.7, 3.2), **sway)
    for dv, du, size in ((0.34, 0.0, 0.8), (0.68, -0.22, 0.42), (0.68, 0.22, 0.42)):
        T.fleur(coll, M, f"gate_lily_{int(dv * 100)}_{int(du * 100) + 50}",
                lambda a, b, dv=dv, du=du: banner(0.5 + du + a / 1.7, dv + b / 3.2) + n * 0.014, size,
                delay=L.GUST_DELAY["pennant"], base_v=dv, mat=M["team_gold"], **sway)


def bell_tower(coll, M, rng):
    cx, cy = L.KEEP_CENTRE
    z0 = L.PLATEAU_Z - 3.5
    base = L.PLATEAU_Z
    side = 4.6
    shaft_top = base + 13.2
    belfry_top = shaft_top + 3.7
    yaw = math.radians(-24)
    B, R = C.Builder(64), C.Builder(65)
    rot = Matrix.Rotation(yaw, 3, "Z")
    c = Vector((cx, cy, 0))
    normals = [rot @ Vector(v) for v in ((0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0))]
    for n in normals:
        u = UP.cross(n).normalized()
        face = A.Face(c + n * side / 2 - u * side / 2, u, n)
        B.poly([face.p(0, z0), face.p(side, z0), face.p(side, shaft_top), face.p(0, shaft_top)], M["limestone"])
        for z in (base + 4.2, base + 8.6, shaft_top - 0.05):
            B.beam(face.p(-0.08, z, 0.06), face.p(side + 0.08, z, 0.06), 0.18, 0.2, M["lime_block"], up=n)
        for z, w in ((base + 5.6, 0.3), (base + 9.9, 0.62)):
            A.panel(B, face, side / 2 - w / 2, side / 2 + w / 2, z, z + 1.5, M["dark"], 0.015)
            for uu in (side / 2 - w / 2 - 0.07, side / 2 + w / 2 + 0.07):
                B.beam(face.p(uu, z - 0.05, 0.05), face.p(uu, z + 1.55, 0.05), 0.13, 0.12, M["lime_block"], up=n)
            B.beam(face.p(side / 2 - w / 2 - 0.2, z + 1.62, 0.07), face.p(side / 2 + w / 2 + 0.2, z + 1.62, 0.07), 0.16,
                   0.15, M["lime_block"], up=n)
        # belfry: two tall open arches with louvres
        piers = [(0, 0.55), (side / 2 - 0.22, side / 2 + 0.22), (side - 0.55, side)]
        for a, b in piers:
            B.poly([face.p(a, shaft_top), face.p(b, shaft_top), face.p(b, belfry_top), face.p(a, belfry_top)],
                   M["limestone"])
        for a, b in ((0.55, side / 2 - 0.22), (side / 2 + 0.22, side - 0.55)):
            r = (b - a) / 2
            spring = belfry_top - r - 0.45
            sub = A.Face(face.p(a, 0), u, n)
            arched_top = 14
            for i in range(arched_top):
                u0, u1 = (b - a) * i / arched_top, (b - a) * (i + 1) / arched_top
                h0 = spring + math.sqrt(max(0.0, r * r - (u0 - r) ** 2))
                h1 = spring + math.sqrt(max(0.0, r * r - (u1 - r) ** 2))
                B.poly([sub.p(u0, h0), sub.p(u1, h1), sub.p(u1, belfry_top), sub.p(u0, belfry_top)], M["limestone"])
                B.beam(sub.p(u0, h0 + 0.06, 0.05), sub.p(u1, h1 + 0.06, 0.05), 0.16, 0.1, M["lime_block"], up=n)
            for z in (shaft_top + 0.3, shaft_top + 0.62):
                B.beam(face.p(a, z, -0.14), face.p(b, z, -0.14), 0.07, 0.3, M["timber_town"], M["endgrain"], up=n)
        for a in (0.0, side):
            B.beam(face.p(a, z0, 0.0), face.p(a, belfry_top, 0.0), 0.42, 0.42, M["lime_block"], up=n)
        B.beam(face.p(-0.2, belfry_top + 0.1, 0.12), face.p(side + 0.2, belfry_top + 0.1, 0.12), 0.32, 0.34,
               M["lime_block"], up=n)
        k = 0.15
        while k < side - 0.2:
            B.box(face.p(k + 0.17, belfry_top + 0.58, 0.14), (0.34, 0.26, 0.66), M["limestone"],
                  rot=Matrix((u, n, UP)).transposed(), jitter=0.01)
            k += 0.74
    # timber floor and bell frame
    for k in range(8):
        a = rot @ Vector((-side / 2 + 0.3 + k * 0.57, -side / 2 + 0.15, 0))
        b = rot @ Vector((-side / 2 + 0.3 + k * 0.57, side / 2 - 0.15, 0))
        B.beam(c + a + UP * shaft_top, c + b + UP * shaft_top, 0.5, 0.1, M["timber_town"])
    ax = rot @ Vector((1.9, 0, 0))
    B.beam(c - ax + UP * (shaft_top + 2.85), c + ax + UP * (shaft_top + 2.85), 0.2, 0.22, M["timber_town"], M["endgrain"])
    # spire: octagonal, steep, with little gabled lights
    spire_z = belfry_top + 0.25
    spire_h = 9.4
    n_course = 30
    for k in range(n_course):
        t0, t1 = k / n_course, (k + 1) / n_course
        r0 = 2.85 * (1 - t0) * (1 + 0.12 * max(0, 1 - t0 * 5)) + 0.03
        r1 = 2.85 * (1 - t1) * (1 + 0.12 * max(0, 1 - t1 * 5)) + 0.03
        R.tone = rng.random()
        R.lathe((cx, cy, spire_z), [(r0 + 0.04, t0 * spire_h), (r1, t1 * spire_h)], M["slate_town"], seg=8, smooth=False,
                start=yaw + math.pi / 8)
        R.lathe((cx, cy, spire_z), [(r0 - 0.02, t0 * spire_h), (r0 + 0.04, t0 * spire_h)], M["slate_town"], seg=8,
                smooth=False, start=yaw + math.pi / 8)
    R.tone = 0.5
    for k in range(8):
        a = yaw + math.pi / 8 + 2 * math.pi * k / 8
        R.cylinder((cx + 2.9 * math.cos(a), cy + 2.9 * math.sin(a), spire_z + 0.05), (cx, cy, spire_z + spire_h), 0.05,
                   M["lead"], r1=0.03, seg=6)
    for n in normals:
        c0 = c + n * 2.1 + UP * (spire_z + 1.6)
        u = UP.cross(n).normalized()
        face = A.Face(c0 - u * 0.35, u, n)
        R.poly([face.p(0, 0), face.p(0.7, 0), face.p(0.7, 0.7), face.p(0.35, 1.25), face.p(0, 0.7)], M["limestone"])
        A.panel(R, face, 0.18, 0.52, 0.12, 0.75, M["dark"], 0.012)
        for sgn, x0 in ((1, 0.0), (-1, 0.7)):
            quad = [face.p(x0 - sgn * 0.08, 0.66, 0.08), face.p(0.35, 1.32, 0.08), face.p(0.35, 1.32, -0.95),
                    face.p(x0 - sgn * 0.08, 0.66, -0.5)]
            R.poly(quad if sgn < 0 else quad[::-1], M["slate_tex"])
    A.finial(R, (cx, cy, spire_z + spire_h - 0.1), M, 1.5, M["gilt"])
    cock = Vector((cx, cy, spire_z + spire_h + 1.5))
    R.poly([cock + Vector((-0.3, 0, 0.02)), cock + Vector((0.05, 0, 0.05)), cock + Vector((0.28, 0, 0.3)),
            cock + Vector((0.14, 0, 0.42)), cock + Vector((0.0, 0, 0.22)), cock + Vector((-0.22, 0, 0.3))], M["gilt"])
    B.object("bell_tower_stone", coll)
    R.object("bell_tower_spire", coll)

    # the bell, swinging slowly on its headstock (about the axis `ax`)
    bell = C.Builder(66)
    bell.lathe((0, 0, 0), [(0.03, 0.0), (0.3, -0.12), (0.38, -0.42), (0.45, -0.9), (0.66, -1.22), (0.7, -1.3),
                           (0.62, -1.3), (0.4, -0.95), (0.3, -0.2)], M["bronze"], seg=24)
    bell.cylinder((0, 0, -0.2), (0.0, 0, -1.34), 0.05, M["iron"], seg=8)
    bell.box((0, 0, 0.12), (1.2, 0.24, 0.26), M["timber_town"], jitter=0.01)
    ob = bell.object("bell", coll)
    ob.location = (cx, cy, shaft_top + 2.62)
    for f in range(1, L.FRAMES + 1, 2):
        t = (f - 1) / L.FPS
        swing = math.radians(26) * math.sin(math.pi * t / 1.45) * L.smooth(0.0, 2.0, t)
        m = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(swing, 3, "X")
        ob.rotation_euler = m.to_euler()
        ob.keyframe_insert("rotation_euler", frame=f)
    T.pennant(coll, M, "bell_tower_pennant", (cx + 1.7, cy - 1.9, belfry_top + 0.6), length=3.0, width=0.75, pole=3.0,
              delay=L.GUST_DELAY["pennant"] + 0.2)


def hall(coll, M, name, centre, yaw, length, width, wall, rng, base):
    """A tall-roofed lodging inside the walls: only its roof and gables show."""
    B, R = C.Builder(rng.randrange(999)), C.Builder(rng.randrange(999))
    rot = Matrix.Rotation(yaw, 3, "Z")
    c = Vector((centre[0], centre[1], 0))
    along, across = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0))
    top = base + wall
    ridge = top + width / 2 * math.tan(math.radians(56))
    for sgn in (1, -1):
        n = across * sgn
        u = UP.cross(n).normalized()
        face = A.Face(c + n * width / 2 - u * length / 2, u, n)
        B.poly([face.p(0, base - 3), face.p(length, base - 3), face.p(length, top), face.p(0, top)], M["limestone"])
        x = 0.9
        while x < length - 1.0:
            A.panel(B, face, x, x + 0.55, top - 1.9, top - 0.6, M["glass_warm"] if rng.random() < 0.3 else M["glass"], 0.02)
            B.beam(face.p(x - 0.08, top - 0.52, 0.07), face.p(x + 0.63, top - 0.52, 0.07), 0.12, 0.12, M["lime_block"],
                   up=n)
            x += 1.7
        a = c + n * (width / 2 + 0.2) - along * (length / 2) + UP * (top - 0.15)
        b = c + n * (width / 2 + 0.2) + along * (length / 2) + UP * (top - 0.15)
        up = (c + UP * ridge - (c + n * (width / 2 + 0.2) + UP * (top - 0.15))).normalized()
        ln = (c + UP * ridge - (c + n * (width / 2 + 0.2) + UP * (top - 0.15))).length
        if (b - a).cross(up).z < 0:
            a, b = b, a
        A.tiled_courses(R, A.Slope(a, b, up, ln), M["slate_tex"], course=0.34, step=0.035)
    for sgn in (1, -1):
        n = along * sgn
        u = UP.cross(n).normalized()
        face = A.Face(c + n * length / 2 - u * width / 2, u, n)
        B.poly([face.p(0, base - 3), face.p(width, base - 3), face.p(width, top), face.p(width / 2, ridge + 0.2),
                face.p(0, top)], M["limestone"])
        for x0 in (0.0, width):
            B.beam(face.p(x0, top, 0.05), face.p(width / 2, ridge + 0.22, 0.05), 0.2, 0.2, M["lime_block"], up=n)
        A.finial(R, face.p(width / 2, ridge + 0.2, -0.05), M, 0.9, M["gilt"])
        B.box(face.p(width * 0.2, ridge - 1.6, -0.5), (0.6, 0.6, 2.4), M["lime_block"], jitter=0.01)
    R.cylinder(c - along * length / 2 + UP * (ridge + 0.03), c + along * length / 2 + UP * (ridge + 0.03), 0.09, M["lead"],
               seg=8)
    B.object(name + "_walls", coll)
    R.object(name + "_roof", coll)


def build(M, parent):
    rng = random.Random(1357)
    coll = C.collection("Castle", parent)
    gz = L.PLATEAU_Z
    gatehouse(coll, M, rng)
    left, right = (21.8, 66.0), (48.5, 58.0)
    back_l, back_r = (27.0, 80.0), (53.0, 72.0)
    round_tower(coll, M, "corner_tower_l", left, 2.0, gz + 8.2, 2.35, rng, roof=4.8, pennant=True)
    round_tower(coll, M, "corner_tower_r", right, 4.0, gz + 7.4, 2.25, rng, roof=4.4, pennant=True)
    round_tower(coll, M, "rear_tower_l", back_l, 4.0, gz + 8.8, 2.0, rng, roof=4.6, slits=False)
    round_tower(coll, M, "rear_tower_r", back_r, 4.0, gz + 8.0, 2.0, rng, roof=4.4, slits=False)
    gx, gy = L.GATE_POS[0], L.GATE_POS[1]
    for i, (a, b) in enumerate(((left, (gx - 5.2, gy + 1.6)), ((gx + 5.4, gy - 1.2), right), (back_l, left),
                                (right, back_r), (back_r, back_l))):
        T.curtain(coll, M, f"castle_curtain_{i}", a, b, 3.0, gz + 4.9, 1.4, rng, merlon=0.75)
    bell_tower(coll, M, rng)
    hall(coll, M, "great_hall", (30.0, 69.5), math.radians(18), 9.0, 5.0, 6.8, rng, gz)
    hall(coll, M, "lodgings", (48.0, 65.5), math.radians(-52), 7.0, 4.4, 6.0, rng, gz)
    return [(30.0 - 2.0, 69.5, gz + 11.2)]
