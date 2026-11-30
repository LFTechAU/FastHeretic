"""Hero portraits from pictures: if hollow/wad/heroes/ holds a picture of a
hero, it replaces the rendered portrait (lib/portraits.py) for that hero.

  heroes/W0.png .. heroes/E1.png   one picture per hero (any size; jpg too)
  heroes/grid.png                  or one picture with all six in a 3x2 grid,
                                   numbered 01-06 left to right, top to bottom:
                                   01 W1 Elswyth   02 H1 Wren    03 E0 Morwen
                                   04 W0 Garrow    05 E1 Ysolde  06 H0 Rook

The big hero-screen picture is the head and shoulders scaled into 96x116; the
status-bar face is cropped tighter round the face. Picture faces can't
glance about or grin, so the bar shows the same face with the life stages
(blood, pallor), a red flash for pain, a grey death mask and a gold glow in
god mode."""
import glob
import os
import numpy as np
from PIL import Image, ImageFilter

DIR = os.path.join(os.path.dirname(__file__), '..', 'heroes')
GRID = {1: 'W1', 2: 'H1', 3: 'E0', 4: 'W0', 5: 'E1', 6: 'H0'}
# where the face sits in each picture, as fractions (left, top, width) of the
# picture; the status bar crop is a square-ish box round it. Tune per hero.
FACEBOX = {h: (0.22, 0.10, 0.56) for h in GRID.values()}


def _find(hero):
    for ext in ('png', 'jpg', 'jpeg', 'bmp', 'webp'):
        f = os.path.join(DIR, '%s.%s' % (hero, ext))
        if os.path.exists(f):
            return Image.open(f).convert('RGB')
    g = [f for f in glob.glob(os.path.join(DIR, 'grid.*'))]
    if g:
        im = Image.open(g[0]).convert('RGB')
        n = {v: k for k, v in GRID.items()}[hero] - 1
        W, H = im.size
        cw, ch = W / 3, H / 2
        x0, y0 = (n % 3) * cw, (n // 3) * ch
        m = 0.035          # inside the border and any number label
        return im.crop((int(x0 + cw * m), int(y0 + ch * m), int(x0 + cw * (1 - m)), int(y0 + ch * (1 - m))))
    return None


def have(hero):
    return _find(hero) is not None


def _fit(im, w, h):
    """crop to the w:h shape (keeping the top, where the head is) and scale"""
    W, H = im.size
    if W / H > w / h:
        nw = H * w / h
        im = im.crop((int((W - nw) / 2), 0, int((W + nw) / 2), H))
    else:
        nh = W * h / w
        im = im.crop((0, 0, W, int(nh)))
    im = im.resize((w * 4, h * 4), Image.LANCZOS).filter(ImageFilter.UnsharpMask(3, 60, 2))
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float64)


def big(hero, w, h):
    from .portraits import diffuse
    return diffuse(_fit(_find(hero), w, h))


def _blood(img, n, seed):
    h, w = img.shape[:2]
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    for i in range(n):
        cx, cy = rng.uniform(0.25, 0.75) * w, rng.uniform(0.25, 0.8) * h
        rx, ry = rng.uniform(0.6, 1.6), rng.uniform(1.0, 2.6 if i >= 4 else 1.6)
        m = np.clip(1.2 - np.hypot((xx - cx) / rx, (yy - cy) / ry), 0, 1)
        img = img * (1 - m[..., None] * 0.85) + np.array([110.0, 8, 6]) * m[..., None] * 0.85
    return img


def small(hero, w, h, stage=0, expr=0, dead=False, god=False):
    from .portraits import diffuse
    im = _find(hero)
    W, H = im.size
    l, t, fw = FACEBOX.get(hero, (0.22, 0.10, 0.56))
    fh = fw * W * h / w / H
    im = im.crop((int(l * W), int(t * H), int((l + fw) * W), int((t + fh) * H)))
    img = _fit(im, w, h)
    if dead:
        g = img.mean(-1, keepdims=True)
        img = g * np.array([0.7, 0.62, 0.6]) * 0.75
        img = _blood(img, 10, 99)
    elif god:
        img = img * 0.8 + np.array([90.0, 70, 20]) * (img.mean(-1, keepdims=True) / 255) * 1.2
    else:
        if stage >= 3:              # pale
            g = img.mean(-1, keepdims=True)
            img = img * 0.55 + g * 0.45 * np.array([1.0, 0.97, 0.97])
        img = _blood(img, stage * 2 + (stage == 4) * 2, 7 + stage)
        if expr == 3:               # pain: a red flash
            img = img * np.array([1.0, 0.7, 0.66]) + np.array([30.0, 0, 0])
        elif expr == 4:             # a moment of triumph: warmer, brighter
            img = img * np.array([1.08, 1.04, 0.96])
    return diffuse(np.clip(img, 0, 255))
