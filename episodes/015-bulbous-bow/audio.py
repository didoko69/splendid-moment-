import sys, random, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep015')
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

v, vsr = sf.read('/home/claude/ep015/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)

def shiphorn(d=1.2):
    tt = S.t(d)
    y = sum(np.sign(np.sin(2 * np.pi * f * tt)) * a for f, a in ((98, 0.5), (147, 0.3), (196, 0.2)))
    y = S.lp(y, 6)
    return 0.6 * y / (np.abs(y).max() + 1e-9) * S.env(len(tt), 0.08, 0.3)

def cough():
    tt = S.t(0.35)
    y = S.lp(S.noise(0.35), 8) * np.exp(-tt * 12) + 0.5 * np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 15)
    return 0.8 * y / (np.abs(y).max() + 1e-9)

def waves(d):
    tt = S.t(d)
    y = S.lp(S.noise(d), 12) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.4 * tt))
    return 0.25 * y / (np.abs(y).max() + 1e-9) * S.env(len(tt), 0.3, 0.3)

def roar(d):
    tt = S.t(d)
    y = S.hp(S.lp(S.noise(d), 4), 60)
    return 0.4 * y / (np.abs(y).max() + 1e-9) * S.env(len(tt), 0.4, 0.4)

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
add(W('hook', 'WATER'), S.chime(), 0.5)
add(B['mock'][0] + 0.2, S.pop(700), 0.6)
add(W('mock', 'DOUBLE') - 0.05, S.boing(), 0.7)
add(B['stakes'][0] + 0.1, shiphorn(1.0), 0.6)
add(W('stakes', 'ONE') - 0.05, S.pop(900), 0.6)
add(W('stakes', 'SWIMS') - 0.1, splash(), 0.6)
add(B['race'][0], engine(B['race'][1] - B['race'][0] + 0.3), 0.8)
add(B['race'][0], waves(B['race'][1] - B['race'][0] + 0.3), 0.8)
add(W('race', 'BLASTS') - 0.1, shiphorn(0.7), 0.5)
add(W('race', 'CHIN') - 0.05, S.whistle(), 0.5)
add(B['question'][0] + 0.02, S.boing(), 0.7)
add(W('question', 'GUESS') - 0.1, S.chime(), 0.5)
add(B['wave'][0], engine(B['wave'][1] - B['wave'][0]), 0.7)
add(W('wave', 'WALL') - 0.2, roar(2.5), 1.0)
add(W('wave', 'BURNS') - 0.05, S.pop(400), 0.7)
add(W('reason', 'CANCELS') - 0.05, S.chime(), 0.6)
add(W('reason', 'NOISE-CANCELLING') - 0.05, S.pop(600), 0.6)
for w in ('DRAG', 'FUEL'):
    add(W('reason', w) - 0.05, S.pop(800), 0.6)
add(B['glide'][0], waves(B['glide'][1] - B['glide'][0] + 0.2), 0.6)
add(B['glide'][0] + 0.1, S.chime(), 0.5)
add(B['fail'][0] + 0.05, cough(), 0.9)
add(W('fail', 'COUGHS') + 0.2, cough(), 0.9)
add(W('fail', 'DIES') - 0.05, S.whoosh(0.6, up=False), 0.7)
add(W('fail', 'PADDLES') + 0.1, splash(), 0.4)
add(W('fail', 'PADDLES') + 0.7, splash(), 0.4)
add(W('fail', 'CLONK') - 0.05, clank(), 1.0)
add(B['loop'][0] + 0.2, shiphorn(0.8), 0.5)
add(W('loop', 'COPIES') - 0.05, S.chime(), 0.6)
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep015/mix.wav', mix, SR)
print('total', TOTAL)
