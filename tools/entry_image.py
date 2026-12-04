"""Boots the original disk, passes its protection, chooses part I or II at the menu, and stops at the game's
entry point (&8E94, after the XOR &E5 decoding). Saves build/partN.bin (64 KB of RAM) and build/partN.state.

    python3 tools/entry_image.py 1
    python3 tools/entry_image.py 2
"""
import os, sys, hashlib
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)
from emulation.machine import machine, type_text, press, save

ENTRY = 0x8E94
part = sys.argv[1] if len(sys.argv) > 1 else '1'
c = machine(); R = c.R
type_text(c, 'RUN"DISC\n')
c.run(60_000_000)                      # protection checks, then the menu
press(c, [part], hold=200_000)
steps = 0
while not (R[24] == ENTRY and not c.lower_on):
    c.run(1); steps += 1
    if steps > 200_000_000:
        sys.exit('the entry point was not reached')
ram = bytes(c.ram(a) for a in range(0x10000))
open('build/part%s.bin' % part, 'wb').write(ram)
save(c, 'build/part%s.state' % part)
print('part %s: entry &%04X reached; build/part%s.bin sha256 %s' % (part, ENTRY, part, hashlib.sha256(ram).hexdigest()))
