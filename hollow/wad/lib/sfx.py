"""Sound effects for Lytelfort, synthesised from physical models (all
original). DMX format, 11025 Hz 8-bit, picked by the engine's sound tag.

The building blocks:
  voice()    source-filter voice: a glottal pulse train with jitter, shimmer,
             breath and roughness (subharmonics) through vowel formants;
             monster growls, player grunts and screams
  modal()    a struck object as a set of damped resonant modes (metal, wood,
             stone, glass) excited by a short contact noise
  swish()    air moved by a blade: noise through a band-pass whose centre
             rises and falls with the blade's speed
  string()   a plucked string (Karplus-Strong): the crossbow
  crackle()  random impulses through a resonance: fire, sparks, grit
  creak()    stick-slip friction: wooden doors, ropes, valves
  room()     a short stone-room reverb added to almost everything

Needs numpy and scipy."""
import hashlib
import struct
import numpy as np
from scipy.signal import lfilter, butter, sosfilt

RATE = 11025
NY = RATE / 2


# ------------------------------------------------------------------ output
def dmx(x):
    x = np.asarray(x, np.float64)
    pk = np.abs(x).max() if len(x) else 0
    if pk > 0:
        x = x / pk * 0.92
    x = np.tanh(x * 1.15) / np.tanh(1.15)                      # gentle limiter
    if len(x) > 64:                                             # drop the silent tail,
        loud = np.nonzero(np.abs(x) > 2.0 / 126)[0]             # then fade the last 15ms
        if len(loud):
            x = x[:max(64, loud[-1] + 1)]
        f = min(len(x) // 4, int(RATE * 0.015))
        x[len(x) - f:] *= np.linspace(1, 0, f) ** 2
    rng = np.random.default_rng(len(x))
    d = (rng.random(len(x)) - rng.random(len(x))) * 0.6         # TPDF dither for 8 bits
    b = np.clip(np.round(x * 126 + 128 + d), 1, 255).astype(np.uint8)
    pad_a = bytes([128]) * 16
    pad_b = bytes([128]) * 16
    data = pad_a + b.tobytes() + pad_b
    return struct.pack('<HHI', 3, RATE, len(data)) + data


# ------------------------------------------------------------------ helpers
def N(sec):
    return max(1, int(RATE * sec))


def t_(n):
    return np.arange(n) / RATE


def env(n, a=0.005, d=0.2, sustain=0.0, r=None):
    """attack a seconds, exponential decay with time constant d"""
    t = t_(n)
    e = np.minimum(1, t / max(a, 1e-4)) * (sustain + (1 - sustain) * np.exp(-np.maximum(t - a, 0) / max(d, 1e-4)))
    if r:
        e *= np.clip((t[-1] - t) / r, 0, 1)
    return e


def adsr(n, a, hold, r):
    t = t_(n)
    return np.clip(t / max(a, 1e-4), 0, 1) * np.clip((t[-1] - t) / max(r, 1e-4), 0, 1) ** 1.5 * (t < a + hold + r + 1)


def bp(x, fc, q=2.0):
    fc = np.clip(fc, 30, NY * 0.95)
    lo, hi = fc / (1 + 0.5 / q), fc * (1 + 0.5 / q)
    sos = butter(2, [lo / NY, min(hi / NY, 0.98)], 'band', output='sos')
    return sosfilt(sos, x)


def lp(x, fc, order=2):
    return sosfilt(butter(order, min(fc / NY, 0.98), 'low', output='sos'), x)


def hp(x, fc, order=2):
    return sosfilt(butter(order, max(fc / NY, 0.002), 'high', output='sos'), x)


def reson(x, f, bw):
    """two-pole resonator (formant) at f Hz, bandwidth bw Hz; f may vary"""
    n = len(x)
    f = np.broadcast_to(np.asarray(f, np.float64), (n,))
    r = np.exp(-np.pi * bw / RATE)
    y = np.zeros(n)
    y1 = y2 = 0.0
    c = 2 * r * np.cos(2 * np.pi * f / RATE)
    g = (1 - r * r) * 0.5
    for i in range(n):
        v = g * x[i] + c[i] * y1 - r * r * y2
        y2, y1 = y1, v
        y[i] = v
    return y


def sweep_bp(x, f, q=3.0, block=64):
    """band-pass whose centre f (array) changes over time, in short blocks"""
    out = np.zeros(len(x))
    zi = None
    for s in range(0, len(x), block):
        fc = float(np.clip(np.mean(f[s:s + block]), 40, NY * 0.9))
        lo, hi = fc / (1 + 0.5 / q), min(fc * (1 + 0.5 / q), NY * 0.98)
        b, a = butter(2, [lo / NY, hi / NY], 'band')
        if zi is None or len(zi) != max(len(a), len(b)) - 1:
            zi = np.zeros(max(len(a), len(b)) - 1)
        out[s:s + block], zi = lfilter(b, a, x[s:s + block], zi=zi)
    return out


def white(n, rng):
    return rng.standard_normal(n)


def pink(n, rng):
    w = rng.standard_normal(n)
    b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
    a = [1, -2.494956002, 2.017265875, -0.522189400]
    return lfilter(b, a, w) * 8


def mix(*parts):
    n = max(len(p) for p in parts)
    out = np.zeros(n)
    for p in parts:
        out[:len(p)] += p
    return out


def at(x, sec, n=None):
    """x delayed by sec"""
    d = int(sec * RATE)
    out = np.zeros((n or (d + len(x))))
    m = min(len(x), len(out) - d)
    if m > 0:
        out[d:d + m] = x[:m]
    return out


def room(x, size=0.6, wet=0.18, damp=0.45):
    """small Schroeder reverb: stone rooms and crypts"""
    tail = int(RATE * (0.25 + size * 0.6))
    x = np.concatenate([x, np.zeros(tail)])
    combs = [int(d * (0.6 + size * 0.6)) for d in (347, 419, 487, 557)]
    out = np.zeros(len(x))
    for d in combs:
        g = 0.70 + 0.12 * size
        # comb with a low-pass in the loop (damping)
        y = np.zeros(len(x))
        lpz = 0.0
        buf = np.zeros(d)
        for i in range(len(x)):
            j = i % d
            o = buf[j]
            lpz = o * (1 - damp) + lpz * damp
            buf[j] = x[i] + lpz * g
            y[i] = o
        out += y
    out /= len(combs)
    for d, g in ((113, 0.6), (37, 0.6)):
        b = np.zeros(d + 1)
        b[0], b[d] = -g, 1
        a = np.zeros(d + 1)
        a[0], a[d] = 1, -g
        out = lfilter(b, a, out)
    return x * (1 - wet * 0.5) + out * wet * 3


# ------------------------------------------------------------------ voices
VOWELS = {     # formant frequencies and bandwidths (Hz) for a male voice
    'a': ((730, 90), (1090, 110), (2440, 160)),
    'o': ((570, 80), (840, 100), (2410, 160)),
    'u': ((300, 70), (870, 100), (2240, 160)),
    'e': ((530, 80), (1840, 120), (2480, 160)),
    'i': ((390, 70), (1990, 120), (2550, 160)),
    'uh': ((640, 90), (1190, 110), (2390, 160)),
    'r': ((480, 120), (1300, 160), (1700, 200)),      # a throaty, narrowed growl
}


def glottal(f0, rng, jitter=0.01, shimmer=0.08, sub=0.0, open_q=0.6):
    """pulse train at a varying pitch f0 (array): Rosenberg-like pulses with
    jitter and shimmer; sub mixes in every-other-pulse emphasis (roughness)"""
    n = len(f0)
    out = np.zeros(n)
    i, k = 0, 0
    while i < n:
        f = max(30, f0[i] * (1 + rng.normal(0, jitter)))
        per = int(RATE / f)
        op = max(2, int(per * open_q))
        amp = 1 + rng.normal(0, shimmer) + (sub if k % 2 else -sub)
        tt = np.arange(op) / op
        pulse = (0.5 - 0.5 * np.cos(np.pi * tt * 2)) * (tt < 1) * amp
        e = min(n, i + op)
        out[i:e] += np.diff(np.concatenate([[0], pulse]))[:e - i]   # flow derivative
        i += per
        k += 1
    return out


def voice(sec, f0a, f0b, vowel='a', rng=None, rough=0.2, breath=0.15, gurgle=0.0, shift=1.0,
          vib=0.0, a=0.02, r=0.12, curve=1.0, vowel2=None, helmet=0.0):
    """a voiced cry from pitch f0a to f0b. shift scales formants (bigger
    or smaller body); rough adds subharmonics and noise; gurgle adds a wet
    flutter; helmet adds a hollow metal resonance"""
    n = N(sec)
    t = t_(n)
    u = (t / t[-1]) ** curve
    f0 = f0a + (f0b - f0a) * u
    f0 = f0 * (1 + vib * np.sin(2 * np.pi * 5.5 * t))
    src = glottal(f0, rng, 0.015 + rough * 0.03, 0.08 + rough * 0.2, rough * 0.6)
    asp = hp(white(n, rng), 400) * (breath + rough * 0.3)
    src = src + asp * 0.25
    if gurgle:
        src *= 1 + gurgle * np.sign(np.sin(2 * np.pi * (18 + 6 * np.sin(t * 9)) * t)) * 0.6
    F = VOWELS[vowel]
    F2 = VOWELS[vowel2] if vowel2 else F
    y = np.zeros(n)
    for (fa, bwa), (fb, bwb), g in zip(F, F2, (1.0, 0.6, 0.25)):
        f = (fa + (fb - fa) * u) * shift
        y += reson(src, f, (bwa + bwb) / 2 * (1 + rough)) * g
    if helmet:
        d = int(RATE / 420)
        y = y + helmet * np.concatenate([np.zeros(d), y[:-d]]) * 0.8
    return hp(y, 60) * adsr(n, a, sec - a - r, r)


# ------------------------------------------------------------------ struck things
MODES = {    # (frequency ratios, decay seconds, amplitudes)
    'metal': ((1.0, 2.76, 5.40, 8.93, 13.3), (0.55, 0.40, 0.28, 0.18, 0.1), (1, 0.7, 0.5, 0.35, 0.2)),
    'blade': ((1.0, 2.32, 4.25, 6.63, 9.4), (0.35, 0.25, 0.18, 0.12, 0.08), (1, 0.8, 0.6, 0.4, 0.3)),
    'wood': ((1.0, 2.57, 4.21, 6.9), (0.06, 0.04, 0.03, 0.02), (1, 0.6, 0.35, 0.2)),
    'stone': ((1.0, 1.87, 3.1, 4.7), (0.03, 0.025, 0.02, 0.015), (1, 0.7, 0.5, 0.3)),
    'glass': ((1.0, 2.32, 3.9, 5.6, 7.7), (0.4, 0.3, 0.22, 0.15, 0.1), (1, 0.6, 0.45, 0.3, 0.2)),
    'bone': ((1.0, 2.2, 3.7), (0.04, 0.03, 0.02), (1, 0.5, 0.3)),
}


def modal(kind, f, sec, rng, hard=0.5, spread=0.02):
    n = N(sec)
    t = t_(n)
    ratios, decs, amps = MODES[kind]
    y = np.zeros(n)
    for r, d, a in zip(ratios, decs, amps):
        fr = f * r * (1 + rng.normal(0, spread))
        if fr >= NY * 0.95:
            continue
        beat = 1 + 0.15 * np.sin(2 * np.pi * rng.uniform(1, 4) * t) if kind in ('metal', 'glass') else 1
        y += a * np.sin(2 * np.pi * fr * t + rng.uniform(0, 6.28)) * np.exp(-t / d) * beat
    contact = hp(white(n, rng), 800 + 2500 * hard) * env(n, 0.0005, 0.004 + 0.01 * (1 - hard))
    return y * 0.6 + contact * (0.3 + hard * 0.5)


def thump(sec, f0, f1, rng, body=0.6):
    """a heavy soft impact: a falling sine plus low noise"""
    n = N(sec)
    t = t_(n)
    f = f1 + (f0 - f1) * np.exp(-t * 30)
    y = np.sin(np.cumsum(2 * np.pi * f / RATE)) * np.exp(-t / (sec * 0.25))
    y += lp(white(n, rng), 300) * env(n, 0.001, 0.03) * body
    return y


def flesh(rng, heavy=1.0):
    """a blade or club meeting a body: a wet slap, a thump, a short squelch"""
    n = N(0.35)
    slap = bp(white(n, rng), 1400, 1.2) * env(n, 0.0005, 0.018)
    sq = sweep_bp(white(n, rng), np.linspace(900, 350, n), 4) * env(n, 0.01, 0.06) * 0.7
    return mix(slap * 1.2, thump(0.3, 140 * heavy, 55, rng) * heavy, at(sq, 0.01))


def swish(rng, sec=0.28, f0=500, fpk=1800, q=2.5, level=1.0):
    n = N(sec)
    u = np.linspace(0, 1, n)
    speed = np.sin(np.pi * u ** 0.8) ** 2
    f = f0 + (fpk - f0) * speed
    return sweep_bp(white(n, rng), f, q) * speed * level


def string(f, sec, rng, bright=0.5):
    """Karplus-Strong pluck"""
    n = N(sec)
    p = int(RATE / f)
    buf = rng.uniform(-1, 1, p)
    out = np.zeros(n)
    k = 0.5 + 0.49 * bright
    for i in range(n):
        j = i % p
        o = buf[j]
        nxt = buf[(j + 1) % p]
        buf[j] = (o * k + nxt * (1 - k)) * 0.996
        out[i] = o
    return out * np.exp(-t_(n) / (sec * 0.5))


def crackle(sec, rng, rate=60, f=2500, q=3, decay=0.004, level=1.0):
    n = N(sec)
    imp = np.zeros(n)
    k = rng.poisson(rate * sec)
    for p in rng.integers(0, n, k):
        imp[p] += rng.uniform(0.3, 1) * rng.choice([-1, 1])
    kernel = np.exp(-t_(N(decay * 6)) / decay)
    y = np.convolve(imp, kernel)[:n]
    return bp(y, f, q) * level


def creak(sec, rng, f0=14, f1=30, res=(420, 900, 1600)):
    """stick-slip friction: a train of slips at a wandering rate through wood
    resonances"""
    n = N(sec)
    t = t_(n)
    rate = f0 + (f1 - f0) * (0.5 - 0.5 * np.cos(np.pi * t / t[-1])) + 4 * np.sin(2 * np.pi * 1.3 * t)
    ph = np.cumsum(rate / RATE)
    slips = np.diff(np.floor(ph), prepend=0) * rng.uniform(0.6, 1.0, n)
    y = sum(reson(slips, f, f * 0.06) * g for f, g in zip(res, (1, 0.6, 0.35)))
    return y * adsr(n, 0.04, sec - 0.15, 0.1)


def roar(sec, rng, lo=80, hi=900, a=0.01, d=0.3):
    """a burst of moving air: fire whoomp, explosion body"""
    n = N(sec)
    f = np.geomspace(hi, lo, n)
    y = sweep_bp(pink(n, rng), f, 0.8)
    return y * env(n, a, d)


def grind(sec, rng, f=180, rough=0.5):
    """stone dragged on stone"""
    n = N(sec)
    t = t_(n)
    am = 0.6 + 0.4 * np.abs(np.sin(2 * np.pi * (7 + 3 * np.sin(t * 2)) * t))
    y = bp(pink(n, rng), f * 2, 0.7) * am + crackle(sec, rng, 120, 1800, 2, 0.003, 0.4) * rough
    y += np.sin(2 * np.pi * f * 0.5 * t) * 0.15 * am
    return y * adsr(n, 0.08, sec - 0.25, 0.15)


def bubble(rng, f=900, sec=0.12):
    """a water drop / bubble: a sine whose pitch rises as it decays"""
    n = N(sec)
    t = t_(n)
    ff = f * (1 + 2.2 * t / sec)
    return np.sin(np.cumsum(2 * np.pi * ff / RATE)) * np.exp(-t / (sec * 0.3))


# ------------------------------------------------------------------ the sounds
def _p(tag):
    """a small per-tag pitch spread so similar sounds differ"""
    h = int(hashlib.md5(tag.encode()).hexdigest()[:6], 16)
    return 0.92 + (h % 100) / 600.0


# the heroes' voices: base pitch, formant scale (body size), roughness
PLAYER_VOICE = {'Fighter': (112, 0.95, 0.25), 'Cleric': (135, 1.0, 0.15), 'Mage': (118, 0.98, 0.35)}


def player(tag, rng):
    cls = 'Fighter' if 'Fighter' in tag else 'Cleric' if 'Cleric' in tag else 'Mage'
    f0, sh, rough = PLAYER_VOICE[cls]
    if 'Pain' in tag:
        return voice(0.26, f0 * 1.9, f0 * 1.3, 'uh', rng, rough + 0.2, 0.3, shift=sh, a=0.008, r=0.12,
                     curve=0.5)
    if 'Grunt' in tag:
        return voice(0.18, f0 * 1.2, f0 * 0.95, 'uh', rng, rough + 0.3, 0.4, shift=sh, a=0.01, r=0.1)
    if 'FailedUse' in tag:
        return voice(0.22, f0 * 1.05, f0 * 0.9, 'u', rng, rough, 0.5, shift=sh, a=0.03, r=0.12)
    if 'FallingScream' in tag:
        return voice(1.3, f0 * 3.2, f0 * 2.0, 'a', rng, rough + 0.2, 0.2, shift=sh, vib=0.02, a=0.03, r=0.3)
    if 'Burn' in tag:
        return mix(voice(1.4, f0 * 3.0, f0 * 1.5, 'a', rng, rough + 0.4, 0.3, shift=sh, vib=0.04, r=0.4),
                   crackle(1.5, rng, 90, 2200, 2, 0.004, 0.6), roar(1.2, rng, 60, 600, 0.02, 0.4) * 0.6)
    if 'Extreme' in tag or 'Crazy' in tag:
        k = 'Extreme' in tag
        return mix(voice(1.0, f0 * 2.6, f0 * 1.1, 'a', rng, rough + 0.4, 0.3, shift=sh, vib=0.03, r=0.35,
                         vowel2='uh'),
                   at(flesh(rng, 1.3), 0.0) * (0.8 if k else 0.3))
    if 'Death' in tag:
        return mix(voice(1.0, f0 * 2.2, f0 * 0.9, 'a', rng, rough + 0.25, 0.3, shift=sh, r=0.45, curve=0.7,
                         vowel2='uh'),
                   at(thump(0.3, 120, 50, rng), 0.75) * 0.6)
    return voice(0.2, f0, f0, 'uh', rng, rough, shift=sh)


MONSTER = {   # engine name -> (base pitch, formant shift, roughness, gurgle, helmet, vowel)
    'Ettin': (78, 0.80, 0.75, 0.5, 0.0, 'o'),       # the ghoul: wet, low, rotten
    'Centaur': (96, 0.85, 0.55, 0.0, 0.6, 'a'),     # the barrow knight: hollow, inside a helm
    'FireDemon': (260, 1.35, 0.6, 0.0, 0.0, 'e'),   # the ember imp: small, rasping, hissing
    'Bishop': (125, 1.0, 0.35, 0.0, 0.0, 'uh'),     # the ash cultist: a man, whispering
    'Serpent': (90, 0.8, 0.7, 0.3, 0.0, 'r'), 'Demon': (85, 0.8, 0.7, 0.2, 0.0, 'r'),
    'Wraith': (180, 1.2, 0.5, 0.0, 0.0, 'u'), 'Pig': (220, 1.3, 0.8, 0.0, 0.0, 'i'),
    'Maulator': (70, 0.75, 0.6, 0.0, 0.0, 'o'), 'IceGuy': (200, 1.2, 0.3, 0.0, 0.0, 'u'),
    'Sorcerer': (95, 0.85, 0.5, 0.0, 0.3, 'a'), 'Dragon': (55, 0.7, 0.9, 0.0, 0.0, 'r'),
    'Korax': (60, 0.7, 0.6, 0.0, 0.4, 'o'), 'PoisonShroom': (200, 1.2, 0.5, 0.3, 0.0, 'u'),
}


def monster(tag, rng):
    for name, (f0, sh, rough, gur, helm, vw) in MONSTER.items():
        if tag.startswith(name):
            break
    else:
        return None
    f0 *= _p(tag)
    if name == 'Bishop' and ('Sight' in tag or 'Active' in tag):
        # the cultist mutters: whispered syllables
        n = N(0.9)
        y = np.zeros(n)
        for k, vw2 in enumerate(('a', 'u', 'e', 'o')):
            s = voice(0.16, f0, f0 * 0.95, vw2, rng, 0.1, 1.5, shift=sh, a=0.02, r=0.06)
            y = mix(y, at(s, 0.05 + k * 0.2))
        return room(hp(y, 300), 0.7, 0.25)
    if 'Sight' in tag:
        y = voice(0.75, f0 * 1.5, f0 * 0.9, vw, rng, rough, 0.3, gur, sh, vib=0.03, helmet=helm, r=0.3,
                  vowel2='uh')
    elif 'Active' in tag:
        y = voice(0.5, f0, f0 * 0.85, vw, rng, rough + 0.1, 0.4, gur, sh, helmet=helm, r=0.25)
        if name == 'Centaur':    # armour shifting
            y = mix(y, modal('metal', 900, 0.3, rng, 0.8) * 0.15, at(modal('metal', 1250, 0.25, rng, 0.8), 0.12) * 0.1)
    elif 'Pain' in tag:
        y = voice(0.3, f0 * 2.0, f0 * 1.4, vw, rng, rough, 0.3, gur, sh, helmet=helm, a=0.005, r=0.12, curve=0.5)
    elif 'Death' in tag or 'Scream' in tag:
        y = mix(voice(1.1, f0 * 2.0, f0 * 0.6, vw, rng, rough + 0.1, 0.3, gur, sh, vib=0.04, helmet=helm,
                      r=0.5, curve=0.8, vowel2='uh'),
                at(thump(0.35, 110, 45, rng), 0.8) * 0.7)
        if name == 'Centaur':    # a knight in armour hitting the ground
            y = mix(y, at(modal('metal', 520, 0.6, rng, 0.9), 0.82) * 0.5)
        if name == 'FireDemon':  # the ember goes out
            y = mix(y, crackle(1.0, rng, 80, 2600, 2, 0.003, 0.5), at(roar(0.6, rng, 200, 2000, 0.01, 0.25), 0.4) * 0.4)
    elif 'Attack' in tag or 'Swing' in tag or 'Spawn' in tag or 'Command' in tag or 'Cast' in tag:
        y = mix(voice(0.35, f0 * 1.4, f0 * 1.1, vw, rng, rough + 0.2, 0.4, gur, sh, helmet=helm, a=0.01, r=0.15),
                swish(rng, 0.3, 400, 1400) * (0.6 if name in ('Ettin', 'Centaur', 'Maulator') else 0.2))
    elif 'Hit' in tag or 'MeleeHit' in tag:
        y = flesh(rng)
    else:
        y = voice(0.4, f0, f0, vw, rng, rough, 0.3, gur, sh, helmet=helm)
    return room(y, 0.6, 0.15)


def weapon(tag, rng):
    t = tag
    # --- Warden: the axe and the shield bash (Fighter)
    if t == 'FighterPunchMiss' or t == 'FighterHammerMiss':
        return swish(rng, 0.3, 350, 1500, 2.0)
    if t in ('FighterAxeHitThing', 'FighterPunchHitThing', 'FighterHammerHitThing'):
        return room(mix(swish(rng, 0.12, 600, 1600) * 0.3, at(flesh(rng, 1.2), 0.08),
                        at(modal('blade', 1450, 0.25, rng, 0.9), 0.08) * 0.2), 0.5, 0.12)
    if t in ('FighterPunchHitWall', 'FighterHammerHitWall'):
        return room(mix(at(modal('blade', 1650, 0.5, rng, 1.0), 0.0), modal('stone', 260, 0.15, rng, 0.9) * 0.8,
                        crackle(0.15, rng, 300, 3000, 2, 0.002, 0.6)), 0.6, 0.18)
    if t == 'FighterGrunt':
        return voice(0.18, 135, 105, 'uh', rng, 0.4, 0.4, shift=0.95, a=0.01, r=0.1)
    if t.startswith('FighterSword') or t.startswith('FighterHammer'):
        return room(mix(roar(0.5, rng, 120, 1500, 0.005, 0.15), modal('metal', 700, 0.5, rng, 0.8) * 0.4), 0.6, 0.15)
    # --- Hexblade: knives and the crossbow (Cleric)
    if t == 'ClericCStaffFire':
        return mix(modal('wood', 180, 0.15, rng, 0.9) * 0.8, string(196, 0.35, rng, 0.8) * 0.7,
                   at(swish(rng, 0.2, 900, 3000, 3), 0.01) * 0.5)
    if t in ('ClericCStaffHitThing',):
        return room(flesh(rng, 0.7), 0.5, 0.12)
    if t == 'ClericCStaffExplode':
        return room(mix(modal('wood', 420, 0.12, rng, 1.0), crackle(0.12, rng, 200, 2500, 2, 0.002, 0.5)), 0.6, 0.18)
    if t.startswith('ClericFlame'):
        return fire(rng, 0.7 if 'Fire' in t else 1.0)
    # --- Emberwright: fire, frost, lightning (Mage)
    if t == 'MageWandFire':
        return mix(roar(0.35, rng, 300, 2500, 0.003, 0.08), crackle(0.4, rng, 120, 3500, 2, 0.002, 0.5))
    if t.startswith('MageLightning'):
        n = N(0.6 if 'Continuous' not in t else 1.0)
        z = crackle(n / RATE, rng, 400, 3000, 1.2, 0.001, 1.0) * (0.6 + 0.4 * np.abs(np.sin(t_(n) * 37)))
        if 'Zap' in t or 'Fire' in t:
            z = mix(z, at(roar(0.8, rng, 40, 300, 0.01, 0.35), 0.03) * 0.9)
        return room(z, 0.8, 0.2)
    if t == 'MageShardsFire':
        y = mix(*[at(modal('glass', rng.uniform(2200, 3800), 0.35, rng, 1.0) * 0.4, k * 0.02) for k in range(5)])
        return mix(y, swish(rng, 0.3, 1500, 4000, 2) * 0.5)
    if t == 'MageShardsExplode':
        return room(mix(*[at(modal('glass', rng.uniform(1800, 4200), 0.4, rng, 1.0) * 0.5, k * 0.012)
                          for k in range(8)]), 0.6, 0.2)
    if t.startswith('MageStaff'):
        return room(mix(roar(0.9, rng, 50, 1200, 0.01, 0.3), crackle(1.0, rng, 100, 2500, 2, 0.003, 0.4)), 0.8, 0.2)
    return None


def fire(rng, size=1.0):
    """a fireball's whoomp and crackle"""
    return room(mix(roar(0.7 * size, rng, 60, 900, 0.02, 0.25 * size),
                    crackle(0.9 * size, rng, 70, 2400, 2, 0.004, 0.6)), 0.6, 0.15)


def explosion(rng, size=1.0):
    return room(mix(thump(0.8 * size, 90, 30, rng, 1.0) * 1.2, roar(1.0 * size, rng, 40, 2500, 0.002, 0.3 * size),
                    at(crackle(0.9 * size, rng, 60, 1500, 1.5, 0.006, 0.6), 0.05)), 0.9, 0.22)


def world(tag, rng):
    t = tag
    if t.startswith('Ambient') or t == 'StartupTick':
        return np.zeros(64)
    if t == 'DoorCreak' or t == 'DoorOpen':          # heavy wooden door on iron hinges
        return room(mix(creak(1.1, rng, 12, 26), thump(0.2, 70, 40, rng) * 0.2), 0.7, 0.18)
    if t in ('DoorCloseHeavy', 'DoorCloseLight'):
        return room(mix(thump(0.4, 90, 40, rng, 0.8), modal('wood', 140, 0.3, rng, 0.6) * 0.6,
                        at(modal('metal', 780, 0.3, rng, 0.9), 0.03) * 0.15), 0.8, 0.25)
    if t == 'DoorLocked':
        return room(mix(modal('metal', 1100, 0.2, rng, 1.0) * 0.6, at(modal('metal', 1180, 0.2, rng, 1.0), 0.09) * 0.5,
                        at(modal('wood', 160, 0.2, rng, 0.8), 0.04) * 0.5), 0.5, 0.15)
    if t in ('DoorOpenMetal', 'DoorCloseMetal', 'MetalMove', 'PlatformStartMetal'):
        return room(mix(grind(1.0, rng, 300, 0.3) * 0.6, modal('metal', 330, 1.0, rng, 0.6) * 0.3), 0.8, 0.22)
    if t in ('StoneMove', 'PlatformStart', 'EarthStartMove', 'ThrustSpikeRaise', 'ThrustSpikeLower'):
        return room(grind(1.0, rng, 140), 0.8, 0.2)
    if t == 'PlatformStop':
        return room(mix(thump(0.35, 80, 35, rng), modal('stone', 180, 0.2, rng, 0.8) * 0.6), 0.8, 0.22)
    if t in ('Switch1', 'Switch2', 'ValveTurn', 'SwitchOtherLevel'):
        return room(mix(modal('metal', 900, 0.2, rng, 0.9) * 0.5, at(thump(0.15, 160, 80, rng), 0.03) * 0.6,
                        at(modal('wood', 220, 0.1, rng, 0.8), 0.05) * 0.4), 0.6, 0.15)
    if t == 'PickupWeapon':
        return mix(modal('blade', 1350, 0.6, rng, 0.7) * 0.6, at(modal('wood', 260, 0.1, rng, 0.6), 0.02) * 0.5)
    if t == 'PickupKey':
        return mix(*[at(modal('metal', rng.uniform(2200, 3400), 0.25, rng, 1.0) * 0.4, k * 0.05) for k in range(4)])
    if t in ('PickupArtifact', 'UseArtifact'):     # a glass flask
        return mix(modal('glass', 1300, 0.4, rng, 0.8) * 0.6, at(bubble(rng, 500, 0.15), 0.06) * 0.4,
                   at(bubble(rng, 650, 0.12), 0.11) * 0.3)
    if t in ('PickupItem', 'PickupPiece'):         # leather and a clink
        return mix(bp(white(N(0.12), rng), 1800, 0.7) * env(N(0.12), 0.01, 0.04) * 0.6,
                   at(modal('metal', 2600, 0.2, rng, 0.9), 0.04) * 0.4)
    if t in ('WeaponBuild', 'PuzzleSuccess', 'BellRing'):
        return room(modal('metal', 523, 2.0, rng, 0.6, 0.005), 0.9, 0.25)
    if t.startswith('PuzzleFail'):
        return player(t.replace('PuzzleFail', 'Player') + 'FailedUse', rng)
    if t in ('Teleport', 'Respawn', 'SpiritActive', 'SpiritAttack', 'SpiritDie', 'BishopBlur', 'MysticIncant'):
        n = N(1.0)
        sh = mix(*[np.sin(2 * np.pi * f * t_(n)) * 0.1 for f in (330, 495, 742, 990)]) * adsr(n, 0.2, 0.4, 0.4)
        return room(mix(swish(rng, 1.0, 200, 2200, 1.5), sh), 0.9, 0.3)
    if t in ('ThunderCrash', 'Earthquake', 'TreeExplode', 'SorcererBigBallExplode'):
        return explosion(rng, 1.3)
    if 'Explode' in t or t in ('BlastRadius', 'FireDemonMissileHit', 'MaulatorMissileHit', 'SerpentFXHit'):
        if 'FireDemon' in t or 'Demon' in t or 'Flame' in t or 'Fire' in t:
            return fire(rng, 1.0)
        return explosion(rng, 0.8)
    if t in ('Fireball', 'Ignite', 'DemonMissileFire', 'WraithMissileFire', 'SerpentFXContinuous',
             'HolySymbolFire', 'SorcererBallWoosh'):
        return fire(rng, 0.7)
    if t == 'Drip':
        return room(bubble(rng, 1100, 0.1), 0.9, 0.35)
    if t in ('WaterSplash', 'WaterMove'):
        n = N(0.5)
        y = mix(bp(white(n, rng), 1200, 0.6) * env(n, 0.005, 0.08),
                *[at(bubble(rng, rng.uniform(500, 1400), 0.08) * 0.4, rng.uniform(0.02, 0.25)) for _ in range(6)])
        return room(y, 0.6, 0.15)
    if t in ('LavaSizzle', 'LavaMove'):
        return mix(crackle(0.8, rng, 300, 4000, 1.5, 0.001, 0.6), hp(white(N(0.8), rng), 2500) * adsr(N(0.8), 0.05, 0.4, 0.3) * 0.3)
    if t == 'SludgeGloop':
        return mix(*[at(bubble(rng, rng.uniform(150, 300), 0.15), k * 0.12) for k in range(3)])
    if t in ('GlassShatter', 'FreezeShatter'):
        return room(mix(*[at(modal('glass', rng.uniform(1500, 4500), 0.5, rng, 1.0) * 0.4, rng.uniform(0, 0.12))
                          for _ in range(10)], hp(white(N(0.2), rng), 2000) * env(N(0.2), 0.001, 0.04)), 0.7, 0.2)
    if t == 'PotteryExplode':
        return room(mix(*[at(modal('stone', rng.uniform(600, 1400), 0.15, rng, 1.0) * 0.5, rng.uniform(0, 0.08))
                          for _ in range(7)]), 0.6, 0.18)
    if t in ('SuitofArmorBreak',):
        return room(mix(*[at(modal('metal', rng.uniform(400, 1200), 0.5, rng, 0.9) * 0.4, rng.uniform(0, 0.3))
                          for _ in range(6)]), 0.8, 0.22)
    if t in ('TreeBreak',):
        return room(mix(creak(0.5, rng, 40, 80, (300, 700, 1200)), at(thump(0.5, 80, 30, rng), 0.45)), 0.7, 0.15)
    if t == 'FreezeDeath':
        return mix(*[at(modal('glass', rng.uniform(2000, 3500), 0.3, rng, 0.8) * 0.3, k * 0.05) for k in range(6)])
    if t in ('PlayerLand', 'PlayerFallingSplat', 'KoraxStep'):
        return room(mix(thump(0.25, 110, 45, rng, 0.8), modal('stone', 200, 0.1, rng, 0.6) * 0.3,
                        flesh(rng, 0.6) * (0.8 if 'Splat' in t else 0)), 0.6, 0.15)
    if t == 'PlayerPoisonCough':
        y = np.zeros(1)
        for k in range(3):
            y = mix(y, at(voice(0.12, 160, 120, 'uh', rng, 0.6, 1.2, a=0.003, r=0.06), k * 0.18))
        return y
    if t == 'RopePull':
        return creak(0.6, rng, 30, 50, (600, 1300, 2100))
    if t in ('MenuMove', 'Chat'):
        return modal('wood', 900, 0.06, rng, 0.9) * 0.6
    if t == 'ClockTick':
        return modal('wood', 1800, 0.04, rng, 1.0) * 0.5
    if t == 'FlyBuzz':
        n = N(0.8)
        return bp(np.sign(np.sin(2 * np.pi * 220 * t_(n) * (1 + 0.05 * np.sin(t_(n) * 20)))), 600, 1) * 0.3
    if t in ('DragonWingflap',):
        return swish(rng, 0.4, 150, 500, 1.2)
    if t == 'BatScream':
        return voice(0.3, 1800, 1400, 'i', rng, 0.2, 0.3, shift=2.0)
    if t.startswith('KoraxVoice'):
        return room(voice(1.2, 70, 60, 'o', rng, 0.5, 0.3, shift=0.75, helmet=0.4), 1.0, 0.3)
    if t == 'PuppyBeat':
        return thump(0.2, 120, 60, rng)
    if t == 'SorcererBallPop' or t == 'SorcererBallBounce' or t == 'FlechetteBounce':
        return modal('wood', 500, 0.1, rng, 0.8)
    if t == 'MageLightningReady':
        return crackle(0.3, rng, 150, 3000, 2, 0.001, 0.5)
    if t == 'Wind':
        n = N(1.5)
        return sweep_bp(pink(n, rng), 300 + 200 * np.sin(t_(n) * 2), 1.5) * adsr(n, 0.4, 0.6, 0.5)
    return None


def pick(tag, rng):
    for f in (lambda: player(tag, rng) if tag.startswith('Player') else None,
              lambda: weapon(tag, rng), lambda: world(tag, rng), lambda: monster(tag, rng)):
        y = f()
        if y is not None:
            return y
    return room(thump(0.2, 150 * _p(tag), 70, rng), 0.5, 0.1)


def build(tags):
    """returns (sndinfo text, [(lump, data)])"""
    lines, lumps = ['; Lytelfort sound definitions (generated by lib/sfx.py)', '$ARCHIVEPATH c:\\lytel', ''], []
    seen = {}
    for i, tag in enumerate(tags):
        name = 'HS%03d' % i
        if tag in seen:                          # the same tag twice: one sound
            lines.append('%-32s %s' % (tag, seen[tag]))
            continue
        rng = np.random.default_rng(int(hashlib.md5(tag.encode()).hexdigest()[:8], 16))
        lumps.append((name, dmx(pick(tag, rng))))
        lines.append('%-32s %s' % (tag, name))
        seen[tag] = name
    rng = np.random.default_rng(1)
    lumps.append(('DEFAULT', dmx(thump(0.1, 200, 100, rng))))
    return '\n'.join(lines) + '\n', lumps
