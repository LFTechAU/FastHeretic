/* Lytelfort engine: VGA mode 13h, palette, text, screenshots */
#include <stdio.h>
#include <string.h>
#include <i86.h>
#include <conio.h>
#include "lf.h"

static u8 backbuffer[SCREENW * SCREENH];
static int active;

void v_init(void)
{
    union REGS r;
    screen = backbuffer;
    memset(&r, 0, sizeof(r));
    r.w.ax = 0x13;
    int386(0x10, &r, &r);
    active = 1;
}

void v_shutdown(void)
{
    union REGS r;
    if (!active)
        return;
    memset(&r, 0, sizeof(r));
    r.w.ax = 0x03;
    int386(0x10, &r, &r);
    active = 0;
}

void v_setpalette(const u8 *p)
{
    int i;
    outp(0x3c8, 0);
    for (i = 0; i < 768; i++)
        outp(0x3c9, p[i] >> 2);
}

void v_present(void)
{
    memcpy((void *)0xa0000, backbuffer, SCREENW * SCREENH);
}

/* text in the BIOS's own 8x8 font (F000:FA6E) */
void v_text(int x, int y, const char *s, int color)
{
    const u8 *font = (const u8 *)0xffa6e;
    for (; *s; s++, x += 8) {
        int r, c;
        const u8 *g;
        if (x + 8 > SCREENW)
            break;
        if ((u8)*s < 128) {
            g = font + (u8)*s * 8;
            for (r = 0; r < 8 && y + r < SCREENH; r++)
                for (c = 0; c < 8; c++)
                    if (g[r] & (0x80 >> c)) {
                        screen[(y + r) * SCREENW + x + c] = color;
                        if (y + r + 1 < SCREENH && x + c + 1 < SCREENW &&
                            !(r + 1 < 8 && c + 1 < 8 && (g[r + 1] & (0x80 >> (c + 1)))))
                            screen[(y + r + 1) * SCREENW + x + c + 1] = 0;   /* drop shadow */
                    }
        }
    }
}

/* 8-bit BMP of the back buffer */
void v_screenshot(const char *name)
{
    FILE *f = fopen(name, "wb");
    u32 hdr[13];
    int i, y;
    if (!f)
        return;
    fwrite("BM", 1, 2, f);
    hdr[0] = 54 + 1024 + SCREENW * SCREENH;
    hdr[1] = 0;
    hdr[2] = 54 + 1024;
    hdr[3] = 40;
    hdr[4] = SCREENW;
    hdr[5] = SCREENH;
    hdr[6] = 1 | (8 << 16);
    hdr[7] = 0;
    hdr[8] = SCREENW * SCREENH;
    hdr[9] = hdr[10] = 2835;
    hdr[11] = hdr[12] = 256;
    fwrite(hdr, 4, 13, f);
    for (i = 0; i < 256; i++) {
        u8 q[4];
        q[0] = palette[i * 3 + 2]; q[1] = palette[i * 3 + 1]; q[2] = palette[i * 3]; q[3] = 0;
        fwrite(q, 1, 4, f);
    }
    for (y = SCREENH - 1; y >= 0; y--)
        fwrite(screen + y * SCREENW, 1, SCREENW, f);
    fclose(f);
}
