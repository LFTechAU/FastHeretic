/* Lytelfort engine: the timer. The PIT runs at 140 Hz (the music's rate);
   the game ticks at 35 Hz, one in four. The BIOS clock is still called
   18.2 times a second so DOS keeps the right time. */
#include <dos.h>
#include <i86.h>
#include <conio.h>
#include "lf.h"

#define PITHZ 1193182
#define RATE 140
#define DIVISOR (PITHZ / RATE)

volatile u32 ticcount;
static void (__interrupt __far *oldtimer)();
static u32 biosacc;
static int installed;

static void __interrupt __far timer_isr(void)
{
    ticcount++;
    m_tick();
    biosacc += DIVISOR;
    if (biosacc >= 0x10000) {
        biosacc -= 0x10000;
        _chain_intr(oldtimer);
    }
    outp(0x20, 0x20);
}

static void set_rate(unsigned d)
{
    _disable();
    outp(0x43, 0x36);
    outp(0x40, d & 0xff);
    outp(0x40, d >> 8);
    _enable();
}

void t_init(void)
{
    oldtimer = _dos_getvect(8);
    _dos_setvect(8, timer_isr);
    set_rate(DIVISOR);
    installed = 1;
}

void t_shutdown(void)
{
    if (!installed)
        return;
    set_rate(0);
    _dos_setvect(8, oldtimer);
    installed = 0;
}
