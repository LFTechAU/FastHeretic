"""The three player classes as seen by others (co-op, deathmatch, the
class screen): rendered from 8 angles like the monsters. Each class has two
heroes (lib/portraits.py), a man (hero 0) and a woman (hero 1), with the
portrait's own head on the body:

  PLAY / PLYW  Warden       Garrow: silver plate, fur mantle; Elswyth: red and
                            gold; both with a round shield and bearded axe
  CLER / CLEW  Hexblade     Rook: leathers, dark cloak; Wren: black angular
                            plates, dark cloak; both with a crossbow
  MAGE / MAGW  Emberwright  Morwen: dark robe and high collar; Ysolde: ember-red
                            robe and gold rings; both with a star-stone staff
r_things.c draws the woman's sprite for a player whose hero is 1.
"""
import math
import numpy as np
from .render3d import sphere, ell, cap, box, disc, tri, cone, look, transform, rot_x, rot_y, rot_z
from .anatomy import (V, unit, Body, walk_pose, limb, hand, foot, torso, blood_pool, fall,
                      icify, chunks)
from . import monsters, portraits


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


# expression for the status-bar portraits (lib/portraits.py); empty = normal.
#   yaw: head turn in degrees (+ = to the model's left)   eyes: open|shut|glow
#   mouth: rest|open|grin   blood: 0..n smears   pale: True
FACE = {}


def head(J, skin='skin', hair=None, beard=None, helm=None, hood=False):
    """a human head: skull, brow, eye sockets with eyes, nose, cheekbones,
    lips, jaw and chin, ears, neck; optional hair, beard and helm"""
    Rh, h = J['Rh'], J['head']
    if FACE.get('yaw'):
        Rh = rot_z(FACE['yaw']) @ Rh
    if FACE.get('pale') and skin == 'skin':
        skin = 'paleflesh'
    FACE['_h'], FACE['_Rh'] = h, Rh
    P = [ell(h + Rh @ V(0, -0.3, 0.6), (3.5, 4.1, 4.3), skin, 0.5, R=Rh)]          # cranium
    P.append(ell(h + Rh @ V(0, 1.4, -1.6), (3.0, 2.8, 2.6), skin, 0.5, R=Rh))      # face mass
    P.append(ell(h + Rh @ V(0, 2.0, -3.4), (2.0, 2.0, 1.3), skin, 0.5, R=Rh))      # chin and jaw
    P.append(cap(h + Rh @ V(-2.6, 1.2, -2.4), h + Rh @ V(0, 2.9, -4.1), 0.9, skin, 0.5))
    P.append(cap(h + Rh @ V(2.6, 1.2, -2.4), h + Rh @ V(0, 2.9, -4.1), 0.9, skin, 0.5))
    P.append(cap(h + Rh @ V(-2.3, 3.4, 1.0), h + Rh @ V(2.3, 3.4, 1.0), 0.75, skin, 0.5))   # brow
    P.append(cap(h + Rh @ V(0, 3.6, 0.6), h + Rh @ V(0, 4.4, -1.1), 0.55, skin, 0.5, r1=0.75))  # nose
    eyes = FACE.get('eyes', 'open')
    for s in (-1, 1):
        P.append(sphere(h + Rh @ V(s * 1.25, 3.0, 0.15), 0.72, 'shadow', 0.5, smooth=0.25))   # socket
        if eyes == 'shut':      # screwed shut: lids and a crease
            P.append(ell(h + Rh @ V(s * 1.25, 3.3, 0.2), (0.75, 0.45, 0.4), skin, 0.45, R=Rh, smooth=0.2))
            P.append(cap(h + Rh @ V(s * 0.6, 3.75, 0.35), h + Rh @ V(s * 1.9, 3.6, 0.05), 0.12, 'shadow', 0.5))
        else:
            P.append(sphere(h + Rh @ V(s * 1.25, 3.35, 0.15), 0.38, 'bone', 0.7, smooth=0))       # eye
            if eyes == 'glow':
                P.append(sphere(h + Rh @ V(s * 1.25, 3.62, 0.15), 0.26, 'eyeglow', 0.6, glow=1.0, smooth=0))
            else:
                P.append(sphere(h + Rh @ V(s * 1.25, 3.62, 0.15), 0.18, 'shadow', 0.5, smooth=0))     # iris
        P.append(ell(h + Rh @ V(s * 2.2, 2.4, -0.6), (0.9, 1.1, 0.8), skin, 0.5, R=Rh))      # cheekbone
        P.append(ell(h + Rh @ V(s * 3.4, 0.0, -0.3), (0.5, 1.0, 1.4), skin, 0.5, R=Rh))      # ear
    mouth = FACE.get('mouth', 'rest')
    if mouth == 'open':       # a shout or a gasp of pain
        P.append(ell(h + Rh @ V(0, 3.35, -2.45), (1.0, 0.5, 0.75), 'shadow', 0.3, R=Rh, smooth=0.1))
        P.append(ell(h + Rh @ V(0, 3.4, -1.85), (1.1, 0.4, 0.22), 'blood', 0.35, R=Rh, smooth=0.2))
        P.append(ell(h + Rh @ V(0, 3.4, -3.05), (1.0, 0.4, 0.22), 'blood', 0.35, R=Rh, smooth=0.2))
    elif mouth == 'grin':     # a wide grin showing teeth
        P.append(ell(h + Rh @ V(0, 3.45, -2.25), (1.45, 0.4, 0.3), 'tooth', 0.7, R=Rh, smooth=0.1))
        for s in (-1, 1):
            P.append(cap(h + Rh @ V(s * 0.2, 3.5, -2.55), h + Rh @ V(s * 1.6, 3.2, -1.9), 0.2, 'blood', 0.35))
            P.append(sphere(h + Rh @ V(s * 1.7, 3.0, -1.6), 0.45, skin, 0.5, smooth=0.3))   # cheeks up
    else:
        P.append(ell(h + Rh @ V(0, 3.4, -2.3), (1.1, 0.45, 0.32), 'blood', 0.35, R=Rh, smooth=0.3))  # lips
    for i in range(FACE.get('blood', 0)):       # cuts and smears, worse as life runs out
        sx, sz = [(-1.8, 1.5), (1.2, -0.8), (-0.6, -2.9), (2.0, 1.8), (0.3, 2.4), (-2.3, -1.2),
                  (1.0, 0.6), (-1.2, 0.3)][i % 8]
        P.append(ell(h + Rh @ V(sx, 3.2 - abs(sx) * 0.35, sz), (0.5 + i * 0.05, 0.25, 0.8),
                     'blood', 0.3, R=Rh, smooth=0.2))
    if hair and not helm and not hood:
        P.append(ell(h + Rh @ V(0, -1.4, 1.6), (3.75, 3.9, 3.6), hair, 0.5, R=Rh, smooth=0.4))
        P.append(ell(h + Rh @ V(0, -2.6, -1.2), (3.3, 1.6, 3.0), hair, 0.5, R=Rh, smooth=0.6))
    if beard:
        P.append(ell(h + Rh @ V(0, 2.3, -3.6), (2.6, 1.9, 2.4), beard, 0.5, R=Rh, smooth=0.5))
        for s in (-1, 1):
            P.append(ell(h + Rh @ V(s * 2.4, 1.6, -2.2), (0.8, 1.4, 1.8), beard, 0.5, R=Rh, smooth=0.5))
        P.append(cap(h + Rh @ V(-1.4, 3.5, -1.8), h + Rh @ V(1.4, 3.5, -1.8), 0.45, beard, 0.5))  # moustache
    if helm:
        P.append(ell(h + Rh @ V(0, -1.0, 2.2), (4.1, 4.3, 3.4), helm, 0.5, R=Rh, smooth=0))
        P.append(box(h + Rh @ V(0, 4.15, 0.6), (0.45, 0.35, 1.9), helm, 0.5, R=Rh))      # nasal
        P.append(disc(h + Rh @ V(0, -0.2, 0.4), Rh @ V(0, 0, 1), 4.4, 0.45, 'leather', 0.45))
        P.append(cone(h + Rh @ V(0, -2.2, 0.2), h + Rh @ V(0, -2.2, -4.5), 3.4, 4.2, 'mail', 0.5,
                      round=0.3))                                                       # aventail
    return P


def hero_head(J, hero):
    """the hero's portrait head (lib/portraits.py), scaled onto the body"""
    Rh, h = J['Rh'], J['head']
    if FACE.get('yaw'):
        Rh = rot_z(FACE['yaw']) @ Rh
    k = 0.44
    P = portraits.scale(portraits.face(hero, bust=False, tilt=0), k)
    return transform(P, Rh, t=h + Rh @ (V(0, -0.3, 0.6) - k * V(0, -1, 2)))


def hero_skin(hero):
    return portraits.HEROES[hero]['skin']


def human_limbs(J, b, skin, sleeve=None, glove=None, pants=None, boots=None, sleeve_r=1.0,
                bare_forearm=False, hands=('relaxed', 'relaxed')):
    """arms and legs with muscle shape, real hands and boots"""
    from .anatomy import human_hand
    P = []
    for i, sd in enumerate('lr'):
        sh, el, hd = J[sd + 'sh'], J[sd + 'el'], J[sd + 'hand']
        sm = sleeve or skin
        P.append(sphere(sh, b.limb * 1.25 * sleeve_r, sm, 0.5))                    # deltoid
        P += limb(sh, el, b.limb * 1.05 * sleeve_r, b.limb * 0.8 * sleeve_r, sm, 0.5, bulge=1.25)
        fm = skin if bare_forearm else sm
        P += limb(el, hd, b.limb * 0.9 * (1 if bare_forearm else sleeve_r),
                  b.limb * 0.58 * (1 if bare_forearm else sleeve_r), fm, 0.5, bulge=1.2, at=0.3)
        d = unit(hd - el)
        side = 1 if sd == 'r' else -1
        across = unit(np.cross(d, V(0, 0, 1)) * -side + V(0, 1e-3, 0) + V(0, 0.4, 0))
        across = unit(across - d * (across @ d))
        n = np.cross(d, across) if sd == 'r' else np.cross(across, d)
        P += human_hand(hd, d, across, n, 3.4, skin, 0.5, pose=hands[i], glove=glove, nails=None)
        hp, kn, ft = J[sd + 'hipj'], J[sd + 'knee'], J[sd + 'foot']
        pm, bm = pants or skin, boots or 'leather'
        P += limb(hp, kn, b.legr * 1.12, b.legr * 0.78, pm, 0.5, bulge=1.25)
        P.append(sphere(kn, b.legr * 0.78, pm, 0.5))
        P += limb(kn, ft, b.legr * 0.8, b.legr * 0.52, pm, 0.5, bulge=1.3, at=0.25)  # calf
        P.append(cone(ft + V(0, 0, 0.5), ft + V(0, 0, 7.5), b.legr * 0.72, b.legr * 0.8, bm, 0.45,
                      round=0.3))                                                   # boot shaft
        P += foot(ft, 2.6, bm, 0.45)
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


def warden(action, phase, hero=0):
    if hero:
        b = Body(hip=35, torso=22.5, shoulder=8.8, hipw=4.4, head=4.6, uarm=13.5, farm=11.5, thigh=17.5,
                 shin=16, limb=2.2, legr=2.8, neck=2.0)
    else:
        b = Body(hip=35, torso=23, shoulder=9.6, hipw=4.4, head=4.6, uarm=13.5, farm=11.5, thigh=17.5,
                 shin=16, limb=2.5, legr=3.1, neck=2.0)
    hid = 'W%d' % hero
    plate, trim = ('gold', 'redcloth') if hero else ('silver', 'gold')
    J = b.joints(_pose(action, phase, dict(lean=4, larm=-30, lelbow=70, larmout=25, rarm=-10,
                                             relbow=40, rarmout=12)))
    R = J['R']
    P = torso(J, b, 'mail', 0.5, chest=1.0 if hero else 1.1)
    P.append(ell(J['neck'] + R @ V(0, 1.0, -7), (6.6 if hero else 8.0, 5.0 if hero else 5.6, 7.0 if hero else 7.5),
                 'redcloth' if hero else 'silver', 0.45, R=R, smooth=0.5))           # breastplate
    P.append(cap(J['neck'] + R @ V(-5, 6.2, -3), J['neck'] + R @ V(5, 6.2, -3), 0.5, 'gold', 0.6))
    P.append(cone(J['hip'] + V(0, 0, 3), J['hip'] + V(0, 0.4, -11), 7.2, 8.6, 'mail', 0.5, round=0.4))
    P.append(box(J['hip'] + R @ V(0, 7.0, -2), (4.0, 0.5, 9), 'darkcloth', 0.5, R=R, round=0.2))
    P.append(disc(J['hip'] + R @ V(0, 0, 2.5), R @ V(0, 0, 1), 7.6, 1.1, 'leather', 0.5))
    P.append(ell(J['neck'] + R @ V(0, -1, 0), (10.5, 6.5, 3.2), 'redcloth' if hero else 'fur', 0.5,
                 R=R))                                                                 # mantle
    for sd in 'lr':
        P.append(ell(J[sd + 'sh'] + V(0, 0, 1.0), (4.2, 4.4, 2.8), plate, 0.45, smooth=0))
        P.append(ell(J[sd + 'sh'] + V(0, 0, -0.6), (4.4, 4.6, 1.2), trim, 0.5, smooth=0))
    P += hero_head(J, hid)
    P += human_limbs(J, b, hero_skin(hid), sleeve='mail', glove='glove', pants='leather', boots='leather',
                     sleeve_r=1.25, hands=('grip', 'grip'))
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


def hexblade(action, phase, hero=0):
    if hero:
        b = Body(hip=35, torso=22, shoulder=8.2, hipw=4.2, head=4.6, uarm=13.5, farm=11.5, thigh=17.5,
                 shin=16, limb=2.0, legr=2.6, neck=2.0)
    else:
        b = Body(hip=35, torso=22.5, shoulder=8.8, hipw=4.0, head=4.6, uarm=13.5, farm=11.5, thigh=17.5,
                 shin=16, limb=2.2, legr=2.8, neck=2.0)
    hid = 'H%d' % hero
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
    P += hero_head(J, hid)
    # the hood lies back on the shoulders
    P.append(cone(J['neck'] + R @ V(0, -3.0, 1.5), J['neck'] + R @ V(0, -4.0, -4), 4.6, 3.0, 'darkcloth', 0.5))
    if hero:     # black and grey angular shoulder plates
        for sd, s in (('l', -1), ('r', 1)):
            sh = J[sd + 'sh']
            P.append(tri(sh + R @ V(-s * 2.5, 1.0, 2.0), sh + R @ V(s * 4.5, 0.5, 2.5), sh + R @ V(s * 3.5, 1.0, -4.0),
                         0.6, 'blackmetal', 0.5))
            P.append(tri(sh + R @ V(-s * 1.5, -2.0, 2.0), sh + R @ V(s * 4.5, -1.5, 2.5),
                         sh + R @ V(s * 3.5, -2.0, -4.0), 0.6, 'iron', 0.5))
    P += human_limbs(J, b, hero_skin(hid), sleeve='leather', glove='glove', pants='darkcloth', boots='leather',
                     sleeve_r=1.15, hands=('grip', 'grip'))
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


def emberwright(action, phase, hero=0):
    if hero:
        b = Body(hip=35, torso=22, shoulder=8.0, hipw=4.2, head=4.6, uarm=13.5, farm=11.5, thigh=17.5,
                 shin=16, limb=2.0, legr=2.5, neck=2.0)
    else:
        b = Body(hip=35, torso=22.5, shoulder=8.6, hipw=4.0, head=4.6, uarm=13.5, farm=11.5, thigh=17.5,
                 shin=16, limb=2.2, legr=2.7, neck=2.0)
    hid = 'E%d' % hero
    base = dict(lean=3, larm=-10, lelbow=40, larmout=10, rarm=-20, relbow=60, rarmout=14, lleg=0,
                rleg=0)
    pose = _pose(action, phase, base)
    if action == 'attack':
        pose.update(larm=-80 - phase * 20, lelbow=15, rarm=-40, relbow=60)
    J = b.joints(pose)
    R = J['R']
    rb = 'redcloth' if hero else 'darkcloth'
    P = torso(J, b, rb, 0.5)
    # long robe to the ankles with a gold hem and a black sash
    legmid = (J['lknee'] + J['rknee']) / 2
    P.append(cone(V(legmid[0], legmid[1] * 0.4, 1.0), J['hip'] + R @ V(0, 0, 6), 10.5, 7.0, rb, 0.5,
                  seed=3, round=0.6))
    P.append(disc(V(legmid[0], legmid[1] * 0.4, 1.4), V(0, 0, 1), 10.8, 0.6, 'gold', 0.5))
    P.append(disc(J['hip'] + R @ V(0, 0, 3), R @ V(0, 0, 1), 7.6, 1.2, 'darkcloth', 0.5))
    P.append(box(J['neck'] + R @ V(0, 5.5, -8), (1.0, 0.4, 7), 'gold', 0.5, R=R))
    if hero:     # gold and bronze rings at the throat
        for i, m in enumerate(('gold', 'bronze', 'gold')):
            P.append(disc(J['neck'] + R @ V(0, 0.3, -0.6 - i * 0.9), R @ V(0, 0, 1), 3.0 + i * 0.6, 0.35, m, 0.6))
    else:        # dark armour: plates on the shoulders and a high flared collar
        for sd in 'lr':
            P.append(ell(J[sd + 'sh'] + V(0, 0, 1.0), (4.0, 4.2, 2.6), 'blackmetal', 0.45, smooth=0))
        P.append(cone(J['neck'] + R @ V(0, -1.0, -1.0), J['neck'] + R @ V(0, -1.6, 5.0), 3.6, 5.2,
                      'blackmetal', 0.5, round=0.2))
        P.append(disc(V(legmid[0], legmid[1] * 0.4, 1.4) + V(0, 0, 0.9), V(0, 0, 1), 10.9, 0.4, 'redcloth', 0.5))
    P += hero_head(J, hid)
    P += human_limbs(J, b, hero_skin(hid), sleeve=rb, pants=rb, boots='leather', sleeve_r=1.45,
                     hands=('relaxed' if action != 'attack' else 'open', 'grip'))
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


def _hero1(fn):
    def f(action, phase):
        return fn(action, phase, hero=1)
    f.__name__ = fn.__name__ + '_w'
    return f


warden_w, hexblade_w, emberwright_w = _hero1(warden), _hero1(hexblade), _hero1(emberwright)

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
# the women: the same frames under their own sprite names
for _m, _w, _fn in (('PLAY', 'PLYW', warden_w), ('CLER', 'CLEW', hexblade_w), ('MAGE', 'MAGW', emberwright_w)):
    TABLE[_w] = (_fn, TABLE[_m][1], dict(TABLE[_m][2]))


def build(procs=None):
    return monsters.build(table=TABLE, procs=procs)


def names():
    return set(TABLE)
