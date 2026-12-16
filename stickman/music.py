#!/usr/bin/env python3
"""Original phonk-style beat (synthesized, no samples): 808 bass, cowbell melody, hats, clap.
python3 music.py <seconds> <out.wav> [seed] [cuts as comma list of start:end seconds where the beat drops out]
"""
import sys, numpy as np, wave

SR = 44100
dur = float(sys.argv[1]); outp = sys.argv[2]
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
cuts = []
if len(sys.argv) > 4 and sys.argv[4]:
    cuts = [tuple(map(float, c.split(":"))) for c in sys.argv[4].split(",")]
rng = np.random.default_rng(seed)
BPM = 140.0
beat = 60.0 / BPM
n = int(dur * SR) + SR
mix = np.zeros(n, np.float32)

def add(sig, t, g=1.0):
    i = int(t * SR)
    if i >= n: return
    e = min(n, i + len(sig))
    mix[i:e] += sig[:e - i] * g

def env(L, a=0.002, d=0.2):
    t = np.arange(L) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)

def kick():
    L = int(0.45 * SR); t = np.arange(L) / SR
    f = 50 + 120 * np.exp(-t * 35)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(L, 0.001, 0.18)

def k808(freq, length, glide_to=None):
    L = int(length * SR); t = np.arange(L) / SR
    f = np.full(L, freq) if glide_to is None else freq + (glide_to - freq) * np.clip(t / 0.08, 0, 1)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR)
    s = np.tanh(s * 2.2)
    return s * env(L, 0.003, length * 0.9)

def hat(L=0.05):
    L = int(L * SR)
    w = rng.standard_normal(L)
    w = np.diff(np.concatenate([[0], w]))  # crude highpass
    return w * env(L, 0.0005, 0.012) * 0.5

def clap():
    L = int(0.25 * SR); w = rng.standard_normal(L)
    e = np.zeros(L)
    for o in (0, 0.01, 0.02):
        i = int(o * SR); e[i:] += np.exp(-np.arange(L - i) / SR / 0.06)
    return w * e * 0.35

def cowbell(freq, length=0.22):
    L = int(length * SR); t = np.arange(L) / SR
    s = np.sign(np.sin(2 * np.pi * freq * t)) + np.sign(np.sin(2 * np.pi * freq * 1.48 * t))
    return s * env(L, 0.001, 0.09) * 0.18

# A minor phonk riff (cowbell), 2 bars
root = 220.0
scale = [0, 3, 5, 7, 10, 12]
riffs = [[0, 3, 7, 5, 3, 0, 10, 7], [0, 0, 3, 5, 7, 5, 3, 10]]
riff = riffs[seed % 2]
bass_notes = [55.0, 55.0, 65.41, 49.0]  # A1 A1 C2 G1

t = 0.0; bar = 0
while t < dur:
    for b in range(4):
        tb = t + b * beat
        if b in (0,) or (b == 2 and bar % 2 == 1):
            add(kick(), tb, 0.9)
        if b == 2:
            add(clap(), tb, 0.8)
        for h in range(2):
            add(hat(), tb + h * beat / 2, 0.35)
        if b == 3 and bar % 2 == 1:   # triplet roll
            for h in range(3):
                add(hat(0.03), tb + beat / 2 + h * beat / 6, 0.3)
    bn = bass_notes[bar % 4]
    add(k808(bn, beat * 1.8, glide_to=bn * (1.12 if bar % 4 == 3 else 1)), t, 0.55)
    add(k808(bn, beat * 1.6), t + 2.5 * beat, 0.45)
    for k, step in enumerate(riff):
        f = root * 2 ** (step / 12)
        add(cowbell(f), t + k * beat / 2, 0.9 if k % 2 == 0 else 0.6)
    t += 4 * beat; bar += 1

# drop-outs (time-jump cards): duck to near silence with a riser + impact on return
for a, b in cuts:
    i0, i1 = int(a * SR), int(b * SR)
    mix[i0:i1] *= 0.06
    L = i1 - i0
    tt = np.arange(L) / SR
    riser = rng.standard_normal(L) * np.linspace(0, 0.25, L)
    mix[i0:i1] += riser.astype(np.float32)
    add(k808(41.2, 1.2) * 1.2, b, 0.9)

mix = mix[:int(dur * SR)]
# fade out last 1.2s
fl = int(1.2 * SR); mix[-fl:] *= np.linspace(1, 0, fl)
mix = np.tanh(mix * 1.1)
mix /= max(1e-6, np.abs(mix).max()) / 0.85
with wave.open(outp, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())
print(outp)
