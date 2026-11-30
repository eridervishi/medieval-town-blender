"""A break in the cloud: low warm sun, cool broken-cloud sky fill."""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

import bf_common as C
import bf_layout as L
import bf_materials as BM

SKY = os.path.join(BM.ASSETS, "evening_road_01_puresky", "sky.exr")
SKY_YAW = None      # filled from the brightest part of the sky


def _bright_azimuth(img):
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    arr = arr.reshape(h, w, 4)[h // 2:int(h * 0.85), :, :3]     # just above the horizon
    lum = arr.mean(axis=0).mean(axis=1)
    k = w // 24
    smooth = np.convolve(np.r_[lum[-k:], lum, lum[:k]], np.ones(k) / k, mode="same")[k:-k]
    u = (np.argmax(smooth) + 0.5) / w
    # Blender equirect: u = 0.5 looks along +X, increasing u turns clockwise seen from above
    return (0.5 - u) * 2 * math.pi


def build(parent):
    coll = C.collection("Lights", parent)
    world = bpy.data.worlds.new("rain_break_sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    world.node_tree.nodes.clear()
    g = BM.Graph(world.node_tree)
    out = g.node("ShaderNodeOutputWorld")
    img = bpy.data.images.load(SKY, check_existing=False)
    img.name = "sky_evening_road_01"
    sun_az = math.atan2(L.SUN_DIR[1], L.SUN_DIR[0])
    yaw = _bright_azimuth(img) - sun_az
    tc = g.node("ShaderNodeTexCoord")
    mapping = g.node("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value = (0.0, 0.0, yaw)
    g.link(tc.outputs["Generated"], mapping.inputs["Vector"])
    env = g.node("ShaderNodeTexEnvironment", image=img)
    g.link(mapping.outputs["Vector"], env.inputs["Vector"])
    # cool the fill, leave the cloud structure
    z = g.sep(tc.outputs["Generated"])["Z"]
    tint = g.mix(g.step(0.02, 0.45, z), (1.02, 0.97, 0.94), (0.80, 0.90, 1.10))
    col = g.mix(1.0, env.outputs["Color"], tint, "MULTIPLY")
    gamma = g.node("ShaderNodeGamma")
    gamma.inputs["Gamma"].default_value = 1.30        # rain cloud: deeper shadows between the breaks
    g.link(col, gamma.inputs["Color"])
    # horizon haze that matches the aerial perspective on the hills
    hz = g.step(-0.02, 0.10, z, (1.0, 0.0))
    col = g.mix(g.math("MULTIPLY", hz, 0.75), gamma.outputs["Color"], tuple(c * 1.15 for c in BM.HAZE_COLOR))
    lp = g.node("ShaderNodeLightPath")
    strength = g.fmix(lp.outputs["Is Camera Ray"], 0.50, 0.56)
    bg = g.node("ShaderNodeBackground")
    g.link(col, bg.inputs["Color"])
    g.link(strength, bg.inputs["Strength"])
    g.link(bg.outputs[0], out.inputs["Surface"])

    sun = bpy.data.lights.new("low_sun", "SUN")
    sun.color = (1.0, 0.64, 0.34)
    sun.energy = 6.2
    sun.angle = math.radians(0.8)
    ob = bpy.data.objects.new("low_sun", sun)
    ob.rotation_euler = Vector(L.SUN_DIR).normalized().to_track_quat("Z", "Y").to_euler()
    ob.location = Vector(L.SUN_DIR).normalized() * 80
    C.link(ob, coll)
