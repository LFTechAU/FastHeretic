#!/bin/bash
# build the PC test harness (gcc): tools/host/host
D=$(cd "$(dirname "$0")" && pwd); S=$D/../../src
gcc -O2 -g -w -I$S -o $D/host $D/host.c $S/data.c $S/render.c $S/game.c -lm
