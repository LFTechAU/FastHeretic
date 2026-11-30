/* Lytelfort engine: keyboard (own IRQ 1 handler) and mouse (INT 33h) */
#include <string.h>
#include <dos.h>
#include <i86.h>
#include <conio.h>
#include "lf.h"

volatile u8 keydown[256];
volatile int lastkey;
static void (__interrupt __far *oldkbd)();
static int extended, installed, mouse;

static void __interrupt __far kbd_isr(void)
{
    int c = inp(0x60);
    if (c == 0xe0)
        extended = 1;
    else {
        int k = (c & 0x7f) | (extended ? 0x80 : 0);
        if (c & 0x80)
            keydown[k] = 0;
        else {
            keydown[k] = 1;
            lastkey = k;
        }
        extended = 0;
    }
    outp(0x20, 0x20);
}

void i_init(void)
{
    union REGS r;
    memset((void *)keydown, 0, sizeof(keydown));
    oldkbd = _dos_getvect(9);
    _dos_setvect(9, kbd_isr);
    installed = 1;
    memset(&r, 0, sizeof(r));
    r.w.ax = 0;
    int386(0x33, &r, &r);
    mouse = r.w.ax == 0xffff;
}

void i_shutdown(void)
{
    if (installed)
        _dos_setvect(9, oldkbd);
    installed = 0;
}

/* mouse movement since the last call; returns the buttons */
int i_mouse(int *dx, int *dy)
{
    union REGS r;
    *dx = *dy = 0;
    if (!mouse)
        return 0;
    memset(&r, 0, sizeof(r));
    r.w.ax = 0x0b;
    int386(0x33, &r, &r);
    *dx = (short)r.w.cx;
    *dy = (short)r.w.dx;
    r.w.ax = 0x03;
    int386(0x33, &r, &r);
    return r.w.bx;
}
