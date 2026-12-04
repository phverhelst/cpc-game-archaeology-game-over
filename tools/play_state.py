"""From an entry image (tools/entry_image.py), goes through the game's menu as a player would: key 2 chooses
the joystick (the key table at &832C/&831C then holds the joystick's codes), key 3 starts. Part II is
locked (&6D60) until its access code is given: key 4, then 10218 and RETURN (the code part I gives). Stops at the top
of the main loop on the first pass and saves build/pN_joy.state, the start of every trace and of the
playable page.

    python3 tools/play_state.py 1        # build/part1.state -> build/p1_joy.state
    python3 tools/play_state.py 2        # build/part2.state -> build/p2_joy.state
"""
import os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)
from emulation.machine import restore, press, save

part = int(sys.argv[1]) if len(sys.argv) > 1 else 1
LOOP = {1: 0x0351, 2: 0x0331}[part]
TABLE = {1: 0x832C, 2: 0x831C}[part]
c = restore('build/part%d.state' % part); R = c.R
MENU = {1: (0x1CD8, 0x1D30), 2: (0x19A6, 0x1A18)}[part]
steps = 0
while not (MENU[0] <= R[24] <= MENU[1]):  # the title, then the menu's key loop
    c.run(1); steps += 1
    if steps > 150_000_000:
        sys.exit('the menu was not reached')
press(c, ['2'], hold=400_000, after=400_000)
if part == 2:
    press(c, ['4'], hold=400_000, after=1_000_000)
    for k in '10218':
        press(c, [k], hold=200_000, after=400_000)
    press(c, ['return'], hold=200_000, after=2_000_000)
press(c, ['3'], hold=400_000, after=0)
steps = 0
while R[24] != LOOP:
    c.run(1); steps += 1
    if steps > 100_000_000:
        sys.exit('the main loop was not reached')
save(c, 'build/p%d_joy.state' % part)
print('part %d: main loop &%04X reached; key table %s; saved build/p%d_joy.state'
      % (part, LOOP, ' '.join('%02X' % c.ram(TABLE + i) for i in range(8)), part))
