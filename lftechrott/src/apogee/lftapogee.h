/* LFTech ROTT: Apogee Sound System 1.04 FM music (MIDI.C + AL_MIDI.C)
   on an emulated OPL2, as on an original Sound Blaster. */
#ifndef LFTAPOGEE_H
#define LFTAPOGEE_H
int  LFTA_Init( int samplerate );
void LFTA_Shutdown( void );
int  LFTA_Play( const char *song, int size, int loop );
void LFTA_Stop( void );
void LFTA_Pause( void );
void LFTA_Continue( void );
int  LFTA_Playing( void );
void LFTA_SetVolume( int volume );   /* 0-255, like MUSIC_SetVolume */
int  LFTA_GetVolume( void );
void LFTA_FadeVolume( int tovolume, int milliseconds );
int  LFTA_FadeActive( void );
void LFTA_StopFade( void );
int  LFTA_GetPosition( void );       /* milliseconds */
void LFTA_SetPosition( int ms );
/* adds the music into a 16-bit stereo buffer, with gain */
void LFTA_Render( short *stereo, int frames, float gain );
#endif
