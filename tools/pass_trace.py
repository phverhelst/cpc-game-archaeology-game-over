"""Records a scripted game, pass by pass: the whole memory at the top of each pass of the main loop (&0351),
the keys held during the pass, and every draw of the random generator made in it. The trace the part I
simulator (tools/sim.py) is compared with.

    python3 tools/pass_trace.py build/p1_joy.state SCRIPT OUT.pkl [ROOM,X,Y [ADDR=VAL,...]]
    SCRIPT as in tools/player_trace.py; ROOM,X,Y starts in another room (or '-'); the pokes are hex.
An output named p2... traces part II (main loop &0331, room variable &6D80), from a part II state.
A pass that reaches &0241 with the end reached or no lives left (the game then leaves for its menu)
ends the trace.
"""
import os, sys, pickle, zlib
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'tools')); os.chdir(HERE)
from emulation.machine import restore
from emulation.keys import KEY
from player_trace import JOY, LOOP


PARTS = {1: dict(loop=0x0351, room=0x7294, enter=0x02FC),
         2: dict(loop=0x0331, room=0x6D80, enter=0x02E0)}


def run(state, script, place=None, pokes=(), part=1):
    P = PARTS[part]; LOOP = P['loop']
    c = restore(state); R = c.R
    while R[24] != LOOP:
        c.run(1)
    if place:
        room, x, y = place
        c.mem[P['room']], c.mem[0x0092], c.mem[0x0094] = room, x, y
        for a, v in pokes:
            c.mem[a] = v
        R[24] = P['enter']
        while R[24] != LOOP:
            c.run(1)
    passes = []
    for step in script.split(','):
        if passes and passes[-1].get('menu'):
            break
        keys, n = step.split('*')
        names = [] if keys == '-' else keys.split('+')
        for _ in range(int(n)):
            c.keys = {KEY[JOY[k]] for k in names}
            ram, draws, frames = c.ram_image(), [], 0
            c.run(1)
            menu = False
            while R[24] != LOOP:
                if part == 1 and R[24] == 0x0241 and (c.ram(0x7280) or not c.ram(0x7276)):
                    menu = True; break                    # &0241: the end reached, or no lives left
                if part == 2 and (R[24] == 0x1CB3 or (R[24] == 0x027C and not c.ram(0x6D66))):
                    menu = True; break                    # part II: the boss destroyed, or no lives left
                if R[24] == 0x76B8:                       # the generator: the seed it starts from
                    draws.append([c.ram(0x012C) | c.ram(0x012D) << 8, None])
                if R[24] == 0x76C9 and draws and draws[-1][1] is None:
                    draws[-1][1] = R[7]
                if R[24] == 0x7546:                       # the frame interrupt
                    frames += 1
                c.run(1)
            passes.append({'ram': zlib.compress(bytes(ram)), 'keys': names, 'draws': draws, 'frames': frames,
                           'menu': menu, 'end': menu and (c.ram(0x7280) != 0 if part == 1 else R[24] == 0x1CB3)})
            if menu:
                break
    passes.append({'ram': zlib.compress(bytes(c.ram_image())), 'keys': [], 'draws': [], 'frames': 0, 'menu': False})
    return passes


if __name__ == '__main__':
    place = tuple(int(v) for v in sys.argv[4].split(',')) if len(sys.argv) > 4 and sys.argv[4] != '-' else None
    pokes = [tuple(int(v, 16) for v in p.split('=')) for p in sys.argv[5].split(',')] if len(sys.argv) > 5 else ()
    part = 2 if os.path.basename(sys.argv[3]).startswith('p2') else 1
    tr = run(sys.argv[1], sys.argv[2], place, pokes, part)
    pickle.dump(tr, open(sys.argv[3], 'wb'))
    print(sys.argv[3], len(tr) - 1, 'passes,', sum(len(p['draws']) for p in tr), 'draws,',
          sum(p['frames'] for p in tr), 'frames')
