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
BW, BH = 96, 116              # hero screen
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


FINE = False      # set while building the big portrait: hair with visible strands


def fine(mat):
    return mat + '_p' if FINE and mat in HAIRS else mat


HAIRS = ('hair', 'greyhair', 'blonde', 'blackhair', 'curlhair', 'brownhair', 'silverhair')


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
    hcol = fine(d['hcol'])
    P = []
    # ---- skull and face
    P.append(ell(V(0, -1, 2), (7.6 if fem else 8.1, 9.3, 10.3), skin, 0.5, smooth=2.0))   # cranium
    if fem:
        P.append(ell(V(0, 2.6, -3.0), (6.1, 6.4, 6.4), skin, 0.5, smooth=2.0))          # face
        for s in (-1, 1):     # a jaw tapering to a small chin
            P.append(cap(V(s * 4.7, 2.0, -3.6), V(s * 1.0, 5.6, -8.3), 1.9, skin, 0.5, r1=1.5, smooth=2.0))
        P.append(ell(V(0, 4.6, -8.2), (2.4, 3.0, 1.9), skin, 0.5, smooth=1.5))          # chin
    else:
        P.append(ell(V(0, 2.5, -3.3), (6.8 if not gaunt else 6.2, 6.8, 6.8), skin, 0.5, smooth=2.0))
        P.append(box(V(0, 3.2, -6.6), (4.4 if not gaunt else 3.8, 3.4, 2.2), skin, 0.5, round=1.6,
                     smooth=2.2))                                                         # square jaw
        P.append(ell(V(0, 4.8, -8.6), (2.9, 2.6, 1.9), skin, 0.5, smooth=1.5))            # chin
    for s in (-1, 1):
        if gaunt:
            P.append(ell(V(s * 4.6, 5.4, -0.9), (2.2, 1.5, 1.0), skin, 0.5, smooth=1.8))   # sharp cheekbones
            P.append(ell(V(s * 4.3, 5.6, -3.6), (1.2, 0.6, 1.8), skin, 0.28, smooth=1.8))  # hollow cheeks
        else:
            P.append(ell(V(s * 4.4, 5.5, -0.9), (2.6, 1.6, 1.2), skin, 0.5, smooth=2.0))
        P.append(ell(V(s * (7.4 if fem else 7.9), 0.0, -0.5), (1.1, 2.0, 2.9), skin, 0.5, smooth=0.8))  # ears
    # ---- brow ridge, brows
    shut = eyes == 'shut'
    fy = -0.3 if fem else 0.0            # a woman's face sits a little flatter
    bz, bt = (2.2, 0.8) if shut else (2.7, 0.0)
    browmat = d.get('bcol', d['hcol']) if not fem else ('blackhair' if d['hcol'] != 'blonde' else 'brownhair')
    if d['hcol'] == 'silverhair':
        browmat = 'greyhair'
    browmat = fine(browmat)
    for s in (-1, 1):
        P.append(cap(V(s * 0.9, 7.7, 1.9), V(s * 5.0, 6.6, 2.0), 0.75 if fem else 0.95, skin, 0.5, smooth=1.2))
        if fem or d.get('sharp'):
            arch = 0.8 if d.get('sharp') else 0.45
            P.append(cap(V(s * 1.2, 8.15, bz - bt), V(s * 3.6, 7.9, bz + 0.45 + bt * 0.2),
                         0.5 if d.get('sharp') else 0.36, browmat, 0.4,
                         smooth=0.2))
            P.append(cap(V(s * 3.6, 7.9, bz + 0.45 + bt * 0.2), V(s * 5.4, 6.9, bz + arch - 0.5), 0.3, browmat,
                         0.4, smooth=0.2))
        else:
            P.append(cap(V(s * 1.0, 8.2, bz - bt), V(s * 3.4, 8.0, bz + 0.3 + bt * 0.3), 0.6, browmat, 0.4,
                         smooth=0.3))
            P.append(cap(V(s * 3.4, 8.0, bz + 0.3 + bt * 0.3), V(s * 5.5, 6.9, bz - 0.2 + bt * 0.5), 0.45,
                         browmat, 0.4, smooth=0.3))
    # ---- eyes: an eyeball half hidden under the upper lid, a lower lid,
    # a lash line, iris and pupil
    for s in (-1, 1):
        ex = s * 3.0
        P.append(ell(V(ex, 6.3, 0.4), (1.9, 1.2, 1.3), skin, 0.36, smooth=0.6))           # soft hollow
        if shut:
            P.append(ell(V(ex, 7.0, 0.35), (1.6, 1.0, 0.95), skin, 0.45, smooth=0.3))
            P.append(cap(V(ex - 1.5, 7.9, 0.2), V(ex + 1.5, 7.9, 0.0), 0.16, 'shadow', 0.4, smooth=0))
            P.append(cap(V(ex - 1.0, 7.9, 1.3), V(ex + 1.0, 7.8, 1.2), 0.22, skin, 0.35, smooth=0.3))  # crease
        else:
            P.append(sphere(V(ex, 6.7, 0.4), 1.2, 'bone', 0.5, smooth=0))                  # eyeball
            iris = 'eyeglow' if eyes == 'glow' else d['eye']
            ix = ex + look_ * 0.55
            P.append(sphere(V(ix, 7.45, 0.35), 0.62, iris, 0.4, smooth=0,
                            glow=1.0 if eyes == 'glow' else (0.25 if iris in ('eyeblue', 'eyegrey') else 0)))
            P.append(sphere(V(ix, 7.78, 0.35), 0.27, 'shadow', 0.3, smooth=0))           # pupil
            P.append(sphere(V(ix - 0.22, 8.02, 0.6), 0.11, 'bone', 0.9, smooth=0, glow=1.0))  # catchlight
            P.append(ell(V(ex, 6.75, 1.4), (1.6, 1.05, 0.55), skin, 0.45, smooth=0.15))      # upper lid
            lash = 0.22 if fem else 0.15
            P.append(cap(V(ex - 1.45, 7.6, 0.95), V(ex + 1.45, 7.6, 1.0), lash, 'shadow', 0.4, smooth=0))
            if fem:          # a little wing of lashes at the outer corner
                P.append(cap(V(ex + s * 1.4, 7.5, 0.95), V(ex + s * 1.95, 7.1, 1.25), 0.16, 'shadow', 0.4,
                             smooth=0))
            P.append(ell(V(ex, 6.95, -0.72), (1.45, 0.95, 0.36), skin, 0.42, smooth=0.2))      # lower lid
            P.append(cap(V(ex - 0.9, 7.3, 1.85), V(ex + 1.1, 7.1, 1.8), 0.16, skin, 0.3, smooth=0.3))  # lid crease
    # ---- nose: bridge, tip, wings, nostrils
    nr = 0.8 if fem else 1.0
    P.append(cap(V(0, 8.15, 1.4), V(0, 9.55 + fy, -1.9), 0.5 * nr, skin, 0.5, r1=0.8 * nr, smooth=1.0))
    P.append(sphere(V(0, 9.5 + fy, -2.3), 0.95 * nr, skin, 0.52, smooth=0.9))
    for s in (-1, 1):
        P.append(ell(V(s * 1.1 * nr, 8.6 + fy, -2.75), (0.75 * nr, 0.7, 0.6), skin, 0.48, smooth=0.8))
        P.append(ell(V(s * 0.55, 9.05 + fy, -3.2), (0.32, 0.3, 0.14), 'shadow', 0.4, smooth=0))
    # ---- philtrum and the creases from nose to mouth
    P.append(cap(V(0, 9.05 + fy, -3.5), V(0, 8.95 + fy, -4.4), 0.32, skin, 0.5, smooth=0.3))
    crease = 0.36 if (gaunt or not fem) else 0.42
    for s in (-1, 1):
        P.append(cap(V(s * 1.8, 8.55 + fy, -2.7), V(s * 2.7, 8.1 + fy, -5.6), 0.22, skin, crease, smooth=0.5))
    # ---- mouth
    lips = d.get('lips', 'lips')
    lt = 0.45 if fem else 0.32
    if mouth == 'open':
        P.append(ell(V(0, 8.4 + fy, -5.5), (1.9, 1.2, 1.4), 'shadow', 0.2, smooth=0.1))
        P.append(ell(V(0, 8.8 + fy, -4.3), (2.0, 0.6, 0.4), lips, lt, smooth=0.2))
        P.append(ell(V(0, 8.6 + fy, -6.8), (1.8, 0.6, 0.45), lips, lt, smooth=0.2))
        P.append(ell(V(0, 8.7 + fy, -4.75), (1.4, 0.3, 0.2), 'tooth', 0.6, smooth=0))
    elif mouth == 'grin':
        P.append(ell(V(0, 8.85 + fy, -5.1), (2.4, 0.55, 0.45), 'tooth', 0.65, smooth=0))
        P.append(cap(V(-2.7, 8.5 + fy, -4.6), V(0, 9.1 + fy, -4.55), 0.32, lips, lt, smooth=0.2))
        P.append(cap(V(2.7, 8.5 + fy, -4.6), V(0, 9.1 + fy, -4.55), 0.32, lips, lt, smooth=0.2))
        P.append(cap(V(-2.6, 8.5 + fy, -4.9), V(0, 8.95 + fy, -5.75), 0.36, lips, lt, smooth=0.2))
        P.append(cap(V(2.6, 8.5 + fy, -4.9), V(0, 8.95 + fy, -5.75), 0.36, lips, lt, smooth=0.2))
        for s in (-1, 1):
            P.append(sphere(V(s * 3.9, 6.9, -3.0), 1.4, skin, 0.5, smooth=0.6))     # cheeks lifted
    else:
        k = 1.15 if fem else 0.85                # fuller lips on the women
        P.append(ell(V(0, 8.85 + fy, -4.85), (1.9, 0.5 * k, 0.36 * k), lips, lt, smooth=0.25))  # upper lip
        for s in (-1, 1):
            P.append(sphere(V(s * 0.45, 8.95 + fy, -4.65), 0.3 * k, lips, lt, smooth=0.25))     # cupid's bow
            P.append(sphere(V(s * 2.05, 8.35 + fy, -5.2), 0.26, skin, 0.33, smooth=0.4))       # corners
        P.append(ell(V(0, 8.7 + fy, -5.6), (1.6, 0.62 * k, 0.45 * k), lips, lt + 0.05, smooth=0.25))  # lower lip
        P.append(cap(V(-2.0, 8.95 + fy, -5.18), V(2.0, 8.95 + fy, -5.18), 0.1, 'shadow', 0.4, smooth=0))
        P.append(ell(V(0, 8.6 + fy, -6.6), (1.2, 0.5, 0.35), skin, 0.38, smooth=0.6))     # shade under the lip
    # ---- neck
    if bust:
        P.append(cap(V(0, -0.5, -8), V(0, -0.5, -18), 4.0 if fem else 4.8, skin, 0.5))

    # ---- hair
    hs = d['hair']
    if hs != 'curls':        # an uneven hairline instead of a cap's edge
        for i in range(11):
            a = -1.15 + i * 0.23
            P.append(sphere(V(np.sin(a) * 7.0, np.cos(a) * 6.2 - 1.2, 9.0 - abs(a) * 2.2 + 0.4 * ((i * 5) % 3)),
                            1.4, hcol, 0.5, smooth=0.8))
    if hs == 'curls':        # short tight curls hugging the skull
        P.append(ell(V(0, -1.8, 4.0), (8.9, 9.4, 9.6), hcol, 0.5, smooth=0.3))
        for i in range(9):
            a = -0.9 + i * 0.225
            P.append(sphere(V(np.sin(a) * 7.4, 4.6 * np.cos(a) - 0.4, 8.6 - abs(a) * 1.6), 1.6, hcol, 0.5,
                            smooth=0.6))
    elif hs == 'ponytail':   # pulled tight, tied high, the tail falling behind
        P.append(ell(V(0, -1.8, 4.0), (8.8, 9.4, 9.6), hcol, 0.5, smooth=0.3))
        P.append(ell(V(0, -1.5, 13.5), (5.2, 6.4, 5.0), hcol, 0.55, smooth=1.0))           # swept-up crest
        P.append(cap(V(0, -3.0, 16.0), V(0, -6.5, 20.0), 3.0, hcol, 0.5, r1=1.6))        # tied high
        P.append(cap(V(0, -6.5, 20.0), V(2.5, -11.5, -4.0), 2.0, hcol, 0.5, r1=1.0))     # the tail falls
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

    if FINE and hs in ('shag', 'swept', 'straight', 'ponytail'):
        rng = np.random.default_rng(len(hero) * 7 + ord(hero[0]) + int(hero[1]) * 31)
        n = {'shag': 22, 'swept': 16, 'straight': 18, 'ponytail': 6}[hs]
        for i in range(n):
            s = -1 if i % 2 else 1
            if hs == 'ponytail':     # wisps by the temples
                a = V(s * (6.2 + rng.random()), 4.0 + rng.random(), 5.0 + rng.random() * 2)
                b = a + V(s * rng.random() * 0.8, 0.5, -5 - rng.random() * 3)
            elif hs == 'swept':
                a = V(s * rng.uniform(1, 7), rng.uniform(-1, 4), rng.uniform(9, 12))
                b = V(s * rng.uniform(7, 9.5), rng.uniform(-5, -2), rng.uniform(-6, 2))
            else:
                a = V(s * rng.uniform(3, 7.5), rng.uniform(0.5, 4.5), rng.uniform(4, 10))
                b = V(s * rng.uniform(7.5, 10), rng.uniform(-1.5, 2.5), rng.uniform(-16, -8))
            m = (a + b) / 2 + V(s * rng.uniform(0.3, 1.2), rng.uniform(-0.3, 0.6), 0)
            P.append(cap(a, m, rng.uniform(0.35, 0.6), hcol, rng.uniform(0.4, 0.6), smooth=0.3))
            P.append(cap(m, b, rng.uniform(0.3, 0.5), hcol, rng.uniform(0.4, 0.6), smooth=0.3))

    # ---- beards
    bd = d.get('beard')
    if bd == 'full':
        P.append(ell(V(0, 4.4, -7.4), (6.6, 4.9, 4.2), fine(d['bcol']), 0.4, smooth=0.6))
        for s in (-1, 1):
            P.append(cap(V(s * 0.2, 9.4, -4.05), V(s * 2.9, 8.5, -5.3), 0.55, fine(d['bcol']), 0.4))
        for s in (-1, 1):
            P.append(ell(V(s * 6.2, 3.2, -3.6), (1.6, 2.2, 3.8), fine(d['bcol']), 0.4, smooth=0.5))  # sideburns
    elif bd == 'thick':
        P.append(ell(V(0, 4.4, -8.6), (7.0, 4.8, 6.4), fine(d['bcol']), 0.45, smooth=0.7))
        P.append(cone(V(0, 5.6, -11.0), V(0, 4.2, -19.0), 5.2, 2.4, fine(d['bcol']), 0.42, round=1.0))  # long
        for s in (-1, 1):
            P.append(cap(V(s * 0.2, 9.45, -4.0), V(s * 3.1, 8.5, -5.6), 0.65, fine(d['bcol']), 0.45))
        for s in (-1, 1):
            P.append(ell(V(s * 6.4, 3.0, -3.0), (1.8, 2.4, 4.2), fine(d['bcol']), 0.45, smooth=0.5))

    # ---- headpieces
    cr = d.get('crown')
    if cr == 'browguard':     # gold band across the brow with a round boss
        P.append(cone(V(0, -1.4, 5.2), V(0, -1.4, 7.2), 9.2, 9.0, 'gold', 0.55, round=0.3))
        P.append(sphere(V(0, 8.2, 6.4), 1.6, 'gold', 0.7, smooth=0))
        P.append(sphere(V(0, 9.4, 6.4), 0.7, 'redcloth', 0.9, smooth=0, glow=0.3))
    elif cr == 'headpiece':   # fine gold chains over the crown, a jewel on the brow
        P.append(cone(V(0, -1.4, 6.0), V(0, -1.4, 7.0), 9.2, 9.0, 'gold', 0.6, round=0.2))
        P.append(cap(V(0, 4.0, 13.0), V(0, 7.6, 7.6), 0.9, 'gold', 0.6, r1=0.6, smooth=0))
        P.append(ell(V(0, 8.0, 6.4), (1.2, 0.7, 2.2), 'gold', 0.7, smooth=0))
        P.append(sphere(V(0, 8.6, 6.0), 0.7, 'ember', 0.7, smooth=0, glow=0.5))
        P.append(cap(V(0, 8.3, 4.2), V(0, 8.5, 3.6), 0.45, 'gold', 0.7, smooth=0))
        for s in (-1, 1):
            P.append(cap(V(s * 6.4, 4.0, 6.4), V(s * 7.6, 2.0, 1.0), 0.3, 'gold', 0.6))
    if d.get('earrings'):
        for s in (-1, 1):
            P += _ring(V(s * 7.9, 1.6, -6.0), 2.3, 0.28, 'gold', 10)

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
        P.append(cone(V(0, -0.5, -15.6), V(0, -0.5, -20.0), 7.0, 12.0, 'gold', 0.5, round=0.3))  # broad collar
        P.append(cone(V(0, -0.5, -17.4), V(0, -0.5, -18.4), 9.6, 10.6, 'bronze', 0.45, round=0.2))
        P.append(sphere(V(0, 6.6, -18.0), 1.2, 'ember', 0.7, smooth=0, glow=0.4))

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
        q.smooth = pr.smooth * k
        out.append(q)
    return out


BS = BW / 29.0


def big(hero, **ex):
    global FINE
    FINE = True
    try:
        P = face(hero, **ex)
    finally:
        FINE = False
    return transform(scale(P, BS), t=(0, 0, BH - 15.5 * BS))


def paint(rgba, hero):
    """finish a raw render like a dark oil portrait: a black ground with a
    faint warm glow behind the sitter, soft focus, deep shadows, fine grain"""
    from . import pal
    h, w = rgba.shape[:2]
    col, a = rgba[..., :3], rgba[..., 3:]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    glow = np.exp(-(((xx - w * 0.38) / (w * 0.42)) ** 2 + ((yy - h * 0.32) / (h * 0.38)) ** 2))
    bg = np.array([5.0, 4, 4])[None, None] + glow[..., None] * np.array([34.0, 24, 16])[None, None]
    img = col * a + bg * (1 - a)
    # soft focus: a quarter of a 3x3 blur over the render
    pad = np.pad(img, ((1, 1), (1, 1), (0, 0)), mode='edge')
    blur = sum(pad[dy:dy + h, dx:dx + w] for dy in range(3) for dx in range(3)) / 9
    img = img * 0.72 + blur * 0.28
    # deep, warm shadows and a gentle S-curve
    lum = img.mean(-1, keepdims=True) / 255
    img = img * (0.92 + 0.16 * lum) * np.array([1.03, 1.0, 0.95])
    t = np.clip(img / 255 * {'W0': 1.5, 'E1': 1.2}.get(hero, 1.12), 0, 1)
    img = 255 * (t * t * (3 - 2 * t) * 0.4 + t * 0.6)        # mild S-curve: blacks stay black
    # vignette and grain
    v = np.clip(1 - 0.55 * (((xx - w / 2) / (w * 0.7)) ** 2 + ((yy - h * 0.45) / (h * 0.75)) ** 2), 0.3, 1)
    img = img * v[..., None]
    rng = np.random.default_rng(sum(map(ord, hero)))
    img = img + rng.normal(0, 0.6, (h, w, 1))
    return diffuse(np.clip(img, 0, 255))


def diffuse(img):
    """Floyd-Steinberg error diffusion to the game palette: smooth skin
    gradients without the ordered dither's grid"""
    from . import pal
    P = pal.PAL.astype(np.float64)
    a = img.astype(np.float64).copy()
    h, w = a.shape[:2]
    out = np.zeros((h, w), np.int32)
    for y in range(h):
        row = a[y]
        for x in range(w):
            c = row[x]
            dd = ((P - c) ** 2).sum(-1)
            i = int(dd.argmin())
            out[y, x] = i
            e = c - P[i]
            if x + 1 < w:
                row[x + 1] += e * 7 / 16
            if y + 1 < h:
                if x > 0:
                    a[y + 1, x - 1] += e * 3 / 16
                a[y + 1, x] += e * 5 / 16
                if x + 1 < w:
                    a[y + 1, x + 1] += e * 1 / 16
    return out


def _job(j):
    name, hero, ex = j
    from . import heroart
    if heroart.have(hero):       # a picture of this hero in wad/heroes/ wins
        if name.startswith('HP'):
            img = heroart.big(hero, BW, BH)
        else:
            tail = name[4:]
            img = heroart.small(hero, W, H, stage=int(tail[0]) if tail[0].isdigit() else 0,
                                expr=int(tail[1]) if len(tail) > 1 else 0, dead=tail == 'D', god=tail == 'G')
        return name, patch(img, left=0, top=0)
    if name.startswith('HP'):
        img = paint(render(big(hero, **ex), 1, BW, BH, floor=False, exposure=1.0, mood='portrait', ss=4,
                           raw=True), hero)
    else:
        img = render(small(hero, **ex), 1, W, H, floor=False, exposure=1.35, mood='portrait_small')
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
