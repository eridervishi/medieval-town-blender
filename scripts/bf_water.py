"""River, flume water, falling sheet, droplets, and the foam and leaves carried downstream."""
import math
import random

import bpy
from mathutils import Euler, Vector, noise

import bf_boat
import bf_common as C
import bf_layout as L
import bf_materials as BM
import bf_mill
import bf_quay
import bf_nodes as N

U = L.FLOW_SPEED
OMEGA = 2 * math.pi * L.WHEEL_RPM / 60.0


def bridge_pier_points():
    a, b = Vector((*L.BRIDGE_A, 0)), Vector((*L.BRIDGE_B, 0))
    return [a.lerp(b, f) for f in L.BRIDGE_PIERS]


def _obstacles():
    """(x, y, radius, wake strength) of things standing in the current."""
    obs = [(p.x, p.y, 1.15, 1.0) for p in bridge_pier_points()]
    for x in bf_quay.PILE_X[-2:]:
        for y in bf_quay.PILE_Y:
            obs.append((x, y, 0.17, 0.35))
    obs += [(bf_quay.PILE_X[-1] + 0.24, y, 0.15, 0.4) for y in bf_quay.PILE_Y]
    obs += [(L.FLUME_X - 0.62, -1.1, 0.13, 0.4), (L.FLUME_X + 0.62, -1.1, 0.13, 0.4)]
    obs.append((L.WHEEL_C[0] + 1.0, L.WHEEL_C[1] - 0.3, 0.45, 0.6))
    return obs


def foam_and_turbulence(x, y):
    foam, turb = 0.0, 0.0
    # tail race: churned from where the paddles go in, trailing away downstream
    cx = L.WHEEL_C[0]
    if y > 0.2:
        centre = cx + max(0.0, y - 4.5) * 0.09
        half = 0.62 + max(0.0, y - 3.5) * 0.16
        across = math.exp(-((x - centre) / half) ** 4)
        along = L.smooth(0.35, 1.35, y) * math.exp(-max(0.0, y - 4.2) / 7.5)
        foam = max(foam, 0.95 * across * along)
        turb = max(turb, across * L.smooth(0.2, 1.2, y) * math.exp(-max(0.0, y - 4.4) / 3.2))
    # ragged lanes shed upstream and carried past the boat and quay
    for lane_x, strength, wobble in ((-1.9, 0.52, 0.55), (0.15, 0.46, 0.35), (2.75, 0.50, 0.45), (7.0, 0.36, 1.0)):
        centre = lane_x + wobble * math.sin(y * 0.31 + lane_x) + 0.25 * math.sin(y * 0.93 + 2 * lane_x)
        foam = max(foam, strength * math.exp(-((x - centre) / 0.42) ** 2) * L.smooth(-30, -12, y) * (1 - L.smooth(34, 55, y)))
    # where the spill from the flume side lands
    d = math.hypot((x - cx) * 0.9, (y - 0.95) * 1.3)
    foam = max(foam, math.exp(-(d / 0.75) ** 4))
    turb = max(turb, 0.8 * math.exp(-(d / 0.7) ** 2))
    for ox, oy, r, strength in _obstacles():
        dx, dy = x - ox, y - oy
        if abs(dx) > r * 6 or dy < -r * 3 or dy > r * 14:
            continue
        dist = math.hypot(dx, dy)
        collar = math.exp(-((dist - r) / (0.12 + r * 0.14)) ** 2) * (1.0 if dy < r * 0.4 else 0.55)
        wake = 0.0
        if dy > 0:
            wake = math.exp(-((abs(dx) - r * (0.75 + dy / (r * 14))) / (0.09 + r * 0.2)) ** 2) * math.exp(-dy / (r * 6))
        foam = max(foam, strength * max(collar * 0.8, wake * 0.75))
        turb = max(turb, strength * 0.35 * math.exp(-(dist / (r * 4)) ** 2))
    # the stem of the moored boat cuts the stream
    bx, by = L.BOAT_POS[0], L.BOAT_POS[1]
    t = (y - (by - L.BOAT_LEN / 2)) / L.BOAT_LEN
    if -0.1 < t < 1.35:
        hb = bf_boat.half_beam(min(1.0, max(0.02, t))) * 0.8 + max(0.0, t - 1.0) * 0.5
        edge = math.exp(-((abs(x - bx) - hb) / 0.09) ** 2)
        foam = max(foam, edge * (0.55 if t < 0.5 else 0.35) * (1.0 if t < 1.0 else math.exp(-(t - 1) * 5)))
    # thin scum line along the banks
    for edge_x in (L.left_edge(y), L.right_edge(y)):
        foam = max(foam, 0.35 * math.exp(-((x - edge_x) / 0.28) ** 2))
    return min(1.0, foam), min(1.0, turb)


def time_group():
    """A single animated clock, in seconds, shared by the water materials."""
    ng = bpy.data.node_groups.get("BF_Time")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("BF_Time", "ShaderNodeTree")
    ng.interface.new_socket("Seconds", in_out="OUTPUT", socket_type="NodeSocketFloat")
    val = ng.nodes.new("ShaderNodeValue")
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(val.outputs[0], out.inputs[0])
    for f in (1, L.FRAMES):
        val.outputs[0].default_value = (f - 1) / L.FPS
        val.outputs[0].keyframe_insert("default_value", frame=f)
    C.set_interpolation(ng, "LINEAR", extrapolate=True)
    return ng


def clock(g):
    n = g.node("ShaderNodeGroup")
    n.node_tree = time_group()
    return n.outputs[0]


def river_material():
    m, g, out = BM.new_material("river")
    t = clock(g)
    pos = g.position()
    flow = g.vmath("SUBTRACT", pos, g.comb(0.0, g.math("MULTIPLY", t, U), 0.0))
    turb = g.node("ShaderNodeAttribute", attribute_name="turb").outputs["Fac"]
    foam_att = g.node("ShaderNodeAttribute", attribute_name="foam").outputs["Fac"]

    def layer(stretch, scale, rate, detail=2.0):
        p = g.vmath("MULTIPLY", flow, stretch)
        return g.math("SUBTRACT", g.noise(p, scale, detail, 0.5, w=g.math("MULTIPLY", t, rate), distortion=0.4), 0.5)

    swell = layer((1.0, 0.7, 1.0), 0.55, 0.22, 1.0)
    ripple = layer((1.0, 0.65, 1.0), 1.9, 0.55)
    fine = layer((1.1, 0.8, 1.0), 6.5, 1.1, 1.0)
    chop = layer((1.0, 1.0, 1.0), 4.2, 2.4, 3.0)
    # after-rain river: broad glassy patches between wrinkled ones
    gusty = g.step(0.40, 0.66, g.noise(g.vmath("MULTIPLY", flow, (0.9, 0.45, 1.0)), 0.35, 2.0))
    height = g.math("ADD", g.math("MULTIPLY", swell, 0.055),
                    g.math("MULTIPLY", ripple, g.fmix(gusty, 0.014, 0.032)))
    height = g.math("ADD", height, g.math("MULTIPLY", fine, g.fmix(gusty, 0.002, 0.007)))
    height = g.math("ADD", height, g.math("MULTIPLY", chop, g.math("MULTIPLY", turb, 0.10)))
    nrm = g.bump(height, 1.0, 1.0)

    silt = g.noise(flow, 0.23, 3.0)
    color = g.mix(g.step(0.35, 0.65, silt), (0.0075, 0.0165, 0.0125), (0.021, 0.030, 0.017))
    cam = g.node("ShaderNodeCameraData")
    rough = g.step(8.0, 160.0, cam.outputs["View Distance"], (0.028, 0.16))
    water = BM.principled(g, color, rough, nrm, 0.5, IOR=1.333)

    streak = g.noise(g.vmath("MULTIPLY", flow, (4.2, 1.25, 1.0)), 1.0, 5.0, 0.72, w=g.math("MULTIPLY", t, 0.5),
                     distortion=0.8)
    lace = g.noise(flow, 11.0, 3.0, 0.6, w=g.math("MULTIPLY", t, 0.9))
    grain = g.math("ADD", g.math("MULTIPLY", streak, 0.72), g.math("MULTIPLY", lace, 0.28))
    threshold = g.math("SUBTRACT", 0.77, g.math("MULTIPLY", foam_att, 0.36))
    mask = g.math("MULTIPLY", g.math("SUBTRACT", grain, threshold), 11.0, clamp=True)
    mask = g.math("MULTIPLY", mask, g.step(0.04, 0.35, foam_att))
    froth = BM.principled(g, (0.52, 0.54, 0.50), 0.55, g.bump(lace, 1.0, 0.02, nrm), 0.4)
    mx = g.node("ShaderNodeMixShader")
    g.link(g.math("MULTIPLY", mask, 0.92), mx.inputs[0])
    g.link(water.outputs[0], mx.inputs[1])
    g.link(froth.outputs[0], mx.inputs[2])
    g.link(mx.outputs[0], out.inputs["Surface"])
    return m


def _axis(lo, hi, steps):
    """Sample positions: fine where `steps` says, coarse elsewhere."""
    out = [lo]
    while out[-1] < hi - 1e-6:
        x = out[-1]
        step = next(s for (a, b, s) in steps if a <= x < b)
        out.append(min(hi, x + step))
    return out


def river(coll):
    mat = river_material()
    ys = _axis(-70.0, 150.0, [(-1e9, -14, 2.5), (-14, -3, 0.22), (-3, 15, 0.11), (15, 36, 0.24), (36, 60, 0.8),
                              (60, 1e9, 3.0)])
    nx = 175
    verts, faces, foam, turb = [], [], [], []
    for y in ys:
        a, b = L.left_edge(y) - 0.5, L.right_edge(y) + 0.5
        for i in range(nx + 1):
            f = i / nx
            f = f * f * (3 - 2 * f) * 0.35 + f * 0.65
            x = a + (b - a) * f
            verts.append((x, y, L.WATER_Z))
            fo, tu = foam_and_turbulence(x, y)
            foam.append(fo)
            turb.append(tu)
    for j in range(len(ys) - 1):
        for i in range(nx):
            k = j * (nx + 1) + i
            quad = (k, k + 1, k + nx + 2, k + nx + 1)
            cx = sum(verts[v][0] for v in quad) / 4
            cy = sum(verts[v][1] for v in quad) / 4
            if bf_boat.inside_waterline(cx, cy):
                continue
            faces.append(quad)
    me = bpy.data.meshes.new("river")
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    C.set_point_attribute(me, "foam", foam)
    C.set_point_attribute(me, "turb", turb)
    ob = bpy.data.objects.new("river", me)
    C.link(ob, coll)
    mod = ob.modifiers.new("churn", "NODES")
    mod.node_group = N.churn_group(U)
    return ob


def sheet_material(name, speed, density, foam_color=(0.75, 0.80, 0.80), stretch=(7.0, 1.6), body=0.16):
    """Moving water seen edge-on: clear body broken by bright streaks that travel along V."""
    m, g, out = BM.new_material(name)
    t = clock(g)
    uv = g.node("ShaderNodeUVMap", uv_map="UVMap").outputs["UV"]
    s = g.sep(uv)
    p = g.comb(g.math("MULTIPLY", s["X"], stretch[0]),
               g.math("MULTIPLY", g.math("SUBTRACT", s["Y"], g.math("MULTIPLY", t, speed)), stretch[1]), 0.0)
    n = g.noise(p, 1.0, 4.0, 0.65, w=g.math("MULTIPLY", t, 0.7), distortion=0.6)
    fine = g.noise(p, 3.6, 2.0, 0.6, w=g.math("MULTIPLY", t, 2.0))
    streak = g.step(0.50, 0.68, g.math("ADD", g.math("MULTIPLY", n, 0.75), g.math("MULTIPLY", fine, 0.25)))
    nrm = g.bump(g.math("ADD", n, g.math("MULTIPLY", fine, 0.4)), 1.0, 0.05)
    glass = BM.principled(g, (0.55, 0.68, 0.66), 0.03, nrm, 0.5, Transmission_Weight=0.92, IOR=1.333)
    froth = BM.principled(g, foam_color, 0.28, nrm, 0.6, Transmission_Weight=0.35)
    g.set(froth.inputs["Emission Color"], (0.55, 0.65, 0.72, 1))
    g.set(froth.inputs["Emission Strength"], 0.06)
    mx = g.node("ShaderNodeMixShader")
    g.link(g.math("MULTIPLY", streak, density), mx.inputs[0])
    g.link(glass.outputs[0], mx.inputs[1])
    g.link(froth.outputs[0], mx.inputs[2])
    holes = g.step(0.33, 0.52, g.noise(p, 0.8, 2.0, 0.5, w=g.math("MULTIPLY", t, 0.4)))
    alpha = g.math("MAXIMUM", g.math("MULTIPLY", holes, g.math("ADD", body, g.math("MULTIPLY", streak, 0.85))),
                   0.02, clamp=True)
    tr = g.node("ShaderNodeBsdfTransparent")
    mx2 = g.node("ShaderNodeMixShader")
    g.link(alpha, mx2.inputs[0])
    g.link(tr.outputs[0], mx2.inputs[1])
    g.link(mx.outputs[0], mx2.inputs[2])
    g.link(mx2.outputs[0], out.inputs["Surface"])
    return m


def flume_water(coll):
    flow = sheet_material("flume_stream", 1.3, 0.5, stretch=(6.0, 2.2), body=0.75)
    fall = sheet_material("flume_fall", 2.9, 0.92, foam_color=(0.82, 0.88, 0.90), stretch=(7.0, 0.8), body=0.72)
    B = C.Builder(61)
    w = L.FLUME_W - 0.04
    n = 150

    def surface(s_, across):
        p = bf_mill.flume_at(s_, across)
        p.z += 0.13 + 0.008 * math.sin(s_ * 7 + across * 9) - 0.045 * (1 - L.smooth(0.0, 0.5, s_))
        return p

    for i in range(n):
        s0 = -0.04 + (L.FLUME_LEN + 0.04) * i / n
        s1 = -0.04 + (L.FLUME_LEN + 0.04) * (i + 1) / n
        for j in range(6):
            a0, a1 = -w / 2 + w * j / 6, -w / 2 + w * (j + 1) / 6
            # v increases downstream so the streaks travel toward the lip
            B.add([surface(s1, a0), surface(s1, a1), surface(s0, a1), surface(s0, a0)], [[0, 1, 2, 3]],
                  [[(j / 6, -s1), ((j + 1) / 6, -s1), ((j + 1) / 6, -s0), (j / 6, -s0)]], flow, True)
    B.object("flume_stream", coll)
    x0 = L.FLUME_X

    # the nappe: a ballistic curve from the lip down into the buckets, in several ragged layers
    z_lip = bf_mill.flume_floor(0.0) + 0.09
    v0, t_end = 1.18, 0.43
    rng = random.Random(8)
    for layer, (dz, vy, width, shift) in enumerate(((0.0, v0, w, 0.0), (-0.055, v0 * 0.9, w * 0.92, 0.35),
                                                    (0.03, v0 * 1.1, w * 0.7, 0.7), (-0.02, v0 * 1.02, w * 0.85, 0.15))):
        F = C.Builder(62 + layer)

        def point(u, s, dz=dz, vy=vy, width=width, shift=shift):
            tt = s * t_end
            spread = 1.0 - 0.18 * s
            ragged = noise.noise(Vector((u * 7 + shift * 5, s * 5, layer * 3.1))) * 0.07 * s
            return Vector((x0 + (u - 0.5) * width * spread + ragged * 0.5,
                           L.FLUME_Y_END + 0.02 + vy * tt + ragged,
                           z_lip + dz * (1 - s) - 4.9 * tt * tt))

        F.grid(point, 26, 24, fall, uv_scale=(1.0, 1.5))
        F.object(f"flume_fall_{layer}", coll)


def spill(coll):
    mat = sheet_material("wheel_spill", 3.2, 0.7, stretch=(11.0, 0.9), body=0.14)
    rng = random.Random(17)
    cy, cz, R = L.WHEEL_C[1], L.WHEEL_C[2], L.WHEEL_R
    for k in range(9):
        x = L.WHEEL_C[0] + rng.uniform(-0.5, 0.52)
        phi = -math.radians(rng.uniform(80, 118))
        y0, z0 = cy + R * math.sin(phi) - 0.02, cz + R * math.cos(phi)
        vy, width = rng.uniform(-0.45, -0.12), rng.uniform(0.04, 0.12)
        t_end = math.sqrt(max(0.1, 2 * z0 / 9.8))
        B = C.Builder(90 + k)

        def point(u, s):
            tt = s * t_end
            ragged = noise.noise(Vector((u * 3 + k, s * 7, 0.5))) * 0.07 * s
            return Vector((x + (u - 0.5) * width * (1 + s) + ragged, y0 + vy * tt + ragged * 0.6,
                           max(0.0, z0 - 4.9 * tt * tt)))

        B.grid(point, 3, 20, mat, uv_scale=(width * 4, z0 * 0.7))
        B.object(f"wheel_spill_{k}", coll)


def droplets(coll):
    """Spray and runoff. Each emitter point re-fires on its own clock inside geometry nodes."""
    mat, g, out = BM.new_material("droplet")
    b = BM.principled(g, (0.74, 0.80, 0.84), 0.06, None, 0.8, Transmission_Weight=0.82, IOR=1.333)
    g.set(b.inputs["Emission Color"], (0.75, 0.80, 0.85, 1))
    g.set(b.inputs["Emission Strength"], 0.05)
    g.link(b.outputs[0], out.inputs["Surface"])
    bm_drop = C.Builder(70)
    bm_drop.lathe((0, 0, 0), [(0.0012, -1.0), (0.72, -0.62), (1.0, 0.0), (0.72, 0.62), (0.0012, 1.0)], mat, seg=6)
    drop = bm_drop.object("droplet_shape", coll)
    drop.hide_render = True
    drop.hide_viewport = True

    rng = random.Random(2024)
    R = L.WHEEL_R
    cx, cy, cz = L.WHEEL_C

    def rim(phi, r=R):
        return Vector((cx + rng.uniform(-0.52, 0.52), cy + r * math.sin(phi), cz + r * math.cos(phi)))

    def tangent(phi):
        return Vector((0, -R * math.cos(phi) * OMEGA, R * math.sin(phi) * OMEGA))

    def fall_time(z0, vz, floor=0.0):
        return (vz + math.sqrt(max(0.0, vz * vz + 2 * 9.8 * max(0.0, z0 - floor)))) / 9.8

    period_paddle = (2 * math.pi / L.WHEEL_PADDLES) / OMEGA
    sets = {}

    def add(name, p, v, life, size, phase, period):
        sets.setdefault(name, []).append((p, v, life, size, phase, period))

    z_lip = bf_mill.flume_floor(0.0) + 0.09
    for _ in range(220):       # breakup at the edges of the nappe
        p = Vector((L.FLUME_X + rng.uniform(-0.42, 0.42), L.FLUME_Y_END + rng.uniform(0, 0.04), z_lip + rng.uniform(-0.04, 0.03)))
        v = Vector((rng.gauss(0, 0.12), rng.gauss(1.22, 0.22), rng.gauss(0.02, 0.18)))
        life = rng.uniform(0.3, 0.46)
        add("fall_spray", p, v, life, rng.uniform(0.005, 0.012), rng.uniform(0, life), life)
    for _ in range(380):       # burst where it strikes the buckets
        p = Vector((L.FLUME_X + rng.uniform(-0.46, 0.46), 1.34 + rng.uniform(-0.1, 0.16), 3.64 + rng.uniform(-0.08, 0.12)))
        v = Vector((rng.gauss(0, 0.55), rng.gauss(-0.1, 0.7), rng.gauss(0.7, 0.6)))
        life = rng.uniform(0.22, 0.55)
        add("impact", p, v, life, rng.uniform(0.006, 0.015), rng.uniform(0, life), life)
    for _ in range(560):       # buckets emptying down the near side
        phi = -math.radians(rng.triangular(72, 142, 108))
        p = rim(phi, R - rng.uniform(0.0, 0.12))
        v = tangent(phi) * rng.uniform(0.35, 0.8) + Vector((rng.gauss(0, 0.07), rng.gauss(-0.22, 0.15), 0))
        life = min(0.9, fall_time(p.z, v.z))
        add("runoff", p, v, life, rng.uniform(0.006, 0.017), rng.uniform(0, 1.2), max(life, 0.1) + rng.uniform(0, 0.12))
    for _ in range(620):       # sheets and drips thrown off the rising paddles, pulsing paddle by paddle
        phi = math.radians(rng.triangular(62, 143, 128))
        p = rim(phi)
        v = tangent(phi) * rng.uniform(0.55, 1.05) + Vector((rng.gauss(0, 0.12), rng.gauss(0, 0.15), rng.gauss(0, 0.15)))
        life = min(1.0, fall_time(p.z, v.z))
        n = max(1, math.ceil(life / period_paddle))
        lead = ((math.degrees(phi) % 15.0) / 15.0) * period_paddle
        add("lift", p, v, life, rng.uniform(0.006, 0.014), -lead + rng.gauss(0, 0.04), n * period_paddle)
    phi_in = -math.radians(142.4)
    phi_out = math.radians(142.4)
    for _ in range(420):       # slap of each paddle entering the river
        p = Vector((cx + rng.uniform(-0.62, 0.62), cy + R * math.sin(phi_in) + rng.gauss(0, 0.14), 0.02))
        v = Vector((rng.gauss(0, 0.45) + (0.5 if p.x > cx else -0.5) * rng.random(), rng.gauss(-0.1, 0.6),
                    abs(rng.gauss(1.25, 0.55))))
        add("slap", p, v, min(0.5, fall_time(0.02, v.z)), rng.uniform(0.007, 0.022), rng.gauss(0, 0.035), period_paddle * 2
            if rng.random() < 0.5 else period_paddle)
    for _ in range(260):       # churn where the paddles come out
        p = Vector((cx + rng.uniform(-0.55, 0.55), cy + R * math.sin(phi_out) + rng.gauss(0, 0.18), 0.02))
        v = Vector((rng.gauss(0, 0.25), rng.gauss(0.55, 0.35), abs(rng.gauss(0.9, 0.35))))
        add("churn", p, v, min(0.45, fall_time(0.02, v.z)), rng.uniform(0.006, 0.016),
            rng.gauss(period_paddle * 0.4, 0.05), period_paddle)
    group = N.particle_group()
    for name, items in sets.items():
        me = bpy.data.meshes.new(f"emit_{name}")
        me.from_pydata([tuple(i[0]) for i in items], [], [])
        att = me.attributes.new("v0", "FLOAT_VECTOR", "POINT")
        att.data.foreach_set("vector", [c for i in items for c in i[1]])
        for key, idx in (("life", 2), ("size", 3), ("phase", 4), ("period", 5)):
            C.set_point_attribute(me, key, [i[idx] for i in items])
        ob = bpy.data.objects.new(f"spray_{name}", me)
        C.link(ob, coll)
        mod = ob.modifiers.new("spray", "NODES")
        mod.node_group = group
        N.set_object_input(mod, "Shape", drop)


# --- things carried by the current ------------------------------------------

def velocity(x, y):
    vx, vy = 0.0, U
    solids = [(p.x, p.y, 1.35) for p in bridge_pier_points()]
    bx, by = L.BOAT_POS[0], L.BOAT_POS[1]
    solids += [(bx, by - 1.7, 0.72), (bx, by - 0.5, 1.02), (bx, by + 0.7, 1.05), (bx, by + 1.9, 0.82)]
    solids += [(bf_quay.PILE_X[-1] + 0.2, py, 0.32) for py in bf_quay.PILE_Y]
    solids += [(L.WHEEL_C[0] + 1.0, L.WHEEL_C[1], 0.7), (L.FLUME_X + 0.62, -1.1, 0.2)]
    for ox, oy, a in solids:
        dx, dy = x - ox, y - oy
        r2 = max(dx * dx + dy * dy, a * a)
        if r2 > 36 * a * a:
            continue
        k = a * a / (r2 * r2)
        vx += -2 * U * k * dx * dy
        vy += U * k * (dx * dx - dy * dy) * (0.6 if a < 1.2 else 1.0)
    vy = max(vy, 0.28 * U)
    vx += 0.09 * noise.noise(Vector((x * 0.7, y * 0.5, 1.7)))
    if x < -1.5 and y > 4:
        vy *= 1.25           # the tail race runs faster
    return vx, vy, solids


def track(x, y):
    """Path of a floating object released at (x, y), one sample per frame."""
    out = []
    for _ in range(L.FRAMES):
        out.append((x, y))
        for _ in range(3):
            vx, vy, solids = velocity(x, y)
            x += vx / (L.FPS * 3)
            y += vy / (L.FPS * 3)
            for ox, oy, a in solids:
                dx, dy = x - ox, y - oy
                d = math.hypot(dx, dy)
                if d < a:
                    x, y = ox + dx / max(d, 1e-3) * a, oy + dy / max(d, 1e-3) * a
    return out


def _leaf_mesh(name, M, rng, tone):
    B = C.Builder(80)
    B.tone = tone
    n = 11
    outline = []
    for i in range(n):
        a = 2 * math.pi * i / n
        r = (0.072 + 0.022 * math.sin(a * 3 + tone * 9)) * (1.0 if i % 2 == 0 else 0.72)
        outline.append((r * math.cos(a) * 1.35, r * math.sin(a) * 0.9, 0.006 * math.sin(a * 2 + tone * 5)))
    for p, q in zip(outline, outline[1:] + outline[:1]):
        B.poly([(0, 0, 0.002), p, q], M["leaf_fallen"])
    B.beam((-0.07, 0, 0.004), (-0.11, 0.008, 0.012), 0.005, 0.005, M["leaf_fallen"])
    return B.mesh(name)


def _fleck_mesh(name, rng, mat):
    B = C.Builder(81)
    for _ in range(rng.randint(60, 120)):
        x, y = rng.gauss(0, 0.045), rng.gauss(0, 0.085)
        r = abs(rng.gauss(0.002, 0.0048)) + 0.0026
        pts = [(x + r * math.cos(k * math.pi / 3), y + r * math.sin(k * math.pi / 3), 0.0) for k in range(6)]
        for p, q in zip(pts, pts[1:] + pts[:1]):
            B.poly([(x, y, r * 0.3), p, q], mat, smooth=True)
    return B.mesh(name)


def floating(M, coll):
    rng = random.Random(555)
    froth, g, out = BM.new_material("foam_fleck")
    b = BM.principled(g, (0.52, 0.55, 0.50), 0.3, None, 0.5, Transmission_Weight=0.2, Alpha=0.85)
    g.link(b.outputs[0], out.inputs["Surface"])
    leaves = [_leaf_mesh(f"leaf_{i}", M, rng, i / 5) for i in range(6)]
    flecks = [_fleck_mesh(f"fleck_{i}", rng, froth) for i in range(7)]
    # (x range, y range, leaves, foam clumps)
    zones = [((-0.4, 0.5), (-5.0, 3.0), 7, 18), ((2.3, 3.4), (-6.0, 7.0), 8, 20), ((-2.8, -0.9), (-6.0, 3.5), 8, 22),
             ((-4.6, -3.2), (4.6, 9.0), 0, 26), ((0.6, 4.5), (9.0, 22.0), 7, 18), ((0.2, 3.4), (22.0, 27.5), 6, 16),
             ((7.5, 11.5), (17.0, 25.0), 5, 14), ((3.0, 8.0), (-8.0, 4.0), 4, 12)]
    count = 0
    for (xa, xb), (ya, yb), n_leaf, n_foam in zones:
        for kind, n in (("leaf", n_leaf), ("foam", n_foam)):
            for _ in range(n):
                x, y = rng.uniform(xa, xb), rng.uniform(ya, yb)
                if bf_boat.inside_waterline(x, y):
                    x += 1.4
                path = track(x, y)
                mesh = rng.choice(leaves if kind == "leaf" else flecks)
                ob = bpy.data.objects.new(f"{kind}_{count:03d}", mesh)
                C.link(ob, coll)
                count += 1
                scale = rng.uniform(1.0, 1.45) if kind == "leaf" else rng.uniform(0.7, 1.35)
                ob.scale = (scale, scale, scale)
                yaw, spin = rng.uniform(0, 6.28), rng.uniform(-0.5, 0.5)
                ph = rng.uniform(0, 6.28)
                for f in range(1, L.FRAMES + 1, 2):
                    px, py = path[f - 1]
                    t = (f - 1) / L.FPS
                    swirl = 0.0
                    if -4.8 < px < -3.0 and 0.8 < py < 8:
                        swirl = math.sin(t * 5 + ph) * 0.06
                    bob = 0.008 * math.sin(t * 3.1 + ph) + 0.005 * math.sin(t * 6.7 + ph * 2)
                    ob.location = (px + swirl, py, L.WATER_Z + 0.014 + bob + (0.012 if kind == "leaf" else 0.0))
                    ob.rotation_euler = (0.06 * math.sin(t * 2.3 + ph), 0.06 * math.sin(t * 2.9 + ph),
                                         yaw + spin * t + (0.0 if kind == "leaf" else 0.2 * math.sin(t + ph)))
                    ob.keyframe_insert("location", frame=f)
                    ob.keyframe_insert("rotation_euler", frame=f)
                C.set_interpolation(ob, "LINEAR")


def build(M, parent):
    coll = C.collection("Water", parent)
    river(coll)
    flume_water(coll)
    spill(coll)
    droplets(coll)
    floating(M, coll)
