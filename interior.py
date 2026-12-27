"""Realistic interior of flat 102 (950 sqft, 2 BHK), using the walls from building.py.

First:  python fetch_assets.py
Then:   blender --python interior.py                          (opens the model)
        blender -b --python interior.py -- --render all       (or: --render hall,kitchen)
Add  --flat 101  after the -- for flat 101, which is flat 102 mirrored (morning sun).
Saves flat_102.blend (or flat_101.blend) next to this file. Coordinates are plan feet, like building.py.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import building as B  # noqa: E402

B.BAL_DOOR = ("slide", 3, 8)             # the design flats keep their sliding door

FT = B.FT
ASSETS = os.path.join(HERE, "assets")
CEIL = B.FLOOR_H - B.SLAB            # 9.5 ft clear height
I, O = B.INN / 2, B.OUT / 2
RES, SAMPLES = (1200, 800), 24     # raise SAMPLES to 100+ on a faster PC
FLAT = sys.argv[sys.argv.index("--flat") + 1] if "--flat" in sys.argv else "102"
WARM = (1, .87, .71)
random.seed(7)
P = {}                               # materials used only here
COLL = {}


# --------------------------------------------------------------- materials
def new_mat(name, color=(.8, .8, .8), rough=.5, metal=0.0, coat=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = .08
    b.inputs["Sheen Weight"].default_value = sheen
    return m


def tex_node(nt, tex, kind, size, rot=(0, 0, 0)):
    """Image mapped by position, so nothing needs UVs. size = metres per repeat."""
    n = nt.nodes
    co, mp, im = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping"), n.new("ShaderNodeTexImage")
    mp.inputs["Scale"].default_value = [1 / size] * 3
    mp.inputs["Rotation"].default_value = rot
    im.image = bpy.data.images.load(os.path.join(ASSETS, "textures", f"{tex}_{kind}.jpg"), check_existing=True)
    if kind != "diff":
        im.image.colorspace_settings.name = "Non-Color"
    im.projection, im.projection_blend = "BOX", .15
    nt.links.new(co.outputs["Object"], mp.inputs[0])
    nt.links.new(mp.outputs[0], im.inputs[0])
    return im


def tint(nt, socket, color, fac=1.0):
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    mx.inputs[0].default_value = fac
    nt.links.new(socket, mx.inputs[6])
    mx.inputs[7].default_value = (*color, 1)
    return mx.outputs[2]


def tex_mat(name, tex, size, color=(1, 1, 1), rot=(0, 0, 0), rough=None, bump=.1, sat=1.0, gain=1.0, **kw):
    m = new_mat(name, tuple(c * .5 for c in color), **kw)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    d = tex_node(nt, tex, "diff", size, rot)
    src = d.outputs[0]
    if sat != 1 or gain != 1:        # sat=0 keeps only the weave
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = sat
        hs.inputs["Value"].default_value = gain
        nt.links.new(src, hs.inputs["Color"])
        src = hs.outputs[0]
    nt.links.new(tint(nt, src, color), b.inputs["Base Color"])
    if rough is None:
        nt.links.new(tex_node(nt, tex, "rough", size, rot).outputs[0], b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = rough
    if bump:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = bump, .002
        nt.links.new(d.outputs[0], bp.inputs["Height"])
        nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


def tile_mat(name, w, h, color, grout, rough=.12, wall=False, marble=None):
    """Tiles w x h metres with real grout lines; wall=True maps them upright."""
    m = new_mat(name, color, rough)
    nt = m.node_tree
    n, link = nt.nodes, nt.links.new
    b = n["Principled BSDF"]
    co, sep, comb, br = (n.new("ShaderNode" + k) for k in (
        "TexCoord", "SeparateXYZ", "CombineXYZ", "TexBrick"))
    link(co.outputs["Object"], sep.inputs[0])
    if wall:
        add = n.new("ShaderNodeMath")
        link(sep.outputs[0], add.inputs[0])
        link(sep.outputs[1], add.inputs[1])
        link(add.outputs[0], comb.inputs[0])
        link(sep.outputs[2], comb.inputs[1])
    else:
        link(sep.outputs[0], comb.inputs[0])
        link(sep.outputs[1], comb.inputs[1])
    link(comb.outputs[0], br.inputs["Vector"])
    br.offset = 0
    for k, v in (("Scale", 1), ("Brick Width", w), ("Row Height", h),
                 ("Mortar Size", .0015), ("Mortar Smooth", .1), ("Bias", 0)):
        br.inputs[k].default_value = v
    br.inputs["Color1"].default_value = (*color, 1)
    br.inputs["Color2"].default_value = (*(c * .95 for c in color), 1)
    br.inputs["Mortar"].default_value = (*grout, 1)
    out = br.outputs["Color"]
    if marble:
        mx = n.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value = marble
        link(out, mx.inputs[6])
        link(veins(nt, (1, 1, 1), (.72, .69, .64), .8), mx.inputs[7])
        out = mx.outputs[2]
    link(out, b.inputs["Base Color"])
    bp = n.new("ShaderNodeBump")
    bp.invert = True
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .4, .001
    link(br.outputs["Fac"], bp.inputs["Height"])
    link(bp.outputs[0], b.inputs["Normal"])
    return m


def veins(nt, base, vein, scale=1.0):
    """Marble colour: thin veins where distorted noise crosses its middle value."""
    n, link = nt.nodes, nt.links.new
    co, nz, sub, ab, rp = (n.new("ShaderNode" + k) for k in ("TexCoord", "TexNoise", "Math", "Math", "ValToRGB"))
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 1.1 * scale, 7
    nz.inputs["Distortion"].default_value, nz.inputs["Roughness"].default_value = 1.3, .55
    sub.operation, ab.operation = "SUBTRACT", "ABSOLUTE"
    sub.inputs[1].default_value = .5
    rp.color_ramp.elements[0].color, rp.color_ramp.elements[1].color = (*vein, 1), (*base, 1)
    rp.color_ramp.elements[1].position = .035
    link(co.outputs["Object"], nz.inputs[0])
    link(nz.outputs["Fac"], sub.inputs[0])
    link(sub.outputs[0], ab.inputs[0])
    link(ab.outputs[0], rp.inputs[0])
    return rp.outputs[0]


def marble_mat(name, base, vein, rough=.1):
    m = new_mat(name, base, rough)
    nt = m.node_tree
    nt.links.new(veins(nt, base, vein), nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def cotton_mat(name, color):
    """Bed linen with soft creases."""
    m = tex_mat(name, "rough_linen", .3, color, rough=.95, bump=.15, sat=0, gain=1.9, sheen=.1)
    nt = m.node_tree
    b, n = nt.nodes["Principled BSDF"], nt.nodes
    co, nz, bp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 5, 4
    nz.inputs["Distortion"].default_value = 1.6
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .55, .03
    nt.links.new(co.outputs["Object"], nz.inputs[0])
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(b.inputs["Normal"].links[0].from_socket, bp.inputs["Normal"])
    nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


def glass_mat(name, tint_=(1, 1, 1), refl=.07):
    """Thin glass that lets daylight straight through (no caustic noise)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n = nt.nodes
    n.remove(n["Principled BSDF"])
    t, g, mx = n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeBsdfGlossy"), n.new("ShaderNodeMixShader")
    t.inputs[0].default_value = (*tint_, 1)
    g.inputs["Roughness"].default_value = .02
    mx.inputs[0].default_value = refl
    nt.links.new(t.outputs[0], mx.inputs[1])
    nt.links.new(g.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], n["Material Output"].inputs[0])
    return m


def sheer_mat(name, color, through):
    """Curtain cloth: part of the light passes, the rest glows through."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, link = nt.nodes, nt.links.new
    n.remove(n["Principled BSDF"])
    d, tl, tp = (n.new("ShaderNodeBsdf" + k) for k in ("Diffuse", "Translucent", "Transparent"))
    a, c = n.new("ShaderNodeMixShader"), n.new("ShaderNodeMixShader")
    d.inputs[0].default_value = tl.inputs[0].default_value = (*color, 1)
    a.inputs[0].default_value, c.inputs[0].default_value = .5, through
    link(d.outputs[0], a.inputs[1])
    link(tl.outputs[0], a.inputs[2])
    link(a.outputs[0], c.inputs[1])
    link(tp.outputs[0], c.inputs[2])
    link(c.outputs[0], n["Material Output"].inputs[0])
    return m


def emit_mat(name, color, strength):
    m = new_mat(name, color)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = strength
    return m


def art_mat(name, c1, c2, c3, seed):
    """Abstract painting made from distorted noise."""
    m = new_mat(name, c1, .7)
    nt = m.node_tree
    co, mp, nz, rp = (nt.nodes.new("ShaderNode" + k) for k in ("TexCoord", "Mapping", "TexNoise", "ValToRGB"))
    mp.inputs["Location"].default_value = (seed, seed * 2, 0)
    nz.inputs["Scale"].default_value, nz.inputs["Distortion"].default_value = 2.2, 1.4
    nz.inputs["Detail"].default_value = 3
    cr = rp.color_ramp
    cr.interpolation = "EASE"
    cr.elements[0].position, cr.elements[0].color = .38, (*c1, 1)
    cr.elements[1].position, cr.elements[1].color = .62, (*c3, 1)
    cr.elements.new(.5).color = (*c2, 1)
    link = nt.links.new
    link(co.outputs["Object"], mp.inputs[0])
    link(mp.outputs[0], nz.inputs[0])
    link(nz.outputs["Fac"], rp.inputs[0])
    link(rp.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def make_materials():
    q = math.pi / 2
    B.M.update(B.materials())
    B.M.update({
        "wall": new_mat("Wall_Paint", (.86, .84, .80), .85),
        "floor": tile_mat("Vitrified_800", .8, .8, (.84, .81, .76), (.55, .52, .48), .1, marble=.5),
        "parquet": tex_mat("Laminate", "laminate_floor_02", 1.9, (1, .86, .72), bump=.15, coat=.15),
        "tile": tile_mat("Bath_Floor", .3, .3, (.20, .21, .22), (.12, .12, .12), .45),
        "balcony": tile_mat("Balcony_Floor", .3, .3, (.34, .33, .31), (.2, .2, .2), .5),
        "glass": glass_mat("Window_Glass", (.96, .98, .97)),
        "frame": new_mat("UPVC", (.85, .85, .84), .3),
    })
    P.update({
        "ceiling": new_mat("Ceiling", (.88, .87, .85), .9),
        "accent_wall": new_mat("Accent_Wall", (.22, .28, .27), .85),
        "accent_wall2": new_mat("Accent_Wall_2", (.42, .33, .27), .85),
        "walnut": tex_mat("Walnut", "dark_wood", 1.0, (.95, .88, .78), rot=(0, q, 0), rough=.38, bump=.05, sat=.55, gain=1.25),
        "oak": tex_mat("Oak_Laminate", "laminate_floor_02", 2.4, (.95, .82, .68), rot=(0, q, 0), rough=.42, bump=.05, sat=.75),
        "white_lam": new_mat("White_Laminate", (.80, .78, .75), .25, coat=.3),
        "sage": new_mat("Kitchen_Sage", (.24, .30, .26), .32, coat=.2),
        "marble": marble_mat("Marble", (.84, .82, .78), (.42, .37, .30)),
        "granite": new_mat("Black_Granite", (.018, .018, .02), .1),
        "splash": tile_mat("Backsplash", .30, .10, (.82, .80, .76), (.6, .58, .55), .1, wall=True),
        "bath_tile": tile_mat("Bath_Wall", .60, .30, (.82, .80, .76), (.55, .53, .5), .12, wall=True, marble=.6),
        "sofa": tex_mat("Sofa_Linen", "rough_linen", .45, (.50, .46, .41), rough=.95, bump=.5, sat=0, gain=1.9, sheen=.2),
        "teal": tex_mat("Teal_Fabric", "rough_linen", .35, (.04, .20, .22), rough=.95, bump=.5, sat=0, gain=1.9, sheen=.3),
        "mustard": tex_mat("Mustard_Fabric", "rough_linen", .35, (.60, .30, .05), rough=.95, bump=.5, sat=0, gain=1.9, sheen=.3),
        "bedding": cotton_mat("White_Cotton", (.86, .84, .81)),
        "headboard": tex_mat("Headboard", "rough_linen", .4, (.36, .30, .25), rough=.95, bump=.5, sat=0, gain=1.9, sheen=.2),
        "rug": tex_mat("Rug", "rough_linen", .22, (.52, .48, .43), rough=1.0, bump=1.0, sat=0, gain=1.9),
        "rug_dark": tex_mat("Rug_Border", "rough_linen", .22, (.16, .17, .18), rough=1.0, bump=1.0, sat=0, gain=1.9),
        "sheer": sheer_mat("Sheer", (.92, .91, .88), .45),
        "drape": sheer_mat("Drape", (.40, .35, .29), .0),
        "drape_teal": sheer_mat("Drape_Teal", (.13, .24, .25), .0),
        "steel": new_mat("Brushed_Steel", (.62, .62, .61), .28, 1),
        "chrome": new_mat("Chrome", (.85, .85, .86), .06, 1),
        "black_metal": new_mat("Black_Metal", (.02, .02, .02), .4, .6),
        "brass": new_mat("Brass", (.72, .48, .20), .25, 1),
        "screen": new_mat("TV_Screen", (.006, .006, .008), .08),
        "ceramic": new_mat("Ceramic", (.88, .88, .87), .06, coat=.5),
        "mirror": new_mat("Mirror", (.92, .92, .92), .01, 1),
        "shower_glass": glass_mat("Shower_Glass", (.93, .97, .96), .1),
        "lamp": emit_mat("Lamp_Disc", WARM, 9),
        "shade": emit_mat("Lamp_Shade", (1, .78, .52), 2.2),
        "led": emit_mat("LED_Strip", WARM, 6),
        "art1": art_mat("Art_1", (.80, .74, .64), (.10, .26, .28), (.66, .34, .10), 3),
        "art2": art_mat("Art_2", (.82, .77, .69), (.55, .30, .16), (.08, .15, .17), 8),
        "towel": tex_mat("Towel", "rough_linen", .15, (.70, .66, .60), rough=1.0, bump=1.0, sat=0, gain=1.9),
        "fruit": new_mat("Orange", (.80, .27, .02), .45),
    })


# ---------------------------------------------------------------- geometry
def link(ob, parent=None, coll="Interior"):
    COLL[coll].objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def mesh_ob(name, verts, faces, mat, parent=None, smooth=False, coll="Interior"):
    """verts in metres."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(mat)
    if smooth:
        me.shade_smooth()
    return link(bpy.data.objects.new(name, me), parent, coll)


def rbox(mat, x0, y0, z0, x1, y1, z1, bevel=.012, parent=None, coll="Interior", name="Box"):
    """Box in feet with softly bevelled edges, which catch the light like real ones."""
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    v = [(x * FT, y * FT, z * FT) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = mesh_ob(name, v, f, P.get(mat) or B.M[mat], parent, coll=coll)
    w = min(bevel, .45 * min(x1 - x0, y1 - y0, z1 - z0))
    if w > .002:
        ob.data.shade_smooth()
        m = ob.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.harden_normals = w * FT, 2, True
    return ob


def puff(mat, c, size, r=.25, bulge=.08, wrinkle=.02, n=22, parent=None, name="Cushion"):
    """Upholstered cushion: rounded box with a crown and slight unevenness (feet)."""
    h = [s / 2 for s in size]
    r = min(r, *(x * .98 for x in h))
    seed = Vector((random.random() * 50, random.random() * 50, 0))
    vid, verts, faces = {}, [], []

    def vert(p):
        key = tuple(round(x, 5) for x in p)
        if key not in vid:
            v = Vector(p[i] * h[i] for i in range(3))
            core = Vector(max(-h[i] + r, min(h[i] - r, v[i])) for i in range(3))
            d = v - core
            q = core + d.normalized() * r if d.length else v
            for a in range(3):
                b_, c_ = (a + 1) % 3, (a + 2) % 3
                k = bulge * (2 * min(h) / size[a] if size[a] else 1)
                q[a] += k * p[a] * (1 - p[b_] ** 2) * (1 - p[c_] ** 2)
            q += d.normalized() * wrinkle * noise.noise(q * 1.6 + seed)
            vid[key] = len(verts)
            verts.append((q + Vector(c)) * FT)
        return vid[key]
    s = [-1 + 2 * i / n for i in range(n + 1)]
    for a in range(3):
        for sign in (-1, 1):
            for i in range(n):
                for j in range(n):
                    quad = []
                    for u, w in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        p = [0, 0, 0]
                        p[a], p[(a + 1) % 3], p[(a + 2) % 3] = sign, s[u], s[w]
                        quad.append(vert(p))
                    faces.append(quad if sign > 0 else quad[::-1])
    return mesh_ob(name, verts, faces, P[mat], parent, smooth=True)


def pillow(mat, loc, w, h, t, rot, parent=None, n=26):
    """Pillow with pinched corners. loc in feet, rot = Euler radians."""
    seed = Vector((random.random() * 90, 3, 1))
    verts, faces = [], []
    for side in (1, -1):
        for i in range(n + 1):
            for j in range(n + 1):
                u, v = -1 + 2 * i / n, -1 + 2 * j / n
                th = t / 2 * ((1 - u ** 4) * (1 - v ** 4)) ** .55
                x = u * w / 2 * (1 - .07 * (1 - v * v))
                y = v * h / 2 * (1 - .07 * (1 - u * u))
                z = side * th * (1 + .22 * noise.noise(Vector((u * 2.2, v * 2.2, side)) + seed))
                verts.append(Vector((x, y, z)) * FT)
    m = (n + 1) ** 2
    for k in (0, 1):
        for i in range(n):
            for j in range(n):
                a = k * m + i * (n + 1) + j
                q = (a, a + n + 1, a + n + 2, a + 1)
                faces.append(q if k == 0 else q[::-1])
    ob = mesh_ob("Pillow", verts, faces, P[mat], parent, smooth=True)
    ob.location, ob.rotation_euler = Vector(loc) * FT, rot
    return ob


def lathe(mat, profile, loc, seg=40, parent=None, name="Turned", coll="Interior"):
    """Turned shape from (radius, z) points in feet."""
    v = [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z) for r, z in profile for i in range(seg)]
    f = [(k * seg + i, k * seg + (i + 1) % seg, (k + 1) * seg + (i + 1) % seg, (k + 1) * seg + i)
         for k in range(len(profile) - 1) for i in range(seg)]
    ob = mesh_ob(name, [Vector(p) * FT for p in v], f, P.get(mat) or B.M[mat], parent, smooth=True, coll=coll)
    ob.location = Vector(loc) * FT
    return ob


def cyl(mat, loc, r, h, **kw):
    e = min(r, h) * .12
    return lathe(mat, [(0, 0), (r - e, 0), (r, e), (r, h - e), (r - e, h), (0, h)], loc, **kw)


def tube(mat, pts, r, parent=None, smooth=True, cyclic=False):
    cu = bpy.data.curves.new("Tube", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", r * FT, 4
    s = cu.splines.new("BEZIER" if smooth else "POLY")
    pp = s.bezier_points if smooth else s.points
    pp.add(len(pts) - 1)
    for p, q in zip(pp, pts):
        p.co = (*(c * FT for c in q),) if smooth else (*(c * FT for c in q), 1)
        if smooth:
            p.handle_left_type = p.handle_right_type = "AUTO"
    s.use_cyclic_u, cu.use_fill_caps = cyclic, True
    cu.materials.append(P[mat])
    return link(bpy.data.objects.new("Tube", cu), parent)


def curtain(mat, axis, at, a0, a1, z0=.08, z1=8.6, depth=.13, waves=None):
    """Pleated cloth hanging in the plane `at`, from a0 to a1 along `axis`."""
    waves = waves or max(3, round((a1 - a0) * 2.4))
    n, rows = waves * 12, 14
    ph = random.random() * 6
    v, f = [], []
    for k in range(rows + 1):
        t = k / rows
        for i in range(n + 1):
            s = i / n
            a = a0 + (a1 - a0) * s + .05 * math.sin(3 * t + s * 7 + ph)
            d = at + depth * (.75 + .4 * (1 - t)) * math.sin(2 * math.pi * waves * s + .5 * math.sin(4 * s + ph + t))
            z = z0 + (z1 - z0) * t
            v.append(Vector((a, d, z) if axis == "x" else (d, a, z)) * FT)
    for k in range(rows):
        for i in range(n):
            q = k * (n + 1) + i
            f.append((q, q + 1, q + n + 2, q + n + 1))
    return mesh_ob("Curtain", v, f, P[mat], smooth=True)


class Wall:
    """Local frame on a wall: u along it, d out into the room, z up (feet)."""

    def __init__(self, x, y, u, n):
        self.p, self.u, self.n = Vector((x, y)), Vector(u), Vector(n)

    def at(self, u, d, z=0.0):
        q = self.p + self.u * u + self.n * d
        return (q.x, q.y, z)

    def box(self, mat, u0, u1, d0, d1, z0, z1, **kw):
        a, b = self.at(u0, d0), self.at(u1, d1)
        return rbox(mat, a[0], a[1], z0, b[0], b[1], z1, **kw)

    def panel(self, mat, u0, u1, z0, z1, holes=(), d0=0.0, d1=.03):
        """Thin cladding with rectangular holes (u0, u1, z0, z1)."""
        cuts = sorted({u0, u1, *(c for h in holes for c in h[:2] if u0 < c < u1)})
        for a, b in zip(cuts, cuts[1:]):
            z = z0
            for h in sorted((h for h in holes if h[0] <= a and h[1] >= b), key=lambda h: h[2]):
                if h[2] > z:
                    self.box(mat, a, b, d0, d1, z, h[2], bevel=0)
                z = max(z, h[3])
            if z < z1:
                self.box(mat, a, b, d0, d1, z, z1, bevel=0)

    def doors(self, mat, u0, u1, n, d, z0, z1, handle="v", hz=None, gap=.012):
        """A row of n shutters with shadow gaps and bar handles."""
        w = (u1 - u0) / n
        for i in range(n):
            a, b = u0 + i * w + gap, u0 + (i + 1) * w - gap
            self.box(mat, a, b, d, d + .065, z0 + gap, z1 - gap, bevel=.008)
            if handle == "v":
                hu = b - .14 if i % 2 == 0 else a + .10
                c = hz or (z0 + z1) / 2
                self.box("black_metal", hu, hu + .04, d + .1, d + .14, c - .5, c + .5, bevel=.01)
                for z in (c - .4, c + .4):
                    self.box("black_metal", hu + .005, hu + .035, d + .06, d + .11, z - .02, z + .02, bevel=0)
            elif handle == "h":
                c = (a + b) / 2
                self.box("black_metal", c - .35, c + .35, d + .1, d + .135, z1 - .22, z1 - .18, bevel=.01)
                for s in (-.28, .28):
                    self.box("black_metal", c + s - .02, c + s + .02, d + .06, d + .11, z1 - .215, z1 - .185, bevel=0)


_cache = {}


def asset(name, x, y, z=0.0, rot=0.0, scale=1.0, coll="Interior"):
    """Place a downloaded model. Position in feet, rot in degrees; models face -Y."""
    if name not in _cache:
        with bpy.data.libraries.load(os.path.join(ASSETS, name, name + ".blend")) as (src, dst):
            dst.objects = list(src.objects)
        obs = [o for o in dst.objects if o.type == "MESH"]
        for o in dst.objects:
            COLL["Interior"].objects.link(o)
        dg = bpy.context.evaluated_depsgraph_get()
        baked = [bpy.data.meshes.new_from_object(o.evaluated_get(dg)) if o.modifiers else o.data for o in obs]
        places = [o.evaluated_get(dg).matrix_world.copy() for o in obs]
        for o, me, mw in zip(obs, baked, places):   # sliding doors are animated along curves: freeze them
            o.modifiers.clear()
            o.constraints.clear()
            o.animation_data_clear()
            o.data, o.parent, o.matrix_world = me, None, mw
        for o in dst.objects:
            COLL["Interior"].objects.unlink(o)
        _cache[name] = [obs, False]
    obs, used = _cache[name]
    e = link(bpy.data.objects.new(name, None), coll=coll)
    e.empty_display_size = .1
    e.location = Vector((x, y, z)) * FT
    e.rotation_euler.z, e.scale = math.radians(rot), (scale,) * 3
    for o in obs:
        o2 = o.copy() if used else o
        COLL[coll].objects.link(o2)
        o2.parent = e
    _cache[name][1] = True
    return e


# ------------------------------------------------------------------ lights
def area_light(loc, size, power, target=None, color=WARM, direction=(0, 0, -1), name="Area", portal=False):
    li = bpy.data.lights.new(name, "AREA")
    li.shape, li.size, li.size_y = "RECTANGLE", size[0] * FT, size[1] * FT
    li.energy, li.color = power, color
    li.cycles.is_portal = portal
    ob = link(bpy.data.objects.new(name, li), coll="Lights")
    ob.location = Vector(loc) * FT
    ob.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    ob.visible_camera = False
    ob.visible_glossy = False
    return ob


def downlight(x, y, z, power=14):
    cyl("frame", (x, y, z - .02), .2, .03, coll="Ceiling")
    cyl("lamp", (x, y, z - .026), .15, .02, coll="Ceiling")
    li = bpy.data.lights.new("Downlight", "SPOT")
    li.energy, li.color, li.spot_size, li.spot_blend = power, WARM, math.radians(105), .8
    li.shadow_soft_size = .04
    ob = link(bpy.data.objects.new("Downlight", li), coll="Lights")
    ob.location = Vector((x, y, z - .06)) * FT


def false_ceiling(x0, y0, x1, y1, w=1.5, power=16, spots=()):
    """Dropped gypsum border with hidden LED cove."""
    z0, z1 = CEIL - .75, CEIL - .5
    for a in ((x0, y0, x1, y0 + w), (x0, y1 - w, x1, y1), (x0, y0 + w, x0 + w, y1 - w), (x1 - w, y0 + w, x1, y1 - w)):
        rbox("ceiling", a[0], a[1], z0, a[2], a[3], z1, bevel=0, coll="Ceiling")
    lx, ly, cx, cy = x1 - x0 - 2 * w, y1 - y0 - 2 * w, (x0 + x1) / 2, (y0 + y1) / 2
    per = power / (2 * (lx + ly))
    for x, y, sx, sy in ((cx, y0 + w - .3, lx, .15), (cx, y1 - w + .3, lx, .15), (x0 + w - .3, cy, .15, ly), (x1 - w + .3, cy, .15, ly)):
        ob = area_light((x, y, z1 + .05), (sx, sy), per * max(sx, sy) * 4, name="Cove")
        ob.rotation_euler = (math.pi, 0, 0)
    for x, y in spots:
        downlight(x, y, z0)


def table_lamp(x, y, z, power=5):
    cyl("brass", (x, y, z), .22, .06)
    cyl("brass", (x, y, z + .05), .035, .75)
    lathe("shade", [(.30, .7), (.22, 1.3)], (x, y, z))
    li = bpy.data.lights.new("Table_Lamp", "POINT")
    li.energy, li.color, li.shadow_soft_size = power, WARM, .05
    link(bpy.data.objects.new("Table_Lamp", li), coll="Lights").location = Vector((x, y, z + 1.0)) * FT


# --------------------------------------------------------------- furniture
def duvet_mesh(w, l, top):
    """Drop a real cloth over the mattress once; both beds share the result (metres)."""
    sc = bpy.context.scene
    v = [(x, y, z) for z in (.05, top) for x, y in ((-w / 2, 0), (w / 2, 0), (w / 2, l), (-w / 2, l))]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    base = mesh_ob("sim_base", v, f, P["bedding"])
    bv = base.modifiers.new("b", "BEVEL")
    bv.width, bv.segments = .06, 4
    base.modifiers.new("c", "COLLISION")
    base.collision.thickness_outer, base.collision.cloth_friction = .012, 25
    nx, ny, x0, y0 = 88, 72, w / 2 + .29, .62
    wx, wy = 2 * x0, l + .22 - y0
    vs = [(-x0 + wx * i / nx, y0 + wy * j / ny, top + .02 + .012 * noise.noise(Vector((i * .17, j * .17, 2))))
          for j in range(ny + 1) for i in range(nx + 1)]
    fs = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
          for j in range(ny) for i in range(nx)]
    cl = mesh_ob("sim_cloth", vs, fs, P["bedding"])
    pin = cl.vertex_groups.new(name="pin")            # tucked in at the pillow end
    pin.add([i for i in range(nx + 1) if abs(vs[i][0]) < w / 2 - .05], 1, "REPLACE")
    md = cl.modifiers.new("cloth", "CLOTH")
    s = md.settings
    s.quality, s.mass, s.bending_stiffness, s.tension_stiffness, s.compression_stiffness = 7, .35, 1.2, 18, 18
    s.vertex_group_mass = "pin"
    s.shrink_min, s.air_damping = -.045, 2
    md.collision_settings.distance_min = .012
    md.point_cache.frame_end = 60
    sc.frame_end = 60
    for fr in range(1, 61):
        sc.frame_set(fr)
    me = bpy.data.meshes.new_from_object(cl.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for o in (cl, base):
        bpy.data.objects.remove(o)
    sc.frame_set(1)
    lo = min(v.co.z for v in me.vertices)
    assert lo > 0 and max(v.co.z for v in me.vertices) < top + .3, f"duvet simulation went wrong ({lo})"
    me.shade_smooth()
    # folded runner: the same surface, a strip near the foot, lifted slightly
    keep = [p for p in me.polygons if 1.22 < y0 + wy * ((p.index // nx) + .5) / ny < 1.72]
    ids = {i: k for k, i in enumerate(sorted({i for p in keep for i in p.vertices}))}
    run = bpy.data.meshes.new("Runner")
    run.from_pydata([me.vertices[i].co + me.vertices[i].normal * .022 for i in ids], [], [[ids[i] for i in p.vertices] for p in keep])
    run.shade_smooth()
    return me, run


def bed(x, y, rot, duvet, accent):
    """Double bed 5 x 6.5 ft. (x, y) = middle of the headboard on the wall."""
    e = link(bpy.data.objects.new("Bed", None))
    e.location, e.rotation_euler.z = Vector((x, y, 0)) * FT, math.radians(rot)
    rbox("walnut", -2.6, .25, .35, 2.6, 6.75, 1.0, .03, parent=e)
    rbox("black_metal", -2.3, .5, 0, 2.3, 6.4, .35, 0, parent=e)
    rbox("walnut", -2.75, 0, 0, 2.75, .12, 3.4, .02, parent=e)
    for i in range(6):
        puff("headboard", (-2.29 + i * .916, .24, 2.35), (.9, .3, 2.0), r=.12, bulge=.05, wrinkle=.01, n=12, parent=e)
    puff("bedding", (0, 3.5, 1.38), (4.98, 6.4, .85), r=.2, bulge=.02, wrinkle=.02, parent=e)
    for me, mat, th in ((duvet[0], "bedding", .025), (duvet[1], accent, .012)):
        me = me.copy()
        me.materials.clear()
        me.materials.append(P[mat])
        ob = link(bpy.data.objects.new("Duvet", me), e)
        ob.location.y = .3 * FT
        so = ob.modifiers.new("Solidify", "SOLIDIFY")
        so.thickness, so.offset = th, 1
        ob.modifiers.new("Subsurf", "SUBSURF").render_levels = 1
    for s in (-1.22, 1.22):
        pillow("bedding", (s, .95, 2.45), 2.2, 1.45, .62, (math.radians(52), 0, random.uniform(-.05, .05)), e)
        pillow("bedding", (s, 1.45, 2.2), 2.1, 1.35, .58, (math.radians(30), 0, random.uniform(-.08, .08)), e)
    pillow(accent, (0, 2.0, 2.45), 1.5, 1.2, .5, (math.radians(48), 0, .08), e)


def sofa(x0, x1, yb):
    """Three seater against a wall at y = yb, facing -Y."""
    w = x1 - x0
    puff("sofa", ((x0 + x1) / 2, yb - 1.6, .75), (w, 3.0, .8), r=.1, bulge=.01, wrinkle=.005)
    for x in (x0 + .3, x1 - .3):
        puff("sofa", (x, yb - 1.6, 1.25), (.6, 3.05, 1.75), r=.17, bulge=.03, wrinkle=.01)
    puff("sofa", ((x0 + x1) / 2, yb - .35, 1.7), (w - 1.1, .65, 1.8), r=.18, bulge=.02, wrinkle=.01)
    cw = (w - 1.2) / 3
    for i in range(3):
        cx = x0 + .6 + cw * (i + .5)
        puff("sofa", (cx, yb - 1.95, 1.42), (cw - .03, 2.35, .6), r=.17, bulge=.1, wrinkle=.03)
        c = puff("sofa", (0, 0, 0), (cw - .05, .6, 1.5), r=.22, bulge=.13, wrinkle=.05)
        c.location, c.rotation_euler.x = Vector((cx, yb - .92, 2.35)) * FT, math.radians(-12)
    for x in (x0 + .3, x1 - .3):
        for y in (yb - .4, yb - 2.8):
            cyl("black_metal", (x, y, 0), .06, .37)
    for x, m, r in ((x0 + 1.1, "teal", -.22), (x0 + 1.95, "mustard", .15), (x1 - 1.15, "teal", .2)):
        pillow(m, (x, yb - 1.55, 2.4), 1.45, 1.45, .5, (math.radians(68), 0, r))


def framed_art(w, u, z, pw, ph, art, frame="walnut"):
    for a in ((u - pw / 2, u + pw / 2, z - ph / 2, z - ph / 2 + .07), (u - pw / 2, u + pw / 2, z + ph / 2 - .07, z + ph / 2),
              (u - pw / 2, u - pw / 2 + .07, z - ph / 2, z + ph / 2), (u + pw / 2 - .07, u + pw / 2, z - ph / 2, z + ph / 2)):
        w.box(frame, a[0], a[1], .01, .12, a[2], a[3], bevel=.01)
    w.box(art, u - pw / 2 + .06, u + pw / 2 - .06, .01, .07, z - ph / 2 + .06, z + ph / 2 - .06, bevel=0)


def closed_door(w, u0, u1, d=-.12):
    """Laminate flush door with grooves, lever handle and wooden frame."""
    w.box("oak", u0 + .15, u1 - .15, d, d + .12, .03, B.DOOR_H - .15, bevel=.01)
    for z in (1.6, 3.1, 4.6, 6.1):
        w.box("brass", u0 + .16, u1 - .16, d + .118, d + .124, z, z + .025, bevel=0)
    c = u0 + .42
    w.box("black_metal", c - .06, c + .06, d + .12, d + .15, 2.95, 3.5, bevel=.01)
    w.box("black_metal", c - .03, c + .42, d + .22, d + .26, 3.28, 3.33, bevel=.015)
    w.box("black_metal", c - .025, c + .025, d + .14, d + .26, 3.28, 3.33, bevel=0)
    for a, b, z0, z1 in ((u0 - .2, u0, 0, B.DOOR_H + .2), (u1, u1 + .2, 0, B.DOOR_H + .2), (u0, u1, B.DOOR_H, B.DOOR_H + .2)):
        w.box("walnut", a, b, 0, .06, z0, z1, bevel=.01)


def wardrobe(w, u0, u1, depth, n):
    z = CEIL - .78
    w.box("white_lam", u0, u1, 0, depth, .25, z, bevel=0)
    w.box("black_metal", u0 + .05, u1 - .05, 0, depth - .15, 0, .25, bevel=0)
    third = (u1 - u0) / n
    for i in range(n):
        a = u0 + i * third
        w.doors("walnut" if i == n // 2 else "white_lam", a, a + third, 1, depth, .25, 6.9, hz=3.5)
    w.doors("white_lam", u0, u1, n, depth, 6.9, z, handle=None)


def skirting(w, u0, u1):
    w.box("white_lam", u0, u1, 0, .045, 0, .33, bevel=.01)


# ------------------------------------------------------------------- rooms
def hall():
    x0, x1, y0, y1 = O, B.XL - I, B.Y3 + I, B.Y4 - I
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    false_ceiling(x0, y0, x1, y1, 1.5, 30, [(x, y) for x in (3, 7, 11, 15.5) for y in (y0 + .75, y1 - .75)])
    N.panel("accent_wall", x0, 12.2, 0, CEIL - .75, d1=.02)
    skirting(N, x0, x1)
    skirting(E, y0, 29.8)
    skirting(W_, y0, 25.7)
    # TV wall: marble in the middle, fluted wood on both sides
    c = 6.0
    S.panel("marble", c - 2.8, c + 2.8, 0, CEIL - .75, d1=.08)
    for a, b in ((1.4, c - 2.8), (c + 2.8, 10.6)):
        S.box("walnut", a, b, 0, .04, 0, CEIL - .75, bevel=0)
        k = int((b - a) / .16)
        for i in range(k):
            u = a + (b - a) * (i + .5) / k
            S.box("walnut", u - .045, u + .045, .04, .13, 0, CEIL - .75, bevel=.012)
    S.box("led", c - 2.2, c + 2.2, .09, .11, 2.95, 5.15, bevel=0)
    S.box("black_metal", c - 2.38, c + 2.38, .14, .26, 2.75, 5.42, bevel=.02)
    S.box("screen", c - 2.34, c + 2.34, .255, .265, 2.80, 5.38, bevel=0)
    asset("modern_wooden_cabinet", c, y0 + 1.0, 0, 180)
    bpy.context.view_layer.update()
    for o in COLL["Interior"].objects:              # the shutters must sit inside the unit
        if o.name.startswith("modern_wooden_cabinet_") and o.type == "MESH":
            p = [o.matrix_world @ Vector(q) for q in o.bound_box]
            assert max(q.z for q in p) < .75 and abs(sum(q.y for q in p) / 8 - (y0 + 1) * FT) < .15, f"{o.name} is out of place"
    asset("ceramic_vase_01", c - 3.2, y0 + .95, 2.23, 0, .85)
    asset("potted_plant_04", c + 3.1, y0 + .95, 2.23)
    asset("standing_picture_frame_01", c + 2.5, y0 + 1.0, 2.23, 190)
    # seating
    rbox("rug_dark", 2.9, 26.6, .03, 11.1, 32.3, .055, .01)
    rbox("rug", 3.2, 26.9, .03, 10.8, 32.0, .07, .01)
    sofa(3.1, 10.9, y1 - .05)
    asset("coffee_table_round_01", 6.9, 28.9, .07)
    asset("potted_plant_04", 6.4, 29.2, 1.68, 40)
    for i, (m, s) in enumerate((("teal", .95), ("bedding", .85), ("mustard", .75))):   # books
        b = rbox(m, -s / 2, -.33, 0, s / 2, .33, .1, .01)
        b.location, b.rotation_euler.z = Vector((7.6, 28.6, 1.68 + i * .1)) * FT, .3 + .25 * i
    asset("modern_arm_chair_01", 13.2, 31.6, .03, -38)
    asset("potted_plant_01", 1.75, 32.6, .03, 0, 1.05)
    asset("side_table_01", 12.0, 33.2, .03, 0, .85)
    table_lamp(12.0, 33.2, 1.57)
    for i, u in enumerate((4.6, 7.0, 9.4)):
        framed_art(N, u, 5.6, 1.9, 2.6, ("art1", "art2", "art1")[i])
    asset("ceiling_fan", 7.0, 29.2, CEIL, coll="Ceiling")
    # window
    tube("black_metal", [(x0 + .42, 24.9, 8.45), (x0 + .42, 32.2, 8.45)], .035, smooth=False)
    curtain("sheer", "y", x0 + .25, 25.4, 31.8)
    curtain("drape", "y", x0 + .5, 24.9, 26.2)
    curtain("drape", "y", x0 + .5, 31.0, 32.2)
    closed_door(E, 30, 33.4)
    E.box("white_lam", 28.9, 29.5, 0, .04, 4.0, 4.4, bevel=.01)         # switch board
    E.box("frame", 28.95, 29.45, .04, .05, 4.05, 4.35, bevel=.005)


def kitchen():
    x0, y0, y1 = O, B.Y2 + I, B.Y3 - I
    N, S = Wall(3.6, y1, (1, 0), (0, -1)), Wall(3.9, y0, (1, 0), (0, 1))
    L = 6.9
    # base units, granite top with a real sink cut-out
    N.box("black_metal", .05, L - .05, 0, 1.75, 0, .35, bevel=0)
    N.box("white_lam", 0, L, 0, 1.92, .35, 2.63, bevel=0)
    N.doors("sage", 0, L, 4, 1.92, .35, 2.0, handle="h")
    N.doors("sage", 0, L, 4, 1.92, 2.0, 2.63, handle="h")
    su0, su1, sd0, sd1 = .6, 2.3, .4, 1.6
    for a in ((0, su0, 0, 2.08), (su1, L, 0, 2.08), (su0, su1, 0, sd0), (su0, su1, sd1, 2.08)):
        N.box("granite", *a, 2.64, 2.77, bevel=.008)
    N.box("steel", su0, su1, sd0, sd1, 2.635, 2.65, bevel=0)
    for a in ((su0, su0 + .03, sd0, sd1), (su1 - .03, su1, sd0, sd1), (su0, su1, sd0, sd0 + .03), (su0, su1, sd1 - .03, sd1)):
        N.box("steel", *a, 2.64, 2.785, bevel=0)
    tu = (su0 + su1) / 2
    tube("chrome", [N.at(tu, .22, 2.77), N.at(tu, .22, 3.6), N.at(tu, .5, 3.95), N.at(tu, .8, 3.7), N.at(tu, .82, 3.45)], .04)
    N.box("chrome", tu + .05, tu + .3, .2, .24, 2.95, 2.99, bevel=.01)
    # hob, pot, chimney
    hu = 5.1
    N.box("screen", hu - 1.15, hu + 1.15, .35, 1.75, 2.77, 2.80, bevel=.008)
    for du, d, r in ((-.7, .8, .28), (.0, 1.25, .2), (.7, .8, .28)):
        p = N.at(hu + du, d, 2.80)
        cyl("black_metal", p, r * .6, .06)
        cyl("brass", (p[0], p[1], 2.85), r * .4, .03)
        for a in range(4):
            q = a * math.pi / 2 + .78
            tube("black_metal", [(p[0] + .1 * math.cos(q), p[1] + .1 * math.sin(q), 2.93), (p[0] + r * 1.3 * math.cos(q), p[1] + r * 1.3 * math.sin(q), 2.93),
                                 (p[0] + r * 1.3 * math.cos(q), p[1] + r * 1.3 * math.sin(q), 2.8)], .017, smooth=False)
        cyl("steel", N.at(hu + du * .5, 1.62, 2.80), .07, .09)
    p = N.at(hu + .7, .8, 2.94)
    asset("pot_enamel_01", p[0], p[1], p[2], 20)
    N.panel("splash", -.4, L, 2.77, 5.0)
    N.box("steel", hu - 1.1, hu + 1.1, 0, 1.45, 5.1, 5.28, bevel=.015)
    N.box("steel", hu - .45, hu + .45, 0, .85, 5.28, CEIL, bevel=.01)
    N.box("lamp", hu - .6, hu + .6, .9, 1.0, 5.09, 5.1, bevel=0)
    for a, b, n in ((0, hu - 1.15, 3), (hu + 1.15, L, 1)):
        N.box("white_lam", a, b, 0, 1.0, 4.95, 7.6, bevel=0)
        N.doors("oak", a, b, n, 1.0, 4.95, 7.6, hz=5.7)
    area_light(N.at(1.9, .6, 4.92), (3.6, .1), 7, name="Under_Cabinet")
    # fridge
    F = Wall(.95, y1, (1, 0), (0, -1))
    F.box("black_metal", .02, 2.18, .1, 2.0, 0, 5.8, bevel=.02)
    F.box("steel", 0, 2.2, 2.0, 2.18, .15, 3.9, bevel=.03)
    F.box("steel", 0, 2.2, 2.0, 2.18, 3.93, 5.85, bevel=.03)
    for z0, z1 in ((2.4, 3.7), (4.1, 5.0)):
        F.box("chrome", 1.98, 2.04, 2.24, 2.29, z0, z1, bevel=.02)
        for z in (z0 + .1, z1 - .14):
            F.box("chrome", 1.99, 2.03, 2.17, 2.26, z, z + .04, bevel=0)
    # serving counter opposite
    S.box("black_metal", .05, 5.25, 0, 1.2, 0, .35, bevel=0)
    S.box("white_lam", 0, 5.3, 0, 1.36, .35, 2.63, bevel=0)
    S.doors("sage", 0, 5.3, 4, 1.36, .35, 2.63, hz=1.9)
    S.box("granite", -.02, 5.35, 0, 1.5, 2.64, 2.77, bevel=.008)
    S.panel("splash", 0, 5.3, 2.77, 4.6)
    for z in (5.0, 6.2):
        S.box("oak", .2, 5.1, 0, .8, z, z + .1, bevel=.01)
    S.box("black_metal", .3, 1.95, .15, 1.25, 2.79, 3.75, bevel=.02)    # microwave
    S.box("screen", .36, 1.5, 1.25, 1.265, 2.88, 3.66, bevel=0)
    S.box("steel", 1.54, 1.58, 1.27, 1.33, 2.9, 3.64, bevel=.01)
    q = S.at(4.6, .7)
    asset("jug_01", q[0], q[1], 2.77, 30)
    q = S.at(3.2, .75)
    lathe("ceramic", [(0, .02), (.2, 0), (.5, .28), (.53, .3), (.48, .28), (.18, .05), (0, .05)], (q[0], q[1], 2.77))
    for dx, dy, z in ((-.17, -.08, .2), (.16, -.12, .2), (0, .17, .2), (.02, -.01, .42)):
        lathe("fruit", [(.14 * math.sin(a * math.pi / 10), -.14 * math.cos(a * math.pi / 10)) for a in range(11)], (q[0] + dx, q[1] + dy, 2.79 + z), seg=20)
    for i in range(5):
        q = S.at(.7 + i * .42, .4)
        lathe("ceramic", [(0, 0), (.12, 0), (.15, .3), (.14, .3), (.11, .03), (0, .03)], (q[0], q[1], 5.1), seg=24)
    for i in range(4):
        q = S.at(3.2 + i * .45, .4)
        cyl("steel", (q[0], q[1], 5.1), .17, .5)
        cyl("oak", (q[0], q[1], 5.6), .175, .06)
    q = S.at(1.2, .4)
    asset("ceramic_vase_01", q[0], q[1], 6.3, 0, .7)
    q = S.at(4.0, .4)
    asset("potted_plant_04", q[0], q[1], 6.3)
    skirting(S, 5.35, 6.4)
    for x in (2.2, 5.5, 8.8, 12.4):
        downlight(x, 19.8, CEIL, 24)


def bedroom_1(duvet):
    x0, x1, y0, y1 = O, B.X1 - I, B.Y1 + O, B.Y2 - I
    W_, N = Wall(x0, 0, (0, 1), (1, 0)), Wall(0, y1, (1, 0), (0, -1))
    S, E = Wall(0, y0, (1, 0), (0, 1)), Wall(x1, 0, (0, 1), (-1, 0))
    false_ceiling(x0, y0, x1, y1, 1.4, 22, [(x, y) for x in (2.2, 5.4, 8.6) for y in (y0 + .7,)] + [(x1 - .7, 9.8)])
    W_.panel("accent_wall2", y0, y1, 0, CEIL - .75, holes=[(8.4, 12.4, B.SILL - .1, B.HEAD + .1)], d1=.02)
    bed(x0 + .03, 9.3, -90, duvet, "teal")
    for y in (6.05, 12.55):
        asset("side_table_01", x0 + .8, y, .03, 90, .9)
        table_lamp(x0 + .75, y, 1.65)
    wardrobe(N, 2.6, 8.6, 1.8, 4)
    rbox("rug", 3.6, 5.6, .03, 9.2, 12.9, .07, .01)
    tube("black_metal", [(2.2, y0 + .4, 8.45), (8.9, y0 + .4, 8.45)], .035, smooth=False)
    curtain("sheer", "x", y0 + .25, 2.7, 8.3)
    curtain("drape_teal", "x", y0 + .5, 2.2, 3.4)
    curtain("drape_teal", "x", y0 + .5, 7.7, 8.9)
    curtain("drape_teal", "y", x0 + .22, 8.2, 8.95, 2.7, 7.4, .08)
    curtain("drape_teal", "y", x0 + .22, 11.9, 12.6, 2.7, 7.4, .08)
    asset("ceiling_fan", 5.6, 9.4, CEIL, coll="Ceiling")
    closed_door(E, 12.2, 15)
    skirting(E, y0, 12.0)
    for a, b in ((x0, 3), (8, x1)):
        skirting(S, a, b)
    # low TV unit facing the bed
    E.box("walnut", 7.3, 11.3, 0, 1.0, .7, 1.7, bevel=.015)
    E.doors("white_lam", 7.3, 11.3, 3, 1.0, .7, 1.7, handle=None)
    E.box("screen", 7.5, 11.1, .05, .15, 2.8, 4.9, bevel=.01)
    # balcony
    asset("outdoor_table_chair_set_01", 5.6, 1.6, .03, 90, .95)
    asset("potted_plant_02", 1.3, 1.3, .03)


def bedroom_2(duvet):
    x0, x1, y0, y1 = B.X1 + I, B.CX - I, O, B.YB - I
    E, W_ = Wall(x1, 0, (0, 1), (-1, 0)), Wall(x0, 0, (0, 1), (1, 0))
    S, N = Wall(0, y0, (1, 0), (0, 1)), Wall(0, y1, (1, 0), (0, -1))
    false_ceiling(x0, y0, x1, y1, 1.4, 22, [(x, y0 + .7) for x in (13.5, 16.4, 19.3)] + [(x1 - .7, 2), (x1 - .7, 8.5)])
    E.panel("accent_wall", y0, y1, 0, CEIL - .75, d1=.02)
    bed(x1 - .03, 5.35, 90, duvet, "mustard")
    for y in (2.0, 8.7):
        asset("side_table_01", x1 - .8, y, .03, -90, .9)
        table_lamp(x1 - .75, y, 1.65)
    framed_art(E, 4.2, 5.4, 1.7, 2.2, "art2")
    framed_art(E, 6.5, 5.4, 1.7, 2.2, "art1")
    wardrobe(W_, .7, 7.2, 1.75, 4)
    rbox("rug", 13.2, 1.9, .03, 18.6, 8.9, .07, .01)
    a, b = B.WIN_A, B.WIN_B
    tube("black_metal", [(a - 1.1, y0 + .4, 8.0), (b + 1.1, y0 + .4, 8.0)], .035, smooth=False)
    curtain("sheer", "x", y0 + .22, a - .4, b + .4, z1=8.15)
    curtain("drape", "x", y0 + .45, a - 1.1, a + .1, z1=8.15)
    curtain("drape", "x", y0 + .45, b - .1, b + 1.1, z1=8.15)
    asset("ceiling_fan", 16.0, 5.3, CEIL, coll="Ceiling")
    skirting(S, 12.6, x1)
    skirting(N, 17.0, x1)
    closed_door(N, 10.95, 13.65)
    closed_door(N, 14.3, 16.8)


def wc(N, c, y1, plate=True):
    """Wall-hung WC on a north wall: stacked rounded sections (metres)."""
    rings, seg = ((.12, .10, .17), (.17, .135, .215), (.26, .165, .25), (.36, .18, .268), (.40, .182, .27)), 40

    def ring(z, a, b):
        out = []
        for i in range(seg):
            t = 2 * math.pi * i / seg
            e = .62 if math.sin(t) > 0 else .95                       # squarer at the wall
            sx, sy = math.cos(t), math.sin(t)
            out.append((c * FT + a * math.copysign(abs(sx) ** e, sx), y1 * FT - .012 - b + b * math.copysign(abs(sy) ** e, sy), z))
        return out

    def loft(sections):
        v = [p for s in sections for p in ring(*s)]
        k = len(sections)
        f = [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i) for j in range(k - 1) for i in range(seg)]
        f += [tuple(range(seg))[::-1], tuple((k - 1) * seg + i for i in range(seg))]
        o = mesh_ob("WC", v, f, P["ceramic"], smooth=True)
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method, m.angle_limit = .008, 3, "ANGLE", math.radians(50)
    loft(rings)
    loft(((.405, .187, .275), (.43, .187, .275)))
    if plate:
        N.box("chrome", c - .4, c + .4, .03, .06, 3.3, 3.85, bevel=.015)
    tube("chrome", [N.at(c - .85, .1, 1.2), N.at(c - .85, .1, 2.2)], .03, smooth=False)     # health faucet


def toilet_2():
    """Attached toilet 7'8" x 4'."""
    x0, x1, y0, y1 = B.XT + I, B.CX - I, B.YB + I, B.YT - I
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    N.panel("bath_tile", x0, x1, 0, 8.4, holes=[(19.8, 21.2, *B.VENT)])
    S.panel("bath_tile", x0, x1, 0, 8.4, holes=[(14.3, 16.8, 0, B.DOOR_H)])
    Wall(x0, 0, (0, 1), (1, 0)).panel("bath_tile", y0, y1, 0, 8.4)
    Wall(x1, 0, (0, 1), (-1, 0)).panel("bath_tile", y0, y1, 0, 8.4)
    rbox("ceiling", x0, y0, 8.4, x1, y1, 8.5, 0, coll="Ceiling")
    wc(N, 20.5, y1)
    N.box("walnut", 14.3, 16.3, .03, 1.35, 1.3, 2.55, bevel=.01)
    N.box("marble", 14.25, 16.35, .03, 1.45, 2.56, 2.68, bevel=.01)
    lathe("ceramic", [(0, .05), (.35, .06), (.55, .4), (.6, .42), (.62, .38), (.42, 0), (0, 0)], N.at(15.3, .75, 2.68))
    N.box("mirror", 14.4, 16.2, .05, .07, 3.7, 6.5, bevel=0)
    for x in (15.5, 19.5):
        downlight(x, (y0 + y1) / 2, 8.4, 20)


def bathroom():
    x0, x1, y0, y1 = B.XT2 + I, B.XL - I, B.YT + I, 23.31 - I
    top = 8.4
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    S, N = Wall(0, y0, (1, 0), (0, 1)), Wall(0, y1, (1, 0), (0, -1))
    rbox("ceiling", x0, y0, top, x1, y1, top + .1, 0, coll="Ceiling")
    W_.panel("bath_tile", y0, y1, 0, top, holes=[(15.3, 17.8, 0, B.DOOR_H)])
    E.panel("bath_tile", y0, y1, 0, top, holes=[(19, 21, *B.VENT)])
    S.panel("bath_tile", x0, x1, 0, top)
    N.panel("bath_tile", x0, x1, 0, top)
    closed_door(W_, 15.3, 17.8)
    wc(N, 15.75, y1)
    # vanity with counter-top basin and mirror
    E.box("walnut", 15.7, 18.1, .03, 1.45, 1.3, 2.55, bevel=.01)
    E.doors("walnut", 15.7, 18.1, 2, 1.45, 1.3, 2.55, handle="h")
    E.box("marble", 15.65, 18.15, .03, 1.55, 2.56, 2.68, bevel=.01)
    b = E.at(16.9, .78, 2.68)
    lathe("ceramic", [(0, .05), (.35, .06), (.6, .4), (.64, .42), (.66, .38), (.45, 0), (0, 0)], b)
    tube("chrome", [E.at(16.9, .14, 2.68), E.at(16.9, .14, 3.45), E.at(16.9, .35, 3.6), E.at(16.9, .55, 3.45)], .035)
    E.box("mirror", 15.9, 17.9, .07, .09, 3.7, 6.5, bevel=0)
    E.box("led", 15.95, 17.85, .035, .06, 3.75, 6.45, bevel=0)
    area_light(E.at(16.9, .25, 6.6), (.1, 1.9), 5, direction=(-.6, 0, -1), name="Mirror_Light")
    # shower corner
    rbox("shower_glass", 17.0, 20.9, .1, 17.03, y1 - .03, 6.6, 0)
    rbox("chrome", 16.98, 20.88, 0, 17.05, y1 - .03, .1, .01)
    rbox("chrome", 16.98, 20.87, .1, 17.05, 20.92, 6.6, .01)
    tube("chrome", [E.at(22.1, .1, 3.4), E.at(22.1, .1, 7.0), E.at(22.1, .4, 7.2), E.at(22.1, .85, 7.1)], .035)
    s = E.at(22.1, .85, 6.98)
    cyl("chrome", s, .38, .06)
    E.box("chrome", 21.75, 22.45, .03, .16, 3.3, 3.55, bevel=.03)
    # towel
    tube("chrome", [N.at(17.3, .18, 4.6), N.at(18.4, .18, 4.6)], .025, smooth=False)
    curtain("towel", "y", x0 + .16, 18.7, 19.9, 2.6, 4.7, .035, 3)
    tube("chrome", [W_.at(18.5, .16, 4.7), W_.at(20.1, .16, 4.7)], .03, smooth=False)
    for y in (16.6, 19.4, 22):
        downlight((x0 + x1) / 2, y, top, 20)


def shell():
    """Walls, floor and windows of flat 102 from the shared plan."""
    B.door_leaf = lambda *a, **k: None            # doors are modelled in detail here
    b = B.Builder("Flat", COLL["Shell"])
    B.flat_south(b)
    B.wall(b, "y", B.CX, 0, B.YT, B.INN)
    r = [(-O, -O, B.CX, B.YT), (-O, B.YT, B.XL, B.Y4)]
    for q in r:
        b.box("wall", q[0], q[1], -B.SLAB, q[2], q[3], 0)
        b.box("floor", q[0], q[1], 0, q[2], q[3], .02)
    b.finish()
    rbox("wall", B.XR - I, B.YT, 0, B.XR + I, B.YD, CEIL, 0, coll="Ceiling")   # far side of the duct
    rbox("wall", -60, -60, -2.2, 80, 90, -2, 0, coll="Top_Backdrop")
    for q in r:
        rbox("ceiling", q[0], q[1], CEIL, q[2], q[3], CEIL + .5, 0, coll="Ceiling")
    # light guides at the windows
    for loc, size, d in (((-.45, 28.6, 4.1), (5.6, 7), (1, 0, 0)), ((-.45, 19.6, 4.1), (5.4, 7), (1, 0, 0)),
                         ((-.45, 10.4, 5), (3.8, 4), (1, 0, 0)), ((5.5, B.Y1 - .45, 3.5), (5, 7), (0, 1, 0)),
                         ((16.4, -.45, 5), (3.6, 4), (0, 1, 0))):
        area_light(loc, size, 1, direction=d, portal=True, name="Portal")


# ------------------------------------------------------------------- scene
def sky(scene, sun_azimuth=-140, strength=1.0):
    w = bpy.data.worlds.new("Sky")
    w.use_nodes = True
    nt = w.node_tree
    co, mp, im = (nt.nodes.new("ShaderNode" + k) for k in ("TexCoord", "Mapping", "TexEnvironment"))
    im.image = bpy.data.images.load(os.path.join(ASSETS, "sky.hdr"))
    iw, ih = im.image.size
    px = np.empty(iw * ih * 4, np.float32)
    im.image.pixels.foreach_get(px)
    k = int(px.reshape(-1, 4)[:, :3].sum(1).argmax())
    az = -((k % iw) / iw - .5) * 2 * math.pi               # where the sun sits in the picture
    mp.inputs["Rotation"].default_value[2] = az - math.radians(sun_azimuth)
    nt.links.new(co.outputs["Generated"], mp.inputs[0])
    nt.links.new(mp.outputs[0], im.inputs[0])
    nt.links.new(im.outputs[0], nt.nodes["Background"].inputs[0])
    nt.nodes["Background"].inputs[1].default_value = strength
    scene.world = w


#        name: (eye, target, lens, exposure)
CAMS = {
    "hall": ((17.4, 26.6, 4.8), (4.4, 30.2, 3.9), 20, 1.2),
    "hall_tv": ((13.6, 33.3, 4.9), (4.4, 25.4, 3.9), 19, 1.2),
    "kitchen": ((13.6, 17.9, 5.0), (4.6, 21.0, 3.8), 19, 1.5),
    "bedroom_1": ((9.9, 12.0, 5.0), (1.6, 7.9, 3.0), 17, 1.2),
    "bedroom_2": ((12.9, 9.9, 5.0), (20.2, 3.9, 3.0), 18, 1.4),
    "bathroom": ((16.0, 15.35, 5.2), (16.9, 21.5, 3.3), 15, 1.3),
    "flat_102_top": ((10.7, 8, 74), (10.7, 16.9, 0), 55, .3),
}


ROOMS = [lambda d: hall(), lambda d: kitchen(), bedroom_1, bedroom_2,
         lambda d: bathroom(), lambda d: toilet_2()]
PORTRAIT = {"flat_102_top"}
BLEND = f"flat_{FLAT}.blend"
OUT = {}                             # camera name -> image path, if not the default


def mirror_flat():
    """Turn flat 102 into flat 101 by reflecting everything about the party wall."""
    root = bpy.data.objects.new("Mirror_101", None)
    root.scale.x, root.location.x = -1, B.W * FT
    tops = {o for c in COLL.values() for o in c.objects if o.parent is None}
    COLL["Interior"].objects.link(root)
    for o in tops:
        o.parent = root


def main():
    assert FLAT in ("101", "102"), "only flats 101 and 102 are modelled"
    B.check()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "Flat_" + FLAT
    for n in ("Shell", "Interior", "Ceiling", "Lights", "Top_Backdrop"):
        COLL[n] = bpy.data.collections.new(n)
        sc.collection.children.link(COLL[n])
    COLL["Top_Backdrop"].hide_render = COLL["Top_Backdrop"].hide_viewport = True
    make_materials()
    shell()
    duvet = duvet_mesh(5 * FT, 6.4 * FT, 1.8 * FT)
    for room in ROOMS:
        room(duvet)
    if FLAT == "101":
        mirror_flat()
    sky(sc, -40 if FLAT == "101" else -140)     # morning sun in the east, afternoon in the west
    for n, (eye, target, lens, exposure) in CAMS.items():
        if FLAT == "101":
            eye, target = ((B.W - p[0], *p[1:]) for p in (eye, target))
        c = B.camera(sc, "Cam_" + n, eye, target, lens=lens)
        c.data.clip_start = .03
        c["exposure"] = exposure
    sc.camera = bpy.data.objects["Cam_hall"]
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = SAMPLES, True, .03
    cy.use_denoising, cy.sample_clamp_indirect, cy.blur_glossy = True, 4, .5
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 9, 5, 4
    cy.transparent_max_bounces, cy.caustics_reflective, cy.caustics_refractive = 16, False, False
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.unit_settings.system = "METRIC"
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, BLEND), compress=True)
    if "--render" in sys.argv:
        names = sys.argv[sys.argv.index("--render") + 1]
        for n in CAMS if names == "all" else names.split(","):
            name = "101_" + n.replace("flat_102_", "") if FLAT == "101" else n
            render(sc, n, OUT.get(n) or os.path.join(HERE, name + ".png"))
    print("DONE")


def render(sc, n, path):
    top = n.endswith("_top")
    sc.camera = bpy.data.objects["Cam_" + n]
    sc.view_settings.exposure = sc.camera["exposure"]
    COLL["Ceiling"].hide_render, COLL["Top_Backdrop"].hide_render = top, not top
    sc.render.resolution_x, sc.render.resolution_y = (RES[1], RES[0]) if n in PORTRAIT else RES
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
