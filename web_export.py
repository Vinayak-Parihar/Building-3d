"""Files for the web demo (web/).

blender -b building_v2.blend     --python web_export.py -- building
blender -b flat_101_actual.blend --python web_export.py -- pano 4096 12 all     (width, samples, rooms)
"todo" instead of "all" renders only the rooms that are not yet that wide, so a stopped run can go on.
Neither run changes the .blend file.
"""
import json
import math
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
WEB, FT, W = os.path.join(HERE, "web"), .3048, 43.875
args = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene

if args[0] == "building":
    for o in list(bpy.data.objects):
        if o.type in {"LIGHT", "CAMERA"} or o.name.startswith("Furniture_") or o.name == "Ground_soil":
            bpy.data.objects.remove(o)
    for me in bpy.data.meshes:                 # merge the wall grid back into big flat faces
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        if me.name.endswith("_floor"):         # the tile edge lies in the outer wall face and flickers
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.normal.z) < .5], context="FACES")
        bmesh.ops.dissolve_limit(bm, angle_limit=.001, verts=bm.verts, edges=bm.edges)
        bm.to_mesh(me)
        bm.free()
    out = os.path.join(WEB, "building.glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_active_scene=True, export_texcoords=False,
                              export_animations=False, export_yup=True)
    print("SAVED", out, os.path.getsize(out) // 1024, "KB")
else:
    width, spp, names = int(args[1]), int(args[2]), args[3]
    flat = sc.name.split("_")[-1].lower()      # the scene is called Flat_101, Flat_102, Flat_103 or Lobby
    rooms = json.load(open(os.path.join(WEB, "rooms.json")))[flat]
    night = "_night" if os.environ.get("NIGHT") else ""      # set together with outside/outside.py
    PANO = os.path.join(WEB, "pano", *([] if flat == "101" else [flat]))
    os.makedirs(PANO, exist_ok=True)
    cam = bpy.data.cameras.new("Pano")
    cam.type, cam.panorama_type, cam.clip_start = "PANO", "EQUIRECTANGULAR", .03
    ob = bpy.data.objects.new("Pano", cam)
    sc.collection.objects.link(ob)
    # image centre = east, so the picture lines up with three.js world axes
    ob.rotation_euler = (math.pi / 2, 0, -math.pi / 2)
    sc.camera = ob
    bpy.data.collections["Ceiling"].hide_render = False
    bpy.data.collections["Top_Backdrop"].hide_render = True
    sc.cycles.samples = spp
    # use a graphics card when Cycles finds one
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.refresh_devices()
        cards = [d for d in prefs.devices if d.type == kind]
        if cards:
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            print("RENDERING ON", kind, ", ".join(d.name for d in cards), flush=True)
            break
    else:
        print("RENDERING ON CPU", flush=True)
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, width // 2, 100
    r.image_settings.file_format, r.image_settings.quality = "JPEG", 88

    def done(n):
        p = os.path.join(PANO, n + night + ".jpg")
        return os.path.exists(p) and bpy.data.images.load(p).size[0] == width
    if names == "todo":
        names = ",".join(n for n in rooms if not done(n))
    for n in rooms if names == "all" else filter(None, names.split(",")):
        x, y, z = rooms[n]["eye"]
        ob.location = ((W - x if flat == "101" else x) * FT, y * FT, z * FT)
        sc.view_settings.exposure = rooms[n]["exposure"] if night else rooms[n].get("exposure_day", rooms[n]["exposure"])
        # finished under another name first, so the site never loads half a file
        tmp, out = (os.path.join(PANO, n + night + e) for e in (".part.jpg", ".jpg"))
        r.filepath, t = tmp, time.time()
        bpy.ops.render.render(write_still=True)
        os.replace(tmp, out)
        print(f"SAVED {n} {time.time() - t:.0f}s {os.path.getsize(out) // 1024} KB", flush=True)
print("DONE")
