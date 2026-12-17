#!/usr/bin/env python3
"""Comfort vs Effort vs Obsession: 365 Days Up One Mountain.
Three strips of the same cliff; each strip is a camera following its climber, hands/feet lock to holds.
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

WHITE = (245, 245, 245)
RED = (255, 40, 40)
NAMES = ["COMFORT", "EFFORT", "OBSESSION"]
LANES = [230, 540, 850]
FLOOR = 1420
NECK_Y = 950
PXM = 170.0                # screen px per meter = one climbing cycle
DUTY = 0.65               # part of a cycle a hand/foot stays on its hold
HALF = 143                # half strip width
LW = 14                   # line width (design px)
HEAD_R = 40

# ---------------------------------------------------------------- timeline
# segments: (kind, start, end, label)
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
# per day segment: start counts and reps/second for each character (None = not doing reps)
DAYS = {
    "DAY 1":   dict(start=[0, 0, 0],         rate=[0.40, 0.55, 0.85]),
    "DAY 30":  dict(start=[3, 214, 655],     rate=[None, 0.55, 1.05]),
    "DAY 100": dict(start=[3, 668, 2310],    rate=[None, 0.45, 1.2]),
    "DAY 365": dict(start=[3, 2146, 8840],   rate=[None, 0.33, 1.3]),
}
M_DROP = 8.6              # comfort lets go on day 1
T_TOP = 37.0              # obsession gets his hands on the summit edge
MANTLE = 1.3
EDGE0, EDGE1 = 800.0, 1368.0     # summit edge on screen: at the grab / when he stands on it
THOUGHTS = {              # (who, text, t0, t1)
    "DAY 1":   (0, "\u201cIt's nicer down here.\u201d", 9.5, 11.8),
    "DAY 30":  (1, "\u201cJust one more meter.\u201d", 16.0, 20.8),
    "DAY 100": (1, "\u201cEverything hurts...\u201d", 25.5, 30.4),
    "DAY 365": (2, "\u201cNEXT MOUNTAIN.\u201d", 37.9, 39.45),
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
def ik(sh, hand, l1=95, l2=95, out=1):
    sx, sy = sh; hx, hy = hand
    dx, dy = hx - sx, hy - sy
    d = math.hypot(dx, dy)
    d = min(d, l1 + l2 - 0.01)
    a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    ux, uy = dx / max(d, 1e-6), dy / max(d, 1e-6)
    mx, my = sx + ux * a, sy + uy * a
    return (mx - uy * h * out, my + ux * h * out)

def jit(lane, limb, n):
    """stable pseudo-random x offset of hold n"""
    v = math.sin((n % 97) * 12.9898 + limb * 78.233 + lane * 37.719) * 43758.5453
    return (v - math.floor(v) - 0.5) * 36

# limb: (side, phase offset, screen y when it lands on a hold, base x offset)
LIMBS = [(-1, 0.0, NECK_Y - 168, 74), (1, 0.5, NECK_Y - 168, 74),
         (1, 0.06, NECK_Y + 298, 58), (-1, 0.56, NECK_Y + 298, 58)]

def surge(m):
    """meters -> cycles, body surges with every pull (monotonic)"""
    return m + 0.028 * math.sin(4 * math.pi * m)

def limb_pos(lane, j, P):
    side, off, top, bx = LIMBS[j]
    q = P + off
    n = math.floor(q); f = q - n
    x1 = LANES[lane] + side * bx + jit(lane, j, n)
    if f >= 1 - DUTY:                                  # on the hold: moves with the rock
        return (x1, top + (f - (1 - DUTY)) * PXM)
    k = ease(f / (1 - DUTY))                           # reaching for the next hold
    x0 = LANES[lane] + side * bx + jit(lane, j, n - 1)
    return (x0 + (x1 - x0) * k + side * 14 * math.sin(math.pi * k), top + DUTY * PXM * (1 - k))

def holds(lane, P, ymin=540, ymax=FLOOR):
    out = []
    for j, (side, off, top, bx) in enumerate(LIMBS):
        n0 = math.floor(P + off)
        for n in range(n0 - 5, n0 + 6):
            y = top + (P + off - n - (1 - DUTY)) * PXM
            if ymin < y < ymax:
                out.append((LANES[lane] + side * bx + jit(lane, j, n), y, n * 7 + j))
    return out

def climb_pose(lane, P, shake=0.0):
    x = LANES[lane]
    sw = math.sin(2 * math.pi * P)
    neck = (x + 9 * sw + shake, NECK_Y + 5 * math.cos(4 * math.pi * P))
    hip = (x - 12 * sw - shake * 0.5, neck[1] + 200)
    head = (neck[0] + 5 * sw, neck[1] - 58)
    hl, hr, fr, fl = [limb_pos(lane, j, P) for j in range(4)]
    return dict(head=head, neck=neck, hip=hip,
                el=ik(neck, hl, out=-1), hl=hl, er=ik(neck, hr, out=1), hr=hr,
                kl=ik(hip, fl, 108, 110, out=1), fl=fl, kr=ik(hip, fr, 108, 110, out=-1), fr=fr)

def sit_pose(x, breath=0.0, slump=1.0):
    x -= 55
    hip = (x, FLOOR - 24)
    neck = (x + 34 * slump, hip[1] - 190 + breath * 5)
    head = (neck[0] + 22 * slump, neck[1] - 55 + 12 * slump)
    kl = (x + 85, FLOOR - 112); kr = (x + 70, FLOOR - 104)
    fl = (x + 150, FLOOR - 8); fr = (x + 135, FLOOR - 8)
    el = (neck[0] + 30, neck[1] + 95); er = (neck[0] + 20, neck[1] + 100)
    hl = (kl[0] + 5, kl[1] + 10); hr = (kr[0] - 5, kr[1] + 18)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def air_pose(x, t, k):
    """falling: arms windmill overhead, legs kick"""
    a = math.sin(t * 26)
    neck = (x + 6 * a, NECK_Y + 45 * k); hip = (x - 10, neck[1] + 200)
    hl = (x - 105, neck[1] - 120 + 35 * a); hr = (x + 105, neck[1] - 120 - 35 * a)
    fl = (x - 55, hip[1] + 170 + 16 * a); fr = (x + 60, hip[1] + 170 - 16 * a)
    return dict(head=(neck[0], neck[1] - 58), neck=neck, hip=hip, hl=hl, hr=hr, fl=fl, fr=fr,
                el=ik(neck, hl, out=-1), er=ik(neck, hr, out=1),
                kl=ik(hip, fl, 108, 110, out=1), kr=ik(hip, fr, 108, 110, out=-1))

def top_pose(t, k, edge):
    """k 0..1 pull over the summit edge, then stand with the arms up"""
    x = LANES[2]
    P = surge(DAYS["DAY 365"]["rate"][2] * (T_TOP - 32.5))
    a = climb_pose(2, P)
    br = 4 * math.sin(t * 3)
    neck = (x, NECK_Y + br * 0.5); hip = (x, NECK_Y + 202)
    hip = (x, NECK_Y + 202 - 30 * math.sin(math.pi * min(1, k)))
    up = ease((k - 0.62) / 0.5)
    def hand(side, h0):
        y = min(edge, neck[1] + 165)                   # palms pressed on the edge
        hx = h0[0] + (x + side * 78 - h0[0]) * ease(k * 1.5)
        hold = (hx, y if k > 0.001 else h0[1])
        raised = (x + side * (112 + br), neck[1] - 148 - br)
        via = side * 60 * math.sin(math.pi * up)
        return (hold[0] + (raised[0] - hold[0]) * up + via, hold[1] + (raised[1] - hold[1]) * up)
    blend = ease(k * 4)
    hl, hr = hand(-1, a["hl"]), hand(1, a["hr"])
    hl = tuple(a["hl"][i] + (hl[i] - a["hl"][i]) * blend for i in (0, 1))
    hr = tuple(a["hr"][i] + (hr[i] - a["hr"][i]) * blend for i in (0, 1))
    kk = ease(k)
    def foot(side, f0):
        e = (x + side * 48, EDGE1 - 8)
        tuck = -85 * math.sin(math.pi * min(1, k)) * (1.0 if side > 0 else 0.6)
        return (f0[0] + (e[0] - f0[0]) * kk, f0[1] + (e[1] - f0[1]) * kk + tuck)
    fl, fr = foot(-1, a["fl"]), foot(1, a["fr"])
    neck = tuple(a["neck"][i] + (neck[i] - a["neck"][i]) * kk for i in (0, 1))
    hip = tuple(a["hip"][i] + (hip[i] - a["hip"][i]) * kk for i in (0, 1))
    def elbow(h, side):                                # elbow always outwards
        # bend flips smoothly (foreshortened) as the hand passes shoulder level
        return ik(neck, h, out=side * max(-1.0, min(1.0, (neck[1] - h[1]) / 70)))
    def knee(f, side):
        e1, e2 = ik(hip, f, 108, 110, out=1), ik(hip, f, 108, 110, out=-1)
        return max((e1, e2), key=lambda e: side * e[0])
    return dict(head=(neck[0], neck[1] - 58), neck=neck, hip=hip, hl=hl, hr=hr, fl=fl, fr=fr,
                el=elbow(hl, -1), er=elbow(hr, 1), kl=knee(fl, -1), kr=knee(fr, 1))

def lerp_pose(a, b, k):
    return {n: (a[n][0] + (b[n][0] - a[n][0]) * k, a[n][1] + (b[n][1] - a[n][1]) * k) for n in a}

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, poses[3], counts[3], glow, strips[3]=(cycles, ground_y, edge_y, snow)"""
    s = seg_at(t)
    if s[0] == "day":
        lab, t0 = s[3], s[1]
    elif s[0] == "q":
        lab, t0 = "DAY 365", 32.5
        t = 39.4999
    else:
        return s, None, None, None, None
    d = DAYS[lab]
    dt = t - t0
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    poses, counts, strips = [], [], []
    for i in range(3):
        x = LANES[i]; r = d["rate"][i]
        if i == 0 and lab == "DAY 1":
            m_end = r * (M_DROP - 1.0)
            if t < M_DROP:
                m = min(r * dt, m_end)
                sh = 7 * math.sin(t * 38) * ease((t - (M_DROP - 1.3)) / 0.8)
                P = surge(m)
                poses.append(climb_pose(0, P, sh))
            else:
                P0 = surge(m_end)
                k = min(1.0, (t - M_DROP) / 0.6)
                P = P0 * (1 - k * k)
                if k < 1:
                    b = ease((t - M_DROP) / 0.15)
                    poses.append(lerp_pose(climb_pose(0, P0), air_pose(x, t, k), b))
                else:
                    P = 0.0
                    k2 = ease((t - M_DROP - 0.6) / 0.35)
                    poses.append(lerp_pose(air_pose(x, M_DROP + 0.6, 1), sit_pose(x, math.sin(t * 2)), k2))
            counts.append(int(r * dt) if t < M_DROP - 1.0 else int(m_end))
            strips.append((P, FLOOR + P * PXM, None, 0))
            continue
        if r is None:
            counts.append(d["start"][i])
            poses.append(sit_pose(x, breath=math.sin(t * 2.0), slump=1.0 + 0.15 * (order == 3)))
            strips.append((0.0, FLOOR, None, 0))
            continue
        snow = [0, 0, 0.5, 1.0][order] if i == 2 else 0
        if i == 2 and order == 3:
            Pt = surge(r * (T_TOP - t0))
            if t < T_TOP:
                P = surge(r * dt)
                edge = EDGE0 - (Pt - P) * PXM
                poses.append(climb_pose(2, P))
                m = r * dt
            else:
                k = (t - T_TOP) / MANTLE; kc = min(1, k)
                v0 = r * PXM * MANTLE / (EDGE1 - EDGE0)
                f = v0 * (kc ** 3 - 2 * kc ** 2 + kc) + (3 * kc ** 2 - 2 * kc ** 3)
                edge = EDGE0 + (EDGE1 - EDGE0) * f
                P = Pt + (edge - EDGE0) / PXM
                poses.append(top_pose(t, k, edge))
                m = r * (T_TOP - t0) + (edge - EDGE0) / PXM
            counts.append(min(8849, d["start"][i] + int(m)))
            strips.append((P, None, edge, snow))
            continue
        m = r * dt
        P = surge(m)
        counts.append(d["start"][i] + int(m))
        poses.append(climb_pose(i, P))
        strips.append((P, FLOOR + P * PXM if order == 0 else None, None, snow))
    glow = 0.3 + 0.7 * (order + min(1, dt / 8)) / 4
    return s, poses, counts, glow, strips

# ---------------------------------------------------------------- static layers
TILE_M = 8                                  # rock texture repeats every 8 m
SW, TH = int(2 * HALF * S), int(round(TILE_M * PXM * S))

def make_rock(seed, snow):
    """tileable cracked rock strip, dark so the white men pop"""
    r = np.random.default_rng(seed)
    n = 70
    pts = np.stack([r.uniform(-0.1 * SW, 1.1 * SW, n), r.uniform(0, TH, n)], 1)
    yy, xx = np.mgrid[0:TH, 0:SW].astype(np.float32)
    # domain warp for natural edges
    wx = xx + 9 * S * np.sin(yy * 2 * np.pi / TH * 11 + 1.3) + 5 * S * np.sin(xx / (19 * S) + yy * 2 * np.pi / TH * 23)
    wy = yy + 12 * S * np.sin(xx / (34 * S) + 0.7) + 5 * S * np.sin(xx / (13 * S))
    d1 = np.full((TH, SW), 1e9, np.float32); d2 = d1.copy(); idx = np.zeros((TH, SW), int)
    for k, (px, py) in enumerate(pts):
        dy = np.abs(wy - py) % TH; dy = np.minimum(dy, TH - dy)
        dd = np.hypot((wx - px) * 1.25, dy * 0.9)
        c = dd < d1
        d2 = np.where(c, d1, np.minimum(d2, dd)); idx = np.where(c, k, idx); d1 = np.where(c, dd, d1)
    shade = r.uniform(0.55, 1.0, n)[idx]
    gx, gy = r.uniform(-1, 1, n)[idx], r.uniform(-1, 0.2, n)[idx]
    py = pts[idx, 1]; ddy = (wy - py + TH / 2) % TH - TH / 2
    facet = 1 + 0.004 / S * (gx * (wx - pts[idx, 0]) + gy * ddy)
    crack = np.clip((d2 - d1) / (9 * S), 0, 1)
    noise = r.normal(0, 0.035, (TH, SW))
    v = (shade * np.clip(facet, 0.5, 1.5) + noise) * (0.3 + 0.7 * crack)
    img = v[..., None] * np.array([74, 64, 57], np.float32)
    if snow:
        top = np.clip((-ddy) / (34 * S) - 0.35, 0, 1) * (r.uniform(0, 1, n)[idx] < 0.3 + 0.5 * snow) * crack
        img = img * (1 - 0.8 * top[..., None]) + top[..., None] * np.array([104, 112, 126], np.float32) * 0.8
    return np.clip(img, 0, 160)

ROCK = {}
def rock(lane, snow):
    key = (lane, snow)
    if key not in ROCK:
        ROCK[key] = make_rock(11 + lane, snow)
    return ROCK[key]

def make_bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.zeros((H, W, 3), np.float32) + np.array([9, 9, 11], np.float32)
    light = np.full((H, W, 3), 0.55, np.float32)
    for lx in LANES:                       # warm spotlights from below
        cx, cy = lx * S, (FLOOR + 160) * S
        dx = (xx - cx) / (230 * S); dy = (yy - cy) / (800 * S)
        g = np.exp(-(dx * dx + dy * dy) * 1.6) * np.clip((1880 * S - yy) / (340 * S), 0, 1) ** 1.5
        base += g[..., None] * np.array([60, 40, 20], np.float32)
        light += g[..., None] * np.array([1.25, 0.95, 0.66], np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.25, 1.0)[..., None]
    # strips fade in under the HUD and out at the bottom
    y = np.arange(H) / S
    a = np.clip((y - 540) / 170, 0, 1) * np.clip((1520 - y) / 90, 0, 1)
    xs = np.arange(SW) / S
    ax = np.clip(np.minimum(xs, 2 * HALF - xs) / 10, 0, 1)
    return base * vig, light * vig, (a * a * (3 - 2 * a))[:, None] * ax[None, :]

BG, LIGHT, SMASK = make_bg()

def draw_strip(out, lane, st):
    P, ground, edge, snow = st
    x0 = int(round((LANES[lane] - HALF) * S))
    tex = rock(lane, snow)
    off = P * PXM * S                       # subpixel scroll (rock moves down as he climbs)
    i0 = math.floor(off); fr = off - i0
    rows = (np.arange(H) - i0) % TH
    strip = tex[rows] * (1 - fr) + tex[(rows - 1) % TH] * fr
    im = Image.fromarray(np.clip(strip, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for hx, hy, n in holds(lane, P, 500, FLOOR + 60):
        if ground and hy > ground - 10 or edge and hy < edge + 24:
            continue
        cx, cy = (hx - LANES[lane] + HALF) * S, hy * S
        w, h = (25 + n % 3 * 3) * S, (12 + n % 2 * 3) * S
        d.ellipse([cx - w, cy - h * 0.5 + 5 * S, cx + w, cy + h * 1.5 + 5 * S], fill=(16, 13, 12))
        d.ellipse([cx - w, cy - h * 0.6, cx + w, cy + h * 1.2], fill=(92, 80, 70) if snow < 1 else (104, 108, 118))
    strip = np.asarray(im).astype(np.float32)
    m = SMASK.copy()
    yd = np.arange(H) / S
    if edge is not None:                    # nothing but sky above the summit
        xs = np.arange(SW) / S
        ridge = edge + 5 * np.sin(xs / 17) + np.abs(xs - HALF) ** 2 * 0.0022
        dist = yd[:, None] - ridge[None, :]
        m *= np.clip(dist / 2.5, 0, 1)
        cap = np.clip(1 - dist / 26, 0, 1)[..., None]   # bright snow cap
        strip = strip * (1 - cap) + cap * np.array([150, 158, 172])
    if ground is not None:
        g = np.clip((yd - ground) / 2, 0, 1)[:, None, None]
        strip = strip * (1 - g) + g * np.array([26, 21, 18])
        ln = np.clip(1 - np.abs(yd - ground) / 3, 0, 1)[:, None, None]
        strip = strip * (1 - ln) + ln * np.array([96, 80, 66])
    sl = slice(x0, x0 + SW)
    out[:, sl] = out[:, sl] * (1 - m[..., None]) + strip * LIGHT[:, sl] * m[..., None]

rng = np.random.default_rng(7)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(28)]

# ---------------------------------------------------------------- drawing
def draw_man(d, p, k):
    """draw one stickman onto ImageDraw d at scale k (design->canvas)."""
    w = int(LW * k)
    def ln(a, b):
        d.line([(a[0] * k, a[1] * k), (b[0] * k, b[1] * k)], fill=255, width=w)
        for q in (a, b):
            d.ellipse([q[0] * k - w / 2, q[1] * k - w / 2, q[0] * k + w / 2, q[1] * k + w / 2], fill=255)
    ln(p["neck"], p["hip"])
    ln(p["neck"], p["el"]); ln(p["el"], p["hl"])
    ln(p["neck"], p["er"]); ln(p["er"], p["hr"])
    ln(p["hip"], p["kl"]); ln(p["kl"], p["fl"])
    ln(p["hip"], p["kr"]); ln(p["kr"], p["fr"])
    hx, hy = p["head"]; r = HEAD_R * k
    d.ellipse([hx * k - r, hy * k - r, hx * k + r, hy * k + r], fill=255)

def text_c(d, xy, txt, f, fill):
    d.text(xy, txt, font=f, fill=fill, anchor="mm")

def fmt(n):
    return f"{n:,}"

def frame(t):
    s, poses, counts, glow, strips = state(t)
    if poses is None:                       # black time-jump card
        k = (t - s[1]) / (s[2] - s[1])
        a = min(1, k / 0.25, (1 - k) / 0.25)
        img = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(img)
        c = int(245 * max(0, a))
        text_c(d, (W / 2, H / 2), s[3], F_CARD, (c, c, c))
        return img
    out = BG.copy()
    for i in range(3):
        draw_strip(out, i, strips[i])
    out = np.clip(out, 0, 255).astype(np.int16)
    # dust
    for (x0, y0, sp, sz) in DUST:
        x = (x0 + 6 * math.sin(t * 0.3 + y0)) * S
        y = ((y0 - sp * t * 3) % 1920) * S
        r = max(1, int(sz * S / 2))
        yi, xi = int(y), int(x)
        out[max(0, yi - r):yi + r, max(0, xi - r):xi + r] += 22
    # stickmen mask (supersampled) + obsession-only mask for glow
    k = S * SS
    m_all = Image.new("L", (W * SS, H * SS), 0)
    m_obs = Image.new("L", (W * SS, H * SS), 0)
    da, do = ImageDraw.Draw(m_all), ImageDraw.Draw(m_obs)
    for i, p in enumerate(poses):
        draw_man(da, p, k)
        if i == 2:
            draw_man(do, p, k)
    m = np.asarray(m_all.reduce(SS)).astype(np.int16)
    # red glow: blurred red copy behind the white lines, grows over time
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
    edge = strips[2][2]
    if edge is not None and edge > 700:
        fx = LANES[2] + 122
        a = min(1.0, (edge - 700) / 150)
        col = lambda c: tuple(int(v * a) for v in c)
        d.line([(fx * S, (edge + 12) * S), (fx * S, (edge - 190) * S)], fill=col((190, 190, 195)), width=int(7 * S))
        wv = [6 * math.sin(t * 7 + j * 0.9) * j / 4 for j in range(5)]
        up = [((fx + j * 17) * S, (edge - 188 + wv[j]) * S) for j in range(5)]
        dn = [((fx + j * 17) * S, (edge - 132 + wv[j]) * S) for j in range(5)]
        d.polygon(up + dn[::-1], fill=col(RED))
    # HUD
    lab = s[3] if s[0] == "day" else "DAY 365"
    text_c(d, (W / 2, 160 * S), lab, F_DAY, WHITE)
    for i in range(3):
        col = RED if i == 2 else WHITE
        if i == 0 and lab != "DAY 1" or (i == 0 and t > M_DROP):
            col = (120, 120, 120)          # frozen counter goes grey
        text_c(d, (LANES[i] * S, 345 * S), NAMES[i], F_LBL, RED if i == 2 else (200, 200, 200))
        text_c(d, (LANES[i] * S, 430 * S), fmt(counts[i]), F_NUM, col)
    text_c(d, (W / 2, 280 * S), "METERS CLIMBED", font(F_ANTON, 34), (120, 120, 120))
    # thought line
    if s[0] == "day":
        who, txt, t0, t1 = THOUGHTS[lab]
        if t0 <= t <= t1:
            a = min(1, (t - t0) / 0.3, (t1 - t) / 0.3)
            base = RED if who == 2 else WHITE
            c = tuple(int(v * a) for v in base)
            text_c(d, (W / 2, 1640 * S), txt, F_THOUGHT, c)
    if s[0] == "q":                         # final question over darkened scene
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
    ts = [2, 8, 10.5, 12.7, 17, 27, 36, 41.5]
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
