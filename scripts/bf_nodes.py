"""Geometry-node groups. All motion is a function of scene time, so nothing needs caches or handlers."""
import math

import bpy

import bf_layout as L
from bf_materials import Graph


def _group(name, inputs=(), outputs=(("Geometry", "NodeSocketGeometry"),)):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for sock_name, kind in inputs:
        ng.interface.new_socket(sock_name, in_out="INPUT", socket_type=kind)
    for sock_name, kind in outputs:
        ng.interface.new_socket(sock_name, in_out="OUTPUT", socket_type=kind)
    g = Graph(ng)
    gi = g.node("NodeGroupInput")
    go = g.node("NodeGroupOutput")
    return ng, g, gi, go


def set_input(mod, name, value):
    ident = next(i.identifier for i in mod.node_group.interface.items_tree
                 if getattr(i, "in_out", None) == "INPUT" and i.name == name)
    getattr(mod.properties.inputs, ident).value = value


set_object_input = set_input


def _named(g, name, kind="FLOAT"):
    n = g.node("GeometryNodeInputNamedAttribute", data_type=kind)
    n.inputs["Name"].default_value = name
    return n.outputs["Attribute"]


def _time(g):
    return g.node("GeometryNodeInputSceneTime").outputs["Seconds"]


def _gust(g, t, delay):
    """The same envelope as bf_layout.gust, as nodes."""
    td = g.math("SUBTRACT", t, delay)
    total = 0.0
    for t0, tp, t1, amp in L.GUSTS:
        pulse = g.math("SUBTRACT", g.step(t0, tp, td), g.step(tp, t1, td))
        total = g.math("ADD", total, g.math("MULTIPLY", pulse, amp))
    wob = g.math("MULTIPLY", g.math("SINE", g.math("MULTIPLY", td, 7.1)), g.math("SINE", g.math("MULTIPLY", td, 2.3)))
    return g.math("MULTIPLY", total, g.math("ADD", 1.0, g.math("MULTIPLY", wob, 0.18)))


def _switch_float(g, node_kind):
    return g.node(node_kind)


def _pos(g):
    return g.node("GeometryNodeInputPosition").outputs["Position"]


def churn_group(speed):
    ng = bpy.data.node_groups.get("BF_Churn")
    if ng:
        return ng
    ng, g, gi, go = _group("BF_Churn")
    t = _time(g)
    pos = _pos(g)
    flow = g.vmath("SUBTRACT", pos, g.comb(0.0, g.math("MULTIPLY", t, speed), 0.0))
    turb = _named(g, "turb")
    big = g.noise(flow, 3.2, 1.0, 0.5, w=g.math("MULTIPLY", t, 2.2))
    small = g.noise(flow, 7.0, 1.0, 0.5, w=g.math("MULTIPLY", t, 3.4))
    h = g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", big, 0.5), 0.17),
               g.math("MULTIPLY", g.math("SUBTRACT", small, 0.5), 0.05))
    sp = g.node("GeometryNodeSetPosition")
    g.link(gi.outputs["Geometry"], sp.inputs["Geometry"])
    g.link(g.comb(0.0, 0.0, g.math("MULTIPLY", h, turb)), sp.inputs["Offset"])
    g.link(sp.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def particle_group():
    ng = bpy.data.node_groups.get("BF_Spray")
    if ng:
        return ng
    ng, g, gi, go = _group("BF_Spray", inputs=(("Shape", "NodeSocketObject"),))
    t = _time(g)
    v0 = _named(g, "v0", "FLOAT_VECTOR")
    life, size = _named(g, "life"), _named(g, "size")
    phase, period = _named(g, "phase"), _named(g, "period")
    tau = g.math("FLOORED_MODULO", g.math("ADD", t, phase), period)
    move = g.vmath("ADD", g.vmath("SCALE", v0, scale=tau),
                   g.comb(0.0, 0.0, g.math("MULTIPLY", g.math("MULTIPLY", tau, tau), -4.9)))
    # remember age before moving the points
    store = g.node("GeometryNodeStoreNamedAttribute", data_type="FLOAT_VECTOR", domain="POINT")
    store.inputs["Name"].default_value = "vel"
    g.link(gi.outputs["Geometry"], store.inputs["Geometry"])
    g.link(g.vmath("ADD", v0, g.comb(0.0, 0.0, g.math("MULTIPLY", tau, -9.8))), store.inputs["Value"])
    sp = g.node("GeometryNodeSetPosition")
    g.link(store.outputs["Geometry"], sp.inputs["Geometry"])
    g.link(move, sp.inputs["Offset"])
    z = g.sep(_pos(g))["Z"]
    dead = g.math("MAXIMUM", g.math("GREATER_THAN", tau, life), g.math("LESS_THAN", z, -0.03))
    cull = g.node("GeometryNodeDeleteGeometry")
    g.link(sp.outputs["Geometry"], cull.inputs["Geometry"])
    g.link(g.math("GREATER_THAN", dead, 0.5), cull.inputs["Selection"])
    shape = g.node("GeometryNodeObjectInfo")
    g.link(gi.outputs["Shape"], shape.inputs["Object"])
    vel = _named(g, "vel", "FLOAT_VECTOR")
    align = g.node("FunctionNodeAlignRotationToVector", axis="Z")
    g.link(vel, align.inputs["Vector"])
    speed = g.vmath("LENGTH", vel)
    fade = g.math("SUBTRACT", 1.0, g.math("MULTIPLY", g.math("DIVIDE", tau, life, clamp=True), 0.45))
    s = g.math("MULTIPLY", size, fade)
    long = g.math("MULTIPLY", s, g.math("ADD", 1.0, g.math("MULTIPLY", speed, 0.75)))
    inst = g.node("GeometryNodeInstanceOnPoints")
    g.link(cull.outputs["Geometry"], inst.inputs["Points"])
    g.link(shape.outputs["Geometry"], inst.inputs["Instance"])
    g.link(align.outputs["Rotation"], inst.inputs["Rotation"])
    g.link(g.comb(s, s, long), inst.inputs["Scale"])
    g.link(inst.outputs["Instances"], go.inputs["Geometry"])
    return ng


def flutter_group():
    """Cloth that is held where `free` is 0 and works in the wind where it is 1.

    Point attributes: free, wave (phase along the cloth), lift (offset at full gust), ripple (offset amplitude).
    """
    ng = bpy.data.node_groups.get("BF_Flutter")
    if ng:
        return ng
    ng, g, gi, go = _group("BF_Flutter", inputs=(("Delay", "NodeSocketFloat"), ("Rate", "NodeSocketFloat")))
    t = _time(g)
    gust = _gust(g, t, gi.outputs["Delay"])
    free, wave = _named(g, "free"), _named(g, "wave")
    lift, ripple = _named(g, "lift", "FLOAT_VECTOR"), _named(g, "ripple", "FLOAT_VECTOR")
    phase = g.math("SUBTRACT", wave, g.math("MULTIPLY", t, gi.outputs["Rate"]))
    wob = g.math("ADD", g.math("SINE", phase),
                 g.math("MULTIPLY", g.math("SINE", g.math("ADD", g.math("MULTIPLY", phase, 2.3), 1.3)), 0.35))
    strength = g.math("ADD", g.math("ADD", 0.16, g.math("MULTIPLY", g.math("SINE", g.math("MULTIPLY", t, 1.9)), 0.05)),
                      g.math("MULTIPLY", gust, 1.0))
    offset = g.vmath("ADD", g.vmath("SCALE", lift, scale=gust),
                     g.vmath("SCALE", ripple, scale=g.math("MULTIPLY", wob, strength)))
    offset = g.vmath("SCALE", offset, scale=free)
    sp = g.node("GeometryNodeSetPosition")
    g.link(gi.outputs["Geometry"], sp.inputs["Geometry"])
    g.link(offset, sp.inputs["Offset"])
    g.link(sp.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def foliage_group():
    """Instance leaf clumps on points and let the gust rock them.

    Point attributes: rot (euler), size, pick (clump index), bend (0 at the trunk, 1 at the top), phase.
    """
    ng = bpy.data.node_groups.get("BF_Foliage")
    if ng:
        return ng
    ng, g, gi, go = _group("BF_Foliage", inputs=(("Clumps", "NodeSocketCollection"), ("Delay", "NodeSocketFloat")))
    t = _time(g)
    gust = _gust(g, t, gi.outputs["Delay"])
    bend, phase = _named(g, "bend"), _named(g, "phase")
    wx, wy = L.WIND_DIR[0], L.WIND_DIR[1]
    flutter = g.math("SINE", g.math("ADD", g.math("MULTIPLY", t, 5.3), phase))
    slow = g.math("SINE", g.math("ADD", g.math("MULTIPLY", t, 1.6), g.math("MULTIPLY", phase, 0.37)))
    push = g.math("MULTIPLY", bend, g.math("ADD", g.math("MULTIPLY", gust, 0.30),
                                           g.math("ADD", g.math("MULTIPLY", slow, 0.022),
                                                  g.math("MULTIPLY", flutter,
                                                         g.math("ADD", 0.006, g.math("MULTIPLY", gust, 0.035))))))
    offset = g.comb(g.math("MULTIPLY", push, wx), g.math("MULTIPLY", push, wy),
                    g.math("MULTIPLY", push, g.math("MULTIPLY", flutter, 0.25)))
    sp = g.node("GeometryNodeSetPosition")
    g.link(gi.outputs["Geometry"], sp.inputs["Geometry"])
    g.link(offset, sp.inputs["Offset"])
    coll = g.node("GeometryNodeCollectionInfo")
    coll.inputs["Separate Children"].default_value = True
    coll.inputs["Reset Children"].default_value = True
    g.link(gi.outputs["Clumps"], coll.inputs["Collection"])
    rock = g.math("MULTIPLY", flutter, g.math("ADD", 0.05, g.math("MULTIPLY", gust, 0.30)))
    base = _named(g, "rot", "FLOAT_VECTOR")
    tilt = g.vmath("ADD", base, g.comb(g.math("MULTIPLY", rock, -wy), g.math("MULTIPLY", rock, wx),
                                       g.math("MULTIPLY", rock, 0.5)))
    e2r = g.node("FunctionNodeEulerToRotation")
    g.link(tilt, e2r.inputs["Euler"])
    pick = _named(g, "pick", "INT")
    size = _named(g, "size")
    inst = g.node("GeometryNodeInstanceOnPoints")
    g.link(sp.outputs["Geometry"], inst.inputs["Points"])
    g.link(coll.outputs["Instances"], inst.inputs["Instance"])
    inst.inputs["Pick Instance"].default_value = True
    g.link(pick, inst.inputs["Instance Index"])
    g.link(e2r.outputs["Rotation"], inst.inputs["Rotation"])
    g.link(g.comb(size, size, size), inst.inputs["Scale"])
    g.link(inst.outputs["Instances"], go.inputs["Geometry"])
    return ng


def sway_group():
    """Bend blades, reeds and hanging strands: offset grows with the `bend` attribute."""
    ng = bpy.data.node_groups.get("BF_Sway")
    if ng:
        return ng
    ng, g, gi, go = _group("BF_Sway", inputs=(("Delay", "NodeSocketFloat"), ("Amount", "NodeSocketFloat")))
    t = _time(g)
    gust = _gust(g, t, gi.outputs["Delay"])
    bend, phase = _named(g, "bend"), _named(g, "phase")
    wob = g.math("SINE", g.math("ADD", g.math("MULTIPLY", t, 3.4), phase))
    push = g.math("MULTIPLY", bend, g.math("ADD", gust, g.math("MULTIPLY", wob, g.math("ADD", 0.12,
                                                                                       g.math("MULTIPLY", gust, 0.25)))))
    push = g.math("MULTIPLY", push, gi.outputs["Amount"])
    offset = g.comb(g.math("MULTIPLY", push, L.WIND_DIR[0]), g.math("MULTIPLY", push, L.WIND_DIR[1]),
                    g.math("MULTIPLY", g.math("ABSOLUTE", push), -0.25))
    sp = g.node("GeometryNodeSetPosition")
    g.link(gi.outputs["Geometry"], sp.inputs["Geometry"])
    g.link(offset, sp.inputs["Offset"])
    g.link(sp.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def smoke_group():
    """Puffs that rise from each point, widen, drift and lean when a gust arrives."""
    ng = bpy.data.node_groups.get("BF_Smoke")
    if ng:
        return ng
    ng, g, gi, go = _group("BF_Smoke", inputs=(("Card", "NodeSocketObject"), ("Camera", "NodeSocketObject")))
    t = _time(g)
    phase, life, spin = _named(g, "phase"), _named(g, "life"), _named(g, "spin")
    tau = g.math("FLOORED_MODULO", g.math("ADD", t, phase), life)
    age = g.math("DIVIDE", tau, life)
    gust = _gust(g, t, L.GUST_DELAY["smoke"])
    drift = g.math("MULTIPLY", g.math("POWER", tau, 1.25), g.math("ADD", 0.30, g.math("MULTIPLY", gust, 0.80)))
    wander = g.noise(g.comb(phase, g.math("MULTIPLY", tau, 0.55), spin), 1.0, 2.0)
    wander2 = g.noise(g.comb(g.math("MULTIPLY", tau, 0.55), spin, phase), 1.0, 2.0)
    spread = g.math("MULTIPLY", tau, 0.55)
    rise = g.math("MULTIPLY", tau, g.math("SUBTRACT", 0.80, g.math("MULTIPLY", gust, 0.28)))
    offset = g.comb(
        g.math("ADD", g.math("MULTIPLY", drift, L.WIND_DIR[0]), g.math("MULTIPLY", g.math("SUBTRACT", wander, 0.5), spread)),
        g.math("ADD", g.math("MULTIPLY", drift, L.WIND_DIR[1]), g.math("MULTIPLY", g.math("SUBTRACT", wander2, 0.5), spread)),
        rise)
    store = g.node("GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT")
    store.inputs["Name"].default_value = "age"
    g.link(gi.outputs["Geometry"], store.inputs["Geometry"])
    g.link(age, store.inputs["Value"])
    sp = g.node("GeometryNodeSetPosition")
    g.link(store.outputs["Geometry"], sp.inputs["Geometry"])
    g.link(offset, sp.inputs["Offset"])
    cam = g.node("GeometryNodeObjectInfo", transform_space="RELATIVE")
    g.link(gi.outputs["Camera"], cam.inputs["Object"])
    toward = g.vmath("SUBTRACT", cam.outputs["Location"], _pos(g))
    align = g.node("FunctionNodeAlignRotationToVector", axis="Z")
    g.link(toward, align.inputs["Vector"])
    turn = g.node("FunctionNodeRotateRotation", rotation_space="LOCAL")
    g.link(align.outputs["Rotation"], turn.inputs["Rotation"])
    e2r = g.node("FunctionNodeEulerToRotation")
    g.link(g.comb(0.0, 0.0, g.math("ADD", spin, g.math("MULTIPLY", tau, 0.25))), e2r.inputs["Euler"])
    g.link(e2r.outputs["Rotation"], turn.inputs["Rotate By"])
    card = g.node("GeometryNodeObjectInfo")
    g.link(gi.outputs["Card"], card.inputs["Object"])
    size = g.math("ADD", 0.22, g.math("MULTIPLY", tau, 0.33))
    inst = g.node("GeometryNodeInstanceOnPoints")
    g.link(sp.outputs["Geometry"], inst.inputs["Points"])
    g.link(card.outputs["Geometry"], inst.inputs["Instance"])
    g.link(turn.outputs["Rotation"], inst.inputs["Rotation"])
    g.link(g.comb(size, size, size), inst.inputs["Scale"])
    g.link(inst.outputs["Instances"], go.inputs["Geometry"])
    return ng
