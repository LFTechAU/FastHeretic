"""MAP02 'The Moor Road': the old road from the fort gate down the hill
across the moor, terrace by terrace, past a ring of standing stones and a
burned-out farmstead, to the stone gate of the barrow fields."""
import math
from lib.mapgen import Map, rectpts
from common import *

FW, FD = 1280, 768                    # field width, depth
XS = [640, 400, 820, 460, 880, 640]   # road centre at each field boundary
RW = 72                               # half road width


def stone(x, y, r=14):
    return rectpts(x - r, y - r, x + r, y + r)


def build():
    m = Map('MAP02')
    holes = {k: ([], []) for k in range(5)}   # per field: left holes, right holes
    # a ring of standing stones on the second terrace
    for i in range(7):
        a = i * 2 * math.pi / 7
        holes[1][0].append(stone(200 + 120 * math.cos(a), 1180 + 120 * math.sin(a), 12 + (i % 2) * 4))
    # the burned farmstead on the third terrace: broken walls of a longhouse
    fx, fy = 1000, 1700
    for r in ((fx, fy, fx + 200, fy + 16), (fx, fy + 224, fx + 80, fy + 240),
              (fx + 144, fy + 224, fx + 200, fy + 240), (fx, fy + 24, fx + 16, fy + 120),
              (fx + 184, fy + 24, fx + 200, fy + 216)):
        holes[2][1].append(rectpts(*r))
    # lone stones and cairns along the way
    for k, side, x, y in ((0, 0, 220, 300), (0, 1, 1050, 520), (3, 0, 180, 2500),
                          (3, 1, 1100, 2450), (4, 0, 260, 3300), (4, 1, 1120, 3500)):
        holes[k][side].append(stone(x, y, 18))

    for k in range(5):
        y0, y1 = k * FD, (k + 1) * FD
        fl = -16 * k
        a, b = XS[k], XS[k + 1]
        common = dict(floor=fl, ceil=384, ctex='F_SKY', light=152 - k * 4, wall='STONEBLK',
                      lower='EARTHWAL')     # the terrace steps are earth banks
        # the moor rises in grassy banks at the edges, open sky above them
        bank = dict(floor=fl + 56, ceil=fl + 64, ftex='GRASS1', ctex='F_SKY', light=152 - k * 4,
                    wall='EARTHWAL')
        m.rect(-64, y0, 0, y1, **bank)
        m.rect(FW, y0, FW + 64, y1, **bank)
        if k == 0:
            m.rect(0, -64, XS[0] - RW, 0, **bank)
            m.rect(XS[0] + RW, -64, FW, 0, **bank)
        if k == 4:
            m.rect(0, y1, XS[5] - RW, y1 + 64, **bank)
            m.rect(XS[5] + RW, y1, FW, y1 + 64, **bank)
        m.sector([(0, y0), (0, y1), (b - RW, y1), (a - RW, y0)], ftex='GRASS1',
                 holes=holes[k][0], **common)
        m.sector([(a + RW, y0), (b + RW, y1), (FW, y1), (FW, y0)], ftex='GRASS1',
                 holes=holes[k][1], **common)
        m.sector([(a - RW, y0), (b - RW, y1), (b + RW, y1), (a + RW, y0)], ftex='DIRT1', **common)
        # stones and ruined walls stand up out of the grass under the open sky
        for h in holes[k][0] + holes[k][1]:
            m.sector(h, floor=fl + 72, ceil=384, ftex='STONEFLR', ctex='F_SKY', light=152 - k * 4,
                     wall='STONEBLK')

    # back to the fort (south end of the road)
    m.rect(XS[0] - RW, -48, XS[0] + RW, 0, floor=0, ceil=384, ftex='DIRT1', ctex='F_SKY', light=152,
           edges={3: exit_edge(1, 1)})
    m.rect(XS[0] - RW, -96, XS[0] + RW, -48, floor=0, ceil=384, ftex='DIRT1', ctex='F_SKY', light=152)
    # the barrow gate: a low stone arch at the north end
    gx, gy, gf = XS[5], 5 * FD, -64
    m.rect(gx - RW, gy, gx + RW, gy + 96, floor=gf, ceil=gf + 104, ftex='CBLSTONE', ctex='STONEFLR',
           light=128, wall='CRYPTWAL')
    m.rect(gx - RW, gy + 96, gx + RW, gy + 160, floor=gf, ceil=gf + 104, ftex='CBLSTONE',
           ctex='STONEFLR', light=112, wall='CRYPTWAL', edges={1: exit_edge(3, 0)})
    m.rect(gx - RW, gy + 160, gx + RW, gy + 208, floor=gf, ceil=gf + 104, ftex='CBLSTONE',
           ctex='STONEFLR', light=96, wall='CRYPTWAL')

    # ---- things
    m.thing(XS[0], 64, PLAYER1, angle=90)
    m.thing(gx, gy - 64, PLAYER1, angle=270, args=(1,))
    T = m.thing
    # terrace 1: the first of the dead
    T(500, 520, GHOUL, angle=270)
    T(860, 640, GHOUL, angle=270, flags=skills(NOT_EASY))
    T(640, 300, VIAL)
    # terrace 2: the standing stones
    T(200, 1180, GHOUL, angle=0)
    T(560, 1300, GHOUL, angle=270)
    T(900, 1400, IMP, angle=180, flags=skills(NOT_EASY))
    T(200, 1060, MANA_BLUE)
    T(200, 1300, MANA_GREEN)
    # terrace 3: the farmstead
    T(1100, 1820, CULTIST, angle=180)
    T(980, 2000, GHOUL, angle=270)
    T(600, 2000, GHOUL, angle=0, flags=skills(NOT_EASY))
    T(1100, 1760, FLASK)
    T(1060, 1880, ARMOR)
    # terrace 4: the moor opens out
    T(300, 2600, IMP, angle=0)
    T(1000, 2700, IMP, angle=180)
    T(640, 2900, KNIGHT, angle=270, flags=skills(NOT_EASY))
    T(460, 2400, VIAL)
    # terrace 5: the barrow gate's guards
    T(560, 3600, KNIGHT, angle=270)
    T(760, 3600, KNIGHT, angle=270, flags=skills(HARD))
    T(300, 3400, GHOUL, angle=0)
    T(1000, 3400, GHOUL, angle=180)
    T(640, 3400, MANA_BLUE)
    T(700, 3420, MANA_GREEN)
    return m
