import numpy as np
SR = 44100
rng = np.random.default_rng(1)

def t(d): return np.arange(int(d * SR)) / SR

def env(n, a=0.005, r=0.1):
    e = np.ones(n)
    na, nr = int(a * SR), int(r * SR)
    if na: e[:na] = np.linspace(0, 1, na)
    if nr and nr < n: e[-nr:] *= np.linspace(1, 0, nr)
    return e

def lp(x, k=8):
    # cheap moving-average lowpass
    c = np.cumsum(np.insert(x, 0, 0))
    y = (c[k:] - c[:-k]) / k
    return np.concatenate([y, np.zeros(k - 1)])

def hp(x, k=8): return x - lp(x, k)

def noise(d): return rng.standard_normal(int(d * SR))

def whoosh(d=0.35, up=True):
    n = noise(d); tt = t(d)
    e = np.sin(np.pi * tt / d) ** 2
    y = lp(n, 6) * e
    return 0.5 * y / (np.abs(y).max() + 1e-9)

def pop(f=900, d=0.08):
    tt = t(d); fr = f * (1 + 2 * np.exp(-tt * 60))
    y = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-tt * 40)
    return 0.6 * y

def siren(d=3.0, lo=650, hi=950, rate=1.6):
    tt = t(d)
    f = lo + (hi - lo) * (0.5 + 0.5 * np.sin(2 * np.pi * rate * tt))
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = 0.6 * np.sin(ph) + 0.25 * np.sign(np.sin(ph)) * 0.5
    return 0.35 * y * env(len(tt), 0.05, 0.3)

def horn(d=0.5, f=(415, 523)):
    tt = t(d)
    y = sum(np.sign(np.sin(2 * np.pi * ff * tt)) for ff in f) / len(f)
    y = lp(y, 4)
    return 0.32 * y * env(len(tt), 0.01, 0.05)

def screech(d=1.2):
    tt = t(d)
    f = 2600 + 300 * np.sin(2 * np.pi * 13 * tt) + rng.standard_normal(len(tt)).cumsum() * 0.5
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + hp(noise(d), 3) * 0.25
    return 0.35 * y * env(len(tt), 0.02, 0.3)

def crash(d=1.4):
    tt = t(d)
    thump = np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 8)
    n = noise(d) * np.exp(-tt * 4)
    metal = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * (5 + i)) for i, f in enumerate([1270, 1830, 2410, 3150])) * 0.15
    y = 0.9 * thump + 0.5 * lp(n, 3) + metal
    return 0.8 * y / np.abs(y).max()

def splat():
    d = 0.18; tt = t(d)
    y = lp(noise(d), 12) * np.exp(-tt * 25) + np.sin(2 * np.pi * 180 * tt) * np.exp(-tt * 30)
    return 0.4 * y / np.abs(y).max()

def brush(d=0.4):
    tt = t(d)
    y = hp(noise(d), 3) * (0.5 + 0.5 * np.sin(2 * np.pi * 6 * tt)) * env(len(tt), 0.03, 0.1)
    return 0.2 * y

def whistle(d=0.7):
    tt = t(d)
    f = 2900 + 80 * np.sign(np.sin(2 * np.pi * 30 * tt))
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.01, 0.1)
    return 0.3 * y

def chime():
    d = 1.2; tt = t(d)
    y = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * 3) for f in (1047, 1319, 1568, 2093))
    return 0.18 * y

def boing():
    d = 0.5; tt = t(d)
    f = 200 + 150 * np.sin(2 * np.pi * 9 * tt) * np.exp(-tt * 4)
    return 0.4 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 5)

def music(dur, bpm=124):
    """light cartoon pizzicato + bass + hats"""
    beat = 60 / bpm
    out = np.zeros(int(dur * SR) + SR)
    prog = [(57, [69, 72, 76]), (53, [65, 69, 72]), (55, [67, 71, 74]), (52, [64, 67, 71])]  # Am F G Em
    mel = [76, 74, 72, 74, 76, 79, 76, 72, 74, 72, 71, 72, 74, 76, 74, 71]
    def note(m, d, amp, kind='pluck'):
        f = 440 * 2 ** ((m - 69) / 12); tt = t(d)
        if kind == 'pluck':
            y = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 9)
        else:
            y = (np.sin(2 * np.pi * f * tt) + 0.2 * np.sign(np.sin(2 * np.pi * f * tt))) * np.exp(-tt * 3)
        return amp * y
    nb = int(dur / beat) + 1
    for b in range(nb):
        st = int(b * beat * SR)
        bar = (b // 4) % 4
        root, ch = prog[bar]
        bs = note(root - 12, beat * 0.9, 0.35, 'bass')
        out[st:st + len(bs)] += bs
        if b % 2 == 1:
            for m in ch:
                c = note(m, beat * 0.5, 0.08)
                out[st:st + len(c)] += c
        m = mel[b % 16]
        for half in (0, 1):
            if (b + half) % 3 == 2: continue
            s2 = st + int(half * beat / 2 * SR)
            c = note(m + (0 if half == 0 else -3 if m > 72 else 0), beat * 0.45, 0.12)
            out[s2:s2 + len(c)] += c
        # hats
        for q in range(2):
            s3 = st + int(q * beat / 2 * SR)
            h = hp(noise(0.04), 2) * np.exp(-t(0.04) * 90) * 0.05
            out[s3:s3 + len(h)] += h
        if b % 2 == 0:
            k = np.sin(2 * np.pi * 60 * t(0.15) * (1 + np.exp(-t(0.15) * 30))) * np.exp(-t(0.15) * 18) * 0.35
            out[st:st + len(k)] += k
    return out[:int(dur * SR)]
