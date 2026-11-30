"""The game palette (original), light colormaps, tint and translation tables.

256 colours = 16 ramps of 16, each dark -> light. Ramp starts are named in
RAMP so art code can say pal.RAMP['blood'] + 10."""
import numpy as np

# name: (dark, mid, light) control colours
RAMPS = [
    ('gray',   (0, 0, 0),       (100, 100, 104), (236, 236, 240)),
    ('cstone', (8, 10, 16),     (84, 92, 108),   (188, 196, 212)),
    ('wstone', (14, 11, 8),     (110, 100, 86),  (214, 204, 184)),
    ('wood',   (12, 6, 2),      (104, 64, 34),   (206, 156, 104)),
    ('earth',  (10, 8, 4),      (112, 86, 52),   (226, 196, 140)),
    ('blood',  (16, 0, 0),      (150, 16, 12),   (252, 120, 100)),
    ('fire',   (40, 6, 0),      (228, 96, 8),    (255, 244, 150)),
    ('gold',   (24, 14, 0),     (172, 124, 24),  (255, 236, 150)),
    ('moss',   (2, 10, 2),      (56, 104, 36),   (176, 220, 120)),
    ('swamp',  (8, 10, 2),      (92, 96, 40),    (208, 210, 130)),
    ('blue',   (0, 2, 18),      (36, 60, 160),   (150, 190, 255)),
    ('ice',    (0, 12, 18),     (60, 150, 176),  (210, 250, 255)),
    ('arcane', (10, 0, 18),     (110, 40, 160),  (230, 170, 255)),
    ('flesh',  (20, 8, 6),      (164, 102, 76),  (250, 206, 176)),
    ('bone',   (18, 16, 10),    (150, 140, 110), (255, 252, 236)),
    ('poison', (0, 14, 8),      (24, 150, 90),   (180, 255, 200)),
]
RAMP = {n: i * 16 for i, (n, *_) in enumerate(RAMPS)}


def _ramp(d, m, l):
    out = []
    for i in range(16):
        t = i / 15.0
        if t < 0.55:
            u = t / 0.55
            c = [d[k] + (m[k] - d[k]) * u for k in range(3)]
        else:
            u = (t - 0.55) / 0.45
            c = [m[k] + (l[k] - m[k]) * u for k in range(3)]
        out.append([int(round(max(0, min(255, v)))) for v in c])
    return out


def palette():
    p = []
    for _, d, m, l in RAMPS:
        p += _ramp(d, m, l)
    return np.array(p, dtype=np.int32)


PAL = palette()


class Nearest:
    """fast nearest-colour lookup through a 64^3 cube"""
    def __init__(self, pal=PAL, exclude=()):
        self.pal = pal.astype(np.float64)
        g = np.arange(64) * 4 + 2
        cube = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 3)
        w = np.array([0.30, 0.59, 0.11]) * 3
        best = np.zeros(len(cube), np.int32)
        bd = np.full(len(cube), 1e18)
        for i, c in enumerate(self.pal):
            if i in exclude:
                continue
            d = (((cube - c) ** 2) * w).sum(1)
            m = d < bd
            bd[m] = d[m]
            best[m] = i
        self.lut = best.reshape(64, 64, 64)

    def __call__(self, rgb):
        a = np.clip(np.asarray(rgb), 0, 255).astype(np.int32) >> 2
        return self.lut[a[..., 0], a[..., 1], a[..., 2]]


NEAR = Nearest()


def quantize(rgb, dither=0.0):
    """rgb float image (h, w, 3) -> palette indices. dither = ordered
    dither strength in rgb units."""
    a = np.asarray(rgb, dtype=np.float64)
    if dither:
        b = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.47
        h, w = a.shape[:2]
        t = np.tile(b, (h // 4 + 1, w // 4 + 1))[:h, :w]
        a = a + t[..., None] * dither
    return NEAR(a).astype(np.uint8)


def playpal():
    """28 palettes in Hexen's layout: 0 normal, 1-8 pain, 9-12 pickup,
    13-20 poison, 21 ice, 22-24 holy, 25-27 scourge."""
    out = []

    def tint(col, f):
        return (PAL * (1 - f) + np.array(col) * f).clip(0, 255).astype(np.uint8)
    out.append(PAL.astype(np.uint8))
    for i in range(8):
        out.append(tint((255, 0, 0), (i + 1) / 9.0))
    for i in range(4):
        out.append(tint((215, 186, 69), (i + 1) * 0.125 / 1.0 * 0.8))
    for i in range(8):
        out.append(tint((44, 92, 36), (i + 1) / 10.0))
    out.append(tint((0, 0, 224), 0.5))
    for i in range(3):
        out.append(tint((130, 130, 130), 0.6 - i * 0.2))
    for i in range(3):
        out.append(tint((50, 50, 120), 0.6 - i * 0.2))
    return b''.join(p.tobytes() for p in out)


def colormap(fog=None):
    """34 light maps (0 = brightest .. 31 = black) + 2 spare rows.
    fog = rgb colour to fade towards instead of black."""
    rows = []
    target = np.array(fog if fog else (0, 0, 0), np.float64)
    for i in range(32):
        f = i / 32.0
        # a slightly non-linear falloff keeps distant walls readable
        f = f ** 0.9
        c = PAL * (1 - f) + target * f
        rows.append(NEAR(c))
    # 32: inverse/grey map (used for invulnerability style effects)
    g = (PAL @ np.array([0.30, 0.59, 0.11]))
    rows.append(NEAR(np.stack([255 - g] * 3, -1)))
    rows.append(np.zeros(256, np.int32) + NEAR(np.array([target]))[0])
    return b''.join(np.asarray(r, np.uint8).tobytes() for r in rows)


def tinttab():
    """tinttable[(fg<<8)+bg] style translucency (Heretic/Hexen): 2/3 bg"""
    fg = PAL[:, None, :].astype(np.float64)
    bg = PAL[None, :, :].astype(np.float64)
    mix = fg * 0.35 + bg * 0.65
    return NEAR(mix).astype(np.uint8).tobytes()


def translations(nclasses=3, nplayers=8):
    """3*(nplayers-1) translation tables: player n's colour ramp replaces the
    'blue' ramp (the colour all player sprites are drawn with)."""
    src = RAMP['blue']
    targets = ['blood', 'gold', 'moss', 'arcane', 'fire', 'gray', 'ice']
    out = []
    for c in range(nclasses):
        for p in range(nplayers - 1):
            t = np.arange(256, dtype=np.uint8)
            t[src:src + 16] = np.arange(16) + RAMP[targets[p % len(targets)]]
            out.append(t.tobytes())
    return out


def preview(path):
    from PIL import Image
    a = PAL.reshape(16, 16, 3).astype(np.uint8)
    Image.fromarray(a).resize((256, 256), Image.NEAREST).save(path)
