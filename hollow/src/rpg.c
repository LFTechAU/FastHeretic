//**************************************************************************
//**
//** rpg.c : Hollow role-playing systems
//**
//** Experience and character levels, the four stats, gold, and relics:
//** magic charms that monsters drop, each adding permanent bonuses.
//** Player classes: 0 Warden (Hexen fighter code), 1 Hexblade (cleric),
//** 2 Emberwright (mage).
//**
//**************************************************************************

#include "h2def.h"
#include "p_local.h"
#include "soundst.h"

extern void MN_DrTextA(char *text, int x, int y);
extern void MN_DrTextAYellow(char *text, int x, int y);
extern void MN_DrTextB(char *text, int x, int y);
extern int MN_TextAWidth(char *text);
extern int MN_TextBWidth(char *text);
extern boolean BorderNeedRefresh;
extern boolean MenuActive;

int rpg_charscreen;		// character screen open
static int rpg_cursor;		// selected stat on it

static char *ClassName[3] = { "WARDEN", "HEXBLADE", "EMBERWRIGHT" };
static char *StatName[RPG_NUMSTATS] = { "STRENGTH", "DEXTERITY", "VITALITY", "ENERGY" };

// starting stats per class: str dex vit ene
static int BaseStats[3][RPG_NUMSTATS] =
{
	{ 30, 20, 25, 10 },		// Warden
	{ 20, 30, 20, 15 },		// Hexblade
	{ 10, 20, 15, 35 },		// Emberwright
};
static int MainStat[3] = { STAT_STR, STAT_DEX, STAT_ENE };

//==========================================================================
// stats and derived values
//==========================================================================

static int Stat(player_t *p, int s)
{
	return p->rpg.stat[s] + p->rpg.bonus[AFX_STR + s];
}

void RPG_NewPlayer(player_t *p)
{
	int i, c = p->class;

	if (c < 0 || c > 2)
		c = 0;
	memset(&p->rpg, 0, sizeof(p->rpg));
	p->rpg.level = 1;
	p->rpg.hero = PlayerHero[p - players];
	for (i = 0; i < RPG_NUMSTATS; i++)
		p->rpg.stat[i] = BaseStats[c][i];
}

int RPG_XPForLevel(int level)
{
	// total experience needed to reach a level: 0, 150, 500, 1050, 1800 ...
	level--;
	if (level <= 0)
		return 0;
	return 100*level*level + 50*level;
}

int RPG_MaxHealth(player_t *p)
{
	int h;

	if (p->rpg.level <= 0)
		return MAXHEALTH;
	h = 70 + Stat(p, STAT_VIT)*2 + (p->rpg.level-1)*2 + p->rpg.bonus[AFX_LIFE];
	return h > 999 ? 999 : h;
}

int RPG_MaxMana(player_t *p)
{
	int m;

	if (p->rpg.level <= 0)
		return MAX_MANA;
	m = 100 + Stat(p, STAT_ENE)*3 + p->rpg.bonus[AFX_MANA];
	return m > 999 ? 999 : m;
}

int RPG_DamageBonus(player_t *p)
{
	int c = p->class;

	if (p->rpg.level <= 0 || c < 0 || c > 2)
		return 0;
	return Stat(p, MainStat[c]) - 10 + p->rpg.bonus[AFX_DAMAGE];
}

int RPG_BlockChance(player_t *p)
{
	int b;

	if (p->rpg.level <= 0)
		return 0;
	b = Stat(p, STAT_DEX)/5 + p->rpg.bonus[AFX_BLOCK];
	return b > 50 ? 50 : b;
}

//==========================================================================
// experience
//==========================================================================

void RPG_KilledMonster(player_t *p, mobj_t *target)
{
	char msg[80];
	int xp, gain;

	if (p->rpg.level <= 0 || !(target->flags & MF_COUNTKILL))
		return;
	xp = target->info->spawnhealth / 2;
	if (xp < 1)
		xp = 1;
	if (p->rpg.bonus[AFX_LIFEKILL] && p->mo && p->mo->health > 0)
	{
		gain = p->rpg.bonus[AFX_LIFEKILL];
		if (p->mo->health + gain > RPG_MaxHealth(p))
			gain = RPG_MaxHealth(p) - p->mo->health;
		if (gain > 0)
		{
			p->mo->health += gain;
			p->health = p->mo->health;
		}
	}
	RPG_GiveXP(p, xp);
}

void RPG_GiveXP(player_t *p, int xp)
{
	char msg[80];

	if (p->rpg.level <= 0)
		RPG_NewPlayer(p);
	p->rpg.xp += xp;
	while (p->rpg.level < RPG_MAXLEVEL && p->rpg.xp >= RPG_XPForLevel(p->rpg.level+1))
	{
		p->rpg.level++;
		p->rpg.statpoints += 5;
		if (p->mo)
		{
			p->mo->health = p->health = RPG_MaxHealth(p);
			p->mana[0] = p->mana[1] = RPG_MaxMana(p);
		}
		sprintf(msg, "LEVEL %d!  PRESS C TO SPEND %d STAT POINTS",
			p->rpg.level, p->rpg.statpoints);
		P_SetYellowMessage(p, msg, true);
		S_StartSound(NULL, SFX_WEAPON_BUILD);
	}
}

//==========================================================================
// loot
//==========================================================================

static char *AffixPrefix[NUMAFFIXES] =
{
	"", "", "", "", "", "HALE", "GLOWING", "CRUEL", "WARDING", "LEECHING", "GILDED", "LUCKY"
};
static char *AffixSuffix[NUMAFFIXES] =
{
	"", "OF THE OX", "OF THE FOX", "OF VIGOUR", "OF EMBERS", "OF LIFE", "OF THE MIND",
	"OF SLAUGHTER", "OF THE WALL", "OF THE LEECH", "OF GREED", "OF FORTUNE"
};
static char *AffixText[NUMAFFIXES] =
{
	"", "+%d STRENGTH", "+%d DEXTERITY", "+%d VITALITY", "+%d ENERGY", "+%d LIFE",
	"+%d MANA", "+%d%% DAMAGE", "+%d%% BLOCK", "+%d LIFE PER KILL", "+%d%% GOLD", "+%d%% MAGIC FIND"
};
// value range per affix: min, max
static int AffixRange[NUMAFFIXES][2] =
{
	{0,0}, {1,5}, {1,5}, {1,5}, {1,5}, {3,12}, {5,15}, {3,10}, {1,4}, {1,3}, {10,30}, {5,15}
};

typedef struct
{
	char *name;
	int affix[3][2];
} unique_t;

static unique_t Uniques[] =
{
	{ "THE ABBOT'S ROSARY",	{{AFX_VIT, 8}, {AFX_LIFE, 15}, {AFX_BLOCK, 3}} },
	{ "MOORLIGHT",			{{AFX_ENE, 10}, {AFX_MANA, 25}, {AFX_MAGICFIND, 20}} },
	{ "GRAVEDIGGER'S TOOTH",{{AFX_STR, 6}, {AFX_DAMAGE, 15}, {AFX_LIFEKILL, 3}} },
	{ "WEAVER'S KNOT",		{{AFX_DEX, 10}, {AFX_BLOCK, 5}, {AFX_GOLDFIND, 40}} },
};
#define NUMUNIQUES (sizeof(Uniques)/sizeof(Uniques[0]))

static int Roll(int afx)
{
	int lo = AffixRange[afx][0], hi = AffixRange[afx][1];

	return lo + P_Random() % (hi - lo + 1);
}

static mobj_t *Toss(mobj_t *from, mobjtype_t type)
{
	mobj_t *mo;

	mo = P_SpawnMobj(from->x, from->y, from->z + (from->height >> 1), type);
	mo->momx = (P_Random() - P_Random()) << 9;
	mo->momy = (P_Random() - P_Random()) << 9;
	mo->momz = 5*FRACUNIT + (P_Random() << 10);
	return mo;
}

// q: 0-7 unique, 8-59 rare, else magic
static void MakeRelic(mobj_t *mo, int q)
{
	if (q < 8)
	{
		mo->special1 = (RQ_UNIQUE << 24) | (P_Random() % NUMUNIQUES);
		P_SetMobjState(mo, S_HCHARM_UNIQUE);
	}
	else
	{
		int a1, a2 = 0, a3 = 0;

		a1 = 1 + P_Random() % (NUMAFFIXES - 1);
		if (q < 60)
		{	// rare: three affixes
			do a2 = 1 + P_Random() % (NUMAFFIXES - 1); while (a2 == a1);
			do a3 = 1 + P_Random() % (NUMAFFIXES - 1); while (a3 == a1 || a3 == a2);
			P_SetMobjState(mo, S_HCHARM_RARE);
			mo->special1 = RQ_RARE << 24;
		}
		else if (P_Random() < 128)
		{	// magic: one or two affixes
			do a2 = 1 + P_Random() % (NUMAFFIXES - 1); while (a2 == a1);
		}
		mo->special1 |= (a1 << 16) | (Roll(a1) << 8);
		mo->special2 = (a2 << 24) | ((a2 ? Roll(a2) : 0) << 16) | (a3 << 8) | (a3 ? Roll(a3) : 0);
	}
}

// console: drop a relic (0 magic, 1 rare, 2 unique) or gold in front of the player
void RPG_ConsoleDrop(player_t *p, int what, int amount)
{
	mobj_t *mo;

	if (!p->mo)
		return;
	mo = Toss(p->mo, what == 3 ? MT_HGOLD : MT_HCHARM);
	mo->momx = finecosine[p->mo->angle >> ANGLETOFINESHIFT] * 4;
	mo->momy = finesine[p->mo->angle >> ANGLETOFINESHIFT] * 4;
	if (what == 3)
	{
		mo->health = amount;
		P_SetMobjState(mo, amount < 20 ? S_HGOLD_S : amount < 60 ? S_HGOLD_M : S_HGOLD_L);
		return;
	}
	MakeRelic(mo, what == 2 ? 0 : what == 1 ? 20 : 200);
}

void RPG_DropLoot(mobj_t *target, player_t *killer)
{
	mobj_t *mo;
	int hp = target->info->spawnhealth;
	int amount, chance, q;

	if (!(target->flags & MF_COUNTKILL) || !killer || killer->rpg.level <= 0)
		return;

	// gold
	if (P_Random() < 115)
	{
		amount = hp/10 + P_Random() % (hp/5 + 1);
		amount = amount * (100 + killer->rpg.bonus[AFX_GOLDFIND]) / 100;
		if (amount < 1)
			amount = 1;
		mo = Toss(target, MT_HGOLD);
		mo->health = amount;
		P_SetMobjState(mo, amount < 20 ? S_HGOLD_S : amount < 60 ? S_HGOLD_M : S_HGOLD_L);
	}
	// relic: base 1 in 25, more with magic find and tougher monsters
	chance = 10 + hp/40;
	chance = chance * (100 + killer->rpg.bonus[AFX_MAGICFIND]) / 100;
	if (P_Random() < chance)
		MakeRelic(Toss(target, MT_HCHARM), P_Random());
	// potions and mana
	if (P_Random() < 28)
		Toss(target, MT_HEALINGBOTTLE);
	if (P_Random() < 24)
		Toss(target, P_Random() & 1 ? MT_MANA1 : MT_MANA2);
}

static void AddAffix(player_t *p, char *msg, int afx, int val)
{
	char part[32];

	if (afx <= AFX_NONE || afx >= NUMAFFIXES || !val)
		return;
	p->rpg.bonus[afx] += val;
	sprintf(part, AffixText[afx], val);
	if (strlen(msg) + strlen(part) + 3 < 78)
	{
		strcat(msg, *msg ? ", " : "");
		strcat(msg, part);
	}
}

int RPG_TouchItem(player_t *p, mobj_t *item)
{
	char msg[80], name[48];
	int q, a1, v1, a2, v2, a3, v3, i;

	if (item->type == MT_HGOLD)
	{
		p->rpg.gold += item->health;
		sprintf(msg, "%d GOLD", item->health);
		P_SetMessage(p, msg, false);
		return true;
	}
	if (item->type != MT_HCHARM)
		return false;
	if (p->rpg.level <= 0)
		RPG_NewPlayer(p);
	q = (item->special1 >> 24) & 0xff;
	msg[0] = 0;
	if (q == RQ_UNIQUE)
	{
		unique_t *u = &Uniques[(item->special1 & 0xff) % NUMUNIQUES];

		strcpy(name, u->name);
		for (i = 0; i < 3; i++)
			AddAffix(p, msg, u->affix[i][0], u->affix[i][1]);
	}
	else
	{
		a1 = (item->special1 >> 16) & 0xff; v1 = (item->special1 >> 8) & 0xff;
		a2 = (item->special2 >> 24) & 0xff; v2 = (item->special2 >> 16) & 0xff;
		a3 = (item->special2 >> 8) & 0xff;  v3 = item->special2 & 0xff;
		if (q == RQ_RARE)
			strcpy(name, "RARE RELIC");
		else
		{	// "CRUEL RELIC OF THE OX" style names
			name[0] = 0;
			if (*AffixPrefix[a1])
				strcat(name, AffixPrefix[a1]), strcat(name, " ");
			else if (a2 && *AffixPrefix[a2])
				strcat(name, AffixPrefix[a2]), strcat(name, " ");
			strcat(name, "RELIC");
			if (*AffixSuffix[a1] && !*AffixPrefix[a1])
				strcat(name, " "), strcat(name, AffixSuffix[a1]);
			else if (a2 && *AffixSuffix[a2] && !*AffixPrefix[a2])
				strcat(name, " "), strcat(name, AffixSuffix[a2]);
		}
		AddAffix(p, msg, a1, v1);
		AddAffix(p, msg, a2, v2);
		AddAffix(p, msg, a3, v3);
	}
	p->rpg.relics++;
	// the new bonuses may raise life and mana caps: keep current values
	if (strlen(name) + strlen(msg) + 2 < 80)
	{
		char full[80];
		sprintf(full, "%s: %s", name, msg);
		if (q == RQ_MAGIC)
			P_SetMessage(p, full, true);
		else
			P_SetYellowMessage(p, full, true);
	}
	else
		P_SetYellowMessage(p, name, true);
	return true;
}

//==========================================================================
// character screen (C)
//==========================================================================

int RPG_Responder(int evtype, int key)
{
	player_t *p = &players[consoleplayer];

	if (evtype != ev_keydown || gamestate != GS_LEVEL || MenuActive)
		return false;
	if (key == 'c' || key == 'C')
	{
		rpg_charscreen = !rpg_charscreen;
		BorderNeedRefresh = true;
		S_StartSound(NULL, SFX_DOOR_LIGHT_CLOSE);
		return true;
	}
	if (!rpg_charscreen)
		return false;
	if (p->rpg.level <= 0)
		RPG_NewPlayer(p);
	switch (key)
	{
		case KEY_ESCAPE:
			rpg_charscreen = 0;
			BorderNeedRefresh = true;
			return true;
		case KEY_UPARROW:
			rpg_cursor = (rpg_cursor + RPG_NUMSTATS - 1) % RPG_NUMSTATS;
			S_StartSound(NULL, SFX_FIGHTER_HAMMER_HITWALL);
			return true;
		case KEY_DOWNARROW:
			rpg_cursor = (rpg_cursor + 1) % RPG_NUMSTATS;
			S_StartSound(NULL, SFX_FIGHTER_HAMMER_HITWALL);
			return true;
		case KEY_ENTER:
		case KEY_RIGHTARROW:
			if (p->rpg.statpoints > 0)
			{
				int oldmax = RPG_MaxHealth(p);

				p->rpg.statpoints--;
				p->rpg.stat[rpg_cursor]++;
				if (rpg_cursor == STAT_VIT && p->mo && p->mo->health > 0)
				{	// raising vitality raises current life too
					p->mo->health += RPG_MaxHealth(p) - oldmax;
					p->health = p->mo->health;
				}
				S_StartSound(NULL, SFX_PICKUP_ITEM);
			}
			return true;
	}
	return false;
}

static void Line(int x, int w, int y, char *label, int value, int highlight)
{
	char buf[16];

	sprintf(buf, "%d", value);
	if (highlight)
	{
		MN_DrTextAYellow(label, x, y);
		MN_DrTextAYellow(buf, x + w - MN_TextAWidth(buf), y);
	}
	else
	{
		MN_DrTextA(label, x, y);
		MN_DrTextA(buf, x + w - MN_TextAWidth(buf), y);
	}
}

// panel HMCHAR is 208x100, drawn at (56,16): inside the view, above the bar
void RPG_Drawer(void)
{
	player_t *p = &players[consoleplayer];
	char buf[48];
	int i, y, c = p->class;

	if (!rpg_charscreen || gamestate != GS_LEVEL)
		return;
	if (p->rpg.level <= 0)
		RPG_NewPlayer(p);
	if (c < 0 || c > 2)
		c = 0;
	V_DrawPatch(56, 16, W_CacheLumpName("HMCHAR", PU_CACHE));
	sprintf(buf, "%s  LEVEL %d", ClassName[c], p->rpg.level);
	MN_DrTextAYellow(buf, 160 - MN_TextAWidth(buf)/2, 21);
	sprintf(buf, "EXPERIENCE %d / %d", p->rpg.xp, RPG_XPForLevel(p->rpg.level+1));
	MN_DrTextA(buf, 160 - MN_TextAWidth(buf)/2, 31);
	y = 45;
	for (i = 0; i < RPG_NUMSTATS; i++)
	{
		Line(64, 88, y + i*10, StatName[i], Stat(p, i), p->rpg.statpoints && i == rpg_cursor);
	}
	Line(166, 90, y, "LIFE", RPG_MaxHealth(p), false);
	Line(166, 90, y+10, "MANA", RPG_MaxMana(p), false);
	Line(166, 90, y+20, "DAMAGE %", RPG_DamageBonus(p), false);
	Line(166, 90, y+30, "BLOCK %", RPG_BlockChance(p), false);
	Line(166, 90, y+40, "GOLD", p->rpg.gold, false);
	Line(166, 90, y+50, "RELICS", p->rpg.relics, false);
	if (p->rpg.statpoints)
	{
		sprintf(buf, "%d POINTS LEFT", p->rpg.statpoints);
		MN_DrTextAYellow(buf, 64, y + 44);
		MN_DrTextA("ARROWS + ENTER", 64, y + 54);
	}
}

//==========================================================================
// one mana pool: the engine keeps two kinds of mana (weapons use one or
// the other); Hollow joins them. Each tic the changes to either kind are
// added together and both are set to the result.
//==========================================================================

static int ManaPool[MAXPLAYERS];	// -1 = take it from the player

static void SyncMana(int pn)
{
	player_t *p = &players[pn];
	int pool, max;

	if (!p->mo)
		return;
	if (ManaPool[pn] < 0)
		ManaPool[pn] = p->mana[0] > p->mana[1] ? p->mana[0] : p->mana[1];
	pool = ManaPool[pn] + (p->mana[0] - ManaPool[pn]) + (p->mana[1] - ManaPool[pn]);
	max = RPG_MaxMana(p);
	if (pool < 0) pool = 0;
	if (pool > max) pool = max;
	p->mana[0] = p->mana[1] = ManaPool[pn] = pool;
}

void RPG_ResetMana(void)
{
	int i;

	for (i = 0; i < MAXPLAYERS; i++)
		ManaPool[i] = -1;
}

static void DevTicker(void);

void RPG_Ticker(void)
{
	int i;
	static boolean init;

	if (!init)
	{
		RPG_ResetMana();
		init = true;
	}
	for (i = 0; i < MAXPLAYERS; i++)
		if (playeringame[i])
			SyncMana(i);
	DevTicker();
}

static void DevTicker(void)
{
#ifdef HOLLOW_DEVLUMPS
	// test hooks: -hmkill tic kills every monster as the player at that
	// tic (to see experience and loot), -hmchar opens the character screen
	static int killtic = -2, charopen;
	extern int leveltime;
	thinker_t *th;
	mobj_t *mo;

	if (killtic == -2)
	{
		int i = M_CheckParm("-hmkill");
		killtic = i && i < myargc-1 ? atoi(myargv[i+1]) : -1;
		charopen = M_CheckParm("-hmchar");
	}
	if (charopen && leveltime == 2)
		rpg_charscreen = 1;
	if (killtic >= 0 && leveltime == killtic && players[consoleplayer].mo)
	{
		for (th = thinkercap.next; th != &thinkercap; th = th->next)
		{
			if (th->function != P_MobjThinker)
				continue;
			mo = (mobj_t *)th;
			if (mo->flags & MF_COUNTKILL && mo->health > 0)
				P_DamageMobj(mo, NULL, players[consoleplayer].mo, 10000);
		}
	}
#endif
}
