"""Checks your copy of the game against checksums.sha256 before anything else runs.

    python3 extract.py

Put the disk images in original/ (and, for the Spectrum comparison, the tapes in original/zx/), with the
names listed in checksums.sha256. Nothing of the game is in this repository: every other script builds what
it needs in build/ from these images.
"""
import hashlib, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ok = True
for line in open(os.path.join(HERE, 'checksums.sha256')):
    if not line.strip():
        continue
    digest, path = line.split()
    full = os.path.join(HERE, path)
    if not os.path.exists(full):
        print('missing  ', path); ok = ok and not path.startswith('original/Game_Over_UK_1987'); continue
    good = hashlib.sha256(open(full, 'rb').read()).hexdigest() == digest
    print('ok       ' if good else 'DIFFERENT', path)
    ok = ok and good
sys.exit(0 if ok else 'your copy differs from the release studied (or the original disk is missing)')
