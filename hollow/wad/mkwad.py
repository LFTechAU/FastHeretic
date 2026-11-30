#!/usr/bin/env python3
"""Build LYTEL.WAD (Lytelfort), the game's own data file, entirely from this folder:
procedural/placeholder art, synthesised sounds, composed music, maps.

    python3 mkwad.py [-o LYTEL.WAD] [--preview DIR]
"""
import argparse, os, struct, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import render3d, pal, tex, spr, gfx, sfx, mus, items, pickups, startup, portraits, monsters, fpweapons, characters, info as infomod   # noqa: E402
from lib.wad import Wad, patch, flat, raw                      # noqa: E402

# ------------------------------------------------------------------ textures
WALLS = {
    # name: (width, height, generator)
    'STONEBLK': (64, 128, lambda: tex.blocks(128, 64, 8, 2, 'cstone', seed=1)),
    'BRICKWAL': (64, 128, lambda: tex.blocks(128, 64, 16, 4, 'blood', mortar='wstone', seed=2, jitter=0.12, bevel=1) * 0.75 + tex.blocks(128, 64, 16, 4, 'wstone', seed=2, bevel=1) * 0.25),
    'CRYPTWAL': (64, 128, lambda: tex.crypt(128, 64)),
    'DOOR1':    (64, 128, lambda: tex.door(128, 64)),
    'DOORTRAK': (16, 128, lambda: tex.metal(128, 16, rivets=0)),
    'WOODWALL': (64, 128, lambda: tex.planks(128, 64, 4, seed=8)),
    'IRONWALL': (64, 64, lambda: tex.metal(64, 64)),
    'EARTHWAL': (64, 128, lambda: np.concatenate([tex.grass(seed=29)[:16], tex.dirt(seed=27),
                                                   tex.dirt(seed=28)[:48]], 0)),
    'SKY1':     (256, 128, lambda: tex.sky(128, 256)),
}
WALLS['SKY2'] = WALLS['SKY1']
for _k in (1, 2, 3):
    WALLS['SW%d_OFF' % _k] = (64, 128, (lambda k: lambda: tex.switch(k, False))(_k))
    WALLS['SW%d_ON' % _k] = (64, 128, (lambda k: lambda: tex.switch(k, True))(_k))
FLATS = {
    'CBLSTONE': lambda: tex.cobble(),
    'STONEFLR': lambda: tex.blocks(64, 64, 2, 2, 'cstone', seed=31, stagger=False),
    'GRASS1': lambda: tex.grass(),
    'DIRT1': lambda: tex.dirt(),
    'WOODFLR': lambda: tex.woodfloor(),
    'F_SKY': lambda: tex.ramp_rgb('blue', np.full((64, 64), 0.1)),
}
WATER = ['X_%03d' % i for i in range(1, 5)]
LAVA = ['X_%03d' % i for i in range(5, 9)]


def textures(w):
    pnames = list(WALLS)
    w.add('PNAMES', struct.pack('<i', len(pnames)) + b''.join(n.encode().ljust(8, b'\0') for n in pnames))
    body = []
    for n in pnames:
        tw, th, _ = WALLS[n]
        body.append(n.encode().ljust(8, b'\0') + struct.pack('<iHHiH', 0, tw, th, 0, 1)
                    + struct.pack('<hhHHH', 0, 0, pnames.index(n), 0, 0))
    # an empty first texture: texture 0 means 'no texture' to the engine
    body.insert(0, b'-NOTEX\0\0' + struct.pack('<iHHiH', 0, 64, 128, 0, 1) + struct.pack('<hhHHH', 0, 0, 0, 0, 0))
    offs, pos = [], 4 + 4 * len(body)
    for b in body:
        offs.append(pos)
        pos += len(b)
    w.add('TEXTURE1', struct.pack('<i', len(body)) + b''.join(struct.pack('<i', o) for o in offs) + b''.join(body))
    w.add('P_START')
    for n in pnames:
        tw, th, g = WALLS[n]
        w.add(n, patch(tex.q(g()), left=0, top=0))
    w.add('P_END')


def flats(w):
    w.add('F_START')
    for n, g in FLATS.items():
        w.add(n, flat(tex.q(g())))
    for i, n in enumerate(WATER):
        w.add(n, flat(tex.q(tex.liquid(i, 4, 'blue', base=0.18, span=0.3))))
    for i, n in enumerate(LAVA):
        w.add(n, flat(tex.q(tex.liquid(i, 4, 'fire', seed=28, base=0.35, span=0.5), 0)))
    w.add('F_END')


ANIMDEFS = """flat X_001
	pic 1 tics 8
	pic 2 tics 8
	pic 3 tics 8
	pic 4 tics 8
flat X_005
	pic 1 tics 6
	pic 2 tics 6
	pic 3 tics 6
	pic 4 tics 6
"""

SNDSEQ = """:Platform
	playuntildone	PlatformStart
	stopsound	PlatformStop
end
:PlatformMetal
	playuntildone	PlatformStartMetal
	stopsound	PlatformStop
end
:PlatformMetal2
	playuntildone	PlatformStartMetal
	stopsound	PlatformStop
end
:Silence
end
:Lava
	playrepeat	LavaMove
end
:Water
	playrepeat	WaterMove
end
:Ice
	playrepeat	IceStartMove
end
:Earth
	playrepeat	EarthStartMove
end
:DoorNormal
	play		DoorOpen
	stopsound	DoorCloseLight
end
:DoorHeavy
	play		DoorOpen
	stopsound	DoorCloseHeavy
end
:DoorMetal
	play		DoorOpenMetal
	stopsound	DoorCloseMetal
end
:DoorMetal2
	play		DoorOpenMetal
	stopsound	DoorCloseMetal
end
:DoorCreak
	play		DoorCreak
	stopsound	DoorCloseLight
end
:Wind
	playrepeat	Wind
end
"""

MAPINFO = """map 1 "Little Fort"
warptrans 1
next 2
cluster 1
sky1 SKY1 0

map 2 "The Moor Road"
warptrans 2
next 3
cluster 1
sky1 SKY1 0

map 3 "The Barrow Fields"
warptrans 3
next 4
cluster 1
sky1 SKY1 0

map 4 "The Barrow-Lord's Tomb"
warptrans 4
next 5
cluster 1
sky1 SKY1 0

map 5 "Abbey Gate"
warptrans 5
next 1
cluster 2
sky1 SKY1 0
"""


CLUS1MSG = """THE BARROW-LORD FALLS, AND THE DEAD
ON THE MOOR LIE STILL AGAIN.

BUT HIS BONES WERE NOT WHAT THE FOUNDERS
SEALED BENEATH LITTLE FORT. IN HIS TOMB
YOU FIND THE OLD WARDENS' MARK SCRATCHED
INTO THE STONE, AND A ROAD THAT RUNS ON
UNDER THE MOOR TOWARD THE ABBEY, WHERE
THE BELLS HAVE NOT RUNG FOR A MONTH.

WHATEVER IS WAKING BELOW THE HILL, IT
IS CALLING ITS SERVANTS HOME.
"""


def sound_tags():
    src = open(os.path.join(HERE, '..', 'src', 'sounds.c')).read()
    import re
    i = src.index('sfxinfo_t S_sfx')
    return [t for t in re.findall(r'\{\s*"(\w*)"', src[i:]) if t]


def ui(w):
    G = gfx
    # fonts: A small, AY small yellow, B big
    w.lumps += G.font('FONTA_S', lambda c: 'FONTA%02d' % (c - 32), 9, 'DejaVuSans-Bold.ttf', 'bone', 7)
    w.add('FONTA_E')
    w.lumps += G.font('FONTAY_S', lambda c: 'FONTAY%02d' % (c - 32), 9, 'DejaVuSans-Bold.ttf', 'gold', 7)
    w.add('FONTAY_E')
    w.lumps += G.font('FONTB_S', lambda c: 'FONTB%02d' % (c - 32), 15, 'DejaVuSerif-Bold.ttf', 'gold', 11, 0.25, 0.98)
    w.add('FONTB_E')
    w.lumps += G.digits(['IN%d' % i for i in range(10)], 11, 'DejaVuSerif-Bold.ttf', 'gold', 8)
    w.lumps += G.digits(['INRED%d' % i for i in range(10)], 11, 'DejaVuSerif-Bold.ttf', 'blood', 8)
    w.lumps += G.digits(['SMALLIN%d' % i for i in range(10)], 7, 'DejaVuSans-Bold.ttf', 'bone', 5)
    w.add('NEGNUM', patch(np.full((2, 5), pal.RAMP['gold'] + 10), left=0, top=-4))

    def P(name, img, left=0, top=0):
        w.add(name, patch(img, left, top))

    # status bar (placeholder layout matching the engine's coordinates)
    P('H2BAR', G.q(G.panel(66, 320, seed=1)))
    P('H2TOP', G.q(G.panel(66, 320, seed=1)[:27]))
    P('STATBAR', G.q(G.panel(38, 244, seed=2, light=0.25)))
    P('INVBAR', G.q(G.panel(38, 244, seed=3, light=0.22)))
    P('KEYBAR', G.q(G.panel(38, 244, seed=4, light=0.22)))
    P('LFEDGE', G.q(G.panel(7, 43, seed=5)))
    P('RTEDGE', G.q(G.panel(7, 43, seed=6)))
    P('SELECTBOX', G.q(G.box(32, 30, 'gold', 0.5)))
    P('ARTICLS', G.q(G.box(28, 28)))
    P('ARMCLS', G.q(G.box(9, 30)))
    P('MANACLS', G.q(G.box(9, 22)))
    for n, r, f in (('MANAVL1', 'blue', 1), ('MANAVL2', 'moss', 1), ('MANAVL1D', 'blue', 0.3), ('MANAVL2D', 'moss', 0.3)):
        P(n, G.orb(6, r, f))
    for n, r in (('MANADIM1', 'cstone'), ('MANADIM2', 'cstone'), ('MANABRT1', 'blue'), ('MANABRT2', 'moss')):
        P(n, G.q(tex.ramp_rgb(r, np.full((8, 8), 0.5))))
    for n in ('INVGEML1', 'INVGEML2', 'INVGEMR1', 'INVGEMR2'):
        P(n, G.orb(3, 'blood'))
    P('KILLS', G.q(G.box(8, 30)))
    adv = np.full((14, 90), -1, np.int32)
    G.text_on(adv, 'LFTECH', 45, 0, 11, 'gold')
    P('ADVISOR', adv)
    # status bar: orbs, panel, experience bar pieces (sb_bar.c HM_DrawBar)
    for lv in range(25):
        P('HMLF%02d' % lv, G.hud_orb(lv, 'blood'))
        P('HMMF%02d' % lv, G.hud_orb(lv, 'blue'))
    P('HMBAR', G.hud_bar())
    for n, d in portraits.build():      # hero portraits, bar and hero screen (lib/portraits.py)
        w.add(n, d)
    # the hero screen's frame (mn_menu.c DrawHeroMenu: frame 196,38, portrait 200,42)
    FW, FH = portraits.BW + 8, portraits.BH + 8
    fr = np.zeros((FH, FW, 3)) + np.array([6.0, 5, 5])
    for i, t in enumerate((0.85, 0.55, 0.3)):
        fr[i, i:FW - i] = fr[FH - 1 - i, i:FW - i] = tex.ramp_rgb('gold', t)
        fr[i:FH - i, i] = fr[i:FH - i, FW - 1 - i] = tex.ramp_rgb('gold', t)
    P('HMPFRAME', G.q(fr, 0))
    P('HMXP4', G.q(tex.ramp_rgb('gold', np.array([[0.85] * 4, [0.55] * 4]))))
    P('HMXP1', G.q(tex.ramp_rgb('gold', np.array([[0.85], [0.55]]))))
    # character screen panel (rpg.c draws it at 56,16)
    chp = G.panel(100, 208, seed=12, light=0.2)
    chp[:, :2] = tex.ramp_rgb('gold', 0.5)
    chp[:, -2:] = tex.ramp_rgb('gold', 0.2)
    P('HMCHAR', G.q(chp))
    # drop-down console (console.c): a tiling dark strip and a gold edge
    cst = tex.ramp_rgb('cstone', 0.07 + tex.noise(10, 320, (1, 40), seed=77) * 0.05)
    P('HMCONST', G.q(cst, 2))
    cbt = np.stack([tex.ramp_rgb('gold', np.full(320, v)) for v in (0.75, 0.45, 0.15)])
    P('HMCONBT', G.q(cbt, 0))
    P('PAUSED', G.text_on(np.full((24, 120), -1, np.int32), 'PAUSED', 60, 0, 18))
    P('ARTIBOX', G.q(G.box(28, 28, 'cstone', 0.05)))
    for s in ('wpslot0', 'wpslot1', 'wpslot2', 'wpfull0', 'wpfull1', 'wpfull2'):
        P(s.upper(), G.q(G.box(30, 60)))
    for k in (1, 2, 3):
        for c in 'FCM':
            P('WPIECE%s%d' % (c, k), G.q(G.box(30, 20, 'gold', 0.4)))
    for c in ('CHAIN', 'CHAIN2', 'CHAIN3'):
        P(c, G.q(tex.ramp_rgb('gold', np.full((5, 256), 0.4))))
    for i in range(24):
        P('LIFEGM%02d' % i if i else 'LIFEGEM', G.orb(3, ['blue', 'blood', 'gold', 'moss', 'arcane', 'fire', 'gray', 'ice'][i % 8]))
    for i in range(1, 12):
        P('KEYSLOT%X' % i if i > 9 else 'KEYSLOT%d' % i, G.q(G.box(18, 12, 'gold', 0.5)))
    for i in range(1, 5):
        P('ARMSLOT%d' % i, G.q(G.box(18, 24, 'cstone', 0.5)))
    for n in ('USEARTIA', 'USEARTIB', 'USEARTIC', 'USEARTID', 'USEARTIE'):
        P(n, G.orb(12, 'gold', 0.6))
    for n in ('TELEICON', 'SAVEICON', 'LOADICON'):
        P(n, G.q(G.panel(24, 100, seed=7)), left=0, top=0)
    for base in ('SPFLY', 'SPMINO', 'SPBOOT', 'SPSHLD'):
        for i in range(16):
            P('%s%d' % (base, i), G.orb(7, 'gold', (i + 1) / 16))
    for i, n in enumerate(['ARTIINVU', 'ARTIPTN2', 'ARTISPHL', 'ARTIHRAD', 'ARTISUMN', 'ARTITRCH', 'ARTIPORK',
                           'ARTISOAR', 'ARTIBLST', 'ARTIPSBG', 'ARTITELO', 'ARTISPED', 'ARTIBMAN', 'ARTIBRAC',
                           'ARTIATLP', 'ARTISKLL', 'ARTIBGEM', 'ARTIGEMR', 'ARTIGEMG', 'ARTIGMG2', 'ARTIGEMB',
                           'ARTIGMB2', 'ARTIBOK1', 'ARTIBOK2', 'ARTISKL2', 'ARTIFWEP', 'ARTICWEP', 'ARTIMWEP',
                           'ARTIGEAR', 'ARTIGER2', 'ARTIGER3', 'ARTIGER4']):
        P(n, G.orb(10, spr.RAMPS[i % len(spr.RAMPS)]))
    # border around a reduced view
    for n, (hh, ww) in {'BORDT': (4, 16), 'BORDB': (4, 16), 'BORDL': (16, 4), 'BORDR': (16, 4),
                        'BORDTL': (4, 4), 'BORDTR': (4, 4), 'BORDBL': (4, 4), 'BORDBR': (4, 4)}.items():
        P(n, G.q(tex.ramp_rgb('gold', np.full((hh, ww), 0.35))))
    w.add('F_022', flat(tex.q(tex.blocks(64, 64, 4, 2, 'cstone', seed=77) * 0.6)))  # view border fill
    # menu
    title = np.full((56, 260), -1, np.int32)
    G.text_on(title, 'LYTELFORT', 130, 10, 30, 'gold')
    P('M_HTIC', title)
    P('M_FSLOT', G.q(G.box(18, 180)))
    P('M_SLCTR1', G.orb(7, 'fire'), left=0, top=0)
    P('M_SLCTR2', G.orb(7, 'blood'), left=0, top=0)
    P('M_SLDLT', G.q(G.box(14, 8, 'gold', 0.4)))
    P('M_SLDRT', G.q(G.box(14, 8, 'gold', 0.4)))
    P('M_SLDMD1', G.q(G.box(14, 8)))
    P('M_SLDMD2', G.q(G.box(14, 8)))
    P('M_SLDKB', G.orb(6, 'gold'))
    for i in range(7):
        P('HMORB%d' % i, G.orb(9, 'fire', 0.3 + i * 0.1))
    for c, rr in zip('FCM', ('blood', 'swamp', 'arcane')):
        P('M_%sBOX' % c, G.q(G.box(84, 70, 'cstone', 0.15)))
        # the class screen's walking hero: the real player model, front view
        fn = characters.TABLE[{'F': 'PLAY', 'C': 'CLER', 'M': 'MAGE'}[c]][0]
        for k in range(4):
            img = render3d.render(monsters.frame_prims(fn, 'walk', k / 4.0, seed=65 + k), 1, 46, 72)
            P('M_%sWALK%d' % (c, k + 1), img)
    # full-screen pictures
    w.add('TITLE', raw(startup.title320()))         # the loading-screen art, in the game palette
    # the Info pages: mn_menu.c shows the three lumps straight after TITLE
    for n, page in (('HELP1', 'help1'), ('HELP2', 'help2'), ('CREDIT', 'credit')):
        w.add(n, raw(info_page(page)))
    w.add('MENUBG', raw(gfx.fullscreen('title')))
    for n in ('INTERPIC', 'FINALE1', 'FINALE2', 'FINALE3'):
        w.add(n, raw(gfx.fullscreen('interpic' if n == 'INTERPIC' else 'credit', seed=len(n))))
    w.add('AUTOPAGE', raw(gfx.fullscreen('autopage')))
    w.add('TALLYTOP', patch(G.q(G.panel(20, 200, seed=9)), 0, 0))
    w.add('TALLYLFT', patch(G.q(G.panel(100, 20, seed=10)), 0, 0))
    for i in range(1, 4):
        w.add('WIN%dMSG' % i, b'THE DARKNESS BELOW THE ABBEY IS BROKEN.\n\nFOR NOW.\n')
    for i in range(2, 6):
        w.add('CLUS%dMSG' % i, b'THE PATH LEADS DEEPER\nUNDER THE HILL.\n')


INFO_PAGES = {
    'help1': ('HOW TO PLAY', [
        ('ARROWS / MOUSE', 'move and turn'), ('CTRL / MOUSE 1', 'attack'),
        ('SPACE', 'open doors, use'), ('ALT + ARROWS', 'step sideways'),
        ('SHIFT', 'run'), ('1 - 4', 'choose a weapon'),
        ('[ ]  ENTER', 'pick and use an item'), ('C', 'character, stat points'),
        ('TAB', 'map'), ('F2 / F3', 'save / load'), ('~ KEY', 'console (cheats)'),
    ]),
    'help2': ('THE HEROES', [
        ('WARDEN', 'axe, shield: Garrow, Elswyth'),
        ('HEXBLADE', 'knives, crossbow: Rook, Wren'),
        ('EMBERWRIGHT', 'fire, frost: Morwen, Ysolde'),
        ('', ''),
        ('EXPERIENCE', 'kills raise your level'),
        ('STAT POINTS', 'five each level, on C'),
        ('RELICS', 'magic, rare and unique finds'),
        ('LITTLE FORT', 'your home: safe, no monsters'),
    ]),
    'credit': ('LYTELFORT', [
        ('', 'the little fort on the moor'), ('', ''),
        ('GAME', 'LFTech'), ('ENGINE', 'FastHexen (GPL), LFTech'),
        ('ART AND SOUND', 'all made for this game'),
        ('FM INSTRUMENTS', 'Freedoom GENMIDI (BSD)'), ('', ''),
        ('', 'a development test build'),
    ]),
}


def info_page(page):
    img = gfx.fullscreen('credit', seed=len(page) * 3)
    img = (img * 0 + img).astype(np.int32)
    title, rows = INFO_PAGES[page]
    gfx.text_on(img, title, 160, 12, 22, 'gold')
    y = 44
    for k, v in rows:
        if k:
            gfx.text_on(img, k, 118, y, 10, 'gold', center=False, right=True)
        if v:
            gfx.text_on(img, v, 126 if k else 160, y, 10, 'bone', fontfile='DejaVuSerif.ttf', center=not k)
        y += 12 if len(rows) > 9 else 15
    gfx.text_on(img, 'ENTER: next page    ESC: back', 160, 186, 8, 'cstone', fontfile='DejaVuSans.ttf')
    return img


def build(out, preview=None):
    w = Wad()
    w.add('PLAYPAL', pal.playpal())
    w.add('COLORMAP', pal.colormap())
    w.add('FOGMAP', pal.colormap(fog=(96, 100, 112)))
    w.add('TINTTAB', pal.tinttab())
    for i, t in enumerate(pal.translations()):
        w.add('TRANTBL%X' % i if i < 16 else 'TRANTBL' + chr(ord('G') + i - 16), t)
    w.add('HMDUMMY', patch(np.zeros((1, 1), np.int32)))
    w.add('GENMIDI', open(os.path.join(HERE, 'freedoom', 'GENMIDI'), 'rb').read())
    w.add('DMXGUS', open(os.path.join(HERE, 'freedoom', 'DMXGUS'), 'rb').read())
    # sound volume by distance (MAX_SND_DIST 2025): full to 160, then falls off
    d = np.arange(2025)
    w.add('SNDCURVE', np.where(d < 160, 127, np.clip(127 * (1 - (d - 160) / 1865.0), 0, 127)).astype(np.uint8).tobytes())
    w.add('STARTUP', startup.lump()[0])    # 640x480x16 loading screen (lib/startup.py)
    w.add('MAPINFO', MAPINFO.encode())
    w.add('ANIMDEFS', ANIMDEFS.encode())
    w.add('SNDSEQ', SNDSEQ.encode())
    # sounds
    tags = sound_tags()
    sndinfo, sl = sfx.build(tags)
    sndinfo += '\n$MAP 1 HMFORT\n$MAP 2 HMMOOR\n$MAP 3 HMMOOR\n$MAP 4 HMCRYPT\n$MAP 5 HMCRYPT\n'
    w.add('SNDINFO', sndinfo.encode())
    for n, d in sl:
        w.add(n, d)
    # music
    w.add('HMTITLE', mus.title_theme())
    w.add('HMFORT', mus.fort_theme())
    w.add('HMMOOR', mus.moor_theme())
    w.add('HMCRYPT', mus.crypt_theme())
    for alias in ('HUB', 'HALL', 'ORB', 'CHESS', 'DEFSONG'):
        w.add(alias, mus.crypt_theme())
    ui(w)
    # maps
    sys.path.insert(0, os.path.join(HERE, 'maps'))
    import importlib
    for i in range(1, 6):
        for n, d in importlib.import_module('map%02d' % i).build().build():
            w.add(n, d)
    w.add('CLUS1MSG', CLUS1MSG.encode())
    textures(w)
    # title-screen demos, recorded with the dev bot (hollow/src/hmbot.c, demos/README)
    for i in (1, 2, 3):
        fn = os.path.join(HERE, 'demos', 'DEMO%d.LMP' % i)
        if os.path.exists(fn):
            w.add('DEMO%d' % i, open(fn, 'rb').read())
    # sprites
    inf = infomod.load()
    w.add('S_START')
    own = (items.build() + pickups.build() + monsters.build() + characters.build() +
           fpweapons.build(fpweapons.states_from_info(inf)))
    for n, d in own:
        w.add(n, d)
    skip = pickups.names() | monsters.names() | fpweapons.names() | characters.names()
    for n, d in spr.build(infomod, inf, set(n for n, _ in own), skip=skip):
        w.add(n, d)
    w.add('S_END')
    flats(w)
    w.write(out)
    print('wrote %s: %d lumps, %d bytes' % (out, len(w.lumps), os.path.getsize(out)))
    if preview:
        os.makedirs(preview, exist_ok=True)
        pal.preview(os.path.join(preview, 'palette.png'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('-o', default=os.path.join(HERE, 'LYTEL.WAD'))
    ap.add_argument('--preview')
    a = ap.parse_args()
    build(a.o, a.preview)
