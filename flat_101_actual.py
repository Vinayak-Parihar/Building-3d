"""Flat 101 with the finishes seen in the site video, plus sample furniture.

Add  --flat 102  after the -- for flat 102 with the same finishes (flat_102_actual.blend).

Run:  blender --python flat_101_actual.py
      blender -b --python flat_101_actual.py -- --render all     (or: --render hall,kitchen)
Saves flat_101_actual.blend and images/101_actual/*.png.
Written in flat 102 coordinates and mirrored at the end, like interior.py.
Sizes of windows, counters and fittings are estimated from the video.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import interior as T  # noqa: E402
from interior import (B, CEIL, FT, I, O, P, Wall, area_light, asset, bed, curtain, cyl, lathe,  # noqa: E402
                      link, mesh_ob, new_mat, rbox, sofa, table_lamp, tex_mat, tile_mat, tube)

B.FRENCH, B.VENT = (1.0, 6.9), (4.3, 7.0)
B.SIDE_WIN = ((17.2, 22.2), (26.7, 31.6))
B.BAL_DOOR, B.WASH_WALL = ("gap", 3.3, 6.7), False
T.FLAT = "102" if "--flat" in sys.argv and sys.argv[sys.argv.index("--flat") + 1] == "102" else "101"
T.BLEND, T.SAMPLES = f"flat_{T.FLAT}_actual.blend", 20
COOL = (1, .95, .88)
SUN, SKY_SEEN, SKY_LIGHT = 11, 1.2, 4.8         # daylight is much stronger than the room lamps
BEAM = 8.3                                       # underside of the beam between hall and kitchen


# --------------------------------------------------------------- materials
def zigzag_mat(name, light, dark, w=.085, p=.075):
    """Black and cream chevron tiles; w = stripe pitch, p = half a zigzag (metres)."""
    m = new_mat(name, light, .35)
    nt = m.node_tree
    n, ln = nt.nodes, nt.links.new
    co, sep, pp, add, div, fr, gt, mx = (n.new("ShaderNode" + k) for k in (
        "TexCoord", "SeparateXYZ", "Math", "Math", "Math", "Math", "Math", "Mix"))
    for node, op, v in ((pp, "PINGPONG", p), (add, "ADD", 0), (div, "DIVIDE", w), (fr, "FRACT", 0), (gt, "GREATER_THAN", .5)):
        node.operation = op
        node.inputs[1].default_value = v
    mx.data_type = "RGBA"
    mx.inputs[6].default_value, mx.inputs[7].default_value = (*light, 1), (*dark, 1)
    ln(co.outputs["Object"], sep.inputs[0])
    ln(sep.outputs[0], pp.inputs[0])
    ln(pp.outputs[0], add.inputs[0])
    ln(sep.outputs[1], add.inputs[1])
    for a, b in ((add, div), (div, fr), (fr, gt)):
        ln(a.outputs[0], b.inputs[0])
    ln(gt.outputs[0], mx.inputs[0])
    ln(mx.outputs[2], n["Principled BSDF"].inputs["Base Color"])
    return m


def speckle_mat(name, base, spot):
    """Polished granite."""
    m = new_mat(name, base, .09)
    nt = m.node_tree
    nz, rp = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
    co = nt.nodes.new("ShaderNodeTexCoord")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 160, 3
    e = rp.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .42, (*base, 1), .68, (*spot, 1)
    nt.links.new(co.outputs["Object"], nz.inputs[0])
    nt.links.new(nz.outputs["Fac"], rp.inputs[0])
    nt.links.new(rp.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def lived_in(m, tone, rough, bumps, tile=None, grout=.92):
    """Uneven colour, shine and surface (values: realistic-scene-notes/materials.md).

    tone = how much the colour drifts, rough = (shiniest, dullest), bumps = (waves per metre, height in metres) each.
    Keep rough on one side of .27: the denoiser treats the two sides differently and draws an outline between them.
    tile = (w, h) in metres gives every floor tile its own shade and a slight tilt, so reflections break at the joints.
    """
    nt = m.node_tree
    n, ln, b = nt.nodes, nt.links.new, nt.nodes["Principled BSDF"]
    co = n.new("ShaderNodeTexCoord").outputs["Object"]

    def noise(scale, detail=3):
        q = n.new("ShaderNodeTexNoise")
        q.inputs["Scale"].default_value, q.inputs["Detail"].default_value = scale, detail
        ln(co, q.inputs["Vector"])
        return q.outputs["Fac"]

    def span(src, lo, hi, a=.3, z=.7):
        q = n.new("ShaderNodeMapRange")
        for k, v in (("From Min", a), ("From Max", z), ("To Min", lo), ("To Max", hi)):
            q.inputs[k].default_value = v
        ln(src, q.inputs["Value"])
        return q.outputs["Result"]

    def vec(op, x, y):
        q = n.new("ShaderNodeVectorMath")
        q.operation = op
        ln(x, q.inputs[0])
        if isinstance(y, tuple):
            q.inputs[1].default_value = y
        else:
            ln(y, q.inputs["Scale" if op == "SCALE" else 1])
        return q.outputs[0]

    base, normal = b.inputs["Base Color"], b.inputs["Normal"]
    if base.links:
        col = base.links[0].from_socket
    else:
        q = n.new("ShaderNodeRGB")
        q.outputs[0].default_value = base.default_value
        col = q.outputs[0]
    col = vec("SCALE", col, span(noise(.7), 1 - tone, 1 + tone))
    shine = span(noise(1.7, 6), *rough)
    if tile:
        rnd = n.new("ShaderNodeTexWhiteNoise")
        rnd.noise_dimensions = "2D"
        brick = next(q for q in n if q.type == "TEX_BRICK")
        flat = brick.inputs["Vector"].links[0].from_socket       # already turned upright for wall tiles
        ln(vec("FLOOR", vec("DIVIDE", flat, (*tile, 1)), (0, 0, 0)), rnd.inputs["Vector"])
        col = vec("SCALE", col, span(rnd.outputs["Value"], .94, 1.06, 0, 1))
        joint = n.new("ShaderNodeMix")
        ln(brick.outputs["Fac"], joint.inputs[0])
        ln(shine, joint.inputs[2])
        joint.inputs[3].default_value = grout
        shine = joint.outputs[0]
    ln(col, base)
    ln(shine, b.inputs["Roughness"])
    for scale, height in bumps:
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 1, height
        ln(noise(scale, 2), bp.inputs["Height"])
        if normal.links:
            ln(normal.links[0].from_socket, bp.inputs["Normal"])
        ln(bp.outputs[0], normal)
    if tile:
        lean = vec("MULTIPLY", vec("SUBTRACT", rnd.outputs["Color"], (.5, .5, .5)), (.006, .006, .006))
        ln(vec("NORMALIZE", vec("ADD", normal.links[0].from_socket, lean), (0, 0, 0)), normal)
    return m


def stain(m, at, reach, color, amount, dull, scale):
    """Patchy marks round one spot, after lived_in: at and reach in plan feet, dull = extra roughness."""
    nt = m.node_tree
    n, ln, b = nt.nodes, nt.links.new, nt.nodes["Principled BSDF"]
    co, far, nz, near, spots, k, add, fac = (n.new("ShaderNode" + q) for q in (
        "TexCoord", "VectorMath", "TexNoise", "MapRange", "MapRange", "Math", "Math", "Math"))
    mix = n.new("ShaderNodeMix")
    far.operation, far.inputs[1].default_value = "DISTANCE", Vector(at) * FT
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = scale, 5
    for q, a, z in ((near, reach * FT, reach * FT * .2), (spots, .3, .75)):
        q.interpolation_type = "SMOOTHSTEP"
        q.inputs["From Min"].default_value, q.inputs["From Max"].default_value = a, z
    ln(co.outputs["Object"], far.inputs[0])
    ln(co.outputs["Object"], nz.inputs["Vector"])
    ln(far.outputs["Value"], near.inputs["Value"])
    ln(nz.outputs["Fac"], spots.inputs["Value"])
    k.operation = fac.operation = "MULTIPLY"
    ln(near.outputs["Result"], k.inputs[0])
    ln(spots.outputs["Result"], k.inputs[1])
    ln(k.outputs[0], fac.inputs[0])
    fac.inputs[1].default_value = amount
    mix.data_type, mix.inputs[7].default_value = "RGBA", (*color, 1)
    ln(fac.outputs[0], mix.inputs[0])
    ln(b.inputs["Base Color"].links[0].from_socket, mix.inputs[6])
    ln(mix.outputs[2], b.inputs["Base Color"])
    add.operation, add.inputs[1].default_value = "MULTIPLY_ADD", dull
    ln(k.outputs[0], add.inputs[0])
    ln(b.inputs["Roughness"].links[0].from_socket, add.inputs[2])
    ln(add.outputs[0], b.inputs["Roughness"])


_design_materials = T.make_materials


def make_materials():
    _design_materials()
    grey = lived_in(tile_mat("Floor_Grey", 1.2, .6, (.42, .43, .44), (.27, .28, .29), marble=.12),
                    .06, (.06, .16), ((2.5, .0006),), tile=(1.2, .6))
    zig = zigzag_mat("Zigzag_Tile", (.66, .63, .56), (.035, .04, .045))
    B.M.update({
        "wall": lived_in(new_mat("Cream_Paint", (.80, .745, .61)), .07, (.40, .66), ((1.3, .03), (60, .002))),
        "floor": grey, "parquet": grey, "balcony": zig,
        "tile": tile_mat("Toilet_Floor", .6, .6, (.10, .10, .105), (.05, .05, .05), .4),
        "frame": new_mat("Aluminium_White", (.74, .74, .73), .35),
        "clad": new_mat("Balcony_Wall", (.07, .035, .025), .6),       # dark brown, as on the building
    })
    q = math.pi / 2
    P.update({
        "zigzag": zig, "grey": grey,
        "ceil_brown": new_mat("Ceiling_Brown", (.27, .085, .027), .6),
        "wood_tile": tex_mat("Wood_Look_Tile", "laminate_floor_02", 2.2, (1, .60, .36), rough=.22, bump=.02),
        "maroon": lived_in(speckle_mat("Maroon_Granite", (.030, .007, .007), (.055, .015, .013)), .1, (.08, .16), ()),
        "black_granite": speckle_mat("Black_Granite", (.012, .012, .013), (.05, .05, .05)),
        "kitchen_tile": lived_in(tile_mat("Kitchen_Tile", 1.2, .6, (.72, .66, .55), (.10, .09, .08), wall=True, marble=.12),
                                 .04, (.07, .16), ((2.5, .0006),), tile=(1.2, .6)),
        "white_tile": tile_mat("White_Marble_Tile", 1.2, .6, (.80, .80, .79), (.05, .05, .05), .1, wall=True, marble=.45),
        "grey_tile": tile_mat("Grey_Toilet_Tile", 1.2, .6, (.47, .48, .48), (.04, .04, .04), .12, wall=True, marble=.30),
        "teak": tex_mat("Teak", "dark_wood", .9, (.95, .58, .28), rot=(0, q, 0), rough=.35, bump=.05, sat=.6, gain=1.8),
        "door_dark": tex_mat("Door_Laminate", "dark_wood", 1.0, (.80, .62, .52), rot=(0, q, 0), rough=.3, bump=.03, sat=.75, gain=1.1),
        "main_door": tex_mat("Main_Door", "laminate_floor_02", 2.4, (1, .62, .40), rot=(0, q, 0), rough=.4, bump=.03),
        "carving": new_mat("Door_Carving", (.17, .07, .035), .5),
        "white_metal": new_mat("White_Metal", (.80, .80, .79), .35),
        "panel_light": T.emit_mat("Ceiling_Panel", COOL, 7),
        "shade_off": new_mat("Lamp_Shade_Off", (.74, .66, .54), .9),
        "frost": T.sheer_mat("Frosted_Glass", (.86, .90, .90), .25),
        "plastic": new_mat("White_Plastic", (.85, .85, .84), .3),
        "greens": new_mat("Ground", (.13, .15, .07), 1),
    })
    for m in ("white_tile", "grey_tile"):
        lived_in(P[m], .04, (.07, .16), ((2.5, .0006),), tile=(1.2, .6))
    lived_in(B.M["tile"], .06, (.32, .48), ((2.5, .0006),), tile=(.6, .6))
    lived_in(P["sage"], .05, (.30, .44), ((2, .0008),))
    lived_in(P["white_lam"], .04, (.30, .42), ())
    lived_in(P["oak"], .08, (.34, .52), ())
    lived_in(P["steel"], .03, (.30, .40), ())
    lived_in(P["black_metal"], .1, (.30, .50), ())
    # cooking oil on the tiles behind the stove, dried water round the sink and the tap
    back, white = B.Y3 - I, (.80, .78, .72)
    stain(P["kitchen_tile"], (8.4, back, 3.6), 1.9, (.60, .43, .22), .22, .10, 9)
    stain(P["kitchen_tile"], (5.05, back, 3.2), 1.3, white, .12, .10, 45)
    stain(P["maroon"], (5.05, back - 1, 2.8), 1.5, white, .006, .10, 45)


T.make_materials = make_materials


# ------------------------------------------------------------------ pieces
def panel_light(x, y, z, power=22, night_only=False):
    rbox("white_metal", x - .24, y - .24, z - .025, x + .24, y + .24, z, .005, coll="Ceiling")
    glow = rbox("panel_light", x - .2, y - .2, z - .03, x + .2, y + .2, z - .02, 0, coll="Ceiling")
    lamp = area_light((x, y, z - .05), (.4, .4), power, color=COOL, name="Panel_Light")
    if night_only:                               # switched on by outside/outside.py for the night photos
        for o in (glow, lamp):
            o["night_only"] = o.hide_render = True


def tube_light(w, u, z=7.8, power=30):
    w.box("white_metal", u - 2, u + 2, 0, .1, z - .06, z + .06, bevel=.01)
    w.box("panel_light", u - 1.95, u + 1.95, .1, .14, z - .045, z + .045, bevel=.01)
    p = w.at(u, .25, z)
    area_light(p, (.15, 3.8) if abs(w.u.y) > .5 else (3.8, .15), power, color=COOL,
               direction=(w.n.x, w.n.y, -.5), name="Tube_Light")


def by_night(make, *args):
    """Makes a lamp that rests by day; outside/outside.py switches it on for the night photos."""
    before = set(bpy.data.objects)
    make(*args)
    for o in set(bpy.data.objects) - before:
        if o.type == "LIGHT" or o.data.materials[0] in (P["panel_light"], P["shade"]):
            o["night_only"] = o.hide_render = True
    if make is table_lamp:                       # the plain cloth shade that is seen by day
        T.lathe("shade_off", [(.295, .7), (.215, 1.3)], args)


def window_frame(w, u0, u1, z0, z1, t=.22):
    """Maroon granite around a window, on the room side."""
    for a in ((u0 - t, u0 + .02, z0 - t, z1 + t), (u1 - .02, u1 + t, z0 - t, z1 + t), (u0 + .02, u1 - .02, z0 - t, z0 + .02), (u0 + .02, u1 - .02, z1 - .02, z1 + t)):
        w.box("maroon", a[0], a[1], -.2, .05, a[2], a[3], bevel=.008)


def louvres(w, u0, u1):
    z0, z1 = B.VENT
    window_frame(w, u0, u1, z0, z1, .18)
    for i in range(9):
        z = z0 + .15 + (z1 - z0 - .3) * i / 8
        o = w.box("frost", u0, u1, -.012, .012, -.17, .17, bevel=0)
        # tilt every blade about its own axis
        o.location.z = z * FT
        ax = Vector((w.u.x, w.u.y, 0))
        c = Vector((*w.at((u0 + u1) / 2, 0)[:2], 0)) * FT
        rot = Matrix.Rotation(math.radians(38), 4, ax)
        o.data.transform(Matrix.Translation(c) @ rot @ Matrix.Translation(-c))


def flush_door(w, u0, u1, leaf, frame, emblem=False, d=-.12):
    """Closed flush door; emblem=True adds the inlay lines and diamond seen in the bedrooms."""
    top = B.DOOR_H
    w.box(leaf, u0 + .15, u1 - .15, d, d + .12, .03, top - .15, bevel=.01)
    for a in ((u0 - .2, u0 + .17, 0, top + .2), (u1 - .17, u1 + .2, 0, top + .2), (u0 + .17, u1 - .17, top - .17, top + .2)):
        w.box(frame, a[0], a[1], -.1, .06, a[2], a[3], bevel=.01)
    face = d + .118
    if emblem:
        c = (u0 + u1) / 2 + .15
        for k in (-.28, 0, .28):
            w.box("brass", c + k - .008, c + k + .008, face, face + .006, .05, top - .17, bevel=0)
        for r, m, e in ((.30, "black_granite", .012), (.17, "white_metal", .016), (.13, "black_granite", .02)):
            v = [Vector(w.at(c + x, face + e, 3.9 + z)) * FT for x, z in ((-r, 0), (0, -r * 1.25), (r, 0), (0, r * 1.25))]
            mesh_ob("Emblem", v, [(0, 1, 2, 3)], P[m])
        lathe("steel", [(0, 0), (.1, 0), (.1, .03)], (0, 0, 0)).matrix_world = Matrix.Translation(Vector(w.at(u0 + .4, face, 3.3)) * FT)
        o = lathe("steel", [(0, -.1), (.07, -.08), (.1, 0), (.07, .08), (0, .1)], w.at(u0 + .4, face + .2, 3.3))
        o.name = "Knob"
        tube("steel", [w.at(u0 + .4, face, 3.3), w.at(u0 + .4, face + .15, 3.3)], .035, smooth=False)
    else:
        tube("steel", [w.at(u0 + .4, face, 3.3), w.at(u0 + .4, face + .13, 3.3), w.at(u0 + .8, face + .13, 3.3)], .028, smooth=False)
    w.box("black_granite", u0, u1, -.3, .02, .02, .06, bevel=0)           # threshold


def main_door(w, u0, u1):
    """Entrance door with the carved sunflower pattern."""
    flush_door(w, u0, u1, "main_door", "teak")
    face = -.12 + .122
    c, z = u1 - .35, 3.7
    v, f = [], []
    for k in range(8):
        r0, r1 = .55 + k * .24, .73 + k * .24
        n = 9 + k
        for i in range(n):
            a0 = math.radians(95 + 170 * (i + .5 * (k % 2)) / n)
            a1 = a0 + math.radians(170 / n * .62)
            q = [(c + r * math.cos(a), z + 1.3 * r * math.sin(a)) for r, a in ((r0, a0 + .02), (r1, a0), (r1, a1), (r0, a1 - .02))]
            if min(p[0] for p in q) < u0 + .3 or max(abs(p[1] - z) for p in q) > 2.9:
                continue
            m = len(v)
            v += [Vector(w.at(x, face + .004, y)) * FT for x, y in q]
            f.append((m, m + 1, m + 2, m + 3))
    mesh_ob("Carving", v, f, P["carving"])
    w.box("steel", u0 + .32, u0 + .38, .08, .13, 3.0, 4.6, bevel=.02)


def basin(w, u, z=2.7):
    """Small wall-hung wash basin with a wall mixer."""
    a, b, d, h = u - .75, u + .75, 1.1, .5
    for q in ((a, a + .09, 0, d, z - h, z), (b - .09, b, 0, d, z - h, z), (a + .05, b - .05, .01, .22, z - h + .01, z - .004),
              (a + .05, b - .05, d - .09, d - .004, z - h + .01, z - .004), (a + .04, b - .04, .02, d - .02, z - h + .02, z - h + .1)):
        w.box("ceramic", *q, bevel=.03)
    w.box("chrome", u - .02, u + .02, .5, .54, z - h + .1, z - h + .11, bevel=0)
    tube("chrome", [w.at(u - .3, .12, z + .55), w.at(u + .3, .12, z + .55)], .055, smooth=False)
    tube("chrome", [w.at(u, .12, z + .55), w.at(u, .4, z + .62), w.at(u, .62, z + .5)], .035)
    tube("steel", [w.at(u, .5, z - h), w.at(u, .5, z - 1.1), w.at(u, 0, z - 1.1)], .05, smooth=False)


def shower(w, u):
    """Black square shower head and diverter, steel spout."""
    tube("black_metal", [w.at(u, 0, 7.4), w.at(u, .55, 7.45)], .035, smooth=False)
    w.box("black_metal", u - .25, u + .25, .4, .9, 7.33, 7.4, bevel=.01)
    w.box("black_metal", u - .18, u + .18, .03, .07, 3.4, 4.0, bevel=.02)
    w.box("black_metal", u - .06, u + .06, .07, .25, 3.62, 3.74, bevel=.02)
    tube("chrome", [w.at(u, .03, 2.9), w.at(u, .35, 2.9), w.at(u, .42, 2.78)], .045)


def cistern(w, u):
    w.box("plastic", u - .65, u + .65, .04, .5, 3.4, 4.45, bevel=.06)
    tube("plastic", [w.at(u, .25, 3.4), w.at(u, .25, 2.3)], .06, smooth=False)
    tube("plastic", [w.at(u + .6, .3, 4.2), w.at(u + 1.0, .2, 4.1), w.at(u + .95, .1, 3.3)], .025)


def tiled(w, mat, u0, u1, z1, holes=()):
    w.panel(mat, u0, u1, 0, z1, holes=holes)


def skirt(w, u0, u1, mat="grey"):
    w.box(mat, u0, u1, 0, .04, 0, .33, bevel=.005)


def switches(w, u, z=4.1):
    w.box("plastic", u - .35, u + .35, 0, .03, z - .15, z + .15, bevel=.01)
    for k in range(4):
        w.box("white_metal", u - .28 + k * .15, u - .17 + k * .15, .03, .045, z - .07, z + .07, bevel=.005)


# ------------------------------------------------------------------- rooms
def hall(_):
    x0, x1, y0, y1 = O, B.XL - I, B.Y3 + I, B.Y4 - I
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    # brown dropped border with square lights
    w, z0 = 1.35, CEIL - .5
    for a in ((x0, y0, x1, y0 + w), (x0, y1 - w, x1, y1), (x0, y0 + w, x0 + w, y1 - w), (x1 - w, y0 + w, x1, y1 - w)):
        rbox("ceil_brown", a[0], a[1], z0, a[2], a[3], CEIL, 0, coll="Ceiling")
    for x in (3.2, 9.5, 15.8):
        for y in (y0 + w / 2, y1 - w / 2):
            panel_light(x, y, z0, night_only=True)
    # brown frame in the middle, crossed by two pairs of white bars
    cx, cy, a, b = (x0 + x1) / 2, (y0 + y1) / 2, 1.75, .75
    z = CEIL - .28
    for q in ((-a, -a, a, -b), (-a, b, a, a), (-a, -b, -b, b), (b, -b, a, b)):
        rbox("ceil_brown", cx + q[0], cy + q[1], z, cx + q[2], cy + q[3], CEIL, .01, coll="Ceiling")
    for s in (-1, 1):
        for k in (-.33, .33):
            rbox("ceiling", cx + s * .85, cy + k - .08, z - .12, cx + s * 2.3, cy + k + .08, z, .01, coll="Ceiling")
    asset("ceiling_fan", cx, cy, CEIL, coll="Ceiling")
    # beam over the kitchen opening
    rbox("wall", 10.9, B.Y3 - I, BEAM, x1, B.Y3 + I, CEIL, 0, coll="Ceiling")
    # beside the kitchen opening the wall is that of the common toilet, a little further back
    yt = 23.31 + I
    rbox("wall", B.XT2 - I, yt, BEAM, x1, B.Y3 - I, CEIL, 0, coll="Ceiling")
    window_frame(W_, *B.SIDE_WIN[1], *B.FRENCH)
    main_door(E, 30, 33.4)
    switches(N, 16.6)
    for wl, p, q in ((N, x0, x1), (S, x0, 10.9), (Wall(0, yt, (1, 0), (0, 1)), B.XT2 - I, x1), (W_, y0, y1), (E, yt, 29.8)):
        skirt(wl, p, q)
    # sample furniture
    c = 6.0
    S.box("black_metal", c - 2.38, c + 2.38, .05, .17, 2.95, 5.62, bevel=.02)
    S.box("screen", c - 2.34, c + 2.34, .165, .175, 3.0, 5.58, bevel=0)
    asset("modern_wooden_cabinet", c, y0 + 1.0, .03, 180)
    asset("ceramic_vase_01", c - 3.2, y0 + .95, 2.26, 0, .85)
    asset("potted_plant_04", c + 3.1, y0 + .95, 2.26)
    rbox("rug_dark", 2.9, 26.6, .03, 11.1, 32.3, .055, .01)
    rbox("rug", 3.2, 26.9, .03, 10.8, 32.0, .07, .01)
    before = set(T.COLL["Interior"].objects)
    sofa(3.1, 10.9, y1 - .05)
    new = [o for o in T.COLL["Interior"].objects if o not in before]
    # nobody keeps cushions in a straight line: (turn in degrees, shift in feet), left to right
    backs = [o for o in new if o.name.startswith("Cushion") and o.location.length]
    for o, (turn, dx) in zip(backs, ((1.6, .02), (-2.4, -.02), (1.1, 0)), strict=True):
        o.matrix_basis = o.matrix_basis @ Matrix.Rotation(math.radians(turn), 4, "Y")
        o.location.x += dx * FT
    for o, (turn, dx, dz) in zip([o for o in new if o.name.startswith("Pillow")],
                                 ((9, -.05, .05), (-16, .1, .09), (-12, -.1, .07)), strict=True):
        o.matrix_basis = o.matrix_basis @ Matrix.Rotation(math.radians(turn), 4, "Z")
        o.location += Vector((dx, 0, dz)) * FT
    asset("coffee_table_round_01", 6.9, 28.9, .07, 0, .85)
    asset("potted_plant_04", 6.9, 28.9, 1.45, 40)
    asset("potted_plant_01", 1.7, 32.7, .03, 0, 1.0)
    asset("modern_arm_chair_01", 12.8, 31.5, .03, -30)
    for i, u in enumerate((5.6, 8.4)):
        T.framed_art(N, u, 5.6, 1.9, 2.5, ("art1", "art2")[i])
    a, b = B.SIDE_WIN[1]
    tube("black_metal", [(x0 + .4, a - 1.1, 7.75), (x0 + .4, b + 1.1, 7.75)], .035, smooth=False)
    # one curtain is pulled a little further than the other, and both hang slightly askew
    for p, q, lean in ((a - 1.1, a + .2, -.16), (b + .25, b + 1.1, -.1)):
        for v in curtain("drape", "y", x0 + .4, p, q, z1=7.9).data.vertices:
            v.co.y += lean * FT * max(0, 1 - v.co.z / (7.9 * FT)) ** 1.5


def counter(w, u0, u1, depth, sink=None):
    """Granite kitchen platform on black dividers, with raised rounded ends."""
    z0, z1 = 2.62, 2.75
    e0, e1, u0, u1 = u0, u1, u0 + .05, u1 - .05       # the top stops inside the end panels
    if sink:
        a, b, c, d = sink
        for q in ((u0, a, 0, depth), (b, u1, 0, depth), (a, b, 0, c), (a, b, d, depth)):
            w.box("maroon", *q, z0, z1, bevel=.008)
        w.box("steel", a, b, c, d, 2.05, 2.08, bevel=0)
        for q in ((a, a + .04, c, d), (b - .04, b, c, d), (a, b, c, c + .04), (a, b, d - .04, d)):
            w.box("steel", *q, 2.05, 2.765, bevel=0)
    else:
        w.box("maroon", u0, u1, 0, depth, z0, z1, bevel=.008)
    w.box("maroon", u0, u1, .03, .08, z1, z1 + .33, bevel=.005)
    for u in (e0, e1 - .1):                       # end panels, one top corner rounded
        r, h = .35, 3.55
        prof = [(0, 0), (depth + .05, 0)] + [(depth + .05 - r + r * math.cos(t), h - r + r * math.sin(t))
                                             for t in (i * math.pi / 16 for i in range(9))] + [(0, h)]
        k = len(prof)
        v = [Vector(w.at(u + e, d, z)) * FT for e in (0, .1) for d, z in prof]
        f = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, i + k, (i + 1) % k + k, (i + 1) % k) for i in range(k)]
        ob = mesh_ob("End_Panel", v, f, P["maroon"])
        ob.data.validate()
    n = max(1, round((u1 - u0) / 2.4))
    for i in range(1, n):
        u = u0 + (u1 - u0) * i / n
        w.box("black_granite", u - .05, u + .05, 0, depth - .15, .03, z0, bevel=0)


def kitchen(_):
    x0, y0, y1 = O, B.Y2 + I, B.Y3 - I
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    W_ = Wall(x0, 0, (0, 1), (1, 0))
    a, b = B.SIDE_WIN[0]
    tiled(N, "kitchen_tile", x0, 10.9, 8.2)
    tiled(S, "kitchen_tile", x0, B.X1 + I, 8.2)
    tiled(W_, "kitchen_tile", y0, y1, 8.2, [(a, b, *B.FRENCH)])
    window_frame(W_, a, b, *B.FRENCH)
    W_.box("frost", a + .1, (a + b) / 2, -.3, -.28, B.FRENCH[0] + .1, B.FRENCH[1] - .1, bevel=0)
    rbox("zigzag", x0, y0, .02, 3.5, y1, .04, 0)
    rbox("black_granite", 3.5, y0, .02, 3.62, y1, .07, 0)
    counter(N, 3.7, 10.6, 2.0, sink=(4.2, 5.9, .4, 1.55))
    counter(S, 3.7, 7.7, 1.9)
    tube("chrome", [N.at(5.05, .03, 3.6), N.at(5.05, .3, 3.6), N.at(5.05, .35, 4.4), N.at(5.05, .75, 4.45), N.at(5.05, .85, 4.0)], .035)
    # sample things: gas stove, pot, jars
    h = 8.4
    N.box("steel", h - 1.15, h + 1.15, .4, 1.6, 2.80, 3.0, bevel=.02)
    for s in (-.58, .58):
        p = N.at(h + s, .95, 3.0)
        cyl("black_metal", p, .2, .06)
        cyl("brass", (p[0], p[1], 3.05), .12, .03)
        for k in range(4):
            q = k * math.pi / 2 + .78
            c, d = math.cos(q), math.sin(q)
            tube("black_metal", [(p[0] + .08 * c, p[1] + .08 * d, 3.14), (p[0] + .36 * c, p[1] + .36 * d, 3.14), (p[0] + .36 * c, p[1] + .36 * d, 3.0)], .018, smooth=False)
        cyl("black_metal", N.at(h + s, 1.66, 2.87), .07, .07)
    p = N.at(h + .58, .95, 3.16)
    asset("pot_enamel_01", *p, 20)
    for i in range(4):
        q = S.at(4.3 + i * .42, .4)
        cyl("steel", (q[0], q[1], 2.76), .17, .5)
        cyl("steel", (q[0], q[1], 3.26), .175, .06)
    # modular units under the platforms (the sink bay is lower, to clear the bowl)
    for w, u0, u1, d, n in ((N, 3.82, 10.48, 1.87, 4), (S, 3.82, 7.58, 1.77, 3)):
        if w is N:
            w.box("white_lam", u0, 6.1, .02, d, .3, 2.0, bevel=0)
            w.box("white_lam", 6.1, u1, .02, d, .3, 2.6, bevel=0)
        else:
            w.box("white_lam", u0, u1, .02, d, .3, 2.6, bevel=0)
        w.box("black_metal", u0, u1, .02, d - .15, .03, .3, bevel=0)
        w.doors("sage", u0, u1, n, d, .3, 1.98, handle="h")
        w.doors("sage", u0, u1, n, d, 1.98, 2.6, handle="h")
    # chimney over the stove, wall cabinets on both sides
    N.box("steel", h - 1.1, h + 1.1, .03, 1.45, 5.1, 5.28, bevel=.015)
    N.box("steel", h - .45, h + .45, .03, .85, 5.28, CEIL, bevel=.01)
    N.box("panel_light", h - .6, h + .6, .9, 1.0, 5.085, 5.1, bevel=0)
    for a, b, n in ((3.8, h - 1.15, 3), (h + 1.15, 10.6, 1)):
        N.box("white_lam", a, b, .03, 1.0, 4.95, 7.6, bevel=0)
        N.doors("oak", a, b, n, 1.0, 4.95, 7.6, hz=5.7)
    area_light(N.at(5.5, .6, 4.92), (3.0, .1), 6, color=COOL, name="Under_Cabinet")
    # open shelves, microwave and fridge on the other side
    for z in (4.9, 6.1):
        S.box("oak", 3.9, 7.5, .03, .8, z, z + .1, bevel=.01)
    for i in range(5):
        q = S.at(5.4 + i * .4, .42)
        lathe("ceramic", [(0, 0), (.12, 0), (.15, .3), (.14, .3), (.11, .03), (0, .03)], (q[0], q[1], 5.0), seg=24)
    q = S.at(4.6, .42)
    asset("jug_01", q[0], q[1], 5.0, 30)
    q = S.at(4.5, .42)
    asset("ceramic_vase_01", q[0], q[1], 6.2, 0, .7)
    q = S.at(6.6, .42)
    asset("potted_plant_04", q[0], q[1], 6.2)
    S.box("black_metal", 5.85, 7.45, .15, 1.25, 2.78, 3.72, bevel=.02)
    S.box("screen", 6.3, 7.38, 1.25, 1.265, 2.86, 3.64, bevel=0)
    S.box("steel", 6.2, 6.24, 1.27, 1.33, 2.88, 3.62, bevel=.01)
    F = Wall(8.0, y0, (1, 0), (0, 1))
    F.box("black_metal", .02, 2.18, .1, 2.0, .05, 5.6, bevel=.02)
    F.box("steel", 0, 2.2, 2.0, 2.15, .15, 3.7, bevel=.03)
    F.box("steel", 0, 2.2, 2.0, 2.15, 3.73, 5.62, bevel=.03)
    for z0, z1 in ((2.3, 3.5), (3.9, 4.8)):
        F.box("chrome", .14, .20, 2.2, 2.25, z0, z1, bevel=.02)
        for z in (z0 + .05, z1 - .09):
            F.box("chrome", .15, .19, 2.14, 2.22, z, z + .04, bevel=0)
    panel_light(5.5, 19.8, CEIL, 34, night_only=True)
    panel_light(11.6, 19.8, CEIL, 26, night_only=True)


def passage(_):
    y = B.XT - I
    w = Wall(y, 0, (0, 1), (-1, 0))
    basin(w, 12.7)
    skirt(w, B.YB + I, B.YT)
    panel_light(12.2, 13.2, CEIL, 22)
    T_ = Wall(B.XT2 - I, 0, (0, 1), (-1, 0))
    flush_door(T_, 15.3, 17.8, "teak", "maroon")
    switches(T_, 19.0)
    skirt(T_, 18.0, 23.4)
    flush_door(Wall(B.X1 + I, 0, (0, 1), (1, 0)), 12.2, 15, "door_dark", "white_metal", True)
    flush_door(Wall(0, B.YB + I, (1, 0), (0, 1)), 10.95, 13.65, "door_dark", "white_metal", True)


def bedroom_1(duvet):
    x0, x1, y0, y1 = O, B.X1 - I, B.Y1 + O, B.Y2 - I
    W_, N = Wall(x0, 0, (0, 1), (1, 0)), Wall(0, y1, (1, 0), (0, -1))
    S, E = Wall(0, y0, (1, 0), (0, 1)), Wall(x1, 0, (0, 1), (-1, 0))
    window_frame(W_, 8.5, 12.3, B.SILL, B.HEAD)
    bed(x0 + .03, 9.6, -90, duvet, "teal")
    for y in (6.35, 12.85):
        asset("side_table_01", x0 + .8, y, .03, 90, .85)
    by_night(table_lamp, x0 + .75, 6.35, 1.56)
    T.wardrobe(N, 3.6, 8.6, 1.8, 4)
    rbox("rug", 3.6, 5.9, .03, 9.0, 12.9, .07, .01)
    for a, b in ((7.5, 8.3), (12.5, 13.3)):
        curtain("drape_teal", "y", x0 + .24, a, b, 2.6, 7.7, .08)
    tube("black_metal", [(x0 + .24, 7.4, 7.55), (x0 + .24, 13.4, 7.55)], .03, smooth=False)
    asset("ceiling_fan", 5.6, 9.4, CEIL, coll="Ceiling")
    flush_door(E, 12.2, 15, "door_dark", "white_metal", True)
    by_night(tube_light, E, 8.0, 7.8, 60)
    a, b = B.BAL_DOOR[1:]
    for p, q in ((x0, a - .15), (b + .15, x1)):
        skirt(S, p, q)
    skirt(E, y0, 12.0)
    skirt(W_, y0, y1)
    # white steel double door with grill, open towards the balcony
    for q in ((a - .1, a + .05, 0, 7.1), (b - .05, b + .1, 0, 7.1), (a, b, B.DOOR_H - .05, B.DOOR_H + .099)):
        S.box("white_metal", q[0], q[1], -.8, .04, q[2], q[3], bevel=.01)
    yb, h = y0 - .72, (b - a) / 2 - .05
    for hinge, ang in ((a + .1, -100), (b - .1, -80)):
        e = link(bpy.data.objects.new("Door_Leaf", None))
        e.location, e.rotation_euler.z = Vector((hinge, yb, 0)) * FT, math.radians(ang)
        for q in ((0, .15, .08, 6.85), (h - .2, h - .05, .08, 6.85), (0, h - .05, .08, .3), (0, h - .05, 3.0, 3.35), (0, h - .05, 6.65, 6.85)):
            rbox("white_metal", q[0], -.05, q[2], q[1], .05, q[3], .008, parent=e)
        rbox("glass", .15, -.01, .3, h - .2, .01, 6.65, 0, parent=e)
        for k in range(14):
            z = .55 + k * .44
            if not 2.85 < z < 3.5:
                rbox("white_metal", .1, .03, z, h - .12, .055, z + .035, 0, parent=e)
    asset("potted_plant_02", 1.3, 1.2, .03)
    asset("potted_plant_02", 8.9, 1.1, .03, 120, .9)


def bedroom_2(duvet):
    x0, x1, y0, y1 = B.X1 + I, B.CX - I, O, B.YB - I
    E, W_ = Wall(x1, 0, (0, 1), (-1, 0)), Wall(x0, 0, (0, 1), (1, 0))
    S, N = Wall(0, y0, (1, 0), (0, 1)), Wall(0, y1, (1, 0), (0, -1))
    rbox("wood_tile", x0, y0, .03, x1, y1, .045, 0)
    a, b = B.WIN_A, B.WIN_B
    window_frame(S, a, b, B.SILL, B.HEAD)
    bed(x1 - .03, 5.35, 90, duvet, "mustard")
    for y in (2.0, 8.7):
        asset("side_table_01", x1 - .8, y, .045, -90, .85)
        by_night(table_lamp, x1 - .75, y, 1.58)
    T.framed_art(E, 5.35, 5.5, 2.6, 1.9, "art2")
    T.wardrobe(W_, .7, 7.2, 1.75, 4)
    rbox("rug", 13.2, 1.9, .045, 18.6, 8.9, .08, .01)
    tube("black_metal", [(a - 1.1, y0 + .35, 7.75), (b + 1.1, y0 + .35, 7.75)], .035, smooth=False)
    curtain("drape", "x", y0 + .35, a - 1.1, a - .15, z1=7.9)
    curtain("drape", "x", y0 + .35, b + .15, b + 1.1, z1=7.9)
    asset("ceiling_fan", 16.0, 5.3, CEIL, coll="Ceiling")
    by_night(tube_light, E, 5.3, 8.4, 60)
    for w, p, q in ((S, x0, x1), (N, 17.0, x1), (N, 13.85, 14.1), (E, y0, y1)):
        skirt(w, p, q, "wood_tile")
    flush_door(N, 10.95, 13.65, "door_dark", "white_metal", True)
    flush_door(N, 14.3, 16.8, "teak", "maroon")


def oval(mat, c, sections, power=2.0, seg=48):
    """Smooth bowl from (half x, half y, z) rings; the first ring is the outer rim."""
    v = []
    for a, b, z in sections:
        for i in range(seg):
            t = 2 * math.pi * i / seg
            e = 2 / power
            v.append(Vector((c[0] + a * math.copysign(abs(math.cos(t)) ** e, math.cos(t)),
                             c[1] + b * math.copysign(abs(math.sin(t)) ** e, math.sin(t)), z)) * FT)
    k = len(sections)
    f = [(j * seg + i, (j + 1) * seg + i, (j + 1) * seg + (i + 1) % seg, j * seg + (i + 1) % seg) for j in range(k - 1) for i in range(seg)]
    f.append(tuple((k - 1) * seg + i for i in range(seg)))
    return mesh_ob("Pan", v, f, P[mat], smooth=True)


def indian_pan(x0, x1, y1, p0, cy):
    """Raised black platform from y = p0 to the wall y1, with an Indian pan in it."""
    h, cx, a, b = .55, (x0 + x1) / 2, .95, .68
    for q in ((x0, p0, x1, cy - b), (x0, cy + b, x1, y1), (x0, cy - b, cx - a, cy + b), (cx + a, cy - b, x1, cy + b)):
        rbox("black_granite", q[0], q[1], .03, q[2], q[3], h, 0)
    oval("ceramic", (cx, cy), ((a + .02, b + .02, h + .03), (a - .02, b - .02, h + .05), (a - .14, b - .32, h + .04), (a - .2, b - .4, h - .1), (a - .3, b - .46, h - .42)), power=5)
    for s in (-1, 1):
        for k in range(7):
            rbox("ceramic", cx - .35 + k * .1, cy + s * .52 - .1, h + .04, cx - .30 + k * .1, cy + s * .52 + .1, h + .075, .006)


def common_toilet(_):
    """Toilet 4' x 8' off the passage: white marble tiles and an Indian pan."""
    x0, x1, y0, y1 = B.XT2 + I, B.XL - I, B.YT + I, 23.31 - I
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    S, N = Wall(0, y0, (1, 0), (0, 1)), Wall(0, y1, (1, 0), (0, -1))
    tiled(W_, "white_tile", y0, y1, CEIL, [(15.3, 17.8, 0, B.DOOR_H)])
    tiled(E, "white_tile", y0, y1, CEIL, [(19, 21, *B.VENT)])
    tiled(S, "white_tile", x0, x1, CEIL)
    tiled(N, "white_tile", x0, x1, CEIL)
    louvres(E, 19, 21)
    flush_door(W_, 15.3, 17.8, "teak", "maroon")
    shower(E, 17.9)
    cx = (x0 + x1) / 2
    indian_pan(x0, x1, y1, 20.85, 22.05)
    cistern(N, cx)
    tube("chrome", [E.at(22.3, .03, 1.9), E.at(22.3, .3, 1.9), E.at(22.3, .36, 1.78)], .04)
    lathe("plastic", [(0, .04), (.38, 0), (.5, .95), (.53, .95), (.53, 1.0), (.48, 1.0), (.36, .05), (0, .05)], (x1 - .7, 20.1, .03))   # bucket
    panel_light(cx, 18.6, CEIL, 34)


def attached_toilet(_):
    """Toilet 7'8" x 4' of bedroom 2: grey tiles, wall-hung WC."""
    x0, x1, y0, y1 = B.XT + I, B.CX - I, B.YB + I, B.YT - I
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    tiled(N, "grey_tile", x0, x1, CEIL, [(19.8, 21.2, *B.VENT)])
    tiled(S, "grey_tile", x0, x1, CEIL, [(14.3, 16.8, 0, B.DOOR_H)])
    tiled(W_, "grey_tile", y0, y1, CEIL)
    tiled(E, "grey_tile", y0, y1, CEIL)
    louvres(N, 19.8, 21.2)
    shower(N, 18.0)
    basin(W_, 13.6)
    flush_door(S, 14.3, 16.8, "teak", "maroon")
    # tiled ledge with the WC on it
    c = (y0 + y1) / 2
    E.box("grey_tile", y0, y1 - .9, 0, .55, .03, 1.75, bevel=0)
    before = set(T.COLL["Interior"].objects)
    T.wc(Wall(0, 0, (1, 0), (0, -1)), 0, 0, plate=False)
    e = link(bpy.data.objects.new("WC", None))
    for o in set(T.COLL["Interior"].objects) - before - {e}:
        o.parent = e
    e.location, e.rotation_euler.z = Vector((x1 - .55, c - .35, .03)) * FT, math.radians(-90)
    cistern(E, c - .35)
    panel_light(17.2, c, CEIL, 34)


def outside(_):
    rbox("greens", -3000, -3000, -32, 3000, 3000, -31, 0, coll="Outside")


def link_outside(_):
    c = bpy.data.collections.new("Outside")
    bpy.context.scene.collection.children.link(c)
    T.COLL["Outside"] = c


_plain_sky = T.sky


def daylight(sc, _, azimuth=None):
    """Sky plus a separate warm sun that comes in through the hall window (values: realistic-scene-notes/light.md)."""
    azimuth, height = azimuth or (-20 if T.FLAT == "101" else -160), 30
    _plain_sky(sc, azimuth)
    nt = sc.world.node_tree
    n, ln = nt.nodes, nt.links.new
    im = next(q for q in n if q.type == "TEX_ENVIRONMENT")
    # the sun in the picture is taken out, the lamp below replaces it
    low, path, seen, power = (n.new("ShaderNode" + k) for k in ("VectorMath", "LightPath", "Math", "MapRange"))
    low.operation, low.inputs[1].default_value, seen.operation = "MINIMUM", (5, 5, 5), "MAXIMUM"
    ln(im.outputs[0], low.inputs[0])
    ln(low.outputs[0], n["Background"].inputs[0])
    # the sky lights the room more strongly than it looks through the window
    ln(path.outputs["Is Camera Ray"], seen.inputs[0])
    ln(path.outputs["Is Glossy Ray"], seen.inputs[1])
    ln(seen.outputs[0], power.inputs["Value"])
    power.inputs["To Min"].default_value, power.inputs["To Max"].default_value = SKY_LIGHT, SKY_SEEN
    ln(power.outputs[0], n["Background"].inputs[1])
    li = bpy.data.lights.new("Sun", "SUN")
    li.energy, li.color, li.angle = SUN, (1, .905, .78), math.radians(.6)
    ob = link(bpy.data.objects.new("Sun", li), coll="Lights")
    a, h = math.radians(azimuth), math.radians(height)
    ob.rotation_euler = Vector((math.cos(h) * math.cos(a), math.cos(h) * math.sin(a), math.sin(h))).to_track_quat("Z", "Y").to_euler()


T.ROOMS = [link_outside, outside, hall, kitchen, passage, bedroom_1, bedroom_2, common_toilet, attached_toilet]
T.CAMS = {
    "hall": ((18.1, 27.6, 4.9), (4.0, 29.4, 4.4), 18, 1.3),
    "hall_door": ((1.1, 25.9, 5.0), (15.5, 30.6, 4.3), 18, 1.3),
    "kitchen": ((13.8, 20.5, 5.2), (2.6, 19.5, 3.7), 19, 1.5),
    "kitchen_2": ((.9, 21.5, 5.2), (9.6, 17.9, 3.5), 17, 1.5),
    "passage": ((12.0, 20.6, 5.0), (12.6, 11.0, 3.9), 20, .9),
    "bedroom_1": ((9.9, 12.6, 5.1), (2.6, 6.2, 3.5), 16, .35),
    "bedroom_2": ((12.9, 9.9, 5.1), (19.6, 3.2, 3.4), 17, .45),
    "common_toilet": ((16.0, 15.35, 5.4), (17.0, 21.7, 2.7), 17, -.1),
    "attached_toilet": ((14.5, 12.6, 5.5), (20.9, 12.9, 2.9), 17, .1),
    "flat_102_top": ((10.7, 8, 74), (10.7, 16.9, 0), 55, .1),
}
T.PORTRAIT = {"flat_102_top", "passage", "common_toilet"}
_dir = os.path.join(HERE, "images", T.FLAT + "_actual")
os.makedirs(_dir, exist_ok=True)
T.OUT = {n: os.path.join(_dir, n.replace("flat_102_", "") + ".png") for n in T.CAMS}

if __name__ == "__main__":
    T.sky = daylight
    T.main()
