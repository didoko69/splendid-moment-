import sys, math, random, os
sys.path.insert(0, '/home/claude/ep013')
from lib3d import *

OUT = '/home/claude/ep013/renders/'
SP = '/home/claude/ep013/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')

_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
        path = path.replace('.png', '_pv.png')
    _render(path)

YELLOW = (0.95, 0.68, 0.05)
ORANGE = (0.9, 0.32, 0.05)
MUD_X = 1.0           # mud starts at this world x (site scene)
MUD_NEAR = -10.0      # mud ends towards the camera here (foreground stays dry dirt)


def steel(): return mat('steel', (0.08, 0.08, 0.085), 0.55, 0.7)
def steel_hi(): return mat('steel_hi', (0.25, 0.25, 0.26), 0.45, 0.8)


def track(root, y, L=4.4, h=1.0, w=0.62):
    """one crawler track (oval belt) at side y, front at +x"""
    # belt: two rounded ends + straight runs
    r = h / 2
    for x in (-L / 2 + r, L / 2 - r):
        cyl(r, w, (x, y, r), steel(), rot=(D(90), 0, 0), parent=root, verts=40)
    box((L - 2 * r, w, h), (0, y, r), steel(), root)
    # side plate + rollers
    box((L - 2 * r + 0.2, 0.06, h * 0.55), (0, y + math.copysign(w / 2 + 0.02, y), r), mat('trackframe', (0.12, 0.12, 0.12), 0.6), root)
    for x in (-L / 2 + r, L / 2 - r):
        cyl(r * 0.62, w + 0.06, (x, y, r), steel_hi(), rot=(D(90), 0, 0), parent=root, verts=8)
        cyl(r * 0.25, w + 0.1, (x, y, r), mat('hubY', YELLOW, 0.4), rot=(D(90), 0, 0), parent=root, verts=24)
    for x in [-L / 2 + r + 0.55 * k for k in range(1, int((L - 2 * r) / 0.55))]:
        cyl(0.16, w + 0.08, (x, y, 0.2), steel_hi(), rot=(D(90), 0, 0), parent=root, verts=16)
    # grouser bars all around the belt
    n_top = int((L - 2 * r) / 0.2)
    for k in range(n_top + 1):
        x = -L / 2 + r + k * (L - 2 * r) / n_top
        box((0.07, w + 0.02, 0.07), (x, y, h + 0.02), steel_hi(), root)
        box((0.07, w + 0.02, 0.07), (x, y, -0.0), steel_hi(), root)
    for cx, a0 in ((L / 2 - r, -90), (-L / 2 + r, 90)):
        for k in range(1, 8):
            a = D(a0 + k * 180 / 8)
            box((0.07, w + 0.02, 0.07), (cx + math.cos(a) * (r + 0.02), y, r + math.sin(a) * (r + 0.02)), steel_hi(), root,
                rot=(0, -a, 0))


def bulldozer(name, loc=(0, 0, 0), rotz=0.0):
    """front (blade) faces local +X. length ~6.2, height ~3.3"""
    root = empty(name, loc, rotz)
    yel = mat('dozer', YELLOW, 0.35)
    blk = mat('blk', (0.05, 0.05, 0.05), 0.6)
    for y in (-1.15, 1.15):
        track(root, y)
    box((4.0, 1.7, 0.6), (0.0, 0, 1.0), blk, root)                         # frame between tracks
    box((2.4, 1.6, 1.15), (0.85, 0, 1.75), yel, root, bevel=0.08)          # engine hood
    box((0.06, 1.3, 0.8), (2.07, 0, 1.75), mat('grill', (0.1, 0.1, 0.1), 0.6), root)
    cyl(0.09, 0.9, (1.4, 0.4, 2.7), blk, parent=root)                      # exhaust
    box((1.7, 2.3, 0.35), (-1.0, 0, 1.45), yel, root, bevel=0.05)          # fender deck
    # cab
    box((1.5, 1.5, 1.35), (-1.0, 0, 2.3), yel, root, bevel=0.06)
    for y in (-0.76, 0.76):
        box((1.2, 0.04, 0.85), (-1.0, y, 2.4), glass(), root)
    box((0.04, 1.2, 0.85), (-0.24, 0, 2.4), glass(), root)
    box((1.75, 1.75, 0.12), (-1.0, 0, 3.05), yel, root, bevel=0.04)
    # blade + push arms
    blade = box((0.25, 3.7, 1.35), (2.95, 0, 0.82), yel, root, bevel=0.05)
    box((0.12, 3.7, 0.18), (3.1, 0, 0.12), steel_hi(), root)
    for y in (-1.15, 1.15):
        box((2.0, 0.18, 0.22), (1.9, y, 0.75), yel, root, rot=(0, D(-8), 0))
        cyl(0.08, 1.1, (2.45, y * 0.5, 1.65), steel_hi(), rot=(0, D(124), 0), parent=root)
    # ripper at the back
    box((0.3, 1.2, 0.3), (-2.55, 0, 1.2), yel, root)
    box((0.15, 0.15, 1.0), (-2.75, 0, 0.6), steel(), root, rot=(0, D(15), 0))
    return root


def loader(name, loc=(0, 0, 0), rotz=0.0):
    """big-wheeled front loader, front faces +X, length ~8"""
    root = empty(name, loc, rotz)
    org = mat('loader', ORANGE, 0.35)
    blk = mat('blk', (0.05, 0.05, 0.05), 0.6)
    R = 1.05
    for x in (2.0, -1.9):
        for s in (1, -1):
            cyl(R, 0.75, (x, s * 1.05, R), mat('tire', (0.03, 0.03, 0.03), 0.85), rot=(D(90), 0, 0), parent=root, verts=40)
            cyl(R * 0.55, 0.8, (x, s * 1.05, R), mat('rim', (0.85, 0.75, 0.2), 0.35, 0.4), rot=(D(90), 0, 0), parent=root, verts=24)
            # tread blocks
            for k in range(22):
                a = 2 * math.pi * k / 22
                box((0.16, 0.78, 0.12), (x + math.cos(a) * R, s * 1.05, R + math.sin(a) * R), blk, root, rot=(0, -a, 0))
    box((6.0, 1.6, 0.8), (0.0, 0, 1.5), blk, root)
    box((2.8, 1.9, 1.3), (-2.0, 0, 2.3), org, root, bevel=0.1)         # rear engine
    box((0.4, 2.2, 0.8), (-3.5, 0, 1.7), org, root, bevel=0.05)       # counterweight
    box((1.6, 1.6, 1.6), (-0.1, 0, 2.9), org, root, bevel=0.06)       # cab
    for y in (-0.81, 0.81):
        box((1.3, 0.04, 1.05), (-0.1, y, 3.0), glass(), root)
    box((0.04, 1.3, 1.05), (0.71, 0, 3.0), glass(), root)
    box((1.9, 1.9, 0.12), (-0.1, 0, 3.75), org, root, bevel=0.04)
    for y in (-0.7, 0.7):
        box((3.2, 0.2, 0.32), (2.5, y, 1.65), org, root, rot=(0, D(22), 0))
    # bucket
    box((0.9, 2.8, 0.12), (4.2, 0, 0.55), steel_hi(), root)
    box((0.12, 2.8, 1.2), (3.75, 0, 1.1), org, root)
    box((0.9, 0.08, 1.1), (4.15, 1.4, 1.0), org, root)
    box((0.9, 0.08, 1.1), (4.15, -1.4, 1.0), org, root)
    cyl(0.1, 1.2, (-2.6, 0.5, 3.3), blk, parent=root)
    text('MAX', (-2.0, -0.96, 2.35), (0, -1, 0), 0.7, mat('wht', (0.95, 0.95, 0.95), 0.4), root, font=FONT)
    return root


# ---------------- site ----------------
SITE_CAM = ((0.0, -27.0, 3.4), (0.0, 0.0, 1.9), 30)

def dirt(): return mat('dirt', (0.42, 0.3, 0.18), 0.9)
def mudm(): return mat('mud', (0.13, 0.065, 0.02), 0.5)

def site_ground(cut_x=MUD_X):
    sky((0.28, 0.55, 0.92), (0.8, 0.9, 1.0), 0.7)
    sun((D(45), D(-10), D(-35)), 3.8)
    ground((0.33, 0.5, 0.2))
    # dry dirt work area (left) and swamp mud (right), both reaching the camera
    plane((60, 60), (cut_x - 30, -5, 0.002), dirt())
    plane((60, 20), (cut_x + 30, MUD_NEAR - 10, 0.002), dirt())
    plane((60, 40), (cut_x + 30, MUD_NEAR + 20, 0.003), mudm())
    random.seed(7)
    lump = mat('mud2', (0.2, 0.11, 0.04), 0.4)
    for k in range(140):
        x = random.uniform(cut_x, cut_x + 25); y = random.uniform(MUD_NEAR, 12)
        sphere(random.uniform(0.15, 0.6), (x, y, -0.02), lump, scale=(1.6, 1.0, 0.25))
    for k in range(40):
        sphere(random.uniform(0.2, 0.45), (cut_x + random.uniform(-0.2, 0.2), random.uniform(MUD_NEAR, 12), -0.03), lump, scale=(1.0, 1.4, 0.3))
        x = random.uniform(cut_x, cut_x + 25)
        sphere(random.uniform(0.2, 0.45), (x, MUD_NEAR + random.uniform(-0.2, 0.2), -0.03), lump, scale=(1.4, 1.0, 0.3))
    puddle = mat('puddle', (0.25, 0.3, 0.32), 0.03, 0.0)
    for k in range(18):
        x = random.uniform(cut_x + 1, cut_x + 25); y = random.uniform(MUD_NEAR + 2, 12)
        sphere(random.uniform(0.6, 1.8), (x, y, -0.025), puddle, scale=(2.2, 1.0, 0.02))
    rock = mat('rock', (0.5, 0.48, 0.45), 0.9)
    clod = mat('clod', (0.36, 0.25, 0.14), 0.9)
    for k in range(120):
        x = random.uniform(cut_x - 30, cut_x + 25); y = random.uniform(-24, 12)
        if x > cut_x - 0.3 and y > MUD_NEAR - 0.3: continue
        sphere(random.uniform(0.05, 0.22), (x, y, 0.0), random.choice([rock, clod]), scale=(1.3, 1, 0.6))
    # reeds at the swamp
    reed = mat('reed', (0.3, 0.5, 0.15), 0.8)
    cat = mat('cattail', (0.35, 0.2, 0.1), 0.8)
    for k in range(70):
        x = random.uniform(cut_x + 2, cut_x + 30); y = random.uniform(4, 14)
        hh = random.uniform(1.0, 2.0)
        cyl(0.03, hh, (x, y, hh / 2), reed, rot=(random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), 0), verts=6)
        if k % 3 == 0:
            cyl(0.07, 0.3, (x, y, hh), cat, verts=8)


def site_backdrop():
    random.seed(4)
    for x in range(-40, 41, 5):
        tree((x + random.uniform(-1.5, 1.5), random.uniform(18, 24), 0), random.uniform(3.5, 5.5), 1.3)
    # sign at the swamp edge
    wood = mat('wood', (0.55, 0.38, 0.2), 0.8)
    for x in (MUD_X + 1.7, MUD_X + 3.7):
        box((0.15, 0.15, 2.4), (x, 5.0, 1.2), wood)
    box((2.6, 0.12, 0.9), (MUD_X + 2.7, 5.0, 2.2), mat('signw', (0.95, 0.9, 0.75), 0.7))
    text('SWAMP', (MUD_X + 2.7, 4.92, 2.2), (0, -1, 0), 0.55, mat('signr', (0.7, 0.08, 0.05), 0.5), font=FONT)
    # site office + cones on the dry side
    box((4, 2.5, 2.6), (-11, 9, 1.3), mat('office', (0.85, 0.85, 0.82), 0.6), bevel=0.05)
    box((1.4, 0.05, 0.8), (-11.5, 7.73, 1.6), glass())
    cone = mat('cone', (0.95, 0.4, 0.05), 0.5)
    for x in (-6, -3.5):
        bpy.ops.mesh.primitive_cone_add(radius1=0.25, depth=0.7, location=(x, 3.0, 0.35))
        bpy.context.active_object.data.materials.append(cone)
    cloud((-15, 90, 30), 2.4); cloud((20, 100, 36), 2.8); cloud((2, 110, 42), 2.0)


def site():
    reset()
    site_ground()
    site_backdrop()
    camera(*SITE_CAM[:2], lens=SITE_CAM[2])
    render(OUT + 'site.png')


# ---------------- frame 1: close-up of the track ----------------
CLOSE_CAM = ((4.2, -4.6, 1.05), (0.6, -1.0, 1.2), 24)

def track_close():
    reset()
    sky((0.28, 0.55, 0.92), (0.8, 0.9, 1.0), 0.7)
    sun((D(50), D(-10), D(-60)), 3.8)
    ground((0.33, 0.5, 0.2))
    plane((80, 80), (0, 0, 0.002), dirt())
    random.seed(3)
    rock = mat('rock', (0.5, 0.48, 0.45), 0.9); clod = mat('clod', (0.36, 0.25, 0.14), 0.9)
    for k in range(250):
        x = random.uniform(-6, 8); y = random.uniform(-8, 10)
        sphere(random.uniform(0.04, 0.16), (x, y, 0.0), random.choice([rock, clod]), scale=(1.3, 1, 0.6))
    bulldozer('dz', (0, 0, 0), 0)
    random.seed(4)
    for x in range(-30, 31, 5):
        tree((x, random.uniform(16, 22), 0), random.uniform(3.5, 5.0), 1.3)
    box((4, 2.5, 2.6), (-9, 8, 1.3), mat('office', (0.85, 0.85, 0.82), 0.6), bevel=0.05)
    cloud((-10, 60, 20), 2.0); cloud((15, 70, 25), 2.4)
    camera(*CLOSE_CAM[:2], lens=CLOSE_CAM[2])
    cam = bpy.context.scene.camera.data
    cam.dof.use_dof = True; cam.dof.focus_distance = 4.4; cam.dof.aperture_fstop = 2.8
    render(OUT + 'track_close.png')


# ---------------- sprites (side view, 60 px/m, ground at y = H-20) ----------------
SPPM = 150

def side_sprite(fn, nm, wpx, hpx, xc=0.0):
    s = reset(); sky()
    sun((D(50), D(10), D(-40)), 3.6)
    s.render.film_transparent = True
    s.render.resolution_x = wpx; s.render.resolution_y = hpx
    zc = hpx / SPPM / 2 - 20 / SPPM
    camera((xc, -50, zc), (xc, 0, zc), ortho=wpx / SPPM)
    fn(nm, (0, 0, 0), 0)
    render(SP + nm + '.png')

def sprites():
    side_sprite(bulldozer, 'dozer', 1200, 650)
    side_sprite(loader, 'loader', 1500, 750)


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
