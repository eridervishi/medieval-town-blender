"""Review a rendered frame sequence: heat map of what changes, and crops stepped through time.

    python3 scripts/check_motion.py FRAMES_DIR OUT_PREFIX [name:x,y,w,h:step ...]
"""
import glob
import os
import subprocess
import sys

import numpy as np


def load(path, w, h):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3)


def save(img, path):
    h, w = img.shape[:2]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "-",
                    "-frames:v", "1", "-q:v", "3", path], input=np.ascontiguousarray(img).tobytes(), check=True)


def main():
    folder, prefix = sys.argv[1], sys.argv[2]
    files = sorted(glob.glob(os.path.join(folder, "f*.png")))
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", files[0]], check=True, capture_output=True, text=True).stdout
    w, h = (int(v) for v in probe.strip().split(",")[:2])
    frames = np.stack([load(p, w, h) for p in files])
    lum = frames.astype(np.float32).mean(axis=3)
    # mean frame-to-frame change: immune to slow drift, shows what is actually moving
    delta = np.abs(np.diff(lum, axis=0)).mean(axis=0)
    heat = np.clip(delta / 9.0, 0, 1)[..., None]
    base = np.repeat(lum[0][..., None], 3, axis=2) * 0.55
    over = base * (1 - heat) + np.array([255, 70, 20]) * heat
    save(over.astype(np.uint8), prefix + "_motion.jpg")
    print("frames", len(files), "size", w, h, "moving pixels (>2 levels): %.1f%%" % (100 * (delta > 2).mean()))
    for spec in sys.argv[3:]:
        name, box, step = spec.split(":")
        x, y, cw, ch = (int(v) for v in box.split(","))
        step = int(step)
        idx = [i * step for i in range(6) if i * step < len(files)]
        crops = [frames[i, y:y + ch, x:x + cw] for i in idx]
        while len(crops) % 3:
            crops.append(np.zeros_like(crops[0]))
        rows = [np.concatenate(crops[i:i + 3], axis=1) for i in range(0, len(crops), 3)]
        save(np.concatenate(rows, axis=0), f"{prefix}_{name}.jpg")
        print(name, "mean change per frame %.2f" % delta[y:y + ch, x:x + cw].mean())


main()
