# Bellford: a medieval river town in Blender

A fortified French river town just after rain: a working watermill, a flour quay and moored wherry,
a stone bridge, a market street and a hilltop gatehouse. One continuous 12-second shot, rendered in
Cycles at 1920×960.

![The town at the end of the shot](docs/town.jpg)
![The millwheel at the start](docs/wheel.jpg)
![The quay as the camera pulls back](docs/quay.jpg)

**Watch:** [1920×960](out/bellford_after_rain_1920x960.mp4) · [960×480](out/bellford_after_rain_960x480.mp4) (with sound)

## Getting the files

The `.blend` is stored with [Git LFS](https://git-lfs.com). Install it before cloning:

    git lfs install
    git clone https://github.com/eridervishi/medieval-town-blender.git

GitHub's "Download ZIP" gives only a small pointer instead of the `.blend`.

| Path | What it is |
|---|---|
| `bellford_after_rain.blend` | Packed, editable scene (Blender 5.2.3). Textures, sky and soundtrack are inside. |
| `out/` | The film in two sizes and the soundtrack |
| `scripts/` | Everything that generates the scene, sound and film |
| `CREDITS.md` | Sourced assets |

## In the .blend

- `TrailerCam` is the film camera. `MotionTest_Quay` and `MotionTest_Town` are locked-off check cameras.
- Collections under `Bellford`: Mill, Quay, Wherry, Water, Bridge, Town, Castle, Landscape, Smoke, Lights, Camera.
- The wheel is one object, `wheel_rotor`, turning about its own X axis at 45 degrees a second.
- Motion is stored in the file: keyframes, shape keys and geometry-node groups on scene time. No simulation caches or handlers.
- Cycles, 64 samples with adaptive sampling and OpenImageDenoise, fixed seed, motion blur 0.4 shutter, AgX.

## Rebuilding from scripts

Dimensions, camera path, sun and gust timing are in `scripts/bf_layout.py`. Rebuilding overwrites the
`.blend`, including hand edits, so save a copy first. Fetch the textures and sky once (needs `curl`):

    python3 scripts/fetch_assets.py

Then build:

    blender -b --factory-startup --python-exit-code 1 --python scripts/build_all.py

If you changed the camera, wheel speed or gusts, redo the sound and build again (needs `numpy`):

    blender -b bellford_after_rain.blend --python scripts/export_camera_path.py
    python3 scripts/make_audio.py out/bellford_audio.wav

## Rendering the film

Needs `ffmpeg`. `scripts/render_final.sh` sets the path to Blender on macOS and
`scripts/render_frames.py` selects the Metal GPU; change both on other systems. About 3 hours on an M2 Pro.

    mkdir -p renders && cp bellford_after_rain.blend renders/final_source.blend
    sh scripts/render_final.sh
    sh scripts/encode.sh renders/final

Checks:

    blender -b bellford_after_rain.blend --python scripts/verify_blend.py
    sh scripts/verify_film.sh out/bellford_after_rain_1920x960.mp4 /tmp/seek

## Licence

Scripts: MIT (`LICENSE`). Scene, film, sound and images: CC BY 4.0 (`LICENSE-ASSETS.md`).
Textures and sky: CC0 from Poly Haven.
