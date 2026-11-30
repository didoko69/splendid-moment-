import sys, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/amb')
import sfx as S
import comp as C
SR = S.SR
B = {nm: (st, en) for nm, fn, st, en in C.scene_bounds()}
TOTAL = B['crash'][1]
mix = np.zeros(int((TOTAL + 1) * SR))
def add(t, y, g=1.0):
    i = int(t * SR)
    if i >= len(mix): return
    y = y[:len(mix) - i]
    mix[i:i + len(y)] += y * g
# voice
v, vsr = sf.read('/home/claude/amb/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
# music
hit = B['crash'][0] + C.HIT
m = S.music(hit + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.42)
# scene cut whooshes
for nm, (st, en) in B.items():
    if nm != 'garage': add(st - 0.12, S.whoosh(0.3), 0.35)
# garage brush
for t in (0.3, 0.9, 1.6, 2.4, 3.1): add(t, S.brush(0.45), 1.0)
add(B['rival'][0] + 0.05, S.pop(700), 0.8)
add(B['race'][0] + 0.8, S.whistle(), 0.9)
add(B['race'][0] + (B['race'][1] - B['race'][0]) * 0.62, S.pop(500), 0.9)
# sirens: jam -> question start, plus bridge
s1 = B['jam'][0]; s2 = B['question'][0]
sir = S.siren(s2 - s1, 650, 950, 1.5) + S.siren(s2 - s1, 610, 900, 1.2) * 0.7
g = np.ones(len(sir))
for nm in ('rmirror',):
    a, b = int((B[nm][0] - s1) * SR), int((B[nm][1] - s1) * SR)
    g[a:b] = 0.4
add(s1, sir * g, 0.7)
add(B['bridge'][0], S.siren(B['bridge'][1] - B['bridge'][0], 650, 950, 1.5), 0.6)
add(B['rmirror'][0] + (B['rmirror'][1] - B['rmirror'][0]) * 0.5, S.pop(800), 0.7)
# swerve dodge events: detect from geometry
st, en = B['swerve']; d = en - st
lane1 = sorted([c for c in C.JAM if c[3] == 1], key=lambda c: -c[1])
for c in lane1:
    for k in range(int(d * 100)):
        tt = k / 100
        hy = C.lerp(1900, -150, C.ease(tt / d) * 0.25 + (tt / d) * 0.75)
        if hy - c[1] < 240:
            add(st + tt, S.horn(0.25, (523, 659)), 0.6); add(st + tt + 0.05, S.whoosh(0.35), 0.5)
            break
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(B['hmirror'][0] + 1.0, S.whoosh(0.6), 0.7)
add(B['hmirror'][0] + (B['hmirror'][1] - B['hmirror'][0]) * 0.78, S.chime(), 1.0)
add(B['alien'][0] + 0.02, S.pop(600), 0.7)
for a in C.HONKS: add(B['honk'][0] + a, S.horn(0.6), 1.0)
add(B['stop'][0], S.screech(0.5), 0.6)
add(B['stop'][0] + 0.05, S.whoosh(0.4), 0.4)
add(B['crash'][0] + 0.8, S.screech(C.HIT - 0.8), 0.9)
add(hit, S.crash(), 1.0)
import random; random.seed(2)
for k in range(8): add(hit + 0.05 + k * 0.09 + random.uniform(0, 0.05), S.splat(), 0.6)
# duck under voice
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
duck = 1 - 0.45 * np.clip(env * 12, 0, 1)
mix *= duck
mix[:len(v)] += v[:len(mix)] * 1.0
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/amb/mix.wav', mix, SR)
print('total', TOTAL)
