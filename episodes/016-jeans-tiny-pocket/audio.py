import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep016')
import sfx as S
import comp as C
SR = S.SR
B = {nm: (st, en) for nm, fn, st, en in C.scene_bounds()}
L = {nm: en - st for nm, (st, en) in B.items()}
TOTAL = B['loop'][1]
mix = np.zeros(int((TOTAL + 1) * SR))
def add(t, y, g=1.0):
    i = int(t * SR)
    if i >= len(mix) or i < 0: return
    y = y[:len(mix) - i]
    mix[i:i + len(y)] += y * g
def W(seg, word, k=0): return B[seg][0] + 0.06 + C.word_t(seg, word, k)

def click():
    out = np.zeros(int(0.2 * SR))
    for t0, f in ((0.0, 2400), (0.06, 1600)):
        tt = S.t(0.03)
        y = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 200) + 0.5 * S.noise(0.03) * np.exp(-tt * 300)
        i = int(t0 * SR); out[i:i + len(y)] += y
    return 0.7 * out / (np.abs(out).max() + 1e-9)

def typing(d, rate=11, seed=0):
    rnd = random.Random(seed)
    out = np.zeros(int((d + 0.1) * SR)); t0 = 0.0
    while t0 < d:
        tt = S.t(0.025)
        f = rnd.uniform(1800, 3200)
        y = (S.hp(S.noise(0.025), 2) + 0.4 * np.sin(2 * np.pi * f * tt)) * np.exp(-tt * 260)
        i = int(t0 * SR); out[i:i + len(y)] += y * rnd.uniform(0.6, 1.0)
        t0 += rnd.uniform(0.4, 1.6) / rate
    return 0.3 * out / (np.abs(out).max() + 1e-9)

def crunch():
    tt = S.t(0.7)
    y = S.hp(S.noise(0.7), 2) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 23 * tt))) * np.exp(-tt * 4)
    y += 0.5 * np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 6)
    return 0.8 * y / (np.abs(y).max() + 1e-9)

def cluck(seed=0):
    rnd = random.Random(seed); out = np.zeros(int(0.5 * SR)); t0 = 0.0
    for d, f0, f1 in ((0.07, 620, 480), (0.07, 640, 500), (0.2, 700, 1150)):
        tt = S.t(d); f = np.linspace(f0, f1, len(tt)) * rnd.uniform(0.95, 1.05)
        y = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.4 + np.sin(4 * np.pi * np.cumsum(f) / SR) * 0.4
        y *= np.sin(np.pi * tt / d) ** 0.6
        i = int(t0 * SR); out[i:i + len(y)] += y; t0 += d + 0.05
    return 0.5 * out

def glass():
    out = S.hp(S.noise(0.7), 2) * np.exp(-S.t(0.7) * 16)
    rnd = random.Random(4)
    for k in range(22):
        i = int(rnd.uniform(0, 0.35) * SR); tt = S.t(0.25)
        y = np.sin(2 * np.pi * rnd.uniform(2600, 7500) * tt) * np.exp(-tt * rnd.uniform(18, 40)) * 0.35
        out[i:i + len(y)] += y[:len(out) - i]
    return 0.9 * out / np.abs(out).max()

def blast():
    tt = S.t(1.4)
    y = S.lp(S.noise(1.4), 60) * 6 * np.exp(-tt * 3.2) + np.sin(2 * np.pi * np.cumsum(90 * np.exp(-tt * 3) + 32) / SR) * np.exp(-tt * 3)
    return 0.95 * y / np.abs(y).max()

def tick(n, gap=0.25):
    out = np.zeros(int((n * gap + 0.1) * SR))
    for k in range(n):
        tt = S.t(0.03); y = np.sin(2 * np.pi * (3000 if k % 2 else 2300) * tt) * np.exp(-tt * 180)
        i = int(k * gap * SR); out[i:i + len(y)] += y
    return 0.6 * out

def steps(d):
    out = np.zeros(int((d + 0.2) * SR)); k = 0
    while k * np.pi / 13 < d:
        tt = S.t(0.07); y = (S.lp(S.noise(0.07), 10) * 2 + np.sin(2 * np.pi * 110 * tt)) * np.exp(-tt * 60)
        i = int(k * np.pi / 13 * SR); out[i:i + len(y)] += y; k += 1
    return 0.6 * out / np.abs(out).max()

v, vsr = sf.read('/home/claude/ep016/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
# music: upbeat setup, tense from the question through the blackout, bouncy from the reveal; no fade at the end (loop)
m = S.music(B['question'][0] + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.38)
m2 = S.music(B['reason'][0] - B['question'][0], bpm=104)
m2[:int(0.3 * SR)] *= np.linspace(0, 1, int(0.3 * SR))
add(B['question'][0], m2, 0.25)
m3 = S.music(TOTAL - B['reason'][0], bpm=132)
m3[:int(0.2 * SR)] *= np.linspace(0, 1, int(0.2 * SR))
add(B['reason'][0], m3, 0.3)
for nm, (st, en) in B.items():
    if nm not in ('hook',): add(st - 0.12, S.whoosh(0.3), 0.3)
random.seed(1); np.random.seed(1)
add(0.02, S.boing(), 0.45)
add(0.1, typing(1.9, 14, 1), 0.5)
add(W('hook', 'TWO') - 0.35, S.pop(700), 0.7)
add(B['mock'][0] + 0.1, S.pop(700), 0.5)
add(W('mock', 'TINY') - 0.05, S.boing(), 0.7)
add(B['stakes'][0] + 0.2, S.pop(500), 0.8)
add(W('stakes', 'LOSER') - 0.1, S.horn(0.3, (300, 240)), 0.4)
for i in range(3): add(W('stakes', 'LOSER') + 0.3 + i * 0.12, S.pop(600 + 120 * i), 0.5)
add(W('stakes', 'FOREVER'), S.pop(900), 0.6)
add(B['race'][0] + 0.25, S.pop(600), 0.6)
add(W('race', 'POTATOES') - 0.1, S.pop(500), 0.7)
add(W('race', 'HAMMER') - 0.05, click(), 0.9)
add(W('race', 'CHICKEN') - 0.1, cluck(), 0.6)
add(W('race', 'CHICKEN') + 0.4, cluck(2), 0.4)
add(B['question'][0] + 0.02, S.boing(), 0.7)
add(W('question', 'GUESS') - 0.1, S.chime(), 0.5)
add(W('test', 'GLASS') - 0.3, S.chime(), 0.5)
add(W('test', 'GLASS'), tick(4), 0.5)
add(W('test', 'NOW') - 0.1, S.whistle(), 0.5)
add(W('test', 'RUN') - 0.1, steps(0.6), 0.6)
add(B['smash'][0], steps(L['smash']), 0.55)
add(W('smash', 'WATCH'), tick(5, 0.28), 0.5)
add(W('smash', 'SMASH') - 0.08, glass(), 0.9)
add(W('smash', 'SMASH') - 0.08, click(), 0.8)
add(W('reason', 'HUGS') - 0.15, S.pop(800), 0.8)
add(W('reason', 'HUGS') - 0.1, S.chime(), 0.45)
add(W('reason', 'EGG') - 0.1, S.pop(900), 0.6)
add(W('reason', 'REAL') - 0.1, S.chime(), 0.5)
add(W('reason', 'REAL') + 0.3, tick(6), 0.4)
add(B['fall'][0] + 0.5, S.boing(), 0.45)
add(W('fall', 'NOON') - 0.3, tick(4, 0.2), 0.8)
bt = B['fall'][0] + 0.12 + C.word_t('fall', 'DYNAMITE') - 0.06
add(bt, blast(), 0.95)
add(bt + 0.25, cluck(5), 0.5)
add(W('loop', 'EVERY') - 0.05, S.chime(), 0.6)
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep016/mix.wav', mix, SR)
print('total', TOTAL)
