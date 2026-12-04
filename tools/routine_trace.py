"""Records the whole memory at the entry and at the exit of chosen routines while a scripted game runs on
the emulated machine (part I, joystick). The harness for models of single routines: given the memory at
entry, a model must produce the memory at exit (in the regions it is about).

    python3 tools/routine_trace.py build/p1_joy.state SCRIPT OUT.pkl ROOM,X,Y 169E,12A0,1B41
    SCRIPT as in tools/player_trace.py; an optional 6th argument is the most records to keep (400),
    a 7th pokes memory after the placing, as ADDR=VAL in hex (7286=1: the player cannot be hurt).
"""
import os, sys, pickle
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'tools')); os.chdir(HERE)
from emulation.machine import restore
from emulation.keys import KEY
from player_trace import JOY, LOOP


def run(state, script, place, entries, limit=400, pokes=()):
    c = restore(state); R = c.R
    if place:
        while R[24] != LOOP:
            c.run(1)
        room, x, y = place
        c.mem[0x7294], c.mem[0x0092], c.mem[0x0094] = room, x, y
        for a, v in pokes:
            c.mem[a] = v
        R[24] = 0x02FC
    records, open_ = [], None
    for step in script.split(','):
        keys, n = step.split('*')
        names = [] if keys == '-' else keys.split('+')
        c.keys = {KEY[JOY[k]] for k in names}
        for _ in range(int(n)):
            passes = 0
            while True:
                c.run(1)
                pc = R[24]
                if open_ is not None and pc == 0x76B8:      # the random generator: seed in, value out
                    draws.append([c.ram(0x012C) | c.ram(0x012D) << 8, None])
                if open_ is not None and pc == 0x76C9 and draws and draws[-1][1] is None:
                    draws[-1][1] = R[7]                   # L (the low byte) is what the routine returns
                if open_ is None and pc in entries:
                    draws = []
                    sp = R[12]
                    ret = c.ram(sp) | c.ram(sp + 1) << 8
                    open_ = (pc, sp, ret, c.ram_image())
                elif open_ is not None and pc == open_[2] and R[12] == (open_[1] + 2) & 0xFFFF:
                    records.append({'routine': open_[0], 'entry': open_[3], 'exit': c.ram_image(), 'keys': names,
                                    'draws': draws})
                    open_ = None
                if pc == LOOP:
                    break
            if len(records) >= limit:
                return records
    return records


if __name__ == '__main__':
    state, script, out = sys.argv[1], sys.argv[2], sys.argv[3]
    place = tuple(int(v) for v in sys.argv[4].split(',')) if sys.argv[4] != '-' else None
    entries = {int(a, 16) for a in sys.argv[5].split(',')}
    recs = run(state, script, place, entries, int(sys.argv[6]) if len(sys.argv) > 6 else 400,
               [tuple(int(v, 16) for v in p.split('=')) for p in sys.argv[7].split(',')] if len(sys.argv) > 7 else ())
    pickle.dump(recs, open(out, 'wb'))
    from collections import Counter
    print(out, Counter('%04X' % r['routine'] for r in recs))
