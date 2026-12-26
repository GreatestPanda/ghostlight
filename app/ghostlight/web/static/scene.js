// The building: who is where, how they walk, and which room the light is in.
// It only shows what the pages already know. Nothing here changes a record.

export const ROOMS = [ // key, name, x, y, width, height and where the name sits, in drawing units
  ['stage', 'Lounge', 344, 400, 420, 246, 230], ['door', 'Lobby', 77, 396, 264, 250, 234], ['storage', 'Archive', 113, 186, 228, 208, 197], ['mirror', 'Mirror', 392, 186, 370, 212, 205],
  ['library', 'Library', 766, 186, 235, 208, 197], ['office', 'Office', 766, 396, 296, 250, 234], ['workshop', 'Workshop', 1058, 724, 140, 168, 155], ['trunks', 'Backups', 122, 660, 226, 232, 219],
  ['vault', 'Vault', 398, 660, 178, 232, 219], ['private', 'Private room', 581, 660, 242, 232, 219], ['emergency', 'Emergency vault', 827, 660, 152, 232, 219]];
const SPOTS = { stage: [548, 600], door: [122, 600], storage: [274, 372], mirror: [542, 372], library: [836, 372], office: [990, 600], trunks: [340, 856], vault: [428, 856], private: [570, 856], emergency: [822, 856], workshop: [1094, 856] };

export class Building {
  constructor(frame, onRoom) {
    this.frame = frame;
    this.svg = frame.querySelector('svg');
    this.all = (kind, k) => this.svg.querySelectorAll(`[data-${kind}="${k}"]`);
    this.turns = {};
    this.at = { you: [548, 600], cab: [0, 600], lib: [972, 368], ment: [806, 596], dog: [182, 600], tray: [0, 0] };
    this.face = { you: 1, lib: -1, ment: -1, dog: -1 };
    this.room = 'stage';
    this.up = { lib: false, ment: false, dog: false };
    for (const g of this.svg.querySelectorAll('[data-lit]')) { g.style.opacity = 0; g.style.transition = 'opacity .7s'; }
    for (const [k, on] of Object.entries({ vaultOpen: 0, emOpen: 0, note: 0, seven: 0, one: 0, reflect: 0, dogUp: 0, inside: 0, sheet: 0, upMent: 0, upLib: 0, vaultShut: 1, emShut: 1, outside: 1, stand: 1, dogDown: 1, sitLib: 1, sitMent: 1 })) this.show(k, on);
    for (const k of Object.keys(this.at)) this.put(k, ...this.at[k], 0);
    for (const k of Object.keys(this.face)) this.turn(k, this.face[k]);
    this.buttons = {};
    for (const [k, name] of ROOMS) {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'rm';
      b.append(Object.assign(document.createElement('span'), { textContent: name }));
      b.addEventListener('click', () => onRoom(k));
      frame.append(b);
      this.buttons[k] = b;
    }
    this.far = Object.assign(document.createElement('div'), { className: 'far', textContent: 'Far house' });
    frame.append(this.far);
    const phone = matchMedia('(max-width:999px)');
    const fit = () => this.fit(phone.matches);
    phone.addEventListener('change', fit);
    fit();
    this.light('stage');
    this.mark('stage');
  }

  // how much sky and rock to show
  fit(phone) {
    const top = phone ? 136 : 30, tall = phone ? 764 : 890, pc = (v, t) => `${(100 * v / t).toFixed(2)}%`;
    this.svg.setAttribute('viewBox', `0 ${top} 1200 ${tall}`);
    for (const [k, , x, y, w, h, label] of ROOMS) {
      Object.assign(this.buttons[k].style, { left: pc(x, 1200), top: pc(y - top, tall), width: pc(w, 1200), height: pc(h, tall) });
      this.buttons[k].firstChild.style.top = pc(label, h);
    }
    this.far.style.top = pc(662 - top, tall);
  }

  calm() { return matchMedia('(prefers-reduced-motion: reduce)').matches; }
  next(key) { this.turns[key] = (this.turns[key] || 0) + 1; return this.turns[key]; }
  later(ms, key, f) { const n = this.turns[key]; setTimeout(() => { if (this.turns[key] === n) f(); }, this.calm() ? 0 : ms); }
  show(k, on) { for (const g of this.all('show', k)) g.style.display = on ? '' : 'none'; }
  put(k, x, y, ms, ease = 'linear') {
    this.at[k] = [x, y];
    for (const g of this.all('move', k)) { g.style.transition = ms && !this.calm() ? `transform ${ms}ms ${ease}` : 'none'; g.style.transform = `translate(${x}px, ${y}px)`; }
  }
  turn(k, f) { this.face[k] = f; for (const g of this.all('flip', k)) g.style.transform = `scale(${k === 'ment' || k === 'dog' ? -f : f}, 1)`; }
  mark(room) { for (const [k, b] of Object.entries(this.buttons)) b.setAttribute('aria-pressed', String(k === room)); }

  light(room) {
    this.lamp = room;
    for (const g of this.svg.querySelectorAll('[data-lit]')) g.style.opacity = g.dataset.lit === room ? 1 : 0;
    for (const [k, name] of ROOMS) this.buttons[k].setAttribute('aria-label', name + (k === room ? ', light on' : ''));
  }

  // You and the dog walk the floors and take the lift between them
  travel(who, spot, pace, then) {
    this.next(who);
    if (this.calm()) { this.put(who, ...spot, 0); if (who === 'you') this.put('cab', 0, spot[1], 0); if (then) then(); return; }
    const path = this.at[who][1] === spot[1] ? [spot] : [[372, this.at[who][1]], [372, spot[1]], spot];
    const step = () => {
      const p = path[0], [x, y] = this.at[who];
      if (!p) { if (then) then(); return; }
      const ride = p[1] !== y;
      if (ride && this.at.cab[1] !== y) { const wait = Math.round(Math.abs(this.at.cab[1] - y) * 2.2); this.put('cab', 0, y, wait); this.later(wait + 60, who, step); return; }
      path.shift();
      const t = Math.round(Math.hypot(p[0] - x, p[1] - y) * (ride ? 3.4 : pace));
      if (!ride && p[0] !== x) this.turn(who, p[0] < x ? -1 : 1);
      this.put(who, ...p, t);
      if (ride) this.put('cab', 0, p[1], t);
      this.later(t, who, step);
    };
    step();
  }

  walk(room, then) {
    if (this.up.ment) this.dismiss();
    this.show('reflect', false);
    if (this.room === 'private') { this.show('inside', false); this.show('outside', true); this.show('stand', true); }
    if (this.room === 'vault') this.vault(false);
    this.room = room;
    this.mark(room);
    this.travel('you', SPOTS[room], 2, () => {
      if (room === 'mirror') { this.turn('you', 1); this.show('reflect', true); }
      if (room === 'office') this.turn('you', -1);
      if (then) then();
    });
    if (this.up.dog) this.wake();
  }

  sitInside(yes) { this.show('inside', yes); this.show('outside', !yes); this.show('stand', !yes); }
  vault(open) { this.show('vaultOpen', open); this.show('vaultShut', !open); }
  keys(list) { // which of the three holders have theirs
    'abc'.split('').forEach((k, i) => document.documentElement.style.setProperty(`--key-${k}`, list[i] ? '#ADB9E1' : '#0C1144'));
  }
  papers(n) { this.show('seven', n > 2); this.show('one', n > 0 && n < 3); }
  faint(v) { for (const g of this.svg.querySelectorAll('[data-faint]')) { g.style.transition = 'opacity .5s'; g.style.opacity = v; } }

  // The small lift takes the papers up and comes back for more
  lift() { this.next('tray'); this.put('tray', 0, -228, 1200, 'ease-in-out'); this.later(1500, 'tray', () => this.put('tray', 0, 0, 1200, 'ease-in-out')); }

  // The dog gets up only when there's something to say
  wake() {
    const s = SPOTS[this.room], here = this.room === 'door';
    if (!this.up.dog) { this.up.dog = true; this.show('dogUp', true); this.show('dogDown', false); }
    this.travel('dog', here ? [182, 600] : [s[0] - 105, s[1]], 2.1, () => this.turn('dog', here ? -1 : 1));
  }
  rest() {
    if (!this.up.dog) return;
    this.travel('dog', [182, 600], 2.3, () => { this.up.dog = false; this.turn('dog', -1); this.show('dogUp', false); this.show('dogDown', true); });
  }

  // The librarian floats. She can carry paper, but she can't turn a key.
  fly(x, y, ms) {
    const [cx] = this.at.lib;
    if (!this.up.lib) { this.up.lib = true; this.show('upLib', true); this.show('sitLib', false); }
    if (Math.abs(x - cx) > 20) this.turn('lib', x < cx ? -1 : 1);
    this.put('lib', x, y, ms, 'ease-in-out');
  }
  glide(x, y) {
    const [cx, cy] = this.at.lib;
    if (cy !== y && cx !== x) { this.fly(x, cy, 1100); this.later(1150, 'lib', () => this.fly(x, y, 1100)); return 2350; }
    this.fly(x, y, 1300);
    return 1400;
  }
  home() {
    const [x, y] = this.at.lib, sit = () => { this.up.lib = false; this.turn('lib', -1); this.show('sheet', false); this.show('upLib', false); this.show('sitLib', true); };
    if (y === 368) { this.fly(972, 368, 1300); this.later(1350, 'lib', sit); return; }
    this.fly(x, 368, 1000);
    this.later(1050, 'lib', () => { this.fly(972, 368, 1100); this.later(1150, 'lib', sit); });
  }
  fetch(from = 'storage') {
    this.next('lib');
    this.show('sheet', false);
    const [x, y] = from === 'workshop' ? [1032, 850] : [178, 368];
    this.later(this.glide(x, y), 'lib', () => { this.show('sheet', true); this.later(700, 'lib', () => this.home()); });
  }
  refuse(where) {
    const x = where === 'vault' ? 500 : 606, y = 850;
    this.next('lib');
    this.show('sheet', where !== 'vault');
    const nudge = (n) => {
      if (n) { this.fly(x + (n % 2 ? 7 : -7), y, 130); this.later(150, 'lib', () => nudge(n - 1)); return; }
      this.fly(x, y, 130);
      if (where !== 'vault') { this.show('note', true); this.show('sheet', false); }
      this.later(1300, 'lib', () => this.home());
    };
    this.later(this.glide(x, y), 'lib', () => nudge(4));
  }

  // The mentor comes when called
  call() {
    this.next('ment');
    this.up.ment = true;
    this.show('upMent', true); this.show('sitMent', false);
    const go = (x, y, ms, f) => { if (f) this.turn('ment', f); this.put('ment', x, y, ms, 'ease-in-out'); };
    go(806, 596, 0, -1);
    this.later(400, 'ment', () => { go(676, 596, 900, -1); this.later(950, 'ment', () => go(676, 368, 1000)); });
  }
  dismiss() {
    this.next('ment');
    const [x] = this.at.ment;
    this.put('ment', x, 596, 900, 'ease-in-out');
    this.later(950, 'ment', () => { this.turn('ment', 1); this.put('ment', 806, 596, 900, 'ease-in-out'); this.later(950, 'ment', () => { this.up.ment = false; this.turn('ment', -1); this.show('upMent', false); this.show('sitMent', true); }); });
  }
}
