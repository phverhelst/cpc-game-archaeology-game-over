# Part II

Part II is compiled from the same source as part I, but it is another level with its own rules. Its logic
layer runs from &0160 to &2C7D and holds 2,914 decompiled statements, against 3,060 in part I. 1,817 of
them are found in both parts in the same order: 62 % of part II. All the variables moved: part II keeps
them at &6D60-&6E8F instead of &7274-&73A0.

`tools/sim2.py` simulates part II in the same way that `tools/sim.py` simulates part I
(`SIMULATOR.md`). It covers the main loop (&0331) and every routine that loop calls, except drawing and
sound, on the game's own variables.

## Verification

The simulator was checked against the 47 part II traces of `tools/traces.py` (`tools/pass_trace.py`: an
output named p2... traces part II), 12,441 passes in all. The method is the same as for part I:

- **Each pass:** start from the game's memory at the top of pass n and predict the memory at the top of
  pass n + 1.
- **The whole run:** start from the first pass only and chain the simulator's own passes to the end.

Every pass is predicted exactly, and every whole run follows the game to its end. The traces start in each
of the 23 rooms. They cover:
- ladders, jumps and crouching;
- both weapons;
- the lift, including a ride to another room (room 5 to room 17);
- drowning, and diving to room 21 with the diving gear;
- mines, the barrier and the thrower;
- the energy capsule;
- the crate (60 hits, the shield at the 40th);
- the turrets, one destroyed;
- the boss;
- deaths, restarts at the checkpoints, and a game over.

Most part II traces start in another room and set the lives to 9 and the energy to &88, so that the
trace stays in its room; some also hand over an item. The three boss traces also set the boss's hit
counter to 28, 58 and 98, so that each one crosses a threshold within 300 passes; the last of them
reaches the end of the game.

## What differs from part I

**Variables.** Two examples: the room moved from &7294 to &6D80, and the energy from &72D8 to &6DD2.
The tables moved too:

| Table | Part II address |
|---|---|
| boxes | &89D6, end pointer &6DCE |
| player's box | &8A20 |
| enemies | &8A5C, saved at &8A2A |
| player's shots | &8A8E |
| aimed bullets | &8A9E |
| enemy shots | &8AAE |
| explosions | &8ABA |

**The second weapon.** The key that throws a grenade in part I ("SHOOT 2") fires a heavy shot in part II:
- the player starts with 25 heavy shots, and an ammunition box (type 6) adds 5;
- a heavy shot leaves 8 lines higher;
- it goes through the scenery and is 24 lines high (an ordinary shot is 5);
- it kills any ready enemy at once.

An ordinary shot only wounds: an enemy needs kind + 1 hits, so 1, 2 or 3 (&0DE4). There is no grenade.
Sprites 30 and 31 (2 × 24), which `GRAPHICS.md` first read as a boomerang, are the heavy shot going right
and left.

**Enemies** (&102F, &1343):
- New enemies are tried only every fifth pass.
- The chance is (value + 26) / 256, raised by 100 when a room is entered.
- An enemy takes 6 passes to appear, with a two-puff explosion each pass.

| Kind | What it does |
|---|---|
| 0 | walks, and falls along a table when the floor ends |
| 1 | flies and keeps above the player's head |
| 2 | walks on platforms and turns at their edges |

Kinds 1 and 2 fire on a draw ≤ &14 (21 in 256 per pass), at 2 or 3 bytes a pass.

**Damage.**
- Every hit costs 1 point, a contact included. The contact routine adds 0, then 1 (&1DE2); part I's adds
  2, then 1.
- In the boss room, a shot costs 2.
- Sinking with the diving gear costs 1 point a pass.

**Room objects** (&119D). Only the first object of a room's list is read.

| Object | What it is |
|---|---|
| type 2 | a lift (rooms 5, 7, 9, 11, 13, 17) |
| type 5 | a turret (rooms 15, 19, 21) |
| type 6 | ammunition (rooms 0, 8, 10) |
| type 7 | the diving gear (room 16) |

**Box types.**

| Type | What it is |
|---|---|
| 3 | the crate in room 12 |
| 4 | energy |
| 8 | a ladder (&8360 selects the type that &8336 tests) |
| 9 | a mine |
| &0A | a barrier |
| &0B | a thrower |

**The lift** (&2468) moves along its list of stops and waits 40 passes at each stop. When it leaves the
top or the bottom of the screen with the player on it, the player goes to the room named in its entry.

**Water** (&1DAE). Below line &54, the player drowns, unless he holds the diving gear. With the gear, he
sinks into room 21.

**The diving gear** is also the shield. It is the only way through the barrier, and losing a life takes it
away.

**Mines.** A mine explodes, throws the player back, and costs a life.

**The thrower** (type &0B) makes the player jump back to the left when he is past byte &33.

**The crate** (room 12) gives the shield at its 40th hit.

**A turret** fires aimed bullets on a draw ≤ &46 (71 in 256 per pass). Ten hits destroy it: 500 points.
It is then gone for the rest of the game, because &FF is written over its object entry.

**Checkpoints.** After a lost life, the game starts again in room 0, then in room 5 once it is reached, and
in room 22 once the boss has been met.

## The boss (room 22)

Entering room 22 starts the boss (&10CD). The room's spawn list holds it as kind 4. It is drawn in three
pieces and keeps its hit box in the first entry of the enemy table.

It takes 100 hits, counted at &6E46 (&21A7). The code changes the boss at three thresholds:
- **30 hits:** &6E34 is set. The next time the boss climbs back to the top, its arms (&6E0A) stop and it
  moves on to its next pattern, with explosions on its body.
- **60 hits:** its upper part goes (&6E0C = 0). The legs then chase the player (states &12-&1E, with
  random hops), and the explosions move to its lower part.
- **100 hits:** it explodes. Seven rounds of seven explosions later, the game ends.

Each hit also adds 100 to &6E48, a counter that the screen never shows. While the boss lives, no other
enemy moves.

**The end of the game is "GAME OVER".** &1CB3 prints it, waits for a key, and returns to the menu, exactly
as when the lives run out. There is no victory screen.

The test for the access-code screen (&0238, &6D6C) is still in part II, with the Spanish string "CLAVE DE
ACCESO PLANETA SCKUNN 1021…" after it. Nothing in part II writes &6D6C, apart from the clearing at the
start, so that code is never reached: it is left over from part I.

## Not simulated

- Drawing, sound and the menu.
- The abort key and the key at &831C+6.
