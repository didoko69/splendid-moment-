import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep011')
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

v, vsr = sf.read('/home/claude/ep011/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
# music: upbeat until the rain, moody in the rain, bouncy from the reveal on; no fade at the end (loop)
m = S.music(B['rain'][0] + 0.05)
m[-int(0.05 * SR):] *= np.linspace(1, 0, int(0.05 * SR))
add(0, m, 0.38)
m2 = S.music(B['open'][0] - B['rain'][0], bpm=96)
m2[:int(0.3 * SR)] *= np.linspace(0, 1, int(0.3 * SR))
add(B['rain'][0], m2, 0.25)
m3 = S.music(TOTAL - B['open'][0], bpm=132)
m3[:int(0.2 * SR)] *= np.linspace(0, 1, int(0.2 * SR))
add(B['open'][0], m3, 0.3)
for nm, (st, en) in B.items():
    if nm != 'hook': add(st - 0.12, S.whoosh(0.3), 0.3)
random.seed(1); np.random.seed(1)
add(0.02, S.boing(), 0.5)
add(W('hook', 'DRILLS') + 0.2, drill(1.2), 0.9)
add(B['mock'][0] + 0.2, S.pop(700), 0.6)
add(W('mock', 'WHISTLE') + 0.1, S.whistle(), 0.7)
add(B['stakes'][0] + 0.1, S.pop(500), 0.8)
add(W('stakes', 'BOTH') - 0.1, S.chime(), 0.5)
add(W('stakes', "WHOEVER'S") - 0.1, S.pop(600), 0.8)
add(W('stakes', 'YEAR') - 0.05, S.boing(), 0.6)
add(B['rain'][0], rainnoise(L['rain'] + L['question'] + L['open']), 0.9)
add(B['rain'][0] + 0.9, thunder(), 0.9)
for k in range(10):
    add(B['rain'][0] + 0.2 + k * 0.25, S.pop(1200, 0.03), 0.3)
add(W('rain', 'ENJOY') - 0.1, S.horn(0.25, (523, 659)), 0.3)
add(B['question'][0] + 0.02, S.boing(), 0.7)
add(W('question', 'GUESS') - 0.1, S.chime(), 0.5)
add(W('open', 'CLICK') - 0.12, click(), 1.0)
add(W('open', 'CLICK') + 0.2, drips(6), 0.8)
add(W('open', 'CLICK') + 0.3, S.chime(), 0.5)
add(B['reason'][0] + 0.2, drips(5, 0.3), 0.6)
add(W('reason', 'THAT') + 0.3, drips(6, 0.25), 0.7)
add(W('reason', 'NEVER') + 0.1, S.chime(), 0.5)
add(W('reason', 'LIKE') + 0.3, drips(5, 0.25), 0.6)
add(B['rust'][0] + 0.2, S.pop(300), 0.7)
add(W('rust', 'NOW') - 0.05, S.boing(), 0.7)
add(B['fall'][0], rainnoise(L['fall']), 0.6)
add(W('fall', 'YANKS') - 0.1, S.screech(0.5), 0.3)
add(W('fall', 'FLIPS') - 0.15, S.whoosh(0.5), 0.8)
add(W('fall', 'FLIPS') + 0.42, clank(), 1.0)
add(B['loop'][0] + 0.25, S.chime(), 0.5)
add(W('loop', 'GRABS') + 0.3, drill(0.5), 0.5)
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep011/mix.wav', mix, SR)
print('total', TOTAL)
