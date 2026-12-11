import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep013')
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

def drill(d):
    tt = S.t(d)
    y = np.sign(np.sin(2 * np.pi * 180 * tt)) * 0.3 + np.sin(2 * np.pi * 360 * tt) * 0.3 + 0.4 * S.hp(S.noise(d), 4)
    y *= 0.7 + 0.3 * np.sin(2 * np.pi * 9 * tt)
    return 0.3 * y / (np.abs(y).max() + 1e-9) * S.env(len(tt), 0.03, 0.1)

def rainnoise(d):
    y = S.hp(S.lp(S.noise(d), 3), 30)
    return 0.25 * y / (np.abs(y).max() + 1e-9) * S.env(int(d * SR), 0.3, 0.3)

def thunder():
    tt = S.t(1.6)
    y = S.lp(S.noise(1.6), 60) * np.exp(-tt * 2.2)
    return 0.8 * y / (np.abs(y).max() + 1e-9)

def click():
    out = np.zeros(int(0.2 * SR))
    for t0, f in ((0.0, 2400), (0.06, 1600)):
        tt = S.t(0.03)
        y = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 200) + 0.5 * S.noise(0.03) * np.exp(-tt * 300)
        i = int(t0 * SR); out[i:i + len(y)] += y
    return 0.7 * out / (np.abs(out).max() + 1e-9)

def drips(n=5, gap=0.22):
    out = np.zeros(int((n * gap + 0.2) * SR))
    for k in range(n):
        tt = S.t(0.09)
        y = np.sin(2 * np.pi * (900 + 900 * tt / 0.09) * tt) * S.env(len(tt), 0.003, 0.06)
        i = int(k * gap * SR); out[i:i + len(y)] += y
    return 0.35 * out

def clank():
    tt = S.t(0.8)
    y = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * dmp) for f, dmp in ((310, 6), (523, 8), (847, 10), (1290, 14)))
    return 0.5 * y / (np.abs(y).max() + 1e-9) + 0.5 * S.crash(0.8)[:len(tt)]

def clank():
    tt = S.t(0.8)
    y = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * dmp) for f, dmp in ((310, 6), (523, 8), (847, 10), (1290, 14)))
    return 0.5 * y / (np.abs(y).max() + 1e-9) + 0.5 * S.crash(0.8)[:len(tt)]

def clunk():
    tt = S.t(0.5)
    y = np.sin(2 * np.pi * 90 * tt) * np.exp(-tt * 12) + 0.4 * np.sin(2 * np.pi * 240 * tt) * np.exp(-tt * 20)
    y += 0.3 * S.lp(S.noise(0.5), 6) * np.exp(-tt * 25)
    return 0.8 * y / (np.abs(y).max() + 1e-9)

def engine(d):
    tt = S.t(d)
    y = np.sign(np.sin(2 * np.pi * 55 * tt)) * 0.4 + S.lp(S.noise(d), 10)
    return 0.3 * y / (np.abs(y).max() + 1e-9) * S.env(len(tt), 0.3, 0.4)

def splash():
    tt = S.t(0.9)
    y = S.hp(S.noise(0.9), 3) * np.exp(-tt * 5)
    return 0.7 * y / (np.abs(y).max() + 1e-9)

def spinwhirr(d):
    tt = S.t(d)
    y = S.hp(S.noise(d), 20) * (0.5 + 0.5 * np.sin(2 * np.pi * 14 * tt))
    return 0.25 * y / (np.abs(y).max() + 1e-9) * S.env(len(tt), 0.05, 0.2)

v, vsr = sf.read('/home/claude/ep013/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
# music: upbeat setup, tense from the question through the mud, bouncy from the reveal; no fade at the end (loop)
m = S.music(B['question'][0] + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.38)
m2 = S.music(B['reason'][0] - B['question'][0], bpm=96)
m2[:int(0.3 * SR)] *= np.linspace(0, 1, int(0.3 * SR))
add(B['question'][0], m2, 0.25)
m3 = S.music(TOTAL - B['reason'][0], bpm=132)
m3[:int(0.2 * SR)] *= np.linspace(0, 1, int(0.2 * SR))
add(B['reason'][0], m3, 0.3)
for nm, (st, en) in B.items():
    if nm != 'hook': add(st - 0.12, S.whoosh(0.3), 0.3)
random.seed(1); np.random.seed(1)
add(0.02, S.boing(), 0.5)
add(W('hook', 'BELTS'), S.chime(), 0.5)
add(B['mock'][0] + 0.2, S.pop(700), 0.6)
add(W('mock', 'PANTS') - 0.05, S.boing(), 0.7)
add(B['stakes'][0] + 0.1, S.pop(500), 0.8)
add(W('stakes', 'STUCK') - 0.1, S.horn(0.3, (300, 240)), 0.4)
add(W('stakes', 'FUEL'), S.pop(900), 0.6)
add(B['race'][0], engine(B['race'][1] - B['race'][0] + 0.3), 0.9)
add(W('race', 'ROARS') - 0.1, S.horn(0.4, (330, 415)), 0.5)
add(W('race', 'SLOWPOKE') - 0.05, S.whistle(), 0.5)
add(B['question'][0] + 0.02, S.boing(), 0.7)
add(W('question', 'GUESS') - 0.1, S.chime(), 0.5)
add(B['mud'][0], engine(B['mud'][1] - B['mud'][0]), 0.7)
add(W('mud', 'MUD') - 0.3, splash(), 1.0)
add(W('mud', 'SPIN') - 0.1, spinwhirr(1.6), 0.9)
add(W('mud', 'SINK') - 0.1, S.whoosh(0.5, up=False), 0.7)
add(W('reason', 'TRACKS') - 0.05, S.pop(600), 0.6)
add(W('reason', 'SNOWSHOES') - 0.05, S.chime(), 0.6)
add(W('reason', 'SOFTER') - 0.05, S.pop(800), 0.7)
add(B['float'][0], engine(B['float'][1] - B['float'][0] + 0.2), 0.6)
add(B['float'][0] + 0.1, S.chime(), 0.5)
add(W('fall', 'JUMPS') - 0.1, S.boing(), 0.6)
add(W('fall', 'SINKS') - 0.1, S.whoosh(0.6, up=False), 0.8)
add(W('fall', 'PLOP') - 0.1, splash(), 1.0)
add(B['loop'][0] + 0.2, S.pop(700), 0.6)
add(W('loop', 'TEN') - 0.05, S.chime(), 0.6)
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep013/mix.wav', mix, SR)
print('total', TOTAL)
