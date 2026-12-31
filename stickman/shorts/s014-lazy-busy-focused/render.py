#!/usr/bin/env python3
"""Lazy vs Busy vs Focused: 365 Days Chopping One Giant Tree.
Three stacked rows (side view). Each stickman stands in front of a giant tree trunk and swings an axe:
wind-up over the shoulder, swing down, the blade bites into the cut, wood chips fly. Lazy slows down,
leaves the axe stuck in the tree at ~3.4 s and sits down on the ground; Busy hacks at three different
heights so his cuts stay shallow and he barely fells a tree; Focused hits the same cut every swing, gets
faster, felled-tree stumps pile up around him, red glow growing.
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
NAMES = ["LAZY", "BUSY", "FOCUSED"]
UNIT = "TOTAL AXE SWINGS"
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [522, 880, 1238]
ROW_H = 345
RX0, RX1 = 30, 1050
OX = 250                  # man x (design) in each row
GROUND_IN = 282           # ground height inside the row (design y from row top)
K = 0.44                  # man units -> design px
LW = 30                   # line width in man units
HEAD_R = 46
TH, SH, TO = 105.0, 105.0, 180.0   # thigh, shin, torso
UA, FA = 82.0, 78.0                # upper arm, forearm
ARM = UA + FA
L_AXE = 200.0             # hands -> blade edge (man units)
TRUNK_L = 306.0           # bark surface of the giant tree (man units)
TRUNK_W = 360.0
NOTCH_Y = -276.0          # height of the main cut
D_REF = 100.0             # notch depth at which the man stands at hx = 0
BUSY_DY = [-55.0, 0.0, 18.0]   # Busy hacks at three different heights
CUT = 1.6                 # notch depth added per hit (man units)
CUT_BUSY = 1.3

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
# swings at segment start, cadence (swings/s), phase at t0, notch depth(s) at t0
DAYS = {
    "DAY 1":   dict(start=[3, 4, 6],             cad=[0.85, 0.95, 1.1],  off=[0.46, 0.2, 0.62],
                    depth=[18, [8, 6, 10], 22]),
    "DAY 30":  dict(start=[None, 8940, 14760],   cad=[None, 0.95, 1.3],  off=[0, 0.5, 0.1],
                    depth=[None, [40, 52, 34], 140]),
    "DAY 100": dict(start=[None, 27310, 61480],  cad=[None, 0.8, 1.45],  off=[0, 0.2, 0.6],
                    depth=[None, [70, 58, 82], 90]),
    "DAY 365": dict(start=[None, 88920, 247350], cad=[None, 0.68, 1.6],  off=[0, 0.85, 0.3],
                    depth=[None, [95, 110, 88], 205]),
}
# trees already felled (stumps standing around) per segment
DONE = {"DAY 1": [0, 0, 0], "DAY 30": [0, 0, 4], "DAY 100": [0, 1, 7], "DAY 365": [0, 2, 10]}
T_SLOW, T_STOP = 2.2, 3.4     # Lazy slows down, then stops with the axe stuck in the tree (day 1)
T_DROP = 3.9                  # lets go of the axe
T_SIT0, T_SIT1 = 4.0, 5.0     # sits down on the ground
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cI'll finish it tomorrow\u2026\u201d", 4.4, 6.85),
    "DAY 30":  (1, "\u201cSo much to do!\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cWhy is nothing done?\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cSAME CUT. EVERY DAY.\u201d", 24.3, 27.7),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

EASES = {"io": ease, "in": lambda x: min(1.0, max(0.0, x)) ** 2, "lin": lambda x: min(1.0, max(0.0, x)),
         "out": lambda x: 1 - (1 - min(1.0, max(0.0, x))) ** 2}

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

def body(lean, drop, hx=0.0):
    hip = (hx - 0.4 * drop, -196.0 + drop)
    r = math.radians(lean)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO)
    head = (neck[0] + math.sin(r) * 50 + 8, neck[1] - 56 + 10 * math.sin(r))
    sh = (neck[0], neck[1] + 12)
    return hip, neck, head, sh

def legs(hip, fl, fr):
    return dict(kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)

U_HIT = 0.78
IMP_LEAN, IMP_DROP = 24.0, 12.0

def hx_for(D):
    return D - D_REF

def chop_pose(ph, D, dy=0.0):
    """one swing per cycle into a notch of depth D at height NOTCH_Y+dy.
    returns pose, axe (handle end, angle deg), u"""
    n = math.floor(ph); u = ph - n
    hx = hx_for(D)
    _, _, _, sh_i = body(IMP_LEAN, IMP_DROP, hx)
    tgt = (TRUNK_L + D - L_AXE, NOTCH_Y + dy)
    rel_i = (tgt[0] - sh_i[0], tgt[1] - sh_i[1])
    ready = (rel_i[0] - 38, rel_i[1] - 12)
    ks = [(0.00, ready, -14, 18, 8, "io"),
          (0.40, (-55.0, -142.0), -205, -4, 0, "io"),
          (0.50, (-55.0, -142.0), -205, -4, 0, "in"),
          (0.66, (35.0, -135.0), -78, 8, 2, "lin"),
          (U_HIT, rel_i, 0, IMP_LEAN, IMP_DROP, "out"),
          (0.88, rel_i, 0, IMP_LEAN, IMP_DROP, "io"),
          (1.00, ready, -14, 18, 8, "io")]
    for a, b in zip(ks, ks[1:]):
        if a[0] <= u <= b[0]:
            k = EASES[b[5]]((u - a[0]) / (b[0] - a[0])) if b[0] > a[0] else 1
            rel = (a[1][0] + (b[1][0] - a[1][0]) * k, a[1][1] + (b[1][1] - a[1][1]) * k)
            th = a[2] + (b[2] - a[2]) * k
            lean = a[3] + (b[3] - a[3]) * k
            drop = a[4] + (b[4] - a[4]) * k
            break
    if u >= U_HIT and u <= 0.88:      # small recoil shake at impact
        q = (u - U_HIT) / (0.88 - U_HIT)
        th += 3.0 * math.sin(q * math.pi * 3) * (1 - q)
    hip, neck, head, sh = body(lean, drop, hx)
    H = (sh[0] + rel[0], sh[1] + rel[1])
    a = math.radians(th)
    up = (H[0] + 34 * math.cos(a), H[1] + 34 * math.sin(a))   # upper hand further up the handle
    p = dict(head=head, neck=neck, hip=hip, sh=sh,
             el=ik(sh, up, out=1), hl=up, er=ik(sh, H, out=1), hr=H,
             **legs(hip, (hx - 60.0, 0.0), (hx + 62.0, 0.0)))
    return p, (H, th), u

def stand_pose(hx):
    hip, neck, head, sh = body(4, 0, hx)
    hl = (sh[0] + 20, sh[1] + 150); hr = (sh[0] - 6, sh[1] + 152)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
                **legs(hip, (hx - 40.0, 0.0), (hx + 40.0, 0.0)))

def sit_pose(hx, t):
    """sitting on the ground, leaning back on both hands, legs out towards the tree, slow breathing"""
    b = math.sin(t * 2.0)
    hip = (hx - 70.0, -34.0)
    r = math.radians(-22 + 2 * b)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO + 3 * b)
    sh = (neck[0], neck[1] + 12)
    head = (neck[0] - 6, neck[1] - 54)
    hl = (hip[0] - 78, -6.0); hr = (hip[0] - 56, -6.0)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=-1), hl=hl, er=ik(sh, hr, out=-1), hr=hr,
                **legs(hip, (hip[0] + 150, 0.0), (hip[0] + 120, -2.0)))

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

def hits(lab, i, ph):
    return math.floor(ph - U_HIT) - math.floor(DAYS[lab]["off"][i] - U_HIT)

QUIT_HITS = hits("DAY 1", 0, PH_STOP)
QUIT_N = DAYS["DAY 1"]["start"][0] + QUIT_HITS
QUIT_D = DAYS["DAY 1"]["depth"][0] + CUT * QUIT_HITS
_, STUCK_AXE, _ = chop_pose(PH_STOP, QUIT_D)
STUCK_AXE = ((TRUNK_L + QUIT_D - L_AXE * math.cos(math.radians(-7)), NOTCH_Y - L_AXE * math.sin(math.radians(-7))), -7.0)

def notches(lab, i, nh):
    """list of (y, depth) after nh hits in this segment"""
    d = DAYS[lab]["depth"][i]
    if i == 1:
        cnt = [nh // 3 + (1 if k < nh % 3 else 0) for k in range(3)]
        return [(NOTCH_Y + BUSY_DY[k], d[k] + CUT_BUSY * cnt[k]) for k in range(3)]
    return [(NOTCH_Y, d + CUT * nh)]

def hit_times(lab, i, t0, t):
    """times of hits in this segment up to t (only for steady cadence)"""
    d = DAYS[lab]; c = d["cad"][i]; off = d["off"][i]
    out = []
    n = math.floor(off - U_HIT) + 1
    while True:
        th = t0 + (n + U_HIT - off) / c
        if th > t:
            break
        if th >= t0:
            out.append((th, n))
        n += 1
    return out[-2:]

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow, notches[3], axes[3], chips[3]"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None, None, None, None
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts, nts, axes, chips = [], [], [], [], []
    for i in range(3):
        if i == 0:
            ch = []
            if lab == "DAY 1" and dt < T_STOP:
                ph = quit_phase(dt)
                nh = hits(lab, 0, ph)
                D = d["depth"][0] + CUT * nh
                p, ax, u = chop_pose(ph, D - (CUT if u_after(ph) else 0))
                cnt = d["start"][0] + nh
                if dt < T_SLOW + 0.6:
                    ch = hit_times(lab, 0, t0, t)
                nts.append([(NOTCH_Y, D)])
            else:
                hx = hx_for(QUIT_D)
                _, ax_imp, _ = chop_pose(PH_STOP, QUIT_D - CUT)
                if lab == "DAY 1" and dt < T_SIT0:
                    base, _, _ = chop_pose(PH_STOP, QUIT_D - CUT)
                    k = ease((dt - T_STOP) / (T_DROP - T_STOP))
                    p = lerp_pose(base, stand_pose(hx), k)
                    ka = ease((dt - T_STOP) / 0.3)
                    ax = ((ax_imp[0][0] + (STUCK_AXE[0][0] - ax_imp[0][0]) * ka,
                           ax_imp[0][1] + (STUCK_AXE[0][1] - ax_imp[0][1]) * ka),
                          ax_imp[1] + (STUCK_AXE[1] - ax_imp[1]) * ka)
                else:
                    k = ease((dt - T_SIT0) / (T_SIT1 - T_SIT0)) if lab == "DAY 1" else 1.0
                    p = lerp_pose(stand_pose(hx), sit_pose(hx, t), k)
                    ax = STUCK_AXE
                cnt = QUIT_N
                nts.append([(NOTCH_Y, QUIT_D)])
            poses.append(p); counts.append(cnt); axes.append(ax); chips.append(ch)
            continue
        ph = d["off"][i] + d["cad"][i] * dt
        nh = hits(lab, i, ph)
        nt = notches(lab, i, nh)
        if i == 1:
            nxt = nh % 3                       # the notch the coming swing goes into
            if u_after(ph):
                nxt = (nh - 1) % 3             # still in the one just hit
            y, D = nt[nxt]
            if u_after(ph):
                D -= CUT_BUSY
            p, ax, u = chop_pose(ph, D, BUSY_DY[nxt])
        else:
            D = nt[0][1] - (CUT if u_after(ph) else 0)
            p, ax, u = chop_pose(ph, D)
        poses.append(p); axes.append(ax); nts.append(nt)
        chips.append(hit_times(lab, i, t0, t))
        counts.append(d["start"][i] + nh)
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow, nts, axes, chips

def u_after(ph):
    """True between the hit and the end of the cycle (the blade is resting in the notch it just deepened)"""
    return (ph - math.floor(ph)) >= U_HIT

# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
LIGHTS = ((OX + 120, 330, 1.0), (OX + 560, 260, 0.55), (OX - 200, 200, 0.45))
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
rng = np.random.default_rng(14)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(20)]
BARK = (98, 64, 36)
WOOD = (226, 184, 120)

def stump_slots():
    """x (design px), width, height of the felled-tree stumps per segment and row"""
    tl = OX + (TRUNK_L - 110) * K
    tr = OX + (TRUNK_L + TRUNK_W) * K
    slots = [58.0, 112.0] + [tr + 52 + 54 * j for j in range(9)]
    slots = [x for x in slots if x < RX1 - 30]
    out = {}
    for lab, ns in DONE.items():
        out[lab] = []
        for i, n in enumerate(ns):
            r = np.random.default_rng(200 + i * 5 + len(lab))
            right = [x for x in slots if x > tr]
            pick = right[:n] if n <= len(right) else right + [58.0, 112.0][:n - len(right)]
            out[lab].append([(x + float(r.uniform(-6, 6)), float(r.uniform(44, 58)), float(r.uniform(40, 72)))
                             for x in pick])
    return out

STUMPS = stump_slots()

def shade(c, g):
    return tuple(min(255, int(v * g)) for v in c)

def draw_stump(d, m, cx, yb, w, h, g):
    x0, x1 = cx - w / 2, cx + w / 2
    d.rectangle([x0 * S, (yb - h) * S, x1 * S, yb * S], fill=shade(BARK, g * 0.9))
    m.rectangle([x0 * S, (yb - h - 6) * S, x1 * S, yb * S], fill=255)
    e = 6.0
    d.ellipse([x0 * S, (yb - h - e) * S, x1 * S, (yb - h + e) * S], fill=shade(WOOD, g), outline=shade(BARK, g * 0.7),
              width=max(1, int(1.5 * S)))
    for rr in (0.62, 0.32):
        d.ellipse([(cx - w / 2 * rr) * S, (yb - h - e * rr) * S, (cx + w / 2 * rr) * S, (yb - h + e * rr) * S],
                  outline=shade((170, 124, 70), g), width=max(1, int(1.2 * S)))
    m.ellipse([x0 * S, (yb - h - e) * S, x1 * S, (yb - h + e) * S], fill=255)

def draw_trunk(d, m, i, nts):
    top = ROW_TOP[i] + 4
    yb = ROW_TOP[i] + GROUND_IN
    xl = OX + TRUNK_L * K; xr = xl + TRUNK_W * K
    # root flare
    for sx, dx in ((xl, -1), (xr, 1)):
        poly = [(sx * S, (yb - 40) * S), ((sx + dx * 26) * S, yb * S), (sx * S, yb * S)]
        d.polygon(poly, fill=BARK); m.polygon(poly, fill=255)
    d.rectangle([xl * S, top * S, xr * S, yb * S], fill=BARK)
    m.rectangle([xl * S, top * S, xr * S, yb * S], fill=255)
    r = np.random.default_rng(31 + i)
    for j in range(11):                    # bark grooves
        x = xl + 8 + (xr - xl - 16) * (j + r.uniform(0.1, 0.9)) / 11
        y0 = top + r.uniform(0, 60); y1 = yb - r.uniform(0, 30)
        d.line([x * S, y0 * S, (x + r.uniform(-4, 4)) * S, y1 * S], fill=(66, 42, 22), width=max(1, int(2.2 * S)))
    d.rectangle([(xr - 14) * S, top * S, xr * S, yb * S], fill=(72, 46, 26))      # shaded side
    for (y, D) in nts:                     # the cuts
        D = max(4.0, D)
        mh = 0.42 * D + 16
        ax, ay = to_d(i, (TRUNK_L + D, y))
        p_top = to_d(i, (TRUNK_L, y - mh))
        p_bot = to_d(i, (TRUNK_L, y + 0.28 * mh))
        tri = [(p_top[0] * S, p_top[1] * S), ((ax) * S, (ay - 1.5) * S), (ax * S, (ay + 1.5) * S), (p_bot[0] * S, p_bot[1] * S)]
        d.polygon(tri, fill=WOOD)
        inner = [(p_top[0] * S, p_top[1] * S), (ax * S, (ay - 1.5) * S), ((p_top[0] + (ax - p_top[0]) * 0.1) * S, ((p_top[1] + p_bot[1]) / 2) * S)]
        d.polygon(inner, fill=(250, 214, 150))
        d.line([(p_bot[0] * S, p_bot[1] * S), (ax * S, (ay + 1.5) * S)], fill=(140, 96, 50), width=max(1, int(2 * S)))

def draw_axe(d, m, i, ax):
    (hx_, hy_), th = ax
    a = math.radians(th)
    dx, dy = math.cos(a), math.sin(a)
    nx, ny = -dy, dx
    tip = (hx_ + L_AXE * dx, hy_ + L_AXE * dy)
    b0 = to_d(i, (hx_ - 14 * dx, hy_ - 14 * dy)); b1 = to_d(i, (tip[0] - 20 * dx, tip[1] - 20 * dy))
    d.line([b0[0] * S, b0[1] * S, b1[0] * S, b1[1] * S], fill=(176, 122, 62), width=max(2, int(5.5 * S)))
    m.line([b0[0] * S, b0[1] * S, b1[0] * S, b1[1] * S], fill=255, width=max(2, int(5.5 * S)))
    pts = [(tip[0] + nx * 34, tip[1] + ny * 34), (tip[0] - nx * 26, tip[1] - ny * 26),
           (tip[0] - dx * 34 - nx * 10, tip[1] - dy * 34 - ny * 10), (tip[0] - dx * 34 + nx * 14, tip[1] - dy * 34 + ny * 14)]
    q = [to_d(i, pp) for pp in pts]
    q = [(x * S, y * S) for x, y in q]
    d.polygon(q, fill=(176, 182, 192), outline=(90, 94, 104)); m.polygon(q, fill=255)
    e0 = to_d(i, pts[0]); e1 = to_d(i, pts[1])
    d.line([e0[0] * S, e0[1] * S, e1[0] * S, e1[1] * S], fill=(240, 244, 250), width=max(1, int(2 * S)))

def draw_chips(d, m, i, t, chips, nts):
    for th, n in chips:
        tau = t - th
        if tau < 0 or tau > 0.5:
            continue
        r = np.random.default_rng(int(n) * 7 + i * 101 + 5)
        y = nts[0][0] if len(nts) == 1 else nts[(n - 1) % 3][0] if i == 1 else nts[0][0]
        for c in range(6):
            vx = -r.uniform(250, 650); vy = -r.uniform(150, 600)
            x = TRUNK_L + vx * tau; yy = y + vy * tau + 1600 * tau * tau
            if yy > -4:
                continue
            px, py = to_d(i, (x, yy))
            s_ = r.uniform(3, 6) * (1 - tau * 0.8)
            ang = r.uniform(0, 6.28) + tau * 18
            pts = [(px + math.cos(ang + k_ * 2.1) * s_ * (1.4 if k_ == 0 else 0.8),
                    py + math.sin(ang + k_ * 2.1) * s_ * (1.4 if k_ == 0 else 0.8)) for k_ in range(3)]
            pts = [(a * S, b * S) for a, b in pts]
            d.polygon(pts, fill=(250, 214, 150)); m.polygon(pts, fill=255)

def draw_world(t, lab, nts, axes, chips):
    """stumps of felled trees, the giant tree with its cuts, the axe and flying wood chips.
    returns (rgb layer, alpha mask) to be lit by LIGHT."""
    lay = Image.new("RGB", (W, H), (0, 0, 0))
    msk = Image.new("L", (W, H), 0)
    d, m = ImageDraw.Draw(lay), ImageDraw.Draw(msk)
    for i in range(3):
        yb = ROW_TOP[i] + GROUND_IN
        for (x, w, h) in STUMPS[lab][i]:
            draw_stump(d, m, x, yb, w, h, 0.85)
        draw_trunk(d, m, i, nts[i])
        draw_axe(d, m, i, axes[i])
        draw_chips(d, m, i, t, chips[i], nts[i])
    rgb = np.asarray(lay).astype(np.float32) * np.clip(LIGHT, 0, 1.6)[..., None]
    return rgb, np.asarray(msk).astype(np.float32)[..., None] / 255.0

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
    s, lab, poses, counts, glow, nts, axes, chips = state(t)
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
    rgb, a_w = draw_world(t, lab, nts, axes, chips)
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
    ts = [0.0, 2.6, 3.6, 6.0, 10.0, 18.0, 25.0, 29.5]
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
