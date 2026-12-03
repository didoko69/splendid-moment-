import sys, math, random
sys.path.insert(0, '/home/claude/ep005')
from lib3d import *

OUT = '/home/claude/ep005/renders/'
SP = '/home/claude/ep005/sprites/'
D = math.radians
HERO = (0.12, 0.32, 0.85)
RIVAL = (0.95, 0.42, 0.02)


def lightarea(loc, rot, energy=800, size=6, color=(1, 1, 1)):
    l = bpy.data.lights.new('fill', 'AREA'); l.energy = energy; l.size = size; l.color = color
    o = bpy.data.objects.new('fill', l); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot


# ---------------- cabin, looking down the aisle (camera at the front, passengers face us) ----------------
CABIN_CAM = ((4.6, 0.0, 1.62), (-6.0, 0.0, 1.05), 22)
ROWS = [1.2 - 0.9 * i for i in range(9)]
SEAT_YS = (1.3, 0.82, -0.82, -1.3)


def seat(x, y, m):
    # passengers face +x (toward the camera)
    box((0.5, 0.46, 0.14), (x - 0.02, y, 0.47), m, bevel=0.04)
    box((0.13, 0.46, 0.8), (x - 0.24, y, 0.9), m, rot=(0, D(-8), 0), bevel=0.04)
    box((0.14, 0.32, 0.18), (x - 0.29, y, 1.33), mat('headrest', (0.92, 0.92, 0.95), 0.6), bevel=0.04)
    for dy in (-0.24, 0.24):
        box((0.42, 0.05, 0.08), (x, y + dy, 0.62), mat('armrest', (0.25, 0.25, 0.3), 0.5))
    box((0.08, 0.4, 0.4), (x, y, 0.2), mat('seatleg', (0.4, 0.4, 0.42), 0.4, 0.6))


def cabin(mode='bright'):
    reset()
    if mode == 'bright':
        sky(strength=0.5)
    elif mode == 'dim':
        sky(top=(0.02, 0.03, 0.1), bottom=(0.05, 0.07, 0.18), strength=0.05)
    else:
        sky(top=(0.0, 0.0, 0.02), bottom=(0.01, 0.01, 0.03), strength=0.005)
    wallm = mat('cwall', (0.78, 0.77, 0.74), 0.6)
    carpet = mat('carpet', (0.22, 0.25, 0.38), 0.95)
    blue = mat('seatblue', (0.12, 0.25, 0.6), 0.8)
    X0, X1 = -9.0, 6.0
    L, XC = X1 - X0, (X0 + X1) / 2
    box((L, 4.0, 0.1), (XC, 0, -0.05), carpet)
    for s in (1, -1):
        box((L, 0.1, 1.5), (XC, s * 1.75, 0.75), wallm)
        box((L, 0.1, 0.8), (XC, s * 1.70, 1.65), wallm, rot=(s * D(-12), 0, 0))
        box((L, 0.75, 0.42), (XC, s * 1.42, 2.05), mat('bins', (0.82, 0.82, 0.84), 0.4), bevel=0.05)
        box((L, 0.03, 0.04), (XC, s * 1.04, 1.86), mat('binline', (0.5, 0.5, 0.55), 0.4))
        # floor path lighting strips along the aisle
        pe = {'bright': None, 'dim': None, 'dark': (1.0, 0.78, 0.35)}[mode]
        pm = mat('path_%s' % mode, (0.55, 0.5, 0.4), 0.4, emit=pe, estr=9) if pe else mat('path_off', (0.55, 0.52, 0.45), 0.4)
        for i in range(30):
            box((0.32, 0.06, 0.03), (X1 - 0.4 - i * 0.5, s * 0.52, 0.015), pm)
    box((L, 3.6, 0.1), (XC, 0, 2.35), wallm)
    ce = {'bright': ((1, 0.95, 0.85), 0.5), 'dim': ((0.35, 0.45, 1.0), 0.35), 'dark': None}[mode]
    lm = mat('clight_%s' % mode, (1, 1, 1), 0.5, emit=ce[0], estr=ce[1]) if ce else mat('clight_off', (0.5, 0.5, 0.52), 0.5)
    box((L, 0.5, 0.03), (XC, 0, 2.29), lm)
    # rear galley wall + door
    box((0.1, 4, 2.6), (X0 + 0.5, 0, 1.2), mat('curtain', (0.55, 0.12, 0.15), 0.8))
    # EXIT signs (always lit)
    exm = mat('exit', (1, 0.2, 0.15), 0.4, emit=(1, 0.12, 0.08), estr={'bright': 3, 'dim': 5, 'dark': 7}[mode])
    for ex in (X0 + 0.6,):
        box((0.06, 0.9, 0.32), (ex, 0, 2.05), mat('exitbox', (0.1, 0.1, 0.1), 0.5))
        text('EXIT', (ex + 0.05, 0, 2.05), (1, 0, 0), 0.26, exm, font=FONT)
    # windows
    if mode == 'bright':
        skyem = mat('winsky', (0.3, 0.55, 0.95), 0.3, emit=(0.3, 0.55, 0.95), estr=1.0)
    else:
        skyem = mat('winnight', (0.02, 0.03, 0.08), 0.3, emit=(0.03, 0.05, 0.16), estr=0.6)
    frame = mat('winframe', (0.68, 0.68, 0.7), 0.4)
    for s in (1, -1):
        for i in range(15):
            x = X1 - 0.7 - i * 0.9
            box((0.42, 0.05, 0.54), (x, s * 1.69, 1.08), frame, bevel=0.1)
            box((0.3, 0.05, 0.42), (x, s * 1.665, 1.08), skyem, bevel=0.1)
    for x in ROWS:
        for y in SEAT_YS:
            seat(x, y, blue)
    if mode == 'bright':
        lightarea((0, 0, 2.1), (0, 0, 0), 170, 8.0)
        lightarea((4.0, 0, 2.0), (0, D(-70), 0), 120, 2.0)
    elif mode == 'dim':
        lightarea((0, 0, 2.2), (0, 0, 0), 22, 8.0, (0.55, 0.6, 1.0))
        lightarea((4.0, 0, 2.0), (0, D(-70), 0), 10, 2.0, (0.7, 0.7, 1.0))
    else:
        lightarea((4.0, 0, 2.0), (0, D(-70), 0), 1.2, 2.0, (0.6, 0.6, 1.0))
    camera(*CABIN_CAM[:2], lens=CABIN_CAM[2])
    render(OUT + 'cabin_%s.png' % mode)


def cabin_bright(): cabin('bright')
def cabin_dim(): cabin('dim')
def cabin_dark(): cabin('dark')


# ---------------- hangar (boss / rival / stakes) ----------------
HANGAR_CAM = ((0, -11.0, 1.7), (0, 3, 2.4), 24)


def hangar():
    reset(); sky()
    conc = mat('hconc', (0.36, 0.37, 0.4), 0.6)
    wall = mat('hwall', (0.78, 0.8, 0.82), 0.8)
    plane((120, 120), (0, 20, 0), conc)
    for x in range(-30, 31, 6):
        box((0.12, 60, 0.01), (x, 20, 0.004), mat('hline', (0.9, 0.75, 0.1), 0.6))
    box((0.5, 80, 22), (-26, 20, 11), wall)
    box((0.5, 80, 22), (26, 20, 11), wall)
    box((14, 0.5, 22), (-19, 50, 11), wall)
    box((14, 0.5, 22), (19, 50, 11), wall)
    box((24, 0.5, 6), (0, 50, 19), wall)
    plane((400, 400), (0, 200, -0.02), mat('apron', (0.35, 0.36, 0.38), 0.8))
    box((60, 80, 0.4), (0, 20, 22.2), mat('hroof', (0.5, 0.52, 0.55), 0.7))
    for y in range(-6, 50, 8):
        box((52, 0.5, 0.8), (0, y, 21.4), mat('truss', (0.35, 0.37, 0.4), 0.5, 0.6))
        for x in (-12, 0, 12):
            cyl(0.9, 0.3, (x, y + 4, 20.5), mat('hlamp', (1, 1, 1), 0.5, emit=(1, 0.97, 0.9), estr=10))
    airplane('hplane', (-4.0, 26, 0), D(-140), HERO)
    airplane('rplane', (9.0, 34, 0), D(-120), RIVAL)
    stair = mat('stair', (0.95, 0.75, 0.1), 0.5)
    for i in range(8):
        box((1.6, 0.4, 0.2), (10.5, 12 - i * 0.4, 0.2 + i * 0.35), stair)
    box((1.6, 0.1, 3.0), (11.3, 10.5, 1.5), stair, rot=(D(40), 0, D(90)))
    box((1.2, 1.2, 1.2), (6.5, -1.5, 0.6), mat('crate', (0.6, 0.45, 0.25), 0.8))
    box((1.0, 1.0, 1.0), (7.3, -0.2, 0.5), mat('crate', (0.6, 0.45, 0.25), 0.8))
    # catering trolleys
    for k in range(3):
        box((0.4, 0.8, 1.0), (-6.0 + k * 0.5, -1.0, 0.5), mat('trolley', (0.75, 0.76, 0.8), 0.3, 0.6), bevel=0.03)
    lightarea((0, -9, 7), (D(60), 0, 0), 900, 10)
    lightarea((0, 14, 16), (0, 0, 0), 2500, 20)
    camera(*HANGAR_CAM[:2], lens=HANGAR_CAM[2])
    render(OUT + 'hangar.png')


def night_sky():
    sky(top=(0.005, 0.01, 0.05), bottom=(0.04, 0.06, 0.16), strength=0.12)


def moon(loc, r):
    sphere(r, loc, mat('moon', (1, 1, 0.9), 0.5, emit=(1, 0.97, 0.85), estr=4))


# ---------------- night runway (side view) ----------------
RUNWAY_CAM = ((0, -70, 2.5), (0, 0, 9), 30)


def runway():
    reset(); night_sky()
    sun((D(55), 0, D(20)), 0.35, (0.6, 0.7, 1.0))
    ground((0.05, 0.09, 0.05))
    asphalt = mat('asphalt', (0.12, 0.12, 0.14), 0.85)
    line = mat('line', (0.95, 0.95, 0.9), 0.6, emit=(0.6, 0.6, 0.6), estr=0.4)
    for y0 in (0.0, 28.0):
        plane((900, 45), (0, y0, 0.002), asphalt)
        for i in range(-5, 6):
            box((12, 0.9, 0.01), (i * 25, y0, 0.006), line)
        for s in (1, -1):
            for i in range(-8, 9):
                cyl(0.3, 0.5, (i * 18, y0 + s * 22, 0.25), mat('rlight', (1, 0.9, 0.4), 0.3, emit=(1, 0.8, 0.3), estr=40), verts=8)
    random.seed(4)
    for i in range(9):
        x = -170 + i * 40 + random.uniform(-6, 6)
        h = random.uniform(10, 22)
        building((x, 140, 0), (random.uniform(24, 36), 18, h), (0.2, 0.22, 0.28), win=True, lit=True)
    cyl(3, 45, (60, 120, 22.5), mat('tower', (0.3, 0.3, 0.34), 0.5))
    cyl(7, 6, (60, 120, 48), mat('towerglass', (0.2, 0.35, 0.5), 0.1, emit=(0.4, 0.8, 1.0), estr=2))
    cyl(7.5, 1.2, (60, 120, 51.6), mat('tower', (0.3, 0.3, 0.34), 0.5))
    moon((-120, 600, 210), 16)
    lightarea((0, -40, 30), (D(50), 0, 0), 30000, 60, (0.6, 0.7, 1.0))
    camera(*RUNWAY_CAM[:2], lens=RUNWAY_CAM[2])
    render(OUT + 'runway.png')


# ---------------- night sky, cruising ----------------
HIGH_CAM = ((0, -80, 6), (0, 0, 0), 30)


def sky_high():
    reset(); night_sky()
    sun((D(60), 0, D(30)), 0.5, (0.6, 0.7, 1.0))
    random.seed(9)
    cm = mat('cloudsea', (0.5, 0.55, 0.7), 0.9, emit=(0.35, 0.4, 0.6), estr=0.35)
    for i in range(160):
        x = random.uniform(-260, 260); y = random.uniform(-10, 500)
        r = random.uniform(10, 24)
        sphere(r, (x, y, -48 + random.uniform(-3, 3)), cm, scale=(1.6, 1.0, 0.45))
    moon((110, 500, 120), 18)
    camera(*HIGH_CAM[:2], lens=HIGH_CAM[2])
    render(OUT + 'sky_high.png')


def sprites():
    def setup(res, ortho, camloc, target):
        s = reset()
        night_sky()
        sun((D(50), D(10), D(20)), 1.6, (0.75, 0.82, 1.0))
        s.render.film_transparent = True
        s.render.resolution_x = res[0]; s.render.resolution_y = res[1]
        camera(camloc, target, ortho=ortho)
    # side view 30 px/m, 1140x450 => 38m x 15m; fuselage axis at image centre (570, 225); nose -> +X (right)
    for nm, col in (('hero', HERO), ('rival', RIVAL)):
        for gear in (True, False):
            setup((1140, 450), 38.0, (0, -80, 0), (0, 0, 0))
            airplane('a', (0, 0, -3.0), 0, col, gear=gear)
            render(SP + 'side_%s%s.png' % (nm, '_gear' if gear else ''))


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
