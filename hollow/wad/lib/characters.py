"""The three player classes as seen by others (co-op, deathmatch, the
class screen): rendered from 8 angles like the monsters.

  PLAY  Warden       mail and plate, fur mantle, round shield, bearded axe
  CLER  Hexblade     leather and a dark hooded cloak, heavy crossbow
  MAGE  Emberwright  long ember-red robe, grey beard, star-stone staff
"""
import math
import numpy as np
from .render3d import sphere, ell, cap, box, disc, tri, cone, look, transform, rot_x, rot_y, rot_z
from .anatomy import (V, unit, Body, walk_pose, limb, hand, foot, torso, blood_pool, fall,
                      icify, chunks)
from . import monsters


def _pose(action, phase, base):
    pose = dict(base)
    if action == 'walk':
        pose.update(walk_pose(phase, 30, 8, 22))
        for k in ('larm', 'rarm', 'lelbow', 'relbow', 'larmout', 'rarmout'):
            if k in base and k not in ('larm', 'rarm'):
                pose[k] = base[k]
    elif action == 'attack':
        pose.update(rarm=-120 + phase * 150, relbow=30 - phase * 20, twist=-15 + phase * 30,
                    lean=4 + phase * 10)
    elif action == 'pain':
        pose.update(lean=-12, headtilt=18, larm=10, rarm=15)
    elif action in ('death', 'gib'):
        pose.update(lean=-10, larm=-50, rarm=-60, headtilt=20)
    return pose


def head(J, skin, hair=None, beard=None, helm=None):
    Rh, h = J['Rh'], J['head']
    P = [ell(h, (3.6, 4.2, 4.6), skin, 0.5, R=Rh)]
    P.append(ell(h + Rh @ V(0, 2.6, -2.6), (2.6, 2.2, 2.2), skin, 0.5, R=Rh))       # jaw
    P.append(ell(h + Rh @ V(0, 4.2, -0.2), (0.8, 1.0, 1.4), skin, 0.5, R=Rh))       # nose
    for s in (-1, 1):
        P.append(sphere(h + Rh @ V(s * 1.5, 3.6, 0.8), 0.6, 'shadow', 0.5, smooth=0))
    if hair:
        P.append(ell(h + Rh @ V(0, -0.8, 1.2), (4.0, 4.4, 4.2), hair, 0.5, R=Rh))
    if beard:
        P.append(ell(h + Rh @ V(0, 2.8, -3.6), (3.0, 2.2, 3.0), beard, 0.5, R=Rh))
    if helm:
        P.append(ell(h + Rh @ V(0, -0.3, 1.8), (4.4, 4.9, 3.8), helm, 0.5, R=Rh, smooth=0))
        P.append(box(h + Rh @ V(0, 4.6, 0.4), (0.5, 0.4, 2.0), helm, 0.5, R=Rh))
        P.append(disc(h + Rh @ V(0, -0.2, 0.6), Rh @ V(0, 0, 1), 4.8, 0.5, 'leather', 0.45))
    return P


def arms_legs(J, b, sleeve, legmat, bootmat, glove, skin, sleeve_r=1.0):
    P = []
    for sd in 'lr':
        P += limb(J[sd + 'sh'], J[sd + 'el'], b.limb * sleeve_r, b.limb * 0.85 * sleeve_r, sleeve, 0.5,
                  bulge=1.15)
        P += limb(J[sd + 'el'], J[sd + 'hand'], b.limb * 0.85 * sleeve_r, b.limb * 0.7 * sleeve_r, glove,
                  0.5, bulge=1.1)
        P += hand(J[sd + 'hand'], J[sd + 'el'], 1.7, glove if glove != sleeve else skin, 0.5, curl=0.9)
        P += limb(J[sd + 'hipj'], J[sd + 'knee'], b.legr, b.legr * 0.8, legmat, 0.5, bulge=1.2)
        P += limb(J[sd + 'knee'], J[sd + 'foot'], b.legr * 0.85, b.legr * 0.7, bootmat, 0.5, bulge=1.1)
        P += foot(J[sd + 'foot'], 2.7, bootmat, 0.45)
    return P


def finish(P, action, phase, seed):
    if action == 'death':
        return fall(P, phase, back=True, sideways=0.3) + blood_pool(phase, 16, (0, -20))
    if action == 'gib':
        k = min(1, phase * 1.3)
        if phase < 0.2:
            return fall(P, phase * 2, back=True) + chunks(['blood', 'flesh'], 6, phase, seed=seed, size=3)
        return (chunks(['blood', 'flesh', 'bone', 'leather'], 14, k, seed=seed, size=3.2, spread=22) +
                blood_pool(0.5 + phase * 0.5, 20, (0, 0)))
    return P


def warden(action, phase):
    b = Body(hip=31, torso=23, shoulder=10.5, hipw=5, head=5, uarm=13, farm=12, thigh=16,
             shin=15, limb=3.0, legr=3.4)
    J = b.joints(_pose(action, phase, dict(lean=4, larm=-30, lelbow=70, larmout=25, rarm=-10,
                                             relbow=40, rarmout=12)))
    R = J['R']
    P = torso(J, b, 'mail', 0.5, chest=1.1)
    P.append(ell(J['neck'] + R @ V(0, 1.2, -7), (8.0, 5.6, 7.5), 'steel', 0.45, R=R, smooth=0.5))
    P.append(cone(J['hip'] + V(0, 0, 3), J['hip'] + V(0, 0.4, -11), 7.2, 8.6, 'mail', 0.5, round=0.4))
    P.append(box(J['hip'] + R @ V(0, 7.0, -2), (4.0, 0.5, 9), 'darkcloth', 0.5, R=R, round=0.2))
    P.append(disc(J['hip'] + R @ V(0, 0, 2.5), R @ V(0, 0, 1), 7.6, 1.1, 'leather', 0.5))
    P.append(ell(J['neck'] + R @ V(0, -1, 0), (10.5, 6.5, 3.2), 'fur', 0.5, R=R))      # mantle
    for sd in 'lr':
        P.append(ell(J[sd + 'sh'] + V(0, 0, 1.0), (4.2, 4.4, 2.8), 'steel', 0.45, smooth=0))
    P += head(J, 'flesh', beard='fur', helm='iron')
    P += arms_legs(J, b, 'mail', 'leather', 'leather', 'leather', 'flesh')
    # bearded axe in the right hand
    d = unit(J['rhand'] - J['rel'])
    up = d if action == 'attack' else unit(V(0.1, 0.5, 1))
    g = J['rhand'] + d * 1.5
    P.append(cap(g - up * 6, g + up * 26, 1.1, 'wood', 0.5))
    b2 = unit(np.cross(up, V(1, 0, 0)) + V(0, 0.01, 0))
    top = g + up * 24
    P.append(tri(top, top + b2 * 9 + up * 3, top + b2 * 8 - up * 7, 0.5, 'steel', 0.5))
    P.append(tri(top, top + b2 * 8 - up * 7, top - up * 4, 0.6, 'iron', 0.5))
    # round shield on the left forearm
    sc = (J['lel'] + J['lhand']) / 2 + V(-1.5, 2.5, 0)
    P.append(disc(sc, V(-0.2, 1, 0.1), 10, 0.9, 'wood', 0.5, seed=5))
    P.append(disc(sc - V(0, 0.2, 0), V(-0.2, 1, 0.1), 10.6, 0.6, 'iron', 0.45))
    P.append(sphere(sc + V(0, 0.8, 0), 2.4, 'iron', 0.55))
    return finish(P, action, phase, 3)


def hexblade(action, phase):
    b = Body(hip=31, torso=22, shoulder=9.5, hipw=4.5, head=5, uarm=13, farm=12, thigh=16,
             shin=15, limb=2.6, legr=3.0)
    base = dict(lean=8, larm=-60, lelbow=40, larmout=12, rarm=-40, relbow=50, rarmout=8)
    pose = _pose(action, phase, base)
    if action == 'attack':
        pose.update(larm=-85, rarm=-75, lelbow=10, relbow=25, lean=6)
    J = b.joints(pose)
    R = J['R']
    P = torso(J, b, 'leather', 0.5)
    P.append(box(J['neck'] + R @ V(0, 4.8, -9), (5.5, 0.6, 7), 'leather', 0.4, R=R, round=0.5))
    for i in range(3):     # buckled straps across the jerkin
        P.append(box(J['neck'] + R @ V(0, 5.4, -4 - i * 4), (6, 0.4, 0.6), 'darkcloth', 0.5, R=R))
    # dark cloak from the shoulders, hood up
    P.append(cone(J['neck'] + R @ V(0, -3.8, -1), J['hip'] + V(0, -6.5, -14), 7.5, 9.5, 'darkcloth',
                  0.5, seed=4, round=0.5))
    Rh, h = J['Rh'], J['head']
    P += head(J, 'flesh')
    P.append(ell(h + Rh @ V(0, -0.8, 0.8), (5.0, 5.4, 5.8), 'darkcloth', 0.5, R=Rh))
    P.append(ell(h + Rh @ V(0, 3.6, -0.3), (3.0, 1.8, 3.6), 'shadow', 0.5, R=Rh, smooth=0))
    P.append(ell(h + Rh @ V(0, 3.3, -2.6), (2.8, 1.8, 1.8), 'darkcloth', 0.45, R=Rh, smooth=0))  # mask
    for s in (-1, 1):
        P.append(sphere(h + Rh @ V(s * 1.3, 4.1, 0.6), 0.45, 'paleflesh', 0.6, smooth=0))
    P += arms_legs(J, b, 'leather', 'darkcloth', 'leather', 'leather', 'flesh')
    for sd in 'lr':      # knives in the boots
        P.append(cap(J[sd + 'foot'] + V(0, 0, 4), J[sd + 'foot'] + V(0, -0.5, 9), 0.6, 'iron', 0.5))
    # crossbow held in both hands
    f = unit(V(0.0, 1, 0.1 if action == 'attack' else -0.25))
    c = (J['lhand'] + J['rhand']) / 2 + V(0, 4, 2)
    side = unit(np.cross(f, V(0, 0, 1)))
    P.append(box(c, (1.4, 9, 1.6), 'wood', 0.5, R=np.stack([side, f, np.cross(side, f)], 1), round=0.5))
    for s in (-1, 1):
        P.append(cap(c + f * 8, c + f * 6 + side * s * 9, 0.8, 'steel', 0.5, r1=0.5))
    return finish(P, action, phase, 5)


def emberwright(action, phase):
    b = Body(hip=32, torso=22, shoulder=9, hipw=4.5, head=5, uarm=13, farm=12, thigh=16,
             shin=15, limb=2.6, legr=2.8)
    base = dict(lean=3, larm=-10, lelbow=40, larmout=10, rarm=-20, relbow=60, rarmout=14, lleg=0,
                rleg=0)
    pose = _pose(action, phase, base)
    if action == 'attack':
        pose.update(larm=-80 - phase * 20, lelbow=15, rarm=-40, relbow=60)
    J = b.joints(pose)
    R = J['R']
    rb = 'redcloth'
    P = torso(J, b, rb, 0.5)
    # long robe to the ankles with a gold hem and a black sash
    legmid = (J['lknee'] + J['rknee']) / 2
    P.append(cone(V(legmid[0], legmid[1] * 0.4, 1.0), J['hip'] + R @ V(0, 0, 6), 10.5, 7.0, rb, 0.5,
                  seed=3, round=0.6))
    P.append(disc(V(legmid[0], legmid[1] * 0.4, 1.4), V(0, 0, 1), 10.8, 0.6, 'gold', 0.5))
    P.append(disc(J['hip'] + R @ V(0, 0, 3), R @ V(0, 0, 1), 7.6, 1.2, 'darkcloth', 0.5))
    P.append(box(J['neck'] + R @ V(0, 5.5, -8), (1.0, 0.4, 7), 'gold', 0.5, R=R))
    P.append(cone(J['neck'] + R @ V(0, -2.5, 1), J['neck'] + R @ V(0, -4.5, -6), 5, 3, rb, 0.45))  # hood down
    P += head(J, 'flesh', hair='ashcloth', beard='ashcloth')
    P += arms_legs(J, b, rb, rb, 'leather', rb, 'flesh', sleeve_r=1.35)
    # staff with a glowing star-stone
    d = unit(J['rhand'] - J['rel'])
    up = unit(V(0.05, 0.25, 1))
    g = J['rhand'] + d * 1.6
    P.append(cap(g - up * 26, g + up * 22, 1.0, 'wood', 0.5))
    P.append(sphere(g + up * 24, 2.2, 'eyeblue', 0.6, glow=1.0, smooth=0))
    for s in (-1, 1):
        P.append(cap(g + up * 21, g + up * 26 + V(s * 2, 0, 0), 0.5, 'iron', 0.5))
    if action == 'attack':
        c = J['lhand'] + unit(J['lhand'] - J['lel']) * 3
        P.append(sphere(c, 2.5 + phase * 2, 'ember', 0.6, glow=1.0, smooth=0))
    return finish(P, action, phase, 7)


def _seq(letters, action):
    return monsters._seq(letters, action)


TABLE = {
    'PLAY': (warden, 72, {**_seq('ABCD', 'walk'), 'E': ('attack', 0), 'F': ('attack', 1),
                          'G': ('pain', 0), **_seq('HIJKLMNQ', 'death'),
                          **_seq('OPRSTUVW', 'gib'), 'X': ('ice', 0)}),
    'CLER': (hexblade, 72, {**_seq('ABCD', 'walk'), **_seq('EFG', 'attack'), 'H': ('pain', 0),
                            **_seq('IJKLMNOPQ', 'death'), **_seq('RSTUVWXYZ[', 'gib'),
                            '\\': ('ice', 0)}),
    'MAGE': (emberwright, 72, {**_seq('ABCD', 'walk'), 'E': ('attack', 0), 'F': ('attack', 1),
                               'G': ('pain', 0), **_seq('HIJKLMNQ', 'death'),
                               **_seq('OPRSTUVWX', 'gib'), 'Y': ('ice', 0)}),
}


def build(procs=None):
    return monsters.build(table=TABLE, procs=procs)


def names():
    return set(TABLE)
