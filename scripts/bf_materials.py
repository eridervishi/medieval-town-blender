"""All Bellford materials. `build()` returns {name: material}."""
import math
import os

import bpy

import bf_textures

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")

HAZE_COLOR = (0.30, 0.38, 0.50)
_images = {}


def image(path, data=False):
    key = (path, data)
    if key not in _images:
        img = bpy.data.images.load(path, check_existing=False)
        rel = os.path.relpath(path, ASSETS)
        img.name = rel.replace(os.sep, "_").rsplit(".", 1)[0]
        if data:
            img.colorspace_settings.name = "Non-Color"
        _images[key] = img
    return _images[key]


def srgb(h):
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    h = h.lstrip("#")
    return tuple(lin(int(h[i:i + 2], 16)) for i in (0, 2, 4))


class Graph:
    """Small helper over a node tree."""

    def __init__(self, tree):
        self.t = tree

    def node(self, kind, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, out, inp):
        self.t.links.new(out, inp)

    def set(self, socket, value):
        if value is None:
            return
        if isinstance(value, bpy.types.NodeSocket):
            self.link(value, socket)
        else:
            socket.default_value = value

    def math(self, op, a=None, b=None, c=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        self.set(n.inputs[2], c)
        return n.outputs[0]

    def vmath(self, op, a=None, b=None, scale=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        if scale is not None:
            self.set(n.inputs[3], scale)
        return n.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs["Vector"]

    def mix(self, fac, a, b, blend="MIX"):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        inp = {s.identifier: s for s in n.inputs}
        self.set(inp["Factor_Float"], fac)
        self.set(inp["A_Color"], _rgba(a))
        self.set(inp["B_Color"], _rgba(b))
        return {s.identifier: s for s in n.outputs}["Result_Color"]

    def fmix(self, fac, a, b):
        return self.math("ADD", a, self.math("MULTIPLY", self.math("SUBTRACT", b, a), fac))

    def step(self, lo, hi, x, to=(0.0, 1.0)):
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.set(n.inputs["Value"], x)
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = to[0]
        n.inputs["To Max"].default_value = to[1]
        return n.outputs["Result"]

    def noise(self, vector, scale, detail=3.0, rough=0.55, w=None, distortion=0.0):
        n = self.node("ShaderNodeTexNoise")
        if w is not None:
            n.noise_dimensions = "4D"
            self.set(n.inputs["W"], w)
        self.set(n.inputs["Vector"], vector)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Factor"]

    def position(self):
        return self.node("ShaderNodeNewGeometry").outputs["Position"]

    def normal(self):
        return self.node("ShaderNodeNewGeometry").outputs["Normal"]

    def sep(self, v):
        n = self.node("ShaderNodeSeparateXYZ")
        self.link(v, n.inputs[0])
        return n.outputs

    def comb(self, x=0.0, y=0.0, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        for s, v in zip(n.inputs, (x, y, z)):
            self.set(s, v)
        return n.outputs[0]

    def tex(self, img, vector, projection="FLAT", blend=0.25):
        n = self.node("ShaderNodeTexImage", image=img)
        if projection == "BOX":
            n.projection = "BOX"
            n.projection_blend = blend
        self.link(vector, n.inputs["Vector"])
        return n.outputs["Color"]

    def uv(self, scale=(1, 1), offset=(0, 0)):
        tc = self.node("ShaderNodeUVMap", uv_map="UVMap")
        m = self.node("ShaderNodeMapping")
        self.link(tc.outputs["UV"], m.inputs["Vector"])
        m.inputs["Scale"].default_value = (scale[0], scale[1], 1)
        m.inputs["Location"].default_value = (offset[0], offset[1], 0)
        return m.outputs["Vector"]

    def obj_coords(self, scale=1.0):
        tc = self.node("ShaderNodeTexCoord")
        return self.vmath("SCALE", tc.outputs["Object"], scale=scale)

    def bump(self, height, strength, distance, normal=None):
        n = self.node("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance
        self.link(height, n.inputs["Height"])
        if normal is not None:
            self.link(normal, n.inputs["Normal"])
        return n.outputs["Normal"]

    def normal_map(self, color, strength=1.0):
        n = self.node("ShaderNodeNormalMap", uv_map="UVMap")
        n.inputs["Strength"].default_value = strength
        self.link(color, n.inputs["Color"])
        return n.outputs["Normal"]


def _rgba(v):
    if v is None or isinstance(v, bpy.types.NodeSocket):
        return v
    return (*v[:3], 1.0)


def new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    g = Graph(m.node_tree)
    out = g.node("ShaderNodeOutputMaterial")
    return m, g, out


def principled(g, color=None, rough=0.6, normal=None, spec=0.5, metallic=0.0, **extra):
    b = g.node("ShaderNodeBsdfPrincipled")
    g.set(b.inputs["Base Color"], _rgba(color))
    g.set(b.inputs["Roughness"], rough)
    g.set(b.inputs["Metallic"], metallic)
    g.set(b.inputs["Specular IOR Level"], spec)
    if normal is not None:
        g.link(normal, b.inputs["Normal"])
    for k, v in extra.items():
        g.set(b.inputs[k.replace("_", " ")], v)
    return b


def wetness(g, color, rough, line=1.0, top=0.5, base=0.0, algae=0.0, puddle_scale=0.7):
    """Rain wetness: soaked near the waterline, sheen on upward faces. Returns color, rough, wet."""
    pos = g.position()
    p = g.sep(pos)
    n = g.sep(g.normal())
    jitter = g.noise(pos, 2.3, 3.0)
    z = g.math("ADD", p["Z"], g.math("MULTIPLY", g.math("SUBTRACT", jitter, 0.5), 0.7))
    low = g.step(0.12, max(0.2, line), z, (1.0, 0.0)) if line else 0.0
    up = g.step(0.35, 0.9, n["Z"])
    patch = g.step(0.40, 0.62, g.noise(pos, puddle_scale, 4.0, 0.6))
    upwet = g.math("MULTIPLY", g.math("MULTIPLY", up, g.math("ADD", 0.35, g.math("MULTIPLY", patch, 0.65))), top)
    wet = g.math("MAXIMUM", g.math("MAXIMUM", low, upwet), base, clamp=True)
    # water darkens porous surfaces and smooths them
    dark = g.mix(1.0, color, (0.46, 0.47, 0.50), "MULTIPLY")
    color = g.mix(g.math("MULTIPLY", wet, 0.9), color, dark)
    if algae:
        band = g.math("MULTIPLY", g.step(0.0, 0.42, z, (1.0, 0.0)),
                      g.step(0.30, 0.65, g.noise(pos, 5.0, 4.0)))
        color = g.mix(g.math("MULTIPLY", band, algae, clamp=True), color, (0.030, 0.050, 0.010))
    shine = g.step(0.35, 1.0, wet)
    rough = g.fmix(shine, rough, g.math("ADD", 0.09, g.math("MULTIPLY", g.noise(pos, 9.0, 2.0), 0.12)))
    return color, rough, wet


def haze_output(g, out, shader, start=45.0, dist=330.0, amount=0.92):
    """Cheap aerial perspective: fade toward the haze colour with view distance."""
    cam = g.node("ShaderNodeCameraData")
    d = g.math("MAXIMUM", g.math("SUBTRACT", cam.outputs["View Distance"], start), 0.0)
    f = g.math("SUBTRACT", 1.0, g.math("EXPONENT", g.math("DIVIDE", d, -dist)))
    f = g.math("MULTIPLY", f, amount)
    lp = g.node("ShaderNodeLightPath")
    f = g.math("MULTIPLY", f, lp.outputs["Is Camera Ray"])
    em = g.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*HAZE_COLOR, 1)
    mix = g.node("ShaderNodeMixShader")
    g.link(f, mix.inputs[0])
    g.link(shader, mix.inputs[1])
    g.link(em.outputs[0], mix.inputs[2])
    g.link(mix.outputs[0], out.inputs["Surface"])


def pbr(name, maps, coords="uv", tile=2.0, tint=(1, 1, 1), sat=1.0, rough_mul=1.0, rough_add=0.0,
        normal=1.0, wet=None, haze=None, vary=0.0, spec=0.5, box_scale=None, tile_v=None):
    """Material from diff/nor/rough maps. `coords` is 'uv' (metres) or 'box' (object space)."""
    m, g, out = new_material(name)
    if isinstance(maps, str):
        maps = {k: os.path.join(ASSETS, maps, f"{k}.jpg") for k in ("diff", "nor", "rough")}
    if coords == "uv":
        vec = g.uv((1.0 / tile, 1.0 / (tile_v or tile)))
        proj = "FLAT"
    else:
        vec = g.obj_coords(1.0 / tile)
        proj = "BOX"
    color = g.tex(image(maps["diff"]), vec, proj)
    rough = g.tex(image(maps["rough"], True), vec, proj)
    rough = g.math("ADD", g.math("MULTIPLY", rough, rough_mul), rough_add, clamp=True)
    nrm = None
    if normal:
        ncol = g.tex(image(maps["nor"], True), vec, proj)
        if proj == "FLAT":
            nrm = g.normal_map(ncol, normal)
        else:
            # box projection has no tangent frame: use the map's relief as a bump height
            lum = g.node("ShaderNodeRGBToBW")
            g.link(color, lum.inputs[0])
            nrm = g.bump(lum.outputs[0], 0.5 * normal, 0.03)
    if sat != 1.0:
        hsv = g.node("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = sat
        g.link(color, hsv.inputs["Color"])
        color = hsv.outputs["Color"]
    color = g.mix(1.0, color, tint, "MULTIPLY")
    if vary:
        pos = g.position()
        blot = g.noise(pos, 0.45, 4.0, 0.65)
        color = g.mix(g.math("MULTIPLY", g.step(0.46, 0.72, blot), vary, clamp=True), color,
                      g.mix(1.0, color, (0.55, 0.52, 0.46), "MULTIPLY"))
    if wet:
        color, rough, _ = wetness(g, color, rough, **wet)
    b = principled(g, color, rough, nrm, spec)
    if haze:
        haze_output(g, out, b.outputs[0], **haze)
    else:
        g.link(b.outputs[0], out.inputs["Surface"])
    return m


def flat(name, color, rough=0.7, haze=None, noise_amt=0.35, noise_scale=6.0, bump=0.0, wet=None,
         metallic=0.0, spec=0.5):
    m, g, out = new_material(name)
    pos = g.node("ShaderNodeTexCoord").outputs["Object"]
    n = g.noise(pos, noise_scale, 5.0, 0.6)
    col = g.mix(g.step(0.3, 0.72, n), tuple(c * (1 - noise_amt) for c in color),
                tuple(min(1.0, c * (1 + noise_amt)) for c in color))
    nrm = g.bump(g.noise(pos, noise_scale * 7, 3.0), 1.0, bump) if bump else None
    if wet:
        col, rough, _ = wetness(g, col, rough, **wet)
    b = principled(g, col, rough, nrm, spec, metallic)
    if haze:
        haze_output(g, out, b.outputs[0], **haze)
    else:
        g.link(b.outputs[0], out.inputs["Surface"])
    return m


def slate(name, haze=None):
    """Individual slates: per-piece tone from a vertex attribute, rain sheen on the exposed face."""
    m, g, out = new_material(name)
    att = g.node("ShaderNodeAttribute", attribute_name="tone")
    tone = att.outputs["Fac"]
    col = g.mix(g.step(0.0, 0.5, tone), (0.034, 0.031, 0.031), (0.064, 0.060, 0.058))
    col = g.mix(g.step(0.5, 1.0, tone), col, (0.104, 0.090, 0.078))
    pos = g.position()
    lichen = g.math("MULTIPLY", g.step(0.60, 0.70, g.noise(pos, 6.0, 5.0, 0.7)),
                    g.step(0.45, 0.65, g.noise(pos, 0.8, 3.0)))
    col = g.mix(g.math("MULTIPLY", lichen, 0.8), col, (0.17, 0.16, 0.075))
    grain = g.noise(g.vmath("MULTIPLY", pos, (14.0, 14.0, 14.0)), 1.0, 4.0, 0.65)
    nrm = g.bump(grain, 0.8, 0.012)
    sheen = g.step(0.38, 0.62, g.noise(pos, 1.3, 3.0))
    rough = g.fmix(sheen, 0.46, 0.17)
    rough = g.math("ADD", rough, g.math("MULTIPLY", g.math("SUBTRACT", tone, 0.5), 0.12), clamp=True)
    b = principled(g, col, rough, nrm, 0.6)
    if haze:
        haze_output(g, out, b.outputs[0], **haze)
    else:
        g.link(b.outputs[0], out.inputs["Surface"])
    return m


def cloth(name, color, stripes=None, stripe_w=0.32, translucent=0.35, rough=0.85, weave_tile=0.55,
          damp=0.0, haze=None):
    """Woven linen: weave relief and light passing through. `stripes` is the second colour."""
    m, g, out = new_material(name)
    d = os.path.join(ASSETS, "rough_linen")
    vec = g.uv((1.0 / weave_tile, 1.0 / weave_tile))
    weave = g.tex(image(os.path.join(d, "diff.jpg")), vec)
    lum = g.node("ShaderNodeRGBToBW")
    g.link(weave, lum.outputs[0].node.inputs[0])
    shade = g.step(0.05, 0.55, lum.outputs[0], (0.72, 1.18))
    uv = g.node("ShaderNodeUVMap", uv_map="UVMap").outputs["UV"]
    u = g.sep(uv)["X"]
    col = color
    if stripes is not None:
        band = g.math("FRACT", g.math("DIVIDE", u, stripe_w * 2))
        col = g.mix(g.math("GREATER_THAN", band, 0.5), color, stripes)
    pos = g.node("ShaderNodeTexCoord").outputs["Object"]
    stain = g.step(0.45, 0.75, g.noise(pos, 1.7, 5.0, 0.65))
    col = g.mix(g.math("MULTIPLY", stain, 0.35), col, g.mix(1.0, col, (0.55, 0.50, 0.42), "MULTIPLY"))
    if damp:
        # rain soaked into the lower part of the cloth
        z = g.sep(g.position())["Z"]
        col = g.mix(g.math("MULTIPLY", g.step(1.2, 2.1, z, (1.0, 0.0)), damp), col,
                    g.mix(1.0, col, (0.55, 0.55, 0.55), "MULTIPLY"))
    col = g.mix(1.0, col, g.comb(shade, shade, shade), "MULTIPLY")
    nrm = g.normal_map(g.tex(image(os.path.join(d, "nor.jpg"), True), vec), 1.4)
    b = principled(g, col, rough, nrm, 0.25, Sheen_Weight=0.3, Sheen_Roughness=0.6)
    shader = b.outputs[0]
    if translucent:
        tr = g.node("ShaderNodeBsdfTranslucent")
        g.link(g.mix(1.0, col, (1.25, 1.12, 0.9), "MULTIPLY"), tr.inputs["Color"])
        mx = g.node("ShaderNodeMixShader")
        mx.inputs[0].default_value = translucent
        g.link(shader, mx.inputs[1])
        g.link(tr.outputs[0], mx.inputs[2])
        shader = mx.outputs[0]
    if haze:
        haze_output(g, out, shader, **haze)
    else:
        g.link(shader, out.inputs["Surface"])
    return m


def foliage(name, base, light, haze=None, translucent=0.42, rough=0.45):
    m, g, out = new_material(name)
    info = g.node("ShaderNodeObjectInfo")
    att = g.node("ShaderNodeAttribute", attribute_name="tone")
    pos = g.position()
    t = g.math("ADD", g.math("MULTIPLY", att.outputs["Fac"], 0.65),
               g.math("MULTIPLY", info.outputs["Random"], 0.35))
    col = g.mix(t, base, light)
    yellow = g.step(0.62, 0.75, g.noise(pos, 0.55, 3.0))
    col = g.mix(g.math("MULTIPLY", yellow, 0.5), col, (light[0] * 1.8, light[1] * 1.15, light[2] * 0.5))
    b = principled(g, col, rough, None, 0.35)
    tr = g.node("ShaderNodeBsdfTranslucent")
    g.link(g.mix(1.0, col, (2.2, 2.3, 0.9), "MULTIPLY"), tr.inputs["Color"])
    mx = g.node("ShaderNodeMixShader")
    mx.inputs[0].default_value = translucent
    g.link(b.outputs[0], mx.inputs[1])
    g.link(tr.outputs[0], mx.inputs[2])
    if haze:
        haze_output(g, out, mx.outputs[0], **haze)
    else:
        g.link(mx.outputs[0], out.inputs["Surface"])
    return m


def sack_material(name):
    """Hessian with flour dusted over the shoulders."""
    m, g, out = new_material(name)
    d = os.path.join(ASSETS, "hessian_230")
    vec = g.uv((1 / 0.5, 1 / 0.5))
    col = g.tex(image(os.path.join(d, "diff.jpg")), vec)
    col = g.mix(1.0, col, (1.15, 0.98, 0.78), "MULTIPLY")
    pos = g.node("ShaderNodeTexCoord").outputs["Object"]
    stain = g.step(0.45, 0.72, g.noise(pos, 3.1, 4.0))
    col = g.mix(g.math("MULTIPLY", stain, 0.45), col, (0.12, 0.085, 0.05))
    n = g.sep(g.normal())
    dust = g.math("MULTIPLY", g.step(0.35, 0.95, n["Z"]), g.step(0.46, 0.72, g.noise(pos, 5.5, 6.0, 0.7)))
    smear = g.step(0.66, 0.78, g.noise(pos, 2.2, 5.0, 0.75))
    flour = g.math("MAXIMUM", dust, g.math("MULTIPLY", smear, 0.75), clamp=True)
    col = g.mix(g.math("MULTIPLY", flour, 0.85), col, (0.56, 0.52, 0.43))
    nrm = g.normal_map(g.tex(image(os.path.join(d, "nor.jpg"), True), vec), 1.6)
    wr = g.bump(g.noise(pos, 11.0, 3.0), 0.6, 0.025, nrm)
    b = principled(g, col, 0.92, wr, 0.2)
    g.link(b.outputs[0], out.inputs["Surface"])
    return m


def rope_material(name, color=(0.30, 0.21, 0.11)):
    m, g, out = new_material(name)
    pos = g.node("ShaderNodeTexCoord").outputs["Object"]
    fibre = g.noise(pos, 60.0, 3.0)
    col = g.mix(g.step(0.35, 0.65, fibre), tuple(c * 0.55 for c in color), color)
    col, rough, _ = wetness(g, col, 0.9, line=1.0, top=0.0)
    nrm = g.bump(g.noise(pos, 38.0, 2.0, distortion=3.0), 1.0, 0.012)
    b = principled(g, col, rough, nrm, 0.25)
    g.link(b.outputs[0], out.inputs["Surface"])
    return m


def mortar_material(name):
    """Damp lime mortar: dark and glossy where it holds water."""
    m, g, out = new_material(name)
    pos = g.position()
    n = g.noise(pos, 7.0, 6.0, 0.7)
    col = g.mix(g.step(0.35, 0.7, n), (0.075, 0.066, 0.052), (0.21, 0.185, 0.14))
    damp = g.step(0.42, 0.6, g.noise(pos, 0.9, 4.0))
    col = g.mix(damp, col, g.mix(1.0, col, (0.45, 0.45, 0.45), "MULTIPLY"))
    col, rough, _ = wetness(g, col, g.fmix(damp, 0.9, 0.42), line=1.5, top=0.4, algae=0.7)
    nrm = g.bump(g.noise(pos, 45.0, 3.0), 1.0, 0.012)
    b = principled(g, col, rough, nrm)
    g.link(b.outputs[0], out.inputs["Surface"])
    return m


def glass_material(name, glow=0.0):
    m, g, out = new_material(name)
    pos = g.position()
    n = g.noise(pos, 13.0, 1.0)
    col = g.mix(n, (0.008, 0.012, 0.016), (0.03, 0.035, 0.038))
    nrm = g.bump(g.noise(pos, 9.0, 1.0), 0.35, 0.02)
    b = principled(g, col, 0.07, nrm, 0.9)
    if glow:
        g.set(b.inputs["Emission Color"], (1.0, 0.47, 0.13, 1))
        g.set(b.inputs["Emission Strength"], g.step(0.40, 0.66, g.noise(pos, 3.0, 2.0), (0.0, glow)))
    g.link(b.outputs[0], out.inputs["Surface"])
    return m


def terrain_material(name):
    """Mud on the banks, grass above; painted by height, slope and noise."""
    m, g, out = new_material(name)
    pos = g.position()
    p = g.sep(pos)

    def tx(asset, tile):
        v = g.vmath("SCALE", pos, scale=1.0 / tile)
        return g.tex(image(os.path.join(ASSETS, asset, "diff.jpg")), v)

    mud = tx("brown_mud_leaves_01", 2.6)
    mud = g.mix(1.0, mud, (0.75, 0.68, 0.6), "MULTIPLY")
    grass = g.mix(g.step(0.4, 0.65, g.noise(pos, 0.22, 3.0)), tx("leafy_grass", 3.1), tx("sparse_grass", 2.3))
    grass = g.mix(1.0, grass, (0.66, 0.82, 0.50), "MULTIPLY")
    big = g.noise(pos, 0.045, 4.0, 0.6)
    grass = g.mix(g.step(0.38, 0.7, big), grass, g.mix(1.0, grass, (0.55, 0.68, 0.48), "MULTIPLY"))
    field = g.step(0.56, 0.62, g.noise(pos, 0.019, 1.0))
    far = g.step(60.0, 110.0, g.vmath("LENGTH", pos))
    grass = g.mix(g.math("MULTIPLY", field, far), grass, (0.20, 0.17, 0.065))
    edge = g.noise(pos, 0.9, 5.0, 0.65)
    h = g.math("ADD", p["Z"], g.math("MULTIPLY", g.math("SUBTRACT", edge, 0.5), 2.6))
    col = g.mix(g.step(0.8, 1.9, h), mud, grass)
    col, rough, _ = wetness(g, col, 0.86, line=1.05, top=0.16, puddle_scale=1.1)
    nv = g.vmath("SCALE", pos, scale=1.0 / 2.6)
    lum = g.node("ShaderNodeRGBToBW")
    g.link(tx("brown_mud_leaves_01", 2.6), lum.inputs[0])
    nrm = g.bump(lum.outputs[0], 0.8, 0.07)
    b = principled(g, col, rough, nrm, 0.4)
    haze_output(g, out, b.outputs[0])
    return m


def build():
    _images.clear()
    derived = bf_textures.build()
    M = {}

    def wood(name, atlas, tint=(1, 1, 1), **kw):
        kw.setdefault("normal", 1.2)
        # UV from the builder: U in metres along the grain, V already normalised to the atlas
        M[name] = pbr(name, derived[atlas], coords="uv", tile=1.9, tile_v=1.0, tint=tint, **kw)

    wood("oak_frame", "oak_dark", (0.95, 0.82, 0.68), rough_mul=1.0, wet=dict(line=1.2, top=0.45))
    wood("oak_wheel", "oak_warm", (0.92, 0.82, 0.70), rough_mul=0.8, wet=dict(line=1.7, top=0.8, base=0.55, algae=0.35))
    wood("oak_warm", "oak_warm", (1.15, 1.05, 0.9), wet=dict(line=0.9, top=0.5))
    wood("deck", "grey_deck", (0.80, 0.70, 0.58), wet=dict(line=0.8, top=0.75, puddle_scale=1.4))
    wood("piling", "old_timber", (0.85, 0.74, 0.62), rough_mul=0.9, wet=dict(line=1.25, top=0.5, algae=0.85))
    wood("boat_wood", "oak_warm", (0.62, 0.50, 0.40), rough_mul=0.75, wet=dict(line=0.55, top=0.6))
    wood("boat_trim", "oak_dark", (0.75, 0.62, 0.50), rough_mul=0.8, wet=dict(line=0.55, top=0.55))
    wood("timber_town", "oak_dark", (0.62, 0.50, 0.40), haze=dict())
    wood("door", "oak_dark", (0.80, 0.62, 0.45), haze=dict())
    wood("flume_wood", "old_timber", (0.95, 0.82, 0.66), rough_mul=0.8, wet=dict(line=0.0, top=0.7, base=0.35))
    M["endgrain"] = pbr("endgrain", derived["endgrain"], tile=1.0, tint=(1.25, 1.12, 0.95), normal=1.0,
                        wet=dict(line=1.0, top=0.35))

    M["rubble"] = pbr("rubble", "rustic_stone_wall", tile=2.6, tint=(0.98, 0.93, 0.84), sat=0.75, normal=1.5,
                      vary=0.7, wet=dict(line=1.5, top=0.5, algae=0.75))
    M["rubble_town"] = pbr("rubble_town", "rustic_stone_wall", tile=2.8, tint=(1.15, 1.08, 0.95), sat=0.55,
                           normal=1.3, vary=0.5, haze=dict())
    M["limestone"] = pbr("limestone", "yellow_stone_wall", tile=3.4, tint=(1.02, 0.98, 0.90), sat=0.55,
                         normal=1.4, vary=0.65, haze=dict(), wet=dict(line=0.0, top=0.35))
    M["bridge_stone"] = pbr("bridge_stone", "rough_block_wall", tile=3.2, tint=(0.92, 0.88, 0.80), sat=0.7,
                            normal=1.5, vary=0.8, wet=dict(line=1.7, top=0.4, algae=0.7), haze=dict())
    M["stone_block"] = pbr("stone_block", "mossy_rock", coords="box", tile=1.7, tint=(0.98, 0.87, 0.73),
                           sat=0.28, normal=1.1, rough_mul=0.95, wet=dict(line=1.4, top=0.65, algae=0.6))
    M["lime_block"] = pbr("lime_block", "mossy_rock", coords="box", tile=2.4, tint=(1.75, 1.55, 1.25),
                          sat=0.15, normal=0.9, vary=0.4, haze=dict())
    M["mortar"] = mortar_material("mortar")
    M["cobble"] = pbr("cobble", "cobblestone_floor_08", tile=2.4, tint=(0.80, 0.76, 0.70), sat=0.7, normal=1.6,
                      rough_mul=0.85, wet=dict(line=0.0, top=0.95, puddle_scale=0.8), haze=dict())
    for key, asset, tint, sat in (("plaster_lime", "worn_plaster_wall", (2.05, 1.92, 1.62), 0.55),
                                  ("plaster_ochre", "yellow_plaster", (1.55, 1.32, 0.92), 0.75),
                                  ("plaster_rose", "clay_plaster", (2.05, 1.40, 1.12), 0.75),
                                  ("plaster_sand", "clay_plaster", (2.35, 2.05, 1.55), 0.6),
                                  ("plaster_white", "yellow_plaster", (1.95, 1.95, 1.90), 0.2)):
        M[key] = pbr(key, asset, tile=3.0, tint=tint, sat=sat, normal=0.8, rough_add=0.15, vary=0.75,
                     haze=dict())
    M["slate"] = slate("slate")
    M["slate_town"] = slate("slate_town", haze=dict())
    M["slate_tex"] = pbr("slate_tex", "grey_roof_tiles_02", tile=2.2, tint=(0.76, 0.69, 0.66), sat=0.4,
                         normal=1.4, rough_mul=0.55, haze=dict())
    M["lead"] = flat("lead", (0.14, 0.155, 0.17), 0.35, haze=dict(), noise_amt=0.25, metallic=0.55)
    M["gilt"] = flat("gilt", (0.62, 0.40, 0.09), 0.28, haze=dict(), noise_amt=0.15, metallic=1.0)
    M["bronze"] = flat("bronze", (0.22, 0.13, 0.055), 0.34, noise_amt=0.35, metallic=1.0, haze=dict())
    M["iron"] = pbr("iron", "rusty_metal_04", coords="box", tile=1.4, tint=(0.35, 0.30, 0.28), sat=0.7,
                    rough_mul=0.7, normal=0.6, wet=dict(line=1.4, top=0.5))
    M["terrain"] = terrain_material("terrain")
    M["riverbed"] = flat("riverbed", (0.028, 0.030, 0.018), 0.7, noise_amt=0.5, noise_scale=1.3)
    M["linen"] = cloth("linen", (0.66, 0.57, 0.42), translucent=0.38, damp=0.6)
    M["linen_patch"] = cloth("linen_patch", (0.60, 0.50, 0.35), translucent=0.36)
    M["awning_red"] = cloth("awning_red", (0.30, 0.052, 0.035), stripes=(0.68, 0.58, 0.40), haze=dict())
    M["awning_blue"] = cloth("awning_blue", (0.028, 0.078, 0.30), stripes=(0.68, 0.60, 0.43), haze=dict())
    M["awning_ochre"] = cloth("awning_ochre", (0.52, 0.27, 0.030), stripes=(0.66, 0.58, 0.42), haze=dict())
    M["awning_green"] = cloth("awning_green", (0.052, 0.15, 0.080), stripes=(0.66, 0.58, 0.42), haze=dict())
    # the town's heraldic blue, kept for cloth only
    M["team_blue"] = cloth("team_blue", srgb("#2F55C8"), translucent=0.32, weave_tile=0.4, haze=dict())
    M["team_gold"] = cloth("team_gold", (0.72, 0.46, 0.07), translucent=0.3, weave_tile=0.4, haze=dict())
    M["sack"] = sack_material("sack")
    M["rope"] = rope_material("rope", (0.40, 0.29, 0.15))
    M["net"] = rope_material("net", (0.17, 0.13, 0.075))
    M["flour"] = flat("flour", (0.70, 0.66, 0.56), 0.95, noise_amt=0.12, noise_scale=18.0, bump=0.01)
    M["bread"] = flat("bread", (0.36, 0.17, 0.045), 0.6, noise_amt=0.45, noise_scale=14.0, bump=0.01, haze=dict())
    M["cabbage"] = flat("cabbage", (0.12, 0.23, 0.065), 0.5, noise_amt=0.5, noise_scale=20.0, bump=0.02, haze=dict())
    M["apple"] = flat("apple", (0.33, 0.045, 0.022), 0.3, noise_amt=0.5, noise_scale=9.0, haze=dict())
    M["pottery"] = flat("pottery", (0.28, 0.11, 0.042), 0.42, noise_amt=0.3, haze=dict())
    M["glass"] = glass_material("glass")
    M["glass_warm"] = glass_material("glass_warm", glow=2.2)
    M["dark"] = flat("dark", (0.012, 0.010, 0.008), 0.9, noise_amt=0.1)
    M["bark"] = pbr("bark", "bark_brown_02", tile=1.3, tint=(0.85, 0.80, 0.72), normal=1.5, haze=dict())
    M["leaf_oak"] = foliage("leaf_oak", (0.028, 0.062, 0.010), (0.115, 0.170, 0.026), haze=dict())
    M["leaf_willow"] = foliage("leaf_willow", (0.075, 0.125, 0.032), (0.22, 0.28, 0.070), haze=dict())
    M["leaf_dark"] = foliage("leaf_dark", (0.012, 0.032, 0.012), (0.045, 0.085, 0.030), haze=dict(), translucent=0.3)
    M["grass"] = foliage("grass", (0.055, 0.095, 0.014), (0.19, 0.22, 0.040), haze=dict())
    M["reed"] = foliage("reed", (0.13, 0.12, 0.030), (0.34, 0.27, 0.085), haze=dict())
    M["leaf_fallen"] = foliage("leaf_fallen", (0.20, 0.080, 0.010), (0.46, 0.32, 0.040), translucent=0.25, rough=0.2)
    M["ivy"] = foliage("ivy", (0.018, 0.048, 0.010), (0.075, 0.130, 0.022))
    M["far_land"] = terrain_material("far_land")
    M["far_tree"] = flat("far_tree", (0.022, 0.048, 0.017), 0.85, haze=dict(start=40.0, dist=300.0),
                         noise_amt=0.55, noise_scale=0.8, bump=0.4)

    wood_like = {"oak_frame", "oak_wheel", "oak_warm", "deck", "piling", "boat_wood", "boat_trim",
                 "timber_town", "door", "flume_wood"}
    for name in wood_like:
        M[name]["wood"] = True
    return M
