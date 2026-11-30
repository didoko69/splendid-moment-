import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/amb')
import chars

W, H, FPS = 1080, 1920, 30
R = '/home/claude/amb/renders/'
SP = '/home/claude/amb/sprites/'
TIM = json.load(open('/home/claude/amb/timing.json'))
SEG = {s['name']: s for s in TIM}
CAPFONT = ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf', 118)
BIGFONT = ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf', 150)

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

# ---------- camera projection (matches lib3d.camera) ----------
def proj(cam, target, lens, p, res=(W, H)):
    cam = np.array(cam, float); f = np.array(target, float) - cam; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f)
    v = np.array(p, float) - cam
    x, y, z = v @ r, v @ u, v @ f
    fpx = lens / 36 * max(res)
    return res[0] / 2 + fpx * x / z, res[1] / 2 - fpx * y / z, fpx / z  # px per meter at depth

def side_sprite(name, ppm, tilt=0.0):
    return _side_sprite(name, round(ppm, 1), round(tilt, 1))

@lru_cache(maxsize=400)
def _side_sprite(name, ppm, tilt):
    im = img(SP + 'side_%s.png' % name)
    s = ppm / 60.0
    im2 = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    if tilt:
        im2 = im2.rotate(tilt, resample=Image.BICUBIC, expand=False)
    return im2, 450 * s, 282 * s  # anchor of origin-ground

def put_side(stage, name, gx, gy, ppm, tilt=0.0, shadow=True):
    im, ax, ay = side_sprite(name, ppm, tilt)
    if shadow:
        sh = Image.new('RGBA', stage.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
    stage.alpha_composite(im, (int(gx - ax), int(gy - ay)))

def top_sprite(name, rot=0.0):
    return _top(name, round(rot, 1))

@lru_cache(maxsize=400)
def _top(name, rot):
    im = img(SP + 'top_%s.png' % name)
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC)
    return im

def glow(stage, x, y, r, color, a=0.8):
    g = _glow(r, color, round(a, 2))
    stage.alpha_composite(g, (int(x - g.width / 2), int(y - g.height / 2)))

@lru_cache(maxsize=64)
def _glow(r, color, a):
    s = int(r * 4)
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r], fill=(*color, int(255 * a)))
    return im.filter(ImageFilter.GaussianBlur(r * 0.6))

def bubble_text(stage, txt, x, y, size=150, color=(255, 230, 40), rot=0, scale=1.0):
    font = ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf', max(10, int(size * scale)))
    bb = font.getbbox(txt, stroke_width=int(14 * scale))
    im = Image.new('RGBA', (bb[2] - bb[0] + 40, bb[3] - bb[1] + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((20 - bb[0], 20 - bb[1]), txt, font=font, fill=color, stroke_width=int(14 * scale), stroke_fill=(15, 15, 15))
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    stage.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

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
            out.append((t, t + d, w.strip(',.').upper()))
            t += d
    return out
WORDS = word_times()
KEY = {'AMBULANCE', 'BACKWARDS', 'MIRROR', 'RACE', 'PERFECTLY', 'WHY', 'FRUIT', 'STAND', 'BEDPANS', 'LEFT', 'RIGHT', 'HORN'}

@lru_cache(maxsize=600)
def cap_img(word, sc):
    font = CAPFONT if sc == 100 else ImageFont.truetype(CAPFONT.path, int(118 * sc / 100))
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

def shake(frame, amt, T):
    if amt <= 0: return frame
    dx = int(math.sin(T * 91) * amt); dy = int(math.cos(T * 77) * amt)
    return frame.transform(frame.size, Image.AFFINE, (1, 0, -dx, 0, 1, -dy), resample=Image.BILINEAR)

# =============== SCENES ===============
SFX = []  # (time, name, gain)
def sfx(t, name, g=1.0): SFX.append((t, name, g))

def windshield_mask(cam, tgt, lens, amb_x=1.75):
    pts = []
    for (lx, ly, lz) in [(2.72 - 0.129, 0.95, 2.102), (2.72 - 0.129, -0.95, 2.102), (2.72 + 0.129, -0.95, 1.398), (2.72 + 0.129, 0.95, 1.398)]:
        x, y, _ = proj(cam, tgt, lens, (amb_x - ly, lx, lz))
        pts.append((x, y))
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m, pts

SHOT_CAM = ((-1.2, 9.5, 1.1), (1.75, 0, 1.6), 26)
WS_MASK, WS_PTS = windshield_mask(*SHOT_CAM)

def driver_in_ws(stage, kind, expr, mouth, bl, wob=0):
    # driver seat: local (1.9, 0.5, 1.55) -> world (1.25, 1.9, 1.55)
    x, y, ppm = proj(*SHOT_CAM, (1.75 - 0.5, 1.85, 1.62))
    h = chars.head(kind, expr, mouth, bl, height=int(1.05 * ppm))
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    layer.alpha_composite(h, (int(x - h.width / 2 + wob), int(y - h.height * 0.55)))
    a = layer.getchannel('A')
    a = Image.fromarray(np.minimum(np.array(a), np.array(WS_MASK)))
    layer.putalpha(a)
    stage.alpha_composite(layer)
    # glass reflection streak
    return stage

def sc_garage(t, d, T):
    bg = img(R + 'garage.png').copy()
    hero = chars.draw('hero', 'happy', 'paint', mouth_open=0, blink=blink(t), phase=t, height=470, prop='brush', flip=True)
    put(bg, hero, 1029, 1442)
    # fresh paint sparkle
    if int(t * 6) % 2 == 0:
        glow(bg, 890, 1040, 10, (255, 255, 255), 0.6)
    z = lerp(1.9, 1.25, ease(t / d))
    return zoom(bg, z, 860, 1060)

YARD_X = {'hero': 210, 'boss': 540, 'rival': 870}
def yard_people(stage, t, who_talk=None, exprs=None, poses=None, props=None):
    exprs = exprs or {}; poses = poses or {}; props = props or {}
    for k, x in YARD_X.items():
        c = chars.draw(k, exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=600, flip=(k == 'rival' or (k == 'boss' and poses.get('boss') == 'point')), prop=props.get(k))
        put(stage, c, x, 1880)

def sc_boss(t, d, T):
    bg = img(R + 'yard.png').copy()
    # boss points at the backwards word
    yard_people(bg, t, 'boss' if t > 0.4 else None, {'boss': 'angry', 'hero': 'happy', 'rival': 'neutral'}, {'boss': 'point', 'hero': 'stand'})
    bg2 = bg
    z = lerp(1.15, 1.35, ease(t / d))
    return zoom(bg2, z, 400, 1350)

def sc_rival(t, d, T):
    bg = img(R + 'yard.png').copy()
    laughing = t < d * 0.45
    yard_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'happy', 'rival': 'laugh' if laughing else 'smug'},
                {'rival': 'laugh' if laughing else 'hips', 'boss': 'stand'})
    if laughing:
        bubble_text(bg, 'HA HA!', 870 + math.sin(t * 20) * 6, 1120, 90, rot=8)
    z = lerp(1.35, 1.2, ease(t / d))
    return zoom(bg, z, 760, 1350)

def sc_race(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_people(bg, t, 'boss', {'boss': 'neutral', 'hero': 'happy', 'rival': 'smug' if t < d * 0.55 else 'worried'},
                {'boss': 'wave' if t < 1.5 else 'stand', 'hero': 'stand', 'rival': 'hips'}, {'boss': 'stopwatch' if t < 1.5 else None})
    if 0.8 < t < 1.6:
        bubble_text(bg, 'RACE!', 540, 1060, 140, color=(255, 80, 60), rot=-6, scale=min(1, (t - 0.8) * 6))
    if t > d * 0.62:
        k = min(1, (t - d * 0.62) * 5)
        bubble_text(bg, '1 YEAR', 540, 980, 120, color=(255, 230, 40), rot=5, scale=k)
        bubble_text(bg, 'OF BEDPANS', 540, 1100, 90, color=(255, 255, 255), rot=5, scale=k)
    z = lerp(1.0, 1.08, ease(t / d))
    return zoom(bg, z, 540, 1300)

LANES = [351, 477, 603, 729]
PPM_TOP = 36
def jam_cars(seed=4, ystart=-100, yend=1150, skip=()):
    random.seed(seed)
    cars = []
    for li, lx in enumerate(LANES):
        y = ystart
        while y < yend:
            if (li, len(cars)) not in skip:
                cars.append([lx + random.uniform(-6, 6), y, 'car%d' % random.randrange(7), li])
            y += random.uniform(200, 240)
    return cars

JAM = jam_cars()
def amb_top(stage, name, x, y, t, rot=0):
    sp = top_sprite(name, rot)
    stage.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height / 2)))
    on = int(t * 6) % 2
    glow(stage, x - 14, y - 68, 26, (255, 40, 40) if on else (40, 90, 255), 0.75)
    glow(stage, x + 14, y - 68, 26, (40, 90, 255) if on else (255, 40, 40), 0.75)

def sc_jam(t, d, T):
    bg = img(R + 'highway_top.png').copy()
    for c in JAM:
        sp = top_sprite(c[2]); bg.alpha_composite(sp, (int(c[0] - 180), int(c[1] - 180)))
    k = ease(t / d)
    amb_top(bg, 'amb_hero', LANES[1], lerp(2150, 1400, k), t)
    amb_top(bg, 'amb_rival', LANES[2], lerp(2250, 1400, k), t + 0.08)
    z = lerp(1.0, 1.15, k)
    return zoom(bg, z, 540, 1150)

def sc_rshot(t, d, T):
    bg = img(R + 'shot_rival.png').copy()
    driver_in_ws(bg, 'rival', 'smug', 0, blink(t))
    z = lerp(1.0, 1.55, ease(t / d))
    tx, ty, _ = proj(*SHOT_CAM, (1.75, 3.47, 1.28))
    return zoom(bg, z, lerp(540, tx, ease(t / d)), lerp(1100, ty, ease(t / d)))

MIR_BOX = (150, 260, 930, 600)  # x0,y0,x1,y1
def mirror_scene(src, t, expr, flip_k=1.0, lean=0.0, label=None):
    bg = img(R + 'windshield.png').copy()
    x0, y0, x1, y1 = MIR_BOX
    mw, mh = x1 - x0, y1 - y0
    m = img(R + src)
    m = m.resize((mw, int(m.height * mw / m.width)), Image.LANCZOS)
    m = m.crop((0, (m.height - mh) // 2, mw, (m.height - mh) // 2 + mh))
    # flip_k: 1 = mirrored (what a mirror shows), -1 = direct view
    sx = abs(flip_k)
    if flip_k > 0:
        m = m.transpose(Image.FLIP_LEFT_RIGHT)
    if sx < 0.999:
        nw = max(2, int(mw * sx))
        m2 = m.resize((nw, mh), Image.BILINEAR)
        m = Image.new('RGBA', (mw, mh), (20, 20, 20, 255)); m.alpha_composite(m2, ((mw - nw) // 2, 0))
    mask = Image.new('L', (mw, mh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, mw - 1, mh - 1], radius=60, fill=255)
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle([x0 - 22, y0 - 22, x1 + 22, y1 + 22], radius=80, fill=(25, 25, 28))
    d.rectangle([(x0 + x1) / 2 - 18, 0, (x0 + x1) / 2 + 18, y0 - 20], fill=(25, 25, 28))
    bg.paste(m, (x0, y0), mask)
    # glass sheen
    sheen = Image.new('RGBA', (mw, mh), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(mw * 0.1, 0), (mw * 0.25, 0), (mw * 0.05, mh), (0, mh)], fill=(255, 255, 255, 40))
    bg.paste(sheen, (x0, y0), Image.fromarray(np.minimum(np.array(sheen.getchannel('A')), np.array(mask))))
    # dashboard
    d.polygon([(0, 1500), (1080, 1440), (1080, 1920), (0, 1920)], fill=(38, 38, 42))
    d.line([(0, 1500), (1080, 1440)], fill=(10, 10, 10), width=10)
    # driver bust (lower left) + wheel
    hs = int(520 + lean * 140)
    hd = chars.head('driver', expr, 0, blink(t) and expr != 'squint', height=hs)
    bg.alpha_composite(hd, (int(790 - hs / 2 - lean * 80), int(950 - lean * 150)))
    d.ellipse([560, 1480, 1060, 1980], outline=(15, 15, 15), width=46)
    d.ellipse([755, 1675, 865, 1785], fill=(15, 15, 15))
    if label:
        bubble_text(bg, label[0], label[1], label[2], label[3], color=label[4], rot=label[5])
    return bg

def sc_rmirror(t, d, T):
    lean = ease((t - d * 0.6) / (d * 0.3)) if t > d * 0.6 else 0
    bg = mirror_scene('mirror_rival.png', t, 'squint' if t > 1.0 else 'neutral', 1.0, lean)
    if t > d * 0.5:
        bubble_text(bg, '???', 700, 900, 130, color=(255, 255, 255), rot=-8, scale=min(1, (t - d * 0.5) * 6))
    z = lerp(1.0, 1.35, ease(t / d))
    return zoom(bg, z, 540, lerp(960, 600, ease(t / d)))

def sc_swerve(t, d, T):
    bg = img(R + 'highway_top.png').copy()
    # hero in lane 1 drives up; cars in lane 1 ahead dodge to shoulder alternately
    hy = lerp(1900, -150, ease(t / d) * 0.25 + (t / d) * 0.75)
    beats = [0.25, 0.62, 0.8]
    lane1 = [c for c in JAM if c[3] == 1]
    lane1.sort(key=lambda c: -c[1])
    ks = {}
    for i, c in enumerate(lane1):
        dist = hy - c[1]
        ks[id(c)] = (ease((300 - dist) / 170), -1 if i % 2 == 0 else 1)
    for c in JAM:
        x, y = c[0], c[1]
        rot = 0
        if c[3] == 1:
            k, side = ks[id(c)]
            x = c[0] + side * 78 * k
            rot = -side * 16 * math.sin(math.pi * k)
        else:
            for c1 in lane1:
                k, side = ks[id(c1)]
                if abs(c1[1] - y) < 130 and ((side < 0 and c[3] == 0) or (side > 0 and c[3] == 2)):
                    x = c[0] + side * 20 * k
        sp = top_sprite(c[2], rot)
        bg.alpha_composite(sp, (int(x - 180), int(y - 180)))
    # rival stuck in lane 2
    amb_top(bg, 'amb_rival', LANES[2], 1340 + 30 * ease(t / d), t + 0.08)
    amb_top(bg, 'amb_hero', LANES[1], hy, t)
    z = 1.12
    return zoom(bg, z, 540, lerp(1300, 700, ease(t / d)))

def sc_question(t, d, T):
    bg = img(R + 'shot_hero.png').copy()
    driver_in_ws(bg, 'hero', 'happy', 0, blink(t))
    k = min(1, t * 4)
    bubble_text(bg, '?', 540 + math.sin(t * 5) * 10, 520, 330, color=(255, 214, 0), rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * k)
    z = lerp(1.25, 1.05, ease(t / d))
    return zoom(bg, z, 540, 900)

def sc_hmirror(t, d, T):
    # 0..~1.0: direct view (backwards); flip on 'flips'; then mirror reads correctly
    ft0, ft1 = 1.0, 1.9
    if t < ft0: fk = -1.0
    elif t < ft1: fk = lerp(-1, 1, ease((t - ft0) / (ft1 - ft0)))
    else: fk = 1.0
    if abs(fk) < 0.05: fk = 0.05 if fk >= 0 else -0.05
    expr = 'confused' if t < ft1 else ('shock' if t < d * 0.75 else 'happy')
    lab = None
    if t > d * 0.78:
        lab = ('READS RIGHT!', 540, 700, 66, (120, 255, 120), -4)
    bg = mirror_scene('mirror_hero.png', t, expr, fk, 0.0, lab)
    z = lerp(1.05, 1.5, ease((t - d * 0.45) / (d * 0.4)))
    return zoom(bg, z, 540, lerp(900, 480, ease((t - d * 0.45) / (d * 0.4))))

def sc_alien(t, d, T):
    bg = mirror_scene('mirror_rival.png', t, 'confused', 1.0, 0.0)
    bubble_text(bg, '???', 760, 880, 140, color=(255, 255, 255), rot=10, scale=min(1, t * 5))
    return zoom(bg, 1.3, 540, 650)

BR_CAM = ((0, -32, 3.0), (0, 0, 4.0), 28)
def sc_bridge(t, d, T):
    bg = img(R + 'bridge.png').copy()
    xw = lerp(-14, 12, t / d)
    gx, gy, ppm = proj(*BR_CAM, (xw, -2.2, 0.62))
    put_side(bg, 'amb_hero', gx, gy, ppm)
    on = int(t * 6) % 2
    lx, ly, _ = proj(*BR_CAM, (xw + 1.9, -2.2, 2.9))
    glow(bg, lx, ly, 22, (255, 40, 40) if on else (40, 90, 255), 0.8)
    cx, cy, _ = proj(*BR_CAM, (xw + 2, -2.2, 3.0))
    fr = zoom(bg, 1.9, cx, cy + 60).convert('RGBA')
    bubble_text(fr, '1 MILE AHEAD', 540, 620, 100, color=(255, 214, 0), rot=-4, scale=min(1, t * 5))
    return fr

ST_CAM = ((0, -26, 2.8), (0, 2, 3.0), 30)
def street_frame(t, truck_x, rival_x, rival_y=-2.25, tilt=0.0, honk=False, extra=None, shk=0.0, T=0):
    bg = img(R + 'street.png').copy()
    # rival (may move to far side, drawn first if farther)
    gx, gy, ppm = proj(*ST_CAM, (rival_x, rival_y, 0.0))
    tx, ty, tppm = proj(*ST_CAM, (truck_x, -2.25, 0.0))
    put_side(bg, 'amb_rival', gx, gy, ppm, tilt)
    on = int(t * 6) % 2
    lx, ly, _ = proj(*ST_CAM, (rival_x + 1.9, rival_y, 2.4))
    glow(bg, lx, ly, 20, (255, 40, 40) if on else (40, 90, 255), 0.8)
    put_side(bg, 'truck', tx, ty, tppm)
    if honk:
        hx, hy, _ = proj(*ST_CAM, (rival_x + 3.0, rival_y, 3.2))
        bubble_text(bg, 'HONK!', hx + 40, hy - 60 + math.sin(t * 30) * 5, 100, color=(255, 230, 40), rot=-10)
    if extra: extra(bg)
    return bg

HONKS = (0.3, 1.5, 2.7, 3.9)
def zw(bg, z, wx, wy=-2.25, wz=1.4):
    x, y, _ = proj(*ST_CAM, (wx, wy, wz))
    return zoom(bg, z, x, y)

def trucker_head(bg, truck_x, expr):
    hx, hy, ppm = proj(*ST_CAM, (truck_x + 3.2, -3.5, 2.6))
    hd = chars.head('trucker', expr, 0, False, height=int(ppm * 1.0))
    bg.alpha_composite(hd, (int(hx - hd.width / 2), int(hy - hd.height / 2)))

def sc_honk(t, d, T):
    truck_x = lerp(3, 11, t / d)
    rival_x = truck_x - 10
    honk = any(a <= t < a + 0.6 for a in HONKS)
    bg = street_frame(t, truck_x, rival_x, honk=honk)
    if t > d * 0.55:
        trucker_head(bg, truck_x, 'confused')
    return zw(bg, 2.0, (truck_x - 4.85 + rival_x + 3.5) / 2 + 0.5)

def sc_stop(t, d, T):
    k = ease(t / 0.35)
    truck_x = lerp(11, 12, k)
    rival_x = lerp(1, 2.6, t / d)
    bg = street_frame(t, truck_x, rival_x)
    trucker_head(bg, truck_x, 'squint')
    fr = zw(bg, 2.0, (truck_x - 4.85 + rival_x + 3.5) / 2 + 0.5).convert('RGBA')
    if t < 0.7:
        bubble_text(fr, 'STOP!', 760, 600, 120, color=(255, 60, 60), rot=6, scale=min(1, t * 6))
    return fr

FRUIT = []
HIT = 2.6
def sc_crash(t, d, T):
    hit = HIT
    if t < hit:
        k = max(0, (t - 0.9) / (hit - 0.9))
        rx = lerp(2.6, 3.4, ease(k))
        ry = lerp(-2.25, 3.4, ease(k) ** 1.4)
        tilt = -14 * math.sin(k * math.pi * 0.9)
    else:
        rx, ry, tilt = 3.4, 3.4, 6
    def extra(bg):
        if t >= hit:
            cx, cy, _ = proj(*ST_CAM, (3.0, 6.0, 1.5))
            if not FRUIT:
                random.seed(3)
                for i in range(70):
                    a = random.uniform(-2.9, -0.2); sp = random.uniform(500, 1400)
                    FRUIT.append((cx + random.uniform(-80, 80), cy, math.cos(a) * sp, math.sin(a) * sp,
                                  random.choice([(255, 130, 0), (220, 20, 20), (250, 215, 30), (90, 180, 30)]), random.uniform(10, 18)))
            dt = t - hit
            dd = ImageDraw.Draw(bg)
            for (x, y, vx, vy, c, r) in FRUIT:
                px = x + vx * dt; py = y + vy * dt + 1400 * dt * dt
                if py < 2000:
                    dd.ellipse([px - r, py - r, px + r, py + r], fill=c, outline=(20, 20, 20), width=3)
            if dt < 0.9:
                bubble_text(bg, 'CRASH!', cx, cy - 330, 70, color=(255, 80, 40), rot=-8, scale=min(1, 0.4 + dt * 5))
    bg = street_frame(t, 12, rx, ry, tilt, extra=extra)
    if t > hit + 0.25:
        trucker_head(bg, 12, 'shock')
    z = 2.0 if t < hit else 2.0 + 0.3 * ease((t - hit) / 0.5)
    fr = zw(bg, z, lerp(4.5, 4.0, ease(t / hit)), lerp(-2.25, 1.0, ease(t / hit)), 1.4)
    if hit <= t < hit + 0.6:
        fr = shake(fr, 22 * (1 - (t - hit) / 0.6), T)
    return fr

SCENES = [('garage', sc_garage), ('boss', sc_boss), ('rival', sc_rival), ('race', sc_race), ('jam', sc_jam),
          ('rshot', sc_rshot), ('rmirror', sc_rmirror), ('swerve', sc_swerve), ('question', sc_question),
          ('hmirror', sc_hmirror), ('alien', sc_alien), ('bridge', sc_bridge), ('honk', sc_honk), ('stop', sc_stop),
          ('crash', sc_crash)]

def scene_bounds():
    out = []
    for i, (nm, fn) in enumerate(SCENES):
        st = 0 if i == 0 else SEG[nm]['start'] - 0.06
        en = (SEG[SCENES[i + 1][0]]['start'] - 0.06) if i + 1 < len(SCENES) else SEG[nm]['start'] + SEG[nm]['dur'] + 0.6
        out.append((nm, fn, st, en))
    return out

def frame_at(T):
    for nm, fn, st, en in scene_bounds():
        if st <= T < en:
            fr = fn(T - st, en - st, T)
            fr = fr.convert('RGBA')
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
            frame_at(T).save('/home/claude/amb/test_%05.1f.jpg' % T, quality=80)
    else:
        for i in map(int, sys.argv[2:]):
            render_scene(i, '/home/claude/amb/out/s%02d.mp4' % i)
