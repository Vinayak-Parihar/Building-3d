"""Ground (parking) + 7 floor building, generated from the "1st to 7th typical plan".

Run:  blender --python building.py                       (opens the model)
      blender -b --python building.py -- --render        (also renders test images)
Saves building_v2.blend next to this file.

Plan units are FEET (x = east, y = north, origin = south-west corner), taken to
wall CENTRE lines. Everything is scaled to metres once, in box().
"""
import itertools
import math
import os
import sys

import bpy
from mathutils import Vector

# ---------------------------------------------------------------- settings
# Values marked ASSUMED are not on the brochure plan: change them when known.
FLOORS = 7
FLOOR_H = 10.0       # ASSUMED floor to floor
GROUND_H = 10.0      # ASSUMED parking height
SLAB = 0.5           # ASSUMED slab thickness
OUT, INN = 0.75, 0.375   # ASSUMED 9" outer and 4.5" inner walls
DOOR_H = 7.0         # ASSUMED
SILL, HEAD = 3.0, 7.0    # ASSUMED window sill / top
VENT = (5.5, 7.0)    # ASSUMED toilet ventilator sill / top
# back wall (flat 103), estimated from the street photo of the back side
BACK_VENT = (4.6, 7.0)
BACK_WINS = (("win", 7.4, 10.8), ("bvent", 14.8, 16.8), ("win", 20.3, 25),
             ("bvent", 28.5, 30.5), ("win", 33.9, 37.3))
BACK_PIPES = ((13.6, .13), (17.6, .09), (27.3, .13), (31.2, .09))   # x, radius
RAIL_H = 3.6         # ASSUMED
FRENCH = (0.6, 7.6)  # hall / kitchen side openings, estimated from site photos
WIN_A, WIN_B = 14.6, 18.2  # front bedroom window, estimated from site photo
SIDE_WIN = ((16.9, 22.3), (25.8, 31.4))   # kitchen and hall openings along y
BAL_DOOR = ("grill", 3.3, 6.7)           # bedroom to balcony, white steel double door as in flat_101_actual.py
WASH_WALL = True                         # stub wall between kitchen and wash area
BAND = 1.0           # projecting brown slab edge, estimated from site photos
FT = 0.3048
HERE = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------- grid, wall centre lines
W = 43.875                       # overall width
CX = W / 2                       # party wall between flats 101 and 102
X1 = 10.56                       # bed 10' | bed 11'
XT, XT2 = 13.89, 14.46           # toilet 7'8" / toilet 4' west walls
XL, XR = 18.83, W - 18.83        # lift, duct and lobby sides
Y1, YB, YT = 4.03, 10.56, 14.94  # balcony, bed 11x10 top, toilet 7'8"x4' top
Y2, Y3, Y4 = 15.59, 23.97, 34.34  # bed top, kitchen top, hall top
YD, YLIFT = 22.30, 28.50         # duct | lift | lobby
Y5, YS, Y6 = 44.72, 42.72, 54.28  # flat 103 hall top, stair top, north wall
XBAL, XA, XB = 3.77, 2.0, 13.56  # flat 103: balcony, bed 11x9 west / east
XC, XD, XE, XF = 17.94, 27.31, 31.69, 42.25  # toilet, kitchen, toilet, bed 10x11
YT1, YT2 = 48.05, 46.55          # flat 103 toilet south walls
XST, XSE = 26.0, 39.0            # stair start / end


# ------------------------------------------------------------------ helpers
def material(name, rgb, rough=0.6, alpha=1.0, metal=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, alpha)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    return m


class Builder:
    """Collects boxes, then makes one mesh object per material."""

    def __init__(self, name, coll):
        self.name, self.coll, self.data = name, coll, {}

    def box(self, mat, x0, y0, z0, x1, y1, z1):
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        z0, z1 = sorted((z0, z1))
        v, f = self.data.setdefault(mat, ([], []))
        n = len(v)
        v += [(x * FT, y * FT, z * FT) for z in (z0, z1)
              for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        f += [tuple(n + i for i in q) for q in (
            (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
            (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]

    def finish(self):
        for mat, (v, f) in self.data.items():
            if mat == "wall":
                v, f = union(v)
            me = bpy.data.meshes.new(f"{self.name}_{mat}")
            me.from_pydata(v, [], f)
            me.materials.append(M[mat])
            self.coll.objects.link(bpy.data.objects.new(me.name, me))


def union(verts):
    """Merge overlapping boxes (8 verts each) into one skin, outer faces only.

    Overlapping coplanar wall faces otherwise render as black patches.
    """
    boxes = [([round(c, 5) for c in verts[i]], [round(c, 5) for c in verts[i + 6]])
             for i in range(0, len(verts), 8)]
    grid = [sorted({c[a] for bx in boxes for c in bx}) for a in range(3)]
    idx = [{c: i for i, c in enumerate(g)} for g in grid]
    cells = set()
    for lo, hi in boxes:
        cells.update(itertools.product(
            *(range(idx[a][lo[a]], idx[a][hi[a]]) for a in range(3))))
    out, ids, faces = [], {}, []
    sides = (((-1, 0, 0), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0))),
             ((1, 0, 0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
             ((0, -1, 0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),
             ((0, 1, 0), ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))),
             ((0, 0, -1), ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0))),
             ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))))
    for c in sorted(cells):
        for d, corners in sides:
            if tuple(p + q for p, q in zip(c, d)) in cells:
                continue
            face = []
            for k in corners:
                key = tuple(p + q for p, q in zip(c, k))
                if key not in ids:
                    ids[key] = len(out)
                    out.append(tuple(grid[a][key[a]] for a in range(3)))
                face.append(ids[key])
            faces.append(face)
    return out, faces


def wall(b, axis, at, a0, a1, t=INN, openings=(), ext=None, top=FLOOR_H - SLAB,
         frame="frame"):
    """Straight wall at `at`, running a0..a1 along `axis`.

    openings: (kind, start, end), kind = door | grill | slide | win | vent | bvent | french | gap
    """
    ext = t / 2 if ext is None else ext
    e0, e1 = ext if isinstance(ext, tuple) else (ext, ext)

    def seg(mat, s, e, z0, z1, th, off=0):
        if e - s < 1e-6 or z1 - z0 < 1e-6:
            return
        c = at + off
        if axis == "x":
            b.box(mat, s, c - th / 2, z0, e, c + th / 2, z1)
        else:
            b.box(mat, c - th / 2, s, z0, c + th / 2, e, z1)

    pos = a0 - e0
    for kind, s, e in sorted(openings, key=lambda o: o[1]):
        assert a0 <= s < e <= a1 and s >= pos, f"bad opening {kind} {s}-{e} at {at}"
        seg("wall", pos, s, 0, top, t)
        lo, hi = {"win": (SILL, HEAD), "vent": VENT, "bvent": BACK_VENT, "french": FRENCH}.get(kind, (0, DOOR_H))
        seg("wall", s, e, 0, lo, t)
        seg("wall", s, e, hi, top, t)
        if kind != "gap":
            fr = 0.15
            for q0, q1 in ((s, s + fr), (e - fr, e)):
                seg(frame, q0, q1, lo, hi, t * 0.9)
            seg(frame, s + fr, e - fr, hi - fr, hi, t * 0.9)
        if kind == "grill":          # two glazed steel leaves with flat bars, near the outer (west / south) face
            out, mid = .16 - t / 2, (s + e) / 2
            for q0, q1 in ((s + .17, mid - .02), (mid + .02, e - .17)):
                for r0, r1, z0, z1 in ((q0, q0 + .15, .08, 6.83), (q1 - .15, q1, .08, 6.83), (q0 + .15, q1 - .15, .08, .3),
                                       (q0 + .15, q1 - .15, 3.0, 3.35), (q0 + .15, q1 - .15, 6.63, 6.83)):
                    seg(frame, r0, r1, z0, z1, .1, out)
                seg("glass", q0 + .15, q1 - .15, .3, 3.0, .02, out)
                seg("glass", q0 + .15, q1 - .15, 3.35, 6.63, .02, out)
                for k in range(14):
                    z = .55 + k * .44
                    if not 2.85 < z < 3.5:
                        seg(frame, q0 + .15, q1 - .15, z, z + .05, .03, out - .035)
        if kind in ("win", "slide", "vent", "bvent", "french"):
            mid = (s + e) / 2
            seg(frame, mid - .07, mid + .07, lo, hi - .15, .15)
            if kind != "slide":
                seg(frame, s + .15, e - .15, lo, lo + .15, t * 0.9)
            seg("glass", s + .15, e - .15, lo, hi - .15, .05)
            if kind == "win":        # M.S. safety grill
                for k in range(1, 8):
                    z = lo + (hi - lo) * k / 8
                    seg(frame, s + .15, e - .15, z - .03, z + .03, .14)
        pos = e
    seg("wall", pos, a1 + e1, 0, top, t)


def door_leaf(b, x, y, dx, dy, w=2.7):
    """Open door leaf starting at the hinge and pointing along (dx, dy)."""
    t = .06
    b.box("wood", x - t * abs(dy), y - t * abs(dx), .05,
          x + dx * w + t * abs(dy), y + dy * w + t * abs(dx), DOOR_H - .2)


def railing(b, axis, at, a0, a1, base=1.8, top=RAIL_H):
    """Solid parapet up to `base`, then white vertical bars."""
    def seg(mat, s, e, z0, z1, th):
        if axis == "x":
            b.box(mat, s, at - th / 2, z0, e, at + th / 2, z1)
        else:
            b.box(mat, at - th / 2, s, z0, at + th / 2, e, z1)
    if base > FRENCH[0]:
        seg("wall", a0, a1, 0, base, .4)
    seg("frame", a0, a1, top - .15, top, .18)
    seg("frame", a0, a1, base + .1, base + .2, .12)
    n = max(1, round((a1 - a0) / .45))
    for i in range(n + 1):
        p = a0 + (a1 - a0) * i / n
        seg("frame", max(a0, p - .04), min(a1, p + .04), base, top - .05, .08)


class Mirror:
    """Builder proxy that reflects x, so flat 101 is flat 102 mirrored."""

    def __init__(self, b):
        self.b = b

    def box(self, mat, x0, y0, z0, x1, y1, z1):
        self.b.box(mat, W - x1, y0, z0, W - x0, y1, z1)


# ------------------------------------------------------------- elevation
def bands_south(b):
    """Projecting brown slab edge around the balcony and along the side."""
    o = OUT / 2
    b.box("brown", -o - BAND, -o - BAND, -SLAB, X1 - .65, -o, 0)
    b.box("brown", -o - BAND, -o, -SLAB, -o, Y4 - .5, 0)


def bands_103(b):
    o = OUT / 2
    b.box("brown", -o - BAND, Y4 + .5, -SLAB, -o, Y5 + INN / 2, 0)
    b.box("brown", XA - o - .6, Y5 + INN / 2, -SLAB, XA - o, Y6 + o, 0)


def elevation_half(b):
    """Full height features on the west half; mirrored for the east half."""
    o = OUT / 2
    z0, roof = GROUND_H - SLAB, GROUND_H + FLOORS * FLOOR_H
    # front frame, half of it
    b.box("brown", X1 - .65, -o - 1.6, z0 - .8, X1 + .65, -o, roof + 4.4)
    b.box("brown", X1 + .65, -o - 1.6, z0 - .8, CX, -o, z0 + .9)
    b.box("brown", X1 + .65, -o - 1.6, roof + 2.8, CX, -o, roof + 4.4)
    # side frame around the kitchen and hall openings
    for y in (Y2, Y4):
        b.box("brown", -o - 1.7, y - .5, z0, -o, y + .5, roof + 4.4)
    b.box("brown", -o - 1.7, Y2 + .5, roof + 2.8, -o, Y4 - .5, roof + 4.4)
    # front windows: floors 1-3 and 5-7 in vertical strips, floor 4 across
    y0, w = -o - .7, .5

    def base(n):
        return GROUND_H + (n - 1) * FLOOR_H
    for lo, hi in ((1, 3), (5, 7)):
        zl, zh = base(lo) + SILL, base(hi) + HEAD
        b.box("white", WIN_A - w, y0, zl - w, WIN_A, -o, zh + w)
        b.box("white", WIN_B, y0, zl - w, WIN_B + w, -o, zh + w)
        b.box("white", WIN_A, y0, zl - w, WIN_B, -o, zl)
        b.box("white", WIN_A, y0, zh, WIN_B, -o, zh + w)
        for n in range(lo, hi):
            a, c = base(n) + HEAD, base(n + 1) + SILL
            b.box("white", WIN_A, y0, a, WIN_B, -o, a + w)
            b.box("white", WIN_A, y0, c - w, WIN_B, -o, c)
            b.box("brown", WIN_A, -o - .25, a + w, WIN_B, -o, c - w)
    zl, zh = base(4) + SILL, base(4) + HEAD
    b.box("white", WIN_A - w, y0, zl - w, WIN_A, -o, zh + w)
    b.box("white", WIN_A, y0, zl - w, CX, -o, zl)
    b.box("white", WIN_A, y0, zh, CX, -o, zh + w)
    b.box("white", WIN_B, y0, zl, WIN_B + w, -o, zh)
    b.box("brown", WIN_B + w, -o - .25, zl, CX, -o, zh)
    b.box("white", -o - .35, 5, GROUND_H, -o - .02, 5.33, roof - FLOOR_H - SLAB)   # drain pipe, from the 7th floor slab to above the parking


def elevation_back(b):
    """Drain pipes on the back wall, from above the parking to the joint at the 7th floor level."""
    y, top = Y6 + OUT / 2, GROUND_H + (FLOORS - 1) * FLOOR_H + 1.35
    for x, q in BACK_PIPES:
        b.box("concrete", x - q, y + .05, GROUND_H - SLAB, x + q, y + .05 + 2 * q, top)
        for n in range(FLOORS):                        # joint at every floor
            z = GROUND_H + n * FLOOR_H + 1
            b.box("concrete", x - q - .06, y, z, x + q + .06, y + .11 + 2 * q, z + .35)


# --------------------------------------------------------- typical floor
def flat_south(b):
    """Flat 102 (950 sqft). Flat 101 is the same thing mirrored."""
    o = 0                        # outer wall centre line = grid origin
    # outer west wall: bedroom window, kitchen and hall french windows
    wall(b, "y", o, Y1, Y4, OUT, [("win", 8.5, 12.3), ("french", *SIDE_WIN[0]),
                                  ("french", *SIDE_WIN[1])], ext=(OUT / 2, 0))
    railing(b, "y", o, 0.2, Y1 - OUT / 2)
    railing(b, "x", 0, -.2, X1 - INN / 2)
    wall(b, "x", Y1, o, X1, OUT, [BAL_DOOR], ext=(0, 0))
    wall(b, "x", o, X1, CX, OUT, [("win", WIN_A, WIN_B)], ext=(INN / 2, 0))
    wall(b, "y", X1, 0, Y2, INN, [("door", 12.2, 15)], ext=(0, INN / 2))
    # bed 11x10 with attached toilet 7'8"x4'
    wall(b, "x", YB, X1, CX, INN, [("door", 10.95, 13.65), ("door", 14.3, 16.8)], ext=0)
    wall(b, "y", XT, YB, YT)
    wall(b, "x", YT, XT, CX, INN, [("vent", 19.8, 21.2)], ext=(INN / 2, 0))
    # toilet 4'x8'
    wall(b, "y", XT2, YT, 23.31, INN, [("door", 15.3, 17.8)])
    wall(b, "x", 23.31, XT2, XL)
    # kitchen
    wall(b, "x", Y2, o, X1, INN, ext=(0, INN / 2))
    wall(b, "x", Y3, o, 10.9, INN, ext=0)
    if WASH_WALL:
        wall(b, "y", 3.6, Y2, 17.8, INN, ext=0)
    # hall, party wall with flat 103 / stairs
    wall(b, "x", Y4, 0, XL, INN, ext=(OUT / 2, INN / 2))
    # lift / duct / lobby side
    wall(b, "y", XL, YT, Y4, INN, [("vent", 19, 21), ("door", 30, 33.4)])
    door_leaf(b, X1 - .2, 12.2, -1, 0)
    door_leaf(b, 10.95, YB - .2, 0, -1, 2.6)
    door_leaf(b, 14.3, YB + .2, 0, 1, 2.4)
    door_leaf(b, XT2 + .2, 15.3, 1, 0, 2.4)
    door_leaf(b, XL - .2, 33.4, -1, 0, 3.2)
    # finishes
    b.box("tile", XT, YB, 0, CX, YT, .03)
    b.box("tile", XT2, YT, 0, XL, 23.31, .03)
    b.box("balcony", 0, 0, 0, X1, Y1, .03)
    for y0, y1 in SIDE_WIN:
        railing(b, "y", -OUT / 2 - .1, y0 - .1, y1 + .1, base=FRENCH[0], top=3.4)
    # dark cladding on the inside of the balcony
    f, h = Y1 - OUT / 2, FLOOR_H - SLAB
    b.box("clad", -OUT / 2, f - .05, 0, BAL_DOOR[1], f, h)
    b.box("clad", BAL_DOOR[2], f - .05, 0, X1 - INN / 2, f, h)
    b.box("clad", BAL_DOOR[1], f - .05, DOOR_H, BAL_DOOR[2], f, h)
    b.box("clad", X1 - INN / 2 - .05, .2, 0, X1 - INN / 2, f - .05, h)
    bands_south(b)
    for x0, y0, x1, y1 in ((0, Y1, X1, Y2), (X1, 0, CX, YB), (0, Y3, XL, Y4)):
        b.box("parquet", x0, y0, 0, x1, y1, .03)


def flat_103(b):
    """Flat 103 (865 sqft), north side."""
    o = OUT / 2
    wall(b, "x", Y6, XA, XF, OUT, BACK_WINS, frame="clad")
    for _, s, e in BACK_WINS:                          # small concrete chajja over each opening
        b.box("wall", s - .4, Y6 + o, HEAD + .1, e + .4, Y6 + o + 1, HEAD + .35)
    wall(b, "y", XA, Y5, Y6, OUT, [("win", 47, 51.5)], ext=(INN / 2, 0))
    wall(b, "y", XF, YS, Y6, OUT, [("win", 46.5, 51)], ext=(INN / 2, 0))
    # balcony 1.0 m
    wall(b, "x", Y5, 0, XB, INN, ext=(0, INN / 2))
    railing(b, "y", 0, Y4 + INN / 2, Y5 - INN / 2)
    wall(b, "y", XBAL, Y4, Y5, OUT, [("grill", 36.3, 42.3)], ext=0)
    # bed 11x9 + toilet 4'x5'8"
    wall(b, "y", XB, Y5, Y6, INN, [("door", 45, 47.8), ("door", 48.4, 50.9)], ext=0)
    wall(b, "x", YT1, XB, XC)
    wall(b, "y", XC, YT1, Y6, ext=(INN / 2, 0))
    # toilet 4'x7'2" + bed 10x11
    wall(b, "y", XD, YT2, Y6, ext=(INN / 2, 0))
    wall(b, "x", YT2, XD, XE, INN, [("door", 28, 30.5)])
    wall(b, "y", XE, YS, Y6, INN, [("door", 43, 45.9)], ext=0)
    # south side: lobby and stairs
    wall(b, "x", YS, XL, XF, INN)
    wall(b, "y", XL, Y4, YS, INN, [("door", 38, 41.4)])
    door_leaf(b, XB - .2, 45, -1, 0)
    door_leaf(b, XB + .2, 50.9, 1, 0, 2.4)
    door_leaf(b, 28, YT2 + .2, 0, 1, 2.4)
    door_leaf(b, XE + .2, 43, 1, 0)
    door_leaf(b, XL - .2, 41.4, -1, 0, 3.2)
    b.box("tile", XB, YT1, 0, XC, Y6 - o, .03)
    b.box("tile", XD, YT2, 0, XE, Y6 - o, .03)
    b.box("balcony", o, Y4, 0, XBAL - o, Y5, .03)
    f, h = XBAL - o, FLOOR_H - SLAB
    b.box("clad", f - .05, Y4 + INN / 2, 0, f, 36.3, h)
    b.box("clad", f - .05, 42.3, 0, f, Y5 - INN / 2, h)
    b.box("clad", f - .05, 36.3, DOOR_H, f, 42.3, h)
    bands_103(b)
    b.box("parquet", XA, Y5, 0, XB, Y6, .03)
    b.box("parquet", XE, YS, 0, XF, Y6, .03)


def lift_walls(b, top=FLOOR_H - SLAB):
    wall(b, "x", YD, XL, XR, INN, top=top)
    wall(b, "x", YLIFT, XL, XR, INN, [("gap", 20.4, 23.5)], top=top)
    b.box("metal", 20.4, YLIFT - .05, 0, 23.5, YLIFT + .05, DOOR_H)


def stairs(b, height):
    """Dog-legged stair, open to the lobby on its west side."""
    n, land = 9, 34.0            # risers per flight, landing start
    mid = (Y4 + YS) / 2
    run = (land - XST) / (n - 1)
    rise = height / (2 * n)
    for i in range(n - 1):
        x = XST + i * run
        z = (i + 1) * rise
        b.box("stair", x, Y4 + INN / 2, max(0, z - 1), x + run, mid - .15, z)
        x = land - i * run
        z = height / 2 + (i + 1) * rise
        b.box("stair", x - run, mid + .15, z - 1, x, YS - INN / 2, z)
    b.box("stair", land, Y4 + INN / 2, height / 2 - .5, XSE, YS - INN / 2, height / 2)
    for i in range(0, n, 2):     # simple M.S. railing at the stair well
        x = min(XST + i * run + .3, land - .1)
        z = (i + 1) * rise
        b.box("metal", x - .05, mid - .1, z, x + .05, mid - .02, z + 3)


def slab(b, z0, z1, stair_hole=True, mat="floor"):
    """Building outline as non-overlapping rectangles, minus lift, duct, stairs."""
    o = OUT / 2
    r = [(-o, -o, W + o, YT), (-o, YT, XL, Y4), (XR, YT, W + o, Y4),
         (XL, YLIFT, XR, Y4), (-o, Y4, XST, YS), (XSE, Y4, XSE + INN / 2, YS),
         (-o, YS, XF + o, Y5), (XA - o, Y5, XF + o, Y6 + o)]
    if not stair_hole:
        r += [(XST, Y4, XSE, YS), (XL, YT, XR, YLIFT)]
    for x0, y0, x1, y1 in r:
        b.box("wall" if mat == "floor" else mat, x0, y0, z0, x1, y1, z1)
        if mat == "floor":
            b.box("floor", x0, y0, z1, x1, y1, z1 + .02)


# ------------------------------------------------------------- furniture
def bed(b, x, y, head, w=5.5, l=6.5):
    """(x, y) = middle of the headboard; head = -1 on west wall, 1 on east wall."""
    def bx(m, d0, d1, s0, s1, z0, z1):
        b.box(m, x - head * d0, y + s0, z0, x - head * d1, y + s1, z1)
    h = w / 2
    bx("dark", 0, .3, -h, h, 0, 3.4)
    bx("dark", .3, l, -h, h, .2, 1.0)
    bx("white", .3, l, -h + .1, h - .1, 1.0, 1.8)
    bx("fabric", 2.6, l + .05, -h + .02, h - .02, 1.05, 1.9)
    bx("accent", 4.6, 5.8, -h, h, 1.1, 1.95)
    for s in (-1.35, 1.35):
        bx("white", .5, 1.9, s - 1, s + 1, 1.8, 2.25)
    for s in (-h - 1.0, h + 1.0):
        bx("wood", .05, 1.3, s - .7, s + .7, 0, 1.7)


def sofa(b, x0, x1, y):
    """Back against the wall at y, facing south."""
    b.box("fabric", x0, y - 2.9, .3, x1, y, 1.4)
    b.box("fabric", x0, y - .8, 1.4, x1, y, 2.8)
    for a in (x0, x1 - .6):
        b.box("fabric", a, y - 2.9, 1.4, a + .6, y - .8, 2.1)
    m = (x0 + x1) / 2
    b.box("accent", m - .8, y - 1.2, 1.4, m + .8, y - .8, 2.5)
    b.box("rug", x0, y - 7, .01, x1, y - 2.6, .05)
    b.box("dark", m - 1.1, y - 5.4, 1.1, m + 1.1, y - 3.8, 1.25)
    b.box("dark", m - .2, y - 4.8, .05, m + .2, y - 4.4, 1.1)


def tv(b, x0, x1, y):
    """TV unit on the wall at y, facing north."""
    b.box("wood", x0, y, .5, x1, y + 1.2, 1.6)
    m = (x0 + x1) / 2
    b.box("dark", m - 2, y, 2.8, m + 2, y + .15, 5.1)


def wc(b, x, y, dx, dy):
    """(x, y) = middle of the cistern at the wall, pointing (dx, dy) into the room."""
    def bx(d0, d1, s, z0, z1):
        b.box("white", x + dx * d0 - abs(dy) * s, y + dy * d0 - abs(dx) * s, z0,
              x + dx * d1 + abs(dy) * s, y + dy * d1 + abs(dx) * s, z1)
    bx(0, .6, .7, 0, 2.6)
    bx(.6, 2.1, .6, 0, 1.35)


def basin(b, x0, y0, x1, y1):
    b.box("white", x0, y0, 2.2, x1, y1, 2.75)


def counter(b, x0, y0, x1, y1):
    b.box("wood", x0, y0, 0, x1, y1, 2.65)
    b.box("marble", x0, y0, 2.65, x1, y1, 2.8)


def balcony_set(b, x, y, along_x=True):
    for s in (-2, 2):
        cx, cy = (x + s, y) if along_x else (x, y + s)
        b.box("cane", cx - .8, cy - .8, .6, cx + .8, cy + .8, 1.4)
        if along_x:
            e = cx + math.copysign(.7, s)
            b.box("cane", e - .1, cy - .8, 1.4, e + .1, cy + .8, 2.7)
        else:
            e = cy + math.copysign(.7, s)
            b.box("cane", cx - .8, e - .1, 1.4, cx + .8, e + .1, 2.7)
    b.box("white", x - .6, y - .6, 1.4, x + .6, y + .6, 1.55)
    b.box("dark", x - .1, y - .1, 0, x + .1, y + .1, 1.4)


def furnish_south(b):
    o, i = OUT / 2, INN / 2
    bed(b, o, 8.6, -1, w=5)
    b.box("wood", 1.5, Y2 - i - 2, 0, 7, Y2 - i, 7)            # wardrobe
    bed(b, CX - i, 5.5, 1, w=5)
    b.box("wood", X1 + i, 1, 0, X1 + i + 1.7, 7, 7)
    balcony_set(b, 5, 2)
    sofa(b, 5, 12, Y4 - i)
    tv(b, 4, 9.8, Y3 + i)
    counter(b, 3.6, Y3 - i - 2, 10.5, Y3 - i)
    b.box("metal", 4.2, Y3 - 1.8, 2.8, 5.8, Y3 - .6, 2.83)     # sink
    b.box("dark", 7.4, Y3 - 1.8, 2.8, 9.6, Y3 - .6, 2.95)      # hob
    counter(b, 3.9, Y2 + i, 9.2, Y2 + i + 1.4)
    b.box("metal", 1, Y3 - i - 2.2, 0, 3, Y3 - i, 5.8)         # fridge
    wc(b, CX - 1.1, YB + i, 0, 1)
    basin(b, XT + i, YT - i - 1.5, XT + i + 1.3, YT - i)
    wc(b, XT2 + 1.2, 23.31 - i, 0, -1)
    basin(b, XL - i - 1.8, YT + i, XL - i, YT + i + 1.2)


def furnish_103(b):
    o, i = OUT / 2, INN / 2
    bed(b, XA + o, 50.4, -1, w=5)
    b.box("wood", 3, Y5 + i, 0, 9, Y5 + i + 1.7, 7)
    wc(b, XB + 1.2, Y6 - o, 0, -1)
    basin(b, XC - i - 1.6, YT1 + i, XC - i, YT1 + i + 1.2)
    # L-shaped platform: under the window and along the toilet of the 11x9 bedroom; the other side wall is plain
    counter(b, XC + i, Y6 - o - 2, XD - i, Y6 - o)
    counter(b, XC + i, 48.25, XC + i + 2, Y6 - o - 2)
    b.box("metal", 21.8, Y6 - o - 1.55, 2.8, 23.5, Y6 - o - .4, 2.83)        # sink
    b.box("dark", XC + i + .4, 49, 2.8, XC + i + 1.6, 51.2, 2.95)            # hob
    b.box("metal", 15.3, YT1 - i - 2.2, 0, 17.5, YT1 - i, 5.6)               # fridge
    wc(b, XD + 1.2, Y6 - o, 0, -1)
    basin(b, XE - i - 1.2, YT2 + 1.4, XE - i, YT2 + 3)
    bed(b, XF - o, 49.2, 1, w=5)
    b.box("wood", XE + i, 47, 0, XE + i + 1.7, Y6 - o - .1, 7)
    # sofa faces north here, so it is built directly
    y = Y4 + i
    b.box("fabric", 5.4, y, .3, 12.4, y + 2.9, 1.4)
    b.box("fabric", 5.4, y, 1.4, 12.4, y + .8, 2.8)
    for a in (5.4, 11.8):
        b.box("fabric", a, y + .8, 1.4, a + .6, y + 2.9, 2.1)
    b.box("accent", 8.1, y + .8, 1.4, 9.7, y + 1.2, 2.5)
    b.box("rug", 5.4, y + 2.6, .01, 12.4, y + 7, .05)
    b.box("dark", 7.8, y + 3.8, 1.1, 10, y + 5.4, 1.25)
    b.box("dark", 8.7, y + 4.4, .05, 9.1, y + 4.8, 1.1)
    b.box("wood", 6, Y5 - i - 1.2, .5, 12, Y5 - i, 1.6)
    b.box("dark", 7, Y5 - i - .15, 2.8, 11, Y5 - i, 5.1)
    balcony_set(b, 2, 39.5, along_x=False)


# --------------------------------------------------------- ground / terrace
def ground(b):
    b.box("soil", -900, -900, -1, 900, 900, -.6)
    b.box("paver", -13.4, -14, -.9, W + 13.4, Y6 + 11.4, -.3)
    for x in (-14, W + 13.4):                          # compound wall
        b.box("white", x, -14, -.9, x + .6, Y6 + 12, 5)
    b.box("white", -13.4, Y6 + 11.4, -.9, W + 13.4, Y6 + 12, 5)
    slab(b, -.3, 0, stair_hole=False, mat="paver")
    top = GROUND_H - SLAB
    # ASSUMED column positions: under wall junctions of the typical plan
    cols = [(x, y) for y in (.75, YB, Y3, Y4 - .6) for x in (.6, X1, W - X1, W - .6)]
    cols += [(CX, .75), (.6, Y5 - .6), (XA + .3, Y6 - .3), (XB, Y6 - .3),
             (XD, Y6 - .3), (XF - .3, Y6 - .3), (XB, Y5), (XF - .3, YS + .4)]
    for x, y in cols:
        b.box("concrete", x - .5, y - .75, 0, x + .5, y + .75, top)
    lift_walls(b, top)
    for x in (XL, XR):
        wall(b, "y", x, YD, YLIFT, INN, top=top)
    wall(b, "x", Y4, XST, XSE, INN, top=top)
    wall(b, "x", YS, XST, XSE, INN, top=top)
    wall(b, "y", XSE, Y4, YS, INN, top=top)
    stairs(b, GROUND_H)


def terrace(b):
    # lift shaft and duct are closed; the stair opening stays, under the headroom
    slab(b, -SLAB, 0)
    b.box("floor", XL, YT, -SLAB, XR, YLIFT, 0)
    bands_south(b)
    bands_south(Mirror(b))
    bands_103(b)
    o, t = OUT / 2, 3.5         # ASSUMED parapet height
    for ax, at, a0, a1 in (
            ("x", 0, -o, W + o), ("y", 0, o, Y5), ("y", W, o, Y4),
            ("x", Y4, XSE, W), ("x", Y5, 0, XA), ("y", XA, Y5, Y6),
            ("x", Y6, XA, XF), ("y", XF, YS, Y6), ("x", YS, XSE, XF)):
        wall(b, ax, at, a0, a1, OUT if ax == "x" and at in (0, Y6) or ax == "y" else INN,
             ext=0 if at in (0, W) else None, top=t)
    # stair headroom
    wall(b, "x", Y4, XST - 4, XSE, INN, top=8)
    wall(b, "x", YS, XST - 4, XSE, INN, top=8)
    wall(b, "y", XSE, Y4, YS, INN, [("win", 36.5, 40.5)], top=8)
    wall(b, "y", XST - 4, Y4, YS, INN, [("door", 37, 40)], top=8)
    b.box("wall", XST - 4.8, Y4 - .8, 8, XSE + .8, YS + .8, 8.4)
    roof_tank(b)


def bar(b, mat, p, q, t=.12):
    """Straight square bar between two points, for sloping hand rails along y."""
    v, f = b.data.setdefault(mat, ([], []))
    n, h = len(v), t / 2
    v += [((x + dx) * FT, y * FT, (z + dz) * FT) for x, y, z in (p, q)
          for dx, dz in ((-h, -h), (h, -h), (h, h), (-h, h))]
    f += [tuple(n + i for i in c) for c in (
        (0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0))]


def roof_tank(b):
    """Concrete water tank on the stair headroom, and the open stair that goes up to it.

    Place taken from the satellite photo; sizes are ASSUMED.
    """
    top, n, run = 8.4, 14, .85                   # headroom roof, risers, tread
    x0, x1, y1 = XR + .3, XR + 3.5, Y4 - .8      # stair, up to the edge of the headroom roof
    y0, rise = y1 - (n - 1) * run, top / n
    for i in range(n - 1):
        z = (i + 1) * rise
        b.box("concrete", x0, y0 + i * run, max(0, z - 1.1), x1, y0 + (i + 1) * run, z)
    for x in (x0 + .1, x1 - .1):                 # sloping rails on both sides
        for h in (1.6, 3):
            bar(b, "frame", (x, y0 + run / 2, rise + h), (x, y1, top + h))
        for i in range(0, n - 1, 3):
            y, z = y0 + (i + .5) * run, (i + 1) * rise
            b.box("frame", x - .06, y - .06, z, x + .06, y + .06, z + 3)
    # the tank stands on the east part, the west part stays free to walk
    a0, a1, c0, c1 = x1 + .9, XSE + .4, Y4 - .4, YS + .4
    b.box("concrete", a0, c0, top, a1, c1, top + 4.8)
    b.box("concrete", a0 - .3, c0 - .3, top + 4.8, a1 + .3, c1 + .3, top + 5.2)
    for x in (a0 + 1.2, a1 - 3.2):               # two manholes with covers
        b.box("concrete", x, c0 + 1.2, top + 5.2, x + 2, c0 + 3.2, top + 5.5)
        b.box("dark", x + .1, c0 + 1.3, top + 5.5, x + 1.9, c0 + 3.1, top + 5.6)
    for y in (c0 + 3.6, c0 + 5):                 # ladder to the top of the tank
        b.box("frame", a0 - .55, y - .05, top, a0 - .45, y + .05, top + 6.6)
    for i in range(6):
        b.box("frame", a0 - .55, c0 + 3.6, top + .7 + i * .85, a0 - .45, c0 + 5, top + .78 + i * .85)
    b.box("white", a1, c1 - 1.2, 0, a1 + .3, c1 - .9, top + .9)                         # outlet pipe
    # rails round the free part of the headroom roof
    w0, s0, n0 = XST - 4.7, Y4 - .7, YS + .7
    for h in (1.6, 3):
        b.box("frame", w0 - .06, s0, top + h - .06, w0 + .06, n0, top + h + .06)
        b.box("frame", w0, s0 - .06, top + h - .06, x0 + .1, s0 + .06, top + h + .06)
        b.box("frame", w0, n0 - .06, top + h - .06, a0, n0 + .06, top + h + .06)
    posts = [(w0, s0 + k * (n0 - s0) / 3) for k in range(4)] + [(x0 + .1, s0), ((w0 + a0) / 2, n0), (a0 - .1, n0)]
    for x, y in posts:
        b.box("frame", x - .06, y - .06, top, x + .06, y + .06, top + 3)


# ------------------------------------------------------------------- scenes
def instance(coll, scene, z=0.0, name=None):
    e = bpy.data.objects.new(name or coll.name, None)
    e.instance_type, e.instance_collection = "COLLECTION", coll
    e.location.z = z * FT
    e.empty_display_size = .3
    scene.collection.objects.link(e)
    return e


def camera(scene, name, loc, target, lens=35, ortho=None):
    c = bpy.data.cameras.new(name)
    c.lens, c.clip_end = lens, 500
    if ortho:
        c.type, c.ortho_scale = "ORTHO", ortho * FT
    ob = bpy.data.objects.new(name, c)
    ob.location = Vector(loc) * FT
    ob.rotation_euler = ((Vector(target) - Vector(loc)) * FT).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(ob)
    return ob


def light_scene(scene, strength, sky=False):
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy, sun.angle = strength, math.radians(3)
    ob = bpy.data.objects.new("Sun", sun)
    ob.rotation_euler = (math.radians(42), math.radians(12), math.radians(-32))
    scene.collection.objects.link(ob)
    w = bpy.data.worlds.new("Sky")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .77, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.1
    scene.world = w
    if sky:                      # the camera sees a blue gradient, lighting stays neutral
        nt = w.node_tree
        co, sep, ramp, bg, path, mix = (nt.nodes.new("ShaderNode" + k) for k in (
            "TexCoord", "SeparateXYZ", "ValToRGB", "Background", "LightPath", "MixShader"))
        ramp.color_ramp.elements[0].color = (.55, .75, .95, 1)
        ramp.color_ramp.elements[1].color = (.07, .22, .62, 1)
        ramp.color_ramp.elements[1].position = .7
        link = nt.links.new
        link(co.outputs["Generated"], sep.inputs[0])
        link(sep.outputs["Z"], ramp.inputs[0])
        link(ramp.outputs[0], bg.inputs[0])
        link(path.outputs["Is Camera Ray"], mix.inputs[0])
        link(nt.nodes["Background"].outputs[0], mix.inputs[1])
        link(bg.outputs[0], mix.inputs[2])
        link(mix.outputs[0], nt.nodes["World Output"].inputs[0])


def setup_render(scene, x, y):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = x, y
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = .5
    scene.unit_settings.system = "METRIC"


def build():
    typical = bpy.data.collections.new("Typical_Floor")
    furn = bpy.data.collections.new("Furniture")
    gnd = bpy.data.collections.new("Ground_Parking")
    roof = bpy.data.collections.new("Terrace")

    b = Builder("Floor", typical)
    slab(b, -SLAB, 0)
    flat_south(b)
    flat_south(Mirror(b))
    wall(b, "y", CX, 0, YT, INN)                       # party wall 101 | 102
    flat_103(b)
    lift_walls(b)
    wall(b, "y", XSE, Y4, YS, INN, [("win", 36.5, 40.5)])
    stairs(b, FLOOR_H)
    b.finish()

    f = Builder("Furn", furn)
    furnish_south(f)
    furnish_south(Mirror(f))
    furnish_103(f)
    f.finish()

    g = Builder("Ground", gnd)
    ground(g)
    g.finish()
    t = Builder("Terrace", roof)
    terrace(t)
    t.finish()

    elev = bpy.data.collections.new("Elevation")
    e = Builder("Elevation", elev)
    elevation_half(e)
    elevation_half(Mirror(e))
    elevation_back(e)
    e.finish()

    # Scene 1: whole building. Floors are instances, so 7 floors cost the memory of one.
    s1 = bpy.context.scene
    s1.name = "Building"
    instance(gnd, s1)
    for n in range(FLOORS):
        z = GROUND_H + n * FLOOR_H
        instance(typical, s1, z, f"Floor_{n + 1}")
        instance(furn, s1, z, f"Furniture_{n + 1}")
    instance(roof, s1, GROUND_H + FLOORS * FLOOR_H)
    instance(elev, s1)
    light_scene(s1, 3.8, sky=True)
    s1.camera = camera(s1, "Cam_Front", (14, -118, 9), (CX - .5, 0, 41), lens=38)
    camera(s1, "Cam_Left_Side", (-92, -62, 24), (12, 22, 41), lens=36)
    camera(s1, "Cam_Right_Side", (W + 92, -62, 24), (W - 12, 22, 41), lens=36)
    setup_render(s1, 1080, 1350)
    s1.view_settings.exposure = -.1

    # Scene 2: one floor without a ceiling, like the brochure.
    s2 = bpy.data.scenes.new("Floor_Plan_3D")
    instance(typical, s2)
    instance(furn, s2)
    light_scene(s2, 3)
    mid = (W / 2, Y6 / 2, 0)
    s2.camera = camera(s2, "Cam_Dollhouse", (W / 2, -14, 125), mid, lens=62)
    camera(s2, "Cam_Top", (W / 2, Y6 / 2 - .01, 100), mid, ortho=62)
    setup_render(s2, 1080, 1350)
    return s1, s2


def check():
    """Room sizes from the grid must match the sizes printed on the plan."""
    o, i = OUT / 2, INN / 2
    for name, got, want in (
            ("bed 10' wide", X1 - i - o, 10), ("bed 11' long", Y2 - i - Y1 - o, 11),
            ("bed 11' wide", CX - X1 - INN, 11), ("bed 10' long", YB - i - o, 10),
            ("hall 18'3\"", XL - i - o, 18.25), ("hall 10'", Y4 - Y3 - INN, 10),
            ("kitchen 14'", XT2 - i - o, 14), ("kitchen 8'", Y3 - Y2 - INN, 8),
            ("toilet 7'8\"", CX - XT - INN, 7.67), ("toilet 4'", YT - YB - INN, 4),
            ("toilet 4'x8'", XL - XT2 - INN, 4), ("toilet 8'", 23.31 - YT - INN, 8),
            ("lift", XR - XL - INN, 5.83), ("lift", YLIFT - YD - INN, 5.83),
            ("lobby 7'", XST - XL - i, 7), ("lobby 8'", YS - Y4 - INN, 8),
            ("103 hall 14'6\"", XL - i - XBAL - o, 14.5), ("103 hall 10'", Y5 - Y4 - INN, 10),
            ("103 bed 11'", XB - i - XA - o, 11), ("103 bed 9'", Y6 - o - Y5 - i, 9),
            ("103 toilet 4'", XC - XB - INN, 4), ("103 toilet 5'8\"", Y6 - o - YT1 - i, 5.67),
            ("103 kitchen 9'", XD - XC - INN, 9), ("103 toilet 4'", XE - XD - INN, 4),
            ("103 toilet 7'2\"", Y6 - o - YT2 - i, 7.17),
            ("103 bed 10'", XF - o - XE - i, 10), ("103 bed 11'", Y6 - o - YS - i, 11)):
        assert abs(got - want) < .15, f"{name}: model {got:.2f} ft, plan {want} ft"
    print("Room sizes match the plan")


M = {}


def materials():
    return {
        "wall": material("Wall_Cream", (.86, .77, .6), .8),
        "floor": material("Vitrified_Tile", (.74, .7, .65), .25),
        "parquet": material("Wood_Floor", (.5, .29, .14), .45),
        "tile": material("Toilet_Tile", (.3, .32, .34), .4),
        "balcony": material("Balcony_Tile", (.35, .335, .30), .35),       # web/app.js draws the black and cream zigzag on it
        "paver": material("Paver", (.42, .4, .38), .9),
        "stair": material("Granite", (.28, .29, .31), .3),
        "glass": material("Glass", (.12, .17, .2), .05, alpha=.55),
        "frame": material("Window_Frame", (.85, .85, .85), .4),
        "brown": material("Elevation_Brown", (.31, .13, .042), .75),
        "clad": material("Balcony_Cladding", (.07, .035, .025), .6),
        "concrete": material("Concrete", (.3, .3, .3), .9),
        "soil": material("Soil", (.3, .2, .12), 1),
        "metal": material("Steel", (.6, .6, .62), .3, metal=.8),
        "wood": material("Wood", (.2, .12, .075), .5),
        "dark": material("Dark", (.04, .04, .05), .4),
        "white": material("White", (.88, .88, .88), .4),
        "marble": material("Marble", (.9, .89, .87), .15),
        "fabric": material("Fabric", (.42, .4, .38), .95),
        "accent": material("Accent", (.07, .27, .36), .9),
        "rug": material("Rug", (.22, .2, .17), 1),
        "cane": material("Cane", (.6, .42, .24), .8),
    }


def main():
    check()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M.update(materials())
    building, plan3d = build()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "building_v2.blend"))
    if "--render" in sys.argv:
        for sc, cam, out in ((building, "Cam_Front", "front.png"),
                             (building, "Cam_Left_Side", "left_side.png"),
                             (building, "Cam_Right_Side", "right_side.png"),
                             (plan3d, "Cam_Dollhouse", "floor_3d.png"),
                             (plan3d, "Cam_Top", "floor_top.png")):
            sc.camera = bpy.data.objects[cam]
            sc.render.filepath = os.path.join(HERE, out)
            bpy.ops.render.render(write_still=True, scene=sc.name)
    print("DONE")


if __name__ == "__main__":
    main()
