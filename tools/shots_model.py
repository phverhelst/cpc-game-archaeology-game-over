"""A model of the player's shots and grenades in part I, from the decompiled code: firing (&0A9D, &0AFE),
the shots' flight (&0B4E), what they hit (&0C35, &0CE7), the grenade (&0429, &0F95, &104E, &115B).
Compared with tools/player_trace.py's traces: each pass predicted from the previous one.

Shots: up to `weapon` at once (&7288: 2, or 4 after the power-up), 4 bytes each at &8A68:
[dx][y][x][-]. Fire needs the key released since the last shot (&72AE). A shot starts at the player's
y + 6 (+ 12 crouching, &728A) and x + 6 (facing right) or x - 2, flies 4 bytes (8 pixels) a pass, and ends
on an enemy, on a box of type 1-3, or past byte &3C.

Grenade: one at a time, count at &727A. It starts at y + 6, x + 2, moves 3 bytes a pass, and its height
follows the jump table extended by two steps (&82F4: ..., 7, 0, -8, -16): an arc that ends 16 lines below
the throw. It explodes on a type 1 box, an enemy, or at step 12; with the normal weapon the blast is a
24 x 8 box around it, tested 4 times against the enemies.

    python3 tools/shots_model.py build/trace_shot0.json [...]
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from player_model import hits

ARC = [1, 7, 13, 18, 20, 20, 18, 13, 7, 0, 0xF8, 0xF0]


def kill(s, enemies, e, how):
    """&0C35: an enemy hit by a shot (how 3) or a blast (how 2). Types 2 and 5 are special: not modelled."""
    if e[0] in (2, 5):
        s['events'].append(('special', e[0])); return
    s['score'] += e[5] + 1
    e[0] = 0
    s['events'].append(('kill', how))


def fire(s, keys, prev, at=None):
    """at: the player's position when the fire routine runs (before the jump's step of the pass)."""
    if 'fire' in keys and not prev['fire_held'] and not prev['ladder']:
        x, y = (at['x'], at['y']) if at else (s['x'], s['y'])
        for b in s['bullets'][:s['weapon']]:
            if b[0] == 0:
                right = s['direction'] == 0
                b[0] = 4 if right else 0xFC
                b[1] = (y + prev['shot_yoff']) & 255
                b[2] = (x + (6 if right else 0xFE)) & 255
                s['events'].append(('fire',))
                break
    s['fire_held'] = 1 if 'fire' in keys else 0


def throw(s, keys, prev, at=None):
    if 'grenade' in keys and not prev['grenade'] and not prev['ladder'] and prev['grenades']:
        x, y = (at['x'], at['y']) if at else (s['x'], s['y'])
        s['g_y0'] = (y + prev['shot_yoff']) & 255
        s['g_x'] = (x + 2) & 255
        s['grenade'] = 1
        s['g_dx'] = 3 if s['direction'] == 0 else 0xFD
        s['grenades'] -= 1


def grenade(s, boxes, enemies):
    if not s['grenade']:
        return
    if s['grenade'] > 11:
        s['events'].append(('shrapnel',)); return
    s['g_y'] = (s['g_y0'] - ARC[s['grenade']]) & 255
    s['g_x'] = (s['g_x'] + s['g_dx']) & 255
    b = hits(boxes, s['g_y'], s['g_x'], 8, 2)
    if b is not None and b[0] == 1:
        return explode(s, enemies)
    if hits(enemies, s['g_y'], s['g_x'], 8, 2) is not None:
        return explode(s, enemies)
    s['grenade'] += 1
    if s['grenade'] == 12:
        explode(s, enemies)


def explode(s, enemies):                            # &104E
    s['events'].append(('explode',))
    if s['weapon'] != 2:
        s['grenade'] = 12; s['events'].append(('shrapnel',)); return
    top = (s['g_y'] - 12) & 255
    top = 0 if top > 0xB4 else top
    left = (s['g_x'] - 4) & 255
    left = 0 if left > 0xDC else left
    for _ in range(4):                              # &1191: the same box, 4 times
        e = hits(enemies, top, left, 0x18, 8)
        if e is not None:
            kill(s, enemies, e, 2)
    s['grenade'] = 0


def bullets(s, boxes, enemies):                     # &0B4E
    for b in s['bullets'][:s['weapon']]:
        if b[0] == 0:
            continue
        dx = b[0]                                   # read once (&0B86): the move below uses it even if
        e = hits(enemies, b[1], b[2], 5, 3)         # the shot has just ended
        if e is not None:
            kill(s, enemies, e, 3); b[0] = 0
        h = hits(boxes, b[1], b[2], 5, 3)
        if h is not None:
            if h[0] <= 3:
                if h[0] in (2, 3): s['events'].append(('box', h[0]))
                b[0] = 0
        b[2] = (b[2] + dx) & 255
        if b[2] > 0x3C:
            b[0] = 0


def enemy_boxes(raw):
    """The enemy list (&8032, 12 bytes each) as boxes: [type][y][x][h][w] ... [value at +5]."""
    return [list(e) for e in raw]


if __name__ == '__main__':
    ok = bad = skipped = 0
    for path in sys.argv[1:]:
        tr = json.load(open(path))
        for i in range(len(tr) - 1):
            prev, want = tr[i], tr[i + 1]
            if not want['at'].get('bullets') or any(r in want['ran'] for r in ('death', 'hit', 'special2', 'special5')):
                skipped += 1; continue
            s = {k: (json.loads(json.dumps(prev[k]))) for k in ('bullets', 'score', 'weapon', 'grenade', 'g_y0', 'g_x',
                                                              'g_dx', 'g_y', 'grenades', 'fire_held')}
            s.update(x=want['x'], y=want['y'], direction=want['pose'], events=[])
            fire(s, want['keys'], prev, want['at'].get('fire'))
            throw(s, want['keys'], prev, want['at'].get('throw'))
            if 'grenade' in want['at']:
                g = want['at']['grenade']
                grenade(s, g['boxes'], enemy_boxes(g['enemies']))
            if any(e[0] == 'shrapnel' for e in s['events']):
                skipped += 1; continue
            bt = want['at']['bullets']
            bullets(s, bt['boxes'], enemy_boxes(bt['enemies']))
            keys = ('bullets', 'score', 'grenade', 'g_x', 'g_y', 'grenades')
            got = {k: s[k] for k in keys}
            exp = {k: want[k] for k in keys}
            got['bullets'] = [b[:3] for b in got['bullets'][:s['weapon']]]
            exp['bullets'] = [b[:3] for b in exp['bullets'][:s['weapon']]]
            if not exp['grenade'] and not got['grenade']:     # the game leaves the last position in place
                got['g_x'], got['g_y'] = exp['g_x'], exp['g_y']
            if not any(e[0] == 'kill' for e in s['events']) and 'enemy_hit' not in want['ran']:
                got['score'] = exp['score']       # enemies that die touching the player: their own code
            diff = {k: (got[k], exp[k]) for k in keys if got[k] != exp[k]}
            if diff:
                bad += 1
                if bad <= 12: print('%s %d -> %d %s: model, game %s %s' % (path, i, i + 1, want['keys'], diff, s['events']))
            else:
                ok += 1
    print('%d passes predicted exactly, %d differ, %d not modelled' % (ok, bad, skipped))
