"""Last touches that make the .blend self-contained and pleasant to open."""
import json
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO = os.path.join(ROOT, "out", "bellford_audio.wav")

README = """Bellford after rain - an original medieval river town.

Film camera: TrailerCam, frames 1-288 at 24 fps, 1920x960 (Cycles).
MotionTest_Quay / MotionTest_Town are locked-off check cameras.

Everything that moves is stored in the file: keyframes (camera, wheel, boat, sail shape keys,
people, leaves on the water) and geometry-node groups driven by scene time (spray, smoke,
cloth, foliage, churned water). There are no simulation caches or script handlers.

BF_Time (shader group) is the clock for the moving water materials.
Gust timing lives in the generator scripts (scripts/bf_layout.py: GUSTS, GUST_DELAY).
The soundtrack is on the sequencer, channel 1, packed.

Rebuild from nothing: run scripts/build_all.py, then build().
"""


def text(name, body):
    block = bpy.data.texts.get(name) or bpy.data.texts.new(name)
    block.clear()
    block.write(body)


def credits_text():
    path = os.path.join(ROOT, "CREDITS.md")
    if os.path.exists(path):
        with open(path) as f:
            text("CREDITS", f.read())


def sound():
    scene = bpy.context.scene
    if not os.path.exists(AUDIO):
        return False
    if scene.sequence_editor:
        scene.sequence_editor_clear()
    editor = scene.sequence_editor_create()
    strip = editor.strips.new_sound("bellford_soundscape", AUDIO, 1, 1)
    strip.sound.pack()
    scene.render.use_sequencer = False        # the strip is for playback and export, not compositing
    scene.sync_mode = "AUDIO_SYNC"
    return True


def viewport():
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.region_3d.view_perspective = "CAMERA"
                space.shading.type = "SOLID"
                space.shading.color_type = "TEXTURE"
                space.clip_end = 3000.0
    for workspace in bpy.data.workspaces:
        if hasattr(workspace, "sequencer_scene"):
            workspace.sequencer_scene = bpy.context.scene


def build():
    text("README", README)
    credits_text()
    sound()
    viewport()
    bpy.ops.file.pack_all()
