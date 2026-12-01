import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep003')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep003/'
R = BASE + 'renders/'
SP = BASE + 'sprites/'
TIM = json.load(open(BASE + 'timing.json'))
SEG = {s['name']: s for s in TIM}
FONTP = '/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf'
CAPFONT = ImageFont.truetype(FONTP, 118)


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

@lru_cache(maxsize=400)
def _side_sprite(name, ppm, tilt, flip):
    im = img(SP + 'side_%s.png' % name)
    s = ppm / 60.0
    im2 = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    if flip:
        im2 = im2.transpose(Image.FLIP_LEFT_RIGHT)
    if tilt:
        im2 = im2.rotate(tilt, resample=Image.BICUBIC, expand=False)
    return im2, 450 * s, 282 * s

def put_side(stage, name, gx, gy, ppm, tilt=0.0, flip=False):
    im, ax, ay = _side_sprite(name, round(ppm, 1), round(tilt, 1), flip)
    stage.alpha_composite(im, (int(gx - ax), int(gy - ay)))

def rider(stage, kind, gx, gy, ppm, expr, talk=0, bl=False, tilt=0.0):
    """head+shoulders sitting on the cart bench (cart local x=-0.45, seat z~1.0)."""
    hd = chars.head(kind, expr, talk, bl, height=max(20, int(ppm * 1.15)))
    a = math.radians(tilt)
    lx, lz = -0.42 * ppm, 0.95 * ppm
    x = gx + lx * math.cos(a) - lz * math.sin(a)
    y = gy - (lx * math.sin(a) + lz * math.cos(a))
    stage.alpha_composite(hd, (int(x - hd.width / 2), int(y - hd.height * 0.97)))

@lru_cache(maxsize=600)
def _top(name, rot):
    im = img(SP + 'top_%s.png' % name)
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    return im

HALO = {'hero': (60, 160, 255), 'rival': (255, 140, 20)}
@lru_cache(maxsize=4)
def _halo(col):
    im = Image.new('RGBA', (260, 300), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([50, 50, 210, 250], radius=60, fill=(*col, 200))
    return im.filter(ImageFilter.GaussianBlur(18))

CAP = {'hero': (220, 40, 30), 'rival': (240, 120, 20)}
def put_top(stage, name, x, y, rot=0.0):
    h = _halo(HALO[name])
    if rot: h = h.rotate(rot, resample=Image.BICUBIC, expand=True)
    stage.alpha_composite(h, (int(x - h.width / 2), int(y - h.height / 2)))
    sp = _top(name, round(rot, 0))
    stage.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height / 2)))
    # driver seen from above: cap on the bench (local x=-0.45 m => 16 px behind centre)
    a = math.radians(rot)
    hx, hy = x - math.sin(a) * 16 * -1, y + math.cos(a) * 16
    d = ImageDraw.Draw(stage)
    d.ellipse([hx - 15, hy - 15, hx + 15, hy + 15], fill=CAP[name], outline=(20, 20, 20), width=4)
    bx, by = hx - math.sin(a) * 14, hy - math.cos(a) * 14
    d.ellipse([bx - 8, by - 6, bx + 8, by + 6], fill=CAP[name], outline=(20, 20, 20), width=3)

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

def shake(frame, amt, T):
    if amt <= 0: return frame
    dx = math.sin(T * 91) * amt; dy = math.cos(T * 77) * amt
    sc = 1 / 1.05
    return frame.transform(frame.size, Image.AFFINE, (sc, 0, W * (1 - sc) / 2 - dx, 0, sc, H * (1 - sc) / 2 - dy), resample=Image.BILINEAR)

def speed_lines(stage, t, box, n=10, col=(255, 255, 255, 150), vertical=False, seed=1):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box
    for i in range(n):
        if vertical:
            x = rnd.uniform(x0, x1); L = rnd.uniform(60, 160)
            y = y0 + ((rnd.uniform(0, 1) * (y1 - y0) + t * 1600) % (y1 - y0))
            d.line([(x, y), (x, y + L)], fill=col, width=5)
        else:
            y = rnd.uniform(y0, y1); L = rnd.uniform(80, 200)
            x = x1 - ((rnd.uniform(0, 1) * (x1 - x0) + t * 1800) % (x1 - x0))
            d.line([(x, y), (x + L, y)], fill=col, width=5)

def sparks(stage, x, y, t, n=14, L=90, spread=(0, 360), seed=0, w=6):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(int(t * 30) * 7 + seed)
    for i in range(n):
        a = math.radians(rnd.uniform(*spread)); l = rnd.uniform(0.3, 1) * L; o = rnd.uniform(0, 0.4) * L
        c = rnd.choice([(255, 240, 120), (255, 190, 40), (255, 255, 220), (255, 140, 30)])
        d.line([(x + math.cos(a) * o, y - math.sin(a) * o), (x + math.cos(a) * (o + l), y - math.sin(a) * (o + l))], fill=c, width=w)

def arrow(stage, p0, p1, col=(255, 214, 0), w=16, head=40):
    d = ImageDraw.Draw(stage)
    a = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    q = (p1[0] - math.cos(a) * head * 0.8, p1[1] - math.sin(a) * head * 0.8)
    d.line([p0, q], fill=(15, 15, 15), width=w + 10)
    d.line([p0, q], fill=col, width=w)
    pts = [p1, (q[0] + math.cos(a + 1.57) * head * 0.6, q[1] + math.sin(a + 1.57) * head * 0.6),
           (q[0] + math.cos(a - 1.57) * head * 0.6, q[1] + math.sin(a - 1.57) * head * 0.6)]
    d.polygon(pts, fill=col, outline=(15, 15, 15), width=5)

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
KEY = {'CONES', 'CONE', 'FAT', 'THIN', 'FLAT', 'RACE', 'TOILETS', 'WOBBLES', 'WOBBLY', 'SLOWPOKE', 'WHY', 'BEND', 'AXLE',
       'TOGETHER', 'LONGER', 'OUTWARD', 'GROUND', 'PAPER', 'CUP', 'STEERS', 'ITSELF', 'SCRAPES', 'PIG', 'PEN', 'ICE', 'CREAM',
       'BEHIND', 'CURVE', 'CLIMBS', 'MORE'}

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
    col = (255, 214, 0) if word.strip('?') in KEY else (255, 255, 255)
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

# =============== SCENES ===============
D2R = math.radians
SHOP_CAM = ((-1.6, -5.4, 1.25), (1.0, 0.8, 0.75), 26)
SHOP_CART = ((1.0, 1.2, 0.0), D2R(25))

def cart_world(loc, rz, lx, ly, lz):
    return (loc[0] + lx * math.cos(rz) - ly * math.sin(rz), loc[1] + lx * math.sin(rz) + ly * math.cos(rz), lz)

def sc_shop(t, d, T):
    bg = img(R + 'shop.png').copy()
    wx, wy, wz = cart_world(SHOP_CART[0], SHOP_CART[1], 0.65, -0.72, 0.3)
    px, py, ppm = proj(*SHOP_CAM, (wx, wy, wz))
    fx, fy, fp = proj(*SHOP_CAM, (2.45, 0.05, -0.27))
    hero = chars.draw('pz_hero', 'happy', 'paint', mouth_open=0, blink=blink(t), phase=t, height=int(fp * 1.8), prop='wrench', flip=True)
    put(bg, hero, fx, fy)
    if t < d * 0.75:
        sparks(bg, px + 10, py - 10, t, n=18, L=150, spread=(100, 250))
    if t < d * 0.55 and int(t * 4) % 2 == 0:
        bubble_text(bg, 'GRIIIND!', px - 40, py - 280, 75, color=(255, 255, 255), rot=8)
    if t > d * 0.55:
        k = min(1, (t - d * 0.55) * 5)
        bubble_text(bg, 'CONE WHEELS', px - 170, py - 260, 80, color=(255, 214, 0), rot=-5, scale=k)
    z = lerp(1.6, 1.25, ease(t / d))
    return zoom(bg, z, (px + fx) / 2 - 120, py - 60)

HERO_X, HERO_Y, HERO_H = 900, 1500, 520

YARD_X = {'hero': 200, 'boss': 540, 'rival': 880}
KIND = {'hero': 'pz_hero', 'boss': 'boss', 'rival': 'rival'}
def yard_people(stage, t, who_talk=None, exprs=None, poses=None, props=None, flips=None):
    exprs = exprs or {}; poses = poses or {}; props = props or {}; flips = flips or {}
    for k, x in YARD_X.items():
        c = chars.draw(KIND[k], exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=600, flip=flips.get(k, k == 'rival'), prop=props.get(k))
        put(stage, c, x, 1870)

def sc_boss(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_people(bg, t, 'boss' if t > 0.4 else None, {'boss': 'squint' if t < d * 0.35 else 'angry', 'hero': 'happy', 'rival': 'neutral'},
                {'boss': 'point', 'hero': 'stand'}, flips={'boss': True})
    if t > d * 0.4:
        k = min(1, (t - d * 0.4) * 6)
        bubble_text(bg, 'ICE CREAM', 420, 900, 95, color=(255, 255, 255), rot=-5, scale=k)
        bubble_text(bg, 'CONES?!', 420, 1010, 95, color=(255, 200, 220), rot=-5, scale=k)
    z = lerp(1.25, 1.4, ease(t / d))
    return zoom(bg, z, 380, 1250)

def sc_rival(t, d, T):
    bg = img(R + 'yard.png').copy()
    laughing = t < d * 0.4
    yard_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'happy', 'rival': 'laugh' if laughing else 'smug'},
                {'rival': 'laugh' if laughing else 'point', 'boss': 'stand'}, flips={'rival': True})
    if laughing:
        bubble_text(bg, 'HA HA!', 860 + math.sin(t * 20) * 6, 1150, 90, rot=8)
    else:
        bubble_text(bg, 'FLAT = REAL', 760, 1000, 80, color=(255, 255, 255), rot=4, scale=min(1, (t - d * 0.4) * 6))
    z = lerp(1.35, 1.2, ease(t / d))
    return zoom(bg, z, 760, 1300)

def sc_race(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_people(bg, t, 'boss', {'boss': 'neutral', 'hero': 'happy', 'rival': 'smug' if t < d * 0.6 else 'worried'},
                {'boss': 'wave' if t < 1.6 else 'stand', 'hero': 'stand', 'rival': 'hips'}, {'boss': 'stopwatch' if t < 1.6 else None})
    if 0.5 < t < 1.6:
        bubble_text(bg, 'RACE!', 540, 960, 150, color=(255, 80, 60), rot=-6, scale=min(1, (t - 0.5) * 6))
    if 1.6 <= t < d * 0.55:
        k = min(1, (t - 1.6) * 6)
        bubble_text(bg, 'TO THE', 540, 880, 90, color=(255, 255, 255), rot=4, scale=k)
        bubble_text(bg, 'MOUNTAIN', 540, 990, 110, color=(255, 230, 40), rot=4, scale=k)
        bubble_text(bg, 'STATION', 540, 1100, 110, color=(255, 230, 40), rot=4, scale=k)
    if t >= d * 0.55:
        k = min(1, (t - d * 0.55) * 5)
        bubble_text(bg, 'LOSER CLEANS', 540, 900, 90, color=(255, 255, 255), rot=-4, scale=k)
        bubble_text(bg, 'TOILETS!', 540, 1020, 130, color=(255, 230, 40), rot=-4, scale=k)
    z = lerp(1.0, 1.08, ease(t / d))
    return zoom(bg, z, 540, 1300)

# ---------- straight (top-down) ----------
TX = {'hero': 540 - 2.3 * 36, 'rival': 540 + 2.3 * 36}
def sc_straight(t, d, T):
    bg = img(R + 'straight_top.png').copy()
    k = t / d
    wob = math.sin(t * 9)
    hy = lerp(1350, 1000, ease(k))
    put_top(bg, 'hero', TX['hero'] + wob * 12, hy, rot=wob * 10)
    ry = lerp(1300, hy - 700, ease(k) ** 1.2)
    put_top(bg, 'rival', TX['rival'], ry)
    if k > 0.15:
        speed_lines(bg, t, (TX['rival'] - 40, ry + 80, TX['rival'] + 40, ry + 300), n=6, vertical=True)
    if 0.08 < k:
        bubble_text(bg, 'WOBBLE', TX['hero'] + wob * 8, hy - 120, 50, color=(120, 200, 255), rot=8 * wob, scale=min(1, (k - 0.08) * 8))
    if k > 0.45:
        bubble_text(bg, 'ZOOM!', TX['rival'] + 110, ry + 40, 50, color=(255, 160, 40), rot=-10, scale=min(1, (k - 0.45) * 8))
    return zoom(bg, 2.1, 560, hy + 150)

SIDE_CAM = ((0, -15, 1.6), (0, 2, 1.2), 30)
def sc_mock(t, d, T):
    bg = img(R + 'side_track.png').copy()
    rx = lerp(0.2, 0.9, t / d)
    hx = lerp(-2.9, -2.7, t / d)
    wob = math.sin(t * 9)
    gx, gy, ppm = proj(*SIDE_CAM, (hx, 2.3, 0))
    put_side(bg, 'hero', gx, gy, ppm, tilt=wob * 2)
    rider(bg, 'pz_hero', gx, gy, ppm, 'worried', bl=blink(t))
    gx, gy, ppm = proj(*SIDE_CAM, (rx, -2.3, 0))
    put_side(bg, 'rival', gx, gy, ppm)
    rider(bg, 'rival', gx, gy, ppm, 'laugh' if int(t * 2) % 2 == 0 else 'smug', talk=talking(t))
    speed_lines(bg, t, (0, 1180, 1080, 1330), n=12, col=(255, 255, 255, 120))
    if t > 0.35:
        bubble_text(bg, 'SLOWPOKE!', 560, 700, 95, color=(255, 230, 40), rot=6, scale=min(1, (t - 0.35) * 6))
    if t > d * 0.45:
        bubble_text(bg, 'WOBBLY ICE CREAM!', 520, 820, 56, color=(255, 255, 255), rot=-4, scale=min(1, (t - d * 0.45) * 6))
    return zoom(bg, 1.3, 480, 1000)

# ---------- wheel close-ups (front view along the track) ----------
WF_CAM = ((0, -3.6, 0.33), (0, 0, 0.3), 30)
WF_Y = -0.65
RCX = 0.75
def contact_r(shift, side):
    dd = RCX - (0.62 + side * shift)
    return 0.32 - 0.09 * dd / 0.2

def wf_geom(shift):
    """returns axle-end points (over each rail) and rail contacts in screen px for a given shift."""
    if shift:
        rr, rl = contact_r(shift, 1), contact_r(shift, -1)
    else:
        rr = rl = 0.26
    out = {}
    for side, r in ((1, rr), (-1, rl)):
        top = proj(*WF_CAM, (side * RCX, WF_Y - 0.0, r))
        bot = proj(*WF_CAM, (side * RCX, WF_Y, 0.0))
        out[side] = (top, bot, r)
    return out

def wf_bg(mix):
    a = img(R + 'wf_center.png')
    if mix <= 0: return a.copy()
    b = img(R + 'wf_shift.png')
    if mix >= 1: return b.copy()
    return Image.blend(a, b, mix)

def sc_question(t, d, T):
    bg = wf_bg(0)
    g = wf_geom(0)
    k = min(1, t * 4)
    if t > 0.5:
        k2 = min(1, (t - 0.5) * 5)
        for side in (1, -1):
            top, bot, r = g[side]
            bubble_text(bg, 'CONE', top[0] - side * 110, top[1] - 200, 70, color=(255, 255, 255), rot=-side * 5, scale=k2)
    bubble_text(bg, '?', 540 + math.sin(t * 5) * 10, 520, 330, color=(255, 214, 0), rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * k)
    z = lerp(1.12, 1.0, ease(t / d))
    return zoom(bg, z, 540, 900)

# ---------- the bend (top-down) ----------
CX, CY, Y0 = -6.0, -6.0, -40.0
R_HERO, R_RIVAL = 10.0, 14.6
def P(x, y): return 540 + 36 * x, 960 - 36 * y
def path(Rr, s):
    L1 = CY - Y0; L2 = Rr * math.pi / 2
    if s < L1:
        return CX + Rr, Y0 + s, 90.0
    if s < L1 + L2:
        a = (s - L1) / Rr
        return CX + Rr * math.cos(a), CY + Rr * math.sin(a), 90 + math.degrees(a)
    return CX - (s - L1 - L2), CY + Rr, 180.0

def put_path(bg, name, Rr, s, lag=0.0):
    x, y, h = path(Rr, s)
    px, py = P(x, y)
    put_top(bg, name, px, py, rot=h - 90 - lag)
    return px, py, h

def sc_bend(t, d, T):
    bg = img(R + 'curve_top.png').copy()
    k = t / d
    hp_ = put_path(bg, 'hero', R_HERO, lerp(18, 22, k))
    rp = put_path(bg, 'rival', R_RIVAL, lerp(26, 30, k))
    if t > 0.3:
        u = min(1, (t - 0.3) * 2)
        a, b = P(CX - 12.3, CY + 12.3), P(CX + 12.3, CY - 12.3)
        ImageDraw.Draw(bg).arc([a[0], a[1], b[0], b[1]], 360 - 90 * u - 0.1, 360, fill=(255, 214, 0), width=14)
        tp = P(CX + 9, CY + 12)
        bubble_text(bg, 'SHARP BEND!', tp[0] - 20, tp[1] + 10, 95, color=(255, 80, 60), rot=-20 + math.sin(t * 6) * 2, scale=min(1, (t - 0.3) * 5))
    cy = lerp((hp_[1] + rp[1]) / 2, P(0, CY + 4)[1], 0.5)
    return zoom(bg, 1.35, P(CX + 9, 0)[0], cy)

def sc_axle(t, d, T):
    tb = word_t('axle', 'BUT') - 0.1
    if t < tb:
        bg = wf_bg(0)
        g = wf_geom(0)
        k = min(1, t * 4)
        dd = ImageDraw.Draw(bg)
        (rt, rb, _), (lt, lb, _) = g[1], g[-1]
        y = (rt[1] + lt[1]) / 2
        pad = 26
        dd.rounded_rectangle([lt[0] - 120, y - pad, rt[0] + 120, y + pad], radius=pad, outline=(255, 214, 0), width=int(10 * k) + 1)
        bubble_text(bg, 'ONE SOLID AXLE', 540, y - 430, 80, color=(255, 214, 0), scale=k)
        if t > 1.4:
            k2 = min(1, (t - 1.4) * 5)
            ang = t * 360
            for top, bot, r in (g[1], g[-1]):
                cxp, cyp = top[0], top[1]
                rr = 150
                dd.arc([cxp - rr, cyp - rr, cxp + rr, cyp + rr], ang % 360, (ang + 250) % 360, fill=(120, 230, 255), width=14)
            bubble_text(bg, 'SAME SPIN', 540, y - 300, 90, color=(120, 230, 255), rot=-3, scale=k2)
        return zoom(bg, lerp(1.0, 1.08, ease(t / tb)), 540, 900)
    # outer rail is longer
    bg = img(R + 'curve_top.png').copy()
    put_path(bg, 'hero', R_HERO, 22)
    put_path(bg, 'rival', R_RIVAL, 30)
    u = t - tb
    k = ease(u / 1.2)
    dd = ImageDraw.Draw(bg)
    for Rr, col, w in ((R_HERO - 0.75, (120, 230, 255), 12), (R_HERO + 0.75, (255, 214, 0), 12)):
        a, b = P(CX - Rr, CY + Rr), P(CX + Rr, CY - Rr)
        dd.arc([a[0], a[1], b[0], b[1]], 270, 270 + 90 * k + 0.1, fill=col, width=w)
    if u > 0.8:
        k2 = min(1, (u - 0.8) * 5)
        p = P(CX + (R_HERO + 2.6) * 0.707, CY + (R_HERO + 2.6) * 0.707)
        bubble_text(bg, 'LONGER', p[0] + 20, p[1] - 40, 70, color=(255, 214, 0), rot=-40, scale=k2)
        p = P(CX + (R_HERO - 2.6) * 0.707, CY + (R_HERO - 2.6) * 0.707)
        bubble_text(bg, 'SHORTER', p[0] - 10, p[1] + 20, 55, color=(120, 230, 255), rot=-40, scale=k2)
    c = P(CX + R_HERO * 0.707, CY + R_HERO * 0.707)
    return zoom(bg, 1.7, c[0], c[1] + 120)

def cup_panel(stage, t, cx, cy, w=760, h=560):
    pnl = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(pnl)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=40, fill=(250, 246, 235, 240), outline=(20, 20, 20), width=8)
    ox, oy = w / 2, h / 2 + 10            # apex point (the circle centre)
    Rin, Rout = 70, 230                   # cup from small end (Rin) to wide end (Rout) along the radius
    ang = t * 140
    for rr, col in ((Rin, (120, 120, 120)), (Rout, (120, 120, 120))):
        for a0 in range(0, 360, 16):
            d.arc([ox - rr, oy - rr * 0.8, ox + rr, oy + rr * 0.8], a0, a0 + 8, fill=col, width=5)
    a = math.radians(ang)
    def pt(r, off):
        # point at radius r along direction a, offset sideways by off (half-width of cup at that radius)
        return (ox + math.cos(a) * r - math.sin(a) * off, oy + (math.sin(a) * r + math.cos(a) * off) * 0.8)
    cup = [pt(Rin, 28), pt(Rout, 62), pt(Rout, -62), pt(Rin, -28)]
    d.polygon(cup, fill=(255, 255, 255), outline=(20, 20, 20), width=6)
    m1 = [pt(Rin + 50, 38), pt(Rin + 90, 45), pt(Rin + 90, -45), pt(Rin + 50, -38)]
    d.polygon(m1, fill=(220, 40, 30))
    d.ellipse([pt(Rout, 0)[0] - 18, pt(Rout, 0)[1] - 60, pt(Rout, 0)[0] + 18, pt(Rout, 0)[1] + 60], outline=(20, 20, 20), width=5)
    stage.alpha_composite(pnl, (int(cx - w / 2), int(cy - h / 2)))
    bubble_text(stage, 'WIDE END = BIG CIRCLE', cx, cy + h / 2 + 50, 50, color=(255, 255, 255))

def wheel_panel(stage, u, cx, cy, k):
    w, h = 940, 600
    pnl = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(pnl)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=40, fill=(250, 246, 235, 240), outline=(20, 20, 20), width=8)
    gy = 470
    ang = u * 2.2                                   # same spin for both
    for x0, r, col, lab in ((50, 85, (60, 190, 240), 'INNER: THIN'), (400, 135, (240, 180, 0), 'OUTER: FAT')):
        dist = min(ang, 2 * math.pi) * r * 0.3       # ground covered (scaled)
        cxw = x0 + r + dist
        d.line([(x0, gy), (x0 + r * 2 + 2 * math.pi * r * 0.3, gy)], fill=(20, 20, 20), width=6)
        d.line([(x0 + r, gy + 30), (cxw, gy + 30)], fill=col, width=14)
        d.ellipse([cxw - r, gy - 2 * r, cxw + r, gy], fill=(215, 215, 220), outline=(20, 20, 20), width=7)
        for a in (0, 2.094, 4.189):
            aa = -min(ang, 2 * math.pi) + a
            d.line([(cxw, gy - r), (cxw + math.cos(aa) * r * 0.9, gy - r + math.sin(aa) * r * 0.9)], fill=(20, 20, 20), width=6)
        d.ellipse([cxw - 14, gy - r - 14, cxw + 14, gy - r + 14], fill=col, outline=(20, 20, 20), width=4)
        f = ImageFont.truetype(FONTP, 46)
        tw = d.textlength(lab, font=f)
        d.text((max(30, x0 + r - tw / 2), 30), lab, font=f, fill=col, stroke_width=4, stroke_fill=(20, 20, 20))
    if k < 1:
        pnl = pnl.resize((max(1, int(w * k)), max(1, int(h * k))))
    stage.alpha_composite(pnl, (int(cx - pnl.width / 2), int(cy - pnl.height / 2)))
    if u > 1.6:
        bubble_text(stage, 'SAME SPIN, MORE GROUND', cx, cy + h / 2 + 50, 56, color=(255, 214, 0), scale=min(1, (u - 1.6) * 5))


def sc_cone(t, d, T):
    tl = word_t('cone', 'LIKE') - 0.1
    tf = word_t('cone', 'OUTER')
    mix = ease(t / 0.8)
    bg = wf_bg(mix)
    shift = 0.07 * mix
    if t < 1.2:
        arrow(bg, (430, 560), (650 + 60 * mix, 560))
        bubble_text(bg, 'SLIDES OUT', 540, 450, 80, color=(255, 214, 0), scale=min(1, t * 5))
    if tf - 0.2 < t < tl:
        g = wf_geom(0.07)
        k = min(1, (t - tf + 0.2) * 4)
        dd = ImageDraw.Draw(bg)
        for side, col in ((1, (255, 214, 0)), (-1, (120, 230, 255))):
            top, bot, r = g[side]
            cyw = (top[1] + bot[1]) / 2 - 10
            dd.ellipse([top[0] - 100, cyw - 190, top[0] + 100, cyw + 190], outline=col, width=int(12 * k) + 1)
        wheel_panel(bg, t - tf + 0.2, 540, 470, k)
    if t > tl:
        cup_panel(bg, t - tl, 540, 1000)
    z = 1.0
    return zoom(bg, z, 540, 900)

def sc_glide(t, d, T):
    bg = img(R + 'curve_top.png').copy()
    k = t / d
    sh = lerp(24, 53, ease(k))
    rs = lerp(30, 36, k)
    rp = put_path(bg, 'rival', R_RIVAL, rs)
    hp = put_path(bg, 'hero', R_HERO, sh)
    if k > 0.3:
        sparks(bg, rp[0] + 40, rp[1] - 20, t, n=8, L=60, seed=3, w=4)
    if k > 0.25:
        bubble_text(bg, 'SMOOTH!', hp[0] + 90, hp[1] - 130, 75, color=(120, 255, 120), rot=-6, scale=min(1, (k - 0.25) * 6))
    c = P(CX + 6, CY + 5)
    return zoom(bg, 1.3, c[0], c[1])

def sc_scrape(t, d, T):
    bg = img(R + 'curve_top.png').copy()
    k = t / d
    rs = lerp(36, 41.5, k)
    lag = 8 + 6 * math.sin(t * 25) + 10 * ease((k - 0.6) / 0.4)
    put_path(bg, 'hero', R_HERO, lerp(53, 60, k))
    rp = put_path(bg, 'rival', R_RIVAL, rs, lag=lag)
    x, y, h = path(R_RIVAL, rs)
    # outer (rear-right) wheel scraping
    a = math.radians(h)
    ox, oy = P(x + math.cos(a - math.pi / 2) * 0.8 - math.cos(a) * 0.6, y + math.sin(a - math.pi / 2) * 0.8 - math.sin(a) * 0.6)
    sparks(bg, ox, oy, t, n=22, L=150, seed=5)
    if int(t * 6) % 2 == 0:
        bubble_text(bg, 'SCREEECH!', ox - 60, oy - 200, 75, color=(255, 230, 40), rot=-10 + math.sin(t * 30) * 4)
    if k > 0.35:
        bubble_text(bg, 'FLAT WHEELS', ox - 60, oy + 150, 60, color=(255, 140, 40), rot=6, scale=min(1, (k - 0.35) * 6))
    fr = zoom(bg, 1.9, ox, oy + 120)
    return shake(fr, 6, T)

# ---------- pig pen finale ----------
PEN_CAM = ((0, -14, 7.0), (0, 4, 1.2), 30)
PIGS = [(-3.5, 2.5), (3.0, -0.5), (4.5, 3.0), (-1.5, -2.5), (0.5, 4.0)]
def pig(bg, x, y, s, t, jump=0.0, flip=False):
    dd = ImageDraw.Draw(bg)
    w = 70 * s
    f = -1 if flip else 1
    pink, ink = (250, 170, 185), (20, 20, 20)
    lw = max(2, int(5 * s))
    y -= jump
    for lx in (-0.55, -0.2, 0.25, 0.55):
        dd.rectangle([x + lx * w - w * 0.08, y + w * 0.3, x + lx * w + w * 0.08, y + w * 0.62], fill=pink, outline=ink, width=lw)
    dd.ellipse([x - w, y - w * 0.55, x + w, y + w * 0.5], fill=pink, outline=ink, width=lw)
    hx, hy = x + f * w * 0.9, y - w * 0.25
    dd.ellipse([hx - w * 0.42, hy - w * 0.4, hx + w * 0.42, hy + w * 0.4], fill=pink, outline=ink, width=lw)
    dd.polygon([(hx - f * w * 0.1, hy - w * 0.32), (hx - f * w * 0.3, hy - w * 0.7), (hx + f * w * 0.05, hy - w * 0.4)], fill=pink, outline=ink)
    sx = hx + f * w * 0.36
    dd.ellipse([sx - w * 0.17, hy - w * 0.12, sx + w * 0.17, hy + w * 0.16], fill=(240, 130, 150), outline=ink, width=lw)
    dd.ellipse([sx - w * 0.07, hy - w * 0.02, sx - w * 0.02, hy + w * 0.05], fill=ink)
    dd.ellipse([sx + w * 0.02, hy - w * 0.02, sx + w * 0.07, hy + w * 0.05], fill=ink)
    ex = hx + f * w * 0.05
    dd.ellipse([ex - w * 0.06, hy - w * 0.2, ex + w * 0.06, hy - w * 0.06], fill=ink)
    tx = x - f * w
    dd.arc([tx - f * w * 0.25 - w * 0.12, y - w * 0.35, tx - f * w * 0.25 + w * 0.12, y - w * 0.1], 0, 300, fill=ink, width=lw)

def _land():
    return word_t('pigs', 'PIG') + 0.3
LAND = _land()
FLY = 1.4
MUD = []
def sc_pigs(t, d, T):
    bg = img(R + 'pen.png').copy()
    RZ = 3.35
    if t < LAND - FLY:
        k = t / (LAND - FLY)
        wx, wy, wz, tilt = lerp(-10, -5, k), 14.0, RZ, 0
        if k > 0.55:
            tilt = 12 * ease((k - 0.55) / 0.45)    # wheel climbs the rail
            wz = RZ + 0.35 * ease((k - 0.55) / 0.45)
    elif t < LAND:
        k = (t - (LAND - FLY)) / FLY
        wx = lerp(-5, 0.5, k); wy = lerp(14, 1.2, k)
        wz = RZ + 0.35 + 6.0 * math.sin(math.pi * k) * 0.9 - (RZ + 0.35) * k
        tilt = lerp(12, -35, k)
    else:
        wx, wy, wz, tilt = 0.5, 1.2, -0.45, -28
    gx, gy, ppm = proj(*PEN_CAM, (wx, wy, wz))
    landed = t >= LAND
    for i, (px_, py_) in enumerate(PIGS):
        px, py, dp = proj(*PEN_CAM, (px_, py_, 0.0))
        jump = 0
        if landed:
            a = t - LAND
            if i == 0 and a > 1.0:
                continue
            jump = abs(math.sin(a * 9 + i)) * 60 * max(0, 1 - a / 2.5)
        pig(bg, px, py - dp * 0.55, dp / 70 * 0.9, t, jump, flip=(i % 2 == 1))
    put_side(bg, 'rival', gx, gy, ppm, tilt)
    if not landed:
        rider(bg, 'rival', gx, gy, ppm, 'shock' if t > (LAND - FLY) * 0.5 else 'smug', tilt=tilt)
    if t < LAND - FLY:
        sparks(bg, gx + 0.6 * ppm, gy, t, n=12, L=90, spread=(120, 240), seed=2)
        if t > (LAND - FLY) * 0.5:
            bubble_text(bg, 'CLUNK!', gx + 120, gy - 250, 90, color=(255, 230, 40), rot=-8)
    if landed:
        wx0, wy0, _ = proj(*PEN_CAM, (0.5, 1.2, 0.05))
        cover = img(R + 'pen.png').crop((0, int(wy0 + 5), W, H))
        mask = Image.new('L', cover.size, 0)
        ImageDraw.Draw(mask).rectangle([int(gx - 4 * ppm), 0, int(gx + 4 * ppm), cover.height], fill=255)
        bg.paste(cover, (0, int(wy0 + 5)), mask)
        dt = t - LAND
        if not MUD:
            rnd = random.Random(3)
            for i in range(90):
                a = rnd.uniform(-math.pi * 0.95, -math.pi * 0.05); sp = rnd.uniform(400, 1500)
                MUD.append((rnd.uniform(-160, 160), math.cos(a) * sp, math.sin(a) * sp, rnd.uniform(8, 22), rnd.choice([(110, 75, 40), (140, 100, 55), (90, 60, 30)])))
        dd = ImageDraw.Draw(bg)
        for (ox, vx, vy, r, c) in MUD:
            px = gx + ox + vx * dt; py = wy0 + vy * dt + 1600 * dt * dt
            if py < wy0 + 40:
                dd.ellipse([px - r, py - r, px + r, py + r], fill=c, outline=(40, 25, 10), width=3)
        if dt < 1.2:
            bubble_text(bg, 'SPLAT!', gx, wy0 - 430, 120, color=(200, 150, 90), rot=-6, scale=min(1, 0.4 + dt * 5))
        if dt > 0.5:
            bubble_text(bg, 'OINK!', 560, 560, 90, color=(255, 170, 190), rot=8, scale=min(1, (dt - 0.5) * 6))
        if dt > 0.7:
            hx, hy, hp = proj(*PEN_CAM, (0.5, 0.5, 0.9))
            hd = chars.head('rival', 'shock', 0, False, height=int(hp * 1.8))
            yoff = 60 * (1 - ease((dt - 0.7) / 0.3))
            # mud on his face
            hdm = hd.copy(); md = ImageDraw.Draw(hdm)
            for (mx, my, mr) in ((0.3, 0.3, 0.09), (0.62, 0.22, 0.07), (0.5, 0.55, 0.06), (0.25, 0.6, 0.05)):
                md.ellipse([hdm.width * (mx - mr), hdm.height * (my - mr), hdm.width * (mx + mr), hdm.height * (my + mr)], fill=(110, 75, 40, 255))
            bg.alpha_composite(hdm, (int(hx - hdm.width / 2), int(hy - hdm.height + yoff)))
            if dt > 1.0:
                # one pig hops onto his head
                p0 = proj(*PEN_CAM, (PIGS[0][0], PIGS[0][1], 0.0))
                k2 = ease((dt - 1.0) / 0.7)
                fx = lerp(p0[0], hx, k2); fy = lerp(p0[1] - p0[2] * 0.55, hy - hdm.height * 0.95 + yoff, k2) - math.sin(math.pi * k2) * 250
                pig(bg, fx, fy, p0[2] / 70 * 0.9, t, 0, flip=False)
    z = lerp(1.35, 1.7, ease((t - LAND + 0.3) / 0.6))
    if t < LAND - FLY:
        cx, cy = gx, gy - 100
    else:
        k = ease((t - (LAND - FLY)) / FLY)
        p0 = proj(*PEN_CAM, (-5, 14, RZ)); p1 = proj(*PEN_CAM, (0.5, 1.2, 0.5))
        cx, cy = lerp(p0[0], p1[0], k), lerp(p0[1] - 100, p1[1] - 150, k)
    fr = zoom(bg, z, cx, cy)
    if LAND <= t < LAND + 0.5:
        fr = shake(fr, 18 * (1 - (t - LAND) / 0.5), T)
    return fr

SCENES = [('shop', sc_shop), ('boss', sc_boss), ('rival', sc_rival), ('race', sc_race), ('straight', sc_straight),
          ('mock', sc_mock), ('question', sc_question), ('bend', sc_bend), ('axle', sc_axle), ('cone', sc_cone),
          ('glide', sc_glide), ('scrape', sc_scrape), ('pigs', sc_pigs)]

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
