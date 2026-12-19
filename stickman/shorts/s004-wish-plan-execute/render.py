#!/usr/bin/env python3
"""Wish vs Plan vs Execute: 365 Days Swimming Across One Ocean.
Three stacked rows of open water; each row is a camera following its swimmer. Freestyle crawl:
arms rotate through an underwater pull and an over-water recovery, flutter kick, waves, foam and
distance buoys scroll past. Underwater limbs are dimmed and tinted blue.
Wish slows down, stops to tread water, then rolls onto his back and floats (gives up).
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
WET = (150, 190, 212)     # colour of limbs under the surface
RED = (255, 40, 40)
NAMES = ["WISH", "PLAN", "EXECUTE"]
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [500, 868, 1236]
ROW_H = 352
RX0, RX1 = 30, 1050
OX = 540                  # swimmer origin (design x) in each row
WL = 142                  # water line inside the row (design y)
K = 0.66                  # man units -> design px
LW = 22                   # line width in man units (~14.5 design px)
HEAD_R = 40
CYC_DIST = 300.0          # man units travelled per stroke cycle
BONES = [("neck", "head", 58), ("neck", "hip", 205), ("neck", "el", 95), ("el", "hl", 95),
         ("neck", "er", 95), ("er", "hr", 95), ("hip", "kl", 105), ("kl", "fl", 108),
         ("hip", "kr", 105), ("kr", "fr", 108)]

def to_d(i, p):
    return (OX + p[0] * K, ROW_TOP[i] + WL + p[1] * K)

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
# km swum: start of each day segment and km/second while on screen (None = quit);
# stroke = stroke cycles per second (visual)
DAYS = {
    "DAY 1":   dict(start=[0.0, 0.0, 0.0],        rate=[0.05, 0.12, 0.30],  stroke=[0.8, 0.85, 1.0]),
    "DAY 30":  dict(start=[0.3, 52.4, 141.0],     rate=[None, 0.12, 0.35],  stroke=[0, 0.8, 1.05]),
    "DAY 100": dict(start=[0.3, 168.5, 512.0],    rate=[None, 0.09, 0.40],  stroke=[0, 0.68, 1.1]),
    "DAY 365": dict(start=[0.3, 571.3, 1893.0],   rate=[None, 0.06, 0.45],  stroke=[0, 0.58, 1.2]),
}
TIRED = {"DAY 1": 0.0, "DAY 30": 0.2, "DAY 100": 0.6, "DAY 365": 1.0}   # plan sinks and slows
W_STOP = 6.0              # wish stops swimming, treads water
W_FLOAT = 7.2             # ...and rolls onto his back to float
W_KM = 0.3
THOUGHTS = {
    "DAY 1":   (0, "\u201cI'll swim it someday.\u201d", 8.4, 11.8),
    "DAY 30":  (1, "\u201cStick to the plan.\u201d", 15.5, 20.8),
    "DAY 100": (1, "\u201cMy arms are so heavy...\u201d", 25.0, 30.4),
    "DAY 365": (2, "\u201cNO SHORE TOO FAR.\u201d", 34.5, 39.4),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses (man space: x forward, y down, 0 = water line)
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
    j1, j2 = ik(a, b, l1, l2, 1), ik(a, b, l1, l2, -1)
    def score(j):
        return (j[0] - (a[0] + b[0]) / 2) * prefer[0] + (j[1] - (a[1] + b[1]) / 2) * prefer[1]
    return j1 if score(j1) >= score(j2) else j2

def arm(sh, p):
    """freestyle arm, p 0..1: underwater pull (forward->down->back), then high-elbow recovery over the water."""
    p %= 1.0
    if p < 0.56:
        u = p / 0.56
        th = math.pi * (0.5 * u + 0.5 * ease(u))
        reach = 184
        pref = (-math.cos(th), -0.2)
    else:
        u = (p - 0.56) / 0.44
        th = math.pi + math.pi * u
        reach = 184 - 44 * math.sin(math.pi * u)
        pref = (0, -1)
    hand = (sh[0] + reach * math.cos(th), sh[1] + reach * math.sin(th))
    return ik(sh, hand, 95, 95, 1), hand      # elbow always leads the hand: no flips

def leg(hip, ph, j, amp=1.0):
    a = -0.01 + 0.15 * amp * math.sin(2 * math.pi * 3 * ph + j * math.pi)
    knee = (hip[0] - 105 * math.cos(a), hip[1] + 105 * math.sin(a))
    a2 = a + 0.22 * amp * math.sin(2 * math.pi * 3 * ph + j * math.pi - 1.0) + 0.05
    foot = (knee[0] - 108 * math.cos(a2), knee[1] + 108 * math.sin(a2))
    return knee, foot

def swim_pose(c, t, tired=0.0, power=1.0):
    """c: stroke cycles done."""
    roll = 4 * math.sin(2 * math.pi * c) + 2 * math.sin(t * 2.3)
    sink = 16 * tired
    neck = (92, -6 + roll + sink)
    hip = (neck[0] - 204, neck[1] + 12 + 10 * tired)
    br = max(0.0, math.sin(2 * math.pi * c)) ** 4          # head lifts to breathe on one side
    head = (neck[0] + 56, neck[1] - 12 - 16 * br)
    el, hl = arm(neck, c)
    er, hr = arm(neck, c + 0.5)
    kl, fl = leg(hip, c, 0, power)
    kr, fr = leg(hip, c, 1, power)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr, kl=kl, fl=fl, kr=kr, fr=fr)

def tread_pose(t):
    """upright, head out of the water, hands sculling, legs egg-beater."""
    b = 6 * math.sin(t * 3.2)
    neck = (0, -40 + b)
    hip = (0, neck[1] + 205)
    head = (6, neck[1] - 58)
    sc = 26 * math.sin(t * 5.0)
    hl = (-140 + sc, neck[1] + 70); hr = (140 - sc, neck[1] + 70)
    el = joint(neck, hl, 95, 95, (0, 1)); er = joint(neck, hr, 95, 95, (0, 1))
    k = 16 * math.sin(t * 4.0)
    fl = (-30 + k, hip[1] + 104); fr = (30 - k, hip[1] + 104)
    kl = joint(hip, fl, 105, 108, (-1, -0.2)); kr = joint(hip, fr, 105, 108, (1, -0.2))
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr, kl=kl, fl=fl, kr=kr, fr=fr)

def float_pose(t, slump=1.0):
    """lying on his back on the surface, hands behind the head, one knee up: relaxing."""
    b = 4 * math.sin(t * 1.6)
    hip = (-70, 10 + b)
    neck = (hip[0] + 203, hip[1] - 26 + 3 * math.sin(t * 1.6 + 0.6))
    head = (neck[0] + 54, neck[1] - 22)
    hl = (neck[0] - 150, neck[1] + 4); hr = (neck[0] - 128, neck[1] + 10)
    el = joint(neck, hl, 95, 95, (0, -1)); er = joint(neck, hr, 95, 95, (0, -1))
    kl = joint(hip, (hip[0] - 190, hip[1] + 4), 105, 108, (0, -1))
    fl = (hip[0] - 190, hip[1] + 4)
    kr = (hip[0] - 104, hip[1] + 10); fr = (hip[0] - 211, hip[1] + 16)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr, kl=kl, fl=fl, kr=kr, fr=fr)

def fix_lengths(p):
    """after a lerp, restore bone lengths (keeps directions) so limbs never shrink mid-transition."""
    q = dict(p)
    for a, b, L in BONES:
        dx, dy = p[b][0] - p[a][0], p[b][1] - p[a][1]
        d = math.hypot(dx, dy) or 1.0
        q[b] = (q[a][0] + dx / d * L, q[a][1] + dy / d * L)
    return q

def lerp_pose(a, b, k):
    """blend two poses by bone angles (shortest way round), rebuilt from the neck: limbs keep
    their length and never fold through the body."""
    q = {"neck": (a["neck"][0] + (b["neck"][0] - a["neck"][0]) * k, a["neck"][1] + (b["neck"][1] - a["neck"][1]) * k)}
    for p0, c, L in BONES:
        aa = math.atan2(a[c][1] - a[p0][1], a[c][0] - a[p0][0])
        ab = math.atan2(b[c][1] - b[p0][1], b[c][0] - b[p0][0])
        dd = (ab - aa + math.pi) % (2 * math.pi) - math.pi
        ang = aa + dd * k
        q[c] = (q[p0][0] + math.cos(ang) * L, q[p0][1] + math.sin(ang) * L)
    return q

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, per-row dicts (pose, dist, splash), counts, glow"""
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
        sr = d["stroke"][i]
        if lab == "DAY 1" and i == 0:
            # strokes slow down, he stops, treads water, then floats on his back
            mt = min(dt, W_STOP)
            c = sr * (mt - 0.3 * mt * mt / W_STOP)
            cs = sr * (W_STOP - 0.3 * W_STOP)
            counts.append(W_KM * c / cs)
            dist = c * CYC_DIST
            if t < W_STOP:
                rows.append(dict(pose=swim_pose(c, t, 0.5 * dt / W_STOP, 1 - 0.4 * dt / W_STOP), dist=dist, swim=True))
            elif t < W_FLOAT:
                k = ease((t - W_STOP) / 0.6)
                rows.append(dict(pose=lerp_pose(swim_pose(cs, W_STOP, 0.5, 0.6), tread_pose(t), k), dist=dist, swim=False))
            else:
                k = ease((t - W_FLOAT) / 0.9)
                rows.append(dict(pose=lerp_pose(tread_pose(t), float_pose(t), k), dist=dist - 30 * (t - W_FLOAT), swim=False))
            continue
        if r is None:
            counts.append(d["start"][i])
            rows.append(dict(pose=float_pose(t, 1.0 + 0.15 * (lab == "DAY 365")), dist=(250 - 5 * t) / K, swim=False))
            continue
        counts.append(d["start"][i] + r * dt)
        c = 37.0 * i + sr * dt
        tired = TIRED[lab] if i == 1 else 0.0
        rows.append(dict(pose=swim_pose(c, t, tired, 1.0 - 0.3 * tired), dist=c * CYC_DIST, swim=True))
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 8)) / 4
    return s, rows, counts, glow

# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)

def rowslice(i):
    return (slice(int(ROW_TOP[i] * S), int((ROW_TOP[i] + ROW_H) * S)), slice(int(RX0 * S), int(RX1 * S)))

def make_layers():
    sky = np.zeros((H, W, 3), np.float32) + np.array([9, 9, 12], np.float32)
    sea = np.zeros((H, W, 3), np.float32)
    mask = np.zeros((H, W), bool)
    for i in range(3):
        top = ROW_TOP[i]
        y0, y1 = int(top * S), int((top + ROW_H) * S)
        x0, x1 = int(RX0 * S), int(RX1 * S)
        mask[y0:y1, x0:x1] = True
        inrow = np.zeros((H, W), bool); inrow[y0:y1, x0:x1] = True
        wl = (top + WL) * S
        depth = np.clip((YY - wl) / ((ROW_H - WL) * S), 0, 1)
        col = np.array([14, 40, 52], np.float32)[None, None, :] * (1 - 0.6 * depth[..., None])
        sea = np.where(inrow[..., None], col, sea)
        # warm spotlights from below on the swimmer, one wider fill
        for cx, rx, amp in ((OX, 300, np.array([100, 62, 28])), (OX + 330, 230, np.array([50, 32, 16])),
                            (OX - 380, 220, np.array([40, 26, 12]))):
            dx = (XX - cx * S) / (rx * S); dy = (YY - (top + ROW_H + 30) * S) / (300 * S)
            g = np.exp(-(dx * dx + dy * dy) * 1.4) * inrow
            sky += g[..., None] * amp * 0.75
            sea += g[..., None] * amp * np.array([0.55, 0.8, 0.9])
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)[..., None]
    sky *= vig; sea *= vig
    sky = np.where(mask[..., None], sky, np.array([6, 6, 8], np.float32))
    return sky.astype(np.int16), sea.astype(np.int16), mask

SKY, SEA, ROWMASK = make_layers()
rng = np.random.default_rng(11)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(28)]
PER = 2400.0
GLINTS = [[(rng.uniform(0, PER), rng.uniform(8, 170), rng.uniform(14, 40), rng.uniform(0, 6.3)) for _ in range(34)]
          for _ in range(3)]
BUOY = 900.0              # design px between buoys

def surf_y(i, x, shift, t):
    """water surface (design y) at design x for row i."""
    return (ROW_TOP[i] + WL + 7 * np.sin(0.017 * (x + shift) + t * 2.1)
            + 4 * np.sin(0.043 * (x + shift) - t * 1.4 + i))

def frame_water(t, rows):
    xs = np.arange(W, dtype=np.float32) / S
    under = np.zeros((H, W), bool)
    surfs = []
    for i, rw in enumerate(rows):
        shift = rw["dist"] * K
        sy = surf_y(i, xs, shift, t) * S
        surfs.append(sy)
        ys = rowslice(i)[0]
        under[ys] = YY[ys] > sy[None, :]
    out = np.where(under[..., None], SEA, SKY)
    under &= ROWMASK
    return out, under, surfs

def draw_sea(d, i, rw, t, surf):
    shift = rw["dist"] * K
    # surface line (warm lit)
    pts = [(x, surf[x]) for x in range(int(RX0 * S), int(RX1 * S), 4)]
    d.line(pts, fill=(170, 132, 92), width=max(2, int(4 * S)))
    # glints under the surface, parallax-scrolling
    for (p0, dep, ln, ph) in GLINTS[i]:
        x = (p0 - shift * (0.6 + dep / 300)) % PER - 300
        if not RX0 + 10 < x < RX1 - 10 - ln:
            continue
        y = ROW_TOP[i] + WL + 18 + dep
        a = 0.5 + 0.5 * math.sin(t * 2 + ph)
        c = int(40 + 45 * a * (1 - dep / 220))
        d.line([(x * S, y * S), ((x + ln) * S, y * S)], fill=(c // 2, int(c * 0.85), c), width=max(1, int(3 * S)))
    # distance buoys bobbing on the surface
    ph = shift % BUOY
    for n in range(-1, 3):
        x = n * BUOY - ph + 300
        if not RX0 + 30 < x < RX1 - 30:
            continue
        xi = int(min(W - 1, max(0, x * S)))
        y = surf[xi] / S
        d.ellipse([(x - 20) * S, (y - 22) * S, (x + 20) * S, (y + 12) * S], fill=(210, 92, 36))
        d.rectangle([(x - 20) * S, (y - 9) * S, (x + 20) * S, (y - 3) * S], fill=(235, 225, 210))
        d.line([(x * S, (y - 22) * S), (x * S, (y - 46) * S)], fill=(150, 140, 130), width=max(2, int(3 * S)))

def foam(d, i, rw, t, surf):
    """splashes where hands enter / feet kick at the surface."""
    p = rw["pose"]
    pts = []
    if rw["swim"]:
        for h in ("hl", "hr"):
            pts.append((p[h], 1.0))
        for f in ("fl", "fr"):
            pts.append((p[f], 0.8))
    else:
        for h in ("hl", "hr"):
            pts.append((p[h], 0.35))
    for (q, amt) in pts:
        x, y = to_d(i, q)
        xi = int(min(W - 1, max(0, x * S)))
        sy = surf[xi] / S
        near = 1 - abs(y - sy) / 40
        if near <= 0:
            continue
        a = near * amt
        for j in range(5):
            ang = j * 1.3 + t * 9 + x
            ox = math.cos(ang) * 22 * a; oy = -abs(math.sin(ang)) * 20 * a
            r = (4 + 4 * a) * S
            c = int(150 + 90 * a)
            d.ellipse([(x + ox) * S - r, (sy + oy) * S - r, (x + ox) * S + r, (sy + oy) * S + r], fill=(c, c, c))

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
    ln(p["hip"], p["kl"]); ln(p["kl"], p["fl"])
    ln(p["hip"], p["kr"]); ln(p["kr"], p["fr"])
    ln(p["neck"], p["el"]); ln(p["el"], p["hl"])
    ln(p["neck"], p["er"]); ln(p["er"], p["hr"])
    hx, hy = P(p["head"]); r = HEAD_R * K * k
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=255)

def text_c(d, xy, txt, f, fill):
    d.text(xy, txt, font=f, fill=fill, anchor="mm")

def fmt(v):
    return f"{v:,.1f}"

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
    base, under, surfs = frame_water(t, rows)
    bgimg = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    out = base.copy()
    for i, rw in enumerate(rows):
        img = bgimg.copy(); d = ImageDraw.Draw(img)
        draw_sea(d, i, rw, t, surfs[i])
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
    m = np.asarray(m_all.reduce(SS)).astype(np.float32) / 255.0 * ROWMASK
    small = m_obs.reduce(SS * 4).filter(ImageFilter.GaussianBlur(5 * S + 2))
    g = np.asarray(small.resize((W, H), Image.BILINEAR)).astype(np.float32) / 255.0
    pulse = 0.85 + 0.15 * math.sin(t * 4.0)
    gi = np.clip(g * 2.6 * glow * pulse, 0, 1) * np.where(under, 0.6, 1.0)
    out = out + (gi[..., None] * np.array([255, 25, 20])).astype(np.int16)
    out = np.clip(out, 0, 255).astype(np.float32)
    a = (m * np.where(under, 0.85, 1.0))[..., None]
    col = np.where(under[..., None], np.array(WET, np.float32), np.array(WHITE, np.float32))
    out = out * (1 - a) + col * a
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i, rw in enumerate(rows):
        foam(d, i, rw, t, surfs[i])
    # thin frame + row name tags
    for i in range(3):
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
        col = RED if i == 2 else ((150, 150, 150) if i == 0 else (225, 225, 225))
        d.text(((RX0 + 22) * S, (ROW_TOP[i] + 34) * S), NAMES[i], font=F_ROW, fill=col, anchor="lm")
    # HUD
    lab = s[3] if s[0] == "day" else "DAY 365"
    text_c(d, (W / 2, 160 * S), lab, F_DAY, WHITE)
    for i in range(3):
        col = RED if i == 2 else WHITE
        if i == 0 and (lab != "DAY 1" or t > W_STOP):
            col = (120, 120, 120)          # frozen counter goes grey
        text_c(d, (LANES[i] * S, 345 * S), NAMES[i], F_LBL, RED if i == 2 else (200, 200, 200))
        text_c(d, (LANES[i] * S, 430 * S), fmt(counts[i]), F_NUM, col)
    text_c(d, (W / 2, 280 * S), "KILOMETERS SWUM", F_UNIT, (120, 120, 120))
    if s[0] == "day":
        who, txt, t0, t1 = THOUGHTS[lab]
        if t0 <= t <= t1:
            a = min(1, (t - t0) / 0.3, (t1 - t) / 0.3)
            base_c = RED if who == 2 else WHITE
            c = tuple(int(v * a) for v in base_c)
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
    ts = [2, 6.3, 7.6, 10.5, 17, 27, 36, 41.5]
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
