#!/usr/bin/env python3
"""Motivation vs Habit vs Obsession: 365 Days on One Bar.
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
NAMES = ["MOTIVATION", "HABIT", "OBSESSION"]
LANES = [230, 540, 850]
BAR_Y = 760
FLOOR = 1460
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
    "DAY 1":   dict(start=[0, 0, 0],          rate=[0.55, 0.6, 0.95]),
    "DAY 30":  dict(start=[4, 880, 2650],     rate=[None, 0.7, 1.25]),
    "DAY 100": dict(start=[4, 2760, 11800],   rate=[None, 0.5, 1.45]),
    "DAY 365": dict(start=[4, 9420, 47900],   rate=[None, 0.33, 1.7]),
}
M_DROP = 9.0              # motivation lets go on day 1 (seconds)
THOUGHTS = {              # one line per day segment: (who, text, t0, t1)
    "DAY 1":   (0, "\u201cI'll start again Monday.\u201d", 9.6, 11.8),
    "DAY 30":  (1, "\u201cSame time tomorrow.\u201d", 16.0, 20.8),
    "DAY 100": (1, "\u201cThis is getting heavy...\u201d", 25.5, 30.4),
    "DAY 365": (2, "\u201cNEVER FINISHED.\u201d", 35.0, 39.4),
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

def hang_pose(x, lift, swing=0.0):
    """lift 0 = dead hang, 1 = chin over bar."""
    neck = (x, BAR_Y + 175 - lift * 135)
    head = (neck[0], neck[1] - 58)
    hip = (x + swing * 0.3, neck[1] + 205)
    hl, hr = (x - 62, BAR_Y), (x + 62, BAR_Y)
    el = ik(neck, hl, out=1)
    er = ik(neck, hr, out=-1)
    k = 18 + lift * 30          # knees tuck a little on the way up
    kl = (hip[0] - 22 + swing, hip[1] + 105 - lift * 10)
    kr = (hip[0] + 22 + swing, hip[1] + 105 - lift * 10)
    fl = (kl[0] - 6 + swing * 1.4 - k * 0.2, kl[1] + 108 - k)
    fr = (kr[0] + 6 + swing * 1.4 - k * 0.2, kr[1] + 108 - k)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def sit_pose(x, breath=0.0, slump=1.0):
    hip = (x, FLOOR - 32)
    neck = (x + 38 * slump, hip[1] - 190 + breath * 5)
    head = (neck[0] + 22 * slump, neck[1] - 55 + 12 * slump)
    kl = (x + 85, FLOOR - 120); kr = (x + 70, FLOOR - 112)
    fl = (x + 150, FLOOR - 8); fr = (x + 135, FLOOR - 8)
    el = (neck[0] + 30, neck[1] + 95); er = (neck[0] + 20, neck[1] + 100)
    hl = (kl[0] + 5, kl[1] + 10); hr = (kr[0] - 5, kr[1] + 18)
    return dict(head=head, neck=neck, hip=hip, el=el, hl=hl, er=er, hr=hr,
                kl=kl, fl=fl, kr=kr, fr=fr)

def fall_pose(x, k):
    """k 0..1: hands released, body drops to the floor (arms up)."""
    p = hang_pose(x, 0.0)
    dy = (FLOOR - 32 - p["hip"][1] - 205) * (k * k)
    out = {}
    for n, (px, py) in p.items():
        out[n] = (px, py + dy)
    # arms flail upward
    out["hl"] = (x - 75, out["neck"][1] - 120 + 40 * k)
    out["hr"] = (x + 75, out["neck"][1] - 115 + 40 * k)
    out["el"] = (x - 60, out["neck"][1] - 40)
    out["er"] = (x + 60, out["neck"][1] - 40)
    return out

def lerp_pose(a, b, k):
    return {n: (a[n][0] + (b[n][0] - a[n][0]) * k, a[n][1] + (b[n][1] - a[n][1]) * k) for n in a}

def rep_lift(phase):
    # one rep per unit phase: up fast, hold, down slow
    p = phase % 1.0
    if p < 0.4:
        return ease(p / 0.4)
    if p < 0.5:
        return 1.0
    return 1.0 - ease((p - 0.5) / 0.5)

# ---------------------------------------------------------------- state per time
def state(t):
    """returns label, poses[3], counts[3], glow (0..1)"""
    s = seg_at(t)
    if s[0] == "day":
        lab, t0 = s[3], s[1]
    elif s[0] == "q":
        lab, t0 = "DAY 365", 32.5
        t = 39.4999           # freeze last day-365 moment under the question
    else:
        return s, None, None, None
    d = DAYS[lab]
    dt = t - t0
    poses, counts = [], []
    for i in range(3):
        x = LANES[i]
        r = d["rate"][i]
        if lab == "DAY 1" and i == 0:
            if t < M_DROP - 0.6:
                ph = r * dt
                counts.append(int(ph))
                # struggling: lifts get weaker
                lift = rep_lift(ph) * (1.0 - 0.45 * dt / M_DROP)
                poses.append(hang_pose(x, lift, swing=6 * math.sin(t * 2.1)))
            elif t < M_DROP:
                counts.append(int(r * (M_DROP - 0.6)))
                poses.append(hang_pose(x, 0.0, swing=10 * math.sin(t * 9)))   # shaking
            else:
                counts.append(int(r * (M_DROP - 0.6)))
                k = (t - M_DROP) / 0.45
                if k < 1:
                    poses.append(fall_pose(x, k))
                else:
                    k2 = ease((t - M_DROP - 0.45) / 0.5)
                    poses.append(lerp_pose(fall_pose(x, 1.0), sit_pose(x, 0, 1.0), k2))
            continue
        if r is None:
            counts.append(d["start"][i])
            poses.append(sit_pose(x, breath=math.sin(t * 2.0), slump=1.0 + 0.15 * (lab == "DAY 365")))
            continue
        ph = r * dt
        counts.append(d["start"][i] + int(ph))
        lift = rep_lift(ph)
        if i == 1 and lab == "DAY 365":
            lift *= 0.75
        poses.append(hang_pose(x, lift, swing=8 * math.sin(t * 1.7 + i)))
    order = ["DAY 1", "DAY 30", "DAY 100", "DAY 365"].index(lab)
    glow = 0.3 + 0.7 * (order + min(1, dt / 8)) / 4
    return s, poses, counts, glow

# ---------------------------------------------------------------- static layers
def make_bg():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.zeros((H, W, 3), np.float32) + np.array([9, 9, 11], np.float32)
    for lx in LANES:                       # warm spotlights from below
        cx, cy = lx * S, (FLOOR + 140) * S
        dx = (xx - cx) / (230 * S); dy = (yy - cy) / (900 * S)
        g = np.exp(-(dx * dx + dy * dy) * 1.6) * (yy < cy + 200 * S)
        base += g[..., None] * np.array([70, 46, 22], np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.15 - r ** 2 * 0.9, 0.25, 1.0)
    base *= vig[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    # floor line and the bar with two posts
    d.line([(60 * S, FLOOR * S), (1020 * S, FLOOR * S)], fill=(40, 34, 30), width=max(2, int(4 * S)))
    for px in (95, 985):
        d.line([(px * S, BAR_Y * S), (px * S, FLOOR * S)], fill=(150, 150, 155), width=int(16 * S))
    d.line([(85 * S, BAR_Y * S), (995 * S, BAR_Y * S)], fill=(205, 205, 210), width=int(14 * S))
    return np.asarray(img).astype(np.int16)

BG = make_bg()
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
    s, poses, counts, glow = state(t)
    if poses is None:                       # black time-jump card
        k = (t - s[1]) / (s[2] - s[1])
        a = min(1, k / 0.25, (1 - k) / 0.25)
        img = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(img)
        c = int(245 * max(0, a))
        text_c(d, (W / 2, H / 2), s[3], F_CARD, (c, c, c))
        return img
    out = BG.copy()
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
    # HUD
    lab = s[3] if s[0] == "day" else "DAY 365"
    text_c(d, (W / 2, 160 * S), lab, F_DAY, WHITE)
    for i in range(3):
        col = RED if i == 2 else WHITE
        if i == 0 and lab != "DAY 1" or (i == 0 and t > M_DROP):
            col = (120, 120, 120)          # frozen counter goes grey
        text_c(d, (LANES[i] * S, 345 * S), NAMES[i], F_LBL, RED if i == 2 else (200, 200, 200))
        text_c(d, (LANES[i] * S, 430 * S), fmt(counts[i]), F_NUM, col)
    text_c(d, (W / 2, 280 * S), "TOTAL PULL-UPS", font(F_ANTON, 34), (120, 120, 120))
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
