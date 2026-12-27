"""Flat 103 (865 sq ft, 2 BHK) with the finishes of the real flat 101, plus sample furniture.

Run:  blender --python flat_103_actual.py
      blender -b --python flat_103_actual.py -- --render all     (or: --render hall,kitchen)
Saves flat_103_actual.blend and images/103_actual/*.png.
The kitchen platform follows the owner's description: L shape, under the window and along the toilet of the
hall side bedroom; the wall towards the staircase side toilet is plain. Finishes are ASSUMED to be as in 101.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import flat_101_actual as A  # noqa: E402
from flat_101_actual import (B, CEIL, COOL, FT, I, O, P, T, Wall, area_light, asset, basin, bed, curtain, cyl,  # noqa: E402
                             flush_door, lathe, mesh_ob, panel_light, rbox, shower, skirt, sofa, switches,
                             table_lamp, tiled, tube, tube_light, window_frame)

B.VENT = B.BACK_VENT                             # the louvres sit in the openings of the back wall
T.FLAT, T.BLEND = "102", "flat_103_actual.blend"     # "102" = not mirrored, afternoon sun from the west
XW, XE_ = B.XA + O, B.XF - O                     # inner faces of the two outer side walls
YN = B.Y6 - O                                    # inner face of the back wall
YH = B.Y5 - I                                    # north side of the hall


def shell():
    B.door_leaf = lambda *a, **k: None
    b = B.Builder("Flat", T.COLL["Shell"])
    B.flat_103(b)
    B.wall(b, "x", B.Y4, 0, B.XL, B.INN, ext=(O, I))
    parts = [(-O, B.Y4 - I, B.XL + I, B.Y5 - I), (B.XL + I, B.YS - I, B.XF + O, B.Y5 - I), (B.XA - O, B.Y5 - I, B.XF + O, B.Y6 + O)]
    for q in parts:
        b.box("wall", q[0], q[1], -B.SLAB, q[2], q[3], 0)
        b.box("floor", q[0], q[1], 0, q[2], q[3], .02)
        rbox("ceiling", q[0], q[1], CEIL, q[2], q[3], CEIL + .5, 0, coll="Ceiling")
    b.finish()
    rbox("wall", -60, -60, -2.2, 100, 110, -2, 0, coll="Top_Backdrop")
    north = [(((s + e) / 2, B.Y6 + .45, (z0 + z1) / 2), (e - s, z1 - z0), (0, -1, 0)) for k, s, e in B.BACK_WINS
             for z0, z1 in (((B.SILL, B.HEAD) if k == "win" else B.BACK_VENT),)]
    for loc, size, d in north + [((B.XA - .45, 49.25, 5), (4.5, 4), (1, 0, 0)), ((B.XF + .45, 48.75, 5), (4.5, 4), (-1, 0, 0)),
                                 ((-.45, 39.5, 5.5), (10, 7.5), (1, 0, 0))]:
        area_light(loc, size, 1, direction=d, portal=True, name="Portal")


def hall(_):
    x0, x1, y0, y1 = B.XBAL + O, B.XL - I, B.Y4 + I, YH
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    # brown dropped border, middle frame and lights as in flat 101
    w, z0 = 1.35, CEIL - .5
    for a in ((x0, y0, x1, y0 + w), (x0, y1 - w, x1, y1), (x0, y0 + w, x0 + w, y1 - w), (x1 - w, y0 + w, x1, y1 - w)):
        rbox("ceil_brown", a[0], a[1], z0, a[2], a[3], CEIL, 0, coll="Ceiling")
    for x in (x0 + 2.6, (x0 + x1) / 2, x1 - 2.6):
        for y in (y0 + w / 2, y1 - w / 2):
            panel_light(x, y, z0)
    cx, cy, a, b = (x0 + x1) / 2, (y0 + y1) / 2, 1.75, .75
    z = CEIL - .28
    for q in ((-a, -a, a, -b), (-a, b, a, a), (-a, -b, -b, b), (b, -b, a, b)):
        rbox("ceil_brown", cx + q[0], cy + q[1], z, cx + q[2], cy + q[3], CEIL, .01, coll="Ceiling")
    for s in (-1, 1):
        for k in (-.33, .33):
            rbox("ceiling", cx + s * .85, cy + k - .08, z - .12, cx + s * 2.3, cy + k + .08, z, .01, coll="Ceiling")
    asset("ceiling_fan", cx, cy, CEIL, coll="Ceiling")
    rbox("wall", B.XB, B.Y5 - I, A.BEAM, B.XL + I, B.Y5 + I, CEIL, 0, coll="Ceiling")     # beam towards the passage
    rbox("wall", B.XL - I, B.YS + I, A.BEAM, B.XL + I, B.Y5 - I, CEIL, 0, coll="Ceiling")          # and on to the end of the side wall
    A.main_door(E, 38, 41.4)
    switches(E, 37.2)
    for wl, p, q in ((N, x0, B.XB), (S, x0, x1), (W_, y0, 36.3), (W_, 42.3, y1), (E, y0, 37.8), (E, 41.6, B.YS)):
        skirt(wl, p, q)
    # sample furniture
    c = 9.4
    S.box("black_metal", c - 2.38, c + 2.38, .05, .17, 2.95, 5.62, bevel=.02)
    S.box("screen", c - 2.34, c + 2.34, .165, .175, 3.0, 5.58, bevel=0)
    asset("modern_wooden_cabinet", c, y0 + 1.0, .03, 180)
    asset("ceramic_vase_01", c - 3.2, y0 + .95, 2.26, 0, .85)
    asset("potted_plant_04", c + 3.1, y0 + .95, 2.26)
    rbox("rug_dark", 5.4, 36.9, .03, 13.6, 42.5, .055, .01)
    rbox("rug", 5.7, 37.2, .03, 13.3, 42.2, .07, .01)
    sofa(5.6, 13.2, y1 - .05)
    asset("coffee_table_round_01", c, 39.3, .07, 0, .85)
    asset("potted_plant_04", c, 39.3, 1.45, 40)
    asset("modern_arm_chair_01", 16.4, 36.6, .03, -135)
    for i, u in enumerate((8.0, 10.8)):
        T.framed_art(N, u, 5.6, 1.9, 2.5, ("art1", "art2")[i])
    # balcony
    asset("outdoor_table_chair_set_01", 1.8, 40.6, .03, 0, .85)
    asset("potted_plant_02", 1.6, 43.4, .03, 0, .9)


def end_panel(w, u, depth):
    """Granite end of a platform, one top corner rounded."""
    r, h = .35, 3.05
    prof = [(0, 0), (depth + .05, 0)] + [(depth + .05 - r + r * math.cos(t), h - r + r * math.sin(t))
                                         for t in (i * math.pi / 16 for i in range(9))] + [(0, h)]
    k = len(prof)
    v = [Vector(w.at(u + e, d, z)) * FT for e in (0, .1) for d, z in prof]
    f = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, i + k, (i + 1) % k + k, (i + 1) % k) for i in range(k)]
    mesh_ob("End_Panel", v, f, P["maroon"]).data.validate()


def kitchen(_):
    x0, x1, y1, d = B.XC + I, B.XD - I, YN, 2.0
    N, W_ = Wall(0, y1, (1, 0), (0, -1)), Wall(x0, 0, (0, 1), (1, 0))
    E = Wall(x1, 0, (0, 1), (-1, 0))
    a, b = B.BACK_WINS[2][1:]
    s0, s1 = B.YT1 - I, 48.25                    # south end of the wall, south end of the platform
    tiled(N, "kitchen_tile", x0, x1, 8.2, [(a, b, B.SILL, B.HEAD)])
    tiled(W_, "kitchen_tile", s0, y1, 8.2)
    window_frame(N, a, b, B.SILL, B.HEAD, .2)
    skirt(E, B.YT2 - I, y1 - d)                      # this side wall stays plain
    # L-shaped granite platform; the sink is under the window, the stove on the short arm
    z0, z1, c = 2.62, 2.75, y1 - d
    su0, su1, sd0, sd1 = 21.8, 23.5, .45, 1.6
    for q in ((x0, su0, 0, d), (su1, x1, 0, d), (su0, su1, 0, sd0), (su0, su1, sd1, d)):
        N.box("maroon", *q, z0, z1, bevel=.008)
    W_.box("maroon", s1 + .05, c, 0, d, z0, z1, bevel=.008)
    N.box("steel", su0, su1, sd0, sd1, 2.05, 2.08, bevel=0)
    for q in ((su0, su0 + .04, sd0, sd1), (su1 - .04, su1, sd0, sd1), (su0, su1, sd0, sd0 + .04), (su0, su1, sd1 - .04, sd1)):
        N.box("steel", *q, 2.05, 2.765, bevel=0)
    su = (su0 + su1) / 2
    tube("chrome", [N.at(su, .25, 2.75), N.at(su, .25, 3.7), N.at(su, .5, 4.0), N.at(su, .85, 3.85), N.at(su, .9, 3.5)], .035)
    end_panel(W_, s1, d)
    # units below
    for w, u0, u1, n in ((N, x0 + d + .08, x1 - .05, 4), (W_, s1 + .12, c - .05, 2)):
        for p, q, top in (((u0, su0 - .1, 2.6), (su0 - .1, su1 + .1, 2.0), (su1 + .1, u1, 2.6)) if w is N else ((u0, u1, 2.6),)):
            w.box("white_lam", p, q, .02, d - .13, .3, top, bevel=0)
        w.box("black_metal", u0, u1, .02, d - .28, .03, .3, bevel=0)
        w.doors("sage", u0, u1, n, d - .13, .3, 1.98, handle="h")
        w.doors("sage", u0, u1, n, d - .13, 1.98, 2.6, handle="h")
    # stove and chimney
    h = 50.1
    W_.box("steel", h - 1.15, h + 1.15, .4, 1.6, 2.80, 3.0, bevel=.02)
    for s in (-.58, .58):
        p = W_.at(h + s, .95, 3.0)
        cyl("black_metal", p, .2, .06)
        cyl("brass", (p[0], p[1], 3.05), .12, .03)
        for k in range(4):
            q = k * math.pi / 2 + .78
            e, g = math.cos(q), math.sin(q)
            tube("black_metal", [(p[0] + .08 * e, p[1] + .08 * g, 3.14), (p[0] + .36 * e, p[1] + .36 * g, 3.14), (p[0] + .36 * e, p[1] + .36 * g, 3.0)], .018, smooth=False)
        cyl("black_metal", W_.at(h + s, 1.66, 2.87), .07, .07)
    asset("pot_enamel_01", *W_.at(h + .58, .95, 3.16), 110)
    W_.box("steel", h - 1.1, h + 1.1, .03, 1.45, 5.1, 5.28, bevel=.015)
    W_.box("steel", h - .45, h + .45, .03, .85, 5.28, CEIL, bevel=.01)
    W_.box("panel_light", h - .6, h + .6, .9, 1.0, 5.085, 5.1, bevel=0)
    # wall cabinets: beside the chimney and right of the window
    for w, u0, u1, n in ((W_, h + 1.15, y1 - .03, 2), (N, b + .3, x1 - .03, 1)):
        w.box("white_lam", u0, u1, .03, 1.0, 4.95, 7.6, bevel=0)
        w.doors("oak", u0, u1, n, 1.0, 4.95, 7.6, hz=5.7)
    area_light(W_.at(52.5, .6, 4.92), (.1, 2.2), 4, color=COOL, name="Under_Cabinet")
    # things on the platform
    for i in range(4):
        q = N.at(24.7 + i * .42, .4)
        cyl("steel", (q[0], q[1], 2.76), .17, .5)
        cyl("steel", (q[0], q[1], 3.26), .175, .06)
    q = N.at(19.0, .8)
    asset("jug_01", q[0], q[1], 2.76, 30)
    q = N.at(20.9, .4)
    asset("potted_plant_04", q[0], q[1], 2.76)
    # fridge on the wall just outside the kitchen
    F = Wall(15.3, B.YT1 - I, (1, 0), (0, -1))
    F.box("black_metal", .02, 2.18, .1, 2.0, .05, 5.6, bevel=.02)
    F.box("steel", 0, 2.2, 2.0, 2.15, .15, 3.7, bevel=.03)
    F.box("steel", 0, 2.2, 2.0, 2.15, 3.73, 5.62, bevel=.03)
    for q0, q1 in ((2.3, 3.5), (3.9, 4.8)):
        F.box("chrome", .14, .20, 2.2, 2.25, q0, q1, bevel=.02)
        for q in (q0 + .05, q1 - .09):
            F.box("chrome", .15, .19, 2.14, 2.22, q, q + .04, bevel=0)
    panel_light(22.7, 49.6, CEIL, 40)


def passage(_):
    S = Wall(0, B.YS + I, (1, 0), (0, 1))
    N1, N2 = Wall(0, B.YT1 - I, (1, 0), (0, -1)), Wall(0, B.YT2 - I, (1, 0), (0, -1))
    skirt(S, B.XL - I, B.XE - I)
    skirt(N1, B.XB + I, B.XC + I)
    skirt(N2, B.XD - I, 27.8)
    T.framed_art(S, 22.7, 5.5, 2.6, 1.9, "art2")
    flush_door(N2, 28, 30.5, "teak", "maroon")
    flush_door(Wall(B.XB + I, 0, (0, 1), (1, 0)), 45, 47.8, "door_dark", "white_metal", True)
    flush_door(Wall(B.XE - I, 0, (0, 1), (-1, 0)), 43, 45.9, "door_dark", "white_metal", True)
    for x in (16.2, 22.7, 29.2):
        panel_light(x, 45.0, CEIL, 24)


def bedroom_1(duvet):
    """Hall side bedroom, 11' x 9'."""
    x0, x1, y0, y1 = XW, B.XB - I, B.Y5 + I, YN
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    window_frame(W_, 47, 51.5, B.SILL, B.HEAD)
    window_frame(N, 7.4, 10.8, B.SILL, B.HEAD)
    bed(x0 + .03, 51.0, -90, duvet, "teal")
    asset("side_table_01", x0 + .8, 47.45, .03, 90, .8)
    table_lamp(x0 + .75, 47.45, 1.47)
    T.wardrobe(S, 4.6, 10.6, 1.7, 4)
    for a, b in ((46.1, 46.8), (51.7, 52.5)):
        curtain("drape_teal", "y", x0 + .24, a, b, 2.6, 7.7, .08)
    tube("black_metal", [(x0 + .24, 46.0, 7.55), (x0 + .24, 52.6, 7.55)], .03, smooth=False)
    for a, b in ((6.5, 7.2), (11.0, 11.8)):
        curtain("drape_teal", "x", y1 - .24, a, b, 2.6, 7.7, .08)
    tube("black_metal", [(6.4, y1 - .24, 7.55), (11.9, y1 - .24, 7.55)], .03, smooth=False)
    asset("ceiling_fan", 7.6, 50.0, CEIL, coll="Ceiling")
    tube_light(E, 49.4, 8.2, 60)
    flush_door(E, 45, 47.8, "door_dark", "white_metal", True)
    flush_door(E, 48.4, 50.9, "teak", "maroon")
    for w, p, q in ((W_, y0, y1), (N, x0, x1), (E, 51.2, y1), (S, x0, 4.5), (S, 10.7, x1)):
        skirt(w, p, q)


def bedroom_2(duvet):
    """Staircase side bedroom, 10' x 11'."""
    x0, x1, y0, y1 = B.XE + I, XE_, B.YS + I, YN
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    rbox("wood_tile", x0, y0, .03, x1, y1, .045, 0)
    window_frame(E, 46.5, 51, B.SILL, B.HEAD)
    window_frame(N, 33.9, 37.3, B.SILL, B.HEAD)
    bed(x1 - .03, 48.75, 90, duvet, "mustard")
    for y in (45.3, 52.2):
        asset("side_table_01", x1 - .8, y, .045, -90, .85)
        table_lamp(x1 - .75, y, 1.58)
    T.wardrobe(W_, 47.2, 53.4, 1.75, 4)
    rbox("rug", 34.2, 45.6, .045, 39.6, 52.0, .08, .01)
    for a, b in ((45.5, 46.3), (51.2, 52.0)):
        curtain("drape", "y", x1 - .24, a, b, 2.6, 7.7, .08)
    tube("black_metal", [(x1 - .24, 45.4, 7.55), (x1 - .24, 52.1, 7.55)], .03, smooth=False)
    for a, b in ((33.8, 34.1), (37.4, 38.4)):
        curtain("drape", "x", y1 - .3, a - .1, b, z1=7.9, depth=.1)
    tube("black_metal", [(33.7, y1 - .3, 7.75), (38.5, y1 - .3, 7.75)], .03, smooth=False)
    asset("ceiling_fan", 36.6, 48.4, CEIL, coll="Ceiling")
    tube_light(S, 36.8, 8.2, 60)
    flush_door(W_, 43, 45.9, "door_dark", "white_metal", True)
    T.framed_art(S, 37.5, 5.4, 2.6, 1.9, "art2")
    for w, p, q in ((S, x0, x1), (E, y0, y1), (N, x0, x1)):
        skirt(w, p, q, "wood_tile")


def attached_toilet(_):
    """4' x 5'8", from the hall side bedroom: grey tiles, wall-hung WC."""
    x0, x1, y0, y1 = B.XB + I, B.XC - I, B.YT1 + I, YN
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    tiled(N, "grey_tile", x0, x1, CEIL, [(14.8, 16.8, *B.VENT)])
    tiled(S, "grey_tile", x0, x1, CEIL)
    tiled(W_, "grey_tile", y0, y1, CEIL, [(48.4, 50.9, 0, B.DOOR_H)])
    tiled(E, "grey_tile", y0, y1, CEIL)
    A.louvres(N, 14.8, 16.8)
    flush_door(W_, 48.4, 50.9, "teak", "maroon")
    c = 15.75
    N.box("grey_tile", x0, x1, 0, .4, .03, 1.75, bevel=0)
    T.wc(N, c, y1 - .4, plate=False)
    A.cistern(N, c)
    shower(E, 51.4)
    basin(S, 16.7)
    panel_light(c, 50.8, CEIL, 34)


def common_toilet(_):
    """4' x 7'2" off the passage: white marble tiles and an Indian pan, as in flat 101."""
    x0, x1, y0, y1 = B.XD + I, B.XE - I, B.YT2 + I, YN
    N, S = Wall(0, y1, (1, 0), (0, -1)), Wall(0, y0, (1, 0), (0, 1))
    W_, E = Wall(x0, 0, (0, 1), (1, 0)), Wall(x1, 0, (0, 1), (-1, 0))
    tiled(N, "white_tile", x0, x1, CEIL, [(28.5, 30.5, *B.VENT)])
    tiled(S, "white_tile", x0, x1, CEIL, [(28, 30.5, 0, B.DOOR_H)])
    tiled(W_, "white_tile", y0, y1, CEIL)
    tiled(E, "white_tile", y0, y1, CEIL)
    A.louvres(N, 28.5, 30.5)
    flush_door(S, 28, 30.5, "teak", "maroon")
    c = (x0 + x1) / 2
    A.indian_pan(x0, x1, y1, y1 - 2.3, y1 - 1.15)
    A.cistern(N, c)
    tube("chrome", [E.at(y1 - .9, .03, 1.9), E.at(y1 - .9, .3, 1.9), E.at(y1 - .9, .36, 1.78)], .04)
    shower(E, 49.4)
    basin(W_, 48.6)
    lathe("plastic", [(0, .04), (.38, 0), (.5, .95), (.53, .95), (.53, 1.0), (.48, 1.0), (.36, .05), (0, .05)], (x1 - .7, 50.8, .03))
    panel_light(c, 49.4, CEIL, 34)


T.shell = shell
def name_scene(_):
    bpy.context.scene.name = "Flat_103"          # web_export.py reads the flat number from it


T.ROOMS = [name_scene, A.link_outside, A.outside, hall, kitchen, passage, bedroom_1, bedroom_2, attached_toilet, common_toilet]
T.CAMS = {
    "hall": ((17.9, 35.6, 4.9), (5.0, 41.2, 4.1), 18, .15),
    "hall_door": ((4.8, 43.4, 5.0), (15.6, 36.4, 4.2), 18, .15),
    "kitchen": ((26.3, 44.0, 5.3), (20.6, 52.4, 3.5), 19, .3),
    "kitchen_2": ((18.7, 45.6, 5.3), (25.2, 53.0, 3.6), 18, .3),
    "bedroom_1": ((13.0, 47.5, 5.1), (4.6, 50.9, 3.2), 16, .35),
    "bedroom_2": ((34.3, 43.3, 5.1), (38.6, 50.4, 3.2), 15, .45),
    "attached_toilet": ((14.1, 48.6, 5.6), (16.2, 53.2, 2.7), 15, .1),
    "common_toilet": ((29.3, 47.0, 5.5), (29.5, 53.0, 2.5), 17, -.1),
    "flat_103_top": ((21.1, 35.5, 78), (21.1, 44.4, 0), 56, .1),
}
T.PORTRAIT = {"attached_toilet", "common_toilet"}
_dir = os.path.join(HERE, "images", "103_actual")
os.makedirs(_dir, exist_ok=True)
T.OUT = {n: os.path.join(_dir, n.replace("flat_103_", "") + ".png") for n in T.CAMS}

if __name__ == "__main__":
    T.main()
