import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep007')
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

def beep():
    tt = S.t(0.18)
    return 0.3 * np.sign(np.sin(2 * np.pi * 1050 * tt)) * S.env(len(tt), 0.005, 0.02)

def engine(d):
    tt = S.t(d)
    y = S.lp(S.noise(d), 40) * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * tt))
    y = y / (np.abs(y).max() + 1e-9)
    return 0.4 * y * S.env(len(tt), 0.3, 0.4)

def tick():
    tt = S.t(0.05)
    return 0.3 * np.sin(2 * np.pi * 2200 * tt) * np.exp(-tt * 90)

v, vsr = sf.read('/home/claude/ep007/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
# music: upbeat until the question, softer dark bed through the explanation, upbeat again for the payoff
m = S.music(B['dawn'][0] + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.4)
m2 = S.music(B['clear'][0] - B['dawn'][0], bpm=96)
m2[:int(0.4 * SR)] *= np.linspace(0, 1, int(0.4 * SR))
add(B['dawn'][0], m2, 0.25)
m3 = S.music(TOTAL - B['clear'][0], bpm=128)
m3[:int(0.2 * SR)] *= np.linspace(0, 1, int(0.2 * SR))
m3 *= np.linspace(1, 0.6, len(m3))
add(B['clear'][0], m3, 0.36)
for nm, (st, en) in B.items():
    if nm != 'paint': add(st - 0.12, S.whoosh(0.3), 0.35)
random.seed(1); np.random.seed(1)
t = 0.15
while t < L['paint'] - 0.3:
    add(t, S.splat(), 0.35); t += 0.45
add(at('paint', 0.5), S.pop(700), 0.8)
add(at('boss', 0.35), S.pop(700), 0.8)
add(B['rival'][0] + 0.05, S.pop(700), 0.7)
add(at('rival', 0.3), S.pop(600), 0.7)
add(B['stakes'][0] + 0.3, S.whistle(), 0.9)
for k in range(8):
    add(B['stakes'][0] + 0.6 + k * 0.25, tick(), 0.6)
add(W('stakes', 'TOMORROW') - 0.1, S.horn(0.5, (330, 415)), 0.5)
add(W('stakes', 'WHOEVER') - 0.1, S.pop(500), 0.9)
add(W('stakes', 'WHOEVER') + 0.5, S.boing(), 0.6)
add(B['mock'][0] + 0.3, S.pop(600), 0.7)
add(at('mock', 0.4), S.horn(0.25, (523, 659)), 0.5)
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(B['dawn'][0] + 0.2, engine(L['dawn'] - 0.3), 0.5)
add(B['eyes'][0] + 0.3, S.pop(900), 0.6)
add(W('eyes', 'SO'), S.chime(), 0.7)
add(B['spot'][0] + 0.2, engine(3.5), 0.35)
add(B['spot'][0] + 2.2, S.chime(), 0.6)
add(W('spot', 'LIKE') - 0.1, S.whoosh(0.3), 0.6)
add(W('spot', 'LIKE') + 0.3, S.brush(0.6), 0.6)
add(B['clear'][0], engine(L['clear']), 0.6)
add(B['clear'][0] + 0.2, S.horn(0.4, (392, 494)), 0.45)
add(at('clear', 0.75), S.chime(), 0.8)
add(B['lost'][0], engine(L['lost']), 0.4)
for f in (0.3, 0.62):
    add(at('lost', f), S.screech(0.7), 0.45)
    add(at('lost', f) + 0.1, S.horn(0.3, (415, 523)), 0.35)
add(B['splash'][0] + 0.1, S.pop(800), 0.7)
tg = W('splash', 'GARBAGE') - 0.2
td = W('splash', 'DUMPS') - 0.1
t = tg
while t < td:
    add(t, beep(), 0.6); t += 0.45
add(tg, engine(td - tg + 0.5), 0.5)
add(td, S.crash(), 0.8)
for k in range(12): add(td + 0.05 + k * 0.07 + random.uniform(0, 0.04), S.splat(), 0.6)
add(W('splash', 'BOSS') - 0.2, S.pop(700), 0.7)
add(W('splash', 'BOSS') + 0.6, S.boing(), 0.7)
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep007/mix.wav', mix, SR)
print('total', TOTAL)
