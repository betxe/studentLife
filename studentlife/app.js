// --- Current page ---------------------------------------------------------
const screen = document.body.dataset.screen;
document.querySelectorAll('[data-nav]').forEach(a =>
  a.classList.toggle('on', a.dataset.nav === screen));

// --- Toast for screens that are not built yet ----------------------------
const toast = document.getElementById('toast');
let toastTimer;
function notify(msg) {
  toast.textContent = msg;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (toast.hidden = true), 2200);
}
document.addEventListener('click', e => {
  const soon = e.target.closest('[data-soon]');
  if (soon) { e.preventDefault(); notify('This screen isn’t built yet.'); }
});

// --- Chat ----------------------------------------------------------------
const log = document.getElementById('log');

async function getAnswer(question) {
  const res = await fetch('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ q: question }),
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return res.json();
}

function insertInLog(el) {
  const chips = log.querySelector('.chips');
  if (chips) log.insertBefore(el, chips);
  else log.appendChild(el);
  el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function addMessage(text, who) {
  const el = document.createElement('div');
  el.className = `msg ${who}`;
  el.textContent = text;
  insertInLog(el);
  return el;
}

function addBotMessage(data) {
  const el = document.createElement('div');
  el.className = `msg bot${data.error ? ' error' : ''}`;
  const body = document.createElement('div');
  body.className = 'answer';
  body.innerHTML = data.answer_html || `<p></p>`;
  if (!data.answer_html) body.querySelector('p').textContent = data.answer || '';
  el.appendChild(body);

  const sources = (data.sources || []).filter(s =>
    s.url && /^https?:\/\//i.test(s.url));
  if (sources.length) {
    const box = document.createElement('div');
    box.className = 'source';
    const links = document.createElement('span');
    sources.forEach((s, i) => {
      if (i) links.appendChild(document.createElement('br'));
      const a = document.createElement('a');
      a.href = s.url;
      a.target = '_blank';
      a.rel = 'noopener';
      a.textContent = s.title || s.url;
      links.appendChild(a);
    });
    box.appendChild(links);
    el.appendChild(box);
  }

  insertInLog(el);
  return el;
}

function setAsking(busy) {
  document.querySelectorAll('form.ask').forEach(form => {
    const input = form.querySelector('input');
    const btn = form.querySelector('button');
    if (input) input.disabled = busy;
    if (btn) btn.disabled = busy;
  });
}

let liveChat = false;

function clearSampleConversation() {
  if (liveChat) return;
  liveChat = true;
  [...log.children].forEach(el => {
    if (!el.classList.contains('chips')) el.remove();
  });
}

async function ask(question) {
  if (!log) return;
  clearSampleConversation();
  addMessage(question, 'me');
  const pending = addMessage('Looking up official sources…', 'bot pending');
  setAsking(true);
  try {
    const data = await getAnswer(question);
    pending.remove();
    addBotMessage(data);
  } catch (err) {
    pending.className = 'msg bot error';
    pending.textContent = 'Could not reach the assistant. Is the server running?';
  } finally {
    setAsking(false);
  }
}

document.querySelectorAll('.try-item').forEach(a =>
  a.addEventListener('click', e => {
    e.preventDefault();
    location.href = `dormitory.html?question=${encodeURIComponent(a.textContent.trim())}`;
  }));

document.querySelectorAll('.chip').forEach(chip =>
  chip.addEventListener('click', () => ask(chip.textContent)));

document.querySelectorAll('form.ask').forEach(form =>
  form.addEventListener('submit', e => {
    e.preventDefault();
    const input = form.querySelector('input');
    const q = input.value.trim();
    if (!q) return;
    input.value = '';
    if (screen !== 'chat') {
      location.href = `dormitory.html?question=${encodeURIComponent(q)}`;
      return;
    }
    ask(q);
  }));

document.querySelectorAll('.votes button').forEach(btn =>
  btn.addEventListener('click', () => {
    btn.parentElement.querySelectorAll('button').forEach(b => b.classList.remove('on'));
    btn.classList.add('on');
  }));

const question = new URLSearchParams(location.search).get('question');
if (question && log) ask(question);

// --- Filter chips (Transport, Food and shops, Services and events) -------
document.querySelectorAll('.filters').forEach(group => {
  const items = document.querySelectorAll('.list [data-t]');
  group.addEventListener('click', e => {
    const btn = e.target.closest('.filter');
    if (!btn) return;
    group.querySelectorAll('.filter').forEach(b => b.classList.toggle('on', b === btn));
    items.forEach(el => (el.hidden = btn.dataset.f !== 'all' && el.dataset.t !== btn.dataset.f));
  });
});

// --- Campus map: pick a place --------------------------------------------
const frame = document.getElementById('mapframe');
if (frame) {
  const open = document.getElementById('openmap');
  document.querySelectorAll('.pick').forEach(btn =>
    btn.addEventListener('click', () => {
      document.querySelectorAll('.pick').forEach(b => b.classList.toggle('on', b === btn));
      const q = encodeURIComponent(btn.dataset.q);
      frame.src = `https://www.google.com/maps?q=${q}&output=embed`;
      open.href = `https://www.google.com/maps/search/?api=1&query=${q}`;
    }));
}
