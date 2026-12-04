# Game Over (Dinamic / Imagine, 1987), Amstrad CPC: verified reverse engineering

*Game Over* was developed by Dinamic Software and published in the UK by Imagine Software in 1987.
Its designers were Ignacio Ruiz Tejedor ("Snatcho") and Pedro Sudón Aguilar, and the title screen
credits "Snatcho and Dinamic Soft 1986". The cover is by Luis Royo. The game comes in two parts, loaded
separately; the second opens with the access code that the first one gives.

This study follows the [cpc-game-archaeology](https://github.com/phverhelst/cpc-game-archaeology)
protocol. Every claim about the game is checked by a model that reproduces the original's own code
running on an emulated CPC.

## Findings

- **The protection** (`analysis/FIRST_LOOK.md`). The loader checks track 1 twice: it reads a deleted-data
  sector full of &A7, and it expects not to find a sector whose ID gives another size. It then decodes
  each part with XOR &E5.
- **A compiled game** (`analysis/DECOMPILE.md`, `analysis/SPECTRUM.md`). The logic layer is compiled from
  a BASIC-like source: POKE/CALL, PRINT with the strings inline, FOR..NEXT tested at the end.
  `decompile/idioms.py` reads 78 % of it back as pseudo-BASIC statements. The Spectrum version shares
  85-89 % of its statements, in the same order: one source compiled for both machines.
- **The assets** (`analysis/GRAPHICS.md`, `analysis/ROOMS.md`, `analysis/SOUND.md`):
  - 43 rooms, 20 in part I and 23 in part II, built from scenery blocks; a model of the room routine
    matches the game on all of them;
  - the sprites;
  - no music, and six sound effects (five in part I, three in part II, two of them shared).
- **The play, part I** (`analysis/PLAYER.md`, `analysis/SHOTS.md`, `analysis/ENEMIES.md`): the player,
  shots and grenades, spawning, flyers, walkers, the guardian of room 10 and the three-part boss of room
  18. Each is modelled routine by routine.
- **Part II is another level** built on the same program (`analysis/PART2.md`):
  - a heavy shot instead of grenades;
  - lifts between rooms;
  - water, and diving gear to cross it;
  - mines, turrets;
  - a 100-hit boss.

  Its end is the "GAME OVER" screen: there is no victory screen. The test for part I's access-code screen
  is still in part II's code, but nothing in part II sets the flag it reads.
- **Two simulators** (`analysis/SIMULATOR.md`, `tools/sim.py`, `tools/sim2.py`) run each part's main
  loop and every routine it calls, on the game's own variables, without drawing or sound. Checked pass
  by pass against the emulator, they predict every recorded pass exactly; the figures are in
  `PROJECT_STATUS.md`.
- **A playable page** (`sim/`). The same simulators run in JavaScript, verified against the same traces,
  with a map of the rooms and options for visiting. The page is built from your own copy.

Where to go next: `PROJECT_STATUS.md` and `OPEN_QUESTIONS.md`.

## Reproducing

No game material is in this repository: no disk or tape image, no extracted file, no memory image, no
disassembly listing, no graphics. Everything is regenerated from your own copy.

    python3 extract.py                      # checks original/*.dsk against checksums.sha256
    python3 tools/entry_image.py 1          # boots the disk, passes the protection, stops at the entry
    python3 tools/entry_image.py 2
    python3 tools/play_state.py 1           # through the menu (joystick, start; part II: code 10218)
    python3 tools/play_state.py 2
    python3 tools/traces.py                 # records the traces (long: about 21,000 passes)
    python3 tools/sim.py build/traces/pt_*.pkl
    python3 tools/sim2.py build/traces/p2t_*.pkl
    python3 sim/check_js.py && node sim/check_js.js
    python3 sim/build_sim.py                # build/gameover_sim.html: yours only, do not publish it

You need:
- the disk image studied, in `original/` (see `checksums.sha256` for the names and digests);
- the CPC 464 and AMSDOS ROM images (`cpc464.rom` and `amsdos.rom` at the top of the repository, or
  the variables `CPC464_ROM` and `AMSDOS_ROM`);
- SkoolKit 10.2 and the cpc-game-archaeology toolkit on `PYTHONPATH`;
- Node.js, for the JavaScript checks.

## Licence

Code: MIT. Documentation: CC BY 4.0. Holder: Philippe Verhelst and contributors. The work was done with
the assistance of Claude (Anthropic).

*Game Over* is © Dinamic Software and its publishers. This repository is an independent study and is not
affiliated with them.
