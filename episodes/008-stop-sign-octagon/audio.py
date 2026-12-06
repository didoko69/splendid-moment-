import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep008')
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
def W(seg, word, k=0): return B[seg][0] + 0.06 + C.word_t(seg, word, k)

def engine(d):
    tt = S.t(d)
    y = S.lp(S.noise(d), 40) * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * tt))
    y = y / (np.abs(y).max() + 1e-9)
    return 0.4 * y * S.env(len(tt), 0.3, 0.4)

def saw(d):
    tt = S.t(d)
    y = S.hp(S.noise(d), 6) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 7 * tt)))
    y += 0.3 * np.sign(np.sin(2 * np.pi * 180 * tt))
    y = y / (np.abs(y).max() + 1e-9)
    return 0.4 * y * S.env(len(tt), 0.02, 0.1)

def clang():
    tt = S.t(0.5)
    return 0.35 * (np.sin(2 * np.pi * 820 * tt) + 0.6 * np.sin(2 * np.pi * 1340 * tt)) * np.exp(-tt * 9)

def cluck():
    tt = S.t(0.12)
    f = 600 + 500 * np.exp(-tt * 30)
    return 0.4 * np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * S.env(len(tt), 0.005, 0.05)

def tick():
    tt = S.t(0.05)
    return 0.3 * np.sin(2 * np.pi * 2200 * tt) * np.exp(-tt * 90)

v, vsr = sf.read('/home/claude/ep008/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
# music: upbeat until the question, softer bed through the explanation, upbeat again for the payoff
m = S.music(B['rush'][0] + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.4)
m2 = S.music(B['clear'][0] - B['rush'][0], bpm=100)
m2[:int(0.4 * SR)] *= np.linspace(0, 1, int(0.4 * SR))
add(B['rush'][0], m2, 0.26)
m3 = S.music(TOTAL - B['clear'][0], bpm=128)
m3[:int(0.2 * SR)] *= np.linspace(0, 1, int(0.2 * SR))
m3 *= np.linspace(1, 0.6, len(m3))
add(B['clear'][0], m3, 0.36)
for nm, (st, en) in B.items():
    if nm != 'saw': add(st - 0.12, S.whoosh(0.3), 0.35)
random.seed(1); np.random.seed(1)
for ts in (0.3, 1.2, 2.1, 3.0):
    add(ts, saw(0.7), 0.6)
    add(ts + 0.75, clang(), 0.6)
add(3.9 + 0.1, S.chime(), 0.7)
add(B['boss'][0] + 0.5, S.pop(700), 0.8)
add(at('boss', 0.45), S.boing(), 0.6)
add(at('rival', 0.25), S.pop(600), 0.7)
add(at('rival', 0.3), S.chime(), 0.5)
add(B['stakes'][0] + 0.3, S.whistle(), 0.9)
for k in range(8):
    add(B['stakes'][0] + 0.6 + k * 0.25, tick(), 0.6)
add(W('stakes', 'EACH') - 0.1, S.pop(500), 0.8)
add(W('stakes', 'IF') - 0.1, S.pop(500), 0.9)
for k in range(4):
    add(W('stakes', 'IF') + 0.4 + k * 0.18, cluck(), 0.5)
add(B['mock'][0] + 0.5, S.boing(), 0.6)
add(at('mock', 0.45), S.horn(0.25, (523, 659)), 0.5)
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(B['rush'][0], engine(L['rush'] + L['back']), 0.5)
for f in (0.2, 0.5, 0.8):
    add(at('rush', f), S.horn(0.25, (392, 494)), 0.3)
add(W('back', 'NO') - 0.1, S.pop(500), 0.6)
add(W('back', 'JUST') - 0.1, S.pop(800), 0.6)
for k in range(5):
    add(B['shape'][0] + 0.3 + k * 0.15, S.pop(500 + k * 80), 0.5)
add(B['shape'][0] + 1.6, S.chime(), 0.8)
add(W('shape', 'SO'), S.horn(0.3, (330, 415)), 0.4)
add(W('shape', 'LIKE') - 0.1, S.whoosh(0.3), 0.6)
add(W('shape', 'LIKE') + 1.0, S.boing(), 0.6)
add(W('shape', 'LIKE') + 1.6, S.chime(), 0.7)
add(B['clear'][0], engine(L['clear']), 0.6)
add(at('clear', 0.5), S.chime(), 0.7)
add(B['lost'][0], engine(L['lost']), 0.4)
add(W('lost', 'TWO') - 0.1, S.horn(0.4, (415, 523)), 0.5)
add(W('lost', 'CRUNCH') - 0.15, S.crash(), 0.9)
add(B['splash'][0] + 0.1, S.pop(800), 0.7)
tp = W('splash', 'PILLOW') - 0.5
tb = W('splash', 'BURIES') - 0.15
add(tp, engine(tb - tp + 0.6), 0.6)
add(tp, S.screech(0.9), 0.5)
add(tp + 0.2, S.horn(0.5, (330, 415)), 0.5)
add(tb, S.crash(), 0.5)
for k in range(10): add(tb + 0.05 + k * 0.08 + random.uniform(0, 0.04), S.whoosh(0.2), 0.3)
add(W('splash', 'BOSS') - 0.2, S.pop(700), 0.7)
for k in range(3):
    add(W('splash', 'BOSS') + 0.6 + k * 0.2, cluck(), 0.6)
add(W('splash', 'SUIT') + 0.2, S.boing(), 0.7)
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep008/mix.wav', mix, SR)
print('total', TOTAL)
