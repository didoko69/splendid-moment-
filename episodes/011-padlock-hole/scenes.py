import sys, math, random, os
sys.path.insert(0, '/home/claude/ep011')
from lib3d import *
import bmesh

OUT = '/home/claude/ep011/renders/'
SP = '/home/claude/ep011/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')

_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
        path = path.replace('.png', '_pv.png')
    _render(path)


def tube(p1, p2, r, m, verts=16):
    a, b = Vector(p1), Vector(p2)
    v = b - a
    o = cyl(r, v.length, (a + b) / 2, m, verts=verts)
    o.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
    return o


def half_torus(R, r, loc, m, up=True):
    """vertical (XZ plane) torus with the lower half removed (a padlock shackle / bike-rack hoop)."""
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=48, minor_segments=16,
                                     location=(0, 0, 0), rotation=(D(90), 0, 0))
    o = bpy.context.active_object
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if (v.co.z < -1e-4 if up else v.co.z > 1e-4)], context='VERTS')
    bm.to_mesh(o.data); bm.free()
    o.location = loc
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


# ---------------- padlock prop (scaled x10: body 0.5 wide) ----------------
def padlock(loc=(0, 0, 0), rusty=False, hole=True, open_=0.0):
    x0, y0, z0 = loc
    if rusty:
        body_m = mat('rust_body', (0.36, 0.16, 0.06), 0.95)
        plate2 = mat('rust_body2', (0.5, 0.24, 0.08), 0.95)
        shk = mat('rust_shk', (0.42, 0.2, 0.08), 0.9, 0.2)
    else:
        body_m = mat('steel_body', (0.62, 0.64, 0.68), 0.28, 0.9)
        plate2 = mat('steel_body2', (0.5, 0.52, 0.56), 0.32, 0.9)
        shk = mat('chrome', (0.85, 0.86, 0.9), 0.12, 1.0)
    W_, Dp, Hh = 0.5, 0.24, 0.56
    # laminated body: stacked plates
    n = 9
    for i in range(n):
        z = z0 - Hh / 2 + (i + 0.5) * Hh / n
        box((W_, Dp, Hh / n * 0.93), (x0, y0, z), body_m if i % 2 else plate2, bevel=0.012)
    # rivets
    rv = mat('rivet', (0.75, 0.76, 0.8), 0.2, 1.0) if not rusty else mat('rivet_r', (0.3, 0.13, 0.05), 0.9)
    for sx in (-1, 1):
        for sz in (-1, 1):
            cyl(0.022, 0.01, (x0 + sx * 0.18, y0 - Dp / 2 - 0.004, z0 + sz * 0.2), rv, rot=(D(90), 0, 0))
    # shackle
    lift = 0.13 * open_
    top = z0 + Hh / 2
    R, r = 0.16, 0.034
    for sx in (-1, 1):
        lg = 0.17 + (lift if sx < 0 else lift)
        tube((x0 + sx * R, y0, top - 0.05 + (lift if sx < 0 else lift) * 0), (x0 + sx * R, y0, top + 0.17 + lift), r, shk)
    if open_ > 0:
        # left leg pulled out shows its notch end
        pass
    half_torus(R, r, (x0, y0, top + 0.17 + lift), shk)
    # bottom: keyhole + drain hole
    dark = mat('hole_dark', (0.01, 0.01, 0.01), 0.9)
    bot = z0 - Hh / 2
    face = mat('keyface', (0.72, 0.6, 0.25), 0.3, 1.0) if not rusty else mat('keyface_r', (0.33, 0.15, 0.05), 0.9)
    cyl(0.07, 0.012, (x0 - 0.06, y0, bot - 0.004), face)
    box((0.016, 0.09, 0.01), (x0 - 0.06, y0, bot - 0.012), dark)
    cyl(0.018, 0.012, (x0 - 0.06, y0, bot - 0.012), dark)
    if hole:
        cyl(0.042, 0.012, (x0 + 0.15, y0, bot - 0.005), mat('ring', (0.3, 0.3, 0.32), 0.5, 0.8))
        cyl(0.03, 0.02, (x0 + 0.15, y0, bot - 0.008), dark)
    if rusty:
        random.seed(4)
        spot = mat('rust_spot', (0.6, 0.22, 0.04), 1.0)
        for k in range(60):
            sx = random.uniform(-W_ / 2, W_ / 2); sz = random.uniform(-Hh / 2, Hh / 2)
            sphere(random.uniform(0.01, 0.03), (x0 + sx, y0 - Dp / 2 - 0.002, z0 + sz), spot, scale=(1, 0.1, 0.7))
        for k in range(10):
            a = random.uniform(0, math.pi)
            sphere(random.uniform(0.015, 0.03), (x0 + math.cos(a) * R, y0 - r * 0.8, top + 0.17 + math.sin(a) * R), spot, scale=(1, 0.4, 1))


def lock_close(name, rusty=False, hole=True, open_=0.0, wet=False):
    reset()
    sky((0.3, 0.35, 0.45) if wet else (0.35, 0.6, 0.95), (0.6, 0.65, 0.72) if wet else (0.85, 0.92, 1.0), 0.6 if wet else 0.8)
    sun((D(40), D(-20), D(25)), 2.0 if wet else 3.4)
    s = bpy.context.scene
    # bike top tube the shackle hangs on
    frame_m = mat('bikeframe', (0.75, 0.32, 0.05) if rusty else (0.08, 0.3, 0.78), 0.3, 0.3)
    tube((-3, 0, 0.66), (3, 0, 0.66), 0.08, frame_m, verts=32)
    padlock((0, 0, 0), rusty, hole, open_)
    # soft background: hedge, house, sidewalk
    plane((40, 40), (0, 6, -2.0), mat('pave', (0.32, 0.32, 0.34) if wet else (0.6, 0.58, 0.55), 0.2 if wet else 0.8))
    box((30, 1, 3), (0, 9, -0.5), mat('hedge', (0.12, 0.3, 0.1), 0.8))
    box((30, 1, 8), (0, 14, 2), mat('wall', (0.75, 0.5, 0.35) if not wet else (0.5, 0.36, 0.28), 0.8))
    for x in (-4, 0, 4):
        box((1.6, 0.2, 2.2), (x, 13.4, 3), mat('win', (0.3, 0.45, 0.6), 0.1, 0.3))
    # camera below-front, looking up a little so the bottom of the lock shows
    camera((0.3, -1.25, -1.15), (0.02, 0.0, -0.12), lens=50)
    cam = s.camera.data
    cam.dof.use_dof = True
    cam.dof.focus_distance = 1.68
    cam.dof.aperture_fstop = 1.4
    render(OUT + name + '.png')


def lock_hero(): lock_close('lock_hero')
def lock_hero_wet(): lock_close('lock_hero_wet', wet=True)
def lock_open(): lock_close('lock_open', open_=1.0, wet=True)
def lock_rival(): lock_close('lock_rival', rusty=True, hole=False, wet=True)


# ---------------- street (side view) ----------------
# characters stand at y=-6.5 (screen feet ~1728); bikes are sprites at y=-3.2 in front of the rack.
SIDE_CAM = ((0.0, -10.5, 3.0), (0.0, 3.0, 0.9), 26)
RACK_Y = -2.9
RACK_X = (-1.35, 1.35)


def street(wet=False):
    reset()
    if wet:
        sky((0.28, 0.32, 0.4), (0.55, 0.6, 0.66), 0.55)
        sun((D(50), 0, D(-30)), 1.1)
    else:
        sky()
        sun((D(52), 0, D(-35)), 3.6)
    ground((0.2, 0.36, 0.14) if wet else (0.3, 0.55, 0.2))
    walk = mat('sidewalk', (0.36, 0.36, 0.38) if wet else (0.72, 0.7, 0.66), 0.15 if wet else 0.8)
    plane((60, 9), (0, -4.5, 0.002), walk)
    for x in range(-30, 31, 2):
        box((0.04, 9, 0.005), (x, -4.5, 0.004), mat('joint', (0.3, 0.3, 0.3), 0.8))
    road(80, 7, (0, -12.5, 0), along='x')
    curb = mat('curb', (0.6, 0.6, 0.6), 0.6)
    box((60, 0.3, 0.15), (0, -9, 0.075), curb)
    # bike rack hoops
    rk = mat('rack', (0.7, 0.72, 0.75), 0.25, 0.9)
    for x in RACK_X:
        for dx in (-0.35, 0.35):
            tube((x + dx, RACK_Y, 0), (x + dx, RACK_Y, 0.55), 0.035, rk)
        half_torus(0.35, 0.035, (x, RACK_Y, 0.55), rk)
    # houses behind a low fence
    cols = [(0.85, 0.55, 0.4), (0.95, 0.85, 0.6), (0.6, 0.75, 0.85), (0.9, 0.7, 0.75)]
    for i, x in enumerate(range(-24, 25, 12)):
        c = cols[i % 4]
        if wet: c = tuple(v * 0.7 for v in c)
        building((x, 9, 0), (10, 6, 6 + (i % 2) * 2), c)
    fence = mat('fence', (0.95, 0.95, 0.95) if not wet else (0.7, 0.7, 0.72), 0.6)
    box((60, 0.08, 0.08), (0, 1.6, 0.9), fence)
    box((60, 0.08, 0.08), (0, 1.6, 0.5), fence)
    for x in range(-30, 31):
        box((0.1, 0.06, 1.1), (x * 0.9, 1.6, 0.55), fence)
    random.seed(4)
    for x in (-9, -4, 4.5, 9.5):
        tree((x, 3.6, 0), random.uniform(3.4, 4.2))
    if wet:
        pud = mat('puddle', (0.2, 0.22, 0.27), 0.02, 0.3)
        for (x, y, sx, sy) in ((-3.5, -5.2, 1.2, 0.5), (3.0, -7.0, 1.6, 0.6), (0.3, -1.6, 0.9, 0.35)):
            sphere(1, (x, y, 0.0), pud, scale=(sx, sy, 0.01))
    else:
        cloud((-15, 80, 30), 2.2); cloud((18, 90, 35), 2.6)
    camera(*SIDE_CAM[:2], lens=SIDE_CAM[2])
    render(OUT + ('street_rain.png' if wet else 'street.png'))


def street_dry(): street(False)
def street_rain(): street(True)


# ---------------- bike sprites: side view, 240 px/m, front = +X ----------------
PPM = 240


def bike(col):
    fr = mat('bf_%d' % int(col[0] * 100), col, 0.3, 0.3)
    tire = mat('tire', (0.03, 0.03, 0.03), 0.8)
    rim = mat('rim', (0.8, 0.8, 0.82), 0.2, 1.0)
    blk = mat('blk', (0.06, 0.06, 0.06), 0.6)
    R = (-0.52, 0, 0.34); F = (0.55, 0, 0.34)
    for c in (R, F):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.31, minor_radius=0.035, major_segments=48, minor_segments=12,
                                         location=c, rotation=(D(90), 0, 0))
        o = bpy.context.active_object; o.data.materials.append(tire); bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=0.27, minor_radius=0.012, major_segments=48, minor_segments=8,
                                         location=c, rotation=(D(90), 0, 0))
        o = bpy.context.active_object; o.data.materials.append(rim)
        for k in range(12):
            a = k * math.pi / 6
            tube(c, (c[0] + math.cos(a) * 0.27, 0, c[2] + math.sin(a) * 0.27), 0.004, rim, verts=6)
        cyl(0.03, 0.08, c, rim, rot=(D(90), 0, 0))
    B = (0.0, 0, 0.3); S = (-0.14, 0, 0.82); H = (0.42, 0, 0.86); Hb = (0.47, 0, 0.66)
    for a, b in ((B, S), (S, H), (B, Hb), (R, B), (R, S), (H, Hb)):
        tube(a, b, 0.024, fr)
    tube(Hb, F, 0.02, fr)
    tube(H, (0.36, 0, 1.0), 0.018, blk)
    tube((0.36, -0.25, 1.0), (0.36, 0.25, 1.0), 0.016, blk)
    tube(S, (-0.17, 0, 0.92), 0.015, blk)
    box((0.26, 0.1, 0.05), (-0.17, 0, 0.94), blk, bevel=0.02)
    cyl(0.09, 0.02, B, mat('chainring', (0.5, 0.5, 0.52), 0.3, 1.0), rot=(D(90), 0, 0))
    tube((0, -0.03, 0.3), (0.1, -0.03, 0.16), 0.012, blk)
    box((0.1, 0.04, 0.02), (0.1, -0.06, 0.16), blk)


def sprites():
    for nm, col in (('hero', (0.08, 0.3, 0.78)), ('rival', (0.9, 0.38, 0.05))):
        s = reset(); sky()
        sun((D(50), D(10), D(-40)), 3.6)
        s.render.film_transparent = True
        s.render.resolution_x = 480; s.render.resolution_y = 300
        # sprite centre x=0 -> px 240; ground z=0 -> px 300-20=280
        camera((0, -50, 300 / PPM / 2 - 20 / PPM), (0, 0, 300 / PPM / 2 - 20 / PPM), ortho=480 / PPM)
        bike(col)
        render(SP + 'bike_%s.png' % nm)


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
