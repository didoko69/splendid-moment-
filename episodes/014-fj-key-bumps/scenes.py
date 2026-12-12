import sys, math, random, os
sys.path.insert(0, '/home/claude/ep014')
from lib3d import *

OUT = '/home/claude/ep014/renders/'
SP = '/home/claude/ep014/sprites/'
D = math.radians
PREVIEW = os.environ.get('PREVIEW')

_render = render
def render(path):
    if PREVIEW:
        s = bpy.context.scene; s.render.resolution_percentage = 30; s.cycles.samples = 6
        path = path.replace('.png', '_pv.png')
    _render(path)

ROWS = [('1234567890', 0.0, 0.0), ('QWERTYUIOP', 1.5, -1.0), ('ASDFGHJKL;', 1.75, -2.0), ('ZXCVBNM,./', 2.25, -3.0)]
KB_W = 14.5           # keyboard width in key units
CAP = (0.92, 0.92, 0.9)
INKM = (0.05, 0.05, 0.06)


def key_pos(ch):
    """centre of a key in keyboard units (x right, y towards the back)"""
    for row, x0, y in ROWS:
        if ch in row:
            return (x0 + row.index(ch) + 0.5, y)
    raise KeyError(ch)


def top_text(body, loc, size, m, parent=None):
    cu = bpy.data.curves.new('t', 'FONT')
    cu.body = body; cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = 0.005
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    o = bpy.data.objects.new('t', cu)
    o.location = loc
    o.data.materials.append(m)
    bpy.context.scene.collection.objects.link(o)
    if parent is not None: o.parent = parent
    return o


def keycap(root, x, y, w, label, capm, inkm, lsize=0.42):
    box((w - 0.08, 0.92, 0.34), (x, y, 0.37), capm, root, bevel=0.09)
    box((w - 0.3, 0.7, 0.04), (x, y, 0.55), capm, root, bevel=0.03)
    if label:
        top_text(label, (x - (w - 1) / 2 - 0.12 if w > 1.2 else x, y + 0.05, 0.575), lsize if len(label) == 1 else 0.24, inkm, root)


def keyboard(name, loc=(0, 0, 0), rotz=0.0, scale=1.0, bumps=True):
    """keys in key units, origin at the keyboard's front-left corner; F/J get homing bumps"""
    root = empty(name, loc, rotz)
    root.scale = (scale, scale, scale)
    capm = mat('cap', CAP, 0.45)
    inkm = mat('ink', INKM, 0.5)
    darkcap = mat('cap2', (0.72, 0.73, 0.74), 0.45)
    case = mat('case', (0.16, 0.17, 0.19), 0.4)
    box((KB_W + 0.6, 5.9, 0.3), (KB_W / 2, -1.8, 0.15), case, root, bevel=0.12)
    for row, x0, y in ROWS:
        for i, ch in enumerate(row):
            keycap(root, x0 + i + 0.5, y, 1.0, ch, capm, inkm)
    # filler / modifier keys
    keycap(root, 10.5 + 0.5, 0.0, 1.0, '-', darkcap, inkm); keycap(root, 11.5 + 0.5, 0.0, 1.0, '=', darkcap, inkm)
    keycap(root, 13.5, 0.0, 2.0, 'BACK', darkcap, inkm)
    keycap(root, 0.75, -1.0, 1.5, 'TAB', darkcap, inkm)
    keycap(root, 12.0, -1.0, 1.0, '[', darkcap, inkm); keycap(root, 13.0, -1.0, 1.0, ']', darkcap, inkm)
    keycap(root, 14.0, -1.0, 1.0, '', darkcap, inkm)
    keycap(root, 0.875, -2.0, 1.75, 'CAPS', darkcap, inkm)
    keycap(root, 12.25, -2.0, 1.0, "'", darkcap, inkm)
    keycap(root, 13.625, -2.0, 1.75, 'ENTER', darkcap, inkm)
    keycap(root, 1.125, -3.0, 2.25, 'SHIFT', darkcap, inkm)
    keycap(root, 13.375, -3.0, 2.25, 'SHIFT', darkcap, inkm)
    keycap(root, 0.75, -4.0, 1.5, 'CTRL', darkcap, inkm)
    keycap(root, 2.0, -4.0, 1.0, '', darkcap, inkm)
    keycap(root, 3.25, -4.0, 1.5, 'ALT', darkcap, inkm)
    keycap(root, 7.5, -4.0, 7.0, '', capm, inkm)
    keycap(root, 11.75, -4.0, 1.5, 'ALT', darkcap, inkm)
    keycap(root, 13.5, -4.0, 2.0, 'CTRL', darkcap, inkm)
    if bumps:
        for ch in 'FJ':
            x, y = key_pos(ch)
            box((0.42, 0.11, 0.12), (x, y - 0.27, 0.61), mat('bump', (0.6, 0.6, 0.62), 0.35), root, bevel=0.05)
    return root


def desk_room(indoor=False):
    if indoor:
        sky((0.55, 0.52, 0.48), (0.6, 0.57, 0.52), 0.35)
        bpy.context.scene.view_settings.exposure = -0.6
        return
    sky((0.9, 0.85, 0.75), (1.0, 0.95, 0.85), 0.9)
    sun((D(62), D(0), D(-55)), 3.0, (1.0, 0.93, 0.82))


# ---------------- frame 1: close-up of F and J ----------------
CLOSE_CAM = ((6.75, -8.6, 4.4), (6.75, -2.6, 0.4), 31)

def keys_close():
    reset()
    desk_room()
    wood = mat('wood', (0.45, 0.27, 0.13), 0.55)
    plane((200, 200), (0, 0, 0.0), wood)
    keyboard('kb', (0, 0, 0))
    # mug + mouse in the blurred background
    cyl(1.1, 2.4, (11.0, 5.5, 1.2), mat('mug', (0.85, 0.2, 0.15), 0.4), verts=40)
    cyl(0.95, 0.1, (11.0, 5.5, 2.35), mat('coffee', (0.18, 0.09, 0.04), 0.2), verts=40)
    sphere(1.2, (2.0, 3.5, 0.3), mat('mouse', (0.12, 0.12, 0.14), 0.4), scale=(0.75, 1.1, 0.45))
    for k in range(6):
        box((3.0, 2.0, 0.05), (2 + k * 0.4, 6 + k * 0.1, 0.03 + k * 0.05), mat('paper', (0.95, 0.95, 0.93), 0.8), rot=(0, 0, D(5 * k)))
    camera(*CLOSE_CAM[:2], lens=CLOSE_CAM[2])
    cam = bpy.context.scene.camera.data
    cam.dof.use_dof = True
    cam.dof.focus_distance = (Vector(CLOSE_CAM[0]) - Vector((6.75, -2.0, 0.6))).length
    cam.dof.aperture_fstop = 0.5
    render(OUT + 'keys_close.png')


# ---------------- top-down keyboard (reason diagram) ----------------
TOP_C = (7.25, -1.6)     # keyboard units at the frame centre
TOP_ORTHO = 26.0          # vertical extent in key units -> width 14.6 units

def keys_top():
    reset()
    desk_room()
    plane((200, 200), (0, 0, 0.0), mat('wood', (0.45, 0.27, 0.13), 0.55))
    keyboard('kb', (0, 0, 0))
    camera((TOP_C[0], TOP_C[1], 30), (TOP_C[0], TOP_C[1] + 0.0001, 0), ortho=TOP_ORTHO)
    render(OUT + 'keys_top.png')


# ---------------- office (two desks, typists sit behind them) ----------------
OFFICE_CAM = ((0.0, -5.4, 1.6), (0.0, 0.0, 1.05), 30)
DESK_X = (-0.95, 0.95)     # hero left, rival right
KBS = 0.026                # metres per key unit

def desk(x, hold=False):
    top = mat('desk', (0.62, 0.42, 0.24), 0.5)
    leg = mat('deskleg', (0.3, 0.32, 0.35), 0.4, 0.5)
    box((1.5, 0.75, 0.05), (x, 0, 0.75), top, bevel=0.01)
    box((1.42, 0.03, 0.6), (x, -0.33, 0.43), mat('panel', (0.5, 0.33, 0.18), 0.6), bevel=0.005)
    for sx in (-0.7, 0.7):
        box((0.05, 0.7, 0.73), (x + sx, 0, 0.37), leg)
    keyboard('kb%s' % x, (x + KB_W * KBS / 2, 0.08, 0.775), D(180), KBS)
    # monitor at the outer side, turned toward the typist
    side = -1 if x < 0 else 1
    mx = x + side * 0.52
    mroot = empty('mon%s' % x, (mx, 0.12, 0.775), D(35) * side + D(180))
    box((0.2, 0.15, 0.02), (0, 0, 0.01), leg, mroot)
    box((0.04, 0.04, 0.22), (0, 0.03, 0.12), leg, mroot)
    box((0.56, 0.04, 0.36), (0, 0, 0.38), mat('bezel', (0.08, 0.08, 0.09), 0.4), mroot, bevel=0.01)
    box((0.52, 0.01, 0.32), (0, -0.022, 0.38), mat('screen', (0.6, 0.75, 0.95), 0.3, emit=(0.55, 0.72, 0.95), estr=1.2), mroot)
    cyl(0.045, 0.1, (x + side * -0.45, 0.2, 0.83), mat('mugo', (0.2, 0.45, 0.8) if x < 0 else (0.85, 0.2, 0.15), 0.4))

def office_room():
    desk_room(True)
    floor = mat('floor', (0.22, 0.27, 0.36), 0.9)
    plane((30, 30), (0, 0, 0), floor)
    wall = mat('wall', (0.72, 0.66, 0.52), 0.85)
    box((20, 0.1, 6), (0, 3.2, 3), wall)
    box((20, 0.04, 0.12), (0, 3.14, 0.06), mat('skirt', (0.35, 0.3, 0.25), 0.6))
    # windows with a city view
    for wx in (-2.6, 2.6):
        box((1.6, 0.06, 1.5), (wx, 3.13, 2.2), mat('frame', (0.95, 0.95, 0.95), 0.4))
        box((1.45, 0.02, 1.35), (wx, 3.1, 2.2), mat('view', (0.55, 0.75, 0.95), 0.3, emit=(0.6, 0.8, 1.0), estr=1.0))
        for k in range(4):
            box((0.25, 0.015, 0.3 + 0.15 * k), (wx - 0.55 + k * 0.36, 3.09, 1.55 + 0.08 * k), mat('city', (0.45, 0.5, 0.6), 0.6))
    # wall clock + poster + plant + ceiling lamps
    cyl(0.28, 0.05, (0, 3.13, 2.75), mat('clockf', (0.97, 0.97, 0.97), 0.4), rot=(D(90), 0, 0), verts=40)
    cyl(0.3, 0.04, (0, 3.14, 2.75), mat('clockr', (0.15, 0.15, 0.17), 0.4), rot=(D(90), 0, 0), verts=40)
    box((0.02, 0.01, 0.2), (0, 3.1, 2.82), mat('ink', INKM, 0.5)); box((0.15, 0.01, 0.02), (0.07, 3.1, 2.75), mat('ink', INKM, 0.5))
    box((0.8, 0.02, 1.0), (-1.2, 3.13, 2.1), mat('poster', (0.95, 0.75, 0.2), 0.6))
    text('TYPE', (-1.2, 3.11, 2.25), (0, -1, 0), 0.22, mat('ink', INKM, 0.5), font=FONT)
    text('FAST!', (-1.2, 3.11, 1.95), (0, -1, 0), 0.22, mat('red', (0.8, 0.1, 0.08), 0.5), font=FONT)
    cyl(0.22, 0.45, (1.6, 2.6, 0.22), mat('pot', (0.75, 0.4, 0.25), 0.6))
    for k in range(7):
        a = k * 0.9
        sphere(0.28, (1.6 + math.cos(a) * 0.18, 2.6 + math.sin(a) * 0.12, 0.65 + 0.12 * (k % 3)), mat('leaf', (0.2, 0.55, 0.2), 0.7), scale=(1, 0.8, 1.4))
    for lx in (-1.5, 1.5):
        box((1.2, 0.4, 0.05), (lx, 1.0, 3.6), mat('lamp', (1, 1, 1), 0.3, emit=(1, 0.97, 0.9), estr=1.5))
    l = bpy.data.lights.new('area', 'AREA'); l.energy = 260; l.size = 4
    o = bpy.data.objects.new('area', l); o.location = (0, -1.5, 3.4); bpy.context.scene.collection.objects.link(o)

def office():
    reset()
    office_room()
    for x in DESK_X: desk(x)
    camera(*OFFICE_CAM[:2], lens=OFFICE_CAM[2])
    render(OUT + 'office.png')

def office_desks():
    """same shot, only the desks visible (everything else held out) -> overlay that hides the typists' legs"""
    s = reset()
    office_room()
    room = set(bpy.context.scene.objects)
    for x in DESK_X: desk(x)
    for o in room:
        if o.type == 'MESH' or o.type == 'FONT': o.is_holdout = True
    s.render.film_transparent = True
    camera(*OFFICE_CAM[:2], lens=OFFICE_CAM[2])
    render(OUT + 'office_desks.png')


# ---------------- printer corner ----------------
PRINT_CAM = ((0.15, -3.4, 1.45), (0.35, 0.0, 0.95), 30)

def printer_room():
    desk_room(True)
    plane((30, 30), (0, 0, 0), mat('floor', (0.22, 0.27, 0.36), 0.9))
    box((20, 0.1, 6), (0, 1.2, 3), mat('wall', (0.72, 0.66, 0.52), 0.85))
    box((20, 0.04, 0.12), (0, 1.14, 0.06), mat('skirt', (0.35, 0.3, 0.25), 0.6))
    g = mat('copier', (0.88, 0.88, 0.86), 0.45)
    dg = mat('copierd', (0.25, 0.26, 0.28), 0.45)
    X = 0.65
    box((0.9, 0.75, 0.9), (X, 0.4, 0.45), g, bevel=0.02)
    for k in range(3):
        box((0.86, 0.02, 0.02), (X, 0.02, 0.18 + k * 0.22), dg)
    box((0.9, 0.75, 0.28), (X, 0.4, 1.06), dg, bevel=0.02)                  # scanner body
    box((0.6, 0.03, 0.06), (X - 0.05, 0.02, 0.98), mat('slot', (0.02, 0.02, 0.02), 0.5))   # paper slot (front)
    box((0.92, 0.77, 0.06), (X, 0.4, 1.23), g, bevel=0.01)                  # lid
    box((0.3, 0.22, 0.05), (X + 0.25, 0.05, 1.27), dg, rot=(D(30), 0, 0))   # control panel
    box((0.08, 0.02, 0.05), (X + 0.18, -0.03, 1.29), mat('screenp', (0.3, 0.8, 0.4), 0.3, emit=(0.3, 0.9, 0.4), estr=2), rot=(D(30), 0, 0))
    sphere(0.025, (X + 0.32, -0.04, 1.29), mat('redb', (0.9, 0.1, 0.1), 0.3, emit=(1, 0.1, 0.1), estr=3))
    box((0.5, 0.35, 0.02), (X - 0.05, -0.18, 0.92), mat('paper', (0.95, 0.95, 0.93), 0.8), rot=(D(-8), 0, 0))
    text('OUT OF ORDER', (X, -0.0, 0.62), (0, -1, 0), 0.07, mat('red', (0.8, 0.1, 0.08), 0.5), font=FONT)
    box((0.5, 0.01, 0.12), (X, 0.008, 0.62), mat('sticky', (1.0, 0.95, 0.4), 0.7))
    # shelves + boxes of paper
    for k in range(3):
        box((0.35, 0.28, 0.22), (-1.1 + 0.05 * k, 0.9, 0.11 + k * 0.23), mat('pbox', (0.7, 0.55, 0.35), 0.8), rot=(0, 0, D(6 * k)))
    box((0.9, 0.02, 0.6), (-0.4, 1.14, 2.0), mat('board', (0.97, 0.97, 0.97), 0.3))
    text('PRINTER RULES', (-0.4, 1.12, 2.2), (0, -1, 0), 0.08, mat('ink', INKM, 0.5), font=FONT)
    for lx in (-0.5, 1.0):
        box((1.2, 0.4, 0.05), (lx, -0.5, 3.0), mat('lamp', (1, 1, 1), 0.3, emit=(1, 0.97, 0.9), estr=1.5))
    l = bpy.data.lights.new('area', 'AREA'); l.energy = 180; l.size = 3
    o = bpy.data.objects.new('area', l); o.location = (0, -2.0, 2.8); bpy.context.scene.collection.objects.link(o)

def printer():
    reset()
    printer_room()
    camera(*PRINT_CAM[:2], lens=PRINT_CAM[2])
    render(OUT + 'printer.png')


if __name__ == '__main__':
    import time
    for name in sys.argv[1:]:
        t = time.time(); globals()[name](); print(name, 'done', round(time.time() - t, 1), flush=True)
