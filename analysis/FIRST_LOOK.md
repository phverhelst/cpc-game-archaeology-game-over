# First look

## The releases

| Image | What it is |
|---|---|
| `Game_Over_UK_1987_Original.dsk` | the protected original (Dinamic, published in the UK by Imagine). System format (sector IDs &41-&49); tracks 2-39 used |
| `Game_Over_UK_1986.dsk` | a deprotected copy, signed "Kukulcan" in its BASIC loader: `GAMEOV1.SCR` (the loading screen), `GAMEOV2.BIN` and `GAMEOV3.BIN` (parts I and II, 42,551 bytes each, loaded at &0040, run at &014A) |

SHA-256 in `checksums.sha256`. The title screen credits "SNATCHO AND DINAMIC SOFT 1986".

The game is in two parts, each a separate program: a menu chooses which one to load. On the original,
part I loads from track 20 and part II from track 30; the loading screen (tracks 10-13) is shared.

## The original's disk

| Tracks | Content |
|---|---|
| 0, 3-9, 14-19, 28-29, 38-39 | empty (&E5) |
| 1 | the protection track: sectors &81-&88, all filled with &A7, plus a sector &79 whose ID says 128 bytes, with a CRC error |
| 2 | the catalogue (`DISC.BIN` and a file whose name has every bit 7 set) and the loader |
| 10-13 | the loading screen, 16 KB, in sectors written with a *deleted data* mark |
| 20-27 | part I, deleted-data sectors |
| 30-37 | part II, deleted-data sectors |

## The loader and its protection

`RUN"DISC` loads a loader that drives the disc controller itself (&A1D1-&A2C6), without AMSDOS.

1. It reads sector &82 of track 1 with *Read Deleted Data*. The sector has a normal mark, so the
   controller stops after it with the *control mark* flag; the loader only checks that the sector was found
   and that its 512 bytes are all &A7.
2. It reads sector &79 of track 1, asking for 512 bytes. The sector's ID says 128 bytes, so the controller
   does not find it ("no data"). The loader **requires** that failure: a copy that rewrites the track with
   a standard sector fails here.
3. If either check fails, it prints "*** THIS DISC IS AN ILLEGAL COPY!! ***", clears all memory and
   resets the machine (&A14F).
4. Otherwise it shows the menu, loads the screen (3 tracks and 5 sectors, 16,384 bytes, to &C000) and the
   chosen part (7 tracks and 8 sectors, 36,352 bytes, to &0532), decodes the part with `XOR &E5` over &8CA0 bytes (&A196), and jumps to &8E94.

The menu choice patches the loader itself: key 2 writes &1E (track 30) over the track number of part I
(&14, track 20) at &A12F.

## The emulator

The disc controller of the Sentinel study needed three additions, all in `emulation/fdc.py`:

- a sector is found only if all four bytes of its ID match the command (C, H, R **and N**), as on the
  uPD765; the protection relies on it;
- *Read Data* and *Read Deleted Data* handle the data mark: the sector of the other kind is read, then the
  command stops with the control mark flag (or is skipped when SK is set);
- a sector with a CRC error is read, then the command stops with the data error flags.

With them, the original runs as it is: the protection passes, the menu appears, part I loads and plays.
