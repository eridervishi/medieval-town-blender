"""Derive single-board atlases from the plank scans, plus end grain and leaf-litter maps.

Output goes to assets/derived/ and is reused if present.
"""
import os

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
OUT = os.path.join(ASSETS, "derived")

# atlas name: (source, boards run vertically in the scan)
BOARDS = {
    "oak_dark": ("dark_wooden_planks", False),
    "oak_warm": ("weathered_brown_planks", False),
    "grey_deck": ("brown_planks_03", True),
    "old_timber": ("weathered_planks", True),
}
ROWS = 4
ROW_H = 256
ROW_W = 1024


def _load(path, data):
    img = bpy.data.images.load(path, check_existing=False)
    if data:
        img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    return arr.reshape(h, w, 4)[::-1].copy()          # top row first


def _save(arr, path, data=False):
    h, w = arr.shape[:2]
    img = bpy.data.images.new("tmp_save", w, h, alpha=False)
    if data:
        img.colorspace_settings.name = "Non-Color"
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :arr.shape[2]] = arr
    rgba = np.ascontiguousarray(rgba[::-1])
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = "PNG" if path.endswith(".png") else "JPEG"
    img.save()
    bpy.data.images.remove(img)


def _resize(a, h, w):
    ys = np.linspace(0, a.shape[0] - 1, h)
    xs = np.linspace(0, a.shape[1] - 1, w)
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
    y1 = np.minimum(y0 + 1, a.shape[0] - 1)
    x1 = np.minimum(x0 + 1, a.shape[1] - 1)
    fy = (ys - y0)[:, None, None]
    fx = (xs - x0)[None, :, None]
    return (a[y0][:, x0] * (1 - fy) * (1 - fx) + a[y0][:, x1] * (1 - fy) * fx
            + a[y1][:, x0] * fy * (1 - fx) + a[y1][:, x1] * fy * fx)


def _boards_in(diff):
    """Row ranges of whole boards, found from the dark seams of a horizontal-board scan."""
    lum = diff[..., :3].mean(axis=2).mean(axis=1)
    k = max(3, len(lum) // 400)
    smooth = np.convolve(np.pad(lum, k, mode="wrap"), np.ones(k) / k, mode="same")[k:-k]
    win = len(lum) // 10
    local = np.convolve(np.pad(smooth, win, mode="wrap"), np.ones(win) / win, mode="same")[win:-win]
    dark = smooth < local - max(0.012, (local - smooth).std() * 1.0)
    seams, i = [], 0
    while i < len(dark):
        if dark[i]:
            j = i
            while j < len(dark) and dark[j]:
                j += 1
            seams.append((i + j) // 2)
            i = j
        else:
            i += 1
    spans = [(a, b) for a, b in zip(seams, seams[1:]) if b - a > len(lum) // 24]
    if len(spans) < 2:
        step = len(lum) // 8
        spans = [(i * step, (i + 1) * step) for i in range(8)]
    return spans


def make_board_atlas(name, source, vertical):
    out = {k: os.path.join(OUT, f"{name}_{k}.jpg") for k in ("diff", "nor", "rough")}
    if all(os.path.exists(p) for p in out.values()):
        return out
    maps = {k: _load(os.path.join(ASSETS, source, f"{k}.jpg"), k != "diff") for k in ("diff", "nor", "rough")}
    if vertical:
        for k in maps:
            maps[k] = np.rot90(maps[k], 1).copy()
        n = maps["nor"]
        nx, ny = n[..., 0] * 2 - 1, n[..., 1] * 2 - 1
        n[..., 0], n[..., 1] = (-ny + 1) / 2, (nx + 1) / 2
    spans = _boards_in(maps["diff"])
    order = np.random.RandomState(7).permutation(len(spans))
    for k, arr in maps.items():
        rows = []
        for i in range(ROWS):
            a, b = spans[order[i % len(spans)]]
            m = max(2, (b - a) // 12)
            rows.append(_resize(arr[a + m:b - m, :, :3], ROW_H, ROW_W))
        _save(np.concatenate(rows, axis=0), out[k], data=k != "diff")
    return out


def _vnoise(h, w, cell, seed):
    rng = np.random.RandomState(seed)
    gh, gw = h // cell + 2, w // cell + 2
    g = rng.rand(gh, gw, 1).astype(np.float32)
    return _resize(g, (gh - 1) * cell, (gw - 1) * cell)[:h, :w, 0]


def make_end_grain():
    out = {k: os.path.join(OUT, f"endgrain_{k}.jpg") for k in ("diff", "nor", "rough")}
    if all(os.path.exists(p) for p in out.values()):
        return out
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    cx, cy = 0.46, 0.56
    wob = (_vnoise(n, n, 96, 3) - 0.5) * 0.07 + (_vnoise(n, n, 24, 4) - 0.5) * 0.012
    r = np.hypot(xx - cx, yy - cy) + wob
    warped = r + 0.011 * np.sin(r * 41) + 0.006 * np.sin(r * 97 + 1.7)      # uneven growth years
    rings = 0.5 + 0.5 * np.sin(warped * 260 + 2 * _vnoise(n, n, 64, 5))
    late = np.clip((rings - 0.55) * 1.9, 0, 1) * (0.35 + 0.65 * _vnoise(n, n, 48, 13))
    ang = np.arctan2(yy - cy, xx - cx)
    rays = np.clip(np.sin(ang * 97 + 9 * _vnoise(n, n, 32, 6)) - 0.93, 0, 1) * 12
    cracks = np.zeros_like(r)
    rng = np.random.RandomState(11)
    for _ in range(9):
        a0 = rng.uniform(-np.pi, np.pi)
        da = np.angle(np.exp(1j * (ang - a0 - (_vnoise(n, n, 40, 8) - 0.5) * 0.5)))
        start, stop = rng.uniform(0.02, 0.2), rng.uniform(0.28, 0.7)
        width = 0.0035 * np.clip((r - start) / 0.2, 0.2, 1)
        cracks = np.maximum(cracks, np.where((r > start) & (r < stop), np.clip(1 - np.abs(da) * r / width, 0, 1), 0))
    grime = _vnoise(n, n, 128, 9) * 0.6 + _vnoise(n, n, 8, 10) * 0.4
    base = np.array([0.36, 0.29, 0.21], dtype=np.float32)
    dark = np.array([0.21, 0.16, 0.11], dtype=np.float32)
    col = base + (dark - base) * late[..., None]
    col += rays[..., None] * 0.07
    col *= (0.55 + 0.8 * grime)[..., None] * (0.85 + 0.3 * _vnoise(n, n, 3, 14))[..., None]
    col *= (1 - 0.8 * cracks)[..., None]
    height = late * 0.35 - cracks * 1.6 + (_vnoise(n, n, 4, 12) - 0.5) * 0.35
    gx = np.gradient(height, axis=1)
    gy = -np.gradient(height, axis=0)
    nor = np.dstack([-gx * 3.0, -gy * 3.0, np.ones_like(height)])
    nor /= np.linalg.norm(nor, axis=2, keepdims=True)
    _save(np.clip(col, 0, 1), out["diff"])
    _save((nor * 0.5 + 0.5).astype(np.float32), out["nor"], data=True)
    rough = np.clip(0.75 + 0.2 * (grime - 0.5), 0, 1)
    _save(np.dstack([rough] * 3).astype(np.float32), out["rough"], data=True)
    return out


def build():
    os.makedirs(OUT, exist_ok=True)
    result = {name: make_board_atlas(name, *spec) for name, spec in BOARDS.items()}
    result["endgrain"] = make_end_grain()
    return result
