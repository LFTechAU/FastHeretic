"""MAP06: the engine test map. Shows what the Lytelfort engine can do that
the Doom-format maps cannot: a room built on top of another room (layers),
and sloped floors and ceilings (fslope/cslope = three (x, y, z) points)."""
from lib.mapgen import Map, rectpts


def build():
    m = Map('MAP06')
    # ground floor hall (layer 0) with a pillar
    a = m.rect(0, 0, 512, 512, floor=0, ceil=128, ftex='WOODFLR', ctex='STONEFLR', light=176,
               wall='BRICKWAL', holes=[rectpts(224, 224, 288, 288)])
    a.layer = 0
    # the ramp east: a sloped floor and ceiling climbing 144 units
    r = m.rect(512, 192, 896, 320, floor=0, ceil=128, ftex='CBLSTONE', ctex='STONEFLR', light=160,
               wall='STONEBLK')
    r.fslope = ((512, 192, 0), (512, 320, 0), (896, 192, 144))
    r.cslope = ((512, 192, 128), (512, 320, 128), (896, 192, 272))
    r.layer = 0
    # the landing joins both layers
    lnd = m.rect(896, 192, 1024, 512, floor=144, ceil=304, ftex='STONEFLR', ctex='STONEFLR',
                 light=192, wall='STONEBLK')
    lnd.layer = (0, 1)
    # the corridor back west, one storey up
    c = m.rect(512, 384, 896, 512, floor=160, ceil=288, ftex='WOODFLR', ctex='WOODFLR', light=168,
               wall='WOODWALL')
    c.layer = 1
    # the upper room, directly over the hall, open to the sky, with a sloped dais
    b = m.rect(0, 0, 512, 512, floor=160, ceil=416, ftex='CBLSTONE', ctex='F_SKY', light=200,
               wall='STONEBLK', holes=[rectpts(64, 64, 192, 192)])
    b.layer = 1
    d = m.rect(64, 64, 192, 192, floor=160, ceil=416, ftex='STONEFLR', ctex='F_SKY', light=208,
               wall='STONEBLK')
    d.fslope = ((192, 64, 160), (192, 192, 160), (64, 64, 208))
    d.layer = 1
    m.thing(256, 96, 1, angle=90)
    return m
