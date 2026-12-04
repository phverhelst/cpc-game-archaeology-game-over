"""The CPC screen as the CRTC addresses it: width R1, height R6, character lines of R9+1 scan lines, start
address R12/R13 (hardware scrolling included). Renders from a 64 KB RAM image with a hardware palette."""
from PIL import Image
from cpcarch.cpcgfx import HW


def address(crtc, row, ra, col):
    ma = ((crtc.get(12, 0x30) << 8) | crtc.get(13, 0)) + row * crtc.get(1, 40) + col
    return ((ma & 0x3000) << 2) | ((ra & 7) << 11) | ((ma & 0x3FF) << 1)


def render(ram, crtc, pal_hw, mode, path=None):
    w, h, rl = crtc.get(1, 40), crtc.get(6, 25), (crtc.get(9, 7) & 7) + 1
    pal = [HW[c & 31] for c in pal_hw[:16]]
    W, H = w * 16, h * rl
    img = Image.new('RGB', (W, H))
    px = img.load()
    for row in range(h):
        for ra in range(rl):
            y = row * rl + ra
            for col in range(w):
                a = address(crtc, row, ra, col)
                for k in range(2):
                    b = ram[(a + k) & 0xFFFF]
                    x0 = col * 16 + k * 8
                    if mode == 2:
                        for i in range(8): px[x0 + i, y] = pal[(b >> (7 - i)) & 1]
                    elif mode == 1:
                        for i in range(4):
                            p = ((b >> (7 - i)) & 1) | ((b >> (3 - i)) & 1) << 1
                            px[x0 + 2 * i, y] = px[x0 + 2 * i + 1, y] = pal[p]
                    else:
                        for i in range(2):
                            p = (((b >> (7 - i)) & 1) | (((b >> (3 - i)) & 1) << 1) | (((b >> (5 - i)) & 1) << 2)
                                 | (((b >> (1 - i)) & 1) << 3))
                            for q in range(4): px[x0 + 4 * i + q, y] = pal[p]
    img = img.resize((W, H * 2))
    if path:
        img.save(path)
    return img
