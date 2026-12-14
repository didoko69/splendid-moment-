import sys, math, random, os
sys.path.insert(0, '/home/claude/ep015')
from lib3d import *
from lib3d import _link
import bmesh

OUT = '/home/claude/ep015/renders/'
SP = '/home/claude/ep015/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')

_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
        path = path.replace('.png', '_pv.png')
    _render(path)

# ship dims (local: waterline z=0, keel z=-T, deck z=F, bow faces +X)
L, B, T, F, RAKE = 60.0, 10.0, 4.5, 3.5, 3.0
RED = (0.55, 0.06, 0.04)


def hull(name, root, col, bulb=False, sharp=False):
    """lofted hull mesh; faces below the waterline get anti-fouling red."""
    me = bpy.data.meshes.new(name)
    ob = bpy.data.objects.new(name, me)
    _link(ob, root)
    bm = bmesh.new()
    NU, NZ = 48, 12
    rake = RAKE * (2.2 if sharp else 1.0)
    grid = []
    for i in range(NU + 1):
        u = i / NU
        row = []
        for j in range(NZ + 1):
            s = j / NZ
            z = -T + s * (T + F)
            x = -L / 2 + u * (L + rake * s)
            if u < 0.12:
                fu = 0.78 + 0.22 * (u / 0.12)
            elif u < (0.5 if sharp else 0.62):
                fu = 1.0
            else:
                u0 = 0.5 if sharp else 0.62
                fu = max(0.0, math.cos(math.pi / 2 * (u - u0) / (1 - u0))) ** (1.1 if sharp else 0.75)
            gz = 0.55 + 0.45 * math.sqrt(min(1.0, s / 0.22))
            vpow = 1 + 2.5 * max(0.0, u - 0.6) / 0.4
            hb = B / 2 * fu * gz ** vpow
            row.append((bm.verts.new((x, -hb, z)), bm.verts.new((x, hb, z))))
        grid.append(row)
    red = mat('antifoul', RED, 0.6)
    top = mat('hull_' + name, col, 0.4)
    me.materials.append(red); me.materials.append(top)
    def f(vs, zc):
        try:
            fc = bm.faces.new(vs)
            fc.material_index = 0 if zc < 0 else 1
        except ValueError:
            pass
    for i in range(NU):
        for j in range(NZ):
            zc = -T + (j + 0.5) / NZ * (T + F)
            f([grid[i][j][0], grid[i + 1][j][0], grid[i + 1][j + 1][0], grid[i][j + 1][0]], zc)
            f([grid[i][j][1], grid[i][j + 1][1], grid[i + 1][j + 1][1], grid[i + 1][j][1]], zc)
        f([grid[i][0][0], grid[i][0][1], grid[i + 1][0][1], grid[i + 1][0][0]], -T)       # bottom
        f([grid[i][NZ][0], grid[i + 1][NZ][0], grid[i + 1][NZ][1], grid[i][NZ][1]], F)    # deck
    # transom
    for j in range(NZ):
        zc = -T + (j + 0.5) / NZ * (T + F)
        f([grid[0][j][1], grid[0][j][0], grid[0][j + 1][0], grid[0][j + 1][1]], zc)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    if bulb:
        # bulb: long rounded nose at the bottom of the stem
        sphere(1.0, (L / 2 + 1.2, 0, -2.7), red, root, scale=(4.6, 1.55, 1.7))
        sphere(1.0, (L / 2 - 0.6, 0, -2.4), red, root, scale=(2.8, 1.75, 1.9))
    # boot-top line + deck rail
    box((L * 0.88, B * 1.002, 0.25), (-L * 0.08, 0, 0.0), mat('boot', (0.06, 0.06, 0.07), 0.5), root)
    return ob


def hb_at(u, s, sharp=False):
    if u < 0.12: fu = 0.78 + 0.22 * (u / 0.12)
    elif u < (0.5 if sharp else 0.62): fu = 1
    else:
        u0 = 0.5 if sharp else 0.62
        fu = max(0, math.cos(math.pi / 2 * (u - u0) / (1 - u0))) ** (1.1 if sharp else 0.75)
    gz = 0.55 + 0.45 * math.sqrt(min(1.0, s / 0.22))
    return B / 2 * fu * gz ** (1 + 2.5 * max(0.0, u - 0.6) / 0.4)


def cargo_ship(name, loc=(0, 0, 0), rotz=0.0, label='BETTY'):
    """hero's ship: navy hull, container stacks, aft bridge, big bulb."""
    root = empty(name, loc, rotz)
    navy = (0.03, 0.07, 0.2)
    hull(name + '_hull', root, navy, bulb=True)
    white = mat('house', (0.92, 0.92, 0.9), 0.4)
    win = glass()
    # bridge house aft
    for k, (w, h) in enumerate(((8.5, 2.6), (7.5, 2.6), (7.0, 2.6), (6.5, 2.6))):
        z = F + 1.3 + k * 2.6
        box((w, B * 0.9, h), (-22.5, 0, z), white, root, bevel=0.05)
        box((w * 0.9, B * 0.905, 0.7), (-22.5, 0, z + 0.3), win, root)
    box((2.0, B * 1.25, 0.5), (-20.5, 0, F + 1.3 + 3 * 2.6 + 1.0), white, root)          # bridge wings
    box((7.2, B * 0.95, 0.3), (-22.5, 0, F + 11.6), white, root)
    cyl(0.12, 4.0, (-23, 0, F + 13.6), mat('mast', (0.8, 0.8, 0.8), 0.4), parent=root)
    # funnel
    box((3.0, 3.0, 13.0), (-25.0, 0, F + 6.5), mat('funnel', navy, 0.4), root, bevel=0.2)
    box((3.05, 3.05, 1.0), (-25.0, 0, F + 11.5), mat('fband', (0.95, 0.75, 0.1), 0.4), root)
    # containers
    random.seed(11)
    cols = [(0.8, 0.15, 0.1), (0.1, 0.35, 0.7), (0.95, 0.6, 0.1), (0.15, 0.55, 0.3), (0.85, 0.85, 0.85), (0.5, 0.15, 0.45)]
    for i, x in enumerate([-13.5, -7.2, -0.9, 5.4, 11.7, 18.0]):
        nh = 3 if i < 5 else 2
        for k in range(nh):
            for yy in (-2.5, 0.0, 2.5):
                c = random.choice(cols)
                box((6.0, 2.4, 2.5), (x, yy, F + 1.3 + k * 2.6), mat('ctr%d' % cols.index(c), c, 0.55), root, bevel=0.04)
    # forecastle + mast
    box((5, B * 0.7, 1.2), (L / 2 - 3.5, 0, F + 0.6), mat('fc', navy, 0.4), root)
    cyl(0.15, 6.0, (L / 2 - 4.5, 0, F + 4.0), mat('mast', (0.8, 0.8, 0.8), 0.4), parent=root)
    # name on the bow (visible side -y)
    s = (2.0 + T) / (T + F)
    text(label, (L / 2 - 9.0, -hb_at(0.8, s) - 0.35, 1.9), (0, -1, 0), 1.5, mat('name', (0.95, 0.95, 0.95), 0.4), root, font=FONT)
    return root


def sharp_ship(name, loc=(0, 0, 0), rotz=0.0, label='RAZOR'):
    """rival's ship: white hull, orange stripe, sleek sloped superstructure, knife bow, no bulb."""
    root = empty(name, loc, rotz)
    white = (0.9, 0.9, 0.88)
    hull(name + '_hull', root, white, bulb=False, sharp=True)
    org = mat('orange', (0.95, 0.35, 0.03), 0.4)
    s = (1.6 + T) / (T + F)
    box((L * 0.8, B * 1.004, 0.7), (-L * 0.1, 0, 1.6), org, root)
    wh = mat('rhouse', white, 0.35)
    win = glass()
    # stepped, forward-sloping superstructure
    for k, (x0, x1) in enumerate(((-24, 14), (-20, 9), (-15, 4))):
        z = F + 1.25 + k * 2.5
        box((x1 - x0, B * (0.9 - 0.08 * k), 2.5), ((x0 + x1) / 2, 0, z), wh, root, bevel=0.15)
        box(((x1 - x0) * 0.92, B * (0.905 - 0.08 * k), 0.8), ((x0 + x1) / 2, 0, z + 0.2), win, root)
    box((3.5, 2.6, 4.0), (-11, 0, F + 9.2), org, root, bevel=0.3, rot=(0, D(-15), 0))          # raked funnel
    box((3.6, 2.65, 0.8), (-11.5, 0, F + 10.8), mat('blk', (0.05, 0.05, 0.05), 0.5), root, rot=(0, D(-15), 0))
    text(label, (6.0, -hb_at(0.6, s, True) - 0.35, 2.75), (0, -1, 0), 1.2, mat('rname', (0.1, 0.1, 0.12), 0.4), root, font=FONT)
    return root


# ---------------- dry dock ----------------
SHIP_Z = T + 1.4   # keel on blocks 1.4 m above the dock floor

def drydock_set():
    sky((0.28, 0.55, 0.92), (0.82, 0.9, 1.0), 0.75)
    sun((D(48), D(-8), D(-50)), 4.0)
    conc = mat('conc', (0.55, 0.54, 0.52), 0.85)
    conc2 = mat('conc2', (0.45, 0.44, 0.42), 0.85)
    plane((300, 60), (0, 0, 0), conc)
    # stepped dock walls
    for side in (-1, 1):
        for k in range(4):
            box((300, 2.0, 2.5), (0, side * (16 + 2 * k), 1.25 + k * 2.5), conc2 if k % 2 else conc)
    box((3, 60, 10), (-48, 0, 5), conc2)
    ylw = mat('safety', (0.95, 0.75, 0.05), 0.6)
    for yy in (-11, 11):
        box((300, 0.3, 0.02), (0, yy, 0.01), ylw)
    stain = mat('stain', (0.4, 0.38, 0.35), 0.9)
    random.seed(9)
    for k in range(30):
        sphere(random.uniform(0.8, 2.5), (random.uniform(-30, 70), random.uniform(-12, 12), -0.02), stain, scale=(2.0, 1.0, 0.02))
    # keel blocks
    wood = mat('wood', (0.45, 0.3, 0.16), 0.8)
    for x in range(-26, 30, 4):
        box((1.2, 2.5, 1.4), (x, 0, 0.7), wood)
    # gantry crane in the back
    yel = mat('crane', (0.95, 0.7, 0.08), 0.5)
    for x in (-30, 10):
        box((1.2, 1.2, 34), (x, 28, 17), yel)
        box((1.2, 1.2, 34), (x, -30, 17), yel)
    box((44, 2.0, 2.0), (-10, 28, 34), yel)
    box((44, 2.0, 2.0), (-10, -30, 34), yel)
    for y in (28, -30):
        pass
    random.seed(5)
    for x in range(-120, 150, 18):
        building((x, random.uniform(70, 90), 0), (12, 10, random.uniform(10, 26)), (0.7, 0.72, 0.75), win=True)
    cloud((-40, 200, 70), 4.0); cloud((60, 230, 90), 5.0); cloud((10, 260, 110), 3.5)


def bulb_close():
    reset()
    drydock_set()
    cargo_ship('hero', (0, 0, SHIP_Z), 0)
    camera((42.5, -7.0, 1.2), (32.0, 0.5, 4.4), lens=20)
    cam = bpy.context.scene.camera.data
    cam.dof.use_dof = True; cam.dof.focus_distance = 12; cam.dof.aperture_fstop = 5.6
    render(OUT + 'bulb_close.png')


DOCK_CAM = ((53.0, -12.0, 1.8), (29.0, 0.0, 6.0), 22)

def dock():
    reset()
    drydock_set()
    cargo_ship('hero', (0, 0, SHIP_Z), 0)
    camera(*DOCK_CAM[:2], lens=DOCK_CAM[2])
    render(OUT + 'dock.png')


# ---------------- open ocean (horizon high, cutaway drawn in 2D below y~1000) ----------------
def ocean():
    reset()
    sky((0.2, 0.5, 0.92), (0.8, 0.9, 1.0), 0.8)
    sun((D(40), D(-5), D(-30)), 3.6)
    sea = bpy.data.materials.new('sea'); sea.use_nodes = True
    nt = sea.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.02, 0.18, 0.35, 1); b.inputs['Roughness'].default_value = 0.12
    tex = nt.nodes.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = 0.6; tex.inputs['Detail'].default_value = 8
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1, 4, 1)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(tc.outputs['Object'], mp.inputs[0]); nt.links.new(mp.outputs[0], tex.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.35
    nt.links.new(tex.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    plane((4000, 4000), (0, 0, 0), sea)
    # distant islands
    isl = mat('isl', (0.25, 0.4, 0.3), 0.9)
    for x, y, r, h in ((-180, 900, 120, 25), (-60, 1000, 80, 14), (260, 1100, 160, 35)):
        sphere(1, (x, y, 0), isl, scale=(r, r * 0.5, h))
    cloud((-120, 700, 120), 9); cloud((90, 800, 160), 12); cloud((260, 900, 140), 9); cloud((-10, 1000, 230), 10)
    camera((0, 0, 4.0), (0, 100, -6.7), lens=26)
    render(OUT + 'ocean.png')


# ---------------- sprites (side view, SPPM px/m, waterline at row WL) ----------------
SPPM = 24
WL = 440

def ship_sprite(fn, nm, wpx=1700, hpx=600, xc=2.5):
    s = reset(); sky()
    sun((D(50), D(10), D(-40)), 3.6)
    s.render.film_transparent = True
    s.render.resolution_x = wpx; s.render.resolution_y = hpx
    zc = (WL - hpx / 2) / SPPM
    camera((xc, -150, zc), (xc, 0, zc), ortho=wpx / SPPM)
    bpy.context.scene.camera.data.clip_end = 400
    fn(nm, (0, 0, 0), 0)
    render(SP + nm + '.png')

def sprites():
    ship_sprite(cargo_ship, 'bulbship')
    ship_sprite(sharp_ship, 'sharpship')


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
