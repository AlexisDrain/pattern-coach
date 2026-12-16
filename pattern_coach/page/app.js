// Shows what the server recalled. All text is added with textContent, so it can't run as HTML.
const $ = id => document.getElementById(id);
const NEXT = $('next').textContent;
let working = false;

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) e.textContent = text;
  return e;
}

// A problem as "7. Reverse Integer", linked when the server knows its address on LeetCode.
// Any other address is not made into a link.
function problem(p, tag) {
  if (!p.url || !p.url.startsWith('https://leetcode.com/problems/')) return el(tag, '', p.label);
  const name = el(tag), a = el('a', '', p.label);
  a.href = p.url;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  name.append(a);
  return name;
}

// A pasted solution, folded away until it is wanted.
function solution(code) {
  const box = el('details');
  box.append(el('summary', '', 'Your solution'), el('pre', 'code', code));
  return box;
}

function status(box, kind, text) {
  box.className = 'status ' + kind;
  box.textContent = text;
}

async function call(path, body) {
  let response, data;
  try {
    response = await fetch(path, body && {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
    });
    data = await response.json();
  } catch {
    throw new Error('Pattern Coach is not answering. Check that it is still running.');
  }
  if (!response.ok) throw new Error(data.error || 'Something went wrong. Try again.');
  return data;
}

// One request at a time, with a clock, because answers and saves take a while.
async function work(box, text, task) {
  if (working) return;
  working = true;
  const buttons = document.querySelectorAll('button'), start = Date.now();
  buttons.forEach(b => b.disabled = true);
  // Screen readers skip the clock, or they would read every second aloud.
  const clock = el('span');
  clock.setAttribute('aria-hidden', 'true');
  status(box, 'busy', text);
  box.append(clock);
  const timer = setInterval(() => clock.textContent = ` ${Math.round((Date.now() - start) / 1000)} s`, 1000);
  try {
    status(box, 'done', await task());
  } catch (error) {
    status(box, 'error', error.message);
  } finally {
    clearInterval(timer);
    buttons.forEach(b => b.disabled = false);
    working = false;
  }
}

function card(p) {
  const kind = {attempt_history: 'Your attempt', topic_notes: 'Topic note', feedback: 'Your feedback', decisions: 'How Pattern Coach was built'}[p.kind];
  const box = el('div', 'item');
  if (p.title) box.append(problem(p, 'b'));
  box.append(el('span', '', p.text), el('small', '', `${kind || 'Stored'}, from “${p.source}”`));
  if (p.solution) box.append(solution(p.solution));
  return box;
}

function ask(question) {
  return work($('askStatus'), 'Recalling from memory. This can take a minute.', async () => {
    $('answer').hidden = $('behind').hidden = true;
    const {answer, passages} = await call('/api/ask', {question});
    // Feedback has no title the answer could name, so it is always shown.
    const first = p => p.named || p.kind === 'feedback';
    const said = answer.toLowerCase();
    used = map.topics.map(t => t.name).filter(t => said.includes(t));
    if (used.length) chosen = '';
    drawMap();
    const named = passages.filter(first), others = passages.filter(p => !first(p));
    $('asked').textContent = 'You asked: ' + question;
    // The model marks important words with **two stars**. Anything else it writes stays plain text.
    $('reply').replaceChildren(...answer.split('**').map((part, i) => el(i % 2 ? 'b' : 'span', '', part)));
    $('named').replaceChildren(...named.map(card));
    if (!named.length) $('named').append(el('p', 'empty', 'The answer does not name a stored attempt or topic.'));
    $('others').hidden = !others.length;
    $('others').open = false;
    $('others').firstElementChild.textContent = `Also stored in the sources Cognee used (${others.length})`;
    $('others').lastElementChild.replaceChildren(...others.map(card));
    $('answer').hidden = $('behind').hidden = false;
    return '';
  });
}

// The skill map. The topics, lines and levels all come from the server.
const LEVEL = {strong: 'Strong', learning: 'Learning', weak: 'Weak', new: 'Not tried yet'};
const BOX = {w: 176, h: 50, x: 226, y: 66};
let map = {topics: [], links: [], next: []}, chosen = '', used = [];
const capital = text => text[0].toUpperCase() + text.slice(1);

function shape(tag, attributes, text) {
  const e = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const name in attributes) e.setAttribute(name, attributes[name]);
  if (text) e.textContent = text;
  return e;
}

function drawMap() {
  const {topics, links, next} = map, columns = [], at = {};
  $('map').hidden = !topics.length;
  $('mapNote').textContent = !topics.length
    ? 'Nothing in the graph yet. Run the load command to add the topic notes.'
    : used.length ? 'Yellow topics are the ones your last answer talks about. Choose one to see why.'
    : "From Cognee's graph. Each topic builds on the ones to its left. Choose one to see why.";
  for (const t of topics) (columns[t.column] ||= []).push(t);
  const tall = Math.max(1, ...columns.filter(Boolean).map(c => c.length));
  columns.forEach((c, i) => c.forEach((t, j) =>
    at[t.name] = [i * BOX.x + 4, (j + (tall - c.length) / 2) * BOX.y + 4]));
  const svg = shape('svg', {viewBox: `0 0 ${(columns.length - 1) * BOX.x + BOX.w + 8} ${tall * BOX.y}`,
    role: 'group', 'aria-label': 'Topics and how they build on each other'});
  // Everything the chosen topic rests on.
  const path = new Set([chosen]);
  for (const name of path) for (const l of links) if (l.from === name) path.add(l.to);
  for (const l of links) {
    const [x1, y1] = at[l.to], [x2, y2] = at[l.from], a = x1 + BOX.w, b = y1 + BOX.h / 2, d = y2 + BOX.h / 2;
    const bend = Math.max(25, (x2 - a) / 2);
    svg.append(shape('path', {d: `M${a} ${b}C${a + bend} ${b} ${x2 - bend} ${d} ${x2} ${d}`,
      class: (l.label === 'builds on' ? '' : 'other ') + (path.has(l.from) ? 'on' : '')}));
  }
  for (const t of topics) {
    const [x, y] = at[t.name], g = shape('g', {tabindex: 0, role: 'button', 'aria-pressed': t.name === chosen,
      'aria-label': `${t.name}: ${LEVEL[t.level]}`,
      class: t.level + (t.name === chosen ? ' chosen' : '') + (used.includes(t.name) ? ' named' : '')});
    g.append(shape('rect', {x, y, width: BOX.w, height: BOX.h, rx: 9}),
      shape('text', {x: x + BOX.w / 2, y: y + 21}, capital(t.name)),
      shape('text', {x: x + BOX.w / 2, y: y + 39, class: 'level'}, LEVEL[t.level]));
    const choose = () => {
      chosen = t.name === chosen ? '' : t.name;
      const left = $('map').scrollLeft;
      drawMap();
      $('map').scrollLeft = left;
      [...$('map').querySelectorAll('g')].find(e => e.getAttribute('aria-label').startsWith(t.name + ':')).focus();
    };
    g.onclick = choose;
    g.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(); } };
    svg.append(g);
  }
  $('map').replaceChildren(svg);

  const t = topics.find(t => t.name === chosen), box = el('div', 'item');
  if (t) {
    box.append(el('b', '', `${capital(t.name)}: ${LEVEL[t.level].toLowerCase()}`));
    if (t.first.length) box.append(el('p', '', `Work on ${t.first.join(' and ')} first. This topic builds on it.`));
    for (const l of links) if (l.from === t.name) box.append(el('p', 'empty', `Cognee linked: ${l.from} ${l.label} ${l.to}`));
    for (const a of t.attempts) { const p = problem(a, 'p'); p.append(`: ${a.result}`); box.append(p); }
    if (!t.attempts.length) box.append(el('p', '', 'No attempts yet.'));
    if (t.suggested) { const p = el('p', '', 'Try next: '); p.append(problem(t.suggested, 'span')); box.append(p); }
  }
  $('topicBox').replaceChildren(...(t ? [box] : []));
  $('nextUp').replaceChildren(...next.map(n => {
    const c = el('div', 'item'), s = topics.find(t => t.name === n.topic).suggested;
    c.append(el('small', '', `${n.kind}: ${n.topic}`));
    if (s) c.append(problem(s, 'b'));
    c.append(el('span', '', n.why));
    return c;
  }));
  if (!next.length) $('nextUp').append(el('p', 'empty', 'Record an attempt to get suggestions.'));
}

async function showMemory() {
  const m = await call('/api/memory');
  $('who').textContent = `Learner: ${m.learner} (sample data)`;
  $('topics').replaceChildren(...m.topics.map(t => { const o = el('option'); o.value = t.toLowerCase(); return o; }));
  if (!$('results').children.length) $('results').replaceChildren(...m.results.map(r => {
    const label = el('label', 'choice'), input = el('input');
    Object.assign(input, {type: 'radio', name: 'result', value: r, required: true});
    label.replaceChildren(input, el('span', '', r));
    return label;
  }));
  for (const [id, field] of [['question'], ['problem'], ['topic'], ['mistake'], ['help', 'help_that_worked'], ['feedback'], ['solution']])
    $(id).maxLength = m.limits[field || id];
  $('history').replaceChildren(...m.attempts.map(a => {
    const row = el('div', 'past');
    row.append(problem(a, 'span'), el('small', '', `${a.result}, ${a.topic}, ${a.date}`));
    if (a.mistake) row.append(el('p', '', 'Went wrong: ' + a.mistake));
    if (a.help_that_worked) row.append(el('p', '', 'Helped: ' + a.help_that_worked));
    if (a.solution) row.append(solution(a.solution));
    return row;
  }));
  map = await call('/api/skills');
  drawMap();
  if (!m.attempts.length) $('history').append(el('p', 'empty', 'No attempts yet. Record one, or run the load command to add the sample history.'));
}

$('next').onclick = () => ask(NEXT);
$('askForm').onsubmit = event => {
  event.preventDefault();
  const question = $('question').value.trim();
  if (question) ask(question);
};
$('recordForm').onsubmit = event => {
  event.preventDefault();
  const form = event.target, attempt = Object.fromEntries(new FormData(form));
  work($('recordStatus'), 'Saving to memory. This can take a minute.', async () => {
    const {remembered} = await call('/api/attempts', attempt);
    form.reset();
    $('found').replaceChildren();
    status($('guessStatus'), '', '');
    await showMemory();
    return 'Remembered: ' + remembered;
  });
};
$('guess').onclick = () => {
  if (!$('problem').value.trim()) return $('problem').reportValidity();
  work($('guessStatus'), 'Working out the topic.', async () => {
    const {topic} = await call('/api/topic', {problem: $('problem').value, solution: $('solution').value});
    $('topic').value = topic;
    return 'That is my guess. Change it if you disagree.';
  });
};
// Shows which problem a number or title means, before anything is saved.
let typing;
$('problem').oninput = () => {
  clearTimeout(typing);
  typing = setTimeout(async () => {
    const typed = $('problem').value.trim();
    let found = null;
    try { if (typed) found = await call('/api/problem?problem=' + encodeURIComponent(typed)); } catch { /* saving reports it */ }
    if (typed !== $('problem').value.trim()) return;
    if (found && found.url) $('found').replaceChildren(problem(found, 'span'));
    else $('found').textContent = /^#?\d+$/.test(typed) ? `I don't know problem ${typed}. Type its title too.` : '';
  }, 200);
};
$('feedbackForm').onsubmit = event => {
  event.preventDefault();
  const form = event.target, feedback = $('feedback').value;
  work($('feedbackStatus'), 'Saving to memory. This can take a minute.', async () => {
    const {remembered} = await call('/api/feedback', {feedback});
    form.reset();
    await showMemory();
    return 'Remembered: ' + remembered;
  });
};
showMemory().catch(error => $('history').replaceChildren(el('p', 'status error', error.message)));
