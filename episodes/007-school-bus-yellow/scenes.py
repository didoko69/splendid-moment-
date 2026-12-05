import sys, math, random, os
sys.path.insert(0, '/home/claude/ep007')
from lib3d import *

OUT = '/home/claude/ep007/renders/'
SP = '/home/claude/ep007/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')

YELLOW = (0.98, 0.62, 0.02)
GREY = (0.12, 0.125, 0.14)
_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
        path = path.replace('.png', '_pv.png')
    _render(path)


# ---------------- props ----------------
def bus(name, loc=(0, 0, 0), rotz=0.0, color=YELLOW, split=None, lights=False, label='SCHOOL BUS', labelcol=(0.05, 0.05, 0.05)):
    """School bus, front = local +X, ~11.4 m long (x -5.6 .. 5.8), 2.5 m wide, 3.05 m tall."""
    root = empty(name, loc, rotz)
    paint = mat('bus_%s' % name, color, 0.32)
    primer = mat('primer', (0.88, 0.88, 0.86), 0.6)
    dark = mat('dark', (0.06, 0.06, 0.07), 0.6)
    lab = mat('lab_%s' % name, labelcol, 0.4)
    if split is None:
        box((10.0, 2.5, 2.45), (-0.6, 0, 1.775), paint, root, bevel=0.12)
    else:
        box((4.4 - split, 2.5, 2.45), ((4.4 + split) / 2, 0, 1.775), paint, root, bevel=0.12)
        box((split + 5.6, 2.49, 2.44), ((split - 5.6) / 2, 0, 1.775), primer, root, bevel=0.12)
    box((1.25, 2.3, 1.0), (5.0, 0, 1.05), paint, root, bevel=0.15)
    box((0.06, 2.2, 0.9), (4.42, 0, 2.2), glass(), root)
    text(label, (4.43, 0, 2.82), (1, 0, 0), 0.2, lab, root, font=FONT)
    for s in (1, -1):
        x = -4.9
        while x < 3.6:
            box((0.82, 0.05, 0.72), (x, s * 1.255, 2.32), glass(), root)
            x += 1.05
        for z in (1.32, 0.86):
            box((10.0, 0.06, 0.09), (-0.6, s * 1.27, z), dark, root)
        if split is None or s == -1:
            text(label, (-1.0, s * 1.29, 1.6), (0, s, 0), 0.42, lab, root, font=FONT)
        for x in (4.2, -5.4):
            box((0.12, 0.06, 0.12), (x, s * 1.27, 2.92), mat('amb', (1, 0.55, 0.05), 0.3, emit=(1, 0.5, 0.0), estr=6 if lights else 0.3), root)
        box((0.05, 0.32, 0.18), (5.64, s * 0.82, 0.98), mat('hl', (1, 1, 0.9), 0.2, emit=(1, 1, 0.85), estr=5 if lights else 1.2), root)
        box((0.05, 0.25, 0.25), (-5.63, s * 0.9, 1.2), mat('tl', (0.8, 0, 0), 0.2, emit=(1, 0, 0), estr=3 if lights else 0.5), root)
        for wx in (4.65, -3.6):
            wheel((wx, s * 1.1, 0.5), root, r=0.5, w=0.35)
    # stop arm on the left (+Y) side
    cyl(0.26, 0.04, (3.4, 1.33, 1.75), mat('stop', (0.8, 0.05, 0.05), 0.4), rot=(D(90), 0, D(22.5)), parent=root, verts=8)
    box((0.28, 2.55, 0.32), (5.75, 0, 0.55), dark, root, bevel=0.05)
    box((0.04, 1.1, 0.5), (5.63, 0, 1.08), dark, root)
    box((0.25, 2.52, 0.25), (-5.7, 0, 0.6), dark, root, bevel=0.04)
    return root


def garbage_truck(name='gtruck', loc=(0, 0, 0), rotz=0.0, lights=True):
    root = empty(name, loc, rotz)
    g = mat('gt_green', (0.15, 0.45, 0.2), 0.4)
    g2 = mat('gt_green2', (0.1, 0.32, 0.14), 0.45)
    dark = mat('dark', (0.06, 0.06, 0.07), 0.6)
    white = mat('gt_white', (0.95, 0.95, 0.93), 0.4)
    box((2.2, 2.45, 2.5), (3.4, 0, 1.75), white, root, bevel=0.12)
    box((0.06, 2.1, 0.9), (4.51, 0, 2.3), glass(), root)
    for s in (1, -1):
        box((0.9, 0.05, 0.8), (3.6, s * 1.23, 2.3), glass(), root)
    box((6.2, 2.5, 3.0), (-0.8, 0, 2.2), g, root, bevel=0.08)
    box((1.3, 2.55, 2.8), (-4.55, 0, 2.05), g2, root, bevel=0.1)
    box((0.06, 2.1, 1.2), (-5.21, 0, 1.6), dark, root)
    for s in (1, -1):
        text('CITY TRASH', (-0.8, s * 1.27, 2.3), (0, s, 0), 0.55, white, root, font=FONT)
        for x in (3.5, -1.3, -2.8):
            wheel((x, s * 1.1, 0.55), root, r=0.55, w=0.4)
        box((0.05, 0.3, 0.18), (4.51, s * 0.8, 1.0), mat('hl', (1, 1, 0.9), 0.2, emit=(1, 1, 0.85), estr=5 if lights else 1.2), root)
        box((0.05, 0.25, 0.25), (-5.22, s * 0.95, 0.9), mat('tl', (0.8, 0, 0), 0.2, emit=(1, 0, 0), estr=4), root)
    box((0.3, 1.0, 0.25), (3.0, 0, 3.1), mat('beacon', (1, 0.6, 0.05), 0.3, emit=(1, 0.5, 0), estr=6), root, bevel=0.05)
    box((0.25, 2.5, 0.3), (4.6, 0, 0.6), dark, root, bevel=0.05)
    return root


def flat_text(body, loc, size, m, rotz=0.0):
    cu = bpy.data.curves.new('ft', 'FONT'); cu.body = body; cu.size = size
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = 0.02
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    o = bpy.data.objects.new('ft', cu); o.location = loc; o.rotation_euler = (0, 0, rotz)
    o.data.materials.append(m)
    bpy.context.scene.collection.objects.link(o)
    return o


def lamp_post(x, y, arm=1.0, h=5.5, energy=250, col=(1, 0.8, 0.5)):
    pm = mat('post', (0.25, 0.26, 0.28), 0.5, 0.5)
    cyl(0.08, h, (x, y, h / 2), pm)
    box((abs(arm) + 0.1, 0.12, 0.1), (x + arm / 2, y, h), pm)
    box((0.5, 0.3, 0.12), (x + arm, y, h - 0.08), mat('lamp', (1, 0.9, 0.7), 0.3, emit=(1, 0.8, 0.5), estr=12))
    l = bpy.data.lights.new('pl', 'POINT'); l.energy = energy; l.color = col; l.shadow_soft_size = 0.3
    o = bpy.data.objects.new('pl', l); bpy.context.scene.collection.objects.link(o); o.location = (x + arm, y, h - 0.4)


def dawn_sky():
    sky(top=(0.03, 0.05, 0.16), bottom=(0.75, 0.42, 0.3), strength=0.22)


def facade_x(x0, y0, y1, h, face, color, lit_frac=0.45, seed=1):
    """building block whose road-facing side (normal +-X) is at x0; extends away from the road by 9 m."""
    depth = 9
    cx = x0 + face * depth / 2
    box((depth, y1 - y0, h), (cx, (y0 + y1) / 2, h / 2), mat('bf%s' % str(color), color, 0.8))
    rnd = random.Random(seed)
    wl = mat('winlit', (1, 0.85, 0.55), 0.3, emit=(1, 0.8, 0.45), estr=2.5)
    wd = mat('windark', (0.08, 0.1, 0.14), 0.15, 0.3)
    y = y0 + 1.2
    while y < y1 - 1.0:
        z = 1.6
        while z < h - 1.0:
            box((0.06, 1.0, 1.2), (x0 - face * 0.03, y, z), wl if rnd.random() < lit_frac else wd)
            z += 2.6
        y += 2.2


# ---------------- depot (day) ----------------
DEPOT_CAM = ((0.0, -13.5, 1.7), (0.0, 2.0, 2.9), 26)


def _depot(paint=False):
    reset(); sky()
    sun((D(55), 0, D(-35)), 4.2)
    ground((0.42, 0.42, 0.43))
    grass = mat('grassd', (0.3, 0.55, 0.22), 0.9)
    plane((200, 100), (0, 70, 0.0), grass)
    # depot building with garage doors
    wall = mat('depotwall', (0.72, 0.36, 0.25), 0.8)
    box((40, 10, 9), (0, 22, 4.5), wall)
    for x in (-13, -4.5, 4.5, 13):
        box((7, 0.1, 6), (x, 16.96, 3.0), mat('garage', (0.75, 0.77, 0.8), 0.5, 0.3))
        for z in (1, 2, 3, 4, 5):
            box((7, 0.12, 0.05), (x, 16.92, z), mat('garline', (0.55, 0.57, 0.6), 0.5))
    box((14, 0.2, 1.6), (0, 16.9, 7.6), mat('signbg', (0.1, 0.2, 0.45), 0.5), bevel=0.05)
    text('BUS DEPOT', (0, 16.78, 7.6), (0, -1, 0), 1.1, mat('signwhite', (0.97, 0.97, 0.95), 0.4), font=FONT)
    # parking lines
    lm = mat('line', (0.95, 0.95, 0.9), 0.6)
    for x in (-7.5, 0, 7.5):
        box((0.15, 16, 0.01), (x, 6, 0.005), lm)
    bus('hero', (-3.6, 4.5, 0), D(-90 - 14), YELLOW, split=(0.6 if paint else None))
    if not paint:
        bus('rival', (3.8, 4.5, 0), D(-90 + 14), GREY, labelcol=(0.85, 0.85, 0.85))
    else:
        bus('rival', (3.8, 4.5, 0), D(-90 + 14), (0.88, 0.88, 0.86))
    random.seed(4)
    for x in (-22, -18, 18, 22, -26, 26):
        tree((x, 14 + random.uniform(-2, 2), 0), 3.0, 1.3)
    cloud((-15, 120, 60), 2.5); cloud((25, 130, 70), 3)
    camera(*DEPOT_CAM[:2], lens=DEPOT_CAM[2])


def depot():
    _depot(False); render(OUT + 'depot.png')


PAINT_CAM = ((-13.0, -3.0, 1.6), (-3.6, 3.5, 2.0), 24)


def depot_paint():
    _depot(True)
    camera(*PAINT_CAM[:2], lens=PAINT_CAM[2])
    render(OUT + 'depot_paint.png')


# ---------------- top-down intersection (dawn) ----------------
TOP_C = (0.0, 4.0)      # camera centre (x, y); 36 px/m; ortho 53.333 m tall
CROSS_Y = 8.0


def cross_top():
    reset(); dawn_sky()
    sun((D(70), 0, D(100)), 0.9, (1.0, 0.75, 0.55))
    ground((0.1, 0.2, 0.1))
    road(200, 8, (0, 0, 0), along='y')
    road(200, 8, (0, CROSS_Y, 0), along='x')
    # clear the crossing: asphalt patch over centre lines
    box((8, 8, 0.012), (0, CROSS_Y, 0.004), mat('asphalt', (0.12, 0.12, 0.13), 0.85))
    sw = mat('sidewalk', (0.5, 0.5, 0.5), 0.8)
    for s in (1, -1):
        for (a, b) in ((-100, CROSS_Y - 4), (CROSS_Y + 4, 100)):
            box((2.4, b - a, 0.15), (s * 5.2, (a + b) / 2, 0.075), sw)
        for (a, b) in ((-100, -4), (4, 100)):
            box((b - a, 2.4, 0.17), ((a + b) / 2, CROSS_Y + s * 5.2, 0.085), sw)
    box((8, 8, 0.2), (0, CROSS_Y, 0.0), mat('asphalt', (0.12, 0.12, 0.13), 0.85))
    # stop lines + zebra on cross road
    lm = mat('line', (0.95, 0.95, 0.9), 0.6)
    for s in (1, -1):
        box((0.4, 4, 0.02), (s * 4.6, CROSS_Y - s * 2, 0.11), lm)
    # school at top
    box((26, 9, 5), (0, 27.5, 2.5), mat('school', (0.62, 0.3, 0.22), 0.8))
    box((26.2, 9.2, 0.3), (0, 27.5, 5.1), mat('schoolroof', (0.35, 0.36, 0.4), 0.8))
    flat_text('SCHOOL', (0, 27.5, 5.3), 3.2, mat('signwhite', (0.97, 0.97, 0.95), 0.4))
    plane((20, 6), (0, 20.0, 0.12), mat('lot', (0.16, 0.16, 0.17), 0.85))
    # houses
    random.seed(3)
    cols = [(0.55, 0.25, 0.2), (0.3, 0.32, 0.45), (0.45, 0.4, 0.35), (0.25, 0.4, 0.3), (0.6, 0.5, 0.3)]
    for s in (1, -1):
        for yy in (-22, -14, -6, 18):
            if yy == 18:
                continue
            c = random.choice(cols)
            box((7, 6, 3.5), (s * 11, yy, 1.75), mat('house%s' % str(c), c, 0.8))
            box((7.4, 3.2, 0.4), (s * 11, yy + 1.5, 3.6), mat('roofa%s' % str(c), tuple(v * 0.6 for v in c), 0.8), rot=(D(-15), 0, 0))
            box((7.4, 3.2, 0.4), (s * 11, yy - 1.5, 3.6), mat('roofb%s' % str(c), tuple(v * 0.8 for v in c), 0.8), rot=(D(15), 0, 0))
        for yy in (-26, -18, -10, -2, 15):
            tree((s * random.uniform(7.2, 8.0), yy + random.uniform(-1, 1), 0), 2.4, 0.9)
        for xx in (10, 16, 22):
            tree((s * xx, CROSS_Y + 7.5 + random.uniform(-1, 1), 0), 2.4, 1.0)
    for (x, y) in ((6.6, -18), (-6.6, -6), (6.6, 3), (-6.6, 14), (6.6, 14)):
        lamp_post(x, y, arm=-1.2 if x > 0 else 1.2, energy=600)
    camera((TOP_C[0], TOP_C[1], 80), (TOP_C[0], TOP_C[1] + 0.0001, 0), ortho=1920 / 36.0)
    render(OUT + 'cross_top.png')


# ---------------- street POV (dawn) ----------------
STREET_CAM = ((0.6, -5.0, 1.45), (0.6, 30.0, 3.4), 24)
STREET_Y = 12.0          # near-lane centre of the cross street


def _street():
    reset(); dawn_sky()
    sun((D(84), 0, D(180)), 0.7, (1.0, 0.65, 0.45))
    ground((0.09, 0.16, 0.08))
    road(200, 9, (0, 0, 0), along='y')
    road(200, 8, (0, 14.0, 0), along='x')
    box((9, 8, 0.012), (0, 14.0, 0.004), mat('asphalt', (0.12, 0.12, 0.13), 0.85))
    sw = mat('sidewalk', (0.45, 0.45, 0.47), 0.8)
    for s in (1, -1):
        box((2.6, 200, 0.15), (s * 5.8, 0, 0.075), sw)
        box((200, 2.6, 0.15), (0, 14.0 + s * 5.3, 0.075), sw)
    box((9, 8, 0.2), (0, 14.0, 0.0), mat('asphalt', (0.12, 0.12, 0.13), 0.85))
    cols = [(0.35, 0.3, 0.32), (0.3, 0.27, 0.25), (0.25, 0.28, 0.33), (0.38, 0.3, 0.26)]
    for s, seed in ((1, 1), (-1, 2)):
        facade_x(s * 7.2, -10, 8.6, 14, s, cols[seed], seed=seed)
        facade_x(s * 7.2, 19.4, 40, 18, s, cols[seed + 1], seed=seed + 4)
    # far end of cross street / skyline
    for i, x in enumerate(range(-40, 44, 8)):
        h = 10 + (i * 7) % 12
        box((7.5, 8, h), (x, 25, h / 2), mat('far%d' % (i % 3), [(0.2, 0.2, 0.25), (0.24, 0.22, 0.26), (0.18, 0.2, 0.24)][i % 3], 0.8))
        rnd = random.Random(i)
        for k in range(10):
            if rnd.random() < 0.4:
                box((0.9, 0.05, 1.1), (x + rnd.uniform(-3, 3), 20.97, rnd.uniform(1.5, h - 1)), mat('winlit', (1, 0.85, 0.55), 0.3, emit=(1, 0.8, 0.45), estr=2.5))
    for y in (2, 10.5):
        lamp_post(5.3, y, arm=-1.3, energy=500)
        lamp_post(-5.3, y + 4, arm=1.3, energy=500)
    lamp_post(-8, 18.0, arm=0, energy=500)
    camera(*STREET_CAM[:2], lens=STREET_CAM[2])


def street():
    _street(); render(OUT + 'street.png')


# ---------------- sprites ----------------
def sprites():
    def setup(res, ortho, camloc, target):
        s = reset(); sky()
        sun((D(50), D(10), D(-40)), 4.0)
        s.render.film_transparent = True
        s.render.resolution_x = res[0]; s.render.resolution_y = res[1]
        camera(camloc, target, ortho=ortho)
    # side 60 px/m: 1080x360 => 18m x 6m; front toward +X; ground (z=0) at px (540, 336)
    for nm, fn in (('bus_yellow', lambda: bus('b', color=YELLOW, lights=True)),
                   ('bus_grey', lambda: bus('b', color=GREY, labelcol=(0.55, 0.55, 0.55), lights=True)),
                   ('gtruck', lambda: garbage_truck())):
        setup((1080, 360), 18.0, (0, -50, 2.6), (0, 0, 2.6))
        fn()
        render(SP + 'side_' + nm + '.png')
    # top 36 px/m: front toward +X (image right); centre at image centre
    for nm, fn, res in (('bus_yellow', lambda: bus('b', color=YELLOW, lights=True), (480, 480)),
                        ('bus_grey', lambda: bus('b', color=GREY, labelcol=(0.55, 0.55, 0.55), lights=True), (480, 480)),
                        ('car_red', lambda: car('c', (0, 0, 0), 0, (0.7, 0.08, 0.06)), (200, 200)),
                        ('car_blue', lambda: car('c', (0, 0, 0), 0, (0.1, 0.25, 0.7)), (200, 200)),
                        ('car_white', lambda: car('c', (0, 0, 0), 0, (0.85, 0.85, 0.85)), (200, 200)),
                        ('car_green', lambda: car('c', (0, 0, 0), 0, (0.15, 0.5, 0.25)), (200, 200))):
        setup(res, res[0] / 36.0, (0, 0, 40), (0, 0.0001, 0))
        fn()
        render(SP + 'top_' + nm + '.png')


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
