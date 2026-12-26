"""Cars and bikes for the web demo -> web/vehicles.glb

blender -b --factory-startup --python vehicles.py -- <output.glb>
Our own generic shapes, no brand. Metres, front towards -Y, wheels on z = 0. One object per vehicle:
Hatch, Suv, Sedan, Bike, Scooter. The material "Paint" is white; the site gives every vehicle its own colour.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(HERE, "web", "vehicles.glb")
bpy.ops.wm.read_factory_settings(use_empty=True)
sin, cos, pi = math.sin, math.cos, math.pi


def mat(name, c, rough, metal=0., glow=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    return m


MATS = [mat("Paint", (1, 1, 1), .28, .15), mat("Glass", (.012, .016, .02), .06), mat("Black", (.012, .012, .013), .55),
        mat("Chrome", (.72, .73, .75), .22, .95), mat("Lamp", (.62, .66, .7), .08, .5), mat("Red", (.42, .01, .012), .18),
        mat("Rubber", (.018, .018, .019), .85), mat("Plate", (.85, .85, .82), .5), mat("Metal", (.23, .24, .25), .4, .8),
        mat("Amber", (.8, .25, .02), .2)]
PAINT, GLASS, BLACK, CHROME, LAMP, RED, RUBBER, PLATE, METAL, AMBER = range(10)


class Shape:
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, v, f, m, M=None):
        n = len(self.v)
        self.v += [tuple(M @ Vector(p)) if M else tuple(p) for p in v]
        self.f += [[n + i for i in q] for q in f]
        self.m += m if isinstance(m, list) else [m] * len(f)

    def save(self, name, sharp=38):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in MATS:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.m)
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0004)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=.0004)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for e in bm.edges:
            e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(sharp)
        for f in bm.faces:
            f.smooth = True
        bm.to_mesh(me)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.calc_loop_triangles()
        print("VEHICLE", name, len(me.loop_triangles), "triangles", [round(d, 2) for d in ob.dimensions])

    # ---- parts
    def box(self, c, s, m, M=None, r=.012):
        """box with a small bevel; c centre, s size"""
        ring = []
        hx, hy, hz = (d / 2 for d in s)
        r = min(r, hx * .9, hy * .9, hz * .9)
        for z, k in ((-hz, r), (-hz + r, 0), (hz - r, 0), (hz, r)):
            ring.append([(c[0] + x, c[1] + y, c[2] + z) for x, y in ((hx - k, hy - k - r * (k == 0)), (hx - k - r * (k == 0), hy - k), (-hx + k + r * (k == 0), hy - k), (-hx + k, hy - k - r * (k == 0)),
                         (-hx + k, -hy + k + r * (k == 0)), (-hx + k + r * (k == 0), -hy + k), (hx - k - r * (k == 0), -hy + k), (hx - k, -hy + k + r * (k == 0)))])
        self.skin(ring, m, M, caps=True)

    def skin(self, rings, m, M=None, caps=False, closed=True):
        n = len(rings[0])
        f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
             for i in range(len(rings) - 1) for j in range(n if closed else n - 1)]
        if caps:
            f += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
        self.add([p for r in rings for p in r], f, m, M)

    def tube(self, pts, r, m, n=8, M=None):
        """round pipe through points, r one radius or one per point"""
        pts = [Vector(p) for p in pts]
        rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
        rings, side = [], None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            side = (side - d * side.dot(d)).normalized() if side else d.orthogonal().normalized()
            up = d.cross(side)
            rings.append([p + (side * cos(a) + up * sin(a)) * rs[i] for a in (2 * pi * k / n for k in range(n))])
        self.skin(rings, m, M, caps=True)

    def loft(self, secs, m, n=20, M=None):
        """body along y; every section is (y, z centre, half width, half height, squareness[, cut])"""
        rings = []
        for y, z, w, h, e in smooth(secs):
            rings.append([(w * pw(cos(a), 2 / e), y, z + h * pw(sin(a), 2 / e)) for a in (2 * pi * (k + .5) / n for k in range(n))])
        self.skin(rings, m, M, caps=True)

    def ball(self, c, s, m, M=None, n=12):
        self.skin([[(c[0] + s[0] * sin(t) * cos(a), c[1] + s[1] * sin(t) * sin(a), c[2] - s[2] * cos(t)) for a in (2 * pi * k / n for k in range(n))]
                   for t in (pi * (i + .06) / (n // 2 + .12) for i in range(n // 2 + 1))], m, M, caps=True)

    def lathe(self, prof, m, M, n=28):
        """profile of (x, radius) turned about the x axis"""
        self.skin([[(x, r * cos(a), r * sin(a)) for a in (2 * pi * k / n for k in range(n))] for x, r in prof], m, M)

    def wheel(self, c, R, w, rim, spokes, side=0, disc=False):
        """side +1/-1: car wheel with its face on that side; 0: bike wheel, open on both sides"""
        M = Matrix.Translation(c) @ (Matrix.Rotation(pi, 4, "Z") if side < 0 else Matrix())
        h, s = w / 2, min(.022, w * .22)
        if side:
            tyre = [(-h, rim), (-h, R - s * 2), (-h + s, R - s * .4), (-h + s * 2, R), (h - s * 2, R), (h - s, R - s * .4), (h, R - s * 2), (h - .004, rim + .012), (h - .012, rim)]
        else:
            tyre = [(h * .7 * sin(a), rim + (R - rim) * .5 + (R - rim) * .5 * -cos(a) * 1) for a in ()] or \
                   [(-h * .5, rim), (-h, rim + (R - rim) * .4), (-h * .86, rim + (R - rim) * .75), (-h * .45, R * .992), (0, R), (h * .45, R * .992), (h * .86, rim + (R - rim) * .75), (h, rim + (R - rim) * .4), (h * .5, rim)]
        self.lathe(tyre, RUBBER, M, 32)
        if side:
            self.lathe([(h - .012, rim), (h - .008, rim - .012), (h - .03, rim - .022), (-h, rim - .03)], CHROME, M, 32)
            self.lathe([(h - .09, rim), (h - .09, .001)], BLACK, M, 32)                        # brake, in shadow
            self.lathe([(h - .085, rim * .72), (h - .078, rim * .72), (h - .078, .001)], METAL, M, 24)
            for k in range(spokes):                                                          # double spokes
                for q in (-.13, .13):
                    a = 2 * pi * k / spokes
                    A = M @ Matrix.Rotation(a, 4, "X")
                    def at(r, t, x):
                        return (x, t * cos(0) , r)
                    r0, r1 = .035, rim - .012
                    t0, t1 = q * .16, q * rim * 1.05
                    v = [(h - .024, t0 - .016, r0), (h - .024, t0 + .016, r0), (h - .018, t1 + .013, r1), (h - .018, t1 - .013, r1)]
                    v += [(x - .035, y * 1.05, z) for x, y, z in v]
                    self.add(v, [(0, 1, 2, 3), (1, 5, 6, 2), (0, 3, 7, 4)], CHROME, A)
            self.lathe([(h - .05, .06), (h - .02, .055), (h - .012, .03), (h - .012, .001)], CHROME, M, 16)
        else:
            self.lathe([(-h * .5, rim), (-h * .42, rim - .018), (h * .42, rim - .018), (h * .5, rim)], METAL, M, 32)
            self.lathe([(-.05, .001), (-.05, .03), (-.03, .035), (.03, .035), (.05, .03), (.05, .001)], METAL, M, 14)
            for k in range(spokes):
                A = M @ Matrix.Rotation(2 * pi * k / spokes, 4, "X")
                self.box((0, 0, rim / 2), (.022, .026, rim - .03), METAL, A, .004)
            if disc:
                self.lathe([(.038, .05), (.042, .05), (.042, .115), (.038, .115)], CHROME, M, 24)
            else:
                self.lathe([(-.045, .001), (-.045, .065), (.045, .065), (.045, .001)], METAL, M, 18)


def pw(x, e):
    return math.copysign(abs(x) ** e, x)


def curve(pts, x):
    """smooth monotone-ish curve through (x, y) points"""
    if x <= pts[0][0]:
        return pts[0][1]
    for i in range(len(pts) - 1):
        (a, p), (b, q) = pts[i], pts[i + 1]
        if x <= b:
            def slope(j):
                if j <= 0 or j >= len(pts) - 1:
                    return 0 if len(pts) < 3 else (pts[min(j + 1, len(pts) - 1)][1] - pts[max(j - 1, 0)][1]) / (pts[min(j + 1, len(pts) - 1)][0] - pts[max(j - 1, 0)][0])
                l, r = (pts[j][1] - pts[j - 1][1]) / (pts[j][0] - pts[j - 1][0]), (pts[j + 1][1] - pts[j][1]) / (pts[j + 1][0] - pts[j][0])
                return 0 if l * r <= 0 else 2 * l * r / (l + r)
            t, h = (x - a) / (b - a), b - a
            return (2 * t ** 3 - 3 * t * t + 1) * p + (t ** 3 - 2 * t * t + t) * h * slope(i) + (3 * t * t - 2 * t ** 3) * q + (t ** 3 - t * t) * h * slope(i + 1)
    return pts[-1][1]


def smooth(secs, k=4):
    ys = [s[0] for s in secs]
    out = []
    for i in range(len(secs) - 1):
        for j in range(k):
            out.append(ys[i] + (ys[i + 1] - ys[i]) * j / k)
    out.append(ys[-1])
    if ys[0] > ys[-1]:
        cs = [[(-s[0], s[c]) for s in secs] for c in range(1, 5)]
        return [(y, *(curve(c, -y) for c in cs)) for y in out]
    cs = [[(s[0], s[c]) for s in secs] for c in range(1, 5)]
    return [(y, *(curve(c, y) for c in cs)) for y in out]


def car(name, L, HW, H, WB, R, top, belt, glass, doors, ride=.2, clad=False, rails=False):
    """u runs from the nose (0) to the tail (L). top: roof line, belt: bottom of the windows.
    glass: (windscreen foot, windscreen top, rear glass top, rear glass foot, side glass start, side glass end)"""
    s = Shape()
    ax0 = L * .5 - WB * .5 - .04                                  # front axle
    ax1 = ax0 + WB
    AR = R + .055
    # stations round the nose, down the side and round the tail
    nose, tail, e = .62, .5, 2 / 3.6
    st = [("n", pi / 2 * (k / 13) ** .8) for k in range(14)]
    line = {0.: 0}
    us = [nose + (L - nose - tail) * k / 34 for k in range(1, 34)]
    for a in (ax0, ax1):
        us = [u for u in us if abs(u - a) > AR + .015] + [a - AR * cos(pi * k / 14) for k in range(15)]
    us += list(glass[:4])
    us = [u for u in us if all(abs(u - d) > .02 for d in doors)]
    us = sorted({round(u, 4) for u in us if nose + .01 < u < L - tail - .01})
    us = [u for i, u in enumerate(us) if i == 0 or u - us[i - 1] > .006]
    gap = [d + q for d in doors for q in (-.004, .004)]
    st += [("s", u) for u in sorted(us + gap)] + [("t", pi / 2 * (1 - (k / 13)) ** .8) for k in range(14)]

    def plan(kind, t, f, r):
        """distance along the car and share of the full width; f, r: how far this row sits back at nose and tail"""
        if kind == "n":
            return f + (nose - f) * (1 - pw(cos(t), e)), pw(sin(t), e)
        if kind == "t":
            return L - r - (tail - r) * (1 - pw(cos(t), e)), pw(sin(t), e)
        return t, 1.

    hb = curve(belt, L * .5)
    # rows of the lower body: height, share of width, set-back at nose, at tail
    lo = [(ride, .93, .07, .06), (ride + .035, .965, .035, .03), (.36, .985, .01, .01), (.40, .99, .004, .004), (.52, 1., 0, 0), (.60, 1.0, .012, .012),
          (.655, .996, .03, .035), (.70, .992, .045, .05), (.76, .988, .065, .06), (.815, .986, .09, .068), (.86, .985, .115, .075)]
    grid, info = [], []
    for kind, t in st:
        colv, colu = [], []
        u0, w0 = plan(kind, t, 0, 0)
        yb = curve(belt, u0)
        arch = ride
        for a in (ax0, ax1):
            if abs(u0 - a) < AR:
                arch = max(arch, R + math.sqrt(AR * AR - (u0 - a) ** 2))
        bulge = max(math.exp(-((u0 - a) / .42) ** 2) for a in (ax0, ax1)) * .014
        k = (yb - .03 - ride) / (.86 - ride)
        for i, (z, w, f, r) in enumerate(lo):
            u, x = plan(kind, t, f, r)
            zz = ride + (z - ride) * k if z > .6 else z
            zz = max(zz, arch + .010 * i)
            crease = .012 * math.exp(-((zz - (yb - .13)) / .035) ** 2)
            colv.append((x * (HW * w + bulge * (z > .3) + (.012 if clad and i < 4 else 0) + crease * (kind == "s")), u, zz))
        u, x = plan(kind, t, .15, .085)
        xb, yt = x * HW * .955, curve(top, u)
        h = max(0, yt - yb - .035)
        edge = min(1, h / .1)
        colv.append((x * HW * .975, u, yb - .008))
        colv.append((xb, u, yb))
        colv.append((xb - .012 * edge * x, u, yb + .012 * edge))
        lean = .30 * h * x
        colv.append((xb - .012 * edge * x - lean * .92, u, yb + .012 * edge + h * .90))
        xr = xb - (.03 * edge * x + lean)
        colv.append((xr - .035 * edge * x, u, yb + h * .985 + .008))
        xe = xr - .035 * edge * x
        crown = yt - (yb + h * .985 + .008)
        for q in (.93, .8, .6, .4, .2, 0):
            colv.append((xe * q, u, yt - crown * q ** 2.6))
        grid.append(colv)
        info.append((kind, t, u0, u, h))
    n = len(grid[0])
    side = len(lo)                                                # first belt row
    F, M_ = [], []
    door = [(round(d - .004, 4), round(d + .004, 4)) for d in doors]
    ws, wt, rt, rf, sg0, sg1 = glass
    for j in range(len(grid) - 1):
        (k0, t0, a, ua, ha), (k1, t1, b, ub, hb_) = info[j], info[j + 1]
        mid, um = (a + b) / 2, (ua + ub) / 2
        is_gap = any(abs(mid - d) < .003 for d in doors) and k0 == k1 == "s"
        xm = (grid[j][5][0] + grid[j + 1][5][0]) / 2
        for i in range(n - 1):
            zc = sum(grid[c][r][2] for c in (j, j + 1) for r in (i, i + 1)) / 4
            m = PAINT
            if i < 1 or (clad and i < 3):
                m = BLACK
            if is_gap and 1 <= i <= side + 1:
                m = BLACK
            front, rear = k1 == "n" or (k0 == "n" and mid < nose), k0 == "t" or (k1 == "t" and mid > L - tail)
            if front or mid < .8:
                if 1 <= i <= 2 and xm < HW * .72:
                    m = BLACK                                     # lower air intake
                if (5 <= i <= 7 and xm < HW * .50) or (i == 6 and mid < .47):
                    m = BLACK                                     # grille
                if 7 <= i <= 8 and xm >= HW * .56 and mid < .50:
                    m = LAMP
            if rear or mid > L - .4:
                if 7 <= i <= 9 and xm >= HW * .66 and mid > L - .24:
                    m = RED
                if i == 1 and xm < HW * .8:
                    m = BLACK
            if i == side + 2 and sg0 < um < sg1 and min(ha, hb_) > .05:
                m = GLASS
                if any(abs(um - p) < .045 for p in doors[1:2]) or any(abs(um - p) < .02 for p in doors[2:3]):
                    m = BLACK
            if i == side + 1 and sg0 - .05 < um < sg1 + .02 and min(ha, hb_) > .03:
                m = BLACK                                         # rubber under the glass
            if i >= side + 5:
                if ws < um < wt:
                    m = BLACK if um < ws + .03 else GLASS
                if rt < um < rf:
                    m = GLASS
            F.append((j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i))
            M_.append(m)
    V = [p for c in grid for p in c]
    C = Matrix.Translation((0, -L / 2, 0))
    s.add(V, F, M_, C)
    s.add([(-x, y, z) for x, y, z in V], [q[::-1] for q in F], M_, C)
    T = lambda x, u, z: (x, u - L / 2, z)
    # floor, wheel housings and wheels
    s.box(T(0, L / 2, (ride + .62) / 2 + .02), (HW * 2 - .52, L - .5, .62 - ride), BLACK)
    s.box(T(0, (ax0 + ax1) / 2, ride + .05), (HW * 2 - .14, WB - AR * 2 - .02, .1), BLACK)
    for a in (ax0, ax1):
        for q in (-1, 1):
            s.wheel(T(q * (HW - .115), a, R), R, .2, R * .69, 5, q)
    # mirrors, handles, plates, wipers
    ym = curve(belt, sg0 + .12)
    for q in (-1, 1):
        s.loft([(sg0 + .02 - L / 2, 0, .035, .03, 2.4), (sg0 + .07 - L / 2, 0, .1, .068, 2.8), (sg0 + .13 - L / 2, 0, .105, .073, 3)], PAINT, 16, Matrix.Translation((q * (HW + .085), 0, ym + .075)))
        s.box(T(q * (HW + .085), sg0 + .134, ym + .075), (.17, .008, .115), GLASS)
        s.box(T(q * (HW - .02), sg0 + .09, ym + .035), (.14, .05, .025), BLACK)
        for d in doors[1:3]:
            s.box(T(q * (HW + .008), d - .13, ym - .115), (.035, .17, .026), PAINT if not rails else CHROME)
        if clad:
            pass
        if rails:
            pts = [(q * (HW * .955 - .03 - .30 * (curve(top, u) - curve(belt, u) - .035) - .05), u - L / 2, curve(top, u) + (.035 if 0 < i < 7 else -.02)) for i, u in enumerate(wt + .12 + (rt - wt - .2) * k / 7 for k in range(8))]
            s.tube(pts, .016, METAL, 6)
    s.box(T(0, .0, .47), (.5, .03, .11), PLATE)
    s.box(T(0, L - .03, .74), (.5, .03, .11), PLATE)
    s.box(T(0, .035, .665), (HW * .98, .02, .016), CHROME)
    s.box(T(0, L - .055, .83), (HW * 1.05, .035, .022), CHROME if not clad else BLACK)
    for q, w in ((-.32, .5), (.22, .42)):
        s.tube([T(q, ws + .012, curve(top, ws) + .015), T(q + w * .9, ws + .06, curve(top, ws + .06) + .014)], .007, BLACK, 5)
    s.tube([T(0, rt - .12, curve(top, rt - .12) - .01), T(0, rt - .02, curve(top, rt - .12) + .16)], [.012, .004], BLACK, 6)
    s.save(name)


def bike():
    """125 cc commuter motorcycle"""
    s = Shape()
    f, r, R = (0, -.64, .3), (0, .62, .3), .3
    s.wheel(f, R, .078, .225, 6, 0, True)
    s.wheel(r, R, .09, .225, 6)
    for q in (-1, 1):
        s.tube([(q * .075, -.64, .3), (q * .075, -.455, .80)], .02, CHROME, 10)
        s.tube([(q * .075, -.655, .27), (q * .075, -.57, .50)], .028, METAL, 10)
        s.tube([(q * .1, .62, .3), (q * .07, .08, .36)], .02, BLACK, 8)                   # swing arm
        s.tube([(q * .12, .58, .33), (q * .12, .47, .66)], .013, CHROME, 8)                # shocks
        for k in range(7):
            s.lathe([(-.005, .034), (.005, .034)], CHROME if k % 2 else BLACK, Matrix.Translation((q * .12, .565 - .013 * k, .39 + .037 * k)) @ Matrix.Rotation(-pi / 2 + .3, 4, "X") @ Matrix.Rotation(pi / 2, 4, "Y"), 10)
        s.tube([(q * .02, -.44, .82), (q * .16, -.42, .93), (q * .3, -.36, .955), (q * .37, -.31, .95)], .012, BLACK, 8)   # handlebar
        s.tube([(q * .27, -.375, .955), (q * .38, -.30, .95)], .019, RUBBER, 10)
        s.tube([(q * .24, -.40, .95), (q * .40, -.37, .945)], .006, METAL, 6)              # levers
        s.tube([(q * .22, -.38, .95), (q * .27, -.41, 1.08), (q * .30, -.40, 1.12)], .006, BLACK, 6)
        s.ball((q * .315, -.395, 1.135), (.062, .018, .042), BLACK)
        s.box((q * .315, -.376, 1.135), (.095, .004, .056), CHROME)
        s.tube([(q * .1, -.02, .30), (q * .21, -.02, .29)], .014, RUBBER, 8)               # foot pegs
        s.tube([(q * .1, .36, .36), (q * .2, .36, .37)], .013, RUBBER, 8)
        s.ball((q * .17, -.50, .80), (.03, .03, .026), AMBER)
        s.ball((q * .13, .80, .72), (.026, .03, .026), AMBER)
        s.tube([(q * .06, .3, .76), (q * .12, .62, .80), (q * .1, .84, .83), (0, .87, .83)], .012, CHROME, 8)     # grab rail
    # mudguards follow the wheels
    for c, a0, a1, w, d in ((f, .25, 2.35, .055, .045), (r, .55, 2.1, .065, .07)):
        rings = []
        for k in range(15):
            a = a0 + (a1 - a0) * k / 14
            if c is r:
                a = pi - a
            rr = R + d
            y, z = c[1] - cos(a) * rr if c is f else c[1] - cos(a) * rr, c[2] + sin(a) * rr
            o = (-cos(a), sin(a))
            rings.append([(x, y + o[0] * h, z + o[1] * h) for x, h in ((-w, -.03), (-w, -.004), (-w * .6, .012), (0, .018), (w * .6, .012), (w, -.004), (w, -.03), (w * .6, -.004), (0, 0), (-w * .6, -.004))])
        s.skin(rings, PAINT if c is f else BLACK, caps=True)
    # frame, engine with fins, exhaust
    s.tube([(0, -.42, .82), (0, -.33, .52), (0, -.24, .28), (0, .1, .24)], .02, BLACK, 8)
    s.tube([(0, -.42, .80), (0, .1, .70), (0, .5, .72)], .022, BLACK, 8)
    s.tube([(0, .12, .7), (0, .1, .26)], .022, BLACK, 8)
    s.loft([(-.17, .34, .07, .08, 3), (-.10, .34, .12, .11, 3), (.05, .34, .135, .12, 3), (.15, .35, .1, .1, 3)], METAL, 20)
    A = Matrix.Translation((0, -.10, .45)) @ Matrix.Rotation(.35, 4, "X")
    s.box((0, 0, .06), (.13, .13, .24), METAL, A)
    for k in range(8):
        s.box((0, 0, -.03 + k * .024), (.18, .18, .009), BLACK, A, .003)
    s.box((0, 0, .185), (.12, .13, .05), CHROME, A)
    for q in (-1, 1):
        s.lathe([(.12, .001), (.145, .06), (.145, .075), (.12, .09), (.10, .09)] if q > 0 else [(-.10, .085), (-.125, .085), (-.145, .07), (-.145, .001)], CHROME if q > 0 else METAL, Matrix.Translation((0, .0, .335)), 20)
    s.tube([(.03, -.20, .55), (.07, -.27, .46), (.10, -.25, .30), (.12, -.10, .235), (.135, .15, .25)], .018, CHROME, 10)
    s.tube([(.14, .12, .25), (.145, .2, .262), (.155, .62, .33), (.158, .74, .352)], [.022, .042, .046, .03], CHROME, 14)
    s.box((.198, .42, .31), (.008, .3, .055), BLACK, None, .003)
    # tank, seat, side panels, tail, headlamp cowl
    s.loft([(-.40, .765, .045, .05, 2.4), (-.33, .785, .115, .095, 2.5), (-.18, .80, .15, .115, 2.6), (-.02, .785, .135, .1, 2.6), (.10, .755, .085, .065, 2.4), (.15, .745, .05, .04, 2.2)], PAINT, 28)
    s.lathe([(0, .036), (.008, .034), (.01, .001)], CHROME, Matrix.Translation((0, -.17, .912)) @ Matrix.Rotation(-pi / 2, 4, "Y"), 18)
    for q in (-1, 1):
        s.loft([(-.30, .78, .004, .012, 2), (-.18, .79, .008, .022, 2.2), (.0, .77, .004, .010, 2)], CHROME, 10, Matrix.Translation((q * .144, 0, 0)))
    s.loft([(.06, .775, .06, .03, 2.6), (.14, .785, .115, .045, 2.8), (.34, .79, .125, .047, 3), (.52, .815, .125, .047, 3), (.74, .83, .1, .04, 2.8), (.80, .835, .05, .025, 2.4)], RUBBER, 24)
    s.loft([(.05, .62, .06, .07, 2.6), (.15, .63, .115, .095, 2.8), (.35, .66, .12, .085, 2.8), (.60, .725, .095, .055, 2.6), (.84, .785, .055, .035, 2.4)], PAINT, 24)
    s.loft([(.82, .78, .062, .036, 2.6), (.875, .785, .05, .03, 2.6)], RED, 16)
    s.loft([(-.70, .80, .075, .06, 2.4), (-.655, .81, .105, .095, 2.5), (-.56, .84, .115, .115, 2.5), (-.46, .88, .08, .08, 2.4)], PAINT, 24)
    s.loft([(-.722, .795, .05, .038, 2.4), (-.70, .798, .08, .062, 2.5), (-.67, .80, .082, .066, 2.5)], LAMP, 20)
    s.loft([(-.62, .95, .045, .012, 2.4), (-.55, .985, .065, .028, 2.6), (-.47, .955, .05, .02, 2.4)], BLACK, 16)
    s.box((0, -.725, .665), (.2, .012, .07), PLATE)
    s.tube([(0, .80, .74), (0, .90, .56)], [.03, .02], BLACK, 6)
    s.box((0, .905, .60), (.2, .012, .13), PLATE)
    s.tube([(-.1, .0, .25), (-.2, .10, .03)], .012, BLACK, 6)                             # side stand
    s.loft([(.12, .33, .012, .035, 3), (.35, .32, .014, .045, 3), (.62, .305, .014, .045, 3), (.70, .30, .012, .02, 3)], BLACK, 12, Matrix.Translation((-.095, 0, 0)))
    s.save("Bike")


def scooter():
    """110 cc step-through scooter"""
    s = Shape()
    R = .225
    f, r = (0, -.62, R), (0, .60, R)
    s.wheel(f, R, .09, .15, 5)
    s.wheel(r, R, .095, .15, 5)
    for q in (-1, 1):
        s.tube([(q * .065, -.62, R), (q * .055, -.52, .52)], .017, BLACK, 8)
        s.tube([(q * .1, -.40, .98), (q * .25, -.36, 1.0), (q * .29, -.34, 1.0)], .014, BLACK, 8)
        s.tube([(q * .23, -.37, 1.0), (q * .36, -.31, .995)], .019, RUBBER, 10)
        s.tube([(q * .2, -.41, 1.0), (q * .35, -.375, .995)], .006, METAL, 6)
        s.tube([(q * .17, -.39, 1.01), (q * .23, -.41, 1.13), (q * .26, -.40, 1.18)], .006, BLACK, 6)
        s.ball((q * .275, -.395, 1.195), (.06, .018, .045), BLACK)
        s.box((q * .275, -.376, 1.195), (.09, .004, .06), CHROME)
        s.loft([(-.665, .70, .012, .02, 2.4), (-.63, .715, .03, .032, 2.6), (-.585, .73, .02, .026, 2.4)], AMBER, 12, Matrix.Translation((q * .12, 0, 0)))
        s.tube([(q * .1, .42, .80), (q * .115, .72, .82), (q * .09, .86, .83), (0, .885, .83)], .013, CHROME, 8)
        s.loft([(.30, .52, .003, .006, 2), (.55, .56, .006, .012, 2), (.80, .62, .003, .006, 2)], CHROME, 8, Matrix.Translation((q * .182, 0, 0)))
    # front mudguard
    rings = []
    for k in range(17):
        a = .1 + 2.75 * k / 16
        rr, w = R + .035, .075 * min(1, .55 + sin(pi * k / 16))
        o = (-cos(a), sin(a))
        rings.append([(x, f[1] + o[0] * (rr + h), f[2] + o[1] * (rr + h)) for x, h in ((-w, -.055), (-w * .97, -.01), (-w * .6, .018), (0, .028), (w * .6, .018), (w * .97, -.01), (w, -.055), (w * .6, -.004), (0, 0), (-w * .6, -.004))])
    s.skin(rings, PAINT, caps=True)
    # apron: thin shell across the legs, wide in the middle, bent round the wheel
    rings = []
    for k in range(17):
        t = k / 16
        z, y = .30 + .62 * t, -.40 - .13 * sin(t * 2.3) + .10 * t * t
        w = curve([(0, .12), (.18, .185), (.5, .215), (.8, .17), (1, .09)], t)
        front, back = [], []
        for j in range(13):
            x = -1 + 2 * j / 12
            b = .11 * (1 - abs(x) ** 2.2)
            front.append((x * w, y - b, z))
            back.append((x * w * .97, y - b * .25 + .022, z))
        rings.append(front + back[::-1])
    F0 = len(s.v)
    s.skin(rings, PAINT, caps=True)
    n = 26
    s.m[-(16 * n + 2):-2] = [BLACK if 13 <= j < 25 else PAINT for i in range(16) for j in range(n)]
    s.tube([(0, -.5, .50), (0, -.41, .97)], .03, BLACK, 10)
    # floor, with rubber mat
    s.loft([(-.42, .27, .13, .035, 4), (-.30, .265, .185, .045, 4), (.05, .265, .185, .045, 4), (.18, .28, .15, .05, 4)], PAINT, 24)
    s.box((0, -.13, .313), (.32, .36, .012), RUBBER)
    # rear body, seat, tail lamp
    s.loft([(.05, .40, .11, .14, 3), (.12, .47, .145, .20, 3), (.30, .53, .175, .205, 2.8), (.52, .57, .18, .175, 2.7), (.74, .635, .145, .12, 2.6), (.88, .69, .08, .065, 2.4)], PAINT, 30)
    s.loft([(.03, .735, .07, .025, 2.6), (.09, .755, .12, .045, 2.8), (.28, .755, .142, .05, 3), (.50, .775, .145, .05, 3), (.72, .80, .115, .045, 2.8), (.80, .81, .06, .025, 2.4)], RUBBER, 24)
    s.loft([(.82, .695, .10, .045, 2.8), (.885, .70, .085, .038, 2.8), (.905, .70, .05, .02, 2.6)], RED, 18)
    for q in (-1, 1):
        s.ball((q * .115, .855, .70), (.028, .035, .03), AMBER)
    # handlebar cowl with headlamp
    s.loft([(-.53, .955, .06, .04, 2.4), (-.49, .965, .115, .075, 2.6), (-.42, .985, .135, .078, 2.6), (-.34, .985, .10, .05, 2.4)], PAINT, 26)
    s.loft([(-.553, .945, .045, .03, 2.4), (-.53, .95, .078, .05, 2.6), (-.49, .955, .085, .052, 2.6)], LAMP, 20)
    s.loft([(-.40, 1.045, .05, .012, 2.6), (-.35, 1.035, .06, .02, 2.6), (-.32, 1.02, .05, .015, 2.6)], BLACK, 14)
    # engine, exhaust, rear guard, plates, stand
    s.loft([(.18, .27, .07, .07, 3), (.32, .27, .10, .09, 3), (.62, .24, .09, .075, 3), (.72, .235, .05, .05, 3)], METAL, 18, Matrix.Translation((-.075, 0, 0)))
    s.tube([(.09, .30, .22), (.125, .42, .215), (.14, .50, .225), (.15, .82, .29), (.152, .86, .30)], [.016, .018, .048, .05, .03], METAL, 14)
    s.box((.198, .66, .262), (.008, .26, .06), CHROME, None, .003)
    s.loft([(.62, .45, .06, .05, 3), (.80, .47, .075, .04, 3), (.93, .42, .07, .03, 3)], BLACK, 14)
    s.box((0, .945, .47), (.2, .012, .14), PLATE, Matrix.Translation((0, 0, 0)))
    s.box((0, -.625, .60), (.19, .012, .055), PLATE)
    s.loft([(-.60, .82, .05, .012, 3), (-.585, .82, .05, .012, 3)], CHROME, 12)
    s.tube([(-.07, .1, .23), (-.18, .18, .03)], .012, BLACK, 6)
    s.save("Scooter")


car("Hatch", 3.86, .84, 1.53, 2.45, .3,
    [(0, .74), (.15, .80), (.45, .905), (.95, .99), (1.02, 1.01), (1.62, 1.44), (1.95, 1.515), (2.5, 1.53), (3.1, 1.495), (3.45, 1.44), (3.72, 1.05), (3.86, .93)],
    [(0, .76), (.5, .86), (1.1, .93), (2.2, .965), (3.1, 1.0), (3.86, .98)], (1.0, 1.66, 3.44, 3.73, 1.2, 3.32), [1.22, 2.18, 3.0])
car("Suv", 3.99, .885, 1.66, 2.5, .335,
    [(0, .86), (.15, .93), (.45, 1.02), (.95, 1.08), (1.05, 1.10), (1.62, 1.55), (1.95, 1.635), (2.5, 1.655), (3.2, 1.63), (3.6, 1.575), (3.86, 1.16), (3.99, 1.02)],
    [(0, .88), (.5, .98), (1.1, 1.03), (2.2, 1.06), (3.1, 1.09), (3.99, 1.07)], (1.03, 1.68, 3.6, 3.87, 1.22, 3.46), [1.24, 2.22, 3.06], .24, True, True)
car("Sedan", 4.35, .865, 1.49, 2.6, .305,
    [(0, .72), (.15, .78), (.45, .88), (1.0, .97), (1.12, .99), (1.78, 1.40), (2.1, 1.475), (2.6, 1.49), (3.05, 1.45), (3.3, 1.38), (3.85, 1.075), (4.1, 1.05), (4.28, 1.0), (4.35, .96)],
    [(0, .74), (.5, .84), (1.2, .92), (2.3, .955), (3.3, .99), (4.35, .97)], (1.08, 1.82, 3.27, 3.83, 1.32, 3.45), [1.34, 2.36, 3.2])
bike()
scooter()
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_texcoords=False, export_animations=False, export_yup=True)
print("SAVED", OUT, os.path.getsize(OUT) // 1024, "KB")
