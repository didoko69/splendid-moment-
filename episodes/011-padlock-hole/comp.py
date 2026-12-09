import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep011')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep011/'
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



KEY = {'TINY', 'HOLE', 'PADLOCK', 'DRILLS', 'WHISTLE', 'BET', 'MONTH', 'WASHES', 'YEAR', 'RAINS', 'THIRTY', 'LEAKY',
       'GENIUS', 'WHY', 'GUESS', 'CLICK', 'OPEN', 'RAIN', 'DRIP', 'OUT', 'NEVER', 'RUSTS', 'FLOWERPOT', 'DRAIN', 'NO',
       'SAT', 'RUSTY', 'LUMP', 'YANKS', 'FLIPS', 'DRILL', 'NEW', 'LOCK', 'BIKE', 'BIKES'}

# =============== EPISODE 011 HELPERS ===============
LOCK_CAM = ((0.3, -1.25, -1.15), (0.02, 0.0, -0.12), 50)
SIDE_CAM = ((0.0, -10.5, 3.0), (0.0, 3.0, 0.9), 26)
RACK_X = (-0.8, 0.8)
BIKE_Y = -3.25
BPPM = 240
INKC = (15, 15, 15)
WATER = (90, 170, 255)

def lp(p): return proj(*LOCK_CAM, p)
def sp(x, y, z=0.0): return proj(*SIDE_CAM, (x, y, z))

HOLE = lp((0.15, 0.0, -0.30))[:2]
BODY_TOP = lp((0.0, -0.12, 0.28))[:2]

def comp(stage, im, x, y):
    """alpha-composite allowing negative / overflowing positions."""
    x, y = int(x), int(y)
    x0, y0 = max(0, -x), max(0, -y)
    x1, y1 = min(im.width, stage.width - x), min(im.height, stage.height - y)
    if x1 <= x0 or y1 <= y0: return
    stage.alpha_composite(im.crop((x0, y0, x1, y1)), (x + x0, y + y0))

def paste_rot(stage, im, anchor, xy, rot=0.0):
    w, h = im.size; ax, ay = anchor
    Rr = int(math.hypot(max(ax, w - ax), max(ay, h - ay))) + 2
    c = Image.new('RGBA', (2 * Rr, 2 * Rr), (0, 0, 0, 0))
    c.alpha_composite(im, (Rr - int(ax), Rr - int(ay)))
    if rot: c = c.rotate(rot, resample=Image.BICUBIC)
    comp(stage, c, xy[0] - Rr, xy[1] - Rr)

def put_c(stage, im, x, y):
    comp(stage, im, x - im.width / 2, y - im.height)

def inset(stage, kind, expr, mouth, blk, x=40, y=170, h=300):
    x, y = int(x), int(y)
    d = ImageDraw.Draw(stage)
    d.rounded_rectangle([x, y, x + h + 20, y + h + 20], radius=30, fill=(30, 40, 70), outline=(255, 255, 255), width=8)
    hd = chars.head(kind, expr, mouth, blk, height=h)
    stage.alpha_composite(hd, (x + 10, y + 10 + 4))
    d.rounded_rectangle([x, y, x + h + 20, y + h + 20], radius=30, outline=(255, 255, 255), width=8)

def icon(draw_fn, w, h, S2=3):
    im = Image.new('RGBA', (w * S2, h * S2), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(im), w * S2, h * S2, 5 * S2)
    return im.resize((w, h), Image.LANCZOS)

def put_icon(stage, im, cx, cy, rot=0):
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    comp(stage, im, cx - im.width / 2, cy - im.height / 2)

@lru_cache(maxsize=60)
def lock_icon(s, rusty=False, hole=True, shine=True):
    if s < 30: return Image.new('RGBA', (2, 2), (0, 0, 0, 0))
    def f(d, W2, H2, o):
        sh = (120, 72, 40) if rusty else (205, 208, 215)
        d.arc([W2 * 0.22, H2 * 0.02, W2 * 0.78, H2 * 0.62], 180, 360, fill=INKC, width=int(W2 * 0.13))
        d.arc([W2 * 0.22 + o * 0.6, H2 * 0.02 + o * 0.6, W2 * 0.78 - o * 0.6, H2 * 0.62 - o * 0.6], 180, 360, fill=sh, width=int(W2 * 0.13) - 2 * o)
        for x in (0.22, 0.78):
            d.rectangle([W2 * x - W2 * 0.065, H2 * 0.3, W2 * x + W2 * 0.065, H2 * 0.45], fill=sh, outline=INKC, width=o)
        body = (150, 70, 30) if rusty else (180, 185, 195)
        d.rounded_rectangle([W2 * 0.08, H2 * 0.4, W2 * 0.92, H2 * 0.97], radius=W2 * 0.08, fill=body, outline=INKC, width=o)
        for k in range(1, 5):
            y = H2 * (0.4 + 0.57 * k / 5)
            d.line([(W2 * 0.1, y), (W2 * 0.9, y)], fill=(110, 50, 20) if rusty else (140, 145, 155), width=o // 2)
        if rusty:
            rnd = random.Random(1)
            for k in range(14):
                x, y, r = rnd.uniform(0.15, 0.85) * W2, rnd.uniform(0.45, 0.92) * H2, rnd.uniform(0.02, 0.05) * W2
                d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=(205, 105, 30))
        d.ellipse([W2 * 0.42, H2 * 0.58, W2 * 0.58, H2 * 0.72], fill=INKC)
        d.polygon([(W2 * 0.46, H2 * 0.68), (W2 * 0.54, H2 * 0.68), (W2 * 0.56, H2 * 0.84), (W2 * 0.44, H2 * 0.84)], fill=INKC)
        if hole:
            d.ellipse([W2 * 0.72, H2 * 0.88, W2 * 0.82, H2 * 0.96], fill=INKC)
    return icon(f, int(s * 0.8), int(s))

@lru_cache(maxsize=40)
def whistle_icon(s):
    def f(d, W2, H2, o):
        d.rounded_rectangle([W2 * 0.05, H2 * 0.3, W2 * 0.6, H2 * 0.55], radius=H2 * 0.08, fill=(240, 200, 30), outline=INKC, width=o)
        d.ellipse([W2 * 0.35, H2 * 0.3, W2 * 0.95, H2 * 0.9], fill=(240, 200, 30), outline=INKC, width=o)
        d.ellipse([W2 * 0.55, H2 * 0.5, W2 * 0.75, H2 * 0.7], fill=(200, 150, 10), outline=INKC, width=o)
        d.rectangle([W2 * 0.12, H2 * 0.36, W2 * 0.26, H2 * 0.48], fill=INKC)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def bucket_icon(s):
    def f(d, W2, H2, o):
        d.arc([W2 * 0.2, H2 * 0.02, W2 * 0.8, H2 * 0.6], 180, 360, fill=INKC, width=o * 2)
        d.polygon([(W2 * 0.12, H2 * 0.3), (W2 * 0.88, H2 * 0.3), (W2 * 0.78, H2 * 0.97), (W2 * 0.22, H2 * 0.97)], fill=(60, 140, 230), outline=INKC, width=o)
        for k in range(5):
            x, y, r = W2 * (0.2 + k * 0.15), H2 * (0.26 - (k % 2) * 0.06), W2 * 0.08
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255), outline=INKC, width=o // 2)
        d.rounded_rectangle([W2 * 0.55, H2 * 0.05, W2 * 0.95, H2 * 0.25], radius=W2 * 0.05, fill=(250, 220, 60), outline=INKC, width=o)
    return icon(f, int(s), int(s))

def calendar(stage, cx, cy, s, day, label='DAY'):
    d = ImageDraw.Draw(stage)
    x0, y0, x1, y1 = cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2
    d.rounded_rectangle([x0 + 8, y0 + 10, x1 + 8, y1 + 10], radius=s * 0.08, fill=(0, 0, 0, 110))
    d.rounded_rectangle([x0, y0, x1, y1], radius=s * 0.08, fill=(252, 252, 250), outline=INKC, width=max(4, int(s * 0.03)))
    d.rounded_rectangle([x0, y0, x1, y0 + s * 0.3], radius=s * 0.08, fill=(220, 40, 40), outline=INKC, width=max(4, int(s * 0.03)))
    for rx in (0.3, 0.7):
        d.rounded_rectangle([x0 + s * rx - s * 0.03, y0 - s * 0.08, x0 + s * rx + s * 0.03, y0 + s * 0.08], radius=s * 0.02, fill=(90, 90, 95), outline=INKC, width=3)
    f1 = ImageFont.truetype(FONTP, int(s * 0.17))
    d.text((cx, y0 + s * 0.16), label, font=f1, fill=(255, 255, 255), anchor='mm')
    f2 = ImageFont.truetype(FONTP, int(s * 0.42))
    d.text((cx, y0 + s * 0.64), str(day), font=f2, fill=INKC, anchor='mm')

def drop(d, x, y, r, col=WATER):
    d.polygon([(x, y - r * 2.1), (x - r * 0.85, y - r * 0.4), (x + r * 0.85, y - r * 0.4)], fill=col, outline=INKC)
    d.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=INKC, width=max(2, int(r * 0.25)))
    d.ellipse([x - r * 0.45, y - r * 0.55, x - r * 0.1, y - r * 0.2], fill=(230, 245, 255))

def drip_stream(stage, x, y, t, n=5, fall=420, r=13, speed=1.6, seed=0):
    d = ImageDraw.Draw(stage)
    for i in range(n):
        ph = (t * speed + i / n + seed * 0.13) % 1
        yy = y + 14 + ph * ph * fall
        drop(d, x, yy, r * (1 - 0.3 * ph))

def ring(stage, x, y, r, t, col=(255, 60, 50)):
    d = ImageDraw.Draw(stage)
    rr = r * (1 + 0.08 * math.sin(t * 9))
    d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=INKC, width=20)
    d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=col, width=11)

def flash(frame, k):
    if k <= 0: return frame
    return Image.blend(frame.convert('RGB'), Image.new('RGB', frame.size, (255, 255, 255)), min(1, k)).convert('RGBA')

def darken(im, k=0.75):
    return Image.blend(im.convert('RGB'), Image.new('RGB', im.size, (10, 15, 30)), 1 - k).convert('RGBA')

@lru_cache(None)
def blur_img(name, r=18, k=0.6):
    return darken(img(R + name).filter(ImageFilter.GaussianBlur(r)), k)

# ---- drill (2D) pointing up at a point ----
def drill_up(stage, tip, s, t, spin=True):
    d = ImageDraw.Draw(stage)
    x, y = tip
    j = math.sin(t * 70) * 3 if spin else 0
    x += j
    L = s * 0.55
    d.polygon([(x, y), (x - s * 0.035, y + s * 0.06), (x - s * 0.035, y + L), (x + s * 0.035, y + L), (x + s * 0.035, y + s * 0.06)], fill=(175, 178, 185), outline=INKC)
    if spin:
        for k in range(5):
            yy = y + s * 0.08 + ((k / 5 + t * 6) % 1) * (L - s * 0.1)
            d.line([(x - s * 0.035, yy), (x + s * 0.035, yy + s * 0.03)], fill=(90, 92, 98), width=max(2, int(s * 0.012)))
    cy = y + L
    d.rounded_rectangle([x - s * 0.09, cy, x + s * 0.09, cy + s * 0.2], radius=s * 0.03, fill=(60, 62, 68), outline=INKC, width=max(3, int(s * 0.015)))
    d.rounded_rectangle([x - s * 0.16, cy + s * 0.18, x + s * 0.16, cy + s * 0.75], radius=s * 0.06, fill=(245, 190, 20), outline=INKC, width=max(4, int(s * 0.018)))
    d.rounded_rectangle([x + s * 0.02, cy + s * 0.7, x + s * 0.26, cy + s * 1.2], radius=s * 0.05, fill=(40, 42, 48), outline=INKC, width=max(4, int(s * 0.018)))

def shavings(stage, x, y, t, seed=0):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(14):
        ph = (t * 2.5 + i / 14) % 1
        a = rnd.uniform(0.3, 2.8)
        L = 30 + 200 * ph
        xx, yy = x + math.cos(a) * L * (1 if i % 2 else -1), y + math.sin(a) * L * 0.4 + ph * ph * 260
        d.arc([xx - 12, yy - 8, xx + 12, yy + 8], rnd.uniform(0, 180), rnd.uniform(200, 360), fill=(225, 228, 235), width=5)

# ---- street placement ----
FEET = 1728
CH = 556

def bike_spr(who):
    return img(SP + 'bike_%s.png' % who)

def put_bike(stage, who, cx_world, rot=0.0, pivot_px=None, y_world=BIKE_Y):
    fx, fy, pp = sp(cx_world, y_world)
    s = pp / BPPM
    im = bike_spr(who)
    im = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
    if pivot_px is None:
        comp(stage, im, fx - 240 * s, fy - 280 * s)
    else:
        px, py = pivot_px
        paste_rot(stage, im, (px * s, py * s), (fx + (px - 240) * s, fy + (py - 280) * s), rot)
    return fx, fy, pp

def bikes(stage, hero=True, rival=True, locks=False, t=0.0):
    out = {}
    for who, x, show in (('hero', RACK_X[0], hero), ('rival', RACK_X[1], rival)):
        if show:
            out[who] = put_bike(stage, who, x)
    return out

def person(stage, kind, x, expr='neutral', pose='stand', talk=False, t=0.0, flip=False, prop=None, h=CH, feet=FEET, seed=0):
    c = chars.draw(kind, expr, pose, mouth_open=talking(t) if talk else 0, blink=blink(t, seed), phase=t, height=h, flip=flip, prop=prop)
    put_c(stage, c, x, feet)
    return c

HERO, RIVAL = 'driver', 'rival'
HX_, RX_ = 150, 935

# =============== SCENES ===============
def lock_scene(name, t, z, cx, cy, wet=False, rain_n=0):
    bg = img(R + name).copy()
    return bg

def sc_hook(t, d, T):
    bg = img(R + 'lock_hero.png').copy()
    hx, hy = HOLE
    td = word_t('hook', 'DRILLS') - 0.15
    if t < 2.0:
        ring(bg, hx, hy, 62, t)
        arrow(bg, (hx + 230, hy + 260), (hx + 55, hy + 60), col=(255, 60, 50), w=18, head=48)
    if td < t < td + 2.3:
        u = ease((t - td) / 0.35) * (1 - ease((t - td - 1.95) / 0.35))
        drill_up(bg, (hx, hy + 18 + (1 - u) * 700), 420, t, spin=u > 0.9)
        if u > 0.9:
            shavings(bg, hx, hy + 20, t, seed=int(t * 4))
    z = lerp(1.0, 1.06, ease(t / d))
    fr = zoom(bg, z, 560, 940)
    if t < 2.0:
        bubble_text(fr, 'WHY IS THERE', 540, 200, 110, color=(255, 255, 255), rot=-3)
        bubble_text(fr, 'A HOLE HERE?', 540, 335, 125, color=(255, 214, 0), rot=-3)
    if td + 0.35 < t < td + 1.95:
        if int(t * 8) % 2 == 0:
            bubble_text(fr, 'BRRRRR!', 800, 1260, 80, color=(150, 220, 255), rot=8)
    return fr

def sc_mock(t, d, T):
    bg = img(R + 'street.png').copy()
    bikes(bg)
    tw = word_t('mock', 'WHISTLE') - 0.1
    td_ = word_t('mock', 'DID') - 0.1
    person(bg, HERO, HX_, 'happy' if t < tw else 'worried', 'stand', t=t, prop='drill')
    person(bg, RIVAL, RX_, 'laugh' if t < td_ else 'smug', 'laugh' if t < td_ else 'point', talk=t > td_, t=t, flip=True, seed=3)
    put_icon(bg, lock_icon(110), HX_ + 120, 1300)
    z = lerp(1.08, 1.14, ease(t / d))
    fr = zoom(bg, z, 540, 1250)
    if t < td_:
        bubble_text(fr, 'HA HA HA!', 640, 640, 110, color=(255, 255, 255), rot=6, scale=pop_in(t, 0.2))
    else:
        bubble_text(fr, 'A LOCK...', 540, 560, 110, color=(255, 255, 255), rot=-4, scale=pop_in(t, td_))
        if t > tw:
            bubble_text(fr, 'OR A WHISTLE?!', 540, 700, 100, color=(255, 214, 0), rot=-4, scale=pop_in(t, tw))
            put_icon(fr, whistle_icon(int(220 * pop_in(t, tw + 0.1)) + 4), 540, 900, math.sin(t * 8) * 8)
    return fr

def sc_stakes(t, d, T):
    bg = img(R + 'street.png').copy()
    bk = bikes(bg)
    tb = word_t('stakes', 'BOTH') - 0.1
    tw = word_t('stakes', "WHOEVER'S") - 0.1
    person(bg, HERO, HX_, 'happy' if t < tw else 'squint', 'stand', t=t)
    person(bg, RIVAL, RX_, 'smug', 'point' if t < tb else 'hips', talk=True, t=t, flip=True, seed=3)
    if t > tb:
        k = pop_in(t, tb + 0.2, 4)
        for who, hole in (('hero', True), ('rival', False)):
            fx, fy, pp = bk[who]
            put_icon(bg, lock_icon(int(150 * k) + 4, False, hole), fx, fy - pp * 1.35)
    fr = zoom(bg, 1.08, 540, 1250)
    if t < tb:
        bubble_text(fr, 'THE BET!', 540, 600, 160, color=(255, 80, 60), rot=-6, scale=pop_in(t, 0.1))
    elif t < tw:
        calendar(fr, 540, 520, 300 * pop_in(t, tb, 5) + 1, 30, 'DAYS')
        bubble_text(fr, 'LOCKED OUTSIDE', 540, 760, 80, color=(255, 255, 255), rot=3, scale=pop_in(t, tb + 0.4))
        if t > tb + 1.0:
            bubble_text(fr, 'HOLE', 330, 1020, 60, color=(120, 255, 120), scale=pop_in(t, tb + 1.0))
            bubble_text(fr, 'NO HOLE', 760, 1020, 60, color=(255, 150, 90), scale=pop_in(t, tb + 1.2))
    else:
        bubble_text(fr, "LOCK WON'T OPEN?", 540, 450, 80, color=(255, 255, 255), rot=-3, scale=pop_in(t, tw))
        put_icon(fr, bucket_icon(int(260 * pop_in(t, tw + 0.3)) + 4), 540, 680, math.sin(t * 5) * 6)
        tyr = word_t('stakes', 'YEAR') - 0.1
        if t > tyr - 0.6:
            bubble_text(fr, 'WASH HIS BIKE', 540, 880, 85, color=(255, 214, 0), rot=3, scale=pop_in(t, tyr - 0.6))
            bubble_text(fr, 'ALL YEAR!', 540, 990, 100, color=(255, 80, 60), rot=3, scale=pop_in(t, tyr))
    return fr

def sc_rain(t, d, T):
    bg = img(R + 'street_rain.png').copy()
    bk = bikes(bg)
    for who, hole in (('hero', True), ('rival', False)):
        fx, fy, pp = bk[who]
        put_icon(bg, lock_icon(120, False, hole), fx, fy - pp * 1.35)
    te = word_t('rain', 'ENJOY') - 0.15
    day = 1 + int(29 * ease(min(1, t / max(0.5, te - 0.2))))
    fr = zoom(bg, lerp(1.05, 1.15, t / d), 540, 1200)
    rain(fr, t, n=200, seed=2)
    calendar(fr, 540, 520 if t < te else 470, 330 if t < te else 230, day)
    if 0.9 < t < 1.05 or 1.2 < t < 1.3:
        fr = flash(fr, 0.6)
    if t < te:
        bubble_text(fr, 'RAIN... RAIN... RAIN...', 540, 820, 66, color=(150, 220, 255), rot=-3, scale=pop_in(t, 0.4))
    else:
        inset(fr, RIVAL, 'laugh', talking(t), False, W - 360, 140, 300)
        bubble_text(fr, 'LEAKY LOCK!', 540, 760, 110, color=(255, 214, 0), rot=-5, scale=pop_in(t, te + 0.3))
    return fr

def lock_drops(stage, t, n=6, seed=0):
    """water drops crawling down the lock's front face."""
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(n):
        x = lerp(330, 760, rnd.uniform(0, 1))
        ph = (t * rnd.uniform(0.12, 0.25) + rnd.uniform(0, 1)) % 1
        y = lerp(420, 1050, ph)
        drop(d, x, y, 12)

def sc_question(t, d, T):
    bg = img(R + 'lock_hero_wet.png').copy()
    hx, hy = HOLE
    lock_drops(bg, t)
    tg = word_t('question', 'GUESS') - 0.1
    z = lerp(1.0, 1.25, ease(t / d))
    fr = zoom(bg, z, hx - 60, hy - 200)
    rain(fr, t, n=120, seed=4, col=(210, 225, 255, 110))
    bubble_text(fr, '?', 850 + math.sin(t * 5) * 6, 560, 260, color=(255, 214, 0), rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * min(1, t * 4))
    bubble_text(fr, 'A HOLE... WHY?', 540, 250, 100, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.3))
    if t > tg:
        bubble_text(fr, 'GUESS WHY', 540, 1250, 110, color=(255, 214, 0), rot=3, scale=pop_in(t, tg))
    return fr

def sc_open(t, d, T):
    tc = word_t('open', 'CLICK') - 0.1
    opened = t >= tc
    bg = img(R + ('lock_open.png' if opened else 'lock_hero_wet.png')).copy()
    hx, hy = HOLE
    if opened:
        drip_stream(bg, hx, hy, t - tc, n=6, fall=520, r=15, speed=1.5)
    fr = zoom(bg, 1.12 if not opened else lerp(1.12, 1.05, ease((t - tc) / 0.4)), hx - 60, hy - 250)
    rain(fr, t, n=90, seed=5, col=(210, 225, 255, 100))
    calendar(fr, 170, 250, 230, 30)
    inset(fr, HERO, 'happy' if opened else 'squint', 0, blink(t), W - 340, 140, 280)
    if opened:
        bubble_text(fr, 'CLICK!', 540, 560, 170, color=(120, 255, 120), rot=-6, scale=min(1, 0.4 + (t - tc) * 5))
        if t - tc < 0.35:
            fr = shake(fr, 10, T)
    return fr

# ---- cutaway diagram of a lock ----
def lock_cutaway(stage, cx, cy, s, t, water=0.0, drain=True, rusty=0.0, inflow=True, outflow=0.0, label=True):
    d = ImageDraw.Draw(stage)
    bw, bh = s * 0.9, s
    x0, y0, x1, y1 = cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2
    # shackle
    R_ = bw * 0.3
    d.arc([cx - R_, y0 - R_ * 1.9, cx + R_, y0 + R_ * 0.1], 180, 360, fill=INKC, width=int(s * 0.1))
    d.arc([cx - R_ + 5, y0 - R_ * 1.9 + 5, cx + R_ - 5, y0 + R_ * 0.1 - 5], 180, 360, fill=(205, 208, 215), width=int(s * 0.1) - 10)
    for sx in (-1, 1):
        d.rectangle([cx + sx * R_ - s * 0.05, y0 - R_ * 0.9, cx + sx * R_ + s * 0.05, y0 + s * 0.3], fill=(205, 208, 215), outline=INKC, width=5)
    # body (x-ray)
    d.rounded_rectangle([x0, y0, x1, y1], radius=s * 0.08, fill=(58, 64, 76), outline=INKC, width=10)
    d.rounded_rectangle([x0 + 10, y0 + 10, x1 - 10, y1 - 10], radius=s * 0.07, outline=(255, 214, 0), width=6)
    # pin stack mechanism
    for k in range(4):
        px = cx - bw * 0.22 + k * bw * 0.11
        d.rectangle([px - 10, y0 + bh * 0.42, px + 10, y0 + bh * 0.66], fill=(200, 170, 60), outline=INKC, width=3)
        d.rectangle([px - 10, y0 + bh * 0.3, px + 10, y0 + bh * 0.42], fill=(170, 175, 185), outline=INKC, width=3)
    d.rounded_rectangle([cx - bw * 0.3, y0 + bh * 0.66, cx + bw * 0.12, y0 + bh * 0.76], radius=8, fill=(150, 150, 158), outline=INKC, width=3)
    # keyhole + drain hole at the bottom
    d.rectangle([cx - bw * 0.15, y1 - 14, cx - bw * 0.03, y1 + 4], fill=(10, 10, 10))
    hxp = cx + bw * 0.3
    if drain:
        d.rectangle([hxp - 13, y1 - 14, hxp + 13, y1 + 6], fill=(10, 10, 10))
    # water level inside
    if water > 0:
        lvl = y1 - 14 - water * bh * 0.32
        ov = Image.new('RGBA', stage.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        pts = [(x0 + 14, y1 - 14)] + [(x, lvl + 5 * math.sin(x * 0.05 + t * 5)) for x in range(int(x0 + 14), int(x1 - 13), 8)] + [(x1 - 14, y1 - 14)]
        od.polygon(pts, fill=(60, 150, 255, 200))
        stage.alpha_composite(ov)
    if rusty > 0:
        rnd = random.Random(7)
        for k in range(int(26 * rusty)):
            x, y, r = rnd.uniform(x0 + 25, x1 - 25), rnd.uniform(y0 + bh * 0.3, y1 - 20), rnd.uniform(10, 24)
            d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=(190, 85, 25), outline=(110, 45, 10), width=3)
    # inflow drops at shackle holes
    if inflow:
        for sx in (-1, 1):
            for i in range(3):
                ph = (t * 1.3 + i / 3 + (sx > 0) * 0.5) % 1
                drop(d, cx + sx * R_, y0 - R_ * 0.4 + ph * (bh * 0.75), 12)
    if outflow > 0:
        drip_stream(stage, hxp, y1, t, n=5, fall=260 * outflow + 60, r=14, speed=1.8)
    return hxp, y1

def flowerpot(stage, cx, cy, s, t, flow=1.0):
    d = ImageDraw.Draw(stage)
    top, bot = cy - s * 0.35, cy + s * 0.4
    # plant
    for a, L in ((-0.5, 0.55), (0.0, 0.7), (0.5, 0.55)):
        ex, ey = cx + math.sin(a) * s * L * 0.6, top - math.cos(a) * s * L * 0.7
        d.line([(cx, top), (ex, ey)], fill=INKC, width=14); d.line([(cx, top), (ex, ey)], fill=(60, 160, 60), width=8)
        d.ellipse([ex - s * 0.11, ey - s * 0.07, ex + s * 0.11, ey + s * 0.07], fill=(80, 190, 70), outline=INKC, width=5)
    d.polygon([(cx - s * 0.42, top), (cx + s * 0.42, top), (cx + s * 0.3, bot), (cx - s * 0.3, bot)], fill=(205, 105, 55), outline=INKC)
    d.line([(cx - s * 0.42, top), (cx + s * 0.42, top), (cx + s * 0.3, bot), (cx - s * 0.3, bot), (cx - s * 0.42, top)], fill=INKC, width=9)
    d.rounded_rectangle([cx - s * 0.47, top - s * 0.06, cx + s * 0.47, top + s * 0.07], radius=10, fill=(215, 115, 60), outline=INKC, width=8)
    d.rectangle([cx - 14, bot - 6, cx + 14, bot + 4], fill=(10, 10, 10))
    # watering-can drops from above + drain below
    for i in range(4):
        ph = (t * 1.5 + i / 4) % 1
        drop(d, cx + (i - 1.5) * 30, top - s * 0.8 + ph * s * 0.6, 12)
    if flow > 0:
        drip_stream(stage, cx, bot, t, n=5, fall=230, r=14, speed=1.8, seed=2)

def sc_reason(t, d, T):
    bg = blur_img('lock_hero_wet.png').copy()
    th = word_t('reason', 'THAT') - 0.1
    tn = word_t('reason', 'NEVER') - 0.1
    tl = word_t('reason', 'LIKE') - 0.1
    if t < tl:
        water = min(1, t / 1.2) if t < th else max(0.05, 1 - (t - th) / 1.0)
        hxp, hy_ = lock_cutaway(bg, 540, 860, 560, t, water=water, outflow=1.0 if t > th else 0.0)
        bubble_text(bg, 'RAIN GETS IN', 540, 300, 95, color=(150, 220, 255), rot=-3, scale=pop_in(t, 0.1))
        if t > th:
            arrow(bg, (hxp + 150, hy_ - 230), (hxp + 40, hy_ - 10), col=(255, 214, 0), w=16, head=44)
            bubble_text(bg, 'DRAIN', hxp + 175, hy_ - 380, 80, color=(255, 214, 0), rot=4, scale=pop_in(t, th))
            bubble_text(bg, 'HOLE', hxp + 175, hy_ - 290, 80, color=(255, 214, 0), rot=4, scale=pop_in(t, th))
        if t > tn:
            bubble_text(bg, 'NO RUST!', 540, 1290, 100, color=(120, 255, 120), rot=-4, scale=pop_in(t, tn))
        return bg
    u = t - tl
    flowerpot(bg, 540, 860, 520, t)
    bubble_text(bg, 'FLOWERPOT', 540, 330, 110, color=(255, 214, 0), rot=-4, scale=pop_in(u, 0.05))
    if u > 0.9:
        bubble_text(bg, 'SAME TRICK!', 540, 1250, 90, color=(255, 255, 255), rot=3, scale=pop_in(u, 0.9))
    return bg

def sc_rust(t, d, T):
    tw = word_t('rust', 'WATER') - 0.1
    tn = word_t('rust', 'NOW') - 0.1
    if tw <= t < tn:
        bg = blur_img('lock_rival.png').copy()
        lock_cutaway(bg, 540, 860, 560, t, water=1.0, drain=False, rusty=min(1, (t - tw) / 1.4), inflow=False)
        bubble_text(bg, 'WATER STUCK', 540, 300, 100, color=(150, 220, 255), rot=-3, scale=pop_in(t, tw))
        bubble_text(bg, 'INSIDE...', 540, 420, 90, color=(255, 255, 255), rot=-3, scale=pop_in(t, tw + 0.3))
        return bg
    bg = img(R + 'lock_rival.png').copy()
    hx, hy = HOLE
    if t < tw:
        ring(bg, hx, hy, 62, t)
        dd = ImageDraw.Draw(bg)
        for a, b in (((hx - 40, hy - 40), (hx + 40, hy + 40)), ((hx + 40, hy - 40), (hx - 40, hy + 40))):
            dd.line([a, b], fill=INKC, width=22); dd.line([a, b], fill=(255, 60, 50), width=12)
    z = 1.08 if t < tn else lerp(1.08, 1.3, ease((t - tn) / 0.5))
    fr = zoom(bg, z, hx - 60, hy - 250)
    rain(fr, t, n=90, seed=6, col=(210, 225, 255, 100))
    inset(fr, RIVAL, 'worried' if t < tn else 'shock', 0, blink(t), W - 340, 140, 280)
    if t < tw:
        bubble_text(fr, 'NO HOLE', 400, 300, 120, color=(255, 120, 90), rot=-4, scale=pop_in(t, 0.2))
    else:
        bubble_text(fr, 'RUSTY LUMP!', 500, 560, 120, color=(255, 140, 40), rot=-5, scale=pop_in(t, tn))
        if t - tn < 0.3: fr = shake(fr, 8, T)
    return fr

def sc_fall(t, d, T):
    bg = img(R + 'street_rain.png').copy()
    ty = word_t('fall', 'YANKS') - 0.1
    tf = word_t('fall', 'FLIPS') - 0.15
    u = ease(min(1, max(0, (t - tf) / 0.6)))
    fx, fy, pp = sp(RACK_X[1], BIKE_Y)
    rx = 900
    person(bg, HERO, HX_ + 40, 'laugh' if t > tf + 0.3 else 'happy', 'laugh' if t > tf + 0.3 else 'stand', t=t)
    if u < 0.55:
        yank = math.sin(t * 22) * 5 if ty < t < tf else 0
        if u <= 0:
            put_bike(bg, 'rival', RACK_X[1] + yank / pp)
        person(bg, RIVAL, rx + yank, 'angry' if t < tf else 'shock', 'arms_up' if ty < t else 'stand', t=t, flip=True, seed=3)
    else:
        c = chars.draw(RIVAL, 'shock', 'arms_up', blink=False, phase=t, height=CH, flip=True)
        paste_rot(bg, c, (c.width / 2, c.height), (1010, FEET - 30), 90)
    if u > 0:
        s_ = lerp(pp, pp * 1.35, u) / BPPM
        im = bike_spr('rival')
        im = im.resize((int(im.width * s_), int(im.height * s_)), Image.BILINEAR)
        cx = lerp(fx, 740, u); cy = lerp(fy - 120 * pp / BPPM, 1560, u) - math.sin(math.pi * u) * 380
        paste_rot(bg, im, (240 * s_, 165 * s_), (cx, cy), -180 * u)
    fr = zoom(bg, 1.1, 640, 1200)
    rain(fr, t, n=170, seed=7)
    if ty < t < tf:
        bubble_text(fr, 'YANK!', 760, 600, 130, color=(255, 255, 255), rot=8, scale=pop_in(t, ty))
    if u >= 1:
        bubble_text(fr, 'CRASH!', 600, 620, 170, color=(255, 120, 40), rot=-8, scale=min(1, 0.4 + (t - tf - 0.6) * 5))
        if t - tf - 0.6 < 0.4: fr = shake(fr, 12, T)
    return fr

def sc_loop(t, d, T):
    bg = img(R + 'street.png').copy()
    put_bike(bg, 'rival', RACK_X[1])
    tg = word_t('loop', 'GRABS') - 0.1
    person(bg, RIVAL, 640, 'smug' if t < tg else 'happy', 'stand' if t < tg else 'point', t=t, flip=True, prop='drill' if t > tg else None, seed=3)
    k = pop_in(t, 0.3, 4)
    put_icon(bg, lock_icon(int(170 * k) + 4, False, False), 870, 1180, math.sin(t * 4) * 5)
    fr = zoom(bg, lerp(1.1, 1.25, ease(t / d)), 700, 1250)
    bubble_text(fr, 'NEW LOCK', 600, 560, 110, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.2))
    if t > tg:
        k2 = ease(min(1, (t - tg) / 0.3))
        drill_up(fr, (300, 820 + (1 - k2) * 900), 330, t, spin=t > tg + 0.4)
        bubble_text(fr, '+ A DRILL...', 600, 700, 100, color=(255, 214, 0), rot=-4, scale=pop_in(t, tg))
    return fr

SCENES = [('hook', sc_hook), ('mock', sc_mock), ('stakes', sc_stakes), ('rain', sc_rain), ('question', sc_question),
          ('open', sc_open), ('reason', sc_reason), ('rust', sc_rust), ('fall', sc_fall), ('loop', sc_loop)]

TAIL = 0.3

def scene_bounds():
    out = []
    for i, (nm, fn) in enumerate(SCENES):
        st = 0 if i == 0 else SEG[nm]['start'] - 0.06
        en = (SEG[SCENES[i + 1][0]]['start'] - 0.06) if i + 1 < len(SCENES) else SEG[nm]['start'] + SEG[nm]['dur'] + TAIL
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
            for f in (0.03, 0.5, 0.9):
                T = st + (en - st) * f
                frame_at(T).save(BASE + 'm_%s_%02d.jpg' % (nm, int(f * 100)), quality=70)
    else:
        for i in map(int, sys.argv[2:]):
            render_scene(i, BASE + 'out/s%02d.mp4' % i)
