/* DynaSage admin: core (state, GitHub API, front matter, login, Blogger-style frame, menus, dialogs).
   Views live in posts.js, layout.js, settings.js and pages.js. Every save is a Git commit through
   the GitHub API; the site rebuilds from it. */
'use strict';

/* ====================================================================== state & helpers */
const CFG_KEY = 'dsadmin.cfg', TOKEN_KEY = 'dsadmin.token', PENDING_KEY = 'dsadmin.pending';
const cfg = Object.assign({ owner: 'DynaSage', repo: 'DynaSage-Blog', branch: 'main', media: 'DynaSage/media', allowed: '' }, JSON.parse(localStorage.getItem(CFG_KEY) || '{}'));
let token = sessionStorage.getItem(TOKEN_KEY) || localStorage.getItem(TOKEN_KEY) || '';
let me = null, index = null, view = { name: 'posts' };
const SITE = 'https://blog.dynasage.com';
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const pending = () => JSON.parse(localStorage.getItem(PENDING_KEY) || '{}');
/* changes saved here show at once, before the site rebuild updates posts-index.json. Each entry is
   stamped; it is dropped once the index was generated well after it (the index then has it), so a
   stale entry can never bring back a deleted post. v = null marks a deletion. */
function setPending(f, v) { const p = pending(); if (v === undefined) delete p[f]; else p[f] = { v, t: Date.now() }; localStorage.setItem(PENDING_KEY, JSON.stringify(p)); }
const b64enc = s => btoa(unescape(encodeURIComponent(s)));
const b64dec = s => decodeURIComponent(escape(atob(s.replace(/\n/g, ''))));
const sleep = ms => new Promise(r => setTimeout(r, ms));

/* ====================================================================== GitHub API */
async function gh(path, opts = {}) {
  // no-cache: always revalidate with GitHub (a 304 is free). The browser may otherwise reuse a
  // response for 60s, so a save could build on an old commit ("Update is not a fast forward")
  // or on an old copy of a file (silently undoing a change made a moment before).
  const r = await fetch('https://api.github.com' + path, Object.assign({ cache: 'no-cache' }, opts, {
    headers: Object.assign({ Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' }, opts.headers || {})
  }));
  if (r.status === 204) return null;
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((j && j.message) || ('GitHub API ' + r.status));
  return j;
}
const R = () => `/repos/${cfg.owner}/${cfg.repo}`;
async function getFile(path, ref) {
  try {
    const j = await gh(`${R()}/contents/${encodeURI(path)}?ref=${ref || cfg.branch}`);
    if (j.content === '' && j.size > 0) { const b = await gh(`${R()}/git/blobs/${j.sha}`); return { text: b64dec(b.content), sha: j.sha }; }
    return { text: b64dec(j.content), sha: j.sha };
  } catch (e) { if (/Not Found/.test(e.message)) return null; throw e; }
}
/* The automation's own files: the blog is not rebuilt for them (paths-ignore in .github/workflows/pages.yml) */
const QUIET = /^automation\/(config|state|runs|providers|deployed|social)\.json$/;
/* One commit for any number of file changes: [{path, text} | {path, base64} | {path, delete:true}], or a function that
   makes this list from the commit it is built on (so that it can read a file's newest version first).
   Commit summaries are always "initial commit" (owner's rule); the description says what changed. */
async function commit(changes, description) {
  const blobs = async list => {
    const tree = [];
    for (const c of list) {
      if (c.delete) { tree.push({ path: c.path, mode: '100644', type: 'blob', sha: null }); continue; }
      const blob = await gh(`${R()}/git/blobs`, { method: 'POST', body: JSON.stringify(c.base64 ? { content: c.base64, encoding: 'base64' } : { content: c.text, encoding: 'utf-8' }) });
      tree.push({ path: c.path, mode: '100644', type: 'blob', sha: blob.sha });
    }
    return tree;
  };
  const made = typeof changes === 'function' ? null : await blobs(changes);
  // If another commit lands between reading the branch and moving it (the hourly build, the
  // automation, or a save in another tab), rebuild on the new head and try again.
  for (let attempt = 1; ; attempt++) {
    const ref = await gh(`${R()}/git/ref/heads/${cfg.branch}`, { cache: 'no-store' });
    const head = await gh(`${R()}/git/commits/${ref.object.sha}`);
    const tree = made || await blobs(await changes(ref.object.sha));
    const t = await gh(`${R()}/git/trees`, { method: 'POST', body: JSON.stringify({ base_tree: head.tree.sha, tree }) });
    const cm = await gh(`${R()}/git/commits`, { method: 'POST', body: JSON.stringify({ message: 'initial commit\n\n' + description, tree: t.sha, parents: [head.sha] }) });
    try {
      await gh(`${R()}/git/refs/heads/${cfg.branch}`, { method: 'PATCH', body: JSON.stringify({ sha: cm.sha }) });
    } catch (e) {
      if (attempt < 4 && /fast.forward/i.test(e.message)) { await new Promise(r => setTimeout(r, 600 * attempt)); continue; }
      throw e;
    }
    if (!tree.every(x => QUIET.test(x.path))) watchBuild();
    return cm;
  }
}
async function dispatch(workflow, inputs) {
  await gh(`${R()}/actions/workflows/${workflow}/dispatches`, { method: 'POST', body: JSON.stringify({ ref: cfg.branch, inputs: inputs || {} }) });
}
/* for a message: a link to the runs of a workflow */
const onGitHub = workflow => ({ label: 'Open', fn: () => window.open(`https://github.com/${cfg.owner}/${cfg.repo}/actions/workflows/${workflow}`, '_blank') });
/* hugo.toml: replace one key's value, keeping comments and layout */
function tomlSet(text, key, value, section) {
  const v = typeof value === 'string' ? JSON.stringify(value) : String(value);
  const lines = text.split('\n'); let sec = '';
  for (let i = 0; i < lines.length; i++) {
    const s = lines[i].match(/^\s*\[([^\]]+)\]\s*$/); if (s) { sec = s[1].trim(); continue; }
    const m = lines[i].match(/^(\s*)([\w.]+)(\s*=\s*)("(?:[^"\\]|\\.)*"|[^#\s]+)(.*)$/);
    if (m && m[2] === key && sec === (section || '')) { lines[i] = m[1] + m[2] + m[3] + v + m[5]; return lines.join('\n'); }
  }
  throw new Error(`hugo.toml: ${section ? '[' + section + '] ' : ''}${key} not found`);
}
function tomlGet(text, key, section) {
  let sec = '';
  for (const line of text.split('\n')) {
    const s = line.match(/^\s*\[([^\]]+)\]\s*$/); if (s) { sec = s[1].trim(); continue; }
    const m = line.match(/^\s*([\w.]+)\s*=\s*("(?:[^"\\]|\\.)*"|[^#\s]+)/);
    if (m && m[1] === key && sec === (section || '')) { try { return JSON.parse(m[2]); } catch (e) { return m[2]; } }
  }
  return undefined;
}

/* ====================================================================== front matter (same format as tools/migrate.py) */
function parseDoc(text) {
  const m = text.match(/^---\n([\s\S]*?)\n---\n?/);
  const fm = {}, order = [], extra = [];
  if (!m) return { fm, order, body: text, extra };
  const lines = m[1].split('\n');
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const mm = line.match(/^([A-Za-z_][\w-]*):\s?(.*)$/);
    if (!mm) { extra.push(line); continue; }
    const k = mm[1], v = mm[2];
    if (v === '' && i + 1 < lines.length && /^\s/.test(lines[i + 1])) {
      const block = [line]; while (i + 1 < lines.length && /^\s/.test(lines[i + 1])) block.push(lines[++i]);
      fm[k] = { __raw: block.join('\n') }; order.push(k); continue;
    }
    let val; try { val = JSON.parse(v); } catch (e) { val = v; }
    fm[k] = val; order.push(k);
  }
  return { fm, order, body: text.slice(m[0].length), extra };
}
function dumpDoc(fm, body, order) {
  const keys = (order || []).filter(k => k in fm).concat(Object.keys(fm).filter(k => !(order || []).includes(k)));
  const out = ['---'];
  for (const k of keys) {
    const v = fm[k];
    if (v === undefined || v === null) continue;
    if (v && v.__raw) { out.push(v.__raw); continue; }
    if (typeof v === 'boolean' || typeof v === 'number') out.push(`${k}: ${v}`);
    else if (Array.isArray(v)) out.push(`${k}: [${v.map(x => JSON.stringify(x)).join(', ')}]`); // same as Python json.dumps (tools/migrate.py)
    else if (k === 'date' || k === 'lastmod' || (k === 'release' && /^[a-z]+$/.test(v))) out.push(`${k}: ${v}`);
    else out.push(`${k}: ${JSON.stringify(v)}`);
  }
  out.push('---');
  return out.join('\n') + '\n' + body.replace(/^\n+/, '') + (body.endsWith('\n') ? '' : '\n');
}
function setRelease(fm, release) {
  fm.release = release;
  delete fm.draft; delete fm.trashed;
  if (release === 'hidden') fm.build = { __raw: 'build:\n  render: never\n  list: never' }; else delete fm.build;
}
function setTrashed(fm, on) {
  if (on) { fm.trashed = true; fm.build = { __raw: 'build:\n  render: never\n  list: never' }; }
  else { delete fm.trashed; if (fm.release !== 'hidden') delete fm.build; }
}
function plainText(html) {
  const d = document.createElement('div');
  d.innerHTML = html.replace(/<(script|style|noscript)[\s\S]*?<\/\1>/gi, ' ').replace(/<br\s*\/?>|<\/(p|div|h[1-6]|li|tr)>/gi, ' ');
  return (d.textContent || '').replace(/ /g, ' ').replace(/\s+/g, ' ').trim();
}
function derived(body) {
  const text = plainText(body);
  const yt = (body.match(/youtube(?:-nocookie)?\.com\/(?:embed|v)\/([\w-]{6,})/) || [])[1];
  const img = [...body.matchAll(/<img\b[^>]*?\ssrc\s*=\s*["']([^"']+)["']/gi)].map(m => m[1]).find(u => /^(https?:)?\/|^data:/i.test(u) && !/\/\/example\.com\//i.test(u)) || (yt ? 'https://img.youtube.com/vi/' + yt + '/hqdefault.jpg' : '');
  return {
    image: img.replace(/&amp;/g, '&'),
    snippet: text.length <= 90 ? text : text.slice(0, 87).replace(/\s+$/, '') + '…',
    summary_text: text.slice(0, 140) + (text.length > 140 ? '...' : '')
  };
}
function istISO(d) { const t = new Date(d.getTime() + 330 * 60000); return t.toISOString().slice(0, 19) + '+05:30'; }
function toLocalInput(iso) { const d = new Date(iso || Date.now()); const t = new Date(d.getTime() + 330 * 60000); return t.toISOString().slice(0, 16); }
function fromLocalInput(v) { return new Date(v + ':00+05:30'); }
function blogSlug(title) {
  let s = title.toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  if (s.length > 40) { s = s.slice(0, 40); if (s.includes('-')) s = s.slice(0, s.lastIndexOf('-')); }
  return s || 'post';
}
function sortLabels(a) { return [...new Set(a.map(s => s.trim()).filter(Boolean))].sort((x, y) => x.toLowerCase() < y.toLowerCase() ? -1 : x.toLowerCase() > y.toLowerCase() ? 1 : 0); }
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
function shortDate(iso) { // Blogger list format: "Nov 28" this year, "Jan 7, 2025" otherwise (blog time zone)
  if (!iso) return '';
  const d = new Date(new Date(iso).getTime() + 330 * 60000);
  const y = d.getUTCFullYear(), now = new Date(Date.now() + 330 * 60000);
  return MON[d.getUTCMonth()] + ' ' + d.getUTCDate() + (y === now.getUTCFullYear() ? '' : ', ' + y);
}
function dayTime(iso) { // "Today, 12:31", "Yesterday, 22:00", "Dec 30, 15:31": India time in 24 hours, as the posting times are
  const at = istISO(new Date(iso)), ago = (Date.parse(istISO(new Date()).slice(0, 10)) - Date.parse(at.slice(0, 10))) / 864e5;
  return (ago === 0 ? 'Today' : ago === 1 ? 'Yesterday' : ago < 300 ? shortDate(iso).split(',')[0] : shortDate(iso)) + ', ' + at.slice(11, 16);
}
function longStamp(iso) { // "3/4/24 11:24 PM"
  const d = new Date(new Date(iso || Date.now()).getTime() + 330 * 60000);
  let h = d.getUTCHours(); const ap = h >= 12 ? 'PM' : 'AM'; h = h % 12 || 12;
  return `${d.getUTCMonth() + 1}/${d.getUTCDate()}/${String(d.getUTCFullYear()).slice(2)} ${h}:${String(d.getUTCMinutes()).padStart(2, '0')} ${ap}`;
}

/* ====================================================================== shared data files */
let layoutCache = null, settingsCache = null, statsCache = null;
async function loadLayout(force) {
  if (layoutCache && !force) return layoutCache;
  const f = await getFile('data/layout.json');
  layoutCache = { data: f ? JSON.parse(f.text) : { sections: [] }, sha: f && f.sha };
  return layoutCache;
}
async function loadSettings(force) {
  if (settingsCache && !force) return settingsCache;
  const f = await getFile('data/settings.json');
  settingsCache = f ? JSON.parse(f.text) : {};
  return settingsCache;
}
async function saveSettings(patch, desc, extra) {
  const s = Object.assign(await loadSettings(true), patch);
  await commit([{ path: 'data/settings.json', text: JSON.stringify(s, null, 1) + '\n' }].concat(extra || []), desc);
  settingsCache = s;
  return s;
}
async function loadStats() {
  if (statsCache !== null) return statsCache;
  try { const r = await fetch('/admin/stats.json?ts=' + Date.now(), { cache: 'no-store' }); statsCache = r.ok ? await r.json() : false; } catch (e) { statsCache = false; }
  return statsCache;
}
async function loadIndex(force) {
  if (index && !force) return index;
  const r = await fetch('/admin/posts-index.json?ts=' + Date.now());
  const data = r.ok ? await r.json() : { items: [] };
  index = data.items;
  const built = Date.parse(data.generated || '') || 0, p = pending();
  let stale = false;
  for (const f in p) {
    const e = p[f];
    // unstamped entries (older admin) and entries the index already reflects are dropped;
    // 10 minutes covers a rebuild that started before the change was committed
    if (!e || typeof e !== 'object' || !('t' in e) || (built && built > e.t + 10 * 60000)) { delete p[f]; stale = true; continue; }
    const i = index.findIndex(x => x.f === f);
    if (e.v === null) { if (i >= 0) index.splice(i, 1); }
    else if (i >= 0) index[i] = Object.assign(index[i], e.v); else index.unshift(e.v);
  }
  if (stale) localStorage.setItem(PENDING_KEY, JSON.stringify(p));
  return index;
}

/* ====================================================================== UI primitives */
let snackTimer = null;
/* toast kinds: [icon, message pattern]; the first match wins, anything else is a success. Pass `kind` to set it directly */
const SNACKS = {
  busy: ['refresh', /…$/],
  done: ['done', /^(Saved|Draft saved|Favicon saved)/],
  error: ['close', /^(Could not|Upload failed|The blog could not)/],
  warn: ['pan_tool', /^(Enter|Select|Add an? |Use a |The passwords|Each |A (post|page) address|Another |That |This source|Media repo)/],
  info: ['info', /^(No (results|changes)|Started|Rebuild started|Automation started)/]
};
function snackKind(msg, ms) { return Object.keys(SNACKS).find(k => (k !== 'busy' || !ms) && SNACKS[k][1].test(msg)) || 'done'; }
function snack(msg, ms = 4000, action, kind) {
  msg = String(msg); kind = kind || snackKind(msg, ms);
  $$('.snack').forEach(s => s.remove()); clearTimeout(snackTimer);
  const s = document.createElement('div'); s.className = 'snack k-' + kind + (action ? ' has-act' : '');
  s.setAttribute('role', kind === 'error' ? 'alert' : 'status');
  s.innerHTML = `${ic(SNACKS[kind][0])}<span>${esc(msg)}</span>${action ? `<a>${esc(action.label)}</a>` : ''}`;
  const hide = () => { s.classList.add('out'); setTimeout(() => s.remove(), 170); };
  if (action) s.querySelector('a').onclick = () => { hide(); action.fn(); };
  document.body.appendChild(s);
  if (ms) snackTimer = setTimeout(hide, ms);
}
const toast = snack;
function closeMenus() { $$('.menu').forEach(m => m.remove()); }
/* items: [{label, icon, value, on, dis, sep, head}] */
function menu(anchor, items, onPick, opts = {}) {
  closeMenus();
  const m = document.createElement('div'); m.className = 'menu';
  m.innerHTML = items.map((it, i) => it.sep ? '<div class="mi-sep"></div>' : it.head ? `<div class="mi-head">${esc(it.head)}</div>`
    : `<div class="mi-item${it.on ? ' on' : ''}${it.dis ? ' dis' : ''}" data-i="${i}">${it.icon ? ic(it.icon) : ''}<span${it.style ? ` style="${esc(it.style)}"` : ''}>${esc(it.label)}</span></div>`).join('');
  document.body.appendChild(m);
  const r = anchor.getBoundingClientRect();
  const w = Math.max(m.offsetWidth, opts.width || 0); if (opts.width) m.style.width = opts.width + 'px';
  let left = opts.alignRight ? r.right - w : r.left, top = opts.over ? r.top : r.bottom + 4;
  left = Math.max(8, Math.min(left, innerWidth - w - 8));
  if (top + m.offsetHeight > innerHeight - 8) top = Math.max(8, innerHeight - m.offsetHeight - 8);
  m.style.left = left + 'px'; m.style.top = top + 'px';
  m.addEventListener('mousedown', e => e.preventDefault()); // keep the editor's selection and focus
  m.onclick = e => { e.stopPropagation(); const el = e.target.closest('[data-i]'); if (!el || el.classList.contains('dis')) return; closeMenus(); onPick(items[+el.dataset.i].value, items[+el.dataset.i]); };
  menuOpenEvent = window.event || null;
  return m;
}
/* one global "click outside closes menus" handler; ignores the click that opened the menu */
let menuOpenEvent = null;
document.addEventListener('click', e => { if (e !== menuOpenEvent && !e.target.closest('.menu')) closeMenus(); });
/* Material dialog. actions: [{label, value, acc}] → resolves with the clicked value (null on scrim/Esc) */
function dialog({ title, body, actions, wide, small, onOpen, keep }) {
  return new Promise(res => {
    const sc = document.createElement('div'); sc.className = 'scrim';
    sc.innerHTML = `<div class="dlg${wide ? ' wide' : small ? ' sm' : ''}${title ? '' : ' nohead'}" role="dialog" aria-modal="true">${title ? `<h2>${esc(title)}</h2>` : ''}<div class="dbody">${body || ''}</div>
      <div class="dact">${(actions || [{ label: 'OK', value: true, acc: true }]).map((a, i) => `<button class="tbtn${a.acc ? ' acc' : ''}${a.left ? ' left' : ''}" data-a="${i}">${esc(a.label)}</button>`).join('')}</div></div>`;
    document.body.appendChild(sc);
    const close = v => { document.removeEventListener('keydown', onKey); sc.classList.add('closing'); setTimeout(() => sc.remove(), 140); res(v); };
    sc._close = close;
    const onKey = e => { if (e.key === 'Escape') close(null); };
    document.addEventListener('keydown', onKey);
    sc.addEventListener('mousedown', e => { if (e.target === sc && !keep) close(null); });
    $$('[data-a]', sc).forEach(b => b.onclick = async () => {
      const a = (actions || [{ value: true }])[+b.dataset.a];
      if (a.check) { const ok = await a.check(sc); if (!ok) return; }
      close(a.value);
    });
    const first = $('input,textarea,select', sc); if (first) setTimeout(() => first.focus(), 30);
    if (onOpen) onOpen(sc);
    const bd = $('.dbody', sc), cut = () => { bd.classList.toggle('cut-a', bd.scrollTop > 0); bd.classList.toggle('cut-b', bd.scrollTop + bd.clientHeight < bd.scrollHeight - .9); };
    bd.addEventListener('scroll', cut, { passive: true }); setTimeout(cut, 60);
    if (window.ResizeObserver) { const ro = new ResizeObserver(cut); ro.observe(bd); [...bd.children].forEach(x => ro.observe(x)); }
  });
}
async function confirmBox(text, okLabel = 'OK', title) {
  return !!(await dialog({ title, small: true, body: `<p class="dtxt">${esc(text)}</p>`, actions: [{ label: 'Cancel', value: false }, { label: okLabel, value: true, acc: true }] }));
}
/* form bits */
/* Everything that slides open or shut uses this: height (and padding) with a fade, in the page's easing.
   el is shown with el.hidden = false before and hidden again after closing; done(open) runs at the end.
   Instant when the system asks for less motion. A second call mid-way turns it round smoothly. */
function slide(el, open, done) {
  if (!el) return;
  if (el._anim) el._anim.cancel();
  const fin = () => { el._anim = null; el.style.overflow = ''; if (!open) el.hidden = true; if (done) done(open); };
  if (!el.animate || matchMedia('(prefers-reduced-motion: reduce)').matches) { el.hidden = !open; if (done) done(open); return; }
  el.hidden = false;
  const cs = getComputedStyle(el), full = { height: el.scrollHeight + 'px', paddingTop: cs.paddingTop, paddingBottom: cs.paddingBottom, opacity: 1 };
  const none = { height: '0px', paddingTop: '0px', paddingBottom: '0px', opacity: 0 };
  el.style.overflow = 'hidden';
  const a = el._anim = el.animate(open ? [none, full] : [full, none], { duration: Math.min(380, 200 + el.scrollHeight / 12), easing: 'cubic-bezier(.2,0,0,1)' });
  a.onfinish = fin;
}
/* every <details> (Stats rows): slide its content instead of the browser's jump */
document.addEventListener('click', e => {
  const sum = e.target.closest('details>summary'); if (!sum) return;
  const d = sum.parentNode, body = [...d.children].filter(c => c !== sum);
  if (!body.length) return;
  e.preventDefault();
  if (!d.open) { d.open = true; body.forEach(b => slide(b, true)); }
  else { let n = body.length; body.forEach(b => slide(b, false, () => { if (--n === 0) { d.open = false; body.forEach(x => { x.hidden = false; }); } })); }
});
function swHTML(id, on, dis) { return `<label class="sw"><input type="checkbox" id="${id}"${on ? ' checked' : ''}${dis ? ' disabled' : ''}><span class="tr"></span><span class="th"></span></label>`; }
/* Every text field: outlined, with its label in the field until there is text, then on the border (an example text keeps it there).
   o: type, textarea + rows, ph (example), max (with a counter), hint, dis, cls, trail (icon buttons in the field). A password gets an eye. */
const EYE = `<button class="ib" type="button" data-eye title="Show" aria-label="Show">${ic('visibility')}</button>`;
document.addEventListener('click', e => {
  const b = e.target.closest('[data-eye]'); if (!b) return;
  const i = $('input', b.closest('.mf')), show = i.type === 'password';
  i.type = show ? 'text' : 'password'; b.title = show ? 'Hide' : 'Show'; b.setAttribute('aria-label', b.title); b.innerHTML = ic(show ? 'visibility_off' : 'visibility');
});
function mfHTML(id, label, value, o = {}) {
  const v = value == null ? '' : value, trail = (o.type === 'password' ? EYE : '') + (o.trail || '');
  const at = `id="${id}" placeholder="${esc(o.ph || (label ? ' ' : ''))}"${o.max ? ` maxlength="${o.max}"` : ''}${o.dis ? ' disabled' : ''}`;
  return `<div class="mf${label ? ' fl' : ''}${label && o.ph ? ' up' : ''}${o.cls ? ' ' + o.cls : ''}">`
    + (o.textarea ? `<textarea ${at} rows="${o.rows || 1}">${esc(v)}</textarea>` : `<input ${at} type="${o.type || 'text'}" value="${esc(v)}">`)
    + (label ? `<label for="${id}">${esc(label)}</label>` : '') + (trail ? `<span class="tico">${trail}</span>` : '')
    + (o.max ? `<span class="cnt" data-cnt="${id}">${String(v).length} / ${o.max}</span>` : '') + (o.hint ? `<div class="hint">${o.hint}</div>` : '') + '</div>';
}
/* the same look for a list or a date (their label is always on the border) */
function ctlHTML(id, label, control) { return `<div class="mf fl up">${control}<label for="${id}">${esc(label)}</label></div>`; }
/* "Add ..." under a list, with its icon; it lines up with the fields or cards above it */
function addBtn(id, label, icon) { return `<div class="addline"><button class="mbtn ico" type="button" id="${id}">${ic(icon || 'add')}${esc(label)}</button></div>`; }
function radioHTML(name, value, label, checked) { return `<label class="radio"><input type="radio" name="${name}" value="${esc(value)}"${checked ? ' checked' : ''}><span>${esc(label)}</span></label>`; }
function wireFields(root) { // counters, auto-growing textareas
  $$('[data-cnt]', root).forEach(c => { const i = $('#' + CSS.escape(c.dataset.cnt), root); if (i) i.addEventListener('input', () => { c.textContent = i.value.length + ' / ' + i.maxLength; }); });
  $$('.mf textarea', root).forEach(t => { const g = () => { t.style.height = 'auto'; t.style.height = t.scrollHeight + t.offsetHeight - t.clientHeight + 'px'; }; /* with its borders, so one line is as tall as any field */ t.addEventListener('input', g); setTimeout(g, 0); });
}

/* ====================================================================== build status (shown at the top of the left menu) */
let buildTimer = null, lastBuild = null, buildFetched = 0;
async function buildState() {
  try {
    const j = await gh(`${R()}/actions/workflows/pages.yml/runs?per_page=1&branch=${cfg.branch}`);
    const r = j.workflow_runs[0];
    if (!r) { lastBuild = { st: 'none' }; buildFetched = Date.now(); drawBuild(); return null; }
    lastBuild = { st: r.status === 'completed' ? r.conclusion : r.status, url: r.html_url, at: r.updated_at || r.created_at, started: r.created_at, event: r.event };
    buildFetched = Date.now(); drawBuild(); return lastBuild;
  } catch (e) { if (!lastBuild) { lastBuild = { st: 'none' }; drawBuild(); } return null; }
}
function agoText(iso) {
  const m = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
  return m < 1 ? 'just now' : m < 60 ? m + ' min ago' : m < 1440 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' days ago';
}
function drawBuild() {
  const el = $('#buildBox'); if (!el) return;
  const b = lastBuild;
  const st = !b ? 'unknown' : b.st === 'none' ? 'none' : b.st === 'success' ? 'live' : (b.st === 'failure' || b.st === 'cancelled' || b.st === 'timed_out') ? 'failed' : 'building';
  const label = { live: 'Blog is live', building: 'Updating the blog…', failed: 'Last update failed', unknown: 'Checking blog status…', none: 'Blog status unavailable' }[st];
  const sub = !b || st === 'none' ? '' : st === 'building' ? 'Started ' + agoText(b.started) : 'Updated ' + agoText(b.at);
  el.className = 'build ' + st;
  el.innerHTML = `<span class="dot"></span><span class="bt"><b>${label}</b>${sub ? `<span>${esc(sub)}</span>` : ''}</span><button class="ib" id="buildMenu" title="Build options">${ic('more_vert')}</button>`;
  el.onclick = e => {
    if (e.target.closest('#buildMenu')) return menu(e.target.closest('#buildMenu'), [{ label: 'View build details', icon: 'open_in_new', value: 'd' }, { label: 'Rebuild now', icon: 'refresh', value: 'r' }, { label: 'View blog', icon: 'remove_red_eye', value: 'v' }],
      async v => { if (v === 'd') window.open(b ? b.url : `https://github.com/${cfg.owner}/${cfg.repo}/actions`, '_blank');
        if (v === 'v') window.open(SITE + '/', '_blank');
        if (v === 'r') { try { await dispatch('pages.yml'); snack('Rebuild started'); watchBuild(); } catch (x) { snack('Could not start: ' + x.message); } } }, { width: 220 });
    if (b && b.url) window.open(b.url, '_blank');
  };
}
function watchBuild() {
  clearInterval(buildTimer); let n = 0, seenRunning = false;
  buildTimer = setInterval(async () => {
    const b = await buildState(); n++;
    if (!b || n > 80) return clearInterval(buildTimer);
    if (b.st !== 'success' && b.st !== 'failure' && b.st !== 'cancelled') seenRunning = true;
    if ((seenRunning || n > 3) && b.st === 'success') { clearInterval(buildTimer); snack('Your blog has been updated.', 5000, { label: 'View blog', fn: () => window.open(SITE + '/', '_blank') }); }
    else if ((seenRunning || n > 3) && (b.st === 'failure' || b.st === 'cancelled')) { clearInterval(buildTimer); snack('The blog could not be updated.', 0, { label: 'Details', fn: () => window.open(b.url, '_blank') }); }
  }, 10000);
}

/* ====================================================================== frame (top bar + left nav) */
function modeIcon() {
  const b = $('#modeBtn'); if (!b) return;
  const light = document.documentElement.classList.contains('light');
  if (!b.querySelector('.mode-sun')) b.innerHTML = ic('light_mode', 'mode-icon mode-sun') + ic('dark_mode', 'mode-icon mode-moon');
  b.classList.toggle('light', light); b.title = light ? 'Dark mode' : 'Light mode'; b.setAttribute('aria-label', b.title);
}
const NAV = [['posts', 'Posts', 'article'], ['stats', 'Stats', 'bar_chart'], ['comments', 'Comments', 'comment'], ['earnings', 'Earnings', 'attach_money'],
  ['pages', 'Pages', 'filter_none'], ['layout', 'Layout', 'web'], ['theme', 'Theme', 'format_paint'], ['settings', 'Settings', 'settings'], ['reading', 'Reading List', 'bookmark'],
  ['automation', 'Automation', 'autorenew']];
const TITLES = { posts: 'Posts', stats: 'Stats', comments: 'Comments', earnings: 'Earnings', pages: 'Pages', layout: 'Layout', theme: 'Theme', settings: 'Settings', reading: 'Reading List', automation: 'Automation', edit: 'Edit' };
function initials() { const n = (me && (me.name || me.login)) || 'D'; return n.trim()[0].toUpperCase(); }
function shell(inner, o = {}) {
  document.body.classList.toggle('editing', !!o.editor);
  window.onscroll = null;
  document.title = 'DynaSage: ' + (TITLES[view.name] || 'Posts');
  const isPages = view.name === 'pages';
  const lnScroll = ($('#ln') || {}).scrollTop || 0; // the sidebar is rebuilt below; keep where it was scrolled
  $('#app').innerHTML = `
  <header class="tb">
    ${o.editor ? `<button class="ib" id="backBtn" title="Back" aria-label="Back">${ic('arrow_back')}</button>` : `<button class="ib" id="navBtn" title="Main menu" aria-label="Main menu"><span class="hb"><i></i><i></i><i></i></span></button>`}
    <a class="logo" href="#posts" title="DynaSage. dashboard"><img src="logo.png" alt="" width="30" height="30"><span>DynaSage.</span></a>
    ${o.search ? `<div class="tb-search">${ic('search')}<input id="gsearch" placeholder="${isPages ? 'Search pages' : 'Search posts'}" value="${esc(view.q || '')}" aria-label="Search">
      <button class="ib" id="searchInfo" title="Search options">${ic('o_info')}</button></div>` : ''}
    <div class="tb-right">
      <button class="ib modebtn" id="modeBtn" type="button"></button>
      <button class="ib" id="helpBtn" title="Help">${ic('o_help_outline')}</button>
      <button class="ib" id="appsBtn" title="Apps">${ic('apps')}</button>
      <button class="avbtn" id="avBtn" title="${esc(me ? (me.name || me.login) : '')}"><span class="avatar">${me && me.avatar_url ? `<img src="${esc(me.avatar_url)}" alt="">` : esc(initials())}</span></button>
    </div>
  </header>
  ${o.editor ? '' : `<nav class="ln" id="ln">
    <div class="build unknown" id="buildBox" role="status"></div>
    <button class="ln-new" id="newBtn">${ic('add')}<span>${isPages ? 'New page' : 'New post'}</span></button>
    <hr>
    <div class="ln-items">${NAV.map(n => `<a class="ln-item${view.name === n[0] ? ' on' : ''}" href="#${n[0]}">${ic(n[2], '', view.name === n[0])}<span>${n[1]}</span></a>`).join('')}</div>
    <hr>
    <a class="ln-view" href="${SITE}/" target="_blank" rel="noopener">${ic('open_in_new')}<span>View blog</span></a>
    <div class="ln-foot"><a href="${SITE}/p/disclaimer.html" target="_blank">Terms of Service</a> · <a href="${SITE}/p/privacypolicy.html" target="_blank">Privacy</a> ·<br><a href="${SITE}/p/disclaimer.html" target="_blank">Content Policy</a></div>
  </nav><div class="nav-scrim" id="navScrim"></div>`}
  <div class="main${o.still ? '' : ' enter'}" id="main">${inner}</div>`;
  if (lnScroll && $('#ln')) $('#ln').scrollTop = lnScroll; // restore sidebar scroll so it doesn't jump to top on every click
  if ($('#navBtn')) $('#navBtn').onclick = () => {
    if (innerWidth <= 1100) document.body.classList.toggle('navopen');
    else { document.body.classList.toggle('navclosed'); try { localStorage.setItem('dsadmin.navclosed', document.body.classList.contains('navclosed') ? '1' : ''); } catch (e) {} }
  };
  if ($('#navScrim')) $('#navScrim').onclick = () => document.body.classList.remove('navopen');
  if ($('#buildBox')) { drawBuild(); if (Date.now() - buildFetched > 30000) buildState(); }
  if ($('#newBtn')) $('#newBtn').onclick = () => { location.hash = isPages ? 'edit/newpage' : 'edit/new'; };
  if ($('#gsearch')) $('#gsearch').addEventListener('input', e => { view.q = e.target.value; clearTimeout(view.qt); view.qt = setTimeout(() => postsView(isPages ? 'page' : 'post', true), 250); });
  if ($('#searchInfo')) $('#searchInfo').onclick = () => dialog({ title: 'Search', body: '<p class="dtxt">Search matches post titles, labels and addresses.<br>Use <b>label:Apple</b> to show only posts with a label.</p>' });
  modeIcon();
  $('#modeBtn').onclick = () => { // the blog's own setting ("darkmode" means light)
    const light = document.documentElement.classList.toggle('light');
    try { localStorage.setItem('mode', light ? 'darkmode' : 'light'); } catch (e) {}
    modeIcon();
  };
  $('#helpBtn').onclick = () => window.open(`https://github.com/${cfg.owner}/${cfg.repo}/blob/${cfg.branch}/legacy/README.md`, '_blank');
  $('#appsBtn').onclick = e => menu(e.currentTarget, [
    { label: 'Change many posts at once', icon: 'list', value: 'release' }, { label: 'Automation', icon: 'autorenew', value: 'automation' }, { sep: 1 },
    { label: 'GitHub repository', icon: 'code', value: 'gh' }, { label: 'Site builds', icon: 'refresh', value: 'builds' },
    { label: 'GoatCounter', icon: 'bar_chart', value: 'gc' }, { label: 'Disqus', icon: 'comment', value: 'dq' }],
    v => ({ release: () => { autoFold.release = autoFold.jump = true; if (location.hash === '#automation') automationView(); else location.hash = 'automation'; }, automation: () => { location.hash = 'automation'; },
      gh: () => window.open(`https://github.com/${cfg.owner}/${cfg.repo}`, '_blank'), builds: () => window.open(`https://github.com/${cfg.owner}/${cfg.repo}/actions`, '_blank'),
      gc: () => window.open('https://dynasage.goatcounter.com', '_blank'), dq: () => window.open('https://dopesatan.disqus.com/admin/moderate/', '_blank') })[v](), { alignRight: true, width: 260 });
  $('#avBtn').onclick = e => menu(e.currentTarget, [{ head: me ? (me.name || me.login) : '' }, { head: me ? '@' + me.login + ' · ' + cfg.owner + '/' + cfg.repo : '' }, { sep: 1 },
    { label: 'Profile', icon: 'person', value: 'profile' }, { label: 'Sign out', icon: 'logout', value: 'out' }],
    v => { if (v === 'out') logout(); else window.open((me && me.html_url) || `https://github.com/${me ? me.login : cfg.owner}`, '_blank'); }, { alignRight: true, width: 280 });
  if (o.back) $('#backBtn').onclick = o.back;
}

/* ====================================================================== email + password login
   static/admin/login.json (public) holds the GitHub token and repo settings, encrypted with AES-256-GCM.
   The key comes from PBKDF2-SHA256 (600,000 rounds) over "email\npassword"; the email is never stored. */
const LOGIN_FILE = 'static/admin/login.json', KDF_ITER = 600000;
const te = new TextEncoder(), td = new TextDecoder();
const u8b64 = u => btoa(String.fromCharCode(...u));
const b64u8 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
async function loginKey(email, pw, salt, iter) {
  const base = await crypto.subtle.importKey('raw', te.encode(email.trim().toLowerCase() + '\n' + pw), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey({ name: 'PBKDF2', salt, iterations: iter, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}
async function sealLogin(email, pw, payload) {
  const salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await loginKey(email, pw, salt, KDF_ITER);
  const data = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, te.encode(JSON.stringify(payload))));
  return JSON.stringify({ v: 1, kdf: 'PBKDF2-SHA256', iter: KDF_ITER, salt: u8b64(salt), iv: u8b64(iv), data: u8b64(data) }, null, 1) + '\n';
}
async function openLogin(email, pw, box) {
  const key = await loginKey(email, pw, b64u8(box.salt), box.iter);
  try { return JSON.parse(td.decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64u8(box.iv) }, key, b64u8(box.data)))); }
  catch (e) { throw new Error('Wrong email or password.'); }
}
async function fetchLoginBox() {
  try { const r = await fetch('/admin/login.json?ts=' + Date.now(), { cache: 'no-store' }); return r.ok ? await r.json() : null; } catch (e) { return null; }
}
async function loginView(err, useToken) {
  document.body.classList.remove('editing');
  document.title = 'DynaSage: Sign in';
  const box = useToken ? null : await fetchLoginBox();
  if (box) {
    $('#app').innerHTML = `<div class="login-wrap"><form class="login" id="lform" method="post" action="/admin/"><img class="logo" src="logo.png" alt="DynaSage."><h1>Sign in</h1><p class="c">to continue to DynaSage.</p>
    ${err ? `<p class="err">${esc(err)}</p>` : ''}
    ${mfHTML('lemail', 'Email', '', { type: 'email' })}${mfHTML('lpw', 'Password', '', { type: 'password' })}
    <label class="cbl"><input type="checkbox" id="lremember"> Keep me signed in on this device</label>
    <button class="fbtn" id="lgo" type="submit">Sign in</button>
    <a href="#" class="alt" id="ltok">Sign in with a GitHub token instead</a></form></div>`;
    $('#lemail').name = 'email'; $('#lemail').autocomplete = 'username'; $('#lemail').required = true;
    $('#lpw').name = 'password'; $('#lpw').autocomplete = 'current-password'; $('#lpw').required = true;
    wireFields($('#app')); $('#lemail').focus();
    $('#ltok').onclick = e => { e.preventDefault(); loginView('', true); };
    $('#lform').onsubmit = async e => {
      e.preventDefault();
      const b = $('#lgo'); b.disabled = true; b.textContent = 'Signing in…';
      try {
        const p = await openLogin($('#lemail').value, $('#lpw').value, box);
        // tell the browser the sign-in worked, so Chrome/Edge offer to save the password
        try { if (window.PasswordCredential) await navigator.credentials.store(new PasswordCredential({ id: $('#lemail').value.trim(), password: $('#lpw').value, name: 'DynaSage Admin' })); } catch (_) {}
        try { history.pushState(null, '', '/admin/#' + (location.hash.replace(/^#/, '') || 'posts')); } catch (_) {}
        Object.assign(cfg, { owner: p.owner, repo: p.repo, branch: p.branch || 'main', media: p.media || '' });
        localStorage.setItem(CFG_KEY, JSON.stringify(cfg));
        token = p.token;
        if (p.disqus) (($('#lremember').checked) ? localStorage : sessionStorage).setItem('dsadmin.disqus', JSON.stringify(p.disqus));
        (($('#lremember').checked) ? localStorage : sessionStorage).setItem(TOKEN_KEY, token);
        start();
      } catch (x) { loginView(x.message); }
    };
    return;
  }
  $('#app').innerHTML = `<div class="login-wrap"><form class="login" id="tform"><img class="logo" src="logo.png" alt="DynaSage."><h1>Sign in</h1><p class="c">with a GitHub token</p>
  ${err ? `<p class="err">${esc(err)}</p>` : ''}
  ${mfHTML('lrepo', 'Repository (owner/name)', cfg.owner + '/' + cfg.repo)}${mfHTML('lbranch', 'Branch', cfg.branch)}
  ${mfHTML('lmedia', 'Image repository (empty = blog repository)', cfg.media || '')}
  ${mfHTML('ltoken', 'GitHub token', '', { type: 'password' })}
  <label class="cbl"><input type="checkbox" id="lremember"> Keep me signed in on this device</label>
  <button class="fbtn" id="lgo" type="submit">Sign in</button>
  ${useToken ? '<a href="#" class="alt" id="lpwback">Sign in with email and password instead</a>' : ''}
  <p class="lnote">Create a token at github.com → Settings → Developer settings → Personal access tokens with access to this repository.
  After signing in, set up an email and password under <b>Settings → General → Admin sign-in</b>.</p></form></div>`;
  $('#lrepo').required = true; $('#ltoken').required = true;
  wireFields($('#app'));
  if ($('#lpwback')) $('#lpwback').onclick = e => { e.preventDefault(); loginView(''); };
  $('#tform').onsubmit = async e => {
    e.preventDefault();
    const [o, r] = $('#lrepo').value.trim().split('/');
    Object.assign(cfg, { owner: o, repo: r, branch: $('#lbranch').value.trim() || 'main', media: $('#lmedia').value.trim() });
    localStorage.setItem(CFG_KEY, JSON.stringify(cfg));
    token = $('#ltoken').value.trim();
    (($('#lremember').checked) ? localStorage : sessionStorage).setItem(TOKEN_KEY, token);
    start();
  };
}
function logout() { localStorage.removeItem('dsadmin.aikeys'); sessionStorage.removeItem('dsadmin.aikeys'); localStorage.removeItem(TOKEN_KEY); sessionStorage.removeItem(TOKEN_KEY); localStorage.removeItem('dsadmin.disqus'); sessionStorage.removeItem('dsadmin.disqus'); token = ''; me = null; loginView(); }
async function start() {
  if (!token) return loginView();
  try {
    me = await gh('/user');
    const repo = await gh(R());
    if (!repo.permissions || !repo.permissions.push) throw new Error('This token cannot write to ' + cfg.owner + '/' + cfg.repo + '.');
    if (cfg.allowed && me.login.toLowerCase() !== cfg.allowed.toLowerCase()) throw new Error('Only ' + cfg.allowed + ' may use this admin.');
  } catch (e) { localStorage.removeItem(TOKEN_KEY); sessionStorage.removeItem(TOKEN_KEY); token = ''; return loginView(e.message); }
  try { if (localStorage.getItem('dsadmin.navclosed')) document.body.classList.add('navclosed'); } catch (e) {}
  window.onhashchange = () => route();
  route();
  setInterval(() => { if ($('#buildBox')) buildState(); }, 60000);
}

/* ====================================================================== router */
let leaveGuard = null; // editor / layout set this to confirm leaving with unsaved changes
let skipRoute = false;
async function route() {
  if (skipRoute) { skipRoute = false; return; }
  document.body.classList.remove('navopen');
  closeMenus();
  $$('.scrim').forEach(s => s._close ? s._close(null) : s.remove()); // a page change closes open dialogs
  const h = location.hash.replace(/^#/, '') || 'posts';
  const [name, ...rest] = h.split('/');
  if (leaveGuard && name !== 'edit') { const g = leaveGuard; leaveGuard = null; if (!(await g())) { leaveGuard = g; skipRoute = true; history.back(); return; } }
  const prev = view.name;
  view.name = name === 'edit' ? (rest[0] === 'newpage' || /^content(%2F|\/)p(%2F|\/)/.test(rest.join('/')) ? 'pages' : 'posts') : name;
  if (prev !== view.name && name !== 'edit') { view.q = ''; view.filter = 'all'; view.label = ''; view.sel = null; }
  const V = { posts: () => postsView('post'), pages: () => postsView('page'), edit: () => editView(decodeURIComponent(rest.join('/'))),
    stats: statsView, comments: commentsView, earnings: earningsView, layout: layoutView, theme: themeView, settings: settingsView,
    reading: readingView, automation: automationView, release: () => { location.hash = 'automation'; } };
  try { if (V[name]) return await V[name](); location.hash = 'posts'; }
  catch (e) { shell(`<div class="pg"><div class="card">Something went wrong: ${esc(e.message)}</div></div>`); }
}
const LOADER = '<div class="loader" aria-label="Loading"><i></i><i></i><i></i></div>';
function loading(o) { shell(LOADER, o); }
