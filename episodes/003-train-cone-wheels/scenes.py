import sys, math, random
sys.path.insert(0, '/home/claude/ep003')
from lib3d import *

OUT = '/home/claude/ep003/renders/'
SP = '/home/claude/ep003/sprites/'
D = math.radians
HERO = (0.12, 0.32, 0.85)
RIVAL = (0.95, 0.42, 0.02)
RC = 0.75          # rail centre offset from track centre (m)
STEEL = lambda: mat('steel', (0.55, 0.55, 0.58), 0.3, 0.9)


# ---------------- track ----------------
def _seg(p0, p1, z, w, h, m):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    box((L + 0.02, w, h), ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, z), m, rot=(0, 0, math.atan2(dy, dx)))


def track(pts, ballast=True, sleepers=True):
    """pts: polyline of centre points [(x,y),...]. rail tops at z=0."""
    rail = STEEL()
    tie = mat('tie', (0.33, 0.22, 0.13), 0.85)
    bal = mat('ballast', (0.45, 0.43, 0.4), 0.95)
    acc = 0.0
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy); nx, ny = -dy / L, dx / L
        for s in (1, -1):
            _seg((p0[0] + s * nx * RC, p0[1] + s * ny * RC), (p1[0] + s * nx * RC, p1[1] + s * ny * RC), -0.075, 0.08, 0.15, rail)
        if ballast:
            _seg(p0, p1, -0.3, 3.0, 0.2, bal)
        if sleepers:
            a = math.atan2(dy, dx)
            d = (0.65 - acc) % 0.65
            while d < L:
                x, y = p0[0] + dx / L * d, p0[1] + dy / L * d
                box((0.24, 2.3, 0.12), (x, y, -0.21), tie, rot=(0, 0, a))
                d += 0.65
            acc = (acc + L) % 0.65


def straight_pts(x0, y0, x1, y1, step=4.0):
    L = math.hypot(x1 - x0, y1 - y0); n = max(1, int(L / step))
    return [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]


def arc_pts(cx, cy, R, a0, a1, step=0.6):
    n = max(2, int(abs(a1 - a0) * R / step))
    return [(cx + R * math.cos(a0 + (a1 - a0) * i / n), cy + R * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


# curve layout used in top-down bend scenes (also in comp.py): left-hand 90deg bend, centre (CX, CY)
CX, CY, Y0 = -6.0, -6.0, -40.0
R_HERO, R_RIVAL = 10.0, 14.6
def curve_centerline(R):
    pts = straight_pts(CX + R, Y0, CX + R, CY)
    pts += arc_pts(CX, CY, R, 0, math.pi / 2)[1:]
    pts += straight_pts(CX, CY + R, -40, CY + R)[1:]
    return pts


# ---------------- rail cart (front = local +X) ----------------
def wheelset(root, x, cone=True, shift=0.0):
    # contact radius of a cone wheel at rail centre for this lateral shift
    def rc(side):
        d = RC - (0.62 + side * shift)          # distance from flange face into the tread
        return 0.32 - 0.09 * d / 0.2
    if cone and shift:
        rr, rl = rc(1), rc(-1)
        zc = (rr + rl) / 2; roll = math.atan2(rr - rl, 2 * RC)
    else:
        zc = 0.26; roll = 0.0
    ws = empty('ws', (x, shift, zc)); ws.rotation_euler = (roll, 0, 0); ws.parent = root
    for s in (1, -1):
        y_in = s * 0.62
        if cone:
            bpy.ops.mesh.primitive_cone_add(radius1=0.23, radius2=0.32, depth=0.2, vertices=40,
                                            location=(0, y_in + s * 0.1, 0), rotation=(s * math.pi / 2, 0, 0))
        else:
            bpy.ops.mesh.primitive_cylinder_add(radius=0.26, depth=0.2, vertices=40,
                                                location=(0, y_in + s * 0.1, 0), rotation=(math.pi / 2, 0, 0))
        ob = bpy.context.active_object
        ob.data.materials.append(mat('tread', (0.72, 0.72, 0.75), 0.35, 0.35)); bpy.ops.object.shade_flat(); ob.parent = ws
        cyl(0.37, 0.035, (0, y_in - s * 0.012, 0), mat('flange', (0.18, 0.18, 0.2), 0.5, 0.6), rot=(math.pi / 2, 0, 0), parent=ws)
        cyl(0.09, 0.24, (0, y_in + s * 0.1, 0), mat('hubc', (0.8, 0.15, 0.1), 0.4), rot=(math.pi / 2, 0, 0), parent=ws)
    cyl(0.055, 1.5, (0, 0, 0), mat('axle', (0.25, 0.25, 0.27), 0.4, 0.7), rot=(math.pi / 2, 0, 0), parent=ws)
    return zc, roll


def cart(name, loc, rotz, color, cone=True, shift=0.0, deck=True):
    root = empty(name, loc, rotz)
    paint = mat('paint_%s' % name, color, 0.35, 0.1)
    dark = mat('dark', (0.08, 0.08, 0.09), 0.6)
    wood = mat('deckwood', (0.55, 0.38, 0.22), 0.8)
    for x in (0.65, -0.65):
        wheelset(root, x, cone, shift)
    if not deck:
        return root
    # frame + deck
    box((2.3, 1.25, 0.16), (0, shift, 0.72), paint, root, bevel=0.03)
    box((2.2, 1.15, 0.04), (0, shift, 0.82), wood, root)
    # engine hood at the front
    box((0.65, 1.05, 0.5), (0.78, shift, 1.08), paint, root, bevel=0.06)
    box((0.04, 0.6, 0.25), (1.11, shift, 1.05), dark, root)
    box((0.05, 0.22, 0.14), (1.12, shift, 1.25), mat('hl', (1, 1, 0.9), 0.2, emit=(1, 1, 0.85), estr=2), root)
    # bench + backrest
    box((0.5, 1.05, 0.18), (-0.45, shift, 0.98), dark, root, bevel=0.03)
    box((0.12, 1.05, 0.45), (-0.72, shift, 1.25), dark, root, bevel=0.03)
    # handrail
    for y in (0.55, -0.55):
        box((0.04, 0.04, 0.55), (0.4, y + shift, 1.1), STEEL(), root)
    box((0.04, 1.14, 0.04), (0.4, shift, 1.38), STEEL(), root)
    # flag pole + flag
    box((0.03, 0.03, 1.3), (-1.05, 0.5 + shift, 1.45), STEEL(), root)
    box((0.4, 0.02, 0.28), (-0.84, 0.5 + shift, 1.95), paint, root)
    # bumpers
    for x in (1.17, -1.17):
        box((0.08, 1.2, 0.14), (x, shift, 0.6), dark, root)
    return root


def gnd(color=(0.3, 0.56, 0.22)):
    plane((2000, 2000), (0, 0, -0.41), mat('grass%s' % str(color), color, 0.9))


def mountains(cx=0, cy=150, n=7, span=300, seed=2):
    random.seed(seed)
    for i in range(n):
        x = cx - span / 2 + i * span / (n - 1) + random.uniform(-10, 10)
        h = random.uniform(40, 80)
        bpy.ops.mesh.primitive_cone_add(radius1=random.uniform(45, 70), radius2=0, depth=h, vertices=7, location=(x, cy + random.uniform(-15, 15), h / 2 - 3))
        o = bpy.context.active_object
        o.data.materials.append(mat('mtn%d' % (i % 2), [(0.38, 0.45, 0.35), (0.45, 0.48, 0.42)][i % 2], 0.95))
        o.rotation_euler = (0, 0, random.uniform(0, 1))
        bpy.ops.mesh.primitive_cone_add(radius1=random.uniform(12, 16), radius2=0, depth=h * 0.25, vertices=7, location=(x, cy, h * 0.89 - 3))
        bpy.context.active_object.data.materials.append(mat('snow', (0.95, 0.96, 1.0), 0.6))


def lightarea(loc, rot, energy=800, size=6):
    l = bpy.data.lights.new('fill', 'AREA'); l.energy = energy; l.size = size
    o = bpy.data.objects.new('fill', l); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot


# ---------------- scenes ----------------
SHOP_CAM = ((-1.6, -5.4, 1.25), (1.0, 0.8, 0.75), 26)
SHOP_CART = ((1.0, 1.2, 0.0), D(25))


def shop():
    reset(); sky()
    concrete = mat('conc', (0.42, 0.42, 0.44), 0.8)
    wall = mat('swall', (0.62, 0.5, 0.38), 0.9)
    plane((40, 40), (0, 0, -0.27), concrete)
    box((30, 0.3, 9), (0, 9, 4.5), wall)
    box((0.3, 30, 9), (-9, 0, 4.5), wall)
    box((0.3, 30, 9), (9, 0, 4.5), wall)
    box((30, 30, 0.3), (0, 0, 9.1), mat('ceil', (0.5, 0.5, 0.5), 0.9))
    for x in (-4, 4):
        for y in (-4, 4):
            box((2.5, 0.8, 0.1), (x, y, 8.9), mat('lamp', (1, 1, 1), 0.5, emit=(1, 0.97, 0.9), estr=12))
    # short piece of track the cart sits on
    a = SHOP_CART[1]
    c = (SHOP_CART[0][0], SHOP_CART[0][1])
    track([(c[0] - 6 * math.cos(a), c[1] - 6 * math.sin(a)), (c[0] + 6 * math.cos(a), c[1] + 6 * math.sin(a))], ballast=False)
    cart('hero', SHOP_CART[0], a, HERO, cone=True)
    # pile of old flat wheels + workbench
    for k in range(3):
        cyl(0.3, 0.2, (-2.6, 2.6, -0.17 + k * 0.21), STEEL())
    box((2.6, 0.9, 0.1), (-4.5, 7.8, 0.75), mat('bench', (0.45, 0.3, 0.18), 0.7))
    for x in (-5.6, -3.4):
        box((0.1, 0.8, 1.0), (x, 7.8, 0.25), mat('bench', (0.45, 0.3, 0.18), 0.7))
    box((1.0, 0.5, 0.5), (-1.8, -1.6, -0.02), mat('toolbox', (0.85, 0.1, 0.1), 0.4), bevel=0.04)
    sh = mat('shelf', (0.35, 0.25, 0.18), 0.7)
    random.seed(4)
    for z in (1.5, 3.0, 4.5):
        box((5, 0.8, 0.12), (3.5, 8.4, z), sh)
        for i in range(6):
            col = random.choice([(0.8, 0.1, 0.1), (0.95, 0.95, 0.95), (0.1, 0.3, 0.8), (0.9, 0.7, 0.1)])
            cyl(0.22, 0.45, (1.5 + i * 0.8, 8.4, z + 0.29), mat('can%d' % int(col[0] * 10 + col[2] * 100), col, 0.4))
    lightarea((-3, -8, 6), (D(55), 0, D(-20)))
    camera(*SHOP_CAM[:2], lens=SHOP_CAM[2])
    render(OUT + 'shop.png')


YARD_CAM = ((0, -11.0, 1.7), (0, 3, 2.0), 24)


def yard():
    reset(); sky()
    sun((D(55), 0, D(-35)), 4.5)
    gnd((0.32, 0.55, 0.22))
    for x in (-2.3, 2.3):
        track(straight_pts(x, -20, x, 30, 5))
    # depot building with sign
    building((0, 24, 0), (30, 8, 9), (0.72, 0.36, 0.25))
    box((14, 0.4, 2.2), (0, 19.8, 7.0), mat('signgreen', (0.08, 0.35, 0.18), 0.4), bevel=0.1)
    text('RAIL DEPOT', (0, 19.55, 7.0), (0, -1, 0), 1.5, mat('signwhite', (0.97, 0.97, 0.95), 0.4), font=FONT)
    for x in (-2.3, 2.3):
        box((3.4, 0.3, 5.0), (x, 19.9, 2.5), mat('door', (0.2, 0.2, 0.22), 0.6))
    mountains(0, 160, 7, 320)
    for x in (-12, -8, 9, 13):
        tree((x, 10 + random.uniform(-2, 2), 0), 2.5)
    cart('hero', (-2.3, -4.0, 0), D(-90), HERO, cone=True)
    cart('rival', (2.3, -4.0, 0), D(-90), RIVAL, cone=False)
    cloud((-15, 120, 60), 2.5); cloud((20, 130, 70), 3)
    camera(*YARD_CAM[:2], lens=YARD_CAM[2])
    render(OUT + 'yard.png')


def straight_top():
    reset(); sky()
    sun((D(35), D(10), D(-40)), 4.0)
    gnd((0.3, 0.56, 0.22))
    for x in (-2.3, 2.3):
        track(straight_pts(x, -40, x, 40, 5))
    random.seed(3)
    for i in range(24):
        for side in (-1, 1):
            if random.random() < 0.65:
                tree((side * random.uniform(7, 14), -45 + i * 4 + random.uniform(-1, 1), 0), 2.5, random.uniform(0.8, 1.2))
    camera((0, 0, 100), (0, 0, 0), ortho=53.33)
    bpy.context.scene.camera.rotation_euler = (0, 0, 0)
    render(OUT + 'straight_top.png')


SIDE_CAM = ((0, -15, 1.6), (0, 2, 1.2), 30)


def side_track():
    reset(); sky()
    sun((D(50), 0, D(20)), 4.0)
    gnd((0.32, 0.56, 0.22))
    for y in (2.3, -2.3):
        track(straight_pts(-120, y, 120, y, 6))
    random.seed(12)
    for i in range(60):
        if random.random() < 0.6:
            tree((-120 + i * 4 + random.uniform(-1, 1), random.uniform(9, 16), 0), 2.5, random.uniform(0.9, 1.3))
    mountains(0, 160, 8, 360, seed=5)
    cloud((-20, 150, 50), 3); cloud((25, 160, 65), 3.5)
    camera(*SIDE_CAM[:2], lens=SIDE_CAM[2])
    render(OUT + 'side_track.png')


WF_CAM = ((0, -3.6, 0.33), (0, 0, 0.3), 30)
WF_AXLE_Y = -0.65   # front axle world y (cart rotz=-90 => local +x -> world -y)


def wf(shift, out, cone=True):
    reset(); sky()
    sun((D(40), 0, D(150)), 3.2)
    gnd((0.25, 0.5, 0.18))
    track(straight_pts(0, -6, 0, 200, 6))
    mountains(0, 260, 8, 400, seed=7)
    random.seed(8)
    for i in range(40):
        for side in (-1, 1):
            if random.random() < 0.5:
                tree((side * random.uniform(5, 12), 5 + i * 5, 0), 2.5, random.uniform(0.9, 1.2))
    # cart at origin facing camera; local +y is world +x (screen right)
    cart('hero', (0, 0, 0), D(-90), HERO, cone=cone, shift=shift)
    cloud((-30, 300, 60), 4); cloud((40, 320, 80), 5)
    lightarea((0, -5, 2.5), (D(80), 0, 0), 300, 4)
    camera(*WF_CAM[:2], lens=WF_CAM[2])
    render(OUT + out)


def wf_center(): wf(0.0, 'wf_center.png')
def wf_shift(): wf(0.07, 'wf_shift.png')


def curve_top():
    reset(); sky()
    sun((D(35), D(10), D(-40)), 4.0)
    gnd((0.3, 0.56, 0.22))
    track(curve_centerline(R_HERO))
    track(curve_centerline(R_RIVAL))
    cx, cy = CX, CY
    # mountain inside the bend
    rock = mat('rock', (0.48, 0.45, 0.42), 0.95)
    for (dx, dy, r, h) in ((-2, -2, 5.0, 9), (2, 1, 4.5, 7), (-3, 3, 3.5, 6), (1, -4, 3.5, 5)):
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r * 0.3, depth=h, vertices=9, location=(cx + dx, cy + dy, h / 2))
        o = bpy.context.active_object; o.data.materials.append(rock)
        o.rotation_euler = (0, 0, dx + dy)
    bpy.ops.mesh.primitive_cone_add(radius1=2.0, radius2=0, depth=2.5, vertices=9, location=(cx - 2, cy - 2, 10.2))
    bpy.context.active_object.data.materials.append(mat('snow', (0.95, 0.96, 1.0), 0.6))
    # pig pen outside the bend (top right)
    mud = mat('mud', (0.42, 0.3, 0.17), 0.9)
    plane((9, 8), (11, 11, 0.005), mud)
    post = mat('fence', (0.6, 0.42, 0.25), 0.8)
    for i in range(10):
        for yy in (7, 15):
            box((0.25, 0.25, 1.2), (6.5 + i, yy, 0.6), post)
    for j in range(9):
        for xx in (6.5, 15.5):
            box((0.25, 0.25, 1.2), (xx, 7 + j, 0.6), post)
    box((3, 2.5, 2.2), (13.5, 13.5, 1.1), mat('shed', (0.65, 0.2, 0.15), 0.8))
    random.seed(6)
    for i in range(60):
        x, y = random.uniform(-15, 15), random.uniform(-26, 26)
        d = math.hypot(x - cx, y - cy)
        if (x > cx and y > cy and 7.5 < d < 17.5) or (1.5 < x < 11.5 and y < cy + 1) or (cy + 7.5 < y < cy + 17 and x < cx + 1) \
                or (5 < x < 17 and 5.5 < y < 17) or d < 7.5:
            continue
        tree((x, y, 0), 2.5, random.uniform(0.8, 1.2))
    camera((0, 0, 100), (0, 0, 0), ortho=53.33)
    bpy.context.scene.camera.rotation_euler = (0, 0, 0)
    render(OUT + 'curve_top.png')


PEN_CAM = ((0, -14, 7.0), (0, 4, 1.2), 30)


def pen():
    reset(); sky()
    sun((D(50), 0, D(25)), 4.2)
    gnd((0.3, 0.58, 0.22))
    emb = mat('emb', (0.4, 0.36, 0.22), 0.9)
    box((400, 10, 3), (0, 16, 1.5), emb)
    box((400, 3, 3), (0, 10.5, 1.0), emb, rot=(D(-30), 0, 0))
    # track on top of the embankment (rail top at z=3.35)
    for o in list(bpy.data.objects):
        o.select_set(False)
    n0 = set(bpy.data.objects.keys())
    track(straight_pts(-120, 14, 120, 14, 6))
    for o in bpy.data.objects:
        if o.name not in n0:
            o.location.z += 3.35
    mountains(0, 180, 8, 380, seed=3)
    # pig pen
    mud = mat('mud', (0.42, 0.3, 0.17), 0.9)
    wetmud = mat('wetmud', (0.33, 0.22, 0.12), 0.25)
    plane((16, 11), (1, 1, 0.005), mud)
    cyl(4.2, 0.04, (1.5, 1.0, 0.0), wetmud, verts=48)
    post = mat('fence', (0.6, 0.42, 0.25), 0.8)
    for i in range(17):
        box((0.22, 0.22, 1.3), (-7 + i, -4.5, 0.65), post)
        box((0.22, 0.22, 1.3), (-7 + i, 6.5, 0.65), post)
    for z in (0.5, 1.05):
        box((16.2, 0.12, 0.18), (1, -4.5, z), post)
        box((16.2, 0.12, 0.18), (1, 6.5, z), post)
    for yy in range(-4, 7):
        box((0.22, 0.22, 1.3), (-7, yy, 0.65), post); box((0.22, 0.22, 1.3), (9, yy, 0.65), post)
    box((3.5, 3, 2.6), (7, 4.5, 1.3), mat('shed', (0.65, 0.2, 0.15), 0.8))
    box((3.9, 3.4, 0.2), (7, 4.5, 2.7), mat('roof', (0.35, 0.3, 0.28), 0.7), rot=(D(8), 0, 0))
    # hay
    sphere(1.1, (-5, 4.5, 0.3), mat('hay', (0.9, 0.75, 0.3), 0.9), scale=(1.2, 1, 0.6))
    for x in (-16, -12, 14, 18):
        tree((x, 3 + random.uniform(-2, 2), 0), 2.8, 1.2)
    cloud((-20, 150, 40), 3); cloud((25, 160, 55), 3.5)
    camera(*PEN_CAM[:2], lens=PEN_CAM[2])
    render(OUT + 'pen.png')


def sprites():
    def setup(res, ortho, camloc, target):
        s = reset()
        sky()
        sun((D(40), D(10), D(-40)), 4.0)
        s.render.film_transparent = True
        s.render.resolution_x = res[0]; s.render.resolution_y = res[1]
        camera(camloc, target, ortho=ortho)
    # top-down 36 px/m; carts face +Y (screen up)
    for nm, col, cone in (('hero', HERO, True), ('rival', RIVAL, False)):
        setup((360, 360), 10.0, (0, 0, 50), (0, 0, 0))
        bpy.context.scene.camera.rotation_euler = (0, 0, 0)
        cart('a', (0, 0, 0), D(90), col, cone=cone)
        render(SP + 'top_' + nm + '.png')
    # side 60 px/m, 900x300 => 15m x 5m; carts drive toward +X; rail top (z=0) at px (450, 282)
    for nm, col, cone in (('hero', HERO, True), ('rival', RIVAL, False)):
        setup((900, 300), 15.0, (0, -50, 2.2), (0, 0, 2.2))
        cart('a', (0, 0, 0), 0, col, cone=cone)
        render(SP + 'side_' + nm + '.png')


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
