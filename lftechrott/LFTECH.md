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
