#!/usr/bin/env python3
"""Never vs Someday vs Today: 365 Days Climbing One Rope.
Three stacked rows (side view). Each stickman climbs a thick rope that hangs out of the darkness, the camera
follows him up (wall planks and the 1 m tape marks on the rope scroll down). Climbing cycle: knees tuck and the
feet clamp higher on the rope, legs stand up while the arms pull, then the hands go hand-over-hand higher.
Never slows, stops at ~3.4 s hanging, slides back down to the mat and sits on the floor; Someday climbs slower
every segment; Today climbs faster, red glow growing.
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
NAMES = ["NEVER", "SOMEDAY", "TODAY"]
UNIT = "TOTAL METERS CLIMBED"
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [522, 880, 1238]
ROW_H = 345
RX0, RX1 = 30, 1050
OX = 450                  # man hip x (design) in each row
CAM_IN = 240              # design y (from row top) of the camera reference height
K = 0.50                  # man units -> design px
LW = 30                   # line width in man units
HEAD_R = 46
TH, SH, TO = 105.0, 105.0, 180.0   # thigh, shin, torso
UA, FA = 82.0, 78.0                # upper arm, forearm
ROPE = 112.0              # rope x (man units, hip at x = 0)
STEP = 135.0              # height gained per climbing cycle (man units) = 0.5 m
PPM = 270.0               # man units per meter
CAM_FLOOR = -(290 - CAM_IN) / K    # camera when the floor sits at row y 290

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
# meters at segment start, cadence (cycles/s), phase at t0, hip height (world y) at phase 0
DAYS = {
    "DAY 1":   dict(start=[0.8, 1.0, 1.4],          cad=[0.78, 0.85, 1.0],  off=[0.2, 0.5, 0.62],
                    base=[-250.0, -300.0, -330.0]),
    "DAY 30":  dict(start=[None, 1184.5, 3521.0],   cad=[None, 0.78, 1.15], off=[0, 0.45, 0.1],
                    base=[None, -3000.0, -3000.0]),
    "DAY 100": dict(start=[None, 3946.0, 12162.5],  cad=[None, 0.64, 1.3],  off=[0, 0.2, 0.6],
                    base=[None, -3000.0, -3000.0]),
    "DAY 365": dict(start=[None, 14283.5, 44637.0], cad=[None, 0.54, 1.45], off=[0, 0.85, 0.3],
                    base=[None, -3000.0, -3000.0]),
}
T_SLOW, T_STOP = 2.0, 3.4     # Never slows down, then stops hanging on the rope (day 1)
T_HANG = 3.75                 # hangs with straight arms, legs dangling
T_SLIDE = 4.7                 # slid back down, feet on the mat
T_LET = 4.8                   # lets go of the rope
T_SIT0, T_SIT1 = 5.25, 6.0    # sits down on the floor
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cToo high for me\u2026\u201d", 4.5, 6.85),
    "DAY 30":  (1, "\u201cI'll go harder someday.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cMaybe next month\u2026\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cNOT SOMEDAY. TODAY.\u201d", 24.3, 27.7),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses (man units, world y up negative, floor y = 0, facing right)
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

def upper(hip, lean):
    r = math.radians(lean)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO)
    head = (neck[0] + math.sin(r) * 50 + 14, neck[1] - 54)
    sh = (neck[0] + math.sin(r) * 10, neck[1] + 12)
    return neck, head, sh

def assemble(hip, lean, hl, hr, fl, fr):
    neck, head, sh = upper(hip, lean)
    return dict(head=head, neck=neck, hip=hip, sh=sh,
                el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
                kl=ik(hip, fl, TH, SH, out=-1), fl=fl, kr=ik(hip, fr, TH, SH, out=-1), fr=fr)

G_HI, G_LO = 298.0, 262.0     # hand grips above the hip at the start of a cycle
FOOT = 178.0                  # clamped feet below the hip at the start of a cycle

def hip_y(ph, base):
    n = math.floor(ph); u = ph - n
    return base - STEP * n - STEP * ease((u - 0.3) / 0.35)

def climb_pose(ph, base):
    """one climbing cycle per phase unit: tuck (feet up), stand (body up, arms pull), two hand reaches."""
    n = math.floor(ph); u = ph - n
    Y0 = base - STEP * n
    Y1 = Y0 - STEP
    tuck = ease(u / 0.3)
    rise = ease((u - 0.3) / 0.35)
    Y = Y0 - STEP * rise
    lean = 7.0 - 9.0 * tuck * (1 - rise) + 4.0 * rise * (1 - ease((u - 0.65) / 0.35))
    hip = (-6.0 * tuck * (1 - rise), Y)
    # feet: slide up the rope during the tuck, clamp during the stand
    fy = Y0 + FOOT - STEP * tuck
    lift = math.sin(math.pi * min(1.0, u / 0.3)) * 14 if u < 0.3 else 0.0
    fl = (ROPE - 8 + lift, fy)
    fr = (ROPE + 6 + lift, fy + 10)
    # hands leapfrog: the lower hand jumps above the top one, then the old top hand follows
    top_now, low_now = Y0 - G_HI, Y0 - G_LO
    a1 = ease((u - 0.65) / 0.17)       # lower hand reaches to the new top grip
    a2 = ease((u - 0.82) / 0.18)       # old top hand moves to the new lower grip
    y_a = low_now + ((Y1 - G_HI) - low_now) * a1
    y_b = top_now + ((Y1 - G_LO) - top_now) * a2
    h_a = (ROPE - 22 * math.sin(math.pi * a1), y_a)
    h_b = (ROPE - 22 * math.sin(math.pi * a2), y_b)
    if n % 2 == 0:
        hl, hr = h_b, h_a
    else:
        hl, hr = h_a, h_b
    return assemble(hip, lean, hl, hr, fl, fr)

def hang_pose(Y, t):
    """dead hang: straight arms, legs dangling a little, slow swing"""
    sw = math.sin(t * 2.4) * 6
    hip = (6.0 + sw, Y)
    hl = (ROPE, Y - 290); hr = (ROPE, Y - 262)
    fl = (26.0 + sw * 2, Y + 204); fr = (50.0 + sw * 2, Y + 196)
    return assemble(hip, 5.0, hl, hr, fl, fr)

def slide_pose(Y):
    """sliding down: hands loosely on the rope above, feet wrapped on the rope below"""
    hip = (8.0, Y)
    hl = (ROPE, Y - 250); hr = (ROPE, Y - 222)
    fl = (ROPE - 20, Y + 150); fr = (ROPE - 4, Y + 164)
    return assemble(hip, 6.0, hl, hr, fl, fr)

def stand_pose(hx):
    hip = (hx, -196.0)
    neck, head, sh = upper(hip, 3)
    hl = (sh[0] + 22, sh[1] + 150); hr = (sh[0] - 4, sh[1] + 152)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=1), hl=hl, er=ik(sh, hr, out=1), hr=hr,
                kl=ik(hip, (hx - 40.0, 0.0), TH, SH, out=-1), fl=(hx - 40.0, 0.0),
                kr=ik(hip, (hx + 40.0, 0.0), TH, SH, out=-1), fr=(hx + 40.0, 0.0))

def sit_pose(hx, t):
    """sitting on the mat, leaning back on both hands, legs out towards the rope, slow breathing"""
    b = math.sin(t * 2.0)
    hip = (hx - 70.0, -34.0)
    r = math.radians(-22 + 2 * b)
    neck = (hip[0] + math.sin(r) * TO, hip[1] - math.cos(r) * TO + 3 * b)
    sh = (neck[0], neck[1] + 12)
    head = (neck[0] - 4, neck[1] - 54)
    hl = (hip[0] - 78, -6.0); hr = (hip[0] - 56, -6.0)
    return dict(head=head, neck=neck, hip=hip, sh=sh, el=ik(sh, hl, out=-1), hl=hl, er=ik(sh, hr, out=-1), hr=hr,
                kl=ik(hip, (hip[0] + 150, 0.0), TH, SH, out=-1), fl=(hip[0] + 150, 0.0),
                kr=ik(hip, (hip[0] + 120, -2.0), TH, SH, out=-1), fr=(hip[0] + 120, -2.0))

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
def cam_track(ph, base):
    return base - STEP * ph + 0.475 * STEP

D1 = DAYS["DAY 1"]
Y_STOP = hip_y(PH_STOP, D1["base"][0])
CAM_STOP = cam_track(PH_STOP, D1["base"][0])
QUIT_N = D1["start"][0] + (D1["base"][0] - Y_STOP - (D1["base"][0] - hip_y(D1["off"][0], D1["base"][0]))) / PPM
Y_LAND = -FOOT + 14           # hip when the feet touch the mat

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow, cams[3]"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None, None
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts, cams = [], [], []
    for i in range(3):
        if i == 0:
            if lab == "DAY 1" and dt < T_STOP:
                ph = quit_phase(dt)
                p = climb_pose(ph, d["base"][0])
                Y = hip_y(ph, d["base"][0])
                cam = cam_track(ph, d["base"][0])
                cnt = d["start"][0] + (hip_y(d["off"][0], d["base"][0]) - Y) / PPM
            elif lab == "DAY 1" and dt < T_LET:
                if dt < T_HANG:
                    Y = Y_STOP
                    k = ease((dt - T_STOP) / (T_HANG - T_STOP))
                    p = lerp_pose(climb_pose(PH_STOP, D1["base"][0]), hang_pose(Y, t), k)
                else:
                    k = ease((dt - T_HANG) / (T_SLIDE - T_HANG))
                    Y = Y_STOP + (Y_LAND - Y_STOP) * k
                    kk = ease((dt - T_HANG) / 0.3)
                    p = lerp_pose(hang_pose(Y, t), slide_pose(Y), kk)
                cam = CAM_STOP + (Y - Y_STOP)
                cnt = QUIT_N
            else:
                hx = 0.0
                if lab == "DAY 1" and dt < T_SIT0:
                    p = lerp_pose(slide_pose(Y_LAND), stand_pose(hx), ease((dt - T_LET) / (T_SIT0 - T_LET)))
                else:
                    k = ease((dt - T_SIT0) / (T_SIT1 - T_SIT0)) if lab == "DAY 1" else 1.0
                    if lab == "DAY 1" and dt < T_SIT0 + 0.0001:
                        k = 0.0
                    base = lerp_pose(slide_pose(Y_LAND), stand_pose(hx), 1.0)
                    p = lerp_pose(base, sit_pose(hx, t), k)
                cam = CAM_STOP + (Y_LAND - Y_STOP)
                cnt = QUIT_N
            poses.append(p); counts.append(cnt); cams.append(min(cam, CAM_FLOOR))
            continue
        ph = d["off"][i] + d["cad"][i] * dt
        p = climb_pose(ph, d["base"][i])
        Y = hip_y(ph, d["base"][i])
        poses.append(p)
        cams.append(min(cam_track(ph, d["base"][i]), CAM_FLOOR))
        counts.append(d["start"][i] + (hip_y(d["off"][i], d["base"][i]) - Y) / PPM)
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow, cams

# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
LIGHTS = ((OX + 40, 330, 1.0), (OX + 420, 260, 0.5), (OX - 330, 240, 0.5))
INROW = np.zeros((H, W), np.float32)
def make_bg():
    base = np.zeros((H, W, 3), np.float32) + np.array([6, 6, 8], np.float32)
    light = np.full((H, W), 0.35, np.float32)
    for i in range(3):
        top = ROW_TOP[i]
        y0, y1 = int(top * S), int((top + ROW_H) * S)
        x0, x1 = int(RX0 * S), int(RX1 * S)
        inrow = np.zeros((H, W), bool); inrow[y0 + 2:y1 - 2, x0 + 2:x1 - 2] = True
        INROW[inrow] = 1.0
        row = np.zeros((H, W, 3), np.float32) + np.array([8, 8, 10], np.float32)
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
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16), light

BG, LIGHT = make_bg()
rng = np.random.default_rng(15)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(20)]
ROPE_C = (206, 168, 110)
ROPE_D = (140, 104, 60)

def draw_world(cams):
    """wall planks, floor + mat (when the camera is low) and the rope, per row, following the camera.
    returns (rgb layer, alpha mask) to be lit by LIGHT."""
    lay = Image.new("RGB", (W, H), (0, 0, 0))
    msk = Image.new("L", (W, H), 0)
    d, m = ImageDraw.Draw(lay), ImageDraw.Draw(msk)
    for i in range(3):
        top = ROW_TOP[i]; cam = cams[i]
        def sy(yw):
            return top + CAM_IN + (yw - cam) * K
        # wall planks every 0.5 m with staggered seams
        w0 = cam - (CAM_IN + 20) / K; w1 = cam + (ROW_H - CAM_IN + 20) / K
        j0 = math.floor(w0 / STEP); j1 = math.ceil(w1 / STEP)
        for j in range(j0, j1 + 1):
            yw = j * STEP
            if yw > 0:
                continue
            y = sy(yw)
            d.line([RX0 * S, y * S, RX1 * S, y * S], fill=(44, 36, 28), width=max(1, int(2.5 * S)))
            m.line([RX0 * S, y * S, RX1 * S, y * S], fill=255, width=max(1, int(2.5 * S)))
            for q in range(6):
                x = RX0 + 90 + 190 * q + (95 if j % 2 else 0)
                y2 = sy(yw + STEP)
                d.line([x * S, y * S, x * S, min(y2, sy(0)) * S], fill=(36, 30, 24), width=max(1, int(2 * S)))
                m.line([x * S, y * S, x * S, min(y2, sy(0)) * S], fill=255, width=max(1, int(2 * S)))
        # floor + crash mat
        fy = sy(0.0)
        if fy < top + ROW_H:
            d.rectangle([RX0 * S, fy * S, RX1 * S, (top + ROW_H) * S], fill=(30, 24, 16)); m.rectangle([RX0 * S, fy * S, RX1 * S, (top + ROW_H) * S], fill=255)
            d.line([RX0 * S, fy * S, RX1 * S, fy * S], fill=(70, 58, 38), width=max(1, int(3 * S)))
            mx0 = OX + (ROPE - 300) * K; mx1 = OX + (ROPE + 260) * K
            d.rounded_rectangle([mx0 * S, (fy - 16) * S, mx1 * S, (fy + 2) * S], radius=int(6 * S), fill=(46, 66, 104))
            m.rounded_rectangle([mx0 * S, (fy - 16) * S, mx1 * S, (fy + 2) * S], fill=255, radius=int(6 * S))
        # rope
        rx = OX + ROPE * K
        rb = min(top + ROW_H, fy - 12)
        rw = 13.0
        d.rectangle([(rx - rw / 2) * S, top * S, (rx + rw / 2) * S, rb * S], fill=ROPE_C)
        m.rectangle([(rx - rw / 2) * S, top * S, (rx + rw / 2) * S, rb * S], fill=255)
        # twisted strands (move with the world)
        per = 26.0
        k0 = math.floor(w0 / per); k1 = math.ceil(w1 / per)
        for kk in range(k0, k1 + 1):
            y = sy(kk * per)
            if y < top or y > rb:
                continue
            d.line([(rx - rw / 2) * S, y * S, (rx + rw / 2) * S, (y - 7) * S], fill=ROPE_D, width=max(1, int(2 * S)))
        # 1 m tape marks
        for kk in range(math.floor(w0 / PPM), math.ceil(w1 / PPM) + 1):
            y = sy(kk * PPM)
            if y < top or y > rb - 4:
                continue
            d.rectangle([(rx - rw / 2 - 1) * S, (y - 5) * S, (rx + rw / 2 + 1) * S, (y + 5) * S], fill=(230, 60, 50))
        # rope end coiled on the mat
        if fy < top + ROW_H + 20:
            d.ellipse([(rx - 26) * S, (fy - 22) * S, (rx + 30) * S, (fy - 8) * S], outline=ROPE_C, width=max(2, int(6 * S)))
            m.ellipse([(rx - 26) * S, (fy - 22) * S, (rx + 30) * S, (fy - 8) * S], outline=255, width=max(2, int(6 * S)))
    rgb = np.asarray(lay).astype(np.float32) * np.clip(LIGHT, 0, 1.6)[..., None]
    a = np.asarray(msk).astype(np.float32) / 255.0 * INROW
    return rgb, a[..., None]

def draw_man(d, i, p, k, cam):
    w = int(LW * K * k)
    def dot(c, ww):
        d.ellipse([c[0] * k - ww / 2, c[1] * k - ww / 2, c[0] * k + ww / 2, c[1] * k + ww / 2], fill=255)
    q = {n: (OX + v[0] * K, ROW_TOP[i] + CAM_IN + (v[1] - cam) * K) for n, v in p.items()}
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
    return f"{math.floor(n * 10 + 1e-6) / 10:,.1f}"

def multi(d, y, parts, f, stroke=0):
    """centered line made of (text, colour) parts."""
    tot = sum(d.textlength(a, font=f) for a, _ in parts)
    x = W / 2 - tot / 2
    for a, c in parts:
        d.text((x, y), a, font=f, fill=c, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
        x += d.textlength(a, font=f)

def frame(t):
    s, lab, poses, counts, glow, cams = state(t)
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
    rgb, a_w = draw_world(cams)
    out = (out * (1 - a_w) + rgb * a_w).astype(np.int16)
    k = S * SS
    m_all = Image.new("L", (W * SS, H * SS), 0)
    m_obs = Image.new("L", (W * SS, H * SS), 0)
    da, do = ImageDraw.Draw(m_all), ImageDraw.Draw(m_obs)
    for i, p in enumerate(poses):
        draw_man(da, i, p, k, cams[i])
        if i == 2:
            draw_man(do, i, p, k, cams[i])
    m = np.asarray(m_all.reduce(SS)).astype(np.float32) * INROW
    small = m_obs.reduce(SS * 4).filter(ImageFilter.GaussianBlur(5 * S + 2))
    g = np.asarray(small.resize((W, H), Image.BILINEAR)).astype(np.float32) / 255.0
    pulse = 0.85 + 0.15 * math.sin(t * 4.0)
    gi = np.clip(g * 2.6 * glow * pulse, 0, 1) * INROW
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
        d.text((x, y), f"{i + 1}", font=F_ROW, fill=YELLOW, anchor="lm", stroke_width=int(3 * S), stroke_fill=(0, 0, 0))
        d.text((x + d.textlength("1", font=F_ROW) + 12 * S, y), NAMES[i], font=F_ROW, fill=col, anchor="lm",
               stroke_width=int(3 * S), stroke_fill=(0, 0, 0))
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
