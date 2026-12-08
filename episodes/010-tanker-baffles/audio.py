import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep010')
import sfx as S
import comp as C
SR = S.SR
B = {nm: (st, en) for nm, fn, st, en in C.scene_bounds()}
L = {nm: en - st for nm, (st, en) in B.items()}
TOTAL = B['pond'][1]
mix = np.zeros(int((TOTAL + 1) * SR))
def add(t, y, g=1.0):
    i = int(t * SR)
    if i >= len(mix) or i < 0: return
    y = y[:len(mix) - i]
    mix[i:i + len(y)] += y * g
def at(nm, f): return B[nm][0] + L[nm] * f
def W(seg, word, k=0): return B[seg][0] + 0.06 + C.word_t(seg, word, k)

def engine(d, f=40):
    tt = S.t(d)
    y = S.lp(S.noise(d), f) * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * tt))
    y = y / (np.abs(y).max() + 1e-9)
    return 0.4 * y * S.env(len(tt), 0.3, 0.4)

def weld(d):
    tt = S.t(d)
    y = S.hp(S.noise(d), 3) * (0.5 + 0.5 * (np.sin(2 * np.pi * 13 * tt) > 0))
    y += 0.25 * np.sign(np.sin(2 * np.pi * 120 * tt))
    y = y / (np.abs(y).max() + 1e-9)
    return 0.3 * y * S.env(len(tt), 0.02, 0.1)

def slosh(d, f=18):
    tt = S.t(d)
    y = S.lp(S.noise(d), f) * (0.5 + 0.5 * np.sin(2 * np.pi * 1.6 * tt) ** 2)
    y = y / (np.abs(y).max() + 1e-9)
    return 0.5 * y * S.env(len(tt), 0.1, 0.4)

def moo():
    tt = S.t(1.1)
    f = 170 - 50 * tt
    ph = np.cumsum(f) / SR
    y = np.sign(np.sin(2 * np.pi * ph)) * 0.5 + np.sin(2 * np.pi * 2 * ph) * 0.3
    y = S.lp(y, 6)
    return 0.35 * y / (np.abs(y).max() + 1e-9) * S.env(len(tt), 0.15, 0.3)

def boom():
    tt = S.t(1.0)
    y = np.sin(2 * np.pi * (60 - 25 * tt) * tt) * np.exp(-tt * 4)
    return 0.9 * y + 0.4 * S.crash(1.0)[:len(tt)]

def crack():
    out = np.zeros(int(0.6 * SR))
    for k, t0 in enumerate((0.0, 0.07, 0.16, 0.3)):
        n = S.hp(S.noise(0.05), 2) * np.exp(-np.arange(int(0.05 * SR)) / SR * 80)
        i = int(t0 * SR); out[i:i + len(n)] += n * (1 - k * 0.15)
    return 0.6 * out / (np.abs(out).max() + 1e-9)

def glug(n=4):
    out = np.zeros(int(0.25 * n * SR))
    for k in range(n):
        tt = S.t(0.18)
        y = np.sin(2 * np.pi * (220 + 300 * tt / 0.18) * tt) * S.env(len(tt), 0.01, 0.08)
        i = int(k * 0.25 * SR); out[i:i + len(y)] += y
    return 0.4 * out

v, vsr = sf.read('/home/claude/ep010/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
m = S.music(B['brake'][0] + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.4)
m2 = S.music(B['wave'][0] - B['brake'][0], bpm=100)
m2[:int(0.4 * SR)] *= np.linspace(0, 1, int(0.4 * SR))
add(B['brake'][0], m2, 0.25)
m3 = S.music(TOTAL - B['wave'][0], bpm=132)
m3[:int(0.2 * SR)] *= np.linspace(0, 1, int(0.2 * SR))
m3 *= np.linspace(1, 0.6, len(m3))
add(B['wave'][0], m3, 0.32)
for nm, (st, en) in B.items():
    if nm != 'weld': add(st - 0.12, S.whoosh(0.3), 0.35)
random.seed(1); np.random.seed(1)
for k in range(4):
    add(0.3 + k * 1.3, weld(0.9), 0.6)
add(at('weld', 0.15), S.chime(), 0.4)
add(B['boss'][0] + 0.5, S.pop(700), 0.8)
add(W('boss', 'IS') - 0.1, S.boing(), 0.6)
add(B['rival'][0], engine(1.2), 0.5)
add(B['rival'][0] + 1.0, S.horn(0.3, (523, 659)), 0.4)
add(at('rival', 0.35), S.chime(), 0.5)
add(at('rival', 0.7), S.chime(), 0.4)
add(B['stakes'][0] + 0.25, S.whistle(), 0.9)
add(W('stakes', 'BOTH') - 0.1, S.pop(500), 0.8)
add(W('stakes', 'ROLL') - 0.1, S.pop(500), 0.9)
add(W('stakes', 'COW') - 0.05, moo(), 1.0)
add(B['race'][0], engine(L['race'] + 0.3, 60), 0.8)
add(B['race'][0] + 0.2, S.whoosh(0.5), 0.6)
add(W('race', 'ENJOY') - 0.1, S.horn(0.25, (523, 659)), 0.4)
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(B['brake'][0], engine(L['brake'], 40), 0.4)
add(W('brake', 'FLAG') - 0.2, S.whistle(), 0.7)
add(W('brake', 'SLAM') - 0.1, S.screech(2.0), 0.7)
add(B['hero'][0], S.screech(1.5), 0.3)
add(B['hero'][0] + 0.3, slosh(2.6), 0.8)
add(W('hero', 'CALMS'), slosh(1.0, 10), 0.3)
add(W('hero', 'HE') + 0.5, S.chime(), 0.6)
add(W('reason', 'LIKE') + 0.8, S.splat(), 0.5)
add(B['wave'][0], S.screech(1.6), 0.3)
add(W('wave', 'GIANT') - 0.2, slosh(1.4, 30), 1.0)
add(W('wave', 'BOOM') - 0.12, boom(), 1.0)
add(W('wave', 'SHOVES'), S.screech(1.2), 0.5)
add(W('pond', 'CRACK') - 0.15, crack(), 1.0)
add(W('pond', 'SINKS') - 0.05, S.splat(), 0.9)
add(W('pond', 'SINKS') + 0.4, glug(4), 0.8)
add(W('pond', 'BOSS') - 0.2, S.pop(700), 0.7)
add(W('pond', 'STOOL') + 0.3, moo(), 0.9)
add(B['pond'][1] - 0.7, S.boing(), 0.6)
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep010/mix.wav', mix, SR)
print('total', TOTAL)
