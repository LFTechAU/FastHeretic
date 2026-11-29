/*
fmrender: plays a MIDI file through ROTT's FM music code (AL_MIDI.C,
Apogee instruments) or the Doom-style driver (AL_DMX.C, GENMIDI) into an
emulated OPL chip (Nuked OPL3) and writes a WAV file. Used to check the
driver and make previews. Host build only, GPL v2 or later.

   fmrender apogee|dmx <genmidi.op2|wad|-> <song.mid> <out.wav> [seconds] [volume]

Event handling follows MIDI.C (Apogee Sound System 1.04): MIDI_Reset
before the song, channel volume scaled by the music volume (no mixer on
an original Sound Blaster), and the song loops.
*/

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "opl3.h"
#include "al_midi.h"
#include "al_dmx.h"

#define RATE 49716

static opl3_chip chip;
static int latch;

void HostOutp( int port, int value )
   {
   if ( ( port & 1 ) == 0 ) latch = value & 0xff;
   else OPL3_WriteReg( &chip, latch, value & 0xff );
   }
int  HostInp( int port ) { return 0; }
void DMXHost_WriteOPL( int reg, int data ) { OPL3_WriteReg( &chip, reg, data ); }

int DPMI_LockMemory( void *a, unsigned l ) { return 0; }
int DPMI_LockMemoryRegion( void *s, void *e ) { return 0; }
int DPMI_UnlockMemory( void *a, unsigned l ) { return 0; }
int DPMI_UnlockMemoryRegion( void *s, void *e ) { return 0; }
int USER_CheckParameter( const char *p ) { return 0; }

/* ---- MIDI file ---- */

typedef struct { unsigned char *p, *end; unsigned long next; int rs; int done; } trk;
static trk tracks[ 64 ];
static int ntracks, division;
static unsigned char *data;
static int dmx;
static int totalvolume = 196;
static int chanvol[ 16 ];

static unsigned long rdvar( unsigned char **pp )
   {
   unsigned long v = 0; unsigned char b;
   do { b = *( *pp )++; v = ( v << 7 ) | ( b & 127 ); } while ( b & 128 );
   return v;
   }

static void cc( int ch, int c, int v )
   {
   if ( dmx ) DMX_ControlChange( ch, c, v ); else AL_ControlChange( ch, c, v );
   }

static void setvol( int ch, int v )
   {
   chanvol[ ch ] = v;
   v = ( v * 256 ) >> 8;
   v = v * totalvolume / 255;
   cc( ch, 7, v );
   }

static void midi_reset( void )
   {
   int ch;
   for ( ch = 0; ch < 16; ch++ ) cc( ch, 0x7b, 0 );
   for ( ch = 0; ch < 16; ch++ )
      {
      cc( ch, 0x79, 0 );
      cc( ch, 100, 0 ); cc( ch, 101, 0 ); cc( ch, 6, 2 ); cc( ch, 38, 0 );
      chanvol[ ch ] = 90;
      }
   for ( ch = 0; ch < 16; ch++ ) setvol( ch, chanvol[ ch ] );
   }

static void start_tracks( void )
   {
   unsigned char *p = data + 14;
   int i;
   for ( i = 0; i < ntracks; i++ )
      {
      unsigned long len = ( p[ 4 ] << 24 ) | ( p[ 5 ] << 16 ) | ( p[ 6 ] << 8 ) | p[ 7 ];
      tracks[ i ].p = p + 8; tracks[ i ].end = p + 8 + len; tracks[ i ].rs = 0; tracks[ i ].done = 0;
      tracks[ i ].next = rdvar( &tracks[ i ].p );
      p += 8 + len;
      }
   }

static unsigned long tempo = 500000;

/* runs all events due at tick; returns 1 while any track is active */
static int run_tick( unsigned long tick )
   {
   int i, active = 0;
   for ( i = 0; i < ntracks; i++ )
      {
      trk *t = &tracks[ i ];
      while ( !t->done && t->next <= tick )
         {
         int st, c1 = 0, c2 = 0, ch, type;
         if ( t->p >= t->end ) { t->done = 1; break; }
         st = *t->p;
         if ( st & 0x80 ) { t->p++; if ( st < 0xf0 ) t->rs = st; }
         else st = t->rs;
         if ( st == 0xff )
            {
            int mt = *t->p++; unsigned long l = rdvar( &t->p );
            if ( mt == 0x51 ) tempo = ( t->p[ 0 ] << 16 ) | ( t->p[ 1 ] << 8 ) | t->p[ 2 ];
            if ( mt == 0x2f ) { t->done = 1; break; }
            t->p += l;
            }
         else if ( st == 0xf0 || st == 0xf7 )
            {
            unsigned long l = rdvar( &t->p ); t->p += l;
            }
         else
            {
            type = st >> 4; ch = st & 15;
            c1 = *t->p++;
            if ( type != 0xc && type != 0xd ) c2 = *t->p++;
            switch ( type )
               {
               case 8:  if ( dmx ) DMX_NoteOff( ch, c1 ); else AL_NoteOff( ch, c1, c2 ); break;
               case 9:  if ( dmx ) DMX_NoteOn( ch, c1, c2 ); else AL_NoteOn( ch, c1, c2 ); break;
               case 0xb:
                  if ( c1 == 7 ) setvol( ch, c2 ); else cc( ch, c1, c2 );
                  break;
               case 0xc: if ( dmx ) DMX_ProgramChange( ch, c1 ); else AL_ProgramChange( ch, c1 ); break;
               case 0xe: if ( dmx ) DMX_PitchBend( ch, c1, c2 ); else AL_SetPitchBend( ch, c1, c2 ); break;
               }
            }
         if ( t->p >= t->end ) { t->done = 1; break; }
         t->next += rdvar( &t->p );
         }
      if ( !t->done ) active = 1;
      }
   return active;
   }

static void wr16( FILE *f, int v ) { fputc( v & 255, f ); fputc( ( v >> 8 ) & 255, f ); }
static void wr32( FILE *f, long v ) { wr16( f, v & 0xffff ); wr16( f, ( v >> 16 ) & 0xffff ); }

int main( int argc, char **argv )
   {
   FILE *f, *out;
   long size, nsamples, s, total;
   double seconds = 60, t_us = 0, us_per_sample = 1000000.0 / RATE;
   unsigned long tick = 0;
   double tick_us = 0;
   char *gmargv[ 4 ];

   if ( argc < 5 ) { fprintf( stderr, "usage: fmrender apogee|dmx genmidi song.mid out.wav [seconds] [volume]\n" ); return 1; }
   dmx = strcmp( argv[ 1 ], "dmx" ) == 0;
   if ( argc > 5 ) seconds = atof( argv[ 5 ] );
   if ( argc > 6 ) totalvolume = atoi( argv[ 6 ] );

   f = fopen( argv[ 3 ], "rb" ); if ( !f ) { perror( argv[ 3 ] ); return 1; }
   fseek( f, 0, SEEK_END ); size = ftell( f ); fseek( f, 0, SEEK_SET );
   data = malloc( size ); fread( data, 1, size, f ); fclose( f );
   if ( memcmp( data, "MThd", 4 ) ) { fprintf( stderr, "not a MIDI file\n" ); return 1; }
   ntracks = ( data[ 10 ] << 8 ) | data[ 11 ];
   division = ( data[ 12 ] << 8 ) | data[ 13 ];

   OPL3_Reset( &chip, RATE );
   AL_Init( 0 );
   if ( dmx )
      {
      gmargv[ 0 ] = "fmrender"; gmargv[ 1 ] = "-genmidi"; gmargv[ 2 ] = argv[ 2 ]; gmargv[ 3 ] = NULL;
      if ( !DMX_Init( 3, gmargv ) ) { fprintf( stderr, "GENMIDI not loaded\n" ); return 1; }
      DMX_Active = 0;   /* events go straight to DMX_* here */
      }

   out = fopen( argv[ 4 ], "wb" );
   nsamples = ( long )( seconds * RATE );
   fwrite( "RIFF", 1, 4, out ); wr32( out, 36 + nsamples * 4 ); fwrite( "WAVEfmt ", 1, 8, out );
   wr32( out, 16 ); wr16( out, 1 ); wr16( out, 2 ); wr32( out, RATE ); wr32( out, RATE * 4 ); wr16( out, 4 ); wr16( out, 16 );
   fwrite( "data", 1, 4, out ); wr32( out, nsamples * 4 );

   midi_reset();
   start_tracks();
   tempo = 500000;
   run_tick( 0 );
   total = 0;
   for ( s = 0; s < nsamples; s++ )
      {
      short buf[ 4 ];
      t_us += us_per_sample;
      while ( tick_us + ( double )tempo / division <= t_us )
         {
         tick_us += ( double )tempo / division;
         tick++;
         if ( !run_tick( tick ) )
            {
            /* loop the song as ROTT does */
            midi_reset(); start_tracks(); tick = 0; tempo = 500000; run_tick( 0 );
            }
         }
      OPL3_Generate( &chip, buf );
      wr16( out, buf[ 0 ] ); wr16( out, buf[ 1 ] );
      }
   fclose( out );
   return 0;
   }
