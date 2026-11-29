# LFTech ROTT FM

Rise of the Triad v1.3 for DOS, rebuilt from Apogee's GPL source, with the
FM (Adlib / Sound Blaster) music played the way Doom plays it: the DMX OPL2
driver behaviour and Doom's GENMIDI instrument bank, read from the player's
own Doom WAD at start-up. Nothing else in the game changes.

See `ROTTFM.TXT` for the user documentation (it ships on the floppy).

## Layout

- `src/` ROTT source (2002 release as restored by gamesrc-ver-recreation),
  file names lower-cased, small fixes so OpenWatcom 2 accepts it.
- `audiolib/` Apogee Sound System source. Only `al_midi.c` (event routing)
  and the new `al_dmx.c` are compiled; everything else links from
  `audio_wf.orig.lib`, the v1.04 library ROTT 1.3 used.
- `audiolib/al_dmx.c` the Doom-style driver: voice allocation and stealing,
  volume curve, frequency table, pitch bend, fixed-note and double-voice
  instruments follow Chocolate Doom's `i_oplmusic.c` (Doom v1.9 DMX rules).
- `tools/tasm2wasm.py` turns the TASM IDEAL-mode `.asm` files into WASM input.
- `tools/fmrender/` host (Linux) tool that plays a MIDI file through either
  driver into Nuked OPL3 and writes a WAV, for checks and previews.
- `static/rt_err.obj` error screen data from the source release.

## Building

    export WATCOM=/path/to/open-watcom-v2 PATH=$WATCOM/binl64:$PATH
    ./build.sh            # RTSL13 = Site License CD v1.3 (the Steam copy)
    ./build.sh RTCD13     # other versions: RTCD13, RTRG13, RTSW13
    ./build.sh RTSL13 stock   # Apogee's library untouched, for comparison
    tools/fmrender/build.sh
    tools/fmrender/fmrender dmx GENMIDI.OP2 song.mid out.wav 60

The exe is `build/<ver>/rott.exe` (DOS/4GW). No game data is in this folder.

## Licences

ROTT and the Apogee Sound System: GPL v2 or later (`gpl.txt`).
Chocolate Doom code: GPL v2 or later. Nuked OPL3: LGPL 2.1 or later.
