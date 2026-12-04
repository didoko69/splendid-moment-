import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep006')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep006/'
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
KEY = {'STONES', 'SHARP', 'UGLY', 'RUBBLE', 'DIRT', 'SMOOTH', 'FLAT', 'TEST', 'FREIGHT', 'TRAIN', 'TOOTHBRUSH', 'ROCK',
       'PEBBLE', 'WHY', 'STORM', 'RAIN', 'WATER', 'GAPS', 'STRAINER', 'KITCHEN', 'LOCK', 'SLIDE', 'SINK', 'WOBBLE',
       'SOUP', 'BEND', 'SINKS', 'MUD', 'FAILS', 'SCRUBS'}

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

# =============== SCENES ===============
SITE_CAM = ((4.2, -7.5, 2.1), (-0.4, 4.0, 0.6), 26)

def sc_shovel(t, d, T):
    bg = img(R + 'site.png').copy()
    fx, fy, fp = proj(*SITE_CAM, (1.9, -3.3, 0.0))
    hero = chars.draw('pz_hero', 'happy' if t < d * 0.6 else 'smug', 'dig', blink=blink(t), phase=t, height=int(fp * 1.85), prop='shovel', flip=True)
    tx, ty, _ = proj(*SITE_CAM, (-0.6, -0.5, 0.5))
    sx, sy = fx - fp * 0.95, fy - fp * 0.3
    dd = ImageDraw.Draw(bg)
    rnd = random.Random(4)
    for i in range(22):
        ph = (t * 1.3 + i / 22) % 1.0
        ox, oy = rnd.uniform(-40, 40), rnd.uniform(-20, 20)
        x = lerp(sx, tx + ox, ph); y = lerp(sy, ty + oy, ph) - math.sin(math.pi * ph) * 160
        r = rnd.uniform(9, 16)
        c = rnd.choice([(120, 118, 115), (150, 147, 140), (95, 93, 92)])
        dd.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=c, outline=(25, 25, 25), width=3)
    put(bg, hero, fx, fy)
    z = lerp(1.55, 1.25, ease(t / d))
    zcx = (sx + fx) / 2
    tcx = min(max(zcx, W / (2 * z)), W - W / (2 * z))
    if int(t * 3) % 2 == 0 and t < d * 0.55:
        bubble_text(bg, 'SHOVEL!', tcx, fy - fp * 2.3, 80, color=(255, 255, 255), rot=8)
    if t > d * 0.55:
        bubble_text(bg, 'SHARP STONES', tcx, fy - fp * 2.3, 75, color=(255, 214, 0), rot=-5, scale=pop_in(t, d * 0.55, 5))
    z = lerp(1.55, 1.25, ease(t / d))
    return zoom(bg, z, zcx, fy - fp * 1.0)

YARD_X = {'hero': 200, 'boss': 540, 'rival': 880}
KIND = {'hero': 'pz_hero', 'boss': 'boss', 'rival': 'rival'}
def yard_people(stage, t, who_talk=None, exprs=None, poses=None, props=None, flips=None, xs=None):
    exprs = exprs or {}; poses = poses or {}; props = props or {}; flips = flips or {}; xs = xs or {}
    for k, x in YARD_X.items():
        c = chars.draw(KIND[k], exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=600, flip=flips.get(k, k == 'rival'), prop=props.get(k))
        put(stage, c, xs.get(k, x), 1870)

def sc_boss(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_people(bg, t, 'boss' if t > 0.4 else None, {'boss': 'squint' if t < d * 0.3 else 'angry', 'hero': 'happy', 'rival': 'smug'},
                {'boss': 'point', 'hero': 'stand'}, flips={'boss': True})
    if t > d * 0.35:
        k = pop_in(t, d * 0.35)
        bubble_text(bg, 'A PILE OF', 470, 900, 85, color=(255, 255, 255), rot=-5, scale=k)
        bubble_text(bg, 'RUBBLE?!', 470, 1010, 120, color=(255, 214, 0), rot=-5, scale=k)
    z = lerp(1.25, 1.4, ease(t / d))
    return zoom(bg, z, 380, 1250)

def sc_rival(t, d, T):
    bg = img(R + 'yard.png').copy()
    laughing = t < d * 0.35
    yard_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'laugh' if laughing else 'smug'},
                {'rival': 'laugh' if laughing else 'point', 'boss': 'stand'}, flips={'rival': False})
    if laughing:
        bubble_text(bg, 'HA HA!', 860 + math.sin(t * 20) * 6, 1150, 90, rot=8)
    else:
        k = pop_in(t, d * 0.35)
        bubble_text(bg, 'SMOOTH DIRT', 760, 930, 75, color=(255, 255, 255), rot=4, scale=k)
        bubble_text(bg, '= REAL ROAD', 760, 1030, 75, color=(255, 170, 60), rot=4, scale=k)
    z = lerp(1.35, 1.2, ease(t / d))
    return zoom(bg, z, 760, 1300)

def mini_train(stage, x, y, s):
    for nm, off in (('wagon', -14.7), ('loco', 0)):
        im = img(SP + 'side_%s.png' % nm)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        stage.alpha_composite(im, (int(x + off * 60 * s - 540 * s), int(y - 336 * s)))

def sc_stakes(t, d, T):
    bg = img(R + 'yard.png').copy()
    t2 = word_t('stakes', 'TOMORROW') - 0.1
    t3 = word_t('stakes', "WHOEVER'S") - 0.1
    brush = t >= t3
    yard_people(bg, t, 'boss', {'boss': 'neutral', 'hero': 'happy' if not brush else 'worried', 'rival': 'smug' if t < t3 + 1.5 else 'worried'},
                {'boss': 'wave' if t < t2 else 'point', 'hero': 'stand', 'rival': 'hips'},
                {'boss': 'stopwatch' if t < t2 else ('toothbrush' if brush else None)}, flips={'boss': not brush})
    if 0.3 < t < t2:
        bubble_text(bg, 'TEST!', 540, 960, 170, color=(255, 80, 60), rot=-6, scale=pop_in(t, 0.3))
    if t2 <= t < t3:
        k = pop_in(t, t2)
        bubble_text(bg, 'GIANT', 540, 760, 90, color=(255, 255, 255), rot=4, scale=k)
        bubble_text(bg, 'FREIGHT TRAIN', 540, 870, 90, color=(255, 214, 0), rot=4, scale=k)
        u = (t - t2) / (t3 - t2)
        mini_train(bg, lerp(-200, 1500, u), 1120, 0.5)
    if brush:
        k = pop_in(t, t3, 5)
        bubble_text(bg, 'LOSER SCRUBS', 540, 840, 85, color=(255, 255, 255), rot=-4, scale=k)
        bubble_text(bg, 'THE TRAIN', 540, 950, 95, color=(255, 214, 0), rot=-4, scale=k)
        bubble_text(bg, 'WITH A TOOTHBRUSH!', 540, 1060, 70, color=(120, 230, 255), rot=-4, scale=pop_in(t, t3 + 0.8, 5))
    z = lerp(1.0, 1.1, ease(t / d))
    return zoom(bg, z, 540, 1300)

def sc_mock(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'laugh'},
                {'rival': 'laugh', 'boss': 'stand'}, flips={'rival': True})
    bubble_text(bg, 'ROCK COLLECTION!', 560, 980, 52, color=(255, 255, 255), rot=5, scale=pop_in(t, 0.3))
    if t > d * 0.5:
        bubble_text(bg, 'PEBBLE BOY!', 600 + math.sin(t * 18) * 5, 1100, 105, color=(255, 214, 0), rot=-6, scale=pop_in(t, d * 0.5))
    z = lerp(1.2, 1.45, ease(t / d))
    return zoom(bg, z, 560, 1350)

def sc_question(t, d, T):
    bg = img(R + 'closeup.png').copy()
    k = min(1, t * 4)
    bubble_text(bg, '?', 540 + math.sin(t * 5) * 10, 520, 330, color=(255, 214, 0), rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * k)
    if t > 0.6:
        bubble_text(bg, 'STONES?', 540, 800, 110, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.6))
    z = lerp(1.15, 1.0, ease(t / d))
    return zoom(bg, z, 540, 960)

FLASHES = (0.35, 1.7)
@lru_cache(None)
def storm_bg():
    from PIL import ImageEnhance
    return ImageEnhance.Brightness(img(R + 'yard_storm.png')).enhance(0.72)
def sc_storm(t, d, T):
    bg = storm_bg().copy()
    rain(bg, t, 220, seed=2)
    fl = 0
    for i, f in enumerate(FLASHES):
        if f <= t < f + 0.25:
            bolt(bg, 300 + i * 450, 0, 700, seed=i + 3)
            fl = max(fl, 1 - (t - f) / 0.25)
    if fl > 0:
        bg = Image.blend(bg, Image.new('RGBA', bg.size, (230, 240, 255, 255)), 0.45 * fl)
    bubble_text(bg, 'STORM!', 540, 560, 150, color=(140, 200, 255), rot=-6 + math.sin(t * 9) * 2, scale=pop_in(t, 0.35))
    z = lerp(1.0, 1.18, ease(t / d))
    fr = zoom(bg, z, 540, 1000)
    return shake(fr, 8 * fl, T)

# ---------- cross-section ----------
SEC_PPM = 320.0
SEC_CZ = 0.6
SLEEPERS = [k * 0.65 for k in range(-3, 4)]
TIE_Z0, TIE_Z1 = 0.8, 1.04
def S(x, z): return 540 + SEC_PPM * x, 960 - SEC_PPM * (z - SEC_CZ)

@lru_cache(None)
def stones_px():
    st = json.load(open(R + 'section_stones.json'))
    return [(S(x, z)[0], S(x, z)[1], r * SEC_PPM * 0.97, r * SEC_PPM * 0.88) for x, z, r in st]

@lru_cache(None)
def drop_paths():
    """precompute drops trickling down between the stones (screen px per step)."""
    st = stones_px()
    ties = [(S(xs - 0.12, TIE_Z1), S(xs + 0.12, TIE_Z0)) for xs in SLEEPERS]
    ybot = S(0, 0)[1]
    rnd = random.Random(7)
    paths = []
    for i in range(60):
        x = rnd.uniform(40, W - 40); y = S(0, TIE_Z1 + 0.5)[1]
        pts = []
        stuck = 0
        while y < ybot + 10 and len(pts) < 900:
            pts.append((x, y))
            ny = y + 7
            hit = None
            for (cx, cy, rx, ry) in st:
                if ((x - cx) / (rx + 3)) ** 2 + ((ny - cy) / (ry + 3)) ** 2 < 1:
                    hit = (cx, cy); break
            for (a, b) in ties:
                if a[0] - 6 < x < b[0] + 6 and a[1] - 6 < ny < b[1]:
                    hit = ((a[0] + b[0]) / 2, ny + 20)
            if hit is None:
                y = ny; stuck = 0
            else:
                x += 6 if x >= hit[0] else -6
                stuck += 1
                if stuck > 30:
                    y = ny
        paths.append((rnd.uniform(0, 1.2), pts))
    return paths

def section_base(T0=0.0, wet=0.0):
    bg = img(R + 'section.png').copy()
    if wet > 0:
        ov = Image.new('RGBA', bg.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        y0 = S(0, 0)[1]
        d.rectangle([0, y0, W, y0 + 600 * wet], fill=(40, 25, 15, 110))
        for k in range(8):
            d.ellipse([k * 150 - 60, y0 + 600 * wet - 40, k * 150 + 110, y0 + 600 * wet + 40], fill=(40, 25, 15, 110))
        bg.alpha_composite(ov)
    return bg

def drops(stage, t, speed=1.0):
    d = ImageDraw.Draw(stage)
    for (t0, pts) in drop_paths():
        u = t * speed - t0
        if u < 0: continue
        n = int(u * 30 * 3.2) % (len(pts) + 25)
        if n >= len(pts): continue
        x, y = pts[n]
        d.ellipse([x - 11, y - 16, x + 11, y + 13], fill=(90, 170, 255), outline=(15, 40, 90), width=3)
        d.ellipse([x - 5, y - 9, x, y - 3], fill=(220, 240, 255))

def strainer_panel(stage, t, cx, cy, k):
    w, h = 620, 430
    pnl = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(pnl)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=40, fill=(250, 246, 235, 240), outline=(20, 20, 20), width=8)
    bx0, bx1, by = 150, 470, 120
    d.line([(60, by), (bx0, by)], fill=(60, 60, 65), width=16)
    d.chord([bx0, by - 150, bx1, by + 150], 0, 180, fill=(200, 205, 212), outline=(20, 20, 20), width=7)
    for i in range(5):
        for j in range(3):
            x = bx0 + 60 + i * 50; y = by + 25 + j * 38
            if ((x - (bx0 + bx1) / 2) / 150) ** 2 + ((y - by) / 145) ** 2 < 0.8:
                d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(40, 40, 45))
    rnd = random.Random(3)
    for i in range(14):
        x = rnd.uniform(bx0 + 60, bx1 - 60); ph = (t * 1.5 + rnd.uniform(0, 1)) % 1
        y = by + 140 + ph * 160
        d.ellipse([x - 8, y - 11, x + 8, y + 9], fill=(90, 170, 255), outline=(15, 40, 90), width=3)
    if k < 1:
        pnl = pnl.resize((max(1, int(w * k)), max(1, int(h * k))))
    stage.alpha_composite(pnl, (int(cx - pnl.width / 2), int(cy - pnl.height / 2)))

def sc_drain(t, d, T):
    wet = ease((t - 1.0) / 3.5) * 0.6
    bg = section_base(wet=wet)
    rain(bg, t, 70, seed=5, L=50, slant=0.05, col=(190, 210, 255, 120))
    drops(bg, t)
    tl = word_t('drain', 'LIKE') - 0.15
    if t < tl:
        k = pop_in(t, 0.2)
        bubble_text(bg, 'WATER', 540, 300, 120, color=(120, 200, 255), rot=-4, scale=k)
        bubble_text(bg, 'FALLS THROUGH', 540, 430, 85, color=(255, 255, 255), rot=-4, scale=k)
        if t > 1.2:
            p = S(1.0, 0.45)
            arrow(bg, (p[0], p[1] - 120), (p[0], p[1] + 230), col=(120, 200, 255))
            bubble_text(bg, 'GAPS', p[0] - 10, p[1] - 180, 70, color=(255, 214, 0), rot=-8, scale=pop_in(t, 1.2))
    else:
        strainer_panel(bg, t, 540, 380, ease((t - tl) / 0.25))
        bubble_text(bg, 'LIKE A STRAINER', 540, 650, 70, color=(255, 214, 0), scale=pop_in(t, tl + 0.2))
    return zoom(bg, lerp(1.0, 1.06, ease(t / d)), 540, 900)

def sc_lock(t, d, T):
    bg = section_base(wet=0.6)
    rain(bg, t, 40, seed=6, L=50, slant=0.05, col=(190, 210, 255, 100))
    ts = word_t('lock', 'SO') - 0.1
    dd = ImageDraw.Draw(bg)
    # highlight stones hugging the middle sleeper
    k = pop_in(t, 0.3, 3)
    xs = 0.0
    a = S(xs - 0.12, TIE_Z1); b = S(xs + 0.12, TIE_Z0)
    for (cx, cy, rx, ry) in stones_px():
        if abs(cx - (a[0] + b[0]) / 2) < 190 and cy < b[1] + 110:
            dd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=(255, 214, 0), width=int(9 * k) + 1)
    if t < ts:
        bubble_text(bg, 'SHARP EDGES', 540, 330, 90, color=(255, 214, 0), rot=-4, scale=pop_in(t, 0.3))
        bubble_text(bg, 'LOCK TOGETHER', 540, 450, 90, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.9))
    else:
        u = t - ts
        jig = math.sin(u * 40) * 3
        p = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        arrow(bg, (p[0] - 330 + jig, p[1]), (p[0] - 50 + jig, p[1]), col=(255, 120, 60))
        bubble_text(bg, 'PUSH!', p[0] - 230, p[1] - 90, 65, color=(255, 120, 60), rot=6, scale=pop_in(u, 0))
        if u > 0.9:
            arrow(bg, (p[0], p[1] - 450), (p[0], p[1] - 220), col=(255, 120, 60))
            bubble_text(bg, 'HEAVY!', p[0] + 170, p[1] - 380, 60, color=(255, 120, 60), rot=-6, scale=pop_in(u, 0.9))
        if u > 1.5:
            bubble_text(bg, "WON'T BUDGE!", 540, 330, 105, color=(120, 255, 120), rot=-4, scale=pop_in(u, 1.5))
    return zoom(bg, lerp(1.05, 1.25, ease(t / d)), 540, 860)

# ---------- side view with the freight train ----------
SIDE_CAM = ((0, -30, 2.4), (0, 0, 1.6), 30)
@lru_cache(maxsize=800)
def _side_sprite(name, ppm, tilt):
    im = img(SP + 'side_%s.png' % name)
    pad = 500
    big = Image.new('RGBA', (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    big.alpha_composite(im, (pad, pad))
    ax, ay = 540 + pad, 336 + pad
    if tilt:
        big = big.rotate(tilt, resample=Image.BICUBIC, center=(ax, ay))
    s = ppm / 60.0
    big = big.resize((max(1, int(big.width * s)), max(1, int(big.height * s))), Image.BILINEAR)
    return big, ax * s, ay * s

def put_side(stage, name, gx, gy, ppm, tilt=0.0):
    im, ax, ay = _side_sprite(name, round(ppm, 0), round(tilt, 1))
    stage.alpha_composite(im, (int(gx - ax), int(gy - ay)))

CARS = (('loco', 0.0, 15.0), ('wagon', -14.9, 14.0), ('wagon', -29.0, 14.0))
def train(stage, xc, zf=lambda x: 0.0, extra_tilt=0.0, sink=0.0, scale=1.0):
    for nm, off, L in reversed(CARS):
        x = xc + off
        zb, zfr = zf(x - L * 0.4), zf(x + L * 0.4)
        z = RZ + (zb + zfr) / 2 - (sink if nm == 'loco' else sink * 0.5)
        tilt = math.degrees(math.atan2(zfr - zb, L * 0.8)) + (extra_tilt if nm == 'loco' else extra_tilt * 0.2)
        gx, gy, ppm = proj(*SIDE_CAM, (x, 0, z))
        put_side(stage, nm, gx, gy, ppm * scale, tilt)

def sc_pass(t, d, T):
    bg = img(R + 'side_hero.png').copy()
    xc = lerp(-22, 34, t / d)
    rum = math.sin(t * 50) * 0.02
    train(bg, xc, lambda x: rum)
    speed_lines(bg, t, (0, 760, 1080, 900), n=8, col=(255, 255, 255, 110), dirn=-1)
    # hero + boss cheering in the foreground
    for kind, x, ex, pose, fl in (('pz_hero', 360, 'happy', 'arms_up', False), ('boss', 720, 'happy', 'stand', True)):
        c = chars.draw(kind, ex, pose, mouth_open=0, blink=blink(t, x), phase=t, height=420, flip=fl)
        put(bg, c, x, 1625 + (math.sin(t * 14) * 8 if pose == 'arms_up' else 0))
    bubble_text(bg, 'MORNING', 540, 450, 75, color=(255, 230, 150), rot=-3, scale=pop_in(t, 0.1))
    if t > 1.2:
        bubble_text(bg, 'RUMBLE RUMBLE', 540, 540, 55, color=(255, 255, 255), rot=3 + math.sin(t * 30), scale=pop_in(t, 1.2))
    if t > d * 0.6:
        bubble_text(bg, 'ROCK SOLID!', 540, 1100, 85, color=(120, 255, 120), rot=-5, scale=pop_in(t, d * 0.6))
    return zoom(bg, 1.5, 540, 1000)

def mud_sag(x): return -0.55 * math.exp(-((x - 3.0) / 7.0) ** 2) - 0.1
MUD_FRONT = proj(*SIDE_CAM, (0, 0, 0.3))[1]

def mud_cover(bg, x0=0, x1=W):
    cover = img(R + 'side_mud.png').crop((0, int(MUD_FRONT), W, H))
    m = Image.new('L', cover.size, 0)
    ImageDraw.Draw(m).rectangle([int(x0), 0, int(x1), cover.height], fill=255)
    bg.paste(cover, (0, int(MUD_FRONT)), m)

def rival_fg(bg, t, expr, x=790, pose='stand', h=420, y=1625):
    c = chars.draw('rival', expr, pose, mouth_open=0, blink=blink(t, 2), phase=t, height=h, flip=True)
    put(bg, c, x, y)

def sc_mud(t, d, T):
    bg = img(R + 'side_mud.png').copy()
    k = t / d
    xc = lerp(-25, 1.0, ease(min(1, k * 1.6)) * 0.85 + 0.15 * k)
    sink = 1.1 * ease((k - 0.45) / 0.55)
    train(bg, xc, mud_sag, extra_tilt=-4 * ease((k - 0.5) / 0.5), sink=sink)
    mud_cover(bg)
    # mud bubbles
    dd = ImageDraw.Draw(bg)
    rnd = random.Random(2)
    for i in range(12):
        x = rnd.uniform(100, 1000); ph = (t * 0.8 + rnd.uniform(0, 1)) % 1
        r = 6 + 16 * ph
        dd.ellipse([x - r, MUD_FRONT + 15 - r, x + r, MUD_FRONT + 15 + r], outline=(70, 45, 25), width=4)
    rival_fg(bg, t, 'shock' if k > 0.4 else 'worried', pose='arms_up' if k > 0.6 else 'stand')
    bubble_text(bg, 'SOUP!', 400, 470, 100, color=(200, 150, 90), rot=-6, scale=pop_in(t, 0.4))
    if k > 0.4:
        bubble_text(bg, 'CREEEAK!', 600, 580, 65, color=(255, 255, 255), rot=4 + math.sin(t * 25) * 2, scale=pop_in(k, 0.4, 8))
    if k > 0.65:
        bubble_text(bg, 'SINKING!', 520, 1100, 85, color=(255, 120, 60), rot=-4, scale=pop_in(k, 0.65, 8))
    fr = zoom(bg, lerp(1.5, 1.6, ease(k)), 600, 1000)
    return shake(fr, 3 * ease((k - 0.45) / 0.3), T)

SPLAT_T = 1.3
MUDB = []
def sc_splash(t, d, T):
    bg = img(R + 'side_mud.png').copy()
    tb = word_t('splash', 'AND') - 0.1
    u = ease(min(1, t / SPLAT_T))
    # loco tips nose-down toward the rival and swings toward the camera (scale up)
    train(bg, 1.0 + 2.0 * u, mud_sag, extra_tilt=-4 - 30 * u, sink=1.1 + 1.0 * u, scale=1.0 + 0.35 * u)
    mud_cover(bg)
    landed = t >= SPLAT_T
    if not landed:
        rival_fg(bg, t, 'shock', pose='arms_up')
        if t > 0.3:
            bubble_text(bg, 'NOOO!', 790, 1150, 70, color=(255, 255, 255), rot=8, scale=pop_in(t, 0.3))
    else:
        dt = t - SPLAT_T
        if not MUDB:
            rnd = random.Random(3)
            for i in range(110):
                a = rnd.uniform(-math.pi * 0.95, -math.pi * 0.05); sp = rnd.uniform(500, 1700)
                MUDB.append((rnd.uniform(-260, 260), math.cos(a) * sp, math.sin(a) * sp, rnd.uniform(10, 26), rnd.choice([(110, 75, 40), (140, 100, 55), (90, 60, 30)])))
        dd = ImageDraw.Draw(bg)
        ox0, oy0 = 790, 1520
        # mud mound where he stood
        dd.ellipse([ox0 - 260, oy0 - 110, ox0 + 260, oy0 + 140], fill=(85, 55, 28), outline=(40, 25, 10), width=6)
        if dt > 0.6:
            # his head pokes out, covered in mud
            hd = chars.head('rival', 'shock' if dt < 1.6 else 'worried', 0, blink(t), height=230, flip=True).copy()
            md = ImageDraw.Draw(hd)
            for (mx, my, mr) in ((0.3, 0.3, 0.09), (0.62, 0.22, 0.07), (0.5, 0.55, 0.06), (0.25, 0.6, 0.05), (0.7, 0.5, 0.06)):
                md.ellipse([hd.width * (mx - mr), hd.height * (my - mr), hd.width * (mx + mr), hd.height * (my + mr)], fill=(110, 75, 40, 255))
            yoff = 80 * (1 - ease((dt - 0.6) / 0.3))
            bg.alpha_composite(hd, (int(ox0 - hd.width / 2), int(oy0 - hd.height * 0.85 + yoff)))
            dd.ellipse([ox0 - 160, oy0 - 40, ox0 + 160, oy0 + 50], fill=(85, 55, 28))
        for (ox, vx, vy, r, c) in MUDB:
            px = ox0 + ox + vx * dt; py = oy0 - 100 + vy * dt + 1700 * dt * dt
            if py < H + 50 and dt < 1.6:
                dd.ellipse([px - r, py - r, px + r, py + r], fill=c, outline=(40, 25, 10), width=3)
        if dt < 1.3:
            bubble_text(bg, 'SPLAT!', 560, 620, 130, color=(200, 150, 90), rot=-6, scale=min(1, 0.4 + dt * 5))
    if t >= tb:
        v = ease((t - tb) / 0.6)
        c = chars.draw('boss', 'smug', 'point', blink=blink(t, 5), phase=t, height=430, prop='toothbrush')
        put(bg, c, lerp(-100, 400, v), 1630)
        if t > tb + 0.7:
            bubble_text(bg, 'START SCRUBBING!', 540, 1110, 56, color=(120, 230, 255), rot=-4, scale=pop_in(t, tb + 0.7))
    z = lerp(1.6, 1.5, ease(t / d))
    fr = zoom(bg, z, 580, 1000)
    if SPLAT_T <= t < SPLAT_T + 0.5:
        fr = shake(fr, 20 * (1 - (t - SPLAT_T) / 0.5), T)
    return fr

SCENES = [('shovel', sc_shovel), ('boss', sc_boss), ('rival', sc_rival), ('stakes', sc_stakes), ('mock', sc_mock),
          ('question', sc_question), ('storm', sc_storm), ('drain', sc_drain), ('lock', sc_lock), ('pass', sc_pass),
          ('mud', sc_mud), ('splash', sc_splash)]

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
