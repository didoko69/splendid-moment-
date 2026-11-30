import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep002')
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

def quack():
    d = 0.16; tt = S.t(d)
    f = 520 - 900 * tt
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sign(np.sin(ph)) * 0.6 + np.sin(2 * ph) * 0.4
    y = S.lp(y, 5) * S.env(len(tt), 0.01, 0.05)
    return 0.35 * y

# voice
v, vsr = sf.read('/home/claude/ep002/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
# music stops at the splash
land = B['pond'][0] + C.LAND
m = S.music(land + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.42)
for nm, (st, en) in B.items():
    if nm != 'garage': add(st - 0.12, S.whoosh(0.3), 0.35)
# garage clanks (match CLANK! blinking: on when int(t*5) even)
t = 0.0
while t < L['garage'] * 0.8:
    add(t + 0.02, S.pop(260, 0.12), 0.9); add(t + 0.02, S.splat(), 0.25)
    t += 0.4
add(at('boss', 0.45), S.pop(700), 0.8)
add(B['rival'][0] + 0.05, S.pop(700), 0.8)
add(B['race'][0] + 0.7, S.whistle(), 0.9)
add(B['race'][0] + 1.8, S.pop(600), 0.8)
add(at('race', 0.6), S.pop(500), 0.9)
add(at('highway', 0.15), S.whoosh(0.9), 0.8)
add(B['mock'][0] + 0.35, S.horn(0.25, (523, 659)), 0.6)
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(at('hmirror', 0.55), S.whoosh(0.6), 0.7)
add(at('hmirror', 0.82), S.chime(), 0.8)
add(B['blind'][0] + 0.25, S.pop(900), 0.9)
add(at('blind', 0.42), S.whoosh(0.4), 0.6)
add(at('blind', 0.42) + (L['blind'] * 0.58) * 0.55, S.boing(), 0.7)
add(B['closer'][0] + 0.3, S.chime(), 0.6)
add(at('pass', 0.2), S.whoosh(0.7), 0.7)
add(at('pass', 0.7), S.chime(), 0.8)
add(at('rmirror', 0.45), S.pop(800), 0.8)
add(at('swerve', 0.15), S.screech(0.8), 0.6)
add(at('swerve', C.HONK_T), S.horn(1.0, (220, 277)), 1.0)
add(at('swerve', C.HONK_T + 0.05), S.screech(0.9), 0.7)
add(B['pond'][0] + 0.1, S.whoosh(1.4), 0.8)
add(land, S.crash(), 0.9)
random.seed(2)
for k in range(10): add(land + 0.03 + k * 0.07 + random.uniform(0, 0.04), S.splat(), 0.7)
for k in range(5): add(land + 0.5 + k * 0.22 + random.uniform(0, 0.05), quack(), 0.8)
# duck under voice
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep002/mix.wav', mix, SR)
print('total', TOTAL)
