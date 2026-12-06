/* LFTech ROTT: lets Apogee Sound System 1.04 code build on Windows/Linux.
   Port I/O goes to an emulated OPL chip (lftapogee.c); interrupts and
   DOS memory locking are no-ops because everything runs inside the
   audio callback under one lock. */
#ifndef LFT_HOST_H
#define LFT_HOST_H
#include <string.h>
#ifdef _WIN32
#define stricmp _stricmp
#define strnicmp _strnicmp
#else
#include <strings.h>
#define stricmp strcasecmp
#define strnicmp strncasecmp
#endif
#ifndef min
#define min( a, b ) ( ( a ) < ( b ) ? ( a ) : ( b ) )
#endif
#ifndef max
#define max( a, b ) ( ( a ) > ( b ) ? ( a ) : ( b ) )
#endif
#define cdecl
#define _enable()
#define _disable()
#define LIBVER_ASSREV 19950724L
#endif
