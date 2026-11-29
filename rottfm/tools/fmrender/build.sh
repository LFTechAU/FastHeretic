#!/bin/sh
# builds the host fmrender tool (gcc)
cd "$(dirname "$0")"
A=../../audiolib
gcc -O2 -w -DDMX_HOST_TEST -DLIBVER_ASSREV=19950724L -Istub -I$A -I. -include hostdefs.h -o fmrender \
  render.c opl3.c $A/al_midi.c $A/al_dmx.c $A/ll_man.c $A/gmtimbre.c
