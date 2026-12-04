import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep006')
import sfx as S
import comp as C
SR = S.SR
B = {nm: (st, en) for nm, fn, st, en in C.scene_bounds()}
L = {nm: en - st for nm, (st, en) in B.items()}
TOTAL = B['splash'][1]
mix = np.zeros(int((TOTAL + 1) * SR))
def add(t, y, g=1.0):
    i = int(t * SR)
    if i >= len(mix) or i < 0: return
    y = y[:len(mix) - i]
    mix[i:i + len(y)] += y * g
def at(nm, f): return B[nm][0] + L[nm] * f

def gravel():
    d = 0.18; tt = S.t(d)
    y = S.hp(S.noise(d), 3) * np.exp(-tt * 25)
    for k in range(6):
        i = int(np.random.uniform(0, 0.12) * SR)
        y[i:i + 200] += np.random.uniform(-1, 1, 200) * np.exp(-np.arange(200) / 40)
    return 0.3 * y / np.abs(y).max()

def clack():
    d = 0.09; tt = S.t(d)
    y = S.lp(S.noise(d), 5) * np.exp(-tt * 60) + np.sin(2 * np.pi * 140 * tt) * np.exp(-tt * 50)
    return 0.35 * y / np.abs(y).max()

def rumble(d):
    tt = S.t(d)
    y = S.lp(S.noise(d), 60) * (0.7 + 0.3 * np.sin(2 * np.pi * 7 * tt))
    y = y / (np.abs(y).max() + 1e-9)
    return 0.5 * y * S.env(len(tt), 0.3, 0.4)

def rainnoise(d):
    y = S.hp(S.noise(d), 2) * 0.25 + S.lp(S.noise(d), 6) * 0.15
    return y * S.env(len(y), 0.3, 0.3)

def thunder():
    d = 2.0; tt = S.t(d)
    y = S.lp(S.noise(d), 40) * np.exp(-tt * 1.6)
    y = y / np.abs(y).max()
    return 0.9 * (y + 0.4 * S.hp(S.noise(d), 2) * np.exp(-tt * 12))

def creak(d=1.0):
    tt = S.t(d)
    f = 180 + 60 * np.sin(2 * np.pi * 1.3 * tt)
    ph = 2 * np.pi * np.cumsum(f) / SR
    saw = 2 * ((ph / (2 * np.pi)) % 1) - 1
    return 0.25 * S.lp(saw, 3) * S.env(len(tt), 0.05, 0.2) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * tt))

def bloop():
    d = 0.15; tt = S.t(d)
    f = 200 + 500 * tt / d
    return 0.4 * np.sin(2 * np.pi * np.cumsum(f) / SR) * S.env(len(tt), 0.005, 0.08)

v, vsr = sf.read('/home/claude/ep006/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
splat = B['splash'][0] + C.SPLAT_T
m = S.music(B['storm'][0] + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.42)
m2 = S.music(splat - B['pass'][0], bpm=124)
m2[:int(0.3 * SR)] *= np.linspace(0, 1, int(0.3 * SR))
m2[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(B['pass'][0], m2, 0.38)
m3 = S.music(TOTAL - splat - 0.6)
add(splat + 0.6, m3 * np.linspace(1, 0, len(m3)) ** 0.5, 0.3)
for nm, (st, en) in B.items():
    if nm != 'shovel': add(st - 0.12, S.whoosh(0.3), 0.35)
random.seed(1); np.random.seed(1)
t = 0.1
while t < L['shovel'] - 0.3:
    add(t, gravel(), 0.8); t += 1 / 1.3 / 2
add(at('shovel', 0.55), S.pop(700), 0.8)
add(at('boss', 0.35), S.pop(700), 0.8)
add(B['rival'][0] + 0.05, S.pop(700), 0.7)
add(at('rival', 0.35), S.pop(600), 0.7)
add(B['stakes'][0] + 0.3, S.whistle(), 0.9)
t2 = B['stakes'][0] + C.word_t('stakes', 'TOMORROW') - 0.1
add(t2, S.horn(0.6, (330, 415)), 0.5)
t3 = B['stakes'][0] + C.word_t('stakes', "WHOEVER'S") - 0.1
add(t3, S.pop(500), 0.9)
add(t3 + 0.8, S.brush(0.6), 0.8)
add(B['mock'][0] + 0.3, S.pop(600), 0.7)
add(at('mock', 0.5), S.horn(0.25, (523, 659)), 0.5)
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(B['storm'][0], rainnoise(L['storm'] + L['drain'] + L['lock']), 0.6)
for f in C.FLASHES:
    add(B['storm'][0] + f, thunder(), 0.8)
for k in range(10):
    add(B['drain'][0] + 0.5 + k * 0.38, bloop(), 0.35)
tl = B['drain'][0] + C.word_t('drain', 'LIKE') - 0.15
add(tl, S.chime(), 0.6)
add(B['lock'][0] + 0.3, S.pop(800), 0.7)
ts = B['lock'][0] + C.word_t('lock', 'SO') - 0.1
add(ts, S.whoosh(0.3), 0.6)
add(ts + 1.5, S.chime(), 0.7)
# train
add(B['pass'][0], rumble(L['pass']), 0.8)
t = B['pass'][0] + 0.2
while t < B['mud'][0]:
    add(t, clack(), 0.5); add(t + 0.1, clack(), 0.4); t += 0.42
add(B['pass'][0] + 0.4, S.horn(0.7, (330, 415)), 0.5)
add(at('pass', 0.6), S.chime(), 0.6)
add(B['mud'][0], rumble(L['mud']), 0.7)
add(at('mud', 0.4), creak(1.4), 0.9)
add(at('mud', 0.65), creak(1.2), 0.9)
for k in range(8):
    add(B['mud'][0] + 0.3 + k * 0.6, bloop(), 0.3)
add(B['splash'][0] + 0.3, S.screech(0.9), 0.4)
add(splat, S.crash(), 0.8)
for k in range(10): add(splat + 0.03 + k * 0.07 + random.uniform(0, 0.04), S.splat(), 0.7)
tb = B['splash'][0] + C.word_t('splash', 'AND') - 0.1
add(tb + 0.6, S.pop(700), 0.7)
add(tb + 0.8, S.brush(0.6), 0.6)
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep006/mix.wav', mix, SR)
print('total', TOTAL)
