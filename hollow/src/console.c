//**************************************************************************
//**
//** console.c : Hollow's drop-down console
//**
//** The ` key (left of 1) drops a console over the top of the screen.
//** Type a command and press Enter; HELP lists them. The game pauses
//** while it is open in single player.
//**
//**************************************************************************

#include <ctype.h>
#include <stdarg.h>
#include "h2def.h"
#include "p_local.h"
#include "soundst.h"

extern void MN_DrTextA(char *text, int x, int y);
extern void MN_DrTextAYellow(char *text, int x, int y);
extern int MN_TextAWidth(char *text);
extern boolean MenuActive;
extern boolean BorderNeedRefresh;
extern boolean SB_ConsoleCheat(char *name, char *arg);
extern int fh_showfps;

#define CON_LINES	9		// scrollback shown
#define CON_KEEP	32		// scrollback kept
#define CON_WIDTH	60
#define CON_HEIGHT	100		// rows when fully down
#define CON_STRIP	10		// background strip height

boolean con_active;
static int con_height;			// rows currently shown (slides)
static char con_input[CON_WIDTH + 1];
static int con_len;
static char con_last[CON_WIDTH + 1];	// up arrow recalls this
static char con_text[CON_KEEP][CON_WIDTH + 1];
static boolean con_yellow[CON_KEEP];
static int con_count;			// lines written so far
static boolean con_paused;
static boolean con_shift;

static void Print(boolean yellow, char *fmt, ...)
{
	va_list ap;
	char buf[256], *s, *nl;

	va_start(ap, fmt);
	vsprintf(buf, fmt, ap);
	va_end(ap);
	for (s = buf; s; s = nl)
	{
		int n = con_count % CON_KEEP;

		nl = strchr(s, '\n');
		if (nl)
			*nl++ = 0;
		strncpy(con_text[n], s, CON_WIDTH);
		con_text[n][CON_WIDTH] = 0;
		con_yellow[n] = yellow;
		con_count++;
		if (nl && !*nl)
			break;
	}
}

static void Open(boolean open)
{
	if (open == con_active)
		return;
	con_active = open;
	if (open)
	{
		if (!con_count)
			Print(true, "LYTELFORT CONSOLE.  TYPE HELP FOR COMMANDS.");
		if (!netgame && !demoplayback && !paused)
		{
			paused = true;
			con_paused = true;
		}
	}
	else
	{
		if (con_paused)
			paused = false;
		con_paused = false;
		BorderNeedRefresh = true;
	}
	S_StartSound(NULL, SFX_DOOR_LIGHT_CLOSE);
}

static player_t *Player(void)
{
	return &players[consoleplayer];
}

static boolean InLevel(void)
{
	if (gamestate != GS_LEVEL || !Player()->mo)
	{
		Print(false, "NOT IN A GAME.");
		return false;
	}
	return true;
}

// copy the player's last message into the console
static void Echo(void)
{
	player_t *p = Player();

	if (p->message[0])
		Print(false, "%s", p->message);
}

static void Summon(char *what)
{
	static struct { char *name; mobjtype_t type; } list[] = {
		{ "ghoul", MT_ETTIN }, { "knight", MT_CENTAUR }, { "imp", MT_FIREDEMON },
		{ "cultist", MT_BISHOP }, { NULL, 0 }
	};
	player_t *p = Player();
	mobj_t *mo;
	angle_t an;
	int i;

	for (i = 0; list[i].name; i++)
		if (!strcmp(list[i].name, what))
			break;
	if (!list[i].name)
	{
		Print(false, "SUMMON GHOUL, KNIGHT, IMP OR CULTIST.");
		return;
	}
	{	// try in front, then further out and to the sides
		static int dist[] = { 96, 160, 128, 128, 200, 200 };
		static int turn[] = { 0, 0, 40, -40, 25, -25 };
		int k;

		for (k = 0; k < 6; k++)
		{
			an = (p->mo->angle + (angle_t)(turn[k] * (ANG45 / 45))) >> ANGLETOFINESHIFT;
			mo = P_SpawnMobj(p->mo->x + dist[k] * finecosine[an],
				p->mo->y + dist[k] * finesine[an], ONFLOORZ, list[i].type);
			mo->angle = p->mo->angle + ANG180;
			if (P_TestMobjLocation(mo))
			{
				Print(false, "A %s APPEARS.", what);
				return;
			}
			P_RemoveMobj(mo);
		}
		Print(false, "NO ROOM THERE.");
	}
}

static void Help(void)
{
	Print(true, "GOD  NOCLIP  KILL  HEALTH  KEYS  WEAPONS  ITEMS");
	Print(true, "GIVE ALL | XP N | GOLD N | LEVEL N | POINTS N");
	Print(true, "RELIC MAGIC|RARE|UNIQUE   SUMMON GHOUL|KNIGHT|IMP|CULTIST");
	Print(true, "WARP N  HERO [0|1]  RESTART  REVEAL  FPS  CLEAR  QUIT");
}

static void Execute(char *line)
{
	char cmd[CON_WIDTH + 1], arg[CON_WIDTH + 1], *s;
	player_t *p = Player();
	int n;

	cmd[0] = arg[0] = 0;
	for (s = line; *s; s++)
		*s = tolower(*s);
	sscanf(line, "%60s %60s", cmd, arg);
	if (!cmd[0])
		return;
	Print(false, "> %s", line);
	n = atoi(arg);
	p->message[0] = 0;

	if (!strcmp(cmd, "help") || !strcmp(cmd, "?"))
		Help();
	else if (!strcmp(cmd, "clear"))
		con_count = 0;
	else if (!strcmp(cmd, "quit"))
		I_Quit();
	else if (!strcmp(cmd, "fps"))
	{
		fh_showfps = !fh_showfps;
		Print(false, fh_showfps ? "FPS COUNTER ON" : "FPS COUNTER OFF");
	}
	else if (!InLevel())
		return;
	else if (!strcmp(cmd, "god") || !strcmp(cmd, "noclip") || !strcmp(cmd, "kill")
		|| !strcmp(cmd, "health") || !strcmp(cmd, "keys") || !strcmp(cmd, "weapons")
		|| !strcmp(cmd, "items") || !strcmp(cmd, "restart") || !strcmp(cmd, "reveal")
		|| !strcmp(cmd, "ticker") || !strcmp(cmd, "quest"))
	{
		SB_ConsoleCheat(cmd, NULL);
		if (!strcmp(cmd, "health") && p->mo)
			p->mo->health = p->health = RPG_MaxHealth(p);
		if (!strcmp(cmd, "reveal"))
			Print(false, "MAP REVEALED.");
		Echo();
	}
	else if (!strcmp(cmd, "noclip") || !strcmp(cmd, "nc"))
	{
		SB_ConsoleCheat("noclip", NULL);
		Echo();
	}
	else if (!strcmp(cmd, "warp") || !strcmp(cmd, "map"))
	{
		char a[3];

		if (n < 1 || n > 99)
		{
			Print(false, "WARP 1-99");
			return;
		}
		sprintf(a, "%02d", n);
		SB_ConsoleCheat("warp", a);
		Echo();
		if (!strcmp(p->message, TXT_CHEATWARP))
			Open(false);
	}
	else if (!strcmp(cmd, "give"))
	{
		if (!strcmp(arg, "all"))
		{
			SB_ConsoleCheat("weapons", NULL);
			SB_ConsoleCheat("keys", NULL);
			SB_ConsoleCheat("items", NULL);
			p->mo->health = p->health = RPG_MaxHealth(p);
			p->mana[0] = p->mana[1] = RPG_MaxMana(p);
			RPG_ResetMana();
			Print(false, "YOU HAVE EVERYTHING.");
		}
		else if (!strcmp(arg, "health") || !strcmp(arg, "keys") || !strcmp(arg, "weapons")
			|| !strcmp(arg, "items"))
		{
			SB_ConsoleCheat(arg, NULL);
			if (!strcmp(arg, "health"))
				p->mo->health = p->health = RPG_MaxHealth(p);
			Echo();
		}
		else if (!strcmp(arg, "mana"))
		{
			p->mana[0] = p->mana[1] = RPG_MaxMana(p);
			RPG_ResetMana();
			Print(false, "MANA FULL.");
		}
		else
			Print(false, "GIVE ALL, HEALTH, MANA, KEYS, WEAPONS OR ITEMS.");
	}
	else if (!strcmp(cmd, "xp"))
	{
		RPG_GiveXP(p, n > 0 ? n : 100);
		Print(false, "LEVEL %d, %d XP.", p->rpg.level, p->rpg.xp);
	}
	else if (!strcmp(cmd, "level") || !strcmp(cmd, "levelup"))
	{
		int target = n > p->rpg.level ? n : p->rpg.level + 1;

		if (target > RPG_MAXLEVEL)
			target = RPG_MAXLEVEL;
		if (p->rpg.xp < RPG_XPForLevel(target))
			RPG_GiveXP(p, RPG_XPForLevel(target) - p->rpg.xp);
		Print(false, "LEVEL %d.  PRESS C FOR %d STAT POINTS.", p->rpg.level, p->rpg.statpoints);
	}
	else if (!strcmp(cmd, "points"))
	{
		p->rpg.statpoints += n > 0 ? n : 5;
		Print(false, "%d STAT POINTS TO SPEND.", p->rpg.statpoints);
	}
	else if (!strcmp(cmd, "hero"))
	{	// swap between the class's two heroes (portrait and model)
		p->rpg.hero = arg[0] ? (n & 1) : !p->rpg.hero;
		PlayerHero[p - players] = p->rpg.hero;
		Print(false, "HERO %d.", p->rpg.hero);
	}
	else if (!strcmp(cmd, "gold"))
	{
		p->rpg.gold += n > 0 ? n : 500;
		Print(false, "%d GOLD.", p->rpg.gold);
	}
	else if (!strcmp(cmd, "relic"))
	{
		int q = !strcmp(arg, "unique") ? 2 : !strcmp(arg, "rare") ? 1 : 0;

		RPG_ConsoleDrop(p, q, 0);
		Print(false, "A %s RELIC FALLS AT YOUR FEET.", q == 2 ? "UNIQUE" : q ? "RARE" : "MAGIC");
	}
	else if (!strcmp(cmd, "summon"))
		Summon(arg);
	else
		Print(false, "UNKNOWN COMMAND.  TYPE HELP.");
}

//==========================================================================
// CON_Responder: true if the key was the console's
//==========================================================================

boolean CON_Responder(event_t *ev)
{
	int key = ev->data1;

	if (key == KEY_RSHIFT)
		con_shift = ev->type == ev_keydown;
	if (ev->type != ev_keydown)
		return con_active;
	if (key == '`' || key == '~')
	{
		if (!con_active && (MenuActive || gamestate == GS_DEMOSCREEN))
			return false;
		Open(!con_active);
		return true;
	}
	if (!con_active)
		return false;
	if (key == KEY_ESCAPE)
		Open(false);
	else if (key == KEY_ENTER)
	{
		strcpy(con_last, con_input);
		Execute(con_input);
		con_input[con_len = 0] = 0;
	}
	else if (key == KEY_BACKSPACE)
	{
		if (con_len)
			con_input[--con_len] = 0;
	}
	else if (key == KEY_UPARROW)
	{
		strcpy(con_input, con_last);
		con_len = strlen(con_input);
	}
	else if (key >= 32 && key < 127 && con_len < CON_WIDTH - 4)
	{
		if (con_shift && key == '/')
			key = '?';
		con_input[con_len++] = key;
		con_input[con_len] = 0;
	}
	return true;
}

//==========================================================================
// CON_Drawer: the console over whatever is on screen
//==========================================================================

void CON_Drawer(void)
{
	char buf[CON_WIDTH + 8];
	int y, i, first;
	patch_t *strip;

	if (con_active)
	{
		if (con_height < CON_HEIGHT)
			con_height += 20;
	}
	else if (con_height > 0)
	{
		con_height -= 25;
		BorderNeedRefresh = true;
	}
	if (con_height <= 0)
	{
		con_height = 0;
		return;
	}
	if (con_height > CON_HEIGHT)
		con_height = CON_HEIGHT;
	strip = W_CacheLumpName("HMCONST", PU_CACHE);
	for (y = 0; y + CON_STRIP <= con_height; y += CON_STRIP)
		V_DrawPatch(0, y, strip);
	V_DrawPatch(0, y, W_CacheLumpName("HMCONBT", PU_CACHE));
	// scrollback, newest at the bottom, above the input line
	y -= 20;
	first = con_count - 1;
	for (i = first; i >= 0 && i > con_count - CON_KEEP && y >= 2; i--, y -= 9)
	{
		int n = i % CON_KEEP;

		if (con_yellow[n])
			MN_DrTextAYellow(con_text[n], 6, y);
		else
			MN_DrTextA(con_text[n], 6, y);
	}
	if (con_height >= 20)
	{
		if (!con_active || !(I_GetTime() & 16))
			sprintf(buf, "> %s_", con_input);
		else
			sprintf(buf, "> %s", con_input);
		MN_DrTextAYellow(buf, 6, con_height - 11 > 0 ? con_height - 11 : 0);
	}
}
