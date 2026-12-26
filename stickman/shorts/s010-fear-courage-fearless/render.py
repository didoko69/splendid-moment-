#!/usr/bin/env python3
"""Fear vs Courage vs Fearless: 365 Days on One Tightrope.
Three stacked rows (side view), camera follows each walker along a tightrope stretched over a dark canyon,
lit by warm spotlights from below. Fear wobbles more and more, freezes at ~3.6 s, crouches with flailing arms,
then sits straddling the rope and hugs it; Courage keeps walking, slower and shakier each time; Fearless never
stops, walks faster, and on day 365 walks with his arms relaxed at his sides (no balancing needed), red glow growing.
Growth rules S1-S3 (CLAUDE.md): 31 s, 1 s cards, "WHO QUITS FIRST?" on frame 1, everyone mid-step.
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
NAMES = ["FEAR", "COURAGE", "FEARLESS"]
UNIT = "STEPS ON THE ROPE"
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [500, 868, 1236]
ROW_H = 352
RX0, RX1 = 30, 1050
OX = 560                  # walker x (design) in each row
ROPE_IN = 268             # rope height inside the row (design y from row top)
K = 0.44                  # man units -> design px
LW = 30                   # line width in man units (~13 design px)
HEAD_R = 46
TH, SH, TO = 105.0, 105.0, 180.0   # thigh, shin, torso
UA, FA = 82.0, 78.0                # upper arm, forearm
ARM = UA + FA

def dip(i, t, ph):
    """how far the rope sags under the walker (design px)."""
    return 12 + 3 * math.sin(2 * math.pi * ph)

def rope_y(i, x, dp):
    return ROW_TOP[i] + ROPE_IN + dp * math.exp(-((x - OX) / 240.0) ** 2)

def to_d(i, p, dp):
    x, y = p
    return (OX + x * K, ROW_TOP[i] + ROPE_IN + dp + y * K)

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
# steps at segment start, cadence (steps/s), step length (man units), wobble amplitude (deg),
# relaxed arms (0..1), step phase at t0
DAYS = {
    "DAY 1":   dict(start=[3, 4, 6],            cad=[1.45, 1.5, 1.7],  step=[60, 62, 68],
                    wob=[4, 3.5, 2.0], relax=[0, 0, 0], off=[0.35, 0.7, 0.1]),
    "DAY 30":  dict(start=[None, 11840, 18350], cad=[None, 1.5, 1.9],  step=[0, 62, 72],
                    wob=[0, 4.5, 1.5], relax=[0, 0, 0.2], off=[0, 0.2, 0.55]),
    "DAY 100": dict(start=[None, 37210, 63980], cad=[None, 1.25, 2.1], step=[0, 58, 76],
                    wob=[0, 6.0, 1.0], relax=[0, 0, 0.5], off=[0, 0.4, 0.1]),
    "DAY 365": dict(start=[None, 118420, 247650], cad=[None, 1.05, 2.3], step=[0, 54, 82],
                    wob=[0, 7.0, 0.5], relax=[0, 0, 1.0], off=[0, 0.7, 0.3]),
}
T_SHAKE, T_STOP = 1.0, 3.6    # Fear's wobble grows from here, then he freezes (day 1)
T_CROUCH = 4.5                # crouched, arms flailing
T_SIT0, T_SIT1 = 4.9, 5.8     # sits down on the rope and hugs it
F_DROP = T_STOP
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cI can't. I'll fall.\u201d", 4.3, 6.85),
    "DAY 30":  (1, "\u201cScared. Still walking.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cMy legs still shake.\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cFEAR IS JUST NOISE.\u201d", 24.3, 27.7),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses (man units, rope y = 0, up negative, facing right)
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

def rot(p, a, c=(0.0, 0.0)):
    s, co = math.sin(a), math.cos(a)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * co - y * s, c[1] + x * s + y * co)

def walk_pose(ph, L, wob=0.0, see=0.0, relax=0.0, lean=4.0, flail=None):
    """ph = steps taken (continuous). Stance foot planted on the rope, swing foot steps over it heel-to-toe.
    wob = body sway (rad, about the feet), see = arm see-saw (rad), relax = arms down at the sides."""
    n = math.floor(ph); u = ph - n
    stance = 0.0 + L * (0.5 - u)                    # relative to the hip
    swing = L * (-0.5 - u) + 2 * L * ease(u)
    lift = 30 * math.sin(math.pi * u)
    near_st = (n % 2 == 0)
    fst, fsw = (stance, 0.0), (swing, -lift)
    fl, fr = (fst, fsw) if near_st else (fsw, fst)
    hip = (0.0, -196.0 - 6 * math.sin(math.pi * u))
    r = math.radians(lean)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO)
    head = (neck[0] + math.sin(r) * 58, neck[1] - 58)
    sh = (neck[0], neck[1] + 12)
    # balancing arms: one reaches forward, one back, see-sawing
    a = see if flail is None else flail
    hb_f = (sh[0] + ARM * 0.97 * math.cos(a), sh[1] - ARM * 0.97 * math.sin(a) + 18)
    hb_b = (sh[0] - ARM * 0.97 * math.cos(-a), sh[1] - ARM * 0.97 * math.sin(-a) + 18)
    # relaxed arms: hang and swing opposite to the legs
    sw = 0.35 * math.sin(math.pi * (ph + 0.5))
    hr_f = (sh[0] + math.sin(sw) * ARM * 0.95 + 6, sh[1] + math.cos(sw) * ARM * 0.95)
    hr_b = (sh[0] - math.sin(sw) * ARM * 0.95 + 6, sh[1] + math.cos(sw) * ARM * 0.95)
    hl = (hb_f[0] + (hr_f[0] - hb_f[0]) * relax, hb_f[1] + (hr_f[1] - hb_f[1]) * relax)
    hr = (hb_b[0] + (hr_b[0] - hb_b[0]) * relax, hb_b[1] + (hr_b[1] - hb_b[1]) * relax)
    out_l = 1 if hl[0] > sh[0] else -1
    out_r = 1 if hr[0] > sh[0] else -1
    p = dict(head=head, neck=neck, hip=hip, sh=sh,
             el=ik(sh, hl, out=-out_l * (1 - 2 * (relax > 0.5))), hl=hl,
             er=ik(sh, hr, out=out_r * (1 - 2 * (relax > 0.5))), hr=hr,
             kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)
    return {k: rot(v, wob) for k, v in p.items()}

def crouch_pose(feet, flail, wob):
    """frozen: squatting low on the rope, arms flailing."""
    fl, fr = feet
    hip = ((fl[0] + fr[0]) / 2 - 22.0, -118.0)
    neck = (hip[0] + 62, hip[1] - 168)
    head = (neck[0] + 22, neck[1] - 54)
    sh = (neck[0], neck[1] + 12)
    hl = (sh[0] + ARM * 0.95 * math.cos(flail), sh[1] - ARM * 0.95 * math.sin(flail))
    hr = (sh[0] - ARM * 0.95 * math.cos(-flail * 1.3), sh[1] - ARM * 0.95 * math.sin(-flail * 1.3))
    p = dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=-1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
             kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)
    return {k: rot(v, wob) for k, v in p.items()}

def sit_pose(tr=0.0):
    """sitting astride the rope, bent forward clutching it with both hands, head down, legs hanging, trembling."""
    j = tr * 3
    hip = (0.0, -14.0)
    r = math.radians(52)
    neck = (hip[0] + math.sin(r) * TO + j, hip[1] - math.cos(r) * TO)
    head = (neck[0] + 40 + j, neck[1] - 26)
    sh = (neck[0], neck[1] + 10)
    hl, hr = (118.0, -4.0), (88.0, -4.0)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=-1), hl=hl, er=ik(sh, hr, out=-1), hr=hr,
                kl=(52.0, 62.0), fl=(22.0, 130.0), kr=(28.0, 72.0), fr=(-8.0, 136.0))

def lerp_pose(a, b, k):
    return {n: (a[n][0] + (b[n][0] - a[n][0]) * k, a[n][1] + (b[n][1] - a[n][1]) * k) for n in a}

def quit_phase(dt):
    d = DAYS["DAY 1"]; c = d["cad"][0]; off = d["off"][0]
    T_SLOW = 2.4
    D = T_STOP - T_SLOW
    if dt < T_SLOW:
        return off + c * dt
    if dt < T_STOP:
        u = dt - T_SLOW
        return off + c * T_SLOW + c * (u - u * u / (2 * D))
    return off + c * T_SLOW + c * D / 2

PH_STOP = quit_phase(99)
QUIT_N = DAYS["DAY 1"]["start"][0] + (PH_STOP - DAYS["DAY 1"]["off"][0])

def steps(lab, i, ph):
    d = DAYS[lab]
    return d["start"][i] + (ph - d["off"][i])

def fear_wob(t, dt):
    amp = math.radians(4 + 9 * ease((dt - T_SHAKE) / (T_STOP - T_SHAKE)))
    return amp * math.sin(t * 2 * math.pi * 1.4)

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow (0..1), scroll[3] (design px), dips[3]"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None, None, None
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts, scroll, dips = [], [], [], []
    for i in range(3):
        if i == 0:
            L = DAYS["DAY 1"]["step"][0]
            if lab == "DAY 1":
                ph = quit_phase(dt)
                counts.append(int(steps(lab, 0, ph)))
                scroll.append(L * K * (ph - d["off"][0]))
                dips.append(dip(i, t, ph if dt < T_STOP else PH_STOP) * (1 if dt < T_SIT0 else 1))
                w = fear_wob(t, dt)
                walk = walk_pose(ph, L, wob=w, see=-2.2 * w)
                if dt < T_STOP:
                    poses.append(walk)
                else:
                    stop = walk_pose(PH_STOP, L, wob=w, see=-2.2 * w)
                    fl = 0.8 * math.sin(t * 13) * (1 - 0.6 * ease((dt - T_CROUCH) / 0.4))
                    wob_c = w * (1 - ease((dt - T_STOP) / 1.2))
                    cr = crouch_pose((stop["fl"], stop["fr"]), fl, wob_c)
                    if dt < T_SIT0:
                        poses.append(lerp_pose(stop, cr, ease((dt - T_STOP) / (T_CROUCH - T_STOP))))
                    else:
                        poses.append(lerp_pose(cr, sit_pose(math.sin(t * 23)), ease((dt - T_SIT0) / (T_SIT1 - T_SIT0))))
            else:
                counts.append(int(QUIT_N))
                scroll.append(L * K * (PH_STOP - DAYS["DAY 1"]["off"][0]))
                dips.append(dip(i, t, PH_STOP))
                poses.append(sit_pose(math.sin(t * 23)))
            continue
        ph = d["off"][i] + d["cad"][i] * dt
        counts.append(int(steps(lab, i, ph)))
        sc = d["step"][i] * K * (ph - d["off"][i]) + 300 * i
        scroll.append(sc)
        dips.append(dip(i, t, ph))
        amp = math.radians(d["wob"][i])
        w = amp * math.sin(t * 2 * math.pi * (0.9 + 0.25 * i) + i)
        poses.append(walk_pose(ph, d["step"][i], wob=w, see=-2.4 * w + 0.05 * math.sin(t * 1.3),
                               relax=d["relax"][i], lean=4 + 3 * (i == 2) * d["relax"][i]))
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow, scroll, dips

# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)

def make_bg():
    base = np.zeros((H, W, 3), np.float32) + np.array([6, 6, 8], np.float32)
    for i in range(3):
        top = ROW_TOP[i]
        y0, y1 = int(top * S), int((top + ROW_H) * S)
        x0, x1 = int(RX0 * S), int(RX1 * S)
        inrow = np.zeros((H, W), bool); inrow[y0:y1, x0:x1] = True
        yd = YY / S - top                                # design y inside the row
        # far canyon wall: warm dark rock with strata, fading into the deep void below
        wall_edge = 205 + 22 * np.sin(XX / S / 120.0 + i * 2.1) + 12 * np.sin(XX / S / 41.0 + i)
        wallk = np.clip((wall_edge - yd) / 40.0, 0, 1)
        strata = 0.75 + 0.25 * np.sin(yd / 9.0 + 3 * np.sin(XX / S / 160.0 + i))
        row = np.zeros((H, W, 3), np.float32) + np.array([7, 7, 10], np.float32)
        row += (wallk * strata)[..., None] * np.array([20, 13, 8], np.float32)
        # void gets darker towards the bottom
        row *= np.clip(1.15 - np.clip(yd - 200, 0, None) / 260.0, 0.45, 1.15)[..., None]
        for cx, rx, amp in ((OX - 40, 330, np.array([100, 64, 30])), (OX + 360, 220, np.array([45, 30, 14])),
                            (OX - 390, 200, np.array([40, 26, 12]))):
            dx = (XX - cx * S) / (rx * S); dy = (YY - (top + ROW_H + 40) * S) / (330 * S)
            g = np.exp(-(dx * dx + dy * dy) * 1.4)
            row += g[..., None] * amp * 0.8
        base = np.where(inrow[..., None], row, base)
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)[..., None]
    base *= vig
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i in range(3):
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16)

BG = make_bg()
rng = np.random.default_rng(10)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(20)]
PILLARS = [(rng.uniform(60, 110), rng.uniform(232, 300), rng.uniform(0, 1)) for _ in range(6)]

def draw_world(img, t, scroll, dips):
    """rock pillars rising from the canyon floor (parallax), the rope with knots every 180 px, scrolling."""
    d = ImageDraw.Draw(img)
    span = RX1 - RX0
    for i in range(3):
        top = ROW_TOP[i]
        ybot = top + ROW_H - 3
        sc = scroll[i]
        # pillars (slow parallax, far below)
        per = (span + 200) / len(PILLARS)
        for k, (pw, ph_, sh) in enumerate(PILLARS):
            x = RX0 + ((k * per - sc * 0.35 + i * 90) % (span + 200)) - 100
            yt = top + ph_
            poly = [(x - pw / 2, ybot), (x - pw * 0.32, yt + 34), (x - pw * 0.12, yt), (x + pw * 0.12, yt + 20),
                    (x + pw * 0.3, yt + 44), (x + pw / 2, ybot)]
            poly = [(max(RX0 + 2, min(RX1 - 2, px)) * S, py * S) for px, py in poly]
            d.polygon(poly, fill=(14, 10, 8))
            d.line([poly[1], poly[2], poly[3]], fill=(36, 26, 18), width=max(1, int(2 * S)))
        # rope (sagging under the walker)
        xs = np.linspace(RX0 + 3, RX1 - 3, 60)
        pts = [(x * S, rope_y(i, x, dips[i]) * S) for x in xs]
        d.line(pts, fill=(196, 176, 140), width=max(2, int(6 * S)), joint="curve")
        # knots / tape marks on the rope, moving with the walk
        for k in range(7):
            x = RX0 + ((k * 180 - sc) % 1260) - 110
            if RX0 + 8 < x < RX1 - 8:
                y = rope_y(i, x, dips[i])
                d.ellipse([(x - 7) * S, (y - 7) * S, (x + 7) * S, (y + 7) * S], fill=(150, 96, 40))
    return img

# ---------------------------------------------------------------- drawing
def draw_man(d, i, p, k, dp):
    """draw stickman p (man units) of row i onto ImageDraw d; k = design->canvas."""
    w = int(LW * K * k)
    def dot(c, ww):
        d.ellipse([c[0] * k - ww / 2, c[1] * k - ww / 2, c[0] * k + ww / 2, c[1] * k + ww / 2], fill=255)
    q = {n: to_d(i, v, dp) for n, v in p.items()}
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

def two_tone(d, y, a, b, f, ca, cb, stroke=0):
    """centered line: text a in colour ca followed by b in colour cb."""
    la = d.textlength(a, font=f); lb = d.textlength(b, font=f)
    x0 = W / 2 - (la + lb) / 2
    d.text((x0, y), a, font=f, fill=ca, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
    d.text((x0 + la, y), b, font=f, fill=cb, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))

def frame(t):
    s, lab, poses, counts, glow, scroll, dips = state(t)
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
    out = np.asarray(draw_world(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), t, scroll, dips)).astype(np.int16)
    k = S * SS
    m_all = Image.new("L", (W * SS, H * SS), 0)
    m_obs = Image.new("L", (W * SS, H * SS), 0)
    da, do = ImageDraw.Draw(m_all), ImageDraw.Draw(m_obs)
    for i, p in enumerate(poses):
        draw_man(da, i, p, k, dips[i])
        if i == 2:
            draw_man(do, i, p, k, dips[i])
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
    text_c(d, (W / 2, 280 * S), UNIT, F_UNIT, (120, 120, 120))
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

def preview():
    ts = [0.0, 3.0, 4.2, 6.0, 10.0, 18.0, 25.0, 29.5]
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
