"""Common lobby of a typical floor: lift, staircase and the main doors of flats 101, 102 and 103.

Run:  blender -b --python lobby.py -- --render all     (or: --render hall,stairs)
Saves lobby.blend and images/lobby/*.png. Sizes come from building.py; finishes are ASSUMED (same granite and doors as flat 101).
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import flat_101_actual as A  # noqa: E402
from flat_101_actual import B, CEIL, FT, I, P, T, Wall, area_light, mesh_ob, panel_light, rbox, skirt, switches, tube, tube_light  # noqa: E402

T.FLAT, T.BLEND = "102", "lobby.blend"           # "102" = not mirrored
XL, XR, X0, X1 = B.XL + I, B.XR - I, B.XST, B.XSE - I
YS, YN, YL = B.Y4 + I, B.YS - I, B.YLIFT + I     # stair south, stair north, lift wall
MID, N, LAND = (B.Y4 + B.YS) / 2, 9, 34.0        # as in building.stairs()
RUN, RISE, FH = (LAND - X0) / (N - 1), B.FLOOR_H / (2 * N), B.FLOOR_H


class Shift:
    """Builder that puts everything dz feet higher."""

    def __init__(self, b, dz):
        self.b, self.dz = b, dz

    def box(self, mat, x0, y0, z0, x1, y1, z1):
        self.b.box(mat, x0, y0, z0 + self.dz, x1, y1, z1 + self.dz)


def shell():
    b = B.Builder("Lobby", T.COLL["Shell"])
    for dz in (-FH, 0, FH):                      # the stairwell shows the floors below and above
        s = Shift(b, dz)
        B.wall(s, "x", B.Y4, B.XR, B.XSE, B.INN, top=FH)
        B.wall(s, "x", B.YS, B.XL, B.XSE, B.INN, top=FH)
        B.wall(s, "y", B.XSE, B.Y4, B.YS, B.INN, [("win", 36.5, 40.5)], top=FH)
        B.wall(s, "y", B.XL, B.YLIFT, B.YS, B.INN, [("door", 30, 33.4), ("door", 38, 41.4)], top=FH)
        B.wall(s, "y", B.XR, B.YLIFT, B.Y4, B.INN, [("door", 30, 33.4)], top=FH)
        B.wall(s, "x", B.YLIFT, B.XL, B.XR, B.INN, [("gap", 20.4, 23.5)], top=FH)
        s.box("wall", B.XL, B.YLIFT, -B.SLAB, X0, B.YS, 0)
        s.box("floor", B.XL, B.YLIFT, 0, X0, B.YS, .02)
    b.finish()
    rbox("ceiling", B.XL, B.YLIFT, 2 * FH, B.XSE, B.YS, 2 * FH + .4, 0, coll="Ceiling")
    rbox("wall", X0, B.Y4, -FH - .4, B.XSE, B.YS, -FH, 0, coll="Shell")
    for dz in (-FH, 0, FH):
        area_light((B.XSE + .45, 38.5, 5 + dz), (4, 4), 1, direction=(-1, 0, 0), portal=True, name="Portal")


def flight(x, d, y0, y1, z):
    """One flight of steps from height z, going in direction d (+1 east), with a smooth sloping underside."""
    top = [(x, z)]
    for i in range(N - 1):
        top += [(x + d * i * RUN, z + (i + 1) * RISE), (x + d * (i + 1) * RUN, z + (i + 1) * RISE)]
    prof = top + [(x + d * (N - 1) * RUN, z + (N - 1) * RISE - .75), (x, z - .55)]
    k = len(prof)
    v = [Vector((a, y, c)) * FT for y in (y0, y1) for a, c in prof]
    f = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, i + k, (i + 1) % k + k, (i + 1) % k) for i in range(k)]
    ob = mesh_ob("Flight", v, f, B.M["wall"], coll="Shell")
    ob.data.validate()
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    for i in range(N - 1):                       # granite treads with a small nosing, marble risers
        a, zz = x + d * i * RUN, z + (i + 1) * RISE
        rbox("maroon", a - d * .08, y0, zz - .02, a + d * RUN, y1, zz + .08, .01)
        rbox("white_tile", a - d * .02, y0, zz - RISE + .08, a + d * .02, y1, zz - .02, 0)


def rail(x0, x1, y, z0, z1, posts=5):
    """Stainless steel hand rail with two thinner rails below."""
    for h, r in ((3.0, .075), (2.1, .035), (1.2, .035)):
        tube("steel", [(x0, y, z0 + h), (x1, y, z1 + h)], r, smooth=False)
    for i in range(posts):
        t = i / (posts - 1)
        x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
        tube("steel", [(x, y, z), (x, y, z + 3.0)], .055, smooth=False)


def stairs(_):
    ys, yn, half = MID - .15, MID + .15, FH / 2
    for dz in (-FH, 0, FH):
        flight(X0, 1, YS, ys, dz)
        flight(LAND, -1, yn, YN, dz + half)
        rbox("wall", LAND, YS, dz + half - .6, X1, YN, dz + half, 0, coll="Shell")
        rbox("grey", LAND, YS, dz + half, X1, YN, dz + half + .08, 0, coll="Shell")
        rail(X0 + .4, LAND - .1, ys - .12, dz + RISE, dz + half)
        rail(LAND - .1, X0 + .4, yn + .12, dz + half + RISE * .6, dz + FH)
        tube("steel", [(LAND - .1, ys - .12, dz + half + 3), (LAND + .25, ys - .12, dz + half + 3), (LAND + .25, yn + .12, dz + half + 3.15),
                       (LAND - .1, yn + .12, dz + half + 3.3)], .075, smooth=False)
        E = Wall(X1, 0, (0, 1), (-1, 0))
        A.by_night(tube_light, E, 38.5, dz + 8.9, 45)
        A.window_frame(E, 36.5, 40.5, dz + B.SILL, dz + B.HEAD)


def text(w, s, u, d, z, size, mat):
    cu = bpy.data.curves.new("Text", "FONT")
    cu.body, cu.size, cu.extrude = s, size * FT, .003
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.materials.append(P[mat])
    ob = T.link(bpy.data.objects.new("Text_" + s, cu))
    n = Vector((w.n.x, w.n.y, 0))
    r = (-n).cross(Vector((0, 0, 1)))
    m = Matrix((r, Vector((0, 0, 1)), n)).transposed().to_4x4()
    m.translation = Vector(w.at(u, d, z)) * FT
    ob.matrix_world = m


def decor(w):
    """SAMPLE ONLY, not in the building: a painting and a notice board on the blank wall, two plants."""
    T.framed_art(w, 20.7, 5.3, 2.1, 2.7, "art2")
    P["cork"] = T.new_mat("Cork", (.36, .22, .11), .9)
    u0, u1, z0, z1 = 22.5, 25.3, 4.3, 6.2
    w.box("cork", u0, u1, .01, .06, z0, z1, bevel=0)
    for a, b, c, d in ((u0, u1, z0, z0 + .09), (u0, u1, z1 - .09, z1), (u0, u0 + .09, z0, z1), (u1 - .09, u1, z0, z1)):
        w.box("walnut", a, b, .01, .11, c, d, bevel=.01)
    for i, (u, z, a, b, c) in enumerate(((22.8, 4.6, .6, .85, (.85, .84, .8)), (23.6, 4.85, .6, .85, (.86, .78, .5)), (24.4, 4.55, .6, .85, (.85, .84, .8)))):
        P[f"paper{i}"] = T.new_mat(f"Paper_{i}", c, .8)
        w.box(f"paper{i}", u, u + a, .062, .068, z, z + b, bevel=0)
    text(w, "NOTICE BOARD", (u0 + u1) / 2, .065, 5.93, .2, "white_metal")
    T.asset("potted_plant_01", 19.6, 29.15, .03, 0, .75)
    T.asset("potted_plant_02", 19.5, 41.95, .03, 90, .85)


def lobby(_):
    W_, E, S = Wall(XL, 0, (0, 1), (1, 0)), Wall(XR, 0, (0, 1), (-1, 0)), Wall(0, YL, (1, 0), (0, 1))
    N_ = Wall(0, YN, (1, 0), (0, -1))
    for w, u0, no in ((W_, 30, "102"), (W_, 38, "103"), (E, 30, "101")):
        A.main_door(w, u0, u0 + 3.4)
        c = u0 + 1.7
        w.box("black_granite", c - .55, c + .55, 0, .06, 7.45, 8.0, bevel=.01)
        text(w, no, c, .07, 7.72, .42, "white_metal")
        a, b = w.at(c - 1, .15), w.at(c + 1, 1.25)
        rbox("rug_dark", a[0], a[1], .03, b[0], b[1], .07, .01)
    for w, u in ((W_, 34.1), (W_, 37.3), (E, 34.0)):          # door bells
        w.box("plastic", u - .14, u + .14, 0, .04, 4.2, 4.5, bevel=.01)
    # lift: granite surround, two steel leaves, call buttons
    a, b, h = 20.4, 23.5, B.DOOR_H
    for q in ((a - .45, a, 0, h + .45), (b, b + .45, 0, h + .45), (a, b, h, h + .45)):
        S.box("black_granite", q[0], q[1], -.05, .07, q[2], q[3], bevel=.01)
    m = (a + b) / 2
    for p, q in ((a, m - .012), (m + .012, b)):
        S.box("steel", p, q, -.22, -.14, .05, h, bevel=.008)
    S.box("black_metal", a, b, -.3, -.23, 0, h, bevel=0)
    S.box("steel", a, b, -.3, .02, .02, .05, bevel=0)
    S.box("steel", b + .55, b + .85, 0, .04, 3.6, 4.5, bevel=.01)
    for z in (3.9, 4.2):
        S.box("panel_light", b + .66, b + .74, .04, .05, z - .04, z + .04, bevel=0)
    S.box("screen", m - .4, m + .4, .07, .09, h + .1, h + .36, bevel=.005)
    text(S, "1", m, .1, h + .23, .22, "panel_light")
    text(W_, "FIRST FLOOR", 35.7, .02, 6.2, .34, "maroon")
    for w, p, q in ((W_, YL, 29.8), (W_, 33.6, 37.8), (W_, 41.6, YN), (E, YL, 29.8), (E, 33.6, B.Y4), (N_, XL, X0),
                    (S, XL, a - .45), (S, b + .45, XR)):
        skirt(w, p, q)
    panel_light((XL + XR) / 2, 31.4, CEIL - .02, 46)
    panel_light(22.4, 38.6, CEIL - .02, 46, night_only=True)        # by day the stair window lights this end
    for dz in (-FH, FH):
        panel_light(22.4, 38.6, CEIL + dz, 24, night_only=True)
    decor(N_)
    rbox("ceiling", B.XL, B.YLIFT, CEIL - .02, X0, B.YS, CEIL + .1, 0, coll="Ceiling")


def name_scene(_):
    bpy.context.scene.name = "Lobby"


T.shell = shell
T.ROOMS = [name_scene, A.link_outside, A.outside, lobby, stairs]
T.CAMS = {
    "hall": ((25.4, 41.9, 5.3), (20.6, 30.5, 4.3), 17, .2),
    "stairs": ((19.5, 31.0, 5.4), (29.5, 40.2, 4.6), 17, .2),
    "from_lift": ((21.6, 29.2, 5.3), (22.6, 41.5, 4.4), 16, .2),
}
T.PORTRAIT = set()
_dir = os.path.join(HERE, "images", "lobby")
os.makedirs(_dir, exist_ok=True)
T.OUT = {n: os.path.join(_dir, n + ".png") for n in T.CAMS}

if __name__ == "__main__":
    T.sky = lambda sc, _: A.daylight(sc, _, -8)      # morning: the sun comes in through the stair window in the east
    T.main()
