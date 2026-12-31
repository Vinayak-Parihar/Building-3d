"""Puts the demo's neighbourhood around a flat or the lobby, then renders 360 photos with web_export.py.

Run from the project folder:
  node outside/dump.mjs                      after any change to the houses, trees or road in web/app.js
  blender -b flat_101_actual.blend --python outside/outside.py -- pano 4096 12 balcony
With NIGHT=1 in the environment the photos are taken at night and saved as <room>_night.jpg.
The .json files come from dump.mjs, which reads the neighbourhood out of web/app.js. The .blend is not changed.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(bpy.data.filepath)
FT, W = .3048, 43.875
DOWN = 10 * FT                    # the flats are one floor above the parking
NIGHT = bool(os.environ.get("NIGHT"))
FAR = 480 * FT
coll = bpy.data.collections.new("Neighbourhood")
bpy.context.scene.collection.children.link(coll)


def material(name, rough, leaf=None, grain=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, n = m.node_tree, m.node_tree.nodes
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    col = n.new("ShaderNodeVertexColor")
    col.layer_name = "Col"
    out = col.outputs["Color"]
    if grain:                     # weathered plaster and earth instead of one flat colour
        g, no, ramp, mix = (n.new("ShaderNode" + k) for k in ("NewGeometry", "TexNoise", "MapRange", "VectorMath"))
        no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = .9, 6
        nt.links.new(g.outputs["Position"], no.inputs["Vector"])
        ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = .3, .7
        ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 1 - grain, 1 + grain * .4
        nt.links.new(no.outputs["Fac"], ramp.inputs["Value"])
        mix.operation = "SCALE"
        nt.links.new(out, mix.inputs[0])
        nt.links.new(ramp.outputs["Result"], mix.inputs["Scale"])
        out = mix.outputs["Vector"]
    nt.links.new(out, b.inputs["Base Color"])
    if leaf:
        t = n.new("ShaderNodeTexImage")
        t.image = leaf
        nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    return m


def leaf_image(size=256):
    rng = np.random.default_rng(4)
    y, x = np.mgrid[0:size, 0:size] / size - .5
    a = np.zeros((size, size), np.float32)
    for _ in range(95):
        t, d = rng.uniform(0, 2 * math.pi), math.sqrt(rng.uniform()) * .41
        cx, cy, r = math.cos(t) * d, math.sin(t) * d, t + rng.uniform(-.9, .9)
        u, v = (x - cx) * math.cos(r) + (y - cy) * math.sin(r), -(x - cx) * math.sin(r) + (y - cy) * math.cos(r)
        a[(u / rng.uniform(.055, .086)) ** 2 + (v / rng.uniform(.02, .033)) ** 2 < 1] = 1
    im = bpy.data.images.new("Leaves", size, size, alpha=True)
    im.pixels.foreach_set(np.dstack([np.ones((size, size, 3), np.float32), a]).ravel())
    im.pack()
    return im


def mesh(name, co, faces, cols, mat, uv=None):
    """co: (n, 3); faces: (m, k) vertex indices; cols: linear rgb per vertex."""
    m, k = faces.shape
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.loops.add(m * k)
    me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    me.polygons.add(m)
    me.polygons.foreach_set("loop_start", np.arange(0, m * k, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set(
        "color", np.hstack([cols, np.ones((len(cols), 1))]).astype(np.float32).ravel())
    if uv is not None:
        me.uv_layers.new(name="UV").data.foreach_set("uv", uv[faces.ravel()].astype(np.float32).ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


plain, glass = material("Hood_Plain", .85, grain=.16), material("Hood_Glass", .12)
leaves = material("Hood_Leaves", .6, leaf=leaf_image())
for i, d in enumerate(json.load(open(os.path.join(HERE, "hood.json")))):
    pos, idx = np.array(d["pos"]).reshape(-1, 3), np.array(d["idx"]).reshape(-1, 3)
    M = np.array(d["mat"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    col = np.array(d["col"]).reshape(-1, 3)
    near = np.hypot(M[:, 0, 3] - W * FT / 2, M[:, 2, 3]) < FAR
    near |= np.abs(M[:, :3, :3]).max((1, 2)) > 40          # roads reach further than their middle
    if i == 1:                                             # window panes that light up at night
        col[:] = .025
    M, col = M[near], col[near]
    p = np.einsum("nij,vj->nvi", M[:, :3, :3], pos) + M[:, None, :3, 3]
    p = np.stack([p[..., 0], -p[..., 2], p[..., 1] - DOWN], -1)
    n, v = p.shape[:2]
    f = (idx[None] + np.arange(n)[:, None, None] * v).reshape(-1, 3)
    kind = d["kind"]
    mesh(f"Hood_{i}_{kind}", p.reshape(-1, 3), f, np.repeat(col, v, 0), leaves if kind.startswith("Plane") else glass if i == 1 else plain,
         np.tile(np.array(d["uv"]).reshape(-1, 2), (n, 1)) if kind.startswith("Plane") else None)
    print("OUTSIDE", kind, n, "of", len(near))


def box(c, x0, y0, z0, x1, y1, z1):
    co = np.array([(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]) * FT - (0, 0, DOWN)
    f = np.array([(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    mesh("Hood_Plot", co, f, np.tile(c, (8, 1)), plain)


# tar road and paver blocks, as drawn in app.js
def tiled(name, px, rough, bump):
    h, w = px.shape[:2]
    im = bpy.data.images.new(name, w, h)
    im.pixels.foreach_set(np.dstack([px, np.ones((h, w))]).astype(np.float32).ravel())
    im.pack()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t, k = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeBump")
    t.image, b.inputs["Roughness"].default_value = im, rough
    k.inputs["Strength"].default_value, k.inputs["Distance"].default_value = bump, .01
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Color"], k.inputs["Height"])
    nt.links.new(k.outputs["Normal"], b.inputs["Normal"])
    return m


rng = np.random.default_rng(3)
tar = np.repeat(rng.normal(.27, .055, (512, 512, 1)), 3, 2).clip(.1, .5)
pave = np.full((528, 384, 3), (.36, .34, .31))
for r in range(12):
    for i in range(-1, 6):
        x0 = i * 64 + r % 2 * 32 + 2
        base = np.array((158, 154, 147) if r < 2 or r > 9 else (164, 84, 62)) + rng.uniform(-13, 13)
        pave[r * 44 + 2:r * 44 + 42, max(0, x0):max(0, x0 + 60)] = base / 255
pave = (pave + rng.normal(0, .02, pave.shape[:2] + (1,))).clip(0, 1)
tar, pave = tiled("Hood_Tar", tar, .9, .35), tiled("Hood_Pavers", pave, .85, .4)
street = json.load(open(os.path.join(HERE, "street.json")))
for (x0, x1, y0, y1, z), m, tx, ty in [(street["ROAD"], tar, 7, 7)] + [(f, pave, 4, 5.5) for f in street["FOOTPATH"]]:
    mesh("Hood_Street", np.array([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]) * FT - (0, 0, DOWN), np.array([(0, 1, 2, 3)]), np.ones((4, 3)), m,
         np.array([(0, 0), ((x1 - x0) / tx, 0), ((x1 - x0) / tx, (y1 - y0) / ty), (0, (y1 - y0) / ty)]))

# cars and bikes
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "..", "web", "vehicles.glb"))
new = [o for o in bpy.data.objects if o not in before]
for kind, x, y, a, z, c in json.load(open(os.path.join(HERE, "vehicles.json"))):
    ob = next(o for o in new if o.name.split(".")[0] == kind).copy()
    coll.objects.link(ob)
    ob.rotation_mode = "XYZ"
    ob.location, ob.rotation_euler = (x * FT, y * FT, z * FT - DOWN), (0, 0, a)
    for s in ob.material_slots:
        if s.material.name.startswith("Paint"):
            s.link, m = "OBJECT", s.material.copy()
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)
            s.material = m
for o in new:
    bpy.data.objects.remove(o)

# our own plot, as in building.py
box((.42, .40, .38), -13.4, -14, -.9, W + 13.4, 65.7, -.3)
for x in (-14, W + 13.4):
    box((.75, .74, .72), x, -14, -.9, x + .6, 66.3, 5)
# the old plain lawn becomes dry ground at road level
soil = bpy.data.materials["Ground"]
for ob in bpy.data.collections["Outside"].objects:
    if any(s.material == soil for s in ob.material_slots):
        ob.location.z += 31 * FT - DOWN - 1 * FT
        print("GROUND top now", round(max((ob.matrix_basis @ v.co).z for v in ob.data.vertices) / FT, 2), "ft")
nt = soil.node_tree
g, no, ramp = (nt.nodes.new("ShaderNode" + k) for k in ("NewGeometry", "TexNoise", "ValToRGB"))
no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = .12, 8
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .38, .62
ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (.12, .13, .05, 1), (.26, .19, .10, 1)
nt.links.new(g.outputs["Position"], no.inputs["Vector"])
nt.links.new(no.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
bpy.context.scene.cycles.transparent_max_bounces = 32


def glowing(name, colour, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.8, .78, .74, 1)
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*colour, 1), strength
    return m


# the lamp above the balcony door, as in the 3D view: centre of the box and the way it shines (plan feet)
flat = bpy.context.scene.name.split("_")[-1]
LAMPS = {"101": ((W - 5, 3.55, 7.9), (0, -1)), "102": ((5, 3.55, 7.9), (0, -1)), "103": ((3.28, 39.3, 7.9), (-1, 0))}
if flat in LAMPS:
    (x, y, z), (dx, dy) = LAMPS[flat]
    lw, ld = (.7, .1) if dy else (.1, .7)
    box((1, 1, 1), x - lw, y - ld, z - .2 + 10, x + lw, y + ld, z + .2 + 10)
    lamp = [o for o in coll.objects if o.name.startswith("Hood_Plot")][-1]
    lamp.data.materials[0] = glowing("Balcony_Lamp", (1, .78, .5), 7 if NIGHT else 0)
    if NIGHT:
        li = bpy.data.lights.new("Balcony_Light", "AREA")
        li.size, li.energy, li.color = .3, 22, (1, .78, .52)
        ob = bpy.data.objects.new("Balcony_Light", li)
        coll.objects.link(ob)
        ob.location = ((x + dx * .35) * FT, (y + dy * .35) * FT, (z - .3) * FT)
        ob.rotation_euler = Vector((dx * .5, dy * .5, -1)).to_track_quat("-Z", "Y").to_euler()
        ob.visible_camera = False
# street lamps on the electricity poles, as in app.js: arm over the road, head, bulb (plan feet, up from the ground)
for x in range(-170, 300, 92):
    x += .35
    box((.15, .14, .13), x - .11, -58.2, 22.89, x + .11, -49.6, 23.11)
    box((.15, .14, .13), x - .475, -50.25, 23.45, x + .475, -47.75, 23.85)
    box((1, 1, 1), x - .35, -50, 23.32, x + .35, -48, 23.44)
    bulb = [o for o in coll.objects if o.name.startswith("Hood_Plot")][-1]
    bulb.data.materials[0] = glowing("Street_Lamp", (1, .72, .38), 40 if NIGHT else 0)
    if NIGHT:
        li = bpy.data.lights.new("Street_Light", "SPOT")
        li.energy, li.color, li.spot_size, li.spot_blend, li.shadow_soft_size = 5000, (1, .72, .42), math.radians(125), 1, .15
        ob = bpy.data.objects.new("Street_Light", li)          # a spot shines straight down
        coll.objects.link(ob)
        ob.location = (x * FT, -49 * FT, 23.25 * FT - DOWN)
        ob.visible_camera = False
if NIGHT:
    # a dark blue sky with faint clouds, and light in the neighbours' windows
    wt = bpy.context.scene.world.node_tree
    bg = wt.nodes["Background"]
    im = next(n for n in wt.nodes if n.type == "TEX_ENVIRONMENT")
    for l in list(bg.inputs[1].links):
        wt.links.remove(l)
    for o in bpy.data.objects:                   # daytime sun off, the lamps that rest by day on
        if o.type == "LIGHT" and o.data.type == "SUN":
            o.hide_render = True
        elif o.get("night_only"):
            o.hide_render = False
    bw, tint_ = wt.nodes.new("ShaderNodeRGBToBW"), wt.nodes.new("ShaderNodeVectorMath")
    low = wt.nodes.new("ShaderNodeMath")
    low.operation, low.inputs[1].default_value = "MINIMUM", 1.5        # the sun in the picture must not shine at night
    tint_.operation, tint_.inputs[0].default_value = "SCALE", (.022, .034, .075)
    wt.links.new(im.outputs[0], bw.inputs[0])
    wt.links.new(bw.outputs[0], low.inputs[0])
    wt.links.new(low.outputs[0], tint_.inputs["Scale"])
    wt.links.new(tint_.outputs["Vector"], bg.inputs[0])
    for o in coll.objects:
        if o.name.startswith("Hood_1_"):
            o.data.materials[0] = glowing("Hood_Lit", (1, .7, .36), 1.6)
src = os.path.join(KIT, "web_export.py")
exec(compile(open(src, encoding="utf8").read(), src, "exec"), {"__file__": os.path.join(os.environ.get("PANO_ROOT", KIT), "web_export.py"), "__name__": "__main__"})
