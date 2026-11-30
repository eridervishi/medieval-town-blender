"""Download the CC0 Poly Haven textures and sky used by the scene.

Each asset goes into its own folder under assets/. Files are checked against the
MD5 the Poly Haven API publishes. Writes assets/manifest.json for CREDITS.md.
Run: python3 -I scripts/fetch_assets.py
"""
import hashlib
import json
import os
import sys
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
UA = "asset-fetch/1.0"

# id: resolution
TEXTURES = {
    "grey_roof_tiles_02": "2k",
    "yellow_stone_wall": "2k",
    "rustic_stone_wall": "2k",
    "rough_block_wall": "2k",
    "weathered_brown_planks": "2k",
    "weathered_planks": "2k",
    "dark_wooden_planks": "2k",
    "brown_planks_03": "1k",
    "worn_plaster_wall": "2k",
    "yellow_plaster": "1k",
    "clay_plaster": "1k",
    "cobblestone_floor_08": "2k",
    "brown_mud_leaves_01": "2k",
    "sparse_grass": "1k",
    "leafy_grass": "1k",
    "rough_linen": "1k",
    "hessian_230": "1k",
    "bark_brown_02": "1k",
    "mossy_rock": "2k",
    "rusty_metal_04": "1k",
}
MAPS = {"Diffuse": "diff", "nor_gl": "nor", "Rough": "rough"}
HDRI = {"evening_road_01_puresky": "4k"}


def get(url):
    # curl rather than urllib: urllib stalls for minutes per request on this network
    return subprocess.run(["curl", "-sSf", "-m", "180", "--retry", "3", "-A", UA, url],
                          check=True, capture_output=True).stdout


def save(url, md5, path):
    if os.path.exists(path):
        with open(path, "rb") as f:
            if hashlib.md5(f.read()).hexdigest() == md5:
                return os.path.getsize(path)
    data = get(url)
    got = hashlib.md5(data).hexdigest()
    if got != md5:
        raise RuntimeError(f"md5 mismatch for {url}: {got} != {md5}")
    with open(path, "wb") as f:
        f.write(data)
    return len(data)


def info(asset):
    return json.loads(get(f"https://api.polyhaven.com/info/{asset}"))


def main():
    manifest = []
    for asset, res in TEXTURES.items():
        files = json.loads(get(f"https://api.polyhaven.com/files/{asset}"))
        folder = os.path.join(ASSETS, asset)
        os.makedirs(folder, exist_ok=True)
        got = []
        for key, short in MAPS.items():
            if key not in files:
                print("  missing map", asset, key, file=sys.stderr)
                continue
            entry = files[key][res]["jpg"]
            name = f"{short}.jpg"
            size = save(entry["url"], entry["md5"], os.path.join(folder, name))
            got.append({"file": f"{asset}/{name}", "url": entry["url"], "bytes": size})
        meta = info(asset)
        manifest.append({"id": asset, "name": meta.get("name"), "authors": meta.get("authors"),
                         "type": "texture", "res": res, "files": got})
        print(asset, res, sum(g["bytes"] for g in got) // 1024, "KB", flush=True)
    for asset, res in HDRI.items():
        files = json.loads(get(f"https://api.polyhaven.com/files/{asset}"))
        folder = os.path.join(ASSETS, asset)
        os.makedirs(folder, exist_ok=True)
        entry = files["hdri"][res]["exr"]
        size = save(entry["url"], entry["md5"], os.path.join(folder, "sky.exr"))
        meta = info(asset)
        manifest.append({"id": asset, "name": meta.get("name"), "authors": meta.get("authors"),
                         "type": "hdri", "res": res,
                         "files": [{"file": f"{asset}/sky.exr", "url": entry["url"], "bytes": size}]})
        print(asset, res, size // 1024, "KB", flush=True)
    with open(os.path.join(ASSETS, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    total = sum(x["bytes"] for m in manifest for x in m["files"])
    print("total MB", total / 1e6)


if __name__ == "__main__":
    main()
