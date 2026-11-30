"""Synthesised (original) sound effects in DMX format, picked by the
engine's sound tag name. Real recordings in art/sounds/<tag>.wav override."""
import struct, hashlib
import numpy as np

RATE = 11025


def dmx(x):
    x = np.clip(np.asarray(x, np.float64), -1, 1)
    b = (x * 127 + 128).astype(np.uint8)
    pad_a = bytes([b[0]]) * 16 if len(b) else b'\x80' * 16
    pad_b = bytes([b[-1]]) * 16 if len(b) else b'\x80' * 16
    data = pad_a + b.tobytes() + pad_b
    return struct.pack('<HHI', 3, RATE, len(data)) + data


def _t(sec):
    return np.arange(int(RATE * sec)) / RATE


def env(n, a=0.005, d=0.2, shape=2.0):
    t = np.arange(n) / RATE
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(d, 1e-3) * shape)
    return e


def noise(n, rng, lp=0.5):
    x = rng.standard_normal(n)
    # one-pole low pass; lp 0..1 (1 = no filtering)
    y = np.empty(n)
    acc = 0.0
    for i in range(n):
        acc += (x[i] - acc) * lp
        y[i] = acc
    return y / (np.abs(y).max() + 1e-9)


def growl(rng, sec=0.6, f0=90, f1=60, rough=0.6):
    t = _t(sec)
    f = np.linspace(f0, f1, len(t)) * (1 + 0.08 * np.sin(2 * np.pi * 7 * t))
    ph = np.cumsum(2 * np.pi * f / RATE)
    x = np.sign(np.sin(ph)) * 0.5 + np.sin(ph * 2.01) * 0.3
    x = x * (1 - rough) + noise(len(t), rng, 0.3) * rough * (0.5 + 0.5 * np.sin(ph * 0.5))
    return x * env(len(t), 0.03, sec * 0.6, 1.5)


def whoosh(rng, sec=0.3, lp=0.15):
    n = int(RATE * sec)
    x = noise(n, rng, lp)
    return x * np.sin(np.linspace(0, np.pi, n)) ** 2


def thud(rng, sec=0.25, f=70):
    t = _t(sec)
    x = np.sin(2 * np.pi * f * t * np.exp(-t * 6)) + noise(len(t), rng, 0.4) * 0.4
    return x * env(len(t), 0.001, sec * 0.3)


def clang(rng, sec=0.5, f=620):
    t = _t(sec)
    x = sum(np.sin(2 * np.pi * f * r * t) * a for r, a in ((1, 1), (2.76, 0.6), (5.4, 0.4), (8.9, 0.2)))
    return x / 2 * env(len(t), 0.001, sec * 0.4) + noise(len(t), rng, 0.8) * env(len(t), 0.001, 0.02)


def chime(rng, sec=0.5, f=880):
    t = _t(sec)
    x = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 1.5 * t * (t > 0.08))
    return x * 0.6 * env(len(t), 0.002, sec * 0.5)


def boom(rng, sec=0.9):
    n = int(RATE * sec)
    return noise(n, rng, 0.08) * env(n, 0.002, sec * 0.35) * 1.2


def zap(rng, sec=0.35, f0=1200, f1=200):
    t = _t(sec)
    f = np.geomspace(f0, f1, len(t))
    ph = np.cumsum(2 * np.pi * f / RATE)
    return (np.sign(np.sin(ph)) * 0.4 + noise(len(t), rng, 0.9) * 0.3) * env(len(t), 0.001, sec * 0.5)


def grind(rng, sec=1.0):
    n = int(RATE * sec)
    t = np.arange(n) / RATE
    x = noise(n, rng, 0.2) * (0.6 + 0.4 * np.sin(2 * np.pi * 13 * t))
    return x * np.minimum(1, t / 0.05) * np.minimum(1, (sec - t) / 0.1) * 0.6


def scream(rng, sec=0.9, f0=500, f1=220):
    t = _t(sec)
    f = np.linspace(f0, f1, len(t)) * (1 + 0.04 * np.sin(2 * np.pi * 9 * t))
    ph = np.cumsum(2 * np.pi * f / RATE)
    x = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph) + noise(len(t), rng, 0.6) * 0.2
    return x * 0.5 * env(len(t), 0.02, sec * 0.7, 1.2)


def drip(rng):
    t = _t(0.15)
    f = 1400 * np.exp(-t * 20) + 500
    return np.sin(np.cumsum(2 * np.pi * f / RATE)) * env(len(t), 0.001, 0.04) * 0.6


def tick(rng):
    return clang(rng, 0.05, 2000) * 0.5


def silence(rng):
    return np.zeros(64)


def pick(tag, rng):
    t = tag.lower()
    h = int(hashlib.md5(tag.encode()).hexdigest()[:6], 16)
    pitch = 0.8 + (h % 100) / 250.0
    if 'ambient' in t or 'startuptick' in t:
        return silence(rng)
    if 'death' in t and 'player' in t:
        return scream(rng, 1.1, 420 * pitch, 160)
    if 'falling' in t or 'scream' in t:
        return scream(rng, 1.2, 700 * pitch, 300)
    if 'death' in t:
        return growl(rng, 0.9, 120 * pitch, 50, 0.7)
    if 'pain' in t:
        if 'player' in t:
            return scream(rng, 0.35, 380 * pitch, 300)
        return growl(rng, 0.35, 160 * pitch, 120, 0.5)
    if 'sight' in t or 'active' in t or 'grunt' in t:
        return growl(rng, 0.7, 110 * pitch, 80, 0.6)
    if 'explode' in t or 'crash' in t or 'quake' in t or 'thunder' in t or 'boom' in t:
        return boom(rng, 0.9)
    if 'lightning' in t or 'zap' in t or 'magewand' in t or 'shards' in t:
        return zap(rng, 0.35, 1800 * pitch, 300)
    if 'fire' in t or 'flame' in t or 'ignite' in t or 'attack' in t or 'incant' in t or 'cast' in t:
        return whoosh(rng, 0.35, 0.25)
    if 'miss' in t or 'swing' in t or 'woosh' in t or 'wind' in t:
        return whoosh(rng, 0.22, 0.35)
    if 'hitwall' in t or 'meleehit' in t or 'hamhit' in t:
        return clang(rng, 0.35, 500 * pitch)
    if 'hit' in t:
        return thud(rng, 0.25, 90 * pitch)
    if 'land' in t or 'splat' in t:
        return thud(rng, 0.2, 60)
    if 'door' in t or 'platform' in t or 'move' in t or 'stone' in t:
        if 'close' in t or 'stop' in t or 'locked' in t:
            return thud(rng, 0.3, 55)
        return grind(rng, 1.0)
    if 'pickup' in t or 'menu' in t or 'switch' in t or 'puzzle' in t or 'bell' in t or 'weaponbuild' in t:
        return chime(rng, 0.4 if 'menu' not in t else 0.1, 880 * pitch)
    if 'teleport' in t or 'respawn' in t or 'spirit' in t:
        return zap(rng, 0.8, 200, 1600)
    if 'drip' in t:
        return drip(rng)
    if 'clock' in t or 'tick' in t:
        return tick(rng)
    if 'shatter' in t or 'glass' in t or 'pottery' in t or 'break' in t:
        return clang(rng, 0.4, 1400) * 0.6 + boom(rng, 0.4)[:int(RATE * 0.4)] * 0.4
    if 'splash' in t or 'gloop' in t or 'sizzle' in t:
        return whoosh(rng, 0.4, 0.5)
    return thud(rng, 0.2, 150 * pitch)


def build(tags):
    """returns (sndinfo text, [(lump, data)])"""
    rng = np.random.default_rng(42)
    lines, lumps = ['; Hollow sound definitions (generated)', '$ARCHIVEPATH c:\\hollow', ''], []
    for i, tag in enumerate(tags):
        name = 'HS%03d' % i
        x = pick(tag, rng)
        lumps.append((name, dmx(x)))
        lines.append('%-32s %s' % (tag, name))
    lumps.append(('DEFAULT', dmx(thud(rng, 0.1, 200))))
    return '\n'.join(lines) + '\n', lumps
