/*
LFTech ROTT FM: Doom-style OPL2 music for the Apogee Sound System

Copyright (C) 1993-1996 Id Software, Inc.
Copyright (C) 2005-2014 Simon Howard
Copyright (C) 2026 LFTech

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation; either version 2
of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

See the GNU General Public License for more details.

---------------------------------------------------------------------

This file replaces the way AL_MIDI.C plays MIDI on an Adlib or Sound
Blaster FM chip with the way DMX does it in Doom v1.9 (and Heretic,
Hexen, Raptor and Strife), using the instruments from a GENMIDI lump.
The voice allocation, voice stealing, volume curve, frequency table,
pitch bend, fixed note and double voice instrument handling follow
Chocolate Doom's i_oplmusic.c, which was written to match DMX exactly.

The GENMIDI lump is id Software's data, so it is not included. It is
read at start up from (first one found):

   -genmidi <file>    on the command line (a WAD or a GENMIDI.OP2 file)
   SET GENMIDI=<file> in the environment (same)
   GENMIDI.OP2, GENMIDI.LMP, DOOM2.WAD, DOOM.WAD, PLUTONIA.WAD, TNT.WAD,
   DOOM1.WAD, HERETIC.WAD, HERETIC1.WAD, HEXEN.WAD in the game directory,
   then C:\DOOM2\DOOM2.WAD, C:\DOOM\DOOM2.WAD, C:\DOOM\DOOM.WAD,
   C:\DOOMCD\DOOM.WAD, C:\ULTDOOM\DOOM.WAD, C:\DOOMSE\DOOM.WAD,
   C:\GAMES\DOOM2\DOOM2.WAD, C:\GAMES\DOOM\DOOM.WAD

-apogeefm on the command line keeps Apogee's own FM instruments.
---------------------------------------------------------------------
*/

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifndef DMX_HOST_TEST
#include <conio.h>
#include "dpmi.h"
#include "al_midi.h"
#include "_al_midi.h"
#endif
#include "al_dmx.h"

#define GENMIDI_HEADER       "#OPL_II#"
#define GENMIDI_NUM_INSTRS   128
#define GENMIDI_NUM_PERC     47
#define GENMIDI_INSTR_SIZE   36
#define GENMIDI_DATA_SIZE    ( ( GENMIDI_NUM_INSTRS + GENMIDI_NUM_PERC ) * GENMIDI_INSTR_SIZE )

#define GENMIDI_FLAG_FIXED   0x0001
#define GENMIDI_FLAG_2VOICE  0x0004

#define OPL_NUM_VOICES       9
#define NUM_MIDI_CHANNELS    16

#define OPL_REGS_TREMOLO     0x20
#define OPL_REGS_LEVEL       0x40
#define OPL_REGS_ATTACK      0x60
#define OPL_REGS_SUSTAIN     0x80
#define OPL_REGS_WAVEFORM    0xE0
#define OPL_REGS_FREQ_1      0xA0
#define OPL_REGS_FREQ_2      0xB0
#define OPL_REGS_FEEDBACK    0xC0

#define CTRL_VOLUME          7
#define CTRL_ALL_NOTES_OFF   0x7B
#define CTRL_RESET_ALL       0x79

#ifdef DMX_HOST_TEST
#define DMX_OUT( reg, data ) DMXHost_WriteOPL( reg, data )
#else
#define DMX_OUT( reg, data ) AL_SendOutputToPort( ADLIB_PORT, reg, data )
#endif

/* GENMIDI instrument layout (packed, 36 bytes) */

#pragma pack( push, 1 )

typedef struct
   {
   unsigned char tremolo;
   unsigned char attack;
   unsigned char sustain;
   unsigned char waveform;
   unsigned char scale;
   unsigned char level;
   } dmx_op;

typedef struct
   {
   dmx_op        modulator;
   unsigned char feedback;
   dmx_op        carrier;
   unsigned char unused;
   short         base_note_offset;
   } dmx_voice_data;

typedef struct
   {
   unsigned short flags;
   unsigned char  fine_tuning;
   unsigned char  fixed_note;
   dmx_voice_data voices[ 2 ];
   } dmx_instr;

#pragma pack( pop )

typedef struct
   {
   dmx_instr *instrument;
   int        volume;
   int        volume_base;
   int        bend;
   } dmx_channel;

typedef struct
   {
   int            index;
   int            op1;
   int            op2;
   dmx_instr     *current_instr;
   unsigned       current_instr_voice;
   dmx_channel   *channel;
   unsigned       key;
   unsigned       note;
   unsigned       freq;
   unsigned       note_volume;
   unsigned       car_volume;
   unsigned       mod_volume;
   unsigned       priority;
   } dmx_voice;

/* All state the interrupt-time code touches, kept together so it can
   be locked in one call. */

typedef struct
   {
   dmx_instr   *main_instrs;
   dmx_instr   *perc_instrs;
   dmx_voice    voices[ OPL_NUM_VOICES ];
   dmx_voice   *free_list[ OPL_NUM_VOICES ];
   dmx_voice   *alloced_list[ OPL_NUM_VOICES ];
   int          free_num;
   int          alloced_num;
   dmx_channel  channels[ NUM_MIDI_CHANNELS ];
   int          music_volume;
   int          max_channel;
   } dmx_state;

static unsigned char GenMidiData[ GENMIDI_DATA_SIZE + 4 ];

static dmx_state DMX;

int  DMX_Active = 0;
static char DMX_Source[ 96 ];

static const int voice_operators[ 2 ][ OPL_NUM_VOICES ] =
   {
   { 0x00, 0x01, 0x02, 0x08, 0x09, 0x0a, 0x10, 0x11, 0x12 },
   { 0x03, 0x04, 0x05, 0x0b, 0x0c, 0x0d, 0x13, 0x14, 0x15 }
   };

/* Frequency values for each note, 32 steps per semitone (DMX) */

static const unsigned short frequency_curve[] =
   {
   0x133, 0x133, 0x134, 0x134, 0x135, 0x136, 0x136, 0x137,
   0x137, 0x138, 0x138, 0x139, 0x139, 0x13a, 0x13b, 0x13b,
   0x13c, 0x13c, 0x13d, 0x13d, 0x13e, 0x13f, 0x13f, 0x140,
   0x140, 0x141, 0x142, 0x142, 0x143, 0x143, 0x144, 0x144,
   0x145, 0x146, 0x146, 0x147, 0x147, 0x148, 0x149, 0x149,
   0x14a, 0x14a, 0x14b, 0x14c, 0x14c, 0x14d, 0x14d, 0x14e,
   0x14f, 0x14f, 0x150, 0x150, 0x151, 0x152, 0x152, 0x153,
   0x153, 0x154, 0x155, 0x155, 0x156, 0x157, 0x157, 0x158,
   0x158, 0x159, 0x15a, 0x15a, 0x15b, 0x15b, 0x15c, 0x15d,
   0x15d, 0x15e, 0x15f, 0x15f, 0x160, 0x161, 0x161, 0x162,
   0x162, 0x163, 0x164, 0x164, 0x165, 0x166, 0x166, 0x167,
   0x168, 0x168, 0x169, 0x16a, 0x16a, 0x16b, 0x16c, 0x16c,
   0x16d, 0x16e, 0x16e, 0x16f, 0x170, 0x170, 0x171, 0x172,
   0x172, 0x173, 0x174, 0x174, 0x175, 0x176, 0x176, 0x177,
   0x178, 0x178, 0x179, 0x17a, 0x17a, 0x17b, 0x17c, 0x17c,
   0x17d, 0x17e, 0x17e, 0x17f, 0x180, 0x181, 0x181, 0x182,
   0x183, 0x183, 0x184, 0x185, 0x185, 0x186, 0x187, 0x188,
   0x188, 0x189, 0x18a, 0x18a, 0x18b, 0x18c, 0x18d, 0x18d,
   0x18e, 0x18f, 0x18f, 0x190, 0x191, 0x192, 0x192, 0x193,
   0x194, 0x194, 0x195, 0x196, 0x197, 0x197, 0x198, 0x199,
   0x19a, 0x19a, 0x19b, 0x19c, 0x19d, 0x19d, 0x19e, 0x19f,
   0x1a0, 0x1a0, 0x1a1, 0x1a2, 0x1a3, 0x1a3, 0x1a4, 0x1a5,
   0x1a6, 0x1a6, 0x1a7, 0x1a8, 0x1a9, 0x1a9, 0x1aa, 0x1ab,
   0x1ac, 0x1ad, 0x1ad, 0x1ae, 0x1af, 0x1b0, 0x1b0, 0x1b1,
   0x1b2, 0x1b3, 0x1b4, 0x1b4, 0x1b5, 0x1b6, 0x1b7, 0x1b8,
   0x1b8, 0x1b9, 0x1ba, 0x1bb, 0x1bc, 0x1bc, 0x1bd, 0x1be,
   0x1bf, 0x1c0, 0x1c0, 0x1c1, 0x1c2, 0x1c3, 0x1c4, 0x1c4,
   0x1c5, 0x1c6, 0x1c7, 0x1c8, 0x1c9, 0x1c9, 0x1ca, 0x1cb,
   0x1cc, 0x1cd, 0x1ce, 0x1ce, 0x1cf, 0x1d0, 0x1d1, 0x1d2,
   0x1d3, 0x1d3, 0x1d4, 0x1d5, 0x1d6, 0x1d7, 0x1d8, 0x1d8,
   0x1d9, 0x1da, 0x1db, 0x1dc, 0x1dd, 0x1de, 0x1de, 0x1df,
   0x1e0, 0x1e1, 0x1e2, 0x1e3, 0x1e4, 0x1e5, 0x1e5, 0x1e6,
   0x1e7, 0x1e8, 0x1e9, 0x1ea, 0x1eb, 0x1ec, 0x1ed, 0x1ed,
   0x1ee, 0x1ef, 0x1f0, 0x1f1, 0x1f2, 0x1f3, 0x1f4, 0x1f5,
   0x1f6, 0x1f6, 0x1f7, 0x1f8, 0x1f9, 0x1fa, 0x1fb, 0x1fc,
   0x1fd, 0x1fe, 0x1ff, 0x200, 0x201, 0x201, 0x202, 0x203,
   0x204, 0x205, 0x206, 0x207, 0x208, 0x209, 0x20a, 0x20b,
   0x20c, 0x20d, 0x20e, 0x20f, 0x210, 0x210, 0x211, 0x212,
   0x213, 0x214, 0x215, 0x216, 0x217, 0x218, 0x219, 0x21a,
   0x21b, 0x21c, 0x21d, 0x21e, 0x21f, 0x220, 0x221, 0x222,
   0x223, 0x224, 0x225, 0x226, 0x227, 0x228, 0x229, 0x22a,
   0x22b, 0x22c, 0x22d, 0x22e, 0x22f, 0x230, 0x231, 0x232,
   0x233, 0x234, 0x235, 0x236, 0x237, 0x238, 0x239, 0x23a,
   0x23b, 0x23c, 0x23d, 0x23e, 0x23f, 0x240, 0x241, 0x242,
   0x244, 0x245, 0x246, 0x247, 0x248, 0x249, 0x24a, 0x24b,
   0x24c, 0x24d, 0x24e, 0x24f, 0x250, 0x251, 0x252, 0x253,
   0x254, 0x256, 0x257, 0x258, 0x259, 0x25a, 0x25b, 0x25c,
   0x25d, 0x25e, 0x25f, 0x260, 0x262, 0x263, 0x264, 0x265,
   0x266, 0x267, 0x268, 0x269, 0x26a, 0x26c, 0x26d, 0x26e,
   0x26f, 0x270, 0x271, 0x272, 0x273, 0x275, 0x276, 0x277,
   0x278, 0x279, 0x27a, 0x27b, 0x27d, 0x27e, 0x27f, 0x280,
   0x281, 0x282, 0x284, 0x285, 0x286, 0x287, 0x288, 0x289,
   0x28b, 0x28c, 0x28d, 0x28e, 0x28f, 0x290, 0x292, 0x293,
   0x294, 0x295, 0x296, 0x298, 0x299, 0x29a, 0x29b, 0x29c,
   0x29e, 0x29f, 0x2a0, 0x2a1, 0x2a2, 0x2a4, 0x2a5, 0x2a6,
   0x2a7, 0x2a9, 0x2aa, 0x2ab, 0x2ac, 0x2ae, 0x2af, 0x2b0,
   0x2b1, 0x2b2, 0x2b4, 0x2b5, 0x2b6, 0x2b7, 0x2b9, 0x2ba,
   0x2bb, 0x2bd, 0x2be, 0x2bf, 0x2c0, 0x2c2, 0x2c3, 0x2c4,
   0x2c5, 0x2c7, 0x2c8, 0x2c9, 0x2cb, 0x2cc, 0x2cd, 0x2ce,
   0x2d0, 0x2d1, 0x2d2, 0x2d4, 0x2d5, 0x2d6, 0x2d8, 0x2d9,
   0x2da, 0x2dc, 0x2dd, 0x2de, 0x2e0, 0x2e1, 0x2e2, 0x2e4,
   0x2e5, 0x2e6, 0x2e8, 0x2e9, 0x2ea, 0x2ec, 0x2ed, 0x2ee,
   0x2f0, 0x2f1, 0x2f2, 0x2f4, 0x2f5, 0x2f6, 0x2f8, 0x2f9,
   0x2fb, 0x2fc, 0x2fd, 0x2ff, 0x300, 0x302, 0x303, 0x304,
   0x306, 0x307, 0x309, 0x30a, 0x30b, 0x30d, 0x30e, 0x310,
   0x311, 0x312, 0x314, 0x315, 0x317, 0x318, 0x31a, 0x31b,
   0x31c, 0x31e, 0x31f, 0x321, 0x322, 0x324, 0x325, 0x327,
   0x328, 0x329, 0x32b, 0x32c, 0x32e, 0x32f, 0x331, 0x332,
   0x334, 0x335, 0x337, 0x338, 0x33a, 0x33b, 0x33d, 0x33e,
   0x340, 0x341, 0x343, 0x344, 0x346, 0x347, 0x349, 0x34a,
   0x34c, 0x34d, 0x34f, 0x350, 0x352, 0x353, 0x355, 0x357,
   0x358, 0x35a, 0x35b, 0x35d, 0x35e, 0x360, 0x361, 0x363,
   0x365, 0x366, 0x368, 0x369, 0x36b, 0x36c, 0x36e, 0x370,
   0x371, 0x373, 0x374, 0x376, 0x378, 0x379, 0x37b, 0x37c,
   0x37e, 0x380, 0x381, 0x383, 0x384, 0x386, 0x388, 0x389,
   0x38b, 0x38d, 0x38e, 0x390, 0x392, 0x393, 0x395, 0x397,
   0x398, 0x39a, 0x39c, 0x39d, 0x39f, 0x3a1, 0x3a2, 0x3a4,
   0x3a6, 0x3a7, 0x3a9, 0x3ab, 0x3ac, 0x3ae, 0x3b0, 0x3b1,
   0x3b3, 0x3b5, 0x3b7, 0x3b8, 0x3ba, 0x3bc, 0x3bd, 0x3bf,
   0x3c1, 0x3c3, 0x3c4, 0x3c6, 0x3c8, 0x3ca, 0x3cb, 0x3cd,
   0x3cf, 0x3d1, 0x3d2, 0x3d4, 0x3d6, 0x3d8, 0x3da, 0x3db,
   0x3dd, 0x3df, 0x3e1, 0x3e3, 0x3e4, 0x3e6, 0x3e8, 0x3ea,
   0x3ec, 0x3ed, 0x3ef, 0x3f1, 0x3f3, 0x3f5, 0x3f6, 0x3f8,
   0x3fa, 0x3fc, 0x3fe, 0x36c,
   };

/* MIDI volume to OPL level */

static const unsigned char volume_mapping_table[ 128 ] =
   {
   0, 1, 3, 5, 6, 8, 10, 11,
   13, 14, 16, 17, 19, 20, 22, 23,
   25, 26, 27, 29, 30, 32, 33, 34,
   36, 37, 39, 41, 43, 45, 47, 49,
   50, 52, 54, 55, 57, 59, 60, 61,
   63, 64, 66, 67, 68, 69, 71, 72,
   73, 74, 75, 76, 77, 79, 80, 81,
   82, 83, 84, 84, 85, 86, 87, 88,
   89, 90, 91, 92, 92, 93, 94, 95,
   96, 96, 97, 98, 99, 99, 100, 101,
   101, 102, 103, 103, 104, 105, 105, 106,
   107, 107, 108, 109, 109, 110, 110, 111,
   112, 112, 113, 113, 114, 114, 115, 115,
   116, 117, 117, 118, 118, 119, 119, 120,
   120, 121, 121, 122, 122, 123, 123, 123,
   124, 124, 125, 125, 126, 126, 127, 127
   };

#define DMX_LockStart DMX_ReleaseVoice

/*---------------------------------------------------------------------
   Voice lists
---------------------------------------------------------------------*/

static void DMX_ReleaseVoice( int index )
   {
   dmx_voice *voice;
   int i;

   if ( index >= DMX.alloced_num )
      {
      return;
      }

   voice = DMX.alloced_list[ index ];

   /* key off */
   DMX_OUT( OPL_REGS_FREQ_2 + voice->index, voice->freq >> 8 );

   voice->channel = NULL;
   voice->note = 0;

   DMX.alloced_num--;
   for( i = index; i < DMX.alloced_num; i++ )
      {
      DMX.alloced_list[ i ] = DMX.alloced_list[ i + 1 ];
      }

   DMX.free_list[ DMX.free_num++ ] = voice;
   }

static dmx_voice *DMX_GetFreeVoice( void )
   {
   dmx_voice *result;
   int i;

   if ( DMX.free_num == 0 )
      {
      return( NULL );
      }

   result = DMX.free_list[ 0 ];
   DMX.free_num--;
   for( i = 0; i < DMX.free_num; i++ )
      {
      DMX.free_list[ i ] = DMX.free_list[ i + 1 ];
      }

   DMX.alloced_list[ DMX.alloced_num++ ] = result;
   return( result );
   }

/* All voices busy: drop the second voice of a double voice instrument,
   or the voice on the highest numbered channel (Doom v1.9 rules). */

static void DMX_ReplaceExistingVoice( void )
   {
   int i;
   int result;

   result = 0;
   for( i = 0; i < DMX.alloced_num; i++ )
      {
      if ( ( DMX.alloced_list[ i ]->current_instr_voice != 0 ) ||
         ( DMX.alloced_list[ i ]->channel >=
           DMX.alloced_list[ result ]->channel ) )
         {
         result = i;
         }
      }

   DMX_ReleaseVoice( result );
   }

/*---------------------------------------------------------------------
   Programming the chip
---------------------------------------------------------------------*/

static void DMX_LoadOperator( int op, dmx_op *data, int max_level,
   unsigned *volume )
   {
   int level;

   level = data->scale;
   if ( max_level )
      {
      level |= 0x3f;
      }
   else
      {
      level |= data->level;
      }

   *volume = level;

   DMX_OUT( OPL_REGS_LEVEL + op, level );
   DMX_OUT( OPL_REGS_TREMOLO + op, data->tremolo );
   DMX_OUT( OPL_REGS_ATTACK + op, data->attack );
   DMX_OUT( OPL_REGS_SUSTAIN + op, data->sustain );
   DMX_OUT( OPL_REGS_WAVEFORM + op, data->waveform );
   }

static void DMX_SetVoiceInstrument( dmx_voice *voice, dmx_instr *instr,
   unsigned instr_voice )
   {
   dmx_voice_data *data;
   int modulating;

   if ( ( voice->current_instr == instr ) &&
      ( voice->current_instr_voice == instr_voice ) )
      {
      return;
      }

   voice->current_instr = instr;
   voice->current_instr_voice = instr_voice;

   data = &instr->voices[ instr_voice ];

   modulating = ( data->feedback & 0x01 ) == 0;

   /* carrier first at minimum volume, then the modulator */
   DMX_LoadOperator( voice->op2, &data->carrier, 1, &voice->car_volume );
   DMX_LoadOperator( voice->op1, &data->modulator, !modulating,
      &voice->mod_volume );

   DMX_OUT( OPL_REGS_FEEDBACK + voice->index, data->feedback );

   voice->priority = 0x0f - ( data->carrier.attack >> 4 ) +
      0x0f - ( data->carrier.sustain & 0x0f );
   }

static void DMX_SetVoiceVolume( dmx_voice *voice, unsigned volume )
   {
   dmx_voice_data *opl_voice;
   unsigned midi_volume;
   unsigned full_volume;
   unsigned car_volume;
   unsigned mod_volume;

   voice->note_volume = volume;

   opl_voice = &voice->current_instr->voices[ voice->current_instr_voice ];

   midi_volume = 2 * ( volume_mapping_table[ voice->channel->volume ] + 1 );
   full_volume = ( volume_mapping_table[ voice->note_volume ] *
      midi_volume ) >> 9;

   car_volume = 0x3f - full_volume;

   if ( car_volume != ( voice->car_volume & 0x3f ) )
      {
      voice->car_volume = car_volume | ( voice->car_volume & 0xc0 );

      DMX_OUT( OPL_REGS_LEVEL + voice->op2, voice->car_volume );

      /* additive (non-modulated) mode: the modulator is heard too */
      if ( ( ( opl_voice->feedback & 0x01 ) != 0 ) &&
         ( opl_voice->modulator.level != 0x3f ) )
         {
         mod_volume = opl_voice->modulator.level;
         if ( mod_volume < car_volume )
            {
            mod_volume = car_volume;
            }

         mod_volume |= voice->mod_volume & 0xc0;

         if ( mod_volume != voice->mod_volume )
            {
            voice->mod_volume = mod_volume;
            DMX_OUT( OPL_REGS_LEVEL + voice->op1,
               mod_volume | ( opl_voice->modulator.scale & 0xc0 ) );
            }
         }
      }
   }

static unsigned DMX_FrequencyForVoice( dmx_voice *voice )
   {
   dmx_voice_data *gm_voice;
   int      freq_index;
   unsigned octave;
   unsigned sub_index;
   int      note;

   note = voice->note;

   gm_voice = &voice->current_instr->voices[ voice->current_instr_voice ];

   if ( ( voice->current_instr->flags & GENMIDI_FLAG_FIXED ) == 0 )
      {
      note += gm_voice->base_note_offset;
      }

   while( note < 0 )
      {
      note += 12;
      }

   while( note > 95 )
      {
      note -= 12;
      }

   freq_index = 64 + 32 * note + voice->channel->bend;

   if ( voice->current_instr_voice != 0 )
      {
      freq_index += ( voice->current_instr->fine_tuning / 2 ) - 64;
      }

   if ( freq_index < 0 )
      {
      freq_index = 0;
      }

   if ( freq_index < 284 )
      {
      return( frequency_curve[ freq_index ] );
      }

   sub_index = ( freq_index - 284 ) % ( 12 * 32 );
   octave    = ( freq_index - 284 ) / ( 12 * 32 );

   if ( octave >= 7 )
      {
      octave = 7;
      }

   return( frequency_curve[ sub_index + 284 ] | ( octave << 10 ) );
   }

static void DMX_UpdateVoiceFrequency( dmx_voice *voice )
   {
   unsigned freq;

   freq = DMX_FrequencyForVoice( voice );

   if ( voice->freq != freq )
      {
      DMX_OUT( OPL_REGS_FREQ_1 + voice->index, freq & 0xff );
      DMX_OUT( OPL_REGS_FREQ_2 + voice->index, ( freq >> 8 ) | 0x20 );
      voice->freq = freq;
      }
   }

static void DMX_VoiceKeyOn( dmx_channel *channel, dmx_instr *instrument,
   unsigned instrument_voice, unsigned note, unsigned key, unsigned volume )
   {
   dmx_voice *voice;

   voice = DMX_GetFreeVoice();
   if ( voice == NULL )
      {
      return;
      }

   voice->channel = channel;
   voice->key = key;

   if ( ( instrument->flags & GENMIDI_FLAG_FIXED ) != 0 )
      {
      voice->note = instrument->fixed_note;
      }
   else
      {
      voice->note = note;
      }

   DMX_SetVoiceInstrument( voice, instrument, instrument_voice );
   DMX_SetVoiceVolume( voice, volume );

   voice->freq = 0;
   DMX_UpdateVoiceFrequency( voice );
   }

/* DMX works on MUS channel numbers, where percussion is 15, not 9.
   The channel order matters for voice stealing. */

static dmx_channel *DMX_Channel( int channel )
   {
   if ( channel == 9 )
      {
      channel = 15;
      }
   else if ( channel == 15 )
      {
      channel = 9;
      }

   return( &DMX.channels[ channel ] );
   }

static void DMX_SetChannelVolume( dmx_channel *channel, unsigned volume )
   {
   int i;

   channel->volume_base = volume;

   if ( volume > DMX.music_volume )
      {
      volume = DMX.music_volume;
      }

   channel->volume = volume;

   for( i = 0; i < OPL_NUM_VOICES; i++ )
      {
      if ( DMX.voices[ i ].channel == channel )
         {
         DMX_SetVoiceVolume( &DMX.voices[ i ], DMX.voices[ i ].note_volume );
         }
      }
   }

static void DMX_ChannelNotesOff( dmx_channel *channel )
   {
   int i;

   for( i = 0; i < DMX.alloced_num; i++ )
      {
      if ( DMX.alloced_list[ i ]->channel == channel )
         {
         DMX_ReleaseVoice( i );
         i--;
         }
      }
   }

/*---------------------------------------------------------------------
   MIDI events (called by AL_MIDI.C from the music interrupt)
---------------------------------------------------------------------*/

void DMX_NoteOff( int channel, int key )
   {
   dmx_channel *chan;
   int i;

   if ( channel > DMX.max_channel )
      {
      return;
      }

   chan = DMX_Channel( channel );

   for( i = 0; i < DMX.alloced_num; i++ )
      {
      if ( ( DMX.alloced_list[ i ]->channel == chan ) &&
         ( DMX.alloced_list[ i ]->key == key ) )
         {
         DMX_ReleaseVoice( i );
         i--;
         }
      }
   }

void DMX_NoteOn( int channel, int key, int velocity )
   {
   dmx_instr   *instrument;
   dmx_channel *chan;
   unsigned     note;

   if ( channel > DMX.max_channel )
      {
      return;
      }

   if ( velocity <= 0 )
      {
      DMX_NoteOff( channel, key );
      return;
      }

   chan = DMX_Channel( channel );
   note = key;

   if ( channel == 9 )
      {
      if ( ( key < 35 ) || ( key > 81 ) )
         {
         return;
         }

      instrument = &DMX.perc_instrs[ key - 35 ];
      note = 60;
      }
   else
      {
      instrument = chan->instrument;
      }

   if ( DMX.free_num == 0 )
      {
      DMX_ReplaceExistingVoice();
      }

   DMX_VoiceKeyOn( chan, instrument, 0, note, key, velocity );

   if ( ( instrument->flags & GENMIDI_FLAG_2VOICE ) != 0 )
      {
      DMX_VoiceKeyOn( chan, instrument, 1, note, key, velocity );
      }
   }

void DMX_AllNotesOff( int channel )
   {
   DMX_ChannelNotesOff( DMX_Channel( channel ) );
   }

void DMX_ControlChange( int channel, int type, int data )
   {
   dmx_channel *chan;

   if ( channel > DMX.max_channel )
      {
      return;
      }

   chan = DMX_Channel( channel );

   switch( type )
      {
      case CTRL_VOLUME :
         DMX_SetChannelVolume( chan, data & 0x7f );
         break;

      case CTRL_ALL_NOTES_OFF :
         DMX_ChannelNotesOff( chan );
         break;

      case CTRL_RESET_ALL :
         /* sent by MIDI.C to every channel before a song starts:
            the same defaults DMX gives each channel */
         chan->instrument = &DMX.main_instrs[ 0 ];
         chan->bend = 0;
         DMX_SetChannelVolume( chan, 100 );
         break;
      }
   }

void DMX_ProgramChange( int channel, int patch )
   {
   if ( channel > DMX.max_channel )
      {
      return;
      }

   DMX_Channel( channel )->instrument = &DMX.main_instrs[ patch & 0x7f ];
   }

/* Only the MSB of the bend is used, as in DMX: +-2 semitones in
   1/32 semitone steps. Bent voices go to the end of the list. */

void DMX_PitchBend( int channel, int lsb, int msb )
   {
   dmx_channel *chan;
   dmx_voice   *updated[ OPL_NUM_VOICES ];
   dmx_voice   *not_updated[ OPL_NUM_VOICES ];
   int          num_updated;
   int          num_not_updated;
   int          i;

   if ( channel > DMX.max_channel )
      {
      return;
      }

   chan = DMX_Channel( channel );
   chan->bend = ( msb & 0x7f ) - 64;

   num_updated = 0;
   num_not_updated = 0;

   for( i = 0; i < DMX.alloced_num; i++ )
      {
      if ( DMX.alloced_list[ i ]->channel == chan )
         {
         DMX_UpdateVoiceFrequency( DMX.alloced_list[ i ] );
         updated[ num_updated++ ] = DMX.alloced_list[ i ];
         }
      else
         {
         not_updated[ num_not_updated++ ] = DMX.alloced_list[ i ];
         }
      }

   for( i = 0; i < num_not_updated; i++ )
      {
      DMX.alloced_list[ i ] = not_updated[ i ];
      }

   for( i = 0; i < num_updated; i++ )
      {
      DMX.alloced_list[ i + num_not_updated ] = updated[ i ];
      }
   }

/* Voices and channels back to the start-of-song state */

void DMX_ResetVoices( void )
   {
   int i;

   DMX.free_num = OPL_NUM_VOICES;
   DMX.alloced_num = 0;

   for( i = 0; i < OPL_NUM_VOICES; i++ )
      {
      DMX.voices[ i ].index = i;
      DMX.voices[ i ].op1 = voice_operators[ 0 ][ i ];
      DMX.voices[ i ].op2 = voice_operators[ 1 ][ i ];
      DMX.voices[ i ].current_instr = NULL;
      DMX.voices[ i ].channel = NULL;
      DMX.voices[ i ].freq = 0;
      DMX.free_list[ i ] = &DMX.voices[ i ];
      }

   for( i = 0; i < NUM_MIDI_CHANNELS; i++ )
      {
      DMX.channels[ i ].instrument = &DMX.main_instrs[ 0 ];
      DMX.channels[ i ].volume_base = 100;
      DMX.channels[ i ].volume = 100;
      DMX.channels[ i ].bend = 0;
      }
   }

static void DMX_LockEnd( void )
   {
   }

/*---------------------------------------------------------------------
   Loading GENMIDI
---------------------------------------------------------------------*/

static int DMX_ReadLE32( unsigned char *p )
   {
   return( p[ 0 ] | ( p[ 1 ] << 8 ) | ( p[ 2 ] << 16 ) | ( p[ 3 ] << 24 ) );
   }

/* Reads GENMIDI from a WAD (IWAD or PWAD) or a plain lump file. */

static int DMX_LoadFile( char *name )
   {
   FILE *f;
   unsigned char hdr[ 12 ];
   unsigned char entry[ 16 ];
   int numlumps;
   int dirofs;
   int i;
   int found;

   f = fopen( name, "rb" );
   if ( f == NULL )
      {
      return( 0 );
      }

   found = 0;
   if ( fread( hdr, 1, 12, f ) == 12 )
      {
      if ( ( memcmp( hdr, "IWAD", 4 ) == 0 ) ||
         ( memcmp( hdr, "PWAD", 4 ) == 0 ) )
         {
         numlumps = DMX_ReadLE32( hdr + 4 );
         dirofs   = DMX_ReadLE32( hdr + 8 );
         if ( ( numlumps > 0 ) && ( numlumps < 65536 ) &&
            ( fseek( f, dirofs, SEEK_SET ) == 0 ) )
            {
            for( i = 0; i < numlumps; i++ )
               {
               if ( fread( entry, 1, 16, f ) != 16 )
                  {
                  break;
                  }
               if ( ( strnicmp( ( char * )entry + 8, "GENMIDI", 7 ) == 0 ) &&
                  ( entry[ 15 ] == 0 ) &&
                  ( DMX_ReadLE32( entry + 4 ) >= 8 + GENMIDI_DATA_SIZE ) )
                  {
                  if ( ( fseek( f, DMX_ReadLE32( entry ), SEEK_SET ) == 0 ) &&
                     ( fread( hdr, 1, 8, f ) == 8 ) &&
                     ( memcmp( hdr, GENMIDI_HEADER, 8 ) == 0 ) &&
                     ( fread( GenMidiData, 1, GENMIDI_DATA_SIZE, f ) ==
                       GENMIDI_DATA_SIZE ) )
                     {
                     found = 1;
                     }
                  break;
                  }
               }
            }
         }
      else if ( memcmp( hdr, GENMIDI_HEADER, 8 ) == 0 )
         {
         if ( ( fseek( f, 8, SEEK_SET ) == 0 ) &&
            ( fread( GenMidiData, 1, GENMIDI_DATA_SIZE, f ) ==
              GENMIDI_DATA_SIZE ) )
            {
            found = 1;
            }
         }
      }

   fclose( f );

   if ( found )
      {
      strncpy( DMX_Source, name, sizeof( DMX_Source ) - 1 );
      DMX_Source[ sizeof( DMX_Source ) - 1 ] = 0;
      }

   return( found );
   }

static int DMX_CheckArg( char *arg, char *name )
   {
   if ( ( *arg == '-' ) || ( *arg == '/' ) )
      {
      arg++;
      }
   return( stricmp( arg, name ) == 0 );
   }

static int DMX_FindGenMidi( int argc, char **argv )
   {
   static char *files[] =
      {
      "GENMIDI.OP2", "GENMIDI.LMP",
      "DOOM2.WAD", "DOOM.WAD", "PLUTONIA.WAD", "TNT.WAD", "DOOM1.WAD",
      "HERETIC.WAD", "HERETIC1.WAD", "HEXEN.WAD",
      "C:\\DOOM2\\DOOM2.WAD", "C:\\DOOM\\DOOM2.WAD", "C:\\DOOM\\DOOM.WAD",
      "C:\\DOOMCD\\DOOM.WAD", "C:\\ULTDOOM\\DOOM.WAD", "C:\\DOOMSE\\DOOM.WAD",
      "C:\\GAMES\\DOOM2\\DOOM2.WAD", "C:\\GAMES\\DOOM\\DOOM.WAD", NULL
      };
   char *env;
   int i;

   for( i = 1; i < argc; i++ )
      {
      if ( DMX_CheckArg( argv[ i ], "genmidi" ) && ( i + 1 < argc ) )
         {
         return( DMX_LoadFile( argv[ i + 1 ] ) );
         }
      }

   env = getenv( "GENMIDI" );
   if ( ( env != NULL ) && ( *env != 0 ) )
      {
      return( DMX_LoadFile( env ) );
      }

   for( i = 0; files[ i ] != NULL; i++ )
      {
      if ( DMX_LoadFile( files[ i ] ) )
         {
         return( 1 );
         }
      }

   return( 0 );
   }

/* Called once from AL_Init. Returns non-zero if the Doom instruments
   are in use. */

int DMX_Init( int argc, char **argv )
   {
   static int tried = 0;
   static int loaded = 0;
   int i;

   if ( !tried )
      {
      tried = 1;

      for( i = 1; i < argc; i++ )
         {
         if ( DMX_CheckArg( argv[ i ], "apogeefm" ) )
            {
            return( DMX_Active = 0 );
            }
         }

      loaded = DMX_FindGenMidi( argc, argv );

#ifndef DMX_HOST_TEST
      if ( loaded )
         {
         DPMI_LockMemoryRegion( DMX_LockStart, DMX_LockEnd );
         DPMI_Lock( DMX );
         DPMI_Lock( GenMidiData );
         DPMI_Lock( DMX_Active );
         DPMI_Lock( frequency_curve );
         DPMI_Lock( volume_mapping_table );
         DPMI_Lock( voice_operators );
         }
#endif
      }

   if ( !loaded )
      {
      return( DMX_Active = 0 );
      }

   DMX.main_instrs  = ( dmx_instr * )GenMidiData;
   DMX.perc_instrs  = DMX.main_instrs + GENMIDI_NUM_INSTRS;
   DMX.music_volume = 127;
   DMX.max_channel  = 9;

   DMX_ResetVoices();

   return( DMX_Active = 1 );
   }

/* Which MIDI channels to play (1 to 16). ROTT's songs are written for
   channels 1-10 on FM cards; channels 11-16 carry extra General MIDI
   parts. */

void DMX_SetMaxChannel( int channels )
   {
   DMX.max_channel = channels - 1;
   }

char *DMX_GetSource( void )
   {
   return( DMX_Active ? DMX_Source : NULL );
   }
