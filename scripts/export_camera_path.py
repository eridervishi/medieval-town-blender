"""Write the film camera's per-frame position and view direction for make_audio.py.

blender -b bellford_after_rain.blend --python scripts/export_camera_path.py
"""
import json
import os

import bpy
from mathutils import Vector

scene = bpy.context.scene
camera = bpy.data.objects["TrailerCam"]
rows = []
for frame in range(scene.frame_start, scene.frame_end + 1):
    scene.frame_set(frame)
    m = camera.matrix_world
    pos = m.translation
    forward = (m.to_3x3() @ Vector((0, 0, -1))).normalized()
    rows.append([round(v, 4) for v in (pos.x, pos.y, pos.z, forward.x, forward.y, forward.z)])
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "camera_path.json")
with open(out, "w") as f:
    json.dump(rows, f)
print("wrote", out, len(rows), "frames")
