/* Lytelfort engine: shared declarations */
#ifndef LF_H
#define LF_H

#include <stddef.h>

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef signed short s16;
typedef int fixed;            /* 16.16 */

#define SCREENW 320
#define SCREENH 200
#define TICRATE 35

/* float -> nearest int without the C library's slow truncation call */
#ifdef __WATCOMC__
int fround(float f);
#pragma aux fround = \
    "sub esp, 4" \
    "fistp dword ptr [esp]" \
    "pop eax" \
    parm [8087] value [eax] modify exact [eax 8087];
#else
#include <math.h>
#define fround(f) ((int)lrintf(f))
#endif

/* ---------------------------------------------------------------- data file */
void *lfd_find(const char *name, u32 *size);     /* NULL if missing */
void lfd_open(const char *path);

/* ---------------------------------------------------------------- textures */
typedef struct {
    char name[8];
    u16 w, h;
    u8 lw, lh, flags, pad;
    u32 offset;
} lftexhdr_t;
#define TF_FLAT 1
#define TF_SKY 2

typedef struct {
    u8 *pix;          /* walls: column major; flats: row major */
    int w, h, wmask, hmask, lw, lh, flags;
} texture_t;
extern texture_t *textures;     /* [0] = none */
extern int numtextures;
extern int texframe[];          /* texture id -> id to draw this tic (animations) */
extern u8 *colormaps;           /* 34 x 256, 0 = brightest */
extern u8 palette[768];
extern int skytex;

/* ---------------------------------------------------------------- map */
typedef struct {
    float fa, fb, fc;           /* floor:   z = fa*x + fb*y + fc */
    float ca, cb, cc;           /* ceiling: z = ca*x + cb*y + cc */
    u16 firstwall, numwalls;
    u16 ftex, ctex;
    u8 light, flags;
    u16 tag, group, special;
} sector_t;                     /* 40 bytes, as in the file */
#define SF_SKY 1

typedef struct {
    float x, y;                 /* start; the end is the next wall's start */
    s16 next;                   /* sector on the other side, -1 = solid */
    u16 mid, upper, lower;
    float u0;                   /* texture u at the start */
    s16 yoff;
    u16 flags;
    u8 special, args[5];
    u8 pad[2];
} wall_t;                       /* 32 bytes */
#define WF_PEGTOP 1
#define WF_PEGBOTTOM 2
#define WF_USE 4
#define WF_CROSS 8
#define WF_REPEAT 16
#define WF_BLOCK 32

typedef struct {
    float x, y, z;
    u16 angle, type, flags;
    u8 special, args[5];
} mapthing_t;

typedef struct {
    char title[32];
    char music[8];
    u16 numsectors, numwalls, numthings, numgroups;
} maphdr_t;

/* per-wall values worked out at load time */
typedef struct {
    float dx, dy, len;          /* direction to the end point, length */
    float nx, ny;               /* unit normal pointing into the sector */
    int shade;                  /* light tweak: walls along x are lighter */
} wallx_t;

extern sector_t *sectors;
extern wall_t *walls;
extern wallx_t *wallx;
extern mapthing_t *things;
extern maphdr_t *maphdr;
extern int numsectors, numwalls, numthings;
extern int curmap;

extern u16 *wsec;               /* wall -> sector */
extern int *wnext;              /* wall -> index of its end point wall */

void map_load(int num);
float floorz(const sector_t *s, float x, float y);
float ceilz(const sector_t *s, float x, float y);
int inside(int sec, float x, float y);

/* ---------------------------------------------------------------- view */
typedef struct {
    float x, y, z;              /* eye */
    float angle;                /* radians, 0 = east, counter-clockwise */
    float pitch;                /* horizon shift in pixels */
    int sector;
} view_t;
extern u8 *screen;              /* SCREENW x SCREENH back buffer */
void r_init(void);
void r_render(const view_t *v);
extern int r_sectorsdrawn;
extern int r_lowdetail;
void r_setdetail(int low);

/* ---------------------------------------------------------------- game */
typedef struct {
    float x, y, z;              /* feet */
    float mx, my, mz;           /* momentum per tic */
    float angle, pitch;
    float viewh, deltaviewh;    /* smooth view height on steps */
    int sector;
    int onground;
} player_t;
extern player_t player;
extern int gametic;
extern int noclip;
extern char message[64];
extern int messagetics;

typedef struct {
    int forward, side, turn;    /* -1..1 (run doubles) */
    int run, use, mousex, mousey;
    int lookup, lookdown, center;
} ticcmd_t;

void g_init(void);
void g_ticker(const ticcmd_t *cmd);
void g_startmap(int num, int pos);
void g_setview(view_t *v);

/* ---------------------------------------------------------------- system */
void v_init(void);
void v_shutdown(void);
void v_setpalette(const u8 *p);
void v_present(void);
void v_text(int x, int y, const char *s, int color);
void v_screenshot(const char *name);

extern volatile u8 keydown[256];
extern volatile int lastkey;
void i_init(void);
void i_shutdown(void);
int i_mouse(int *dx, int *dy);

extern volatile u32 ticcount;    /* 140 Hz */
void t_init(void);
void t_shutdown(void);

void m_init(void);               /* music: detect the OPL chip */
void m_shutdown(void);
void m_play(const char *name, int loop);
void m_stop(void);
void m_volume(int v);            /* 0..127 */
void m_tick(void);               /* called from the timer at 140 Hz */
extern int m_present;

void error(const char *fmt, ...);
void *zalloc(size_t n);

#define KEY_ESC 1
#define KEY_ENTER 28
#define KEY_CTRL 29
#define KEY_LSHIFT 42
#define KEY_RSHIFT 54
#define KEY_ALT 56
#define KEY_SPACE 57
#define KEY_UP (0x80 | 72)
#define KEY_DOWN (0x80 | 80)
#define KEY_LEFT (0x80 | 75)
#define KEY_RIGHT (0x80 | 77)
#define KEY_PGUP (0x80 | 73)
#define KEY_PGDN (0x80 | 81)
#define KEY_HOME (0x80 | 71)
#define KEY_END (0x80 | 79)
#define KEY_F1 59
#define KEY_F12 88

#endif
