# The part I simulator

`tools/sim.py` plays part I in Python. It covers the main loop (&0351) and every routine that loop calls,
except drawing and sound. The enemies come from `tools/enemy_model.py`; the rest is written from the
decompiled listing, one routine per method, each tagged with the game's address.

The game's variables stay at the game's addresses, in a copy of its memory. The simulator's memory can
therefore be compared with the game's byte for byte, after every pass.

## Verification

`tools/pass_trace.py` plays a scripted game on the emulator. At the top of each pass it saves the whole
memory, the keys held, and every draw of the random generator. The simulator is compared with the trace
in two ways:

- **Each pass:** start from the game's memory at the top of pass n and predict the memory at the top of
  pass n + 1.
- **The whole run:** start from the first pass only and chain the simulator's own passes to the end. A
  mistake would carry over and grow.

The traces are those of `tools/traces.py`, recorded from the start state that `tools/play_state.py` makes
by going through the game's menu. For part I, 23 traces were checked, 7,934 passes in all. Every pass is
predicted exactly, and all 23 whole runs follow the game to their last pass.

| Covered | Passes in the traces |
|---|---|
| rooms | all 20, with 37 room changes, in both directions |
| climbing ladders (rooms 7, 13, 14, 17) | 410 |
| jumping | 754 |
| crouching | 516 |
| the moving platforms (rooms 1, 2, 11) | 1,396 |
| the four-shot weapon and its fragment grenade | 547 and 12 |
| the energy capsule | 165 |
| dying | 578, with 11 lives lost |
| the end (room 19, then the access code) and a game over | 1 run each |
| the guardian killed, the boss's three parts killed | once each |

**What is compared.** The compared regions are:
- the player's position;
- the variables &7274-&739F;
- the enemy tables, the room's boxes and the player's box (&8000-&80CE);
- the shots, explosions, fragments and bullets (&8A68-&8ADA);
- the room objects (&6E74-&6F72), which the game keeps for the whole game.

**What is left out.** Drawing pointers and the sound number (&7296, &72E0, &7302, &7332, &7388, &83B7,
&83C4) are not compared. Neither are the room builder's working variables (&736C-&7387) or the
parameter block &0060-&00BF, which drawing changes constantly.

**The random generator.** The draws come from the recording: the seed is also advanced by the frame
interrupt, so its value depends on timing that the simulator does not have.

**Three things the comparison taught.**
- **&0064 is shared.** It holds the position that the collision tests read, and also the parameter of the
  sound routine (&1C23). After a kill, the game starts a sound with &0064 = 1, then tests the same shot
  against the room's boxes without setting &0064 again, so that test is made at (1, 0), not at the shot.
  The simulator writes the sound parameters for that reason.
- **The room builder writes a box for every entry,** including one with no type. It then drops that box by
  moving its pointer back, so the dropped box's bytes stay past the end of the list. The simulator writes
  them too (`room_model.build(..., written)`).
- **A divisor of 0.** When a boss part dies, its explosion keeps the horizontal spread (&7342) left by
  the last explosion. Early in a game that value can still be 0, and the division routine (&7820) then
  returns 255. The puffs are placed one byte to the left of the part instead of spread over 0-6 bytes.
  The models use the game's division for that reason. This only showed up when the traces were
  recorded again from a fresh start.

## Running it alone

`tools/sim_render.py` starts from the game's memory at the first pass, then runs the simulator alone, with
no emulator. It draws each pass, using the game's sprites where the game's own drawing calls would draw
them, into an animated GIF. The GIF is game material, so it goes to build/ only.

The generator then runs on its own seed. The seed advances 4 per pass, the measured average in the traces
being about 4.1, plus one now and then between two draws. The rules are the game's, but the dice are not:
the enemies differ from what the emulator would give for the same keys.

## Not simulated

- Drawing, sound, the menu and the access-code screen.
- The abort key (&832C+7) and the key at &832C+6.
- The game's timing: frames per pass, and therefore the exact draws when running alone.
