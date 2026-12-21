#!/usr/bin/env python3
"""Quit vs Try vs Never Stop: 365 Days Running in the Rain.
Three stacked rows (side view), camera follows each runner along a wet road in the rain under warm spotlights.
Quit slows down and stops on day 1 (~3.8 s), bends over, then sits on the road; Try keeps running, slower
each time; Never Stop never stops and runs faster, red glow growing.
Growth rules S1-S3 (CLAUDE.md): 31 s, 1 s cards, "WHO QUITS FIRST?" on frame 1, everyone mid-stride.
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
F_THOUGHT = font(F_ITAL, 50)
F_Q = font(F_ANTON, 150)
F_HOOK = font(F_ANTON, 165)
F_ROW = font(F_ANTON, 40)
F_UNIT = font(F_ANTON, 34)

WHITE = (245, 245, 245)
RED = (255, 40, 40)
NAMES = ["QUIT", "TRY", "NEVER STOP"]
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [500, 868, 1236]
ROW_H = 352
RX0, RX1 = 30, 1050
OX = 580                  # runner hip x (design) in each row
FLOOR_IN = 298            # road surface inside the row (design y from row top)
K = 0.58                  # man units -> design px
LW = 24                   # line width in man units (~14 design px)
HEAD_R = 44
TH, SH, TO = 105.0, 105.0, 180.0   # thigh, shin, torso
UA, FA = 82.0, 78.0                # upper arm, forearm
SCROLL = 330.0            # design px of road per stride cycle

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
# km at segment start, km/s on the counter, stride cadence (cycles/s), stride size, lean (deg), phase at t0
DAYS = {
    "DAY 1":   dict(start=[0.3, 0.4, 0.6],       rate=[0.06, 0.07, 0.10],   cad=[1.35, 1.40, 1.60],
                    amp=[1.0, 1.0, 1.05], lean=[8, 8, 11], off=[0.30, 0.65, 0.05]),
    "DAY 30":  dict(start=[None, 84.6, 318.2],   rate=[None, 0.08, 0.13],   cad=[None, 1.40, 1.70],
                    amp=[0, 1.0, 1.1], lean=[0, 8, 12], off=[0, 0.2, 0.55]),
    "DAY 100": dict(start=[None, 241.9, 1176.4], rate=[None, 0.06, 0.15],   cad=[None, 1.20, 1.75],
                    amp=[0, 0.8, 1.15], lean=[0, 5, 13], off=[0, 0.4, 0.1]),
    "DAY 365": dict(start=[None, 633.5, 4412.8], rate=[None, 0.05, 0.18],   cad=[None, 1.05, 1.85],
                    amp=[0, 0.65, 1.2], lean=[0, 3, 14], off=[0, 0.7, 0.3]),
}
T_SLOW, T_STOP = 2.4, 3.8     # Quit decelerates, then stops (day 1)
T_SIT0, T_SIT1 = 5.0, 5.7     # Quit sits down on the road
F_DROP = T_STOP
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cI'll run when it stops raining.\u201d", 4.3, 6.85),
    "DAY 30":  (1, "\u201cJust one more kilometer.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cMy legs are done...\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cRAIN IS JUST WATER.\u201d", 24.3, 27.7),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses (man units, floor y = 0, up negative, facing right)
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

def leg(q, amp):
    th = 38 * amp * math.sin(2 * math.pi * q)
    kap = 14 + 100 * amp * max(0.0, math.cos(2 * math.pi * q)) ** 1.3
    k = dirv(th, TH)
    s = dirv(th - kap, SH)
    return k, (k[0] + s[0], k[1] + s[1])

def run_pose(ph, amp=1.0, lean=8.0, bob=0.0):
    kl, fl = leg(ph, amp)
    kr, fr = leg(ph + 0.5, amp)
    hy = -max(fl[1], fr[1]) - bob
    hip = (0.0, hy)
    def P(v): return (hip[0] + v[0], hip[1] + v[1])
    neck = (hip[0] + math.sin(math.radians(lean)) * TO, hy - math.cos(math.radians(lean)) * TO)
    head = (neck[0] + math.sin(math.radians(lean + 6)) * 52, neck[1] - math.cos(math.radians(lean + 6)) * 52)
    out = {}
    for side, q in (("l", ph + 0.5), ("r", ph)):          # each arm swings opposite its leg
        a = 40 * amp * math.sin(2 * math.pi * q)
        e = dirv(a, UA); e = (neck[0] + e[0], neck[1] + e[1])
        h = dirv(a + 88, FA); h = (e[0] + h[0], e[1] + h[1])
        out["e" + side], out["h" + side] = e, h
    return dict(head=head, neck=neck, hip=hip, el=out["el"], hl=out["hl"], er=out["er"], hr=out["hr"],
                kl=P(kl), fl=P(fl), kr=P(kr), fr=P(fr))

def bend_pose(breath=0.0):
    """stopped, bent over, hands on knees, panting."""
    hip = (-40.0, -178.0)
    neck = (112.0, -268.0 + breath * 6)
    head = (160.0, -250.0 + breath * 6)
    kl, kr = (12.0, -92.0), (-30.0, -90.0)
    fl, fr = (2.0, 0.0), (-62.0, 0.0)
    hl, hr = (22.0, -100.0), (-16.0, -98.0)
    return dict(head=head, neck=neck, hip=hip, el=ik(neck, hl, out=-1), hl=hl, er=ik(neck, hr, out=-1), hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def sit_pose(breath=0.0):
    """sitting on the wet road, slumped forward, arms on knees."""
    hip = (-90.0, -22.0)
    neck = (-58.0, -200.0 + breath * 5)
    head = (-24.0, -244.0 + breath * 5)
    kl, kr = (5.0, -96.0), (-8.0, -90.0)
    fl, fr = (72.0, -6.0), (58.0, -6.0)
    el, er = (-18.0, -118.0), (-30.0, -112.0)
    hl, hr = (20.0, -108.0), (8.0, -102.0)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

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

QUIT_KM = km("DAY 1", 0, quit_phase(99)[0])

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow (0..1), scroll[3] (design px)"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None, None
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts, scroll = [], [], []
    for i in range(3):
        if i == 0:
            if lab == "DAY 1":
                ph, cr = quit_phase(dt)
                counts.append(km(lab, 0, ph))
                scroll.append(SCROLL * (ph - d["off"][0]))
                run = run_pose(ph, amp=0.45 + 0.55 * cr, lean=d["lean"][0] + 10 * (1 - cr))
                if dt < T_STOP:
                    poses.append(run)
                elif dt < T_SIT0:
                    k = ease((dt - T_STOP) / 0.55)
                    poses.append(lerp_pose(run, bend_pose(math.sin(t * 9)), k))
                else:
                    k = ease((dt - T_SIT0) / (T_SIT1 - T_SIT0))
                    poses.append(lerp_pose(bend_pose(math.sin(t * 9)), sit_pose(math.sin(t * 2.0)), k))
            else:
                counts.append(QUIT_KM)
                scroll.append(0.0)
                poses.append(sit_pose(breath=math.sin(t * 2.0)))
            continue
        ph = d["off"][i] + d["cad"][i] * dt
        counts.append(km(lab, i, ph))
        scroll.append(SCROLL * d["amp"][i] * (ph - d["off"][i]) + 400 * i)
        poses.append(run_pose(ph, amp=d["amp"][i], lean=d["lean"][i]))
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow, scroll

# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)

def make_bg():
    base = np.zeros((H, W, 3), np.float32) + np.array([6, 6, 8], np.float32)
    for i in range(3):
        top = ROW_TOP[i]
        y0, y1 = int(top * S), int((top + ROW_H) * S)
        x0, x1 = int(RX0 * S), int(RX1 * S)
        inrow = np.zeros((H, W), bool); inrow[y0:y1, x0:x1] = True
        row = np.zeros((H, W, 3), np.float32) + np.array([9, 10, 13], np.float32)
        for cx, rx, amp in ((OX - 60, 330, np.array([105, 68, 32])), (OX + 320, 220, np.array([45, 30, 14])),
                            (OX - 400, 200, np.array([40, 26, 12]))):
            dx = (XX - cx * S) / (rx * S); dy = (YY - (top + ROW_H + 40) * S) / (320 * S)
            g = np.exp(-(dx * dx + dy * dy) * 1.4)
            row += g[..., None] * amp * 0.8
        # wet road: slightly lighter band below the floor line with a warm sheen
        fy = (top + FLOOR_IN) * S
        road = (YY > fy) & inrow
        row = np.where(road[..., None], row * 1.25 + np.array([6, 7, 10], np.float32), row)
        base = np.where(inrow[..., None], row, base)
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)[..., None]
    base *= vig
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i in range(3):
        fy = ROW_TOP[i] + FLOOR_IN
        d.line([((RX0 + 4) * S, fy * S), ((RX1 - 4) * S, fy * S)], fill=(70, 62, 54), width=max(2, int(4 * S)))
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16)

BG = make_bg()
rng = np.random.default_rng(6)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(20)]
RAIN = [[(rng.uniform(0, 1400), rng.uniform(0, ROW_H), rng.uniform(900, 1300), rng.uniform(0.5, 1.0)) for _ in range(46)]
        for _ in range(3)]

def draw_world(img, t, scroll):
    """road marks, puddles and rain for each row (scroll = how far each runner has gone)."""
    d = ImageDraw.Draw(img)
    span = RX1 - RX0
    for i in range(3):
        top = ROW_TOP[i]; fy = top + FLOOR_IN
        sc = scroll[i]
        # puddles (dark, with a warm reflection streak)
        for k in range(-1, 3):
            x = RX0 + ((k * 520 - sc * 1.0 + 260) % (span + 520)) - 260
            x0, x1 = max(RX0 + 2, x), min(RX1 - 2, x + 230)
            if x1 > x0 + 10:
                d.ellipse([x0 * S, (fy + 10) * S, x1 * S, (fy + 30) * S], fill=(22, 26, 36))
                d.line([(x0 + 30) * S, (fy + 19) * S, max(x0 + 30, x1 - 60) * S, (fy + 19) * S], fill=(95, 70, 45), width=max(1, int(3 * S)))
        # lane dashes
        for k in range(-1, 10):
            x = RX0 + ((k * 150 - sc) % (span + 150)) - 75
            x0, x1 = max(RX0 + 2, x), min(RX1 - 2, x + 70)
            if x1 > x0:
                d.rectangle([x0 * S, (fy + 38) * S, x1 * S, (fy + 44) * S], fill=(78, 72, 60))
        # rain streaks, slanted, drifting left faster when the runner moves
        for (x0, y0, v, b) in RAIN[i]:
            y = (y0 + v * t) % (ROW_H + 60) - 40
            x = RX0 + ((x0 - 0.18 * v * t - 0.35 * sc) % (span + 80)) - 40
            ya, yb = max(0, y), min(FLOOR_IN + 30, y + 46)
            if yb <= ya or x < RX0 + 4 or x > RX1 - 14:
                continue
            c = int(95 + 60 * b)
            d.line([((x + (y + 46 - ya) * 0.22) * S, (top + ya) * S), ((x + (y + 46 - yb) * 0.22) * S, (top + yb) * S)],
                   fill=(c - 20, c - 8, c + 15), width=max(1, int(3 * S)))
        # splashes where drops hit the road
        for j, (x0, y0, v, b) in enumerate(RAIN[i][:16]):
            per = 0.55 + 0.3 * b
            ph = ((t + x0 * 0.01) % per) / per
            if ph < 0.5:
                x = RX0 + 20 + ((x0 * 0.7 - sc) % (span - 40))
                r = 6 + 26 * ph
                c = int(140 * (1 - ph * 2))
                d.ellipse([(x - r) * S, (fy + 4 - r * 0.25) * S, (x + r) * S, (fy + 4 + r * 0.25) * S],
                          outline=(c, c, int(c * 1.1)), width=max(1, int(2 * S)))
    return img

# ---------------------------------------------------------------- drawing
def draw_man(d, i, p, k):
    """draw stickman p (man units) of row i onto ImageDraw d; k = design->canvas."""
    w = int(LW * K * k)
    q = {n: to_d(i, v) for n, v in p.items()}
    def ln(a, b):
        d.line([(a[0] * k, a[1] * k), (b[0] * k, b[1] * k)], fill=255, width=w)
        for c in (a, b):
            d.ellipse([c[0] * k - w / 2, c[1] * k - w / 2, c[0] * k + w / 2, c[1] * k + w / 2], fill=255)
    ln(q["hip"], q["kr"]); ln(q["kr"], q["fr"])
    ln(q["neck"], q["er"]); ln(q["er"], q["hr"])
    ln(q["neck"], q["hip"])
    ln(q["hip"], q["kl"]); ln(q["kl"], q["fl"])
    ln(q["neck"], q["el"]); ln(q["el"], q["hl"])
    hx, hy = q["head"]; r = HEAD_R * K * k
    d.ellipse([hx * k - r, hy * k - r, hx * k + r, hy * k + r], fill=255)

def text_c(d, xy, txt, f, fill, stroke=0):
    d.text(xy, txt, font=f, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=(0, 0, 0))

def fmt(n):
    return f"{n:,.1f}"

def two_tone(d, y, a, b, f, ca, cb, stroke=0):
    """centered line: text a in colour ca followed by b in colour cb."""
    la = d.textlength(a, font=f); lb = d.textlength(b, font=f)
    x0 = W / 2 - (la + lb) / 2
    d.text((x0, y), a, font=f, fill=ca, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
    d.text((x0 + la, y), b, font=f, fill=cb, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))

def frame(t):
    s, lab, poses, counts, glow, scroll = state(t)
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
    out = np.asarray(draw_world(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), t, scroll)).astype(np.int16)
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
    out = (out * (1 - a) + np.array(WHITE) * a).astype(np.uint8)
    img = Image.fromarray(out)
    d = ImageDraw.Draw(img)
    quit_ = lab != "DAY 1" or t > F_DROP
    for i in range(3):                      # row name tags
        col = RED if i == 2 else ((110, 110, 110) if (i == 0 and quit_) else (225, 225, 225))
        d.text(((RX0 + 22) * S, (ROW_TOP[i] + 34) * S), NAMES[i], font=F_ROW, fill=col, anchor="lm")
    # HUD
    text_c(d, (W / 2, 160 * S), lab, F_DAY, WHITE)
    text_c(d, (W / 2, 280 * S), "TOTAL KM RUN", F_UNIT, (120, 120, 120))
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
    ts = [0.0, 3.0, 4.4, 6.0, 10.0, 18.0, 25.0, 29.5]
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
