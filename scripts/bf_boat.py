"""The moored wherry: clinker hull, loosely reefed linen sail and the mooring line."""
import math
import random

import bpy
from mathutils import Matrix, Vector, noise

import bf_common as C
import bf_layout as L
import bf_props as P
import bf_quay as Q

HALF_L = L.BOAT_LEN / 2
HALF_B = L.BOAT_BEAM / 2
MAST_Y = -0.85
YARD_Z = 3.82
REEF_Z = 2.36
FOOT_Z = 1.42
YARD_YAW = math.radians(-28)


def half_beam(t):
    """t: 0 at the bow (-y), 1 at the stern."""
    if t < 0.55:
        return HALF_B * max(0.02, math.sin(math.pi / 2 * t / 0.55)) ** 0.72
    return HALF_B * (1 - 0.40 * ((t - 0.55) / 0.45) ** 2)


def sheer(t):
    return 0.40 + 0.30 * (2 * t - 1) ** 2 + 0.14 * max(0.0, (0.25 - t) / 0.25) ** 2


def keel(t):
    return -0.20 + 0.34 * max(0.0, (0.2 - t) / 0.2) ** 2 + 0.12 * max(0.0, (t - 0.82) / 0.18) ** 2


def hull_point(t, s, side, out=0.0):
    b = half_beam(t)
    x = side * (b * math.sin(s * math.pi / 2) ** 0.55 + out)
    z = keel(t) + (sheer(t) - keel(t)) * (1 - math.cos(s * math.pi / 2)) ** 0.85
    return Vector((x, -HALF_L + 2 * HALF_L * t, z))


def inside_waterline(x, y):
    """World (x, y) lies inside the hull at the water surface (used to cut the river mesh)."""
    t = (y - L.BOAT_POS[1] + HALF_L) / (2 * HALF_L)
    if not 0.03 < t < 0.985:
        return False
    # half width of the hull where it meets z = 0
    lo, hi = 0.0, 1.0
    for _ in range(18):
        mid = (lo + hi) / 2
        if hull_point(t, mid, 1).z < 0.0:
            lo = mid
        else:
            hi = mid
    return abs(x - L.BOAT_POS[0]) < hull_point(t, lo, 1).x - 0.02


def hull(M, coll, rng):
    B = C.Builder(41)
    wood, trim, end = M["boat_wood"], M["boat_trim"], M["endgrain"]
    stations = 34
    strakes = 6
    for side in (-1, 1):
        for k in range(strakes):
            s0, s1 = k / strakes, min(1.0, (k + 1) / strakes + 0.045)
            row = rng.randrange(4)
            off = rng.uniform(0, 9)
            outer = [[hull_point(i / stations, s0, side, 0.028), hull_point(i / stations, s1, side, 0.004)]
                     for i in range(stations + 1)]
            inner = [[hull_point(i / stations, s0, side, -0.004), hull_point(i / stations, s1, side, -0.026)]
                     for i in range(stations + 1)]
            for i in range(stations):
                u0, u1 = off + i * 0.17, off + (i + 1) * 0.17
                uv = [(u0, (row + 0.05) / 4), (u1, (row + 0.05) / 4), (u1, (row + 0.95) / 4), (u0, (row + 0.95) / 4)]
                quad = [outer[i][0], outer[i + 1][0], outer[i + 1][1], outer[i][1]]
                q2 = [inner[i][0], inner[i + 1][0], inner[i + 1][1], inner[i][1]]
                if side < 0:
                    B.add(quad[::-1], [[0, 1, 2, 3]], [uv[::-1]], wood, True)
                    B.add(q2, [[0, 1, 2, 3]], [uv], wood, True)
                else:
                    B.add(quad, [[0, 1, 2, 3]], [uv], wood, True)
                    B.add(q2[::-1], [[0, 1, 2, 3]], [uv[::-1]], wood, True)
                for e in (0, 1):
                    B.poly([outer[i][e], outer[i + 1][e], inner[i + 1][e], inner[i][e]], trim)
            # copper rivets along the lap
            for i in range(1, stations, 2):
                p = hull_point(i / stations, s0 + 0.03, side, 0.027)
                B.cylinder(p, p + Vector((side * 0.012, 0, 0)), 0.011, M["bronze"], seg=6)
        # rubbing strake and inwale
        for i in range(stations):
            a, b = hull_point(i / stations, 1.0, side, 0.022), hull_point((i + 1) / stations, 1.0, side, 0.022)
            B.beam(a + Vector((0, 0, 0.012)), b + Vector((0, 0, 0.012)), 0.085, 0.07, trim, end)
            a, b = hull_point(i / stations, 0.84, side, 0.03), hull_point((i + 1) / stations, 0.84, side, 0.03)
            B.beam(a, b, 0.022, 0.045, trim, end)
    # transom
    n = 12
    ring = [hull_point(1.0, i / n, 1, 0.01) for i in range(n + 1)]
    ring += [hull_point(1.0, i / n, -1, 0.01) for i in range(n, 0, -1)]
    B.prism(ring[::-1], (0, 0.07, 0), wood, end)
    B.beam((-half_beam(1) - 0.04, HALF_L + 0.035, sheer(1) + 0.03), (half_beam(1) + 0.04, HALF_L + 0.035, sheer(1) + 0.03),
           0.12, 0.07, trim, end)
    # stem and keel
    stem = [hull_point(0.0, s, 1) * 1.0 for s in (0, 0.25, 0.5, 0.75, 1.0)]
    stem = [Vector((0, -HALF_L - 0.02, keel(0))), Vector((0, -HALF_L - 0.09, 0.28)), Vector((0, -HALF_L - 0.08, 0.6)),
            Vector((0, -HALF_L - 0.03, sheer(0) + 0.2))]
    stem = P.catmull(stem, 6)
    for a, b in zip(stem, stem[1:]):
        B.beam(a, b + (b - a) * 0.08, 0.09, 0.1, trim, end, up=(1, 0, 0))
    for i in range(stations):
        a = Vector((0, -HALF_L + 2 * HALF_L * i / stations, keel(i / stations) - 0.02))
        b = Vector((0, -HALF_L + 2 * HALF_L * (i + 1) / stations, keel((i + 1) / stations) - 0.02))
        B.beam(a, b, 0.07, 0.1, trim, end)
    # frames, floorboards, thwarts
    for k in range(1, 11):
        t = k / 11
        for side in (-1, 1):
            pts = [hull_point(t, s, side, -0.05) for s in (0.15, 0.4, 0.62, 0.82, 0.98)]
            for a, b in zip(pts, pts[1:]):
                B.beam(a, b, 0.055, 0.045, trim, end, up=(0, 1, 0))
    for k in range(-4, 5):
        x = k * 0.145
        t0 = next((i / 60 for i in range(60) if half_beam(i / 60) - 0.1 > abs(x)), 0.3)
        t1 = next((i / 60 for i in range(60, 0, -1) if half_beam(i / 60) - 0.1 > abs(x)), 0.8)
        B.beam((x, -HALF_L + 2 * HALF_L * max(t0, 0.1), 0.055), (x, -HALF_L + 2 * HALF_L * min(t1, 0.95), 0.055),
               0.133, 0.03, M["deck"], end)
    for t in (0.34, 0.56, 0.80):
        y = -HALF_L + 2 * HALF_L * t
        B.beam((-half_beam(t) + 0.01, y, sheer(t) - 0.1), (half_beam(t) - 0.01, y, sheer(t) - 0.1), 0.24, 0.045, trim, end)
        for side in (-1, 1):
            for dy in (-0.1, 0.1):
                p = Vector((side * (half_beam(t) - 0.01), y + dy, sheer(t) + 0.04))
                B.cylinder(p, p + Vector((0, 0, 0.12)), 0.018, trim, seg=7, endmat=end)
    # oars stowed across the thwarts
    for sx, dz in ((-0.34, 0.0), (-0.47, 0.0)):
        a, b = Vector((sx, -0.5, 0.37 + dz)), Vector((sx + 0.08, 2.45, 0.43 + dz))
        B.cylinder(a, b, 0.032, M["oak_warm"], seg=8, endmat=end)
        B.beam(b, b + (b - a).normalized() * 0.62, 0.13, 0.026, M["oak_warm"], end)
    B.cylinder((0, MAST_Y, 0.04), (0, MAST_Y, 4.45), 0.075, M["oak_warm"], r1=0.045, seg=14, endmat=end)
    for z in (0.55, REEF_Z - 0.1, 3.4):
        B.cylinder((0, MAST_Y, z), (0, MAST_Y, z + 0.05), 0.082 - z * 0.006, M["iron"], seg=16, cap=False)
    B.lathe((0, MAST_Y, 4.45), [(0.045, 0), (0.07, 0.04), (0.02, 0.11)], M["oak_warm"], seg=10, closed_top=True)
    # standing rigging
    head = Vector((0, MAST_Y, 4.38))
    for target in (hull_point(0.46, 1.0, 1, 0.02), hull_point(0.46, 1.0, -1, 0.02), Vector((0, -HALF_L - 0.04, sheer(0) + 0.18)),
                   hull_point(0.97, 1.0, 1, -0.05)):
        P.sweep(B, P.sag(head, target, 0.015, 20), 0.008, M["rope"], seg=5)
    P.coil(B, (0.12, -1.75, 0.075), M["rope"], 0.19, 0.016, 4, rng)
    P.crate(B, M, (0.22, 1.9, 0.26), (0.46, 0.42, 0.36), 0.12, rng)
    return B.object("wherry_hull", coll)


def yard_axes():
    across = Matrix.Rotation(YARD_YAW, 3, "Z") @ Vector((1, 0, 0))
    down = Matrix.Rotation(YARD_YAW, 3, "Z") @ Vector((0, 1, 0))        # downwind normal of the sail
    return across, down


def upper_sail(u, v):
    """u across the yard, v from yard (0) down to the reef band (1)."""
    across, down = yard_axes()
    w = 1.92 - 0.1 * v
    x = (u - 0.5) * w
    belly = 0.17 * math.sin(math.pi * u) ** 0.8 * math.sin(math.pi * min(1.0, v * 0.92)) ** 0.9
    crease = 0.012 * math.sin(u * w / 0.4 * math.pi * 2) + 0.022 * noise.noise(Vector((u * 5, v * 6, 2.2)))
    z = YARD_Z - 0.05 - (YARD_Z - 0.05 - REEF_Z) * v - 0.05 * math.sin(math.pi * u) * (1 - v) * v * 4
    return Vector((0, MAST_Y, z)) + across * x + down * (0.1 + belly + crease)


def foot_flap(u, v, lift=0.0, ra=0.0, rb=0.0):
    """The loose foot below the reef: v from the reef (0) to the free edge (1)."""
    across, down = yard_axes()
    w = 1.82 + 0.1 * v
    x = (u - 0.5) * w
    drop = (REEF_Z - FOOT_Z) * (1.0 + 0.1 * math.sin(u * 7.3) - 0.14 * math.sin(math.pi * u) ** 2 + 0.04 * math.sin(u * 23))
    fold = 0.085 * v * math.sin(u * 15.0 + 1.3 * math.sin(v * 3)) + 0.035 * noise.noise(Vector((u * 7, v * 5, 9.1))) * v
    # the wind swings the free cloth up and downwind; the corners lead, the middle trails
    amount = lift * v ** 1.25 * (0.75 + 0.45 * abs(u - 0.45) * 2 + 0.18 * math.sin(u * 5.2))
    angle = min(1.35, amount * 1.12)
    d = drop * v
    out = math.sin(angle) * d
    z = REEF_Z - 0.04 - math.cos(angle) * d
    wave = (math.sin(u * 8.0 + v * 5.5) * ra + math.cos(u * 8.0 + v * 5.5) * rb) * v ** 1.1 * 0.14
    return Vector((0, MAST_Y, z)) + across * (x + 0.06 * lift * v) + down * (0.11 + fold + out + wave)


def keyed_shapes(obj, variants):
    """Add shape keys {name: [coords]} on top of the current mesh."""
    obj.shape_key_add(name="Basis", from_mix=False)
    keys = {}
    for name, coords in variants.items():
        sk = obj.shape_key_add(name=name, from_mix=False)
        flat = [c for v in coords for c in v]
        sk.data.foreach_set("co", flat)
        sk.slider_min, sk.slider_max = -2.0, 2.0
        keys[name] = sk
    return keys


def wind_state(t):
    """Weights for the lift and the two travelling ripple shapes at time t."""
    g = L.gust(t, L.GUST_DELAY["quay"])
    breeze = 0.055 + 0.025 * math.sin(t * 1.7) + 0.015 * math.sin(t * 4.1 + 1.0)
    lift = breeze + 0.92 * g
    amp = 0.12 + 0.8 * g
    phase = 2 * math.pi * (1.25 * t + 0.18 * math.sin(t * 1.1))
    return lift, amp * math.sin(phase), amp * math.cos(phase), g


def _sail_mesh(name, M, nu, nv, fn, mat):
    B = C.Builder(43)
    B.grid(fn, nu, nv, mat, uv_scale=(1.9, 1.4))
    return B.mesh(name)


def sail(M, coll, rng):
    parts = []
    across, down = yard_axes()
    # yard
    B = C.Builder(44)
    c = Vector((0, MAST_Y, YARD_Z)) + down * 0.09
    B.cylinder(c - across * 1.12, c, 0.032, M["oak_warm"], r1=0.052, seg=10, endmat=M["endgrain"])
    B.cylinder(c, c + across * 1.12, 0.052, M["oak_warm"], r1=0.032, seg=10, endmat=M["endgrain"])
    P.sweep(B, [(0, MAST_Y, 4.38), c + Vector((0, 0, 0.05))], 0.01, M["rope"])
    for s in (-1.1, 1.1):
        P.sweep(B, P.sag((0, MAST_Y, 4.36), c + across * s + Vector((0, 0, 0.02)), 0.02, 12), 0.007, M["rope"], seg=5)
    # lashings of the head of the sail to the yard
    for i in range(10):
        x = -0.92 + i * 0.205
        p = c + across * x
        ring = [p + Vector((0, 0, 0.06 * math.cos(a))) + down * (0.052 * math.sin(a)) for a in
                [2 * math.pi * k / 12 for k in range(13)]]
        P.sweep(B, ring, 0.008, M["rope"], seg=4, cap=False)
    parts.append(B.object("wherry_yard", coll))

    S = C.Builder(45)
    S.grid(upper_sail, 48, 34, M["linen"], uv_scale=(1.9, 1.45))
    main = S.object("wherry_sail", coll)
    base = [Vector(v) for v in S.verts]
    belly = []
    for i in range(49):
        for j in range(35):
            u, v = i / 48, j / 34
            belly.append(base[i * 35 + j] + down * (0.16 * math.sin(math.pi * u) * math.sin(math.pi * v)))
    main_keys = keyed_shapes(main, {"belly": belly})
    parts.append(main)

    # a mended patch
    Pt = C.Builder(46)
    Pt.grid(lambda u, v: upper_sail(0.62 + 0.16 * u, 0.38 + 0.24 * v) + down * 0.004, 8, 8, M["linen_patch"],
            uv_scale=(0.3, 0.3))
    patch = Pt.object("sail_patch", coll)
    pv = [Vector(v) for v in Pt.verts]
    pb = [pv[i * 9 + j] + down * (0.16 * math.sin(math.pi * (0.62 + 0.16 * i / 8)) * math.sin(math.pi * (0.38 + 0.24 * j / 8)))
          for i in range(9) for j in range(9)]
    patch_keys = keyed_shapes(patch, {"belly": pb})
    parts.append(patch)

    nu, nv = 56, 30
    F = C.Builder(47)
    F.grid(foot_flap, nu, nv, M["linen"], uv_scale=(1.9, 1.0))
    flap = F.object("wherry_sail_foot", coll)

    def shape(**kw):
        return [foot_flap(i / nu, j / nv, **kw) for i in range(nu + 1) for j in range(nv + 1)]

    # lift is nonlinear in angle, so two lift shapes are blended
    flap_keys = keyed_shapes(flap, {"lift_half": shape(lift=0.5), "lift_full": shape(lift=1.0),
                                    "ripple_a": shape(ra=1.0), "ripple_b": shape(rb=1.0)})
    parts.append(flap)
    # roped hem that moves with the free edge
    H = C.Builder(48)

    def hem(**kw):
        before = len(H.verts)
        tmp = C.Builder(49)
        P.sweep(tmp, [foot_flap(i / 90, 1.0, **kw) for i in range(91)], 0.011, M["rope"], seg=6, cap=False)
        return tmp

    h0 = hem()
    h0_obj = h0.object("sail_foot_rope", coll)
    hem_keys = keyed_shapes(h0_obj, {"lift_half": [Vector(v) for v in hem(lift=0.5).verts],
                                     "lift_full": [Vector(v) for v in hem(lift=1.0).verts],
                                     "ripple_a": [Vector(v) for v in hem(ra=1.0).verts],
                                     "ripple_b": [Vector(v) for v in hem(rb=1.0).verts]})
    parts.append(h0_obj)

    # sheets from the two clews to the gunwales: their upper ends follow the cloth
    sheet_objs = []
    for u, side in ((0.0, -1), (1.0, 1)):
        cleat = hull_point(0.70, 1.0, side, -0.02) + Vector((0, 0, 0.06))

        def line(**kw):
            clew = foot_flap(u, 1.0, **kw)
            slack = 0.2 * max(0.0, 1.0 - kw.get("lift", 0.0) * 1.6)
            tmp = C.Builder(50)
            P.sweep(tmp, P.sag(clew, cleat, slack, 22), 0.012, M["rope"], seg=6)
            return tmp

        base_b = line()
        o = base_b.object(f"sheet_{'port' if side < 0 else 'starboard'}", coll)
        keys = keyed_shapes(o, {k: [Vector(v) for v in line(**kw).verts] for k, kw in
                                (("lift_half", dict(lift=0.5)), ("lift_full", dict(lift=1.0)),
                                 ("ripple_a", dict(ra=1.0)), ("ripple_b", dict(rb=1.0)))})
        sheet_objs.append(keys)
        parts.append(o)

    # the reef: a loose roll of gathered cloth, held by short ties that do not move
    R = C.Builder(51)

    def roll(u, v):
        a = v * 2 * math.pi
        centre = foot_flap(u, 0.0) + Vector((0, 0, 0.055))
        tie = min(abs(u - (k + 0.5) / 6) for k in range(6))
        r = 0.052 + 0.052 * min(1.0, tie * 12) + 0.02 * noise.noise(Vector((u * 11, a * 1.5, 4.0)))
        r *= 1.0 + 0.16 * math.sin(a * 3 + u * 19)
        sag_ = Vector((0, 0, -0.045 * min(1.0, tie * 10)))
        return centre + sag_ + down * (math.cos(a) * r - 0.01) + Vector((0, 0, math.sin(a) * r * 1.15))

    R.grid(roll, 110, 18, M["linen"], uv_scale=(1.9, 0.5))
    parts.append(R.object("sail_reef_roll", coll))
    T = C.Builder(52)
    for k in range(6):
        u = (k + 0.5) / 6
        centre = foot_flap(u, 0.0) + Vector((0, 0, 0.055)) - down * 0.01
        for off in (-0.006, 0.012):
            ring = [centre + across * off + down * (math.cos(a) * 0.068) + Vector((0, 0, math.sin(a) * 0.076))
                    for a in [2 * math.pi * i / 18 for i in range(19)]]
            P.sweep(T, ring, 0.0095, M["rope"], seg=5, cap=False)
        knot = centre + down * 0.07
        for dx, ln in ((-0.03, 0.2), (0.045, 0.16)):
            P.sweep(T, P.catmull([knot, knot + down * 0.04 + across * dx * 0.5 + Vector((0, 0, -0.07)),
                                  knot + down * 0.05 + across * dx + Vector((0, 0, -ln))], 6), 0.0085, M["rope"], seg=5)
    parts.append(T.object("sail_reef_ties", coll))

    # bake the gust into shape-key curves so the file plays without scripts
    all_flaps = [flap_keys, hem_keys, *sheet_objs]
    for f in range(1, L.FRAMES + 1):
        t = (f - 1) / L.FPS
        lift, ra, rb, g = wind_state(t)
        lift = max(0.0, min(1.15, lift))
        half = max(0.0, 1 - abs(lift - 0.5) / 0.5) if lift < 1.0 else 0.0
        full = max(0.0, (lift - 0.5) / 0.5)
        for keys in all_flaps:
            for name, val in (("lift_half", half), ("lift_full", full), ("ripple_a", ra), ("ripple_b", rb)):
                keys[name].value = val
                keys[name].keyframe_insert("value", frame=f)
        for keys in (main_keys, patch_keys):
            keys["belly"].value = -0.15 + 1.0 * g + 0.1 * math.sin(t * 2.3)
            keys["belly"].keyframe_insert("value", frame=f)
    return parts


def mooring(M, coll, rng, boat_root):
    """Bow line down from the quay bollard, with its lower end carried by the boat."""
    bow_world = Vector(L.BOAT_POS) + Vector((-0.12, -HALF_L + 0.34, sheer(0.06) + 0.07))
    top = Q.MOORING + Vector((0.06, -0.12, 0.0))
    path = P.sag(top, bow_world, 0.46, 48)
    B = C.Builder(53)
    frac = P.twisted_rope(B, path, 0.034, M["rope"])
    P.sweep(B, [bow_world + Vector((0.12 * math.cos(a / 3), 0.07 * math.sin(a / 3), -0.02 + a * 0.0006))
                for a in range(0, 48)], 0.016, M["rope"], seg=6)
    frac += [1.0] * (len(B.verts) - len(frac))
    rope = B.object("mooring_line", coll)
    end = C.empty("mooring_boat_end", bow_world, coll, 0.1)
    C.parent_keep(end, boat_root)
    group = rope.vertex_groups.new(name="boat_end")
    for i, f in enumerate(frac):
        w = max(0.0, min(1.0, f)) ** 1.4
        if w > 0.01:
            group.add([i], w, "REPLACE")
    hook = rope.modifiers.new("follow_boat", "HOOK")
    hook.object = end
    hook.vertex_group = "boat_end"
    bpy.context.view_layer.update()
    hook.matrix_inverse = end.matrix_world.inverted() @ rope.matrix_world
    hook.falloff_type = "NONE"
    # a second line from the stern to the next pile
    S = C.Builder(54)
    stern = Vector(L.BOAT_POS) + Vector((-half_beam(0.93) - 0.02, HALF_L - 0.4, sheer(0.93) + 0.05))
    pile = Vector((L.QUAY_X1 + 0.09, Q.PILE_Y[2] - 0.0, L.QUAY_Z + 0.15))
    P.twisted_rope(S, P.sag(pile, stern, 0.3, 30), 0.018, M["rope"])
    S.object("stern_line", coll)


def build(M, parent):
    rng = random.Random(99)
    coll = C.collection("Wherry", parent)
    root = C.empty("wherry_root", L.BOAT_POS, coll, 0.8)
    parts = [hull(M, coll, rng), *sail(M, coll, rng)]
    for o in parts:
        o.parent = root
    stand = bpy.data.meshes.get("sack_stand_0")
    full = bpy.data.meshes.get("sack_lying_0")
    for i, (mesh, loc, rot, sc) in enumerate((
            (stand, (-0.22, 0.55, 0.07), (0, 0, 0.8), 0.85), (stand, (0.2, 0.75, 0.07), (0.06, 0, 2.2), 0.8),
            (full, (-0.35, 1.28, 0.24), (0, math.radians(90), 0.1), 0.78))):
        o = P.place(coll, mesh, f"wherry_sack_{i}", loc, rot, sc)
        o.parent = root
    for f in range(1, L.FRAMES + 1, 2):
        t = (f - 1) / L.FPS
        g = L.gust(t, 0.15)
        root.location = (L.BOAT_POS[0] + 0.015 * math.sin(t * 0.9), L.BOAT_POS[1] + 0.03 * math.sin(t * 0.7 + 1),
                         0.022 * math.sin(t * 2.4) + 0.008 * math.sin(t * 4.3))
        root.rotation_euler = (math.radians(0.55 * math.sin(t * 1.9 + 0.7)),
                               math.radians(1.2 * math.sin(t * 2.15) + 1.9 * g),
                               math.radians(0.6 * math.sin(t * 0.8)))
        root.keyframe_insert("location", frame=f)
        root.keyframe_insert("rotation_euler", frame=f)
    bpy.context.scene.frame_set(1)
    mooring(M, coll, rng, root)
    return root
