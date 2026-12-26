// Small pieces every page is made of. Words from the records only ever go in as text, never as code.

export function h(tag, attrs, ...kids) {
  const [name, ...classes] = tag.split('.');
  const el = document.createElement(name || 'div');
  if (classes.length) el.className = classes.join(' ');
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'value' || k === 'checked' || k === 'open') el[k] = v;
    else if (k === 'style') el.style.cssText = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  add(el, kids);
  return el;
}
function add(el, kids) {
  for (const k of kids.flat(9)) if (k !== null && k !== undefined && k !== false && k !== '') el.append(k instanceof Node ? k : String(k));
}

let speak = () => {};
export function onSaid(f) { speak = f; }

async function reply(r) {
  let data = {};
  try { data = await r.json(); } catch { /* an empty answer */ }
  if (!r.ok) throw new Error(data.no || 'That didn’t work.');
  return data;
}
export async function get(name, query) {
  const q = query ? '?' + new URLSearchParams(Object.entries(query).filter(([, v]) => v !== undefined && v !== '')) : '';
  return reply(await fetch('/' + name + q));
}
export async function send(name, data = {}) {
  return reply(await fetch('/do/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Ghostlight': '1' }, body: JSON.stringify(data) }));
}
export async function drop(file, more = {}) {
  return reply(await fetch('/do/drop?' + new URLSearchParams(more), { method: 'POST', headers: { 'Content-Type': 'application/octet-stream', 'X-Ghostlight': '1', 'X-Name': encodeURIComponent(file.name) }, body: file }));
}

// A button that does one thing, says what came of it, and refreshes the room
let refresh = () => {};
export function onDone(f) { refresh = f; }
export function act(label, name, data, more = {}) {
  const b = h('button.bt' + (more.look ? '.' + more.look : ''), { type: 'button', 'aria-label': more.aria, 'aria-pressed': more.pressed, onclick: async () => {
    if (more.sure && !confirmOnce(b, more.sure)) return;
    b.disabled = true;
    try {
      const got = await send(name, typeof data === 'function' ? data() : data);
      if (more.then) await more.then(got);
      if (got.said && !more.quiet) speak(got.said);
      if (!more.stay) refresh();
    } catch (e) { speak(e.message, true); }
    b.disabled = false;
  } }, label);
  return b;
}
// Things that can't be taken back ask a second time, on the button itself
function confirmOnce(b, text) {
  if (b.dataset.sure) { delete b.dataset.sure; return true; }
  const was = [...b.childNodes];
  b.dataset.sure = '1';
  b.replaceChildren(text);
  setTimeout(() => { if (b.dataset.sure) { delete b.dataset.sure; b.replaceChildren(...was); } }, 5000);
  return false;
}
export function btn(label, onclick, look = '', more = {}) { return h('button.bt' + (look ? '.' + look.split(' ').join('.') : ''), { type: 'button', onclick, ...more }, label); }
export function link(label, to) { return h('button.link', { type: 'button', onclick: () => { location.hash = to; } }, label); }

export function field(label, name, more = {}) {
  const { type = 'text', choices, value, ...rest } = more;
  if (type === 'check') return h('label.check', {}, h('input', { type: 'checkbox', name, checked: !!value }), label);
  let el;
  if (choices) el = h('select', { name, ...rest }, choices.map((c) => { const [v, t] = Array.isArray(c) ? c : [c, c]; return h('option', { value: v, selected: String(v) === String(value ?? '') }, t); }));
  else if (type === 'area') { el = h('textarea', { name, ...rest }); el.value = value ?? ''; }
  else el = h('input', { type, name, value: value ?? '', autocomplete: 'off', ...rest });
  return h('label', {}, label, el);
}
export function form(name, label, fields, more = {}) {
  const f = h('form', { onsubmit: async (e) => {
    e.preventDefault();
    const data = { ...(more.data || {}) };
    for (const el of f.elements) if (el.name) data[el.name] = el.type === 'checkbox' ? el.checked : el.value;
    const b = f.querySelector('button[type=submit]');
    b.disabled = true;
    try {
      const got = await send(name, more.shape ? more.shape(data) : data);
      if (more.then) await more.then(got, data);
      f.dataset.clean = '1';
      f.reset();
      if (got.said && !more.quiet) speak(got.said);
      if (!more.stay) refresh();
    } catch (err) { speak(err.message, true); }
    b.disabled = false;
  } }, fields, h('div.row', {}, h('button.bt' + (more.look ? '.' + more.look : ''), { type: 'submit' }, label), more.extra));
  return f;
}
export function fold(title, ...kids) { return h('details', {}, h('summary', {}, title), kids); }
export function card(...kids) { return h('section.card', {}, kids); }
export function flat(...kids) { return h('section.card.flat', {}, kids); }
export function list(rows, draw, empty = '') { return rows.length ? h('ul.list', {}, rows.map((r) => h('li', {}, draw(r)))) : empty ? h('p.soft', {}, empty) : null; }
export function para(...t) { return h('p', {}, t); }
export function soft(...t) { return h('p.soft', {}, t); }

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export function day(iso, short) {
  if (!iso) return '';
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number), now = new Date();
  return `${short ? MONTHS[m - 1].slice(0, 3) : MONTHS[m - 1]} ${d}${y !== now.getFullYear() ? `, ${y}` : ''}`;
}
export function month(ym) { const [y, m] = ym.split('-').map(Number); return `${MONTHS[m - 1]}${y !== new Date().getFullYear() ? ` ${y}` : ''}`; }
export function clock(iso) { const [hh, mm] = iso.slice(11, 16).split(':').map(Number); return `${hh % 12 || 12}:${String(mm).padStart(2, '0')} ${hh < 12 ? 'AM' : 'PM'}`; }
export function size(n) { return n > 1e9 ? `${(n / 1e9).toFixed(1)} GB` : n > 1e6 ? `${(n / 1e6).toFixed(1)} MB` : n > 1e3 ? `${Math.round(n / 1e3)} KB` : `${n || 0} bytes`; }
export function money(n) { return '$' + Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
export function num(n) { return Number(n).toLocaleString('en-US', { maximumFractionDigits: 1 }); }
export function many(n, one, more) { return `${n} ${n === 1 ? one : more || one + 's'}`; }
export function marked(bit) { return String(bit).split(/⟦(.*?)⟧/).map((t, i) => (i % 2 ? h('mark', {}, t) : t)); }
export function bar(share) { return h('div.bar', { role: 'img', 'aria-label': `${Math.round(share * 100)}% of the way` }, h('i', { style: `width:${Math.max(1, Math.round(share * 100))}%` })); }
