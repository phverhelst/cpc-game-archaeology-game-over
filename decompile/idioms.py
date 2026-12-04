"""First pass at reading the compiled layer of Game Over back into statements.

The logic layer (&0160-&2C4D in part I) repeats a small set of instruction sequences, one per kind of
statement. This module matches them greedily over a linear disassembly and prints one pseudo-BASIC
statement per match; instructions no pattern explains are printed as they are. The coverage it reports is
the test of the "compiled code" hypothesis: how much of the layer the patterns explain.

    python3 decompile/idioms.py build/p1_play.bin 0160 2C4E [--list FROM TO]
"""
import os, re, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from cpcarch import zdis

N = r'\$([0-9A-F]{2})'          # a byte constant
W = r'\$([0-9A-F]{4})'          # a word constant or address

# (name, [regexes, one per instruction], formatter). The formatter gets the regex groups, flattened.
PATTERNS = [
    ('next_word', [r'LD HL,\(' + W + r'\)', r'INC HL', r'LD \(' + W + r'\),HL', r'LD DE,\(' + W + r'\)', r'XOR A',
                   r'SBC HL,DE', r'JP C,' + W],
     lambda g: 'v%s = v%s + 1 : IF v%s < v%s GOTO &%s   ' % (g[1], g[0], g[1], g[2], g[3]) + "' NEXT"),
    ('next_byte', [r'LD HL,' + W, r'INC \(HL\)', r'LD A,\(' + W + r'\)', r'CP \(HL\)', r'JP NC,' + W],
     lambda g: 'v%s = v%s + 1 : IF v%s <= v%s GOTO &%s   ' % (g[0], g[0], g[0], g[1], g[2]) + "' NEXT"),
    ('if_zero', [r'LD A,\(' + W + r'\)', r'OR A', r'JP (Z|NZ),' + W],
     lambda g: 'IF v%s %s 0 GOTO &%s' % (g[0], {'Z': '=', 'NZ': '<>'}[g[1]], g[2])),
    ('word_const2', [r'LD A,' + N, r'LD E,A', r'LD A,' + N, r'LD D,A', r'LD \(' + W + r'\),DE'],
     lambda g: 'v%s = &%s%s' % (g[2], g[1], g[0])),
    ('let_word_sum', [r'LD HL,' + W, r'LD BC,' + W, r'ADD HL,BC', r'LD \(' + W + r'\),HL'],
     lambda g: 'v%s = &%s + &%s' % (g[2], g[0], g[1])),
    ('peek_ptr', [r'LD HL,\(' + W + r'\)', r'LD A,\(HL\)', r'LD \(' + W + r'\),A'],
     lambda g: 'v%s = PEEK(v%s)' % (g[1], g[0])),
    ('peek_const', [r'LD HL,' + W, r'LD BC,' + W, r'ADD HL,BC', r'LD A,\(HL\)'],
     lambda g: 'A = PEEK(&%s + &%s)' % (g[0], g[1])),
    ('index_var', [r'LD HL,' + W, r'LD BC,\(' + W + r'\)', r'ADD HL,BC'], lambda g: 'HL = &%s + v%s' % (g[0], g[1])),
    ('a_op_var', [r'LD HL,' + W, r'LD C,\(HL\)', r'(ADD A,C|SUB C|OR C|AND C)'],
     lambda g: 'A = A %s v%s' % ({'ADD A,C': '+', 'SUB C': '-', 'OR C': 'OR', 'AND C': 'AND'}[g[1]], g[0])),
    ('a_op_const', [r'LD C,' + N, r'(ADD A,C|SUB C)'], lambda g: 'A = A %s &%s' % ({'ADD A,C': '+', 'SUB C': '-'}[g[1]], g[0])),
    ('de_var', [r'LD HL,\(' + W + r'\)', r'EX DE,HL'], lambda g: 'DE = v%s' % g[0]),
    ('de_const', [r'LD HL,' + W, r'EX DE,HL'], lambda g: 'DE = &%s' % g[0]),
    ('a_var', [r'LD A,\(' + W + r'\)'], lambda g: 'A = v%s' % g[0]),
    ('a_const', [r'LD A,' + N], lambda g: 'A = &%s' % g[0]),
    ('store_a', [r'LD \(' + W + r'\),A'], lambda g: 'v%s = A' % g[0]),
    ('test_a', [r'OR A', r'JP (Z|NZ),' + W], lambda g: 'IF A %s 0 GOTO &%s' % ({'Z': '=', 'NZ': '<>'}[g[0]], g[1])),
    ('jump_cond', [r'JP (Z|NZ|C|NC),' + W], lambda g: 'IF %s GOTO &%s' % (g[0], g[1])),
    ('if_byte', [r'LD A,\(' + W + r'\)', r'LD E,A', r'LD A,' + N, r'CP E', r'JP (NZ|Z|C|NC),' + W],
     lambda g: 'IF NOT (&%s %s v%s) GOTO &%s' % (g[1], {'NZ': '=', 'Z': '<>', 'C': '>=', 'NC': '<'}[g[2]], g[0], g[3])),
    ('let_word_add', [r'LD HL,\(' + W + r'\)', r'LD BC,' + W, r'ADD HL,BC', r'LD \(' + W + r'\),HL'],
     lambda g: 'v%s = v%s + &%s' % (g[2], g[0], g[1])),
    ('let_word_sub', [r'LD HL,\(' + W + r'\)', r'LD BC,' + W, r'XOR A', r'SBC HL,BC', r'LD \(' + W + r'\),HL'],
     lambda g: 'v%s = v%s - &%s' % (g[2], g[0], g[1])),
    ('peek', [r'LD HL,\(' + W + r'\)', r'LD BC,' + W, r'ADD HL,BC', r'LD A,\(HL\)', r'LD \(' + W + r'\),A'],
     lambda g: 'v%s = PEEK(v%s + &%s)' % (g[2], g[0], g[1])),
    ('peek_word', [r'LD HL,\(' + W + r'\)', r'LD A,\(HL\)', r'INC HL', r'LD H,\(HL\)', r'LD L,A'],
     lambda g: 'HL = DEEK(v%s)' % g[0]),
    ('let_byte_add', [r'LD A,\(' + W + r'\)', r'LD C,' + N, r'ADD A,C', r'LD \(' + W + r'\),A'],
     lambda g: 'v%s = v%s + &%s' % (g[2], g[0], g[1])),
    ('let_byte_sub', [r'LD A,\(' + W + r'\)', r'LD C,' + N, r'SUB C', r'LD \(' + W + r'\),A'],
     lambda g: 'v%s = v%s - &%s' % (g[2], g[0], g[1])),
    ('let_byte_const', [r'LD A,' + N, r'LD \(' + W + r'\),A'], lambda g: 'v%s = &%s' % (g[1], g[0])),
    ('let_word_const', [r'LD HL,' + W, r'LD \(' + W + r'\),HL'], lambda g: 'v%s = &%s' % (g[1], g[0])),
    ('let_byte_copy', [r'LD A,\(' + W + r'\)', r'LD \(' + W + r'\),A'], lambda g: 'v%s = v%s' % (g[1], g[0])),
    ('let_word_copy', [r'LD HL,\(' + W + r'\)', r'LD \(' + W + r'\),HL'], lambda g: 'v%s = v%s   \' word' % (g[1], g[0])),
    ('poke_next_const', [r'LD A,' + N, r'LD \(DE\),A', r'INC DE'], lambda g: 'POKE DE+, &%s' % g[0]),
    ('poke_next_var', [r'LD A,\(' + W + r'\)', r'LD \(DE\),A', r'INC DE'], lambda g: 'POKE DE+, v%s' % g[0]),
    ('addr_of', [r'LD HL,\(' + W + r'\)', r'LD BC,' + W, r'ADD HL,BC', r'EX DE,HL'], lambda g: 'DE = v%s + &%s' % (g[0], g[1])),
    ('addr_const', [r'LD HL,' + W, r'LD BC,' + W, r'ADD HL,BC', r'EX DE,HL'], lambda g: 'DE = &%s + &%s' % (g[0], g[1])),
    ('poke', [r'LD \(DE\),A'], lambda g: 'POKE DE, A'),
    ('call', [r'CALL ' + W], lambda g: 'GOSUB &%s' % g[0]),
    ('goto', [r'JP ' + W], lambda g: 'GOTO &%s' % g[0]),
    ('return', [r'RET'], lambda g: 'RETURN'),
]

# longest sequences first, so that a statement is not cut into smaller ones
PATTERNS.sort(key=lambda p: -len(p[1]))


def disasm(m, lo, hi):
    out = []
    for i in zdis.dis(m, lo, hi):
        s = str(i)
        addr = int(s[:4], 16)
        text = s[6:29].strip()
        out.append((addr, text))
    return out


def match(ins, k):
    for name, regs, fmt in PATTERNS:
        if k + len(regs) > len(ins):
            continue
        groups = []
        for j, r in enumerate(regs):
            mm = re.fullmatch(r, ins[k + j][1])
            if not mm:
                break
            groups += [g for g in mm.groups() if g is not None]
        else:
            return name, len(regs), fmt(groups)
    return None


def run(m, lo, hi):
    ins = disasm(m, lo, hi)
    k, lines, covered, counts = 0, [], 0, {}
    while k < len(ins):
        r = match(ins, k)
        if r:
            name, n, text = r
            lines.append((ins[k][0], text, True)); covered += n; counts[name] = counts.get(name, 0) + 1; k += n
        else:
            lines.append((ins[k][0], ins[k][1], False)); k += 1
    return ins, lines, covered, counts


if __name__ == '__main__':
    m = open(sys.argv[1], 'rb').read()
    lo, hi = int(sys.argv[2], 16), int(sys.argv[3], 16)
    ins, lines, covered, counts = run(m, lo, hi)
    print('%d instructions, %d explained by %d patterns (%.0f %%)' % (len(ins), covered, len(PATTERNS), 100 * covered / len(ins)))
    print(sorted(counts.items(), key=lambda kv: -kv[1]))
    if '--list' in sys.argv:
        a, b = (int(x, 16) for x in sys.argv[sys.argv.index('--list') + 1:sys.argv.index('--list') + 3])
        for addr, text, ok in lines:
            if a <= addr < b:
                print('%04X  %s%s' % (addr, '' if ok else '    ; ', text))
