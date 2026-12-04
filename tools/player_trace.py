"""Plays a scripted sequence of inputs on the emulated machine (part I, joystick) and records, at the top of
each pass of the main loop (&0351), the player's state and the room's collision boxes. The trace is what
tools/player_model.py is compared with.

    python3 tools/player_trace.py build/p1_joy.state SCRIPT build/trace.json [ROOM,X,Y]
    SCRIPT: comma-separated steps KEYS*FRAMES, KEYS joined with '+', '-' for none; e.g. right*20,up+right*12,-*10
"""
import os, sys, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); os.chdir(HERE)
from emulation.machine import restore
from emulation.keys import KEY

LOOP = 0x0351
VARS = {'x': 0x0092, 'y': 0x0094, 'room': 0x7294, 'jump': 0x728E, 'jump_y0': 0x72CE, 'jump_dx': 0x72D0,
        'falling': 0x72C8, 'ladder': 0x72A8, 'crouch': 0x72BA, 'dx': 0x72AA}
WORDS = {'anim': 0x7290, 'facing': 0x72BC, 'pose': 0x7292}
# routines whose running is recorded: the model covers a frame only if the game ran the normal path
WATCH = {0x075E: 'fall', 0x0706: 'jump', 0x06AB: 'walk', 0x0992: 'up_down', 0x1F72: 'death', 0x1F37: 'hit',
         0x2472: 'platforms', 0x0E71: 'touch', 0x0A9D: 'fire', 0x0B4E: 'bullets', 0x0F95: 'grenade',
         0x0C35: 'enemy_hit', 0x0449: 'throw', 0x0CE7: 'box_hit', 0x104E: 'explode', 0x22E4: 'special2', 0x2178: 'special5'}
SHOT_VARS = {'weapon': 0x7288, 'shot_yoff': 0x728A, 'fire_held': 0x72AE, 'grenades': 0x727A, 'grenade': 0x72A2,
             'g_y0': 0x72B0, 'g_x': 0x72B2, 'g_dx': 0x72B4, 'g_y': 0x72F6, 'enemy_count': 0x729E}
JOY = {'right': 'joy_right', 'left': 'joy_left', 'up': 'joy_up', 'down': 'joy_down', 'fire': 'fire2', 'grenade': 'space'}   # joystick mode: fire is key 76, the grenade SPACE (key table &832C)


def state(c):
    s = {k: c.ram(a) for k, a in VARS.items()}
    s.update({k: c.ram(a) | c.ram(a + 1) << 8 for k, a in WORDS.items()})
    boxes, a = [], 0x8064
    while c.ram(a) != 0xFF and len(boxes) < 64:
        boxes.append([c.ram(a + k) for k in range(5)]); a += 5
    s['boxes'] = boxes
    s['bullets'] = [[c.ram(0x8A68 + 4 * k + j) for j in range(4)] for k in range(4)]
    s['enemies'] = [[c.ram(0x8032 + 12 * k + j) for j in range(12)] for k in range(4)]
    s.update({k: c.ram(a) for k, a in SHOT_VARS.items()})
    s['score'] = c.ram(0x727E) | c.ram(0x727F) << 8
    return s


def run(st, script, place=None):
    c = restore(st); R = c.R
    out = []
    if place:                                      # start in another room: poke it, then enter the room
        room, x, y = place                         # set-up the way the game does it (GOTO &02FC)
        while R[24] != LOOP:
            c.run(1)
        c.mem[0x7294], c.mem[0x0092], c.mem[0x0094] = room, x, y
        R[24] = 0x02FC
    for step in script.split(','):
        keys, n = step.split('*')
        names = [] if keys == '-' else keys.split('+')
        for _ in range(int(n)):
            c.keys = {KEY[JOY[k]] for k in names}
            ran, fall_boxes, at = [], None, {}
            while R[24] != LOOP:
                c.run(1)
                if R[24] in WATCH:
                    ran.append(WATCH[R[24]])
                    if R[24] == 0x075E:
                        fall_boxes = state(c)['boxes']
                    if R[24] in (0x0B4E, 0x0F95, 0x0A9D, 0x0449):   # the state as each routine finds it
                        at[WATCH[R[24]]] = state(c)
            s = state(c); s['keys'] = names; s['ran'] = ran
            s['boxes_at_fall'] = fall_boxes        # the list when the fall check runs: platforms move before it
            s['at'] = {k: {'boxes': v['boxes'], 'enemies': v['enemies'], 'bullets': v['bullets'], 'x': v['x'], 'y': v['y']}
                       for k, v in at.items()}
            out.append(s)
            c.run(1)
    return out


if __name__ == '__main__':
    place = tuple(int(v) for v in sys.argv[4].split(',')) if len(sys.argv) > 4 else None
    tr = run(sys.argv[1], sys.argv[2], place)
    json.dump(tr, open(sys.argv[3], 'w'))
    for i, s in enumerate(tr):
        print(i, s['keys'], 'x', s['x'], 'y', s['y'], 'room', s['room'], 'jump', s['jump'], 'fall', s['falling'],
              'anim', s['anim'], 'facing', s['facing'], 'pose', s['pose'])
