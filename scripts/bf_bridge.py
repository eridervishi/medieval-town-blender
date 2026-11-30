"""Three-arched stone bridge with cutwaters, voussoirs, parapets and a cobbled deck."""
import math
import random

import bpy
from mathutils import Matrix, Vector

import bf_arch as A
import bf_common as C
import bf_layout as L

A0 = Vector((*L.BRIDGE_A, 0.0))
B0 = Vector((*L.BRIDGE_B, 0.0))
LENGTH = (B0 - A0).length
ALONG = (B0 - A0) / LENGTH
UPSTREAM = Vector((ALONG.y, -ALONG.x, 0.0))      # the face toward the camera
HALF_W = L.BRIDGE_W / 2
PIER_S = [f * LENGTH for f in L.BRIDGE_PIERS]
PIER_HALF = 0.9
SPRING_Z = 0.32


def deck(s):
    f = min(1.0, max(0.0, s / LENGTH))
    return L.BRIDGE_END_Z + (L.BRIDGE_CROWN_Z - L.BRIDGE_END_Z) * math.sin(math.pi * f) ** 0.9


def p(s, w, z):
    """`s` along the bridge from the left bank, `w` toward the upstream face."""
    return A0 + ALONG * s + UPSTREAM * w + Vector((0, 0, z))


def arches():
    return [(0.9, PIER_S[0] - PIER_HALF), (PIER_S[0] + PIER_HALF, PIER_S[1] - PIER_HALF),
            (PIER_S[1] + PIER_HALF, LENGTH - 0.9)]


def intrados(s):
    for a, b in arches():
        if a <= s <= b:
            mid, half = (a + b) / 2, (b - a) / 2
            rise = deck(mid) - 0.62 - SPRING_Z
            return SPRING_Z + rise * math.sqrt(max(0.0, 1 - ((s - mid) / half) ** 2))
    return None


def build(M, parent):
    rng = random.Random(77)
    coll = C.collection("Bridge", parent)
    B = C.Builder(70)
    stone = M["bridge_stone"]
    samples = set([-4.0, LENGTH + 0.2, 0.0, LENGTH])
    for a, b in arches():
        for i in range(25):
            samples.add(a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * i / 24)))
    s = -4.0
    while s < LENGTH:
        samples.add(round(s, 3))
        s += 0.8
    samples = sorted(samples)

    for sa, sb in zip(samples, samples[1:]):
        if sb - sa < 1e-3:
            continue
        mid = (sa + sb) / 2
        arch = intrados(mid) is not None
        za = intrados(max(sa, 0)) if arch else None
        zb = intrados(sb) if arch else None
        base = -1.75
        lo_a = za if za is not None else (SPRING_Z if arch else base)
        lo_b = zb if zb is not None else (SPRING_Z if arch else base)
        top_a, top_b = deck(sa) - 0.02, deck(sb) - 0.02
        for side in (1, -1):
            quad = [p(sa, side * HALF_W, lo_a), p(sb, side * HALF_W, lo_b), p(sb, side * HALF_W, top_b),
                    p(sa, side * HALF_W, top_a)]
            uv = [(sa, lo_a), (sb, lo_b), (sb, top_b), (sa, top_a)]
            if side < 0:
                quad, uv = quad[::-1], uv[::-1]
            B.add(quad, [[0, 1, 2, 3]], [uv], stone)
        if arch:      # barrel vault
            quad = [p(sa, HALF_W, lo_a), p(sa, -HALF_W, lo_a), p(sb, -HALF_W, lo_b), p(sb, HALF_W, lo_b)]
            B.add(quad, [[0, 1, 2, 3]], [[(sa, 0), (sa, 3.8), (sb, 3.8), (sb, 0)]], stone)
        # deck surface and the parapets with their coping
        B.add([p(sa, HALF_W, deck(sa)), p(sb, HALF_W, deck(sb)), p(sb, -HALF_W, deck(sb)), p(sa, -HALF_W, deck(sa))],
              [[0, 1, 2, 3]], [[(sa, 0), (sb, 0), (sb, L.BRIDGE_W), (sa, L.BRIDGE_W)]], M["cobble"])

    # jambs where the vaults meet piers and abutments
    for a, b in arches():
        for s in (a, b):
            B.poly([p(s, HALF_W, -1.75), p(s, -HALF_W, -1.75), p(s, -HALF_W, SPRING_Z), p(s, HALF_W, SPRING_Z)], stone)

    def run(side):
        return (A.Face(p(0, side * HALF_W, 0), ALONG if side > 0 else -ALONG, UPSTREAM * side))

    # voussoirs ringing each arch, on both faces
    for a, b in arches():
        mid, half = (a + b) / 2, (b - a) / 2
        rise = deck(mid) - 0.62 - SPRING_Z
        n = 23
        for k in range(n):
            t0 = math.pi * (k + 0.03) / n
            t1 = math.pi * (k + 0.97) / n

            def pt(t, grow):
                return (mid - (half + grow) * math.cos(t), SPRING_Z + (rise + grow) * math.sin(t))

            depth = 0.40 + rng.uniform(-0.03, 0.05)
            pts = [pt(t0, -0.02), pt(t1, -0.02), pt(t1, depth), pt(t0, depth)]
            for side in (1, -1):
                proud = 0.09 + rng.uniform(-0.015, 0.02)
                front = [p(s, side * (HALF_W + proud), z) for s, z in pts]
                back = [p(s, side * (HALF_W - 0.05), z) for s, z in pts]
                B.tone = rng.random()
                B.poly(front if side > 0 else front[::-1], M["lime_block"])
                for i in range(4):
                    j = (i + 1) % 4
                    quad = [front[i], back[i], back[j], front[j]]
                    B.poly(quad if side > 0 else quad[::-1], M["lime_block"])
    B.tone = 0.5

    # string course, parapet and coping
    s = -4.0
    while s < LENGTH + 0.1:
        s2 = min(LENGTH + 0.2, s + rng.uniform(0.7, 1.15))
        for side in (1, -1):
            for dz, h, w, off, mat in ((0.0, 0.16, 0.22, 0.04, M["lime_block"]), (0.44, 0.72, 0.30, -0.10, stone),
                                       (0.86, 0.15, 0.46, -0.10, M["lime_block"])):
                a_ = p(s + 0.008, side * (HALF_W + off), deck(s) + dz)
                b_ = p(s2 - 0.008, side * (HALF_W + off), deck(s2) + dz)
                B.tone = rng.random()
                B.beam(a_, b_, w, h, mat, jitter=0.012)
        s = s2
    B.tone = 0.5

    # piers with pointed cutwaters upstream and refuge turrets above
    for s in PIER_S:
        for side in (1, -1):
            reach = 1.5 if side > 0 else 0.8
            base = [p(s - PIER_HALF - 0.12, side * HALF_W, -1.75), p(s, side * (HALF_W + reach), -1.75),
                    p(s + PIER_HALF + 0.12, side * HALF_W, -1.75)]
            top = [v + Vector((0, 0, 3.0)) for v in base]
            apex = p(s, side * (HALF_W + 0.02), 2.35)
            for i in range(2):
                quad = [base[i], base[i + 1], top[i + 1], top[i]]
                B.poly(quad[::-1] if side > 0 else quad, stone)
                tri = [top[i], top[i + 1], apex]
                B.poly(tri[::-1] if side > 0 else tri, M["lime_block"])
        # dressed quoin stones up the cutwater nose
        z = -0.6
        k = 0
        while z < 1.2:
            h = rng.uniform(0.28, 0.36)
            nose = p(s, HALF_W + 1.5, z + h / 2)
            B.tone = rng.random()
            for sgn in (-1, 1):
                end = p(s + sgn * (PIER_HALF + 0.12), HALF_W, z + h / 2)
                d = (end - nose).normalized()
                ln = 0.55 if (k + (sgn > 0)) % 2 else 0.35
                B.beam(nose - d * 0.04, nose + d * ln, 0.14, h - 0.03, M["stone_block"], up=(0, 0, 1), jitter=0.016)
            z += h
            k += 1
    B.tone = 0.5

    # wooden fender piles guarding the cutwaters
    for s in PIER_S:
        for ds, w in ((-0.5, 1.25), (0.5, 1.25), (0.0, 1.72)):
            q = p(s + ds, HALF_W + w, 0)
            B.cylinder((q.x, q.y, L.BED_Z), (q.x + rng.uniform(-0.04, 0.04), q.y, 0.55 + rng.uniform(-0.1, 0.2)), 0.12,
                       M["piling"], r1=0.1, seg=9, endmat=M["endgrain"], wobble=0.08)
    B.object("stone_bridge", coll)

    # hanging team banner over the middle arch
    flags = C.Builder(71)
    a, b = arches()[1]
    mid = (a + b) / 2
    flags.cylinder(p(mid - 0.62, HALF_W + 0.28, deck(mid) + 0.9), p(mid + 0.62, HALF_W + 0.28, deck(mid) + 0.9), 0.035,
                   M["oak_warm"], seg=8)

    def banner(u, v):
        z = deck(mid) + 0.87 - v * (1.45 - 0.28 * (1 - abs(u - 0.5) * 2) * (v > 0.99))
        z = deck(mid) + 0.87 - v * 1.45 + (v ** 6) * 0.3 * (1 - abs(u - 0.5) * 2)
        return p(mid + (u - 0.5) * 1.1, HALF_W + 0.30 + 0.03 * math.sin(u * 9) * v, z)

    flags.object("bridge_banner_rod", coll)
    import bf_town
    bf_town.cloth_panel(coll, "bridge_banner", banner, 14, 22, M["team_blue"], delay=L.GUST_DELAY["pennant"],
                        free=lambda u, v: v ** 1.3, wave=lambda u, v: v * 5.0 + u * 2.0,
                        lift=tuple(UPSTREAM * 0.10 + Vector((0.18, 0.1, 0.04))), ripple=tuple(UPSTREAM * 0.07), rate=7.0)
    bf_town.fleur(coll, M, "bridge_banner_lily", lambda u, v: banner(0.5 + u, 0.42 + v) + UPSTREAM * 0.012, 0.34,
                  delay=L.GUST_DELAY["pennant"], free=lambda u, v: v ** 1.3, wave=lambda u, v: v * 5.0 + u * 2.0,
                  lift=tuple(UPSTREAM * 0.10 + Vector((0.18, 0.1, 0.04))), ripple=tuple(UPSTREAM * 0.07), rate=7.0,
                  base_v=0.42)
