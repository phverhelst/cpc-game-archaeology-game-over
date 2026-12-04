"""A model of the room routine (part I &27FF, part II &28EF), written from its decompiled listing
(`python3 decompile/idioms.py build/p1_play.bin 0160 2C4E --list 27FF 2A92`), checked against the game.

A room record is a list of entries, 4 or 6 bytes each, until the record's length is used up:

    [y][x][block][kind]                 kind up to &FB: one block; kind is its collision type (0: none)
    [y][x][block][kind][count][type]    kind &FC-&FF: a row or column of count blocks

y is a line (0-111) and x a byte (0-59) of the play area. block is the block number times 2 (an offset
into the block table); from &60 up (&4C in part II), the block is drawn mirrored (&8450). The repeating kinds:
&FC a row of the same block, &FD a row of successive blocks, &FE a column of the same block, &FF a column
of successive blocks. The loop is a compiled FOR..NEXT that tests at the end: the first block is
drawn, then the body runs max(1, count - 1) times, so a count of 1 draws two blocks. Each entry adds a collision box [type][y][x][height][width] to the room's list,
with height and width multiplied by count for a row or column; an entry whose last byte is 0 adds none.
Part II adds one fixed box after every room's own (tools/parts.py).
Blocks are drawn in order, a 0 byte being transparent, and clipped to the play area; a position from &80
up is negative (a block starting left of or above the play area shows only its visible part).

    python3 tools/room_model.py 1 build/p1_joy.state      # compares every room with the game's own drawing
    python3 tools/room_model.py 2 build/p2_joy.state
"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'tools'))
from parts import PARTS

W, H = 60, 112


def mirror(b):                              # mode 0: swap the two pixels of a byte (&84D5)
    return ((b & 0xAA) >> 1) | ((b & 0x55) << 1)


def block(ram, part, n):
    P = PARTS[part]
    t = P['block_table'] + n                 # n is already the offset (block number times 2)
    a = ((ram[t] | ram[t + 1] << 8) + P['block_reloc']) & 0xFFFF
    h, w = ram[a], ram[a + 1]
    return a, h, w


def build(ram, part, r, written=None):
    """The room's picture and collision boxes. `written`, if given, receives every box the game writes,
    with whether it keeps it: an entry with no type is written, then dropped (its bytes stay past the end)."""
    P = PARTS[part]
    e = P['room_table'] + 3 * r
    rec = ((ram[e] | ram[e + 1] << 8) + P['room_reloc']) & 0xFFFF
    end = rec + ram[e + 2]
    buf = bytearray(W * H)
    boxes = []

    def draw(a, h, w, y, x, flip):
        data = ram[a + 2:a + 2 + h * w]
        for j in range(h):
            for i in range(w):
                b = data[j * w + (w - 1 - i if flip else i)]
                if flip:
                    b = mirror(b)
                yy, xx = y + j, x + i
                if b and 0 <= yy < H and 0 <= xx < W:
                    buf[yy * W + xx] = b

    p = rec
    while p != end:
        y, x, n, kind = ram[p], ram[p + 1], ram[p + 2], ram[p + 3]
        y, x = (y - 256 if y > 0x7F else y), (x - 256 if x > 0x7F else x)
        flip = n >= P['mirror_from']
        if flip:
            n -= P['mirror_from']
        a, h, w = block(ram, part, n)
        if kind <= 0xFB:
            draw(a, h, w, y, x, flip)
            if kind:
                boxes.append((kind, ram[p], ram[p + 1], h, w))
            if written is not None:
                written.append(((kind, ram[p], ram[p + 1], h, w), kind != 0))
            p += 4
            continue
        count, typ = ram[p + 4], ram[p + 5]
        draw(a, h, w, y, x, flip)            # the first block is drawn before the kind is looked at (&2916)
        box = [typ, ram[p], ram[p + 1], h, w]
        v = 1
        while True:                          # FOR..NEXT compiled as do-while: the body runs at least once
            h, w = ram[a], ram[a + 1]        # the current block's size, read again each time (&298F)
            size = 2 + h * w
            if kind in (0xFC, 0xFD):
                x += w; box[4] = (count * w) & 0xFF
            else:
                y += h; box[3] = (count * h) & 0xFF
            if kind in (0xFD, 0xFF):
                a += size                     # the next block in the table's order
            draw(a, ram[a], ram[a + 1], y, x, flip)
            v += 1
            if not v < count:
                break
        if typ:
            boxes.append(tuple(box))
        if written is not None:
            written.append((tuple(box), typ != 0))
        p += 6
    if P['end_box']:
        boxes.append(P['end_box'])
        if written is not None:
            written.append((P['end_box'], True))
    return bytes(buf), boxes


if __name__ == '__main__':
    from emulation.machine import restore
    import rooms
    part, state = int(sys.argv[1]), sys.argv[2]
    ram = restore(state).ram_image()
    ok = 0
    table = rooms.room_table(ram, part)
    for r, _, _ in table:
        mine, boxes = build(ram, part, r)
        lines, _, _ = rooms.draw(state, r, part)
        game = b''.join(lines)
        diff = sum(1 for i in range(W * H) if mine[i] != game[i])
        same_boxes = boxes == rooms.draw.boxes
        print('room %2d: %4d of %d bytes differ; %d collision boxes, %s' % (r, diff, W * H, len(boxes),
              'same as the game' if same_boxes else 'DIFFERENT: %s vs %s' % (boxes, rooms.draw.boxes)), flush=True)
        ok += diff == 0 and same_boxes
    print('%d of %d rooms identical, picture and collision boxes' % (ok, len(table)))
