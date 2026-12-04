# Enemies (part I)

Read in the decompiled code (`decompile/idioms.py`), modelled in `tools/enemy_model.py`, and checked
routine by routine against the game. `tools/routine_trace.py` records the memory at the entry and at the
exit of each routine, together with every draw of the random generator, while a scripted game runs on the
emulator. Given the memory at entry, the model must produce the memory at exit.

## Verification

| Routine | Role | Passes checked |
|---|---|---|
| &169E | the enemies' move: flyers, walkers, the boss's parts | 2,039 |
| &12A0 | new enemies, and the set-up of the guardian and the boss | 2,049 |
| &1B41 | the enemies' shots | 2,039 |
| &21E8 | the guardian of room 10, with its aimed bullets | 641 |
| &22E4 | a hit on the guardian | 63 |
| &2178 | a hit on a boss part | 60 |
| **total** | | **6,891, 0 different** |

The compared regions are the enemy table, the enemy shots, the aimed bullets, the explosions, the score, the
enemy count, the pending damage, the room's boxes and the guardian's variables. For &12A0 the spawn
variables are also compared.

The traces cover nine runs: rooms 3, 6, 9, 14 and 17 (ordinary enemies), and room 10 three times (the
guardian standing, hit 23 times, and killed). They also cover room 18 twice: the boss killed, and the boss
left alone until the player died. Two of these runs set &7286 so that the player could not be hurt (see
the shield, below).

Draws of the random generator are taken from the recording and are not recomputed. The seed is also
advanced by the frame interrupt (&7546), so the generator cannot be replayed from the routine alone. The
formula itself, seed = seed × 41 mod 2^15 with the low byte returned (&76B7), holds for all 4,257 draws.

## The enemy table

&8032 holds 4 entries of 12 bytes:

    [type][y][x][h][w][kind][dx][anim][mode][state][hits][-]

| Type | What |
|---|---|
| 0 | free |
| 2 | the guardian: skipped by &169E, moved by &21E8 |
| 3 | an ordinary enemy |
| 5 | a part of the boss |

| Kind | What | Value (score + kind + 1) |
|---|---|---|
| 0 | flyer that follows the player's height | 1 |
| 1 | flyer that crosses the screen | 2 |
| 2 | walker | 3 |
| 4 | the guardian (room 10) | 5, plus 1,000 |
| 5 | the boss (room 18), three parts | 750 per part |

The enemy count is kept at &729E.

## Spawning (&12A0)

Each room has a spawn list: an offset at &6E60 + room into &6F74. Each entry is [chance][kind], and a
walker's entry adds its [y][x]. Every pass, &12A0 first prints the score. If 4 enemies are already out, it
stops there; otherwise it walks the list. For each flyer or walker it draws a random number and spawns the
enemy if the chance is greater than or equal to the draw, so the probability is (chance + 1) / 256 per
pass. A spawn takes the first free entry of the four; if there is none, nothing happens.

The count is tested once, before the list, not before each spawn. A list can therefore try more spawns than
there are free entries, and the extra ones find no room.

| Room | List (chance, kind, place) |
|---|---|
| 0-4 | 20 flyer 0 |
| 5 | 10 flyer 1; 7 walker (80, 20); 12 walker (80, 42) |
| 6 | 5 flyer 1; 10 walker (80, 18); 10 walker (80, 38); 3 walker (40, 36) |
| 7 | 10 walker (0, 50); 10 walker (40, 18); 3 walker (40, 44) |
| 8 | 12 walker (0, 20); 12 walker (40, 44); 5 walker (80, 40) |
| 9 | 15 walker (40, 30); 20 walker (40, 14); 10 flyer 1 |
| 10 | the guardian |
| 11 | 10 walker (80, 18); 10 flyer 1 |
| 12 | 5 walker (80, 24); 10 flyer 1 |
| 13 | 15 walker (80, 30); 15 walker (8, 44) |
| 14 | 10 walker (80, 30); 10 walker (48, 16); 10 walker (8, 26) |
| 15 | 15 walker (16, 40); 15 walker (64, 46) |
| 16 | 15 walker (32, 44); 15 walker (64, 36) |
| 17 | 20 walker (32, 16); 20 walker (32, 32); 10 flyer 1 |
| 18 | the boss (two entries, each sets it up again) |
| 19 | nothing |

With 20, the most common chance, an entry spawns with a probability of 21/256 = 8.2 % per pass. The
emulator runs the main loop about 11 times a second, which gives about one enemy a second until the four
entries are full.

**Entering a room** (&1F14 calls &12A0 with &730E = 1). Each chance is raised by 100: 20 becomes 120, a
probability of 47 %. A walker starts ready (state 4) rather than appearing, and a flyer is placed on the
screen at a random x from 10 to 46 instead of at an edge. Only the low byte of the raised chance is
compared, so a chance above 155 would wrap round and become smaller. No list has one: the highest chance
is 20.

**A new flyer** (&15FE):
- It costs one draw that is not used.
- It enters from the left (x &FA, dx = kind + 1) or, if a second draw is ≤ &80 (129 in 256), from the
  right (x &38, dx = -(kind + 1)). Kind 0 moves 1 byte a pass and kind 1 moves 2.
- Its height is (draw / 23) × 8: one of 12 levels, from 0 to 88.

**A new walker** stands at its place in the list with dx = -1. It appears over 4 passes (states 0 to 3)
before it moves, unless the room was just entered.

## Moving (&169E)

**Flyers** (&187D):
- Kind 0 climbs or drops 2 lines a pass toward the player's height minus 8.
- Kind 1 flies straight. Each pass it may decide to turn, on a draw ≤ 3 (4 in 256).
- Kind 0 decides to turn once it has passed the player by 12 bytes.
- When it turns, it fires one shot and plays a turning animation of 3 frames (table &8278). Its direction
  is reversed during that animation.
- A flyer turns only once (state 4 becomes 5), so after turning it leaves the screen.
- Any enemy whose x goes past &3A (and is not above &FA) is removed.

**Walkers** (&199B):
- They fire on a draw ≤ &1E, 31 in 256 per pass (12 %).
- They walk one byte a pass toward the player, or away from him when their mode is 1.
- They test a wall ahead (a box of type 1 or 2, 24 lines high) and the floor ahead (28 lines down). If
  either test fails, they step back.
- The mode is negated when the pass's last draw is above &F0. The mode starts at &FF, and negated it
  becomes 1, so about one pass in 17 a walker turns away from the player, or back.
- They do not walk when x ≤ 4.

**Touching the player.** An enemy's sprite size is tested against the player's box (&80AF). A ready enemy
(state > 3) that touches the player dies (score + kind + 1, an explosion) and costs him 3 energy points
(&1F81). An appearing walker does not touch.

## Shots

**Enemy shots** (&1AA9 fires, &1B41 flies): 3 slots of 4 bytes at &80C3, [dx][y][x][sprite]. The loop
bound &80C3 + 8 + 1 lets a third slot through, at &80CB, and the traces show it in use.
- A shot starts at y + 9 and moves 2 × dx bytes a pass: 2 for a walker, 2 or 4 for a flyer.
- A shot going left starts at the enemy's x; a shot going right starts at x + the enemy's width.
- If it touches the player (an 8 × 3 box), it costs 1 energy point and is removed. It is moved once more
  anyway.
- Past x &3C it is removed.

**Aimed bullets** (&25C4 fires, &273C flies): fired by the guardian and the boss.
- There are 3 slots of 5 bytes at &8ACC, [1][y][x][dy][dx], aimed at the player's middle.
- The shallow axis moves 1 or 2 bytes a pass (2 when the slope is steep, 0 or 1 at random when it is very
  steep).
- The steep axis moves its slope doubled when the slope is ≤ 3, otherwise at most 5, plus a random 0-2.
- A divisor of 0 (the player straight above or below) gives a slope of 255, which is then held to 5.
- A bullet hit costs 1 energy point, as a shot does.

**Explosions** (&23F3, &0E97): 10 slots of 4 bytes at &8A7A.
- An explosion of n puffs places each one at a random offset from 4 lines above and 2 bytes left of its
  centre: draw / 30 lines (0-8) and draw / 40 bytes (0-6). The guardian's death and the boss use other
  divisors. A boss part's explosion keeps the horizontal divisor of the last explosion; if that is still
  0, the game's division (&7820) returns 255 and every puff lands one byte to the left
  (`SIMULATOR.md`).
- A puff whose second draw is ≤ &32 takes another look (value 2).
- When all 10 slots are taken, &0E97 leaves its pointer past the table and the 2 is written at &8AA2.
  This is a bug, and it is kept in the model.

## Energy

Damage is queued in &72BE and drained one point a pass (&1F37), which moves the energy bar &72D8 by one.
The bar starts at &88 (&08E8, also run by a type 9 pickup), and the player loses a life when it reaches
&A7: 31 points.

| Hit | Cost |
|---|---|
| a contact with an enemy | 3 |
| a contact with the guardian or the boss | 3 per pass of contact |
| a shot or a bullet | 1 |

&7286 cancels all damage. It is the **shield** given by the box of type &0B, which explains the
"unknown animation" in `PLAYER.md`. Its timer (&05D9) is in the simulator (`SIMULATOR.md`): the shield
sprite flickers at intervals of 1, then 2, then 3 passes, 14 times each, so it lasts 84 passes, about 7.6 s.

## The guardian (room 10)

Set up by &139D when the room is entered, unless &7278 says it is already dead.

**Set-up.** The player is moved to x = 0, and two wall boxes close the room at x = -2 and x = &3E: no way
out. The guardian is an entry of type 2, 72 × 13. It stands at (36, 45) from the spawn list; its own
variables are y &731C, x &731A, jump step &731E and hits &7320.

**Each pass** (&21E8):
- It moves the aimed bullets and fires one on a draw ≤ &50 (81 in 256, 32 %).
- It jumps on a draw ≤ &28 (41 in 256) when not already jumping. The jump lasts 9 passes along the table
  &8300 (-7, -6, -5, -2, 0, 2, 5, 6, 7 lines), sideways by a random 0-3 bytes a pass (draw / 85), toward
  the middle of the room.
- Its contact box is 56 × 12, 24 lines below its top.

**Hits** (&22E4). Any shot or grenade blast counts. At the 40th hit:
- the player scores 1,000 + 5;
- both walls go;
- &7278 = 1, so it never comes back;
- 15 passes of 4-puff explosions follow.

In the traces it took 40 hits in 200 shots fired at a rate of one every two passes, about 36 s of play.

## The boss (room 18)

Set up by &139D. The walls are the same as for the guardian, and the count is set to 4 so that nothing
else spawns. The boss is three parts of type 5, 48 × 8, all at y 60:

| Part | Starts at x | Jump phase (mode) |
|---|---|---|
| 1 | 58 | 0 |
| 2 | 135 | 2 |
| 3 | 100 | 4 |

The part at x 135 starts off the screen. The boss parts are never removed for leaving it.

**Each pass** (&205E):
- A part walks left one byte a pass (state 0).
- It jumps when the player is within reach: the player's x + a random 0-11 ≥ its x.
- The jump goes up along &8300 for 4 passes (state 1), then the part comes down moving right 2 bytes a
  pass (state 2), and goes back to walking at step 9.
- Each part fires an aimed bullet on a draw ≤ &50 (32 % per pass and per part). The bullets move once per
  pass, not once per part (&7328).
- Touching a part costs 3 energy points for each pass of contact; the part is not hurt.

**Hits** (&2178).
- A part dies at its 20th hit (byte 10 of its entry): 750 points and a 10-puff explosion.
- The count is not decreased, so no ordinary enemy comes in afterwards.
- When the last part (&727C, set to 3 at &0236) dies, the first wall box gets type 0. That box is the one
  at x &3E, so the right side of the room opens.

## Not modelled

- Sounds and drawing.
- The score print in &12A0.
- The guardian's sprite pointers (&83B7, &83C4).
