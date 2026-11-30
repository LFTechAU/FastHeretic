"""Hand-coded sprites for Hollow's own items: gold piles and relics."""
import numpy as np
from . import pal, tex
from .wad import patch
from .spr import _outline


def gold(size):
    """a pile of coins: size 0 small, 1 medium, 2 large"""
    W, H = ((10, 6), (16, 9), (24, 13))[size]
    rng = np.random.default_rng(100 + size)
    img = np.full((H, W), -1, np.int32)
    n = (4, 10, 22)[size]
    for k in range(n):
        # coins stack towards the middle
        cx = W / 2 + (rng.random() - 0.5) * W * 0.8
        cy = H - 2 - rng.random() * (H - 3) * (1 - abs(cx - W / 2) / (W / 2)) * 0.9
        for dy in (-1, 0, 1):
            for dx in (-2, -1, 0, 1, 2):
                if abs(dx) == 2 and dy != 0:
                    continue
                y, x = int(cy + dy), int(cx + dx)
                if 0 <= y < H and 0 <= x < W:
                    t = 0.55 + (-dy) * 0.15 + (-dx) * 0.05 + rng.random() * 0.1
                    img[y, x] = pal.quantize(tex.ramp_rgb('gold', np.array([[t]])), 0)[0, 0]
    img = _outline(img)
    return patch(img, left=W // 2, top=H)


def relic(quality):
    """a carved amulet stone in a gold setting; glow colour by quality"""
    ramp = ('blue', 'gold', 'fire')[quality]
    W, H = 13, 17
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    cx, cy = W / 2 - 0.5, H / 2 + 1
    d = np.hypot((xx - cx) / 5.5, (yy - cy) / 6.5)
    img = np.full((H, W), -1, np.int32)
    setting = (d < 1.0) & (d >= 0.72)
    stone = d < 0.72
    img[setting] = pal.quantize(tex.ramp_rgb('gold', 0.45 + (cy - yy[setting]) / H * 0.6 - (xx[setting] - cx) / W * 0.3)[None], 0)[0]
    t = 0.35 + (1 - d[stone]) * 0.6 - (yy[stone] - cy) / H * 0.3
    img[stone] = pal.quantize(tex.ramp_rgb(ramp, t)[None], 0)[0]
    # loop on top
    loop = (np.abs(np.hypot(xx - cx, yy - 2.5) - 2) < 0.8) & (yy < 4)
    img[loop] = pal.RAMP['gold'] + 9
    hl = (np.abs(xx - cx + 1.5) < 1) & (np.abs(yy - cy + 2) < 1)
    img[hl & stone] = pal.RAMP['bone'] + 15
    return patch(_outline(img), left=W // 2, top=H)


def build():
    out = [('HGLDA0', gold(0)), ('HGLDB0', gold(1)), ('HGLDC0', gold(2))]
    for q in range(3):
        out.append(('HCHM%s0' % 'ABC'[q], relic(q)))
    return out
