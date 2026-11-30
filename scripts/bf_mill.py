"""The watermill: stone ground floor, jettied timber frame, slate roof, wheel, axle bearing and flume."""
import math
import random

import bpy
from mathutils import Matrix, Vector

import bf_arch as A
import bf_common as C
import bf_layout as L

X0, X1, Y0, Y1 = L.MILL_X0, L.MILL_X1, L.MILL_Y0, L.MILL_Y1
JET_E, JET_S = 0.26, 0.22
UX1, UY0 = X1 + JET_E, Y0 - JET_S
XC = (X0 + UX1) / 2
HALF = (UX1 - X0) / 2
OVER = 0.42
GABLE_OVER = 0.34
TAN = math.tan(L.MILL_PITCH)
EAVE_Z = L.MILL_EAVE - OVER * TAN
RIDGE_Z = L.MILL_EAVE + HALF * TAN
LUCAM_Y = (7.25, 8.55)
LUCAM_X = X1 + 0.82
HOIST = Vector((-3.35, 7.9, 6.42))


def roof_x(z):
    """x of the east roof plane at height z."""
    return XC + (RIDGE_Z - z) / TAN


def faces(x0, x1, y0, y1):
    return {
        "E": (A.Face((x1, y0, 0), (0, 1, 0), (1, 0, 0)), y1 - y0),
        "S": (A.Face((x0, y0, 0), (1, 0, 0), (0, -1, 0)), x1 - x0),
        "N": (A.Face((x1, y1, 0), (-1, 0, 0), (0, 1, 0)), x1 - x0),
        "W": (A.Face((x0, y1, 0), (0, -1, 0), (-1, 0, 0)), y1 - y0),
    }


def stone_storey(M, coll, rng):
    B = C.Builder(11)
    core = C.Builder(12)
    f = faces(X0, X1, Y0, Y1)
    z0, z1 = -0.75, L.MILL_STONE_TOP
    door = (L.DOOR_Y0 - Y0, L.DOOR_Y1 - Y0, L.MILL_FLOOR, 3.12)
    openings = {
        "E": [door, (6.25, 6.85, 2.02, 2.72)],
        "S": [(2.5, 3.3, 1.75, 2.6), (4.4, 5.05, 1.75, 2.6)],
        "N": [(2.0, 2.8, 1.8, 2.6)],
        "W": [],
    }
    for key, (face, width) in f.items():
        ops = openings[key]
        for a, b, c, d in A.rects_around(width, z1, ops, 0.0, -1.75):
            A.panel(core, face, a, b, c, d, M["mortar"], -0.012)
        if key != "W":
            A.stone_courses(B, face, width, z0, z1, M["stone_block"], rng, ops,
                            quoins=(True, True), quoin_mat=M["lime_block"], proud=0.05)
        else:
            A.panel(core, face, 0, width, z0, z1, M["rubble"], 0.0)
    # openings: dressed jambs, sills and timber lintels
    mats = (M["oak_frame"], M["endgrain"])
    for key, ops in openings.items():
        face, _ = f[key]
        for i, (a, b, c, d) in enumerate(ops):
            is_door = key == "E" and i == 0
            A.timber(B, face, a - 0.22, d + 0.1, b + 0.22, d + 0.1, 0.22, mats, depth=0.36, proud=0.09)
            for u in (a, b):
                z = c
                k = 0
                while z < d - 0.05:
                    h = min(rng.uniform(0.26, 0.38), d - z)
                    w = 0.30 if k % 2 == 0 else 0.19
                    lo, hi = (u - w, u) if u == a else (u, u + w)
                    B.tone = rng.random()
                    A.chipped_block(B, face, lo + 0.006, hi - 0.006, z + 0.008, z + h - 0.008, 0.085,
                                    M["lime_block"], rng, chip=0.016, back=0.34)
                    z += h
                    k += 1
            if not is_door:
                A.window(B, face, a, b, c, d, M, rng, shutters=(key != "S"), depth=-0.16,
                         glass=M["glass_warm"] if key == "S" and i == 0 else M["glass"])
    # threshold
    face, _ = f["E"]
    A.chipped_block(B, face, door[0] - 0.05, door[1] + 0.05, L.MILL_FLOOR - 0.17, L.MILL_FLOOR - 0.005, 0.18,
                    M["lime_block"], rng, chip=0.014)
    A.plank_door(B, face, door[0] + 0.02, door[1] - 0.02, L.MILL_FLOOR + 0.02, door[3] - 0.02, M, rng,
                 open_angle=2.15, hinge="right")
    # bearing block where the axle enters the wall
    wy, wz = L.WHEEL_C[1] - Y0, L.WHEEL_C[2]
    B.tone = 0.3
    for da, db, dc, dd in ((-0.72, -0.31, -0.45, 0.4), (0.31, 0.72, -0.45, 0.4), (-0.72, 0.72, -0.82, -0.46),
                           (-0.62, 0.62, 0.41, 0.78)):
        A.chipped_block(B, face, wy + da, wy + db, wz + dc, wz + dd, 0.13, M["lime_block"], rng, chip=0.02)
    A.panel(B, face, wy - 0.31, wy + 0.31, wz - 0.45, wz + 0.4, M["dark"], 0.02)
    B.object("mill_stonework", coll)
    core.object("mill_mortar_core", coll)


def interior(M, coll, rng):
    """What shows through the open door: a floored store with sacks and a lamp."""
    B = C.Builder(13)
    ya, yb, xb = L.DOOR_Y0 - 0.55, L.DOOR_Y1 + 0.5, X1 - 2.4
    z0, z1 = L.MILL_FLOOR, 3.35
    for i in range(int((yb - ya) / 0.2)):
        B.box((X1 - 1.2, ya + 0.1 + i * 0.2, z0 - 0.03), (2.4, 0.19, 0.05), M["deck"], jitter=0.002)
    B.poly([(xb, ya, z0), (xb, yb, z0), (xb, yb, z1), (xb, ya, z1)], M["plaster_ochre"])
    B.poly([(X1 - 0.05, ya, z0), (xb, ya, z0), (xb, ya, z1), (X1 - 0.05, ya, z1)], M["plaster_ochre"])
    B.poly([(xb, yb, z0), (X1 - 0.05, yb, z0), (X1 - 0.05, yb, z1), (xb, yb, z1)], M["rubble"])
    B.poly([(xb, ya, z1), (xb, yb, z1), (X1 - 0.05, yb, z1), (X1 - 0.05, ya, z1)], M["dark"])
    for y in (ya + 0.3, (ya + yb) / 2, yb - 0.3):
        B.beam((xb, y, z1 - 0.12), (X1 - 0.1, y, z1 - 0.12), 0.18, 0.2, M["oak_frame"], M["endgrain"])
    # a bin and a ladder
    B.box((xb + 0.45, ya + 0.65, z0 + 0.45), (0.8, 1.0, 0.9), M["oak_warm"], jitter=0.005)
    for dy in (-0.22, 0.22):
        B.beam((xb + 0.15, yb - 0.6 + dy, z0), (xb + 0.8, yb - 0.6 + dy, z1), 0.06, 0.09, M["oak_warm"])
    for k in range(8):
        t = (k + 0.5) / 8
        B.beam((xb + 0.15 + 0.65 * t, yb - 0.82, z0 + (z1 - z0) * t),
               (xb + 0.15 + 0.65 * t, yb - 0.38, z0 + (z1 - z0) * t), 0.04, 0.05, M["oak_warm"])
    B.object("mill_interior", coll)
    light = bpy.data.lights.new("mill_lamp", "AREA")
    light.energy = 26.0
    light.color = (1.0, 0.56, 0.22)
    light.size = 0.5
    ob = bpy.data.objects.new("mill_lamp", light)
    ob.location = (X1 - 1.3, (L.DOOR_Y0 + L.DOOR_Y1) / 2, 2.9)
    C.link(ob, coll)


def frame_wall(B, plaster, face, width, M, rng, plaster_mat, bays, z0=3.35, z1=5.7, windows=(), braced=()):
    mats = (M["oak_frame"], M["endgrain"])
    xs = [width * i / bays for i in range(bays + 1)]
    xs = [xs[0] + 0.09] + [x + rng.uniform(-0.08, 0.08) for x in xs[1:-1]] + [xs[-1] - 0.09]
    mid = z0 + 1.08
    A.timber(B, face, 0.0, z0 + 0.1, width, z0 + 0.1, 0.22, mats, depth=0.2, proud=0.075)
    A.timber(B, face, 0.0, z1 - 0.1, width, z1 - 0.1, 0.2, mats, depth=0.18, proud=0.065)
    for x in xs:
        A.timber(B, face, x, z0 + 0.18, x + rng.uniform(-0.025, 0.025), z1 - 0.18, 0.17, mats)
        A.peg(B, face, x, z0 + 0.1, M["oak_warm"], 0.085)
        A.peg(B, face, x, z1 - 0.1, M["oak_warm"], 0.075)
    for i in range(bays):
        a, b = xs[i] + 0.085, xs[i + 1] - 0.085
        win = i in windows
        if win:
            wa, wb = a + 0.16, b - 0.16
            A.timber(B, face, a, mid - 0.06, b, mid - 0.06, 0.12, mats)
            for x in (wa - 0.05, wb + 0.05):
                A.timber(B, face, x, mid, x, z1 - 0.2, 0.09, mats)
            A.window(B, face, wa, wb, mid + 0.07, z1 - 0.32, M, rng, depth=-0.02,
                     glass=M["glass_warm"] if rng.random() < 0.25 else M["glass"])
            A.timber(B, face, a, z0 + 0.2, b, mid - 0.12, 0.11, mats)
            A.timber(B, face, a, mid - 0.12, b, z0 + 0.2, 0.11, mats, proud=0.044)
            A.panel(plaster, face, a, wa - 0.05, mid, z1 - 0.18, plaster_mat, 0.012)
            A.panel(plaster, face, wb + 0.05, b, mid, z1 - 0.18, plaster_mat, 0.012)
            A.panel(plaster, face, wa - 0.05, wb + 0.05, z1 - 0.3, z1 - 0.18, plaster_mat, 0.012)
            A.panel(plaster, face, a, b, z0 + 0.18, mid, plaster_mat, 0.012)
        else:
            A.panel(plaster, face, a, b, z0 + 0.18, z1 - 0.18, plaster_mat, 0.012)
            A.timber(B, face, a, mid, b, mid, 0.11, mats)
            if i in braced:
                lo, hi = (a, b) if i < bays / 2 else (b, a)
                A.timber(B, face, lo, z0 + 0.22, hi, mid - 0.06, 0.13, mats, proud=0.047)
                A.timber(B, face, hi, mid + 0.07, lo, z1 - 0.22, 0.13, mats, proud=0.047)
            else:
                cx = (a + b) / 2
                A.timber(B, face, cx, z0 + 0.2, cx + rng.uniform(-0.05, 0.05), z1 - 0.2, 0.1, mats, proud=0.044)


def gable(B, plaster, face, width, M, rng, plaster_mat, window=True):
    mats = (M["oak_frame"], M["endgrain"])
    z0, z1 = L.MILL_EAVE, RIDGE_Z
    mid = width / 2
    plaster.poly([face.p(0, z0, 0.012), face.p(width, z0, 0.012), face.p(mid, z1 - 0.06, 0.012)], plaster_mat)
    A.timber(B, face, 0, z0 + 0.06, width, z0 + 0.06, 0.2, mats, depth=0.2, proud=0.08)
    for sgn, u in ((1, 0.0), (-1, width)):
        A.timber(B, face, u + sgn * 0.05, z0 + 0.05, mid, z1 - 0.1, 0.17, mats, depth=0.12, proud=0.07)
    collar = z0 + (z1 - z0) * 0.52
    half = mid * (1 - 0.52)
    A.timber(B, face, mid - half, collar, mid + half, collar, 0.16, mats, proud=0.062)
    for u in (mid - 0.48, mid + 0.48):
        A.timber(B, face, u, z0 + 0.1, u, collar, 0.12, mats)
    A.timber(B, face, mid, collar, mid, z1 - 0.2, 0.13, mats)
    for sgn in (-1, 1):
        A.timber(B, face, mid + sgn * 0.52, z0 + 0.12, mid + sgn * (mid - 0.85), z0 + 1.05, 0.12, mats, proud=0.046)
        A.timber(B, face, mid, collar + 0.1, mid + sgn * half * 0.55, collar + 0.85, 0.1, mats, proud=0.046)
    if window:
        A.window(B, face, mid - 0.38, mid + 0.38, z0 + 0.55, collar - 0.28, M, rng, depth=-0.01)


def upper_storey(M, coll, rng):
    B, P = C.Builder(14), C.Builder(15)
    f = faces(X0, UX1, UY0, Y1)
    z0, z1 = L.MILL_STONE_TOP, L.MILL_EAVE
    face, width = f["E"]
    frame_wall(B, P, face, width, M, rng, M["plaster_lime"], 7, z0, z1, windows=(1, 3, 5), braced=(0, 6))
    face, width = f["S"]
    frame_wall(B, P, face, width, M, rng, M["plaster_lime"], 4, z0, z1, windows=(2,), braced=(0, 3))
    gable(B, P, face, width, M, rng, M["plaster_lime"])
    face, width = f["N"]
    frame_wall(B, P, face, width, M, rng, M["plaster_lime"], 4, z0, z1, windows=(1,), braced=(0, 3))
    gable(B, P, face, width, M, rng, M["plaster_lime"], window=False)
    face, width = f["W"]
    A.panel(P, face, 0, width, z0, z1, M["plaster_lime"])
    # jetty: joist ends (end grain toward the camera), bressumer and soffit
    y = UY0 + 0.22
    while y < Y1 - 0.15:
        if not (L.WHEEL_C[1] - 0.2 < y < L.WHEEL_C[1] + 0.2):
            B.beam((X1 - 0.3, y, z0 - 0.09), (UX1 + 0.11, y + rng.uniform(-0.01, 0.01), z0 - 0.09), 0.15, 0.17,
                   M["oak_frame"], M["endgrain"])
        y += 0.46
    x = X0 + 0.35
    while x < X1 - 0.2:
        B.beam((x, Y0 + 0.3, z0 - 0.09), (x, UY0 - 0.11, z0 - 0.09), 0.15, 0.17, M["oak_frame"], M["endgrain"])
        x += 0.5
    for y in (Y0 + 0.4, 5.9, L.DOOR_Y1 + 0.42):
        B.beam((X1 - 0.05, y, z0 - 0.9), (UX1 + 0.04, y, z0 - 0.2), 0.14, 0.14, M["oak_frame"], M["endgrain"])
    B.poly([(X0, UY0, z0), (X0, Y1, z0), (UX1, Y1, z0), (UX1, UY0, z0)], M["oak_frame"])
    B.object("mill_timber_frame", coll)
    P.object("mill_plaster", coll)


def roof(M, coll, rng):
    B = C.Builder(16)
    S = C.Builder(17)
    ya, yb = UY0 - GABLE_OVER, Y1 + GABLE_OVER
    eave_w = HALF + OVER
    c, s = math.cos(L.MILL_PITCH), math.sin(L.MILL_PITCH)
    length = eave_w / c
    east = A.Slope((XC + eave_w, ya, EAVE_Z), (XC + eave_w, yb, EAVE_Z), (-c, 0, s), length)
    west = A.Slope((XC - eave_w, yb, EAVE_Z), (XC - eave_w, ya, EAVE_Z), (c, 0, s), length)

    def clear_of_lucam(u, along):
        y, z = ya + u, EAVE_Z + along * s
        return not (LUCAM_Y[0] - 0.08 < y < LUCAM_Y[1] + 0.08 and z < 7.15)

    A.slates(S, east, M["slate"], rng, exposure=0.165, width=0.235, clip=clear_of_lucam)
    A.slates(S, west, M["slate"], rng, exposure=0.3, width=0.42)
    mats = (M["oak_frame"], M["endgrain"])
    for slope in (east, west):
        # sarking boards under the slates
        B.poly([slope.p(0, 0.04, -0.05), slope.p(slope.width, 0.04, -0.05), slope.p(slope.width, length, -0.05),
                slope.p(0, length, -0.05)], M["oak_frame"])
        u = 0.25
        while u < slope.width:
            if slope is not east or not (LUCAM_Y[0] - 0.15 < ya + u < LUCAM_Y[1] + 0.15):
                B.beam(slope.p(u, -0.04, -0.11), slope.p(u, 1.0, -0.11), 0.1, 0.11, M["oak_frame"], M["endgrain"],
                       up=slope.n)
            u += 0.5
        for u in (0.04, slope.width - 0.04):
            B.beam(slope.p(u, -0.05, -0.02), slope.p(u, length + 0.02, -0.02), 0.07, 0.22, M["oak_frame"],
                   M["endgrain"], up=slope.n)
    # lead ridge roll with a low iron cresting and finials
    y = ya - 0.03
    while y < yb:
        y2 = min(yb + 0.03, y + 0.9)
        S.cylinder((XC, y, RIDGE_Z + 0.04), (XC, y2 + 0.03, RIDGE_Z + 0.04), 0.095, M["lead"], seg=12)
        y = y2
    y = ya + 0.35
    while y < yb - 0.3:
        S.beam((XC, y, RIDGE_Z + 0.1), (XC, y, RIDGE_Z + 0.34), 0.025, 0.025, M["lead"])
        S.cylinder((XC, y, RIDGE_Z + 0.33), (XC, y, RIDGE_Z + 0.41), 0.04, M["lead"], r1=0.004, seg=6)
        y += 0.42
    for y in (ya + 0.04, yb - 0.04):
        A.finial(S, (XC, y, RIDGE_Z + 0.07), M, 1.0)

    # chimney on the back slope
    cx, cy = XC - 1.35, 7.3
    top = RIDGE_Z + 0.85
    for face, width in faces(cx - 0.42, cx + 0.42, cy - 0.5, cy + 0.5).values():
        A.stone_courses(B, face, width, 7.0, top, M["lime_block"], rng, proud=0.02, course=(0.17, 0.25),
                        length=(0.2, 0.45), chip=0.014)
        A.panel(B, face, 0, width, 7.0, top, M["mortar"], -0.01)
    B.box((cx, cy, top + 0.05), (1.04, 1.2, 0.11), M["lime_block"], jitter=0.01)
    for dy in (-0.22, 0.22):
        B.cylinder((cx, cy + dy, top + 0.1), (cx, cy + dy, top + 0.45), 0.15, M["pottery"], r1=0.12, seg=14, cap=False)
    smoke_at = (cx, cy, top + 0.5)

    # lucam: the hoist gable over the door
    y0, y1 = LUCAM_Y
    ym = (y0 + y1) / 2
    wall_top, peak = 6.75, 7.62
    front = A.Face((LUCAM_X, y0, 0), (0, 1, 0), (1, 0, 0))
    w = y1 - y0
    P = C.Builder(18)
    P.poly([front.p(0, 5.28), front.p(w, 5.28), front.p(w, wall_top), front.p(w / 2, peak - 0.05),
            front.p(0, wall_top)], M["plaster_lime"])
    for y, nrm in ((y0, -1), (y1, 1)):
        P.poly([(LUCAM_X, y, 5.28), (roof_x(5.28) - 0.1, y, 5.28), (roof_x(wall_top) - 0.15, y, wall_top),
                (LUCAM_X, y, wall_top)][::(1 if nrm > 0 else -1)], M["plaster_lime"])
        B.beam((LUCAM_X - 0.03, y, 5.28), (LUCAM_X - 0.03, y, wall_top), 0.13, 0.13, M["oak_frame"], M["endgrain"])
        B.beam((LUCAM_X, y, wall_top), (roof_x(wall_top) - 0.1, y, wall_top), 0.12, 0.12, *mats)
    for z in (5.32, wall_top):
        A.timber(B, front, -0.04, z, w + 0.04, z, 0.14, mats, proud=0.07)
    A.timber(B, front, 0.0, wall_top, w / 2, peak - 0.06, 0.12, mats)
    A.timber(B, front, w, wall_top, w / 2, peak - 0.06, 0.12, mats)
    A.plank_door(B, front, 0.24, w - 0.24, 5.38, 6.55, M, rng, open_angle=0.0)
    for a in (0.2, w - 0.2):
        A.timber(B, front, a, 5.36, a, 6.62, 0.09, mats, proud=0.075)
    A.timber(B, front, 0.15, 6.62, w - 0.15, 6.62, 0.09, mats, proud=0.075)
    half = w / 2 + 0.2
    rise = peak - wall_top + 0.12
    run = math.hypot(half, rise * (half / (w / 2 + 0.01)))
    zl = peak - half * (peak - wall_top) / (w / 2)
    xa, xb = LUCAM_X + 0.28, roof_x(peak) - 0.15
    for sgn in (-1, 1):
        eave = ym + sgn * half
        up = Vector((0, -sgn * half, peak - zl)).normalized()
        ln = math.hypot(half, peak - zl)
        a, b = (xa, eave, zl), (xb, eave, zl)
        if sgn < 0:
            a, b = b, a
        sl = A.Slope(a, b, up, ln)
        A.slates(S, sl, M["slate"], rng, exposure=0.15, width=0.2)
        B.poly([sl.p(0, 0, -0.03), sl.p(sl.width, 0, -0.03), sl.p(sl.width, ln, -0.03), sl.p(0, ln, -0.03)],
               M["oak_frame"])
        B.beam((xa - 0.02, eave, zl), (xa - 0.02, ym, peak), 0.07, 0.14, *mats, up=(1, 0, 0))
    S.cylinder((xa + 0.02, ym, peak + 0.03), (xb, ym, peak + 0.03), 0.06, M["lead"], seg=10)
    A.finial(S, (xa - 0.06, ym, peak + 0.04), M, 0.55)
    # hoist beam and pulley
    B.beam((LUCAM_X - 0.9, ym, 6.72), (HOIST.x + 0.14, ym, 6.72), 0.17, 0.2, M["oak_frame"], M["endgrain"])
    B.beam((LUCAM_X, ym, 6.25), (HOIST.x - 0.25, ym, 6.62), 0.09, 0.1, *mats)
    B.cylinder((HOIST.x, ym - 0.05, HOIST.z), (HOIST.x, ym + 0.05, HOIST.z), 0.17, M["oak_warm"], seg=16)
    B.cylinder((HOIST.x, ym - 0.09, HOIST.z), (HOIST.x, ym + 0.09, HOIST.z), 0.03, M["iron"], seg=8)
    for dy in (-0.085, 0.085):
        B.beam((HOIST.x, ym + dy, HOIST.z), (HOIST.x, ym + dy, 6.64), 0.05, 0.022, M["iron"])
    S.object("mill_slate_roof", coll)
    B.object("mill_roof_carpentry", coll)
    P.object("mill_lucam_plaster", coll)
    return smoke_at


def wheel(M, coll, rng):
    """The rotor is one mesh around its own axle so it turns about a single fixed line."""
    B = C.Builder(19)
    R = L.WHEEL_R
    oak, end = M["oak_wheel"], M["endgrain"]
    r_out, r_in = R - 0.14, R - 0.47
    sides = (-0.43, 0.43)

    def at(x, ang, r):
        return Vector((x, r * math.sin(ang), r * math.cos(ang)))

    segs = 12
    for x in sides:
        for k in range(segs):
            a0 = 2 * math.pi * k / segs + 0.003
            a1 = 2 * math.pi * (k + 1) / segs - 0.003
            n = 5
            th = 0.13 + rng.uniform(-0.008, 0.008)
            xa = x - th / 2
            outer = [at(xa, a0 + (a1 - a0) * i / n, r_out) for i in range(n + 1)]
            inner = [at(xa, a0 + (a1 - a0) * i / n, r_in) for i in range(n + 1)]
            off = rng.uniform(0, 9)
            row = rng.randrange(4)
            dx = Vector((th, 0, 0))
            for i in range(n):
                u0, u1 = off + i * 0.2, off + (i + 1) * 0.2
                v0, v1 = (row + 0.05) / 4, (row + 0.95) / 4
                q = [inner[i], inner[i + 1], outer[i + 1], outer[i]]
                uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                B.add(q, [[0, 1, 2, 3]], [uv], oak)
                B.add([p + dx for p in q][::-1], [[0, 1, 2, 3]], [uv[::-1]], oak)
                B.add([outer[i], outer[i + 1], outer[i + 1] + dx, outer[i] + dx], [[0, 1, 2, 3]], [uv], oak)
                B.add([inner[i + 1], inner[i], inner[i] + dx, inner[i + 1] + dx], [[0, 1, 2, 3]], [uv], oak)
            for i, flip in ((0, False), (n, True)):
                q = [inner[i], outer[i], outer[i] + dx, inner[i] + dx]
                B.poly(q[::-1] if flip else q, end, uv=[(0.2, 0.2), (0.8, 0.2), (0.8, 0.5), (0.2, 0.5)])
            # iron fish-plate across each joint, with nail heads, and trenails along the felloe
            side = 1 if x > 0 else -1
            face_x = x + side * 0.075
            joint = 2 * math.pi * k / segs
            tang = Vector((0, math.cos(joint), -math.sin(joint)))
            c = at(face_x, joint, (r_in + r_out) / 2)
            B.beam(c - tang * 0.2, c + tang * 0.2, 0.09, 0.016, M["iron"], up=(side, 0, 0))
            for t in (-0.15, -0.06, 0.06, 0.15):
                p = c + tang * t
                B.cylinder(p, p + Vector((side * 0.025, 0, 0)), 0.017, M["iron"], seg=6)
            for t in (0.3, 0.7):
                p = at(face_x - side * 0.012, a0 + (a1 - a0) * t, (r_in + r_out) / 2 + 0.03)
                B.cylinder(p, p + Vector((side * 0.035, 0, 0)), 0.024, M["oak_warm"], seg=7, endmat=end)
    # soling boards closing the bottoms of the buckets
    n = L.WHEEL_PADDLES * 2
    for k in range(n):
        a0 = 2 * math.pi * (k + 0.04) / n
        a1 = 2 * math.pi * (k + 0.96) / n
        c = (at(0, a0, r_in + 0.015) + at(0, a1, r_in + 0.015)) / 2
        tang = (at(0, a1, 1) - at(0, a0, 1))
        wdt = tang.length * r_in
        rad = c.normalized()
        B.beam(c + Vector((-0.4, 0, 0)), c + Vector((0.4, 0, 0)), wdt, 0.035, oak, end, up=rad, jitter=0.003)
    # paddles: two boards each, canted to hold water, on blocks through the shrouds
    for k in range(L.WHEEL_PADDLES):
        a = 2 * math.pi * k / L.WHEEL_PADDLES
        radial = at(0, a, 1.0)
        tang = Vector((0, math.cos(a), -math.sin(a)))
        tip = radial * (R + rng.uniform(-0.015, 0.01))
        foot = radial * (r_in + 0.03) - tang * 0.16
        d = (tip - foot).normalized()
        normal = Vector((1, 0, 0)).cross(d).normalized()
        mid = foot.lerp(tip, 0.52)
        for p0, p1 in ((foot, mid - d * 0.006), (mid + d * 0.006, tip)):
            c = (p0 + p1) / 2
            h = (p1 - p0).length
            half = 0.57 + rng.uniform(-0.012, 0.012)
            B.beam(c + Vector((-half, 0, 0)), c + Vector((half, 0, 0)), h, 0.05, oak, end, up=normal, jitter=0.006)
        for x in sides:
            B.beam(Vector((x, 0, 0)) + radial * (r_out - 0.05) + tang * 0.05,
                   Vector((x, 0, 0)) + radial * (R - 0.04) + tang * 0.02, 0.09, 0.1, oak, end, up=(1, 0, 0))
    # compass-arm spokes
    for x in sides:
        side = 1 if x > 0 else -1
        for k in range(L.WHEEL_SPOKES):
            a = 2 * math.pi * (k + 0.5 * (side < 0) * 0) / L.WHEEL_SPOKES + 0.07
            radial = at(0, a, 1.0)
            xo = Vector((x + side * 0.004 * (k % 2), 0, 0))
            B.beam(xo + radial * 0.30, xo + radial * (r_in + 0.06), 0.17, 0.12, oak, end, up=(1, 0, 0), jitter=0.006)
            p = xo + radial * (r_in + 0.05)
            B.cylinder(p, p + Vector((side * 0.1, 0, 0)), 0.026, M["oak_warm"], seg=7, endmat=end)
        # hub: a clamped octagon with iron hoops
        B.cylinder((x - 0.1, 0, 0), (x + 0.1, 0, 0), 0.47, oak, seg=8, smooth=False, endmat=end)
        for k in range(8):
            a = 2 * math.pi * k / 8 + math.pi / 8
            p = Vector((x + side * 0.1, 0, 0)) + at(0, a, 0.34)
            B.cylinder(p, p + Vector((side * 0.03, 0, 0)), 0.026, M["iron"], seg=8)
        B.cylinder((x + side * 0.09, 0, 0), (x + side * 0.13, 0, 0), 0.29, M["iron"], seg=24)
        for k in range(4):
            a = math.pi / 4 + math.pi / 2 * k
            B.beam(Vector((x + side * 0.12, 0, 0)) + at(0, a, 0.2), Vector((x + side * 0.12, 0, 0)) + at(0, a, 0.34),
                   0.09, 0.09, M["oak_warm"], end, up=(1, 0, 0))
    # ties between the two shrouds
    for k in range(6):
        a = 2 * math.pi * (k + 0.25) / 6
        p = at(0, a, r_in - 0.09)
        B.cylinder(p + Vector((-0.5, 0, 0)), p + Vector((0.5, 0, 0)), 0.045, oak, seg=8, endmat=end)
    # axle with hoops; the squared wedges make rotation readable
    B.cylinder((-1.36, 0, 0), (0.88, 0, 0), 0.215, oak, seg=8, smooth=False, endmat=end)
    for x in (-0.72, -0.62, 0.62, 0.74):
        B.cylinder((x, 0, 0), (x + 0.055, 0, 0), 0.235, M["iron"], seg=24)
    B.cylinder((0.88, 0, 0), (0.93, 0, 0), 0.23, M["iron"], seg=24)
    B.cylinder((0.93, 0, 0), (1.09, 0, 0), 0.085, M["iron"], seg=16)
    for k in range(4):
        a = math.pi / 2 * k + 0.07
        B.beam((0.56, 0.24 * math.sin(a), 0.24 * math.cos(a)), (0.56, 0.36 * math.sin(a), 0.36 * math.cos(a)),
               0.1, 0.08, M["oak_warm"], end, up=(1, 0, 0))

    rotor = B.object("wheel_rotor", coll)
    rotor.location = L.WHEEL_C
    omega = 2 * math.pi * L.WHEEL_RPM / 60.0
    rotor.rotation_euler.x = 0.0
    rotor.keyframe_insert("rotation_euler", index=0, frame=1)
    rotor.rotation_euler.x = omega * (L.FRAMES - 1) / L.FPS
    rotor.keyframe_insert("rotation_euler", index=0, frame=L.FRAMES)
    C.set_interpolation(rotor, "LINEAR", extrapolate=True)
    return rotor


def bearing(M, coll, rng):
    """Fixed outer support: stone footing, braced oak post, saddle block and iron keeper."""
    B = C.Builder(20)
    cx, cy, cz = L.WHEEL_C
    x = cx + 1.0
    for face, width in faces(x - 0.34, x + 0.4, cy - 0.55, cy + 0.55).values():
        A.stone_courses(B, face, width, -0.75, 0.34, M["stone_block"], rng, proud=0.03, course=(0.22, 0.3),
                        length=(0.3, 0.6))
        A.panel(B, face, 0, width, -1.75, 0.34, M["mortar"], -0.01)
    B.box((x + 0.03, cy, 0.4), (0.86, 1.24, 0.13), M["lime_block"], jitter=0.015)
    B.box((x + 0.02, cy, 0.97), (0.3, 0.36, 1.05), M["piling"], jitter=0.008, endmat=M["endgrain"])
    for sgn in (-1, 1):
        B.beam((x + 0.02, cy + sgn * 0.52, 0.45), (x + 0.02, cy + sgn * 0.12, 1.34), 0.14, 0.15, M["piling"],
               M["endgrain"])
    B.beam((x + 0.02, cy - 0.46, cz - 0.33), (x + 0.02, cy + 0.46, cz - 0.33), 0.3, 0.24, M["oak_frame"],
           M["endgrain"])
    # iron keeper arching over the journal
    pts = [(x + 0.02, cy + 0.17 * math.sin(a), cz + 0.17 * math.cos(a)) for a in
           [-math.pi / 1.6 + 2 * (math.pi / 1.6) * i / 10 for i in range(11)]]
    for p, q in zip(pts, pts[1:]):
        B.beam(p, q, 0.1, 0.035, M["iron"], up=(1, 0, 0))
    for sgn in (-1, 1):
        B.beam((x + 0.02, cy + sgn * 0.16, cz - 0.02), (x + 0.02, cy + sgn * 0.2, cz - 0.3), 0.08, 0.035, M["iron"],
               up=(1, 0, 0))
    B.object("wheel_outer_bearing", coll)


def flume_floor(s):
    """Height of the launder floor, s metres upstream of the lip."""
    return L.FLUME_Z_END - 0.12 + s * 0.018


def flume_at(s, across=0.0, up=0.0):
    (x, y), (tx, ty) = L.flume_path(s)
    return Vector((x + ty * across, y - tx * across, flume_floor(s) + up))


def flume(M, coll, rng):
    B = C.Builder(21)
    w = L.FLUME_W
    wood, end = M["flume_wood"], M["endgrain"]
    cuts = [-0.06, 1.0, 2.05, 2.6, 3.15, 3.7, 4.25, 5.9, 7.6, 9.4, L.FLUME_LEN]
    for s0, s1 in zip(cuts, cuts[1:]):
        for i in range(3):
            off = -w / 2 + (i + 0.5) * w / 3
            B.beam(flume_at(s0 + 0.006, off, -0.035), flume_at(s1 - 0.006, off, -0.035), w / 3 - 0.008, 0.07, wood, end)
        for side in (-1, 1):
            for h in (0.085, 0.265):
                off = side * (w / 2 + 0.032)
                B.beam(flume_at(s0 + 0.004, off, h), flume_at(s1 - 0.004, off, h), 0.065, 0.172, wood, end)
    s = 0.3
    while s < L.FLUME_LEN:
        for side in (-1, 1):
            off = side * (w / 2 + 0.11)
            B.beam(flume_at(s, off, -0.16), flume_at(s, off, 0.5), 0.1, 0.09, wood, end, up=(0, 1, 0))
        B.beam(flume_at(s, -w / 2 - 0.2, 0.43), flume_at(s, w / 2 + 0.2, 0.43), 0.09, 0.09, wood, end)
        B.beam(flume_at(s, -w / 2 - 0.19, -0.13), flume_at(s, w / 2 + 0.19, -0.13), 0.11, 0.1, wood, end)
        s += 1.1
    for s in (1.95, 5.0, 8.0, 10.8):
        z = flume_floor(s) - 0.2
        foot = -1.7 if flume_at(s).x > -5.0 else 0.6
        for side in (-1, 1):
            top, bottom = flume_at(s, side * 0.5), flume_at(s, side * 0.64)
            B.cylinder((bottom.x, bottom.y, foot), (top.x, top.y, z), 0.12, M["piling"], seg=12, endmat=end, wobble=0.06)
        a, b = flume_at(s, -0.68), flume_at(s, 0.68)
        B.beam((a.x, a.y, z), (b.x, b.y, z), 0.2, 0.18, M["piling"], end)
        lo, hi = flume_at(s, -0.6), flume_at(s, 0.55)
        B.beam((lo.x, lo.y, max(foot + 0.4, 0.35)), (hi.x, hi.y, z - 0.2), 0.1, 0.07, M["piling"], end)
        lo, hi = flume_at(s, 0.6), flume_at(s, -0.55)
        B.beam((lo.x, lo.y + 0.1, max(foot + 0.4, 0.35)), (hi.x, hi.y + 0.1, z - 0.2), 0.1, 0.07, M["piling"], end)
    # stone sluice where the leat leaves the bank, with its lifting gate
    sx, sy = flume_at(L.FLUME_LEN).x - 0.35, flume_at(L.FLUME_LEN).y
    top = flume_floor(L.FLUME_LEN)
    S = C.Builder(23)
    for dy in (-0.78, 0.78):
        for face, width in faces(sx - 0.5, sx + 0.3, sy + dy - 0.3, sy + dy + 0.3).values():
            A.stone_courses(S, face, width, 0.6, top + 0.75, M["stone_block"], rng, proud=0.02, course=(0.24, 0.34))
            A.panel(S, face, 0, width, 0.6, top + 0.75, M["mortar"], -0.01)
        S.box((sx - 0.1, sy + dy, top + 0.82), (0.92, 0.72, 0.14), M["lime_block"], jitter=0.012)
    for face, width in faces(sx - 1.6, sx - 0.5, sy - 1.08, sy + 1.08).values():
        A.panel(S, face, 0, width, 0.6, top + 0.55, M["rubble"], 0.0)
    S.box((sx - 1.05, sy, top + 0.55), (1.1, 2.16, 0.1), M["stone_block"], jitter=0.02)
    S.box((sx - 0.05, sy, top + 0.34), (0.09, 0.92, 0.5), M["flume_wood"], jitter=0.004)
    S.beam((sx - 0.05, sy, top + 0.5), (sx - 0.05, sy, top + 1.35), 0.09, 0.09, M["oak_frame"], M["endgrain"])
    S.beam((sx - 0.05, sy - 0.8, top + 1.15), (sx - 0.05, sy + 0.8, top + 1.15), 0.14, 0.16, M["oak_frame"], M["endgrain"])
    S.object("flume_sluice", coll)
    B.object("flume", coll)


def ivy(M, coll, rng):
    """A little ivy and moss creeping up the south-east corner."""
    B = C.Builder(22)
    corner = Vector((X1 + 0.07, Y0 - 0.07, 0))
    for _ in range(2600):
        h = rng.random() ** 1.6 * 4.6 + 0.3
        along = abs(rng.gauss(0, 0.42)) * (1 - h / 6.0)
        if rng.random() < 0.55:
            p = corner + Vector((rng.uniform(-0.03, 0.04), along, h))
            n = Vector((1, rng.uniform(-0.4, 0.4), rng.uniform(-0.1, 0.5))).normalized()
        else:
            p = corner + Vector((-along, rng.uniform(-0.04, 0.03), h))
            n = Vector((rng.uniform(-0.4, 0.4), -1, rng.uniform(-0.1, 0.5))).normalized()
        if h > 3.35:
            p.x += 0.26 if n.x > 0.7 else 0
            p.y -= 0.22 if n.y < -0.7 else 0
        t = n.orthogonal().normalized()
        b = n.cross(t)
        a = rng.uniform(0, 6.28)
        t, b = t * math.cos(a) + b * math.sin(a), b * math.cos(a) - t * math.sin(a)
        s = rng.uniform(0.03, 0.065)
        B.tone = rng.random()
        B.poly([p - t * s, p + b * s * 0.55, p + t * s * 1.25, p - b * s * 0.55], M["ivy"])
    B.object("mill_ivy", coll)


def build(M, parent):
    rng = random.Random(1234)
    coll = C.collection("Mill", parent)
    stone_storey(M, coll, rng)
    interior(M, coll, rng)
    upper_storey(M, coll, rng)
    smoke_at = roof(M, coll, rng)
    wheel(M, coll, rng)
    bearing(M, coll, rng)
    flume(M, coll, rng)
    ivy(M, coll, rng)
    return {"smoke": [smoke_at], "hoist": HOIST}
