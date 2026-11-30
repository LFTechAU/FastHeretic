"""Polygon map builder for Hexen-format maps.

A map is a list of sectors, each a polygon (list of (x, y) points, Doom
coordinates, y up). Edges shared by two sectors become two-sided lines;
vertices lying inside another sector's edge split it, so rooms can meet at
any point. Nodes are built with zdbsp."""
import os, struct, subprocess, tempfile
from .wad import Wad

# Hexen line flags
ML_BLOCKING = 0x1
ML_BLOCKMONSTERS = 0x2
ML_TWOSIDED = 0x4
ML_DONTPEGTOP = 0x8
ML_DONTPEGBOTTOM = 0x10
ML_SECRET = 0x20
ML_SOUNDBLOCK = 0x40
ML_DONTDRAW = 0x80
ML_MAPPED = 0x100
ML_REPEAT = 0x200
SPAC_CROSS, SPAC_USE, SPAC_MCROSS, SPAC_IMPACT, SPAC_PUSH, SPAC_PCROSS = range(6)


def spac(n):
    return n << 10


# thing flags
ALL_SKILLS = 1 | 2 | 4
ALL_CLASSES = 32 | 64 | 128
SP_COOP_DM = 256 | 512 | 1024
DEFAULT_THING = ALL_SKILLS | ALL_CLASSES | SP_COOP_DM


def rectpts(x0, y0, x1, y1):
    return [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]


class Sector:
    def __init__(self, pts, floor=0, ceil=128, ftex='CBLSTONE', ctex='STONEFLR',
                 light=160, special=0, tag=0, wall='STONEBLK', upper=None, lower=None,
                 edges=None, holes=()):
        self.pts = [(int(x), int(y)) for x, y in pts]
        self.holes = [[(int(x), int(y)) for x, y in h] for h in holes]
        self.floor, self.ceil = floor, ceil
        self.ftex, self.ctex = ftex, ctex
        self.light, self.special, self.tag = light, special, tag
        self.wall = wall
        self.upper = upper or wall
        self.lower = lower or wall
        # edges: {edge_index: dict(special=, args=, flags=, mid=, upper=, lower=, xoff=, yoff=)}
        self.edges = edges or {}


class Map:
    def __init__(self, name):
        self.name = name
        self.sectors = []
        self.things = []

    def sector(self, *a, **k):
        s = Sector(*a, **k)
        self.sectors.append(s)
        return s

    def rect(self, x0, y0, x1, y1, **k):
        return self.sector(rectpts(x0, y0, x1, y1), **k)

    def thing(self, x, y, type, angle=0, z=0, tid=0, flags=DEFAULT_THING, special=0, args=(0, 0, 0, 0, 0)):
        self.things.append((tid, int(x), int(y), z, angle, type, flags, special, tuple(args) + (0,) * (5 - len(args))))

    # ------------------------------------------------------------ build
    def _geometry(self):
        verts = {}
        vlist = []

        def vid(p):
            if p not in verts:
                verts[p] = len(vlist)
                vlist.append(p)
            return verts[p]

        polys = []
        for si, s in enumerate(self.sectors):
            pts = s.pts
            area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                       for i in range(len(pts)))
            edges_attr = dict(s.edges)
            if area > 0:  # counter-clockwise: reverse so the inside is on the right
                n = len(pts)
                pts = pts[::-1]
                # edge i (pts[i]->pts[i+1]) of original becomes edge n-2-i
                edges_attr = {(n - 2 - i) % n: v for i, v in s.edges.items()}
            for p in pts:
                vid(p)
            polys.append((si, pts, edges_attr))
            for hpts in s.holes:
                ha = sum(hpts[i][0] * hpts[(i + 1) % len(hpts)][1] - hpts[(i + 1) % len(hpts)][0] * hpts[i][1]
                         for i in range(len(hpts)))
                if ha < 0:  # holes run counter-clockwise (sector outside them on the right)
                    hpts = hpts[::-1]
                for p in hpts:
                    vid(p)
                polys.append((si, hpts, {}))

        allv = list(vlist)
        segs = []   # (a, b, sector, attr)
        for si, pts, ea in polys:
            n = len(pts)
            for i in range(n):
                a, b = pts[i], pts[(i + 1) % n]
                # split at any vertex strictly inside a-b
                inner = []
                for v in allv:
                    if v == a or v == b:
                        continue
                    cr = (b[0] - a[0]) * (v[1] - a[1]) - (b[1] - a[1]) * (v[0] - a[0])
                    if cr != 0:
                        continue
                    t = ((v[0] - a[0]) * (b[0] - a[0]) + (v[1] - a[1]) * (b[1] - a[1]))
                    L = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
                    if 0 < t < L:
                        inner.append((t, v))
                chain = [a] + [v for _, v in sorted(inner)] + [b]
                for k in range(len(chain) - 1):
                    segs.append((chain[k], chain[k + 1], si, ea.get(i)))
        return vlist, verts, segs

    def lumps(self):
        vlist, verts, segs = self._geometry()
        by = {}
        for a, b, si, attr in segs:
            key = (min(a, b), max(a, b))
            by.setdefault(key, []).append((a, b, si, attr))
        sides = []
        lines = []

        def side(sec, up, lo, mid, xo=0, yo=0):
            sides.append((xo, yo, up, lo, mid, sec))
            return len(sides) - 1

        for key, lst in by.items():
            if len(lst) > 2:
                raise ValueError('edge %s used by %d sectors' % (key, len(lst)))
            a, b, si, attr = lst[0]
            attr = attr or {}
            S = self.sectors[si]
            if len(lst) == 1:
                flags = ML_BLOCKING | attr.get('flags', 0)
                s0 = side(si, '-', '-', attr.get('mid', S.wall), attr.get('xoff', 0), attr.get('yoff', 0))
                lines.append((verts[a], verts[b], flags, attr.get('special', 0), attr.get('args', ()), s0, -1))
            else:
                a2, b2, sj, attr2 = lst[1]
                attr2 = attr2 or {}
                if attr.get('face') == 'out' or attr2.get('face') == 'out':
                    # a door/switch edge described from the inside: the other
                    # sector is the front, and gets the edge's textures/special
                    if attr.get('face') == 'out':
                        a, b, si, attr, a2, b2, sj, attr2 = a2, b2, sj, attr2, a, b, si, attr
                    attr, attr2 = dict(attr2), {}
                    S = self.sectors[si]
                # the side with a special is the front (players use the front)
                elif attr2.get('special') and not attr.get('special'):
                    a, b, si, attr, a2, b2, sj, attr2 = a2, b2, sj, attr2, a, b, si, attr
                    S = self.sectors[si]
                T = self.sectors[sj]
                flags = ML_TWOSIDED | attr.get('flags', 0) | attr2.get('flags', 0)
                f_up = attr.get('upper', S.upper if T.ceil < S.ceil else '-')
                # a step's face is made of the raised sector's material
                f_lo = attr.get('lower', T.lower if T.floor > S.floor else '-')
                b_up = attr2.get('upper', T.upper if S.ceil < T.ceil else '-')
                b_lo = attr2.get('lower', S.lower if S.floor > T.floor else '-')
                s0 = side(si, f_up, f_lo, attr.get('mid', '-'), attr.get('xoff', 0), attr.get('yoff', 0))
                s1 = side(sj, b_up, b_lo, attr2.get('mid', '-'), attr2.get('xoff', 0), attr2.get('yoff', 0))
                lines.append((verts[a], verts[b], flags, attr.get('special', 0) or attr2.get('special', 0),
                              attr.get('args', ()) or attr2.get('args', ()), s0, s1))
                # (when attr came from a 'face out' edge it was moved to the front above)
        V = b''.join(struct.pack('<hh', x, y) for x, y in vlist)
        L = b''
        for v1, v2, fl, sp, args, s0, s1 in lines:
            args = tuple(args) + (0,) * (5 - len(args))
            L += struct.pack('<HHHB5BHH', v1, v2, fl, sp, *args, s0, 0xffff if s1 < 0 else s1)
        SD = b''.join(struct.pack('<hh8s8s8sH', xo, yo, up.encode(), lo.encode(), mid.encode(), sec)
                      for xo, yo, up, lo, mid, sec in sides)
        SE = b''.join(struct.pack('<hh8s8shhh', s.floor, s.ceil, s.ftex.encode(), s.ctex.encode(),
                                  s.light, s.special, s.tag) for s in self.sectors)
        TH = b''.join(struct.pack('<hhhhhhhB5B', tid, x, y, z, ang, ty, fl, sp, *args)
                      for tid, x, y, z, ang, ty, fl, sp, args in self.things)
        behavior = b'ACS\0' + struct.pack('<iii', 8, 0, 0)
        return [(self.name, b''), ('THINGS', TH), ('LINEDEFS', L), ('SIDEDEFS', SD),
                ('VERTEXES', V), ('SEGS', b''), ('SSECTORS', b''), ('NODES', b''),
                ('SECTORS', SE), ('REJECT', b''), ('BLOCKMAP', b''), ('BEHAVIOR', behavior)]

    def build(self, behavior=None):
        """returns the map's lumps with nodes, reject and blockmap built"""
        w = Wad()
        for n, d in self.lumps():
            if n == 'BEHAVIOR' and behavior is not None:
                d = behavior
            w.add(n, d)
        with tempfile.TemporaryDirectory() as td:
            src, dst = os.path.join(td, 'in.wad'), os.path.join(td, 'out.wad')
            w.write(src, b'PWAD')
            r = subprocess.run(['zdbsp', '-q', '-R', '-o', dst, src], capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError(r.stdout + r.stderr)
            data = open(dst, 'rb').read()
        n, o = struct.unpack('<ii', data[4:12])
        out = []
        for i in range(n):
            p, s, nm = struct.unpack('<ii8s', data[o + 16 * i:o + 16 * i + 16])
            out.append((nm.rstrip(b'\0').decode(), data[p:p + s]))
        return out
