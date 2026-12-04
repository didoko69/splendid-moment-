import sys, math, random, json
sys.path.insert(0, '/home/claude/ep006')
from lib3d import *

OUT = '/home/claude/ep006/renders/'
SP = '/home/claude/ep006/sprites/'
D = math.radians
RC = 0.75          # rail centre offset from track centre (m)
RZ = 0.62          # rail top height above the grass (ground z=0)
STEEL = lambda: mat('steel', (0.55, 0.55, 0.58), 0.3, 0.9)


# ---------------- materials ----------------
def gravel_mat(name='gravel', lo=(0.16, 0.16, 0.16), hi=(0.42, 0.4, 0.37), scale=9.0, rough=0.9):
    key = ('gravel', name)
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = scale
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    bw = nt.nodes.new('ShaderNodeRGBToBW'); nt.links.new(vor.outputs['Color'], bw.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (*lo, 1); ramp.color_ramp.elements[1].color = (*hi, 1)
    nt.links.new(bw.outputs[0], ramp.inputs[0]); nt.links.new(ramp.outputs[0], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.8; bump.invert = True
    nt.links.new(vor.outputs['Distance'], bump.inputs['Height']); nt.links.new(bump.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    MATS[key] = m
    return m


def noisy_mat(name, lo, hi, scale=3.0, rough=0.9, bumpst=0.3):
    key = ('noisy', name)
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (*lo, 1); ramp.color_ramp.elements[1].color = (*hi, 1)
    nt.links.new(nz.outputs['Fac'], ramp.inputs[0]); nt.links.new(ramp.outputs[0], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = bumpst
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    MATS[key] = m
    return m


def mesh_obj(name, verts, faces, m):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(m)
    return o


def prism_y(profile, y0, y1, m, name='prism'):
    """profile: list of (x,z) (convex, CCW) extruded along y from y0 to y1."""
    n = len(profile)
    verts = [(x, y0, z) for x, z in profile] + [(x, y1, z) for x, z in profile]
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j, n + i])
    return mesh_obj(name, verts, faces, m)


def stone(loc, r, m, rot=None, sc=None):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=loc)
    o = bpy.context.active_object
    o.rotation_euler = rot or (random.uniform(0, 6), random.uniform(0, 6), random.uniform(0, 6))
    o.scale = sc or (random.uniform(0.8, 1.2), random.uniform(0.8, 1.2), random.uniform(0.6, 0.9))
    o.data.materials.append(m)
    return o


def stone_mats():
    return [mat('st%d' % i, c, 0.85) for i, c in enumerate(((0.26, 0.25, 0.25), (0.36, 0.34, 0.32), (0.2, 0.2, 0.21), (0.42, 0.4, 0.37), (0.31, 0.29, 0.27)))]


# ---------------- track ----------------
def track_x(x0, x1, y, kind='stone', sag=None, step=0.65, sink=None):
    """Track running along X at lateral offset y. kind: 'stone' (ballast), 'dirt' (smooth dirt bank), 'mud'.
    sag(x) -> extra z offset for rails/sleepers (negative = down)."""
    rail = STEEL()
    tie = mat('tie', (0.36, 0.24, 0.14), 0.85)
    sag = sag or (lambda x: 0.0)
    L = x1 - x0
    if kind == 'stone':
        ballast_x(x0, x1, y)
    elif kind == 'dirt':
        box((L, 3.6, 0.35), ((x0 + x1) / 2, y, 0.175), noisy_mat('dirt', (0.5, 0.36, 0.22), (0.6, 0.45, 0.3), 1.5, 0.95, 0.1))
    # sleepers
    x = x0 + 0.3
    random.seed(int(abs(y) * 10) + 3)
    while x < x1:
        z = 0.41 + sag(x)
        rx = 0
        if sink:
            rx = sink(x)
        box((0.24, 2.4, 0.12), (x, y, z), tie, rot=(rx, 0, 0))
        x += step
    # rails (segments to allow sag)
    n = max(1, int(L / 1.0))
    for s in (1, -1):
        for i in range(n):
            xa, xb = x0 + L * i / n, x0 + L * (i + 1) / n
            za, zb = RZ + sag(xa), RZ + sag(xb)
            Ls = math.hypot(xb - xa, zb - za)
            box((Ls + 0.02, 0.08, 0.15), ((xa + xb) / 2, y + s * RC, (za + zb) / 2 - 0.075), rail, rot=(0, -math.atan2(zb - za, xb - xa), 0))


def ballast_x(x0, x1, y):
    """trapezoid gravel bed along x centred at lateral y."""
    prof = [(-2.1, 0.0), (2.1, 0.0), (1.45, 0.43), (-1.45, 0.43)]
    verts = []
    for X in (x0, x1):
        for (py, pz) in prof:
            verts.append((X, y + py, pz))
    faces = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
    return mesh_obj('ballast', verts, faces, gravel_mat())


def ballast_y(y0, y1, x):
    prof = [(-2.1, 0.0), (2.1, 0.0), (1.45, 0.43), (-1.45, 0.43)]
    verts = []
    for Y in (y0, y1):
        for (px, pz) in prof:
            verts.append((x + px, Y, pz))
    faces = [[0, 1, 2, 3], [4, 7, 6, 5], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
    return mesh_obj('ballast', verts, faces, gravel_mat())


def track_y(y0, y1, x, kind='stone', puddles=False):
    """Track running along Y (into the distance) at lateral x."""
    rail = STEEL()
    tie = mat('tie', (0.36, 0.24, 0.14), 0.85)
    if kind == 'stone':
        ballast_y(y0, y1, x)
    else:
        col = ((0.5, 0.36, 0.22), (0.6, 0.45, 0.3)) if not puddles else ((0.3, 0.2, 0.12), (0.38, 0.26, 0.16))
        box((3.6, y1 - y0, 0.35), (x, (y0 + y1) / 2, 0.175), noisy_mat('dirt%d' % puddles, *col, 1.5, 0.95 if not puddles else 0.45, 0.1))
        if puddles:
            random.seed(5)
            for i in range(26):
                yy = y0 + 2 + i * (y1 - y0 - 4) / 26 + random.uniform(-0.5, 0.5)
                for s in (-1, 1):
                    if random.random() < 0.7:
                        plane((random.uniform(0.6, 1.2), random.uniform(1.0, 2.5)), (x + s * random.uniform(1.0, 1.5), yy, 0.352), mat('puddle', (0.12, 0.13, 0.16), 0.03, 0.2))
    yy = y0 + 0.3
    while yy < y1:
        box((2.4, 0.24, 0.12), (x, yy, 0.41), tie)
        yy += 0.65
    for s in (1, -1):
        box((0.08, y1 - y0, 0.15), (x + s * RC, (y0 + y1) / 2, RZ - 0.075), rail)


def gnd(color=(0.3, 0.56, 0.22)):
    plane((2000, 2000), (0, 0, 0.0), mat('grass%s' % str(color), color, 0.9))


def trees_at(pts, seed=1):
    random.seed(seed)
    for (x, y) in pts:
        tree((x, y, 0), 2.6, random.uniform(0.85, 1.25))


def mountains(cx=0, cy=150, n=7, span=300, seed=2, snow=(0.95, 0.96, 1.0)):
    random.seed(seed)
    for i in range(n):
        x = cx - span / 2 + i * span / (n - 1) + random.uniform(-10, 10)
        h = random.uniform(40, 80)
        bpy.ops.mesh.primitive_cone_add(radius1=random.uniform(45, 70), radius2=0, depth=h, vertices=7, location=(x, cy + random.uniform(-15, 15), h / 2 - 3))
        o = bpy.context.active_object
        o.data.materials.append(mat('mtn%d' % (i % 2), [(0.38, 0.45, 0.35), (0.45, 0.48, 0.42)][i % 2], 0.95))
        o.rotation_euler = (0, 0, random.uniform(0, 1))
        bpy.ops.mesh.primitive_cone_add(radius1=random.uniform(12, 16), radius2=0, depth=h * 0.25, vertices=7, location=(x, cy, h * 0.89 - 3))
        bpy.context.active_object.data.materials.append(mat('snow', snow, 0.6))


def lightarea(loc, rot, energy=800, size=6, color=(1, 1, 1)):
    l = bpy.data.lights.new('fill', 'AREA'); l.energy = energy; l.size = size; l.color = color
    o = bpy.data.objects.new('fill', l); bpy.context.scene.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot


def scatter_on_ballast_y(x, y0, y1, n, seed=3, rmin=0.05, rmax=0.09):
    ms = stone_mats(); random.seed(seed)
    for i in range(n):
        xx = x + random.uniform(-1.5, 1.5)
        yy = random.uniform(y0, y1)
        # stay between ties / on shoulders
        stone((xx, yy, 0.42 if abs(xx - x) < 1.45 else 0.42 - (abs(xx - x) - 1.45) * 0.66), random.uniform(rmin, rmax), random.choice(ms))


# ---------------- scenes ----------------
SITE_CAM = ((4.2, -7.5, 2.1), (-0.4, 4.0, 0.6), 26)


def site():
    reset(); sky()
    sun((D(52), 0, D(-35)), 4.3)
    gnd()
    track_y(-20, 80, 0.0, 'stone')
    scatter_on_ballast_y(0.0, -6, 6, 500, seed=4)
    # big gravel pile at the right
    bpy.ops.mesh.primitive_cone_add(radius1=3.2, radius2=0.4, depth=2.6, vertices=24, location=(4.2, 3.0, 1.3))
    pile = bpy.context.active_object; pile.data.materials.append(gravel_mat())
    ms = stone_mats(); random.seed(9)
    for i in range(420):
        a = random.uniform(0, 2 * math.pi); u = random.uniform(0.0, 1.0)
        r = 0.4 + 2.8 * u
        z = 2.6 * (1 - u)
        stone((4.2 + math.cos(a) * r, 3.0 + math.sin(a) * r, z), random.uniform(0.07, 0.13), random.choice(ms))
    # wheelbarrow-ish bucket
    box((1.0, 0.7, 0.5), (2.2, -1.2, 0.55), mat('barrow', (0.9, 0.55, 0.05), 0.4), bevel=0.06)
    cyl(0.22, 0.12, (2.8, -1.2, 0.22), mat('dark', (0.08, 0.08, 0.09), 0.6), rot=(D(90), 0, 0))
    for i in range(14):
        stone((2.2 + random.uniform(-0.35, 0.35), -1.2 + random.uniform(-0.25, 0.25), 0.82), random.uniform(0.08, 0.12), random.choice(ms))
    trees_at([(-9, 12), (-12, 20), (-7, 30), (10, 22), (13, 35), (-15, 40), (8, 45)], 2)
    mountains(0, 170, 7, 320)
    cloud((-15, 120, 60), 2.5); cloud((25, 130, 70), 3)
    camera(*SITE_CAM[:2], lens=SITE_CAM[2])
    render(OUT + 'site.png')


YARD_CAM = ((0, -11.0, 1.9), (0, 3, 1.9), 24)
HX, RX = -2.7, 2.7


def _yard(storm=False):
    reset()
    if storm:
        sky(top=(0.03, 0.04, 0.08), bottom=(0.16, 0.18, 0.25), strength=0.25)
        sun((D(55), 0, D(-35)), 0.9, (0.7, 0.8, 1.0))
        gnd((0.12, 0.22, 0.1))
    else:
        sky()
        sun((D(55), 0, D(-35)), 4.5)
        gnd((0.32, 0.55, 0.22))
    track_y(-20, 90, HX, 'stone')
    track_y(-20, 90, RX, 'dirt', puddles=storm)
    scatter_on_ballast_y(HX, -8, 4, 350, seed=6)
    # signs at the start of each track
    post = mat('post', (0.3, 0.3, 0.32), 0.5)
    for x, txt, col in ((HX - 2.9, 'STONES', (0.15, 0.3, 0.75)), (RX + 2.9, 'DIRT', (0.85, 0.42, 0.05))):
        box((0.12, 0.12, 2.6), (x, 6, 1.3), post)
        box((2.4, 0.15, 0.9), (x, 6, 2.6), mat('sign' + txt, col, 0.5), bevel=0.05)
        text(txt, (x, 5.91, 2.6), (0, -1, 0), 0.5, mat('signwhite', (0.97, 0.97, 0.95), 0.4), font=FONT)
    mountains(0, 170, 7, 320, snow=(0.95, 0.96, 1.0) if not storm else (0.35, 0.37, 0.42))
    random.seed(11)
    pts = []
    for i in range(14):
        pts.append((-10 - random.uniform(0, 6), 8 + i * 5)); pts.append((10 + random.uniform(0, 6), 8 + i * 5))
    trees_at(pts, 3)
    if not storm:
        cloud((-15, 120, 60), 2.5); cloud((20, 130, 70), 3)
    else:
        cm = mat('stormcloud', (0.2, 0.21, 0.25), 0.9)
        for (x, z, s) in ((-30, 45, 4), (0, 50, 5), (30, 42, 4.5), (-12, 38, 3.5), (18, 36, 3.5)):
            for dx, dz, r in ((0, 0, 3), (3, -0.5, 2.3), (-3, -0.6, 2.2), (1.5, 1.2, 2.2)):
                sphere(r * s, (x + dx * s, 120, z + dz * s), cm, scale=(1, 0.6, 0.8))
        lightarea((0, -6, 6), (D(60), 0, 0), 250, 10, (0.7, 0.8, 1.0))
    camera(*YARD_CAM[:2], lens=YARD_CAM[2])


def yard():
    _yard(False); render(OUT + 'yard.png')


def yard_storm():
    _yard(True); render(OUT + 'yard_storm.png')


CLOSE_CAM = ((0.9, -2.6, 1.05), (-0.2, 1.2, 0.45), 30)


def closeup():
    reset(); sky()
    sun((D(50), 0, D(-30)), 3.6)
    gnd((0.3, 0.55, 0.22))
    track_y(-10, 60, 0.0, 'stone')
    scatter_on_ballast_y(0.0, -4, 6, 1600, seed=8, rmin=0.04, rmax=0.07)
    trees_at([(-8, 14), (6, 18), (-11, 26), (9, 30)], 4)
    mountains(0, 170, 7, 320)
    cloud((-15, 120, 60), 2.5)
    camera(*CLOSE_CAM[:2], lens=CLOSE_CAM[2])
    render(OUT + 'closeup.png')


# cross-section: ortho camera looking +Y, 320 px/m, centre z=0.6
SEC_ORTHO = 6.0
SEC_CZ = 0.6


SLEEPERS = [k * 0.65 for k in range(-3, 4)]
TIE_Z0, TIE_Z1 = 0.8, 1.04     # sleeper bottom/top (exaggerated diagram depth)


def section_layout():
    random.seed(21)
    stones = []
    tries = 0
    while tries < 80000 and len(stones) < 900:
        tries += 1
        r = random.uniform(0.08, 0.14)
        x = random.uniform(-2.1, 2.1); z = random.uniform(r * 0.6, 0.98)
        if any(abs(x - xs) < 0.12 + r * 0.95 + 0.02 and z + r * 0.85 > TIE_Z0 for xs in SLEEPERS):
            continue
        if any((x - a) ** 2 + (z - b) ** 2 < (r + c + 0.025) ** 2 for a, b, c in stones):
            continue
        stones.append((x, z, r))
    return stones


def section():
    """side cut along the track: x = along track, sleepers end-on."""
    reset()
    sky(top=(0.05, 0.07, 0.14), bottom=(0.16, 0.2, 0.3), strength=0.4)
    sun((D(35), 0, D(10)), 3.0, (0.9, 0.95, 1.0))
    lightarea((0, -6, 3), (D(70), 0, 0), 350, 8)
    soil = noisy_mat('soil', (0.2, 0.12, 0.06), (0.28, 0.17, 0.09), 2.0, 0.95, 0.2)
    box((8, 2, 3.0), (0, 0.8, -1.5), soil)
    box((8, 0.5, 1.0), (0, 0.55, 0.5), mat('gap', (0.07, 0.07, 0.08), 0.9))
    ms = stone_mats()
    stones = section_layout()
    random.seed(5)
    for (x, z, r) in stones:
        stone((x, 0.0, z), r, random.choice(ms), sc=(random.uniform(0.95, 1.1), 0.7, random.uniform(0.85, 1.0)))
    json.dump(stones, open(OUT + 'section_stones.json', 'w'))
    tie = mat('tie', (0.36, 0.24, 0.14), 0.85)
    for xs in SLEEPERS:
        box((0.24, 0.6, TIE_Z1 - TIE_Z0), (xs, 0.0, (TIE_Z0 + TIE_Z1) / 2), tie, bevel=0.01)
    rs = mat('railsec', (0.3, 0.3, 0.33), 0.45, 0.4)
    box((8, 0.3, 0.04), (0, 0, TIE_Z1 + 0.02), rs)
    box((8, 0.06, 0.2), (0, 0, TIE_Z1 + 0.14), rs)
    box((8, 0.14, 0.09), (0, 0, TIE_Z1 + 0.285), rs)
    camera((0, -20, SEC_CZ), (0, 0, SEC_CZ), ortho=SEC_ORTHO)
    render(OUT + 'section.png')


SIDE_CAM = ((0, -30, 2.4), (0, 0, 1.6), 30)


def _side(mud=False):
    reset()
    sky(top=(0.35, 0.55, 0.9), bottom=(0.98, 0.85, 0.7), strength=0.6)
    sun((D(70), 0, D(-60)), 4.0, (1.0, 0.9, 0.75))
    gnd((0.28, 0.5, 0.2))
    if not mud:
        ballast_x(-120, 120, 0.0)
        track_x(-120, 120, 0.0, 'none')
        random.seed(7)
        for i in range(30):
            plane((random.uniform(1, 3), random.uniform(0.6, 1.5)), (random.uniform(-25, 25), random.uniform(-10, -3), 0.01), mat('puddle', (0.12, 0.13, 0.16), 0.03, 0.2))
    else:
        mudm = noisy_mat('mud', (0.26, 0.13, 0.04), (0.36, 0.2, 0.07), 0.8, 0.5, 0.4)
        box((240, 30, 0.3), (0, -9, 0.15), mudm)
        random.seed(8)
        for i in range(70):
            plane((random.uniform(1, 4), random.uniform(0.6, 2)), (random.uniform(-30, 30), random.uniform(-22, 5.5), 0.305), mat('mudpud', (0.2, 0.1, 0.03), 0.12, 0.0))
        sag = lambda x: -0.55 * math.exp(-((x - 3.0) / 7.0) ** 2) - 0.1
        sink = lambda x: D(8) * math.sin(x * 2.3) * math.exp(-((x - 3.0) / 9.0) ** 2)
        track_x(-120, 120, 0.0, 'mud', sag=sag, sink=sink)
    random.seed(12)
    for i in range(60):
        if random.random() < 0.6:
            tree((-120 + i * 4 + random.uniform(-1, 1), random.uniform(10, 18), 0), 2.6, random.uniform(0.9, 1.3))
    mountains(0, 170, 8, 380, seed=5)
    cloud((-20, 150, 50), 3); cloud((25, 160, 65), 3.5)
    camera(*SIDE_CAM[:2], lens=SIDE_CAM[2])


def side_hero():
    _side(False); render(OUT + 'side_hero.png')


def side_mud():
    _side(True); render(OUT + 'side_mud.png')


# ---------------- sprites ----------------
def bogie(root, x, m):
    box((3.0, 2.2, 0.35), (x, 0, 0.75), m, root)
    for dx in (-0.95, 0.95):
        for s in (1, -1):
            cyl(0.48, 0.15, (x + dx, s * 0.72, 0.48), mat('wheelc', (0.15, 0.15, 0.16), 0.5, 0.5), rot=(D(90), 0, 0), parent=root)
            cyl(0.2, 0.17, (x + dx, s * 0.72, 0.48), mat('hubc', (0.75, 0.15, 0.1), 0.4), rot=(D(90), 0, 0), parent=root)


def loco(name='loco'):
    root = empty(name)
    body = mat('loco', (0.98, 0.72, 0.05), 0.35, 0.1)
    red = mat('locored', (0.8, 0.1, 0.08), 0.4)
    dark = mat('dark', (0.08, 0.08, 0.09), 0.6)
    box((15.0, 3.0, 0.4), (0, 0, 1.15), dark, root)
    box((10.5, 2.6, 2.6), (-1.9, 0, 2.65), body, root, bevel=0.15)
    box((3.4, 3.0, 3.3), (5.0, 0, 3.0), body, root, bevel=0.2)
    box((10.5, 2.62, 0.35), (-1.9, 0, 1.75), red, root)
    box((3.42, 3.02, 0.35), (5.0, 0, 1.75), red, root)
    for y in (-1.51, 1.51):
        box((1.6, 0.04, 1.0), (5.2, y, 3.7), glass(), root)
    box((0.04, 2.4, 1.0), (6.71, 0, 3.7), glass(), root)
    box((0.08, 0.5, 0.3), (6.75, 0, 2.4), mat('hl', (1, 1, 0.9), 0.2, emit=(1, 1, 0.85), estr=3), root)
    box((0.6, 0.6, 0.5), (-4.0, 0, 4.15), dark, root)
    box((0.4, 2.9, 0.3), (7.55, 0, 1.0), dark, root)
    for x in (-5.0, 3.8):
        bogie(root, x, dark)
    text('FREIGHT', (-1.9, -1.32, 2.7), (0, -1, 0), 0.9, mat('locotxt', (0.1, 0.1, 0.1), 0.4), parent=root, font=FONT)
    return root


def wagon(name='wagon'):
    root = empty(name)
    body = mat('wagon', (0.62, 0.2, 0.12), 0.55)
    dark = mat('dark', (0.08, 0.08, 0.09), 0.6)
    box((14.0, 2.8, 0.35), (0, 0, 1.15), dark, root)
    box((13.6, 3.0, 3.1), (0, 0, 2.9), body, root, bevel=0.08)
    for x in (-6.3, -4.5, -2.7, 2.7, 4.5, 6.3):
        box((0.08, 3.04, 3.0), (x, 0, 2.9), mat('rib', (0.5, 0.15, 0.1), 0.5), root)
    box((2.6, 3.06, 2.6), (0, 0, 2.8), mat('door', (0.5, 0.52, 0.55), 0.5, 0.3), root)
    for x in (-4.8, 4.8):
        bogie(root, x, dark)
    return root


def sprites():
    def setup(res, ortho, camloc, target):
        s = reset()
        sky()
        sun((D(50), D(10), D(-40)), 4.0)
        s.render.film_transparent = True
        s.render.resolution_x = res[0]; s.render.resolution_y = res[1]
        camera(camloc, target, ortho=ortho)
    # side 60 px/m: 1080x360 => 18m x 6m; drives toward +X; rail top (z=0) at px (540, 336)
    for nm, fn in (('loco', loco), ('wagon', wagon)):
        setup((1080, 360), 18.0, (0, -50, 2.6), (0, 0, 2.6))
        fn()
        render(SP + 'side_' + nm + '.png')


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
