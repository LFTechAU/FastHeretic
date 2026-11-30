"""Doom-style tunes for Lytelfort (all original): heavy FM guitar riffs,
synth bass and kit, written as MUS for the DMX-style OPL2 player.

Riffs are written on a sixteenth-note grid as strings of tokens:
    a number  = semitones above the riff's root (a new note)
    '-'       = hold the previous note
    '.'       = silence
    '+N'      = add a fifth (power chord) to note N: e.g. '+0'
Voices are tight on an OPL2 (nine, and most GENMIDI instruments use two),
so drums are kept short and guitars play single notes or root + fifth."""
import os, sys
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(__file__), '..', '..', 'hollow', 'wad')))
from lib.mus import Song      # noqa: E402

GUIT, OVERDRIVE, CLEAN = 30, 29, 27
SBASS, PBASS = 38, 34
SAW, SQUARE, BRASS = 81, 80, 62
PAD, SWEEP, CHOIRPAD = 89, 95, 91
BELL, TIMP, STRINGS = 14, 47, 48
KICK, SNARE, HAT, OHAT, CRASH, RIDE, LTOM, MTOM = 36, 38, 42, 46, 49, 51, 45, 47
DR = 15


def riff(s, ch, beat, pattern, root, vel=110, step=0.25, chord_vel=None):
    """play a token riff from `beat`; returns the beat after it"""
    toks = pattern.split()
    i = 0
    while i < len(toks):
        t = toks[i]
        if t in ('-', '.'):
            i += 1
            continue
        fifth = t.startswith('+')
        n = int(t.lstrip('+'))
        j = i + 1
        while j < len(toks) and toks[j] == '-':
            j += 1
        length = (j - i) * step
        s.note(ch, beat + i * step, length * 0.95, root + n, vel)
        if fifth:
            s.note(ch, beat + i * step, length * 0.95, root + n + 7, chord_vel or vel - 10)
        i = j
    return beat + len(toks) * step


def drums(s, beat, pattern, step=0.25, vel=115):
    """pattern: list of strings, one per instrument, 'x' = hit, 'X' = accent"""
    for inst, line in pattern:
        for i, c in enumerate(line.replace(' ', '')):
            if c in 'xX':
                s.note(DR, beat + i * step, step * 0.9, inst, vel if c == 'X' else vel - 25)
    return beat + len(pattern[0][1].replace(' ', '')) * step


ROCK = [(KICK, 'X...x...X.x.....'), (SNARE, '....X.......X...'), (HAT, 'x.x.x.x.x.x.x.x.')]
ROCK2 = [(KICK, 'X.x.x...X.x.x.x.'), (SNARE, '....X.......X..x'), (HAT, 'x.x.x.x.x.x.x.x.')]
HALF = [(KICK, 'X.....x.X.......'), (SNARE, '........X.......'), (HAT, 'x...x...x...x...')]
GALLOP = [(KICK, 'X.xxX.xxX.xxX.xx'), (SNARE, '....X.......X...'), (HAT, 'x...x...x...x...')]
FILL = [(KICK, 'X...............'), (SNARE, '....x.x.xxxxXXXX'), (CRASH, '................')]


def crash(s, beat, vel=110):
    s.note(DR, beat, 0.5, CRASH, vel)


def solo(s, ch, beat, bars, scale, seed, vel=100):
    """a deterministic improvised-sounding line: eighths and quarters that
    walk up and down a scale, landing on the root at the end of each 2 bars"""
    import random
    r = random.Random(seed)
    i = len(scale) // 2
    b = beat
    end = beat + bars * 4
    while b < end - 0.01:
        l = r.choice((0.5, 0.5, 0.5, 1, 0.25, 0.25)) if (end - b) > 1 else end - b
        if l == 0.25:
            for _ in range(2):
                i = max(0, min(len(scale) - 1, i + r.choice((-1, 1))))
                s.note(ch, b, 0.24, scale[i], vel)
                b += 0.25
            continue
        i = max(0, min(len(scale) - 1, i + r.choice((-2, -1, -1, 1, 1, 2))))
        if int(b - beat) % 8 >= 7:
            i = scale.index(scale[0] + 12) if scale[0] + 12 in scale else 0
        s.note(ch, b, l * 0.95, scale[i], vel)
        b += l
    return end


# ------------------------------------------------------------------ tunes
def iron_gate():
    """'Iron at the Gate': E minor, 152 bpm, chugging riff and a saw lead"""
    s = Song(152)
    for ch, p, v in ((0, GUIT, 112), (1, SBASS, 120), (2, SAW, 96), (3, GUIT, 100)):
        s.program(ch, p)
        s.volume(ch, v)
    E = 40
    A1 = '0 0 . 0 0 0 3 . 0 0 . 0 +5 - +6 -'
    A2 = '0 0 . 0 0 0 3 . 0 0 . 0 +10 - +9 -'
    B = '+8 - - - - - . +8 +10 - - - - - . +10 +12 - - - - - - - +7 - - - +3 - +5 -'
    lead = [(0, 1.5, 76), (1.5, 0.5, 74), (2, 1, 71), (3, 1, 74), (4, 2, 76), (6, 1, 79), (7, 1, 78),
            (8, 1.5, 76), (9.5, 0.5, 74), (10, 1, 71), (11, 1, 69), (12, 3, 71), (15, 1, 67)]
    b = 0.0
    crash(s, b)
    for rep in range(2):                    # intro: riff alone, then with the band
        for r in (A1, A2):
            if rep:
                drums(s, b, ROCK)
            riff(s, 1, b, r.replace('+', ''), E - 12, 120)
            b = riff(s, 0, b, r, E)
    for section in range(2):
        crash(s, b)
        for k in range(4):                  # verse with the lead on top
            r = (A1, A2)[k % 2]
            drums(s, b, ROCK2 if k % 2 else ROCK)
            riff(s, 1, b, r.replace('+', ''), E - 12, 120)
            if section == 1 or k >= 2:
                for t, l, n in lead[:7] if k % 2 == 0 else lead[7:]:
                    s.note(2, b + t - (0 if k % 2 == 0 else 8), l, n, 100)
            b = riff(s, 0, b, r, E)
        crash(s, b)
        for k in range(2):                  # bridge: big held chords, half time
            drums(s, b, HALF)
            drums(s, b + 4, HALF if k == 0 else FILL)
            riff(s, 1, b, B.replace('+', ''), E - 12, 120)
            riff(s, 3, b, B.replace('+', ''), E + 12, 80)
            b = riff(s, 0, b, B, E - 4 + 4)
        if True:
            # solo over the riff
            crash(s, b)
            pent = [64, 67, 69, 71, 74, 76, 79, 81, 83, 86, 88]
            solo(s, 2, b, 8, pent, 7 + section)
            for k in range(8):
                r = (A1, A2)[k % 2]
                drums(s, b, ROCK2 if k < 7 else FILL)
                riff(s, 1, b, r.replace('+', ''), E - 12, 120)
                b = riff(s, 0, b, r, E)
    crash(s, b)
    s.note(0, b, 4, E, 120)
    s.note(0, b, 4, E + 7, 110)
    s.note(1, b, 4, E - 12, 120)
    return s.mus(b + 4)


def barrow_stomp():
    """'Barrow Stomp': D, 108 bpm, swaggering half-time riff with a flat fifth"""
    s = Song(108)
    for ch, p, v in ((0, OVERDRIVE, 112), (1, PBASS, 118), (2, SQUARE, 90), (3, BRASS, 80)):
        s.program(ch, p)
        s.volume(ch, v)
    D = 38
    R1 = '0 - . 0 3 - . 0 6 - 5 - 3 - 0 -'
    R2 = '0 - . 0 3 - . 0 7 - 6 - 5 . 3 .'
    R3 = '+5 - - - . 5 3 - +0 - - - . . . .'
    STOMP = [(KICK, 'X..x..X.X..x....'), (SNARE, '....X.......X...'), (HAT, 'x.xxx.xxx.xxx.xx')]
    b = 0.0
    for part in range(5):
        crash(s, b)
        if part == 3:
            solo(s, 2, b, 8, [62, 65, 67, 68, 69, 72, 74, 77, 79, 80, 81], 3, 95)
        for r in (R1, R2, R1, R3) * (2 if part == 3 else 1):
            drums(s, b, STOMP if part else HALF)
            riff(s, 1, b, r.replace('+', ''), D - 12, 118)
            if part in (2, 4):
                riff(s, 2, b, r.replace('+', ''), D + 24, 80)
            b = riff(s, 0, b, r, D)
        if part == 1:
            # break: brass stabs over the kit
            for k in range(2):
                drums(s, b, STOMP if k == 0 else FILL)
                for t, n in ((0, 62), (1.5, 65), (2.5, 68), (3, 67)):
                    s.note(3, b + t, 0.5, n, 105)
                    s.note(1, b + t, 0.5, n - 24, 110)
                b += 4
    crash(s, b)
    s.note(0, b, 4, D, 120)
    s.note(0, b, 4, D + 7, 110)
    s.note(1, b, 4, D - 12, 120)
    return s.mus(b + 4)


def under_the_hill():
    """'Under the Hill': dark ambient, C, 66 bpm, drones, bells and far-off thuds"""
    s = Song(66)
    for ch, p, v in ((0, PAD, 90), (1, SBASS, 110), (2, BELL, 80), (3, SWEEP, 70), (4, TIMP, 110)):
        s.program(ch, p)
        s.volume(ch, v)
    C = 36
    chords = [(0, 7, 15), (1, 8, 13), (0, 6, 15), (-2, 5, 12)]     # Cm  Db  C(b5)  Bb
    bell = [79, 78, 75, None, 79, 80, 78, None]
    b = 0
    for bar in range(24):
        ch = chords[(bar // 2) % 4]
        if bar % 2 == 0:
            for n in ch:
                s.note(0, b, 7.9, C + 24 + n, 70)
            s.note(1, b, 7.9, C + ch[0], 100)
        if bar >= 4 and bar % 4 == 1 and bell[(bar // 4) % 8]:
            s.note(2, b + 1, 3, bell[(bar // 4) % 8] - 12, 75)
        if bar >= 8 and bar % 8 == 4:
            s.note(3, b, 8, C + 36 + ch[1], 60)
        if bar % 4 == 3:
            s.note(4, b + 2, 1, C, 110)
            s.note(4, b + 3.5, 0.5, C, 90)
        if bar >= 12 and bar % 2 == 1:
            s.note(DR, b + 3, 0.5, LTOM, 90)
        b += 4
    return s.mus(b)


def ashen_forge():
    """'Ashen Forge': A minor thrash, 172 bpm, galloping riff and a saw solo"""
    s = Song(172)
    for ch, p, v in ((0, GUIT, 114), (1, SBASS, 120), (2, SAW, 100), (3, CHOIRPAD, 70)):
        s.program(ch, p)
        s.volume(ch, v)
    A = 33 + 12
    G1 = '0 . 0 0 0 . 0 0 0 . 0 0 +3 - +5 -'
    G2 = '0 . 0 0 0 . 0 0 0 . 0 0 +8 - +7 -'
    G3 = '+8 . 8 8 8 . 8 8 +7 . 7 7 7 . 7 7'
    G4 = '+5 . 5 5 5 . 5 5 +3 - - - +2 - +1 -'
    lick = [72, 71, 69, 67, 69, 72, 76, 74, 72, 69, 71, 72, 74, 76, 79, 81]
    b = 0.0
    for part in range(4):
        crash(s, b)
        if part == 3:
            solo(s, 2, b, 8, [69, 72, 74, 75, 76, 79, 81, 84, 86, 87, 88], 11, 100)
        for k, r in enumerate((G1, G2, G1, G2, G3, G4, G3, G4)):
            drums(s, b, GALLOP if part else ROCK2)
            riff(s, 1, b, r.replace('+', ''), A - 12, 120)
            if part in (1,) and k >= 4:
                for i in range(8):
                    s.note(2, b + i * 0.5, 0.45, lick[(i + k * 8) % 16], 100)
            if part == 2 and k in (4, 6):
                s.note(3, b, 7.5, A + 24 + (8 if k == 4 else 5), 70)
            b = riff(s, 0, b, r, A)
    for k in range(2):
        drums(s, b, FILL)
        riff(s, 1, b, '0 - - - . . . . 0 - - - 0 . 0 .', A - 12, 120)
        b = riff(s, 0, b, '+0 - - - . . . . +0 - - - +0 . +0 .', A)
    crash(s, b)
    s.note(0, b, 4, A, 120)
    s.note(0, b, 4, A + 7, 110)
    s.note(1, b, 4, A - 12, 120)
    return s.mus(b + 4)


def waystone():
    """'The Waystone': brooding home-base tune, A minor, 84 bpm, clean guitar
    arpeggios under distorted swells"""
    s = Song(84)
    for ch, p, v in ((0, CLEAN, 100), (1, PBASS, 105), (2, GUIT, 90), (3, STRINGS, 70)):
        s.program(ch, p)
        s.volume(ch, v)
    prog = [(45, (0, 7, 12, 15)), (41, (0, 7, 12, 16)), (38, (0, 7, 12, 15)), (40, (0, 7, 11, 14))]
    b = 0
    for bar in range(24):
        root, ch = prog[bar % 4]
        for i, k in enumerate((0, 1, 2, 3, 2, 1, 2, 3)):
            s.note(0, b + i * 0.5, 0.5, root + 12 + ch[k], 90)
        s.note(1, b, 2, root - 12, 105)
        s.note(1, b + 2.5, 1.5, root - 12 + (7 if bar % 2 else 12), 95)
        if bar >= 8 and bar % 4 in (0, 2):
            s.note(2, b, 3.9, root, 95)
            s.note(2, b, 3.9, root + 7, 85)
        if bar >= 4:
            s.note(3, b, 3.9, root + 24 + ch[2] - 12, 60)
            drums(s, b, [(KICK, 'X.......x.x.....'), (SNARE, '........X.......'), (RIDE, 'x...x...x...x...')], vel=95)
        b += 4
    return s.mus(b)


TUNES = [  # (lump, function, title)
    ('LFWAYST', waystone, 'The Waystone'),
    ('LFIRON', iron_gate, 'Iron at the Gate'),
    ('LFSTOMP', barrow_stomp, 'Barrow Stomp'),
    ('LFHILL', under_the_hill, 'Under the Hill'),
    ('LFFORGE', ashen_forge, 'Ashen Forge'),
]
