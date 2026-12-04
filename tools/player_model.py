"""A model of the player's movement in part I, written from the decompiled main loop (&0351-&0533) and
its subroutines: walking (&06AB), the wall probe (&07CD), falling and landing (&075E), the jump (&0706,
&0951), crouching and the ladders (&0992-&0A9C), the room change (&03D9-&0426). Shooting, grenades, enemies
and the pickups' effects are not modelled.

State, as the game keeps it: x (&0092, bytes), y (&0094, lines), jump step (&728E), jump start y (&72CE),
jump dx (&72D0), falling flag (&72C8), ladder flag (&72A8), crouch flag (&72BA), dx (&72AA), walk cycle
(&7290, 0/146/292: offsets of 146-byte frames), frame offset (&72BC), direction (&7292: 0 right, &248 left,
&490 on a ladder), the saved direction (&72DA), the room (&7294).

    python3 tools/player_model.py build/trace1.json      # predicts each frame from the previous one
"""
import json, sys

JUMP = [1, 7, 13, 18, 20, 20, 18, 13, 7, 0]      # &82F4: height above the take-off line, per step
FRAME = 146                                       # a 12x24 frame: 2 + 6 x 24 bytes


def hits(boxes, y, x, h, w, only=None):
    """&8502 (all types but 0) or &8336 (only=4, ladders): the first box overlapping y,x,h,w, as the
    Z80 computes it, in 8-bit arithmetic."""
    for b in boxes:
        t, by, bx, bh, bw = b[:5]
        if t == 0 or (only is not None and t != only):
            continue
        if by >= y:
            if not (by - y) < h: continue
        elif not ((y - by) & 255) < bh: continue
        if bx >= x:
            if not (bx - x) < w: continue
        elif not ((x - bx) & 255) < bw: continue
        return b
    return None


def step(s, keys, boxes):
    s = dict(s)
    s['events'] = []

    def wall_probe():                              # &07CD
        off = 6 if s['dx'] == 2 else 0xFE
        b = hits(boxes, (s['y'] + 4) & 255, (s['x'] + off) & 255, 0x10, 2)
        s['blocked'] = 0
        if b:
            if b[0] <= 2: s['blocked'] = 1
            else: s['events'].append(('touch', b[0]))

    # &0368: falling, unless on a ladder
    if not s['ladder']:
        s['falling'] = 1
        b = hits(boxes, (s['y'] + 0x18) & 255, s['x'], 3, 6)
        if b is None:
            s['y'] = (s['y'] + 4) & 255
        elif b[0] <= 2:
            s['y'] = (b[1] - 0x18) & 255; s['falling'] = 0; s['jump'] = 0
        else:
            s['events'].append(('touch', b[0])); s['y'] = (s['y'] + 4) & 255
    # &0372: walking
    s['dx'] = 0
    for key, dx, direction in (('right', 2, 0), ('left', 0xFE, 0x248)):
        if key in keys and not s['ladder']:
            s['dx'] = dx
            s['direction'] = direction                       # &06AB
            if not (s['jump'] or s['crouch'] or s['falling']):
                s['anim'] = s['anim'] + FRAME
                if s['anim'] > 300: s['anim'] = 0
            if not s['jump']:
                wall_probe()
                if not (s['falling'] or s['crouch'] or s['blocked']):
                    s['x'] = (s['x'] + s['dx']) & 255
    # &03D9: leaving the room by a side
    if 0x39 < s['x'] <= 0x80:
        s['x'] = 0xFE; s['room'] += 1; s['events'].append(('room', s['room'])); return s
    if 0x80 < s['x'] <= 0xFD:
        s['x'] = 0x38; s['room'] -= 1; s['events'].append(('room', s['room'])); return s

    def ladder_probe(dy):                          # &0A2B: ladders only, height &006C
        return hits(boxes, (s['y'] + dy) & 255, s['x'], s['probe_h'], 6, only=4)

    def up_down(vy, dy0, h):                       # &0992
        s['probe_h'] = h
        if s['ladder']:                            # &0A4D: climbing
            s['y'] = (s['y'] + vy) & 255
            s['anim'] += FRAME
            if s['anim'] == 0x124: s['anim'] = 0
            dy = 0x18 if vy == 4 else dy0
            if ladder_probe(dy) is None:
                s['ladder'] = 0; s['direction'] = s['saved_direction']
            return
        if s['falling']:
            return
        dy = dy0
        if vy == 4:
            dy = 0x18
            if ladder_probe(dy) is None:
                s['crouch_next'] = True; return
        s['ladder'] = 0
        b = ladder_probe(dy)
        if b is not None:
            s['ladder'] = 1; s['saved_direction'] = s['direction']; s['anim'] = 0; s['frame'] = 0
            s['direction'] = 0x490; s['x'] = b[2]
            return
        if vy == 4:
            s['crouch_next'] = True
        else:                                      # &0A19: take off
            s['jump_y0'] = s['y']; s['jump_dx'] = s['dx']; s['jump'] = 1

    s['crouch_next'] = False
    if 'up' in keys and not s['jump']:
        up_down(0xFC, 0, 0x10)
    s['crouch'] = 0
    s['frame'] = s['anim']
    if 'down' in keys and not s['jump']:
        up_down(4, 0x10, 8)
    if s['crouch_next']:
        s['crouch'] = 1; s['frame'] = 0x1B6
    # &052C: the jump
    if s['jump']:
        s['y'] = (s['jump_y0'] - JUMP[s['jump']]) & 255
        s['jump'] += 1
        if s['jump'] == 10: s['jump'] = 0
        if s['jump'] and s['jump'] <= 4:           # &0951: the head
            b = hits(boxes, s['y'], s['x'], 4, 6)
            if b is not None and b[0] == 1:
                s['jump'] = 0
        s['dx'] = s['jump_dx']
        wall_probe()
        if not s['blocked']:
            s['x'] = (s['x'] + s['jump_dx']) & 255
    return s


KEYS = ('x', 'y', 'room', 'jump', 'falling', 'ladder', 'crouch', 'anim', 'facing', 'pose')


def from_trace(t, prev=None):
    s = {k: t[k] for k in ('x', 'y', 'room', 'jump', 'jump_y0', 'jump_dx', 'falling', 'ladder', 'crouch', 'dx', 'anim')}
    s['frame'], s['direction'] = t['facing'], t['pose']
    s['saved_direction'] = prev.get('saved_direction', 0) if prev else 0
    return s


if __name__ == '__main__':
    tr = json.load(open(sys.argv[1]))
    ok = bad = skipped = 0
    for i in range(len(tr) - 1):
        want = tr[i + 1]
        if 'death' in want['ran'] or 'hit' in want['ran'] or ('fall' not in want['ran'] and not tr[i]['ladder']):
            skipped += 1; continue                   # the player was hit or is dying: not modelled
        s = from_trace(tr[i])
        p = step(s, want['keys'], want['boxes_at_fall'] or tr[i]['boxes'])
        if any(e[0] == 'room' for e in p['events']):
            skipped += 1; continue                   # the room set-up is not modelled
        got = {'x': p['x'], 'y': p['y'], 'room': p['room'], 'jump': p['jump'], 'falling': p['falling'],
               'ladder': p['ladder'], 'crouch': p['crouch'], 'anim': p['anim'], 'facing': p['frame'], 'pose': p['direction']}
        diff = {k: (got[k], want[k]) for k in KEYS if got[k] != want[k]}
        if diff:
            bad += 1
            if bad <= 15: print('frame %d -> %d, keys %s: model, game %s' % (i, i + 1, want['keys'], diff))
        else:
            ok += 1
    print('%d frames predicted exactly, %d differ, %d not modelled (hit, death, room change)' % (ok, bad, skipped))
