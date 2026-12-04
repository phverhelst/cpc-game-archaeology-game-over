# Project status

## Done

**The disk and the protection** (`analysis/FIRST_LOOK.md`): the loader's two checks on track 1 (a
deleted-data read of a sector full of &A7, and a sector that must *not* be found because its ID gives
another size), the load of the screen and of each part, the XOR &E5 decoding, the entry at &8E94.

**The emulator**: the disc controller now matches the N byte, handles deleted-data marks and CRC errors.
The original runs as it is, up to play in part I.

**The entry images** (`tools/entry_image.py`): both parts stopped at &8E94 after decoding.

**Graphics, part I** (`analysis/GRAPHICS.md`): a double buffer (clean background, work buffer, screen); the
sprite routine with byte transparency; the 48 scenery blocks (&8730), the 54 sprite frames (&4F5E-&6E4B)
and the 20 rooms (&82B8), drawn by the game's own room routine (`tools/blocks.py`, `tools/rooms.py`);
graphics and maps are 46 % of part I; signs that much of the game is compiled code.

**Graphics, part II**: opened with the code 10218; 38 blocks, 41 sprite frames, 23 rooms (11,904 bytes);
15 sprite frames (1,918 bytes) shared with part I, no block shared.

**Sound** (`analysis/SOUND.md`): no music; an effects driver at 50 Hz, three channels; 5 effects in part I,
3 in part II (2 shared); a mirrored mixer mask that is never heard (`tools/sfx.py`).

**The compiled layer** (`analysis/DECOMPILE.md`): 36 instruction patterns explain 78 % of part I's logic
layer as pseudo-BASIC statements (`decompile/idioms.py`).

**The rooms** (`analysis/ROOMS.md`): the record format, read from the decompiled routine; a Python model
identical to the game on all 43 rooms, picture and collision boxes (`tools/room_model.py`).

**The Spectrum version** (`analysis/SPECTRUM.md`): the same compiled source: 85-89 % of the statements in
common, in the same order, in both parts; the differences are machine constants (colours, keys, text).

**The player** (`analysis/PLAYER.md`): walking, jumping, falling, crouching, ladders and room changes,
modelled from the decompiled main loop; 354 passes predicted exactly out of 354 modelled, in 5 rooms
(`tools/player_model.py`, `tools/player_trace.py`).

**Shots and grenades** (`analysis/SHOTS.md`): modelled; 243 passes predicted exactly, 0 different, in 5
rooms. Part II differs (a heavy shot instead of grenades; firing is a variant).

**The enemies** (`analysis/ENEMIES.md`): spawning, flyers, walkers, their shots, the aimed bullets, the
explosions, the guardian of room 10 and the three-part boss of room 18, modelled routine by routine;
6,891 routine passes predicted exactly, 0 different, in 7 rooms (`tools/enemy_model.py`,
`tools/routine_trace.py`). The draws of the random generator are taken from the recording; the formula
holds for all 4,257. Box type &0B is the shield.

**The simulator of part I** (`analysis/SIMULATOR.md`): the main loop and every routine it calls except
drawing and sound, on the game's own variables (`tools/sim.py`). 23 traces, 7,934 passes, all 20 rooms:
every pass predicted exactly from the game's memory, and every whole run followed to its end
(`tools/pass_trace.py`; the whole set: `tools/traces.py`, from the start state made by
`tools/play_state.py`). It also runs alone and renders its play (`tools/sim_render.py`).

**The playable page** (`sim/README.md`): both simulators in JavaScript (`sim/gameover.js`); 70 traces,
20,371 passes followed exactly from their first pass, and the 4 ends of game (`node sim/check_js.js`); `python3 sim/build_sim.py`
builds `build/gameover_sim.html` from your copy (game material: never committed or published).

**Part II** (`analysis/PART2.md`): read and simulated whole (`tools/sim2.py`), on its own variables
(&6D60-&6E8F). 47 traces, 12,441 passes, all 23 rooms: every pass predicted exactly, every whole run
followed to its end. The heavy shot (not a boomerang), lifts between rooms, water
and the diving gear, mines, a barrier, a thrower, a crate, turrets, and a 100-hit boss whose defeat ends on
"GAME OVER"; part I's access-code screen is still in part II's code but never reached.

## Next

Scope (2026-12-02): the assets first (graphics, then sound), then the gameplay routines and loops, then
the whole game. Both parts are simulated, and playable in a browser (`sim/`, below). Next, if wanted: the
public release of the tools and documents.

## Tools

| Path | Use |
|---|---|
| `emulation/` | CPC 464 + AMSDOS + uPD765 (from the Sentinel study, extended) |
| `tools/dskinfo.py`, `dskfiles.py` | list and read the disk images |
| `tools/entry_image.py` | runs the original to the entry point of part I or II |
| `tools/trace_access.py` | which instructions write a memory range, and what each instruction reads |
| `tools/strip.py` | renders a memory range as mode 0 graphics, to look for data |
| `tools/blocks.py` | the scenery blocks and the sprite frames: reads them, draws contact sheets |
| `tools/rooms.py` | draws every room with the game's own routine |
| `tools/parts.py` | where each part keeps its graphics and rooms |
| `tools/sfx.py` | the sound effects: lists them, renders WAV files |
| `tools/room_model.py` | the room model, compared with the game on every room |
| `tools/player_trace.py`, `player_model.py` | the player: scripted play on the emulator, and the model compared with it |
| `tools/shots_model.py` | shots and grenades, compared with the same traces |
| `tools/sim2.py` | part II, simulated and compared with `pass_trace.py` traces named p2... |
| `tools/pass_trace.py`, `sim.py`, `sim_render.py` | part I pass by pass on the emulator; the simulator compared with it; the simulator alone, drawn |
| `tools/routine_trace.py`, `enemy_model.py` | memory at the entry and exit of chosen routines; the enemies' model compared with it |
| `decompile/idioms.py` | reads the compiled layer back into pseudo-BASIC statements |
| `decompile/compare.py` | aligns two compiled layers statement by statement |
| `tools/zx_image.py` | memory image of a Spectrum part from its TAP file |
