#!/usr/bin/env python3
"""Excuses vs Effort vs Sacrifice: 365 Days Pushing One Boulder.
Three stacked rows of the same slope; each row is a camera following its pusher, the ground
(pebbles, distance poles) scrolls downhill while feet stay planted and the boulder rolls.
Stickman Short renderer (Pillow + numpy -> ffmpeg).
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
F_NUM = font(F_ANTON, 92)
F_CARD = font(F_ANTON, 120)
F_THOUGHT = font(F_ITAL, 54)
F_Q = font(F_ANTON, 150)
F_ROW = font(F_ANTON, 40)
F_UNIT = font(F_ANTON, 34)

WHITE = (245, 245, 245)
RED = (255, 40, 40)
NAMES = ["EXCUSES", "EFFORT", "SACRIFICE"]
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [500, 868, 1236]
ROW_H = 352
RX0, RX1 = 30, 1050
OX = 380                  # man origin (design x) in each row
OY_IN = 300               # man origin y inside the row
K = 0.52                  # man units -> design px
LW = 26                   # line width in man units (~14 design px)
HEAD_R = 40

ANG = math.radians(16)
TN, SN, CS = math.tan(ANG), math.sin(ANG), math.cos(ANG)
PPM = 130.0               # man units along the slope per meter
DUTY = 0.62
STRIDE = 140.0            # horizontal foot travel during stance
CYC = STRIDE / (DUTY * CS)  # slope distance per leg cycle
HX, HH = -60.0, 170.0     # hip x and hip height above ground
ALPHA = math.radians(40)  # body lean from vertical
R = 190.0                 # boulder radius (man units)

def gy(x):                # ground height in man space (y down, uphill to the right)
    return -x * TN

def to_d(i, p):
    return (OX + p[0] * K, ROW_TOP[i] + OY_IN + p[1] * K)

# boulder rest position, solved once from the base pose so the hands reach it
_hip0 = (HX, gy(HX) - HH)
_neck0 = (_hip0[0] + 205 * math.sin(ALPHA), _hip0[1] - 205 * math.cos(ALPHA))
BCX = _neck0[0] + 165 + R * math.cos(math.radians(12))
BC = (BCX, gy(BCX) - R / CS)
def on_boulder(deg, c=BC):
    a = math.radians(deg)
    return (c[0] - R * math.cos(a), c[1] + R * math.sin(a))
HAND1, HAND2 = on_boulder(14), on_boulder(2)

# ---------------------------------------------------------------- timeline
SEG = [
    ("day", 0.0, 12.0, "DAY 1"),
    ("card", 12.0, 13.5, "30 DAYS LATER"),
    ("day", 13.5, 21.5, "DAY 30"),
    ("card", 21.5, 23.0, "100 DAYS LATER"),
    ("day", 23.0, 31.0, "DAY 100"),
    ("card", 31.0, 32.5, "365 DAYS LATER"),
    ("day", 32.5, 39.5, "DAY 365"),
    ("q", 39.5, 43.0, ""),
]
DUR = SEG[-1][2]
# meters pushed: start of each day segment and meters/second while on screen (None = quit)
DAYS = {
    "DAY 1":   dict(start=[0, 0, 0],            rate=[0.6, 0.8, 1.15]),
    "DAY 30":  dict(start=[4, 1650, 5200],      rate=[None, 0.7, 1.4]),
    "DAY 100": dict(start=[4, 5400, 24800],     rate=[None, 0.5, 1.6]),
    "DAY 365": dict(start=[4, 17900, 98600],    rate=[None, 0.35, 1.85]),
}
TIRED = {"DAY 1": 0.0, "DAY 30": 0.2, "DAY 100": 0.6, "DAY 365": 1.0}   # effort leans more
STRAIN = 7.0              # excuses stops making progress
DROP = 7.8                # ...and lets go; the boulder rolls back down
THOUGHTS = {
    "DAY 1":   (0, "\u201cIt's too heavy anyway.\u201d", 8.6, 11.8),
    "DAY 30":  (1, "\u201cPush. Breathe. Push.\u201d", 15.5, 20.8),
    "DAY 100": (1, "\u201cWhy is it so heavy...\u201d", 25.0, 30.4),
    "DAY 365": (2, "\u201cGIVE ME A BIGGER ONE.\u201d", 34.5, 39.4),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses
def ik(a, b, l1, l2, out):
    sx, sy = a; hx, hy = b
    dx, dy = hx - sx, hy - sy
    d = math.hypot(dx, dy)
    d = max(1e-3, min(d, l1 + l2 - 0.01))
    aa = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - aa * aa))
    ux, uy = dx / d, dy / d
    mx, my = sx + ux * aa, sy + uy * aa
    return (mx - uy * h * out, my + ux * h * out)

def joint(a, b, l1, l2, prefer):
    """pick the IK solution whose joint lies most along 'prefer' (dx, dy)."""
    j1, j2 = ik(a, b, l1, l2, 1), ik(a, b, l1, l2, -1)
    def score(j):
        return (j[0] - (a[0] + b[0]) / 2) * prefer[0] + (j[1] - (a[1] + b[1]) / 2) * prefer[1]
    return j1 if score(j1) >= score(j2) else j2

def push_pose(dist, t, tired=0.0, shake=0.0):
    """dist: slope distance pushed (man units) -> leaning push with a real walk cycle."""
    cyc = dist / CYC
    sway = 7 * math.sin(4 * math.pi * cyc) + shake * 6 * math.sin(t * 40)
    bob = 5 * math.cos(4 * math.pi * cyc) + 2 * math.sin(t * 2.2)
    al = ALPHA + math.radians(7) * tired
    hip = (HX + sway, gy(HX + sway) - HH + bob + 10 * tired)
    neck = (hip[0] + 205 * math.sin(al), hip[1] - 205 * math.cos(al))
    head = (neck[0] + 60 * math.sin(al) + 4, neck[1] - 60 * math.cos(al))
    el = joint(neck, HAND1, 95, 95, (0, 1))
    er = joint(neck, HAND2, 95, 95, (0, 1))
    feet, knees = [], []
    for j in range(2):
        q = (cyc + 0.5 * j) % 1.0
        if q < DUTY:
            off, lift = 55 - STRIDE * (q / DUTY), 0.0
        else:
            u = (q - DUTY) / (1 - DUTY)
            off, lift = 55 - STRIDE + STRIDE * ease(u), 42 * math.sin(math.pi * u)
        fx = HX + off
        f = (fx, gy(fx) - lift - 6)
        feet.append(f)
        knees.append(joint(hip, f, 105, 108, (1, -0.3)))
    return dict(head=head, neck=neck, hip=hip, el=el, hl=HAND1, er=er, hr=HAND2,
                kl=knees[0], fl=feet[0], kr=knees[1], fr=feet[1])

def sit_pose(breath=0.0, slump=1.0):
    """sits on the slope leaning back on his hands, legs stretched out: relaxing."""
    x0 = 10
    hip = (x0, gy(x0) - 26)
    lean = 62 * slump
    neck = (x0 - lean, hip[1] - 168 + breath * 4 + 10 * (slump - 1))
    head = (neck[0] - 14 * slump, neck[1] - 56)
    hl = (x0 - 150, gy(x0 - 150) - 6); hr = (x0 - 128, gy(x0 - 128) - 6)
    el = (neck[0] - 58, neck[1] + 84); er = (neck[0] - 42, neck[1] + 92)
    kl = (x0 + 80, gy(x0 + 80) - 105); fl = (x0 + 165, gy(x0 + 165) - 8)
    kr = (x0 + 104, gy(x0 + 104) - 22); fr = (x0 + 210, gy(x0 + 210) - 6)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def lerp_pose(a, b, k):
    return {n: (a[n][0] + (b[n][0] - a[n][0]) * k, a[n][1] + (b[n][1] - a[n][1]) * k) for n in a}

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, per-row dicts (pose, dist, boulder offset or None, rot), counts, glow"""
    s = seg_at(t)
    if s[0] == "day":
        lab, t0 = s[3], s[1]
    elif s[0] == "q":
        lab, t0 = "DAY 365", 32.5
        t = 39.4999
    else:
        return s, None, None, None
    d = DAYS[lab]
    dt = t - t0
    rows, counts = [], []
    for i in range(3):
        r = d["rate"][i]
        if lab == "DAY 1" and i == 0:
            # gets slower, strains in place, then lets go
            mt = min(dt, STRAIN)
            m = r * (mt - 0.25 * mt * mt / STRAIN)
            counts.append(int(m))
            dist = m * PPM
            if t < DROP:
                sh = 1.0 if t > STRAIN else 0.0
                rows.append(dict(pose=push_pose(dist, t, 0.6 * dt / STRAIN, sh), dist=dist, boff=0.0,
                                 rot=dist / R))
            else:
                tb = t - DROP
                back = 0.5 * 1100 * tb * tb              # boulder rolls back downhill
                k = ease(tb / 0.55)
                pose = lerp_pose(push_pose(dist, DROP, 0.6), sit_pose(), k)
                rows.append(dict(pose=pose, dist=dist, boff=-back if back < 2600 else None,
                                 rot=(dist - back) / R))
            continue
        if r is None:
            counts.append(d["start"][i])
            rows.append(dict(pose=sit_pose(math.sin(t * 2.0), 1.0 + 0.2 * (lab == "DAY 365")),
                             dist=d["start"][i] * PPM, boff=None, rot=0.0))
            continue
        m = d["start"][i] + r * dt
        counts.append(int(m))
        dist = m * PPM
        tired = TIRED[lab] if i == 1 else 0.0
        rows.append(dict(pose=push_pose(dist, t, tired), dist=dist, boff=0.0, rot=dist / R))
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 8)) / 4
    return s, rows, counts, glow

# ---------------------------------------------------------------- static layers
def rowslice(i):
    return (slice(int(ROW_TOP[i] * S), int((ROW_TOP[i] + ROW_H) * S)), slice(int(RX0 * S), int(RX1 * S)))

def make_bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.zeros((H, W, 3), np.float32) + np.array([9, 9, 11], np.float32)
    mask = np.zeros((H, W), bool)
    for i in range(3):
        top = ROW_TOP[i]
        y0, y1 = int(top * S), int((top + ROW_H) * S)
        x0, x1 = int(RX0 * S), int(RX1 * S)
        mask[y0:y1, x0:x1] = True
        # slope fill: below the ground line inside the row
        gx = (xx - OX * S) / (K * S)
        gline = (top + OY_IN) * S + gy(gx) * K * S
        depth = np.clip((yy - gline) / (260 * S), 0, 1)
        inrow = (yy >= y0) & (yy < y1) & (xx >= x0) & (xx < x1)
        rock = (yy > gline) & inrow
        col = np.array([46, 32, 22], np.float32)[None, None, :] * (1 - 0.55 * depth[..., None])
        base = np.where(rock[..., None], col, base)
        # warm spotlight from below on the pusher
        cx, cy = (OX + 60) * S, (top + ROW_H + 40) * S
        dx = (xx - cx) / (330 * S); dy = (yy - cy) / (330 * S)
        g = np.exp(-(dx * dx + dy * dy) * 1.4) * inrow
        base += g[..., None] * np.array([95, 60, 28], np.float32)
        cx2 = (OX + 380) * S
        dx = (xx - cx2) / (260 * S)
        g = np.exp(-(dx * dx + dy * dy) * 1.6) * inrow
        base += g[..., None] * np.array([55, 34, 16], np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)
    base *= vig[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    arr = np.asarray(img).astype(np.int16).copy()
    for i in range(3):
        im2 = img.copy(); d = ImageDraw.Draw(im2)
        a = to_d(i, (-1200, gy(-1200))); b = to_d(i, (1500, gy(1500)))
        d.line([(a[0] * S, a[1] * S), (b[0] * S, b[1] * S)], fill=(150, 112, 74), width=max(2, int(6 * S)))
        ys = rowslice(i)
        arr[ys] = np.asarray(im2).astype(np.int16)[ys]
    out = np.where(mask[..., None], arr, np.int16(0) + (base * 0).astype(np.int16) + np.array([6, 6, 8], np.int16))
    # thin frame around each row
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i in range(3):
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 32, 28), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16), mask

BG, ROWMASK = make_bg()
rng = np.random.default_rng(7)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(28)]
PER = 2700.0
PEBBLES = [[(rng.uniform(0, PER), rng.uniform(10, 300), rng.uniform(7, 24), rng.uniform(0.6, 1.4)) for _ in range(46)]
           for _ in range(3)]
POLE = 5 * PPM            # a marker pole every 5 m along the slope

# ---------------------------------------------------------------- drawing
def draw_ground(d, i, dist):
    k = K * S
    shift = dist * CS
    for (p0, dep, sz, sh) in PEBBLES[i]:
        px = (p0 - shift) % PER - 1000
        py = gy(px) + dep
        x, y = to_d(i, (px, py))
        c = int(58 + 30 * (1 - dep / 300))
        d.ellipse([x * S - sz * sh * k, y * S - sz * k * 0.7, x * S + sz * sh * k, y * S + sz * k * 0.7],
                  fill=(c, int(c * 0.72), int(c * 0.5)))
    ph = (shift / CS) % POLE
    for n in range(-3, 5):
        s_ = n * POLE - ph
        px = s_ * CS
        if not -900 < px < 1400:
            continue
        a = to_d(i, (px, gy(px))); b = to_d(i, (px, gy(px) - 120))
        d.line([(a[0] * S, a[1] * S), (b[0] * S, b[1] * S)], fill=(130, 110, 88), width=max(2, int(5 * S)))
        d.polygon([(b[0] * S, b[1] * S), (b[0] * S + 26 * S, b[1] * S + 9 * S), (b[0] * S, b[1] * S + 18 * S)],
                  fill=(150, 70, 40))

def draw_boulder(d, i, boff, rot):
    c = (BC[0] + boff * CS, BC[1] - gy(BC[0]) + gy(BC[0] + boff * CS))
    x, y = to_d(i, c)
    r = R * K
    X, Y, rr = x * S, y * S, r * S
    d.ellipse([X - rr, Y - rr, X + rr, Y + rr], fill=(74, 69, 64), outline=(118, 110, 100), width=max(2, int(5 * S)))
    d.ellipse([X - rr * 0.75, Y - rr * 0.85, X + rr * 0.35, Y - rr * 0.05], fill=(86, 80, 74))
    for j, (a0, r0, r1) in enumerate([(0.3, 0.2, 0.8), (2.4, 0.35, 0.9), (4.2, 0.1, 0.65), (5.3, 0.5, 0.85)]):
        a = a0 + rot
        p = [(X + math.cos(a + q * 0.25) * rr * (r0 + (r1 - r0) * q), Y + math.sin(a + q * 0.25) * rr * (r0 + (r1 - r0) * q))
             for q in (0, 0.5, 1)]
        d.line(p, fill=(44, 41, 38), width=max(2, int(5 * S)))

def draw_man(d, i, p, k):
    w = int(LW * K * k)
    def P(q):
        x, y = to_d(i, q)
        return x * k, y * k
    def ln(a, b):
        A, B = P(a), P(b)
        d.line([A, B], fill=255, width=w)
        for q in (A, B):
            d.ellipse([q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2], fill=255)
    ln(p["neck"], p["hip"])
    ln(p["neck"], p["el"]); ln(p["el"], p["hl"])
    ln(p["neck"], p["er"]); ln(p["er"], p["hr"])
    ln(p["hip"], p["kl"]); ln(p["kl"], p["fl"])
    ln(p["hip"], p["kr"]); ln(p["kr"], p["fr"])
    hx, hy = P(p["head"]); r = HEAD_R * K * k
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=255)

def text_c(d, xy, txt, f, fill):
    d.text(xy, txt, font=f, fill=fill, anchor="mm")

def fmt(n):
    return f"{n:,}"

def frame(t):
    s, rows, counts, glow = state(t)
    if rows is None:                       # black time-jump card
        k = (t - s[1]) / (s[2] - s[1])
        a = min(1, k / 0.25, (1 - k) / 0.25)
        img = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(img)
        c = int(245 * max(0, a))
        text_c(d, (W / 2, H / 2), s[3], F_CARD, (c, c, c))
        return img
    bgimg = Image.fromarray(BG.astype(np.uint8))
    out = BG.copy()
    for i, rw in enumerate(rows):
        img = bgimg.copy(); d = ImageDraw.Draw(img)
        draw_ground(d, i, rw["dist"])
        if rw["boff"] is not None:
            draw_boulder(d, i, rw["boff"], rw["rot"])
        ys = rowslice(i)
        out[ys] = np.asarray(img).astype(np.int16)[ys]
    for (x0, y0, sp, sz) in DUST:
        x = (x0 + 6 * math.sin(t * 0.3 + y0)) * S
        y = ((y0 - sp * t * 3) % 1920) * S
        r = max(1, int(sz * S / 2))
        yi, xi = int(y), int(x)
        out[max(0, yi - r):yi + r, max(0, xi - r):xi + r] += 22
    k = S * SS
    m_all = Image.new("L", (W * SS, H * SS), 0)
    m_obs = Image.new("L", (W * SS, H * SS), 0)
    da, do = ImageDraw.Draw(m_all), ImageDraw.Draw(m_obs)
    for i, rw in enumerate(rows):
        draw_man(da, i, rw["pose"], k)
        if i == 2:
            draw_man(do, i, rw["pose"], k)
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
    # row name tags
    for i in range(3):
        col = RED if i == 2 else ((150, 150, 150) if i == 0 else (225, 225, 225))
        d.text(((RX0 + 22) * S, (ROW_TOP[i] + 30) * S), NAMES[i], font=F_ROW, fill=col, anchor="lm")
    # HUD
    lab = s[3] if s[0] == "day" else "DAY 365"
    text_c(d, (W / 2, 160 * S), lab, F_DAY, WHITE)
    for i in range(3):
        col = RED if i == 2 else WHITE
        if i == 0 and (lab != "DAY 1" or t > DROP):
            col = (120, 120, 120)          # frozen counter goes grey
        text_c(d, (LANES[i] * S, 345 * S), NAMES[i], F_LBL, RED if i == 2 else (200, 200, 200))
        text_c(d, (LANES[i] * S, 430 * S), fmt(counts[i]), F_NUM, col)
    text_c(d, (W / 2, 280 * S), "METERS PUSHED UPHILL", F_UNIT, (120, 120, 120))
    if s[0] == "day":
        who, txt, t0, t1 = THOUGHTS[lab]
        if t0 <= t <= t1:
            a = min(1, (t - t0) / 0.3, (t1 - t) / 0.3)
            base = RED if who == 2 else WHITE
            c = tuple(int(v * a) for v in base)
            text_c(d, (W / 2, 1680 * S), txt, F_THOUGHT, c)
    if s[0] == "q":
        k2 = min(1, (t - s[1]) / 0.4)
        arr = np.asarray(img).astype(np.float32) * (1 - 0.8 * k2)
        img = Image.fromarray(arr.astype(np.uint8))
        d = ImageDraw.Draw(img)
        c = int(245 * k2)
        text_c(d, (W / 2, 880 * S), "WHICH ONE", F_Q, (c, c, c))
        l1 = d.textlength("ARE ", font=F_Q); l2 = d.textlength("YOU?", font=F_Q)
        x0 = W / 2 - (l1 + l2) / 2
        d.text((x0, 1040 * S), "ARE ", font=F_Q, fill=(c, c, c), anchor="lm")
        d.text((x0 + l1, 1040 * S), "YOU", font=F_Q, fill=(int(255 * k2), int(40 * k2), int(40 * k2)), anchor="lm")
        d.text((x0 + l1 + d.textlength("YOU", font=F_Q), 1040 * S), "?", font=F_Q, fill=(c, c, c), anchor="lm")
    return img

# ---------------------------------------------------------------- main
def preview():
    ts = [2, 7.5, 8.3, 10.5, 17, 27, 36, 41.5]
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
