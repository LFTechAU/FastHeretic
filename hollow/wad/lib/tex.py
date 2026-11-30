"""Procedural (original) wall textures and flats, drawn in RGB then
quantised to the game palette. Everything tiles."""
import numpy as np
from . import pal

RNG = np.random.default_rng(1997)


def noise(h, w, cells, seed=None, octaves=4, persist=0.5):
    """tileable fractal value noise in 0..1"""
    rng = np.random.default_rng(seed) if seed is not None else RNG
    out = np.zeros((h, w))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cy, cx = max(1, int(cells[0] * 2 ** o)), max(1, int(cells[1] * 2 ** o))
        g = rng.random((cy, cx))
        y = np.arange(h) * cy / h
        x = np.arange(w) * cx / w
        y0 = np.floor(y).astype(int); x0 = np.floor(x).astype(int)
        fy = y - y0; fx = x - x0
        fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
        y1 = (y0 + 1) % cy; x1 = (x0 + 1) % cx; y0 %= cy; x0 %= cx
        a = g[y0][:, x0]; b = g[y0][:, x1]; c = g[y1][:, x0]; d = g[y1][:, x1]
        fx_ = fx[None, :]; fy_ = fy[:, None]
        v = (a * (1 - fx_) + b * fx_) * (1 - fy_) + (c * (1 - fx_) + d * fx_) * fy_
        out += v * amp
        tot += amp
        amp *= persist
    return out / tot


def ramp_rgb(name, t):
    """t 0..1 -> rgb along a palette ramp (smooth, before quantising)"""
    r = pal.PAL[pal.RAMP[name]:pal.RAMP[name] + 16].astype(np.float64)
    t = np.clip(t, 0, 1) * 15
    i = np.floor(t).astype(int).clip(0, 14)
    f = (t - i)[..., None]
    return r[i] * (1 - f) + r[i + 1] * f


def mix(a, b, m):
    m = np.asarray(m)[..., None]
    return a * (1 - m) + b * m


def q(rgb, dither=6):
    return pal.quantize(rgb, dither)


# ---------------------------------------------------------------- walls
def blocks(h, w, rows, cols, ramp, mortar='gray', seed=0, jitter=0.18,
           bevel=2, stagger=True, rough=1.0):
    """stone or brick blocks"""
    rng = np.random.default_rng(seed)
    n = noise(h, w, (h / 16, w / 16), seed=seed, octaves=5)
    fine = noise(h, w, (h / 4, w / 4), seed=seed + 1, octaves=2)
    bh = h / rows
    img = np.zeros((h, w, 3))
    yy, xx = np.mgrid[0:h, 0:w]
    row = (yy // bh).astype(int)
    off = np.where((row % 2 == 1) & stagger, w / cols / 2, 0)
    bw = w / cols
    col = (((xx + off) % w) // bw).astype(int)
    bid = row * 97 + col
    shade = rng.random(rows * 97 + cols + 2)[bid] * jitter
    lx = ((xx + off) % w) % bw
    ly = yy % bh
    edge = np.minimum.reduce([lx, ly, bw - 1 - lx, bh - 1 - ly])
    t = 0.42 + shade + (n - 0.5) * 0.35 * rough + (fine - 0.5) * 0.15 * rough
    # bevel: lit top/left, dark bottom/right
    t = t + np.where(ly < bevel, 0.12, 0) + np.where(lx < bevel, 0.06, 0)
    t = t - np.where(bh - 1 - ly < bevel, 0.16, 0) - np.where(bw - 1 - lx < bevel, 0.1, 0)
    img = ramp_rgb(ramp, t)
    mort = ramp_rgb(mortar, 0.18 + n * 0.12)
    img = np.where((edge < 1)[..., None], mort, img)
    return img


def planks(h, w, n_planks, ramp='wood', seed=0, vertical=True):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    a, b = (xx, yy) if vertical else (yy, xx)
    size = (w if vertical else h) / n_planks
    pid = (a // size).astype(int)
    la = a % size
    grain = noise(h, w, (h / 32, w / 4) if vertical else (h / 4, w / 32), seed=seed, octaves=4)
    streak = np.sin((b / (h if vertical else w)) * np.pi * 2 * 3 + grain * 9 + pid * 1.7) * 0.5 + 0.5
    t = 0.35 + rng.random(n_planks + 1)[pid] * 0.15 + streak * 0.12 + (grain - 0.5) * 0.3
    t = t - np.where(la < 1, 0.25, 0) + np.where(la == 1, 0.08, 0)
    img = ramp_rgb(ramp, t)
    # nails
    for p in range(n_planks):
        for ny in (6, (h if vertical else w) - 8):
            cx = int(p * size + size / 2)
            y, x = (ny, cx) if vertical else (cx, ny)
            img[max(0, y - 1):y + 1, max(0, x - 1):x + 1] = ramp_rgb('gray', 0.55)
    return img


def door(h=128, w=64, seed=4):
    img = planks(h, w, 4, 'wood', seed=seed)
    # iron bands
    for by in (16, h // 2 - 4, h - 24):
        band = ramp_rgb('cstone', 0.3 + noise(8, w, (2, 8), seed=by) * 0.2)
        band[0] += 30
        band[-1] -= 30
        img[by:by + 8] = band
        for rx in range(4, w, 12):
            img[by + 3:by + 5, rx:rx + 2] = ramp_rgb('gray', 0.75)
    # ring handle
    cy, cx = h // 2 + 14, w - 14
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot(yy - cy, xx - cx)
    img[(r > 3) & (r < 5.5)] = ramp_rgb('gold', 0.5)
    # frame
    img[:, :2] = ramp_rgb('cstone', 0.25)
    img[:, -2:] = ramp_rgb('cstone', 0.15)
    return img


def metal(h, w, ramp='cstone', seed=5, rivets=16):
    n = noise(h, w, (h / 32, w / 32), seed=seed, octaves=5)
    t = 0.35 + (n - 0.5) * 0.4
    img = ramp_rgb(ramp, t)
    if rivets:
        for y in range(rivets // 2, h, rivets):
            for x in range(rivets // 2, w, rivets):
                img[y - 1:y + 1, x - 1:x + 1] = ramp_rgb(ramp, 0.85)
                img[y + 1, x - 1:x + 2] = ramp_rgb(ramp, 0.1)
    return img


def crypt(h=128, w=64, seed=7):
    """dark carved stone with a pointed-arch niche"""
    img = blocks(h, w, 8, 2, 'cstone', seed=seed, jitter=0.1)
    img *= 0.8
    yy, xx = np.mgrid[0:h, 0:w]
    cx = w / 2
    inside = (np.abs(xx - cx) < 14) & (yy > 30) & (yy < 104)
    arch = (yy < 48) & (np.hypot(xx - (cx - 14 + 28 * (xx > cx)), yy - 48) > 28)
    niche = inside & ~(arch & (yy < 48))
    img = np.where(niche[..., None], ramp_rgb('cstone', 0.08 + noise(h, w, (8, 4), seed=3) * 0.08), img)
    # skull in niche
    sk = np.hypot((xx - cx) / 6.0, (yy - 88) / 5.0) < 1
    img = np.where(sk[..., None], ramp_rgb('bone', 0.55 + noise(h, w, (16, 8), seed=2) * 0.2), img)
    for ex in (-2.5, 2.5):
        e = np.hypot(xx - cx - ex, yy - 87) < 1.5
        img = np.where(e[..., None], ramp_rgb('gray', 0.05), img)
    return img


def sky(h=128, w=256, seed=11, moon=(30, 190)):
    """night sky over a moor: gradient, clouds, distant hills"""
    yy, xx = np.mgrid[0:h, 0:w]
    t = yy / h
    img = mix(ramp_rgb('blue', 0.08), ramp_rgb('arcane', 0.22), t ** 1.6)
    cl = noise(h, w, (3, 6), seed=seed, octaves=5)
    cl = np.clip((cl - 0.45) * 2.5, 0, 1) * (0.4 + 0.6 * t)
    img = mix(img, ramp_rgb('cstone', 0.35), cl * 0.7)
    rng = np.random.default_rng(seed)
    for _ in range(90):
        y, x = rng.integers(0, h * 2 // 3), rng.integers(0, w)
        if cl[y, x] < 0.2:
            img[y, x] = ramp_rgb('bone', 0.7 + rng.random() * 0.3)
    # moon
    my, mx = moon
    r = np.hypot(yy - my, xx - mx)
    img = mix(img, ramp_rgb('bone', 0.9), np.clip(9 - r, 0, 1))
    img = mix(img, ramp_rgb('bone', 0.35), np.clip(1 - np.abs(r - 13) / 6, 0, 1) * 0.25)
    # hills
    hill = h - 18 - (noise(1, w, (1, 5), seed=seed + 3, octaves=3)[0] * 26)
    img = np.where((yy > hill[None, :])[..., None], ramp_rgb('cstone', 0.04), img)
    return img


# ---------------------------------------------------------------- flats
def cobble(seed=21, ramp='wstone'):
    h = w = 64
    rng = np.random.default_rng(seed)
    pts = rng.random((22, 2)) * 64
    yy, xx = np.mgrid[0:h, 0:w]
    d1 = np.full((h, w), 1e9); d2 = np.full((h, w), 1e9); idx = np.zeros((h, w), int)
    for i, (py, px) in enumerate(pts):
        dy = np.minimum(np.abs(yy - py), 64 - np.abs(yy - py))
        dx = np.minimum(np.abs(xx - px), 64 - np.abs(xx - px))
        d = np.hypot(dy, dx)
        m = d < d1
        d2 = np.where(m, d1, np.minimum(d2, d))
        idx = np.where(m, i, idx)
        d1 = np.where(m, d, d1)
    edge = d2 - d1
    n = noise(h, w, (8, 8), seed=seed, octaves=3)
    t = 0.35 + rng.random(len(pts))[idx] * 0.2 + (n - 0.5) * 0.25 - np.clip(1.5 - edge, 0, 1.5) * 0.25
    return ramp_rgb(ramp, t)


def dirt(seed=22, ramp='earth', base=0.3):
    n = noise(64, 64, (4, 4), seed=seed, octaves=6, persist=0.6)
    return ramp_rgb(ramp, base + (n - 0.5) * 0.4)


def grass(seed=23):
    n = noise(64, 64, (4, 4), seed=seed, octaves=6, persist=0.6)
    m = noise(64, 64, (2, 2), seed=seed + 5, octaves=3)
    g = ramp_rgb('moss', 0.25 + (n - 0.5) * 0.45)
    d = ramp_rgb('swamp', 0.25 + (n - 0.5) * 0.3)
    return mix(g, d, np.clip((m - 0.5) * 3 + 0.5, 0, 1))


def liquid(frame, frames=4, ramp='blue', seed=24, base=0.25, span=0.35):
    yy, xx = np.mgrid[0:64, 0:64]
    ph = frame / frames * 2 * np.pi
    n = noise(64, 64, (4, 4), seed=seed, octaves=3)
    v = (np.sin(xx / 64 * 2 * np.pi * 2 + n * 6 + ph) + np.sin(yy / 64 * 2 * np.pi * 3 - n * 5 + ph)) * 0.25 + 0.5
    return ramp_rgb(ramp, base + v * span)


def woodfloor(seed=25):
    return planks(64, 64, 4, 'wood', seed=seed, vertical=False)


def switch(kind, on, h=128, w=64, seed=9):
    """wall switches on dark stone: 1 rune plate, 2 iron lever, 3 chain pull"""
    img = blocks(h, w, 8, 2, 'cstone', seed=seed, jitter=0.1)
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w // 2, 72
    plate = (np.abs(xx - cx) < 14) & (np.abs(yy - cy) < 18)
    img = np.where(plate[..., None], ramp_rgb('cstone', 0.22 + noise(h, w, (8, 4), seed=4) * 0.1), img)
    img[cy - 18, cx - 14:cx + 14] = ramp_rgb('cstone', 0.6)
    img[cy + 17, cx - 14:cx + 14] = ramp_rgb('cstone', 0.05)
    if kind == 1:
        glow = 'fire' if on else 'arcane'
        r = np.hypot(xx - cx, yy - cy)
        rune = ((np.abs(r - 9) < 1.2) | ((np.abs(xx - cx) < 1.2) & (r < 9)) |
                ((np.abs(yy - cy - (xx - cx) * 0.6) < 1.2) & (r < 9))) & plate
        img = np.where(rune[..., None], ramp_rgb(glow, 0.85 if on else 0.45), img)
    elif kind == 2:
        ang = -0.6 if on else 0.6
        t = np.clip((yy - cy) * np.cos(ang) + (xx - cx) * np.sin(ang), -14, 0)
        lever = (np.abs((xx - cx) * np.cos(ang) - (yy - cy) * np.sin(ang)) < 2) & (np.abs(t) < 14) & \
                (((yy - cy) * np.cos(ang) + (xx - cx) * np.sin(ang)) < 1) & (((yy - cy) * np.cos(ang) + (xx - cx) * np.sin(ang)) > -15)
        img = np.where(lever[..., None], ramp_rgb('gray', 0.5), img)
        knob = np.hypot(xx - cx + np.sin(ang) * 14, yy - cy + np.cos(ang) * 14) < 3.5
        img = np.where(knob[..., None], ramp_rgb('blood', 0.5), img)
        hub = np.hypot(xx - cx, yy - cy) < 3
        img = np.where(hub[..., None], ramp_rgb('gold', 0.5), img)
    else:
        top = cy - 18
        length = 30 if on else 22
        for k in range(0, length, 4):
            link = (np.abs(xx - cx) < (2 if (k // 4) % 2 else 1)) & (yy >= top + k) & (yy < top + k + 4)
            img = np.where(link[..., None], ramp_rgb('gray', 0.55), img)
        ring = (np.abs(np.hypot(xx - cx, yy - (top + length + 4)) - 3.5) < 1.1)
        img = np.where(ring[..., None], ramp_rgb('gold', 0.55), img)
    return img
