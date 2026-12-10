import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep012')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep012/'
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


KEY = {'ROUND', 'MANHOLE', 'PERFECTLY', 'PIZZA', 'ONE', 'CITY', 'LOSER', 'SEWER', 'SQUARE', 'TILE', 'COOKIE', 'WHY',
       'GUESS', 'TRUCK', 'SLAMS', 'FLIP', 'SPIN', 'FLAT', 'LIP', 'CIRCLE', 'SAME', 'WIDTH', 'COIN', 'NEVER', 'WIDER',
       'CORNER', 'TILT', 'THROUGH', 'CLANG', 'SLIPS', 'SPLASH', 'THOUSAND', 'GARBAGE'}

# =============== EPISODE 012 HELPERS ===============
STREET_CAM = ((0.0, -11.5, 6.0), (0.0, 0.6, 0.0), 30)
COVER_CAM = ((0.0, -1.75, 1.6), (0.0, 0.1, 0.0), 30)
ROUND_X, SQUARE_X, COVER_Y = -2.4, 2.4, -1.3
RC, SQ = 0.6, 1.12
CPPM, TPPM = 300, 80
INKC = (15, 15, 15)
WATER = (90, 170, 255)
YEL = (255, 214, 0)
RED = (255, 70, 50)
GRN = (120, 255, 120)

def stp(x, y, z=0.0): return proj(*STREET_CAM, (x, y, z))
def cvp(x, y, z=0.0): return proj(*COVER_CAM, (x, y, z))
RH = stp(ROUND_X, COVER_Y)      # round hole on screen (x, y, px/m)
SH = stp(SQUARE_X, COVER_Y)
CC = cvp(0, 0)                   # close-up cover centre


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

def person(stage, kind, x, expr='neutral', pose='stand', talk=False, t=0.0, flip=False, prop=None, h=CH, feet=FEET, seed=0):
    c = chars.draw(kind, expr, pose, mouth_open=talking(t) if talk else 0, blink=blink(t, seed), phase=t, height=h, flip=flip, prop=prop)
    put_c(stage, c, x, feet)
    return c

HERO, RIVAL, BOSS = 'welder', 'rival', 'boss'
HX_, RX_, BX_ = 215, 870, 540

# ---------- cover sprites ----------
def cover_spr(kind): return img(SP + 'cover_%s.png' % kind)

def flying_cover(stage, kind, cx, cy, pp, ang, spin=0.0, scale=1.0):
    """draw a cover sprite whose top-down image is tilted by `ang` (radians) around the screen-horizontal axis.
    pp = pixels per metre at that depth. Base view elevation ~30 deg."""
    im = cover_spr(kind)
    s = pp / CPPM * scale
    vy = math.sin(0.52 + ang)
    w = max(4, int(im.width * s)); h = max(6, int(im.height * s * abs(vy)))
    sp_ = im.resize((w, h), Image.BILINEAR)
    if vy < 0:
        sp_ = sp_.transpose(Image.FLIP_TOP_BOTTOM)
        sp_ = Image.blend(Image.new('RGBA', sp_.size, (0, 0, 0, 0)), sp_, 1.0)
    # edge thickness (dark iron rim) under the face
    th = max(4, int(0.06 * pp * scale * abs(math.cos(0.52 + ang)) + 4))
    rim = Image.new('RGBA', (w, h + th), (0, 0, 0, 0))
    d = ImageDraw.Draw(rim)
    if kind == 'round':
        d.ellipse([w * 0.08, th, w * 0.92, h + th - 1], fill=(35, 35, 38, 255))
    else:
        d.rectangle([w * 0.1, th, w * 0.9, h + th - 1], fill=(35, 35, 38, 255))
    rim.alpha_composite(sp_, (0, 0))
    if spin:
        rim = rim.rotate(spin, resample=Image.BICUBIC, expand=True)
    comp(stage, rim, cx - rim.width / 2, cy - rim.height / 2)

def truck_spr(): return img(SP + 'truck.png')

def put_truck(stage, xw, yw=COVER_Y, bounce=0.0):
    fx, fy, pp = stp(xw, yw)
    s = pp / TPPM
    im = truck_spr()
    im = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
    comp(stage, im, fx - 400 * s, fy - 360 * s - bounce)

# ---------- icons ----------
@lru_cache(maxsize=40)
def pizza_icon(s):
    def f(d, W2, H2, o):
        d.pieslice([W2 * 0.04, H2 * 0.04, W2 * 0.96, H2 * 0.96], 0, 360, fill=(235, 170, 70), outline=INKC, width=o)
        d.ellipse([W2 * 0.13, H2 * 0.13, W2 * 0.87, H2 * 0.87], fill=(225, 60, 40))
        rnd = random.Random(3)
        for k in range(7):
            a = rnd.uniform(0, 6.28); r = rnd.uniform(0.08, 0.27)
            x, y = W2 * (0.5 + math.cos(a) * r), H2 * (0.5 + math.sin(a) * r)
            d.ellipse([x - W2 * 0.06, y - W2 * 0.06, x + W2 * 0.06, y + W2 * 0.06], fill=(170, 30, 30), outline=INKC, width=o // 2)
        for k in range(6):
            a = rnd.uniform(0, 6.28); r = rnd.uniform(0.05, 0.3)
            x, y = W2 * (0.5 + math.cos(a) * r), H2 * (0.5 + math.sin(a) * r)
            d.ellipse([x - W2 * 0.05, y - W2 * 0.03, x + W2 * 0.05, y + W2 * 0.03], fill=(255, 235, 160))
        for k in range(4):
            a = k * math.pi / 4
            d.line([(W2 * (0.5 - math.cos(a) * 0.45), H2 * (0.5 - math.sin(a) * 0.45)),
                    (W2 * (0.5 + math.cos(a) * 0.45), H2 * (0.5 + math.sin(a) * 0.45))], fill=INKC, width=o // 2)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def cookie_icon(s):
    def f(d, W2, H2, o):
        d.ellipse([W2 * 0.04, H2 * 0.04, W2 * 0.96, H2 * 0.96], fill=(215, 160, 85), outline=INKC, width=o)
        rnd = random.Random(5)
        for k in range(9):
            a = rnd.uniform(0, 6.28); r = rnd.uniform(0.05, 0.33)
            x, y = W2 * (0.5 + math.cos(a) * r), H2 * (0.5 + math.sin(a) * r)
            d.ellipse([x - W2 * 0.055, y - W2 * 0.045, x + W2 * 0.055, y + W2 * 0.045], fill=(80, 45, 20))
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def coin_icon(s):
    def f(d, W2, H2, o):
        d.ellipse([W2 * 0.04, H2 * 0.04, W2 * 0.96, H2 * 0.96], fill=(245, 195, 40), outline=INKC, width=o)
        d.ellipse([W2 * 0.16, H2 * 0.16, W2 * 0.84, H2 * 0.84], outline=(200, 140, 10), width=o)
        fnt = ImageFont.truetype(FONTP, int(H2 * 0.45))
        d.text((W2 / 2, H2 / 2), '1', font=fnt, fill=(200, 140, 10), anchor='mm')
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def tile_icon(s):
    def f(d, W2, H2, o):
        d.rectangle([W2 * 0.06, H2 * 0.06, W2 * 0.94, H2 * 0.94], fill=(200, 205, 215), outline=INKC, width=o)
        d.line([(W2 * 0.5, H2 * 0.06), (W2 * 0.5, H2 * 0.94)], fill=INKC, width=o // 2)
        d.line([(W2 * 0.06, H2 * 0.5), (W2 * 0.94, H2 * 0.5)], fill=INKC, width=o // 2)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=20)
def clipboard_icon(s):
    def f(d, W2, H2, o):
        d.rounded_rectangle([W2 * 0.08, H2 * 0.08, W2 * 0.92, H2 * 0.97], radius=W2 * 0.06, fill=(160, 110, 60), outline=INKC, width=o)
        d.rectangle([W2 * 0.16, H2 * 0.18, W2 * 0.84, H2 * 0.92], fill=(252, 252, 248), outline=INKC, width=o // 2)
        d.rounded_rectangle([W2 * 0.34, H2 * 0.02, W2 * 0.66, H2 * 0.14], radius=W2 * 0.03, fill=(150, 150, 155), outline=INKC, width=o // 2)
        f1 = ImageFont.truetype(FONTP, int(H2 * 0.11)); f2 = ImageFont.truetype(FONTP, int(H2 * 0.2))
        d.text((W2 / 2, H2 * 0.3), 'ORDER', font=f1, fill=INKC, anchor='mm')
        d.text((W2 / 2, H2 * 0.5), '1000', font=f2, fill=(220, 40, 40), anchor='mm')
        d.ellipse([W2 * 0.36, H2 * 0.64, W2 * 0.64, H2 * 0.86], fill=(90, 90, 95), outline=INKC, width=o // 2)
    return icon(f, int(s * 0.8), int(s))

def dashed_circle(stage, cx, cy, rx, ry, frac, col=YEL, w=12):
    d = ImageDraw.Draw(stage)
    n = 48
    for k in range(int(n * frac)):
        if k % 2: continue
        a0 = 2 * math.pi * k / n - math.pi / 2; a1 = 2 * math.pi * (k + 1) / n - math.pi / 2
        p0 = (cx + math.cos(a0) * rx, cy + math.sin(a0) * ry); p1 = (cx + math.cos(a1) * rx, cy + math.sin(a1) * ry)
        d.line([p0, p1], fill=INKC, width=w + 8); d.line([p0, p1], fill=col, width=w)

def label_box(stage, txt, x, y, size, col, scale=1.0):
    bubble_text(stage, txt, x, y, size, color=col, scale=scale)

# ---------- top-down hole diagram ----------
def hole_diagram(stage, cx, cy, kind, s, t, bar_len=None, bar_ang=0.0, bar_drop=0.0, bar_ok=None, show_bar=True):
    """kind 'round' or 'square'; s = opening size in px (diameter / side). The lid, tipped on its edge, is seen from
    above as a thick bar of length bar_len."""
    d = ImageDraw.Draw(stage)
    lip = s * 0.11
    if kind == 'round':
        R2 = s / 2 + lip
        d.ellipse([cx - R2 - 26, cy - R2 - 26, cx + R2 + 26, cy + R2 + 26], fill=(70, 72, 76), outline=INKC, width=8)
        d.ellipse([cx - R2, cy - R2, cx + R2, cy + R2], fill=(120, 122, 128), outline=INKC, width=6)
        d.ellipse([cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2], fill=(5, 5, 8), outline=INKC, width=6)
    else:
        R2 = s / 2 + lip
        d.rectangle([cx - R2 - 26, cy - R2 - 26, cx + R2 + 26, cy + R2 + 26], fill=(70, 72, 76), outline=INKC, width=8)
        d.rectangle([cx - R2, cy - R2, cx + R2, cy + R2], fill=(120, 122, 128), outline=INKC, width=6)
        d.rectangle([cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2], fill=(5, 5, 8), outline=INKC, width=6)
    if show_bar and bar_len:
        k = 1 - bar_drop
        L = bar_len * (1 - 0.35 * bar_drop)
        th = 46 * (1 - 0.4 * bar_drop)
        ca, sa = math.cos(bar_ang), math.sin(bar_ang)
        p0 = (cx - ca * L / 2, cy - sa * L / 2); p1 = (cx + ca * L / 2, cy + sa * L / 2)
        g = int(lerp(150, 25, bar_drop))
        d.line([p0, p1], fill=INKC, width=int(th + 12))
        d.line([p0, p1], fill=(g, g, g + 6), width=int(th))
        if bar_ok is not None:
            col = GRN if bar_ok else RED
            for p in (p0, p1):
                d.ellipse([p[0] - 20, p[1] - 20, p[0] + 20, p[1] + 20], fill=col, outline=INKC, width=5)

# =============== SCENES ===============
def sc_hook(t, d, T):
    bg = img(R + 'cover_close.png').copy()
    cx, cy, pp = CC
    tp = word_t('hook', 'PERFECTLY') - 0.1
    if t > tp:
        dashed_circle(bg, cx, cy, RC * pp * 1.08, RC * pp * 0.62, min(1, (t - tp) / 0.6))
    z = lerp(1.0, 1.07, ease(t / d))
    fr = zoom(bg, z, cx, cy - 80)
    if t < 2.0:
        bubble_text(fr, 'WHY ARE THESE', 540, 230, 100, color=(255, 255, 255), rot=-3)
        bubble_text(fr, 'ROUND?', 540, 380, 190, color=YEL, rot=-3)
    else:
        inset(fr, HERO, 'happy', talking(t), False, W - 350, 160, 290)
    return fr

def street_people(bg, t, hero=('happy', 'stand'), rival=('smug', 'stand'), boss=None, htalk=False, rtalk=False, btalk=False,
                  hprop=None, rprop=None):
    if boss:
        person(bg, BOSS, BX_, boss[0], boss[1], talk=btalk, t=t, seed=5, h=490)
    person(bg, HERO, HX_, hero[0], hero[1], talk=htalk, t=t, prop=hprop)
    person(bg, RIVAL, RX_, rival[0], rival[1], talk=rtalk, t=t, flip=True, seed=3, prop=rprop)

def sc_mock(t, d, T):
    bg = img(R + 'street_covers.png').copy()
    tr = word_t('mock', 'ROUND') - 0.1
    tz = word_t('mock', 'PIZZA') - 0.1
    street_people(bg, t, hero=('happy' if t < tz else 'worried', 'point'),
                  rival=('laugh' if t < tr else 'smug', 'laugh' if t < tr else 'point'), rtalk=t > tr)
    rx, ry, pp = RH
    ring(bg, rx, ry - 4, RC * pp * 1.3, t, col=YEL)
    fr = zoom(bg, 1.12, 540, 1150)
    if t < tr:
        bubble_text(fr, 'PFFT!', 700, 520, 130, color=(255, 255, 255), rot=6, scale=pop_in(t, 0.2))
    else:
        bubble_text(fr, 'ROUND?', 640, 470, 120, color=(255, 255, 255), rot=-4, scale=pop_in(t, tr))
        if t > tz:
            bubble_text(fr, 'A PIZZA?!', 640, 620, 120, color=YEL, rot=-4, scale=pop_in(t, tz))
            put_icon(fr, pizza_icon(int(230 * pop_in(t, tz + 0.1)) + 4), 300, 520, math.sin(t * 6) * 10)
    return fr

def sc_stakes(t, d, T):
    bg = img(R + 'street_covers.png').copy()
    tl = word_t('stakes', 'LOSER') - 0.1
    street_people(bg, t, hero=('happy' if t < tl else 'squint', 'stand'), rival=('smug', 'hips'),
                  boss=('neutral', 'point' if t < tl else 'hips'), btalk=True)
    fr = zoom(bg, 1.08, 540, 1200)
    if t < tl:
        bubble_text(fr, 'THE BOSS PICKS', 540, 380, 90, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.1))
        bubble_text(fr, 'ONE DESIGN', 540, 510, 120, color=YEL, rot=-3, scale=pop_in(t, 0.5))
        if t > 1.2:
            bubble_text(fr, 'FOR THE WHOLE CITY', 540, 640, 70, color=(255, 255, 255), rot=-3, scale=pop_in(t, 1.2))
    else:
        bubble_text(fr, 'LOSER =', 540, 380, 110, color=RED, rot=4, scale=pop_in(t, tl))
        bubble_text(fr, 'SEWER CLEANER', 540, 520, 100, color=(150, 255, 120), rot=4, scale=pop_in(t, tl + 0.3))
        put_icon(fr, bucket_icon(int(230 * pop_in(t, tl + 0.5)) + 4), 540, 740, math.sin(t * 5) * 6)
    return fr

def sc_tile(t, d, T):
    bg = img(R + 'street_covers.png').copy()
    ty = word_t('tile', 'YOURS') - 0.1
    street_people(bg, t, hero=('happy' if t < ty else 'worried', 'stand'), rival=('smug', 'point' if t < ty else 'laugh'),
                  rtalk=True)
    sx, sy, pp = SH; rx, ry, _ = RH
    if t < ty:
        ring(bg, sx, sy - 4, SQ * pp * 0.95, t, col=GRN)
    else:
        ring(bg, rx, ry - 4, RC * pp * 1.3, t, col=RED)
    fr = zoom(bg, 1.12, 540, 1150)
    if t < ty:
        bubble_text(fr, 'NEAT LIKE A TILE', 540, 470, 85, color=GRN, rot=-3, scale=pop_in(t, 0.2))
        put_icon(fr, tile_icon(int(200 * pop_in(t, 0.4)) + 4), 820, 660, math.sin(t * 4) * 5)
    else:
        bubble_text(fr, 'A COOKIE!', 540, 470, 130, color=(255, 170, 80), rot=4, scale=pop_in(t, ty))
        put_icon(fr, cookie_icon(int(200 * pop_in(t, ty + 0.2)) + 4), 250, 640, math.sin(t * 6) * 10)
        tl = word_t('tile', 'LOSER') - 0.1
        if t > tl:
            bubble_text(fr, 'LOSER!', 640, 700, 110, color=RED, rot=-6, scale=pop_in(t, tl))
    return fr

def sc_question(t, d, T):
    bg = img(R + 'cover_close.png').copy()
    cx, cy, pp = CC
    tg = word_t('question', 'GUESS') - 0.1
    z = lerp(1.05, 1.3, ease(t / d))
    fr = zoom(bg, z, cx, cy - 60)
    bubble_text(fr, '?', 880 + math.sin(t * 5) * 6, 520, 260, color=YEL, rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * min(1, t * 4))
    bubble_text(fr, 'WHY ROUND?', 500, 260, 130, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.2))
    if t > tg:
        bubble_text(fr, 'GUESS WHY!', 540, 1250, 120, color=YEL, rot=3, scale=pop_in(t, tg))
    return fr

# truck timeline (seconds inside the truck scene)
def truck_x(t, ts):
    return lerp(-15.0, 15.0, (t - ts) / 2.4)

def launch_times(ts):
    # time when the truck's front wheel (local x=+3) reaches each cover
    def when(xc): return ts + (xc - 3.0 + 15.0) / 30.0 * 2.4
    return when(ROUND_X) + 0.15, when(SQUARE_X) + 0.15

def cover_flight(u):
    """u = seconds since launch. returns (height m, tilt angle, spin deg)"""
    hgt = 4.2 * (1 - math.exp(-u * 3.0))
    return hgt, u * 7.5, math.sin(u * 3) * 25

def sc_truck(t, d, T):
    ts = word_t('truck', 'GARBAGE') - 0.5
    lr, ls = launch_times(ts)
    bg = img(R + ('street_covers.png' if t < lr else ('street_round.png' if False else 'street_holes.png'))).copy()
    if lr <= t < ls:
        bg = img(R + 'street_holes.png').copy()
        # square cover still sits in its hole: paste the covered-street pixels of that region back
        sx, sy, pp = SH
        box_ = (int(sx - SQ * pp), int(sy - SQ * pp * 0.6), int(sx + SQ * pp), int(sy + SQ * pp * 0.6))
        bg.paste(img(R + 'street_covers.png').crop(box_), box_[:2])
    bnc = 0
    xt = truck_x(t, ts)
    if -16 < xt < 16:
        put_truck(bg, xt, bounce=14 if (0 < t - lr < 0.25 or 0 < t - ls < 0.25) else 0)
    for nm, lt, (hx, hy, pp) in (('round', lr, RH), ('square', ls, SH)):
        if t >= lt:
            hgt, ang, spin = cover_flight(t - lt)
            _, yy, _ = stp(ROUND_X if nm == 'round' else SQUARE_X, COVER_Y, hgt)
            flying_cover(bg, nm, hx, yy, pp, ang, spin)
    fr = zoom(bg, 1.15, 540, 900)
    if t < ts + 0.4:
        bubble_text(fr, 'TEST DAY!', 540, 360, 150, color=YEL, rot=-4, scale=pop_in(t, 0.1))
    for lt in (lr, ls):
        if 0 < t - lt < 0.6:
            bubble_text(fr, 'BANG!', 540, 420, 160, color=(255, 120, 40), rot=6, scale=min(1, 0.4 + (t - lt) * 5))
            fr = shake(fr, 10, T)
    tf = word_t('truck', 'FLIP') - 0.1
    if t > tf:
        bubble_text(fr, 'FLIP!', 300, 300, 110, color=(255, 255, 255), rot=-8, scale=pop_in(t, tf))
        bubble_text(fr, 'SPIN!', 780, 300, 110, color=(255, 255, 255), rot=8, scale=pop_in(t, tf + 0.4))
    return fr

def sc_reason(t, d, T):
    tc = word_t('reason', 'CIRCLE') - 0.1
    tcoin = word_t('reason', 'COIN') - 0.1
    tn = word_t('reason', 'NEVER') - 0.1
    if t < tc:
        # round lid falls back and lands flat on its lip
        hx, hy, pp = RH
        tland = min(1.1, tc - 0.4)
        u = min(1, t / tland)
        if u < 1:
            bg = img(R + 'street_holes.png').copy()
            hgt = 2.2 * (1 - u * u)
            ang = lerp(7.5 * 2.6, 2 * math.pi * 3, ease(u))
            _, yy, _ = stp(ROUND_X, COVER_Y, hgt)
            flying_cover(bg, 'round', hx, yy, pp, ang, lerp(20, 0, u))
        else:
            bg = img(R + 'street_round.png').copy()
            sx, sy, _ = SH
            # keep the square hole dark/covered region neutral: it is offscreen at this zoom
        fr = zoom(bg, 1.6, hx + 150, hy - 200)
        if u >= 1:
            bubble_text(fr, 'CLUNK!', 540, 500, 150, color=GRN, rot=-5, scale=min(1, 0.4 + (t - tland) * 5))
            bubble_text(fr, 'FLAT ON ITS LIP', 540, 720, 90, color=(255, 255, 255), rot=3, scale=pop_in(t, tland + 0.2))
            if t - tland < 0.3: fr = shake(fr, 10, T)
        return fr
    bg = blur_img('cover_close.png').copy()
    u = t - tc
    s = 440
    ang = u * 1.6
    hole_diagram(bg, 540, 820, 'round', s, t, bar_len=s * 1.22 + 22, bar_ang=ang, bar_ok=True)
    # width arrows: always the same
    bubble_text(bg, 'SAME WIDTH', 540, 300, 110, color=YEL, rot=-3, scale=pop_in(u, 0.05))
    bubble_text(bg, 'EVERY WAY!', 540, 420, 90, color=(255, 255, 255), rot=-3, scale=pop_in(u, 0.5))
    if t > tcoin:
        put_icon(bg, coin_icon(int(190 * pop_in(t, tcoin)) + 4), 870, 560, (t - tcoin) * 200)
    if t > tn:
        bubble_text(bg, "CAN'T FALL IN!", 540, 1240, 100, color=GRN, rot=3, scale=pop_in(t, tn))
    return bg

def sc_square(t, d, T):
    bg = blur_img('street_holes.png').copy()
    tw = word_t('square', 'WIDER') - 0.1
    tt = word_t('square', 'TILT') - 0.1
    ts_ = word_t('square', 'SLIPS') - 0.1
    tc = word_t('square', 'CLANG') - 0.15
    s = 420
    cx, cy = 540, 820
    ang = 0.0; drop = 0.0; show = t > tt
    if t > tt:
        ang = lerp(0, math.pi / 4, ease((t - tt) / 0.6))
    if t > ts_:
        drop = ease(min(1, (t - ts_) / max(0.3, tc - ts_)))
    hole_diagram(bg, cx, cy, 'square', s, t, bar_len=s * 1.12, bar_ang=ang, bar_drop=drop, show_bar=show,
                 bar_ok=None if not show else (ang < 0.7))
    if t < tt:
        # side vs diagonal
        h = s / 2
        arrow(bg, (cx - h, cy + h + 70), (cx + h, cy + h + 70), col=(255, 255, 255), w=12, head=34)
        arrow(bg, (cx + h, cy + h + 70), (cx - h, cy + h + 70), col=(255, 255, 255), w=12, head=34)
        bubble_text(bg, 'SIDE', cx, cy + h + 150, 70, color=(255, 255, 255))
        if t > tw:
            k = ease(min(1, (t - tw) / 0.4))
            p1 = (cx - h + 10 + (2 * h - 20) * k, cy - h + 10 + (2 * h - 20) * k)
            arrow(bg, (cx - h + 10, cy - h + 10), p1, col=RED, w=16, head=44)
            bubble_text(bg, 'WIDER!', cx + 80, cy - h - 90, 110, color=RED, rot=-4, scale=pop_in(t, tw))
    else:
        bubble_text(bg, 'TILT IT...', 540, 300, 110, color=(255, 255, 255), rot=-3, scale=pop_in(t, tt))
        if t > ts_:
            bubble_text(bg, 'IT FITS!', 540, 1250, 110, color=RED, rot=3, scale=pop_in(t, ts_))
    if t > tc:
        bubble_text(bg, 'CLANG!', 540, 560, 190, color=(255, 120, 40), rot=-6, scale=min(1, 0.4 + (t - tc) * 5))
        if t - tc < 0.35: bg = shake(bg, 12, T)
    return bg

def sc_fall(t, d, T):
    bg = img(R + 'street_round.png').copy()
    tsl = word_t('fall', 'SLIPS') - 0.1
    tsp = word_t('fall', 'SPLASH') - 0.1
    tdu = word_t('fall', 'SEWER') - 0.1
    hx, hy, pp = SH
    # hero + boss laugh on the near sidewalk
    person(bg, BOSS, 620, 'laugh' if t > tsp else 'neutral', 'laugh' if t > tsp else 'hips', t=t, seed=5, h=490)
    person(bg, HERO, 380, 'laugh' if t > tsp else 'happy', 'laugh' if t > tsp else 'stand', t=t)
    # rival at the open square hole (drawn at hole depth)
    rh = int(1.9 * pp)
    layer = Image.new('RGBA', bg.size, (0, 0, 0, 0))
    if t < tsl:
        c = chars.draw(RIVAL, 'squint', 'stand', blink=blink(t, 3), phase=t, height=rh, flip=True)
        paste_rot(layer, c, (c.width / 2, c.height), (hx + 0.7 * pp, hy + 4), min(22, t * 25))
    else:
        u = ease(min(1, (t - tsl) / 0.6))
        c = chars.draw(RIVAL, 'shock', 'arms_up', blink=False, phase=t, height=rh, flip=True)
        x = lerp(hx + 0.7 * pp, hx, min(1, u * 2)); y = lerp(hy + 4, hy + 30 + rh * 1.15, u)
        paste_rot(layer, c, (c.width / 2, c.height), (x, y), lerp(22, 0, min(1, u * 2)))
        # the near edge of the hole hides whatever has sunk below street level
        m = Image.new('L', bg.size, 255)
        ImageDraw.Draw(m).rectangle([0, hy + SQ * pp * 0.27, W, H], fill=0)
        layer.putalpha(Image.composite(layer.getchannel('A'), Image.new('L', bg.size, 0), m))
    bg.alpha_composite(layer)
    if t > tsp:
        dd = ImageDraw.Draw(bg)
        rnd = random.Random(2)
        u = t - tsp
        for i in range(14):
            a = rnd.uniform(-2.6, -0.5); v = rnd.uniform(250, 520)
            x = hx + math.cos(a) * v * u; y = hy - 10 + math.sin(a) * v * u + 900 * u * u
            if u < 1.2: drop(dd, x, y, 14)
    fr = zoom(bg, 1.25, 700, 1280)
    if t > tsp:
        bubble_text(fr, 'SPLASH!', 560, 430, 170, color=(120, 200, 255), rot=-6, scale=min(1, 0.4 + (t - tsp) * 5))
        if t - tsp < 0.35: fr = shake(fr, 12, T)
    if t > tdu:
        bubble_text(fr, 'SEWER DUTY!', 540, 620, 100, color=YEL, rot=4, scale=pop_in(t, tdu))
    return fr

def sc_loop(t, d, T):
    bg = img(R + 'street_round.png').copy()
    tt = word_t('loop', 'THOUSAND') - 0.1
    person(bg, BOSS, 760, 'happy', 'stand', talk=True, t=t, seed=5, h=490)
    person(bg, HERO, 330, 'happy', 'stand' if t < tt else 'arms_up', t=t)
    put_icon(bg, clipboard_icon(int(230 * pop_in(t, 0.2, 4)) + 4), 560, 1180, math.sin(t * 4) * 5)
    fr = zoom(bg, lerp(1.15, 1.3, ease(t / d)), 520, 1250)
    if t > tt:
        bubble_text(fr, 'x1000!', 540, 560, 170, color=YEL, rot=-5, scale=pop_in(t, tt))
    return fr

SCENES = [('hook', sc_hook), ('mock', sc_mock), ('stakes', sc_stakes), ('tile', sc_tile), ('question', sc_question),
          ('truck', sc_truck), ('reason', sc_reason), ('square', sc_square), ('fall', sc_fall), ('loop', sc_loop)]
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
