# Reading the compiled layer

## The hypothesis

The logic layer of each part (&0160-&2C4D in part I) looks like compiled code: the same instruction
sequences for the same operations, variables at fixed addresses, parameters passed through two fixed
cells (&0064 and &0066), and machine-code routines poked then called, as BASIC does with POKE and CALL.

## The test

`decompile/idioms.py` matches 36 instruction sequences, one per kind of statement, greedily over a linear
disassembly, and prints one pseudo-BASIC statement per match. Some of them:

| Sequence | Statement |
|---|---|
| `LD A,(v) : LD E,A : LD A,n : CP E : JP NZ,l` | `IF NOT (n = v) GOTO l` |
| `LD HL,(v) : LD BC,n : ADD HL,BC : LD (w),HL` | `w = v + n` |
| `LD HL,(v) : LD BC,n : ADD HL,BC : LD A,(HL) : LD (w),A` | `w = PEEK(v + n)` |
| `LD A,n : LD (DE),A : INC DE` | `POKE DE+, n` |
| `LD HL,(v) : INC HL : LD (v),HL : LD DE,(w) : XOR A : SBC HL,DE : JP C,l` | `v = v + 1 : IF v < w GOTO l` (NEXT) |

Over part I's layer (5,255 instructions in a linear disassembly, which includes some data):

| | Instructions | Share |
|---|---|---|
| explained by the patterns | 4,105 | 78 % |
| not yet explained | 1,150 | 22 % |

The most frequent statements are calls (299), byte assignments (189), POKEs (131 plus 120 in sequences)
and byte comparisons (124). The remaining 22 % are mostly longer expressions (`HL = v + w - 1`, word
comparisons) that the patterns do not cover yet, not code of another kind.

The first real use was the room routine: its listing (`--list 27FF 2A92`) was readable enough to write
the room model directly from it, and the model matches the game on all 43 rooms (`analysis/ROOMS.md`).

A copy between two variables prints the same statement for a byte and for a word; the word copy is
marked `' word` (14 in part I).

## Strings in the code

Text is printed by a call to &79B5, with the screen position in &0060. The string itself follows the call
in the code, ended by a 0 byte, and &79B5 returns after it. That is how a compiler lays out `PRINT AT
y,x;"..."`. For example, &12A0 prints the score with &7900, then the call to &79B5 is followed by `30 30 00`
("00"): the score is shown times 100. The decompiler does not know this yet and reads such strings as
instructions (`JR NC`, `LD B,A`...). The menu at &1C33 is the clearest case: whole lines of text appear as
nonsense instructions.

## What it is not yet

- Not proof of a BASIC compiler: the language and the compiler are not identified. The statements are
  named after BASIC because the operations (POKE, PEEK, GOTO, GOSUB, FOR..NEXT tested at the end) fit it.
- Not a decompiler: it reads one statement at a time, does not rebuild expressions, and works on a linear
  disassembly that can cut through data.
