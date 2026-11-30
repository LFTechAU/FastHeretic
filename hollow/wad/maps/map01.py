"""MAP01 'Little Fort': the hill-fort on the edge of the moor, the home base
of Act 1. Gatehouse to the south (out to the moor road), the keep to the
north, the chapel to the west, the smithy to the east, the waystone and the
well in the courtyard. No monsters: the fort is safe ground."""
from lib.mapgen import Map, rectpts
from common import *


def build():
    m = Map('MAP01')
    # ---- courtyard: the hilltop inside the walls, with the inner buildings
    # cut out as holes and corner towers left solid
    towers = [rectpts(32, 32, 192, 192), rectpts(1344, 32, 1504, 192)]
    chapel_out = rectpts(176, 384, 464, 816)
    smithy = rectpts(1184, 400, 1408, 704)
    plaza = rectpts(640, 448, 896, 704)
    well = rectpts(1024, 224, 1088, 288)
    beds = [rectpts(256, 896, 448, 1024), rectpts(1088, 896, 1280, 1024)]
    m.sector(rectpts(0, 0, 1536, 1088), floor=0, ceil=320, ftex='GRASS1', ctex='F_SKY',
             light=168, wall='STONEBLK',
             holes=towers + [chapel_out, smithy, plaza, well] + beds)
    # garden beds of dark earth
    for b in beds:
        m.sector(b, floor=0, ceil=320, ftex='DIRT1', ctex='F_SKY', light=160)

    # ---- waystone plaza with the standing stone in the middle
    m.sector(plaza, floor=4, ceil=320, ftex='CBLSTONE', ctex='F_SKY', light=176,
             holes=[rectpts(752, 560, 784, 592)])
    m.rect(752, 560, 784, 592, floor=96, ceil=320, ftex='STONEFLR', ctex='F_SKY', light=255,
           wall='IRONWALL')

    # ---- the well
    m.sector(well, floor=-12, ceil=320, ftex='X_001', ctex='F_SKY', light=168, wall='STONEBLK')

    # ---- chapel (west): stone hall with a raised altar end
    m.rect(192, 400, 448, 800, floor=8, ceil=224, ftex='STONEFLR', ctex='STONEFLR', light=144,
           wall='BRICKWAL', holes=[rectpts(224, 720, 416, 784)])
    m.rect(224, 720, 416, 784, floor=24, ceil=224, ftex='CBLSTONE', ctex='STONEFLR', light=200,
           wall='BRICKWAL')
    door(m, 448, 560, 464, 624, 8, horizontal=False)

    # ---- smithy (east): a low open-sided forge shed with the hearth
    m.sector(smithy, floor=0, ceil=112, ftex='DIRT1', ctex='WOODFLR', light=176, wall='WOODWALL',
             holes=[rectpts(1312, 480, 1392, 624)])
    m.rect(1312, 480, 1392, 624, floor=32, ceil=112, ftex='X_005', ctex='WOODFLR', light=240,
           wall='STONEBLK')

    # ---- keep (north): steps, a door, the great hall with the lord's dais
    m.rect(704, 1088, 832, 1120, floor=8, ceil=320, ftex='CBLSTONE', ctex='F_SKY', light=168)
    door(m, 704, 1120, 832, 1136, 16)
    m.rect(512, 1136, 1024, 1536, floor=16, ceil=200, ftex='WOODFLR', ctex='STONEFLR', light=152,
           wall='BRICKWAL', holes=[rectpts(640, 1408, 896, 1504)])
    m.rect(640, 1408, 896, 1504, floor=32, ceil=200, ftex='STONEFLR', ctex='STONEFLR', light=184,
           wall='BRICKWAL')

    # ---- gatehouse (south) and the road out to the moor
    m.rect(704, -160, 832, 0, floor=0, ceil=128, ftex='CBLSTONE', ctex='STONEFLR', light=136,
           wall='STONEBLK')
    door(m, 704, -176, 832, -160, 0)
    m.rect(672, -512, 864, -176, floor=0, ceil=320, ftex='DIRT1', ctex='F_SKY', light=168,
           wall='STONEBLK', edges={3: exit_edge(2, 0)})
    m.rect(672, -560, 864, -512, floor=0, ceil=320, ftex='DIRT1', ctex='F_SKY', light=168)

    # ---- things
    m.thing(768, 1000, PLAYER1, angle=270)               # start: keep steps, facing the gate
    m.thing(768, -400, PLAYER1, angle=90, args=(1,))     # back from the moor road
    for x, y in ((528, 1300), (1008, 1300), (528, 1500), (1008, 1500), (208, 600), (432, 600),
                 (720, -16), (816, -16)):
        m.thing(x, y, TORCH)
    m.thing(320, 760, VIAL)
    m.thing(1240, 460, ARMOR)
    # the smith has a second weapon ready for each class
    base = DEFAULT_THING & ~(32 | 64 | 128)
    m.thing(1250, 600, 8010, angle=180, flags=base | 32)     # Warden: bearded axe
    m.thing(1250, 600, 10, angle=180, flags=base | 64)       # Hexblade: hand crossbow
    m.thing(1250, 600, 53, angle=180, flags=base | 128)      # Emberwright: frost shards
    return m
