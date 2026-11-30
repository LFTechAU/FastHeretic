/* Lytelfort engine: the sector/portal renderer.

   The map is made of convex sectors joined by portals. Drawing starts in the
   viewer's sector with the whole screen as its window. Every wall facing the
   viewer is drawn column by column, front to back: the ceiling above it, the
   floor below it, and either a solid wall or, for a portal, the upper and
   lower steps to the sector behind. A portal narrows each column's open
   range (ytop..ybot) and queues the sector behind with the portal's columns
   as its window. Nothing is ever overdrawn, so rooms may lie on top of other
   rooms, and floors and ceilings may slope: both only change what a column's
   heights are, not the drawing order.

   Floors and ceilings are gathered per sector visit and drawn as horizontal
   spans (flat planes: one division per row; sloped planes: exact every 8
   pixels, straight in between). */
#include <string.h>
#include <math.h>
#ifdef RDEBUG
#include <stdio.h>
#endif
#include "lf.h"

u8 *screen;
int r_sectorsdrawn;
int r_debug;      /* 1 = skip spans, 2 = skip wall columns */

#define FOCAL 160.0f          /* vertical focal length (pixels) */
/* low detail draws 160 columns, each shown two pixels wide */
static int rw = SCREENW;        /* columns drawn */
static float cx = SCREENW / 2, fx = FOCAL;   /* horizontal centre and focal length */
int r_lowdetail;
#define NEARZ 1.0f
#define MAXQUEUE 4096
#define MAXVISITS 200

static short ytop[SCREENW], ybot[SCREENW];
/* visplanes: floor/ceiling areas with the same texture, plane and light,
   gathered over the whole frame (across sectors) and drawn at the end as
   long horizontal spans */
#define MAXPLANES 192
typedef struct {
    int tex, light;
    float a, b, c;
    int minx, maxx;
    short top[SCREENW], bot[SCREENW];
} visplane_t;
static visplane_t planes[MAXPLANES];
static int numplanes;
static short spanstart[SCREENH];
static float colang[SCREENW];          /* angle of each column from the view centre */
static int ylookup[SCREENH];
static int skycol[SCREENW];          /* sky texture column of each screen column */

typedef struct { int sec, x0, x1; } visit_t;
static visit_t queue[MAXQUEUE];
/* view */
static float vx, vy, vz, vcos, vsin, hz;
static float vangle;
static u8 visits[4096];
static short pending[4096];         /* sector -> its queued, not yet drawn visit (or -1) */
static int qhead;
/* view-space positions of the wall start points, worked out once a frame */
#define MAXWALLS 8192
static float wvx[MAXWALLS], wvz[MAXWALLS];
static u32 wstamp[MAXWALLS], framecount;

static void viewpoint(int w, float *x, float *z)
{
    if (wstamp[w] != framecount) {
        float ax = walls[w].x - vx, ay = walls[w].y - vy;
        wstamp[w] = framecount;
        wvx[w] = ax * vsin - ay * vcos;
        wvz[w] = ax * vcos + ay * vsin;
    }
    *x = wvx[w];
    *z = wvz[w];
}


void r_setdetail(int low);

void r_init(void)
{
    int i;
    r_setdetail(r_lowdetail);
    for (i = 0; i < SCREENH; i++)
        ylookup[i] = i * SCREENW;
}

/* ---------------------------------------------------------------- light */
static int lightbase(int level)
{
    return (255 - level) >> 3;
}

static const u8 *lightmap(int base, float depth)
{
    int i = base + fround(depth * (1.0f / 96.0f)) - 5;
    if (i < 0) i = 0;
    if (i > 31) i = 31;
    return colormaps + (i << 8);
}

/* ---------------------------------------------------------------- columns */
/* the pixel loops: lfasm.asm in the DOS build, the same in C for the PC test harness */
extern u8 *dc_dst, *dc_src, *ds_dst, *ds_src;
extern const u8 *dc_cmap, *ds_cmap;
extern int dc_v, dc_step, dc_count, ds_pos, ds_step, ds_count;
void lf_drawcol(void);
void lf_drawspan(void);
#ifdef __WATCOMC__
#pragma aux lf_drawcol modify [eax ebx ecx edx esi edi]
#pragma aux lf_drawspan modify [eax ebx ecx edx esi edi]
#else
u8 *dc_dst, *dc_src, *ds_dst, *ds_src;
const u8 *dc_cmap, *ds_cmap;
int dc_v, dc_step, dc_count, ds_pos, ds_step, ds_count;
void lf_drawcol(void)
{
    unsigned v = dc_v;
    for (; dc_count > 0; dc_count--, dc_dst += SCREENW, v += dc_step)
        *dc_dst = dc_cmap[dc_src[v >> 25]];
}
void lf_drawspan(void)
{
    unsigned p = ds_pos;
    for (; ds_count > 0; ds_count--, p += ds_step)
        *ds_dst++ = ds_cmap[ds_src[(p >> 26) | ((p >> 4) & 0xfc0)]];
}
#endif

static void draw_column(int x, int y0, int y1, const texture_t *t, float u, float depth,
                        float anchor, const u8 *cmap)
{
    float v, step;
    if (y0 > y1 || (r_debug & 2))
        return;
    dc_src = t->pix + ((fround(u - 0.5f) & t->wmask) << 7);
    /* texel row at the centre of row y0, brought into -64..64 for 7.25 fixed point */
    v = anchor - (vz + (hz - (y0 + 0.5f)) * depth * (1.0f / FOCAL));
    v -= 128.0f * fround(v * (1.0f / 128.0f));
    step = depth * (1.0f / FOCAL);
    if (step > 63.0f) step = 63.0f;
    dc_v = fround(v * 33554432.0f);
    dc_step = fround(step * 33554432.0f);
    dc_dst = screen + ylookup[y0] + x;
    dc_cmap = cmap;
    dc_count = y1 - y0 + 1;
    lf_drawcol();
}

static int skyrow0;      /* sky texture row at screen row 0 */
static void draw_sky(int x, int y0, int y1)
{
    const texture_t *t = &textures[skytex];
    const u8 *col;
    u8 *dst;
    int r, n, last;
    if (y0 > y1 || !skytex || (r_debug & 4))
        return;
    col = t->pix + skycol[x] * t->h;
    dst = screen + ylookup[y0] + x;
    r = skyrow0 + y0;
    last = t->h - 1;
    n = y1 - y0 + 1;
    for (; n && r < 0; n--, r++, dst += SCREENW)
        *dst = col[0];
    for (; n && r < last; n--, r++, dst += SCREENW)
        *dst = col[r];
    for (; n; n--, dst += SCREENW)
        *dst = col[last];
}

/* ---------------------------------------------------------------- spans */
static const texture_t *ptex;
static int pbase;
static float pa, pb, pc;

static void draw_span(int y, int x0, int x1)
{
    u8 *dst = screen + ylookup[y] + x0;
    const u8 *src = ptex->pix;
    int n = x1 - x0 + 1;
    float py = (hz - (y + 0.5f)) / FOCAL;
    if (r_debug & 1)
        return;
    if (pa == 0.0f && pb == 0.0f) {
        /* flat: one depth for the whole row */
        float depth, px, wx, wy;
        if (py == 0.0f)
            return;
        depth = (pc - vz) / py;
        if (depth <= 0.0f)
            return;
        px = (x0 + 0.5f - cx) / fx;
        wx = vx + depth * (vcos + vsin * px);
        wy = vy + depth * (vsin - vcos * px);
        ds_pos = ((fround(wx * 1024.0f) & 0xffff) << 16) | (fround(-wy * 1024.0f) & 0xffff);
        ds_step = ((fround(depth * vsin * 1024.0f / fx) & 0xffff) << 16) +
                  fround(depth * vcos * 1024.0f / fx);
        ds_cmap = lightmap(pbase, depth);
        ds_src = (u8 *)src;
        ds_dst = dst;
        ds_count = n;
        lf_drawspan();
    } else {
        /* sloped: exact every 8 pixels, straight lines in between */
        float num = pa * vx + pb * vy + pc - vz;
        int x = x0;
        float px = (x0 + 0.5f - cx) / fx, dpx = 8.0f / fx;
        float t0, u0, v0;
        {
            float dx = vcos + vsin * px, dy = vsin - vcos * px;
            float den = py - pa * dx - pb * dy;
            t0 = den != 0.0f ? num / den : 1e6f;
            if (t0 < 0.0f || t0 > 1e5f) t0 = 1e5f;
            u0 = vx + t0 * dx;
            v0 = -(vy + t0 * dy);
        }
        while (x <= x1) {
            int k = x1 - x + 1;
            float t1, u1, v1, dx, dy, den;
            if (k > 8) k = 8;
            px += dpx;
            dx = vcos + vsin * px;
            dy = vsin - vcos * px;
            den = py - pa * dx - pb * dy;
            t1 = den != 0.0f ? num / den : 1e6f;
            if (t1 < 0.0f || t1 > 1e5f) t1 = 1e5f;
            u1 = vx + t1 * dx;
            v1 = -(vy + t1 * dy);
            ds_pos = ((fround(u0 * 1024.0f) & 0xffff) << 16) | (fround(v0 * 1024.0f) & 0xffff);
            ds_step = ((fround((u1 - u0) * 128.0f) & 0xffff) << 16) + fround((v1 - v0) * 128.0f);
            ds_cmap = lightmap(pbase, t0);
            ds_src = (u8 *)src;
            ds_dst = dst;
            ds_count = k;
            lf_drawspan();
            dst += k;
            x += k;
            t0 = t1; u0 = u1; v0 = v1;
        }
    }
}

static int plane_new(int tex, int light, float a, float b, float c);

static int plane_find(int tex, int light, float a, float b, float c)
{
    int i;
    visplane_t *p;
    for (i = numplanes - 1; i >= 0; i--) {
        p = &planes[i];
        if (p->tex == tex && p->light == light && p->c == c && p->a == a && p->b == b)
            return i;
    }
    return plane_new(tex, light, a, b, c);
}

static int plane_new(int tex, int light, float a, float b, float c)
{
    visplane_t *p;
    int x;
    if (numplanes == MAXPLANES)
        return -1;
    p = &planes[numplanes];
    p->tex = tex; p->light = light;
    p->a = a; p->b = b; p->c = c;
    p->minx = SCREENW; p->maxx = -1;
    for (x = 0; x < rw; x++)
        p->top[x] = SCREENH;
    return numplanes++;
}

/* add rows t..b of column x to the plane (a new plane if it can't join) */
static void plane_add(int *pi, int x, int t, int b)
{
    visplane_t *p;
    if (t > b || *pi < 0)
        return;
    p = &planes[*pi];
    if (p->top[x] <= p->bot[x] && p->top[x] != SCREENH) {
        if (t == p->bot[x] + 1) { p->bot[x] = b; return; }
        if (b == p->top[x] - 1) { p->top[x] = t; return; }
        *pi = plane_new(p->tex, p->light, p->a, p->b, p->c);
        if (*pi < 0)
            return;
        p = &planes[*pi];
    }
    p->top[x] = t;
    p->bot[x] = b;
    if (x < p->minx) p->minx = x;
    if (x > p->maxx) p->maxx = x;
}

/* turn a plane's column ranges into horizontal spans */
static void draw_plane(visplane_t *p)
{
    short *top = p->top, *bot = p->bot;
    int x, t1, b1, t2, b2, x0 = p->minx, x1 = p->maxx;
    ptex = &textures[texframe[p->tex]];
    pa = p->a; pb = p->b; pc = p->c;
    pbase = lightbase(p->light);
    t1 = SCREENH; b1 = -1;
    for (x = x0; x <= x1 + 1; x++) {
        if (x <= x1) { t2 = top[x]; b2 = bot[x]; }
        else { t2 = SCREENH; b2 = -1; }
        if (t2 > b2) { t2 = SCREENH; b2 = -1; }
        while (t1 < t2 && t1 <= b1) { draw_span(t1, spanstart[t1], x - 1); t1++; }
        while (b1 > b2 && b1 >= t1) { draw_span(b1, spanstart[b1], x - 1); b1--; }
        while (t2 < t1 && t2 <= b2) { spanstart[t2] = x; t2++; }
        while (b2 > b1 && b2 >= t2) { spanstart[b2] = x; b2--; }
        if (x <= x1) { t1 = top[x]; b1 = bot[x]; }
        if (x > x1 || t1 > b1) { t1 = SCREENH; b1 = -1; }
    }
}

/* ---------------------------------------------------------------- walls */
static int clampi(int v, int lo, int hi)
{
    return v < lo ? lo : v > hi ? hi : v;
}

/* anchor: the world height of the texture's top row */
static float anchor_mid(const wall_t *w, const texture_t *t, float floor0, float ceil0)
{
    return (w->flags & WF_PEGBOTTOM ? floor0 + t->h : ceil0) + w->yoff;
}

static void draw_visit(int sec, int wx0, int wx1, int *qn)
{
    sector_t *s = &sectors[sec];
    int wi, x;
    int base = lightbase(s->light);
    int cpl = -1, fpl = -1, sky = s->flags & SF_SKY;
    if (s->ctex && !sky)
        cpl = plane_find(s->ctex, s->light, s->ca, s->cb, s->cc);
    if (s->ftex)
        fpl = plane_find(s->ftex, s->light, s->fa, s->fb, s->fc);
    for (wi = s->firstwall; wi < s->firstwall + s->numwalls; wi++) {
        const wall_t *w = &walls[wi];
        const wallx_t *wx = &wallx[wi];
        float ax = w->x - vx, ay = w->y - vy;
        float x1, z1, x2, z2, t1 = 0.0f, t2 = 1.0f;
        float sx1, sx2, iz1, iz2, uz1, uz2, dsx;
        float px1, py1, px2, py2;
        float c1, c2, f1, f2, nc1 = 0, nc2 = 0, nf1 = 0, nf2 = 0;
        float yc1, yc2, yf1, yf2, ync1 = 0, ync2 = 0, ynf1 = 0, ynf2 = 0;
        int cx0, cx1, open = 0;
        sector_t *ns = w->next >= 0 ? &sectors[w->next] : NULL;
        const texture_t *tm = NULL, *tu = NULL, *tl = NULL;
        float am = 0, au = 0, al = 0;
        int sky2;
        int wbase;

        /* only walls whose inside faces the viewer */
        if (ax * wx->dy - ay * wx->dx >= 0.0f)
            continue;
        viewpoint(wi, &x1, &z1);
        viewpoint(wnext[wi], &x2, &z2);
        if (z1 < NEARZ && z2 < NEARZ)
            continue;
        if (z1 < NEARZ) {
            t1 = (NEARZ - z1) / (z2 - z1);
            x1 += (x2 - x1) * t1; z1 = NEARZ;
        }
        if (z2 < NEARZ) {
            float t = (NEARZ - z2) / (z1 - z2);
            t2 = 1.0f - t;
            x2 += (x1 - x2) * t; z2 = NEARZ;
        }
        sx1 = cx + x1 * fx / z1;
        sx2 = cx + x2 * fx / z2;
        if (sx2 <= sx1)
            continue;
        cx0 = fround(sx1);
        cx1 = fround(sx2) - 1;
        /* a wall cut by the near plane runs on off the side of the screen
           (the viewer is right up against it, usually walking through a portal) */
        if (t1 > 0.0f) cx0 = wx0;
        if (t2 < 1.0f) cx1 = wx1;
        if (cx0 < wx0) cx0 = wx0;
        if (cx1 > wx1) cx1 = wx1;
        if (cx0 > cx1)
            continue;
        /* world positions of the clipped ends */
        px1 = w->x + wx->dx * t1; py1 = w->y + wx->dy * t1;
        px2 = w->x + wx->dx * t2; py2 = w->y + wx->dy * t2;
        c1 = ceilz(s, px1, py1); c2 = ceilz(s, px2, py2);
        f1 = floorz(s, px1, py1); f2 = floorz(s, px2, py2);
        iz1 = 1.0f / z1; iz2 = 1.0f / z2;
        uz1 = (w->u0 + wx->len * t1) * iz1;
        uz2 = (w->u0 + wx->len * t2) * iz2;
        yc1 = hz - (c1 - vz) * FOCAL * iz1; yc2 = hz - (c2 - vz) * FOCAL * iz2;
        yf1 = hz - (f1 - vz) * FOCAL * iz1; yf2 = hz - (f2 - vz) * FOCAL * iz2;
        wbase = base + wx->shade;
        if (ns) {
            nc1 = ceilz(ns, px1, py1); nc2 = ceilz(ns, px2, py2);
            nf1 = floorz(ns, px1, py1); nf2 = floorz(ns, px2, py2);
            ync1 = hz - (nc1 - vz) * FOCAL * iz1; ync2 = hz - (nc2 - vz) * FOCAL * iz2;
            ynf1 = hz - (nf1 - vz) * FOCAL * iz1; ynf2 = hz - (nf2 - vz) * FOCAL * iz2;
            if (w->upper) {
                tu = &textures[texframe[w->upper]];
                au = (w->flags & WF_PEGTOP ? ceilz(s, w->x, w->y) : ceilz(ns, w->x, w->y) + tu->h) + w->yoff;
            }
            if (w->lower) {
                tl = &textures[texframe[w->lower]];
                al = (w->flags & WF_PEGBOTTOM ? ceilz(s, w->x, w->y) : floorz(ns, w->x, w->y)) + w->yoff;
            }
        } else if (w->mid) {
            tm = &textures[texframe[w->mid]];
            am = anchor_mid(w, tm, floorz(s, w->x, w->y), ceilz(s, w->x, w->y));
        }
        sky2 = ns && (s->flags & SF_SKY) && (ns->flags & SF_SKY);
        dsx = 1.0f / (sx2 - sx1);
        {
            /* step everything across the columns: heights in 24.8 fixed point,
               1/z and u/z as floats (the only division is for the depth) */
            float fx = cx0 + 0.5f - sx1;
            float diz = (iz2 - iz1) * dsx, duz = (uz2 - uz1) * dsx;
            float iz = iz1 + diz * fx, uz = uz1 + duz * fx;
            float k;
            int yc, yf, ync = 0, ynf = 0, dyc, dyf, dync = 0, dynf = 0;
            k = (yc2 - yc1) * dsx; dyc = fround(k * 256.0f); yc = fround((yc1 + k * fx) * 256.0f) + 128;
            k = (yf2 - yf1) * dsx; dyf = fround(k * 256.0f); yf = fround((yf1 + k * fx) * 256.0f) + 128;
            if (ns) {
                k = (ync2 - ync1) * dsx; dync = fround(k * 256.0f); ync = fround((ync1 + k * fx) * 256.0f) + 128;
                k = (ynf2 - ynf1) * dsx; dynf = fround(k * 256.0f); ynf = fround((ynf1 + k * fx) * 256.0f) + 128;
            }
            for (x = cx0; x <= cx1; x++, iz += diz, uz += duz, yc += dyc, yf += dyf, ync += dync, ynf += dynf) {
                int yt = ytop[x], yb = ybot[x];
                int y0 = yc >> 8, y1 = (yf >> 8) - 1;      /* first and last wall rows */
                int textured = 0;
                float depth = 0, u = 0;
                const u8 *cmap = NULL;
                if (yt > yb)
                    continue;
#ifdef RDEBUG
                if (x == RDEBUG)
                    fprintf(stderr, "x%d sec %d wall %d next %d yt %d yb %d y0 %d y1 %d ny0 %d ny1 %d sky %d sky2 %d tu %d tl %d\n", x, sec, wi, w->next, yt, yb, y0, y1, ync >> 8, (ynf >> 8) - 1, sky, sky2, tu != NULL, tl != NULL);
#endif
#define TEXCOORDS() if (!textured) { textured = 1; depth = 1.0f / iz; u = uz * depth; cmap = lightmap(wbase, depth); }
                /* ceiling and floor of this sector */
                if (y0 > yt) {
                    if (sky)
                        draw_sky(x, yt, y0 - 1 < yb ? y0 - 1 : yb);
                    else
                        plane_add(&cpl, x, yt, y0 - 1 < yb ? y0 - 1 : yb);
                }
                if (y1 < yb)
                    plane_add(&fpl, x, y1 + 1 > yt ? y1 + 1 : yt, yb);
                if (!ns) {
                    if (tm && y0 <= yb && y1 >= yt) {
                        TEXCOORDS();
                        draw_column(x, y0 > yt ? y0 : yt, y1 < yb ? y1 : yb, tm, u, depth, am, cmap);
                    }
                    ytop[x] = SCREENH; ybot[x] = -1;
                } else {
                    int ny0 = ync >> 8, ny1 = (ynf >> 8) - 1;
                    if (ny0 > y0) {
                        int a = clampi(y0, yt, yb + 1), b = clampi(ny0 - 1, yt - 1, yb);
                        if (a <= b) {
                            if (sky2)
                                draw_sky(x, a, b);
                            else if (tu) {
                                TEXCOORDS();
                                draw_column(x, a, b, tu, u, depth, au, cmap);
                            }
                        }
                    }
                    if (ny1 < y1 && tl) {
                        int a = clampi(ny1 + 1, yt, yb + 1), b = clampi(y1, yt - 1, yb);
                        if (a <= b) {
                            TEXCOORDS();
                            draw_column(x, a, b, tl, u, depth, al, cmap);
                        }
                    }
                    if (ny0 < y0) ny0 = y0;
                    if (ny1 > y1) ny1 = y1;
                    ytop[x] = clampi(ny0, yt, yb + 1);
                    ybot[x] = clampi(ny1, yt - 1, yb);
                    if (ytop[x] <= ybot[x])
                        open = 1;
                }
#undef TEXCOORDS
            }
        }
        if (ns && open) {
            /* a sector already waiting with a window right next to this one
               just gets a wider window (one visit instead of many) */
            int p = pending[w->next];
            if (p >= qhead && queue[p].x1 + 1 == cx0)
                queue[p].x1 = cx1;
            else if (p >= qhead && cx1 + 1 == queue[p].x0)
                queue[p].x0 = cx0;
            else if (*qn < MAXQUEUE && visits[w->next] < MAXVISITS) {
                queue[*qn].sec = w->next;
                queue[*qn].x0 = cx0;
                queue[*qn].x1 = cx1;
                pending[w->next] = *qn;
                (*qn)++;
            }
        }
    }
}

void r_render(const view_t *v)
{
    int tail = 0, x;
    if (r_debug & 8)
        return;
    framecount++;
    vx = v->x; vy = v->y; vz = v->z;
    vangle = v->angle;
    vcos = cos(v->angle); vsin = sin(v->angle);
    hz = SCREENH / 2 + v->pitch;
    skyrow0 = 100 - fround(hz);
    if (skytex)
        for (x = 0; x < rw; x++)
            skycol[x] = fround((colang[x] - vangle) * (1024.0f / 6.2831853f)) & textures[skytex].wmask;
    for (x = 0; x < rw; x++) {
        ytop[x] = 0;
        ybot[x] = SCREENH - 1;
    }
    memset(visits, 0, numsectors < 4096 ? numsectors : 4096);
    memset(pending, 0xff, sizeof(pending));
    qhead = 0;
    queue[tail].sec = v->sector;
    queue[tail].x0 = 0;
    queue[tail].x1 = rw - 1;
    tail++;
    r_sectorsdrawn = 0;
    numplanes = 0;
    while (qhead < tail) {
        visit_t q = queue[qhead++];
        if (visits[q.sec] >= MAXVISITS)
            continue;
        visits[q.sec]++;
        r_sectorsdrawn++;
        draw_visit(q.sec, q.x0, q.x1, &tail);
    }
    for (x = 0; x < numplanes; x++)
        if (planes[x].minx <= planes[x].maxx)
            draw_plane(&planes[x]);
    if (rw < SCREENW) {
        /* low detail: spread the 160 columns over the full width */
        int y;
        for (y = 0; y < SCREENH; y++) {
            u8 *row = screen + ylookup[y];
            for (x = rw - 1; x >= 0; x--)
                row[2 * x] = row[2 * x + 1] = row[x];
        }
    }
}

void r_setdetail(int low)
{
    int i;
    r_lowdetail = low;
    rw = low ? SCREENW / 2 : SCREENW;
    cx = rw / 2;
    fx = low ? FOCAL / 2 : FOCAL;
    for (i = 0; i < rw; i++)
        colang[i] = atan((i + 0.5f - cx) / fx);
}
