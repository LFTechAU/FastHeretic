# LFTech ROTT (Windows)

Mike's own Rise of the Triad for Windows, based on Barrett
(https://github.com/lunarmeadow/barrett, GPL v2) at upstream commit
2222a29 ("console: coding style fixes", Dec 3 2026).

Cross-build from Linux with MinGW:

    apt-get install mingw-w64 cmake
    # SDL2 2.32.10 and SDL2_mixer 2.8.1 "devel-...-mingw.tar.gz" from the libsdl-org GitHub releases
    cmake -S . -B build -DCMAKE_TOOLCHAIN_FILE=tools/mingw64.cmake -DCMAKE_BUILD_TYPE=Release \
      -DSDL2_DIR=<sdl>/x86_64-w64-mingw32/lib/cmake/SDL2 \
      -DSDL2_mixer_DIR=<mixer>/x86_64-w64-mingw32/lib/cmake/SDL2_mixer
    cmake --build build -j

Game data (DARKWAR.*, REMOTE1.RTS, demos) comes from the player's own copy
and is never committed.

## Original music code (0.7)

`src/apogee/` holds ROTT's own DOS music code from the Apogee Sound System
1.04 (`MIDI.C`, `AL_MIDI.C` with ROTT's instruments, `LL_MAN.C`,
`GMTIMBRE.C`), copied from the LFTech ROTT FM tree (`rottfm/audiolib`) with
only DOS details changed: port writes go to Nuked OPL3 (`opl3.c`, renamed
`LFTA_OPL3_*` so it doesn't clash with libADLMIDI's copy), DPMI locking is a
no-op (`dpmi.h`), `TASK_MAN.C` is replaced by `lft_taskman.c` (same PC
timer arithmetic, driven from the audio callback), the MIDI header check
uses 32-bit reads, and `_MIDI_ServiceRoutine` is declared static.
`lftapogee.c` is the glue (MUSIC_InitFM for an original Sound Blaster,
MUSIC.C's 25 ms fades). `opl.ini [lftech] music=rott` (default) uses it;
`music=adlmidi` is the 0.2-0.6 libADLMIDI path.
