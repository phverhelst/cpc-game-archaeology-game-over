"""A simulator of Game Over part I: the main loop (&0351) and every routine it calls, in Python, on a copy of
the game's memory. Drawing and sound are left out; everything that decides the play is here. The enemies
come from tools/enemy_model.py; the rest is written here from the decompiled listing
(`python3 decompile/idioms.py build/p1_play.bin 0160 2C4E --list 0160 2C4E`), statement by statement, with
the game's address on each routine. The variables stay where the game keeps them, so the simulator's memory
can be compared with the game's, pass by pass (tools/pass_trace.py):

    python3 tools/sim.py build/pt_a.pkl [...]          # each pass from the game's memory, then the whole run

A pass returns 'play', 'end' (room 19 reached: the access code), or 'over' (no lives left).
"""
import os, sys, pickle, zlib
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'tools'))
import enemy_model as E
from enemy_model import Mem, div
from room_model import build

KEYS = ('up', 'down', 'left', 'right', 'fire', 'grenade')


class Sim:
    def __init__(self, ram, draws=None, frames=5):
        """ram: the game's memory at the top of a pass. draws: a list of recorded draws to take values from
        (verification); without it, the generator runs on the seed at &012C, which the frame interrupt
        also advances: `frames` per pass."""
        self.m = Mem(ram)
        self.draws, self.frames = draws, frames
        E.SOURCE[0] = self.draw

    # ---- the engine's helpers -------------------------------------------------------------------
    def draw(self, m):                                   # &76B7
        if self.draws is not None:
            seed, v = self.draws.pop(0)
            m.setw(0x012C, (seed * 41) & 0x7FFF)
            return v
        seed = (m.w(0x012C) * 41) & 0x7FFF
        m.setw(0x012C, seed)
        return seed & 255

    def rand(self):                                      # &0DFB
        return E.rand(self.m)

    def collide(self, lst, stride=5, only=None):
        """&8502 (any type but 0) and &8336 (only=4): the box at &0064 (y, x), &006C high, &006E wide,
        against a list. &0068 counts the boxes tested (from &FF); on a hit &006A points at the box,
        otherwise &0068 is &FFFF. Returns the box's address or None."""
        m = self.m
        y, x, h, w = m[0x64], m[0x65], m[0x6C], m[0x6E]
        m.setw(0x68, 0xFFFF)
        a = lst
        while m[a] != 0xFF:
            t = m[a]
            if t != 0 and (only is None or t == only):
                m[0x68] = m[0x68] + 1
                d = (m[a + 1] - y) & 255
                ok = (d < h) if m[a + 1] >= y else (((y - m[a + 1]) & 255) < m[a + 3])
                if ok:
                    ok = ((m[a + 2] - x) & 255) < w if m[a + 2] >= x else (((x - m[a + 2]) & 255) < m[a + 4])
                if ok:
                    m.setw(0x6A, a)
                    return a
            a += stride
        m.setw(0x68, 0xFFFF)
        return None

    def room_boxes(self):                                # &23A9
        return self.collide(0x8064)

    def player_box(self):                                # &23BE
        return self.collide(0x80AF)

    def enemies(self):                                   # &23D3
        self.m[0x8062] = 0xFF
        return self.collide(0x8032, 12)

    def at(self, y, x, h=None, w=None):
        m = self.m
        m[0x64], m[0x65] = y & 255, x & 255
        if h is not None: m.setw(0x6C, h)
        if w is not None: m.setw(0x6E, w)

    def clear(self, a, n):                               # &758E
        for k in range(n):
            self.m[a + k] = 0

    # ---- the main loop --------------------------------------------------------------------------
    def step(self, keys=()):
        """One pass of &0351, with these keys held."""
        m = self.m
        if self.draws is None:
            m.setw(0x012C, (m.w(0x012C) + self.frames) & 0xFFFF)
        k = set(keys)
        if m[0x729C]:
            self.platforms()
        if m[0x7282]:
            return self.dying(k)
        if m[0x72A8] == 0:
            self.fall()
        m[0x72AA] = 0
        if 'right' in k and not m[0x72A8]:
            m[0x72AA] = 2; m.setw(0x72AC, 0); self.walk()
        if 'left' in k and not m[0x72A8]:
            m[0x72AA] = 0xFE; m.setw(0x72AC, 0x248); self.walk()
        if 'fire' in k and not (m[0x72AE] or m[0x72A8]):
            self.fire()
        m[0x72A6] = m[0x7294]
        x = m[0x92]
        if 0x39 < x <= 0x80:                             # out on the right
            m[0x92] = 0xFE; m[0x7294] = m[0x7294] + 1
            return self.enter_room()
        if 0x80 < x <= 0xFD:                             # out on the left
            m[0x92] = 0x38; m[0x7294] = m[0x7294] - 1
            return self.enter_room()
        if 'grenade' in k and not (m[0x72A2] or m[0x72A8]) and m[0x727A]:
            self.throw()
        if 'up' in k and not m[0x728E]:
            m[0x72B6] = 0xFC; m[0x72B8] = 0; m.setw(0x6C, 0x10); self.up_down()
        m[0x728A] = 6; m[0x72BA] = 0; m.setw(0x72BC, m.w(0x7290))
        if 'down' in k and not m[0x728E]:
            m[0x72B6] = 4; m[0x72B8] = 0x10; m.setw(0x6C, 8); self.up_down()
        m[0x72AE] = 1 if 'fire' in k else 0
        if 0x62 < m[0x94] <= 0xB4:                       # fell out of the play area
            self.lose_life()
        return self.after_moves()

    def after_moves(self, drain=True):                   # &0522 (&052C without the damage): the rest
        m = self.m
        if drain and m[0x72BE]:
            self.drain()
        if m[0x728E]:
            self.jump()
        if m.w(0x7298):
            self.turret()
        if m[0x7294] == 0x0A:
            E.guardian(m)
        if m[0x72A0]:
            self.energy_capsule()
        if m[0x72A2]:
            self.grenade()
        m[0x72C0] = (8 * m[0x72BA]) & 255                 # &0593: the player's box, lower when crouching
        b = 0x80AF
        for k, v in enumerate((1, m[0x72C0] + m[0x94] + 1, m[0x92] + 1, 0x15 - m[0x72C0], 4, 0xFF)):
            m[b + k] = v
        if m[0x7286]:
            self.shield()
        m.setw(0x0066, (0x673E + m.w(0x72BC) + m.w(0x7292)) & 0xFFFF)
        E.shots(m)                                       # &1B41
        E.spawn(m)                                       # &12A0
        E.move(m)                                        # &169E
        self.bullets()                                   # &0B4E
        self.puffs()                                     # &0EF5
        return 'play'

    # ---- the player -----------------------------------------------------------------------------
    def fall(self):                                      # &075E
        m = self.m
        m[0x72C8] = 1
        self.at(m[0x94] + 0x18, m[0x92], 3, 6)
        b = self.room_boxes()
        if b is None:
            m[0x94] = m[0x94] + 4; return
        m[0x72D2] = m[b]
        if m[b] <= 2:
            m[0x94] = m[b + 1] - 0x18; m[0x72C8] = 0; m[0x728E] = 0; return
        self.touch()
        m[0x94] = m[0x94] + 4

    def walk(self):                                      # &06AB
        m = self.m
        m.setw(0x7292, m.w(0x72AC))
        if not (m[0x728E] | m[0x72BA] | m[0x72C8]):
            m.setw(0x7290, m.w(0x7290) + 0x92)
            if m.w(0x7290) > 0x12C:
                m.setw(0x7290, 0)
        if m[0x728E]:
            return
        self.wall()
        if not (m[0x72C8] | m[0x72BA] | m[0x72CA]):
            m[0x92] = m[0x92] + m[0x72AA]

    def wall(self):                                      # &07CD
        m = self.m
        m[0x728C] = 6 if m[0x72AA] == 2 else 0xFE
        self.at(m[0x94] + 4, m[0x92] + m[0x728C], 0x10, 2)
        b = self.room_boxes()
        m[0x72CA] = 0
        if b is not None:                                # &0818
            m[0x72D2] = m[b]
            if m[b] <= 2:
                m[0x72CA] = 1
            else:
                self.touch()

    def touch(self):                                     # &082F: the player touches a box of type &72D2
        m = self.m
        t = m[0x72D2]
        if t == 0x0C:                                    # the weapon: 4 shots
            m[0x7288] = 4; self.take(); E.sound(m, 0)
        elif t == 0x0A:                                  # 3 grenades
            self.take(); m[0x727A] = m[0x727A] + 3; m[0x73A0] = 0; E.sound(m, 0)
        elif t == 0x0B:                                  # the shield
            m[0x72C6] = 0; m[0x72C4] = 1; m[0x72C2] = 0; m[0x7286] = 1; self.take(); E.sound(m, 0)
        elif t == 0x0D:                                  # deadly
            m[0x72D4] = 5
            a = m.w(0x6A)
            m[0x64], m[0x65] = m[a + 1], m[a + 2]
            E.explosion(m, m[0x72D4])
            self.take(); self.lose_life(); E.sound(m, 1)
        else:
            self.capsule()

    def capsule(self):                                   # &08CA: the energy capsule (type 9)
        m = self.m
        if m[0x72D2] == 9:
            self.refill()
            m[0x72A0] = 0
            m[m.w(0x72D6)] = 0
            E.sound(m, 0)

    def refill(self):                                    # &08E8
        self.m[0x72D8] = 0x88; self.m[0x72BE] = 0

    def take(self):                                      # &0E71: the object is used up
        m = self.m
        p = m.w(0x729A)
        m[p - 1] = 0; m[p + 7] = 0; m[m.w(0x72D6)] = 0
        m.setw(0x729A, 0)

    def head(self):                                      # &0951
        m = self.m
        self.at(m[0x94], m[0x92], 4, 6)
        b = self.room_boxes()
        if b is not None:
            m[0x72D2] = m[b]
            if m[b] == 1:
                m[0x728E] = 0; return
        self.capsule()                                   # &098E: with &72D2 as it is, even after no hit

    def jump(self):                                      # &0706
        m = self.m
        m[0x72CC] = m[0x82F4 + m.w(0x728E)]
        m[0x94] = m[0x72CE] - m[0x72CC]
        m[0x728E] = m[0x728E] + 1
        if m[0x728E] == 10:
            m[0x728E] = 0
        if m[0x728E] <= 4:
            self.head()
        m[0x72AA] = m[0x72D0]
        self.wall()
        if not m[0x72CA]:
            m[0x92] = m[0x92] + m[0x72D0]

    def ladder(self):                                    # &0A2B
        m = self.m
        self.at(m[0x94] + m[0x72B8], m[0x92], None, 6)
        m.setw(0x66, 0x8064)
        return self.collide(0x8064, only=4)

    def up_down(self):                                   # &0992
        m = self.m
        if m[0x72A8]:                                    # &0A4D: climbing
            m[0x94] = m[0x94] + m[0x72B6]
            m.setw(0x7290, m.w(0x7290) + 0x92)
            if m.w(0x7290) == 0x124:
                m.setw(0x7290, 0)
            if m[0x72B6] == 4:
                m[0x72B8] = 0x18
            if self.ladder() is None:
                m[0x72A8] = 0; m.setw(0x7292, m.w(0x72DA))
            return
        if m[0x72C8]:
            return
        if m[0x72B6] == 4:
            m[0x72B8] = 0x18
            if self.ladder() is None:
                return self.crouch_or_jump()
        m[0x72A8] = 0
        b = self.ladder()
        if b is not None:
            m[0x72A8] = 1
            m.setw(0x72DA, m.w(0x7292)); m.setw(0x7290, 0); m.setw(0x72BC, 0); m.setw(0x7292, 0x490)
            m[0x92] = m[b + 2]
            return
        self.crouch_or_jump()

    def crouch_or_jump(self):                            # &09FE
        m = self.m
        if m[0x72B6] == 4:
            m[0x728A] = 0x0C; m[0x72BA] = 1; m.setw(0x72BC, 0x1B6); return
        m[0x72CE] = m[0x94]; m[0x72D0] = m[0x72AA]; m[0x728E] = 1

    def drain(self):                                     # &1F37: one point of damage a pass
        m = self.m
        m[0x72D8] = m[0x72D8] + 1
        m[0x72BE] = m[0x72BE] - 1
        if m[0x72D8] == 0xA7:
            self.lose_life()

    def lose_life(self):                                 # &1F72
        self.m[0x7282] = 1; self.m[0x7276] = self.m[0x7276] - 1

    def shield(self):                                    # &05D9
        m = self.m
        m[0x72C2] = m[0x72C2] + 1
        if m[0x72C4] != m[0x72C2]:
            return
        m[0x72C2] = 0
        m[0x7286] = m[0x7286] + 1
        if m[0x7286] == 3:
            m[0x7286] = 1
            m[0x72C6] = m[0x72C6] + 1
            if m[0x72C6] == 7:
                m[0x72C6] = 0
                m[0x72C4] = m[0x72C4] + 1
                if m[0x72C4] == 4:
                    m[0x7286] = 0

    # ---- shots and grenades ---------------------------------------------------------------------
    def fire(self):                                      # &0A9D
        m = self.m
        n = m.w(0x7288)
        for a in range(0x8A68, 0x8A68 + 4 * n, 4):
            m.setw(0x7E, a)
            if m[a] == 0:
                m[a] = 0xFC; m[0x72DC] = 0xFE            # &0AFE
                if m.w(0x7292) == 0:
                    m[0x72DC] = 6; m[a] = 4
                m[0x7296] = 0; E.sound(m, 0)
                m[a + 1] = m[0x94] + m[0x728A]
                m[a + 2] = m[0x92] + m[0x72DC]
                return

    def throw(self):                                     # &0449
        m = self.m
        m[0x72B0] = m[0x94] + m[0x728A]
        m[0x72B2] = m[0x92] + 2
        m[0x72A2] = 1; m[0x72B4] = 0xFD
        m[0x727A] = m[0x727A] - 1
        E.sound(m, 1)
        m[0x73A0] = 0
        if m.w(0x7292) == 0:
            m[0x72B4] = 3

    def bullets(self):                                   # &0B4E
        m = self.m
        m[0x72DE] = 0
        n = m.w(0x7288)
        m.setw(0x72E0, (0x673E + 0x5A2 + 9 * n) & 0xFFFF)
        for a in range(0x8A68, 0x8A68 + 4 * n, 4):
            m.setw(0x7E, a)
            m[0x72E2] = m[a]
            if m[a] == 0:
                continue
            self.at(m[a + 1], m[a + 2], 5, 3)
            if self.enemies() is not None:
                E.puff(m)
                m[a] = 0
                m[0x72D4] = 3
                self.hit(m.w(0x6A))
            b = self.room_boxes()
            if b is not None:
                self.box_hit(b, a)
            m[a + 2] = m[a + 2] + m[0x72E2]
            if m[a + 2] > 0x3C:
                m[a] = 0

    def hit(self, e):                                    # &0C35
        m = self.m
        m[0x72D2] = m[e]
        if m[e] == 2:
            E.guardian_hit(m, e)
        elif m[e] == 5:
            E.boss_hit(m, e)
        else:
            E.kill(m, e, m[0x72D4])

    def box_hit(self, b, shot):                          # &0CE7
        m = self.m
        m[0x72E8] = m[b]
        if m[b] == 2:
            self.container()
        elif m[b] == 3:
            self.turret_hit()
        elif m[b] > 3:
            return
        m[shot] = 0
        E.puff(m)

    def container(self):                                 # &0D24: the third hit opens it
        m = self.m
        p = m.w(0x729A)
        m[0x72EA] = m[p + 6] + 1
        m[p + 6] = m[0x72EA]
        if m[0x72EA] <= 2:
            return
        m.setw(0x72D4, 3)
        E.explosion(m, 3)
        for i in range(4):
            m.setw(0x78, i)
            r = self.rand()
            if not m[0x8790 + i] < r:                    # this object, with a chance from &8790
                m[p - 1] = 2
                m[p + 7] = i + 0x0A
                m[m.w(0x72D6)] = i + 0x0A
                g = (m.w(0x8730 + 0x56 + 2 * i) + 0x3450) & 0xFFFF
                m.setw(p + 4, g)
                return
        self.take()                                      # none: an energy capsule rises from it
        m[0x72A0] = 1
        b = m.w(0x6A)
        m[0x72EE] = m[b + 1] + 4
        m[0x72F0] = m[b + 2] + 1

    def energy_capsule(self):                            # &0E02
        m = self.m
        d = m.w(0x72D6)
        for k, v in enumerate((9, m[0x72EE], m[0x72F0], 8, 4)):
            m[d + k] = v
        m[0x64], m[0x65] = m[0x72EE], m[0x72F0]
        m[0x72EE] = m[0x72EE] - 2
        m[0x72A0] = m[0x72A0] + 1
        if m[0x72A0] == 5:
            m[0x72A0] = 1
        if m[0x72EE] > 0xC8:
            m[0x72A0] = 0

    def turret_hit(self):                                # &0CAA: ten hits
        m = self.m
        p = m.w(0x7298)
        m[0x72E4] = m[p + 3] + 1
        m[p + 3] = m[0x72E4]
        if m[0x72E4] == 0x0A:
            m[m.w(0x72E6)] = 0xFF
            m[p + 3] = 0
            m.setw(0x7298, 0)

    def turret(self):                                    # &258D, &25B0
        m = self.m
        E.bullets(m)
        if self.rand() <= 0x50:
            E.aimed_shot(m)

    def puffs(self):                                     # &0EF5: explosions play 4 frames
        m = self.m
        for a in range(0x8A7A, 0x8AA0, 4):
            m.setw(0x7A, a)
            if m[a] == 0:
                continue
            m[0x72F2] = m[a + 3]
            m[0x72F4] = m[a]
            m[0x64], m[0x65] = m[a + 1], m[a + 2]
            m[0x72F4] = m[0x72F4] + 1
            if m[0x72F4] == 4:
                m[0x72F4] = 0
            m[a] = m[0x72F4]

    def grenade(self):                                   # &0F95
        m = self.m
        if m[0x72A2] > 0x0B:
            return self.shrapnel()
        m[0x72F6] = m[0x72B0] - m[0x82F4 + m.w(0x72A2)]
        m[0x72B2] = m[0x72B2] + m[0x72B4]
        self.at(m[0x72F6], m[0x72B2], 8, 2)
        b = self.room_boxes()
        if b is not None and m[b] == 1:
            return self.explode()
        if self.enemies() is not None:
            return self.explode()
        m[0x72A2] = m[0x72A2] + 1
        if m[0x72A2] == 0x0C:
            self.explode()

    def explode(self):                                   # &104E
        m = self.m
        m[0x7296] = m[0x7288]
        E.sound(m, 1)
        m[0x72A2] = 0x0C
        if m[0x7288] == 2:
            m.setw(0x6C, 0x18); m.setw(0x6E, 8); m[0x72F8] = 0x0C; m[0x72FA] = 4
            self.blast()
            m[0x72DE] = 0                                # &102E
            m[0x64], m[0x65] = m[0x72F6], m[0x72B2]
            m[0x72D4] = 3
            E.explosion(m, 3)
            m[0x72A2] = 0
            return
        k = 1                                            # &1092: 8 fragments, two speeds
        for a in (0x8AA4, 0x8AB8):
            y, x = m[0x72F6], m[0x72B2]
            frag = (k, y, x, k, k, k, y, x, k, -k, k, y, x, -k, k, k, y, x, -k, -k)
            for j, v in enumerate(frag):
                m[a + j] = v
            k += 1
        m[0x72FC] = k
        m.setw(0x7E, 0x8ACC)

    def blast(self):                                     # &115B: a box around the grenade, 4 times
        m = self.m
        m[0x72FE] = m[0x72F6]
        if ((m[0x72F6] - m[0x72F8]) & 255) > 0xB4:
            m[0x72FE] = m[0x72F8]
        m[0x7300] = m[0x72B2]
        if ((m[0x72B2] - m[0x72FA]) & 255) > 0xDC:
            m[0x7300] = m[0x72FA]
        for i in range(4):
            m.setw(0x78, i)
            m[0x64] = m[0x72FE] - m[0x72F8]
            m[0x65] = m[0x7300] - m[0x72FA]
            if self.enemies() is not None:
                m[0x72D4] = 2
                self.hit(m.w(0x6A))

    def shrapnel(self):                                  # &11DC
        m = self.m
        m[0x72A2] = m[0x72A2] + 1
        for a in range(0x8AA4, 0x8AC8, 5):
            m.setw(0x7E, a)
            m[0x64], m[0x65] = m[a + 1], m[a + 2]
            m[0x7302] = (m[a] * 0x42) & 255
            m[0x7304], m[0x7306] = m[a + 1], m[a + 2]
            m[a + 1] = 2 * m[a + 4] + m[0x7304]
            m[a + 2] = m[a + 3] + m[0x7306]
        if m[0x72A2] == 0x13:
            m[0x72A2] = 0
        if m[0x72A2] == 0x0F:                            # &1145: the blast, larger
            m.setw(0x6C, 0x38); m.setw(0x6E, 0x20); m[0x72F8] = 0x1C; m[0x72FA] = 0x10
            self.blast()

    # ---- the room -------------------------------------------------------------------------------
    def platforms(self):                                 # &2472: two moving platforms
        m = self.m
        for i in range(2):
            m[0x82] = i
            p = (0x0E * m.w(0x82) + m.w(0x7326)) & 0xFFFF
            m.setw(0x7350, p)
            m[0x64], m[0x65] = m[p + 4], m[p + 5]
            m[0x7352] = m[p + 4]
            d = (5 * m.w(0x82) + m.w(0x72E6)) & 0xFFFF
            for k, v in enumerate((1, m[0x7352], m[p + 5], 0x0A, 7, 0xFF, 0xFF)):
                m[d + k] = v
            m[0x7354] = m[p + 2]
            m[p + 4] = m[0x7352] + m[0x7354]
            m[0x7356] = m[p + 3]
            if m[p + 4] == m[p + m.w(0x7356)]:           # a stop in its list: turn back
                m[0x7356] = m[0x7356] + 1
                m[0x7354] = -m[0x7354]
                if m[0x7356] == 0x0E:
                    m[0x7356] = 6
            m[p + 3] = m[0x7356]
            m[p + 2] = m[0x7354]

    def build_room(self):                                # &27FF: the collision boxes (room_model)
        m = self.m
        written = []
        build(m.m, 1, m[0x7294], written)
        a = 0x8064
        for b, kept in written:                          # as the game writes them: an entry with no type is
            for k in range(5):                           # written, then dropped (its bytes stay past the end)
                m[a + k] = b[k]
            if kept:
                a += 5
        m[a] = 0xFF
        m.setw(0x72E6, a)

    def enter_room(self):                                # &02FC
        m = self.m
        self.clear(0x80C3, 0x0F)
        m.setw(0x7298, 0); m.setw(0x729A, 0); m[0x729C] = 0; m[0x729E] = 0
        self.clear(0x8A68, 0x73)
        m[0x72A0] = 0; m[0x72A2] = 0
        self.build_room()
        self.enemies_of_room()
        m[0x72A4] = m[0x72A6]
        self.objects()
        if m[0x7294] == 0x13:
            m[0x7282] = 1; m[0x7280] = 1
        return 'play'

    def enemies_of_room(self):                           # &1EC2
        m = self.m
        if m[0x7294] == m[0x72A4]:                       # back to the room before: its enemies come back
            for a in range(0x8032, 0x8062):
                m[a], m[a - 0x32] = m[a - 0x32], m[a]
            return
        for k in range(0x32):
            m[0x8000 + k] = m[0x8032 + k]
        self.clear(0x8032, 0x32)
        m[0x730E] = 1
        E.spawn(m)
        m[0x730E] = 0

    def objects(self):                                   # &14DB: the room's objects (&6E74, kept per game)
        m = self.m
        p = (0x6E74 + m[0x6E4C + m.w(0x7294)]) & 0xFFFF
        while True:
            m.setw(0x7322, p)
            t = m[0x7324] = m[p]
            if t == 0xFF:
                return
            if t == 1:                                   # platforms
                m[0x729C] = 1; m.setw(0x7326, p); return
            if t == 2:                                   # a container: a box, of the type it holds now
                d = m.w(0x72E6)
                for k in range(5):
                    m[d + k] = m[p + k]
                m[d] = m[p + 8]
                m.setw(0x72D6, d)
                m.setw(0x72E6, d + 5)
                m[d + 5] = 0xFF
                m.setw(0x729A, p + 1)
            if t == 3 and m[p + 3] != 0:                 # a turret, until it has taken ten hits
                m.setw(0x7298, p); m[0x7316] = 0; m.setw(0x7318, p + 1)
                d = m.w(0x72E6)
                for k in range(3):
                    m[d + k] = m[p + k]
                m[d + 3] = 8; m[d + 4] = 8; m[d + 5] = 0xFF
            p += 9
            if t == 3:
                p -= 5

    # ---- losing a life --------------------------------------------------------------------------
    def dying(self, k):                                  # &1FA2: the death, 48 passes
        m = self.m
        m[0x72DE] = 3
        m[0x7282] = m[0x7282] + 1
        n = m[0x7282]
        if not n > 0x13:                                 # explosions on the player, growing
            m[0x7340] = 0x0F; m[0x7342] = 0x28
            m[0x72D4] = div(n, 3)
            m[0x64], m[0x65] = m[0x94], m[0x92]
            E.explosion(m, m[0x72D4], 0x0F, 0x28)
            return self.after_moves(False)
        if n == 0x31:
            return self.restart()
        if n == 0x14:
            m[0x7344] = m[0x94]; m[0x7346] = m[0x92]; m[0x94] = 0x8C
        if n > 0x2D:
            return self.after_moves(False)
        a = (0x8A0E + 2 * m.w(0x7282)) & 0xFFFF       # the explosion drifts along a table
        m.setw(0x7348, a)
        m[0x7344] = m[0x7344] + m[a]
        m[0x7346] = m[0x7346] + m[a + 1]
        m[0x64], m[0x65] = m[0x7344], m[0x7346]
        m[0x72D4] = 3
        E.explosion(m, 3)
        return self.after_moves(False)

    def restart(self):                                   # &0241
        m = self.m
        if m[0x7280]:
            return 'end'
        if m[0x7276] == 0:
            return 'over'
        m[0x73A0] = 0
        self.refill()
        self.clear(0x8000, 0x64)
        m[0x7282] = 0; m[0x7284] = 0; m[0x7286] = 0
        m.setw(0x7288, 2); m[0x728A] = 4; m[0x728C] = 6; m[0x728E] = 0
        m.setw(0x7290, 0); m.setw(0x7292, 0)
        m[0x7294] = m[0x7274]                           # the last checkpoint: room 0, or 10 after the guardian
        m[0x92] = 4; m[0x94] = 0x3C
        self.build_room()
        E.sound(m, 0)
        return self.enter_room()


# ---- comparison with the game --------------------------------------------------------------------
REGIONS = [(0x0092, 1, 'player x'), (0x0094, 1, 'player y'), (0x7274, 0x12C, 'variables'), (0x8000, 0xCF, 'enemies and boxes'),
           (0x8A68, 0x73, 'shots and effects'), (0x6E74, 0xFF, 'objects')]
SKIP = set()            # drawing and sound variables, filled below
for a, n in ((0x7296, 1), (0x72E0, 2), (0x7302, 2), (0x7332, 2), (0x736C, 0x1C), (0x7388, 1), (0x83B7, 2), (0x83C4, 1)):
    SKIP.update(range(a, a + n))


def diff(a, b):
    out = []
    for start, n, name in REGIONS:
        d = [(hex(x), a[x], b[x]) for x in range(start, start + n) if x not in SKIP and a[x] != b[x]]
        if d:
            out.append((name, d[:8]))
    return out


if __name__ == '__main__':
    for path in sys.argv[1:]:
        tr = pickle.load(open(path, 'rb'))
        rams = [zlib.decompress(p['ram']) for p in tr]
        ok = bad = 0
        for i in range(len(tr) - 1):
            s = Sim(rams[i], [list(d) for d in tr[i]['draws']])
            r = s.step(tr[i]['keys'])
            if tr[i].get('menu'):                     # the game went back to its menu: compare the outcome
                want = 'end' if tr[i]['end'] else 'over'
                d = [] if r == want else [('outcome', r, want)]
            else:
                d = diff(s.m.m, rams[i + 1])
            if s.draws:
                d.append(('draws left', len(s.draws)))
            if d:
                bad += 1
                if bad <= 6: print(path, 'pass', i, tr[i]['keys'], d)
            else:
                ok += 1
        print('%s: %d passes predicted exactly from the game\'s memory, %d differ' % (path, ok, bad))
        s = Sim(rams[0], [list(d) for p in tr for d in p['draws']])     # the whole run, from the first pass
        for i in range(len(tr) - 1):
            r = s.step(tr[i]['keys'])
            if tr[i].get('menu'):
                want = 'end' if tr[i]['end'] else 'over'
                d = [] if r == want else [('outcome', r, want)]
            else:
                d = diff(s.m.m, rams[i + 1])
            if d:
                print('%s: the whole run follows the game for %d passes, then: %s' % (path, i, d)); break
        else:
            print('%s: the whole run follows the game for all %d passes' % (path, len(tr) - 1))
