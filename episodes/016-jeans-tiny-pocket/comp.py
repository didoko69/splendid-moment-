import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep016')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep016/'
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
    z = max(1.0, z)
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
            out.append((t, t + d, w.strip(',.!:').upper()))
            t += d
    return out
WORDS = word_times()
KEY = set()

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



KEY = set()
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




# =============== EPISODE 016 HELPERS ===============
KEY = {'TINY', 'POCKET', 'TWO', 'FINGERS', 'DREAMS', 'LOSER', 'SOCKS', 'FOREVER', 'GIANT', 'POCKETS', 'POTATOES', 'HAMMER',
       'CHICKEN', 'WHY', 'SMALL', 'GUESS', 'GLASS', 'WATCH', 'RUN', 'BOUNCES', 'SMASH', 'HUGS', 'TIGHT', "CAN'T", 'BREAK',
       'EGG', 'REAL', 'JOB', 'NO', 'CLUE', 'NOON', 'DYNAMITE', 'EVERY', 'JEANS'}
HERO, RIVAL, BOSS = 'tailor', 'tailor2', 'mineboss'
WHT = (255, 255, 255)
DEN = (52, 92, 165); DEN2 = (38, 70, 132); ORG = (255, 170, 50)
CLOSE_CAM = ((0.6, -30, 0.6), (0.0, 0.0, 0.0), 54)
SHOP_CAM = ((0.0, -5.4, 1.6), (0.0, 0.0, 1.05), 30)
DESK_X = (-0.95, 0.95)
SEAT_Y = 0.55
def cp(x, z, y=-0.2): return proj(*CLOSE_CAM, (x, y, z))
def op(p): return proj(*SHOP_CAM, p)
PPU = cp(0, 0)[2]
PK = cp(-1.0, -0.6)

@lru_cache(maxsize=60)
def watch_img(h, broken=False, noon=False):
    im = img(SP + ('watch_noon.png' if noon else 'watch.png'))
    im = im.crop(im.getbbox())
    s = h / im.height
    im = im.resize((max(1, int(im.width * s)), max(1, int(h))), Image.LANCZOS)
    if broken:
        d = ImageDraw.Draw(im); rnd = random.Random(3)
        cx, cy = im.width * 0.5, im.height - im.width * 0.5
        R = im.width * 0.42
        for k in range(9):
            a = k * 0.7 + rnd.uniform(-0.15, 0.15); p = (cx + R * 0.15, cy + R * 0.1)
            for j in range(1, 4):
                q = (cx + math.cos(a + rnd.uniform(-0.2, 0.2)) * R * j / 3, cy + math.sin(a + rnd.uniform(-0.2, 0.2)) * R * j / 3)
                d.line([p, q], fill=INKC, width=max(2, int(h / 60))); p = q
        d.polygon([(cx + R * 0.2, cy - R * 0.3), (cx + R * 0.75, cy - R * 0.5), (cx + R * 0.6, cy + R * 0.05)], fill=(40, 35, 35))
    return im

def close_frame(z, cx=None, cy=None, inner=None, front=None):
    bg = img(R + 'jeans_close.png').copy()
    if inner:
        inner(bg); bg.alpha_composite(img(R + 'pocket_front.png'))
    if front: front(bg)
    return zoom(bg, z, PK[0] if cx is None else cx, PK[1] if cy is None else cy)

def zpt(x, y, z, cx=None, cy=None):
    mx = PK[0] if cx is None else cx; my = PK[1] if cy is None else cy
    cw, ch = W / z, H / z
    x0 = min(max(mx - cw / 2, 0), W - cw); y0 = min(max(my - ch / 2, 0), H - ch)
    return (x - x0) * z, (y - y0) * z

def pocket_outline(fr, z, k, t):
    if k <= 0: return
    a = [(-3.75, -4.0), (-3.75, 1.55), (1.75, 1.55), (1.75, -2.7)]
    pts = [zpt(*cp(*p)[:2], z) for p in a]
    d = ImageDraw.Draw(fr); w = int(14 + 4 * math.sin(t * 7))
    tot = k * 3
    for i in range(3):
        f = min(1, max(0, tot - i))
        if f <= 0: break
        q = (lerp(pts[i][0], pts[i + 1][0], f), lerp(pts[i][1], pts[i + 1][1], f))
        for c, ww in ((INKC, w + 10), (YEL, w)):
            d.line([pts[i], q], fill=c, width=ww)
            for p in (pts[i], q): d.ellipse([p[0] - ww / 2, p[1] - ww / 2, p[0] + ww / 2, p[1] + ww / 2], fill=c)

def needle(bg, t):
    """big sewing needle working along the pocket's top edge, pulling orange thread"""
    u = (t * 0.45) % 1.0
    x = lerp(-3.0, 1.0, u); zz = 1.1 + 0.9 * abs(math.sin(t * 9))
    px, py, _ = cp(x, zz - 0.4)
    d = ImageDraw.Draw(bg)
    a = math.radians(-52); L = 420
    ex, ey = px + math.cos(a) * L, py + math.sin(a) * L
    sx, sy, _ = cp(-3.0, 1.0)
    for c, w in ((INKC, 16), (ORG, 9)):
        d.line([(ex - 18, ey + 22), (ex + 60, ey - 60 + 20 * math.sin(t * 9)), (ex + 130, ey - 10), (W + 40, ey - 80)], fill=c, width=w, joint='curve')
    n = (-math.sin(a), math.cos(a))
    d.polygon([(px, py), (ex + n[0] * 13, ey + n[1] * 13), (ex - n[0] * 13, ey - n[1] * 13)], fill=(215, 220, 230), outline=INKC, width=6)
    d.ellipse([ex - 22, ey - 22, ex + 22, ey + 22], fill=(215, 220, 230), outline=INKC, width=6)
    d.ellipse([ex - 9, ey - 9, ex + 9, ey + 9], fill=INKC)

SKINC = (250, 222, 196)
GLV = (250, 248, 244)
def two_fingers(bg, dz):
    """white cartoon hand (same as the characters'), index + middle finger poking into the tiny pocket"""
    d = ImageDraw.Draw(bg)
    oy = cp(0, dz)[1] - cp(0, 0)[1]
    X = cp(-1.0, 0)[0]; top = cp(0, 1.4)[1] + oy     # pocket edge
    e = 13
    def both(fn):
        fn(INKC, e); fn(GLV, 0)
    for x, L in ((-108, 215), (108, 260)):          # two fat fingers: they only just fit
        both(lambda c, g: d.rounded_rectangle([X + x - 92 - g, top - 900, X + x + 92 + g, top + L + g], radius=92, fill=c))
        for y in (-60, -84, -300, -326):
            d.arc([X + x - 56, top + y - 22, X + x + 56, top + y + 14], 25, 155, fill=(150, 145, 140), width=7)
    # folded ring + little finger on one side, thumb on the other, palm above
    for x, y in ((372, -500), (290, -440)):
        both(lambda c, g: d.rounded_rectangle([X + x - 80 - g, top - 900, X + x + 80 + g, top + y + g], radius=80, fill=c))
    both(lambda c, g: d.rounded_rectangle([X - 330 - g, top - 900, X - 190 + g, top - 470 + g], radius=70, fill=c))
    d.rectangle([X - 195, top - 900, X + 360, top - 560], fill=GLV)
    d.line([(X, top - 600), (X, top - 400)], fill=INKC, width=e)

# ---------- shop ----------
def shop_stage(hero=('happy', 'type'), rival=('smug', 'type'), t=0.0, htalk=False, rtalk=False):
    bg = img(R + 'shop.png').copy()
    for (kind, (expr, pose), x, talk, fl, sd) in ((HERO, hero, DESK_X[0], htalk, False, 0), (RIVAL, rival, DESK_X[1], rtalk, True, 3)):
        fx, fy, pp = op((x, SEAT_Y, 0.12))
        c = chars.draw(kind, expr, pose, mouth_open=talking(t) if talk else 0, blink=blink(t, sd), phase=t, height=int(1.75 * pp), flip=fl)
        put_c(bg, c, fx, fy)
    bg.alpha_composite(img(R + 'shop_desks.png'))
    return bg
def ozoom(bg, z=1.12, cx=540): return zoom(bg, z, cx, op((0, 0.3, 0.9))[1] - 120)

# ---------- icons ----------
def poly_o(d, pts, fill, o):
    d.polygon(pts, fill=fill); d.line(list(pts) + [pts[0], pts[1]], fill=INKC, width=o, joint='curve')

@lru_cache(maxsize=30)
def hammer(s):
    def f(d, w, h, o):
        d.rounded_rectangle([w * 0.44, h * 0.2, w * 0.58, h * 0.97], radius=w * 0.05, fill=(190, 125, 60), outline=INKC, width=o)
        d.rounded_rectangle([w * 0.15, h * 0.05, w * 0.85, h * 0.3], radius=w * 0.05, fill=(140, 145, 155), outline=INKC, width=o)
        d.rectangle([w * 0.1, h * 0.03, w * 0.26, h * 0.32], fill=(170, 175, 185), outline=INKC, width=o)
    return icon(f, int(s * 0.7), int(s))

@lru_cache(maxsize=30)
def potato(s):
    def f(d, w, h, o):
        d.ellipse([w * 0.06, h * 0.08, w * 0.94, h * 0.92], fill=(205, 155, 90), outline=INKC, width=o)
        for x, y in ((0.35, 0.35), (0.65, 0.5), (0.42, 0.7)): d.ellipse([w * x, h * y, w * (x + 0.07), h * (y + 0.05)], fill=(130, 90, 50))
    return icon(f, int(s), int(s * 0.8))

@lru_cache(maxsize=30)
def chicken(s, squawk=False):
    def f(d, w, h, o):
        poly_o(d, [(w * 0.02, h * 0.35), (w * 0.3, h * 0.5), (w * 0.22, h * 0.72), (w * 0.05, h * 0.6)], WHT, o)
        d.ellipse([w * 0.12, h * 0.42, w * 0.8, h * 0.98], fill=WHT, outline=INKC, width=o)
        d.rounded_rectangle([w * 0.48, h * 0.14, w * 0.82, h * 0.75], radius=w * 0.16, fill=WHT, outline=INKC, width=o)
        d.rectangle([w * 0.5, h * 0.55, w * 0.77, h * 0.8], fill=WHT)
        for x, y in ((0.5, 0.06), (0.6, 0.01), (0.7, 0.06)): d.ellipse([w * x, h * y, w * (x + 0.13), h * (y + 0.16)], fill=(230, 45, 40), outline=INKC, width=o // 2)
        if squawk:
            poly_o(d, [(w * 0.8, h * 0.28), (w * 0.99, h * 0.22), (w * 0.82, h * 0.34)], (255, 180, 30), o // 2)
            poly_o(d, [(w * 0.8, h * 0.36), (w * 0.97, h * 0.44), (w * 0.8, h * 0.43)], (255, 180, 30), o // 2)
        else: poly_o(d, [(w * 0.8, h * 0.27), (w * 0.99, h * 0.35), (w * 0.8, h * 0.41)], (255, 180, 30), o // 2)
        d.ellipse([w * 0.72, h * 0.43, w * 0.82, h * 0.55], fill=(230, 45, 40), outline=INKC, width=o // 2)
        d.ellipse([w * 0.64, h * 0.23, w * 0.73, h * 0.32], fill=INKC)
        d.arc([w * 0.22, h * 0.52, w * 0.58, h * 0.85], 20, 170, fill=INKC, width=o)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=30)
def sock(s):
    def f(d, w, h, o):
        pts = [(0.3, 0.08), (0.62, 0.08), (0.62, 0.55), (0.9, 0.72), (0.93, 0.86), (0.82, 0.95), (0.58, 0.94), (0.33, 0.75), (0.3, 0.6)]
        poly_o(d, [(w * x, h * y) for x, y in pts], (200, 190, 160), o)
        d.rectangle([w * 0.28, h * 0.06, w * 0.64, h * 0.2], fill=(210, 60, 50), outline=INKC, width=o)
        for x, y, r in ((0.45, 0.4, 0.06), (0.7, 0.78, 0.07), (0.42, 0.66, 0.04)): d.ellipse([w * (x - r), h * (y - r), w * (x + r), h * (y + r)], fill=(120, 100, 60))
        d.ellipse([w * 0.84, h * 0.74, w * 0.96, h * 0.88], fill=SKINC, outline=INKC, width=o // 2)
    return icon(f, int(s), int(s))

@lru_cache(maxsize=30)
def egg_carton(s):
    def f(d, w, h, o):
        for k in range(3):
            x = w * (0.2 + k * 0.3)
            d.ellipse([x - w * 0.12, h * 0.08, x + w * 0.12, h * 0.8], fill=(250, 235, 215), outline=INKC, width=o)
        pts = [(0.02, 0.5)]
        for k in range(3):
            c = 0.2 + k * 0.3
            pts += [(c - 0.13, 0.46), (c - 0.07, 0.58), (c + 0.07, 0.58), (c + 0.13, 0.46)]
        pts += [(0.98, 0.5), (0.92, 0.95), (0.08, 0.95)]
        poly_o(d, [(w * x, h * y) for x, y in pts], (150, 165, 175), o)
    return icon(f, int(s), int(s * 0.62))

def pocket_with(w2, h2):
    im = Image.new('RGBA', (w2, h2), (0, 0, 0, 0)); d = ImageDraw.Draw(im); o = max(4, w2 // 30)
    pts = [(o, o), (w2 - o, o), (w2 - o, h2 * 0.8), (w2 / 2, h2 - o), (o, h2 * 0.8)]
    poly_o(d, pts, (66, 110, 190), o)
    i = w2 * 0.07
    for y in (h2 * 0.1,):
        for k in range(int((w2 - 2 * i) / (i * 1.1))): d.line([(i + k * i * 1.1 + 4, y), (i + k * i * 1.1 + i * 0.7, y)], fill=ORG, width=max(3, o // 2))
    for k in range(int(h2 * 0.62 / (i * 1.1))):
        y = h2 * 0.14 + k * i * 1.1
        for x in (i + 2, w2 - i - 2): d.line([(x, y), (x, y + i * 0.7)], fill=ORG, width=max(3, o // 2))
    return im
pocket_with = lru_cache(maxsize=40)(pocket_with)

def big_pants(fr, cx, y, t, k1, k2, k3, rot=0):
    """the rival's pants with two giant pockets; items pop in with k1 (potatoes), k2 (hammer), k3 (chicken)"""
    S = Image.new('RGBA', (900, 900), (0, 0, 0, 0)); d = ImageDraw.Draw(S)
    leg = [(230, 220), (670, 220), (720, 880), (500, 880), (450, 430), (400, 880), (180, 880)]
    poly_o(d, leg, DEN, 12)
    d.rectangle([224, 200, 676, 268], fill=DEN2, outline=INKC, width=12)
    d.ellipse([432, 214, 468, 250], fill=(220, 140, 70), outline=INKC, width=6)
    for k in range(6): d.line([(450, 285 + k * 24), (450, 298 + k * 24)], fill=ORG, width=7)
    j = lambda q: math.sin(t * 14 + q) * 5
    if k1 > 0:
        for i, (x, yy) in enumerate(((165, 300), (255, 285), (210, 245))): put_icon(S, potato(int(110 * k1) + 4), x, yy + 60 * (1 - k1) + j(i), 20 * i)
    if k2 > 0: put_icon(S, hammer(int(260 * k2) + 4), 330, 250 + j(3), 12)
    if k3 > 0: put_icon(S, chicken(int(290 * k3) + 4, math.sin(t * 16) > 0), 680, 240 + j(5), j(2))
    for x in (95, 540): comp(S, pocket_with(285, 400), x, 340)
    if rot: S = S.rotate(rot, resample=Image.BICUBIC)
    comp(fr, S, cx - 450, y)

# ---------- people outdoors ----------
def hip_pockets(stage, x, feet, h, t, items=True, bounce=0.0, soot=False):
    w = int(h * 0.2); hh = int(h * 0.25); y = feet - h * 0.335
    for s in (-1, 1):
        px = x + s * h * 0.15
        b = abs(math.sin(t * 13 + s)) * bounce
        if items:
            if s < 0: put_icon(stage, hammer(int(h * 0.22)), px - 4, y - 14 - b, 10)
            else: put_icon(stage, chicken(int(h * 0.24), math.sin(t * 16) > 0), px + 6, y - 22 - b, 0)
        pk = pocket_with(w, hh)
        if soot: pk = Image.composite(Image.blend(pk.convert('RGB'), Image.new('RGB', pk.size, (30, 26, 26)), 0.7).convert('RGBA'), Image.new('RGBA', pk.size, (0, 0, 0, 0)), pk.getchannel('A'))
        comp(stage, pk, px - w / 2, y - 6)

def mine_bg(z=1.0): return img(R + 'mine.png').copy()
GY = 1385
def guy(st, kind, x, expr, pose, t, talk=False, flip=False, h=600, feet=GY, seed=0, pockets=False, items=True, bounce=0, soot=False):
    person(st, kind, x, expr, pose, talk, t, flip, None, h, feet, seed)
    if pockets: hip_pockets(st, x, feet, h, t, items, bounce, soot)

# =============== SCENES ===============
def sc_hook(t, d, T):
    z = lerp(1.06, 1.16, ease(t / d))
    tb = word_t('hook', 'BARELY') - 0.25
    if t < tb:
        fr = close_frame(z, front=lambda b: needle(b, t + 0.35))
    else:
        u = ease((t - tb) / 0.45); wig = math.sin(t * 13) * 0.1
        fr = close_frame(z, inner=lambda b: two_fingers(b, lerp(7, 0, u) + wig))
    pocket_outline(fr, z, 1.0 if t < 2 else 0, t)
    if t < 2.0:
        bubble_text(fr, 'WHY THIS', 540, 190, 135, color=WHT, rot=-3)
        bubble_text(fr, 'TINY POCKET?', 540, 345, 120, color=YEL, rot=-3)
    return fr

def sc_mock(t, d, T):
    tw = word_t('mock', "WHAT'S") - 0.1; tp = word_t('mock', 'TINY') - 0.1
    fr = ozoom(shop_stage(('happy' if t < tp else 'worried', 'type'), ('laugh' if t < tw else 'smug', 'laugh' if t < tw or t > tp else 'point'), t, rtalk=t > tw))
    if t < tw: bubble_text(fr, 'HA HA HA!', 640, 400, 140, color=WHT, rot=5, scale=pop_in(t, 0.1))
    elif t < tp: bubble_text(fr, 'WHAT\'S IT FOR?', 560, 380, 110, color=WHT, rot=-3, scale=pop_in(t, tw))
    else:
        bubble_text(fr, 'YOUR TINY', 560, 320, 110, color=WHT, rot=-3, scale=pop_in(t, tp))
        bubble_text(fr, 'DREAMS?', 560, 470, 170, color=YEL, rot=-3, scale=pop_in(t, tp + 0.2))
    return fr

def sc_stakes(t, d, T):
    tl = word_t('stakes', 'LOSER') - 0.1; tf = word_t('stakes', 'FOREVER') - 0.1
    bg = mine_bg()
    guy(bg, HERO, 190, 'happy' if t < tl else 'worried', 'stand', t, h=540, seed=1)
    guy(bg, RIVAL, 890, 'smug', 'hips', t, flip=True, h=540, seed=2)
    guy(bg, BOSS, 540, 'neutral', 'arms_up' if t < tl else 'point', t, talk=True, h=640, feet=GY + 25, seed=3)
    fr = zoom(bg, lerp(1.0, 1.05, t / d), 540, 1000)
    if t < tl:
        bubble_text(fr, 'BEST WORK', 540, 180, 110, color=WHT, rot=-3, scale=pop_in(t, 0.2))
        bubble_text(fr, 'PANTS WIN!', 540, 320, 135, color=YEL, rot=-3, scale=pop_in(t, 0.4))
    else:
        bubble_text(fr, 'LOSER WASHES', 540, 170, 105, color=RED, rot=3, scale=pop_in(t, tl))
        bubble_text(fr, 'THE SOCKS', 540, 300, 120, color=WHT, rot=3, scale=pop_in(t, tl + 0.3))
        for i, (x, y) in enumerate(((250, 520), (540, 470), (830, 520))):
            k = pop_in(t, tl + 0.4 + i * 0.12)
            if k > 0: put_icon(fr, sock(int(230 * k) + 4), x, y, math.sin(t * 5 + i) * 9)
        if t > tf: bubble_text(fr, 'FOREVER!', 540, 670, 130, color=YEL, rot=-4, scale=pop_in(t, tf))
    return fr

def sc_race(t, d, T):
    k1, k2, k3 = (pop_in(t, word_t('race', w) - 0.1, 5) for w in ('POTATOES', 'HAMMER', 'CHICKEN'))
    tp = word_t('race', 'THEY') - 0.1
    bg = darken(ozoom(img(R + 'shop.png').copy()), 0.8)
    guy(bg, RIVAL, 540, 'smug' if k3 <= 0 else 'laugh', 'arms_up', t, talk=True, h=1020, feet=1600, seed=2)
    big_pants(bg, 540, 730, t, k1, k2, k3, math.sin(t * 5) * 2)
    fr = bg
    bubble_text(fr, 'GIANT POCKETS!' if k1 <= 0 else 'POTATOES!' if k2 <= 0 else 'A HAMMER!' if k3 <= 0 else 'A CHICKEN!', 540, 215, 104, color=YEL, rot=-3,
                scale=pop_in(t, 0.25) if k1 <= 0 else max(0.3, k1 if k2 <= 0 else k2 if k3 <= 0 else k3))
    return fr

def sc_question(t, d, T):
    tg = word_t('question', 'GUESS') - 0.1
    z = lerp(1.1, 1.4, ease(t / d))
    fr = close_frame(z); pocket_outline(fr, z, min(1, t * 1.6), t)
    bubble_text(fr, 'WHY SO', 480, 210, 140, color=WHT, rot=-3, scale=pop_in(t, 0.15))
    bubble_text(fr, 'SMALL?', 520, 370, 175, color=YEL, rot=-3, scale=pop_in(t, 0.35))
    bubble_text(fr, '?', 930 + math.sin(t * 5) * 6, 640, 240, color=YEL, rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * min(1, t * 4))
    if t > tg: bubble_text(fr, 'GUESS WHY!', 540, 1250, 125, color=YEL, rot=3, scale=pop_in(t, tg))
    return fr

def sc_test(t, d, T):
    tr = word_t('test', 'NOW') - 0.1; tg = word_t('test', 'GLASS') - 0.25
    bg = mine_bg(); run = t > tr
    u = ease((t - tr) / 0.9) if run else 0
    sh = lerp(1, 0.5, u)
    for (k, x0, s) in ((HERO, 210, 1), (RIVAL, 870, 2)):
        x = lerp(x0, 540 + (-60 if k == HERO else 60), u); ft = lerp(GY, 1170, u)
        guy(bg, k, x, 'neutral' if k == HERO else 'smug', 'run' if run else 'stand', t, flip=(k == RIVAL), h=int(560 * sh), feet=ft, seed=s, pockets=k == RIVAL, bounce=10 * u)
    if t < tr + 0.1: guy(bg, BOSS, 540, 'neutral', 'shrug', t, talk=True, h=620, feet=GY + 25, seed=3)
    else: guy(bg, BOSS, lerp(540, 900, ease((t - tr) / 0.35)), 'angry', 'point', t, talk=True, flip=True, h=620, feet=GY + 25, seed=3)
    if not run:
        k = pop_in(t, tg, 4)
        for x in (210, 870):
            if k > 0: put_icon(bg, watch_img(int(300 * k) + 6), x, 640, math.sin(t * 6 + x) * 8)
    fr = zoom(bg, lerp(1.0, 1.06, t / d), 540, 1000)
    if not run: bubble_text(fr, 'GLASS WATCH', 540, 250, 115, color=YEL, rot=-3, scale=pop_in(t, tg))
    else: bubble_text(fr, 'RUN!', 540, 260, 230, color=YEL, rot=-5, scale=pop_in(t, tr, 8))
    return fr

def sc_smash(t, d, T):
    ts = word_t('smash', 'SMASH') - 0.08
    tb = word_t('smash', 'WATCH') - 0.2
    src = img(R + 'tunnel.png'); sx = lerp(0, 1080, min(1, t / d))
    bg = src.crop((int(sx), 0, int(sx) + W, H)).copy()
    hop = abs(math.sin(t * 13)) * 22
    guy(bg, HERO, 250, 'happy', 'run', t, h=520, feet=1395 - hop)
    guy(bg, RIVAL, 760, 'smug' if t < ts else 'shock', 'run', t + 0.2, h=560, feet=1410 - abs(math.sin((t + .2) * 13)) * 22, pockets=True, bounce=26, seed=2)
    speed_lines(bg, t, (0, 900, W, 1380), 7, (255, 240, 200, 130), 3)
    fr = bg
    if t > tb:      # see-through view into the giant pocket
        k = ease((t - tb) / 0.2); S = 760
        im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d2 = ImageDraw.Draw(im)
        d2.ellipse([8, 8, S - 8, S - 8], fill=(34, 58, 108), outline=WHT, width=16)
        for a in range(-S, S, 46): d2.line([(a, S), (a + S, 0)], fill=(40, 67, 122), width=8)
        m = Image.new('L', (S, S), 0); ImageDraw.Draw(m).ellipse([16, 16, S - 16, S - 16], fill=255)
        im.putalpha(Image.composite(im.getchannel('A'), Image.new('L', (S, S), 0), m))
        hit = t > ts
        ph = (t - tb) * 11
        if not hit:
            wx, wy, wr = 285 + 70 * math.sin(ph), 400 - 120 * abs(math.sin(ph * 0.8)) + 60, 30 * math.sin(ph * 0.9)
            hx, hy, hr = 560 - 25 * math.sin(ph), 400 + 25 * math.cos(ph), -18 + 8 * math.sin(ph)
        else:
            wx, wy, wr = 330, 420, 14; hx, hy, hr = 520, 350, 52
        put_icon(im, potato(150), 270, 660 - 20 * abs(math.sin(ph)), 0); put_icon(im, potato(150), 440, 670, 30)
        put_icon(im, watch_img(400, hit), wx, wy, wr); put_icon(im, hammer(430), hx, hy, hr)
        if hit:
            rnd = random.Random(5); u = t - ts; dd = ImageDraw.Draw(im)
            for q in range(16):
                a = rnd.uniform(0, 6.28); v = rnd.uniform(300, 900); x, y = 400 + math.cos(a) * v * u, 400 + math.sin(a) * v * u + 600 * u * u; s = rnd.uniform(14, 34)
                dd.polygon([(x, y - s), (x + s * .8, y + s * .5), (x - s * .6, y + s * .7)], fill=(225, 240, 255), outline=INKC, width=4)
        ImageDraw.Draw(im).ellipse([8, 8, S - 8, S - 8], outline=WHT, width=16)
        if k < 1: im = im.resize((int(S * k) + 2, int(S * k) + 2))
        put_icon(fr, im, 540, 470)
        if hit:
            bubble_text(fr, 'SMASH!', 540, 250, 210, color=RED, rot=-6, scale=pop_in(t, ts, 9))
            if t - ts < 0.3: fr = shake(fr, 14, T)
    else: bubble_text(fr, 'GIANT POCKET...', 540, 300, 105, color=WHT, rot=-3, scale=pop_in(t, 0.1))
    return fr

WZ = 1.0      # resting height of the watch centre inside the tiny pocket
def put_watch(bg, dz, rot=0.0, dx=0.0):
    x, y, p = cp(-1.0 + dx, WZ + dz)
    im = watch_img(int(5.6 * p))
    R0 = im.width / 2
    paste_rot(bg, im, (im.width / 2, im.height - R0), (x, y), rot)

def sc_reason(t, d, T):
    th = word_t('reason', 'HUGS') - 0.1; tc = word_t('reason', "CAN'T") - 0.1; te = word_t('reason', 'LIKE') - 0.05
    tj = word_t('reason', 'REAL') - 0.15
    u = ease(t / max(0.4, th))
    jig = math.sin(t * 26) if tc < t < te else 0.0
    z = lerp(1.06, 1.2, ease(t / d))
    fr = close_frame(z, inner=lambda b: put_watch(b, lerp(8, 0, u), lerp(18, 0, u) + jig * 1.2, jig * 0.04))
    if jig:
        fr = shake(fr, 9, T)
    if t > th and t < te:
        for s in (-1, 1):
            q = 20 * math.sin(t * 9)
            x, y = zpt(*cp(-1.0 + s * 2.7, -1.0)[:2], z)
            arrow(fr, (x + s * (190 + q), y), (x + s * (30 + q), y), w=26, head=66)
    if t < tc: bubble_text(fr, 'HUGS IT TIGHT', 540, 230, 115, color=YEL, rot=-3, scale=pop_in(t, th))
    elif t < te:
        bubble_text(fr, 'NO BOUNCE', 540, 180, 125, color=GRN, rot=-3, scale=pop_in(t, tc))
        bubble_text(fr, 'NO BREAK', 540, 325, 125, color=GRN, rot=-3, scale=pop_in(t, tc + 0.4))
    elif t < tj:
        k = pop_in(t, te, 5)
        put_icon(fr, egg_carton(int(620 * k) + 6), 540, 350, math.sin(t * 5) * 4)
        bubble_text(fr, 'LIKE AN EGG!', 540, 110, 105, color=YEL, rot=0, scale=pop_in(t, te + 0.2))
    else:
        bubble_text(fr, 'POCKET FOR A', 540, 185, 110, color=WHT, rot=-3, scale=pop_in(t, tj))
        bubble_text(fr, 'POCKET WATCH!', 540, 330, 102, color=YEL, rot=-3, scale=pop_in(t, tj + 0.35))
    return fr

def boom(fr, x, y, u):
    ov = Image.new('RGBA', fr.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov); rnd = random.Random(8)
    R0 = 520 * ease(u / 0.35) + 160 * u
    blobs = [(rnd.uniform(0, 6.28), rnd.uniform(0.2, 0.8), rnd.uniform(0.3, 0.5)) for _ in range(18)]
    for col, f in ((INKC, 1.06), ((95, 85, 80), 1.0), ((255, 130, 30), 0.72 - u * 0.5), ((255, 225, 90), 0.45 - u * 0.5)):
        if f <= 0.05: continue
        for a, r, s in blobs:
            px, py, rr = x + math.cos(a) * r * R0 * min(1, f), y + math.sin(a) * r * R0 * min(1, f), s * R0 * f
            d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=col)
    fade = max(0, min(1, (1.5 - u) / 0.5))
    if fade < 1: ov.putalpha(ov.getchannel('A').point(lambda v: int(v * fade)))
    fr.alpha_composite(ov)

def sc_fall(t, d, T):
    tn = word_t('fall', "IT'S", 1) - 0.1 if len([1 for a, b, w in WORDS if w == "IT'S" and a > SEG['fall']['start']]) > 1 else word_t('fall', 'NOON') - 0.3
    tb = word_t('fall', 'DYNAMITE') - 0.1
    bg = mine_bg(); after = t > tb + 0.22
    # hero, safely far to the side with his perfect watch
    if after:
        boom(bg, 600, 860, t - tb - 0.22)
        guy(bg, HERO, 175, 'happy' if t < tn else 'squint' if not after else 'laugh', 'stand' if not after else 'laugh', t, h=480, seed=1)
        guy(bg, 'sooty', 660, 'shock', 'stand', t, h=620, feet=GY + 10, pockets=True, items=False, soot=True, seed=9)
        dd = ImageDraw.Draw(bg)
        for k in range(3):
            q = ((t * 0.8 + k / 3) % 1); x = 620 + k * 40 + math.sin(q * 6 + k) * 14; y = 740 - q * 150; r = 16 + 22 * q
            dd.ellipse([x - r, y - r, x + r, y + r], fill=(90, 85, 85), outline=INKC, width=4)
        u = t - tb - 0.22   # the chicken escapes
        cx, cy = 820 + 330 * u, 1050 - 620 * u + 700 * u * u
        put_icon(bg, chicken(190, math.sin(t * 20) > 0), cx, cy, -u * 160)
    else:
        guy(bg, HERO, 175, 'happy' if t < tn else 'squint' if not after else 'laugh', 'stand' if not after else 'laugh', t, h=480, seed=1)
        guy(bg, RIVAL, 660, 'confused' if t < tn else 'worried', 'shrug', t, talk=False, h=620, feet=GY + 10, pockets=True, seed=2)
        if t < tn:
            put_icon(bg, watch_img(230, True), 915, 830, math.sin(t * 7) * 10)
    fr = zoom(bg, 1.04, 560, 1000)
    if t < tn:
        bubble_text(fr, 'WHAT TIME', 540, 190, 120, color=WHT, rot=-3, scale=pop_in(t, 0.5))
        bubble_text(fr, 'IS IT??', 540, 335, 150, color=YEL, rot=-3, scale=pop_in(t, 0.8))
    elif t < tb + 0.22:
        put_icon(fr, watch_img(int(300 * pop_in(t, tn)) + 6, noon=True), 190, 640, math.sin(t * 20) * 8)
        bubble_text(fr, '12:00', 560, 260, 230, color=RED, rot=-3, scale=pop_in(t, tn, 8))
    else:
        bubble_text(fr, 'BOOM!', 540, 260, 250, color=YEL, rot=-6, scale=pop_in(t, tb + 0.22, 9))
        u = t - tb - 0.22
        fr = flash(fr, 0.9 - u * 6)
        if u < 0.5: fr = shake(fr, 20 * (1 - u), T)
    return fr

def sc_loop(t, d, T):
    z = lerp(1.3, 1.06, ease(t / d))
    fr = close_frame(z, front=(lambda b: needle(b, t - d + 0.35)) if t > d - 0.5 else None)
    pocket_outline(fr, z, min(1, t * 2), t)
    te = word_t('loop', 'EVERY') - 0.05
    if t < d - 0.35:
        bubble_text(fr, 'EVERY PAIR', 540, 190, 125, color=WHT, rot=-3, scale=pop_in(t, te))
        bubble_text(fr, 'OF JEANS!', 540, 345, 145, color=YEL, rot=-3, scale=pop_in(t, te + 0.2))
    else:
        bubble_text(fr, 'WHY THIS', 540, 190, 135, color=WHT, rot=-3)
        bubble_text(fr, 'TINY POCKET?', 540, 345, 120, color=YEL, rot=-3)
    return fr

SCENES = [('hook', sc_hook), ('mock', sc_mock), ('stakes', sc_stakes), ('race', sc_race), ('question', sc_question),
          ('test', sc_test), ('smash', sc_smash), ('reason', sc_reason), ('fall', sc_fall), ('loop', sc_loop)]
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
