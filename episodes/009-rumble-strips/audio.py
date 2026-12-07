import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep009')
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

def engine(d, f=40):
    tt = S.t(d)
    y = S.lp(S.noise(d), f) * (0.7 + 0.3 * np.sin(2 * np.pi * 11 * tt))
    y = y / (np.abs(y).max() + 1e-9)
    return 0.4 * y * S.env(len(tt), 0.3, 0.4)

def grind(d):
    tt = S.t(d)
    y = S.hp(S.noise(d), 4) * (0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 9 * tt)))
    y += 0.35 * np.sign(np.sin(2 * np.pi * 140 * tt)) * (0.7 + 0.3 * np.sin(2 * np.pi * 3 * tt))
    y = y / (np.abs(y).max() + 1e-9)
    return 0.4 * y * S.env(len(tt), 0.05, 0.2)

def rumble(d):
    """tyres on rumble strips: loud low buzz pulsing ~ 60 Hz with grit."""
    tt = S.t(d)
    y = np.sign(np.sin(2 * np.pi * 62 * tt)) * 0.6 + np.sin(2 * np.pi * 124 * tt) * 0.3
    y += 0.4 * S.lp(S.noise(d), 6)
    y *= 0.75 + 0.25 * np.sin(2 * np.pi * 7 * tt)
    y = y / (np.abs(y).max() + 1e-9)
    return 0.5 * y * S.env(len(tt), 0.03, 0.15)

def ring(d):
    tt = S.t(d)
    y = (np.sin(2 * np.pi * 2300 * tt) + 0.6 * np.sin(2 * np.pi * 3400 * tt)) * (np.sin(2 * np.pi * 22 * tt) > 0)
    return 0.22 * y * S.env(len(tt), 0.01, 0.1)

def crickets(d):
    tt = S.t(d)
    y = np.sin(2 * np.pi * 4300 * tt) * (np.sin(2 * np.pi * 30 * tt) > 0.3) * (np.sin(2 * np.pi * 0.9 * tt) > 0)
    return 0.05 * y * S.env(len(tt), 0.3, 0.3)

def yawn():
    tt = S.t(1.0)
    f = 260 - 120 * tt
    return 0.15 * np.sin(2 * np.pi * np.cumsum(f) / SR) * S.env(len(tt), 0.2, 0.4)

v, vsr = sf.read('/home/claude/ep009/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
# music: upbeat until the question, soft bed at night, upbeat again for the payoff
m = S.music(B['night'][0] + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.4)
m2 = S.music(B['splash'][0] - B['night'][0], bpm=96)
m2[:int(0.4 * SR)] *= np.linspace(0, 1, int(0.4 * SR))
add(B['night'][0], m2, 0.2)
m3 = S.music(TOTAL - B['splash'][0], bpm=128)
m3[:int(0.2 * SR)] *= np.linspace(0, 1, int(0.2 * SR))
m3 *= np.linspace(1, 0.6, len(m3))
add(B['splash'][0], m3, 0.34)
for nm, (st, en) in B.items():
    if nm != 'grind': add(st - 0.12, S.whoosh(0.3), 0.35)
random.seed(1); np.random.seed(1)
add(0.0, grind(L['grind'] * 0.9), 0.55)
add(at('grind', 0.4), S.chime(), 0.5)
add(B['boss'][0] + 0.5, S.pop(700), 0.8)
add(W('boss', 'ARE') - 0.1, S.boing(), 0.6)
add(at('rival', 0.1), S.pop(600), 0.7)
add(at('rival', 0.15), S.chime(), 0.5)
add(at('rival', 0.6), S.chime(), 0.4)
add(B['stakes'][0] + 0.25, S.whistle(), 0.9)
add(W('stakes', 'TONIGHT') - 0.1, S.pop(500), 0.8)
add(W('stakes', 'IF') - 0.1, S.pop(500), 0.9)
for k in range(4):
    add(W('stakes', 'SCRUB') + k * 0.2, S.brush(0.18), 0.5)
add(B['mock'][0] + 0.45, S.boing(), 0.6)
add(at('mock', 0.5), S.horn(0.25, (523, 659)), 0.5)
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(B['night'][0], crickets(L['night'] + L['drift'] + L['reason'] + L['smooth']), 1.0)
add(W('night', 'YAWNS') - 0.05, yawn(), 1.0)
tr = W('drift', 'RUMBLE') - 0.2
add(B['drift'][0], engine(L['drift'] + 2.0), 0.45)
add(tr, rumble(B['drift'][1] - tr + 0.35), 0.75)
add(B['reason'][0] + 0.4, S.horn(0.3, (392, 494)), 0.25)
add(W('reason', 'LIKE') - 0.1, ring(1.8), 1.0)
add(B['smooth'][0], engine(L['smooth'], 30), 0.25)
add(B['splash'][0] + 0.3, engine(W('splash', 'SPLAT') - B['splash'][0] - 0.3), 0.4)
ts = W('splash', 'SPLAT') - 0.15
add(ts, S.splat(), 1.0)
add(ts, S.crash(0.8), 0.35)
add(W('splash', 'MUD') - 0.1, S.splat(), 0.7)
add(W('splash', 'BOSS') - 0.2, S.pop(700), 0.7)
for k in range(4):
    add(W('splash', 'TOOTHBRUSH') + 0.4 + k * 0.2, S.brush(0.18), 0.6)
add(B['splash'][1] - 0.7, S.boing(), 0.6)
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep009/mix.wav', mix, SR)
print('total', TOTAL)
