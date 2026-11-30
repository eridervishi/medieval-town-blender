"""Scan a rendered sequence for broken or outlier frames.  python3 scripts/check_frames.py DIR"""
import struct
import subprocess
import sys

import numpy as np

W, H = 480, 240
folder = sys.argv[1]
bad_size = []
for i in range(1, 289):
    with open(f"{folder}/f{i:04d}.png", "rb") as f:
        head = f.read(24)
    if struct.unpack(">II", head[16:24]) != (1920, 960):
        bad_size.append(i)
raw = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-framerate", "24", "-i", f"{folder}/f%04d.png", "-vf",
                      f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"], check=True,
                     capture_output=True).stdout
x = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
mean = x.mean(axis=(1, 2))
diff = np.abs(np.diff(x, axis=0)).mean(axis=(1, 2))
# compare each change with its neighbours: a glitch frame stands out against the local motion
local = np.array([np.median(diff[max(0, i - 6):i + 7]) for i in range(len(diff))])
ratio = diff / np.maximum(local, 0.5)
print("frames decoded", len(x), "| wrong size", bad_size)
print("luma mean range %.1f..%.1f | largest step %.2f" % (mean.min(), mean.max(), np.abs(np.diff(mean)).max()))
print("near-black frames", [int(i) + 1 for i in np.where(mean < 20)[0]])
print("duplicate neighbours", [int(i) + 1 for i in np.where(diff < 0.05)[0]])
print("outlier changes (>1.6x local)", [(int(i) + 1, round(float(ratio[i]), 2)) for i in np.where(ratio > 1.6)[0]])
print("change per frame: min %.2f median %.2f max %.2f at frame %d" % (diff.min(), np.median(diff), diff.max(), diff.argmax() + 1))
