"""Writes the recorded traces (tools/pass_trace.py: build/pt_*.pkl for part I, build/p2t_*.pkl for part II)
as JSON for sim/check_js.js: the memory at the first pass, then for each pass the keys, the draws of the
random generator, and the compared regions of the game's memory at the next pass (game material: build/).

    python3 sim/check_js.py [DIR] && node sim/check_js.js      # DIR: build/traces (tools/traces.py) or build
"""
import base64, glob, json, os, pickle, sys, zlib
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
REG = {1: [(0x0092, 1), (0x0094, 1), (0x7274, 0x12C), (0x8000, 0xCF), (0x8A68, 0x73), (0x6E74, 0xFF)],
       2: [(0x0092, 1), (0x0094, 1), (0x6D60, 0x130), (0x89D6, 0x112), (0x2FB2, 0x200), (0x8360, 1)]}
import shutil
D = sys.argv[1] if len(sys.argv) > 1 else 'build/traces'
shutil.rmtree('build/js_vectors', ignore_errors=True)
os.makedirs('build/js_vectors', exist_ok=True)
n = 0
for path in sorted(glob.glob(D + '/pt_*.pkl') + glob.glob(D + '/p2t_*.pkl')):
    part = 2 if os.path.basename(path).startswith('p2') else 1
    tr = pickle.load(open(path, 'rb'))
    rams = [zlib.decompress(p['ram']) for p in tr]
    out = {'part': part, 'ram0': base64.b64encode(rams[0]).decode(), 'passes': []}
    for i in range(len(tr) - 1):
        regions = b''.join(rams[i + 1][a:a + k] for a, k in REG[part])
        out['passes'].append({'keys': tr[i]['keys'], 'draws': tr[i]['draws'], 'menu': bool(tr[i].get('menu')),
                              'end': bool(tr[i].get('end')), 'regions': base64.b64encode(regions).decode()})
    json.dump(out, open('build/js_vectors/%s.json' % os.path.basename(path)[:-4], 'w'))
    n += 1
print(n, 'traces written to build/js_vectors/')
