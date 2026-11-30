"""Hero portraits: six heroes, a man and a woman for each class, painted in a
low-key light (one hard warm key from high left, a cold rim, black ground).

  W0 Warden, man     dark brown skin, short black curls, full black beard,
                     heavy silver plate with gold trim and big pauldrons
  W1 Warden, woman   fair, blonde high ponytail, gold brow guard with a round
                     boss, red and gold armour
  H0 Hexblade, man   rugged, long unkempt brown hair, thick beard, pale blue
                     eyes, leathers
  H1 Hexblade, woman fair, dark hair pulled back, sharp brows, dark lips,
                     black and grey angular shoulder plates
  E0 Emberwright, man   very pale and gaunt, long silver hair swept back,
                        grey-blue eyes, dark armour with a high collar
  E1 Emberwright, woman brown skin, long straight dark hair, gold headpiece
                        with a brow jewel, round earrings, gold and bronze
                        neck rings over dark robes

Lumps
  HF<c><h><s><e>  status-bar face 30x29: c = W/H/E, h = hero 0/1,
                  s = life stage 0 (healthy) .. 4 (near death),
                  e = 0 ahead, 1 glance left, 2 glance right, 3 pain, 4 grin
  HF<c><h>D / HF<c><h>G   dead / god mode (glowing eyes)
  HP<c><h>        64x76 head-and-shoulders portrait for the hero screen
sb_bar.c (HM_DrawFace) and mn_menu.c pick them."""
import os
import numpy as np
from .render3d import Prim, render, transform, rot_x, rot_z, sphere, ell, cap, box, cone, tri, look
from .wad import patch

W, H = 30, 29                 # status bar
BW, BH = 64, 76               # hero screen
TILT = 10                     # tip the face up a little toward the camera
V = lambda *a: np.array(a, np.float64)

HEROES = {
    'W0': dict(name='Garrow', female=False, skin='skin_dark', hair='curls', hcol='curlhair',
               beard='full', bcol='blackhair', eye='eyebrown', armour='plate'),
    'W1': dict(name='Elswyth', female=True, skin='skin_fair', hair='ponytail', hcol='blonde',
               eye='eyebrown', armour='redgold', crown='browguard'),
    'H0': dict(name='Rook', female=False, skin='skin_fair', hair='shag', hcol='brownhair',
               beard='thick', bcol='brownhair', eye='eyeblue', armour='leather'),
    'H1': dict(name='Wren', female=True, skin='skin_fair', hair='pulled', hcol='blackhair',
               eye='eyebrown', armour='angular', lips='lipdark', sharp=True),
    'E0': dict(name='Morwen', female=False, skin='skin_pale', hair='swept', hcol='silverhair',
               eye='eyegrey', armour='collar', gaunt=True),
    'E1': dict(name='Ysolde', female=True, skin='skin_med', hair='straight', hcol='blackhair',
               eye='eyebrown', armour='robes', crown='headpiece', earrings=True),
}
CLASSES = ('W', 'H', 'E')


def _ring(c, r, t, mat, n=10, axis='y', tone=0.6):
    """a ring (earring, neck ring) as a loop of short capsules"""
    out = []
    for i in range(n):
        a0, a1 = 2 * np.pi * i / n, 2 * np.pi * (i + 1) / n
        if axis == 'y':        # ring in the x-z plane
            p0 = c + V(np.cos(a0) * r, 0, np.sin(a0) * r)
            p1 = c + V(np.cos(a1) * r, 0, np.sin(a1) * r)
        else:                  # horizontal ring (x-y plane)
            p0 = c + V(np.cos(a0) * r[0], np.sin(a0) * r[1], 0)
            p1 = c + V(np.cos(a1) * r[0], np.sin(a1) * r[1], 0)
        out.append(cap(p0, p1, t, mat, tone, smooth=0))
    return out


def face(hero, look_=0, yaw=0, eyes='open', mouth='rest', blood=0, pale=False, bust=True, tilt=TILT):
    """the hero's head and shoulders in model units, chin near z -10, crown
    near z +12, facing +y"""
    d = HEROES[hero]
    fem, gaunt = d['female'], d.get('gaunt', False)
    skin = 'paleflesh' if pale and d['skin'] != 'skin_pale' else d['skin']
    hcol = d['hcol']
    P = []
    # ---- skull and face
    P.append(ell(V(0, -1, 2), (8.2 if fem else 8.6, 9.3, 10.3), skin, 0.5))              # cranium
    if fem:
        P.append(ell(V(0, 2.6, -3.2), (6.5, 6.4, 6.6), skin, 0.5))                      # face, narrower jaw
        P.append(ell(V(0, 3.8, -8.0), (3.4, 3.6, 2.4), skin, 0.5))                      # small chin
    else:
        P.append(ell(V(0, 2.5, -3.5), (7.2 if not gaunt else 6.6, 6.8, 7.0), skin, 0.5))
        P.append(ell(V(0, 3.6, -8.6), (4.4, 4.2, 2.8), skin, 0.5))
    for s in (-1, 1):
        if gaunt:
            P.append(ell(V(s * 4.8, 5.4, -0.9), (2.0, 1.8, 1.3), skin, 0.5))             # sharp cheekbones
            P.append(ell(V(s * 4.2, 5.6, -3.6), (1.2, 0.6, 1.8), 'shadow', 0.9, smooth=1.6))  # hollow cheeks
        else:
            P.append(ell(V(s * 4.6, 5.6, -1.5), (2.3, 2.2, 1.8), skin, 0.5))
        P.append(ell(V(s * 8.2, 0.0, -0.5), (1.2, 2.0, 3.0), skin, 0.5))                 # ears
    # ---- brows
    shut = eyes == 'shut'
    bz, bt = (2.4, 0.9) if shut else (3.2, 0.0)
    browmat = d.get('bcol', hcol) if not fem else ('blackhair' if hcol != 'blonde' else 'brownhair')
    if hcol == 'silverhair':
        browmat = 'greyhair'
    for s in (-1, 1):
        if fem or d.get('sharp'):
            # thin, arched (sharp: angled up at the outer end)
            arch = 0.9 if d.get('sharp') else 0.5
            P.append(cap(V(s * 1.4, 7.7, bz - bt), V(s * 3.8, 7.6, bz + 0.5 + bt * 0.2), 0.6, browmat, 0.4))
            P.append(cap(V(s * 3.8, 7.6, bz + 0.5 + bt * 0.2), V(s * 5.8, 6.8, bz + arch - 0.6), 0.5, browmat, 0.4))
        else:
            P.append(cap(V(s * 1.2, 7.6, bz - bt), V(s * 5.8, 6.8, bz + bt * 0.5), 1.15, browmat, 0.4))
    # ---- eyes
    for s in (-1, 1):
        ex = s * 3.2
        P.append(sphere(V(ex, 6.3, 0.6), 1.95, 'shadow', 0.4, smooth=0.3))               # socket
        if shut:
            P.append(ell(V(ex, 7.0, 0.5), (2.0, 1.2, 1.0), skin, 0.45, smooth=0.2))
            P.append(cap(V(ex - 1.8, 8.0, 0.7), V(ex + 1.8, 8.0, 0.3), 0.35, 'shadow', 0.4))
        else:
            P.append(ell(V(ex, 7.35, 0.5), (1.8, 1.15, 1.05), 'bone', 0.7, smooth=0))      # white
            iris = 'eyeglow' if eyes == 'glow' else d['eye']
            P.append(sphere(V(ex + look_ * 0.9, 8.2, 0.5), 0.85, iris, 0.4, smooth=0,
                            glow=1.0 if eyes == 'glow' else (0.35 if iris in ('eyeblue', 'eyegrey') else 0)))
            P.append(sphere(V(ex + look_ * 0.9, 8.85, 0.5), 0.35, 'shadow', 0.3, smooth=0))  # pupil
            lash = 0.5 if fem else 0.35
            P.append(cap(V(ex - 1.8, 7.8, 1.4), V(ex + 1.8, 7.8, 1.5 if s > 0 else 1.3), lash, 'shadow', 0.4))
    # ---- nose
    if fem:
        P.append(cap(V(0, 8.0, 1.0), V(0, 9.5, -2.4), 0.8, skin, 0.5, r1=1.2))
    else:
        P.append(cap(V(0, 8.2, 1.2), V(0, 10.0, -2.6), 1.0, skin, 0.5, r1=1.5))
    for s in (-1, 1):
        P.append(sphere(V(s * 0.85, 9.3 if fem else 9.6, -2.9), 0.4, 'shadow', 0.4, smooth=0))
    # ---- mouth
    lips = d.get('lips', 'lips' if fem else 'blood')
    if mouth == 'open':
        P.append(ell(V(0, 7.6, -6.0), (2.4, 1.5, 1.8), 'shadow', 0.2, smooth=0.1))
        P.append(ell(V(0, 7.8, -4.4), (2.4, 0.9, 0.5), lips, 0.4, smooth=0.1))
        P.append(ell(V(0, 7.5, -7.8), (2.2, 0.9, 0.5), lips, 0.4, smooth=0.1))
    elif mouth == 'grin':
        P.append(ell(V(0, 8.0, -5.6), (3.4, 1.0, 0.9), 'tooth', 0.8, smooth=0))
        P.append(cap(V(-3.6, 7.6, -4.6), V(3.6, 7.6, -4.6), 0.5 if fem else 0.45, lips, 0.4))
        P.append(cap(V(-3.2, 7.6, -6.6), V(0, 7.9, -7.0), 0.5 if fem else 0.45, lips, 0.4))
        P.append(cap(V(3.2, 7.6, -6.6), V(0, 7.9, -7.0), 0.5 if fem else 0.45, lips, 0.4))
        for s in (-1, 1):
            P.append(sphere(V(s * 4.4, 6.0, -3.6), 1.4, skin, 0.5, smooth=0.5))
    elif fem:
        P.append(ell(V(0, 8.0, -5.0), (2.3, 0.8, 0.55), lips, 0.45, smooth=0.3))         # upper lip
        P.append(ell(V(0, 7.9, -6.0), (2.0, 0.9, 0.7), lips, 0.5, smooth=0.3))           # fuller lower lip
        P.append(cap(V(-2.2, 8.4, -5.5), V(2.2, 8.4, -5.5), 0.22, 'shadow', 0.4, smooth=0))
    else:
        P.append(cap(V(-2.4, 7.9, -5.6), V(2.4, 7.9, -5.6), 0.55, 'lips', 0.35))
    # ---- neck
    if bust:
        P.append(cap(V(0, -0.5, -8), V(0, -0.5, -18), 4.0 if fem else 4.8, skin, 0.5))

    # ---- hair
    hs = d['hair']
    if hs == 'curls':        # short tight curls hugging the skull
        P.append(ell(V(0, -1.8, 4.0), (8.9, 9.4, 9.6), hcol, 0.5, smooth=0.3))
        for i in range(9):
            a = -0.9 + i * 0.225
            P.append(sphere(V(np.sin(a) * 7.4, 4.6 * np.cos(a) - 0.4, 8.6 - abs(a) * 1.6), 1.6, hcol, 0.5,
                            smooth=0.6))
    elif hs == 'ponytail':   # pulled tight, tied high, the tail falling behind
        P.append(ell(V(0, -1.8, 4.0), (8.8, 9.4, 9.6), hcol, 0.5, smooth=0.3))
        P.append(sphere(V(0, -6.5, 10.5), 2.2, hcol, 0.4))                                # the knot
        P.append(cap(V(0, -8.0, 10.0), V(1.5, -11.5, -2.0), 2.6, hcol, 0.5, r1=1.2))
        for s in (-1, 1):    # loose strands framing the face
            P.append(cap(V(s * 6.6, 3.8, 4.6), V(s * 7.2, 4.6, -3.6), 0.7, hcol, 0.55))
    elif hs == 'pulled':     # dark hair drawn back into a bun
        P.append(ell(V(0, -1.8, 4.0), (8.8, 9.4, 9.6), hcol, 0.5, smooth=0.3))
        P.append(sphere(V(0, -9.0, 4.0), 3.0, hcol, 0.45))
    elif hs == 'shag':       # long, unkempt, past the shoulders
        P.append(ell(V(0, -1.8, 4.0), (9.3, 9.5, 9.8), hcol, 0.5, smooth=0.6))
        for s in (-1, 1):
            P.append(cap(V(s * 7.6, 0.8, 4.0), V(s * 9.2, -0.5, -13.0), 2.4, hcol, 0.5, r1=1.8))
            P.append(cap(V(s * 5.6, 4.6, 7.4), V(s * 7.4, 5.0, 1.0), 1.4, hcol, 0.55))      # fringe
        P.append(cap(V(-1.0, 6.0, 9.0), V(-3.4, 7.2, 4.6), 1.2, hcol, 0.55))
        P.append(ell(V(0, -4.0, -6.0), (9.0, 5.0, 8.0), hcol, 0.45, smooth=0.6))
    elif hs == 'swept':      # long silver hair swept straight back
        P.append(ell(V(0, -2.0, 4.0), (9.0, 9.6, 9.7), hcol, 0.55, smooth=0.4))
        for s in (-1, 1):
            P.append(cap(V(s * 6.8, -1.0, 6.0), V(s * 8.4, -3.5, -14.0), 2.2, hcol, 0.55, r1=1.6))
        P.append(ell(V(0, -5.5, -6.0), (8.6, 4.5, 9.0), hcol, 0.5, smooth=0.6))
    elif hs == 'straight':   # long, straight, parted in the middle
        P.append(ell(V(0, -1.8, 4.0), (8.8, 9.4, 9.6), hcol, 0.5, smooth=0.3))
        for s in (-1, 1):
            P.append(box(V(s * 7.6, -0.6, -6.0), (1.6, 3.6, 10.5), hcol, 0.5, round=1.0))
        P.append(ell(V(0, -4.5, -7.0), (8.8, 4.5, 10.0), hcol, 0.45, smooth=0.6))
        P.append(cap(V(0, 4.0, 9.6), V(0, 6.8, 6.4), 0.3, 'shadow', 0.4))                # the parting

    # ---- beards
    bd = d.get('beard')
    if bd == 'full':
        P.append(ell(V(0, 4.6, -7.6), (7.0, 4.6, 5.4), d['bcol'], 0.4, smooth=0.6))
        P.append(cap(V(-3.2, 8.4, -4.6), V(3.2, 8.4, -4.6), 0.9, d['bcol'], 0.4))
        for s in (-1, 1):
            P.append(ell(V(s * 6.2, 3.2, -3.6), (1.6, 2.2, 3.8), d['bcol'], 0.4, smooth=0.5))  # sideburns
    elif bd == 'thick':
        P.append(ell(V(0, 4.4, -8.6), (7.0, 4.8, 6.4), d['bcol'], 0.45, smooth=0.7))
        P.append(cap(V(-3.4, 8.4, -4.6), V(3.4, 8.4, -4.6), 1.0, d['bcol'], 0.45))
        for s in (-1, 1):
            P.append(ell(V(s * 6.4, 3.0, -3.0), (1.8, 2.4, 4.2), d['bcol'], 0.45, smooth=0.5))

    # ---- headpieces
    cr = d.get('crown')
    if cr == 'browguard':     # gold band across the brow with a round boss
        P.append(cone(V(0, -1.4, 5.2), V(0, -1.4, 7.2), 9.2, 9.0, 'gold', 0.55, round=0.3))
        P.append(sphere(V(0, 8.2, 6.4), 1.6, 'gold', 0.7, smooth=0))
        P.append(sphere(V(0, 9.4, 6.4), 0.7, 'redcloth', 0.9, smooth=0, glow=0.3))
    elif cr == 'headpiece':   # fine gold chains over the crown, a jewel on the brow
        P.append(cone(V(0, -1.4, 6.0), V(0, -1.4, 7.0), 9.2, 9.0, 'gold', 0.6, round=0.2))
        P.append(cap(V(0, 6.6, 9.4), V(0, 8.0, 5.0), 0.35, 'gold', 0.6))
        P.append(ell(V(0, 8.4, 4.6), (1.1, 0.6, 1.5), 'gold', 0.7, smooth=0))
        P.append(sphere(V(0, 8.9, 4.4), 0.55, 'ember', 0.7, smooth=0, glow=0.5))
        for s in (-1, 1):
            P.append(cap(V(s * 6.4, 4.0, 6.4), V(s * 7.6, 2.0, 1.0), 0.3, 'gold', 0.6))
    if d.get('earrings'):
        for s in (-1, 1):
            P += _ring(V(s * 8.4, 1.0, -5.4), 1.9, 0.32, 'gold', 8)

    # ---- shoulders
    ar = d['armour'] if bust else None
    if ar == 'plate':        # heavy silver, gold trim, big pauldrons
        P.append(cone(V(0, -0.5, -10), V(0, -0.5, -17), 6.2, 9.0, 'silver', 0.45, round=0.5))   # gorget
        P.append(cap(V(-6.4, 2.2, -12.0), V(6.4, 2.2, -12.0), 0.7, 'gold', 0.55))
        P.append(ell(V(0, -1, -21), (15, 8.5, 4.8), 'silver', 0.45))
        for s in (-1, 1):
            P.append(ell(V(s * 13.0, -1, -17.0), (6.4, 7.6, 5.0), 'silver', 0.5, smooth=0.3))
            P.append(ell(V(s * 13.4, -1, -19.2), (6.6, 7.8, 3.6), 'silver', 0.42, smooth=0.3))
            P.append(cap(V(s * 7.6, 2.5, -14.4), V(s * 18.0, 2.5, -18.6), 0.6, 'gold', 0.6))
    elif ar == 'redgold':
        P.append(cone(V(0, -0.5, -11), V(0, -0.5, -17), 5.4, 8.4, 'redcloth', 0.55, round=0.5))
        P.append(ell(V(0, -1, -21), (14, 8, 4.6), 'redcloth', 0.55))
        for s in (-1, 1):
            P.append(ell(V(s * 12.0, -1, -17.6), (5.6, 6.8, 4.2), 'gold', 0.5, smooth=0.3))
            P.append(cap(V(s * 7.4, 2.0, -14.8), V(s * 16.0, 2.0, -19.0), 0.55, 'gold', 0.7))
        P.append(sphere(V(0, 5.0, -16.0), 1.4, 'gold', 0.7, smooth=0))
    elif ar == 'leather':
        P.append(ell(V(0, -1, -20), (15, 8, 5.2), 'leather', 0.45))
        P.append(cone(V(0, -0.5, -12), V(0, -0.5, -17), 5.6, 8.6, 'darkcloth', 0.5, round=0.6))  # cowl
        for s in (-1, 1):
            P.append(ell(V(s * 12.0, -1, -18.0), (5.2, 6.6, 4.0), 'leather', 0.4, smooth=0.5))
        P.append(cap(V(-9, 3.6, -16.8), V(7, 3.6, -21), 0.6, 'rope', 0.45))                       # strap
    elif ar == 'angular':    # black and grey plates with sharp points
        P.append(cone(V(0, -0.5, -11), V(0, -0.5, -17), 5.0, 8.0, 'blackmetal', 0.45, round=0.3))
        P.append(ell(V(0, -1, -21), (13.5, 8, 4.4), 'darkcloth', 0.5))
        for s in (-1, 1):
            P.append(tri(V(s * 6.6, 1.0, -15.0), V(s * 18.0, 0.0, -14.0), V(s * 16.0, 1.0, -21.0), 1.0,
                         'blackmetal', 0.5))
            P.append(tri(V(s * 7.0, 1.6, -18.0), V(s * 17.0, 1.0, -17.4), V(s * 14.0, 1.6, -23.0), 0.8,
                         'iron', 0.55))
    elif ar == 'collar':     # dark armour with a high flared collar
        P.append(ell(V(0, -1, -21), (14.5, 8.5, 4.8), 'blackmetal', 0.45))
        for s in (-1, 1):
            P.append(tri(V(s * 5.0, 1.0, -16.0), V(s * 10.4, 0.5, -5.0), V(s * 12.0, -0.5, -17.0), 0.8,
                         'blackmetal', 0.55))
            P.append(ell(V(s * 12.6, -1, -18.0), (5.6, 7.0, 4.2), 'blackmetal', 0.4, smooth=0.3))
        P.append(cap(V(-4.6, 2.2, -15.4), V(4.6, 2.2, -15.4), 0.5, 'silver', 0.5))
    elif ar == 'robes':      # dark robes, gold and bronze rings at the throat
        P.append(ell(V(0, -1, -21), (13.5, 8, 4.8), 'darkcloth', 0.45))
        for i, (z, rr, m) in enumerate(((-12.4, 4.4, 'gold'), (-13.8, 5.4, 'bronze'), (-15.2, 6.4, 'gold'))):
            P += _ring(V(0, -0.5, z), (rr, rr * 0.9), 0.55, m, 12, axis='z')
        P.append(sphere(V(0, 5.4, -16.6), 1.0, 'ember', 0.7, smooth=0, glow=0.4))

    # ---- cuts and smears, worse as life runs out
    spots = [(-4.6, 2.5), (3.4, -2.0), (-1.4, -7.4), (5.2, 3.2), (1.0, 5.0), (-5.8, -2.8),
             (2.6, 0.8), (-2.6, -0.6), (4.4, -6.0), (-4.0, 5.4)]
    for i in range(blood):
        sx, sz = spots[i % len(spots)]
        y = 7.8 - abs(sx) * 0.38
        P.append(ell(V(sx, y, sz), (1.1 + 0.1 * i, 0.6, 1.9), 'blood', 0.35, smooth=0.2))
        if i >= 4:
            P.append(cap(V(sx, y, sz), V(sx + 0.3, y - 0.4, sz - 4.5), 0.55, 'blood', 0.35))
    P = transform(P, rot_z(yaw))
    return transform(P, rot_x(tilt))


EXPR = [dict(), dict(look_=-1, yaw=-14), dict(look_=1, yaw=14), dict(eyes='shut', mouth='open'),
        dict(mouth='grin')]


def small(hero, **ex):
    return transform(face(hero, **ex), t=(0, 0, H * 0.56))


def scale(prims, k):
    out = []
    for pr in prims:
        q = Prim.__new__(Prim)
        q.__dict__.update(pr.__dict__)
        q.k = {n: (v * k if n in ('c', 'a', 'b', 'r', 'r1', 'ra', 'rb', 't', 'h', 'round') else v)
               for n, v in pr.k.items()}
        out.append(q)
    return out


BS = BW / 34.0


def big(hero, **ex):
    return transform(scale(face(hero, **ex), BS), t=(0, 0, BH - 13.0 * BS))


def _job(j):
    name, hero, ex = j
    if name.startswith('HP'):
        img = render(big(hero, **ex), 1, BW, BH, floor=False, exposure=1.25, mood='portrait', ss=3)
    else:
        img = render(small(hero, **ex), 1, W, H, floor=False, exposure=1.35, mood='portrait')
    return name, patch(img, left=0, top=0)


def jobs():
    out = []
    for hero in HEROES:
        for s in range(5):
            for e, ex in enumerate(EXPR):
                out.append(('HF%s%d%d' % (hero, s, e), hero,
                            dict(ex, blood=s * 2 + (s == 4) * 2, pale=s >= 3)))
        out.append(('HF%sD' % hero, hero, dict(eyes='shut', mouth='open', blood=10, pale=True, yaw=18)))
        out.append(('HF%sG' % hero, hero, dict(eyes='glow', mouth='grin')))
        out.append(('HP%s' % hero, hero, dict()))
    return out


def build(procs=None):
    js = jobs()
    procs = procs or os.cpu_count() or 1
    import multiprocessing as mp
    with mp.get_context('fork').Pool(procs) as pool:
        return pool.map(_job, js, chunksize=4)
