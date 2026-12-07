import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep009')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep009/'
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


KEY = {'GROOVES', 'UGLY', 'BRAND', 'NEW', 'WRECKED', 'PERFECT', 'CHEESE', 'SMOOTH', 'GLASS', 'PROFESSIONAL', 'BET', 'TIRED',
       'TOOTHBRUSH', 'GRATER', 'WHY', 'BUMPS', 'MIDNIGHT', 'SLEEPY', 'CLOSE', 'RUMBLE', 'ROAR', 'SHAKES', 'NOISE', 'POINT',
       'WAKES', 'ALARM', 'CLOCK', 'PAVEMENT', 'SOUND', 'WARNING', 'MUDDY', 'DITCH', 'SPLAT', 'MUD', 'TOE', 'SCRUB', 'HIGHWAY'}

# =============== EPISODE 009 HELPERS ===============
D = math.radians
SIDE_CAM = ((0.0, -10.5, 3.2), (0.0, 3.0, 0.9), 26)

def sp(x, y, z=0.0):
    return proj(*SIDE_CAM, (x, y, z))

@lru_cache(None)
def night_img(name, k=0.5):
    a = np.asarray(img(R + name).convert('RGB')).astype(np.float32)
    a = a * np.array([0.45, 0.55, 0.85]) * (k / 0.5) + np.array([4, 8, 28])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGBA')

@lru_cache(None)
def blur_img(name, r=16, night=True):
    base = night_img(name, 0.4) if night else img(R + name)
    return base.filter(ImageFilter.GaussianBlur(r))

@lru_cache(maxsize=300)
def top_sprite(name, heading):
    im = img(SP + 'top_%s.png' % name)
    return im.rotate(heading, resample=Image.BICUBIC, expand=True)

def T2S(x, y): return 540 + 36 * x, 960 - 36 * y

def put_top(stage, name, x, y, heading):
    sx, sy = T2S(x, y)
    im = top_sprite(name, int(round(heading)))
    stage.alpha_composite(im, (int(sx - im.width / 2), int(sy - im.height / 2)))

def headlights(stage, x, y, heading, L=9.0, spread=0.35):
    a = math.radians(heading)
    ux, uy = math.cos(a), math.sin(a)
    px, py = -uy, ux
    f = (x + ux * 4.5, y + uy * 4.5)
    pts = [T2S(f[0] + px * 0.9, f[1] + py * 0.9), T2S(f[0] - px * 0.9, f[1] - py * 0.9),
           T2S(f[0] + ux * L - px * L * spread, f[1] + uy * L - py * L * spread),
           T2S(f[0] + ux * L + px * L * spread, f[1] + uy * L + py * L * spread)]
    ov = Image.new('RGBA', stage.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).polygon(pts, fill=(255, 240, 170, 95))
    stage.alpha_composite(ov.filter(ImageFilter.GaussianBlur(14)))

@lru_cache(maxsize=400)
def _side_car(ppm, tilt, flip=False):
    im = img(SP + 'side_car_blue.png')
    if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    s = ppm / 60.0
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
    if tilt:
        im = im.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return im

def put_side_car(stage, sx, sy, ppm, tilt=0):
    """sx, sy = screen point of the car's ground centre."""
    im = _side_car(int(round(ppm * 0.72)), int(round(tilt)))
    stage.alpha_composite(im, (int(sx - im.width / 2), int(sy - im.height * 0.88)))

def zzz(stage, x, y, t, s=1.0):
    for i in range(3):
        ph = (t * 0.8 + i / 3) % 1
        bubble_text(stage, 'Z', x + ph * 90 * s + i * 10, y - ph * 160 * s, int((50 + 40 * ph) * s), color=(200, 220, 255), rot=10)

def inset(stage, kind, expr, mouth, blk, x=40, y=170, h=300, label=None):
    x, y = int(x), int(y)
    d = ImageDraw.Draw(stage)
    d.rounded_rectangle([x, y, x + h + 20, y + h + 20], radius=30, fill=(30, 40, 70), outline=(255, 255, 255), width=8)
    hd = chars.head(kind, expr, mouth, blk, height=h)
    stage.alpha_composite(hd, (x + 10, y + 10 + 4))
    d.rounded_rectangle([x, y, x + h + 20, y + h + 20], radius=30, outline=(255, 255, 255), width=8)

def grater(stage, cx, cy, s, rot=0):
    S2 = 3; w = int(s); h = int(s * 1.35)
    im = Image.new('RGBA', (w * S2, h * S2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    W2, H2 = w * S2, h * S2; o = 5 * S2
    d.arc([W2 * 0.3, 0, W2 * 0.7, H2 * 0.28], 180, 360, fill=(20, 20, 20), width=o * 3)
    d.arc([W2 * 0.3, 0, W2 * 0.7, H2 * 0.28], 180, 360, fill=(60, 60, 65), width=o * 2)
    d.polygon([(W2 * 0.22, H2 * 0.14), (W2 * 0.78, H2 * 0.14), (W2 * 0.95, H2 * 0.98), (W2 * 0.05, H2 * 0.98)], fill=(195, 200, 210), outline=(20, 20, 20), width=o)
    for r in range(6):
        for c in range(4):
            yy = H2 * (0.25 + r * 0.12); xx = W2 * (0.5 + (c - 1.5) * (0.13 + r * 0.012))
            d.ellipse([xx - W2 * 0.035, yy - H2 * 0.02, xx + W2 * 0.035, yy + H2 * 0.03], fill=(60, 60, 70))
    im = im.resize((w, h), Image.LANCZOS)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    stage.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def cheese(stage, cx, cy, s, rot=0):
    S2 = 3; w = int(s); h = int(s * 0.7)
    im = Image.new('RGBA', (w * S2, h * S2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    W2, H2 = w * S2, h * S2; o = 5 * S2
    d.polygon([(W2 * 0.04, H2 * 0.95), (W2 * 0.96, H2 * 0.95), (W2 * 0.96, H2 * 0.3), (W2 * 0.04, H2 * 0.78)], fill=(255, 205, 40), outline=(20, 20, 20), width=o)
    for px, py, r in ((0.3, 0.8, 0.07), (0.6, 0.62, 0.09), (0.82, 0.8, 0.06), (0.8, 0.5, 0.05)):
        d.ellipse([W2 * px - W2 * r, H2 * py - W2 * r * 0.8, W2 * px + W2 * r, H2 * py + W2 * r * 0.8], fill=(225, 160, 20))
    im = im.resize((w, h), Image.LANCZOS)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    stage.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def toothbrush_icon(stage, cx, cy, s, rot=0):
    S2 = 3; w = int(s); h = int(s * 0.32)
    im = Image.new('RGBA', (w * S2, h * S2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    W2, H2 = w * S2, h * S2; o = 5 * S2
    d.rounded_rectangle([W2 * 0.02, H2 * 0.55, W2 * 0.98, H2 * 0.85], radius=H2 * 0.15, fill=(60, 200, 230), outline=(20, 20, 20), width=o)
    for k in range(9):
        x = W2 * (0.68 + k * 0.032)
        d.rectangle([x, H2 * 0.08, x + W2 * 0.022, H2 * 0.56], fill=(255, 255, 255), outline=(20, 20, 20), width=o // 2)
    im = im.resize((w, h), Image.LANCZOS)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    stage.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def moon(stage, cx, cy, r):
    d = ImageDraw.Draw(stage)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 240, 170), outline=(20, 20, 20), width=6)
    d.ellipse([cx - r * 0.35, cy - r * 1.05, cx + r * 1.4, cy + r * 0.75], fill=(20, 28, 60))

def alarm_clock(stage, cx, cy, s, t):
    S2 = 2; w = int(s * 1.4)
    im = Image.new('RGBA', (w * S2, w * S2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c = w * S2 / 2; r = s * S2 * 0.45; o = 6 * S2
    for sgn in (-1, 1):
        bx, by = c + sgn * r * 0.75, c - r * 0.85
        d.ellipse([bx - r * 0.32, by - r * 0.32, bx + r * 0.32, by + r * 0.32], fill=(240, 200, 40), outline=(20, 20, 20), width=o)
        d.line([(c + sgn * r * 0.6, c + r * 0.75), (c + sgn * r * 0.85, c + r * 1.15)], fill=(20, 20, 20), width=o * 2)
    d.ellipse([c - r, c - r, c + r, c + r], fill=(220, 40, 40), outline=(20, 20, 20), width=o)
    d.ellipse([c - r * 0.8, c - r * 0.8, c + r * 0.8, c + r * 0.8], fill=(255, 255, 250), outline=(20, 20, 20), width=o // 2)
    d.line([(c, c), (c, c - r * 0.6)], fill=(20, 20, 20), width=o)
    d.line([(c, c), (c + r * 0.42, c + r * 0.1)], fill=(20, 20, 20), width=o)
    im = im.resize((w, w), Image.LANCZOS)
    im = im.rotate(math.sin(t * 50) * 9, resample=Image.BICUBIC)
    stage.alpha_composite(im, (int(cx - w / 2 + math.sin(t * 60) * 6), int(cy - w / 2)))
    dd = ImageDraw.Draw(stage)
    for k in range(3):
        rr = s * (0.75 + k * 0.18 + (t * 0.6 % 0.18))
        for a0 in (-60, 120):
            dd.arc([cx - rr, cy - rr, cx + rr, cy + rr], a0 - 25 + 180 * 0, a0 + 25, fill=(255, 214, 0), width=12)

def vib_lines(stage, sx, sy, t, n=6, L=50, spread=120):
    d = ImageDraw.Draw(stage)
    for i in range(n):
        a = i / n * 2 * math.pi + t * 3
        r = spread + 15 * math.sin(t * 40 + i)
        x, y = sx + math.cos(a) * r, sy + math.sin(a) * r
        d.line([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)], fill=(255, 230, 120), width=8)

def sparks(stage, x, y, t, seed=0, n=10):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(n):
        ph = (t * 3 + i / n) % 1
        a = rnd.uniform(-2.6, -0.5)
        L = 40 + 160 * ph
        x0, y0 = x + math.cos(a) * L * 0.6, y + math.sin(a) * L * 0.6 + ph * ph * 120
        x1, y1 = x + math.cos(a) * L, y + math.sin(a) * L + ph * ph * 160
        d.line([(x0, y0), (x1, y1)], fill=(255, 220, 80), width=5)

# =============== ROADSIDE SCENES ===============
FEET = 1728            # world y = -6.5
CH = 556               # 1.8 m * 309 px/m
POS = {'hero': 185, 'boss': 540, 'rival': 895}
KIND = {'hero': 'roadie', 'boss': 'boss', 'rival': 'rival'}

def people(stage, t, who_talk=None, exprs=None, poses=None, props=None, flips=None, xs=None, hide=()):
    exprs = exprs or {}; poses = poses or {}; props = props or {}; flips = flips or {}; xs = xs or {}
    for k, x in POS.items():
        if k in hide: continue
        c = chars.draw(KIND[k], exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=CH, flip=flips.get(k, k == 'rival'), prop=props.get(k))
        put(stage, c, xs.get(k, x), FEET)

def grinder(stage, sx, sy, ppm, t, on=True):
    """2D road grinder. sx, sy = ground point under its front."""
    d = ImageDraw.Draw(stage)
    L, Hh = 1.1 * ppm, 0.6 * ppm
    j = math.sin(t * 60) * 2 if on else 0
    x1 = sx; x0 = sx - L; y1 = sy - 0.18 * ppm + j; y0 = y1 - Hh
    d.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=(250, 190, 20), outline=(20, 20, 20), width=6)
    d.rectangle([x0 + L * 0.15, y0 + Hh * 0.2, x0 + L * 0.55, y0 + Hh * 0.5], fill=(40, 40, 45))
    for wx in (x0 + L * 0.2, x1 - L * 0.2):
        r = 0.16 * ppm
        d.ellipse([wx - r, sy - 2 * r, wx + r, sy], fill=(30, 30, 30), outline=(20, 20, 20), width=4)
        d.ellipse([wx - r * 0.45, sy - r * 1.45, wx + r * 0.45, sy - r * 0.55], fill=(160, 160, 165))
    d.line([(x0 + 5, y0 + 10), (x0 - 0.45 * ppm, y0 - 0.45 * ppm)], fill=(20, 20, 20), width=14)
    d.line([(x0 + 5, y0 + 10), (x0 - 0.45 * ppm, y0 - 0.45 * ppm)], fill=(90, 90, 95), width=8)
    return (x0 - 0.45 * ppm, y0 - 0.45 * ppm)

def dust(stage, x, y, t, seed=0, n=14, col=(170, 165, 150)):
    ov = Image.new('RGBA', stage.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    rnd = random.Random(seed)
    for i in range(n):
        ph = (t * 1.6 + i / n) % 1
        dx = -ph * rnd.uniform(80, 200); dy = -ph * rnd.uniform(30, 120)
        r = 10 + 40 * ph
        d.ellipse([x + dx - r, y + dy - r, x + dx + r, y + dy + r], fill=(*col, int(200 * (1 - ph))))
    stage.alpha_composite(ov)

def sc_grind(t, d, T):
    sm = img(R + 'roadside_smooth.png')
    gr = img(R + 'roadside.png')
    u = ease(min(1, t / (d * 0.88)))
    mx = lerp(-2.6, -0.45, u)
    sx, sy, ppm = sp(mx, -1.05)
    mask = Image.new('L', (W, H), 0)
    ImageDraw.Draw(mask).rectangle([0, 0, int(sx - 0.9 * ppm), H], fill=255)
    bg = Image.composite(gr, sm, mask).copy()
    hx, hy, hp = sp(mx - 1.35, -0.75)
    hero = chars.draw('roadie', 'happy', 'point', blink=blink(t), phase=t, height=int(1.8 * hp), flip=False)
    put(bg, hero, hx, hy)
    on = t < d * 0.9
    grinder(bg, sx, sy, ppm, t, on)
    if on:
        dust(bg, sx - 0.9 * ppm, sy - 10, t, seed=1)
        sparks(bg, sx - 0.55 * ppm, sy - 5, t, seed=2, n=8)
        if int(t * 6) % 2 == 0:
            bubble_text(bg, 'GRRRR!', sx - 0.4 * ppm, sy - 1.6 * ppm, 60, color=(255, 255, 255), rot=8)
    z = lerp(2.0, 1.7, ease(t / d))
    fr = zoom(bg, z, sx - 120, sy - 220)
    if t > 1.6:
        bubble_text(fr, 'BRAND NEW HIGHWAY', 540, 380, 75, color=(255, 214, 0), rot=-3, scale=pop_in(t, 1.6))
    return fr

def sc_boss(t, d, T):
    bg = img(R + 'roadside.png').copy()
    ta = word_t('boss', 'ARE') - 0.1
    people(bg, t, 'boss' if t > 0.4 else None, {'boss': 'squint' if t < 0.6 else 'angry', 'hero': 'happy', 'rival': 'smug'},
           {'boss': 'point', 'hero': 'stand', 'rival': 'hips'}, flips={'boss': True})
    if t < ta:
        bubble_text(bg, 'MY PERFECT', 540, 700, 85, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.5))
        bubble_text(bg, 'ROAD!!', 540, 800, 110, color=(255, 80, 60), rot=-4, scale=pop_in(t, 0.8))
    else:
        k = pop_in(t, ta, 5)
        grater(bg, 300, 760, 230 * k + 12, rot=math.sin(t * 6) * 8)
        cheese(bg, 520, 840, 180 * k + 12, rot=-10)
        bubble_text(bg, 'CHEESE?!', 760, 700, 110, color=(255, 214, 0), rot=6, scale=k)
    z = lerp(1.05, 1.12, ease(t / d))
    return zoom(bg, z, 540, 1250)

def sc_rival(t, d, T):
    bg = img(R + 'roadside.png').copy()
    people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'smug'},
           {'rival': 'point', 'boss': 'stand'}, flips={'rival': False})
    dd = ImageDraw.Draw(bg)
    for i in range(4):
        ph = (t * 1.4 + i / 4) % 1
        x, y = 640 + i * 110, 1150 + (i % 2) * 40
        r = 24 * math.sin(math.pi * ph)
        dd.polygon([(x, y - r * 2), (x + r * 0.5, y), (x, y + r * 2), (x - r * 0.5, y)], fill=(255, 255, 255))
        dd.polygon([(x - r * 2, y), (x, y + r * 0.5), (x + r * 2, y), (x, y - r * 0.5)], fill=(255, 255, 255))
    bubble_text(bg, 'SMOOTH', 790, 760, 90, color=(255, 255, 255), rot=4, scale=pop_in(t, 0.4))
    bubble_text(bg, 'AS GLASS', 790, 860, 80, color=(150, 220, 255), rot=4, scale=pop_in(t, 0.7))
    if t > d * 0.6:
        bubble_text(bg, '= PRO!', 790, 960, 90, color=(120, 255, 120), rot=-4, scale=pop_in(t, d * 0.6))
    z = lerp(1.12, 1.05, ease(t / d))
    return zoom(bg, z, 600, 1250)

def sc_stakes(t, d, T):
    bg = img(R + 'roadside.png').copy()
    t2 = word_t('stakes', 'TONIGHT') - 0.1
    t3 = word_t('stakes', 'IF') - 0.1
    t4 = word_t('stakes', 'SCRUB') - 0.1
    sc = t >= t3
    people(bg, t, 'boss', {'boss': 'smug' if sc else 'neutral', 'hero': 'worried' if sc else 'happy', 'rival': 'smug'},
           {'boss': 'wave' if t < t2 else 'point', 'hero': 'stand', 'rival': 'hips'}, flips={'boss': True})
    if t < t2:
        bubble_text(bg, 'BET!', 540, 760, 170, color=(255, 80, 60), rot=-6, scale=pop_in(t, 0.2))
    elif t < t3:
        night = Image.new('RGBA', (560, 360), (0, 0, 0, 0))
        nd = ImageDraw.Draw(night)
        nd.rounded_rectangle([0, 0, 559, 359], radius=40, fill=(20, 28, 60), outline=(255, 255, 255), width=8)
        moon(night, 110, 110, 60)
        car_i = top_sprite('car_blue', 0)
        night.alpha_composite(car_i, (230, 160))
        zzz(night, 420, 170, t, 0.8)
        k = ease(min(1, (t - t2) * 4))
        if k > 0.02:
            ni = night.resize((max(1, int(560 * k)), max(1, int(360 * k))))
            bg.alpha_composite(ni, (int(540 - ni.width / 2), int(780 - ni.height / 2)))
        bubble_text(bg, 'TIRED DRIVERS', 540, 560, 80, color=(255, 255, 255), rot=-3, scale=pop_in(t, t2 + 0.3))
    else:
        bubble_text(bg, 'OFF THE ROAD =', 540, 560, 80, color=(255, 255, 255), rot=-3, scale=pop_in(t, t3))
        k = pop_in(t, t3 + 0.3, 4)
        toothbrush_icon(bg, 540, 760, 520 * k + 12, rot=math.sin(t * 4) * 6)
        if t > t4:
            bubble_text(bg, 'SCRUB THE HIGHWAY!', 540, 960, 70, color=(255, 214, 0), rot=3, scale=pop_in(t, t4))
    z = lerp(1.05, 1.1, ease(t / d))
    return zoom(bg, z, 540, 1250)

def sc_mock(t, d, T):
    bg = img(R + 'roadside.png').copy()
    people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'laugh'},
           {'rival': 'laugh', 'boss': 'stand'}, flips={'rival': True})
    if t > 0.4:
        drop = (1 - ease(min(1, (t - 0.4) * 3))) * 400
        cheese(bg, POS['hero'] + 10, FEET - CH - 30 - drop, 210, rot=-8)
    bubble_text(bg, 'CHEESE GRATER', 560, 760, 75, color=(255, 214, 0), rot=5, scale=pop_in(t, 0.3))
    bubble_text(bg, 'ROAD!', 560 + math.sin(t * 18) * 5, 870, 110, color=(255, 255, 255), rot=-6, scale=pop_in(t, 0.8))
    z = lerp(1.05, 1.15, ease(t / d))
    return zoom(bg, z, 560, 1350)

def sc_question(t, d, T):
    bg = img(R + 'roadside.png').copy()
    people(bg, t, None, {'boss': 'confused', 'hero': 'neutral', 'rival': 'confused'}, {}, flips={'boss': True})
    gx, gy, _ = sp(-1.6, -1.1)
    bubble_text(bg, '?', gx + 20 + math.sin(t * 5) * 6, gy - 190, 170, color=(255, 214, 0), rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * min(1, t * 4))
    if t > 0.5:
        bubble_text(bg, 'WHY BUMPS?', gx + 260, gy - 330, 70, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.5))
    z = lerp(1.25, 1.18, ease(t / d))
    return zoom(bg, z, 540, gy + 150)

# =============== NIGHT SCENES ===============
def sc_night(t, d, T):
    bg = blur_img('top_groove.png').copy()
    moon(bg, 860, 330, 90)
    bubble_text(bg, 'MIDNIGHT', 420, 330, 100, color=(200, 220, 255), rot=-4, scale=pop_in(t, 0.1))
    ty = word_t('night', 'YAWNS') - 0.1
    tc = word_t('night', 'CLOSE') - 0.3
    if t < ty:
        ex, mo, bl = 'neutral', 0, False
    elif t < ty + 0.9:
        ex, mo, bl = 'shock', 1, True
    elif t < tc:
        ex, mo, bl = 'squint', 0, False
    else:
        ex, mo, bl = 'neutral', 0, True
    nod = 0 if t < tc else ease(min(1, (t - tc) / 0.6)) * 40
    hd = chars.head('trucker', ex, mo, bl, height=640)
    bg.alpha_composite(hd, (int(540 - hd.width / 2), int(560 + nod)))
    # steering wheel
    dd = ImageDraw.Draw(bg)
    dd.ellipse([240, 1150 + nod * 0.2, 840, 1450], outline=(20, 20, 20), width=46)
    dd.ellipse([240, 1150 + nod * 0.2, 840, 1450], outline=(70, 70, 80), width=30)
    if t > tc:
        zzz(bg, 760, 620, t)
    return bg

TRUCK_X = 1.85
def drift_x(t, t_on):
    return lerp(TRUCK_X, 3.45, ease(min(1, max(0, (t - (t_on - 1.4)) / 1.4))))

def sc_drift(t, d, T):
    bg = night_img('top_groove.png').copy()
    tr = word_t('drift', 'RUMBLE') - 0.15
    tt = word_t('drift', 'TIRES') - 0.1
    x = drift_x(t, tr)
    y = -6.0 + t * 2.0
    on = t >= tr
    hd = 90 - (10 if t < tr else 0)
    jx = math.sin(t * 70) * 0.08 if on else 0
    headlights(bg, x, y, hd)
    put_top(bg, 'truck', x + jx, y, hd)
    if t < 1.2:
        gx, gy = T2S(4.55, y + 9)
        arrow(bg, (gx + 170, gy - 140), (gx + 15, gy - 10))
        bubble_text(bg, 'GROOVES', gx + 190, gy - 200, 60, color=(255, 214, 0), rot=-4, scale=pop_in(t, 0.2))
    if on:
        sx, sy = T2S(x, y)
        vib_lines(bg, sx, sy, t, spread=200)
    sx, sy = T2S(x, y)
    fr = zoom(bg, 1.45, sx - 60, sy - 200)
    if on:
        fr = shake(fr, 9, T)
    if not on:
        inset(fr, 'trucker', 'neutral', 0, True, 40, 160, 260)
        zzz(fr, 280, 260, t, 0.8)
    else:
        inset(fr, 'trucker', 'shock', 1, False, 40 + math.sin(t * 70) * 8, 160, 260)
        bubble_text(fr, 'RUMBLE!', 600 + math.sin(t * 50) * 8, 620, 130, color=(255, 214, 0), rot=-8, scale=pop_in(t, tr))
        if t > tt:
            bubble_text(fr, 'ROAR!', 540 + math.sin(t * 50) * 8, 1230, 110, color=(255, 120, 60), rot=6, scale=pop_in(t, tt))
    return fr

def sc_reason(t, d, T):
    tl = word_t('reason', 'LIKE') - 0.1
    tw = word_t('reason', 'WAKES') - 0.1
    if t < tl:
        bg = night_img('top_groove.png').copy()
        t0 = drift_x(1e9, 0)
        u = ease(min(1, max(0, (t - 0.3) / 1.6)))
        x = lerp(3.45, TRUCK_X, u)
        y0 = -6.0 + (L_DRIFT := SEG['drift']['dur'] + 0.12) * 2.0
        y = y0 + t * 2.0
        hd = 90 + 12 * math.sin(math.pi * u)
        on = t < 0.35
        headlights(bg, x, y, hd)
        put_top(bg, 'truck', x, y, hd)
        sx, sy = T2S(x, y)
        fr = zoom(bg, 1.3, 540, 960)
        bubble_text(fr, 'NOISE + SHAKE', 540, 1150, 80, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.2))
        if t > tw:
            bubble_text(fr, '= WAKE UP!', 540, 1265, 100, color=(255, 214, 0), rot=3, scale=pop_in(t, tw))
        inset(fr, 'trucker', 'shock' if t < 1.4 else 'happy', 0, False, 40, 160, 260)
        return fr
    u = t - tl
    bg = blur_img('top_groove.png').copy()
    alarm_clock(bg, 540, 760, 300, t)
    bubble_text(bg, 'RING RING!', 540, 400, 90, color=(255, 255, 255), rot=-5, scale=pop_in(u, 0.1))
    if u > 0.8:
        bubble_text(bg, 'BUILT INTO', 540, 1130, 80, color=(255, 255, 255), rot=3, scale=pop_in(u, 0.8))
        bubble_text(bg, 'THE ROAD!', 540, 1240, 110, color=(255, 214, 0), rot=3, scale=pop_in(u, 1.0))
    return bg

def sc_smooth(t, d, T):
    bg = night_img('top_smooth.png').copy()
    tn = word_t('smooth', 'NO', 0) - 0.1
    tw = word_t('smooth', 'NO', 1) - 0.1
    u = ease(min(1, max(0, (t - 0.6) / (d - 0.4))))
    x = lerp(TRUCK_X, 8.2, u)
    y = -7.0 + t * 2.6
    hd = 90 - 14 * min(1, u * 3)
    headlights(bg, x, y, hd, L=7)
    put_top(bg, 'car_blue', x, y, hd)
    fr = zoom(bg, 1.25, 600, 860)
    bubble_text(fr, 'SMOOTH ROAD', 680, 560, 80, color=(150, 220, 255), rot=-3, scale=pop_in(t, 0.2))
    if t > tn:
        bubble_text(fr, 'NO SOUND...', 540, 1150, 85, color=(200, 205, 215), rot=-3, scale=pop_in(t, tn))
    if t > tw:
        bubble_text(fr, 'NO WARNING!', 540, 1265, 95, color=(255, 90, 60), rot=3, scale=pop_in(t, tw))
    inset(fr, 'driver', 'neutral', 0, True, 40, 160, 260)
    zzz(fr, 280, 260, t, 0.8)
    return fr

# =============== SPLASH ===============
MUD = (2.0, -4.3)
RIVAL_X, RIVAL_W = 0.15, -6.3

def mud_blob(d, x, y, r, seed):
    rnd = random.Random(seed)
    pts = []
    for k in range(12):
        a = k / 12 * 2 * math.pi
        rr = r * rnd.uniform(0.7, 1.2)
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    d.polygon(pts, fill=(95, 62, 30), outline=(40, 25, 12))

@lru_cache(maxsize=50)
def muddy(kind, pose, h, flip, ph):
    c = chars.draw(kind, 'shock', pose, mouth_open=0, blink=False, phase=ph, height=h, flip=flip).copy()
    a = np.asarray(c).astype(np.float32)
    rgb = a[..., :3] * np.array([0.42, 0.3, 0.18]) + np.array([40, 24, 8])
    out = np.dstack([rgb, a[..., 3]]).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(out, 'RGBA')
    d = ImageDraw.Draw(im)
    Hh = h; cx = im.width / 2
    ey = Hh * (0.2 * 1.08 + 0.03 + 0.2 * 0.06)
    for s in (-1, 1):
        x = cx + s * 0.2 * 0.78 * 0.32 * Hh
        r = Hh * 0.03
        d.ellipse([x - r, ey - r * 1.2, x + r, ey + r * 1.2], fill=(255, 255, 255), outline=(20, 20, 20), width=3)
        d.ellipse([x - r * 0.4, ey - r * 0.4, x + r * 0.4, ey + r * 0.4], fill=(10, 10, 10))
    return im

def sc_splash(t, d, T):
    bg = night_img('roadside.png', 0.62).copy()
    tm = word_t('splash', 'MUDDY') - 0.2
    ts = word_t('splash', 'SPLAT') - 0.1
    tc = word_t('splash', 'MUD') - 0.1
    tb = word_t('splash', 'BOSS') - 0.2
    # car path: lane (y=1.8) heading +x, then veers into the ditch
    if t < tm:
        u = ease(min(1, t / tm))
        wx, wy = lerp(-1.4, 0.1, u), 1.8
        tilt = 0
    else:
        u = min(1, (t - tm) / max(0.2, ts - tm))
        wx, wy = lerp(0.1, MUD[0] - 0.8, u), lerp(1.8, MUD[1] + 0.3, u * u)
        tilt = -18 * u
    cx_, cy_, cp = sp(wx, wy)
    sunk = t >= ts
    if sunk:
        cx_, cy_, cp = sp(MUD[0] - 0.8, MUD[1] + 0.3)
        tilt = -24
        cy_ += 0.35 * cp
    put_side_car(bg, cx_, cy_, cp, tilt)
    dd = ImageDraw.Draw(bg)
    if sunk:
        mx, my, mp = sp(MUD[0] - 0.6, MUD[1] + 0.2)
        dd.ellipse([mx - 1.6 * mp, my - 0.35 * mp, mx + 1.6 * mp, my + 0.55 * mp], fill=(70, 45, 22))
        dt = t - ts
        rnd = random.Random(4)
        for i in range(26):
            a = rnd.uniform(math.pi * 1.05, math.pi * 1.95); sp_ = rnd.uniform(300, 900)
            if dt < 1.4:
                x = mx + math.cos(a) * sp_ * dt * 1.2 + rnd.uniform(-1, 1) * 60
                y = my + math.sin(a) * sp_ * dt + 700 * dt * dt
                mud_blob(dd, x, y, rnd.uniform(14, 34), i)
    # rival
    rx, ry, rp = sp(RIVAL_X, RIVAL_W)
    rh = int(1.8 * rp)
    covered = t >= tc
    if not covered:
        ex = 'smug' if t < tm else 'shock'
        pose = 'hips' if t < tm else 'arms_up'
        c = chars.draw('rival', ex, pose, blink=blink(t, 3), phase=t, height=rh, flip=True)
        put(bg, c, rx, ry)
        if t < tm:
            bubble_text(bg, 'ALL QUIET HERE!', rx - 200, ry - rh - 40, 55, color=(255, 255, 255), rot=4, scale=pop_in(t, 0.3))
    else:
        c = muddy('rival', 'arms_up', rh, True, 0.0)
        put(bg, c, rx, ry)
        rnd = random.Random(9)
        for i in range(10):
            mud_blob(dd, rx + rnd.uniform(-0.25, 0.25) * rh, ry - rnd.uniform(0.2, 0.95) * rh, rnd.uniform(10, 24), 50 + i)
        dd2 = ImageDraw.Draw(bg)
        for i in range(4):
            ph = (t * 1.5 + i / 4) % 1
            x = rx + (i - 1.5) * 50
            y = ry - rh * 0.5 + ph * rh * 0.5
            dd2.ellipse([x - 9, y - 14, x + 9, y + 14], fill=(95, 62, 30))
    if ts <= t < ts + 1.3:
        bubble_text(bg, 'SPLAT!', 540, 640, 150, color=(200, 140, 60), rot=-6, scale=min(1, 0.4 + (t - ts) * 5))
    if t >= tb:
        v = ease((t - tb) / 0.7)
        bp = sp(-1.05, -6.0)
        bh = int(bp[2] * 1.8)
        c = chars.draw('boss', 'smug', 'point', blink=blink(t, 5), phase=t, height=bh, flip=False, prop='toothbrush')
        bx = lerp(-250, bp[0], v)
        put(bg, c, bx, bp[1])
        if t > tb + 0.7:
            bubble_text(bg, 'START', bx + 130, bp[1] - bh - 130, 80, color=(255, 255, 255), rot=-4, scale=pop_in(t, tb + 0.7))
            bubble_text(bg, 'SCRUBBING!', bx + 150, bp[1] - bh - 40, 80, color=(255, 214, 0), rot=-4, scale=pop_in(t, tb + 0.9))
    fr = zoom(bg, 1.1, 600, 1300)
    if ts < t < ts + 0.5:
        fr = shake(fr, 12 * (1 - (t - ts) / 0.5), T)
    return fr

SCENES = [('grind', sc_grind), ('boss', sc_boss), ('rival', sc_rival), ('stakes', sc_stakes), ('mock', sc_mock),
          ('question', sc_question), ('night', sc_night), ('drift', sc_drift), ('reason', sc_reason), ('smooth', sc_smooth),
          ('splash', sc_splash)]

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
