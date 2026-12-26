// The page that holds it all together: which room is open, what's new, and what the dog has to say.
import { Building, ROOMS } from './scene.js';
import { h, get, send, act, btn, onSaid, onDone, day, clock, many, drop } from './parts.js';
import * as rooms from './rooms.js';

// where the address bar points, which room of the building that is, where its data comes from and who draws it
const PLACES = {
  lounge: ['stage', 'Lounge', 'today', rooms.lounge], lobby: ['door', 'Lobby', 'lobby', rooms.lobby], archive: ['storage', 'Archive', 'archive', rooms.archive], mirror: ['mirror', 'Mirror', 'mirror', rooms.mirror],
  library: ['library', 'Library', 'library', rooms.library], office: ['office', 'Office', 'office', rooms.office], workshop: ['workshop', 'Workshop', 'workshop', rooms.workshop], backups: ['trunks', 'Backups', 'backups', rooms.trunks],
  vault: ['vault', 'Vault', 'vault', rooms.vault], private: ['private', 'Private room', 'private', rooms.room], emergency: ['emergency', 'Emergency vault', 'emergency', rooms.emergency], settings: [null, 'Settings', 'settings', rooms.settings],
  paper: [null, 'Paper', 'paper', rooms.paper], page: [null, 'Page', 'page', rooms.page],
};
const BY_ROOM = Object.fromEntries(Object.entries(PLACES).filter(([, p]) => p[0]).map(([k, p]) => [p[0], k]));
const $ = (id) => document.getElementById(id);
const panel = $('panel');
const at = { now: null, keep: {}, query: {}, library: null, building: null, phone: !['localhost', '127.0.0.1'].includes(location.hostname), draw, again, say };
let place = '', rest = '', data = null, drawn = '', stale = '';

function where() {
  const raw = location.hash.slice(1) || 'lounge', [path, q] = raw.split('?');
  const [head, ...tail] = path.split('/');
  return [PLACES[head] ? head : 'lounge', tail.map(decodeURIComponent).join('/'), Object.fromEntries(new URLSearchParams(q || ''))];
}

// ---------------------------------------------------------------- going somewhere
async function go() {
  const [p, r, q] = where();
  if (p === 'private' && r === 'locked') { send('room-close').then((x) => say(x.said || 'Locked.'), () => {}); history.replaceState(null, '', '#private'); }
  const moved = p !== place;
  if (moved || r !== rest) at.keep = p === place && !r ? at.keep : {};
  [place, rest, at.query] = [p, r === 'locked' ? '' : r, q];
  drawn = '';
  const [room, title] = PLACES[place];
  document.title = `${title} · Ghostlight`;
  for (const b of $('chips').children) b.setAttribute('aria-pressed', String(b.dataset.at === place));
  if (room && moved) at.building.walk(room);
  try { await load(); } catch (e) { fail(e); }
  if (moved || rest) scrollTo({ top: rest && matchMedia('(max-width:999px)').matches ? Math.max(0, panel.offsetTop - 12) : 0, behavior: 'instant' }); // on a phone, one paper opens right at its title
}
async function load() {
  const [, , source] = PLACES[place], mine = location.hash;
  const got = await get(rest ? `${source}/${rest.split('/').map(encodeURIComponent).join('/')}` : source, at.query);
  if (mine !== location.hash) return;
  data = got;
  const text = JSON.stringify(got);
  if (text !== drawn) { drawn = text; draw(); }
}
function draw() {
  const [, title, , view] = PLACES[place], open = [...panel.querySelectorAll('details')].map((d) => d.open), y = scrollY, same = panel.dataset.at === location.hash;
  if (!at.now.ready) { show('Before the light goes on', rooms.welcome(at)); return; }
  show(title, view(data, at));
  if (same) { [...panel.querySelectorAll('details')].forEach((d, i) => { if (open[i]) d.open = true; }); scrollTo({ top: y, behavior: 'instant' }); }
  panel.dataset.at = location.hash;
}
function show(title, cards) {
  const lamp = at.now.lamp, room = PLACES[place][0], out = [];
  for (const x of at.now.dog) out.push(h('section.card.dog', {}, h('p.soft', {}, 'The watchdog'), h('h4', {}, x.text), h('div.row', {}, x.room && BY_ROOM[{ lobby: 'door', lounge: 'stage', archive: 'storage', backups: 'trunks' }[x.room]] !== place && x.level === 'act' ? btn(`Walk to the ${{ lobby: 'lobby', lounge: 'lounge', archive: 'archive', backups: 'backups' }[x.room] || x.room}`, () => { location.hash = x.room; }) : null, x.level === 'know' ? act('OK', 'dog-seen', { id: x.id }) : null)));
  if (at.now.ready && lamp.room !== 'stage' && lamp.room !== room && !rest && place !== 'settings' && !(place === 'lounge' && lamp.room === 'office' && lamp.jobs)) out.push(h('div.row', { style: 'justify-content:space-between' }, h('p.soft', {}, lamp.line, lamp.why ? ` ${lamp.why}` : ''), btn('Walk to the light', () => { location.hash = BY_ROOM[lamp.room]; })));
  if (stale) out.push(h('p.late', {}, stale));
  const head = h('div.row', { style: 'justify-content:space-between;flex-wrap:nowrap' }, h('h2', {}, title), btn(document.body.classList.contains('wide') ? 'Show the building' : 'More room', () => { document.body.classList.toggle('wide'); localStorage.setItem('wide', document.body.classList.contains('wide') ? '1' : ''); draw(); }, 'line tiny', { id: 'more' }));
  panel.replaceChildren(...out, head, h('div.cards', {}, cards), $('said') || h('div', { id: 'said', role: 'status' }));
}

// ---------------------------------------------------------------- what's new
async function look() {
  try {
    at.now = await get('now');
    stale = at.now.stale ? `The computer can’t be reached. This is how it was at ${clock(at.now.at)}, ${day(at.now.at)}.` : '';
  } catch (e) { stale = 'The computer can’t be reached.'; if (!at.now) throw e; }
  const n = at.now, b = at.building;
  b.light(n.lamp.room);
  b.papers(n.lamp.papers);
  if (n.dog.length) { if (!b.up.dog) b.wake(); } else b.rest();
  $('sub').textContent = [n.demo ? 'A made-up life' : '', `${new Date(n.at).toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' })}`, `lit ${n.uptime}% of the month`].filter(Boolean).join(' · ');
}
function busy() { // never redraw under someone's hands
  const el = document.activeElement;
  if (el && panel.contains(el) && ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)) return true;
  return [...panel.querySelectorAll('input:not([type=search]):not([type=checkbox]):not([type=file]),textarea')].some((x) => x.value !== x.defaultValue && x.value !== (x.getAttribute('value') || '') && !x.closest('form')?.dataset.clean && x.dataset.typed);
}
async function again(force) { try { await look(); if (force || !busy()) { drawn = ''; await load(); } } catch (e) { fail(e); } }
async function poll() {
  if (document.hidden) return;
  try { await look(); if (!busy()) await load(); } catch { /* the next round tries again */ }
}
let hush;
function say(text, no) {
  const el = $('said');
  if (!el) return;
  el.className = 'said' + (no ? ' no' : ''); el.textContent = text;
  clearTimeout(hush); hush = setTimeout(() => { el.className = ''; el.textContent = ''; }, no ? 9000 : 6000);
}
function fail(e) { if (at.now) { show(PLACES[place][1], [h('p', {}, e.message === 'Failed to fetch' ? 'The computer can’t be reached.' : e.message), h('div.row', {}, btn('Try again', () => go(), 'line'))]); } else panel.replaceChildren(h('h2', {}, 'The light is out'), h('p', {}, 'Ghostlight isn’t answering. Start it on the computer, then try again.'), h('div.row', {}, btn('Try again', () => location.reload()))); }

// ---------------------------------------------------------------- the first moment
async function begin() {
  at.building = new Building($('frame'), (k) => { const to = BY_ROOM[k]; if (location.hash === '#' + to) go(); else location.hash = to; });
  onSaid(say); onDone(again);
  if (localStorage.getItem('wide')) document.body.classList.add('wide');
  for (const [k, name] of ROOMS) $('chips').append(Object.assign(btn(name, () => { location.hash = BY_ROOM[k]; }), { className: '' }));
  [...$('chips').children].forEach((b, i) => { b.dataset.at = BY_ROOM[ROOMS[i][0]]; });
  panel.addEventListener('input', (e) => { e.target.dataset.typed = '1'; });
  $('add').addEventListener('click', () => { location.hash = 'lobby'; setTimeout(() => document.querySelector('.drop input[type=file]')?.click(), 600); });
  $('ask').addEventListener('click', () => { location.hash = 'library'; setTimeout(() => document.querySelector('input[name=question]')?.focus(), 700); });
  $('set').addEventListener('click', () => { location.hash = 'settings'; });
  addEventListener('hashchange', go);
  // Files dropped anywhere on the page go to the inbox
  addEventListener('dragover', (e) => e.preventDefault());
  addEventListener('drop', async (e) => { e.preventDefault(); const files = [...(e.dataTransfer?.files || [])]; if (!files.length) return; try { for (const f of files) await drop(f); say(`${many(files.length, 'paper')} in the inbox, for this evening.`); again(); } catch (err) { say(err.message, true); } });
  addEventListener('visibilitychange', poll);
  try { await look(); at.parts = at.now.ready ? [] : (await get('office')).parts; } catch (e) { fail(e); return; }
  if (!location.hash && at.now.lamp.room !== 'stage' && at.now.ready) history.replaceState(null, '', '#lounge');
  await go();
  setInterval(poll, 20000);
  if ('serviceWorker' in navigator && isSecureContext) navigator.serviceWorker.register('/sw.js').catch(() => {});
}
begin();
