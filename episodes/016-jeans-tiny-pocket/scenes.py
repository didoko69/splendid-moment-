import sys, math, random, os
sys.path.insert(0, '/home/claude/ep016')
from lib3d import *
import lib3d

OUT = '/home/claude/ep016/renders/'
SP = '/home/claude/ep016/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')
_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
    _render(path)

INKM = (0.05, 0.05, 0.06)
THREAD = (0.9, 0.48, 0.1)
COPPER = (0.85, 0.42, 0.2)

# ---------------- denim ----------------
def denim(name='denim', dark=(0.02, 0.055, 0.17), light=(0.075, 0.17, 0.38), scale=9.0):
    key = ('denim', name)
    if key in lib3d.MATS: return lib3d.MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.bands_direction = 'DIAGONAL'
    wv.inputs['Scale'].default_value = scale * 0.35; wv.inputs['Distortion'].default_value = 1.2
    wv.inputs['Detail Scale'].default_value = 6
    no = nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 0.55; no.inputs['Detail'].default_value = 5
    fi = nt.nodes.new('ShaderNodeTexNoise'); fi.inputs['Scale'].default_value = 14; fi.inputs['Detail'].default_value = 3
    for n in (wv, no, fi): nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
    def mth(op, a, b_):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op
        for i, v in enumerate((a, b_)):
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: nt.links.new(v, n.inputs[i])
        return n.outputs[0]
    f = mth('ADD', mth('MULTIPLY', wv.outputs['Fac'], 0.35), mth('MULTIPLY', no.outputs['Fac'], 0.75))
    f = mth('ADD', f, mth('MULTIPLY', fi.outputs['Fac'], 0.25))
    rp = nt.nodes.new('ShaderNodeValToRGB')
    rp.color_ramp.elements[0].position = 0.35; rp.color_ramp.elements[0].color = (*dark, 1)
    rp.color_ramp.elements[1].position = 1.0; rp.color_ramp.elements[1].color = (*light, 1)
    nt.links.new(f, rp.inputs[0]); nt.links.new(rp.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.95
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.35; bp.inputs['Distance'].default_value = 0.12
    nt.links.new(f, bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    lib3d.MATS[key] = m
    return m

def bez(p0, p1, p2, p3, n=30):
    out = []
    for i in range(n + 1):
        u = i / n; v = 1 - u
        out.append(tuple(v**3 * a + 3 * v*v*u * b + 3 * v*u*u * c + u**3 * d for a, b, c, d in zip(p0, p1, p2, p3)))
    return out

def sheet(pts, y, m, thick=0.06, bevel=0.05):
    """flat cloth panel: closed polygon in (x, z), facing -Y at depth y"""
    cu = bpy.data.curves.new('sheet', 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = thick; cu.bevel_depth = bevel; cu.bevel_resolution = 2
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for q, (x, z) in zip(sp.points, pts): q.co = (x, z, 0, 1)
    sp.use_cyclic_u = True
    o = bpy.data.objects.new('sheet', cu); o.rotation_euler = (D(90), 0, 0); o.location = (0, y, 0)
    o.data.materials.append(m)
    bpy.context.scene.collection.objects.link(o)
    return o

def stitches(pts, y, step=0.34, ln=0.22, r=0.05):
    m = mat('thread', THREAD, 0.7)
    segs = list(zip(pts, pts[1:])); acc = 0.0; nxt = 0.1; obs = []
    for (a, b) in segs:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        while nxt <= acc + L and L > 0:
            u = (nxt - acc) / L
            x, z = a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            obs.append(box((ln, 0.07, r * 2), (x, y, z), m, rot=(0, -ang, 0), bevel=0.03))
            nxt += step
        acc += L
    return obs

def rivet(x, z, y):
    c = mat('copper', COPPER, 0.25, 0.9)
    cyl(0.3, 0.1, (x, y, z), c, rot=(D(90), 0, 0), verts=40)
    sphere(0.17, (x, y - 0.05, z), c, scale=(1, 0.6, 1))

SCOOP = bez((4.5, 4.0), (4.2, -1.4), (1.8, -3.7), (-5.0, -4.2))
TP = (-3.6, 1.6, 1.4)          # tiny pocket x0, x1, top z
CLOSE_CAM = ((0.6, -30, 0.6), (0.0, 0.0, 0.0), 54)

def jeans_parts(overlay=False):
    dm = denim()
    dk = denim('denim2', (0.014, 0.04, 0.12), (0.055, 0.125, 0.28))
    back = []
    # facing (what you see inside the scoop), outer back panel, waistband, shirt
    sheet([(-9, -14), (9, -14), (9, 5), (-9, 5)], 0.25, dk)
    if not overlay:
        sheet([(-9, -14), (-5.0, -14), (-5.0, 4.4), (-9, 4.4)], -0.12, dm)
    # front panel with the scooped opening
    sheet(SCOOP + [(-5.0, -14), (12, -14), (12, 4.0)], -0.45, dm)
    off = lambda k: [(x + k * 0.72, z - k * 0.72) for x, z in SCOOP]
    # offset along the curve normal
    def offs(pts, k):
        out = []
        for i, (x, z) in enumerate(pts):
            a = pts[max(0, i - 1)]; b = pts[min(len(pts) - 1, i + 1)]
            tx, tz = b[0] - a[0], b[1] - a[1]; L = math.hypot(tx, tz)
            out.append((x - tz / L * k, z + tx / L * k))
        return out
    stitches(offs(SCOOP, 0.28), -0.58); stitches(offs(SCOOP, 0.62), -0.58)
    # side seam
    stitches([(-4.7, -4.6), (-4.7, -14)], -0.58); stitches([(-4.35, -4.6), (-4.35, -14)], -0.58)
    # tiny pocket
    x0, x1, top = TP
    sheet([(x0, top), (x1, top), (x1 - 0.1, -7), (x0 + 0.1, -7)], -0.15, dm, 0.05, 0.06)
    stitches([(x0 + 0.2, top - 0.28), (x1 - 0.2, top - 0.28)], -0.27); stitches([(x0 + 0.2, top - 0.6), (x1 - 0.2, top - 0.6)], -0.27)
    stitches([(x0 + 0.22, top - 0.8), (x0 + 0.3, -5)], -0.27); stitches([(x1 - 0.22, top - 0.8), (x1 - 0.3, -5)], -0.27)
    rivet(x0 + 0.35, top - 0.42, -0.3); rivet(x1 - 0.35, top - 0.42, -0.3)
    rivet(4.95, 3.3, -0.6); rivet(-4.45, -4.85, -0.6)
    if not overlay:
        sheet([(-14, 4.0), (14, 4.0), (14, 7.2), (-14, 7.2)], -0.6, dm, 0.1, 0.08)
        stitches([(-12, 4.3), (12, 4.3)], -0.78); stitches([(-12, 6.9), (12, 6.9)], -0.78)
        for x in (-2.2,):
            sheet([(x, 3.5), (x + 1.2, 3.5), (x + 1.2, 7.6), (x, 7.6)], -0.85, dm, 0.08, 0.06)
            stitches([(x + 0.25, 3.8), (x + 0.25, 7.4)], -1.0); stitches([(x + 0.95, 3.8), (x + 0.95, 7.4)], -1.0)
        # checked work shirt above the belt
        box((40, 0.2, 8), (0, 0.2, 10), mat('shirt', (0.55, 0.07, 0.05), 0.9))
        for k in range(-8, 9):
            box((0.5, 0.22, 8), (k * 1.6, 0.17, 10), mat('shirt2', (0.2, 0.02, 0.02), 0.9))
        for k in range(4):
            box((40, 0.23, 0.5), (0, 0.16, 7.8 + k * 1.6), mat('shirt2', (0.2, 0.02, 0.02), 0.9))

def cloth_light():
    sky((0.9, 0.85, 0.75), (1.0, 0.95, 0.85), 0.75)
    sun((D(52), D(0), D(-42)), 4.2, (1.0, 0.94, 0.84))

def jeans_close():
    reset(); cloth_light(); jeans_parts()
    camera(*CLOSE_CAM[:2], lens=CLOSE_CAM[2])
    render(OUT + 'jeans_close.png')

def pocket_front():
    """only the tiny pocket + front panel (transparent elsewhere): laid over the watch so it slides INTO the pocket"""
    s = reset(); cloth_light(); jeans_parts(True)
    # hide the facing sheet so the area above the pocket stays transparent
    for o in bpy.context.scene.objects:
        if o.type == 'CURVE' and abs(o.location.y - 0.25) < 1e-6: o.hide_render = True
    s.render.film_transparent = True
    s.render.image_settings.color_mode = 'RGBA'
    camera(*CLOSE_CAM[:2], lens=CLOSE_CAM[2])
    render(OUT + 'pocket_front.png')

# ---------------- pocket watch sprite ----------------
def watch_noon(): watch(((1, 0.85, 0.17), (0, 1.3, 0.11)), 'watch_noon.png')

def watch(hands=((-4, 0.85, 0.17), (-40, 1.3, 0.11)), name='watch.png'):
    s = reset(); cloth_light()
    s.render.film_transparent = True; s.render.image_settings.color_mode = 'RGBA'
    s.render.resolution_x = 720; s.render.resolution_y = 1000
    g = mat('gold', (0.95, 0.6, 0.16), 0.22, 0.85); ink = mat('ink', INKM, 0.5)
    R90 = (D(90), 0, 0)
    cyl(2.0, 0.5, (0, 0, 0), g, rot=R90, verts=80)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.92, minor_radius=0.2, location=(0, -0.22, 0), rotation=R90, major_segments=80)
    o = bpy.context.active_object; o.data.materials.append(g); bpy.ops.object.shade_smooth()
    cyl(1.8, 0.1, (0, -0.26, 0), mat('dial', (0.97, 0.95, 0.88), 0.5), rot=R90, verts=80)
    for h in range(12):
        a = D(h * 30)
        if h % 3 == 0:
            text(str(h or 12), (math.sin(a) * 1.32, -0.33, math.cos(a) * 1.32), (0, -1, 0), 0.62, ink, font=FONT)
        else:
            box((0.1, 0.04, 0.32), (math.sin(a) * 1.45, -0.33, math.cos(a) * 1.45), ink, rot=(0, a, 0))
    for ang, L, w in hands:
        a = D(ang); box((w, 0.05, L), (math.sin(a) * L / 2, -0.37, math.cos(a) * L / 2), ink, rot=(0, a, 0), bevel=0.02)
    cyl(0.14, 0.12, (0, -0.38, 0), g, rot=R90)
    cyl(0.28, 0.5, (0, 0, 2.3), g); cyl(0.4, 0.25, (0, 0, 2.6), g)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.55, minor_radius=0.1, location=(0, 0, 3.0), rotation=R90)
    o = bpy.context.active_object; o.data.materials.append(g); bpy.ops.object.shade_smooth()
    camera((0, -20, 0.7), (0, 0, 0.7), ortho=6.4)
    render(SP + name)

# ---------------- tailor shop ----------------
SHOP_CAM = ((0.0, -5.4, 1.6), (0.0, 0.0, 1.05), 30)
DESK_X = (-0.95, 0.95)

def jeans_folded(x, y, z, rot=0.0):
    r = empty('jf', (x, y, z), rot); dm = denim('denims', (0.02, 0.06, 0.2), (0.07, 0.17, 0.42), 60)
    box((0.5, 0.34, 0.035), (0, 0, 0.02), dm, r, bevel=0.012)
    box((0.48, 0.32, 0.035), (0.01, 0, 0.055), dm, r, bevel=0.012)
    box((0.3, 0.012, 0.004), (0, -0.1, 0.075), mat('thread', THREAD, 0.7), r)

def sewing_machine(x, y, z, flip=1):
    r = empty('sm', (x, y, z), 0); b = mat('smblack', (0.03, 0.03, 0.035), 0.25, 0.3); g = mat('gold', (0.95, 0.6, 0.16), 0.22, 0.85)
    box((0.48, 0.2, 0.04), (0, 0, 0.02), b, r, bevel=0.01)
    box((0.09, 0.1, 0.28), (flip * 0.17, 0, 0.17), b, r, bevel=0.03)
    box((0.42, 0.09, 0.09), (0, 0, 0.31), b, r, bevel=0.035)
    box((0.07, 0.08, 0.16), (-flip * 0.18, 0, 0.24), b, r, bevel=0.02)
    box((0.012, 0.012, 0.12), (-flip * 0.18, 0, 0.11), g, r)
    cyl(0.085, 0.03, (flip * 0.235, 0, 0.3), g, rot=(0, D(90), 0), parent=r)
    box((0.22, 0.004, 0.02), (0, -0.047, 0.31), g, r)

def desk(x):
    top = mat('desk', (0.5, 0.3, 0.15), 0.5); leg = mat('deskleg', (0.3, 0.17, 0.08), 0.6)
    box((1.5, 0.75, 0.06), (x, 0, 0.75), top, bevel=0.01)
    box((1.42, 0.03, 0.6), (x, -0.33, 0.43), mat('panel', (0.38, 0.22, 0.11), 0.6), bevel=0.005)
    for k in range(5): box((0.015, 0.01, 0.6), (x - 0.6 + k * 0.3, -0.35, 0.43), leg)
    for sx in (-0.7, 0.7): box((0.06, 0.7, 0.73), (x + sx, 0, 0.37), leg)
    side = -1 if x < 0 else 1
    sewing_machine(x + side * 0.45, 0.02, 0.78, side)
    jeans_folded(x - side * 0.2, -0.1, 0.78, D(8 * side))
    cyl(0.04, 0.07, (x - side * 0.58, 0.1, 0.815), mat('spool', THREAD, 0.7))

def shop_room():
    sky((0.55, 0.52, 0.48), (0.6, 0.57, 0.52), 0.35); bpy.context.scene.view_settings.exposure = -0.45
    fl = mat('floorw', (0.33, 0.2, 0.11), 0.7)
    plane((30, 30), (0, 0, 0), fl)
    for k in range(-14, 15): box((0.015, 30, 0.004), (k * 0.35, 0, 0.002), mat('gap', (0.12, 0.07, 0.04), 0.9))
    wl = [mat('wallw%d' % k, c, 0.8) for k, c in enumerate(((0.5, 0.33, 0.18), (0.46, 0.3, 0.16), (0.54, 0.36, 0.2)))]
    for k in range(16): box((20, 0.1, 0.34), (0, 3.2, 0.18 + k * 0.36), wl[k % 3], bevel=0.015)
    # window, denim shelves, sign
    box((1.5, 0.06, 1.5), (0, 3.12, 2.15), mat('frame', (0.25, 0.14, 0.07), 0.6))
    box((1.3, 0.02, 1.3), (0, 3.08, 2.15), mat('view', (0.55, 0.75, 0.95), 0.3, emit=(0.75, 0.85, 1.0), estr=1.0))
    box((0.06, 0.04, 1.3), (0, 3.06, 2.15), mat('frame', (0.25, 0.14, 0.07), 0.6)); box((1.3, 0.04, 0.06), (0, 3.06, 2.15), mat('frame', (0.25, 0.14, 0.07), 0.6))
    cols = [(0.05, 0.12, 0.35), (0.08, 0.2, 0.5), (0.03, 0.07, 0.2), (0.5, 0.1, 0.08), (0.75, 0.6, 0.35)]
    rnd = random.Random(4)
    for sx in (-2.0, 2.0):
        for k in range(3):
            z = 1.3 + k * 0.62
            box((1.5, 0.4, 0.05), (sx, 2.95, z), mat('shelf', (0.28, 0.16, 0.08), 0.6))
            for j in range(5):
                cyl(0.12, 0.42, (sx - 0.58 + j * 0.29, 2.92, z + 0.15), mat('roll%d' % (j + k), rnd.choice(cols), 0.9), rot=(D(90), 0, 0))
    box((2.2, 0.06, 0.5), (0, 3.08, 3.3), mat('signb', (0.16, 0.09, 0.05), 0.6), bevel=0.02)
    text('WORK PANTS', (0, 3.03, 3.3), (0, -1, 0), 0.28, mat('signt', (0.95, 0.75, 0.3), 0.5), font=FONT)
    for lx in (-1.4, 1.4):
        sphere(0.09, (lx, 1.2, 3.3), mat('bulb', (1, 0.9, 0.6), 0.3, emit=(1, 0.8, 0.45), estr=6))
        cyl(0.22, 0.1, (lx, 1.2, 3.42), mat('lampsh', (0.1, 0.25, 0.18), 0.4)); cyl(0.01, 2, (lx, 1.2, 4.4), mat('ink', INKM, 0.5))
    l = bpy.data.lights.new('area', 'AREA'); l.energy = 300; l.size = 4; l.color = (1, 0.9, 0.75)
    o = bpy.data.objects.new('area', l); o.location = (0, -1.5, 3.4); bpy.context.scene.collection.objects.link(o)

def shop():
    reset(); shop_room()
    for x in DESK_X: desk(x)
    camera(*SHOP_CAM[:2], lens=SHOP_CAM[2]); render(OUT + 'shop.png')

def shop_desks():
    s = reset(); shop_room()
    room = set(bpy.context.scene.objects)
    for x in DESK_X: desk(x)
    for o in room:
        if o.type in ('MESH', 'FONT'): o.is_holdout = True
    s.render.film_transparent = True
    camera(*SHOP_CAM[:2], lens=SHOP_CAM[2]); render(OUT + 'shop_desks.png')

# ---------------- mine entrance ----------------
MINE_CAM = ((0, -11.5, 2.3), (0, 0, 2.15), 30)

def rock(loc, r, seed, col=(0.36, 0.25, 0.17)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r, location=loc)
    o = bpy.context.active_object; rnd = random.Random(seed)
    from mathutils import noise
    for v in o.data.vertices:
        n = noise.noise(v.co * (1.6 / r) + Vector((seed * 3.1, 0, 0)))
        v.co *= 1 + 0.28 * n
    o.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6))
    o.data.materials.append(mat('rock%d' % (seed % 3), tuple(c * (0.85 + 0.15 * (seed % 3)) for c in col), 0.95))
    return o

def mine():
    reset()
    sky((0.2, 0.5, 0.9), (0.95, 0.85, 0.65), 0.55); sun((D(48), 0, D(-35)), 3.6, (1, 0.93, 0.8))
    ground((0.6, 0.42, 0.24))
    # hill around a timbered opening
    k = 0
    for (x, y, z, r) in ((-4.0, 3.5, 1.2, 3.1), (4.0, 3.5, 1.2, 3.1), (-2.6, 3.6, 4.2, 2.1), (2.6, 3.6, 4.2, 2.1), (0, 4.2, 5.2, 1.9), (0, 6, 6.0, 3.2),
                         (-6.5, 5, 1, 3.6), (6.5, 5, 1, 3.6), (-4.4, 6.5, 4.5, 3.4), (4.4, 6.5, 4.5, 3.4)):
        rock((x, y, z), r, k); k += 1
    box((3.4, 0.2, 4.2), (0, 4.2, 2.0), mat('void', (0.004, 0.003, 0.003), 1.0))
    wd = mat('timber', (0.42, 0.25, 0.12), 0.8); wd2 = mat('timber2', (0.33, 0.19, 0.09), 0.8)
    for s in (-1, 1):
        box((0.4, 0.45, 3.5), (s * 1.55, 0.95, 1.75), wd, rot=(0, D(-3) * s, 0), bevel=0.03)
        box((0.3, 0.3, 1.1), (s * 1.15, 0.9, 3.05), wd2, rot=(0, D(45) * s, 0), bevel=0.02)
    box((4.2, 0.5, 0.45), (0, 0.95, 3.65), wd, bevel=0.03)
    box((2.9, 0.12, 0.75), (0, 0.6, 4.35), wd2, rot=(0, D(-2), 0), bevel=0.02)
    text('MINE', (0, 0.51, 4.35), (0, -1, 0), 0.62, mat('signt', (0.97, 0.85, 0.5), 0.5), font=FONT)
    # rails + cart with ore
    st = mat('rail', (0.45, 0.42, 0.4), 0.35, 0.8)
    for s in (-1, 1): box((0.08, 20, 0.1), (s * 0.5, -6, 0.12), st)
    for j in range(18): box((1.5, 0.22, 0.08), (0, 3 - j * 0.75, 0.04), wd2)
    box((1.3, 1.5, 0.8), (0, 2.1, 0.95), mat('cart', (0.2, 0.21, 0.23), 0.5, 0.6), bevel=0.06)
    for j in range(9): rock((-0.4 + (j % 3) * 0.4, 1.7 + (j // 3) * 0.4, 1.42), 0.26, j + 20, (0.75, 0.52, 0.15))
    # barrels, TNT crates, cactus, pines
    for (x, y) in ((-3.1, -0.2), (-3.7, 0.4)):
        cyl(0.38, 0.95, (x, y, 0.48), wd)
        for z in (0.2, 0.75): cyl(0.4, 0.07, (x, y, z), st)
    for (x, y, z) in ((3.1, 0.0, 0.35), (3.5, 0.1, 1.03)):
        box((0.95, 0.7, 0.68), (x, y, z), mat('crate', (0.7, 0.12, 0.07), 0.7), bevel=0.02)
        text('TNT', (x, y - 0.36, z), (0, -1, 0), 0.36, mat('signt2', (1, 0.95, 0.85), 0.5), font=FONT)
    for j, (x, y) in enumerate(((-2.4, -2.6), (2.6, -3.0), (-3.2, -4.5), (1.9, 0.2), (3.0, -5.2))): rock((x, y, 0.05), 0.25, j + 40)
    cloud((-7, 40, 21), 0.9); cloud((8, 45, 25), 1.0)
    camera(*MINE_CAM[:2], lens=MINE_CAM[2]); render(OUT + 'mine.png')

# ---------------- tunnel, side-on, 2 screens wide ----------------
TUN_ORTHO = 9.0      # metres across 2160 px -> 240 px/m, 8 m tall
def tunnel():
    s = reset(); s.render.resolution_x = 2160
    sky((0.02, 0.02, 0.02), (0.02, 0.02, 0.02), 0.22)
    cam_z = 1.9
    rnd = random.Random(2)
    for k in range(150):
        rock((rnd.uniform(-6, 6), 1.6 + rnd.uniform(0, 0.5), rnd.uniform(-2.5, 7)), rnd.uniform(0.5, 0.95), k, (0.34, 0.24, 0.18))
    plane((40, 40), (0, -8, 0), mat('dirt', (0.3, 0.2, 0.13), 0.95))
    plane((40, 30), (0, 2.6, 4), mat('backr', (0.12, 0.08, 0.055), 1.0), rot=(D(90), 0, 0))
    for k in range(26): rock((rnd.uniform(-5, 5), rnd.uniform(-8, -1.8), 0.0), rnd.uniform(0.08, 0.24), k + 200, (0.34, 0.24, 0.18))
    l = bpy.data.lights.new('a', 'AREA'); l.energy = 420; l.size = 7; l.color = (1, 0.8, 0.55)
    o = bpy.data.objects.new('a', l); o.location = (0, -5, 5); bpy.context.scene.collection.objects.link(o)
    wd = mat('timber', (0.42, 0.25, 0.12), 0.8)
    for x in (-3.6, -1.2, 1.2, 3.6):
        box((0.32, 0.32, 3.5), (x, 0.75, 1.75), wd, bevel=0.03)
        for sg in (-1, 1): box((0.2, 0.2, 0.9), (x + sg * 0.33, 0.75, 3.1), wd, rot=(0, D(45) * sg, 0), bevel=0.02)
    box((40, 0.4, 0.34), (0, 0.75, 3.6), wd, bevel=0.03)
    for x in (-2.4, 0, 2.4):
        cyl(0.012, 0.5, (x, 0.4, 3.25), mat('ink', INKM, 0.5))
        sphere(0.13, (x, 0.4, 2.92), mat('lan', (1, 0.8, 0.4), 0.3, emit=(1, 0.7, 0.3), estr=8)); cyl(0.16, 0.05, (x, 0.4, 3.06), mat('ink', INKM, 0.5))
        l = bpy.data.lights.new('p', 'POINT'); l.energy = 130; l.color = (1, 0.72, 0.4); l.shadow_soft_size = 0.2
        o = bpy.data.objects.new('p', l); o.location = (x, -0.5, 2.8); bpy.context.scene.collection.objects.link(o)
    st = mat('rail', (0.45, 0.42, 0.4), 0.35, 0.8)
    box((40, 0.07, 0.1), (0, -0.9, 0.12), st); box((40, 0.07, 0.1), (0, -0.3, 0.12), st)
    for k in range(-12, 13): box((0.2, 1.0, 0.07), (k * 0.5, -0.6, 0.03), wd)
    camera((0, -20, cam_z + 6), (0, 0, cam_z), ortho=TUN_ORTHO); render(OUT + 'tunnel.png')

if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
