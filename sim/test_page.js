// Runs build/gameover_sim.html under Node with a fake DOM: both parts, a few hundred passes each with
// keys held, to check that the page itself plays (no exception, the screen drawn, the HUD updated).
'use strict';
const fs = require('fs'), vm = require('vm');
const html = fs.readFileSync(process.argv[2] || 'build/gameover_sim.html', 'utf8');
const code = html.slice(html.indexOf('<script>') + 8, html.lastIndexOf('</script>'));
const els = {}, listeners = {};
const el = id => els[id] || (els[id] = { id, textContent: '', innerHTML: '', style: {}, classList: { toggle() {} }, onclick: null,
  getContext: () => ({ createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }), putImageData(d) { el('cv').frames = (el('cv').frames || 0) + 1; el('cv').last = d; } }) });
let tick = null;
const mapCanvases = () => [...(el('map').innerHTML.matchAll(/data-r="(\d+)"/g))].map(m => el('map' + m[1]) && Object.assign(el('map' + m[1]), { dataset: { r: m[1] } }));
const ctx = {
  document: { getElementById: el, querySelectorAll: q => (q === '#map canvas' ? mapCanvases() : []) }, atob: s => Buffer.from(s, 'base64').toString('latin1'),
  addEventListener: (t, f) => (listeners[t] = f), setInterval: f => (tick = f), Date, Math, Uint8Array, Uint8ClampedArray, Set, console,
};
vm.createContext(ctx);
vm.runInContext(code, ctx);
const press = k => listeners.keydown({ key: k, preventDefault() {} }), release = k => listeners.keyup({ key: k });
for (const part of [1, 2]) {
  els['b' + part].onclick();
  const plan = [['ArrowRight', 40], [' ', 1], [null, 1], [' ', 1], [null, 1], ['ArrowUp', 6], ['ArrowLeft', 30], ['x', 1], [null, 20], ['ArrowRight', 100]];
  let n = 0;
  for (const [k, c] of plan) { if (k) press(k); for (let i = 0; i < c; i++) { tick(); n++; } if (k) release(k); }
  // the visiting options and the map: invulnerable, then a jump to the last room but one, and walk
  el('o-invul').checked = true; el('o-energy').checked = true;
  const maps = mapCanvases(); maps[maps.length - 2].onclick();
  const room = el('h-room').textContent, livesBefore = el('h-lives').textContent;
  press('ArrowRight'); for (let i = 0; i < 150; i++) tick(); release('ArrowRight');
  console.log('  map', maps.length, 'rooms; teleported to', room, '(lives ' + livesBefore + '); after 150 passes: room', el('h-room').textContent, 'lives', el('h-lives').textContent, 'message', JSON.stringify(el('msg').innerHTML));
  el('o-invul').checked = false; el('o-energy').checked = false;
  const d = el('cv').last.data; let lit = 0; for (let i = 0; i < d.length; i += 4) if (d[i] | d[i + 1] | d[i + 2]) lit++;
  fs.writeFileSync('build/page_frame' + part + '.rgba', Buffer.from(el('cv').last.data));
  console.log('part', part, n, 'ticks,', el('cv').frames, 'frames drawn, room', el('h-room').textContent, 'score', el('h-score').textContent,
              'lives', el('h-lives').textContent, 'lit pixels', lit, 'message:', JSON.stringify(el('msg').innerHTML || el('msg').textContent));
}
