import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep005')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep005/'
R = BASE + 'renders/'
SP = BASE + 'sprites/'
TIM = json.load(open(BASE + 'timing.json'))
SEG = {s['name']: s for s in TIM}
FONTP = '/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf'
CAPFONT = ImageFont.truetype(FONTP, 118)
INK = (20, 20, 22)
YEL = (255, 214, 0)
CYAN = (120, 230, 255)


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

def shake(frame, amt, T):
    if amt <= 0: return frame
    dx = math.sin(T * 91) * amt; dy = math.cos(T * 77) * amt
    sc = 1 / 1.05
    return frame.transform(frame.size, Image.AFFINE, (sc, 0, W * (1 - sc) / 2 - dx, 0, sc, H * (1 - sc) / 2 - dy), resample=Image.BILINEAR)

def speed_lines(stage, t, box, n=10, col=(255, 255, 255, 150), seed=1):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box
    for i in range(n):
        y = rnd.uniform(y0, y1); L = rnd.uniform(80, 200)
        x = x1 - ((rnd.uniform(0, 1) * (x1 - x0) + t * 1800) % (x1 - x0))
        d.line([(x, y), (x + L, y)], fill=col, width=5)

def arrow(stage, p0, p1, col=YEL, w=16, head=40):
    d = ImageDraw.Draw(stage)
    a = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    q = (p1[0] - math.cos(a) * head * 0.8, p1[1] - math.sin(a) * head * 0.8)
    d.line([p0, q], fill=(15, 15, 15), width=w + 10)
    d.line([p0, q], fill=col, width=w)
    pts = [p1, (q[0] + math.cos(a + 1.57) * head * 0.6, q[1] + math.sin(a + 1.57) * head * 0.6),
           (q[0] + math.cos(a - 1.57) * head * 0.6, q[1] + math.sin(a - 1.57) * head * 0.6)]
    d.polygon(pts, fill=col, outline=(15, 15, 15), width=5)

def sparkle(stage, x, y, r, col=(255, 255, 255)):
    d = ImageDraw.Draw(stage)
    pts = []
    for i in range(8):
        a = i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.28
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    d.polygon(pts, fill=col, outline=INK, width=max(2, int(r * 0.12)))

def toothbrush(stage, x, y, L, ang=0, w=None):
    """toothbrush centred at x,y, length L, rotated ang degrees."""
    w = w or L * 0.09
    im = Image.new('RGBA', (int(L * 1.2), int(L * 0.5)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = im.width / 2, im.height / 2
    d.rounded_rectangle([cx - L / 2, cy - w / 2, cx + L / 2, cy + w / 2], radius=w / 2, fill=(60, 200, 230), outline=INK, width=max(3, int(w * 0.25)))
    bx = cx + L / 2 - L * 0.22
    d.rectangle([bx, cy - w / 2 - w * 1.3, bx + L * 0.2, cy - w / 2], fill=(255, 255, 255), outline=INK, width=max(2, int(w * 0.2)))
    for k in range(6):
        xx = bx + L * 0.2 * (k + 0.5) / 6
        d.line([(xx, cy - w / 2 - w * 1.2), (xx, cy - w / 2)], fill=(170, 220, 255), width=max(1, int(w * 0.12)))
    if ang:
        im = im.rotate(ang, resample=Image.BICUBIC, expand=True)
    stage.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

def find_coeffs(dst, src):
    A = []
    for (x, y), (X, Y) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -X * x, -X * y]); A.append([0, 0, 0, x, y, 1, -Y * x, -Y * y])
    A = np.array(A, float); b = np.array(src, float).reshape(8)
    return np.linalg.solve(A, b).tolist()

def warp_onto(stage, src_im, quad):
    """paste src_im (RGBA) onto stage so its corners land on quad [tl, tr, br, bl]."""
    sw, sh = src_im.size
    co = find_coeffs(quad, [(0, 0), (sw, 0), (sw, sh), (0, sh)])
    out = src_im.transform(stage.size, Image.PERSPECTIVE, co, Image.BICUBIC)
    stage.alpha_composite(out)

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
KEY = {'DIMS', 'LIGHT', 'LANDING', 'FACEPALMS', 'HAUNTED', 'HOUSE', 'BRIGHT', 'SUPERMARKET', 'CONTEST', 'SLOWER', 'TOILETS',
       'MONTH', 'NIGHT', 'DARK', 'PARTY', 'CAVE', 'BAT', 'MAN', 'WHY', 'DIM', 'POWER', 'SURPRISE', 'EVACUATION', 'DRILL', 'EYES',
       'MINUTES', 'ADJUST', 'MOVIE', 'THEATER', 'EARLY', 'SEE', 'WAY', 'OUT', 'GLOWING', 'FLOOR', 'LIGHTS', 'SECONDS', 'BLACK',
       'BUMP', 'TRIP', 'PILE', 'TOILET', 'BRUSH', 'FLASHLIGHT', 'GLOWS'}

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

# ---------- extra cast (passengers) ----------
chars.KINDS.update({
    'pax1': dict(shirt=(200, 70, 110), pants=(50, 50, 60), hat=None, hair=(60, 40, 25)),
    'pax2': dict(shirt=(70, 160, 120), pants=(50, 50, 60), hat=None, hair=(20, 20, 22), glasses=True),
    'pax3': dict(shirt=(230, 190, 60), pants=(50, 50, 60), hat=None, hair=(200, 120, 40)),
    'pax4': dict(shirt=(120, 90, 200), pants=(50, 50, 60), hat=None, hair=(150, 150, 155), mustache=True),
    'pax5': dict(shirt=(90, 160, 90), pants=(50, 50, 60), hat=None, hair=(110, 70, 30), beard=True),
})
PAX = ['pax1', 'pax2', 'pax3', 'pax4', 'pax5']

def shade(im, k, tint=(1.0, 1.0, 1.0)):
    """multiply RGB by k*tint, keep alpha."""
    if k >= 0.999 and tint == (1.0, 1.0, 1.0): return im
    a = np.asarray(im).astype(np.float32)
    a[..., :3] *= np.array(tint, np.float32) * k
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def mixbg(a, b, k):
    if k <= 0: return img(a).copy()
    if k >= 1: return img(b).copy()
    return Image.blend(img(a), img(b), k)

# =============== CABIN (aisle view) ===============
CABIN_CAM = ((4.6, 0.0, 1.62), (-6.0, 0.0, 1.05), 22)
ROWS = [1.2 - 0.9 * i for i in range(9)]
SEATS = [(r, y) for r in range(5, -1, -1) for y in (1.3, -1.3, 0.82, -0.82)]

def passengers(stage, t, expr_fn, k=1.0, tint=(1, 1, 1), talk=False, rows=6):
    """seated passenger busts, far rows first. expr_fn(i) -> expression."""
    for i, (r, y) in enumerate(SEATS):
        if r >= rows: continue
        x = ROWS[r]
        px, py, ppm = proj(*CABIN_CAM, (x + 0.02, y, 0.55))
        hd = chars.head(PAX[(r * 3 + int(y * 10)) % 5], expr_fn(i), talking(t + i * 0.3) if talk else 0, blink(t, i), height=int(ppm * 0.78))
        stage.alpha_composite(shade(hd, k, tint), (int(px - hd.width / 2), int(py - hd.height)))

def aisle_person(stage, kind, expr, pose, x, t, k=1.0, prop=None, talk=False, flip=False, y=0.0):
    px, py, ppm = proj(*CABIN_CAM, (x, y, 0.0))
    c = chars.draw(kind, expr, pose, mouth_open=talking(t) if talk else 0, blink=blink(t), phase=t, height=int(ppm * 1.8), flip=flip, prop=prop)
    c = shade(c, k)
    put(stage, c, px, py)
    return px, py, ppm

def light_panel(stage, x, y, level, k=1.0):
    d = ImageDraw.Draw(stage)
    d.rounded_rectangle([x - 70, y - 150, x + 70, y + 150], radius=22, fill=tuple(int(c * k) for c in (230, 232, 238)), outline=INK, width=8)
    d.rounded_rectangle([x - 14, y - 110, x + 14, y + 110], radius=12, fill=(40, 40, 45))
    sy = lerp(y + 90, y - 90, level)
    d.rounded_rectangle([x - 48, sy - 22, x + 48, sy + 22], radius=10, fill=(255, 214, 0), outline=INK, width=6)
    for j in range(5):
        yy = y - 100 + j * 50
        d.line([(x + 30, yy), (x + 55, yy)], fill=INK, width=4)

def sc_dim(t, d, T):
    td = word_t('dim', 'DIMS') - 0.05
    k = ease((t - td) / 0.9)
    bg = mixbg(R + 'cabin_bright.png', R + 'cabin_dim.png', k)
    lk = lerp(1.0, 0.55, k); tint = (lerp(1, 0.8, k), lerp(1, 0.85, k), 1.0)
    passengers(bg, t, lambda i: 'happy' if k < 0.5 else ('shock' if i % 3 else 'confused'), lk, tint)
    hx, hy, hp = aisle_person(bg, 'pz_hero', 'smug' if k > 0.3 else 'happy', 'point', 2.0, t, lk, y=-0.15)
    light_panel(bg, hx + 300, hy - hp * 1.25, 1 - k, lk)
    if td < t < td + 0.5:
        bubble_text(bg, 'CLICK', hx + 300, hy - hp * 1.25 - 230, 80, color=(255, 255, 255), rot=8, scale=min(1, (t - td) * 8))
    if t > td + 0.9:
        bubble_text(bg, 'LIGHTS DOWN?!', 540, 560, 100, color=YEL, rot=-4, scale=min(1, (t - td - 0.9) * 6))
    z = lerp(1.08, 1.0, ease(t / d))
    return zoom(bg, z, 560, 1150)

# =============== HANGAR line-up ===============
KIND = {'hero': 'pz_hero', 'boss': 'boss', 'rival': 'rival'}
LINE_X = {'hero': 200, 'boss': 540, 'rival': 880}

def facepalm(c, flip):
    """paint a hand over the face of a chars.draw image (pose 'stand')."""
    c = c.copy(); Hh = c.height
    d = ImageDraw.Draw(c)
    cx = c.width / 2
    s = -1 if flip else 1
    sh = (cx + s * 0.1445 * Hh, 0.505 * Hh)
    el = (cx + s * 0.2 * Hh, 0.38 * Hh)
    hand = (cx + s * 0.03 * Hh, 0.24 * Hh)
    w = int(Hh * 0.028)
    for a, b in ((sh, el), (el, hand)):
        d.line([a, b], fill=INK, width=w)
        d.ellipse([a[0] - w / 2, a[1] - w / 2, a[0] + w / 2, a[1] + w / 2], fill=INK)
    r = Hh * 0.07
    d.ellipse([hand[0] - r, hand[1] - r * 0.8, hand[0] + r, hand[1] + r * 0.8], fill=(250, 248, 244), outline=INK, width=max(3, w // 2))
    return c

def hangar_people(stage, t, who_talk=None, exprs=None, poses=None, props=None, flips=None, skip=(), palm=False):
    exprs = exprs or {}; poses = poses or {}; props = props or {}; flips = flips or {}
    for k, x in LINE_X.items():
        if k in skip: continue
        fl = flips.get(k, k == 'rival')
        c = chars.draw(KIND[k], exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=600, flip=fl, prop=props.get(k))
        if k == 'boss' and palm:
            c = facepalm(c, fl)
        put(stage, c, x, 1870)

def ghost(stage, x, y, s, t):
    if s < 0.15: return
    d = ImageDraw.Draw(stage)
    w, h = 120 * s, 150 * s
    pts = [(x - w / 2, y)]
    for i in range(7):
        pts.append((x - w / 2 + i * w / 6, y + h / 2 + (14 * s if i % 2 else 0)))
    pts.append((x + w / 2, y))
    d.polygon(pts, fill=(245, 245, 255), outline=INK)
    d.pieslice([x - w / 2, y - h / 2, x + w / 2, y + h / 2], 180, 360, fill=(245, 245, 255), outline=INK, width=max(3, int(6 * s)))
    d.rectangle([x - w / 2 + 3, y - 2, x + w / 2 - 3, y + h / 2 - 2], fill=(245, 245, 255))
    d.line([(x - w / 2, y), (x - w / 2, y + h / 2)], fill=INK, width=max(3, int(6 * s)))
    d.line([(x + w / 2, y), (x + w / 2, y + h / 2)], fill=INK, width=max(3, int(6 * s)))
    for sx in (-1, 1):
        d.ellipse([x + sx * w * 0.2 - 10 * s, y - h * 0.15 - 14 * s, x + sx * w * 0.2 + 10 * s, y - h * 0.15 + 14 * s], fill=INK)
    d.ellipse([x - 12 * s, y + h * 0.05, x + 12 * s, y + h * 0.05 + 26 * s], fill=INK)

def sc_boss(t, d, T):
    bg = img(R + 'hangar.png').copy()
    tw = word_t('boss', 'WONDERFUL') - 0.1
    hangar_people(bg, t, 'boss' if t > tw else None,
                  {'boss': 'squint' if t < tw else 'angry', 'hero': 'happy', 'rival': 'smug'},
                  {'boss': 'stand' if t < tw else 'point', 'hero': 'stand'}, flips={'boss': True}, palm=t < tw)
    if t < tw:
        bubble_text(bg, 'FACEPALM', 560, 900, 80, color=(255, 255, 255), rot=6, scale=min(1, t * 6))
    else:
        k = min(1, (t - tw) * 6)
        bubble_text(bg, 'HAUNTED', 400, 880, 100, color=(230, 230, 255), rot=-5, scale=k)
        bubble_text(bg, 'HOUSE?!', 400, 995, 100, color=(230, 230, 255), rot=-5, scale=k)
        ghost(bg, 700 + math.sin(t * 3) * 20, 780 + math.sin(t * 4) * 15, 0.9 * k, t)
    z = lerp(1.25, 1.4, ease(t / d))
    return zoom(bg, z, 380, 1250)

def sc_rival(t, d, T):
    bg = img(R + 'hangar.png').copy()
    tm = word_t('rival', 'MY') - 0.1
    laughing = t < tm
    hangar_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'laugh' if laughing else 'smug'},
                  {'rival': 'laugh' if laughing else 'point', 'boss': 'stand'}, flips={'rival': True})
    if laughing:
        bubble_text(bg, 'HA HA!', 860 + math.sin(t * 20) * 6, 1150, 90, rot=8)
    else:
        k = min(1, (t - tm) * 6)
        bubble_text(bg, 'BRIGHT AS A', 740, 940, 70, color=(255, 255, 255), rot=4, scale=k)
        bubble_text(bg, 'SUPERMARKET!', 740, 1040, 84, color=YEL, rot=4, scale=k)
        for j, (ox, oy) in enumerate(((-260, -120), (250, -90), (0, -190))):
            ph = (t * 2 + j * 0.33) % 1
            sparkle(bg, 740 + ox, 1000 + oy, 10 + 22 * math.sin(math.pi * ph), (255, 255, 200))
    z = lerp(1.35, 1.2, ease(t / d))
    return zoom(bg, z, 760, 1300)

def toilet(stage, x, y, s):
    if s < 0.05: return
    d = ImageDraw.Draw(stage)
    lw = max(3, int(8 * s))
    d.rounded_rectangle([x - 70 * s, y - 230 * s, x + 70 * s, y - 120 * s], radius=16 * s, fill=(250, 250, 252), outline=INK, width=lw)
    d.ellipse([x - 120 * s, y - 140 * s, x + 120 * s, y - 60 * s], fill=(250, 250, 252), outline=INK, width=lw)
    d.ellipse([x - 85 * s, y - 125 * s, x + 85 * s, y - 75 * s], fill=(120, 190, 240), outline=INK, width=lw)
    d.polygon([(x - 90 * s, y - 95 * s), (x + 90 * s, y - 95 * s), (x + 55 * s, y), (x - 55 * s, y)], fill=(250, 250, 252), outline=INK)
    d.line([(x - 90 * s, y - 95 * s), (x - 55 * s, y)], fill=INK, width=lw)
    d.line([(x + 90 * s, y - 95 * s), (x + 55 * s, y)], fill=INK, width=lw)
    d.line([(x - 55 * s, y), (x + 55 * s, y)], fill=INK, width=lw)
    # stink lines
    for j in (-1, 0, 1):
        xx = x + j * 50 * s
        d.arc([xx - 20 * s, y - 330 * s, xx + 20 * s, y - 250 * s], 90, 270, fill=(120, 170, 60), width=lw)
        d.arc([xx - 20 * s, y - 410 * s, xx + 20 * s, y - 330 * s], 270, 90, fill=(120, 170, 60), width=lw)

def sc_stakes(t, d, T):
    bg = img(R + 'hangar.png').copy()
    tf = word_t('stakes', "WHOEVER'S") - 0.1
    tc = word_t('stakes', 'CLEANS') - 0.1
    hangar_people(bg, t, 'boss', {'boss': 'angry', 'hero': 'worried' if t > tc else 'neutral', 'rival': 'smug' if t < tc + 1.0 else 'worried'},
                  {'boss': 'arms_up' if t < tf else 'point', 'hero': 'stand', 'rival': 'hips'}, flips={'boss': t > tf})
    if 0.3 < t < tf:
        bubble_text(bg, 'CONTEST!', 540, 900, 150, color=(255, 80, 60), rot=-6, scale=min(1, (t - 0.3) * 6))
    if t >= tf:
        k = min(1, (t - tf) * 5)
        bubble_text(bg, 'SLOWEST OFF THE PLANE =', 540, 600, 58, color=(255, 255, 255), rot=-3, scale=k)
        if t > tc:
            k2 = min(1, (t - tc) * 5)
            bubble_text(bg, 'TOILET DUTY', 540, 705, 90, color=YEL, rot=-3, scale=k2)
            toilet(bg, 540 + math.sin(t * 10) * 8, 1190, 0.95 * ease(k2))
            if t > tc + 1.0:
                bubble_text(bg, '1 MONTH!', 830, 1000, 70, color=(255, 120, 90), rot=8, scale=min(1, (t - tc - 1.0) * 5))
    z = lerp(1.0, 1.08, ease(t / d))
    return zoom(bg, z, 540, 1250)

# =============== PLANES (side sprites, 30 px/m, axis at (570, 225), nose -> right) ===============
@lru_cache(maxsize=600)
def _plane(name, gear, s100, tilt):
    im = img(SP + 'side_%s%s.png' % (name, '_gear' if gear else ''))
    s = s100 / 100
    im2 = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    if tilt:
        im2 = im2.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return im2

def put_plane(stage, name, x, y, ppm, tilt=0.0, gear=False):
    im = _plane(name, gear, int(round(ppm / 30 * 100)), round(tilt))
    stage.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

def win_screen(x, y, ppm, tilt, k_from_center):
    a = math.radians(tilt)
    lx, lz = k_from_center * ppm, 0.42 * ppm
    return x + lx * math.cos(a) - lz * math.sin(a), y - (lx * math.sin(a) + lz * math.cos(a))

WIN_K = [-10.5 + 0.95 * i for i in range(21)]

def window_glow(stage, x, y, ppm, tilt, k=1.0, party=None):
    if k <= 0.02: return
    ov = Image.new('RGBA', stage.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for i, wk in enumerate(WIN_K):
        sx, sy = win_screen(x, y, ppm, tilt, wk)
        col = (255, 230, 120)
        if party is not None:
            col = [(255, 90, 200), (90, 220, 255), (255, 230, 90), (120, 255, 120)][(i + int(party * 6)) % 4]
        r = ppm * 0.5
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(*col, int(70 * k)))
        d.rounded_rectangle([sx - ppm * 0.17, sy - ppm * 0.24, sx + ppm * 0.17, sy + ppm * 0.24], radius=ppm * 0.1, fill=(*col, int(255 * k)))
    stage.alpha_composite(ov)

RUNWAY_CAM = ((0, -70, 2.5), (0, 0, 9), 30)
HIGH_CAM = ((0, -80, 6), (0, 0, 0), 30)

def flying(t, x0, y0, z0, vx=0.0, bob_seed=0.0):
    x = x0 + vx * t
    z = z0 + math.sin(t * 1.3 + bob_seed) * 0.6
    return proj(*HIGH_CAM, (x, y0, z))

@lru_cache(maxsize=4)
def stars():
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); rnd = random.Random(3)
    for i in range(140):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H * 0.55); r = rnd.uniform(1.5, 3.5)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, int(rnd.uniform(120, 255))))
    return im

def night_bg(name):
    bg = img(R + name).copy()
    bg.alpha_composite(stars())
    return bg

def bat(stage, x, y, s, t):
    d = ImageDraw.Draw(stage)
    f = math.sin(t * 25) * 0.5
    for sx in (-1, 1):
        d.polygon([(x, y), (x + sx * 40 * s, y - (25 + 25 * f) * s), (x + sx * 75 * s, y - 5 * s), (x + sx * 55 * s, y + 5 * s), (x + sx * 35 * s, y), (x + sx * 20 * s, y + 10 * s)], fill=(25, 20, 30))
    d.ellipse([x - 12 * s, y - 14 * s, x + 12 * s, y + 14 * s], fill=(25, 20, 30))
    d.ellipse([x - 7 * s, y - 6 * s, x - 2 * s, y - 1 * s], fill=(255, 220, 80)); d.ellipse([x + 2 * s, y - 6 * s, x + 7 * s, y - 1 * s], fill=(255, 220, 80))

def sc_fly(t, d, T):
    bg = night_bg('sky_high.png')
    th = word_t('fly', 'HIS') - 0.1
    tw = word_t('fly', 'WHILE') - 0.1
    hx, hy, hp = flying(t, -8, 30, -6, 0.6, 0.0)
    rx, ry, rp = flying(t, 8, 60, 6, 0.9, 1.7)
    put_plane(bg, 'rival', rx, ry, rp, 1)
    window_glow(bg, rx, ry, rp, 1, 1.0, party=t if t > tw else None)
    put_plane(bg, 'hero', hx, hy, hp, 1)
    fr = zoom(bg, 1.5, 560, (hy + ry) / 2 + 250)
    speed_lines(fr, t, (0, 300, 1080, 1300), n=12, col=(200, 210, 255, 90))
    if t < th:
        bubble_text(fr, 'NIGHT FLIGHT', 540, 1000, 100, color=(200, 215, 255), rot=-3, scale=min(1, t * 5))
    elif t < tw:
        k = ease((t - th) / 0.3); r = int(220 * k)
        if r > 20:
            def content(im, rr):
                ImageDraw.Draw(im).rectangle([0, 0, im.width, im.height], fill=(18, 22, 45))
                for j, (kind, ex) in enumerate((('pax1', 'angry'), ('pax4', 'worried'))):
                    hd = shade(chars.head(kind, ex, talking(t + j * 0.4), False, height=int(rr * 1.1)), 0.55, (0.8, 0.85, 1.0))
                    im.alpha_composite(hd, (int(rr * (0.05 + j * 0.85)), int(2 * rr - hd.height + 10)))
            magnifier(fr, 300, 1060, r, content)
            bubble_text(fr, 'GRUMBLE', 300, 1060 - r - 40, 70, color=(200, 215, 255), rot=4, scale=k)
    else:
        k = ease((t - tw) / 0.3); r = int(220 * k)
        if r > 20:
            def content(im, rr):
                ImageDraw.Draw(im).rectangle([0, 0, im.width, im.height], fill=(255, 235, 160))
                dd = ImageDraw.Draw(im)
                for j in range(14):
                    ang = j / 14 * 2 * math.pi + t
                    dd.ellipse([rr + math.cos(ang) * rr * 0.8 - 9, rr * 0.6 + math.sin(ang) * rr * 0.4 - 9, rr + math.cos(ang) * rr * 0.8 + 9, rr * 0.6 + math.sin(ang) * rr * 0.4 + 9],
                               fill=[(255, 90, 200), (90, 220, 255), (120, 255, 120)][j % 3])
                for j, kind in enumerate(('pax3', 'pax2')):
                    hd = chars.head(kind, 'laugh', 1, False, height=int(rr * 1.1))
                    im.alpha_composite(hd, (int(rr * (0.05 + j * 0.85)), int(2 * rr - hd.height + 10 + math.sin(t * 12 + j) * 8)))
            magnifier(fr, 780, 1060, r, content)
            bubble_text(fr, 'PARTY!', 780, 1060 - r - 40, 90, color=(255, 120, 220), rot=-4, scale=k)
    return fr

def sc_mock(t, d, T):
    bg = night_bg('sky_high.png')
    t0 = t + SEG['fly']['dur']
    hx, hy, hp = flying(t0, -8, 30, -6, 0.6, 0.0)
    rx, ry, rp = flying(t0, 8, 60, 6, 0.9, 1.7)
    put_plane(bg, 'rival', rx, ry, rp, 1)
    window_glow(bg, rx, ry, rp, 1, 1.0, party=t)
    put_plane(bg, 'hero', hx, hy, hp, 1)
    d_ = ImageDraw.Draw(bg)
    for i in range(3):
        ph = (t * 1.5 + i / 3) % 1
        cx_, cy_ = lerp(rx, hx, ph), lerp(ry, hy, ph)
        rr = 12 + 8 * i
        d_.arc([cx_ - rr, cy_ - rr, cx_ + rr, cy_ + rr], 120, 240, fill=(255, 255, 255), width=3)
    fr = zoom(bg, 1.5, 560, (hy + ry) / 2 + 250)
    tb = word_t('mock', 'BAT') - 0.1
    if t > tb:
        for j in range(6):
            u = (t - tb) * 1.2 + j * 0.15
            bat(fr, 250 + j * 60 + u * 220 + math.sin(u * 7 + j) * 30, 700 - u * 200 - j * 25, 1.2, t + j)
    k = ease(t / 0.3)
    r = int(190 * k)
    if r > 20:
        def content(im, rr):
            ImageDraw.Draw(im).rectangle([0, 0, im.width, im.height], fill=(255, 190, 120))
            hd = chars.head('rival', 'laugh' if int(t * 2) % 2 == 0 else 'smug', talking(t), False, height=int(rr * 1.7))
            im.alpha_composite(hd, (int(rr - hd.width / 2), int(2 * rr - hd.height + 10)))
            ImageDraw.Draw(im).rounded_rectangle([rr * 1.35, rr * 0.9, rr * 1.55, rr * 1.4], radius=8, fill=(40, 40, 45))
        magnifier(fr, 820, 1030, r, content)
    if t > 0.6:
        bubble_text(fr, 'FLYING CAVE!', 520, 160, 96, color=(255, 255, 255), rot=-5, scale=min(1, (t - 0.6) * 6))
    if t > tb:
        bubble_text(fr, 'BAT MAN!', 540, 290, 110, color=YEL, rot=4, scale=min(1, (t - tb) * 6))
    return fr

def sc_question(t, d, T):
    bg = img(R + 'cabin_dim.png').copy()
    passengers(bg, t, lambda i: 'confused' if i % 2 else 'worried', 0.55, (0.8, 0.85, 1.0))
    k = ease(t / 0.35)
    bubble_text(bg, '?', 540 + math.sin(t * 5) * 10, 620, 380, color=YEL, rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * k)
    bubble_text(bg, 'WHY DIM?', 540, 900, 110, color=(255, 255, 255), rot=-3, scale=min(1, max(0, t - 0.4) * 5))
    return zoom(bg, lerp(1.0, 1.12, ease(t / d)), 540, 1000)

# =============== LANDING (night runway) ===============
def land_track(t, y_runway, x_end, t_land, t_stop, dist=70.0):
    v0 = 2 * dist / t_stop
    u = min(t, t_stop)
    x = x_end - dist + v0 * u - 0.5 * (v0 / t_stop) * u * u
    alt = max(0.0, t_land - t) * 4.0
    tilt = 4.0 if t < t_land else max(0.0, 4.0 - (t - t_land) * 8)
    gx, gy, ppm = proj(*RUNWAY_CAM, (x, y_runway, 3.0 + alt))
    return gx, gy, ppm, tilt

def boss_mag(fr, t, x, y, r, expr='angry', prop=None):
    def content(im, rr):
        ImageDraw.Draw(im).rectangle([0, 0, im.width, im.height], fill=(255, 120, 100))
        hd = chars.head('boss', expr, talking(t), False, height=int(rr * 1.7))
        im.alpha_composite(hd, (int(rr - hd.width / 2), int(2 * rr - hd.height + 10)))
        if prop == 'lever':
            dd = ImageDraw.Draw(im)
            dd.rectangle([rr * 1.45, rr * 0.9, rr * 1.75, rr * 1.6], fill=(60, 60, 65), outline=INK, width=5)
            dd.line([(rr * 1.6, rr * 1.2), (rr * 1.85, rr * 0.75 if t % 1 < 0.5 else rr * 1.5)], fill=INK, width=12)
    magnifier(fr, x, y, r, content)

def sc_land(t, d, T):
    bg = night_bg('runway.png')
    tc = word_t('land', 'CUTS') - 0.1
    ts = word_t('land', 'SURPRISE') - 0.1
    on = 0.0 if t > tc + 0.5 else 1.0
    rx, ry, rp, rt = land_track(t, 28.0, 22.0, 1.2, 2.8)
    put_plane(bg, 'rival', rx, ry, rp, rt, gear=True)
    window_glow(bg, rx, ry, rp, rt, on)
    hx, hy, hp, ht = land_track(t, 0.0, -10.0, 1.4, 3.0)
    put_plane(bg, 'hero', hx, hy, hp, ht, gear=True)
    window_glow(bg, hx, hy, hp, ht, 0.35 * on, None)
    fr = zoom(bg, 1.25, 560, 950)
    if t < tc:
        if 1.1 < t < 2.0:
            bubble_text(fr, 'SCREECH!', 540, 850, 90, color=(255, 255, 255), rot=-4, scale=min(1, (t - 1.1) * 6))
        if t < 1.1:
            speed_lines(fr, t, (0, 900, 1080, 1100), n=8, col=(255, 255, 255, 120))
    else:
        k = ease((t - tc) / 0.3)
        r = int(200 * k)
        if r > 20:
            boss_mag(fr, t, 300, 400, r, 'angry', 'lever')
        if t > tc + 0.5:
            bubble_text(fr, 'POWER OFF!', 720, 660, 90, color=(255, 255, 255), rot=6, scale=min(1, (t - tc - 0.5) * 6))
        if t > ts:
            fl = 0.5 + 0.5 * math.sin((t - ts) * 14)
            ov = Image.new('RGBA', fr.size, (255, 30, 30, int(60 * fl)))
            fr.alpha_composite(ov)
            bubble_text(fr, 'SURPRISE', 540, 860, 110, color=YEL, rot=-5, scale=min(1, (t - ts) * 6))
            bubble_text(fr, 'EVACUATION DRILL!', 540, 975, 78, color=(255, 90, 70), rot=-5, scale=min(1, (t - ts - 0.2) * 6))
        if tc + 0.5 < t < tc + 0.85:
            fr = shake(fr, 6, T)
    return fr

# =============== EXPLAINER panels ===============
@lru_cache(maxsize=2)
def dark_blur():
    return shade(img(R + 'cabin_dark.png'), 0.8).filter(ImageFilter.GaussianBlur(14))

def eye(stage, x, y, w, pupil, t, lid=0.0):
    d = ImageDraw.Draw(stage)
    h = w * 0.55
    d.ellipse([x - w / 2, y - h / 2, x + w / 2, y + h / 2], fill=(255, 255, 255), outline=INK, width=max(4, int(w * 0.03)))
    ir = h * 0.42
    d.ellipse([x - ir, y - ir, x + ir, y + ir], fill=(70, 150, 220), outline=INK, width=max(3, int(w * 0.02)))
    pr = ir * lerp(0.22, 0.85, pupil)
    d.ellipse([x - pr, y - pr, x + pr, y + pr], fill=(15, 15, 18))
    d.ellipse([x - ir * 0.45, y - ir * 0.55, x - ir * 0.15, y - ir * 0.25], fill=(255, 255, 255))

def clock(stage, x, y, r, t):
    d = ImageDraw.Draw(stage)
    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255), outline=INK, width=8)
    for j in range(12):
        a = j / 12 * 2 * math.pi
        d.line([(x + math.cos(a) * r * 0.8, y + math.sin(a) * r * 0.8), (x + math.cos(a) * r * 0.92, y + math.sin(a) * r * 0.92)], fill=INK, width=4)
    a = t * 4 - math.pi / 2
    d.line([(x, y), (x + math.cos(a) * r * 0.75, y + math.sin(a) * r * 0.75)], fill=(220, 40, 40), width=8)
    a2 = t * 0.4 - math.pi / 2
    d.line([(x, y), (x + math.cos(a2) * r * 0.5, y + math.sin(a2) * r * 0.5)], fill=INK, width=10)
    d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=INK)

def panel(stage, box, fill=(250, 246, 235, 245)):
    d = ImageDraw.Draw(stage)
    d.rounded_rectangle(box, radius=40, fill=fill, outline=INK, width=8)

def theater(stage, box, k, t):
    """dark movie theater; rows of seats and people fade in as eyes adjust (k 0..1)."""
    x0, y0, x1, y1 = box
    th = Image.new('RGBA', (x1 - x0, y1 - y0), (8, 8, 12, 255))
    d = ImageDraw.Draw(th)
    w, h = th.size
    d.rectangle([w * 0.1, h * 0.06, w * 0.9, h * 0.3], fill=(170, 200, 255))
    lay = Image.new('RGBA', th.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    for rrow in range(3):
        yy = h * (0.5 + rrow * 0.17)
        for c in range(6):
            xx = w * (0.12 + c * 0.152)
            dl.rounded_rectangle([xx - w * 0.06, yy, xx + w * 0.06, yy + h * 0.14], radius=12, fill=(150, 40, 50, 255))
            if (c + rrow) % 2 == 0:
                hd = chars.head(PAX[(c + rrow) % 5], 'happy', 0, False, height=int(h * 0.17))
                lay.alpha_composite(hd, (int(xx - hd.width / 2), int(yy - hd.height * 0.55)))
    a = lay.getchannel('A').point(lambda v: int(v * lerp(0.0, 0.9, k)))
    lay.putalpha(a)
    th.alpha_composite(lay)
    m = Image.new('L', th.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=30, fill=255)
    stage.paste(th, (x0, y0), m)
    ImageDraw.Draw(stage).rounded_rectangle(box, radius=30, outline=INK, width=8)

def sc_eyes(t, d, T):
    bg = dark_blur().copy()
    tl = word_t('eyes', 'LIKE') - 0.1
    if t < tl:
        panel(bg, (60, 330, 1020, 1250))
        pk = ease(t / tl)
        eye(bg, 540, 640, 640, pk, t)
        clock(bg, 540, 1010, 170, t)
        bubble_text(bg, 'EYES NEED', 540, 200, 90, color=(255, 255, 255), rot=-3, scale=min(1, t * 5))
        bubble_text(bg, 'MINUTES', 860, 1180, 80, color=YEL, rot=8, scale=min(1, max(0, t - 0.6) * 5))
    else:
        u = t - tl
        theater(bg, (60, 330, 1020, 1250), ease(u / (d - tl - 0.3)), t)
        eye(bg, 860, 400, 260, 0.3 + 0.7 * ease(u / (d - tl)), t)
        bubble_text(bg, 'MOVIE THEATER', 540, 200, 90, color=YEL, rot=-3, scale=min(1, u * 5))
    return bg

@lru_cache(maxsize=4)
def view_crop(kind, w, h):
    src = img(R + 'cabin_dark.png')
    c = src.crop((90, 500, 990, 500 + int(900 * h / w))).resize((w, h), Image.LANCZOS)
    if kind == 'see':
        a = np.asarray(c).astype(np.float32); a[..., :3] = np.clip(a[..., :3] * 1.5 + 6, 0, 255)
        return Image.fromarray(a.astype(np.uint8))
    return shade(c, 0.07)

def sc_early(t, d, T):
    bg = dark_blur().copy()
    ts = word_t('early', 'SO') - 0.1
    tw = word_t('early', 'WAY') - 0.1
    PW_, PH_ = 940, 560
    boxes = [(70, 240), (70, 900)]
    labels = [('BRIGHT CABIN', (255, 255, 255), 0.15, 'black'), ('DIM CABIN', YEL, 0.9, 'see')]
    for j, ((x0, y0), (lab, col, pup, kind)) in enumerate(zip(boxes, labels)):
        kin = ease((t - j * 0.5) / 0.4)
        if kin <= 0: continue
        v = view_crop(kind, PW_, PH_).copy()
        if t < ts:
            v = shade(img(R + 'cabin_dim.png').crop((90, 500, 990, 500 + int(900 * PH_ / PW_))).resize((PW_, PH_)), 1.0)
        m = Image.new('L', v.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, PW_ - 1, PH_ - 1], radius=30, fill=255)
        if kin < 1:
            m = m.point(lambda a_: int(a_ * kin))
        bg.paste(v, (x0, y0), m)
        dd = ImageDraw.Draw(bg)
        dd.rounded_rectangle([x0, y0, x0 + PW_, y0 + PH_], radius=30, outline=INK, width=8)
        bubble_text(bg, lab, x0 + 300, y0 - 10, 64, color=col, rot=-2, scale=kin)
        p = pup if t > j * 0.5 + 0.2 else 0.3
        eye(bg, x0 + PW_ - 150, y0 + 110, 220, p, t)
        if t > ts:
            if kind == 'black':
                bubble_text(bg, '???', x0 + PW_ / 2, y0 + PH_ / 2, 150, color=(255, 255, 255), rot=math.sin(t * 6) * 6, scale=min(1, (t - ts) * 5))
            elif t > tw:
                arrow(bg, (x0 + PW_ / 2 - 150, y0 + PH_ - 60), (x0 + PW_ / 2 - 10, y0 + 200), col=(120, 255, 120), w=26, head=60)
                bubble_text(bg, 'WAY OUT!', x0 + 260, y0 + PH_ - 70, 80, color=(120, 255, 120), rot=-4, scale=min(1, (t - tw) * 5))
    if t > ts:
        bubble_text(bg, 'POWER OFF:', 540, 140, 80, color=(255, 255, 255), rot=-2, scale=min(1, (t - ts) * 5))
    else:
        bubble_text(bg, 'ADJUST EARLY', 540, 140, 90, color=YEL, rot=-2, scale=min(1, t * 5))
    return bg

# =============== ESCAPE ===============
def slide_people(fr_stage, t, x_door, y_door, x_gnd, y_gnd, ppm):
    d = ImageDraw.Draw(fr_stage)
    poly = [(x_door - 0.4 * ppm, y_door), (x_door + 0.5 * ppm, y_door), (x_gnd + 0.9 * ppm, y_gnd), (x_gnd - 0.7 * ppm, y_gnd)]
    d.polygon(poly, fill=(255, 205, 30), outline=INK)
    d.line([poly[0], poly[3]], fill=INK, width=5); d.line([poly[1], poly[2]], fill=INK, width=5)
    for j in range(8):
        ph = (t * 1.6 - j * 0.22)
        if ph < 0: continue
        if ph < 1:
            x = lerp(x_door, x_gnd, ph); y = lerp(y_door, y_gnd, ph) - ppm * 0.9
            c = chars.head(PAX[j % 5], 'happy', 1, False, height=int(ppm * 1.4))
            fr_stage.alpha_composite(c, (int(x - c.width / 2), int(y - c.height / 2)))
        else:
            q = ph - 1
            x = x_gnd + q * ppm * 6; y = y_gnd
            if x < W + 60:
                c = chars.draw(PAX[j % 5], 'happy', 'wave', 0, False, t, height=int(ppm * 1.9))
                put(fr_stage, c, x, y)

def sc_escape(t, d, T):
    tsl = word_t('escape', 'SLIDE') - 0.1
    if t < tsl:
        bg = img(R + 'cabin_dark.png').copy()
        # passengers walking down the glowing aisle toward the camera
        for j in range(5):
            x = -1.5 + (t * 2.2) - j * 1.5
            if -7 < x < 2.0:
                aisle_person(bg, PAX[j], 'happy', 'stand', x, t + j, 0.55, y=0.18 * (1 if j % 2 else -1))
        bubble_text(bg, 'GLOWING FLOOR LIGHTS', 540, 560, 70, color=(255, 210, 110), rot=-3, scale=min(1, t * 5))
        for s in (-1, 1):
            arrow(bg, (540 + s * 260, 1650), (540 + s * 140, 1300), col=(255, 210, 110), w=12, head=34)
        return zoom(bg, lerp(1.05, 1.15, ease(t / tsl)), 540, 1150)
    u = t - tsl
    bg = night_bg('runway.png')
    hx, hy, hp = proj(*RUNWAY_CAM, (-5.0, 0.0, 3.0))
    put_plane(bg, 'hero', hx, hy, hp, 0, gear=True)
    dx, dy = win_screen(hx, hy, hp, 0, 11.0)
    _, gy, _ = proj(*RUNWAY_CAM, (5.0, 0.0, 0.0))
    z = 2.6; zc = (dx + 2 * hp, hy + 40)
    fr = zoom(bg, z, *zc)
    cw, ch = W / z, H / z
    x0 = min(max(zc[0] - cw / 2, 0), W - cw); y0 = min(max(zc[1] - ch / 2, 0), H - ch)
    tr = lambda X, Y: ((X - x0) * z, (Y - y0) * z)
    ddx, ddy = tr(dx, dy + 0.6 * hp); gx, gyy = tr(dx + 5.5 * hp, gy)
    slide_people(fr, u * 1.3, ddx, ddy, gx, gyy, hp * z)
    secs = min(9, int(u * 4))
    bubble_text(fr, '0:%02d' % secs, 820, 300, 120, color=(120, 255, 120), rot=4)
    bubble_text(fr, 'WHEEE!', 380, 360, 90, color=YEL, rot=-6, scale=min(1, u * 5))
    return fr

# =============== BLIND (rival's cabin) ===============
def eyes_pair(stage, x, y, s, look, t, k=1.0):
    d = ImageDraw.Draw(stage)
    for sx in (-1, 1):
        ex = x + sx * 26 * s
        d.ellipse([ex - 18 * s, y - 24 * s, ex + 18 * s, y + 24 * s], fill=(255, 255, 255))
        d.ellipse([ex - 8 * s + look * 9 * s, y - 8 * s, ex + 8 * s + look * 9 * s, y + 8 * s], fill=(0, 0, 0))

def stars_ring(stage, x, y, r, t):
    for j in range(4):
        a = t * 5 + j * math.pi / 2
        sparkle(stage, x + math.cos(a) * r, y + math.sin(a) * r * 0.35, 18, YEL)

def sc_blind(t, d, T):
    tb = word_t('blind', 'THEY') - 0.1
    tp = word_t('blind', 'PILE') - 0.1
    if t < tp:
        bg = Image.new('RGBA', (W, H), (4, 4, 8, 255))
        rnd = random.Random(8)
        pos = [(rnd.uniform(180, 900), rnd.uniform(600, 1300)) for _ in range(7)]
        for j, (x, y) in enumerate(pos):
            if t > tb:
                x = lerp(x, 540 + (j - 3) * 40, ease((t - tb) / 1.0)); y = lerp(y, 950 + (j % 2) * 60, ease((t - tb) / 1.0))
            look = math.sin(t * 3 + j * 1.7)
            if not (int(t * 3 + j) % 7 == 0):
                eyes_pair(bg, x, y, 1.3, look, t)
        if t < tb:
            bubble_text(bg, 'WHO TURNED OFF THE WORLD?!', 540, 420, 52, color=(255, 255, 255), rot=-3, scale=min(1, t * 5))
            bubble_text(bg, 'PITCH BLACK', 540, 300, 90, color=(255, 120, 90), rot=3, scale=min(1, t * 5))
        else:
            u = t - tb
            for j, (w_, x, y, r) in enumerate((('BONK!', 330, 700, -8), ('OUCH!', 760, 820, 8), ('BUMP!', 420, 1240, 5))):
                if u > 0.5 + j * 0.45:
                    bubble_text(bg, w_, x, y, 110, color=YEL if j != 1 else (255, 120, 90), rot=r, scale=min(1, (u - 0.5 - j * 0.45) * 6))
            if 0.5 < u < 0.8 or 0.95 < u < 1.2 or 1.4 < u < 1.65:
                bg = shake(bg, 9, T)
        return bg
    u = t - tp
    bg = shade(img(R + 'cabin_dark.png'), 0.55).copy()
    px, py, ppm = proj(*CABIN_CAM, (0.4, 0.0, 0.0))
    # pile of passengers lying across the aisle
    for j in range(5):
        c = chars.draw(PAX[j], 'shock' if j % 2 else 'squint', 'arms_up' if j % 2 else 'stand', 0, False, t, height=int(ppm * 1.7))
        c = c.rotate(90 if j % 2 else -90, expand=True, resample=Image.BICUBIC)
        c = shade(c, 0.85)
        bg.alpha_composite(c, (int(px - c.width / 2 + (j - 2) * 70), int(py - c.height - j * ppm * 0.28 + 40)))
    rv = chars.head('rival', 'shock', 0, False, height=int(ppm * 0.9))
    bg.alpha_composite(rv, (int(px - rv.width / 2 + 260), int(py - rv.height + 30)))
    stars_ring(bg, px, py - ppm * 1.7, 120, t)
    bubble_text(bg, 'PILE UP!', 540, 560, 130, color=YEL, rot=-6, scale=min(1, u * 6))
    fr = zoom(bg, 1.15, px, py - ppm * 0.8)
    if u < 0.3: fr = shake(fr, 10, T)
    return fr

# =============== ENDING ===============
def toilet_brush(stage, x, y, L, ang):
    im = Image.new('RGBA', (int(L * 1.4), int(L * 1.4)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); cx, cy = im.width / 2, im.height / 2
    d.line([(cx, cy + L / 2), (cx, cy - L / 2 + L * 0.2)], fill=INK, width=int(L * 0.09) + 8)
    d.line([(cx, cy + L / 2), (cx, cy - L / 2 + L * 0.2)], fill=(250, 250, 250), width=int(L * 0.09))
    r = L * 0.16
    d.ellipse([cx - r, cy - L / 2 - r * 0.2, cx + r, cy - L / 2 + r * 1.8], fill=(90, 200, 230), outline=INK, width=6)
    for j in range(8):
        a = j / 8 * 2 * math.pi
        d.line([(cx, cy - L / 2 + r * 0.8), (cx + math.cos(a) * r * 1.25, cy - L / 2 + r * 0.8 + math.sin(a) * r * 1.25)], fill=INK, width=4)
    im = im.rotate(ang, resample=Image.BICUBIC)
    stage.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

def flashlight(stage, x, y, L, ang, on, target=None):
    a = math.radians(ang)
    ux, uy = math.cos(a), -math.sin(a)
    tip = (x + ux * L / 2, y + uy * L / 2); tail = (x - ux * L / 2, y - uy * L / 2)
    if on and target:
        ov = Image.new('RGBA', stage.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        px_, py_ = -uy, ux
        tx, ty = target
        d.polygon([(tip[0] + px_ * 20, tip[1] + py_ * 20), (tip[0] - px_ * 20, tip[1] - py_ * 20), (tx - px_ * 170, ty - py_ * 170), (tx + px_ * 170, ty + py_ * 170)], fill=(255, 245, 170, 110))
        stage.alpha_composite(ov)
    d = ImageDraw.Draw(stage)
    d.line([tail, tip], fill=INK, width=int(L * 0.3) + 10)
    d.line([tail, tip], fill=(200, 40, 40), width=int(L * 0.3))
    d.ellipse([tip[0] - L * 0.2, tip[1] - L * 0.2, tip[0] + L * 0.2, tip[1] + L * 0.2], fill=(255, 245, 170) if on else (160, 160, 160), outline=INK, width=6)

def sc_brush(t, d, T):
    bg = night_bg('runway.png')
    rx, ry, rp = proj(*RUNWAY_CAM, (8.0, 28.0, 3.0))
    put_plane(bg, 'rival', rx, ry, rp, 0, gear=True)
    fr = zoom(bg, 1.15, 540, 900)
    ov = Image.new('RGBA', fr.size, (0, 0, 20, 70)); fr.alpha_composite(ov)
    tf = word_t('brush', 'FLASHLIGHT') - 0.1
    end = SEG['brush']['dur']
    bx, rx_ = 330, 790
    boss = chars.draw('boss', 'smug', 'point', mouth_open=talking(t) if t < end else 0, blink=blink(t), phase=t, height=760, flip=False)
    put(fr, boss, bx, 1900)
    rv = chars.draw('rival', 'worried' if t < end + 0.3 else 'shock', 'stand', 0, blink(t, 2), t, height=760, flip=True)
    put(fr, rv, rx_ + (math.sin(t * 30) * 4 if t > end else 0), 1880)
    # boss hands the brush over
    k = ease((t - 0.3) / 1.0)
    hx, hy = lerp(bx + 200, rx_ - 150, k), lerp(1520, 1620, k)
    toilet_brush(fr, hx, hy - 60, 260, -20 + 10 * math.sin(t * 3))
    if t > 0.8:
        bubble_text(fr, 'TOILET BRUSH', 540, 520, 90, color=YEL, rot=-4, scale=min(1, (t - 0.8) * 5))
    if t > tf:
        u = t - tf
        on = u > 0.5
        fx, fy = lerp(bx + 200, rx_ - 130, ease(u / 0.5)), 1640
        flashlight(fr, fx, fy, 130, 60 if on else 0, on, target=(rx_, 1400) if on else None)
        bubble_text(fr, '+ FLASHLIGHT', 540, 640, 80, color=(255, 255, 255), rot=4, scale=min(1, u * 5))
        if on:
            bubble_text(fr, 'CLICK', fx + 60, fy - 150, 60, color=(255, 245, 170), rot=10, scale=min(1, (u - 0.5) * 6))
    return fr

SCENES = [('dim', sc_dim), ('boss', sc_boss), ('rival', sc_rival), ('stakes', sc_stakes), ('fly', sc_fly),
          ('mock', sc_mock), ('question', sc_question), ('land', sc_land), ('eyes', sc_eyes), ('early', sc_early),
          ('escape', sc_escape), ('blind', sc_blind), ('brush', sc_brush)]

def magnifier(stage, cx, cy, r, content_fn):
    im = Image.new('RGBA', (2 * r, 2 * r), (0, 0, 0, 0))
    content_fn(im, r)
    mask = Image.new('L', im.size, 0); ImageDraw.Draw(mask).ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=255)
    stage.paste(im, (int(cx - r), int(cy - r)), mask)
    d = ImageDraw.Draw(stage)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=INK, width=16)
    d.ellipse([cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6], outline=(255, 255, 255), width=5)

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
