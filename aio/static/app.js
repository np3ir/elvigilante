// Minimal page logic: forms -> JSON API; the downloads list refreshes every 2 s.
const T = JSON.parse(document.getElementById('texts').textContent);
const page = document.body.dataset.page;
const $ = (sel, root = document) => root.querySelector(sel);

async function api(method, path, body) {
  const opts = { method, headers: {} };
  if (body instanceof FormData) opts.body = body;
  else if (body !== undefined) { opts.body = JSON.stringify(body); opts.headers['Content-Type'] = 'application/json'; }
  const r = await fetch(path, opts);
  let data = {};
  try { data = await r.json(); } catch (e) {}
  return { ok: r.ok, status: r.status, data };
}
function say(el, text, kind) { el.textContent = text; el.className = 'msg' + (kind ? ' ' + kind : ''); }
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }

async function refreshAccounts() {
  const { data } = await api('GET', '/api/accounts');
  document.querySelectorAll('[data-status]').forEach(b => {
    const st = data[b.dataset.status] || 'missing';
    b.textContent = T['acc_' + st]; b.className = 'badge ' + st;
  });
}

const zoneSent = api('POST', '/api/timezone', { name: Intl.DateTimeFormat().resolvedOptions().timeZone });

api('GET', '/api/update').then(({ data }) => {
  if (!data.version) return;
  $('#update-version').textContent = data.version;
  $('#update').hidden = false;
});

if (page === 'inicio') {
  const form = $('#job-form'), msg = $('#job-msg');
  form.addEventListener('submit', async ev => {
    ev.preventDefault();
    await zoneSent.catch(() => {});      // so the first download is already dated right
    const r = await api('POST', '/api/jobs',
      { url: form.url.value.trim(), quality: form.quality.value, format: form.elements.format.value, any_quality: form.elements.any_quality.checked, first: form.elements.first.checked });
    if (r.ok) {
      form.url.value = '';
      say(msg, r.data.repeated ? `${T.already_queued}: ${r.data.repeated}` : '');
      refreshJobs();
    } else say(msg, T.bad_link, 'bad');
  });
  $('#list-file').addEventListener('change', async ev => {
    const file = ev.target.files[0];
    if (file) form.url.value = await file.text();
    ev.target.value = '';
  });
  $('#retry-failed').addEventListener('click', async () => { await api('POST', '/api/jobs/retry-failed'); refreshJobs(); });
  $('#cancel-all').addEventListener('click', async ev => {
    if (!confirm(T.cancel_all_ask)) return;
    ev.target.disabled = true;           // it can take a moment: show that it was taken
    try { await api('POST', '/api/jobs/cancel-all'); await refreshJobs(); }
    finally { ev.target.disabled = false; }
  });
  $('#clear-done').addEventListener('click', async () => { await api('POST', '/api/jobs/clear-done'); refreshJobs(); });
  let whole = false;
  $('#show-all').addEventListener('click', ev => {
    whole = !whole;
    ev.target.textContent = whole ? T.show_less : T.show_all;
    ev.target.setAttribute('aria-pressed', whole);
    refreshJobs();
  });
  $('#search').addEventListener('input', () => refreshJobs());
  // A list of hundreds is not drawn whole unless asked: what runs, what comes next, what failed, the last finished.
  function shown(all) {
    const wanted = $('#search').value.trim().toLowerCase();
    const words = wanted.split(/\s+/);           // "apple music" finds music.apple.com
    const found = wanted ? all.filter(j => words.every(w => j.url.toLowerCase().includes(w))) : all;
    const of = (...states) => found.filter(j => states.includes(j.state));
    const every = whole || wanted;
    return [...of('running', 'cancelling'), ...of('queued').slice(0, every ? undefined : 5),
            ...of('failed').slice(every ? 0 : -50), ...of('done', 'cancelled').slice(every ? 0 : -10).reverse()];
  }
  function count(all) {
    const n = state => all.filter(j => j.state === state).length;
    $('#batch').hidden = all.length < 2 && !n('failed') && !n('done') && !n('cancelled');
    $('#clear-done').hidden = !(n('done') + n('cancelled'));
    $('#batch-count').textContent = [`${T.st_running}: ${n('running')}`, `${T.batch_done}: ${n('done')} / ${all.length}`,
      `${T.batch_waiting}: ${n('queued')}`, `${T.batch_failed}: ${n('failed')}`].join(' · ');
    $('#retry-failed').hidden = !n('failed');
    $('#cancel-all').hidden = !(n('queued') + n('running'));
  }
  let asked = 0, drawn = 0;
  async function refreshJobs() {
    const mine = ++asked;
    const { data } = await api('GET', `/api/jobs?lang=${document.documentElement.lang}`);
    if (mine < drawn) return;          // a later answer is already on screen
    drawn = mine;
    $('#preparing').hidden = !data.preparing;
    const list = $('#jobs');
    count(data.jobs || []);
    const jobs = shown(data.jobs || []);
    const focused = document.activeElement?.dataset.key;   // the list is drawn again every 2 s
    list.replaceChildren(...(jobs.length ? jobs.map(j => {
      const li = el('li', j.state);
      const at = jobs.filter(x => x.state === 'running');      // "Downloading 1 of 2"
      const which = j.state === 'running' && at.length > 1 ? ` ${at.indexOf(j) + 1} / ${at.length}` : '';
      li.append(el('div', 'state', T['st_' + j.state] + which), el('div', 'url', j.url));
      if (j.format !== 'flac' && j.quality !== 'video') li.append(el('div', 'small', T['f_' + j.format]));
      const text = j.state === 'running' ? j.progress : j.summary;
      if (text) li.append(el('pre', '', text));
      if (j.state === 'cancelled') li.append(el('div', 'small', T.cancelled_note));
      if (j.state === 'queued' || j.state === 'running') {
        const b = el('button', 'cancel', T.cancel_button);
        b.dataset.key = `cancel ${j.id}`;
        b.setAttribute('aria-label', `${T.cancel_button}: ${j.url}`);
        b.addEventListener('click', async () => { b.disabled = true; await api('POST', `/api/jobs/${j.id}/cancel`); refreshJobs(); });
        li.append(b);
      }
      if (j.state === 'queued') {
        const up = el('button', 'secondary first', T.first_button);
        up.dataset.key = `first ${j.id}`;
        up.setAttribute('aria-label', `${T.first_button}: ${j.url}`);
        up.addEventListener('click', async () => { up.disabled = true; await api('POST', `/api/jobs/${j.id}/first`); refreshJobs(); });
        li.append(' ', up);
      }
      if (['done', 'failed', 'cancelled'].includes(j.state)) {
        const x = el('button', 'remove', '×');
        x.dataset.key = `remove ${j.id}`;
        x.title = T.remove_button;
        x.setAttribute('aria-label', `${T.remove_button}: ${j.url}`);
        x.addEventListener('click', async () => { x.disabled = true; await api('POST', `/api/jobs/${j.id}/remove`); refreshJobs(); });
        li.prepend(x);
      }
      return li;
    }) : [el('li', 'empty', T.queue_empty)]));
    if (focused) [...list.querySelectorAll('button')].find(b => b.dataset.key === focused)?.focus();
  }
  refreshJobs(); setInterval(refreshJobs, 2000);
}

if (page === 'cuentas') {
  refreshAccounts();
  document.querySelectorAll('form.account').forEach(form => form.addEventListener('submit', async ev => {
    ev.preventDefault();
    const msg = $('.msg', form), btn = $('button', form);
    btn.disabled = true; say(msg, T.saving);
    const body = Object.fromEntries(new FormData(form));
    const r = await api('POST', '/api/accounts/' + form.dataset.service, body);
    btn.disabled = false;
    form.querySelectorAll('input[type=password]').forEach(i => i.value = '');
    if (r.ok && r.data.state === 'ok') say(msg, T.saved_ok, 'good'); else say(msg, T.saved_error, 'bad');
    refreshAccounts();
  }));
  $('#qobuz-start').addEventListener('click', async ev => {
    const btn = ev.target, msg = $('[data-service=qobuz] .msg');
    btn.disabled = true; say(msg, T.saving);
    const r = await api('POST', '/api/accounts/qobuz/start');
    if (r.ok) { location.href = r.data.url; return; }
    btn.disabled = false; say(msg, T[r.data.detail] || T.saved_error, 'bad');
  });
  $('#tidal-start').addEventListener('click', async () => {
    const box = $('[data-service=tidal]'), msg = $('.msg', box);
    say(msg, T.saving);
    const r = await api('POST', '/api/accounts/tidal/start');
    if (!r.ok) { say(msg, T.saved_error, 'bad'); return; }
    say(msg, '');
    const a = $('#tidal-link'); a.href = r.data.url; a.textContent = r.data.url;
    $('#tidal-code').textContent = r.data.code; $('#tidal-box').hidden = false;
    const timer = setInterval(async () => {
      const p = await api('GET', '/api/accounts/tidal/poll');
      if (p.data.state === 'pending') return;
      clearInterval(timer); $('#tidal-box').hidden = true;
      say(msg, p.data.state === 'ok' ? T.saved_ok : T.saved_error, p.data.state === 'ok' ? 'good' : 'bad');
      refreshAccounts();
    }, 2000);
  });
}

if (page === 'apple') {
  const appleProblem = ({ state, detail }) => ({ busy: T.apple_busy, no_subscription: T.apple_no_subscription })[state]
    || (detail ? `${T.login_error} (${detail})` : T.login_error);
  async function refreshApple() {
    const { data } = await api('GET', '/api/apple');
    const b = $('#apple-status');
    b.textContent = T['apple_' + data.state] || data.state;
    b.className = 'badge ' + (data.state === 'logged_in' ? 'ok' : '');
  }
  refreshApple(); setInterval(refreshApple, 5000);
  $('#apple-login').addEventListener('submit', async ev => {
    ev.preventDefault();
    const form = ev.target, msg = $('.msg', form), btn = $('button', form);
    btn.disabled = true; say(msg, T.saving);
    const r = await api('POST', '/api/apple/login', Object.fromEntries(new FormData(form)));
    btn.disabled = false; form.password.value = '';
    if (r.data.state === 'challenge') { say(msg, ''); $('#apple-code').hidden = false; $('#apple-code input').focus(); }
    else if (r.data.state === 'ok') say(msg, T.saved_ok, 'good');
    else { say(msg, appleProblem(r.data), 'bad'); $('#apple-code').hidden = true; }
    refreshApple();
  });
  $('#apple-code').addEventListener('submit', async ev => {
    ev.preventDefault();
    const form = ev.target, msg = $('#apple-login .msg'), btn = $('button', form);
    btn.disabled = true; say(msg, T.saving);
    const r = await api('POST', '/api/apple/challenge', { code: form.code.value });
    btn.disabled = false; form.reset();
    if (r.data.state !== 'challenge') form.hidden = true;
    if (r.data.state === 'ok') say(msg, T.saved_ok, 'good');
    else if (r.data.state === 'challenge') say(msg, T.code_label);
    else say(msg, appleProblem(r.data), 'bad');
    refreshApple();
  });
}

if (page === 'ajustes') {
  const apart = $('#s-folder');
  document.querySelectorAll('input[name=place]').forEach(i => i.addEventListener('change', () => { $('#s-apart').hidden = i.value === 'library'; }));
  $('#settings-form').addEventListener('submit', async ev => {
    ev.preventDefault();
    const form = ev.target, msg = $('.msg', form);
    const on = [...form.querySelectorAll('input[name=service]:checked')].map(i => i.value);
    const all = [...form.querySelectorAll('input[name=service]')].map(i => i.value);
    const r = await api('POST', '/api/settings', { quality: form.quality.value, format: form.elements.format.value, skip_owned: form.elements.skip_owned.checked, formats_folder: form.elements.place.value === 'folder' ? apart.value.trim() || apart.defaultValue : '', disabled_services: all.filter(s => !on.includes(s)), download_videos: form.elements.download_videos.checked, parallel: +form.elements.parallel.value });
    say(msg, r.ok ? T.settings_saved : T[r.data.detail] || T.saved_error, r.ok ? 'good' : 'bad');
  });

  const naming = $('#naming-form'), videos = $('#video-form');
  for (const group of document.querySelectorAll('.naming')) {
    const choice = $('select', group), text = $('input', group), pieces = [...group.querySelectorAll('[data-piece]')];
    const show = () => {
      $('.custom', group).hidden = choice.value !== 'custom';
      $('.result', group).textContent = pieces.reduce((out, b) => out.replaceAll(`{${b.dataset.piece}}`, b.dataset.sample), text.value);
    };
    // Custom starts from the format that was chosen, so there is something to change.
    choice.addEventListener('change', () => { if (choice.value !== 'custom') text.value = choice.value; show(); });
    text.addEventListener('input', show);
    pieces.forEach(b => b.addEventListener('click', () => {
      text.setRangeText(`{${b.dataset.piece}}`, text.selectionStart, text.selectionEnd, 'end');
      text.focus(); show();
    }));
    show();
  }
  naming.addEventListener('submit', async ev => {
    ev.preventDefault();
    const r = await api('POST', '/api/naming', { folders: naming.elements.folders.value, names: naming.elements.names.value });
    say($('.msg', naming), r.ok ? T.settings_saved : T[r.data.detail] || T.format_unknown, r.ok ? 'good' : 'bad');
  });
  videos.addEventListener('submit', async ev => {
    ev.preventDefault();
    const r = await api('POST', '/api/videos', { folder: videos.elements.folder.value, folders: videos.elements.folders.value, names: videos.elements.names.value });
    say($('.msg', videos), r.ok ? T.settings_saved : T[r.data.detail] || T.format_unknown, r.ok ? 'good' : 'bad');
  });
}

if (page === 'vigilados') {
  let kind = 'playlist', offset = 0, timer = 0;
  const msg = $('#watch-msg');
  const post = async (path, body) => { const r = await api('POST', path, body); await draw(); return r; };
  async function draw() {
    clearTimeout(timer);
    const q = new URLSearchParams({ kind, offset, search: $('#watch-search').value });
    const d = (await api('GET', '/api/watch?' + q)).data;
    if (!d.items) return;
    document.querySelectorAll('[data-kind]').forEach(b => {
      b.setAttribute('aria-pressed', b.dataset.kind === kind);
      $('span', b).textContent = d.totals[b.dataset.kind];
    });
    $('#watch-note').hidden = kind !== 'artist';
    $('#watch-export').href = '/api/watch/export?kind=' + kind;
    $('#watch-daily').checked = d.daily;
    $('#watch-check').disabled = d.running;
    if (d.running) say(msg, `${T.watch_running} ${d.done} / ${d.total}`);
    else if (msg.textContent.startsWith(T.watch_running)) say(msg, d.error || '');
    $('#watch-list').replaceChildren(...d.items.map(row));
    if (!d.items.length) $('#watch-list').append(el('li', '', T.watch_empty));
    $('#watch-less').hidden = offset === 0;
    $('#watch-more').hidden = offset + d.items.length >= d.matching;
    if (d.running) timer = setTimeout(draw, 3000);
  }
  function row(item) {
    const li = el('li');
    const state = item.checked ? `${T.watch_last} ${new Date(item.checked * 1000).toLocaleDateString()} · ${item.found} ${T.watch_new}` : T.watch_never;
    li.append(el('strong', '', item.name || item.url), ' ',
      el('small', '', state + (item.paused ? ' · ' + T.watch_paused : '') + (item.error ? ' · ' + item.error : '')), ' ');
    const pause = el('button', '', item.paused ? T.watch_resume : T.watch_pause), drop = el('button', '', T.watch_remove);
    pause.type = drop.type = 'button';
    pause.addEventListener('click', () => post('/api/watch/pause', { url: item.url, paused: !item.paused }));
    drop.addEventListener('click', () => confirm(`${T.watch_remove}: ${item.name || item.url}?`) && post('/api/watch/remove', { url: item.url }));
    li.append(pause, ' ', drop);
    if (kind === 'playlist') {
      const who = el('button', '', T.watch_who);
      who.type = 'button';
      who.addEventListener('click', () => showArtists(item.url));
      li.append(' ', who);
    }
    return li;
  }
  let asked = '';
  async function showArtists(url) {      // nothing is added until the owner ticks it
    asked = url;
    const note = $('#found-msg'), list = $('#found-list');
    $('#found').hidden = false;
    $('#found-add').hidden = $('#found-all').hidden = true;
    list.replaceChildren();
    say(note, T.watch_found_wait);
    $('#found').scrollIntoView();
    const r = await api('POST', '/api/watch/artists', { url });
    if (asked !== url) return;           // another playlist was asked for meanwhile
    if (!r.ok) return say(note, r.data.detail || T.watch_bad, 'bad');
    say(note, r.data.artists.length ? '' : T.watch_found_none);
    $('#found-add').hidden = $('#found-all').hidden = !r.data.artists.length;
    list.replaceChildren(...r.data.artists.map(a => {
      const li = el('li'), label = el('label'), box = el('input');
      box.type = 'checkbox';
      box.value = a.url;
      box.dataset.name = a.name;
      label.append(box, ` ${a.name} (${a.count})`);
      li.append(label);
      return li;
    }));
  }
  $('#found-all').addEventListener('click', () => {
    document.querySelectorAll('#found-list input').forEach(box => { box.checked = true; });
    $('#found-add').click();
  });
  $('#found-add').addEventListener('click', async ev => {
    ev.target.disabled = true;
    for (const box of [...document.querySelectorAll('#found-list input:checked')]) {
      const r = await api('POST', '/api/watch', { url: box.value, name: box.dataset.name });
      if (r.ok) box.closest('li').remove();
    }
    ev.target.disabled = false;
    draw();
  });
  $('#found-close').addEventListener('click', () => { asked = ''; $('#found').hidden = true; });
  $('#watch-add').addEventListener('submit', async ev => {
    ev.preventDefault();
    const r = await post('/api/watch', { url: $('#watch-url').value.trim() });
    if (!r.ok) return say(msg, T.watch_bad, 'bad');
    $('#watch-url').value = '';
    const { urls, bad } = r.data;
    say(msg, urls.length > 1 || bad ? `${T.watch_added}: ${urls.length}` + (bad ? ` · ${T.watch_skipped}: ${bad}` : '') : '');
    if (urls.length === 1 && urls[0].includes('/playlist/')) showArtists(urls[0]);
  });
  $('#watch-file').addEventListener('change', async ev => {
    const file = ev.target.files[0];
    if (file) $('#watch-url').value = await file.text();
    ev.target.value = '';
  });
  $('#watch-check').addEventListener('click', () => post('/api/watch/check'));
  $('#watch-daily').addEventListener('change', ev => post('/api/watch/daily', { on: ev.target.checked }));
  $('#watch-search').addEventListener('input', () => { offset = 0; draw(); });
  document.querySelectorAll('[data-kind]').forEach(b => b.addEventListener('click', () => { kind = b.dataset.kind; offset = 0; draw(); }));
  $('#watch-more').addEventListener('click', () => { offset += 100; draw(); });
  $('#watch-less').addEventListener('click', () => { offset = Math.max(0, offset - 100); draw(); });
  draw();
}
