"""Builds a memory image of a ZX Spectrum part from its TAP file (Dinamic's Spanish original, 48K): the
40-byte loader (block 3, at &61A8) loads the screen, then the game block at &7B84 and jumps there.
The game block is not packed: it is copied to &7B84 as it is. Writes build/zx/<name>.img (64 KB).

    python3 tools/zx_image.py original/zx/GAME1PT1.TAP
"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)

path = sys.argv[1]
d = open(path, 'rb').read()
blocks, i = [], 0
while i < len(d):
    n = d[i] | d[i + 1] << 8
    blocks.append(d[i + 2:i + 2 + n]); i += 2 + n
game = blocks[5][1:-1]                     # flag byte and checksum removed
m = bytearray(65536); m[0x7B84:0x7B84 + len(game)] = game[:65536 - 0x7B84]
os.makedirs('build/zx', exist_ok=True)
out = 'build/zx/%s.img' % os.path.splitext(os.path.basename(path))[0]
open(out, 'wb').write(bytes(m))
print(out, len(game), 'bytes at &7B84')
