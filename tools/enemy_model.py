"""A model of the enemies of part I, from the decompiled code, checked routine by routine: given the memory
at a routine's entry (recorded by tools/routine_trace.py), it must produce the memory found at its exit in
the regions listed in REGIONS (enemy table, enemy shots, aimed bullets, explosions, score, count, energy
used, room boxes, guardian variables).

    &169E  move      the enemies' pass: flyers (&187D), walkers (&199B), the boss's parts (&205E)
    &12A0  spawn     new enemies from the room's list (&6E60/&6F74), the guardian and boss set-ups (&139D)
    &1B41  shots     the enemies' shots
    &21E8  guardian  the room 10 guardian, with its aimed bullets (&25C4, &273C)
    &22E4, &2178     a hit on the guardian or on a boss part (from &0C35)

The enemy table (&8032) has 4 entries of 12 bytes:
    [type][y][x][h][w][kind][dx][anim][mode][state][hits][-]
type 3 is an ordinary enemy, 2 the guardian (moved by &21E8, not &169E), 5 a boss part.
Kinds 0 and 1 fly, 2 walks, 4 is the guardian, 5 the boss.

The random generator's draws are taken from the recording (see rand); the formula is checked on each.

    python3 tools/enemy_model.py build/rt_*.pkl
"""
import os, pickle, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from player_model import hits

TABLE, SHOTS, FRAME = 0x8032, 0x80C3, 146


class Mem:
    def __init__(self, ram):
        self.m = bytearray(ram)
    def __getitem__(self, a): return self.m[a & 0xFFFF]
    def __setitem__(self, a, v): self.m[a & 0xFFFF] = v & 255
    def w(self, a): return self.m[a] | self.m[a + 1] << 8
    def setw(self, a, v): self.m[a] = v & 255; self.m[a + 1] = (v >> 8) & 255


DRAWS = []                                       # the game's draws, recorded by tools/routine_trace.py


def recorded(m):
    return DRAWS.pop(0)[1]


SOURCE = [recorded]                              # where the draws come from (tools/sim.py changes it)
DRAWN = []                                       # the enemies' sprites of the last pass: (y, x, address)


def rand(m):
    """&76B7: seed = seed x 41, kept to 15 bits; returns the low byte. The seed is also incremented at each
    frame flyback (&7546), so the draw is taken from the recording; the formula is checked separately."""
    v = SOURCE[0](m)
    m[0x72EC] = v                                # &0DFB keeps the last value in &72EC
    return v


def mem(ram):                                    # a routine works on the simulator's memory in place
    return ram if isinstance(ram, Mem) else Mem(ram)


def boxes(m, a, stride=5):
    out = []
    while m[a] != 0xFF and len(out) < 64:
        out.append([m[a + k] for k in range(5)]); a += stride
    return out


def enemy_shot(m, y, x, dx, kind, sprite):       # &1AA9: the first free slot of 2 (4 bytes each)
    for a in (SHOTS, SHOTS + 4, SHOTS + 8):     # 3 slots: the loop runs to &80CC
        if m[a] == 0:
            m[a] = 2 * dx
            m[a + 1] = y + 9
            m[a + 2] = x + m[0x8316 + 2 * kind + 1]
            m[a + 3] = sprite
            if dx > 0xF0:                         # &1B2A: going left, it starts at the enemy's x
                m[a + 2] = x
            sound(m, 2)
            return True
    return False


def kill(m, e, puffs=3):                         # &0C56
    m.setw(0x727E, m.w(0x727E) + m[e + 5] + 1)  # score + kind + 1
    m[e] = 0
    m[0x729E] = m[0x729E] - 1
    m[0x0064], m[0x0065] = m[e + 1], m[e + 2]
    explosion(m, puffs)
    sound(m, 1)


def explosion(m, puffs, dy=0x1E, dx=0x28):      # &23F3 (&23FD with other spreads)
    """`puffs` puffs scattered over dy x dx from 4 above and 2 left of &0064. A puff whose second draw is
    <= &32 gets the value 2 (another look). When all 10 slots are taken, &0E97 leaves its pointer past the
    end and the 2 lands at &8AA2: a bug kept here."""
    m[0x7340], m[0x7342] = dy, dx
    y0, x0 = (m[0x0064] - 4) & 255, (m[0x0065] - 2) & 255
    m[0x734C], m[0x734E] = y0, x0
    for _ in range(max(1, puffs)):               # a FOR..NEXT tested at the end: at least one puff
        m[0x0064] = div(rand(m), dy) + y0          # &7820: a divisor of 0 gives 255
        m[0x0065] = div(rand(m), dx) + x0
        a = puff(m)
        if not m[0x72EC] > 0x32:
            m[a] = 2


def sound(m, n):
    """&1C23 starts an effect; its callers put a parameter in &0064, which is also the position the collision
    tests read: a test that follows a sound without setting it again sees this value (as in &0B4E)."""
    m.setw(0x0064, n)


def damage(m, n):                                # &1F81 (3 points) and &1F91 (1 point), unless &7286
    if m[0x7286] == 0:
        m[0x72BE] = m[0x72BE] + n


def div(a, c):
    """&7820: A / C by restoring division, the quotient (the remainder goes to &0133). Written out bit by
    bit because a divisor of 0 is possible (&25C4) and gives 255."""
    l, a, cy = a & 255, 0, 0
    for _ in range(8):
        l, cy = ((l << 1) | cy) & 255, l >> 7
        r = a + a + cy; cy, a = r >> 8, r & 255
        r = a - c - cy; cy, a = (1 if r < 0 else 0), r & 255
        if cy:
            cy = 1 if a + c > 255 else 0; a = (a + c) & 255
        cy ^= 1
    return ((l << 1) | cy) & 255


def move(ram):
    m = mem(ram)
    px, py = m[0x0092], m[0x0094]
    m[0x7328] = 0
    DRAWN.clear()
    for e in (TABLE, TABLE + 12, TABLE + 24, TABLE + 36):
        if m[e] <= 2:
            continue
        state, mode, anim = m[e + 9], m[e + 8], m[e + 7]
        y, dx, kind = m[e + 1], m[e + 6], m[e + 5]
        x = (m[e + 2] + dx) & 255
        left = 2 if dx > 0xF0 else 0
        sprite = 0x4FE8 + m.w(0x830A + kind * 4 + left)
        m[0x730A] = kind; m[0x7330] = left
        if kind == 5:                              # &205E: the boss (room 18), three of them
            x, dx, anim, mode, state, sprite = boss(m, e, y, x, dx, anim, mode, state)
            y = m.w(0x7310) & 255
        elif kind <= 1:                              # &187D: flyers
            m[0x7334] = 0
            if anim == 2 * kind + 6:
                dx = (-dx) & 255
            done = False
            if anim:                               # the turning animation: frames from a table
                sprite = 0x4FE8 + m.w(0x8278 + 0x20 * kind + mode + anim)
                anim += 2
                if anim == 2 * kind + 0x0C:
                    anim = 0; done = True          # its last frame: nothing else this pass
            if not done:
                keep = 1
                if kind == 0:                      # &193C: follows the player's height
                    y = (y + 2) & 255
                    if not ((py - 8) & 255) >= y:
                        y = (y - 4) & 255
                    if dx > 0x78:                  # going left: turns once level with the player + 12
                        if not ((px + 0x0C) & 255) < x: keep = 0
                    elif not ((px - 0x0C) & 255) >= x and x <= 0x3C:
                        keep = 0                   # going right: once past the player - 12
                else:
                    if rand(m) <= 3: keep = 0
                m[0x7336] = keep
                if anim == 0 and keep == 0 and state == 4:   # passing the player: turn, and shoot
                    anim = 2; mode = (7 * left) & 255; state = 5
                    enemy_shot(m, y, x, dx, kind, 0)
        else:                                      # walkers
            if rand(m) <= 0x1E:
                m[0x7334] = 0x1C
                enemy_shot(m, y, x, dx, kind, 0x1C)
            if state <= 3:                         # &199B: appearing (4 passes)
                sprite = 0x4FE8 + 0x9C4 + (state // 2) * FRAME
                state += 1
                x = (x - dx) & 255
            else:
                sprite = (sprite + FRAME * anim) & 0xFFFF
                anim += 1
                if anim == 2: anim = 0
                if not 4 >= x:
                    dx = 1
                    if not px >= x: dx = 0xFF
                    if mode == 1: dx = (-dx) & 255
                    ahead = (3 * dx) & 255
                    m[0x7338] = ahead
                    room = boxes(m, 0x8064)
                    b = hits(room, y, (x + 3 + ahead) & 255, 0x18, 1)
                    if b is not None and not 2 < b[0]:
                        x = (x - dx) & 255          # a wall ahead
                    if hits(room, y, (x + 3 + ahead) & 255, 0x1C, 1) is None:
                        x = (x - dx) & 255          # no floor ahead
                    if m[0x72EC] > 0xF0:
                        mode = (-mode) & 255
        if kind != 5 and 0x3A < x <= 0xFA:         # off the screen
            m[e] = 0; m[0x729E] = m[0x729E] - 1
        m[e + 6], m[e + 7], m[e + 8], m[e + 9] = dx, anim, mode, state
        m[0x7310], m[0x7312], m[0x7314] = y, x, dx       # the working variables, as the game leaves them
        m[0x732A], m[0x732E] = state, anim
        if kind == 5: m.setw(0x732C, mode)
        else: m[0x732C] = mode
        DRAWN.append((y, x, sprite))               # for tools/sim_render.py: what &80E8 draws
        h, w = m[sprite], m[sprite + 1]            # &181E: touching the player (list &80AF)
        if hits(boxes(m, 0x80AF), y, x, h, w) is not None:
            if state > 3:                          # &182C
                m.setw(0x006A, e); m[0x72D4] = 3
                damage(m, 3)
                kill(m, e)
            if kind == 5:
                hurt_player(m)
        m[e + 1], m[e + 2] = y, x
    return m.m


def boss(m, e, y, x, dx, anim, mode, state):
    """&205E, for each of the boss's three parts (type 5). state 0 walks (dx -1 from the spawn), state 1
    jumps along the table &8300 indexed by mode, state 2 comes down; each pass it may fire (&25C4)."""
    px = m[0x0092]
    m.setw(0x732C, mode)
    if m[0x7328] == 0:                             # the aimed bullets move once per pass, not per part
        bullets(m); m[0x7328] = 1
    sprite = (0x4FE8 + 0x0FCE + (anim // 2) * 0x182) & 0xFFFF
    if state == 0:
        anim += 1
        if anim == 6: anim = 0
    m.setw(0x7318, e + 1)
    if rand(m) <= 0x50:
        aimed_shot(m)
    if state == 1:                                 # &20D7 and &2140
        y = (y + m[0x8300 + mode]) & 255
        mode += 1
        if mode == 4:
            state, anim, dx = 2, 6, 2
        if mode == 9:
            state, mode, dx, anim = 0, 0, 0xFF, 0
    if state == 0 and not (div(m[0x72EC], 0x16) + px) & 255 < x:
        state, anim = 1, 5                         # the player within a random reach: jump
    if x > 0x28 and mode == 4:
        state = 1
    m[e + 8] = mode
    m.setw(0x7310, y)
    return x, dx, anim, mode, state, sprite


def aimed_shot(m):
    """&25C4: a bullet aimed at the player from the guardian or a boss part (&7318 points at its y, x;
    &7316 is added to y: &28 for the guardian, 8 for the boss). 3 slots of 5 bytes at &8ACC:
    [1][y][x][dy][dx]. The steep axis moves by its slope (doubled when <= 3, at most 5), plus a random 0-2."""
    for a in (0x8ACC, 0x8AD1, 0x8AD6):
        m.setw(0x006E, a)
        if m[a] != 0:
            continue
        px, py = m[0x0092], m[0x0094]
        tx, ty = (px + 3) & 255, (py + 0x0C) & 255
        if py > 0x70: ty = 0
        if px > 0x64: tx = 0
        src = m.w(0x7318)
        sx, sy = (m[src + 1] + 3) & 255, (m[src] + m[0x7316]) & 255
        ddx, ddy, sgx, sgy = (tx - sx) & 255, (ty - sy) & 255, 1, 1
        if tx < sx: ddx, sgx = sx - tx, 0xFE
        if ty < sy: ddy, sgy = sy - ty, 0xFE
        r = rand(m)
        step, side = div(ddy, ddx), 1
        if step <= 3:
            step, side = (step * 2) & 255, 2
        if step > 5:
            step, side = 5, 0
            if r <= 0x78: side = 1
        step = (div(r, 0x64) + step) & 255
        for k, v in enumerate((1, sy, sx, step * sgy, side * sgx)):
            m[a + k] = v
        for v, val in ((0x7358, tx), (0x735A, ty), (0x735C, sx), (0x735E, sy), (0x7360, ddx), (0x7362, ddy),
                       (0x7364, sgx), (0x7366, sgy), (0x7368, step), (0x736A, side)):
            m[v] = val                             # the working variables, as the game leaves them
        m[0x7296] = 0
        sound(m, 2)
        return


def bullets(m):                                    # &273C: the aimed bullets fly
    m[0x72DE] = 3
    for a in (0x8ACC, 0x8AD1, 0x8AD6):
        m.setw(0x007E, a)
        if m[a] == 0:
            continue
        y, x = m[a + 1], m[a + 2]
        m[0x0064], m[0x0065] = y, x
        bullet_hit(m, a)
        y, x = (y + m[a + 3]) & 255, (x + m[a + 4]) & 255
        m[0x735E], m[0x735C] = y, x
        if x > 0x3C: m[a] = 0
        if y > 0x70: m[a] = 0
        m[a + 1], m[a + 2] = y, x


def bullet_hit(m, a):                              # &1BE4: 8 high, 3 wide, against the player's boxes
    if hits(boxes(m, 0x80AF), m[0x0064], m[0x0065], 8, 3) is not None:
        puff(m)
        m[a] = 0
        damage(m, 1)
        m[0x7296] = 0
        sound(m, 1)
        return True
    return False


def hurt_player(m):                                # &1855: touched by the guardian or the boss
    m[0x0064], m[0x0065] = m[0x0094], m[0x0092]
    m[0x72D4] = 3; m[0x72DE] = 3
    damage(m, 3)
    explosion(m, 3)


def guardian(ram):
    """&21E8, each pass in room 10 while &7284 (its animation, 1-7) is not 0. It stands still, fires,
    and now and then (draw <= &28) jumps for 9 passes along the table &8300, sideways by a random
    0-3 (towards the room's middle). &731C is its y, &731A its x, &731E the jump step; 20 and up: dying."""
    m = mem(ram)
    if m[0x7284] == 0:
        return m.m
    m[0x83C4] = 0x70; m.setw(0x83B7, 0x1A40)
    if m[0x731E] > 0x13:                          # &231B: dying, 15 passes of explosions
        m[0x0064], m[0x0065] = m[0x731C], m[0x731A]
        m[0x72D4] = 4; m[0x72DE] = 3
        m[0x7340] = 4; m[0x7342] = 0x1B
        explosion(m, 4, 4, 0x1B)
        m[0x731E] = m[0x731E] + 1
        if m[0x731E] == 0x23:
            m[0x7284] = 0
        return m.m
    bullets(m)
    if rand(m) <= 0x50:
        aimed_shot(m)
    j = m[0x731E]
    if j:
        m[0x731C] = m[0x731C] + m[0x8300 + j - 1]
        m[0x731A] = m[0x731A] - m[0x734A]
        m[0x731E] = j + 1
        if j + 1 == 0x0A:
            m[0x83C4] = 0x78; m.setw(0x83B7, 0x1950)
            m[0x731E] = 0; m[0x7296] = 5; sound(m, 1)
    e = m.w(0x7318)                                # &2358: into its entry (y, x)
    m[e], m[e + 1] = m[0x731C], m[0x731A]
    m[0x0064], m[0x0065] = (m[0x731C] + 0x18) & 255, m[0x731A]
    m[0x7284] = m[0x7284] + 1
    if m[0x7284] == 8:
        m[0x7284] = 1
    if rand(m) <= 0x28 and m[0x731E] == 0:
        m[0x731E] = 1
        m[0x734A] = div(rand(m), 0x55)
        if m[0x731A] <= 0x23:
            m[0x734A] = -m[0x734A]
    m[0x006C], m[0x006E] = 0x38, 0x0C
    if hits(boxes(m, 0x80AF), m[0x0064], m[0x0065], 0x38, 0x0C) is not None:
        hurt_player(m)
    return m.m


def guardian_hit(m, e):
    """&22E4 (from &0C35): the guardian hit by a shot or a blast. The 40th hit kills it: 1000 points,
    its walls go, &7278 = 1 so it never comes back, and &0C56 removes it (+5 points, an explosion of
    &72D4 puffs) while &21E8 plays the dying sequence."""
    m[0x7320] = m[0x7320] + 1
    if m[0x7320] == 0x28:
        m[0x7274] = 0x0A
        m.setw(0x727E, m.w(0x727E) + 1000)
        m[m.w(0x72E6)] = 0xFF
        m[0x7278] = 1
        m[0x731E] = 0x14
        kill(m, e, m[0x72D4])


def boss_hit(m, e):
    """&2178 (from &0C35): a boss part hit. The 20th hit on a part removes it: 750 points, an explosion of
    10 puffs; the enemy count is not decreased, so nothing else comes in. With the last part (&727C)
    the first wall box gets type 0."""
    m[e + 10] = m[e + 10] + 1
    if m[e + 10] == 0x14:
        m.setw(0x727E, m.w(0x727E) + 0x2EE)
        m[0x727C] = m[0x727C] - 1
        m[e] = 0
        m[0x0064], m[0x0065] = m[e + 1], m[e + 2]
        m[0x72DE] = 3; m[0x72D4] = 0x0A
        explosion(m, 0x0A, 7, m[0x7342])
        if m[0x727C] == 0:
            m[m.w(0x72E6)] = 0


def special_hit(ram):                              # &22E4 / &2178 as traced: the entry is in &006A
    m = mem(ram)
    e = m.w(0x006A)
    (guardian_hit if m[e] == 2 else boss_hit)(m, e)
    return m.m


def spawn(ram):
    """&12A0, called each pass after the enemies' move, and once with &730E = 1 when a room is entered
    (&1F14). It prints the score (not modelled) and walks the room's spawn list."""
    m = mem(ram)
    m[0x73A0] = 1
    first = m[0x730E]
    p = 0x6F74 + m[0x6E60 + m[0x7294]]
    m.setw(0x7308, p)
    if m[0x729E] == 4:                           # checked once, before the list
        return m.m
    while True:
        kind, prob = m[p + 1], m[p]
        m.setw(0x730A, kind); m.setw(0x730C, prob)
        if prob == 0xFF:
            return m.m
        if first:
            prob = (prob + 100) & 0xFFFF          # entering a room: a better chance (8 bits are compared,
            m.setw(0x730C, prob)                  # so a chance above 155 wraps round and becomes smaller)
            special(m, p, kind)
        if not kind > 2:
            if not (prob & 255) < rand(m):        # spawn if chance >= random
                new_enemy(m, p, kind, first)
        p += 2
        if kind > 1:
            p += 2                                # walkers carry their position: [y][x]
        m.setw(0x7308, p)


def new_enemy(m, p, kind, first):                # &15C6: the first free entry of 4, then &1349
    for e in range(TABLE, TABLE + 48, 12):
        m.setw(0x0078, e)
        if m[e] == 0:
            break
    else:
        return False
    m[e + 9] = 4                                  # &15FE: state 4, ready (0..3: appearing)
    if kind == 2:                                 # &166F: a walker, at its place in the list
        y, x, dx = m[p + 2], m[p + 3], 0xFF
        if not first:
            m[e + 9] = 0
    else:                                         # a flyer comes in from one side at a random height
        rand(m)                                   # &1616: a draw that is not used
        dx, x = kind + 1, 0xFA
        if not rand(m) > 0x80:
            dx, x = 0xFF - kind, 0x38
        y = (rand(m) // 0x17 * 8) & 255
        if first:
            x = rand(m) // 7 + 0x0A               # already on the screen
    m.setw(0x7310, y); m.setw(0x7312, x); m.setw(0x7314, dx)
    for k, v in enumerate((3, y, x, 0, 0, kind, dx, 0, 0xFF)):
        m[e + k] = v
    m[0x729E] = m[0x729E] + 1
    m[e + 3], m[e + 4] = m[0x8316 + 2 * kind], m[0x8317 + 2 * kind]
    return True


def special(m, p, kind):                         # &139D: the guardian (kind 4) and the boss (kind 5)
    if kind == 4 and m[0x7278] == 0:
        walls(m)
        m[0x7316] = 0x28; m[0x7284] = 1
        new_enemy(m, p, kind, True)
        e = m.w(0x0078)
        m.setw(0x7318, e + 1)
        for k, v in enumerate((2, 0x24, 0x2D, 0x48, 0x0D)):
            m[e + k] = v
        m.setw(0x731A, m[p + 3]); m.setw(0x731C, m[p + 2]); m.setw(0x731E, 0); m.setw(0x7320, 0)
    if kind == 5:
        walls(m)
        m[0x729E] = 4; m[0x7316] = 8
        for e, x, mode in ((TABLE, 0x3A, 0), (TABLE + 12, 0x87, 2), (TABLE + 24, 0x64, 4)):
            for k, v in enumerate((5, 0x3C, x, 0x30, 8, 5, 0xFF, mode, 0, 0, 0, 0)):
                m[e + k] = v
        m[TABLE + 36] = 0


def walls(m):                                    # &14A6: the player to the left edge, two wall boxes
    m[0x0092] = 0
    a = m.w(0x72E6)
    for k, v in enumerate((1, 0, 0x3E, 0x70, 2, 1, 0, 0xFE, 0x70, 2, 0xFF)):
        m[a + k] = v


def shots(ram):
    """&1B41: the enemies' shots, 3 slots of 4 bytes [dx][y][x][sprite] (the third slot overlaps the byte
    after the second, &80CB). A shot that touches the player (list &80AF, 8 high, 3 wide) is removed and
    costs a point of energy (&1F91); it still moves; past x &3C it is removed."""
    m = mem(ram)
    m[0x72DE] = 3
    for a in (SHOTS, SHOTS + 4, SHOTS + 8):
        dx = m[a]
        m[0x733A] = dx
        if dx == 0:
            continue
        y, x = m[a + 1], m[a + 2]
        m[0x0064], m[0x0065] = y, x
        if bullet_hit(m, a):
            pass
        x = (x + dx) & 255
        m[0x733C] = x
        m[a + 2] = x
        if x > 0x3C:
            m[a] = 0
    return m.m


def puff(m):                                     # &0E97: an explosion at &0064, first free slot of 10
    for a in range(0x8A7A, 0x8AA0, 4):
        if m[a] == 0:
            m[a] = 1; m[a + 1] = m[0x0064]; m[a + 2] = m[0x0065]; m[a + 3] = m[0x72DE]
            return a
    return 0x8AA2


REGIONS = [(TABLE, 48, 'enemies'), (SHOTS, 12, 'enemy shots'), (0x727E, 2, 'score'), (0x729E, 1, 'count'),
           (0x72BE, 1, 'damage'), (0x8A7A, 40, 'explosions'), (0x0092, 1, 'player x'),
           (0x8064, 75, 'room boxes'), (0x7316, 12, 'guardian vars'), (0x8ACC, 15, 'aimed bullets'), (0x7284, 1, 'guardian anim'),
           (0x7278, 1, 'guardian gone'), (0x727C, 1, 'boss parts')]
OWN = {0x12A0: [(0x7308, 14, 'spawn vars')]}   # working variables shared with &169E: compared for &12A0 only
MODELS = {0x169E: move, 0x12A0: spawn, 0x1B41: shots, 0x21E8: guardian, 0x22E4: special_hit, 0x2178: special_hit}


if __name__ == '__main__':
    ok = bad = skipped = formula = formula_bad = 0
    for path in sys.argv[1:]:
        for i, r in enumerate(pickle.load(open(path, 'rb'))):
            if r['routine'] not in MODELS:
                continue
            for seed, v in r['draws']:
                formula += 1
                if ((seed * 41) & 0x7FFF) & 255 != v: formula_bad += 1
            DRAWS[:] = [list(d) for d in r['draws']]
            got = MODELS[r['routine']](r['entry'])
            if got is None:
                skipped += 1; continue
            diff = [(name, list(got[a:a + n]), list(r['exit'][a:a + n])) for a, n, name in REGIONS + OWN.get(r['routine'], [])
                    if got[a:a + n] != r['exit'][a:a + n]]
            if DRAWS:
                diff.append(('draws left', len(DRAWS), 0))
            if diff:
                bad += 1
                if bad <= 8:
                    print(path, i, hex(r['routine']), 'entry enemies', [list(r['entry'][TABLE + 12 * k:TABLE + 12 * k + 10]) for k in range(4)])
                    for d in diff: print('   ', d)
            else:
                ok += 1
    print('%d routine passes reproduced exactly (&169E, &12A0, &1B41, &21E8, &22E4, &2178), %d differ, %d not modelled' % (ok, bad, skipped))
    print('random generator: %d draws, %d not matching seed x 41' % (formula, formula_bad))
