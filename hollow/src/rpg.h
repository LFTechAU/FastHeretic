//**************************************************************************
//**
//** rpg.h : Hollow role-playing systems: experience, levels, stats,
//**         gold and relics (permanent magic charms)
//**
//**************************************************************************

#ifndef __RPG_H__
#define __RPG_H__

#define RPG_MAXLEVEL	50
#define RPG_NUMSTATS	4		// strength, dexterity, vitality, energy

enum { STAT_STR, STAT_DEX, STAT_VIT, STAT_ENE };

// relic affixes
enum
{
	AFX_NONE,
	AFX_STR, AFX_DEX, AFX_VIT, AFX_ENE,
	AFX_LIFE,		// +max life
	AFX_MANA,		// +max mana
	AFX_DAMAGE,		// +% damage
	AFX_BLOCK,		// +% chance to block
	AFX_LIFEKILL,	// life gained per kill
	AFX_GOLDFIND,	// +% gold from monsters
	AFX_MAGICFIND,	// +% chance of relics
	NUMAFFIXES
};

enum { RQ_MAGIC, RQ_RARE, RQ_UNIQUE };

typedef struct
{
	int level;					// 0 = not yet set up (new game)
	int xp;
	int stat[RPG_NUMSTATS];		// points spent + class base
	int statpoints;				// unspent
	int gold;
	int bonus[NUMAFFIXES];		// totals from relics
	int relics;					// relics found
	int hero;					// 0 the class's man, 1 its woman (portrait, model)
} rpg_t;

struct player_s;
struct mobj_s;

void RPG_NewPlayer(struct player_s *p);
int RPG_MaxHealth(struct player_s *p);
int RPG_MaxMana(struct player_s *p);
int RPG_DamageBonus(struct player_s *p);	// percent
int RPG_BlockChance(struct player_s *p);	// percent
int RPG_XPForLevel(int level);
void RPG_KilledMonster(struct player_s *p, struct mobj_s *target);
void RPG_DropLoot(struct mobj_s *target, struct player_s *killer);
int RPG_TouchItem(struct player_s *p, struct mobj_s *item);	// true if taken
int RPG_Responder(int evtype, int key);	// evtype: ev_keydown etc.
void RPG_Drawer(void);
void RPG_Ticker(void);
void RPG_ResetMana(void);
void RPG_GiveXP(struct player_s *p, int xp);
void RPG_ConsoleDrop(struct player_s *p, int what, int amount);	// 0 magic 1 rare 2 unique 3 gold		// after loading a game or map
extern int rpg_charscreen;

#endif
