import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep004')
import sfx as S
import comp as C
SR = S.SR
B = {nm: (st, en) for nm, fn, st, en in C.scene_bounds()}
L = {nm: en - st for nm, (st, en) in B.items()}
TOTAL = B['toothbrush'][1]
mix = np.zeros(int((TOTAL + 1) * SR))
def add(t, y, g=1.0):
    i = int(t * SR)
    if i >= len(mix) or i < 0: return
    y = y[:len(mix) - i]
    mix[i:i + len(y)] += y * g
def at(nm, f): return B[nm][0] + L[nm] * f
def wt(nm, w): return B[nm][0] + C.word_t(nm, w)

def drill(d):
    tt = S.t(d)
    f = 520 + 40 * np.sin(2 * np.pi * 9 * tt)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = 0.5 * np.sign(np.sin(ph)) * 0.4 + 0.4 * np.sin(2 * ph) + 0.3 * S.hp(S.noise(d), 3)
    return 0.16 * S.lp(y, 3) * S.env(len(tt), 0.05, 0.1)

def jet(d, rise=True):
    tt = S.t(d)
    n = S.noise(d)
    lo = S.lp(n, 40); hi = S.lp(n, 6) - S.lp(n, 30)
    f = np.linspace(700, 1400, len(tt)) if rise else np.full(len(tt), 900)
    whine = 0.15 * np.sin(2 * np.pi * np.cumsum(f) / SR)
    y = 2.5 * lo + 0.8 * hi + whine
    e = np.minimum(1, tt / 0.6) * np.minimum(1, (d - tt) / 0.5)
    return 0.4 * y / np.abs(y).max() * e

def beep(f=1200, d=0.09):
    tt = S.t(d)
    return 0.25 * np.sin(2 * np.pi * f * tt) * S.env(len(tt), 0.005, 0.02)

def wind(d):
    tt = S.t(d)
    y = S.lp(S.noise(d), 25) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.7 * tt))
    return 0.5 * y / np.abs(y).max() * S.env(len(tt), 0.4, 0.4)

def crackle(d=0.9):
    y = np.zeros(int(d * SR))
    rnd = np.random.default_rng(4)
    for k in range(40):
        i = int(rnd.uniform(0, d - 0.03) * SR)
        c = S.hp(S.noise(0.02), 2) * np.exp(-S.t(0.02) * 200)
        y[i:i + len(c)] += c * rnd.uniform(0.3, 1)
    return 0.35 * y / np.abs(y).max()

def sting():
    d = 0.9; tt = S.t(d)
    y = sum(np.sin(2 * np.pi * f * tt) for f in (196, 233, 277)) * np.exp(-tt * 3)
    return 0.25 * y

# voice
v, vsr = sf.read('/home/claude/ep004/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
m = S.music(TOTAL)
m[-int(1.0 * SR):] *= np.linspace(1, 0, int(1.0 * SR))
add(0, m, 0.42)
for nm, (st, en) in B.items():
    if nm not in ('drill', 'boss', 'rival', 'stakes'): add(st - 0.12, S.whoosh(0.3), 0.35)
# drill + hole reveal
add(0.0, drill(L['drill'] * 0.6), 0.9)
add(at('drill', 0.6) + 0.05, S.pop(900), 0.8)
add(at('drill', 0.6) + 0.4, S.chime(), 0.5)
add(B['boss'][0] + 0.05, S.boing(), 0.6)
add(at('boss', 0.35), S.pop(700), 0.8)
add(B['rival'][0] + 0.05, S.pop(700), 0.8)
add(at('rival', 0.4), S.pop(600), 0.7)
add(B['stakes'][0] + 0.3, S.whistle(), 0.8)
add(wt('stakes', 'IF') - 0.1, S.pop(500), 0.9)
add(wt('stakes', 'IF') + 1.1, S.brush(0.9), 1.2)
# takeoff roar
add(B['takeoff'][0], jet(L['takeoff'] + 0.3), 0.9)
tr = wt('takeoff', "RIVAL'S") - 0.1
for k in range(4): add(tr + k * 0.25, S.chime(), 0.15)
add(wt('takeoff', 'NERVOUSLY') - 0.2, S.pop(500), 0.8)
# radio mock
add(B['mock'][0] + 0.02, beep(1400), 1.0); add(B['mock'][0] + 0.14, beep(1400), 1.0)
add(B['mock'][0], jet(L['mock'], rise=False), 0.35)
add(B['mock'][0] + 0.6, S.horn(0.25, (523, 659)), 0.4)
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(B['high'][0], wind(L['high']), 0.7)
add(wt('high', 'FIFTY') - 0.15, S.chime(), 0.5)
add(B['panes'][0] + 0.1, S.pop(800), 0.7); add(B['panes'][0] + 0.6, S.pop(900), 0.7); add(B['panes'][0] + 1.1, S.pop(1000), 0.7)
add(wt('panes', 'TINY') - 0.1, S.pop(1200), 0.8)
add(wt('push', 'ONLY') - 0.1, S.whoosh(0.5), 0.7)
add(wt('push', 'MIDDLE') - 0.1, S.pop(900), 0.8)
add(wt('push', 'LIKE') - 0.1, S.boing(), 0.6)
add(B['clear'][0] + 0.1, S.whoosh(0.6), 0.5)
add(wt('clear', 'SO') - 0.1, S.chime(), 0.7)
add(B['fog'][0] + 0.05, S.pop(500), 0.7)
tf = wt('fog', 'FREEZES') - 0.1
add(tf, crackle(0.9), 1.0)
add(tf, S.crash(0.5), 0.35)
add(B['toothbrush'][0] + 0.4, sting(), 0.8)
te = B['toothbrush'][0] + C.SEG['toothbrush']['dur'] + 0.15
for k in range(5): add(te + k * 0.3, S.brush(0.25), 1.4)
# duck music under voice
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep004/mix.wav', mix, SR)
print('total', TOTAL)
