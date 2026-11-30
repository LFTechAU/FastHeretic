"""MAP04 'The Barrow-Lord's Tomb': under the great barrow. A long gallery of
burial niches, a pillared hall with a flooded side crypt, and the Barrow-
Lord's own chamber. Past his bier, the old road runs on toward the abbey."""
from lib.mapgen import Map, rectpts
from common import *

RELIC = 9101
GOLD = 9100


def build():
    m = Map('MAP04')
    crypt = dict(ftex='STONEFLR', ctex='STONEFLR', wall='CRYPTWAL')

    # ---- landing at the foot of the barrow stairs, and the way back up
    m.rect(896, 0, 1152, 256, floor=0, ceil=128, light=152, **crypt)
    m.rect(960, -48, 1088, 0, floor=0, ceil=128, light=144, edges={3: exit_edge(3, 1)}, **crypt)
    m.rect(960, -96, 1088, -48, floor=0, ceil=128, light=144, **crypt)

    # ---- the gallery of niches
    m.rect(960, 256, 1088, 1280, floor=0, ceil=160, light=144, **crypt)
    niches = []
    for i in range(5):
        y = 320 + i * 192
        niches.append((896, y))
        niches.append((1088, y))
        m.rect(896, y, 960, y + 96, floor=8, ceil=96, light=120, **crypt)
        m.rect(1088, y, 1152, y + 96, floor=8, ceil=96, light=120, **crypt)

    # ---- down into the pillared hall
    stairs(m, 960, 1280, 1088, 1344, 2, 0, -32, ceil=160, light=144, **crypt)
    pillars = [rectpts(x, y, x + 48, y + 48) for x in (768, 1000, 1232) for y in (1472, 1760)]
    m.rect(640, 1344, 1408, 1984, floor=-32, ceil=192, light=160, holes=pillars, **crypt)

    # ---- the flooded crypt off the west side of the hall
    m.rect(576, 1600, 640, 1728, floor=-32, ceil=120, light=144, **crypt)
    m.rect(192, 1472, 576, 1856, floor=-48, ceil=120, ftex='X_001', ctex='STONEFLR', light=136,
           wall='CRYPTWAL', holes=[rectpts(320, 1600, 448, 1728)])
    m.rect(320, 1600, 448, 1728, floor=-24, ceil=120, ftex='CBLSTONE', ctex='STONEFLR', light=168,
           wall='CRYPTWAL')

    # ---- the Barrow-Lord's chamber
    door(m, 960, 1984, 1088, 2000, -32, ftex='STONEFLR')
    m.rect(704, 2000, 1344, 2640, floor=-32, ceil=256, light=152,
           holes=[rectpts(896, 2448, 1152, 2576)], **crypt)
    m.rect(896, 2448, 1152, 2576, floor=-16, ceil=256, ftex='CBLSTONE', ctex='STONEFLR', light=192,
           wall='STONEBLK')
    # past the bier the old road climbs on toward the abbey (end of Act 1)
    m.rect(960, 2640, 1088, 2736, floor=-32, ceil=96, light=136, edges={1: exit_edge(5, 0)}, **crypt)
    m.rect(960, 2736, 1088, 2784, floor=-32, ceil=96, light=128, **crypt)

    # ---- things
    T = m.thing
    T(1024, 96, PLAYER1, angle=90)
    for x, y in ((912, 40), (1136, 40)):
        T(x, y, TORCH)
    # the dead wake in their niches as you pass
    who = [GHOUL, KNIGHT, GHOUL, CULTIST, KNIGHT, GHOUL, GHOUL, KNIGHT, CULTIST, KNIGHT]
    for i, ((x, y), w) in enumerate(zip(niches, who)):
        T(x + 32, y + 48, w, angle=0 if x < 960 else 180,
          flags=skills(NOT_EASY) if i % 3 == 2 else skills(EASY | NORMAL | HARD))
    T(1024, 700, VIAL)
    # the pillared hall
    T(800, 1650, IMP, angle=0)
    T(1250, 1650, IMP, angle=180)
    T(1024, 1900, KNIGHT, angle=270)
    T(700, 1900, CULTIST, angle=0, flags=skills(NOT_EASY))
    T(1350, 1400, MANA_BLUE)
    T(700, 1400, MANA_GREEN)
    # the flooded crypt hides a relic on its island
    T(384, 1664, RELIC)
    T(260, 1520, GHOUL, angle=0)
    T(500, 1800, GHOUL, angle=180, flags=skills(NOT_EASY))
    T(384, 1700, FLASK)
    # the Barrow-Lord and his guard
    T(1024, 2512, CAPTAIN, angle=270)
    T(840, 2300, KNIGHT, angle=270)
    T(1208, 2300, KNIGHT, angle=270)
    T(1024, 2200, KNIGHT, angle=270, flags=skills(HARD))
    T(780, 2560, CULTIST, angle=0, flags=skills(NOT_EASY))
    T(1270, 2560, CULTIST, angle=180, flags=skills(HARD))
    T(960, 2540, GOLD)
    T(1088, 2540, RELIC)
    T(1300, 2060, ARMOR)
    for x, y in ((720, 2620), (1328, 2620), (720, 2020), (1328, 2020)):
        T(x, y, TORCH)
    return m
