"""Procedural TOR sound effects (generators taken from sfx_mix.py). Seeded, so deterministic."""
import numpy as np
from scipy import signal

SR = 48000
rng = np.random.default_rng(7)

def env_exp(n, tau): return np.exp(-np.arange(n) / SR / tau)
def bp(x, lo, hi, order=3):
    sos = signal.butter(order, [lo, hi], btype='band', fs=SR, output='sos')
    return signal.sosfilt(sos, x)
def lp(x, f, order=3):
    sos = signal.butter(order, f, btype='low', fs=SR, output='sos')
    return signal.sosfilt(sos, x)
def hp(x, f, order=3):
    sos = signal.butter(order, f, btype='high', fs=SR, output='sos')
    return signal.sosfilt(sos, x)
def norm(x): return x / (np.max(np.abs(x)) + 1e-9)

def paper_tick():
    n = int(0.12 * SR)
    nz = bp(rng.standard_normal(n), 1800, 7000) * env_exp(n, 0.006)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (190 - 60 * t / 0.03 * (t < 0.03)) * t) * env_exp(n, 0.012) * 0.5
    return norm(nz * 0.9 + body)

def soft_thud():
    n = int(0.45 * SR); t = np.arange(n) / SR
    f = 48 + 55 * np.exp(-t / 0.05); ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * env_exp(n, 0.11)
    tr = lp(rng.standard_normal(n), 700) * env_exp(n, 0.018) * 1.2
    return norm(body + tr)

def marker_swipe():
    n = int(0.42 * SR); t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    sweep = bp(nz, 1200, 3600, 2)
    grain = 0.6 + 0.4 * np.sin(2 * np.pi * 55 * t + np.cumsum(rng.standard_normal(n)) * 0.002)
    e = np.minimum(1, t / 0.05) * np.exp(-np.maximum(0, t - 0.22) / 0.08)
    return norm(sweep * grain * e)

def pencil_scratch():
    n = int(0.62 * SR); out = np.zeros(n)
    for k, (s, d) in enumerate([(0.0, 0.17), (0.20, 0.17), (0.40, 0.17)]):
        m = int(d * SR); i = int(s * SR); tt = np.arange(m) / SR
        g = hp(rng.standard_normal(m), 3200)
        pulses = (rng.random(m // 60 + 1) ** 2)
        amp = np.repeat(pulses, 60)[:m]
        e = np.sin(np.pi * tt / d) ** 1.5
        out[i:i + m] += g * amp * e * (0.7 + 0.15 * k)
    return norm(out)

def slab_swipe():
    n = int(0.34 * SR); t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    x = bp(nz, 700, 6500, 2)
    crackle = (rng.random(n) > 0.9985) * rng.standard_normal(n) * 6
    e = np.sin(np.pi * np.clip(t / 0.30, 0, 1)) ** 2
    return norm((x + hp(crackle, 1500) * 0.5) * e)

def stamp_hit():
    n = int(0.32 * SR); t = np.arange(n) / SR
    slap = bp(rng.standard_normal(n), 900, 3200) * env_exp(n, 0.014)
    thump = np.sin(2 * np.pi * (95 + 70 * np.exp(-t / 0.03)) * t) * env_exp(n, 0.07)
    return norm(slap * 0.8 + thump * 1.1)

GEN = {f.__name__: f for f in (paper_tick, soft_thud, marker_swipe, pencil_scratch, slab_swipe, stamp_hit)}


def make(name):
    """Return one effect, peak-normalised to 1.0."""
    global rng
    rng = np.random.default_rng(7)
    return GEN[name]()
