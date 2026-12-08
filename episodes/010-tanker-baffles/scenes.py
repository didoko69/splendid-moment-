import sys, math, random, os
sys.path.insert(0, '/home/claude/ep010')
from lib3d import *

OUT = '/home/claude/ep010/renders/'
SP = '/home/claude/ep010/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')

_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
        path = path.replace('.png', '_pv.png')
    _render(path)

SNOW = (0.78, 0.83, 0.9)
WSKY = dict(top=(0.35, 0.55, 0.85), bottom=(0.85, 0.9, 0.97), strength=0.7)


def snow_hill(loc, r, h):
    sphere(r, loc, mat('snowhill', (0.9, 0.93, 0.98), 0.8), scale=(1, 0.6, h / r))


def snowbank(x0, x1, y, h=0.5, w=1.2):
    m = mat('bank', (0.93, 0.95, 1.0), 0.7)
    random.seed(int(x0 * 7 + y))
    x = x0
    while x < x1:
        r = random.uniform(0.8, 1.4)
        sphere(r, (x, y, 0), m, scale=(1.3, w / r * 0.6, h / r))
        x += r * 1.6


# ---------------- depot yard (camera looking across a snowy lot) ----------------
# characters stand at y=-6.5 (screen feet ~1728); trucks are composited as sprites at y=4 and y=9.
SIDE_CAM = ((0.0, -10.5, 3.2), (0.0, 3.0, 0.9), 26)


def yard():
    reset(); sky(**WSKY)
    sun((D(58), 0, D(-35)), 3.6)
    ground(SNOW)
    lot = mat('lot', (0.42, 0.43, 0.46), 0.8)
    plane((80, 18), (0, 4, 0.001), lot)
    line = mat('line', (0.95, 0.85, 0.2), 0.6)
    for x in range(-24, 25, 8):
        box((0.15, 6, 0.01), (x + 4, 6.5, 0.006), line)
    # depot shed
    shed = mat('shed', (0.62, 0.16, 0.12), 0.7)
    box((26, 8, 7), (2, 22, 3.5), shed)
    box((27, 9, 0.5), (2, 22, 7.2), mat('roof', (0.95, 0.96, 1.0), 0.6))
    for x in (-6, 3, 12):
        box((5.5, 0.1, 5), (x, 17.95, 2.5), mat('door', (0.85, 0.86, 0.88), 0.5))
    text('DAIRY CO.', (-6.5, 17.85, 6.0), (0, -1, 0), 1.0, mat('sign', (1, 1, 1), 0.5), font=FONT)
    snowbank(-30, 30, -2.4, 0.35, 0.9)
    random.seed(3)
    for x in range(-34, 36, 5):
        pine((x + random.uniform(-1, 1), 30 + random.uniform(0, 5), 0), random.uniform(5, 8))
    snow_hill((-30, 80, 0), 35, 16)
    snow_hill((25, 90, 0), 40, 20)
    cloud((-15, 120, 45), 2.5); cloud((22, 130, 55), 3)
    camera(*SIDE_CAM[:2], lens=SIDE_CAM[2])
    render(OUT + 'yard.png')


# ---------------- icy hill road, top-down (trucks drive DOWN the screen, -Y) ----------------
# lanes: hero x=-1.85, rival x=+1.85. finish line y=-12. pond y<-15.
def hill_top():
    reset(); sky(**WSKY)
    sun((D(35), 0, D(150)), 3.0)
    ground(SNOW)
    ice = mat('iceroad', (0.26, 0.3, 0.37), 0.15, 0.1)
    plane((7.4, 120), (0, 47, 0.001), ice)
    plane((7.4, 4.0), (0, -12, 0.001), ice)
    plane((7.4, 2.2), (0, -15.1, 0.001), ice)
    line = mat('line', (0.95, 0.95, 0.9), 0.6)
    for i in range(-2, 14):
        box((0.15, 3, 0.01), (0, i * 7 + 1.5, 0.006), line)
    # checkered finish line across the road
    bk = mat('chk_b', (0.05, 0.05, 0.05), 0.6); wt = mat('chk_w', (0.97, 0.97, 0.97), 0.6)
    n = 12
    for i in range(n):
        for j in range(2):
            box((7.4 / n, 0.62, 0.012), (-3.7 + (i + 0.5) * 7.4 / n, -12 + (j - 0.5) * 0.62, 0.007), bk if (i + j) % 2 else wt)
    # frost streaks
    fr = mat('frost', (0.85, 0.9, 0.97), 0.5)
    random.seed(2)
    for k in range(22):
        x = random.uniform(-3.4, 3.4); y = random.uniform(-15, 40)
        box((random.uniform(0.05, 0.15), random.uniform(1, 3.5), 0.005), (x, y, 0.004), fr)
    # frozen pond below the road
    pond = mat('pondice', (0.35, 0.62, 0.85), 0.08, 0.0)
    sphere(1.0, (0, -24, -0.02), pond, scale=(13, 8.5, 0.03))
    sphere(1.0, (-4, -21, 0.0), mat('pondice2', (0.75, 0.9, 0.98), 0.1), scale=(2.5, 1.2, 0.03))
    snowbank(-30, -4.6, -13.6, 0.4, 1.0)
    snowbank(4.6, 30, -13.6, 0.4, 1.0)
    for s in (1, -1):
        m = mat('bank', (0.93, 0.95, 1.0), 0.7)
        for y in range(-12, 40, 2):
            sphere(1.0, (s * 4.4, y, 0), m, scale=(0.7, 1.3, 0.3))
    random.seed(7)
    for s in (1, -1):
        for y in range(-10, 32, 4):
            pine((s * random.uniform(7.5, 13.5), y + random.uniform(-1.5, 1.5), 0), random.uniform(4, 6))
    camera((0, 0, 80), (0, 0.0001, 0), ortho=1920 / 36.0)
    render(OUT + 'hill_top.png')


# ---------------- road side view with finish line and frozen pond ----------------
# road along X (y 0..7.4), trucks in near lane y=1.8 heading +X. finish line at x=0. pond x 2.5..20.
# people stand on the snowy near shore at y=-12.
ROAD_CAM = ((-1.0, -25.0, 6.5), (-1.0, 9.0, 0.0), 28)


def road_side():
    reset(); sky(**WSKY)
    sun((D(55), 0, D(-30)), 3.6)
    ground(SNOW)
    ice = mat('iceroad', (0.26, 0.3, 0.37), 0.15, 0.1)
    plane((60, 7.4), (-28.5, 3.7, 0.001), ice)
    bk = mat('chk_b', (0.05, 0.05, 0.05), 0.6); wt = mat('chk_w', (0.97, 0.97, 0.97), 0.6)
    n = 12
    for i in range(n):
        for j in range(2):
            box((0.5, 7.4 / n, 0.012), (-0.25 + j * 0.5, (i + 0.5) * 7.4 / n, 0.007), bk if (i + j) % 2 else wt)
    line = mat('line', (0.95, 0.95, 0.9), 0.6)
    for i in range(-8, 0):
        box((3, 0.15, 0.01), (i * 6.5 + 1.5, 3.7, 0.006), line)
    pond = mat('pondice', (0.35, 0.62, 0.85), 0.08, 0.0)
    sphere(1.0, (12.5, 3.0, -0.035), mat('pondrim', (0.2, 0.35, 0.5), 0.3), scale=(12.4, 9.4, 0.03))
    sphere(1.0, (12.5, 3.0, -0.02), pond, scale=(12, 9, 0.03))
    sphere(1.0, (14, 6, 0.0), mat('pondice2', (0.75, 0.9, 0.98), 0.1), scale=(3, 1.5, 0.03))
    # finish flag pole
    cyl(0.06, 3.2, (-0.6, -0.8, 1.6), mat('pole', (0.85, 0.85, 0.88), 0.3, 0.8))
    box((0.03, 1.0, 0.7), (-0.6, -1.3, 2.85), mat('flag', (0.9, 0.08, 0.08), 0.5))
    snowbank(-40, -1.5, -1.2, 0.35, 0.9)
    snowbank(-40, 0, 8.8, 0.5, 1.2)
    random.seed(5)
    for x in range(-34, 34, 4):
        pine((x + random.uniform(-1, 1), 16 + random.uniform(0, 6), 0), random.uniform(4.5, 7.5))
    snow_hill((-35, 70, 0), 30, 14)
    snow_hill((18, 85, 0), 38, 18)
    cloud((-15, 120, 45), 2.5); cloud((25, 130, 55), 3)
    camera(*ROAD_CAM[:2], lens=ROAD_CAM[2])
    render(OUT + 'road_side.png')


# ---------------- sprites ----------------
HERO_CAB = (0.12, 0.35, 0.8)
RIVAL_CAB = (0.95, 0.42, 0.05)


def sprites():
    def setup(res, ortho, camloc, target):
        s = reset(); sky(**WSKY)
        sun((D(50), D(10), D(-40)), 3.6)
        s.render.film_transparent = True
        s.render.resolution_x = res[0]; s.render.resolution_y = res[1]
        camera(camloc, target, ortho=ortho)
    # side 60 px/m, front = +X = right. sprite centre = world x 0.1, ground z=0 at 20 px from bottom
    for nm, col in (('hero', HERO_CAB), ('rival', RIVAL_CAB)):
        setup((720, 280), 12.0, (0.1, -50, 280 / 60 / 2 - 20 / 60), (0.1, 0, 280 / 60 / 2 - 20 / 60))
        tanker(nm, (0, 0, 0), 0, col)
        render(SP + 'side_%s.png' % nm)
        # top 36 px/m (front = +X = right)
        setup((420, 120), 420 / 36.0, (0.1, 0, 40), (0.1, 0.0001, 0))
        tanker(nm, (0, 0, 0), 0, col)
        render(SP + 'top_%s.png' % nm)


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
