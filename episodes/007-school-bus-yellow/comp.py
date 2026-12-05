import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep007')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep007/'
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
KEY = {'YELLOW', 'BANANA', 'BRIGHT', 'LOUD', 'GREY', 'LIMOUSINE', 'SLEEK', 'CONTEST', 'SUNRISE', 'COSTUME', 'LAST',
       'WHY', 'DARK', 'GLOOMY', 'SLEEPY', 'RED', 'GREEN', 'BOTH', 'SENSORS', 'EYES', 'EASIEST', 'SPOT', 'DIM', 'CORNER',
       'EYE', 'HIGHLIGHTER', 'FIRST', 'GLOOM', 'NOBODY', 'MELTS', 'GARBAGE', 'TRASH', 'WHOLE', 'LOAD'}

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

# =============== EPISODE 007 HELPERS ===============
D = math.radians

def rotpt(base, rotz_deg, local):
    c, s = math.cos(D(rotz_deg)), math.sin(D(rotz_deg))
    x, y, z = local
    return (base[0] + c * x - s * y, base[1] + s * x + c * y, z)

def tint(im, k=(0.62, 0.66, 0.85)):
    r, g, b, a = im.split()
    r = r.point(lambda v: int(v * k[0])); g = g.point(lambda v: int(v * k[1])); b = b.point(lambda v: int(v * k[2]))
    return Image.merge('RGBA', (r, g, b, a))

@lru_cache(None)
def dark_bg(name, bright=0.62, k=(0.8, 0.85, 1.0)):
    from PIL import ImageEnhance
    im = ImageEnhance.Brightness(img(R + name)).enhance(bright)
    return tint(im, k)

@lru_cache(maxsize=600)
def _side_sprite(name, ppm, tilt, flip, dusk):
    im = img(SP + 'side_%s.png' % name)
    if dusk:
        im = tint(im, dusk)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    pad = 300
    big = Image.new('RGBA', (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    big.alpha_composite(im, (pad, pad))
    ax, ay = 540 + pad, 336 + pad
    if tilt:
        big = big.rotate(tilt, resample=Image.BICUBIC, center=(ax, ay))
    s = ppm / 60.0
    big = big.resize((max(1, int(big.width * s)), max(1, int(big.height * s))), Image.BILINEAR)
    return big, ax * s, ay * s

def put_side(stage, name, gx, gy, ppm, tilt=0.0, flip=False, dusk=None):
    im, ax, ay = _side_sprite(name, round(ppm, 0), round(tilt, 1), flip, dusk)
    stage.alpha_composite(im, (int(gx - ax), int(gy - ay)))

@lru_cache(maxsize=200)
def top_sprite(name, heading, dusk=None, glow=False):
    """heading in degrees, 0 = facing +X (screen right), 90 = facing up."""
    im = img(SP + 'top_%s.png' % name)
    if dusk:
        im = tint(im, dusk)
    if glow:
        a = im.split()[3].filter(ImageFilter.GaussianBlur(14))
        halo = Image.new('RGBA', im.size, (255, 200, 30, 0)); halo.putalpha(a.point(lambda v: int(min(255, v * 1.1))))
        halo.alpha_composite(im); im = halo
    return im.rotate(heading, resample=Image.BICUBIC, expand=True)

TOP_C = (0.0, 4.0)
def T2S(x, y): return 540 + 36 * (x - TOP_C[0]), 960 - 36 * (y - TOP_C[1])

def put_top(stage, name, x, y, heading, dusk=None, glow=False, lights=True, L=6.0):
    sx, sy = T2S(x, y)
    if lights:
        light_cone(stage, sx, sy, heading, L)
    im = top_sprite(name, heading, dusk, glow)
    stage.alpha_composite(im, (int(sx - im.width / 2), int(sy - im.height / 2)))

def light_cone(stage, sx, sy, heading, L=6.0, length=150, spread=0.35):
    a = D(heading)
    fx, fy = math.cos(a), -math.sin(a)
    px_, py_ = -fy, fx
    x0, y0 = sx + fx * 36 * L / 2, sy + fy * 36 * L / 2
    ov = Image.new('RGBA', stage.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    pts = [(x0 + px_ * 30, y0 + py_ * 30), (x0 - px_ * 30, y0 - py_ * 30),
           (x0 + fx * length - px_ * length * spread, y0 + fy * length - py_ * length * spread),
           (x0 + fx * length + px_ * length * spread, y0 + fy * length + py_ * length * spread)]
    d.polygon(pts, fill=(255, 240, 190, 80))
    ov = ov.filter(ImageFilter.GaussianBlur(10))
    stage.alpha_composite(ov)

@lru_cache(maxsize=20)
def banana_img(w, face=False):
    h = int(w * 0.62); S2 = 3
    im = Image.new('RGBA', (w * S2, h * S2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    W2, H2 = w * S2, h * S2
    outer, inner = [], []
    for i in range(41):
        u = i / 40; a = math.pi * (0.1 + 0.8 * u)
        outer.append((W2 / 2 - math.cos(a) * W2 * 0.46, H2 * 0.05 + math.sin(a) * H2 * 0.85))
        inner.append((W2 / 2 - math.cos(a) * W2 * 0.4, H2 * 0.05 + math.sin(a) * H2 * 0.55 * (0.55 + 0.45 * math.sin(math.pi * u))))
    d.polygon(outer + inner[::-1], fill=(255, 215, 30), outline=(20, 20, 20), width=6 * S2)
    for p in (outer[0], outer[-1]):
        d.ellipse([p[0] - 9 * S2, p[1] - 9 * S2, p[0] + 9 * S2, p[1] + 9 * S2], fill=(110, 70, 30), outline=(20, 20, 20), width=3 * S2)
    if face:
        cx, cy = W2 / 2, H2 * 0.68
        d.ellipse([cx - W2 * 0.09, cy - H2 * 0.13, cx + W2 * 0.09, cy + H2 * 0.13], fill=(40, 30, 20), outline=(20, 20, 20), width=4 * S2)
    return im.resize((w, h), Image.LANCZOS)

def peel(d, x, y, r, rot=0):
    for k in range(3):
        a = rot + k * 2.1
        d.polygon([(x, y), (x + math.cos(a - 0.35) * r, y + math.sin(a - 0.35) * r), (x + math.cos(a) * r * 1.25, y + math.sin(a) * r * 1.25),
                   (x + math.cos(a + 0.35) * r, y + math.sin(a + 0.35) * r)], fill=(255, 215, 30), outline=(20, 20, 20))
    d.ellipse([x - r * 0.3, y - r * 0.3, x + r * 0.3, y + r * 0.3], fill=(240, 200, 30), outline=(20, 20, 20), width=3)

def zzz(stage, x, y, t, seed=0):
    for k in range(3):
        ph = (t * 0.7 + k / 3 + seed * 0.13) % 1
        bubble_text(stage, 'z', x + 30 * ph + k * 6, y - 120 * ph, int(34 + 30 * ph), color=(200, 220, 255), rot=10, scale=1 - ph * 0.3)

def dashed(d, p0, p1, col, w=8, dash=30):
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1]); n = int(L / dash)
    for i in range(0, n, 2):
        a, b = i / n, min(1, (i + 1) / n)
        d.line([(lerp(p0[0], p1[0], a), lerp(p0[1], p1[1], a)), (lerp(p0[0], p1[0], b), lerp(p0[1], p1[1], b))], fill=col, width=w)

def eye_icon(stage, cx, cy, w, look=(0, 0)):
    h = w * 0.55
    ov = Image.new('RGBA', (int(w + 40), int(h + 40)), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    ox, oy = 20, 20
    top = [(ox + w * u, oy + h / 2 - math.sin(math.pi * u) * h / 2) for u in [i / 30 for i in range(31)]]
    bot = [(ox + w * u, oy + h / 2 + math.sin(math.pi * u) * h / 2) for u in [i / 30 for i in range(31)]][::-1]
    d.polygon(top + bot, fill=(255, 255, 255), outline=(15, 15, 15), width=8)
    ix, iy = ox + w / 2 + look[0] * w * 0.2, oy + h / 2 + look[1] * h * 0.15
    r = h * 0.38
    d.ellipse([ix - r, iy - r, ix + r, iy + r], fill=(70, 130, 200), outline=(15, 15, 15), width=6)
    d.ellipse([ix - r * 0.45, iy - r * 0.45, ix + r * 0.45, iy + r * 0.45], fill=(10, 10, 12))
    d.ellipse([ix - r * 0.35, iy - r * 0.55, ix - r * 0.05, iy - r * 0.25], fill=(255, 255, 255))
    stage.alpha_composite(ov, (int(cx - ov.width / 2), int(cy - ov.height / 2)))

# =============== SCENES ===============
DEPOT_CAM = ((0.0, -13.5, 1.7), (0.0, 2.0, 2.9), 26)
PAINT_CAM = ((-13.0, -3.0, 1.6), (-3.6, 3.5, 2.0), 24)
HERO_BUS = ((-3.6, 4.5), -104)

def sc_paint(t, d, T):
    bg = img(R + 'depot_paint.png').copy()
    edge = rotpt(*HERO_BUS, (0.6, -1.25, 0))
    gp = rotpt(*HERO_BUS, (0.1, -2.6, 0))
    fx, fy, fp = proj(*PAINT_CAM, gp)
    ex, ey, _ = proj(*PAINT_CAM, rotpt(*HERO_BUS, (0.6, -1.25, 1.7)))
    hero = chars.draw('driver', 'happy', 'paint', blink=blink(t), phase=t, height=int(fp * 3.2), prop='ybrush', flip=False)
    put(bg, hero, fx, fy)
    dd = ImageDraw.Draw(bg)
    rnd = random.Random(2)
    for i in range(16):
        ph = (t * 1.6 + i / 16) % 1.0
        x = ex + rnd.uniform(-60, 60) + ph * rnd.uniform(-90, 90); y = ey + rnd.uniform(-160, 120) + ph * ph * 260
        r = rnd.uniform(7, 14) * (1 - ph * 0.5)
        dd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 200, 0), outline=(30, 25, 10), width=2)
    z = lerp(1.6, 1.3, ease(t / d))
    cx, cy = (fx + ex) / 2 + 60, fy - fp * 1.3
    if int(t * 3) % 2 == 0 and t < d * 0.5:
        bubble_text(bg, 'SLOP! SLOP!', cx, cy - fp * 2.6, 70, color=(255, 255, 255), rot=8)
    if t > d * 0.5:
        bubble_text(bg, 'BANANA YELLOW', cx, cy - fp * 2.6, 70, color=(255, 214, 0), rot=-5, scale=pop_in(t, d * 0.5, 5))
    return zoom(bg, z, cx, cy)

YARD_X = {'hero': 200, 'boss': 540, 'rival': 880}
KIND = {'hero': 'driver', 'boss': 'boss', 'rival': 'rival'}
def yard_people(stage, t, who_talk=None, exprs=None, poses=None, props=None, flips=None, xs=None):
    exprs = exprs or {}; poses = poses or {}; props = props or {}; flips = flips or {}; xs = xs or {}
    for k, x in YARD_X.items():
        c = chars.draw(KIND[k], exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=600, flip=flips.get(k, k == 'rival'), prop=props.get(k))
        put(stage, c, xs.get(k, x), 1870)

def sc_boss(t, d, T):
    bg = img(R + 'depot.png').copy()
    yard_people(bg, t, 'boss' if t > 0.4 else None, {'boss': 'squint' if t < d * 0.3 else 'angry', 'hero': 'happy', 'rival': 'smug'},
                {'boss': 'point', 'hero': 'stand'}, flips={'boss': True})
    if t > d * 0.35:
        k = pop_in(t, d * 0.35)
        bubble_text(bg, 'A GIANT ROLLING', 470, 780, 70, color=(255, 255, 255), rot=-5, scale=k)
        bubble_text(bg, 'BANANA?!', 470, 880, 120, color=(255, 214, 0), rot=-5, scale=k)
        b = banana_img(200)
        if k > 0.3:
            bg.alpha_composite(b, (int(330 - 100 + math.sin(t * 6) * 8), int(560)))
    z = lerp(1.2, 1.32, ease(t / d))
    return zoom(bg, z, 420, 1150)

def sc_rival(t, d, T):
    bg = img(R + 'depot.png').copy()
    laughing = t < d * 0.3
    yard_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'laugh' if laughing else 'smug'},
                {'rival': 'laugh' if laughing else 'point', 'boss': 'stand'}, flips={'rival': False})
    if laughing:
        bubble_text(bg, 'HA HA!', 860 + math.sin(t * 20) * 6, 1150, 90, rot=8)
    else:
        k = pop_in(t, d * 0.3)
        bubble_text(bg, 'SLEEK GREY', 700, 760, 80, color=(200, 205, 215), rot=4, scale=k)
        bubble_text(bg, '= LIMOUSINE', 700, 860, 75, color=(255, 214, 0), rot=4, scale=k)
    z = lerp(1.3, 1.18, ease(t / d))
    return zoom(bg, z, 680, 1150)

def sc_stakes(t, d, T):
    bg = img(R + 'depot.png').copy()
    t2 = word_t('stakes', 'TOMORROW') - 0.1
    t3 = word_t('stakes', 'WHOEVER') - 0.1
    suit = t >= t3
    yard_people(bg, t, 'boss', {'boss': 'neutral' if not suit else 'smug', 'hero': 'happy' if not suit else 'worried', 'rival': 'smug' if t < t3 + 1.5 else 'worried'},
                {'boss': 'wave' if t < t2 else ('stand' if suit else 'point'), 'hero': 'stand', 'rival': 'hips'},
                {'boss': 'stopwatch' if t < t2 else None}, flips={'boss': True})
    if 0.3 < t < t2:
        bubble_text(bg, 'CONTEST!', 540, 760, 150, color=(255, 80, 60), rot=-6, scale=pop_in(t, 0.3))
    if t2 <= t < t3:
        k = pop_in(t, t2)
        u = (t - t2) / (t3 - t2)
        # little sunrise
        sy = lerp(980, 870, ease(u))
        dd = ImageDraw.Draw(bg)
        dd.ellipse([540 - 70, sy - 70, 540 + 70, sy + 70], fill=(255, 170, 40), outline=(20, 20, 20), width=6)
        bubble_text(bg, 'BEFORE', 540, 640, 85, color=(255, 255, 255), rot=4, scale=k)
        bubble_text(bg, 'SUNRISE', 540, 740, 95, color=(255, 214, 0), rot=4, scale=k)
        put_side(bg, 'bus_grey', lerp(-300, 1500, u), 1060, 22)
        put_side(bg, 'bus_yellow', lerp(-560, 1240, u), 1100, 24)
    if suit:
        k = pop_in(t, t3, 5)
        b = banana_img(420, face=True)
        bg.alpha_composite(b, (int(540 - 210), int(1000 - 120 + (1 - ease(min(1, (t - t3) * 3))) * 200)))
        bubble_text(bg, 'LOSER WEARS', 540, 700, 85, color=(255, 255, 255), rot=-4, scale=k)
        bubble_text(bg, 'THE BANANA!', 540, 810, 100, color=(255, 214, 0), rot=-4, scale=pop_in(t, t3 + 0.5, 5))
    z = lerp(1.0, 1.08, ease(t / d))
    return zoom(bg, z, 540, 1250)

def sc_mock(t, d, T):
    bg = img(R + 'depot.png').copy()
    yard_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'laugh'},
                {'rival': 'laugh', 'boss': 'stand'}, flips={'rival': True})
    bubble_text(bg, 'DRIVE SAFE,', 600, 860, 75, color=(255, 255, 255), rot=5, scale=pop_in(t, 0.3))
    if t > d * 0.35:
        bubble_text(bg, 'MISTER BANANA!', 600 + math.sin(t * 18) * 5, 970, 80, color=(255, 214, 0), rot=-6, scale=pop_in(t, d * 0.35))
    z = lerp(1.15, 1.35, ease(t / d))
    return zoom(bg, z, 600, 1250)

def sc_question(t, d, T):
    bg = img(R + 'depot.png').copy()
    hx, hy, _ = proj(*DEPOT_CAM, rotpt(*HERO_BUS, (5.0, 0, 1.6)))
    k = min(1, t * 4)
    cx = hx + 300
    bubble_text(bg, '?', cx + math.sin(t * 5) * 6, hy - 300, 200, color=(255, 214, 0), rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * k)
    if t > 0.6:
        bubble_text(bg, 'WHY YELLOW?', cx, hy - 120, 70, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.6))
    z = lerp(1.75, 1.6, ease(t / d))
    return zoom(bg, z, cx, hy - 20)

DUSK = (0.62, 0.66, 0.85)
CARS_WAIT = (('car_red', -8.5, 6.0, 0), ('car_blue', 8.5, 10.0, 180), ('car_white', -14.5, 6.0, 0), ('car_green', 14.5, 10.0, 180))
def cross_cars(bg, t, sleepy=False, cars=CARS_WAIT, dusk=DUSK):
    for nm, x, y, h in cars:
        put_top(bg, nm, x, y, h, dusk=dusk, L=4.2)
        if sleepy:
            sx, sy = T2S(x, y)
            zzz(bg, sx + 20, sy - 50, t, seed=int(x))

def sc_dawn(t, d, T):
    bg = dark_bg('cross_top.png').copy()
    u = ease(t / d)
    put_top(bg, 'bus_grey', -2.0, lerp(-11, -4, u), 90, dusk=(0.5, 0.53, 0.65))
    put_top(bg, 'bus_yellow', 2.0, lerp(-12, -5, u), 90, dusk=DUSK)
    cross_cars(bg, t, sleepy=True)
    bubble_text(bg, 'DARK &', 540, 480, 75, color=(160, 180, 255), rot=-5, scale=pop_in(t, 0.2))
    bubble_text(bg, 'GLOOMY', 540, 560, 80, color=(255, 255, 255), rot=-5, scale=pop_in(t, 0.5))
    return zoom(bg, lerp(1.45, 1.55, u), 540, 960)

@lru_cache(None)
def eyes_bg():
    from PIL import ImageEnhance
    im = dark_bg('street.png', 0.45).filter(ImageFilter.GaussianBlur(14))
    return im

def hump(cx, sig, x):
    return math.exp(-((x - cx) / sig) ** 2)

def sc_eyes(t, d, T):
    bg = eyes_bg().copy()
    tb = word_t('eyes', 'SO') - 0.1
    eye_icon(bg, 540, 300, 360, look=(math.sin(t * 1.5) * 0.5, 0))
    dd = ImageDraw.Draw(bg)
    # spectrum bar green -> yellow -> red
    x0, x1, by = 120, 960, 1180
    for i in range(x1 - x0):
        u = i / (x1 - x0)
        if u < 0.5:
            c = (int(lerp(40, 255, u * 2)), int(lerp(200, 215, u * 2)), int(lerp(60, 0, u * 2)))
        else:
            c = (int(lerp(255, 225, (u - 0.5) * 2)), int(lerp(215, 30, (u - 0.5) * 2)), int(lerp(0, 20, (u - 0.5) * 2)))
        dd.line([(x0 + i, by), (x0 + i, by + 70)], fill=c)
    dd.rectangle([x0, by, x1, by + 70], outline=(15, 15, 15), width=7)
    k = ease(min(1, t / 1.0))
    base = by - 20; amp = 440
    glow = t > tb
    for cx, col, lab in ((0.36, (60, 220, 90), 'GREEN'), (0.64, (240, 60, 50), 'RED')):
        pts = []
        n = int(80 * k)
        for i in range(n + 1):
            u = i / 80
            pts.append((x0 + u * (x1 - x0), base - amp * hump(cx, 0.17, u)))
        if len(pts) > 1:
            dd.line(pts, fill=(15, 15, 15), width=16)
            dd.line(pts, fill=col if not glow or int(t * 6) % 2 == 0 else (255, 255, 255), width=9)
        if k >= 1:
            lx = x0 + cx * (x1 - x0) + (-90 if lab == 'GREEN' else 90)
            bubble_text(bg, lab, lx, base - amp - 50, 60, color=col, scale=pop_in(t, 1.0))
            bubble_text(bg, 'SENSOR', lx, base - amp + 15, 42, color=(255, 255, 255), scale=pop_in(t, 1.0))
    # yellow marker slides to the middle
    mx = x0 + lerp(0.02, 0.5, ease((t - 0.6) / 1.6)) * (x1 - x0)
    if t > 0.6:
        dd.line([(mx, by + 75), (mx, base - amp * 0.75)], fill=(15, 15, 15), width=14)
        dd.line([(mx, by + 75), (mx, base - amp * 0.75)], fill=(255, 214, 0), width=7)
        dd.polygon([(mx, by + 80), (mx - 26, by + 125), (mx + 26, by + 125)], fill=(255, 214, 0), outline=(15, 15, 15), width=4)
        bubble_text(bg, 'YELLOW', mx, by + 170, 60, color=(255, 214, 0), scale=pop_in(t, 0.6))
    if glow:
        u = (mx - x0) / (x1 - x0)
        for cx in (0.36, 0.64):
            yy = base - amp * hump(cx, 0.17, u)
            r = 26 + 6 * math.sin(t * 12)
            dd.ellipse([mx - r, yy - r, mx + r, yy + r], fill=(255, 240, 120), outline=(15, 15, 15), width=5)
        bubble_text(bg, 'HITS BOTH!', 540, 560, 110, color=(255, 214, 0), rot=-4, scale=pop_in(t, tb + 0.3))
    return bg

STREET_CAM = ((0.6, -5.0, 1.45), (0.6, 30.0, 3.4), 24)
STREET_Y = 12.0
def street_pt(x, y=STREET_Y, z=0.0): return proj(*STREET_CAM, (x, y, z))

@lru_cache(None)
def vignette():
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).ellipse([300, 250, 780, 1050], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(140))
    ov = Image.new('RGBA', (W, H), (5, 8, 20, 200))
    ov.putalpha(m.point(lambda v: int(200 * (1 - v / 255))))
    return ov

def highlighter_panel(stage, t, cx, cy, k):
    w, h = 700, 470
    pnl = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(pnl)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=36, fill=(150, 152, 158, 250), outline=(20, 20, 20), width=8)
    for i in range(6):
        y = 70 + i * 62
        L = [520, 560, 480, 540, 500, 420][i]
        d.rounded_rectangle([60, y, 60 + L, y + 18], radius=8, fill=(95, 97, 104))
    hl = ease(min(1, max(0, (t - 0.2) / 0.7)))
    y = 70 + 3 * 62
    if hl > 0:
        d.rectangle([50, y - 18, 50 + 560 * hl, y + 36], fill=(255, 235, 0, 255))
        d.rounded_rectangle([60, y, 60 + 540 * min(1, hl * 1.1), y + 18], radius=8, fill=(95, 97, 104))
        px = 50 + 560 * hl
        d.polygon([(px - 10, y + 40), (px + 30, y - 30), (px + 110, y - 140), (px + 70, y - 170), (px - 10, y - 60), (px - 30, y + 10)], fill=(255, 225, 0), outline=(20, 20, 20), width=6)
    if k < 1:
        pnl = pnl.resize((max(1, int(w * k)), max(1, int(h * k))))
    stage.alpha_composite(pnl, (int(cx - pnl.width / 2), int(cy - pnl.height / 2)))

def sc_spot(t, d, T):
    bg = dark_bg('street.png', 0.9, (0.95, 0.95, 1.0)).copy()
    tl = word_t('spot', 'LIKE') - 0.15
    u = t / d
    bx = lerp(-12.0, 9.0, u)
    gx, gy, ppm = street_pt(bx)
    put_side(bg, 'bus_yellow', gx, gy, ppm, dusk=(0.85, 0.85, 0.9))
    bg.alpha_composite(vignette())
    if t < tl:
        eye_icon(bg, 540, 1180, 240, look=(-0.9 if bx < -3 else 0, 0))
        dd = ImageDraw.Draw(bg)
        dashed(dd, (540, 1100), (540, 600), (255, 255, 255), 7)
        if t > 0.8:
            tx, ty, _ = street_pt(bx, STREET_Y, 1.6)
            dashed(dd, (470, 1110), (tx, ty), (255, 214, 0), 9)
            bubble_text(bg, 'CORNER OF', 330, 380, 70, color=(255, 255, 255), rot=-5, scale=pop_in(t, 0.8))
            bubble_text(bg, 'YOUR EYE', 330, 470, 85, color=(255, 214, 0), rot=-5, scale=pop_in(t, 0.8))
        if t > 2.2:
            bubble_text(bg, 'SPOTTED!', 720, 1020, 90, color=(120, 255, 120), rot=6, scale=pop_in(t, 2.2))
    else:
        highlighter_panel(bg, t - tl, 540, 640, ease((t - tl) / 0.25))
        bubble_text(bg, 'HIGHLIGHTER!', 540, 950, 80, color=(255, 235, 0), rot=-4, scale=pop_in(t, tl + 0.3))
    return zoom(bg, 1.06, 540, 960)

def sc_clear(t, d, T):
    bg = dark_bg('cross_top.png').copy()
    u = t / d
    by = lerp(-7, 19, ease(min(1, u * 1.15)))
    cross_cars(bg, t)
    put_top(bg, 'bus_grey', -2.0, -13 + 2 * u, 90, dusk=(0.5, 0.53, 0.65))
    put_top(bg, 'bus_yellow', 2.0, by, 90, dusk=(0.95, 0.95, 0.95), glow=True)
    for nm, x, y, h in CARS_WAIT[:2]:
        sx, sy = T2S(x, y)
        bubble_text(bg, '!', sx, sy - 90, 90, color=(255, 214, 0), scale=pop_in(t, 0.3 + 0.2 * (x > 0)))
    if 0.8 < t < d * 0.7:
        bubble_text(bg, 'I SEE YOU!', 360, 1060, 55, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.8))
    if u > 0.7:
        bubble_text(bg, 'FIRST!', 540, 420, 110, color=(255, 214, 0), rot=-6, scale=pop_in(u, 0.7, 6))
    sx, sy = T2S(2.0, by)
    speed_lines(bg, t, (sx - 150, sy + 120, sx + 150, sy + 420), n=6, col=(255, 255, 255, 90), seed=3)
    return zoom(bg, 1.45, 540, 900)

LOST_CARS = (('car_red', -8.5, 6.0, 0), ('car_white', 8.5, 10.0, 180))
def sc_lost(t, d, T):
    bg = dark_bg('cross_top.png', 0.5, (0.75, 0.8, 1.0)).copy()
    # grey bus creeps up, has to stop twice
    stops = (0.3, 0.62)
    u = t / d
    if u < 0.3:
        yb = -17 + 9.5 * (u / 0.3)
    elif u < 0.62:
        yb = -7.5 + 2.5 * ease((u - 0.3) / 0.25)
    else:
        yb = -5.0 + 1.5 * ease((u - 0.62) / 0.3)
    put_top(bg, 'bus_grey', 2.0, yb, 90, dusk=(0.45, 0.48, 0.58), lights=False)
    # cars pull out in front
    c1x = lerp(-10.0, 22.0, ease((u - 0.2) / 0.5))
    c2x = lerp(10.0, -22.0, ease((u - 0.55) / 0.4))
    put_top(bg, 'car_red', c1x, 6.0, 0, dusk=DUSK, L=4.2)
    put_top(bg, 'car_white', c2x, 10.0, 180, dusk=DUSK, L=4.2)
    put_top(bg, 'car_blue', -14.5, 6.0, 0, dusk=DUSK, L=4.2)
    # fog
    fog = Image.new('RGBA', (W, H), (70, 78, 95, 95))
    bg.alpha_composite(fog)
    sx, sy = T2S(2.0, yb)
    for k, ts in enumerate(stops):
        if ts * d < t < ts * d + 1.2:
            bubble_text(bg, 'SCREECH!', sx + 40, sy + 260, 75, color=(255, 120, 60), rot=6 - 10 * k, scale=pop_in(t, ts * d))
    for nm, x in (('c1', c1x), ('c2', c2x)):
        cx, cy = T2S(x, 6.0 if nm == 'c1' else 10.0)
        if 0 < cx < W and 0.2 < u:
            bubble_text(bg, '?', cx, cy - 80, 80, color=(255, 255, 255), scale=1)
    gx0, gy0 = T2S(2.0 - 1.4, yb + 6.0); gx1, gy1 = T2S(2.0 + 1.4, yb - 6.0)
    ov = Image.new('RGBA', bg.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    for a, b in (((gx0, gy0), (gx1, gy0)), ((gx1, gy0), (gx1, gy1)), ((gx1, gy1), (gx0, gy1)), ((gx0, gy1), (gx0, gy0))):
        dashed(od, a, b, (220, 225, 240, 120), 5, 22)
    bg.alpha_composite(ov)
    bubble_text(bg, 'INVISIBLE!', 540, 480, 85, color=(170, 180, 200), rot=-5, scale=pop_in(t, 0.4))
    return zoom(bg, 1.45, 540, 960)

SPLAT_W = 'DUMPS'
def trash_items():
    rnd = random.Random(5)
    out = []
    for i in range(46):
        kind = rnd.choice(['bag', 'bag', 'can', 'peel', 'box'])
        out.append((kind, rnd.uniform(-1, 1), rnd.uniform(0.75, 1.15), rnd.uniform(0, 0.5), rnd.uniform(0, 6)))
    return out
TRASH = trash_items()

def draw_item(d, kind, x, y, s, rot):
    if kind == 'bag':
        d.ellipse([x - 34 * s, y - 28 * s, x + 34 * s, y + 28 * s], fill=(35, 40, 35), outline=(10, 10, 10), width=4)
        d.polygon([(x - 8 * s, y - 26 * s), (x + 8 * s, y - 26 * s), (x, y - 44 * s)], fill=(35, 40, 35), outline=(10, 10, 10))
    elif kind == 'can':
        d.rectangle([x - 12 * s, y - 20 * s, x + 12 * s, y + 20 * s], fill=(180, 40, 40), outline=(10, 10, 10), width=4)
    elif kind == 'box':
        d.polygon([(x + math.cos(rot + a) * 28 * s, y + math.sin(rot + a) * 28 * s) for a in (0.8, 2.35, 3.9, 5.5)], fill=(170, 130, 80), outline=(10, 10, 10))
    else:
        peel(d, x, y, 26 * s, rot)

def sc_splash(t, d, T):
    bg = dark_bg('street.png', 0.95, (0.95, 0.95, 1.0)).copy()
    tg = word_t('splash', 'GARBAGE') - 0.2
    td = word_t('splash', 'DUMPS') - 0.1
    tb = word_t('splash', 'BOSS') - 0.3
    # grey bus parked, front to the right
    gx, gy, ppm = street_pt(4.5)
    put_side(bg, 'bus_grey', gx, gy, ppm, dusk=(0.5, 0.53, 0.65))
    # rival in the street in front of the bus
    RX, RY = -2.2, 10.3
    rx, ry, rp = street_pt(RX, RY)
    rh = int(rp * 1.8 * 1.6)
    # truck backing in from the left (flipped: rear faces +X); rear at x = tx + 5.25
    tx = lerp(-25.0, RX - 5.25 - 0.6, ease((t - tg) / max(0.1, td - tg)))
    tilt = 0.0
    if t > td:
        tilt = -6 * ease((t - td) / 0.3)
    hx, hy, hp = street_pt(tx, STREET_Y + 1.2)
    put_side(bg, 'gtruck', hx, hy, hp, tilt=tilt, flip=True, dusk=(0.75, 0.78, 0.9))
    # beacon flash
    if t > tg and int(t * 4) % 2 == 0:
        bx_, by_, _ = street_pt(tx - 3.0, STREET_Y + 1.2, 3.3)
        ov = Image.new('RGBA', bg.size, (0, 0, 0, 0)); ImageDraw.Draw(ov).ellipse([bx_ - 60, by_ - 60, bx_ + 60, by_ + 60], fill=(255, 150, 20, 150))
        bg.alpha_composite(ov.filter(ImageFilter.GaussianBlur(20)))
    dd = ImageDraw.Draw(bg)
    rear = street_pt(tx + 5.25, STREET_Y + 1.2, 2.8)
    buried = t > td + 0.9
    if not buried:
        if t < tg:
            pose, ex = 'point', 'angry'
        elif t < td:
            pose, ex = 'stand', 'angry'
        else:
            pose, ex = 'arms_up', 'shock'
        c = chars.draw('rival', ex, pose, mouth_open=talking(t) if t < tg else 0, blink=blink(t, 2), phase=t, height=rh, flip=False)
        put(bg, c, rx, ry + (-abs(math.sin(t * 9)) * 25 if t < 0.6 else 0))
        if t < tg:
            bubble_text(bg, 'HEY!', rx + 40, ry - rh - 60, 90, color=(255, 255, 255), rot=6, scale=pop_in(t, 0.1))
        elif t < td:
            bubble_text(bg, 'BEEP BEEP', max(rear[0], 400), rear[1] - 160, 55, color=(255, 214, 0), rot=-4 + math.sin(t * 20) * 2, scale=pop_in(t, tg))
    if t > td:
        dt = t - td
        # pile grows
        pk = ease(dt / 0.9)
        pw, ph_ = rh * 0.75 * pk, rh * 0.75 * pk
        if pk > 0:
            dd.ellipse([rx - pw, ry - ph_, rx + pw, ry + ph_ * 0.35], fill=(45, 50, 45), outline=(10, 10, 10), width=6)
            rnd = random.Random(8)
            for i in range(int(26 * pk)):
                a = rnd.uniform(math.pi, 2 * math.pi); r = rnd.uniform(0.2, 0.9)
                draw_item(dd, rnd.choice(['bag', 'can', 'box', 'peel']), rx + math.cos(a) * pw * r, ry + math.sin(a) * ph_ * r * 0.9, rh / 330, rnd.uniform(0, 6))
        if buried:
            hd = chars.head('rival', 'shock' if dt < 2.0 else 'worried', 0, blink(t), height=int(rh * 0.45), flip=False).copy()
            yoff = 60 * (1 - ease((dt - 0.9) / 0.3))
            bg.alpha_composite(hd, (int(rx - hd.width / 2), int(ry - ph_ - hd.height * 0.55 + yoff)))
            peel(dd, rx + 10, ry - ph_ - hd.height * 0.5 + yoff, rh * 0.11, 4.0)
        for kind, sx_, sp, t0, rot in TRASH:
            dt2 = dt - t0 * 0.6
            if 0 <= dt2 < 0.9:
                p = dt2 / 0.9
                x = lerp(rear[0], rx + sx_ * rh * 0.45, p)
                y = lerp(rear[1], ry - rh * 0.4, p) - math.sin(math.pi * p) * 220 * sp
                draw_item(dd, kind, x, y, rh / 300, rot + dt2 * 8)
        if dt < 1.4:
            bubble_text(bg, 'CRASH!', 560, 560, 120, color=(200, 230, 120), rot=-6, scale=min(1, 0.4 + dt * 5))
    if t >= tb:
        v = ease((t - tb) / 0.6)
        bp = street_pt(1.2, 9.3)
        c = chars.draw('boss', 'smug', 'point', blink=blink(t, 5), phase=t, height=int(bp[2] * 1.8 * 1.6), flip=True)
        bxp = lerp(W + 150, bp[0], v)
        put(bg, c, bxp, bp[1])
        b = banana_img(int(bp[2] * 2.2), face=True)
        bg.alpha_composite(b, (int(bxp - b.width / 2 - 20), int(bp[1] - bp[2] * 1.8 * 1.6 * 0.55 - b.height / 2)))
        if t > tb + 0.6:
            bubble_text(bg, 'SUIT UP!', bxp - 60, bp[1] - bp[2] * 1.8 * 1.6 - 120, 80, color=(255, 214, 0), rot=-4, scale=pop_in(t, tb + 0.6))
    z = 1.6
    fr = zoom(bg, z, 470, 880)
    if td < t < td + 0.5:
        fr = shake(fr, 14 * (1 - (t - td) / 0.5), T)
    return fr

SCENES = [('paint', sc_paint), ('boss', sc_boss), ('rival', sc_rival), ('stakes', sc_stakes), ('mock', sc_mock),
          ('question', sc_question), ('dawn', sc_dawn), ('eyes', sc_eyes), ('spot', sc_spot), ('clear', sc_clear),
          ('lost', sc_lost), ('splash', sc_splash)]

def scene_bounds():
    out = []
    for i, (nm, fn) in enumerate(SCENES):
        st = 0 if i == 0 else SEG[nm]['start'] - 0.06
        en = (SEG[SCENES[i + 1][0]]['start'] - 0.06) if i + 1 < len(SCENES) else SEG[nm]['start'] + SEG[nm]['dur'] + 2.4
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
