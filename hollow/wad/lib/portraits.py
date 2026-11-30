"""Status-bar portraits: the player's own face in the middle of the bar.

A dedicated portrait head (1 model unit = 1 pixel, so eyes, brows, nose and
mouth are big enough to read in a 30x29 picture), dressed per class:
  W Warden       iron helm with a nasal, mail coif, brown beard
  H Hexblade     dark hood, a scarf over the mouth, sharp eyes
  E Emberwright  old, bald crown, long grey hair and beard, red collar

Lumps HF<c><s><e>: c = W/H/E, s = life stage 0 (healthy) .. 4 (near death),
e = expression 0 ahead, 1 glance left, 2 glance right, 3 pain, 4 grin;
plus HF<c>D (dead) and HF<c>G (god mode, glowing eyes).
sb_bar.c (HM_DrawFace) picks the frame."""
import os
import numpy as np
from .render3d import render, transform, rot_x, rot_z, sphere, ell, cap, box, cone
from .wad import patch

W, H = 30, 29
TILT = 10                 # tip the face up a little toward the camera
V = lambda *a: np.array(a, np.float64)


def head(cls, look=0, yaw=0, eyes='open', mouth='rest', blood=0, pale=False):
    skin = 'paleflesh' if pale else 'skin'
    P = []
    P.append(ell(V(0, -1, 2), (8.6, 9.5, 10.5), skin, 0.5))                 # cranium
    P.append(ell(V(0, 2.5, -3.5), (7.2, 6.8, 7.0), skin, 0.5))             # face and jaw
    P.append(ell(V(0, 3.6, -8.6), (4.4, 4.2, 2.8), skin, 0.5))             # chin
    for s in (-1, 1):
        P.append(ell(V(s * 4.6, 5.6, -1.5), (2.3, 2.2, 1.8), skin, 0.5))  # cheekbones
        P.append(ell(V(s * 8.4, 0.0, -0.5), (1.3, 2.2, 3.2), skin, 0.5))  # ears
    # brows: knit and lowered in pain
    bz, bt = (2.4, 0.9) if eyes == 'shut' else (3.2, 0.0)
    for s in (-1, 1):
        P.append(cap(V(s * 1.2, 7.6, bz - bt), V(s * 5.8, 6.8, bz + bt * 0.5), 1.25,
                     'greyhair' if cls == 'E' else skin, 0.45))
    # eyes
    for s in (-1, 1):
        ex = s * 3.2
        P.append(sphere(V(ex, 6.4, 0.6), 2.1, 'shadow', 0.4, smooth=0.2))      # socket
        if eyes == 'shut':
            P.append(ell(V(ex, 7.0, 0.5), (2.0, 1.2, 1.0), skin, 0.45, smooth=0.2))
            P.append(cap(V(ex - 1.8, 8.0, 0.7), V(ex + 1.8, 8.0, 0.3), 0.35, 'shadow', 0.4))
        else:
            P.append(ell(V(ex, 7.1, 0.5), (1.7, 1.2, 1.1), 'bone', 0.75, smooth=0))       # white
            iris = 'eyeglow' if eyes == 'glow' else ('eyeblue' if cls == 'H' else 'shadow')
            P.append(sphere(V(ex + look * 0.9, 8.1, 0.5), 0.85, iris, 0.35, smooth=0,
                            glow=1.0 if eyes == 'glow' else 0.0))
            P.append(cap(V(ex - 1.7, 7.8, 1.4), V(ex + 1.7, 7.8, 1.4), 0.35, 'shadow', 0.4))  # lid line
    # nose
    P.append(cap(V(0, 8.2, 1.2), V(0, 10.0, -2.6), 1.0, skin, 0.5, r1=1.5))
    for s in (-1, 1):
        P.append(sphere(V(s * 0.9, 9.6, -3.0), 0.45, 'shadow', 0.4, smooth=0))
    # mouth
    if mouth == 'open':
        P.append(ell(V(0, 7.6, -6.0), (2.4, 1.5, 1.8), 'shadow', 0.2, smooth=0.1))
        P.append(ell(V(0, 7.8, -4.4), (2.4, 0.9, 0.5), 'blood', 0.4, smooth=0.1))
        P.append(ell(V(0, 7.5, -7.8), (2.2, 0.9, 0.5), 'blood', 0.4, smooth=0.1))
    elif mouth == 'grin':
        P.append(ell(V(0, 8.0, -5.6), (3.4, 1.0, 0.9), 'tooth', 0.8, smooth=0))
        P.append(cap(V(-3.6, 7.6, -4.6), V(3.6, 7.6, -4.6), 0.45, 'blood', 0.4))
        P.append(cap(V(-3.2, 7.6, -6.6), V(0, 7.9, -7.0), 0.45, 'blood', 0.4))
        P.append(cap(V(3.2, 7.6, -6.6), V(0, 7.9, -7.0), 0.45, 'blood', 0.4))
        for s in (-1, 1):
            P.append(sphere(V(s * 4.4, 6.0, -3.6), 1.4, skin, 0.5, smooth=0.5))   # cheeks lifted
    else:
        P.append(cap(V(-2.4, 7.9, -5.6), V(2.4, 7.9, -5.6), 0.55, 'blood', 0.4))
    # neck and shoulders
    P.append(cap(V(0, -0.5, -8), V(0, -0.5, -18), 4.8, skin, 0.5))

    if cls == 'W':
        P.append(ell(V(0, 4.2, -7.5), (6.8, 4.6, 5.8), 'hair', 0.4, smooth=0.6))          # beard
        P.append(cap(V(-3.2, 8.4, -4.6), V(3.2, 8.4, -4.6), 0.9, 'hair', 0.4))            # moustache
        P.append(ell(V(0, -1.8, 6.0), (9.6, 10.4, 7.6), 'iron', 0.55, smooth=0))           # helm
        P.append(cap(V(-9.0, 1.5, 1.2), V(9.0, 1.5, 1.2), 1.2, 'iron', 0.4))              # rim
        P.append(box(V(0, 8.9, 1.8), (0.9, 0.7, 3.8), 'iron', 0.55, round=0.3))           # nasal
        P.append(cone(V(0, -2.5, -2), V(0, -2.5, -15), 9.2, 11.5, 'mail', 0.5, round=0.5))  # coif
        P.append(ell(V(0, -1, -19), (15, 8, 4.5), 'steel', 0.45))                          # pauldrons
    elif cls == 'H':
        P.append(ell(V(0, -3.6, 2.0), (10.6, 9.6, 12.4), 'darkcloth', 0.45, smooth=0.4))   # hood
        P.append(cap(V(-8.6, 1.5, -3), V(0, 3.0, 12), 1.6, 'darkcloth', 0.4))             # hood rim
        P.append(cap(V(8.6, 1.5, -3), V(0, 3.0, 12), 1.6, 'darkcloth', 0.4))
        P.append(ell(V(0, 7.2, -6.2), (7.4, 4.0, 4.4), 'darkcloth', 0.5, smooth=0.6))     # scarf
        P.append(ell(V(0, -1, -19), (15, 8, 5), 'leather', 0.45))
    else:
        P.append(ell(V(0, -4.4, -1.0), (9.0, 6.5, 9.5), 'greyhair', 0.55, smooth=0.6))    # long hair
        for s in (-1, 1):
            P.append(ell(V(s * 7.6, 0.5, -3.0), (1.8, 3.6, 6.5), 'greyhair', 0.55, smooth=0.5))
        P.append(ell(V(0, 4.6, -10.0), (6.6, 4.6, 8.0), 'greyhair', 0.55, smooth=0.6))     # beard
        P.append(cap(V(-3.4, 8.5, -4.6), V(3.4, 8.5, -4.6), 1.0, 'greyhair', 0.55))
        for s in (-1, 1):     # deep lines of age
            P.append(cap(V(s * 2.2, 9.0, -2.0), V(s * 3.4, 8.2, -4.6), 0.3, 'shadow', 0.5))
        P.append(ell(V(0, -1, -19), (15, 8, 5), 'redcloth', 0.45))
        P.append(cap(V(-6, 3, -15), V(6, 3, -15), 1.0, 'gold', 0.5))                       # collar
    # cuts and smears, worse as life runs out
    spots = [(-4.6, 2.5), (3.4, -2.0), (-1.4, -7.4), (5.2, 3.2), (1.0, 5.0), (-5.8, -2.8),
             (2.6, 0.8), (-2.6, -0.6), (4.4, -6.0), (-4.0, 5.4)]
    for i in range(blood):
        sx, sz = spots[i % len(spots)]
        y = 7.6 - abs(sx) * 0.38
        P.append(ell(V(sx, y, sz), (1.0 + 0.1 * i, 0.5, 1.8), 'blood', 0.3, smooth=0.2))
        if i >= 4:
            P.append(cap(V(sx, y, sz), V(sx + 0.3, y - 0.4, sz - 4), 0.5, 'blood', 0.3))   # running
    P = transform(P, rot_z(yaw))
    return transform(P, rot_x(TILT), t=(0, 0, H * 0.56))


CLASSES = ('W', 'H', 'E')
EXPR = [dict(), dict(look=-1, yaw=-14), dict(look=1, yaw=14), dict(eyes='shut', mouth='open'),
        dict(mouth='grin')]


def _job(j):
    name, cls, ex = j
    img = render(head(cls, **ex), 1, W, H, floor=False, exposure=1.2)
    return name, patch(img, left=0, top=0)


def jobs():
    out = []
    for c in CLASSES:
        for s in range(5):
            for e, ex in enumerate(EXPR):
                out.append(('HF%s%d%d' % (c, s, e), c, dict(ex, blood=s * 2 + (s == 4) * 2, pale=s >= 3)))
        out.append(('HF%sD' % c, c, dict(eyes='shut', mouth='open', blood=10, pale=True, yaw=18)))
        out.append(('HF%sG' % c, c, dict(eyes='glow', mouth='grin')))
    return out


def build(procs=None):
    js = jobs()
    procs = procs or os.cpu_count() or 1
    import multiprocessing as mp
    with mp.get_context('fork').Pool(procs) as pool:
        return pool.map(_job, js, chunksize=4)
