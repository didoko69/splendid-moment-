import sys, math, random, os
sys.path.insert(0, '/home/claude/ep012')
from lib3d import *

OUT = '/home/claude/ep012/renders/'
SP = '/home/claude/ep012/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')

_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
        path = path.replace('.png', '_pv.png')
    _render(path)


RC = 0.6        # round cover radius (m)
SQ = 1.12       # square cover side (m)
ROUND_X, SQUARE_X = -2.4, 2.4
COVER_Y = -1.3

def iron(): return mat('iron', (0.2, 0.2, 0.21), 0.55, 0.85)
def iron_hi(): return mat('iron_hi', (0.34, 0.34, 0.36), 0.45, 0.9)
def frame_m(): return mat('frame', (0.27, 0.27, 0.28), 0.6, 0.6)
def dark(): return mat('hole', (0.0, 0.0, 0.0), 1.0)


def round_cover(x, y, z=0.0):
    cyl(RC, 0.05, (x, y, z + 0.025), iron(), verts=64)
    # concentric rings + radial ribs
    for r in (RC * 0.88, RC * 0.6):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.012, major_segments=64, minor_segments=8,
                                         location=(x, y, z + 0.05))
        o = bpy.context.active_object; o.data.materials.append(iron_hi())
    random.seed(2)
    for ring_r, n in ((RC * 0.76, 24), (RC * 0.44, 12)):
        for k in range(n):
            a = 2 * math.pi * k / n
            box((0.05, 0.05, 0.02), (x + math.cos(a) * ring_r, y + math.sin(a) * ring_r, z + 0.055), iron_hi(),
                rot=(0, 0, a + D(45)), bevel=0.008)
    text('SEWER', (x, y, z + 0.052), (0, 0, 1), RC * 0.26, iron_hi(), font=FONT, extrude=0.008)


def square_cover(x, y, z=0.0):
    box((SQ, SQ, 0.05), (x, y, z + 0.025), iron(), bevel=0.01)
    n = 7
    for i in range(n):
        for j in range(n):
            px = x - SQ * 0.4 + i * SQ * 0.8 / (n - 1); py = y - SQ * 0.4 + j * SQ * 0.8 / (n - 1)
            box((0.06, 0.06, 0.02), (px, py, z + 0.055), iron_hi(), rot=(0, 0, D(45)), bevel=0.008)
    box((SQ * 0.92, 0.02, 0.02), (x, y + SQ * 0.46, z + 0.05), iron_hi())
    box((SQ * 0.92, 0.02, 0.02), (x, y - SQ * 0.46, z + 0.05), iron_hi())


def round_hole(x, y, covered):
    # frame ring flush with the road, lip inside, black shaft
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=RC + 0.12, fill_type='NGON', location=(x, y, 0.004))
    o = bpy.context.active_object; o.data.materials.append(frame_m())
    if not covered:
        bpy.ops.mesh.primitive_circle_add(vertices=64, radius=RC + 0.01, fill_type='NGON', location=(x, y, 0.006))
        o = bpy.context.active_object; o.data.materials.append(mat('lip', (0.26, 0.26, 0.27), 0.7, 0.5))
        bpy.ops.mesh.primitive_circle_add(vertices=64, radius=RC - 0.07, fill_type='NGON', location=(x, y, 0.008))
        o = bpy.context.active_object; o.data.materials.append(dark())
    else:
        round_cover(x, y, -0.04)


def square_hole(x, y, covered):
    box((SQ + 0.24, SQ + 0.24, 0.008), (x, y, 0.0), frame_m())
    if not covered:
        box((SQ + 0.02, SQ + 0.02, 0.006), (x, y, 0.004), mat('lip', (0.26, 0.26, 0.27), 0.7, 0.5))
        box((SQ - 0.14, SQ - 0.14, 0.006), (x, y, 0.008), dark())
    else:
        square_cover(x, y, -0.04)


# ---------------- close-up of the round cover (frame 1) ----------------
COVER_CAM = ((0.0, -1.75, 1.6), (0.0, 0.1, 0.0), 30)

def asphalt_patch():
    asp = mat('asphalt2', (0.13, 0.13, 0.14), 0.9)
    plane((40, 40), (0, 0, 0), asp)
    random.seed(5)
    grit = [mat('grit%d' % k, (g, g, g * 1.03), 0.9) for k, g in enumerate((0.08, 0.2, 0.26))]
    for k in range(700):
        x, y = random.uniform(-1.6, 1.6), random.uniform(-0.9, 2.5)
        if math.hypot(x, y) < RC + 0.14: continue
        box((random.uniform(0.01, 0.03),) * 2 + (0.006,), (x, y, 0.002), random.choice(grit), rot=(0, 0, random.uniform(0, 3)))
    # painted lane line behind + curb at the top of frame


def cover_close():
    reset()
    sky((0.35, 0.6, 0.95), (0.85, 0.92, 1.0), 0.8)
    sun((D(38), D(-15), D(30)), 3.6)
    asphalt_patch()
    round_hole(0, 0, True)
    # street background (soft)
    box((40, 0.3, 0.15), (0, 4.0, 0.075), mat('curb', (0.65, 0.65, 0.65), 0.6))
    plane((40, 4), (0, 6.2, 0.15), mat('sidewalk', (0.72, 0.7, 0.66), 0.8))
    cols = [(0.85, 0.55, 0.4), (0.95, 0.85, 0.6), (0.6, 0.75, 0.85)]
    for i, x in enumerate((-9, 0, 9)):
        building((x, 12, 0), (8.5, 5, 9), cols[i])
    random.seed(4)
    for x in (-4.5, 4.5):
        tree((x, 8.3, 0), 3.5)
    camera(*COVER_CAM[:2], lens=COVER_CAM[2])
    cam = bpy.context.scene.camera.data
    cam.dof.use_dof = True; cam.dof.focus_distance = 2.4; cam.dof.aperture_fstop = 2.0
    render(OUT + 'cover_close.png')


# ---------------- street (both manholes in the road) ----------------
# camera looks across the road; characters stand on the near sidewalk (y ~ -6.3)
STREET_CAM = ((0.0, -11.5, 6.0), (0.0, 0.6, 0.0), 30)

def street(name, rnd_cov, sq_cov):
    reset()
    sky(); sun((D(50), 0, D(-30)), 3.6)
    ground((0.3, 0.55, 0.2))
    road(80, 8, (0, 0, 0), along='x')
    curb = mat('curb', (0.65, 0.65, 0.65), 0.6)
    walk = mat('sidewalk', (0.74, 0.72, 0.68), 0.8)
    for sy in (-1, 1):
        box((80, 0.3, 0.15), (0, sy * 4.15, 0.075), curb)
        plane((80, 5), (0, sy * 6.8, 0.15), walk)
        for x in range(-40, 41, 2):
            box((0.04, 5, 0.005), (x, sy * 6.8, 0.153), mat('joint', (0.4, 0.4, 0.4), 0.8))
    round_hole(ROUND_X, COVER_Y, rnd_cov)
    square_hole(SQUARE_X, COVER_Y, sq_cov)
    cols = [(0.85, 0.55, 0.4), (0.95, 0.85, 0.6), (0.6, 0.75, 0.85), (0.9, 0.7, 0.75)]
    for i, x in enumerate(range(-24, 25, 12)):
        building((x, 14, 0), (10.5, 6, 7 + (i % 2) * 3), cols[i % 4])
    random.seed(4)
    for x in (-9, -3.5, 3.5, 9):
        tree((x, 9.6, 0), random.uniform(3.2, 3.9))
    cloud((-15, 80, 30), 2.2); cloud((18, 90, 35), 2.6)
    camera(*STREET_CAM[:2], lens=STREET_CAM[2])
    render(OUT + name + '.png')

def street_covers(): street('street_covers', True, True)
def street_holes(): street('street_holes', False, False)
def street_round(): street('street_round', True, False)


# ---------------- sprites ----------------
CPPM = 300   # cover sprites: top-down, 300 px/m
TPPM = 80    # truck sprite: side view, 80 px/m, ground at y = H-20

def garbage_truck():
    root = empty('gt')
    green = mat('gt_green', (0.12, 0.5, 0.22), 0.4)
    white = mat('gt_white', (0.92, 0.92, 0.9), 0.4)
    box((2.0, 2.4, 2.3), (3.0, 0, 1.75), white, root, bevel=0.12)
    box((0.05, 2.0, 0.85), (4.01, 0, 2.25), glass(), root)
    box((0.9, 0.05, 0.75), (3.2, -1.21, 2.25), glass(), root)
    box((5.6, 2.5, 2.9), (-0.9, 0, 2.05), green, root, bevel=0.2)
    box((1.4, 2.4, 2.4), (-4.2, 0, 1.9), mat('gt_back', (0.1, 0.38, 0.17), 0.5), root, bevel=0.15)
    box((5.4, 0.05, 0.25), (-0.9, -1.27, 1.2), white, root)
    text('CITY', (-0.9, -1.28, 2.3), (0, -1, 0), 0.9, white, root, font=FONT)
    box((0.4, 0.06, 0.3), (4.0, -0.9, 1.0), mat('hl', (1, 1, 0.9), 0.2, emit=(1, 1, 0.85), estr=2), root)
    box((7.4, 2.3, 0.3), (-0.4, 0, 0.6), mat('chassis', (0.1, 0.1, 0.1), 0.6), root)
    for x in (3.0, -1.6, -3.0):
        for s in (1, -1):
            wheel((x, s * 1.1, 0.55), root, r=0.55, w=0.38)

def sprites():
    for nm, fn in (('cover_round', round_cover), ('cover_square', square_cover)):
        s = reset(); sky()
        sun((D(30), D(10), D(-40)), 3.6)
        s.render.film_transparent = True
        s.render.resolution_x = 420; s.render.resolution_y = 420
        camera((0, 0, 20), (0, 0.0001, 0), ortho=420 / CPPM)
        bpy.context.scene.camera.rotation_euler = (0, 0, 0)
        fn(0, 0, 0)
        render(SP + nm + '.png')
    s = reset(); sky()
    sun((D(50), D(10), D(-40)), 3.6)
    s.render.film_transparent = True
    s.render.resolution_x = 800; s.render.resolution_y = 380
    hpx = 380
    zc = hpx / TPPM / 2 - 20 / TPPM
    camera((0, -50, zc), (0, 0, zc), ortho=800 / TPPM)
    garbage_truck()
    render(SP + 'truck.png')


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
