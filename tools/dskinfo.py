"""Lists the tracks and sectors of an Extended DSK image: IDs, sizes, FDC status, so a protected format shows."""
import sys


def tracks(data):
    assert data[:8] == b'EXTENDED', 'not an Extended DSK'
    ntracks, nsides = data[0x30], data[0x31]
    sizes = data[0x34:0x34 + ntracks * nsides]
    off = 0x100
    for i, s in enumerate(sizes):
        if not s:
            yield i // nsides, i % nsides, None, []
            continue
        t = data[off:off + s * 256]
        assert t[:10] == b'Track-Info', (i, t[:12])
        ns = t[0x15]
        secs, p = [], off + 0x100
        for k in range(ns):
            c, h, r, n, st1, st2 = t[0x18 + 8 * k:0x18 + 8 * k + 6]
            ln = t[0x18 + 8 * k + 6] | t[0x18 + 8 * k + 7] << 8
            secs.append(dict(c=c, h=h, r=r, n=n, st1=st1, st2=st2, len=ln, data=data[p:p + ln]))
            p += ln
        yield t[0x10], t[0x11], dict(sz=t[0x14], gap=t[0x16], fill=t[0x17]), secs
        off += s * 256


if __name__ == '__main__':
    data = open(sys.argv[1], 'rb').read()
    for tr, side, info, secs in tracks(data):
        if info is None:
            print('track %2d: unformatted' % tr); continue
        desc = ' '.join('%02X%s%s' % (s['r'], '' if s['n'] == 2 else '/n%d' % s['n'], '' if not (s['st1'] or s['st2']) else '!%02X%02X' % (s['st1'], s['st2'])) + ('' if s['len'] == 128 << s['n'] else '(%d)' % s['len']) for s in secs)
        cs = {s['c'] for s in secs}
        print('track %2d: %2d sectors, C=%s %s' % (tr, len(secs), ','.join('%d' % c for c in sorted(cs)), desc))
