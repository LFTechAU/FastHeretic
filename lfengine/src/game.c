/* Lytelfort engine: the player, movement and collision, doors, map exits */
#include <stdio.h>
#include <string.h>
#include <math.h>
#include "lf.h"

player_t player;
int gametic;
int noclip;
char message[64];
int messagetics;

#define RADIUS 16.0f
#define HEIGHT 56.0f
#define STEP 24.0f
#define VIEWH 48.0f
#define GRAVITY 1.0f
#define FRICTION 0.90625f
#define PI 3.14159265f

void tex_animate(int tic);

static void say(const char *s)
{
    strncpy(message, s, sizeof(message) - 1);
    messagetics = 3 * TICRATE;
}

/* ---------------------------------------------------------------- doors */
#define MAXDOORS 32
typedef struct {
    int group;          /* original room number: all its convex pieces move */
    int state;          /* 1 opening, 2 waiting open, -1 closing */
    float speed, top, bottom;
    int wait, timer;
} door_t;
static door_t doors[MAXDOORS];
static int numdoors;

static float group_ceiling(int group)
{
    int i;
    for (i = 0; i < numsectors; i++)
        if (sectors[i].group == group)
            return sectors[i].cc;
    return 0;
}

static void set_group_ceiling(int group, float z)
{
    int i;
    for (i = 0; i < numsectors; i++)
        if (sectors[i].group == group)
            sectors[i].cc = z;
}

static int player_touches_group(int group)
{
    int i, w;
    if (sectors[player.sector].group == group)
        return 1;
    for (i = 0; i < numsectors; i++) {
        sector_t *s = &sectors[i];
        if (s->group != group)
            continue;
        for (w = s->firstwall; w < s->firstwall + s->numwalls; w++) {
            float px = player.x - walls[w].x, py = player.y - walls[w].y;
            float t = (px * wallx[w].dx + py * wallx[w].dy) / (wallx[w].len * wallx[w].len);
            float dx, dy;
            if (t < 0) t = 0;
            if (t > 1) t = 1;
            dx = px - wallx[w].dx * t;
            dy = py - wallx[w].dy * t;
            if (dx * dx + dy * dy < RADIUS * RADIUS)
                return 1;
        }
    }
    return 0;
}

static void door_open(int group, int speed, int wait)
{
    int i, w;
    door_t *d;
    float top = 1e9f;
    for (i = 0; i < numdoors; i++)
        if (doors[i].group == group) {
            if (doors[i].state == -1)
                doors[i].state = 1;      /* closing on someone: go back up */
            return;
        }
    if (numdoors == MAXDOORS)
        return;
    /* up to 4 below the lowest ceiling around it */
    for (i = 0; i < numsectors; i++) {
        if (sectors[i].group != group)
            continue;
        for (w = sectors[i].firstwall; w < sectors[i].firstwall + sectors[i].numwalls; w++) {
            int n = walls[w].next;
            if (n >= 0 && sectors[n].group != group && ceilz(&sectors[n], walls[w].x, walls[w].y) < top)
                top = ceilz(&sectors[n], walls[w].x, walls[w].y);
        }
    }
    if (top > 1e8f)
        return;
    d = &doors[numdoors++];
    d->group = group;
    d->state = 1;
    d->speed = speed / 8.0f;
    if (d->speed <= 0) d->speed = 2;
    d->top = top - 4;
    d->bottom = group_ceiling(group);
    for (i = 0; i < numsectors; i++)
        if (sectors[i].group == group) {
            d->bottom = sectors[i].fc;
            break;
        }
    d->wait = wait ? wait : 150;
}

static void doors_tick(void)
{
    int i;
    for (i = 0; i < numdoors; i++) {
        door_t *d = &doors[i];
        float z = group_ceiling(d->group);
        if (d->state == 1) {
            z += d->speed;
            if (z >= d->top) { z = d->top; d->state = 2; d->timer = d->wait; }
        } else if (d->state == 2) {
            if (--d->timer <= 0) d->state = -1;
        } else {
            if (player_touches_group(d->group) && z - d->speed < player.z + HEIGHT) {
                d->state = 1;
            } else {
                z -= d->speed;
                if (z <= d->bottom) {
                    set_group_ceiling(d->group, d->bottom);
                    doors[i--] = doors[--numdoors];
                    continue;
                }
            }
        }
        set_group_ceiling(d->group, z);
    }
}

/* ---------------------------------------------------------------- specials */
static int pendingmap = -1, pendingpos;

static void trigger(int w)
{
    wall_t *l = &walls[w];
    switch (l->special) {
    case 12:        /* Door_Raise (tag, speed, delay) */
        if (l->next >= 0)
            door_open(sectors[l->next].group, l->args[1], l->args[2]);
        break;
    case 74:        /* Teleport_NewMap (map, position) */
        pendingmap = l->args[0];
        pendingpos = l->args[1];
        break;
    }
}

/* use: the first wall straight ahead within 64 units */
static void use(void)
{
    float dx = cos(player.angle) * 64, dy = sin(player.angle) * 64;
    float ox = player.x, oy = player.y;
    float eye = player.z + VIEWH;
    int sec = player.sector, hop, w;
    for (hop = 0; hop < 4; hop++) {
        sector_t *s = &sectors[sec];
        int best = -1;
        float bt = 2;
        for (w = s->firstwall; w < s->firstwall + s->numwalls; w++) {
            float ax = walls[w].x, ay = walls[w].y;
            float ex = wallx[w].dx, ey = wallx[w].dy;
            float den = dx * ey - dy * ex, t, u;
            if (den >= 0)
                continue;                   /* only walls the ray leaves through */
            t = ((ax - ox) * ey - (ay - oy) * ex) / den;
            u = ((ax - ox) * dy - (ay - oy) * dx) / den;
            if (t >= 0 && t < bt && u >= 0 && u <= 1) { bt = t; best = w; }
        }
        if (best < 0)
            return;
        if ((walls[best].flags & WF_USE) && walls[best].special) {
            trigger(best);
            return;
        }
        if (walls[best].next < 0)
            return;
        {
            sector_t *n = &sectors[walls[best].next];
            float hx = ox + dx * bt, hy = oy + dy * bt;
            if (floorz(n, hx, hy) > eye || ceilz(n, hx, hy) < eye)
                return;
            sec = walls[best].next;
        }
    }
}

/* ---------------------------------------------------------------- movement */
/* can the player stand in sector n at (x, y), coming from height z? */
static int passable(int n, float x, float y, float z)
{
    float f = floorz(&sectors[n], x, y), c = ceilz(&sectors[n], x, y);
    if (f - z > STEP)
        return 0;
    if (c - (f > z ? f : z) < HEIGHT)
        return 0;
    return 1;
}

#define MAXNEAR 64
static int nearsec[MAXNEAR], numnear;

static void gather(int sec, float x, float y, int depth)
{
    int i, w;
    for (i = 0; i < numnear; i++)
        if (nearsec[i] == sec)
            return;
    if (numnear == MAXNEAR)
        return;
    nearsec[numnear++] = sec;
    if (!depth)
        return;
    for (w = sectors[sec].firstwall; w < sectors[sec].firstwall + sectors[sec].numwalls; w++) {
        float px = x - walls[w].x, py = y - walls[w].y;
        float L2 = wallx[w].len * wallx[w].len;
        float t = (px * wallx[w].dx + py * wallx[w].dy) / L2, dx, dy;
        if (walls[w].next < 0)
            continue;
        if (t < 0) t = 0;
        if (t > 1) t = 1;
        dx = px - wallx[w].dx * t;
        dy = py - wallx[w].dy * t;
        if (dx * dx + dy * dy < (RADIUS + 4) * (RADIUS + 4))
            gather(walls[w].next, x, y, depth - 1);
    }
}

/* push the player's circle out of every wall it may not cross */
static void collide(float *x, float *y)
{
    int pass, i, w;
    for (pass = 0; pass < 3; pass++) {
        int moved = 0;
        numnear = 0;
        gather(player.sector, *x, *y, 3);
        for (i = 0; i < numnear; i++) {
            sector_t *s = &sectors[nearsec[i]];
            for (w = s->firstwall; w < s->firstwall + s->numwalls; w++) {
                wall_t *l = &walls[w];
                wallx_t *e = &wallx[w];
                float px = *x - l->x, py = *y - l->y;
                float side = px * e->nx + py * e->ny;
                float t, dx, dy, d2, d;
                if (side < -0.5f)
                    continue;               /* we are behind it: its twin handles it */
                t = (px * e->dx + py * e->dy) / (e->len * e->len);
                if (t < 0) t = 0;
                if (t > 1) t = 1;
                dx = px - e->dx * t;
                dy = py - e->dy * t;
                d2 = dx * dx + dy * dy;
                if (d2 >= RADIUS * RADIUS)
                    continue;
                if (l->next >= 0 && !(l->flags & WF_BLOCK) &&
                    passable(l->next, l->x + e->dx * t, l->y + e->dy * t, player.z))
                    continue;
#ifdef HOSTDEBUG
                fprintf(stderr, " push by wall %d of sector %d (next %d)\n", w, nearsec[i], l->next);
#endif
                d = sqrt(d2);
                if (d < 0.01f) { dx = e->nx; dy = e->ny; d = 1; d2 = 0; }
                *x += dx / d * (RADIUS - d + 0.01f);
                *y += dy / d * (RADIUS - d + 0.01f);
                moved = 1;
            }
        }
        if (!moved)
            break;
    }
}

/* follow portals from the old sector to the one holding (x, y):
   leave each sector by the wall the move from (ox, oy) crosses */
static int locate(int sec, float ox, float oy, float x, float y)
{
    int hop, w;
    for (hop = 0; hop < 16; hop++) {
        sector_t *s = &sectors[sec];
        int out = -1;
        float worst = 0.0f;
        for (w = s->firstwall; w < s->firstwall + s->numwalls; w++) {
            const wallx_t *e = &wallx[w];
            float side = (x - walls[w].x) * e->nx + (y - walls[w].y) * e->ny;
            float oside, t, u;
            if (side >= 0.0f)
                continue;
            /* where along the wall does the move cross its line? */
            oside = (ox - walls[w].x) * e->nx + (oy - walls[w].y) * e->ny;
            t = oside / (oside - side);
            u = ((ox + (x - ox) * t - walls[w].x) * e->dx + (oy + (y - oy) * t - walls[w].y) * e->dy) / (e->len * e->len);
            if (oside >= 0.0f && u >= -0.001f && u <= 1.001f) {
                out = w;
                break;
            }
            if (side < worst) { worst = side; out = w; }
        }
        if (out < 0)
            return sec;
        if (walls[out].next < 0)
            return -1;
        if (walls[out].flags & WF_CROSS)
            trigger(out);
        sec = walls[out].next;
    }
    return -1;
}

static void try_move(float dx, float dy)
{
    int steps = (int)(sqrt(dx * dx + dy * dy) / 8) + 1, i;
    dx /= steps;
    dy /= steps;
    for (i = 0; i < steps; i++) {
        float x = player.x + dx, y = player.y + dy;
        int ns;
        if (!noclip)
            collide(&x, &y);
        ns = locate(player.sector, player.x, player.y, x, y);
#ifdef HOSTDEBUG
        if (ns < 0) fprintf(stderr, " locate failed at %.1f,%.1f\n", x, y);
#endif
        if (ns < 0) {
            if (!noclip)
                break;
            ns = player.sector;
        }
#ifdef HOSTDEBUG
        fprintf(stderr, "step %.1f,%.1f -> %.1f,%.1f sec %d -> %d\n", player.x, player.y, x, y, player.sector, ns);
#endif
        if (!noclip && ns != player.sector && !passable(ns, x, y, player.z))
            break;
        player.x = x;
        player.y = y;
        player.sector = ns;
    }
}

void g_ticker(const ticcmd_t *cmd)
{
    float speed = cmd->run ? 1.5625f : 0.78f;
    float side = cmd->run ? 1.25f : 0.75f;
    float ca, sa, f, c;
    sector_t *s;
    static int usedown;

    player.angle += cmd->turn * (cmd->run ? 0.085f : 0.05f) - cmd->mousex * 0.004f;
    if (player.angle < 0) player.angle += 2 * PI;
    if (player.angle >= 2 * PI) player.angle -= 2 * PI;
    player.pitch += cmd->mousey * 0.25f + (cmd->lookup - cmd->lookdown) * 4;
    if (cmd->center) player.pitch = 0;
    if (player.pitch > 80) player.pitch = 80;
    if (player.pitch < -80) player.pitch = -80;

    ca = cos(player.angle);
    sa = sin(player.angle);
    if (player.onground || noclip) {
        player.mx += ca * cmd->forward * speed + sa * cmd->side * side;
        player.my += sa * cmd->forward * speed - ca * cmd->side * side;
    }
    if (player.mx * player.mx + player.my * player.my > 0.0001f)
        try_move(player.mx, player.my);
    if (player.onground || noclip) {
        player.mx *= FRICTION;
        player.my *= FRICTION;
    }

    /* height */
    s = &sectors[player.sector];
    f = floorz(s, player.x, player.y);
    c = ceilz(s, player.x, player.y);
    if (player.z < f) {
        /* stepped up: the view follows over a few tics */
        player.viewh -= f - player.z;
        player.z = f;
        player.mz = 0;
    }
    if (player.z > f + 0.01f) {
        player.mz -= GRAVITY;
        player.z += player.mz;
        if (player.z <= f) {
            if (player.mz < -8)
                player.viewh += player.mz / 2;     /* landing dip */
            player.z = f;
            player.mz = 0;
        }
    }
    if (player.z + HEIGHT > c && c - f >= HEIGHT)
        player.z = c - HEIGHT;
    player.onground = player.z <= f + 0.01f;
    if (player.viewh < VIEWH) {
        player.viewh += (VIEWH - player.viewh) * 0.25f + 0.25f;
        if (player.viewh > VIEWH) player.viewh = VIEWH;
    }
    if (player.viewh < VIEWH / 2) player.viewh = VIEWH / 2;

    if (cmd->use && !usedown)
        use();
    usedown = cmd->use;

    doors_tick();
    tex_animate(gametic);
    gametic++;
    if (messagetics)
        messagetics--;
    if (pendingmap >= 0) {
        int m = pendingmap;
        pendingmap = -1;
        g_startmap(m, pendingpos);
    }
}

void g_setview(view_t *v)
{
    v->x = player.x;
    v->y = player.y;
    v->z = player.z + player.viewh;
    {
        /* never let the eye poke through the ceiling */
        float c = ceilz(&sectors[player.sector], player.x, player.y) - 2;
        float f = floorz(&sectors[player.sector], player.x, player.y) + 2;
        if (v->z > c) v->z = c;
        if (v->z < f) v->z = f;
    }
    v->angle = player.angle;
    v->pitch = player.pitch;
    v->sector = player.sector;
}

static int find_sector(float x, float y, float z)
{
    int i, best = -1;
    float bd = 1e9f;
    /* rooms may lie over rooms: take the floor nearest the height asked for */
    for (i = 0; i < numsectors; i++)
        if (inside(i, x, y)) {
            float d = fabs(floorz(&sectors[i], x, y) - z);
            if (d < bd) { bd = d; best = i; }
        }
    return best;
}

void g_startmap(int num, int pos)
{
    int i;
    char buf[64];
    extern int startx_set;
    extern float startx, starty, startang;
    map_load(num);
    numdoors = 0;
    memset(&player, 0, sizeof(player));
    player.viewh = VIEWH;
    for (i = 0; i < numthings; i++)
        if (things[i].type == 1 && things[i].args[0] == pos)
            break;
    if (i == numthings)
        for (i = 0; i < numthings; i++)
            if (things[i].type == 1)
                break;
    if (i < numthings) {
        player.z = things[i].z;
        player.x = things[i].x;
        player.y = things[i].y;
        player.angle = things[i].angle * PI / 180;
    }
    if (startx_set) {
        player.x = startx;
        player.y = starty;
        player.angle = startang * PI / 180;
        startx_set = 0;
    }
    player.sector = find_sector(player.x, player.y, player.z);
    if (player.sector < 0)
        error("Player start is outside the map");
    player.z = floorz(&sectors[player.sector], player.x, player.y);
    sprintf(buf, "%s", maphdr->title);
    say(buf);
    {
        char mus[9];
        memcpy(mus, maphdr->music, 8);
        mus[8] = 0;
        m_play(mus, 1);
    }
}

void g_init(void)
{
}
