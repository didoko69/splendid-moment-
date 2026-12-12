import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep014')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep014/'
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



# =============== EPISODE 014 HELPERS ===============
KEY = {'BUMPS', 'F', 'J', 'PIMPLES', 'TYPING', 'RACE', 'LOSER', 'PRINTER', 'FOREVER', 'FLIES', 'KEYS', 'SLOW',
       'BUMP', 'BOY', 'WHY', 'GUESS', 'LIGHTS', 'OUT', 'NOBODY', 'SEE', 'FEEL', 'HOME', 'ROW', 'WITHOUT', 'LOOKING',
       'SWITCH', 'DARK', 'PERFECTLY', 'OFF', 'GIBBERISH', 'TIE', 'EVERY', 'KEYBOARD', 'INDEX'}
HERO, RIVAL, BOSS = 'typist', 'clerk', 'boss'
WHT = (255, 255, 255)
CLOSE_CAM = ((6.75, -8.6, 4.4), (6.75, -2.6, 0.4), 31)
OFFICE_CAM = ((0.0, -5.4, 1.6), (0.0, 0.0, 1.05), 30)
PRINT_CAM = ((0.15, -3.4, 1.45), (0.35, 0.0, 0.95), 30)
DESK_X = (-0.95, 0.95)
SEAT_Y = 0.55
ROWS = [('1234567890', 0.0, 0.0), ('QWERTYUIOP', 1.5, -1.0), ('ASDFGHJKL;', 1.75, -2.0), ('ZXCVBNM,./', 2.25, -3.0)]
TOP_C, TOP_PPU = (7.25, -1.6), 1920 / 26.0

def key_pos(ch):
    for row, x0, y in ROWS:
        if ch in row: return (x0 + row.index(ch) + 0.5, y)

TOP_DY = -230
def top_px(x, y): return 540 + (x - TOP_C[0]) * TOP_PPU, 960 + TOP_DY - (y - TOP_C[1]) * TOP_PPU

def cp(p): return proj(*CLOSE_CAM, p)
def op(p): return proj(*OFFICE_CAM, p)
def pp_(p): return proj(*PRINT_CAM, p)

BUMP = {ch: cp((key_pos(ch)[0], key_pos(ch)[1] - 0.27, 0.67)) for ch in 'FJ'}

# ---------- office ----------
def office_stage(hero=('happy', 'type'), rival=('smug', 'type'), t=0.0, htalk=False, rtalk=False, dark=0.0, glow=True):
    bg = img(R + 'office.png').copy()
    for (kind, (expr, pose), x, talk, fl, sd) in ((HERO, hero, DESK_X[0], htalk, False, 0), (RIVAL, rival, DESK_X[1], rtalk, True, 3)):
        fx, fy, pp = op((x, SEAT_Y, 0.12))
        c = chars.draw(kind, expr, pose, mouth_open=talking(t) if talk else 0, blink=blink(t, sd), phase=t,
                       height=int(1.75 * pp), flip=fl)
        put_c(bg, c, fx, fy)
    bg.alpha_composite(img(R + 'office_desks.png'))
    if dark > 0:
        bg = darkness(bg, dark, glow)
    return bg

@lru_cache(None)
def glow_layer():
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for x in DESK_X:
        side = -1 if x < 0 else 1
        mx, my, pp = op((x + side * 0.52, 0.12, 1.16))
        hx, hy, _ = op((x, SEAT_Y, 1.25))
        for (cx, cy, r, a) in ((mx, my, 0.55 * pp, 150), ((mx + hx) / 2, (my + hy) / 2, 0.75 * pp, 90)):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(120, 170, 255, a))
    return ov.filter(ImageFilter.GaussianBlur(45))

def darkness(fr, k, glow=True):
    dk = Image.blend(fr.convert('RGB'), Image.new('RGB', fr.size, (4, 8, 22)), 0.86 * k).convert('RGBA')
    if glow and k > 0.5:
        g = glow_layer()
        lit = Image.composite(fr, Image.new('RGBA', fr.size, (0, 0, 0, 0)), g.getchannel('A').point(lambda v: min(255, v * 2)))
        lit = Image.blend(lit.convert('RGB'), Image.new('RGB', fr.size, (60, 90, 160)), 0.35).convert('RGBA')
        lit.putalpha(g.getchannel('A').point(lambda v: int(min(255, v * 1.6) * k)))
        dk.alpha_composite(lit)
    return dk

OFF_ZC = (0, 1080)
def ozoom(bg, z=1.25, cx=540, cy=None):
    return zoom(bg, 1.12, cx, cy if cy is not None else op((0, 0.3, 0.9))[1] - 120)

def progress(fr, x, y, frac, label, col, w=360):
    d = ImageDraw.Draw(fr)
    d.rounded_rectangle([x - w / 2, y, x + w / 2, y + 54], radius=27, fill=(30, 30, 40), outline=WHT, width=6)
    if frac > 0.02:
        d.rounded_rectangle([x - w / 2 + 8, y + 8, x - w / 2 + 8 + (w - 16) * min(1, frac), y + 46], radius=19, fill=col)
    bubble_text(fr, label, x, y - 40, 50, color=WHT)

def screen_card(fr, x, y, lines, col, scale=1.0, w=900):
    if scale <= 0.02: return
    h = 120 + 120 * len(lines)
    card = Image.new('RGBA', (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([20, 20, w + 20, h + 20], radius=30, fill=(20, 22, 30), outline=WHT, width=10)
    d.rectangle([20, 20, w + 20, 90], fill=(70, 75, 95)); d.rounded_rectangle([20, 20, w + 20, 100], radius=30, outline=WHT, width=10)
    for i, c in enumerate(((255, 90, 80), (255, 200, 60), (100, 220, 100))):
        d.ellipse([50 + i * 50, 40, 80 + i * 50, 70], fill=c)
    f = ImageFont.truetype(FONTP, 30)
    d.text((w / 2 + 20, 55), 'REPORT.DOC', font=f, fill=WHT, anchor='mm')
    fb = ImageFont.truetype(FONTP, 92)
    for i, ln in enumerate(lines):
        d.text((w / 2 + 20, 175 + i * 120), ln, font=fb, fill=col, anchor='mm')
    if scale < 1: card = card.resize((int(card.width * scale), int(card.height * scale)), Image.BILINEAR)
    comp(fr, card, x - card.width / 2, y - card.height / 2)

# ---------- icons ----------
@lru_cache(maxsize=40)
def pimple_key(s):
    def f(d, W2, H2, o):
        d.rounded_rectangle([W2 * 0.05, H2 * 0.08, W2 * 0.95, H2 * 0.95], radius=W2 * 0.14, fill=(200, 200, 205), outline=INKC, width=o)
        d.rounded_rectangle([W2 * 0.14, H2 * 0.1, W2 * 0.86, H2 * 0.8], radius=W2 * 0.12, fill=(245, 245, 245), outline=INKC, width=o)
        fnt = ImageFont.truetype(FONTP, int(H2 * 0.36))
        d.text((W2 * 0.38, H2 * 0.38), 'F', font=fnt, fill=INKC, anchor='mm')
        for (x, y, r) in ((0.62, 0.58, 0.09), (0.7, 0.33, 0.06), (0.42, 0.66, 0.05)):
            d.ellipse([W2 * (x - r), H2 * (y - r), W2 * (x + r), H2 * (y + r)], fill=(235, 70, 70), outline=INKC, width=o // 2)
            d.ellipse([W2 * (x - r * 0.4), H2 * (y - r * 0.6), W2 * (x), H2 * (y - r * 0.2)], fill=(255, 220, 220))
    return icon(f, int(s), int(s))

@lru_cache(maxsize=40)
def switch_icon(s, on=False):
    def f(d, W2, H2, o):
        d.rounded_rectangle([W2 * 0.18, H2 * 0.04, W2 * 0.82, H2 * 0.96], radius=W2 * 0.1, fill=(245, 242, 230), outline=INKC, width=o)
        d.rounded_rectangle([W2 * 0.38, H2 * 0.25, W2 * 0.62, H2 * 0.75], radius=W2 * 0.05, fill=(210, 205, 190), outline=INKC, width=o)
        y0, y1 = (0.27, 0.5) if on else (0.5, 0.73)
        d.rounded_rectangle([W2 * 0.4, H2 * y0, W2 * 0.6, H2 * y1], radius=W2 * 0.04, fill=(255, 255, 255), outline=INKC, width=o // 2)
    return icon(f, int(s * 0.62), int(s))

@lru_cache(maxsize=40)
def printer_icon(s):
    im = img(R + 'printer.png')
    x0, y0, _ = pp_((0.12, 0.0, 1.35)); x1, y1, _ = pp_((1.18, 0.0, -0.05))
    cr = im.crop((int(x0), int(y0), int(x1), int(y1))).convert('RGBA')
    r = s / max(cr.size)
    cr = cr.resize((int(cr.width * r), int(cr.height * r)), Image.LANCZOS)
    out = Image.new('RGBA', (cr.width + 24, cr.height + 24), (0, 0, 0, 0))
    ImageDraw.Draw(out).rounded_rectangle([0, 0, out.width - 1, out.height - 1], radius=22, fill=WHT, outline=INKC, width=6)
    out.alpha_composite(cr, (12, 12))
    return out

# ---------- hands (reason diagram) ----------
SKINC = (250, 222, 196)
FINGERS = {'L': ['A', 'S', 'D', 'F'], 'R': ['J', 'K', 'L', ';']}

def draw_hand(fr, side, lift, dim=1.0):
    """cartoon hand seen from above: palm below the keyboard, fingertips on the home-row keys. lift in px."""
    d = ImageDraw.Draw(fr)
    keys = FINGERS[side]
    tips = [top_px(*key_pos(k)) for k in keys]
    tips = [(x, y - lift) for x, y in tips]
    px = sum(x for x, _ in tips) / 4 + (-30 if side == 'L' else 30)
    py = tips[0][1] + 330
    col = tuple(int(c * dim) for c in SKINC)
    for (x, y) in tips:
        d.line([(px + (x - px) * 0.25, py - 60), (x, y + 10)], fill=INKC, width=62)
        d.line([(px + (x - px) * 0.25, py - 60), (x, y + 10)], fill=col, width=46)
        d.ellipse([x - 31, y - 22, x + 31, y + 40], fill=col, outline=INKC, width=8)
    th = (px + (120 if side == 'L' else -120), py - 170)
    d.line([(px, py - 20), th], fill=INKC, width=66); d.line([(px, py - 20), th], fill=col, width=50)
    d.ellipse([th[0] - 32, th[1] - 32, th[0] + 32, th[1] + 32], fill=col, outline=INKC, width=8)
    d.ellipse([px - 150, py - 110, px + 150, py + 150], fill=col, outline=INKC, width=9)
    d.rectangle([px - 140, py - 30, px + 140, py + 150], fill=col)
    d.line([(px - 150, py + 10), (px - 150, py + 160)], fill=INKC, width=9); d.line([(px + 150, py + 10), (px + 150, py + 160)], fill=INKC, width=9)
    return tips

def ring(fr, x, y, r, col, w=10):
    d = ImageDraw.Draw(fr)
    d.ellipse([x - r, y - r, x + r, y + r], outline=INKC, width=w + 8)
    d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=w)

# =============== SCENES ===============
def close_frame(z, cx=None, cy=None):
    bg = img(R + 'keys_close.png').copy()
    mx = (BUMP['F'][0] + BUMP['J'][0]) / 2; my = BUMP['F'][1]
    return zoom(bg, z, cx if cx is not None else mx, cy if cy is not None else my)

def bump_marks(fr, z, t, tF, tJ, cx=None, cy=None):
    mx = (BUMP['F'][0] + BUMP['J'][0]) / 2 if cx is None else cx
    my = BUMP['F'][1] if cy is None else cy
    cw, ch = W / z, H / z
    x0 = min(max(mx - cw / 2, 0), W - cw); y0 = min(max(my - ch / 2, 0), H - ch)
    for ch_, t0 in (('F', tF), ('J', tJ)):
        if t > t0:
            bx, by, _ = BUMP[ch_]
            sx, sy = (bx - x0) * z, (by - y0) * z
            k = pop_in(t, t0, 4)
            dashed_circle(fr, sx, sy, 95 * z, 60 * z, k, YEL, 12)
            arrow(fr, (sx + (-1 if ch_ == 'F' else 1) * 60, sy + 330), (sx, sy + 70 * z), col=YEL, w=20, head=56) if k > 0.6 else None

def sc_hook(t, d, T):
    z = lerp(1.0, 1.08, ease(t / d))
    fr = close_frame(z)
    if t < 2.0:
        bubble_text(fr, 'WHY DO F & J', 540, 300, 112, color=WHT, rot=-3)
        bubble_text(fr, 'HAVE BUMPS?', 540, 450, 122, color=YEL, rot=-3)
    else:
        inset(fr, HERO, 'happy', talking(t), blink(t), 40, 170, 290)
    bump_marks(fr, z, t, word_t('hook', 'F') - 0.1, word_t('hook', 'J') - 0.1)
    return fr

def sc_mock(t, d, T):
    tb = word_t('mock', 'BUMPS') - 0.1
    tp = word_t('mock', 'PIMPLES') - 0.1
    bg = office_stage(hero=('happy' if t < tp else 'worried', 'type'),
                      rival=('laugh' if t < tb else 'smug', 'laugh' if t < tb or t > tp else 'point'), t=t, rtalk=t > tb)
    fr = ozoom(bg, 1.3)
    if t < tb:
        bubble_text(fr, 'PFFFT!', 700, 400, 140, color=WHT, rot=6, scale=pop_in(t, 0.15))
    else:
        bubble_text(fr, 'BUMPS?', 700, 360, 130, color=WHT, rot=-4, scale=pop_in(t, tb))
        if t > tp:
            bubble_text(fr, 'PIMPLES?!', 600, 520, 140, color=YEL, rot=-4, scale=pop_in(t, tp))
            put_icon(fr, pimple_key(int(220 * pop_in(t, tp + 0.1)) + 4), 540, 720, math.sin(t * 6) * 8)
    return fr

def sc_stakes(t, d, T):
    tl = word_t('stakes', 'LOSER') - 0.1
    bg = office_stage(hero=('happy' if t < tl else 'squint', 'stand'), rival=('smug', 'hips'), t=t)
    fr = ozoom(bg, 1.3)
    inset(fr, BOSS, 'neutral', talking(t), blink(t, 5), 40, 160, 270)
    if t < tl:
        bubble_text(fr, 'TYPING', 700, 300, 130, color=WHT, rot=-3, scale=pop_in(t, 0.2))
        bubble_text(fr, 'RACE!', 700, 440, 170, color=YEL, rot=-3, scale=pop_in(t, 0.5))
    else:
        bubble_text(fr, 'LOSER =', 700, 300, 110, color=RED, rot=4, scale=pop_in(t, tl))
        bubble_text(fr, 'FIXES THE PRINTER', 540, 470, 82, color=WHT, rot=4, scale=pop_in(t, tl + 0.3))
        tf = word_t('stakes', 'FOREVER') - 0.1
        if t > tf:
            bubble_text(fr, 'FOREVER!', 540, 580, 110, color=YEL, rot=4, scale=pop_in(t, tf))
        pi = printer_icon(int(260 * pop_in(t, tl + 0.5)) + 4)
        put_icon(fr, pi, 830, 760, math.sin(t * 5) * 5)
    return fr

def race_bars(fr, hf, rf, rcol=YEL):
    progress(fr, 270, 640, hf, 'HIM', GRN, 330)
    progress(fr, 810, 640, rf, 'RIVAL', rcol, 330)

def clacks(fr, t, x, y, seed=0):
    rnd = random.Random(int(t * 7) + seed)
    bubble_text(fr, rnd.choice(['CLACK!', 'TAP!', 'CLICK!']), x + rnd.uniform(-60, 60), y + rnd.uniform(-20, 20), 60,
                color=WHT, rot=rnd.uniform(-12, 12))

def sc_race(t, d, T):
    tn = word_t('race', 'TOO') - 0.1
    bg = office_stage(hero=('neutral', 'type'), rival=('squint' if t < tn else 'laugh', 'type'), t=t, rtalk=t > tn)
    fr = ozoom(bg, 1.3)
    race_bars(fr, 0.15 + 0.2 * t / d, 0.2 + 0.45 * t / d)
    clacks(fr, t, 820, 1210, 1)
    if t < tn:
        bubble_text(fr, 'EYES ON THE KEYS', 540, 330, 82, color=WHT, rot=-3, scale=pop_in(t, 0.3))
    else:
        bubble_text(fr, 'TOO SLOW,', 600, 300, 100, color=WHT, rot=4, scale=pop_in(t, tn))
        bubble_text(fr, 'BUMP BOY!', 600, 420, 130, color=YEL, rot=4, scale=pop_in(t, tn + 0.3))
    return fr

def sc_question(t, d, T):
    tg = word_t('question', 'GUESS') - 0.1
    z = lerp(1.1, 1.35, ease(t / d))
    fr = close_frame(z)
    bump_marks(fr, z, t, 0.0, 0.0)
    bubble_text(fr, '?', 920 + math.sin(t * 5) * 6, 700, 240, color=YEL, rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * min(1, t * 4))
    bubble_text(fr, 'WHY THE', 520, 260, 130, color=WHT, rot=-3, scale=pop_in(t, 0.2))
    bubble_text(fr, 'BUMPS?', 520, 400, 160, color=YEL, rot=-3, scale=pop_in(t, 0.4))
    if t > tg:
        bubble_text(fr, 'GUESS WHY!', 540, 1250, 120, color=YEL, rot=3, scale=pop_in(t, tg))
    return fr

def sc_dark(t, d, T):
    toff = 0.35
    k = 0 if t < toff else 1
    tn = word_t('dark', 'NOBODY') - 0.1
    bg = office_stage(hero=('neutral', 'type'), rival=('shock' if t > toff + 0.2 else 'laugh', 'arms_up' if t > toff + 0.2 else 'type'),
                      t=t, dark=k)
    fr = ozoom(bg, 1.3)
    if t > toff:
        bubble_text(fr, 'CLICK!', 760, 300, 110, color=WHT, rot=-8, scale=pop_in(t, toff))
        bubble_text(fr, 'BLACKOUT!', 540, 440, 140, color=YEL, rot=-3, scale=pop_in(t, toff + 0.25))
        if t - toff < 0.25: fr = shake(fr, 8, T)
    if t > tn:
        bubble_text(fr, "CAN'T SEE THE KEYS!", 540, 600, 74, color=RED, rot=3, scale=pop_in(t, tn))
    return fr

def sc_reason(t, d, T):
    src = img(R + 'keys_top.png')
    bg = Image.new('RGBA', (W, H))
    bg.paste(src, (0, TOP_DY))
    bg.paste(src.crop((0, H + TOP_DY, W, H)), (0, H + TOP_DY))
    bg = Image.blend(bg.convert('RGB'), Image.new('RGB', bg.size, (4, 8, 22)), 0.7).convert('RGBA')
    tfe = word_t('reason', 'FEEL') - 0.1
    tho = word_t('reason', 'HOME') - 0.1
    tsw = word_t('reason', 'SWITCH') - 0.15
    fr = bg.copy()
    # hands come down from below: index first
    land = min(1, max(0, (t - tfe + 0.6) / 0.6))
    lift = lerp(160, 0, ease(land))
    for s in 'LR':
        draw_hand(fr, s, lift)
    if t > tfe:
        for ch in 'FJ':
            x, y = top_px(*key_pos(ch))
            ph = ((t - tfe) * 1.4) % 1
            ring(fr, x, y + 10, 40 + ph * 70, YEL, 8)
    if tfe < t < tho:
        bubble_text(fr, 'FEEL THE', 540, 250, 110, color=WHT, rot=-3, scale=pop_in(t, tfe))
        bubble_text(fr, 'BUMPS!', 540, 390, 150, color=YEL, rot=-3, scale=pop_in(t, tfe + 0.2))
    if t > tho:
        for s in 'LR':
            for k in FINGERS[s]:
                x, y = top_px(*key_pos(k))
                ring(fr, x, y + 10, 46, GRN, 7)
        bubble_text(fr, 'HOME ROW,', 540, 250, 110, color=WHT, rot=-3, scale=pop_in(t, tho))
        bubble_text(fr, 'NO LOOKING!', 540, 390, 120, color=GRN, rot=-3, scale=pop_in(t, tho + 0.4))
    if t < tfe:
        bubble_text(fr, 'IN THE DARK...', 540, 300, 110, color=WHT, rot=-3, scale=pop_in(t, 0.1))
    if t > tsw:
        on = t > tsw + 0.5
        put_icon(fr, switch_icon(int(250 * pop_in(t, tsw)) + 4, on), 860, 1660, math.sin(t * 4) * 5)
        bubble_text(fr, 'LIKE A LIGHT', 400, 1600, 80, color=WHT, rot=3, scale=pop_in(t, tsw))
        bubble_text(fr, 'SWITCH!', 400, 1720, 110, color=YEL, rot=3, scale=pop_in(t, tsw + 0.2))
    return fr

def sc_win(t, d, T):
    bg = office_stage(hero=('happy', 'type'), rival=('worried', 'type'), t=t, dark=1)
    fr = ozoom(bg, 1.3)
    race_bars(fr, lerp(0.35, 1.0, ease(t / (d * 0.8))), 0.65, rcol=RED)
    clacks(fr, t, 260, 1210, 2)
    bubble_text(fr, 'PERFECT!', 540, 360, 140, color=GRN, rot=-4, scale=pop_in(t, 0.1))
    return fr

def sc_fall(t, d, T):
    tg = word_t('fall', 'GIBBERISH') - 0.1
    tp = word_t('fall', 'PRINTER') - 0.35
    if t < tp:
        bg = office_stage(hero=('happy', 'type'), rival=('shock', 'type'), t=t, dark=1)
        fr = ozoom(bg, 1.3)
        sc = pop_in(t, 0.1, 5)
        screen_card(fr, 540, 640, ['YJR TR[PTY', 'OD FPMR'], (255, 110, 90), sc)
        bubble_text(fr, 'ONE KEY OFF!', 540, 300, 100, color=YEL, rot=-3, scale=pop_in(t, 0.2))
        if t > tg:
            bubble_text(fr, 'GIBBERISH!', 540, 960, 140, color=RED, rot=5, scale=pop_in(t, tg))
        return fr
    u = t - tp
    bg = img(R + 'printer.png').copy()
    sx, sy, spp = pp_((0.6, 0.02, 0.98))
    pull = min(1, u / 1.2)
    fx, fy, ppp = pp_((lerp(-0.45, -0.15, ease(pull)), -0.15, 0))
    h = int(1.75 * ppp)
    c = chars.draw(RIVAL, 'shock' if u > 0.25 else 'worried', 'arms_up' if u > 0.25 else 'point', blink=False, phase=t, height=h)
    top = fy - c.height
    nx, ny = fx, top + 0.47 * c.height
    put_c(bg, c, fx, fy)
    # tie stretched from his collar into the paper slot
    dd = ImageDraw.Draw(bg)
    ty = top + 0.5 * c.height
    dd.polygon([(fx, ty - 16), (sx - 30, sy - 16), (sx - 30, sy + 16), (fx, ty + 16)], fill=(220, 50, 40), outline=INKC, width=7)
    fr = zoom(bg, 1.05, (fx + sx) / 2, 1000)
    if u > 0.3:
        bubble_text(fr, 'CRUNCH!', 640, 320, 140, color=YEL, rot=-6, scale=pop_in(t, tp + 0.3))
        bubble_text(fr, 'GULP!', 300, 500, 110, color=WHT, rot=6, scale=pop_in(t, tp + 0.6))
        if u - 0.3 < 0.3: fr = shake(fr, 10, T)
    return fr

def sc_loop(t, d, T):
    z = lerp(1.15, 1.0, ease(t / d))
    fr = close_frame(z)
    bump_marks(fr, z, t, 0.0, 0.0)
    te = word_t('loop', 'EVERY') - 0.1
    if t > te:
        bubble_text(fr, 'EVERY', 540, 300, 120, color=WHT, rot=-3, scale=pop_in(t, te))
        bubble_text(fr, 'KEYBOARD!', 540, 440, 150, color=YEL, rot=-3, scale=pop_in(t, te + 0.2))
    return fr

SCENES = [('hook', sc_hook), ('mock', sc_mock), ('stakes', sc_stakes), ('race', sc_race), ('question', sc_question),
          ('dark', sc_dark), ('reason', sc_reason), ('win', sc_win), ('fall', sc_fall), ('loop', sc_loop)]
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
