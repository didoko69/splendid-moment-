#!/usr/bin/env python3
"""Follow vs Lead vs Dominate: 365 Days of Push-Ups.
Three stacked rows (side view), each a stickman doing push-ups on a mat under warm spotlights.
Follow collapses flat on day 1 (~4.6 s) and sits on the mat afterwards; Lead keeps going, slower;
Dominate never stops and does clap push-ups on day 365.
Growth rules S1-S3 (CLAUDE.md): 31 s, 1 s cards, "WHO QUITS FIRST?" on frame 1, everyone mid-rep.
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
F_THOUGHT = font(F_ITAL, 52)
F_Q = font(F_ANTON, 150)
F_HOOK = font(F_ANTON, 165)
F_ROW = font(F_ANTON, 40)
F_UNIT = font(F_ANTON, 34)

WHITE = (245, 245, 245)
RED = (255, 40, 40)
NAMES = ["FOLLOW", "LEAD", "DOMINATE"]
LANES = [230, 540, 850]   # HUD columns
ROW_TOP = [500, 868, 1236]
ROW_H = 352
RX0, RX1 = 30, 1050
OX = 600                  # man origin x (design) in each row
FLOOR_IN = 300            # mat surface inside the row (design y from row top)
K = 0.9                  # man units -> design px
LW = 19                   # line width in man units (~14 design px)
HEAD_R = 44
ANK = (-330.0, -14.0)     # ankle (man units, floor = 0, up = negative)
BODY = 418.0              # ankle -> neck
LEG = 213.0
HAND_X = 62.0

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
# push-up totals at segment start and reps/second (None = quit). off = rep phase at t0 (mid-rep on frame 1)
DAYS = {
    "DAY 1":   dict(start=[3, 4, 6],        rate=[0.85, 0.95, 1.35], off=[0.35, 0.6, 0.2]),
    "DAY 30":  dict(start=[6, 1180, 4460],  rate=[None, 0.9, 1.45],  off=[0, 0.1, 0.5]),
    "DAY 100": dict(start=[6, 3920, 19750], rate=[None, 0.72, 1.55], off=[0, 0.3, 0.1]),
    "DAY 365": dict(start=[6, 11240, 88400], rate=[None, 0.55, 1.15], off=[0, 0.5, 0.15]),
}
F_DROP = 4.6              # Follow collapses on day 1 (seconds)
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cSomeone else can go first.\u201d", 5.0, 6.85),
    "DAY 30":  (1, "\u201cFollow my lead.\u201d", 9.6, 14.3),
    "DAY 100": (1, "\u201cMy arms are shaking...\u201d", 17.2, 21.8),
    "DAY 365": (2, "\u201cNOBODY OUTWORKS ME.\u201d", 24.3, 27.7),
}

def seg_at(t):
    for s in SEG:
        if s[1] <= t < s[2]:
            return s
    return SEG[-1]

def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- poses (man units)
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

def plank(lift, sag=0.0, clap=0.0):
    """lift 0 = chest near the mat, 1 = arms straight. clap 0..1 = pop off the floor, hands together."""
    h = 72 + lift * 110 + clap * 70          # neck height above floor
    ax, ay = ANK
    sa = min(0.99, (h - 14) / BODY)
    ca = math.sqrt(1 - sa * sa)
    neck = (ax + BODY * ca, -h)
    hip = (ax + LEG * ca, ay - LEG * sa + sag * 34)
    knee = ((ax + hip[0]) / 2, (ay + hip[1]) / 2 + sag * 8)
    head = (neck[0] + 50 * ca + 4, neck[1] - 50 * sa - 22)
    hl = (HAND_X - 30 * clap, -6 - 75 * clap)
    hr = (HAND_X + 14 - 40 * clap, -6 - 75 * clap)
    el = ik(neck, hl, out=1)
    er = ik(neck, hr, out=1)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr,
                kl=knee, fl=(ax, ay), kr=(knee[0] + 8, knee[1]), fr=(ax + 12, ay))

def lie_pose(breath=0.0):
    """flat on the mat, face down, arms limp forward."""
    p = plank(0.0)
    neck = (p["neck"][0] + 10, -20 - breath * 3)
    hip = (ANK[0] + LEG, -20)
    knee = ((ANK[0] + hip[0]) / 2, -16)
    return dict(head=(neck[0] + 52, -28 - breath * 2), neck=neck, hip=hip,
                el=(neck[0] + 60, -10), hl=(neck[0] + 125, -8),
                er=(neck[0] + 50, -12), hr=(neck[0] + 115, -10),
                kl=knee, fl=(ANK[0], -12), kr=(knee[0] + 8, -16), fr=(ANK[0] + 12, -12))

def sit_pose(breath=0.0):
    """sitting on the mat, slumped forward, arms on knees."""
    hip = (-120, -26)
    neck = (-82, -208 + breath * 5)
    head = (-50, -258 + breath * 5)
    kl = (-10, -120); kr = (-22, -112)
    fl = (70, -10); fr = (56, -10)
    el = (-40, -120); er = (-52, -116)
    hl = (2, -132); hr = (-10, -126)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def lerp_pose(a, b, k):
    return {n: (a[n][0] + (b[n][0] - a[n][0]) * k, a[n][1] + (b[n][1] - a[n][1]) * k) for n in a}

def rep_lift(phase):
    # one rep per unit phase: down (lower) slow, push up fast
    p = phase % 1.0
    if p < 0.5:
        return 1.0 - ease(p / 0.5)
    if p < 0.58:
        return 0.0
    return ease((p - 0.58) / 0.42)

def clap_amt(phase):
    p = phase % 1.0
    # explode at the end of the push (0.85..1.0) and land at 0..0.12
    if p > 0.82:
        return math.sin((p - 0.82) / 0.30 * math.pi)
    if p < 0.12:
        return math.sin((p + 0.18) / 0.30 * math.pi)
    return 0.0

# ---------------------------------------------------------------- state per time
def state(t):
    """returns seg, label, poses[3], counts[3], glow (0..1)"""
    s = seg_at(t)
    if s[0] != "day":
        return s, None, None, None, None
    lab, t0 = s[3], s[1]
    d = DAYS[lab]
    dt = t - t0
    poses, counts = [], []
    for i in range(3):
        r = d["rate"][i]
        if lab == "DAY 1" and i == 0:
            stop = F_DROP - 0.7
            if t < stop:
                ph = d["off"][i] + r * dt
                counts.append(d["start"][i] + int(ph))
                lift = rep_lift(ph) * (1.0 - 0.5 * dt / F_DROP)
                poses.append(plank(lift, sag=0.6 * dt / F_DROP))
            else:
                ph = d["off"][i] + r * stop
                counts.append(d["start"][i] + int(ph))
                if t < F_DROP:            # shaking, stuck halfway
                    base = rep_lift(ph) * (1.0 - 0.5 * stop / F_DROP)
                    k = (t - stop) / 0.7
                    lift = base * (1 - k) + 0.25 * k + 0.05 * math.sin(t * 40)
                    poses.append(plank(max(0, lift), sag=0.6 + 0.4 * k))
                else:                    # collapse flat
                    k = ease((t - F_DROP) / 0.35)
                    poses.append(lerp_pose(plank(0.25, sag=1.0), lie_pose(), k))
            continue
        if r is None:
            counts.append(d["start"][i])
            poses.append(sit_pose(breath=math.sin(t * 2.0)))
            continue
        ph = d["off"][i] + r * dt
        counts.append(d["start"][i] + int(ph))
        lift = rep_lift(ph)
        sag = 0.0
        if i == 1 and lab in ("DAY 100", "DAY 365"):
            lift = 0.25 + 0.75 * lift if lab == "DAY 100" else 0.35 + 0.65 * lift
            sag = 0.25 if lab == "DAY 100" else 0.4
        clap = clap_amt(ph) if (i == 2 and lab == "DAY 365") else 0.0
        poses.append(plank(lift, sag=sag, clap=clap))
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 6)) / 4
    return s, lab, poses, counts, glow

# ---------------------------------------------------------------- static layers
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)

def make_bg():
    base = np.zeros((H, W, 3), np.float32) + np.array([6, 6, 8], np.float32)
    for i in range(3):
        top = ROW_TOP[i]
        y0, y1 = int(top * S), int((top + ROW_H) * S)
        x0, x1 = int(RX0 * S), int(RX1 * S)
        inrow = np.zeros((H, W), bool); inrow[y0:y1, x0:x1] = True
        row = np.zeros((H, W, 3), np.float32) + np.array([10, 10, 12], np.float32)
        for cx, rx, amp in ((OX - 80, 330, np.array([105, 68, 32])), (OX + 300, 220, np.array([45, 30, 14])),
                            (OX - 420, 200, np.array([40, 26, 12]))):
            dx = (XX - cx * S) / (rx * S); dy = (YY - (top + ROW_H + 40) * S) / (320 * S)
            g = np.exp(-(dx * dx + dy * dy) * 1.4)
            row += g[..., None] * amp * 0.8
        base = np.where(inrow[..., None], row, base)
    r = np.sqrt(((XX - W / 2) / (W * 0.62)) ** 2 + ((YY - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.3, 1.0)[..., None]
    base *= vig
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for i in range(3):
        fy = ROW_TOP[i] + FLOOR_IN
        # floor line across the row and a mat under the man
        d.line([((RX0 + 10) * S, fy * S), ((RX1 - 10) * S, fy * S)], fill=(52, 44, 38), width=max(2, int(4 * S)))
        mx0, mx1 = OX + (ANK[0] - 40) * K, OX + (HAND_X + 150) * K
        d.rounded_rectangle([mx0 * S, (fy - 2) * S, mx1 * S, (fy + 12) * S], radius=int(6 * S), fill=(70, 30, 28))
        d.rectangle([RX0 * S, ROW_TOP[i] * S, RX1 * S, (ROW_TOP[i] + ROW_H) * S], outline=(38, 34, 32), width=max(1, int(3 * S)))
    return np.asarray(img).astype(np.int16)

BG = make_bg()
rng = np.random.default_rng(5)
DUST = [(rng.uniform(0, 1080), rng.uniform(0, 1920), rng.uniform(4, 12), rng.uniform(2, 5)) for _ in range(28)]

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
    return f"{n:,}"

def two_tone(d, y, a, b, f, ca, cb, stroke=0):
    """centered line: text a in colour ca followed by b in colour cb."""
    la = d.textlength(a, font=f); lb = d.textlength(b, font=f)
    x0 = W / 2 - (la + lb) / 2
    d.text((x0, y), a, font=f, fill=ca, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
    d.text((x0 + la, y), b, font=f, fill=cb, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))

def frame(t):
    s, lab, poses, counts, glow = state(t)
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
        out[max(0, yi - r):yi + r, max(0, xi - r):xi + r] += 20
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
    for i in range(3):                      # row name tags
        quit_ = i == 0 and (lab != "DAY 1" or t > F_DROP)
        col = RED if i == 2 else ((110, 110, 110) if quit_ else (225, 225, 225))
        d.text(((RX0 + 22) * S, (ROW_TOP[i] + 34) * S), NAMES[i], font=F_ROW, fill=col, anchor="lm")
    # HUD
    text_c(d, (W / 2, 160 * S), lab, F_DAY, WHITE)
    text_c(d, (W / 2, 280 * S), "TOTAL PUSH-UPS", F_UNIT, (120, 120, 120))
    for i in range(3):
        col = RED if i == 2 else WHITE
        if i == 0 and (lab != "DAY 1" or t > F_DROP):
            col = (120, 120, 120)          # frozen counter goes grey
        text_c(d, (LANES[i] * S, 345 * S), NAMES[i], F_LBL, RED if i == 2 else (200, 200, 200))
        text_c(d, (LANES[i] * S, 430 * S), fmt(counts[i]), F_NUM, col)
    # thought line
    who, txt, t0, t1 = THOUGHTS[lab]
    if t0 <= t <= t1 and t < Q_T0:
        a = min(1, (t - t0) / 0.25, (t1 - t) / 0.25)
        base = RED if who == 2 else WHITE
        c = tuple(int(v * a) for v in base)
        text_c(d, (W / 2, 1680 * S), txt, F_THOUGHT, c)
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
    ts = [0.0, 3.0, 4.8, 6.0, 10.0, 18.0, 25.0, 29.5]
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
