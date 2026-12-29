#!/usr/bin/env python3
"""Sleep vs Wake vs 5AM: 365 Days Walking Through Snow.
Three stacked rows (side view). Each stickman trudges through deep snow towards the horizon in falling snow,
knees lifting high, leaning into the wind; the camera follows him, so marker poles, footprints and the far
hills scroll by. Sleep slows down, stops at ~3.6 s, stretches and yawns, kneels and lies down in the snow
asleep (z Z); on later days the snow slowly buries him. Wake keeps walking, slower each time;
5AM never stops, walks faster, red glow growing.
Growth rules S1-S2 + S5 (CLAUDE.md): 31 s, 1 s cards, "WHO QUITS FIRST?" on frame 1, everyone mid-stride,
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
F_Z = font(F_ANTON, 44)

WHITE = (245, 245, 245)
RED = (255, 40, 40)
YELLOW = (255, 214, 0)
NAMES = ["SLEEP", "WAKE", "5AM"]
UNIT = "KM WALKED IN SNOW"
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [522, 880, 1238]
ROW_H = 345
RX0, RX1 = 30, 1050
OX = 520                  # walker hip x (design) in each row
GROUND_IN = 270           # snow surface inside the row (design y from row top)
K = 0.44                  # man units -> design px
LW = 30                   # line width in man units
HEAD_R = 46
TH, SH, TO = 105.0, 105.0, 180.0   # thigh, shin, torso
UA, FA = 82.0, 78.0                # upper arm, forearm
SINK = 38.0               # feet sink this deep into the snow (man units)
STRIDE = 300.0            # man units travelled per walk cycle at amp 1

def to_d(i, p):
    return (OX + p[0] * K, ROW_TOP[i] + GROUND_IN + p[1] * K)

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
# km at segment start, km/s on the counter, walk cadence (cycles/s), stride size, lean (deg), phase at t0
DAYS = {
    "DAY 1":   dict(start=[0.2, 0.3, 0.4],       rate=[0.04, 0.05, 0.07],  cad=[0.85, 0.90, 1.00],
                    amp=[0.95, 1.0, 1.05], lean=[14, 14, 16], off=[0.35, 0.80, 0.10]),
    "DAY 30":  dict(start=[None, 118.4, 241.7],  rate=[None, 0.05, 0.09],  cad=[None, 0.90, 1.10],
                    amp=[0, 1.0, 1.10], lean=[0, 15, 17], off=[0, 0.25, 0.60]),
    "DAY 100": dict(start=[None, 352.6, 905.3],  rate=[None, 0.04, 0.11],  cad=[None, 0.75, 1.20],
                    amp=[0, 0.85, 1.15], lean=[0, 18, 17], off=[0, 0.45, 0.15]),
    "DAY 365": dict(start=[None, 1046.8, 3512.4], rate=[None, 0.03, 0.13], cad=[None, 0.62, 1.30],
                    amp=[0, 0.75, 1.20], lean=[0, 21, 16], off=[0, 0.70, 0.35]),
}
T_SLOW, T_STOP = 2.2, 3.6     # Sleep slows down, then stops (day 1)
T_YAWN0, T_YAWN1 = 3.6, 4.2   # stretches, arms up (yawn)
T_KNEEL0, T_KNEEL1 = 4.4, 4.95
T_LIE0, T_LIE1 = 5.0, 5.75    # lies down in the snow
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cFive more minutes\u2026\u201d", 4.2, 6.85),
    "DAY 30":  (1, "\u201cI'm up. That's enough.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cToo cold. Too early.\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cWHILE THEY SLEEP, I WALK.\u201d", 24.3, 27.7),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses (man units, snow surface y = 0, up negative, facing right)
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

def dirv(deg, L):
    r = math.radians(deg)
    return (math.sin(r) * L, math.cos(r) * L)   # angle from straight down, forward positive

ST = 0.56                 # stance share of the cycle

def leg_angles(q, amp):
    """trudge: stance pushes the foot back, swing lifts the knee high to clear the snow."""
    q = q % 1.0
    if q < ST:
        s = q / ST
        th = (22 - 47 * s) * amp
        kap = 6 + 8 * math.sin(math.pi * s)
    else:
        s = (q - ST) / (1 - ST)
        th = (-25 + 47 * ease(s)) * amp + 52 * amp * math.sin(math.pi * s)
        kap = 6 + 78 * amp * math.sin(math.pi * s)
    return th, kap

def leg(q, amp):
    th, kap = leg_angles(q, amp)
    k = dirv(th, TH)
    s = dirv(th - kap, SH)
    return k, (k[0] + s[0], k[1] + s[1]), th

def walk_pose(ph, amp=1.0, lean=14.0):
    kl, fl, thl = leg(ph, amp)
    kr, fr, thr = leg(ph + 0.5, amp)
    hy = SINK - max(fl[1], fr[1])
    hip = (0.0, hy)
    def P(v): return (hip[0] + v[0], hip[1] + v[1])
    r = math.radians(lean)
    neck = (hip[0] + math.sin(r) * TO, hy - math.cos(r) * TO)
    head = (neck[0] + math.sin(math.radians(lean + 8)) * 54, neck[1] - math.cos(math.radians(lean + 8)) * 54)
    sh = (neck[0], neck[1] + 12)
    out = {}
    for side, th in (("l", thr), ("r", thl)):          # each arm swings opposite its leg
        a = max(-32.0, min(30.0, 0.55 * th))
        e = dirv(a, UA); e = (sh[0] + e[0], sh[1] + e[1])
        h = dirv(a + 30 + 0.4 * max(0.0, a), FA); h = (e[0] + h[0], e[1] + h[1])
        out["e" + side], out["h" + side] = e, h
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=out["el"], hl=out["hl"], er=out["er"], hr=out["hr"],
                kl=P(kl), fl=P(fl), kr=P(kr), fr=P(fr))

def yawn_pose(k=1.0):
    """standing in the snow, stretching both arms up (big yawn)."""
    hip = (0.0, SINK - 208.0)
    neck = (-6.0, hip[1] - TO)
    head = (2.0, neck[1] - 54)
    sh = (neck[0], neck[1] + 12)
    hl = (sh[0] + 105, sh[1] - 118 + 6 * math.sin(k * 6)); hr = (sh[0] - 100, sh[1] - 120)
    fl, fr = (24.0, SINK), (-26.0, SINK)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=-1), hr=hr,
                kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)

def kneel_pose():
    """kneeling in the snow, slumped, arms hanging."""
    hip = (-20.0, -92.0)
    neck = (16.0, hip[1] - TO * 0.98)
    head = (40.0, neck[1] - 48)
    sh = (neck[0], neck[1] + 12)
    kl, kr = (40.0, 8.0), (20.0, 10.0)
    fl, fr = (-60.0, 26.0), (-80.0, 28.0)
    hl, hr = (50.0, -20.0), (30.0, -16.0)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def lie_pose(breath=0.0):
    """asleep on his side in the snow, knees curled, hands under the head."""
    hip = (40.0, -30.0)
    neck = (-136.0, -40.0 - breath * 4)
    head = (-186.0, -52.0 - breath * 4)
    sh = (neck[0] + 10, neck[1])
    kl, kr = (130.0, -64.0), (122.0, -44.0)
    fl, fr = (60.0, -22.0), (52.0, -14.0)
    el, er = (-96.0, -80.0), (-110.0, -66.0)
    hl, hr = (-180.0, -96.0), (-176.0, -88.0)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=el, hl=hl, er=er, hr=hr, kl=kl, fl=fl, kr=kr, fr=fr)

def lerp_pose(a, b, k):
    return {n: (a[n][0] + (b[n][0] - a[n][0]) * k, a[n][1] + (b[n][1] - a[n][1]) * k) for n in a}

def quit_phase(dt):
    d = DAYS["DAY 1"]; c = d["cad"][0]; off = d["off"][0]
    D = T_STOP - T_SLOW
    if dt < T_SLOW:
        return off + c * dt, 1.0
    if dt < T_STOP:
        u = dt - T_SLOW
        return off + c * T_SLOW + c * (u - u * u / (2 * D)), 1 - u / D
    return off + c * T_SLOW + c * D / 2, 0.0

def km(lab, i, ph):
    d = DAYS[lab]
    return d["start"][i] + d["rate"][i] * (ph - d["off"][i]) / d["cad"][i]

PH_STOP = quit_phase(99)[0]
QUIT_KM = km("DAY 1", 0, PH_STOP)
BURY = {"DAY 1": 0.0, "DAY 30": 0.45, "DAY 100": 0.72, "DAY 365": 0.95}

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow, scroll[3] (design px), bury (0..1), asleep (bool)"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None, None, 0.0, False
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts, scroll = [], [], []
    bury, asleep = BURY[lab], lab != "DAY 1"
    for i in range(3):
        if i == 0:
            if lab == "DAY 1":
                ph, cr = quit_phase(dt)
                amp = d["amp"][0] * (0.35 + 0.65 * cr)
                scroll.append(STRIDE * K * d["amp"][0] * (ph - d["off"][0]))
                counts.append(km(lab, 0, ph))
                walk = walk_pose(ph, amp=amp, lean=d["lean"][0] - 8 * (1 - cr))
                if dt < T_STOP:
                    poses.append(walk)
                elif dt < T_KNEEL0:
                    k = ease((dt - T_YAWN0) / (T_YAWN1 - T_YAWN0))
                    if dt > T_YAWN1 + 0.05:
                        k = 1 - 0.25 * ease((dt - T_YAWN1 - 0.05) / 0.15)
                    poses.append(lerp_pose(walk, yawn_pose(dt), k))
                elif dt < T_LIE0:
                    k = ease((dt - T_KNEEL0) / (T_KNEEL1 - T_KNEEL0))
                    poses.append(lerp_pose(lerp_pose(walk, yawn_pose(dt), 0.75), kneel_pose(), k))
                else:
                    k = ease((dt - T_LIE0) / (T_LIE1 - T_LIE0))
                    poses.append(lerp_pose(kneel_pose(), lie_pose(math.sin(t * 2.2)), k))
                    asleep = dt > T_LIE1
                    bury = 0.18 * ease((dt - T_LIE1) / 1.2)
            else:
                counts.append(QUIT_KM)
                scroll.append(STRIDE * K * DAYS["DAY 1"]["amp"][0] * (PH_STOP - DAYS["DAY 1"]["off"][0]))
                poses.append(lie_pose(math.sin(t * 2.2)))
                bury = BURY[lab] + 0.08 * min(1, dt / 6)
            continue
        ph = d["off"][i] + d["cad"][i] * dt
        counts.append(km(lab, i, ph))
        scroll.append(STRIDE * K * d["amp"][i] * (ph - d["off"][i]) + 700 * i + 900 * ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab))
        poses.append(walk_pose(ph, amp=d["amp"][i], lean=d["lean"][i]))
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow, scroll, bury, asleep

# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
LIGHTS = ((OX - 40, 330, 1.0), (OX + 380, 220, 0.55), (OX - 380, 210, 0.5))

def make_bg():
    """row backgrounds (night air) and the lit snow texture used under the snow mask."""
    base = np.zeros((H, W, 3), np.float32) + np.array([6, 6, 8], np.float32)
    snow = np.zeros((H, W, 3), np.float32)
    for i in range(3):
        top = ROW_TOP[i]
        y0, y1 = int(top * S), int((top + ROW_H) * S)
        x0, x1 = int(RX0 * S), int(RX1 * S)
        inrow = np.zeros((H, W), bool); inrow[y0:y1, x0:x1] = True
        row = np.zeros((H, W, 3), np.float32) + np.array([8, 9, 13], np.float32)
        lt = np.zeros((H, W), np.float32)
        for cx, rx, amp in LIGHTS:
            dx = (XX - cx * S) / (rx * S); dy = (YY - (top + ROW_H + 40) * S) / (330 * S)
            g = np.exp(-(dx * dx + dy * dy) * 1.4)
            row += g[..., None] * np.array([92, 60, 30], np.float32) * amp * 0.75
            lt += g * amp
        yd = np.clip((YY / S - (top + GROUND_IN)) / 70.0, 0, 1)        # snow: brighter at the surface
        sn = np.array([62, 68, 86], np.float32) * (0.55 + 0.75 * lt)[..., None] \
            + np.array([70, 46, 22], np.float32) * (0.6 * lt)[..., None]
        sn *= (1.0 - 0.28 * yd)[..., None]
        base = np.where(inrow[..., None], row, base)
        snow = np.where(inrow[..., None], sn, snow)
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)[..., None]
    base *= vig; snow *= vig
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i in range(3):
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16), np.clip(snow, 0, 255)

BG, SNOW = make_bg()
rng = np.random.default_rng(12)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(16)]
FLAKES = [[(rng.uniform(0, 1400), rng.uniform(0, ROW_H), rng.uniform(55, 110), rng.uniform(0.4, 1.0),
            rng.uniform(0, 6.28)) for _ in range(40)] for _ in range(3)]
POLE_GAP = 560.0

def surf(x, sc):
    """snow surface height (design px, up positive) at screen x for world scroll sc."""
    w = x + sc
    return 5 * math.sin(w / 61.0) + 4 * math.sin(w / 23.0 + 1.3)

def hills(x, sc):
    w = x + sc * 0.12
    return 58 + 26 * math.sin(w / 140.0) + 16 * math.sin(w / 57.0 + 2.0) + 8 * math.sin(w / 19.0)

def draw_back(img, scroll):
    """far hills (slow parallax) and marker poles (move with the ground) - behind the walker."""
    d = ImageDraw.Draw(img)
    for i in range(3):
        top = ROW_TOP[i]; gy = top + GROUND_IN
        sc = scroll[i]
        pts = [(RX0 + 2, gy)]
        for x in range(RX0 + 2, RX1 - 1, 8):
            pts.append((x, gy - hills(x, sc)))
        pts.append((RX1 - 2, gy))
        d.polygon([(x * S, y * S) for x, y in pts], fill=(20, 22, 31))
        for k in range(-1, 4):
            x = RX0 + ((k * POLE_GAP - sc + 400) % (POLE_GAP * 2)) - 60
            if RX0 + 10 < x < RX1 - 10:
                y1 = gy + 10; y0 = gy - 92
                d.rectangle([(x - 4) * S, y0 * S, (x + 4) * S, y1 * S], fill=(120, 100, 70))
                d.rectangle([(x - 4) * S, y0 * S, (x + 4) * S, (y0 + 22) * S], fill=(235, 160, 30))
                d.rectangle([(x - 4) * S, (y0 + 44) * S, (x + 4) * S, (y0 + 58) * S], fill=(235, 160, 30))
    return img

def snow_mask(scroll, poses, bury):
    """mask of the snow (ground + the drift burying Sleep); drawn OVER the walkers so their feet sink in."""
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for i in range(3):
        top = ROW_TOP[i]; gy = top + GROUND_IN
        sc = scroll[i]
        pts = [(RX0 + 2, top + ROW_H - 2)]
        for x in range(RX0 + 2, RX1 - 1, 6):
            pts.append((x, gy - surf(x, sc)))
        pts.append((RX1 - 2, top + ROW_H - 2))
        d.polygon([(x * S, y * S) for x, y in pts], fill=255)
    if bury > 0:
        # drift over Sleep's body (row 0), head end stays out
        cx, cy = to_d(0, (10.0, 0.0))
        rx = 205 * K; ry = 112 * K * bury
        d.ellipse([(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], fill=255)
        hx, hy = to_d(0, (-120.0, 0.0))
        d.ellipse([(hx - 70 * K) * S, (hy - 60 * K * bury) * S, (hx + 70 * K) * S, (hy + 60 * K * bury) * S], fill=255)
    return np.asarray(m.filter(ImageFilter.GaussianBlur(0.8 * S + 0.3))).astype(np.float32)[..., None] / 255.0

def draw_front(img, t, scroll, phs_on):
    """footprints on the surface behind each walker and the falling snow."""
    d = ImageDraw.Draw(img)
    step = STRIDE * K / 2
    for i in range(3):
        top = ROW_TOP[i]; gy = top + GROUND_IN
        sc = scroll[i]
        # footprints: dents every half stride behind the walker
        n0 = math.floor((sc - (OX - RX0)) / step) - 1
        for n in range(n0, n0 + 40):
            x = OX - 40 + n * step - sc
            if x < RX0 + 16 or x > OX - 50:
                continue
            y = gy - surf(x, sc) + 3
            d.ellipse([(x - 17) * S, (y - 4) * S, (x + 17) * S, (y + 5) * S], fill=(26, 28, 38))
        # falling snow, drifting left in the wind (+ camera motion)
        for (x0, y0, v, b, p) in FLAKES[i]:
            y = (y0 + v * t) % (ROW_H - 10) + 5
            x = RX0 + ((x0 - 38 * t - 0.45 * sc + 12 * math.sin(t * 1.3 + p)) % (RX1 - RX0 + 60)) - 30
            if x < RX0 + 6 or x > RX1 - 6 or y > GROUND_IN + 4:
                continue
            r = (2.0 + 2.6 * b) * S
            c = int(150 + 80 * b)
            d.ellipse([x * S - r, (top + y) * S - r, x * S + r, (top + y) * S + r], fill=(c, c, min(255, c + 12)))
    return img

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
    return f"{n:,.1f}"

def multi(d, y, parts, f, stroke=0):
    """centered line made of (text, colour) parts."""
    tot = sum(d.textlength(a, font=f) for a, _ in parts)
    x = W / 2 - tot / 2
    for a, c in parts:
        d.text((x, y), a, font=f, fill=c, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
        x += d.textlength(a, font=f)

def frame(t):
    s, lab, poses, counts, glow, scroll, bury, asleep = state(t)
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
        out[max(0, yi - r):yi + r, max(0, xi - r):xi + r] += 14
    img = draw_back(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), scroll)
    out = np.asarray(img).astype(np.float32)
    k = S * SS
    m_all = Image.new("L", (W * SS, H * SS), 0)
    m_obs = Image.new("L", (W * SS, H * SS), 0)
    da, do = ImageDraw.Draw(m_all), ImageDraw.Draw(m_obs)
    for i, p in enumerate(poses):
        draw_man(da, i, p, k)
        if i == 2:
            draw_man(do, i, p, k)
    m = np.asarray(m_all.reduce(SS)).astype(np.float32)
    small = m_obs.reduce(SS * 4).filter(ImageFilter.GaussianBlur(5 * S + 2))
    g = np.asarray(small.resize((W, H), Image.BILINEAR)).astype(np.float32) / 255.0
    pulse = 0.85 + 0.15 * math.sin(t * 4.0)
    gi = np.clip(g * 2.6 * glow * pulse, 0, 1)
    out = out + gi[..., None] * np.array([255, 25, 20], np.float32)
    out = np.clip(out, 0, 255)
    a = m[..., None] / 255.0
    out = out * (1 - a) + np.array(WHITE, np.float32) * a
    sm = snow_mask(scroll, poses, bury)
    snow = SNOW + gi[..., None] * np.array([120, 12, 10], np.float32) * 0.6     # red glow tints the snow
    out = out * (1 - sm) + snow * sm
    img = draw_front(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), t, scroll, None)
    d = ImageDraw.Draw(img)
    if asleep:                              # z Z floating up from Sleep's head
        hx, hy = to_d(0, poses[0]["head"])
        for j in range(3):
            u = ((t * 0.55) + j / 3.0) % 1.0
            a = min(1, u / 0.2, (1 - u) / 0.3)
            c = int(230 * a)
            text_c(d, ((hx + 30 + 46 * u + 6 * math.sin(u * 9)) * S, (hy - 40 - 110 * u) * S), "Z" if j % 2 else "z",
                   F_Z, (c, c, c))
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
