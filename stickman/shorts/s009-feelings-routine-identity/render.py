#!/usr/bin/env python3
"""Feelings vs Routine vs Identity: 365 Days Up One Road.
Three stacked rows (side view), camera follows each cyclist up a sloped mountain road under warm spotlights.
Feelings slows down and stops on day 1 (~3.8 s), puts a foot down and slumps over the bars, then lets the bike
fall and sits on the road; Routine keeps pedalling, slower each time; Identity never stops, rides out of the
saddle on day 365, red glow growing.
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
NAMES = ["FEELINGS", "ROUTINE", "IDENTITY"]
UNIT = "TOTAL KM RIDDEN"
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [500, 868, 1236]
ROW_H = 352
RX0, RX1 = 30, 1050
OX = 590                  # bottom-bracket x (design) in each row
FLOOR_IN = 262            # road surface under the bike, inside the row (design y from row top)
GRADE = math.radians(6.0) # the road climbs to the right
CG, SG, TG = math.cos(GRADE), math.sin(GRADE), math.tan(GRADE)
K = 0.58                  # man units -> design px
LW = 24                   # line width in man units (~14 design px)
HEAD_R = 44
TH, SH, TO = 105.0, 105.0, 180.0   # thigh, shin, torso
UA, FA = 82.0, 78.0                # upper arm, forearm
# bike (man units, floor y = 0, facing right / uphill)
WR = 72.0                 # wheel radius
RHUB, FHUB = (-118.0, -WR), (118.0, -WR)
BB = (0.0, -74.0)         # bottom bracket
CRANK = 32.0
SEAT = (-34.0, -228.0)    # top of the seat tube / saddle
HEADT = (86.0, -214.0)    # head tube top
BAR = (104.0, -246.0)     # handlebar grip
SCROLL = 330.0            # design px of road per crank revolution

def to_d(i, p):
    """man units (bike frame, perpendicular to the sloped road) -> design px."""
    x, y = p
    xr = x * CG + y * SG
    yr = -x * SG + y * CG
    return (OX + xr * K, ROW_TOP[i] + FLOOR_IN + yr * K)

def road_y(i, x):
    """design y of the road surface at design x in row i."""
    return ROW_TOP[i] + FLOOR_IN - (x - OX) * TG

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
# km at segment start, km/s on the counter, crank cadence (rev/s), road px per rev, torso lean (deg),
# out of the saddle (0..1), crank phase at t0
DAYS = {
    "DAY 1":   dict(start=[0.4, 0.5, 0.7],       rate=[0.05, 0.06, 0.08],  cad=[1.15, 1.15, 1.30],
                    gear=[1.0, 1.0, 1.05], lean=[44, 44, 48], stand=[0, 0, 0], off=[0.30, 0.65, 0.05]),
    "DAY 30":  dict(start=[None, 287.4, 604.9],  rate=[None, 0.07, 0.11],  cad=[None, 1.15, 1.40],
                    gear=[0, 1.0, 1.1], lean=[0, 44, 49], stand=[0, 0, 0], off=[0, 0.2, 0.55]),
    "DAY 100": dict(start=[None, 912.6, 2148.3], rate=[None, 0.05, 0.13],  cad=[None, 0.95, 1.50],
                    gear=[0, 0.85, 1.15], lean=[0, 40, 50], stand=[0, 0, 0.0], off=[0, 0.4, 0.1]),
    "DAY 365": dict(start=[None, 2391.7, 8906.5],rate=[None, 0.04, 0.16],  cad=[None, 0.80, 1.45],
                    gear=[0, 0.75, 1.25], lean=[0, 38, 54], stand=[0, 0, 1.0], off=[0, 0.7, 0.3]),
}
T_SLOW, T_STOP = 2.3, 3.8     # Feelings slows down, then stops (day 1)
T_FOOT = 4.4                  # foot down, slumped over the bars
T_SIT0, T_SIT1 = 5.0, 5.8     # lets the bike fall, sits on the road
F_DROP = T_STOP
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cI'm just not feeling it today.\u201d", 4.3, 6.85),
    "DAY 30":  (1, "\u201cSame hill. Same time.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cWhy is it still this hard?\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cTHIS IS WHO I AM.\u201d", 24.3, 27.7),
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

def pedals(ca):
    """crank angle in revolutions -> (near pedal, far pedal)."""
    a = 2 * math.pi * ca
    p1 = (BB[0] + CRANK * math.cos(a), BB[1] + CRANK * math.sin(a))
    p2 = (BB[0] - CRANK * math.cos(a), BB[1] - CRANK * math.sin(a))
    return p1, p2

def upper_body(hip, lean, hands=(BAR, BAR), head_tilt=6.0, breath=0.0):
    r = math.radians(lean)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO + breath)
    r2 = math.radians(lean + head_tilt)
    head = (neck[0] + math.sin(r2) * 52, neck[1] - math.cos(r2) * 52)
    hl, hr = hands
    return neck, head, ik(neck, hl, out=1), hl, ik(neck, hr, out=1), hr

def ride_pose(ca, lean=44.0, stand=0.0, wheel=0.0):
    fl, fr = pedals(ca)
    seated = (-30.0, -238.0)
    # out of the saddle: hips forward and over the pedal that is pushing down, bike rocks with it
    low = max(fl[1], fr[1])
    standing = (14.0, low - 196.0)
    hip = (seated[0] + (standing[0] - seated[0]) * stand, seated[1] + (standing[1] - seated[1]) * stand)
    neck, head, el, hl, er, hr = upper_body(hip, lean)
    kl = ik(hip, fl, TH, SH, out=-1)
    kr = ik(hip, fr, TH, SH, out=-1)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr, kl=kl, fl=fl, kr=kr, fr=fr,
                bike=(ca, wheel, 1.0, 0.0))

def stop_pose(ca, wheel, breath=0.0):
    """stopped: off the saddle, near foot on the road, slumped over the bars, panting."""
    p1, p2 = pedals(ca)
    up = p1 if p1[1] < p2[1] else p2
    hip = (-10.0, -204.0)
    fl = (-24.0, 0.0)
    fr = up
    neck, head, el, hl, er, hr = upper_body(hip, 64.0, head_tilt=50.0, breath=breath * 5)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr,
                kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr,
                bike=(ca, wheel, 1.0, 0.0))

SIT_DX = -300.0
def sit_pose(ca, wheel, breath=0.0, fall=1.0):
    """sitting on the road behind the fallen bike, slumped forward, arms on knees."""
    dx = SIT_DX
    hip = (-90.0 + dx, -22.0)
    neck = (-58.0 + dx, -200.0 + breath * 5)
    head = (-24.0 + dx, -244.0 + breath * 5)
    kl, kr = (5.0 + dx, -96.0), (-8.0 + dx, -90.0)
    fl, fr = (72.0 + dx, -6.0), (58.0 + dx, -6.0)
    el, er = (-18.0 + dx, -118.0), (-30.0 + dx, -112.0)
    hl, hr = (20.0 + dx, -108.0), (8.0 + dx, -102.0)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr, bike=(ca, wheel, 1.0 - 0.84 * fall, fall))

def lerp_pose(a, b, k):
    out = {n: (a[n][0] + (b[n][0] - a[n][0]) * k, a[n][1] + (b[n][1] - a[n][1]) * k) for n in a if n != "bike"}
    out["bike"] = tuple(x + (y - x) * k for x, y in zip(a["bike"], b["bike"]))
    return out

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
WHEEL_STOP = SCROLL * (PH_STOP - DAYS["DAY 1"]["off"][0]) / (WR * K)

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
                sc = SCROLL * (ph - d["off"][0])
                scroll.append(sc)
                wh = sc / (WR * K)
                ride = ride_pose(ph, lean=d["lean"][0] + 8 * (1 - cr), wheel=wh)
                if dt < T_STOP:
                    poses.append(ride)
                elif dt < T_SIT0:
                    k = ease((dt - T_STOP) / (T_FOOT - T_STOP))
                    poses.append(lerp_pose(ride, stop_pose(PH_STOP, wh, math.sin(t * 9)), k))
                else:
                    k = ease((dt - T_SIT0) / (T_SIT1 - T_SIT0))
                    fall = ease((dt - T_SIT0 - 0.1) / 0.45)
                    poses.append(lerp_pose(stop_pose(PH_STOP, wh, math.sin(t * 9)),
                                           sit_pose(PH_STOP, wh, math.sin(t * 2.0), fall), k))
            else:
                counts.append(QUIT_KM)
                scroll.append(SCROLL * (PH_STOP - DAYS["DAY 1"]["off"][0]))
                poses.append(sit_pose(PH_STOP, WHEEL_STOP, breath=math.sin(t * 2.0)))
            continue
        ph = d["off"][i] + d["cad"][i] * dt
        counts.append(km(lab, i, ph))
        sc = SCROLL * d["gear"][i] * (ph - d["off"][i]) + 400 * i
        scroll.append(sc)
        poses.append(ride_pose(ph, lean=d["lean"][i], stand=d["stand"][i], wheel=sc / (WR * K)))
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
        # far mountain ridge (very dark) above the road
        ridge = (top + 120 + 34 * np.sin(XX / S / 140.0 + i * 1.7) + 20 * np.sin(XX / S / 57.0 + i)
                 - (XX / S - OX) * TG * 1.6) * S
        row = np.where(((YY > ridge) & inrow)[..., None], row + np.array([5, 5, 7], np.float32), row)
        # asphalt below the sloped road line
        fy = (top + FLOOR_IN - (XX / S - OX) * TG) * S
        road = (YY > fy) & inrow
        row = np.where(road[..., None], row * 1.2 + np.array([7, 7, 9], np.float32), row)
        base = np.where(inrow[..., None], row, base)
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)[..., None]
    base *= vig
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i in range(3):
        xa, xb = RX0 + 4, RX1 - 4
        d.line([(xa * S, road_y(i, xa) * S), (xb * S, road_y(i, xb) * S)], fill=(78, 68, 56), width=max(2, int(4 * S)))
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16)

BG = make_bg()
rng = np.random.default_rng(9)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(20)]

def draw_world(img, t, scroll):
    """centre-line dashes, roadside posts with amber reflectors and km stones, scrolling downhill."""
    d = ImageDraw.Draw(img)
    span = RX1 - RX0
    for i in range(3):
        top = ROW_TOP[i]
        sc = scroll[i] * CG
        ybot = top + ROW_H - 3
        # lane dashes on the asphalt (parallel to the road)
        for k in range(-1, 10):
            x = RX0 + ((k * 150 - sc) % (span + 150)) - 75
            x0, x1 = max(RX0 + 2, x), min(RX1 - 2, x + 70)
            if x1 > x0:
                ya, yb = road_y(i, x0) + 46, road_y(i, x1) + 46
                if max(ya, yb) < ybot:
                    d.line([(x0 * S, ya * S), (x1 * S, yb * S)], fill=(84, 76, 62), width=max(2, int(6 * S)))
        # roadside posts behind the road, every 260 px
        for k in range(-1, 6):
            x = RX0 + ((k * 260 - sc + 60) % (span + 260)) - 130
            if RX0 + 10 < x < RX1 - 10:
                yr = road_y(i, x) - 6
                d.line([(x * S, yr * S), (x * S, (yr - 78) * S)], fill=(52, 48, 44), width=max(2, int(8 * S)))
                d.rectangle([(x - 4) * S, (yr - 74) * S, (x + 4) * S, (yr - 58) * S], fill=(150, 90, 30))
    return img

def bike_pts(i, bk):
    """bike drawing in design px: list of (polyline, width factor). bk = (crank, wheel angle, squash, fall)."""
    ca, wa, f, _ = bk
    def P(p): return to_d(i, (p[0], p[1] * f))
    lines = []
    for hub in (RHUB, FHUB):
        ring = [P((hub[0] + WR * math.cos(a), hub[1] + WR * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 33)]
        lines.append((ring, 0.55))
        for s in range(3):                      # spokes turn with the wheel
            a = wa + s * math.pi / 3
            lines.append(([P((hub[0] - WR * 0.92 * math.cos(a), hub[1] - WR * 0.92 * math.sin(a))),
                           P((hub[0] + WR * 0.92 * math.cos(a), hub[1] + WR * 0.92 * math.sin(a)))], 0.18))
    for a_, b_ in ((SEAT, BB), (BB, RHUB), (RHUB, (SEAT[0] + 6, SEAT[1] + 22)), (BB, HEADT),
                   ((SEAT[0] + 4, SEAT[1] + 16), HEADT), (HEADT, FHUB), (HEADT, BAR)):
        lines.append(([P(a_), P(b_)], 0.6))
    lines.append(([P((SEAT[0] - 26, SEAT[1] - 6)), P((SEAT[0] + 22, SEAT[1] - 6))], 0.75))   # saddle
    p1, p2 = pedals(ca)
    lines.append(([P(p2), P(BB), P(p1)], 0.45))                                            # crank arms
    return lines

# ---------------------------------------------------------------- drawing
def draw_man(d, i, p, k, bike=True):
    """draw stickman p (man units) of row i, with his bike, onto ImageDraw d; k = design->canvas."""
    w = int(LW * K * k)
    def dot(c, ww):
        d.ellipse([c[0] * k - ww / 2, c[1] * k - ww / 2, c[0] * k + ww / 2, c[1] * k + ww / 2], fill=255)
    if bike:
        for pts, wf in bike_pts(i, p["bike"]):
            ww = max(2, int(w * wf))
            d.line([(x * k, y * k) for x, y in pts], fill=255, width=ww, joint="curve")
            dot(pts[0], ww); dot(pts[-1], ww)
    q = {n: to_d(i, v) for n, v in p.items() if n != "bike"}
    def ln(a, b):
        d.line([(a[0] * k, a[1] * k), (b[0] * k, b[1] * k)], fill=255, width=w)
        dot(a, w); dot(b, w)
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
            draw_man(do, i, p, k, bike=False)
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
