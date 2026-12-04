"""Traces memory accesses while the game runs: which instructions write to a range (default the screen, &C000-&FFFF) and
which addresses each instruction reads. Writes build/<name>_access.json:
{"screen_writers": {pc: count}, "reads": {pc: [addresses]}}.

    python3 tools/trace_access.py build/p1_play.state p1 [steps] [LO-HI in hex] [keys...]
"""
import os, sys, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)
from emulation.machine import restore
from emulation.cpc464 import PagedMem
from emulation.keys import KEY

state, name = sys.argv[1], sys.argv[2]
steps = int(sys.argv[3]) if len(sys.argv) > 3 else 1_500_000
LO, HI = (int(x, 16) for x in sys.argv[4].split('-')) if len(sys.argv) > 4 else (0xC000, 0x10000)
keys = sys.argv[5:]
c = restore(state); R = c.R
writers, reads = {}, {}

class Traced(PagedMem):
    def __getitem__(self, a):
        if type(a) is int:
            pc = R[24]
            if not pc <= a < pc + 4:          # not the instruction's own bytes
                reads.setdefault(pc, set()).add(a)
        return list.__getitem__(self, a)
    def __setitem__(self, a, v):
        if type(a) is int and LO <= a < HI:
            pc = R[24]
            writers[pc] = writers.get(pc, 0) + 1
        PagedMem.__setitem__(self, a, v)

c.keys = {KEY[k] for k in keys}
c.mem.__class__ = Traced
for _ in range(steps):
    c.run(1)
c.mem.__class__ = PagedMem
json.dump({'screen_writers': {hex(k): v for k, v in sorted(writers.items())},
           'reads': {hex(k): sorted(v) for k, v in sorted(reads.items())}}, open('build/%s_access.json' % name, 'w'))
print(len(writers), 'screen-writing instructions,', sum(writers.values()), 'screen writes;', len(reads), 'instructions traced')
