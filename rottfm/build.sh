#!/bin/bash
# ROTT FM build (OpenWatcom 2 on Linux)
# Usage: ./build.sh [RTSL13|RTCD13|RTRG13|RTSW13] [stock]
#   stock = link Apogee's original AUDIO_WF.LIB unchanged (for comparison)
set -e
ROOT=$(cd "$(dirname "$0")" && pwd)
VER=${1:-RTSL13}
STOCK=$2
: "${WATCOM:?set WATCOM to the OpenWatcom 2 directory}"
export INCLUDE="$WATCOM/h"
B="$ROOT/build/$VER${STOCK:+-stock}"
mkdir -p "$B" && cd "$B"
CFLAGS="-mf -d1 -oneatx -zp4 -5r -zq -w0 -bt=dos -i=$ROOT/src -DAPPVER_EXEDEF=$VER -DAPPVER_EXEDEF_$VER"
OBJS="isr z_zone w_wad rt_scale rt_draw engine rt_dr_a rt_fc_a rt_floor rt_main rt_util
 rt_stat rt_actor rt_state rt_ted rt_playr rt_rand rt_door rt_menu rt_vid rt_vh_a
 rt_str rt_in rt_sc_a rt_game rt_map rt_debug rt_sound f_scale scriplib rt_swift
 rt_build rt_com rt_view rt_cfg rt_spbal rt_err rt_crc rt_msg usrhooks rt_error
 modexlib rt_battl rt_net cin_main cin_efct cin_evnt cin_actr cin_util cin_glob
 sbconfig rt_dmand"
for o in $OBJS; do
  if [ -f "$ROOT/src/$o.asm" ]; then
    python3 "$ROOT/tools/tasm2wasm.py" "$ROOT/src/$o.asm" $o.wasm
    wasm -zq -fo=$o.obj $o.wasm
  elif [ $o = rt_err ]; then
    cp "$ROOT/static/rt_err.obj" .
  else
    X=""; [ $o = rt_dmand ] && X="-zu -d2"
    wcc386 $CFLAGS $X -fo=$o.obj "$ROOT/src/$o.c"
  fi
done
# Sound library: Apogee Sound System 1.04 as shipped with ROTT 1.3,
# with the FM music driver replaced unless "stock" is given.
cp "$ROOT/audiolib/audio_wf.orig.lib" audio_wf.lib
if [ -z "$STOCK" ]; then
  ACFLAGS="-mf -oneatx -zp4 -5r -zq -w0 -bt=dos -i=$ROOT/audiolib -DLIBVER_ASSREV=19950724L"
  wcc386 $ACFLAGS -fo=al_midi.obj "$ROOT/audiolib/al_midi.c"
  wcc386 $ACFLAGS -fo=al_dmx.obj "$ROOT/audiolib/al_dmx.c"
  wlib -q -n audio_new.lib +audio_wf.lib
  wlib -q audio_new.lib -'C:\PRG\AUDIO\source\al_midi.c' +al_midi.obj +al_dmx.obj
  mv audio_new.lib audio_wf.lib
fi
{
  echo "sys dos4g"; echo "option quiet"; echo "op map"; echo "option CASEEXACT"; echo "option stack=80k"
  echo "name rott"
  echo "lib audio_wf.lib"; echo "lib $ROOT/src/spball.lib"
  for o in $OBJS; do echo "file $o.obj"; done
} > rott.lnk
wlink @rott.lnk
echo "Built $B/rott.exe"
