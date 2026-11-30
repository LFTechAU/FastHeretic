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
    view_t v; int i;
    lfd_open(argv[1]); tex_init(); r_init(); screen = buf;
    g_startmap(atoi(argv[2]), 0);
    { extern int r_debug; r_debug = argc > 3 ? atoi(argv[3]) : 0; }
    for (i = 0; i < 2000; i++) { g_setview(&v); v.angle = i * 0.05f; r_render(&v); }
    return 0;
}
