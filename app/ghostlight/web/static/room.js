// The private room's own page. It talks only to the room's own program, and it keeps nothing in the browser.
import { h, get, send, btn, act, field, form, fold, card, flat, list, para, soft, day, onSaid, onDone, bar } from './parts.js';

const main = document.getElementById('room');
let now = null, tab = 'tonight', step = null, voice = true, hush, timer, recorder = null, draftText = '', shown = '';

// ---------------------------------------------------------------- always on this page
function always() {
  const p = now?.person;
  document.getElementById('always').replaceChildren(h('span', {}, 'If tonight is too much, stop here. Call or text ', h('strong', {}, '988'), ', day or night.', p?.name ? [' Or call ', h('strong', {}, p.name), ', who you picked for this: ', h('a', { href: 'tel:' + p.number.replace(/[^\d+]/g, '') }, p.number), '.'] : '', ' Nobody is contacted unless you do it.'));
}
function say(text, no) {
  const el = document.getElementById('said');
  if (!el) return;
  el.className = 'said' + (no ? ' no' : ''); el.textContent = text;
  clearTimeout(hush); hush = setTimeout(() => { el.className = ''; el.textContent = ''; }, 6000);
}
async function look(force) {
  try { now = await get('now'); } catch { main.replaceChildren(h('h1.ask', {}, 'The room is closed'), para('Open it again from the building.'), h('div.row', {}, btn('Back to the building', leave))); return; }
  always();
  const text = JSON.stringify(now);
  if (force || (text !== shown && !typing() && step === null)) { shown = text; draw(); }
}
const typing = () => ['TEXTAREA', 'INPUT'].includes(document.activeElement?.tagName);
const building = () => `${location.protocol}//${location.hostname}:${now ? now.main : 8410}/`;
function leave() { stopAll(); location.href = building() + '#private/locked'; }

// ---------------------------------------------------------------- the page
function draw() {
  const said = h('div', { id: 'said', role: 'status' });
  if (!now.person.name) { main.replaceChildren(h('h1.ask', {}, 'Before the first night'), para('Pick one person to call if a night ever gets too heavy. Their name and number stay on this page, in plain words. Nothing here can call them for you, and nothing here can tell anyone.'), card(form('person', 'Save', [field('Their name', 'name', { required: true }), field('Their number', 'number', { required: true, type: 'tel' })])), said); return; }
  if (step !== null) { main.replaceChildren(...asking(), said); return; }
  const tabs = [['tonight', 'Tonight'], ['slot', 'The slot'], ['write', 'Write'], ['back', 'Read back']];
  main.replaceChildren(h('div.row', { style: 'justify-content:space-between' }, h('h1.ask', {}, 'Private room'), btn('Leave and lock up', leave, 'line')), now.made_up && soft('This is the made-up life, so nothing here is really locked.') || '', h('div.tabs', {}, tabs.map(([k, t]) => btn(k === 'slot' && now.lines.length ? `${t} (${now.lines.length})` : t, () => { tab = k; draw(); }, 'line tiny', { 'aria-pressed': String(tab === k) }))), ...({ tonight, slot, write, back }[tab])(), said);
}

function tonight() {
  const c = now.call, out = [];
  if (now.heavy) out.push(card(h('h4', {}, `Some of tonight sounded heavy. ${now.person.name} would be better for that than this is.`), para('988 is there too, to call or text. The questions can wait.')));
  if (c && c.finished) {
    out.push(h('p.big', {}, 'That’s tonight’s call. It stays in this room.'));
    out.push(now.thinking ? soft(h('span.waiting'), 'The confidante is reading it and writing tomorrow’s questions. The room locks when that’s done.') : now.ai ? soft('Tomorrow’s questions are written.') : soft('The home AI is off, so tomorrow’s questions come from the ones written ahead.'));
    if (now.lines.length) out.push(card(h('h4', {}, `${now.lines.length} line${now.lines.length > 1 ? 's' : ''} could go to the librarian.`), h('div.row', {}, btn('Look at them', () => { tab = 'slot'; draw(); }))));
    out.push(fold('Read tonight’s call', c.answers.map((a) => h('div', {}, soft(a.ask), h('p.words', { style: 'font-family:inherit' }, a.text || (a.sound.length ? 'Only the sound was kept.' : 'Skipped.')), a.sound.map((s) => h('audio', { controls: true, preload: 'none', src: '/sound/' + s.replace('sound/', '').split('/').map(encodeURIComponent).join('/'), style: 'width:100%;margin-top:.4rem' }))))));
    return out;
  }
  const started = c && c.answers.length;
  out.push(para('About fifteen minutes. The confidante asks, and you talk or type. Skip anything you like.'), !now.ears && soft('The part that turns speech into words isn’t set up yet. Typing works, and spoken answers are kept as sound.'));
  out.push(h('div.row', {}, btn(started ? 'Go on with the call' : 'Start the call', async () => { now.call = await send('begin'); step = first(now.call); draw(); aloud(); })), h('label.check', {}, h('input', { type: 'checkbox', checked: voice, onchange: (e) => { voice = e.target.checked; } }), 'Read the questions aloud'));
  return out;
}
const asks = (c) => c.parts.flatMap((p, i) => p.ask.map((q, k) => ({ part: p, i, q, first: k === 0, last: k === p.ask.length - 1 })));
function first(c) { const all = asks(c), n = all.findIndex((x) => !c.answers.some((a) => a.part === x.part.name && a.ask === x.q)); return n < 0 ? all.length : n; }

// ---------------------------------------------------------------- one question at a time
function asking() {
  const c = now.call, all = asks(c);
  if (step >= all.length) return ending(c);
  const x = all[step], had = c.answers.find((a) => a.part === x.part.name && a.ask === x.q);
  const box = h('textarea', { 'aria-label': 'Your answer', placeholder: 'Type here, or answer out loud.' });
  box.value = draftText || had?.typed || '';
  box.addEventListener('input', () => { draftText = box.value; });
  const gone = Date.now() - (c.at?.[x.i] || ((c.at = c.at || {})[x.i] = Date.now()));
  const line = h('i', {});
  clearInterval(timer);
  timer = setInterval(() => { line.style.width = Math.min(100, (Date.now() - c.at[x.i]) / (x.part.minutes * 600)) + '%'; }, 1000);
  line.style.width = Math.min(100, gone / (x.part.minutes * 600)) + '%';
  const next = async (skip) => {
    await stopRecording();
    const text = skip ? '' : box.value.trim();
    draftText = '';
    try {
      const got = await send('answer', { part: x.part.name, ask: x.q, text });
      now = await get('now'); now.call.at = c.at;
      if (got.heavy) { tab = 'tonight'; step = null; now.heavy = true; speechSynthesis?.cancel(); draw(); return; }
    } catch (e) { say(e.message, true); return; }
    step += 1; draw(); aloud(); scrollTo(0, 0);
  };
  const talk = h('button.bt' + (recorder ? '.rec' : ''), { type: 'button', onclick: () => (recorder ? stopRecording().then(() => { draw(); say('Kept.'); }) : record(x)) }, recorder ? 'Stop' : 'Answer out loud');
  return [h('div.row', { style: 'justify-content:space-between' }, h('p.soft', {}, `${x.part.name}, ${x.part.minutes} minute${x.part.minutes > 1 ? 's' : ''}`), btn('Stop for tonight', () => { stopAll(); step = asks(now.call).length; draw(); }, 'text')), h('div.time', { 'aria-hidden': 'true' }, line), h('h1.ask', {}, x.q),
    box, h('div.row', {}, talk, btn(step === all.length - 1 ? 'Finish' : 'Next', () => next(false), 'line'), btn('Skip it', () => next(true), 'text'), btn('Hear it again', () => aloud(true), 'text')), had?.sound?.length ? soft('A spoken answer is kept with this one.') : ''];
}
function ending(c) {
  clearInterval(timer);
  const thread = c.answers.find((a) => a.part === 'The thread')?.text || '';
  const yes = (name, text) => h('label.check', {}, h('input', { type: 'checkbox', name }), text);
  return [h('h1.ask', {}, 'Tomorrow'), para('Three things can go to the stat page. Each one goes only if its box is ticked. Everything else stays here.'),
    card(form('finish', 'End the call', [
      field('Tomorrow’s frog: the biggest, most important thing', 'frog', { value: c.frog || '' }), field('Its first step', 'first'), field('Part of life', 'part', { choices: now.parts, value: 'Work' }), yes('send_frog', 'Put the frog on the stat page'),
      field('What’s in progress, for a low day', 'thread', { type: 'area', value: thread.split('\n')[0].slice(0, 300) }), yes('send_thread', 'Pass this on'),
      field('A low-battery card: if this, then that', 'card'), yes('send_card', 'Pass this on')], { then: () => { step = null; tab = 'tonight'; } }))];
}

// ---------------------------------------------------------------- the voice and the ears, both on this computer or phone
function aloud(force) {
  if (!('speechSynthesis' in window) || (!voice && !force) || step === null) return;
  const x = asks(now.call)[step];
  if (!x) return;
  speechSynthesis.cancel();
  const local = speechSynthesis.getVoices().filter((v) => v.localService && v.lang.startsWith('en'));
  if (!local.length) return; // a voice that needs the internet would send the question out, so it stays quiet
  const u = new SpeechSynthesisUtterance(x.q);
  u.voice = local.find((v) => /aria|jenny|samantha|female|zira/i.test(v.name)) || local[0]; u.rate = 0.95;
  speechSynthesis.speak(u);
}
async function record(x) {
  try {
    speechSynthesis?.cancel();
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }), parts = [];
    const r = new MediaRecorder(stream);
    r.ondataavailable = (e) => e.data.size && parts.push(e.data);
    r.done = new Promise((ok) => { r.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      const blob = new Blob(parts, { type: r.mimeType });
      if (blob.size > 2000) await fetch('/do/sound?' + new URLSearchParams({ part: x.part.name, ask: x.q, kind: r.mimeType }), { method: 'POST', headers: { 'Content-Type': 'application/octet-stream', 'X-Ghostlight': '1' }, body: blob });
      ok();
    }; });
    r.start(1000);
    recorder = r; draw();
  } catch { say('The microphone isn’t available here. Typing works.', true); }
}
async function stopRecording() { if (!recorder) return; const r = recorder; recorder = null; if (r.state !== 'inactive') r.stop(); await r.done; }
function stopAll() { stopRecording(); window.speechSynthesis?.cancel(); clearInterval(timer); }

// ---------------------------------------------------------------- the slot: the only way out
function slot() {
  const out = [para('The only way out of this room. A line goes through when you say yes to it, and nothing outside ever hears about the rest.')];
  for (const l of now.lines) {
    const box = h('input', { 'aria-label': 'The line', value: l.line, autocomplete: 'off' });
    out.push(card(soft(`One line could go to the librarian, from ${day(l.day)}:`), box, h('div.row', {}, act('Pass it on', 'line', () => ({ day: l.day, id: l.id, go: true, text: box.value })), act('Keep it here', 'line', { day: l.day, id: l.id, go: false }, { look: 'line' }))));
  }
  if (!now.lines.length) out.push(soft('Nothing is waiting.'));
  for (const a of now.ask_about) out.push(card(h('h4', {}, `Can the librarian know about ${a.topic}?`), h('div.row', {}, act('Yes', 'topic', { topic: a.topic, goes: 'yes' }), act('Never', 'topic', { topic: a.topic, goes: 'never' }, { look: 'line' }))));
  out.push(flat(h('h3', {}, 'Pass on a line of your own'), form('own-line', 'Pass it on', [field('One plain line', 'text', { required: true, placeholder: 'Sam offered his trailer' })], { look: 'line' })));
  out.push(flat(h('h3', {}, 'The sharing list'), list(now.list, (t) => [h('div.grow', {}, t.topic), h('span.soft', {}, t.goes === 'yes' ? 'can go through' : 'never'), act(t.goes === 'yes' ? 'Never' : 'Allow', 'topic', { topic: t.topic, goes: t.goes === 'yes' ? 'never' : 'yes' }, { look: 'line.tiny' })]), form('topic', 'Add', h('div.pair', {}, field('A topic', 'topic', { required: true }), field('Does it go through?', 'goes', { choices: [['yes', 'It can'], ['never', 'Never']] })), { look: 'line' }), soft('A line still needs a yes each time, even when its topic can go through.')));
  return out;
}
function write() { return [para('Anything, for no one. It stays in this room.'), card(form('write', 'Keep it', [field('', 'text', { type: 'area', required: true, 'aria-label': 'Your page', style: 'min-height:16rem' })], { then: (got) => { if (got.heavy) { tab = 'tonight'; now.heavy = true; } } }))]; }
function back() {
  const show = async (p, e) => { const spot = e.currentTarget.parentElement; if (spot.querySelector('.words')) { spot.querySelector('.words').remove(); return; } const got = await get(`page/${p.kind}/${encodeURIComponent(p.name)}`); spot.append(h('div.words', { style: 'flex:1 1 100%;max-height:none' }, got.text)); };
  return [flat(list(now.pages, (p) => [h('button.link', { type: 'button', onclick: (e) => show(p, e) }, p.kind === 'self-authoring' ? p.name : `${day(p.day)}${p.kind === 'journal' ? ', a page' : ''}`)], 'Nothing yet.')), soft('Self-authoring answers can go in the room’s self-authoring folder, while it’s unlocked. They show up here.')];
}

onSaid(say);
onDone(() => look(true));
addEventListener('beforeunload', stopAll);
window.speechSynthesis?.getVoices();
look(true);
setInterval(() => look(), 5000);
