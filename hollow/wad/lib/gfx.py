"""Fonts, status bar, menu and full-screen pictures (all original, drawn here)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from . import pal, tex
from .wad import patch, raw

FONT_DIR = '/usr/share/fonts/truetype/dejavu/'


def _glyph(ch, size, fontfile, bold_px=0):
    f = ImageFont.truetype(FONT_DIR + fontfile, size)
    box = f.getbbox(ch)
    w = max(1, box[2] - min(0, box[0]) + 2 + bold_px)
    asc, desc = f.getmetrics()
    h = asc + desc
    im = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = '1'
    d.text((1 - min(0, box[0]), 0), ch, font=f, fill=255)
    if bold_px:
        d.text((2 - min(0, box[0]), 0), ch, font=f, fill=255)
    a = np.array(im) > 127
    return a


def _colour_glyph(a, ramp, lo=0.35, hi=0.95, shadow=True, top_crop=0):
    h, w = a.shape
    yy = np.mgrid[0:h, 0:w][0]
    rows = np.where(a.any(1))[0]
    y0, y1 = (rows[0], rows[-1]) if len(rows) else (0, h - 1)
    t = hi - (yy - y0) / max(1, y1 - y0) * (hi - lo)
    img = np.where(a, pal.quantize(tex.ramp_rgb(ramp, t), 0).astype(np.int32), -1)
    if shadow:
        out = np.full((h + 1, w + 1), -1, np.int32)
        sh = np.zeros((h + 1, w + 1), bool)
        sh[1:, 1:] = a
        out[sh] = pal.RAMP['gray'] + 1
        out[:h, :w][a] = img[a]
        img = out
    return img


def font(prefix_start, chars, size, fontfile, ramp, cap_h, lo=0.35, hi=0.95, bold=0):
    """returns [(name, data)] with a start marker, one lump per character
    33..126 and an end marker. Glyphs are cropped to a common baseline."""
    out = [(prefix_start, b'')]
    glyphs = {}
    for c in range(33, 127):
        glyphs[c] = _glyph(chr(c), size, fontfile, bold)
    # common vertical crop: from the top of 'A' to the baseline + descender
    hA = glyphs[ord('A')]
    rows = np.where(hA.any(1))[0]
    top = rows[0]
    for c in range(33, 127):
        a = glyphs[c][top:top + cap_h + 2]
        cols = np.where(a.any(0))[0]
        if len(cols):
            a = a[:, max(0, cols[0]):cols[-1] + 1]
        img = _colour_glyph(a, ramp, lo, hi)
        out.append((chars(c), patch(img, left=0, top=0)))
    return out


def digits(names, size, fontfile, ramp, cap_h, bold=0):
    out = []
    for i, n in enumerate(names):
        a = _glyph(str(i), size, fontfile, bold)
        rows = np.where(a.any(1))[0]
        cols = np.where(a.any(0))[0]
        a = a[rows[0]:rows[0] + cap_h + 1, cols[0]:cols[-1] + 1]
        out.append((n, patch(_colour_glyph(a, ramp), left=0, top=0)))
    return out


def panel(h, w, seed=0, ramp='cstone', trim='gold', light=0.32):
    """carved stone panel with a gold trim line"""
    img = tex.blocks(h, w, max(1, h // 16), max(1, w // 32), ramp, seed=seed, jitter=0.08)
    img = img * (light / 0.42)
    if trim:
        tr = tex.ramp_rgb(trim, 0.6)
        img[0, :] = tex.ramp_rgb(trim, 0.85)
        img[1, :] = tr
        img[-1, :] = tex.ramp_rgb(trim, 0.2)
    return img


def q(img, d=4):
    return pal.quantize(img, d).astype(np.int32)


def box(h, w, ramp='cstone', depth=0.12):
    """recessed slot"""
    n = tex.noise(h, w, (max(1, h / 8), max(1, w / 8)), seed=h * 7 + w)
    img = tex.ramp_rgb(ramp, depth + n * 0.06)
    img[0, :] = tex.ramp_rgb(ramp, 0.02)
    img[:, 0] = tex.ramp_rgb(ramp, 0.02)
    img[-1, :] = tex.ramp_rgb(ramp, 0.4)
    img[:, -1] = tex.ramp_rgb(ramp, 0.4)
    return img


def orb(r, ramp, fill=1.0):
    """a glass orb, D2-style (fill 0..1 from the bottom)"""
    s = r * 2 + 1
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float64)
    d = np.hypot(yy - r, xx - r) / r
    liquid = (d < 1) & (yy >= s * (1 - fill))
    glass = tex.ramp_rgb('gray', 0.05 + (1 - d) * 0.1)
    liq = tex.ramp_rgb(ramp, 0.25 + (1 - d) * 0.5 - (yy / s) * 0.15)
    img = np.where(liquid[..., None], liq, glass)
    hl = np.hypot(yy - r * 0.55, xx - r * 0.6) < r * 0.22
    img = np.where(hl[..., None], img * 0.4 + 255 * 0.6, img)
    rim = (d >= 0.9) & (d < 1.0)
    img = np.where(rim[..., None], tex.ramp_rgb('gold', 0.45 + (r - yy) / s * 0.4), img)
    a = q(img, 0)
    a[d >= 1.0] = -1
    return a


def fullscreen(kind, seed=0):
    """320x200 raw pictures: title, interpic, credit..."""
    h, w = 200, 320
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    if kind == 'title':
        img = tex.sky(h, w, seed=seed + 40, moon=(78, 262))
        # abbey silhouette
        sil = np.zeros((h, w), bool)
        base = 150
        sil |= (yy > base) & (np.abs(xx - 160) < 80)
        sil |= (yy > 95) & (np.abs(xx - 160) < 16)          # tower
        sil |= (yy > 70 + np.abs(xx - 160) * 1.6) & (np.abs(xx - 160) < 16)  # spire
        sil |= (yy > 120) & (np.abs(xx - 112) < 10)
        sil |= (yy > 120) & (np.abs(xx - 208) < 10)
        sil |= (yy > 108 + np.abs(xx - 112) * 1.4) & (np.abs(xx - 112) < 10)
        sil |= (yy > 108 + np.abs(xx - 208) * 1.4) & (np.abs(xx - 208) < 10)
        img = np.where(sil[..., None], tex.ramp_rgb('cstone', 0.03), img)
        # lit windows
        for wx, wy in ((160, 110), (160, 126), (112, 135), (208, 135), (140, 160), (180, 160)):
            win = (np.abs(xx - wx) < 2) & (np.abs(yy - wy) < 4)
            img = np.where(win[..., None], tex.ramp_rgb('fire', 0.75), img)
        # moor ground fog
        fog = tex.noise(h, w, (3, 8), seed=seed + 9) * np.clip((yy - 160) / 40, 0, 1)
        img = tex.mix(img, tex.ramp_rgb('cstone', 0.3), fog * 0.8)
        img[180:] = tex.mix(img[180:], tex.ramp_rgb('swamp', 0.08), 0.6)
        return q(img, 6)
    if kind in ('interpic', 'credit', 'finale'):
        img = tex.blocks(h, w, 12, 10, 'cstone', seed=seed + 50) * 0.55
        v = np.clip(1 - np.hypot((xx - 160) / 200, (yy - 100) / 140), 0, 1)
        img = img * (0.3 + 0.7 * v[..., None])
        return q(img, 6)
    if kind == 'autopage':
        img = tex.ramp_rgb('earth', 0.55 + tex.noise(h, w, (6, 10), seed=seed) * 0.2)
        return q(img, 6)
    raise ValueError(kind)


def text_on(img, text, x, y, size=18, ramp='gold', fontfile='DejaVuSerif-Bold.ttf', center=True, right=False):
    """draw a big heading straight into a palette image"""
    f = ImageFont.truetype(FONT_DIR + fontfile, size)
    box = f.getbbox(text)
    tw, th = box[2] - box[0], box[3] - box[1]
    W, H = tw + 4, th + 6
    im = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(im)
    d.text((2 - box[0], 2 - box[1]), text, font=f, fill=255)
    a = np.array(im) > 110
    g = _colour_glyph(a, ramp, 0.3, 0.98)
    if center:
        x -= g.shape[1] // 2
    elif right:
        x -= g.shape[1]
    hh, ww = g.shape
    sub = img[y:y + hh, x:x + ww]
    m = g[:sub.shape[0], :sub.shape[1]] >= 0
    sub[m] = g[:sub.shape[0], :sub.shape[1]][m]
    return img


def hud_orb(level, ramp, levels=24, W=48, H=51):
    """D2-style glass orb in a carved stone cradle; level 0..levels filled"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    cx, cy, R = W / 2 - 0.5, 26.0, 21.5
    d = np.hypot(xx - cx, yy - cy) / R
    top = cy + R - (level / levels) * 2 * R          # liquid surface row
    wave = np.sin(xx / 3.0) * 0.6
    liquid = (d < 1) & (yy >= top + wave)
    # glass: dark, slightly tinted
    glass = tex.ramp_rgb('cstone', 0.04 + (1 - d) * 0.06)
    shade = 0.28 + (1 - d) * 0.45 - (yy - cy) / R * 0.12 + (cx - xx) / R * 0.08
    liq = tex.ramp_rgb(ramp, shade)
    # swirl texture in the liquid
    sw = tex.noise(H, W, (4, 4), seed=7 if ramp == 'blood' else 8, octaves=3)
    liq = liq * (0.85 + sw[..., None] * 0.3)
    img = np.where(liquid[..., None], liq, glass)
    # surface highlight line
    surf = (np.abs(yy - (top + wave)) < 0.8) & (d < 0.97) & (level > 0) & (level < levels)
    img = np.where(surf[..., None], tex.ramp_rgb(ramp, 0.85), img)
    # glass shine
    hl = np.hypot((xx - cx + 8) / 6, (yy - cy + 10) / 4) < 1
    img = np.where(hl[..., None], img * 0.45 + 255 * 0.55, img)
    # gold rim and stone cradle
    rim = (d >= 0.95) & (d < 1.08)
    img = np.where(rim[..., None], tex.ramp_rgb('gold', 0.35 + (cy - yy) / R * 0.25), img)
    outer = d >= 1.08
    cradle = outer & (yy > cy - 4)
    stone = tex.ramp_rgb('cstone', 0.18 + tex.noise(H, W, (6, 6), seed=31) * 0.1 - (yy - cy) / R * 0.05)
    img = np.where(cradle[..., None], stone, img)
    a = pal.quantize(img, 3).astype(np.int32)
    a[outer & ~cradle] = -1
    return a


def hud_bar(W=320, H=39):
    """the bar the orbs sit in: dark carved stone, gold trim, recesses"""
    img = tex.blocks(H, W, 2, 10, 'cstone', seed=40, jitter=0.06) * 0.55
    img[0, :] = tex.ramp_rgb('gold', 0.8)
    img[1, :] = tex.ramp_rgb('gold', 0.45)
    # experience groove
    img[2:6, 54:266] = tex.ramp_rgb('cstone', 0.03)
    img[6, 54:266] = tex.ramp_rgb('gold', 0.3)
    # portrait recess in the middle with a gold frame, artifact recess beside it
    img[7:38, 143:177] = tex.ramp_rgb('gold', 0.5)
    img[8:37, 144:176] = tex.ramp_rgb('cstone', 0.03)
    img[8:36, 112:140] = box(28, 28, 'cstone', 0.06)
    # rails beside the orbs
    for x in (52, 267):
        img[2:, x:x + 2] = tex.ramp_rgb('gold', 0.35)
    return q(img, 3)
