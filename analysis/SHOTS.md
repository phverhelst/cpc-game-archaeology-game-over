# Shots and grenades (part I)

Read in the decompiled code (`decompile/idioms.py`), modelled in `tools/shots_model.py`, checked against
the game (below).

## Shots

| | Value |
|---|---|
| shots at once | 2; 4 with the weapon power-up (&7288 = 4) |
| speed | 4 bytes (8 pixels) per pass, straight, no gravity |
| start | player y + 6 (+ 12 crouching), x + 6 facing right or x - 2 facing left |
| firing | on the key's press only: it must be released between two shots (&72AE), no auto-fire |
| end | an enemy, a box of type 1, 2 or 3, or past byte &3C |

The shots live in a table at &8A68, 4 bytes each: [dx][y][x][-]. Each pass (&0B4E), for each shot: draw it,
test the enemies (a 3 × 5 box), test the room's boxes, then move it. The move uses dx as it was read at
the start, so a shot that has just hit something still moves once (the game's own order, kept in the
model).

What a shot does to what it meets:

| Box or enemy | Effect |
|---|---|
| an enemy | killed; score + its value + 1 (the value is byte 5 of its entry); explosion; sound &7174+&8C |
| an enemy of type 2 or 5 | handled apart (&22E4, &2178): not read yet |
| box type 1 | the shot ends |
| box type 2 | the shot ends; a hit counter on a special object (&729A); at the third hit it becomes a pickup, chosen at random (&0D24) |
| box type 3 | the shot ends; another counter (&7298), ten hits (&0CAA) |
| box type 4 and up | passes through |

## Grenades

| | Value |
|---|---|
| at once | 1 |
| stock | &727A (10 at the start; a type &0A pickup gives 3) |
| start | player y + 6 (+ 12 crouching), x + 2 |
| speed | 3 bytes per pass, the direction faced |
| path | the jump's height table, extended by two steps: 7, 13, 18, 20, 20, 18, 13, 7, 0, -8, -16 lines |
| explodes | on a type 1 box, on an enemy, or at the 12th step (16 lines below the throw) |

The grenade reuses the jump table (&82F4), which has two more entries than the jump reads: the jump stops
at step 10, the grenade goes on to step 12.

**The blast** (normal weapon): a box of 24 lines by 8 bytes around the grenade, tested 4 times against the
enemies, so it can kill up to 4. **With the power-up** the grenade bursts into four fragments flying
diagonally instead (&1092, table &8AA4); not modelled.

The box test only looks at the first box overlapping the grenade: if that box is not type 1, the grenade
flies on even if a type 1 box is also there.

## The weapon power-up

Box type &0C (`analysis/PLAYER.md`) sets &7288 to 4: four shots at once instead of two, another shot
sprite and sound, and grenades that burst into fragments.

## Verified

`tools/player_trace.py` records the shots, the grenade, the score and the enemy list on the emulated
machine, at each pass and at the moment each routine runs; `tools/shots_model.py` predicts each pass:

| Scripts | Passes predicted exactly | Differ | Not modelled |
|---|---|---|---|
| 5 rooms (0, 1, 3, 6, 8): 23 shots, 10 grenades, 10 enemies hit, 11 boxes hit | 243 | 0 | 30 |

"Not modelled": passes where the player was hit (the enemies' code), or a power-up grenade. Score changes
from enemies dying against the player are left to the enemies' model.

## Part II

Not the same: the key table names a "SHOOT 2" where part I has "GRENADE". Part II's second weapon is a
heavy shot, not a boomerang as the first look at its sprites suggested (sprites 30-31, 2 × 24): it flies
straight, through the scenery, 8 lines higher, and kills at once. The firing routine is a variant (3 fixed
shot slots, a vertical offset), while the explosions are shared: 70 of their 71 statements are found in
part II in the same order. Read and simulated in `PART2.md`.
