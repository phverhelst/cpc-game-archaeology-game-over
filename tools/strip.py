"""Renders a memory range as mode 0 graphics, W bytes wide, in columns of H lines, with the game's palette,
to look for graphics. Writes a PNG under build/ (game material: never committed).

    python3 tools/strip.py build/p1_play.state 4000 7000 6 192 build/strip.png
"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)
from PIL import Image, ImageDraw
from emulation.machine import restore
from emulation.screen import HW

def mode0(b):
    return [(((b >> (7 - i)) & 1) | (((b >> (3 - i)) & 1) << 1) | (((b >> (5 - i)) & 1) << 2)
             | (((b >> (1 - i)) & 1) << 3)) for i in range(2)]

state, lo, hi, w, h, out = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
c = restore(state); ram = c.ram_image()
pal = [HW[x & 31] for x in c.pal[:16]]
n = (hi - lo + w - 1) // w                       # lines
cols = (n + h - 1) // h
S = 3                                            # scale
img = Image.new('RGB', ((w * 2 * 2 + 6) * cols * S, (h + 12) * S), (40, 40, 40))
px = img.load()
for k in range(n):
    col, y = divmod(k, h)
    a = lo + k * w
    for j in range(w):
        for i, p in enumerate(mode0(ram[(a + j) & 0xFFFF])):
            x = col * (w * 4 + 6) + j * 4 + i * 2
            for dx in range(2):
                for dy in range(S):
                    for ex in range(S):
                        px[(x + dx) * S + ex, (y + 12) * S + dy] = pal[p]
d = ImageDraw.Draw(img)
for col in range(cols):
    d.text((col * (w * 4 + 6) * S + 2, 2), '%04X' % (lo + col * h * w), fill=(255, 255, 0))
img.save(out)
print(out, n, 'lines,', cols, 'columns')
