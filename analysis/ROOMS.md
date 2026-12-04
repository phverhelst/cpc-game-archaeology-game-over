# The rooms

## The record

Each part has a room table of 3-byte entries (pointer relative to the data, record length; see
`analysis/GRAPHICS.md`). A room record is a list of entries, until its length is used up:

| Bytes | Entry |
|---|---|
| 4 | `[y][x][block][kind]`, kind up to &FB: one block; kind is its collision type, 0 for none |
| 6 | `[y][x][block][kind][count][type]`, kind &FC-&FF: a row or a column of blocks |

| Field | Meaning |
|---|---|
| y | line of the play area (0-111); from &80 up, negative |
| x | byte of the play area (0-59, 2 pixels each); from &80 up, negative |
| block | block number × 2, an offset into the block table; from &60 up in part I, &4C in part II, the block is drawn mirrored |
| &FC | a row of the same block |
| &FD | a row of successive blocks (the next block in the table's order each time) |
| &FE | a column of the same block |
| &FF | a column of successive blocks |

Each entry adds a collision box `[type][y][x][height][width]` to the room's list (&8064 in part I, &89D6
in part II, ended by &FF); for a row or column the width or height is multiplied by count. Part II adds a
fixed box after every room's own: type 1, line 104, byte -8, 8 by 8, a strip of floor left of the play
area.

Blocks are drawn in order with a 0 byte transparent, clipped to the play area (&8138-&81B4). Mirroring
makes a mirrored copy of the block in a scratch area (&8794 in part I, through &8450) with each byte's two
pixels swapped (&84D5), then draws it like any block. The same routine has a mode 1 variant (&84E3),
chosen by a flag at &73A2.

## Two quirks of the compiled code

**Rows and columns.** The repetition is a compiled FOR..NEXT that tests its limit at the end: the first
block is drawn before the kind is even looked at, then the loop body runs max(1, count - 1) times. A
count of 1 therefore draws two blocks. In the loop, the step (width or height) is the size of the block
just drawn, read again each time, so a row of successive blocks of different widths stays joined.

**Collision boxes of rows.** The box's width (or height) is set to count × the size of the *last* block
read, not the sum of the blocks: for a row of successive blocks of different widths, the box is not the
row's real width. (Read in the code, and reproduced by the model; whether any room has such a row with
different widths is not yet counted.)

## Verified

`tools/room_model.py` builds every room from the record alone, in Python, and compares it with what the
game's own routine leaves in memory on the emulated machine:

| Part | Rooms | Identical picture (6,720 bytes) | Identical collision list |
|---|---|---|---|
| I | 20 | 20 | 20 |
| II | 23 | 23 | 23 |

The model was written from the decompiled listing of the routine (`decompile/idioms.py`), then corrected
three times against the game: the successive blocks' sizes, the signed positions, and part II's mirror
threshold and extra box.
