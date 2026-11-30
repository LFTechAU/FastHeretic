#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include "lf.h"
void tex_init(void);
int startx_set; float startx, starty, startang;
void error(const char *fmt, ...) { va_list ap; va_start(ap, fmt); vfprintf(stderr, fmt, ap); va_end(ap); exit(1); }
void m_play(const char *n, int l) { (void)n; (void)l; }
volatile u32 ticcount;
static u8 buf[SCREENW * SCREENH];
int main(int argc, char **argv)
{
    view_t v; int k; sector_t *s;
    lfd_open(argv[1]); tex_init(); r_init(); screen = buf;
    g_startmap(atoi(argv[2]), 0);
    v.x = atof(argv[3]); v.y = atof(argv[4]); v.sector = atoi(argv[5]); v.angle = atof(argv[6]); v.pitch = atof(argv[7]);
    s = &sectors[v.sector];
    v.z = floorz(s, v.x, v.y) + 48;
    printf("sector %d floor %.1f ceil %.1f inside %d flags %d ftex %d ctex %d\n", v.sector, floorz(s, v.x, v.y), ceilz(s, v.x, v.y), inside(v.sector, v.x, v.y), s->flags, s->ftex, s->ctex);
    for (k = 0; k < s->numwalls; k++) { wall_t *w = &walls[s->firstwall + k]; printf("  %.1f,%.1f next %d\n", w->x, w->y, w->next); }
    memset(buf, 254, sizeof(buf));
    r_render(&v);
    { int c = 0; for (k = 0; k < 64000; k++) c += buf[k] == 254; printf("unwritten %d drawn %d\n", c, r_sectorsdrawn); }
    { FILE *f = fopen("/tmp/claude-0/one.ppm", "wb"); fprintf(f, "P6 320 200 255\n"); for (k = 0; k < 64000; k++) { if (buf[k] == 254) fwrite("\xff\0\xff", 1, 3, f); else fwrite(palette + buf[k] * 3, 1, 3, f); } fclose(f); }
    return 0;
}
