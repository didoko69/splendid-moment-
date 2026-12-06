import sys, math, random, os
sys.path.insert(0, '/home/claude/ep008')
from lib3d import *

OUT = '/home/claude/ep008/renders/'
SP = '/home/claude/ep008/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')

_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
        path = path.replace('.png', '_pv.png')
    _render(path)


# ---------------- props ----------------
def prism(pts, y0, y1, m, parent=None, name='pr'):
    """Extrude a 2D outline (x, z) between local y0 and y1."""
    n = len(pts)
    verts = [(x, y0, z) for x, z in pts] + [(x, y1, z) for x, z in pts]
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j, n + i])
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    o.data.materials.append(m)
    return _link(o, parent)


def oct_pts(R, cz):
    return [(R * math.cos(D(22.5 + 45 * k)), cz + R * math.sin(D(22.5 + 45 * k))) for k in range(8)]


def sq_pts(R, cz):
    a = R * math.cos(D(22.5))
    return [(a, cz + a), (-a, cz + a), (-a, cz - a), (a, cz - a)][::-1]


def shape_pts(shape, R, cz):
    if shape == 'oct':
        return oct_pts(R, cz)
    if shape == 'sq':
        return sq_pts(R, cz)
    if shape == 'diamond':
        return [(R, cz), (0, cz + R), (-R, cz), (0, cz - R)]
    if shape == 'tri':
        return [(R * math.cos(D(90 + 120 * k + 180)), cz + R * 0.85 * math.sin(D(90 + 120 * k + 180)) + R * 0.15) for k in range(3)]
    if shape == 'rect':
        return [(R * 0.72, cz + R), (-R * 0.72, cz + R), (-R * 0.72, cz - R), (R * 0.72, cz - R)][::-1]
    if shape == 'circle':
        return [(R * math.cos(D(k * 360 / 40)), cz + R * math.sin(D(k * 360 / 40))) for k in range(40)]


def stop_sign(name, loc=(0, 0, 0), rotz=0.0, shape='oct', R=0.48, post=True, cz=2.55):
    """Front faces local -Y. Post behind. Grey galvanized back."""
    root = empty(name, loc, rotz)
    metal = mat('galv', (0.55, 0.57, 0.6), 0.45, 0.6)
    white = mat('signwhite', (0.97, 0.97, 0.95), 0.4)
    red = mat('stopred', (0.75, 0.03, 0.03), 0.35)
    if post:
        box((0.07, 0.07, cz + 0.2), (0, 0.05, (cz + 0.2) / 2), metal, root)
    prism(shape_pts(shape, R, cz), 0.0, 0.025, metal, root)
    prism(shape_pts(shape, R, cz), -0.004, 0.0, white, root)
    prism(shape_pts(shape, R * 0.9, cz), -0.008, -0.004, red, root)
    text('STOP', (0, -0.009, cz), (0, -1, 0), R * 0.62, white, root, font=FONT, extrude=0.002)
    return root


def info_sign(name, loc, rotz, shape, R=0.42, cz=0.0):
    root = empty(name, loc, rotz)
    metal = mat('galv', (0.55, 0.57, 0.6), 0.45, 0.6)
    black = mat('signblack', (0.03, 0.03, 0.03), 0.5)
    prism(shape_pts(shape, R, cz), 0.0, 0.025, metal, root)
    if shape == 'tri':
        prism(shape_pts(shape, R, cz), -0.004, 0.0, mat('stopred', (0.75, 0.03, 0.03), 0.35), root)
        prism(shape_pts(shape, R * 0.62, cz - R * 0.1), -0.008, -0.004, mat('signwhite', (0.97, 0.97, 0.95), 0.4), root)
        text('YIELD', (0, -0.009, cz - R * 0.05), (0, -1, 0), R * 0.2, black, root, font=FONT, extrude=0.002)
    elif shape == 'diamond':
        prism(shape_pts(shape, R, cz), -0.004, 0.0, black, root)
        prism(shape_pts(shape, R * 0.9, cz), -0.008, -0.004, mat('signyel', (0.98, 0.72, 0.02), 0.4), root)
        box((0.06, 0.004, R * 0.9), (0, -0.01, cz), black, root)
        box((R * 0.45, 0.004, 0.06), (0, -0.01, cz), black, root)
    elif shape == 'rect':
        prism(shape_pts(shape, R, cz), -0.004, 0.0, black, root)
        prism(shape_pts(shape, R * 0.92, cz), -0.008, -0.004, mat('signwhite', (0.97, 0.97, 0.95), 0.4), root)
        text('SPEED', (0, -0.009, cz + R * 0.55), (0, -1, 0), R * 0.22, black, root, font=FONT, extrude=0.002)
        text('LIMIT', (0, -0.009, cz + R * 0.28), (0, -1, 0), R * 0.22, black, root, font=FONT, extrude=0.002)
        text('30', (0, -0.009, cz - R * 0.25), (0, -1, 0), R * 0.65, black, root, font=FONT, extrude=0.002)
    elif shape == 'circle':
        prism(shape_pts(shape, R, cz), -0.004, 0.0, black, root)
        prism(shape_pts(shape, R * 0.93, cz), -0.008, -0.004, mat('signyel', (0.98, 0.72, 0.02), 0.4), root)
        box((R * 1.25, 0.004, 0.06), (0, -0.01, cz), black, root, rot=(0, D(45), 0))
        box((R * 1.25, 0.004, 0.06), (0, -0.01, cz), black, root, rot=(0, D(-45), 0))
        text('R', (-R * 0.5, -0.011, cz), (0, -1, 0), R * 0.35, black, root, font=FONT, extrude=0.002)
        text('R', (R * 0.5, -0.011, cz), (0, -1, 0), R * 0.35, black, root, font=FONT, extrude=0.002)
    return root


def pillow_truck(name='ptruck', loc=(0, 0, 0), rotz=0.0):
    root = empty(name, loc, rotz)
    pink = mat('pt_pink', (0.95, 0.55, 0.7), 0.45)
    white = mat('pt_white', (0.96, 0.96, 0.95), 0.4)
    dark = mat('dark', (0.06, 0.06, 0.07), 0.6)
    box((2.2, 2.4, 2.4), (3.3, 0, 1.6), white, root, bevel=0.12)
    box((0.06, 2.0, 0.9), (4.41, 0, 2.15), glass(), root)
    for s in (1, -1):
        box((0.9, 0.05, 0.8), (3.5, s * 1.21, 2.15), glass(), root)
    box((6.0, 2.5, 3.0), (-0.9, 0, 2.15), pink, root, bevel=0.08)
    for s in (1, -1):
        text('FLUFFY', (-0.9, s * 1.27, 2.75), (0, s, 0), 0.62, white, root, font=FONT)
        text('PILLOWS', (-0.9, s * 1.27, 1.95), (0, s, 0), 0.62, white, root, font=FONT)
        for x in (3.4, -1.6, -2.9):
            wheel((x, s * 1.1, 0.5), root, r=0.5, w=0.35)
        box((0.05, 0.3, 0.18), (4.41, s * 0.8, 1.0), mat('hl', (1, 1, 0.9), 0.2, emit=(1, 1, 0.85), estr=3), root)
    box((0.25, 2.5, 0.3), (4.5, 0, 0.55), dark, root, bevel=0.05)
    return root


# ---------------- sign shop yard (day) ----------------
YARD_CAM = ((0.0, -13.5, 1.7), (0.0, 2.0, 2.9), 26)


def yard():
    reset(); sky()
    sun((D(55), 0, D(-35)), 4.2)
    ground((0.45, 0.45, 0.46))
    plane((200, 100), (0, 70, 0.0), mat('grassd', (0.3, 0.55, 0.22), 0.9))
    wall = mat('shopwall', (0.85, 0.8, 0.68), 0.8)
    box((34, 10, 8), (0, 16, 4.0), wall)
    box((34.4, 10.4, 0.4), (0, 16, 8.1), mat('shoproof', (0.35, 0.36, 0.4), 0.8))
    box((8, 0.1, 5.5), (-9, 10.96, 2.75), mat('garage', (0.55, 0.6, 0.68), 0.5, 0.3))
    for z in (1, 2, 3, 4, 5):
        box((8, 0.12, 0.05), (-9, 10.92, z), mat('garline', (0.4, 0.45, 0.5), 0.5))
    box((1.4, 0.1, 2.4), (6.5, 10.96, 1.2), mat('door', (0.25, 0.35, 0.55), 0.5))
    box((14, 0.2, 1.5), (2, 10.85, 6.6), mat('signbg', (0.75, 0.05, 0.05), 0.5), bevel=0.05)
    text('CITY SIGN SHOP', (2, 10.73, 6.6), (0, -1, 0), 0.95, mat('signwhite', (0.97, 0.97, 0.95), 0.4), font=FONT)
    # stock signs mounted on the wall
    for i, (shape, x) in enumerate((('diamond', -1.5), ('tri', 1.0), ('circle', 3.5), ('rect', 12.0), ('diamond', 14.5))):
        info_sign('w%d' % i, (x, 10.9, 0), 0, shape, R=0.8, cz=3.6)
    # workbench left
    wood = mat('wood', (0.55, 0.38, 0.2), 0.7)
    box((3.2, 1.2, 0.12), (-6.0, 2.0, 0.95), wood, bevel=0.02)
    for dx in (-1.45, 1.45):
        for dy in (-0.5, 0.5):
            box((0.1, 0.1, 0.95), (-6.0 + dx, 2.0 + dy, 0.47), wood)
    # pole stack
    for k in range(5):
        box((4.0, 0.08, 0.08), (8.0, 4.0 + k * 0.12, 0.05 + (k % 2) * 0.08), mat('galv', (0.55, 0.57, 0.6), 0.45, 0.6))
    random.seed(4)
    for x in (-22, -18, 18, 22, -26, 26):
        tree((x, 14 + random.uniform(-2, 2), 0), 3.0, 1.3)
    cloud((-15, 120, 60), 2.5); cloud((25, 130, 70), 3)
    camera(*YARD_CAM[:2], lens=YARD_CAM[2])
    render(OUT + 'yard.png')


# ---------------- top-down crossroads (day) ----------------
TOP_C = (0.0, 4.0)
CROSS_Y = 8.0


def cross_day():
    reset(); sky()
    sun((D(35), 0, D(130)), 3.5)
    ground((0.28, 0.5, 0.2))
    road(200, 8, (0, 0, 0), along='y')
    road(200, 8, (0, CROSS_Y, 0), along='x')
    sw = mat('sidewalk', (0.68, 0.68, 0.66), 0.8)
    for s in (1, -1):
        for (a, b) in ((-100, CROSS_Y - 4), (CROSS_Y + 4, 100)):
            box((2.4, b - a, 0.15), (s * 5.2, (a + b) / 2, 0.075), sw)
        for (a, b) in ((-100, -4), (4, 100)):
            box((b - a, 2.4, 0.17), ((a + b) / 2, CROSS_Y + s * 5.2, 0.085), sw)
    box((8, 8, 0.2), (0, CROSS_Y, 0.0), mat('asphalt', (0.12, 0.12, 0.13), 0.85))
    lm = mat('line', (0.95, 0.95, 0.9), 0.6)
    # stop lines on the cross street only (main road has right of way)
    for s in (1, -1):
        box((0.5, 4, 0.02), (s * 4.6, CROSS_Y - s * 2, 0.11), lm)
    random.seed(3)
    cols = [(0.75, 0.35, 0.28), (0.35, 0.45, 0.65), (0.8, 0.7, 0.45), (0.4, 0.6, 0.45), (0.85, 0.55, 0.3)]
    for s in (1, -1):
        for yy in (-22, -14, -6, 22, 30):
            c = random.choice(cols)
            box((7, 6, 3.5), (s * 11, yy, 1.75), mat('house%s' % str(c), c, 0.8))
            box((7.4, 3.2, 0.4), (s * 11, yy + 1.5, 3.6), mat('roofa%s' % str(c), tuple(v * 0.6 for v in c), 0.8), rot=(D(-15), 0, 0))
            box((7.4, 3.2, 0.4), (s * 11, yy - 1.5, 3.6), mat('roofb%s' % str(c), tuple(v * 0.8 for v in c), 0.8), rot=(D(15), 0, 0))
        for yy in (-26, -18, -10, -2, 18, 26):
            tree((s * random.uniform(7.2, 8.0), yy + random.uniform(-1, 1), 0), 2.4, 0.9)
        for xx in (10, 16, 22):
            tree((s * xx, CROSS_Y + 7.5 + random.uniform(-1, 1), 0), 2.4, 1.0)
            tree((s * xx, CROSS_Y - 7.5 + random.uniform(-1, 1), 0), 2.4, 1.0)
    camera((TOP_C[0], TOP_C[1], 80), (TOP_C[0], TOP_C[1] + 0.0001, 0), ortho=1920 / 36.0)
    render(OUT + 'cross_day.png')


# ---------------- driver POV / street (day) ----------------
POV_CAM = ((1.8, 4.0, 1.45), (-3.2, 19.0, 2.3), 34)
STREET_CAM = ((0.6, -5.0, 1.45), (0.6, 30.0, 3.4), 24)
STREET_Y = 12.0
SIGN_POS = (-5.3, 18.7)


def _street(shape):
    reset(); sky()
    sun((D(50), 0, D(150)), 3.6)
    ground((0.28, 0.5, 0.2))
    road(200, 9, (0, 0, 0), along='y')
    road(200, 8, (0, 14.0, 0), along='x')
    box((9, 8, 0.012), (0, 14.0, 0.004), mat('asphalt', (0.12, 0.12, 0.13), 0.85))
    sw = mat('sidewalk', (0.66, 0.66, 0.64), 0.8)
    for s in (1, -1):
        box((2.6, 200, 0.15), (s * 5.8, 0, 0.075), sw)
        box((200, 2.6, 0.15), (0, 14.0 + s * 5.3, 0.075), sw)
    box((9, 8, 0.2), (0, 14.0, 0.0), mat('asphalt', (0.12, 0.12, 0.13), 0.85))
    lm = mat('line', (0.95, 0.95, 0.9), 0.6)
    box((4.2, 0.5, 0.02), (-2.2, 18.3, 0.11), lm)       # oncoming stop line
    cols = [(0.8, 0.62, 0.45), (0.62, 0.42, 0.36), (0.55, 0.6, 0.7), (0.85, 0.78, 0.6)]
    for s, seed in ((1, 1), (-1, 2)):
        building((s * 11.7, -1.0, 0), (18, 9, 12), cols[seed], rotz=D(-90 * s))
        building((s * 11.7, 30.0, 0), (20, 9, 14 + seed * 2), cols[seed + 1], rotz=D(-90 * s))
    for i, x in enumerate(range(-40, 44, 9)):
        h = 9 + (i * 7) % 10
        building((x, 26 + (i % 2) * 2, 0), (8, 6, h), [(0.7, 0.66, 0.6), (0.6, 0.62, 0.7), (0.78, 0.7, 0.55)][i % 3])
    for y in (2, 10.5):
        tree((6.2, y + 3, 0), 3.0, 0.9)
        tree((-6.2, y, 0), 3.0, 0.9)
    stop_sign('stop', (SIGN_POS[0], SIGN_POS[1], 0), D(180) + D(-8), shape)
    cloud((-15, 120, 50), 2.5); cloud((25, 130, 60), 3)


def pov_oct():
    _street('oct'); camera(*POV_CAM[:2], lens=POV_CAM[2]); render(OUT + 'pov_oct.png')


def pov_sq():
    _street('sq'); camera(*POV_CAM[:2], lens=POV_CAM[2]); render(OUT + 'pov_sq.png')


def street_sq():
    _street('sq'); camera(*STREET_CAM[:2], lens=STREET_CAM[2]); render(OUT + 'street_sq.png')


# ---------------- sprites ----------------
def sprites():
    def setup(res, ortho, camloc, target):
        s = reset(); sky()
        sun((D(50), D(10), D(-40)), 4.0)
        s.render.film_transparent = True
        s.render.resolution_x = res[0]; s.render.resolution_y = res[1]
        camera(camloc, target, ortho=ortho)
    # signs on posts, 400 px/m, 480x1280 => 1.2 m x 3.2 m, ground at bottom
    for nm, shape, back in (('oct_front', 'oct', False), ('sq_front', 'sq', False), ('oct_back', 'oct', True), ('sq_back', 'sq', True)):
        setup((480, 1280), 3.2, (0, -30 if not back else 30, 1.6), (0, 0, 1.6))
        stop_sign('s', (0, 0, 0), 0, shape)
        render(SP + 'sign_' + nm + '.png')
    # sign plates only (no post), 1.2 m square, 400 px/m
    for shape in ('oct', 'sq', 'tri', 'diamond', 'rect', 'circle'):
        setup((480, 480), 1.2, (0, -30, 0), (0, 0, 0))
        if shape in ('oct', 'sq'):
            stop_sign('s', (0, 0, 0), 0, shape, post=False, cz=0.0)
        else:
            info_sign('s', (0, 0, 0), 0, shape, R=0.5)
        render(SP + 'plate_' + shape + '.png')
    # side 60 px/m
    setup((1080, 360), 18.0, (0, -50, 2.6), (0, 0, 2.6))
    pillow_truck()
    render(SP + 'side_ptruck.png')
    # top 36 px/m
    for nm, fn, res in (('car_red', lambda: car('c', (0, 0, 0), 0, (0.7, 0.08, 0.06)), (200, 200)),
                        ('car_blue', lambda: car('c', (0, 0, 0), 0, (0.1, 0.25, 0.7)), (200, 200)),
                        ('car_white', lambda: car('c', (0, 0, 0), 0, (0.85, 0.85, 0.85)), (200, 200)),
                        ('car_green', lambda: car('c', (0, 0, 0), 0, (0.15, 0.5, 0.25)), (200, 200)),
                        ('car_yellow', lambda: car('c', (0, 0, 0), 0, (0.9, 0.7, 0.05)), (200, 200)),
                        ('car_purple', lambda: car('c', (0, 0, 0), 0, (0.4, 0.15, 0.55)), (200, 200))):
        setup(res, res[0] / 36.0, (0, 0, 40), (0, 0.0001, 0))
        fn()
        render(SP + 'top_' + nm + '.png')


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
