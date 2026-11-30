// hmbot.c: development-only demo bot for Hollow.
//
// "-hmbot FILE -record DEMOn" drives the player from a waypoint script so the
// title-screen demos can be recorded without a keyboard. Each line of FILE:
//     x y          walk to the point
//     x y use      walk to the point, then press use (doors)
//     x y wait N   walk to the point, then hold still for N tics
//     x y exit     walk to the point (over an exit line) until the map changes
// Monsters in sight are fought first: melee classes close in, ranged classes
// keep their distance and strafe. Recording ends a second after the last
// waypoint. Only built with HOLLOW_DEVLUMPS; the recorded ticcmds play back in
// any build.

#ifdef HOLLOW_DEVLUMPS

#include <stdio.h>
#include <string.h>
#include "h2def.h"
#include "p_local.h"
#include "r_local.h"

#define MAXWP 64

boolean hm_bot;
static int nwp, cur, endwait, holdtics, usetics, stuck, bestdist = 0x7fff;
static int wpx[MAXWP], wpy[MAXWP], wpuse[MAXWP], wpwait[MAXWP], wpexit[MAXWP];
static int botmap = -1, lastcur = -1;

extern boolean G_CheckDemoStatus(void);
extern boolean demorecording;

void HM_BotInit(void)
{
	FILE *f;
	char line[80], word[16];
	int p = M_CheckParm("-hmbot");

	if (!p || p >= myargc-1)
		return;
	f = fopen(myargv[p+1], "r");
	if (!f)
		I_Error("HM_BotInit: can't open %s", myargv[p+1]);
	while (nwp < MAXWP && fgets(line, sizeof(line), f))
	{
		int n;
		word[0] = 0;
		n = 0;
		if (sscanf(line, "%d %d %15s %d", &wpx[nwp], &wpy[nwp], word, &n) < 2)
			continue;
		wpuse[nwp] = !strcmp(word, "use");
		wpwait[nwp] = !strcmp(word, "wait") ? n : 0;
		wpexit[nwp] = !strcmp(word, "exit");
		nwp++;
	}
	fclose(f);
	hm_bot = true;
}

static mobj_t *lasttarget;

static mobj_t *FindTarget(mobj_t *mo)
{
	thinker_t *th;
	mobj_t *m, *best = NULL;
	fixed_t bestd = 900*FRACUNIT, d;

	for (th = thinkercap.next; th != &thinkercap; th = th->next)
	{
		if (th->function != P_MobjThinker)
			continue;
		m = (mobj_t *)th;
		if (!(m->flags & MF_COUNTKILL) || !(m->flags & MF_SHOOTABLE) || m->health <= 0)
			continue;
		d = P_AproxDistance(m->x - mo->x, m->y - mo->y);
		if (d < bestd && P_CheckSight(mo, m))
		{
			bestd = d;
			best = m;
		}
	}
	// stay on the monster already being fought unless it's gone or a new one is much closer
	if (lasttarget && lasttarget != best && lasttarget->health > 0 && (lasttarget->flags & MF_SHOOTABLE)
		&& P_CheckSight(mo, lasttarget)
		&& P_AproxDistance(lasttarget->x - mo->x, lasttarget->y - mo->y) < bestd + 160*FRACUNIT)
		best = lasttarget;
	lasttarget = best;
	return best;
}

// turn toward an angle; returns the remaining difference
static int TurnTo(ticcmd_t *cmd, mobj_t *mo, angle_t want, int maxturn)
{
	int diff = (int)(want - mo->angle) >> 16;
	int turn = diff;

	// a dead zone, so the view doesn't twitch either side of the target
	// (turns are whole multiples of 0x100, so small errors overshoot)
	if (turn > -0x200 && turn < 0x200)
		turn = 0;
	else if (turn > 0)
		turn = turn * 3 / 4 > 0x200 ? turn * 3 / 4 : 0x200;	// ease in
	else
		turn = turn * 3 / 4 < -0x200 ? turn * 3 / 4 : -0x200;

	if (turn > maxturn) turn = maxturn;
	if (turn < -maxturn) turn = -maxturn;
	cmd->angleturn = turn & ~0xff;
	if (turn > 0x80 && cmd->angleturn == 0) cmd->angleturn = 0x100;
	if (turn < -0x80 && cmd->angleturn == 0) cmd->angleturn = -0x100;
	return diff < 0 ? -diff : diff;
}

void HM_BotTiccmd(ticcmd_t *cmd)
{
	player_t *p = &players[consoleplayer];
	mobj_t *mo = p->mo, *t;
	int diff, dist;
	boolean melee;

	if (!hm_bot || !demorecording)
		return;
	cmd->forwardmove = cmd->sidemove = 0;
	cmd->angleturn = 0;
	cmd->buttons = 0;
	cmd->lookfly = 0;
	cmd->arti = 0;
	if (!mo || p->playerstate != PST_LIVE)
	{
		if (++endwait > 70)
			G_CheckDemoStatus();	// the bot died: stop recording
		return;
	}

	if (botmap != gamemap)
	{	// arrived on a new map: an exit waypoint is done
		if (botmap >= 0 && cur < nwp && wpexit[cur])
			cur++;
		botmap = gamemap;
		stuck = 0;
	}
	melee = p->class == PCLASS_FIGHTER || (p->class == PCLASS_CLERIC && p->readyweapon == WP_FIRST);
	t = FindTarget(mo);
	if (t)
	{
		dist = P_AproxDistance(t->x - mo->x, t->y - mo->y) >> FRACBITS;
		diff = TurnTo(cmd, mo, R_PointToAngle2(mo->x, mo->y, t->x, t->y), 0x700);
		if (diff < 0x300)
		{
			if (!melee || dist < 90)
				cmd->buttons |= BT_ATTACK;
		}
		if (melee)
		{
			if (dist > 52 && diff < 0x2000)
				cmd->forwardmove = 0x30;
		}
		else
		{
			if (dist > 360)
				cmd->forwardmove = 0x20;
			else if (dist < 170)
				cmd->forwardmove = -0x20;
			cmd->sidemove = ((gametic / 105) & 1) ? 0x14 : -0x14;
		}
		return;
	}

	if (cur >= nwp)
	{
		if (++endwait > 50)
			G_CheckDemoStatus();
		return;
	}
	if (holdtics > 0)
	{
		if (--holdtics == 0)
			cur++;
		return;
	}
	if (usetics > 0)
	{
		if (usetics == 30)
			cmd->buttons |= BT_USE;
		if (--usetics == 0)
			cur++;
		return;
	}
	if (cur != lastcur)
	{
		lastcur = cur;
		bestdist = 0x7fff;
		stuck = 0;
	}
	dist = P_AproxDistance((wpx[cur]<<FRACBITS) - mo->x, (wpy[cur]<<FRACBITS) - mo->y) >> FRACBITS;
	diff = TurnTo(cmd, mo, R_PointToAngle2(mo->x, mo->y, wpx[cur]<<FRACBITS, wpy[cur]<<FRACBITS),
		0x500);
	if (dist < 24 && !wpexit[cur])
	{
		if (wpuse[cur])
			usetics = 30;
		else if (wpwait[cur])
			holdtics = wpwait[cur];
		else
			cur++;
		bestdist = 0x7fff;
		return;
	}
	if (diff < 0x1800)
		cmd->forwardmove = dist > 64 ? 0x28 : 0x18;
	else if (diff < 0x3000)
		cmd->forwardmove = 0x0c;
	// not getting closer (a closed door, a wall in the way)? press use now
	// and then, and give up on the waypoint after a while
	if (dist < bestdist - 8)
	{
		bestdist = dist;
		stuck = 0;
	}
	else if (++stuck > 105)
	{
		stuck = 0;
		bestdist = 0x7fff;
		cur++;
	}
	else if (stuck % 35 == 20)
		cmd->buttons |= BT_USE;
}

#endif
