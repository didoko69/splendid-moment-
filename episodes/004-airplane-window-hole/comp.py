import json, math, random, sys, subprocess, os
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, '/home/claude/ep004')
import chars

W, H, FPS = 1080, 1920, 30
BASE = '/home/claude/ep004/'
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
KEY = {'HOLE', 'TINY', 'WINDOW', 'PURPLE', 'AIR', 'CONDITIONING', 'SEALED', 'TIGHT', 'TEST', 'FLIGHT', 'TOOTHBRUSH', 'SCRUB',
       'SPARKLES', 'LEAKY', 'WHY', 'THIRTY', 'FIVE', 'THOUSAND', 'FIFTY', 'BELOW', 'ZERO', 'THREE', 'LAYERS', 'MIDDLE', 'OUTER',
       'PUSH', 'SPARE', 'TIRE', 'DAMP', 'ESCAPE', 'CRYSTAL', 'CLEAR', 'FOGS', 'FREEZES', 'WHITE', 'GAP', 'FAILS', 'BOY'}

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

# =============== HANGAR ===============
HANGAR_CAM = ((0, -11.0, 1.7), (0, 3, 2.4), 24)
WINPART = (-1.5, -4.3, 0.9)
WIN_CENTER = (WINPART[0], WINPART[1] - 0.06, WINPART[2] + 0.55)
KIND = {'hero': 'pz_hero', 'boss': 'boss', 'rival': 'rival'}
LINE_X = {'hero': 200, 'boss': 540, 'rival': 880}

def hangar_people(stage, t, who_talk=None, exprs=None, poses=None, props=None, flips=None, skip=(), purple=0.0):
    exprs = exprs or {}; poses = poses or {}; props = props or {}; flips = flips or {}
    for k, x in LINE_X.items():
        if k in skip: continue
        c = chars.draw(KIND[k], exprs.get(k, 'neutral'), poses.get(k, 'stand'), mouth_open=talking(t) if who_talk == k else 0,
                       blink=blink(t, len(k)), phase=t, height=600, flip=flips.get(k, k == 'rival'), prop=props.get(k))
        if k == 'boss' and purple > 0:
            c = tint_skin(c, tuple(int(lerp(s, p, purple)) for s, p in zip((250, 248, 244), (185, 110, 225))))
        put(stage, c, x, 1870)

def shavings(stage, x, y, t, n=16, seed=0):
    d = ImageDraw.Draw(stage)
    rnd = random.Random(seed)
    for i in range(n):
        ph = (t * 1.6 + rnd.uniform(0, 1)) % 1
        vx = rnd.uniform(-220, 220); vy = rnd.uniform(-380, -120)
        px = x + vx * ph; py = y + vy * ph + 700 * ph * ph
        r = rnd.uniform(4, 9)
        d.ellipse([px - r, py - r, px + r, py + r], fill=(235, 245, 255), outline=(90, 110, 130), width=2)

def magnifier(stage, cx, cy, r, content_fn):
    """draw a round magnifier panel; content_fn(im, r) draws into an RGBA square of size 2r."""
    im = Image.new('RGBA', (2 * r, 2 * r), (0, 0, 0, 0))
    content_fn(im, r)
    mask = Image.new('L', im.size, 0); ImageDraw.Draw(mask).ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=255)
    stage.paste(im, (int(cx - r), int(cy - r)), mask)
    d = ImageDraw.Draw(stage)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=INK, width=16)
    d.ellipse([cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6], outline=(255, 255, 255), width=5)

def window_closeup(im, r, frost=0.0, clouds_t=None, hole=True):
    """an airplane window seen straight on, filling the magnifier."""
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.width, im.height], fill=(238, 238, 234))
    w, h = r * 0.95, r * 1.3
    cx, cy = r, r
    d.rounded_rectangle([cx - w / 2 - 22, cy - h / 2 - 22, cx + w / 2 + 22, cy + h / 2 + 22], radius=w / 2, fill=(250, 250, 248), outline=(150, 150, 150), width=6)
    sky = Image.new('RGBA', (int(w), int(h)))
    sd = ImageDraw.Draw(sky)
    for yy in range(int(h)):
        k = yy / h
        sd.line([(0, yy), (w, yy)], fill=(int(lerp(70, 170, k)), int(lerp(130, 215, k)), 255))
    if clouds_t is not None:
        for i, (ox, oy, s) in enumerate(((0.2, 0.75, 1.0), (0.8, 0.85, 1.3), (0.5, 0.95, 1.1))):
            x = ((ox * w + clouds_t * 60 * (1 + i * 0.3)) % (w + 160)) - 80
            y = oy * h
            for dx, dy, rr in ((0, 0, 30), (32, 8, 24), (-30, 8, 22)):
                sd.ellipse([x + dx * s - rr * s, y + dy * s - rr * s, x + dx * s + rr * s, y + dy * s + rr * s], fill=(255, 255, 255))
    m = Image.new('L', sky.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=w / 2 - 2, fill=255)
    im.paste(sky, (int(cx - w / 2), int(cy - h / 2)), m)
    if frost > 0:
        fr = frost_layer(int(w), int(h), frost)
        im.paste(fr, (int(cx - w / 2), int(cy - h / 2)), Image.composite(fr.getchannel('A'), Image.new('L', fr.size, 0), m))
    if hole:
        hx, hy = cx, cy + h * 0.38
        d.ellipse([hx - 9, hy - 9, hx + 9, hy + 9], fill=(40, 40, 45), outline=(255, 255, 255), width=2)
    return (cx, cy + h * 0.38)

@lru_cache(maxsize=64)
def _frost_base(w, h):
    rnd = random.Random(5)
    base = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)
    for i in range(int(w * h / 900)):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        r = rnd.uniform(6, 26)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(235, 242, 250, int(rnd.uniform(90, 200))))
    return base.filter(ImageFilter.GaussianBlur(5))

@lru_cache(maxsize=256)
def _frost(w, h, q):
    f = q / 50.0
    fog = Image.new('RGBA', (w, h), (225, 232, 240, int(255 * min(1, f * 1.4) * 0.85)))
    if f > 0.5:
        k = min(1, (f - 0.5) * 2)
        base = _frost_base(w, h)
        a = base.getchannel('A').point(lambda v: int(v * k))
        fog.alpha_composite(Image.merge('RGBA', (*base.split()[:3], a)))
        d = ImageDraw.Draw(fog)
        rnd = random.Random(11)
        for i in range(int(14 * k) + 1):
            x, y = rnd.uniform(0.1, 0.9) * w, rnd.uniform(0.1, 0.9) * h
            L = rnd.uniform(0.06, 0.14) * w
            for a_ in range(3):
                ang = a_ * math.pi / 3 + rnd.uniform(0, 0.4)
                d.line([(x - math.cos(ang) * L, y - math.sin(ang) * L), (x + math.cos(ang) * L, y + math.sin(ang) * L)], fill=(255, 255, 255, 230), width=max(2, int(w / 120)))
        if k >= 1:
            fog = Image.alpha_composite(fog, Image.new('RGBA', (w, h), (250, 252, 255, 120)))
    return fog

def frost_layer(w, h, f):
    return _frost(w, h, int(max(0, min(1, f)) * 50))

def tint_skin(im, col):
    a = np.array(im)
    m = (np.abs(a[..., 0].astype(int) - 250) < 12) & (np.abs(a[..., 1].astype(int) - 248) < 12) & (np.abs(a[..., 2].astype(int) - 244) < 12) & (a[..., 3] > 200)
    a[m, 0], a[m, 1], a[m, 2] = col
    return Image.fromarray(a)

def sc_drill(t, d, T):
    bg = img(R + 'hangar.png').copy()
    wx, wy, wp = proj(*HANGAR_CAM, WIN_CENTER)
    _, fy, fp = proj(*HANGAR_CAM, (WINPART[0] - 0.9, WINPART[1], 0.0))
    hh = int(fp * 1.75)
    fx = wx - 0.59 * hh
    fy = (wy + 0.2 * wp) + 0.57 * hh
    drilling = t < d * 0.6
    hero = chars.draw('pz_hero', 'squint' if drilling else 'happy', 'point', mouth_open=0, blink=blink(t), phase=t,
                      height=hh, prop='drill')
    jit = math.sin(t * 60) * 3 if drilling else 0
    put(bg, hero, fx + jit, fy)
    if drilling:
        shavings(bg, wx, wy + 0.2 * wp, t, n=14)
        if int(t * 5) % 2 == 0:
            bubble_text(bg, 'BZZZZT!', wx + 20, wy - 0.7 * wp, 64, color=(255, 255, 255), rot=8)
    else:
        u = t - d * 0.6
        k = ease(u / 0.35)
        rr = int(130 * k)
        if rr > 20:
            mx, my = wx + 40, wy - 300
            magnifier(bg, mx, my, rr, lambda im, r: window_closeup(im, r))
            if k >= 1:
                hx, hy = mx, my + rr * 1.3 * 0.38
                ImageDraw.Draw(bg).ellipse([hx - 26, hy - 26, hx + 26, hy + 26], outline=(255, 60, 40), width=7)
                bubble_text(bg, 'TINY HOLE!', mx, my - rr - 45, 56, color=YEL, rot=-4, scale=min(1, (u - 0.35) * 5))
    z = lerp(2.0, 1.75, ease(t / d))
    return zoom(bg, z, (wx + fx) / 2 + 10, wy - 60)

def sc_boss(t, d, T):
    bg = img(R + 'hangar.png').copy()
    hangar_people(bg, t, 'boss' if t > 0.3 else None,
                  {'boss': 'shock' if t < d * 0.3 else 'angry', 'hero': 'happy', 'rival': 'smug'},
                  {'boss': 'point', 'hero': 'stand'}, {'hero': 'drill'}, flips={'boss': True}, purple=ease(t / 0.8))
    if t < d * 0.35:
        bubble_text(bg, 'PURPLE!', 560, 900, 80, color=(200, 120, 255), rot=6, scale=min(1, t * 6))
    else:
        k = min(1, (t - d * 0.35) * 6)
        bubble_text(bg, 'FREE', 420, 880, 90, color=(255, 255, 255), rot=-5, scale=k)
        bubble_text(bg, 'AIR CON?!', 420, 990, 100, color=CYAN, rot=-5, scale=k)
    z = lerp(1.25, 1.4, ease(t / d))
    return zoom(bg, z, 380, 1250)

def sc_rival(t, d, T):
    bg = img(R + 'hangar.png').copy()
    laughing = t < d * 0.4
    hangar_people(bg, t, 'rival', {'boss': 'neutral', 'hero': 'worried', 'rival': 'laugh' if laughing else 'smug'},
                  {'rival': 'laugh' if laughing else 'point', 'boss': 'stand'}, flips={'rival': True})
    if laughing:
        bubble_text(bg, 'HA HA!', 860 + math.sin(t * 20) * 6, 1150, 90, rot=8)
    else:
        k = min(1, (t - d * 0.4) * 6)
        bubble_text(bg, 'SEALED', 760, 960, 90, color=(255, 255, 255), rot=4, scale=k)
        bubble_text(bg, 'TIGHT!', 760, 1070, 100, color=YEL, rot=4, scale=k)
    z = lerp(1.35, 1.2, ease(t / d))
    return zoom(bg, z, 760, 1300)

def sc_stakes(t, d, T):
    bg = img(R + 'hangar.png').copy()
    tf = word_t('stakes', 'IF') - 0.1
    hangar_people(bg, t, 'boss', {'boss': 'angry', 'hero': 'worried' if t > tf else 'neutral', 'rival': 'smug' if t < tf + 1.5 else 'worried'},
                  {'boss': 'arms_up' if t < tf else 'point', 'hero': 'stand', 'rival': 'hips'}, flips={'boss': t > tf})
    if 0.3 < t < tf:
        bubble_text(bg, 'TEST', 540, 860, 150, color=(255, 80, 60), rot=-6, scale=min(1, (t - 0.3) * 6))
        bubble_text(bg, 'FLIGHT!', 540, 1010, 150, color=(255, 80, 60), rot=-6, scale=min(1, (t - 0.3) * 6))
    if t >= tf:
        k = min(1, (t - tf) * 5)
        bubble_text(bg, 'WINDOW FAILS =', 540, 760, 75, color=(255, 255, 255), rot=-3, scale=k)
        if t > tf + 1.2:
            k2 = min(1, (t - tf - 1.2) * 5)
            bubble_text(bg, 'SCRUB EVERY SEAT', 540, 870, 72, color=YEL, rot=-3, scale=k2)
            toothbrush(bg, 540 + math.sin(t * 14) * 30, 1010, 420 * k2, ang=-8 + math.sin(t * 14) * 6)
    z = lerp(1.0, 1.08, ease(t / d))
    return zoom(bg, z, 540, 1250)

# =============== PLANES (side sprites, 30 px/m, axis at (570, 225)) ===============
@lru_cache(maxsize=600)
def _plane(name, gear, s100, tilt):
    im = img(SP + 'side_%s%s.png' % (name, '_gear' if gear else ''))
    s = s100 / 100
    im2 = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    if tilt:
        im2 = im2.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return im2

def put_plane(stage, name, x, y, ppm, tilt=0.0, gear=False):
    """x,y = screen position of fuselage axis centre; ppm = pixels per metre."""
    im = _plane(name, gear, int(round(ppm / 30 * 100)), round(tilt))
    stage.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

def win_screen(x, y, ppm, tilt, k_from_center):
    """screen position of a fuselage window k metres from centre (nose = +x)."""
    a = math.radians(tilt)
    lx, lz = k_from_center * ppm, 0.42 * ppm
    return x + lx * math.cos(a) - lz * math.sin(a), y - (lx * math.sin(a) + lz * math.cos(a))

RUNWAY_CAM = ((0, -70, 2.5), (0, 0, 9), 30)

def plane_track(t, d, y_runway, x0, speed, lift_t):
    x = x0 + speed * t + 0.3 * t * t
    alt = 0.0 if t < lift_t else 1.5 * (t - lift_t) ** 2 + 1.5 * (t - lift_t)
    tilt = 0.0 if t < lift_t else min(10, (t - lift_t) * 10)
    gx, gy, ppm = proj(*RUNWAY_CAM, (x, y_runway, 3.0 + alt))
    return gx, gy, ppm, tilt, t < lift_t + 0.8

def sc_takeoff(t, d, T):
    bg = img(R + 'runway.png').copy()
    tn = word_t('takeoff', 'NERVOUSLY') - 0.2
    tr = word_t('takeoff', "RIVAL'S") - 0.1
    # rival on the far runway, hero on the near one
    rx, ry, rp, rt, rg = plane_track(t, d, 28.0, 6, 1.5, 0.4)
    put_plane(bg, 'rival', rx, ry, rp, rt, gear=rg)
    hx, hy, hp, ht, hg = plane_track(t, d, 0.0, -15, 1.5, 2.2)
    put_plane(bg, 'hero', hx, hy, hp, ht, gear=hg)
    if t > tr:
        for k, off in enumerate((-6, -2, 2, 6)):
            sx, sy = win_screen(rx, ry, rp, rt, off)
            ph = (t * 3 + k * 0.37) % 1
            sparkle(bg, sx, sy, 10 + 22 * math.sin(math.pi * ph), (255, 255, 230))
        bubble_text(bg, 'SPARKLE', rx, ry - 6 * rp, 56, color=(255, 255, 220), rot=6, scale=min(1, (t - tr) * 5))
    if t > tn:
        k = ease((t - tn) / 0.3)
        mx, my = 290, 1010
        r = int(210 * k)
        if r > 20:
            def content(im, rr):
                dd = ImageDraw.Draw(im)
                dd.rectangle([0, 0, im.width, im.height], fill=(236, 236, 232))
                wim = Image.new('RGBA', (2 * rr, 2 * rr)); window_closeup(wim, int(rr * 0.75), clouds_t=t)
                im.alpha_composite(wim, (int(rr * 0.65), int(rr * 0.15)))
                hd = chars.head('pz_hero', 'worried', 0, blink(t), height=int(rr * 1.25))
                im.alpha_composite(hd, (int(rr * 0.05 + math.sin(t * 30) * 3), int(2 * rr - hd.height)))
                sx = rr * 0.55; sy = rr * 0.55
                ImageDraw.Draw(im).ellipse([sx - 10, sy - 16, sx + 10, sy + 16], fill=(120, 200, 255), outline=INK, width=3)
            magnifier(bg, mx, my, r, content)
    if t < 2.5:
        speed_lines(bg, t, (0, hy + 40, 1080, hy + 140), n=8, col=(255, 255, 255, 140))
    return zoom(bg, 1.1, 540, 900)

HIGH_CAM = ((0, -80, 6), (0, 0, 0), 30)

def flying(t, x0, y0, z0, vx=0.0, bob_seed=0.0, ppm_scale=1.0):
    x = x0 + vx * t
    z = z0 + math.sin(t * 1.3 + bob_seed) * 0.6
    gx, gy, ppm = proj(*HIGH_CAM, (x, y0, z))
    return gx, gy, ppm * ppm_scale

def sc_mock(t, d, T):
    bg = img(R + 'sky_high.png').copy()
    hx, hy, hp = flying(t, -10, 30, -6, 0.5, 0.0)
    rx, ry, rp = flying(t, 10, 60, 6, 1.0, 1.7)
    put_plane(bg, 'rival', rx, ry, rp, 2)
    put_plane(bg, 'hero', hx, hy, hp, 2)
    # radio waves from rival plane to hero plane
    d_ = ImageDraw.Draw(bg)
    for i in range(3):
        ph = (t * 1.5 + i / 3) % 1
        cx_, cy_ = lerp(rx, hx, ph), lerp(ry, hy, ph)
        rr = 12 + 8 * i
        d_.arc([cx_ - rr, cy_ - rr, cx_ + rr, cy_ + rr], 120, 240, fill=(255, 255, 255), width=3)
    fr = zoom(bg, 1.4, (hx + rx) / 2 + 40, (hy + ry) / 2 + 170)
    speed_lines(fr, t, (0, 300, 1080, 1300), n=14, col=(255, 255, 255, 110))
    k = ease(t / 0.3)
    r = int(190 * k)
    if r > 20:
        def content(im, rr):
            ImageDraw.Draw(im).rectangle([0, 0, im.width, im.height], fill=(255, 190, 120))
            hd = chars.head('rival', 'laugh' if int(t * 2) % 2 == 0 else 'smug', talking(t), False, height=int(rr * 1.7))
            im.alpha_composite(hd, (int(rr - hd.width / 2), int(2 * rr - hd.height + 10)))
            dd = ImageDraw.Draw(im)
            dd.rounded_rectangle([rr * 1.35, rr * 0.9, rr * 1.55, rr * 1.4], radius=8, fill=(40, 40, 45))
        magnifier(fr, 820, 300, r, content)
    if t > 0.6:
        bubble_text(fr, 'HOLE BOY!', 540, 1170, 120, color=YEL, rot=-6, scale=min(1, (t - 0.6) * 6))
    if t > 1.2:
        bubble_text(fr, 'LEAKY WINDOW!', 540, 1295, 66, color=(255, 255, 255), rot=4, scale=min(1, (t - 1.2) * 6))
    return fr

# =============== CABIN ===============
CABIN_CAM = ((2.3, -0.25, 1.45), (-0.1, 1.45, 1.0), 24)
WIN_Y, WIN_Z, WIN_W, WIN_H = 1.675, 1.08, 0.3, 0.42
WIN0 = 0.15

def win_quad(x=WIN0, inset=0.0):
    hw, hh = WIN_W / 2 - inset, WIN_H / 2 - inset
    pts = [(x - hw, WIN_Y, WIN_Z + hh), (x + hw, WIN_Y, WIN_Z + hh), (x + hw, WIN_Y, WIN_Z - hh), (x - hw, WIN_Y, WIN_Z - hh)]
    # camera sees the wall from the aisle: +x (toward camera) appears on the right
    return [proj(*CABIN_CAM, p)[:2] for p in pts]

def win_overlay(stage, frost=0.0, clouds_t=None, hole=False):
    w, h = 300, 420
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if clouds_t is not None:
        for i, (ox, oy, s) in enumerate(((0.2, 0.7, 1.0), (0.75, 0.82, 1.3))):
            x = ((ox * w + clouds_t * 50 * (1 + i * 0.4)) % (w + 160)) - 80
            y = oy * h
            for dx, dy, rr in ((0, 0, 30), (32, 8, 24), (-30, 8, 22)):
                d.ellipse([x + dx * s - rr * s, y + dy * s - rr * s, x + dx * s + rr * s, y + dy * s + rr * s], fill=(255, 255, 255, 230))
    if frost > 0:
        im.alpha_composite(frost_layer(w, h, frost))
    if hole:
        d.ellipse([w / 2 - 7, h * 0.88 - 7, w / 2 + 7, h * 0.88 + 7], fill=(40, 40, 45, 255))
    m = Image.new('L', (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=110, fill=255)
    im.putalpha(Image.composite(im.getchannel('A'), Image.new('L', (w, h), 0), m))
    warp_onto(stage, im, win_quad())

def seat_bust(stage, kind, expr, talk=0, bl=False, x=-0.1, y=1.2):
    px, py, ppm = proj(*CABIN_CAM, (x, y, 0.5))
    hd = chars.head(kind, expr, talk, bl, height=int(ppm * 0.8))
    stage.alpha_composite(hd, (int(px - hd.width / 2), int(py - hd.height)))
    return px, py, ppm, hd

def sc_question(t, d, T):
    bg = img(R + 'cabin.png').copy()
    win_overlay(bg, clouds_t=t, hole=True)
    q = win_quad()
    cx = sum(p[0] for p in q) / 4; cy = sum(p[1] for p in q) / 4
    k = ease(t / 0.35)
    r = int(230 * k)
    if r > 20:
        magnifier(bg, cx - 20, cy - 80, r, lambda im, rr: window_closeup(im, rr, clouds_t=t))
        if k >= 1:
            hx, hy = cx - 20, cy - 80 + r * 1.3 * 0.38
            ImageDraw.Draw(bg).ellipse([hx - 34, hy - 34, hx + 34, hy + 34], outline=(255, 60, 40), width=8)
    bubble_text(bg, '?', cx - 20 + math.sin(t * 5) * 10, cy - 420, 300, color=YEL, rot=math.sin(t * 3) * 8, scale=0.3 + 0.7 * k)
    return zoom(bg, lerp(1.15, 1.25, ease(t / d)), cx - 20, cy - 60)

# =============== HIGH ===============
def thermo(stage, x, y, k, t):
    d = ImageDraw.Draw(stage)
    hgt = 380
    d.rounded_rectangle([x - 34, y - hgt, x + 34, y + 20], radius=34, fill=(255, 255, 255), outline=INK, width=10)
    d.ellipse([x - 62, y - 10, x + 62, y + 110], fill=(60, 170, 255), outline=INK, width=10)
    lvl = lerp(0.75, 0.08, k)
    d.rounded_rectangle([x - 16, y - hgt * lvl - 10, x + 16, y + 30], radius=14, fill=(60, 170, 255))
    for i in range(6):
        yy = y - 40 - i * 55
        d.line([(x + 34, yy), (x + 58, yy)], fill=INK, width=6)

def sc_high(t, d, T):
    bg = img(R + 'sky_high.png').copy()
    tf = word_t('high', 'FIFTY') - 0.15
    hx, hy, hp = flying(t, -10, 30, lerp(-12, -6, ease(t / d)), 0.5, 0.0)
    rx, ry, rp = flying(t, 10, 60, lerp(0, 6, ease(t / d)), 1.0, 1.7)
    put_plane(bg, 'rival', rx, ry, rp, 8 * (1 - ease(t / d)))
    put_plane(bg, 'hero', hx, hy, hp, 8 * (1 - ease(t / d)))
    fr = zoom(bg, 1.4, (hx + rx) / 2 + 40, (hy + ry) / 2 + 170)
    k = min(1, t * 4)
    alt = int(lerp(18000, 35000, ease(min(1, t / (tf - 0.1))))) // 500 * 500
    bubble_text(fr, '{:,} FT'.format(alt), 540, 280, 115, color=(255, 255, 255), rot=-3, scale=k)
    if t > tf:
        k2 = ease((t - tf) / 0.6)
        thermo(fr, 900, 1200, k2, t)
        bubble_text(fr, '-50°C', 600, 1200, 130, color=CYAN, rot=6, scale=min(1, (t - tf) * 5))
        rnd = random.Random(3)
        dd = ImageDraw.Draw(fr)
        for i in range(40):
            x = rnd.uniform(0, W); y0 = rnd.uniform(0, H)
            y = (y0 + t * 200) % H; x = x + math.sin(t * 2 + i) * 20
            r = rnd.uniform(3, 8)
            dd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 220))
    return fr

# =============== DIAGRAM (window cross-section) ===============
PW, PH = 980, 1000
PX0, PY0 = (W - PW) // 2, 250
OUT_X = 0.30 * PW       # outer pane centre (local px)
MID_X = 0.52 * PW
INN_X = 0.74 * PW
TOP, BOT = 260, PH - 170
HOLE_Y = TOP + 0.78 * (BOT - TOP)

def diagram(stage, t, mode, k_in=1.0, hl_hole=0.0, flow=False, push=0.0, spare=0.0, tire=0.0, damp=0.0, layers=3):
    p = Image.new('RGBA', (PW, PH), (0, 0, 0, 0))
    d = ImageDraw.Draw(p)
    d.rounded_rectangle([0, 0, PW - 1, PH - 1], radius=40, fill=(250, 246, 235, 245), outline=INK, width=8)
    # outside (left) and cabin (right) tints
    d.rounded_rectangle([18, 18, OUT_X - 40, PH - 18], radius=28, fill=(70, 120, 200, 255))
    d.rounded_rectangle([INN_X + 30, 18, PW - 18, PH - 18], radius=28, fill=(255, 225, 170, 255))
    f1 = ImageFont.truetype(FONTP, 44); f2 = ImageFont.truetype(FONTP, 36)
    def ctext(x, y, s, f, col):
        tw = d.textlength(s, font=f)
        d.text((x - tw / 2, y), s, font=f, fill=col, stroke_width=4, stroke_fill=INK)
    ctext((18 + OUT_X - 40) / 2, 40, 'OUTSIDE', f2, (255, 255, 255))
    ctext((18 + OUT_X - 40) / 2, 85, '-50°C', f1, CYAN)
    ctext((INN_X + 30 + PW - 18) / 2, 40, 'CABIN', f2, (255, 255, 255))
    # frame top/bottom
    d.rectangle([OUT_X - 60, TOP - 40, MID_X + 40, TOP], fill=(170, 172, 180), outline=INK, width=5)
    d.rectangle([OUT_X - 60, BOT, MID_X + 40, BOT + 40], fill=(170, 172, 180), outline=INK, width=5)
    panes = [('OUTER', OUT_X, 46, (150, 210, 245)), ('MIDDLE', MID_X, 26, (170, 220, 248)), ('INNER', INN_X, 14, (200, 232, 250))]
    for i, (lab, x, th, col) in enumerate(panes):
        if i >= layers: break
        kk = ease(min(1, max(0, (k_in * 3 - i))))
        if kk <= 0: continue
        if lab == 'OUTER' and push > 0:
            col = tuple(int(lerp(c, y, min(1, push))) for c, y in zip(col, (255, 214, 0)))
        if lab == 'MIDDLE' and spare > 0:
            col = tuple(int(lerp(c, y, min(1, spare))) for c, y in zip(col, (120, 230, 120)))
        top = TOP if lab != 'INNER' else TOP + 60
        bot = BOT if lab != 'INNER' else BOT - 60
        yy0 = lerp((top + bot) / 2, top, kk); yy1 = lerp((top + bot) / 2, bot, kk)
        if lab == 'MIDDLE':
            hr = 14
            d.rectangle([x - th / 2, yy0, x + th / 2, min(yy1, HOLE_Y - hr)], fill=col, outline=INK, width=5)
            if yy1 > HOLE_Y + hr:
                d.rectangle([x - th / 2, HOLE_Y + hr, x + th / 2, yy1], fill=col, outline=INK, width=5)
        else:
            d.rectangle([x - th / 2, yy0, x + th / 2, yy1], fill=col, outline=INK, width=5)
        if kk > 0.9:
            fl = ImageFont.truetype(FONTP, 40)
            tw = d.textlength(lab, font=fl)
            lx = min(max(x - tw / 2, 30), PW - 30 - tw)
            d.text((lx, TOP - 110 if i != 1 else TOP - 160), lab, font=fl, fill=(255, 255, 255), stroke_width=5, stroke_fill=INK)
    if hl_hole > 0:
        rr = 40
        d.ellipse([MID_X - rr, HOLE_Y - rr, MID_X + rr, HOLE_Y + rr], outline=(255, 60, 40), width=int(9 * min(1, hl_hole)) + 1)
        if hl_hole >= 1:
            ctext(MID_X + 175, HOLE_Y - 100, 'TINY HOLE', ImageFont.truetype(FONTP, 56), (255, 90, 60))
    if flow:
        # cabin air flowing round the inner pane, through the hole into the gap
        rnd = random.Random(2)
        for i in range(26):
            ph = (t * 0.45 + rnd.uniform(0, 1)) % 1
            if ph < 0.5:
                x = lerp(PW - 60, MID_X + 20, ph / 0.5); y = lerp(rnd.uniform(TOP, BOT), HOLE_Y, ease(ph / 0.5))
            else:
                q = (ph - 0.5) / 0.5
                x = lerp(MID_X - 20, OUT_X + 40, q); y = lerp(HOLE_Y, TOP + 40 + rnd.uniform(0, 1) * (BOT - TOP - 80), ease(q))
            d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=(255, 150, 60, 255), outline=INK, width=3)
    if push > 0.05:
        # pushing arrows on the outer pane
        for j in range(4):
            y = TOP + 90 + j * (BOT - TOP - 180) / 3
            L = 70 + 14 * math.sin(t * 8 + j)
            a0 = (MID_X - 40, y); a1 = (OUT_X + 30 + (10 if j % 2 else 0), y)
            pa = (a0[0] - (a0[0] - a1[0]) * min(1, push), y)
            d.line([a0, pa], fill=INK, width=20)
            d.line([a0, pa], fill=(255, 214, 0), width=11)
            d.polygon([(pa[0] - 22, y), (pa[0] + 6, y - 20), (pa[0] + 6, y + 20)], fill=(255, 214, 0), outline=INK, width=4)
    if spare > 0:
        ctext(MID_X + 10, BOT + 50, 'SPARE', ImageFont.truetype(FONTP, 64), (90, 220, 90))
    if damp > 0:
        rnd = random.Random(7)
        for i in range(14):
            ph = (t * 0.6 + rnd.uniform(0, 1)) % 1
            sy = rnd.uniform(TOP + 40, BOT - 60)
            if ph < 0.45:
                q = ph / 0.45
                x = lerp(rnd.uniform(OUT_X + 40, MID_X - 30), MID_X - 15, q); y = lerp(sy, HOLE_Y, ease(q))
            else:
                q = (ph - 0.45) / 0.55
                x = lerp(MID_X + 15, PW - 80, q); y = HOLE_Y + math.sin(q * 6 + i) * 30
            d.polygon([(x, y - 18), (x - 11, y + 2), (x + 11, y + 2)], fill=(60, 150, 255), outline=INK)
            d.ellipse([x - 11, y - 8, x + 11, y + 13], fill=(60, 150, 255), outline=INK, width=3)
        ctext(MID_X + 200, HOLE_Y + 70, 'DAMP AIR', f1, (60, 150, 255))
    if k_in < 1:
        sc = max(0.05, ease(k_in * 3))
        p = p.resize((max(1, int(PW * min(1, sc))), max(1, int(PH * min(1, sc)))))
    stage.alpha_composite(p, (int(W / 2 - p.width / 2), int(PY0 + PH / 2 - p.height / 2)))
    if tire > 0:
        cx, cy, r = PX0 + MID_X + 230, PY0 + BOT + 60, int(100 * tire)
        dd = ImageDraw.Draw(stage)
        dd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(35, 35, 38), outline=INK, width=8)
        dd.ellipse([cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55], fill=(190, 190, 195), outline=INK, width=6)
        for a in range(0, 360, 72):
            aa = math.radians(a + t * 90)
            dd.ellipse([cx + math.cos(aa) * r * 0.32 - 7, cy + math.sin(aa) * r * 0.32 - 7, cx + math.cos(aa) * r * 0.32 + 7, cy + math.sin(aa) * r * 0.32 + 7], fill=INK)
        for a in range(0, 360, 20):
            aa = math.radians(a)
            dd.line([(cx + math.cos(aa) * r * 0.82, cy + math.sin(aa) * r * 0.82), (cx + math.cos(aa) * r * 0.98, cy + math.sin(aa) * r * 0.98)], fill=(80, 80, 85), width=5)

@lru_cache(maxsize=2)
def cabin_blur():
    return img(R + 'cabin.png').filter(ImageFilter.GaussianBlur(14))

def sc_panes(t, d, T):
    bg = cabin_blur().copy()
    th = word_t('panes', 'TINY') - 0.1
    diagram(bg, t, 'panes', k_in=min(1, t / 1.6), hl_hole=0 if t < th else min(1, (t - th) * 4))
    if t < 1.8:
        bubble_text(bg, '3 LAYERS', 540, 160, 95, color=YEL, rot=-3, scale=min(1, t * 5))
    return bg

def sc_push(t, d, T):
    bg = cabin_blur().copy()
    tt = word_t('push', 'ONLY') - 0.1
    ts = word_t('push', 'MIDDLE', 0) - 0.1
    tl = word_t('push', 'LIKE') - 0.1
    push = min(1, max(0, (t - tt) * 2)) if t > tt else 0
    diagram(bg, t, 'push', hl_hole=1 if t < tt else 0, flow=True, push=push,
            spare=0 if t < ts else min(1, (t - ts) * 4), tire=0 if t < tl else ease((t - tl) / 0.35))
    if t < tt:
        bubble_text(bg, 'CABIN AIR IN', 540, 160, 90, color=(255, 170, 80), rot=-3, scale=min(1, t * 5))
    else:
        bubble_text(bg, 'OUTER TAKES THE PUSH', 540, 160, 66, color=YEL, rot=-3, scale=min(1, (t - tt) * 5))
    return bg

def sc_clear(t, d, T):
    tc = word_t('clear', 'SO') - 0.1
    if t < tc:
        bg = cabin_blur().copy()
        diagram(bg, t, 'clear', damp=1)
        return bg
    bg = img(R + 'cabin.png').copy()
    u = t - tc
    win_overlay(bg, clouds_t=t)
    q = win_quad()
    seat_bust(bg, 'pz_hero', 'happy', 0, blink(t))
    cx = sum(p[0] for p in q) / 4; cy = sum(p[1] for p in q) / 4
    for k, (ox, oy) in enumerate(((-60, -120), (50, -40), (-30, 80))):
        ph = (u * 2 + k * 0.33) % 1
        sparkle(bg, cx + ox, cy + oy, 12 + 26 * math.sin(math.pi * ph))
    bubble_text(bg, 'CRYSTAL CLEAR', cx - 60, cy - 330, 72, color=CYAN, rot=-4, scale=min(1, u * 5))
    return zoom(bg, 1.25, cx - 60, cy + 60)

def sc_fog(t, d, T):
    bg = img(R + 'cabin.png').copy()
    tz = word_t('fog', 'IT') - 0.1
    tf = word_t('fog', 'FREEZES') - 0.1
    if t < tz:
        f = 0.15 * t / tz
    elif t < tf:
        f = lerp(0.15, 0.5, (t - tz) / (tf - tz))
    else:
        f = lerp(0.5, 1.0, ease((t - tf) / 0.8))
    win_overlay(bg, frost=f, clouds_t=t)
    q = win_quad()
    cx = sum(p[0] for p in q) / 4; cy = sum(p[1] for p in q) / 4
    if t < tz:
        bubble_text(bg, "RIVAL'S", cx - 40, cy - 420, 60, color=(255, 255, 255), rot=4, scale=min(1, t * 5))
        bubble_text(bg, 'SEALED', cx - 40, cy - 330, 80, color=(255, 140, 40), rot=4, scale=min(1, t * 5))
    elif t < tf:
        bubble_text(bg, 'FOG...', cx - 40, cy - 330, 90, color=(230, 235, 240), rot=-4, scale=min(1, (t - tz) * 5))
    else:
        bubble_text(bg, 'FROZEN!', cx - 40, cy - 330, 110, color=CYAN, rot=-6, scale=min(1, (t - tf) * 5))
    fr = zoom(bg, lerp(2.2, 1.6, ease(t / d)), cx - 30, cy - 40)
    if t > tf and t < tf + 0.35:
        fr = shake(fr, 8, T)
    return fr

def sc_toothbrush(t, d, T):
    bg = img(R + 'cabin.png').copy()
    win_overlay(bg, frost=1.0)
    end = SEG['toothbrush']['dur']
    scrub = t > end + 0.15
    # rival standing in the aisle (close to camera, left of frame)
    rv = chars.draw('rival', 'shock' if not scrub else 'worried', 'paint' if scrub else 'stand', mouth_open=0, blink=False, phase=t,
                    height=620, prop='toothbrush' if scrub else None, flip=False)
    put(bg, rv, 175 + (math.sin(t * 25) * 6 if scrub else 0), 1700)
    px, py, ppm, hd = seat_bust(bg, 'boss', 'angry' if t > 0.4 else 'squint', 0, blink(t))
    if not scrub:
        k = ease(max(0, t - 0.5) / max(0.5, end - 0.9))
        sx, sy = px - hd.width * 0.3, py - hd.height * 0.16
        hx = lerp(sx - 20, px - hd.width * 0.72, k); hy = lerp(sy - 30, py - hd.height * 0.62, k)
        dd = ImageDraw.Draw(bg)
        dd.line([(sx, sy), (hx, hy)], fill=INK, width=22)
        toothbrush(bg, hx + 6, hy - 95, 200, ang=95)
        dd.ellipse([hx - 24, hy - 24, hx + 24, hy + 24], fill=(250, 248, 244), outline=INK, width=7)
        if t > end - 0.6:
            bubble_text(bg, 'SCRUB.', px + 20, py - hd.height - 60, 80, color=YEL, rot=-6, scale=min(1, (t - end + 0.6) * 5))
    else:
        bubble_text(bg, 'SCRUB SCRUB', 450, 760, 90, color=YEL, rot=-6 + math.sin(t * 20) * 3, scale=min(1, (t - end - 0.15) * 6))
        for k in range(3):
            ph = (t * 2.5 + k / 3) % 1
            x = 470 + k * 40; y = 1260 - ph * 160
            r = 10 + 14 * ph
            ImageDraw.Draw(bg).ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255), width=4)
    return zoom(bg, lerp(1.0, 1.08, ease(t / d)), 500, 1150)

SCENES = [('drill', sc_drill), ('boss', sc_boss), ('rival', sc_rival), ('stakes', sc_stakes), ('takeoff', sc_takeoff),
          ('mock', sc_mock), ('question', sc_question), ('high', sc_high), ('panes', sc_panes), ('push', sc_push),
          ('clear', sc_clear), ('fog', sc_fog), ('toothbrush', sc_toothbrush)]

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
