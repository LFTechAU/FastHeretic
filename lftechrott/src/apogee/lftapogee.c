/*
LFTech ROTT: plays ROTT's music with the DOS game's own code.

MIDI.C (Apogee's MIDI player) and AL_MIDI.C (its FM driver, with the
instruments ROTT 1.3 shipped with) are compiled unchanged apart from DOS
details, and their port writes go to an emulated OPL2 chip (Nuked OPL3,
which behaves as an OPL2 until a program turns on OPL3 mode, and
AL_MIDI.C in this version never does for a Sound Blaster). Timing comes
from lft_taskman.c, which replays TASK_MAN.C's PC timer arithmetic as the
samples are made. Fades are MUSIC.C's: volume steps every 25 ms that
rescale the channel volumes, because an original Sound Blaster has no
mixer.

Everything below runs under one lock, because the game calls in from its
own thread while the audio thread renders.

GPL v2 or later.
*/

#include <SDL.h> /* before lft_host.h, which defines _enable() */
#include "lft_host.h"
#include <stdlib.h>
#include "opl3.h"
#include "task_man.h"
#include "lft_taskman.h"
#include "sndcards.h"
#include "midi.h"
#include "al_midi.h"
#include "usrhooks.h"
#include "lftapogee.h"

#define PIT_CLOCK 1193182.0 /* real PC timer input clock */

static opl3_chip chip;
static int latch;
static SDL_mutex *lock;
static int ready;
static double pit_per_frame, pit_acc;
static unsigned char *songdata;
static midifuncs funcs;

/* ---- what the Apogee code expects from DOS and the game ---- */

void HostOutp( int port, int value )
   {
   if ( ( port & 1 ) == 0 )
      latch = value & 0xff;
   else
      OPL3_WriteReg( &chip, ( Bit16u )latch, ( Bit8u )value );
   }

int HostInp( int port )
   {
   ( void )port;
   return 0;
   }

int USRHOOKS_GetMem( void **ptr, unsigned long size )
   {
   *ptr = malloc( size );
   return *ptr ? USRHOOKS_Ok : USRHOOKS_Error;
   }

int USRHOOKS_FreeMem( void *ptr )
   {
   free( ptr );
   return USRHOOKS_Ok;
   }

int USER_CheckParameter( const char *parameter )
   {
   ( void )parameter;
   return 0;
   }

/* ---- MUSIC.C fade (ASS 1.04) ---- */

static int       FadeLength;
static int       FadeRate;
static unsigned  CurrentFadeVolume;
static unsigned  LastFadeVolume;
static int       EndingFadeVolume;
static task     *FadeTask = NULL;

static void FadeRoutine( task *Task )
   {
   int volume;

   CurrentFadeVolume += FadeRate;
   if ( FadeLength == 0 )
      {
      MIDI_SetVolume( EndingFadeVolume );
      TS_Terminate( Task );
      FadeTask = NULL;
      }
   else
      {
      FadeLength--;
      volume = CurrentFadeVolume >> 7;
      if ( LastFadeVolume != ( unsigned )volume )
         {
         LastFadeVolume = volume;
         MIDI_SetVolume( volume );
         }
      }
   }

static void StopFade( void )
   {
   if ( FadeTask != NULL )
      {
      TS_Terminate( FadeTask );
      FadeTask = NULL;
      }
   }

/* ---- public ---- */

int LFTA_Init( int samplerate )
   {
   int i;

   if ( ready )
      return 1;
   lock = SDL_CreateMutex();
   OPL3_Reset( &chip, samplerate );
   pit_per_frame = PIT_CLOCK / samplerate;
   pit_acc = 0;

   for ( i = 0; i < 128; i++ )
      MIDI_PatchMap[ i ] = i;

   /* MUSIC_InitFM for an original Sound Blaster: no mixer, so the
      music volume is applied by scaling the channel volumes */
   AL_Init( Adlib );
   funcs.NoteOff           = AL_NoteOff;
   funcs.NoteOn            = AL_NoteOn;
   funcs.PolyAftertouch    = NULL;
   funcs.ControlChange     = AL_ControlChange;
   funcs.ProgramChange     = AL_ProgramChange;
   funcs.ChannelAftertouch = NULL;
   funcs.PitchBend         = AL_SetPitchBend;
   funcs.ReleasePatches    = NULL;
   funcs.LoadPatch         = NULL;
   funcs.SetVolume         = NULL;
   funcs.GetVolume         = NULL;
   MIDI_SetMidiFuncs( &funcs );

   ready = 1;
   return 1;
   }

void LFTA_Shutdown( void )
   {
   if ( !ready )
      return;
   SDL_LockMutex( lock );
   StopFade();
   MIDI_StopSong();
   AL_Shutdown();
   TS_Shutdown();
   free( songdata );
   songdata = NULL;
   ready = 0;
   SDL_UnlockMutex( lock );
   }

int LFTA_Play( const char *song, int size, int loop )
   {
   int status;
   unsigned char *copy;

   if ( !ready || size <= 0 )
      return 0;
   /* LFTech: zero padding after the song, because MIDI.C reads a few
      bytes past the end of each track when it finishes (harmless in DOS,
      a crash on Windows) */
   copy = calloc( 1, size + 256 );
   if ( !copy )
      return 0;
   memcpy( copy, song, size );

   SDL_LockMutex( lock );
   MIDI_StopSong();
   free( songdata );
   songdata = copy;
   status = MIDI_PlaySong( songdata, loop );
   SDL_UnlockMutex( lock );
   return status == MIDI_Ok;
   }

void LFTA_Stop( void )
   {
   if ( !ready ) return;
   SDL_LockMutex( lock );
   StopFade();
   MIDI_StopSong();
   SDL_UnlockMutex( lock );
   }

void LFTA_Pause( void )
   {
   if ( !ready ) return;
   SDL_LockMutex( lock );
   MIDI_PauseSong();
   SDL_UnlockMutex( lock );
   }

void LFTA_Continue( void )
   {
   if ( !ready ) return;
   SDL_LockMutex( lock );
   MIDI_ContinueSong();
   SDL_UnlockMutex( lock );
   }

int LFTA_Playing( void )
   {
   int r;
   if ( !ready ) return 0;
   SDL_LockMutex( lock );
   r = MIDI_SongPlaying();
   SDL_UnlockMutex( lock );
   return r;
   }

void LFTA_SetVolume( int volume )
   {
   if ( !ready ) return;
   volume = max( 0, volume );
   volume = min( volume, 255 );
   SDL_LockMutex( lock );
   MIDI_SetVolume( volume );
   SDL_UnlockMutex( lock );
   }

int LFTA_GetVolume( void )
   {
   int r;
   if ( !ready ) return 0;
   SDL_LockMutex( lock );
   r = MIDI_GetVolume();
   SDL_UnlockMutex( lock );
   return r;
   }

void LFTA_FadeVolume( int tovolume, int milliseconds )
   {
   int fromvolume;

   if ( !ready ) return;
   SDL_LockMutex( lock );
   StopFade();
   tovolume = max( 0, tovolume );
   tovolume = min( 255, tovolume );
   fromvolume = MIDI_GetVolume();
   FadeLength = milliseconds / 25;
   if ( FadeLength <= 0 )
      {
      MIDI_SetVolume( tovolume );
      SDL_UnlockMutex( lock );
      return;
      }
   FadeRate = ( ( tovolume - fromvolume ) << 7 ) / FadeLength;
   LastFadeVolume = fromvolume;
   CurrentFadeVolume = fromvolume << 7;
   EndingFadeVolume = tovolume;
   FadeTask = TS_ScheduleTask( FadeRoutine, 40, 1, NULL );
   TS_Dispatch();
   SDL_UnlockMutex( lock );
   }

int LFTA_FadeActive( void )
   {
   return FadeTask != NULL;
   }

void LFTA_StopFade( void )
   {
   if ( !ready ) return;
   SDL_LockMutex( lock );
   StopFade();
   SDL_UnlockMutex( lock );
   }

int LFTA_GetPosition( void )
   {
   int r;
   if ( !ready ) return 0;
   SDL_LockMutex( lock );
   r = MIDI_GetPosition();
   SDL_UnlockMutex( lock );
   return r;
   }

void LFTA_SetPosition( int ms )
   {
   if ( !ready ) return;
   /* positions are MIDI ticks; anything odd (e.g. from a save made with
      another version) starts the song from the top */
   if ( ms < 0 || ms > 1000000 )
      ms = 0;
   SDL_LockMutex( lock );
   MIDI_SetPosition( ms );
   SDL_UnlockMutex( lock );
   }

void LFTA_Render( short *stereo, int frames, float gain )
   {
   int i, k;
   Bit16s buf[ 2 ];

   if ( !ready ) return;
   SDL_LockMutex( lock );
   for ( i = 0; i < frames; i++ )
      {
      pit_acc += pit_per_frame;
      while ( pit_acc >= LFT_TS_Period() )
         {
         pit_acc -= LFT_TS_Period();
         LFT_TS_Interrupt();
         }
      OPL3_GenerateResampled( &chip, buf );
      for ( k = 0; k < 2; k++ )
         {
         float v = stereo[ 2 * i + k ] + buf[ k ] * gain;
         /* soft knee above 24000 instead of hard clipping */
         if ( v > 24000.0f )
            v = 24000.0f + 8767.0f * ( v - 24000.0f ) / ( v - 24000.0f + 8767.0f );
         else if ( v < -24000.0f )
            v = -24000.0f - 8767.0f * ( -v - 24000.0f ) / ( -v - 24000.0f + 8767.0f );
         stereo[ 2 * i + k ] = ( short )v;
         }
      }
   SDL_UnlockMutex( lock );
   }
