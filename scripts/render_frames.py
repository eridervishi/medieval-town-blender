"""Render frames of the saved scene in a background Blender.

blender -b bellford_after_rain.blend --python scripts/render_frames.py -- \
    --out DIR --frames 1,100 | --range 1-288 [--scale 50] [--samples 64] [--camera NAME] [--keep]
Existing frames are skipped, so an interrupted run can simply be started again.
"""
import argparse
import os
import sys
import time

import bpy


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames")
    ap.add_argument("--range")
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int)
    ap.add_argument("--threshold", type=float)
    ap.add_argument("--camera")
    ap.add_argument("--no-motion-blur", action="store_true")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--border", help="x0,x1,y0,y1 as fractions from bottom-left, for close checks")
    ap.add_argument("--set", action="append", default=[], help="scene.cycles.NAME=VALUE overrides for tests")
    a = ap.parse_args(argv)
    scene = bpy.context.scene

    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    scene.cycles.device = "GPU"

    scene.render.resolution_percentage = a.scale
    if a.samples:
        scene.cycles.samples = a.samples
        scene.cycles.adaptive_min_samples = min(a.samples, scene.cycles.adaptive_min_samples)
    if a.threshold:
        scene.cycles.adaptive_threshold = a.threshold
    if a.camera:
        scene.camera = bpy.data.objects[a.camera]
    if a.no_motion_blur:
        scene.render.use_motion_blur = False
    for item in a.set:
        name, value = item.split("=")
        current = getattr(scene.cycles, name)
        setattr(scene.cycles, name, type(current)(float(value)) if not isinstance(current, str) else value)
    if a.border:
        r = scene.render
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (float(v) for v in a.border.split(","))
    if a.range:
        lo, hi = (int(v) for v in a.range.split("-"))
        frames = list(range(lo, hi + 1))
    else:
        frames = [int(v) for v in a.frames.split(",")]
    os.makedirs(a.out, exist_ok=True)
    for f in frames:
        path = os.path.join(a.out, f"f{f:04d}.png")
        if os.path.exists(path) and os.path.getsize(path) > 0 and not a.overwrite:
            continue
        t0 = time.time()
        scene.frame_set(f)
        scene.render.filepath = path + ".part.png"
        bpy.ops.render.render(write_still=True)
        os.replace(path + ".part.png", path)
        print(f"BF_FRAME {f} {time.time() - t0:.1f}s", flush=True)
    print("BF_DONE", flush=True)


main()
