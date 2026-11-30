"""Rendered world pickups for the class weapons found in the levels:
WFAX the Warden's bearded axe (driven into the ground), WCSS the Hexblade's
heavy crossbow (propped on its stock), WMCS the Emberwright's frost shards
(three glowing ice crystals, animated A-C)."""
import numpy as np
from .render3d import render, crop, cap, box, cone, tri, sphere
from .anatomy import unit
from .wad import patch
from . import fpweapons as fw

V = lambda *a: np.array(a, np.float64)


def axe():
    g = unit(V(0.18, 0, 1))
    top = g * 40 + V(-4, 0, 0)
    P = [cap(V(-4, 0, -2), top + g * 3, 1.7, 'wood', 0.5, seed=9)]
    P.append(cap(V(-4, 0, 6) + g * 4, V(-4, 0, 6) + g * 12, 2.1, 'leather', 0.45))   # grip wrap
    P += fw.axe_head(top, g, unit(V(1, 0, -0.18)))
    return P, 1


def crossbow():
    f = unit(V(0.55, 0, 1))          # stock on the ground, prod up and right
    side = V(0, 1, 0)
    up = unit(np.cross(side, f))
    R = np.stack([up, f, side], 1)
    base = V(-10, 0, 4)
    P = [box(base + f * 22, (5, 24, 4.5), 'wood', 0.5, R=R, round=1.6, seed=2)]
    P.append(box(base + f * 2 - up * 4, (4.5, 8, 6), 'wood', 0.45, R=R, round=2))
    front = base + f * 44
    P.append(box(front, (4, 3, 4), 'iron', 0.5, R=R, round=0.8))
    for s in (-1, 1):
        m = front + up * s * 18 - f * 4
        t = front + up * s * 30 - f * 11
        P.append(cap(front, m, 2.0, 'steel', 0.5, r1=1.6))
        P.append(cap(m, t, 1.6, 'steel', 0.5, r1=1.1))
        P.append(cap(t, base + f * 20, 0.45, 'rope', 0.6))
    bb = base + f * 16 + side * -3
    P.append(cap(bb, bb + f * 30, 1.2, 'wood', 0.55))
    P.append(cone(bb + f * 30, bb + f * 36, 2.4, 0.2, 'steel', 0.6))
    return P, 1


def shards(phase):
    P = []
    for k, (x, h, lean) in enumerate(((-7, 26, -0.3), (2, 34, 0.08), (9, 20, 0.4))):
        g = unit(V(lean, 0, 1))
        a = V(x, 0, 0)
        glow = 0.55 + 0.35 * np.sin(phase * 2 * np.pi + k * 2.1)
        P.append(cone(a, a + g * h * 0.75, 3.6, 2.6, 'icy', 0.6, glow=glow * 0.6))
        P.append(cone(a + g * h * 0.75, a + g * h, 2.6, 0.2, 'icy', 0.75, glow=glow))
    P.append(sphere(V(0, 0, 4), 7, 'eyeblue', 0.5, glow=0.3, smooth=2.0))
    return P, 1


def _one(name, prims, W=80, H=64):
    img = render(prims, 1, W, H, floor=False)
    img, ox, top = crop(img, W // 2)
    return (name, patch(img, left=int(ox), top=int(top)))


def build():
    out = [_one('WFAXA0', axe()[0]), _one('WCSSA0', crossbow()[0])]
    for i, fr in enumerate('ABC'):
        out.append(_one('WMCS%s0' % fr, shards(i / 3)[0]))
    return out


def names():
    return {'WFAX', 'WCSS', 'WMCS'}
