import sys, math, random
sys.path.insert(0, '/home/claude/ep002')
from lib3d import *

OUT = '/home/claude/ep002/renders/'
SP = '/home/claude/ep002/sprites/'
D = math.radians
HERO = (0.12, 0.32, 0.85)
RIVAL = (0.95, 0.42, 0.02)
CARCOLS = [(0.85, 0.1, 0.1), (0.1, 0.3, 0.8), (0.95, 0.75, 0.1), (0.15, 0.6, 0.25), (0.9, 0.9, 0.92), (0.2, 0.2, 0.22), (0.6, 0.2, 0.7)]
CHROME = lambda: mat('chrome', (0.95, 0.95, 0.97), 0.03, 1.0)


def pizza_car(name, loc, rotz, color, mirror='flat', big=1.0):
    """car (front +X local) with roof PIZZA sign and side mirrors; right side = local -Y."""
    root = car(name, loc, rotz, color)
    paint = mat('paint_%s' % name, color, 0.3, 0.2)
    red = mat('signred', (0.85, 0.08, 0.05), 0.4)
    white = mat('signwhite', (0.97, 0.97, 0.95), 0.4)
    box((0.55, 1.0, 0.38), (-0.2, 0, 1.92), red, root, bevel=0.05)
    for s in (1, -1):
        text('PIZZA', (-0.2, s * 0.52, 1.92), (0, s, 0), 0.22, white, root, font=FONT)
    # left mirror: always small flat
    box((0.2, 0.1, 0.18), (0.95, 1.0, 1.2), paint, root, bevel=0.03)
    box((0.03, 0.3, 0.2), (0.85, 1.12, 1.22), paint, root, bevel=0.03)
    # right mirror
    if mirror == 'flat':
        box((0.03, 0.12, 0.04), (0.95, -0.95, 1.12), paint, root)
        box((0.18, 0.08, 0.26), (0.9, -1.07, 1.22), paint, root, bevel=0.03)
        box((0.03, 0.34, 0.24), (0.86, -1.12, 1.22), paint, root, bevel=0.03)
        box((0.01, 0.3, 0.2), (0.845, -1.12, 1.22), CHROME(), root)
    else:
        r = 0.32 * big
        box((0.05, 0.25, 0.05), (0.92, -1.0, 1.15), mat('dark', (0.08, 0.08, 0.09), 0.6), root)
        cyl(r, 0.08, (0.92, -1.1 - r * 0.9, 1.25), mat('rim', (0.08, 0.08, 0.09), 0.5), rot=(0, D(90), 0), parent=root)
        sphere(r * 0.95, (0.88, -1.1 - r * 0.9, 1.25), CHROME(), root, scale=(0.55, 1, 1))
    return root


def city_backdrop(y0=40, n=14, xspan=80, seed=1):
    random.seed(seed)
    cols = [(0.85, 0.75, 0.6), (0.7, 0.55, 0.45), (0.8, 0.8, 0.82), (0.6, 0.65, 0.75), (0.9, 0.85, 0.7)]
    for i in range(n):
        x = -xspan / 2 + i * xspan / n + random.uniform(-1, 1)
        h = random.uniform(8, 22)
        building((x, y0 + random.uniform(0, 8), 0), (random.uniform(4, 6), 5, h), random.choice(cols))


def garage():
    reset(); sky()
    concrete = mat('conc', (0.42, 0.42, 0.44), 0.8)
    wall = mat('gwall', (0.72, 0.78, 0.66), 0.9)
    plane((40, 40), (0, 0, 0), concrete)
    box((30, 0.3, 9), (0, 9, 4.5), wall)
    box((0.3, 30, 9), (-9, 0, 4.5), wall)
    box((0.3, 30, 9), (9, 0, 4.5), wall)
    box((30, 30, 0.3), (0, 0, 9.1), mat('ceil', (0.6, 0.6, 0.6), 0.9))
    for x in (-4, 4):
        for y in (-4, 4):
            box((2.5, 0.8, 0.1), (x, y, 8.9), mat('lamp', (1, 1, 1), 0.5, emit=(1, 0.97, 0.9), estr=12))
    sh = mat('shelf', (0.35, 0.25, 0.18), 0.7)
    random.seed(4)
    for z in (1.5, 3.0, 4.5):
        box((5, 0.8, 0.12), (-5, 8.4, z), sh)
        for i in range(6):
            c = random.choice([(0.8, 0.1, 0.1), (0.95, 0.95, 0.95), (0.1, 0.3, 0.8), (0.9, 0.7, 0.1)])
            cyl(0.22, 0.45, (-7 + i * 0.8, 8.4, z + 0.29), mat('can%d' % int(c[0] * 10 + c[2] * 100), c, 0.4))
    box((4, 0.1, 2.5), (4, 8.8, 4.0), mat('pegboard', (0.6, 0.45, 0.3), 0.8))
    for k in range(3):
        cyl(0.55, 0.35, (6.5, 6.5, 0.2 + k * 0.36), mat('tire', (0.03, 0.03, 0.03), 0.8))
    # the old flat mirror tossed on the floor + toolbox
    box((0.34, 0.1, 0.24), (-0.6, -3.2, 0.05), mat('paint_hero', HERO, 0.3, 0.2), rot=(D(90), 0, D(30)))
    box((1.0, 0.5, 0.5), (-2.2, -2.2, 0.25), mat('toolbox', (0.85, 0.1, 0.1), 0.4), bevel=0.04)
    pizza_car('hero', (1.0, 1.5, 0), D(25), HERO, mirror='curved', big=1.25)
    l = bpy.data.lights.new('fill', 'AREA'); l.energy = 800; l.size = 6
    o = bpy.data.objects.new('fill', l); bpy.context.scene.collection.objects.link(o)
    o.location = (-3, -8, 6); o.rotation_euler = (D(55), 0, D(-20))
    camera(*GARAGE_CAM[:2], lens=GARAGE_CAM[2])
    render(OUT + 'garage.png')

GARAGE_CAM = ((-2.6, -7.5, 1.6), (1.2, 0.2, 1.3), 26)


def yard():
    reset(); sky()
    sun((D(55), 0, D(-35)), 4.5)
    plane((300, 300), (0, 0, 0), mat('lot', (0.16, 0.16, 0.18), 0.85))
    for x in (-4.2, 0, 4.2):
        box((0.15, 7, 0.01), (x, 1.5, 0.006), mat('line', (0.95, 0.95, 0.9), 0.6))
    building((0, 22, 0), (40, 10, 12), (0.95, 0.88, 0.72))
    red = mat('signred', (0.85, 0.08, 0.05), 0.4)
    box((16, 0.4, 2.6), (0, 16.8, 9.6), red, bevel=0.1)
    text('PIZZA PALACE', (0, 16.55, 9.6), (0, -1, 0), 1.7, mat('signwhite', (0.97, 0.97, 0.95), 0.4), font=FONT)
    # striped awning
    for i in range(20):
        c = (0.95, 0.95, 0.92) if i % 2 else (0.15, 0.55, 0.2)
        box((1.0, 2.0, 0.08), (-9.5 + i * 1.0, 16.0, 6.6), mat('awn%d' % (i % 2), c, 0.7), rot=(D(-18), 0, 0))
    box((6, 1, 3.2), (0, 16.5, 1.6), glass())
    for x in (-12, 12):
        box((5, 0.6, 2.6), (x, 16.6, 2.6), glass())
    city_backdrop(60)
    for x in (-15, 15):
        tree((x, 12, 0), 2.5)
    pizza_car('hero', (-2.1, 1.5, 0), D(-90), HERO, mirror='curved', big=1.3)
    pizza_car('rival', (2.1, 1.5, 0), D(-90), RIVAL, mirror='flat')
    cloud((-15, 120, 40), 2.5); cloud((20, 130, 50), 3)
    camera((0, -12.5, 1.9), (0, 3, 2.6), lens=24)
    render(OUT + 'yard.png')


def highway_top():
    reset(); sky()
    sun((D(35), D(10), D(-40)), 4.0)
    ground((0.28, 0.55, 0.2))
    road(400, 14, (0, 0, 0), along='y', lanes=4)
    bar = mat('barrier', (0.75, 0.75, 0.72), 0.8)
    for x in (-7.6, 7.6):
        box((0.5, 400, 0.8), (x, 0, 0.4), bar)
    random.seed(3)
    for i in range(30):
        for side in (-1, 1):
            if random.random() < 0.6:
                tree((side * random.uniform(10, 16), -60 + i * 4 + random.uniform(-1, 1), 0), 2.5, random.uniform(0.8, 1.2))
    camera((0, 0, 100), (0, 0, 0), ortho=53.33)
    render(OUT + 'highway_top.png')


def highway_env(L=600):
    ground((0.28, 0.55, 0.2))
    road(L, 14, (0, 0, 0), along='y', lanes=4)
    bar = mat('barrier', (0.75, 0.75, 0.72), 0.8)
    for x in (-7.6, 7.6):
        box((0.5, L, 0.8), (x, 0, 0.4), bar)
    random.seed(9)
    for i in range(80):
        for side in (-1, 1):
            if random.random() < 0.6:
                tree((side * random.uniform(11, 20), -200 + i * 5, 0), 2.5, random.uniform(0.9, 1.3))
    city_backdrop(260, 18, 160, seed=4)
    city_backdrop(-260, 18, 160, seed=6)
    cloud((-30, 400, 70), 4); cloud((40, 420, 90), 5)
    cloud((-30, -400, 70), 4); cloud((40, -420, 90), 5)


def highway_side():
    """side view of highway, road along X, vehicles drive +X, camera at -Y"""
    reset(); sky()
    sun((D(50), 0, D(20)), 4.0)
    ground((0.28, 0.55, 0.2))
    road(400, 14, (0, 0, 0), along='x', lanes=4)
    bar = mat('barrier', (0.75, 0.75, 0.72), 0.8)
    box((400, 0.5, 0.8), (0, 7.6, 0.4), bar)
    random.seed(12)
    for i in range(50):
        if random.random() < 0.7:
            tree((-100 + i * 4 + random.uniform(-1, 1), random.uniform(11, 18), 0), 2.5, random.uniform(0.9, 1.3))
    city_backdrop(70, 20, 160, seed=3)
    cloud((-20, 150, 40), 3); cloud((25, 160, 55), 3.5)
    camera(*HS_CAM[:2], lens=HS_CAM[2])
    render(OUT + 'highway_side.png')

HS_CAM = ((0, -24, 2.6), (0, 2, 2.2), 30)


def windshield():
    reset(); sky()
    sun((D(50), 0, D(160)), 4.0)
    highway_env()
    random.seed(11)
    lanes = [-5.25, -1.75, 1.75, 5.25]
    for j in range(5):
        for lx in lanes:
            if random.random() < 0.7:
                car('c%d_%s' % (j, lx), (lx + random.uniform(-0.3, 0.3), 14 + j * 9 + random.uniform(-1, 1), 0), D(90), random.choice(CARCOLS))
    camera((1.75, 1.5, 1.35), (1.75, 30, 1.0), lens=22)
    render(OUT + 'windshield.png')


def mirror_src(own, color, other, lens, out, own_mirror):
    reset(); sky()
    sun((D(50), 0, D(160)), 4.0)
    highway_env()
    pizza_car('own', (1.75, 0, 0), D(90), color, mirror=own_mirror)
    if other == 'car':
        car('blind', (5.25, -2.6, 0), D(90), (0.85, 0.1, 0.1))
    else:
        truck('blind', (5.25, -0.6, 0), D(90), (0.15, 0.35, 0.7))
    # traffic further back
    car('b1', (1.75, -26, 0), D(90), (0.95, 0.75, 0.1))
    car('b2', (-1.75, -34, 0), D(90), (0.15, 0.6, 0.25))
    car('b3', (5.25, -60, 0), D(90), (0.9, 0.9, 0.92))
    car('b4', (-5.25, -48, 0), D(90), (0.6, 0.2, 0.7))
    s = bpy.context.scene
    s.render.resolution_x = 1200; s.render.resolution_y = 860
    # mirror location on right side: local (0.88, -1.4) -> world (1.75+1.4, 0.88)
    camera((3.2, 0.7, 1.3), (2.9, -30, 1.0), lens=lens)
    render(OUT + out)

def src_hero_wide(): mirror_src('hero', HERO, 'car', 11, 'src_hero_wide.png', 'curved')
def src_hero_flat(): mirror_src('hero', HERO, 'car', 42, 'src_hero_flat.png', 'curved')
def src_rival_flat(): mirror_src('rival', RIVAL, 'truck', 42, 'src_rival_flat.png', 'flat')
def src_rival_wide(): mirror_src('rival', RIVAL, 'truck', 11, 'src_rival_wide.png', 'flat')


def pond():
    reset(); sky()
    sun((D(50), 0, D(25)), 4.2)
    ground((0.3, 0.58, 0.22))
    # raised road at the back (the ramp)
    emb = mat('emb', (0.27, 0.5, 0.2), 0.9)
    box((400, 10, 3), (0, 15, 1.5), emb)
    box((400, 3, 3), (0, 9.5, 1.0), emb, rot=(D(-30), 0, 0))
    plane((400, 9), (0, 15, 3.01), mat('asphalt', (0.12, 0.12, 0.13), 0.85))
    rail = mat('rail', (0.75, 0.75, 0.72), 0.5)
    box((400, 0.15, 0.3), (0, 10.6, 3.7), rail)
    for i in range(100):
        if not (-9 < -200 + i * 4 < -3):
            box((0.15, 0.15, 0.8), (-200 + i * 4, 10.6, 3.4), rail)
    # broken rail piece
    # exit sign
    gs = mat('exitgreen', (0.05, 0.45, 0.2), 0.5)
    for x in (-13.5, -9.5):
        box((0.2, 0.2, 6), (x, 11.5, 6), mat('pole', (0.5, 0.5, 0.52), 0.5))
    box((5, 0.2, 1.8), (-11.5, 11.3, 8.2), gs, bevel=0.05)
    text('EXIT', (-11.5, 11.18, 8.2), (0, -1, 0), 1.1, mat('signwhite', (0.97, 0.97, 0.95), 0.4), font=FONT)
    # pond
    water = mat('water', (0.08, 0.35, 0.5), 0.05, 0.1)
    mud = mat('mud', (0.4, 0.3, 0.18), 0.9)
    cyl(6.3, 0.1, (3, 1, 0.0), mud, verts=64)
    o = cyl(5.8, 0.1, (3, 1, 0.03), water, verts=64)
    random.seed(5)
    for i in range(30):
        a = random.uniform(0, 2 * math.pi)
        x, y = 3 + math.cos(a) * 6.1, 1 + math.sin(a) * 6.1
        if y < -3: continue
        cyl(0.05, random.uniform(0.8, 1.6), (x, y, 0.5), mat('reed', (0.3, 0.45, 0.15), 0.8))
    # lily pads
    for i in range(6):
        cyl(0.4, 0.02, (random.uniform(0, 6), random.uniform(-1, 4), 0.09), mat('lily', (0.2, 0.55, 0.2), 0.6))
    for x in (-16, -12, 14, 18):
        tree((x, 3 + random.uniform(-2, 2), 0), 2.8, 1.2)
    cloud((-20, 150, 40), 3); cloud((25, 160, 55), 3.5)
    camera(*POND_CAM[:2], lens=POND_CAM[2])
    render(OUT + 'pond.png')

POND_CAM = ((0, -20, 4.0), (0, 4, 2.0), 30)


def sprites():
    def setup(res, ortho, camloc, target):
        s = reset()
        sky()
        sun((D(40), D(10), D(-40)), 4.0)
        s.render.film_transparent = True
        s.render.resolution_x = res[0]; s.render.resolution_y = res[1]
        camera(camloc, target, ortho=ortho)
    # top-down 36 px/m; cars face +Y (screen up)
    tops = [('hero', lambda: pizza_car('a', (0, 0, 0), D(90), HERO, 'curved', 1.3)),
            ('rival', lambda: pizza_car('a', (0, 0, 0), D(90), RIVAL, 'flat'))] + \
           [('car%d' % i, (lambda c=c: car('c', (0, 0, 0), D(90), c))) for i, c in enumerate(CARCOLS)]
    for nm, fn in tops:
        setup((360, 360), 10.0, (0, 0, 50), (0, 0, 0))
        bpy.context.scene.camera.rotation_euler = (0, 0, 0)
        fn()
        render(SP + 'top_' + nm + '.png')
    setup((432, 432), 12.0, (0, 0, 50), (0, 0, 0))
    bpy.context.scene.camera.rotation_euler = (0, 0, 0)
    truck('t', (0.4, 0, 0), D(90))
    render(SP + 'top_truck.png')
    # side 60 px/m, 900x300 => 15m x 5m; vehicles drive toward +X; ground origin at px (450, 282)
    for nm, fn in [('hero', lambda: pizza_car('a', (0, 0, 0), 0, HERO, 'curved', 1.3)),
                   ('rival', lambda: pizza_car('a', (0, 0, 0), 0, RIVAL, 'flat')),
                   ('truck', lambda: truck('t', (0, 0, 0), 0))]:
        setup((900, 300), 15.0, (0, -50, 2.2), (0, 0, 2.2))
        fn()
        render(SP + 'side_' + nm + '.png')


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
