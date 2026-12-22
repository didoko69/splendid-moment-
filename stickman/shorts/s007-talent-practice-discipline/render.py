#!/usr/bin/env python3
"""Talent vs Practice vs Discipline: 365 Days of Endless Stairs.
Three stacked rows (side view), camera follows each climber up an endless staircase lit by warm spotlights.
Talent starts fastest, slows and stops on day 1 (~3.8 s), bends over, then turns and sits on a step;
Practice keeps climbing, slower each time; Discipline never stops and climbs faster, red glow growing.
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
F_NUM = font(F_ANTON, 86)
F_CARD = font(F_ANTON, 120)
F_THOUGHT = font(F_ITAL, 48)
F_Q = font(F_ANTON, 150)
F_HOOK = font(F_ANTON, 165)
F_ROW = font(F_ANTON, 40)
F_UNIT = font(F_ANTON, 34)

WHITE = (245, 245, 245)
RED = (255, 40, 40)
NAMES = ["TALENT", "PRACTICE", "DISCIPLINE"]
LANES = [200, 540, 880]   # HUD columns
ROW_TOP = [500, 868, 1236]
ROW_H = 352
RX0, RX1 = 30, 1050
OX = 520                  # climber hip x (design) in each row
FLOOR_IN = 255            # "ground level" under the hip, design y from row top
K = 0.58                  # man units -> design px
LW = 24                   # line width in man units (~14 design px)
HEAD_R = 44
TH, SH, TO = 105.0, 105.0, 180.0   # thigh, shin, torso
UA, FA = 82.0, 78.0                # upper arm, forearm
RISE, RUN = 55.0, 115.0            # one stair step (man units)
HIPX = 0.9                         # hip sits this many treads behind the step index s
HIP_H = 166.0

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
# steps at segment start, stride cadence (cycles/s, 2 steps per cycle), lean (deg), phase at t0
DAYS = {
    "DAY 1":   dict(start=[24, 12, 16],         cad=[1.00, 0.75, 0.85], lean=[10, 12, 14], off=[0.95, 0.30, 0.60]),
    "DAY 30":  dict(start=[None, 14820, 41260],  cad=[None, 0.75, 0.95], lean=[0, 13, 16], off=[0, 0.20, 0.55]),
    "DAY 100": dict(start=[None, 41935, 158470], cad=[None, 0.62, 1.05], lean=[0, 16, 18], off=[0, 0.40, 0.10]),
    "DAY 365": dict(start=[None, 112480, 637915], cad=[None, 0.52, 1.15], lean=[0, 20, 19], off=[0, 0.70, 0.30]),
}
T_SLOW, T_STOP = 2.4, 3.8     # Talent decelerates, then stops (day 1)
T_SIT0, T_SIT1 = 5.0, 5.8     # Talent turns and sits on a step
F_DROP = T_STOP
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cI'm a natural. I'll finish later.\u201d", 4.2, 6.85),
    "DAY 30":  (1, "\u201cSame stairs. Every day.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cWhy is it still this hard?\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cTHERE IS NO TOP.\u201d", 24.3, 27.7),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses (man units, y=0 = ground level at the hip, up negative, facing right)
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

def step_pt(j, s):
    """centre of the tread of step j, relative to a climber at progress s (steps)."""
    return ((j + 0.5 - s - HIPX) * RUN, -(j - s) * RISE)

def foot(ph, s, even):
    """foot position: planted for 60% of its cycle, swings up two steps in the rest."""
    q = ph + (0.5 if even else 0.0)
    n = math.floor(q); u = q - n
    j = 2 * n + (0 if even else 1)
    if u < 0.6:
        return step_pt(j, s)
    w = ease((u - 0.6) / 0.4)
    a, b = step_pt(j, s), step_pt(j + 2, s)
    lift = math.sin(math.pi * w) * RISE * 1.1
    return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w - lift)

def climb_pose(ph, lean=12.0, amp=1.0):
    s = 2 * ph
    fl, fr = foot(ph, s, False), foot(ph, s, True)
    hip = (0.0, -HIP_H - 6 * math.cos(4 * math.pi * ph))
    neck = (hip[0] + math.sin(math.radians(lean)) * TO, hip[1] - math.cos(math.radians(lean)) * TO)
    head = (neck[0] + math.sin(math.radians(lean + 6)) * 52, neck[1] - math.cos(math.radians(lean + 6)) * 52)
    out = {}
    for side, q in (("l", ph + 0.5), ("r", ph)):          # arms swing opposite their leg
        a = 32 * amp * math.sin(2 * math.pi * q)
        e = dirv(a, UA); e = (neck[0] + e[0], neck[1] + e[1])
        h = dirv(a + 80, FA); h = (e[0] + h[0], e[1] + h[1])
        out["e" + side], out["h" + side] = e, h
    return dict(head=head, neck=neck, hip=hip, el=out["el"], hl=out["hl"], er=out["er"], hr=out["hr"],
                kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)

def bend_pose(ph, breath=0.0):
    """stopped on the stairs, bent over, hands on knees, panting."""
    s = 2 * ph
    fl, fr = foot(ph, s, False), foot(ph, s, True)
    hip = (-28.0, -150.0)
    neck = (125.0, -238.0 + breath * 6)
    head = (172.0, -218.0 + breath * 6)
    kl, kr = ik(hip, fl, TH, SH, out=-1), ik(hip, fr, TH, SH, out=-1)
    hl, hr = (kl[0] + 6, kl[1] - 10), (kr[0] + 10, kr[1] - 8)
    return dict(head=head, neck=neck, hip=hip, el=ik(neck, hl, out=-1), hl=hl, er=ik(neck, hr, out=-1), hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def sit_pose(ph, breath=0.0):
    """turned around, sitting on a step facing down the stairs, elbows on knees."""
    s = 2 * ph
    jt = math.floor(s + HIPX) - 1            # tread just behind the hip
    tx, ty = step_pt(jt, s)
    hip = (tx + 10, ty - 14)
    fa = step_pt(jt - 1, s)
    fl, fr = (fa[0] - 60, fa[1]), (fa[0] - 25, fa[1])
    kl, kr = ik(hip, fl, TH, SH, out=1), ik(hip, fr, TH, SH, out=1)
    neck = (hip[0] + 10, hip[1] - 178 + breath * 5)          # upright, slightly leaning back
    head = (neck[0] - 8, neck[1] - 52)
    hl, hr = (kl[0] - 40, kl[1] + 18), (kr[0] - 34, kr[1] + 24)   # forearms resting over the knees
    return dict(head=head, neck=neck, hip=hip, el=ik(neck, hl, out=1), hl=hl, er=ik(neck, hr, out=1), hr=hr,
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

def steps(lab, i, ph):
    d = DAYS[lab]
    return d["start"][i] + 2 * (ph - d["off"][i])

QUIT_PH = quit_phase(99)[0]
QUIT_N = steps("DAY 1", 0, QUIT_PH)

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow (0..1), prog[3] (stair progress s per row)"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None, None
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts, prog = [], [], []
    for i in range(3):
        if i == 0:
            if lab == "DAY 1":
                ph, cr = quit_phase(dt)
                counts.append(steps(lab, 0, ph))
                prog.append(2 * ph)
                cl = climb_pose(ph, lean=d["lean"][0] + 12 * (1 - cr), amp=0.4 + 0.6 * cr)
                if dt < T_STOP:
                    poses.append(cl)
                elif dt < T_SIT0:
                    k = ease((dt - T_STOP) / 0.55)
                    poses.append(lerp_pose(cl, bend_pose(ph, math.sin(t * 9)), k))
                else:
                    k = ease((dt - T_SIT0) / (T_SIT1 - T_SIT0))
                    poses.append(lerp_pose(bend_pose(ph, math.sin(t * 9)), sit_pose(ph, math.sin(t * 2.0)), k))
            else:
                counts.append(QUIT_N)
                prog.append(2 * QUIT_PH)
                poses.append(sit_pose(QUIT_PH, breath=math.sin(t * 2.0)))
            continue
        ph = d["off"][i] + d["cad"][i] * dt
        counts.append(steps(lab, i, ph))
        prog.append(2 * ph)
        poses.append(climb_pose(ph, lean=d["lean"][i], amp=1.0 if i == 2 else 0.8))
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow, prog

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
        for cx, rx, amp in ((OX - 40, 330, np.array([110, 70, 32])), (OX + 360, 220, np.array([50, 33, 15])),
                            (OX - 380, 200, np.array([42, 28, 12]))):
            dx = (XX - cx * S) / (rx * S); dy = (YY - (top + ROW_H + 40) * S) / (320 * S)
            g = np.exp(-(dx * dx + dy * dy) * 1.4)
            row += g[..., None] * amp * 0.8
        base = np.where(inrow[..., None], row, base)
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)[..., None]
    base *= vig
    return np.asarray(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))).astype(np.int16)

BG = make_bg()
rng = np.random.default_rng(7)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(22)]

def draw_world(img, t, prog):
    """the staircase of each row, scrolled so the climber stays in place (prog = stair progress s)."""
    rw, rh = int((RX1 - RX0) * S), int(ROW_H * S)
    for i in range(3):
        s = prog[i]
        lay = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        def P(x, y):   # man units -> row-local canvas px
            return ((OX - RX0 + x * K) * S, (FLOOR_IN + y * K) * S)
        j0, j1 = math.floor(s) - 12, math.floor(s) + 12
        pts = []
        for j in range(j0, j1):
            xl = (j - s - HIPX) * RUN; y = -(j - s) * RISE
            pts += [P(xl, y + RISE), P(xl, y)]
        pts += [P((j1 - s - HIPX) * RUN, -(j1 - s) * RISE), P((j1 - s - HIPX) * RUN, 2000), P((j0 - s - HIPX) * RUN, 2000)]
        d.polygon(pts, fill=(30, 27, 28, 240))
        lw = max(2, int(4 * S))
        for j in range(j0, j1):
            xl = (j - s - HIPX) * RUN; y = -(j - s) * RISE
            x = OX + xl * K
            bright = max(0.35, 1 - abs(x - OX) / 700)      # lit near the climber, fading into darkness
            ct = tuple(int(v * bright) for v in (215, 170, 120))
            cr = tuple(int(v * bright) for v in (105, 85, 66))
            d.line([P(xl, y + RISE), P(xl, y)], fill=cr + (255,), width=lw)       # riser
            d.line([P(xl, y), P(xl + RUN, y)], fill=ct + (255,), width=lw)        # tread edge
        img.paste(lay, (int(RX0 * S), int(ROW_TOP[i] * S)), lay)
        dd = ImageDraw.Draw(img)
        dd.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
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
    return f"{int(n):,}"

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
    text_c(d, (W / 2, 280 * S), "STEPS CLIMBED", F_UNIT, (120, 120, 120))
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
