// Runs every recorded trace through sim/gameover.js, from the first pass only, and compares the game's
// memory after each pass (the regions of tools/sim.py and tools/sim2.py). See sim/check_js.py.
'use strict';
const fs = require('fs'), path = require('path');
const { Part1, Part2, REGIONS } = require('./gameover.js');
const dir = path.join(__dirname, '..', 'build', 'js_vectors');
let traces = 0, passes = 0, bad = 0;
for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.json')).sort()) {
  const t = JSON.parse(fs.readFileSync(path.join(dir, f)));
  const R = REGIONS[t.part];
  const skip = new Set(); for (const [a, n] of R.skip) for (let k = 0; k < n; k++) skip.add(a + k);
  const draws = [].concat(...t.passes.map(p => p.draws.map(d => d.slice())));
  const S = new (t.part === 1 ? Part1 : Part2)(Buffer.from(t.ram0, 'base64'), draws);
  let ok = true, i = 0;
  for (const p of t.passes) {
    const r = S.step(p.keys);
    if (p.menu) {
      const want = p.end ? 'end' : 'over';
      if (r !== want) { console.log(f, 'pass', i, 'outcome', r, 'game', want); ok = false; }
      break;
    }
    const g = Buffer.from(p.regions, 'base64');
    let o = 0; const diffs = [];
    for (const [a, n] of R.regions) {
      for (let k = 0; k < n; k++, o++) if (!skip.has(a + k) && S.m[a + k] !== g[o]) diffs.push([(a + k).toString(16), S.m[a + k], g[o]]);
    }
    if (diffs.length) { console.log(f, 'pass', i, p.keys, JSON.stringify(diffs.slice(0, 8))); ok = false; break; }
    i++; passes++;
  }
  traces++; if (!ok) bad++;
}
console.log(`${traces} traces, ${passes} passes followed exactly by the JavaScript from their first pass; ${bad} traces diverge`);
