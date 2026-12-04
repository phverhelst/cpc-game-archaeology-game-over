# Graphics

All addresses are those of part I while it plays (`build/p1_play.state`). The game rewrites about 40 KB
of its memory between its entry point (&8E94) and play, so the entry image is not where the data sits.

## The display: three copies of the play area

The play area is 60 bytes wide (120 mode 0 pixels) and 112 lines high: 6,720 bytes. It exists three
times:

| Copy | Where | Role |
|---|---|---|
| clean background | &8AE8-&A527 | the room without its moving objects |
| work buffer | &A528-&BF67 | background plus sprites, rebuilt every frame |
| screen | the CPC screen at &C000, through a table of 112 line addresses at &8570 | what is shown |

How a room and a frame are made (read in the code, then seen in a trace of 1.5 million instructions):

1. The room is drawn **directly on the screen**, block by block (routine around &2847), then the screen is
   copied into the clean background (&7256: 112 lines of 60 bytes through the line table).
2. Each frame, the clean background is copied over the work buffer (&83A4, then the unrolled copy at &83D0).
3. The sprites are drawn into the work buffer (&8249-&8255), 6 bytes at a time per line, line after line; a sprite byte of
   0 is transparent and the background byte is kept. Transparency is per byte, so per pair of pixels.
4. The work buffer is copied to the screen (&83B6): 60 `LDI` in a row per line (&83D0-&8446), with the
   destination taken from the line table.

The two buffers take 13,440 bytes of the 64 KB. The trace counted 363,600 writes to the screen for about
6,000 lines copied: the screen is only ever written by the line copy, never by the sprite routine.

## The scenery blocks

A table at &8730 points to the blocks the rooms are made of. Its pointers are stored relative to the
start of the data (add &3450 for the address in memory), a sign that the data was linked or moved as a
whole. Each block is:

| Bytes | Content |
|---|---|
| 1 | height, in lines |
| 1 | width, in bytes (2 mode 0 pixels each) |
| height × width | the pixels, line by line |

The table has no count: in part I it has **48 entries** (21 and 22 point to the same block), from &3450,
6,768 bytes in all, before the bytes that follow stop making sense as block headers. `tools/blocks.py`
reads it and draws a contact sheet (build/ only).

What the blocks are, from the contact sheet: clouds, vegetation, red rock, the blue metal frames and
pillars of the first rooms, a door, the energy barrier, and the POW UP bonus.

## The sprites

The sprite frames follow the blocks directly, from &4F5E to &6E4B, in the same layout ([height][width]
[pixels]) but with **no table**: a frame is found by its address, and the animation code steps from frame
to frame by adding the frame size (&81B9: frame number × size, size kept at &80ED). Read as a chain, the
area holds **54 frames**, 7,916 bytes, with only 2 padding bytes (&4FE6). Every frame address the trace saw
the sprite routine use (&4FEA, &52C4, &6740, &6862, &6AAA, &6D16, &6DCA, &6E0A, plus their followers)
falls on a frame of that chain, which checks the reading.

What they are: hearts (4 frames, 8×8 pixels), the robot on a wheel (6 frames, 12×24), a blue leaping
creature (8 frames, 16×16), a green humanoid (6 frames), a green monster (3 frames, 26×24 and 26×48), a
skeleton (4 frames, 16×48), small flyers, the player in blue (10 frames, 12×24), and shots and explosions
(4×8 to 8×16).

The player's left-facing frames are stored, not computed: frames 39-42 and 44 are frames 35-38 and 43
mirrored, byte for byte (730 bytes that a run-time mirror, which the game has, &8450, would have saved).
See `analysis/PLAYER.md`.

## The rooms

A table at &82B8 has one 3-byte entry per room: a pointer (add &2C4E) and the record's length. Part I has
**20 rooms**, 2,040 bytes from &2C4E to &3445, just before the blocks. The routine &27FF, given a room
number in &7294:

1. clears both buffers (13,440 bytes, &758E);
2. reads the room record and draws its blocks into the clean background (through &8450 and &80E8);
3. builds the room's list of collision boxes at &8064 (type, x, y, width, height, 5 bytes each, &FF at
   the end; &8336 tests the player against it);
4. copies the clean background into the work buffer.

`tools/rooms.py` calls that routine on the emulated machine for each room, from the same snapshot, and
draws what it leaves in the clean background (build/ only). The twenty rooms form one horizontal journey:
the blue metal halls (0-4), then a landscape of firs and red rocks under clouds (5-11) with pipes and
ladders, then yellow stone arches and blue towers (12-18), and a large blue machine in room 19. The
code treats room 19 apart: it tests for room &13 after setting up a room (&0341) and sets two flags
(&7280, &7282). What they do is not yet read.

## How much of part I is graphics

| Data | Bytes |
|---|---|
| scenery blocks | 6,768 |
| sprite frames | 7,916 |
| rooms | 2,040 |
| **graphics and maps** | **16,724** |
| part I as loaded (7 tracks and 8 sectors) | 36,352 |

Graphics and room data are 46 % of what part I loads. The remaining 19,628 bytes hold the code, the texts,
the tables and the sound, still to be sorted.

## Part II

Part II opens only with the access code that part I gives at its end: **10218** (menu option 4). Its
graphics follow the same layout, at other addresses (`tools/parts.py`): the room routine is at &28EF (room
number in &6D80), the room table at &8278 (add &3EEE), the block table at &8730 (add &4732), the collision
list at &89D6.

| Data | Part I | Part II |
|---|---|---|
| scenery blocks | 48, 6,768 bytes (&3450-&4F5D) | 38, 4,524 bytes (&4732-&58DD) |
| sprite frames | 54, 7,916 bytes (&4F5E-&6E4B) | 41, 5,266 bytes (&58DE-&6D6F) |
| rooms | 20, 2,040 bytes (&2C4E-&3445) | 23, 2,114 bytes (&3EEE-&4730) |
| **total** | **16,724 bytes** | **11,904 bytes** |

The two parts share no scenery block. They share 15 sprite frames, 1,918 bytes, byte for byte: the
player's 10 frames, the red "M"-shaped creature and three explosion frames. Everything else is drawn
again for each part.

Part II's rooms (`tools/rooms.py 2`): a jungle of bamboo and a red mound with a ladder, wrecked blue
machines (rooms 0-4), then a base of blue pillars and girders with chains, ladders and horned sentries
(5-11), walls of yellow scales, blue cells and red cells (12-22). Its sprites: a green bird-like creature,
a winged green monster, the skeleton again (6 frames, 12×32), a blue blob, the player, a tall shot (first read
as a boomerang: it is the heavy shot, `PART2.md`), shots and explosions.

Part II keeps a Spanish string from the Spanish release, "CLAVE DE ACCESO PLANETA SCKUNN 10218", where
part I has the English "ACCESS CODE PLANET SCKUNN 10218". In part II that string is never printed: the
test before it reads a flag that nothing sets (`PART2.md`).

## The code that draws: a compiled program?

The room-drawing code (&27FF-&2A00 and beyond) does not read like hand-written assembler. It repeats the
same patterns for every operation on a variable, `LD HL,(var) : LD BC,n : ADD HL,BC` and
`XOR A : SBC HL,BC`, keeps its variables at fixed addresses (&7370-&7386), and calls small helper routines
for multiplication and division (&77DB, &7812) and copies (&758E, &76ED). That is what a compiler for a
high-level language produces. It is an **inference** to check: which language, which compiler, and which
parts of the game are hand-written (the frame copy and the sprite routine are).

## Next

- The room record's format, read from &2847 (block number, position, repeat, the special codes &FB-&FF).
