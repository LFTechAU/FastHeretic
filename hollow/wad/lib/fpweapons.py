"""First-person weapons ("psprites"): the player's arms and weapons,
modelled in screen pixels and rendered by render3d looking forward.

Screen space: x = pixels right of the screen centre, z = pixels up from
screen row 170 (the view ends at row 161, so anything below z = 9 is
hidden by the status bar), y = depth into the screen. The arms reach far
below the screen so no cut end is ever visible.

Weapon classes (engine weapon -> Hollow):
  Warden:      FPCH iron gauntlet   FAXE bearded axe   FHMR warhammer  FSRD great blade
  Hexblade:    CMCE dagger          CSSF venom crossbow CFLM blaze bolts CHLY soulreaver
  Emberwright: MWND ember wand      CONE frost nova    MLNG storm arc  MSTF starfall staff
"""
import math
import os
import numpy as np
from .render3d import (sphere, ell, cap, box, disc, tri, cone, look, transform, rot_x, rot_y,
                       rot_z, render, crop, perspective)
from .anatomy import V, unit, chunks
from .wad import patch

BASE_Y = 170          # screen row of z = 0
W, H = 300, 210       # render box (pixels); z from -40 to 170
GROUND = -40
PERSP_F, PERSP_S = 160.0, 1.3
GROW, ANCHOR, TARGET = 1.4, (60, 10, 48), (44, 10, 30)


def place(prims, G=None):
    """scale the posed model by GROW about the usual right-wrist spot and
    move that spot to TARGET (keeps poses readable, sizes generous)"""
    G = G or GROW
    P = transform(prims, np.eye(3), t=-np.array(ANCHOR, float))
    P = perspective(P, F=1e9, zc=0.0, S=G)
    return transform(P, np.eye(3), t=TARGET)


# ------------------------------------------------------------ arms
SLEEVES = {
    # forearm material, cuff material, glove material, forearm radius scale
    'warden': ('iron', 'mail', 'leather', 1.15),
    'hexblade': ('leather', 'darkcloth', 'leather', 1.0),
    'ember': ('redcloth', 'gold', 'flesh', 1.2),
}


def frame3(d, g):
    """orthonormal frame from forearm direction d and grip axis g"""
    d = unit(d)
    g = unit(g - d * (g @ d))
    n = np.cross(g, d)
    return d, g, n


def arm(wrist, d, g, style, size=13.0, fist=True, spread=0.0, tone=0.5):
    """forearm reaching to `wrist` along d, fist around grip axis g (or an
    open hand with fingers spread when fist is False)"""
    fa, cuff, glove, rs = SLEEVES[style]
    d, g, n = frame3(d, g)
    el = wrist - d * 120
    out = []
    if style == 'ember':
        # loose sleeve ending in a gold-trimmed cuff
        out.append(cone(el, wrist - d * 10, size * 1.5, size * 1.25, fa, tone, seed=3))
        out.append(disc(wrist - d * 10, d, size * 1.3, 1.6, cuff, 0.5))
        out.append(cap(wrist - d * 12, wrist, size * 0.62, 'flesh', 0.5, r1=size * 0.55))
    elif style == 'warden':
        out.append(cap(el, wrist - d * 2, size * 0.95 * rs, 'mail', 0.5, r1=size * 0.7 * rs))
        out.append(cone(wrist - d * 44, wrist - d * 4, size * 0.98 * rs, size * 0.8 * rs, fa, 0.5,
                        round=0.6))
        for k in (0.25, 0.6):     # vambrace straps
            out.append(disc(wrist - d * (4 + 40 * k), d, size * (0.82 + 0.15 * k) * rs + 0.8, 1.4,
                            'leather', 0.45))
    else:
        out.append(cap(el, wrist - d * 4, size * 1.0, cuff, 0.5, r1=size * 0.75, seed=4))
        out.append(cone(wrist - d * 34, wrist - d * 2, size * 0.85, size * 0.68, fa, 0.5, round=0.5))
        for k in range(5):        # leather wraps
            out.append(disc(wrist - d * (6 + k * 6), unit(d + g * 0.15), size * (0.7 + k * 0.03) + 0.5,
                            0.9, 'leather', 0.38))
    s = size
    if fist:
        R = np.stack([g, d, n], 1)
        c = wrist + d * s * 0.75
        out.append(ell(c, (s * 0.66, s * 0.62, s * 0.38), glove, tone, R=R))
        for i in range(4):        # knuckles and fingers curled round the grip
            u = (i - 1.5) / 1.5
            kb = wrist + d * s * (1.25 - abs(u) * 0.08) + g * u * s * 0.5 + n * s * 0.12
            m = kb + d * s * 0.32 - n * s * 0.42
            t = m - d * s * 0.3 - n * s * 0.22
            r = s * (0.21 - abs(u) * 0.02)
            out.append(sphere(kb, r * 1.1, glove, tone * 1.05))
            out.append(cap(kb, m, r, glove, tone * 0.95, r1=r * 0.95))
            out.append(cap(m, t, r * 0.95, glove, tone * 0.9, r1=r * 0.85))
        tb = wrist + d * s * 0.55 - g * s * 0.55 - n * s * 0.15
        out.append(cap(tb, tb + d * s * 0.55 - n * s * 0.35 + g * s * 0.15, s * 0.22, glove, tone))
        if style == 'warden':     # steel plates over the knuckles and the back of the hand
            out.append(box(wrist + d * s * 1.2 + n * s * 0.36, (s * 0.62, s * 0.2, s * 0.1), 'iron',
                           0.5, R=R, round=1.0))
            out.append(box(c + n * s * 0.36, (s * 0.5, s * 0.42, s * 0.08), 'iron', 0.5, R=R, round=1.0))
    else:
        out.append(box(wrist + d * s * 0.7, (s * 0.7, s * 0.6, s * 0.28), glove, tone,
                       R=np.stack([g, d, n], 1), round=s * 0.15))
        for i in range(4):
            u = (i - 1.5) / 1.5
            b = wrist + d * s * 1.25 + g * u * s * 0.5
            dirn = unit(d + g * u * spread * 0.5 - n * 0.15)
            m = b + dirn * s * 0.6
            t = m + unit(dirn - n * 0.35) * s * 0.5
            out.append(cap(b, m, s * 0.17, glove, tone, r1=s * 0.15))
            out.append(cap(m, t, s * 0.15, glove, tone, r1=s * 0.12))
        tb = wrist + d * s * 0.5 - g * s * 0.65
        out.append(cap(tb, tb + unit(d - g * (0.6 + spread * 0.4)) * s * 0.75, s * 0.18, glove, tone))
    return out


def grip_point(wrist, d, g, size=13.0):
    d, g, n = frame3(d, g)
    return wrist + d * size * 1.2 + n * size * 0.1


# ------------------------------------------------------------ weapons
def haft(p, g, below, above, r, mat='wood'):
    return [cap(p - g * below, p + g * above, r, mat, 0.5, seed=9)]


def axe_head(top, g, b, glow=0.0):
    """bearded axe head at the top of a haft: g up the haft, b towards the edge"""
    n = unit(np.cross(g, b))
    P = [box(top - g * 4, (4.5, 4.0, 9), 'iron', 0.5, R=np.stack([b, n, g], 1), round=1.0)]
    T = top + b * 4 + g * 3
    E1 = top + b * 30 + g * 10
    E2 = top + b * 28 - g * 22
    Rt = top + b * 4 - g * 10
    M = top + b * 14 - g * 5
    P.append(tri(T, E1, M, 1.3, 'steel', 0.5))
    P.append(tri(M, E1, E2, 1.1, 'steel', 0.5))
    P.append(tri(T, M, Rt, 1.4, 'iron', 0.5))
    P.append(tri(Rt, M, E2, 1.2, 'iron', 0.5))
    P.append(cap(E1, E2, 0.9, 'steel', 0.75))          # honed edge
    P.append(box(top - b * 6 - g * 4, (3, 2.6, 3.4), 'iron', 0.45, R=np.stack([b, n, g], 1), round=1))
    if glow:
        for k in range(3):    # runes burning along the cheek
            c = top + b * (10 + k * 5) - g * (2 + k * 3) + n * 1.4
            P.append(box(c, (1.6, 0.5, 2.6), 'eyeblue', 0.6, R=np.stack([b, n, g], 1), glow=glow))
        P.append(cap(E1 + n * 0.5, E2 + n * 0.5, 1.4, 'eyeblue', 0.5, glow=glow * 0.8))
    return P


def hammer_head(top, g, b):
    n = unit(np.cross(g, b))
    R = np.stack([b, n, g], 1)
    P = [box(top - g * 5, (14, 7.5, 8.5), 'iron', 0.5, R=R, round=1.5)]
    P.append(box(top - g * 5 + b * 14.5, (1.5, 8.5, 9.5), 'steel', 0.55, R=R, round=1.0))   # face
    P.append(cap(top - g * 5 - b * 13, top - g * 5 - b * 26, 3.5, 'iron', 0.5, r1=0.4))     # spike
    P.append(box(top - g * 5, (6, 8.2, 9.3), 'leather', 0.4, R=R, round=0.8))             # binding
    return P


def blade(base, g, b, length, width, mat='steel', glow=0.0, curve=0.0):
    """a sword or dagger blade from `base` along g, edge plane spanned by g, b"""
    n = unit(np.cross(g, b))
    P = []
    segs = 6
    prev_l, prev_r = base - b * width, base + b * width
    for i in range(1, segs + 1):
        t = i / segs
        w = width * (1 - t ** 3 * 0.92)
        c = base + g * length * t + b * curve * t * t
        l, r = c - b * w, c + b * w
        P.append(tri(prev_l, prev_r, r, 0.9, mat, 0.5, glow=glow))
        P.append(tri(prev_l, r, l, 0.9, mat, 0.5, glow=glow))
        prev_l, prev_r = l, r
    P.append(cap(base, base + g * length * 0.85 + b * curve * 0.7, 0.9, mat, 0.35))   # fuller ridge
    return P


def crossguard(p, g, b, w=16, mat='iron'):
    n = unit(np.cross(g, b))
    return [box(p, (w, 2.2, 2.4), mat, 0.5, R=np.stack([b, n, g], 1), round=1.0)]


def lightning(a, b, seed, r=1.2, jag=10):
    rng = np.random.RandomState(seed)
    pts = [np.asarray(a, float)]
    n = 7
    for i in range(1, n):
        t = i / n
        pts.append(a + (b - a) * t + rng.uniform(-jag, jag, 3) * V(1, 0.3, 1))
    pts.append(np.asarray(b, float))
    out = []
    for p, q in zip(pts, pts[1:]):
        out.append(cap(p, q, r * 0.8, 'eyeblue', 0.8, glow=1.0, smooth=0))
        out.append(cap(p, q, r * 1.9, 'icy', 0.6, glow=0.35, smooth=0))
    return out


# ------------------------------------------------------------ per-weapon poses
DR = unit(V(-0.62, 0.45, 0.64))       # right forearm, reaching up into the view
DL = unit(V(0.62, 0.45, 0.64))


def lean(tilt, fwd=0.35):
    """a weapon axis leaning `tilt` degrees right of vertical, top away from us"""
    return unit(rot_y(tilt) @ V(0, 0, 1) + V(0, fwd, 0))


def edge_left(g):
    return unit(unit(np.cross(V(0, 1, 0), g)) * -1 + V(0, 0.5, 0))


def warden_fist(frame):
    # A ready; B-D jab forward; E pull back
    w = {'A': V(62, 10, 50), 'B': V(40, 40, 60), 'C': V(20, 70, 66), 'D': V(6, 95, 68),
         'E': V(52, 20, 52)}[frame]
    d = unit(DR + V(0.12 if frame in 'BCD' else 0, 0.2 if frame in 'CD' else 0, 0))
    P = arm(w, d, V(0, -0.3, 1), 'warden', 15)
    if frame in 'AE':    # shield on the off arm at the left edge
        P += arm(V(-80, 10, 40), DL, V(0, -0.3, 1), 'warden', 15)
        sc = V(-112, 30, 64)
        P.append(disc(sc, V(0.35, -1, 0.1), 44, 3, 'wood', 0.5, seed=5))
        P.append(disc(sc + V(0, 1, 0), V(0.35, -1, 0.1), 46, 2.2, 'iron', 0.45))
        P.append(box(sc + V(8, -4, 0), (3, 2, 16), 'leather', 0.45))
    return P


def warden_axe(frame, glow=0.0):
    # A ready (axe up on the right); B,C wind up; D chop across; E follow-through
    k = 'ABCDE'.index(frame)
    wr = [V(66, 10, 46), V(80, 10, 60), V(70, 15, 78), V(10, 40, 60), V(-40, 30, 30)][k]
    tilt = [15, 35, 55, -55, -105][k]
    g = lean(tilt)
    d = unit(DR - g * 0.15)
    P = arm(wr, d, g, 'warden', 15)
    gp = grip_point(wr, d, g, 15)
    P += haft(gp, g, 28, 78, 3.4)
    b = edge_left(g)
    P += axe_head(gp + g * 76, g, b, glow)
    if glow and k >= 3:
        P.append(cap(gp + g * 70 + b * 20, gp + g * 70 + b * 20 + V(60, 0, 40), 6, 'eyeblue', 0.4,
                     glow=0.7))
    return P


def warden_hammer(frame):
    k = 'ABCDE'.index(frame)
    if frame == 'E':        # thrown: the hand is empty and open
        return arm(V(40, 30, 64), unit(DR + V(0.1, 0.2, 0)), V(0, -0.3, 1), 'warden', 15, fist=False,
                   spread=1)
    wr = [V(64, 10, 46), V(80, 10, 70), V(30, 40, 70), V(-20, 40, 40)][k]
    tilt = [20, 50, -30, -90][k]
    g = lean(tilt, 0.4)
    d = unit(DR - g * 0.15)
    P = arm(wr, d, g, 'warden', 15)
    gp = grip_point(wr, d, g, 15)
    P += haft(gp, g, 20, 62, 3.6)
    P.append(sphere(gp - g * 22, 4.5, 'iron', 0.5))
    P += hammer_head(gp + g * 66, g, edge_left(g))
    return P


def warden_sword(frame):
    # A-C ready with the runes pulsing; D-I a great two-handed sweep
    pulse = {'A': 0.5, 'B': 0.75, 'C': 1.0}.get(frame, 0.9)
    k = 'ABCDEFGHI'.index(frame)
    if k < 3:
        wr, tilt = V(50, 10, 40), 12
    else:
        i = k - 3
        wr = [V(70, 10, 56), V(80, 10, 74), V(45, 30, 80), V(0, 40, 64), V(-45, 30, 40),
              V(-65, 20, 24)][i]
        tilt = [30, 50, 20, -60, -100, -120][i]
    g = lean(tilt, 0.4)
    d = unit(DR - g * 0.15)
    P = arm(wr, d, g, 'warden', 15)
    P += arm(wr - g * 24 + V(-6, -4, 0), unit(d + V(0.3, 0, 0)), g, 'warden', 15)   # off hand
    gp = grip_point(wr, d, g, 15)
    b = unit(unit(np.cross(V(0, 1, 0), g)) + V(0, 0.3, 0))
    n = unit(np.cross(g, b))
    P += haft(gp, g, 40, 10, 3.0, 'leather')
    P.append(sphere(gp - g * 42, 5, 'gold', 0.5))
    P += crossguard(gp + g * 11, g, b, 22, 'gold')
    P += blade(gp + g * 13, g, b, 120, 7.5, 'steel')
    for i in range(5):
        c = gp + g * (25 + i * 18) - n * 1.2
        P.append(box(c, (1.6, 0.6, 4.5), 'eyeblue', 0.6, R=np.stack([b, n, g], 1), glow=pulse))
    return P


def hex_dagger(frame):
    k = 'ABCDEF'.index(frame)
    wr = [V(58, 10, 48), V(80, 0, 66), V(70, 10, 74), V(50, 30, 72), V(20, 70, 72),
          V(40, 40, 58)][k]
    g = unit([V(0.25, 0.4, 1), V(0.6, 0.1, 1), V(0.5, 0.3, 1), V(0.2, 1.0, 0.7), V(-0.2, 1.0, 0.2),
              V(0.1, 1.0, 0.5)][k])
    d = unit(DR - g * 0.2)
    P = arm(wr, d, g, 'hexblade', 13)
    gp = grip_point(wr, d, g, 13)
    b = unit(np.cross(g, V(0, 1, 0)) + V(0, 0.2, 0))
    P += haft(gp, g, 10, 8, 2.4, 'leather')
    P.append(sphere(gp - g * 11, 3, 'iron', 0.5))
    P += crossguard(gp + g * 8.5, g, b, 9, 'iron')
    P += blade(gp + g * 10, g, b, 46, 5.0, 'steel')
    return P


MUZZLE = [V(0, 0, 0)]


def crossbow(frame, bolt='steel', runes=0.0, recoil=0.0, flame=0.0):
    """a heavy crossbow held low, pointing into the screen"""
    f = unit(V(-0.42, 1, 0.28))
    up = V(0, 0, 1)
    side = unit(np.cross(f, up))
    base = V(52, -30, 62) - f * recoil
    R = np.stack([side, f, unit(np.cross(side, f))], 1)
    P = [box(base + f * 30, (7, 45, 6), 'wood', 0.5, R=R, round=2.0, seed=2)]
    P.append(box(base - f * 12 + V(0, 0, -6), (6, 14, 10), 'wood', 0.45, R=R, round=2.5))
    P.append(box(base + f * 30 + V(0, 0, 6), (2.5, 42, 1.2), 'iron', 0.5, R=R, round=0.6))
    front = base + f * 70 + V(0, 0, 4)
    MUZZLE[0] = front + f * 6 + V(0, 0, 6)
    for s in (-1, 1):     # the prod: two swept steel limbs
        m = front + side * s * 30 - f * 6
        t = front + side * s * 52 - f * 18
        P.append(cap(front, m, 3.0, 'steel', 0.5, r1=2.4))
        P.append(cap(m, t, 2.4, 'steel', 0.5, r1=1.6))
        P.append(cap(t, base + f * (28 - recoil * 0.5) + V(0, 0, 7), 0.6, 'rope', 0.6))   # string
    P.append(box(front, (5, 4, 5), 'iron', 0.5, R=R, round=1))
    if bolt:
        bb = base + f * 22 + V(0, 0, 8)
        P.append(cap(bb, bb + f * 52, 1.8, 'wood', 0.55))
        P.append(cone(bb + f * 52, bb + f * 62, 3.6, 0.2, bolt, 0.6,
                      glow=1.0 if bolt in ('spell', 'ember') else 0.0))
        for s in (-1, 1):
            P.append(tri(bb, bb + f * 8, bb + side * s * 3.5, 0.3, 'redcloth', 0.5))
        if flame:
            for i in range(4):
                c = bb + f * (56 + i * 3) + V(0, 0, 2 + i * 3)
                P.append(sphere(c, 4 - i * 0.7, 'ember', 0.6, glow=1.0, smooth=1.0))
    if runes:
        for i in range(3):
            P.append(box(base + f * (10 + i * 14) + side * 7.2, (0.5, 3, 1.4), 'spell', 0.6,
                         R=R, glow=runes))
    # right hand on the grip, left hand under the fore-stock
    P += arm(base - f * 10 + V(6, 0, -12), unit(DR + V(0.1, 0, 0)), unit(V(0, 0.35, 1)), 'hexblade', 13)
    P += arm(base + f * 40 + V(-10, 0, -12), unit(DL + V(0.2, 0, -0.1)), unit(V(1, 0.2, 0)), 'hexblade',
             13, fist=False)
    return P


def hex_crossbow(frame):
    if frame in 'ABC':
        return crossbow(frame, 'spell', runes={'A': 0.3, 'B': 0.7, 'C': 1.0}[frame])
    if frame == 'J':
        P = crossbow(frame, None, runes=1.0, recoil=8)
        return P + [sphere(MUZZLE[0], 7, 'spell', 0.6, glow=1.0)]
    if frame == 'K':
        return crossbow(frame, None, runes=0.4, recoil=3)
    raise KeyError(frame)


def hex_blaze(frame):
    if frame in 'ABC':
        return crossbow(frame, 'ember', flame={'A': 0.6, 'B': 0.8, 'C': 1.0}[frame])
    if frame == 'D':
        return crossbow(frame, 'ember', flame=1.0, recoil=-6)
    if frame in 'EF':
        P = crossbow(frame, None, recoil=10)
        burst = [sphere(MUZZLE[0] + V(-i * 4, 10 + i * 10, i * 3), 10 - i * 2 + (frame == 'F') * 4,
                        'ember', 0.6, glow=1.0) for i in range(3)]
        return P + burst
    if frame == 'G':
        return crossbow(frame, None, recoil=4)
    raise KeyError(frame)


def hex_reaver(frame):
    """the soulreaver: a black war-scythe whose blade is a sliver of a soul"""
    k = 'ABCDEFG'.index(frame)
    wr = [V(54, 10, 40), V(66, 10, 52), V(76, 10, 64), V(60, 20, 76), V(25, 35, 76),
          V(0, 40, 64), V(30, 20, 48)][k]
    tilt = [10, 25, 40, 30, 0, -25, 0][k]
    glow = [0.4, 0.5, 0.6, 0.75, 0.9, 1.0, 0.6][k]
    g = lean(tilt)
    d = unit(DR - g * 0.15)
    P = arm(wr, d, g, 'hexblade', 13)
    gp = grip_point(wr, d, g, 13)
    P += haft(gp, g, 30, 90, 3.0, 'darkcloth')
    top = gp + g * 90
    b = edge_left(g)
    P += blade(top, unit(b - g * 0.3), unit(g + b * 0.2), 70, 6, 'eyeblue', glow=glow * 0.7,
               curve=-18)
    P.append(sphere(top, 5, 'iron', 0.5))
    if k >= 4:
        for i in range(5):
            c = top + b * (15 + i * 12) + V(0, 0, -i * 6)
            P.append(sphere(c, 6 - i, 'eyeblue', 0.4, glow=0.8))
    return P


def ember_wand(frame):
    fire = frame == 'B'
    wr = V(52, 10, 60) + (V(-6, 20, 8) if fire else V(0, 0, 0))
    g = unit(V(-0.3, 1.0, 0.55))
    d = unit(DR + V(0, 0.2, -0.1))
    P = arm(wr, d, g, 'ember', 13)
    gp = grip_point(wr, d, g, 13)
    P += haft(gp, g, 12, 46, 2.2, 'wood')
    tip = gp + g * 48
    P.append(sphere(tip, 3.4, 'ember', 0.6, glow=1.0))
    P.append(cap(gp + g * 30, gp + g * 44, 2.8, 'gold', 0.5, r1=2.2))
    if fire:
        for i in range(4):
            P.append(sphere(tip + g * (4 + i * 5) + V(0, 0, i * 1.5), 7 - i * 1.3, 'ember', 0.6,
                            glow=1.0, smooth=2))
    return P


def ember_frost(frame):
    """left hand thrown forward, a nova of ice shards"""
    k = 'ABCDEFG'.index(frame)
    reach = [0, 0.2, 0.45, 0.7, 1.0, 1.0, 0.5][k]
    wr = V(-56 + reach * 40, 10 + reach * 30, 46 + reach * 18)
    d = unit(DL + V(0, reach * 0.3, 0))
    P = arm(wr, d, V(1, 0, 0.3), 'ember', 13, fist=False, spread=reach)
    c = wr + d * 24
    P.append(sphere(c, 4 + reach * 4, 'icy', 0.7, glow=0.6))
    if k >= 4:
        rng = np.random.RandomState(k)
        for i in range(9):
            a = rng.uniform(0, 2 * math.pi)
            dirn = unit(V(math.cos(a), 0.6, math.sin(a)))
            L = rng.uniform(16, 36) * (1.4 if k == 5 else 1.0)
            P.append(cone(c + dirn * 6, c + dirn * (6 + L), 3.2, 0.3, 'icy', 0.7, glow=0.3))
    return P


def ember_storm(frame):
    """both hands held up; lightning crawls between them, then lashes out"""
    k = 'ABCDEFGHI'.index(frame)
    lw, rw = V(-50, 10, 46), V(50, 10, 46)
    if k >= 3:
        lift = min(1, (k - 2) / 3) * 22
        lw, rw = lw + V(14, 20, lift), rw + V(-14, 20, lift)
    P = arm(lw, DL, V(1, 0, 0.3), 'ember', 13, fist=False, spread=0.6)
    P += arm(rw, DR, V(-1, 0, 0.3), 'ember', 13, fist=False, spread=0.6)
    a, b = lw + DL * 22 + V(6, 0, 0), rw + DR * 22 - V(6, 0, 0)
    P += lightning(a, b, seed=k * 7, jag=8)
    if k in (1, 2):
        P += lightning(a + V(0, 0, 6), b - V(0, 0, 4), seed=k * 13, jag=10, r=0.8)
    if 4 <= k <= 7:
        mid = (a + b) / 2
        P += lightning(mid, mid + V(10, 200, 40), seed=k * 3, jag=18, r=1.6)
    return P


def ember_staff(frame):
    k = 'ABCDEFGHIJ'.index(frame)
    pulse = [0.4, 0.55, 0.7, 0.85, 0.7, 0.55, 0.9, 1.0, 1.0, 0.7][k]
    wr = V(54, 10, 40) + (V(-10, 20, 20) if k in (6, 7, 8) else V(0, 0, 0))
    g = unit(V(-0.15, 0.4, 1))
    d = unit(DR - g * 0.15)
    P = arm(wr, d, g, 'ember', 13)
    gp = grip_point(wr, d, g, 13)
    P += haft(gp, g, 60, 72, 3.2, 'wood')
    top = gp + g * 72
    for s in (-1, 1):      # iron claws holding the star-stone
        for t in (-1, 1):
            P.append(cap(top - g * 6, top + g * 8 + V(s * 6, t * 6, 0), 1.4, 'iron', 0.5, r1=0.6))
    P.append(sphere(top + g * 6, 7, 'eyeblue', 0.6, glow=pulse))
    if k in (7, 8):
        for i in range(6):
            a = i / 6 * 2 * math.pi
            P.append(cap(top + g * 6, top + g * 6 + V(math.cos(a) * 30, 10, math.sin(a) * 30), 1.5,
                         'eyeblue', 0.7, glow=1.0))
    return P


# ------------------------------------------------------------ effects (world frames)
def fx_glowpuff(phase):
    r = 4 + phase * 10
    return [sphere(V(0, 0, 16), r * (1 - phase * 0.4), 'eyeblue', 0.6, glow=1.0 - phase * 0.5),
            sphere(V(0, 0, 16), r * 0.5, 'icy', 0.8, glow=1.0)]


def fx_blood(phase):
    return chunks(['blood'], 6, phase, seed=3, size=2.5 - phase, spread=8 + phase * 10)


def fx_venom(phase, burst=False):
    if not burst:
        return [cap(V(0, -8, 8), V(0, 8, 8), 2.2, 'spell', 0.6, glow=1.0),
                sphere(V(0, 8, 8), 4, 'spell', 0.5, glow=1.0)]
    r = 4 + phase * 12
    return [sphere(V(0, 0, 12), r, 'spell', 0.5, glow=1.0 - phase * 0.5)]


def fx_ember(phase, smoke=False):
    if smoke:
        return [sphere(V(0, 0, 8), 3 + phase * 4, 'smoke', 0.6)]
    r = 3 + phase * 9
    return [sphere(V(0, 0, 10), r, 'ember', 0.6, glow=1.0 - phase * 0.3),
            sphere(V(0, 0, 10), r * 0.5, 'eyeglow', 0.6, glow=1.0)]


# ------------------------------------------------------------ tables
# frames: letter -> ('psp', function, args) or ('fx', function, args)
def _p(fn, *a):
    return ('psp', fn, a)


def _fx(fn, *a):
    return ('fx', fn, a)


WEAPONS = {
    'FPCH': {c: _p(warden_fist, c) for c in 'ABCDE'},
    'FAXE': {**{c: _p(warden_axe, c) for c in 'ABCDE'},
             **{c: _p(warden_axe, x, 1.0) for c, x in zip('LMNOPQ', 'AABCDE')},
             **{c: _fx(fx_blood, i / 5) for i, c in enumerate('FGHIJK')},
             **{c: _fx(fx_glowpuff, i / 6) for i, c in enumerate('RSTUVWX')}},
    'FHMR': {c: _p(warden_hammer, c) for c in 'ABCDE'},
    'FSRD': {c: _p(warden_sword, c) for c in 'ABCDEFGHI'},
    'CMCE': {c: _p(hex_dagger, c) for c in 'ABCDEF'},
    'CSSF': {**{c: _p(hex_crossbow, c) for c in 'ABCJK'},
             'D': _fx(fx_venom, 0), 'E': _fx(fx_venom, 0.5),
             **{c: _fx(fx_venom, i / 3, True) for i, c in enumerate('FGHI')}},
    'CFLM': {c: _p(hex_blaze, c) for c in 'ABCDEFG'},
    'CHLY': {c: _p(hex_reaver, c) for c in 'ABCDEFG'},
    'MWND': {'A': _p(ember_wand, 'A'), 'B': _p(ember_wand, 'B'),
             'C': _fx(fx_ember, 0.2), 'D': _fx(fx_ember, 0.4, True),
             **{c: _fx(fx_ember, i / 4) for i, c in enumerate('EFGHI')}},
    'CONE': {c: _p(ember_frost, c) for c in 'ABCDEFG'},
    'MLNG': {c: _p(ember_storm, c) for c in 'ABCDEFGHI'},
    'MSTF': {c: _p(ember_staff, c) for c in 'ABCDEFGHIJ'},
}


def _psp_pos(info_states, name, frame):
    """(sx, sy) the engine draws this frame at: the first state using it"""
    for (spr, fr, m1, m2) in info_states:
        if spr == name and fr == frame:
            if m1:
                return m1, m2
            return 1, 32
    return 1, 32


def jobs(states):
    out = []
    for name, frames in WEAPONS.items():
        for fr, (kind, fn, args) in sorted(frames.items()):
            out.append((name, fr, kind, fn, args, _psp_pos(states, name, ord(fr) - 65)))
    return out


def _render_job(j):
    name, fr, kind, fn, args, (sx, sy) = j
    prims = fn(*args)
    if kind == 'fx':
        img = render(prims, 1, 64, 48)
        img, ox, top = crop(img, 32)
        return (name + fr + '0', patch(img, left=int(ox), top=int(top)))
    prims = place(prims)
    prims = perspective(prims, F=PERSP_F, zc=BASE_Y - 100, S=PERSP_S)
    img = render(prims, 5, W, H, ground=GROUND, ss=2, floor=False)
    img, ox, top = crop(img, W // 2)
    # screen position of the patch's top-left
    L = 160 - ox
    T = BASE_Y - (top + GROUND)
    # keep patches inside the 200-line screen so V_DrawPatch never complains
    img = img[:max(1, 200 - T)]
    return (name + fr + '0', patch(img, left=int(sx - L), top=int(sy - T)))


def states_from_info(inf):
    """[(sprite, frame, misc1, misc2)] from the parsed info.c"""
    out = []
    for st in inf['states']:
        out.append((st['sprite'], st['frame'] & 0x7fff, st.get('misc1', 0), st.get('misc2', 0)))
    return out


def build(states, procs=None):
    js = jobs(states)
    procs = procs or os.cpu_count() or 1
    import multiprocessing as mp
    with mp.get_context('fork').Pool(procs) as pool:
        return pool.map(_render_job, js, chunksize=1)


def names():
    return set(WEAPONS)
