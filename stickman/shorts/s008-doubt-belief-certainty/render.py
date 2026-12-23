#!/usr/bin/env python3
"""Doubt vs Belief vs Certainty: 365 Days of Jump Rope.
Three stacked rows (front view), each stickman jumps rope on a mat under warm spotlights.
Doubt's jumps get lower, the rope catches his feet (~3.4 s), he bends over, then sits on the floor;
Belief keeps jumping, a little slower each time; Certainty never misses, does double-unders on day 365, red glow growing.
Growth rules S1-S3 (CLAUDE.md): 31 s, 1 s cards, "WHO QUITS FIRST?" on frame 1, everyone mid-air.
  python3 render.py          -> out/short.mp4 at 720x1280
  python3 render.py --full   -> 1080x1920
  python3 render.py --still T [T ...]  -> out/still_T.jpg
  python3 render.py --preview          -> out/preview.jpg (8-frame contact sheet)
"""
import math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
FULL = "--full" in sys.argv
W, H = (1080, 1920) if FULL else (720, 1280)
S = W / 1080.0            # design units are 1080x1920
SS = 2                    # supersampling for stickmen
FPS = 30

def font(path, size):
    for p in (path, "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, int(size * S))
F_ANTON = "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf"
F_ITAL = "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf"
F_DAY = font(F_ANTON, 170)
F_LBL = font(F_ANTON, 50)
F_NUM = font(F_ANTON, 86)
F_CARD = font(F_ANTON, 120)
F_THOUGHT = font(F_ITAL, 48)
F_Q = font(F_ANTON, 150)
F_HOOK = font(F_ANTON, 165)
F_ROW = font(F_ANTON, 40)
F_UNIT = font(F_ANTON, 34)

WHITE = (245, 245, 245)
RED = (255, 40, 40)
NAMES = ["DOUBT", "BELIEF", "CERTAINTY"]
LANES = [200, 540, 880]   # HUD columns
ROW_TOP = [500, 868, 1236]
ROW_H = 352
RX0, RX1 = 30, 1050
OX = 560                  # jumper centre x (design) in each row
FLOOR_IN = 330            # floor line, design y from row top
K = 0.55                  # man units -> design px
LW = 26                   # line width in man units (~13 design px)
HEAD_R = 46
TH, SH, TO = 100.0, 100.0, 180.0   # thigh, shin, torso
UA, FA = 90.0, 90.0                # upper arm, forearm
HIP_H = 196.0
NECK_UP = 52.0
RA, RB = 300.0, 252.0              # rope loop radius above / below the hands (man units)
NR = 28                            # rope polyline points

def to_d(i, p):
    return (OX + p[0] * K, ROW_TOP[i] + FLOOR_IN + p[1] * K)

# ---------------------------------------------------------------- timeline
SEG = [
    ("day", 0.0, 7.0, "DAY 1"),
    ("card", 7.0, 8.0, "30 DAYS LATER"),
    ("day", 8.0, 14.5, "DAY 30"),
    ("card", 14.5, 15.5, "100 DAYS LATER"),
    ("day", 15.5, 22.0, "DAY 100"),
    ("card", 22.0, 23.0, "365 DAYS LATER"),
    ("day", 23.0, 31.0, "DAY 365"),
]
Q_T0 = 28.0               # "WHICH ONE ARE YOU?" over the last 3 s of DAY 365
DUR = SEG[-1][2]
CARDS = [(s[1], s[2]) for s in SEG if s[0] == "card"]
# rope turns at segment start, jump cadence (jumps/s), jump height, rope turns per jump, airborne half-window, phase at t0
DAYS = {
    "DAY 1":   dict(start=[6, 5, 8],              cad=[2.0, 1.8, 2.1],    J=[45, 42, 50],   turns=[1, 1, 1], w=[0.32, 0.32, 0.33], off=[0.62, 0.30, 0.55]),
    "DAY 30":  dict(start=[None, 27960, 61240],   cad=[None, 1.8, 2.2],   J=[0, 42, 52],    turns=[0, 1, 1], w=[0, 0.32, 0.33], off=[0, 0.20, 0.55]),
    "DAY 100": dict(start=[None, 78415, 287530],  cad=[None, 1.6, 2.3],   J=[0, 40, 55],    turns=[0, 1, 1], w=[0, 0.31, 0.34], off=[0, 0.40, 0.10]),
    "DAY 365": dict(start=[None, 204810, 1094770], cad=[None, 1.45, 1.3], J=[0, 38, 70],    turns=[0, 1, 2], w=[0, 0.30, 0.40], off=[0, 0.70, 0.30]),
}
T_LOW, T_TRIP = 2.2, 3.4      # Doubt's jumps get lower, then the rope catches his feet (day 1)
T_BEND = 3.65
T_SIT0, T_SIT1 = 5.0, 5.8     # Doubt sits down on the floor
F_DROP = T_TRIP
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cI'm just not built for this.\u201d", 4.2, 6.85),
    "DAY 30":  (1, "\u201cI think I can do this.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cMy legs are on fire.\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cI DON'T MISS.\u201d", 24.3, 27.7),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses (man units, front view, y=0 = floor, up negative)
def ik(sh, hand, l1=UA, l2=FA, out=1):
    sx, sy = sh; hx, hy = hand
    dx, dy = hx - sx, hy - sy
    d = math.hypot(dx, dy)
    d = min(d, l1 + l2 - 0.01)
    a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    ux, uy = dx / max(d, 1e-6), dy / max(d, 1e-6)
    mx, my = sx + ux * a, sy + uy * a
    return (mx - uy * h * out, my + ux * h * out)

def jump_h(p, J, w):
    """height above floor and knee crouch for jump phase p (airborne centred on p=0.5)."""
    f = p % 1.0
    a = 0.5 - w
    if a < f < 1 - a:
        return J * math.sin(math.pi * (f - a) / (2 * w)), 0.0
    q = ((f - (1 - a)) % 1.0) / (2 * a)
    return 0.0, 26 * math.sin(math.pi * q) * min(1, J / 40)

def jump_pose(p, J, w, turns=1, arms=1.0):
    h, cr = jump_h(p, J, w)
    th = 2 * math.pi * turns * p
    hip = (0.0, -HIP_H - h + cr)
    neck = (0.0, hip[1] - TO)
    head = (0.0, neck[1] - NECK_UP)
    fl, fr = (-34.0, -h - (6 if h > 0 else 0)), (34.0, -h - (6 if h > 0 else 0))
    if h > 0:                      # feet tucked slightly under in the air
        fl, fr = (-28.0, fl[1]), (28.0, fr[1])
    kl, kr = ik((hip[0] - 14, hip[1]), fl, TH, SH, out=1), ik((hip[0] + 14, hip[1]), fr, TH, SH, out=-1)
    wr = 14 * arms                 # wrists circle with the rope
    hl = (-95 - 4 * math.sin(th), hip[1] - 30 - wr * math.cos(th))
    hr = (95 + 4 * math.sin(th), hip[1] - 30 - wr * math.cos(th))
    el, er = ik(neck, hl, out=-1), ik(neck, hr, out=1)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr, kl=kl, fl=fl, kr=kr, fr=fr)

def bend_pose(breath=0.0):
    """stopped, bent forward, hands on knees, panting (front view: torso foreshortened)."""
    hip = (0.0, -150.0)
    neck = (0.0, -255.0 + breath * 5)
    head = (0.0, -262.0 + breath * 5)        # head dropped forward, low
    fl, fr = (-48.0, 0.0), (48.0, 0.0)
    kl, kr = ik((-14, hip[1]), fl, TH, SH, out=1), ik((14, hip[1]), fr, TH, SH, out=-1)
    hl, hr = (kl[0] + 4, kl[1] - 6), (kr[0] - 4, kr[1] - 6)
    return dict(head=head, neck=neck, hip=hip, el=ik(neck, hl, out=-1), hl=hl, er=ik(neck, hr, out=1), hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def sit_pose(breath=0.0):
    """sitting on the floor, knees up and apart, forearms resting on the knees, head down."""
    hip = (0.0, -38.0)
    neck = (0.0, -205.0 + breath * 4)
    head = (0.0, -245.0 + breath * 4)
    fl, fr = (-70.0, -2.0), (70.0, -2.0)
    kl, kr = (-92.0, -118.0), (92.0, -118.0)
    hl, hr = (-40.0, -92.0), (40.0, -92.0)
    return dict(head=head, neck=neck, hip=hip, el=(-88.0, -128.0), hl=hl, er=(88.0, -128.0), hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def lerp_pose(a, b, k):
    return {n: (a[n][0] + (b[n][0] - a[n][0]) * k, a[n][1] + (b[n][1] - a[n][1]) * k) for n in a}

def rope_spin(pose, th):
    """rope loop between the hands at rotation th (0 = over the head, pi = under the feet).
    returns (points, front) - front=True when the rope passes in front of the body."""
    hl, hr = pose["hl"], pose["hr"]
    r = RB + (RA - RB) * (1 + math.cos(th)) / 2
    pts = []
    for k in range(NR):
        u = k / (NR - 1)
        x = hl[0] + (hr[0] - hl[0]) * (0.5 - 0.5 * math.cos(math.pi * u))
        x += (u - 0.5) * 120 * math.sin(math.pi * u)
        hy = hl[1] + (hr[1] - hl[1]) * u
        y = hy - r * math.cos(th) * math.sin(math.pi * u) ** 0.6
        pts.append((x, min(y, -2.0)))
    return pts, math.sin(th) > 0

def rope_drop(pose):
    """rope hanging from the hands into a U lying on the floor in front of the feet."""
    hl, hr = pose["hl"], pose["hr"]
    pts = []
    for k in range(NR):
        u = k / (NR - 1)
        if u < 0.2:
            v = u / 0.2; x = hl[0] + (-150 - hl[0]) * v; y = hl[1] + (-4 - hl[1]) * math.sin(v * math.pi / 2)
        elif u > 0.8:
            v = (1 - u) / 0.2; x = hr[0] + (150 - hr[0]) * v; y = hr[1] + (-4 - hr[1]) * math.sin(v * math.pi / 2)
        else:
            v = (u - 0.2) / 0.6; x = -150 + 300 * v; y = -4 + 3 * math.sin(v * 9)
        pts.append((x, y))
    return pts

def doubt_phase(dt):
    d = DAYS["DAY 1"]; c = d["cad"][0]; off = d["off"][0]
    if dt < T_TRIP:
        return off + c * dt
    return off + c * T_TRIP

def turns(lab, i, p):
    d = DAYS[lab]
    return d["start"][i] + d["turns"][i] * (p - d["off"][i])

DOUBT_P = doubt_phase(99)
DOUBT_N = turns("DAY 1", 0, DOUBT_P)

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow (0..1), ropes[3] (points, front), heights[3]"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None, None, None
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts, ropes, hs = [], [], [], []
    for i in range(3):
        if i == 0:
            if lab == "DAY 1":
                p = doubt_phase(dt)
                counts.append(turns(lab, 0, p))
                J = d["J"][0] * (1 - 0.55 * ease((dt - T_LOW) / (T_TRIP - T_LOW)))
                if dt < T_TRIP:
                    pose = jump_pose(p, J, d["w"][0])
                    poses.append(pose); ropes.append(rope_spin(pose, 2 * math.pi * p)); hs.append(jump_h(p, J, d["w"][0])[0])
                    continue
                # rope caught: he lands, rope frozen against his shins, then drops to the floor
                land = jump_pose(p, J, d["w"][0])
                k = ease((dt - T_TRIP) / 0.15)
                stand = jump_pose(0.0, 0.0, d["w"][0], arms=0)
                cur = lerp_pose(land, stand, k)
                if dt >= T_BEND:
                    kb = ease((dt - T_BEND) / 0.55)
                    cur = lerp_pose(stand, bend_pose(math.sin(t * 9)), kb)
                    if dt >= T_SIT0:
                        ks = ease((dt - T_SIT0) / (T_SIT1 - T_SIT0))
                        cur = lerp_pose(bend_pose(math.sin(t * 9)), sit_pose(math.sin(t * 2.0)), ks)
                spin, _ = rope_spin(cur, 2 * math.pi * p)
                kr = ease((dt - T_TRIP - 0.1) / 0.6)
                drop = rope_drop(cur)
                pts = [(a[0] + (b[0] - a[0]) * kr, a[1] + (b[1] - a[1]) * kr) for a, b in zip(spin, drop)]
                poses.append(cur); ropes.append((pts, True)); hs.append(0.0)
            else:
                counts.append(DOUBT_N)
                pose = sit_pose(math.sin(t * 2.0))
                poses.append(pose); ropes.append((rope_drop(pose), True)); hs.append(0.0)
            continue
        p = d["off"][i] + d["cad"][i] * dt
        counts.append(turns(lab, i, p))
        pose = jump_pose(p, d["J"][i], d["w"][i], d["turns"][i])
        poses.append(pose)
        ropes.append(rope_spin(pose, 2 * math.pi * d["turns"][i] * p))
        hs.append(jump_h(p, d["J"][i], d["w"][i])[0])
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow, ropes, hs

# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)

def make_bg():
    base = np.zeros((H, W, 3), np.float32) + np.array([6, 6, 8], np.float32)
    for i in range(3):
        top = ROW_TOP[i]
        y0, y1 = int(top * S), int((top + ROW_H) * S)
        x0, x1 = int(RX0 * S), int(RX1 * S)
        inrow = np.zeros((H, W), bool); inrow[y0:y1, x0:x1] = True
        row = np.zeros((H, W, 3), np.float32) + np.array([9, 9, 12], np.float32)
        for cx, rx, amp in ((OX, 300, np.array([115, 74, 34])), (OX + 380, 200, np.array([48, 32, 14])),
                            (OX - 400, 200, np.array([44, 29, 13]))):
            dx = (XX - cx * S) / (rx * S); dy = (YY - (top + ROW_H + 30) * S) / (300 * S)
            g = np.exp(-(dx * dx + dy * dy) * 1.4)
            row += g[..., None] * amp * 0.8
        fy = (top + FLOOR_IN) * S                    # floor: slightly lighter below the line
        floor = (YY >= fy) & inrow
        row = np.where(floor[..., None], row * 1.25 + np.array([10, 8, 7]), row)
        base = np.where(inrow[..., None], row, base)
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)[..., None]
    base *= vig
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i in range(3):
        top = ROW_TOP[i]; fy = (top + FLOOR_IN) * S
        d.line([(RX0 * S, fy), (RX1 * S, fy)], fill=(70, 56, 44), width=max(1, int(3 * S)))
        # rubber mat seen from the front, slightly in perspective
        d.polygon([((OX - 190) * S, fy + 6 * S), ((OX + 190) * S, fy + 6 * S),
                   ((OX + 230) * S, fy + 20 * S), ((OX - 230) * S, fy + 20 * S)], fill=(52, 36, 30))
        d.line([((OX - 230) * S, fy + 20 * S), ((OX + 230) * S, fy + 20 * S)], fill=(150, 96, 60), width=max(1, int(3 * S)))
        d.rectangle([RX0 * S, top * S, RX1 * S, (top + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16)

BG = make_bg()
ROWMASK = np.zeros((H, W), np.int16)
for _t in ROW_TOP:
    ROWMASK[int((_t + 3) * S):int((_t + ROW_H - 3) * S), int((RX0 + 3) * S):int((RX1 - 3) * S)] = 1
rng = np.random.default_rng(8)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(22)]

def draw_world(img, t, hs):
    """shadow under each jumper, shrinking while he is in the air."""
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(3):
        fy = (ROW_TOP[i] + FLOOR_IN + 12) * S
        k = max(0.35, 1 - hs[i] / 140)
        rw, rh = 100 * k * S, 9 * k * S
        d.ellipse([OX * S - rw, fy - rh, OX * S + rw, fy + rh], fill=(0, 0, 0, int(150 * k)))
    return img

# ---------------------------------------------------------------- drawing
def draw_man(d, i, p, k, fill=255):
    """draw stickman p (man units) of row i onto ImageDraw d; k = design->canvas."""
    w = int(LW * K * k)
    q = {n: to_d(i, v) for n, v in p.items()}
    def ln(a, b):
        d.line([(a[0] * k, a[1] * k), (b[0] * k, b[1] * k)], fill=fill, width=w)
        for c in (a, b):
            d.ellipse([c[0] * k - w / 2, c[1] * k - w / 2, c[0] * k + w / 2, c[1] * k + w / 2], fill=fill)
    ln(q["hip"], q["kr"]); ln(q["kr"], q["fr"])
    ln(q["hip"], q["kl"]); ln(q["kl"], q["fl"])
    ln(q["neck"], q["hip"])
    ln(q["neck"], q["er"]); ln(q["er"], q["hr"])
    ln(q["neck"], q["el"]); ln(q["el"], q["hl"])
    hx, hy = q["head"]; r = HEAD_R * K * k
    d.ellipse([hx * k - r, hy * k - r, hx * k + r, hy * k + r], fill=fill)

def draw_rope(d, i, pts, k, fill):
    w = max(2, int(11 * K * k))
    q = [to_d(i, v) for v in pts]
    d.line([(x * k, y * k) for x, y in q], fill=fill, width=w, joint="curve")
    for x, y in (q[0], q[-1]):          # handles
        r = 9 * K * k * 1.4
        d.ellipse([x * k - r, y * k - r, x * k + r, y * k + r], fill=fill)

def text_c(d, xy, txt, f, fill, stroke=0):
    d.text(xy, txt, font=f, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=(0, 0, 0))

def fmt(n):
    return f"{int(n):,}"

def two_tone(d, y, a, b, f, ca, cb, stroke=0):
    """centered line: text a in colour ca followed by b in colour cb."""
    la = d.textlength(a, font=f); lb = d.textlength(b, font=f)
    x0 = W / 2 - (la + lb) / 2
    d.text((x0, y), a, font=f, fill=ca, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
    d.text((x0 + la, y), b, font=f, fill=cb, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))

def frame(t):
    s, lab, poses, counts, glow, ropes, hs = state(t)
    if poses is None:                       # black time-jump card
        k = (t - s[1]) / (s[2] - s[1])
        a = min(1, k / 0.2, (1 - k) / 0.2)
        img = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(img)
        c = int(245 * max(0, a))
        text_c(d, (W / 2, H / 2), s[3], F_CARD, (c, c, c))
        return img
    out = BG.copy()
    for (x0, y0, sp, sz) in DUST:
        x = (x0 + 6 * math.sin(t * 0.3 + y0)) * S
        y = ((y0 - sp * t * 3) % 1920) * S
        r = max(1, int(sz * S / 2))
        yi, xi = int(y), int(x)
        out[max(0, yi - r):yi + r, max(0, xi - r):xi + r] += 16
    out = np.asarray(draw_world(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), t, hs)).astype(np.int16)
    k = S * SS
    m_all = Image.new("L", (W * SS, H * SS), 0)
    m_obs = Image.new("L", (W * SS, H * SS), 0)
    da, do = ImageDraw.Draw(m_all), ImageDraw.Draw(m_obs)
    for i, p in enumerate(poses):
        pts, front = ropes[i]
        if not front:
            draw_rope(da, i, pts, k, 120)       # rope behind the body: dimmer
        draw_man(da, i, p, k)
        if front:
            draw_rope(da, i, pts, k, 235)
        if i == 2:
            draw_man(do, i, p, k); draw_rope(do, i, pts, k, 255)
    m = np.asarray(m_all.reduce(SS)).astype(np.int16) * ROWMASK
    small = m_obs.reduce(SS * 4).filter(ImageFilter.GaussianBlur(5 * S + 2))
    g = np.asarray(small.resize((W, H), Image.BILINEAR)).astype(np.float32) / 255.0
    pulse = 0.85 + 0.15 * math.sin(t * 4.0)
    gi = np.clip(g * 2.6 * glow * pulse, 0, 1)
    out = out + (gi[..., None] * np.array([255, 25, 20])).astype(np.int16)
    out = np.clip(out, 0, 255)
    a = m[..., None] / 255.0
    out = (out * (1 - a) + np.array(WHITE) * a).astype(np.uint8)
    img = Image.fromarray(out)
    d = ImageDraw.Draw(img)
    quit_ = lab != "DAY 1" or t > F_DROP
    for i in range(3):                      # row name tags
        col = RED if i == 2 else ((110, 110, 110) if (i == 0 and quit_) else (225, 225, 225))
        d.text(((RX0 + 22) * S, (ROW_TOP[i] + 34) * S), NAMES[i], font=F_ROW, fill=col, anchor="lm")
    # HUD
    text_c(d, (W / 2, 160 * S), lab, F_DAY, WHITE)
    text_c(d, (W / 2, 280 * S), "TOTAL JUMPS", F_UNIT, (120, 120, 120))
    for i in range(3):
        col = RED if i == 2 else WHITE
        if i == 0 and quit_:
            col = (120, 120, 120)          # frozen counter goes grey
        text_c(d, (LANES[i] * S, 345 * S), NAMES[i], F_LBL, RED if i == 2 else (200, 200, 200))
        text_c(d, (LANES[i] * S, 430 * S), fmt(counts[i]), F_NUM, col)
    # thought line
    who, txt, t0, t1 = THOUGHTS[lab]
    if t0 <= t <= t1 and t < Q_T0:
        a = min(1, (t - t0) / 0.25, (t1 - t) / 0.25)
        base = RED if who == 2 else WHITE
        c = tuple(int(v * a) for v in base)
        text_c(d, (W / 2, 1690 * S), txt, F_THOUGHT, c)
    # frame-1 hook: WHO QUITS FIRST?
    if t < 2.0:
        a = 1.0 if t < 1.6 else 1 - (t - 1.6) / 0.4
        arr = np.asarray(img).astype(np.float32)
        img = Image.fromarray((arr * (1 - 0.45 * a)).astype(np.uint8))
        d = ImageDraw.Draw(img)
        c = int(255 * a)
        st = int(8 * S) if a > 0.5 else 0
        text_c(d, (W / 2, 900 * S), "WHO QUITS", F_HOOK, (c, c, c), stroke=st)
        text_c(d, (W / 2, 1075 * S), "FIRST?", F_HOOK, (c, int(40 * a), int(40 * a)), stroke=st)
    if t >= Q_T0:                           # final question over darkened scene
        k2 = min(1, (t - Q_T0) / 0.4)
        arr = np.asarray(img).astype(np.float32) * (1 - 0.8 * k2)
        img = Image.fromarray(arr.astype(np.uint8))
        d = ImageDraw.Draw(img)
        c = int(245 * k2)
        text_c(d, (W / 2, 880 * S), "WHICH ONE", F_Q, (c, c, c))
        two_tone(d, 1040 * S, "ARE ", "YOU?", F_Q, (c, c, c), (int(255 * k2), int(40 * k2), int(40 * k2)))
    return img

# ---------------------------------------------------------------- main
def preview():
    ts = [0.0, 2.9, 3.5, 6.0, 10.0, 18.0, 25.2, 29.5]
    tiles = [frame(t).resize((W // 3, H // 3)) for t in ts]
    sheet = Image.new("RGB", (W // 3 * 4, H // 3 * 2))
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % 4) * (W // 3), (i // 4) * (H // 3)))
    sheet.save(os.path.join(OUT, "preview.jpg"), quality=88)

def render():
    n = int(DUR * FPS)
    path = os.path.join(OUT, "short.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path], stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close(); p.wait()
    print(path)

if __name__ == "__main__":
    if "--still" in sys.argv:
        for a in sys.argv[sys.argv.index("--still") + 1:]:
            frame(float(a)).save(os.path.join(OUT, f"still_{a}.jpg"), quality=90)
    elif "--preview" in sys.argv:
        preview()
    else:
        preview(); render()
