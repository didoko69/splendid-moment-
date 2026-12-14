import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep015')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep015/'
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



KEY = {'SHIP', 'BUMP', 'NOSE', 'WATER', 'DOUBLE', 'CHIN', 'RACE', 'OCEAN', 'ONE', 'TANK', 'SWIMS', 'SHARP', 'BLASTS',
       'SWIM', 'WHY', 'GUESS', 'FULL', 'WALL', 'FUEL', 'CRAZY', 'OWN', 'LITTLE', 'WAVE', 'CANCELS', 'BIG',
       'NOISE-CANCELLING', 'HEADPHONES', 'LESS', 'DRAG', 'GLIDES', 'SMOOTH', 'DIES', 'FRYING', 'PAN', 'CLONK', 'EVERY',
       'COPIES', 'COUGHS'}
INKC = (15, 15, 15)
YEL = (255, 214, 0)
RED = (255, 70, 50)
GRN = (120, 255, 120)
MUDC = (95, 62, 32)
FEET = 1800
CH = 480

FEET = 1800
CH = 480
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
def flash(frame, k):
    if k <= 0: return frame
    return Image.blend(frame.convert('RGB'), Image.new('RGB', frame.size, (255, 255, 255)), min(1, k)).convert('RGBA')

def darken(im, k=0.75):
    return Image.blend(im.convert('RGB'), Image.new('RGB', im.size, (10, 15, 30)), 1 - k).convert('RGBA')

@lru_cache(None)
def blur_img(name, r=18, k=0.6):
    return darken(img(R + name).filter(ImageFilter.GaussianBlur(r)), k)

def person(stage, kind, x, expr='neutral', pose='stand', talk=False, t=0.0, flip=False, prop=None, h=CH, feet=FEET, seed=0):
    c = chars.draw(kind, expr, pose, mouth_open=talking(t) if talk else 0, blink=blink(t, seed), phase=t, height=h, flip=flip, prop=prop)
    put_c(stage, c, x, feet)
    return c

def dashed_circle(stage, cx, cy, rx, ry, frac, col=YEL, w=12):
    d = ImageDraw.Draw(stage)
    n = 48
    for k in range(int(n * frac)):
        if k % 2: continue
        a0 = 2 * math.pi * k / n - math.pi / 2; a1 = 2 * math.pi * (k + 1) / n - math.pi / 2
        p0 = (cx + math.cos(a0) * rx, cy + math.sin(a0) * ry); p1 = (cx + math.cos(a1) * rx, cy + math.sin(a1) * ry)
        d.line([p0, p1], fill=INKC, width=w + 8); d.line([p0, p1], fill=col, width=w)



# =============== EPISODE 015 HELPERS ===============
HERO, RIVAL, BOSS = 'captain', 'rival', 'boss'
WLY = 1000                     # waterline on the ocean stage
SPPM = 24
# sprite anchors (full-res sprite px): local x=0 column, waterline row, bow tip x (local m), funnel top (local m)
SPR = {'bulbship': dict(ox=790, wl=440, bow=35.8, wlbow=35.8, fun=(-25.0, 16.5)),
       'sharpship': dict(ox=790, wl=440, bow=36.6, wlbow=33.7, fun=(-11.5, 15.0))}
SEA_TOP = (20, 95, 160)
SEA_BOT = (6, 30, 70)

@lru_cache(maxsize=64)
def ship_img(kind, sc):
    im = img(SP + kind + '.png')
    return im.resize((max(1, int(im.width * sc / 100)), max(1, int(im.height * sc / 100))), Image.BILINEAR)

def put_ship(stage, kind, ox, s, wl=WLY, bob=0.0, tilt=0.0):
    """ship sprite with local x=0 at stage x=ox, waterline at stage y=wl; s = sprite scale (1 = 24 px/m)."""
    a = SPR[kind]
    sim = ship_img(kind, int(round(s * 100)))
    sc = sim.width / img(SP + kind + '.png').width
    if tilt: sim = sim.rotate(tilt, resample=Image.BICUBIC, expand=False)
    comp(stage, sim, ox - a['ox'] * sc, wl - a['wl'] * sc + bob)
    ppm = SPPM * sc
    return dict(ppm=ppm, bow=ox + a['bow'] * ppm, wlbow=ox + a['wlbow'] * ppm, fun=(ox + a['fun'][0] * ppm, wl - a['fun'][1] * ppm + bob))

@lru_cache(None)
def under_panel(top=WLY):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(top, H):
        k = (y - top) / (H - top)
        c = tuple(int(lerp(a, b, k)) for a, b in zip(SEA_TOP, SEA_BOT))
        d.line([(0, y), (W, y)], fill=c + (int(lerp(55, 225, k ** 1.6)),))
    return ov

def underwater(stage, t, top=WLY, seed=1):
    stage.alpha_composite(under_panel(top))
    d = ImageDraw.Draw(stage)
    pts = [(x, top + 5 * math.sin(x / 40 + t * 3)) for x in range(-10, W + 20, 20)]
    d.line(pts, fill=(200, 235, 255), width=7)
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    rnd = random.Random(seed)
    for i in range(26):   # drifting light rays / particles
        x = (rnd.uniform(0, W) - t * 40 * rnd.uniform(0.5, 1.5)) % W
        y = rnd.uniform(top + 40, H - 40)
        r = rnd.uniform(2, 5)
        od.ellipse([x - r, y - r, x + r, y + r], fill=(200, 230, 255, 90))
    stage.alpha_composite(ov)

def bow_wave(stage, x, wl, hgt, t, seed=0, foam=True):
    """big white wall of water piled up in front of the bow (x = bow at the waterline)."""
    if hgt <= 2: return
    d = ImageDraw.Draw(stage)
    wob = 1 + 0.06 * math.sin(t * 9 + seed)
    h = hgt * wob
    pts = [(x - h * 1.6, wl + 4)]
    for k in range(13):
        u = k / 12
        pts.append((x - h * 1.6 + u * h * 4.2, wl - h * math.sin(math.pi * min(1, u * 1.25)) ** 1.5 * (1 if u < 0.8 else (1 - u) * 5)))
    pts.append((x + h * 2.6, wl + 4))
    d.polygon(pts, fill=(235, 248, 255), outline=(60, 120, 180))
    d.line(pts, fill=(60, 120, 180), width=5)
    if foam:
        rnd = random.Random(seed)
        for i in range(14):
            ph = (t * 1.8 + i / 14) % 1
            px = x + rnd.uniform(-0.2, 1.2) * h + ph * h * 0.8
            py = wl - h * rnd.uniform(0.6, 1.1) - math.sin(ph * math.pi) * h * 0.6
            r = rnd.uniform(5, 12) * (1 - ph * 0.5)
            d.ellipse([px - r, py - r, px + r, py + r], fill=(245, 252, 255), outline=(90, 150, 200), width=2)

def ripple(stage, x, wl, w, t):
    d = ImageDraw.Draw(stage)
    pts = [(x + k * 6, wl - 7 * abs(math.sin(k * 0.35 + t * 6)) * (1 - k / (w / 6))) for k in range(int(w / 6))]
    d.line(pts, fill=(240, 250, 255), width=6)

def wake(stage, x0, x1, wl, t, seed=0):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(10):
        ph = (t * 1.2 + i / 10) % 1
        x = lerp(x1, x0, ph); r = 6 + 10 * ph
        d.ellipse([x - r * 2, wl - r * 0.6 + rnd.uniform(-4, 4), x + r * 2, wl + r * 0.6], fill=(235, 248, 255))

def smoke(stage, x, y, t, dark=True, n=7, seed=0):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rnd = random.Random(seed)
    for i in range(n):
        ph = (t * 0.9 + i / n) % 1
        r = 18 + ph * 60
        px = x - ph * 140 + rnd.uniform(-10, 10); py = y - 20 - ph * 260
        c = (40, 40, 45) if dark else (220, 220, 225)
        d.ellipse([px - r, py - r, px + r, py + r], fill=c + (int(220 * (1 - ph)),))
    stage.alpha_composite(ov)

@lru_cache(maxsize=40)
def gauge_icon(s, lvl100):
    lvl = lvl100 / 100
    def f(d, W2, H2, o):
        d.ellipse([W2 * 0.04, H2 * 0.04, W2 * 0.96, H2 * 0.96], fill=(250, 250, 245), outline=INKC, width=o)
        cx, cy = W2 / 2, H2 * 0.56
        d.arc([W2 * 0.14, H2 * 0.2, W2 * 0.86, H2 * 0.92], 200, 240, fill=(220, 40, 40), width=o * 2)
        fnt = ImageFont.truetype(FONTP, int(H2 * 0.14))
        d.text((W2 * 0.22, H2 * 0.62), 'E', font=fnt, fill=(220, 40, 40), anchor='mm')
        d.text((W2 * 0.78, H2 * 0.62), 'F', font=fnt, fill=INKC, anchor='mm')
        d.text((W2 * 0.5, H2 * 0.8), 'FUEL', font=ImageFont.truetype(FONTP, int(H2 * 0.1)), fill=INKC, anchor='mm')
        a = math.radians(200 + 140 * lvl)
        d.line([(cx, cy), (cx + math.cos(a) * W2 * 0.34, cy + math.sin(a) * W2 * 0.34)], fill=(220, 40, 40), width=o * 2)
        d.ellipse([cx - o * 2, cy - o * 2, cx + o * 2, cy + o * 2], fill=INKC)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def headphones_icon(s):
    def f(d, W2, H2, o):
        d.arc([W2 * 0.12, H2 * 0.08, W2 * 0.88, H2 * 0.9], 180, 360, fill=INKC, width=int(o * 3.2))
        d.arc([W2 * 0.12, H2 * 0.08, W2 * 0.88, H2 * 0.9], 180, 360, fill=(70, 70, 80), width=int(o * 1.8))
        for x0 in (0.04, 0.72):
            d.rounded_rectangle([W2 * x0, H2 * 0.45, W2 * (x0 + 0.24), H2 * 0.92], radius=W2 * 0.07, fill=(230, 60, 60), outline=INKC, width=o)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def fuel_icon(s):
    def f(d, W2, H2, o):
        d.rounded_rectangle([W2 * 0.12, H2 * 0.2, W2 * 0.88, H2 * 0.96], radius=W2 * 0.08, fill=(220, 40, 40), outline=INKC, width=o)
        d.polygon([(W2 * 0.62, H2 * 0.2), (W2 * 0.7, H2 * 0.04), (W2 * 0.86, H2 * 0.04), (W2 * 0.88, H2 * 0.2)], fill=(200, 200, 205), outline=INKC)
        d.rounded_rectangle([W2 * 0.18, H2 * 0.06, W2 * 0.5, H2 * 0.2], radius=W2 * 0.04, outline=INKC, width=o)
        fnt = ImageFont.truetype(FONTP, int(H2 * 0.2))
        d.text((W2 / 2, H2 * 0.6), 'x1', font=fnt, fill=(255, 255, 255), anchor='mm', stroke_width=3, stroke_fill=INKC)
    return icon(f, int(s), int(s))

def stars(stage, x, y, t, n=5, r=70):
    for i in range(n):
        a = t * 5 + i * 2 * math.pi / n
        bubble_text(stage, '*', x + math.cos(a) * r, y + math.sin(a) * r * 0.4, 70, color=YEL)

def far_ship(stage, kind, ox, s, wl=930, t=0.0, wave=0):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    r = put_ship(lay, kind, ox, s, wl=wl, bob=math.sin(t * 4) * 1.5)
    if wave: bow_wave(lay, r['wlbow'], wl, wave, t, 7, foam=False)
    m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).rectangle([0, 0, W, wl + 2], fill=255)
    lay.putalpha(Image.composite(lay.getchannel('A'), Image.new('L', (W, H), 0), m))
    stage.alpha_composite(lay)
    return r

def ocean_bg(blur=False):
    return (blur_img('ocean.png') if blur else img(R + 'ocean.png')).copy()

# ---- dock scene (characters stand on the dock floor, bulb behind them) ----
def dock_people(bg, t, hero=('happy', 'stand'), rival=('smug', 'stand'), boss=None, htalk=False, rtalk=False, btalk=False):
    if boss:
        person(bg, BOSS, 540, boss[0], boss[1], talk=btalk, t=t, seed=5, h=370, feet=1640)
    person(bg, HERO, 200, hero[0], hero[1], talk=htalk, t=t)
    person(bg, RIVAL, 880, rival[0], rival[1], talk=rtalk, t=t, flip=True, seed=3)

# =============== SCENES ===============
BULB_XY = (470, 1060)   # bulb centre in bulb_close.png (set from the render)

def sc_hook(t, d, T):
    bg = img(R + 'bulb_close.png').copy()
    tw = word_t('hook', 'WATER') - 0.1
    z = lerp(1.0, 1.1, ease(t / d))
    fr = zoom(bg, z, BULB_XY[0], BULB_XY[1] - 150)
    if t < 2.0:
        bubble_text(fr, 'WHY THIS', 540, 260, 140, color=(255, 255, 255), rot=-3)
        bubble_text(fr, 'GIANT BUMP?', 540, 420, 128, color=YEL, rot=-3)
        dashed_circle(fr, BULB_XY[0], BULB_XY[1], 330, 190, min(1, t * 2))
    else:
        inset(fr, HERO, 'happy', talking(t), blink(t), 40, 160, 290)
        dashed_circle(fr, BULB_XY[0], BULB_XY[1], 330, 190, 1)
    if t > tw:
        bubble_text(fr, 'NORMALLY', 700, 560, 80, color=(255, 255, 255), rot=4, scale=pop_in(t, tw))
        bubble_text(fr, 'UNDER WATER!', 700, 660, 100, color=(120, 200, 255), rot=4, scale=pop_in(t, tw + 0.15))
    return fr

def sc_mock(t, d, T):
    bg = img(R + 'dock.png').copy()
    tc = word_t('mock', 'DOUBLE') - 0.1
    dock_people(bg, t, hero=('happy' if t < tc else 'worried', 'stand'),
                rival=('laugh' if t < tc else 'smug', 'laugh' if t < tc else 'point'), rtalk=t > tc)
    fr = zoom(bg, 1.05, 540, 1100)
    if t < tc:
        bubble_text(fr, 'HA HA HA!', 600, 330, 140, color=(255, 255, 255), rot=6, scale=pop_in(t, 0.1))
    else:
        bubble_text(fr, 'DOUBLE', 540, 300, 150, color=(255, 255, 255), rot=-4, scale=pop_in(t, tc))
        bubble_text(fr, 'CHIN!', 540, 470, 190, color=YEL, rot=-4, scale=pop_in(t, tc + 0.2))
    return fr

def sc_stakes(t, d, T):
    bg = img(R + 'dock.png').copy()
    ts = word_t('stakes', 'WHOEVER') - 0.1
    tf = word_t('stakes', 'ONE') - 0.1
    dock_people(bg, t, hero=('happy' if t < ts else 'squint', 'stand'), rival=('smug', 'hips'),
                boss=('neutral', 'point' if t < ts else 'hips'), btalk=True)
    fr = zoom(bg, 1.05, 540, 1100)
    if t < ts:
        bubble_text(fr, 'RACE ACROSS', 540, 260, 110, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.1))
        bubble_text(fr, 'THE OCEAN', 540, 390, 120, color=YEL, rot=-3, scale=pop_in(t, 0.5))
        if t > tf:
            put_icon(fr, fuel_icon(int(200 * pop_in(t, tf)) + 4), 540, 620, math.sin(t * 5) * 6)
            bubble_text(fr, 'ONE TANK!', 540, 790, 90, color=RED, rot=3, scale=pop_in(t, tf + 0.1))
    else:
        bubble_text(fr, 'RUN DRY =', 540, 300, 120, color=RED, rot=4, scale=pop_in(t, ts))
        bubble_text(fr, 'SWIM HOME!', 540, 450, 130, color=(255, 255, 255), rot=4, scale=pop_in(t, ts + 0.3))
    return fr

def sc_race(t, d, T):
    bg = ocean_bg()
    tn = word_t('race', 'ENJOY') - 0.1
    u = ease(min(1, t / d))
    far_ship(bg, 'bulbship', lerp(60, 90, u), 0.26, t=t)
    rox = lerp(-80, 330, u)
    r = put_ship(bg, 'sharpship', rox, 0.62, bob=math.sin(t * 5) * 3)
    bow_wave(bg, r['wlbow'], WLY, 60, t, 1)
    wake(bg, rox - 20 * 0.62 * 24, rox - 40 * 0.62 * 24, WLY, t)
    underwater(bg, t)
    fr = bg
    speed_lines(fr, t, (0, 620, 1080, 1250), n=9, dirn=-1)
    bubble_text(fr, 'VROOOM!', 700, 560, 130, color=(255, 140, 40), rot=-5, scale=pop_in(t, 0.2))
    inset(fr, RIVAL, 'laugh' if t < tn else 'smug', talking(t) if t > tn else 0, blink(t), 720, 150, 260)
    inset(fr, HERO, 'neutral', 0, blink(t, 2), 40, 150, 200)
    if t > tn:
        bubble_text(fr, 'ENJOY THE SWIM,', 540, 1240, 80, color=(255, 255, 255), rot=4, scale=pop_in(t, tn))
        bubble_text(fr, 'CHIN BOY!', 540, 1340, 105, color=YEL, rot=4, scale=pop_in(t, tn + 0.3))
    return fr

def sc_question(t, d, T):
    bg = img(R + 'bulb_close.png').copy()
    tg = word_t('question', 'GUESS') - 0.1
    z = lerp(1.1, 1.35, ease(t / d))
    fr = zoom(bg, z, BULB_XY[0], BULB_XY[1] - 100)
    bubble_text(fr, '?', 880 + math.sin(t * 5) * 6, 640, 260, color=YEL, rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * min(1, t * 4))
    bubble_text(fr, 'WHY PUT A', 500, 250, 120, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.2))
    bubble_text(fr, 'BUMP THERE?', 500, 390, 130, color=YEL, rot=-3, scale=pop_in(t, 0.4))
    if t > tg:
        bubble_text(fr, 'GUESS WHY!', 540, 1250, 120, color=YEL, rot=3, scale=pop_in(t, tg))
    return fr

def sc_wave(t, d, T):
    bg = ocean_bg()
    tw = word_t('wave', 'WALL') - 0.1
    tf = word_t('wave', 'BURNS') - 0.1
    hw = 40 + 120 * ease(min(1, t / max(0.5, tw + 0.4)))
    r = put_ship(bg, 'sharpship', 230, 0.62, bob=math.sin(t * 6) * 4, tilt=math.sin(t * 3) * 0.8)
    bow_wave(bg, r['wlbow'], WLY, hw, t, 2)
    wake(bg, 230 - 30 * 0.62 * 24, 0, WLY, t)
    underwater(bg, t)
    fr = bg
    if t > tw:
        for k, yy in enumerate((820, 900, 980)):
            x0 = r['wlbow'] + 330 + 30 * math.sin(t * 8 + k)
            arrow(fr, (x0, yy), (x0 - 200, yy), col=RED, w=20, head=50)
        bubble_text(fr, 'DRAG!', 900, 720, 90, color=RED, rot=-6, scale=pop_in(t, tw + 0.2))
        bubble_text(fr, 'WALL OF WATER!', 540, 560, 100, color=(255, 255, 255), rot=-4, scale=pop_in(t, tw))
    inset(fr, RIVAL, 'smug' if t < tw else 'shock', talking(t) * 0, blink(t), 40, 150, 260)
    lvl = 0.9 - 0.85 * ease(max(0, t - tf) / max(0.5, d - tf - 0.3)) if t > tf else 0.9
    put_icon(fr, gauge_icon(260, int(lvl * 100)), 880, 280, math.sin(t * 20) * 3 if t > tf else 0)
    if t > tf:
        bubble_text(fr, 'BURNS FUEL!', 540, 1230, 120, color=RED, rot=3, scale=pop_in(t, tf))
    return fr

def wave_row(stage, cy, amp, label, col, xw=(120, 960), lw=12, fill=None, ly=95):
    d = ImageDraw.Draw(stage)
    pts = []
    for k in range(81):
        u = k / 80
        x = lerp(*xw, u)
        y = cy - amp * math.exp(-((u - 0.5) / 0.14) ** 2)
        pts.append((x, y))
    d.line(pts, fill=INKC, width=lw + 10, joint='curve')
    d.line(pts, fill=col, width=lw, joint='curve')
    bubble_text(stage, label, 540, cy + ly, 58, color=col)

def sc_reason(t, d, T):
    bg = ocean_bg(blur=True)
    tc = word_t('reason', 'CANCELS') - 0.1
    th = word_t('reason', 'NOISE-CANCELLING') - 0.1
    tl = word_t('reason', 'LESS') - 0.1
    if t < th:
        u = ease(min(1, t / 0.6))
        k = ease(min(1, max(0, t - tc) / 0.8))
        bubble_text(bg, 'BULB WAVE vs BOW WAVE', 540, 140, 62, color=YEL, scale=pop_in(t, 0.05))
        wave_row(bg, 380, 150 * u, 'BIG BOW WAVE', (255, 255, 255))
        bubble_text(bg, '+', 540, 560, 110, color=(255, 255, 255), scale=u)
        wave_row(bg, 660, -150 * u, 'BULB\'S OWN LITTLE WAVE', GRN, ly=200)
        if t > tc:
            bubble_text(bg, '=', 540, 970, 110, color=(255, 255, 255), scale=pop_in(t, tc))
            wave_row(bg, 1130, 150 * (1 - k), 'CANCELLED!' if k > 0.8 else '...', YEL)
        return bg
    if t < tl:
        k = pop_in(t, th, 4)
        put_icon(bg, headphones_icon(int(420 * k) + 4), 540, 620, math.sin(t * 4) * 6)
        bubble_text(bg, 'NOISE-CANCELLING', 540, 260, 90, color=(255, 255, 255), rot=-3, scale=k)
        bubble_text(bg, 'FOR WATER!', 540, 1000, 130, color=YEL, rot=3, scale=pop_in(t, th + 0.4))
        return bg
    rows = [('LESS WAVE', 'WAVE'), ('LESS DRAG', 'DRAG'), ('LESS FUEL', 'FUEL')]
    for i, (txt, w) in enumerate(rows):
        try:
            tw = word_t('reason', w, 2 if w == 'WAVE' else 0) - 0.15
        except IndexError:
            tw = tl + i * 0.5
        if t > tw:
            bubble_text(bg, txt, 540, 300 + i * 200, 125, color=GRN if i < 2 else YEL, rot=-3 + 3 * i, scale=pop_in(t, tw))
    if t > tl + 1.6:
        bubble_text(bg, 'BIG SHIPS: ~12-15%', 540, 1000, 80, color=(255, 255, 255), scale=pop_in(t, tl + 1.6))
        bubble_text(bg, 'LESS FUEL', 540, 1100, 80, color=(255, 255, 255), scale=pop_in(t, tl + 1.8))
    return bg

def sc_glide(t, d, T):
    bg = ocean_bg()
    u = t / d
    far_ship(bg, 'sharpship', lerp(160, 120, u), 0.26, t=t, wave=34)
    hox = lerp(-30, 140, u)
    h = put_ship(bg, 'bulbship', hox, 0.95, bob=math.sin(t * 3) * 2)
    ripple(bg, h['wlbow'] - 40, WLY, 130, t)
    underwater(bg, t)
    fr = bg
    bx, by = h['bow'] - 4.3 * h['ppm'], WLY + 2.6 * h['ppm']
    dashed_circle(fr, bx, by, 5.6 * h['ppm'], 2.6 * h['ppm'], 1, col=GRN, w=9)
    bubble_text(fr, 'SMOOTH!', 600, 560, 150, color=GRN, rot=-4, scale=pop_in(t, 0.1))
    inset(fr, HERO, 'happy', 0, blink(t), 40, 150, 260)
    put_icon(fr, gauge_icon(200, 70), 900, 250)
    return fr

def sc_fail(t, d, T):
    tp = word_t('fail', 'PADDLES') - 0.15
    tk = word_t('fail', 'CLONK') - 0.1
    td = word_t('fail', 'DIES') - 0.1
    bg = ocean_bg()
    if t < tp:
        r = put_ship(bg, 'sharpship', 330, 0.55, bob=math.sin(t * 2) * 2)
        bow_wave(bg, r['wlbow'], WLY, 25 * max(0, 1 - t), t, 5)
        if t > 0.1:
            smoke(bg, r['fun'][0], r['fun'][1], t, dark=True, seed=2)
        underwater(bg, t)
        fr = bg
        bubble_text(fr, 'COUGH!', 380, 420, 130, color=(120, 120, 125), rot=-6, scale=pop_in(t, 0.1, 4))
        if t > td:
            bubble_text(fr, 'COUGH!', 700, 470, 90, color=(90, 90, 95), rot=6, scale=pop_in(t, td - 0.3))
            put_icon(fr, gauge_icon(260, 0), 860, 300, math.sin(t * 30) * 4)
            bubble_text(fr, 'EMPTY!', 860, 470, 80, color=RED, rot=4, scale=pop_in(t, td))
        return fr
    # close-up: rival on the bow deck paddling with a frying pan
    s = 1.25
    ox = 950 - SPR['sharpship']['bow'] * SPPM * s
    r = put_ship(bg, 'sharpship', ox, s, wl=WLY + 60)
    deck_y = WLY + 60 - 3.5 * SPPM * s
    u = t - tp
    hit = t > tk
    c = chars.draw(RIVAL, 'angry' if not hit else 'shock', 'dig', phase=u, height=300, flip=False, prop='pan')
    put_c(bg, c, 840, deck_y + 6)
    underwater(bg, t, top=WLY + 60)
    fr = bg
    if not hit:
        bubble_text(fr, 'PADDLE!', 560, 420, 120, color=(255, 255, 255), rot=-4, scale=pop_in(t, tp))
        bubble_text(fr, 'PADDLE!', 600, 560, 100, color=(255, 255, 255), rot=4, scale=pop_in(t, tp + 0.6))
    if hit:
        bubble_text(fr, 'CLONK!', 560, 300, 190, color=YEL, rot=-6, scale=min(1, 0.4 + (t - tk) * 5))
        stars(fr, 840, deck_y - 280, t)
        if t - tk < 0.3: fr = shake(fr, 12, T)
    return fr

def sc_loop(t, d, T):
    bg = ocean_bg()
    u = t / d
    far_ship(bg, 'bulbship', lerp(700, 740, u), 0.2, wl=905, t=t)
    far_ship(bg, 'bulbship', lerp(90, 130, u), 0.27, wl=935, t=t + 1)
    h = put_ship(bg, 'bulbship', lerp(60, 130, u), 0.95, bob=math.sin(t * 3) * 2)
    ripple(bg, h['wlbow'] - 30, WLY, 110, t)
    underwater(bg, t)
    fr = bg
    bx, by = h['bow'] - 4.3 * h['ppm'], WLY + 2.6 * h['ppm']
    dashed_circle(fr, bx, by, 5.6 * h['ppm'], 2.6 * h['ppm'], 1, col=YEL, w=9)
    tc = word_t('loop', 'COPIES') - 0.1
    bubble_text(fr, 'EVERY BIG SHIP', 540, 520, 100, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.1))
    if t > tc:
        bubble_text(fr, 'HAS ONE!', 540, 650, 130, color=YEL, rot=-3, scale=pop_in(t, tc))
    inset(fr, HERO, 'happy', 0, blink(t), 40, 150, 260)
    return fr

SCENES = [('hook', sc_hook), ('mock', sc_mock), ('stakes', sc_stakes), ('race', sc_race), ('question', sc_question),
          ('wave', sc_wave), ('reason', sc_reason), ('glide', sc_glide), ('fail', sc_fail), ('loop', sc_loop)]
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
