import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep008')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep008/'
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

# =============== EPISODE 008 HELPERS ===============
D = math.radians

@lru_cache(maxsize=600)
def _side_sprite(name, ppm, tilt, flip):
    im = img(SP + 'side_%s.png' % name)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    pad = 300
    big = Image.new('RGBA', (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    big.alpha_composite(im, (pad, pad))
    ax, ay = 540 + pad, 336 + pad
    if tilt:
        big = big.rotate(tilt, resample=Image.BICUBIC, center=(ax, ay))
    s = ppm / 60.0
    big = big.resize((max(1, int(big.width * s)), max(1, int(big.height * s))), Image.BILINEAR)
    return big, ax * s, ay * s

def put_side(stage, name, gx, gy, ppm, tilt=0.0, flip=False):
    im, ax, ay = _side_sprite(name, round(ppm, 0), round(tilt, 1), flip)
    stage.alpha_composite(im, (int(gx - ax), int(gy - ay)))

@lru_cache(maxsize=300)
def top_sprite(name, heading):
    im = img(SP + 'top_%s.png' % name)
    return im.rotate(heading, resample=Image.BICUBIC, expand=True)

TOP_C = (0.0, 4.0)
def T2S(x, y): return 540 + 36 * (x - TOP_C[0]), 960 - 36 * (y - TOP_C[1])

def put_top(stage, name, x, y, heading):
    sx, sy = T2S(x, y)
    im = top_sprite(name, int(round(heading)))
    stage.alpha_composite(im, (int(sx - im.width / 2), int(sy - im.height / 2)))

@lru_cache(maxsize=200)
def sign_img(nm, h):
    """sign on post sprite (sign_<nm>.png, 480x1280, ground at bottom) scaled to height h px."""
    im = img(SP + 'sign_%s.png' % nm)
    return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)

def put_sign(stage, nm, x, ground, ppm):
    im = sign_img(nm, int(1280 * ppm / 400))
    stage.alpha_composite(im, (int(x - im.width / 2), int(ground - im.height)))

@lru_cache(maxsize=200)
def plate(shape, w, sil=None, rot=0):
    im = img(SP + 'plate_%s.png' % shape)
    im = im.resize((w, w), Image.LANCZOS)
    if sil:
        a = im.split()[3]
        out = Image.new('RGBA', im.size, (15, 15, 18, 0))
        out.putalpha(a)
        inner = Image.new('RGBA', im.size, (*sil, 0))
        inner.putalpha(a.filter(ImageFilter.MinFilter(9)))
        out.alpha_composite(inner)
        im = out
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    return im

def put_plate(stage, shape, cx, cy, w, sil=None, rot=0):
    im = plate(shape, int(w), sil, int(rot))
    stage.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def pizza(stage, cx, cy, s, rot=0):
    S2 = 3
    w = int(s * 1.2)
    im = Image.new('RGBA', (w * S2, w * S2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    A, B, C = (w * S2 * 0.5, w * S2 * 0.95), (w * S2 * 0.08, w * S2 * 0.15), (w * S2 * 0.92, w * S2 * 0.15)
    d.polygon([A, B, C], fill=(250, 200, 70), outline=(20, 20, 20), width=5 * S2)
    d.polygon([(A[0], A[1] - 40 * S2 * s / 200), (B[0] + 30 * S2 * s / 200, B[1] + 35 * S2 * s / 200), (C[0] - 30 * S2 * s / 200, C[1] + 35 * S2 * s / 200)], fill=(255, 225, 90))
    d.rounded_rectangle([B[0] - 6 * S2, B[1] - 10 * S2, C[0] + 6 * S2, B[1] + 20 * S2 * s / 150], radius=12 * S2, fill=(200, 130, 50), outline=(20, 20, 20), width=5 * S2)
    for px, py in ((0.4, 0.35), (0.6, 0.38), (0.5, 0.6), (0.45, 0.48)):
        r = w * S2 * 0.06
        d.ellipse([w * S2 * px - r, w * S2 * py - r, w * S2 * px + r, w * S2 * py + r], fill=(200, 40, 30), outline=(20, 20, 20), width=3 * S2)
    im = im.resize((w, w), Image.LANCZOS)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    stage.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

@lru_cache(maxsize=20)
def chicken_img(w):
    S2 = 3; h = int(w * 1.15)
    im = Image.new('RGBA', (w * S2, h * S2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    W2, H2 = w * S2, h * S2; o = 6 * S2
    # comb
    for k in range(3):
        cx = W2 * (0.4 + k * 0.1)
        d.ellipse([cx - W2 * 0.07, H2 * 0.02, cx + W2 * 0.07, H2 * 0.16], fill=(225, 30, 30), outline=(20, 20, 20), width=o // 2)
    # body
    d.ellipse([W2 * 0.12, H2 * 0.3, W2 * 0.88, H2 * 0.98], fill=(250, 250, 245), outline=(20, 20, 20), width=o)
    # head
    d.ellipse([W2 * 0.28, H2 * 0.08, W2 * 0.72, H2 * 0.5], fill=(250, 250, 245), outline=(20, 20, 20), width=o)
    # face hole
    d.ellipse([W2 * 0.37, H2 * 0.18, W2 * 0.63, H2 * 0.42], fill=(250, 235, 215), outline=(20, 20, 20), width=o // 2)
    # beak
    d.polygon([(W2 * 0.45, H2 * 0.43), (W2 * 0.55, H2 * 0.43), (W2 * 0.5, H2 * 0.53)], fill=(255, 170, 20), outline=(20, 20, 20), width=o // 2)
    # wings
    for s in (-1, 1):
        x = W2 * 0.5 + s * W2 * 0.36
        d.ellipse([x - W2 * 0.13, H2 * 0.5, x + W2 * 0.13, H2 * 0.82], fill=(240, 240, 232), outline=(20, 20, 20), width=o)
    return im.resize((w, h), Image.LANCZOS)

def chef_hat(stage, cx, top, w):
    d = ImageDraw.Draw(stage)
    d.rectangle([cx - w * 0.35, top + w * 0.35, cx + w * 0.35, top + w * 0.62], fill=(250, 250, 250), outline=(20, 20, 20), width=6)
    for dx in (-0.25, 0, 0.25):
        d.ellipse([cx + dx * w - w * 0.25, top, cx + dx * w + w * 0.25, top + w * 0.5], fill=(250, 250, 250), outline=(20, 20, 20), width=6)
    d.rectangle([cx - w * 0.32, top + w * 0.3, cx + w * 0.32, top + w * 0.5], fill=(250, 250, 250))

def eye_icon(stage, cx, cy, w, look=(0, 0)):
    h = w * 0.55
    ov = Image.new('RGBA', (int(w + 40), int(h + 40)), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    ox, oy = 20, 20
    top = [(ox + w * u, oy + h / 2 - math.sin(math.pi * u) * h / 2) for u in [i / 30 for i in range(31)]]
    bot = [(ox + w * u, oy + h / 2 + math.sin(math.pi * u) * h / 2) for u in [i / 30 for i in range(31)]][::-1]
    d.polygon(top + bot, fill=(255, 255, 255), outline=(15, 15, 15), width=8)
    ix, iy = ox + w / 2 + look[0] * w * 0.2, oy + h / 2 + look[1] * h * 0.15
    r = h * 0.38
    d.ellipse([ix - r, iy - r, ix + r, iy + r], fill=(70, 130, 200), outline=(15, 15, 15), width=6)
    d.ellipse([ix - r * 0.45, iy - r * 0.45, ix + r * 0.45, iy + r * 0.45], fill=(10, 10, 12))
    d.ellipse([ix - r * 0.35, iy - r * 0.55, ix - r * 0.05, iy - r * 0.25], fill=(255, 255, 255))
    stage.alpha_composite(ov, (int(cx - ov.width / 2), int(cy - ov.height / 2)))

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

# =============== SCENES ===============
GROUND = 1870
PPM = 270  # yard px per metre (characters 1.8 m = 486 px)
SIGN_X = {'oct': 165, 'sq': 915}
YARD_X = {'hero': 350, 'boss': 540, 'rival': 730}
KIND = {'hero': 'signer', 'boss': 'boss', 'rival': 'rival'}

def yard_people(stage, t, who_talk=None, exprs=None, poses=None, props=None, flips=None, xs=None, hide=()):
    exprs = exprs or {}; poses = poses or {}; props = props or {}; flips = flips or {}; xs = xs or {}
    for k, x in YARD_X.items():
        if k in hide: continue
        c = chars.draw(KIND[k], exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=486, flip=flips.get(k, k == 'rival'), prop=props.get(k))
        put(stage, c, xs.get(k, x), GROUND)

def yard_signs(stage, oct_shape='oct_front'):
    put_sign(stage, oct_shape, SIGN_X['oct'], GROUND - 10, PPM)
    put_sign(stage, 'sq_front', SIGN_X['sq'], GROUND - 10, PPM)

SIGN_CY = GROUND - 10 - (2.55 * PPM)   # plate centre on the yard sign posts

def sc_saw(t, d, T):
    bg = img(R + 'yard.png').copy()
    # big plate on an easel in the middle, hero sawing at its right
    pw = 560
    cx, cy = 470, 1150
    dd = ImageDraw.Draw(bg)
    for a in (-1, 1):
        dd.line([(cx + a * 120, cy + 120), (cx + a * 230, GROUND)], fill=(120, 80, 40), width=22)
        dd.line([(cx + a * 120, cy + 120), (cx + a * 230, GROUND)], fill=(20, 20, 20), width=4)
    cut_ts = [0.3, 1.2, 2.1, 3.0]
    sq = plate('sq', pw)
    # mask: square minus corners already cut (partial for the corner in progress)
    a = pw / 2 * math.cos(D(22.5)) / 0.6   # plate px per sprite unit: plate sprite spans 1.2 m = pw px
    half = pw / 1.2 * 0.48 * math.cos(D(22.5))  # half side of the square in px
    o = pw / 1.2 * 0.48 * math.sin(D(22.5))     # half edge of the octagon in px
    c = pw / 2
    corners = [((c + half, c - half), (1, -1)), ((c + half, c + half), (1, 1)), ((c - half, c + half), (-1, 1)), ((c - half, c - half), (-1, -1))]
    mask = Image.new('L', (pw, pw), 255)
    md = ImageDraw.Draw(mask)
    done = 0
    for i, ((px, py), (sx, sy)) in enumerate(corners):
        k = (t - cut_ts[i]) / 0.7
        if k >= 1:
            md.polygon([(px, py), (px - sx * (half - o), py), (px, py - sy * (half - o))], fill=0)
            done += 1
    m2 = sq.copy(); m2.putalpha(Image.composite(sq.split()[3], Image.new('L', sq.size, 0), mask))
    if done == 4 and t > cut_ts[3] + 0.9:
        k = ease((t - cut_ts[3] - 0.9) / 0.3)
        oc = plate('oct', pw)
        m2 = Image.blend(m2, oc, k)
    bg.alpha_composite(m2, (int(cx - pw / 2), int(cy - pw / 2)))
    # falling corners
    for i, ((px, py), (sx, sy)) in enumerate(corners):
        k = (t - cut_ts[i]) / 0.7
        if k >= 1:
            ft = t - cut_ts[i] - 0.7
            tri = Image.new('L', (pw, pw), 0)
            ImageDraw.Draw(tri).polygon([(px, py), (px - sx * (half - o), py), (px, py - sy * (half - o))], fill=255)
            piece = sq.copy(); piece.putalpha(Image.composite(sq.split()[3], Image.new('L', sq.size, 0), tri))
            bb = tri.getbbox(); piece = piece.crop(bb)
            piece = piece.rotate(ft * 300 * sx, resample=Image.BICUBIC, expand=True)
            gx = cx - pw / 2 + (bb[0] + bb[2]) / 2 + sx * ft * 120
            gy = min(GROUND - 30, cy - pw / 2 + (bb[1] + bb[3]) / 2 + 900 * ft * ft)
            bg.alpha_composite(piece, (int(gx - piece.width / 2), int(gy - piece.height / 2)))
    # hero with saw at the corner currently being cut
    cur = min(3, max(0, sum(1 for ts in cut_ts if t >= ts) - 1))
    (px, py), (sx, sy) = corners[cur]
    tx, ty = cx - pw / 2 + px - sx * (half - o) / 2, cy - pw / 2 + py - sy * (half - o) / 2
    hero = chars.draw('signer', 'happy', 'paint', blink=blink(t), phase=t, height=720, prop='saw', flip=True)
    hx = 860
    put(bg, hero, hx, GROUND)
    sawing = cut_ts[cur] <= t < cut_ts[cur] + 0.7
    if sawing:
        sparks(bg, tx, ty, t, seed=cur)
        if int(t * 8) % 2 == 0:
            bubble_text(bg, 'ZZZT!', tx + sx * 120, ty - 110, 70, color=(255, 255, 255), rot=8)
    if t > cut_ts[3] + 1.0:
        bubble_text(bg, '8 SIDES!', cx, cy - pw / 2 - 90, 100, color=(255, 214, 0), rot=-5, scale=pop_in(t, cut_ts[3] + 1.0))
    z = lerp(1.25, 1.15, ease(t / d))
    return zoom(bg, z, 620, 1250)

def sc_boss(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_signs(bg)
    yard_people(bg, t, 'boss' if t > 0.3 else None, {'boss': 'squint' if t < d * 0.3 else 'angry', 'hero': 'happy', 'rival': 'smug'},
                {'boss': 'point', 'hero': 'stand'}, flips={'boss': True})
    k = pop_in(t, 0.5)
    bubble_text(bg, 'EIGHT CORNERS?!', 520, 640, 80, color=(255, 255, 255), rot=-4, scale=k)
    if t > d * 0.45:
        k2 = pop_in(t, d * 0.45)
        pizza(bg, 330, 860, 220 * k2 + 1, rot=math.sin(t * 5) * 10)
        bubble_text(bg, 'PIZZA CHEF?', 640, 870, 90, color=(255, 214, 0), rot=5, scale=k2)
    z = lerp(1.0, 1.05, ease(t / d))
    return zoom(bg, z, 540, 1300)

def sc_rival(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_signs(bg)
    laughing = t < d * 0.25
    yard_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'laugh' if laughing else 'smug'},
                {'rival': 'laugh' if laughing else 'point', 'boss': 'stand'}, flips={'rival': False})
    if laughing:
        bubble_text(bg, 'HEH HEH!', 760 + math.sin(t * 20) * 6, 1150, 80, rot=8)
    else:
        k = pop_in(t, d * 0.25)
        bubble_text(bg, 'CLEAN', 800, 690, 85, color=(255, 255, 255), rot=4, scale=k)
        bubble_text(bg, 'SQUARE', 800, 790, 95, color=(255, 214, 0), rot=4, scale=k)
        if t > d * 0.6:
            bubble_text(bg, '= PRO!', 800, 900, 90, color=(120, 255, 120), rot=-4, scale=pop_in(t, d * 0.6))
        # sparkle on the square sign
        dd = ImageDraw.Draw(bg)
        for i in range(3):
            ph = (t * 1.5 + i / 3) % 1
            x, y = SIGN_X['sq'] - 90 + i * 80, SIGN_CY - 110 + i * 60
            r = 22 * math.sin(math.pi * ph)
            dd.polygon([(x, y - r * 2), (x + r * 0.5, y), (x, y + r * 2), (x - r * 0.5, y)], fill=(255, 255, 255))
            dd.polygon([(x - r * 2, y), (x, y + r * 0.5), (x + r * 2, y), (x, y - r * 0.5)], fill=(255, 255, 255))
    z = lerp(1.05, 1.0, ease(t / d))
    return zoom(bg, z, 540, 1300)

def mini_cross(stage, cx, cy, s, shape, k):
    if k <= 0: return
    w = int(s * k)
    im = Image.new('RGBA', (w, w), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, w - 1], radius=w // 8, fill=(90, 160, 80), outline=(20, 20, 20), width=max(2, w // 40))
    rw = w * 0.26
    d.rectangle([w / 2 - rw / 2, 0, w / 2 + rw / 2, w], fill=(55, 55, 60))
    d.rectangle([0, w / 2 - rw / 2, w, w / 2 + rw / 2], fill=(55, 55, 60))
    stage.alpha_composite(im, (int(cx - w / 2), int(cy - w / 2)))
    pi = plate(shape, max(4, int(w * 0.36)))
    stage.alpha_composite(pi, (int(cx - w * 0.3 - pi.width / 2), int(cy - w * 0.28 - pi.height / 2)))

def sc_stakes(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_signs(bg)
    t2 = word_t('stakes', 'EACH') - 0.1
    t3 = word_t('stakes', 'IF') - 0.1
    suit = t >= t3
    yard_people(bg, t, 'boss', {'boss': 'neutral' if not suit else 'smug', 'hero': 'happy' if not suit else 'worried', 'rival': 'smug'},
                {'boss': 'wave' if t < t2 else ('stand' if suit else 'point'), 'hero': 'stand', 'rival': 'hips'},
                flips={'boss': True})
    if 0.3 < t < t2:
        bubble_text(bg, 'CONTEST!', 545, 760, 150, color=(255, 80, 60), rot=-6, scale=pop_in(t, 0.3))
    if t2 <= t < t3:
        k = ease(min(1, (t - t2) * 4))
        mini_cross(bg, 330, 820, 330, 'oct', k)
        mini_cross(bg, 760, 820, 330, 'sq', ease(min(1, (t - t2 - 0.3) * 4)))
        bubble_text(bg, 'BUSY CROSSROADS', 545, 560, 75, color=(255, 255, 255), rot=-3, scale=pop_in(t, t2))
    if suit:
        k = pop_in(t, t3, 5)
        bubble_text(bg, 'CRASH =', 545, 560, 90, color=(255, 90, 60), rot=-4, scale=k)
        ch = chicken_img(330)
        bg.alpha_composite(ch, (int(545 - ch.width / 2), int(640 + (1 - ease(min(1, (t - t3) * 3))) * 250)))
        if t > t3 + 0.8:
            bubble_text(bg, 'CHICKEN SUIT!', 545, 1060, 95, color=(255, 214, 0), rot=4, scale=pop_in(t, t3 + 0.8, 5))
    z = lerp(1.0, 1.04, ease(t / d))
    return zoom(bg, z, 540, 1300)

def sc_mock(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_signs(bg)
    yard_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'laugh'},
                {'rival': 'laugh', 'boss': 'stand'}, flips={'rival': True})
    if t > 0.5:
        hx = YARD_X['hero']
        drop = (1 - ease(min(1, (t - 0.5) * 3))) * 300
        chef_hat(bg, hx, GROUND - 486 - 60 - drop, 170)
    bubble_text(bg, 'NICE PIZZA,', 640, 900, 80, color=(255, 255, 255), rot=5, scale=pop_in(t, 0.2))
    if t > d * 0.45:
        bubble_text(bg, 'CHEF!', 640 + math.sin(t * 18) * 5, 1010, 110, color=(255, 214, 0), rot=-6, scale=pop_in(t, d * 0.45))
    z = lerp(1.1, 1.3, ease(t / d))
    return zoom(bg, z, 520, 1350)

def sc_question(t, d, T):
    bg = img(R + 'yard.png').copy()
    yard_signs(bg)
    yard_people(bg, t, None, {'boss': 'confused', 'hero': 'neutral', 'rival': 'confused'}, {}, flips={'boss': True})
    cx, cy = SIGN_X['oct'], SIGN_CY
    k = min(1, t * 4)
    bubble_text(bg, '?', cx + 210 + math.sin(t * 5) * 6, cy - 120, 200, color=(255, 214, 0), rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * k)
    if t > 0.5:
        bubble_text(bg, 'WHY 8 SIDES?', cx + 250, cy + 220, 70, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.5))
    z = lerp(1.9, 1.75, ease(t / d))
    return zoom(bg, z, cx + 220, cy + 120)

# ---- top-down traffic ----
MAIN_N = [2, 12, 22, -31, -41, -51, -61]       # northbound (x=+2), y0, 10 m/s
MAIN_S = [14, 4, -6, 48, 58, 68, 30.5 + 40]     # southbound (x=-2)
def main_traffic(bg, t, speed=10.0, gap=True, names=('car_blue', 'car_white', 'car_green', 'car_yellow', 'car_purple', 'car_red', 'car_white')):
    for i, y0 in enumerate(MAIN_N):
        y = y0 + speed * t
        if -25 < y < 32: put_top(bg, names[i % len(names)], 2.0, y, 90)
    for i, y0 in enumerate(MAIN_S):
        y = y0 - speed * t
        if -25 < y < 32: put_top(bg, names[(i + 3) % len(names)], -2.0, y, -90)

def sign_icons(bg, shape, k=1.0):
    # floating sign icons at the two cross-street stop lines
    for x, y in ((-5.6, 4.0), (5.6, 12.0)):
        sx, sy = T2S(x, y)
        dd = ImageDraw.Draw(bg)
        dd.line([(sx, sy), (sx, sy - 60)], fill=(60, 60, 65), width=8)
        put_plate(bg, shape, sx, sy - 90, 110 * k + 1)

def queue(bg, t, names, side, n=3, go_t=None, speed=9.0):
    """cross-street queue. side -1: eastbound from the left (y=6), +1: westbound from the right (y=10)."""
    y = 6.0 if side < 0 else 10.0
    hd = 0 if side < 0 else 180
    for i in range(n):
        x = side * (6.9 + i * 5.2)
        if go_t is not None and t > go_t + i * 0.9:
            dt = t - go_t - i * 0.9
            x = x - side * (dt * dt * 3 + dt * 2)
            if i > 0:
                x = max(x, side * 6.9) if side > 0 else min(x, side * 6.9) if False else x
        put_top(bg, names[i % len(names)], x, y, hd)

def sc_rush(t, d, T):
    bg = img(R + 'cross_day.png').copy()
    main_traffic(bg, t + 1.0, speed=12)
    queue(bg, t, ('car_red', 'car_green', 'car_white'), -1)
    queue(bg, t, ('car_yellow', 'car_blue', 'car_purple'), 1)
    sign_icons(bg, 'oct')
    bubble_text(bg, 'RUSH HOUR!', 540, 420, 120, color=(255, 90, 60), rot=-5, scale=pop_in(t, 0.2))
    return zoom(bg, lerp(1.0, 1.15, ease(t / d)), 540, 900)

POV_CAM = ((1.6, 2.0, 1.45), (-1.2, 30.0, 3.0), 30)
SIGN_POS = (-5.3, 18.7)
def sign_screen():
    x, y, _ = proj(*POV_CAM, (SIGN_POS[0], SIGN_POS[1], 2.7))
    return x, y

def sc_back(t, d, T):
    bg = img(R + 'pov_oct.png').copy()
    sx, sy = sign_screen()
    tn = word_t('back', 'NO') - 0.1
    tj = word_t('back', 'JUST') - 0.1
    z = lerp(1.2, 2.4, ease(t / (d * 0.6)))
    fr = zoom(bg, z, sx, sy + 150)
    # where the sign lands on screen after zoom
    cw, ch = W / z, H / z
    x0 = min(max(sx - cw / 2, 0), W - cw); y0 = min(max(sy + 150 - ch / 2, 0), H - ch)
    fx, fy = (sx - x0) * z, (sy - y0) * z
    if t > 0.6:
        arrow(fr, (fx + 330, fy - 260), (fx + 90, fy - 60))
        bubble_text(fr, 'THE BACK', fx + 360, fy - 330, 80, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.6))
    if t > tn:
        bubble_text(fr, 'NO WORD...', fx + 330, fy + 230, 80, color=(200, 205, 215), rot=4, scale=pop_in(t, tn))
    if t > tj:
        bubble_text(fr, 'JUST A SHAPE', fx + 300, fy + 340, 80, color=(255, 214, 0), rot=-3, scale=pop_in(t, tj))
    eye_icon(fr, 540, 1180, 220, look=(-0.8, -0.6))
    return fr

@lru_cache(None)
def blur_bg(name, r=16, bright=0.6):
    from PIL import ImageEnhance
    return ImageEnhance.Brightness(img(R + name).filter(ImageFilter.GaussianBlur(r))).enhance(bright)

def hair_head(stage, cx, cy, s, crazy=False, col=(70, 45, 25)):
    d = ImageDraw.Draw(stage)
    if crazy:
        pts = []
        for k in range(15):
            a = math.pi + k * math.pi / 14
            r = s * (1.25 if k % 2 == 0 else 0.8)
            pts.append((cx + math.cos(a) * r, cy - s * 0.1 + math.sin(a) * r))
        d.polygon(pts + [(cx + s * 0.8, cy + s * 0.2), (cx - s * 0.8, cy + s * 0.2)], fill=(250, 110, 20), outline=(20, 20, 20), width=6)
    d.rounded_rectangle([cx - s * 0.75, cy - s * 0.8, cx + s * 0.75, cy + s * 0.9], radius=s * 0.7, fill=col, outline=(20, 20, 20), width=6)
    d.rounded_rectangle([cx - s * 0.9, cy + s * 0.9, cx + s * 0.9, cy + s * 2.0], radius=s * 0.3, fill=(110, 120, 140), outline=(20, 20, 20), width=6)

def sc_shape(t, d, T):
    bg = blur_bg('cross_day.png').copy()
    ts = word_t('shape', 'SO') - 0.1
    tl = word_t('shape', 'LIKE') - 0.1
    shapes = ['tri', 'diamond', 'oct', 'rect', 'circle']
    if t < tl:
        bubble_text(bg, 'FROM BEHIND...', 540, 380, 85, color=(255, 255, 255), rot=-3, scale=pop_in(t, 0.2))
        for i, s in enumerate(shapes):
            col, row = i % 3, i // 3
            cx = 200 + col * 340 if row == 0 else 370 + (i - 3) * 340
            cy = 700 + row * 340
            k = ease(min(1, (t - 0.3 - i * 0.15) * 4))
            if k <= 0: continue
            glow = s == 'oct' and t > 1.6
            sc = 300 * k * (1 + (0.12 * math.sin(t * 8) if glow else 0))
            if glow:
                ov = Image.new('RGBA', bg.size, (0, 0, 0, 0))
                ImageDraw.Draw(ov).ellipse([cx - 190, cy - 190, cx + 190, cy + 190], fill=(255, 220, 40, 150))
                bg.alpha_composite(ov.filter(ImageFilter.GaussianBlur(30)))
            if glow and t > ts:
                put_plate(bg, 'oct', cx, cy, sc)
            else:
                put_plate(bg, s, cx, cy, sc, sil=(150, 155, 165))
            if t > 1.6 and s != 'oct':
                dd = ImageDraw.Draw(bg)
                dd.line([(cx - 70, cy - 70), (cx + 70, cy + 70)], fill=(230, 40, 40), width=14)
                dd.line([(cx + 70, cy - 70), (cx - 70, cy + 70)], fill=(230, 40, 40), width=14)
        if t > 1.6:
            bubble_text(bg, 'ONLY ONE', 200 + 340 * 2, 470, 60, color=(255, 214, 0), rot=6, scale=pop_in(t, 1.6))
            bubble_text(bg, 'HAS 8 SIDES!', 200 + 340 * 2, 530, 55, color=(255, 214, 0), rot=6, scale=pop_in(t, 1.6))
        if t > ts:
            bubble_text(bg, '= STOP!', 540, 1260, 120, color=(255, 70, 60), rot=-4, scale=pop_in(t, ts + 0.3))
    else:
        u = t - tl
        bubble_text(bg, 'BEST FRIEND?', 540, 420, 90, color=(255, 255, 255), rot=-3, scale=pop_in(u, 0.0))
        cols = [(60, 40, 25), (30, 30, 30), (150, 110, 60), (60, 40, 25)]
        for i in range(4):
            cx = 180 + i * 240
            crazy = i == 2
            hair_head(bg, cx, 860, 95, crazy=crazy, col=cols[i])
        if u > 0.9:
            bubble_text(bg, 'THAT HAIR!', 180 + 2 * 240, 620, 75, color=(255, 214, 0), rot=6, scale=pop_in(u, 0.9))
            arrow(bg, (660, 680), (650, 740))
        if u > 1.5:
            bubble_text(bg, "THAT'S HIM!", 540, 1190, 100, color=(120, 255, 120), rot=-4, scale=pop_in(u, 1.5))
    return bg

def sc_clear(t, d, T):
    bg = img(R + 'cross_day.png').copy()
    main_traffic(bg, t)
    # cross cars wait, then go in the gap (main road clear 1.3s..3.3s)
    queue(bg, t, ('car_red', 'car_green'), -1, n=2, go_t=1.4)
    queue(bg, t, ('car_yellow', 'car_purple'), 1, n=2, go_t=1.7)
    sign_icons(bg, 'oct')
    if t > 0.3:
        bubble_text(bg, 'SMOOTH!', 540, 420, 120, color=(120, 255, 120), rot=-5, scale=pop_in(t, 0.3))
    if t > d * 0.55:
        bubble_text(bg, 'NO HORNS', 540, 1460 - 200, 80, color=(255, 255, 255), rot=4, scale=pop_in(t, d * 0.55))
    hd = chars.head('signer', 'happy', 0, blink(t), height=300)
    bg.alpha_composite(hd, (40, 1500 - hd.height))
    return zoom(bg, 1.1, 540, 960)

def sc_lost(t, d, T):
    bg = img(R + 'cross_day.png').copy()
    tc = word_t('lost', 'CRUNCH') - 0.15
    tg = word_t('lost', 'TWO') - 0.1
    # main road: one blue car approaching north, red car waiting on the left; both stop/start
    # blue: x=2, y; red: y=6, x
    bump = 2.0
    if t < tg:
        u = min(1, t / 1.2)
        by = lerp(-14, -2.8, ease(u))          # blue stops short (unsure)
        rx = -6.9
    else:
        u = (t - tg) / max(0.2, tc - tg)
        by = lerp(-2.8, 3.6, min(1, u))
        rx = lerp(-6.9, 0.4, min(1, u))
    put_top(bg, 'car_white', -2.0, lerp(24, 18, ease(min(1, t / 1.5))), -90)
    put_top(bg, 'car_purple', 6.9, 10.0, 180)
    crashed = t >= tc
    put_top(bg, 'car_blue', 2.0, by, 90 + (12 if crashed else 0))
    put_top(bg, 'car_red', rx, 6.0, 0 + (-15 if crashed else 0))
    sign_icons(bg, 'sq')
    if 0.5 < t < tg:
        for x, y in ((2.0, by), (-6.9, 6.0), (6.9, 10.0)):
            sx, sy = T2S(x, y)
            bubble_text(bg, '?', sx + 50, sy - 80 + math.sin(t * 6 + x) * 8, 90, color=(255, 255, 255), scale=pop_in(t, 0.5))
        bubble_text(bg, 'WHO STOPS?', 540, 420, 100, color=(255, 255, 255), rot=-4, scale=pop_in(t, 0.5))
    if tg <= t < tc:
        bubble_text(bg, 'GO!', 380, 600, 90, color=(120, 255, 120), rot=-8, scale=pop_in(t, tg))
        bubble_text(bg, 'GO!', 760, 1260, 90, color=(120, 255, 120), rot=8, scale=pop_in(t, tg + 0.15))
    if crashed:
        sx, sy = T2S(1.2, 6.2)
        dd = ImageDraw.Draw(bg)
        rnd = random.Random(3)
        pts = []
        for k in range(16):
            a = k * math.pi / 8; r = (150 if k % 2 == 0 else 80) * min(1, (t - tc) * 6)
            pts.append((sx + math.cos(a) * r, sy + math.sin(a) * r))
        dd.polygon(pts, fill=(255, 214, 0), outline=(20, 20, 20), width=6)
        bubble_text(bg, 'CRUNCH!', 540, 420, 140, color=(255, 70, 60), rot=-6, scale=min(1, 0.4 + (t - tc) * 5))
        # rival head, shocked
        hd = chars.head('rival', 'shock', 0, blink(t), height=300)
        bg.alpha_composite(hd, (W - 40 - hd.width, 1500 - hd.height))
    fr = zoom(bg, 1.15, 540, 900)
    if tc < t < tc + 0.5:
        fr = shake(fr, 14 * (1 - (t - tc) / 0.5), T)
    return fr

STREET_CAM = ((0.6, -5.0, 1.45), (0.6, 30.0, 3.4), 24)
STREET_Y = 12.0
def street_pt(x, y=STREET_Y, z=0.0): return proj(*STREET_CAM, (x, y, z))

FEATHERS = [(random.Random(i).uniform(-1, 1), random.Random(i + 99).uniform(0.6, 1.3), random.Random(i + 7).uniform(0, 0.6), random.Random(i + 3).uniform(0, 6)) for i in range(60)]
def feather(d, x, y, s, rot):
    ca, sa = math.cos(rot), math.sin(rot)
    pts = []
    for k in range(16):
        a = k / 16 * 2 * math.pi
        px, py = math.cos(a) * 26 * s, math.sin(a) * 9 * s
        pts.append((x + px * ca - py * sa, y + px * sa + py * ca))
    d.polygon(pts, fill=(252, 252, 250), outline=(40, 40, 45))
    d.line([(x - 26 * s * ca, y - 26 * s * sa), (x + 26 * s * ca, y + 26 * s * sa)], fill=(170, 170, 175), width=2)

def sc_splash(t, d, T):
    bg = img(R + 'street_sq.png').copy()
    tb = word_t('splash', 'BURIES') - 0.15
    tp = word_t('splash', 'PILLOW') - 0.5
    tbo = word_t('splash', 'BOSS') - 0.3
    RX, RY = -0.6, 11.2
    rx, ry, rp = street_pt(RX, RY)
    rh = int(rp * 1.8)
    # truck comes from the right driving left (flip), swerving
    u = ease(min(1, max(0, (t - tp) / max(0.2, tb - tp))))
    tx = lerp(22.0, RX + 4.0, u)
    tilt = math.sin(t * 9) * 5 if t < tb else 4 * ease(min(1, (t - tb) / 0.3))
    hx, hy, hp = street_pt(tx, STREET_Y + 1.6)
    put_side(bg, 'ptruck', hx, hy, hp, tilt=tilt, flip=True)
    dd = ImageDraw.Draw(bg)
    buried = t > tb + 0.8
    if not buried:
        if t < tp + 0.4:
            pose, ex = 'arms_up', 'angry'
        else:
            pose, ex = 'arms_up', 'shock'
        c = chars.draw('rival', ex, pose, mouth_open=talking(t) if t < tp else 1, blink=blink(t, 2), phase=t, height=rh, flip=False)
        run_x = lerp(rx - 260, rx, ease(min(1, t / 0.8)))
        put(bg, c, run_x, ry - (abs(math.sin(t * 12)) * 20 if t < 0.8 else 0))
        if t < tp:
            bubble_text(bg, 'YOU CHEATED!', rx, ry - rh - 70, 60, color=(255, 255, 255), rot=6, scale=pop_in(t, 0.2))
        elif t < tb:
            bubble_text(bg, 'SCREECH!', hx - 40, hy - hp * 3.6, 70, color=(255, 120, 60), rot=-4, scale=pop_in(t, tp))
    if t > tb:
        dt = t - tb
        pk = ease(dt / 0.8)
        pw, ph_ = rh * 0.8 * pk, rh * 0.8 * pk
        if pk > 0:
            dd.ellipse([rx - pw, ry - ph_, rx + pw, ry + ph_ * 0.3], fill=(245, 245, 242), outline=(30, 30, 35), width=6)
            rnd = random.Random(8)
            for i in range(int(30 * pk)):
                a = rnd.uniform(math.pi, 2 * math.pi); r = rnd.uniform(0.2, 0.9)
                feather(dd, rx + math.cos(a) * pw * r, ry + math.sin(a) * ph_ * r * 0.9, rh / 300, rnd.uniform(0, 6))
        if buried:
            hd = chars.head('rival', 'shock' if dt < 2.0 else 'worried', 0, blink(t), height=int(rh * 0.42)).copy()
            yoff = 60 * (1 - ease((dt - 0.8) / 0.3))
            bg.alpha_composite(hd, (int(rx - hd.width / 2), int(ry - ph_ - hd.height * 0.55 + yoff)))
            feather(dd, rx + 20, ry - ph_ - hd.height * 0.55 + yoff, rh / 220, 0.4)
        src = street_pt(tx - 1.0, STREET_Y + 0.4, 2.5)
        for sx_, sp, t0, rot in FEATHERS:
            dt2 = dt - t0
            if 0 <= dt2 < 1.6:
                p = dt2 / 1.6
                x = lerp(src[0], rx + sx_ * rh * 0.9, p) + math.sin(dt2 * 7 + rot) * 30
                y = lerp(src[1], ry - rh * 0.3, p) - math.sin(math.pi * p) * 300 * sp
                feather(dd, x, y, rh / 260, rot + dt2 * 5)
        if dt < 1.4:
            bubble_text(bg, 'POOF!', 540, 600, 130, color=(255, 255, 255), rot=-6, scale=min(1, 0.4 + dt * 5))
    if t >= tbo:
        v = ease((t - tbo) / 0.6)
        bp = street_pt(-3.5, 9.6)
        bh = int(bp[2] * 1.8)
        c = chars.draw('boss', 'smug', 'point', blink=blink(t, 5), phase=t, height=bh, flip=False)
        bxp = lerp(-200, bp[0], v)
        put(bg, c, bxp, bp[1])
        ch = chicken_img(int(bh * 0.6))
        bg.alpha_composite(ch, (int(bxp + bh * 0.25), int(bp[1] - bh * 0.75)))
        if t > tbo + 0.6:
            bubble_text(bg, 'SUIT UP!', bxp + 80, bp[1] - bh - 80, 80, color=(255, 214, 0), rot=-4, scale=pop_in(t, tbo + 0.6))
    fr = zoom(bg, 1.5, 470, 900)
    if tb < t < tb + 0.5:
        fr = shake(fr, 12 * (1 - (t - tb) / 0.5), T)
    return fr

SCENES = [('saw', sc_saw), ('boss', sc_boss), ('rival', sc_rival), ('stakes', sc_stakes), ('mock', sc_mock),
          ('question', sc_question), ('rush', sc_rush), ('back', sc_back), ('shape', sc_shape), ('clear', sc_clear),
          ('lost', sc_lost), ('splash', sc_splash)]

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
        for nm, fn, st, en in scene_bounds():
            if len(sys.argv) > 2 and nm not in sys.argv[2:]: continue
            for f in (0.3, 0.85):
                T = st + (en - st) * f
                frame_at(T).save(BASE + 'm_%s_%d.jpg' % (nm, int(f * 100)), quality=70)
    else:
        for i in map(int, sys.argv[2:]):
            render_scene(i, BASE + 'out/s%02d.mp4' % i)
