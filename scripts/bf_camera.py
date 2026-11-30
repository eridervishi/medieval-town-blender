"""The single continuous take: hold low on the wheel, then ease back and rise."""
import bpy
from mathutils import Vector

import bf_layout as L
from bf_common import link, set_interpolation

# time (s) -> fraction of the move
TIMING = [(0.0, 0.0), (11.6, 1.0)]


def _progress(t):
    """Almost still for the first three seconds, then one long ease-in, ease-out."""
    hold_end, move_end = 2.9, 11.5
    drift = 0.012 * min(t, hold_end) / hold_end
    if t <= hold_end:
        return drift
    u = min(1.0, (t - hold_end) / (move_end - hold_end))
    s = u * u * u * (u * (6 * u - 15) + 10)       # smootherstep: no kick at either end
    s = 0.65 * s + 0.35 * u * u * (3 - 2 * u)
    return drift + (1.0 - 0.012) * s


def _bezier(p, s):
    a, b, c, d = (Vector(v) for v in p)
    m = 1 - s
    return a * m**3 + b * 3 * m * m * s + c * 3 * m * s * s + d * s**3


def _aim_progress(t):
    start, end = 2.6, 11.4
    u = min(1.0, max(0.0, (t - start) / (end - start)))
    return u * u * u * (u * (6 * u - 15) + 10) * 0.5 + 0.5 * u * u * (3 - 2 * u)


def build(coll):
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new("TrailerCam")
    cam_data.lens = L.CAM_LENS
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.clip_start = 0.1
    cam_data.clip_end = 3000.0
    cam = bpy.data.objects.new("TrailerCam", cam_data)
    link(cam, coll)

    aim = bpy.data.objects.new("CameraAim", None)
    aim.empty_display_size = 0.5
    link(aim, coll)

    con = cam.constraints.new("TRACK_TO")
    con.target = aim
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"

    a0, a1 = Vector(L.CAM_AIM_START), Vector(L.CAM_AIM_END)
    p0 = Vector(L.CAM_PATH[0])
    # interpolate the view direction, not the far-away aim point, so the pan stays even
    d0 = a0 - p0
    d1 = a1 - Vector(L.CAM_PATH[-1])
    for f in range(1, L.FRAMES + 1):
        t = (f - 1) / L.FPS
        pos = _bezier(L.CAM_PATH, _progress(t))
        cam.location = pos
        cam.keyframe_insert("location", frame=f)
        s = _aim_progress(t)
        direction = d0.normalized().lerp(d1.normalized(), s).normalized()
        dist = d0.length * (1 - s) + 40.0 * s
        aim.location = pos + direction * dist
        aim.keyframe_insert("location", frame=f)
    set_interpolation(cam, "LINEAR")
    set_interpolation(aim, "LINEAR")
    # locked-off cameras for checking motion; the film uses TrailerCam only
    for name, pos, target, lens in (("MotionTest_Quay", (4.4, -6.2, 1.7), (-1.9, 4.0, 2.2), 30.0),
                                    ("MotionTest_Town", (9.0, -6.0, 8.5), (25.5, 36.0, 8.0), 38.0)):
        data = bpy.data.cameras.new(name)
        data.lens, data.sensor_width, data.sensor_fit = lens, 36.0, "HORIZONTAL"
        data.clip_end = 3000.0
        ob = bpy.data.objects.new(name, data)
        ob.location = pos
        ob.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        link(ob, coll)
    scene.camera = cam
    scene.frame_start, scene.frame_end = 1, L.FRAMES
    scene.render.fps = L.FPS
    return cam
