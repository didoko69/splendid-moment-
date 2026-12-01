import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep003')
import sfx as S
import comp as C
SR = S.SR
B = {nm: (st, en) for nm, fn, st, en in C.scene_bounds()}
L = {nm: en - st for nm, (st, en) in B.items()}
TOTAL = B['pigs'][1]
mix = np.zeros(int((TOTAL + 1) * SR))
def add(t, y, g=1.0):
    i = int(t * SR)
    if i >= len(mix) or i < 0: return
    y = y[:len(mix) - i]
    mix[i:i + len(y)] += y * g
def at(nm, f): return B[nm][0] + L[nm] * f

def oink():
    d = 0.22; tt = S.t(d)
    f = 210 - 120 * tt / d
    ph = 2 * np.pi * np.cumsum(f) / SR
    saw = 2 * ((ph / (2 * np.pi)) % 1) - 1
    y = S.lp(saw + 0.3 * S.noise(d), 10) * S.env(len(tt), 0.01, 0.06) * (0.6 + 0.4 * np.sin(2 * np.pi * 30 * tt))
    return 0.45 * y

def grind(d):
    tt = S.t(d)
    y = S.hp(S.noise(d), 2) * 0.5 + 0.3 * np.sin(2 * np.pi * (3100 + 200 * np.sin(2 * np.pi * 7 * tt)) * tt)
    return 0.22 * y * S.env(len(tt), 0.02, 0.1)

def clack():
    d = 0.09; tt = S.t(d)
    y = S.lp(S.noise(d), 5) * np.exp(-tt * 60) + np.sin(2 * np.pi * 140 * tt) * np.exp(-tt * 50)
    return 0.35 * y / np.abs(y).max()

# voice
v, vsr = sf.read('/home/claude/ep003/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
land = B['pigs'][0] + C.LAND
m = S.music(land + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.42)
for nm, (st, en) in B.items():
    if nm != 'shop': add(st - 0.12, S.whoosh(0.3), 0.35)
# grinder in the shop (sparks shown while t < 0.75 d)
add(0.0, grind(L['shop'] * 0.75), 0.8)
add(B['boss'][0] + L['boss'] * 0.4, S.pop(700), 0.8)
add(B['rival'][0] + 0.05, S.pop(700), 0.8)
add(at('rival', 0.4), S.pop(600), 0.7)
add(B['race'][0] + 0.5, S.whistle(), 0.9)
add(B['race'][0] + 1.6, S.pop(600), 0.8)
add(at('race', 0.55), S.pop(500), 0.9)
# clackety rails on the straight + mock
t = B['straight'][0]
while t < B['question'][0] - 0.1:
    add(t, clack(), 0.5); add(t + 0.12, clack(), 0.4)
    t += 0.55
add(at('straight', 0.5), S.whoosh(0.9), 0.8)
add(B['mock'][0] + 0.35, S.horn(0.25, (523, 659)), 0.5)
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(B['bend'][0] + 0.3, S.horn(0.5, (392, 494)), 0.5)
add(B['axle'][0] + 0.1, S.pop(800), 0.8)
add(B['axle'][0] + 1.4, S.chime(), 0.6)
tb = B['axle'][0] + C.word_t('axle', 'BUT') - 0.1
add(tb, S.whoosh(0.4), 0.6)
add(tb + 0.8, S.pop(900), 0.8)
add(B['cone'][0] + 0.05, S.whoosh(0.7), 0.7)
add(B['cone'][0] + C.word_t('cone', 'OUTER') - 0.2, S.pop(700), 0.8)
add(B['cone'][0] + C.word_t('cone', 'LIKE') - 0.1, S.chime(), 0.6)
add(at('glide', 0.25), S.chime(), 0.7)
add(at('glide', 0.3), S.screech(1.0), 0.25)
add(B['scrape'][0], S.screech(L['scrape']), 0.9)
add(B['pigs'][0] + 0.1, S.screech(1.4), 0.5)
add(B['pigs'][0] + (C.LAND - C.FLY) * 0.5, S.crash(0.5), 0.6)
add(B['pigs'][0] + C.LAND - C.FLY, S.whoosh(1.3), 0.8)
add(land, S.crash(), 0.9)
random.seed(2)
for k in range(10): add(land + 0.03 + k * 0.07 + random.uniform(0, 0.04), S.splat(), 0.7)
for k in range(6): add(land + 0.45 + k * 0.28 + random.uniform(0, 0.06), oink(), 0.9)
# duck music under voice
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep003/mix.wav', mix, SR)
print('total', TOTAL)
