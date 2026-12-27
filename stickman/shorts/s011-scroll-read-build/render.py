#!/usr/bin/env python3
"""Scroll vs Read vs Build: 365 Days Building One Wall.
Three stacked rows (side view). Each stickman stands in front of a long brick wall: he bends to a brick pile
on a pallet, lifts one brick, lays it on the top course, taps it down and shuffles one brick along
(the camera follows him, so the wall scrolls). Scroll slows down, stops at ~3.4 s, pulls out his phone,
then sits on the floor against the wall scrolling; Read keeps laying bricks, slower each time;
Build never stops, gets faster, red glow growing.
Growth rules S1-S2 + S5 (CLAUDE.md): 31 s, 1 s cards, "WHO QUITS FIRST?" on frame 1, everyone mid-motion,
big 1/2/3 numbers above the HUD labels, ending "WHICH ONE ARE YOU? COMMENT 1, 2 OR 3".
  python3 render.py          -> out/short.mp4 at 720x1280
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
F_DAY = font(F_ANTON, 150)
F_IDX = font(F_ANTON, 70)
F_LBL = font(F_ANTON, 48)
F_NUM = font(F_ANTON, 84)
F_CARD = font(F_ANTON, 120)
F_THOUGHT = font(F_ITAL, 50)
F_Q = font(F_ANTON, 150)
F_C = font(F_ANTON, 112)
F_C2 = font(F_ANTON, 150)
F_HOOK = font(F_ANTON, 165)
F_ROW = font(F_ANTON, 40)
F_UNIT = font(F_ANTON, 32)

WHITE = (245, 245, 245)
RED = (255, 40, 40)
YELLOW = (255, 214, 0)
NAMES = ["SCROLL", "READ", "BUILD"]
UNIT = "BRICKS LAID"
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [522, 880, 1238]
ROW_H = 345
RX0, RX1 = 30, 1050
OX = 470                  # man x (design) in each row
GROUND_IN = 282           # ground height inside the row (design y from row top)
K = 0.44                  # man units -> design px
LW = 30                   # line width in man units
HEAD_R = 46
TH, SH, TO = 105.0, 105.0, 180.0   # thigh, shin, torso
UA, FA = 82.0, 78.0                # upper arm, forearm
ARM = UA + FA
BL, BH = 150.0, 60.0      # brick length / course height (man units)
NC = 5                    # courses in the finished wall (top = -300)
SLOT_X = 100.0            # where the next top-course brick goes (relative to the man)
PILE_X = 182.0            # brick pile on a pallet in front of the wall
PALLET_H = 18.0
PILE_N = 3

def to_d(i, p):
    x, y = p
    return (OX + x * K, ROW_TOP[i] + GROUND_IN + y * K)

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
Q_T0 = 28.0               # question over the last 3 s of DAY 365
DUR = SEG[-1][2]
CARDS = [(s[1], s[2]) for s in SEG if s[0] == "card"]
# bricks laid at segment start, cadence (bricks/s), phase at t0
DAYS = {
    "DAY 1":   dict(start=[12, 13, 17],          cad=[0.85, 0.9, 1.1],  off=[0.62, 0.15, 0.45]),
    "DAY 30":  dict(start=[None, 5980, 12140],   cad=[None, 0.9, 1.3],  off=[0, 0.5, 0.1]),
    "DAY 100": dict(start=[None, 18460, 46310],  cad=[None, 0.75, 1.45], off=[0, 0.2, 0.6]),
    "DAY 365": dict(start=[None, 58270, 182640], cad=[None, 0.62, 1.6], off=[0, 0.85, 0.3]),
}
T_SLOW, T_STOP = 2.2, 3.4     # Scroll slows down, then stops (day 1)
T_DROP = 3.8                  # arms down
T_PH0, T_PH1 = 3.85, 4.35     # phone comes out
T_SIT0, T_SIT1 = 4.45, 5.45   # sits on the floor against the wall
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cJust one more video\u2026\u201d", 4.4, 6.85),
    "DAY 30":  (1, "\u201cOne page, one brick.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cKnowing isn't doing.\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cDON'T SCROLL. BUILD.\u201d", 24.3, 27.7),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses (man units, ground y = 0, up negative, facing right)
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

READY = (62.0, -252.0)
PILE_TOP = (PILE_X, -(PALLET_H + BH * PILE_N) + BH / 2)       # centre of the top pile brick
SLOT_C = (SLOT_X, -(NC * BH) + BH / 2)                        # centre of the slot on the top course
# keyframes: (u, hand centre, lean deg, hip drop)
KEYS = [(0.00, READY, 8, 0), (0.26, PILE_TOP, 50, 30), (0.34, PILE_TOP, 50, 30),
        (0.58, (SLOT_C[0] + 6, SLOT_C[1] - 22), 12, 0), (0.68, SLOT_C, 14, 4), (0.78, (SLOT_C[0], SLOT_C[1] + 2), 14, 4),
        (1.00, READY, 8, 0)]
U_GRAB, U_PLACE = 0.30, 0.68

def body(lean, drop, hx=0.0):
    hip = (hx - 0.4 * drop, -196.0 + drop)
    r = math.radians(lean)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO)
    head = (neck[0] + math.sin(r) * 50 + 8, neck[1] - 56 + 10 * math.sin(r))
    sh = (neck[0], neck[1] + 12)
    return hip, neck, head, sh

def lay_pose(ph):
    """one brick per cycle. returns pose, brick-in-hands centre (or None), u"""
    n = math.floor(ph); u = ph - n
    for (u0, c0, l0, d0), (u1, c1, l1, d1) in zip(KEYS, KEYS[1:]):
        if u0 <= u <= u1:
            k = ease((u - u0) / (u1 - u0))
            c = (c0[0] + (c1[0] - c0[0]) * k, c0[1] + (c1[1] - c0[1]) * k)
            lean = l0 + (l1 - l0) * k; drop = d0 + (d1 - d0) * k
            break
    hip, neck, head, sh = body(lean, drop)
    hl = (c[0] + 34, c[1] + 2); hr = (c[0] - 34, c[1] + 4)
    # feet: a small shuffle step while the wall slides by one brick
    fl = [-30.0, 0.0]; fr = [42.0, 0.0]
    if 0.80 <= u < 0.90:
        fr[1] -= 24 * math.sin(math.pi * (u - 0.80) / 0.10)
    elif 0.90 <= u:
        fl[1] -= 24 * math.sin(math.pi * (u - 0.90) / 0.10)
    fl, fr = tuple(fl), tuple(fr)
    p = dict(head=head, neck=neck, hip=hip, sh=sh,
             el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
             kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)
    brick = c if U_GRAB <= u < U_PLACE else None
    return p, brick, u

def stand_pose(arms):
    """arms: 0 = hands at READY, 1 = hanging at the sides"""
    hip, neck, head, sh = body(6, 0)
    hl0 = (READY[0] + 40, READY[1] + 2); hr0 = (READY[0] - 40, READY[1] + 4)
    hl1 = (sh[0] + 22, sh[1] + 150); hr1 = (sh[0] - 4, sh[1] + 152)
    hl = (hl0[0] + (hl1[0] - hl0[0]) * arms, hl0[1] + (hl1[1] - hl0[1]) * arms)
    hr = (hr0[0] + (hr1[0] - hr0[0]) * arms, hr0[1] + (hr1[1] - hr0[1]) * arms)
    fl, fr = (-30.0, 0.0), (42.0, 0.0)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
                kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)

def phone_pose(thumb=0.0):
    """standing, head down, both hands holding a phone in front of the face"""
    hip, neck, head, sh = body(6, 0)
    head = (neck[0] + 30, neck[1] - 48)
    hl = (92.0, -318.0 + thumb); hr = (80.0, -312.0)
    fl, fr = (-30.0, 0.0), (42.0, 0.0)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
                kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)

def sit_pose(thumb=0.0):
    """sitting on the floor, back against the wall, knees up, phone in front of the face"""
    hip = (-20.0, -34.0)
    r = math.radians(-14)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO)
    head = (neck[0] + 30, neck[1] - 48)
    sh = (neck[0], neck[1] + 12)
    hl = (52.0, -168.0 + thumb); hr = (40.0, -162.0)
    fl, fr = (118.0, 0.0), (132.0, 0.0)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
                kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)

def lerp_pose(a, b, k):
    return {n: (a[n][0] + (b[n][0] - a[n][0]) * k, a[n][1] + (b[n][1] - a[n][1]) * k) for n in a}

def quit_phase(dt):
    d = DAYS["DAY 1"]; c = d["cad"][0]; off = d["off"][0]
    D = T_STOP - T_SLOW
    if dt < T_SLOW:
        return off + c * dt
    if dt < T_STOP:
        u = dt - T_SLOW
        return off + c * T_SLOW + c * (u - u * u / (2 * D))
    return off + c * T_SLOW + c * D / 2

PH_STOP = quit_phase(99)

def laid(lab, i, ph):
    d = DAYS[lab]
    return d["start"][i] + math.floor(ph - U_PLACE) - math.floor(d["off"][i] - U_PLACE)

QUIT_N = laid("DAY 1", 0, PH_STOP)

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow, ph[3] (brick phase), bricks[3] (in-hand centre), phones[3]"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None, None, None, None
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts, phs, bricks, phones = [], [], [], [], []
    for i in range(3):
        if i == 0:
            thumb = 10 * max(0.0, math.sin(t * 7.0)) ** 3
            if lab == "DAY 1" and dt < T_STOP:
                ph = quit_phase(dt)
                p, b, _ = lay_pose(ph)
                poses.append(p); bricks.append(b); phones.append(None)
            elif lab == "DAY 1" and dt < T_SIT0:
                ph = PH_STOP
                base, _, _ = lay_pose(ph)
                if dt < T_PH0:
                    p = lerp_pose(base, stand_pose(1.0), ease((dt - T_STOP) / (T_DROP - T_STOP)))
                    ph_on = False
                else:
                    p = lerp_pose(stand_pose(1.0), phone_pose(thumb), ease((dt - T_PH0) / (T_PH1 - T_PH0)))
                    ph_on = dt > T_PH0 + 0.3
                poses.append(p); bricks.append(None)
                phones.append(((p["hl"][0] + p["hr"][0]) / 2 + 4, (p["hl"][1] + p["hr"][1]) / 2 - 22) if ph_on else None)
            else:
                ph = PH_STOP
                k = ease((dt - T_SIT0) / (T_SIT1 - T_SIT0)) if lab == "DAY 1" else 1.0
                p = lerp_pose(phone_pose(thumb), sit_pose(thumb), k)
                poses.append(p); bricks.append(None)
                phones.append(((p["hl"][0] + p["hr"][0]) / 2 + 4, (p["hl"][1] + p["hr"][1]) / 2 - 22))
            counts.append(laid("DAY 1", 0, ph) if lab == "DAY 1" else QUIT_N)
            phs.append(ph)
            continue
        ph = d["off"][i] + d["cad"][i] * dt
        p, b, _ = lay_pose(ph)
        poses.append(p); bricks.append(b); phones.append(None)
        counts.append(laid(lab, i, ph))
        phs.append(ph)
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow, phs, bricks, phones

# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
LIGHTS = ((OX + 40, 330, 1.0), (OX + 420, 230, 0.55), (OX - 330, 220, 0.5))

def make_bg():
    base = np.zeros((H, W, 3), np.float32) + np.array([6, 6, 8], np.float32)
    light = np.full((H, W), 0.35, np.float32)
    for i in range(3):
        top = ROW_TOP[i]
        y0, y1 = int(top * S), int((top + ROW_H) * S)
        x0, x1 = int(RX0 * S), int(RX1 * S)
        inrow = np.zeros((H, W), bool); inrow[y0:y1, x0:x1] = True
        yd = YY / S - top
        row = np.zeros((H, W, 3), np.float32) + np.array([8, 8, 10], np.float32)
        floor = (yd > GROUND_IN).astype(np.float32)
        row += floor[..., None] * np.array([10, 7, 5], np.float32)
        lt = np.zeros((H, W), np.float32)
        for cx, rx, amp in LIGHTS:
            dx = (XX - cx * S) / (rx * S); dy = (YY - (top + ROW_H + 40) * S) / (330 * S)
            g = np.exp(-(dx * dx + dy * dy) * 1.4)
            row += g[..., None] * np.array([100, 64, 30], np.float32) * amp * 0.8
            lt += g * amp
        light = np.where(inrow, 0.28 + 1.0 * lt, light)
        base = np.where(inrow[..., None], row, base)
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)
    base *= vig[..., None]
    light *= vig
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i in range(3):
        y = (ROW_TOP[i] + GROUND_IN) * S
        d.line([(RX0 + 2) * S, y, (RX1 - 2) * S, y], fill=(52, 42, 34), width=max(1, int(3 * S)))
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16), light

BG, LIGHT = make_bg()
rng = np.random.default_rng(11)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(20)]
SHADE = rng.uniform(0.78, 1.12, 4096)

def brick_col(key):
    s = SHADE[key % 4096]
    return (int(150 * s), int(66 * s), int(42 * s))

MORTAR = (46, 38, 32)

def brick_rect(d, i, cx, cy, col, gain=1.0):
    """cx in design x (screen), cy man units (centre)."""
    x0 = cx - BL * K / 2 + 1; x1 = cx + BL * K / 2 - 1
    y0 = ROW_TOP[i] + GROUND_IN + (cy - BH / 2) * K + 1; y1 = y0 + BH * K - 2
    x0 = max(RX0 + 2, x0); x1 = min(RX1 - 2, x1)
    if x1 <= x0:
        return
    col = tuple(min(255, int(v * gain)) for v in col)
    d.rectangle([x0 * S, y0 * S, x1 * S, y1 * S], fill=col)

def draw_world(t, phs, bricks):
    """the brick wall (scrolling with the man), the pallet with its pile and the brick being carried.
    returns (rgb layer, alpha mask) to be lit by LIGHT."""
    lay = Image.new("RGB", (W, H), (0, 0, 0))
    msk = Image.new("L", (W, H), 0)
    d, m = ImageDraw.Draw(lay), ImageDraw.Draw(msk)
    step = BL * K
    for i in range(3):
        ph = phs[i]
        n = math.floor(ph); u = ph - n
        sc = step * (n + ease((u - 0.80) / 0.20)) + 37 * step * i     # world scroll (design px)
        slot0 = OX + SLOT_X * K                                       # world centre of brick 0 of the top course
        placed = (n if u < U_PLACE else n + 1) + 37 * i               # top-course bricks finished: j < placed
        ytop = ROW_TOP[i] + GROUND_IN - NC * BH * K
        # mortar backing for the whole visible wall (lower NC-1 courses everywhere, top course up to the edge)
        edge = slot0 + step * (placed - 0.5) - sc
        yb = ROW_TOP[i] + GROUND_IN
        for (xa, xb, ya) in ((RX0 + 2, RX1 - 2, ytop + BH * K), (RX0 + 2, min(RX1 - 2, edge), ytop)):
            if xb > xa:
                d.rectangle([xa * S, ya * S, xb * S, yb * S], fill=MORTAR)
                m.rectangle([xa * S, ya * S, xb * S, yb * S], fill=255)
        for c in range(NC):
            cy = -(c * BH) - BH / 2
            shift = 0.5 * ((NC - 1 - c) % 2)
            jmin = math.floor((sc + RX0 - slot0) / step - shift) - 1
            jmax = math.ceil((sc + RX1 - slot0) / step - shift) + 1
            for j in range(jmin, jmax + 1):
                if c == NC - 1 and j >= placed:
                    continue
                cx = slot0 + step * (j + shift) - sc
                fresh = 1.0 + (0.55 * max(0.0, 1 - ((ph - (j - 37 * i) - U_PLACE) / 1.2)) if c == NC - 1 and j >= placed - 2 else 0)
                brick_rect(d, i, cx, cy, brick_col(j * 7 + c * 131 + i * 977), 0.8 * fresh)
        # pallet + pile (moves with the man)
        px = OX + PILE_X * K
        y1 = ROW_TOP[i] + GROUND_IN; y0 = y1 - PALLET_H * K
        pw = BL * K * 0.62
        d.rectangle([(px - pw) * S, y0 * S, (px + pw) * S, y1 * S], fill=(70, 48, 30))
        m.rectangle([(px - pw) * S, y0 * S, (px + pw) * S, y1 * S], fill=255)
        has_top = (i == 0 and abs(ph - PH_STOP) < 1e-6) or not (U_GRAB <= u < 0.92)
        nb = PILE_N if has_top else PILE_N - 1
        for b in range(nb):
            cy = -PALLET_H - b * BH - BH / 2
            xx0 = px - BL * K / 2; xx1 = px + BL * K / 2
            yy0 = ROW_TOP[i] + GROUND_IN + (cy - BH / 2) * K
            d.rectangle([xx0 * S, yy0 * S, xx1 * S, (yy0 + BH * K) * S], fill=(14, 10, 8))
            m.rectangle([xx0 * S, yy0 * S, xx1 * S, (yy0 + BH * K) * S], fill=255)
            brick_rect(d, i, px, cy, brick_col(5000 + b + i * 11), 1.25)
        # brick in hands
        if bricks[i] is not None:
            bx, by = to_d(i, bricks[i])
            xx0 = bx - BL * K / 2; yy0 = by - BH * K / 2
            d.rectangle([xx0 * S, yy0 * S, (xx0 + BL * K) * S, (yy0 + BH * K) * S], fill=(14, 10, 8))
            m.rectangle([xx0 * S, yy0 * S, (xx0 + BL * K) * S, (yy0 + BH * K) * S], fill=255)
            brick_rect(d, i, bx, bricks[i][1], brick_col(n * 7 + (NC - 1) * 131 + i * 977), 1.35)
    rgb = np.asarray(lay).astype(np.float32) * np.clip(LIGHT, 0, 1.6)[..., None]
    return rgb, np.asarray(msk).astype(np.float32)[..., None] / 255.0

# ---------------------------------------------------------------- drawing
def draw_man(d, i, p, k):
    w = int(LW * K * k)
    def dot(c, ww):
        d.ellipse([c[0] * k - ww / 2, c[1] * k - ww / 2, c[0] * k + ww / 2, c[1] * k + ww / 2], fill=255)
    q = {n: to_d(i, v) for n, v in p.items()}
    def ln(a, b):
        d.line([(a[0] * k, a[1] * k), (b[0] * k, b[1] * k)], fill=255, width=w)
        dot(a, w); dot(b, w)
    ln(q["hip"], q["kr"]); ln(q["kr"], q["fr"])
    ln(q["sh"], q["er"]); ln(q["er"], q["hr"])
    ln(q["neck"], q["hip"])
    ln(q["hip"], q["kl"]); ln(q["kl"], q["fl"])
    ln(q["sh"], q["el"]); ln(q["el"], q["hl"])
    hx, hy = q["head"]; r = HEAD_R * K * k
    d.ellipse([hx * k - r, hy * k - r, hx * k + r, hy * k + r], fill=255)

def text_c(d, xy, txt, f, fill, stroke=0):
    d.text(xy, txt, font=f, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=(0, 0, 0))

def fmt(n):
    return f"{int(n):,}"

def multi(d, y, parts, f, stroke=0):
    """centered line made of (text, colour) parts."""
    tot = sum(d.textlength(a, font=f) for a, _ in parts)
    x = W / 2 - tot / 2
    for a, c in parts:
        d.text((x, y), a, font=f, fill=c, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
        x += d.textlength(a, font=f)

def frame(t):
    s, lab, poses, counts, glow, phs, bricks, phones = state(t)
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
    rgb, a_w = draw_world(t, phs, bricks)
    out = (out * (1 - a_w) + rgb * a_w).astype(np.int16)
    k = S * SS
    m_all = Image.new("L", (W * SS, H * SS), 0)
    m_obs = Image.new("L", (W * SS, H * SS), 0)
    da, do = ImageDraw.Draw(m_all), ImageDraw.Draw(m_obs)
    for i, p in enumerate(poses):
        draw_man(da, i, p, k)
        if i == 2:
            draw_man(do, i, p, k)
    m = np.asarray(m_all.reduce(SS)).astype(np.int16)
    small = m_obs.reduce(SS * 4).filter(ImageFilter.GaussianBlur(5 * S + 2))
    g = np.asarray(small.resize((W, H), Image.BILINEAR)).astype(np.float32) / 255.0
    pulse = 0.85 + 0.15 * math.sin(t * 4.0)
    gi = np.clip(g * 2.6 * glow * pulse, 0, 1)
    out = out + (gi[..., None] * np.array([255, 25, 20])).astype(np.int16)
    out = np.clip(out, 0, 255)
    a = m[..., None] / 255.0
    out = (out * (1 - a) + np.array(WHITE) * a)
    # phone glow (blue light on the face)
    for i, ph_ in enumerate(phones):
        if ph_ is None:
            continue
        px, py = to_d(i, ph_)
        R = 70
        ys, ye = int((py - R) * S), int((py + R) * S)
        xs, xe = int((px - R) * S), int((px + R) * S)
        gy, gx = YY[ys:ye, xs:xe] / S - py, XX[ys:ye, xs:xe] / S - px
        gl = np.exp(-(gx * gx + gy * gy) / (2 * 26.0 ** 2)) * (0.85 + 0.15 * math.sin(t * 9))
        out[ys:ye, xs:xe] += gl[..., None] * np.array([40, 75, 140])
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i, ph_ in enumerate(phones):
        if ph_ is None:
            continue
        px, py = to_d(i, ph_)
        d.rounded_rectangle([(px - 7) * S, (py - 12) * S, (px + 7) * S, (py + 12) * S], radius=max(1, int(3 * S)),
                            fill=(180, 210, 255), outline=(20, 20, 30), width=max(1, int(2 * S)))
    quit_ = lab != "DAY 1" or t > T_STOP
    for i in range(3):                      # row name tags with their number
        col = RED if i == 2 else ((110, 110, 110) if (i == 0 and quit_) else (225, 225, 225))
        x = (RX0 + 22) * S; y = (ROW_TOP[i] + 34) * S
        d.text((x, y), f"{i + 1}", font=F_ROW, fill=YELLOW, anchor="lm")
        d.text((x + d.textlength("1", font=F_ROW) + 12 * S, y), NAMES[i], font=F_ROW, fill=col, anchor="lm")
    # HUD
    text_c(d, (W / 2, 128 * S), lab, F_DAY, WHITE)
    text_c(d, (W / 2, 232 * S), UNIT, F_UNIT, (120, 120, 120))
    for i in range(3):
        col = RED if i == 2 else WHITE
        if i == 0 and quit_:
            col = (120, 120, 120)          # frozen counter goes grey
        text_c(d, (LANES[i] * S, 300 * S), str(i + 1), F_IDX, YELLOW)
        text_c(d, (LANES[i] * S, 372 * S), NAMES[i], F_LBL, RED if i == 2 else (200, 200, 200))
        text_c(d, (LANES[i] * S, 452 * S), fmt(counts[i]), F_NUM, col)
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
    if t >= Q_T0:                           # final question + one-tap comment prompt
        k2 = min(1, (t - Q_T0) / 0.4)
        arr = np.asarray(img).astype(np.float32) * (1 - 0.8 * k2)
        img = Image.fromarray(arr.astype(np.uint8))
        d = ImageDraw.Draw(img)
        wc = (int(245 * k2),) * 3
        yc = tuple(int(v * k2) for v in YELLOW)
        rc = (int(255 * k2), int(40 * k2), int(40 * k2))
        text_c(d, (W / 2, 720 * S), "WHICH ONE", F_Q, wc)
        multi(d, 880 * S, [("ARE ", wc), ("YOU?", rc)], F_Q)
        text_c(d, (W / 2, 1075 * S), "COMMENT", F_C, wc)
        multi(d, 1225 * S, [("1", yc), (", ", wc), ("2", yc), (" OR ", wc), ("3", yc)], F_C2)
    return img

def preview():
    ts = [0.0, 2.6, 3.9, 6.0, 10.0, 18.0, 25.0, 29.5]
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
