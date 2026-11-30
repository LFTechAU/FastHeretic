"""MUS (DMX) music writer and a small composer for original tunes.

Songs are written as lists of note events, then encoded as MUS at 140 Hz.
Channel 15 is percussion (General MIDI channel 10)."""
import struct

TICKS = 140


class Song:
    def __init__(self, bpm=72):
        self.bpm = bpm
        self.ev = []        # (tick, order, channel, kind, a, b)
        self.instr = {}

    def tick(self, beat):
        return int(round(beat * 60.0 / self.bpm * TICKS))

    def program(self, ch, prog):
        self.instr[ch] = prog
        self.ev.append((0, 0, ch, 'prog', prog, 0))

    def volume(self, ch, v, beat=0):
        self.ev.append((self.tick(beat), 0, ch, 'ctrl', 3, v))

    def note(self, ch, beat, length, key, vel=100):
        t0, t1 = self.tick(beat), self.tick(beat + length) - 1
        self.ev.append((t0, 2, ch, 'on', key, vel))
        self.ev.append((max(t0 + 1, t1), 1, ch, 'off', key, 0))

    def mus(self, end_beat=None):
        ev = sorted(self.ev, key=lambda e: (e[0], e[1]))
        if end_beat is not None:
            ev.append((self.tick(end_beat), 9, 0, 'end', 0, 0))
        else:
            ev.append((ev[-1][0] + 1, 9, 0, 'end', 0, 0))
        out = bytearray()
        lastvol = {}
        groups = []
        for e in ev:
            if groups and groups[-1][0] == e[0]:
                groups[-1][1].append(e)
            else:
                groups.append((e[0], [e]))
        for gi, (t, es) in enumerate(groups):
            nxt = groups[gi + 1][0] if gi + 1 < len(groups) else t
            delay = nxt - t
            for k, (_, _, ch, kind, a, b) in enumerate(es):
                last = 0x80 if (k == len(es) - 1 and delay > 0) else 0
                if kind == 'off':
                    out += bytes([last | 0x00 | ch, a & 0x7f])
                elif kind == 'on':
                    if lastvol.get(ch) == b:
                        out += bytes([last | 0x10 | ch, a & 0x7f])
                    else:
                        lastvol[ch] = b
                        out += bytes([last | 0x10 | ch, 0x80 | (a & 0x7f), b & 0x7f])
                elif kind == 'prog':
                    out += bytes([last | 0x40 | ch, 0, a & 0x7f])
                elif kind == 'ctrl':
                    out += bytes([last | 0x40 | ch, a, b & 0x7f])
                elif kind == 'end':
                    out += bytes([0x60])
                    last = 0
                if last:
                    d = delay
                    v = [d & 0x7f]
                    d >>= 7
                    while d:
                        v.append(0x80 | (d & 0x7f))
                        d >>= 7
                    out += bytes(reversed(v))
        chans = sorted(set(e[2] for e in ev if e[3] != 'end'))
        prim = max([c for c in chans if c != 15] + [-1]) + 1
        sec = 0
        instrs = sorted(set(v for c, v in self.instr.items() if c != 15))
        hdr_len = 16 + 2 * len(instrs)
        head = b'MUS\x1a' + struct.pack('<HHHHHH', len(out), hdr_len, prim, sec, len(instrs), 0)
        head += b''.join(struct.pack('<H', i) for i in instrs)
        return head + bytes(out)


# ---------------------------------------------------------------- tunes
def _chords(s, ch, prog_beats, start, octave=48, vel=70, length=4):
    for i, ch_notes in enumerate(prog_beats):
        for n in ch_notes:
            s.note(ch, start + i * length, length, octave + n, vel)


def moor_theme():
    """'Moorland Dusk': slow D minor, organ pad, plucked harp line, low drum"""
    s = Song(66)
    s.program(0, 19)   # church organ
    s.program(1, 46)   # harp
    s.program(2, 32)   # acoustic bass
    s.program(3, 48)   # strings
    s.volume(0, 80); s.volume(1, 100); s.volume(2, 110); s.volume(3, 70)
    prog = [(2, 5, 9), (10, 14, 17), (0, 7, 10), (2, 9, 13)]   # Dm  Bb  C(sus)  A
    roots = [38, 34, 36, 33]
    bars = 16
    for bar in range(bars):
        c = prog[bar % 4]
        b0 = bar * 4
        for n in c:
            s.note(0, b0, 4, 50 + n, 62)
        s.note(2, b0, 2, roots[bar % 4], 100)
        s.note(2, b0 + 2, 2, roots[bar % 4] + 7, 90)
        if bar >= 4:
            for k, step in enumerate((0, 2, 1, 2, 0, 1, 2, 1)):
                s.note(1, b0 + k * 0.5, 0.5, 62 + c[step % 3] + (12 if (bar // 4) % 2 and k > 4 else 0), 90)
        if bar >= 8:
            s.note(3, b0, 4, 74 + c[bar % 3] - 12, 70)
        # percussion: low drum on 1, soft on 3
        s.note(15, b0, 0.5, 35, 110 if bar >= 4 else 70)
        if bar >= 8:
            s.note(15, b0 + 2, 0.5, 45, 70)
    return s.mus(bars * 4)


def crypt_theme():
    """'Below the Abbey': sparse, minor seconds, choir and bell"""
    s = Song(54)
    s.program(0, 52)   # choir aahs
    s.program(1, 14)   # tubular bell
    s.program(2, 42)   # cello
    s.volume(0, 75); s.volume(1, 90); s.volume(2, 100)
    for bar in range(12):
        b0 = bar * 4
        root = (45, 46, 45, 41)[bar % 4]
        s.note(2, b0, 4, root - 12, 95)
        s.note(0, b0, 4, root + 12, 60)
        s.note(0, b0, 4, root + 15, 60)
        if bar % 2 == 0:
            s.note(1, b0, 3, root + 24, 80)
        if bar >= 4:
            s.note(1, b0 + 2.5, 1, root + 25, 60)
        s.note(15, b0 + 3, 0.5, 41, 80)
    return s.mus(48)


def title_theme():
    """'Hollow': short fanfare in D minor"""
    s = Song(80)
    s.program(0, 61)   # brass
    s.program(1, 19)
    s.program(2, 47)   # timpani
    s.volume(0, 100); s.volume(1, 80); s.volume(2, 110)
    line = [(0, 2, 62), (2, 1, 65), (3, 1, 69), (4, 4, 74), (8, 2, 72), (10, 2, 70), (12, 4, 69),
            (16, 2, 62), (18, 1, 65), (19, 1, 69), (20, 3, 74), (23, 1, 76), (24, 8, 77)]
    for b, l, n in line:
        s.note(0, b, l, n, 105)
    for bar, ch in enumerate(((2, 5, 9), (10, 14, 17), (0, 4, 9), (2, 5, 9), (2, 5, 9), (10, 14, 17), (7, 10, 14), (5, 9, 14))):
        for n in ch:
            s.note(1, bar * 4, 4, 50 + n, 70)
        s.note(2, bar * 4, 1, 38 if bar % 2 == 0 else 45, 110)
    return s.mus(32)
