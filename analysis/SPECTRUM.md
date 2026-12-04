# The Spectrum version: one source, two machines

## The question

Was the game written once and compiled for each machine? If so, the compiled layers of the CPC and
Spectrum versions should hold the same statements, in the same order, with different addresses.

## The Spectrum files

Dinamic's Spanish original for the 48K Spectrum, one tape per part (`original/zx/`, checksums in
`checksums.sha256`). Each holds a BASIC loader, a 40-byte machine-code loader at &61A8, the screen
(6,912 bytes) and the game, loaded unpacked at &7B84 and started there (33,900 bytes for part I, 33,833 for
part II). `tools/zx_image.py` builds the memory image.

The Spectrum's compiled layer runs from &7B84 to about &A5FF: there the pattern reader explains 66-85 %
of the instructions per kilobyte; above, under 20 % (the engine, the graphics and the data).

## The comparison

`decompile/compare.py` reads both layers with the same patterns (`decompile/idioms.py`), replaces every
address (variables, targets, 16-bit constants) by a placeholder, keeps the small constants, and aligns
the two statement sequences.

| | Part I | Part II |
|---|---|---|
| CPC statements | 3,060 | 2,848 |
| Spectrum statements | 2,964 | 2,922 |
| in common, in the same order | 2,612 | 2,524 |
| share of the CPC layer | 85 % | 89 % |
| share of the Spectrum layer | 88 % | 86 % |
| matching runs of 20 statements or more | 31, covering 2,079 statements | 30, covering 1,907 |

The longest runs are whole routines: 181 statements in a row (CPC &1482-&176E, Spectrum &8E5D-&9149), 155,
129 twice. The room routine is there on both machines, with the same tests on the kinds &FC-&FF in the
same order (CPC &29B2-&2A54, Spectrum &A4E5-&A587).

**Conclusion: both versions are compiled from one source.** No one hand-translates 2,600 statements and
keeps them in the same order and shape.

## What differs

The statements that do not align are mostly the same statement with another constant, where the machines
differ:

| CPC | Spectrum | What it is (inference) |
|---|---|---|
| `A = &47`, `A = &07` | `A = &1F`, `A = &00` | colours: CPC pens and inks against Spectrum attributes |
| `POKE DE+, &3C` | `POKE DE+, &38` | a value written into a table, likely a size or a colour |
| `A = &40`, `A = &41` | `A = &03`, `A = &0B` | key numbers or text positions |
| `IF NOT (&03 >= v)` | `IF NOT (&0A >= v)` | a limit that differs between the versions |
| `GOSUB` (a print routine) | `RST &10` | text output: the Spectrum calls its ROM's print routine |

Each layer also has a few dozen statements of its own around the machine-specific calls. The engine
beneath (screen, sprites, sound, keyboard) is different code on each machine.

## What is not known

- Which machine came first. The comparison shows a shared source, not an order.
- The language and compiler. The statements read as BASIC, but nothing names the tool.
- Whether the MSX version (also a Z80) shares the source too. The Commodore 64 (a 6502) would need a
  compiler for another processor.
