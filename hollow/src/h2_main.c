
//**************************************************************************
//**
//** h2_main.c : Heretic 2 : Raven Software, Corp.
//**
//** $RCSfile: h2_main.c,v $
//** $Revision: 1.50 $
//** $Date: 96/01/16 13:02:28 $
//** $Author: bgokey $
//**
//**************************************************************************

// HEADER FILES ------------------------------------------------------------

#ifdef __WATCOMC__
#include <dos.h>
#include <conio.h>
#include <sys/types.h>
#include <direct.h>
#endif
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include "h2def.h"
#include "p_local.h"
#include "soundst.h"
#include "r_local.h"
#include "fh_cpu.h"

// MACROS ------------------------------------------------------------------

#define CONFIG_FILE_NAME "lytel.cfg"
#define MAXWADFILES 20

// TYPES -------------------------------------------------------------------

typedef struct
{
	char *name;
	void (*func)(char **args, int tag);
	int requiredArgs;
	int tag;
} execOpt_t;

// EXTERNAL FUNCTION PROTOTYPES --------------------------------------------

void R_ExecuteSetViewSize(void);
void D_CheckNetGame(void);
void G_BuildTiccmd(ticcmd_t *cmd);
void F_Drawer(void);
boolean F_Responder(event_t *ev);
void I_StartupKeyboard(void);
void I_StartupJoystick(void);
void I_ShutdownKeyboard(void);
void S_InitScript(void);

// PUBLIC FUNCTION PROTOTYPES ----------------------------------------------

void H2_ProcessEvents(void);
void SB_DrawOverlay(void);
void H2_DoAdvanceDemo(void);
void H2_AdvanceDemo(void);
void H2_StartTitle(void);
void H2_PageTicker(void);

// PRIVATE FUNCTION PROTOTYPES ---------------------------------------------

static void DrawMessage(void);
static void PageDrawer(void);
static void HandleArgs(void);
static void CheckRecordFrom(void);
static void AddWADFile(char *file);
static void DrawAndBlit(void);
static void ExecOptionFILE(char **args, int tag);
static void ExecOptionSCRIPTS(char **args, int tag);
static void ExecOptionDEVMAPS(char **args, int tag);
#if (APPVER_HEXENREV < AV_HR_HEX10A)
static void ExecOptionWARP(char **args, int tag);
#endif
static void ExecOptionSKILL(char **args, int tag);
static void ExecOptionPLAYDEMO(char **args, int tag);
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
static void ExecOptionMAXZONE(char **args, int tag);
#endif
static void CreateSavePath(void);
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
static void WarpCheck(void);
#endif

//#ifdef TIMEBOMB
#if (defined TIMEBOMB) || (defined APPVER_DEMO)
static void DoTimeBomb(void);
#endif

// EXTERNAL DATA DECLARATIONS ----------------------------------------------

extern boolean automapactive;
extern boolean MenuActive;
extern boolean con_active;
extern boolean askforquit;
extern char *SavePath;

// PUBLIC DATA DEFINITIONS -------------------------------------------------

boolean DevMaps;			// true = Map development mode
char *DevMapsDir = "";		// development maps directory
boolean shareware;			// true if only episode 1 present
boolean nomonsters;			// checkparm of -nomonsters
boolean respawnparm;		// checkparm of -respawn
boolean randomclass;		// checkparm of -randclass
boolean debugmode;			// checkparm of -debug
boolean ravpic;				// checkparm of -ravpic
boolean cdrom;				// true if cd-rom mode active
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
boolean cmdfrag;			// true if a CMD_FRAG packet should be sent out
#endif
boolean singletics;			// debug flag to cancel adaptiveness
boolean artiskip;			// whether shift-enter skips an artifact
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
int maxzone = 0x800000;		// Maximum allocated for zone heap (8meg default)
#endif
skill_t startskill;
int startepisode;
int startmap;
boolean autostart;
boolean advancedemo;
FILE *debugfile;
event_t events[MAXEVENTS];
int eventhead;
int eventtail;

// PRIVATE DATA DEFINITIONS ------------------------------------------------

#if (APPVER_HEXENREV >= AV_HR_HEX10A)
static int WarpMap;
#endif
static int demosequence;
static int pagetic;
static char *pagename;
#ifdef __NeXT__
static char *wadfiles[MAXWADFILES] =
{
	"/Novell/H2/source/hexen.wad"
};
#else
static char *wadfiles[MAXWADFILES] =
{
	"lytel.wad"
};
#endif
static execOpt_t ExecOptions[] =
{
	{ "-file", ExecOptionFILE, 1, 0 },
	{ "-scripts", ExecOptionSCRIPTS, 1, 0 },
	{ "-devmaps", ExecOptionDEVMAPS, 1, 0 },
#if (APPVER_HEXENREV < AV_HR_HEX10A)
	{ "-warp", ExecOptionWARP, 1, 0 },
#endif
	{ "-skill", ExecOptionSKILL, 1, 0 },
	{ "-playdemo", ExecOptionPLAYDEMO, 1, 0 },
	{ "-timedemo", ExecOptionPLAYDEMO, 1, 0 },
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
	{ "-maxzone", ExecOptionMAXZONE, 1, 0 },
#endif
	{ NULL, NULL, 0, 0 } // Terminator
};

// CODE --------------------------------------------------------------------

//==========================================================================
//
// H2_Main
//
//==========================================================================
void InitMapMusicInfo(void);

//---------------------------------------------------------------------------
//
// FastHexen: frame rate counter and benchmark screenshots
//
//---------------------------------------------------------------------------

static int fps_frames;
static int fps_lasttic;
static int fps_value;
static int fh_debugcard;            // -debugCard2 / -debugCard4: FPS on a POST card
static int fh_debugport = 0x80;
static int fh_shottic = -1;
static int fh_shotmenu = 0;
static int fh_quittic = -1;         // -fhquit tic: test runs, quit with frame count
static int fh_quitframes, fh_quitstart;
extern void MN_FHShowMenu(int which);

extern void MN_DrTextA(char *text, int x, int y);
extern int MN_TextAWidth(char *text);
extern void M_ScreenShot(void);
extern int ticcount;

static void FH_DrawFPS(void)
{
	char text[8];
	int tics;

	fps_frames++;
	tics = ticcount - fps_lasttic;
	if (tics >= 35)
	{
		fps_value = fps_frames * 35 / tics;
		fps_frames = 0;
		fps_lasttic = ticcount;
	}
	if (fh_debugcard)
	{ // show the frame rate in BCD on the POST code display
		int v = fps_value, out;
		if (fh_debugcard == 2)
		{
			if (v > 99) v = 99;
			out = ((v / 10) << 4) | (v % 10);
			outp(fh_debugport, out);
		}
		else
		{
			if (v > 9999) v = 9999;
			out = ((v / 1000) << 12) | (((v / 100) % 10) << 8)
				| (((v / 10) % 10) << 4) | (v % 10);
			outpw(fh_debugport, out);
		}
	}
	if (fh_showfps)
	{
		sprintf(text, "%d", fps_value);
		MN_DrTextA(text, FH_VIRTX(viewwindowx + scaledviewwidth) - MN_TextAWidth(text) - 4,
			FH_VIRTY(viewwindowy) + 2);
	}
}

static void FH_Options(void)
{
	int p;

	// FastHexen command line options (override HEXEN.CFG)
	if (M_CheckParm("-high")) fh_detail = 0;
	if (M_CheckParm("-low")) fh_detail = 1;
	if (M_CheckParm("-potato")) fh_detail = 2;
	if (fh_detail < 0 || fh_detail > 2) fh_detail = 0;
	FH_InitCPU();
	ST_Message("CPU: %s%s\n", fh_cpunames[fh_cpusel],
		fh_cpu == CPU_AUTO ? " (detected)" : "");
	if (M_CheckParm("-flatsurfaces")) fh_flatsurfaces = 1;
	if (M_CheckParm("-flatterSpan")) fh_flatsurfaces = 1;
	if (M_CheckParm("-flatSpan")) fh_flatsurfaces = 2;
	if (M_CheckParm("-defSpan")) fh_flatsurfaces = 0;
	if (M_CheckParm("-defSky")) fh_flatsky = 0;
	if (M_CheckParm("-flatInv")) fh_notrans = 1;
	if (M_CheckParm("-saturn")) fh_notrans = 2;
	if (M_CheckParm("-translucent") || M_CheckParm("-defInv")) fh_notrans = 0;
	if (M_CheckParm("-near")) fh_near = 1;
	if (M_CheckParm("-far")) fh_near = 0;
	if (M_CheckParm("-vsync")) fh_vsync = 1;
	if (M_CheckParm("-fixDAC")) fh_fixdac = 1;
	if (M_CheckParm("-debugCard2")) fh_debugcard = 2;
	if (M_CheckParm("-debugCard4")) fh_debugcard = 4;
	p = M_CheckParm("-debugPort");
	if (p && p < myargc - 1)
		sscanf(myargv[p + 1], "%x", &fh_debugport);
	if (M_CheckParm("-novsync")) fh_vsync = 0;
	if (M_CheckParm("-nofps")) fh_showfps = 0;
	if (M_CheckParm("-csv")) fh_csv = 1;
	p = M_CheckParm("-size");
	if (p && p < myargc-1)
	{
		extern int screenblocks;
		screenblocks = atoi(myargv[p+1]);
		if (screenblocks < 3) screenblocks = 3;
		if (screenblocks > 11) screenblocks = 11;
	}
	if (fh_flatsurfaces < 0 || fh_flatsurfaces > 2) fh_flatsurfaces = 0;
	if (fh_notrans < 0 || fh_notrans > 2) fh_notrans = 0;
	if (M_CheckParm("-flatsky")) fh_flatsky = 1;
	if (M_CheckParm("-flatwalls")) fh_flatwalls = 1;
	if (M_CheckParm("-flatsprites")) fh_flatsprites = 1;
	if (M_CheckParm("-flatweapon")) fh_flatweapon = 1;
	if (M_CheckParm("-notrans")) fh_notrans = 1;
	if (M_CheckParm("-fps")) fh_showfps = 1;
	if (M_CheckParm("-uncapped")) fh_uncapped = 1;
	if (M_CheckParm("-capped")) fh_uncapped = 0;
	p = M_CheckParm("-fhshot");
	if (p && p < myargc-1)
		fh_shottic = atoi(myargv[p+1]);
	p = M_CheckParm("-fhquit");
	if (p && p < myargc-1)
		fh_quittic = atoi(myargv[p+1]);
	p = M_CheckParm("-fhmenu");
	if (p && p < myargc-1)
		fh_shotmenu = atoi(myargv[p+1]);
}

void H2_Main(void)
{
	int p;

	M_FindResponseFile();
	setbuf(stdout, NULL);
#if (APPVER_HEXENREV < AV_HR_HEX10A) // From Heretic
	startskill = sk_medium;
	startepisode = 1;
	startmap = 1;
	autostart = false;
#else
	startepisode = 1;
	autostart = false;
	startskill = sk_medium;
	startmap = 1;
#endif
	shareware = false; // Always false for Hexen

	HandleArgs();

#if (APPVER_HEXENREV < AV_HR_HEX10A) // Moved and modified below
	if(autostart)
	{
		ST_Message("Warp to Map %d, Skill %d\n", startmap, startskill+1);
	}
#endif
	// Initialize subsystems

	ST_Message(FH_BANNER);
	ST_Message("V_Init: allocate screens.\n");
	V_Init();

	// Load defaults before initing other systems
	ST_Message("M_LoadDefaults: Load system defaults.\n");
	M_LoadDefaults(CONFIG_FILE_NAME);
	{
		extern int fh_textstartup;
		fh_textstartup = 0;	// Lytelfort: always the picture loading screen
#ifdef FH_BACKBUF
		fh_textstartup = 1;	// these cards can't show the 640x480 picture
#endif
		if (M_ParmExists("-textstartup"))
			fh_textstartup = 1;
	}
	{
		extern void FH_TextTitle(void);
		FH_TextTitle();
	}
	FH_Options();

	// Now that the savedir is loaded from .CFG, make sure it exists
	CreateSavePath();

	// HEXEN MODIFICATION:
	// There is a realloc() in W_AddFile() that might fail if the zone
	// heap has been previously allocated, so we need to initialize the
	// WAD files BEFORE the zone memory initialization.
	ST_Message("W_Init: Init WADfiles.\n");
	W_InitMultipleFiles(wadfiles);

//#ifdef TIMEBOMB
#if (defined TIMEBOMB) || (defined APPVER_DEMO)
	DoTimeBomb();
#endif

	ST_Message("Z_Init: Init zone memory allocation daemon.\n");
	Z_Init();

#ifdef __WATCOMC__
	I_StartupKeyboard();
	I_StartupJoystick();
#endif

	ST_Message("MN_Init: Init menu system.\n");
	MN_Init();

	ST_Message("CT_Init: Init chat mode data.\n");
	CT_Init();

	InitMapMusicInfo();		// Init music fields in mapinfo

#ifdef __WATCOMC__
	ST_Message("S_InitScript\n");
	S_InitScript();
#endif

#if (APPVER_HEXENREV < AV_HR_HEX10A)
	ST_Message("SN_InitSequenceScript:  Registering sound sequences.\n");
#else
	ST_Message("SN_InitSequenceScript: Registering sound sequences.\n");
#endif
	SN_InitSequenceScript();
	ST_Message("I_Init: Setting up machine state.\n");
	I_Init();

#if (APPVER_HEXENREV < AV_HR_HEX10A)
	ST_Message("ST_Init: Init startup screen\n");
#else
	ST_Message("ST_Init: Init startup screen.\n");
#endif
	ST_Init();

#if (APPVER_HEXENREV >= AV_HR_HEX10A)
	S_StartSongName("orb", true);
#endif

#if (APPVER_HEXENREV >= AV_HR_HEX11A)
	// Show version message now, so it's visible during R_Init()
	ST_Message("Executable: "VERSIONTEXT".\n");
#endif

	ST_Message("R_Init: Init Hexen refresh daemon");
	{
		extern void FH_DotsBegin(void), FH_DotsEnd(void);
		FH_DotsBegin();
		R_Init();
		FH_DotsEnd();	// ends the line (nothing on the graphic screen)
	}

#if (APPVER_HEXENREV >= AV_HR_HEX10A)
	if (M_CheckParm("-net")) ST_NetProgress();	// Console player found
#endif

	ST_Message("P_Init: Init Playloop state.\n");
	P_Init();

#if (APPVER_HEXENREV >= AV_HR_HEX10A)
	// Check for command line warping. Follows P_Init() because the
	// MAPINFO.TXT script must be already processed.
	WarpCheck();

	if(autostart)
	{
		ST_Message("Warp to Map %d (\"%s\":%d), Skill %d\n",
			WarpMap, P_GetMapName(startmap), startmap, startskill+1);
	}
#endif

	ST_Message("D_CheckNetGame: Checking network game status.\n");
	D_CheckNetGame();

	ST_Message("SB_Init: Loading patches.\n");
	SB_Init();
	
	CheckRecordFrom();

	p = M_CheckParm("-record");
	if(p && p < myargc-1)
	{
#ifdef HOLLOW_DEVLUMPS
		{ extern void HM_BotInit(void); HM_BotInit(); }
#endif
		G_RecordDemo(startskill, 1, startepisode, startmap, myargv[p+1]);
		H2_GameLoop(); // Never returns
	}

	p = M_CheckParm("-playdemo");
	if(p && p < myargc-1)
	{
		singledemo = true; // Quit after one demo
		G_DeferedPlayDemo(myargv[p+1]);
		H2_GameLoop(); // Never returns
	}

	p = M_CheckParm("-timedemo");
	if(p && p < myargc-1)
	{
		G_TimeDemo(myargv[p+1]);
		H2_GameLoop(); // Never returns
	}

	if (FH_BenchInit())
	{ // FastHexen -bench FILE.BNC [demo]
		FH_BenchStart();
		H2_GameLoop(); // Never returns
	}

	p = M_CheckParm("-loadgame");
	if(p && p < myargc-1)
	{
		G_LoadGame(atoi(myargv[p+1]));
	}

	if(gameaction != ga_loadgame)
	{
		UpdateState |= I_FULLSCRN;
		BorderNeedRefresh = true;
		if(autostart || netgame)
		{
			G_StartNewInit();
			G_InitNew(startskill, startepisode, startmap);
		}
		else
		{
			H2_StartTitle();
		}
	}
	H2_GameLoop(); // Never returns
}

//==========================================================================
//
// HandleArgs
//
//==========================================================================

static void HandleArgs(void)
{
	int p;
	execOpt_t *opt;

	nomonsters = M_ParmExists("-nomonsters");
	respawnparm = M_ParmExists("-respawn");
	randomclass = M_ParmExists("-randclass");
	ravpic = M_ParmExists("-ravpic");
	artiskip = M_ParmExists("-artiskip");
	debugmode = M_ParmExists("-debug");
	if (M_ParmExists("-textstartup"))
	{
		extern int fh_textstartup;
		fh_textstartup = 1;
	}
	deathmatch = M_ParmExists("-deathmatch");
	cdrom = M_ParmExists("-cdrom");
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
	cmdfrag = M_ParmExists("-cmdfrag");
#endif

	// Process command line options
	for(opt = ExecOptions; opt->name != NULL; opt++)
	{
		p = M_CheckParm(opt->name);
		if(p && p < myargc-opt->requiredArgs)
		{
			opt->func(&myargv[p], opt->tag);
		}
	}

	// Look for an external device driver
	I_CheckExternDriver();
}

//==========================================================================
//
// WarpCheck
//
//==========================================================================

#if (APPVER_HEXENREV < AV_HR_HEX10A)
static void ExecOptionWARP(char **args, int tag)
#else
static void WarpCheck(void)
#endif
{
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
	int p;
	int map;

	p = M_CheckParm("-warp");
	if(p && p < myargc-1)
#endif
	{
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
		WarpMap = atoi(myargv[p+1]);
		map = P_TranslateMap(WarpMap);
		if(map == -1)
#else
		startmap = atoi(args[1]);
		if(startmap < 1 || startmap > 99)
#endif
		{ // Couldn't find real map number
			startmap = 1;
			ST_Message("-WARP: Invalid map number.\n");
		}
		else
		{ // Found a valid startmap
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
			startmap = map;
#endif
			autostart = true;
		}
	}
#if (APPVER_HEXENREV >= AV_HR_HEX11A)
	else
	{
		WarpMap = 1;
		startmap = P_TranslateMap(1);
		if(startmap == -1)
		{
			startmap = 1;
		}
	}
#endif
}

//==========================================================================
//
// ExecOptionSKILL
//
//==========================================================================

static void ExecOptionSKILL(char **args, int tag)
{
	startskill = args[1][0]-'1';
	autostart = true;
}

//==========================================================================
//
// ExecOptionFILE
//
//==========================================================================

static void ExecOptionFILE(char **args, int tag)
{
	int p;

	p = M_CheckParm("-file");
	while(++p != myargc && myargv[p][0] != '-')
	{
		AddWADFile(myargv[p]);
	}
}


//==========================================================================
//
// ExecOptionPLAYDEMO
//
//==========================================================================

static void ExecOptionPLAYDEMO(char **args, int tag)
{
	char file[256];

	sprintf(file, "%s.lmp", args[1]);
	AddWADFile(file);
	ST_Message("Playing demo %s.lmp.\n", args[1]);
}

//==========================================================================
//
// ExecOptionSCRIPTS
//
//==========================================================================

static void ExecOptionSCRIPTS(char **args, int tag)
{
	sc_FileScripts = true;
	sc_ScriptsDir = args[1];
}

//==========================================================================
//
// ExecOptionDEVMAPS
//
//==========================================================================

static void ExecOptionDEVMAPS(char **args, int tag)
{
	DevMaps = true;
	ST_Message("Map development mode enabled:\n");
	ST_Message("[config    ] = %s\n", args[1]);
	SC_OpenFileCLib(args[1]);
	SC_MustGetStringName("mapsdir");
	SC_MustGetString();
	ST_Message("[mapsdir   ] = %s\n", sc_String);
	DevMapsDir = malloc(strlen(sc_String)+1);
	strcpy(DevMapsDir, sc_String);
	SC_MustGetStringName("scriptsdir");
	SC_MustGetString();
	ST_Message("[scriptsdir] = %s\n", sc_String);
	sc_FileScripts = true;
	sc_ScriptsDir = malloc(strlen(sc_String)+1);
	strcpy(sc_ScriptsDir, sc_String);
	while(SC_GetString())
	{
		if(SC_Compare("file"))
		{
			SC_MustGetString();
			AddWADFile(sc_String);
		}
		else
		{
			SC_ScriptError(NULL);
		}
	}
	SC_Close();
}


#if (APPVER_HEXENREV >= AV_HR_HEX10A)
long superatol(char *s)
{
	long int n=0, r=10, x, mul=1;
	char *c=s;

	for (; *c; c++)
	{
		x = (*c & 223) - 16;

		if (x == -3)
		{
			mul = -mul;
		}
		else if (x == 72 && r == 10)
		{
			n -= (r=n);
			if (!r) r=16;
			if (r<2 || r>36) return -1;
		}
		else
		{
			if (x>10) x-=39;
			if (x >= r) return -1;
			n = (n*r) + x;
		}
	}
	return(mul*n);
}


static void ExecOptionMAXZONE(char **args, int tag)
{
	int size;
	
	size = superatol(args[1]);
	if (size < MINIMUM_HEAP_SIZE) size = MINIMUM_HEAP_SIZE;
	if (size > MAXIMUM_HEAP_SIZE) size = MAXIMUM_HEAP_SIZE;
	maxzone = size;
}
#endif // APPVER_HEXENREV >= AV_HR_HEX10A

//==========================================================================
//
// H2_GameLoop
//
//==========================================================================

void H2_GameLoop(void)
{
	if(M_CheckParm("-debugfile"))
	{
		char filename[20];
		sprintf(filename, "debug%i.txt", consoleplayer);
		debugfile = fopen(filename,"w");
	}
	I_InitGraphics();
	while(1)
	{
		if (fh_benchnext)
			FH_BenchNext();     // FastHexen -bench: next run
		// Frame syncronous IO operations
		I_StartFrame();

		// Process one or more tics
		if(singletics)
		{
			I_StartTic();
			H2_ProcessEvents();
			G_BuildTiccmd(&netcmds[consoleplayer][maketic%BACKUPTICS]);
			if(advancedemo)
			{
				H2_DoAdvanceDemo();
			}
			G_Ticker();
			gametic++;
			maketic++;
		}
		else if (fh_uncapped && gamestate == GS_LEVEL && !netgame)
		{ // FastHexen: draw frames between tics
			FH_SetUncapped(1);
			FH_TryRunTicsUncapped();
		}
		else
		{
			FH_SetUncapped(0);
			// Will run at least one tic
			TryRunTics();
		}

		// Move positional sounds
#if (APPVER_HEXENREV < AV_HR_HEX10A) // From Heretic
		S_UpdateSounds(players[consoleplayer].mo);
#else
		S_UpdateSounds(players[displayplayer].mo);
#endif

		DrawAndBlit();
		FH_BenchFrame();
	}
}

//==========================================================================
//
// H2_ProcessEvents
//
// Send all the events of the given timestamp down the responder chain.
//
//==========================================================================

#ifdef HOLLOW_DEVLUMPS
// Development: -hmkeys FILE plays "tic key" lines (35 tics a second) as
// key presses; key is a number, a letter, or esc/enter/up/down/left/right/
// shot (screenshot). Lets menus be tested without a keyboard.
static void HM_DevKeys(void)
{
	static FILE *f;
	static int started = -1, nexttic = -1, nextkey;
	static int upkey = -1, uptic;
	char name[32];
	event_t ev;

	if (started == -1)
	{
		int p = M_CheckParm("-hmkeys");
		started = ticcount;
		if (p && p < myargc-1)
			f = fopen(myargv[p+1], "r");
	}
	if (upkey >= 0 && ticcount >= uptic)
	{
		ev.type = ev_keyup; ev.data1 = upkey;
		H2_PostEvent(&ev);
		upkey = -1;
	}
	if (!f)
		return;
	if (nexttic < 0)
	{
		if (fscanf(f, "%d %31s", &nexttic, name) != 2)
		{
			fclose(f); f = NULL;
			return;
		}
		if (!strcmp(name, "esc")) nextkey = KEY_ESCAPE;
		else if (!strcmp(name, "enter")) nextkey = KEY_ENTER;
		else if (!strcmp(name, "up")) nextkey = KEY_UPARROW;
		else if (!strcmp(name, "down")) nextkey = KEY_DOWNARROW;
		else if (!strcmp(name, "left")) nextkey = KEY_LEFTARROW;
		else if (!strcmp(name, "right")) nextkey = KEY_RIGHTARROW;
		else if (!strcmp(name, "shot")) nextkey = -2;
		else if (name[1] == 0) nextkey = name[0];
		else nextkey = atoi(name);
	}
	if (ticcount - started >= nexttic && upkey < 0)
	{
		FILE *lf = fopen("HMKEYS.LOG", "a");
		if (lf) { fprintf(lf, "%d %d gs=%d\n", ticcount - started, nextkey, gamestate); fclose(lf); }
		if (nextkey == -2)
		{
			extern void M_ScreenShot(void);
			M_ScreenShot();
		}
		else
		{
			ev.type = ev_keydown; ev.data1 = nextkey;
			H2_PostEvent(&ev);
			upkey = nextkey; uptic = ticcount + 3;
		}
		nexttic = -1;
	}
}
#endif

void H2_ProcessEvents(void)
{
	event_t *ev;

#ifdef HOLLOW_DEVLUMPS
	HM_DevKeys();
#endif

	for(; eventtail != eventhead; eventtail = (++eventtail)&(MAXEVENTS-1))
	{
		ev = &events[eventtail];
		if(F_Responder(ev))
		{
			continue;
		}
		if(MN_Responder(ev))
		{
			continue;
		}
		G_Responder(ev);
	}
}

//==========================================================================
//
// H2_PostEvent
//
// Called by the I/O functions when input is detected.
//
//==========================================================================

void H2_PostEvent(event_t *ev)
{
	events[eventhead] = *ev;
	eventhead = (++eventhead)&(MAXEVENTS-1);
}

//==========================================================================
//
// DrawAndBlit
//
//==========================================================================

static void DrawAndBlit(void)
{
#ifdef FH_DIRECT
	extern int screenblocks;
	extern int InfoType;
#endif
	// Change the view size if needed
	if(setsizeneeded)
	{
		R_ExecuteSetViewSize();
	}

	// Do buffered drawing
	switch(gamestate)
	{
		case GS_LEVEL:
			if(!gametic)
			{
				break;
			}
			if(automapactive)
			{
				AM_Drawer();
			}
			else
			{
				FH_InterpolateBegin();
				R_RenderPlayerView(&players[displayplayer]);
				FH_InterpolateEnd();
				if (fh_usedmmx)
					FH_EMMS();      // MMX drawers ran: free the FPU again
			}
#ifdef FH_DIRECT
			if (!automapactive && !(MenuActive && InfoType) && FHY_Direct())
			{ // view is in the page already: status bar, border, then overlays
				fh_directframe = 1;
				if (screenblocks > 10)
					FHY_OverlayOn();
				fhy_sbmode = 1;
				SB_Drawer();
				fhy_sbmode = 0;
				FHY_OverlayOff();
				FHY_Composite();
				FHY_OverlayOn();
				SB_DrawOverlay();	// Hollow: orb tops over the view
				FH_DrawFPS();
				CT_Drawer();
				break;
			}
#endif
			FH_DrawFPS();
			CT_Drawer();
			UpdateState |= I_FULLVIEW;
			SB_Drawer();
			break;
		case GS_INTERMISSION:
			IN_Drawer();
			break;
		case GS_FINALE:
			F_Drawer();
			break;
		case GS_DEMOSCREEN:
			PageDrawer();
			break;
	}

	if(paused && !MenuActive && !askforquit && !con_active)
	{
		if(!netgame)
		{
			V_DrawPatch(160, FH_VIRTY(viewwindowy)+5, W_CacheLumpName("PAUSED",
				PU_CACHE));
		}
		else
		{
			V_DrawPatch(160, 70, W_CacheLumpName("PAUSED",
				PU_CACHE));
		}
	}

	// Hollow: character screen
	RPG_Drawer();

	// Draw current message
	DrawMessage();

	// Hollow: drop-down console
	{
		extern void CON_Drawer(void);
		CON_Drawer();
	}

	if (fh_quittic >= 0 && gamestate == GS_LEVEL)
	{
		if (!fh_quitframes++)
			fh_quitstart = ticcount;
		if (gametic >= fh_quittic)
		{
			FILE *f = fopen("FHQUIT.TXT", "w");
			int t = ticcount - fh_quitstart;
			fprintf(f, "%d frames in %d tics: %d.%02d fps\n", fh_quitframes, t,
				fh_quitframes * 35 / t, (fh_quitframes * 3500 / t) % 100);
			fclose(f);
			I_Quit();
		}
	}
	if (fh_shottic >= 0 && gametic == fh_shottic && gamestate == GS_LEVEL)
	{
		if (fh_shotmenu)
			MN_FHShowMenu(fh_shotmenu);
		MN_Drawer();
#ifdef FH_DIRECT
		if (fh_directframe)
			FHY_ReadPage();
#endif
		M_ScreenShot ();
		players[consoleplayer].messageTics = 0;
		fh_shottic = -1;
	}

	// Draw Menu
	MN_Drawer();
#ifdef FH_DIRECT
	FHY_OverlayOff();
#endif

	// Send out any new accumulation
	NetUpdate();

	// Flush buffered stuff to screen
	I_Update();
}

//==========================================================================
//
// DrawMessage
//
//==========================================================================

static void DrawMessage(void)
{
	player_t *player;

	player = &players[consoleplayer];
	if(player->messageTics <= 0 || !player->message)
	{ // No message
		return;
	}
#if (APPVER_HEXENREV >= AV_HR_HEX10A)
	if(player->yellowMessage)
	{
		MN_DrTextAYellow(player->message, 
			160-MN_TextAWidth(player->message)/2, 1);
	}
	else
#endif
	{
		MN_DrTextA(player->message, 160-MN_TextAWidth(player->message)/2, 1);
	}
}

//==========================================================================
//
// H2_PageTicker
//
//==========================================================================

void H2_PageTicker(void)
{
	if(--pagetic < 0)
	{
		H2_AdvanceDemo();
	}
}

//==========================================================================
//
// PageDrawer
//
//==========================================================================

static void PageDrawer(void)
{
	V_DrawRawScreen(W_CacheLumpName(pagename, PU_CACHE));
	if(demosequence == 1)
	{
		V_DrawPatch(4, 160, W_CacheLumpName("ADVISOR", PU_CACHE));
	}
	UpdateState |= I_FULLSCRN;
}

//==========================================================================
//
// H2_AdvanceDemo
//
// Called after each demo or intro demosequence finishes.
//
//==========================================================================

void H2_AdvanceDemo(void)
{
	advancedemo = true;
}

//==========================================================================
//
// H2_DoAdvanceDemo
//
//==========================================================================

// Hollow: play a demo only if the WAD has one, otherwise show the title
static void HM_PlayDemoOrTitle(char *name)
{
	if(W_CheckNumForName(name) != -1)
	{
		G_DeferedPlayDemo(name);
		return;
	}
	pagetic = 280;
	gamestate = GS_DEMOSCREEN;
	pagename = "TITLE";
}

void H2_DoAdvanceDemo(void)
{
	players[consoleplayer].playerstate = PST_LIVE; // don't reborn
	advancedemo = false;
	usergame = false; // can't save/end game here
	paused = false;
	gameaction = ga_nothing;
	demosequence = (demosequence+1)%7;
	switch(demosequence)
	{
		case 0:
#if (APPVER_HEXENREV < AV_HR_HEX10A) && (defined APPVER_DEMO)
			pagetic = 350;
#else
			pagetic = 280;
#endif
			gamestate = GS_DEMOSCREEN;
			pagename = "TITLE";
			S_StartSongName("hmtitle", true);
			break;
		case 1:
#if (APPVER_HEXENREV < AV_HR_HEXDEMOA)
			pagetic = 140;
#elif (APPVER_HEXENREV < AV_HR_HEX10A)
			pagetic = 200;
#else
			pagetic = 210;
#endif
			gamestate = GS_DEMOSCREEN;
			pagename = "TITLE";
			break;
		case 2:
			BorderNeedRefresh = true;
			UpdateState |= I_FULLSCRN;
#if (APPVER_HEXENREV >= AV_HR_HEX10A) || (!defined APPVER_DEMO)
			HM_PlayDemoOrTitle("demo1");
#endif
			break;
		case 3:
			pagetic = 200;
			gamestate = GS_DEMOSCREEN;
			pagename = "CREDIT";
			break;
		case 4:
			BorderNeedRefresh = true;
			UpdateState |= I_FULLSCRN;
#if (APPVER_HEXENREV >= AV_HR_HEX10A) || (!defined APPVER_DEMO)
			HM_PlayDemoOrTitle("demo2");
#endif
			break;
		case 5:
			pagetic = 200;
			gamestate = GS_DEMOSCREEN;
#if (APPVER_HEXENREV < AV_HR_HEXDEMOA) // From Heretic
			if(shareware)
			{
				pagename = "ORDER";
			}
			else
			{
				pagename = "CREDIT";
			}
#else
			pagename = "CREDIT";
#endif
			break;
		case 6:
			BorderNeedRefresh = true;
			UpdateState |= I_FULLSCRN;
#if (APPVER_HEXENREV >= AV_HR_HEX10A) || (!defined APPVER_DEMO)
			HM_PlayDemoOrTitle("demo3");
#endif
			break;
	}
}

//==========================================================================
//
// H2_StartTitle
//
//==========================================================================

void H2_StartTitle(void)
{
	gameaction = ga_nothing;
	demosequence = -1;
	H2_AdvanceDemo();
}

//==========================================================================
//
// CheckRecordFrom
//
// -recordfrom <savegame num> <demoname>
//
//==========================================================================

static void CheckRecordFrom(void)
{
	int p;

	p = M_CheckParm("-recordfrom");
	if(!p || p > myargc-2)
	{ // Bad args
		return;
	}
	G_LoadGame(atoi(myargv[p+1]));
	G_DoLoadGame(); // Load the gameskill etc info from savegame
	G_RecordDemo(gameskill, 1, gameepisode, gamemap, myargv[p+2]);
	H2_GameLoop(); // Never returns
}

//==========================================================================
//
// AddWADFile
//
//==========================================================================

static void AddWADFile(char *file)
{
	int i;
	char *new;

	ST_Message("Adding external file: %s\n", file);
	i = 0;
	while(wadfiles[i])
	{
		i++;
	}
	new = malloc(strlen(file)+1);
	strcpy(new, file);
	wadfiles[i] = new;
}

#ifdef __WATCOMC__
#if (APPVER_HEXENREV < AV_HR_HEX11A)
void CleanExit(void)
{
	union REGS regs;

	I_ShutdownKeyboard();
	regs.x.eax = 0x3;
	int386(0x10, &regs, &regs);
	printf("Exited from FastHexen.\n");
	exit(1);
}
#endif
#endif

//==========================================================================
//
// FixedDiv
//
//==========================================================================

fixed_t FixedDiv(fixed_t a, fixed_t b)
{
	if((abs(a)>>14) >= abs(b))
	{
		return((a^b)<0 ? MININT : MAXINT);
	}
	return(FixedDiv2(a, b));
}


//==========================================================================
//
// CreateSavePath
//
//==========================================================================

static void CreateSavePath(void)
{
	char creationPath[121];
	int len;

	if(cdrom == true)
	{
		SavePath = "c:\\hexndata\\";
	}
	len = strlen(SavePath);
	if (len >= 120) I_Error("Save path too long\n");
	strcpy(creationPath, SavePath);
#ifdef __WATCOMC__
	creationPath[len-1] = 0;
	mkdir(creationPath);
#endif
}

//#ifdef TIMEBOMB
#if (defined TIMEBOMB) || (defined APPVER_DEMO)
//==========================================================================
//
// DoTimeBomb
//
//==========================================================================

static void DoTimeBomb(void)
{
#ifdef __WATCOMC__
#ifndef APPVER_DEMO // VERSIONS RESTORATION: Repurpose function
	time_t timeOfDay;
	struct tm timeBuffer;

	timeOfDay = time(NULL);
	_localtime(&timeOfDay, &timeBuffer);
	if(timeBuffer.tm_year != TIMEBOMB_YEAR 
	|| timeBuffer.tm_yday < TIMEBOMB_STARTDATE 
	|| timeBuffer.tm_yday > TIMEBOMB_ENDDATE)
	{
		I_Error("W_InitWadfiles:  Wad file doesn't have IWAD or PWAD id\n");
	}
 
	printf("\n===============================================================================\n");
#if (APPVER_HEXENREV < AV_HR_HEXDEMOA) // Looks like this was changed later
	printf("                                   HEXEN BETA\n");
	printf("                               Do Not Distribute!\n");
#else
	printf("                                     Hollow\n\n");
	printf("                           Beta -- Do Not Distribute!\n");
#endif
	printf("                           Press any key to continue.\n");
	printf("===============================================================================\n");
#else
	printf("\n===============================================================================\n");
#if (APPVER_HEXENREV < AV_HR_HEX10A)
	printf("                                     Hollow\n");
	printf("                              4 Level Beta Release\n\n");
#else
	printf("                                     Hollow\n\n");
	printf("                              4 Level Demo Version\n");
#endif
	printf("                           Press any key to continue.\n");
	printf("===============================================================================\n");
#endif
	
	getch();
	printf("\n");
#endif
}
#endif
