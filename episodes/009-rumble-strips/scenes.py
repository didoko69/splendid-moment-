import sys, math, random, os
sys.path.insert(0, '/home/claude/ep009')
from lib3d import *

OUT = '/home/claude/ep009/renders/'
SP = '/home/claude/ep009/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')

_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
        path = path.replace('.png', '_pv.png')
    _render(path)


def grooves_x(x0, x1, y0, y1, m, pitch=0.32, w=0.17):
    """Transverse rumble grooves along a road that runs along X (grooves span y0..y1)."""
    n = int((x1 - x0) / pitch)
    for i in range(n):
        box((w, y1 - y0, 0.012), (x0 + (i + 0.5) * pitch, (y0 + y1) / 2, 0.004), m)


def grooves_y(y0, y1, x0, x1, m, pitch=0.32, w=0.17):
    n = int((y1 - y0) / pitch)
    for i in range(n):
        box((x1 - x0, w, 0.012), ((x0 + x1) / 2, y0 + (i + 0.5) * pitch, 0.004), m)


def cone(loc):
    o = mat('cone', (0.95, 0.35, 0.03), 0.5)
    w = mat('conew', (0.95, 0.95, 0.95), 0.4)
    box((0.42, 0.42, 0.05), (loc[0], loc[1], 0.025), o)
    bpy.ops.mesh.primitive_cone_add(radius1=0.17, radius2=0.04, depth=0.7, location=(loc[0], loc[1], 0.4))
    c = bpy.context.active_object; c.data.materials.append(o)
    cyl(0.125, 0.1, (loc[0], loc[1], 0.42), w, verts=24)


def guard_rail(y, x0, x1):
    g = mat('galv', (0.6, 0.62, 0.65), 0.35, 0.7)
    box((x1 - x0, 0.08, 0.32), ((x0 + x1) / 2, y, 0.62), g)
    for x in range(int(x0), int(x1), 2):
        box((0.1, 0.1, 0.75), (x, y + 0.08, 0.37), g)


def hill(loc, r, h, col):
    sphere(r, loc, mat('hill%s' % str(col), col, 0.9), scale=(1, 0.6, h / r))


# ---------------- roadside (camera looking across the highway) ----------------
# Road runs along X. Near shoulder y in [-2.5, 0]; lanes y 0..7.4; far shoulder 7.4..9.4.
# Hero's stretch: x < 0 (grooved). Rival's stretch: x > 0 (smooth). Mud ditch at x 1.6..5.6, y -5.6..-3.4.
SIDE_CAM = ((0.0, -10.5, 3.2), (0.0, 3.0, 0.9), 26)


def _roadside(grooved=True):
    reset(); sky()
    sun((D(55), 0, D(-30)), 4.0)
    ground((0.3, 0.52, 0.2))
    asph = mat('asphalt', (0.16, 0.16, 0.17), 0.85)
    shoulder = mat('shoulder', (0.22, 0.22, 0.23), 0.85)
    line = mat('line', (0.95, 0.95, 0.9), 0.6)
    yl = mat('yline', (0.95, 0.75, 0.1), 0.6)
    plane((300, 7.4), (0, 3.7, 0.001), asph)
    plane((300, 2.5), (0, -1.25, 0.0012), shoulder)
    plane((300, 2.0), (0, 8.4, 0.0012), shoulder)
    box((300, 0.15, 0.01), (0, 0.1, 0.006), line)        # near edge line
    box((300, 0.15, 0.01), (0, 7.3, 0.006), yl)          # far edge line
    for i in range(-50, 50):
        box((3, 0.15, 0.01), (i * 6 + 1.5, 3.7, 0.006), line)
    if grooved:
        gm = mat('groove', (0.035, 0.035, 0.04), 0.95)
        grooves_x(-40, -0.4, -1.6, -0.55, gm)
    pass  # no divider cone (it sat behind the boss's head)
    guard_rail(9.6, -60, 60)
    # mud ditch on the rival's side
    mud = mat('mud', (0.28, 0.17, 0.08), 0.25)
    sphere(1.0, (2.0, -4.3, -0.02), mud, scale=(1.5, 0.85, 0.04))
    rim = mat('mudrim', (0.36, 0.25, 0.12), 0.9)
    sphere(1.0, (2.0, -4.3, -0.04), rim, scale=(1.75, 1.05, 0.05))
    random.seed(5)
    for x in range(-30, 32, 4):
        tree((x + random.uniform(-1, 1), 13 + random.uniform(0, 4), 0), 3.0, random.uniform(0.9, 1.3))
    hill((-25, 70, 0), 30, 12, (0.25, 0.48, 0.2))
    hill((20, 80, 0), 35, 16, (0.22, 0.44, 0.19))
    cloud((-15, 120, 45), 2.5); cloud((22, 130, 55), 3)
    camera(*SIDE_CAM[:2], lens=SIDE_CAM[2])


def roadside():
    _roadside(True); render(OUT + 'roadside.png')


def roadside_smooth():
    _roadside(False); render(OUT + 'roadside_smooth.png')


# ---------------- top-down highway (northbound, road along Y) ----------------
# lanes x in [-3.7, 3.7]; shoulders 3.7..6.2 and -6.2..-3.7
def _top(grooved=True):
    reset(); sky()
    sun((D(30), 0, D(120)), 3.5)
    ground((0.26, 0.47, 0.19))
    asph = mat('asphalt', (0.16, 0.16, 0.17), 0.85)
    shoulder = mat('shoulder', (0.22, 0.22, 0.23), 0.85)
    line = mat('line', (0.95, 0.95, 0.9), 0.6)
    yl = mat('yline', (0.95, 0.75, 0.1), 0.6)
    plane((7.4, 200), (0, 0, 0.001), asph)
    plane((2.5, 200), (4.95, 0, 0.0012), shoulder)
    plane((2.5, 200), (-4.95, 0, 0.0012), shoulder)
    box((0.15, 200, 0.01), (3.6, 0, 0.006), line)
    box((0.15, 200, 0.01), (-3.6, 0, 0.006), yl)
    for i in range(-20, 20):
        box((0.15, 3, 0.01), (0, i * 9 + 1.5, 0.006), line)
    if grooved:
        gm = mat('groove', (0.035, 0.035, 0.04), 0.95)
        grooves_y(-40, 40, 4.1, 5.0, gm)
        grooves_y(-40, 40, -5.0, -4.1, gm)
    random.seed(7)
    for s in (1, -1):
        for y in range(-30, 32, 5):
            tree((s * random.uniform(9.5, 13), y + random.uniform(-1.5, 1.5), 0), 2.6, random.uniform(0.9, 1.2))
    camera((0, 0, 80), (0, 0.0001, 0), ortho=1920 / 36.0)


def top_groove():
    _top(True); render(OUT + 'top_groove.png')


def top_smooth():
    _top(False); render(OUT + 'top_smooth.png')


# ---------------- sprites ----------------
def sprites():
    def setup(res, ortho, camloc, target):
        s = reset(); sky()
        sun((D(50), D(10), D(-40)), 4.0)
        s.render.film_transparent = True
        s.render.resolution_x = res[0]; s.render.resolution_y = res[1]
        camera(camloc, target, ortho=ortho)
    # top 36 px/m (front = +X = right in the image)
    setup((400, 120), 400 / 36.0, (0, 0, 40), (0, 0.0001, 0))
    truck('t', (0.6, 0, 0), 0, (0.75, 0.12, 0.1))
    render(SP + 'top_truck.png')
    setup((200, 200), 200 / 36.0, (0, 0, 40), (0, 0.0001, 0))
    car('c', (0, 0, 0), 0, (0.1, 0.3, 0.75))
    render(SP + 'top_car_blue.png')
    # side 60 px/m (front = +X = right)
    setup((360, 160), 6.0, (0, -50, 1.0), (0, 0, 1.0))
    car('c', (0, 0, 0), 0, (0.1, 0.3, 0.75))
    render(SP + 'side_car_blue.png')


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
