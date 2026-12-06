/* LFTech ROTT: no Sound Blaster card to ask; AL_Init is given Adlib. */
#ifndef __BLASTER_H
#define __BLASTER_H
typedef struct { unsigned Address, Type, Interrupt, Dma8, Dma16, Midi, Emu; } BLASTER_CONFIG;
enum BLASTER_ERRORS { BLASTER_Error = -1, BLASTER_Ok = 0 };
#define BLASTER_GetCardSettings( b ) BLASTER_Error
#define BLASTER_GetEnv( b )          BLASTER_Error
#endif
