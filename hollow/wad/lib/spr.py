"""Placeholder sprites for every sprite frame the engine can show.

They are simple shaded shapes so the game is playable while real art is
drawn; a real sprite in art/sprites/ (NAMEA0.png etc.) replaces them."""
import hashlib
import numpy as np
from . import pal, tex
from .wad import patch

MF_SPECIAL = 0x1
MF_MISSILE = 0x10000
MF_COUNTKILL = 0x400000

RAMPS = ['blood', 'moss', 'arcane', 'fire', 'ice', 'gold', 'swamp', 'bone', 'flesh', 'poison']


def _flags(v):
    try:
        return int(eval(v))
    except Exception:
        return 0


def _hash(s):
    return int(hashlib.md5(s.encode()).hexdigest()[:8], 16)


def _outline(a):
    """add a dark 1px outline around opaque pixels"""
    m = a >= 0
    o = np.zeros_like(m)
    o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]
    a = a.copy()
    a[o & ~m] = pal.RAMP['gray'] + 1
    return a


def shape(kind, w, h, ramp, frame, seed):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    cx = w / 2
    m = np.zeros((h, w), bool)
    sh = np.zeros((h, w))
    if kind == 'monster':
        bob = (frame % 4) in (1, 3)
        head_r = w * 0.17
        hy = head_r + 2 + bob
        m |= np.hypot(xx - cx, yy - hy) < head_r
        body = (np.abs(xx - cx) < w * 0.28 * (1 - (yy - hy) / h * 0.3)) & (yy > hy + head_r * 0.6) & (yy < h * 0.68)
        m |= body
        lg = 1 if frame % 2 else -1
        for s in (-1, 1):
            leg = (np.abs(xx - cx - s * w * 0.13 - lg * s * 1.5) < w * 0.09) & (yy >= h * 0.6)
            arm = (np.abs(xx - cx - s * w * 0.36) < w * 0.07) & (yy > hy + head_r) & (yy < h * 0.6)
            m |= leg | arm
        sh = 0.55 - (xx - cx) / w * 0.4 - yy / h * 0.15
        a = np.where(m, 0, -1)
        rgb = tex.ramp_rgb(ramp, sh)
        img = np.where(m, pal.quantize(rgb, 0).astype(np.int32), -1)
        # eyes
        for s in (-1, 1):
            ey, ex = int(hy), int(cx + s * head_r * 0.45)
            if 0 <= ey < h and 0 <= ex < w:
                img[ey, ex] = pal.RAMP['fire'] + 15
        return _outline(img)
    if kind == 'missile':
        r = np.hypot(xx - cx, yy - h / 2)
        R = min(w, h) / 2 - 1
        m = r < R
        t = 1 - r / R * 0.8 + (frame % 2) * 0.1
        img = np.where(m, pal.quantize(tex.ramp_rgb(ramp, t), 0).astype(np.int32), -1)
        return img
    if kind == 'item':
        d = np.abs(xx - cx) / (w / 2) + np.abs(yy - h / 2) / (h / 2)
        m = d < 0.95
        t = 0.75 - d * 0.4 - (xx - cx) / w * 0.3 + 0.1 * np.sin(frame)
        img = np.where(m, pal.quantize(tex.ramp_rgb(ramp, t), 0).astype(np.int32), -1)
        return _outline(img)
    # 'deco': a pillar/stump shape
    m = (np.abs(xx - cx) < w * 0.3) | ((yy < h * 0.25) & (np.abs(xx - cx) < w * 0.45))
    t = 0.5 - (xx - cx) / w * 0.5 - yy / h * 0.2
    img = np.where(m, pal.quantize(tex.ramp_rgb(ramp, t), 0).astype(np.int32), -1)
    return _outline(img)


def weapon(name, frame, seed):
    """a hand-held weapon placeholder rising from the bottom centre"""
    w, h = 96, 72
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    ramp = RAMPS[seed % len(RAMPS)]
    swing = (frame % 4) * 6
    cx = w / 2 + swing
    blade = (np.abs(xx - cx - (h - yy) * 0.25) < 5) & (yy < h * 0.7)
    hand = np.hypot((xx - w / 2) / 18, (yy - h * 0.88) / 10) < 1
    img = np.full((h, w), -1, np.int32)
    img[blade] = pal.quantize(tex.ramp_rgb('cstone', 0.5 + (xx - cx) / 20)[blade][None], 0)[0]
    tip = blade & (yy < 10)
    img[tip] = pal.RAMP[ramp] + 12
    img[hand] = pal.quantize(tex.ramp_rgb('flesh', 0.5 - (yy - h) / h * 0.2)[hand][None], 0)[0]
    img = _outline(img)
    # psprite offsets: centred, bottom at the top of the status bar
    return patch(img, left=-(160 - w // 2), top=-(200 - 32 - h) + 32)


def build(info_mod, info, have, skip=()):
    """returns list of (lumpname, data) for sprite frames not in `have`"""
    frames = info_mod.sprite_frames(info)
    owner = info_mod.sprite_owner(info)
    psp = info_mod.psprite_sprites(info)
    dead = info_mod.death_frames(info)
    out = []
    for name in info['sprites']:
        if name in skip:
            continue
        seed = _hash(name)
        used = frames.get(name, ())
        # the engine wants every frame from A up to the last one used
        for fr in range(max(used) + 1 if used else 0):
            lump = name + chr(ord('A') + fr) + '0'
            if lump in have:
                continue
            if name in psp:
                out.append((lump, weapon(name, fr, seed)))
                continue
            r, h, fl = owner.get(name, (16 << 16, 32 << 16, '0'))
            r >>= 16; h >>= 16
            fl = _flags(fl)
            ramp = RAMPS[seed % len(RAMPS)]
            if fl & MF_MISSILE:
                kind, W, H = 'missile', max(8, min(32, r * 2)), max(8, min(32, r * 2))
            elif fl & MF_COUNTKILL or h >= 40:
                kind, W, H = 'monster', max(20, min(80, r * 2 + 8)), max(32, min(120, h + 4))
            elif fl & MF_SPECIAL:
                kind, W, H = 'item', 16, 20
            else:
                kind, W, H = 'deco', max(10, min(64, r * 2)), max(12, min(96, h or 24))
            img = shape(kind, int(W), int(H), ramp, fr, seed)
            top = H if kind != 'missile' else H // 2 + 4
            prog = dead.get((name, fr))
            if prog and kind == 'monster':
                # collapse: squash towards the floor, widen, darken
                nh = max(4, int(H * (1 - prog * 0.85)))
                rows = (np.arange(nh) * H / nh).astype(int)
                img = img[rows]
                if prog > 0.6:
                    img = np.where(img >= 0, np.minimum(img, (img // 16) * 16 + 6), img)
                    blood = np.full((3, img.shape[1]), pal.RAMP['blood'] + 4)
                    img = np.vstack([img, blood])
                top = img.shape[0]
            out.append((lump, patch(img, left=int(W) // 2, top=top)))
    return out
