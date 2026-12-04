// Plays a few hundred passes of each part with sim/gameover.js alone and writes the frames' pens to
// build/render_test.json, for a look (tools: python3 sim/test_render.py). Game material: build/ only.
'use strict';
const fs = require('fs');
const G = require('./gameover.js');
const data = JSON.parse(fs.readFileSync('build/sim_data.json'));
const out = {};
for (const part of [1, 2]) {
  const S = new (part === 1 ? G.Part1 : G.Part2)(Buffer.from(data[part].ram, 'base64'), null, 4);
  G.newGame(S, part);
  const frames = [];
  const script = [['right', 40], ['fire', 1], [null, 1], ['fire', 1], [null, 1], ['up', 8], ['right', 60], ['grenade', 1], [null, 15], ['right', 60], ['left', 20]];
  let room = -1, pic = null, r = 'play';
  for (const [k, n] of script) for (let i = 0; i < n && r === 'play'; i++) {
    r = S.step(k ? k.split('+') : []);
    if (S.room() !== room) { room = S.room(); pic = G.buildRoom(S.m, part, room, null); }
    if (frames.length < 400 && i % 2 === 0) frames.push(Buffer.from(G.pens(pic, S, part)).toString('base64'));
  }
  out[part] = { pal: data[part].pal, frames, room: S.room(), lives: S.lives(), score: S.score(), energy: S.energy(), r };
  console.log('part', part, 'room', S.room(), 'lives', S.lives(), 'score', S.score(), 'energy', S.energy(), r, frames.length, 'frames');
}
fs.writeFileSync('build/render_test.json', JSON.stringify(out));
