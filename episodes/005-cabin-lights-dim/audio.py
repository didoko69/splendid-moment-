import sys, numpy as np, soundfile as sf
sys.path.insert(0, '/home/claude/ep005')
import sfx as S
import comp as C
SR = S.SR
B = {nm: (st, en) for nm, fn, st, en in C.scene_bounds()}
L = {nm: en - st for nm, (st, en) in B.items()}
TOTAL = B['brush'][1]
mix = np.zeros(int((TOTAL + 1) * SR))
def add(t, y, g=1.0):
    i = int(t * SR)
    if i >= len(mix) or i < 0: return
    y = y[:len(mix) - i]
    mix[i:i + len(y)] += y * g
def at(nm, f): return B[nm][0] + L[nm] * f
def wt(nm, w): return B[nm][0] + C.word_t(nm, w)

def jet(d, rise=False):
    tt = S.t(d); n = S.noise(d)
    lo = S.lp(n, 40); hi = S.lp(n, 6) - S.lp(n, 30)
    f = np.linspace(1400, 700, len(tt)) if rise else np.full(len(tt), 900)
    whine = 0.15 * np.sin(2 * np.pi * np.cumsum(f) / SR)
    y = 2.5 * lo + 0.8 * hi + whine
    e = np.minimum(1, tt / 0.6) * np.minimum(1, (d - tt) / 0.5)
    return 0.4 * y / np.abs(y).max() * e

def beep(f=1200, d=0.09):
    tt = S.t(d)
    return 0.25 * np.sin(2 * np.pi * f * tt) * S.env(len(tt), 0.005, 0.02)

def click():
    tt = S.t(0.03)
    return 0.6 * S.hp(S.noise(0.03), 2) * np.exp(-tt * 250)

def powerdown(d=0.8):
    tt = S.t(d)
    f = np.linspace(400, 40, len(tt))
    y = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.5 + np.sin(2 * np.pi * np.cumsum(f) / SR)
    return 0.22 * S.lp(y, 4) * np.exp(-tt * 2.5)

def alarm(d=1.6):
    tt = S.t(d)
    f = np.where((tt * 4).astype(int) % 2 == 0, 880, 660)
    return 0.18 * np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * S.env(len(tt), 0.01, 0.1)

def bonk(f=180):
    tt = S.t(0.25)
    return 0.6 * np.sin(2 * np.pi * f * tt * (1 - 0.5 * tt)) * np.exp(-tt * 18)

def sting():
    d = 0.9; tt = S.t(d)
    return 0.25 * sum(np.sin(2 * np.pi * f * tt) for f in (196, 233, 277)) * np.exp(-tt * 3)

def slide(d=0.7):
    tt = S.t(d)
    return 0.25 * np.sin(2 * np.pi * np.cumsum(np.linspace(900, 300, len(tt))) / SR) * S.env(len(tt), 0.02, 0.2)

v, vsr = sf.read('/home/claude/ep005/voice.wav')
idx = np.linspace(0, len(v) - 1, int(len(v) * SR / vsr))
v = np.interp(idx, np.arange(len(v)), v)
m = S.music(TOTAL)
m[-int(1.0 * SR):] *= np.linspace(1, 0, int(1.0 * SR))
add(0, m, 0.42)
for nm, (st, en) in B.items():
    if nm not in ('dim', 'boss', 'rival', 'stakes'): add(st - 0.12, S.whoosh(0.3), 0.35)
td = wt('dim', 'DIMS') - 0.05
add(td, click(), 1.0); add(td + 0.05, powerdown(0.9), 0.6)
add(B['boss'][0] + 0.05, S.boing(), 0.6)
add(wt('boss', 'WONDERFUL') - 0.1, S.pop(500), 0.8)
add(B['rival'][0] + 0.05, S.pop(700), 0.8)
add(wt('rival', 'MY') - 0.1, S.chime(), 0.5)
add(B['stakes'][0] + 0.3, S.whistle(), 0.8)
add(wt('stakes', 'CLEANS') - 0.1, S.splat(), 0.7)
add(B['fly'][0], jet(L['fly'] + 0.2), 0.6)
add(wt('fly', 'HIS') - 0.1, S.pop(400), 0.8)
tw = wt('fly', 'WHILE') - 0.1
for k in range(6): add(tw + k * 0.22, S.pop(700 + 120 * (k % 3)), 0.5)
add(B['mock'][0] + 0.02, beep(1400), 1.0); add(B['mock'][0] + 0.14, beep(1400), 1.0)
add(B['mock'][0], jet(L['mock']), 0.3)
add(wt('mock', 'BAT') - 0.1, S.horn(0.25, (523, 659)), 0.4)
add(B['question'][0] + 0.02, S.boing(), 0.8)
add(B['land'][0], jet(2.5, rise=True), 0.8)
add(at('land', 0) + 1.25, S.screech(1.0), 0.5)
tc = wt('land', 'CUTS') - 0.1
add(tc + 0.45, click(), 1.0); add(tc + 0.5, powerdown(0.8), 0.9)
add(wt('land', 'SURPRISE') - 0.1, alarm(min(1.6, B['land'][1] - wt('land', 'SURPRISE'))), 0.8)
add(B['eyes'][0] + 0.2, S.pop(800), 0.7)
add(wt('eyes', 'LIKE') - 0.1, S.chime(), 0.6)
add(B['early'][0] + 0.1, S.pop(800), 0.7); add(B['early'][0] + 0.6, S.pop(900), 0.7)
add(wt('early', 'SO') - 0.1, powerdown(0.6), 0.6)
add(wt('early', 'WAY') - 0.1, S.chime(), 0.7)
ts = wt('escape', 'SLIDE') - 0.1
for k in range(4): add(ts + 0.2 + k * 0.17, slide(0.5), 0.6)
add(ts + 0.1, S.chime(), 0.5)
tb = wt('blind', 'THEY') - 0.1
for k, f in enumerate((180, 150, 210)): add(tb + 0.5 + k * 0.45, bonk(f), 0.9)
add(wt('blind', 'PILE') - 0.1, S.crash(0.6), 0.45)
add(B['brush'][0] + 0.4, sting(), 0.8)
add(wt('brush', 'FLASHLIGHT') + 0.4, click(), 1.0)
# duck music under voice
env = np.abs(np.concatenate([v, np.zeros(max(0, len(mix) - len(v)))]))[:len(mix)]
k = int(0.15 * SR); env = np.convolve(env, np.ones(k) / k, mode='same')
mix *= 1 - 0.45 * np.clip(env * 12, 0, 1)
mix[:len(v)] += v[:len(mix)]
mix = mix[:int(TOTAL * SR)]
mix /= max(1.0, np.abs(mix).max() / 0.97)
sf.write('/home/claude/ep005/mix.wav', mix, SR)
print('total', TOTAL)
