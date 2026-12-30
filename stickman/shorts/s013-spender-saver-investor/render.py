#!/usr/bin/env python3
"""Spender vs Saver vs Investor: 365 Days Stacking One Coin Tower.
Three stacked rows (side view). Each stickman stands between his coin tower and an open chest full of gold
coins: he bends to the chest, lifts one coin, lays it flat on top of his tower and taps it down. Behind him
stand the towers he already finished (none on day 1, more and taller each segment, most for Investor).
Spender slows down, stops at ~3.4 s, sits down on the floor and just flips a coin in the air;
Saver keeps stacking, slower each time; Investor never stops, gets faster, red glow growing.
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
NAMES = ["SPENDER", "SAVER", "INVESTOR"]
UNIT = "COINS STACKED"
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
CD, CT = 104.0, 20.0      # coin diameter / thickness (man units)
TOWER_X = 112.0            # his tower (in front of him)
CHEST_X = 252.0           # open chest of coins
CHEST_W, CHEST_H = 128.0, 118.0
PILE_TOP = (CHEST_X - 22, -CHEST_H - 30.0)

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
# coins stacked at segment start, cadence (coins/s), phase at t0, coins already in the current tower
DAYS = {
    "DAY 1":   dict(start=[5, 6, 8],             cad=[0.85, 0.9, 1.1],  off=[0.62, 0.15, 0.45], tower=[5, 6, 8]),
    "DAY 30":  dict(start=[None, 4870, 9640],    cad=[None, 0.9, 1.3],  off=[0, 0.5, 0.1],      tower=[None, 7, 6]),
    "DAY 100": dict(start=[None, 15820, 41270],  cad=[None, 0.75, 1.45], off=[0, 0.2, 0.6],     tower=[None, 9, 5]),
    "DAY 365": dict(start=[None, 51390, 176480], cad=[None, 0.62, 1.6], off=[0, 0.85, 0.3],     tower=[None, 8, 6]),
}
# finished towers standing behind each man per segment: (count, min coins, max coins)
DONE = {"DAY 1": [(0, 0, 0)] * 3,
        "DAY 30": [(0, 0, 0), (2, 6, 11), (4, 9, 16)],
        "DAY 100": [(0, 0, 0), (4, 8, 14), (8, 13, 21)],
        "DAY 365": [(0, 0, 0), (6, 9, 16), (13, 16, 24)]}
T_SLOW, T_STOP = 2.2, 3.4     # Spender slows down, then stops (day 1)
T_DROP = 3.8                  # arms down
T_SIT0, T_SIT1 = 3.9, 4.9     # sits down on the floor
FLIP = 1.15                   # coin-flip period while sitting
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cI deserve a treat\u2026\u201d", 4.4, 6.85),
    "DAY 30":  (1, "\u201cCoin by coin.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cSaving isn't growing.\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cMAKE MONEY WORK.\u201d", 24.3, 27.7),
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

READY = (60.0, -262.0)
U_GRAB, U_PLACE = 0.30, 0.68

def keys(ncoins):
    """keyframes (u, hand centre, lean deg, hip drop) for laying coin number ncoins+1 on a tower of ncoins"""
    sy = -(ncoins * CT) - CT / 2
    h = -sy
    l = min(1.0, max(0.0, (300 - h) / 190))
    ln, dr = 12 + 44 * l, 4 + 36 * l
    slot = (TOWER_X, sy)
    return [(0.00, READY, 8, 0), (0.26, PILE_TOP, 58, 32), (0.34, PILE_TOP, 58, 32),
            (0.56, (slot[0] + 8, slot[1] - 30), ln, dr), (0.68, slot, ln + 2, dr), (0.78, (slot[0], slot[1] + 2), ln + 2, dr),
            (1.00, READY, 8, 0)]

def body(lean, drop, hx=0.0):
    hip = (hx - 0.4 * drop, -196.0 + drop)
    r = math.radians(lean)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO)
    head = (neck[0] + math.sin(r) * 50 + 8, neck[1] - 56 + 10 * math.sin(r))
    sh = (neck[0], neck[1] + 12)
    return hip, neck, head, sh

def legs(hip, fl=(-30.0, 0.0), fr=(42.0, 0.0)):
    return dict(kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)

def lay_pose(ph, ncoins):
    """one coin per cycle onto a tower of ncoins. returns pose, coin-in-hands centre (or None), u"""
    n = math.floor(ph); u = ph - n
    ks = keys(ncoins)
    for (u0, c0, l0, d0), (u1, c1, l1, d1) in zip(ks, ks[1:]):
        if u0 <= u <= u1:
            k = ease((u - u0) / (u1 - u0))
            c = (c0[0] + (c1[0] - c0[0]) * k, c0[1] + (c1[1] - c0[1]) * k)
            lean = l0 + (l1 - l0) * k; drop = d0 + (d1 - d0) * k
            break
    hip, neck, head, sh = body(lean, drop)
    hl = (c[0] + 30, c[1] + 2); hr = (c[0] - 30, c[1] + 4)
    p = dict(head=head, neck=neck, hip=hip, sh=sh,
             el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr, **legs(hip))
    coin = c if U_GRAB <= u < U_PLACE else None
    return p, coin, u

def stand_pose():
    hip, neck, head, sh = body(6, 0)
    hl = (sh[0] + 22, sh[1] + 150); hr = (sh[0] - 4, sh[1] + 152)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
                **legs(hip))

SIT_HIP = (-120.0, -34.0)
def sit_pose(flip_u):
    """sitting on the floor behind his small tower, knees up, leaning back on the left hand,
    right hand flicks a coin up (flip_u 0..1 = one flip)"""
    hip = SIT_HIP
    r = math.radians(-12)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO)
    sh = (neck[0], neck[1] + 12)
    hand = (-58.0, -150.0)
    kick = 14 * max(0.0, 1 - flip_u / 0.12) if flip_u < 0.12 else -10 * max(0.0, (flip_u - 0.85) / 0.15)
    hr = (hand[0], hand[1] - kick)
    hl = (hip[0] - 70, -6.0)
    look = 1 - abs(2 * flip_u - 1) if flip_u < 1 else 0
    head = (neck[0] + 26 + 6 * look, neck[1] - 50 - 6 * look)
    fl, fr = (-10.0, 0.0), (6.0, 0.0)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
                **legs(hip, fl, fr))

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

def placed(lab, i, ph):
    return math.floor(ph - U_PLACE) - math.floor(DAYS[lab]["off"][i] - U_PLACE)

QUIT_N = DAYS["DAY 1"]["start"][0] + placed("DAY 1", 0, PH_STOP)
QUIT_TOWER = DAYS["DAY 1"]["tower"][0] + placed("DAY 1", 0, PH_STOP)

def flip_coin(t):
    """flipping coin above the sitting Spender's hand: (centre man units, spin 0..1)"""
    u = (t % FLIP) / FLIP
    hx, hy = -58.0, -150.0 - 18
    if u < 0.12 or u > 0.9:
        return (hx, hy), 0.0, u
    v = (u - 0.12) / 0.78
    return (hx + 4 * math.sin(math.pi * v), hy - 175 * 4 * v * (1 - v)), v * 5, u

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow, towers[3], coins[3] (in-hand centre), flips[3]"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None, None, None, None
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts, towers, coins, flips = [], [], [], [], []
    for i in range(3):
        if i == 0:
            fl = None
            if lab == "DAY 1" and dt < T_STOP:
                ph = quit_phase(dt)
                n = math.floor(ph)
                tw = d["tower"][0] + placed(lab, 0, ph)
                p, c, _ = lay_pose(ph, d["tower"][0] + n - 1 - math.floor(d["off"][0] - U_PLACE))
                cnt = d["start"][0] + placed(lab, 0, ph)
            elif lab == "DAY 1" and dt < T_SIT0:
                base, _, _ = lay_pose(PH_STOP, QUIT_TOWER - 1)
                p = lerp_pose(base, stand_pose(), ease((dt - T_STOP) / (T_DROP - T_STOP)))
                c = None; tw = QUIT_TOWER; cnt = QUIT_N
            else:
                k = ease((dt - T_SIT0) / (T_SIT1 - T_SIT0)) if lab == "DAY 1" else 1.0
                fc, spin, fu = flip_coin(t - (t0 + T_SIT1 if lab == "DAY 1" else t0))
                fu = fu if k >= 1 else 0.0
                p = lerp_pose(stand_pose(), sit_pose(fu), k)
                c = None; tw = QUIT_TOWER; cnt = QUIT_N
                if k >= 1:
                    fl = (fc, spin)
            poses.append(p); coins.append(c); towers.append(tw); counts.append(cnt); flips.append(fl)
            continue
        ph = d["off"][i] + d["cad"][i] * dt
        n = math.floor(ph)
        p, c, _ = lay_pose(ph, d["tower"][i] + n - 1 - math.floor(d["off"][i] - U_PLACE))
        poses.append(p); coins.append(c); flips.append(None)
        towers.append(d["tower"][i] + placed(lab, i, ph))
        counts.append(d["start"][i] + placed(lab, i, ph))
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow, towers, coins, flips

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
        row += floor[..., None] * np.array([10, 8, 4], np.float32)
        lt = np.zeros((H, W), np.float32)
        for cx, rx, amp in LIGHTS:
            dx = (XX - cx * S) / (rx * S); dy = (YY - (top + ROW_H + 40) * S) / (330 * S)
            g = np.exp(-(dx * dx + dy * dy) * 1.4)
            row += g[..., None] * np.array([100, 70, 26], np.float32) * amp * 0.8
            lt += g * amp
        light = np.where(inrow, 0.30 + 1.0 * lt, light)
        base = np.where(inrow[..., None], row, base)
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)
    base *= vig[..., None]
    light *= vig
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i in range(3):
        y = (ROW_TOP[i] + GROUND_IN) * S
        d.line([(RX0 + 2) * S, y, (RX1 - 2) * S, y], fill=(52, 44, 30), width=max(1, int(3 * S)))
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16), light

BG, LIGHT = make_bg()
rng = np.random.default_rng(13)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(20)]
SHADE = rng.uniform(0.85, 1.1, 4096)
GOLD = (232, 176, 46)
EDGE = (120, 78, 14)

def done_towers():
    """x positions (design px) and coin counts of the finished towers behind each man, per segment"""
    out = {}
    slots = [x for x in range(70, 1030, 50) if not (OX - 95 <= x <= OX + 170)]
    for lab, rows in DONE.items():
        out[lab] = []
        for i, (n, lo, hi) in enumerate(rows):
            r = np.random.default_rng(100 + i * 7 + len(lab))
            xs = sorted(r.choice(slots, size=n, replace=False).tolist()) if n else []
            out[lab].append([(x, int(r.integers(lo, hi + 1))) for x in xs])
    return out

DONE_T = done_towers()

def coin_rect(d, m, cx, y_bot, gain, key, w=CD):
    """one coin seen edge-on, sitting on y_bot (design px), centred on cx (design px)."""
    hw = w * K / 2; th = CT * K
    s = SHADE[key % 4096] * gain
    col = tuple(min(255, int(v * s)) for v in GOLD)
    ed = tuple(min(255, int(v * s)) for v in EDGE)
    x0, x1, y0, y1 = cx - hw, cx + hw, y_bot - th, y_bot
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=max(1, int(3 * S)), fill=col, outline=ed, width=max(1, int(1.6 * S)))
    d.line([(x0 + 3) * S, (y0 + 2.2) * S, (x1 - 3) * S, (y0 + 2.2) * S], fill=tuple(min(255, int(v * 1.35)) for v in col), width=max(1, int(1.4 * S)))
    m.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=max(1, int(3 * S)), fill=255)

def tower(d, m, i, cx, n, gain, key):
    yb = ROW_TOP[i] + GROUND_IN
    ymin = ROW_TOP[i] + 62
    for c in range(n):
        y = yb - c * CT * K
        if y - CT * K < ymin:
            break
        jit = 1.2 * math.sin(c * 2.3 + key)
        coin_rect(d, m, cx + jit, y, gain, key * 31 + c)

def draw_world(t, lab, towers, coins, flips):
    """finished towers, the chest of coins, his own tower and the coin in his hands.
    returns (rgb layer, alpha mask) to be lit by LIGHT."""
    lay = Image.new("RGB", (W, H), (0, 0, 0))
    msk = Image.new("L", (W, H), 0)
    d, m = ImageDraw.Draw(lay), ImageDraw.Draw(msk)
    for i in range(3):
        for j, (x, n) in enumerate(DONE_T[lab][i]):
            tower(d, m, i, x, n, 0.62, 500 + j * 13 + i * 7)
        # the open chest, heaped with coins
        cx = OX + CHEST_X * K
        y1 = ROW_TOP[i] + GROUND_IN; y0 = y1 - CHEST_H * K
        hw = CHEST_W * K / 2
        hp = [((cx - hw + 4) * S, (y0 + 2) * S)]
        for k_ in range(13):
            a = k_ / 12
            hp.append(((cx - hw + 4 + a * (2 * hw - 8)) * S, (y0 - 30 * K * math.sin(math.pi * a) ** 0.7 - 2) * S))
        hp.append(((cx + hw - 4) * S, (y0 + 2) * S))
        d.polygon(hp, fill=(205, 150, 36)); m.polygon(hp, fill=255)
        for k_ in range(9):
            a = (k_ + 0.5) / 9
            gx = cx - hw + 8 + a * (2 * hw - 16)
            gy = y0 - 22 * K * math.sin(math.pi * a) ** 0.7 + 3 * math.sin(k_ * 1.7)
            d.ellipse([(gx - 7) * S, (gy - 3) * S, (gx + 7) * S, (gy + 3) * S], fill=(250, 210, 90))
        d.rectangle([(cx - hw) * S, y0 * S, (cx + hw) * S, y1 * S], fill=(84, 52, 26), outline=(40, 24, 12), width=max(1, int(2 * S)))
        d.rectangle([(cx - hw) * S, (y0 + 10 * K) * S, (cx + hw) * S, (y0 + 18 * K) * S], fill=(150, 112, 50))
        d.rectangle([(cx - 5) * S, (y0 + 24 * K) * S, (cx + 5) * S, (y0 + 44 * K) * S], fill=(170, 130, 60))
        m.rectangle([(cx - hw) * S, y0 * S, (cx + hw) * S, y1 * S], fill=255)
        # his own tower
        fresh = 1.0
        tower(d, m, i, OX + TOWER_X * K, towers[i], 1.15, 900 + i)
        if coins[i] is not None:
            bx, by = to_d(i, coins[i])
            coin_rect(d, m, bx, by + CT * K / 2, 1.3, 7 + i)
        if flips[i] is not None:
            (fx, fy), spin = flips[i]
            bx, by = to_d(i, (fx, fy))
            wv = abs(math.cos(spin * math.pi))
            hw2 = max(2.0, CD * K * 0.42 * wv); hh = CD * K * 0.42
            col = (255, 236, 120) if math.cos(spin * math.pi) > 0 else (235, 185, 60)
            d.ellipse([(bx - hw2) * S, (by - hh) * S, (bx + hw2) * S, (by + hh) * S], fill=col, outline=EDGE, width=max(1, int(1.6 * S)))
            m.ellipse([(bx - hw2) * S, (by - hh) * S, (bx + hw2) * S, (by + hh) * S], fill=255)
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
    s, lab, poses, counts, glow, towers, coins, flips = state(t)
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
    rgb, a_w = draw_world(t, lab, towers, coins, flips)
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
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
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
