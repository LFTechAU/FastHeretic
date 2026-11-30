"""The 640x480 16-colour loading screen (STARTUP lump): Little Fort on its
hill under the moon, the LYTELFORT title, and an empty loading bar that the
engine fills in (st_start.c draws the bar inside BAR)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# 16 colours (8-bit RGB; stored as 6-bit VGA DAC values)
PAL16 = [
    (0, 0, 0), (10, 12, 30), (22, 28, 58), (46, 54, 86),       # 0 black .. 3 slate
    (40, 40, 44), (84, 84, 92), (150, 146, 140), (226, 218, 196),  # 4..7 greys, bone
    (40, 26, 16), (82, 58, 34), (22, 34, 20), (52, 70, 38),     # 8 brown 9 earth 10 moor 11 moss
    (110, 20, 12), (214, 96, 24), (232, 176, 60), (255, 236, 150),  # 12 ember red .. 15 pale gold
]
BAR = (64, 432, 576, 448)       # x0, y0, x1, y1 of the bar's inside (x multiples of 8)
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
FONT2 = '/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf'


def _hill(x, base, amp, freq, seed):
    rng = np.random.default_rng(seed)
    ph = rng.random(4) * 6.28
    return base - amp * (0.55 * np.sin(x * freq + ph[0]) + 0.3 * np.sin(x * freq * 2.3 + ph[1])
                         + 0.15 * np.sin(x * freq * 5.1 + ph[2]))


def picture():
    W, H = 640, 480
    img = np.zeros((H, W, 3), np.float64)
    y = np.arange(H)[:, None]
    # night sky: deep navy at the top to slate at the horizon
    t = np.clip(y / 300.0, 0, 1)
    sky = (np.array(PAL16[1]) * (1 - t)[..., None] + np.array(PAL16[3]) * t[..., None])
    img[:] = sky
    rng = np.random.default_rng(7)
    for _ in range(140):                         # stars
        sx, sy = rng.integers(0, W), rng.integers(0, 260)
        img[sy, sx] = PAL16[7] if rng.random() < 0.3 else PAL16[5]
    # the moon with a soft halo
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.hypot(xx - 540, yy - 196)
    img += (np.clip(1 - d / 140, 0, 1) ** 2)[..., None] * np.array([40, 40, 46])
    moon = d < 34
    img[moon] = PAL16[7]
    img[moon & (np.hypot(xx - 548, yy - 190) < 7)] = PAL16[6]      # a crater or two
    img[moon & (np.hypot(xx - 530, yy - 205) < 5)] = PAL16[6]
    x = np.arange(W)
    # far moor ridges, then the fort's hill in the middle, then the near moor
    for base, amp, freq, seed, col in ((330, 18, 0.012, 1, PAL16[2]), (360, 22, 0.017, 2, PAL16[10])):
        top = _hill(x, base, amp, freq, seed)
        img[y >= top[None, :]] = col
    hill = 368 - 120 * np.exp(-((x - 320) / 150.0) ** 2) + 4 * np.sin(x * 0.05)
    img[(y >= hill[None, :])] = PAL16[11]           # moonlit rim of the hill
    img[(y >= hill[None, :] + 3)] = PAL16[10]
    near = _hill(x, 420, 14, 0.02, 5)
    img[y >= near[None, :]] = PAL16[8]
    pic = Image.fromarray(img.clip(0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(pic)
    # Little Fort: a stone wall ring with towers and the keep, black against the moon-lit sky
    hy = 252
    dark = PAL16[0]
    dr.rectangle((236, hy - 18, 404, hy + 8), fill=dark)                 # curtain wall
    for i in range(236, 404, 10):                                        # battlements
        dr.rectangle((i, hy - 24, i + 5, hy - 18), fill=dark)
    for tx in (226, 396):                                                # corner towers
        dr.rectangle((tx, hy - 42, tx + 18, hy + 8), fill=dark)
        dr.polygon([(tx - 3, hy - 42), (tx + 9, hy - 60), (tx + 21, hy - 42)], fill=dark)
    dr.rectangle((292, hy - 64, 350, hy), fill=dark)                    # the keep
    for i in range(292, 350, 9):
        dr.rectangle((i, hy - 70, i + 5, hy - 64), fill=dark)
    dr.rectangle((314, hy - 96, 328, hy - 64), fill=dark)               # watch turret
    dr.polygon([(310, hy - 96), (321, hy - 116), (332, hy - 96)], fill=dark)
    dr.line((321, hy - 116, 321, hy - 130), fill=dark, width=2)         # banner pole
    dr.polygon([(322, hy - 130), (340, hy - 126), (322, hy - 121)], fill=PAL16[12])
    for wx, wy in ((302, hy - 48), (334, hy - 48), (318, hy - 30), (232, hy - 30), (402, hy - 30)):
        dr.rectangle((wx, wy, wx + 3, wy + 6), fill=PAL16[14])           # lit windows
    dr.rectangle((312, hy - 4, 330, hy + 8), fill=PAL16[13])             # the open gate's fire glow
    # the road winding down from the gate
    pts = [(321, hy + 8), (300, 300), (350, 340), (290, 390), (330, 480)]
    dr.line(pts, fill=PAL16[9], width=5, joint='curve')
    # the title
    f = ImageFont.truetype(FONT, 72)
    title = 'LYTELFORT'
    tw = dr.textlength(title, font=f)
    tx, ty = (W - tw) / 2, 26
    for ox, oy in ((4, 4), (3, 3)):
        dr.text((tx + ox, ty + oy), title, font=f, fill=PAL16[12])
    dr.text((tx, ty), title, font=f, fill=PAL16[14])
    dr.text((tx, ty - 1), title, font=f, fill=PAL16[15], stroke_width=0)
    f2 = ImageFont.truetype(FONT2, 20)
    sub = 'the little fort on the moor'
    sw = dr.textlength(sub, font=f2)
    dr.text(((W - sw) / 2, 108), sub, font=f2, fill=PAL16[6])
    # the loading bar's frame and label
    x0, y0, x1, y1 = BAR
    dr.rectangle((x0 - 4, y0 - 4, x1 + 3, y1 + 3), fill=PAL16[0], outline=PAL16[14])
    dr.rectangle((x0 - 2, y0 - 2, x1 + 1, y1 + 1), outline=PAL16[9])
    f3 = ImageFont.truetype(FONT, 14)
    dr.text((x0, y0 - 24), 'Waking the dead...', font=f3, fill=PAL16[6])
    f4 = ImageFont.truetype(FONT, 11)
    cr = 'LFTech'
    dr.text((W - 12 - dr.textlength(cr, font=f4), H - 20), cr, font=f4, fill=PAL16[5])
    return pic


def quantize16(pic):
    """nearest of the 16 colours with a light ordered dither"""
    a = np.asarray(pic, np.float64)
    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.5
    H, W = a.shape[:2]
    a = a + np.tile(bayer, (H // 4 + 1, W // 4 + 1))[:H, :W, None] * 18
    P = np.array(PAL16, np.float64)
    d = ((a[:, :, None, :] - P[None, None]) ** 2).sum(-1)
    return d.argmin(-1).astype(np.uint8)


def lump():
    idx = quantize16(picture())
    # keep the bar's inside black (index 0) so the engine's fill shows cleanly
    x0, y0, x1, y1 = BAR
    idx[y0:y1, x0:x1] = 0
    pal = bytes(v >> 2 for c in PAL16 for v in c)
    planes = b''
    for p in range(4):
        bits = ((idx >> p) & 1).astype(np.uint8)
        planes += np.packbits(bits, axis=1).tobytes()
    assert len(planes) == 153600
    return pal + planes, idx


def title320():
    """the same picture at 320x200 in the game's palette, for the TITLE page"""
    from . import pal
    pic = picture().resize((320, 240), Image.LANCZOS).crop((0, 0, 320, 200))
    return pal.quantize(np.asarray(pic, np.float64), 6)


def preview(path):
    _, idx = lump()
    rgb = np.array(PAL16, np.uint8)[idx]
    x0, y0, x1, y1 = BAR
    rgb[y0:y0 + 5, x0:x0 + 320] = PAL16[14]       # show a part-filled bar
    rgb[y0 + 5:y1 - 4, x0:x0 + 320] = PAL16[13]
    rgb[y1 - 4:y1, x0:x0 + 320] = PAL16[12]
    Image.fromarray(rgb).save(path)
