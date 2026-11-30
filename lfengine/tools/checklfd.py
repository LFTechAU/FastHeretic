"""sanity checks for LYTEL.LFD maps + a top-down PNG of each map"""
import struct, sys
from PIL import Image, ImageDraw
d = open(sys.argv[1], 'rb').read()
n, do = struct.unpack('<II', d[4:12])
ch = {}
for i in range(n):
    nm, o, s = struct.unpack('<8sII', d[do + 16 * i:do + 16 * i + 16])
    ch[nm.rstrip(b'\0').decode()] = d[o:o + s]
for k in sorted(ch):
    if not k.startswith('MAP'): continue
    m = ch[k]
    ns, nw, nt, ng = struct.unpack('<HHHH', m[40:48])
    S = [struct.unpack('<6fHHHHBBHHH', m[48 + 40 * i:88 + 40 * i]) for i in range(ns)]
    wo = 48 + 40 * ns
    W = [struct.unpack('<ffhHHHfhHB5B2x', m[wo + 32 * i:wo + 32 * i + 32]) for i in range(nw)]
    bad = 0
    xs = [w[0] for w in W]; ys = [w[1] for w in W]
    x0, y0, sc = min(xs) - 16, max(ys) + 16, 800 / max(max(xs) - min(xs) + 32, max(ys) - min(ys) + 32)
    im = Image.new('RGB', (820, 820)); dr = ImageDraw.Draw(im)
    for si, s in enumerate(S):
        f, c = s[6], s[7]
        pts = [(W[f + j][0], W[f + j][1]) for j in range(c)]
        for j in range(c):
            a, b, cc = pts[j], pts[(j + 1) % c], pts[(j + 2) % c]
            cr = (b[0] - a[0]) * (cc[1] - a[1]) - (b[1] - a[1]) * (cc[0] - a[0])
            if cr > 1e-6: bad += 1; print(k, 'sector', si, 'not convex/cw')
            nx = W[f + j][2]
            if nx >= 0:
                # the back sector must have the reverse wall
                g, gc = S[nx][6], S[nx][7]
                ok = any(abs(W[g + q][0] - b[0]) < 1e-3 and abs(W[g + q][1] - b[1]) < 1e-3 and W[g + q][2] == si for q in range(gc))
                if not ok: bad += 1; print(k, 'portal', si, '->', nx, 'not mirrored')
            col = (255, 255, 255) if nx < 0 else (90, 90, 160)
            P = lambda p: ((p[0] - x0) * sc + 10, (y0 - p[1]) * sc + 10)
            dr.line([P(a), P(b)], fill=col)
    im.save('/tmp/claude-0/%s.png' % k)
    print(k, ns, 'sectors', nw, 'walls', 'problems:', bad)
