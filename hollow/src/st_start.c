
//**************************************************************************
//**
//** st_start.c : Heretic 2 : Raven Software, Corp.
//**
//** $RCSfile: st_start.c,v $
//** $Revision: 1.21 $
//** $Date: 95/12/21 15:03:51 $
//** $Author: bgokey $
//**
//**************************************************************************


// HEADER FILES ------------------------------------------------------------
#ifdef __WATCOMC__
	#include <sys/stat.h>
	#include <sys/types.h>
	#include <io.h>
	#include <i86.h>
#else
	#include <libc.h>
	#include <ctype.h>
	#define O_BINARY 0
#endif
#include "h2def.h"
#include <stdio.h>
#include <fcntl.h>
#include <stdarg.h>				// Needed for next as well as dos
#include "st_start.h"
#ifdef __WATCOMC__
#include <conio.h>
#define BITPLANE_HM(p) (outp(0x3c4, 2), outp(0x3c5, (p)))
#endif
static int hm_barsteps;
static void HM_BarTo(int step);


// MACROS ------------------------------------------------------------------
#define ST_MAX_NOTCHES		32
#define ST_NOTCH_WIDTH		16
#define ST_NOTCH_HEIGHT		23
#define ST_PROGRESS_X		64			// Start of notches x screen pos.
#define ST_PROGRESS_Y		441			// Start of notches y screen pos.

#define ST_NETPROGRESS_X		288
#define ST_NETPROGRESS_Y		32
#define ST_NETNOTCH_WIDTH		8
#define ST_NETNOTCH_HEIGHT		16
#if (APPVER_HEXENREV < AV_HR_HEX11A)
#define ST_MAX_NETNOTCHES		4
#else
#define ST_MAX_NETNOTCHES		8
#endif

// TYPES -------------------------------------------------------------------

// EXTERNAL FUNCTION PROTOTYPES --------------------------------------------
extern void SetVideoModeHR(void);
extern void ClearScreenHR(void);
extern void SlamHR(char *buffer);
extern void SlamBlockHR(int x, int y, int w, int h, char *src);
extern void InitPaletteHR(void);
extern void SetPaletteHR(byte *palette);
extern void GetPaletteHR(byte *palette);
extern void FadeToPaletteHR(byte *palette);
extern void FadeToBlackHR(void);
extern void BlackPaletteHR(void);
extern void I_StartupReadKeys(void);

// PUBLIC FUNCTION PROTOTYPES ----------------------------------------------

// PRIVATE FUNCTION PROTOTYPES ---------------------------------------------
char *ST_LoadScreen(void);
void ST_UpdateNotches(int notchPosition);
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
void ST_UpdateNetNotches(int notchPosition);
#endif

// EXTERNAL DATA DECLARATIONS ----------------------------------------------

// PUBLIC DATA DEFINITIONS -------------------------------------------------

// PRIVATE DATA DEFINITIONS ------------------------------------------------
char *bitmap = NULL;

char notchTable[]=
{
	// plane 0
	0x00, 0x80, 0x01, 0x80, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02, 0x40,
	0x02, 0x40, 0x02, 0x40, 0x02, 0x40, 0x02, 0x40, 0x02, 0x40, 0x03, 0xC0,
	0x0F, 0x90, 0x1B, 0x68, 0x3D, 0xBC, 0x3F, 0xFC, 0x20, 0x08, 0x20, 0x08,
	0x2F, 0xD8, 0x37, 0xD8, 0x37, 0xF8, 0x1F, 0xF8, 0x1C, 0x50,

	// plane 1
	0x00, 0x80, 0x01, 0x80, 0x00, 0x00, 0x00, 0x00, 0x02, 0x40, 0x02, 0x40,
	0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x01, 0xA0,
	0x30, 0x6C, 0x24, 0x94, 0x42, 0x4A, 0x60, 0x0E, 0x60, 0x06, 0x7F, 0xF6,
	0x7F, 0xF6, 0x7F, 0xF6, 0x5E, 0xF6, 0x38, 0x16, 0x23, 0xAC,

	// plane 2
	0x00, 0x80, 0x01, 0x80, 0x01, 0x80, 0x00, 0x00, 0x02, 0x40, 0x02, 0x40,
	0x02, 0x40, 0x02, 0x40, 0x02, 0x40, 0x02, 0x40, 0x02, 0x40, 0x03, 0xE0,
	0x30, 0x6C, 0x24, 0x94, 0x52, 0x6A, 0x7F, 0xFE, 0x60, 0x0E, 0x60, 0x0E,
	0x6F, 0xD6, 0x77, 0xD6, 0x56, 0xF6, 0x38, 0x36, 0x23, 0xAC,

	// plane 3
	0x00, 0x00, 0x00, 0x00, 0x01, 0x80, 0x01, 0x80, 0x01, 0x80, 0x01, 0x80,
	0x03, 0xC0, 0x03, 0xC0, 0x03, 0xC0, 0x03, 0xC0, 0x03, 0x80, 0x02, 0x40,
	0x0F, 0x90, 0x1B, 0x68, 0x3D, 0xB4, 0x1F, 0xF0, 0x1F, 0xF8, 0x1F, 0xF8,
	0x10, 0x28, 0x08, 0x28, 0x29, 0x08, 0x07, 0xE8, 0x1C, 0x50
};


#if (APPVER_HEXENREV >= AV_HR_HEX10A)
// Red Network Progress notches
char netnotchTable[]=
{
	// plane 0
	0x80, 0x50, 0xD0, 0xf0, 0xF0, 0xF0, 0xF0, 0xF0, 0xF0, 0xD0, 0xF0, 0xC0,
	0x70, 0x50, 0x80, 0x60,

	// plane 1
	0x60, 0xE0, 0xE0, 0xA0, 0xA0, 0xA0, 0xE0, 0xA0, 0xA0, 0xA0, 0xE0, 0xA0,
	0xA0, 0xE0, 0x60, 0x00,

	// plane 2
	0x80, 0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x00,
	0x10, 0x10, 0x80, 0x60,

	// plane 3
	0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	0x00, 0x00, 0x00, 0x00
};
#endif

// CODE --------------------------------------------------------------------



//--------------------------------------------------------------------------
//
// Startup Screen Functions
//
//--------------------------------------------------------------------------


//==========================================================================
//
// ST_Init - Do the startup screen
//
//==========================================================================

// FastHexen: text startup (no 640x480 VGA picture) for the non-VGA video
// modes, or with -textstartup
#ifdef FH_BACKBUF
int fh_textstartup = 1;
#else
int fh_textstartup;
#endif

// FastHexen: FastDoom-style text startup screen: clear the screen, put a
// title bar on the top line and print the startup lines again under it
void FH_TextTitle(void)
{
#ifdef __WATCOMC__
	union REGS r;
	unsigned short *vram;
	unsigned short attr;
	static const char title[] = "LYTELFORT";
	int mode, i;

	if (debugmode || !fh_textstartup || !isatty(1))
		return;	// output redirected to a file: leave it alone
	mode = *(unsigned char *)0x449;
	vram = (unsigned short *)(mode == 7 ? 0xb0000 : 0xb8000);
	attr = mode == 7 ? 0x7000 : 0x7400;	// red on grey (inverse on mono)
	memset(&r, 0, sizeof(r));
	r.w.ax = mode == 7 ? 7 : 3;
	int386(0x10, &r, &r);
	for (i = 0; i < 80; i++)
		vram[i] = attr | ' ';
	for (i = 0; title[i]; i++)
		vram[40 - (sizeof(title) - 1) / 2 + i] = attr | title[i];
	memset(&r, 0, sizeof(r));
	r.h.ah = 2;
	r.h.dh = 1;
	int386(0x10, &r, &r);
	printf(FH_BANNER);
	printf("V_Init: allocate screens.\n");
	printf("M_LoadDefaults: Load system defaults.\n");
#endif
}

// Doom-style progress box after "R_Init: ... - [": one dot per
// ST_Progress call, so size the box from the WAD's texture and sprite counts
static int fh_dots, fh_dotsmax, fh_dotsshown;

void FH_DotsBegin(void)
{
	int ntex = 0, nspr = 0, l, i;

	if (!(debugmode || fh_textstartup))
		return;
	l = W_CheckNumForName("TEXTURE1");
	if (l >= 0)
		ntex += *(int *)W_CacheLumpNum(l, PU_CACHE);
	l = W_CheckNumForName("TEXTURE2");
	if (l >= 0)
		ntex += *(int *)W_CacheLumpNum(l, PU_CACHE);
	l = W_CheckNumForName("S_START");
	i = W_CheckNumForName("S_END");
	if (l >= 0 && i > l)
		nspr = i - l - 1;
#ifdef APPVER_DEMO
	fh_dotsmax = (ntex + 7) / 8 + (nspr + 127) / 128;
#else
	fh_dotsmax = (ntex + 31) / 32 + (nspr + 127) / 128;
#endif
	if (fh_dotsmax < 1 || fh_dotsmax > 40)
		fh_dotsmax = 0;	// unexpected WAD: just print dots
	printf(" - [");
	if (fh_dotsmax && isatty(1))
	{
		for (i = 0; i < fh_dotsmax; i++)
			putchar(' ');
		putchar(']');
		for (i = 0; i <= fh_dotsmax; i++)
			putchar('\b');
	}
	fflush(stdout);
	fh_dots = 1;
	fh_dotsshown = 0;
}

void FH_DotsEnd(void)
{
	if (!fh_dots)
		return;
	while (fh_dotsshown < fh_dotsmax)
	{
		putchar('.');
		fh_dotsshown++;
	}
	printf(fh_dotsmax && isatty(1) ? "\n" : "]\n");
	fh_dots = 0;
}

void ST_Init(void)
{
#ifdef __WATCOMC__
	char *pal;
	char *buffer;

#if (APPVER_HEXENREV < AV_HR_HEX10A)
	I_StartupReadKeys();
#endif
	if (!debugmode && !fh_textstartup)
	{
		// Set 640x480x16 mode
		SetVideoModeHR();
		ClearScreenHR();
		InitPaletteHR();
		BlackPaletteHR();

		// Load graphic
		buffer = ST_LoadScreen();
		pal = buffer;
		bitmap = buffer + 16*3;

		SlamHR(bitmap);
		FadeToPaletteHR(pal);
		Z_Free(buffer);
		{	// Lytelfort: size the loading bar from the WAD (one ST_Progress
			// per 32 textures and per 128 sprites, as in R_InitData)
			int l, i, n = 0;
			l = W_CheckNumForName("TEXTURE1");
			if (l >= 0)
				n += (*(int *)W_CacheLumpNum(l, PU_CACHE) + 31) / 32;
			l = W_CheckNumForName("S_START");
			i = W_CheckNumForName("S_END");
			if (l >= 0 && i > l)
				n += (i - l - 1 + 127) / 128;
			hm_barsteps = n > 0 ? n : 1;
		}
	}
#endif
}


void HM_StartupEnd(void)
{
#ifdef __WATCOMC__
	if (fh_textstartup || debugmode)
		return;
	HM_BarTo(hm_barsteps);		// Lytelfort: the bar ends full
#ifdef HOLLOW_DEVLUMPS
	if (M_CheckParm("-hmstshot"))
	{	// development: dump the four VGA planes of the loading screen
		FILE *f = fopen("STSHOT.RAW", "wb");
		int p;
		if (f)
		{
			for (p = 0; p < 4; p++)
			{
				outp(0x3ce, 4);
				outp(0x3cf, p);
				fwrite((char *)0xA0000, 1, 38400, f);
			}
			fclose(f);
		}
	}
#endif
#endif
}

void ST_Done(void)
{
#ifdef __WATCOMC__
	if (fh_textstartup || debugmode)
		return;
	ClearScreenHR();
#endif
}


//==========================================================================
//
// ST_UpdateNotches
//
//==========================================================================

void ST_UpdateNotches(int notchPosition)
{
#ifdef __WATCOMC__
	int x = ST_PROGRESS_X + notchPosition*ST_NOTCH_WIDTH;
	int y = ST_PROGRESS_Y;
	SlamBlockHR(x,y, ST_NOTCH_WIDTH,ST_NOTCH_HEIGHT, notchTable);
#endif
}


#if (APPVER_HEXENREV >= AV_HR_HEX10A)
//==========================================================================
//
// ST_UpdateNetNotches - indicates network progress
//
//==========================================================================

void ST_UpdateNetNotches(int notchPosition)
{
#ifdef __WATCOMC__
	int x = ST_NETPROGRESS_X + notchPosition*ST_NETNOTCH_WIDTH;
	int y = ST_NETPROGRESS_Y;
	SlamBlockHR(x,y, ST_NETNOTCH_WIDTH, ST_NETNOTCH_HEIGHT, netnotchTable);
#endif
}
#endif // APPVER_HEXENREV >= AV_HR_HEX10A


//==========================================================================
//
// ST_Progress - increments progress indicator
//
//==========================================================================

// Lytelfort: the loading screen's bar (see wad/lib/startup.py BAR) fills
// in from the left, one slice per ST_Progress call
#define HM_BAR_X0	64
#define HM_BAR_X1	576
#define HM_BAR_Y0	432
#define HM_BAR_Y1	448

static void HM_FillHR(int x0, int x1, int y0, int y1, int color)
{
#ifdef __WATCOMC__
	int y, p;
	for (p = 0; p < 4; p++)
	{
		BITPLANE_HM(1 << p);
		for (y = y0; y < y1; y++)
			memset((char *)0xA0000 + y*(640/8) + (x0>>3), (color >> p) & 1 ? 0xff : 0,
				(x1 - x0) >> 3);
	}
	BITPLANE_HM(15);
#endif
}

static void HM_BarTo(int step)
{
	static int drawn = HM_BAR_X0;
	int x;

	if (hm_barsteps <= 0)
		return;
	x = HM_BAR_X0 + ((HM_BAR_X1 - HM_BAR_X0) * step / hm_barsteps & ~7);

	if (x > HM_BAR_X1)
		x = HM_BAR_X1;
	if (x <= drawn)
		return;
	HM_FillHR(drawn, x, HM_BAR_Y0, HM_BAR_Y0 + 4, 14);		// gold
	HM_FillHR(drawn, x, HM_BAR_Y0 + 4, HM_BAR_Y1 - 4, 13);	// ember
	HM_FillHR(drawn, x, HM_BAR_Y1 - 4, HM_BAR_Y1, 12);		// red
	drawn = x;
}

void ST_Progress(void)
{
#ifdef __WATCOMC__
	static int notchPosition=0;

	// Check for ESC press -- during startup all events eaten here
	I_StartupReadKeys();

	if (debugmode || fh_textstartup)
	{
		if (!fh_dots || !fh_dotsmax || fh_dotsshown < fh_dotsmax)
		{
			printf(".");
			fflush(stdout);
			fh_dotsshown++;
		}
	}
	else
	{
		notchPosition++;
		HM_BarTo(notchPosition);
	}
#else
	printf(".");
#endif
}


#if (APPVER_HEXENREV >= AV_HR_HEX10A)
//==========================================================================
//
// ST_NetProgress - indicates network progress
//
//==========================================================================

void ST_NetProgress(void)
{
#ifdef __WATCOMC__
	static int netnotchPosition=0;
	if (debugmode || fh_textstartup)
	{
		printf("*");
	}
	else
	{
		if(netnotchPosition<ST_MAX_NETNOTCHES)
		{
			ST_UpdateNetNotches(netnotchPosition);
			S_StartSound(NULL, SFX_DRIP);
			netnotchPosition++;
		}
	}
#endif
}
#endif // APPVER_HEXENREV >= AV_HR_HEX10A


//==========================================================================
//
// ST_NetDone - net progress complete
//
//==========================================================================
void ST_NetDone(void)
{
#if (APPVER_HEXENREV < AV_HR_HEX10A)
	if (debugmode || fh_textstartup)
	{
		printf(".");
	}
#else
	S_StartSound(NULL, SFX_PICKUP_WEAPON);
#endif
}


//==========================================================================
//
// ST_Message - gives debug message
//
//==========================================================================

void ST_Message(char *message, ...)
{
	va_list argptr;
	char buffer[80];

	va_start(argptr, message);
	vsprintf(buffer, message, argptr);
	va_end(argptr);

#if (APPVER_HEXENREV < AV_HR_HEX10A)
	if ( strlen(buffer) > 80 )
	{
		printf("Long debug message has overwritten memory\n");
		exit(1);
	}
#else
	if ( strlen(buffer) >= 80 )
	{
		I_Error("Long debug message has overwritten memory");
	}
#endif

#ifdef __WATCOMC__
	if (debugmode || fh_textstartup)
	{
		printf(buffer);
	}
#else
	printf(buffer);
#endif
}

//==========================================================================
//
// ST_RealMessage - gives user message
//
//==========================================================================

void ST_RealMessage(char *message, ...)
{
	va_list argptr;
	char buffer[80];

	va_start(argptr, message);
	vsprintf(buffer, message, argptr);
	va_end(argptr);

#if (APPVER_HEXENREV < AV_HR_HEX10A)
	if ( strlen(buffer) > 80 )
	{
		printf("Long debug message has overwritten memory\n");
		exit(1);
	}
#else
	if ( strlen(buffer) >= 80 )
	{
		I_Error("Long debug message has overwritten memory\n");
	}
#endif

	printf(buffer);		// Always print these messages
}



//==========================================================================
//
// ST_LoadScreen - loads startup graphic
//
//==========================================================================


char *ST_LoadScreen(void)
{
	int length,lump;
	char *buffer;

	lump = W_GetNumForName("STARTUP");
	length = W_LumpLength(lump);
	buffer = (char *)Z_Malloc(length, PU_STATIC, NULL);
	W_ReadLump(lump, buffer);
	return(buffer);
}
