import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep013')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep013/'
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



KEY = {'BULLDOZER', 'NO', 'WHEELS', 'BELTS', 'PANTS', 'SWAMP', 'STUCK', 'FUEL', 'GIANT-WHEELED', 'NEVER', 'SLOWPOKE',
       'WHY', 'GUESS', 'DITCH', 'MUD', 'SINK', 'SPIN', 'TRACKS', 'SPREAD', 'WEIGHT', 'LONG', 'SNOWSHOES', 'SOFTER',
       'CAR', 'TIRE', 'SWAMP', 'CHIN', 'PLOP', 'TEN', 'ROLLS'}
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


# =============== EPISODE 013 HELPERS ===============
SITE_CAM = ((0.0, -27.0, 3.4), (0.0, 0.0, 1.9), 30)
SPPM = 150
HERO, RIVAL, BOSS = 'roadie', 'rival', 'boss'
DOZ_Y, LOAD_Y = -1.5, 1.5          # depth lanes (dozer passes in front)
MUD_X = 1.0

def sp(x, y, z=0.0): return proj(*SITE_CAM, (x, y, z))

# sprite anchors: sprite px of world x=0 at ground; cab window centres
SPR = {'dozer': dict(ox=600, gy=630, cab=(450, 270)), 'loader': dict(ox=750, gy=730, cab=(735, 280))}

def put_vehicle(stage, kind, xw, yw, sink=0.0, bounce=0.0, tilt=0.0, driver=None, dexpr='happy', t=0.0, talk=False,
                mud_mask=False):
    """draw a side-view vehicle sprite with its ground point at world (xw, yw); sink in metres below the surface."""
    fx, fy, pp = sp(xw, yw)
    s = pp / SPPM
    a = SPR[kind]
    im = img(SP + kind + '.png')
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    if driver:
        hh = int(1.3 * pp)
        hd = chars.head(driver, dexpr, talking(t) if talk else 0, blink(t, 2), height=hh, flip=(kind == 'loader'))
        cx = fx + (a['cab'][0] - a['ox']) * s; cy = fy + (a['cab'][1] - a['gy']) * s + sink * pp - bounce
        comp(lay, hd, cx - hd.width / 2, cy - hd.height * 0.55)
    sim = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
    if tilt: sim = sim.rotate(tilt, resample=Image.BICUBIC, expand=False)
    # sprite over the head so the cab frame overlaps; then re-add head inside the window region only
    lay2 = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    comp(lay2, sim, fx - a['ox'] * s, fy - a['gy'] * s + sink * pp - bounce)
    lay.alpha_composite(lay2) if not driver else None
    if driver:
        # head sits in the glass: draw sprite first, head on top, clipped to the cab glass box
        base = lay2
        cx = fx + (a['cab'][0] - a['ox']) * s; cy = fy + (a['cab'][1] - a['gy']) * s + sink * pp - bounce
        gw, gh = 0.62 * pp, 0.5 * pp
        m = Image.new('L', (W, H), 0)
        ImageDraw.Draw(m).rectangle([cx - gw, cy - gh, cx + gw, cy + gh], fill=255)
        headl = Image.composite(lay, Image.new('RGBA', (W, H), (0, 0, 0, 0)), m)
        base.alpha_composite(headl)
        lay = base
    if mud_mask or sink > 0:
        m = Image.new('L', (W, H), 255)
        ImageDraw.Draw(m).rectangle([0, fy + 2, W, H], fill=0)
        lay.putalpha(Image.composite(lay.getchannel('A'), Image.new('L', (W, H), 0), m))
    stage.alpha_composite(lay)
    return fx, fy, pp, s

def mud_blobs(stage, x0, x1, y, pp, t, seed=1, n=9):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(n):
        x = rnd.uniform(x0, x1); r = rnd.uniform(0.25, 0.5) * pp
        r *= 1 + 0.08 * math.sin(t * 7 + i)
        d.ellipse([x - r * 1.4, y - r * 0.55, x + r * 1.4, y + r * 0.55], fill=MUDC, outline=INKC, width=4)

def mud_spray(stage, x, y, pp, t, seed=0, n=10, dirn=-1):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(n):
        ph = (t * 2.2 + i / n) % 1
        vx = dirn * rnd.uniform(1.5, 4.0) * pp; vy = -rnd.uniform(3, 6) * pp
        px = x + vx * ph * 0.5; py = y + vy * ph * 0.5 + 9 * pp * (ph * 0.5) ** 2 * 2
        r = rnd.uniform(0.08, 0.16) * pp
        d.ellipse([px - r, py - r, px + r, py + r], fill=MUDC, outline=INKC, width=3)

def dust(stage, x, y, pp, t, seed=0, n=6):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rnd = random.Random(seed)
    for i in range(n):
        ph = (t * 1.5 + i / n) % 1
        r = (0.3 + ph * 0.9) * pp
        px = x - ph * 2.5 * pp + rnd.uniform(-0.3, 0.3) * pp; py = y - 0.4 * pp - ph * 0.8 * pp
        d.ellipse([px - r, py - r, px + r, py + r], fill=(210, 185, 150, int(170 * (1 - ph))))
    stage.alpha_composite(ov)

# ---------- icons ----------
@lru_cache(maxsize=40)
def pants_icon(s):
    def f(d, W2, H2, o):
        pts = [(W2 * 0.18, H2 * 0.08), (W2 * 0.82, H2 * 0.08), (W2 * 0.92, H2 * 0.95), (W2 * 0.6, H2 * 0.95),
               (W2 * 0.5, H2 * 0.42), (W2 * 0.4, H2 * 0.95), (W2 * 0.08, H2 * 0.95)]
        d.polygon(pts, fill=(60, 110, 200), outline=INKC, width=o)
        d.rectangle([W2 * 0.18, H2 * 0.08, W2 * 0.82, H2 * 0.18], fill=(40, 80, 160), outline=INKC, width=o)
        d.rectangle([W2 * 0.45, H2 * 0.09, W2 * 0.55, H2 * 0.17], fill=(230, 200, 60), outline=INKC, width=o // 2)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def fuel_icon(s):
    def f(d, W2, H2, o):
        d.rounded_rectangle([W2 * 0.12, H2 * 0.2, W2 * 0.88, H2 * 0.96], radius=W2 * 0.08, fill=(220, 40, 40), outline=INKC, width=o)
        d.polygon([(W2 * 0.62, H2 * 0.2), (W2 * 0.7, H2 * 0.04), (W2 * 0.86, H2 * 0.04), (W2 * 0.88, H2 * 0.2)], fill=(200, 200, 205), outline=INKC)
        d.rounded_rectangle([W2 * 0.18, H2 * 0.06, W2 * 0.5, H2 * 0.2], radius=W2 * 0.04, outline=INKC, width=o)
        d.line([(W2 * 0.25, H2 * 0.4), (W2 * 0.75, H2 * 0.85)], fill=INKC, width=o)
        d.line([(W2 * 0.75, H2 * 0.4), (W2 * 0.25, H2 * 0.85)], fill=INKC, width=o)
        fnt = ImageFont.truetype(FONTP, int(H2 * 0.16))
        d.text((W2 / 2, H2 * 0.3), '$$$', font=fnt, fill=(255, 230, 60), anchor='mm', stroke_width=3, stroke_fill=INKC)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def snowshoe_icon(s):
    def f(d, W2, H2, o):
        d.ellipse([W2 * 0.22, H2 * 0.04, W2 * 0.78, H2 * 0.96], fill=(170, 120, 70), outline=INKC, width=o)
        d.ellipse([W2 * 0.3, H2 * 0.12, W2 * 0.7, H2 * 0.88], fill=(250, 250, 255), outline=INKC, width=o // 2)
        for k in range(1, 7):
            y = H2 * (0.12 + k * 0.76 / 7)
            d.line([(W2 * 0.3, y), (W2 * 0.7, y)], fill=(120, 90, 60), width=o // 2)
        for k in range(1, 4):
            x = W2 * (0.3 + k * 0.1)
            d.line([(x, H2 * 0.14), (x, H2 * 0.86)], fill=(120, 90, 60), width=o // 2)
        d.rounded_rectangle([W2 * 0.36, H2 * 0.34, W2 * 0.64, H2 * 0.56], radius=W2 * 0.05, fill=(60, 60, 70), outline=INKC, width=o // 2)
    return icon(f, int(s * 0.6), int(s))

@lru_cache(maxsize=40)
def tire_icon(s):
    def f(d, W2, H2, o):
        d.ellipse([W2 * 0.04, H2 * 0.04, W2 * 0.96, H2 * 0.96], fill=(30, 30, 32), outline=INKC, width=o)
        for k in range(16):
            a = 2 * math.pi * k / 16
            x, y = W2 * (0.5 + math.cos(a) * 0.43), H2 * (0.5 + math.sin(a) * 0.43)
            d.ellipse([x - W2 * 0.04, y - W2 * 0.04, x + W2 * 0.04, y + W2 * 0.04], fill=(70, 70, 75))
        d.ellipse([W2 * 0.27, H2 * 0.27, W2 * 0.73, H2 * 0.73], fill=(200, 200, 205), outline=INKC, width=o)
        d.ellipse([W2 * 0.43, H2 * 0.43, W2 * 0.57, H2 * 0.57], fill=(120, 120, 125), outline=INKC, width=o // 2)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=20)
def clipboard_icon(s):
    def f(d, W2, H2, o):
        d.rounded_rectangle([W2 * 0.08, H2 * 0.08, W2 * 0.92, H2 * 0.97], radius=W2 * 0.06, fill=(160, 110, 60), outline=INKC, width=o)
        d.rectangle([W2 * 0.16, H2 * 0.18, W2 * 0.84, H2 * 0.92], fill=(252, 252, 248), outline=INKC, width=o // 2)
        d.rounded_rectangle([W2 * 0.34, H2 * 0.02, W2 * 0.66, H2 * 0.14], radius=W2 * 0.03, fill=(150, 150, 155), outline=INKC, width=o // 2)
        f1 = ImageFont.truetype(FONTP, int(H2 * 0.11)); f2 = ImageFont.truetype(FONTP, int(H2 * 0.22))
        d.text((W2 / 2, H2 * 0.3), 'ORDER', font=f1, fill=INKC, anchor='mm')
        d.text((W2 / 2, H2 * 0.52), 'x10', font=f2, fill=(220, 40, 40), anchor='mm')
        d.text((W2 / 2, H2 * 0.75), 'TRACKS', font=f1, fill=INKC, anchor='mm')
    return icon(f, int(s * 0.8), int(s))

# ---------- reason diagram ----------
def soil_panel(stage, cx, cy, kind, u, label, good):
    """side view of soft ground (block top at cy): a wheel sinks deep, a track barely sinks. Object drawn first,
    ground drawn over it, so the sunk part is hidden."""
    d = ImageDraw.Draw(stage)
    w2 = 330
    if kind == 'wheel':
        r = 115; depth = 105 * u
        wy = cy - r + depth
        d.ellipse([cx - r, wy - r, cx + r, wy + r], fill=(30, 30, 32), outline=INKC, width=8)
        d.ellipse([cx - r * 0.5, wy - r * 0.5, cx + r * 0.5, wy + r * 0.5], fill=(240, 200, 60), outline=INKC, width=6)
        arrow(stage, (cx, wy - r - 190), (cx, wy - r - 8), col=RED, w=34, head=74)
    else:
        th = 110; half = 250; depth = 12 * u
        y0 = cy - th + depth
        d.rounded_rectangle([cx - half, y0, cx + half, y0 + th], radius=th / 2, fill=(40, 40, 44), outline=INKC, width=8)
        for k in range(9):
            x = cx - half + th / 2 + k * (2 * half - th) / 8
            d.ellipse([x - 22, y0 + th / 2 - 22, x + 22, y0 + th / 2 + 22], fill=(150, 150, 155), outline=INKC, width=5)
        for k in range(5):
            x = cx - half + 40 + k * (2 * half - 80) / 4
            arrow(stage, (x, y0 - 120), (x, y0 - 10), col=GRN, w=12, head=34)
    d.rectangle([cx - w2, cy, cx + w2, cy + 160], fill=(110, 70, 35), outline=INKC, width=7)
    rnd = random.Random(1 if kind == 'wheel' else 2)
    for k in range(10):
        x = rnd.uniform(cx - w2 + 30, cx + w2 - 30); y = rnd.uniform(cy + 25, cy + 140)
        d.ellipse([x - 16, y - 7, x + 16, y + 7], fill=(80, 50, 25))
    bubble_text(stage, label, cx - 175, cy + 80, 56, color=(255, 255, 255))
    if u > 0.6:
        bubble_text(stage, 'SINKS!' if not good else 'STAYS UP!', cx + 150, cy + 80, 56, color=GRN if good else RED,
                    rot=-4 if good else 4, scale=min(1, (u - 0.6) * 5))

# =============== SCENES ===============
def sc_hook(t, d, T):
    bg = img(R + 'track_close.png').copy()
    tb = word_t('hook', 'BELTS') - 0.1
    z = lerp(1.0, 1.08, ease(t / d))
    fr = zoom(bg, z, 520, 1150)
    if t < 2.0:
        bubble_text(fr, 'WHY NO', 540, 260, 140, color=(255, 255, 255), rot=-3)
        bubble_text(fr, 'WHEELS?', 540, 430, 200, color=YEL, rot=-3)
    else:
        inset(fr, HERO, 'happy', talking(t), blink(t), 40, 160, 290)
    if t > tb:
        k = pop_in(t, tb, 4)
        arrow(fr, (900, 780), (lerp(900, 760, k), lerp(780, 1060, k)), col=YEL, w=22, head=60)
        bubble_text(fr, 'METAL BELTS!', 640, 700, 100, color=YEL, rot=4, scale=pop_in(t, tb))
    return fr

def site_people(bg, t, hero=('happy', 'stand'), rival=('smug', 'stand'), boss=None, htalk=False, rtalk=False, btalk=False):
    if boss:
        person(bg, BOSS, 540, boss[0], boss[1], talk=btalk, t=t, seed=5, h=490)
    person(bg, HERO, 215, hero[0], hero[1], talk=htalk, t=t)
    person(bg, RIVAL, 870, rival[0], rival[1], talk=rtalk, t=t, flip=True, seed=3)

def parked(bg):
    put_vehicle(bg, 'loader', -2.2, LOAD_Y)
    put_vehicle(bg, 'dozer', -5.6, DOZ_Y)

def sc_mock(t, d, T):
    bg = img(R + 'site.png').copy()
    parked(bg)
    tb = word_t('mock', 'BELTS') - 0.1
    tp = word_t('mock', 'PANTS') - 0.1
    site_people(bg, t, hero=('happy' if t < tp else 'worried', 'point'),
                rival=('laugh' if t < tb else 'smug', 'laugh' if t < tb or t > tp else 'point'), rtalk=t > tb)
    fr = zoom(bg, 1.08, 540, 1200)
    if t < tb:
        bubble_text(fr, 'HA HA HA!', 640, 420, 130, color=(255, 255, 255), rot=6, scale=pop_in(t, 0.15))
    else:
        bubble_text(fr, 'BELTS?', 640, 380, 130, color=(255, 255, 255), rot=-4, scale=pop_in(t, tb))
        if t > tp:
            bubble_text(fr, 'LOST ITS PANTS?!', 540, 540, 95, color=YEL, rot=-4, scale=pop_in(t, tp))
            put_icon(fr, pants_icon(int(210 * pop_in(t, tp + 0.1)) + 4), 300, 760, math.sin(t * 6) * 10)
    return fr

def sc_stakes(t, d, T):
    bg = img(R + 'site.png').copy()
    parked(bg)
    ts = word_t('stakes', 'WHOEVER') - 0.1
    site_people(bg, t, hero=('happy' if t < ts else 'squint', 'stand'), rival=('smug', 'hips'),
                boss=('neutral', 'point' if t < ts else 'hips'), btalk=True)
    fr = zoom(bg, 1.08, 540, 1200)
    if t < ts:
        bubble_text(fr, 'BUILD A ROAD', 540, 330, 100, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.1))
        bubble_text(fr, 'THROUGH THE SWAMP', 520, 450, 80, color=YEL, rot=-3, scale=pop_in(t, 0.6))
        sx, sy, _ = sp(MUD_X + 2.7, 5.0, 2.2)
        arrow(fr, (800, 540), (800 + (sx * 1.08 - 800) * 0.0 + 120, 830), col=YEL, w=20, head=56)
    else:
        bubble_text(fr, 'GET STUCK =', 540, 360, 105, color=RED, rot=4, scale=pop_in(t, ts))
        bubble_text(fr, 'PAY ALL THE FUEL', 540, 490, 90, color=(255, 255, 255), rot=4, scale=pop_in(t, ts + 0.3))
        put_icon(fr, fuel_icon(int(220 * pop_in(t, ts + 0.5)) + 4), 540, 720, math.sin(t * 5) * 6)
    return fr

# vehicle timeline (absolute positions per scene)
LOAD_RACE = (-2.2, 0.9)   # loader x during race (start, end)
DOZ_RACE = (-5.6, -4.7)
LOAD_MUD_END = 3.5
DOZ_MUD = (-4.7, -3.4)

def sc_race(t, d, T):
    bg = img(R + 'site.png').copy()
    u = ease(min(1, t / (d * 0.9)))
    xl = lerp(*LOAD_RACE, u); xd = lerp(*DOZ_RACE, t / d)
    tn = word_t('race', 'SEE') - 0.1
    _, ly, lpp = sp(xl, LOAD_Y)
    dust(bg, sp(xl - 2.0, LOAD_Y)[0], ly, lpp, t, 1)
    put_vehicle(bg, 'loader', xl, LOAD_Y, bounce=abs(math.sin(t * 14)) * 4, driver=RIVAL,
                dexpr='laugh' if t < tn else 'smug', t=t, talk=t > tn)
    put_vehicle(bg, 'dozer', xd, DOZ_Y, bounce=abs(math.sin(t * 6)) * 2, driver=HERO, dexpr='neutral', t=t)
    fx = sp(lerp(xd, xl, 0.5), 0)[0]
    fr = zoom(bg, 1.7, fx, 1000)
    speed_lines(fr, t, (0, 750, 1080, 1250), n=8, dirn=-1)
    bubble_text(fr, 'VROOOM!', 700, 380, 130, color=(255, 140, 40), rot=-5, scale=pop_in(t, 0.2))
    if t > tn:
        bubble_text(fr, 'SEE YOU NEVER,', 540, 520, 85, color=(255, 255, 255), rot=4, scale=pop_in(t, tn))
        bubble_text(fr, 'SLOWPOKE!', 540, 630, 110, color=YEL, rot=4, scale=pop_in(t, tn + 0.3))
    return fr

def sc_question(t, d, T):
    bg = img(R + 'track_close.png').copy()
    tg = word_t('question', 'GUESS') - 0.1
    z = lerp(1.05, 1.3, ease(t / d))
    fr = zoom(bg, z, 520, 1150)
    bubble_text(fr, '?', 880 + math.sin(t * 5) * 6, 560, 260, color=YEL, rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * min(1, t * 4))
    bubble_text(fr, 'WHY DITCH', 500, 250, 120, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.2))
    bubble_text(fr, 'THE WHEELS?', 500, 380, 120, color=YEL, rot=-3, scale=pop_in(t, 0.4))
    if t > tg:
        bubble_text(fr, 'GUESS WHY!', 540, 1250, 120, color=YEL, rot=3, scale=pop_in(t, tg))
    return fr

def loader_sink(t_rel):
    """metres sunk after entering the mud"""
    return 0.95 * (1 - math.exp(-max(0, t_rel) * 1.3))

def sc_mud(t, d, T):
    bg = img(R + 'site.png').copy()
    tm = word_t('mud', 'MUD') - 0.3
    ts = word_t('mud', 'SINK') - 0.1
    u = ease(min(1, t / max(0.5, tm + 0.8)))
    xl = lerp(LOAD_RACE[1], LOAD_MUD_END, u)
    xd = lerp(*DOZ_MUD, t / d)
    sink = loader_sink(t - tm)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    fx, fy, pp, s = put_vehicle(lay, 'loader', xl, LOAD_Y, sink=sink, tilt=math.sin(t * 20) * 1.5 if t > tm else 0,
                                driver=RIVAL, dexpr='shock' if t > tm + 0.4 else 'laugh', t=t)
    base = img(R + 'site.png').copy()
    base.alpha_composite(lay)
    if t > tm:
        mud_blobs(base, fx - 3.6 * pp, fx + 3.8 * pp, fy, pp, t, 3, 10)
        for wx in (2.0, -1.9):
            mud_spray(base, sp(xl + wx, LOAD_Y)[0], fy, pp, t, seed=int(wx * 10) + 5, n=8)
    put_vehicle(base, 'dozer', xd, DOZ_Y, bounce=abs(math.sin(t * 6)) * 2, driver=HERO, dexpr='neutral', t=t)
    fr = zoom(base, 1.75, lerp(fx, sp(lerp(xd, xl, 0.5), 0)[0], 0.5), 1000)
    if t > tm:
        bubble_text(fr, 'SPLORCH!', 560, 380, 140, color=(200, 140, 80), rot=-6, scale=pop_in(t, tm))
        if t - tm < 0.4: fr = shake(fr, 10, T)
    if t > ts:
        bubble_text(fr, 'STUCK!', 540, 560, 160, color=RED, rot=5, scale=pop_in(t, ts))
    return fr

def sc_reason(t, d, T):
    bg = blur_img('site.png').copy()
    tw = word_t('reason', 'WEIGHT') - 0.1
    tsn = word_t('reason', 'SNOWSHOES') - 0.1
    tso = word_t('reason', 'SOFTER') - 0.1
    if t < tso:
        u = min(1, t / 1.0)
        bubble_text(bg, 'SAME WEIGHT', 540, 140, 105, color=YEL, rot=-3, scale=pop_in(t, 0.1))
        soil_panel(bg, 540, 620, 'wheel', u, 'WHEEL', False)
        soil_panel(bg, 540, 1150, 'track', u, 'TRACK', True)
        if tw < t < tsn:
            bubble_text(bg, 'WEIGHT SPREAD OUT', 540, 870, 72, color=GRN, rot=-3, scale=pop_in(t, tw))
        if t > tsn:
            bubble_text(bg, 'LIKE SNOWSHOES!', 540, 870, 76, color=(255, 255, 255), rot=-3, scale=pop_in(t, tsn))
            put_icon(bg, snowshoe_icon(int(200 * pop_in(t, tsn)) + 4), 925, 1010, math.sin(t * 4) * 8)
        return bg
    u = t - tso
    put_icon(bg, tire_icon(int(300 * pop_in(t, tso)) + 4), 300, 760, u * 40)
    put_icon(bg, img(SP + 'dozer.png').resize((420, 228), Image.LANCZOS), 760, 760)
    bubble_text(bg, 'CAR TIRE', 300, 980, 70, color=(255, 255, 255), scale=pop_in(t, tso))
    bubble_text(bg, '~30 PSI', 300, 1080, 90, color=RED, scale=pop_in(t, tso + 0.2))
    bubble_text(bg, 'BULLDOZER', 760, 980, 70, color=(255, 255, 255), scale=pop_in(t, tso + 0.3))
    bubble_text(bg, '~8-13 PSI', 760, 1080, 90, color=GRN, scale=pop_in(t, tso + 0.5))
    bubble_text(bg, 'PRESSES', 540, 330, 120, color=(255, 255, 255), rot=-3, scale=pop_in(t, tso))
    bubble_text(bg, 'SOFTER!', 540, 480, 170, color=GRN, rot=-3, scale=pop_in(t, tso + 0.2))
    return bg

def sc_float(t, d, T):
    tl = 0.0
    xd = lerp(DOZ_MUD[1], 7.5, ease(t / d))
    sink = loader_sink(3.0 + t)
    base = img(R + 'site.png').copy()
    fx, fy, pp, s = put_vehicle(base, 'loader', LOAD_MUD_END, LOAD_Y, sink=sink, driver=RIVAL, dexpr='angry', t=t)
    mud_blobs(base, fx - 3.6 * pp, fx + 3.8 * pp, fy, pp, t, 3, 10)
    dfx, dfy, dpp, _ = put_vehicle(base, 'dozer', xd, DOZ_Y, bounce=abs(math.sin(t * 8)) * 2, driver=HERO, dexpr='happy', t=t)
    fr = zoom(base, 1.6, lerp(dfx, fx, 0.5), 1000)
    bubble_text(fr, 'NO SINKING!', 540, 420, 130, color=GRN, rot=-4, scale=pop_in(t, 0.1))
    return fr

def sc_fall(t, d, T):
    tj = word_t('fall', 'JUMPS') - 0.1
    tsk = word_t('fall', 'SINKS') - 0.1
    tp = word_t('fall', 'PLOP') - 0.1
    sink = loader_sink(5.0 + t)
    base = img(R + 'site.png').copy()
    fx, fy, pp, s = put_vehicle(base, 'loader', LOAD_MUD_END, LOAD_Y, sink=sink,
                                driver=RIVAL if t < tj else None, dexpr='angry', t=t)
    mud_blobs(base, fx - 3.6 * pp, fx + 3.8 * pp, fy, pp, t, 3, 10)
    # rival in front of the loader at depth y = -0.5
    px, py, ppp = sp(LOAD_MUD_END + 1.6, -0.5)
    rh = int(2.6 * ppp)
    if t > tj:
        u = t - tj
        if t < tsk:
            # jump out of the cab, land in front of the bucket
            k = min(1, u / 0.5)
            x = lerp(fx, px, k); y = lerp(fy - 2.6 * pp, py, k) - math.sin(k * math.pi) * 1.2 * ppp
            sk = 0
            c = chars.draw(RIVAL, 'angry', 'arms_up' if k < 1 else 'hips', phase=t, height=rh, flip=True)
        else:
            x, y = px, py
            sk = min(1, (t - tsk) / 0.9) * 2.6 * 0.6     # metres down: chin level
            c = chars.draw(RIVAL, 'shock' if t < tp else 'worried', 'arms_up', blink=False, phase=t, height=rh, flip=True)
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        put_c(lay, c, x, y + sk * ppp)
        if sk > 0:
            m = Image.new('L', (W, H), 255)
            ImageDraw.Draw(m).rectangle([0, py + 4, W, H], fill=0)
            lay.putalpha(Image.composite(lay.getchannel('A'), Image.new('L', (W, H), 0), m))
        base.alpha_composite(lay)
        if sk > 0:
            mud_blobs(base, px - 0.9 * ppp, px + 0.9 * ppp, py + 4, ppp, t, 8, 5)
    if t > tp:
        dd = ImageDraw.Draw(base)
        rnd = random.Random(2)
        u = t - tp
        for i in range(12):
            a = rnd.uniform(-2.6, -0.5); v = rnd.uniform(200, 420)
            x = px + math.cos(a) * v * u; y = py - 10 + math.sin(a) * v * u + 900 * u * u
            if u < 1.0:
                r = 12; dd.ellipse([x - r, y - r, x + r, y + r], fill=MUDC, outline=INKC, width=3)
    fr = zoom(base, 2.0, (fx + px) / 2, 1000)
    if tj < t < tsk:
        bubble_text(fr, 'PUSH IT!', 540, 400, 120, color=(255, 255, 255), rot=-4, scale=pop_in(t, tj))
    if t > tsk:
        bubble_text(fr, 'UP TO HIS CHIN!', 540, 420, 95, color=YEL, rot=4, scale=pop_in(t, tsk))
    if t > tp:
        bubble_text(fr, 'PLOP!', 560, 600, 180, color=(200, 140, 80), rot=-6, scale=min(1, 0.4 + (t - tp) * 5))
        if t - tp < 0.3: fr = shake(fr, 10, T)
    return fr

def sc_loop(t, d, T):
    bg = img(R + 'site.png').copy()
    put_vehicle(bg, 'dozer', -2.0, DOZ_Y)
    tt = word_t('loop', 'TEN') - 0.1
    person(bg, BOSS, 760, 'happy', 'stand', talk=True, t=t, seed=5, h=490)
    person(bg, HERO, 330, 'happy', 'stand' if t < tt else 'arms_up', t=t)
    put_icon(bg, clipboard_icon(int(230 * pop_in(t, 0.2, 4)) + 4), 560, 1180, math.sin(t * 4) * 5)
    fr = zoom(bg, lerp(1.1, 1.25, ease(t / d)), 520, 1250)
    if t > tt:
        bubble_text(fr, 'x10!', 540, 560, 190, color=YEL, rot=-5, scale=pop_in(t, tt))
    return fr

SCENES = [('hook', sc_hook), ('mock', sc_mock), ('stakes', sc_stakes), ('race', sc_race), ('question', sc_question),
          ('mud', sc_mud), ('reason', sc_reason), ('float', sc_float), ('fall', sc_fall), ('loop', sc_loop)]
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
