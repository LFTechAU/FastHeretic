# Hollow (working title)

Mike's own original first-person action RPG for DOS: a gothic dungeon crawl
in the spirit of Diablo II (classes, XP and levels, random loot, gems), built
on the FastHexen engine so it runs well on a 486.

Everything in the game data is original and generated from this folder:

- `src/` the game code, forked from FastHexen's `hexen/` (GPL, see
  `src/license.txt`). Shared FastHeretic files in `../heretic/` are used as-is.
- `wad/mkwad.py` builds `HOLLOW.WAD`: palette, light tables, procedural
  textures and flats, placeholder sprites, fonts and status bar, synthesised
  sounds, composed music (MUS) and the maps in `wad/maps/`.
- `wad/freedoom/` GENMIDI and DMXGUS instrument banks from Freedoom
  (BSD licence, `COPYING.txt`) for FM/GUS music until our own bank exists.

No data from Hexen, Heretic, Doom or any other commercial game is used.

## Build

    python3 hollow/wad/mkwad.py                 # -> hollow/wad/HOLLOW.WAD (needs numpy, pillow, zdbsp)
    ./buildhm.sh 486 13h                        # -> build/hm486-13h/hm13h4.exe (OpenWatcom 2)
    HMDEFS=-dHOLLOW_DEVLUMPS ./buildhm.sh ...   # development build: missing lumps go to MISSING.TXT
    ./bind.sh build/hm486-13h/hm13h4.exe        # bind DOS/32A

Run `HM13H4.EXE` (renamed HOLLOW.EXE) next to `HOLLOW.WAD`.
