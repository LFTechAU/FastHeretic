#!/bin/bash
# Build the Lytelfort engine prototype (OpenWatcom 2 on Linux, DOS32/A extender)
#   ./build.sh            -> build/LFENGINE.EXE
#   ./build.sh data       -> LYTEL.LFD from the game's Python sources (hollow/wad)
set -e
ROOT=$(cd "$(dirname "$0")" && pwd)
if [ "$1" = data ]; then
  python3 "$ROOT/tools/mklfd.py" -o "$ROOT/LYTEL.LFD"
  exit 0
fi
: "${WATCOM:=/tmp/claude-0/ow}"
export WATCOM PATH=$WATCOM/binl64:$PATH INCLUDE=$WATCOM/h
OUT="$ROOT/build"
mkdir -p "$OUT" && cd "$OUT"
SRC="main data render game video input timer music"
OPTS="-bt=dos -mf -4r -fp3 -fpi87 -otexan -s -zq -wx -we -i=$ROOT/src"
for f in $SRC; do wcc386 $OPTS -fo=$f.obj "$ROOT/src/$f.c"; done
nasm -f obj -o lfasm.obj "$ROOT/src/lfasm.asm"
{
  echo "option quiet"
  echo "option map"
  echo "option stack=65536"
  echo "option caseexact"
  echo "format os2 le"
  echo "name lfengine"
  echo "libpath %WATCOM%/lib386"
  echo "libpath %WATCOM%/lib386/dos"
  echo "option stub=$ROOT/../dos32a/STUB32A.EXE"
  for f in $SRC lfasm; do echo "file $f.obj"; done
} > link.lnk
wlink @link.lnk
echo "Built $OUT/lfengine.exe"
