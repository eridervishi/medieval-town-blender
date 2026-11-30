"""Chimney smoke: soft cards that rise, spread and lean with the wind."""
import random

import bpy
from mathutils import Vector

import bf_common as C
import bf_materials as BM
import bf_nodes as N


def card_material():
    m, g, out = BM.new_material("smoke")
    tc = g.node("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    age = g.node("ShaderNodeAttribute", attribute_name="age", attribute_type="INSTANCER").outputs["Fac"]
    info = g.node("ShaderNodeObjectInfo")
    r = g.vmath("LENGTH", obj)
    warp = g.noise(g.vmath("ADD", obj, g.comb(g.math("MULTIPLY", age, 3.0), info.outputs["Random"], age)), 1.9, 4.0, 0.65)
    soft = g.math("SUBTRACT", 1.0, g.math("ADD", r, g.math("MULTIPLY", g.math("SUBTRACT", warp, 0.5), 1.5)), clamp=True)
    soft = g.math("MULTIPLY", soft, g.step(0.38, 0.66, warp))
    soft = g.math("MULTIPLY", soft, g.step(0.55, 0.98, r, (1.0, 0.0)))
    fade = g.math("MULTIPLY", g.step(0.0, 0.08, age), g.step(0.35, 1.0, age, (1.0, 0.0)))
    alpha = g.math("MULTIPLY", g.math("MULTIPLY", soft, fade), 0.50, clamp=True)
    diff = g.node("ShaderNodeEmission")
    col = g.mix(g.step(0.35, 0.7, warp), (0.30, 0.34, 0.40), (0.60, 0.57, 0.53))
    g.link(col, diff.inputs["Color"])
    tr = g.node("ShaderNodeBsdfTransparent")
    mx = g.node("ShaderNodeMixShader")
    g.link(alpha, mx.inputs[0])
    g.link(tr.outputs[0], mx.inputs[1])
    g.link(diff.outputs[0], mx.inputs[2])
    g.link(mx.outputs[0], out.inputs["Surface"])
    return m


def build(M, parent, chimneys, cam):
    coll = C.collection("Smoke", parent)
    mat = card_material()
    B = C.Builder(1)
    B.poly([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], mat)
    card = B.object("smoke_card", coll)
    card.hide_render = True
    card.hide_viewport = True
    rng = random.Random(11)
    pts, phase, life, spin = [], [], [], []
    for c in chimneys:
        n = 26
        span = 6.5
        for i in range(n):
            pts.append(Vector(c) + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05))))
            phase.append(i * span / n + rng.uniform(-0.04, 0.04))
            life.append(span)
            spin.append(rng.uniform(0, 6.28))
    me = bpy.data.meshes.new("smoke_points")
    me.from_pydata([tuple(p) for p in pts], [], [])
    C.set_point_attribute(me, "phase", phase)
    C.set_point_attribute(me, "life", life)
    C.set_point_attribute(me, "spin", spin)
    ob = bpy.data.objects.new("chimney_smoke", me)
    C.link(ob, coll)
    mod = ob.modifiers.new("smoke", "NODES")
    mod.node_group = N.smoke_group()
    N.set_input(mod, "Card", card)
    N.set_input(mod, "Camera", cam)
    ob.visible_shadow = False
