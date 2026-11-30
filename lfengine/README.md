# Lytelfort engine (prototype)

Lytelfort's own DOS engine, built alongside the current game (which runs on
FastHexen in `hollow/`). Everything here is new code: nothing comes from the
Doom/Heretic/Hexen sources.

* **Renderer** (`src/render.c`): sectors are convex rooms joined by portals.
  Drawing starts in the viewer's sector and walks through portals front to
  back, narrowing each screen column's open range, so nothing is overdrawn.
  That gives rooms over rooms and sloped floors/ceilings for free. Floors and
  ceilings are merged into visplanes and drawn as spans; wall columns and
  spans are NASM loops (`src/lfasm.asm`). 320x200 mode 13h, F4 low detail.
* **Data file** `LYTEL.LFD` (`tools/mklfd.py`): written straight from the
  game's Python sources in `hollow/wad` (palette, light maps, procedural
  textures, music, and the map generator's maps). Each room polygon (with
  holes) is cut into convex pieces (ear clipping + Hertel-Mehlhorn merging),
  T-junctions are split, and matching edges become portals. No WAD, no
  node builder. Sectors may carry `layer` (rooms over rooms) and
  `fslope`/`cslope` (three x,y,z points); `tools/enginetest.py` (MAP06) uses both.
* **Game** (`src/game.c`): 35 Hz ticks, Doom-like movement feel, circle vs
  wall collision with sliding, 24-unit steps, gravity, doors (Door_Raise on
  use), map exits (Teleport_NewMap lines).
* **Music** (`src/music.c`): DMX-style OPL2 FM. Plays the game's MUS tunes
  through the Freedoom GENMIDI bank at 140 Hz from the timer interrupt: nine
  voices, two-voice instruments with the detuned second voice, GM percussion
  on channel 15, DMX pitch (an octave above GM, as GENMIDI banks expect).
* **System**: own keyboard and timer interrupt handlers, INT 33h mouse,
  BIOS-font text, BMP screenshots. DOS/32A extender. Needs a 486DX (FPU).

## Build

    ./build.sh data      # LYTEL.LFD from hollow/wad (needs numpy, pillow, mapbox_earcut)
    ./build.sh           # build/lfengine.exe (OpenWatcom 2 + NASM)
    ../bind.sh build/lfengine.exe

`tools/host/` builds the renderer and game code with gcc for quick tests on
the PC: `host` renders a view to a PPM (with scripted moves), `sweep` renders
2,400 random views and counts unwritten pixels (must be 0).
`tools/checklfd.py` checks every sector is convex and every portal mirrored.

## Running

    LFENGINE [-map N] [-pos X,Y,ANGLE] [-low] [-nomusic]
             [-script FILE -shot TIC -quit TIC] [-bench]

`-bench` spins on the spot and writes LFBENCH.TXT. Keys: F1 in the game.
