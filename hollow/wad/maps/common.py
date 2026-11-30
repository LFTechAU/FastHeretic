"""Shared pieces for Little Fort's maps."""
from lib.mapgen import Map, rectpts, spac, SPAC_USE, SPAC_CROSS, ML_REPEAT, ML_DONTPEGBOTTOM, \
    DEFAULT_THING

# Hexen thing numbers (engine actors, reskinned)
PLAYER1 = 1
GHOUL = 10030          # Grave Ghoul (Ettin)
IMP = 10060            # Ember Imp (Afrit)
KNIGHT = 107           # Barrow Knight (Centaur)
CAPTAIN = 115          # Barrow-Lord (Centaur leader)
CULTIST = 114          # Ash Cultist (Bishop)
VIAL = 81
FLASK = 82
MANA_BLUE = 122
MANA_GREEN = 124
TORCH = 54
ARMOR = 8005

DOOR_RAISE = 12
NEWMAP = 74            # Teleport_NewMap(map, position)

# only on easy / medium+ / hard
EASY = 1
NORMAL = 2
HARD = 4
NOT_EASY = NORMAL | HARD


def skills(mask):
    return (DEFAULT_THING & ~7) | mask


def door(m, x0, y0, x1, y1, floor, horizontal=True, tex='DOOR1', light=128, ctex='STONEFLR',
         ftex='CBLSTONE'):
    """a door sector between two rooms; horizontal = the door runs along x"""
    use = dict(special=DOOR_RAISE, args=(0, 16, 150), flags=spac(SPAC_USE) | ML_REPEAT,
               upper=tex, face='out')
    jamb = dict(flags=ML_DONTPEGBOTTOM, mid='DOORTRAK')
    edges = {1: use, 3: use, 0: jamb, 2: jamb} if horizontal else {0: use, 2: use, 1: jamb, 3: jamb}
    return m.rect(x0, y0, x1, y1, floor=floor, ceil=floor, ftex=ftex, ctex=ctex,
                  light=light, wall='DOORTRAK', edges=edges)


def exit_edge(mapnum, pos=0):
    """an edge that takes the player to another map when walked over"""
    return dict(special=NEWMAP, args=(mapnum, pos), flags=spac(SPAC_CROSS) | ML_REPEAT)


def stairs(m, x0, y0, x1, y1, n, f0, f1, axis='y', **k):
    """n steps from floor f0 at (x0,y0) side to f1 at the far side"""
    out = []
    for i in range(n):
        f = round(f0 + (f1 - f0) * (i + 1) / (n + 1))
        if axis == 'y':
            a, b = y0 + (y1 - y0) * i // n, y0 + (y1 - y0) * (i + 1) // n
            out.append(m.rect(x0, min(a, b), x1, max(a, b), floor=f, **k))
        else:
            a, b = x0 + (x1 - x0) * i // n, x0 + (x1 - x0) * (i + 1) // n
            out.append(m.rect(min(a, b), y0, max(a, b), y1, floor=f, **k))
    return out
