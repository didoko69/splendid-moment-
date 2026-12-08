import bpy, math, random
from mathutils import Vector, Matrix

MATS = {}

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = 20
    s.cycles.use_denoising = True
    try:
        s.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    s.cycles.max_bounces = 4
    s.cycles.diffuse_bounces = 2
    s.cycles.glossy_bounces = 2
    s.cycles.transmission_bounces = 2
    s.render.resolution_x = 1080
    s.render.resolution_y = 1920
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = 'PNG'
    s.view_settings.view_transform = 'Standard'
    s.view_settings.look = 'None'
    s.view_settings.exposure = -0.15
    world = bpy.data.worlds.new('W')
    s.world = world
    world.use_nodes = True
    return s

def sky(top=(0.18, 0.45, 0.9), bottom=(0.7, 0.85, 1.0), strength=0.55):
    w = bpy.context.scene.world
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    light = nt.nodes.new('ShaderNodeBackground')
    light.inputs[0].default_value = (0.75, 0.85, 1.0, 1)
    light.inputs[1].default_value = strength
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Window'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (*bottom, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (*top, 1)
    nt.links.new(sep.outputs[1], ramp.inputs[0])
    camb = nt.nodes.new('ShaderNodeBackground')
    camb.inputs[1].default_value = 1.0
    nt.links.new(ramp.outputs[0], camb.inputs[0])
    lp = nt.nodes.new('ShaderNodeLightPath')
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0])
    nt.links.new(light.outputs[0], mix.inputs[1])
    nt.links.new(camb.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])

def mat(name, color, rough=0.5, metal=0.0, emit=None, estr=3.0):
    key = (name, tuple(color), rough, metal, emit)
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit is not None:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = estr
    MATS[key] = m
    return m

def _link(o, parent=None):
    bpy.context.scene.collection.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o

def empty(name, loc=(0, 0, 0), rotz=0.0):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    e.rotation_euler = (0, 0, rotz)
    return _link(e)

def box(size, loc, m, parent=None, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    o = bpy.context.active_object
    o.scale = size
    o.location = loc
    o.rotation_euler = rot
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        md = o.modifiers.new('b', 'BEVEL')
        md.width = bevel
        md.segments = 3
        md.limit_method = 'NONE'
    o.data.materials.append(m)
    if parent is not None:
        o.parent = parent
    return o

def cyl(r, depth, loc, m, rot=(0, 0, 0), parent=None, verts=32):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.active_object
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    if parent is not None:
        o.parent = parent
    return o

def sphere(r, loc, m, parent=None, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=24, ring_count=12)
    o = bpy.context.active_object
    o.scale = scale
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    if parent is not None:
        o.parent = parent
    return o

def text(body, loc, normal, size, m, parent=None, mirror=False, font=None, extrude=0.01):
    cu = bpy.data.curves.new('t', 'FONT')
    cu.body = body
    cu.size = size
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.extrude = extrude
    if font:
        cu.font = bpy.data.fonts.load(font, check_existing=True)
    o = bpy.data.objects.new('t', cu)
    n = Vector(normal).normalized()
    up = Vector((0, 0, 1))
    right = (-n).cross(up).normalized()
    M = Matrix((right, up, n)).transposed()
    o.rotation_euler = M.to_euler()
    o.location = loc
    if mirror:
        o.scale = (-1, 1, 1)
    o.data.materials.append(m)
    return _link(o, parent)

FONT = '/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf'

def wheel(loc, parent, r=0.45, w=0.3, side=1):
    t = cyl(r, w, loc, mat('tire', (0.03, 0.03, 0.03), 0.8), rot=(math.pi / 2, 0, 0), parent=parent)
    h = cyl(r * 0.55, w + 0.02, loc, mat('hub', (0.7, 0.7, 0.72), 0.3, 0.8), rot=(math.pi / 2, 0, 0), parent=parent)
    return t

GLASS = None
def glass():
    return mat('glass', (0.05, 0.08, 0.12), 0.05, 0.3)

def ambulance(name, loc=(0, 0, 0), rotz=0.0, backwards_front=True, lights_on=True, accent=(0.8, 0.05, 0.05)):
    """front faces local +X. length ~5.6"""
    root = empty(name, loc, rotz)
    white = mat('amb_white', (0.92, 0.92, 0.9), 0.35)
    red = mat('acc_%s' % name, accent, 0.4)
    dark = mat('dark', (0.08, 0.08, 0.09), 0.6)
    # rear box
    box((3.6, 2.3, 2.5), (-1.0, 0, 1.75), white, root, bevel=0.08)
    # cab
    box((1.9, 2.2, 1.6), (1.75, 0, 1.3), white, root, bevel=0.1)
    # hood
    box((0.8, 2.15, 0.9), (3.05, 0, 0.95), white, root, bevel=0.12)
    # windshield
    box((0.05, 1.9, 0.75), (2.72, 0, 1.75), glass(), root, rot=(0, -0.35, 0))
    # side windows
    for s in (1, -1):
        box((1.1, 0.04, 0.6), (1.9, s * 1.11, 1.75), glass(), root)
        # stripe
        box((5.4, 0.04, 0.22), (0.3, s * 1.16, 1.05), red, root)
        # red cross
        box((0.9, 0.05, 0.28), (-1.0, s * 1.16, 2.1), red, root)
        box((0.28, 0.05, 0.9), (-1.0, s * 1.16, 2.1), red, root)
        text('AMBULANCE', (-1.0, s * 1.19, 1.45), (0, s, 0), 0.38, red, root, font=FONT)
    # bumper + grille
    box((0.25, 2.2, 0.3), (3.45, 0, 0.55), dark, root, bevel=0.05)
    box((0.04, 1.2, 0.35), (3.46, 0, 0.95), dark, root)
    # headlights
    for s in (1, -1):
        box((0.05, 0.35, 0.18), (3.46, s * 0.82, 0.98), mat('hl', (1, 1, 0.9), 0.2, emit=(1, 1, 0.85), estr=2), root)
    # front text on hood front (above grille)
    text('AMBULANCE', (3.47, 0, 1.28), (1, 0, 0), 0.24, red, root, mirror=backwards_front, font=FONT)
    # light bar
    box((0.35, 1.6, 0.18), (1.9, 0, 2.2), dark, root, bevel=0.03)
    em_r = mat('lr', (1, 0.1, 0.1), 0.3, emit=(1, 0.05, 0.05), estr=6 if lights_on else 0.5)
    em_b = mat('lb', (0.1, 0.3, 1), 0.3, emit=(0.1, 0.3, 1), estr=6 if lights_on else 0.5)
    box((0.3, 0.7, 0.16), (1.9, 0.4, 2.33), em_r, root, bevel=0.04)
    box((0.3, 0.7, 0.16), (1.9, -0.4, 2.33), em_b, root, bevel=0.04)
    # wheels
    for x in (2.4, -1.9):
        for s in (1, -1):
            wheel((x, s * 1.05, 0.45), root)
    return root

def car(name, loc, rotz, color):
    root = empty(name, loc, rotz)
    paint = mat('paint_%s' % name, color, 0.3, 0.2)
    box((4.2, 1.85, 0.7), (0, 0, 0.75), paint, root, bevel=0.15)
    box((2.2, 1.7, 0.65), (-0.2, 0, 1.4), paint, root, bevel=0.15)
    box((2.0, 1.74, 0.5), (-0.2, 0, 1.42), glass(), root)
    box((0.05, 1.5, 0.4), (2.11, 0, 0.8), mat('dark', (0.08, 0.08, 0.09), 0.6), root)
    for s in (1, -1):
        box((0.05, 0.3, 0.15), (2.1, s * 0.7, 0.85), mat('hl', (1, 1, 0.9), 0.2, emit=(1, 1, 0.85), estr=2), root)
        box((0.05, 0.3, 0.15), (-2.1, s * 0.7, 0.85), mat('tl', (0.8, 0, 0), 0.2, emit=(1, 0, 0), estr=2), root)
    for x in (1.35, -1.35):
        for s in (1, -1):
            wheel((x, s * 0.88, 0.38), root, r=0.38, w=0.25)
    return root

def truck(name, loc, rotz, color=(0.15, 0.35, 0.7)):
    root = empty(name, loc, rotz)
    paint = mat('truckpaint', color, 0.35)
    box((2.2, 2.4, 2.4), (2.9, 0, 1.7), paint, root, bevel=0.1)
    box((0.05, 2.0, 0.9), (4.01, 0, 2.2), glass(), root)
    box((6.5, 2.5, 3.0), (-1.6, 0, 2.1), mat('trailer', (0.85, 0.82, 0.75), 0.5), root, bevel=0.05)
    box((6.4, 0.05, 0.4), (-1.6, 1.26, 1.2), mat('tstripe', (0.9, 0.5, 0.1), 0.4), root)
    box((6.4, 0.05, 0.4), (-1.6, -1.26, 1.2), mat('tstripe', (0.9, 0.5, 0.1), 0.4), root)
    for x in (3.0, -0.5, -3.8):
        for s in (1, -1):
            wheel((x, s * 1.1, 0.5), root, r=0.5, w=0.35)
    return root

def tree(loc, h=3.0, scale=1.0):
    trunk = cyl(0.18 * scale, h * scale, (loc[0], loc[1], h * scale / 2), mat('trunk', (0.35, 0.22, 0.12), 0.8))
    g = random.choice([(0.18, 0.5, 0.15), (0.22, 0.55, 0.18), (0.15, 0.45, 0.2)])
    sphere(1.3 * scale, (loc[0], loc[1], h * scale + 0.6 * scale), mat('leaf%d' % int(g[1] * 100), g, 0.8), scale=(1, 1, 1.1))

def building(loc, size, color, win=True, rotz=0.0, lit=False):
    root = empty('bld', loc, rotz)
    box(size, (0, 0, size[2] / 2), mat('bld_%s' % str(color), color, 0.7), root)
    if win:
        wm = mat('win', (0.55, 0.7, 0.85), 0.1, 0.3) if not lit else mat('winlit', (1, 0.9, 0.6), 0.3, emit=(1, 0.85, 0.55), estr=1.5)
        nx = max(1, int(size[0] / 1.6))
        nz = max(1, int((size[2] - 1) / 1.8))
        for i in range(nx):
            for j in range(nz):
                x = -size[0] / 2 + (i + 0.5) * size[0] / nx
                z = 1.2 + j * 1.8
                if z + 0.6 > size[2]:
                    continue
                box((0.9, 0.06, 1.0), (x, -size[1] / 2 - 0.02, z), wm, root)
    return root

def sun(rot=(math.radians(50), 0, math.radians(30)), energy=4.0, color=(1, 0.97, 0.9)):
    l = bpy.data.lights.new('sun', 'SUN')
    l.energy = energy
    l.color = color
    l.angle = math.radians(3)
    o = bpy.data.objects.new('sun', l)
    o.rotation_euler = rot
    return _link(o)

def camera(loc, target, lens=28, ortho=None):
    c = bpy.data.cameras.new('cam')
    c.lens = lens
    c.clip_end = 2000
    if ortho:
        c.type = 'ORTHO'
        c.ortho_scale = ortho
    o = bpy.data.objects.new('cam', c)
    _link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = o
    return o

def plane(size, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = (size[0], size[1], 1)
    o.data.materials.append(m)
    return o

def road(length, width, loc=(0, 0, 0), along='x', lanes=2, dashed=True):
    asphalt = mat('asphalt', (0.12, 0.12, 0.13), 0.85)
    line = mat('line', (0.95, 0.95, 0.9), 0.6)
    yl = mat('yline', (0.95, 0.75, 0.1), 0.6)
    if along == 'x':
        plane((length, width), (loc[0], loc[1], 0.001), asphalt)
        for k in range(1, lanes):
            y = loc[1] - width / 2 + k * width / lanes
            n = int(length / 6)
            for i in range(n):
                box((3, 0.15, 0.01), (loc[0] - length / 2 + i * 6 + 1.5, y, 0.006), line)
        box((length, 0.15, 0.01), (loc[0], loc[1] - width / 2 + 0.3, 0.006), line)
        box((length, 0.15, 0.01), (loc[0], loc[1] + width / 2 - 0.3, 0.006), line)
    else:
        plane((width, length), (loc[0], loc[1], 0.001), asphalt)
        for k in range(1, lanes):
            x = loc[0] - width / 2 + k * width / lanes
            n = int(length / 6)
            for i in range(n):
                box((0.15, 3, 0.01), (x, loc[1] - length / 2 + i * 6 + 1.5, 0.006), line)
        box((0.15, length, 0.01), (loc[0] - width / 2 + 0.3, loc[1], 0.006), line)
        box((0.15, length, 0.01), (loc[0] + width / 2 - 0.3, loc[1], 0.006), line)

def ground(color=(0.25, 0.5, 0.18), size=2000):
    plane((size, size), (0, 0, -0.01), mat('grass%s' % str(color), color, 0.9))

def cloud(loc, s=1.0):
    m = mat('cloud', (1, 1, 1), 0.9, emit=(1, 1, 1), estr=0.6)
    for dx, dz, r in ((0, 0, 3), (3, -0.5, 2.3), (-3, -0.6, 2.2), (1.5, 1.2, 2.2)):
        sphere(r * s, (loc[0] + dx * s, loc[1], loc[2] + dz * s), m, scale=(1, 0.6, 0.8))

def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

def airplane(name, loc=(0, 0, 0), rotz=0.0, accent=(0.1, 0.3, 0.8), gear=True, zc=3.0, windows=True):
    """Airliner, nose = local +X, ~32 m long. loc = ground point; fuselage axis at z=zc above loc."""
    root = empty(name, loc, rotz)
    white = mat('plane_white', (0.93, 0.93, 0.95), 0.3, 0.05)
    acc = mat('plane_acc_%s' % name, accent, 0.35, 0.1)
    grey = mat('plane_grey', (0.6, 0.62, 0.66), 0.35, 0.5)
    dark = mat('dark', (0.08, 0.08, 0.09), 0.6)
    win = mat('plane_win', (0.05, 0.07, 0.1), 0.1, 0.2)
    r = 2.0
    cyl(r, 24, (0, 0, zc), white, rot=(0, math.pi / 2, 0), parent=root, verts=48)
    sphere(r, (12, 0, zc), white, parent=root, scale=(1.9, 1, 1))
    bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=0.45, depth=7, vertices=48, location=(-15.5, 0, zc + 0.6), rotation=(0, -math.pi / 2 + 0.17, 0))
    o = bpy.context.active_object; o.data.materials.append(white); bpy.ops.object.shade_smooth(); o.parent = root
    # belly stripe + cheat line
    for s in (1, -1):
        box((25, 0.1, 0.32), (-0.5, s * 1.985, zc - 0.25), acc, root)
        box((25, 0.1, 0.12), (-0.5, s * 1.94, zc - 0.62), acc, root)
        if windows:
            x = -10.5
            while x < 9.6:
                box((0.36, 0.12, 0.5), (x, s * 1.95, zc + 0.42), win, root, bevel=0.12)
                x += 0.95
        # cockpit windows
        for k, (dx, dy) in enumerate(((14.6, 0.75), (14.2, 1.35))):
            box((0.6, 0.5, 0.42), (dx, s * dy, zc + 0.75), win, root, rot=(0, 0, s * (0.6 + 0.4 * k)), bevel=0.06)
        # door
        box((0.9, 0.08, 1.7), (11.0, s * 1.97, zc + 0.05), mat('door_line', (0.75, 0.76, 0.8), 0.4), root, bevel=0.1)
        # wings
        box((5.5, 13, 0.4), (-1.0 - 2.2, s * 8.2, zc - 1.1), white, root, rot=(s * 0.08, 0, s * 0.35), bevel=0.1)
        # engines
        cyl(0.95, 3.4, (1.0, s * 6.0, zc - 2.0), grey, rot=(0, math.pi / 2, 0), parent=root)
        cyl(0.8, 0.1, (2.72, s * 6.0, zc - 2.0), dark, rot=(0, math.pi / 2, 0), parent=root)
        box((2.0, 0.35, 0.9), (-0.2, s * 6.0, zc - 1.2), white, root)
        # tailplanes
        box((3.0, 5.2, 0.25), (-17.5, s * 2.8, zc + 0.9), white, root, rot=(0, 0, s * 0.4), bevel=0.05)
    # fin
    box((3.6, 0.35, 5.6), (-15.9, 0, zc + 3.4), acc, root, rot=(0, -0.62, 0), bevel=0.1)
    box((5.5, 0.38, 1.2), (-15.0, 0, zc + 1.4), acc, root, bevel=0.1)
    if gear:
        for gx, gy in ((11.0, 0), (-1.5, 1.3), (-1.5, -1.3)):
            box((0.25, 0.25, zc - 1.6), (gx, gy, (zc - 1.6) / 2 + 0.4), grey, root)
            for s in (1, -1):
                cyl(0.45, 0.35, (gx, gy + s * 0.3, 0.45), mat('tire', (0.03, 0.03, 0.03), 0.8), rot=(math.pi / 2, 0, 0), parent=root)
    return root

def tanker(name, loc=(0, 0, 0), rotz=0.0, cab=(0.15, 0.35, 0.75), label='MILK'):
    """Milk tanker, front = local +X. Spans x -5.1..5.3 (~10.4 m). Tank: x -5.0..2.6, axis z=2.05, r=1.15."""
    root = empty(name, loc, rotz)
    paint = mat('cab_%s' % name, cab, 0.35)
    steel = mat('tank_steel', (0.82, 0.84, 0.88), 0.22, 0.85)
    dark = mat('dark', (0.08, 0.08, 0.09), 0.6)
    # chassis
    box((10.0, 1.6, 0.35), (0.1, 0, 0.75), dark, root)
    # tank (cylinder along X) with rounded ends
    cyl(1.15, 7.0, (-1.2, 0, 2.05), steel, rot=(0, math.pi / 2, 0), parent=root, verts=48)
    for x in (-4.7, 2.3):
        sphere(1.15, (x, 0, 2.05), steel, parent=root, scale=(0.3, 1, 1))
    # bands + ladder + hatch
    for x in (-3.6, -1.2, 1.2):
        cyl(1.17, 0.12, (x, 0, 2.05), mat('band', (0.6, 0.62, 0.66), 0.3, 0.8), rot=(0, math.pi / 2, 0), parent=root, verts=48)
    cyl(0.35, 0.25, (-1.2, 0, 3.25), mat('band', (0.6, 0.62, 0.66), 0.3, 0.8), parent=root)
    # side label
    for s in (1, -1):
        text(label, (-1.2, s * 1.18, 2.1), (0, s, 0), 0.9, mat('lbl_%s' % name, cab, 0.4), root, font=FONT, extrude=0.02)
    # cab
    box((2.3, 2.4, 2.3), (4.0, 0, 1.85), paint, root, bevel=0.12)
    box((0.9, 2.3, 1.0), (4.9, 0, 1.2), paint, root, bevel=0.15)
    box((0.05, 2.0, 0.85), (5.17, 0, 2.45), glass(), root, rot=(0, -0.15, 0))
    for s in (1, -1):
        box((1.0, 0.04, 0.75), (4.3, s * 1.21, 2.45), glass(), root)
        box((0.05, 0.35, 0.18), (5.36, s * 0.8, 1.2), mat('hl', (1, 1, 0.9), 0.2, emit=(1, 1, 0.85), estr=2), root)
    box((0.3, 2.4, 0.35), (5.3, 0, 0.7), dark, root, bevel=0.05)
    cyl(0.12, 1.4, (3.0, 0.95, 3.2), mat('chrome', (0.8, 0.8, 0.82), 0.2, 1.0), parent=root)
    for x in (4.3, -2.6, -3.9):
        for s in (1, -1):
            wheel((x, s * 1.0, 0.52), root, r=0.52, w=0.36)
    return root

def pine(loc, h=5.0, snow=True):
    trunk = cyl(0.2, h * 0.3, (loc[0], loc[1], h * 0.15), mat('trunk', (0.35, 0.22, 0.12), 0.8))
    g = mat('pine', (0.08, 0.3, 0.14), 0.8)
    sm = mat('snow', (0.95, 0.97, 1.0), 0.6)
    for k, (z, r) in enumerate(((0.25, 0.42), (0.5, 0.32), (0.72, 0.22))):
        bpy.ops.mesh.primitive_cone_add(radius1=r * h, radius2=0.0, depth=h * 0.38, location=(loc[0], loc[1], loc[2] + z * h + h * 0.15), vertices=16)
        o = bpy.context.active_object; o.data.materials.append(g)
        if snow:
            bpy.ops.mesh.primitive_cone_add(radius1=r * h * 0.7, radius2=0.0, depth=h * 0.22, location=(loc[0], loc[1], loc[2] + z * h + h * 0.24), vertices=16)
            o = bpy.context.active_object; o.data.materials.append(sm)
