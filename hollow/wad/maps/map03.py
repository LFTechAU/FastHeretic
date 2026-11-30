"""MAP03 'The Barrow Fields': a misty hollow full of grave mounds, ringed by
low cliffs. Two side barrows are cut into the cliffs west and east; the
great barrow to the north leads down to the Barrow-Lord's tomb."""
import math
from lib.mapgen import Map, rectpts
from common import *

RELIC = 9101
GOLD = 9100


def octagon(cx, cy, r):
    return [(round(cx + r * math.cos(math.pi / 8 + i * math.pi / 4)),
             round(cy + r * math.sin(math.pi / 8 + i * math.pi / 4))) for i in range(8)]


def barrow_chamber(m, x0, x1, y0, y1, fl, light):
    """a low burial chamber with a stone bier in the middle"""
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    bier = rectpts(cx - 48, cy - 80, cx + 48, cy + 80)
    m.rect(x0, y0, x1, y1, floor=fl, ceil=fl + 128, ftex='STONEFLR', ctex='STONEFLR', light=light,
           wall='CRYPTWAL', holes=[bier])
    m.sector(bier, floor=fl + 32, ceil=fl + 128, ftex='CBLSTONE', ctex='STONEFLR', light=light + 16,
             wall='STONEBLK')
    return cx, cy


def build():
    m = Map('MAP03')
    mounds = [(480, 520, 190), (1560, 470, 170), (560, 1300, 200), (1480, 1280, 180)]
    m.rect(0, 0, 2048, 1792, floor=0, ceil=384, ftex='GRASS1', ctex='F_SKY', light=168,
           wall='STONEBLK', holes=[octagon(x, y, r) for x, y, r in mounds])
    for x, y, r in mounds:
        m.sector(octagon(x, y, r), floor=24, ceil=384, ftex='GRASS1', ctex='F_SKY', light=176, lower='EARTHWAL',
                 holes=[octagon(x, y, r * 0.55)])
        m.sector(octagon(x, y, r * 0.55), floor=48, ceil=384, ftex='GRASS1', ctex='F_SKY', light=184,
                 lower='EARTHWAL')

    # ---- way back to the moor road (south)
    m.rect(960, -48, 1088, 0, floor=0, ceil=384, ftex='DIRT1', ctex='F_SKY', light=168,
           edges={3: exit_edge(2, 1)})
    m.rect(960, -96, 1088, -48, floor=0, ceil=384, ftex='DIRT1', ctex='F_SKY', light=168)

    # ---- west barrow: a passage into the cliff, steps down, the chamber
    cave = dict(ceil=104, ftex='STONEFLR', ctex='STONEFLR', light=144, wall='CRYPTWAL')
    m.rect(-192, 704, 0, 800, floor=0, **cave)
    stairs(m, -192, 704, -320, 800, 4, 0, -64, axis="x", ceil=104, ftex='STONEFLR', ctex='STONEFLR',
           light=136, wall='CRYPTWAL')
    wx, wy = barrow_chamber(m, -832, -320, 480, 1024, -64, 104)

    # ---- east barrow
    m.rect(2048, 704, 2240, 800, floor=0, **cave)
    stairs(m, 2240, 704, 2368, 800, 4, 0, -64, axis="x", ceil=104, ftex='STONEFLR', ctex='STONEFLR',
           light=136, wall='CRYPTWAL')
    ex, ey = barrow_chamber(m, 2368, 2880, 480, 1024, -64, 104)

    # ---- the great barrow (north): passage, steps, pillared antechamber,
    # the sealed door, and the way down to the tomb
    m.rect(960, 1792, 1088, 1984, floor=0, ceil=112, ftex='CBLSTONE', ctex='STONEFLR', light=152,
           wall='CRYPTWAL')
    stairs(m, 960, 1984, 1088, 2112, 4, 0, -64, ceil=112, ftex='STONEFLR', ctex='STONEFLR', light=144,
           wall='CRYPTWAL')
    pillars = [rectpts(x, y, x + 32, y + 32) for x in (912, 1104) for y in (2176, 2304, 2432)]
    m.rect(832, 2112, 1216, 2496, floor=-64, ceil=96, ftex='STONEFLR', ctex='STONEFLR', light=144,
           wall='CRYPTWAL', holes=pillars)
    door(m, 960, 2496, 1088, 2512, -64, ftex='STONEFLR')
    m.rect(960, 2512, 1088, 2704, floor=-64, ceil=48, ftex='STONEFLR', ctex='STONEFLR', light=128,
           wall='CRYPTWAL', edges={1: exit_edge(4, 0)})
    m.rect(960, 2704, 1088, 2752, floor=-64, ceil=48, ftex='STONEFLR', ctex='STONEFLR', light=128,
           wall='CRYPTWAL')

    # ---- things
    T = m.thing
    T(1024, 96, PLAYER1, angle=90)
    T(1024, 2420, PLAYER1, angle=270, args=(1,))
    # the fields
    T(700, 320, GHOUL, angle=90)
    T(1300, 700, GHOUL, angle=180)
    T(900, 1000, CULTIST, angle=270)
    T(1700, 900, GHOUL, angle=180, flags=skills(NOT_EASY))
    T(300, 1000, GHOUL, angle=0)
    T(1024, 1500, IMP, angle=270)
    T(1800, 1600, IMP, angle=180, flags=skills(NOT_EASY))
    T(250, 1600, CULTIST, angle=0, flags=skills(HARD))
    T(480, 520, VIAL)
    T(1480, 1280, MANA_BLUE)
    T(560, 1300, MANA_GREEN)
    # west barrow
    T(wx - 160, wy, KNIGHT, angle=0)
    T(wx + 120, wy + 180, GHOUL, angle=180)
    T(wx - 120, wy - 200, KNIGHT, angle=0, flags=skills(NOT_EASY))
    T(wx - 180, wy + 220, RELIC)
    T(wx + 160, wy - 220, GOLD)
    # east barrow
    T(ex + 160, ey, KNIGHT, angle=180)
    T(ex - 140, ey + 200, CULTIST, angle=0)
    T(ex + 180, ey - 220, RELIC)
    T(ex - 180, ey - 220, FLASK)
    # the great barrow's antechamber
    T(1024, 2300, KNIGHT, angle=270)
    T(880, 2440, KNIGHT, angle=270, flags=skills(NOT_EASY))
    T(1168, 2440, CULTIST, angle=270)
    T(1168, 2160, ARMOR)
    T(880, 2160, VIAL)
    return m
