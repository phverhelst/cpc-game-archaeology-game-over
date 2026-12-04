# Open questions

- **The hidden file.** The catalogue holds a second file whose name has every bit 7 set. What is it?
- **The two parts.** How much code do parts I and II share?
- **The copy.** Are `GAMEOV2.BIN` and `GAMEOV3.BIN` the original's parts after decoding, byte for byte?
- **The protection's author.** Is the track 1 scheme Dinamic's own or a known protection?
- **Compiled code.** The CPC and Spectrum versions are compiled from one source (`analysis/SPECTRUM.md`).
  Which language and compiler? Which machine came first? Does the MSX version share it?
- **The access code.** 10218 opens part II (checked). Where does part II check it, and is it hard-coded?
- **The Spanish string.** Part II keeps "CLAVE DE ACCESO PLANETA SCKUNN 10218": is it ever shown?
- **The random generator in a simulator.** The seed (&012C) is also advanced by the frame interrupt: about
  4.1 per pass in the traces, sometimes once more between two draws. The simulator, run alone, adds 4 per
  pass. Would a model of the pass's duration give the exact draws?
- **The shield's timer.** Answered: simulated (&05D9) and checked over 4,698 passes with the shield on, its
  end included.
- **The third shot slot.** The enemy shots loop ends at &80C3 + 8 + 1, which lets a third slot (&80CB)
  through, and the traces show it in use. Were two slots intended?
