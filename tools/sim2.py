"""A simulator of Game Over part II, written as tools/sim.py is for part I: the main loop (&0331) and every
routine it calls, in Python, on a copy of the game's memory, from the decompiled listing
(`python3 decompile/idioms.py build/p2_play.bin 0160 2C80 --list 0160 2C80`). Drawing and sound are left
out, except the parameters they leave in &0064, which later collision tests read.

Part II is compiled from the same source as part I but is a different level: the variables moved
(&6D60-&6E8F instead of &7274-&73A0), and the play differs. The second weapon is a heavy shot fired higher
(25 at the start); there are lifts that carry the player between rooms, water that drowns him (unless he
holds the diving gear), a turret, a shield, and an end boss.

    python3 tools/sim2.py build/p2t_*.pkl          # compared with tools/pass_trace.py traces of part II

A pass returns 'play', 'end' (the boss destroyed: &1CB3), or 'over' (no lives left).
"""
import os, sys, pickle, zlib
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'tools'))
from enemy_model import Mem, div
from room_model import build

ENEMIES, PLAYER_BOX, BOXES = 0x8A5C, 0x8A20, 0x89D6


class Sim2:
    def __init__(self, ram, draws=None, frames=4):
        self.m = Mem(ram)
        self.draws, self.frames = draws, frames

    # ---- the engine's helpers -------------------------------------------------------------------
    def rand(self):                                      # &0EC5 (&76B7): the draw is kept in &6DDE
        m = self.m
        if self.draws is not None:
            seed, v = self.draws.pop(0)
            m.setw(0x012C, (seed * 41) & 0x7FFF)
        else:
            seed = (m.w(0x012C) * 41) & 0x7FFF
            m.setw(0x012C, seed); v = seed & 255
        m[0x6DDE] = v
        return v

    def collide(self, lst, stride=5, only=None):         # &8502 and &8336, as in tools/sim.py
        m = self.m
        y, x, h, w = m[0x64], m[0x65], m[0x6C], m[0x6E]
        m.setw(0x68, 0xFFFF)
        a = lst
        while m[a] != 0xFF:
            t = m[a]
            if t != 0 and (only is None or t == only):
                m[0x68] = m[0x68] + 1
                ok = (((m[a + 1] - y) & 255) < h) if m[a + 1] >= y else (((y - m[a + 1]) & 255) < m[a + 3])
                if ok:
                    ok = (((m[a + 2] - x) & 255) < w) if m[a + 2] >= x else (((x - m[a + 2]) & 255) < m[a + 4])
                if ok:
                    m.setw(0x6A, a)
                    return a
            a += stride
        m.setw(0x68, 0xFFFF)
        return None

    def typed(self):                                     # &8336: only the type poked at &8360
        self.m.setw(0x66, BOXES)
        return self.collide(BOXES, only=self.m[0x8360])

    def room_boxes(self):                                # &237A
        return self.collide(BOXES)

    def player_box(self):                                # &238F
        return self.collide(PLAYER_BOX)

    def enemies(self):                                   # &23A4
        self.m[ENEMIES + 0x30] = 0xFF
        return self.collide(ENEMIES, 12)

    def at(self, y, x, h=None, w=None):
        m = self.m
        m[0x64], m[0x65] = y & 255, x & 255
        if h is not None: m.setw(0x6C, h)
        if w is not None: m.setw(0x6E, w)

    def sound(self, p, n):                               # &18CF, with &0064 = p
        self.m.setw(0x64, p); self.m[0x6DCC] = n

    def clear(self, a, n):
        for k in range(n):
            self.m[a + k] = 0

    # ---- the main loop --------------------------------------------------------------------------
    def step(self, keys=()):
        m = self.m
        if self.draws is None:
            m.setw(0x012C, (m.w(0x012C) + self.frames) & 0xFFFF)
        k = set(keys)
        if m[0x6D86]:
            r = self.lift()
            if r: return r
        if m[0x6D90] == 0:
            r = self.fall()
            if r: return r
        if m[0x6D70]:
            return self.dying()
        m[0x6D92] = 0
        if 'right' in k and not m[0x6D90]:
            m[0x6D92] = 2; m.setw(0x6D94, 0); self.walk()
        if 'left' in k and not m[0x6D90]:
            m[0x6D92] = 0xFE; m.setw(0x6D94, 0x248); self.walk()
        if 'fire' in k and not (m[0x6D96] | m[0x6D90]):
            m[0x6D98] = 0; m[0x6D9A] = 0; self.fire()
        m[0x6D8E] = m[0x6D80]
        x = m[0x92]
        if 0x39 < x <= 0x80:
            m[0x92] = 0xFE; m[0x6D80] = m[0x6D80] + 1
            return self.enter_room()
        if 0x80 < x <= 0xFD:
            m[0x92] = 0x38; m[0x6D80] = m[0x6D80] - 1
            return self.enter_room()
        if 'up' in k and not m[0x6D7A]:
            m[0x6D9C] = 0xFC; m[0x6D9E] = 0; m.setw(0x6C, 0x10); self.up_down()
        if 'grenade' in k and not (m[0x6DA0] | m[0x6D90]) and m[0x6D6A]:
            self.heavy()
        m[0x6D76] = 6; m[0x6DA4] = 0; m.setw(0x6DA6, m.w(0x6D7C))
        if 'down' in k and not m[0x6D7A]:
            m[0x6D9C] = 4; m[0x6D9E] = 0x10; m.setw(0x6C, 8); self.up_down()
        m[0x6D96] = 1 if 'fire' in k else 0
        m[0x6DA0] = 1 if 'grenade' in k else 0
        if 0x54 < m[0x94] <= 0xB4 and m[0x6DA8] == 0:
            r = self.water()
            if r: return r
        return self.rest(drain=True)

    def rest(self, drain):                               # &04FC (&0506 without the damage)
        m = self.m
        if drain and m[0x6DAA]:
            self.drain()
        if m[0x6D7A]:
            self.jump()
        if m.w(0x6D82):
            self.turret()
        if m.w(0x6DAC):
            r = self.boss()
            if r: return r
        m[0x6DAE] = (8 * m[0x6DA4]) & 255
        m[0x64], m[0x65] = m[0x94], m[0x92]
        for k, v in enumerate((1, m[0x6DAE] + m[0x94] + 1, m[0x92] + 1, 0x15 - m[0x6DAE], 4, 0xFF)):
            m[PLAYER_BOX + k] = v
        if m[0x6D74]:
            self.shield()
        m[0x64], m[0x65] = m[0x94], m[0x92]
        m.setw(0x66, (0x6554 + m.w(0x6DA6) + m.w(0x6D7E)) & 0xFFFF)
        self.enemy_shots()                               # &17E2
        self.move_enemies()                              # &1343
        self.shots()                                     # &0C06
        self.puffs()                                     # &0F8E
        m[0x6DB8] = m[0x6DB8] + 1
        if m[0x6DB8] == 5:                               # new enemies: one pass in five
            self.spawn()
            m[0x6DB8] = 0
        return 'play'

    # ---- the player -----------------------------------------------------------------------------
    def fall(self):                                      # &0737
        m = self.m
        m[0x6DA8] = 0; m[0x6DBA] = 1
        self.at(m[0x94] + 0x18, m[0x92], 3, 6)
        m[0x8360] = 2
        if self.typed() is not None:                     # &25E9: on the lift
            p = m.w(0x6E16)
            if m[p + 5] == 0:
                d = m.w(0x6DCE)
                m[0x94] = m[d + 1] - 0x18
                m[0x92] = m[d + 2] + 2
                m[0x6D7A] = 0; m[0x6DA8] = 1
                return
        b = self.room_boxes()                            # &077E
        if b is None:
            m[0x94] = m[0x94] + 4; return
        m[0x6DC4] = m[b]
        if m[b] <= 3:
            m[0x94] = m[b + 1] - 0x18; m[0x6DBA] = 0; m[0x6D7A] = 0; return
        self.touch()
        m[0x94] = m[0x94] + 4

    def walk(self):                                      # &0684
        m = self.m
        m.setw(0x6D7E, m.w(0x6D94))
        if not (m[0x6D7A] | m[0x6DA4] | m[0x6DBA]):
            m.setw(0x6D7C, m.w(0x6D7C) + 0x92)
            if m.w(0x6D7C) > 0x12C:
                m.setw(0x6D7C, 0)
        if m[0x6D7A]:
            return
        self.wall()
        if not (m[0x6DBA] | m[0x6DA4] | m[0x6DBC]):
            m[0x92] = m[0x92] + m[0x6D92]

    def wall(self):                                      # &07CC
        m = self.m
        m[0x6D78] = 6 if m[0x6D92] == 2 else 0xFE
        self.at(m[0x94] + 4, m[0x92] + m[0x6D78], 0x10, 2)
        b = self.room_boxes()
        m[0x6DBC] = 0
        if b is None:
            return
        t = m[0x6DC4] = m[b]                             # &0817
        if t <= 3 and m[0x6D70] == 0:
            m[0x6DBC] = 1; return
        if t == 0x0A and m[0x6D74] == 0:                 # a barrier, crossed only with the shield
            m[0x6DBC] = 1; return
        if t == 0x0B and m[0x92] > 0x33:                 # thrown back
            m[0x6DC2] = 0xFB; m[0x6D7A] = 1; m[0x6DC0] = m[0x94]; return
        self.touch()

    def touch(self):                                     # &0871: types 9, 4, 6, 7
        m = self.m
        t = m[0x6DC4]
        if t == 9 and m[0x6D70] == 0:                    # a mine: blown back, and a life lost
            b = m.w(0x6A)
            m[0x6DC6] = m[b + 1]
            m[0x64], m[0x65] = m[0x6DC6] - 0x0C, m[b + 2] - 1
            m[0x6DC8] = 0; m[0x6DCA] = 8
            self.explosion(0x0A, 0x28)
            m[0x6DC2] = -m[0x6D92]
            m[0x6DC0] = m[0x6DC6] - 0x18
            m[0x6D7A] = 1
            self.lose_life()
            self.sound(0, 1); self.sound(2, 2)
        self.pickup()

    def pickup(self):                                    # &08FD
        m = self.m
        t = m[0x6DC4]
        if t == 4:                                       # energy
            self.refill(); m[0x6D7A] = 0; self.sound(2, 3); return
        if t == 6:                                       # five heavy shots
            m[0x6D6A] = m[0x6D6A] + 5; m[0x73A0] = 0
            m[m.w(0x6DCE)] = 0xFF; m[m.w(0x6DD0)] = 0xFF; m.setw(0x6D84, 0)
            self.sound(0, 1)
        if t == 7:                                       # the shield, and the diving gear for good
            m.setw(0x6DB4, 0x3328 + 0x22)
            m[0x6D74] = 1; m[0x6DB2] = 1; m[0x6DB6] = 0; m[0x6DB0] = 0
            m[m.w(0x6DD0)] = 0xFF; m[m.w(0x6DCE)] = 0xFF; m.setw(0x6D84, 0)
            m[0x6D6E] = 1
            self.sound(0, 2)

    def refill(self):                                    # &09BC
        self.m[0x6DD2] = 0x88; self.m[0x6DAA] = 0

    def head(self):                                      # &0A10: only pickups (no ceiling stops a jump)
        m = self.m
        self.at(m[0x94], m[0x92], 4, 6)
        b = self.room_boxes()
        if b is not None:
            m[0x6DC4] = m[b]
            self.pickup()

    def jump(self):                                      # &06DF
        m = self.m
        m[0x6DBE] = m[0x82DC + m.w(0x6D7A)]
        m[0x94] = m[0x6DC0] - m[0x6DBE]
        m[0x6D7A] = m[0x6D7A] + 1
        if m[0x6D7A] == 0x0A:
            m[0x6D7A] = 0
        if m[0x6D7A] <= 4:
            self.head()
        m[0x6D92] = m[0x6DC2]
        self.wall()
        if not m[0x6DBC]:
            m[0x92] = m[0x92] + m[0x6DC2]

    def ladder(self):                                    # &0AE5
        m = self.m
        self.at(m[0x94] + m[0x6D9E], m[0x92], None, 6)
        return self.typed()

    def up_down(self):                                   # &0A41
        m = self.m
        if m[0x6D90]:                                    # &0B07: climbing
            m[0x94] = m[0x94] + m[0x6D9C]
            m.setw(0x6D7C, m.w(0x6D7C) + 0x92)
            if m.w(0x6D7C) == 0x124:
                m.setw(0x6D7C, 0)
            if m[0x6D9C] == 4:
                m[0x6D9E] = 0x18
            if self.ladder() is None:
                m[0x6D90] = 0; m.setw(0x6D7E, m.w(0x6DD4))
            return
        if m[0x6DBA]:
            return
        m[0x8360] = 8                                    # ladders are type 8 in part II
        if m[0x6D9C] == 4:
            m[0x6D9E] = 0x18
            if self.ladder() is None:
                return self.crouch_or_jump()
        m[0x6D90] = 0
        b = self.ladder()
        if b is not None:
            m[0x6D90] = 1
            m.setw(0x6DD4, m.w(0x6D7E)); m.setw(0x6D7C, 0); m.setw(0x6DA6, 0); m.setw(0x6D7E, 0x490)
            m[0x92] = m[b + 2]
            return
        self.crouch_or_jump()

    def crouch_or_jump(self):                            # &0AB8
        m = self.m
        if m[0x6D9C] == 4:
            m[0x6D76] = 0x0C; m[0x6DA4] = 1; m.setw(0x6DA6, 0x1B6); return
        m[0x6DC0] = m[0x94]; m[0x6DC2] = m[0x6D92]; m[0x6D7A] = 1

    def water(self):                                     # &1DAE
        m = self.m
        if m[0x6D6E] == 0:
            self.lose_life(); return None
        m[0x94] = m[0x94] + 2                            # the diving gear: down to room 21
        if m[0x94] > 0x6E:
            m[0x6D80] = 0x15; m[0x94] = 8; m[0x92] = 0x0A; m[0x6D74] = 0
            return self.enter_room()
        self.hurt()                                      # sinking costs a point a pass
        return None

    def drain(self):                                     # &1D4C
        m = self.m
        m[0x6DD2] = m[0x6DD2] + 1
        m[0x6DAA] = m[0x6DAA] - 1
        if m[0x6DD2] == 0xA7:
            self.lose_life()

    def lose_life(self):                                 # &1D87
        m = self.m
        m[0x6D70] = 1; m[0x6D66] = m[0x6D66] - 1
        self.sound(1, 6)

    def hurt(self):                                      # &1DE2 / &1DEB: one point (the +0 is in the game)
        self.m[0x6DAA] = self.m[0x6DAA] + 1

    def shield(self):                                    # &059D
        m = self.m
        m[0x6DB0] = m[0x6DB0] + 1
        if m[0x6DB2] != m[0x6DB0]:
            return
        m[0x64] = (8 * m[0x6DA4] + m[0x94] - 6) & 255; m[0x65] = m[0x92] - 1
        m.setw(0x66, (m.w(0x6D74) * 0x82 + m.w(0x6DB4)) & 0xFFFF)
        m[0x6DB0] = 0
        m[0x6D74] = m[0x6D74] + 1
        if m[0x6D74] == 3:
            m[0x6D74] = 1
            m[0x6DB6] = m[0x6DB6] + 1
            if m[0x6DB6] == 0x64:
                m[0x6DB6] = 0
                m[0x6DB2] = m[0x6DB2] + 1
                if m[0x6DB2] == 4:
                    m[0x6D74] = 0

    # ---- the player's shots ---------------------------------------------------------------------
    def aim(self):                                       # &0BB6
        m = self.m
        m[0x6DA2] = 0x44; m[0x6DD6] = 0xFC; m[0x6DD8] = 0xFE
        if m.w(0x6D7E) == 0:
            m[0x6DD8] = 6; m[0x6DA2] = 0x12; m[0x6DD6] = 4
        self.sound(0, 0)

    def fire(self):                                      # &0B57: 3 slots of 4 bytes [dx][y][x][kind]
        m = self.m
        for a in (0x8A8E, 0x8A92, 0x8A96):
            m.setw(0x7E, a)
            if m[a] == 0:
                self.aim()
                m[a] = m[0x6DD6]
                m[a + 1] = m[0x94] + m[0x6D76] - m[0x6D9A]
                m[a + 2] = m[0x92] + m[0x6DD8]
                m[a + 3] = m[0x6D98]
                return

    def heavy(self):                                     # &0458: the second weapon, 8 lines higher
        m = self.m
        self.aim()
        m[0x6D9A] = 8; m[0x6D98] = m[0x6DA2]
        self.fire()
        m[0x6D6A] = m[0x6D6A] - 1
        m[0x73A0] = 0

    def shots(self):                                     # &0C06
        m = self.m
        m[0x6DC8] = 0
        for a in (0x8A8E, 0x8A92, 0x8A96):
            m.setw(0x7E, a)
            m[0x6DDA] = m[a]
            if m[a] == 0:
                continue
            m[0x6DA2] = m[a + 3]
            m[0x64], m[0x65] = m[a + 1], m[a + 2]
            m.setw(0x6C, 5); m.setw(0x6E, 4)
            if m[0x6DA2]:                                # the heavy shot goes through the scenery
                m.setw(0x6C, 0x18)
            else:
                b = self.room_boxes()
                if b is not None:
                    self.box_hit(b, a)
                    self.crate(m.w(0x6A))
            e = self.enemies()
            if e is not None:
                m[0x6DDC] = 1
                self.enemy_hit(e, a)
            m[a + 2] = m[a + 2] + m[0x6DDA]
            if m[a + 2] > 0x3C:
                m[a] = 0

    def box_hit(self, b, a):                             # &0E98
        m = self.m
        m[0x6DF0] = m[b]
        if m[b] == 5:
            self.turret_hit()
        elif m[b] > 3:
            return
        m[a] = 0
        self.puff()

    def crate(self, b):                                  # &0D23: type 3, forty hits give the shield
        m = self.m
        if m[b] != 3:
            return
        r = self.rand()
        m[0x6DC8] = ((div(r, 0x80) + 1) * 3) & 255
        m[0x6DE0], m[0x6DE2] = m[b + 1], m[b + 2]
        m[0x64], m[0x65] = m[0x6DE0] + 7, m[0x6DE2] + 2
        self.puff()
        m[0x65] = m[0x6DE2] + 5
        self.puff()
        m[0x6DE4] = m[0x6DE4] + 1
        self.sound(0, 0)
        if m[0x6DE4] == 0x28:
            m.setw(0x6DB4, 0x58DE + 0xA6C)
            m[0x6DB0] = 0; m[0x6D74] = 1; m[0x6DB2] = 1; m[0x6DB6] = 0
            self.sound(0, 3)

    def turret_hit(self):                                # &0E2C: ten hits, 500 points
        m = self.m
        p = m.w(0x6D82)
        m[0x6DE8] = m[p + 5] + 1
        m[p + 5] = m[0x6DE8]
        if m[0x6DE8] != 0x0A:
            return
        m[p] = 0xFF; m[m.w(0x6DCE)] = 0xFF
        m[0x6DC8] = 0; m[0x6DCA] = 8
        m.setw(0x6DEA, m.w(0x6DEA) + 0x1F4)
        m[0x64], m[0x65] = m[p + 1], m[p + 2]
        m.setw(0x6D82, 0)
        m[0x6DEC] = 0x12; m[0x6DEE] = 0x19
        self.explosion()

    def enemy_hit(self, e, a):                           # &0CE8
        m = self.m
        if not m[e + 9] > 5:
            return
        m[0x6DCA] = 4
        if m[0x6DA2] == 0:
            m[a] = 0; m[0x6DC8] = 0; self.puff()
            return self.wound(e)
        m[0x6DC8] = 3; self.puff()
        return self.kill(e)

    def wound(self, e):                                  # &0DE4: an enemy takes kind + 1 hits
        m = self.m
        m[0x6DC4] = m[e]
        if m.w(0x6DAC):
            return self.boss_hit()
        m[0x6DE6] = m[e + 5]
        m[0x6DE8] = m[e + 11] + 1
        if m[0x6DE8] == m[0x6DE6] + 1:
            return self.kill(e)
        m[e + 11] = m[0x6DE8]

    def kill(self, e):                                   # &0ECC
        m = self.m
        if m.w(0x6DAC):
            return self.boss_hit()
        m.setw(0x6DEA, m.w(0x6DEA) + m[e + 5] + 1)
        m[e] = 0
        m[0x6D88] = m[0x6D88] - 1
        m[0x64], m[0x65] = m[e + 1], m[e + 2]
        m[0x6DC8] = 6                                    # &23C4
        if m[e + 5] == 2:
            m[0x6DC8] = 0
        if m[0x6DDC] == 0:
            m[0x6DC8] = 3
        self.explosion(0x0A, 0x28)
        self.sound(1, 0)

    def explosion(self, dy=None, dx=None):               # &23E9 (dy, dx given) and &23F3
        m = self.m
        if dy is not None:
            m[0x6DEC], m[0x6DEE] = dy, dx
        m[0x6E4C] = m[0x64] - 4
        m[0x6E4E] = m[0x65] - 2
        m[0xA6] = m[0x6DCA]
        m[0x72] = 1
        while True:                                      # FOR 1 TO &6DCA, tested at the end
            m[0x64] = div(self.rand(), m[0x6DEC]) + m[0x6E4C]
            m[0x65] = div(self.rand(), m[0x6DEE]) + m[0x6E4E]
            self.puff()
            if not m[0x6DDE] > 0x32:
                m[m.w(0x7A)] = 3
            m[0x72] = m[0x72] + 1
            if not m[0x72] <= m[0xA6]:
                break

    def puff(self):                                      # &0F2A: 10 slots of 4 bytes at &8ABA
        m = self.m
        for a in range(0x8ABA, 0x8AE0, 4):
            m.setw(0x7A, a)
            if m[a] == 0:
                m[a] = 1; m[a + 1] = m[0x64]; m[a + 2] = m[0x65]; m[a + 3] = (2 * m[0x6DC8]) & 255
                return
        m.setw(0x7A, 0x8AE2)                             # all taken: the pointer is left past the table

    def puffs(self):                                     # &0F8E: frames 1, 3, 5 (or 3, 5), then free
        m = self.m
        for a in range(0x8ABA, 0x8AE0, 4):
            m.setw(0x7A, a)
            if m[a] == 0:
                continue
            m[0x6DF2] = m[a + 3]
            m[0x6DF4] = m[a]
            m[0x64], m[0x65] = m[a + 1], m[a + 2]
            m[0x6DF4] = m[0x6DF4] + 2
            if m[0x6DF4] == 7:
                m[0x6DF4] = 0
            m[a] = m[0x6DF4]

    # ---- enemies --------------------------------------------------------------------------------
    def spawn(self):                                     # &102F, every fifth pass
        m = self.m
        m[0x73A0] = 1
        p = (0x3138 + m[0x311F + m.w(0x6D80)]) & 0xFFFF
        m.setw(0x6DF6, p)
        if m[0x6D88] == 4:
            return
        while True:
            m[0x6DE6] = kind = m[p + 1]
            m[0x6DF8] = m[p]
            if m[0x6DF8] == 0xFF:
                return
            m[0x6DF8] = m[0x6DF8] + 0x1A
            if m[0x6DFA]:
                m[0x6DF8] = m[0x6DF8] + 0x64
                self.special(kind)
            if not kind > 2:
                if not m[0x6DF8] < self.rand():
                    self.new_enemy(p)
            p += 4
            m.setw(0x6DF6, p)

    def special(self, kind):                             # &10CD: the boss (kind 4, room 22)
        m = self.m
        if kind != 4:
            return
        m[0x6D64] = 0x16
        m.setw(0x6DAC, 0x34D0)
        m[0x6DFC] = 1; m[0x6DFE] = 0x18; m[0x6E00] = 0x50; m[0x6E02] = 1; m[0x6E04] = 0x13; m[0x6E06] = 0
        m[ENEMIES + 9] = 0x0A
        if not m[0x6E08] > 4:                            # &110F
            m[0x6E08] = 0; m[0x6E0A] = 1; m[0x6E0C] = 1
        if 4 < m[0x6E08] <= 0x11:
            m[0x6E08] = 5; m[0x6E0C] = 1

    def new_enemy(self, p):                              # &127D, &1147, &12B7
        m = self.m
        for e in range(ENEMIES, ENEMIES + 48, 12):
            m.setw(0x78, e)
            if m[e] == 0:
                break
        else:
            return
        kind = m[0x6DE6]
        m[0x6E18] = 0; m[0x6E12] = 2
        if kind == 2:
            m[0x6E12] = 1
        m[0x6E0E] = m[p + 2]; m[0x6E10] = x = m[p + 3]
        if x > 0x3A:
            m[0x6E18] = 8
        if 0x3A < x <= 0x96:                             # from the right
            m[0x6E12] = -m[0x6E12]
        elif kind == 0:
            m[0x6E12] = 0xFE
        if m[0x6DFA]:
            m[0x6E18] = 8
        m[e + 9] = m[0x6E18]; m[e + 10] = 0; m[e + 11] = 0
        for k, v in enumerate((3, m[0x6E0E], m[0x6E10], 0, 0, kind, m[0x6E12], 0, 0xFF)):
            m[e + k] = v
        m[0x6D88] = m[0x6D88] + 1
        m[e + 3], m[e + 4] = m[0x82FE + 2 * kind], m[0x82FF + 2 * kind]

    def move_enemies(self):                              # &1343
        m = self.m
        if m.w(0x6DAC):
            return
        m[0x6E1A] = 1
        for e in range(ENEMIES, ENEMIES + 48, 12):
            m.setw(0x78, e)
            if not m[e] > 2:
                continue
            m[0x6E18] = m[e + 9]
            m[0x6E1C] = m[e + 8]
            if m[0x6E18] <= 5:                           # appearing: two puffs a pass
                m[0x6DC8] = 3
                m[0x64], m[0x65] = m[e + 1], m[e + 2]
                m[0x6DCA] = 2
                self.explosion(0x0A, 0x28)
                m[0x6E18] = m[0x6E18] + 1
                m[e + 9] = m[0x6E18]
                continue
            m[0x6E12] = m[e + 6]
            m[0x6E1E] = m[e + 7]
            m[0x6E0E] = m[e + 1]
            m[0x6E10] = m[e + 2] + m[0x6E12]
            kind = m[0x6DE6] = m[e + 5]
            if kind == 0:
                self.walker(e)
            else:
                self.flyer(e)
                m[0x6E20] = 0x12 if kind == 2 else 0
                if self.rand() <= 0x14:
                    self.enemy_fire()
            if 0x3B < m[0x6E10] <= 0xFA:                 # &1432: off the screen
                m[e] = 0; m[0x6D88] = m[0x6D88] - 1
            m[0x64], m[0x65] = m[0x6E0E], m[0x6E10]
            s = m.w(0x6E22)
            m.setw(0x66, s)
            m.setw(0x6C, m[s]); m.setw(0x6E, m[s + 1])
            self.touch_player(e)
            m[e + 1], m[e + 2] = m[0x6E0E], m[0x6E10]
            m[e + 6], m[e + 7], m[e + 8] = m[0x6E12], m[0x6E1E], m[0x6E1C]
            m[e + 9] = m[0x6E18]

    def touch_player(self, e):                           # &14D4
        m = self.m
        if self.player_box() is None:
            return
        if m[0x6E18] > 4:
            m.setw(0x6A, e)
            m[0x6DCA] = 5; m[0x6DDC] = 0
            self.hurt()
            self.kill(e)
        if m[0x6DE6] == 5 and m[0x68] != 0xFF:
            m[0x64], m[0x65] = m[0x94], m[0x92]
            m[0x6DCA] = 3; m[0x6DC8] = 3
            self.hurt()
            self.explosion(0x0A, 0x28)

    def sprite(self, base):
        m = self.m
        m.setw(0x6E22, (base) & 0xFFFF)

    def walker(self, e):                                 # &1538: kind 0 walks and falls
        m = self.m
        self.at(m[0x6E0E] + 0x28, m[0x6E10] + 4, 2, 2)
        if self.room_boxes() is None:                    # &15CC: falling
            if m[0x6E1C] == 0:
                m[0x6E1C] = 1; self.sound(2, 3)
            elif m[0x6E1C] == 0x0A:
                m[0x6E0E] = m[0x6E0E] + 6
            else:
                m[0x6E0E] = m[0x6E0E] + m[0x82E7 + m.w(0x6E1C)]
                m[0x6E1C] = m[0x6E1C] + 1
            m[0x6E1E] = 2
            self.sprite(m.w(0x6E1E) * 0xF2 + 0x58DE)
            return
        self.sprite(m.w(0x6E1E) * 0xF2 + 0x58DE)
        m[0x6E1E] = m[0x6E1E] + 1
        if m[0x6E1E] == 3:
            m[0x6E1E] = 0
        if m[0x6E1A]:
            m[0x6E24] = m[0x6E24] + 1
            m[0x6E1A] = 0
            if m[0x6E24] == 3:
                self.sound(2, 1); m[0x6E24] = 0

    def flyer(self, e):                                  # &1631: kinds 1 and 2
        m = self.m
        kind = m[0x6DE6]
        m[0x6E26] = ((kind - 1) * 4) & 255
        if m[0x6E12] > 0x78:
            m[0x6E26] = m[0x6E26] + 2
        m.setw(0x6E28, m.w(0x82F6 + m.w(0x6E26)))
        self.sprite(0xC2 * m.w(0x6E1E) + m.w(0x6E28) + 0x58DE)
        m[0x6E1E] = m[0x6E1E] + 1
        if m[0x6E1E] == kind + 1:
            m[0x6E1E] = 0
        if m[0x6E10] > 0x37:
            return
        if kind == 1:                                    # &1719: keeps above the player's head
            m[0x6E0E] = m[0x6E0E] - 2
            if not ((m[0x94] - 0x0C) & 255) < m[0x6E0E]:
                m[0x6E0E] = m[0x6E0E] + 4
        else:
            m[0x6E2A] = (3 * m[0x6E12]) & 255
            self.at(m[0x6E0E] + 0x20, m[0x6E10] + 3 + m[0x6E2A], 2, 2)
            if self.room_boxes() is None:                # no floor ahead: back, and turn
                m[0x6E10] = m[0x6E10] - m[0x6E12]
                m[0x6E12] = -m[0x6E12]
        if m[0x6DDE] > 0xF0:
            m[0x6E12] = -m[0x6E12]

    def enemy_fire(self):                                # &173A: 3 slots of 4 bytes at &8AAE
        m = self.m
        for a in (0x8AAE, 0x8AB2, 0x8AB6):
            m.setw(0x7E, a)
            if m[a] != 0:
                continue
            r = self.rand()
            m[a] = ((div(r, 0x80) + 2) * m[0x6E12]) & 255
            m[a + 1] = m[0x6E0E] + 9
            m[a + 2] = m[0x82FF + 2 * m.w(0x6DE6)] + m[0x6E10]
            m[a + 3] = m[0x6E20]
            if m[0x6E12] > 0xF0:
                m[a + 2] = m[0x6E10]
            self.sound(2, 1)
            return

    def enemy_shots(self):                               # &17E2
        m = self.m
        m[0x6DC8] = 3
        for a in (0x8AAE, 0x8AB2, 0x8AB6):
            m.setw(0x7E, a)
            m[0x6E2C] = m[a]
            if m[a] == 0:
                continue
            m[0x64], m[0x65] = m[a + 1], m[a + 2]
            self.shot_hits_player(a)
            m[0x6E2E] = m[a + 2] + m[0x6E2C]
            m[a + 2] = m[0x6E2E]
            if m[0x6E2E] > 0x3C:
                m[a] = 0

    def shot_hits_player(self, a):                       # &1885: 8 x 3
        m = self.m
        m.setw(0x6C, 8); m.setw(0x6E, 3)
        if self.player_box() is None:
            return
        self.puff()
        m[a] = 0
        self.hurt()
        self.sound(1, 0)
        if m.w(0x6DAC):
            self.hurt()

    # ---- objects --------------------------------------------------------------------------------
    def turret(self):                                    # &261F
        m = self.m
        p = m.w(0x6D82)
        m[0x64], m[0x65] = m[p + 1], m[p + 2]
        self.bullets()
        if self.rand() <= 0x46:
            m[0x6E44] = m[p + 2] + 2
            m[0x6E42] = m[p + 1]
            self.aimed()

    def aimed(self):                                     # &269A: 3 slots of 5 bytes at &8A9E
        m = self.m
        for a in (0x8A9E, 0x8AA3, 0x8AA8):
            m.setw(0x6E, a)
            if m[a] != 0:
                continue
            px, py = m[0x92], m[0x94]
            m[0x6E5A] = px + 3; m[0x6E5C] = py + 0x10
            if py > 0x70: m[0x6E5C] = 0
            if px > 0x64: m[0x6E5A] = 0
            m[0x6E5E] = m[0x6E5A] - m[0x6E44]
            m[0x6E60] = m[0x6E5C] - m[0x6E42]
            m[0x6E62] = 1
            if m[0x6E5A] < m[0x6E44]:
                m[0x6E5E] = m[0x6E44] - m[0x6E5A]; m[0x6E62] = 0xFE
            m[0x6E64] = 1
            if m[0x6E5C] < m[0x6E42]:
                m[0x6E60] = m[0x6E42] - m[0x6E5C]; m[0x6E64] = 0xFE
            self.rand()
            m[0x6E66] = div(m[0x6E60], m[0x6E5E])
            m[0x6E68] = 1
            if m[0x6E66] <= 3:
                m[0x6E66] = (m[0x6E66] * 2) & 255; m[0x6E68] = 2
            if m[0x6E66] > 5:
                m[0x6E66] = 5; m[0x6E68] = 1
                if m.w(0x6DAC) == 0:
                    m[0x6E68] = div(m[0x6DDE], 0x80)
            m[0x6E66] = div(m[0x6DDE], 0x64) + m[0x6E66]
            for k, v in enumerate((m[0x6E04], m[0x6E42], m[0x6E44], m[0x6E66] * m[0x6E64], m[0x6E68] * m[0x6E62])):
                m[a + k] = v
            self.sound(1, 0) if m.w(0x6DAC) else self.sound(2, 0)
            return

    def bullets(self):                                   # &2826
        m = self.m
        for a in (0x8A9E, 0x8AA3, 0x8AA8):
            m.setw(0x7E, a)
            m[0x6E6A] = m[a]
            if m[a] == 0:
                continue
            m[0x6E42], m[0x6E44] = m[a + 1], m[a + 2]
            m[0x64], m[0x65] = m[0x6E42], m[0x6E44]
            self.shot_hits_player(a)
            m[0x6E42] = m[0x6E42] + m[a + 3]
            m[0x6E44] = m[0x6E44] + m[a + 4]
            if m[0x6E44] > 0x3C: m[a] = 0
            if m[0x6E42] > 0x70: m[a] = 0
            m[a + 1], m[a + 2] = m[0x6E42], m[0x6E44]

    def lift(self):                                      # &2468: carries the player between rooms
        m = self.m
        p = m.w(0x6E16)
        m[0x6E50] = m[p + 5]
        m[0x6E52] = m[p + 1]
        d = m.w(0x6DCE)
        for k in range(5):
            m[d + k] = m[p + k]
        m[0x64], m[0x65] = (m[0x6E52] - 0x20) & 255, m[p + 2] + 1
        if m[0x6E50]:
            m[0x6E50] = m[0x6E50] + 1
            if m[0x6E50] <= 0x28:                        # waiting at a stop
                m[p + 5] = m[0x6E50]
                return None
        m[0x6E50] = 0
        m[0x6E54] = m[p + 6]
        m[0x6E52] = m[0x6E52] + m[0x6E54]
        m[0x6E56] = m[p + 7]
        m[0x6E58] = m[(p + m.w(0x6E56)) & 0xFFFF]
        if m[0x6E52] == m[0x6E58]:
            m[0x6E50] = 1
            m[0x6E56] = m[0x6E56] + 1
            if m[0x6E56] == 0x0B:
                m[0x6E54] = -m[0x6E54]
            else:
                if m[0x6E56] == 0x09:
                    m[0x6E54] = 0xFE
                if m[0x6E56] == 0x0C:
                    m[0x6E56] = 8
        m[p + 7] = m[0x6E56]; m[p + 6] = m[0x6E54]; m[p + 1] = m[0x6E52]
        if m[0x6E52] == 0xFE and m[0x6DA8]:
            m[0x94] = 0x58; m[0x6D80] = m[p + 12]
            return self.enter_room()
        if m[0x6E52] == 0x80 and m[0x6DA8]:
            m[0x94] = 0xF4; m[0x6D80] = m[p + 12]
            return self.enter_room()
        m[p + 5] = m[0x6E50]
        return None

    # ---- the boss -------------------------------------------------------------------------------
    def boss(self):                                      # &1E38
        m = self.m
        m[0x6DC8] = 3
        m[0x6DFE] = m[0x6DFE] + 1
        m[0x6E02] = -m[0x6E02]
        if m[0x6E02] == 1:
            m[0x6DFE] = m[0x6DFE] - 2
        if m[0x6E0A]:                                    # &2306: the arms
            m[0x64], m[0x65] = m[0x6DFE] - 0x0B, m[0x6E00] - 4
            m[0x64], m[0x65] = m[0x6DFE] - 0x0D, m[0x6E00] + 4
            m[0x6E0A] = m[0x6E0A] + 1
            if m[0x6E0A] == 3:
                m[0x6E0A] = 1
        if m[0x6E0C]:                                    # &22A0
            if m[0x6E0A]:
                m[0x6E0C] = 2
            m[0x64], m[0x65] = m[0x6DFE] + 0x0F, m[0x6E00]
            m[0x6E0C] = m[0x6E0C] + 1
            if m[0x6E0C] == 4:
                m[0x6E0C] = 1
            for k, v in enumerate((8, m[0x6DFE], m[0x6E00], 0x3F, 8)):
                m[ENEMIES + k] = v
        self.bullets()
        if m[0x6DFC]:                                    # &2215
            m[0x64], m[0x65] = m[0x6DFE], m[0x6E00]
            if m[0x6E0C] == 0:
                for k, v in enumerate((8, m[0x6DFE], m[0x6E00], 0x10, 5)):
                    m[ENEMIES + k] = v
            m[0x6DFC] = 1
        s = m[0x6E08]
        if m[0x6E0C] == 0:                               # &225A: the legs
            m[0x64], m[0x65] = m[0x6DFE] + 0x10, m[0x6E00] + 2
            m[0x6E4A] = m[0x6E4A] + 1
            if m[0x6E4A] == 2:
                m[0x6E4A] = 0
        elif m[0x6E0A] == 0:
            self.b2084()
            self.b1F55()
        else:
            if m[0x6E08] == 0:
                m[0x6E00] = m[0x6E00] - 1
                if m[0x6E00] == 0x2A:
                    m[0x6E08] = 1
            if m[0x6E08] == 1:
                m[0x6E06] = m[0x6E06] + 1
                if m[0x6E06] == 0x1E:
                    m[0x6E08] = 2
            if m[0x6E08] == 2:
                self.b2046()
            if m[0x6E08] == 3:
                m[0x6E00] = m[0x6E00] + 2
                if m[0x6E00] > 0x28:
                    m[0x6E08] = 4
            if m[0x6E08] == 4:
                m[0x6DFE] = m[0x6DFE] - 2
                if m[0x6DFE] <= 0x18:
                    m[0x6E08] = 2
                    if m[0x6E34]:
                        m[0x6E0A] = 0; m[0x6E08] = 5; m[0x6E36] = 0x0A; m[0x6E38] = 0x14; m[0x6E3A] = 0xF0
                        m[0x6E3C] = 1
            self.b1F55()
        if m[0x6E08] == 0x12:
            self.b20F0(); self.b210F(); self.b214F()
        if m[0x6E08] == 0x13:
            self.b2131(); self.b214F()
        if m[0x6E08] > 0x13:
            self.b216E()
        if m[0x6E3C]:                                    # explosions on its body
            m[0x64] = m[0x6DFE] + m[0x6E3A]
            m[0x6DEC] = m[0x6E36]; m[0x6DEE] = m[0x6E38]
            m[0x6DCA] = 8; m[0x6DC8] = 3
            self.explosion()
            m[0x6E3C] = m[0x6E3C] + 1
            if m[0x6E3C] == 7:
                m[0x6E3C] = 0
                if m[0x6E3E]:
                    m[0x6E40] = m[0x6E40] + 1
                    m[0x6E3C] = 1
                    if m[0x6E40] == 7:
                        self.sound(2, 3)
                        return 'end'                     # &1CB3: the end of the game
        if m[0x6E3E] == 0:
            if self.rand() <= 0x28:
                m[0x6DFC] = 0x53
                m[0x6E42] = m[0x6DFE] + 0x0A
                m[0x6E44] = m[0x6E00]
                self.aimed()
        return None

    def b1F55(self):
        m = self.m
        if m[0x6E08] == 5:
            self.b2046()
        if m[0x6E08] > 5:
            self.b20AD()

    def b2046(self):
        m = self.m
        m[0x6E00] = m[0x6E00] - 2
        if m[0x6E00] < ((div(m[0x6DDE], 0x23) + m[0x92] + 2) & 255):   # the player within reach
            m[0x6E08] = m[0x6E08] + 1
        if m[0x6DFE] <= 0x28:
            m[0x6DFE] = m[0x6DFE] + 3

    def b2084(self):
        m = self.m
        if m[0x6DFE] <= 0x2A:
            m[0x6DFE] = m[0x6DFE] + 2; m[0x6E0C] = 3; return
        if m[0x6E08] <= 4:
            m[0x6E08] = 5

    def b20AD(self):
        m = self.m
        m[0x6DFE] = m[0x6DFE] + m[(0x82E7 + m.w(0x6E08) - 6) & 0xFFFF]
        m[0x6E00] = m[0x6E00] + 3
        m[0x6E0C] = 2
        m[0x6E08] = m[0x6E08] + 1
        if m[0x6E08] == 0x10:
            m[0x6DFE] = 0x2C; m[0x6E08] = 5

    def b20F0(self):
        m = self.m
        if m[0x94] < m[0x6DFE]:
            m[0x6DFE] = m[0x94] + 2
        else:
            m[0x6DFE] = m[0x6DFE] + 3

    def b210F(self):
        m = self.m
        if not ((m[0x92] + 0x0A) & 255) < m[0x6E00]:
            m[0x6E00] = m[0x92] + 0x0A
        else:
            m[0x6E00] = m[0x6E00] - 2

    def b2131(self):
        m = self.m
        if m[0x6E00] > 0x32:
            return
        m[0x6E00] = m[0x6E00] + 2; m[0x6DFE] = m[0x6DFE] - 2

    def b214F(self):
        m = self.m
        if self.rand() <= 0x14:
            m[0x6E08] = div(self.rand(), 0x56) + 0x12

    def b216E(self):
        m = self.m
        m[0x6DFE] = m[0x6DFE] + m[(0x82E7 + m.w(0x6E08) - 0x14) & 0xFFFF]
        m[0x6E00] = m[0x6E00] + 1
        m[0x6E08] = m[0x6E08] + 1
        if m[0x6E08] == 0x1F:
            m[0x6E08] = 0x12

    def boss_hit(self):                                  # &21A7: 100 hits in three stages
        m = self.m
        m[0x6E46] = m[0x6E46] + 1
        if m[0x6E46] == 0x1E:
            m[0x6E34] = 1
        if m[0x6E46] == 0x3C:
            m[0x6E0C] = 0; m[0x6E08] = 0x12; m[0x6E36] = 3; m[0x6E38] = 0x23; m[0x6E3A] = 8; m[0x6E3C] = 1
        if m[0x6E46] == 0x64:
            m[0x6E3E] = 1; m[0x6E36] = 0x14; m[0x6E38] = 0x28; m[0x6E3A] = 0; m[0x6E3C] = 1
        m.setw(0x6E48, m.w(0x6E48) + 0x64)

    # ---- rooms ----------------------------------------------------------------------------------
    def build_room(self):                                # &28EF
        m = self.m
        written = []
        build(m.m, 2, m[0x6D80], written)
        a = BOXES
        for b, kept in written:
            for k in range(5):
                m[a + k] = b[k]
            if kept:
                a += 5
        m[a] = 0xFF
        m.setw(0x6DCE, a)

    def enter_room(self):                                # &02E0
        m = self.m
        self.clear(0x8A8E, 0x5A)
        m.setw(0x6D82, 0); m.setw(0x6D84, 0); m[0x6D86] = 0; m[0x6D88] = 0; m[0x6D8A] = 0
        self.build_room()
        self.enemies_of_room()
        m[0x6D8C] = m[0x6D8E]
        self.objects()
        if m[0x6D80] == 5:
            m[0x6D64] = 5                                # a checkpoint
        if m[0x6D80] == 0x16:
            m[0x92] = 0
        return 'play'

    def enemies_of_room(self):                           # &1CD5
        m = self.m
        if m[0x6D80] == m[0x6D8C]:
            for a in range(ENEMIES, ENEMIES + 0x30):
                m[a], m[a - 0x32] = m[a - 0x32], m[a]
            return
        for k in range(0x32):
            m[0x8A2A + k] = m[ENEMIES + k]
        self.clear(ENEMIES, 0x32)
        m[0x6DFA] = 1
        self.spawn()
        m[0x6DFA] = 0

    def objects(self):                                   # &119D: the room's one object
        m = self.m
        p = (0x3070 + m[0x2FB2 + m.w(0x6D80)]) & 0xFFFF
        m.setw(0x6DD0, p)
        t = m[0x6E14] = m[p]
        if t == 0xFF:
            return
        d = m.w(0x6DCE)
        if t == 2:                                       # a lift
            m[0x6D86] = 1; m.setw(0x6E16, p)
            m[d + 5] = 0xFF
            if m[0x6DA8]:                                # arriving on it: it starts again
                m[p + 7] = m[p + 13]; m[p + 1] = m[p + 14]; m[p + 6] = m[p + 15]; m[p + 5] = 0
        if t > 5:                                        # a pickup (6 or 7)
            for k in range(5):
                m[d + k] = m[p + k]
            m[d + 5] = 0xFF
            m.setw(0x6D84, p)
        if t == 5:                                       # a turret
            for k in range(5):
                m[d + k] = m[p + k]
            m[d + 5] = 0xFF
            m.setw(0x6D82, p); m[0x6E04] = 1

    # ---- losing a life --------------------------------------------------------------------------
    def dying(self):                                     # &1DF5: 29 passes
        m = self.m
        m[0x6DC8] = 3
        m[0x6D70] = m[0x6D70] + 1
        if m[0x6D70] == 0x1E:
            return self.restart()
        m[0x6DEC] = 0x0F; m[0x6DEE] = 0x28
        m[0x6DCA] = div(m[0x6D70], 3)
        m[0x64], m[0x65] = m[0x94], m[0x92]
        self.explosion()
        return self.rest(drain=False)

    def restart(self):                                   # &0238
        m = self.m
        if m[0x6D6C]:
            return 'end'
        if m[0x6D66] == 0:
            return 'over'
        m[0x73A0] = 0
        self.refill()
        for a in (0x6D6E, 0x6D70, 0x6D72, 0x6D74, 0x6D7A):
            m[a] = 0
        m[0x6D76] = 4; m[0x6D78] = 6
        m.setw(0x6D7C, 0); m.setw(0x6D7E, 0)
        m[0x6D80] = m[0x6D64]
        m[0x92] = 0x0E; m[0x94] = 0x50
        self.clear(0x8A2A, 0x64)
        self.build_room()
        return self.enter_room()


# ---- comparison with the game --------------------------------------------------------------------
REGIONS = [(0x0092, 1, 'player x'), (0x0094, 1, 'player y'), (0x6D60, 0x130, 'variables'),
           (0x89D6, 0x112, 'boxes, enemies and shots'), (0x2FB2, 0x200, 'objects'), (0x8360, 1, 'ladder type')]
SKIP = set()            # drawing and sound variables
for a, n in ((0x6DCC, 1), (0x6E22, 2), (0x6E6C, 0x1C), (0x6E28, 0), (0x8AE8, 0)):
    SKIP.update(range(a, a + n))


def diff(a, b):
    out = []
    for start, n, name in REGIONS:
        d = [(hex(x), a[x], b[x]) for x in range(start, start + n) if x not in SKIP and a[x] != b[x]]
        if d:
            out.append((name, d[:8]))
    return out


def check(path, verbose=6):
    tr = pickle.load(open(path, 'rb'))
    rams = [zlib.decompress(p['ram']) for p in tr]
    ok = bad = 0
    for i in range(len(tr) - 1):
        s = Sim2(rams[i], [list(d) for d in tr[i]['draws']])
        r = s.step(tr[i]['keys'])
        if tr[i].get('menu'):
            want = 'end' if tr[i]['end'] else 'over'
            d = [] if r == want else [('outcome', r, want)]
        else:
            d = diff(s.m.m, rams[i + 1])
        if s.draws:
            d.append(('draws left', len(s.draws)))
        if d:
            bad += 1
            if bad <= verbose: print(path, 'pass', i, tr[i]['keys'], d)
        else:
            ok += 1
    print('%s: %d passes predicted exactly from the game\'s memory, %d differ' % (path, ok, bad))
    s = Sim2(rams[0], [list(d) for p in tr for d in p['draws']])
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
    return ok, bad


if __name__ == '__main__':
    for path in sys.argv[1:]:
        check(path)
