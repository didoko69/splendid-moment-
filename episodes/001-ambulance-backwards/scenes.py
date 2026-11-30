import sys, math, random
sys.path.insert(0, '/home/claude/amb')
from lib3d import *

OUT = '/home/claude/amb/renders/'
SP = '/home/claude/amb/sprites/'
D = math.radians
RIVAL = (0.95, 0.42, 0.02)
CARCOLS = [(0.85,0.1,0.1),(0.1,0.3,0.8),(0.95,0.75,0.1),(0.15,0.6,0.25),(0.9,0.9,0.92),(0.2,0.2,0.22),(0.6,0.2,0.7)]

def city_backdrop(y0=40, n=14, xspan=80, seed=1):
    random.seed(seed)
    cols = [(0.85, 0.75, 0.6), (0.7, 0.55, 0.45), (0.8, 0.8, 0.82), (0.6, 0.65, 0.75), (0.9, 0.85, 0.7)]
    for i in range(n):
        x = -xspan / 2 + i * xspan / n + random.uniform(-1, 1)
        h = random.uniform(8, 22)
        building((x, y0 + random.uniform(0, 8), 0), (random.uniform(4, 6), 5, h), random.choice(cols))

def yard():
    reset(); sky()
    sun((D(55), 0, D(-35)), 4.5)
    plane((300, 300), (0, 0, 0), mat('lot', (0.16, 0.16, 0.18), 0.85))
    # parking lines
    for x in (-4.2, 0, 4.2):
        box((0.15, 7, 0.01), (x, 1.5, 0.006), mat('line', (0.95, 0.95, 0.9), 0.6))
    h = building((0, 22, 0), (40, 10, 14), (0.92, 0.9, 0.86))
    box((3, 0.3, 1), (0, 16.8, 11.5), mat('amb_red', (0.8, 0.05, 0.05), 0.4))
    box((1, 0.32, 3), (0, 16.79, 11.5), mat('amb_red', (0.8, 0.05, 0.05), 0.4))
    text('HOSPITAL', (0, 16.75, 9.0), (0, -1, 0), 1.6, mat('amb_red', (0.8, 0.05, 0.05), 0.4), font=FONT)
    box((6, 1, 3.2), (0, 16.5, 1.6), glass())
    city_backdrop(60)
    for x in (-14, -10, 10, 14):
        tree((x, 12, 0), 2.5)
    ambulance('hero', (-2.1, 1.5, 0), D(-90), backwards_front=True, lights_on=False)
    ambulance('rival', (2.1, 1.5, 0), D(-90), backwards_front=False, lights_on=False, accent=RIVAL)
    cloud((-15, 120, 40), 2.5); cloud((20, 130, 50), 3)
    camera((0, -13.5, 1.9), (0, 3, 2.9), lens=24)
    render(OUT + 'yard.png')

def garage():
    reset(); sky()
    concrete = mat('conc', (0.42, 0.42, 0.44), 0.8)
    wall = mat('gwall', (0.78, 0.72, 0.6), 0.9)
    plane((40, 40), (0, 0, 0), concrete)
    box((30, 0.3, 9), (0, 9, 4.5), wall)
    box((0.3, 30, 9), (-9, 0, 4.5), wall)
    box((0.3, 30, 9), (9, 0, 4.5), wall)
    box((30, 30, 0.3), (0, 0, 9.1), mat('ceil', (0.6, 0.6, 0.6), 0.9))
    # light panels
    for x in (-4, 4):
        for y in (-4, 4):
            box((2.5, 0.8, 0.1), (x, y, 8.9), mat('lamp', (1, 1, 1), 0.5, emit=(1, 0.97, 0.9), estr=12))
    # shelves + tools on back wall
    sh = mat('shelf', (0.35, 0.25, 0.18), 0.7)
    for z in (1.5, 3.0, 4.5):
        box((5, 0.8, 0.12), (-5, 8.4, z), sh)
        for i in range(6):
            c = random.choice([(0.8, 0.1, 0.1), (0.95, 0.95, 0.95), (0.1, 0.3, 0.8), (0.9, 0.7, 0.1)])
            cyl(0.22, 0.45, (-7 + i * 0.8, 8.4, z + 0.29), mat('can%d' % int(c[0] * 10 + c[2] * 100), c, 0.4))
    box((4, 0.1, 2.5), (5, 8.8, 4.0), mat('pegboard', (0.6, 0.45, 0.3), 0.8))
    # tire stack
    for k in range(3):
        cyl(0.55, 0.35, (6.5, 6.5, 0.2 + k * 0.36), mat('tire', (0.03, 0.03, 0.03), 0.8))
    # paint cans on floor near ambulance
    cyl(0.28, 0.5, (-1.0, -4.2, 0.25), mat('redpaint', (0.85, 0.05, 0.05), 0.3))
    cyl(0.29, 0.02, (-1.0, -4.2, 0.51), mat('redp2', (0.9, 0.05, 0.05), 0.1))
    cyl(0.26, 0.45, (-1.8, -3.6, 0.22), mat('can_w', (0.95, 0.95, 0.95), 0.4))
    ambulance('hero', (1.2, 1.5, 0), D(-90 + 28), backwards_front=True, lights_on=False)
    l = bpy.data.lights.new('fill', 'AREA'); l.energy = 800; l.size = 6
    o = bpy.data.objects.new('fill', l); bpy.context.scene.collection.objects.link(o)
    o.location = (-3, -8, 6); o.rotation_euler = (D(55), 0, D(-20))
    camera((-3.2, -9.5, 1.7), (0.6, 0, 1.9), lens=24)
    render(OUT + 'garage.png')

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

def _jam(n_ahead=True, seed=5, y0=12):
    random.seed(seed)
    lanes = [-5.25, -1.75, 1.75, 5.25]
    for j in range(5):
        for lx in lanes:
            if random.random() < 0.85:
                car('c%d_%s' % (j, lx), (lx + random.uniform(-0.3, 0.3), y0 + j * 7.5 + random.uniform(-1, 1), 0), D(90), random.choice(CARCOLS))

def highway_env():
    ground((0.28, 0.55, 0.2))
    road(600, 14, (0, 0, 0), along='y', lanes=4)
    bar = mat('barrier', (0.75, 0.75, 0.72), 0.8)
    for x in (-7.6, 7.6):
        box((0.5, 600, 0.8), (x, 0, 0.4), bar)
    random.seed(9)
    for i in range(40):
        for side in (-1, 1):
            if random.random() < 0.6:
                tree((side * random.uniform(11, 20), -40 + i * 5, 0), 2.5, random.uniform(0.9, 1.3))
    city_backdrop(260, 18, 160, seed=4)
    cloud((-30, 400, 70), 4); cloud((40, 420, 90), 5)

def hero_shot(which='rival'):
    reset(); sky()
    sun((D(50), 0, D(160)), 4.0)
    highway_env()
    _jam(y0=-42)
    if which == 'rival':
        ambulance('rival', (1.75, 0, 0), D(90), backwards_front=False, lights_on=True, accent=RIVAL)
    else:
        ambulance('hero', (1.75, 0, 0), D(90), backwards_front=True, lights_on=True)
    camera((-1.2, 9.5, 1.1), (1.75, 0, 1.6), lens=26)
    render(OUT + 'shot_%s.png' % which)

def shot_rival(): hero_shot('rival')
def shot_hero(): hero_shot('hero')

def mirror_src(which):
    reset(); sky()
    sun((D(50), 0, D(160)), 4.0)
    highway_env()
    if which == 'rival':
        ambulance('a', (1.75, 0, 0), D(90), backwards_front=False, lights_on=True, accent=RIVAL)
    else:
        ambulance('a', (1.75, 0, 0), D(90), backwards_front=True, lights_on=True)
    s = bpy.context.scene
    s.render.resolution_x = 1200; s.render.resolution_y = 560
    # camera in the car ahead, looking back at the ambulance
    camera((1.9, 9.0, 1.45), (1.75, 0, 1.2), lens=40)
    render(OUT + 'mirror_%s.png' % which)

def mirror_rival(): mirror_src('rival')
def mirror_hero(): mirror_src('hero')

def windshield():
    reset(); sky()
    sun((D(50), 0, D(160)), 4.0)
    highway_env()
    _jam(y0=9, seed=11)
    camera((1.75, 1.5, 1.35), (1.75, 30, 1.0), lens=22)
    render(OUT + 'windshield.png')

def bridge():
    reset(); sky()
    sun((D(45), 0, D(20)), 4.0)
    water = mat('water', (0.08, 0.35, 0.55), 0.08, 0.1)
    plane((2000, 2000), (0, 0, -6), water)
    deck = mat('deck', (0.55, 0.53, 0.5), 0.8)
    box((400, 10, 1.2), (0, 0, 0), deck)
    plane((400, 9), (0, 0, 0.61), mat('asphalt', (0.12, 0.12, 0.13), 0.85))
    for i in range(80):
        box((3, 0.15, 0.01), (-200 + i * 6, 0, 0.62), mat('line', (0.95, 0.95, 0.9), 0.6))
    rail = mat('rail', (0.85, 0.2, 0.15), 0.5)
    for y in (-4.8, 4.8):
        box((400, 0.15, 0.15), (0, y, 1.8), rail)
        box((400, 0.12, 0.12), (0, y, 1.2), rail)
        for i in range(100):
            box((0.15, 0.15, 1.3), (-200 + i * 4, y, 1.25), rail)
    # pillars
    for x in range(-60, 61, 30):
        box((2, 6, 12), (x, 0, -6), deck)
    # towers + cables
    for x in (-25, 25):
        for y in (-5.2, 5.2):
            box((1.0, 1.0, 26), (x, y, 12), rail)
        box((1.0, 11.4, 1.0), (x, 0, 24.5), rail)
    # hills
    hill = mat('hill', (0.2, 0.45, 0.2), 0.9)
    random.seed(2)
    for i in range(12):
        sphere(random.uniform(30, 60), (-200 + i * 35, random.uniform(250, 320), -20), hill, scale=(1.5, 1, 0.55))
    cloud((-30, 300, 60), 4); cloud((50, 320, 80), 5)
    camera((0, -32, 3.0), (0, 0, 4.0), lens=28)
    render(OUT + 'bridge.png')

def fruit_stand(loc):
    root = empty('stand', loc, 0)
    wood = mat('wood', (0.55, 0.35, 0.18), 0.7)
    box((4, 1.8, 0.15), (0, 0, 1.0), wood, root)
    for x in (-1.9, 1.9):
        for y in (-0.8, 0.8):
            box((0.12, 0.12, 2.8), (x, y, 1.4), wood, root)
    for i in range(8):
        c = (0.9, 0.9, 0.9) if i % 2 else (0.85, 0.1, 0.1)
        box((0.5, 2.2, 0.08), (-1.75 + i * 0.5, 0, 2.85), mat('awn%d' % (i % 2), c, 0.7), root, rot=(D(12), 0, 0))
    fruits = [(1.0, 0.5, 0.0), (0.85, 0.05, 0.05), (0.95, 0.85, 0.1), (0.3, 0.7, 0.1)]
    for k, fc in enumerate(fruits):
        cx = -1.5 + k * 1.0
        box((0.9, 1.4, 0.35), (cx, 0, 1.25), wood, root)
        for a in range(3):
            for b in range(4):
                sphere(0.16, (cx - 0.25 + a * 0.25, -0.5 + b * 0.33, 1.55), mat('fruit%d' % k, fc, 0.5), root)
    return root

def street():
    reset(); sky()
    sun((D(50), 0, D(20)), 4.0)
    ground((0.4, 0.4, 0.42))
    road(400, 9, (0, 0, 0), along='x', lanes=2)
    side = mat('sidewalk', (0.7, 0.68, 0.64), 0.8)
    box((400, 4, 0.2), (0, 6.5, 0.1), side)
    box((400, 4, 0.2), (0, -6.5, 0.1), side)
    random.seed(7)
    cols = [(0.85, 0.55, 0.4), (0.9, 0.85, 0.6), (0.6, 0.75, 0.85), (0.8, 0.5, 0.55), (0.75, 0.8, 0.6)]
    x = -60
    while x < 60:
        w = random.uniform(6, 10)
        building((x + w / 2, 13, 0), (w - 0.2, 6, random.uniform(7, 14)), random.choice(cols))
        x += w
    fruit_stand((3.5, 6.2, 0.2))
    for xx in (-14, -4, 12):
        box((0.15, 0.15, 4.5), (xx, 8.0, 2.4), mat('pole', (0.3, 0.3, 0.32), 0.5))
    camera((0, -26, 2.8), (0, 2, 3.0), lens=30)
    render(OUT + 'street.png')

def sprites():
    """top-down and side sprites at fixed px/m"""
    jobs = []
    def setup(res, ortho, camloc, target):
        s = reset()
        sky()
        sun((D(40), D(10), D(-40)), 4.0)
        s.render.film_transparent = True
        s.render.resolution_x = res[0]; s.render.resolution_y = res[1]
        camera(camloc, target, ortho=ortho)
    # top-down: 36 px/m, 360x360 px => 10 m
    for nm, fn in [('amb_hero', lambda: ambulance('a', (0, 0, 0), D(90), True, True)),
                   ('amb_rival', lambda: ambulance('a', (0, 0, 0), D(90), False, True, accent=RIVAL))] + \
                  [('car%d' % i, (lambda c=c: car('c', (0, 0, 0), D(90), c))) for i, c in enumerate(CARCOLS)]:
        setup((360, 360), 10.0, (0, 0, 50), (0, 0, 0))
        bpy.context.scene.camera.rotation_euler = (0, 0, 0)
        fn()
        render(SP + 'top_' + nm + '.png')
    # side sprites: 60 px/m, 900x300 => 15m x 5m ; vehicles drive toward +X (screen right)
    for nm, fn in [('amb_hero', lambda: ambulance('a', (0, 0, 0), 0, True, True)),
                   ('amb_rival', lambda: ambulance('a', (0, 0, 0), 0, False, True, accent=RIVAL)),
                   ('truck', lambda: truck('t', (0, 0, 0), 0))]:
        setup((900, 300), 15.0, (0, -50, 2.2), (0, 0, 2.2))
        fn()
        render(SP + 'side_' + nm + '.png')

if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1))
