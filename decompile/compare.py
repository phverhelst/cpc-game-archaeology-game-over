"""Compares the compiled layers of two versions statement by statement, after the pattern reader
(idioms.py): addresses (variables, jump and call targets, 16-bit constants) are replaced by placeholders,
small constants are kept. If two versions were compiled from one source, their statement sequences align
over long stretches even though every address differs.

    python3 decompile/compare.py IMAGE_A LO HI IMAGE_B LO HI
"""
import os, re, sys
from difflib import SequenceMatcher
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import idioms


def shape(text):
    t = re.sub(r'v[0-9A-F]{4}', 'v', text)
    t = re.sub(r'&[0-9A-F]{4}', '&nnnn', t)
    t = re.sub(r'\$[0-9A-F]{4}', '$nnnn', t)
    return t


def statements(m, lo, hi):
    ins, lines, cov, _ = idioms.run(m, lo, hi)
    return [(a, shape(t)) for a, t, ok in lines], len(ins), cov


if __name__ == '__main__':
    a = open(sys.argv[1], 'rb').read(); alo, ahi = int(sys.argv[2], 16), int(sys.argv[3], 16)
    b = open(sys.argv[4], 'rb').read(); blo, bhi = int(sys.argv[5], 16), int(sys.argv[6], 16)
    sa, na, ca = statements(a, alo, ahi)
    sb, nb, cb = statements(b, blo, bhi)
    sm = SequenceMatcher(None, [s for _, s in sa], [s for _, s in sb], autojunk=False)
    blocks = [x for x in sm.get_matching_blocks() if x.size]
    same = sum(x.size for x in blocks)
    long_ = [x for x in blocks if x.size >= 20]
    print('A: %d statements (%d instructions, %.0f %% explained)' % (len(sa), na, 100 * ca / na))
    print('B: %d statements (%d instructions, %.0f %% explained)' % (len(sb), nb, 100 * cb / nb))
    print('statements in common, in the same order: %d (%.0f %% of A, %.0f %% of B)' % (same, 100 * same / len(sa), 100 * same / len(sb)))
    print('runs of 20 statements or more: %d, covering %d statements' % (len(long_), sum(x.size for x in long_)))
    for x in sorted(long_, key=lambda x: -x.size)[:15]:
        print('  %4d statements: A &%04X-&%04X  B &%04X-&%04X' % (x.size, sa[x.a][0], sa[x.a + x.size - 1][0], sb[x.b][0], sb[x.b + x.size - 1][0]))
