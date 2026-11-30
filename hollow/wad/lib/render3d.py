"""A small offline renderer for pre-rendered sprites, in the spirit of the
rendered-model sprites of 1995-97 games. Models are unions of
signed-distance primitives, each with a physical-ish material (albedo,
specular, surface noise and bump). They are sphere-traced from 8 angles
with supersampling, lit by a warm key light with soft shadows, a cool fill
and ambient occlusion, then averaged down and quantised to the palette.

Coordinates: model space x = model's right, y = model's forward, z = up,
in map units (the engine draws sprites at 1 pixel per unit)."""
import hashlib
import math
import os
import pickle
import numpy as np
from . import pal, tex


# ------------------------------------------------------------ materials
# name: albedo rgb 0..255, specular, shininess, blotch noise (amp, freq),
#       bump (amp, freq, stretch z), default smooth-blend radius
MATERIALS = {
    'rotflesh': ((96, 106, 62), 0.30, 18, (0.35, 0.22), (0.45, 0.9, 1.0), 2.0),
    'paleflesh': ((172, 150, 130), 0.20, 14, (0.25, 0.25), (0.25, 1.0, 1.0), 2.0),
    'flesh':    ((176, 124, 98), 0.22, 16, (0.22, 0.25), (0.25, 1.0, 1.0), 2.0),
    'skin':     ((188, 134, 108), 0.18, 12, (0.12, 0.35), (0.10, 1.6, 1.0), 1.1),
    'nail':     ((214, 176, 164), 0.45, 30, (0.05, 0.5), (0.0, 1.0, 1.0), 0.2),
    'glove':    ((76, 54, 38), 0.30, 16, (0.25, 0.6), (0.20, 1.6, 1.0), 0.9),
    'hair':     ((52, 40, 30), 0.25, 14, (0.35, 1.2), (0.55, 2.6, 0.25), 1.0),
    'greyhair': ((140, 134, 126), 0.25, 14, (0.30, 1.2), (0.55, 2.6, 0.25), 1.0),
    'demon':    ((150, 52, 26), 0.35, 22, (0.35, 0.3), (0.5, 1.1, 1.0), 1.6),
    'membrane': ((96, 30, 22), 0.15, 10, (0.4, 0.4), (0.3, 0.8, 0.4), 0.5),
    'bone':     ((196, 184, 154), 0.12, 12, (0.30, 0.5), (0.35, 1.4, 1.0), 0.5),
    'tooth':    ((214, 204, 170), 0.30, 30, (0.10, 0.5), (0.0, 1.0, 1.0), 0.0),
    'horn':     ((70, 58, 46), 0.35, 24, (0.30, 0.5), (0.3, 1.2, 0.3), 0.4),
    'claw':     ((40, 34, 30), 0.50, 30, (0.10, 0.5), (0.0, 1.0, 1.0), 0.3),
    'iron':     ((92, 94, 100), 0.85, 40, (0.30, 0.35), (0.20, 1.2, 1.0), 0.0),
    'steel':    ((122, 126, 134), 1.00, 60, (0.10, 0.3), (0.05, 1.5, 1.0), 0.0),
    'rust':     ((112, 72, 46), 0.20, 10, (0.50, 0.6), (0.45, 1.6, 1.0), 0.3),
    'mail':     ((66, 66, 70), 0.75, 24, (0.45, 0.4), (0.70, 2.2, 1.0), 0.6),
    'gold':     ((186, 140, 52), 1.00, 40, (0.20, 0.5), (0.10, 1.2, 1.0), 0.0),
    'wood':     ((104, 70, 42), 0.10, 10, (0.45, 0.5), (0.30, 1.4, 0.12), 0.0),
    'leather':  ((84, 56, 36), 0.30, 14, (0.40, 0.5), (0.35, 1.2, 1.0), 0.8),
    'cloth':    ((96, 88, 78), 0.05, 6, (0.30, 0.3), (0.70, 0.5, 0.12), 1.4),
    'ashcloth': ((56, 52, 50), 0.05, 6, (0.35, 0.3), (0.80, 0.5, 0.10), 1.6),
    'redcloth': ((104, 24, 18), 0.08, 8, (0.30, 0.3), (0.70, 0.5, 0.12), 1.2),
    'darkcloth': ((40, 34, 32), 0.05, 6, (0.30, 0.3), (0.70, 0.5, 0.12), 1.4),
    'blood':    ((96, 6, 4), 0.70, 30, (0.30, 0.3), (0.10, 0.6, 1.0), 1.0),
    'shadow':   ((6, 5, 5), 0.0, 4, (0.0, 0.1), (0.0, 1.0, 1.0), 0.6),
    'icy':      ((150, 196, 222), 1.10, 50, (0.20, 0.4), (0.15, 1.0, 1.0), 0.8),
    'fur':      ((70, 58, 46), 0.05, 6, (0.40, 0.6), (0.90, 1.8, 0.6), 1.5),
    'ember':    ((255, 140, 40), 0.0, 4, (0.30, 0.8), (0.0, 1.0, 1.0), 0.4),
    'spell':    ((120, 255, 170), 0.0, 4, (0.30, 0.8), (0.0, 1.0, 1.0), 0.4),
    'eyeglow':  ((255, 200, 80), 0.0, 4, (0.0, 0.8), (0.0, 1.0, 1.0), 0.0),
    'eyeblue':  ((140, 210, 255), 0.0, 4, (0.0, 0.8), (0.0, 1.0, 1.0), 0.0),
    'smoke':    ((70, 66, 64), 0.0, 4, (0.40, 0.3), (0.40, 0.4, 1.0), 2.0),
    'skin_dark': ((112, 70, 48), 0.24, 16, (0.10, 0.35), (0.10, 1.6, 1.0), 1.1),
    'skin_med':  ((156, 104, 74), 0.20, 14, (0.10, 0.35), (0.10, 1.6, 1.0), 1.1),
    'skin_pale': ((150, 138, 136), 0.16, 12, (0.10, 0.35), (0.10, 1.6, 1.0), 1.1),
    'skin_fair': ((204, 152, 124), 0.18, 12, (0.12, 0.35), (0.10, 1.6, 1.0), 1.1),
    'lips':      ((142, 70, 62), 0.40, 22, (0.08, 0.5), (0.0, 1.0, 1.0), 0.6),
    'lipdark':   ((62, 22, 28), 0.55, 30, (0.06, 0.5), (0.0, 1.0, 1.0), 0.6),
    'blonde':    ((196, 158, 92), 0.35, 18, (0.30, 1.2), (0.55, 2.6, 0.25), 1.0),
    'blackhair': ((22, 18, 16), 0.35, 18, (0.25, 1.2), (0.55, 2.6, 0.25), 1.0),
    'curlhair':  ((24, 19, 16), 0.20, 10, (0.35, 2.0), (0.90, 3.2, 1.0), 1.0),
    'brownhair': ((86, 60, 38), 0.25, 14, (0.35, 1.2), (0.60, 2.6, 0.25), 1.0),
    'silverhair': ((140, 140, 142), 0.45, 24, (0.20, 1.2), (0.45, 2.6, 0.25), 1.0),
    'eyegrey':   ((150, 176, 196), 0.0, 4, (0.0, 0.8), (0.0, 1.0, 1.0), 0.0),
    'eyebrown':  ((60, 36, 20), 0.0, 4, (0.0, 0.8), (0.0, 1.0, 1.0), 0.0),
    'bronze':    ((150, 92, 48), 0.90, 34, (0.25, 0.5), (0.10, 1.2, 1.0), 0.0),
    'silver':    ((124, 128, 136), 1.00, 60, (0.10, 0.3), (0.05, 1.5, 1.0), 0.0),
    'blackmetal': ((38, 38, 42), 0.90, 46, (0.15, 0.4), (0.10, 1.2, 1.0), 0.0),
    'rope':     ((120, 96, 60), 0.05, 6, (0.30, 1.0), (0.50, 2.0, 1.0), 0.0),
}

# portrait hair: strands about two pixels apart at the hero-screen scale
for _n in ('hair', 'greyhair', 'blonde', 'blackhair', 'curlhair', 'brownhair', 'silverhair'):
    _m = MATERIALS[_n]
    MATERIALS[_n + '_p'] = (_m[0], _m[1] * 0.6, _m[2], (0.45, 0.35), (0.6, 0.9, 0.08) if _n != 'curlhair'
                            else (1.2, 1.1, 0.9), _m[5])

# legacy palette-ramp materials still work: albedo from the ramp at tone
for _n in pal.RAMP:
    if _n not in MATERIALS:
        MATERIALS[_n] = (None, 0.2, 12, (0.15, 0.3), (0.15, 1.0, 1.0), 1.2)


# ------------------------------------------------------------ noise
def _hash3(ix, iy, iz, seed):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177
    h = h ^ (h >> 16)
    return (h & 0xffff).astype(np.float64) / 65535.0


def vnoise(p, seed=0):
    """3D value noise, 0..1, smooth"""
    f = np.floor(p)
    t = p - f
    t = t * t * (3 - 2 * t)
    i = f.astype(np.int64)
    out = 0
    for dx in (0, 1):
        wx = t[:, 0] if dx else 1 - t[:, 0]
        for dy in (0, 1):
            wy = t[:, 1] if dy else 1 - t[:, 1]
            for dz in (0, 1):
                wz = t[:, 2] if dz else 1 - t[:, 2]
                out = out + wx * wy * wz * _hash3(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out


def fbm(p, octaves=3, seed=0):
    s, a, tot = 0, 1.0, 0
    for o in range(octaves):
        s = s + a * vnoise(p * (2 ** o), seed + o * 17)
        tot += a
        a *= 0.5
    return s / tot


# ------------------------------------------------------------ primitives
class Prim:
    def __init__(self, kind, mat, tone=0.5, **k):
        self.kind, self.mat, self.tone = kind, mat, tone
        self.glow = k.pop('glow', 0.0)
        m = MATERIALS[mat]
        self.smooth = k.pop('smooth', m[5])
        self.seed = k.pop('seed', 0)
        self.k = k

    def sdf(self, p):
        k = self.k
        if self.kind == 'sphere':
            return np.linalg.norm(p - k['c'], axis=-1) - k['r']
        if self.kind == 'ell':
            # bound-corrected ellipsoid distance
            r = k['r']
            q = (p - k['c'])
            if 'R' in k:
                q = q @ k['R']
            k0 = np.linalg.norm(q / r, axis=-1)
            k1 = np.linalg.norm(q / (r * r), axis=-1)
            return k0 * (k0 - 1.0) / (k1 + 1e-9)
        if self.kind == 'cap':
            a, b, r0, r1 = k['a'], k['b'], k['r'], k.get('r1', k['r'])
            ba = b - a
            h = np.clip(((p - a) @ ba) / (ba @ ba + 1e-9), 0, 1)
            r = r0 + (r1 - r0) * h
            return np.linalg.norm(p - a - h[..., None] * ba, axis=-1) - r
        if self.kind == 'box':
            q = p - k['c']
            if 'R' in k:
                q = q @ k['R']
            q = np.abs(q) - k['h']
            return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(np.max(q, axis=-1), 0) - k.get('round', 0)
        if self.kind == 'disc':   # flat cylinder along an axis
            c, n, r, t = k['c'], k['n'], k['r'], k['t']
            d = p - c
            h = d @ n
            rad = np.linalg.norm(d - h[..., None] * n, axis=-1)
            q = np.stack([rad - r, np.abs(h) - t], -1)
            return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(np.max(q, axis=-1), 0)
        if self.kind == 'cone':   # capped cone between a (radius ra) and b (rb)
            a, b, ra, rb = k['a'], k['b'], k['ra'], k['rb']
            rba = rb - ra
            ba = b - a
            baba = ba @ ba
            pa = p - a
            papa = np.sum(pa * pa, -1)
            paba = (pa @ ba) / baba
            x = np.sqrt(np.maximum(papa - paba * paba * baba, 0))
            cax = np.maximum(0, x - np.where(paba < 0.5, ra, rb))
            cay = np.abs(paba - 0.5) - 0.5
            kk = rba * rba + baba
            f = np.clip((rba * (x - ra) + paba * baba) / kk, 0, 1)
            cbx = x - ra - f * rba
            cby = paba - f
            s = np.where((cbx < 0) & (cay < 0), -1.0, 1.0)
            return s * np.sqrt(np.minimum(cax * cax + cay * cay * baba, cbx * cbx + cby * cby * baba)) - k.get('round', 0)
        if self.kind == 'tri':    # a thin flat triangle (wing membranes, blades)
            a, b, c, t = k['a'], k['b'], k['c'], k['t']
            return _tri_dist(p, a, b, c) - t
        raise ValueError(self.kind)

    def bounds(self):
        """bounding sphere (centre, radius)"""
        k = self.k
        if self.kind == 'sphere':
            return k['c'], k['r']
        if self.kind == 'ell':
            return k['c'], float(np.max(k['r']))
        if self.kind == 'cap':
            return (k['a'] + k['b']) / 2, np.linalg.norm(k['b'] - k['a']) / 2 + max(k['r'], k['r1'])
        if self.kind == 'cone':
            return (k['a'] + k['b']) / 2, np.linalg.norm(k['b'] - k['a']) / 2 + max(k['ra'], k['rb']) + 0.5
        if self.kind == 'box':
            return k['c'], float(np.linalg.norm(k['h'])) + k.get('round', 0)
        if self.kind == 'disc':
            return k['c'], math.hypot(k['r'], k['t'])
        if self.kind == 'tri':
            c = (k['a'] + k['b'] + k['c']) / 3
            return c, max(np.linalg.norm(k[x] - c) for x in 'abc') + k['t']

    def moved(self, f, R=None):
        """apply point transform f (with rotation part R) to the primitive"""
        k = dict(self.k)
        for key in ('c', 'a', 'b'):
            if key in k:
                k[key] = f(np.asarray(k[key], float))
        if 'n' in k:
            o = f(np.zeros(3))
            k['n'] = f(np.asarray(k['n'], float)) - o
            k['n'] = k['n'] / np.linalg.norm(k['n'])
        if self.kind in ('box', 'ell') and R is not None:
            k['R'] = R @ k.get('R', np.eye(3))
        p = Prim.__new__(Prim)
        p.__dict__.update(self.__dict__)
        p.k = k
        return p


def _tri_dist(p, a, b, c):
    ba, pa = b - a, p - a
    cb, pb = c - b, p - b
    ac, pc = a - c, p - c
    nor = np.cross(ba, ac)
    s = (np.sign(np.cross(ba, nor) @ pa.T) + np.sign(np.cross(cb, nor) @ pb.T) +
         np.sign(np.cross(ac, nor) @ pc.T))

    def seg(v, pv):
        h = np.clip((pv @ v) / (v @ v), 0, 1)
        return np.sum((v * h[:, None] - pv) ** 2, -1)
    edge = np.minimum(np.minimum(seg(ba, pa), seg(cb, pb)), seg(ac, pc))
    face = (pa @ nor) ** 2 / (nor @ nor)
    return np.sqrt(np.where(s < 2, edge, face))


def look(d, up=(0, 0, 1)):
    """rotation whose local z axis points along d (for ellipsoids and boxes
    laid along a limb or blade)"""
    z = np.asarray(d, float)
    z = z / (np.linalg.norm(z) + 1e-12)
    u = np.asarray(up, float)
    if abs(z @ u) > 0.95:
        u = np.array([0, 1.0, 0]) if abs(z[1]) < 0.9 else np.array([1.0, 0, 0])
    x = np.cross(u, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], 1)


def sphere(c, r, mat, tone=0.5, **k):
    return Prim('sphere', mat, tone, c=np.array(c, float), r=r, **k)


def ell(c, r, mat, tone=0.5, **k):
    if 'R' in k:
        k['R'] = np.asarray(k['R'], float)
    return Prim('ell', mat, tone, c=np.array(c, float), r=np.array(r, float), **k)


def cap(a, b, r, mat, tone=0.5, r1=None, **k):
    return Prim('cap', mat, tone, a=np.array(a, float), b=np.array(b, float), r=r,
                r1=r if r1 is None else r1, **k)


def box(c, h, mat, tone=0.5, **k):
    if 'R' in k:
        k['R'] = np.asarray(k['R'], float)
    return Prim('box', mat, tone, c=np.array(c, float), h=np.array(h, float), **k)


def disc(c, n, r, t, mat, tone=0.5, **k):
    n = np.array(n, float)
    return Prim('disc', mat, tone, c=np.array(c, float), n=n / np.linalg.norm(n), r=r, t=t, **k)


def cone(a, b, ra, rb, mat, tone=0.5, **k):
    return Prim('cone', mat, tone, a=np.array(a, float), b=np.array(b, float), ra=ra, rb=rb, **k)


def tri(a, b, c, t, mat, tone=0.5, **k):
    return Prim('tri', mat, tone, a=np.array(a, float), b=np.array(b, float),
                c=np.array(c, float), t=t, **k)


# ------------------------------------------------------------ transforms
def rot_z(deg):
    a = math.radians(deg)
    return np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])


def rot_x(deg):
    a = math.radians(deg)
    return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


def rot_y(deg):
    a = math.radians(deg)
    return np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])


def transform(prims, R=np.eye(3), t=(0, 0, 0), pivot=(0, 0, 0)):
    pv = np.array(pivot, float)
    tt = np.array(t, float)
    R = np.asarray(R, float)
    return [p.moved(lambda x: (R @ (x - pv)) + pv + tt, R) for p in prims]


# ------------------------------------------------------------ scene
def _scene(prims, P, need_idx=False):
    """smooth union where both prims allow blending; returns distance and,
    optionally, the index of the nearest primitive"""
    d = None
    idx = best = None
    for i, pr in enumerate(prims):
        di = pr.sdf(P)
        if d is None:
            d = di
            if need_idx:
                idx, best = np.zeros(di.shape, int), di
            continue
        if need_idx:
            m = di < best
            idx = np.where(m, i, idx)
            best = np.minimum(best, di)
        k = pr.smooth
        if k > 0:
            h = np.clip(0.5 + 0.5 * (di - d) / k, 0, 1)
            d = di * (1 - h) + d * h - k * h * (1 - h)
        else:
            d = np.minimum(d, di)
    if FLOOR:
        d = np.maximum(d, -P[:, 2])      # nothing below the floor
    return (d, idx) if need_idx else d


def _cull(prims, P, margin):
    """prims whose bounding spheres come within margin of any point in P"""
    lo, hi = P.min(0) - margin, P.max(0) + margin
    out = []
    for pr in prims:
        c, r = pr.bounds()
        if np.all(c + r >= lo) and np.all(c - r <= hi):
            out.append(pr)
    return out or prims[:1]


KEY = np.array([-0.55, -0.70, 0.62]); KEY /= np.linalg.norm(KEY)
FILL = np.array([0.75, -0.35, 0.15]); FILL /= np.linalg.norm(FILL)
KEY_COL = np.array([1.00, 0.88, 0.70])     # warm torchlight
FILL_COL = np.array([0.22, 0.28, 0.42])    # cool bounce
AMB_COL = np.array([0.10, 0.10, 0.12])

CACHE = os.path.join(os.path.dirname(__file__), '..', '.rcache')


def _key(prims, *args):
    h = hashlib.sha1()
    h.update(repr(args).encode())
    h.update(b'v7')
    for p in prims:
        h.update(repr((p.kind, p.mat, round(p.tone, 4), p.glow, p.smooth, p.seed)).encode())
        for kk in sorted(p.k):
            h.update(kk.encode())
            h.update(np.round(np.asarray(p.k[kk], float), 3).tobytes())
    return h.hexdigest()


FLOOR = True


_MOOD = None
MOODS = {
    # the status-bar faces: the same light but softer, so the shadow side still reads at 30 pixels
    'portrait_small': (np.array([-0.62, -0.55, 0.56]), np.array([0.80, 0.45, 0.10]),
                       np.array([1.05, 0.90, 0.72]), np.array([0.16, 0.20, 0.30]), np.array([0.035, 0.035, 0.045])),
    # low-key portrait light: a hard warm key from high left, almost no fill,
    # a cold rim from behind
    'portrait': (np.array([-0.92, -0.22, 0.42]), np.array([0.80, 0.45, 0.10]),
                 np.array([1.15, 0.96, 0.76]), np.array([0.13, 0.16, 0.24]), np.array([0.025, 0.024, 0.03])),
}


def render(prims, rotation, W, H, ground=0.0, ss=3, exposure=1.0, cache=True, dither=5, floor=True,
           mood=None, raw=False):
    """rotation 1..8 as the engine names them; returns a palette image with
    -1 = transparent. The model origin is at column W/2."""
    if mood:
        global KEY, FILL, KEY_COL, FILL_COL, AMB_COL
        saved = KEY, FILL, KEY_COL, FILL_COL, AMB_COL
        k_, f_, KEY_COL, FILL_COL, AMB_COL = MOODS[mood]
        KEY, FILL = k_ / np.linalg.norm(k_), f_ / np.linalg.norm(f_)
        global _MOOD
        _MOOD = mood
        try:
            return render(prims, rotation, W, H, ground, ss, exposure, cache, dither, floor, raw=raw)
        finally:
            KEY, FILL, KEY_COL, FILL_COL, AMB_COL = saved
            _MOOD = None
    if cache:
        k = _key(prims, rotation, W, H, ground, ss, exposure, dither, *(() if floor else ("nofloor",)),
                 *((_MOOD, 'soft4', tuple(np.round(np.concatenate(MOODS[_MOOD]), 3))) if _MOOD else ()), *(('raw',) if raw else ()))
        fn = os.path.join(CACHE, k[:2], k + '.npy')
        if os.path.exists(fn):
            return np.load(fn)
    global FLOOR
    FLOOR = floor
    img = _render(prims, rotation, W, H, ground, ss, exposure, dither, raw)
    FLOOR = True
    if cache:
        os.makedirs(os.path.dirname(fn), exist_ok=True)
        np.save(fn, img)
    return img


def _render(prims, rotation, W, H, ground, ss, exposure, dither, raw=False):
    theta = 180.0 - (rotation - 1) * 45.0
    R = rot_z(theta)
    wp = transform(prims, R)
    Wi, Hi = W * ss, H * ss
    rgbimg = np.zeros((Hi, Wi, 3))
    cov = np.zeros((Hi, Wi))
    cs = np.array([p.bounds()[0] for p in wp])
    rs = np.array([p.bounds()[1] for p in wp])
    ylo, yhi = (cs[:, 1] - rs).min() - 1, (cs[:, 1] + rs).max() + 1
    T = 12 * ss
    for ty in range(0, Hi, T):
        for tx in range(0, Wi, T):
            xs = (np.arange(tx, min(Wi, tx + T)) - Wi / 2 + 0.5) / ss
            zs = (Hi - np.arange(ty, min(Hi, ty + T)) - 0.5) / ss + ground
            # prims whose bounds overlap this tile's x/z extent
            m = ((cs[:, 0] + rs + 2 >= xs[0]) & (cs[:, 0] - rs - 2 <= xs[-1]) &
                 (cs[:, 2] + rs + 2 >= zs[-1]) & (cs[:, 2] - rs - 2 <= zs[0]))
            if not m.any():
                continue
            tp = [wp[i] for i in np.flatnonzero(m)]
            X, Z = np.meshgrid(xs, zs)
            X, Z = X.ravel(), Z.ravel()
            y = np.full(len(X), ylo)
            alive = np.arange(len(X))
            hits = []
            for it in range(160):
                if not len(alive):
                    break
                P = np.stack([X[alive], y[alive], Z[alive]], -1)
                d = _scene(tp, P)
                y[alive] += np.maximum(d, 0.02) * 0.9
                h = d < 0.04
                if h.any():
                    hits.append(alive[h])
                alive = alive[~h & (y[alive] < yhi)]
            if not hits:
                continue
            hr = np.concatenate(hits)
            P = np.stack([X[hr], y[hr], Z[hr]], -1)
            col = _shade(wp, P, R) * exposure
            r_, c_ = np.unravel_index(hr, (len(zs), len(xs)))
            rgbimg[ty + r_, tx + c_] = col
            cov[ty + r_, tx + c_] = 1
    # box-filter down to sprite resolution
    rgb = rgbimg.reshape(H, ss, W, ss, 3).sum((1, 3))
    c = cov.reshape(H, ss, W, ss).sum((1, 3))
    a = c / (ss * ss)
    col = rgb / np.maximum(c, 1)[..., None]
    # partially covered edge pixels fade towards a dark rim (no hard outline)
    if raw:     # float rgb + coverage, for painted portraits
        return np.concatenate([col, a[..., None]], -1)
    col = col * (0.45 + 0.55 * a[..., None])
    img = pal.quantize(col, dither).astype(np.int32)
    img[a < 0.42] = -1
    return img


def _shade(wp, P, R):
    wp = _cull(wp, P, 3.0)
    e = 0.12
    mats = [MATERIALS[p.mat] for p in wp]
    d0, idx = _scene(wp, P, True)
    # model-space position for surface noise (sticks to the model)
    Pm = P @ R
    bump_amp = np.array([m[4][0] for m in mats])[idx]
    bump_f = np.array([m[4][1] for m in mats])[idx]
    bump_s = np.array([m[4][2] for m in mats])[idx]
    seeds = np.array([p.seed for p in wp])[idx]

    def bumpf(Q):
        Qm = Q @ R
        sc = np.stack([bump_f, bump_f, bump_f * bump_s], -1)
        return fbm(Qm * sc + seeds[:, None] * 13.1, 2, 5) * bump_amp

    def total(Q):
        return _scene(wp, Q) - bumpf(Q) * 0.5
    N = np.zeros_like(P)
    for ax in range(3):
        o = np.zeros(3)
        o[ax] = e
        N[:, ax] = total(P + o) - total(P - o)
    N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-9
    # geometric normal for AO/shadows (no bump)
    # ambient occlusion
    ao = np.zeros(len(P))
    for i in range(1, 6):
        hh = i * 1.4
        ao += (hh - _scene(wp, P + N * hh)) / (2 ** i)
    ao = np.clip(1 - ao * 0.35, 0.15, 1)
    # soft shadow toward the key light
    sh = np.ones(len(P))
    t = np.full(len(P), 0.8)
    for _ in range(28):
        Q = P + N * 0.3 + KEY * t[:, None]
        dd = _scene(wp, Q)
        sh = np.minimum(sh, np.clip(6 * dd / t, 0, 1))
        t += np.clip(dd, 0.3, 4)
    sh = np.clip(sh, 0, 1) ** 1.4
    # albedo with blotches. Portraits blend the colours of neighbouring
    # parts across their smooth joins (lips into skin, brows into brow)
    # instead of switching hard at the nearest part.
    alb = np.zeros((len(P), 3))
    soft = _MOOD in ('portrait', 'portrait_small')
    if soft:
        ds = np.stack([p.sdf(P) for p in wp], 0)
        dmin = ds.min(0)
        ks = np.array([0.9 if p.smooth > 0.25 else 0.0 for p in wp])
        wts = np.where(ks[:, None] > 0, np.exp(-np.maximum(ds - dmin[None], 0) / np.maximum(ks[:, None], 1e-6)),
                       0.0)
        wts[idx, np.arange(len(P))] = np.maximum(wts[idx, np.arange(len(P))], 1.0)
        wts[wts < 0.03] = 0
        wsum = wts.sum(0)
    for i, (p, m) in enumerate(zip(wp, mats)):
        sel = (wts[i] > 0) if soft else (idx == i)
        if not sel.any():
            continue
        if m[0] is None:
            base = tex.ramp_rgb(p.mat, np.full(sel.sum(), p.tone)) / 255.0
        else:
            base = np.tile(np.array(m[0], float) / 255.0 * (0.5 + p.tone), (sel.sum(), 1))
        amp, fq = m[3]
        n = fbm(Pm[sel] * fq + p.seed * 7.7 + i * 0.37, 3, 11)
        n2 = fbm(Pm[sel] * fq * 4.0 + 3.3, 2, 23)
        v = 1 + (n - 0.5) * 2 * amp + (n2 - 0.5) * amp * 0.6
        if soft:
            alb[sel] += base * v[:, None] * (wts[i, sel] / wsum[sel])[:, None]
        else:
            alb[sel] = base * v[:, None]
    spec_k = np.array([m[1] for m in mats])[idx]
    shin = np.array([m[2] for m in mats])[idx]
    glow = np.array([p.glow for p in wp])[idx]
    V = np.array([0, -1.0, 0])
    kd = np.clip(N @ KEY, 0, 1)
    wrap = np.clip((N @ KEY + 0.3) / 1.3, 0, 1) * 0.15      # light wrap for soft skin
    fd = np.clip(N @ FILL, 0, 1)
    Hv = KEY + V
    Hv /= np.linalg.norm(Hv)
    sp = np.clip(N @ Hv, 0, 1) ** shin * spec_k * (kd > 0)
    sss = np.array([1.0 if p.mat.startswith('skin') or p.mat in ('lips', 'lipdark') else 0.0 for p in wp])[idx]
    if sss.any():   # light scattering under skin: a warm glow along the shadow edge
        edge = np.clip((N @ KEY + 0.45) / 0.9, 0, 1) * np.clip(1 - (N @ KEY), 0, 1)
        sss_term = (edge * sss)[:, None] * np.array([0.18, 0.07, 0.04])[None] * KEY_COL[None] * ao[:, None]
    rim = np.clip(1 + N @ V, 0, 1) ** 4 * 0.25
    sky = np.clip(N[:, 2] * 0.5 + 0.5, 0, 1)
    light = (AMB_COL[None] * (0.6 + 0.6 * sky[:, None]) * ao[:, None] +
             KEY_COL[None] * ((kd * sh)[:, None] * 1.25 + wrap[:, None] * ao[:, None]) +
             FILL_COL[None] * (fd * ao)[:, None] * 0.8 +
             rim[:, None] * FILL_COL[None] * ao[:, None])
    if sss.any():
        light = light + sss_term
    col = alb * light + (sp * sh)[:, None] * KEY_COL[None] * 0.9
    # emissive parts (eyes, embers, spells)
    gm = glow > 0
    if gm.any():
        col[gm] = col[gm] * (1 - glow[gm, None]) + alb[gm] * 1.6 * glow[gm, None]

    # filmic-ish curve then to 0..255
    col = 1 - np.exp(-col * 1.35)
    col = col ** (1 / 1.05)
    return np.clip(col * 255 * 1.08, 0, 255)


def crop(img, ox):
    """trim transparent margins; returns image, new origin x, top offset"""
    m = img >= 0
    if not m.any():
        return img[:1, :1], 0, 1
    cols = np.where(m.any(0))[0]
    x0, x1 = cols[0], cols[-1] + 1
    rows = np.where(m.any(1))[0]
    y0, y1 = rows[0], rows[-1] + 1
    return img[y0:y1, x0:x1], ox - x0, img.shape[0] - y0


# ------------------------------------------------------------ fake perspective
def perspective(prims, F=150.0, zc=70.0, S=1.0):
    """squeeze a model into a perspective view seen from y = -F through the
    screen point (x 0, z zc): nearer parts (smaller y) grow, farther parts
    shrink. Positions and sizes are scaled per primitive (per end point for
    capsules, cones and triangles), then everything by S."""
    def f(p):
        return S * F / max(F * 0.25, F + p[1])

    def P(p):
        k = f(p)
        return np.array([p[0] * k, p[1], zc + (p[2] - zc) * k])
    out = []
    for pr in prims:
        q = Prim.__new__(Prim)
        q.__dict__.update(pr.__dict__)
        k = dict(pr.k)
        if pr.kind == 'cap':
            fa, fb = f(k['a']), f(k['b'])
            k['a'], k['b'] = P(k['a']), P(k['b'])
            k['r'], k['r1'] = k['r'] * fa, k['r1'] * fb
        elif pr.kind == 'cone':
            fa, fb = f(k['a']), f(k['b'])
            k['a'], k['b'] = P(k['a']), P(k['b'])
            k['ra'], k['rb'] = k['ra'] * fa, k['rb'] * fb
            k['round'] = k.get('round', 0) * (fa + fb) / 2
        elif pr.kind == 'tri':
            c = (k['a'] + k['b'] + k['c']) / 3
            k['t'] = k['t'] * f(c)
            k['a'], k['b'], k['c'] = P(k['a']), P(k['b']), P(k['c'])
        else:
            fc = f(k['c'])
            k['c'] = P(k['c'])
            for key in ('r', 't', 'round'):
                if key in k:
                    k[key] = k[key] * fc
            if 'h' in k:
                k['h'] = k['h'] * fc
        q.k = k
        out.append(q)
    return out
