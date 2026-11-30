"""Hollow's monsters, modelled from primitives over a shared rig and posed
per animation frame, then rendered from 8 angles by render3d.

Each sprite maps the engine actor's frames to (action, phase) poses. Any
frame the engine uses that a table leaves out is filled from the default
pose (rotation 0), so every sprite is complete."""
import math
import os
import numpy as np
from .render3d import (sphere, ell, cap, box, disc, tri, cone, look, transform, rot_x, rot_y, rot_z,
                       render, crop)
from .anatomy import (V, unit, Body, walk_pose, limb, hand, foot, torso, blood_pool, fall,
                      flatten, icify, chunks, _down)
from .wad import patch


# ---------------------------------------------------------------- ghoul
def ghoul(action, phase):
    """GRAVE GHOUL (engine: ettin): a hulking, hunched corpse-eater with
    grey-green rotting skin, ribs showing through, long clawed arms and a
    thighbone club. About 66 units tall."""
    b = Body(hip=27, torso=25, shoulder=12.5, hipw=6.5, head=5.5, uarm=17, farm=16,
             thigh=15, shin=14, limb=4.2, legr=4.6, neck=1.5)
    pose = dict(lean=26, headfwd=6, headtilt=-30, larm=-14, rarm=-18, lelbow=25, relbow=30,
                larmout=14, rarmout=16, lknee=14, rknee=14, lleg=-4, rleg=4)
    if action == 'walk':
        pose.update(walk_pose(phase, 20, 26, 12))
        pose.update(larm=pose['larm'] - 16, rarm=pose['rarm'] - 20, lknee=pose['lknee'] + 10, rknee=pose['rknee'] + 10, headtilt=-30, headfwd=6)
    elif action == 'attack':
        k = phase
        if k < 0.34:
            pose.update(rarm=-60, relbow=60, rarmout=30, lean=18, twist=-14)
        elif k < 0.67:
            pose.update(rarm=-150, relbow=40, rarmout=20, lean=10, twist=-22, headtilt=-15)
        else:
            pose.update(rarm=35, relbow=10, rarmout=10, lean=36, twist=18)
    elif action == 'pain':
        pose.update(lean=4, larm=-35, rarm=-30, lelbow=70, relbow=70, headtilt=10, headfwd=2)
    elif action == 'death':
        pose.update(lean=10, larm=-60, rarm=-70, lelbow=40, relbow=30, headtilt=25)
    J = b.joints(pose)
    sk, st = 'rotflesh', 0.5
    P = torso(J, b, sk, st, chest=1.15, gut=0.85, gaunt=1.0)
    # heavy hunched back
    P.append(ell(J['neck'] + J['R'] @ V(0, -3.0, -4), (9, 4.5, 7), sk, st, R=J['R']))
    # head: long skull, heavy brow, sunken eyes, gaping jaw with teeth
    Rh, h = J['Rh'], J['head']
    P.append(ell(h + Rh @ V(0, -0.5, 0.5), (4.6, 5.6, 4.8), sk, st, R=Rh))
    P.append(cap(h + Rh @ V(-3.2, 3.8, 2.2), h + Rh @ V(3.2, 3.8, 2.2), 1.5, sk, st * 0.95))
    P.append(ell(h + Rh @ V(0, 4.6, 0.3), (1.3, 1.6, 2.0), sk, st))                # nose ridge
    for s in (-1, 1):
        P.append(sphere(h + Rh @ V(s * 2.0, 4.6, 1.0), 1.35, 'shadow', 0.5, smooth=0.3))
        P.append(sphere(h + Rh @ V(s * 2.0, 5.3, 1.0), 0.55, 'eyeglow', 0.5, glow=1.0, smooth=0))
        P.append(cap(h + Rh @ V(s * 4.0, 0, 1.0), h + Rh @ V(s * 6.5, -1.5, 3.5), 1.0, sk, st,
                     r1=0.2))                                                        # ears
        P.append(ell(h + Rh @ V(s * 3.4, 2.5, -1.2), (1.6, 2.5, 1.8), sk, st))         # cheek
    jaw = h + Rh @ V(0, 3.2, -4.4)
    P.append(ell(jaw, (3.6, 3.6, 1.6), sk, st * 0.95, R=Rh))
    P.append(ell(h + Rh @ V(0, 4.6, -2.6), (2.8, 1.6, 1.3), 'shadow', 0.5, R=Rh, smooth=0))
    for i in range(6):
        u = (i - 2.5) / 2.5
        P.append(cap(h + Rh @ V(u * 2.6, 5.4 - abs(u) * 0.9, -1.6),
                     h + Rh @ V(u * 2.6, 5.5 - abs(u) * 0.9, -2.9), 0.42, 'tooth', 0.5, r1=0.15))
        P.append(cap(jaw + Rh @ V(u * 2.4, 2.6 - abs(u) * 0.9, 1.0),
                     jaw + Rh @ V(u * 2.4, 2.7 - abs(u) * 0.9, 2.1), 0.38, 'tooth', 0.45, r1=0.12))
    P.append(ell(jaw + Rh @ V(0, 2.4, -0.9), (1.8, 1.0, 0.8), 'blood', 0.3, R=Rh))   # gore
    # arms, legs
    for sd in 'lr':
        P += limb(J[sd + 'sh'], J[sd + 'el'], b.limb * 1.1, b.limb * 0.8, sk, st, bulge=1.35)
        P += limb(J[sd + 'el'], J[sd + 'hand'], b.limb * 0.9, b.limb * 0.65, sk, st, bulge=1.25)
        P.append(sphere(J[sd + 'el'], b.limb * 0.85, sk, st))
        P += hand(J[sd + 'hand'], J[sd + 'el'], 2.6, sk, st, claws='claw',
                  curl=0.8 if sd == 'r' else 0.35)
        P += limb(J[sd + 'hipj'], J[sd + 'knee'], b.legr * 1.15, b.legr * 0.8, sk, st, bulge=1.3)
        P += limb(J[sd + 'knee'], J[sd + 'foot'], b.legr * 0.8, b.legr * 0.55, sk, st, bulge=1.25,
                  at=0.25)
        P.append(sphere(J[sd + 'knee'], b.legr * 0.85, sk, st))
        P += foot(J[sd + 'foot'], 3.4, sk, st, toes=3, claws='claw')
    # loincloth and rope belt
    R = J['R']
    P.append(disc(J['hip'] + R @ V(0, 0.3, 3.0), R @ V(0, 0, 1), b.hipw + 3.0, 0.7, 'rope', 0.45))
    P.append(box(J['hip'] + R @ V(0, 4.6, -3.5), (4.0, 0.5, 6.0), 'darkcloth', 0.5, R=R @ rot_x(8),
                 round=0.3))
    P.append(box(J['hip'] + R @ V(0, -4.8, -3), (5.0, 0.5, 5.5), 'darkcloth', 0.45, R=R @ rot_x(-8),
                 round=0.3))
    # thighbone club, gripped in the right hand
    d = unit(J['rhand'] - J['rel'])
    up = d if action == 'attack' else unit(V(0.15, 0.75, -0.65))
    g = J['rhand'] + d * 1.5
    tip = g + up * 20
    P.append(cap(g - up * 4, tip, 1.5, 'bone', 0.45, r1=1.9, smooth=0))
    for s in (-1, 1):
        side = unit(np.cross(up, V(0, 0, 1)) + 1e-6)
        P.append(sphere(tip + side * s * 1.8, 2.6, 'bone', 0.45, smooth=0.6))
        P.append(sphere(g - up * 4 + side * s * 1.2, 1.9, 'bone', 0.4, smooth=0.6))
    if action == 'death':
        P = fall(P, phase, back=True, sideways=0.75) + blood_pool(phase, 20, (-14, -8))
    return P


# ------------------------------------------------------- barrow knight
def skeleton(action, phase):
    """BARROW KNIGHT (engine: centaur): a long-dead soldier, bones held in a
    rusted mail hauberk and torn red tabard, open helm, round shield and
    a notched sword. Raises the shield to block. About 64 units."""
    b = Body(hip=31, torso=22, shoulder=9.5, hipw=4.5, head=5.0, uarm=13, farm=12, thigh=16,
             shin=15, limb=1.5, legr=1.7, neck=2.0)
    pose = dict(lean=4, larm=-35, lelbow=75, larmout=28, rarm=5, relbow=25, rarmout=12,
                headtilt=-6, lknee=8, rknee=8)
    if action == 'walk':
        pose.update(walk_pose(phase, 24, 6, 14))
        pose.update(larm=-35, lelbow=75, larmout=28, relbow=25, headtilt=-6)
    elif action == 'block':
        pose.update(larm=-80, lelbow=50, larmout=8, lean=12, headtilt=10, rarm=-10)
    elif action == 'attack':
        sw = [(-150, 40, -18), (-165, 20, -26), (-15, 5, 22)][min(2, int(phase * 3))]
        pose.update(rarm=sw[0], relbow=sw[1], twist=sw[2], lean=16 if phase > 0.6 else 2)
    elif action == 'pain':
        pose.update(lean=-10, rarm=25, headtilt=15, twist=10)
    elif action == 'death':
        pose.update(lean=-15, larm=-60, rarm=-70, headtilt=25)
    J = b.joints(pose)
    bn, bt = 'bone', 0.5
    R, Rh, h = J['R'], J['Rh'], J['head']
    P = []
    # skull
    P.append(ell(h + Rh @ V(0, -0.4, 0.6), (4.0, 4.8, 4.6), bn, bt, R=Rh))
    P.append(ell(h + Rh @ V(0, 2.4, -2.0), (3.2, 2.6, 2.4), bn, bt, R=Rh))            # maxilla
    P.append(ell(h + Rh @ V(0, 2.4, -4.4), (2.8, 2.4, 1.2), bn, bt * 0.95, R=Rh))      # jaw
    for s in (-1, 1):
        P.append(sphere(h + Rh @ V(s * 1.7, 3.9, 0.4), 1.3, 'shadow', 0.5, smooth=0.2))
        P.append(sphere(h + Rh @ V(s * 1.7, 4.4, 0.4), 0.5, 'eyeblue', 0.5, glow=1.0, smooth=0))
        P.append(ell(h + Rh @ V(s * 3.0, 2.0, -0.8), (1.0, 1.8, 0.9), bn, bt))
    P.append(ell(h + Rh @ V(0, 4.3, -1.0), (0.7, 0.6, 0.9), 'shadow', 0.5, smooth=0))  # nose hole
    for i in range(6):
        u = (i - 2.5) / 2.5
        P.append(sphere(h + Rh @ V(u * 1.9, 4.2 - abs(u) * 0.8, -3.1), 0.45, 'tooth', 0.5, smooth=0))
    # open helm with nasal and a rusted brim
    P.append(ell(h + Rh @ V(0, -0.5, 2.2), (4.9, 5.6, 4.0), 'iron', 0.45, R=Rh, smooth=0))
    P.append(disc(h + Rh @ V(0, -0.3, 0.9), Rh @ V(0, 0, 1), 5.4, 0.55, 'rust', 0.5))
    P.append(box(h + Rh @ V(0, 4.9, 0.6), (0.5, 0.4, 2.0), 'iron', 0.5, R=Rh))
    P.append(box(h + Rh @ V(0, -0.5, 6.0), (0.45, 4.5, 0.5), 'rust', 0.5, R=Rh, round=0.2))
    # neck vertebrae and spine (visible above the mail)
    P.append(cap(J['neck'] - R @ V(0, 0.5, 1), h + Rh @ V(0, -1, -3), 1.1, bn, bt))
    # mail hauberk over the ribs, short sleeves, skirt to the knee
    n = J['neck']
    P.append(cap(n + R @ V(0, 0, -2.5), J['hip'] + R @ V(0, 0, 2), 6.2, 'mail', 0.5, r1=5.6))
    P.append(ell(n + R @ V(0, 0.6, -6), (8.6, 5.0, 6.0), 'mail', 0.5, R=R))
    P.append(cone(J['hip'] + V(0, 0, 2), J['hip'] + V(0, 0.5, -10), 6.0, 7.6, 'mail', 0.5, round=0.4))
    for sd in 'lr':
        P.append(cap(J[sd + 'sh'], J[sd + 'sh'] + (J[sd + 'el'] - J[sd + 'sh']) * 0.45, 3.1, 'mail',
                     0.5, r1=3.4))
        P.append(ell(J[sd + 'sh'] + V(0, 0, 1.2), (3.8, 4.0, 2.4), 'rust', 0.5, smooth=0))  # pauldron
    # torn red tabard front and back, a leather belt
    P.append(box(J['hip'] + R @ V(0, 6.0, 4), (4.2, 0.45, 12), 'redcloth', 0.5, R=R @ rot_x(-4),
                 round=0.2, seed=3))
    P.append(box(J['hip'] + R @ V(0, -6.0, 4), (4.6, 0.45, 12), 'redcloth', 0.45, R=R @ rot_x(4),
                 round=0.2, seed=4))
    P.append(disc(J['hip'] + R @ V(0, 0.2, 2.5), R @ V(0, 0, 1), 6.6, 1.1, 'leather', 0.5))
    P.append(box(J['hip'] + R @ V(0, 6.8, 2.5), (1.3, 0.5, 1.1), 'iron', 0.6, R=R))
    # bony arms and legs: humerus/femur, paired forearm and shin bones
    for sd in 'lr':
        sh, el, hd = J[sd + 'sh'], J[sd + 'el'], J[sd + 'hand']
        P.append(cap(sh, el, b.limb, bn, bt))
        P.append(sphere(el, b.limb * 1.35, bn, bt))
        sdv = unit(np.cross(hd - el, V(0, 0, 1)) + V(0, 1e-6, 0))
        P.append(cap(el + sdv * 0.5, hd + sdv * 0.5, b.limb * 0.6, bn, bt))
        P.append(cap(el - sdv * 0.5, hd - sdv * 0.4, b.limb * 0.55, bn, bt * 0.95))
        P += hand(hd, el, 1.8, bn, bt, curl=0.9 if sd == 'r' else 0.4)
        hp, kn, ft = J[sd + 'hipj'], J[sd + 'knee'], J[sd + 'foot']
        P.append(cap(hp, kn, b.legr, bn, bt))
        P.append(sphere(kn, b.legr * 1.45, bn, bt))
        P.append(cap(kn, ft, b.legr * 0.75, bn, bt))
        P.append(cap(kn + V(1.0 if sd == 'r' else -1.0, -0.6, 0), ft + V(0, -0.5, 0), b.legr * 0.5, bn,
                     bt * 0.95))
        # rotten leather boots
        P.append(cap(ft + V(0, 0, 5), ft, 2.4, 'leather', 0.45, r1=2.6))
        P += foot(ft, 2.6, 'leather', 0.4)
    # sword: steel blade with fuller, crossguard, grip and pommel
    hd, el = J['rhand'], J['rel']
    d = unit(hd - el) if action == 'attack' else unit(V(0.1, 0.6, -0.8))
    Rb = look(d, up=V(0, 1, 0))
    g = hd + d * 1.6
    P.append(box(g + d * 14.5, (0.3, 1.15, 12.5), 'steel', 0.5, R=Rb, round=0.1))
    P.append(box(g + d * 2.2, (3.6, 0.6, 0.55), 'iron', 0.5, R=Rb, round=0.2))
    P.append(cap(g - d * 2.0, g + d * 1.6, 0.8, 'leather', 0.4))
    P.append(sphere(g - d * 2.6, 1.1, 'iron', 0.5))
    # round shield on the left forearm: planks, iron rim and boss
    el, hd = J['lel'], J['lhand']
    fwd = V(0, 1, 0.15) if action != 'block' else V(0, 1, 0.05)
    sc = (el + hd) / 2 + V(-1.2, 3.0, 0)
    P.append(disc(sc, fwd, 9.6, 0.9, 'wood', 0.5, seed=5))
    P.append(disc(sc - unit(fwd) * 0.2, fwd, 10.2, 0.6, 'iron', 0.45))
    P.append(sphere(sc + unit(fwd) * 0.6, 2.4, 'iron', 0.55))
    if action == 'death':
        if phase < 0.35:
            P = fall(P, phase * 1.6, back=True)
        else:
            # the bones come apart into a heap under the mail
            k = min(1, (phase - 0.35) / 0.55)
            P = fall(P, 0.56, back=True)
            P = transform(P, rot_x(k * 12), t=(0, 0, -k * 2.5))
            P += chunks(['bone'], 7, 1.0, seed=7, size=2.0, spread=14)
    return P


# ---------------------------------------------------------------- imp
def imp(action, phase):
    """EMBER IMP (engine: afrit): a wiry horned fire demon on membranous
    wings, smouldering at the seams, which hurls fireballs."""
    flap = math.sin(phase * 2 * math.pi) * 38
    lift = 24 + math.sin(phase * 2 * math.pi + 1) * 2
    if action == 'spawn':
        lift = 4 + phase * 10
    b = Body(hip=lift, torso=12, shoulder=5.5, hipw=3, head=3.6, uarm=8, farm=8, thigh=8.5,
             shin=8.5, limb=1.6, legr=1.9, neck=1.0)
    pose = dict(lean=18, headtilt=-12, headfwd=1.5, larm=-30, rarm=-30, lelbow=60, relbow=60,
                larmout=25, rarmout=25, lleg=30, rleg=18, lknee=70, rknee=60)
    if action == 'attack':
        pose.update(rarm=-150 if phase < 0.5 else -40, relbow=30, twist=-15, larm=-10)
    elif action == 'pain':
        pose.update(lean=-15, larm=20, rarm=20, headtilt=20)
    J = b.joints(pose)
    sk, st = 'demon', 0.5
    P = torso(J, b, sk, st, chest=0.65, gut=0.55, gaunt=0.6)
    R, Rh, h = J['R'], J['Rh'], J['head']
    # head: brow, snout, glowing eyes and maw, curling horns
    P.append(ell(h, (3.2, 3.6, 3.4), sk, st, R=Rh))
    P.append(ell(h + Rh @ V(0, 2.8, -1.2), (2.0, 2.2, 1.6), sk, st, R=Rh))
    P.append(cap(h + Rh @ V(-2.3, 2.6, 1.4), h + Rh @ V(2.3, 2.6, 1.4), 1.0, sk, st * 0.9))
    P.append(ell(h + Rh @ V(0, 4.1, -2.2), (1.5, 0.8, 0.6), 'ember', 0.5, R=Rh, glow=0.9, smooth=0))
    for s in (-1, 1):
        P.append(sphere(h + Rh @ V(s * 1.4, 3.0, 0.8), 0.65, 'eyeglow', 0.5, glow=1.0, smooth=0))
        a = h + Rh @ V(s * 2.2, 0.5, 2.4)
        m = a + Rh @ V(s * 2.0, -1.5, 2.6)
        t = m + Rh @ V(s * 0.6, -3.2, 1.0)
        P.append(cap(a, m, 0.9, 'horn', 0.5, r1=0.6, smooth=0.3))
        P.append(cap(m, t, 0.6, 'horn', 0.5, r1=0.1, smooth=0.2))
        P.append(cap(h + Rh @ V(s * 3.0, -0.5, 0.5), h + Rh @ V(s * 5.0, -2.0, 1.8), 0.7, sk, st,
                     r1=0.1))
    # smouldering cracks on the chest
    for (x, z) in ((-1.5, -3), (1.8, -5), (0.3, -7.5)):
        P.append(cap(J['neck'] + R @ V(x - 1, 3.6, z), J['neck'] + R @ V(x + 1, 3.7, z - 1.2), 0.35,
                     'ember', 0.5, glow=0.9, smooth=0))
    for sd in 'lr':
        P += limb(J[sd + 'sh'], J[sd + 'el'], b.limb, b.limb * 0.75, sk, st, bulge=1.3)
        P += limb(J[sd + 'el'], J[sd + 'hand'], b.limb * 0.8, b.limb * 0.6, sk, st, bulge=1.2)
        P += hand(J[sd + 'hand'], J[sd + 'el'], 1.2, sk, st, claws='claw', fingers=3, curl=0.6)
        P += limb(J[sd + 'hipj'], J[sd + 'knee'], b.legr, b.legr * 0.7, sk, st, bulge=1.35)
        P += limb(J[sd + 'knee'], J[sd + 'foot'], b.legr * 0.7, b.legr * 0.45, sk, st, bulge=1.2,
                  at=0.2)
        P += foot(J[sd + 'foot'], 1.6, sk, st * 0.9, toes=3, claws='claw')
    # wings: arm bone, three fingers, membrane between them
    for s in (-1, 1):
        root = J['neck'] + R @ V(s * 2.0, -3.0, -2.5)
        Rw = rot_y(s * flap * 0.9)
        elbow = root + R @ (Rw @ V(s * 9, -5, 6))
        wrist = elbow + R @ (Rw @ V(s * 7, -2, 5))
        tips = [wrist + R @ (rot_y(s * flap * 0.3) @ V(s * a, -3, c))
                for a, c in ((9, 2), (11, -6), (6, -13))]
        P.append(cap(root, elbow, 1.0, sk, 0.4, r1=0.7))
        P.append(cap(elbow, wrist, 0.7, sk, 0.4, r1=0.5))
        P.append(cap(wrist, wrist + R @ V(s * 0.5, 0, 2.5), 0.5, 'claw', 0.5, r1=0.1))   # thumb claw
        for t in tips:
            P.append(cap(wrist, t, 0.5, sk, 0.4, r1=0.2))
        prev = elbow
        for t in tips:
            P.append(tri(wrist, prev, t, 0.3, 'membrane', 0.5))
            prev = t
        P.append(tri(root, elbow, wrist, 0.3, 'membrane', 0.45))
        P.append(tri(root, wrist, tips[-1], 0.3, 'membrane', 0.45))
        P.append(tri(root, tips[-1], J['hip'] + R @ V(s * 3, -3, 2), 0.3, 'membrane', 0.4))
    # tail with a barbed tip
    pts = [J['hip'] + R @ V(0, -3.5, 0)]
    for i in range(4):
        pts.append(pts[-1] + V(math.sin(phase * 6.28 + i) * 1.5, -3.2, -2.6 + i * 0.9))
    for i in range(4):
        P.append(cap(pts[i], pts[i + 1], 1.1 - i * 0.2, sk, st, r1=0.9 - i * 0.2))
    tp = pts[-1]
    P.append(tri(tp + V(-1.6, 0, 0), tp + V(1.6, 0, 0), tp + V(0, -3.0, -0.8), 0.25, sk, 0.45))
    if action == 'attack' and phase < 0.5:
        c = J['rhand'] + V(0, 0, 3.5)
        P.append(sphere(c, 3.2, 'ember', 0.5, glow=1.0, smooth=0))
        P.append(sphere(c + V(0, 0, 1), 2.2, 'eyeglow', 0.6, glow=1.0, smooth=0))
    if action == 'death':
        P = transform(P, rot_x(min(1, phase * 1.3) * 95), t=(0, 0, -min(1, phase * 1.4) * (lift - 3)),
                      pivot=J['hip'])
    return P


def imp_rocks(phase, seed):
    """the cinders and rocks an imp sheds (engine: fire demon rocks)"""
    return chunks(['rust', 'ember'], 2, phase, seed=seed, size=2.6, spread=3)


# ------------------------------------------------------------ cultist
def cultist(action, phase):
    """ASH CULTIST (engine: dark bishop): a gaunt figure in ash-grey robes
    and a blood-red stole, face lost in a deep hood, floating a little off
    the ground; casts green witchfire."""
    hover = 7 + math.sin(phase * 2 * math.pi) * 1.5
    lean = 6 if action != 'pain' else -12
    b = Body(hip=30 + hover, torso=20, shoulder=7.5, hipw=4, head=4.5, uarm=11, farm=11,
             thigh=14, shin=14, limb=2.0, legr=2.2, neck=1.5)
    cast = action == 'attack'
    pose = dict(lean=lean, headtilt=-10, larm=-25, rarm=-25, lelbow=75, relbow=75, larmout=8,
                rarmout=8)
    if cast:
        pose.update(larm=-70 - phase * 30, rarm=-70 - phase * 30, lelbow=20, relbow=20,
                    larmout=30, rarmout=30, headtilt=5)
    if action == 'pain':
        pose.update(larm=10, rarm=10, lelbow=40, relbow=40, headtilt=20)
    J = b.joints(pose)
    R, Rh, h = J['R'], J['Rh'], J['head']
    rb = 'ashcloth'
    base = V(0, 0, hover)
    n = J['neck']
    P = []
    # robe: long tapering body, broad hem, shoulders
    P.append(cone(base + V(0, -0.5, 0.5), n + R @ V(0, -0.5, -4), 12.5, 6.5, rb, 0.5, seed=2,
                  round=0.6))
    P.append(cone(base + V(0, -0.8, 0.5), base + V(0, -0.8, 12), 13.0, 10.5, rb, 0.45, seed=3,
                  round=0.6))
    P.append(ell(n + R @ V(0, -0.5, -4), (8.5, 5.2, 4.8), rb, 0.5, R=R, seed=4))
    # deep hood with shadowed face, a pale chin and burning eyes
    P.append(ell(h + Rh @ V(0, -0.8, 0.8), (5.2, 5.8, 6.2), rb, 0.5, R=Rh, seed=5))
    P.append(cap(h + Rh @ V(0, -3.5, 3.5), h + Rh @ V(0, -6, 0), 2.6, rb, 0.5, r1=1.2))
    P.append(ell(h + Rh @ V(0, 3.8, -0.4), (3.3, 2.4, 4.4), 'shadow', 0.5, R=Rh, smooth=0))
    P.append(ell(h + Rh @ V(0, 3.4, -3.6), (2.0, 1.6, 1.3), 'paleflesh', 0.3, R=Rh, smooth=0))
    for s in (-1, 1):
        P.append(sphere(h + Rh @ V(s * 1.3, 4.9, 0.6), 0.5, 'spell', 0.5, glow=1.0, smooth=0))
    # the stole: two red bands down the front
    for s in (-1, 1):
        top = n + R @ V(s * 2.6, 5.2, -2.5)
        bot = base + V(s * 3.6, 11.0, 9)
        Rs = look(bot - top, up=V(0, 1, 0))
        P.append(box((top + bot) / 2, (1.5, 0.45, np.linalg.norm(bot - top) / 2), 'redcloth', 0.5,
                     R=Rs, round=0.2, seed=6))
    # rope belt, a hanging tassel
    P.append(disc(J['hip'] + R @ V(0, 0, 3), R @ V(0, 0, 1), 8.5, 0.7, 'rope', 0.5))
    P.append(cap(J['hip'] + R @ V(3, 7.5, 3), J['hip'] + R @ V(3.5, 8.0, -8), 0.6, 'rope', 0.5))
    # wide sleeves, gaunt pale hands
    for sd in 'lr':
        sh, el, hd = J[sd + 'sh'], J[sd + 'el'], J[sd + 'hand']
        P.append(cap(sh, el, 3.3, rb, 0.5, r1=3.6, seed=7))
        P.append(cap(el, hd - unit(hd - el) * 1.5, 3.6, rb, 0.5, r1=4.6, seed=8))
        P.append(cap(el + unit(hd - el) * 6, el + unit(hd - el) * 7 + V(0, 0, -4), 3.4, rb, 0.45))
        P += hand(hd - unit(hd - el) * 0.8, el, 1.6, 'paleflesh', 0.45, curl=0.3 if cast else 0.6,
                  spread=1.4 if cast else 1.0)
        if cast:
            c = hd + unit(hd - el) * 3 + V(0, 0, 1)
            P.append(sphere(c, 2.0 + phase * 1.5, 'spell', 0.5, glow=1.0, smooth=0))
    if action == 'death':
        k = min(1, phase * 1.15)
        # sinks into its own ashes as the witchfire eats it
        P = transform(P, rot_x(-k * 10), t=(0, 0, -hover - k * 62))
        P.append(cone((0, 0, 0), (0, 0, 1 + k * 3.5), 6 + k * 9, 3 + k * 2, 'ashcloth', 0.55, smooth=0))
        P.append(ell((2, 3, 1 + k * 3), (4, 3, 1.5 + k), 'redcloth', 0.4, smooth=0))
        if 0.1 < phase < 0.8:   # burns away in witchfire
            rng = np.random.RandomState(int(phase * 100))
            for i in range(8):
                c = V(rng.uniform(-9, 9), rng.uniform(-8, 8), rng.uniform(2, 40 * (1 - k) + 3))
                P.append(sphere(c, rng.uniform(1.5, 3.2), 'spell', 0.5, glow=1.0, smooth=0))
    return P


def puff(phase, seed=0):
    """ash smoke left behind by a dying cultist"""
    rng = np.random.RandomState(seed + 5)
    r = 5 + phase * 10
    out = []
    for i in range(5):
        c = V(rng.uniform(-r, r) * 0.5, rng.uniform(-r, r) * 0.5, r + rng.uniform(-3, 3))
        out.append(sphere(c, r * rng.uniform(0.45, 0.7), 'smoke', 0.6 - phase * 0.2))
    return out


# ------------------------------------------------------------ frame tables
def _seq(letters, action):
    n = len(letters)
    return {c: (action, i / max(1, n - 1) if action in ('death', 'attack', 'spawn') else i / n)
            for i, c in enumerate(letters)}


# sprite -> (model, render height, frames {letter: (action, phase)})
MONSTERS = {
    'ETTN': (ghoul, 80, {**_seq('ABCD', 'walk'), **_seq('EFG', 'attack'), 'H': ('pain', 0),
                         **_seq('IJKLMNOPQ', 'death'), 'R': ('ice', 0)}),
    'CENT': (skeleton, 80, {**_seq('ABCD', 'walk'), 'E': ('block', 0), 'F': ('block', 0.5),
                            'G': ('pain', 0), **_seq('HIJ', 'attack'),
                            **_seq('KLMNOPQRST', 'death'), 'U': ('ice', 0)}),
    'FDMN': (imp, 64, {**_seq('ABC', 'walk'), 'D': ('pain', 0), **_seq('EFG', 'walk'),
                       **_seq('HIJ', 'walk'), 'K': ('attack', 0.2), 'L': ('death', 0.5),
                       'M': ('death', 0.8), 'N': ('death', 0.9), 'O': ('death', 1.0),
                       'R': ('ice', 0), 'X': ('spawn', 0.5),
                       **{c: ('rocks', i / 8) for i, c in enumerate('PQYZSTUVW')}}),
    'BISH': (cultist, 72, {'A': ('walk', 0), 'B': ('walk', 0.5), 'C': ('pain', 0),
                           **_seq('DEF', 'attack'), **_seq('GHIJKLMNOP', 'death'),
                           **{c: ('puff', i / 6) for i, c in enumerate('QRSTUVW')},
                           'X': ('ice', 0)}),
}


def frame_prims(model, action, phase, seed=0):
    if action == 'ice':
        return icify(model('walk', 0.25))
    if action == 'rocks':
        return imp_rocks(phase, seed)
    if action == 'puff':
        return puff(phase, seed)
    return model(action, phase)


def jobs(table=None, only=None):
    """(name, frame, prims, H, single-rotation) for every frame of every sprite"""
    out = []
    table = table or MONSTERS
    for name, (model, H, frames) in table.items():
        if only and name not in only:
            continue
        for fr, (action, phase) in sorted(frames.items()):
            prims = frame_prims(model, action, phase, seed=ord(fr))
            single = (action in ('death', 'gib') and phase > 0.85) or action in ('rocks', 'puff', 'ice')
            out.append((name, fr, prims, H, single))
    return out


def _render_job(j):
    name, fr, prims, H, single = j
    W = 112
    res = []
    for r in ([1] if single else range(1, 9)):
        img = render(prims, r, W, H)
        img, ox, top = crop(img, W // 2)
        res.append(('%s%s%s' % (name, fr, 0 if single else r), patch(img, left=int(ox), top=int(top))))
    return res


def build(only=None, table=None, procs=None):
    """[(lumpname, patch)] for every frame and rotation; renders in parallel
    (results are cached on disk by render3d)"""
    js = jobs(table, only)
    procs = procs or os.cpu_count() or 1
    if procs > 1:
        import multiprocessing as mp
        with mp.get_context('fork').Pool(procs) as pool:
            parts = pool.map(_render_job, js, chunksize=1)
    else:
        parts = [_render_job(j) for j in js]
    return [x for p in parts for x in p]


def names(table=None):
    return set((table or MONSTERS).keys())
