"""Rebuild the whole Bellford scene from nothing.

With bellford_after_rain.blend open, in Blender's Python console:
    exec(open(bpy.path.abspath("//scripts/build_all.py")).read()); build()
Or from the repository folder:
    blender -b --factory-startup --python-exit-code 1 --python scripts/build_all.py
"""
import importlib
import os
import sys
import time

import bpy

if "__file__" in globals():
    SCRIPTS = os.path.dirname(os.path.abspath(__file__))
else:                       # exec'd from the console: next to the open .blend, else the working directory
    SCRIPTS = os.path.join(os.path.dirname(bpy.data.filepath) if bpy.data.filepath else os.getcwd(), "scripts")
BLEND = os.path.join(os.path.dirname(SCRIPTS), "bellford_after_rain.blend")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

ORDER = ("bf_layout", "bf_common", "bf_textures", "bf_materials", "bf_nodes", "bf_arch", "bf_props", "bf_quay",
         "bf_boat", "bf_mill", "bf_water", "bf_bridge", "bf_town", "bf_castle", "bf_landscape", "bf_smoke",
         "bf_light", "bf_camera", "bf_render", "bf_finish")

DATA = ("objects", "meshes", "curves", "materials", "textures", "images", "node_groups", "actions", "lights",
        "cameras", "worlds", "collections", "shape_keys", "speakers", "sounds", "lattices", "armatures", "texts")


def wipe():
    scene = bpy.context.scene
    if scene.sequence_editor:
        scene.sequence_editor_clear()
    for kind in DATA:
        coll = getattr(bpy.data, kind)
        if kind == "shape_keys":
            continue
        ids = [i for i in coll]
        if ids:
            bpy.data.batch_remove(ids)


def modules():
    mods = {}
    for name in ORDER:
        if not os.path.exists(os.path.join(SCRIPTS, name + ".py")):
            continue
        mod = importlib.import_module(name)
        mods[name] = importlib.reload(mod)
    return mods


def build(save=True, skip=()):
    t0 = time.time()
    wipe()
    m = modules()
    scene = bpy.context.scene
    parent = m["bf_common"].collection("Bellford")
    M = m["bf_materials"].build()
    timing = {}

    def step(name, fn):
        if name in skip or name not in m:
            return None
        t = time.time()
        result = fn(m[name])
        timing[name] = round(time.time() - t, 2)
        return result

    mill = step("bf_mill", lambda x: x.build(M, parent))
    step("bf_quay", lambda x: x.build(M, parent, mill["hoist"]))
    step("bf_boat", lambda x: x.build(M, parent))
    step("bf_water", lambda x: x.build(M, parent))
    step("bf_bridge", lambda x: x.build(M, parent))
    chimneys = list(mill["smoke"]) if mill else []
    chimneys += step("bf_town", lambda x: x.build(M, parent)) or []
    chimneys += step("bf_castle", lambda x: x.build(M, parent)) or []
    chimneys += step("bf_landscape", lambda x: x.build(M, parent)) or []
    step("bf_light", lambda x: x.build(parent))
    cam = step("bf_camera", lambda x: x.build(m["bf_common"].collection("Camera", parent)))
    step("bf_smoke", lambda x: x.build(M, parent, chimneys, cam))
    step("bf_render", lambda x: x.build())
    scene.frame_set(1)
    step("bf_finish", lambda x: x.build())
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    stats = {"objects": len(bpy.data.objects), "meshes": len(bpy.data.meshes),
             "verts": sum(len(me.vertices) for me in bpy.data.meshes), "seconds": round(time.time() - t0, 1),
             "steps": timing}
    return stats


if globals().get("__name__") == "__main__":
    print(build())
