"""Shared rig and body-part builders for Hollow's rendered characters.

Everything is in map units, model space: x right, y forward, z up, with the
feet on z = 0."""
import math
import numpy as np
from .render3d import sphere, ell, cap, box, disc, tri, look, transform, rot_x, rot_y, rot_z

V = lambda *a: np.array(a, float)


def unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) + 1e-12)


def _down(pitch, roll=0.0):
    """unit vector pointing down, swung forward by pitch and out by roll (deg)"""
    p, r = math.radians(pitch), math.radians(roll)
    v = V(0, math.sin(p), -math.cos(p))
    return V(v[0] * math.cos(r) + math.sin(r) * abs(v[2]), v[1], v[2] * math.cos(r))


class Body:
    """a humanoid rig: proportions + pose -> joint positions.

    Pose keys (degrees): lean (forward bend of the torso), twist (turn of
    the shoulders), headfwd (units), headtilt, larm/rarm (swing forward),
    larmout/rarmout (abduction), lelbow/relbow, lleg/rleg, lknee/rknee, bob."""
    def __init__(self, hip=30, torso=26, shoulder=11, hipw=6, head=6.5, uarm=15, farm=14,
                 thigh=16, shin=15, limb=3.5, legr=4.0, neck=2.5):
        self.__dict__.update({k: v for k, v in locals().items() if k != 'self'})

    def joints(self, pose):
        g = pose.get
        lean = g('lean', 0)
        R = rot_x(-lean) @ rot_z(g('twist', 0))
        hip = V(0, 0, self.hip + g('bob', 0))
        J = {'hip': hip, 'R': R}
        J['neck'] = hip + R @ V(0, 0, self.torso)
        Rh = R @ rot_x(-g('headtilt', 0))
        J['Rh'] = Rh
        J['head'] = J['neck'] + R @ V(0, g('headfwd', 1.5), 0) + Rh @ V(0, 0, self.head + self.neck)
        for side, s in (('l', -1), ('r', 1)):
            sh = J['neck'] + R @ V(s * self.shoulder, 0, -2)
            ua = _down(g(side + 'arm', 0) + lean, g(side + 'armout', 10))
            ua[0] *= s
            el = sh + ua * self.uarm
            fa = _down(g(side + 'arm', 0) + lean + g(side + 'elbow', 15), g(side + 'armout', 10) * 0.5)
            fa[0] *= s
            hand = el + fa * self.farm
            J[side + 'sh'], J[side + 'el'], J[side + 'hand'] = sh, el, hand
            hp = hip + V(s * self.hipw, 0, 0)
            th = _down(g(side + 'leg', 0), g(side + 'legout', 3))
            th[0] *= s
            kn = hp + th * self.thigh
            sn = _down(g(side + 'leg', 0) - g(side + 'knee', 5), 2)
            sn[0] *= s
            ft = kn + sn * self.shin
            J[side + 'hipj'], J[side + 'knee'], J[side + 'foot'] = hp, kn, ft
        return J


def walk_pose(phase, stride=25, lean=8, arms=20):
    a = math.sin(phase * 2 * math.pi)
    return dict(lean=lean, lleg=a * stride, rleg=-a * stride,
                lknee=max(0, -a) * 35 + 6, rknee=max(0, a) * 35 + 6,
                larm=-a * arms, rarm=a * arms, bob=-abs(a) * 1.5,
                twist=a * 6)


# ------------------------------------------------------------ parts
def limb(a, b, r0, r1, mat, tone=0.5, bulge=1.25, at=0.35, **k):
    """a limb segment with a muscle belly"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    out = [cap(a, b, r0, mat, tone, r1=r1, **k)]
    if bulge > 1.0 and L > 1:
        c = a + (b - a) * at
        rr = (r0 + (r1 - r0) * at) * bulge
        out.append(ell(c, (rr, rr * 0.92, L * 0.3), mat, tone, R=look(b - a), **k))
    return out


def hand(wrist, el, size, mat, tone=0.5, claws=None, curl=0.5, fingers=4, spread=1.0, grip=False):
    """palm and fingers at the end of the forearm (el -> wrist)"""
    d = unit(wrist - el)
    Rh = look(d)
    side, palm = Rh[:, 0], Rh[:, 1]
    out = [ell(wrist + d * size * 0.6, (size * 0.75, size * 0.42, size * 0.8), mat, tone, R=Rh)]
    fl = size * 1.15
    for i in range(fingers):
        u = (i - (fingers - 1) / 2) / max(1, fingers - 1)
        base = wrist + d * size * 1.25 + side * u * size * 1.1 * spread
        c = 1.0 if grip else curl
        mid = base + d * fl * 0.55 * (1 - c * 0.4) + palm * fl * 0.3 * c
        tip = mid + d * fl * 0.45 * (1 - c) + palm * fl * 0.45 * c
        r = size * 0.24
        out.append(cap(base, mid, r, mat, tone, r1=r * 0.9))
        out.append(cap(mid, tip, r * 0.9, mat, tone, r1=r * 0.75))
        if claws:
            out.append(cap(tip, tip + unit(tip - mid) * size * 0.9 + palm * size * 0.3,
                           r * 0.7, claws, 0.5, r1=0.08, smooth=0.2))
    # thumb
    tb = wrist + d * size * 0.7 - side * size * 0.7 + palm * size * 0.3
    tt = tb + d * fl * 0.5 + palm * fl * 0.35 + side * size * 0.2
    out.append(cap(tb, tt, size * 0.26, mat, tone, r1=size * 0.2))
    return out


def foot(ankle, size, mat, tone=0.5, yaw=0.0, toes=0, claws=None):
    f = rot_z(yaw) @ V(0, 1, 0)
    out = [ell(ankle + V(0, 0, -size * 0.2) + f * size * 0.8,
               (size * 0.55, size * 1.25, size * 0.42), mat, tone, R=rot_z(yaw))]
    out.append(sphere(ankle + V(0, -size * 0.25, -size * 0.1), size * 0.5, mat, tone))
    for i in range(toes):
        u = (i - (toes - 1) / 2) / max(1, toes - 1)
        b = ankle + f * size * 1.6 + rot_z(yaw) @ V(u * size * 0.8, 0, -size * 0.35)
        t = b + f * size * 0.9 + V(0, 0, -size * 0.15)
        out.append(cap(b, t, size * 0.22, mat, tone, r1=size * 0.16))
        if claws:
            out.append(cap(t, t + f * size * 0.6 + V(0, 0, -size * 0.2), size * 0.14, claws, 0.5,
                           r1=0.05, smooth=0.1))
    return out


def torso(J, b, mat, tone=0.5, chest=1.0, gut=1.0, gaunt=0.0, pecs=True):
    """chest, belly, pelvis and shoulders in the torso frame"""
    R, hip, neck = J['R'], J['hip'], J['neck']
    sw = b.shoulder
    t = b.torso
    out = []
    out.append(ell(neck + R @ V(0, 0.3, -t * 0.28), (sw * 0.78 * chest, 5.2 * chest, t * 0.34),
                   mat, tone, R=R))
    out.append(ell(hip + R @ V(0, 0.6 * gut, t * 0.3), (sw * 0.58 * gut, 4.4 * gut, t * 0.3),
                   mat, tone, R=R))
    out.append(ell(hip + V(0, 0, 1), (b.hipw + 3.2, 4.6, 4.6), mat, tone))
    for s in (-1, 1):
        out.append(sphere(J['lsh' if s < 0 else 'rsh'], b.limb * 1.35, mat, tone))
        out.append(cap(neck + R @ V(0, -1, 1), J['lsh' if s < 0 else 'rsh'], 2.4, mat, tone, r1=1.8))
        if pecs:
            out.append(ell(neck + R @ V(s * sw * 0.38, 3.6 * chest, -t * 0.22),
                           (sw * 0.36, 2.0, t * 0.14), mat, tone, R=R))
        out.append(ell(hip + V(s * 3.4, -3.2, 0), (3.6, 3.0, 4.0), mat, tone))     # glutes
    if gaunt:
        # ribs along the flanks
        for i in range(5):
            z = -t * 0.12 - i * t * 0.085
            for s in (-1, 1):
                p0 = neck + R @ V(s * 2.5, -4.6, z + 1)
                p1 = neck + R @ V(s * sw * 0.8 * chest, 0.4, z - 0.5)
                p2 = neck + R @ V(s * sw * 0.45, 4.8 * chest, z - 2.4)
                out.append(cap(p0, p1, 0.85 * gaunt, mat, tone * 0.95, smooth=0.9))
                out.append(cap(p1, p2, 0.85 * gaunt, mat, tone * 0.95, smooth=0.9))
        for i in range(7):
            out.append(sphere(hip + R @ V(0, -4.2 + (i > 4) * 0.5, 3 + i * t * 0.12), 1.25 * gaunt,
                              mat, tone * 0.9, smooth=0.8))
    out.append(cap(neck, neck + J['Rh'] @ V(0, 0.8, b.neck + 1.5), b.limb * 0.8, mat, tone))
    return out


def blood_pool(phase, r=18, at=(0, -8)):
    if phase < 0.45:
        return []
    k = min(1, (phase - 0.45) * 2.2)
    return [ell((at[0], at[1], 0.15), (r * k, r * 0.8 * k, 0.5), 'blood', 0.5, smooth=0),
            ell((at[0] + r * 0.4 * k, at[1] - r * 0.3 * k, 0.15), (r * 0.4 * k, r * 0.35 * k, 0.5),
                'blood', 0.45, smooth=0)]


def fall(prims, phase, back=True, sideways=0.0):
    """death: topple about the feet onto the floor"""
    ang = min(1, phase * 1.5) ** 1.6 * 84
    R = rot_y(-sideways * ang) @ rot_x((ang if back else -ang) * (1 - abs(sideways) * 0.7))
    return transform(prims, R)


def flatten(prims, k, floor=0.4):
    """press a model towards the floor (melting, collapsing)"""
    return transform(prims, np.diag([1 + k * 0.35, 1 + k * 0.35, max(floor, 1 - k)]))


def icify(prims):
    """frozen statue: everything turns to pale ice"""
    out = transform(prims, np.eye(3))
    for p in out:
        p.mat = 'icy'
        p.tone = 0.55 + (p.tone - 0.5) * 0.3
        p.glow = 0.0
    return out


def chunks(mats, n, phase, seed=1, size=3.0, spread=14, rot=True):
    """gibs / debris lying or flying"""
    rng = np.random.RandomState(seed)
    out = []
    for i in range(n):
        m = mats[i % len(mats)]
        ang = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(0.2, 1) * spread * min(1, phase * 1.5 + 0.2)
        hgt = max(0, math.sin(min(1, phase) * math.pi) * rng.uniform(4, 16))
        c = V(math.cos(ang) * dist, math.sin(ang) * dist, size * 0.5 + hgt)
        r = size * rng.uniform(0.5, 1.1)
        out.append(ell(c, (r * 1.3, r, r * 0.8), m, 0.5,
                       R=rot_z(rng.uniform(0, 360)) @ rot_x(rng.uniform(0, 360) if rot else 0)))
    return out
