#!/usr/bin/env python3
"""Build LYTEL.LFD, the data file of the Lytelfort engine (lfengine/).

Everything comes straight from the game's own Python sources in hollow/wad:
the palette and light maps, the procedural textures, the music, and the maps
from the map generator, converted to convex sectors joined by portals (no
WAD, no node builder). An extra engine test map shows rooms over rooms and
sloped floors.

    python3 mklfd.py [-o LYTEL.LFD]

File layout (little endian):
    "LFD1" u32 count u32 diroffset ... directory: count x {char name[8], u32 offset, u32 size}
Chunks: PALETTE, COLORMAP, TEXTURES, ANIMS, GENMIDI, music (MUS) by name, MAP01.. (see pack_map).
"""
import argparse, math, os, struct, sys
import numpy as np
import mapbox_earcut as earcut

HERE = os.path.dirname(os.path.abspath(__file__))
WADDIR = os.path.normpath(os.path.join(HERE, '..', '..', 'hollow', 'wad'))
sys.path.insert(0, WADDIR)
sys.path.insert(0, os.path.join(WADDIR, 'maps'))
sys.path.insert(0, HERE)
import mkwad                                    # noqa: E402  (texture/flat tables)
from lib import pal, tex, mus                   # noqa: E402
from lib.mapgen import ML_DONTPEGTOP, ML_DONTPEGBOTTOM   # noqa: E402

# wall flags in the engine
WF_PEGTOP = 1
WF_PEGBOTTOM = 2
WF_USE = 4          # special triggered by pressing use against it
WF_CROSS = 8        # special triggered by walking over it
WF_REPEAT = 16
WF_BLOCK = 32       # a two-sided wall nothing may cross
# sector flags
SF_SKY = 1

MAPS = [  # (lump, module, title, music)
    ('MAP01', 'map01', 'Little Fort', 'LFWAYST'),
    ('MAP02', 'map02', 'The Moor Road', 'LFIRON'),
    ('MAP03', 'map03', 'The Barrow Fields', 'LFSTOMP'),
    ('MAP04', 'map04', "The Barrow-Lord's Tomb", 'LFHILL'),
    ('MAP05', 'map05', 'Abbey Gate', 'LFFORGE'),
    ('MAP06', 'enginetest', 'Engine Test: Tower and Ramp', 'LFIRON'),
]


# ------------------------------------------------------------------ textures
class TexSet:
    def __init__(self):
        self.names = []
        self.items = []        # (name, w, h, flags, bytes)

    def add(self, name, img, flags=0):
        img = np.asarray(img, np.int32)
        h, w = img.shape
        for v in (w, h):
            if v & (v - 1):
                raise ValueError('%s: %dx%d is not a power of two' % (name, w, h))
        img = np.where(img < 0, 0, img).astype(np.uint8)
        # walls are stored column by column, flats row by row
        data = img.T.tobytes() if not flags & 1 else img.tobytes()
        self.names.append(name)
        self.items.append((name, w, h, flags, data))

    def id(self, name):
        if name in (None, '-', ''):
            return 0
        return self.names.index(name) + 1     # 0 = no texture

    def pack(self):
        hdr = struct.pack('<HH', len(self.items), 0)
        body = b''
        pos = 4 + 20 * len(self.items)
        for name, w, h, flags, data in self.items:
            hdr += name.encode().ljust(8, b'\0') + struct.pack('<HHBBBBI', w, h, int(math.log2(w)),
                                                                int(math.log2(h)), flags, 0, pos + len(body))
            body += data
        return hdr + body


def build_textures():
    ts = TexSet()
    for n, (w, h, g) in mkwad.WALLS.items():
        img = tex.q(g())
        if img.shape != (h, w):
            raise ValueError(n)
        # every wall texture is 128 tall (the engine's column loop relies on it)
        if h < 128:
            img = np.tile(img, (128 // h, 1))
        elif h > 128:
            raise ValueError('%s: walls may be at most 128 tall' % n)
        ts.add(n, img, 2 if n.startswith('SKY') else 0)
    for n, g in mkwad.FLATS.items():
        ts.add(n, tex.q(g()), 1)
    for i, n in enumerate(mkwad.WATER):
        ts.add(n, tex.q(tex.liquid(i, 4, 'blue', base=0.18, span=0.3)), 1)
    for i, n in enumerate(mkwad.LAVA):
        ts.add(n, tex.q(tex.liquid(i, 4, 'fire', seed=28, base=0.35, span=0.5), 0), 1)
    anims = [(ts.id(mkwad.WATER[0]), 4, 8), (ts.id(mkwad.LAVA[0]), 4, 6)]
    return ts, struct.pack('<H', len(anims)) + b''.join(struct.pack('<HHH', *a) for a in anims)


# ------------------------------------------------------------------ geometry
def area2(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
               for i in range(len(pts)))


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def convex_cw(poly):
    """clockwise (inside on the right, y up) and no reflex corners"""
    n = len(poly)
    return all(cross(poly[i], poly[(i + 1) % n], poly[(i + 2) % n]) <= 0 for i in range(n))


def decompose(outer, holes, tries=8):
    """split a polygon with holes into convex clockwise pieces: ear-clip
    into triangles, then merge neighbours while they stay convex
    (Hertel-Mehlhorn), trying several merge orders and keeping the one with
    the fewest pieces (fewer portals for the renderer to walk through)."""
    import random
    best = None
    for k in range(tries):
        r = _decompose(outer, holes, random.Random(k) if k else None)
        if best is None or len(r) < len(best):
            best = r
    return best


def _decompose(outer, holes, rng):
    rings = [outer] + list(holes)
    verts = [p for r in rings for p in r]
    ends = np.cumsum([len(r) for r in rings])[:].astype(np.uint32)
    tris = earcut.triangulate_float64(np.array(verts, np.float64).reshape(-1, 2), ends)
    polys = []
    for k in range(0, len(tris), 3):
        t = [verts[i] for i in tris[k:k + 3]]
        if area2(t) == 0:
            continue
        if area2(t) > 0:
            t = t[::-1]
        polys.append(t)
    merged = True
    while merged:
        merged = False
        edges = {}
        for pi, p in enumerate(polys):
            for i in range(len(p)):
                edges[(p[i], p[(i + 1) % len(p)])] = (pi, i)
        # try the longest shared edges first: fewer, rounder pieces
        cand = []
        for (a, b), (pi, i) in edges.items():
            if (b, a) in edges:
                qi, j = edges[(b, a)]
                if pi < qi:
                    cand.append(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2, pi, i, qi, j))
        cand.sort(reverse=True)
        if rng:
            rng.shuffle(cand)
        for _, pi, i, qi, j in cand:
            p, q = polys[pi], polys[qi]
            # p: ... p[i]=a, p[i+1]=b ... ; q: ... q[j]=b, q[j+1]=a ...
            n, m = len(p), len(q)
            new = [p[(i + 1 + k) % n] for k in range(n)]           # b ... a  (p from b round to a)
            new += [q[(j + 2 + k) % m] for k in range(m - 2)]       # q after a, back to before b
            if convex_cw(new) and area2(new) < 0:
                # drop collinear corners from the merge seam
                polys[pi] = new
                del polys[qi]
                merged = True
                break
    out = []
    for p in polys:
        q = [p[i] for i in range(len(p))
             if cross(p[i - 1], p[i], p[(i + 1) % len(p)]) != 0]
        out.append(q)
    return out


def on_segment(a, b, v):
    if v == a or v == b or cross(a, b, v) != 0:
        return False
    t = (v[0] - a[0]) * (b[0] - a[0]) + (v[1] - a[1]) * (b[1] - a[1])
    return 0 < t < (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2


def layers_of(s):
    L = getattr(s, 'layer', 0)
    return set(L) if isinstance(L, (tuple, list, set)) else {L}


class Plane:
    """z = a*x + b*y + c"""
    def __init__(self, a=0.0, b=0.0, c=0.0):
        self.a, self.b, self.c = a, b, c

    @staticmethod
    def three(p0, p1, p2):
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = p0, p1, p2
        ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
        vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        return Plane(-nx / nz, -ny / nz, (nx * x0 + ny * y0 + nz * z0) / nz)

    def z(self, x, y):
        return self.a * x + self.b * y + self.c


def sector_planes(s):
    f = Plane.three(*s.fslope) if getattr(s, 'fslope', None) else Plane(0, 0, s.floor)
    c = Plane.three(*s.cslope) if getattr(s, 'cslope', None) else Plane(0, 0, s.ceil)
    return f, c


def convert_map(m, ts, title, music):
    """Map (lib.mapgen) -> engine sectors/walls/things"""
    secs = m.sectors
    # original edges of every sector, clockwise, with their attributes
    orig = []
    for s in secs:
        pts = list(s.pts)
        attrs = dict(s.edges)
        if area2(pts) > 0:
            n = len(pts)
            pts = pts[::-1]
            attrs = {(n - 2 - i) % n: v for i, v in s.edges.items()}
        edges = [(pts[i], pts[(i + 1) % len(pts)], attrs.get(i) or {}) for i in range(len(pts))]
        for h in s.holes:
            if area2(h) < 0:
                h = h[::-1]
            edges += [(h[i], h[(i + 1) % len(h)], {}) for i in range(len(h))]
        orig.append(edges)
    # convex pieces
    pieces = []      # (sector index, [points])
    for si, s in enumerate(secs):
        outer = list(s.pts)
        if area2(outer) < 0:
            outer = outer[::-1]       # earcut wants any orientation; keep ccw outer
        holes = [list(h) for h in s.holes]
        for p in decompose(outer, holes):
            pieces.append((si, p))
    # split piece edges at every vertex lying on them (T-junctions between rooms)
    allv = set(p for _, poly in pieces for p in poly)
    for e in orig:
        for a, b, _ in e:
            allv.add(a)
            allv.add(b)
    allv = sorted(allv)
    split = []
    for si, poly in pieces:
        out = []
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            xs = min(a[0], b[0]), max(a[0], b[0])
            ys = min(a[1], b[1]), max(a[1], b[1])
            inner = [v for v in allv if xs[0] <= v[0] <= xs[1] and ys[0] <= v[1] <= ys[1]
                     and on_segment(a, b, v)]
            inner.sort(key=lambda v: (v[0] - a[0]) ** 2 + (v[1] - a[1]) ** 2)
            out += [a] + inner
        split.append((si, out))
    pieces = split
    # portals: the same segment run the other way by a piece of a sector on a shared layer
    seg = {}
    for pi, (si, poly) in enumerate(pieces):
        for i in range(len(poly)):
            seg.setdefault((poly[i], poly[(i + 1) % len(poly)]), []).append(pi)

    def back_of(pi, a, b):
        L = layers_of(secs[pieces[pi][0]])
        for qj in seg.get((b, a), []):
            if layers_of(secs[pieces[qj][0]]) & L:
                return qj
        return -1

    def orig_edge(si, a, b):
        for oa, ob, attr in orig[si]:
            if cross(oa, ob, a) == 0 and cross(oa, ob, b) == 0:
                d = (ob[0] - oa[0]) * (b[0] - a[0]) + (ob[1] - oa[1]) * (b[1] - a[1])
                ta = (a[0] - oa[0]) * (ob[0] - oa[0]) + (a[1] - oa[1]) * (ob[1] - oa[1])
                L = (ob[0] - oa[0]) ** 2 + (ob[1] - oa[1]) ** 2
                if d > 0 and 0 <= ta <= L:
                    return oa, ob, attr
        return None

    planes = [sector_planes(s) for s in secs]
    out_secs, out_walls = [], []
    for pi, (si, poly) in enumerate(pieces):
        S = secs[si]
        first = len(out_walls)
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            qj = back_of(pi, a, b)
            oe = orig_edge(si, a, b)
            attr = dict(oe[2]) if oe else {}
            ustart = math.hypot(a[0] - oe[0][0], a[1] - oe[0][1]) if oe else 0.0
            up = lo = mid = 0
            flags = 0
            special, args = 0, (0,) * 5
            if qj >= 0 and pieces[qj][0] == si:
                pass                                   # inside one sector: an open seam
            elif qj < 0:
                mid = ts.id(attr.get('mid', S.wall))
            else:
                sj = pieces[qj][0]
                T = secs[sj]
                be = orig_edge(sj, b, a)
                battr = be[2] if be else {}
                if attr.get('face') == 'out':
                    attr = {}                          # described for the other side
                if battr.get('face') == 'out':
                    attr = dict(battr)
                    attr.pop('face', None)
                up = ts.id(attr.get('upper', S.upper))   # drawn only where the heights need it
                lo = ts.id(attr.get('lower', T.lower))
                mid = ts.id(attr.get('mid'))
                if not attr.get('special') and battr.get('special') and battr.get('face') != 'out' \
                        and (battr.get('flags', 0) >> 10) & 7 == 0:
                    # walk-over lines work from both sides
                    special, args = battr['special'], battr.get('args', ())
                    flags |= WF_CROSS
            fl = attr.get('flags', 0)
            if fl & ML_DONTPEGTOP:
                flags |= WF_PEGTOP
            if fl & ML_DONTPEGBOTTOM:
                flags |= WF_PEGBOTTOM
            if fl & 0x200:
                flags |= WF_REPEAT
            if attr.get('special'):
                special, args = attr['special'], attr.get('args', ())
                act = (fl >> 10) & 7
                flags |= WF_USE if act == 1 else WF_CROSS if act == 0 else 0
            if qj >= 0 and fl & 1:
                flags |= WF_BLOCK
            args = tuple(args) + (0,) * (5 - len(args))
            out_walls.append(struct.pack('<ffhHHHfhHB5B2x', a[0], a[1], qj, mid, up, lo,
                                         ustart + attr.get('xoff', 0), attr.get('yoff', 0),
                                         flags, special, *args))
        f, c = planes[si]
        sky = SF_SKY if S.ctex == 'F_SKY' else 0
        out_secs.append(struct.pack('<6fHHHHBBHHH', f.a, f.b, f.c, c.a, c.b, c.c, first,
                                    len(out_walls) - first, ts.id(S.ftex),
                                    0 if sky else ts.id(S.ctex), min(255, S.light), sky,
                                    S.tag, si, S.special))
    things = b''.join(struct.pack('<fffHHHBBBBBB', x, y, z, ang, ty, fl, sp, *args[:5])
                      for tid, x, y, z, ang, ty, fl, sp, args in m.things)
    hdr = title.encode()[:31].ljust(32, b'\0') + music.encode().ljust(8, b'\0')
    hdr += struct.pack('<HHHH', len(out_secs), len(out_walls), len(m.things), len(secs))
    return hdr + b''.join(out_secs) + b''.join(out_walls) + things, len(out_secs), len(out_walls)


# ------------------------------------------------------------------ file
def build(out):
    chunks = []
    p = pal.playpal()[:768]
    chunks.append(('PALETTE', p))
    chunks.append(('COLORMAP', pal.colormap()))
    ts, anims = build_textures()
    chunks.append(('TEXTURES', ts.pack()))
    chunks.append(('ANIMS', anims))
    chunks.append(('GENMIDI', open(os.path.join(WADDIR, 'freedoom', 'GENMIDI'), 'rb').read()))
    chunks.append(('HMTITLE', mus.title_theme()))
    chunks.append(('HMMOOR', mus.moor_theme()))
    chunks.append(('HMCRYPT', mus.crypt_theme()))
    import doomtunes
    songs = []
    for lump, fn, title in doomtunes.TUNES:
        chunks.append((lump, fn()))
        songs.append((lump, title))
    songs += [('HMTITLE', 'Lytelfort'), ('HMMOOR', 'Moorland Dusk'), ('HMCRYPT', 'Below the Abbey')]
    # SONGS: the jukebox list (F10 in the engine): name[8] + title[24] each
    chunks.append(('SONGS', b''.join(n.encode().ljust(8, b'\0') + t.encode()[:23].ljust(24, b'\0')
                                     for n, t in songs)))
    import importlib
    for lump, mod, title, music in MAPS:
        m = importlib.import_module(mod).build()
        data, ns, nw = convert_map(m, ts, title, music)
        print('%s %-30s %4d sectors from %3d rooms, %5d walls' % (lump, title, ns, len(m.sectors), nw))
        chunks.append((lump, data))
    body = b''
    dir_ = b''
    pos = 12
    for n, d in chunks:
        while (pos + len(body)) & 3:
            body += b'\0'
        dir_ += n.encode()[:8].ljust(8, b'\0') + struct.pack('<II', pos + len(body), len(d))
        body += d
    while (pos + len(body)) & 3:
        body += b'\0'
    data = b'LFD1' + struct.pack('<II', len(chunks), pos + len(body)) + body + dir_
    open(out, 'wb').write(data)
    print('wrote %s: %d chunks, %d bytes' % (out, len(chunks), len(data)))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('-o', default=os.path.join(HERE, '..', 'LYTEL.LFD'))
    a = ap.parse_args()
    build(a.o)
