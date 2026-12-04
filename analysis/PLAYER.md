# The player

Part I. Read in the decompiled main loop (`decompile/idioms.py`, &0351-&0533) and checked with a model.

## Frames

The player has 10 frames of 12×24 pixels (`analysis/GRAPHICS.md`), five per direction, the left ones
stored ready-mirrored:

| Frames | Use |
|---|---|
| 35, 36, 37 (right) / 39, 40, 41 (left) | the walk cycle |
| 38 / 42 | crouching |
| 43 / 44 | on a ladder |

The frame drawn is &673E + the frame offset (&72BC) + the direction (&7292: 0 right, &248 left, &490 on a
ladder). The walk cycle (&7290) steps by 146 bytes, one frame, at every move: 0, 146, 292, then back to 0.
It only steps while walking on the ground; in the air the frame freezes.

## Movement

| | Value |
|---|---|
| walking | 2 bytes (4 pixels) per pass of the main loop |
| jump | 9 passes; height above take-off: 7, 13, 18, 20, 20, 18, 13, 7, 0 lines (table &82F4) |
| falling | 4 lines per pass |
| climbing | 4 lines per pass |

The main loop runs about 4.6 video frames per pass in the emulator, so about 11 passes a second: walking
is about 43 pixels a second, a jump lasts about 0.8 s. (Timing from the emulator, not measured on a CPC.)

What a pass does for the player, in order:

1. **Falling** (&075E), unless on a ladder: a probe 3 lines high under the feet (y + 24, 6 bytes wide).
   Nothing there: down 4 lines. A solid box (type 1 or 2): stand on it (y = box top - 24) and end any jump.
   Any other box type: its effect (below), and down 4 lines.
2. **Walking** (&06AB): right or left sets the direction; on the ground the walk cycle steps; then, if
   not jumping, a probe 16 lines high and 2 bytes wide just ahead (x + 6 to the right, x - 2 to the left)
   decides: a solid box blocks, else the player moves 2 bytes.
3. **Leaving the room** (&03D9): past byte &39 to the right, the next room, entered at byte -2; past the
   left edge, the previous room, at byte &38.
4. **Up** (&0992): on a ladder (a type 4 box overlapping the body), climb; else, jump.
5. **Down**: on a ladder below the feet, climb down; else, crouch.
6. **The jump** (&0706): y follows the table from the take-off line; while rising (steps 1-4) a probe
   over the head ends the jump against a type 1 box; the horizontal speed is the one at take-off.

## What the code says about the feel

- **No control in the air.** The horizontal speed is fixed at take-off: left or right during a jump only
  changes the direction the player faces, not his path.
- **The jump is always the same.** No variable height: 9 passes, 20 lines high (a little less than the
  player's 24), whatever the key is held for.
- **Falling has no acceleration**: 4 lines a pass from the first pass.
- **Up is both "jump" and "climb"**, decided by whether a ladder overlaps the body.
- **Crouching stops walking** (the walk step is skipped while crouching).

## Collision boxes

The probes test the room's list (`analysis/ROOMS.md`) with an overlap test in 8-bit arithmetic (&853A),
skipping type 0. The types the player's code reacts to (read in the code; only 1, 2 and 4 are checked by
the model):

| Type | Effect |
|---|---|
| 1 | solid; also stops a jump against the head |
| 2 | solid (floor or wall, not a ceiling) |
| 4 | ladder (tested only by the ladder probe, &8336) |
| 9 | a pickup, removed when touched; plays sound &7174 |
| &0A | grenades: +3 |
| &0B | the shield: &7286 cancels all damage for about 84 passes (`ENEMIES.md`) |
| &0C | the weapon power-up: &7288 = 4 (`analysis/SHOTS.md`); plays sound &7174 |
| &0D | deadly: calls the death routine (&1F72); plays sound &7AC0+&3C |

Moving platforms (room 1) add their own boxes to the list each pass, before the fall check (&2472).

## Verified

`tools/player_trace.py` plays scripted inputs on the emulated machine and records the player's state at
each pass; `tools/player_model.py` predicts each pass from the previous one and the inputs.

| Room | What the script exercises | Passes predicted exactly | Differ | Not modelled |
|---|---|---|---|---|
| 0 | walking, jumping in place and moving | 51 | 0 | 1 |
| 1 | walls, jumps, a moving platform | 76 | 0 | 18 |
| 3 | walls, jumps from and onto ledges | 73 | 0 | 23 |
| 7 | climbing up and down a ladder, crouching | 69 | 0 | 15 |
| 14 | crouching, falling | 85 | 0 | 4 |
| **total** | | **354** | **0** | **61** |

"Not modelled": passes where the player was hit or died (enemies are not modelled) or changed room.
