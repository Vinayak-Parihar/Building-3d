"""Files for walking through flat 101 in real-time 3D (web/walk.html), next to the 360 photos.

Run from the project folder, in this order:
  blender -b flat_101_actual.blend --python walk_export.py -- scene        doors open, pieces joined, where one can walk
  blender -b walk_101.blend --python walk_export.py -- export              web/walk/flat_101.glb
  blender -b walk_101.blend --python walk_export.py -- bake 40             light of the day  (light_a, light_b, view)
  NIGHT=1 blender -b walk_101.blend --python walk_export.py -- bake 40     light of the night
walk_101.blend is only a step in between and can be deleted. flat_101_actual.blend is not changed.

The light is worked out once by Cycles and kept in pictures without the colour of the surfaces, so the page can paint
a wall in any colour. Light is stored as log2(1 + 64 x) / log2(1 + 64 * 16), which keeps dark corners and sun spots alike.
"""
import functools
import json
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "web", "walk")
FT, W = .3048, 43.875
SIZE = {"a": 2048, "b": 2048}        # light pictures: a = walls, floors and everything box shaped, b = the rest
TOP = 16
args = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene
T0 = time.time()
os.makedirs(OUT, exist_ok=True)

# rooms in plan feet of flat 102, as in web/app.js (flat 101 is the mirror image)
ROOMS = {
    "hall": [(0, 23.97, 18.83, 34.34)], "kitchen": [(0, 15.59, 10.56, 23.97)],
    "passage": [(10.56, 10.56, 13.89, 14.94), (10.56, 14.94, 14.46, 23.97)],
    "bedroom_1": [(0, 4.03, 10.56, 15.59)], "bedroom_2": [(10.56, 0, 21.94, 10.56)],
}
# wall the door is in (axis, place), from, to, hinge side, the way it opens, and how far in degrees; plan feet
DOORS = [("x", 10.56, 12.2, 15.0, 0, -1, 150), ("y", 10.56, 10.95, 13.65, 0, -1, 88),
         ("y", 10.56, 14.3, 16.8, 1, -1, 88), ("x", 14.46, 15.3, 17.8, 0, 1, 88)]


def encode(x):
    return np.log2(1 + 64 * np.clip(x, 0, TOP)) / math.log2(1 + 64 * TOP)


def save_jpg(px, path, quality=90):
    """px: (h, w, 3) in 0..1, first row at the bottom, written as it is."""
    h, w = px.shape[:2]
    im = bpy.data.images.new("out", w, h)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.dstack([px, np.ones((h, w))]).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = path, "JPEG"
    im.save(quality=quality)
    bpy.data.images.remove(im)
    print("SAVED", path, os.path.getsize(path) // 1024, "KB", flush=True)


# ------------------------------------------------------------------ materials
def principled(m):
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.node_tree else None


def upstream(sock):
    """All nodes that feed a socket."""
    seen, todo = [], [l.from_node for l in sock.links]
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.append(n)
            todo += [l.from_node for i in n.inputs for l in i.links]
    return seen


@functools.lru_cache(None)
def own_uv(m):
    """True for the downloaded models, whose pictures are placed by UVs."""
    b = principled(m)
    return bool(b) and any(n.type == "TEX_IMAGE" and n.projection == "FLAT" for n in upstream(b.inputs["Base Color"]))


@functools.lru_cache(None)
def period(m):
    """Size in metres of one repeat of a material's pattern, or None for a plain colour."""
    b = principled(m)
    if not b or not b.inputs["Base Color"].links:
        return None
    nodes = upstream(b.inputs["Base Color"])
    for n in nodes:
        if n.type == "TEX_BRICK":
            return 2 * n.inputs["Brick Width"].default_value, 4 * n.inputs["Row Height"].default_value
        if n.type == "TEX_IMAGE":
            s = 1 / n.inputs["Vector"].links[0].from_node.inputs["Scale"].default_value[0]
            return s, s
    if m.name == "Zigzag_Tile":
        return 1.2, 1.19
    return (.6, .6) if "Granite" in m.name else None


def plane_bake(m, size, upright, px):
    """Picture of one repeat of a material's own colour."""
    x, y = size
    v = [(0, 0, 0), (x, 0, 0), (x, 0, y), (0, 0, y)] if upright else [(0, 0, 0), (x, 0, 0), (x, y, 0), (0, y, 0)]
    me = bpy.data.meshes.new("Swatch")
    me.from_pydata(v, [], [(0, 1, 2, 3)])
    me.uv_layers.new(name="UV").data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    c = m.copy()
    nt = c.node_tree
    src = principled(c).inputs["Base Color"].links[0].from_socket
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(src, em.inputs[0])
    nt.links.new(em.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
    im = bpy.data.images.new("T_" + m.name, px, px)
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = im
    nt.nodes.active = t
    me.materials.append(c)
    ob = bpy.data.objects.new("Swatch", me)
    sc.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    sc.cycles.samples = 8
    bpy.ops.object.bake(type="EMIT", margin=0)
    im.pack()
    bpy.data.objects.remove(ob)
    bpy.data.materials.remove(c)
    return im


def mean_colour(m, upright):
    im = plane_bake(m, (2, 2), upright, 64)
    px = np.empty(64 * 64 * 4, np.float32)
    im.pixels.foreach_get(px)
    c = px.reshape(-1, 4)[:, :3].mean(0)
    bpy.data.images.remove(im)
    return tuple(float(v) for v in np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4))


def simple(m, upright, art=None):
    """The same look with only what glTF knows: a colour or picture, roughness, metal and see-through."""
    s = bpy.data.materials.new("tmp")
    s.use_nodes = True
    b, nt = s.node_tree.nodes["Principled BSDF"], s.node_tree
    s.use_backface_culling = False
    p = principled(m)
    if not p:                                              # glass and curtain cloth are mixed from other shaders
        kinds = {n.type: n for n in m.node_tree.nodes}
        if "BSDF_DIFFUSE" in kinds:
            b.inputs["Base Color"].default_value = kinds["BSDF_DIFFUSE"].inputs[0].default_value
            b.inputs["Alpha"].default_value = 1 - max(n.inputs[0].default_value for n in m.node_tree.nodes if n.type == "MIX_SHADER" and abs(n.inputs[0].default_value - .5) > 1e-4) if sum(n.type == "MIX_SHADER" for n in m.node_tree.nodes) > 1 else .8
            b.inputs["Roughness"].default_value = .9
        else:
            b.inputs["Base Color"].default_value = (.8, .9, .9, 1)
            b.inputs["Alpha"].default_value, b.inputs["Roughness"].default_value = .1, .03
        return s
    base, rough = p.inputs["Base Color"], p.inputs["Roughness"]
    b.inputs["Metallic"].default_value = 0 if p.inputs["Metallic"].links else p.inputs["Metallic"].default_value
    r = rough.default_value
    if rough.links:
        q = [n for n in upstream(rough) if n.type == "MAP_RANGE"]
        r = (q[0].inputs["To Min"].default_value + q[0].inputs["To Max"].default_value) / 2 if q else .6
    b.inputs["Roughness"].default_value = r
    im = None
    if own_uv(m):
        im = next(n for n in upstream(base) if n.type == "TEX_IMAGE").image
        if max(im.size) > 512:
            im = im.copy()
            im.scale(512, 512 * im.size[1] // im.size[0])
            im.pack()
        al = p.inputs["Alpha"]
        if al.links:
            q = next((n for n in upstream(al) if n.type == "TEX_IMAGE"), None)
            if q:
                a = q.image.copy()
                a.scale(*im.size)
                a.pack()
                t = nt.nodes.new("ShaderNodeTexImage")
                t.image = a
                out = t.outputs[1 if q.outputs[1].links else 0]
                g = nt.nodes.new("ShaderNodeMath")          # alpha is cut, not blended
                g.operation, g.inputs[1].default_value = "GREATER_THAN", .5
                nt.links.new(out, g.inputs[0])
                nt.links.new(g.outputs[0], b.inputs["Alpha"])
    elif art:
        im = plane_bake(m, art, True, 512)
    elif period(m):
        im = plane_bake(m, period(m), upright, 1024 if any(n.type == "TEX_BRICK" for n in upstream(base)) else 512)
    elif base.links:
        b.inputs["Base Color"].default_value = (*mean_colour(m, upright), 1)
    else:
        b.inputs["Base Color"].default_value = base.default_value
    if im:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = im
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
    if p.inputs["Emission Strength"].default_value and not p.inputs["Emission Color"].links:
        b.inputs["Emission Color"].default_value = p.inputs["Emission Color"].default_value
        b.inputs["Emission Strength"].default_value = 1
    return s


# ---------------------------------------------------------------------- scene
def plan(v):
    """World metres of flat 101 -> plan feet of flat 102."""
    return W - v.x / FT, v.y / FT, v.z / FT


def room_at(x, y):
    return next((r for r, qs in ROOMS.items() for a, b, c, d in qs if a < x < c and b < y < d), None)


def open_doors(obs):
    """Every door stands open; of the two leaves in a wall only the one on the side it opens to is kept."""
    for axis, at, u0, u1, end, out, far in DOORS:
        found = []
        for o in obs:
            q = [plan(o.matrix_world @ Vector(c)) for c in o.bound_box]
            lo, hi = [min(p[i] for p in q) for i in range(3)], [max(p[i] for p in q) for i in range(3)]
            u, d = (1, 0) if axis == "x" else (0, 1)
            if lo[u] > u0 + .1 and hi[u] < u1 - .1 and lo[d] > at - .75 and hi[d] < at + .75 and hi[2] < 7 and hi[2] > .1:
                found.append((o, (lo[d] + hi[d]) / 2))
        assert 2 <= len(found) < 60, (axis, at, u0, len(found))
        u = u1 - .15 if end else u0 + .15
        face = at + out * .1875
        for o, d in found:
            if (d - at) * out < 0:
                obs.remove(o)
                bpy.data.objects.remove(o)
                continue
            # plan -> turn about the hinge -> plan; the handle has to be away from the hinge, so the leaf may be swapped first
            mid = (u0 + u1) / 2
            P = Matrix(((-1 / FT, 0, 0, W), (0, 1 / FT, 0, 0), (0, 0, 1 / FT, 0), (0, 0, 0, 1)))
            k = 1 if axis == "x" else 0
            swap = Matrix.Identity(4)
            if not end:
                swap[k][k], swap[k][3] = -1, 2 * mid
            h = Vector((face, u, 0)) if axis == "x" else Vector((u, face, 0))
            along = Vector((0, -1 if end else 1)) if axis == "x" else Vector((-1 if end else 1, 0))
            to = Vector((out, 0)) if axis == "x" else Vector((0, out))
            a = math.copysign(math.radians(far), along.x * to.y - along.y * to.x)
            turn = Matrix.Translation(h) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation(-h)
            o.matrix_world = P.inverted() @ turn @ swap @ P @ o.matrix_world
        print("DOOR", axis, at, u0, len(found), "parts")


def make_scene():
    sc.cycles.device = "CPU"
    bpy.data.collections["Ceiling"].hide_viewport = False
    for n in ("Top_Backdrop", "Outside"):
        for o in list(bpy.data.collections[n].objects):
            bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    obs = [o for n in ("Shell", "Interior", "Ceiling") for o in bpy.data.collections[n].objects if o.type in ("MESH", "CURVE")]
    # leave the mirror behind: every piece gets its own place
    place = {o: o.matrix_world.copy() for o in obs}
    for o in obs:
        o.parent = None
    for o in obs:
        o.matrix_world = place[o]
    lamps = [o for o in sc.objects if o.type == "LIGHT"]
    place = {o: o.matrix_world.copy() for o in lamps}
    for o in lamps:
        o.parent = None
        o.matrix_world = place[o]
    bpy.context.view_layer.update()
    open_doors(obs)
    bpy.context.view_layer.update()

    made, dg = [], bpy.context.evaluated_depsgraph_get()
    print("OPEN", round(time.time() - T0), "s", flush=True)
    for o in obs:
        box = o.type == "MESH" and (o.name.startswith(("Box", "Flat_")))
        me = o.data.copy() if box else bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        if not me.polygons:
            continue
        if box:
            me.shade_flat()
        elif len(me.polygons) > 600:                      # lighter models for phones
            t = bpy.data.objects.new("t", me)
            sc.collection.objects.link(t)
            md = t.modifiers.new("d", "DECIMATE")
            leaves = "plant" in o.name.lower() or any(m and ("leaf" in m.name.lower() or "plant" in m.name.lower()) for m in me.materials)
            md.ratio = max(600 / len(me.polygons), .2 if leaves else .03 if "dirt" in o.name or "pebbles" in o.name else .07)
            me2 = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(t)
            me = me2
        mats = [s.material for s in o.material_slots] if o.material_slots else list(me.materials)
        keep = bool(mats) and mats[0] is not None and own_uv(mats[0]) and len(me.uv_layers) > 0
        if keep:
            act = me.uv_layers.active
            uv = np.empty(len(me.loops) * 2, np.float32)
            act.data.foreach_get("uv", uv)
        else:
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            uv = np.empty((len(me.loops), 2), np.float32)
            art = mats[0] if mats and mats[0] and mats[0].name.startswith("Art_") else None
            lo, span = co.min(0), np.maximum(np.ptp(co, 0), 1e-3)
            for f in me.polygons:
                m = mats[f.material_index] if mats else None
                n, li = f.normal, list(f.loop_indices)
                c = co[[me.loops[i].vertex_index for i in li]]
                up = abs(n.z) > .7
                a, b = (0, 1) if up else (1, 2) if abs(n.x) > abs(n.y) else (0, 2)
                if art:
                    a = 0 if span[0] > span[1] else 1
                    uv[li] = np.stack([(c[:, a] - lo[a]) / span[a], (c[:, 2] - lo[2]) / span[2]], 1)
                    continue
                px, py = (m and period(m)) or (1, 1)
                uv[li] = np.stack([c[:, a] / px, c[:, b] / py], 1)
            uv = uv.ravel()
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name="UV0").data.foreach_set("uv", uv)
        for a in [a.name for a in me.color_attributes]:
            me.color_attributes.remove(me.color_attributes[a])
        me.materials.clear()
        for m in mats:
            me.materials.append(m)
        night = o.get("night_only")
        mw = o.matrix_world.copy()
        me.transform(mw)
        if mw.determinant() < 0:
            me.flip_normals()
        q = bpy.data.objects.new("Night" if night else "a" if box else "b", me)
        if night:
            q["night_only"] = True
        made.append(q)
    for o in obs:
        bpy.data.objects.remove(o)
    print("PIECES", len(made), round(time.time() - T0), "s", flush=True)
    flat = bpy.data.collections.new("Flat")
    sc.collection.children.link(flat)
    for q in made:
        flat.objects.link(q)

    # paint: one material for every room, so each can have its own colour
    paint = bpy.data.materials["Cream_Paint"]
    rooms = {}
    for r in ROOMS:
        rooms[r] = paint.copy()
        rooms[r].name = "Paint_" + r
    for q in made:
        me = q.data
        if paint not in list(me.materials):
            continue
        base, slot = list(me.materials).index(paint), {}
        for r, m in rooms.items():
            slot[r] = len(me.materials)
            me.materials.append(m)
        for f in me.polygons:
            if f.material_index == base:
                x, y, z = plan(f.center + f.normal * .03)
                r = room_at(x, y) if 0 < z < 9.6 else None
                if r:
                    f.material_index = slot[r]

    groups, parts = {}, {k: [q for q in made if q.name.split(".")[0] == k] for k in ("a", "b", "Night")}
    for k, g in parts.items():
        bpy.ops.object.select_all(action="DESELECT")
        for q in g:
            q.select_set(True)
        bpy.context.view_layer.objects.active = g[0]
        if len(g) > 1:
            bpy.ops.object.join()
        groups[k] = bpy.context.view_layer.objects.active
        groups[k].name = k
    a = groups["a"]
    bm = bmesh.new()
    bm.from_mesh(a.data)
    under = [f for f in bm.faces if f.normal.z < -.9 and f.calc_center_median().z < .002]      # nobody sees the floor from below
    bmesh.ops.delete(bm, geom=under, context="FACES")
    bmesh.ops.dissolve_limit(bm, angle_limit=.001, verts=bm.verts, edges=bm.edges, delimit={"MATERIAL", "NORMAL"})
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(a.data)
    bm.free()
    for k in ("a", "b"):
        o = groups[k]
        o.data.uv_layers.new(name="Light")
        o.data.uv_layers.active = o.data.uv_layers["Light"]
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(50 if k == "a" else 75), island_margin=0, area_weight=0)
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(margin_method="FRACTION", margin=2.2 / SIZE[k], rotate=True, shape_method="AABB")
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = np.empty(len(o.data.loops) * 2, np.float32)
        o.data.uv_layers["Light"].data.foreach_get("uv", uv)
        o.data.calc_loop_triangles()
        print("PIECE", k, len(o.data.loop_triangles), "triangles, light picture", uv.reshape(-1, 2).min(0), uv.reshape(-1, 2).max(0), flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "walk_101.blend"), compress=True)

    walkable(groups)
    print("GRID", round(time.time() - T0), "s", flush=True)


def export():
    """web/walk/flat_101.glb from walk_101.blend."""
    groups = {k: bpy.data.objects[k] for k in ("a", "b", "Night")}
    upright = {}
    for o in groups.values():
        for f in o.data.polygons:
            m = o.material_slots[f.material_index].material
            upright[m] = upright.get(m, 0) + (-f.area if abs(f.normal.z) > .7 else f.area)
    everything = bpy.context.view_layer.layer_collection.children
    for c in everything:
        c.exclude = True                                   # only the swatch is there while its picture is made
    sc.world = None
    sc.cycles.device = "CPU"
    art_size = {"Art_1": (1.9 * FT, 2.5 * FT), "Art_2": (1.9 * FT, 2.5 * FT)}
    done = {}
    for o in groups.values():
        for s in o.material_slots:
            m = s.material
            if m not in done:
                n = m.name
                done[m] = simple(m, upright.get(m, 1) > 0, art_size.get(n))
                done[m].name = "s_" + n
            s.material = done[m]
    for c in everything:
        c.exclude = False
    for o in groups.values():
        o.data.uv_layers.active = o.data.uv_layers["UV0"]
        o.data.uv_layers["UV0"].active_render = True
    bpy.ops.object.select_all(action="DESELECT")
    for o in groups.values():
        o.select_set(True)
    path = os.path.join(OUT, "flat_101.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_animations=False,
                              export_image_format="WEBP", export_image_quality=82, export_lights=False, export_cameras=False)
    print("SAVED", path, os.path.getsize(path) // 1024, "KB")


def walkable(groups):
    """walk.json: a grid of 0.1 ft in plan feet; one character for six cells, 1 = a person fits there."""
    dg = bpy.context.evaluated_depsgraph_get()
    trees = [BVHTree.FromObject(o, dg) for k, o in groups.items() if k != "Night"]
    step, x0, y0, nx, ny, r = .1, -.4, -.4, 226, 352, .55 * FT
    free = np.zeros((ny, nx), bool)
    for j in range(ny):
        for i in range(nx):
            x, y = (W - (x0 + i * step)) * FT, (y0 + j * step) * FT
            free[j, i] = not any(t.find_nearest(Vector((x, y, z * FT)), r)[0] for z in (.9, 1.8, 2.9, 4.0, 5.1) for t in trees)
    todo = [(int((11.8 - x0) / step), int((27.6 - y0) / step))]      # only what can be reached from the hall
    seen = np.zeros_like(free)
    while todo:
        i, j = todo.pop()
        if 0 <= i < nx and 0 <= j < ny and free[j, i] and not seen[j, i]:
            seen[j, i] = True
            todo += [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
    rows = ["".join(chr(48 + int("".join("1" if c else "0" for c in row[k:k + 6]).ljust(6, "0"), 2)) for k in range(0, nx, 6)) for row in seen]
    json.dump({"step": step, "x0": x0, "y0": y0, "nx": nx, "ny": ny, "rows": rows}, open(os.path.join(OUT, "walk.json"), "w"), separators=(",", ":"))
    for r_, qs in {**ROOMS, "balcony": [(0, 0, 10.56, 4.03)], "attached_toilet": [(13.89, 10.56, 21.94, 14.94)], "common_toilet": [(14.46, 14.94, 18.83, 23.31)]}.items():
        n = sum(seen[int((b - y0) / step):int((d - y0) / step), int((a - x0) / step):int((c - x0) / step)].sum() for a, b, c, d in qs)
        print("WALK", r_, round(n * step * step, 1), "sq ft")


# ----------------------------------------------------------------------- bake
def surroundings():
    """The neighbourhood, sun and sky of the 360 photos (outside/outside.py without its last lines, which render)."""
    src = os.path.join(HERE, "outside", "outside.py")
    code = open(src, encoding="utf8").read()
    cut = code.index('src = os.path.join(KIT, "web_export.py")')
    exec(compile(code[:cut], src, "exec"), {"__file__": src, "__name__": "outside"})


def denoised(px, facing):
    """Cleans a (h, w, 3) picture of light with Blender's own denoiser; facing keeps neighbouring pieces apart."""
    h, w = px.shape[:2]

    def picture(name, q):
        im = bpy.data.images.new(name, w, h, float_buffer=True)
        im.colorspace_settings.name = "Non-Color"
        im.pixels.foreach_set(np.dstack([q, np.ones((h, w))]).astype(np.float32).ravel())
        im.update()
        return im
    im, im2 = picture("noisy", px), picture("facing", facing)
    im3 = picture("there", np.repeat((np.abs(facing).sum(2, keepdims=True) > .1) * .6, 3, 2))
    s = bpy.data.scenes.new("Clean")
    s.use_nodes = True
    nt = s.node_tree
    nt.nodes.clear()
    i, i2, i3, d, c = (nt.nodes.new("CompositorNode" + k) for k in ("Image", "Image", "Image", "Denoise", "Composite"))
    i.image, i2.image, i3.image, d.use_hdr = im, im2, im3, True
    nt.links.new(i2.outputs[0], d.inputs["Normal"])
    nt.links.new(i3.outputs[0], d.inputs["Albedo"])
    nt.links.new(i.outputs[0], d.inputs[0])
    nt.links.new(d.outputs[0], c.inputs[0])
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.image_settings.file_format, s.render.image_settings.color_depth = "OPEN_EXR", "32"
    s.render.filepath = os.path.join(bpy.app.tempdir, "clean.exr")
    s.camera = None
    bpy.ops.render.render(write_still=True, scene=s.name)
    out = bpy.data.images.load(s.render.filepath)
    out.colorspace_settings.name = "Non-Color"
    q = np.empty(w * h * 4, np.float32)
    out.pixels.foreach_get(q)
    bpy.data.images.remove(out)
    bpy.data.scenes.remove(s)
    os.remove(os.path.join(bpy.app.tempdir, "clean.exr"))
    return q.reshape(h, w, 4)[:, :, :3]


def bake(spp, which):
    night = "_night" if os.environ.get("NIGHT") else ""
    surroundings()
    sc.cycles.device = "CPU"
    sc.render.threads_mode, sc.render.threads = "FIXED", max(1, (os.cpu_count() or 4) - 1)      # the computer stays usable
    sc.cycles.samples = spp
    sc.cycles.use_adaptive_sampling = False
    lit = bpy.data.objects.get("Night")
    if lit:
        lit.hide_render = not night
    for k in which:
        if k == "view":
            continue
        o, n, t0 = bpy.data.objects[k], SIZE[k] // (2 if "half" in args else 1), time.time()
        im = bpy.data.images.new("bake_" + k, n, n, float_buffer=True)
        im.colorspace_settings.name = "Non-Color"
        for s in o.material_slots:
            nt, p = s.material.node_tree, principled(s.material)
            if p:                                          # metal has no diffuse light of its own to keep
                for l in list(p.inputs["Metallic"].links):
                    nt.links.remove(l)
                p.inputs["Metallic"].default_value = 0
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = im
            nt.nodes.active = t
        o.data.uv_layers.active = o.data.uv_layers["Light"]
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=6, uv_layer="Light", use_clear=True)
        px = np.empty(n * n * 4, np.float32)
        im.pixels.foreach_get(px)
        sc.cycles.samples = 1
        bpy.ops.object.bake(type="NORMAL", normal_space="OBJECT", margin=6, uv_layer="Light", use_clear=True)
        sc.cycles.samples = spp
        up = np.empty(n * n * 4, np.float32)
        im.pixels.foreach_get(up)
        up = up.reshape(n, n, 4)
        px = denoised(px.reshape(n, n, 4)[:, :, :3], (up[:, :, :3] * 2 - 1) * (up[:, :, 3:] > .5))
        print("BAKED", k, round(time.time() - t0), "s, mean", px.mean(), "max", px.max(), flush=True)
        save_jpg(encode(px), os.path.join(OUT, f"light_{k}{night}.jpg"))
    if "view" in which:                                    # what is seen through the windows
        for n in ("a", "b", "Night"):
            if n in bpy.data.objects:
                bpy.data.objects[n].hide_render = True
        cam = bpy.data.cameras.new("Pano")
        cam.type, cam.panorama_type, cam.clip_start = "PANO", "EQUIRECTANGULAR", .03
        ob = bpy.data.objects.new("Pano", cam)
        sc.collection.objects.link(ob)
        ob.location, ob.rotation_euler = ((W - 8) * FT, 17 * FT, 5 * FT), (math.pi / 2, 0, -math.pi / 2)
        sc.camera = ob
        r = sc.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = 3072, 1536, 100
        r.image_settings.file_format, r.image_settings.color_depth = "OPEN_EXR", "16"
        r.filepath = os.path.join(bpy.app.tempdir, "view.exr")
        sc.cycles.samples, sc.cycles.use_denoising = 16, True
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(r.filepath)
        im.colorspace_settings.name = "Non-Color"
        px = np.empty(3072 * 1536 * 4, np.float32)
        im.pixels.foreach_get(px)
        print("VIEW", round(time.time() - t0), "s", flush=True)
        save_jpg(encode(px.reshape(1536, 3072, 4)[:, :, :3]), os.path.join(OUT, f"view{night}.jpg"), 86)


if args[0] == "scene":
    make_scene()
elif args[0] == "export":
    export()
else:
    bake(int(args[1]), args[2].split(",") if len(args) > 2 else ["a", "b", "view"])
print("DONE")
