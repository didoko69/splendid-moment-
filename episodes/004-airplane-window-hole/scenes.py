import sys, math, random
sys.path.insert(0, '/home/claude/ep004')
from lib3d import *

OUT = '/home/claude/ep004/renders/'
SP = '/home/claude/ep004/sprites/'
D = math.radians
HERO = (0.12, 0.32, 0.85)
RIVAL = (0.95, 0.42, 0.02)


def lightarea(loc, rot, energy=800, size=6):
    l = bpy.data.lights.new('fill', 'AREA'); l.energy = energy; l.size = size
    o = bpy.data.objects.new('fill', l); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot


def window_part(loc, rotz=0.0):
    """loose cabin window on a little stand: frame + clear pane, faces local -Y."""
    root = empty('winpart', loc, rotz)
    frame = mat('wframe', (0.6, 0.62, 0.66), 0.4)
    pane = mat('wpane', (0.55, 0.78, 0.95), 0.05, 0.1)
    box((0.62, 0.08, 0.85), (0, 0, 0.55), frame, root, bevel=0.2)
    box((0.46, 0.1, 0.68), (0, 0, 0.55), pane, root, bevel=0.17)
    box((0.5, 0.3, 0.08), (0, 0, 0.1), mat('dark', (0.08, 0.08, 0.09), 0.6), root)
    return root


# ---------------- hangar (drill / boss / rival / stakes) ----------------
HANGAR_CAM = ((0, -11.0, 1.7), (0, 3, 2.4), 24)
BENCH = (-1.5, -4.2)          # bench centre (x, y); top at z=0.9
WINPART = (-1.5, -4.3, 0.9)


def hangar():
    reset(); sky()
    conc = mat('hconc', (0.36, 0.37, 0.4), 0.6)
    wall = mat('hwall', (0.78, 0.8, 0.82), 0.8)
    plane((120, 120), (0, 20, 0), conc)
    for x in range(-30, 31, 6):
        box((0.12, 60, 0.01), (x, 20, 0.004), mat('hline', (0.9, 0.75, 0.1), 0.6))
    box((0.5, 80, 22), (-26, 20, 11), wall)
    box((0.5, 80, 22), (26, 20, 11), wall)
    # back wall with huge open door (sky visible)
    box((14, 0.5, 22), (-19, 50, 11), wall)
    box((14, 0.5, 22), (19, 50, 11), wall)
    box((24, 0.5, 6), (0, 50, 19), wall)
    plane((400, 400), (0, 200, -0.02), mat('apron', (0.35, 0.36, 0.38), 0.8))
    # roof trusses + lamps
    box((60, 80, 0.4), (0, 20, 22.2), mat('hroof', (0.5, 0.52, 0.55), 0.7))
    for y in range(-6, 50, 8):
        box((52, 0.5, 0.8), (0, y, 21.4), mat('truss', (0.35, 0.37, 0.4), 0.5, 0.6))
        for x in (-12, 0, 12):
            cyl(0.9, 0.3, (x, y + 4, 20.5), mat('hlamp', (1, 1, 1), 0.5, emit=(1, 0.97, 0.9), estr=10))
    airplane('hplane', (3.0, 24, 0), D(-140), HERO)
    # tool carts / stairs
    stair = mat('stair', (0.95, 0.75, 0.1), 0.5)
    for i in range(8):
        box((1.6, 0.4, 0.2), (10.5, 12 - i * 0.4, 0.2 + i * 0.35), stair)
    box((1.6, 0.1, 3.0), (11.3, 10.5, 1.5), stair, rot=(D(40), 0, D(90)))
    # workbench with the window part
    wood = mat('bench', (0.45, 0.3, 0.18), 0.7)
    box((2.6, 1.1, 0.1), (BENCH[0], BENCH[1], 0.85), wood)
    for dx in (-1.2, 1.2):
        for dy in (-0.45, 0.45):
            box((0.1, 0.1, 0.85), (BENCH[0] + dx, BENCH[1] + dy, 0.42), wood)
    window_part(WINPART, 0)
    # spare window parts stacked on a shelf + crates
    for k in range(3):
        window_part((-5.6 + k * 0.7, 2.0, 0.0), D(10))
    box((1.2, 1.2, 1.2), (6.5, -1.5, 0.6), mat('crate', (0.6, 0.45, 0.25), 0.8))
    box((1.0, 1.0, 1.0), (7.3, -0.2, 0.5), mat('crate', (0.6, 0.45, 0.25), 0.8))
    box((1.0, 0.5, 0.5), (-5.0, -3.0, 0.25), mat('toolbox', (0.85, 0.1, 0.1), 0.4), bevel=0.04)
    lightarea((0, -9, 7), (D(60), 0, 0), 900, 10)
    lightarea((0, 14, 16), (0, 0, 0), 2500, 20)
    camera(*HANGAR_CAM[:2], lens=HANGAR_CAM[2])
    render(OUT + 'hangar.png')


# ---------------- runway (side view) ----------------
RUNWAY_CAM = ((0, -70, 2.5), (0, 0, 9), 30)


def runway():
    reset(); sky()
    sun((D(50), 0, D(20)), 4.0)
    ground((0.32, 0.56, 0.22))
    asphalt = mat('asphalt', (0.2, 0.2, 0.22), 0.85)
    line = mat('line', (0.95, 0.95, 0.9), 0.6)
    for y0 in (0.0, 28.0):
        plane((900, 45), (0, y0, 0.002), asphalt)
        for i in range(-5, 6):
            box((12, 0.9, 0.01), (i * 25, y0, 0.006), line)
        for s in (1, -1):
            for i in range(-5, 6):
                cyl(0.25, 0.4, (i * 30, y0 + s * 22, 0.2), mat('rlight', (1, 0.9, 0.4), 0.3, emit=(1, 0.85, 0.3), estr=4), verts=8)
    random.seed(4)
    for i in range(9):
        x = -170 + i * 40 + random.uniform(-6, 6)
        h = random.uniform(10, 22)
        building((x, 140, 0), (random.uniform(24, 36), 18, h), random.choice([(0.82, 0.84, 0.88), (0.7, 0.75, 0.82), (0.9, 0.88, 0.82)]), win=False)
    # control tower
    cyl(3, 45, (60, 120, 22.5), mat('tower', (0.88, 0.88, 0.9), 0.5))
    cyl(7, 6, (60, 120, 48), mat('towerglass', (0.2, 0.35, 0.5), 0.1, 0.4))
    cyl(7.5, 1.2, (60, 120, 51.6), mat('tower', (0.88, 0.88, 0.9), 0.5))
    for x in range(-160, 160, 18):
        tree((x + random.uniform(-4, 4), 100 + random.uniform(-6, 6), 0), 4, 1.6)
    for i in range(6):
        cloud((-200 + i * 80, 400, 90 + random.uniform(-10, 20)), 5)
    camera(*RUNWAY_CAM[:2], lens=RUNWAY_CAM[2])
    render(OUT + 'runway.png')


# ---------------- high altitude ----------------
HIGH_CAM = ((0, -80, 6), (0, 0, 0), 30)


def sky_high():
    reset()
    sky(top=(0.03, 0.12, 0.45), bottom=(0.45, 0.7, 0.95), strength=0.7)
    sun((D(60), 0, D(30)), 4.5)
    random.seed(9)
    cm = mat('cloudsea', (1, 1, 1), 0.9, emit=(1, 1, 1), estr=0.35)
    for i in range(160):
        x = random.uniform(-260, 260); y = random.uniform(-10, 500)
        r = random.uniform(10, 24)
        sphere(r, (x, y, -48 + random.uniform(-3, 3)), cm, scale=(1.6, 1.0, 0.45))
    for i in range(5):
        cloud((-150 + i * 75, 380, 70 + random.uniform(-10, 10)), 4)
    camera(*HIGH_CAM[:2], lens=HIGH_CAM[2])
    render(OUT + 'sky_high.png')


# ---------------- cabin interior ----------------
CABIN_CAM = ((2.3, -0.25, 1.45), (-0.1, 1.45, 1.0), 24)
WIN_Y = 1.72
WIN_XS = [0.15 - 0.85 * i for i in range(9)]
WIN_Z = 1.08
WIN_W, WIN_H = 0.3, 0.42
ROWS = [0.0 - 0.85 * i for i in range(9)]


def seat(x, y, m):
    box((0.5, 0.46, 0.14), (x + 0.02, y, 0.47), m, bevel=0.04)
    box((0.13, 0.46, 0.8), (x - 0.24, y, 0.9), m, rot=(0, D(-8), 0), bevel=0.04)
    box((0.14, 0.32, 0.18), (x - 0.29, y, 1.33), mat('headrest', (0.92, 0.92, 0.95), 0.6), bevel=0.04)
    for dy in (-0.24, 0.24):
        box((0.42, 0.05, 0.08), (x, y + dy, 0.62), mat('armrest', (0.25, 0.25, 0.3), 0.5))
    box((0.08, 0.4, 0.4), (x, y, 0.2), mat('seatleg', (0.4, 0.4, 0.42), 0.4, 0.6))


def cabin():
    reset(); sky()
    wallm = mat('cwall', (0.78, 0.77, 0.74), 0.6)
    carpet = mat('carpet', (0.22, 0.25, 0.38), 0.95)
    blue = mat('seatblue', (0.12, 0.25, 0.6), 0.8)
    box((14, 4.0, 0.1), (-3, 0, -0.05), carpet)
    for s in (1, -1):
        box((14, 0.1, 1.5), (-3, s * (WIN_Y + 0.07), 0.75), wallm)
        box((14, 0.1, 0.8), (-3, s * (WIN_Y + 0.02), 1.65), wallm, rot=(s * D(-12), 0, 0))
        # overhead bins
        box((14, 0.75, 0.42), (-3, s * 1.42, 2.05), mat('bins', (0.82, 0.82, 0.84), 0.4), bevel=0.05)
        box((14, 0.03, 0.04), (-3, s * 1.04, 1.86), mat('binline', (0.5, 0.5, 0.55), 0.4))
    box((14, 3.6, 0.1), (-3, 0, 2.35), wallm)
    box((14, 0.5, 0.03), (-3, 0, 2.29), mat('clight', (1, 1, 1), 0.5, emit=(1, 0.95, 0.85), estr=1.2))
    box((0.1, 4, 2.6), (-8.5, 0, 1.2), mat('curtain', (0.55, 0.12, 0.15), 0.8))
    # windows (glow of the sky) + frames
    skyem = mat('winsky', (0.3, 0.55, 0.95), 0.3, emit=(0.3, 0.55, 0.95), estr=1.0)
    frame = mat('winframe', (0.68, 0.68, 0.7), 0.4)
    for x in WIN_XS:
        box((WIN_W + 0.12, 0.05, WIN_H + 0.12), (x, WIN_Y + 0.0, WIN_Z), frame, bevel=0.1)
        box((WIN_W, 0.05, WIN_H), (x, WIN_Y - 0.02, WIN_Z), skyem, bevel=0.1)
        box((WIN_W + 0.04, 0.06, 0.1), (x, WIN_Y - 0.03, WIN_Z + WIN_H / 2 + 0.03), mat('shade', (0.85, 0.85, 0.85), 0.5), bevel=0.02)
    for x in ROWS:
        for y in (1.3, 0.82, -0.82, -1.3):
            seat(x, y, blue)
    lightarea((1.0, 0.2, 2.1), (0, 0, 0), 45, 2.0)
    lightarea((-3, 0, 2.2), (0, 0, 0), 80, 5.0)
    lightarea((3.2, -0.3, 1.4), (0, D(-80), 0), 20, 1.5)
    camera(*CABIN_CAM[:2], lens=CABIN_CAM[2])
    render(OUT + 'cabin.png')


def sprites():
    def setup(res, ortho, camloc, target):
        s = reset()
        sky()
        sun((D(50), D(10), D(20)), 4.0)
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
