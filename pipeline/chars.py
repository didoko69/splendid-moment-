"""Flat 2D cartoon characters: pill heads, stick limbs, thick outlines."""
import math
from functools import lru_cache
from PIL import Image, ImageDraw

SS = 2  # supersample
INK = (20, 20, 22, 255)
SKIN = (250, 248, 244, 255)

KINDS = {
    'hero':  dict(shirt=(40, 110, 210), pants=(40, 45, 60), hat='cap', hatc=(245, 245, 245), cross=True),
    'rival': dict(shirt=(240, 120, 20), pants=(60, 50, 45), hat='cap', hatc=(240, 120, 20), cross=False, stubble=True),
    'boss':  dict(shirt=(90, 95, 110), pants=(70, 72, 85), hat=None, tie=(200, 30, 30), mustache=True, glasses=True),
    'driver': dict(shirt=(90, 160, 90), pants=(50, 50, 60), hat=None, hair=(70, 45, 25)),
    'pz_hero': dict(shirt=(40, 110, 210), pants=(40, 45, 60), hat='cap', hatc=(220, 40, 30), cross=False),
    'signer': dict(shirt=(250, 195, 30), pants=(40, 60, 110), hat='cap', hatc=(245, 245, 245), cross=False),
    'roadie': dict(shirt=(170, 225, 40), pants=(40, 60, 110), hat='cap', hatc=(250, 210, 30), cross=False),
    'welder': dict(shirt=(40, 80, 160), pants=(45, 45, 55), hat='cap', hatc=(90, 95, 105), cross=False),
    'typist': dict(shirt=(60, 175, 160), pants=(40, 45, 60), hat=None, hair=(90, 55, 25)),
    'clerk': dict(shirt=(235, 235, 240), pants=(50, 50, 60), hat=None, hair=(25, 25, 30), tie=(220, 50, 40), stubble=True),
    'captain': dict(shirt=(25, 45, 110), pants=(30, 35, 50), hat='cap', hatc=(250, 250, 250), cross=False),
    'tailor': dict(shirt=(245, 240, 225), pants=(40, 80, 160), hat=None, hair=(150, 90, 40), tape=True),
    'tailor2': dict(shirt=(130, 60, 150), pants=(40, 80, 160), hat=None, hair=(25, 25, 30), mustache=True),
    'sooty': dict(shirt=(50, 42, 48), pants=(38, 42, 52), hat=None, hair=(20, 18, 18), mustache=True, soot=True),
    'mineboss': dict(shirt=(110, 75, 45), pants=(70, 60, 50), hat='bowler', hatc=(70, 45, 28), beard=True),
    'trucker': dict(shirt=(200, 50, 50), pants=(40, 60, 110), hat='cap', hatc=(40, 60, 140), beard=True),
}

def _line(d, p1, p2, w):
    d.line([p1, p2], fill=INK, width=w)
    r = w / 2
    for p in (p1, p2):
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=INK)

def _limb(d, a, b, w, hand=None, hr=0):
    _line(d, a, b, w)
    if hand:
        d.ellipse([b[0] - hr, b[1] - hr, b[0] + hr, b[1] + hr], fill=hand, outline=INK, width=max(2, w // 2))

def _face(d, cx, cy, hw, hh, expr, mouth_open, blink, k):
    lw = int(hw * 0.07)
    ex = hw * 0.32
    ey = cy - hh * 0.02
    er = hw * 0.11
    # eyebrows
    brow = {'happy': (0, -0.05), 'smug': (0.12, 0.0), 'laugh': (0, -0.08), 'shock': (0, -0.22), 'squint': (0.15, 0.06),
            'angry': (0.28, 0.08), 'neutral': (0, 0), 'worried': (-0.25, -0.05), 'confused': (0.2, -0.1)}.get(expr, (0, 0))
    for s in (-1, 1):
        bx = cx + s * ex
        by = ey - hh * 0.2 + brow[1] * hh
        tilt = brow[0] * hw * s * (-1)
        if expr == 'confused' and s == 1:
            tilt = -tilt; by -= hh * 0.06
        d.line([(bx - hw * 0.14, by - tilt * 0.5), (bx + hw * 0.14, by + tilt * 0.5)], fill=INK, width=lw)
    # eyes
    for s in (-1, 1):
        x = cx + s * ex
        if blink or expr in ('laugh',):
            # closed happy arcs
            d.arc([x - er * 1.3, ey - er, x + er * 1.3, ey + er * 1.4], 200, 340, fill=INK, width=lw)
        elif expr == 'squint':
            d.line([(x - er * 1.4, ey), (x + er * 1.4, ey)], fill=INK, width=lw + 2)
        elif expr == 'smug':
            d.ellipse([x - er, ey - er * 0.6, x + er, ey + er], fill=INK)
            d.rectangle([x - er * 1.3, ey - er * 1.3, x + er * 1.3, ey - er * 0.1], fill=SKIN)
            d.line([(x - er * 1.3, ey - er * 0.1), (x + er * 1.3, ey - er * 0.1)], fill=INK, width=lw)
        elif expr == 'shock':
            d.ellipse([x - er * 1.5, ey - er * 1.7, x + er * 1.5, ey + er * 1.7], fill=(255, 255, 255), outline=INK, width=lw)
            d.ellipse([x - er * 0.6, ey - er * 0.6, x + er * 0.6, ey + er * 0.6], fill=INK)
        else:
            d.ellipse([x - er, ey - er * 1.3, x + er, ey + er * 1.3], fill=INK)
            d.ellipse([x - er * 0.4 + er * 0.3, ey - er * 0.9, x + er * 0.1 + er * 0.3, ey - er * 0.35], fill=(255, 255, 255))
    if k.get('glasses'):
        for s in (-1, 1):
            x = cx + s * ex
            d.ellipse([x - er * 2.1, ey - er * 2, x + er * 2.1, ey + er * 2], outline=INK, width=lw)
        d.line([(cx - ex + er * 2.1, ey), (cx + ex - er * 2.1, ey)], fill=INK, width=lw)
    # mouth
    my = cy + hh * 0.3
    mw = hw * 0.3
    if k.get('mustache'):
        d.chord([cx - mw * 1.3, my - hh * 0.16, cx + mw * 1.3, my + hh * 0.05], 180, 360, fill=(60, 40, 30), outline=INK, width=2)
        my += hh * 0.06
    if expr in ('laugh',) or mouth_open > 0.5 and expr in ('happy', 'smug', 'angry', 'shock', 'neutral', 'worried', 'squint', 'confused'):
        o = 0.18 if expr != 'shock' else 0.24
        if expr in ('laugh', 'happy', 'smug'):
            d.chord([cx - mw, my - hh * 0.1, cx + mw, my + hh * o], 0, 180, fill=(120, 20, 30), outline=INK, width=lw)
            d.chord([cx - mw * 0.5, my + hh * (o - 0.08), cx + mw * 0.5, my + hh * o], 180, 360, fill=(235, 90, 100))
        else:
            d.ellipse([cx - mw * 0.55, my - hh * 0.06, cx + mw * 0.55, my + hh * o], fill=(120, 20, 30), outline=INK, width=lw)
    else:
        if expr in ('happy', 'laugh'):
            d.arc([cx - mw, my - hh * 0.12, cx + mw, my + hh * 0.1], 10, 170, fill=INK, width=lw)
        elif expr == 'smug':
            d.arc([cx - mw, my - hh * 0.15, cx + mw * 1.2, my + hh * 0.05], 20, 120, fill=INK, width=lw)
        elif expr in ('angry', 'worried'):
            d.arc([cx - mw * 0.8, my, cx + mw * 0.8, my + hh * 0.18], 200, 340, fill=INK, width=lw)
        elif expr == 'shock':
            d.ellipse([cx - mw * 0.3, my - hh * 0.04, cx + mw * 0.3, my + hh * 0.12], fill=(120, 20, 30), outline=INK, width=lw)
        elif expr == 'confused':
            d.line([(cx - mw * 0.7, my + hh * 0.05), (cx + mw * 0.7, my - hh * 0.03)], fill=INK, width=lw)
        else:
            d.line([(cx - mw * 0.6, my), (cx + mw * 0.6, my)], fill=INK, width=lw)
    if k.get('stubble'):
        for i in range(7):
            x = cx - mw * 1.2 + i * mw * 0.4
            d.point((x, my + hh * 0.22), fill=INK)
    if k.get('beard'):
        d.chord([cx - hw * 0.75, cy - hh * 0.05, cx + hw * 0.75, cy + hh * 0.98], 0, 180, fill=(80, 50, 30), outline=INK, width=lw)

def _head(d, cx, cy, hw, hh, kind, expr, mouth_open, blink):
    k = KINDS[kind]
    lw = int(hw * 0.09)
    d.rounded_rectangle([cx - hw, cy - hh, cx + hw, cy + hh], radius=hw * 0.95, fill=SKIN, outline=INK, width=lw)
    if k.get('hair'):
        d.chord([cx - hw, cy - hh, cx + hw, cy - hh * 0.1], 180, 360, fill=(*k['hair'], 255), outline=INK, width=lw)
    _face(d, cx, cy + hh * 0.08, hw, hh, expr, mouth_open, blink, k)
    if k.get('beard'):
        _face_mouth_only = None
    if k.get('hat') == 'cap':
        c = (*k['hatc'], 255)
        d.chord([cx - hw * 1.02, cy - hh * 1.08, cx + hw * 1.02, cy - hh * 0.25], 180, 360, fill=c, outline=INK, width=lw)
        d.rounded_rectangle([cx - hw * 1.02, cy - hh * 0.7, cx + hw * 1.45, cy - hh * 0.52], radius=hw * 0.08, fill=c, outline=INK, width=lw)
        if k.get('cross'):
            s = hw * 0.16
            d.rectangle([cx - s * 0.35, cy - hh * 0.98, cx + s * 0.35, cy - hh * 0.98 + s * 2.1], fill=(220, 30, 30))
            d.rectangle([cx - s, cy - hh * 0.98 + s * 0.7, cx + s, cy - hh * 0.98 + s * 1.4], fill=(220, 30, 30))

    if k.get('soot'):   # blown-up look: smudges on a pale face + frazzled hair
        for x, y, r in ((-0.55, 0.25, 0.2), (0.6, 0.45, 0.17), (0.5, -0.12, 0.12), (-0.2, 0.72, 0.13), (-0.62, -0.1, 0.1)):
            d.ellipse([cx + x * hw - r * hw * 1.2, cy + y * hh - r * hw * 0.8, cx + x * hw + r * hw * 1.2, cy + y * hh + r * hw * 0.8], fill=(120, 114, 110, 255))
        pts = []
        for i in range(15):
            a = math.pi + math.pi * i / 14
            r = 1.42 if i % 2 else 1.0
            pts.append((cx + math.cos(a) * hw * 1.05 * r, cy - hh * 0.5 + math.sin(a) * hh * 0.55 * r))
        d.polygon(pts, fill=(25, 22, 22, 255), outline=INK)
    if k.get('hat') == 'bowler':
        c = (*k['hatc'], 255)
        d.chord([cx - hw * 0.85, cy - hh * 1.12, cx + hw * 0.85, cy - hh * 0.2], 180, 360, fill=c, outline=INK, width=lw)
        d.rounded_rectangle([cx - hw * 1.4, cy - hh * 0.74, cx + hw * 1.4, cy - hh * 0.58], radius=hw * 0.08, fill=c, outline=INK, width=lw)

def draw(kind='hero', expr='happy', pose='stand', mouth_open=0.0, blink=False, phase=0.0, height=700, flip=False, prop=None):
    """Return RGBA image; anchor = bottom center (feet)."""
    return _draw(kind, expr, pose, round(mouth_open), blink, round(phase, 2), height, flip, prop)

@lru_cache(maxsize=4000)
def _draw(kind, expr, pose, mouth_open, blink, phase, height, flip, prop):
    H = height * SS
    W = int(H * 0.9)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = KINDS[kind]
    cx = W / 2
    lw = int(H * 0.028)
    hh = H * 0.2
    hw = hh * 0.78
    head_cy = hh + H * 0.03
    neck = head_cy + hh
    hip = H * 0.72
    foot = H - lw
    bob = 0
    if pose == 'laugh':
        bob = math.sin(phase * 30) * H * 0.008
    sh_y = neck + H * 0.035 + bob
    # legs
    for s in (-1, 1):
        a = (cx + s * H * 0.06, hip)
        b = (cx + s * H * 0.09, foot - H * 0.02)
        if pose == 'run':
            q = phase * 13 + (0 if s > 0 else math.pi)
            b = (cx + math.sin(q) * H * 0.16, foot - H * 0.02 - max(0, math.cos(q)) * H * 0.09)
        _line(d, a, b, lw)
        d.ellipse([b[0] - H * 0.055 + s * H * 0.02, b[1] - H * 0.02, b[0] + H * 0.055 + s * H * 0.02, b[1] + H * 0.025], fill=INK)
    # torso
    sc = (*k['shirt'], 255)
    tw = H * 0.17
    d.rounded_rectangle([cx - tw, sh_y, cx + tw, hip + H * 0.03], radius=H * 0.06, fill=sc, outline=INK, width=lw)
    pc = (*k['pants'], 255)
    d.rounded_rectangle([cx - tw * 0.95, hip - H * 0.04, cx + tw * 0.95, hip + H * 0.05], radius=H * 0.02, fill=pc, outline=INK, width=lw)
    if k.get('tie'):
        d.polygon([(cx - H * 0.02, sh_y + 2), (cx + H * 0.02, sh_y + 2), (cx + H * 0.03, sh_y + H * 0.2), (cx, sh_y + H * 0.24), (cx - H * 0.03, sh_y + H * 0.2)], fill=(*k['tie'], 255), outline=INK)
    if k.get('tape'):
        for s in (-1, 1):
            d.line([(cx + s * H * 0.07, sh_y + 4), (cx + s * H * 0.08, sh_y + H * 0.22)], fill=INK, width=int(H * 0.036))
            d.line([(cx + s * H * 0.07, sh_y + 4), (cx + s * H * 0.08, sh_y + H * 0.215)], fill=(255, 205, 40), width=int(H * 0.024))
    if k.get('cross'):
        s = H * 0.025
        x0, y0 = cx + tw * 0.45, sh_y + H * 0.07
        d.rectangle([x0 - s * 0.4, y0 - s, x0 + s * 0.4, y0 + s], fill=(220, 30, 30))
        d.rectangle([x0 - s, y0 - s * 0.4, x0 + s, y0 + s * 0.4], fill=(220, 30, 30))
    # arms
    shL = (cx - tw * 0.85, sh_y + H * 0.04)
    shR = (cx + tw * 0.85, sh_y + H * 0.04)
    L = H * 0.27
    hr = H * 0.032
    def arm(sh, ang_deg):
        a = math.radians(ang_deg)
        return (sh[0] + math.sin(a) * L, sh[1] + math.cos(a) * L)
    if pose == 'stand':
        aL, aR = -15, 15
    elif pose == 'paint':
        aL, aR = -20, 150 + 25 * math.sin(phase * 14)
    elif pose == 'point':
        aL, aR = -15, 100
    elif pose == 'laugh':
        aL, aR = -40 + 6 * math.sin(phase * 30), 40 - 6 * math.sin(phase * 30)
    elif pose == 'arms_up':
        aL, aR = -150, 150
    elif pose == 'shrug':
        aL, aR = -110, 110
    elif pose == 'wave':
        aL, aR = -15, 160 + 20 * math.sin(phase * 12)
    elif pose == 'hips':
        aL, aR = -60, 60
    elif pose == 'type':
        aL, aR = -38 + 9 * math.sin(phase * 31), 38 + 9 * math.sin(phase * 29 + 1.3)
    elif pose == 'run':
        aL, aR = 50 * math.sin(phase * 13), -50 * math.sin(phase * 13)
    elif pose == 'dig':
        aL, aR = 20 + 15 * math.sin(phase * 8), 45 + 25 * math.sin(phase * 8)
    else:
        aL, aR = -15, 15
    for sh, ang in ((shL, aL), (shR, aR)):
        if pose in ('laugh', 'hips'):
            sgn = -1 if sh[0] < cx else 1
            if pose == 'laugh':
                elbow = (sh[0] + sgn * H * 0.11, sh[1] + H * 0.13)
                hand = (cx + sgn * H * 0.06, sh[1] + H * 0.2 + bob)
            else:
                elbow = (sh[0] + sgn * H * 0.15, sh[1] + H * 0.1)
                hand = (cx + sgn * tw * 1.05, hip - H * 0.03)
            _line(d, sh, elbow, lw)
            _limb(d, elbow, hand, lw, SKIN, hr)
        else:
            _limb(d, sh, arm(sh, ang), lw, SKIN, hr)
    if prop in ('brush', 'ybrush'):
        h = arm(shR, aR)
        a = math.radians(aR)
        tip = (h[0] + math.sin(a) * H * 0.12, h[1] + math.cos(a) * H * 0.12)
        _line(d, h, tip, int(lw * 0.8))
        d.ellipse([tip[0] - H * 0.025, tip[1] - H * 0.025, tip[0] + H * 0.025, tip[1] + H * 0.025], fill=(220, 20, 20) if prop == 'brush' else (255, 200, 0), outline=INK, width=4)
    if prop == 'wrench':
        h = arm(shR, aR)
        a = math.radians(aR)
        tip = (h[0] + math.sin(a) * H * 0.13, h[1] + math.cos(a) * H * 0.13)
        _line(d, h, tip, int(lw * 0.9))
        r = H * 0.03
        d.ellipse([tip[0] - r, tip[1] - r, tip[0] + r, tip[1] + r], fill=(170, 170, 175), outline=INK, width=4)
        d.ellipse([tip[0] - r * 0.4, tip[1] - r * 0.4, tip[0] + r * 0.4, tip[1] + r * 0.4], fill=(0, 0, 0, 0))
    if prop == 'stopwatch':
        h = arm(shR, aR)
        r = H * 0.05
        d.ellipse([h[0] - r, h[1] - r * 2, h[0] + r, h[1]], fill=(240, 240, 240), outline=INK, width=lw // 2)
        d.line([(h[0], h[1] - r), (h[0] + r * 0.6, h[1] - r * 1.5)], fill=INK, width=lw // 2)
    if prop == 'drill':
        h = arm(shR, aR)
        a = math.radians(aR)
        ux, uy = math.sin(a), math.cos(a)
        px_, py_ = -uy, ux
        b0 = (h[0] - ux * H * 0.02, h[1] - uy * H * 0.02)
        b1 = (h[0] + ux * H * 0.11, h[1] + uy * H * 0.11)
        bw = H * 0.035
        poly = [(b0[0] + px_ * bw, b0[1] + py_ * bw), (b1[0] + px_ * bw, b1[1] + py_ * bw), (b1[0] - px_ * bw, b1[1] - py_ * bw), (b0[0] - px_ * bw, b0[1] - py_ * bw)]
        d.polygon(poly, fill=(240, 190, 20), outline=INK, width=max(3, lw // 2))
        _line(d, (h[0], h[1]), (h[0] - px_ * H * 0.07, h[1] - py_ * H * 0.07), int(lw * 1.1))
        tip = (b1[0] + ux * H * 0.07, b1[1] + uy * H * 0.07)
        d.line([b1, tip], fill=(150, 150, 155), width=max(3, lw // 2))
    if prop == 'shovel':
        h = arm(shR, aR)
        a = math.radians(aR)
        ux, uy = math.sin(a), math.cos(a)
        top = (h[0] - ux * H * 0.08, h[1] - uy * H * 0.08)
        end = (h[0] + ux * H * 0.24, h[1] + uy * H * 0.24)
        d.line([top, end], fill=(140, 95, 50), width=int(lw * 0.9))
        px_, py_ = -uy, ux
        bw, bl = H * 0.045, H * 0.1
        tip = (end[0] + ux * bl, end[1] + uy * bl)
        d.polygon([(end[0] + px_ * bw, end[1] + py_ * bw), (tip[0] + px_ * bw * 0.8, tip[1] + py_ * bw * 0.8),
                   (tip[0] + ux * bw * 0.4, tip[1] + uy * bw * 0.4),
                   (tip[0] - px_ * bw * 0.8, tip[1] - py_ * bw * 0.8), (end[0] - px_ * bw, end[1] - py_ * bw)],
                  fill=(150, 155, 165), outline=INK, width=max(3, lw // 2))
    if prop == 'saw':
        h = arm(shR, aR)
        a = math.radians(aR)
        ux, uy = math.sin(a), math.cos(a)
        px_, py_ = -uy, ux
        _line(d, h, (h[0] - px_ * H * 0.04, h[1] - py_ * H * 0.04), int(lw * 1.2))
        b0 = (h[0] + ux * H * 0.02, h[1] + uy * H * 0.02)
        b1 = (h[0] + ux * H * 0.2, h[1] + uy * H * 0.2)
        bw0, bw1 = H * 0.05, H * 0.025
        d.polygon([(b0[0] + px_ * bw0, b0[1] + py_ * bw0), (b1[0] + px_ * bw1, b1[1] + py_ * bw1),
                   (b1[0] - px_ * H * 0.005, b1[1] - py_ * H * 0.005), (b0[0] - px_ * H * 0.005, b0[1] - py_ * H * 0.005)],
                  fill=(200, 205, 215), outline=INK, width=max(3, lw // 2))
    if prop == 'toothbrush':
        h = arm(shR, aR)
        a = math.radians(aR)
        ux, uy = math.sin(a), math.cos(a)
        tip = (h[0] + ux * H * 0.14, h[1] + uy * H * 0.14)
        d.line([h, tip], fill=(60, 200, 230), width=int(lw * 0.8))
        px_, py_ = -uy, ux
        for k in range(5):
            q = (tip[0] - ux * k * H * 0.008, tip[1] - uy * k * H * 0.008)
            d.line([q, (q[0] + px_ * H * 0.03, q[1] + py_ * H * 0.03)], fill=(255, 255, 255), width=max(2, lw // 3))
    if prop == 'pan':
        h = arm(shR, aR)
        a = math.radians(aR)
        ux, uy = math.sin(a), math.cos(a)
        end = (h[0] + ux * H * 0.12, h[1] + uy * H * 0.12)
        d.line([(h[0] - ux * H * 0.02, h[1] - uy * H * 0.02), end], fill=(40, 40, 45), width=int(lw * 1.0))
        r = H * 0.075
        pc = (end[0] + ux * r * 0.9, end[1] + uy * r * 0.9)
        d.ellipse([pc[0] - r, pc[1] - r, pc[0] + r, pc[1] + r], fill=(55, 55, 60), outline=INK, width=max(3, lw // 2))
        d.ellipse([pc[0] - r * 0.7, pc[1] - r * 0.7, pc[0] + r * 0.7, pc[1] + r * 0.7], fill=(90, 90, 98))
    # head
    _head(d, cx, head_cy + bob, hw, hh, kind, expr, mouth_open, blink)
    im = im.resize((W // SS, H // SS), Image.LANCZOS)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im

def head(kind='hero', expr='happy', mouth_open=0, blink=False, height=300, flip=False):
    return _head_img(kind, expr, round(mouth_open), blink, height, flip)

@lru_cache(maxsize=2000)
def _head_img(kind, expr, mouth_open, blink, height, flip):
    H = height * SS
    W = int(H * 1.0)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = KINDS[kind]
    lw = int(H * 0.04)
    # shoulders
    d.rounded_rectangle([W * 0.12, H * 0.78, W * 0.88, H * 1.2], radius=H * 0.12, fill=(*k['shirt'], 255), outline=INK, width=lw)
    hh = H * 0.36
    hw = hh * 0.78
    _head(d, W / 2, H * 0.42, hw, hh, kind, expr, mouth_open, blink)
    im = im.resize((W // SS, H // SS), Image.LANCZOS)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im
