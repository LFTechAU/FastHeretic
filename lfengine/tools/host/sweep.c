/* random views over every map: counts pixels the renderer never wrote (holes) */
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
    int m, i, k, worst = 0;
    lfd_open(argv[1]); tex_init(); r_init(); screen = buf;
    srand(1);
    for (m = 1; m <= 6; m++) {
        int bad = 0, holes = 0;
        g_startmap(m, 0);
        for (i = 0; i < 400; i++) {
            view_t v; int s = rand() % numsectors; sector_t *sc = &sectors[s];
            float x = 0, y = 0, wsum = 0;
            for (k = 0; k < sc->numwalls; k++) { float w = (rand() % 100 + 1); x += walls[sc->firstwall + k].x * w; y += walls[sc->firstwall + k].y * w; wsum += w; }
            x /= wsum; y /= wsum;
            v.x = x; v.y = y; v.sector = s;
            v.z = floorz(sc, x, y) + 48; if (v.z > ceilz(sc, x, y) - 4) v.z = (floorz(sc, x, y) + ceilz(sc, x, y)) / 2;
            if (ceilz(sc, x, y) - floorz(sc, x, y) < 8) continue;
            v.angle = (rand() % 6283) / 1000.0f; v.pitch = (rand() % 81) - 40;
            memset(buf, 254, sizeof(buf));
            r_render(&v);
            {
                int c = 0; for (k = 0; k < SCREENW * SCREENH; k++) if (buf[k] == 254) c++;
                if (c > 0) { bad++; holes += c; if (c > worst) { FILE *f; worst = c; f = fopen("/tmp/claude-0/worst.ppm", "wb"); fprintf(f, "P6 320 200 255\n"); for (k = 0; k < 64000; k++) { if (buf[k] == 254) fwrite("\xff\0\xff", 1, 3, f); else fwrite(palette + buf[k] * 3, 1, 3, f); } fclose(f); fprintf(stderr, "map %d worst %d px at %.0f,%.0f ang %.2f sec %d\n", m, c, x, y, v.angle, s); } }
            }
        }
        printf("MAP%02d: %d of 400 views with unwritten pixels (%d px)\n", m, bad, holes);
    }
    return 0;
}
