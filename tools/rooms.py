"""Draws every room of a part with the game's own room routine (&27FF in part I, &28EF in part II;
addresses in tools/parts.py), on the emulated machine, and saves
the clean background it builds (&8AE8). The routine also builds the room's list of collision boxes
(&8064: type, x, y, width, height, 5 bytes each, ended by &FF). The room table at &82B8 has 3-byte entries: a pointer stored relative to the data (add
&2C4E) and the record's length. Each room is drawn from the same snapshot, so rooms do not affect each other.

    python3 tools/rooms.py 1 build/p1_joy.state build/rooms_p1.png      # game material: build/ only
    python3 tools/rooms.py 2 build/p2_joy.state build/rooms_p2.png
"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)
from emulation.machine import restore
from emulation.screen import HW

from parts import PARTS
BACKGROUND = 0x8AE8


def room_table(ram, part=1):
    ROOMS, RELOC = PARTS[part]['room_table'], PARTS[part]['room_reloc']
    out, expect = [], 0
    for r in range(64):
        a = ROOMS + 3 * r
        p, n = ram[a] | ram[a + 1] << 8, ram[a + 2]
        if p != expect or n == 0:
            break
        out.append((r, (p + RELOC) & 0xFFFF, n)); expect = p + n
    return out


def draw(state, r, part=1):
    P = PARTS[part]
    c = restore(state); R, mem = c.R, c.mem
    mem[P['room_var']] = r
    SENT = 0xBE00
    sp = (R[12] - 2) & 0xFFFF
    mem[sp], mem[sp + 1] = SENT & 255, SENT >> 8
    R[12], R[24] = sp, P['draw_room']
    steps = 0
    while R[24] != SENT:
        c.run(1); steps += 1
        if steps > 20_000_000:
            raise TimeoutError('room %d' % r)
    # the routine clears both buffers, draws the blocks into the clean background and copies it to the
    # work buffer: the room is read from the clean background, 60 bytes a line
    lines = [bytes(c.ram(BACKGROUND + 60 * y + x) for x in range(60)) for y in range(112)]
    boxes, a = [], P['boxes']
    while c.ram(a) != 0xFF and len(boxes) < 64:
        boxes.append(tuple(c.ram(a + k) for k in range(5))); a += 5
    draw.boxes = boxes                     # the room's collision list, as the game built it
    return lines, [HW[x & 31] for x in c.pal[:16]], steps


if __name__ == '__main__':
    from PIL import Image, ImageDraw
    part, state, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    c = restore(state); ram = c.ram_image()
    table = room_table(ram, part)
    print(len(table), 'rooms, &%04X-&%04X, %d bytes' % (table[0][1], table[-1][1] + table[-1][2], sum(t[2] for t in table)))
    S, cols = 2, 4
    W, H = 240, 224 + 14
    img = Image.new('RGB', (W * cols * S, H * ((len(table) + cols - 1) // cols) * S), (40, 40, 40))
    px = img.load(); d = ImageDraw.Draw(img)
    for r, a, n in table:
        lines, pal, steps = draw(state, r, part)
        ox, oy = (r % cols) * W, (r // cols) * H
        d.text((ox * S + 2, oy * S + 2), 'room %d (%d bytes)' % (r, n), fill=(255, 255, 0))
        for y, line in enumerate(lines):
            for x, b in enumerate(line):
                for k in range(2):
                    p = (((b >> (7 - k)) & 1) | (((b >> (3 - k)) & 1) << 1) | (((b >> (5 - k)) & 1) << 2)
                         | (((b >> (1 - k)) & 1) << 3))
                    for dx in range(2 * S):
                        for dy in range(2 * S):
                            px[(ox + (x * 2 + k) * 2) * S + dx, (oy + 14 + y * 2) * S + dy] = pal[p]
        print('room', r, steps, 'steps', flush=True)
    img.save(out)
