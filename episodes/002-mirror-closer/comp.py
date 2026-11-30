import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep002')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep002/'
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

@lru_cache(maxsize=600)
def _top(name, rot):
    im = img(SP + 'top_%s.png' % name)
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    return im

HALO = {'hero': (60, 160, 255), 'rival': (255, 140, 20)}
@lru_cache(maxsize=4)
def _halo(col):
    im = Image.new('RGBA', (260, 360), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([50, 50, 210, 310], radius=70, fill=(*col, 230))
    return im.filter(ImageFilter.GaussianBlur(18))

def put_top(stage, name, x, y, rot=0.0):
    if name in HALO:
        h = _halo(HALO[name])
        if rot: h = h.rotate(rot, resample=Image.BICUBIC, expand=True)
        stage.alpha_composite(h, (int(x - h.width / 2), int(y - h.height / 2)))
    sp = _top(name, round(rot, 0))
    stage.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height / 2)))

def bubble_text(stage, txt, x, y, size=150, color=(255, 230, 40), rot=0, scale=1.0):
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
    sc = 1 / 1.05  # slight zoom so no borders show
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
KEY = {'MIRROR', 'CURVED', 'FLAT', 'BULGING', 'RACE', 'SMALLER', 'WHY', 'WIDER', 'FISHEYE', 'BLIND', 'SPOT', 'CLOSER',
       'TRUCK', 'POND', 'DUCK', 'OVENS', 'SLOWPOKE', 'EMPTY', 'TOY', 'EXIT', 'HIDING'}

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
GARAGE_CAM = ((-2.6, -7.5, 1.6), (1.2, 0.2, 1.3), 26)

def sc_garage(t, d, T):
    bg = img(R + 'garage.png').copy()
    hero = chars.draw('pz_hero', 'happy', 'paint', mouth_open=0, blink=blink(t), phase=t, height=430, prop='wrench', flip=True)
    put(bg, hero, 905, 1290)
    if int(t * 5) % 2 == 0 and t < d * 0.8:
        bubble_text(bg, 'CLANK!', 840, 760, 70, color=(255, 255, 255), rot=8)
    z = lerp(1.9, 1.45, ease(t / d))
    return zoom(bg, z, 700, 1020)

YARD_X = {'hero': 210, 'boss': 540, 'rival': 870}
KIND = {'hero': 'pz_hero', 'boss': 'boss', 'rival': 'rival'}
def yard_people(stage, t, who_talk=None, exprs=None, poses=None, props=None, flips=None):
    exprs = exprs or {}; poses = poses or {}; props = props or {}; flips = flips or {}
    for k, x in YARD_X.items():
        c = chars.draw(KIND[k], exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=600, flip=flips.get(k, k == 'rival'), prop=props.get(k))
        put(stage, c, x, 1880)

def sc_boss(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_people(bg, t, 'boss' if t > 0.4 else None, {'boss': 'squint' if t < d * 0.4 else 'angry', 'hero': 'happy', 'rival': 'neutral'},
                {'boss': 'point', 'hero': 'stand'}, flips={'boss': True})
    if t > d * 0.45:
        bubble_text(bg, 'TOY CARS?!', 430, 930, 90, color=(255, 255, 255), rot=-5, scale=min(1, (t - d * 0.45) * 6))
    z = lerp(1.25, 1.4, ease(t / d))
    return zoom(bg, z, 380, 1250)

def sc_rival(t, d, T):
    bg = img(R + 'yard.png').copy()
    laughing = t < d * 0.45
    yard_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'happy', 'rival': 'laugh' if laughing else 'smug'},
                {'rival': 'laugh' if laughing else 'point', 'boss': 'stand'}, flips={'rival': True})
    if laughing:
        bubble_text(bg, 'HA HA!', 860 + math.sin(t * 20) * 6, 1160, 90, rot=8)
    z = lerp(1.35, 1.2, ease(t / d))
    return zoom(bg, z, 760, 1300)

def sc_race(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_people(bg, t, 'boss', {'boss': 'neutral', 'hero': 'happy', 'rival': 'smug' if t < d * 0.6 else 'worried'},
                {'boss': 'wave' if t < 1.6 else 'stand', 'hero': 'stand', 'rival': 'hips'}, {'boss': 'stopwatch' if t < 1.6 else None})
    if 0.7 < t < 1.8:
        bubble_text(bg, 'RACE!', 540, 960, 150, color=(255, 80, 60), rot=-6, scale=min(1, (t - 0.7) * 6))
    if 1.8 <= t < d * 0.6:
        k = min(1, (t - 1.8) * 6)
        bubble_text(bg, '2 PIZZAS', 540, 900, 110, color=(255, 230, 40), rot=4, scale=k)
        bubble_text(bg, '1 ADDRESS', 540, 1020, 90, color=(255, 255, 255), rot=4, scale=k)
    if t >= d * 0.6:
        k = min(1, (t - d * 0.6) * 5)
        bubble_text(bg, 'LOSER:', 540, 880, 90, color=(255, 255, 255), rot=-4, scale=k)
        bubble_text(bg, 'SCRUBS OVENS', 540, 1000, 100, color=(255, 230, 40), rot=-4, scale=k)
    z = lerp(1.0, 1.08, ease(t / d))
    return zoom(bg, z, 540, 1300)

# ---------- top-down highway ----------
LANES = [351, 477, 603, 729]
def traffic(t, seed=4, lanes=(0, 1), speed=60):
    random.seed(seed)
    out = []
    for li in lanes:
        y = random.uniform(-200, 0)
        while y < 2300:
            out.append((LANES[li] + random.uniform(-6, 6), y, 'car%d' % random.choice([3, 4, 5, 6])))
            y += random.uniform(260, 330)
    res = []
    for (x, y, nm) in out:
        yy = (y - t * speed + 2400) % 2600 - 250
        res.append((x, yy, nm))
    return res

def draw_traffic(bg, t, **kw):
    for x, y, nm in traffic(t, **kw):
        put_top(bg, nm, x, y)

def exit_sign(bg, x=880, y=330, s=1.0):
    d = ImageDraw.Draw(bg)
    d.rectangle([x - 8 * s, y + 40 * s, x + 8 * s, y + 260 * s], fill=(110, 110, 115), outline=(20, 20, 20), width=3)
    d.rounded_rectangle([x - 130 * s, y - 70 * s, x + 130 * s, y + 70 * s], radius=14 * s, fill=(15, 115, 55), outline=(240, 240, 240), width=int(7 * s))
    bubble_text(bg, 'EXIT', x - 25 * s, y, int(70 * s), color=(255, 255, 255))
    d.polygon([(x + 70 * s, y - 25 * s), (x + 110 * s, y), (x + 70 * s, y + 25 * s)], fill=(255, 255, 255))

def sc_highway(t, d, T):
    bg = img(R + 'highway_top.png').copy()
    draw_traffic(bg, t, lanes=(0, 1, 3), speed=70)
    k = t / d
    put_top(bg, 'hero', LANES[2], lerp(1450, 1050, ease(k)))
    ry = lerp(1270, 200, ease(k) ** 1.3)
    put_top(bg, 'rival', LANES[2], ry)
    if k > 0.15:
        speed_lines(bg, t, (LANES[2] - 60, ry + 120, LANES[2] + 60, ry + 450), n=6, vertical=True)
    if k > 0.5:
        bubble_text(bg, 'VROOM!', LANES[2] - 170, ry + 40, 70, color=(255, 160, 40), rot=10, scale=min(1, (k - 0.5) * 8))
    return zoom(bg, 1.35, 560, lerp(1250, 850, ease(k)))

HS_CAM = ((0, -24, 2.6), (0, 2, 2.2), 30)
def sc_mock(t, d, T):
    bg = img(R + 'highway_side.png').copy()
    # rival ahead in near lane, hero behind in 2nd lane
    rx = lerp(1.4, 2.4, t / d)
    hx = lerp(-3.8, -3.5, t / d)
    gx, gy, ppm = proj(*HS_CAM, (hx, -1.75, 0))
    put_side(bg, 'hero', gx, gy, ppm)
    gx, gy, ppm = proj(*HS_CAM, (rx, -5.25, 0))
    put_side(bg, 'rival', gx, gy, ppm)
    # rival head out of the window (car cabin ~x-0.2, window top z~1.7)
    hx2, hy2, hppm = proj(*HS_CAM, (rx - 0.1, -6.3, 1.75))
    hd = chars.head('rival', 'laugh' if int(t * 2) % 2 == 0 else 'smug', talking(t), False, height=int(hppm * 1.9))
    bg.alpha_composite(hd, (int(hx2 - hd.width / 2), int(hy2 - hd.height * 0.8)))
    speed_lines(bg, t, (0, 1100, 1080, 1300), n=12, col=(255, 255, 255, 120))
    if t > 0.35:
        bubble_text(bg, 'SLOWPOKE!', 560, 760, 95, color=(255, 230, 40), rot=6, scale=min(1, (t - 0.35) * 6))
    if t > d * 0.5:
        bubble_text(bg, 'TOY CARS!', 520, 880, 75, color=(255, 255, 255), rot=-4, scale=min(1, (t - d * 0.5) * 6))
    return zoom(bg, 1.45, 520, 1020)

# ---------- cockpit + side mirrors ----------
def cockpit(t, who, expr, mir=None, talk=0):
    bg = img(R + 'windshield.png').copy()
    d = ImageDraw.Draw(bg)
    d.polygon([(0, 1500), (1080, 1440), (1080, 1920), (0, 1920)], fill=(38, 38, 42))
    d.line([(0, 1500), (1080, 1440)], fill=(10, 10, 10), width=10)
    if mir: mir(bg)
    hs = 500
    hd = chars.head(who, expr, talk, blink(t) and expr not in ('squint',), height=hs)
    bg.alpha_composite(hd, (int(250 - hs / 2), 900))
    d.ellipse([60, 1480, 560, 1980], outline=(15, 15, 15), width=46)
    d.ellipse([255, 1675, 365, 1785], fill=(15, 15, 15))
    return bg

MIR_C = (545, 545)
CXO, SCL, KB = 130, 0.85, 0.8  # convex sampling: shift toward the outer lane (in flipped image), scale
MIR_R = 360

@lru_cache(maxsize=4)
def convex_view(src, diam):
    """fisheye-ish circle from a wide rear render (mirrored)."""
    a = np.array(img(R + src).transpose(Image.FLIP_LEFT_RIGHT).convert('RGB')).astype(np.float32)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:diam, 0:diam].astype(np.float32)
    u = (xx - diam / 2) / (diam / 2); v = (yy - diam / 2) / (diam / 2)
    r = np.sqrt(u * u + v * v)
    k = KB
    s = (1 + k * r * r) / (1 + k)
    sx = w / 2 + CXO + u * s * (w / 2) * SCL
    sy = h / 2 + v * s * (w / 2) * SCL + 40
    sx = np.clip(sx, 0, w - 1).astype(np.int32); sy = np.clip(sy, 0, h - 1).astype(np.int32)
    out = a[sy, sx].astype(np.uint8)
    im = Image.fromarray(out).convert('RGBA')
    m = Image.new('L', (diam, diam), 0)
    ImageDraw.Draw(m).ellipse([0, 0, diam - 1, diam - 1], fill=255)
    im.putalpha(m)
    return im

def src_to_conv(src, px, py, diam):
    """map source pixel (pre-flip) to position inside convex circle (approx inverse)."""
    a = img(R + src); w, h = a.size
    px = w - px
    u = (px - w / 2 - CXO) / ((w / 2) * SCL); v = (py - 40 - h / 2) / ((w / 2) * SCL)
    # invert s(r)*r = rs
    rs = math.hypot(u, v); k = KB
    lo, hi = 0.0, 1.5
    for _ in range(40):
        m = (lo + hi) / 2
        if m * (1 + k * m * m) / (1 + k) < rs: lo = m
        else: hi = m
    r = lo
    if rs > 0: u, v = u / rs * r, v / rs * r
    return u * diam / 2, v * diam / 2

def draw_convex(bg, src, cx, cy, R0, etched=False):
    d = ImageDraw.Draw(bg)
    d.rectangle([cx + R0 - 40, cy - 30, 1080, cy + 30], fill=(25, 25, 28))
    d.ellipse([cx - R0 - 26, cy - R0 - 26, cx + R0 + 26, cy + R0 + 26], fill=(25, 25, 28))
    cv = convex_view(src, 2 * R0)
    bg.alpha_composite(cv, (int(cx - R0), int(cy - R0)))
    # bulge shading
    sh = Image.new('RGBA', (2 * R0, 2 * R0), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    for i in range(14):
        a = int(6 + i * 3)
        rr = R0 * (1 - i / 14 * 0.12)
        sd.ellipse([R0 - rr, R0 - rr, R0 + rr, R0 + rr], outline=(0, 0, 0, a), width=int(R0 * 0.012) + 1)
    sd.ellipse([R0 * 0.35, R0 * 0.2, R0 * 0.85, R0 * 0.55], fill=(255, 255, 255, 50))
    sh = sh.filter(ImageFilter.GaussianBlur(6))
    bg.alpha_composite(sh, (int(cx - R0), int(cy - R0)))
    if etched:
        f = ImageFont.truetype(FONTP, int(R0 * 0.075))
        for i, line in enumerate(['OBJECTS IN MIRROR ARE', 'CLOSER THAN THEY APPEAR']):
            tw = d.textlength(line, font=f)
            d.text((cx - tw / 2, cy + R0 * 0.58 + i * R0 * 0.11), line, font=f, fill=(255, 255, 255), stroke_width=2, stroke_fill=(30, 30, 30))

def draw_flat(bg, src, cx, cy, w=860, h=470):
    d = ImageDraw.Draw(bg)
    d.rectangle([cx + w / 2 - 40, cy - 30, 1080, cy + 30], fill=(25, 25, 28))
    d.rounded_rectangle([cx - w / 2 - 24, cy - h / 2 - 24, cx + w / 2 + 24, cy + h / 2 + 24], radius=70, fill=(25, 25, 28))
    m = img(R + src)
    m = m.crop((240, 0, m.width, m.height)).transpose(Image.FLIP_LEFT_RIGHT)
    m = m.resize((w, int(m.height * w / m.width)), Image.LANCZOS)
    top = (m.height - h) // 2 + 20
    m = m.crop((0, top, w, top + h))
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=50, fill=255)
    bg.paste(m, (int(cx - w / 2), int(cy - h / 2)), mask)
    sheen = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(w * 0.1, 0), (w * 0.22, 0), (w * 0.08, h), (0, h)], fill=(255, 255, 255, 40))
    bg.paste(sheen, (int(cx - w / 2), int(cy - h / 2)), Image.fromarray(np.minimum(np.array(sheen.getchannel('A')), np.array(mask))))

BLIND_SRC_PT = (None, None)  # set after looking at render

def sc_question(t, d, T):
    bg = cockpit(t, 'pz_hero', 'happy', mir=lambda bg: draw_convex(bg, 'src_hero_wide.png', *MIR_C, MIR_R))
    k = min(1, t * 4)
    bubble_text(bg, '?', 820 + math.sin(t * 5) * 10, 1050, 330, color=(255, 214, 0), rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * k)
    z = lerp(1.15, 1.0, ease(t / d))
    return zoom(bg, z, 540, 900)

def mark_blind(bg, t, t0, label='CAR!', pos=None):
    if t < t0 or pos is None: return
    k = min(1, (t - t0) * 5)
    x, y = pos
    rr = 95 * (0.6 + 0.4 * k) + math.sin(t * 10) * 5
    ImageDraw.Draw(bg).ellipse([x - rr, y - rr * 0.8, x + rr, y + rr * 0.8], outline=(255, 40, 40), width=12)
    bubble_text(bg, label, x - 40, y - rr - 50, 70, color=(255, 70, 50), rot=-6, scale=k)

def blind_pos():
    bx, by = BLIND_PT
    u, v = src_to_conv('src_hero_wide.png', bx, by, 2 * MIR_R)
    return MIR_C[0] + u - 165, MIR_C[1] + v + 80

BLIND_PT = (200, 430)

def sc_hmirror(t, d, T):
    bg = cockpit(t, 'pz_hero', 'neutral' if t < d * 0.3 else 'happy', mir=lambda bg: draw_convex(bg, 'src_hero_wide.png', *MIR_C, MIR_R))
    if t > d * 0.55:
        k = min(1, (t - d * 0.55) * 4)
        d2 = ImageDraw.Draw(bg)
        # wide-angle arrows
        for s in (-1, 1):
            x0 = MIR_C[0] + s * (MIR_R + 40)
            AY = MIR_C[1] - MIR_R - 50
            d2.line([(MIR_C[0] + s * 120, AY), (x0 + s * 60 * k, AY)], fill=(255, 214, 0), width=16)
            tip = x0 + s * 60 * k
            d2.polygon([(tip + s * 40, AY), (tip, AY - 30), (tip, AY + 30)], fill=(255, 214, 0))
        bubble_text(bg, 'WIDE VIEW', MIR_C[0], MIR_C[1] - MIR_R - 50, 80, color=(255, 214, 0), scale=k)
    if t > d * 0.82:
        bubble_text(bg, 'FISHEYE!', 740, 1130, 90, color=(255, 255, 255), rot=6, scale=min(1, (t - d * 0.82) * 6))
    z = lerp(1.0, 1.1, ease(t / d))
    return zoom(bg, z, 545, 820)

def sc_blind(t, d, T):
    sw = d * 0.42  # switch to flat-mirror comparison
    if t < sw:
        bg = cockpit(t, 'pz_hero', 'shock', mir=lambda bg: draw_convex(bg, 'src_hero_wide.png', *MIR_C, MIR_R))
        mark_blind(bg, t, 0.25, 'CAR!', blind_pos())
        return zoom(bg, 1.1, 545, 760)
    bg = cockpit(t, 'pz_hero', 'worried', mir=lambda bg: draw_flat(bg, 'src_hero_flat.png', MIR_C[0], MIR_C[1], 860, 470))
    k = ease((t - sw) / 0.35)
    bubble_text(bg, 'FLAT MIRROR', 540, 230, 80, color=(255, 255, 255), rot=-3, scale=k)
    if t > sw + (d - sw) * 0.55:
        k2 = min(1, (t - sw - (d - sw) * 0.55) * 5)
        bubble_text(bg, 'NO CAR?!', 560, 600, 110, color=(255, 70, 50), rot=5, scale=k2)
        bubble_text(bg, 'BLIND SPOT', 560, 880, 100, color=(255, 214, 0), rot=-4, scale=k2)
    return zoom(bg, 1.1, 545, 760)

def sc_closer(t, d, T):
    bg = cockpit(t, 'pz_hero', 'happy', mir=lambda bg: draw_convex(bg, 'src_hero_wide.png', *MIR_C, MIR_R, etched=True))
    mark_blind(bg, t, 0.0, '', blind_pos())
    k = ease((t - 0.2) / (d * 0.5))
    return zoom(bg, lerp(1.1, 1.75, k), lerp(560, MIR_C[0], k), lerp(760, MIR_C[1] + MIR_R * 0.62, k))

def sc_pass(t, d, T):
    bg = img(R + 'highway_top.png').copy()
    draw_traffic(bg, t, lanes=(0, 1), speed=70, seed=7)
    k = t / d
    hy = 1250
    by = lerp(1330, 650, ease(min(1, k / 0.6)))
    put_top(bg, 'car0', LANES[3], by)
    m = ease((k - 0.55) / 0.35)
    hx = lerp(LANES[2], LANES[3], m)
    put_top(bg, 'hero', hx, hy - 150 * m, rot=-14 * math.sin(math.pi * m))
    exit_sign(bg, 880, 330 + 200 * k, 1.0)
    if k > 0.7:
        bubble_text(bg, 'SAFE!', hx - 160, hy - 260, 90, color=(120, 255, 120), rot=-6, scale=min(1, (k - 0.7) * 10))
    return zoom(bg, 1.2, 600, 1000)

def sc_rmirror(t, d, T):
    bg = cockpit(t, 'rival', 'smug' if t > d * 0.4 else 'neutral', mir=lambda bg: draw_flat(bg, 'src_rival_flat.png', MIR_C[0], MIR_C[1], 860, 470))
    if t > d * 0.45:
        bubble_text(bg, 'EMPTY!', 560, 560, 130, color=(120, 255, 120), rot=-6, scale=min(1, (t - d * 0.45) * 6))
    z = lerp(1.0, 1.12, ease(t / d))
    return zoom(bg, z, 545, 800)

HONK_T = 0.5
def sc_swerve(t, d, T):
    bg = img(R + 'highway_top.png').copy()
    draw_traffic(bg, t, lanes=(0, 1), speed=70, seed=9)
    k = t / d
    ty = 1080
    put_top(bg, 'truck', LANES[3], ty)
    s1 = ease(k / 0.5)
    rx = lerp(LANES[2], LANES[3] - 52, s1)
    ry = 930
    rot = -22 * s1
    if k > 0.55:
        s2 = ease((k - 0.55) / 0.45)
        rx = lerp(LANES[3] - 52, LANES[3] + 400, s2)
        ry = 930 - 260 * s2
        rot = -22 - 340 * s2
    put_top(bg, 'rival', rx, ry, rot)
    if k > HONK_T:
        bubble_text(bg, 'HONK!', LANES[3] - 120, ty - 300, 120, color=(255, 230, 40), rot=-8 + math.sin(t * 30) * 4)
    fr = zoom(bg, 1.25, 640, 950)
    if HONK_T < k < HONK_T + 0.2:
        fr = shake(fr, 14, T)
    return fr

POND_CAM = ((0, -20, 4.0), (0, 4, 2.0), 30)
DUCKS = [(-3.5, 2.5), (2.5, 0.0), (3.5, 3.0), (-1.0, -2.5)]
def duck(bg, x, y, s, t, flying):
    dd = ImageDraw.Draw(bg)
    w = 60 * s
    dd.ellipse([x - w, y - w * 0.55, x + w, y + w * 0.55], fill=(250, 250, 245), outline=(20, 20, 20), width=max(2, int(5 * s)))
    hx, hy = x + w * 0.75, y - w * 0.6
    dd.ellipse([hx - w * 0.38, hy - w * 0.38, hx + w * 0.38, hy + w * 0.38], fill=(250, 250, 245), outline=(20, 20, 20), width=max(2, int(5 * s)))
    dd.polygon([(hx + w * 0.3, hy - w * 0.05), (hx + w * 0.75, hy + w * 0.08), (hx + w * 0.3, hy + w * 0.2)], fill=(255, 150, 20), outline=(20, 20, 20))
    dd.ellipse([hx + w * 0.02, hy - w * 0.15, hx + w * 0.14, hy - w * 0.03], fill=(20, 20, 20))
    if flying:
        a = math.sin(t * 30) * 0.9
        tip = (x - w * 0.1, y - w * 0.2 - w * 1.1 * math.cos(a))
        dd.polygon([(x - w * 0.5, y - w * 0.1), (x + w * 0.3, y - w * 0.1), tip], fill=(240, 240, 235), outline=(20, 20, 20))
    else:
        dd.arc([x - w * 0.6, y - w * 0.35, x + w * 0.3, y + w * 0.25], 200, 340, fill=(20, 20, 20), width=max(2, int(4 * s)))

SPLASH = []
def _land():
    st = SEG['pond']['start']
    ws = [a for a, b, w in WORDS if a >= st - 0.01 and w == 'POND']
    return ws[0] - st + 0.06 + 0.25
LAND = _land()
FLY = 1.5
def sc_pond(t, d, T):
    bg = img(R + 'pond.png').copy()
    # flight from the ramp (back-left, elevated) into the pond
    if t < LAND - FLY:
        k = t / (LAND - FLY)
        wx, wy, wz, tilt = lerp(-13, -5, k), 15.0, 3.0, 0
    elif t < LAND:
        k = (t - (LAND - FLY)) / FLY
        wx = lerp(-5, 0.0, k); wy = lerp(15, 1.2, k)
        wz = 3.0 + 7.0 * math.sin(math.pi * k) * 0.9 - 3.0 * k
        tilt = lerp(6, -35, k)
    else:
        wx, wy, wz, tilt = 0.0, 1.2, -0.75, -28
    gx, gy, ppm = proj(*POND_CAM, (wx, wy, wz))
    landed = t >= LAND
    # ducks before the car so the car draws over them when landed
    for i, (dx, dy) in enumerate(DUCKS):
        px, py, dp = proj(*POND_CAM, (dx, dy, 0.25))
        if landed:
            a = t - LAND
            if i == 0 and a > 1.3:
                # one duck comes back and sits on his head
                hx, hy, hp = proj(*POND_CAM, (0.0, 0.0, 0.9))
                k2 = ease((a - 1.3) / 0.8)
                fx, fy = lerp(px - 1.5 * 260 * 1.3, hx + 10, k2), lerp(py - (700 * 1.3 - 150 * 1.3 * 1.3), hy - hp * 1.55, k2)
                duck(bg, fx, fy, dp / 70, t, k2 < 1)
                continue
            px += (i - 1.5) * 260 * a; py -= 700 * a - 150 * a * a
            duck(bg, px, py, dp / 70, t + i, True)
        else:
            duck(bg, px, py, dp / 70, t + i, False)
    put_side(bg, 'rival', gx, gy, ppm, tilt)
    if t < LAND - FLY:
        bubble_text(bg, 'HONK!', gx - 260, gy - 260, 90, color=(255, 230, 40), rot=-8 + math.sin(t * 30) * 4)
        speed_lines(bg, t, (gx - 700, gy - 200, gx - 200, gy - 20), n=6)
    if landed:
        # water level covering the lower part of the car
        wx0, wy0, _ = proj(*POND_CAM, (0.0, 1.2, 0.05))
        cover = img(R + 'pond.png').crop((0, int(wy0 + 10), W, H))
        mask = Image.new('L', cover.size, 0)
        md = ImageDraw.Draw(mask)
        md.rectangle([int(gx - 5 * ppm), 0, int(gx + 5 * ppm), cover.height], fill=255)
        bg.paste(cover, (0, int(wy0 + 10)), mask)
        dt = t - LAND
        if not SPLASH:
            rnd = random.Random(3)
            for i in range(90):
                a = rnd.uniform(-math.pi * 0.95, -math.pi * 0.05); sp = rnd.uniform(400, 1500)
                SPLASH.append((rnd.uniform(-160, 160), math.cos(a) * sp, math.sin(a) * sp, rnd.uniform(8, 20), rnd.choice([(120, 190, 255), (230, 245, 255), (80, 150, 220)])))
        dd = ImageDraw.Draw(bg)
        for (ox, vx, vy, r, c) in SPLASH:
            px = gx + ox + vx * dt; py = wy0 + vy * dt + 1600 * dt * dt
            if py < wy0 + 40:
                dd.ellipse([px - r, py - r, px + r, py + r], fill=c, outline=(20, 60, 120), width=3)
        if dt < 1.2:
            bubble_text(bg, 'SPLASH!', gx, wy0 - 430, 120, color=(120, 200, 255), rot=-6, scale=min(1, 0.4 + dt * 5))
        if dt > 0.5:
            bubble_text(bg, 'QUACK!', 560, 560, 80, color=(255, 230, 40), rot=8, scale=min(1, (dt - 0.5) * 6))
        if dt > 1.1:
            # soaked rival pops out of the window
            hx, hy, hp = proj(*POND_CAM, (0.0, 0.0, 0.9))
            hd = chars.head('rival', 'shock', 0, False, height=int(hp * 1.8))
            yoff = 60 * (1 - ease((dt - 1.1) / 0.3))
            bg.alpha_composite(hd, (int(hx - hd.width / 2), int(hy - hd.height + yoff)))
            for i in range(4):
                y = hy - hd.height * 0.3 + ((dt * 300 + i * 50) % 160)
                dd.ellipse([hx - 70 + i * 45, y, hx - 58 + i * 45, y + 18], fill=(120, 190, 255), outline=(20, 60, 120))
    z = lerp(1.4, 1.75, ease((t - LAND + 0.3) / 0.6))
    if t < LAND - FLY:
        cx, cy = gx, gy - 100
    else:
        k = ease((t - (LAND - FLY)) / FLY)
        p0 = proj(*POND_CAM, (-5, 15, 3.0)); p1 = proj(*POND_CAM, (0.0, 1.2, 0.5))
        cx, cy = lerp(p0[0], p1[0], k), lerp(p0[1] - 100, p1[1] - 150, k)
    fr = zoom(bg, z, cx, cy)
    if LAND <= t < LAND + 0.5:
        fr = shake(fr, 18 * (1 - (t - LAND) / 0.5), T)
    return fr

SCENES = [('garage', sc_garage), ('boss', sc_boss), ('rival', sc_rival), ('race', sc_race), ('highway', sc_highway),
          ('mock', sc_mock), ('question', sc_question), ('hmirror', sc_hmirror), ('blind', sc_blind), ('closer', sc_closer),
          ('pass', sc_pass), ('rmirror', sc_rmirror), ('swerve', sc_swerve), ('pond', sc_pond)]

def scene_bounds():
    out = []
    for i, (nm, fn) in enumerate(SCENES):
        st = 0 if i == 0 else SEG[nm]['start'] - 0.06
        en = (SEG[SCENES[i + 1][0]]['start'] - 0.06) if i + 1 < len(SCENES) else SEG[nm]['start'] + SEG[nm]['dur'] + 2.2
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
        # one still from the middle of every scene (or listed scenes)
        for nm, fn, st, en in scene_bounds():
            if len(sys.argv) > 2 and nm not in sys.argv[2:]: continue
            for f in (0.3, 0.85):
                T = st + (en - st) * f
                frame_at(T).save(BASE + 'm_%s_%d.jpg' % (nm, int(f * 100)), quality=70)
    else:
        for i in map(int, sys.argv[2:]):
            render_scene(i, BASE + 'out/s%02d.mp4' % i)
