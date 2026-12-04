# The playable simulator

`python3 sim/build_sim.py` builds `build/gameover_sim.html` from your own copy of the game: both parts,
playable in a browser. The page embeds the game's memory images, so it is game material. It is never
committed and must not be published.

| File | Role |
|---|---|
| `gameover.js` | the two Python simulators (`tools/sim.py` with `tools/enemy_model.py`, `tools/sim2.py`) in JavaScript, statement by statement, on the game's own memory layout; the room builder; where the sprites are drawn |
| `sim.html` | the page template (no game data) |
| `build_sim.py` | runs each part in the emulator to the top of its main loop and takes the memory image and the palette |
| `check_js.py`, `check_js.js` | write the recorded traces as JSON, then run every trace through `gameover.js` from its first pass only |
| `test_page.js` | plays the built page under Node with a fake DOM |
| `test_render.js`, `test_render.py` | a contact sheet of frames drawn by `gameover.js` alone |

## Verification

`node sim/check_js.js` replays the 70 traces of `tools/traces.py` (23 of part I, 47 of part II). The JavaScript starts from each trace's first pass only and must leave the same memory
as the game after every pass, in the regions the Python simulators are compared on. Result: 20,371 passes
in 70 traces, 0 differences, and the 4 ends of game (2 game overs, the end of each part) reached as the
game reaches them. The draws of the random generator are taken from the recordings.

## What the page is, and is not

The play is the game's own: every rule that decides a pass is the verified code. Two things around it
were read in the code but not checked against the game:

- **The start of a new game** is the game's own initialisation, but it has not been recorded from the
  menu. Part I: &016C-&0241, 3 lives, 10 grenades, the objects copied from &7074. Part II: &0174-&0238,
  3 lives, 25 heavy shots, the objects copied from &2FD0.
- **Drawing.** Sprites are drawn where the game's drawing calls put them, from the addresses in the
  listing. The screen is drawn with one palette per part, so the game's raster effects are missing.

The random generator is the game's (&76B7). The game also advances it at every frame, about 4 a pass,
so the page adds 4 a pass, starting from the browser's clock. The rules are the same as the game's, but
the draws differ.

For visiting, the page adds a map of the rooms (click one to go there, through the game's own room
entry), and two options wrapped around the game's routines: invulnerable (no damage, no life lost) and
infinite energy. With either option on, the play is no longer the game's.

Not offered: sound, the menus, the access-code screen. The page shows the code at the end of part I, as
the game does.
