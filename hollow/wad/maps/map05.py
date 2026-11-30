"""MAP05 'Abbey Gate' (start of Act 2) - moor courtyard, the abbey hall, stairs
down to a flooded crypt. Placeholder layout for engine testing."""
from lib.mapgen import DEFAULT_THING, Map, rectpts, spac, SPAC_USE, ML_REPEAT, ML_DONTPEGBOTTOM

# Hexen thing numbers (engine actors, renamed/reskinned later)
PLAYER1 = 1
ETTIN = 10030
AFRIT = 10060
VIAL = 81
MANA_BLUE = 122
MANA_GREEN = 124
TORCH = 54

DOOR_RAISE = 12


def door(m, x0, y0, x1, y1, floor, tex='DOOR1', horizontal=True):
    """a door sector between two rooms; horizontal = the door runs along x"""
    use = dict(special=DOOR_RAISE, args=(0, 16, 150), flags=spac(SPAC_USE) | ML_REPEAT,
               upper=tex, face='out')
    jamb = dict(flags=ML_DONTPEGBOTTOM, mid='DOORTRAK')
    # rect edges: 0 left, 1 top, 2 right, 3 bottom
    edges = {1: use, 3: use, 0: jamb, 2: jamb} if horizontal else {0: use, 2: use, 1: jamb, 3: jamb}
    return m.rect(x0, y0, x1, y1, floor=floor, ceil=floor, ftex='WOODFLR', ctex='STONEFLR',
                  light=128, wall='DOORTRAK', edges=edges)


def build():
    m = Map('MAP05')
    # moor courtyard under the night sky
    m.sector([(0, 0), (0, 768), (320, 768), (320, 384), (448, 384), (448, 768), (768, 768), (768, 0)],
             floor=0, ceil=256, ftex='GRASS1', ctex='F_SKY', light=176, wall='STONEBLK')
    # a raised cobbled path in the courtyard
    m.rect(320, 384, 448, 768, floor=4, ceil=256, ftex='CBLSTONE', ctex='F_SKY', light=176)
    # the gate porch: a low stone arch in front of the door
    m.rect(320, 768, 448, 800, floor=8, ceil=136, ftex='CBLSTONE', ctex='STONEFLR', light=160)
    # the abbey hall
    m.rect(128, 816, 640, 1328, floor=8, ceil=192, ftex='WOODFLR', ctex='STONEFLR', light=176,
           wall='BRICKWAL')
    door(m, 320, 800, 448, 816, 8)
    # stairs down to the crypt
    for i in range(4):
        y = 1328 + i * 24
        m.rect(320, y, 448, y + 24, floor=-16 - i * 24, ceil=160 - i * 24, ftex='STONEFLR',
               ctex='STONEFLR', light=160 - i * 4, wall='CRYPTWAL')
    # the flooded crypt
    m.rect(192, 1424, 576, 1808, floor=-96, ceil=64, ftex='STONEFLR', ctex='STONEFLR', light=144,
           wall='CRYPTWAL', holes=[rectpts(288, 1536, 480, 1712)])
    m.rect(288, 1536, 480, 1712, floor=-112, ceil=64, ftex='X_001', ctex='STONEFLR', light=144,
           wall='CRYPTWAL')

    import os
    st = os.environ.get('HM_START')   # 'x,y,angle' for test screenshots
    sx, sy, sa = map(int, st.split(',')) if st else (384, 96, 90)
    m.thing(sx, sy, PLAYER1, angle=sa)
    m.thing(150, 600, ETTIN, angle=0)
    m.thing(620, 620, ETTIN, angle=180)
    m.thing(260, 1100, AFRIT, angle=270)
    m.thing(520, 1100, AFRIT, angle=270)
    m.thing(250, 1500, ETTIN, angle=90)
    m.thing(520, 1760, ETTIN, angle=270)
    # each class finds its second weapon on the cobbled path
    base = DEFAULT_THING & ~(32 | 64 | 128)
    m.thing(384, 300, 8010, angle=90, flags=base | 32)     # Warden: bearded axe
    m.thing(384, 300, 10, angle=90, flags=base | 64)       # Hexblade: heavy crossbow
    m.thing(384, 300, 53, angle=90, flags=base | 128)      # Emberwright: frost shards
    m.thing(384, 1000, VIAL)
    m.thing(200, 900, MANA_BLUE)
    m.thing(560, 900, MANA_GREEN)
    m.thing(384, 1460, VIAL)
    for x, y in ((140, 840), (628, 840), (140, 1316), (628, 1316)):
        m.thing(x, y, TORCH)
    return m
