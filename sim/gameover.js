// Game Over, both parts, in JavaScript: tools/sim.py (with tools/enemy_model.py) and tools/sim2.py, ported
// statement by statement, on the game's own memory layout. Checked against the same recorded traces
// as the Python simulators (sim/check_js.py, sim/check_js.js). No game data in this file: the memory
// images come from your own copy of the game (sim/build_sim.py).
'use strict';

function div(a, c) {                                   // &7820: restoring division, the quotient
  let l = a & 255, A = 0, cy = 0, r;
  for (let i = 0; i < 8; i++) {
    const nc = l >> 7; l = ((l << 1) | cy) & 255; cy = nc;
    r = A + A + cy; cy = r >> 8; A = r & 255;
    r = A - c - cy; cy = r < 0 ? 1 : 0; A = r & 255;
    if (cy) { cy = A + c > 255 ? 1 : 0; A = (A + c) & 255; }
    cy ^= 1;
  }
  return ((l << 1) | cy) & 255;
}

class Mem {
  constructor(ram) { this.m = Uint8Array.from(ram); }
  g(a) { return this.m[a & 0xFFFF]; }
  s(a, v) { this.m[a & 0xFFFF] = v & 255; }
  w(a) { return this.m[a & 0xFFFF] | (this.m[(a + 1) & 0xFFFF] << 8); }
  sw(a, v) { this.m[a & 0xFFFF] = v & 255; this.m[(a + 1) & 0xFFFF] = (v >> 8) & 255; }
}

// ---- the room builder (tools/room_model.py) ----------------------------------------------------------
const PARTS = {
  1: { block_table: 0x8730, block_reloc: 0x3450, room_table: 0x82B8, room_reloc: 0x2C4E, mirror_from: 0x60, end_box: null },
  2: { block_table: 0x8730, block_reloc: 0x4732, room_table: 0x8278, room_reloc: 0x3EEE, mirror_from: 0x4C, end_box: [1, 0x68, 0xF8, 8, 8] },
};
const W = 60, H = 112;
function mirror(b) { return ((b & 0xAA) >> 1) | ((b & 0x55) << 1); }

function buildRoom(ram, part, r, written) {          // ram: a Uint8Array; returns the picture (60 x 112 bytes)
  const P = PARTS[part];
  const e = P.room_table + 3 * r;
  const rec = (((ram[e] | ram[e + 1] << 8) + P.room_reloc)) & 0xFFFF;
  const end = rec + ram[e + 2];
  const buf = new Uint8Array(W * H);
  const draw = (a, h, w, y, x, flip) => {
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      let b = ram[(a + 2 + j * w + (flip ? w - 1 - i : i)) & 0xFFFF];
      if (flip) b = mirror(b);
      const yy = y + j, xx = x + i;
      if (b && yy >= 0 && yy < H && xx >= 0 && xx < W) buf[yy * W + xx] = b;
    }
  };
  const block = (n) => {
    const t = P.block_table + n;
    const a = ((ram[t] | ram[t + 1] << 8) + P.block_reloc) & 0xFFFF;
    return [a, ram[a], ram[a + 1]];
  };
  let p = rec;
  while (p !== end) {
    let y = ram[p], x = ram[p + 1], n = ram[p + 2];
    const kind = ram[p + 3];
    y = y > 0x7F ? y - 256 : y; x = x > 0x7F ? x - 256 : x;
    const flip = n >= P.mirror_from;
    if (flip) n -= P.mirror_from;
    let [a, h, w] = block(n);
    if (kind <= 0xFB) {
      draw(a, h, w, y, x, flip);
      if (written) written.push([[kind, ram[p], ram[p + 1], h, w], kind !== 0]);
      p += 4; continue;
    }
    const count = ram[p + 4], typ = ram[p + 5];
    draw(a, h, w, y, x, flip);
    const box = [typ, ram[p], ram[p + 1], h, w];
    let v = 1;
    for (;;) {
      h = ram[a]; w = ram[a + 1];
      const size = 2 + h * w;
      if (kind === 0xFC || kind === 0xFD) { x += w; box[4] = (count * w) & 0xFF; }
      else { y += h; box[3] = (count * h) & 0xFF; }
      if (kind === 0xFD || kind === 0xFF) a += size;
      draw(a, ram[a], ram[a + 1], y, x, flip);
      v += 1;
      if (!(v < count)) break;
    }
    if (written) written.push([box, typ !== 0]);
    p += 6;
  }
  if (P.end_box && written) written.push([P.end_box, true]);
  return buf;
}

// ---- shared machinery --------------------------------------------------------------------------------
class Base {
  constructor(ram, draws, frames) {
    this.mem = new Mem(ram); this.m = this.mem.m;
    this.draws = draws || null; this.frames = frames === undefined ? 4 : frames;
    this.drawn = [];                                  // the enemies' sprites of the pass, for the page
  }
  g(a) { return this.m[a & 0xFFFF]; }
  s(a, v) { this.m[a & 0xFFFF] = v & 255; }
  w(a) { return this.mem.w(a); }
  sw(a, v) { this.mem.sw(a, v); }
  draw() {                                            // &76B7
    if (this.draws) {
      const d = this.draws.shift();
      this.sw(0x012C, (d[0] * 41) & 0x7FFF);
      return d[1];
    }
    const seed = (this.w(0x012C) * 41) & 0x7FFF;
    this.sw(0x012C, seed);
    return seed & 255;
  }
  collide(lst, stride, only) {                        // &8502, &8336
    stride = stride || 5;
    const y = this.g(0x64), x = this.g(0x65), h = this.g(0x6C), w = this.g(0x6E);
    this.sw(0x68, 0xFFFF);
    let a = lst;
    while (this.g(a) !== 0xFF) {
      const t = this.g(a);
      if (t !== 0 && (only === undefined || only === null || t === only)) {
        this.s(0x68, this.g(0x68) + 1);
        const by = this.g(a + 1), bx = this.g(a + 2);
        let ok = by >= y ? ((by - y) & 255) < h : ((y - by) & 255) < this.g(a + 3);
        if (ok) ok = bx >= x ? ((bx - x) & 255) < w : ((x - bx) & 255) < this.g(a + 4);
        if (ok) { this.sw(0x6A, a); return a; }
      }
      a += stride;
    }
    this.sw(0x68, 0xFFFF);
    return null;
  }
  at(y, x, h, w) {
    this.s(0x64, y); this.s(0x65, x);
    if (h !== undefined && h !== null) this.sw(0x6C, h);
    if (w !== undefined && w !== null) this.sw(0x6E, w);
  }
  clear(a, n) { for (let k = 0; k < n; k++) this.s(a + k, 0); }
  advance() { if (!this.draws) this.sw(0x012C, (this.w(0x012C) + this.frames) & 0xFFFF); }
}

// hits() of tools/player_model.py: a box list in memory, without touching the parameter block
function hitsList(S, a, y, x, h, w) {
  y &= 255; x &= 255;
  let n = 0;
  while (S.g(a) !== 0xFF && n < 64) {
    const t = S.g(a), by = S.g(a + 1), bx = S.g(a + 2), bh = S.g(a + 3), bw = S.g(a + 4);
    n++;
    let ok = t !== 0;
    if (ok) ok = by >= y ? (by - y) < h : ((y - by) & 255) < bh;
    if (ok) ok = bx >= x ? (bx - x) < w : ((x - bx) & 255) < bw;
    if (ok) return [t, by, bx, bh, bw];
    a += 5;
  }
  return null;
}

// =====================================================================================================
// Part I
// =====================================================================================================
const TABLE = 0x8032, SHOTS = 0x80C3, FRAME = 146;

class Part1 extends Base {
  rand() { const v = this.draw(); this.s(0x72EC, v); return v; }
  sound(n) { this.sw(0x0064, n); }
  damage(n) { if (this.g(0x7286) === 0) this.s(0x72BE, this.g(0x72BE) + n); }
  roomBoxes() { return this.collide(0x8064); }
  enemiesHit() { this.s(0x8062, 0xFF); return this.collide(0x8032, 12); }

  // -- enemies (tools/enemy_model.py) --
  puff() {
    for (let a = 0x8A7A; a < 0x8AA0; a += 4)
      if (this.g(a) === 0) { this.s(a, 1); this.s(a + 1, this.g(0x64)); this.s(a + 2, this.g(0x65)); this.s(a + 3, this.g(0x72DE)); return a; }
    return 0x8AA2;
  }
  explosion(puffs, dy, dx) {
    if (dy === undefined) { dy = 0x1E; dx = 0x28; }
    this.s(0x7340, dy); this.s(0x7342, dx);
    const y0 = (this.g(0x64) - 4) & 255, x0 = (this.g(0x65) - 2) & 255;
    this.s(0x734C, y0); this.s(0x734E, x0);
    const n = Math.max(1, puffs);
    for (let i = 0; i < n; i++) {
      this.s(0x64, div(this.rand(), dy) + y0);     // &7820: a divisor of 0 gives 255
      this.s(0x65, div(this.rand(), dx) + x0);
      const a = this.puff();
      if (!(this.g(0x72EC) > 0x32)) this.s(a, 2);
    }
  }
  kill(e, puffs) {
    if (puffs === undefined) puffs = 3;
    this.sw(0x727E, this.w(0x727E) + this.g(e + 5) + 1);
    this.s(e, 0);
    this.s(0x729E, this.g(0x729E) - 1);
    this.s(0x64, this.g(e + 1)); this.s(0x65, this.g(e + 2));
    this.explosion(puffs);
    this.sound(1);
  }
  enemyShot(y, x, dx, kind, sprite) {
    for (const a of [SHOTS, SHOTS + 4, SHOTS + 8]) {
      if (this.g(a) === 0) {
        this.s(a, 2 * dx); this.s(a + 1, y + 9); this.s(a + 2, x + this.g(0x8316 + 2 * kind + 1)); this.s(a + 3, sprite);
        if (dx > 0xF0) this.s(a + 2, x);
        this.sound(2);
        return true;
      }
    }
    return false;
  }
  move() {
    const px = this.g(0x92), py = this.g(0x94);
    this.s(0x7328, 0);
    this.drawn = [];
    for (const e of [TABLE, TABLE + 12, TABLE + 24, TABLE + 36]) {
      if (this.g(e) <= 2) continue;
      let state = this.g(e + 9), mode = this.g(e + 8), anim = this.g(e + 7);
      let y = this.g(e + 1), dx = this.g(e + 6);
      const kind = this.g(e + 5);
      let x = (this.g(e + 2) + dx) & 255;
      const left = dx > 0xF0 ? 2 : 0;
      let sprite = 0x4FE8 + this.w(0x830A + kind * 4 + left);
      this.s(0x730A, kind); this.s(0x7330, left);
      if (kind === 5) {
        [x, dx, anim, mode, state, sprite] = this.bossPart(e, y, x, dx, anim, mode, state);
        y = this.w(0x7310) & 255;
      } else if (kind <= 1) {
        this.s(0x7334, 0);
        if (anim === 2 * kind + 6) dx = (-dx) & 255;
        let done = false;
        if (anim) {
          sprite = 0x4FE8 + this.w(0x8278 + 0x20 * kind + mode + anim);
          anim += 2;
          if (anim === 2 * kind + 0x0C) { anim = 0; done = true; }
        }
        if (!done) {
          let keep = 1;
          if (kind === 0) {
            y = (y + 2) & 255;
            if (!(((py - 8) & 255) >= y)) y = (y - 4) & 255;
            if (dx > 0x78) { if (!(((px + 0x0C) & 255) < x)) keep = 0; }
            else if (!(((px - 0x0C) & 255) >= x) && x <= 0x3C) keep = 0;
          } else if (this.rand() <= 3) keep = 0;
          this.s(0x7336, keep);
          if (anim === 0 && keep === 0 && state === 4) {
            anim = 2; mode = (7 * left) & 255; state = 5;
            this.enemyShot(y, x, dx, kind, 0);
          }
        }
      } else {
        if (this.rand() <= 0x1E) { this.s(0x7334, 0x1C); this.enemyShot(y, x, dx, kind, 0x1C); }
        if (state <= 3) {
          sprite = 0x4FE8 + 0x9C4 + Math.floor(state / 2) * FRAME;
          state += 1;
          x = (x - dx) & 255;
        } else {
          sprite = (sprite + FRAME * anim) & 0xFFFF;
          anim += 1;
          if (anim === 2) anim = 0;
          if (!(4 >= x)) {
            dx = 1;
            if (!(px >= x)) dx = 0xFF;
            if (mode === 1) dx = (-dx) & 255;
            const ahead = (3 * dx) & 255;
            this.s(0x7338, ahead);
            const b = hitsList(this, 0x8064, y, (x + 3 + ahead) & 255, 0x18, 1);
            if (b !== null && !(2 < b[0])) x = (x - dx) & 255;
            if (hitsList(this, 0x8064, y, (x + 3 + ahead) & 255, 0x1C, 1) === null) x = (x - dx) & 255;
            if (this.g(0x72EC) > 0xF0) mode = (-mode) & 255;
          }
        }
      }
      if (kind !== 5 && 0x3A < x && x <= 0xFA) { this.s(e, 0); this.s(0x729E, this.g(0x729E) - 1); }
      this.s(e + 6, dx); this.s(e + 7, anim); this.s(e + 8, mode); this.s(e + 9, state);
      this.s(0x7310, y); this.s(0x7312, x); this.s(0x7314, dx);
      this.s(0x732A, state); this.s(0x732E, anim);
      if (kind === 5) this.sw(0x732C, mode); else this.s(0x732C, mode);
      this.drawn.push([y, x, sprite]);
      const h = this.g(sprite), w = this.g(sprite + 1);
      if (hitsList(this, 0x80AF, y, x, h, w) !== null) {
        if (state > 3) { this.sw(0x6A, e); this.s(0x72D4, 3); this.damage(3); this.kill(e); }
        if (kind === 5) this.hurtPlayer();
      }
      this.s(e + 1, y); this.s(e + 2, x);
    }
  }
  bossPart(e, y, x, dx, anim, mode, state) {
    const px = this.g(0x92);
    this.sw(0x732C, mode);
    if (this.g(0x7328) === 0) { this.bullets(); this.s(0x7328, 1); }
    const sprite = (0x4FE8 + 0x0FCE + Math.floor(anim / 2) * 0x182) & 0xFFFF;
    if (state === 0) { anim += 1; if (anim === 6) anim = 0; }
    this.sw(0x7318, e + 1);
    if (this.rand() <= 0x50) this.aimedShot();
    if (state === 1) {
      y = (y + this.g(0x8300 + mode)) & 255;
      mode += 1;
      if (mode === 4) { state = 2; anim = 6; dx = 2; }
      if (mode === 9) { state = 0; mode = 0; dx = 0xFF; anim = 0; }
    }
    if (state === 0 && !(((div(this.g(0x72EC), 0x16) + px) & 255) < x)) { state = 1; anim = 5; }
    if (x > 0x28 && mode === 4) state = 1;
    this.s(e + 8, mode);
    this.sw(0x7310, y);
    return [x, dx, anim, mode, state, sprite];
  }
  aimedShot() {
    for (const a of [0x8ACC, 0x8AD1, 0x8AD6]) {
      this.sw(0x6E, a);
      if (this.g(a) !== 0) continue;
      const px = this.g(0x92), py = this.g(0x94);
      let tx = (px + 3) & 255, ty = (py + 0x0C) & 255;
      if (py > 0x70) ty = 0;
      if (px > 0x64) tx = 0;
      const src = this.w(0x7318);
      const sx = (this.g(src + 1) + 3) & 255, sy = (this.g(src) + this.g(0x7316)) & 255;
      let ddx = (tx - sx) & 255, ddy = (ty - sy) & 255, sgx = 1, sgy = 1;
      if (tx < sx) { ddx = sx - tx; sgx = 0xFE; }
      if (ty < sy) { ddy = sy - ty; sgy = 0xFE; }
      const r = this.rand();
      let step = div(ddy, ddx), side = 1;
      if (step <= 3) { step = (step * 2) & 255; side = 2; }
      if (step > 5) { step = 5; side = 0; if (r <= 0x78) side = 1; }
      step = (div(r, 0x64) + step) & 255;
      [1, sy, sx, step * sgy, side * sgx].forEach((v, k) => this.s(a + k, v));
      [[0x7358, tx], [0x735A, ty], [0x735C, sx], [0x735E, sy], [0x7360, ddx], [0x7362, ddy],
       [0x7364, sgx], [0x7366, sgy], [0x7368, step], [0x736A, side]].forEach(([v, val]) => this.s(v, val));
      this.s(0x7296, 0);
      this.sound(2);
      return;
    }
  }
  bullets() {
    this.s(0x72DE, 3);
    for (const a of [0x8ACC, 0x8AD1, 0x8AD6]) {
      this.sw(0x7E, a);
      if (this.g(a) === 0) continue;
      let y = this.g(a + 1), x = this.g(a + 2);
      this.s(0x64, y); this.s(0x65, x);
      this.bulletHit(a);
      y = (y + this.g(a + 3)) & 255; x = (x + this.g(a + 4)) & 255;
      this.s(0x735E, y); this.s(0x735C, x);
      if (x > 0x3C) this.s(a, 0);
      if (y > 0x70) this.s(a, 0);
      this.s(a + 1, y); this.s(a + 2, x);
    }
  }
  bulletHit(a) {
    if (hitsList(this, 0x80AF, this.g(0x64), this.g(0x65), 8, 3) !== null) {
      this.puff(); this.s(a, 0); this.damage(1); this.s(0x7296, 0); this.sound(1);
      return true;
    }
    return false;
  }
  hurtPlayer() {
    this.s(0x64, this.g(0x94)); this.s(0x65, this.g(0x92));
    this.s(0x72D4, 3); this.s(0x72DE, 3);
    this.damage(3);
    this.explosion(3);
  }
  guardian() {
    if (this.g(0x7284) === 0) return;
    this.s(0x83C4, 0x70); this.sw(0x83B7, 0x1A40);
    if (this.g(0x731E) > 0x13) {
      this.s(0x64, this.g(0x731C)); this.s(0x65, this.g(0x731A));
      this.s(0x72D4, 4); this.s(0x72DE, 3); this.s(0x7340, 4); this.s(0x7342, 0x1B);
      this.explosion(4, 4, 0x1B);
      this.s(0x731E, this.g(0x731E) + 1);
      if (this.g(0x731E) === 0x23) this.s(0x7284, 0);
      return;
    }
    this.bullets();
    if (this.rand() <= 0x50) this.aimedShot();
    const j = this.g(0x731E);
    if (j) {
      this.s(0x731C, this.g(0x731C) + this.g(0x8300 + j - 1));
      this.s(0x731A, this.g(0x731A) - this.g(0x734A));
      this.s(0x731E, j + 1);
      if (j + 1 === 0x0A) { this.s(0x83C4, 0x78); this.sw(0x83B7, 0x1950); this.s(0x731E, 0); this.s(0x7296, 5); this.sound(1); }
    }
    const e = this.w(0x7318);
    this.s(e, this.g(0x731C)); this.s(e + 1, this.g(0x731A));
    this.s(0x64, (this.g(0x731C) + 0x18) & 255); this.s(0x65, this.g(0x731A));
    this.s(0x7284, this.g(0x7284) + 1);
    if (this.g(0x7284) === 8) this.s(0x7284, 1);
    if (this.rand() <= 0x28 && this.g(0x731E) === 0) {
      this.s(0x731E, 1);
      this.s(0x734A, div(this.rand(), 0x55));
      if (this.g(0x731A) <= 0x23) this.s(0x734A, -this.g(0x734A));
    }
    this.s(0x6C, 0x38); this.s(0x6E, 0x0C);
    if (hitsList(this, 0x80AF, this.g(0x64), this.g(0x65), 0x38, 0x0C) !== null) this.hurtPlayer();
  }
  guardianHit(e) {
    this.s(0x7320, this.g(0x7320) + 1);
    if (this.g(0x7320) === 0x28) {
      this.s(0x7274, 0x0A);
      this.sw(0x727E, this.w(0x727E) + 1000);
      this.s(this.w(0x72E6), 0xFF);
      this.s(0x7278, 1);
      this.s(0x731E, 0x14);
      this.kill(e, this.g(0x72D4));
    }
  }
  bossHit(e) {
    this.s(e + 10, this.g(e + 10) + 1);
    if (this.g(e + 10) === 0x14) {
      this.sw(0x727E, this.w(0x727E) + 0x2EE);
      this.s(0x727C, this.g(0x727C) - 1);
      this.s(e, 0);
      this.s(0x64, this.g(e + 1)); this.s(0x65, this.g(e + 2));
      this.s(0x72DE, 3); this.s(0x72D4, 0x0A);
      this.explosion(0x0A, 7, this.g(0x7342));
      if (this.g(0x727C) === 0) this.s(this.w(0x72E6), 0);
    }
  }
  spawn() {
    this.s(0x73A0, 1);
    const first = this.g(0x730E);
    let p = 0x6F74 + this.g(0x6E60 + this.g(0x7294));
    this.sw(0x7308, p);
    if (this.g(0x729E) === 4) return;
    for (;;) {
      const kind = this.g(p + 1);
      let prob = this.g(p);
      this.sw(0x730A, kind); this.sw(0x730C, prob);
      if (prob === 0xFF) return;
      if (first) { prob = (prob + 100) & 0xFFFF; this.sw(0x730C, prob); this.special(p, kind); }
      if (!(kind > 2)) { if (!((prob & 255) < this.rand())) this.newEnemy(p, kind, first); }
      p += 2;
      if (kind > 1) p += 2;
      this.sw(0x7308, p);
    }
  }
  newEnemy(p, kind, first) {
    let e = TABLE, found = false;
    for (; e < TABLE + 48; e += 12) { this.sw(0x78, e); if (this.g(e) === 0) { found = true; break; } }
    if (!found) return false;
    this.s(e + 9, 4);
    let y, x, dx;
    if (kind === 2) { y = this.g(p + 2); x = this.g(p + 3); dx = 0xFF; if (!first) this.s(e + 9, 0); }
    else {
      this.rand();
      dx = kind + 1; x = 0xFA;
      if (!(this.rand() > 0x80)) { dx = 0xFF - kind; x = 0x38; }
      y = (Math.floor(this.rand() / 0x17) * 8) & 255;
      if (first) x = Math.floor(this.rand() / 7) + 0x0A;
    }
    this.sw(0x7310, y); this.sw(0x7312, x); this.sw(0x7314, dx);
    [3, y, x, 0, 0, kind, dx, 0, 0xFF].forEach((v, k) => this.s(e + k, v));
    this.s(0x729E, this.g(0x729E) + 1);
    this.s(e + 3, this.g(0x8316 + 2 * kind)); this.s(e + 4, this.g(0x8317 + 2 * kind));
    return true;
  }
  special(p, kind) {
    if (kind === 4 && this.g(0x7278) === 0) {
      this.walls();
      this.s(0x7316, 0x28); this.s(0x7284, 1);
      this.newEnemy(p, kind, true);
      const e = this.w(0x78);
      this.sw(0x7318, e + 1);
      [2, 0x24, 0x2D, 0x48, 0x0D].forEach((v, k) => this.s(e + k, v));
      this.sw(0x731A, this.g(p + 3)); this.sw(0x731C, this.g(p + 2)); this.sw(0x731E, 0); this.sw(0x7320, 0);
    }
    if (kind === 5) {
      this.walls();
      this.s(0x729E, 4); this.s(0x7316, 8);
      for (const [e, x, mode] of [[TABLE, 0x3A, 0], [TABLE + 12, 0x87, 2], [TABLE + 24, 0x64, 4]])
        [5, 0x3C, x, 0x30, 8, 5, 0xFF, mode, 0, 0, 0, 0].forEach((v, k) => this.s(e + k, v));
      this.s(TABLE + 36, 0);
    }
  }
  walls() {
    this.s(0x92, 0);
    const a = this.w(0x72E6);
    [1, 0, 0x3E, 0x70, 2, 1, 0, 0xFE, 0x70, 2, 0xFF].forEach((v, k) => this.s(a + k, v));
  }
  enemyShots() {
    this.s(0x72DE, 3);
    for (const a of [SHOTS, SHOTS + 4, SHOTS + 8]) {
      const dx = this.g(a);
      this.s(0x733A, dx);
      if (dx === 0) continue;
      const y = this.g(a + 1);
      let x = this.g(a + 2);
      this.s(0x64, y); this.s(0x65, x);
      this.bulletHit(a);
      x = (x + dx) & 255;
      this.s(0x733C, x); this.s(a + 2, x);
      if (x > 0x3C) this.s(a, 0);
    }
  }

  // -- the main loop (tools/sim.py) --
  step(keys) {
    const k = new Set(keys || []);
    this.advance();
    if (this.g(0x729C)) this.platforms();
    if (this.g(0x7282)) return this.dying();
    if (this.g(0x72A8) === 0) this.fall();
    this.s(0x72AA, 0);
    if (k.has('right') && !this.g(0x72A8)) { this.s(0x72AA, 2); this.sw(0x72AC, 0); this.walk(); }
    if (k.has('left') && !this.g(0x72A8)) { this.s(0x72AA, 0xFE); this.sw(0x72AC, 0x248); this.walk(); }
    if (k.has('fire') && !(this.g(0x72AE) || this.g(0x72A8))) this.fire();
    this.s(0x72A6, this.g(0x7294));
    const x = this.g(0x92);
    if (0x39 < x && x <= 0x80) { this.s(0x92, 0xFE); this.s(0x7294, this.g(0x7294) + 1); return this.enterRoom(); }
    if (0x80 < x && x <= 0xFD) { this.s(0x92, 0x38); this.s(0x7294, this.g(0x7294) - 1); return this.enterRoom(); }
    if (k.has('grenade') && !(this.g(0x72A2) || this.g(0x72A8)) && this.g(0x727A)) this.throwGrenade();
    if (k.has('up') && !this.g(0x728E)) { this.s(0x72B6, 0xFC); this.s(0x72B8, 0); this.sw(0x6C, 0x10); this.upDown(); }
    this.s(0x728A, 6); this.s(0x72BA, 0); this.sw(0x72BC, this.w(0x7290));
    if (k.has('down') && !this.g(0x728E)) { this.s(0x72B6, 4); this.s(0x72B8, 0x10); this.sw(0x6C, 8); this.upDown(); }
    this.s(0x72AE, k.has('fire') ? 1 : 0);
    if (0x62 < this.g(0x94) && this.g(0x94) <= 0xB4) this.loseLife();
    return this.afterMoves(true);
  }
  afterMoves(drain) {
    if (drain && this.g(0x72BE)) this.drain();
    if (this.g(0x728E)) this.jump();
    if (this.w(0x7298)) this.turret();
    if (this.g(0x7294) === 0x0A) this.guardian();
    if (this.g(0x72A0)) this.energyCapsule();
    if (this.g(0x72A2)) this.grenade();
    this.s(0x72C0, 8 * this.g(0x72BA));
    [1, this.g(0x72C0) + this.g(0x94) + 1, this.g(0x92) + 1, 0x15 - this.g(0x72C0), 4, 0xFF].forEach((v, k) => this.s(0x80AF + k, v));
    if (this.g(0x7286)) this.shield();
    this.sw(0x66, (0x673E + this.w(0x72BC) + this.w(0x7292)) & 0xFFFF);
    this.enemyShots(); this.spawn(); this.move(); this.shots(); this.puffs();
    return 'play';
  }
  fall() {
    this.s(0x72C8, 1);
    this.at(this.g(0x94) + 0x18, this.g(0x92), 3, 6);
    const b = this.roomBoxes();
    if (b === null) { this.s(0x94, this.g(0x94) + 4); return; }
    this.s(0x72D2, this.g(b));
    if (this.g(b) <= 2) { this.s(0x94, this.g(b + 1) - 0x18); this.s(0x72C8, 0); this.s(0x728E, 0); return; }
    this.touch();
    this.s(0x94, this.g(0x94) + 4);
  }
  walk() {
    this.sw(0x7292, this.w(0x72AC));
    if (!(this.g(0x728E) | this.g(0x72BA) | this.g(0x72C8))) {
      this.sw(0x7290, this.w(0x7290) + 0x92);
      if (this.w(0x7290) > 0x12C) this.sw(0x7290, 0);
    }
    if (this.g(0x728E)) return;
    this.wall();
    if (!(this.g(0x72C8) | this.g(0x72BA) | this.g(0x72CA))) this.s(0x92, this.g(0x92) + this.g(0x72AA));
  }
  wall() {
    this.s(0x728C, this.g(0x72AA) === 2 ? 6 : 0xFE);
    this.at(this.g(0x94) + 4, this.g(0x92) + this.g(0x728C), 0x10, 2);
    const b = this.roomBoxes();
    this.s(0x72CA, 0);
    if (b !== null) {
      this.s(0x72D2, this.g(b));
      if (this.g(b) <= 2) this.s(0x72CA, 1); else this.touch();
    }
  }
  touch() {
    const t = this.g(0x72D2);
    if (t === 0x0C) { this.s(0x7288, 4); this.take(); this.sound(0); }
    else if (t === 0x0A) { this.take(); this.s(0x727A, this.g(0x727A) + 3); this.s(0x73A0, 0); this.sound(0); }
    else if (t === 0x0B) { this.s(0x72C6, 0); this.s(0x72C4, 1); this.s(0x72C2, 0); this.s(0x7286, 1); this.take(); this.sound(0); }
    else if (t === 0x0D) {
      this.s(0x72D4, 5);
      const a = this.w(0x6A);
      this.s(0x64, this.g(a + 1)); this.s(0x65, this.g(a + 2));
      this.explosion(this.g(0x72D4));
      this.take(); this.loseLife(); this.sound(1);
    } else this.capsule();
  }
  capsule() {
    if (this.g(0x72D2) === 9) { this.refill(); this.s(0x72A0, 0); this.s(this.w(0x72D6), 0); this.sound(0); }
  }
  refill() { this.s(0x72D8, 0x88); this.s(0x72BE, 0); }
  take() {
    const p = this.w(0x729A);
    this.s(p - 1, 0); this.s(p + 7, 0); this.s(this.w(0x72D6), 0);
    this.sw(0x729A, 0);
  }
  head() {
    this.at(this.g(0x94), this.g(0x92), 4, 6);
    const b = this.roomBoxes();
    if (b !== null) { this.s(0x72D2, this.g(b)); if (this.g(b) === 1) { this.s(0x728E, 0); return; } }
    this.capsule();
  }
  jump() {
    this.s(0x72CC, this.g(0x82F4 + this.w(0x728E)));
    this.s(0x94, this.g(0x72CE) - this.g(0x72CC));
    this.s(0x728E, this.g(0x728E) + 1);
    if (this.g(0x728E) === 10) this.s(0x728E, 0);
    if (this.g(0x728E) <= 4) this.head();
    this.s(0x72AA, this.g(0x72D0));
    this.wall();
    if (!this.g(0x72CA)) this.s(0x92, this.g(0x92) + this.g(0x72D0));
  }
  ladder() {
    this.at(this.g(0x94) + this.g(0x72B8), this.g(0x92), null, 6);
    this.sw(0x66, 0x8064);
    return this.collide(0x8064, 5, 4);
  }
  upDown() {
    if (this.g(0x72A8)) {
      this.s(0x94, this.g(0x94) + this.g(0x72B6));
      this.sw(0x7290, this.w(0x7290) + 0x92);
      if (this.w(0x7290) === 0x124) this.sw(0x7290, 0);
      if (this.g(0x72B6) === 4) this.s(0x72B8, 0x18);
      if (this.ladder() === null) { this.s(0x72A8, 0); this.sw(0x7292, this.w(0x72DA)); }
      return;
    }
    if (this.g(0x72C8)) return;
    if (this.g(0x72B6) === 4) { this.s(0x72B8, 0x18); if (this.ladder() === null) return this.crouchOrJump(); }
    this.s(0x72A8, 0);
    const b = this.ladder();
    if (b !== null) {
      this.s(0x72A8, 1);
      this.sw(0x72DA, this.w(0x7292)); this.sw(0x7290, 0); this.sw(0x72BC, 0); this.sw(0x7292, 0x490);
      this.s(0x92, this.g(b + 2));
      return;
    }
    this.crouchOrJump();
  }
  crouchOrJump() {
    if (this.g(0x72B6) === 4) { this.s(0x728A, 0x0C); this.s(0x72BA, 1); this.sw(0x72BC, 0x1B6); return; }
    this.s(0x72CE, this.g(0x94)); this.s(0x72D0, this.g(0x72AA)); this.s(0x728E, 1);
  }
  drain() {
    this.s(0x72D8, this.g(0x72D8) + 1);
    this.s(0x72BE, this.g(0x72BE) - 1);
    if (this.g(0x72D8) === 0xA7) this.loseLife();
  }
  loseLife() { this.s(0x7282, 1); this.s(0x7276, this.g(0x7276) - 1); }
  shield() {
    this.s(0x72C2, this.g(0x72C2) + 1);
    if (this.g(0x72C4) !== this.g(0x72C2)) return;
    this.s(0x72C2, 0);
    this.s(0x7286, this.g(0x7286) + 1);
    if (this.g(0x7286) === 3) {
      this.s(0x7286, 1);
      this.s(0x72C6, this.g(0x72C6) + 1);
      if (this.g(0x72C6) === 7) {
        this.s(0x72C6, 0);
        this.s(0x72C4, this.g(0x72C4) + 1);
        if (this.g(0x72C4) === 4) this.s(0x7286, 0);
      }
    }
  }
  fire() {
    const n = this.w(0x7288);
    for (let a = 0x8A68; a < 0x8A68 + 4 * n; a += 4) {
      this.sw(0x7E, a);
      if (this.g(a) === 0) {
        this.s(a, 0xFC); this.s(0x72DC, 0xFE);
        if (this.w(0x7292) === 0) { this.s(0x72DC, 6); this.s(a, 4); }
        this.s(0x7296, 0); this.sound(0);
        this.s(a + 1, this.g(0x94) + this.g(0x728A));
        this.s(a + 2, this.g(0x92) + this.g(0x72DC));
        return;
      }
    }
  }
  throwGrenade() {
    this.s(0x72B0, this.g(0x94) + this.g(0x728A));
    this.s(0x72B2, this.g(0x92) + 2);
    this.s(0x72A2, 1); this.s(0x72B4, 0xFD);
    this.s(0x727A, this.g(0x727A) - 1);
    this.sound(1);
    this.s(0x73A0, 0);
    if (this.w(0x7292) === 0) this.s(0x72B4, 3);
  }
  shots() {
    this.s(0x72DE, 0);
    const n = this.w(0x7288);
    this.sw(0x72E0, (0x673E + 0x5A2 + 9 * n) & 0xFFFF);
    for (let a = 0x8A68; a < 0x8A68 + 4 * n; a += 4) {
      this.sw(0x7E, a);
      this.s(0x72E2, this.g(a));
      if (this.g(a) === 0) continue;
      this.at(this.g(a + 1), this.g(a + 2), 5, 3);
      if (this.enemiesHit() !== null) { this.puff(); this.s(a, 0); this.s(0x72D4, 3); this.hit(this.w(0x6A)); }
      const b = this.roomBoxes();
      if (b !== null) this.boxHit(b, a);
      this.s(a + 2, this.g(a + 2) + this.g(0x72E2));
      if (this.g(a + 2) > 0x3C) this.s(a, 0);
    }
  }
  hit(e) {
    this.s(0x72D2, this.g(e));
    if (this.g(e) === 2) this.guardianHit(e);
    else if (this.g(e) === 5) this.bossHit(e);
    else this.kill(e, this.g(0x72D4));
  }
  boxHit(b, shot) {
    this.s(0x72E8, this.g(b));
    if (this.g(b) === 2) this.container();
    else if (this.g(b) === 3) this.turretHit();
    else if (this.g(b) > 3) return;
    this.s(shot, 0);
    this.puff();
  }
  container() {
    const p = this.w(0x729A);
    this.s(0x72EA, this.g(p + 6) + 1);
    this.s(p + 6, this.g(0x72EA));
    if (this.g(0x72EA) <= 2) return;
    this.sw(0x72D4, 3);
    this.explosion(3);
    for (let i = 0; i < 4; i++) {
      this.sw(0x78, i);
      const r = this.rand();
      if (!(this.g(0x8790 + i) < r)) {
        this.s(p - 1, 2); this.s(p + 7, i + 0x0A); this.s(this.w(0x72D6), i + 0x0A);
        this.sw(p + 4, (this.w(0x8730 + 0x56 + 2 * i) + 0x3450) & 0xFFFF);
        return;
      }
    }
    this.take();
    this.s(0x72A0, 1);
    const b = this.w(0x6A);
    this.s(0x72EE, this.g(b + 1) + 4);
    this.s(0x72F0, this.g(b + 2) + 1);
  }
  energyCapsule() {
    const d = this.w(0x72D6);
    [9, this.g(0x72EE), this.g(0x72F0), 8, 4].forEach((v, k) => this.s(d + k, v));
    this.s(0x64, this.g(0x72EE)); this.s(0x65, this.g(0x72F0));
    this.s(0x72EE, this.g(0x72EE) - 2);
    this.s(0x72A0, this.g(0x72A0) + 1);
    if (this.g(0x72A0) === 5) this.s(0x72A0, 1);
    if (this.g(0x72EE) > 0xC8) this.s(0x72A0, 0);
  }
  turretHit() {
    const p = this.w(0x7298);
    this.s(0x72E4, this.g(p + 3) + 1);
    this.s(p + 3, this.g(0x72E4));
    if (this.g(0x72E4) === 0x0A) { this.s(this.w(0x72E6), 0xFF); this.s(p + 3, 0); this.sw(0x7298, 0); }
  }
  turret() { this.bullets(); if (this.rand() <= 0x50) this.aimedShot(); }
  puffs() {
    for (let a = 0x8A7A; a < 0x8AA0; a += 4) {
      this.sw(0x7A, a);
      if (this.g(a) === 0) continue;
      this.s(0x72F2, this.g(a + 3)); this.s(0x72F4, this.g(a));
      this.s(0x64, this.g(a + 1)); this.s(0x65, this.g(a + 2));
      this.s(0x72F4, this.g(0x72F4) + 1);
      if (this.g(0x72F4) === 4) this.s(0x72F4, 0);
      this.s(a, this.g(0x72F4));
    }
  }
  grenade() {
    if (this.g(0x72A2) > 0x0B) return this.shrapnel();
    this.s(0x72F6, this.g(0x72B0) - this.g(0x82F4 + this.w(0x72A2)));
    this.s(0x72B2, this.g(0x72B2) + this.g(0x72B4));
    this.at(this.g(0x72F6), this.g(0x72B2), 8, 2);
    const b = this.roomBoxes();
    if (b !== null && this.g(b) === 1) return this.explode();
    if (this.enemiesHit() !== null) return this.explode();
    this.s(0x72A2, this.g(0x72A2) + 1);
    if (this.g(0x72A2) === 0x0C) this.explode();
  }
  explode() {
    this.s(0x7296, this.g(0x7288));
    this.sound(1);
    this.s(0x72A2, 0x0C);
    if (this.g(0x7288) === 2) {
      this.sw(0x6C, 0x18); this.sw(0x6E, 8); this.s(0x72F8, 0x0C); this.s(0x72FA, 4);
      this.blast();
      this.s(0x72DE, 0);
      this.s(0x64, this.g(0x72F6)); this.s(0x65, this.g(0x72B2));
      this.s(0x72D4, 3);
      this.explosion(3);
      this.s(0x72A2, 0);
      return;
    }
    let k = 1;
    for (const a of [0x8AA4, 0x8AB8]) {
      const y = this.g(0x72F6), x = this.g(0x72B2);
      [k, y, x, k, k, k, y, x, k, -k, k, y, x, -k, k, k, y, x, -k, -k].forEach((v, j) => this.s(a + j, v));
      k += 1;
    }
    this.s(0x72FC, k);
    this.sw(0x7E, 0x8ACC);
  }
  blast() {
    this.s(0x72FE, this.g(0x72F6));
    if (((this.g(0x72F6) - this.g(0x72F8)) & 255) > 0xB4) this.s(0x72FE, this.g(0x72F8));
    this.s(0x7300, this.g(0x72B2));
    if (((this.g(0x72B2) - this.g(0x72FA)) & 255) > 0xDC) this.s(0x7300, this.g(0x72FA));
    for (let i = 0; i < 4; i++) {
      this.sw(0x78, i);
      this.s(0x64, this.g(0x72FE) - this.g(0x72F8));
      this.s(0x65, this.g(0x7300) - this.g(0x72FA));
      if (this.enemiesHit() !== null) { this.s(0x72D4, 2); this.hit(this.w(0x6A)); }
    }
  }
  shrapnel() {
    this.s(0x72A2, this.g(0x72A2) + 1);
    for (let a = 0x8AA4; a < 0x8AC8; a += 5) {
      this.sw(0x7E, a);
      this.s(0x64, this.g(a + 1)); this.s(0x65, this.g(a + 2));
      this.s(0x7302, this.g(a) * 0x42);
      this.s(0x7304, this.g(a + 1)); this.s(0x7306, this.g(a + 2));
      this.s(a + 1, 2 * this.g(a + 4) + this.g(0x7304));
      this.s(a + 2, this.g(a + 3) + this.g(0x7306));
    }
    if (this.g(0x72A2) === 0x13) this.s(0x72A2, 0);
    if (this.g(0x72A2) === 0x0F) {
      this.sw(0x6C, 0x38); this.sw(0x6E, 0x20); this.s(0x72F8, 0x1C); this.s(0x72FA, 0x10);
      this.blast();
    }
  }
  platforms() {
    for (let i = 0; i < 2; i++) {
      this.s(0x82, i);
      const p = (0x0E * this.w(0x82) + this.w(0x7326)) & 0xFFFF;
      this.sw(0x7350, p);
      this.s(0x64, this.g(p + 4)); this.s(0x65, this.g(p + 5));
      this.s(0x7352, this.g(p + 4));
      const d = (5 * this.w(0x82) + this.w(0x72E6)) & 0xFFFF;
      [1, this.g(0x7352), this.g(p + 5), 0x0A, 7, 0xFF, 0xFF].forEach((v, k) => this.s(d + k, v));
      this.s(0x7354, this.g(p + 2));
      this.s(p + 4, this.g(0x7352) + this.g(0x7354));
      this.s(0x7356, this.g(p + 3));
      if (this.g(p + 4) === this.g(p + this.w(0x7356))) {
        this.s(0x7356, this.g(0x7356) + 1);
        this.s(0x7354, -this.g(0x7354));
        if (this.g(0x7356) === 0x0E) this.s(0x7356, 6);
      }
      this.s(p + 3, this.g(0x7356));
      this.s(p + 2, this.g(0x7354));
    }
  }
  buildRoom() {
    const written = [];
    buildRoom(this.m, 1, this.g(0x7294), written);
    let a = 0x8064;
    for (const [b, kept] of written) { for (let k = 0; k < 5; k++) this.s(a + k, b[k]); if (kept) a += 5; }
    this.s(a, 0xFF);
    this.sw(0x72E6, a);
  }
  enterRoom() {
    this.clear(0x80C3, 0x0F);
    this.sw(0x7298, 0); this.sw(0x729A, 0); this.s(0x729C, 0); this.s(0x729E, 0);
    this.clear(0x8A68, 0x73);
    this.s(0x72A0, 0); this.s(0x72A2, 0);
    this.buildRoom();
    this.enemiesOfRoom();
    this.s(0x72A4, this.g(0x72A6));
    this.objects();
    if (this.g(0x7294) === 0x13) { this.s(0x7282, 1); this.s(0x7280, 1); }
    return 'play';
  }
  enemiesOfRoom() {
    if (this.g(0x7294) === this.g(0x72A4)) {
      for (let a = 0x8032; a < 0x8062; a++) { const t = this.g(a); this.s(a, this.g(a - 0x32)); this.s(a - 0x32, t); }
      return;
    }
    for (let k = 0; k < 0x32; k++) this.s(0x8000 + k, this.g(0x8032 + k));
    this.clear(0x8032, 0x32);
    this.s(0x730E, 1);
    this.spawn();
    this.s(0x730E, 0);
  }
  objects() {
    let p = (0x6E74 + this.g(0x6E4C + this.w(0x7294))) & 0xFFFF;
    for (;;) {
      this.sw(0x7322, p);
      const t = this.g(p);
      this.s(0x7324, t);
      if (t === 0xFF) return;
      if (t === 1) { this.s(0x729C, 1); this.sw(0x7326, p); return; }
      if (t === 2) {
        const d = this.w(0x72E6);
        for (let k = 0; k < 5; k++) this.s(d + k, this.g(p + k));
        this.s(d, this.g(p + 8));
        this.sw(0x72D6, d);
        this.sw(0x72E6, d + 5);
        this.s(d + 5, 0xFF);
        this.sw(0x729A, p + 1);
      }
      if (t === 3 && this.g(p + 3) !== 0) {
        this.sw(0x7298, p); this.s(0x7316, 0); this.sw(0x7318, p + 1);
        const d = this.w(0x72E6);
        for (let k = 0; k < 3; k++) this.s(d + k, this.g(p + k));
        this.s(d + 3, 8); this.s(d + 4, 8); this.s(d + 5, 0xFF);
      }
      p += 9;
      if (t === 3) p -= 5;
    }
  }
  dying() {
    this.s(0x72DE, 3);
    this.s(0x7282, this.g(0x7282) + 1);
    const n = this.g(0x7282);
    if (!(n > 0x13)) {
      this.s(0x7340, 0x0F); this.s(0x7342, 0x28);
      this.s(0x72D4, div(n, 3));
      this.s(0x64, this.g(0x94)); this.s(0x65, this.g(0x92));
      this.explosion(this.g(0x72D4), 0x0F, 0x28);
      return this.afterMoves(false);
    }
    if (n === 0x31) return this.restart();
    if (n === 0x14) { this.s(0x7344, this.g(0x94)); this.s(0x7346, this.g(0x92)); this.s(0x94, 0x8C); }
    if (n > 0x2D) return this.afterMoves(false);
    const a = (0x8A0E + 2 * this.w(0x7282)) & 0xFFFF;
    this.sw(0x7348, a);
    this.s(0x7344, this.g(0x7344) + this.g(a));
    this.s(0x7346, this.g(0x7346) + this.g(a + 1));
    this.s(0x64, this.g(0x7344)); this.s(0x65, this.g(0x7346));
    this.s(0x72D4, 3);
    this.explosion(3);
    return this.afterMoves(false);
  }
  restart() {
    if (this.g(0x7280)) return 'end';
    if (this.g(0x7276) === 0) return 'over';
    this.s(0x73A0, 0);
    this.refill();
    this.clear(0x8000, 0x64);
    this.s(0x7282, 0); this.s(0x7284, 0); this.s(0x7286, 0);
    this.sw(0x7288, 2); this.s(0x728A, 4); this.s(0x728C, 6); this.s(0x728E, 0);
    this.sw(0x7290, 0); this.sw(0x7292, 0);
    this.s(0x7294, this.g(0x7274));
    this.s(0x92, 4); this.s(0x94, 0x3C);
    this.buildRoom();
    this.sound(0);
    return this.enterRoom();
  }
  // what the page needs to draw a pass
  room() { return this.g(0x7294); }
  lives() { return this.g(0x7276); }
  score() { return this.w(0x727E) * 100; }
  energy() { return 0xA7 - this.g(0x72D8); }
  ammo() { return this.g(0x727A); }
}

// =====================================================================================================
// Part II (tools/sim2.py)
// =====================================================================================================
const EN2 = 0x8A5C, PBOX2 = 0x8A20, BOX2 = 0x89D6;

class Part2 extends Base {
  rand() { const v = this.draw(); this.s(0x6DDE, v); return v; }
  sound(p, n) { this.sw(0x64, p); this.s(0x6DCC, n); }
  typed() { this.sw(0x66, BOX2); return this.collide(BOX2, 5, this.g(0x8360)); }
  roomBoxes() { return this.collide(BOX2); }
  playerBox() { return this.collide(PBOX2); }
  enemiesHit() { this.s(EN2 + 0x30, 0xFF); return this.collide(EN2, 12); }

  step(keys) {
    const k = new Set(keys || []);
    this.advance();
    this.drawn = [];
    let r;
    if (this.g(0x6D86)) { r = this.lift(); if (r) return r; }
    if (this.g(0x6D90) === 0) this.fall();
    if (this.g(0x6D70)) return this.dying();
    this.s(0x6D92, 0);
    if (k.has('right') && !this.g(0x6D90)) { this.s(0x6D92, 2); this.sw(0x6D94, 0); this.walk(); }
    if (k.has('left') && !this.g(0x6D90)) { this.s(0x6D92, 0xFE); this.sw(0x6D94, 0x248); this.walk(); }
    if (k.has('fire') && !(this.g(0x6D96) | this.g(0x6D90))) { this.s(0x6D98, 0); this.s(0x6D9A, 0); this.fire(); }
    this.s(0x6D8E, this.g(0x6D80));
    const x = this.g(0x92);
    if (0x39 < x && x <= 0x80) { this.s(0x92, 0xFE); this.s(0x6D80, this.g(0x6D80) + 1); return this.enterRoom(); }
    if (0x80 < x && x <= 0xFD) { this.s(0x92, 0x38); this.s(0x6D80, this.g(0x6D80) - 1); return this.enterRoom(); }
    if (k.has('up') && !this.g(0x6D7A)) { this.s(0x6D9C, 0xFC); this.s(0x6D9E, 0); this.sw(0x6C, 0x10); this.upDown(); }
    if (k.has('grenade') && !(this.g(0x6DA0) | this.g(0x6D90)) && this.g(0x6D6A)) this.heavy();
    this.s(0x6D76, 6); this.s(0x6DA4, 0); this.sw(0x6DA6, this.w(0x6D7C));
    if (k.has('down') && !this.g(0x6D7A)) { this.s(0x6D9C, 4); this.s(0x6D9E, 0x10); this.sw(0x6C, 8); this.upDown(); }
    this.s(0x6D96, k.has('fire') ? 1 : 0);
    this.s(0x6DA0, k.has('grenade') ? 1 : 0);
    if (0x54 < this.g(0x94) && this.g(0x94) <= 0xB4 && this.g(0x6DA8) === 0) { r = this.water(); if (r) return r; }
    return this.rest(true);
  }
  rest(drain) {
    let r;
    if (drain && this.g(0x6DAA)) this.drain();
    if (this.g(0x6D7A)) this.jump();
    if (this.w(0x6D82)) this.turret();
    if (this.w(0x6DAC)) { r = this.boss(); if (r) return r; }
    this.s(0x6DAE, 8 * this.g(0x6DA4));
    this.s(0x64, this.g(0x94)); this.s(0x65, this.g(0x92));
    [1, this.g(0x6DAE) + this.g(0x94) + 1, this.g(0x92) + 1, 0x15 - this.g(0x6DAE), 4, 0xFF].forEach((v, k) => this.s(PBOX2 + k, v));
    if (this.g(0x6D74)) this.shield();
    this.s(0x64, this.g(0x94)); this.s(0x65, this.g(0x92));
    this.sw(0x66, (0x6554 + this.w(0x6DA6) + this.w(0x6D7E)) & 0xFFFF);
    this.playerSprite = this.w(0x66);
    this.enemyShots(); this.moveEnemies(); this.shots(); this.puffs();
    this.s(0x6DB8, this.g(0x6DB8) + 1);
    if (this.g(0x6DB8) === 5) { this.spawn(); this.s(0x6DB8, 0); }
    return 'play';
  }
  fall() {
    this.s(0x6DA8, 0); this.s(0x6DBA, 1);
    this.at(this.g(0x94) + 0x18, this.g(0x92), 3, 6);
    this.s(0x8360, 2);
    if (this.typed() !== null) {
      const p = this.w(0x6E16);
      if (this.g(p + 5) === 0) {
        const d = this.w(0x6DCE);
        this.s(0x94, this.g(d + 1) - 0x18); this.s(0x92, this.g(d + 2) + 2);
        this.s(0x6D7A, 0); this.s(0x6DA8, 1);
        return;
      }
    }
    const b = this.roomBoxes();
    if (b === null) { this.s(0x94, this.g(0x94) + 4); return; }
    this.s(0x6DC4, this.g(b));
    if (this.g(b) <= 3) { this.s(0x94, this.g(b + 1) - 0x18); this.s(0x6DBA, 0); this.s(0x6D7A, 0); return; }
    this.touch();
    this.s(0x94, this.g(0x94) + 4);
  }
  walk() {
    this.sw(0x6D7E, this.w(0x6D94));
    if (!(this.g(0x6D7A) | this.g(0x6DA4) | this.g(0x6DBA))) {
      this.sw(0x6D7C, this.w(0x6D7C) + 0x92);
      if (this.w(0x6D7C) > 0x12C) this.sw(0x6D7C, 0);
    }
    if (this.g(0x6D7A)) return;
    this.wall();
    if (!(this.g(0x6DBA) | this.g(0x6DA4) | this.g(0x6DBC))) this.s(0x92, this.g(0x92) + this.g(0x6D92));
  }
  wall() {
    this.s(0x6D78, this.g(0x6D92) === 2 ? 6 : 0xFE);
    this.at(this.g(0x94) + 4, this.g(0x92) + this.g(0x6D78), 0x10, 2);
    const b = this.roomBoxes();
    this.s(0x6DBC, 0);
    if (b === null) return;
    const t = this.g(b);
    this.s(0x6DC4, t);
    if (t <= 3 && this.g(0x6D70) === 0) { this.s(0x6DBC, 1); return; }
    if (t === 0x0A && this.g(0x6D74) === 0) { this.s(0x6DBC, 1); return; }
    if (t === 0x0B && this.g(0x92) > 0x33) { this.s(0x6DC2, 0xFB); this.s(0x6D7A, 1); this.s(0x6DC0, this.g(0x94)); return; }
    this.touch();
  }
  touch() {
    const t = this.g(0x6DC4);
    if (t === 9 && this.g(0x6D70) === 0) {
      const b = this.w(0x6A);
      this.s(0x6DC6, this.g(b + 1));
      this.s(0x64, this.g(0x6DC6) - 0x0C); this.s(0x65, this.g(b + 2) - 1);
      this.s(0x6DC8, 0); this.s(0x6DCA, 8);
      this.explosion(0x0A, 0x28);
      this.s(0x6DC2, -this.g(0x6D92));
      this.s(0x6DC0, this.g(0x6DC6) - 0x18);
      this.s(0x6D7A, 1);
      this.loseLife();
      this.sound(0, 1); this.sound(2, 2);
    }
    this.pickup();
  }
  pickup() {
    const t = this.g(0x6DC4);
    if (t === 4) { this.refill(); this.s(0x6D7A, 0); this.sound(2, 3); return; }
    if (t === 6) {
      this.s(0x6D6A, this.g(0x6D6A) + 5); this.s(0x73A0, 0);
      this.s(this.w(0x6DCE), 0xFF); this.s(this.w(0x6DD0), 0xFF); this.sw(0x6D84, 0);
      this.sound(0, 1);
    }
    if (t === 7) {
      this.sw(0x6DB4, 0x3328 + 0x22);
      this.s(0x6D74, 1); this.s(0x6DB2, 1); this.s(0x6DB6, 0); this.s(0x6DB0, 0);
      this.s(this.w(0x6DD0), 0xFF); this.s(this.w(0x6DCE), 0xFF); this.sw(0x6D84, 0);
      this.s(0x6D6E, 1);
      this.sound(0, 2);
    }
  }
  refill() { this.s(0x6DD2, 0x88); this.s(0x6DAA, 0); }
  head() {
    this.at(this.g(0x94), this.g(0x92), 4, 6);
    const b = this.roomBoxes();
    if (b !== null) { this.s(0x6DC4, this.g(b)); this.pickup(); }
  }
  jump() {
    this.s(0x6DBE, this.g(0x82DC + this.w(0x6D7A)));
    this.s(0x94, this.g(0x6DC0) - this.g(0x6DBE));
    this.s(0x6D7A, this.g(0x6D7A) + 1);
    if (this.g(0x6D7A) === 0x0A) this.s(0x6D7A, 0);
    if (this.g(0x6D7A) <= 4) this.head();
    this.s(0x6D92, this.g(0x6DC2));
    this.wall();
    if (!this.g(0x6DBC)) this.s(0x92, this.g(0x92) + this.g(0x6DC2));
  }
  ladder() { this.at(this.g(0x94) + this.g(0x6D9E), this.g(0x92), null, 6); return this.typed(); }
  upDown() {
    if (this.g(0x6D90)) {
      this.s(0x94, this.g(0x94) + this.g(0x6D9C));
      this.sw(0x6D7C, this.w(0x6D7C) + 0x92);
      if (this.w(0x6D7C) === 0x124) this.sw(0x6D7C, 0);
      if (this.g(0x6D9C) === 4) this.s(0x6D9E, 0x18);
      if (this.ladder() === null) { this.s(0x6D90, 0); this.sw(0x6D7E, this.w(0x6DD4)); }
      return;
    }
    if (this.g(0x6DBA)) return;
    this.s(0x8360, 8);
    if (this.g(0x6D9C) === 4) { this.s(0x6D9E, 0x18); if (this.ladder() === null) return this.crouchOrJump(); }
    this.s(0x6D90, 0);
    const b = this.ladder();
    if (b !== null) {
      this.s(0x6D90, 1);
      this.sw(0x6DD4, this.w(0x6D7E)); this.sw(0x6D7C, 0); this.sw(0x6DA6, 0); this.sw(0x6D7E, 0x490);
      this.s(0x92, this.g(b + 2));
      return;
    }
    this.crouchOrJump();
  }
  crouchOrJump() {
    if (this.g(0x6D9C) === 4) { this.s(0x6D76, 0x0C); this.s(0x6DA4, 1); this.sw(0x6DA6, 0x1B6); return; }
    this.s(0x6DC0, this.g(0x94)); this.s(0x6DC2, this.g(0x6D92)); this.s(0x6D7A, 1);
  }
  water() {
    if (this.g(0x6D6E) === 0) { this.loseLife(); return null; }
    this.s(0x94, this.g(0x94) + 2);
    if (this.g(0x94) > 0x6E) {
      this.s(0x6D80, 0x15); this.s(0x94, 8); this.s(0x92, 0x0A); this.s(0x6D74, 0);
      return this.enterRoom();
    }
    this.hurt();
    return null;
  }
  drain() {
    this.s(0x6DD2, this.g(0x6DD2) + 1);
    this.s(0x6DAA, this.g(0x6DAA) - 1);
    if (this.g(0x6DD2) === 0xA7) this.loseLife();
  }
  loseLife() { this.s(0x6D70, 1); this.s(0x6D66, this.g(0x6D66) - 1); this.sound(1, 6); }
  hurt() { this.s(0x6DAA, this.g(0x6DAA) + 1); }
  shield() {
    this.s(0x6DB0, this.g(0x6DB0) + 1);
    if (this.g(0x6DB2) !== this.g(0x6DB0)) return;
    this.s(0x64, 8 * this.g(0x6DA4) + this.g(0x94) - 6); this.s(0x65, this.g(0x92) - 1);
    this.sw(0x66, (this.w(0x6D74) * 0x82 + this.w(0x6DB4)) & 0xFFFF);
    this.s(0x6DB0, 0);
    this.s(0x6D74, this.g(0x6D74) + 1);
    if (this.g(0x6D74) === 3) {
      this.s(0x6D74, 1);
      this.s(0x6DB6, this.g(0x6DB6) + 1);
      if (this.g(0x6DB6) === 0x64) {
        this.s(0x6DB6, 0);
        this.s(0x6DB2, this.g(0x6DB2) + 1);
        if (this.g(0x6DB2) === 4) this.s(0x6D74, 0);
      }
    }
  }
  aim() {
    this.s(0x6DA2, 0x44); this.s(0x6DD6, 0xFC); this.s(0x6DD8, 0xFE);
    if (this.w(0x6D7E) === 0) { this.s(0x6DD8, 6); this.s(0x6DA2, 0x12); this.s(0x6DD6, 4); }
    this.sound(0, 0);
  }
  fire() {
    for (const a of [0x8A8E, 0x8A92, 0x8A96]) {
      this.sw(0x7E, a);
      if (this.g(a) === 0) {
        this.aim();
        this.s(a, this.g(0x6DD6));
        this.s(a + 1, this.g(0x94) + this.g(0x6D76) - this.g(0x6D9A));
        this.s(a + 2, this.g(0x92) + this.g(0x6DD8));
        this.s(a + 3, this.g(0x6D98));
        return;
      }
    }
  }
  heavy() {
    this.aim();
    this.s(0x6D9A, 8); this.s(0x6D98, this.g(0x6DA2));
    this.fire();
    this.s(0x6D6A, this.g(0x6D6A) - 1);
    this.s(0x73A0, 0);
  }
  shots() {
    this.s(0x6DC8, 0);
    for (const a of [0x8A8E, 0x8A92, 0x8A96]) {
      this.sw(0x7E, a);
      this.s(0x6DDA, this.g(a));
      if (this.g(a) === 0) continue;
      this.s(0x6DA2, this.g(a + 3));
      this.s(0x64, this.g(a + 1)); this.s(0x65, this.g(a + 2));
      this.sw(0x6C, 5); this.sw(0x6E, 4);
      if (this.g(0x6DA2)) this.sw(0x6C, 0x18);
      else {
        const b = this.roomBoxes();
        if (b !== null) { this.boxHit(b, a); this.crate(this.w(0x6A)); }
      }
      const e = this.enemiesHit();
      if (e !== null) { this.s(0x6DDC, 1); this.enemyHit(e, a); }
      this.s(a + 2, this.g(a + 2) + this.g(0x6DDA));
      if (this.g(a + 2) > 0x3C) this.s(a, 0);
    }
  }
  boxHit(b, a) {
    this.s(0x6DF0, this.g(b));
    if (this.g(b) === 5) this.turretHit();
    else if (this.g(b) > 3) return;
    this.s(a, 0);
    this.puff();
  }
  crate(b) {
    if (this.g(b) !== 3) return;
    const r = this.rand();
    this.s(0x6DC8, (div(r, 0x80) + 1) * 3);
    this.s(0x6DE0, this.g(b + 1)); this.s(0x6DE2, this.g(b + 2));
    this.s(0x64, this.g(0x6DE0) + 7); this.s(0x65, this.g(0x6DE2) + 2);
    this.puff();
    this.s(0x65, this.g(0x6DE2) + 5);
    this.puff();
    this.s(0x6DE4, this.g(0x6DE4) + 1);
    this.sound(0, 0);
    if (this.g(0x6DE4) === 0x28) {
      this.sw(0x6DB4, 0x58DE + 0xA6C);
      this.s(0x6DB0, 0); this.s(0x6D74, 1); this.s(0x6DB2, 1); this.s(0x6DB6, 0);
      this.sound(0, 3);
    }
  }
  turretHit() {
    const p = this.w(0x6D82);
    this.s(0x6DE8, this.g(p + 5) + 1);
    this.s(p + 5, this.g(0x6DE8));
    if (this.g(0x6DE8) !== 0x0A) return;
    this.s(p, 0xFF); this.s(this.w(0x6DCE), 0xFF);
    this.s(0x6DC8, 0); this.s(0x6DCA, 8);
    this.sw(0x6DEA, this.w(0x6DEA) + 0x1F4);
    this.s(0x64, this.g(p + 1)); this.s(0x65, this.g(p + 2));
    this.sw(0x6D82, 0);
    this.s(0x6DEC, 0x12); this.s(0x6DEE, 0x19);
    this.explosion();
  }
  enemyHit(e, a) {
    if (!(this.g(e + 9) > 5)) return;
    this.s(0x6DCA, 4);
    if (this.g(0x6DA2) === 0) { this.s(a, 0); this.s(0x6DC8, 0); this.puff(); return this.wound(e); }
    this.s(0x6DC8, 3); this.puff();
    return this.kill(e);
  }
  wound(e) {
    this.s(0x6DC4, this.g(e));
    if (this.w(0x6DAC)) return this.bossHit();
    this.s(0x6DE6, this.g(e + 5));
    this.s(0x6DE8, this.g(e + 11) + 1);
    if (this.g(0x6DE8) === this.g(0x6DE6) + 1) return this.kill(e);
    this.s(e + 11, this.g(0x6DE8));
  }
  kill(e) {
    if (this.w(0x6DAC)) return this.bossHit();
    this.sw(0x6DEA, this.w(0x6DEA) + this.g(e + 5) + 1);
    this.s(e, 0);
    this.s(0x6D88, this.g(0x6D88) - 1);
    this.s(0x64, this.g(e + 1)); this.s(0x65, this.g(e + 2));
    this.s(0x6DC8, 6);
    if (this.g(e + 5) === 2) this.s(0x6DC8, 0);
    if (this.g(0x6DDC) === 0) this.s(0x6DC8, 3);
    this.explosion(0x0A, 0x28);
    this.sound(1, 0);
  }
  explosion(dy, dx) {
    if (dy !== undefined) { this.s(0x6DEC, dy); this.s(0x6DEE, dx); }
    this.s(0x6E4C, this.g(0x64) - 4);
    this.s(0x6E4E, this.g(0x65) - 2);
    this.s(0xA6, this.g(0x6DCA));
    this.s(0x72, 1);
    for (;;) {
      this.s(0x64, div(this.rand(), this.g(0x6DEC)) + this.g(0x6E4C));
      this.s(0x65, div(this.rand(), this.g(0x6DEE)) + this.g(0x6E4E));
      this.puff();
      if (!(this.g(0x6DDE) > 0x32)) this.s(this.w(0x7A), 3);
      this.s(0x72, this.g(0x72) + 1);
      if (!(this.g(0x72) <= this.g(0xA6))) break;
    }
  }
  puff() {
    for (let a = 0x8ABA; a < 0x8AE0; a += 4) {
      this.sw(0x7A, a);
      if (this.g(a) === 0) { this.s(a, 1); this.s(a + 1, this.g(0x64)); this.s(a + 2, this.g(0x65)); this.s(a + 3, 2 * this.g(0x6DC8)); return; }
    }
    this.sw(0x7A, 0x8AE2);
  }
  puffs() {
    for (let a = 0x8ABA; a < 0x8AE0; a += 4) {
      this.sw(0x7A, a);
      if (this.g(a) === 0) continue;
      this.s(0x6DF2, this.g(a + 3)); this.s(0x6DF4, this.g(a));
      this.s(0x64, this.g(a + 1)); this.s(0x65, this.g(a + 2));
      this.s(0x6DF4, this.g(0x6DF4) + 2);
      if (this.g(0x6DF4) === 7) this.s(0x6DF4, 0);
      this.s(a, this.g(0x6DF4));
    }
  }
  spawn() {
    this.s(0x73A0, 1);
    let p = (0x3138 + this.g(0x311F + this.w(0x6D80))) & 0xFFFF;
    this.sw(0x6DF6, p);
    if (this.g(0x6D88) === 4) return;
    for (;;) {
      const kind = this.g(p + 1);
      this.s(0x6DE6, kind);
      this.s(0x6DF8, this.g(p));
      if (this.g(0x6DF8) === 0xFF) return;
      this.s(0x6DF8, this.g(0x6DF8) + 0x1A);
      if (this.g(0x6DFA)) { this.s(0x6DF8, this.g(0x6DF8) + 0x64); this.special(kind); }
      if (!(kind > 2)) { if (!(this.g(0x6DF8) < this.rand())) this.newEnemy(p); }
      p += 4;
      this.sw(0x6DF6, p);
    }
  }
  special(kind) {
    if (kind !== 4) return;
    this.s(0x6D64, 0x16);
    this.sw(0x6DAC, 0x34D0);
    this.s(0x6DFC, 1); this.s(0x6DFE, 0x18); this.s(0x6E00, 0x50); this.s(0x6E02, 1); this.s(0x6E04, 0x13); this.s(0x6E06, 0);
    this.s(EN2 + 9, 0x0A);
    if (!(this.g(0x6E08) > 4)) { this.s(0x6E08, 0); this.s(0x6E0A, 1); this.s(0x6E0C, 1); }
    if (4 < this.g(0x6E08) && this.g(0x6E08) <= 0x11) { this.s(0x6E08, 5); this.s(0x6E0C, 1); }
  }
  newEnemy(p) {
    let e = EN2, found = false;
    for (; e < EN2 + 48; e += 12) { this.sw(0x78, e); if (this.g(e) === 0) { found = true; break; } }
    if (!found) return;
    const kind = this.g(0x6DE6);
    this.s(0x6E18, 0); this.s(0x6E12, 2);
    if (kind === 2) this.s(0x6E12, 1);
    this.s(0x6E0E, this.g(p + 2));
    const x = this.g(p + 3);
    this.s(0x6E10, x);
    if (x > 0x3A) this.s(0x6E18, 8);
    if (0x3A < x && x <= 0x96) this.s(0x6E12, -this.g(0x6E12));
    else if (kind === 0) this.s(0x6E12, 0xFE);
    if (this.g(0x6DFA)) this.s(0x6E18, 8);
    this.s(e + 9, this.g(0x6E18)); this.s(e + 10, 0); this.s(e + 11, 0);
    [3, this.g(0x6E0E), this.g(0x6E10), 0, 0, kind, this.g(0x6E12), 0, 0xFF].forEach((v, k) => this.s(e + k, v));
    this.s(0x6D88, this.g(0x6D88) + 1);
    this.s(e + 3, this.g(0x82FE + 2 * kind)); this.s(e + 4, this.g(0x82FF + 2 * kind));
  }
  moveEnemies() {
    if (this.w(0x6DAC)) return;
    this.s(0x6E1A, 1);
    for (let e = EN2; e < EN2 + 48; e += 12) {
      this.sw(0x78, e);
      if (!(this.g(e) > 2)) continue;
      this.s(0x6E18, this.g(e + 9));
      this.s(0x6E1C, this.g(e + 8));
      if (this.g(0x6E18) <= 5) {
        this.s(0x6DC8, 3);
        this.s(0x64, this.g(e + 1)); this.s(0x65, this.g(e + 2));
        this.s(0x6DCA, 2);
        this.explosion(0x0A, 0x28);
        this.s(0x6E18, this.g(0x6E18) + 1);
        this.s(e + 9, this.g(0x6E18));
        continue;
      }
      this.s(0x6E12, this.g(e + 6)); this.s(0x6E1E, this.g(e + 7));
      this.s(0x6E0E, this.g(e + 1));
      this.s(0x6E10, this.g(e + 2) + this.g(0x6E12));
      const kind = this.g(e + 5);
      this.s(0x6DE6, kind);
      if (kind === 0) this.walker(e);
      else {
        this.flyer(e);
        this.s(0x6E20, kind === 2 ? 0x12 : 0);
        if (this.rand() <= 0x14) this.enemyFire();
      }
      if (0x3B < this.g(0x6E10) && this.g(0x6E10) <= 0xFA) { this.s(e, 0); this.s(0x6D88, this.g(0x6D88) - 1); }
      this.s(0x64, this.g(0x6E0E)); this.s(0x65, this.g(0x6E10));
      const s = this.w(0x6E22);
      this.sw(0x66, s);
      this.drawn.push([this.g(0x6E0E), this.g(0x6E10), s]);
      this.sw(0x6C, this.g(s)); this.sw(0x6E, this.g(s + 1));
      this.touchPlayer(e);
      this.s(e + 1, this.g(0x6E0E)); this.s(e + 2, this.g(0x6E10));
      this.s(e + 6, this.g(0x6E12)); this.s(e + 7, this.g(0x6E1E)); this.s(e + 8, this.g(0x6E1C));
      this.s(e + 9, this.g(0x6E18));
    }
  }
  touchPlayer(e) {
    if (this.playerBox() === null) return;
    if (this.g(0x6E18) > 4) { this.sw(0x6A, e); this.s(0x6DCA, 5); this.s(0x6DDC, 0); this.hurt(); this.kill(e); }
    if (this.g(0x6DE6) === 5 && this.g(0x68) !== 0xFF) {
      this.s(0x64, this.g(0x94)); this.s(0x65, this.g(0x92));
      this.s(0x6DCA, 3); this.s(0x6DC8, 3);
      this.hurt();
      this.explosion(0x0A, 0x28);
    }
  }
  walker(e) {
    this.at(this.g(0x6E0E) + 0x28, this.g(0x6E10) + 4, 2, 2);
    if (this.roomBoxes() === null) {
      if (this.g(0x6E1C) === 0) { this.s(0x6E1C, 1); this.sound(2, 3); }
      else if (this.g(0x6E1C) === 0x0A) this.s(0x6E0E, this.g(0x6E0E) + 6);
      else { this.s(0x6E0E, this.g(0x6E0E) + this.g(0x82E7 + this.w(0x6E1C))); this.s(0x6E1C, this.g(0x6E1C) + 1); }
      this.s(0x6E1E, 2);
      this.sw(0x6E22, this.w(0x6E1E) * 0xF2 + 0x58DE);
      return;
    }
    this.sw(0x6E22, this.w(0x6E1E) * 0xF2 + 0x58DE);
    this.s(0x6E1E, this.g(0x6E1E) + 1);
    if (this.g(0x6E1E) === 3) this.s(0x6E1E, 0);
    if (this.g(0x6E1A)) {
      this.s(0x6E24, this.g(0x6E24) + 1);
      this.s(0x6E1A, 0);
      if (this.g(0x6E24) === 3) { this.sound(2, 1); this.s(0x6E24, 0); }
    }
  }
  flyer(e) {
    const kind = this.g(0x6DE6);
    this.s(0x6E26, (kind - 1) * 4);
    if (this.g(0x6E12) > 0x78) this.s(0x6E26, this.g(0x6E26) + 2);
    this.sw(0x6E28, this.w(0x82F6 + this.w(0x6E26)));
    this.sw(0x6E22, 0xC2 * this.w(0x6E1E) + this.w(0x6E28) + 0x58DE);
    this.s(0x6E1E, this.g(0x6E1E) + 1);
    if (this.g(0x6E1E) === kind + 1) this.s(0x6E1E, 0);
    if (this.g(0x6E10) > 0x37) return;
    if (kind === 1) {
      this.s(0x6E0E, this.g(0x6E0E) - 2);
      if (!(((this.g(0x94) - 0x0C) & 255) < this.g(0x6E0E))) this.s(0x6E0E, this.g(0x6E0E) + 4);
    } else {
      this.s(0x6E2A, 3 * this.g(0x6E12));
      this.at(this.g(0x6E0E) + 0x20, this.g(0x6E10) + 3 + this.g(0x6E2A), 2, 2);
      if (this.roomBoxes() === null) { this.s(0x6E10, this.g(0x6E10) - this.g(0x6E12)); this.s(0x6E12, -this.g(0x6E12)); }
    }
    if (this.g(0x6DDE) > 0xF0) this.s(0x6E12, -this.g(0x6E12));
  }
  enemyFire() {
    for (const a of [0x8AAE, 0x8AB2, 0x8AB6]) {
      this.sw(0x7E, a);
      if (this.g(a) !== 0) continue;
      const r = this.rand();
      this.s(a, (div(r, 0x80) + 2) * this.g(0x6E12));
      this.s(a + 1, this.g(0x6E0E) + 9);
      this.s(a + 2, this.g(0x82FF + 2 * this.w(0x6DE6)) + this.g(0x6E10));
      this.s(a + 3, this.g(0x6E20));
      if (this.g(0x6E12) > 0xF0) this.s(a + 2, this.g(0x6E10));
      this.sound(2, 1);
      return;
    }
  }
  enemyShots() {
    this.s(0x6DC8, 3);
    for (const a of [0x8AAE, 0x8AB2, 0x8AB6]) {
      this.sw(0x7E, a);
      this.s(0x6E2C, this.g(a));
      if (this.g(a) === 0) continue;
      this.s(0x64, this.g(a + 1)); this.s(0x65, this.g(a + 2));
      this.shotHitsPlayer(a);
      this.s(0x6E2E, this.g(a + 2) + this.g(0x6E2C));
      this.s(a + 2, this.g(0x6E2E));
      if (this.g(0x6E2E) > 0x3C) this.s(a, 0);
    }
  }
  shotHitsPlayer(a) {
    this.sw(0x6C, 8); this.sw(0x6E, 3);
    if (this.playerBox() === null) return;
    this.puff(); this.s(a, 0); this.hurt(); this.sound(1, 0);
    if (this.w(0x6DAC)) this.hurt();
  }
  turret() {
    const p = this.w(0x6D82);
    this.s(0x64, this.g(p + 1)); this.s(0x65, this.g(p + 2));
    this.bullets();
    if (this.rand() <= 0x46) { this.s(0x6E44, this.g(p + 2) + 2); this.s(0x6E42, this.g(p + 1)); this.aimed(); }
  }
  aimed() {
    for (const a of [0x8A9E, 0x8AA3, 0x8AA8]) {
      this.sw(0x6E, a);
      if (this.g(a) !== 0) continue;
      const px = this.g(0x92), py = this.g(0x94);
      this.s(0x6E5A, px + 3); this.s(0x6E5C, py + 0x10);
      if (py > 0x70) this.s(0x6E5C, 0);
      if (px > 0x64) this.s(0x6E5A, 0);
      this.s(0x6E5E, this.g(0x6E5A) - this.g(0x6E44));
      this.s(0x6E60, this.g(0x6E5C) - this.g(0x6E42));
      this.s(0x6E62, 1);
      if (this.g(0x6E5A) < this.g(0x6E44)) { this.s(0x6E5E, this.g(0x6E44) - this.g(0x6E5A)); this.s(0x6E62, 0xFE); }
      this.s(0x6E64, 1);
      if (this.g(0x6E5C) < this.g(0x6E42)) { this.s(0x6E60, this.g(0x6E42) - this.g(0x6E5C)); this.s(0x6E64, 0xFE); }
      this.rand();
      this.s(0x6E66, div(this.g(0x6E60), this.g(0x6E5E)));
      this.s(0x6E68, 1);
      if (this.g(0x6E66) <= 3) { this.s(0x6E66, this.g(0x6E66) * 2); this.s(0x6E68, 2); }
      if (this.g(0x6E66) > 5) {
        this.s(0x6E66, 5); this.s(0x6E68, 1);
        if (this.w(0x6DAC) === 0) this.s(0x6E68, div(this.g(0x6DDE), 0x80));
      }
      this.s(0x6E66, div(this.g(0x6DDE), 0x64) + this.g(0x6E66));
      [this.g(0x6E04), this.g(0x6E42), this.g(0x6E44), this.g(0x6E66) * this.g(0x6E64), this.g(0x6E68) * this.g(0x6E62)].forEach((v, k) => this.s(a + k, v));
      if (this.w(0x6DAC)) this.sound(1, 0); else this.sound(2, 0);
      return;
    }
  }
  bullets() {
    for (const a of [0x8A9E, 0x8AA3, 0x8AA8]) {
      this.sw(0x7E, a);
      this.s(0x6E6A, this.g(a));
      if (this.g(a) === 0) continue;
      this.s(0x6E42, this.g(a + 1)); this.s(0x6E44, this.g(a + 2));
      this.s(0x64, this.g(0x6E42)); this.s(0x65, this.g(0x6E44));
      this.shotHitsPlayer(a);
      this.s(0x6E42, this.g(0x6E42) + this.g(a + 3));
      this.s(0x6E44, this.g(0x6E44) + this.g(a + 4));
      if (this.g(0x6E44) > 0x3C) this.s(a, 0);
      if (this.g(0x6E42) > 0x70) this.s(a, 0);
      this.s(a + 1, this.g(0x6E42)); this.s(a + 2, this.g(0x6E44));
    }
  }
  lift() {
    const p = this.w(0x6E16);
    this.s(0x6E50, this.g(p + 5));
    this.s(0x6E52, this.g(p + 1));
    const d = this.w(0x6DCE);
    for (let k = 0; k < 5; k++) this.s(d + k, this.g(p + k));
    this.s(0x64, this.g(0x6E52) - 0x20); this.s(0x65, this.g(p + 2) + 1);
    if (this.g(0x6E50)) {
      this.s(0x6E50, this.g(0x6E50) + 1);
      if (this.g(0x6E50) <= 0x28) { this.s(p + 5, this.g(0x6E50)); return null; }
    }
    this.s(0x6E50, 0);
    this.s(0x6E54, this.g(p + 6));
    this.s(0x6E52, this.g(0x6E52) + this.g(0x6E54));
    this.s(0x6E56, this.g(p + 7));
    this.s(0x6E58, this.g((p + this.w(0x6E56)) & 0xFFFF));
    if (this.g(0x6E52) === this.g(0x6E58)) {
      this.s(0x6E50, 1);
      this.s(0x6E56, this.g(0x6E56) + 1);
      if (this.g(0x6E56) === 0x0B) this.s(0x6E54, -this.g(0x6E54));
      else {
        if (this.g(0x6E56) === 0x09) this.s(0x6E54, 0xFE);
        if (this.g(0x6E56) === 0x0C) this.s(0x6E56, 8);
      }
    }
    this.s(p + 7, this.g(0x6E56)); this.s(p + 6, this.g(0x6E54)); this.s(p + 1, this.g(0x6E52));
    if (this.g(0x6E52) === 0xFE && this.g(0x6DA8)) { this.s(0x94, 0x58); this.s(0x6D80, this.g(p + 12)); return this.enterRoom(); }
    if (this.g(0x6E52) === 0x80 && this.g(0x6DA8)) { this.s(0x94, 0xF4); this.s(0x6D80, this.g(p + 12)); return this.enterRoom(); }
    this.s(p + 5, this.g(0x6E50));
    return null;
  }
  boss() {
    this.s(0x6DC8, 3);
    this.s(0x6DFE, this.g(0x6DFE) + 1);
    this.s(0x6E02, -this.g(0x6E02));
    if (this.g(0x6E02) === 1) this.s(0x6DFE, this.g(0x6DFE) - 2);
    if (this.g(0x6E0A)) {
      this.s(0x64, this.g(0x6DFE) - 0x0B); this.s(0x65, this.g(0x6E00) - 4);
      this.s(0x64, this.g(0x6DFE) - 0x0D); this.s(0x65, this.g(0x6E00) + 4);
      this.s(0x6E0A, this.g(0x6E0A) + 1);
      if (this.g(0x6E0A) === 3) this.s(0x6E0A, 1);
    }
    if (this.g(0x6E0C)) {
      if (this.g(0x6E0A)) this.s(0x6E0C, 2);
      this.s(0x64, this.g(0x6DFE) + 0x0F); this.s(0x65, this.g(0x6E00));
      this.s(0x6E0C, this.g(0x6E0C) + 1);
      if (this.g(0x6E0C) === 4) this.s(0x6E0C, 1);
      [8, this.g(0x6DFE), this.g(0x6E00), 0x3F, 8].forEach((v, k) => this.s(EN2 + k, v));
    }
    this.bullets();
    if (this.g(0x6DFC)) {
      this.s(0x64, this.g(0x6DFE)); this.s(0x65, this.g(0x6E00));
      if (this.g(0x6E0C) === 0) [8, this.g(0x6DFE), this.g(0x6E00), 0x10, 5].forEach((v, k) => this.s(EN2 + k, v));
      this.s(0x6DFC, 1);
    }
    if (this.g(0x6E0C) === 0) {
      this.s(0x64, this.g(0x6DFE) + 0x10); this.s(0x65, this.g(0x6E00) + 2);
      this.s(0x6E4A, this.g(0x6E4A) + 1);
      if (this.g(0x6E4A) === 2) this.s(0x6E4A, 0);
    } else if (this.g(0x6E0A) === 0) {
      this.b2084(); this.b1F55();
    } else {
      if (this.g(0x6E08) === 0) { this.s(0x6E00, this.g(0x6E00) - 1); if (this.g(0x6E00) === 0x2A) this.s(0x6E08, 1); }
      if (this.g(0x6E08) === 1) { this.s(0x6E06, this.g(0x6E06) + 1); if (this.g(0x6E06) === 0x1E) this.s(0x6E08, 2); }
      if (this.g(0x6E08) === 2) this.b2046();
      if (this.g(0x6E08) === 3) { this.s(0x6E00, this.g(0x6E00) + 2); if (this.g(0x6E00) > 0x28) this.s(0x6E08, 4); }
      if (this.g(0x6E08) === 4) {
        this.s(0x6DFE, this.g(0x6DFE) - 2);
        if (this.g(0x6DFE) <= 0x18) {
          this.s(0x6E08, 2);
          if (this.g(0x6E34)) { this.s(0x6E0A, 0); this.s(0x6E08, 5); this.s(0x6E36, 0x0A); this.s(0x6E38, 0x14); this.s(0x6E3A, 0xF0); this.s(0x6E3C, 1); }
        }
      }
      this.b1F55();
    }
    if (this.g(0x6E08) === 0x12) { this.b20F0(); this.b210F(); this.b214F(); }
    if (this.g(0x6E08) === 0x13) { this.b2131(); this.b214F(); }
    if (this.g(0x6E08) > 0x13) this.b216E();
    if (this.g(0x6E3C)) {
      this.s(0x64, this.g(0x6DFE) + this.g(0x6E3A));
      this.s(0x6DEC, this.g(0x6E36)); this.s(0x6DEE, this.g(0x6E38));
      this.s(0x6DCA, 8); this.s(0x6DC8, 3);
      this.explosion();
      this.s(0x6E3C, this.g(0x6E3C) + 1);
      if (this.g(0x6E3C) === 7) {
        this.s(0x6E3C, 0);
        if (this.g(0x6E3E)) {
          this.s(0x6E40, this.g(0x6E40) + 1);
          this.s(0x6E3C, 1);
          if (this.g(0x6E40) === 7) { this.sound(2, 3); return 'end'; }
        }
      }
    }
    if (this.g(0x6E3E) === 0) {
      if (this.rand() <= 0x28) {
        this.s(0x6DFC, 0x53);
        this.s(0x6E42, this.g(0x6DFE) + 0x0A);
        this.s(0x6E44, this.g(0x6E00));
        this.aimed();
      }
    }
    return null;
  }
  b1F55() { if (this.g(0x6E08) === 5) this.b2046(); if (this.g(0x6E08) > 5) this.b20AD(); }
  b2046() {
    this.s(0x6E00, this.g(0x6E00) - 2);
    if (this.g(0x6E00) < ((div(this.g(0x6DDE), 0x23) + this.g(0x92) + 2) & 255)) this.s(0x6E08, this.g(0x6E08) + 1);
    if (this.g(0x6DFE) <= 0x28) this.s(0x6DFE, this.g(0x6DFE) + 3);
  }
  b2084() {
    if (this.g(0x6DFE) <= 0x2A) { this.s(0x6DFE, this.g(0x6DFE) + 2); this.s(0x6E0C, 3); return; }
    if (this.g(0x6E08) <= 4) this.s(0x6E08, 5);
  }
  b20AD() {
    this.s(0x6DFE, this.g(0x6DFE) + this.g((0x82E7 + this.w(0x6E08) - 6) & 0xFFFF));
    this.s(0x6E00, this.g(0x6E00) + 3);
    this.s(0x6E0C, 2);
    this.s(0x6E08, this.g(0x6E08) + 1);
    if (this.g(0x6E08) === 0x10) { this.s(0x6DFE, 0x2C); this.s(0x6E08, 5); }
  }
  b20F0() {
    if (this.g(0x94) < this.g(0x6DFE)) this.s(0x6DFE, this.g(0x94) + 2);
    else this.s(0x6DFE, this.g(0x6DFE) + 3);
  }
  b210F() {
    if (!(((this.g(0x92) + 0x0A) & 255) < this.g(0x6E00))) this.s(0x6E00, this.g(0x92) + 0x0A);
    else this.s(0x6E00, this.g(0x6E00) - 2);
  }
  b2131() { if (this.g(0x6E00) > 0x32) return; this.s(0x6E00, this.g(0x6E00) + 2); this.s(0x6DFE, this.g(0x6DFE) - 2); }
  b214F() { if (this.rand() <= 0x14) this.s(0x6E08, div(this.rand(), 0x56) + 0x12); }
  b216E() {
    this.s(0x6DFE, this.g(0x6DFE) + this.g((0x82E7 + this.w(0x6E08) - 0x14) & 0xFFFF));
    this.s(0x6E00, this.g(0x6E00) + 1);
    this.s(0x6E08, this.g(0x6E08) + 1);
    if (this.g(0x6E08) === 0x1F) this.s(0x6E08, 0x12);
  }
  bossHit() {
    this.s(0x6E46, this.g(0x6E46) + 1);
    if (this.g(0x6E46) === 0x1E) this.s(0x6E34, 1);
    if (this.g(0x6E46) === 0x3C) { this.s(0x6E0C, 0); this.s(0x6E08, 0x12); this.s(0x6E36, 3); this.s(0x6E38, 0x23); this.s(0x6E3A, 8); this.s(0x6E3C, 1); }
    if (this.g(0x6E46) === 0x64) { this.s(0x6E3E, 1); this.s(0x6E36, 0x14); this.s(0x6E38, 0x28); this.s(0x6E3A, 0); this.s(0x6E3C, 1); }
    this.sw(0x6E48, this.w(0x6E48) + 0x64);
  }
  buildRoom() {
    const written = [];
    buildRoom(this.m, 2, this.g(0x6D80), written);
    let a = BOX2;
    for (const [b, kept] of written) { for (let k = 0; k < 5; k++) this.s(a + k, b[k]); if (kept) a += 5; }
    this.s(a, 0xFF);
    this.sw(0x6DCE, a);
  }
  enterRoom() {
    this.clear(0x8A8E, 0x5A);
    this.sw(0x6D82, 0); this.sw(0x6D84, 0); this.s(0x6D86, 0); this.s(0x6D88, 0); this.s(0x6D8A, 0);
    this.buildRoom();
    this.enemiesOfRoom();
    this.s(0x6D8C, this.g(0x6D8E));
    this.objects();
    if (this.g(0x6D80) === 5) this.s(0x6D64, 5);
    if (this.g(0x6D80) === 0x16) this.s(0x92, 0);
    return 'play';
  }
  enemiesOfRoom() {
    if (this.g(0x6D80) === this.g(0x6D8C)) {
      for (let a = EN2; a < EN2 + 0x30; a++) { const t = this.g(a); this.s(a, this.g(a - 0x32)); this.s(a - 0x32, t); }
      return;
    }
    for (let k = 0; k < 0x32; k++) this.s(0x8A2A + k, this.g(EN2 + k));
    this.clear(EN2, 0x32);
    this.s(0x6DFA, 1);
    this.spawn();
    this.s(0x6DFA, 0);
  }
  objects() {
    const p = (0x3070 + this.g(0x2FB2 + this.w(0x6D80))) & 0xFFFF;
    this.sw(0x6DD0, p);
    const t = this.g(p);
    this.s(0x6E14, t);
    if (t === 0xFF) return;
    const d = this.w(0x6DCE);
    if (t === 2) {
      this.s(0x6D86, 1); this.sw(0x6E16, p);
      this.s(d + 5, 0xFF);
      if (this.g(0x6DA8)) { this.s(p + 7, this.g(p + 13)); this.s(p + 1, this.g(p + 14)); this.s(p + 6, this.g(p + 15)); this.s(p + 5, 0); }
    }
    if (t > 5) { for (let k = 0; k < 5; k++) this.s(d + k, this.g(p + k)); this.s(d + 5, 0xFF); this.sw(0x6D84, p); }
    if (t === 5) { for (let k = 0; k < 5; k++) this.s(d + k, this.g(p + k)); this.s(d + 5, 0xFF); this.sw(0x6D82, p); this.s(0x6E04, 1); }
  }
  dying() {
    this.s(0x6DC8, 3);
    this.s(0x6D70, this.g(0x6D70) + 1);
    if (this.g(0x6D70) === 0x1E) return this.restart();
    this.s(0x6DEC, 0x0F); this.s(0x6DEE, 0x28);
    this.s(0x6DCA, div(this.g(0x6D70), 3));
    this.s(0x64, this.g(0x94)); this.s(0x65, this.g(0x92));
    this.explosion();
    return this.rest(false);
  }
  restart() {
    if (this.g(0x6D6C)) return 'end';
    if (this.g(0x6D66) === 0) return 'over';
    this.s(0x73A0, 0);
    this.refill();
    for (const a of [0x6D6E, 0x6D70, 0x6D72, 0x6D74, 0x6D7A]) this.s(a, 0);
    this.s(0x6D76, 4); this.s(0x6D78, 6);
    this.sw(0x6D7C, 0); this.sw(0x6D7E, 0);
    this.s(0x6D80, this.g(0x6D64));
    this.s(0x92, 0x0E); this.s(0x94, 0x50);
    this.clear(0x8A2A, 0x64);
    this.buildRoom();
    return this.enterRoom();
  }
  room() { return this.g(0x6D80); }
  lives() { return this.g(0x6D66); }
  score() { return this.w(0x6DEA) * 100; }
  energy() { return 0xA7 - this.g(0x6DD2); }
  ammo() { return this.g(0x6D6A); }
}


// ---- a new game, as the game's start does (part I &016C-&0241, part II &0174-&0238) -----------------
function newGame(S, part) {
  if (part === 1) {
    S.clear(0x7274, 0x12C);
    for (let k = 0; k < 0xFF; k++) S.s(0x6E74 + k, S.g(0x7074 + k));    // the objects, fresh
    S.s(0x7274, 0); S.s(0x7276, 3); S.s(0x7278, 0); S.s(0x727A, 0x0A); S.s(0x727C, 3); S.sw(0x727E, 0);
  } else {
    S.clear(0x6D60, 0x12C);
    S.s(0x6D64, 0); S.s(0x6D66, 3); S.s(0x6D68, 3); S.s(0x6D6A, 0x19);
    for (let k = 0; k < 0xA0; k++) S.s(0x3070 + k, S.g(0x2FD0 + k));
  }
  S.restart();
}

// ---- drawing: where the game's own drawing calls put the sprites ------------------------------------
function blit(buf, S, a, y, x) {                      // &80E8: [h][w] then bytes; a 0 byte is transparent
  a &= 0xFFFF;
  const h = S.g(a), w = S.g(a + 1);
  y = y > 0x7F ? y - 256 : y; x = x > 0x7F ? x - 256 : x;
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const b = S.g(a + 2 + j * w + i);
    if (b && y + j >= 0 && y + j < H && x + i >= 0 && x + i < W) buf[(y + j) * W + x + i] = b;
  }
}

function drawPart1(S, buf) {
  const g = a => S.g(a), w = a => S.w(a);
  if (g(0x729C)) { const p = w(0x7326); for (let k = 0; k < 2; k++) blit(buf, S, 0x4FE8 + 0x1618, g(p + 14 * k + 4), g(p + 14 * k + 5)); }
  if (w(0x729A)) { const p = w(0x729A); if (g(p - 1)) blit(buf, S, w(p + 4), g(p), g(p + 1)); }
  if (w(0x7298)) { const p = w(0x7298); blit(buf, S, 0x4FE8 + 0x15D6, g(p + 1), g(p + 2)); }
  if (g(0x72A0)) blit(buf, S, 0x3450 + 0x1AEC + 0x22 * g(0x72A0), g(0x72EE) + 2, g(0x72F0));
  if (g(0x7294) === 0x0A && g(0x7284)) {
    blit(buf, S, 0x4FE8 + 0xAE8 + Math.floor(w(0x7284) / 4) * 0x13A, g(0x731C), g(0x731A));
    blit(buf, S, 0x4FE8 + 0xD5C, g(0x731C) + 0x18, g(0x731A));
  }
  for (const [y, x, a] of S.drawn) blit(buf, S, a, y, x);
  if (!g(0x7282) || g(0x7282) < 0x14) {
    blit(buf, S, 0x673E + w(0x72BC) + w(0x7292), g(0x94), g(0x92));
    if (g(0x7286)) blit(buf, S, w(0x7286) * 0x82 + 0x4FE8 + 0x15D0, (8 * g(0x72BA) + g(0x94) - 6) & 255, g(0x92) - 1);
  }
  for (let a = 0x8A68; a < 0x8A68 + 4 * w(0x7288); a += 4) if (g(a)) blit(buf, S, w(0x72E0), g(a + 1), g(a + 2));
  for (let a = 0x80C3; a < 0x80CF; a += 4) if (g(a)) blit(buf, S, 0x673E + 0x5D8 + g(a + 3), g(a + 1), g(a + 2));
  for (const a of [0x8ACC, 0x8AD1, 0x8AD6]) if (g(a)) blit(buf, S, 0x673E + 0x5F4, g(a + 1), g(a + 2));
  if (g(0x72A2) > 0 && g(0x72A2) <= 0x0B) blit(buf, S, 0x673E + 0x5EA, g(0x72F6), g(0x72B2));
  if (g(0x72A2) > 0x0B) for (let a = 0x8AA4; a < 0x8AC8; a += 5) blit(buf, S, 0x673E + 0x68A - ((g(a) * 0x42) & 255), g(a + 1), g(a + 2));
  for (let a = 0x8A7A; a < 0x8AA0; a += 4) if (g(a)) blit(buf, S, 0x673E + 0x606 + g(0x831E + g(a) + g(a + 3) - 1), g(a + 1), g(a + 2));
}

function drawPart2(S, buf) {
  const g = a => S.g(a), w = a => S.w(a);
  if (g(0x6D86)) {                                     // the lift and its cable (&2468)
    const p = w(0x6E16);
    blit(buf, S, 0x58DE + 0xBF2, g(p + 1), g(p + 2));
    blit(buf, S, 0x4732 + 0xAD4, (g(p + 1) - 0x20) & 255, g(p + 2) + 1);
  }
  if (w(0x6D82)) { const p = w(0x6D82); blit(buf, S, 0x58DE + 0xC44, g(p + 1), g(p + 2)); }          // the turret
  if (w(0x6D84)) { const p = w(0x6D84); blit(buf, S, (g(p) - 6) * 0x62 + 0x3328, g(p + 1), g(p + 2)); } // a pickup
  const b = w(0x6DAC);
  if (b) {                                             // the boss, in its pieces (&2215-&2306)
    const y = g(0x6DFE), x = g(0x6E00);
    if (g(0x6E0A)) {
      blit(buf, S, g(0x6E0A) * 0xC2 + b - 0xC2, (y - 0x0B) & 255, x - 4);
      blit(buf, S, g(0x6E0A) * 0x1A2 + b - 0x1E, (y - 0x0D) & 255, x + 4);
    }
    if (g(0x6E0C)) blit(buf, S, g(0x6E0C) * 0x182 + b + 0x416, y + 0x0F, x);
    if (g(0x6DFC)) blit(buf, S, g(0x6DFC) + b + 0x467, y, x);
    if (g(0x6E0C) === 0) blit(buf, S, g(0x6E4A) * 0x32 + b + 0x534, y + 0x10, x + 2);
  }
  for (const [y, x, a] of S.drawn) blit(buf, S, a, y, x);
  blit(buf, S, 0x6554 + w(0x6DA6) + w(0x6D7E), g(0x94), g(0x92));
  if (g(0x6D74)) blit(buf, S, w(0x6D74) * 0x82 + w(0x6DB4), (8 * g(0x6DA4) + g(0x94) - 6) & 255, g(0x92) - 1);
  for (const a of [0x8A8E, 0x8A92, 0x8A96]) if (g(a)) blit(buf, S, 0x6554 + 0x5B4 + g(a + 3), g(a + 1), g(a + 2));
  for (const a of [0x8A9E, 0x8AA3, 0x8AA8]) if (g(a)) blit(buf, S, 0x6554 + g(a) + 0x63B, g(a + 1), g(a + 2));
  for (const a of [0x8AAE, 0x8AB2, 0x8AB6]) if (g(a)) blit(buf, S, 0x6554 + 0x62A + g(a + 3), g(a + 1), g(a + 2));
  for (let a = 0x8ABA; a < 0x8AE0; a += 4) if (g(a)) blit(buf, S, S.w(0x8308 + g(a) + g(a + 3) - 1) + 0x6554 + 0x690, g(a + 1), g(a + 2));
}

// the play area as pen numbers, 120 x 112 (a mode 0 byte is two pixels)
function pens(roomPic, S, part) {
  const buf = Uint8Array.from(roomPic);
  (part === 1 ? drawPart1 : drawPart2)(S, buf);
  const out = new Uint8Array(W * 2 * H);
  for (let i = 0; i < buf.length; i++) {
    const b = buf[i];
    out[2 * i] = ((b >> 7) & 1) | (((b >> 3) & 1) << 1) | (((b >> 5) & 1) << 2) | (((b >> 1) & 1) << 3);
    out[2 * i + 1] = ((b >> 6) & 1) | (((b >> 2) & 1) << 1) | (((b >> 4) & 1) << 2) | ((b & 1) << 3);
  }
  return out;
}

const REGIONS = {
  1: { regions: [[0x0092, 1], [0x0094, 1], [0x7274, 0x12C], [0x8000, 0xCF], [0x8A68, 0x73], [0x6E74, 0xFF]],
       skip: [[0x7296, 1], [0x72E0, 2], [0x7302, 2], [0x7332, 2], [0x736C, 0x1C], [0x7388, 1], [0x83B7, 2], [0x83C4, 1]] },
  2: { regions: [[0x0092, 1], [0x0094, 1], [0x6D60, 0x130], [0x89D6, 0x112], [0x2FB2, 0x200], [0x8360, 1]],
       skip: [[0x6DCC, 1], [0x6E22, 2], [0x6E6C, 0x1C]] },
};

if (typeof module !== 'undefined') module.exports = { div, Mem, buildRoom, Part1, Part2, REGIONS, W, H, newGame, pens };
