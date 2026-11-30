"""Mesh and scene helpers shared by every Bellford build module."""
import math
import random

import bmesh
import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Vector, noise


def collection(name, parent=None):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(coll)
    return coll


def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def empty(name, loc=(0, 0, 0), coll=None, size=0.3):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    o.empty_display_size = size
    return link(o, coll)


def parent_keep(child, parent):
    bpy.context.view_layer.update()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def channelbag(obj_or_id):
    ad = obj_or_id.animation_data
    if not ad or not ad.action or not ad.action_slot:
        return None
    return anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)


def set_interpolation(idblock, mode, extrapolate=False):
    bag = channelbag(idblock)
    if bag is None:
        return
    for fc in bag.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = mode
        if extrapolate:
            fc.extrapolation = "LINEAR"
        fc.update()


class Builder:
    """Accumulates geometry with per-loop UVs (in metres) and material slots."""

    def __init__(self, seed=0):
        self.verts = []
        self.faces = []
        self.uvs = []
        self.mats = []
        self.fmat = []
        self.smooth = []
        self.tones = []
        self.tone = 0.5          # per-vertex "tone" attribute applied to geometry added next
        self.rng = random.Random(seed)

    # -- low level ----------------------------------------------------------
    def slot(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def add(self, verts, faces, uvs, mat, smooth=False):
        base = len(self.verts)
        self.verts.extend(tuple(v) for v in verts)
        self.tones.extend([self.tone] * len(verts))
        s = self.slot(mat)
        for f, uv in zip(faces, uvs):
            self.faces.append([base + i for i in f])
            self.uvs.append(uv)
            self.fmat.append(s)
            self.smooth.append(smooth)

    def poly(self, pts, mat, uv=None, smooth=False, offset=None):
        pts = [Vector(p) for p in pts]
        if uv is None:
            uv = planar_uv(pts, offset or (0, 0))
        self.add(pts, [list(range(len(pts)))], [uv], mat, smooth)

    # -- solids -------------------------------------------------------------
    def box(self, center, size, mat, rot=None, jitter=0.0, uv_offset=None, endmat=None, end_axis=None):
        """Axis box; `rot` is a 3x3 matrix. `end_axis` (0,1,2) gets `endmat` on its two caps."""
        c = Vector(center)
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        r = rot or Matrix.Identity(3)
        rng = self.rng
        local = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    j = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * jitter
                    local.append(Vector((sx * hx, sy * hy, sz * hz)) + j)
        verts = [c + r @ v for v in local]
        # index = 4*ix + 2*iy + iz
        faces = [
            (0, (0, 1, 3, 2)), (0, (4, 6, 7, 5)),
            (1, (0, 4, 5, 1)), (1, (2, 3, 7, 6)),
            (2, (0, 2, 6, 4)), (2, (1, 5, 7, 3)),
        ]
        off = uv_offset or (rng.uniform(0, 20), rng.uniform(0, 20))
        longest = max(range(3), key=lambda i: size[i])
        for axis, f in faces:
            ua, va = [i for i in range(3) if i != axis]
            if va == longest:          # grain runs along U
                ua, va = va, ua
            uv = [(local[i][ua] + off[0], local[i][va] + off[1]) for i in f]
            m = mat
            if is_wood(mat):           # keep each face inside one board of the 4-row atlas
                row = (int(off[1]) + axis) % 4
                span = max(size[va], 1e-3)
                uv = [(local[i][ua] + off[0], (row + 0.04 + 0.92 * (local[i][va] / span + 0.5)) / 4) for i in f]
            if endmat is not None and axis == (longest if end_axis is None else end_axis):
                m = endmat
                a, b = [i for i in range(3) if i != axis]
                sa, sb = max(size[a], 1e-3), max(size[b], 1e-3)
                uv = [(local[i][a] / sa + 0.5, local[i][b] / sb + 0.5) for i in f]
            self.add([verts[i] for i in f], [[0, 1, 2, 3]], [uv], m)

    def beam(self, p0, p1, w, h, mat, endmat=None, up=(0, 0, 1), jitter=0.004, roll=0.0):
        """A squared timber from p0 to p1: `w` across, `h` along `up`."""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        length = d.length
        if length < 1e-5:
            return
        x = d / length
        u = Vector(up)
        if abs(x.dot(u.normalized())) > 0.98:
            u = Vector((0, 1, 0)) if abs(x.y) < 0.9 else Vector((1, 0, 0))
        y = u.cross(x).normalized()
        z = x.cross(y).normalized()
        m = Matrix((x, y, z)).transposed()
        if roll:
            m = Matrix.Rotation(roll, 3, x) @ m
        self.box((p0 + p1) / 2, (length, w, h), mat, rot=m, jitter=jitter,
                 endmat=endmat, end_axis=0)

    def cylinder(self, p0, p1, r0, mat, r1=None, seg=16, cap=True, endmat=None, smooth=True, wobble=0.0):
        p0, p1 = Vector(p0), Vector(p1)
        r1 = r0 if r1 is None else r1
        d = p1 - p0
        length = d.length
        z = d / length
        x = z.orthogonal().normalized()
        y = z.cross(x)
        rng = self.rng
        off = (rng.uniform(0, 20), rng.uniform(0, 20))
        ring0, ring1 = [], []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            dirv = x * math.cos(a) + y * math.sin(a)
            w0 = 1 + rng.uniform(-wobble, wobble)
            ring0.append(p0 + dirv * r0 * w0)
            ring1.append(p1 + dirv * r1 * w0)
        circ = 2 * math.pi * max(r0, r1)
        if is_wood(mat):
            circ, off = 1.0, (off[0], 0.0)
        for i in range(seg):
            j = (i + 1) % seg
            u0, u1 = i / seg * circ, (i + 1) / seg * circ
            self.add([ring0[i], ring0[j], ring1[j], ring1[i]], [[0, 1, 2, 3]],
                     [[(off[0], u0 + off[1]), (off[0], u1 + off[1]),
                       (off[0] + length, u1 + off[1]), (off[0] + length, u0 + off[1])]], mat, smooth)
        if cap:
            m = endmat or mat
            for ring, flip in ((ring0, True), (ring1, False)):
                idx = list(range(seg))
                uv = [(0.5 + 0.5 * math.cos(2 * math.pi * i / seg), 0.5 + 0.5 * math.sin(2 * math.pi * i / seg))
                      for i in idx]
                if flip:
                    idx = idx[::-1]
                    uv = uv[::-1]
                self.add([ring[i] for i in idx], [list(range(seg))], [uv], m, False)

    def lathe(self, center, profile, mat, seg=32, smooth=True, closed_top=False, angle=2 * math.pi,
              start=0.0, uv_scale=1.0):
        """Revolve [(radius, z), ...] about the vertical through `center`."""
        c = Vector(center)
        full = abs(angle - 2 * math.pi) < 1e-5
        n = seg if full else seg + 1
        rings = []
        for r, z in profile:
            ring = []
            for i in range(n):
                a = start + angle * i / seg
                ring.append(c + Vector((r * math.cos(a), r * math.sin(a), z)))
            rings.append(ring)
        run = 0.0
        rmax = max(r for r, _ in profile)
        for k in range(len(profile) - 1):
            r0, z0 = profile[k]
            r1, z1 = profile[k + 1]
            step = math.hypot(r1 - r0, z1 - z0)
            for i in range(seg):
                j = (i + 1) % n
                u0 = angle * i / seg * rmax * uv_scale
                u1 = angle * (i + 1) / seg * rmax * uv_scale
                v0, v1 = run * uv_scale, (run + step) * uv_scale
                pts = [rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]]
                uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                if r1 < 1e-4:
                    pts, uv = pts[:3], uv[:3]
                self.add(pts, [list(range(len(pts)))], [uv], mat, smooth)
            run += step
        if closed_top and full:
            self.add(rings[-1], [list(range(n))], [planar_uv(rings[-1])], mat, False)

    def prism(self, outline, depth_vec, mat, endmat=None):
        """Extrude a planar polygon `outline` by `depth_vec`."""
        a = [Vector(p) for p in outline]
        d = Vector(depth_vec)
        b = [p + d for p in a]
        n = len(a)
        self.poly(a[::-1], endmat or mat)
        self.poly(b, endmat or mat)
        for i in range(n):
            j = (i + 1) % n
            self.poly([a[i], a[j], b[j], b[i]], mat)

    def grid(self, fn, nu, nv, mat, uv_scale=(1, 1), smooth=True):
        """Surface from fn(u, v) with u, v in 0..1."""
        pts = [[Vector(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
        base = len(self.verts)
        for i in range(nu + 1):
            for j in range(nv + 1):
                self.verts.append(tuple(pts[i][j]))
                self.tones.append(self.tone)
        s = self.slot(mat)
        for i in range(nu):
            for j in range(nv):
                idx = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                self.faces.append([base + a * (nv + 1) + b for a, b in idx])
                self.uvs.append([(a / nu * uv_scale[0], b / nv * uv_scale[1]) for a, b in idx])
                self.fmat.append(s)
                self.smooth.append(smooth)

    # -- output -------------------------------------------------------------
    def mesh(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        uvl = me.uv_layers.new(name="UVMap")
        flat = [c for face in self.uvs for uv in face for c in uv]
        uvl.data.foreach_set("uv", flat)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.fmat)
        me.polygons.foreach_set("use_smooth", self.smooth)
        me.update()
        set_point_attribute(me, "tone", self.tones)
        return me

    def object(self, name, coll=None, loc=None):
        me = self.mesh(name)
        o = bpy.data.objects.new(name, me)
        if loc is not None:
            # keep geometry in place while moving the origin to `loc`
            me.transform(Matrix.Translation(-Vector(loc)))
            o.location = loc
        return link(o, coll)


def is_wood(mat):
    return mat is not None and hasattr(mat, "get") and bool(mat.get("wood"))


def planar_uv(pts, offset=(0, 0)):
    pts = [Vector(p) for p in pts]
    n = Vector((0, 0, 0))
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
    if n.length < 1e-9:
        n = Vector((0, 0, 1))
    n.normalize()
    if abs(n.z) > 0.9:
        u, v = Vector((1, 0, 0)), Vector((0, 1, 0))
    else:
        u = Vector((0, 0, 1)).cross(n).normalized()
        v = n.cross(u)
    return [(p.dot(u) + offset[0], p.dot(v) + offset[1]) for p in pts]


def curve_object(name, points, radius, mat, coll=None, resolution=3, cyclic=False, radii=None, smooth_type="POLY"):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = resolution
    cu.use_fill_caps = True
    sp = cu.splines.new(smooth_type)
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (p[0], p[1], p[2], 1)
        if radii:
            sp.points[i].radius = radii[i]
    sp.use_cyclic_u = cyclic
    if mat:
        cu.materials.append(mat)
    o = bpy.data.objects.new(name, cu)
    return link(o, coll)


def instance(src, name, loc, rot=(0, 0, 0), scale=(1, 1, 1), coll=None):
    o = bpy.data.objects.new(name, src.data if isinstance(src, bpy.types.Object) else src)
    o.location = loc
    o.rotation_euler = rot
    o.scale = scale if isinstance(scale, (tuple, list)) else (scale,) * 3
    return link(o, coll)


def displace_noise(me, amount, scale, seed=0):
    """Push vertices along their normals by fractal noise (for chipped stone, sacks)."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    off = Vector((seed * 7.13, seed * 3.7, seed * 1.9))
    for v in bm.verts:
        n = noise.fractal(v.co * scale + off, 1.0, 2.0, 3)
        v.co += v.normal * n * amount
    bm.to_mesh(me)
    bm.free()
    me.update()


def set_point_attribute(me, name, values):
    att = me.attributes.get(name) or me.attributes.new(name, "FLOAT", "POINT")
    att.data.foreach_set("value", values)
