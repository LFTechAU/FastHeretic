/* PC test harness for the Lytelfort engine: renders views to PPM files
   without DOS. host LYTEL.LFD MAP X Y ANG OUT.ppm [script ticks...] */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include "lf.h"
void tex_init(void);
int startx_set; float startx, starty, startang;
void error(const char *fmt, ...) { va_list ap; va_start(ap, fmt); vfprintf(stderr, fmt, ap); va_end(ap); fprintf(stderr, "\n"); exit(1); }
void m_play(const char *n, int l) { (void)n; (void)l; }
volatile u32 ticcount;
static u8 buf[SCREENW * SCREENH];
int main(int argc, char **argv)
{
    view_t v; FILE *f; int i, tics = 0; ticcmd_t c;
    if (argc < 7) return 1;
    lfd_open(argv[1]); tex_init(); r_init(); screen = buf;
    startx = atof(argv[3]); starty = atof(argv[4]); startang = atof(argv[5]); startx_set = argc > 3 && strcmp(argv[3], "-");
    g_startmap(atoi(argv[2]), 0);
    /* optional: "fwd N" style moves: argv[7..] = cmds like f30 L10 u1 */
    for (i = 7; i < argc; i++) {
        int n = atoi(argv[i] + 1), k;
        for (k = 0; k < n; k++) {
            memset(&c, 0, sizeof(c));
            switch (argv[i][0]) {
            case 'f': c.forward = 1; break; case 'b': c.forward = -1; break;
            case 'l': c.side = -1; break; case 'r': c.side = 1; break;
            case 'L': c.turn = 1; break; case 'R': c.turn = -1; break;
            case 'u': c.use = 1; break; case 'w': break; case 'U': c.lookup = 1; break; case 'D': c.lookdown = 1; break;
            }
            c.run = 1;
            g_ticker(&c); tics++;
            if (argv[i][0] == 'u') { memset(&c, 0, sizeof(c)); g_ticker(&c); }
        }
    }
    g_setview(&v);
    memset(buf, 0, sizeof(buf));
    r_render(&v);
    fprintf(stderr, "pos %.1f %.1f z %.1f ang %.1f sector %d drawn %d\n", player.x, player.y, player.z, player.angle * 57.29578f, player.sector, r_sectorsdrawn);
    f = fopen(argv[6], "wb");
    fprintf(f, "P6 %d %d 255\n", SCREENW, SCREENH);
    for (i = 0; i < SCREENW * SCREENH; i++) fwrite(palette + buf[i] * 3, 1, 3, f);
    fclose(f);
    return 0;
}
