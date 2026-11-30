
//**************************************************************************
//**
//** textdefs.h : Heretic 2 : Raven Software, Corp.
//**
//** $RCSfile: textdefs.h,v $
//** $Revision: 1.34 $
//** $Date: 96/01/05 23:33:22 $
//** $Author: bgokey $
//**
//**************************************************************************

// MN_menu.c ---------------------------------------------------------------

#define PRESSKEY	"press a key."
#define PRESSYN		"press y or n."
#define TXT_PAUSED	"PAUSED"
#define QUITMSG		"are you sure you want to\nquit this great game?"
#define LOADNET		"you can't do load while in a net game!\n\n"PRESSKEY
#define QLOADNET	"you can't quickload during a netgame!\n\n"PRESSKEY
#define QSAVESPOT	"you haven't picked a quicksave slot yet!\n\n"PRESSKEY
#define SAVEDEAD 	"you can't save if you aren't playing!\n\n"PRESSKEY
#define QSPROMPT 	"quicksave over your game named\n\n'%s'?\n\n"PRESSYN
#define QLPROMPT	"do you want to quickload the game named"\
					"\n\n'%s'?\n\n"PRESSYN
#define NEWGAME		"you can't start a new game\n"\
					"while in a network game.\n\n"PRESSKEY
#define MSGOFF		"Messages OFF"
#define MSGON		"Messages ON"
#define NETEND		"you can't end a netgame!\n\n"PRESSKEY
#define ENDGAME		"are you sure you want to end the game?\n\n"PRESSYN
#define DOSY		"(press y to quit to dos.)"
#define TXT_GAMMA_LEVEL_OFF	"GAMMA CORRECTION OFF"
#define TXT_GAMMA_LEVEL_1	"GAMMA CORRECTION LEVEL 1"
#define TXT_GAMMA_LEVEL_2	"GAMMA CORRECTION LEVEL 2"
#define TXT_GAMMA_LEVEL_3	"GAMMA CORRECTION LEVEL 3"
#define TXT_GAMMA_LEVEL_4	"GAMMA CORRECTION LEVEL 4"
#define	EMPTYSTRING	"empty slot"

// P_inter.c ---------------------------------------------------------------

// Mana

#define TXT_MANA_1				"AZURE ESSENCE"
#define TXT_MANA_2				"VERDANT ESSENCE"
#define TXT_MANA_BOTH			"MINGLED ESSENCE"

// Keys

#define	TXT_KEY_STEEL		"IRON KEY"
#define	TXT_KEY_CAVE		"MINE KEY"
#define	TXT_KEY_AXE			"WOODCUTTER'S KEY"
#define	TXT_KEY_FIRE		"FORGE KEY"
#define	TXT_KEY_EMERALD		"MOSS KEY"
#define	TXT_KEY_DUNGEON		"CRYPT KEY"
#define	TXT_KEY_SILVER		"ABBOT'S KEY"
#define	TXT_KEY_RUSTED		"RUSTED KEY"
#define	TXT_KEY_HORN		"BONE KEY"
#define	TXT_KEY_SWAMP		"BOG KEY"
#define TXT_KEY_CASTLE		"BELL TOWER KEY"

// Artifacts

#define TXT_ARTIINVULNERABILITY		"WARDSTONE"
#define TXT_ARTIHEALTH				"HEALING DRAUGHT"
#define TXT_ARTISUPERHEALTH			"ELIXIR OF THE ABBEY"
#define TXT_ARTISUMMON				"BOUND GOLEM"
#define TXT_ARTITORCH				"LANTERN"
#define TXT_ARTIEGG					"SWINE CURSE"
#define TXT_ARTIFLY					"RAVEN CLOAK"
#define TXT_ARTITELEPORT			"WAYSTONE SHARD"
#define TXT_ARTIPOISONBAG			"FIRE FLASK"
#define TXT_ARTITELEPORTOTHER		"EXILE RUNE"
#define TXT_ARTISPEED				"HASTE TONIC"
#define TXT_ARTIBOOSTMANA			"MANA TONIC"
#define TXT_ARTIBOOSTARMOR			"IRON TONIC"
#define TXT_ARTIBLASTRADIUS			"SHOCKWAVE RUNE"
#if (APPVER_HEXENREV < AV_HR_HEX10A)
#define TXT_ARTIHEALINGRADIUS		"HEALING CIRCLE"
#else
#define TXT_ARTIHEALINGRADIUS		"HEALING CIRCLE"
#endif

// Puzzle artifacts

#if (APPVER_HEXENREV < AV_HR_HEXDEMOA) // Two msgs are purposefully duplicated
#define TXT_ARTIPUZZSKULL			"ABBOT'S SKULL"
#define TXT_ARTIPUZZGEMBIG			"HEART STONE"
#define TXT_ARTIPUZZGEMRED			"RED SEAL"
#define TXT_ARTIPUZZGEMGREEN1		"GREEN SEAL"
#define TXT_ARTIPUZZGEMGREEN2		"GREEN SEAL"
#define TXT_ARTIPUZZGEMBLUE1		"BLUE SEAL"
#define TXT_ARTIPUZZGEMBLUE2		"BLUE SEAL"
#define TXT_ARTIPUZZBOOK1			"BOOK OF HOURS"
#define TXT_ARTIPUZZBOOK2			"BLACK LEDGER"
#define TXT_ARTIPUZZSKULL2			"IRON MASK"
#define TXT_ARTIPUZZFWEAPON			"WARDEN'S SEAL"
#define TXT_ARTIPUZZCWEAPON			"HEXBLADE'S SEAL"
#define TXT_ARTIPUZZMWEAPON			"EMBERWRIGHT'S SEAL"
#define TXT_ARTIPUZZGEAR			"BELL GEAR"
#else
#define TXT_ARTIPUZZSKULL			"ABBOT'S SKULL"
#define TXT_ARTIPUZZGEMBIG			"HEART STONE"
#define TXT_ARTIPUZZGEMRED			"RED SEAL"
#define TXT_ARTIPUZZGEMGREEN1		"GREEN SEAL"
#define TXT_ARTIPUZZGEMGREEN2		"GREEN SEAL"
#define TXT_ARTIPUZZGEMBLUE1		"BLUE SEAL"
#define TXT_ARTIPUZZGEMBLUE2		"BLUE SEAL"
#define TXT_ARTIPUZZBOOK1			"BOOK OF HOURS"
#define TXT_ARTIPUZZBOOK2			"BLACK LEDGER"
#define TXT_ARTIPUZZSKULL2			"IRON MASK"
#define TXT_ARTIPUZZFWEAPON			"WARDEN'S SEAL"
#define TXT_ARTIPUZZCWEAPON			"HEXBLADE'S SEAL"
#define TXT_ARTIPUZZMWEAPON			"EMBERWRIGHT'S SEAL"
#define TXT_ARTIPUZZGEAR			"BELL GEAR"
#endif
#define TXT_USEPUZZLEFAILED			"YOU CANNOT USE THIS HERE"

// Items

#define TXT_ITEMHEALTH			"HEALING VIAL"
#define TXT_ITEMBAGOFHOLDING	"SATCHEL"
#define TXT_ITEMSHIELD1			"IRON BUCKLER"
#define TXT_ITEMSHIELD2			"RUNED BUCKLER"
#define TXT_ITEMSUPERMAP		"SURVEYOR'S MAP"
#define TXT_ARMOR1				"CHAIN SHIRT"
#define TXT_ARMOR2				"KITE SHIELD"
#define TXT_ARMOR3				"IRON HELM"
#define TXT_ARMOR4				"WARDING AMULET"

// Weapons

#define TXT_WEAPON_F2			"BEARDED AXE"
#define TXT_WEAPON_F3			"WARHAMMER"
#define TXT_WEAPON_F4			"THE GREAT BLADE, WHOLE AGAIN"
#define TXT_WEAPON_C2			"VENOM CROSSBOW"
#define TXT_WEAPON_C3			"BLAZE BOLTS"
#define TXT_WEAPON_C4			"THE SOULREAVER, WHOLE AGAIN"
#define TXT_WEAPON_M2			"FROST NOVA"
#define TXT_WEAPON_M3			"STORM ARC"
#define TXT_WEAPON_M4			"THE STARFALL STAFF, WHOLE AGAIN"
#define TXT_QUIETUS_PIECE		"SHARD OF THE GREAT BLADE"
#define TXT_WRAITHVERGE_PIECE	"SHARD OF THE SOULREAVER"
#define TXT_BLOODSCOURGE_PIECE	"SHARD OF THE STARFALL STAFF"

// SB_bar.c ----------------------------------------------------------------

#define TXT_CHEATGODON			"GOD MODE ON"
#define TXT_CHEATGODOFF			"GOD MODE OFF"
#define TXT_CHEATNOCLIPON		"NO CLIPPING ON"
#define TXT_CHEATNOCLIPOFF		"NO CLIPPING OFF"
#define TXT_CHEATWEAPONS		"ALL WEAPONS"
#define TXT_CHEATHEALTH			"FULL HEALTH"
#define TXT_CHEATKEYS			"ALL KEYS"
#define TXT_CHEATSOUNDON		"SOUND DEBUG ON"
#define TXT_CHEATSOUNDOFF		"SOUND DEBUG OFF"
#define TXT_CHEATTICKERON		"TICKER ON"
#define TXT_CHEATTICKEROFF		"TICKER OFF"
#if (APPVER_HEXENREV < AV_HR_HEX10A) // From DSTRINGS.H / Heretic
#define TXT_CHEATARTIFACTS3		"YOU GOT IT"
#else
#define TXT_CHEATARTIFACTS3		"ALL ARTIFACTS"
#endif
#define TXT_CHEATARTIFACTSFAIL	"BAD INPUT"
#define TXT_CHEATWARP			"LEVEL WARP"
#define TXT_CHEATSCREENSHOT		"SCREENSHOT"
#define TXT_CHEATIDDQD			"THE ABBEY DOES NOT FORGIVE CHEATS"
#define TXT_CHEATIDKFA			"YOUR WEAPONS CRUMBLE TO DUST"
#define TXT_CHEATBADINPUT		"BAD INPUT"
#define TXT_CHEATNOMAP			"CAN'T FIND MAP"

// G_game.c ----------------------------------------------------------------

#define TXT_GAMESAVED			"GAME SAVED"

// M_misc.c ----------------------------------------------------------------

#define HUSTR_CHATMACRO1 "I'm ready to kick butt!"
#define HUSTR_CHATMACRO2 "I'm OK."
#define HUSTR_CHATMACRO3 "I'm not looking too good!"
#define HUSTR_CHATMACRO4 "Help!"
#define HUSTR_CHATMACRO5 "You suck!"
#define HUSTR_CHATMACRO6 "Next time, scumbag..."
#define HUSTR_CHATMACRO7 "Come here!"
#define HUSTR_CHATMACRO8 "I'll take care of it."
#define HUSTR_CHATMACRO9 "Yes"
#define HUSTR_CHATMACRO0 "No"

// AM_map.c ----------------------------------------------------------------

#define AMSTR_FOLLOWON		"FOLLOW MODE ON"
#define AMSTR_FOLLOWOFF		"FOLLOW MODE OFF"
