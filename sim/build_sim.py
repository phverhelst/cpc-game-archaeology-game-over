"""Builds the playable page build/gameover_sim.html from your own copy of the game (game material: never
committed, never published). It runs each part in the emulator to the top of its main loop and takes the
memory image (tools, rooms, sprites and tables at the game's own addresses: sim/gameover.js works on it
directly) and the palette, then fills the template sim/sim.html.

    python3 sim/build_sim.py          # needs build/p1_joy.state and build/p2_joy.state (tools/entry_image.py, then tools/play_state.py)
"""
import base64, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)
from emulation.machine import restore
from emulation.screen import HW

data = {}
for part, state, loop in ((1, 'build/p1_joy.state', 0x0351), (2, 'build/p2_joy.state', 0x0331)):
    c = restore(state)
    while c.R[24] != loop:
        c.run(1)
    data[part] = {'ram': base64.b64encode(bytes(c.ram_image())).decode(),
                  'pal': ['#%02x%02x%02x' % HW[x & 31] for x in c.pal[:16]]}
json.dump(data, open('build/sim_data.json', 'w'))
page = open('sim/sim.html').read()
page = page.replace('/*GAMEOVER_JS*/', open('sim/gameover.js').read())
page = page.replace('/*DATA*/', 'const DATA = ' + json.dumps(data) + ';')
open('build/gameover_sim.html', 'w').write(page)
print('build/gameover_sim.html', len(page), 'bytes')
