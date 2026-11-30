"""The plank loading quay on pilings, dressed for a flour delivery."""
import math
import random

import bpy
from mathutils import Matrix, Vector

import bf_common as C
import bf_layout as L
import bf_props as P

PILE_X = (-4.35, -2.9, -1.45, -0.04)
PILE_Y = (5.98, 8.15, 10.3, 12.4)
DECK_TOP = L.QUAY_Z
MOORING = Vector((-1.12, 5.84, DECK_TOP + 0.42))     # bollard beside the net rail


def structure(M, coll, rng):
    B = C.Builder(31)
    end = M["endgrain"]
    y = L.QUAY_Y0 + 0.11
    while y < L.QUAY_Y1 - 0.05:
        w = rng.uniform(0.19, 0.255)
        x1 = L.QUAY_X1 + rng.uniform(0.0, 0.13)
        z = DECK_TOP - 0.038 + rng.uniform(-0.007, 0.006)
        joint = rng.choice((None, None, rng.uniform(-3.4, -1.6)))
        spans = [(L.QUAY_X0, x1)] if joint is None else [(L.QUAY_X0, joint), (joint + 0.012, x1)]
        for a, b in spans:
            B.box(((a + b) / 2, y + w / 2 - 0.11, z), (b - a, w - 0.014, 0.075), M["deck"], jitter=0.006,
                  endmat=end, end_axis=0, rot=Matrix.Rotation(rng.uniform(-0.002, 0.002), 3, "Z"))
            for nx in PILE_X:
                if a < nx < b:
                    for dy in (-0.05, 0.05):
                        B.cylinder((nx, y + w / 2 - 0.11 + dy, z + 0.036), (nx, y + w / 2 - 0.11 + dy, z + 0.043),
                                   0.012, M["iron"], seg=6)
        y += w
    for x in PILE_X:
        B.beam((x, L.QUAY_Y0 + 0.05, DECK_TOP - 0.18), (x, L.QUAY_Y1 - 0.02, DECK_TOP - 0.18), 0.17, 0.2,
               M["piling"], end)
    for y in PILE_Y:
        B.beam((L.QUAY_X0, y, DECK_TOP - 0.37), (L.QUAY_X1 + 0.2, y, DECK_TOP - 0.37), 0.18, 0.19, M["piling"], end)
    # fender along the river face
    B.beam((L.QUAY_X1 + 0.09, L.QUAY_Y0 + 0.1, 0.62), (L.QUAY_X1 + 0.09, L.QUAY_Y1, 0.62), 0.09, 0.17,
           M["piling"], end)
    for i, x in enumerate(PILE_X):
        for j, y in enumerate(PILE_Y):
            top = DECK_TOP - 0.42
            mooring = x == PILE_X[-1] or (y == PILE_Y[0] and x == PILE_X[1])
            r = 0.14 + rng.uniform(-0.014, 0.018)
            B.cylinder((x + rng.uniform(-0.04, 0.04), y + rng.uniform(-0.03, 0.03), L.BED_Z), (x, y, top), r * 1.12,
                       M["piling"], r1=r, seg=14, endmat=end, wobble=0.07)
            if x == PILE_X[-1]:
                h = DECK_TOP + rng.uniform(0.3, 0.5)
                px = x + 0.24
                B.cylinder((px + 0.03, y, L.BED_Z), (px, y, h), r * 1.02, M["piling"], r1=r * 0.9, seg=14,
                           endmat=end, wobble=0.06)
                B.cylinder((px, y, h - 0.13), (px, y, h - 0.07), r * 0.95, M["iron"], seg=16, cap=False)
    # bracing, mostly where the camera sees it
    for x in (PILE_X[-1], PILE_X[1]):
        for a, b in zip(PILE_Y, PILE_Y[1:]):
            flip = (a > 7) ^ (x < -1)
            z0, z1 = (0.05, 0.6) if not flip else (0.6, 0.05)
            B.beam((x + 0.12, a, z0), (x + 0.12, b, z1), 0.1, 0.07, M["piling"], end)
    for a, b in zip(PILE_X, PILE_X[1:]):
        B.beam((a, PILE_Y[0] - 0.13, 0.06), (b, PILE_Y[0] - 0.13, 0.58), 0.1, 0.07, M["piling"], end)
    B.object("quay_deck_and_pilings", coll)


def net_rail(M, coll, rng):
    B = C.Builder(32)
    end = M["endgrain"]
    x0, x1, y = -3.38, -1.5, 5.9
    for x in (x0, (x0 + x1) / 2, x1):
        B.beam((x, y, DECK_TOP - 0.3), (x, y, DECK_TOP + 0.93), 0.09, 0.09, M["oak_warm"], end, up=(0, 1, 0))
    B.beam((x0 - 0.14, y, DECK_TOP + 0.94), (x1 + 0.14, y, DECK_TOP + 0.96), 0.085, 0.075, M["oak_warm"], end)
    B.object("net_rail", coll)

    N = C.Builder(33)
    # the drape: (y, z) from the seaward hem, over the rail, down the back
    keys = [(5.60, 0.56), (5.70, 0.92), (5.79, 1.22), (5.83, 1.70), (5.86, 1.99), (5.91, 2.025), (5.96, 1.98),
            (6.02, 1.62), (6.13, 1.30)]
    path = P.catmull([(0, a, b) for a, b in keys], 10)
    cum = [0.0]
    for a, b in zip(path, path[1:]):
        cum.append(cum[-1] + (b - a).length)
    total = cum[-1]
    width = (x1 - x0) - 0.06

    def at(u, s):
        d = max(0.0, min(1.0, s / total))
        for i in range(len(path) - 1):
            if cum[i + 1] >= d * total:
                f = (d * total - cum[i]) / max(1e-6, cum[i + 1] - cum[i])
                p = path[i].lerp(path[i + 1], f)
                break
        else:
            p = path[-1]
        crest = math.exp(-((d - 0.6) / 0.13) ** 2)          # held tight where it crosses the rail
        loose = 1 - crest
        fold = math.sin(u * 14.0 + 2.0 * math.sin(d * 5)) * 0.055 + math.sin(u * 31 + d * 9) * 0.018
        z = p.z - 0.09 * abs(math.sin(u * math.pi * 2.0)) * (1 - d) * (d < 0.5) + 0.02 * math.sin(u * 23) * loose
        return Vector((x0 + 0.03 + u * width + 0.03 * math.sin(d * 8 + u * 9) * loose, p.y + fold * loose, z))

    spacing = 0.105
    aspect = width
    k = -total
    while k < aspect:
        for sgn in (1, -1):
            pts = []
            n = int(total / 0.045)
            for i in range(n + 1):
                s = total * i / n
                u_m = k + s if sgn > 0 else (width - k) - s
                if 0.0 <= u_m <= width:
                    pts.append(at(u_m / width, s))
                elif pts:
                    break
            if len(pts) > 2:
                P.sweep(N, pts, 0.0045, M["net"], seg=4, cap=False)
        k += spacing
    for s in (0.004, total - 0.004):
        P.sweep(N, [at(i / 60, s) for i in range(61)], 0.011, M["rope"], seg=6)
    for u in (0.0, 1.0):
        P.sweep(N, [at(u, total * i / 60) for i in range(61)], 0.008, M["rope"], seg=5)
    for i in range(9):
        p = at(0.06 + i * 0.11, 0.02)
        N.lathe(p, [(0.004, -0.045), (0.032, -0.02), (0.032, 0.02), (0.004, 0.045)], M["oak_warm"], seg=8)
    N.object("fishing_net", coll)


def dressing(M, coll, rng):
    stand = [P.sack_mesh(f"sack_stand_{i}", M, 40 + i, height=rng.uniform(0.82, 0.94), radius=rng.uniform(0.26, 0.29))
             for i in range(3)]
    full = [P.sack_mesh(f"sack_lying_{i}", M, 50 + i, height=0.9, radius=0.25, slump=0.2) for i in range(2)]
    z = DECK_TOP
    # standing sacks by the door
    for i, (x, y, yaw) in enumerate([(-4.38, 6.42, 0.3), (-3.84, 6.36, -0.5), (-4.36, 6.98, 1.2), (-3.42, 6.78, 0.9),
                                     (-3.2, 6.3, 2.4)]):
        P.place(coll, stand[i % 3], f"flour_sack_{i}", (x, y, z), (0, 0, yaw), 1.0 if i < 3 else 0.94)
    # a stack of lying sacks north of the door
    stack = [(-2.7, 9.2, 0.0), (-2.7, 9.74, 0.0), (-2.72, 10.28, 0.0), (-2.7, 9.47, 0.34), (-2.72, 10.0, 0.34),
             (-2.7, 9.74, 0.66)]
    for i, (x, y, dz) in enumerate(stack):
        P.place(coll, full[i % 2], f"flour_stack_{i}", (x - 0.45 + rng.uniform(-0.05, 0.05), y, z + 0.2 + dz),
                (math.radians(90) * (1 if i % 2 else -1) * 0.0, math.radians(90), rng.uniform(-0.12, 0.12)),
                (0.82, 1.08, 1.0))
    barrels = [P.barrel_mesh(f"barrel_{i}", M, 60 + i) for i in range(3)]
    for i, (x, y, s) in enumerate([(-4.36, 9.12, 1.0), (-4.34, 9.83, 0.94), (-3.7, 9.42, 0.88), (-4.35, 10.6, 0.82),
                                   (-0.62, 11.55, 0.95)]):
        P.place(coll, barrels[i % 3], f"quay_barrel_{i}", (x, y, z), (0, 0, rng.uniform(0, 6)), s)
    # one barrel on its side, chocked
    P.place(coll, barrels[1], "quay_barrel_lying", (-2.1, 11.55, z + 0.31), (math.radians(90), 0, math.radians(68)),
            0.86)

    B = C.Builder(34)
    P.crate(B, M, (-0.95, 10.9, z + 0.22), (0.66, 0.5, 0.44), 0.25, rng)
    P.crate(B, M, (-0.9, 10.92, z + 0.62), (0.5, 0.42, 0.34), -0.2, rng)
    for dx in (-0.2, 0.2):
        B.beam((-2.1 + dx - 0.18, 11.55 + dx * 0.4, z + 0.02), (-2.1 + dx + 0.02, 11.55 + dx * 0.4, z + 0.16), 0.1, 0.07,
               M["oak_warm"], M["endgrain"])
    # handcart half loaded
    cx, cy = -1.75, 7.75
    for sx in (-1, 1):
        P.cart_wheel(B, M, (cx + sx * 0.48, cy, z + 0.36), 0.0, 0.32, rng)
        B.beam((cx + sx * 0.33, cy - 0.75, z + 0.48), (cx + sx * 0.33, cy + 1.25, z + 0.56), 0.07, 0.09, M["oak_warm"],
               M["endgrain"])
    B.cylinder((cx - 0.55, cy, z + 0.36), (cx + 0.55, cy, z + 0.36), 0.04, M["iron"], seg=8)
    for k in range(7):
        y = cy - 0.7 + k * 0.2
        B.box((cx, y, z + 0.545 + (y - cy) * 0.04), (0.74, 0.17, 0.035), M["deck"], jitter=0.004, endmat=M["endgrain"],
              end_axis=0)
    B.beam((cx - 0.3, cy + 0.85, z), (cx - 0.3, cy + 0.85, z + 0.52), 0.06, 0.06, M["oak_warm"], M["endgrain"])
    B.beam((cx + 0.3, cy + 0.85, z), (cx + 0.3, cy + 0.85, z + 0.52), 0.06, 0.06, M["oak_warm"], M["endgrain"])
    P.place(coll, full[0], "cart_sack_a", (cx - 0.43, cy - 0.38, z + 0.76), (0, math.radians(90), 0.05), (0.72, 0.95, 0.95))
    P.place(coll, full[1], "cart_sack_b", (cx - 0.42, cy + 0.08, z + 0.78), (0, math.radians(90), -0.08), (0.7, 0.9, 0.95))
    P.coil(B, (-0.55, 6.55, z), M["rope"], 0.27, 0.024, 4, rng)
    P.coil(B, (-0.6, 12.05, z), M["rope"], 0.2, 0.02, 3, rng)
    # shovel and broom against the wall
    B.beam((-4.45, 8.95, z + 0.02), (-4.74, 9.05, z + 1.25), 0.035, 0.035, M["oak_warm"], M["endgrain"])
    B.box((-4.43, 8.945, z + 0.15), (0.03, 0.24, 0.3), M["oak_warm"], rot=Matrix.Rotation(-0.23, 3, "Y"))
    B.beam((-4.42, 8.72, z + 0.28), (-4.75, 8.78, z + 1.42), 0.03, 0.03, M["oak_warm"], M["endgrain"])
    for k in range(60):
        a = Vector((-4.42 + rng.uniform(-0.03, 0.03), 8.72 + rng.uniform(-0.05, 0.05), z + 0.3))
        P.sweep(B, [a, a + Vector((rng.uniform(-0.02, 0.1), rng.uniform(-0.06, 0.06), -0.28))], 0.004, M["rope"], seg=4)
    # tally board and lantern beside the door
    B.box((-4.76, 8.92, z + 1.55), (0.03, 0.34, 0.46), M["oak_frame"], jitter=0.004)
    for k in range(14):
        B.box((-4.74, 8.8 + (k % 5) * 0.05, z + 1.68 - (k // 5) * 0.11), (0.004, 0.006, 0.07), M["flour"])
    B.beam((-4.8, 6.98, z + 2.18), (-4.42, 6.98, z + 2.18), 0.035, 0.035, M["iron"])
    B.beam((-4.8, 6.98, z + 1.92), (-4.52, 6.98, z + 2.18), 0.025, 0.025, M["iron"])
    P.lantern(B, M, (-4.46, 6.98, z + 2.17), 0.3)
    # mooring bollard and hitch
    bx, by = MOORING.x, MOORING.y
    B.cylinder((bx, by, z - 0.5), (bx, by, z + 0.58), 0.115, M["piling"], r1=0.1, seg=14, endmat=M["endgrain"], wobble=0.05)
    B.cylinder((bx, by, z + 0.5), (bx, by, z + 0.55), 0.112, M["iron"], seg=18, cap=False)
    turns = [(bx + 0.128 * math.cos(a / 5), by + 0.128 * math.sin(a / 5), MOORING.z - 0.07 + a * 0.0011)
             for a in range(0, 128)]
    P.sweep(B, turns, 0.026, M["rope"], seg=6)
    B.object("quay_dressing", coll)

    # spilled flour
    F = C.Builder(35)
    for cx_, cy_, r in ((-3.62, 6.72, 0.34), (-2.2, 9.0, 0.22), (-4.1, 7.55, 0.2)):
        pts = []
        for k in range(28):
            a = 2 * math.pi * k / 28
            rr = r * rng.uniform(0.45, 1.25)
            pts.append((cx_ + rr * math.cos(a), cy_ + rr * math.sin(a), z + 0.004))
        for p, q in zip(pts, pts[1:] + pts[:1]):
            F.poly([(cx_, cy_, z + 0.012), p, q], M["flour"])
        for _ in range(130):
            a, d = rng.uniform(0, 6.28), abs(rng.gauss(0, r * 0.8))
            s = rng.uniform(0.006, 0.02)
            p = Vector((cx_ + d * math.cos(a), cy_ + d * math.sin(a), z + 0.006))
            F.poly([p + Vector((-s, 0, 0)), p + Vector((0, -s, 0)), p + Vector((s, 0, 0)), p + Vector((0, s, 0))],
                   M["flour"])
    F.object("spilled_flour", coll)
    return stand


def hoist_load(M, coll, rng, hoist, sack):
    """A sack on the hoist rope, swinging a little under the pulley."""
    pivot = C.empty("hoist_pivot", hoist, coll)
    B = C.Builder(36)
    px, py, pz = hoist
    knot = Vector((px + 0.17, py, 2.34 + 0.98))
    P.twisted_rope(B, [(px + 0.17, py, pz), knot], 0.027, M["rope"])
    for dx, dy in ((0.14, 0.0), (-0.14, 0.0), (0.0, 0.13), (0.0, -0.13)):
        P.sweep(B, P.catmull([knot, knot + Vector((dx, dy, -0.28)), knot + Vector((dx * 1.9, dy * 1.9, -0.55)),
                              knot + Vector((dx * 1.9, dy * 1.9, -0.92))], 8), 0.017, M["rope"], seg=5)
    ropes = B.object("hoist_rope", coll)
    load = P.place(coll, sack, "hoist_sack", (knot.x, knot.y, 2.34), (0, 0, 0.7))
    fall = C.Builder(37)
    P.twisted_rope(fall, [(px - 0.17, py, pz), (px - 0.42, py, 3.6), (px - 0.55, py + 0.02, 2.2)], 0.024, M["rope"])
    fall.object("hoist_fall", coll)
    for o in (ropes, load):
        C.parent_keep(o, pivot)
    for f in range(1, L.FRAMES + 1, 2):
        t = (f - 1) / L.FPS
        g = L.gust(t, 0.2)
        pivot.rotation_euler = (math.radians(1.1 * math.sin(t * 2.2) - 2.4 * g), math.radians(0.8 * math.sin(t * 2.2 + 1.9) - 2.0 * g), 0)
        pivot.keyframe_insert("rotation_euler", frame=f)


def build(M, parent, hoist):
    rng = random.Random(4321)
    coll = C.collection("Quay", parent)
    structure(M, coll, rng)
    net_rail(M, coll, rng)
    sacks = dressing(M, coll, rng)
    hoist_load(M, coll, rng, hoist, sacks[1])
