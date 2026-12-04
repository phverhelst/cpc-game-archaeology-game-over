"""Records the whole set of traces the simulators are checked against (tools/pass_trace.py), from the
start states made by tools/play_state.py: build/traces/pt_*.pkl for part I, build/traces/p2t_*.pkl for
part II. Then:

    python3 tools/traces.py [WORKERS]
    python3 tools/sim.py build/traces/pt_*.pkl
    python3 tools/sim2.py build/traces/p2t_*.pkl
    python3 sim/check_js.py build/traces && node sim/check_js.js

Some traces start in another room, or set a few variables first, to reach what a short script cannot
(the guardian, the boss, an item): each entry says which. Game material: build/ only.
"""
import os, sys, pickle, subprocess
from multiprocessing import Pool
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)


def fire(n):
    return ','.join(['fire*1,-*1'] * n)


TOUR1 = 'up*30,down*40,up*10,%s,right*30,up+right*8,right*20,%s,down*10,left*40,up*30,grenade*1,-*20,left*30,%s' % (fire(25), fire(25), fire(25))
TOUR2 = '-*4,up*20,down*30,%s,right*30,grenade*1,-*3,grenade*1,-*3,up+right*8,right*25,%s,down*10,left*40,up*30,left*30,%s,right*20' % (fire(20), fire(20), fire(20))
LIVES2 = '6D66=9,6D70=0,6DD2=88'

P1 = [  # name, script, place (room,x,y) or None, pokes
    ('pt_a', 'right*30,fire*1,-*1,fire*1,-*1,up+right*10,right*60,grenade*1,-*20,left*20', None, ''),
    ('pt_walk', 'grenade*1,-*30,grenade*1,-*30,right*40,up+right*10,right*40,left*60,right*80,up*10,right*40', None, ''),
    ('pt_weapon', 'right*60,%s,grenade*1,-*20,grenade*1,-*30' % fire(100), '0,4,60', '6E7C=C'),
    ('pt_r1', '-*20,%s,right*20,up*3,right*30,%s' % (fire(60), fire(60)), '1,8,40', ''),
    ('pt_r3', '%s,left*10,%s,right*15,down*10,%s' % (fire(60), fire(60), fire(60)), '3,8,40', '7286=1'),
    ('pt_r2', 'right*40,up*20,right*30,down*20,left*30,up+right*10,-*40', '2,8,40', ''),
    ('pt_r11', 'right*20,up*30,down*30,right*30,up*30,left*20,down*40', '11,8,40', ''),
    ('pt_guard', '%s,right*80' % fire(200), '10,8,80', '7286=1'),
    ('pt_boss', '%s,grenade*1,-*30' % fire(200), '18,8,80', '7286=1'),
    ('pt_end', '-*80', '19,8,40', ''),
    ('pt_over', 'right*100', '0,4,60', '7276=1,72D8=A5,72BE=4'),
] + [('pt_t%d' % r, TOUR1, '%d,%d,30' % (r, {7: 5, 17: 5, 14: 36, 13: 46}.get(r, 8)), '7286=1')
     for r in (4, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16, 17)]

P2 = [
    ('p2t_a', '-*10,%s,right*40,grenade*1,-*5,grenade*1,up+right*8,right*40,%s,left*30' % (fire(20), fire(20)), None, ''),
    ('p2t_crate', '-*6,%s,left*4,%s' % (fire(60), fire(60)), '12,40,10', LIVES2),
    ('p2t_gear', '-*10,left*10,-*20,right*20', '16,34,10', LIVES2),
    ('p2t_barrier', 'right*40,-*10,left*10,right*30', '13,10,40', LIVES2),
    ('p2t_barrier2', 'right*40,-*20,right*40', '13,10,40', LIVES2 + ',6D74=1,6DB2=1'),
    ('p2t_spring', 'right*40,-*30', '8,40,40', LIVES2),
    ('p2t_energy', '-*30,right*10,-*20', '20,48,0', '6D66=9,6D70=0,6DD2=A0'),
    ('p2t_lift5', '-*350', '5,40,20', LIVES2),
    ('p2t_boss1C', fire(150), '22,4,40', LIVES2 + ',6E46=1C'),
    ('p2t_boss3A', fire(150), '22,4,40', LIVES2 + ',6E46=3A'),
    ('p2t_boss62', fire(150), '22,4,40', LIVES2 + ',6E46=62'),
    ('p2t_over', '-*60', '0,14,40', '6D70=0,6D66=1,6DD2=A5,6DAA=4'),
] + [('p2t_r%d' % r, TOUR2, '%d,14,40' % r, '6D66=9,6D70=0') for r in range(23)] \
  + [('p2t_dive%d' % r, 'right*70,left*70,-*20', '%d,14,40' % r, LIVES2 + ',6D6E=1') for r in (0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 14)]


def record(job):
    name, state, script, place, pokes = job
    out = 'build/traces/%s.pkl' % name
    if os.path.exists(out):
        return name + ' (kept)'
    args = [sys.executable, 'tools/pass_trace.py', state, script, out]
    if place or pokes:
        args.append(place or '-')
    if pokes:
        args.append(pokes)
    r = subprocess.run(args, capture_output=True, text=True)
    return (r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr) else name


if __name__ == '__main__':
    os.makedirs('build/traces', exist_ok=True)
    jobs = [(n, 'build/p1_joy.state', s, p, k) for n, s, p, k in P1] + \
           [(n, 'build/p2_joy.state', s, p, k) for n, s, p, k in P2]
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else os.cpu_count()) as pool:
        for line in pool.imap_unordered(record, jobs):
            print(line, flush=True)
