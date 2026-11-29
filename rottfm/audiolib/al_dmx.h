/*
LFTech ROTT FM: Doom-style (DMX) OPL2 music driver. GPL v2 or later.
*/
#ifndef __AL_DMX_H
#define __AL_DMX_H

extern int DMX_Active;

int   DMX_Init( int argc, char **argv );
void  DMX_ResetVoices( void );
void  DMX_SetMaxChannel( int channels );
void  DMX_NoteOff( int channel, int key );
void  DMX_NoteOn( int channel, int key, int velocity );
void  DMX_AllNotesOff( int channel );
void  DMX_ControlChange( int channel, int type, int data );
void  DMX_ProgramChange( int channel, int patch );
void  DMX_PitchBend( int channel, int lsb, int msb );
char *DMX_GetSource( void );

#ifdef DMX_HOST_TEST
void DMXHost_WriteOPL( int reg, int data );
#endif

#endif
