"""The scenery blocks of a part (addresses in tools/parts.py): the table at &8730 holds, for each block, a pointer stored relative to the
file (add &3450 in part I, &4732 in part II); a block is [height in lines][width in bytes][width*height bytes
of mode 0 pixels]. The table has no count (see blocks()).

    python3 tools/blocks.py 1 build/p1_play.state build/blocks_p1.png [build/sprites_p1.png]

Contact sheets are game material: build/ only.
"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)

from parts import PARTS


def blocks(ram, part=1):
    """[(index, address, width_bytes, height, data)]. The table has no count: it ends at the first entry
    whose pointer goes backwards or whose header is not plausible (the bytes after the table)."""
    TABLE, RELOC = PARTS[part]['block_table'], PARTS[part]['block_reloc']
    out, last = [], -1
    for i in range(256):
        p = ram[TABLE + 2 * i] | ram[TABLE + 2 * i + 1] << 8
        a = (p + RELOC) & 0xFFFF
        h, w = ram[a], ram[a + 1]               # height in lines first, then width in bytes
        if p < last or not (0 < w <= 60 and 0 < h <= 112):
            break
        out.append((i, a, w, h, bytes(ram[a + 2:a + 2 + w * h])))
        last = p
    return out


def sprites(ram, part=1):
    """The sprite frames: the same [height][width][pixels] layout, one after the other, with no table.
    Bytes that cannot start a frame (padding) are skipped; returns the frames and the skipped addresses."""
    lo, hi = PARTS[part]['sprites']
    out, skipped, a = [], [], lo
    while a < hi:
        h, w = ram[a], ram[a + 1]
        if 0 < h <= 112 and 0 < w <= 30 and a + 2 + h * w <= hi:
            out.append((len(out), a, w, h, bytes(ram[a + 2:a + 2 + h * w])))
            a += 2 + h * w
        else:
            skipped.append(a); a += 1
    return out, skipped


def sheet(items, pal, path, cols=8):
    from PIL import Image, ImageDraw
    S = 3
    cw = max(b[2] for b in items) * 4 + 8
    rh = max(b[3] for b in items) * 2 + 14
    img = Image.new('RGB', (cw * cols * S, rh * ((len(items) + cols - 1) // cols) * S), (40, 40, 40))
    px = img.load(); d = ImageDraw.Draw(img)
    for n, (i, a, w, h, data) in enumerate(items):
        ox, oy = (n % cols) * cw, (n // cols) * rh
        d.text((ox * S + 2, oy * S + 2), '%d %dx%d' % (i, w * 2, h), fill=(255, 255, 0))
        for y in range(h):
            for x in range(w):
                b = data[y * w + x]
                for k in range(2):
                    p = (((b >> (7 - k)) & 1) | (((b >> (3 - k)) & 1) << 1) | (((b >> (5 - k)) & 1) << 2)
                         | (((b >> (1 - k)) & 1) << 3))
                    for dx in range(2 * S):
                        for dy in range(2 * S):
                            px[(ox + x * 4 + k * 2) * S + dx, (oy + 12 + y * 2) * S + dy] = pal[p]
    img.save(path)


if __name__ == '__main__':
    from PIL import Image, ImageDraw
    from emulation.machine import restore
    from emulation.screen import HW
    part = int(sys.argv[1]); c = restore(sys.argv[2]); ram = c.ram_image()
    pal = [HW[x & 31] for x in c.pal[:16]]
    bl = blocks(ram, part)
    sheet(bl, pal, sys.argv[3])
    print(len(bl), 'blocks,', sum(2 + b[2] * b[3] for b in bl), 'bytes, from &%04X' % bl[0][1])
    if len(sys.argv) > 4:
        sp, skipped = sprites(ram, part)
        sheet(sp, pal, sys.argv[4], cols=10)
        print(len(sp), 'sprite frames,', sum(2 + b[2] * b[3] for b in sp), 'bytes, &%04X-&%04X;' % PARTS[part]['sprites'],
              len(skipped), 'padding bytes')
