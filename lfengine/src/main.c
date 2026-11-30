/* Lytelfort engine: start-up, the main loop, the command line.

   LFENGINE [-map N] [-pos X,Y,ANGLE] [-nomusic] [-script FILE] [-shot TIC] [-quit TIC] [-bench]

   Keys: arrows / WASD move and turn, Alt or , . strafe, Shift run,
   Space or E use (doors), mouse turns (and looks with the right button),
   PgUp/PgDn look up/down, End centres the view, 1-6 jump to a map,
   F1 shows the help, F4 switches high/low detail, F5 the speed counter, F9 music on/off, F11 noclip,
   F12 screenshot, Esc quits. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <signal.h>
#include "lf.h"

void tex_init(void);

int startx_set;
float startx, starty, startang;

static int shutdown_done;
static void shutdown(void)
{
    if (shutdown_done)
        return;
    shutdown_done = 1;
    m_shutdown();
    t_shutdown();
    i_shutdown();
    v_shutdown();
}

void error(const char *fmt, ...)
{
    va_list ap;
    shutdown();
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
    printf("\n");
    exit(1);
}

static void sig(int s)
{
    error("Lytelfort engine stopped (signal %d)", s);
}

static int argc_;
static char **argv_;
static int parm(const char *name)
{
    int i;
    for (i = 1; i < argc_; i++)
        if (!stricmp(argv_[i], name))
            return i;
    return 0;
}

/* ---------------------------------------------------------------- scripts
   For tests without a keyboard: lines "FIRST LAST KEYS" hold keys down from
   tic FIRST to LAST. Keys: f b (forward/back) l r (strafe) L R (turn)
   u (use) U D (look) R+ run is 'x'. */
typedef struct { int a, b; char k[16]; } scriptline_t;
static scriptline_t script[256];
static int numscript;

static void load_script(const char *fn)
{
    FILE *f = fopen(fn, "r");
    char line[128];
    if (!f)
        error("Can't open script %s", fn);
    while (fgets(line, sizeof(line), f) && numscript < 256) {
        scriptline_t *s = &script[numscript];
        s->k[0] = 0;
        if (sscanf(line, "%d %d %15s", &s->a, &s->b, s->k) >= 2)
            numscript++;
    }
    fclose(f);
}

static void script_cmd(ticcmd_t *c, int tic)
{
    int i;
    for (i = 0; i < numscript; i++) {
        const char *k;
        if (tic < script[i].a || tic > script[i].b)
            continue;
        for (k = script[i].k; *k; k++)
            switch (*k) {
            case 'f': c->forward = 1; break;
            case 'b': c->forward = -1; break;
            case 'l': c->side = -1; break;
            case 'r': c->side = 1; break;
            case 'L': c->turn = 1; break;
            case 'R': c->turn = -1; break;
            case 'u': c->use = 1; break;
            case 'U': c->lookup = 1; break;
            case 'D': c->lookdown = 1; break;
            case 'x': c->run = 1; break;
            }
    }
}

/* ---------------------------------------------------------------- input */
/* a key on either the grey block or the keypad (E0-prefixed or not) */
#define KEY(c) (keydown[(c) & 0x7f] || keydown[(c) | 0x80])

static void build_cmd(ticcmd_t *c, int mdx, int mdy, int buttons)
{
    int strafe = KEY(KEY_ALT);
    memset(c, 0, sizeof(*c));
    c->run = keydown[KEY_LSHIFT] || keydown[KEY_RSHIFT];
    if (KEY(KEY_UP) || keydown[0x11]) c->forward++;          /* W */
    if (KEY(KEY_DOWN) || keydown[0x1f]) c->forward--;        /* S */
    if (keydown[0x1e] || keydown[0x33]) c->side--;           /* A , */
    if (keydown[0x20] || keydown[0x34]) c->side++;           /* D . */
    if (KEY(KEY_LEFT)) { if (strafe) c->side--; else c->turn++; }
    if (KEY(KEY_RIGHT)) { if (strafe) c->side++; else c->turn--; }
    c->use = keydown[KEY_SPACE] || keydown[0x12] || (buttons & 4);   /* E */
    c->lookup = KEY(KEY_PGUP);
    c->lookdown = KEY(KEY_PGDN);
    c->center = KEY(KEY_END);
    c->mousex = mdx;
    if (buttons & 2)
        c->mousey = -mdy;               /* right button held: mouse look */
    if (buttons & 1)
        c->forward = 1;                 /* left button walks */
}

static const char *help[] = {
    "LYTELFORT ENGINE PROTOTYPE",
    "",
    "ARROWS/WASD  MOVE AND TURN",
    "ALT , .      STRAFE",
    "SHIFT        RUN",
    "SPACE / E    OPEN DOORS",
    "MOUSE        TURN (RIGHT BTN: LOOK)",
    "PGUP PGDN    LOOK UP / DOWN",
    "1-6          GO TO MAP 1-6",
    "F4 DETAIL F5 SPEED  F9 MUSIC",
    "F10 NEXT SONG",
    "F11 NOCLIP",
    "F12 SCREENSHOT      ESC QUIT",
    NULL
};

int main(int argc, char **argv)
{
    int map = 1, p, shot = -1, quit = -1, showfps = 0, showhelp = 0;
    int music = 1, frames = 0, bench = 0, scripted = 0, shotnum = 0;
    u32 lasttic, fpsstart, fpsframes = 0, benchstart;
    int fps10 = 0;
    view_t view;
    const char *datafile = "LYTEL.LFD";

    argc_ = argc; argv_ = argv;
    if ((p = parm("-data")) && p + 1 < argc) datafile = argv[p + 1];
    if ((p = parm("-map")) && p + 1 < argc) map = atoi(argv[p + 1]);
    if ((p = parm("-pos")) && p + 1 < argc &&
        sscanf(argv[p + 1], "%f,%f,%f", &startx, &starty, &startang) == 3)
        startx_set = 1;
    if ((p = parm("-shot")) && p + 1 < argc) shot = atoi(argv[p + 1]);
    if ((p = parm("-quit")) && p + 1 < argc) quit = atoi(argv[p + 1]);
    if ((p = parm("-script")) && p + 1 < argc) { load_script(argv[p + 1]); scripted = 1; }
    if (parm("-nomusic")) music = 0;
    if (parm("-low")) r_lowdetail = 1;
    if ((p = parm("-rdebug")) && p + 1 < argc) { extern int r_debug; r_debug = atoi(argv[p + 1]); }
    if (parm("-bench")) { bench = 1; showfps = 1; }

    printf("Lytelfort engine prototype - LFTech\n");
    lfd_open(datafile);
    tex_init();
    r_init();
    if (music)
        m_init();
    printf("Music: %s\n", m_present ? "OPL2 FM (GENMIDI)" : "none");
    signal(SIGSEGV, sig);
    signal(SIGFPE, sig);
    signal(SIGILL, sig);
    signal(SIGINT, sig);
    atexit(shutdown);
    t_init();
    i_init();
    v_init();
    v_setpalette(palette);
    g_startmap(map, 0);
    lasttic = ticcount / 4;
    fpsstart = benchstart = ticcount;

    for (;;) {
        u32 now;
        int mdx, mdy, buttons;
        ticcmd_t cmd;
        /* run the game at 35 Hz; when scripted or benchmarking, one tic per frame */
        now = ticcount / 4;
        if (scripted || bench)
            now = lasttic + 1;
        buttons = i_mouse(&mdx, &mdy);
        while (lasttic < now) {
            build_cmd(&cmd, mdx, mdy, buttons);
            mdx = mdy = 0;
            if (scripted)
                script_cmd(&cmd, gametic);
            if (bench) {
                memset(&cmd, 0, sizeof(cmd));
                cmd.turn = 1;
            }
            g_ticker(&cmd);
            lasttic++;
        }
        if (lastkey) {
            int k = lastkey;
            lastkey = 0;
            if (k == KEY_ESC)
                break;
            if (k >= 2 && k <= 7)          /* 1..6 */
                g_startmap(k - 1, 0);
            if (k == KEY_F1) showhelp ^= 1;
            if (k == KEY_F1 + 4) showfps ^= 1;
            if (k == KEY_F1 + 3) {                 /* F4 */
                r_setdetail(!r_lowdetail);
                strcpy(message, r_lowdetail ? "LOW DETAIL" : "HIGH DETAIL");
                messagetics = 70;
            }
            if (k == KEY_F1 + 8) {
                music ^= 1;
                if (music && !m_present) m_init();
                if (music) {
                    char mus[9];
                    memcpy(mus, maphdr->music, 8);
                    mus[8] = 0;
                    m_play(mus, 1);
                } else
                    m_stop();
            }
            if (k == 68) {                 /* F10: next song (jukebox) */
                u32 size;
                char *songs = lfd_find("SONGS", &size);
                static int song = -1;
                if (songs && size >= 32) {
                    char name[9];
                    song = (song + 1) % (size / 32);
                    memcpy(name, songs + song * 32, 8);
                    name[8] = 0;
                    if (!m_present) m_init();
                    music = 1;
                    m_play(name, 1);
                    sprintf(message, "MUSIC: %.23s", songs + song * 32 + 8);
                    messagetics = 105;
                }
            }
            if (k == 87) {                 /* F11 */
                noclip ^= 1;
                strcpy(message, noclip ? "NOCLIP ON" : "NOCLIP OFF");
                messagetics = 70;
            }
            if (k == KEY_F12) {
                char fn[16];
                sprintf(fn, "LFSHOT%02d.BMP", shotnum++);
                v_screenshot(fn);
            }
        }
        g_setview(&view);
        r_render(&view);
        if (messagetics)
            v_text(4, 4, message, 255 - 0);
        if (showfps) {
            char buf[48];
            sprintf(buf, "%d.%d FPS  %d SECT", fps10 / 10, fps10 % 10, r_sectorsdrawn);
            v_text(SCREENW - 8 * strlen(buf) - 4, SCREENH - 12, buf, 255);
        }
        if (showhelp) {
            int i;
            for (i = 0; help[i]; i++)
                v_text(16, 24 + i * 10, help[i], 255);
        }
        frames++;
        fpsframes++;
        if (ticcount - fpsstart >= 140) {
            fps10 = fpsframes * 1400 / (ticcount - fpsstart);
            fpsstart = ticcount;
            fpsframes = 0;
        }
        if (shot >= 0 && gametic >= shot) {
            v_screenshot("LFSHOT.BMP");
            shot = -1;
        }
        v_present();
        if (quit >= 0 && gametic >= quit)
            break;
    }
    {
        FILE *f;
        u32 t = ticcount - benchstart;
        shutdown();
        if (bench && (f = fopen("LFBENCH.TXT", "w"))) {
            fprintf(f, "%d frames, %lu ticks at 140 Hz: %.1f fps\n", frames, (unsigned long)t,
                    t ? frames * 140.0 / t : 0.0);
            fclose(f);
        }
        printf("Lytelfort engine prototype: %d frames\n", frames);
    }
    return 0;
}
