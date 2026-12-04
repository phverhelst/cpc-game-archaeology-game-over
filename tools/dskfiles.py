"""Reads the files of a CPC data-format disk (Extended DSK), tolerating non-standard sector IDs:
within each track the sectors are taken in the order of their IDs, whatever the IDs are.

    python3 tools/dskfiles.py image.dsk [outdir]

Lists the directory (with the AMSDOS header of each file) and, with outdir, writes each file's body there.
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from dskinfo import tracks


class Disk:
    def __init__(self, data):
        self.t = {}
        for tr, side, info, secs in tracks(data):
            if info:
                self.t[tr] = [s['data'] for s in sorted(secs, key=lambda s: s['r'])]

    def logical(self, n):
        return self.t[n // 9][n % 9]

    def block(self, b):
        return self.logical(2 * b) + self.logical(2 * b + 1)

    def directory(self):
        d = self.block(0) + self.block(1)
        files = {}
        for k in range(64):
            e = d[32 * k:32 * k + 32]
            if e[0] == 0xE5:
                continue
            name = (e[1:9].decode('latin1').rstrip() + '.' + bytes(x & 0x7F for x in e[9:12]).decode('latin1').rstrip())
            files.setdefault(name, []).append((e[12], e[15], [x for x in e[16:32] if x]))
        return files

    def read(self, name):
        exts = sorted(self.directory()[name])
        raw = b''
        for ext, records, blocks in exts:
            raw += b''.join(self.block(b) for b in blocks)[:records * 128]
        h = raw[:128]
        if len(h) >= 69 and sum(h[:67]) & 0xFFFF == h[67] | h[68] << 8 and any(h[:67]):
            hdr = dict(type=h[18], load=h[21] | h[22] << 8, length=h[24] | h[25] << 8, exec=h[26] | h[27] << 8,
                       size=h[64] | h[65] << 8 | h[66] << 16)
            return raw[128:128 + hdr['size']], hdr
        return raw, None


if __name__ == '__main__':
    disk = Disk(open(sys.argv[1], 'rb').read())
    out = sys.argv[2] if len(sys.argv) > 2 else None
    for name, exts in disk.directory().items():
        try:
            body, hdr = disk.read(name)
        except KeyError as e:
            print('%-14s blocks %s: not readable as data (%s)' % (name, [b for x in exts for b in x[2]], e)); continue
        if hdr:
            print('%-14s %6d bytes type %d load &%04X exec &%04X' % (name, len(body), hdr['type'], hdr['load'], hdr['exec']))
        else:
            print('%-14s %6d bytes, no AMSDOS header' % (name, len(body)))
        if out:
            os.makedirs(out, exist_ok=True)
            open(os.path.join(out, ''.join(ch if ch.isalnum() or ch == '.' else '_' for ch in name) or 'noname'), 'wb').write(body)
