# Sound

## No music

Nothing in either part plays music. The sound chip is reached in two places only: the keyboard scan
(&7602, which reads the keyboard through the AY's port A, register 14) and a small effects driver. The
game calls no firmware sound routine. Other `LD B,&F4`/`&F6` found by searching the memory are operands or
data, checked one by one. (The title screens and the loader were not checked.)

## The driver

| | Part I | Part II |
|---|---|---|
| entry vectors (init, off, start) | &88F9, &88FB, &88FD | &885E, &8860, &8862 |
| per-frame routine | &8984 | &88E9 |
| channel records | &8A1D, &8A25, &8A2D | &8982, &898A, &8992 |
| speed | &8900 | &8865 |

The per-frame routine is hooked into the interrupt handler (&7511-&7521) and runs only when the frame
flyback bit is set, so 50 times a second. Each AY channel has an 8-byte record: busy flag, frame counter,
pointer into the effect, two mixer masks, and the numbers of its tone and volume registers.

The game starts an effect by putting the channel in &0064 and the effect's address in &0066, poking the
speed into the driver (`LD HL,&88FD : ADD 3 : LD (HL),A` at &1C23), then calling the start vector. That
pattern, poke a parameter into a machine-code routine then call it, is what a BASIC program does with
POKE and CALL: one more sign of compiled code (`analysis/GRAPHICS.md`).

## The effects

An effect is a list of 2-byte steps ended by &FF:

| Byte | Bits | Meaning |
|---|---|---|
| D | 7-4 | volume (0-15) |
| D | 2 | noise on (else off) |
| D | 1-0 | tone period, high bits |
| C | | tone period, low byte |

Each step lasts speed + 1 frames. The noise period is set once to &1F at initialisation, the mixer to &B8
(three tones on, noise off).

| Part | Address | Steps | Noise | Seen in play |
|---|---|---|---|---|
| I | &7174 | 24 | no | channel A |
| I | &71A6 | 19 | no | no |
| I | &71CE | 24 | no | no |
| I | &7200 | 26 | 25 steps | channel B |
| I | &7AC0 | 13 | no | channel C |
| II | &2E4A | 24 | no | channel A |
| II | &2F58 | 26 | 25 steps | channel B |
| II | &2E7C | 9 | no | channel C |

"Seen in play": started during 7.5 million instructions of scripted play (moving, shooting) in each part,
by watching the start routine. Part II's first two effects are part I's &7174 and &7200, byte for byte;
its third is new. &71A6 and &71CE are read from the memory between the others and were not seen started:
they may belong to events the script did not reach (death, a bonus).

`tools/sfx.py` lists them and renders each to a WAV file with a plain AY model (build/ only).

## A mirrored mask (read, not checked in the emulator)

The mixer masks of the channel records are mirrored: the record of channel A switches the noise of
channel C (bit 5 of register 7), and the record of channel C the noise of channel A (bit 3). Channel B's
is right (bit 4). An effect asking for noise on channel A or C would therefore turn noise on for the
other channel. The only effects that ask for noise play on channel B, so the mistake is never heard.
