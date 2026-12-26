// What each room says and does. Each one gets its data and gives back a stack of cards.
import { h, get, send, act, btn, link, field, form, fold, card, flat, list, para, soft, day, month, clock, size, money, num, many, marked, bar, drop } from './parts.js';

const AREAS = [['personal', 'Personal'], ['business', 'Business'], ['both', 'Both']];
const KIND = { who: 'Person or company', where: 'Place', thing: 'Thing', project: 'Project', matter: 'Open matter' };
const LETTERS = { A: 'Skipping these is serious', B: 'Skipping these is mild', C: 'Skipping these costs nothing', D: 'For someone else', E: 'To be dropped', '·': 'No letter yet' };
const paperLink = (d) => h('div.grow', {}, link(d.title, `paper/${d.id}`), h('div.soft.small', {}, [d.when && day(d.when), d.what, d.area !== 'personal' && d.area].filter(Boolean).join(', '), d.serious && !d.checked ? ', not checked yet' : ''));

// ---------------------------------------------------------------- the lounge
const why = (m) => [`${m.part}, about ${m.minutes} minutes.`, m.why && m.why !== 'Picked the night before' && `${m.why}.`, m.note].filter(Boolean).join(' ');
const doing = (m) => m.state === 'open'
  ? h('div.row', {}, act('Done', 'tick', { slot: m.slot, state: 'done' }), act('Not today', 'tick', { slot: m.slot, state: 'not today' }, { look: 'line' }))
  : h('div.row', {}, soft(m.state === 'done' ? 'Done.' : 'Not today.'), act('Put it back', 'tick', { slot: m.slot, state: 'open' }, { look: 'text' }));
export function lounge(d, at) {
  const [frog, ...small] = d.mix[0]?.slot === 'frog' ? d.mix : [null, ...d.mix];
  const left = d.mix.filter((m) => m.state === 'open');
  const out = [];
  if (d.low) out.push(card(h('h4', {}, 'A low day. One small job, and that’s all.'), d.low_card.thread && para('In progress: ', d.low_card.thread), d.low_card.cards.map((c) => para(c)), h('div.row', {}, act('It’s a level day after all', 'low-day', { yes: false }, { look: 'line' }))));
  if (frog && !d.low) out.push(h('section.card.lit', {}, h('p.soft', {}, 'First today'), h('h4', {}, frog.what), para(why(frog)), doing(frog)));
  for (const m of small) out.push(h('section.card', {}, h('div', {}, h('h4', {}, m.what), soft(why(m))), doing(m)));
  if (!d.mix.length) out.push(card(h('h4', {}, 'No jobs are waiting.'), soft('Add a few below, and a small mix gets picked each day.')));
  else if (!left.length) out.push(card(h('h4', {}, 'That’s the day’s mix.')));
  out.push(flat(h('h3', {}, 'Basics'), h('div.basics', {}, d.basics.map((b) => {
    const next = b.level === null || b.level === undefined ? 2 : b.level === 2 ? 1 : b.level === 1 ? 0 : 2, say = ['low', 'fine', 'good'][b.level] || 'not said';
    return h('button' + (b.level === 0 ? '.low' : ''), { type: 'button', 'aria-label': `${b.name}: ${say}. Tap to change it.`, onclick: async () => { await send('basics', { name: b.name, level: next }); at.again(); } }, b.name === 'Time with people' ? 'People' : b.name, h('b', {}, say === 'not said' ? '–' : say));
  }))));
  out.push(flat(h('h3', {}, 'Log it'), form('log', 'Log', h('div.inline', {}, h('input', { name: 'line', placeholder: 'bench 185x5', 'aria-label': 'One line to log', autocomplete: 'off', required: true })), { look: 'line' }), soft('Also: read 12, run 3 24:31, protein 40, credit 742.'), d.log.length ? fold(many(d.log.length, 'thing') + ' done today', list(d.log, (x) => h('div.grow', {}, x.what, h('span.soft', {}, `, ${x.part}`)))) : null));
  if (d.goal) out.push(goalCard(d.goal, true));
  if (d.people.length || d.tomorrow.length) out.push(flat(h('h3', {}, 'Who is coming up'), list([...d.people, ...d.tomorrow.map((p) => ({ ...p, later: true }))], (p) => h('div.grow', {}, h('div', {}, h('span.mono.soft', {}, `${p.later ? 'Tomorrow ' : ''}${p.at ? clock('0000-00-00T' + p.at) : 'All day'}  `), p.event, p.name && !p.event.includes(p.name.split(' ')[0]) ? `, ${p.name}` : ''), p.name && (p.open.length || p.papers.length || p.give.length) ? h('div.soft.small', {}, p.open.length ? `Open: ${p.open.join('; ')}. ` : '', p.give.length ? `${p.give.at(-1)}. ` : '', p.papers.length ? ['Papers: ', p.papers.map((x, i) => [i ? ', ' : '', link(x.one_line || x.what, `paper/${x.id}`)])] : '') : null))));
  out.push(flat(h('h3', {}, 'Coming up'), list(d.due, (q) => [h('div.grow', {}, h('span.mono.soft' + (q.when.startsWith('Was') ? '.late' : ''), {}, day(q.on_date, true) + '  '), q.doc ? link(q.what, `paper/${q.doc}`) : q.what, q.amount && !q.what.includes(q.amount) ? `, ${q.amount}` : '', q.confirmed ? '' : h('span.soft', {}, ' (not checked yet)')), act('Done', 'due-paid', { id: q.id }, { look: 'line.tiny', aria: `Done: ${q.what}` })], 'Nothing with a date.'),
    fold('Add a date', form('due-add', 'Add', [field('What', 'what', { required: true }), h('div.pair', {}, field('When', 'on', { type: 'date', required: true }), field('How much', 'amount', { inputmode: 'decimal' })), h('div.pair', {}, field('Part of life', 'part', { choices: d.parts.map((p) => p.name), value: 'Paperwork' }), field('Minutes', 'minutes', { type: 'number', value: 15, min: 1 }))]))));
  out.push(flat(h('h3', {}, 'Since each part of life got something'), d.parts.map((p) => {
    const more = h('div', { hidden: true, style: 'padding:.2rem 0 .8rem;display:flex;flex-direction:column;gap:.4rem' }, soft(p.in_tune, p.state ? `. Marked ${p.state}.` : '.'), p.last && soft(`Last: ${p.last.what}, ${day(p.last.day)}.`), p.next && soft(`Next: ${p.next}.`), h('div.dots', { role: 'img', 'aria-label': `${p.dots.filter(Boolean).length} days this month` }, p.dots.map((x) => h('i' + (x ? '.on' : '')))));
    return [h('button.part', { type: 'button', 'aria-expanded': 'false', onclick: (e) => { more.hidden = !more.hidden; e.currentTarget.setAttribute('aria-expanded', String(!more.hidden)); } }, h('span', {}, p.name), h('div.bar', { 'aria-hidden': 'true' }, h('i', { style: `width:${p.days === null ? 100 : Math.max(3, Math.min(100, p.days * 12.5))}%` })), h('span.mono', {}, p.days === null ? 'never' : p.days === 0 ? 'today' : many(p.days, 'day'))), more];
  })));
  out.push(flat(h('h3', {}, 'The other jobs'), ['A', 'B', 'C', '·', 'D', 'E'].filter((k) => d.tasks[k]).map((k) => fold(`${k === '·' ? '' : k + '. '}${LETTERS[k]} (${d.tasks[k].length})`, list(d.tasks[k], (j) => jobRow(j, d)))),
    fold('Add a job', form('job-add', 'Add', [field('What', 'text', { required: true }), h('div.pair', {}, field('Part of life', 'part', { choices: d.parts.map((p) => p.name) }), field('Minutes', 'minutes', { type: 'number', value: 15, min: 1 })), h('div.pair', {}, field('Comes back every how many days', 'every', { type: 'number', value: 0, min: 0 }), field('Letter', 'letter', { choices: [['', 'None yet'], 'A', 'B', 'C', 'D', 'E'] }))]))));
  if (d.goals.length) out.push(flat(h('h3', {}, 'Other goals'), d.goals.map((g) => goalCard(g))));
  if (d.wins.length) out.push(flat(h('h3', {}, 'Wins'), list(d.wins, (w) => [h('div.grow', {}, w.what), h('span.mono.soft', {}, day(w.day, true))])));
  if (d.contract) out.push(card(soft('The contract in force'), h('h4', {}, d.contract.rule), d.contract.state === 'paused' ? soft('Paused.') : h('div.row', {}, soft('Kept today?'), act('Yes', 'contract-day', { name: d.contract.name, kept: true }, { look: 'line.tiny', pressed: String(d.contract.today === 1) }), act('No', 'contract-day', { name: d.contract.name, kept: false }, { look: 'line.tiny', pressed: String(d.contract.today === 0) })), soft(`It ends ${day(String(d.contract.ends))}.`)));
  out.push(flat(h('h3', {}, 'Tomorrow’s frog'), d.next_frog ? para(`Picked: ${d.next_frog.what}.`) : soft('The biggest, most important thing. Pick it tonight and do it first.'), list(d.offers.slice(0, 4), (o) => [h('div.grow', {}, o.what, h('div.soft.small', {}, `${o.part}, ${o.minutes} minutes. ${o.why}.`)), act('Pick', 'frog', { what: o.what, part: o.part, minutes: o.minutes, job: o.job, due: o.due }, { look: 'line.tiny', aria: `Pick ${o.what}` })]),
    fold('Something else', form('frog', 'Pick it', [field('What', 'what', { required: true }), h('div.pair', {}, field('Part of life', 'part', { choices: d.parts.map((p) => p.name), value: 'Work' }), field('Minutes', 'minutes', { type: 'number', value: 30, min: 1 })), field('The first step', 'note')]))));
  out.push(flat(h('h3', {}, 'Music'), d.music.on && !at.phone ? h('div.row', {}, h('a.bt.line', { href: 'http://localhost:4533', target: '_blank', rel: 'noopener', style: 'display:inline-flex;align-items:center;text-decoration:none' }, 'Open Navidrome')) : d.music.on ? soft('It’s playing from the computer. Open it in the phone’s music app.') : soft(d.music.any ? 'The files are here. Navidrome isn’t on.' : 'Your own files go in the music folder, and Navidrome plays them here and on the phone.')));
  if (!d.low) out.push(h('div.row', {}, act('Call it a low day', 'low-day', { yes: true }, { look: 'text' })));
  return out;
}
function jobRow(j, d) {
  return [h('div.grow', {}, j.text, h('div.soft.small', {}, `${j.part}, ${j.minutes} minutes${j.every ? `, every ${many(j.every, 'day')}` : ''}${j.by ? `, by ${day(j.by)}` : ''}`)), act('Done', 'job-done', { key: j.key }, { look: 'line.tiny', aria: `Done: ${j.text}` }),
    h('div', { style: 'flex:1 1 100%' }, fold('Change it', form('job-change', 'Save', [field('What', 'text', { value: j.text }), h('div.pair', {}, field('Part of life', 'part', { choices: d.parts.map((p) => p.name), value: j.part }), field('Letter', 'letter', { choices: [['', 'None'], 'A', 'B', 'C', 'D', 'E'], value: j.letter })), h('div.pair', {}, field('Minutes', 'minutes', { type: 'number', value: j.minutes, min: 1 }), field('Every how many days', 'every', { type: 'number', value: j.every, min: 0 }))], { data: { key: j.key }, extra: act('Drop it', 'job-change', { key: j.key, drop: true }, { look: 'text', sure: 'Drop it for good?' }) })))];
}
function goalCard(g, main) {
  const unit = g.unit ? ` ${g.unit}` : '';
  return h(main ? 'section.card' : 'div', main ? {} : { style: 'display:flex;flex-direction:column;gap:.5rem;padding:.4rem 0' }, main && soft('The main goal'), h('h4', {}, g.goal), bar(g.share), para(h('span.mono', {}, num(g.now)), ` of `, h('span.mono', {}, num(g.to)), unit, '. ', h('span.soft', {}, g.course)), g.next && para('Next: ', g.next));
}

// ---------------------------------------------------------------- the lobby
export function lobby(d, at) {
  const now = at.now, last = d.last, needs = d.held.length + d.questions.filter((q) => q.soon).length;
  const pick = h('input', { type: 'file', multiple: true, 'aria-label': 'Pick files' });
  const soon = h('input', { type: 'checkbox' }), side = h('select', { 'aria-label': 'Business or personal' }, h('option', { value: '' }, 'Work it out'), h('option', { value: 'personal' }, 'Personal'), h('option', { value: 'business' }, 'Business'));
  const put = async (files) => { for (const f of files) { try { const got = await drop(f, { now: soon.checked ? '1' : '', area: side.value }); at.say(got.said); } catch (e) { at.say(e.message, true); } } at.again(); };
  pick.addEventListener('change', () => put(pick.files));
  const zone = h('div.drop', { ondragover: (e) => { e.preventDefault(); zone.classList.add('over'); }, ondragleave: () => zone.classList.remove('over'), ondrop: (e) => { e.preventDefault(); e.stopPropagation(); zone.classList.remove('over'); put(e.dataTransfer.files); } }, h('h4', {}, 'Add papers'), pick, h('div.pair', {}, h('label', {}, 'Side', side), h('label.check', {}, soon, 'Needed right away')));
  const out = [];
  if (last && (last.filed || needs)) out.push(h('p.big', {}, `${last.filed} filed.${needs ? ` ${needs} need${needs === 1 ? 's' : ''} you.` : ''}`));
  out.push(...d.held.map((x) => card(h('h4', {}, `“${x.name}” looks like it holds ${x.why}.`), soft('No AI has read it. Move what matters to the vault, then clear it from here.'), h('div.row', {}, act('It’s in the vault now', 'held', { id: x.id, choice: 'moved' }, { sure: 'Delete this file?' }), act('It’s fine, file it', 'held', { id: x.id, choice: 'file' }, { look: 'line' })))));
  out.push(...d.questions.filter((q) => q.soon).map((q) => question(q)));
  out.push(flat(h('h3', {}, 'On the table'), d.count ? [soft(`${many(d.count, 'paper')} waiting for this evening, at ${clock('0000-00-00T' + d.evening)}.`), list(d.waiting.slice(0, 12), (w) => [h('div.grow', {}, w.name), h('span.mono.soft', {}, size(w.size))])] : soft('Nothing is waiting.'), d.phone ? soft(`${many(d.phone, 'file')} from the phone ${d.phone === 1 ? 'comes' : 'come'} in this evening too.`) : null, d.count || d.phone ? h('div.row', {}, act('File them now', 'file-now', {}, { look: 'line', then: () => at.building.lift() })) : null));
  out.push(zone);
  out.push(flat(h('h3', {}, 'A quick note'), form('note', 'Keep it', [field('What to keep', 'text', { type: 'area', required: true })], { look: 'line' })));
  const l = now.lift;
  out.push(flat(h('h3', {}, 'The lift'), l.doing ? para(h('span.waiting'), `Reading ${l.doing}.`, l.waiting > 1 ? ` ${many(l.waiting - 1, 'more waits', 'more wait')}.` : '') : l.waiting ? para(`${many(l.waiting, 'paper waits', 'papers wait')} for the home AI. They can already be found by any word.`) : soft('Every paper has its card.'), l.ai === 'off' ? soft('Ollama isn’t running.') : l.ai === 'none' ? soft('Ollama is on, but no model is installed yet.') : soft(`Read by ${l.ai}, on this computer.`), l.unheard ? soft(`${many(l.unheard, 'recording waits', 'recordings wait')} to be heard. More setup, 3, sets that up.`) : null));
  const rest = d.questions.filter((q) => !q.soon);
  if (rest.length) out.push(flat(fold(`${many(rest.length, 'question')} for the weekly review`, rest.map((q) => question(q)))));
  if (d.stuck.length) out.push(flat(h('h3', {}, 'Couldn’t be read'), list(d.stuck, (s) => [h('div.grow', {}, link(s.name, `paper/${s.doc}`)), act('Try again', 'read-again', { id: s.doc }, { look: 'line.tiny' })])));
  out.push(flat(h('h3', {}, 'Filed lately'), list(d.recent, paperLink, 'Nothing yet.')));
  return out;
}
export function question(q) {
  const more = h('input', { 'aria-label': 'Your answer', placeholder: q.kind === 'what' ? 'What is it?' : 'Answer', autocomplete: 'off', style: 'flex:1 1 10rem;width:auto' });
  const say = (c, extra) => act(c, 'answer', () => ({ id: q.id, choice: c, more: extra ? more.value : '' }), { look: c === q.choices[0] ? '' : 'line' });
  const rows = q.kind === 'open' ? [h('div.inline', {}, more, say('Answer', true)), h('div.row', {}, act('Leave it', 'answer', { id: q.id, choice: 'Leave it' }, { look: 'text' }))]
    : q.kind === 'what' ? [h('div.row', {}, say('Yes')), h('div.inline', {}, more, say('No', true))] : h('div.row', {}, q.choices.map((c) => say(c)));
  return card(h('div', {}, q.doc ? link(q.title, `paper/${q.doc}`) : null, h('h4', {}, q.text)), q.left_out.length ? fold('What was left out', q.left_out.map((t) => soft(t))) : null, rows);
}

// ---------------------------------------------------------------- one paper
export function paper(d, at) {
  const picture = d.kind === 'picture', url = `/original/${d.id}`;
  const out = [h('div.row', {}, btn('Back', () => history.back(), 'line tiny')), h('p.big', {}, d.title), soft([day(d.when), d.what, d.area].filter(Boolean).join(', '), '.')];
  if (d.waiting) out.push(soft(h('span.waiting'), 'It’s in line for the home AI.'));
  out.push(...d.questions.map((q) => question(q)));
  if (d.summary) out.push(card(para(d.summary), d.context && para(d.context), d.serious && !d.checked ? h('p.soft', {}, `This one is ${{ money: 'about money', legal: 'a legal paper', medical: 'a medical paper' }[d.serious]}. Compare it with the original before counting on it.`) : null, h('div.row', {}, d.checked ? [soft('Checked against the original.'), act('Not checked after all', 'checked', { id: d.id, yes: false }, { look: 'text' })] : act('It matches the original', 'checked', { id: d.id }, { look: 'line' }))));
  if (d.due.length) out.push(flat(h('h3', {}, 'Due'), list(d.due, (q) => [h('div.grow', {}, `${q.when}: ${q.what}${q.amount && !q.what.includes(q.amount) ? ', ' + q.amount : ''}`), act('Done', 'due-paid', { id: q.id }, { look: 'line.tiny' }), act('Not a real date', 'due-drop', { id: q.id }, { look: 'text' })])));
  if (d.facts.length) out.push(flat(h('h3', {}, 'Amounts and dates'), list(d.facts, (f) => [h('div.grow', {}, f.label[0].toUpperCase() + f.label.slice(1), f.quote && h('div.soft.small', {}, `“${f.quote}”`)), h('span.mono', {}, f.kind === 'date' ? day(f.value) : f.value)])));
  const kinds = Object.entries(d.threads);
  if (kinds.length) out.push(flat(h('h3', {}, 'Linked to'), list(kinds.flatMap(([k, rows]) => rows.map((t) => ({ ...t, kind: k }))), (t) => [h('div.grow', {}, link(t.name, `page/${t.kind}/${encodeURIComponent(t.name)}`)), h('span.soft.small', {}, t.part && t.kind === 'who' ? t.part : KIND[t.kind].toLowerCase())])));
  if (d.related.length) out.push(flat(h('h3', {}, 'Belongs with'), list(d.related, paperLink)));
  if (d.parts.length) out.push(flat(h('h3', {}, 'Came with it'), list(d.parts, paperLink)));
  out.push(flat(h('h3', {}, 'The original'), !d.here ? h('p.late', {}, 'The file isn’t in the archive. The Archive page can bring it back from a backup.') : picture ? h('img.look', { src: url + '?look=1', alt: d.title, loading: 'lazy' }) : d.ending === '.pdf' ? h('iframe.look', { src: url, title: d.title }) : null, h('div.row', {}, h('a.bt.line', { href: url, target: '_blank', rel: 'noopener', style: 'display:inline-flex;align-items:center;text-decoration:none' }, 'Open it'), h('a.bt.text', { href: url + '?save=1' }, 'Save a copy')), soft(`${d.file}, ${size(d.bytes)}. Filed ${day(d.filed)}. It never changes.`)));
  if (d.text) out.push(flat(fold('Every word on it', soft(`Read by ${d.read_by}${d.sure < 0.9 ? `, ${Math.round(d.sure * 100)}% sure` : ''}.`), h('div.words', {}, d.text))));
  const value = field('The right answer', 'value', { required: true });
  const what = field('What’s wrong', 'field', { choices: [['area', 'Business or personal'], ['what', 'What kind of paper it is'], ['when', 'The date'], ['one_line', 'Its title'], ['who', 'People and companies'], ['where', 'Places'], ['thing', 'Things'], ['project', 'Projects'], ['paper', 'Where the paper copy is']] });
  const hint = () => { const k = what.lastChild.value, i = value.lastChild; i.placeholder = { area: 'personal, business or both', when: '2026-12-31', who: 'Sam Okafor; Northline Mutual', paper: 'box 3, folder 12' }[k] || ''; i.type = k === 'when' ? 'date' : 'text'; i.value = { what: d.what, when: d.when, one_line: d.title, area: d.area, paper: d.paper }[k] ?? (d.threads[k] || []).map((t) => t.name).join('; '); };
  what.lastChild.addEventListener('change', hint); hint();
  out.push(flat(fold('Something’s wrong', soft('A fix is kept on its own list, so no AI can undo it.'), form('correct', 'Fix it', [what, value, d.sender && field(`For everything from ${d.sender}`, 'all', { type: 'check' })], { data: { id: d.id }, shape: (x) => ({ ...x, reach: x.all ? 'one sender' : 'one item' }) }), h('div.row', {}, act('Have it read again', 'read-again', { id: d.id }, { look: 'text' }), d.summary && act('Take the card back', 'undo', { id: d.id }, { look: 'text', sure: 'Take back what the AI wrote?' }))), d.made_by && soft(`Card ${d.made_by === 'made by hand' ? d.made_by : `written by ${d.made_by}`} on ${day(d.card_on)}.`)),
    flat(fold('Take it out', soft('For a paper that shouldn’t be here. Its file, its text and its card are deleted. Older backups and the notes’ history still have it.'), h('div.row', {}, act('Take it out for good', 'take-out', { id: d.id }, { look: 'line', sure: 'Delete it for good?', stay: true, then: () => { location.hash = 'archive'; } })))));
  return out;
}

// ---------------------------------------------------------------- one person, thing, place, project or matter
export function page(d, at) {
  const out = [h('div.row', {}, btn('Back', () => history.back(), 'line tiny')), h('p.big', {}, d.name)];
  if (d.kind === 'who') {
    out.push(soft([d.last_talked && `Last talked ${day(d.last_talked)}`, d.contact.phone, d.contact.email].filter(Boolean).join(', ') || 'No contact details here.'), h('div.row', {}, act('Talked today', 'talked', { person: d.name }, { look: 'line.tiny' })));
    if (d.summary) out.push(card(para(d.summary)));
    if (d.open.length) out.push(flat(h('h3', {}, 'Still open'), list(d.open, (t) => t)));
    out.push(...d.suggested.map((t) => tieAsk(t)));
    out.push(flat(h('h3', {}, 'What this tie opens'), list(d.ties, (t) => [h('div.grow', {}, `${t.thing[0].toUpperCase()}${t.thing.slice(1)}: ${t.reach}`, h('div.soft.small', {}, `${t.sure_now[0].toUpperCase()}${t.sure_now.slice(1)}, last checked ${month(t.checked.slice(0, 7))}. ${t.note}`)), act('No longer', 'tie-end', { id: t.id }, { look: 'text', sure: 'End this one?' })], 'Nothing yet.'), fold('Add or change one', tieForm(at.library, d.name))));
    for (const [which, title, rows] of [['matters', 'What matters to them', d.matters], ['give', 'Give and take', d.give]]) out.push(flat(h('h3', {}, title), list(rows, (t) => t, 'Nothing yet.'), form('person-line', 'Add', h('div.inline', {}, h('input', { name: 'line', 'aria-label': title, required: true, autocomplete: 'off' })), { data: { person: d.name, which }, look: 'line' })));
    if (d.cards.length) out.push(flat(h('h3', {}, 'Papers'), list(d.cards, (c) => paperLink({ id: c.id, title: c.one_line, when: c.when_date, what: c.what, area: 'personal' }))));
    return out;
  }
  out.push(soft(`${KIND[d.kind]}, ${d.area}.`));
  if (d.kind === 'matter') out.push(card(form('matter', 'Save', [h('div.pair', {}, field('Where it stands', 'status', { choices: ['open', 'waiting', 'done'], value: d.status }), field('What’s next', 'next', { value: d.next }))], { data: { name: d.name }, look: 'line' })));
  if (d.summary) out.push(card(para(d.summary)));
  if (d.body && d.body !== `# ${d.name}`) out.push(flat(h('div.words', {}, d.body.replace(`# ${d.name}`, '').trim())));
  out.push(flat(h('h3', {}, 'Papers'), list(d.cards, paperLink, 'Nothing is linked here yet.')), soft('The note is ', h('span.mono', {}, d.note), '. Anything typed there stays.'));
  return out;
}
const tieAsk = (t) => card(soft('From the private room’s handoff'), h('h4', {}, `${t.person}: ${t.thing}, ${t.reach}. Right?`), h('div.row', {}, act('Yes', 'tie-settle', { id: t.id, yes: true }), act('No', 'tie-settle', { id: t.id, yes: false }, { look: 'line' })));
function tieForm(lib, person) {
  const things = h('datalist', { id: 'things' }, (lib?.things || []).map((t) => h('option', { value: t }))), names = h('datalist', { id: 'names' }, [...new Set([...(lib?.people || []).map((p) => p.name), ...(lib?.contacts || [])])].map((t) => h('option', { value: t })));
  return form('tie-add', 'Save', [things, names, person ? null : field('Who', 'person', { list: 'names', required: true }), field('What', 'thing', { list: 'things', required: true, placeholder: 'a truck, tools, tax know-how' }), h('div.pair', {}, field('How far it goes', 'reach', { choices: lib?.reach || ['has one', 'would share it in person', 'would hand it over'] }), field('How sure', 'sure', { choices: lib?.sure || ['offered', 'has happened', 'a guess'], value: 'a guess' })), field('A note', 'note')], { data: person ? { person } : {} });
}

// ---------------------------------------------------------------- the archive
export function archive(d, at) {
  const pick = at.query, set = (more) => { const q = new URLSearchParams({ ...pick, ...more }); for (const [k, v] of [...q]) if (!v) q.delete(k); location.hash = 'archive' + (String(q) ? '?' + q : ''); };
  const out = [soft('Personal and business are kept apart. Originals never change.')], bad = d.damaged;
  if (bad.length) out.push(card(h('h4', {}, bad.length === 1 ? 'One original isn’t as it was filed.' : `${bad.length} originals aren’t as they were filed.`), list(bad, (x) => [h('div.grow', {}, link(x.title, `paper/${x.id}`), h('div.soft.small', {}, x.how === 'gone' ? 'Its file is gone.' : 'Its file changed.')), act(x.how === 'gone' ? 'Meant to be gone' : 'Right as it is', 'accept', { id: x.id }, { look: 'text', sure: 'Sure?' })]),
    d.copies.length ? h('div.row', {}, d.copies.map((p) => act(`Bring back from ${p.label}`, 'bring-back', { place: p.place }))) : soft('There’s no backup yet to bring it back from.')));
  const side = (area) => d.folders.filter((f) => f.area === area);
  for (const [area, name] of [['personal', 'Personal'], ['business', 'Business'], ['both', 'Both'], ['unsorted', 'Not sorted yet']]) {
    const rows = side(area);
    if (rows.length && !pick.what && !pick.year) out.push(flat(h('h3', {}, name), list(rows, (f) => [h('div.grow', {}, h('button.link', { type: 'button', onclick: () => set({ area, year: f.year }) }, f.year), f.summary && h('div.soft.small', {}, f.summary)), h('span.mono.soft', {}, many(f.n, 'paper'))])));
  }
  if (pick.area || pick.year || pick.what) out.push(h('div.row', {}, para([pick.area && pick.area[0].toUpperCase() + pick.area.slice(1), pick.year, pick.what].filter(Boolean).join(', ')), btn('Show everything', () => set({ area: '', year: '', what: '' }), 'text')));
  if (d.kinds.length > 1) out.push(h('div.row', {}, d.kinds.map((k) => btn(`${k.what} ${k.n}`, () => set({ what: k.what }), 'line tiny'))));
  out.push(finder(at), flat(h('h3', {}, 'Papers'), list(d.papers, paperLink, 'Nothing is filed yet.')));
  out.push(flat(para(`${many(d.count, 'original')}, ${size(d.bytes)}.`), soft(d.check ? `Last checked for damage ${day(d.check.at)}.` : 'Not checked for damage yet. That happens once a month and before each backup.'), h('div.row', {}, act('Check them now', 'check-originals', {}, { look: 'line' }), act('Open the folder', 'open-folder', { which: 'archive' }, { look: 'text' }))));
  return out;
}
function finder(at, area = '') {
  const box = h('input', { type: 'search', 'aria-label': 'Find any word', placeholder: 'Any word', autocomplete: 'off', value: at.keep.find || '' }), found = h('div', {});
  let n = 0;
  const go = async () => {
    const q = box.value.trim(), mine = ++n;
    at.keep.find = q;
    if (!q) { found.replaceChildren(); return; }
    const got = await get('find', { q, area });
    if (mine === n) found.replaceChildren(results(got.found));
  };
  let wait;
  box.addEventListener('input', () => { clearTimeout(wait); wait = setTimeout(go, 220); });
  if (box.value) go();
  return flat(h('h3', {}, 'Find'), h('form', { onsubmit: (e) => { e.preventDefault(); at.building.fetch(); go(); } }, box), found);
}
function results(rows) {
  const from = { records: '', pages: 'your notes', shelf: 'the shelf', project: 'a project folder' };
  return list(rows, (r) => h('div.grow', {}, r.doc ? link(r.title, `paper/${r.doc}`) : r.file ? h('a', { href: `/shelf-file/${r.file}`, target: '_blank', rel: 'noopener' }, r.title) : r.kind !== 'folder' ? link(r.title, `page/${r.kind}/${encodeURIComponent(r.title)}`) : r.title, h('div.soft.small', {}, [r.when && day(r.when), r.what, from[r.from], r.page > 1 && `page ${r.page}`].filter(Boolean).join(', ')), r.bit && h('div.small', {}, marked(r.bit))), 'Nothing has those words.');
}

// ---------------------------------------------------------------- the mirror
export function mirror(d, at) {
  const shots = d.snapshots, year = shots.filter((s) => s.month < d.month), keep = at.keep;
  const some = [2, 5, 11].map((i) => year[Math.min(i, year.length - 1)]).filter(Boolean).filter((s, i, a) => a.findIndex((x) => x.month === s.month) === i);
  const at_ = keep.snap && shots.find((s) => s.month === keep.snap), out = [];
  if (!d.stats.some((s) => s.now !== null) && !shots.length) out.push(soft('It’s blank for now. Type in a number, or drop a file from a bank or a workout app in the feeds folder.'));
  if (some.length) out.push(h('div.row', {}, btn('Today', () => { keep.snap = ''; at.draw(); }, 'line tiny', { 'aria-pressed': String(!at_) }), some.map((s) => btn(month(s.month), () => { keep.snap = s.month; at.draw(); }, 'line tiny', { 'aria-pressed': String(at_ && at_.month === s.month) }))));
  at.building.faint(at_ ? Math.max(0.36, 1 - 0.055 * (shots.findIndex((s) => s.month === at_.month) + 1)) : 1);
  out.push(h('div', {}, d.stats.map((s) => {
    const old = at_ && at_.numbers.find((n) => n.name === s.name), past = !at_ && (s.year || s.month), said = at_ ? old && old.said : s.said;
    const note = at_ ? '' : past && past.value !== s.now ? `${change(s, past.value)} since ${day(past.day)}` : s.day ? `From ${day(s.day)}` : 'No number yet';
    return h('div.stat', {}, h('div', {}, h('span.soft', {}, s.name), h('strong', {}, said || '–'), note && h('span.soft.small', {}, note)), spark(s, at_ && at_.month));
  })));
  if (at_ && at_.words) out.push(para(h('span.soft', {}, 'Your line that month: '), `“${at_.words}”`));
  if (!at_) {
    const known = d.stats.filter((s) => s.now !== null && (s.year || s.month)), long = known.length && known.every((s) => s.year), then = long ? 'last year' : 'a month ago';
    const better = known.filter((s) => { const v = (long ? s.year : s.month || s.year).value; return v !== s.now && (s.now > v) === (s.better !== 'down'); });
    if (at.keep.mentor) out.push(card(h('p.big', {}, better.length > 1 ? `${better.length === known.length ? `All ${['', '', 'two', 'three', 'four'][better.length] || better.length}` : `${better.length} of ${known.length}`} are better than ${then}. That was you. Now pick the one you want to own by spring.` : better.length ? `${better[0].name} is better than ${then}. That was you. Now pick the next one.` : 'Two numbers a month apart is all it takes to see a direction. Write one in today.'), h('div.row', {}, btn('Thanks', () => { keep.mentor = false; at.building.dismiss(); at.draw(); }, 'line'))));
    else out.push(h('div.row', {}, btn('Call the mentor', () => { at.building.call(); setTimeout(() => { keep.mentor = true; at.draw(); }, at.building.calm() ? 0 : 2300); }, 'line')));
    const mine = shots.find((s) => s.month === d.month);
    if (mine) out.push(flat(h('h3', {}, `Your line for ${month(d.month)}`), form('mirror-words', 'Keep it', [field('One line, in your words', 'words', { value: mine.words, maxlength: 300 })], { data: { month: d.month }, look: 'line' })));
    out.push(flat(h('h3', {}, 'Write a number in'), form('mirror-write', 'Write it', h('div.pair', {}, field('Which', 'name', { choices: d.stats.map((s) => s.name) }), field('Number', 'value', { required: true, placeholder: '742, 24:31, $1,820' })), { look: 'line' }),
      d.accounts.length ? fold('Each account', list(d.accounts, (a) => [h('div.grow', {}, a.name), h('span.mono', {}, a.said)])) : null,
      fold('Add an account balance', form('mirror-write', 'Write it', h('div.pair', {}, field('Account', 'name', { required: true, placeholder: 'Checking' }), field('Balance', 'value', { required: true, inputmode: 'decimal' })), { data: { account: true }, look: 'line' })),
      fold('Track something else', form('mirror-add', 'Add it', [h('div.pair', {}, field('Name', 'name', { required: true }), field('Unit', 'unit', { placeholder: 'lb, $, time' })), field('Better when it goes', 'better', { choices: [['up', 'up'], ['down', 'down']] })], { look: 'line' }), list(d.stats, (s) => [h('div.grow', {}, s.name), act('Take it off', 'mirror-hide', { name: s.name }, { look: 'text' })]))));
  }
  out.push(soft('A snapshot is kept on the first of each month, and it never changes after that.'));
  return out;
}
function change(s, then) {
  const d = s.now - then, up = d > 0, n = Math.abs(d);
  if (s.unit === 'time') { const t = Math.round(n); return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')} ${up ? 'slower' : 'faster'}`; }
  return `${up ? 'Up' : 'Down'} ${s.unit === '$' ? '$' + Math.round(n).toLocaleString('en-US') : num(n) + (s.unit ? ' ' + s.unit : '')}`;
}
function spark(s, ym) {
  const v = s.line;
  if (v.length < 2) return null;
  const ns = 'http://www.w3.org/2000/svg', t = v.map((p) => Date.parse(p[0])), lo = Math.min(...v.map((p) => p[1])), hi = Math.max(...v.map((p) => p[1])), t0 = t[0], t1 = t.at(-1);
  const pts = v.map((p, i) => [6 + ((t[i] - t0) / (t1 - t0 || 1)) * 108, 38 - ((p[1] - lo) / (hi - lo || 1)) * 30]);
  let k = pts.length - 1;
  if (ym) v.forEach((p, i) => { if (p[0].slice(0, 7) <= ym) k = i; });
  const el = document.createElementNS(ns, 'svg');
  el.setAttribute('viewBox', '0 0 120 44'); el.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(ns, 'path'), dot = document.createElementNS(ns, 'circle');
  for (const [a, b] of Object.entries({ d: 'M' + pts.map((p) => p.map((n) => n.toFixed(1)).join(' ')).join('L'), fill: 'none', stroke: '#7B8FDA', 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' })) path.setAttribute(a, b);
  for (const [a, b] of Object.entries({ cx: pts[k][0].toFixed(1), cy: pts[k][1].toFixed(1), r: 4.5, fill: '#EDF0FA' })) dot.setAttribute(a, b);
  el.append(path, dot);
  return el;
}

// ---------------------------------------------------------------- the library
export function library(d, at) {
  at.library = d;
  const out = [];
  const q = h('input', { name: 'question', 'aria-label': 'Your question', placeholder: 'When did the plumber come?', autocomplete: 'off', required: true, value: at.keep.asking || '' }), found = h('div', {});
  const show = async (text) => { const got = await get('find', { q: text }); found.replaceChildren(h('h3', {}, 'What search found'), results(got.found)); };
  q.addEventListener('input', () => { at.keep.asking = q.value; });
  const ask = h('form', { onsubmit: async (e) => {
    e.preventDefault();
    const text = q.value.trim();
    if (!text) return;
    at.building.fetch();
    try { const got = await send('ask', { question: text, area: side.value }); if (got.said) at.say(got.said); at.keep.searched = text; at.keep.asking = ''; at.again(true); } catch (err) { at.say(err.message, true); }
  } });
  const side = h('select', { 'aria-label': 'Which side to look in' }, h('option', { value: '' }, 'Everything'), h('option', { value: 'personal' }, 'Personal only'), h('option', { value: 'business' }, 'Business only'));
  ask.append(q, h('div.inline', {}, h('button.bt', { type: 'submit' }, 'Ask the librarian'), h('div', { style: 'flex:1 1 9rem' }, side)));
  out.push(card(ask, found));
  if (at.keep.searched) show(at.keep.searched);
  out.push(...d.asks.slice(0, 4).map((a) => answer(a, at)));
  if (d.asks.length > 4) out.push(flat(fold('Earlier answers', d.asks.slice(4).map((a) => answer(a, at)))));
  out.push(flat(h('h3', {}, 'People'), list(d.people.filter((p) => p.ties.length || p.n > 1), (p) => h('div.grow', {}, link(p.name, `page/who/${encodeURIComponent(p.name)}`), h('div.soft.small', {}, [p.ties.length && p.ties.join(', '), p.n && many(p.n, 'paper')].filter(Boolean).join('. '))), 'Nobody yet.'), fold(`Everyone on file (${d.people.length})`, list(d.people, (p) => link(p.name, `page/who/${encodeURIComponent(p.name)}`))), fold('Who would help with what', soft('One row for each person and thing. A guess is usually too low.'), tieForm(d)), fold('Add a person', form('page-add', 'Add', [field('Name', 'name', { required: true })], { data: { kind: 'who' }, look: 'line' }))));
  const by = Object.groupBy ? Object.groupBy(d.pages, (p) => p.kind) : d.pages.reduce((o, p) => ((o[p.kind] = o[p.kind] || []).push(p), o), {});
  out.push(flat(h('h3', {}, 'Pages'), [['matter', 'Open matters'], ['project', 'Projects'], ['thing', 'Things'], ['where', 'Places']].map(([k, t]) => (by[k] ? fold(`${t} (${by[k].length})`, list(by[k], (p) => [h('div.grow', {}, link(p.name, `page/${k}/${encodeURIComponent(p.name)}`)), h('span.mono.soft', {}, p.n || '')])) : null)), fold('Add a page', form('page-add', 'Add', h('div.pair', {}, field('Name', 'name', { required: true }), field('What it is', 'kind', { choices: [['project', 'Project'], ['matter', 'Open matter'], ['thing', 'Thing'], ['where', 'Place']] })), { look: 'line' }))));
  out.push(flat(h('h3', {}, 'The shelf'), soft('Books, manuals and programs other people wrote. They’re read where they sit, and never counted as facts about you.'), list(d.shelf.slice(0, 40), (f) => [h('div.grow', {}, h('a', { href: `/shelf-file/${f.id}`, target: '_blank', rel: 'noopener' }, f.name.replace(/\.\w+$/, '')), h('div.soft.small', {}, f.card || f.why || (f.pages > 1 ? many(f.pages, 'page') : ''))), f.pages > 9 ? act('Read it', 'shelf-plan', { id: f.id }, { look: 'line.tiny', aria: `Make a reading plan for ${f.name}` }) : null], 'Nothing yet.'), folders(d.folders, 'shelf', at)));
  if (d.nearby.length) out.push(flat(h('h3', {}, 'Around here'), list(d.nearby.slice(0, 8), (n) => near(n)), d.nearby.length > 8 ? fold('More', list(d.nearby.slice(8), (n) => near(n))) : null));
  return out;
}
const near = (n) => h('div.grow', {}, n.link && n.link.startsWith('https://') ? h('a', { href: n.link, target: '_blank', rel: 'noopener noreferrer' }, n.title) : n.title, h('div.soft.small', {}, [n.starts && `${day(n.starts)}${n.starts.length > 10 ? ', ' + clock(n.starts) : ''}`, n.source, `checked ${day(n.fetched)}`].filter(Boolean).join(', ')), n.body && h('div.small', {}, n.body.slice(0, 220)));
function answer(a, at) {
  if (a.state === 'waiting') return card(h('h4', {}, a.question), soft(h('span.waiting'), at.now.lift.ai === 'off' ? 'Waiting for the home AI to be on.' : 'Looking. This can take a while, and it waits here when it’s ready.'), h('div.row', {}, act('Never mind', 'ask-drop', { id: a.id }, { look: 'text' })));
  const from = { shelf: 'from the shelf', project: 'from a project folder', tie: 'about a tie', nearby: 'found nearby' };
  return card(h('div', {}, soft(a.question), h('p.big', {}, a.answer || 'Nothing on file answers that.')), a.sure === 'partly' && soft('That’s part of it.'), a.sources.length ? fold(a.sources.length === 1 ? 'Where it’s from' : `Where it’s from (${a.sources.length})`, list(a.sources, (s) => h('div.grow', {}, s.doc ? link(s.label, `paper/${s.doc}`) : s.page_kind ? link(s.label, `page/${s.page_kind}/${encodeURIComponent(s.page)}`) : s.file ? h('a', { href: `/shelf-file/${s.file}`, target: '_blank', rel: 'noopener' }, s.label) : s.label, s.quote && h('div.soft.small', {}, `“${s.quote}”`), from[s.kind] && h('div.soft.small', {}, from[s.kind]), s.docs && h('div.row', {}, s.docs.map((id, i) => link(`Paper ${i + 1}`, `paper/${id}`)))))) : null, h('div.row', {}, h('span.soft.small', {}, `${day(a.finished || a.asked)}${a.seconds > 90 ? `, ${Math.round(a.seconds / 60)} minutes` : ''}`), act('Clear', 'ask-drop', { id: a.id }, { look: 'text', aria: 'Clear this answer' })));
}

// Folders the librarian may look in. Only a person changes this list.
function folders(rows, kind, at) {
  const box = h('div', {}), pick = async (into) => {
    try {
      const d = await get('folders', { in: into });
      box.replaceChildren(h('p.mono.small', {}, d.in || 'This computer'), h('div.row', {}, d.in && btn('Up', () => pick(d.up), 'line tiny'), d.in && !d.why ? act('Allow this folder', 'shelf-allow', { folder: d.in, kind }) : d.why ? soft(d.why) : null), h('ul.list', { style: 'max-height:20rem;overflow:auto' }, d.folders.map((f) => h('li', {}, h('button.link', { type: 'button', onclick: () => pick(f.path) }, f.name)))));
    } catch (e) { at.say(e.message, true); }
  };
  return [list(rows.filter((f) => !f['built in']), (f) => [h('div.grow.mono.small', {}, f.folder, f.here ? '' : ' (not there now)'), act('Close it', 'shelf-remove', { folder: f.folder }, { look: 'text' })]), h('div.row', {}, btn('Allow a folder', () => pick(''), 'line'), kind === 'shelf' ? act('Open the shelf folder', 'open-folder', { which: 'shelf' }, { look: 'text' }) : null), box];
}

// ---------------------------------------------------------------- the office
export function office(d, at) {
  const out = [], r = d.review;
  const job = d.mix.find((m) => m.state === 'open');
  if (job) out.push(card(soft(job.slot === 'frog' ? 'First today' : 'A small job'), h('h4', {}, job.what), para(why(job)), doing(job)));
  if (r && r.state === 'open') out.push(review(d, r));
  else if (r && r.words) out.push(card(soft('Last week'), para(r.words)));
  out.push(flat(h('h3', {}, 'Goals'), d.goals.length ? d.goals.map((g) => goalRow(g, d)) : soft('None yet. Write one as if it has already happened, with a date and a reason.'), fold('Add a goal', goalForm(d))));
  const now = d.contracts.find((c) => c.state === 'signed' || c.state === 'paused');
  if (now) out.push(card(soft(now.state === 'paused' ? 'The contract, paused' : 'The contract in force'), h('h4', {}, now.rule), para(now.why), soft(`Kept ${many(now.kept, 'time')}, missed ${now.misses}. It ends ${day(String(now.ends))}.`), h('div.row', {}, now.state === 'paused' ? act('Start it again', 'contract-pause', { name: now.name, back: true }, { look: 'line' }) : act('Pause it', 'contract-pause', { name: now.name, reason: 'paused by hand' }, { look: 'line' }), act('Drop it', 'contract-drop', { name: now.name }, { look: 'text' }))));
  for (const c of d.contracts.filter((x) => x.state === 'draft')) out.push(contractForm(c, d));
  if (!d.contracts.some((c) => c.state === 'draft')) out.push(flat(fold(now ? 'Draft another contract' : 'Draft a contract', soft('An agreement with yourself, signed on a clear day. It’s only a draft until every line is filled in and signed.'), form('contract-draft', 'Start it', [field('Name', 'name', { required: true, placeholder: 'Phone sleeps in the kitchen' })], { look: 'line' }))));
  out.push(flat(h('h3', {}, 'Low-battery cards'), list(d.cards, (c) => c, 'If this, then that. Written on a clear-headed day, for the other kind.'), form('card-add', 'Add', h('div.inline', {}, h('input', { name: 'line', 'aria-label': 'If this, then that', placeholder: 'If the day was long, then ten minutes and stop.', autocomplete: 'off', required: true })), { look: 'line' }), d.thread && soft(`In progress, ${day(d.thread.day)}: ${d.thread.text}`)));
  const p = d.purse;
  out.push(flat(h('h3', {}, 'Mad money'), p.a_month ? para(`${money(p.left)} to spend. A day with nothing late adds ${money(p.a_day)}.`) : soft('Off. Pick an amount a month, and each day with nothing late earns a thirtieth of it, up to $10. You move the money yourself.'), p.left ? form('take-money', 'It’s spent', h('div.pair', {}, field('How much', 'amount', { type: 'number', step: '0.01', min: '0.01', max: p.left, required: true }), field('On what', 'note')), { look: 'line' }) : null, fold('Change the amount', form('mad-money', 'Set it', [field('Dollars a month', 'a_month', { type: 'number', min: 0, max: 300, step: 1, value: p.a_month })], { look: 'line' }))));
  out.push(flat(fold('The parts of life', partsForm(d))));
  if (d.resting.length) out.push(flat(fold(`Paused, done and dropped (${d.resting.length})`, list(d.resting, (g) => [h('div.grow', {}, g.goal, h('div.soft.small', {}, g.state)), g.state === 'paused' ? act('Start it again', 'goal-change', { name: g.name, state: 'active' }, { look: 'line.tiny' }) : null]))));
  if (d.reviews.length > 1) out.push(flat(fold('Earlier weeks', list(d.reviews.filter((x) => x.words && x.week !== (r && r.week)), (x) => h('div.grow', {}, h('span.mono.soft', {}, day(x.week)), para(x.words))))));
  return out;
}
function review(d, r) {
  const marks = {}, f = r.facts;
  return h('section.card', {}, h('h3', {}, 'The week'), r.words ? h('p.big', { style: 'font-weight:400' }, r.words) : soft('The facts are ready. The mentor’s words come when the home AI has written them.'), fold('What it rests on', r.lines.map((l) => para(l))),
    r.skipped.map((j) => h('div.card', {}, h('h4', {}, `“${j.text}” was skipped ${j.skips} times.`), form('job-change', 'Make it smaller', [field('A smaller version', 'text', { value: j.text })], { data: { key: j.key, minutes: 5 }, look: 'line', extra: [act('Hand it over', 'job-change', { key: j.key, letter: 'D' }, { look: 'line' }), act('Drop it', 'job-change', { key: j.key, drop: true }, { look: 'text' })] }))),
    r.ties.map((t) => tieAsk(t)), d.questions.map((q) => question(q)), r.raise ? soft(`Closing the week sets mad money to ${money(r.raise)} a month.`) : null,
    h('div', {}, h('h4', {}, 'How in tune is each part?'), d.tunes.map((t) => { marks[t.name] = t.state; return h('label', { style: 'margin-top:.6rem' }, `${t.name}: ${t.in_tune}`, h('select', { onchange: (e) => { marks[t.name] = e.target.value; } }, h('option', { value: '' }, 'Not marked'), d.states.map((s) => h('option', { value: s, selected: s === t.state }, s)))); })),
    h('div.row', {}, act('Close the week', 'review-close', () => ({ parts: marks }))), soft(`${day(f.from)} to ${day(f.to)}.`));
}
function goalRow(g, d) {
  return h('div', { style: 'border-top:1px solid var(--dusk);padding:.9rem 0;display:flex;flex-direction:column;gap:.6rem' }, h('h4', {}, g.main === true ? h('span.soft', {}, 'Main goal. ') : '', g.goal), g.why && soft(g.why), bar(g.share), para(h('span.mono', {}, num(g.now)), ' of ', h('span.mono', {}, num(g.to)), g.unit ? ` ${g.unit}` : '', '. ', h('span.soft', {}, g.course)), g.next && para('Next: ', g.next),
    g.measure === 'typed in' ? form('goal-log', 'Add', h('div.inline', {}, h('input', { name: 'value', type: 'number', step: 'any', 'aria-label': 'How much was added', placeholder: '1', required: true }), h('input', { name: 'note', 'aria-label': 'A note', placeholder: 'What it was', autocomplete: 'off' })), { data: { name: g.name }, look: 'line' }) : null,
    fold('Keep, change, pause or drop', form('goal-change', 'Save', [field('As if it’s done', 'goal', { value: g.goal }), field('Why', 'why', { value: g.why }), h('div.pair', {}, field('By', 'by', { type: 'date', value: g.by }), field('Target', 'target', { type: 'number', step: 'any', value: g.target })), field('Next step', 'next', { value: g.next })], { data: { name: g.name }, look: 'line' }), h('div.row', {}, g.main === true ? null : act('Make it the main one', 'goal-change', { name: g.name, main: true }, { look: 'text' }), act('Done', 'goal-change', { name: g.name, state: 'done' }, { look: 'line.tiny' }), act('Pause', 'goal-change', { name: g.name, state: 'paused' }, { look: 'line.tiny' }), act('Drop', 'goal-change', { name: g.name, state: 'dropped' }, { look: 'text', sure: 'Drop this goal?' }))));
}
function goalForm(d) {
  return form('goal-add', 'Add it', [field('Short name', 'name', { required: true, placeholder: 'Run 100 miles' }), field('As if it has already happened', 'goal', { placeholder: 'I ran 100 miles before spring' }), field('Why', 'why'), h('div.pair', {}, field('By', 'by', { type: 'date' }), field('Part of life', 'part', { choices: d.parts })), field('Measured by', 'measure', { choices: [['typed in', 'What you type in'], 'miles run', 'workouts', 'pages read', ...d.stats.map((s) => [`stat ${s}`, s])] }), h('div.pair', {}, field('Starts at', 'start', { type: 'number', step: 'any', value: 0 }), field('Target', 'target', { type: 'number', step: 'any', value: 10 }), field('Unit', 'unit', { placeholder: 'miles, steps' })), field('Next step', 'next'), field('This is the main goal', 'main', { type: 'check' })]);
}
function contractForm(c, d) {
  const name = h('input', { name: 'signature', 'aria-label': 'Your name', placeholder: 'Your name', autocomplete: 'off', style: 'flex:1 1 10rem;width:auto' });
  return card(soft('A draft'), h('h4', {}, c.name), form('contract-draft', 'Save the draft', d.asks.map(([k, ask]) => field(ask, k, k === 'ends' ? { type: 'date', value: c[k] } : { value: c[k] })), { data: { name: c.name }, look: 'line' }), h('div', {}, soft('Signing gives it its powers. The signed copy is never edited.'), h('div.inline', { style: 'margin-top:.6rem' }, name, act('Sign and submit', 'contract-submit', () => ({ name: c.name, signature: name.value })))));
}
function partsForm(d) {
  const rows = h('div', { style: 'display:flex;flex-direction:column;gap:.9rem' }), add = (p = { name: '', in_tune: '' }) => rows.append(h('div.pair', {}, field('Part', 'name', { value: p.name }), field('In tune looks like', 'in_tune', { value: p.in_tune })));
  d.tunes.forEach(add);
  return [rows, h('div.row', {}, btn('Another one', () => add(), 'text'), act('Save the parts', 'parts', () => ({ parts: [...rows.children].map((r) => ({ name: r.querySelector('[name=name]').value.trim(), in_tune: r.querySelector('[name=in_tune]').value.trim() })).filter((r) => r.name) }), { look: 'line' }))];
}

// ---------------------------------------------------------------- the workshop
export function workshop(d, at) {
  const out = [soft('Project folders with nothing personal in them: code, game mods, 3D models. They stay where they are. The librarian can look, but can’t change, move or copy anything.')];
  if (d.latest.length) out.push(flat(h('h3', {}, 'Changed last'), list(d.latest, (f) => h('div.grow', {}, h('a', { href: `/shelf-file/${f.id}`, target: '_blank', rel: 'noopener' }, f.name), h('div.soft.small', {}, `${day(f.changed)}, ${clock(f.changed)}`)))));
  out.push(finder(at), flat(h('h3', {}, 'Open to the librarian'), folders(d.folders, 'project', at)));
  const left = d.files.filter((f) => f.state === 'left out');
  if (left.length) out.push(flat(fold(`Left out (${left.length})`, soft('These look like keys or passwords, so nothing read them.'), list(left, (f) => h('div.grow', {}, f.name, h('div.soft.small', {}, f.why))))));
  out.push(flat(h('h3', {}, 'Drone footage'), soft('The clips stay in the cloud. Each one kept gets a line here, so it can be found.'), list(d.clips, (c) => [h('div.grow', {}, c.what, h('div.soft.small', {}, [c.name, day(c.day), c.place, c.project, c.sensitive ? 'handled separately' : ''].filter(Boolean).join(', '))), act('Remove', 'clip-drop', { id: c.id }, { look: 'text', sure: 'Remove this line?' })], 'None yet.'), fold('Add a clip', form('clip-add', 'Add it', [field('What’s in it', 'what', { required: true }), h('div.pair', {}, field('File name', 'name', { required: true }), field('Day', 'day', { type: 'date' })), h('div.pair', {}, field('Place', 'place'), field('Project', 'project', { choices: [['', 'None'], ...d.projects] })), h('div.pair', {}, field('Side', 'area', { choices: AREAS, value: 'business' }), field('Kept in', 'where_kept', { value: 'the cloud' })), field('Sensitive, handled separately', 'sensitive', { type: 'check' })], { look: 'line' }))));
  return out;
}

// ---------------------------------------------------------------- backups
export function trunks(d, at) {
  const out = [soft('Two locked copies of everything. One is kept here, unplugged. The other is at the far house, across the water.')];
  if (!d.kopia) out.push(card(h('h4', {}, 'Kopia isn’t installed yet.'), soft('It does the copying and the locking. “More setup”, in the Ghostlight folder, gets it.')));
  for (const p of d.places) out.push(card(h('h4', {}, p.label[0].toUpperCase() + p.label.slice(1)), p.last ? para(`Last updated ${day(p.last)}. Next by ${day(p.next)}.`) : soft('Not set up yet.'), p.files && soft(`${num(p.files)} files, ${size(p.bytes)}. ${p.tried_back} came back whole.`), p['plugged in'] ? h('div.row', {}, act('Back up now', 'backup', { place: p.place })) : p.last ? soft('Plug it in to update it.') : null, !p.last && !p['plugged in'] ? d.blank.length ? list(d.blank, (b) => [h('div.grow', {}, h('span.mono', {}, b.drive), h('div.soft.small', {}, `${size(b.free)} free of ${size(b.size)}`)), act('Use this drive', 'backup-claim', { drive: b.drive, place: p.place }, { look: 'line.tiny', sure: 'Use it for backups?' })]) : soft('Plug in the drive for it, and it shows up here.') : null));
  if (d.past.length) out.push(flat(fold('Past backups', list(d.past, (b) => [h('div.grow', {}, `${b.place === 'home' ? 'Home' : 'Far house'}, ${b.state === 'good' ? 'good' : b.said || b.state}`), h('span.mono.soft', {}, day(b.finished, true))]))));
  out.push(flat(soft(d.check ? `Originals last checked for damage ${day(d.check.at)}.` : 'Originals get checked for damage before each backup.'), soft('Every backup ends by bringing a few files back and comparing them.')));
  return out;
}

// ---------------------------------------------------------------- the vault, the private room and the emergency vault
export function vault(d, at) {
  if (at.phone) return [soft('Passwords and passkeys. Only your character has the key.'), para('On the phone they open in KeePassDX or KeePassium, from its own copy. This website never holds them.'), h('div.row', {}, btn('Send the librarian', () => { at.building.refuse('vault'); setTimeout(() => at.say('It stops at the door. A ghost can’t turn a key.'), 3200); }, 'line'))];
  return [soft('Passwords and passkeys. Only your character has the key.'), d.program ? h('div.row', {}, act('Open it', 'vault-open', {}, { stay: true, then: () => at.building.vault(true) }), btn('Send the librarian', () => { at.building.refuse('vault'); setTimeout(() => at.say('It stops at the door. A ghost can’t turn a key.'), 3200); }, 'line')) : card(h('h4', {}, 'KeePassXC isn’t installed yet.'), soft('“More setup”, in the Ghostlight folder, gets it.')), d.program && !d.file && soft('There’s no password file yet. KeePassXC makes one, and it goes in the safe folder under a dull name.'), soft('The window that asks for your passphrase is KeePassXC’s own. This page never sees what you type.')];
}
export function room(d, at) {
  const out = [soft('Your check-in and your journal. The confidante lives here, behind the glass, and never comes out.')];
  const inside = `${location.protocol}//${location.hostname}:${d.port}/`;
  if (!d.program) out.push(card(h('h4', {}, 'VeraCrypt isn’t installed yet.'), soft('It’s the lock on this room. “More setup”, in the Ghostlight folder, gets it.')));
  else if (!d.set_up) out.push(card(h('h4', {}, 'The room has no lock yet.'), soft('VeraCrypt makes one locked file for it. Save it as:'), h('p.mono.small', {}, d.volume), h('div.row', {}, act('Open VeraCrypt’s maker', 'room-maker', {}, { stay: true }))));
  else out.push(h('div.row', {}, act(d.open ? 'Go in' : 'Unlock it', 'room-open', {}, { stay: true, quiet: true, then: () => { at.building.sitInside(true); setTimeout(() => { location.href = inside; }, at.building.calm() ? 0 : 500); } }), d.open ? act('Lock it', 'room-close', {}, { look: 'line' }) : btn('Send the librarian', () => { at.building.refuse('private'); setTimeout(() => at.say('It left a question at the door. It can’t go in.'), 3200); }, 'line')), soft(d.pretend ? 'This is the made-up life, so nothing here is really locked.' : 'VeraCrypt asks for the passphrase in its own window, on the computer. This page never sees it.'));
  out.push(soft(`The lamp moves here at ${clock('0000-00-00T' + d.at)}.`), soft('For a crisis, day or night: call or text 988.'));
  return out;
}
export function emergency(d, at) {
  if (d.away) return [soft('For your people, if something happens to you. Any two of the three keys open it. One key opens nothing.'), para('This room is only open on the computer.')];
  at.building.keys(d.holders.map((x) => x.given && !x.old));
  return [soft('For your people, if something happens to you. Any two of the three keys open it. One key opens nothing.'),
    flat(h('h3', {}, 'The Shamir keys'), list(d.holders, (k) => [h('div.grow', {}, k.holder, h('div.soft.small', {}, k.given ? `Given ${day(k.given)}${k.old ? '. Over a year old, so make a fresh set.' : ''}` : 'Not given yet')), act(k.given ? 'New one given' : 'Given today', 'key-given', { holder: k.holder }, { look: 'line.tiny' })])),
    flat(h('h3', {}, 'What goes in'), list(d.inside, (n) => n, 'Nothing yet.'), h('div.row', {}, act('Open the folder', 'open-folder', { which: 'emergency' }, { look: 'line' })), soft('Nothing that would hurt to have opened early. Never the journal, and never the vault’s passphrase.')),
    flat(h('h3', {}, 'Make the three keys'), h('ol', { style: 'list-style:decimal;padding-left:1.3rem;display:flex;flex-direction:column;gap:.5rem' }, ['Put what should be found in the folder.', 'Open ReMemory’s page. Add the three people, and set it to any two.', 'Add the files from the folder. It makes one bundle for each person.', 'Put each bundle on its own USB stick, and test that two of them open it.', 'Hand them over, and mark each one above.'].map((t) => h('li', {}, t))), h('div.row', {}, act('Open ReMemory’s page', 'vault-maker', {}, { look: 'line', stay: true })), soft('When a key is lost or a holder changes, everyone gets a new set, and the old sticks get wiped.'))];
}

// ---------------------------------------------------------------- settings
export function settings(d, at) {
  const f = (s, k, label, more = {}) => { const { value, why } = d.sections[s][k]; return [field(label, `${s}.${k}`, { value, ...more, ...(typeof value === 'boolean' ? { type: 'check' } : {}) }), why && soft(why.replace(/'/g, '’'))]; };
  const shape = (x) => { const o = {}; for (const [k, v] of Object.entries(x)) { const [s, n] = k.split('.'); if (n) (o[s] = o[s] || {})[n] = v; } return o; };
  const models = [['auto', `Best one here${d.picked.filing ? ` (${d.picked.filing})` : ''}`], ...d.models.map((m) => [m.name, `${m.name}, ${m.gb} GB`])];
  const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
  return [flat(h('h3', {}, 'You and your times'), form('settings', 'Save', [f('you', 'name', 'Name'), h('div.pair', {}, field('Evening filing', 'times.evening', { type: 'time', value: d.sections.times.evening.value }), field('Check-in', 'times.check_in', { type: 'time', value: d.sections.times.check_in.value })), h('div.pair', {}, field('Weekly review', 'times.review_day', { choices: days, value: d.sections.times.review_day.value }), field('At', 'times.review_time', { type: 'time', value: d.sections.times.review_time.value })), h('div.pair', {}, field('Night work from', 'times.night_starts', { type: 'time', value: d.sections.times.night_starts.value }), field('To', 'times.night_ends', { type: 'time', value: d.sections.times.night_ends.value }))], { shape })),
    flat(h('h3', {}, 'The home AI'), form('settings', 'Save', [[['filing', 'Reads and links papers'], ['librarian', 'Answers questions'], ['mentor', 'Writes the weekly review'], ['confidante', 'Runs the private room']].map(([r, t]) => field(t, `home_ai.${r}_model`, { choices: models, value: d.sections.home_ai[`${r}_model`].value })), field('Older papers', 'home_ai.older_papers', { choices: [['night', 'At night'], ['always', 'Day and night'], ['off', 'Not now']], value: d.sections.home_ai.older_papers.value }), f('home_ai', 'check_twice', 'Check every card a second time'), f('home_ai', 'start_ollama', 'Start Ollama when it’s needed')], { shape }), soft(d.meaning ? 'Search by meaning is on.' : 'Search by meaning needs the bge-m3 model. Search by word always works.'),
      d.older ? h('div', { style: 'display:flex;flex-direction:column;gap:.6rem' }, h('h4', {}, `${many(d.older, 'card was', 'cards were')} written by an older model.`), h('div.row', {}, act('Try this one on 20', 'redo', { some: 20 }, { look: 'line' }), act('Do all of them again', 'redo', {}, { look: 'text', sure: 'Put them all in line?' })), soft('It reads the originals again. Papers you’ve checked are left alone.')) : null),
    flat(h('h3', {}, 'Other programs'), list(d.programs, (p) => [h('div.grow', {}, p.name, h('div.soft.small', {}, `For ${p.for}`)), h('span.soft', {}, p.here ? 'here' : 'not yet')])),
    flat(h('h3', {}, 'Folders'), h('div.row', {}, [['inbox', 'Inbox'], ['notes', 'Notes'], ['feeds', 'Feeds'], ['music', 'Music'], ['life', 'Everything']].map(([w, t]) => act(t, 'open-folder', { which: w }, { look: 'line.tiny' }))), h('p.mono.small.soft', {}, d.root)),
    flat(h('h3', {}, 'Stop'), soft('The jobs that run by themselves stop too, until it’s started again.'), h('div.row', {}, act('Stop Ghostlight', 'stop', {}, { look: 'line', sure: 'Stop it now?', stay: true })))];
}

// ---------------------------------------------------------------- the first questions
export function welcome(at) {
  return [para('A few questions, and the light is on. All of it can be changed later in Settings.'),
    form('settings', 'Turn the light on', [field('What should this call you? It’s fine to leave it empty.', 'you.name'), h('div.pair', {}, field('Evening filing at', 'times.evening', { type: 'time', value: '20:30' }), field('Check-in at', 'times.check_in', { type: 'time', value: '21:15' })), field('Which day is the weekly review?', 'times.review_day', { choices: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'] }), field('The main goal, written as if it has already happened', 'goal', { placeholder: 'I ran 100 miles before spring' }), h('div.pair', {}, field('By', 'by', { type: 'date' }), field('Why it matters', 'why')), soft('Up to three small jobs that have been waiting, fifteen minutes or less:'), [1, 2, 3].map((n) => h('div.pair', {}, field(`Job ${n}`, `job${n}`, { placeholder: ['Clear one shelf', 'Submit one form', 'Call someone back'][n - 1] }), field('Part of life', `part${n}`, { choices: at.parts, value: ['Home', 'Paperwork', 'People'][n - 1] })))],
      { shape: (x) => ({ you: { name: x['you.name'], ready: true }, times: { evening: x['times.evening'], check_in: x['times.check_in'], review_day: x['times.review_day'] } }), quiet: true, then: async (_, x) => {
        const m = x.goal && x.goal.match(/\$\s?(\d[\d,]*)|(?:^|\s)(\d[\d,]*)\s+([a-z]+)/i), n = m ? Number((m[1] || m[2]).replace(/,/g, '')) : 0; // “100 miles” in the sentence is how it's counted
        if (x.goal) await send('goal-add', { name: x.goal.replace(/^I /, '').slice(0, 60), goal: x.goal, by: x.by, why: x.why, main: true, target: n > 1 ? n : 10, unit: n > 1 ? m[1] ? 'dollars' : m[3].toLowerCase() : 'steps' });
        for (const n of [1, 2, 3]) if (x[`job${n}`]) await send('job-add', { part: x[`part${n}`], text: x[`job${n}`], minutes: 15 });
        document.activeElement?.blur();
        scrollTo(0, 0);
      } })];
}
