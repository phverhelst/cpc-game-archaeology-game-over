"""Plays the part I simulator (tools/sim.py) on its own, with no emulator after the start, and renders the
play area pass by pass as an animated GIF, drawing the sprites where the game's own drawing calls would.
The random generator runs on its seed, advanced by 4 per pass (the frame interrupt, about 4.1 a pass in
the traces), so the enemies differ from a run on the emulator: the rules are the game's, the dice are not.

    python3 tools/sim_render.py build/p1_joy.state SCRIPT build/sim_run.gif [ROOM,X,Y]

The GIF is game material (the game's graphics): build/ only, never committed.
"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'tools')); os.chdir(HERE)
from PIL import Image
from emulation.machine import restore
from emulation.screen import HW
from player_trace import LOOP
from room_model import build, W, H
import enemy_model as E
from sim import Sim

S = 3


def pens(b):
    return ((((b >> 7) & 1) | (((b >> 3) & 1) << 1) | (((b >> 5) & 1) << 2) | (((b >> 1) & 1) << 3)),
            (((b >> 6) & 1) | (((b >> 2) & 1) << 1) | (((b >> 4) & 1) << 2) | ((b & 1) << 3)))


def blit(buf, m, a, y, x):                       # &80E8: [h][w] bytes, a 0 byte is transparent
    a &= 0xFFFF
    h, w = m[a], m[a + 1]
    y, x = (y - 256 if y > 0x7F else y), (x - 256 if x > 0x7F else x)
    for j in range(h):
        for i in range(w):
            b = m[a + 2 + j * w + i]
            if b and 0 <= y + j < H and 0 <= x + i < W:
                buf[(y + j) * W + x + i] = b


def frame(s, pal, room_pic):
    m = s.m
    buf = bytearray(room_pic)
    if m[0x729C]:                                # platforms (&2472)
        p = m.w(0x7326)
        for k in range(2):
            q = p + 14 * k
            blit(buf, m, 0x4FE8 + 0x1618, m[q + 4], m[q + 5])
    if m.w(0x729A):                              # a container or what it holds (&256D)
        p = m.w(0x729A)
        if m[p - 1]:
            blit(buf, m, m.w(p + 4), m[p], m[p + 1])
    if m.w(0x7298):                              # a turret (&258D)
        p = m.w(0x7298)
        blit(buf, m, 0x4FE8 + 0x15D6, m[p + 1], m[p + 2])
    if m[0x72A0]:                                # the energy capsule (&0E02)
        blit(buf, m, 0x3450 + 0x1AEC + 0x22 * m[0x72A0], m[0x72EE] + 2, m[0x72F0])
    if m[0x7294] == 0x0A and m[0x7284]:          # the guardian (&2358)
        blit(buf, m, 0x4FE8 + 0xAE8 + (m.w(0x7284) // 4) * 0x13A, m[0x731C], m[0x731A])
        blit(buf, m, 0x4FE8 + 0xD5C, m[0x731C] + 0x18, m[0x731A])
    for y, x, a in E.DRAWN:
        blit(buf, m, a, y, x)
    if not m[0x7282] or m[0x7282] < 0x14:
        blit(buf, m, 0x673E + m.w(0x72BC) + m.w(0x7292), m[0x94], m[0x92])
    for a in range(0x8A68, 0x8A68 + 4 * m.w(0x7288), 4):
        if m[a]:
            blit(buf, m, m.w(0x72E0), m[a + 1], m[a + 2])
    for a in range(0x80C3, 0x80CF, 4):
        if m[a]:
            blit(buf, m, 0x673E + 0x5D8 + m[a + 3], m[a + 1], m[a + 2])
    for a in (0x8ACC, 0x8AD1, 0x8AD6):
        if m[a]:
            blit(buf, m, 0x673E + 0x5F4, m[a + 1], m[a + 2])
    if 0 < m[0x72A2] <= 0x0B:
        blit(buf, m, 0x673E + 0x5EA, m[0x72F6], m[0x72B2])
    if m[0x72A2] > 0x0B:
        for a in range(0x8AA4, 0x8AC8, 5):
            blit(buf, m, 0x673E + 0x68A - ((m[a] * 0x42) & 255), m[a + 1], m[a + 2])
    for a in range(0x8A7A, 0x8AA0, 4):
        if m[a]:
            blit(buf, m, 0x673E + 0x606 + m[0x831E + m[a] + m[a + 3] - 1], m[a + 1], m[a + 2])
    img = Image.new('P', (W * 2, H))
    img.putpalette([c for p in pal for c in p])
    px = img.load()
    for i, b in enumerate(buf):
        l, r = pens(b)
        px[(i % W) * 2, i // W], px[(i % W) * 2 + 1, i // W] = l, r
    return img.resize((W * 2 * 2 * S // 2 * 2, H * S), Image.NEAREST)


def run(state, script, out, place=None):
    c = restore(state); R = c.R
    while R[24] != LOOP:
        c.run(1)
    pal = [HW[x & 31] for x in c.pal[:16]]
    s = Sim(c.ram_image(), None, 4)
    if place:
        room, x, y = place
        s.m[0x7294], s.m[0x92], s.m[0x94] = room, x, y
        s.enter_room()
    frames, room, pic, outcome = [], None, None, 'play'
    for step in script.split(','):
        keys, n = step.split('*')
        names = [] if keys == '-' else keys.split('+')
        for _ in range(int(n)):
            outcome = s.step(names)
            if outcome != 'play':
                break
            if s.m[0x7294] != room:
                room = s.m[0x7294]; pic = build(s.m.m, 1, room)[0]
            frames.append(frame(s, pal, pic))
        if outcome != 'play':
            break
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=90, loop=0)
    m = s.m
    print(out, len(frames), 'passes; room', m[0x7294], 'score', m.w(0x727E), 'lives', m[0x7276], outcome)


if __name__ == '__main__':
    place = tuple(int(v) for v in sys.argv[4].split(',')) if len(sys.argv) > 4 else None
    run(sys.argv[1], sys.argv[2], sys.argv[3], place)
