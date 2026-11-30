/* Lytelfort engine: the data file (LYTEL.LFD) and the map */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "lf.h"

static u8 *lfd;
static u32 lfdsize;
typedef struct { char name[8]; u32 offset, size; } lfdent_t;
static lfdent_t *dir;
static int numdir;

void *zalloc(size_t n)
{
    void *p = calloc(1, n ? n : 1);
    if (!p)
        error("Out of memory (%u bytes)", (unsigned)n);
    return p;
}

void lfd_open(const char *path)
{
    FILE *f = fopen(path, "rb");
    if (!f)
        error("Can't open %s", path);
    fseek(f, 0, SEEK_END);
    lfdsize = ftell(f);
    fseek(f, 0, SEEK_SET);
    lfd = zalloc(lfdsize);
    if (fread(lfd, 1, lfdsize, f) != lfdsize)
        error("Can't read %s", path);
    fclose(f);
    if (memcmp(lfd, "LFD1", 4))
        error("%s is not a Lytelfort data file", path);
    numdir = *(u32 *)(lfd + 4);
    dir = (lfdent_t *)(lfd + *(u32 *)(lfd + 8));
}

void *lfd_find(const char *name, u32 *size)
{
    int i;
    for (i = 0; i < numdir; i++)
        if (!strncmp(dir[i].name, name, 8)) {
            if (size)
                *size = dir[i].size;
            return lfd + dir[i].offset;
        }
    return NULL;
}

/* ---------------------------------------------------------------- textures */
texture_t *textures;
int numtextures;
int texframe[1024];
u8 *colormaps;
u8 palette[768];
int skytex;
static u16 *anims;

void tex_init(void)
{
    u8 *t = lfd_find("TEXTURES", NULL);
    lftexhdr_t *h;
    int i;
    if (!t)
        error("No textures");
    numtextures = *(u16 *)t;
    h = (lftexhdr_t *)(t + 4);
    textures = zalloc(sizeof(texture_t) * (numtextures + 1));
    for (i = 0; i < numtextures; i++) {
        texture_t *x = &textures[i + 1];
        x->pix = t + h[i].offset;
        x->w = h[i].w; x->h = h[i].h;
        x->wmask = x->w - 1; x->hmask = x->h - 1;
        x->lw = h[i].lw; x->lh = h[i].lh;
        x->flags = h[i].flags;
        if (!strncmp(h[i].name, "SKY1", 8))
            skytex = i + 1;
    }
    for (i = 0; i < 1024; i++)
        texframe[i] = i;
    anims = lfd_find("ANIMS", NULL);
    memcpy(palette, lfd_find("PALETTE", NULL), 768);
    {
        /* the pixel loops need the light maps on a 256-byte boundary */
        static u8 *cmbuf;
        cmbuf = zalloc(34 * 256 + 255);
        colormaps = (u8 *)(((size_t)cmbuf + 255) & ~(size_t)255);
        memcpy(colormaps, lfd_find("COLORMAP", NULL), 34 * 256);
    }
}

void tex_animate(int tic)
{
    int n, i, j;
    u16 *a;
    if (!anims)
        return;
    n = anims[0];
    a = anims + 1;
    for (i = 0; i < n; i++, a += 3)
        for (j = 0; j < a[1]; j++)
            texframe[a[0] + j] = a[0] + (j + tic / a[2]) % a[1];
}

/* ---------------------------------------------------------------- map */
sector_t *sectors;
wall_t *walls;
wallx_t *wallx;
mapthing_t *things;
maphdr_t *maphdr;
int numsectors, numwalls, numthings, curmap;
u16 *wsec;
int *wnext;
static sector_t *sectorcopy;    /* the map's sectors are changed by doors: keep the file's */

void map_load(int num)
{
    char name[9];
    u8 *m;
    int i, j;
    sprintf(name, "MAP%02d", num);
    m = lfd_find(name, NULL);
    if (!m)
        error("No map %s", name);
    curmap = num;
    maphdr = (maphdr_t *)m;
    numsectors = maphdr->numsectors;
    numwalls = maphdr->numwalls;
    numthings = maphdr->numthings;
    if (numsectors > 4096 || numwalls > 8192)
        error("%s is too big (%d sectors, %d walls)", name, numsectors, numwalls);
    free(sectorcopy);
    sectorcopy = zalloc(sizeof(sector_t) * numsectors);
    memcpy(sectorcopy, m + sizeof(maphdr_t), sizeof(sector_t) * numsectors);
    sectors = sectorcopy;
    walls = (wall_t *)(m + sizeof(maphdr_t) + sizeof(sector_t) * numsectors);
    things = (mapthing_t *)((u8 *)walls + sizeof(wall_t) * numwalls);
    free(wsec); free(wnext); free(wallx);
    wsec = zalloc(2 * numwalls);
    wnext = zalloc(sizeof(int) * numwalls);
    wallx = zalloc(sizeof(wallx_t) * numwalls);
    for (i = 0; i < numsectors; i++) {
        sector_t *s = &sectors[i];
        for (j = 0; j < s->numwalls; j++) {
            int w = s->firstwall + j;
            wsec[w] = i;
            wnext[w] = j + 1 == s->numwalls ? s->firstwall : w + 1;
        }
    }
    for (i = 0; i < numwalls; i++) {
        wall_t *a = &walls[i], *b = &walls[wnext[i]];
        wallx_t *x = &wallx[i];
        x->dx = b->x - a->x;
        x->dy = b->y - a->y;
        x->len = sqrt(x->dx * x->dx + x->dy * x->dy);
        /* clockwise walls: the inside is on the right */
        x->nx = x->dy / x->len;
        x->ny = -x->dx / x->len;
        x->shade = fabs(x->dy) < 0.01 ? -1 : fabs(x->dx) < 0.01 ? 1 : 0;
    }
}

float floorz(const sector_t *s, float x, float y)
{
    return s->fa * x + s->fb * y + s->fc;
}

float ceilz(const sector_t *s, float x, float y)
{
    return s->ca * x + s->cb * y + s->cc;
}

/* is (x, y) inside the convex sector? (on the edge counts) */
int inside(int sec, float x, float y)
{
    const sector_t *s = &sectors[sec];
    int i;
    for (i = s->firstwall; i < s->firstwall + s->numwalls; i++) {
        const wall_t *w = &walls[i];
        if ((x - w->x) * wallx[i].dy - (y - w->y) * wallx[i].dx < -0.01f)
            return 0;
    }
    return 1;
}
