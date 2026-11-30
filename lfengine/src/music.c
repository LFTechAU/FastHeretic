/* Lytelfort engine: DMX-style FM music.

   Plays MUS scores (the format the game's composer writes, lib/mus.py) on
   the Sound Blaster's OPL2 chip with a GENMIDI instrument bank (the
   Freedoom bank), the way Doom's DMX sound system did: 140 Hz score ticks,
   nine voices, two-voice instruments with a detuned second voice, the
   General MIDI percussion set on channel 15.

   Runs from the timer interrupt, so this file uses no floating point
   outside m_init (the FPU is not saved across interrupts). */
#include <string.h>
#include <math.h>
#include <conio.h>
#include <i86.h>
#include "lf.h"

int m_present;
int m_steals;            /* notes cut short for lack of voices (for tuning songs) */
static int port = 0x388;

/* ---------------------------------------------------------------- OPL */
static void opl_write(int reg, int val)
{
    int i;
    outp(port, reg);
    for (i = 0; i < 6; i++)
        inp(port);
    outp(port + 1, val);
    for (i = 0; i < 35; i++)
        inp(port);
}

static int opl_detect(void)
{
    int a, b, i;
    opl_write(0x04, 0x60);
    opl_write(0x04, 0x80);
    a = inp(port);
    opl_write(0x02, 0xff);
    opl_write(0x04, 0x21);
    for (i = 0; i < 400; i++)
        inp(port);
    b = inp(port);
    opl_write(0x04, 0x60);
    opl_write(0x04, 0x80);
    return (a & 0xe0) == 0x00 && (b & 0xe0) == 0xc0;
}

/* ---------------------------------------------------------------- GENMIDI */
#pragma pack(push, 1)
typedef struct {
    u8 tremolo, attack, sustain, waveform, scale, level;
} op_t;
typedef struct {
    op_t mod;
    u8 feedback;
    op_t car;
    u8 unused;
    s16 noteoffset;
} voicedef_t;
typedef struct {
    u16 flags;
    u8 finetune, fixednote;
    voicedef_t v[2];
} instr_t;
#pragma pack(pop)
#define GM_FIXED 1
#define GM_DOUBLE 4

static instr_t *bank;               /* 128 melodic + 47 percussion */

/* ---------------------------------------------------------------- tables */
#define FINE 32                     /* pitch steps per semitone */
static u16 freqtab[128 * FINE];     /* block << 10 | fnum */
static u8 atten[128];               /* volume 0..127 -> OPL attenuation steps */

static const u8 opofs[9] = {0, 1, 2, 8, 9, 10, 16, 17, 18};

/* ---------------------------------------------------------------- state */
typedef struct {
    int instr, volume, bend, velocity;
} chan_t;
typedef struct {
    int on, chan, key, note, velocity;
    u32 age;
    const instr_t *in;
    int which;
    int pitch;
} voice_t;
static chan_t chans[16];
static voice_t voices[9];
static u32 agecount;
static int master = 110;

static const u8 *score, *scorestart, *scoreend;
static int playing, looping, waittics;

static void voice_off(int v)
{
    opl_write(0xb0 + v, (voices[v].pitch >> 8) & 0x1f);
    voices[v].on = 0;
}

static void voice_freq(int v, int keyon)
{
    voice_t *p = &voices[v];
    const chan_t *c = &chans[p->chan];
    int i = p->note * FINE + (c->bend - 128) / 2;
    if (p->which)
        i += (p->in->finetune >> 1) - 64;
    if (i < 0) i = 0;
    if (i >= 128 * FINE) i = 128 * FINE - 1;
    p->pitch = freqtab[i];
    opl_write(0xa0 + v, p->pitch & 0xff);
    opl_write(0xb0 + v, (keyon ? 0x20 : 0) | ((p->pitch >> 8) & 0x1f));
}

static void voice_volume(int v)
{
    voice_t *p = &voices[v];
    const voicedef_t *d = &p->in->v[p->which];
    int vol = p->velocity * chans[p->chan].volume / 127 * master / 127;
    int a = atten[vol > 127 ? 127 : vol];
    int lv = (d->car.level & 0x3f) + a;
    if (lv > 63) lv = 63;
    opl_write(0x43 + opofs[v], (d->car.scale & 0xc0) | lv);
    if (d->feedback & 1) {          /* additive: the modulator is heard too */
        lv = (d->mod.level & 0x3f) + a;
        if (lv > 63) lv = 63;
        opl_write(0x40 + opofs[v], (d->mod.scale & 0xc0) | lv);
    }
}

static void voice_instr(int v)
{
    const voicedef_t *d = &voices[v].in->v[voices[v].which];
    int o = opofs[v];
    opl_write(0x40 + o, 0x3f);
    opl_write(0x43 + o, 0x3f);
    opl_write(0x20 + o, d->mod.tremolo);
    opl_write(0x60 + o, d->mod.attack);
    opl_write(0x80 + o, d->mod.sustain);
    opl_write(0xe0 + o, d->mod.waveform);
    opl_write(0x23 + o, d->car.tremolo);
    opl_write(0x63 + o, d->car.attack);
    opl_write(0x83 + o, d->car.sustain);
    opl_write(0xe3 + o, d->car.waveform);
    opl_write(0xc0 + v, d->feedback);
    opl_write(0x40 + o, (d->mod.scale & 0xc0) | (d->mod.level & 0x3f));
}

static int voice_free(void)
{
    int v;
    for (v = 0; v < 9; v++)
        if (!voices[v].on)
            return v;
    return -1;
}

/* all nine busy: take a second (detune) voice if there is one, else the oldest note */
static int voice_alloc(void)
{
    int v, best = -1;
    if ((v = voice_free()) >= 0)
        return v;
    for (v = 0; v < 9; v++)
        if (voices[v].which && (best < 0 || voices[v].age < voices[best].age))
            best = v;
    if (best < 0)
        for (best = 0, v = 1; v < 9; v++)
            if (voices[v].age < voices[best].age)
                best = v;
    voice_off(best);
    m_steals++;
    return best;
}

static void note_on(int ch, int key, int vel)
{
    const instr_t *in;
    int n, k, note;
    if (ch == 15) {
        if (key < 35 || key > 81)
            return;
        in = &bank[128 + key - 35];
    } else
        in = &bank[chans[ch].instr & 127];
    n = in->flags & GM_DOUBLE ? 2 : 1;
    for (k = 0; k < n; k++) {
        /* like DMX: the second voice of a two-voice instrument only sounds
           when a voice is free, it never cuts another note off */
        int v = k ? voice_free() : voice_alloc();
        voice_t *p;
        if (v < 0)
            break;
        p = &voices[v];
        note = in->flags & GM_FIXED ? in->fixednote : key;
        note += in->v[k].noteoffset;
        while (note < 0) note += 12;
        while (note > 127) note -= 12;
        p->on = 1;
        p->chan = ch;
        p->key = key;
        p->note = note;
        p->velocity = vel;
        p->in = in;
        p->which = k;
        p->age = agecount++;
        voice_instr(v);
        voice_volume(v);
        voice_freq(v, 1);
    }
}

static void note_off(int ch, int key)
{
    int v;
    for (v = 0; v < 9; v++)
        if (voices[v].on && voices[v].chan == ch && voices[v].key == key)
            voice_off(v);
}

static void all_off(int ch)
{
    int v;
    for (v = 0; v < 9; v++)
        if (voices[v].on && (ch < 0 || voices[v].chan == ch))
            voice_off(v);
}

static void reset_channels(void)
{
    int c;
    for (c = 0; c < 16; c++) {
        chans[c].instr = 0;
        chans[c].volume = 100;
        chans[c].bend = 128;
        chans[c].velocity = 100;
    }
}

/* ---------------------------------------------------------------- score */
static void score_events(void)
{
    for (;;) {
        int ev, type, ch, last, a, b, v;
        if (score >= scoreend) {
            type = 6;
            last = 0;
        } else {
            ev = *score++;
            type = (ev >> 4) & 7;
            ch = ev & 15;
            last = ev & 0x80;
        }
        switch (type) {
        case 0:                         /* release note */
            note_off(ch, *score++ & 127);
            break;
        case 1:                         /* play note */
            a = *score++;
            if (a & 0x80)
                chans[ch].velocity = *score++ & 127;
            note_on(ch, a & 127, chans[ch].velocity);
            break;
        case 2:                         /* pitch bend */
            chans[ch].bend = *score++;
            for (v = 0; v < 9; v++)
                if (voices[v].on && voices[v].chan == ch)
                    voice_freq(v, 1);
            break;
        case 3:                         /* system event */
            a = *score++;
            if (a == 10 || a == 11)
                all_off(ch);
            else if (a == 14) {
                chans[ch].volume = 100;
                chans[ch].bend = 128;
            }
            break;
        case 4:                         /* controller */
            a = *score++;
            b = *score++ & 127;
            if (a == 0)
                chans[ch].instr = b;
            else if (a == 3) {
                chans[ch].volume = b;
                for (v = 0; v < 9; v++)
                    if (voices[v].on && voices[v].chan == ch)
                        voice_volume(v);
            }
            break;
        case 5:                         /* end of measure */
            break;
        case 6:                         /* end of the score */
            all_off(-1);
            if (!looping) {
                playing = 0;
                return;
            }
            score = scorestart;
            reset_channels();
            waittics = 1;
            return;
        default:
            break;
        }
        if (last) {
            int d = 0;
            do {
                v = *score++;
                d = (d << 7) | (v & 127);
            } while (v & 0x80);
            if (d) {
                waittics = d;
                return;
            }
        }
    }
}

void m_tick(void)
{
    if (!playing)
        return;
    if (--waittics > 0)
        return;
    score_events();
}

/* ---------------------------------------------------------------- API */
void m_init(void)
{
    int i, b;
    u8 *g = lfd_find("GENMIDI", NULL);
    if (!g || memcmp(g, "#OPL_II#", 8))
        return;
    bank = (instr_t *)(g + 8);
    for (i = 0; i < 128 * FINE; i++) {
        /* DMX tunes one octave above General MIDI pitch (the GENMIDI
           banks are made for that: most instruments have -12 offsets) */
        double hz = 440.0 * pow(2.0, ((double)i / FINE - 57.0) / 12.0);
        for (b = 0; b < 8; b++) {
            double f = hz * (double)(1L << (20 - b)) / 49716.0;
            if (f < 1023.5 || b == 7) {
                int fn = (int)(f + 0.5);
                if (fn > 1023) fn = 1023;
                freqtab[i] = (u16)((b << 10) | fn);
                break;
            }
        }
    }
    for (i = 0; i < 128; i++) {
        int a = i ? (int)(-20.0 * log10(i / 127.0) / 0.75 + 0.5) : 63;
        atten[i] = a > 63 ? 63 : a;
    }
    if (!opl_detect())
        return;
    m_present = 1;
    for (i = 1; i < 0xf6; i++)
        opl_write(i, 0);
    opl_write(0x01, 0x20);          /* let the operators pick their waveforms */
    reset_channels();
}

void m_shutdown(void)
{
    m_stop();
}

void m_stop(void)
{
    int i;
    if (!m_present)
        return;
    _disable();
    playing = 0;
    for (i = 0; i < 9; i++)
        voice_off(i);
    _enable();
}

void m_play(const char *name, int loop)
{
    u8 *m = lfd_find(name, NULL);
    m_stop();
    if (!m_present || !m || memcmp(m, "MUS\x1a", 4))
        return;
    _disable();
    scorestart = m + *(u16 *)(m + 6);
    scoreend = scorestart + *(u16 *)(m + 4);
    score = scorestart;
    looping = loop;
    waittics = 1;
    reset_channels();
    playing = 1;
    _enable();
}

void m_volume(int v)
{
    master = v < 0 ? 0 : v > 127 ? 127 : v;
}
