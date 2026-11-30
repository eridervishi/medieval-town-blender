"""Reopen check:  blender -b FILE.blend --python scripts/verify_blend.py

Confirms the file stands alone and that each moving system really changes between frames
(evaluated geometry and instances, not just the presence of keyframes).
"""
import os
import sys

import bpy
from mathutils import Vector

FRAMES = (1, 60, 111, 190, 288)
problems = []


def check(ok, text):
    print(("OK   " if ok else "FAIL ") + text)
    if not ok:
        problems.append(text)


images = [i for i in bpy.data.images if i.source == "FILE"]
check(all(i.packed_file for i in images), f"{len(images)} images, all packed")
check(all(s.packed_file for s in bpy.data.sounds) and len(bpy.data.sounds) == 1, "soundtrack packed")
check(not bpy.data.libraries, "no linked libraries")
check(not bpy.data.cache_files, "no external caches")
missing = [p for p in bpy.utils.blend_paths(absolute=True, packed=False) if not os.path.exists(p)]
check(not missing, f"no missing external paths {missing[:3]}")
sc = bpy.context.scene
check((sc.frame_start, sc.frame_end, sc.render.fps) == (1, 288, 24), "frames 1-288 at 24 fps")
check((sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage) == (1920, 960, 100), "1920x960")
check(sc.camera.name == "TrailerCam", "film camera active")


def verts(name, dg):
    ev = bpy.data.objects[name].evaluated_get(dg)
    me = ev.to_mesh()
    out = [ev.matrix_world @ v.co for v in me.vertices][::7]
    ev.to_mesh_clear()
    return out


def instances(dg, owner):
    out = []
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent and inst.parent.original.name == owner:
            out.append(inst.matrix_world.translation.copy())
            if len(out) >= 400:
                break
    return out


probes = {
    "camera": lambda dg: [sc.camera.matrix_world.translation.copy()],
    "wheel turns": lambda dg: [bpy.data.objects["wheel_rotor"].evaluated_get(dg).matrix_world @ Vector((0, 0, 2.4))],
    "boat bobs": lambda dg: [bpy.data.objects["wherry_hull"].evaluated_get(dg).matrix_world @ Vector((0.8, 2.0, 0.5))],
    "sail foot": lambda dg: verts("wherry_sail_foot", dg),
    "mooring line": lambda dg: verts("mooring_line", dg),
    "hoist sack": lambda dg: [bpy.data.objects["hoist_sack"].evaluated_get(dg).matrix_world.translation.copy()],
    "river churn": lambda dg: [v for v in verts("river", dg) if -4.6 < v.x < -3.4 and 1.5 < v.y < 4.5][:300],
    "spill spray": lambda dg: instances(dg, "spray_runoff"),
    "paddle splash": lambda dg: instances(dg, "spray_slap"),
    "leaf on water": lambda dg: [bpy.data.objects["leaf_000"].evaluated_get(dg).matrix_world.translation.copy()],
    "market canvas": lambda dg: verts("stall_1_awning", dg),
    "gate banner": lambda dg: verts("gate_banner", dg),
    "pennant": lambda dg: verts("bell_tower_pennant", dg),
    "tree leaves": lambda dg: instances(dg, "tree_crown_000"),
    "willow": lambda dg: verts("willow_quay", dg),
    "smoke": lambda dg: instances(dg, "chimney_smoke"),
    "bell": lambda dg: [bpy.data.objects["bell"].evaluated_get(dg).matrix_world @ Vector((0, 0, -1.3))],
}
samples = {k: [] for k in probes}
for frame in FRAMES:
    sc.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    for name, probe in probes.items():
        samples[name].append([v.copy() for v in probe(dg)])
for name, series in samples.items():
    if not all(series):
        check(False, f"{name}: nothing to sample")
        continue
    move = max(max((a - b).length for a, b in zip(series[0], other)) for other in series[1:])
    check(move > 0.005, f"{name}: moves up to {move:.3f} m across sampled frames")

sc.frame_set(1)
a = bpy.data.objects["wheel_rotor"].rotation_euler.x
sc.frame_set(25)
b = bpy.data.objects["wheel_rotor"].rotation_euler.x
check(abs((b - a) - 0.7853981) < 0.01, f"wheel speed {57.2958 * (b - a):.1f} deg/s about a fixed axle")
print("VERIFY", "PASSED" if not problems else f"FAILED ({len(problems)})")
