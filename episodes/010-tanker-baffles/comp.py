import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep010')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep010/'
R = BASE + 'renders/'
SP = BASE + 'sprites/'
TIM = json.load(open(BASE + 'timing.json'))
SEG = {s['name']: s for s in TIM}
FONTP = '/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf'
CAPFONT = ImageFont.truetype(FONTP, 118)
RZ = 0.62


@lru_cache(None)
def img(path):
    return Image.open(path).convert('RGBA')

def ease(x):
    x = max(0, min(1, x)); return x * x * (3 - 2 * x)

def lerp(a, b, x): return a + (b - a) * x

def zoom(stage, z, cx, cy):
    cw, ch = W / z, H / z
    x0 = min(max(cx - cw / 2, 0), W - cw)
    y0 = min(max(cy - ch / 2, 0), H - ch)
    return stage.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))

def put(stage, im, x, y, anchor='bc'):
    if anchor == 'bc':
        stage.alpha_composite(im, (int(x - im.width / 2), int(y - im.height)))
    else:
        stage.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

def talking(t):
    return 1 if (math.sin(t * 2 * math.pi * 4.5) > -0.1) else 0

def blink(t, seed=0):
    return ((t + seed * 0.7) % 3.1) < 0.12

def proj(cam, target, lens, p, res=(W, H)):
    cam = np.array(cam, float); f = np.array(target, float) - cam; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f)
    v = np.array(p, float) - cam
    x, y, z = v @ r, v @ u, v @ f
    fpx = lens / 36 * max(res)
    return res[0] / 2 + fpx * x / z, res[1] / 2 - fpx * y / z, fpx / z

def bubble_text(stage, txt, x, y, size=150, color=(255, 230, 40), rot=0, scale=1.0):
    if scale <= 0.02: return
    font = ImageFont.truetype(FONTP, max(10, int(size * scale)))
    sw = max(1, int(size * 0.1 * scale))
    bb = font.getbbox(txt, stroke_width=sw)
    im = Image.new('RGBA', (bb[2] - bb[0] + 40, bb[3] - bb[1] + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((20 - bb[0], 20 - bb[1]), txt, font=font, fill=color, stroke_width=sw, stroke_fill=(15, 15, 15))
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    stage.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

def pop_in(t, t0, speed=6):
    return min(1, max(0, (t - t0) * speed))

def shake(frame, amt, T):
    if amt <= 0: return frame
    dx = math.sin(T * 91) * amt; dy = math.cos(T * 77) * amt
    sc = 1 / 1.05
    return frame.transform(frame.size, Image.AFFINE, (sc, 0, W * (1 - sc) / 2 - dx, 0, sc, H * (1 - sc) / 2 - dy), resample=Image.BILINEAR)

def speed_lines(stage, t, box, n=10, col=(255, 255, 255, 150), seed=1, dirn=1):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box
    for i in range(n):
        y = rnd.uniform(y0, y1); L = rnd.uniform(80, 200)
        x = x1 - ((rnd.uniform(0, 1) * (x1 - x0) + t * 1800) % (x1 - x0))
        if dirn < 0: x = x0 + x1 - x
        d.line([(x, y), (x + L, y)], fill=col, width=5)

def arrow(stage, p0, p1, col=(255, 214, 0), w=16, head=40):
    d = ImageDraw.Draw(stage)
    a = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    q = (p1[0] - math.cos(a) * head * 0.8, p1[1] - math.sin(a) * head * 0.8)
    d.line([p0, q], fill=(15, 15, 15), width=w + 10)
    d.line([p0, q], fill=col, width=w)
    pts = [p1, (q[0] + math.cos(a + 1.57) * head * 0.6, q[1] + math.sin(a + 1.57) * head * 0.6),
           (q[0] + math.cos(a - 1.57) * head * 0.6, q[1] + math.sin(a - 1.57) * head * 0.6)]
    d.polygon(pts, fill=col, outline=(15, 15, 15), width=5)

def rain(stage, t, n=160, seed=1, col=(190, 210, 255, 150), L=70, slant=0.18, speed=2600):
    ov = Image.new('RGBA', stage.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rnd = random.Random(seed)
    for i in range(n):
        x0 = rnd.uniform(-200, W + 200); ph = rnd.uniform(0, 1); sp = speed * rnd.uniform(0.8, 1.2)
        y = (ph * (H + 300) + t * sp) % (H + 300) - 150
        x = x0 - (y + 150) * slant
        d.line([(x, y), (x - L * slant, y + L)], fill=col, width=3)
    stage.alpha_composite(ov)

def bolt(stage, x, y0, y1, seed):
    rnd = random.Random(seed)
    pts = [(x, y0)]
    yy = y0
    while yy < y1:
        yy += rnd.uniform(40, 90); x += rnd.uniform(-60, 60); pts.append((x, yy))
    ov = Image.new('RGBA', stage.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.line(pts, fill=(170, 200, 255, 200), width=26)
    ov = ov.filter(ImageFilter.GaussianBlur(10))
    d = ImageDraw.Draw(ov)
    d.line(pts, fill=(255, 255, 255, 255), width=8)
    stage.alpha_composite(ov)

# ---------- captions ----------
def word_times():
    out = []
    for s in TIM:
        words = s['text'].split()
        wts = []
        for w in words:
            wt = len(w.strip('.,?!')) + 2.5
            if w.endswith(','): wt += 4
            if w[-1] in '.?!': wt += 6
            wts.append(wt)
        tot = sum(wts); t = s['start']
        for w, wt in zip(words, wts):
            d = s['dur'] * wt / tot
            out.append((t, t + d, w.strip(',.!').upper()))
            t += d
    return out
WORDS = word_times()
KEY = {'CORNERS', 'SQUARE', 'EIGHT', 'PIZZA', 'CHEF', 'CLEAN', 'SIMPLE', 'PROFESSIONAL', 'CONTEST', 'CRASH', 'CHICKEN',
       'SUIT', 'WHY', 'SIDES', 'RUSH', 'HUNDREDS', 'BACK', "SIGN'S", 'GREY', 'SHAPE', 'NO', 'ALONE', 'STOP', 'FRIEND',
       'BEHIND', 'HAIR', 'SMOOTHLY', 'HORN', 'NOBODY', 'CRUNCH', 'PILLOW', 'FEATHERS', 'BURIES'}

def word_t(seg, word, k=0):
    st = SEG[seg]['start']
    ws = [a for a, b, w in WORDS if a >= st - 0.01 and a < st + SEG[seg]['dur'] and w.strip('?') == word]
    return ws[k] - st

@lru_cache(maxsize=600)
def cap_img(word, sc):
    font = CAPFONT if sc == 100 else ImageFont.truetype(FONTP, int(118 * sc / 100))
    sw = int(13 * sc / 100)
    bb = font.getbbox(word, stroke_width=sw)
    im = Image.new('RGBA', (bb[2] - bb[0] + 30, bb[3] - bb[1] + 30), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = (255, 214, 0) if word.strip('?').replace("'S", '') in KEY else (255, 255, 255)
    d.text((15 - bb[0] + 5, 15 - bb[1] + 7), word, font=font, fill=(0, 0, 0, 160), stroke_width=sw, stroke_fill=(0, 0, 0, 160))
    d.text((15 - bb[0], 15 - bb[1]), word, font=font, fill=col, stroke_width=sw, stroke_fill=(10, 10, 10))
    if im.width > W - 60:
        r = (W - 60) / im.width
        im = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
    return im

def caption(frame, T):
    for a, b, w in WORDS:
        if a <= T < b:
            age = T - a
            sc = 100 if age > 0.1 else int(100 + 25 * (1 - age / 0.1))
            ci = cap_img(w, sc)
            frame.alpha_composite(ci, (int(W / 2 - ci.width / 2), int(1450 - ci.height / 2)))
            return



KEY = {'WELDS', 'WALLS', 'HOLES', 'EMPTY', 'MILK', 'TANKER', 'JAIL', 'ARREST', 'SHINY', 'ROOM', 'JUNK', 'CONTEST', 'ICY',
       'LINE', 'FROZEN', 'POND', 'COW', 'HAND', 'ZOOMS', 'WHY', 'TANK', 'RED', 'FLAG', 'BRAKES', 'ICE', 'CALMS', 'STOPS',
       'BAFFLES', 'SHOVING', 'FORWARD', 'COFFEE', 'CUP', 'GIANT', 'WAVE', 'BOOM', 'SLAMS', 'SHOVES', 'PAST', 'CRACK',
       'SINKS', 'DOORS', 'STOOL', 'SQUEEZES'}

# =============== EPISODE 010 HELPERS ===============
SIDE_CAM = ((0.0, -10.5, 3.2), (0.0, 3.0, 0.9), 26)
ROAD_CAM = ((-1.0, -25.0, 6.5), (-1.0, 9.0, 0.0), 28)

def sp(x, y, z=0.0):
    return proj(*SIDE_CAM, (x, y, z))

def rp(x, y, z=0.0):
    return proj(*ROAD_CAM, (x, y, z))

# side tanker sprite: 720x280, 60 px/m, world x=0.1 -> px 360, ground -> px 260. front at world x=5.3
TANK_BOX = (64, 74, 500, 200)      # tank cutaway region in sprite px
FRONT_PX = 360 + (5.45 - 0.1) * 60  # bumper
BAFFLE_X = [TANK_BOX[0] + (TANK_BOX[2] - TANK_BOX[0]) * k / 4 for k in (1, 2, 3)]
MILK = (252, 250, 240)

def tank_mask(scale=1):
    m = Image.new('L', (720 * scale, 280 * scale), 0)
    x0, y0, x1, y1 = [v * scale for v in TANK_BOX]
    ImageDraw.Draw(m).rounded_rectangle([x0, y0, x1, y1], radius=48 * scale, fill=255)
    return m

TM = None

def cutaway(who, baffles=3, surf=None, welder=None, holes_flow=0.0):
    """Return a copy of the side sprite with an x-ray cutaway of the tank.
    surf(xpx) -> milk surface y in sprite px (None = empty). welder=(x_px, t) draws a tiny welder inside."""
    global TM
    if TM is None: TM = tank_mask(2)
    S2 = 2
    base = img(SP + 'side_%s.png' % who).copy()
    lay = Image.new('RGBA', (720 * S2, 280 * S2), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = [v * S2 for v in TANK_BOX]
    d.rectangle([x0, y0, x1, y1], fill=(58, 64, 76))
    for k in range(6):  # interior ribs
        xx = x0 + (x1 - x0) * (k + 0.5) / 6
        d.line([(xx, y0), (xx, y1)], fill=(70, 77, 90), width=6)
    if surf is not None:
        pts = [(x0, y1 + 10)]
        for xs in range(TANK_BOX[0], TANK_BOX[2] + 1, 4):
            pts.append((xs * S2, surf(xs) * S2))
        pts.append((x1, y1 + 10))
        d.polygon(pts, fill=MILK)
        d.line(pts[1:-1], fill=(215, 215, 205), width=6)
    for i, bx in enumerate(BAFFLE_X[:baffles]):
        bx *= S2
        d.rectangle([bx - 11, y0, bx + 11, y1], fill=(165, 170, 182), outline=(20, 20, 22), width=4)
        for hy in (0.35, 0.72):
            yy = y0 + (y1 - y0) * hy
            d.ellipse([bx - 15, yy - 17, bx + 15, yy + 17], fill=(40, 44, 52) if surf is None or surf(bx / S2) > yy / S2 else MILK, outline=(20, 20, 22), width=3)
    if welder is not None:
        wx, wt = welder
        ch = chars.draw('welder', 'happy', 'point', blink=blink(wt), phase=wt, height=int((y1 - y0) * 0.92), flip=True)
        lay.alpha_composite(ch, (int(wx * S2 - ch.width / 2), int(y1 - ch.height)))
    lay.putalpha(Image.composite(lay.getchannel('A'), Image.new('L', lay.size, 0), TM))
    od = ImageDraw.Draw(lay)
    od.rounded_rectangle([x0, y0, x1, y1], radius=48 * S2, outline=(20, 20, 22), width=10)
    od.rounded_rectangle([x0 + 8, y0 + 8, x1 - 8, y1 - 8], radius=42 * S2, outline=(255, 214, 0), width=5)
    lay = lay.resize((720, 280), Image.LANCZOS)
    base.alpha_composite(lay)
    return base

def place_side(stage, spr, fx, gy, ppm, tilt=0):
    """fx, gy = screen point of the truck's FRONT bumper at ground level."""
    s = ppm / 60.0
    im = spr.resize((max(1, int(720 * s)), max(1, int(280 * s))), Image.BILINEAR)
    ox, oy = fx - FRONT_PX * s, gy - 260 * s
    if tilt:
        im2 = im.rotate(tilt, resample=Image.BICUBIC, expand=True, center=(FRONT_PX * s, 260 * s))
        ox -= (im2.width - im.width) / 2; oy -= (im2.height - im.height) / 2
        im = im2
    stage.alpha_composite(im, (int(ox), int(oy)))
    return ox, oy, s

def calm_surf(level, amp, t, ph=0.0):
    """milk with baffles: each compartment tilts forward a little then settles."""
    edges = [TANK_BOX[0]] + BAFFLE_X + [TANK_BOX[2]]
    def f(x):
        for a, b in zip(edges[:-1], edges[1:]):
            if a <= x <= b:
                u = (x - (a + b) / 2) / ((b - a) / 2)
                return level - amp * u + 3 * math.sin(x * 0.08 + t * 6 + ph)
        return level
    return f

def big_surf(level, crest_u, h, pile):
    """one big wave: crest at fraction crest_u along the tank (0 back .. 1 front); pile = forward tilt px."""
    def f(x):
        u = (x - TANK_BOX[0]) / (TANK_BOX[2] - TANK_BOX[0])
        y = level - h * math.exp(-((u - crest_u) / 0.16) ** 2) - pile * (u - 0.5) * 2
        return max(TANK_BOX[1] + 4, y)
    return f

LEVEL = 132

# ---- top-down ----
def T2S(x, y): return 540 + 36 * x, 960 - 36 * y

@lru_cache(maxsize=40)
def top_sprite(who, xray):
    im = img(SP + 'top_%s.png' % who).copy()
    if xray:
        d = ImageDraw.Draw(im)
        x0, x1 = 24, 302
        d.rounded_rectangle([x0, 22, x1, 98], radius=24, fill=(58, 64, 76), outline=(255, 214, 0), width=4)
        for k in (1, 2, 3):
            xx = x0 + (x1 - x0) * k / 4
            d.rectangle([xx - 4, 24, xx + 4, 96], fill=(170, 175, 185), outline=(20, 20, 22), width=2)
    return im.rotate(-90, resample=Image.BICUBIC, expand=True)

def put_top(stage, who, x, y, xray=False):
    """x, y = world point of truck centre (sprite centre ~ world x 0.1 of the truck). truck heads DOWN."""
    sx, sy = T2S(x, y)
    im = top_sprite(who, xray)
    stage.alpha_composite(im, (int(sx - im.width / 2), int(sy - im.height / 2)))

def front_y(yc): return yc - 5.3   # truck heading down: bumper is 5.3 m below its centre

def inset(stage, kind, expr, mouth, blk, x=40, y=170, h=300):
    x, y = int(x), int(y)
    d = ImageDraw.Draw(stage)
    d.rounded_rectangle([x, y, x + h + 20, y + h + 20], radius=30, fill=(30, 40, 70), outline=(255, 255, 255), width=8)
    hd = chars.head(kind, expr, mouth, blk, height=h)
    stage.alpha_composite(hd, (x + 10, y + 10 + 4))
    d.rounded_rectangle([x, y, x + h + 20, y + h + 20], radius=30, outline=(255, 255, 255), width=8)

def sparks(stage, x, y, t, seed=0, n=12, s=1.0):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(n):
        ph = (t * 3 + i / n) % 1
        a = rnd.uniform(-3.0, -0.1)
        L = (30 + 130 * ph) * s
        x0, y0 = x + math.cos(a) * L * 0.6, y + math.sin(a) * L * 0.6 + ph * ph * 90 * s
        x1, y1 = x + math.cos(a) * L, y + math.sin(a) * L + ph * ph * 120 * s
        d.line([(x0, y0), (x1, y1)], fill=(255, 225, 90), width=max(2, int(5 * s)))
    r = 16 * s * (0.8 + 0.4 * math.sin(t * 40))
    d.ellipse([x - r, y - r, x + r, y + r], fill=(220, 240, 255))

def icon(draw_fn, w, h, S2=3):
    im = Image.new('RGBA', (w * S2, h * S2), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(im), w * S2, h * S2, 5 * S2)
    return im.resize((w, h), Image.LANCZOS)

def put_icon(stage, im, cx, cy, rot=0):
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    stage.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

@lru_cache(maxsize=60)
def carton_icon(s, bars=False):
    def f(d, W2, H2, o):
        d.polygon([(W2 * 0.2, H2 * 0.3), (W2 * 0.5, H2 * 0.08), (W2 * 0.8, H2 * 0.3)], fill=(240, 240, 245), outline=(20, 20, 20), width=o)
        d.rectangle([W2 * 0.2, H2 * 0.3, W2 * 0.8, H2 * 0.97], fill=(250, 250, 252), outline=(20, 20, 20), width=o)
        d.rectangle([W2 * 0.2, H2 * 0.5, W2 * 0.8, H2 * 0.75], fill=(60, 130, 220), outline=(20, 20, 20), width=o)
        cx, cy, r = W2 * 0.5, H2 * 0.4, W2 * 0.035
        for sx in (-1, 1):
            d.ellipse([cx + sx * W2 * 0.08 - r, cy - r, cx + sx * W2 * 0.08 + r, cy + r], fill=(20, 20, 20))
        d.arc([cx - W2 * 0.12, H2 * 0.38, cx + W2 * 0.12, H2 * 0.48], 200, 340, fill=(20, 20, 20), width=o)
        if bars:
            for k in range(5):
                x = W2 * (0.08 + k * 0.21)
                d.rectangle([x - W2 * 0.025, H2 * 0.02, x + W2 * 0.025, H2 * 0.99], fill=(90, 95, 105), outline=(20, 20, 20), width=o // 2)
            d.rectangle([W2 * 0.02, H2 * 0.02, W2 * 0.98, H2 * 0.08], fill=(90, 95, 105), outline=(20, 20, 20), width=o // 2)
    return icon(f, int(s * 0.8), int(s))

@lru_cache(maxsize=40)
def cow_icon(s):
    def f(d, W2, H2, o):
        for lx in (0.25, 0.38, 0.62, 0.75):
            d.rectangle([W2 * lx - W2 * 0.03, H2 * 0.55, W2 * lx + W2 * 0.03, H2 * 0.95], fill=(250, 250, 250), outline=(20, 20, 20), width=o)
        d.rounded_rectangle([W2 * 0.15, H2 * 0.25, W2 * 0.85, H2 * 0.68], radius=H2 * 0.16, fill=(250, 250, 250), outline=(20, 20, 20), width=o)
        for (px, py, r) in ((0.35, 0.4, 0.08), (0.6, 0.52, 0.07), (0.7, 0.35, 0.05)):
            d.ellipse([W2 * (px - r), H2 * py - W2 * r * 0.8, W2 * (px + r), H2 * py + W2 * r * 0.8], fill=(25, 25, 25))
        d.ellipse([W2 * 0.4, H2 * 0.6, W2 * 0.55, H2 * 0.75], fill=(250, 160, 180), outline=(20, 20, 20), width=o)
        d.rounded_rectangle([W2 * 0.72, H2 * 0.05, W2 * 0.98, H2 * 0.42], radius=W2 * 0.06, fill=(250, 250, 250), outline=(20, 20, 20), width=o)
        d.ellipse([W2 * 0.74, H2 * 0.28, W2 * 0.99, H2 * 0.46], fill=(250, 170, 185), outline=(20, 20, 20), width=o)
        d.ellipse([W2 * 0.8, H2 * 0.14, W2 * 0.84, H2 * 0.2], fill=(20, 20, 20))
        d.ellipse([W2 * 0.9, H2 * 0.14, W2 * 0.94, H2 * 0.2], fill=(20, 20, 20))
        d.line([(W2 * 0.15, H2 * 0.32), (W2 * 0.05, H2 * 0.55)], fill=(20, 20, 20), width=o)
    return icon(f, int(s), int(s * 0.8))

@lru_cache(maxsize=40)
def flag_icon(s, col=(230, 30, 30), checker=False):
    def f(d, W2, H2, o):
        d.line([(W2 * 0.15, H2 * 0.05), (W2 * 0.15, H2 * 0.98)], fill=(20, 20, 20), width=o * 2)
        d.line([(W2 * 0.15, H2 * 0.05), (W2 * 0.15, H2 * 0.98)], fill=(200, 200, 205), width=o)
        box = [W2 * 0.18, H2 * 0.06, W2 * 0.95, H2 * 0.55]
        d.rectangle(box, fill=col, outline=(20, 20, 20), width=o)
        if checker:
            n, m = 5, 3
            for i in range(n):
                for j in range(m):
                    if (i + j) % 2:
                        d.rectangle([box[0] + (box[2] - box[0]) * i / n, box[1] + (box[3] - box[1]) * j / m,
                                     box[0] + (box[2] - box[0]) * (i + 1) / n, box[1] + (box[3] - box[1]) * (j + 1) / m], fill=(20, 20, 20))
            d.rectangle(box, outline=(20, 20, 20), width=o)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def stool_icon(s):
    def f(d, W2, H2, o):
        for x0, x1 in ((0.25, 0.12), (0.5, 0.5), (0.75, 0.88)):
            d.line([(W2 * x0, H2 * 0.35), (W2 * x1, H2 * 0.95)], fill=(20, 20, 20), width=o * 3)
            d.line([(W2 * x0, H2 * 0.35), (W2 * x1, H2 * 0.95)], fill=(150, 100, 50), width=o * 2)
        d.ellipse([W2 * 0.08, H2 * 0.18, W2 * 0.92, H2 * 0.45], fill=(185, 125, 65), outline=(20, 20, 20), width=o)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def bucket_icon(s):
    def f(d, W2, H2, o):
        d.arc([W2 * 0.2, H2 * 0.02, W2 * 0.8, H2 * 0.6], 180, 360, fill=(20, 20, 20), width=o * 2)
        d.polygon([(W2 * 0.12, H2 * 0.3), (W2 * 0.88, H2 * 0.3), (W2 * 0.78, H2 * 0.97), (W2 * 0.22, H2 * 0.97)], fill=(170, 175, 185), outline=(20, 20, 20), width=o)
        d.ellipse([W2 * 0.12, H2 * 0.24, W2 * 0.88, H2 * 0.38], fill=MILK, outline=(20, 20, 20), width=o)
    return icon(f, int(s), int(s))

def cup(stage, cx, cy, s, t, spill):
    d = ImageDraw.Draw(stage)
    w = s; h = s * 0.9
    # coffee leaping out
    if spill > 0:
        rnd = random.Random(3)
        for i in range(9):
            a = rnd.uniform(-1.9, -0.9)
            r = s * (0.3 + 0.9 * spill) * rnd.uniform(0.6, 1.1)
            x = cx + w * 0.25 + math.cos(a) * r + spill * s * 0.5
            y = cy - h * 0.45 + math.sin(a) * r + spill * spill * s * 0.6
            rr = s * rnd.uniform(0.04, 0.08)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(110, 60, 25), outline=(20, 20, 20), width=3)
    d.arc([cx + w * 0.3, cy - h * 0.3, cx + w * 0.75, cy + h * 0.15], 270, 90, fill=(20, 20, 20), width=int(s * 0.1))
    d.arc([cx + w * 0.3, cy - h * 0.3, cx + w * 0.75, cy + h * 0.15], 270, 90, fill=(240, 240, 245), width=int(s * 0.06))
    d.polygon([(cx - w * 0.45, cy - h * 0.45), (cx + w * 0.45, cy - h * 0.45), (cx + w * 0.35, cy + h * 0.45), (cx - w * 0.35, cy + h * 0.45)], fill=(240, 240, 245), outline=(20, 20, 20), width=8)
    tilt = 0.25 * spill
    d.polygon([(cx - w * 0.42, cy - h * 0.32 + tilt * s * 0.5), (cx + w * 0.42, cy - h * 0.32 - tilt * s * 0.5), (cx + w * 0.42, cy - h * 0.25), (cx - w * 0.42, cy - h * 0.25)], fill=(110, 60, 25))

def skid(stage, pts, col=(25, 25, 30, 150), w=10):
    d = ImageDraw.Draw(stage)
    d.line(pts, fill=col, width=w)

def ice_cracks(stage, cx, cy, s, k, seed=3):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(11):
        a = i / 11 * 2 * math.pi + rnd.uniform(-0.2, 0.2)
        x, y = cx, cy
        pts = [(x, y)]
        L = s * k * rnd.uniform(0.6, 1.1)
        for j in range(4):
            a += rnd.uniform(-0.5, 0.5)
            x += math.cos(a) * L / 4; y += math.sin(a) * L / 4 * 0.35
            pts.append((x, y))
        d.line(pts, fill=(255, 255, 255), width=7)
        d.line(pts, fill=(30, 60, 90), width=3)

# =============== YARD SCENES ===============
FEET = 1728
CH = 556
POS = {'hero': 200, 'boss': 540, 'rival': 880}
KIND = {'hero': 'welder', 'boss': 'boss', 'rival': 'rival'}
HERO_TRUCK = (5.6, 6.0)    # truck front bumper at world x, y
RIVAL_TRUCK = (6.6, 2.6)

def yard_trucks(stage, hero_spr=None, rival=False, rival_dx=0.0):
    fx, fy, pp = sp(HERO_TRUCK[0], HERO_TRUCK[1])
    r = place_side(stage, hero_spr if hero_spr is not None else img(SP + 'side_hero.png'), fx, fy, pp)
    if rival:
        fx, fy, pp = sp(RIVAL_TRUCK[0] + rival_dx, RIVAL_TRUCK[1])
        place_side(stage, img(SP + 'side_rival.png'), fx, fy, pp)
    return r

def people(stage, t, who_talk=None, exprs=None, poses=None, props=None, flips=None, xs=None, hide=()):
    exprs = exprs or {}; poses = poses or {}; props = props or {}; flips = flips or {}; xs = xs or {}
    for k, x in POS.items():
        if k in hide: continue
        c = chars.draw(KIND[k], exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=CH, flip=flips.get(k, k == 'rival'), prop=props.get(k))
        put(stage, c, xs.get(k, x), FEET)

def hero_cut(baffles, welder=None):
    return cutaway('hero', baffles, None, welder)

def sc_weld(t, d, T):
    bg = img(R + 'yard.png').copy()
    tb = [0.9, 2.2, 3.5]
    nb = sum(1 for x in tb if t > x)
    wx_target = BAFFLE_X[min(2, nb)] + 30 if nb < 3 else BAFFLE_X[2] + 30
    wx = lerp(BAFFLE_X[0] + 30, BAFFLE_X[2] + 30, ease(min(1, max(0, (t - 0.3) / 3.4))))
    spr = cutaway('hero', nb, None, (wx, t))
    yard_trucks(bg, spr, rival=False)
    fx, fy, pp = sp(*HERO_TRUCK)
    s = pp / 60
    ox = fx - FRONT_PX * s; oy = fy - 260 * s
    weld_x = ox + (wx - 26) * s; weld_y = oy + (TANK_BOX[1] + (TANK_BOX[3] - TANK_BOX[1]) * 0.5) * s
    welding = (t % 1.3) < 0.9 and t < 4.6
    if welding:
        sparks(bg, weld_x, weld_y, t, seed=int(t * 3), n=10, s=0.8)
    cx = ox + 280 * s; cy = oy + 140 * s
    z = lerp(1.5, 1.35, ease(t / d))
    fr = zoom(bg, z, cx, cy + 60)
    bubble_text(fr, 'EMPTY', 540, 330, 100, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.2))
    bubble_text(fr, 'MILK TANKER', 540, 440, 100, color=(255, 214, 0), rot=-4, scale=pop_in(t, 0.45))
    if welding and int(t * 8) % 2 == 0:
        bubble_text(fr, 'BZZZT!', 820, 1180, 80, color=(150, 220, 255), rot=8)
    if t > tb[2] + 0.6:
        bubble_text(fr, 'WALLS WITH HOLES?!', 540, 1250, 70, color=(255, 255, 255), rot=3, scale=pop_in(t, tb[2] + 0.6))
    return fr

def sc_boss(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_trucks(bg, cutaway('hero', 3))
    ta = word_t('boss', 'IS') - 0.1
    people(bg, t, 'boss' if t > 0.4 else None, {'boss': 'squint' if t < 0.6 else 'angry', 'hero': 'happy', 'rival': 'laugh' if t > ta else 'smug'},
           {'boss': 'point', 'hero': 'stand', 'rival': 'laugh' if t > ta else 'hips'}, flips={'boss': True})
    if t < ta:
        bubble_text(bg, 'A JAIL', 540, 650, 110, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.6))
        bubble_text(bg, 'IN MY TANK?!', 540, 770, 90, color=(255, 80, 60), rot=-4, scale=pop_in(t, 0.9))
    else:
        k = pop_in(t, ta, 5)
        put_icon(bg, carton_icon(int(260 * k) + 10, True), 540, 680, math.sin(t * 6) * 6)
        if t > ta + 0.5:
            bubble_text(bg, 'UNDER ARREST?', 540, 880, 90, color=(255, 214, 0), rot=4, scale=pop_in(t, ta + 0.5))
    z = lerp(1.05, 1.12, ease(t / d))
    return zoom(bg, z, 540, 1250)

def sc_rival(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_trucks(bg, cutaway('hero', 3), rival=True, rival_dx=(1 - ease(min(1, t / 1.0))) * 14)
    people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'smug'},
           {'rival': 'point', 'boss': 'stand'}, flips={'rival': True})
    dd = ImageDraw.Draw(bg)
    fx, fy, pp = sp(*RIVAL_TRUCK)
    for i in range(5):
        ph = (t * 1.4 + i / 5) % 1
        x, y = fx - pp * (1.5 + i * 1.6), fy - pp * (1.6 + (i % 2) * 1.0)
        r = 22 * math.sin(math.pi * ph)
        dd.polygon([(x, y - r * 2), (x + r * 0.5, y), (x, y + r * 2), (x - r * 0.5, y)], fill=(255, 255, 255))
        dd.polygon([(x - r * 2, y), (x, y + r * 0.5), (x + r * 2, y), (x, y - r * 0.5)], fill=(255, 255, 255))
    te = word_t('rival', 'MINE') - 0.1
    tr = word_t('rival', 'MORE') - 0.1
    if t > te:
        bubble_text(bg, 'EMPTY INSIDE', 640, 700, 85, color=(255, 255, 255), rot=4, scale=pop_in(t, te))
    if t > tr:
        bubble_text(bg, '= MORE ROOM!', 640, 810, 85, color=(120, 255, 120), rot=-4, scale=pop_in(t, tr))
    z = lerp(1.12, 1.05, ease(t / d))
    return zoom(bg, z, 600, 1250)

def mini_hill(stage, cx, cy, s):
    d = ImageDraw.Draw(stage)
    d.rounded_rectangle([cx - s * 0.7, cy - s * 0.55, cx + s * 0.7, cy + s * 0.55], radius=30, fill=(150, 200, 245), outline=(255, 255, 255), width=8)
    d.polygon([(cx - s * 0.6, cy - s * 0.3), (cx + s * 0.6, cy + s * 0.35), (cx - s * 0.6, cy + s * 0.35)], fill=(245, 248, 255), outline=(20, 20, 20), width=6)
    d.line([(cx - s * 0.6, cy - s * 0.18), (cx + s * 0.6, cy + s * 0.47)], fill=(80, 90, 110), width=int(s * 0.07))
    for k in range(3):
        x, y = cx + s * (0.1 + k * 0.17), cy - s * (0.3 - k * 0.02)
        for a in range(3):
            aa = a * math.pi / 3
            d.line([(x - math.cos(aa) * 16, y - math.sin(aa) * 16), (x + math.cos(aa) * 16, y + math.sin(aa) * 16)], fill=(255, 255, 255), width=5)

def sc_stakes(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_trucks(bg, cutaway('hero', 3), rival=True)
    t2 = word_t('stakes', 'BOTH') - 0.1
    t3 = word_t('stakes', 'ROLL') - 0.1
    t4 = word_t('stakes', 'MILK', 1) - 0.1
    sc = t >= t3
    people(bg, t, 'boss', {'boss': 'smug' if sc else 'neutral', 'hero': 'worried' if sc else 'happy', 'rival': 'smug'},
           {'boss': 'wave' if t < t2 else 'point', 'hero': 'stand', 'rival': 'hips'}, flips={'boss': True})
    if t < t2:
        bubble_text(bg, 'CONTEST!', 540, 760, 150, color=(255, 80, 60), rot=-6, scale=pop_in(t, 0.2))
    elif t < t3:
        k = ease(min(1, (t - t2) * 4))
        if k > 0.05:
            mini_hill(bg, 380, 760, 300 * k)
            put_icon(bg, flag_icon(int(240 * k), (255, 255, 255), True), 790, 740)
        bubble_text(bg, 'ICY HILL', 380, 560, 70, color=(150, 220, 255), rot=-3, scale=pop_in(t, t2 + 0.3))
        tl = word_t('stakes', 'STOP') - 0.1
        if t > tl:
            bubble_text(bg, 'STOP ON THE LINE', 640, 950, 70, color=(255, 255, 255), rot=3, scale=pop_in(t, tl))
    else:
        bubble_text(bg, 'ROLL PAST =', 540, 520, 85, color=(255, 255, 255), rot=-3, scale=pop_in(t, t3))
        k = pop_in(t, t3 + 0.3, 4)
        put_icon(bg, cow_icon(int(380 * k) + 10), 440, 760, math.sin(t * 4) * 5)
        put_icon(bg, bucket_icon(int(170 * k) + 10), 760, 830)
        if t > t4:
            bubble_text(bg, 'MILK EVERY COW!', 540, 990, 80, color=(255, 214, 0), rot=3, scale=pop_in(t, t4))
    z = lerp(1.05, 1.1, ease(t / d))
    return zoom(bg, z, 540, 1250)

# =============== HILL (top-down) ===============
HX, RX = -1.85, 1.85
LINE_Y = -12.0

def speed_lines_v(stage, t, x0, x1, n=10, seed=1):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(n):
        x = rnd.uniform(x0, x1); L = rnd.uniform(90, 220)
        y = (rnd.uniform(0, 1) * 2200 + t * 2200) % 2200 - 200
        d.line([(x, y), (x, y + L)], fill=(255, 255, 255, 170), width=5)

def sc_race(t, d, T):
    bg = img(R + 'hill_top.png').copy()
    ry = lerp(30, 6, ease(min(1, t / (d * 0.9))))
    hy = lerp(34, 22, min(1, t / d))
    put_top(bg, 'hero', HX, hy)
    put_top(bg, 'rival', RX, ry)
    sx, sy = T2S(RX, ry)
    speed_lines_v(bg, t, sx - 90, sx + 90, seed=3)
    fr = bg
    inset(fr, 'rival', 'laugh', talking(t), False, W - 340, 160, 280)
    inset(fr, 'welder', 'worried', 0, blink(t), 40, 160, 280)
    bubble_text(fr, 'ZOOM!', sx + 170, sy + 40, 90, color=(255, 140, 40), rot=-10, scale=pop_in(t, 0.2))
    tj = word_t('race', 'ENJOY') - 0.1
    if t > tj:
        bubble_text(fr, 'MILK JAIL!', 700, 560, 90, color=(255, 214, 0), rot=5, scale=pop_in(t, tj))
    return fr

def sc_question(t, d, T):
    bg = img(R + 'hill_top.png').copy()
    hy = lerp(20, 17, t / d)
    ry = lerp(4, 1.5, t / d)
    put_top(bg, 'rival', RX, ry)
    put_top(bg, 'hero', HX, hy, xray=True)
    sx, sy = T2S(HX, hy)
    fr = zoom(bg, 1.7, sx + 60, sy + 40)
    bubble_text(fr, '?', 760 + math.sin(t * 5) * 6, 640, 220, color=(255, 214, 0), rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * min(1, t * 4))
    bubble_text(fr, 'WALLS INSIDE?', 540, 330, 90, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.4))
    return fr

def sc_brake(t, d, T):
    bg = img(R + 'hill_top.png').copy()
    ts = word_t('brake', 'SLAM') - 0.1
    def pos(y0, y1, tt):
        if tt < ts: return lerp(y0, y1, tt / ts)
        u = tt - ts
        v = (y1 - y0) / ts
        return y1 + v * u - 0.5 * v / 3.4 * u * u * (1 if u < 3.4 else 1)
    ry = pos(2, -2.5, min(t, d))
    hy = pos(16, 9, min(t, d))
    if t > ts:
        for x, y0f, y in ((HX, pos(16, 9, ts), hy), (RX, pos(2, -2.5, ts), ry)):
            for wx in (-0.9, 0.9):
                a = T2S(x + wx, y0f - 4.4 + 4.0); b = T2S(x + wx, y - 4.4 + 4.0)
                skid(bg, [a, b], w=12)
    put_top(bg, 'hero', HX, hy)
    put_top(bg, 'rival', RX, ry)
    # boss at the finish line with red flag
    bx, by = T2S(5.6, LINE_Y + 0.3)
    bh = 250
    c = chars.draw('boss', 'neutral', 'wave' if t > 0.2 else 'stand', blink=blink(t), phase=t, height=bh, flip=True)
    put(bg, c, bx, by)
    if t > 0.2:
        fa = math.sin(t * 12) * 15
        put_icon(bg, flag_icon(150), bx + 70, by - bh - 40, fa)
    fr = zoom(bg, 1.15, 560, 1150)
    bubble_text(fr, 'RED FLAG!', 540, 330, 110, color=(255, 70, 60), rot=-4, scale=pop_in(t, 0.3))
    if t > ts:
        bubble_text(fr, 'SCREEECH!', 540 + math.sin(t * 40) * 6, 470, 100, color=(255, 255, 255), rot=4, scale=pop_in(t, ts))
        fr = shake(fr, 6, T) if t < ts + 0.6 else fr
    return fr

# =============== ROAD SIDE (finish line + pond) ===============
LANE_Y = 1.8

def road_bg():
    return img(R + 'road_side.png').copy()

def put_truck_road(stage, spr, front_x, tilt=0, sink=0.0):
    fx, fy, pp = rp(front_x, LANE_Y)
    fy += sink * pp
    return place_side(stage, spr, fx, fy, pp, tilt), (fx, fy, pp)

def sc_hero(t, d, T):
    bg = road_bg()
    th = word_t('hero', 'HE') - 0.1
    u = min(1, t / th)
    front = lerp(-7.0, 0.0, 1 - (1 - u) ** 2.2)
    stopped = t >= th
    tb = t  # since braking
    amp = 34 * math.exp(-tb * 1.4) * math.cos(tb * 5.5) if not stopped else 34 * math.exp(-tb * 1.4) * math.cos(tb * 5.5)
    spr = cutaway('hero', 3, calm_surf(LEVEL, amp, t))
    (ox, oy, s), (fx, fy, pp) = put_truck_road(bg, spr, front)
    cx = ox + 330 * s
    fr = zoom(bg, 1.3, cx, fy - 60)
    inset(fr, 'welder', 'happy' if stopped else 'squint', 0, blink(t), 40, 160, 260)
    tw = word_t('hero', 'WALLS') - 0.1
    tq = word_t('hero', 'SQUEEZES') - 0.1
    tc = word_t('hero', 'CALMS') - 0.1
    if tw < t < tq:
        bubble_text(fr, 'SPLOSH!', 620, 560, 90, color=(255, 255, 255), rot=-6, scale=pop_in(t, tw))
    if tq < t < tc + 0.3:
        bubble_text(fr, 'THROUGH THE HOLES', 600, 560, 65, color=(150, 220, 255), rot=-3, scale=pop_in(t, tq))
    if t > tc:
        bubble_text(fr, 'CALM...', 620, 470, 85, color=(200, 255, 200), rot=-3, scale=pop_in(t, tc))
    if stopped:
        bubble_text(fr, 'STOPPED ON THE LINE!', 540, 1250, 70, color=(120, 255, 120), rot=3, scale=pop_in(t, th))
    return fr

@lru_cache(None)
def blur_img(name, r=16):
    return img(R + name).filter(ImageFilter.GaussianBlur(r))

def panel(stage, spr, cx, cy, wpx, label, col):
    s = wpx / 720
    im = spr.resize((int(720 * s), int(280 * s)), Image.LANCZOS)
    d = ImageDraw.Draw(stage)
    d.rounded_rectangle([cx - wpx / 2 - 20, cy - im.height / 2 - 90, cx + wpx / 2 + 20, cy + im.height / 2 + 20], radius=30, fill=(25, 35, 60, 230), outline=(255, 255, 255), width=7)
    stage.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))
    bubble_text(stage, label, cx, cy - im.height / 2 - 45, 60, color=col)

def sc_reason(t, d, T):
    bg = blur_img('road_side.png').copy()
    tc = word_t('reason', 'BAFFLES') - 0.1
    ts = word_t('reason', 'A') - 0.1
    tl = word_t('reason', 'LIKE') - 0.1
    if t < ts:
        spr = cutaway('hero', 3, calm_surf(LEVEL, 10 * math.sin(t * 4), t))
        panel(bg, spr, 540, 800, 960, 'WALLS = BAFFLES', (255, 214, 0))
        if t > tc:
            for bx in BAFFLE_X:
                x = 540 - 480 + bx * 960 / 720
                arrow(bg, (x, 520), (x, 650))
        return bg
    if t < tl:
        u = t - ts
        cu = min(1, u / 1.0)
        spr = cutaway('rival', 0, big_surf(LEVEL, lerp(0.1, 0.95, cu), 40 * (1 - cu * 0.4), 32 * cu))
        sh = min(1, max(0, (u - 0.9) / 1.2))
        panel(bg, spr, 540 + sh * 70, 800, 960, 'NO BAFFLES', (255, 120, 90))
        if u > 0.9:
            arrow(bg, (380 + sh * 70, 1060), (760 + sh * 160, 1060), col=(255, 80, 60), w=26, head=60)
            bubble_text(bg, 'SHOVE!', 560 + sh * 100, 1160, 100, color=(255, 80, 60), rot=-4, scale=pop_in(u, 0.9))
        return bg
    u = t - tl
    sp_ = min(1, max(0, (u - 0.7) / 0.8))
    cup(bg, 540 - sp_ * 40, 800, 380, t, sp_)
    bubble_text(bg, 'COFFEE', 540, 450, 110, color=(255, 214, 0), rot=-4, scale=pop_in(u, 0.05))
    if sp_ > 0.2:
        bubble_text(bg, 'SPLASH!', 700, 620, 90, color=(255, 255, 255), rot=8, scale=pop_in(u, 0.9))
    return bg

def sc_wave(t, d, T):
    bg = road_bg()
    tb = word_t('wave', 'BOOM') - 0.15
    tsh = word_t('wave', 'SHOVES') - 0.1
    # truck: decelerating towards the line, nearly stops, then shoved past it
    if t < tb:
        u = t / tb
        front = lerp(-7.5, -0.8, 1 - (1 - u) ** 2)
    else:
        u = min(1, (t - tb) / (d - tb))
        front = lerp(-0.8, 5.5, 1 - (1 - min(1, u / 0.7)) ** 3)
    tg = word_t('wave', 'GIANT') - 0.1
    cu = ease(min(1, max(0, (t - tg) / max(0.3, tb - tg))))
    if t < tb:
        surf = big_surf(LEVEL, lerp(0.1, 0.95, cu), 26 + 18 * cu, 34 * cu)
    else:
        k = math.exp(-(t - tb) * 1.2)
        surf = big_surf(LEVEL, 0.98, 40 * k, 40 * k * math.cos((t - tb) * 4))
    spr = cutaway('rival', 0, surf)
    lurch = -3 if tb < t < tb + 0.35 else 0
    (ox, oy, s), (fx, fy, pp) = put_truck_road(bg, spr, front, tilt=lurch)
    cx = ox + 330 * s
    fr = zoom(bg, 1.3, cx, fy - 60)
    inset(fr, 'rival', 'smug' if t < tg else 'shock', 1 if tg < t < tb + 1 else 0, False, 40, 160, 260)
    if tg < t < tb:
        bubble_text(fr, 'GIANT WAVE', 600, 520, 85, color=(150, 220, 255), rot=-3, scale=pop_in(t, tg))
    if tb <= t < tb + 1.2:
        bubble_text(fr, 'BOOM!', 640, 560, 160, color=(255, 120, 40), rot=-8, scale=min(1, 0.4 + (t - tb) * 5))
        fr = shake(fr, 14 * (1 - (t - tb) / 1.2), T)
    if t > tsh:
        bubble_text(fr, 'PAST THE LINE!', 540, 1250, 80, color=(255, 80, 60), rot=3, scale=pop_in(t, tsh))
    return fr

PFRONT = 5.5
SHORE_Y = -10.0

def sc_pond(t, d, T):
    bg = road_bg()
    tc = word_t('pond', 'CRACK') - 0.15
    tk = word_t('pond', 'SINKS') - 0.1
    tb = word_t('pond', 'BOSS') - 0.2
    sink = 0.0 if t < tk else ease(min(1, (t - tk) / 0.8))
    spr = img(SP + 'side_rival.png')
    fx, fy, pp = rp(PFRONT, LANE_Y)
    hc = fx - 3.0 * pp
    if t >= tc:
        ice_cracks(bg, hc, fy, pp * 6, min(1, (t - tc) * 4))
    hl = fx - 5.0 * pp
    if sink > 0:
        dd = ImageDraw.Draw(bg)
        dd.ellipse([hl, fy - 0.45 * pp, fx + 1.2 * pp, fy + 0.8 * pp], fill=(25, 55, 85), outline=(240, 250, 255), width=6)
    lay = Image.new('RGBA', bg.size, (0, 0, 0, 0))
    place_side(lay, spr, fx, fy + 1.4 * pp * sink, pp, tilt=-9 * sink)
    if sink > 0:
        m = Image.new('L', bg.size, 255)
        ImageDraw.Draw(m).rectangle([int(hl), int(fy + 0.2 * pp), W, H], fill=0)
        lay.putalpha(Image.composite(lay.getchannel('A'), Image.new('L', bg.size, 0), m))
    bg.alpha_composite(lay)
    if sink > 0:
        dd = ImageDraw.Draw(bg)
        rnd = random.Random(2)
        for i in range(8):
            x = hl + rnd.uniform(0.2, 7.0) * pp
            dd.polygon([(x, fy + 0.15 * pp), (x + 0.6 * pp, fy - 0.05 * pp), (x + 1.1 * pp, fy + 0.3 * pp), (x + 0.3 * pp, fy + 0.5 * pp)],
                       fill=(225, 240, 252), outline=(60, 90, 120), width=3)
        # splash rings
        r = (0.5 + sink) * pp
        dd.arc([fx - 1.5 * pp - r * 2, fy - r * 0.3, fx - 1.5 * pp + r * 2, fy + r * 0.5], 180, 360, fill=(240, 250, 255), width=5)
    if sink > 0.5:
        rtop = fy - 3.2 * pp + 0.45 * pp * sink
        c = chars.draw('rival', 'shock', 'arms_up', blink=False, phase=t, height=int(1.8 * pp), flip=True)
        put(bg, c, fx - 8.3 * pp, rtop)
    # shore: hero + boss
    hx, hy, hp = rp(-5.0, SHORE_Y)
    ch = int(1.8 * hp)
    put(bg, chars.draw('welder', 'laugh' if t > tk else 'happy', 'laugh' if t > tk else 'stand', blink=blink(t), phase=t, height=ch), hx, hy)
    if t >= tb:
        v = ease((t - tb) / 0.7)
        bx0, by0, bp = rp(-1.6, SHORE_Y)
        bx = lerp(-200, bx0, v)
        c = chars.draw('boss', 'smug', 'point', blink=blink(t, 5), phase=t, height=ch, flip=False)
        put(bg, c, bx, by0)
        put_icon(bg, stool_icon(int(ch * 0.42)), bx + ch * 0.42, by0 - ch * 0.48)
        put_icon(bg, bucket_icon(int(ch * 0.3)), bx + ch * 0.75, by0 - ch * 0.15)
    fr = zoom(bg, 1.22, 540, 1080)
    if tc <= t < tc + 1.0:
        bubble_text(fr, 'CRACK!', 640, 520, 150, color=(180, 230, 255), rot=-6, scale=min(1, 0.4 + (t - tc) * 5))
    if tk <= t < tb:
        bubble_text(fr, 'GLUG GLUG', 640, 520, 100, color=(150, 220, 255), rot=4, scale=pop_in(t, tk + 0.3))
    if t > tb + 0.8:
        bubble_text(fr, 'START', 540, 440, 100, color=(255, 255, 255), rot=-4, scale=pop_in(t, tb + 0.8))
        bubble_text(fr, 'MILKING!', 540, 560, 130, color=(255, 214, 0), rot=-4, scale=pop_in(t, tb + 1.0))
    if tc < t < tc + 0.4:
        fr = shake(fr, 10, T)
    return fr

SCENES = [('weld', sc_weld), ('boss', sc_boss), ('rival', sc_rival), ('stakes', sc_stakes), ('race', sc_race),
          ('question', sc_question), ('brake', sc_brake), ('hero', sc_hero), ('reason', sc_reason), ('wave', sc_wave),
          ('pond', sc_pond)]

def scene_bounds():
    out = []
    for i, (nm, fn) in enumerate(SCENES):
        st = 0 if i == 0 else SEG[nm]['start'] - 0.06
        en = (SEG[SCENES[i + 1][0]]['start'] - 0.06) if i + 1 < len(SCENES) else SEG[nm]['start'] + SEG[nm]['dur'] + 1.8
        out.append((nm, fn, st, en))
    return out

def frame_at(T):
    for nm, fn, st, en in scene_bounds():
        if st <= T < en:
            fr = fn(T - st, en - st, T).convert('RGBA')
            caption(fr, T)
            return fr.convert('RGB')

def render_scene(idx, out):
    nm, fn, st, en = scene_bounds()[idx]
    n0, n1 = int(round(st * FPS)), int(round(en * FPS))
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', out + '.tmp.mp4'], stdin=subprocess.PIPE)
    for n in range(n0, n1):
        T = n / FPS
        fr = fn(T - st, en - st, T).convert('RGBA')
        caption(fr, T)
        p.stdin.write(fr.convert('RGB').tobytes())
    p.stdin.close(); p.wait()
    if p.returncode == 0:
        os.replace(out + '.tmp.mp4', out)

if __name__ == '__main__':
    if sys.argv[1] == 'still':
        for T in map(float, sys.argv[2:]):
            frame_at(T).save(BASE + 'test_%05.1f.jpg' % T, quality=80)
    elif sys.argv[1] == 'mid':
        for nm, fn, st, en in scene_bounds():
            if len(sys.argv) > 2 and nm not in sys.argv[2:]: continue
            for f in (0.3, 0.85):
                T = st + (en - st) * f
                frame_at(T).save(BASE + 'm_%s_%d.jpg' % (nm, int(f * 100)), quality=70)
    else:
        for i in map(int, sys.argv[2:]):
            render_scene(i, BASE + 'out/s%02d.mp4' % i)
